# Builds the taxi (a generic Egea-type Turkish city taxi sedan, no badges) with carkit, straight to the vehicle GLB
# contract (src/carModel.ts): body + wheel_FL/FR/RL/RR at the hubs + socket_roof/mirror/rear/horn, plus the taxi
# parts roof_sign (yellow "TAKSİ" lamp box) and taxi_strip (black-and-white checker band on the doors).
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_taxi.py -- [--render DIR]
#
# Run from the worktree root; writes public/models/vehicles/taxi.glb (--render: studio renders + .blend to DIR).
# Proportions follow a real Egea sedan (4.53 m long, wheelbase 2.64, width 1.79, roof 1.50 -> 1.544 in game).
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit as K  # noqa: E402
from carkit import MD, Frame, pchip, rounded, rrect, circle, side_frame, lerp, FRONT, REAR, TOP  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "taxi.glb")

# ---------------------------------------------------------------- key dimensions (game metres)
Z_NOSE, Z_TAIL = 2.261, -2.241  # nose cap bow brings it to 2.265; the rear bumper reaches -2.265
WHEEL_R, WHEEL_X = 0.333, 0.79
WHEEL_Z = (1.348, -1.292)
ARCH_R = 0.366

BLACK = 0x1c1c1f  # unpainted plastic
DARK = 0x0f0f11
RUBBER = 0x121214
CHROME = 0xc3c7cd
GLASS = 0x1a222b

# Side profile: top of the section on the centreline (nose -> hood -> windscreen -> roof -> rear window -> deck).
WS_K = 0.506  # windscreen rake (dy/dz)
RW_K = 0.43  # rear window rake, through the socket_rear target
_ws = lambda z: 1.05 + WS_K * (1.13 - z)
_rw = lambda z: 1.376 + RW_K * (z + 1.322)
Y_TOP = pchip([
    (Z_TAIL, 1.0), (-2.238, 1.075), (-2.231, 1.115), (-2.218, 1.145), (-2.195, 1.163), (-2.15, 1.173), (-2.0, 1.18),
    (-1.85, 1.187), (-1.76, 1.198), (-1.70, 1.214), (-1.64, _rw(-1.64)), (-1.45, _rw(-1.45)), (-1.25, _rw(-1.25)),
    (-1.10, _rw(-1.10)), (-1.0, 1.496), (-0.88, 1.516), (-0.7, 1.529), (-0.45, 1.538), (-0.2, 1.544), (0.0, 1.540),
    (0.12, 1.528), (0.22, 1.506), (0.30, 1.478), (0.38, _ws(0.38)), (0.70, _ws(0.70)), (1.06, _ws(1.06)),
    (1.13, 1.046), (1.18, 1.035), (1.26, 1.024), (1.42, 1.008), (1.60, 0.989), (1.80, 0.966), (1.95, 0.947),
    (2.05, 0.932), (2.12, 0.918), (2.17, 0.902), (2.20, 0.884), (2.222, 0.86), (2.238, 0.83), (2.249, 0.79),
    (2.256, 0.735), (Z_NOSE, 0.65),
])
# Bottom of the section: lifts at the chin and at the tail (the rear bumper covers it).
YB = pchip([
    (Z_TAIL, 0.33), (-2.225, 0.30), (-2.19, 0.28), (-2.1, 0.26), (-1.8, 0.235), (-1.0, 0.215), (1.0, 0.215),
    (1.6, 0.205), (1.9, 0.196), (2.15, 0.192), (2.235, 0.198), (2.252, 0.215), (Z_NOSE, 0.245),
])
# Plan: half width of the lower body.
W = pchip([
    (Z_TAIL, 0.67), (-2.234, 0.745), (-2.217, 0.795), (-2.185, 0.833), (-2.12, 0.866), (-2.0, 0.886), (-1.8, 0.894),
    (-1.5, 0.896), (1.5, 0.896), (1.75, 0.893), (1.95, 0.885), (2.08, 0.869), (2.16, 0.845), (2.21, 0.81),
    (2.24, 0.765), (2.255, 0.71), (Z_NOSE, 0.62),
])
BELT = pchip([(2.3, 0.93), (1.3, 0.97), (0.95, 0.99), (0.0, 1.02), (-1.0, 1.06), (-1.4, 1.085), (-1.8, 1.10), (-2.3, 1.10)])
CREASE = pchip([(2.3, 0.84), (1.6, 0.87), (0.0, 0.925), (-1.6, 0.965), (-2.3, 0.975)])
# Greenhouse: side glass leans in by TG per metre of height, plus extra plan taper TX toward the glass ends.
TG = 0.46
TX = pchip([(1.3, 0.0), (0.9, 0.012), (0.3, 0.04), (0.0, 0.03), (-0.6, 0.025), (-1.1, 0.04), (-1.5, 0.05), (-1.8, 0.02), (-2.3, 0.0)])
R_TOP = pchip([(2.3, 0.07), (1.15, 0.07), (0.6, 0.075), (0.3, 0.10), (-0.9, 0.11), (-1.5, 0.08), (-1.8, 0.065), (-2.3, 0.06)])
CROWN = pchip([(2.3, 0.04), (1.2, 0.045), (0.9, 0.06), (0.35, 0.06), (0.15, 0.035), (-1.0, 0.035), (-1.6, 0.04), (-2.3, 0.03)])


def sec(z):
    yt, w, yb = Y_TOP(z), W(z), YB(z)
    ysh = min(BELT(z), yt - 0.075)
    ycr = min(CREASE(z), ysh - 0.05)
    cr = CROWN(z)
    wt = w - 0.04 - TG * max(0.0, yt - cr - ysh) - TX(z)
    return yt, w, yb, ysh, ycr, cr, wt


