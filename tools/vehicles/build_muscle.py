# Builds the muscle car (a generic late-60s fastback coupe, no badges) with carkit, straight to the vehicle GLB
# contract (src/carModel.ts): body + wheel_FL/FR/RL/RR at the hubs + socket_roof/mirror/rear/horn.
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_muscle.py -- [--render DIR]
#
# Run from the worktree root; writes public/models/vehicles/muscle.glb (--render: studio renders + .blend to DIR).
# Proportions: 4.80 m long, 2.744 m wheelbase, 1.35 m roof, long hood sloping to a shark nose, low belt, fastback
# roof running in one line down to a short ducktail deck, coke-bottle sides with rear haunches.
import bpy, math, os, sys
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit as K  # noqa: E402
from carkit import MD, Frame, pchip, rounded, rrect, circle, side_frame, FRONT, REAR, TOP, lerp, smoothstep  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "muscle.glb")

# ---------------------------------------------------------------- key dimensions (game metres)
ZN, Z_TAIL = 2.385, -2.37  # body ends (the rear bumper reaches -2.40)
WHEEL_R, WHEEL_X = 0.346, 0.7525
WHEEL_Z = (1.4575, -1.2865)
WHEEL_HW = (0.1225, 0.1425)  # tyre half widths front / rear (fat rears)
ARCH_R = 0.372

BLACK = 0x1c1c1f
SATIN = 0x161618
DARK = 0x0d0d0f
CHROME = 0xc3c7cd
CHROME_D = 0x8e939a
GLASS = 0x1a222b

# Side profile: centre top (nose -> hood -> cowl -> windscreen -> roof -> fastback -> ducktail).
_ws = lambda z: 0.965 + 0.56 * (0.80 - z)  # windscreen line
Y_TOP = pchip([
    (ZN, 0.800), (ZN - 0.003, 0.812), (ZN - 0.01, 0.821), (ZN - 0.025, 0.828), (ZN - 0.07, 0.834), (2.15, 0.848),
    (1.80, 0.874), (1.40, 0.905), (1.00, 0.940), (0.88, 0.955), (0.80, 0.965), (0.70, _ws(0.70)), (0.50, _ws(0.50)),
    (0.32, _ws(0.32)), (0.25, 1.280), (0.19, 1.309), (0.12, 1.328), (0.02, 1.342), (-0.15, 1.350), (-0.40, 1.343),
    (-0.70, 1.312), (-1.00, 1.248), (-1.37, 1.137), (-1.70, 1.045), (-1.95, 0.990), (-2.10, 0.973), (-2.22, 0.976),
    (-2.30, 0.988), (-2.345, 0.996), (-2.362, 0.991), (Z_TAIL, 0.976),
])
# Underside: the shark nose leans forward (top ahead of the bottom), valances sweep up under the bumpers.
YB = pchip([
    (ZN, 0.66), (ZN - 0.003, 0.62), (ZN - 0.01, 0.58), (ZN - 0.022, 0.53), (ZN - 0.04, 0.48), (ZN - 0.06, 0.44),
    (ZN - 0.09, 0.39), (ZN - 0.14, 0.33), (ZN - 0.21, 0.27), (ZN - 0.30, 0.225), (ZN - 0.42, 0.19),
    (-1.72, 0.19), (-1.90, 0.21), (-2.05, 0.24), (-2.18, 0.28), (-2.27, 0.32), (-2.33, 0.355), (-2.36, 0.385),
    (-2.367, 0.40), (Z_TAIL, 0.42),
])
# Plan: half width at the character line (the widest point). Waisted doors, swelling rear haunches.
W = pchip([
    (ZN, 0.872), (ZN - 0.003, 0.882), (ZN - 0.008, 0.888), (ZN - 0.02, 0.892), (ZN - 0.05, 0.895), (2.10, 0.897),
    (1.50, 0.898), (1.00, 0.890), (0.50, 0.878), (0.00, 0.872), (-0.50, 0.876), (-0.90, 0.905), (-1.25, 0.935),
    (-1.62, 0.933), (-1.95, 0.914), (-2.20, 0.894), (-2.30, 0.885), (-2.34, 0.874), (-2.36, 0.861), (Z_TAIL, 0.843),
])
YK = pchip([(ZN, 0.69), (2.2, 0.70), (1.5, 0.715), (0.5, 0.725), (-0.5, 0.725), (-0.9, 0.735), (-1.3, 0.76),
            (-1.8, 0.76), (Z_TAIL, 0.74)])
# Shoulder peak (fender / quarter top that rolls over into the glass shelf); rises over the haunch.
YS = pchip([(ZN, 0.776), (2.30, 0.792), (2.0, 0.82), (1.5, 0.85), (0.8, 0.872), (0.0, 0.876), (-0.5, 0.88),
            (-0.9, 0.905), (-1.25, 0.93), (-1.7, 0.94), (-2.1, 0.945), (Z_TAIL, 0.94)])
