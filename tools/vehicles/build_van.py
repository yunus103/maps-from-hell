# Builds the panel van ("Panel Van", a generic Transit-Custom-type cargo van, no badges) with carkit, straight to the
# vehicle GLB contract (src/carModel.ts): body + wheel_FL/FR/RL/RR at the hubs + socket_roof/mirror/rear/horn.
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_van.py -- [--render DIR]
#
# Run from the worktree root; writes public/models/vehicles/van.glb (--render: studio renders + .blend to DIR).
# Proportions follow the old van GLB (length 4.90, roof 2.145, wheelbase 3.01) with a Transit-Custom-like cab.
import bpy, math, os, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit as K  # noqa: E402
from carkit import MD, Frame, pchip, rounded, rrect, circle, side_frame, smoothstep, FRONT, REAR, TOP  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "van.glb")

# ---------------------------------------------------------------- key dimensions (game metres)
Z_NOSE, Z_TAIL = 2.412, -2.418  # loft ends before the lean; bumpers reach +-2.45
YB = 0.30
BELT = 1.18
WHEEL_R, WHEEL_X = 0.346, 0.83
WHEEL_Z = (1.505, -1.508)
ARCH_R = 0.44

BLACK = 0x1e1e21  # unpainted plastic
BUMPER = 0x2a2a2d
RUBBER = 0x121214
DARK = 0x0f0f11
GLASS = 0x1a222b

# Side profile: top of the section (nose -> hood -> cowl -> windscreen -> roof -> tail), before the end leans.
WS_Z0, WS_Y0, WS_K = 1.68, 1.30, 0.881  # windscreen base and slope
_ws = lambda z: WS_Y0 + WS_K * (WS_Z0 - z)
Y_TOP = pchip([
    (Z_TAIL, 1.99), (-2.416, 2.018), (-2.408, 2.045), (-2.39, 2.075), (-2.355, 2.103), (-2.30, 2.126), (-2.22, 2.140),
    (-2.10, 2.145), (-1.0, 2.145), (-0.3, 2.139), (0.15, 2.120), (0.42, 2.088), (0.62, 2.048), (0.78, 2.004),
    (0.90, 1.958), (0.98, 1.912), (1.05, _ws(1.05)), (1.20, _ws(1.20)), (1.40, _ws(1.40)), (1.60, _ws(1.60)),
    (1.67, 1.303), (1.73, 1.283), (1.85, 1.252), (2.00, 1.212), (2.14, 1.172), (2.25, 1.140), (2.32, 1.112),
    (2.36, 1.087), (2.385, 1.060), (2.401, 1.030), (2.409, 1.0), (Z_NOSE, 0.97),
])
# Plan: half width of the lower body.
W = pchip([
    (Z_TAIL, 0.905), (-2.416, 0.935), (-2.41, 0.958), (-2.395, 0.974), (-2.37, 0.984), (-2.32, 0.990), (-2.2, 0.992),
    (1.85, 0.992), (2.0, 0.987), (2.12, 0.976), (2.21, 0.958), (2.28, 0.933), (2.33, 0.903), (2.365, 0.868),
    (2.388, 0.826), (2.402, 0.784), (Z_NOSE, 0.74),
])
# Roof/hood inset from W (tumblehome), top corner radius, crown.
TUCK = pchip([(-2.5, 0.072), (0.1, 0.072), (0.7, 0.08), (1.15, 0.10), (1.45, 0.11), (1.70, 0.10), (1.85, 0.08), (2.5, 0.065)])
R_TOP = pchip([(-2.5, 0.17), (0.2, 0.17), (0.8, 0.12), (1.2, 0.095), (1.8, 0.085), (2.5, 0.085)])
CROWN = pchip([(-2.5, 0.035), (0.6, 0.035), (1.2, 0.042), (1.8, 0.05), (2.5, 0.04)])


def ramp(t, e=0.06):
    # max(0, t) with a rounded knee, so the leans below bend the surface smoothly.
    if t <= -e:
        return 0.0
    if t >= e:
        return t
    return (t + e) ** 2 / (4 * e)


def lean(y, z):
    # The tail leans forward above the bumper (barn doors tilt ~5 deg), the front face leans back above it.
    return (smoothstep(-1.6, -2.3, z) * 0.085 * ramp(y - 0.66)
            - smoothstep(1.85, 2.30, z) * 0.16 * ramp(y - 0.62))


