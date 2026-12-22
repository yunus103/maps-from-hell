# Kamondo Merdivenleri and Yüksek Kaldırım for build_galata.py.
# Kamondo: the Art Nouveau double stair squeezed between two houses on Bankalar Caddesi (refs kamondo/*): two lower
# flights split by a teardrop bastion, outer parapets that swing in to a narrow waist landing and out again, two upper
# flights round a second teardrop pier with a plaque, a top landing; solid stucco parapets with rounded copings, iron
# railings on the side terraces, lamps on the newels, bollards across the foot. It faces the street square-on through
# the gap between houses 1846 and 1847 (the street runs at 48 degrees to the old stair line, which reads badly).
# Yüksek Kaldırım: a stepped street of 12 flights and landings from Kemeraltı up to Lüleci Hendek, lined with narrow
# 2-3 storey shop houses stepping up the hill (music-instrument shops with readable signs, displays and awnings),
# kept clear of the kit houses and the courtyard dressing (gl_dress), bollards at both ends.
import math

import gl_atlas as GA
import gl_dress
from gl_geo import B, box3, closed_prism, h01, mul, norm2, open_prism, point_in_poly, sphere

PALETTE = [("coral", (1, 1, 1)), ("mustard", (1, 1, 1)), ("turquoise", (1, 1, 1)), ("mint", (1, 1, 1)),
           ("pink", (1, 1, 1)), ("cream", (1, 1, 1)), ("lilac", (1, 1, 1)), ("sky", (1, 1, 1))]


class Frame:
    """Local stair frame: v uphill along u, s to the right (n), z absolute."""

    def __init__(s, o, u):
        s.o = o
        s.u = norm2(u)
        s.n = (s.u[1], -s.u[0])

    def p(s, sx, v, z):
        return (s.o[0] + s.u[0] * v + s.n[0] * sx, s.o[1] + s.u[1] * v + s.n[1] * sx, z)

    def xy(s, sx, v):
        return (s.o[0] + s.u[0] * v + s.n[0] * sx, s.o[1] + s.u[1] * v + s.n[1] * sx)

    def local(s, x, y):
        d = (x - s.o[0], y - s.o[1])
        return (d[0] * s.n[0] + d[1] * s.n[1], d[0] * s.u[0] + d[1] * s.u[1])

    def dirw(s, ds, dv):
        return (s.u[0] * dv + s.n[0] * ds, s.u[1] * dv + s.n[1] * ds, 0.0)


def quad(b, F, pts_local, sw, nrm_local, zr, col):
    """pts_local [(s, v, z)], nrm_local (ds, dv, dz)."""
    pts = [F.p(*q) for q in pts_local]
    nw = F.dirw(nrm_local[0], nrm_local[1])
    b.face(pts, sw, (nw[0], nw[1], nrm_local[2]), zr, col)


def lbox(b, F, s0, s1, v0, v1, z0, z1, sw, zr, col, bottom=False, shade_side=0.88):
    ring0 = [F.p(s0, v0, z0), F.p(s1, v0, z0), F.p(s1, v1, z0), F.p(s0, v1, z0)]
    ring1 = [F.p(s0, v0, z1), F.p(s1, v0, z1), F.p(s1, v1, z1), F.p(s0, v1, z1)]
    if bottom:
        closed_prism(b, ring0, ring1, sw, zr, col, shade_side)
    else:
        open_prism(b, ring0, ring1, sw, zr, col, top=True, bottom=False, shade_side=shade_side)


def bollard(b, x, y, z):
    b.g.cyl(x, y, z, z + 0.78, 0.1, 8, "black", r1=0.085, smooth_=False)
    b.g.cyl(x, y, z + 0.78, z + 0.86, 0.12, 8, "black", r1=0.05, smooth_=False)


def lamp(b, x, y, z, h=3.4):
    b.g.cyl(x, y, z, z + h, 0.06, 6, "black", smooth_=False)
    b.g.cyl(x, y, z + h, z + h + 0.12, 0.16, 6, "black", r1=0.1, smooth_=False)
    sphere(b, (x, y, z + h + 0.34), 0.22, 6, 4, "glassLit3", None, (1.0, 1.0, 1.0))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth_curve(pts, v):
    """Cosine interpolation through [(v, w)]."""
    if v <= pts[0][0]:
        return pts[0][1]
    for (v0, w0), (v1, w1) in zip(pts, pts[1:]):
        if v <= v1:
            t = (v - v0) / (v1 - v0)
            t = (1 - math.cos(math.pi * t)) / 2
            return lerp(w0, w1, t)
    return pts[-1][1]


# ================================================================ Kamondo
KAM_O = (-1085.0, -746.2)                     # centre of the gap between houses 1846 / 1847 on the building line
KAM_U = (0.4735, 0.8808)                      # square to Bankalar Caddesi, uphill
KAM_SPOT = (-1080.3, -737.4)
KZ0 = 3.0
V_L0, N_L, R_L, T_L = 1.2, 16, 0.17, 0.39      # lower flights
V_W1 = V_L0 + N_L * T_L                        # 7.6: waist landing
V_U0, N_U, R_U, T_U = 10.0, 15, 0.19, 0.3733   # upper flights
Z_W = KZ0 + N_L * R_L
Z_T = Z_W + N_U * R_U
V_T0 = V_U0 + N_U * T_U                        # 15.6: top landing
V_END = 19.0
S_SIDE = 9.0                                    # the houses' side walls
W_CURVE = [(V_L0, 5.6), (2.6, 4.5), (4.8, 4.1), (7.4, 2.95), (8.8, 2.45), (10.4, 2.9), (13.0, 3.55), (V_T0, 3.55)]   # the foot flares out
STUCCO = (0.9, 0.9, 0.88)       # the refs: everything in pale grey stone


