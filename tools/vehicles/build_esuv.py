# Builds the electric SUV ("esuv", a generic coupe-crossover EV, no badges) with carkit, straight to the vehicle GLB
# contract (src/carModel.ts): body + wheel_FL/FR/RL/RR at the hubs + socket_roof/mirror/rear/horn.
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_esuv.py -- [--render DIR]
#
# Run from the worktree root; writes public/models/vehicles/esuv.glb (--render: studio renders + .blend to DIR).
# Shape language: closed smooth nose with a full-width LED bar, fastback roofline, black canopy (A/B pillars, roof,
# rear glass) over body-coloured C-pillars, black arch and sill cladding, full-width rear light bar, flush handles.
import bpy, math, os, sys
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit as K  # noqa: E402
from carkit import MD, Frame, pchip, rounded, rrect, circle, side_frame, FRONT, REAR, TOP  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "esuv.glb")

# ---------------------------------------------------------------- key dimensions (game metres)
Z_NOSE, Z_TAIL = 2.278, -2.284  # cap planes; the bowed caps reach about +-2.30
WHEEL_R, WHEEL_X = 0.381, 0.819
WHEEL_Z = (1.424, -1.376)
ARCH_R = 0.452

BLACK = 0x1b1c1f  # cladding plastic
GLOSS = 0x111215  # gloss-black canopy / trim
RUBBER = 0x0f0f11
GLASS = 0x161c24

_ws = lambda z: 1.135 + 0.5 * (1.13 - z)  # windscreen line (26.6 deg)
_rg = lambda z: 1.236 + 0.335 * (z + 1.96)  # rear glass line (18.5 deg)
Y_TOP = pchip([
    (Z_TAIL, 1.118), (-2.281, 1.142), (-2.275, 1.163), (-2.264, 1.181), (-2.246, 1.195), (-2.215, 1.205),
    (-2.16, 1.212), (-2.09, 1.217), (-2.02, 1.224), (-1.96, _rg(-1.96)), (-1.80, _rg(-1.80)), (-1.55, _rg(-1.55)),
    (-1.30, _rg(-1.30)), (-1.12, 1.514), (-0.95, 1.545), (-0.70, 1.569), (-0.40, 1.583), (-0.20, 1.585),
    (0.02, 1.578), (0.16, 1.562), (0.27, 1.540), (0.36, _ws(0.36)), (0.60, _ws(0.60)), (0.90, _ws(0.90)),
    (1.06, _ws(1.06)), (1.13, 1.133), (1.22, 1.121), (1.40, 1.106), (1.60, 1.088), (1.80, 1.060), (1.95, 1.028),
    (2.06, 0.992), (2.14, 0.957), (2.20, 0.922), (2.235, 0.897), (2.256, 0.877), (2.268, 0.858), (2.275, 0.836),
    (Z_NOSE, 0.81),
])
# Plan: half width at the shoulder.
W = pchip([
    (Z_TAIL, 0.53), (-2.282, 0.585), (-2.276, 0.635), (-2.264, 0.68), (-2.245, 0.72), (-2.21, 0.765), (-2.15, 0.818),
    (-2.06, 0.87), (-1.95, 0.912), (-1.82, 0.938), (-1.66, 0.952), (-1.45, 0.957), (1.55, 0.957), (1.72, 0.952),
    (1.85, 0.937), (1.96, 0.91), (2.06, 0.872), (2.14, 0.826), (2.20, 0.772), (2.24, 0.714), (2.262, 0.66),
    (2.273, 0.605), (Z_NOSE, 0.545),
])
# Half width of the top corner (hood edge / roof edge / deck edge).
WT = pchip([
    (Z_TAIL, 0.44), (-2.27, 0.53), (-2.24, 0.60), (-2.18, 0.66), (-2.08, 0.70), (-1.96, 0.715), (-1.5, 0.69),
    (-1.0, 0.655), (-0.4, 0.645), (0.30, 0.645), (0.70, 0.73), (1.10, 0.80), (1.40, 0.815), (1.80, 0.80),
    (2.05, 0.74), (2.17, 0.66), (2.24, 0.56), (2.27, 0.48), (Z_NOSE, 0.43),
])
YB = pchip([(Z_NOSE, 0.30), (2.20, 0.278), (2.05, 0.252), (1.85, 0.232), (1.55, 0.222), (-1.1, 0.222), (-1.55, 0.236),
            (-1.85, 0.27), (-2.05, 0.32), (-2.20, 0.36), (Z_TAIL, 0.385)])