def half_ring(z):
    # Section, left half, bottom centre -> top centre (fixed point count).
    yt, w = Y_TOP(z), W(z)
    ysh = min(BELT, yt - 0.09)
    ybu = min(0.72, (YB + ysh) / 2 + 0.04)
    wt = w - TUCK(z)
    pts = [(0, YB), (w - 0.07, YB), (w, ybu), (w - 0.02, ysh), (wt, yt - CROWN(z)), (0, yt)]
    radii = [0, 0.08, 0.6, 0.03, R_TOP(z), 0]
    return rounded(pts, radii, [1, 2, 3, 2, 3], [0, 2, 4, 2, 6, 0])


def stations():
    zs = [Z_NOSE, 2.410, 2.406, 2.400, 2.391, 2.379, 2.364, 2.345, 2.32, 2.29, 2.25, 2.20, 2.14, 2.04, 1.93,
          1.83, 1.77, 1.73, 1.70, 1.67, 1.63, 1.56, 1.42, 1.27, 1.15, 1.09, 1.04, 0.99, 0.93, 0.86, 0.77, 0.67,
          0.55, 0.40, 0.20, -0.15, -0.60, -1.05, -1.50, -1.80, -1.98, -2.12, -2.22, -2.29, -2.34, -2.375,
          -2.395, -2.407, -2.414, Z_TAIL]
    return sorted(zs, reverse=True)


def build_body():
    rings = []
    for z in stations():
        h = half_ring(z)
        full = h + [(-x, y) for x, y in reversed(h[1:-1])]
        rings.append([(x, y, z + lean(y, z)) for x, y in full])
    return K.obj(K.loft(rings, bow0=0.014, bow1=0.012, cap_steps=4), "body", sharp=40)


# ---------------------------------------------------------------- bumpers (swept profiles)
def plan_path(z_from, front):
    # Plan outline of the body from z_from round the end and back, with outward directions.
    zs = sorted((z for z in stations() if (z >= z_from if front else z <= z_from)), reverse=not front)
    zs = zs[:-1:2] + [zs[-1]]
    end = zs[-1]
    xe = W(end)
    left = [(W(z), z) for z in zs] + [(xe * (1 - t), end) for t in (0.25, 0.5, 0.75)] + [(0.0, end)]
    pts = left + [(-x, z) for x, z in reversed(left[:-1])]
    path = []
    for i, (x, z) in enumerate(pts):
        a = Vector(pts[max(0, i - 1)])
        b = Vector(pts[min(len(pts) - 1, i + 1)])
        t = (b - a).normalized()
        n = Vector((t.y, -t.x))
        if n.dot(Vector((x, z - (1.0 if front else -1.0)))) < 0:
            n = -n
        path.append(((x, 0.0, z), (n.x, 0, n.y)))
    return path


def build_bumpers():
    fp = [(-0.07, 0.262), (0.012, 0.262), (0.034, 0.30), (0.038, 0.47), (0.03, 0.615), (0.0, 0.675), (-0.07, 0.675)]
    front = rounded(fp, [0.01, 0.015, 0.05, 0.12, 0.06, 0.03, 0.01], 1, 2, closed=True)
    rp = [(-0.07, 0.272), (0.012, 0.272), (0.03, 0.31), (0.032, 0.55), (0.026, 0.632), (0.0, 0.655), (-0.07, 0.655)]
    rear = rounded(rp, [0.01, 0.015, 0.04, 0.05, 0.02, 0.01, 0.01], 1, 2, closed=True)
    fb = K.obj(K.sweep(plan_path(1.98, True), front, col=BUMPER), "bumper_f", sharp=50)
    rb = K.obj(K.sweep(plan_path(-1.99, False), rear, col=BUMPER), "bumper_r", sharp=50)
    return fb, rb


# ---------------------------------------------------------------- body details
def windscreen_frame():
    t = Vector((0, WS_K, -1)).normalized()
    n = Vector((0, 1, WS_K)).normalized()
    return Frame((1, 0, 0), t, -n, origin=(0, WS_Y0, WS_Z0))


def diag(dx, dz):
    d = Vector((dx, 0, dz)).normalized()
    return Frame((-d.z, 0, d.x), (0, 1, 0), d)


def u_of(fr, x, z):
    return fr.U.dot(Vector((x, 0, z)))


def lerp(a, b, t):
    return a + (b - a) * t


def _orient(p, n):
    # Matrix taking local +x to the surface normal n (local y stays up-ish), placed at p.
    x = Vector(n).normalized()
    z = x.cross(Vector((0, 1, 0))).normalized()
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = p
    return m


