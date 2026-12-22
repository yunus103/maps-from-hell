# Yüksek Kaldırım for build_galata.py (Kamondo Merdivenleri: gl_kamondo.py): the steep street from Kemeraltı up to
# Lüleci Hendek after refs/yuksek_kaldirim/01: flights of long pale steps with landings on the west side, a cobbled ramp
# beside them, ball-top bollards on the kerb between, tall narrow houses with instrument shops shoulder to shoulder on
# both sides. The first houses turn a second shop front to Kemeraltı; an arch with the street's name stands at the foot.
import math

import gl_atlas as GA
import gl_dress
from gl_geo import B, closed_prism, h01, mul, norm2, open_prism, point_in_poly, sphere
from gl_houses import BODY, FH, RUBBLE, SHUTTERS, House, bay, blade, body, flat_roof, flat_window, hip_roof, kit_on, lm_quad, shopfront, tower_cap, window_grid
from gl_kit import Face, masonry, plaster, tiled, wall, window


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


# ================================================================ Yüksek Kaldırım
YUK_O = (-992.0, -782.0)
YUK_U = (-0.27472, 0.96152)
YUK_SPOT = (-1002.0, -747.0)
YZ0, YZ1 = 1.4, 20.0
Y_A0 = 7.6                  # first step (the forecourt before it meets Kemeraltı's oblique sidewalk)
Y_A1 = 72.8                 # top landing starts (then runs due north to Lüleci Hendek)
Y_TOP_N = -703.7            # Lüleci Hendek's south sidewalk back at x -1012
NLOT = 12                   # house lots per side; one flight of steps and one landing each
NRISE = 9                   # steps per flight
LAND = 0.62                 # half a landing: it lies across the lot boundary
HW = 3.25                   # half width between the house fronts
KERB = (-0.35, -0.05)       # stone kerb between the steps (west) and the ramp (east)
HOUSES = []                 # footprints of the shop houses built (gl_hill keeps clear of them)
SHOPS = ["davul", "gitar", "saz_evi", "plak", "ney", "akustik", "hediyelik", "kahve"]
DISPLAY = {"davul": "disp1", "plak": "disp1", "ney": "disp1", "hediyelik": "disp2", "kahve": "disp2"}      # the others show disp0
KIT_BLADES = ["K_blade_terzi", "K_blade_cay_ocagi", "K_blade_kirtasiye", "K_blade_kuafor", "K_blade_lokanta"]


def luleci(x):
    """Height of Lüleci Hendek's south sidewalk at x (it climbs to the west)."""
    return 19.97 - 0.0675 * (x + 1012.0)


def ywalk(a):
    """Walking height along the axis."""
    return YZ0 + (YZ1 - YZ0) * min(1.0, max(0.0, (a - Y_A0) / (Y_A1 - Y_A0)))


def kemeralti_back(la):
    """al of Kemeraltı's west sidewalk back at lateral la (the street meets the stair line at an angle)."""
    return 5.33 + 0.845 * (la - 1.0)


def forecourt(s, v):
    """Paving height at the foot: a plane just over the courtyard ground there, running down to Kemeraltı's sidewalk."""
    return 1.132 - 0.0138 * s + 0.0251 * v + 0.05 * min(1.0, max(0.1, v - kemeralti_back(s)))


def blocked(F, s0, s1, a0, a1):
    polys = [pts for _, pts in gl_dress.BUILDINGS.values()]
    lo, hi = min(s0, s1) - 0.15, max(s0, s1) + 0.15
    if any(lo < l < hi and a0 - 0.15 < a < a1 + 0.15 for p in polys for l, a in (F.local(*q) for q in p)):
        return True
    for i in range(int(abs(s1 - s0) / 0.5) + 2):
        for j in range(int((a1 - a0) / 0.5) + 2):
            ss = s0 + (s1 - s0) * min(1.0, i * 0.5 / max(1e-6, abs(s1 - s0)))
            aa = a0 + (a1 - a0) * min(1.0, j * 0.5 / (a1 - a0))
            x, y = F.xy(ss, aa)
            if aa < kemeralti_back(ss) + 0.5 or y > Y_TOP_N - 0.5 or any(point_in_poly((x, y), p) for p in polys):
                return True
    return False


