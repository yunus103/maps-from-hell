# Builds the minivan ("Enişte Minivan", a generic Doblo-type high-roof MPV, no badges) with carkit, straight to the
# vehicle GLB contract (src/carModel.ts): body + wheel_FL/FR/RL/RR at the hubs + socket_roof/mirror/rear/horn.
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_minivan.py -- [--render DIR]
#
# Run from the worktree root; writes public/models/vehicles/minivan.glb (--render: studio renders + .blend to DIR).
# Proportions follow a real Doblo II scaled to the game length (4.39 -> 4.30 m): wheelbase 2.70, width 1.79, roof 1.82.
import bpy, math, os, sys
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit as K  # noqa: E402
from carkit import MD, Frame, pchip, rounded, rrect, circle, side_frame, FRONT, REAR, TOP  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "minivan.glb")

# ---------------------------------------------------------------- key dimensions (game metres)
Z_NOSE, Z_TAIL = 2.085, -2.10  # body ends (bumpers reach +-2.15)
YB = 0.30
BELT = 1.068
WHEEL_R, WHEEL_W, WHEEL_X = 0.34, 0.20, 0.78
WHEEL_Z = (1.26, -1.44)
ARCH_R = 0.40

BLACK = 0x1e1e21  # unpainted plastic
BUMPER = 0x2a2a2d
RUBBER = 0x121214
DARK = 0x0f0f11
GLASS = 0x1a222b

# Side profile: top of the section (hood -> cowl -> windscreen -> roof -> tail).
_ws = lambda z: 1.05 + 0.7396 * (1.38 - z)  # windscreen line
Y_TOP = pchip([
    (Z_TAIL, 1.700), (-2.092, 1.752), (-2.075, 1.782), (-2.045, 1.802), (-2.00, 1.812), (-1.4, 1.818), (-0.5, 1.82),
    (0.05, 1.816), (0.22, 1.806), (0.33, 1.788), (0.41, 1.765), (0.48, _ws(0.48)), (0.80, _ws(0.80)), (1.10, _ws(1.10)),
    (1.30, _ws(1.30)), (1.37, 1.058), (1.43, 1.042), (1.52, 1.026), (1.70, 1.0), (1.82, 0.982), (1.91, 0.962),
    (1.98, 0.94), (2.025, 0.918), (2.055, 0.893), (2.072, 0.866), (2.081, 0.835), (Z_NOSE, 0.79),
])
# Plan: half width of the lower body.
W = pchip([
    (Z_TAIL, 0.800), (-2.095, 0.835), (-2.085, 0.858), (-2.065, 0.876), (-2.03, 0.888), (-1.96, 0.894), (-1.5, 0.895),
    (1.5, 0.895), (1.62, 0.893), (1.72, 0.887), (1.82, 0.874), (1.91, 0.853), (1.98, 0.826), (2.03, 0.792),
    (2.06, 0.755), (2.077, 0.712), (Z_NOSE, 0.655),
])
# Roof/hood inset from W (tumblehome), top corner radius, crown.
TUCK = pchip([(-2.2, 0.118), (1.0, 0.118), (1.38, 0.07), (2.2, 0.07)])
R_TOP = pchip([(-2.2, 0.12), (0.4, 0.12), (1.35, 0.075), (2.2, 0.075)])
CROWN = pchip([(-2.2, 0.018), (0.4, 0.018), (1.35, 0.03), (2.2, 0.03)])


def half_ring(z):
    # Section, left half, bottom centre -> top centre (fixed point count).
    yt, w = Y_TOP(z), W(z)
    ysh = min(BELT, yt - 0.075)
    ybu = min(0.70, (YB + ysh) / 2 + 0.04)
    wt = w - TUCK(z)
    pts = [(0, YB), (w - 0.06, YB), (w, ybu), (w - 0.018, ysh), (wt, yt - CROWN(z)), (0, yt)]
    radii = [0, 0.07, 0.55, 0.028, R_TOP(z), 0]
    return rounded(pts, radii, [2, 2, 3, 4, 3], [0, 3, 3, 2, 4, 0])


