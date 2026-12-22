# Kamondo Merdivenleri for build_galata.py, from refs/kamondo (03 shows the plan best). Bottom to top: two full-width
# steps; a bud-shaped pod on a squared plinth with two curved flights hugging it; both merge into one central flight
# between parapets that pinch to a waist; a second, taller pod with two flights round it; the parapets pinch and swing
# out once more at the top. Real foot ~6 m; here ~10 m (the gap between the kit houses is 18 m and the driver passes at
# speed). The rest of the gap: planted aprons beside the parapets and one tall building on each flank, as on Bankalar
# Caddesi (left the Kamondo Han with its vermiculated round corner, right grey-green with fluted pilasters).
import math

import gl_atlas as GA
from gl_geo import B, lerp, mul, norm2, open_prism
from gl_kit import Face, cards, leaf, masonry, plaster, stamp, tiled, wall, window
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
WARM = (1.02, 0.95, 0.83)
CAP = (1.1, 1.05, 0.95)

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


def pod_half(v):
    """Half width of what splits the flights at v: pod + the ramp slab tapering uphill behind it."""
    return max(smooth_or0([(0.9, 1.3), (3.0, 1.12), (3.6, 0.62), (5.2, 0.0)], v),
               smooth_or0([(7.55, 0.0), (7.7, 0.62), (8.3, 1.0), (9.0, 1.0), (9.9, 0.7), (11.2, 0.0)], v))


def smooth_or0(pts, v):
    if v < pts[0][0] or v > pts[-1][0]:
        return 0.0
    for (a, w0), (c, w1) in zip(pts, pts[1:]):
        if v <= c:
            return w0 + (w1 - w0) * (v - a) / (c - a)
    return 0.0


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
            e1 = [(s, v2) for s, v2 in edge(nxt, side)]
            for (sa, va), (sb, vb), (sc, vc), (sd, vd) in zip(e0, e0[1:], e1, e1[1:]):
                quad_c(b, F, [(sa, va, z0), (sb, vb, z0), (sb, vb, z1), (sa, va, z1)], (0, -1, 0), zr,
                       [mul((0.62, 0.55, 0.46), tone)] * 2 + [mul((0.78, 0.7, 0.6), tone)] * 2)
                front, back = mul((1.12, 1.07, 0.97), tone), mul((0.8, 0.75, 0.67), tone)   # light nosing, dark inner corner
                quad_c(b, F, [(sa, va, z1), (sb, vb, z1), (sd, vd, z1), (sc, vc, z1)], (0, 0, 1), zr, [front, front, back, back])


def quad_c(b, F, pts, nl, zr, cols, sw="stone_light", smooth=False):
    nw = F.dirw(nl[0], nl[1])
    b.face([F.p(*q) for q in pts], sw, (nw[0], nw[1], nl[2]), zr, cols, smooth)


def dense(path, step=0.33):
    out = [path[0]]
    for (a, w0), (c, w1) in zip(path, path[1:]):
        n = max(1, round(math.hypot(c - a, w1 - w0) / step / 1.6))
        out += [(a + (c - a) * i / n, w0 + (w1 - w0) * i / n) for i in range(1, n + 1)]
    return out


# parapet section: (distance outwards from the inner face, height against the coping's crown, colour, smooth)
SECTION = [(0.0, -99.0), (0.0, -0.3), (-0.09, -0.24), (-0.1, -0.11), (-0.02, -0.02), (0.17, 0.03), (0.36, -0.02), (0.44, -0.11), (0.43, -0.24),
           (0.34, -0.3), (0.34, -99.0)]


def parapet_z(v):
    """Coping crown: a little over the steps, easing up at the foot newel and level where the bulb is widest."""
    return kz_smooth(v) + smooth_curve([(0.2, 1.12), (1.6, 0.98), (6.7, 0.92), (8.6, 1.08), (11.4, 0.92), (13.1, 1.0)], v)