def half_ring(z):
    # Section, left half, bottom centre -> top centre (fixed point count): sill, rocker, flank, shoulder crease,
    # belt, side glass, roof.
    yt, w, yb, ysh, ycr, cr, wt = sec(z)
    ybu = lerp(yb, ycr, 0.55)
    yr = min(yb + 0.14, lerp(yb, ybu, 0.5))
    pts = [(0, yb), (w - 0.06, yb), (w - 0.028, yr), (w, ybu), (w - 0.002, ycr), (w - 0.045, ysh), (wt, yt - cr), (0, yt)]
    radii = [0, 0.05, 0.05, 0.6, 0.01, 0.03, R_TOP(z), 0]
    h = rounded(pts, radii, [2, 1, 1, 1, 1, 3, NS_TOP, 0], [0, 1, 1, 2, 1, 1, 4, 0])
    # The straight run from the roof-corner fillet to the centre would leave a ridge on the centreline; bend it into
    # a cubic that leaves the fillet tangentially and arrives flat.
    xf, yf = h[-NS_TOP - 1]
    d = yt - yf
    for j in range(-NS_TOP, -1):
        s = h[j][0] / xf
        h[j] = (h[j][0], yt - 2 * d * s * s + d * s * s * s)
    return h


NS_TOP = 6


def stations():
    zs = [Z_NOSE, 2.2595, 2.256, 2.25, 2.242, 2.231, 2.217, 2.199, 2.177, 2.15, 2.115, 2.07, 2.0, 1.90, 1.76, 1.60,
          1.44, 1.30, 1.21, 1.155, 1.12, 1.07, 0.98, 0.84, 0.68, 0.53, 0.41, 0.32, 0.24, 0.14, 0.02, -0.15, -0.35,
          -0.56, -0.76, -0.90, -1.0, -1.09, -1.20, -1.34, -1.48, -1.60, -1.67, -1.73, -1.81, -1.92, -2.04, -2.12,
          -2.17, -2.2, -2.219, -2.231, -2.237, Z_TAIL]
    return sorted(zs, reverse=True)


