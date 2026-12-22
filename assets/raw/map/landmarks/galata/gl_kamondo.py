# Kamondo Merdivenleri for build_galata.py, from refs/kamondo (03 shows the plan best). Bottom to top: two full-width
# steps; a bud-shaped pod on a squared plinth with two curved flights hugging it; both merge into one central flight
# between parapets that pinch to a waist; a second, taller pod with two flights round it; the parapets pinch and swing
# out once more at the top. Real foot ~6 m; here ~10 m (the gap between the kit houses is 18 m and the driver passes at
# speed). The rest of the gap: planted aprons beside the parapets and one tall building on each flank, as on Bankalar
# Caddesi (left the Kamondo Han with its vermiculated round corner, right grey-green with fluted pilasters).
import math

import gl_atlas as GA
from gl_geo import B, lerp, mul, norm2, open_prism
from gl_houses import AWN, awning as street_awning
from gl_kit import Face, cards, masonry, no_foot, plaster, stamp, tiled, wall, window
from gl_stairs import Frame, lbox, quad, smooth_curve

KAM_O = (-1085.0, -746.2)                     # centre of the gap between houses 1846 / 1847 on the building line
KAM_U = (0.4735, 0.8808)                      # square to Bankalar Caddesi, uphill
KAM_SPOT = (-1080.3, -737.4)
KZ0 = 3.0
RISE = 0.178
V0, WIDE = 0.45, 0.46                         # first riser; tread of the two full-width steps
V1, TREAD = V0 + 2 * WIDE, 0.335              # first riser of the flights
N_STEP = 33
V_TOP = V1 + N_STEP * TREAD                   # 12.4: top landing
Z_T = KZ0 + (N_STEP + 2) * RISE               # 9.23
V_END = 19.0
S_SIDE = 9.0                                  # the kit houses' side walls
S_FLANK = 6.3                                 # inner face of the flank buildings
WARM = (0.88, 0.88, 0.8)                      # grey weathered stone (refs 01, 06), not cream
CAP = (1.0, 1.0, 0.93)

# inner face of the parapets (half width over v): bulb, waist, bulb, second waist, swing out
LOWER = [(0.2, 5.0), (1.2, 4.98), (1.9, 4.82), (2.6, 4.45), (3.3, 3.85), (4.0, 3.12), (4.7, 2.42), (5.4, 1.85), (6.1, 1.5), (6.7, 1.4)]
UPPER = [(6.7, 1.4), (7.1, 1.95), (7.6, 2.62), (8.2, 3.12), (8.8, 3.36), (9.4, 3.32), (10.0, 3.0), (10.6, 2.42), (11.1, 1.86), (11.4, 1.66)]
TOP = [(11.4, 1.66), (11.9, 2.15), (12.5, 2.7), (13.1, 3.05)]
PATH = LOWER + UPPER[1:] + TOP[1:]


def half_w(v):
    for (a, w0), (c, w1) in zip(PATH, PATH[1:]):
        if v <= c:
            return lerp((w0,), (w1,), max(0.0, (v - a) / (c - a)))[0]
    return PATH[-1][1]


def kz_smooth(v):
    if v <= V0:
        return KZ0
    if v <= V1:
        return KZ0 + (v - V0) / WIDE * RISE
    return min(Z_T, KZ0 + 2 * RISE + (v - V1) / TREAD * RISE)


# What splits the flights: a bud in plan whose coping leans uphill. out = half width over height, vf / lean = where the
# front plane starts and how far it runs uphill, z = its foot. Lower: the tall hood with its cut-off top; upper: the almond.
BAND = 0.2                                    # thickness of the coping slab
LOW_POD = dict(out=[(1.2, 0.0), (1.22, 0.5), (1.08, 1.0), (0.8, 1.45), (0.42, 1.86)], vf=1.36, lean=1.55, z=KZ0 + 1.3)
UP_POD = dict(out=[(0.8, 0.0), (1.02, 0.42), (1.12, 0.92), (1.04, 1.4), (0.76, 1.92), (0.3, 2.44)], vf=8.2, lean=1.45, z=0.0)


def body_half(P, v):
    """Half width of a pod's body at v (0 behind it)."""
    out = P["out"]
    h = max(0.0, (v - P["vf"] - BAND) / P["lean"] * out[-1][1])
    for (w0, h0), (w1, h1) in zip(out, out[1:]):
        if h <= h1:
            return w0 + (w1 - w0) * (h - h0) / (h1 - h0)
    return 0.0


def pod_half(v):
    """Half width the treads leave to the pod; 0 one tread before its back, so the flights close behind it."""
    if 0.9 <= v <= 1.72:
        return 1.3
    if v < LOW_POD["vf"] + LOW_POD["lean"] + BAND - TREAD:
        return body_half(LOW_POD, v) if v > 1.0 else 0.0
    if 7.57 < v < 8.35:
        return math.sqrt(0.78 ** 2 - (8.35 - v) ** 2)
    return body_half(UP_POD, v) if 8.35 <= v < UP_POD["vf"] + UP_POD["lean"] + BAND - TREAD else 0.0