def arc_pts(zc, r, a0, a1, n):
    return [(zc + r * math.cos(math.radians(lerp(a0, a1, i / (n - 1)))), WHEEL_R + r * math.sin(math.radians(lerp(a0, a1, i / (n - 1)))))
            for i in range(n)]


def handle(S, fr, u, v, horizontal=True):
    # Pull handle on a black base in a shallow finger recess.
    p, n = fr.on(S, u, v)
    hd = K.rbox(-0.013, 0.013, -0.02, 0.02, -0.075, 0.075, r=0.012, seg=2, col=BLACK) if horizontal else \
        K.rbox(-0.013, 0.013, -0.075, 0.075, -0.02, 0.02, r=0.012, seg=2, col=BLACK)
    rec = rrect(u - 0.06, u + 0.06, v - 0.035, v + 0.035, 0.03) if horizontal else rrect(u - 0.03, u + 0.03, v - 0.07, v + 0.07, 0.025)
    return K.transform(hd, _orient(p + n * 0.007, n)), K.pocket(S, fr, rec, 0.006, ("paint", K.PAINT), ("paint", K.PAINT), rows=6, cols=6)


def pad(S, fr, poly, height, col, rows=4, cols=8):
    # Raised slab following the surface (mouldings): a pocket turned inside out, sunk 6 mm into the body.
    return K.pocket(S, fr, poly, -height, ("baked", col), ("baked", col), rows=rows, cols=cols, out=-0.006)