INS = pchip([(2.4, 0.03), (1.5, 0.03), (0.5, 0.032), (-0.5, 0.03), (-0.9, 0.02), (-1.3, 0.012), (-1.8, 0.014),
             (-2.4, 0.025)])
# Shelf between the shoulder peak and the glass base (over hood and deck: the gutter inside the fender peak).
SHELF = pchip([(2.4, 0.05), (0.95, 0.05), (0.80, 0.035), (-1.6, 0.035), (-1.95, 0.05), (-2.4, 0.05)])
GDY = pchip([(2.4, -0.012), (0.95, -0.012), (0.80, 0.008), (-1.6, 0.008), (-1.95, -0.008), (-2.4, -0.008)])
GW = pchip([(2.4, 0.74), (0.90, 0.76), (0.80, 0.765), (0.60, 0.71), (0.40, 0.66), (0.22, 0.612), (0.10, 0.60),
            (-0.40, 0.595), (-0.80, 0.615), (-1.20, 0.665), (-1.60, 0.725), (-1.90, 0.765), (-2.4, 0.78)])
R_GW = pchip([(2.4, 0.15), (0.85, 0.15), (0.75, 0.09), (0.30, 0.07), (-0.5, 0.07), (-1.6, 0.10), (-2.4, 0.15)])
BI = pchip([(2.4, 0.035), (2.25, 0.05), (1.95, 0.085), (-1.75, 0.085), (-2.1, 0.05), (-2.4, 0.035)])
RB = pchip([(2.4, 0.03), (2.25, 0.045), (1.95, 0.07), (-1.75, 0.07), (-2.1, 0.045), (-2.4, 0.03)])
CROWN = pchip([(2.4, 0.03), (0.9, 0.034), (0.3, 0.04), (-1.2, 0.04), (-1.9, 0.03), (-2.4, 0.028)])
# Hood bulge: a low wide scoop rising out of the hood (steep open front, fading out towards the cowl).
BUMP = pchip([(2.4, 0.0), (1.935, 0.0), (1.905, 0.048), (1.88, 0.060), (1.65, 0.060), (1.40, 0.042), (1.18, 0.013),
              (1.02, 0.0), (-2.4, 0.0)])
BUMP_W = (0.235, 0.315)
TOP_X = (0.43, 0.33, 0.29, 0.25, 0.19, 0.10)  # fixed x of the top-run points: the bulge edges need them


def half_ring(z):
    # Section, left half, bottom centre -> top centre (fixed point count):
    # rocker tuck -> character line (widest) -> shoulder peak -> shelf / glass base -> tumblehome -> roof.
    yb, yt, w = YB(z), Y_TOP(z), W(z)
    yk = max(YK(z), yb + 0.03)
    ys = max(YS(z), yk + 0.03)
    ins, shelf = INS(z), SHELF(z)
    yg = ys + GDY(z)
    gw = min(GW(z), w - ins - shelf - 0.03)
    yc = max(yg + 0.01, yt - CROWN(z))
    yw = yb + 0.45 * (yk - yb)
    pts = [(0, yb), (w - BI(z), yb), (w - 0.022, yw), (w, yk), (w - ins, ys), (w - ins - shelf, yg), (gw, yc), (0, yt)]
    radii = [0, RB(z), 0.3, 0.03, 0.035, 0.012, R_GW(z), 0]
    k_top = len(TOP_X) + 1
    nseg, narc = [2, 2, 3, 3, 2, 2, k_top], [0, 2, 1, 2, 2, 2, 3, 0]
    h = rounded(pts, radii, nseg, narc)
    # Bunch run points next to the character line and the shoulder: smooth shading spreads a crease over the
    # whole neighbouring face, so small faces there keep the lines crisp under paint.
    runs = run_slices(nseg, narc)
    for ri, ts in ((2, (0.6, 0.88)), (3, (0.15, 0.85))):
        s0, c = runs[ri]
        a, b = Vector(h[s0 - 1]), Vector(h[s0 + c])
        for j, t in enumerate(ts):
            h[s0 + j] = tuple(a.lerp(b, t))
    # Top run: cubic crown (flat at the centre, tangent to the corner fillet) plus the hood bulge.
    xe, ye = h[-(k_top + 1)]
    ce = yt - ye
    bump = BUMP(z)
    for i, x in zip(range(len(h) - k_top, len(h)), TOP_X + (0.0,)):
        x = min(x, xe * 0.92)
        s = x / xe
        y = yt - 2 * ce * s * s + ce * s * s * s
        h[i] = (x, y + bump * (1 - smoothstep(BUMP_W[0], BUMP_W[1], x)))
    return h


def run_slices(nseg, narc):
    # (first index, count) of the straight-run points of each segment in rounded()'s open-polyline output.
    idx, out = 1, []
    for i, ns in enumerate(nseg):
        if i > 0:
            idx += narc[i] + 2
        out.append((idx, ns - 1))
        idx += ns - 1
    return out