# how far a tread's outer end lies uphill of its inner end: the flights fan round the pods
SKEW = [(1.2, 0.0), (2.2, 0.18), (3.8, 0.85), (5.4, 0.35), (6.6, 0.0), (7.4, -0.3), (8.2, -0.25), (9.0, 0.1), (10.2, 0.6), (11.4, 0.1), (12.4, 0.0)]


def steps(b, F, zr):
    def edge(v, side):
        """Tread front, inner (pod) to outer (parapet) end."""
        sk = smooth_curve(SKEW, v)
        wide = v < V1 - 0.01
        s_in = 0.0 if wide else max(0.0, pod_half(v) - 0.12)
        s_out = half_w(v + sk) + (0.75 if wide else 0.1)
        n = 4
        return [(side * (s_in + (s_out - s_in) * t / n), v + sk * (t / n) ** 1.3 - 0.05 * math.sin(math.pi * t / n)) for t in range(n + 1)]

    fronts = [V0, V0 + WIDE] + [V1 + TREAD * k for k in range(N_STEP)]
    for k, v in enumerate(fronts):
        z0, z1 = KZ0 + RISE * k, KZ0 + RISE * (k + 1)
        tone = 1.0 if k % 2 else 0.95
        for side in (-1, 1):
            e0 = edge(v, side)
            nxt = fronts[k + 1] if k + 1 < len(fronts) else V_TOP
            e1 = edge(nxt, side) if k + 1 < len(fronts) else [(s, V_TOP) for s, _ in edge(nxt, side)]
            for (sa, va), (sb, vb), (sc, vc), (sd, vd) in zip(e0, e0[1:], e1, e1[1:]):
                quad_c(b, F, [(sa, va, z0), (sb, vb, z0), (sb, vb, z1), (sa, va, z1)], (0, -1, 0), zr,
                       [mul((0.52, 0.51, 0.45), tone)] * 2 + [mul((0.68, 0.67, 0.6), tone)] * 2)
                front, back = mul((1.05, 1.04, 0.97), tone), mul((0.72, 0.71, 0.64), tone)   # light nosing, dark inner corner
                quad_c(b, F, [(sa, va, z1), (sb, vb, z1), (sd, vd, z1), (sc, vc, z1)], (0, 0, 1), zr, [front, front, back, back])


def quad_c(b, F, pts, nl, zr, cols, sw="stone_light", smooth=False):
    nw = F.dirw(nl[0], nl[1])
    b.face([F.p(*q) for q in pts], sw, (nw[0], nw[1], nl[2]), zr, cols, smooth)


# parapet section: (distance outwards from the inner face, height against the coping's flat crown)
SECTION = [(0.0, -99.0), (0.0, -0.3), (-0.09, -0.3), (-0.09, -0.08), (-0.01, 0.0), (0.37, 0.0), (0.45, -0.08), (0.45, -0.3), (0.34, -0.3), (0.34, -99.0)]


def parapet_z(v):
    """Coping crown: a little over the steps, easing up at the foot newel and level where the bulb is widest."""
    return kz_smooth(v) + smooth_curve([(0.2, 1.12), (1.6, 0.98), (6.7, 0.92), (8.6, 1.08), (11.4, 0.92), (13.1, 1.0)], v)


def parapet(b, F, side, zr):
    """Wall under a thick, flat, bevelled coping that turns in straight kinks (refs 04, 08)."""
    path = [(w, v) for v, w in PATH]
    n = len(path)
    nrm = []
    for i in range(n):
        a, c = path[max(0, i - 1)], path[min(n - 1, i + 1)]
        d = norm2((c[0] - a[0], c[1] - a[1]))
        nrm.append((d[1], -d[0]))          # outwards (towards larger s)
    rows = []
    for (w, v), nn in zip(path, nrm):
        zt = parapet_z(v)
        rows.append([(side * (w + nn[0] * d), v + nn[1] * d, max(zt + h, KZ0 - 0.2) if h > -50 else max(KZ0 - 0.2, zt - 3.2)) for d, h in SECTION])
    m = len(SECTION)
    for i in range(n - 1):
        na = nrm[i]
        tone = 0.97 + 0.06 * (i % 2)
        for j in range(m - 1):
            (d0, h0), (d1, h1) = SECTION[j], SECTION[j + 1]
            q = [rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]]
            if j in (0, m - 2):
                sg = -1 if j == 0 else 1
                nl, lo = (sg * side * na[0], sg * na[1], 0), mul(WARM, 0.55)
                cols = [lo, lo, mul(WARM, tone), mul(WARM, tone)][:: 1 if j == 0 else -1]
            else:
                k = h1 - h0                # section normal: left of the walk round the coping
                nl = (-side * na[0] * k, -na[1] * k, d1 - d0)
                cols = [mul(CAP, tone * (0.55 if k == 0 and h0 < -0.2 else 0.9 if d0 == d1 else 1.0))] * 4
            quad_c(b, F, q, nl, zr, cols)
    for i, dv in ((0, -1), (n - 1, 1)):    # closed ends
        r = rows[i]
        quad_c(b, F, [r[0], r[1], r[-2], r[-1]], (0, dv, 0), zr, mul(WARM, 0.9))