def body_cuts(S):
    glass = ("glass", GLASS)
    rub = ("baked", RUBBER)
    blk = ("baked", 0x18181b)
    paint = ("paint", K.PAINT)
    cuts, cuts2, adds, pads = [], [], MD(), MD()
    flare = [(-0.034, 0.0), (0.034, 0.0), (0.026, 0.01), (0.01, 0.018), (-0.012, 0.017), (-0.028, 0.009)]
    for sx in (1, -1):
        sf = side_frame(sx)
        # Cab window: black surround with the mirror sail at its foot, glass in a recess with a rubber reveal.
        sur = rounded([(0.335, 1.195), (1.43, 1.195), (1.37, 1.26), (1.0, 1.725), (0.78, 1.80), (0.335, 1.835)], [0.02, 0.02, 0.03, 0.06, 0.15, 0.05], 1, 4, closed=True)
        cuts.append(K.pocket(S, sf, sur, 0.004, blk, blk, rows=7, cols=8))
        gl = rounded([(0.37, 1.225), (1.33, 1.225), (0.97, 1.69), (0.78, 1.77), (0.37, 1.80)], [0.03, 0.03, 0.05, 0.14, 0.05], 1, 4, closed=True)
        cuts2.append(K.pocket(S, sf, gl, 0.012, glass, rub, rows=8, cols=7))
        # Shut lines: front door, B pillar (door + sliding door), door tops along the roof, sliding door rear edge,
        # sliding door rail in the rear quarter.
        door = rounded([(1.06, 0.33), (1.065, 0.57), (1.10, 0.76), (1.30, 1.00), (1.45, 1.205), (1.065, 1.75), (0.82, 1.865),
                        (0.45, 1.905), (-0.975, 1.905)], [0, 0.1, 0.12, 0.1, 0.025, 0.12, 0.3, 0.4, 0], 2, [2, 3, 3, 3, 2, 3, 4, 4, 0])
        for pts in (door, [(0.31, 0.33), (0.31, 1.905)], [(0.255, 0.33), (0.255, 1.905)], [(-0.975, 0.33), (-0.975, 1.905)],
                    [(-0.975, 1.205), (-2.22, 1.205)]):
            cuts.append(K.groove(S, sf, pts, step=0.15))
        # Pressed upper panels on the sliding door and the rear quarter.
        for z0, z1 in ((-0.90, 0.19), (-2.10, -1.06)):
            cuts.append(K.pocket(S, sf, rrect(z0, z1, 1.275, 1.825, 0.07, 6), 0.005, paint, paint, rows=9, cols=5))
        # Handles either side of the B pillar.
        for z in (0.43, 0.135):
            hd, rec = handle(S, sf, z, 1.085)
            adds.extend(hd)
            cuts.append(rec)
        # Black side mouldings on the doors and the rear quarter, black sill between the arches.
        for z0, z1 in ((0.335, 1.09), (-0.955, 0.23)):
            pads.extend(pad(S, sf, rrect(z0, z1, 0.53, 0.645, 0.05, 4), 0.012, BLACK, rows=7, cols=max(4, int((z1 - z0) / 0.12))))
        cuts.append(K.pocket(S, sf, rrect(-1.07, 1.07, 0.312, 0.415, 0.02), 0.004, ("baked", BLACK), ("baked", BLACK), rows=3, cols=10))
        # Wheel-arch eyebrows (paint).
        for zc in WHEEL_Z:
            adds.extend(K.tube(S, sf, arc_pts(zc, ARCH_R + 0.03, 3, 177, 18), flare, step=0.1, base=-0.004, mat="paint", col=K.PAINT, taper_ends=3))
        # Tail lamp in the rear corner pillar: red over amber over reversing white.
        df = diag(-0.62 * sx, 0.785)
        ui, uo = sorted((u_of(df, 0.848 * sx, -2.40), u_of(df, 0.993 * sx, -2.215)))
        cuts.append(K.pocket(S, df, rrect(ui, uo, 0.86, 1.54, 0.035), 0.01, ("lens_rear", 0xffffff), blk, rows=9, cols=6))
        cuts2.append(K.pocket(S, df, rrect(ui + 0.012, uo - 0.012, 1.04, 1.16, 0.012), 0.014, ("baked", 0xe0902e), blk, rows=5, cols=6))
        cuts2.append(K.pocket(S, df, rrect(ui + 0.012, uo - 0.012, 0.88, 1.015, 0.02), 0.014, ("baked", 0xe8e6e1), blk, rows=5, cols=6))
        # Headlamp: swept up and back along the fender; grey housing, lit reflector, round projector, amber indicator.
        hf = diag(-0.6 * sx, -0.8)
        u_in, u_out = u_of(hf, 0.575 * sx, 2.40), u_of(hf, 0.975 * sx, 2.06)
        U = lambda f: lerp(u_in, u_out, f)
        hl = [(U(0.0), 0.82), (U(0.0), 1.005), (U(0.80), 1.08), (U(1.0), 1.10), (U(0.97), 1.03), (U(0.55), 0.865)]
        hl = rounded(hl, [0.025, 0.02, 0.06, 0.02, 0.06, 0.09], 1, 4, closed=True)
        cuts.append(K.pocket(S, hf, hl, 0.022, ("baked", 0xb4b9c0), ("baked", 0x6c7178), rows=9, cols=8))
        lit = [(U(0.035), 0.855), (U(0.035), 0.99), (U(0.50), 1.03), (U(0.54), 0.955), (U(0.38), 0.88)]
        cuts2.append(K.pocket(S, hf, rounded(lit, [0.02, 0.02, 0.04, 0.03, 0.05], 1, 3, closed=True), 0.03, ("lens_front", 0xffffff), ("baked", 0x9aa0a8), rows=7, cols=7))
        p, n = hf.on(S, U(0.2), 0.925)
        adds.extend(K.disc(p - n * 0.018, n, 0.042, 16, "baked", 0x50555c))
        adds.extend(K.disc(p - n * 0.014, n, 0.029, 16, "lens_front"))
        ind = [(U(0.64), 1.045), (U(0.95), 1.07), (U(0.94), 1.03), (U(0.66), 0.99)]
        cuts2.append(K.pocket(S, hf, rounded(ind, 0.01, 1, 2, closed=True), 0.026, ("baked", 0xe39a3a), ("baked", 0x9aa0a8), rows=4, cols=4))

    # Windscreen with a black cowl under it, parked wipers.
    wf = windscreen_frame()
    ws = rounded([(-0.80, 0.04), (0.80, 0.04), (0.73, 0.845), (-0.73, 0.845)], [0.05, 0.05, 0.1, 0.1], 1, 5, closed=True)
    cuts2.append(K.pocket(S, wf, ws, 0.012, glass, rub, rows=8, cols=8))
    cuts.append(K.pocket(S, wf, rrect(-0.80, 0.80, -0.07, 0.035, 0.02), 0.006, ("baked", BLACK), ("baked", BLACK), rows=4, cols=12))
    for x0, x1, v in ((-0.70, -0.04, 0.065), (0.06, 0.72, 0.055)):
        adds.extend(K.strip(S, wf, [(x0, v), (x1, v + 0.03)], 0.016, 0.012, col=0x111113, base=0.0, step=0.12))

    # Hood shut line, from the cowl along the fenders and over the grille.
    hood = [(0.80, 1.71), (0.865, 1.88), (0.875, 2.02), (0.84, 2.17), (0.66, 2.265), (0.0, 2.285)]
    hood = rounded(hood + [(-x, z) for x, z in reversed(hood[:-1])], 0.08, 2, 3)
    cuts.append(K.groove(S, TOP, hood, step=0.12))

    # Grille: wide hexagon, recessed, three thick bars, no badge.
    gr = rounded([(-0.48, 0.69), (0.48, 0.69), (0.575, 0.85), (0.55, 0.995), (-0.55, 0.995), (-0.575, 0.85)], [0.04] * 6, 1, 4, closed=True)
    cuts.append(K.pocket(S, FRONT, gr, 0.03, ("baked", 0x121214), ("baked", BLACK), rows=7, cols=10))
    for y in (0.76, 0.845, 0.93):
        w = 0.53 if y > 0.8 else 0.50
        adds.extend(K.strip(S, FRONT, [(-w, y), (w, y)], 0.034, 0.016, col=0x2a2b2f, base=-0.028, step=0.2, taper_ends=0))

    # Rear: barn doors with their outline, centre seam and pressed lower panels; handle, hinges, third brake light.
    cuts.append(K.groove(S, REAR, rrect(-0.835, 0.835, 0.67, 1.955, 0.05, 3), closed=True, step=0.25))
    cuts.append(K.groove(S, REAR, [(0.0, 0.67), (0.0, 1.955)], step=0.3))
    for sx in (1, -1):
        x0, x1 = sorted((0.075 * sx, 0.745 * sx))
        cuts.append(K.pocket(S, REAR, rrect(x0, x1, 0.79, 1.40, 0.06, 6), 0.005, paint, paint, rows=9, cols=4))
        for y in (0.86, 1.80):
            p, n = REAR.on(S, 0.80 * sx, y)
            adds.extend(K.transform(K.rbox(-0.012, 0.012, -0.05, 0.05, -0.022, 0.022, r=0.0, col=BLACK), _orient(p, n)))
    hd, rec = handle(S, REAR, -0.16, 1.46)
    adds.extend(hd)
    cuts.append(rec)
    cuts2.append(K.pocket(S, REAR, rrect(-0.16, 0.16, 1.975, 1.995, 0.008), 0.006, ("lens_rear", 0xffffff), ("baked", BLACK), rows=3, cols=5))
    return cuts, cuts2, adds, pads