SH = pchip([(Z_NOSE, 0.78), (2.0, 0.86), (1.4, 0.895), (0.0, 0.915), (-1.5, 0.945), (Z_TAIL, 0.975)])
CLAD = pchip([(Z_NOSE, 0.34), (1.95, 0.36), (1.45, 0.42), (0.9, 0.445), (-0.9, 0.465), (-1.45, 0.50), (-1.9, 0.53), (Z_TAIL, 0.53)])
R_TOP = pchip([(-2.3, 0.05), (-2.1, 0.10), (-1.6, 0.15), (0.3, 0.15), (1.1, 0.11), (2.3, 0.08)])
CROWN = pchip([(-2.3, 0.012), (-1.9, 0.03), (0.3, 0.04), (1.1, 0.03), (2.3, 0.02)])
CREASE = pchip([(Z_NOSE, 0.52), (1.9, 0.54), (1.0, 0.575), (-0.9, 0.625), (-1.5, 0.66), (Z_TAIL, 0.68)])  # lower-door crease
BELT = pchip([(1.10, 1.105), (0.0, 1.135), (-1.0, 1.168), (-1.55, 1.195)])  # glass line (DLO bottom)

# rounded() control layout of the half section; the cladding point sits on the straight lower flank (no turn), its
# duplicate fillet point is dropped so every ring keeps the same count.
_NSEG = [1, 2, 2, 2, 4, 3]
_NARC = [0, 2, 0, 2, 2, 3, 0]
J_CLAD = _NSEG[0] + _NSEG[1] + _NARC[1] + 1
# First point of the top-corner fillet (A-pillar / roof edge) in the half section.
J_TOP = J_CLAD + _NSEG[2] + (2 + _NARC[3]) + (_NSEG[3] - 1) + (2 + _NARC[4]) + (_NSEG[4] - 1)
Z_RAIL = (1.12, -0.88)  # the top corner is gloss black between these stations (A-pillars + roof rails)


def half_ring(z):
    # Section, left half, bottom centre -> top centre (fixed point count).
    yt, w, wt, yb = Y_TOP(z), W(z), WT(z), YB(z)
    ysh = min(SH(z), yt - 0.075)
    ylow = max(yb + 0.16, min(CREASE(z), ysh - 0.12))
    yc = max(yb + 0.07, min(CLAD(z), ylow - 0.05))
    # The lower door leans in under a crisp crease (catches a highlight line from arch to arch).
    p1, p2 = Vector((w - 0.10, yb)), Vector((w - 0.003, ylow))
    pc = p1.lerp(p2, (yc - yb) / (ylow - yb))
    pts = [(0, yb), tuple(p1), tuple(pc), tuple(p2), (w, ysh), (wt, yt - CROWN(z)), (0, yt)]
    out = rounded(pts, [0, 0.08, 0, 0.05, 0.2, R_TOP(z), 0], _NSEG, _NARC)
    del out[J_CLAD + 1]
    return out


def stations():
    zs = [Z_NOSE, 2.2765, 2.274, 2.270, 2.264, 2.256, 2.245, 2.23, 2.21, 2.185, 2.155, 2.12, 2.08, 2.03, 1.97, 1.90,
          1.80, 1.63, 1.45, 1.30, 1.21, 1.16, 1.12, 1.06, 0.96, 0.84, 0.71, 0.58, 0.47, 0.38, 0.31, 0.23, 0.12,
          -0.06, -0.30, -0.56, -0.76, -0.88, -1.00, -1.15, -1.34, -1.54, -1.72, -1.86, -1.96, -2.03,
          -2.09, -2.145, -2.19, -2.225, -2.25, -2.265, -2.275, -2.281, Z_TAIL]
    return sorted(zs, reverse=True)