def lots(F):
    """The house lots: dicts with side, a0, a1, depth (0 = no room), shop floor, storeys, wall top."""
    out = []
    L = (Y_A1 - Y_A0) / NLOT
    for side in (-1, 1):
        for c in range(NLOT):
            a0, a1 = Y_A0 + c * L, Y_A0 + (c + 1) * L
            depth = next((d for d in (8.0, 7.0, 6.0, 5.0, 4.2, 3.4, 2.6)
                          if not blocked(F, side * (HW + 0.05), side * (HW + d), a0 + 0.05, a1 - 0.05)), 0.0)
            k = (c * 5 + (0 if side < 0 else 7)) % 12
            zf = ywalk(a1) + 0.03 if side < 0 else ywalk(a1 - 0.85) + 0.05      # west: doors open on the landings
            ups = 2 + int(h01(c, side, 33) * 2.4) + (1 if c < 3 else 0)
            if depth:
                cap = tower_cap([F.xy(side * HW, a0), F.xy(side * HW, a1), F.xy(side * (HW + depth), a0), F.xy(side * (HW + depth), a1)])
                while ups > 1 and zf + 3.05 + ups * FH + 0.9 > cap:
                    ups -= 1
            flat = (c + (side > 0)) % 3 == 1
            out.append(dict(side=side, c=c, a0=a0, a1=a1, depth=depth, k=k, zf=zf, ups=ups, flat=flat,
                            zt=zf + 3.05 + ups * FH + 0.3 if depth else 0.0))
    return out