def stations():
    zs = [ZN - d for d in (0.0, 0.002, 0.005, 0.01, 0.018, 0.03, 0.045, 0.065, 0.09, 0.125, 0.17, 0.23, 0.31)]
    zs += [1.98, 1.935, 1.905, 1.875, 1.76, 1.56, 1.34, 1.12, 0.94, 0.87, 0.83, 0.80, 0.77, 0.70, 0.60, 0.50,
           0.40, 0.31, 0.25, 0.20, 0.14, 0.07, -0.02, -0.15, -0.32, -0.50, -0.68, -0.85, -1.00, -1.14, -1.27, -1.40,
           -1.53, -1.66, -1.78, -1.90, -2.02, -2.13, -2.22, -2.29, -2.325, -2.348, -2.36, -2.366, Z_TAIL]
    return sorted(zs, reverse=True)


def build_body():
    rings = []
    for z in stations():
        h = half_ring(z)
        full = h + [(-x, y) for x, y in reversed(h[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    print("[muscle] ring points", len(rings[0]), "stations", len(rings), flush=True)
    return K.obj(K.loft(rings, bow0=0.004, bow1=0.005, cap_steps=4), "body", sharp=40)


# ---------------------------------------------------------------- bumpers (thin chrome blades)
def _simplify(pts, tol):
    # Douglas-Peucker on a 2D polyline: keeps points where the outline turns, drops them along straight runs.
    if len(pts) < 3:
        return pts
    a, b = Vector(pts[0]), Vector(pts[-1])
    ab = b - a
    L = ab.length or 1e-9
    dist = [abs(ab.x * (Vector(p) - a).y - ab.y * (Vector(p) - a).x) / L for p in pts[1:-1]]
    i = max(range(len(dist)), key=dist.__getitem__)
    if dist[i] < tol:
        return [pts[0], pts[-1]]
    return _simplify(pts[:i + 2], tol)[:-1] + _simplify(pts[i + 1:], tol)


def bumper_path(S, zc, front, y=0.465, n=40):
    # Plan outline of the body at bumper height, found by casting rays in round the end of the car (outermost hit
    # over the blade's height), then its convex hull (bridges the small notch where the fender tip meets the leaning
    # nose), simplified so the corners keep their points: the blade hugs the end panel and wraps the corners.
    sg = 1 if front else -1
    left = []
    for k in range(n + 1):
        th = 0.5 * math.pi * k / n
        d = Vector((math.cos(th), 0, sg * math.sin(th)))
        hs = [S.hit(Vector((0, yy, zc)) + d * 4, -d)[0] for yy in (y - 0.022, y, y + 0.03)]
        p = max(hs, key=lambda h: (h.x * d.x + (h.z - zc) * d.z))
        left.append((p.x, p.z))
    left[-1] = (0.0, left[-1][1])
    pts = sorted(set(left + [(-x, z) for x, z in left]))
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    hull = []  # the hull chain on the far side of zc (monotone chain over x)
    for q in pts:
        while len(hull) >= 2 and sg * cross(hull[-2], hull[-1], q) >= 0:
            hull.pop()
        hull.append(q)
    out = [Vector((x, 0, z)) for x, z in _simplify(hull, 0.002)]
    path = []
    for i, q in enumerate(out):
        t = (out[min(i + 1, len(out) - 1)] - out[max(i - 1, 0)]).normalized()
        nn = Vector((t.z, 0, -t.x))
        if nn.dot(Vector((q.x, 0, q.z - zc))) < 0:
            nn = -nn
        path.append(((q.x, 0.0, q.z), (nn.x, 0, nn.z)))
    print("[muscle] bumper path points", len(path), flush=True)
    return path


def build_bumpers(S):
    fp = [(-0.04, 0.44), (0.006, 0.44), (0.022, 0.449), (0.028, 0.468), (0.024, 0.488), (0.01, 0.497), (-0.04, 0.497)]
    front = rounded(fp, [0.004, 0.008, 0.02, 0.02, 0.01, 0.006, 0.004], 1, [1, 1, 2, 2, 1, 1, 1], closed=True)
    rp = [(-0.04, 0.44), (0.006, 0.44), (0.022, 0.449), (0.028, 0.47), (0.024, 0.492), (0.01, 0.502), (-0.04, 0.502)]
    rear = rounded(rp, [0.004, 0.008, 0.02, 0.02, 0.01, 0.006, 0.004], 1, [1, 1, 2, 2, 1, 1, 1], closed=True)
    fb = K.obj(K.sweep(bumper_path(S, 1.97, True), front, col=CHROME), "bumper_f", sharp=50)
    rb = K.obj(K.sweep(bumper_path(S, -1.93, False), rear, col=CHROME), "bumper_r", sharp=50)
    return fb, rb


# ---------------------------------------------------------------- body details
WS_N = Vector((0, 0.58, 0.325)).normalized()
WS_T = Vector((0, 0.325, -0.58)).normalized()


def windscreen_frame():
    return Frame((1, 0, 0), WS_T, -WS_N, origin=(0, 0.965, 0.80))


def _orient(p, n):
    # Matrix taking local +x to the surface normal n (local y stays up-ish), placed at p.
    x = Vector(n).normalized()
    up = Vector((0, 1, 0)) if abs(x.y) < 0.9 else Vector((0, 0, 1))
    z = x.cross(up).normalized()
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = p
    return m


def plate(center, normal):
    # Plain plate, blue strip on the viewer's left.
    md = MD()
    md.extend(K.rbox(-0.004, 0.004, -0.056, 0.056, -0.26, 0.26, r=0.006, seg=1, col=0xe6e6e1))
    md.extend(K.rbox(-0.0045, 0.0045, -0.052, 0.052, 0.222, 0.254, r=0.002, seg=1, col=0x2b4c9a))
    return K.transform(md, _orient(Vector(center), normal))


def round_lamp(p, n, r, lens="lens_front", bezel=CHROME):
    # Domed lens inside a chrome bezel ring, both facing n.
    md = MD()
    md.extend(K.lathe([(0.0, 0.010), (r * 0.6, 0.007), (r, -0.006)], 16, mat=lens, col=0xffffff, ref=(0, (1, 0.2))))
    md.extend(K.lathe([(r * 0.92, -0.012), (r * 1.0, 0.006), (r * 1.15, 0.006), (r * 1.24, -0.012)], 16,
                      col=bezel, ref=(1, (1, 0.3))))
    return K.transform(md, _orient(p, n))


def pocket_var(surf, fr, poly, depth, floor, wall, rows, cols, out=0.04):
    # K.pocket with a floor depth that varies over the outline (depth(u, v)): a recess that fades in.
    grid = K._scan(poly, rows, cols)
    R, C = len(grid), cols
    hits = [[fr.on(surf, u, v) for u, v in row] for row in grid]
    md = MD()
    F = [p - n * depth(u, v) for row, hr in zip(grid, hits) for (u, v), (p, n) in zip(row, hr)]
    T = [p + n * out for hr in hits for p, n in hr]
    off = R * C
    faces, mats = [], []
    for k in range(R - 1):
        for j in range(C - 1):
            a = k * C + j
            faces.append((a, a + 1, a + C + 1, a + C))
            mats.append(floor)
            faces.append((off + a, off + a + C, off + a + C + 1, off + a + 1))
            mats.append(wall)
    loop = [(0, j) for j in range(C)] + [(k, C - 1) for k in range(1, R)] + [(R - 1, j) for j in range(C - 2, -1, -1)] + [(k, 0) for k in range(R - 2, 0, -1)]
    idx = [k * C + j for k, j in loop]
    for i in range(len(idx)):
        a, b = idx[i], idx[(i + 1) % len(idx)]
        faces.append((a, b, off + b, off + a))
        mats.append(wall)
    md.add(F + T, faces, [m for m, _ in mats], [c for _, c in mats])
    return md


def body_cuts(S):
    glass = ("glass", GLASS)
    chrome = ("baked", CHROME_D)
    blk = ("baked", BLACK)
    dark = ("baked", DARK)
    paint = ("paint", K.PAINT)
    cuts, cuts2, adds = [], [], MD()
    yg = lambda z: YS(z) + GDY(z)
    for sx in (1, -1):
        sf = side_frame(sx)
        # Tall door glass, small quarter glass tapering down with the fastback, chrome reveals.
        b0, b1 = yg(0.69) + 0.012, yg(-0.40) + 0.012
        fg = rounded([(0.69, b0), (0.25, 1.222), (0.10, 1.262), (-0.40, 1.268), (-0.40, b1)],
                     [0.02, 0.06, 0.05, 0.025, 0.02], 1, 4, closed=True)
        cuts2.append(K.pocket(S, sf, fg, 0.012, glass, chrome, rows=6, cols=7))
        q0, q1 = yg(-0.44) + 0.012, yg(-0.88) + 0.014
        qg = rounded([(-0.44, q0), (-0.44, 1.236), (-0.58, 1.218), (-0.88, q1)], [0.02, 0.025, 0.06, 0.02], 1, 4, closed=True)
        cuts2.append(K.pocket(S, sf, qg, 0.012, glass, chrome, rows=6, cols=5))
        # Door shut lines.
        for pts in ([(0.755, 0.255), (0.755, YS(0.755) - 0.006)], [(-0.53, 0.255), (-0.53, YS(-0.53) - 0.006)]):
            # Deep groove: it must still cut where the scallop has already sunk the surface.
            cuts.append(K.tube(S, sf, pts, [(-0.003, -0.036), (0.003, -0.036), (0.003, 0.03), (-0.003, 0.03)], step=0.1, col=0x101012))
        # Sculpted scallop: starts as a line behind the front wheel, deepens back along the door and runs into the
        # side intake; its top edge sits right under the character line so the two read as one strong crease.
        scal = rounded([(1.22, 0.708), (0.6, 0.712), (-0.2, 0.708), (-0.66, 0.70), (-0.70, 0.54), (-0.4, 0.575),
                        (0.1, 0.635), (0.7, 0.69)], [0.01, 0.2, 0.3, 0.03, 0.03, 0.3, 0.3, 0.2], 1, 2, closed=True)
        # Wedge-shaped floor: deepest under the top edge (a ledge that casts a shadow line), flush at the bottom
        # edge so only the crease reads, not an outline.
        vb = pchip([(1.25, 0.705), (0.7, 0.69), (0.1, 0.635), (-0.4, 0.575), (-0.72, 0.54)])
        dep = lambda u, v: 0.001 + 0.028 * smoothstep(1.2, -0.25, u) * min(1.0, max(0.0, (v - vb(u)) / max(0.708 - vb(u), 0.004))) ** 1.4
        cuts.append(pocket_var(S, sf, scal, dep, paint, paint, rows=7, cols=16))
        # Side intake: deep dark recess at the end of the scallop, one painted splitter.
        sc = rounded([(-0.64, 0.548), (-0.64, 0.698), (-0.84, 0.69), (-0.88, 0.57)], [0.02, 0.02, 0.05, 0.03], 1, 3, closed=True)
        cuts2.append(K.pocket(S, sf, sc, 0.05, dark, ("baked", 0x2a2b2f), rows=6, cols=5))
        adds.extend(K.strip(S, sf, [(-0.65, 0.622), (-0.86, 0.628)], 0.016, 0.012, base=-0.045, step=0.07,
                            mat="paint", col=K.PAINT, taper_ends=0))
        # Flared arch lips.
        for zc in WHEEL_Z:
            rr = ARCH_R + 0.012
            a0 = math.asin(max(-1.0, (0.245 - WHEEL_R) / rr))
            arc = [(zc + rr * math.cos(a), WHEEL_R + rr * math.sin(a)) for a in
                   (a0 + (math.pi - 2 * a0) * k / 40 for k in range(41))]
            adds.extend(K.strip(S, sf, arc, 0.028, 0.013, base=-0.004, step=0.085, mat="paint", col=K.PAINT, taper_ends=3))
        # Chrome rocker moulding, door handle, side markers.
        adds.extend(K.strip(S, sf, [(1.02, 0.30), (-0.86, 0.30)], 0.016, 0.006, col=CHROME, step=0.2))
        p, n = sf.on(S, -0.30, 0.80)
        hd = K.rbox(-0.008, 0.008, -0.011, 0.011, -0.07, 0.07, r=0.007, seg=1, col=CHROME)
        adds.extend(K.transform(hd, _orient(p + n * 0.004, n)))
        cuts2.append(K.pocket(S, sf, rrect(2.10, 2.22, 0.60, 0.638, 0.012), 0.008, ("baked", 0xe39a3a), ("baked", CHROME_D), rows=4, cols=5))
        cuts2.append(K.pocket(S, sf, rrect(-2.26, -2.14, 0.62, 0.658, 0.012), 0.008, ("lens_rear", 0xffffff), ("baked", CHROME_D), rows=4, cols=5))

        # Round lamps set inside the outer edges of the grille cavity.
        p, n = FRONT.on(S, 0.655 * sx, 0.625)
        adds.extend(round_lamp(p - n * 0.06, n, 0.07))
        # Turn signals in the valance under the bumper.
        cuts2.append(K.pocket(S, FRONT, rrect(*sorted((0.50 * sx, 0.70 * sx)), 0.372, 0.41, 0.014), 0.01,
                              ("baked", 0xe39a3a), ("baked", CHROME_D), rows=4, cols=6))
        # Tail lamp: wide red lens with a white reversing lamp at the inner end, chrome bezel.
        cuts2.append(K.pocket(S, REAR, rrect(*sorted((0.15 * sx, 0.745 * sx)), 0.665, 0.835, 0.03), 0.018,
                              ("lens_rear", 0xffffff), ("baked", CHROME), rows=4, cols=7))
        p, n = REAR.on(S, 0.212 * sx, 0.75)
        adds.extend(K.transform(K.rbox(-0.004, 0.004, -0.064, 0.064, -0.045, 0.045, r=0.01, seg=1, col=0xe8e6e1), _orient(p - n * 0.016, n)))
        for u in (0.32, 0.44, 0.56, 0.68):  # lens ribs
            p, n = REAR.on(S, u * sx, 0.75)
            adds.extend(K.transform(K.rbox(-0.004, 0.004, -0.072, 0.072, -0.004, 0.004, r=0.003, seg=1, col=0x6a1418), _orient(p - n * 0.016, n)))
        # Exhaust tips under the rear valance.
        ex = MD()
        ex.extend(K.lathe([(0.0, 0.0), (0.036, 0.0), (0.036, 0.16), (0.033, 0.17), (0.028, 0.165)], 16, col=CHROME, ref=(1, (0, 1))))
        ex.extend(K.lathe([(0.028, 0.165), (0.028, 0.12), (0.0, 0.12)], 16, col=DARK, ref=(0, (0, -1))))
        adds.extend(K.transform(ex, Matrix.Translation((0.50 * sx, 0.285, -2.225)) @ Matrix.Rotation(math.radians(90), 4, "Y")))

    # Windscreen with a black cowl under it, parked wipers.
    wf = windscreen_frame()
    ws = rounded([(-0.75, 0.035), (0.75, 0.035), (0.585, 0.62), (-0.585, 0.62)], [0.05, 0.05, 0.08, 0.08], 1, 5, closed=True)
    cuts2.append(K.pocket(S, wf, ws, 0.012, glass, chrome, rows=7, cols=7))
    cuts.append(K.pocket(S, wf, rrect(-0.77, 0.77, -0.07, 0.025, 0.02), 0.006, blk, blk, rows=3, cols=10))
    for x0, x1, v in ((-0.62, -0.04, 0.055), (0.06, 0.64, 0.045)):
        adds.extend(K.strip(S, wf, [(x0, v), (x1, v + 0.022)], 0.014, 0.011, col=0x111113, base=0.0))

    # Fastback rear glass between the sail panels.
    rg = rounded([(-0.53, -0.64), (0.53, -0.64), (0.64, -1.80), (-0.64, -1.80)], [0.07, 0.07, 0.07, 0.07], 1, 5, closed=True)
    cuts2.append(K.pocket(S, TOP, rg, 0.012, glass, chrome, rows=7, cols=7))

    # Hood bulge: black inset on top, dark open mouth at the front.
    cuts.append(K.pocket(S, TOP, rrect(-0.20, 0.20, 1.36, 1.86, 0.05), 0.004, ("baked", SATIN), ("baked", SATIN), rows=5, cols=6))
    yb0 = Y_TOP(1.92)
    cuts2.append(K.pocket(S, FRONT, rrect(-0.205, 0.205, yb0 + 0.008, yb0 + 0.044, 0.01), 0.045, dark, ("baked", BLACK), rows=4, cols=8))

    # Hood shut line in the gutter inside the fender peaks (open at the leading edge), deck lid shut line.
    hood = [(0.79, 2.37), (0.80, 2.10), (0.81, 1.40), (0.805, 0.94), (0.76, 0.886), (0.0, 0.88)]
    hood = hood + [(-x, z) for x, z in reversed(hood[:-1])]
    cuts.append(K.groove(S, TOP, hood, step=0.07))
    cuts.append(K.groove(S, TOP, rrect(-0.70, 0.70, -2.335, -1.88, 0.05, 3), closed=True, step=0.1))

    # Shark-nose grille cavity: deep, dark, spanning the nose between the fender tips.
    gr = rounded([(-0.745, 0.47), (0.745, 0.47), (0.76, 0.742), (0.0, 0.774), (-0.76, 0.742)], [0.04, 0.04, 0.05, 0.6, 0.05],
                 1, [3, 3, 3, 3, 3], closed=True)
    cuts.append(K.pocket(S, FRONT, gr, 0.10, ("baked", 0x0c0c0e), ("baked", 0x18181b), rows=7, cols=11))
    for y in (0.53, 0.59, 0.65, 0.71):
        adds.extend(K.strip(S, FRONT, [(-0.55, y), (0.55, y)], 0.008, 0.026, col=0x2a2b2f, base=-0.092, step=0.3, taper_ends=0))
    for k in range(11):
        x = -0.52 + k * 1.04 / 10
        adds.extend(K.strip(S, FRONT, [(x, 0.49), (x, 0.745)], 0.008, 0.02, col=0x232428, base=-0.092, step=0.3, taper_ends=0))
    p, n = FRONT.on(S, 0.0, 0.345)
    adds.extend(plate(p + n * 0.002, n))

    # Tail: black band behind the lamps with a chrome filler cap, plate above the bumper.
    cuts.append(K.pocket(S, REAR, rrect(-0.785, 0.785, 0.64, 0.86, 0.04), 0.008, blk, blk, rows=4, cols=10))
    p, n = REAR.on(S, 0.0, 0.75)
    adds.extend(K.disc(p - n * 0.004, n, 0.05, 20, "baked", CHROME, thick=0.012))
    adds.extend(K.disc(p + n * 0.009, n, 0.036, 20, "baked", CHROME_D, thick=0.004))
    cuts.append(K.pocket(S, REAR, rrect(-0.74, 0.74, 0.33, 0.44, 0.03), 0.006, blk, blk, rows=4, cols=9))
    p, n = REAR.on(S, 0.0, 0.565)
    adds.extend(plate(p + n * 0.002, n))
    return cuts, cuts2, adds


def arch_cutter():
    md = MD()
    for sx in (1, -1):
        for zc in WHEEL_Z:
            ring0, ring1 = [], []
            for i in range(56):
                a = 2 * math.pi * i / 56
                y, z = WHEEL_R + ARCH_R * math.sin(a), zc + ARCH_R * math.cos(a)
                ring0.append((0.55 * sx, y, z))
                ring1.append((1.3 * sx, y, z))
            md.extend(K.loft([ring0, ring1], mat="baked", col=0x101012, cap_steps=1))
    return md


def build_wheel(sx, hw):
    # Fat tyre with bulging sidewalls; black 5-spoke deep-dish rim behind a thin polished lip.
    md = MD()
    R = WHEEL_R
    tyre = [(0.226, -hw * 0.88), (0.25, -hw), (0.29, -hw * 1.06), (0.322, -hw * 1.0), (0.339, -hw * 0.84), (R, -hw * 0.58),
            (R, hw * 0.58), (0.339, hw * 0.84), (0.322, hw * 1.0), (0.29, hw * 1.06), (0.25, hw), (0.226, hw * 0.88)]
    t = K.lathe(tyre, 24, col=0x252527, ref=(5, (0, 1)))
    for i, f in enumerate(t.f):
        c = sum((t.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) > 0.336:
            t.c[i] = 0x1b1b1d
    md.extend(t)
    xf = hw * 0.88
    lip = [(0.226, xf), (0.232, xf + 0.004), (0.233, xf + 0.010), (0.227, xf + 0.013), (0.219, xf + 0.006)]
    md.extend(K.lathe(lip, 24, col=0xa9adb3, ref=(2, (1, 0))))
    dish = [(0.219, xf + 0.006), (0.213, xf - 0.045), (0.203, xf - 0.058), (0.11, xf - 0.043), (0.082, xf - 0.034),
            (0.068, xf - 0.02), (0.0, xf - 0.016)]
    md.extend(K.lathe(dish, 24, col=0x2a2b2f, ref=(3, (1, 0))))
    md.extend(K.lathe([(0.226, -hw * 0.88), (0.0, -hw * 0.88)], 12, col=DARK, ref=(0, (-1, 0))))
    for k in range(5):  # lug nuts
        a = 2 * math.pi * k / 5
        nut = K.lathe([(0.0, xf - 0.028), (0.009, xf - 0.028), (0.009, xf - 0.012), (0.0, xf - 0.012)], 6, col=0x8a8e95, ref=(1, (0, 1)))
        md.extend(K.transform(nut, Matrix.Translation((0, 0.042 * math.cos(a), 0.042 * math.sin(a)))))
    md.extend(K.lathe([(0.0, xf - 0.010), (0.018, xf - 0.012), (0.022, xf - 0.02)], 14, col=0x2c2d31, ref=(0, (1, 0))))
    w = K.obj(md, "wheel", closed=False, sharp=40)
    S = K.Surf(w)
    fr = Frame((0, 0, 1), (0, 1, 0), (-1, 0, 0))
    windows = []
    spoke = 0.056
    for k in range(5):
        a = 2 * math.pi * (k + 0.5) / 5 + math.pi / 2
        pts = []
        for r_, sgn in ((0.196, 1), (0.092, -1)):
            half = math.pi / 5 - math.asin(spoke / 2 / r_)
            for j in range(5):
                b = a + sgn * half * (1 - 2 * j / 4)
                pts.append((r_ * math.cos(b), r_ * math.sin(b)))
        poly = rounded(pts, [0.012] * len(pts), 1, 1, closed=True)
        windows.append(K.pocket(S, fr, poly, 0.05, ("baked", 0x0a0a0b), ("baked", 0x1a1a1d), rows=5, cols=4, out=0.03))
    K.cut(w, windows, use_self=False)
    if sx < 0:
        w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
        w.data.flip_normals()
    return w


def build_interior():
    rings = []
    for z in (0.78, 0.55, 0.0, -0.6, -1.2, -1.62):
        yt, w, ys = Y_TOP(z), W(z), YS(z)
        gw = min(GW(z), w - INS(z) - SHELF(z) - 0.03)
        half = [(0, 0.50), (w - 0.10, 0.50), (w - 0.10, ys - 0.03), (gw - 0.06, max(ys, yt - 0.07)), (0, yt - 0.05)]
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    shell = K.obj(K.loft(rings, mat="interior", col=0xffffff, cap_steps=1), "interior")
    shell.data.flip_normals()  # seen from the inside only
    md = MD()
    seat = 0x2a2b30
    for sx in (1, -1):
        x0, x1 = sorted((0.16 * sx, 0.62 * sx))
        md.extend(K.rbox(x0, x1, 0.40, 0.55, -0.32, 0.16, r=0.05, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.03, x1 - 0.03, 0.52, 1.02, -0.46, -0.30, r=0.06, seg=1, col=seat))
        md.extend(K.rbox(x0 + 0.12, x1 - 0.12, 1.02, 1.14, -0.46, -0.36, r=0.04, seg=1, col=seat))
    md.extend(K.rbox(-0.70, 0.70, 0.40, 0.53, -1.10, -0.72, r=0.05, seg=1, col=seat))
    md.extend(K.rbox(-0.70, 0.70, 0.50, 0.90, -1.24, -1.08, r=0.05, seg=1, col=seat))
    md.extend(K.rbox(-0.10, 0.10, 0.40, 0.58, -0.32, 0.50, r=0.03, seg=1, col=0x1f2024))
    md.extend(K.rbox(-0.80, 0.80, 0.74, 0.90, 0.42, 0.76, r=0.06, seg=1, col=0x1c1d21))
    sw = K.lathe([(0.17, -0.012), (0.185, 0.0), (0.17, 0.012), (0.155, 0.0)], 20, col=0x1a1a1d)
    md.extend(K.transform(sw, Matrix.Translation((0.38, 0.88, 0.36)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(28), 4, "Z")))
    return shell, K.obj(md, "cabin", closed=False)


def build_mirrors(S):
    # Rectangular sport mirrors in body colour on a short arm from the door top, glass facing back.
    mm = MD()
    for sx in (1, -1):
        p, n = side_frame(sx).on(S, 0.60, 0.905)
        x0, x1 = sorted((0.866 * sx, 0.942 * sx))
        mm.extend(K.rbox(x0, x1, 0.935, 0.99, 0.565, 0.635, r=0.016, seg=2, mat="paint", col=K.PAINT))
        gx0, gx1 = sorted((0.873 * sx, 0.935 * sx))
        mm.extend(K.rbox(gx0, gx1, 0.941, 0.984, 0.561, 0.568, r=0.004, seg=1, col=0x39414a))
        ax0, ax1 = sorted((p.x - 0.01 * sx, 0.89 * sx))
        mm.extend(K.rbox(ax0, ax1, p.y - 0.005, 0.95, 0.585, 0.612, r=0.008, seg=1, mat="paint", col=K.PAINT))
    return K.obj(mm, "mirrors", sharp=50)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.make_materials(GLASS)
    body = build_body()
    S = K.Surf(body)
    fb, rb = build_bumpers(S)
    cuts, cuts2, adds = body_cuts(S)
    surfs = [S, K.Surf(fb), K.Surf(rb)]
    roof_p, _ = TOP.on(S, 0.0, -0.152)
    rear_p, rear_n = TOP.on(S, 0.0, -1.369)
    mirrors = build_mirrors(S)
    print("[muscle] body before cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts)
    print("[muscle] after cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts2)
    print("[muscle] after cuts2", K.tri_count([body]), flush=True)
    K.cut(body, [arch_cutter()])
    under = K.obj(K.rbox(-0.58, 0.58, 0.17, 0.40, -1.70, 1.95, r=0.02, seg=1, col=0x0e0e10), "under")
    details = K.obj(adds, "details", closed=False, sharp=40)
    shell, cabin = build_interior()
    parts = [body, fb, rb, under, details, shell, cabin, mirrors]
    print("[muscle] tris per part", {o.name: K.tri_count([o]) for o in parts}, flush=True)
    md = K.join(parts, "body")
    for o in parts:
        bpy.data.objects.remove(o)
    body = K.obj(md, "body", closed=False, sharp=40)
    wheels = []
    for name, sx, z, hw in (("wheel_FL", 1, WHEEL_Z[0], WHEEL_HW[0]), ("wheel_FR", -1, WHEEL_Z[0], WHEEL_HW[0]),
                            ("wheel_RL", 1, WHEEL_Z[1], WHEEL_HW[1]), ("wheel_RR", -1, WHEEL_Z[1], WHEEL_HW[1])):
        w = build_wheel(sx, hw)
        w.name = w.data.name = name
        w.location = Vector((sx * WHEEL_X, WHEEL_R, z))
        wheels.append(w)
    for o in [body] + wheels:
        K.shade(o)
    K.keep_normals(body, surfs)
    K.bake_colors([body] + wheels)
    socks = [
        K.empty("socket_roof", roof_p + Vector((0, 0.002, 0))),
        K.empty("socket_mirror", (0, 1.227, 0.165)),
        K.empty("socket_rear", rear_p + rear_n * 0.014, math.atan2(rear_n.y, -rear_n.z)),
        K.empty("socket_horn", (0, 0.337, 2.041)),
    ]
    objs = [body] + wheels + socks
    print(f"[muscle] tris body {K.tri_count([body])} wheels {K.tri_count(wheels)} total {K.tri_count(objs)}", flush=True)
    for e in socks:
        print("[muscle]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)
    K.to_blender(objs)
    K.export(objs, OUT)
    print(f"[muscle] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "muscle_v2.blend"))
        # Review renders only: the near-flat fastback glass mirrors the bright studio sky at grazing angles and
        # hides the cabin; soften its specular so the renders read like the game (which has no such sky).
        g = bpy.data.materials["glass"].node_tree.nodes["Principled BSDF"]
        g.inputs["Roughness"].default_value = 0.3
        g.inputs["Specular IOR Level"].default_value = 0.2
        K.studio([("q_front", (9.4, 1.8, 9.2)), ("side", (15.0, 0.9, 0.0)), ("q_rear", (-11.0, 3.0, -5.4)),
                  ("detail", (3.5, 1.25, 5.4)), ("detail_r", (-2.2, 2.0, -5.8)), ("chase", (0.0, 5.6, -14.0))],
                 RENDER_DIR, "muscle", paint_hex=0xc8471f, lens=85, target=(0, 0.62, 0.0))


main()