def kz(v):
    """Walking surface height along the axis."""
    if v < V_L0:
        return KZ0
    if v < V_W1:
        return KZ0 + R_L * min(N_L, math.floor((v - V_L0) / T_L) + 1)
    if v < V_U0:
        return Z_W
    if v < V_T0:
        return Z_W + R_U * min(N_U, math.floor((v - V_U0) / T_U) + 1)
    return Z_T


def kz_smooth(v):
    if v < V_L0:
        return KZ0
    if v < V_W1:
        return KZ0 + (v - V_L0) / (V_W1 - V_L0) * (Z_W - KZ0)
    if v < V_U0:
        return Z_W
    if v < V_T0:
        return Z_W + (v - V_U0) / (V_T0 - V_U0) * (Z_T - Z_W)
    return Z_T


def teardrop(cv, r, tip_v, n=10):
    """Teardrop outline (s, v): round head centred at (0, cv), point at (0, tip_v)."""
    d = abs(tip_v - cv)
    sgn = 1 if tip_v > cv else -1
    a_t = math.acos(min(1.0, r / d))           # tangent angle
    pts = []
    base = math.atan2(sgn, 0)                  # direction towards the tip
    for i in range(n + 1):
        a = base + a_t + (2 * math.pi - 2 * a_t) * i / n
        pts.append((r * math.cos(a), cv + r * math.sin(a)))
    pts.append((0.0, tip_v))
    return pts


def half_width_of(poly, v):
    """Half width of a symmetric outline (s, v) at v (0 outside)."""
    best = 0.0
    for (s0, v0), (s1, v1) in zip(poly, poly[1:] + poly[:1]):
        if (v0 - v) * (v1 - v) <= 0 and abs(v1 - v0) > 1e-9:
            t = (v - v0) / (v1 - v0)
            best = max(best, abs(s0 + (s1 - s0) * t))
    return best


def solid_teardrop(b, F, poly, ztop_fn, zr, col, cap_sw="stone_light", top_sw="plant", crown=0.25):
    n = len(poly)
    cs = sum(p[0] for p in poly) / n
    cv = sum(p[1] for p in poly) / n
    for i in range(n):
        a, c = poly[i], poly[(i + 1) % n]
        za, zc = ztop_fn(a[1]), ztop_fn(c[1])
        nrm = (a[0] + c[0] - 2 * cs, a[1] + c[1] - 2 * cv, 0.0)
        quad(b, F, [(a[0], a[1], KZ0 - 0.3), (c[0], c[1], KZ0 - 0.3), (c[0], c[1], zc), (a[0], a[1], za)], "stone_light", nrm, zr, col)
        # coping lip
        quad(b, F, [(a[0], a[1], za), (c[0], c[1], zc), (cs + (c[0] - cs) * 0.88, cv + (c[1] - cv) * 0.88, zc + 0.08),
                    (cs + (a[0] - cs) * 0.88, cv + (a[1] - cv) * 0.88, za + 0.08)], cap_sw, (nrm[0], nrm[1], 1.2), zr,
             (1.0, 0.98, 0.94))
        # planted top
        quad(b, F, [(cs + (a[0] - cs) * 0.88, cv + (a[1] - cv) * 0.88, za + 0.08),
                    (cs + (c[0] - cs) * 0.88, cv + (c[1] - cv) * 0.88, zc + 0.08), (cs, cv, ztop_fn(cv) + 0.08 + crown)],
             top_sw, (0, 0, 1), zr, (1.0, 1.0, 1.0))


