# Builds the hatch (a generic early-90s 3-door hot hatch, no badges) with carkit, straight to the vehicle GLB contract
# (src/carModel.ts): body + wheel_FL/FR/RL/RR at the hubs + socket_roof/mirror/rear/horn.
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_hatch.py -- [--render DIR]
#
# Run from the worktree root; writes public/models/vehicles/hatch.glb (--render: studio renders + .blend to DIR).
# Fits the game's hatch envelope (3.80 x 1.76 body, roof 1.316, wheelbase 2.447, wide rear track): short overhangs,
# raked screen, steep tailgate, flared arches, roof lip spoiler, five-window alloys.
import bpy, math, os, sys
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit as K  # noqa: E402
from carkit import MD, Frame, pchip, rounded, rrect, circle, side_frame, FRONT, REAR, TOP  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "hatch.glb")

# ---------------------------------------------------------------- key dimensions (game metres)
Z_NOSE, Z_TAIL = 1.852, -1.866  # body ends (bumpers reach +-1.90)
YB = 0.20
WHEEL_R, WHEEL_W = 0.292, 0.20
WHEELS = (("wheel_FL", 0.714, 1.163), ("wheel_FR", -0.714, 1.163), ("wheel_RL", 0.739, -1.284), ("wheel_RR", -0.739, -1.284))
WHEEL_Z = (1.163, -1.284)
ARCH_R = 0.322

BLACK = 0x1e1e21
RUBBER = 0x121214
DARK = 0x0f0f11
GLASS = 0x1a222b

_ws = lambda z: 1.262 - 0.60 * (z - 0.28)  # windscreen line
_tg = lambda z: 0.89 + 1.5 * (z + 1.75)  # tailgate glass line
# Side profile: top of the section (tail -> tailgate glass -> roof -> windscreen -> hood -> nose).
Y_TOP = pchip([
    (Z_TAIL, 0.555), (-1.862, 0.62), (-1.852, 0.68), (-1.835, 0.74), (-1.812, 0.80), (-1.785, 0.847), (-1.76, 0.876),
    (-1.73, _tg(-1.73)), (-1.64, _tg(-1.64)), (-1.58, _tg(-1.58)), (-1.545, _tg(-1.545)), (-1.515, 1.235),
    (-1.48, 1.262), (-1.43, 1.281), (-1.36, 1.293), (-1.25, 1.301), (-1.0, 1.308), (-0.4, 1.316), (0.0, 1.313), (0.12, 1.305), (0.20, 1.29),
    (0.25, 1.276), (0.30, _ws(0.30)), (0.55, _ws(0.55)), (0.80, _ws(0.80)), (0.875, _ws(0.875)), (0.92, 0.88),
    (0.98, 0.867), (1.15, 0.846), (1.35, 0.815), (1.55, 0.775), (1.68, 0.742), (1.76, 0.712), (1.80, 0.687),
    (1.825, 0.655), (1.84, 0.62), (1.848, 0.58), (Z_NOSE, 0.53),
])
# Plan: half width of the lower body (bulges over both axles for the flared look).
W = pchip([
    (Z_TAIL, 0.74), (-1.862, 0.785), (-1.852, 0.815), (-1.835, 0.838), (-1.80, 0.856), (-1.72, 0.868), (-1.55, 0.876),
    (-1.30, 0.880), (-1.05, 0.874), (-0.8, 0.866), (0.0, 0.862), (0.85, 0.862), (1.15, 0.866), (1.40, 0.858),
    (1.55, 0.842), (1.66, 0.815), (1.74, 0.78), (1.79, 0.745), (1.82, 0.71), (1.84, 0.675), (Z_NOSE, 0.635),
])
# Greenhouse/hood inset from W (tumblehome), top corner radius, crown, belt.
TUCK = pchip([(Z_TAIL, 0.075), (-1.80, 0.085), (-1.74, 0.16), (-1.62, 0.20), (0.70, 0.20), (0.92, 0.075), (Z_NOSE, 0.06)])
R_TOP = pchip([(Z_TAIL, 0.07), (-1.78, 0.08), (-1.65, 0.13), (0.30, 0.13), (0.85, 0.09), (1.0, 0.07), (Z_NOSE, 0.07)])
CROWN = pchip([(Z_TAIL, 0.03), (-1.7, 0.04), (-1.4, 0.035), (0.3, 0.035), (0.9, 0.03), (Z_NOSE, 0.025)])
BELT = pchip([(-1.3, 0.832), (0.8, 0.802)])