def parapet(b, F, side, zr):
    path = [(w, v) for v, w in dense(PATH, 0.42)]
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
        for j in range(m - 1):
            q = [rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]]
            na = nrm[i]
            if j == 0:
                nl, cols = (-side * na[0], -na[1], 0), [mul(WARM, 0.62), mul(WARM, 0.62), WARM, WARM]
            elif j == m - 2:
                nl, cols = (side * na[0], na[1], 0), [mul(WARM, 0.9), mul(WARM, 0.9), mul(WARM, 0.5), mul(WARM, 0.5)]
            else:
                d0, h0, d1, h1 = *SECTION[j], *SECTION[j + 1]
                k = (h1 - h0, -(d1 - d0))    # section normal: left of the walk round the coping
                nl = (-side * na[0] * k[0] if False else side * na[0] * -k[0], na[1] * -k[0], (d1 - d0))
                c = mul(CAP, 0.62 if h1 < -0.2 and h0 < -0.2 else 0.9 if j in (2, 7) else 1.0)
                cols = [c] * 4
            quad_c(b, F, q, nl, zr, cols, smooth=1 < j < m - 3)
    # closed ends
    for i, dv in ((0, -1), (n - 1, 1)):
        r = rows[i]
        quad_c(b, F, [r[0], r[1], r[-2], r[-1]], (0, dv, 0), zr, mul(WARM, 0.9))