def build_kamondo(C):
    b = B()
    F = Frame(KAM_O, KAM_U)
    zr = (KZ0 - 0.5, Z_T + 1.5)
    isl = [(1.25 * math.cos(2 * math.pi * k / 12), 2.7 + 1.25 * math.sin(2 * math.pi * k / 12)) for k in range(12)]
    divider = [(-0.16, 3.85), (0.16, 3.85), (0.16, V_W1), (-0.16, V_W1)]   # low wall from the bastion up to the landing
    pier = teardrop(13.7, 0.95, 10.35)      # upper pier, point downhill
    w = lambda v: smooth_curve(W_CURVE, v)

    # forecourt
    quad(b, F, [(-S_SIDE, -0.6, KZ0 + 0.03), (S_SIDE, -0.6, KZ0 + 0.03), (S_SIDE, V_L0, KZ0 + 0.03), (-S_SIDE, V_L0, KZ0 + 0.03)],
         "stone_light", (0, 0, 1), zr, (0.92, 0.9, 0.86))

    # steps: tread + riser per step and lane (lanes split by the island / pier)
    def lanes(v0, v1):
        W = min(w(v0), w(v1)) + 0.02
        h = 0.0
        for poly in (isl, pier, divider):
            for vv in (v0, (v0 + v1) / 2, v1):
                h = max(h, half_width_of(poly, vv))
        if h <= 0.01:
            return [(-W, W)]
        return [(-W, -h), (h, W)]

    def flight(v_start, n, rise, tread, z_start):
        for k in range(n):
            v0, v1 = v_start + tread * k, v_start + tread * (k + 1)
            z0, z1 = z_start + rise * k, z_start + rise * (k + 1)
            c = (1.0, 0.98, 0.94) if k % 2 else (0.96, 0.94, 0.9)
            for s0, s1 in lanes(v0, v1):
                quad(b, F, [(s0, v0, z0), (s1, v0, z0), (s1, v0, z1), (s0, v0, z1)], "stone_light", (0, -1, 0), zr,
                     mul(c, 0.6))
                quad(b, F, [(s0, v0, z1), (s1, v0, z1), (s1, v1, z1), (s0, v1, z1)], "stone_light", (0, 0, 1), zr, c)

    flight(V_L0, N_L, R_L, T_L, KZ0)
    flight(V_U0, N_U, R_U, T_U, Z_W)
    # landings
    for v0, v1, z in ((V_W1, V_U0, Z_W),):
        steps_v = [v0 + (v1 - v0) * i / 4 for i in range(5)]
        for a, c in zip(steps_v, steps_v[1:]):
            wa, wc = w(a), w(c)
            quad(b, F, [(-wa, a, z), (wa, a, z), (wc, c, z), (-wc, c, z)], "stone_light", (0, 0, 1), zr, (0.97, 0.95, 0.9))
    # top landing, full width to the side terraces
    wt = W_CURVE[-1][1] + 0.32
    quad(b, F, [(-wt, V_T0, Z_T), (wt, V_T0, Z_T), (wt, V_END, Z_T), (-wt, V_END, Z_T)], "stone_light",
         (0, 0, 1), zr, (0.97, 0.95, 0.9))

    # island and pier
    solid_teardrop(b, F, isl, lambda v: KZ0 + 0.95, zr, STUCCO, crown=0.35)
    sphere(b, F.p(0.0, 2.7, KZ0 + 1.45), 0.75, 8, 5, "plant", zr, (1.0, 1.0, 1.0))
    dv = [3.85 + (V_W1 - 3.85) * i / 6 for i in range(7)]
    for a, c in zip(dv, dv[1:]):
        ta, tc = kz_smooth(a) + 0.9, kz_smooth(c) + 0.9
        for sx, nn in ((-0.16, (-1, 0, 0)), (0.16, (1, 0, 0))):
            quad(b, F, [(sx, a, KZ0 - 0.2), (sx, c, KZ0 - 0.2), (sx, c, tc), (sx, a, ta)], "stone_light", nn, zr, STUCCO)
        quad(b, F, [(-0.16, a, ta), (0.16, a, ta), (0.16, c, tc), (-0.16, c, tc)], "stone_light", (0, 0, 1), zr, (1.04, 1.02, 0.98))
    quad(b, F, [(-0.16, V_W1, KZ0), (0.16, V_W1, KZ0), (0.16, V_W1, Z_W + 0.9), (-0.16, V_W1, Z_W + 0.9)], "stone_light", (0, 1, 0), zr, STUCCO)
    solid_teardrop(b, F, pier, lambda v: Z_T + 0.95, zr, STUCCO, top_sw="stone_light", crown=0.0)
    # plaque on the pier's point, facing down the stairs
    pv = 10.75
    hz = kz_smooth(pv)
    ps = half_width_of(pier, pv + 0.25)
    b.face([F.p(-0.3, pv - 0.02, hz + 0.25), F.p(0.3, pv - 0.02, hz + 0.25), F.p(0.3, pv - 0.02, hz + 0.72),
            F.p(-0.3, pv - 0.02, hz + 0.72)], "white", F.dirw(0, -1), zr, (0.95, 0.95, 0.92))
    # lantern on the pier head
    lx, ly = F.xy(0.0, 13.7)
    lamp(b, lx, ly, Z_T + 0.95, h=1.2)

    # outer parapets: inner face, rounded coping, end newels with lamps
    vs = [V_L0 + (V_T0 - V_L0) * i / 24 for i in range(25)]
    for side in (-1, 1):
        for a, c in zip(vs, vs[1:]):
            sa, sc = side * w(a), side * w(c)
            ta, tc = kz_smooth(a) + 0.95, kz_smooth(c) + 0.95
            sa2, sc2 = side * (w(a) + 0.32), side * (w(c) + 0.32)
            quad(b, F, [(sa, a, KZ0 - 0.2), (sc, c, KZ0 - 0.2), (sc, c, tc), (sa, a, ta)], "stone_light", (-side, 0, 0), zr, STUCCO)
            quad(b, F, [(sa2, a, KZ0 - 0.2), (sc2, c, KZ0 - 0.2), (sc2, c, tc), (sa2, a, ta)], "stone_light", (side, 0, 0), zr,
                 mul(STUCCO, 0.92))
            # coping: inner bevel, top, outer bevel
            quad(b, F, [(sa, a, ta), (sc, c, tc), (sc + side * 0.06, c, tc + 0.09), (sa + side * 0.06, a, ta + 0.09)],
                 "stone_light", (-side, 0, 1), zr, (1.0, 0.98, 0.94))
            quad(b, F, [(sa + side * 0.06, a, ta + 0.09), (sc + side * 0.06, c, tc + 0.09), (sc2 - side * 0.06, c, tc + 0.09),
                        (sa2 - side * 0.06, a, ta + 0.09)], "stone_light", (0, 0, 1), zr, (1.04, 1.02, 0.98))
            quad(b, F, [(sa2 - side * 0.06, a, ta + 0.09), (sc2 - side * 0.06, c, tc + 0.09), (sc2, c, tc), (sa2, a, ta)],
                 "stone_light", (side, 0, 1), zr, (0.96, 0.94, 0.9))
        # newel at the foot of the parapet
        s0 = side * (w(V_L0) + 0.16)
        lbox(b, F, s0 - 0.36, s0 + 0.36, V_L0 - 0.75, V_L0 + 0.1, KZ0 - 0.2, KZ0 + 1.25, "stone_light", zr, STUCCO)
        lbox(b, F, s0 - 0.42, s0 + 0.42, V_L0 - 0.81, V_L0 + 0.16, KZ0 + 1.25, KZ0 + 1.37, "stone_light", zr, (1.04, 1.02, 0.98))
        nx, ny = F.xy(s0, V_L0 - 0.33)
        lamp(b, nx, ny, KZ0 + 1.37, h=1.5)

    # side terraces between the parapets and the houses: rusticated stucco walls, railing and pots on top
    for side in (-1, 1):
        for v0, v1, ztop, col in ((-0.0, 8.6, Z_W + 0.2, (0.82, 0.81, 0.8)), (8.6, V_END, Z_T, (0.88, 0.87, 0.85))):
            vv = [v0 + (v1 - v0) * i / 6 for i in range(7)]
            inner = [(side * (w(min(max(v, V_L0), V_T0)) + 0.32), v) for v in vv]
            outer_s = side * S_SIDE
            # top
            for (sa, a), (sc, c) in zip(inner, inner[1:]):
                quad(b, F, [(sa, a, ztop), (sc, c, ztop), (outer_s, c, ztop), (outer_s, a, ztop)], "stone_light", (0, 0, 1), zr,
                     (0.9, 0.88, 0.84))
            # inner wall above the parapet top (faces the stairs)
            for (sa, a), (sc, c) in zip(inner, inner[1:]):
                ta, tc = kz_smooth(a) + 1.04, kz_smooth(c) + 1.04
                if ztop > min(ta, tc) + 0.05:
                    quad(b, F, [(sa, a, min(ta, ztop)), (sc, c, min(tc, ztop)), (sc, c, ztop), (sa, a, ztop)], "stone_light",
                         (-side, 0, 0), zr, mul(col, 0.95))
            # front wall (towards the street) with rustication bands
            sa = inner[0][0]
            nb = 4
            for k in range(nb):
                z0 = KZ0 - 0.2 + (ztop - KZ0 + 0.2) * k / nb
                z1 = KZ0 - 0.2 + (ztop - KZ0 + 0.2) * (k + 1) / nb
                quad(b, F, [(sa, v0, z0), (outer_s, v0, z0), (outer_s, v0, z1), (sa, v0, z1)], "stone_light", (0, -1, 0), zr,
                     mul(col, 0.92 if k % 2 else 1.0))
            # back wall of the upper terrace (towards the hillside)
            if v1 >= V_END - 0.01:
                quad(b, F, [(sa if False else inner[-1][0], v1, KZ0 - 0.3), (outer_s, v1, KZ0 - 0.3), (outer_s, v1, ztop),
                            (inner[-1][0], v1, ztop)], "stone_light", (0, 1, 0), zr, mul(col, 0.9))
            # railing along the front edge (atlas iron rail) + pots
            r0, r1 = (sa, v0 + 0.15), (outer_s - side * 0.1, v0 + 0.15)
            p0, p1 = F.p(r0[0], r0[1], ztop), F.p(r1[0], r1[1], ztop)
            if side < 0:
                p0, p1 = p1, p0
            b.quad_lm([p1, p0, (p0[0], p0[1], ztop + 0.95), (p1[0], p1[1], ztop + 0.95)], GA.uv("kam_rail"), two_sided=True)
            for k in range(3):
                ps = sa + (outer_s - sa) * (k + 0.5) / 3
                px, py = F.xy(ps, v0 + 1.0)
                b.g.cyl(px, py, ztop, ztop + 0.45, 0.3, 8, "pot", r1=0.36, smooth_=False)
                sphere(b, (px, py, ztop + 0.7), 0.42, 6, 4, "plant", None, (1.0, 1.0, 1.0))
            C.prism([F.xy(sa, v0 + 0.02), F.xy(outer_s, v0 + 0.02), F.xy(outer_s, v1 - 0.02), F.xy(inner[-1][0], v1 - 0.02)]
                    if side > 0 else
                    [F.xy(outer_s, v0 + 0.02), F.xy(sa, v0 + 0.02), F.xy(inner[-1][0], v1 - 0.02), F.xy(outer_s, v1 - 0.02)],
                    KZ0 - 0.5, ztop)
    # top lamps
    for side in (-1, 1):
        tx, ty = F.xy(side * 3.9, V_T0 + 0.6)
        lamp(b, tx, ty, Z_T, h=3.2)

    # bollards across the foot, collision bar behind them
    for k in range(11):
        s = -5.5 + 1.1 * k
        x, y = F.xy(s, 0.2)
        bollard(b, x, y, KZ0)
    C.prism([F.xy(-6.1, 0.05), F.xy(6.1, 0.05), F.xy(6.1, 0.35), F.xy(-6.1, 0.35)], KZ0 - 0.3, KZ0 + 1.0)

    # street plate on the west terrace front, direction sign on a post at the east newel
    sx0, sx1 = -8.6, -5.4
    pz = KZ0 + 1.6
    hs = (sx1 - sx0) * 38 / 248
    b.quad_lm([F.p(sx0, -0.02, pz), F.p(sx1, -0.02, pz), F.p(sx1, -0.02, pz + hs), F.p(sx0, -0.02, pz + hs)],
              GA.sign_uv("kamondo_plate"))
    px, py = F.xy(6.2, -0.3)
    b.g.cyl(px, py, KZ0, KZ0 + 2.6, 0.05, 6, "metal", smooth_=False)
    dw = 1.5
    hs = dw * 38 / 248
    q0, q1 = F.p(6.2 - dw / 2, -0.36, KZ0 + 2.1), F.p(6.2 + dw / 2, -0.36, KZ0 + 2.1)
    b.quad_lm([q0, q1, (q1[0], q1[1], q1[2] + hs), (q0[0], q0[1], q0[2] + hs)], GA.sign_uv("kule_arrow"), two_sided=True)
    return [("lmx_kamondo", b.g)]