def lerp(a, b, t):
    return a + (b - a) * t


def half_ring(z):
    # Section, left half, bottom centre -> top centre (fixed point count).
    yt, w = Y_TOP(z), W(z)
    ysh = min(BELT(z), yt - 0.07)
    ybu = min(0.47, (YB + ysh) / 2)
    wt = w - TUCK(z)
    # The crown ends in a flat tangent at the centreline, so the mirrored halves meet without a ridge.
    pts = [(0, YB), (w - 0.05, YB), (w, ybu), (w - 0.015, ysh), (wt, yt - CROWN(z)), (wt * 0.45, yt), (0, yt)]
    radii = [0, 0.06, 0.6, 0.03, R_TOP(z), 1.5, 0]
    return rounded(pts, radii, [1, 2, 3, 4, 2, 1], [0, 2, 3, 2, 4, 2, 0])


def stations():
    zs = [Z_NOSE, 1.851, 1.849, 1.846, 1.842, 1.836, 1.828, 1.818, 1.805, 1.79, 1.77, 1.745, 1.715, 1.68, 1.64, 1.59,
          1.53, 1.46, 1.38, 1.29, 1.20, 1.10, 1.02, 0.96, 0.92, 0.88, 0.82, 0.72, 0.60, 0.48, 0.38, 0.31, 0.25, 0.19,
          0.11, -0.10, -0.45, -0.75, -0.95, -1.12, -1.26, -1.35, -1.41, -1.45, -1.48, -1.505, -1.53, -1.57, -1.63,
          -1.69, -1.735, -1.765, -1.79, -1.81, -1.828, -1.842, -1.852, -1.859, -1.8635, Z_TAIL]
    return sorted(zs, reverse=True)