def build_body():
    rings = []
    for z in stations():
        h = half_ring(z)
        full = h + [(-x, y) for x, y in reversed(h[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    md = K.loft(rings, bow0=0.02, bow1=0.016, cap_steps=3)
    # Black lower cladding: side faces below the cladding row (both halves).
    L = len(h)
    n = len(rings[0])
    hk = lambda k: k if k < L else 2 * L - 2 - k
    zs = stations()
    for i in range(len(rings) - 1):
        rail = Z_RAIL[1] - 1e-6 <= zs[i + 1] and zs[i] <= Z_RAIL[0] + 1e-6
        for j in range(n):
            a, b = sorted((hk(j), hk((j + 1) % n)))
            if b <= J_CLAD:
                md.m[i * n + j], md.c[i * n + j] = "baked", BLACK
            elif rail and a >= J_TOP - 1 and b <= J_TOP + _NARC[5] + 2:
                md.m[i * n + j], md.c[i * n + j] = "baked", GLOSS
    return K.obj(md, "body", sharp=40)


# ---------------------------------------------------------------- bumpers (swept profiles)
def plan_path(z_from, front, y_ref, step=2):
    # Plan outline of the body at height y_ref from z_from round the end and back, with outward directions.
    zs = sorted((z for z in stations() if (z >= z_from if front else z <= z_from)), reverse=not front)
    zs = zs[:-1:step] + [zs[-1]]
    end = zs[-1]
    X = lambda z: x_at(half_ring(z), max(y_ref, YB(z) + 0.012))
    xe = X(end)
    left = [(X(z), z) for z in zs] + [(xe * (1 - t), end) for t in (0.25, 0.5, 0.75)] + [(0.0, end)]
    pts = left + [(-x, z) for x, z in reversed(left[:-1])]
    path = []
    for i, (x, z) in enumerate(pts):
        a = Vector(pts[max(0, i - 1)])
        b = Vector(pts[min(len(pts) - 1, i + 1)])
        t = (b - a).normalized()
        nn = Vector((t.y, -t.x))
        if nn.dot(Vector((x, z - (1.0 if front else -1.0)))) < 0:
            nn = -nn
        path.append(((x, 0.0, z), (nn.x, 0, nn.y)))
    return path


def sweep_taper(path, profile, col=BLACK):
    # carkit.sweep, with the first/last rings pulled into the body so the ends die into the arches.
    rings = []
    k = len(path)
    for i, (p, out) in enumerate(path):
        p, out = Vector(p), Vector(out).normalized()
        f = min(1.0, 0.25 + 0.75 * min(i, k - 1 - i) / 2)
        rings.append([p + out * (-0.04 + (a + 0.04) * f) + Vector((0, b, 0)) for a, b in profile])
    return K.loft(rings, True, True, mat="baked", col=col, cap_steps=1)


def build_bumpers():
    # Front: thin black chin lip. Rear: black diffuser band.
    fp = [(-0.07, 0.232), (-0.01, 0.232), (0.01, 0.25), (0.016, 0.295), (0.004, 0.338), (-0.07, 0.338)]
    front = rounded(fp, [0.01, 0.02, 0.03, 0.03, 0.015, 0.01], 1, 1, closed=True)
    rp = [(-0.09, 0.292), (-0.015, 0.292), (0.012, 0.33), (0.018, 0.47), (0.0, 0.545), (-0.09, 0.545)]
    rear = rounded(rp, [0.01, 0.03, 0.05, 0.05, 0.02, 0.01], 1, 1, closed=True)
    fb = K.obj(sweep_taper(plan_path(1.92, True, 0.29), front), "bumper_f", sharp=50)
    rb = K.obj(sweep_taper(plan_path(-1.88, False, 0.42), rear), "bumper_r", sharp=50)
    return fb, rb


# ---------------------------------------------------------------- body details
def slope_frame(z0, y0, z1, y1):
    # Frame on a sloped panel through (z0,y0)->(z1,y1): u = x, v = distance along the slope, rays along -normal.
    t = Vector((0, y1 - y0, z1 - z0)).normalized()
    n = Vector((0, -t.z, t.y)) if t.z < 0 else Vector((0, t.z, -t.y))
    if n.y < 0:
        n = -n
    return Frame((1, 0, 0), t, -n, origin=(0, y0, z0))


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


def plate(center, normal):
    md = MD()
    md.extend(K.rbox(-0.004, 0.004, -0.056, 0.056, -0.26, 0.26, r=0.006, seg=1, col=0xe6e6e1))
    md.extend(K.rbox(-0.0045, 0.0045, -0.052, 0.052, 0.222, 0.254, r=0.002, seg=1, col=0x2b4c9a))
    return K.transform(md, _orient(Vector(center), normal))


def arc_pts(zc, r, a0, a1, n):
    return [(zc + r * math.cos(math.radians(lerp(a0, a1, i / (n - 1)))), WHEEL_R + r * math.sin(math.radians(lerp(a0, a1, i / (n - 1)))))
            for i in range(n)]


WS = (1.13, 1.135, 0.36, _ws(0.36))
YC = lambda z: Y_TOP(z) - CROWN(z)  # height of the top-corner control point
RB = lambda z: half_ring(z)[J_TOP - 1][1]  # height of the section row just under the top-corner fillet  # windscreen base / top on the centre line


def body_cuts(S):
    glass = ("glass", GLASS)
    rub = ("baked", RUBBER)
    blk = ("baked", GLOSS)
    paint = ("paint", K.PAINT)
    cuts, cuts2, adds = [], [], MD()
    for sx in (1, -1):
        sf = side_frame(sx)
        # Greenhouse: gloss-black band (A/B pillars, frame), then two glass panes in recesses. Ends in a sharp kink.
        b0, b1 = BELT(1.0), BELT(-1.45)
        # The band's top edge sits just inside the loft-coloured rail (row under the top corner), so the curved corner
        # itself stays the untouched smooth surface; behind the rail it steps up over the rear quarter glass.
        rail = [(z, RB(z) + 0.02) for z in (1.06, 0.95, 0.80, 0.60, 0.36, 0.10, -0.30, -0.60, -0.875)]
        dlo = [(1.115, b0 - 0.005)] + rail + [(-0.885, 1.462), (-1.02, 1.447), (-1.36, 1.317), (-1.60, b1 + 0.01), (-1.50, b1 - 0.012)]
        rad = [0.02] + [0.05] * (len(rail) - 1) + [0.004, 0.004, 0.3, 0.2, 0.015, 0.02]
        cuts.append(K.pocket(S, sf, rounded(dlo, rad, 1, 3, closed=True), 0.004, blk, blk, rows=9, cols=14))
        # Glass edges stay a few cm under the roof/A-pillar corner so the pillars keep solid black on both faces.
        fg = [(0.90, BELT(0.9) + 0.012), (0.62, YC(0.62) - 0.05), (0.36, YC(0.36) - 0.048), (0.12, YC(0.12) - 0.045),
              (-0.04, YC(-0.04) - 0.045), (-0.04, BELT(-0.04) + 0.012)]
        cuts2.append(K.pocket(S, sf, rounded(fg, [0.03, 0.3, 0.3, 0.3, 0.025, 0.025], 1, 3, closed=True), 0.012, glass, rub, rows=8, cols=7))
        rg = [(-0.115, BELT(-0.115) + 0.012), (-0.115, YC(-0.115) - 0.045), (-0.62, YC(-0.62) - 0.052), (-1.00, 1.425), (-1.33, 1.300),
              (-1.52, BELT(-1.45) + 0.004)]
        cuts2.append(K.pocket(S, sf, rounded(rg, [0.025, 0.025, 0.3, 0.3, 0.15, 0.02], 1, 4, closed=True), 0.012, glass, rub, rows=8, cols=7))
        # Door shut lines and flush handles.
        for pts in ([(0.87, CLAD(0.87) + 0.012), (0.87, 0.84), (0.875, b0 - 0.01)], [(-0.075, CLAD(-0.075) + 0.012), (-0.075, BELT(-0.075) - 0.01)],
                    [(-0.83, CLAD(-0.83) + 0.012), (-0.83, 0.74), (-0.88, 0.87), (-0.98, 0.99), (-1.08, 1.10), (-1.11, BELT(-1.11) - 0.01)]):
            cuts.append(K.groove(S, sf, pts, step=0.12))
        for z0, y in ((0.40, 1.02), (-0.50, 1.04)):
            cuts.append(K.groove(S, sf, rrect(z0 - 0.17, z0, y - 0.013, y + 0.013, 0.012, 2), closed=True, step=0.05))
            cuts.append(K.pocket(S, sf, rrect(z0 - 0.165, z0 - 0.10, y - 0.008, y + 0.008, 0.007), 0.004, ("baked", 0x2a2b2f), ("baked", 0x2a2b2f), rows=4, cols=4))
        # Arch eyebrows (raised black flares) and a sill lip on top of the cladding.
        for zc in WHEEL_Z:
            yb = max(YB(zc - 0.5), YB(zc + 0.5))
            a = math.degrees(math.asin(max(-1.0, (yb + 0.03 - WHEEL_R) / (ARCH_R + 0.028))))
            adds.extend(K.strip(S, sf, arc_pts(zc, ARCH_R + 0.028, a, 180 - a, 30), 0.072, 0.012, col=BLACK, base=-0.004, step=0.11, taper_ends=0))
        za, zb = WHEEL_Z[1] + ARCH_R + 0.06, WHEEL_Z[0] - ARCH_R - 0.06
        adds.extend(K.strip(S, sf, [(lerp(zb, za, k / 8), CLAD(lerp(zb, za, k / 8)) + 0.004) for k in range(9)], 0.022, 0.008, col=BLACK, base=-0.003, step=0.1, taper_ends=0))

        # Headlamp: blade housing at the corner, its top edge the lit DRL that continues the light bar.
        hf = diag(-0.62 * sx, -0.785)
        u_in, u_out = u_of(hf, 0.46 * sx, 2.27), u_of(hf, 0.905 * sx, 1.95)
        U = lambda f: lerp(u_in, u_out, f)
        hl = [(U(0.0), 0.785), (U(0.0), 0.815), (U(1.0), 0.858), (U(0.985), 0.828), (U(0.62), 0.772), (U(0.25), 0.776)]
        cuts.append(K.pocket(S, hf, rounded(hl, [0.004, 0.01, 0.015, 0.02, 0.06, 0.06], 1, 3, closed=True), 0.018, ("baked", 0x1a1c21), ("baked", 0x2c2f35), rows=5, cols=8))
        drl = [(U(0.0), 0.802), (U(0.0), 0.813), (U(0.99), 0.855), (U(0.975), 0.842)]
        cuts2.append(K.pocket(S, hf, rounded(drl, 0.004, 1, 2, closed=True), 0.024, ("lens_front", 0xffffff), ("baked", 0x8d939b), rows=3, cols=7))
        for f, y in ((0.52, 0.80), (0.72, 0.812)):
            p, nrm = hf.on(S, U(f), y)
            adds.extend(K.disc(p - nrm * 0.014, nrm, 0.022, 12, "baked", 0x4a4f57))
            adds.extend(K.disc(p - nrm * 0.011, nrm, 0.015, 12, "lens_front"))
        # Front corner intakes ("fangs").
        ff = diag(-0.75 * sx, -0.66)
        uf = lambda x, z: u_of(ff, x * sx, z)
        fang = [(uf(0.80, 2.13), 0.395), (uf(0.86, 2.06), 0.395), (uf(0.85, 2.075), 0.60)]
        cuts.append(K.pocket(S, ff, rounded(fang, [0.012, 0.02, 0.01], 1, 3, closed=True), 0.03, ("baked", 0x0c0c0e), ("baked", BLACK), rows=6, cols=4))
        # Tail light: clusters at the corners wrapping onto the flanks.
        df = diag(-0.6 * sx, 0.80)
        ui, uo = u_of(df, 0.50 * sx, Z_TAIL - 0.01), u_of(df, 0.93 * sx, -1.94)
        uu = lambda f: lerp(ui, uo, f)
        tl = [(uu(0.0), 1.052), (uu(0.0), 1.084), (uu(1.0), 1.112), (uu(0.985), 1.07), (uu(0.6), 1.040)]
        cuts.append(K.pocket(S, df, rounded(tl, [0.004, 0.006, 0.012, 0.02, 0.05], 1, 3, closed=True), 0.016, ("baked", 0x1a1214), ("baked", GLOSS), rows=4, cols=8))
        lit = [(uu(0.0), 1.062), (uu(0.0), 1.076), (uu(0.99), 1.104), (uu(0.97), 1.08), (uu(0.6), 1.055)]
        cuts2.append(K.pocket(S, df, rounded(lit, [0.003, 0.004, 0.008, 0.012, 0.04], 1, 3, closed=True), 0.02, ("lens_rear", 0xffffff), ("baked", 0x3a1a1e), rows=3, cols=7))

    cuts.append(K.groove(S, side_frame(1), rrect(0.94, 1.10, 0.83, 0.94, 0.03), closed=True, step=0.045))  # charge flap

    # Front light bar: gloss strip with a thin lit line across the nose.
    cuts.append(K.pocket(S, FRONT, rrect(-0.50, 0.50, 0.787, 0.815, 0.008), 0.006, blk, blk, rows=3, cols=8))
    cuts2.append(K.pocket(S, FRONT, rrect(-0.505, 0.505, 0.802, 0.813, 0.004), 0.012, ("lens_front", 0xffffff), ("baked", 0x6d727a), rows=3, cols=8))
    # Lower intake: wide black trapezoid with slats, no badge.
    gr = rounded([(-0.56, 0.352), (0.56, 0.352), (0.47, 0.50), (-0.47, 0.50)], [0.03, 0.03, 0.05, 0.05], 1, 4, closed=True)
    cuts.append(K.pocket(S, FRONT, gr, 0.03, ("baked", 0x0d0d0f), ("baked", BLACK), rows=5, cols=10))
    for y in (0.392, 0.428, 0.464):
        w = 0.56 - 0.09 * (y - 0.352) / 0.148
        adds.extend(K.strip(S, FRONT, [(-w + 0.02, y), (w - 0.02, y)], 0.012, 0.012, col=0x26272b, base=-0.026, step=0.1, taper_ends=0))
    p, nrm = FRONT.on(S, 0.0, 0.43)
    adds.extend(plate(p + nrm * 0.004, nrm))

    # Hood / frunk shut line round the nose, just above the light bar.
    hood = [(0.80, 1.16), (0.815, 1.50), (0.80, 1.80), (0.75, 2.00), (0.66, 2.13), (0.50, 2.21), (0.25, 2.245), (0.0, 2.252)]
    hood = rounded(hood + [(-x, z) for x, z in reversed(hood[:-1])], 0.25, 1, 2)
    cuts.append(K.groove(S, TOP, hood, step=0.16))

    # Windscreen: gloss surround that also blacks the A-pillars and the cowl, glass inside.
    wf = slope_frame(*WS)
    L = (Vector((0, WS[3] - WS[1], WS[2] - WS[0]))).length
    cuts.append(K.pocket(S, wf, rrect(-0.76, 0.76, -0.055, 0.04, 0.02), 0.004, blk, blk, rows=3, cols=12))  # cowl strip
    ws = rounded([(-0.74, 0.03), (0.74, 0.03), (0.585, L - 0.015), (-0.585, L - 0.015)], [0.06, 0.06, 0.12, 0.12], 1, 5, closed=True)
    cuts2.append(K.pocket(S, wf, ws, 0.012, glass, rub, rows=8, cols=10))

    # Black canopy: roof panel and rear glass in one gloss recess, glass pane inside it.
    roof = rounded([(-0.50, 0.40), (0.50, 0.40), (0.52, -0.78), (0.66, -1.16), (0.70, -1.97), (-0.70, -1.97), (-0.66, -1.16), (-0.52, -0.78)],
                   [0.10, 0.10, 0.3, 0.3, 0.10, 0.10, 0.3, 0.3], 1, 4, closed=True)
    cuts.append(K.pocket(S, TOP, roof, 0.004, blk, blk, rows=14, cols=10))
    rgl = rounded([(-0.60, -1.12), (0.60, -1.12), (0.645, -1.93), (-0.645, -1.93)], [0.08, 0.08, 0.06, 0.06], 1, 5, closed=True)
    cuts2.append(K.pocket(S, TOP, rgl, 0.010, glass, rub, rows=8, cols=8))
    cuts2.append(K.pocket(S, TOP, rrect(-0.16, 0.16, -1.965, -1.945, 0.006), 0.006, ("lens_rear", 0xffffff), ("baked", GLOSS), rows=3, cols=5))

    # Rear light bar across the tail, plate recess below; the panel between them stays clean for the sticker.
    cuts.append(K.pocket(S, REAR, rrect(-0.53, 0.53, 1.050, 1.086, 0.01), 0.006, blk, blk, rows=3, cols=8))
    cuts2.append(K.pocket(S, REAR, rrect(-0.535, 0.535, 1.062, 1.076, 0.005), 0.012, ("lens_rear", 0xffffff), ("baked", 0x3a1a1e), rows=3, cols=8))
    cuts.append(K.pocket(S, REAR, rrect(-0.285, 0.285, 0.585, 0.745, 0.02), 0.012, paint, paint, rows=3, cols=5))
    for sx in (1, -1):  # tailgate shut lines inboard of the lamp clusters
        cuts.append(K.groove(S, REAR, [(0.505 * sx, 1.045), (0.50 * sx, 0.80), (0.49 * sx, 0.56)], step=0.12))
    p, nrm = REAR.on(S, 0.0, 0.665)
    adds.extend(plate(p - nrm * 0.008, nrm))
    return cuts, cuts2, adds


def bumper_cuts(fb, rb):
    R = K.Surf(rb)
    adds = MD()
    for sx in (1, -1):
        p, n = REAR.on(R, 0.70 * sx, 0.42)
        adds.extend(K.transform(K.rbox(-0.003, 0.003, -0.010, 0.010, -0.07, 0.07, r=0.004, seg=1, col=0x8c1d22), _orient(p, n)))
    # Diffuser fins.
    cr = []
    cr.append(K.pocket(R, REAR, rrect(-0.50, 0.50, 0.31, 0.40, 0.03), 0.02, ("baked", 0x101012), ("baked", BLACK), rows=3, cols=10))
    for x in (-0.30, -0.10, 0.10, 0.30):
        adds.extend(K.strip(R, REAR, [(x, 0.315), (x, 0.395)], 0.012, 0.012, col=0x26272b, base=-0.016, step=0.04, taper_ends=0))
    return cr, adds


def arch_cutter():
    md = MD()
    for sx in (1, -1):
        for zc in WHEEL_Z:
            ring0, ring1 = [], []
            for i in range(40):
                a = 2 * math.pi * i / 40
                y, z = WHEEL_R + ARCH_R * math.sin(a), zc + ARCH_R * math.cos(a)
                ring0.append((0.58 * sx, y, z))
                ring1.append((1.3 * sx, y, z))
            md.extend(K.loft([ring0, ring1], mat="baked", col=0x0e0e10, cap_steps=1))
    return md


# ---------------------------------------------------------------- wheels
def build_wheel(sx):
    md = MD()
    seg = 28
    tyre = [(0.300, -0.110), (0.330, -0.124), (0.358, -0.123), (0.374, -0.108), (WHEEL_R, -0.07), (0.379, -0.02),
            (0.379, 0.02), (WHEEL_R, 0.07), (0.374, 0.108), (0.358, 0.123), (0.330, 0.124), (0.300, 0.110)]
    t = K.lathe(tyre, seg, col=0x242427, ref=(5, (0, 1)))
    for i, f in enumerate(t.f):
        c = sum((t.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) > 0.372:
            t.c[i] = 0x1b1b1d
    md.extend(t)
    # Rim: dark lip, then a flat machined face that dishes towards the hub, dark barrel behind the spokes.
    md.extend(K.lathe([(0.300, 0.110), (0.299, 0.118), (0.292, 0.122), (0.284, 0.118), (0.278, 0.108)], 24, col=0x1f2023, ref=(1, (1, 0))))
    face = [(0.278, 0.108), (0.268, 0.103), (0.20, 0.094), (0.12, 0.080), (0.075, 0.078), (0.060, 0.090), (0.0, 0.093)]
    f = K.lathe(face, 20, col=0xb4b8be, ref=(2, (1, 0)))
    for i, q in enumerate(f.f):
        if max(math.hypot(f.v[j].y, f.v[j].z) for j in q) < 0.07:
            f.c[i] = 0x5a5d63  # dark hub around the cap
    md.extend(f)
    md.extend(K.lathe([(0.300, 0.055), (0.0, 0.055)], 16, col=0x0b0b0c, ref=(0, (1, 0))))
    md.extend(K.lathe([(0.300, -0.110), (0.0, -0.110)], 12, col=0x0c0c0d, ref=(0, (-1, 0))))
    for k in range(5):  # lug nuts
        a = 2 * math.pi * k / 5
        nut = K.lathe([(0.0, 0.082), (0.009, 0.082), (0.009, 0.094), (0.0, 0.094)], 6, col=0x3a3b40, ref=(1, (0, 1)))
        md.extend(K.transform(nut, Matrix.Translation((0, 0.08 * math.cos(a), 0.08 * math.sin(a)))))
    md.extend(K.lathe([(0.0, 0.096), (0.036, 0.096), (0.040, 0.089)], 16, col=0x1c1d20, ref=(0, (1, 0))))
    w = K.obj(md, "wheel", closed=False, sharp=40)
    S = K.Surf(w)
    fr = Frame((0, 0, 1), (0, 1, 0), (-1, 0, 0))
    holes = []
    nsp = 10
    for k in range(nsp):  # twisted aero spokes: wedge openings between them, skewed outwards
        a = 2 * math.pi * (k + 0.5) / nsp
        pol = []
        for r, da, half in ((0.105, 0.0, 0.55), (0.268, math.radians(15), 0.74)):
            hw = half * math.pi / nsp
            pol.append((r, a + da - hw))
            pol.append((r, a + da + hw))
        pts = [pol[0], pol[2], (0.2715, a + math.radians(15)), pol[3], pol[1]]
        poly = [(r * math.cos(b), r * math.sin(b)) for r, b in pts]
        poly = rounded(poly, [0.008, 0.012, 0.06, 0.012, 0.008], 1, [1, 1, 2, 1, 1], closed=True)
        holes.append(K.pocket(S, fr, poly, 0.03, ("baked", 0x0a0a0b), ("baked", 0x1d1e21), rows=3, cols=3, out=0.03))
    K.cut(w, holes, use_self=False)
    if sx < 0:
        w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
        w.data.flip_normals()
    return w


# ---------------------------------------------------------------- cabin, mirrors
def x_at(h, y):
    # Body half-section outline x at height y (outline runs bottom -> top).
    for (xa, ya), (xb, yb_) in zip(h, h[1:]):
        if ya <= y <= yb_ and yb_ > ya:
            return lerp(xa, xb, (y - ya) / (yb_ - ya))
    return h[-2][0]


def build_interior():
    rings = []
    for z in (1.12, 0.9, 0.5, -0.5, -1.2, -1.7, -1.86):
        h = half_ring(z)
        yt = Y_TOP(z)
        y1 = min(BELT(z), yt - 0.16)
        y2 = yt - 0.10
        half = [(0, 0.80), (x_at(h, 0.80) - 0.07, 0.80), (x_at(h, y1) - 0.05, y1), (x_at(h, y2) - 0.045, y2), (0, yt - 0.055)]
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    shell = K.obj(K.loft(rings, mat="interior", col=0xffffff, cap_steps=1), "interior")
    shell.data.flip_normals()  # seen from the inside only
    md = MD()
    seat, trim = 0x34363c, 0x26272b
    for sx in (1, -1):
        x0, x1 = sorted((0.17 * sx, 0.66 * sx))
        md.extend(K.rbox(x0, x1, 0.80, 0.94, -0.02, 0.48, r=0.05, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.03, x1 - 0.03, 0.92, 1.36, -0.17, -0.03, r=0.06, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.12, x1 - 0.12, 1.37, 1.47, -0.15, -0.07, r=0.035, seg=1, col=seat))
    md.extend(K.rbox(-0.76, 0.76, 0.80, 0.93, -1.10, -0.66, r=0.05, seg=1, col=seat))
    md.extend(K.rbox(-0.74, 0.74, 0.92, 1.28, -1.22, -1.08, r=0.05, seg=1, col=seat))
    md.extend(K.rbox(-0.80, 0.80, 0.86, 1.05, 0.70, 1.12, r=0.06, seg=1, col=trim))
    md.extend(K.rbox(-0.10, 0.10, 0.80, 0.98, -0.05, 0.70, r=0.03, seg=1, col=trim))  # centre console
    md.extend(K.rbox(-0.17, 0.11, 1.04, 1.21, 0.69, 0.71, r=0.01, seg=1, col=0x0c0d10))  # floating screen
    sw = K.lathe([(0.165, -0.012), (0.18, 0.0), (0.165, 0.012), (0.15, 0.0)], 20, col=0x1a1a1d)
    md.extend(K.transform(sw, Matrix.Translation((0.40, 1.07, 0.66)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(22), 4, "Z")))
    return shell, K.obj(md, "cabin", closed=False)


def build_mirrors():
    md = MD()
    for sx in (1, -1):
        rings = []
        # Housing tapers into the door like a teardrop and is widest at its outer end.
        for x, zc, yc, hz, hy, r in ((0.86, 0.94, 1.175, 0.035, 0.022, 0.02), (0.90, 0.925, 1.19, 0.065, 0.040, 0.035),
                                     (0.97, 0.905, 1.205, 0.092, 0.053, 0.05), (1.04, 0.89, 1.212, 0.100, 0.058, 0.055),
                                     (1.078, 0.882, 1.212, 0.088, 0.052, 0.048), (1.088, 0.878, 1.21, 0.07, 0.04, 0.035)):
            sec = rrect(zc - hz, zc + hz, yc - hy, yc + hy, r, 2)
            rings.append([(x * sx, y, z) for z, y in sec])
        md.extend(K.loft(rings, bow1=0.004, mat="paint", col=K.PAINT, cap_steps=2))
        x0, x1 = sorted((0.79 * sx, 0.90 * sx))
        md.extend(K.rbox(x0, x1, 1.13, 1.165, 0.92, 0.99, r=0.014, seg=2, col=BLACK))  # base on the door
        gx0, gx1 = sorted((0.96 * sx, 1.07 * sx))
        md.extend(K.rbox(gx0, gx1, 1.165, 1.258, 0.787, 0.797, r=0.004, seg=1, col=0x39414a))
    return K.obj(md, "mirrors", sharp=50)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.make_materials(GLASS)
    body = build_body()
    S = K.Surf(body)
    fb, rb = build_bumpers()
    cuts, cuts2, adds = body_cuts(S)
    cr, badds = bumper_cuts(fb, rb)
    surfs = [S, K.Surf(fb), K.Surf(rb)]
    adds.extend(badds)
    rear_p, rear_n = REAR.on(S, 0.0, 0.904)
    print("[esuv] body before cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts)
    roof_p, _ = TOP.on(K.Surf(body), 0.0, -0.24)  # on the recessed canopy, not the uncut loft
    print("[esuv] after cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts2)
    print("[esuv] after cuts2", K.tri_count([body]), flush=True)
    K.cut(body, [arch_cutter()])
    K.cut(rb, cr)
    under = K.obj(K.rbox(-0.66, 0.66, 0.225, 0.70, -1.95, 1.95, r=0.02, seg=1, col=0x0e0e10), "under")
    details = K.obj(adds, "details", closed=False, sharp=40)
    shell, cabin = build_interior()
    parts = [body, fb, rb, under, details, shell, cabin, build_mirrors()]
    print("[esuv] tris per part", {o.name: K.tri_count([o]) for o in parts}, flush=True)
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
        K.empty("socket_roof", roof_p + Vector((0, 0.001, 0))),
        K.empty("socket_mirror", (0, 1.416, 0.314)),
        K.empty("socket_rear", rear_p + rear_n * 0.004, math.atan2(rear_n.y, -rear_n.z)),
        K.empty("socket_horn", (0, 0.394, 2.103)),
    ]
    objs = [body] + wheels + socks
    print(f"[esuv] tris body {K.tri_count([body])} wheels {K.tri_count(wheels)} total {K.tri_count(objs)}", flush=True)
    for e in socks:
        print("[esuv]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)
    K.to_blender(objs)
    K.export(objs, OUT)
    print(f"[esuv] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "esuv_v2.blend"))
        K.studio([("q_front", (8.6, 2.1, 7.6)), ("side", (15.0, 1.0, 0.0)), ("q_rear", (-8.6, 2.7, -8.2)),
                  ("detail", (3.4, 1.4, 5.4)), ("chase", (0.0, 4.4, -11.0))], RENDER_DIR, "esuv", paint_hex=0x2f6e8f, lens=80)


main()