def newel(b, F, s, v, z0, z1, zr, h=0.36):
    lbox(b, F, s - h, s + h, v - h, v + h, z0, z1, "stone_light", zr, WARM, shade_side=0.95)
    lbox(b, F, s - h - 0.09, s + h + 0.09, v - h - 0.09, v + h + 0.09, z1, z1 + 0.13, "stone_light", zr, CAP, bottom=True)
    ring0 = [F.p(s + a * (h + 0.09), v + c * (h + 0.09), z1 + 0.13) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    ring1 = [F.p(s + a * h * 0.6, v + c * h * 0.6, z1 + 0.24) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    open_prism(b, ring0, ring1, "stone_light", zr, CAP, shade_side=0.92)


def pod(b, F, outline, z0, vf, depth, lean, back, zr, rim=0.3, niche=0.55, top_drop=0.0):
    """Bud: outline [(half width, height)] from the base up (last = half of the flat top). A fat rounded rim round a
    niche facing downhill, side walls tapering uphill to `back` (scale of the outline)."""
    pts = [(w, h) for w, h in outline] + [(-w, h) for w, h in reversed(outline)]
    H = outline[-1][1]
    cx, ch = 0.0, H * 0.42
    n = len(pts)

    def ring(k_out, dv, scale=1.0):
        """Outline shrunk by k_out metres (towards the bud's middle), dv uphill of the leaning front plane."""
        out = []
        for w, h in pts:
            d = math.hypot(w - cx, h - ch)
            f = max(0.15, 1 - k_out / d) * 1.0
            ww, hh = cx + (w - cx) * f, ch + (h - ch) * f
            hh = max(hh, 0.0) if h <= 1e-6 else hh
            hh = h if h <= 1e-6 else hh
            ww *= scale
            out.append((ww, vf + lean * hh / H + dv, z0 + hh - top_drop * (1 - scale)))
        return out

    # (inset, depth) walk: outer side wall, rounded nose, inner lip, niche wall
    walk = [(0.0, depth, back, "side"), (0.0, 0.16, 1.0, "side"), (0.05, 0.05, 1.0, "rim"), (rim * 0.35, 0.0, 1.0, "rim"),
            (rim * 0.8, 0.02, 1.0, "rim"), (rim, 0.08, 1.0, "rim"), (rim, niche, 1.0, "niche")]
    R = [ring(k, dv, sc) for k, dv, sc, _ in walk]
    ctr = (0.0, z0 + ch)
    for r0, r1, kind in zip(R, R[1:], [w[3] for w in walk[1:]]):
        for i in range(n - 1):
            q = [r0[i], r0[i + 1], r1[i + 1], r1[i]]
            m = (sum(p[0] for p in q) / 4 - ctr[0], sum(p[2] for p in q) / 4 - ctr[1])
            if kind == "side":
                nl = (m[0], 0.15, m[1])
                c = [mul(WARM, 0.68 + 0.36 * min(1, (p[2] - z0) / H)) for p in q]
            elif kind == "rim":
                nl = (m[0] * (0.4 if r0 is not R[4] else -0.4), -1.0, m[1] * (0.4 if r0 is not R[4] else -0.4))
                c = [mul(CAP, 0.86 + 0.16 * min(1, (p[2] - z0) / H)) for p in q]
            else:
                nl = (-m[0], 0.0, -m[1])
                c = [mul(WARM, 0.8)] * 2 + [mul(WARM, 0.55)] * 2
            quad_c(b, F, q, nl, zr, c, smooth=kind == "rim")
    # niche back and the uphill end
    last = R[-1]
    b.face([F.p(*p) for p in last], "stone_light", F.dirw(0, -1), zr, [mul(WARM, 0.5 + 0.34 * (p[2] - z0) / H) for p in last])
    b.face([F.p(*p) for p in R[0]], "stone_light", F.dirw(0, 1), zr, mul(WARM, 0.85))


def bed(b, F, s0, s1, v0, v1, z):
    quad_c(b, F, [(s0, v0, z), (s1, v0, z), (s1, v1, z), (s0, v1, z)], (0, 0, 1), None, (0.75, 0.6, 0.45), sw="wood_dark")


def lower_pod(b, F, zr):
    """Squared plinth with two capped shoulders and a sunk panel, the bud on top, bushes in the niche's bed."""
    zp = KZ0 + 1.32
    lbox(b, F, -1.2, 1.2, 1.02, 2.9, KZ0 - 0.1, zp - 0.16, "stone_light", zr, mul(WARM, 0.9), shade_side=0.9)
    for sg in (-1, 1):
        a, c = sorted((sg * 0.86, sg * 1.42))
        lbox(b, F, a, c, 0.84, 1.5, KZ0 - 0.1, zp - 0.16, "stone_light", zr, WARM, shade_side=0.96)
        lbox(b, F, a - 0.07, c + 0.07, 0.77, 1.57, zp - 0.16, zp, "stone_light", zr, CAP, bottom=True)
        lbox(b, F, min(sg * 1.2, sg * 1.34), max(sg * 1.2, sg * 1.34), 1.5, 2.7, KZ0, zp - 0.1, "stone_light", zr, mul(WARM, 0.95))
    lbox(b, F, -0.8, 0.8, 0.93, 1.2, zp - 0.16, zp - 0.02, "stone_light", zr, CAP, bottom=True)     # front coping of the bed
    bed(b, F, -1.1, 1.1, 1.15, 1.75, zp - 0.05)
    out = [(1.24, 0.0), (1.33, 0.32), (1.31, 0.66), (1.17, 0.98), (0.93, 1.27), (0.66, 1.46), (0.42, 1.52)]
    pod(b, F, out, zp - 0.02, 1.36, 1.6, 0.3, 0.66, zr, rim=0.34, niche=0.62, top_drop=0.35)
    for s, v, w, h, y in ((-0.45, 1.48, 0.75, 0.72, 0.3), (0.42, 1.42, 0.8, 0.62, 1.1), (0.02, 1.6, 0.8, 0.95, 0.7)):
        cards(b, F.p(s, v, zp - 0.06), w, h, "bush", 2, y, 1.15)
    ramp(b, F, 2.85, 5.0, zr)


def ramp(b, F, va, vb, zr):
    """The sloping slab the flights fold round behind a pod."""
    n = 5
    vs = [va + (vb - va) * i / n for i in range(n + 1)]
    f = lambda v: (max(0.0, pod_half(v) - 0.02), v, kz_smooth(v) + 0.3)
    for v0, v1 in zip(vs, vs[1:]):
        (w0, _, z0), (w1, _, z1) = f(v0), f(v1)
        quad_c(b, F, [(-w0, v0, z0), (w0, v0, z0), (w1, v1, z1), (-w1, v1, z1)][: 4 if w1 > 0.01 else 3], (0, 0, 1), zr, mul(CAP, 0.95))
        for sg in (-1, 1):
            quad_c(b, F, [(sg * w0, v0, z0 - 0.75), (sg * w1, v1, z1 - 0.75), (sg * w1, v1, z1), (sg * w0, v0, z0)], (sg, 0, 0), zr, mul(WARM, 0.75))


def upper_pod(b, F, zr):
    """Bulbous half-round pedestal, a U-notched collar round the planter, the tall almond with its white plaque."""
    zb = kz_smooth(7.6) + 0.95
    vc = 8.45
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
    bed(b, F, -0.8, 0.8, 7.75, 8.6, zb + 0.04)
    out = [(0.98, 0.0), (1.1, 0.45), (1.12, 0.95), (1.0, 1.45), (0.76, 1.88), (0.46, 2.18), (0.18, 2.3)]
    pod(b, F, out, zb, 8.28, 1.65, 0.34, 0.62, zr, rim=0.3, niche=0.5, top_drop=0.3)
    F_ = [(-0.17, 0), (0.17, 0), (0.17, 0.24), (-0.17, 0.24)]
    zq = zb + 1.42
    b.face([F.p(s, 8.28 + 0.34 * 0.65 + 0.44, zq + h) for s, h in F_], "white", F.dirw(0, -1), None, (1.1, 1.1, 1.08))
    cards(b, F.p(-0.15, 8.05, zb + 0.02), 0.85, 0.95, "bush", 2, 0.4, 1.15)
    cards(b, F.p(0.35, 8.1, zb + 0.02), 0.7, 0.65, "bush", 2, 1.2, 1.1)
    ramp(b, F, 9.8, 11.1, zr)


def aprons(b, F, zr):
    """Planted slopes between the parapets and the flank buildings, with a low front wall beside each newel."""
    vs = [0.62, 1.6, 2.8, 4.0, 5.2, 6.2, 6.8, 7.6, 8.6, 9.6, 10.6, 11.4, 12.2, 13.1]
    za = lambda v: parapet_z(v) - 0.42
    for side in (-1, 1):
        for a, c in zip(vs, vs[1:]):
            sa, sc = half_w(a) + 0.3, half_w(c) + 0.3
            ma, mc = (sa + S_FLANK) / 2, (sc + S_FLANK) / 2
            g0, g1, g2 = (0.62, 0.82, 0.42), (0.78, 0.95, 0.5), (0.55, 0.72, 0.4)
            quad_c(b, F, [(side * sa, a, za(a)), (side * sc, c, za(c)), (side * mc, c, za(c) + 0.12), (side * ma, a, za(a) + 0.12)], (0, 0, 1), zr,
                   [g0, g0, g1, g1], sw="hill")
            quad_c(b, F, [(side * ma, a, za(a) + 0.12), (side * mc, c, za(c) + 0.12), (side * (S_FLANK + 0.1), c, za(c) + 0.3),
                          (side * (S_FLANK + 0.1), a, za(a) + 0.3)], (0, 0, 1), zr, [g1, g1, g2, g2], sw="hill")
        s0, s1 = sorted((side * 5.3, side * (S_FLANK + 0.05)))
        lbox(b, F, s0, s1, 0.3, 0.66, KZ0 - 0.1, za(0.62) + 0.3, "stone_light", zr, mul(WARM, 0.95))
        lbox(b, F, s0 - 0.05, s1 + 0.05, 0.22, 0.74, za(0.62) + 0.3, za(0.62) + 0.44, "stone_light", zr, CAP, bottom=True)
        # plateau beside the top landing
        lbox(b, F, *sorted((side * 3.35, side * (S_FLANK + 0.1))), 13.05, V_END, KZ0, Z_T + 0.35, "stone_light", zr, mul(WARM, 0.86))
        quad_c(b, F, [(side * 3.7, 13.4, Z_T + 0.37), (side * S_FLANK, 13.4, Z_T + 0.37), (side * S_FLANK, V_END - 0.3, Z_T + 0.37), (side * 3.7, V_END - 0.3, Z_T + 0.37)],
               (0, 0, 1), zr, (0.66, 0.85, 0.44), sw="hill")
    k = 0
    for side, s, v, w, h in ((-1, 5.75, 1.6, 1.1, 0.8), (-1, 5.3, 3.4, 1.3, 1.0), (-1, 4.2, 5.2, 1.3, 0.9), (-1, 5.7, 6.4, 1.4, 1.2), (-1, 3.0, 6.7, 1.0, 0.8),
                             (-1, 5.2, 9.2, 1.3, 1.1), (-1, 4.0, 11.2, 1.3, 1.0), (-1, 5.4, 14.6, 1.6, 1.4),
                             (1, 5.8, 1.8, 1.1, 0.9), (1, 5.1, 4.0, 1.4, 1.0), (1, 3.9, 5.7, 1.2, 0.8), (1, 5.5, 6.9, 1.4, 1.2), (1, 2.9, 6.8, 0.9, 0.7),
                             (1, 5.3, 9.8, 1.3, 1.0), (1, 3.6, 11.5, 1.2, 0.9), (1, 5.2, 14.4, 1.6, 1.3)):
        z = za(min(v, 13.0)) + 0.05 if v < 13 else Z_T + 0.36
        cards(b, F.p(side * s, v, z - 0.05), w, h, "bush", 2, k * 0.9, 1.05)
        k += 1
    for s, v, rz, sc in ((-5.0, 8.1, 0.4, 1.3), (5.15, 8.4, 2.1, 1.12)):
        x, y = F.xy(s, v)
        stamp(b, "K_tree", (x, y, za(v) - 0.1), rz, sc, tint=(1.05, 1.05, 0.95), skip=(2,), keep=lambda p: max(q[2] for q in p) > 0.05)


def flank_left(b, F, zr, C):
    """Kamondo Han: warm rusticated stone, vermiculated round corner, grilled windows, a string course and a heavy cornice."""
    H, R = 14.6, 1.15
    stone, dark = (1.12, 1.02, 0.76), (0.62, 0.52, 0.38)
    front = Face(F.xy(-S_SIDE, 0.0), F.n, (-F.u[0], -F.u[1]))
    sideF = Face(F.xy(-S_FLANK, R), F.u, F.n)
    foot = (KZ0, KZ0 + 3.0)
    floors = [(KZ0 + 1.3, 1.9, True, False), (KZ0 + 5.2, 2.2, True, True), (KZ0 + 9.2, 2.3, False, True)]
    # street front (1.55 m of wall beside the corner tower)
    wf = S_SIDE - S_FLANK - R
    holes = [(wf / 2 - 0.45, wf / 2 + 0.45, z, z + h) for z, h, _, _ in floors]
    wall(b, front, 0.0, wf, KZ0 - 0.2, KZ0 + H, holes, masonry(b, front, "paver", 2.0, stone, foot))
    for (l0, l1, z0, z1), (_, _, gr, hd) in zip(holes, floors):
        window(b, front, l0, l1, z0, z1, trim="stone_light", tcol=stone, rcol=stone, grille=gr, hood=hd, depth=0.28)
    # long side over the stairs
    Ls = V_END - R
    holes = []
    for (z, h, gr, hd) in floors:
        for k in range(6):
            l = 1.5 + 2.95 * k
            ground = parapet_z(min(l + R, 13.0)) + 0.4
            if z > ground - 0.2 and l + 0.55 < Ls - 0.3:
                holes.append((l - 0.55, l + 0.55, z, z + h, gr, hd))
    wall(b, sideF, 0.0, Ls, KZ0 - 0.2, KZ0 + H, holes, masonry(b, sideF, "paver", 2.0, stone, foot))
    for i, (l0, l1, z0, z1, gr, hd) in enumerate(holes):
        window(b, sideF, l0, l1, z0, z1, trim="stone_light", tcol=mul(stone, 1.04), rcol=stone, grille=gr, hood=hd, depth=0.28,
               lit="glassLit" if i % 5 == 2 else None)
    # round corner: blocks of dressed stone (the ashlar tile drawn small) and dark joints
    cx, cv = -S_FLANK - R, R
    nseg, hb = 7, 0.62
    p = lambda i, r, z: F.p(cx + r * math.sin(math.pi / 2 * i / nseg), cv - r * math.cos(math.pi / 2 * i / nseg), z)
    k = 0
    z = KZ0 - 0.2
    while z < KZ0 + H - 0.05:
        z1 = min(z + hb, KZ0 + H)
        low = z < KZ0 + 8.6
        r = R + (0.09 if low else 0.03)
        for i in range(nseg):
            am = math.pi / 2 * (i + 0.5) / nseg
            nrm = F.dirw(math.sin(am), -math.cos(am))
            t = min(1.0, max(0.0, (z - KZ0) / 3.0))
            col = mul(stone if k % 2 else mul(stone, 0.96), 0.78 + 0.22 * t)
            zt = z1 - 0.07
            if low:
                w0, w1 = i / nseg * R * math.pi / 2, (i + 1) / nseg * R * math.pi / 2
                f = lambda a, c, i=i, z=z: p(a / (R * math.pi / 2) * nseg, r, z + c)
                tiled(b, f, [(w0, 0), (w1, 0), (w1, zt - z), (w0, zt - z)], "paver", 1.0, nrm, mul(col, 0.97), off=(0.13 * k, 0.21 * k))
            else:
                w0, w1 = i / nseg * R * math.pi / 2, (i + 1) / nseg * R * math.pi / 2
                f = lambda a, c, i=i: p(a / (R * math.pi / 2) * nseg, r, c)
                tiled(b, f, [(w0, z), (w1, z), (w1, zt), (w0, zt)], "paver", 2.0, nrm, col)
            b.face([p(i, r - 0.07, z), p(i + 1, r - 0.07, z), p(i + 1, r, z), p(i, r, z)], "stone_light", (0, 0, -1), zr, dark)
            b.face([p(i, r, zt), p(i + 1, r, zt), p(i + 1, r - 0.07, zt + 0.02), p(i, r - 0.07, zt + 0.02)], "stone_light", (0, 0, 1), zr, mul(stone, 0.8))
            b.face([p(i, r - 0.07, zt), p(i + 1, r - 0.07, zt), p(i + 1, r - 0.07, z1), p(i, r - 0.07, z1)], "stone_light", nrm, zr, dark)
        z, k = z1, k + 1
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
    # the blue street plate at the corner of the front, readable from Bankalar Caddesi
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
    shop = (0.55, W - 0.45, KZ0 + 0.1, KZ0 + 2.6)
    holes = [shop] + [(W / 2 - 0.5, W / 2 + 0.5, z, z + h) for z, h in ups]
    wall(b, front, 0.0, W, KZ0 - 0.2, KZ0 + H, holes, plaster(b, front, "white", zr, body, foot))
    window(b, front, *shop, depth=0.35, trim="wood_dark", tcol=(0.8, 0.8, 0.8), rcol=(0.6, 0.55, 0.5), lit="shopGlass", hood=False)
    for z, h in ups:
        window(b, front, W / 2 - 0.5, W / 2 + 0.5, z, z + h, tcol=white)
    # awning
    for i in range(6):
        l0, l1 = 0.4 + (W - 0.7) * i / 6, 0.4 + (W - 0.7) * (i + 1) / 6
        col = (0.2, 0.42, 0.28) if i % 2 else (0.26, 0.52, 0.35)
        b.face([front.p(l0, 0.02, KZ0 + 3.15), front.p(l1, 0.02, KZ0 + 3.15), front.p(l1, 1.1, KZ0 + 2.65), front.p(l0, 1.1, KZ0 + 2.65)], "awn_white", (0, 0, 1), None, col)
        b.face([front.p(l0, 0.02, KZ0 + 3.12), front.p(l1, 0.02, KZ0 + 3.12), front.p(l1, 1.1, KZ0 + 2.62), front.p(l0, 1.1, KZ0 + 2.62)], "awn_white", (0, 0, -1), None, mul(col, 0.55))
        front.quad(b, l0, l1, KZ0 + 2.38, KZ0 + 2.65, 1.1, "awn_white", None, mul(col, 1.1))
    holes = []
    for j, (z, h) in enumerate([(KZ0 + 1.2, 1.7)] + ups):
        for k in range(7):
            l = 1.55 + 2.65 * k
            ground = parapet_z(min(l, 13.0)) + 0.4
            if z > ground - 0.2 and l + 0.6 < V_END - 0.3:
                holes.append((l - 0.5, l + 0.5, z, z + h, j))
    wall(b, sideF, 0.0, V_END, KZ0 - 0.2, KZ0 + H, holes, plaster(b, sideF, "white", zr, body, foot))
    for i, (l0, l1, z0, z1, j) in enumerate(holes):
        window(b, sideF, l0, l1, z0, z1, tcol=white, grille=j == 0, lit="glassLit2" if i % 6 == 1 else None)
    # pilasters: at the corner (both faces) and along the side
    for Fp, ls in ((front, (0.0, W - 0.36)), (sideF, (0.0, 5.5, 10.8, 16.1))):
        for l in ls:
            z0, z1 = KZ0 + 4.2, KZ0 + H - 0.35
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
    # blue street plate over the awning
    w = 2.2
    h = w * GA.RECTS["sign9"][3] / GA.RECTS["sign9"][2]
    z0 = KZ0 + 3.27
    b.quad_lm([front.p(0.25, 0.05, z0), front.p(0.25 + w, 0.05, z0), front.p(0.25 + w, 0.05, z0 + h), front.p(0.25, 0.05, z0 + h)], GA.sign_uv("kamondo_plate"))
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
    tiled(b, P, [(-3.4, V_TOP - 0.05), (3.4, V_TOP - 0.05), (3.4, V_END + 0.6), (-3.4, V_END + 0.6)], "cobble", 4.0, (0, 0, 1), (0.9, 0.84, 0.76))
    zf = KZ0 + 25
    flank_left(b, F, (KZ0 - 1, zf), C)
    flank_right(b, F, (KZ0 - 1, zf), C)
    # concrete planters before the pod
    for s in (-0.62, 0.62):
        lbox(b, F, s - 0.42, s + 0.42, -0.28, 0.3, KZ0, KZ0 + 0.52, "stone_light", zr, (0.78, 0.76, 0.72))
        bed(b, F, s - 0.34, s + 0.34, -0.2, 0.22, KZ0 + 0.525)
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


def court_wall():
    F = Frame(KAM_O, KAM_U)
    return [[round(c, 2) for c in F.xy(s, v)] for s, v in ((-9.3, -1.6), (9.3, -1.6), (9.3, 1.6), (-9.3, 1.6))]