def shop_house(b, F, h, below, above, first):
    """One lot: rubble plinth following the slope, timber shop front, plastered upper floors with recessed windows or a
    bay, windows on the gables above the neighbours. first = its downhill gable stands free on Kemeraltı."""
    side, a0, a1, depth, k, zf, zt, ups, flat = (h[x] for x in ("side", "a0", "a1", "depth", "k", "zf", "zt", "ups", "flat"))
    w = a1 - a0
    u = F.u if side < 0 else (-F.u[0], -F.u[1])
    H = House(F.xy(side * HW, a0 if side < 0 else a1), u, w, depth)
    HOUSES.append(H)
    up_l = (lambda l0, l1: (l0, l1)) if side < 0 else (lambda l0, l1: (w - l1, w - l0))    # l counted uphill -> along the front
    zlo = ywalk(a0)
    low = H.left if side < 0 else H.right
    high = H.right if side < 0 else H.left
    zb = min(zlo - 2.5, 1.0) if first else zlo - 2.5
    body(b, H, zb, zf - 0.02, zt, k, flat, skip=("front",) + ((("left",) if side < 0 else ("right",)) if first else ()))
    fr = H.front
    masonry(b, fr, *RUBBLE, off=(0.0, zf))(0, w, zlo - 0.1, zf)
    shop = SHOPS[(h["c"] + (0 if side < 0 else 3)) % len(SHOPS)]
    ztop = shopfront(b, fr, 0.0, w, zf, up_l(w - 1.4, w - 0.42), shop, DISPLAY.get(shop, "disp0"), k)
    # upper floors
    sw, col = BODY[k]
    has_bay = (h["c"] + (side > 0)) % 3 == 0 and ups >= 2
    shut = SHUTTERS[k % len(SHUTTERS)]
    holes = []
    for f in range(ups):
        z = ztop + FH * f + 0.85
        for i in range(2):
            if has_bay and f < ups - 1:
                continue
            c = w * (0.27 + 0.46 * i)
            if a0 > 34.0:                    # far up the street: seen small and from below
                flat_window(b, fr, c, z, 1.0, 1.55, shut)
            else:
                holes.append((c - 0.52, c + 0.52, z, z + 1.6))
    wall(b, fr, 0, w, ztop, zt + (0.55 if flat else 0.0), holes, plaster(b, fr, sw, None, col))
    for i, (l0, l1, z0, z1) in enumerate(holes):
        window(b, fr, l0, l1, z0, z1, hood=z0 < ztop + 2, shutters=shut, surround=0.1)
    if has_bay:
        bay(b, fr, w / 2, 2.9, ztop + 0.35, ztop + 0.2 + FH * (ups - 1), ups - 1)
    F_ = fr
    F_.box(b, -0.02, w + 0.02, ztop + 0.12, ztop + 0.24, 0.0, 0.1, "trim", None, (1, 1, 1))
    rows = [ztop + FH * f + 0.95 for f in range(ups)]
    window_grid(b, H.back, w, rows if first else rows[-2:], k)
    window_grid(b, high, depth, [z for z in rows if z > above + 0.3], k, pitch=3.0)
    if first:
        gable_front(b, low, depth, side, zb, max(forecourt(side * HW, a0), forecourt(side * (HW + depth), a0)) + 0.04, zt + (0.55 if flat else 0.0), k, rows)
    else:
        window_grid(b, low, depth, [z for z in rows if z > below + 0.3], k, pitch=3.0)
    if flat:
        flat_roof(b, H, zt, k)
    else:
        hip_roof(b, H, zt, k)
    # signs standing out over the street: the trade on ours, the kit's painted blades between them
    l, _ = up_l(w - 0.3, w)
    if h["c"] % 2 == 0:
        blade(b, fr, l + (0.0 if side < 0 else 0.3), ztop + 0.45, f"blade{(h['c'] // 2 + (side > 0)) % 2}")
    else:
        kit_on(b, fr, KIT_BLADES[(h["c"] // 2 + (2 if side > 0 else 0)) % len(KIT_BLADES)], l + (0.0 if side < 0 else 0.3), ztop + 0.4, 0.05)
    if h["c"] in (1, 4):
        kit_on(b, fr, "K_lamp_wall", up_l(0.35, 0.35)[0], ztop + 0.1)


def gable_front(b, G, depth, side, zb, zf0, ztop, k, rows):
    """The end wall on Kemeraltı: a shop at street level, recessed windows above it."""
    sw, col = BODY[k]
    z0 = zf0
    wsh = min(depth - 0.3, 5.0)
    l0, l1 = (depth - wsh, depth) if side < 0 else (0.0, wsh)
    zs = shopfront(b, G, l0, l1, z0, (l0 + 0.4, l0 + 1.4) if side < 0 else (l1 - 1.4, l1 - 0.4), "galata_muzik" if side < 0 else "akustik",
                   "disp0", 0 if side < 0 else 2)
    if depth - wsh > 0.05:
        a, c = (0.0, l0) if side < 0 else (l1, depth)
        plaster(b, G, sw, None, col)(a, c, zb, zs)
    n = max(1, round(depth / 2.6))
    holes = []
    for z in [r for r in rows if r > zs + 0.4] if rows[0] - zs > 0.4 else rows[1:]:
        for i in range(n):
            c = depth * (i + 0.5) / n if n > 1 else depth - 0.85
            holes.append((c - 0.52, c + 0.52, z, z + 1.6))
    wall(b, G, 0, depth, zs, ztop, holes, plaster(b, G, sw, None, col))
    for h in holes:
        window(b, G, *h, shutters=SHUTTERS[3] if n > 1 else None, surround=0.1)
    if n == 1:          # the narrow house: a tall painted board flat on the wall beside its windows
        w, h = 0.87, 4.2
        G.box(b, 0.12, 0.2 + w, zs + 0.52, zs + 0.68 + h, 0.0, 0.07, "wood_dark", None, (1, 1, 1))
        lm_quad(b, G, 0.16, 0.16 + w, zs + 0.6, zs + 0.6 + h, 0.1, GA.uv("blade1"))


def ball_bollard(b, x, y, z):
    b.g.cyl(x, y, z, z + 0.74, 0.1, 5, "black", caps=False, r1=0.07, smooth_=True)
    sphere(b, (x, y, z + 0.84), 0.13, 5, 3, "black", None, (1.0, 1.0, 1.0))


def terrace_wall(b, F, side, a0, a1):
    """Rubble wall with a coping and ivy where no house stands on the street."""
    s0, s1 = side * HW, side * (HW + 0.35)
    P0, P1 = F.xy(s0, a0), F.xy(s1, a0)
    foot = min(1.0, ywalk(a0) - 0.8)
    for o, nn in ((P0, -side), (P1, side)):
        G = Face(o, F.u, (F.n[0] * nn, F.n[1] * nn))
        tiled(b, lambda l, z, G=G: G.p(l, 0, z), [(0, foot), (a1 - a0, foot), (a1 - a0, ywalk(a1) + 0.8), (0, ywalk(a0) + 0.8)], RUBBLE[0], RUBBLE[1],
              G.n3, RUBBLE[2])
    lo, hi = sorted((side * (HW - 0.06), side * (HW + 0.41)))
    r0 = [F.p(lo, a0, ywalk(a0) + 0.8), F.p(hi, a0, ywalk(a0) + 0.8), F.p(hi, a0, ywalk(a0) + 0.94), F.p(lo, a0, ywalk(a0) + 0.94)]
    r1 = [F.p(lo, a1, ywalk(a1) + 0.8), F.p(hi, a1, ywalk(a1) + 0.8), F.p(hi, a1, ywalk(a1) + 0.94), F.p(lo, a1, ywalk(a1) + 0.94)]
    closed_prism(b, r0, r1, "stone_light", None, (0.98, 0.95, 0.9))
    e = Face(P0, (F.n[0] * side, F.n[1] * side), (-F.u[0], -F.u[1]))       # downhill end
    masonry(b, e, *RUBBLE)(0, 0.35, foot, ywalk(a0) + 0.8)
    G0 = Face(P0, F.u if side < 0 else (-F.u[0], -F.u[1]), (-F.n[0] * side, -F.n[1] * side))
    for i in range(int((a1 - a0) / 1.6)):
        a = 0.8 + 1.6 * i
        kit_on(b, G0, "K_ivy", -a * side, ywalk(a0 + a) + 0.75, 0.06, 1.0 + 0.3 * h01(i, side, 9))


def street(b, F):
    """Steps, kerb and ramp from Kemeraltı's forecourt to the top landing."""
    lot, rise = (Y_A1 - Y_A0) / NLOT, (YZ1 - YZ0) / (NLOT * NRISE)
    tr = (lot - 2 * LAND) / (NRISE - 1)
    zr = (0.0, 24.0)
    s0, s1 = -HW, KERB[0]
    pave = lambda v0, v1, z: tiled(b, lambda s, v: F.p(s, v, z), [(s0, v0), (s1, v0), (s1, v1), (s0, v1)], "paver", 2.0, (0, 0, 1), (0.95, 0.9, 0.84), off=(s0, v0))
    pave(Y_A0, Y_A0 + LAND, YZ0 + 0.01)
    for k in range(NLOT * NRISE):
        i = k % NRISE
        v0, z0, z1 = Y_A0 + lot * (k // NRISE) + LAND + i * tr, YZ0 + k * rise, YZ0 + (k + 1) * rise
        ze = z1 - 0.05
        lo, hi = (0.5, 0.47, 0.43), (0.76, 0.72, 0.67)       # each riser: shadow at its foot, a pale worn edge on top
        quad(b, F, [(s0, v0, z0), (s1, v0, z0), (s1, v0, ze), (s0, v0, ze)], "concrete", (0, -1, 0), zr, [lo, lo, hi, hi])
        quad(b, F, [(s0, v0, ze), (s1, v0, ze), (s1, v0, z1), (s0, v0, z1)], "stone_light", (0, -1, 0), zr, (1.04, 1.02, 0.98))
        if i == NRISE - 1:
            pave(v0, min(Y_A1, v0 + 2 * LAND), z1)
        else:
            c = 0.96 + 0.08 * h01(k, 3)
            quad(b, F, [(s0, v0, z1), (s1, v0, z1), (s1, v0 + tr, z1), (s0, v0 + tr, z1)], "concrete", (0, 0, 1), zr,
                 [(c * 1.02, c * 0.98, c * 0.92)] * 2 + [(c * 0.74, c * 0.7, c * 0.65)] * 2)
    top = lambda s, v, up: F.p(s, v, ywalk(v) + up)
    n = 6
    for i in range(n):
        v0, v1 = Y_A0 + (Y_A1 - Y_A0) * i / n, Y_A0 + (Y_A1 - Y_A0) * (i + 1) / n
        c = (1.0, 0.96, 0.9)
        b.face([top(KERB[0], v0, 0.25), top(KERB[1], v0, 0.25), top(KERB[1], v1, 0.25), top(KERB[0], v1, 0.25)], "stone_light", (0, 0, 1), zr, c)
        for s, sg in ((KERB[0], -1), (KERB[1], 1)):
            nn = F.dirw(sg, 0)
            b.face([top(s, v0, -0.25), top(s, v1, -0.25), top(s, v1, 0.25), top(s, v0, 0.25)], "stone_light", nn, zr, mul(c, 0.75))
    quad(b, F, [(KERB[0], Y_A0, YZ0), (KERB[1], Y_A0, YZ0), (KERB[1], Y_A0, YZ0 + 0.25), (KERB[0], Y_A0, YZ0 + 0.25)], "stone_light", (0, -1, 0),
         zr, (0.8, 0.77, 0.72))
    tiled(b, lambda s, v: top(s, v, 0.03), [(KERB[1], Y_A0 - 0.1), (HW, Y_A0 - 0.1), (HW, Y_A1), (KERB[1], Y_A1)], "cobble", 4.0, (0, 0, 1),
          (0.8, 0.77, 0.75), off=(KERB[1], Y_A0))
    for a in [Y_A0 + 1.2 + 3.0 * i for i in range(9)] + [Y_A0 + 31.2 + 6.0 * i for i in range(6)]:
        x, y = F.xy((KERB[0] + KERB[1]) / 2, a)
        ball_bollard(b, x, y, ywalk(a) + 0.24)


def gate(b, F):
    """Arch at the foot with the street's name, and a tall MÜZİK board on its corner mast that stands out over Kemeraltı's
    sidewalk: the drivers' only sight of the street before they are abreast of it."""
    v, zr, iron = Y_A0 - 0.15, (YZ0, YZ0 + 9.0), (1.0, 1.0, 1.0)
    for s, h in ((-3.08, 5.15), (3.08, 8.5)):
        lbox(b, F, s - 0.07, s + 0.07, v - 0.07, v + 0.07, YZ0 - 0.1, YZ0 + h, "green_dark", zr, iron)
        lbox(b, F, s - 0.14, s + 0.14, v - 0.14, v + 0.14, YZ0 - 0.1, YZ0 + 0.55, "green_dark", zr, iron)
    w = 5.7
    h = w * 38 / 248
    lbox(b, F, -3.01, 3.01, v - 0.05, v + 0.05, YZ0 + 3.9, YZ0 + 4.04 + h, "green_dark", zr, iron, bottom=True)
    lbox(b, F, -3.01, 3.01, v - 0.04, v + 0.04, YZ0 + 5.02, YZ0 + 5.1, "green_dark", zr, iron, bottom=True)
    for sg in (-1, 1):
        q = [F.p(sg * w / 2 * k, v + sg * 0.08, YZ0 + 3.97 + d) for k, d in ((1, 0), (-1, 0), (-1, h), (1, h))]
        b.quad_lm(q, GA.sign_uv("yuksek_plate"))
    o = F.xy(3.08, v)
    G = Face(o, norm2(F.dirw(0.764, 0.645)[:2]), norm2(F.dirw(0.645, -0.764)[:2]))      # u along Kemeraltı, n towards it
    blade(b, G, 0.0, YZ0 + 4.5, "blade0", h=3.9)


def build_yuksek(C):
    b = B()
    F = Frame(YUK_O, YUK_U)
    zr = (0.0, 24.0)
    # forecourt: the corner between Kemeraltı's sidewalk, the first houses and the first step
    kb = kemeralti_back
    P = lambda s, v: F.p(s, v, forecourt(s, v))
    for poly in ([(-HW, kb(-HW)), (HW, kb(HW)), (HW, Y_A0), (-HW, Y_A0)], [(-4.7, kb(-4.7)), (-HW, kb(-HW)), (-HW, Y_A0 + 0.1), (-10.6, Y_A0 + 0.1)],
                 [(HW, kb(HW)), (10.2, kb(10.2)), (HW, kb(10.2))], [(10.2, kb(10.2)), (11.25, kb(11.25)), (5.8, 20.3), (5.8, kb(10.2))]):
        tiled(b, P, poly, "paver", 2.0, (0, 0, 1), (0.95, 0.9, 0.84))
    street(b, F)
    gate(b, F)
    # top landing: between the two old corner houses from the last step to Lüleci Hendek's sidewalk, sloping with it
    e0, e1 = F.xy(-HW, Y_A1), F.xy(HW, Y_A1)
    wall_w, wall_e = (lambda y: -1016.42 + 0.045 * (y + 704.0)), (lambda y: -1008.1 - 0.203 * (y + 703.5))      # the houses' sides
    ym = -709.5
    def T(x, y):
        z = luleci(x)
        if y > ym:
            return (x, y, z - 0.02)
        ye = e0[1] + (e1[1] - e0[1]) * min(1.0, max(0.0, (x - e0[0]) / (e1[0] - e0[0])))
        return (x, y, lerp(z - 0.02, YZ1, min(1.0, (ym - y) / (ym - ye))))
    ws, es = wall_w(e0[1]), wall_e(e1[1])
    for poly in ([(wall_w(-704.0), -704.0), (wall_w(ym), ym), (wall_e(ym), ym), (wall_e(-703.45), -703.45)],
                 [(wall_w(ym), ym), (ws, e0[1]), e0, e1, (e1[0], ym)], [(e1[0], ym), e1, (es, e1[1]), (wall_e(ym), ym)]):
        tiled(b, T, poly, "paver", 2.0, (0, 0, 1), (0.95, 0.9, 0.84))
    for p, q in ((e0, (ws, e0[1])), ((es, e1[1]), e1)):       # parapets closing the drops beside the street's head
        G = Face(p, norm2((q[0] - p[0], q[1] - p[1])), (0.0, 1.0))
        l, z = math.dist(p, q), YZ1 + 0.95
        masonry(b, G, *RUBBLE)(0, l, YZ1 - 0.3, z)
        G2 = Face((q[0], q[1] - 0.35), (-G.u[0], -G.u[1]), (0.0, -1.0))
        masonry(b, G2, *RUBBLE)(0, l, 14.0, z)
        G2.quad(b, 0, l, 2.3, 14.0, 0.0, "stone", (0, 20), mul(RUBBLE[2], 0.9))
        x0, x1 = sorted((p[0], q[0]))
        c = [(x0, p[1] + 0.06), (x1, p[1] + 0.06), (x1, p[1] - 0.41), (x0, p[1] - 0.41)]
        closed_prism(b, [(*k, z) for k in c], [(*k, z + 0.13) for k in c], "stone_light", None, (0.98, 0.95, 0.9))

    L = lots(F)
    done = 0
    for side in (-1, 1):
        row = [h for h in L if h["side"] == side]
        for i, h in enumerate(row):
            if not h["depth"]:
                terrace_wall(b, F, side, h["a0"], h["a1"])
                continue
            below = row[i - 1]["zt"] if i and row[i - 1]["depth"] else 0.0
            above = row[i + 1]["zt"] if i + 1 < len(row) and row[i + 1]["depth"] else 0.0
            first = not any(r["depth"] for r in row[:i])
            shop_house(b, F, h, below, above, first)
            if first:       # the end house meets Kemeraltı's sidewalk: collision for its street end
                s0, s1 = sorted((side * HW, side * (HW + h["depth"])))
                C.prism([F.xy(s0, h["a0"]), F.xy(s1, h["a0"]), F.xy(s1, h["a0"] + 1.0), F.xy(s0, h["a0"] + 1.0)], YZ0 - 0.5, YZ0 + 4.0)
            done += 1
    print("YUKSEK houses", done, "of", len(L), [(h["side"], h["c"]) for h in L if not h["depth"]])

    # street lamps on cables between the houses (ref 01)
    for a, z in ((17.0, 8.6), (33.0, 13.4), (49.0, 18.0)):
        p, q = F.p(-HW, a, z), F.p(HW, a + 0.4, z + 0.3)
        m = F.p(0.2, a + 0.2, z - 0.35)
        for s, t in ((p, m), (m, q)):
            up = lambda r, d: (r[0], r[1], r[2] + d)
            for nn in ((F.u[0], F.u[1], 0.0), (-F.u[0], -F.u[1], 0.0)):
                b.face([up(s, 0), up(t, 0), up(t, 0.035), up(s, 0.035)], "wire", nn, None, (1, 1, 1))
        b.g.cyl(m[0], m[1], m[2] - 0.28, m[2], 0.42, 8, "metal", r1=0.08, smooth_=False)
        b.g.cyl(m[0], m[1], m[2] - 0.36, m[2] - 0.28, 0.2, 8, "glassLit3", smooth_=False)

    # bollards: along Kemeraltı's sidewalk back and across the top at Lüleci Hendek; collision bars behind them
    for k in range(5):
        s = -HW + 0.35 + (2 * HW - 0.7) * k / 4
        ball_bollard(b, *F.xy(s, kb(s) + 0.45), forecourt(s, kb(s) + 0.45) - 0.01)
    C.prism([F.xy(-HW - 0.3, kb(-HW - 0.3) + 0.3), F.xy(HW + 0.3, kb(HW + 0.3) + 0.3),
             F.xy(HW + 0.3, kb(HW + 0.3) + 0.6), F.xy(-HW - 0.3, kb(-HW - 0.3) + 0.6)], YZ0 - 0.4, YZ0 + 1.0)
    for k in range(6):
        x, y = -1016.0 + 1.54 * k, -704.65 + 0.1 * k
        ball_bollard(b, x, y, luleci(x) - 0.03)
    C.prism([(-1016.4, -704.8), (-1008.0, -704.3), (-1008.0, -704.0), (-1016.4, -704.5)], YZ1 - 0.6, YZ1 + 1.1)
    # street plate at the top, on a post beside the bollards
    x, y = -1015.2, -705.3
    z = luleci(x)
    b.g.cyl(x, y, z - 0.03, z + 2.7, 0.05, 6, "metal", smooth_=False)
    dw = 1.6
    hs = dw * 38 / 248
    b.quad_lm([(x + dw / 2, y + 0.06, z + 2.2), (x - dw / 2, y + 0.06, z + 2.2), (x - dw / 2, y + 0.06, z + 2.2 + hs), (x + dw / 2, y + 0.06, z + 2.2 + hs)],
              GA.sign_uv("yuksek_plate"), two_sided=True)
    return [("lmx_yuksek_kaldirim", b.g)]


def court_clear():
    """What city_courtyards has across the street's foot and top: the block edge's garden wall (walls only: the ground
    strips under it stay) and the flower beds behind it (every face; they are small)."""
    F = Frame(YUK_O, YUK_U)
    r = lambda pts: [[round(x, 2), round(y, 2)] for x, y in pts]
    kb = kemeralti_back
    return [(r([F.xy(-5.0, kb(-5.0) - 1.5), F.xy(12.3, kb(12.3) - 1.5), F.xy(12.3, kb(12.3) + 1.5), F.xy(-5.0, kb(-5.0) + 1.5)]), True),
            (r([(-1018.3, -706.0), (-1006.9, -706.0), (-1006.9, -703.1), (-1018.3, -703.1)]), True),
            (r([F.xy(3.8, kb(3.8) + 0.6), F.xy(12.6, kb(12.6) + 0.6), F.xy(12.6, kb(12.6) + 2.4), F.xy(3.8, kb(3.8) + 2.4)]), False),
            (r([(-1018.3, -705.7), (-1006.9, -705.7), (-1006.9, -704.3), (-1018.3, -704.3)]), False)]