def newel(b, F, s, v, z0, z1, zr, h=0.36):
    lbox(b, F, s - h, s + h, v - h, v + h, z0, z1, "stone_light", zr, WARM, shade_side=0.95)
    lbox(b, F, s - h - 0.09, s + h + 0.09, v - h - 0.09, v + h + 0.09, z1, z1 + 0.13, "stone_light", zr, CAP, bottom=True)
    ring0 = [F.p(s + a * (h + 0.09), v + c * (h + 0.09), z1 + 0.13) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    ring1 = [F.p(s + a * h * 0.6, v + c * h * 0.6, z1 + 0.24) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    open_prism(b, ring0, ring1, "stone_light", zr, CAP, shade_side=0.92)


def pod(b, F, P, z0, zr):
    """The coping slab round a niche on the leaning front plane, the niche behind it, and the body: walls straight down
    from the coping to the steps."""
    pts = P["out"] + [(-w, h) for w, h in reversed(P["out"])]
    H, n = P["out"][-1][1], len(pts)
    nrm = []
    for i in range(n):
        a, c = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        d = norm2((c[0] - a[0], c[1] - a[1]))
        nrm.append((d[1], -d[0]))

    def ring(off, d):
        out = []
        for i, ((w, h), nn) in enumerate(zip(pts, nrm)):
            foot = i in (0, n - 1)
            out.append((w + (math.copysign(1, w) if foot else nn[0]) * off, P["vf"] + P["lean"] * h / H + (d(h) if callable(d) else d),
                        z0 + h + (0.0 if foot else nn[1] * off)))
        return out

    top = ring(0.0, BAND)
    foot = [(s, v, min(z, kz_smooth(v - 0.3) - 0.25)) for s, v, z in top]
    R = [foot, top, ring(0.08, BAND), ring(0.08, 0.05), ring(0.02, 0.0), ring(-0.27, 0.0), ring(-0.31, 0.05), ring(-0.31, lambda h: 0.5 - 0.3 * h / H)]
    front = (0.0, -H, P["lean"])
    for j, (r0, r1) in enumerate(zip(R, R[1:])):
        for i in range(n - 1):
            nx, nh = nrm[i][0] + nrm[i + 1][0], nrm[i][1] + nrm[i + 1][1]
            ds, dv = r0[i + 1][0] - r0[i][0], r0[i + 1][1] - r0[i][1]
            nl = ((dv, -ds, 0.0), (0.0, H, -P["lean"]), (nx, 0.0, nh), (nx, -1.0, nh), front, (-nx, -1.0, -nh), (-nx, 0.0, -nh))[j]
            lo, hi = ((0.55, 0.98), (0.6, 0.6), (0.92, 0.92), (1.0, 1.0), (1.0, 1.0), (0.9, 0.9), (0.72, 0.5))[j]
            base = CAP if 2 <= j <= 5 else WARM
            quad_c(b, F, [r0[i], r0[i + 1], r1[i + 1], r1[i]], nl, zr, [mul(base, lo)] * 2 + [mul(base, hi)] * 2)
    N = R[-1]
    for i in range(n // 2 - 1):               # the niche's back, in level strips
        c = [mul(WARM, 0.52 + 0.36 * (N[k][2] - z0) / H) for k in (i, i + 1)]
        quad_c(b, F, [N[i], N[i + 1], N[n - 2 - i], N[n - 1 - i]], front, zr, [c[0], c[1], c[1], c[0]])


def bed(b, F, s0, s1, v0, v1, z):
    quad_c(b, F, [(s0, v0, z), (s1, v0, z), (s1, v1, z), (s0, v1, z)], (0, 0, 1), None, (0.75, 0.6, 0.45), sw="wood_dark")


def lower_pod(b, F, zr):
    """Squared plinth with two capped shoulders and a sunk panel, the hood on top, bushes in the niche's bed."""
    zp = LOW_POD["z"]
    lbox(b, F, -1.2, 1.2, 1.02, 1.72, KZ0 - 0.1, zp - 0.18, "stone_light", zr, mul(WARM, 0.9), shade_side=0.9)
    for sg in (-1, 1):
        a, c = sorted((sg * 0.86, sg * 1.42))
        lbox(b, F, a, c, 0.84, 1.5, KZ0 - 0.1, zp - 0.16, "stone_light", zr, WARM, shade_side=0.96)
        lbox(b, F, a - 0.07, c + 0.07, 0.77, 1.57, zp - 0.16, zp, "stone_light", zr, CAP, bottom=True)
    lbox(b, F, -0.8, 0.8, 0.93, 1.2, zp - 0.16, zp - 0.02, "stone_light", zr, CAP, bottom=True)     # front coping of the bed
    bed(b, F, -1.1, 1.1, 1.15, 1.95, zp - 0.04)
    pod(b, F, LOW_POD, zp - 0.05, zr)
    for s, v, w, h, y in ((-0.45, 1.42, 0.75, 0.72, 0.3), (0.42, 1.36, 0.8, 0.62, 1.1), (0.02, 1.55, 0.8, 0.95, 0.7)):
        cards(b, F.p(s, v, zp - 0.06), w, h, "bush", 2, y, 1.15)


def upper_pod(b, F, zr):
    """Bulbous half-round pedestal, a U-notched collar round the planter, the tall almond with its plaque."""
    zb = kz_smooth(7.6) + 0.95
    vc = 8.35
    prof = [(0.7, KZ0 + 2.6, 0.62), (0.78, zb - 0.85, 0.8), (0.98, zb - 0.45, 0.96), (1.06, zb - 0.12, 1.0), (1.0, zb, 1.05)]
    seg = 10
    pt = lambda r, z, i: (r * math.cos(math.pi * i / seg), vc - r * math.sin(math.pi * i / seg), z)
    for (r0, z0, c0), (r1, z1, c1) in zip(prof, prof[1:]):
        for i in range(seg):
            a = math.pi * (i + 0.5) / seg
            quad_c(b, F, [pt(r0, z0, i), pt(r0, z0, i + 1), pt(r1, z1, i + 1), pt(r1, z1, i)], (math.cos(a), -math.sin(a), 0.1 * (r0 - r1)), zr,
                   [mul(WARM, c0)] * 2 + [mul(WARM, c1)] * 2, smooth=True)
    # collar: the planter's wall, high at the horns, dipping to a U in the middle
    top = lambda i: zb + 0.1 + 0.5 * abs(math.cos(math.pi * i / seg)) ** 1.4
    for i in range(seg):
        a = math.pi * (i + 0.5) / seg
        o0, o1, i0, i1 = pt(1.06, zb, i), pt(1.06, zb, i + 1), pt(0.84, zb, i), pt(0.84, zb, i + 1)
        t0, t1 = top(i), top(i + 1)
        up = lambda p, z: (p[0], p[1], z)
        quad_c(b, F, [o0, o1, up(o1, t1), up(o0, t0)], (math.cos(a), -math.sin(a), 0), zr, CAP, smooth=True)
        quad_c(b, F, [i0, i1, up(i1, t1), up(i0, t0)], (-math.cos(a), math.sin(a), 0), zr, mul(WARM, 0.6))
        quad_c(b, F, [up(o0, t0), up(o1, t1), up(i1, t1), up(i0, t0)], (0, 0, 1), zr, mul(CAP, 1.04))
    b.face([F.p(*q) for q in [pt(0.85, zb + 0.04, i) for i in range(seg + 1)] + [(-0.85, 8.75, zb + 0.04), (0.85, 8.75, zb + 0.04)]], "wood_dark", (0, 0, 1), None,
           (0.75, 0.6, 0.45))
    pod(b, F, UP_POD, zb, zr)
    for sg in (-1, 1):                         # the pedestal's open back up to the almond's body, the ends of the collar
        quad_c(b, F, [(sg * 1.06, vc, KZ0 + 2.6), (sg * 0.72, vc + 0.12, KZ0 + 2.6), (sg * 0.72, vc + 0.12, zb), (sg * 1.06, vc, zb)], (0, 1, 0), zr, mul(WARM, 0.8))
        quad_c(b, F, [(sg * 1.06, vc, zb), (sg * 0.84, vc, zb), (sg * 0.84, vc, zb + 0.6), (sg * 1.06, vc, zb + 0.6)], (0, 1, 0), zr, mul(WARM, 0.9))
    f = lambda h: UP_POD["vf"] + UP_POD["lean"] * h / 2.44 + 0.5 - 0.3 * h / 2.44 - 0.04      # just before the niche's back
    b.quad_lm([F.p(s_, f(h), zb + h) for s_, h in ((-0.27, 1.32), (0.27, 1.32), (0.27, 1.66), (-0.27, 1.66))], GA.uv("kam_plaque"))
    cards(b, F.p(-0.15, 8.05, zb + 0.02), 0.85, 0.95, "bush", 2, 0.4, 1.15)
    cards(b, F.p(0.35, 8.1, zb + 0.02), 0.7, 0.65, "bush", 2, 1.2, 1.1)


MOSS = ((0.62, 0.64, 0.5), (0.54, 0.6, 0.4), (0.4, 0.5, 0.27))      # stone by the parapet, mossy middle, earth at the wall


def aprons(b, F, zr):
    """Mossy stone slopes between the parapets and the flank buildings, rising to the walls (refs 01, 04), with shrubs in
    groups at the walls, two tall trees on the Han's side and a low front wall beside each newel."""
    vs = [0.62, 1.6, 2.8, 4.0, 5.2, 6.2, 6.8, 7.6, 8.6, 9.6, 10.6, 11.4, 12.2, 13.1]
    za = lambda v: parapet_z(v) - 0.42
    rise = lambda v: 0.25 + 0.75 * min(1.0, max(0.0, (v - 0.62) / 3.0)) * min(1.0, max(0.0, (13.6 - v) / 2.5))
    for side in (-1, 1):
        for a, c in zip(vs, vs[1:]):
            e = [[(side * s_, v, za(v) + rise(v) * k) for s_, k in ((half_w(v) + 0.3, 0.0), ((half_w(v) + 0.3 + S_FLANK) / 2, 0.3), (S_FLANK + 0.1, 1.0))] for v in (a, c)]
            for j in (0, 1):
                q = [e[0][j], e[0][j + 1], e[1][j + 1], e[1][j]]
                quad_c(b, F, q, (0, 0, 1), zr, [MOSS[j], MOSS[j + 1], MOSS[j + 1], MOSS[j]], sw="stone_light" if j == 0 else "hill")
        s0, s1 = sorted((side * 5.3, side * (S_FLANK + 0.05)))
        lbox(b, F, s0, s1, 0.3, 0.66, KZ0 - 0.1, za(0.62) + 0.3, "stone_light", zr, mul(WARM, 0.95))
        lbox(b, F, s0 - 0.05, s1 + 0.05, 0.22, 0.74, za(0.62) + 0.3, za(0.62) + 0.44, "stone_light", zr, CAP, bottom=True)
        # plateau beside the top landing
        lbox(b, F, *sorted((side * 3.35, side * (S_FLANK + 0.1))), 13.05, V_END, KZ0, Z_T + 0.35, "stone_light", zr, mul(WARM, 0.86))
        quad_c(b, F, [(side * 3.7, 13.4, Z_T + 0.38), (side * S_FLANK, 13.4, Z_T + 0.38), (side * S_FLANK, V_END - 0.3, Z_T + 0.38), (side * 3.7, V_END - 0.3, Z_T + 0.38)],
               (0, 0, 1), zr, MOSS[2], sw="hill")
    k = 0
    for side, s, v, w, h in ((-1, 5.75, 1.7, 1.2, 0.9), (-1, 5.2, 2.2, 0.8, 0.55), (-1, 5.85, 5.4, 1.3, 1.1), (-1, 5.2, 6.0, 1.5, 1.35), (-1, 4.5, 6.6, 0.9, 0.65),
                             (-1, 5.5, 11.2, 1.5, 1.2), (-1, 4.8, 11.9, 1.0, 0.8), (-1, 5.4, 14.6, 1.6, 1.4),
                             (1, 5.8, 1.9, 1.2, 1.0), (1, 5.7, 6.2, 1.5, 1.4), (1, 5.0, 6.8, 1.2, 1.0), (1, 5.7, 7.4, 1.1, 0.8), (1, 4.3, 6.4, 0.8, 0.55),
                             (1, 5.5, 11.4, 1.4, 1.1), (1, 5.2, 14.4, 1.6, 1.3)):
        z = za(v) + rise(v) * 0.6 if v < 13 else Z_T + 0.36
        cards(b, F.p(side * s, v, z - 0.05), w, h, "bush", 2, k * 0.9, 0.95)
        k += 1
    for s, v, rz, sc in ((-5.45, 3.7, 0.4, 1.45), (-5.35, 9.3, 2.1, 1.6)):
        x, y = F.xy(s, v)
        stamp(b, "K_tree", (x, y, za(v) + 0.2), rz, (sc * 0.9, sc * 0.9, sc * 1.15), tint=(0.95, 1.0, 0.85), skip=(2,), keep=no_foot)


COURSE = 0.5            # the Han's ashlar courses: the paver tile at 4 m has eight


def joints(b, G, l0, l1, z0, z1, holes, zr, col):
    """Deep shadow joints of the rusticated wall at every course, broken at the windows."""
    for k in range(1, int((z1 - z0) / COURSE)):
        z = z0 + COURSE * k
        a = l0
        for c0, c1 in sorted((h[0] - 0.14, h[1] + 0.14) for h in holes if h[2] - 0.16 < z < h[3] + 0.32) + [(l1, l1)]:
            if c0 > a + 0.05:
                G.quad(b, a, c0, z - 0.035, z + 0.035, 0.022, "stone", zr, col)
            a = max(a, c1)


def flank_left(b, F, zr, C):
    """Kamondo Han: warm rusticated stone, vermiculated round corner, grilled windows, a string course and a heavy cornice."""
    H, R = 14.6, 1.15
    stone, dark = (1.0, 0.95, 0.76), (0.42, 0.36, 0.28)
    front = Face(F.xy(-S_SIDE, 0.0), F.n, (-F.u[0], -F.u[1]))
    sideF = Face(F.xy(-S_FLANK, R), F.u, F.n)
    foot = (KZ0, KZ0 + 3.0)
    floors = [(KZ0 + 1.3, 1.9, True, False), (KZ0 + 5.2, 2.2, True, True), (KZ0 + 9.2, 2.3, False, True)]
    # street front (1.55 m of wall beside the corner tower)
    wf = S_SIDE - S_FLANK - R
    holes = [(wf / 2 - 0.45, wf / 2 + 0.45, z, z + h) for z, h, _, _ in floors]
    wall(b, front, 0.0, wf, KZ0 - 0.2, KZ0 + H, holes, masonry(b, front, "paver", 4.0, stone, foot, (0.0, KZ0 - 0.2)))
    joints(b, front, 0.0, wf, KZ0 - 0.2, KZ0 + H, holes, zr, dark)
    for (l0, l1, z0, z1), (_, _, gr, hd) in zip(holes, floors):
        window(b, front, l0, l1, z0, z1, trim="stone_light", tcol=stone, rcol=stone, grille=gr, hood=hd, depth=0.28)
    # long side over the stairs
    Ls = V_END - R
    holes = []
    for (z, h, gr, hd) in floors:
        for k in range(6):
            l = 1.5 + 2.95 * k
            ground = parapet_z(min(l + R, 13.0)) + 0.9
            if z > ground - 0.2 and l + 0.55 < Ls - 0.3:
                holes.append((l - 0.55, l + 0.55, z, z + h, gr, hd))
    wall(b, sideF, 0.0, Ls, KZ0 - 0.2, KZ0 + H, holes, masonry(b, sideF, "paver", 4.0, stone, foot, (0.0, KZ0 - 0.2)))
    joints(b, sideF, 0.0, Ls, KZ0 - 0.2, KZ0 + H, holes, zr, dark)
    for i, (l0, l1, z0, z1, gr, hd) in enumerate(holes):
        window(b, sideF, l0, l1, z0, z1, trim="stone_light", tcol=mul(stone, 1.04), rcol=stone, grille=gr, hood=hd, depth=0.28,
               lit="glassLit" if i % 5 == 2 else None)
    # round corner: the same blocks and joints carried round it
    cx, cv = -S_FLANK - R, R
    nseg = 6
    p = lambda i, r, z: F.p(cx + r * math.sin(math.pi / 2 * i / nseg), cv - r * math.cos(math.pi / 2 * i / nseg), z)
    arc = R * math.pi / 2
    for i in range(nseg):
        am = math.pi / 2 * (i + 0.5) / nseg
        nrm = F.dirw(math.sin(am), -math.cos(am))
        shade = lambda a, z: mul(stone, 0.68 + 0.32 * min(1.0, max(0.0, (z - KZ0) / 3.0)))
        for z0, z1 in ((KZ0 - 0.2, KZ0 + 3.0), (KZ0 + 3.0, KZ0 + H)):
            tiled(b, lambda a, z: p(a / arc * nseg, R + 0.03, z), [(arc * i / nseg, z0), (arc * (i + 1) / nseg, z0), (arc * (i + 1) / nseg, z1), (arc * i / nseg, z1)],
                  "paver", 4.0, nrm, shade, (0.4, KZ0 - 0.2), smooth=True)
        for k in range(1, int((H + 0.2) / COURSE)):
            z = KZ0 - 0.2 + COURSE * k
            b.face([p(i, R + 0.055, z - 0.035), p(i + 1, R + 0.055, z - 0.035), p(i + 1, R + 0.055, z + 0.035), p(i, R + 0.055, z + 0.035)], "stone", nrm, zr, dark, True)
    # string course and cornice round all three faces
    for z0, hh, d in ((KZ0 + 4.35, 0.28, 0.16), (KZ0 + 8.55, 0.24, 0.14), (KZ0 + H - 0.1, 0.4, 0.42), (KZ0 + H + 0.3, 0.75, 0.1)):
        front.box(b, 0.0, wf, z0, z0 + hh, 0, d, "stone_light", zr, mul(stone, 1.06), ends=False)
        sideF.box(b, 0.0, Ls, z0, z0 + hh, 0, d, "stone_light", zr, mul(stone, 1.06), ends=False)
        for i in range(nseg):
            am = math.pi / 2 * (i + 0.5) / nseg
            nrm = F.dirw(math.sin(am), -math.cos(am))
            r = R + d
            b.face([p(i, r, z0), p(i + 1, r, z0), p(i + 1, r, z0 + hh), p(i, r, z0 + hh)], "stone_light", nrm, zr, mul(stone, 1.06), True)
            b.face([p(i, R, z0 + hh), p(i + 1, R, z0 + hh), p(i + 1, r, z0 + hh), p(i, r, z0 + hh)], "stone_light", (0, 0, 1), zr, mul(stone, 1.1))
            b.face([p(i, R, z0), p(i + 1, R, z0), p(i + 1, r, z0), p(i, r, z0)], "stone_light", (0, 0, -1), zr, mul(stone, 0.6))
    top = KZ0 + H + 1.02
    roof(b, F, -S_SIDE, -S_FLANK, top - 0.35, zr)
    back = Face(F.xy(-S_SIDE, V_END), F.n, F.u)
    wall(b, back, 0.0, S_SIDE - S_FLANK, KZ0, top - 0.02, [], masonry(b, back, "paver", 2.0, mul(stone, 0.9)))
    far = Face(F.xy(-S_SIDE, 0.0), F.u, (-F.n[0], -F.n[1]))
    wall(b, far, 0.0, V_END, KZ0 + 6, top - 0.02, [], plaster(b, far, "stone_light", zr, mul(stone, 0.8)))
    # the street plate bent round the corner under the string course (refs/kamondo 02, 05)
    for k in range(3):
        i0, i1 = 0.6 + 3.2 * k / 3, 0.6 + 3.2 * (k + 1) / 3
        b.quad_lm([p(i0, R + 0.1, KZ0 + 3.72), p(i1, R + 0.1, KZ0 + 3.72), p(i1, R + 0.1, KZ0 + 4.2), p(i0, R + 0.1, KZ0 + 4.2)],
                  GA.uv("plate", sub=(k / 3, 0.0, (k + 1) / 3, 1.0)))
    C.prism([F.xy(-S_SIDE, 0.0), F.xy(-S_FLANK, 0.0), F.xy(-S_FLANK, 1.2), F.xy(-S_SIDE, 1.2)], KZ0 - 0.3, KZ0 + 6)


def roof(b, F, s0, s1, z, zr):
    quad(b, F, [(s0, 0.1, z), (s1, 0.1, z), (s1, V_END, z), (s0, V_END, z)], "stone_light", (0, 0, 1), zr, (0.72, 0.68, 0.62))
    for v in (4.0, 11.0):
        lbox(b, F, (s0 + s1) / 2 - 0.35, (s0 + s1) / 2 + 0.35, v, v + 0.9, z, z + 1.6, "roof", zr, (0.9, 0.85, 0.8))


def flank_right(b, F, zr, C):
    """Grey-green plaster with white fluted pilasters, hooded windows and a green cafe awning at the street."""
    H = 13.4
    body, white = (0.56, 0.68, 0.6), (1.0, 0.98, 0.93)
    front = Face(F.xy(S_FLANK, 0.0), F.n, (-F.u[0], -F.u[1]))
    sideF = Face(F.xy(S_FLANK, 0.0), F.u, (-F.n[0], -F.n[1]))
    W = S_SIDE - S_FLANK
    foot = (KZ0, KZ0 + 2.4)
    ups = [(KZ0 + 5.0, 2.0), (KZ0 + 9.0, 2.0)]
    shop = (0.62, W - 0.4, KZ0 + 0.1, KZ0 + 2.75)
    holes = [shop] + [(W / 2 - 0.5, W / 2 + 0.5, z, z + h) for z, h in ups]
    wall(b, front, 0.0, W, KZ0 - 0.2, KZ0 + H, holes, plaster(b, front, "white", zr, body, foot))
    window(b, front, *shop, depth=0.35, trim="wood_dark", tcol=(0.8, 0.8, 0.8), rcol=(0.6, 0.55, 0.5), lit="shopGlass", hood=False)
    for z, h in ups:
        window(b, front, W / 2 - 0.5, W / 2 + 0.5, z, z + h, tcol=white)
    # a short awning, all of it above the brown road sign on the kerb (city.json signs[28]: board up to KZ0 + 2.8)
    street_awning(b, front, 0.55, W - 0.2, KZ0 + 3.55, 0.7, AWN[2], 0.3)
    holes = []
    for j, (z, h) in enumerate([(KZ0 + 1.2, 1.7)] + ups):
        for k in range(7):
            l = 1.55 + 2.65 * k
            ground = parapet_z(min(l, 13.0)) + 0.9
            if z > ground - 0.2 and l + 0.6 < V_END - 0.3:
                holes.append((l - 0.5, l + 0.5, z, z + h, j))
    wall(b, sideF, 0.0, V_END, KZ0 - 0.2, KZ0 + H, holes, plaster(b, sideF, "white", zr, body, foot))
    for i, (l0, l1, z0, z1, j) in enumerate(holes):
        window(b, sideF, l0, l1, z0, z1, tcol=white, grille=j == 0, lit="glassLit2" if i % 6 == 1 else None)
    # pilasters: at the corner (both faces) and along the side
    up, low = (KZ0 + 4.2, KZ0 + H - 0.35), (KZ0 + 0.1, KZ0 + 3.72)
    for Fp, ls, (z0, z1) in ((front, (0.0, W - 0.36), up), (sideF, (0.0, 5.5, 10.8, 16.1), up), (front, (0.0,), low), (sideF, (0.0,), low)):
        for l in ls:
            Fp.box(b, l, l + 0.42, z0, z1 - 0.5, 0, 0.13, "stone_light", zr, white, top=False)
            for t in (0.12, 0.21, 0.3):
                Fp.quad(b, l + t - 0.02, l + t + 0.02, z0 + 0.3, z1 - 0.7, 0.145, "stone_light", zr, mul(white, 0.7))
            Fp.box(b, l - 0.07, l + 0.49, z1 - 0.5, z1 - 0.2, 0, 0.2, "stone_light", zr, mul(white, 1.05))      # capital
            Fp.box(b, l - 0.1, l + 0.52, z1 - 0.2, z1, 0, 0.24, "stone_light", zr, mul(white, 1.08))
            Fp.box(b, l - 0.05, l + 0.47, z0 - 0.05, z0 + 0.25, 0, 0.18, "stone_light", zr, white)
    for z0, hh, d in ((KZ0 + 3.75, 0.36, 0.22), (KZ0 + H - 0.35, 0.3, 0.3), (KZ0 + H - 0.05, 0.3, 0.55), (KZ0 + H + 0.25, 0.7, 0.08)):
        front.box(b, 0.0, W, z0, z0 + hh, 0, d, "stone_light", zr, white, ends=False)
        sideF.box(b, 0.0, V_END, z0, z0 + hh, 0, d, "stone_light", zr, white, ends=False)
        quad_c(b, F, [(S_FLANK - d, -d, z0 + hh), (S_FLANK, -d, z0 + hh), (S_FLANK, 0, z0 + hh), (S_FLANK - d, 0, z0 + hh)], (0, 0, 1), zr, white)
        quad_c(b, F, [(S_FLANK - d, -d, z0), (S_FLANK, -d, z0), (S_FLANK, 0, z0), (S_FLANK - d, 0, z0)], (0, 0, -1), zr, mul(white, 0.6))
        quad_c(b, F, [(S_FLANK - d, -d, z0), (S_FLANK, -d, z0), (S_FLANK, -d, z0 + hh), (S_FLANK - d, -d, z0 + hh)], (0, -1, 0), zr, white)
        quad_c(b, F, [(S_FLANK - d, -d, z0), (S_FLANK - d, 0, z0), (S_FLANK - d, 0, z0 + hh), (S_FLANK - d, -d, z0 + hh)], (-1, 0, 0), zr, white)
    top = KZ0 + H + 0.95
    roof(b, F, S_FLANK, S_SIDE, top - 0.35, zr)
    back = Face(F.xy(S_FLANK, V_END), F.n, F.u)
    wall(b, back, 0.0, W, KZ0, top - 0.02, [], plaster(b, back, "white", zr, mul(body, 0.9)))
    far = Face(F.xy(S_SIDE, 0.0), F.u, F.n)
    wall(b, far, 0.0, V_END, KZ0 + 6, top - 0.02, [], plaster(b, far, "white", zr, mul(body, 0.8)))
    C.prism([F.xy(S_FLANK, 0.0), F.xy(S_SIDE, 0.0), F.xy(S_SIDE, 1.2), F.xy(S_FLANK, 1.2)], KZ0 - 0.3, KZ0 + 6)


def build_kamondo(C):
    b = B()
    F = Frame(KAM_O, KAM_U)
    zr = (KZ0 - 0.5, Z_T + 3.0)
    quad(b, F, [(-S_FLANK, -0.55, KZ0 + 0.03), (S_FLANK, -0.55, KZ0 + 0.03), (S_FLANK, V0 + 0.3, KZ0 + 0.03), (-S_FLANK, V0 + 0.3, KZ0 + 0.03)],
         "stone_light", (0, 0, 1), zr, (0.86, 0.8, 0.72))
    steps(b, F, zr)
    for side in (-1, 1):
        parapet(b, F, side, zr)
        newel(b, F, side * 5.2, 0.42, KZ0 - 0.1, KZ0 + 1.3, zr)
        newel(b, F, side * 3.22, 13.25, Z_T - 0.6, Z_T + 1.05, zr, 0.3)
    lower_pod(b, F, zr)
    upper_pod(b, F, zr)
    aprons(b, F, zr)
    # top landing between the planted plateaus
    P = lambda s, v: F.p(s, v, Z_T)
    tiled(b, P, [(-3.4, V_TOP), (3.4, V_TOP), (3.4, V_END + 0.6), (-3.4, V_END + 0.6)], "cobble", 4.0, (0, 0, 1), (0.9, 0.84, 0.76))
    zf = KZ0 + 25
    flank_left(b, F, (KZ0 - 1, zf), C)
    flank_right(b, F, (KZ0 - 1, zf), C)
    # concrete planters before the pod
    for s in (-0.62, 0.62):
        lbox(b, F, s - 0.42, s + 0.42, -0.28, 0.3, KZ0, KZ0 + 0.52, "stone_light", zr, (0.78, 0.76, 0.72))
        bed(b, F, s - 0.34, s + 0.34, -0.2, 0.22, KZ0 + 0.545)
        cards(b, F.p(s, 0.0, KZ0 + 0.48), 0.8, 0.62, "bush", 2, 0.5 + s, 1.2)
    C.prism([F.xy(-1.04, -0.28), F.xy(1.04, -0.28), F.xy(1.04, 0.3), F.xy(-1.04, 0.3)], KZ0 - 0.3, KZ0 + 1.0)
    # the car stops at the first step
    C.prism([F.xy(-5.65, V0 - 0.05), F.xy(5.65, V0 - 0.05), F.xy(5.65, V0 + 0.45), F.xy(-5.65, V0 + 0.45)], KZ0 - 0.3, KZ0 + 1.3)
    return [("lmx_kamondo", b.g)]


STREET_KINDS = ["K_bunting", "K_trash", "K_cat", "K_lamp_street", "K_scooter", "K_wire_span", "K_bollard", "K_festoon"]


def street_clear():
    """Loose street dressing in front of the opening that hides the stairs' foot (patch dress_clear)."""
    F = Frame(KAM_O, KAM_U)
    return [[round(c, 2) for c in F.xy(s, v)] for s, v in ((-11.0, -5.2), (11.5, -5.2), (11.5, 1.0), (-11.0, 1.0))]


def court_clear():
    """What city_courtyards has at the block's edge across the stairs' foot: the garden wall (walls only) and the flower
    bed by the left newel, which lies over the steps (all its faces)."""
    F = Frame(KAM_O, KAM_U)
    r = lambda pts: [[round(c, 2) for c in F.xy(s, v)] for s, v in pts]
    return [(r([(-9.3, -1.6), (9.3, -1.6), (9.3, 1.6), (-9.3, 1.6)]), True), (r([(-6.95, -0.2), (-4.2, -0.2), (-4.2, 2.45), (-6.95, 2.45)]), False)]


def back_clear():
    """Kit trees of the old courtyard under the stairs and their plateaus."""
    F = Frame(KAM_O, KAM_U)
    return {"poly": [[round(c, 2) for c in F.xy(s, v)] for s, v in ((-9.0, 1.0), (9.0, 1.0), (9.0, V_END + 1.0), (-9.0, V_END + 1.0))], "kinds": ["K_tree", "K_pot", "K_water_tank"]}