# ================================================================ Yüksek Kaldırım
YUK_O = (-992.0, -782.0)
YUK_U = (-0.27472, 0.96152)
YUK_SPOT = (-1002.0, -747.0)
YZ0, YZ1 = 1.25, 20.0
Y_A0 = 7.6                  # first step (the forecourt before it meets Kemeraltı's oblique sidewalk)
Y_A1 = 72.8                 # top landing starts (then runs due north to Lüleci Hendek)
Y_TOP_N = -703.7            # Lüleci Hendek's south sidewalk back at x -1012
NCYC, NSTEP, TREAD = 12, 9, 0.33
HW = 3.0                    # half width of the steps; kerb / shop fronts at 3.25
HOUSES = []                 # (side, a0, a1, depth) of the shop houses built (gl_hill keeps clear of them)
SHOPS = ["galata_muzik", "saz_evi", "gitar", "davul", "ney", "plak", "akustik", "hediyelik", "kahve"]


def ycycle():
    L = (Y_A1 - Y_A0) / NCYC
    rise = (YZ1 - YZ0) / (NCYC * NSTEP)
    return L, rise, L - NSTEP * TREAD


def ywalk(a):
    """Smoothed walking height along the axis (for walls and hill samples)."""
    L, rise, land = ycycle()
    if a <= Y_A0:
        return YZ0
    if a >= Y_A1:
        return YZ1
    c = int((a - Y_A0) // L)
    f = (a - Y_A0) - c * L
    z = YZ0 + c * NSTEP * rise
    return z + min(NSTEP * TREAD, f) / TREAD * rise


def kemeralti_back(la):
    """al of Kemeraltı's west sidewalk back at lateral la (the street meets the stair line at an angle)."""
    return 5.33 + 0.845 * (la - 1.0)


def obstacles():
    """World-space keep-out shapes for the shop houses: kit houses, huts (+0.4 m), trees (crown), tanks."""
    polys = [pts for _, pts in gl_dress.BUILDINGS.values()]
    circles = []
    for kind, x, y, z, rz, sx, sy in gl_dress.PROPS:
        if kind == "hut":
            u, v = (math.cos(rz), math.sin(rz)), (-math.sin(rz), math.cos(rz))
            L, D = 4.0 * sx, 10.0 * sy
            polys.append([(x - u[0] * 0.4 - v[0] * 0.6, y - u[1] * 0.4 - v[1] * 0.6),
                          (x + u[0] * (L + 0.4) - v[0] * 0.6, y + u[1] * (L + 0.4) - v[1] * 0.6),
                          (x + u[0] * (L + 0.4) + v[0] * (D + 0.4), y + u[1] * (L + 0.4) + v[1] * (D + 0.4)),
                          (x - u[0] * 0.4 + v[0] * (D + 0.4), y - u[1] * 0.4 + v[1] * (D + 0.4))])
        elif kind == "tree":
            circles.append((x, y, 1.9 * sx + 0.2))
        else:
            circles.append((x, y, 1.0))
    return polys, circles


def blocked(F, s0, s1, a0, a1, obs):
    polys, circles = obs
    for i in range(int(abs(s1 - s0) / 0.5) + 2):
        for j in range(int((a1 - a0) / 0.5) + 2):
            ss = s0 + (s1 - s0) * min(1.0, i * 0.5 / max(1e-6, abs(s1 - s0)))
            aa = a0 + (a1 - a0) * min(1.0, j * 0.5 / (a1 - a0))
            if aa < kemeralti_back(ss) + 0.5:
                return True
            x, y = F.xy(ss, aa)
            if y > Y_TOP_N - 0.5:
                return True
            if any(point_in_poly((x, y), p) for p in polys):
                return True
            if any(math.hypot(x - cx, y - cy) < r for cx, cy, r in circles):
                return True
    return False


def shop_house(b, F, side, a0, a1, depth, zbase, zfloor, ups, k, zr):
    """House on one side of the stair: rubble plinth up to the shop floor, shop storey with display, sign and awning,
    `ups` upper floors with windows, cornice. side -1 = west (s < 0), +1 = east."""
    sw, _ = PALETTE[k % len(PALETTE)]
    sf = side * 3.25
    sb = side * (3.25 + depth)
    H = zfloor + 3.4 + 3.0 * ups
    s_lo, s_hi = min(sf, sb), max(sf, sb)
    # plinth (rubble) and body
    lbox(b, F, s_lo, s_hi, a0, a1, zbase, zfloor, "stone", zr, (0.85, 0.82, 0.78))
    lbox(b, F, s_lo, s_hi, a0, a1, zfloor, H, sw, zr, (1.0, 1.0, 1.0))
    # cornice
    lbox(b, F, s_lo - 0.15 if side < 0 else s_lo - 0.15, s_hi + 0.15, a0 - 0.1, a1 + 0.1, H, H + 0.25, "trim", zr,
         (1.0, 1.0, 1.0))
    fs = sf - side * 0.02            # front plane, a hair in front of the wall (towards the stair)
    nrm = (-side, 0, 0)
    # shop: display window + door over the landing part of the segment, sign across the whole front
    L = a1 - a0
    da0, da1 = a0 + 0.35, a1 - 0.35
    disp = "disp2" if SHOPS[k % len(SHOPS)] in ("hediyelik", "kahve") else ("disp0" if k % 2 else "disp1")
    w0, w1 = a0 + L * 0.42, a1 - 0.35
    pts = [F.p(fs, w0, zfloor + 0.45), F.p(fs, w1, zfloor + 0.45), F.p(fs, w1, zfloor + 2.55), F.p(fs, w0, zfloor + 2.55)]
    if side > 0:
        pts = [pts[1], pts[0], pts[3], pts[2]]
    b.quad_lm(pts, GA.uv(disp))
    # door (dark wood) next to the window
    dz = zfloor
    quad(b, F, [(fs, a0 + L * 0.42 - 1.05, dz), (fs, a0 + L * 0.42 - 0.15, dz), (fs, a0 + L * 0.42 - 0.15, dz + 2.3),
                (fs, a0 + L * 0.42 - 1.05, dz + 2.3)], "wood_dark", nrm, zr, (1.0, 1.0, 1.0))
    # sign board
    sw_ = da1 - da0
    hs = min(0.75, sw_ * 38 / 248)
    sp = [F.p(fs - side * 0.04, da0, zfloor + 2.75), F.p(fs - side * 0.04, da1, zfloor + 2.75),
          F.p(fs - side * 0.04, da1, zfloor + 2.75 + hs), F.p(fs - side * 0.04, da0, zfloor + 2.75 + hs)]
    if side > 0:
        sp = [sp[1], sp[0], sp[3], sp[2]]
    b.quad_lm(sp, GA.sign_uv(SHOPS[k % len(SHOPS)]))
    # awning over the window
    cols = [[(0.95, 0.2, 0.18), (1, 1, 1)], [(0.2, 0.45, 0.8), (1, 1, 1)], [(0.25, 0.6, 0.4), (1, 0.95, 0.85)]][k % 3]
    n = 6
    for i in range(n):
        q0, q1 = w0 + (w1 - w0) * i / n, w0 + (w1 - w0) * (i + 1) / n
        p = [(fs, q0, zfloor + 2.7), (fs, q1, zfloor + 2.7), (fs - side * 0.9, q1, zfloor + 2.3), (fs - side * 0.9, q0, zfloor + 2.3)]
        quad(b, F, p, "awn_white", (-side, 0, 1.0), None, cols[i % 2])
        quad(b, F, p[::-1], "awn_white", (side, 0, -1.0), None, mul(cols[i % 2], 0.7))
        v = [(fs - side * 0.9, q0, zfloor + 2.3), (fs - side * 0.9, q1, zfloor + 2.3), (fs - side * 0.9, q1, zfloor + 2.05),
             (fs - side * 0.9, q0, zfloor + 2.05)]
        quad(b, F, v, "awn_white", (-side, 0, 0), None, cols[i % 2])
    # upper floor windows (front, and back towards the hillside)
    for f in range(ups):
        z0 = zfloor + 3.4 + 3.0 * f + 0.8
        for t in (0.28, 0.72):
            c = a0 + L * t
            for plane, nn, glass in ((fs, nrm, "glassLit" if (k + f) % 3 == 0 else "glass"), (sb + side * 0.02, (side, 0, 0), "glass")):
                quad(b, F, [(plane, c - 0.55, z0 - 0.08), (plane, c + 0.55, z0 - 0.08), (plane, c + 0.55, z0 + 1.68),
                            (plane, c - 0.55, z0 + 1.68)], "trim", nn, zr, (1.0, 1.0, 1.0))
                quad(b, F, [(plane - side * 0.01 * (1 if plane == fs else -1), c - 0.45, z0),
                            (plane - side * 0.01 * (1 if plane == fs else -1), c + 0.45, z0),
                            (plane - side * 0.01 * (1 if plane == fs else -1), c + 0.45, z0 + 1.6),
                            (plane - side * 0.01 * (1 if plane == fs else -1), c - 0.45, z0 + 1.6)], glass, nn, zr, (1, 1, 1))
    # wall lamp on alternate houses
    if k % 2 == 0:
        lx, ly = F.xy(fs - side * 0.45, a0 + 0.4)
        sphere(b, (lx, ly, zfloor + 3.15), 0.18, 6, 4, "glassLit3", None, (1, 1, 1))
        lbox(b, F, min(fs, fs - side * 0.45), max(fs, fs - side * 0.45), a0 + 0.37, a0 + 0.43, zfloor + 3.3,
             zfloor + 3.36, "black", zr, (1, 1, 1))


def build_yuksek(C):
    b = B()
    F = Frame(YUK_O, YUK_U)
    zr = (0.0, 24.0)
    L, rise, land = ycycle()
    obs = obstacles()
    # forecourt from Kemeraltı's sidewalk to the first step
    fa = [kemeralti_back(-HW - 0.25), kemeralti_back(HW + 0.25)]
    quad(b, F, [(-HW - 0.25, fa[0], YZ0 + 0.02), (HW + 0.25, fa[1], YZ0 + 0.02), (HW + 0.25, Y_A0, YZ0 + 0.02),
                (-HW - 0.25, Y_A0, YZ0 + 0.02)], "stone_light", (0, 0, 1), zr, (0.9, 0.87, 0.82))
    # flights and landings
    for c in range(NCYC):
        a = Y_A0 + c * L
        z = YZ0 + c * NSTEP * rise
        for k in range(NSTEP):
            v0, v1 = a + k * TREAD, a + (k + 1) * TREAD
            z0, z1 = z + k * rise, z + (k + 1) * rise
            col = (0.84, 0.82, 0.8) if (k + c) % 2 else (0.78, 0.76, 0.74)
            quad(b, F, [(-HW, v0, z0), (HW, v0, z0), (HW, v0, z1), (-HW, v0, z1)], "stone", (0, -1, 0), zr, mul(col, 0.85))
            quad(b, F, [(-HW, v0, z1), (HW, v0, z1), (HW, v1, z1), (-HW, v1, z1)], "stone", (0, 0, 1), zr, col)
        zl = z + NSTEP * rise
        la0 = a + NSTEP * TREAD
        quad(b, F, [(-HW, la0, zl), (HW, la0, zl), (HW, a + L, zl), (-HW, a + L, zl)], "stone", (0, 0, 1), zr, (0.86, 0.84, 0.8))
    # top landing: from the end of the last flight due north to Lüleci Hendek's sidewalk
    tx, ty = F.xy(0.0, Y_A1)
    top = [(tx - HW - 0.25, ty), (tx + HW + 0.25, ty), (tx + HW + 0.25, Y_TOP_N), (tx - HW - 0.25, Y_TOP_N)]
    # the last landing's end edge (slanted) to the top slab
    e0, e1 = F.xy(-HW - 0.25, Y_A1), F.xy(HW + 0.25, Y_A1)
    b.face([(e0[0], e0[1], YZ1), (e1[0], e1[1], YZ1), (top[1][0], top[1][1], YZ1), (top[0][0], top[0][1], YZ1)], "stone",
           (0, 0, 1), zr, (0.86, 0.84, 0.8))
    b.face([(p[0], p[1], YZ1) for p in top], "stone", (0, 0, 1), zr, (0.86, 0.84, 0.8))
    for p, q in ((top[0], top[3]), (top[2], top[1])):        # side walls of the top slab down to the courtyard
        nrm = (-1, 0, 0) if p is top[0] else (1, 0, 0)
        b.face([(p[0], p[1], 2.3), (q[0], q[1], 2.3), (q[0], q[1], YZ1), (p[0], p[1], YZ1)], "stone", nrm, zr, (0.8, 0.77, 0.72))
    for p, q, nrm in ((e0, top[0], (-1, 0, 0)), (top[1], e1, (1, 0, 0))):
        b.face([(p[0], p[1], 2.3), (q[0], q[1], 2.3), (q[0], q[1], YZ1), (p[0], p[1], YZ1)], "stone", nrm, zr, (0.8, 0.77, 0.72))

    # shop houses / kerb walls per side and segment
    houses = 0
    for side in (-1, 1):
        for c in range(NCYC):
            a0, a1 = Y_A0 + c * L, Y_A0 + (c + 1) * L
            zbase = YZ0 + c * NSTEP * rise - 0.6
            zfloor = YZ0 + (c + 1) * NSTEP * rise
            depth = 0.0
            for d in (7.0, 6.0, 5.0, 4.2, 3.4, 2.6):
                if not blocked(F, side * 3.3, side * (3.25 + d), a0 + 0.05, a1 - 0.05, obs):
                    depth = d
                    break
            k = c * 2 + (0 if side < 0 else 1) + 3
            if depth > 0:
                ups = 2 + int(h01(c, side, 33) * 1.999)
                shop_house(b, F, side, a0, a1, depth, min(zbase, 2.3), zfloor, ups, k, zr)
                houses += 1
                HOUSES.append((side, a0, a1, depth))
                if c == 0:   # the first houses meet Kemeraltı's sidewalk: collision for their street ends
                    C.prism([F.xy(side * 3.25, a0), F.xy(side * (3.25 + depth), a0), F.xy(side * (3.25 + depth), a0 + 1.0),
                             F.xy(side * 3.25, a0 + 1.0)] if side > 0 else
                            [F.xy(side * (3.25 + depth), a0), F.xy(side * 3.25, a0), F.xy(side * 3.25, a0 + 1.0),
                             F.xy(side * (3.25 + depth), a0 + 1.0)], YZ0 - 0.5, zfloor + 3.0)
            else:
                # kerb wall with a planted coping where a tree or a hut stands close
                sa, sb = side * HW, side * (HW + 0.3)
                s_lo, s_hi = min(sa, sb), max(sa, sb)
                za0 = YZ0 + c * NSTEP * rise
                pts_v = [a0, a0 + NSTEP * TREAD, a1]
                pts_z = [za0 + 0.6, zfloor + 0.6, zfloor + 0.6]
                for (va, za), (vc, zc) in zip(zip(pts_v, pts_z), zip(pts_v[1:], pts_z[1:])):
                    for s_, nn in ((sa, (-side, 0, 0)), (sb, (side, 0, 0))):
                        zb_ = min(2.3, za0 - 0.8)
                        quad(b, F, [(s_, va, zb_), (s_, vc, zb_), (s_, vc, zc), (s_, va, za)], "stone", nn, zr, (0.86, 0.82, 0.76))
                    quad(b, F, [(s_lo, va, za), (s_hi, va, za), (s_hi, vc, zc), (s_lo, vc, zc)], "stone_light", (0, 0, 1), zr,
                         (0.95, 0.92, 0.88))
    print("YUKSEK houses", houses)

    # bollards: along Kemeraltı's sidewalk back and across the top at Lüleci Hendek; collision bars behind them
    for k in range(6):
        s = -HW + 0.25 + (2 * HW - 0.5) * k / 5
        x, y = F.xy(s, kemeralti_back(s) + 0.45)
        bollard(b, x, y, YZ0)
    C.prism([F.xy(-HW - 0.3, kemeralti_back(-HW - 0.3) + 0.3), F.xy(HW + 0.3, kemeralti_back(HW + 0.3) + 0.3),
             F.xy(HW + 0.3, kemeralti_back(HW + 0.3) + 0.6), F.xy(-HW - 0.3, kemeralti_back(-HW - 0.3) + 0.6)], YZ0 - 0.4, YZ0 + 1.0)
    for k in range(6):
        x = tx - HW + (2 * HW) * k / 5
        bollard(b, x, Y_TOP_N - 0.45, YZ1)
    C.prism([(tx - HW - 0.4, Y_TOP_N - 0.6), (tx + HW + 0.4, Y_TOP_N - 0.6), (tx + HW + 0.4, Y_TOP_N - 0.3),
             (tx - HW - 0.4, Y_TOP_N - 0.3)], YZ1 - 0.4, YZ1 + 1.0)
    # street plates at both ends (on posts)
    for (s, a, z, flip) in ((-HW - 0.15, kemeralti_back(-HW) + 1.2, YZ0, False), (HW + 0.15, Y_A1 + 2.0, YZ1, True)):
        if flip:
            x, y = tx + HW + 0.15, Y_TOP_N - 1.2
        else:
            x, y = F.xy(s, a)
        b.g.cyl(x, y, z, z + 2.7, 0.05, 6, "metal", smooth_=False)
        dw = 1.6
        hs = dw * 38 / 248
        if flip:   # faces north (towards Lüleci Hendek)
            q0, q1 = (x + dw / 2, y + 0.06, z + 2.2), (x - dw / 2, y + 0.06, z + 2.2)
        else:      # faces down the axis towards Kemeraltı
            p0, p1 = F.xy(s - dw / 2, a - 0.06), F.xy(s + dw / 2, a - 0.06)
            q0, q1 = (p0[0], p0[1], z + 2.2), (p1[0], p1[1], z + 2.2)
        b.quad_lm([q0, q1, (q1[0], q1[1], q1[2] + hs), (q0[0], q0[1], q0[2] + hs)], GA.sign_uv("yuksek_plate"), two_sided=True)
    return [("lmx_yuksek_kaldirim", b.g)]


def court_wall_clear():
    """city_courtyards closes every street edge of the block with a 2 m garden wall (stone + hedge, one-sided, facing
    the street). Across the two stair feet and Yüksek Kaldırım's top it stands in the way: these polygons mark the
    wall faces that have to go (patch face_clear, vertical only)."""
    Fk = Frame(KAM_O, KAM_U)
    Fy = Frame(YUK_O, YUK_U)
    tx, ty = Fy.xy(0.0, Y_A1)
    r = lambda pts: [[round(x, 2), round(y, 2)] for x, y in pts]
    return [r([Fk.xy(-9.3, -1.6), Fk.xy(9.3, -1.6), Fk.xy(9.3, 1.6), Fk.xy(-9.3, 1.6)]),
            r([Fy.xy(-3.6, kemeralti_back(-3.6) - 1.5), Fy.xy(3.6, kemeralti_back(3.6) - 1.5),
               Fy.xy(3.6, kemeralti_back(3.6) + 1.5), Fy.xy(-3.6, kemeralti_back(-3.6) + 1.5)]),
            r([(tx - 3.6, Y_TOP_N - 3.0), (tx + 3.6, Y_TOP_N - 3.0), (tx + 3.6, Y_TOP_N + 0.6), (tx - 3.6, Y_TOP_N + 0.6)])]