def plate(center, normal):
    # Plain plate, blue strip on the viewer's left (local -z after _orient = viewer's left seen along -normal).
    md = MD()
    md.extend(K.rbox(-0.004, 0.004, -0.056, 0.056, -0.26, 0.26, r=0.006, seg=2, col=0xe6e6e1))
    md.extend(K.rbox(-0.0045, 0.0045, -0.052, 0.052, 0.222, 0.254, r=0.002, seg=1, col=0x2b4c9a))
    return K.transform(md, _orient(Vector(center), normal))


def bumper_cuts(fb, rb):
    F, R = K.Surf(fb), K.Surf(rb)
    cuts_f, cuts_r, adds = [], [], MD()
    # Front: lower grille with bars, plate above it, fog lamps in the corners.
    cuts_f.append(K.pocket(F, FRONT, rrect(-0.50, 0.50, 0.30, 0.43, 0.035), 0.022, ("baked", DARK), ("baked", BLACK), rows=8, cols=12))
    for y in (0.343, 0.388):
        adds.extend(K.strip(F, FRONT, [(-0.48, y), (0.48, y)], 0.012, 0.01, col=0x26272b, base=-0.02, step=0.1, taper_ends=0))
    for sx in (1, -1):
        cuts_f.append(K.pocket(F, FRONT, rrect(0.60 * sx - 0.11, 0.60 * sx + 0.11, 0.34, 0.45, 0.04), 0.012, ("baked", 0x18181a), ("baked", DARK), rows=6, cols=8))
        p, n = FRONT.on(F, 0.64 * sx, 0.395)
        adds.extend(K.disc(p - n * 0.008, n, 0.036, 16, "baked", 0xdde1e5))
        p, n = REAR.on(R, 0.80 * sx, 0.45)
        adds.extend(K.transform(K.rbox(-0.003, 0.003, -0.014, 0.014, -0.07, 0.07, r=0.004, seg=2, col=0x8c1d22), _orient(p, n)))
    p, n = FRONT.on(F, 0.0, 0.53)
    adds.extend(plate(p + n * 0.003, n))
    # Rear: plate in a recess in the middle of the bumper.
    cuts_r.append(K.pocket(R, REAR, rrect(-0.29, 0.29, 0.385, 0.535, 0.02), 0.012, ("baked", BUMPER), ("baked", BUMPER), rows=5, cols=8))
    p, n = REAR.on(R, 0.0, 0.46)
    adds.extend(plate(p - n * 0.008, n))
    return cuts_f, cuts_r, adds