def build_body():
    rings = []
    for z in stations():
        h = half_ring(z)
        full = h + [(-x, y) for x, y in reversed(h[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    return K.obj(K.loft(rings, bow0=0.012, bow1=0.015, cap_steps=1), "body", sharp=40)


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
    paint = dict(mat="paint", col=K.PAINT)
    fp = [(-0.08, 0.19), (0.012, 0.19), (0.034, 0.23), (0.042, 0.33), (0.040, 0.43), (0.030, 0.495), (0.012, 0.528), (-0.08, 0.535)]
    front = rounded(fp, [0.01, 0.02, 0.05, 0.25, 0.08, 0.04, 0.02, 0.01], 1, [1, 2, 2, 2, 2, 2, 1, 1], closed=True)
    rp = [(-0.08, 0.19), (0.008, 0.19), (0.030, 0.225), (0.036, 0.33), (0.032, 0.47), (0.014, 0.54), (-0.08, 0.548)]
    rear = rounded(rp, [0.01, 0.02, 0.05, 0.2, 0.06, 0.02, 0.01], 1, [1, 2, 2, 2, 2, 1, 1], closed=True)
    fb = K.obj(K.sweep(plan_path(1.38, True), front, **paint), "bumper_f", sharp=50)
    rb = K.obj(K.sweep(plan_path(-1.52, False), rear, **paint), "bumper_r", sharp=50)
    # Black lower lip under both bumpers.
    lp = [(-0.07, 0.170), (0.028, 0.170), (0.034, 0.182), (0.02, 0.195), (-0.07, 0.195)]
    fl = K.obj(K.sweep(plan_path(1.40, True), lp, col=BLACK), "lip_f", sharp=50)
    rlp = [(-0.07, 0.172), (0.022, 0.172), (0.026, 0.19), (-0.07, 0.195)]
    rl = K.obj(K.sweep(plan_path(-1.54, False), rlp, col=BLACK), "lip_r", sharp=50)
    return fb, rb, fl, rl


# ---------------------------------------------------------------- body details
def windscreen_frame():
    n = Vector((0, 1.0, 0.6)).normalized()
    t = Vector((0, 0.6, -1.0)).normalized()
    return Frame((1, 0, 0), t, -n, origin=(0, _ws(0.90), 0.90))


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


def lip_section(w, h):
    return [(-w, 0), (w, 0), (w * 0.8, h * 0.75), (0, h), (-w * 0.8, h * 0.75)]


def body_cuts(S):
    glass = ("glass", GLASS)
    rub = ("baked", RUBBER)
    blk = ("baked", 0x18181b)
    paint = ("paint", K.PAINT)
    cuts, cuts2, adds = [], [], MD()
    for sx in (1, -1):
        sf = side_frame(sx)
        # Greenhouse: black frame + B-pillar band, then the glass in recesses with a rubber reveal.
        # The front edge follows the A-pillar about 8 cm under the section top; closer, the side projection grazes
        # the roof fillet and shreds. The black sail at its base carries the mirror.
        band = [(0.86, BELT(0.86) - 0.01), (0.86, 0.83), (0.70, 0.925), (0.50, 1.045), (0.30, 1.165), (0.14, 1.232),
                (-0.97, 1.236), (-1.245, 0.855), (-1.245, BELT(-1.245) - 0.008)]
        band = rounded(band, [0.01, 0.03, 0.1, 0.2, 0.2, 0.08, 0.17, 0.03, 0.01], 1, [4, 4, 2, 2, 2, 4, 4, 4, 4], closed=True)
        cuts.append(K.pocket(S, sf, band, 0.004, blk, blk, rows=9, cols=10))
        fw = rounded([(0.70, BELT(0.70) + 0.012), (0.62, 0.952), (0.45, 1.057), (0.28, 1.158), (0.13, 1.22),
                      (-0.392, 1.22), (-0.392, BELT(-0.392) + 0.012)],
                     [0.02, 0.1, 0.2, 0.2, 0.06, 0.025, 0.02], 1, [4, 2, 2, 2, 4, 4, 4], closed=True)
        cuts2.append(K.pocket(S, sf, fw, 0.012, glass, rub, rows=8, cols=6))
        rw = rounded([(-0.492, BELT(-0.492) + 0.012), (-0.492, 1.22), (-0.97, 1.22), (-1.222, BELT(-1.222) + 0.02)],
                     [0.02, 0.025, 0.16, 0.04], 1, 5, closed=True)
        cuts2.append(K.pocket(S, sf, rw, 0.012, glass, rub, rows=8, cols=6))
        # Door shut lines, sill line.
        for pts in ([(0.772, 0.245), (0.78, 0.55), (0.79, BELT(0.79) - 0.005)], [(-0.445, 0.245), (-0.445, BELT(-0.445) - 0.005)]):
            cuts.append(K.groove(S, sf, pts, step=0.1))
        # Flush pull handle in a shallow finger recess.
        p, n = sf.on(S, -0.29, 0.735)
        hd = K.rbox(-0.01, 0.01, -0.011, 0.011, -0.065, 0.065, r=0.009, seg=2, col=BLACK)
        adds.extend(K.transform(hd, _orient(p + n * 0.004, n)))
        cuts.append(K.pocket(S, sf, rrect(-0.37, -0.21, 0.705, 0.765, 0.025), 0.006, paint, paint, rows=6, cols=6))
        # Amber side repeater on the front wing.
        cuts2.append(K.pocket(S, sf, rrect(0.93, 0.985, 0.655, 0.682, 0.012), 0.006, ("baked", 0xe39a3a), blk, rows=4, cols=4))
        # Flared arch lips; the ends that would sit under the bumpers are left off.
        for zc, a0, a1 in ((WHEEL_Z[0], 40, 192), (WHEEL_Z[1], -12, 142)):
            R = ARCH_R + 0.022
            arc = [(zc + R * math.cos(a), WHEEL_R + R * math.sin(a)) for a in
                   [math.radians(a0 + (a1 - a0) * i / 20) for i in range(21)]]
            adds.extend(K.tube(S, sf, arc, lip_section(0.034, 0.02), step=0.045, base=-0.004, mat="paint", col=K.PAINT,
                               taper_ends=3))
        # Tail lamp on the body corner, beside the tailgate: red, amber band, reversing white.
        df = diag(-0.6 * sx, 0.8)
        ui, uo = sorted((u_of(df, 0.625 * sx, Z_TAIL), u_of(df, 0.872 * sx, -1.74)))
        cuts.append(K.pocket(S, df, rrect(ui, uo, 0.575, 0.855, 0.03), 0.012, ("lens_rear", 0xffffff), blk, rows=9, cols=7))
        cuts2.append(K.pocket(S, df, rrect(ui + 0.01, uo - 0.01, 0.70, 0.75, 0.008), 0.016, ("baked", 0xe0902e), blk, rows=5, cols=6))
        cuts2.append(K.pocket(S, df, rrect(ui + 0.01, uo - 0.01, 0.59, 0.66, 0.012), 0.016, ("baked", 0xe8e6e1), blk, rows=5, cols=6))
        # Headlamp: wide rounded rectangle wrapping the corner; grey housing, lit reflector, clear corner.
        hf = diag(-0.6 * sx, -0.8)
        u_in, u_out = u_of(hf, 0.285 * sx, Z_NOSE), u_of(hf, 0.775 * sx, 1.74)
        U = lambda f: lerp(u_in, u_out, f)
        hl = rounded([(U(0.0), 0.545), (U(0.0), 0.676), (U(1.0), 0.684), (U(1.0), 0.556)], [0.045, 0.045, 0.05, 0.05], 1, 4, closed=True)
        cuts.append(K.pocket(S, hf, hl, 0.012, ("baked", 0xd3d7db), ("baked", 0x3a3d43), rows=7, cols=9))
        # Two chrome reflector bowls behind the clear lens, each with a small lit core.
        for f0, f1 in ((0.05, 0.40), (0.45, 0.76)):
            bowl = rounded([(U(f0), 0.562), (U(f0), 0.658), (U(f1), 0.664), (U(f1), 0.567)], 0.042, 1, 3, closed=True)
            cuts2.append(K.pocket(S, hf, bowl, 0.03, ("baked", 0xaeb4bb), ("baked", 0x6d737b), rows=6, cols=6))
            p, n = hf.on(S, U((f0 + f1) / 2), 0.613)
            adds.extend(K.disc(p - n * 0.029, n, 0.027 if f0 < 0.3 else 0.023, 12, "lens_front", thick=0.006))
        # Clear outer corner with a small amber bulb behind it.
        ind = rounded([(U(0.80), 0.572), (U(0.80), 0.600), (U(0.95), 0.603), (U(0.95), 0.576)], 0.01, 1, 2, closed=True)
        cuts2.append(K.pocket(S, hf, ind, 0.024, ("baked", 0xe39a3a), ("baked", 0x8d939b), rows=4, cols=4))
        # Body-colour side moulding along the door.
        adds.extend(K.strip(S, sf, [(0.74, 0.452), (-1.0, 0.462)], 0.034, 0.006, col=K.PAINT, mat="paint", step=0.2))
    cuts.append(K.groove(S, side_frame(-1), circle(-1.47, 0.70, 0.058, 28), closed=True, step=0.02))  # fuel flap

    # Windscreen with a black cowl under it, parked wipers.
    wf = windscreen_frame()
    ws = rounded([(-0.665, 0.03), (0.665, 0.03), (0.56, 0.705), (-0.56, 0.705)], [0.05, 0.05, 0.08, 0.08], 1, 5, closed=True)
    cuts2.append(K.pocket(S, wf, ws, 0.012, glass, rub, rows=8, cols=7))
    cuts.append(K.pocket(S, wf, rrect(-0.69, 0.69, -0.07, 0.028, 0.02), 0.006, ("baked", BLACK), ("baked", BLACK), rows=4, cols=10))
    for x0, x1, v in ((-0.58, -0.04, 0.055), (0.06, 0.60, 0.045)):
        adds.extend(K.strip(S, wf, [(x0, v), (x1, v + 0.022)], 0.014, 0.011, col=0x111113, base=0.0))

    # Hood shut line, from the cowl along the wing tops and across above the lamps.
    hood = [(0.70, 0.95), (0.735, 1.20), (0.725, 1.62), (0.62, 1.770), (0.0, 1.776)]
    hood = hood + [(-x, z) for x, z in reversed(hood[:-1])]
    hood = rounded(hood, [0, 0.3, 0.12, 0.12, 0.5, 0.12, 0.12, 0.3, 0], 2, 4)
    cuts.append(K.groove(S, TOP, hood, step=0.05))

    # Grille: thin recessed slot between the headlamps, one slat, no badge.
    gr = rounded([(-0.265, 0.585), (0.265, 0.585), (0.27, 0.632), (-0.27, 0.632)], [0.018] * 4, 1, 3, closed=True)
    cuts.append(K.pocket(S, FRONT, gr, 0.022, ("baked", 0x141416), ("baked", BLACK), rows=4, cols=9))
    adds.extend(K.strip(S, FRONT, [(-0.25, 0.608), (0.25, 0.608)], 0.012, 0.01, col=0x2c2d31, base=-0.02, step=0.1, taper_ends=0))

    # Tailgate between the lamps: shut line, rear glass, plate recess, handle, wiper.
    cuts.append(K.groove(S, REAR, rrect(-0.608, 0.608, 0.556, 1.25, 0.05, 3), closed=True, step=0.12))
    rg = rounded([(-0.578, 0.922), (0.578, 0.922), (0.515, 1.232), (-0.515, 1.232)], [0.05, 0.05, 0.07, 0.07], 1, 5, closed=True)
    cuts2.append(K.pocket(S, REAR, rg, 0.012, glass, rub, rows=8, cols=6))
    cuts.append(K.pocket(S, REAR, rrect(-0.285, 0.285, 0.612, 0.762, 0.02), 0.012, paint, paint, rows=5, cols=6))
    cuts.append(K.pocket(S, REAR, rrect(-0.16, 0.16, 0.782, 0.812, 0.012), 0.008, ("baked", BLACK), ("baked", BLACK), rows=5, cols=6))
    p, n = REAR.on(S, 0.0, 0.687)
    adds.extend(plate(p - n * 0.008, n))
    adds.extend(K.strip(S, REAR, [(0.02, 0.965), (-0.43, 1.0)], 0.014, 0.011, col=0x111113, base=-0.006, step=0.1))
    p, n = REAR.on(S, 0.02, 0.958)
    adds.extend(K.disc(p, n, 0.02, 12, "baked", 0x1a1a1c, thick=0.02))
    return cuts, cuts2, adds


def plate(center, normal):
    # Plain plate, blue strip on the viewer's left (local -z after _orient = viewer's left seen along -normal).
    md = MD()
    md.extend(K.rbox(-0.004, 0.004, -0.056, 0.056, -0.26, 0.26, r=0.006, seg=2, col=0xe6e6e1))
    md.extend(K.rbox(-0.0045, 0.0045, -0.052, 0.052, 0.222, 0.254, r=0.002, seg=1, col=0x2b4c9a))
    return K.transform(md, _orient(Vector(center), normal))


def bumper_cuts(fb, rb):
    F, R = K.Surf(fb), K.Surf(rb)
    cuts_f, cuts_r, adds = [], [], MD()
    # Front: wide lower intake with two slats, square fog lamps at the ends, crease under the plate.
    cuts_f.append(K.pocket(F, FRONT, rounded([(-0.43, 0.215), (0.43, 0.215), (0.40, 0.322), (-0.40, 0.322)], 0.03, 1, 3, closed=True),
                           0.024, ("baked", DARK), ("baked", BLACK), rows=6, cols=9))
    for y in (0.248, 0.285):
        adds.extend(K.strip(F, FRONT, [(-0.41, y), (0.41, y)], 0.012, 0.01, col=0x26272b, base=-0.02, step=0.1, taper_ends=0))
    for sx in (1, -1):
        cuts_f.append(K.pocket(F, FRONT, rrect(0.535 * sx - 0.075, 0.535 * sx + 0.075, 0.232, 0.31, 0.02), 0.016,
                               ("baked", 0xd9dde0), ("baked", DARK), rows=5, cols=5))
        p, n = FRONT.on(F, 0.535 * sx, 0.271)
        adds.extend(K.disc(p - n * 0.013, n, 0.026, 16, "lens_front"))
        p, n = REAR.on(R, 0.70 * sx, 0.40)
        adds.extend(K.transform(K.rbox(-0.003, 0.003, -0.012, 0.012, -0.06, 0.06, r=0.004, seg=2, col=0x8c1d22), _orient(p, n)))
    p, n = FRONT.on(F, 0.0, 0.405)
    adds.extend(plate(p + n * 0.003, n))
    # Rear: rubbing insert, dark diffuser band with an exhaust tip on the right.
    adds.extend(K.strip(R, REAR, [(-0.56, 0.40), (0.56, 0.40)], 0.05, 0.008, col=0x2a2b2f, step=0.2, taper_ends=0))
    cuts_r.append(K.pocket(R, REAR, rrect(-0.56, 0.56, 0.20, 0.265, 0.02), 0.014, ("baked", DARK), ("baked", BLACK), rows=4, cols=9))
    p, n = REAR.on(R, -0.42, 0.232)
    tip = K.lathe([(0.0, -0.02), (0.03, -0.02), (0.034, 0.0), (0.034, 0.03), (0.027, 0.03), (0.027, -0.012), (0.0, -0.012)], 16, col=0x8a8d92)
    adds.extend(K.transform(tip, Matrix.Translation(p - n * 0.012) @ Matrix.Rotation(math.radians(-90), 4, "Y")))
    return cuts_f, cuts_r, adds


def arch_cutter():
    md = MD()
    for sx in (1, -1):
        for zc in WHEEL_Z:
            ring0, ring1 = [], []
            for i in range(48):
                a = 2 * math.pi * i / 48
                y, z = WHEEL_R + ARCH_R * math.sin(a), zc + ARCH_R * math.cos(a)
                ring0.append((0.55 * sx, y, z))
                ring1.append((1.3 * sx, y, z))
            md.extend(K.loft([ring0, ring1], mat="baked", col=0x101012, cap_steps=1))
    return md


def build_wheel(sx):
    # Dished five-spoke alloy: bright lip, barrel, spokes sinking from the lip into the dish and rising to a raised
    # hub, open gaps showing the brake disc behind.
    md = MD()
    tyre = [(0.198, -0.092), (0.225, -0.102), (0.262, -0.102), (0.284, -0.090), (WHEEL_R, -0.055), (0.291, 0.0),
            (WHEEL_R, 0.055), (0.284, 0.090), (0.262, 0.102), (0.225, 0.102), (0.198, 0.092)]
    t = K.lathe(tyre, 24, col=0x262528, ref=(4, (0, 1)))
    for i, f in enumerate(t.f):
        c = sum((t.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) > 0.284:
            t.c[i] = 0x1b1b1d
    md.extend(t)
    silver, lip_col = 0xc9cdd2, 0xe6e9ec
    lip = K.lathe([(0.198, 0.092), (0.204, 0.097), (0.202, 0.104), (0.192, 0.104), (0.186, 0.097)], 24, col=lip_col, ref=(1, (1, 0)))
    md.extend(lip)
    md.extend(K.lathe([(0.186, 0.097), (0.186, -0.06), (0.0, -0.06)], 24, col=0x55595e, ref=(0, (0, -1))))
    # Brake disc and dark hub hat behind the spokes.
    md.extend(K.lathe([(0.16, -0.005), (0.16, 0.012), (0.07, 0.012), (0.07, 0.03), (0.0, 0.03)], 16, col=0x3c3f43, ref=(1, (1, 0))))
    # Raised hub with four nuts and a centre cap.
    md.extend(K.lathe([(0.066, 0.06), (0.066, 0.088), (0.060, 0.097), (0.0, 0.099)], 20, col=silver, ref=(0, (0, 1))))
    for k in range(4):
        a = 2 * math.pi * (k + 0.5) / 4
        nut = K.lathe([(0.0, 0.097), (0.0085, 0.097), (0.0085, 0.108), (0.0, 0.108)], 6, col=0x8c9096, ref=(1, (0, 1)))
        md.extend(K.transform(nut, Matrix.Translation((0, 0.040 * math.cos(a), 0.040 * math.sin(a)))))
    md.extend(K.lathe([(0.0, 0.106), (0.021, 0.105), (0.023, 0.098)], 14, col=0xa9adb3, ref=(0, (1, 0))))
    body = K.obj(md, "wheel_l", closed=False)
    # Spokes: lofted along the radius; face follows the concave dish, width grows toward the lip.
    sp = MD()
    face_x = pchip([(0.05, 0.092), (0.075, 0.086), (0.11, 0.074), (0.15, 0.078), (0.175, 0.088), (0.195, 0.095)])
    for k in range(5):
        a = 2 * math.pi * k / 5 + math.pi / 2
        R, T = Vector((0, math.cos(a), math.sin(a))), Vector((0, -math.sin(a), math.cos(a)))
        rings = []
        for r in (0.05, 0.075, 0.11, 0.15, 0.175, 0.195):
            hw = lerp(0.021, 0.046, (r - 0.05) / 0.145)
            fx, d = face_x(r), 0.026
            sec = [(-hw, fx), (-hw * 0.6, fx + 0.003), (hw * 0.6, fx + 0.003), (hw, fx), (hw * 1.15, fx - d), (-hw * 1.15, fx - d)]
            rings.append([Vector((x, 0, 0)) + R * r + T * q for q, x in sec])
        sp.extend(K.loft(rings, cap_steps=1, mat="baked", col=silver))
    spokes = K.obj(sp, "spokes", closed=True)
    att = spokes.data.attributes["fcol"]
    for p in spokes.data.polygons:
        if p.normal.x < 0.6:
            att.data[p.index].value = 0x8f949a
    w = K.obj(K.join([body, spokes], "wheel"), "wheel", closed=False, sharp=40)
    bpy.data.objects.remove(body)
    bpy.data.objects.remove(spokes)
    if sx < 0:
        w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
        w.data.flip_normals()
    return w


def build_interior():
    rings = []
    for z in (0.86, 0.6, 0.3, 0.0, -1.0, -1.45, -1.62):
        yt, w = Y_TOP(z), W(z)
        half = [(0, 0.50), (w - 0.07, 0.50), (w - 0.06, min(BELT(z), yt - 0.1)), (w - TUCK(z) - 0.05, yt - 0.07), (0, yt - 0.055)]
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    shell = K.obj(K.loft(rings, mat="interior", col=0xffffff, cap_steps=1), "interior")
    shell.data.flip_normals()  # seen from the inside only
    md = MD()
    seat = 0x3b3d44
    for sx in (1, -1):
        x0, x1 = sorted((0.17 * sx, 0.62 * sx))
        md.extend(K.rbox(x0, x1, 0.50, 0.62, -0.30, 0.18, r=0.05, seg=1, col=seat))
        # Backrest leaning back, bolstered sides, headrest.
        back = K.rbox(x0 + 0.02, x1 - 0.02, 0.0, 0.56, -0.07, 0.07, r=0.05, seg=1, col=seat)
        md.extend(K.transform(back, Matrix.Translation((0, 0.58, -0.30)) @ Matrix.Rotation(math.radians(-14), 4, "X")))
        hr = K.rbox(x0 + 0.12, x1 - 0.12, 0.0, 0.14, -0.05, 0.05, r=0.04, seg=1, col=seat)
        md.extend(K.transform(hr, Matrix.Translation((0, 1.15, -0.45)) @ Matrix.Rotation(math.radians(-14), 4, "X")))
    md.extend(K.rbox(-0.70, 0.70, 0.50, 0.62, -1.10, -0.68, r=0.05, seg=1, col=seat))
    back = K.rbox(-0.68, 0.68, 0.0, 0.46, -0.06, 0.06, r=0.05, seg=1, col=seat)
    md.extend(K.transform(back, Matrix.Translation((0, 0.60, -1.14)) @ Matrix.Rotation(math.radians(-18), 4, "X")))
    md.extend(K.rbox(-0.78, 0.78, 0.66, 0.86, 0.50, 0.86, r=0.06, seg=1, col=0x232428))
    sw = K.lathe([(0.17, -0.012), (0.185, 0.0), (0.17, 0.012), (0.155, 0.0)], 20, col=0x1a1a1d)
    md.extend(K.transform(sw, Matrix.Translation((0.37, 0.92, 0.42)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(25), 4, "Z")))
    return shell, K.obj(md, "cabin", closed=False)


def build_mirrors():
    mm = MD()
    # Painted housing: lofted rounded sections growing outward and swept back, glass on the rear face.
    for sx in (1, -1):
        rings = []
        for x, zc, yc, hz, hy, r in ((0.73, 0.755, 0.905, 0.03, 0.035, 0.02), (0.84, 0.75, 0.92, 0.05, 0.055, 0.035),
                                     (0.90, 0.735, 0.93, 0.058, 0.066, 0.04), (0.955, 0.725, 0.93, 0.05, 0.06, 0.035)):
            sec = rrect(zc - hz, zc + hz, yc - hy, yc + hy, r, 3)
            rings.append([(x * sx, y, z) for z, y in sec])
        mm.extend(K.loft(rings, mat="paint", col=K.PAINT, cap_steps=2))
        gx0, gx1 = sorted((0.865 * sx, 0.945 * sx))
        mm.extend(K.rbox(gx0, gx1, 0.875, 0.985, 0.671, 0.679, r=0.004, seg=1, col=0x39414a))
    return K.obj(mm, "mirrors", sharp=50)


def build_spoiler(S):
    # Roof lip spoiler: an airfoil-ish blade rooted in the roof's trailing edge, overhanging the tailgate glass.
    rings = []
    xs = [-0.64, -0.62, -0.58, -0.5, -0.3, 0.0, 0.3, 0.5, 0.58, 0.62, 0.64]
    for x in xs:
        h0 = TOP.on(S, x, -1.35)[0].y
        k = 1.0 - 0.35 * smooth_edge(abs(x))
        sec = [(-1.32, h0 - 0.014), (-1.38, h0 + 0.011 * k), (-1.50, h0 + 0.010 * k), (-1.598, h0 - 0.020 * k),
               (-1.606, h0 - 0.031 * k), (-1.52, h0 - 0.030 * k), (-1.43, h0 - 0.034)]
        sec = rounded(sec, [0.01, 0.04, 0.08, 0.006, 0.006, 0.05, 0.02], 1, 2, closed=True)
        rings.append([(x, y, z) for z, y in sec])
    md = K.loft(rings, bow0=0.004, bow1=0.004, cap_steps=2)
    # Third brake light in the blade's trailing face.
    md.extend(K.rbox(-0.11, 0.11, Y_TOP(-1.35) - 0.03, Y_TOP(-1.35) - 0.02, -1.606, -1.598, r=0.003, seg=1, mat="lens_rear", col=0xffffff))
    return K.obj(md, "spoiler", sharp=45)


def smooth_edge(ax):
    return K.smoothstep(0.52, 0.64, ax)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.make_materials(GLASS)
    body = build_body()
    S = K.Surf(body)
    fb, rb, fl, rl = build_bumpers()
    cuts, cuts2, adds = body_cuts(S)
    cf, cr, badds = bumper_cuts(fb, rb)
    surfs = [S, K.Surf(fb), K.Surf(rb)]
    adds.extend(badds)
    spoiler = build_spoiler(S)
    roof_p, _ = TOP.on(S, 0.0, -0.375)
    rear_p, rear_n = REAR.on(S, 0.0, 1.136)
    print("[hatch] body before cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts)
    print("[hatch] after cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts2)
    print("[hatch] after cuts2", K.tri_count([body]), flush=True)
    K.cut(body, [arch_cutter()])
    K.cut(fb, cf + [arch_cutter()])
    K.cut(rb, cr + [arch_cutter()])
    K.cut(fl, [arch_cutter()])
    K.cut(rl, [arch_cutter()])
    under = K.obj(K.rbox(-0.60, 0.60, 0.18, 0.50, -1.60, 1.60, r=0.02, seg=1, col=0x0e0e10), "under")
    details = K.obj(adds, "details", closed=False, sharp=40)
    shell, cabin = build_interior()
    parts = [body, fb, rb, fl, rl, under, details, shell, cabin, build_mirrors(), spoiler]
    print("[hatch] tris per part", {o.name: K.tri_count([o]) for o in parts}, flush=True)
    md = K.join(parts, "body")
    for o in parts:
        bpy.data.objects.remove(o)
    body = K.obj(md, "body", closed=False, sharp=40)
    wheels = []
    for name, x, z in WHEELS:
        w = build_wheel(1 if x > 0 else -1)
        w.name = w.data.name = name
        w.location = Vector((x, WHEEL_R, z))
        wheels.append(w)
    for o in [body] + wheels:
        K.shade(o)
    K.keep_normals(body, surfs)
    K.bake_colors([body] + wheels)
    socks = [
        K.empty("socket_roof", roof_p + Vector((0, 0.004, 0))),
        K.empty("socket_mirror", (0, 1.187, 0.195)),
        K.empty("socket_rear", rear_p + rear_n * 0.014, math.atan2(rear_n.y, -rear_n.z)),
        K.empty("socket_horn", (0, 0.33, 1.86)),
    ]
    objs = [body] + wheels + socks
    print(f"[hatch] tris body {K.tri_count([body])} wheels {K.tri_count(wheels)} total {K.tri_count(objs)}", flush=True)
    for e in socks:
        print("[hatch]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)
    K.to_blender(objs)
    K.export(objs, OUT)
    print(f"[hatch] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "hatch_v2.blend"))
        K.studio([("q_front", (7.6, 1.9, 6.6)), ("side", (13.0, 0.9, 0.0)), ("q_rear", (-7.4, 2.5, -7.0)),
                  ("detail", (3.0, 1.15, 4.3)), ("chase", (0.0, 4.0, -10.0))], RENDER_DIR, "hatch",
                 paint_hex=0xd23b3b, lens=85, target=(0, 0.62, 0.0))


main()