def build_body():
    rings = []
    for z in stations():
        h = half_ring(z)
        full = h + [(-x, y) for x, y in reversed(h[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    return K.obj(K.loft(rings, bow0=0.004, bow1=0.006, cap_steps=4), "body", sharp=40)


# ---------------------------------------------------------------- frames and helpers
def slope_frame(k, z0, rear=False):
    # Frame on a glass plane of rake k through the centreline at z0: u = x, v up the glass, projected along -normal.
    a = math.atan(k)
    if rear:
        n, t = Vector((0, math.cos(a), -math.sin(a))), Vector((0, math.sin(a), math.cos(a)))
    else:
        n, t = Vector((0, math.cos(a), math.sin(a))), Vector((0, math.sin(a), -math.cos(a)))
    return Frame((1, 0, 0), t, -n, origin=(0, Y_TOP(z0), z0))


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


def plate(center, normal):
    # Plain Turkish-style plate, blue strip on the viewer's left.
    md = MD()
    md.extend(K.rbox(-0.004, 0.004, -0.056, 0.056, -0.26, 0.26, r=0.006, seg=2, col=0xe6e6e1))
    md.extend(K.rbox(-0.0045, 0.0045, -0.052, 0.052, 0.222, 0.254, r=0.002, seg=1, col=0x2b4c9a))
    return K.transform(md, _orient(Vector(center), normal))


def poly(pts, r, narc=3):
    return rounded(pts, r, 1, narc, closed=True)


# DLO (daylight opening) top line in side view, A-pillar base -> C-pillar tip; the bottom is the belt.
DLO_TOP = pchip([(0.935, 1.0), (0.60, 1.2065), (0.29, 1.398), (0.17, 1.422), (0.0, 1.436), (-0.45, 1.442),
                 (-0.80, 1.425), (-1.0, 1.392), (-1.15, 1.33), (-1.28, 1.232), (-1.39, 1.11)])
DLO_BOT = lambda z: BELT(z) + 0.008


def band(z0, z1, inset_top, inset_bot, n):
    zs = [lerp(z0, z1, i / (n - 1)) for i in range(n)]
    bz = zs[::2] + ([zs[-1]] if (n - 1) % 2 else [])
    return [(z, DLO_TOP(z) - inset_top) for z in zs] + [(z, DLO_BOT(z) + inset_bot) for z in reversed(bz)]


# ---------------------------------------------------------------- body details
def body_cuts(S):
    glass = ("glass", GLASS)
    rub = ("baked", RUBBER)
    blk = ("baked", 0x18181b)
    paint = ("paint", K.PAINT)
    cuts, cuts2, adds = [], [], MD()
    for sx in (1, -1):
        sf = side_frame(sx)
        # Greenhouse: black band over the whole DLO (B pillar, division bar, mirror sail), then the glass in recesses.
        cuts.append(K.pocket(S, sf, band(0.935, -1.388, 0.0, 0.0, 18), 0.004, blk, blk, rows=6, cols=18))
        cuts2.append(K.pocket(S, sf, band(0.84, -0.215, 0.016, 0.012, 10), 0.012, glass, rub, rows=5, cols=7))
        cuts2.append(K.pocket(S, sf, band(-0.30, -1.03, 0.016, 0.012, 8), 0.012, glass, rub, rows=5, cols=6))
        cuts2.append(K.pocket(S, sf, band(-1.075, -1.345, 0.016, 0.012, 6), 0.012, glass, rub, rows=5, cols=4))
        # Door shut lines: front door front edge, B pillar, rear door round the arch, door bottoms.
        arc = [(WHEEL_Z[1] + 0.425 * math.cos(math.radians(a)), WHEEL_R + 0.425 * math.sin(math.radians(a))) for a in range(80, -5, -10)]
        for pts in ([(0.935, 0.335), (0.935, 0.99)], [(-0.255, 0.335), (-0.255, 1.03)],
                    [(-1.385, 1.092), (-1.33, 0.90)] + arc, [(0.935, 0.335), (-0.87, 0.335)]):
            cuts.append(K.groove(S, sf, pts, step=0.1))
        # Front bumper split line, headlamp corner down to the arch.
        cuts.append(K.groove(S, sf, [(2.02, 0.82), (1.93, 0.72), (1.80, 0.62), (1.64, 0.53)], step=0.06))
        # Body-colour pull handles in finger recesses, under the shoulder crease.
        for z in (0.06, -1.03):
            y = 0.895
            p, n = sf.on(S, z, y)
            hd = K.rbox(-0.011, 0.011, -0.015, 0.015, -0.068, 0.068, r=0.010, seg=1, mat="paint", col=K.PAINT)
            adds.extend(K.transform(hd, _orient(p + n * 0.004, n)))
            cuts.append(K.pocket(S, sf, rrect(z - 0.06, z + 0.06, y - 0.03, y + 0.03, 0.028), 0.007, paint, paint, rows=5, cols=5))
        # Tail lamp: from the trunk lid round the corner into the rear wing; red lens, white reversing band, dark band.
        df = diag(-0.55 * sx, 0.835)
        u_in, u_out = u_of(df, 0.47 * sx, Z_TAIL), u_of(df, 0.888 * sx, -2.0)
        U = lambda f: lerp(u_in, u_out, f)
        tl = [(U(0.0), 0.95), (U(0.0), 1.05), (U(0.5), 1.078), (U(1.0), 1.066), (U(1.0), 0.99), (U(0.6), 0.93), (U(0.3), 0.93)]
        cuts.append(K.pocket(S, df, poly(tl, [0.02, 0.02, 0.08, 0.025, 0.04, 0.08, 0.05]), 0.01, ("lens_rear", 0xffffff), blk, rows=6, cols=10))
        cuts2.append(K.pocket(S, df, poly([(U(0.03), 0.957), (U(0.03), 0.982), (U(0.33), 0.975), (U(0.33), 0.94)], 0.008, 2), 0.014, ("baked", 0xe8e6e1), blk, rows=4, cols=6))
        cuts2.append(K.pocket(S, df, poly([(U(0.05), 1.01), (U(0.05), 1.035), (U(0.9), 1.052), (U(0.9), 1.03)], 0.008, 2), 0.014, ("baked", 0x6e1218), blk, rows=3, cols=8))
        # Headlamp: swept up the fender from the grille corner; dark chrome housing, lit reflector, projector, DRL.
        hf = diag(-0.6 * sx, -0.8)
        u_in, u_out = u_of(hf, 0.495 * sx, 2.232), u_of(hf, 0.868 * sx, 1.95)
        U = lambda f: lerp(u_in, u_out, f)
        hl = [(U(0.0), 0.728), (U(0.0), 0.805), (U(0.5), 0.84), (U(0.93), 0.89), (U(1.0), 0.88), (U(0.97), 0.84), (U(0.6), 0.775), (U(0.25), 0.73)]
        cuts.append(K.pocket(S, hf, poly(hl, [0.015, 0.02, 0.08, 0.02, 0.015, 0.05, 0.06, 0.05]), 0.022, ("baked", 0x3a3e45), ("baked", 0x8d939b), rows=7, cols=10))
        lit = [(U(0.03), 0.747), (U(0.03), 0.786), (U(0.52), 0.818), (U(0.58), 0.785), (U(0.3), 0.75)]
        cuts2.append(K.pocket(S, hf, poly(lit, 0.012), 0.03, ("lens_front", 0xffffff), ("baked", 0x8d939b), rows=6, cols=7))
        drl = [(U(0.04), 0.795), (U(0.5), 0.832), (U(0.91), 0.882), (U(0.93), 0.871), (U(0.5), 0.824), (U(0.04), 0.788)]
        cuts2.append(K.pocket(S, hf, poly(drl, 0.004, 1), 0.03, ("lens_front", 0xffffff), ("baked", 0x8d939b), rows=4, cols=10))
        p, n = hf.on(S, U(0.72), 0.835)
        adds.extend(K.disc(p - n * 0.016, n, 0.028, 16, "baked", 0x50555c))
        adds.extend(K.disc(p - n * 0.012, n, 0.02, 16, "lens_front"))
    cuts.append(K.groove(S, side_frame(-1), circle(-1.80, 0.93, 0.062, 28), closed=True, step=0.02))  # fuel flap

    # Windscreen with a black cowl under it, parked wipers.
    wf = slope_frame(WS_K, 1.13)
    ws = poly([(-0.75, 0.035), (0.75, 0.035), (0.535, 0.895), (-0.535, 0.895)], [0.05, 0.05, 0.08, 0.08], 5)
    cuts2.append(K.pocket(S, wf, ws, 0.012, glass, rub, rows=7, cols=8))
    cuts.append(K.pocket(S, wf, rrect(-0.79, 0.79, -0.075, 0.03, 0.02), 0.006, ("baked", BLACK), ("baked", BLACK), rows=5, cols=12))
    for x0, x1, v in ((-0.64, -0.03, 0.06), (0.05, 0.67, 0.05)):
        adds.extend(K.strip(S, wf, [(x0, v), (x1, v + 0.028)], 0.016, 0.012, col=0x111113, base=0.0, step=0.08))

    # Rear window, between the C pillars.
    rwf = slope_frame(RW_K, -1.64, rear=True)
    rw = poly([(-0.585, 0.035), (0.585, 0.035), (0.515, 0.565), (-0.515, 0.565)], [0.08, 0.08, 0.09, 0.09], 5)
    cuts2.append(K.pocket(S, rwf, rw, 0.012, glass, rub, rows=7, cols=10, out=0.02))

    # Hood shut line, from the cowl along the fender tops and over the grille.
    hood = [(0.78, 1.19), (0.787, 1.45), (0.778, 1.70), (0.745, 1.92), (0.66, 2.07), (0.50, 2.155), (0.25, 2.19), (0.0, 2.196)]
    cuts.append(K.groove(S, TOP, hood + [(-x, z) for x, z in reversed(hood[:-1])], step=0.07))
    # Trunk lid: front edge behind the rear window, sides down the rear face to the bumper.
    lid = [(0.56, -2.222), (0.575, -2.0), (0.57, -1.742), (0.0, -1.75)]
    cuts.append(K.groove(S, TOP, lid + [(-x, z) for x, z in reversed(lid[:-1])], step=0.07))
    for sx in (1, -1):
        cuts.append(K.groove(S, REAR, [(0.56 * sx, 1.10), (0.555 * sx, 0.90), (0.55 * sx, 0.62)], step=0.06))

    # Front: wide low grille band between the headlamps (their inner ends flow into its top corners), thin chrome
    # surround, fine slats, no badge.
    gr = poly([(-0.43, 0.655), (0.43, 0.655), (0.505, 0.79), (-0.505, 0.79)], [0.025, 0.025, 0.02, 0.02], 3)
    cuts.append(K.pocket(S, FRONT, gr, 0.024, ("baked", 0x141416), ("baked", BLACK), rows=6, cols=12))
    adds.extend(K.strip(S, FRONT, gr, 0.010, 0.006, closed=True, col=CHROME, base=-0.003, step=0.08, taper_ends=0))
    for y in (0.68, 0.707, 0.734, 0.761):
        w = 0.43 + 0.075 * (y - 0.655) / 0.135
        adds.extend(K.strip(S, FRONT, [(-w + 0.015, y), (w - 0.015, y)], 0.009, 0.01, col=0x34353a, base=-0.02, step=0.2, taper_ends=0))
    # Lower intake: wide black trapezoid across the bumper, meeting the fog recesses; the plate sits on it.
    li = poly([(-0.47, 0.262), (0.47, 0.262), (0.535, 0.44), (-0.535, 0.44)], [0.03, 0.03, 0.03, 0.03], 3)
    cuts.append(K.pocket(S, FRONT, li, 0.024, ("baked", DARK), ("baked", BLACK), rows=6, cols=12))
    for y in (0.30, 0.345, 0.39):
        w = 0.47 + 0.065 * (y - 0.262) / 0.178
        adds.extend(K.strip(S, FRONT, [(-w + 0.02, y), (w - 0.02, y)], 0.011, 0.01, col=0x26272b, base=-0.02, step=0.2, taper_ends=0))
    adds.extend(K.strip(S, FRONT, [(-0.62, 0.228), (0.62, 0.228)], 0.03, 0.012, col=BLACK, base=-0.004, step=0.1))
    for sx in (1, -1):
        # Fog lamp in a black corner recess, lamp at its inner end.
        ff = diag(-0.7 * sx, -0.714)
        u_in, u_out = u_of(ff, 0.54 * sx, 2.25), u_of(ff, 0.84 * sx, 2.12)
        U = lambda f: lerp(u_in, u_out, f)
        fo = [(U(-0.02), 0.27), (U(-0.02), 0.44), (U(0.45), 0.475), (U(1.0), 0.49), (U(1.0), 0.40), (U(0.55), 0.275)]
        cuts.append(K.pocket(S, ff, poly(fo, [0.03, 0.035, 0.05, 0.025, 0.05, 0.04], 3), 0.02, ("baked", 0x1e1f23), ("baked", DARK), rows=6, cols=8))
        p, n = ff.on(S, U(0.25), 0.37)
        adds.extend(K.disc(p - n * 0.016, n, 0.044, 14, "baked", 0x9aa0a8))
        adds.extend(K.disc(p - n * 0.012, n, 0.032, 14, "lens_front"))
        # Sculpted corner: a shallow painted blade sweeping up from the fog recess toward the wheel arch.
        sc = [(U(0.25), 0.51), (U(0.8), 0.525), (U(1.12), 0.56), (U(1.2), 0.64), (U(0.95), 0.64), (U(0.55), 0.59), (U(0.28), 0.55)]
        cuts.append(K.pocket(S, ff, poly(sc, [0.02, 0.06, 0.05, 0.02, 0.06, 0.06, 0.02], 3), SCULPT, paint, paint, rows=6, cols=9))
    p, n = FRONT.on(S, 0.0, 0.335)
    adds.extend(plate(p + n * 0.006, n))  # mounted over the lower intake

    # Rear: plate recess on the lid, chrome bar between the lamps.
    cuts.append(K.pocket(S, REAR, rrect(-0.285, 0.285, 0.73, 0.87, 0.02), 0.012, paint, paint, rows=5, cols=7))
    p, n = REAR.on(S, 0.0, 0.80)
    adds.extend(plate(p - n * 0.008, n))
    adds.extend(K.strip(S, REAR, [(-0.455, 0.985), (0.455, 0.985)], 0.024, 0.006, col=CHROME, base=-0.002, step=0.08))
    return cuts, cuts2, adds


# ---------------------------------------------------------------- rear bumper: swept, body colour, stands proud at
# the back and sinks into the body along the sides
def plan_path(z_from):
    zs = sorted((z for z in stations() if z <= z_from), reverse=True)
    zs = zs[:-1:2] + [zs[-1]]
    end = Z_TAIL
    xe = W(end)
    left = [(W(z), z) for z in zs] + [(xe * (1 - t), end) for t in (0.25, 0.5, 0.75)] + [(0.0, end)]
    pts = left + [(-x, z) for x, z in reversed(left[:-1])]
    path = []
    for i, (x, z) in enumerate(pts):
        a = Vector(pts[max(0, i - 1)])
        b = Vector(pts[min(len(pts) - 1, i + 1)])
        t = (b - a).normalized()
        n = Vector((t.y, -t.x))
        if n.dot(Vector((x, z + 1.0))) < 0:
            n = -n
        path.append(((x, 0.0, z), (n.x, 0, n.y)))
    return path


def build_rear_bumper():
    rings = []
    for p, out in plan_path(-1.55):
        e = lerp(-0.03, 0.022, K.smoothstep(-1.95, -2.2, p[2]))
        prof = [(-0.12, 0.262), (-0.05, 0.262), (-0.03 + e, 0.30), (0.004 + e, 0.42), (0.004 + e, 0.60),
                (-0.004 + e, 0.648), (-0.03 + e, 0.664), (-0.12, 0.664)]
        prof = rounded(prof, [0.01, 0.03, 0.05, 0.15, 0.1, 0.02, 0.01, 0.01], 1, [1, 2, 2, 2, 2, 2, 1, 1], closed=True)
        P, O = Vector(p), Vector(out).normalized()
        rings.append([P + O * a + Vector((0, b, 0)) for a, b in prof])
    return K.obj(K.loft(rings, mat="paint", col=K.PAINT, cap_steps=1), "bumper_r", sharp=50)


def rear_bumper_cuts(R):
    cuts, adds = [], MD()
    df = poly([(-0.74, 0.29), (0.74, 0.29), (0.68, 0.40), (-0.68, 0.40)], [0.03, 0.03, 0.04, 0.04], 3)
    cuts.append(K.pocket(R, REAR, df, 0.014, ("baked", 0x1b1b1e), ("baked", DARK), rows=6, cols=14))
    for sx in (1, -1):
        p, n = REAR.on(R, 0.72 * sx, 0.47)
        adds.extend(K.transform(K.rbox(-0.003, 0.003, -0.011, 0.011, -0.06, 0.06, r=0.004, seg=2, col=0x8c1d22), _orient(p, n)))
    return cuts, adds


SCULPT = 0.008  # depth of the painted corner recess


def inset_surf(body, d):
    # The body skin pushed in by d: lets the painted recess floor take smooth skin normals in keep_normals.
    me = body.data.copy()
    for v in me.vertices:
        v.co -= v.normal * d
    o = bpy.data.objects.new("inset", me)
    bpy.context.scene.collection.objects.link(o)
    s_ = K.Surf(o)
    bpy.data.objects.remove(o)
    return s_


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


# ---------------------------------------------------------------- wheels: tyre, two-tone 5x2-spoke alloy
def build_wheel(sx):
    md = MD()
    R = WHEEL_R
    tyre = [(0.232, -0.094), (0.258, -0.103), (0.30, -0.104), (0.324, -0.093), (R, -0.06), (0.332, -0.02),
            (0.332, 0.02), (R, 0.06), (0.324, 0.093), (0.30, 0.104), (0.258, 0.103), (0.232, 0.094)]
    t = K.lathe(tyre, 26, col=0x262528, ref=(4, (0, 1)))
    for i, f in enumerate(t.f):
        c = sum((t.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) > 0.326:
            t.c[i] = 0x1b1b1d
    md.extend(t)
    md.extend(K.lathe([(0.232, 0.094), (0.226, 0.093), (0.220, 0.084), (0.213, 0.079)], 26, col=0xd4d8dd, ref=(1, (1, 0))))
    md.extend(K.lathe([(0.213, 0.079), (0.207, 0.05), (0.203, -0.07)], 26, col=0x2a2b2f, ref=(1, (0, -1))))
    md.extend(K.lathe([(0.203, -0.07), (0.0, -0.07)], 16, col=0x1d1e21, ref=(0, (1, 0))))
    md.extend(K.lathe([(0.168, -0.035), (0.07, -0.035)], 24, col=0x6a6d72, ref=(0, (1, 0))))  # brake disc
    # Spokes: five V pairs from the hub to the rim, front face slightly dished.
    for k in range(5):
        base = 2 * math.pi * k / 5
        for side in (-1, 1):
            rings = []
            for s in (0.0, 0.5, 1.0):
                r = lerp(0.056, 0.214, s)
                ang = base + side * lerp(0.075, 0.15, s)
                w = lerp(0.024, 0.038, s) / 2
                xf = lerp(0.086, 0.075, s) - 0.006 * math.sin(math.pi * s)
                xb = xf - 0.024
                prof = [(xb, w), (xf - 0.005, w), (xf, w - 0.005), (xf, -w + 0.005), (xf - 0.005, -w), (xb, -w)]  # outward winding
                ca, sa = math.cos(ang), math.sin(ang)
                rings.append([(x, r * ca - tt * sa, r * sa + tt * ca) for x, tt in prof])
            sp = K.loft(rings, False, False, mat="baked", col=0x6b6e75)  # ends hide in the hub and the rim
            for j in range(len(sp.f)):
                if j < 12 and j % 6 in (1, 2, 3):  # machined face and its chamfers bright, flanks dark
                    sp.c[j] = 0xd4d8dd
            md.extend(sp)
    md.extend(K.lathe([(0.0, 0.09), (0.05, 0.09), (0.068, 0.084), (0.074, 0.062)], 20, col=0xd4d8dd, ref=(1, (1, 0))))
    md.extend(K.lathe([(0.0, 0.0935), (0.026, 0.0935), (0.029, 0.089)], 16, col=0x2f3035, ref=(0, (1, 0))))
    for k in range(5):  # lug nuts between the spoke pairs
        a = 2 * math.pi * (k + 0.5) / 5
        nut = K.lathe([(0.0, 0.088), (0.009, 0.088), (0.009, 0.097), (0.0, 0.097)], 6, col=0x8a8e95, ref=(1, (0, 1)))
        md.extend(K.transform(nut, Matrix.Translation((0, 0.042 * math.cos(a), 0.042 * math.sin(a)))))
    w = K.obj(md, "wheel", closed=False, sharp=40)
    if sx < 0:
        w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
        w.data.flip_normals()
    return w


# ---------------------------------------------------------------- interior, mirrors
def build_interior():
    rings = []
    for z in (1.05, 0.30, -0.2, -1.05, -1.55):
        yt, w, yb, ysh, ycr, cr, wt = sec(z)
        half = [(0, 0.62), (w - 0.08, 0.62), (w - 0.07, ysh - 0.02), (wt - 0.05, yt - cr - 0.04), (0, yt - 0.05)]
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    shell = K.obj(K.loft(rings, mat="interior", col=0xffffff, cap_steps=1), "interior")
    shell.data.flip_normals()  # seen from the inside only
    md = MD()
    seat = 0x2c2e33
    for sx in (1, -1):
        x0, x1 = sorted((0.16 * sx, 0.64 * sx))
        md.extend(K.rbox(x0, x1, 0.62, 0.80, -0.20, 0.30, r=0.05, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.02, x1 - 0.02, 0.78, 1.28, -0.34, -0.18, r=0.05, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.11, x1 - 0.11, 1.30, 1.44, -0.33, -0.23, r=0.04, seg=1, col=seat))
    md.extend(K.rbox(-0.74, 0.74, 0.62, 0.80, -1.10, -0.68, r=0.05, seg=1, col=seat))
    md.extend(K.rbox(-0.72, 0.72, 0.78, 1.22, -1.24, -1.08, r=0.05, seg=1, col=seat))
    md.extend(K.rbox(-0.80, 0.80, 0.80, 1.02, 0.62, 1.05, r=0.06, seg=1, col=0x232428))
    md.extend(K.rbox(-0.60, 0.60, 1.15, 1.165, -1.62, -1.22, r=0.0, seg=1, col=0x1c1d20))  # parcel shelf
    sw = K.lathe([(0.17, -0.012), (0.185, 0.0), (0.17, 0.012), (0.155, 0.0)], 20, col=0x1a1a1d)
    md.extend(K.transform(sw, Matrix.Translation((0.37, 1.0, 0.56)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(25), 4, "Z")))
    md.extend(K.rbox(-0.11, 0.11, 1.36, 1.41, 0.17, 0.19, r=0.01, seg=1, col=0x1a1a1d))  # rear-view mirror
    return shell, K.obj(md, "cabin", closed=False)


def build_mirrors():
    mm = MD()
    for sx in (1, -1):
        rings = []
        # Housing: lofted rounded sections growing outward, body colour; black foot, glass on the rear face.
        for x, zc, yc, hz, hy, r in ((0.87, 0.89, 1.09, 0.05, 0.05, 0.03), (0.91, 0.875, 1.10, 0.066, 0.07, 0.045),
                                     (0.97, 0.862, 1.108, 0.071, 0.078, 0.05), (1.012, 0.853, 1.108, 0.064, 0.072, 0.047),
                                     (1.031, 0.85, 1.108, 0.046, 0.054, 0.034)):
            sec_ = rrect(zc - hz, zc + hz, yc - hy, yc + hy, r, 2)
            rings.append([(x * sx, y, z) for z, y in sec_])
        mm.extend(K.loft(rings, mat="paint", col=K.PAINT, cap_steps=2))
        fx0, fx1 = sorted((0.84 * sx, 0.90 * sx))
        mm.extend(K.rbox(fx0, fx1, 1.02, 1.09, 0.85, 0.95, r=0.015, seg=2, col=BLACK))
        gx0, gx1 = sorted((0.93 * sx, 1.012 * sx))
        mm.extend(K.rbox(gx0, gx1, 1.04, 1.175, 0.785, 0.793, r=0.004, seg=1, col=0x39414a))
    return K.obj(mm, "mirrors", sharp=50)


# ---------------------------------------------------------------- taxi parts
SIGN_Z = (-0.318, -0.063)
SIGN_HW = 0.28
SIGN_H = 0.142


def text_mesh(s, height, stretch, bold):
    # Blender's built-in font (has the dotted capital I) -> filled, slightly extruded mesh, glyph origin bottom-left.
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = s
    cu.resolution_u = 2
    cu.offset = bold
    cu.extrude = 0.02
    cu.space_character = 1.08
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob)
    xs = [v.co.x for v in me.vertices]
    cap = 0.69 + 2 * bold  # cap height of the font at size 1
    s_ = height / cap
    cx = (min(xs) + max(xs)) / 2
    md = MD()
    md.add([((v.co.x - cx) * s_ * stretch, (v.co.y + bold) * s_, (v.co.z + 0.02) * s_) for v in me.vertices],
           [tuple(p.vertices) for p in me.polygons], "baked", 0x111111)
    bpy.data.meshes.remove(me)
    return md


def build_roof_sign(S):
    z0, z1 = SIGN_Z
    zc, hl = (z0 + z1) / 2, (z1 - z0) / 2
    # Base sits on the roof at the box's lowest roof point (the outer edges), foot sunk into the roof.
    y0 = min(TOP.on(S, SIGN_HW * sx, z)[0].y for sx in (1, -1) for z in (z0, z1)) + 0.002
    slant = 0.022
    bm = bmesh.new()
    vs = []
    for x in (-SIGN_HW, SIGN_HW):
        for y, h in ((y0, hl), (y0 + SIGN_H, hl - slant)):
            for z in (zc - h, zc + h):
                vs.append(bm.verts.new((x, y, z)))
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.016, segments=2, affect="EDGES", profile=0.5, clamp_overlap=True)
    md = MD()
    md.add([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], "baked", 0xf6c718)
    bm.free()
    md.extend(K.rbox(-SIGN_HW + 0.03, SIGN_HW - 0.03, y0 - 0.025, y0 + 0.004, z0 + 0.02, z1 - 0.02, r=0.006, seg=1, col=0x1d1d20))
    # "TAKSİ" on both slanted faces, reading left to right from in front of and from behind the car.
    a = math.atan2(slant, SIGN_H)
    for side in (1, -1):
        up = Vector((0, math.cos(a), -side * math.sin(a)))
        nrm = Vector((0, math.sin(a), side * math.cos(a)))
        xdir = Vector((side, 0, 0))
        ctr = Vector((0, y0 + SIGN_H / 2, zc + side * (hl - slant / 2)))
        t = text_mesh("TAKS\u0130", 0.072, 1.32, 0.03)
        ys = [v.y for v in t.v]
        dy = (min(ys) + max(ys)) / 2
        t.v = [ctr + xdir * v.x + up * (v.y - dy) + nrm * (v.z - 0.0012) for v in t.v]
        md.extend(t)
    return K.obj(md, "roof_sign", closed=True, sharp=50)


def build_strip(S):
    # Two rows of black/white squares on each side, one run per door (broken at the shut lines), lying 2.5 mm off
    # the body surface with short walls sunk into it.
    md = MD()
    rows, y0, cell = 2, 0.385, 0.034
    runs = [(0.905, -0.228), (-0.282, -0.842)]
    for sx in (1, -1):
        sf = side_frame(sx)
        k = 0
        for za, zb in runs:
            n = max(1, round(abs(za - zb) / cell))
            dz = (zb - za) / n
            grid = [[sf.on(S, za + dz * j, y0 + cell * i) for j in range(n + 1)] for i in range(rows + 1)]
            top = [[p + nn * 0.0025 for p, nn in row] for row in grid]
            bot = [[p - nn * 0.002 for p, nn in row] for row in grid]
            for i in range(rows):
                for j in range(n):
                    q = [top[i][j], top[i][j + 1], top[i + 1][j + 1], top[i + 1][j]]
                    nn = grid[i][j][1]
                    if (q[1] - q[0]).cross(q[2] - q[0]).dot(nn) < 0:
                        q.reverse()
                    col = 0x141416 if (i + j + k) % 2 == 0 else 0xf2f2ee
                    md.add(q, [(0, 1, 2, 3)], "baked", col)
            k += n
            loop = [(0, j) for j in range(n + 1)] + [(i, n) for i in range(1, rows + 1)] + \
                   [(rows, j) for j in range(n - 1, -1, -1)] + [(i, 0) for i in range(rows - 1, 0, -1)]
            ctr = sum((grid[i][j][0] for i, j in loop), Vector()) / len(loop)
            for (i0, j0), (i1, j1) in zip(loop, loop[1:] + loop[:1]):
                q = [top[i0][j0], top[i1][j1], bot[i1][j1], bot[i0][j0]]
                nrm = (q[1] - q[0]).cross(q[2] - q[0])
                if nrm.dot((q[0] + q[1]) / 2 - ctr) < 0:
                    q.reverse()
                md.add(q, [(0, 1, 2, 3)], "baked", 0x141416)
    return K.obj(md, "taxi_strip", closed=False, smooth=False)


AO_RAD = 0.06


def bake_colors(objs, surfs, rays=64, dist=0.9, strength=0.62, grad=(0.88, 1.0, 0.3, 1.6)):
    # carkit's bake, but vertices lying on an original smooth surface cast their AO rays around that surface's normal
    # instead of the vertex normal: at groove and pocket edges the vertex normal leans into the cut, and the long
    # boolean triangles spread that darkness across the panels as smudges.
    from mathutils.bvhtree import BVHTree
    verts, polys = [], []
    for o in objs:
        me = o.data
        off = len(verts)
        verts += [o.matrix_world @ v.co for v in me.vertices]
        polys += [[off + i for i in p.vertices] for p in me.polygons if K.MAT_NAMES[p.material_index] != "glass"]
    g = len(verts)
    verts += [Vector((-20, -0.001, -20)), Vector((20, -0.001, -20)), Vector((20, -0.001, 20)), Vector((-20, -0.001, 20))]
    polys.append([g, g + 1, g + 2, g + 3])
    tree = BVHTree.FromPolygons(verts, polys)
    dirs = []
    for i in range(rays):
        zz = (i + 0.5) / rays
        a = i * 2.399963
        rr = math.sqrt(1 - zz * zz)
        dirs.append(Vector((math.cos(a) * rr, math.sin(a) * rr, zz)))
    for o in objs:
        me = o.data
        fcol = me.attributes["fcol"]
        rot = o.matrix_world.to_3x3()
        ao = []
        on_surf = []
        for v in me.vertices:
            n = (rot @ v.normal).normalized()
            co = o.matrix_world @ v.co
            flag = -1
            if o.name == "body":
                for si, S in enumerate(surfs):
                    loc, fn, idx, dd = S.bvh.find_nearest(co, 0.0015)
                    if loc is not None:
                        sn = S.normal_at(loc, idx, fn)
                        if sn.dot(n) > 0.3:
                            n, flag = sn, si
                        break
            on_surf.append(flag)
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
        for si in range(len(surfs)):
            # Spatial smoothing among the vertices on the same smooth skin, so neighbours joined only through long
            # boolean slivers still agree (per skin: the rear bumper's buried parts must not darken the body).
            from mathutils.kdtree import KDTree
            idx_s = [i for i, f in enumerate(on_surf) if f == si]
            if not idx_s:
                continue
            kd = KDTree(len(idx_s))
            for k, i in enumerate(idx_s):
                kd.insert(me.vertices[i].co, k)
            kd.balance()
            new = list(ao)
            for i in idx_s:
                acc = wsum = 0.0
                for _, k, d in kd.find_range(me.vertices[i].co, AO_RAD):
                    wt = 1 - d / AO_RAD
                    acc += ao[idx_s[k]] * wt
                    wsum += wt
                new[i] = acc / wsum
            ao = new
        att = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        for p in me.polygons:
            base = K.srgb(fcol.data[p.index].value)
            paint = K.MAT_NAMES[p.material_index] == "paint"
            for li, vi in zip(p.loop_indices, p.vertices):
                a = 1 - strength * ao[vi]
                if paint:
                    a *= lerp(grad[0], grad[1], K.smoothstep(grad[2], grad[3], (o.matrix_world @ me.vertices[vi].co).y))
                att.data[li].color = (base[0] * a, base[1] * a, base[2] * a, 1)
        me.color_attributes.active_color = att
        me.attributes.remove(fcol)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.make_materials(GLASS)
    body = build_body()
    S = K.Surf(body)
    S_in = inset_surf(body, SCULPT)
    cuts, cuts2, adds = body_cuts(S)
    roof_p, _ = TOP.on(S, 0.0, -0.55)
    rwf = slope_frame(RW_K, -1.64, rear=True)
    rear_p, rear_n = rwf.on(S, 0.0, (-1.322 + 1.64) / math.cos(math.atan(RW_K)))
    sign = build_roof_sign(S)
    strip = build_strip(S)
    print("[taxi] body before cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts)
    print("[taxi] after cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts2)
    print("[taxi] after cuts2", K.tri_count([body]), flush=True)
    K.cut(body, [arch_cutter()])
    rb = build_rear_bumper()
    R = K.Surf(rb)
    rcuts, radds = rear_bumper_cuts(R)
    adds.extend(radds)
    K.cut(rb, rcuts + [arch_cutter()])
    under = K.obj(K.rbox(-0.62, 0.62, 0.20, 0.60, -2.0, 1.95, r=0.02, seg=1, col=0x0e0e10), "under")
    details = K.obj(adds, "details", closed=False, sharp=40)
    shell, cabin = build_interior()
    parts = [body, rb, under, details, shell, cabin, build_mirrors()]
    print("[taxi] tris per part", {o.name: K.tri_count([o]) for o in parts}, flush=True)
    md = K.join(parts, "body")
    for o in parts:
        bpy.data.objects.remove(o)
    body = K.obj(md, "body", closed=False, sharp=40)
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(body.data)
    bm.free()
    wheels = []
    for name, sx, z in (("wheel_FL", 1, WHEEL_Z[0]), ("wheel_FR", -1, WHEEL_Z[0]), ("wheel_RL", 1, WHEEL_Z[1]), ("wheel_RR", -1, WHEEL_Z[1])):
        w = build_wheel(sx)
        w.name = w.data.name = name
        w.location = Vector((sx * WHEEL_X, WHEEL_R, z))
        wheels.append(w)
    for o in [body, sign, strip] + wheels:
        K.shade(o)
    K.keep_normals(body, [S, R, S_in])
    bake_colors([body, sign, strip] + wheels, [S, R, S_in])
    socks = [
        K.empty("socket_roof", roof_p + Vector((0, 0.004, 0))),
        K.empty("socket_mirror", (0, 1.389, 0.157)),
        K.empty("socket_rear", rear_p + rear_n * 0.014, math.atan2(rear_n.y, -rear_n.z)),
        K.empty("socket_horn", (0, 0.418, 2.115)),
    ]
    objs = [body, sign, strip] + wheels + socks
    print(f"[taxi] tris body {K.tri_count([body])} sign {K.tri_count([sign])} strip {K.tri_count([strip])} wheels {K.tri_count(wheels)} total {K.tri_count(objs)}", flush=True)
    for e in socks:
        print("[taxi]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)
    K.to_blender(objs)
    K.export(objs, OUT)
    print(f"[taxi] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "taxi_v2.blend"))
        K.studio([("q_front", (7.2, 1.6, 6.4)), ("side", (15.0, 1.0, 0.0)), ("q_rear", (-8.8, 2.7, -8.4)),
                  ("detail", (3.6, 1.35, 5.6)), ("chase", (0.0, 3.0, -7.5)), ("top", (5.0, 9.0, -3.0))],
                 RENDER_DIR, "taxi", paint_hex=0xe2b231, lens=70)


main()