def arch_cutter():
    md = MD()
    for sx in (1, -1):
        for zc in WHEEL_Z:
            ring0, ring1 = [], []
            for i in range(40):
                a = 2 * math.pi * i / 40
                y, z = WHEEL_R + ARCH_R * math.sin(a), zc + ARCH_R * math.cos(a)
                ring0.append((0.60 * sx, y, z))
                ring1.append((1.4 * sx, y, z))
            md.extend(K.loft([ring0, ring1], mat="baked", col=0x101012, cap_steps=1))
    return md


def build_wheel(sx):
    md = MD()
    # The inner sidewall is never seen: fewer bands there.
    tyre = [(0.212, -0.094), (0.300, -0.108), (0.338, -0.088), (WHEEL_R, -0.035), (WHEEL_R, 0.035), (0.344, 0.07),
            (0.333, 0.096), (0.300, 0.108), (0.245, 0.105), (0.212, 0.094)]
    t = K.lathe(tyre, 28, col=0x262528, ref=(3, (0, 1)))
    for i, f in enumerate(t.f):
        c = sum((t.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) > 0.336:
            t.c[i] = 0x1c1c1e
    md.extend(t)
    steel = 0xb3b7bd
    # Deep dish: flange, well, flat ring with the vent holes, raised hub face with the nuts, centre cap.
    rim = [(0.212, 0.094), (0.204, 0.089), (0.198, 0.071), (0.183, 0.046), (0.166, 0.040), (0.108, 0.043), (0.096, 0.062),
           (0.064, 0.068), (0.0, 0.071)]
    md.extend(K.lathe(rim, 28, col=steel, ref=(6, (1, 0))))
    md.extend(K.lathe([(0.212, -0.094), (0.0, -0.094)], 12, col=DARK, ref=(0, (-1, 0))))
    for k in range(5):  # lug nuts
        a = 2 * math.pi * k / 5
        nut = K.lathe([(0.0, 0.064), (0.011, 0.064), (0.011, 0.080), (0.0, 0.080)], 6, col=0x8a8e94, ref=(1, (0, 1)))
        md.extend(K.transform(nut, Matrix.Translation((0, 0.08 * math.cos(a), 0.08 * math.sin(a)))))
    md.extend(K.lathe([(0.0, 0.083), (0.034, 0.083), (0.042, 0.068)], 14, col=0x9a9ea4, ref=(0, (1, 0))))
    w = K.obj(md, "wheel", closed=False, sharp=40)
    S = K.Surf(w)
    fr = Frame((0, 0, 1), (0, 1, 0), (-1, 0, 0))
    holes = []
    for k in range(8):  # round vent holes in the dish
        a = 2 * math.pi * (k + 0.5) / 8
        cz, cy = 0.136 * math.cos(a), 0.136 * math.sin(a)
        holes.append(K.pocket(S, fr, circle(cz, cy, 0.0235, 16), 0.012, ("baked", 0x0b0b0c), ("baked", 0x55585d), rows=5, cols=3, out=0.02))
    K.cut(w, holes, use_self=False)
    if sx < 0:
        w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
        w.data.flip_normals()
    return w


def build_interior():
    # Cab only: the cargo area is closed off by the bulkhead (the shell's rear cap).
    rings = []
    for z in (1.62, 1.35, 0.9, 0.30, 0.24):
        yt, w = Y_TOP(z), W(z)
        half = [(0, 0.80), (w - 0.08, 0.80), (w - 0.07, min(BELT, yt - 0.1)), (w - TUCK(z) - 0.06, yt - 0.09), (0, yt - 0.075)]
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    shell = K.obj(K.loft(rings, mat="interior", col=0xffffff, cap_steps=1), "interior")
    shell.data.flip_normals()  # seen from the inside only
    md = MD()
    seat = 0x3b3d44
    for x0, x1 in ((0.22, 0.70), (-0.70, -0.12)):
        md.extend(K.rbox(x0, x1, 0.86, 1.02, 0.50, 0.98, r=0.05, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.02, x1 - 0.02, 1.00, 1.58, 0.36, 0.52, r=0.05, seg=1, col=seat))
        hx = (x0 + x1) / 2
        md.extend(K.rbox(hx - 0.13, hx + 0.13, 1.60, 1.76, 0.38, 0.48, r=0.04, seg=1, col=seat))
    md.extend(K.rbox(-0.86, 0.86, 1.02, 1.24, 1.30, 1.62, r=0.06, seg=1, col=0x232428))
    sw = K.lathe([(0.18, -0.013), (0.196, 0.0), (0.18, 0.013), (0.164, 0.0)], 20, col=0x1a1a1d)
    md.extend(K.transform(sw, Matrix.Translation((0.46, 1.33, 1.20)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(-35), 4, "Z")))
    return shell, K.obj(md, "cabin", closed=False)


def build_mirrors():
    mm = MD()
    # Tall van mirror on a short arm at the bottom of the A pillar; glass on its rear face.
    for sx in (1, -1):
        rings = []
        for x, zc, yc, hz, hy, r in ((0.965, 1.43, 1.30, 0.03, 0.045, 0.025), (1.00, 1.42, 1.32, 0.035, 0.05, 0.03),
                                     (1.025, 1.40, 1.40, 0.055, 0.15, 0.045), (1.075, 1.39, 1.41, 0.065, 0.175, 0.055),
                                     (1.127, 1.38, 1.41, 0.055, 0.165, 0.05)):
            sec = rrect(zc - hz, zc + hz, yc - hy, yc + hy, r, 2)
            rings.append([(x * sx, y, z) for z, y in sec])
        mm.extend(K.loft(rings, mat="baked", col=BLACK, cap_steps=2))
        gx0, gx1 = sorted((1.035 * sx, 1.115 * sx))
        mm.extend(K.rbox(gx0, gx1, 1.27, 1.555, 1.318, 1.326, r=0.004, seg=1, col=0x39414a))
    return K.obj(mm, "mirrors", sharp=50)


def bake_colors(o, surfs, rays=64, dist=0.9, strength=0.62, grad=(0.88, 1.0, 0.3, 1.6), tol=0.002):
    # carkit.bake_colors for the body, but vertices still on an original smooth surface cast their AO rays around that
    # surface's normal: a groove lip's vertex normal leans into the groove, and the half-buried hemisphere turned
    # into dark streaks across the long boolean triangles of the flat van sides.
    me = o.data
    verts = [o.matrix_world @ v.co for v in me.vertices]
    polys = [list(p.vertices) for p in me.polygons if K.MAT_NAMES[p.material_index] != "glass"]
    g = len(verts)
    tv = verts + [Vector((-20, -0.001, -20)), Vector((20, -0.001, -20)), Vector((20, -0.001, 20)), Vector((-20, -0.001, 20))]
    polys.append([g, g + 1, g + 2, g + 3])
    tree = BVHTree.FromPolygons(tv, polys)
    dirs = []
    for i in range(rays):
        zz = (i + 0.5) / rays
        a = i * 2.399963
        rr = math.sqrt(1 - zz * zz)
        dirs.append(Vector((math.cos(a) * rr, math.sin(a) * rr, zz)))
    rot = o.matrix_world.to_3x3()
    ao = []
    for v, co in zip(me.vertices, verts):
        n = (rot @ v.normal).normalized()
        best = None
        for S in surfs:
            loc, fn, idx, d = S.bvh.find_nearest(co, tol)
            if loc is not None and (best is None or d < best[0]):
                best = (d, S.normal_at(loc, idx, fn))
        if best:
            n = best[1]
        t = n.orthogonal().normalized()
        b = n.cross(t)
        hit = 0
        for d in dirs:
            w = t * d.x + b * d.y + n * d.z
            if tree.ray_cast(co + n * 0.008, w, dist)[0] is not None:
                hit += 1
        ao.append(hit / rays)
    nb = [[] for _ in me.vertices]
    for e in me.edges:
        a, b_ = e.vertices
        nb[a].append(b_)
        nb[b_].append(a)
    for _ in range(3):
        ao = [0.5 * ao[i] + 0.5 * (sum(ao[j] for j in nb[i]) / len(nb[i]) if nb[i] else ao[i]) for i in range(len(ao))]
    fcol = me.attributes["fcol"]
    att = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for p in me.polygons:
        base = K.srgb(fcol.data[p.index].value)
        paint = K.MAT_NAMES[p.material_index] == "paint"
        for li, vi in zip(p.loop_indices, p.vertices):
            a = 1 - strength * ao[vi]
            if paint:
                a *= lerp(grad[0], grad[1], smoothstep(grad[2], grad[3], verts[vi].y))
            att.data[li].color = (base[0] * a, base[1] * a, base[2] * a, 1)
    me.color_attributes.active_color = att
    me.attributes.remove(fcol)


def chase(out_dir):
    sc = bpy.context.scene
    cam = sc.camera
    cam.data.lens = 32
    for tag, eye, tgt in (("chase", (0.0, 3.0, -7.5), (0, 1.1, 1.5)), ("top_rear", (-4.5, 5.0, -6.0), (0, 1.0, 0.0)),
                          ("front", (0.0, 1.1, 9.0), (0, 1.0, 0.0)), ("rear", (0.0, 1.3, -9.0), (0, 1.1, 0.0))):
        cam.location = K.GAME_TO_BL @ Vector(eye)
        cam.rotation_euler = (K.GAME_TO_BL @ Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out_dir, f"van_{tag}.png")
        bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.make_materials(GLASS)
    body = build_body()
    S = K.Surf(body)
    fb, rb = build_bumpers()
    cuts, cuts2, adds, pads = body_cuts(S)
    cf, cr, badds = bumper_cuts(fb, rb)
    surfs = [S, K.Surf(fb), K.Surf(rb)]
    adds.extend(badds)
    roof_p, _ = TOP.on(S, 0.0, -0.762)
    rear_p, rear_n = REAR.on(S, 0.0, 1.638)
    print("[van] body before cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts)
    print("[van] after cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts2)
    print("[van] after cuts2", K.tri_count([body]), flush=True)
    K.cut(body, [arch_cutter()])
    K.cut(fb, cf)
    K.cut(rb, cr)
    under = K.obj(K.rbox(-0.62, 0.62, 0.25, 0.80, -2.05, 1.95, r=0.02, seg=1, col=0x0e0e10), "under")
    details = K.obj(adds, "details", closed=False, sharp=40)
    mouldings = K.obj(pads, "mouldings", sharp=40)
    shell, cabin = build_interior()
    parts = [body, fb, rb, under, details, mouldings, shell, cabin, build_mirrors()]
    print("[van] tris per part", {o.name: K.tri_count([o]) for o in parts}, flush=True)
    md = K.join(parts, "body")
    for o in parts:
        bpy.data.objects.remove(o)
    body = K.obj(md, "body", closed=False, sharp=40)
    wheels = []
    for name, sx, z in (("wheel_FL", 1, WHEEL_Z[0]), ("wheel_FR", -1, WHEEL_Z[0]), ("wheel_RL", 1, WHEEL_Z[1]), ("wheel_RR", -1, WHEEL_Z[1])):
        w = build_wheel(sx)
        w.name = w.data.name = name
        w.location = Vector((sx * WHEEL_X, WHEEL_R, z))
        wheels.append(w)
    for o in [body] + wheels:
        K.shade(o)
    K.keep_normals(body, surfs)
    bake_colors(body, surfs)
    K.bake_colors(wheels)
    socks = [
        K.empty("socket_roof", roof_p + Vector((0, 0.004, 0))),
        K.empty("socket_mirror", (0, 1.782, 1.015)),
        K.empty("socket_rear", rear_p + rear_n * 0.014, math.atan2(rear_n.y, -rear_n.z)),
        K.empty("socket_horn", (0, 0.584, 2.288)),
    ]
    objs = [body] + wheels + socks
    print(f"[van] tris body {K.tri_count([body])} wheels {K.tri_count(wheels)} total {K.tri_count(objs)}", flush=True)
    for e in socks:
        print("[van]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)
    K.to_blender(objs)
    K.export(objs, OUT)
    print(f"[van] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "van_v2.blend"))
        K.studio([("q_front", (9.4, 2.1, 8.9)), ("side", (17.0, 1.15, 0.0)), ("q_rear", (-9.2, 3.0, -9.0)),
                  ("detail", (3.9, 1.7, 6.2))], RENDER_DIR, "van", paint_hex=0xf0dcb0, lens=85, target=(0, 1.0, 0.0))
        chase(RENDER_DIR)


main()