def stations():
    zs = [Z_NOSE, 2.0835, 2.081, 2.077, 2.071, 2.063, 2.052, 2.038, 2.02, 1.995, 1.965, 1.93, 1.88, 1.82, 1.75, 1.66,
          1.57, 1.49, 1.43, 1.39, 1.35, 1.29, 1.20, 1.08, 0.94, 0.80, 0.66, 0.55, 0.47, 0.41, 0.35, 0.28, 0.19, 0.07,
          -0.10, -0.32, -0.56, -0.80, -1.04, -1.28, -1.52, -1.72, -1.86, -1.95, -2.01, -2.045, -2.068, -2.082,
          -2.091, -2.096, Z_TAIL]
    return sorted(zs, reverse=True)


def build_body():
    rings = []
    for z in stations():
        h = half_ring(z)
        full = h + [(-x, y) for x, y in reversed(h[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    return K.obj(K.loft(rings, bow0=0.012, bow1=0.028, cap_steps=4), "body", sharp=40)


# ---------------------------------------------------------------- bumpers (swept profiles)
def plan_path(z_from, front):
    # Plan outline of the body from z_from round the end and back, with outward directions.
    zs = sorted((z for z in stations() if (z >= z_from if front else z <= z_from)), reverse=not front)
    zs = zs[:-1:2] + [zs[-1]]  # every other station is plenty for a bumper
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
    fp = [(-0.07, 0.205), (0.012, 0.205), (0.04, 0.25), (0.048, 0.46), (0.038, 0.625), (0.0, 0.695), (-0.07, 0.695)]
    front = rounded(fp, [0.01, 0.015, 0.05, 0.09, 0.06, 0.03, 0.01], 1, 2, closed=True)
    rp = [(-0.07, 0.215), (0.015, 0.215), (0.04, 0.27), (0.042, 0.49), (0.01, 0.552), (-0.07, 0.552)]
    rear = rounded(rp, [0.01, 0.015, 0.05, 0.05, 0.03, 0.01], 1, 2, closed=True)
    fb = K.obj(K.sweep(plan_path(1.70, True), front, col=BUMPER), "bumper_f", sharp=50)
    rb = K.obj(K.sweep(plan_path(-1.87, False), rear, col=BUMPER), "bumper_r", sharp=50)
    return fb, rb


# ---------------------------------------------------------------- body details
def windscreen_frame():
    n = Vector((0, 0.804, 0.595))
    t = Vector((0, 0.595, -0.804))
    return Frame((1, 0, 0), t, -n, origin=(0, 1.05, 1.38))


def diag(dx, dz):
    d = Vector((dx, 0, dz)).normalized()
    return Frame((-d.z, 0, d.x), (0, 1, 0), d)


def u_of(fr, x, z):
    return fr.U.dot(Vector((x, 0, z)))


def _orient(p, n):
    # Matrix taking local +x to the surface normal n (local y stays up-ish), placed at p.
    x = Vector(n).normalized()
    z = x.cross(Vector((0, 1, 0))).normalized()
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = p
    return m


def body_cuts(S):
    glass = ("glass", GLASS)
    rub = ("baked", RUBBER)
    blk = ("baked", 0x18181b)
    paint = ("paint", K.PAINT)
    cuts, cuts2, adds = [], [], MD()
    for sx in (1, -1):
        sf = side_frame(sx)
        # Greenhouse: black B/C pillar band, then the glass in recesses with a rubber reveal.
        cuts.append(K.pocket(S, sf, rrect(-1.30, -0.095, BELT + 0.01, 1.695, 0.03), 0.004, blk, blk, rows=8, cols=10))
        fg = rounded([(-0.11, BELT + 0.01), (-0.11, 1.695), (0.43, 1.695), (1.065, 1.228), (1.065, BELT + 0.01)],
                     [0.03, 0.03, 0.06, 0.02, 0.02], 1, 4, closed=True)
        cuts2.append(K.pocket(S, sf, fg, 0.012, glass, rub, rows=10, cols=7))
        sail = rounded([(1.08, BELT + 0.01), (1.08, 1.214), (1.272, BELT + 0.01)], [0.008, 0.008, 0.008], 1, 2, closed=True)
        cuts.append(K.pocket(S, sf, sail, 0.004, blk, blk, rows=6, cols=4))
        cuts2.append(K.pocket(S, sf, rrect(-1.13, -0.245, BELT + 0.012, 1.682, 0.045), 0.012, glass, rub, rows=9, cols=6))
        qg = rounded([(-1.305, BELT + 0.02), (-1.305, 1.682), (-1.93, 1.682), (-1.93, BELT + 0.02)], [0.03, 0.03, 0.11, 0.07], 1, 5, closed=True)
        cuts2.append(K.pocket(S, sf, qg, 0.012, glass, rub, rows=9, cols=6))
        # Door shut lines.
        for pts in ([(0.855, 0.335), (0.855, BELT)], [(-0.10, 0.335), (-0.10, BELT)], [(-0.165, 0.335), (-0.165, BELT)],
                    [(-1.215, 0.335), (-1.215, BELT)], [(0.42, 1.733), (-1.215, 1.733)]):
            cuts.append(K.groove(S, sf, pts, step=0.12))
        # Rub strips, sliding-door rail, handles in shallow finger recesses.
        for z0, z1 in ((0.80, -0.065), (-0.205, -1.17)):
            adds.extend(K.strip(S, sf, [(z0, 0.605), (z1, 0.605)], 0.05, 0.011, col=BLACK, step=0.1))
        adds.extend(K.strip(S, sf, [(-1.235, BELT - 0.012), (-1.96, BELT - 0.012)], 0.024, 0.008, col=BLACK, step=0.15))
        for z in (-0.035, -0.255):
            p, n = sf.on(S, z, 0.945)
            hd = K.rbox(-0.012, 0.012, -0.055, 0.055, -0.017, 0.017, r=0.011, seg=2, col=BLACK)
            adds.extend(K.transform(hd, _orient(p + n * 0.006, n)))
            cuts.append(K.pocket(S, sf, rrect(z - 0.028, z + 0.028, 0.875, 1.015, 0.025), 0.006, paint, paint, rows=6, cols=5))
        # Tail lamp: red over amber over reversing white, wrapping the rear corner.
        df = diag(-0.55 * sx, 0.835)
        ui, uo = sorted((u_of(df, 0.70 * sx, Z_TAIL), u_of(df, 0.893 * sx, -1.965)))
        cuts.append(K.pocket(S, df, rrect(ui, uo, 0.82, 1.44, 0.035), 0.01, ("lens_rear", 0xffffff), blk, rows=12, cols=8))
        cuts2.append(K.pocket(S, df, rrect(ui + 0.008, uo - 0.008, 0.99, 1.085, 0.01), 0.014, ("baked", 0xe0902e), blk, rows=6, cols=6))
        cuts2.append(K.pocket(S, df, rrect(ui + 0.008, uo - 0.008, 0.835, 0.982, 0.02), 0.014, ("baked", 0xe8e6e1), blk, rows=6, cols=6))
        # Headlamp: swept back along the fender; chrome-grey housing, two lit reflectors, amber indicator.
        hf = diag(-0.6 * sx, -0.8)
        u_in, u_out = u_of(hf, 0.44 * sx, 2.08), u_of(hf, 0.886 * sx, 1.70)
        U = lambda f: lerp(u_in, u_out, f)
        hl = [(U(0.0), 0.70), (U(0.02), 0.865), (U(0.82), 0.988), (U(1.0), 0.965), (U(0.97), 0.885), (U(0.42), 0.722)]
        hl = rounded(hl, [0.02, 0.03, 0.06, 0.03, 0.04, 0.07], 1, 4, closed=True)
        cuts.append(K.pocket(S, hf, hl, 0.022, ("baked", 0xb4b9c0), ("baked", 0x3a3d43), rows=10, cols=10))
        lit = [(U(0.05), 0.725), (U(0.06), 0.845), (U(0.55), 0.928), (U(0.60), 0.878), (U(0.40), 0.755)]
        cuts2.append(K.pocket(S, hf, rounded(lit, [0.02, 0.03, 0.04, 0.03, 0.05], 1, 3, closed=True), 0.03, ("lens_front", 0xffffff), ("baked", 0x8d939b), rows=7, cols=7))
        p, n = hf.on(S, U(0.72), 0.922)
        adds.extend(K.disc(p - n * 0.016, n, 0.03, 16, "baked", 0x50555c))
        adds.extend(K.disc(p - n * 0.012, n, 0.02, 16, "lens_front"))
        ind = [(U(0.84), 0.968), (U(0.98), 0.952), (U(0.96), 0.91), (U(0.82), 0.92)]
        cuts2.append(K.pocket(S, hf, rounded(ind, 0.01, 1, 2, closed=True), 0.026, ("baked", 0xe39a3a), ("baked", 0x8d939b), rows=5, cols=4))
    cuts.append(K.groove(S, side_frame(1), circle(-1.585, 0.955, 0.068, 28), closed=True, step=0.02))  # fuel flap

    # Windscreen with a black cowl under it, parked wipers.
    wf = windscreen_frame()
    ws = rounded([(-0.79, 0.035), (0.79, 0.035), (0.735, 1.13), (-0.735, 1.13)], [0.06, 0.06, 0.09, 0.09], 1, 5, closed=True)
    cuts2.append(K.pocket(S, wf, ws, 0.012, glass, rub, rows=10, cols=9))
    cuts.append(K.pocket(S, wf, rrect(-0.79, 0.79, -0.075, 0.03, 0.02), 0.006, ("baked", BLACK), ("baked", BLACK), rows=6, cols=14))
    for x0, x1, v in ((-0.66, -0.03, 0.06), (0.05, 0.69, 0.05)):
        adds.extend(K.strip(S, wf, [(x0, v), (x1, v + 0.025)], 0.016, 0.012, col=0x111113, base=0.0))

    # Hood shut line, from the cowl round the nose and back.
    hood = [(0.775, 1.42), (0.79, 1.60), (0.785, 1.74), (0.74, 1.90), (0.64, 1.995), (0.42, 2.04), (0.0, 2.05)]
    hood = hood + [(-x, z) for x, z in reversed(hood[:-1])]
    cuts.append(K.groove(S, TOP, hood, step=0.07))

    # Grille: recessed, three slats, no badge.
    gr = rounded([(-0.41, 0.688), (0.41, 0.688), (0.445, 0.862), (-0.445, 0.862)], [0.035] * 4, 1, 4, closed=True)
    cuts.append(K.pocket(S, FRONT, gr, 0.026, ("baked", 0x141416), ("baked", BLACK), rows=8, cols=12))
    for y in (0.73, 0.775, 0.82):
        w = 0.41 + 0.035 * (y - 0.688) / 0.174
        adds.extend(K.strip(S, FRONT, [(-w + 0.02, y), (w - 0.02, y)], 0.016, 0.012, col=0x2c2d31, base=-0.022, step=0.1, taper_ends=0))

    # Tailgate between the lamps: shut line, rear glass, plate recess, handle, third brake light.
    cuts.append(K.groove(S, REAR, rrect(-0.685, 0.685, 0.565, 1.745, 0.05, 3), closed=True, step=0.15))
    cuts2.append(K.pocket(S, REAR, rrect(-0.615, 0.615, 1.13, 1.675, 0.065), 0.012, glass, rub, rows=9, cols=7))
    cuts.append(K.pocket(S, REAR, rrect(-0.285, 0.285, 0.625, 0.795, 0.02), 0.012, paint, paint, rows=6, cols=8))
    cuts.append(K.pocket(S, REAR, rrect(-0.15, 0.15, 0.815, 0.85, 0.012), 0.008, ("baked", BLACK), ("baked", BLACK), rows=5, cols=6))
    cuts2.append(K.pocket(S, REAR, rrect(-0.13, 0.13, 1.697, 1.715, 0.006), 0.006, ("lens_rear", 0xffffff), ("baked", BLACK), rows=4, cols=6))
    p, n = REAR.on(S, 0.0, 0.71)
    adds.extend(plate(p - n * 0.008, n))
    # Rear wiper parked along the bottom of the tailgate glass.
    adds.extend(K.strip(S, REAR, [(0.02, 1.175), (-0.50, 1.215)], 0.016, 0.012, col=0x111113, base=-0.006, step=0.1))
    p, n = REAR.on(S, 0.02, 1.165)
    adds.extend(K.disc(p, n, 0.022, 12, "baked", 0x1a1a1c, thick=0.02))
    return cuts, cuts2, adds


def lerp(a, b, t):
    return a + (b - a) * t


def plate(center, normal):
    # Plain plate, blue strip on the viewer's left (local -z after _orient = viewer's left seen along -normal).
    md = MD()
    md.extend(K.rbox(-0.004, 0.004, -0.056, 0.056, -0.26, 0.26, r=0.006, seg=2, col=0xe6e6e1))
    md.extend(K.rbox(-0.0045, 0.0045, -0.052, 0.052, 0.222, 0.254, r=0.002, seg=1, col=0x2b4c9a))
    return K.transform(md, _orient(Vector(center), normal))


def bumper_cuts(fb, rb):
    F, R = K.Surf(fb), K.Surf(rb)
    cuts_f, adds = [], MD()
    cuts_f.append(K.pocket(F, FRONT, rrect(-0.47, 0.47, 0.27, 0.405, 0.035), 0.022, ("baked", DARK), ("baked", BLACK), rows=8, cols=12))
    for y in (0.315, 0.36):
        adds.extend(K.strip(F, FRONT, [(-0.45, y), (0.45, y)], 0.012, 0.01, col=0x26272b, base=-0.02, step=0.1, taper_ends=0))
    for sx in (1, -1):
        cuts_f.append(K.pocket(F, FRONT, circle(0.665 * sx, 0.345, 0.058, 24), 0.016, ("baked", 0x2a2b2f), ("baked", DARK), rows=8, cols=8))
        p, n = FRONT.on(F, 0.665 * sx, 0.345)
        adds.extend(K.disc(p - n * 0.012, n, 0.04, 16, "baked", 0xdde1e5))
        p, n = REAR.on(R, 0.74 * sx, 0.42)
        adds.extend(K.transform(K.rbox(-0.003, 0.003, -0.012, 0.012, -0.06, 0.06, r=0.004, seg=2, col=0x8c1d22), _orient(p, n)))
    p, n = FRONT.on(F, 0.0, 0.50)
    adds.extend(plate(p + n * 0.003, n))
    return cuts_f, adds


def arch_cutter():
    md = MD()
    for sx in (1, -1):
        for zc in WHEEL_Z:
            ring0, ring1 = [], []
            for i in range(48):
                a = 2 * math.pi * i / 48
                y, z = WHEEL_R + ARCH_R * math.sin(a), zc + ARCH_R * math.cos(a)
                ring0.append((0.52 * sx, y, z))
                ring1.append((1.3 * sx, y, z))
            md.extend(K.loft([ring0, ring1], mat="baked", col=0x101012, cap_steps=1))
    return md


def build_wheel(sx):
    md = MD()
    tyre = [(0.208, -0.088), (0.236, -0.098), (0.29, -0.101), (0.322, -0.093), (0.336, -0.072), (WHEEL_R, -0.04),
            (0.336, -0.012), (0.336, 0.012), (WHEEL_R, 0.04), (0.336, 0.072), (0.322, 0.093), (0.29, 0.101),
            (0.236, 0.098), (0.208, 0.088)]
    t = K.lathe(tyre, 24, col=0x262528, ref=(5, (0, 1)))
    for i, f in enumerate(t.f):
        c = sum((t.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) > 0.33:
            t.c[i] = 0x1d1d1f
    md.extend(t)
    rim = [(0.208, 0.088), (0.199, 0.083), (0.193, 0.062), (0.178, 0.050), (0.158, 0.051), (0.150, 0.056),
           (0.118, 0.060), (0.104, 0.070), (0.068, 0.074), (0.058, 0.083), (0.0, 0.085)]
    md.extend(K.lathe(rim, 24, col=0x2e2f34, ref=(6, (1, 0))))
    md.extend(K.lathe([(0.208, -0.088), (0.0, -0.088)], 12, col=DARK, ref=(0, (-1, 0))))
    for k in range(5):  # lug nuts
        a = 2 * math.pi * k / 5
        nut = K.lathe([(0.0, 0.074), (0.011, 0.074), (0.011, 0.090), (0.0, 0.090)], 6, col=0x3a3b40, ref=(1, (0, 1)))
        md.extend(K.transform(nut, Matrix.Translation((0, 0.085 * math.cos(a), 0.085 * math.sin(a)))))
    md.extend(K.lathe([(0.0, 0.0865), (0.032, 0.0865), (0.034, 0.08)], 13, col=0x34353a, ref=(0, (1, 0))))
    w = K.obj(md, "wheel", closed=False, sharp=40)
    S = K.Surf(w)
    fr = Frame((0, 0, 1), (0, 1, 0), (-1, 0, 0))
    holes = []
    for k in range(8):  # vent holes in the dish
        a = 2 * math.pi * (k + 0.5) / 8
        cz, cy = 0.136 * math.cos(a), 0.136 * math.sin(a)
        hole = []
        for i in range(16):
            b = 2 * math.pi * i / 16
            r1, r2 = 0.024 * math.cos(b), 0.015 * math.sin(b)  # radial x tangential half-axes
            hole.append((cz + r1 * math.cos(a) - r2 * math.sin(a), cy + r1 * math.sin(a) + r2 * math.cos(a)))
        holes.append(K.pocket(S, fr, hole, 0.012, ("baked", 0x0b0b0c), ("baked", 0x1c1c1f), rows=5, cols=3, out=0.02))
    K.cut(w, holes, use_self=False)
    if sx < 0:
        w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
        w.data.flip_normals()
    return w


def build_interior():
    rings = []
    for z in (1.30, 1.0, 0.5, -1.9, -2.02):
        yt, w = Y_TOP(z), W(z)
        half = [(0, 0.78), (w - 0.07, 0.78), (w - 0.06, min(BELT, yt - 0.1)), (w - TUCK(z) - 0.05, yt - 0.07), (0, yt - 0.055)]
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    shell = K.obj(K.loft(rings, mat="interior", col=0xffffff, cap_steps=1), "interior")
    shell.data.flip_normals()  # seen from the inside only
    md = MD()
    seat = 0x3b3d44
    for sx in (1, -1):
        x0, x1 = sorted((0.20 * sx, 0.68 * sx))
        md.extend(K.rbox(x0, x1, 0.80, 0.95, -0.02, 0.48, r=0.05, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.02, x1 - 0.02, 0.93, 1.42, -0.17, -0.03, r=0.05, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.1, x1 - 0.1, 1.44, 1.60, -0.16, -0.06, r=0.04, seg=1, col=seat))
    md.extend(K.rbox(-0.80, 0.80, 0.80, 0.95, -1.16, -0.70, r=0.05, seg=1, col=seat))
    md.extend(K.rbox(-0.78, 0.78, 0.93, 1.40, -1.26, -1.12, r=0.05, seg=1, col=seat))
    md.extend(K.rbox(-0.82, 0.82, 0.86, 1.05, 0.78, 1.22, r=0.06, seg=1, col=0x232428))
    sw = K.lathe([(0.17, -0.012), (0.185, 0.0), (0.17, 0.012), (0.155, 0.0)], 20, col=0x1a1a1d)
    md.extend(K.transform(sw, Matrix.Translation((0.40, 1.10, 0.74)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(25), 4, "Z")))
    return shell, K.obj(md, "cabin", closed=False)


def build_mirrors():
    mm = MD()
    # Housing: lofted rounded sections growing outward and swept back, glass on its rear face.
    for sx in (1, -1):
        rings = []
        for x, zc, yc, hz, hy, r in ((0.90, 1.175, 1.14, 0.035, 0.05, 0.03), (0.93, 1.17, 1.16, 0.055, 0.085, 0.045),
                                     (1.01, 1.16, 1.17, 0.062, 0.10, 0.05), (1.075, 1.145, 1.17, 0.055, 0.095, 0.045)):
            sec = rrect(zc - hz, zc + hz, yc - hy, yc + hy, r, 3)
            rings.append([(x * sx, y, z) for z, y in sec])
        mm.extend(K.loft(rings, mat="baked", col=BLACK, cap_steps=2))
        sec = rrect(1.093, 1.105, 1.08, 1.26, 0.004, 1)
        gx0, gx1 = sorted((0.945 * sx, 1.06 * sx))
        mm.extend(K.rbox(gx0, gx1, 1.085, 1.255, 1.095, 1.103, r=0.004, seg=1, col=0x39414a))
    return K.obj(mm, "mirrors", sharp=50)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.make_materials(GLASS)
    body = build_body()
    S = K.Surf(body)
    fb, rb = build_bumpers()
    cuts, cuts2, adds = body_cuts(S)
    cf, badds = bumper_cuts(fb, rb)
    surfs = [S, K.Surf(fb), K.Surf(rb)]
    adds.extend(badds)
    roof_p, _ = TOP.on(S, 0.0, -0.85)
    rear_p, rear_n = REAR.on(S, 0.0, 1.50)
    print("[minivan] body before cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts)
    print("[minivan] after cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts2)
    print("[minivan] after cuts2", K.tri_count([body]), flush=True)
    K.cut(body, [arch_cutter()])
    K.cut(fb, cf)
    under = K.obj(K.rbox(-0.60, 0.60, 0.20, 0.80, -1.92, 1.80, r=0.02, seg=1, col=0x0e0e10), "under")
    details = K.obj(adds, "details", closed=False, sharp=40)
    shell, cabin = build_interior()
    parts = [body, fb, rb, under, details, shell, cabin, build_mirrors()]
    print("[minivan] tris per part", {o.name: K.tri_count([o]) for o in parts}, flush=True)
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
    K.bake_colors([body] + wheels)
    socks = [
        K.empty("socket_roof", roof_p + Vector((0, 0.004, 0))),
        K.empty("socket_mirror", (0, 1.665, 0.36)),
        K.empty("socket_rear", rear_p + rear_n * 0.014, math.atan2(rear_n.y, -rear_n.z)),
        K.empty("socket_horn", (0, 0.48, 1.98)),
    ]
    objs = [body] + wheels + socks
    print(f"[minivan] tris body {K.tri_count([body])} wheels {K.tri_count(wheels)} total {K.tri_count(objs)}", flush=True)
    for e in socks:
        print("[minivan]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)
    K.to_blender(objs)
    K.export(objs, OUT)
    print(f"[minivan] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "minivan_v2.blend"))
        K.studio([("q_front", (9.0, 2.0, 8.0)), ("side", (15.0, 1.0, 0.0)), ("q_rear", (-8.8, 2.7, -8.4)), ("detail", (3.6, 1.35, 5.6))], RENDER_DIR, "minivan", lens=85)


main()
