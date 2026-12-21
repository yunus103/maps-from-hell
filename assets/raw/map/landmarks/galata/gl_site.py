# Galata Kulesi Meydanı for build_galata.py: the square's paving rings, the bronze info board and two floodlight
# masts (ref 04), and the viewing terrace that replaces four kit houses on the ring's south side (bld_clear): a deck
# level with the square behind a planted parapet the car cannot cross, a café kiosk and a souvenir kiosk with readable
# signs, café tables under parasols, a balustrade over Karaköy and the high rubble retaining wall under it (refs 01 /
# 03: the tower stands above a tall stone wall when seen from below).
import math

import gl_atlas as GA
from gl_geo import B, box3, closed_prism, h01, mul, norm2, open_prism

CX, CY = -1043.0, -667.0
ZS = 21.15                  # the square and the ring's sidewalks

# kit houses 1793-1796 (L01745-L01748) on the ring's south side go; their neighbours 1792 and 1797 (and 1798, which
# holds the P_58 door) stay.
BLD_CLEAR = [[-1037.5, -698.2], [-1044.0, -697.2], [-1057.6, -695.6], [-1058.6, -700.6], [-1044.0, -704.6], [-1037.0, -705.2]]


def BLD_CLEAR_ALL():
    return [BLD_CLEAR]


def poly_circle(cx, cy, r, n=16):
    return [[round(cx + r * math.sin(2 * math.pi * i / n), 2), round(cy + r * math.cos(2 * math.pi * i / n), 2)] for i in range(n)]


def oriented_rect(a, b, half_w, ext):
    L = math.dist(a, b)
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (u[1], -u[0])
    p0 = (a[0] - u[0] * ext, a[1] - u[1] * ext)
    p1 = (b[0] + u[0] * ext, b[1] + u[1] * ext)
    return [[round(p[0] + n[0] * s, 2), round(p[1] + n[1] * s, 2)] for p, s in ((p0, -half_w), (p1, -half_w), (p1, half_w), (p0, half_w))]


# the old tower and stair pieces (karakoy/landmarks_karakoy.py): their collision and far faces go with them
COL_CLEAR = [poly_circle(CX, CY, 10.5),
             oriented_rect((-1080.0, -757.0), (-1086.0, -733.0), 6.0, 3.0),
             oriented_rect((-992.0, -782.0), (-1012.0, -712.0), 6.0, 3.0)]
FAR_CLEAR = [poly_circle(CX, CY, 10.5)]


def P(az, r, z=ZS):
    a = math.radians(az)
    return (CX + r * math.sin(a), CY + r * math.cos(a), z)


def radial(az):
    a = math.radians(az)
    return (math.sin(a), math.cos(a))


# ---------------------------------------------------------------- square
def paving(b):
    """Concentric bands of light and dark stone round the plinth, 3 cm proud of the square."""
    z = ZS + 0.03
    zr = (20.0, 22.0)
    bands = [(8.25, 8.9, "stone", (0.78, 0.74, 0.7)), (8.9, 12.6, "stone_light", (1.0, 0.97, 0.92)),
             (12.6, 13.0, "stone", (0.8, 0.76, 0.72)), (13.0, 14.1, "stone_light", (0.95, 0.92, 0.88))]
    n = 48
    for r0, r1, sw, c in bands:
        for i in range(n):
            a0, a1 = 360.0 * i / n, 360.0 * (i + 1) / n
            k = 0.94 + 0.08 * h01(i, int(r0 * 10))
            b.face([P(a0, r0, z), P(a0, r1, z), P(a1, r1, z), P(a1, r0, z)], sw, (0, 0, 1), zr, mul(c, k))
        for a in (0.0,):   # outer skirt down to the square
            pass
    for i in range(n):     # outer edge skirt so the 3 cm lip is not see-through at grazing angles
        a0, a1 = 360.0 * i / n, 360.0 * (i + 1) / n
        b.face([P(a0, 14.1, ZS - 0.02), P(a1, 14.1, ZS - 0.02), P(a1, 14.1, z), P(a0, 14.1, z)], "stone", (radial((a0 + a1) / 2) + (0.0,)), zr,
               (0.7, 0.66, 0.62))


def info_board(b, C):
    """Bronze-framed stand with the tower's name (atlas 'stele'), north-west of the door, outside the crowd sector."""
    az, r = 268.0, 10.6
    x, y, _ = P(az, r)
    u = norm2((math.cos(math.radians(az)), -math.sin(math.radians(az))))   # tangent: the board faces the tower's west
    nrm = radial(az)
    zr = (ZS, ZS + 2.5)
    box3(b, (x, y), u, 0.62, 0.09, ZS, ZS + 2.15, "wood_dark", zr, (0.75, 0.55, 0.38), skip_bottom=True)
    box3(b, (x, y), u, 0.7, 0.13, ZS + 2.15, ZS + 2.25, "metal", zr, (0.7, 0.55, 0.35))
    for side in (1, -1):
        cx, cy = x + nrm[0] * 0.095 * side, y + nrm[1] * 0.095 * side
        bl = (cx + u[0] * 0.55 * side, cy + u[1] * 0.55 * side, ZS + 0.55)
        br = (cx - u[0] * 0.55 * side, cy - u[1] * 0.55 * side, ZS + 0.55)
        b.quad_lm([bl, br, (br[0], br[1], ZS + 2.08), (bl[0], bl[1], ZS + 2.08)], GA.uv("stele"))
    C.box((x, y), u, 0.66, 0.14, ZS - 0.2, ZS + 1.6)


def floodlights(b, C):
    zr = (ZS, ZS + 7.0)
    for az in (330.0, 30.0):
        x, y, _ = P(az, 10.2)
        b.g.cyl(x, y, ZS, ZS + 0.35, 0.22, 8, "concrete", smooth_=False)
        b.g.cyl(x, y, ZS + 0.35, ZS + 6.6, 0.09, 8, "metal", r1=0.06)
        d = radial(az)
        hx, hy = x - d[0] * 0.25, y - d[1] * 0.25           # lamp head leaning towards the tower
        box3(b, (hx, hy), (d[0], d[1]), 0.32, 0.2, ZS + 6.45, ZS + 6.75, "metal", zr, (0.55, 0.55, 0.58), skip_bottom=False)
        b.face([(hx - d[0] * 0.3 - d[1] * 0.17, hy - d[1] * 0.3 + d[0] * 0.17, ZS + 6.44),
                (hx - d[0] * 0.3 + d[1] * 0.17, hy - d[1] * 0.3 - d[0] * 0.17, ZS + 6.44),
                (hx + d[0] * 0.3 + d[1] * 0.17, hy + d[1] * 0.3 - d[0] * 0.17, ZS + 6.44),
                (hx + d[0] * 0.3 - d[1] * 0.17, hy + d[1] * 0.3 + d[0] * 0.17, ZS + 6.44)], "glassLit", (0, 0, -1), zr, (1, 1, 1))
        C.box((x, y), (1.0, 0.0), 0.24, 0.24, ZS - 0.2, ZS + 4.0)


# ---------------------------------------------------------------- the south terrace
# deck outline: front along the sidewalk's back (r 29.6 from the tower) between houses 1792 and 1797, sides along
# their walls, back 6.5-7.5 m out where the hill drops away.
FRONT_AZ0, FRONT_AZ1, R_FRONT = 163.0, 206.5, 29.65
DECK_BACK = [(-1059.6, -700.1), (-1048.0, -704.9), (-1037.6, -706.0), (-1035.8, -703.35), (-1034.1, -699.65)]   # west -> east

Z_FOOT = 3.0                 # the courtyard under the wall
# the deck stands 2 m above the square: city_courtyards has a garden wall with a hedge top (20.5-23.05) along the
# back of the sidewalk where the houses stood; the deck's own front wall stands just in front of it and hides it
ZD = 23.15


def densify(pts, step):
    out = [pts[0]]
    for a, c in zip(pts, pts[1:]):
        n = max(1, math.ceil(math.dist(a, c) / step))
        out += [lerp2(a, c, k / n) for k in range(1, n + 1)]
    return out


def deck_lines():
    """(front, back), both east -> west with the same count: the deck is strips between them."""
    back = densify(list(reversed(DECK_BACK)), 2.6)
    n = len(back)
    arc = [P(FRONT_AZ0 + (FRONT_AZ1 - FRONT_AZ0) * i / 24, R_FRONT)[:2] for i in range(25)]
    return resample(arc, n), back


def deck_outline():
    front, back = deck_lines()
    return front + back[::-1]


def rubble_col(i, j):
    v = 0.8 + 0.18 * h01(i, j, 5)
    t = h01(i, j, 6)
    return mul((1.04, 1.0, 0.92) if t > 0.4 else (0.94, 0.95, 1.0), v)


def deck(b, C):
    zr = (Z_FOOT, ZD + 1.0)
    out = deck_outline()
    # deck surface: strips of pale paving between the front arc and the back line
    front, back = deck_lines()
    for i in range(len(front) - 1):
        ta, tb = STAIR_D / math.dist(front[i], back[i]), STAIR_D / math.dist(front[i + 1], back[i + 1])
        for k in range(3):
            if k == 0 and i in NOTCH:
                continue
            t0a, t1a = (0.0, ta) if k == 0 else (ta + (1 - ta) * (k - 1) / 2, ta + (1 - ta) * k / 2)
            t0b, t1b = (0.0, tb) if k == 0 else (tb + (1 - tb) * (k - 1) / 2, tb + (1 - tb) * k / 2)
            q = [lerp2(front[i], back[i], t0a), lerp2(front[i + 1], back[i + 1], t0b), lerp2(front[i + 1], back[i + 1], t1b),
                 lerp2(front[i], back[i], t1a)]
            c = (0.98, 0.95, 0.9) if (i + k) % 2 else (0.9, 0.87, 0.82)
            b.face([(x, y, ZD + 0.02) for x, y in q], "stone_light", (0, 0, 1), zr, c)
    # retaining wall under the back edge and the open east side, with a coping and two buttresses
    wall_line = [front[0]] + back           # east side (behind house 1792's shallow lot) + back, east -> west
    for i in range(len(wall_line) - 1):
        a, c = wall_line[i], wall_line[i + 1]
        L = math.dist(a, c)
        if L < 0.05:
            continue
        rows = 7
        for j in range(rows):
            z0 = Z_FOOT - 0.5 + (ZD - Z_FOOT + 0.5) * j / rows
            z1 = Z_FOOT - 0.5 + (ZD - Z_FOOT + 0.5) * (j + 1) / rows
            col = rubble_col(i, j)
            b.face([(a[0], a[1], z0), (c[0], c[1], z0), (c[0], c[1], z1), (a[0], a[1], z1)], "stone",
                   outward(a, c, out), zr, [mul(col, 0.9), mul(col, 0.9), col, col])
        nrm = outward(a, c, out)
        # coping 0.12 proud
        a2 = (a[0] + nrm[0] * 0.12, a[1] + nrm[1] * 0.12)
        c2 = (c[0] + nrm[0] * 0.12, c[1] + nrm[1] * 0.12)
        b.face([(a2[0], a2[1], ZD - 0.25), (c2[0], c2[1], ZD - 0.25), (c2[0], c2[1], ZD + 0.02), (a2[0], a2[1], ZD + 0.02)],
               "stone_light", nrm, zr, (0.95, 0.92, 0.86))
        b.face([(a2[0], a2[1], ZD - 0.25), (a[0], a[1], ZD - 0.25), (c[0], c[1], ZD - 0.25), (c2[0], c2[1], ZD - 0.25)],
               "stone", (0, 0, -1), zr, (0.6, 0.58, 0.55))
    for t in (0.3, 0.75):                    # buttresses on the long back stretch
        a, c = DECK_BACK[0], DECK_BACK[2]   # the long back stretch
        p = lerp2(a, c, t)
        nrm = outward(a, c, out)
        u = norm2((c[0] - a[0], c[1] - a[1]))
        ring0 = [(p[0] - u[0] * 0.8, p[1] - u[1] * 0.8, Z_FOOT - 0.5), (p[0] + u[0] * 0.8, p[1] + u[1] * 0.8, Z_FOOT - 0.5),
                 (p[0] + u[0] * 0.8 + nrm[0] * 1.6, p[1] + u[1] * 0.8 + nrm[1] * 1.6, Z_FOOT - 0.5),
                 (p[0] - u[0] * 0.8 + nrm[0] * 1.6, p[1] - u[1] * 0.8 + nrm[1] * 1.6, Z_FOOT - 0.5)]
        ring1 = [(x - nrm[0] * 0.0, y, z) for x, y, z in ring0]
        ring1 = [(ring0[0][0], ring0[0][1], ZD - 1.2), (ring0[1][0], ring0[1][1], ZD - 1.2),
                 (p[0] + u[0] * 0.8 + nrm[0] * 0.2, p[1] + u[1] * 0.8 + nrm[1] * 0.2, ZD - 1.2),
                 (p[0] - u[0] * 0.8 + nrm[0] * 0.2, p[1] - u[1] * 0.8 + nrm[1] * 0.2, ZD - 1.2)]
        open_prism(b, ring0, ring1, "stone", zr, (0.86, 0.82, 0.76), top=True)
    return front, back


NOTCH = (6, 7)       # front segments (east -> west, ~3.1 deg each) where the stair cuts into the deck
STAIR_D = 3.9        # the stair's run into the deck; the deck's first paving band has this depth everywhere


def stair_clear_poly():
    """city_courtyards' garden wall + hedge (20.5-23.05, r ~30.4) runs across the stair notch. Its faces are ~3.5 m
    long and go by their centre, so the band takes the two that cross the notch whole (the rest of them is hidden
    behind the deck's front wall anyway)."""
    arc = [P(179.0 + 11.5 * k / 6, 29.8)[:2] for k in range(7)]
    arc += [P(190.5 - 11.5 * k / 6, 31.3)[:2] for k in range(7)]
    return [[round(x, 2), round(y, 2)] for x, y in arc]


def terrace_stair(b, C, front, back):
    """12 steps from the ring sidewalk up into the deck through a notch in the front wall, iron handrails, three
    bollards across the mouth (the car stays on the sidewalk: one collision bar)."""
    zr = (ZS, ZD + 1.2)
    j0, j1 = NOTCH[0], NOTCH[-1] + 1
    L = {j: lerp2(front[j], back[j], STAIR_D / math.dist(front[j], back[j])) for j in range(j0, j1 + 1)}
    n = 12
    rise = (ZD - ZS) / n
    pt = lambda j, d: lerp2(front[j], L[j], d)
    for k in range(n):
        d0, d1 = k / n, (k + 1) / n
        z0, z1 = ZS - 0.05 + k * rise + (0.05 if k else 0.0), ZS + 0.02 + (k + 1) * rise
        for j in range(j0, j1):
            a0, c0, a1, c1 = pt(j, d0), pt(j + 1, d0), pt(j, d1), pt(j + 1, d1)
            tc = (0.97, 0.95, 0.9) if k % 2 else (0.92, 0.9, 0.85)
            b.face([(a0[0], a0[1], z1), (c0[0], c0[1], z1), (c1[0], c1[1], z1), (a1[0], a1[1], z1)], "stone_light",
                   (0, 0, 1), zr, tc)
            m = lerp2(a0, c0, 0.5)
            b.face([(a0[0], a0[1], z0), (c0[0], c0[1], z0), (c0[0], c0[1], z1), (a0[0], a0[1], z1)], "stone",
                   (m[0] - L[j][0], m[1] - L[j][1], 0.0), zr, (0.72, 0.68, 0.62))
        # notch side walls, stepped, up to the deck
        for j, sgn in ((j0, 1), (j1, -1)):
            p0, p1 = pt(j, d0), pt(j, d1)
            inward = lerp2(front[j0 + 1] if sgn > 0 else front[j1 - 1], front[j], 0.0)
            nrm = (inward[0] - p0[0], inward[1] - p0[1], 0.0)
            b.face([(p0[0], p0[1], z1), (p1[0], p1[1], z1), (p1[0], p1[1], ZD + 0.02), (p0[0], p0[1], ZD + 0.02)], "stone",
                   nrm, zr, mul((1.0, 0.96, 0.9), 0.8))
    # iron handrails along both notch sides: posts and a sloped bar
    for j, sgn in ((j0, 1), (j1, -1)):
        side = norm2((front[j0 + 1][0] - front[j][0], front[j0 + 1][1] - front[j][1]) if sgn > 0 else
                     (front[j1 - 1][0] - front[j][0], front[j1 - 1][1] - front[j][1]))
        off = lambda p: (p[0] + side[0] * 0.12, p[1] + side[1] * 0.12)
        ends = []
        for d in (0.08, 0.5, 0.95):
            p = off(pt(j, d))
            zb = ZS + 0.02 + max(1, math.ceil(d * n)) * rise
            box3(b, p, (1.0, 0.0), 0.03, 0.03, zb, zb + 0.95, "black", zr, (1.0, 1.0, 1.0))
            ends.append((p, zb + 0.95))
        (pa, za), (pc, zc) = ends[0], ends[-1]
        sq = lambda p, z: [(p[0] - 0.03, p[1] - 0.03, z - 0.04), (p[0] + 0.03, p[1] - 0.03, z - 0.04),
                           (p[0] + 0.03, p[1] + 0.03, z), (p[0] - 0.03, p[1] + 0.03, z)]
        closed_prism(b, sq(pa, za), sq(pc, zc), "black", zr, (1.0, 1.0, 1.0))
    # bollards across the mouth + the collision bar
    for t in (0.15, 0.5, 0.85):
        p = lerp2(front[j0], front[j1], t)
        p = (p[0] - (L[j0][0] - front[j0][0]) * 0.03, p[1] - (L[j0][1] - front[j0][1]) * 0.03)
        b.g.cyl(p[0], p[1], ZS, ZS + 0.85, 0.11, 8, "black", smooth_=False)
        b.g.sphere((p[0], p[1], ZS + 0.88), 0.12, 8, 4, "black")
    u = norm2((front[j1][0] - front[j0][0], front[j1][1] - front[j0][1]))
    C.box(lerp2(front[j0], front[j1], 0.5), u, math.dist(front[j0], front[j1]) / 2 + 0.1, 0.25, ZS - 0.3, ZS + 1.0)


def outward(a, c, outline):
    u = norm2((c[0] - a[0], c[1] - a[1]))
    n = (u[1], -u[0])
    cx = sum(p[0] for p in outline) / len(outline)
    cy = sum(p[1] for p in outline) / len(outline)
    m = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
    if (m[0] - cx) * n[0] + (m[1] - cy) * n[1] < 0:
        n = (-n[0], -n[1])
    return (n[0], n[1], 0.0)


def lerp2(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def resample(pts, n):
    d = [0.0]
    for a, b in zip(pts, pts[1:]):
        d.append(d[-1] + math.dist(a, b))
    out = []
    for i in range(n):
        s = d[-1] * i / (n - 1)
        k = max(j for j in range(len(d) - 1) if d[j] <= s + 1e-9) if s < d[-1] else len(d) - 2
        t = (s - d[k]) / max(1e-9, d[k + 1] - d[k])
        out.append(lerp2(pts[k], pts[k + 1], min(1.0, t)))
    return out


def parapet(b, C, front):
    """Planted parapet along the sidewalk's back: 0.55 m stone wall, planter boxes with flowers on it; one continuous
    collision wall 1.1 m high behind it (the car stops at a visible wall)."""
    zr = (ZS, ZD + 1.2)
    for i in range(len(front) - 1):
        a, c = front[i], front[i + 1]
        u = norm2((c[0] - a[0], c[1] - a[1]))
        m = lerp2(a, c, 0.5)
        L = math.dist(a, c)
        nrm = (-(CX - m[0]), -(CY - m[1]))
        n2 = norm2(nrm)
        if i in NOTCH:
            continue
        cc = (m[0] + n2[0] * 0.22, m[1] + n2[1] * 0.22)        # wall stands just inside the deck
        fa = (a[0] - n2[0] * 0.02, a[1] - n2[1] * 0.02)
        fc = (c[0] - n2[0] * 0.02, c[1] - n2[1] * 0.02)
        nb_ = 3
        for k in range(nb_):     # rusticated front wall from the square up to the deck
            z0 = ZS - 0.1 + (ZD - ZS + 0.1) * k / nb_
            z1 = ZS - 0.1 + (ZD - ZS + 0.1) * (k + 1) / nb_
            col = mul((1.0, 0.96, 0.9), 0.84 + 0.06 * k + 0.05 * h01(i, k, 9))
            b.face([(fa[0], fa[1], z0), (fc[0], fc[1], z0), (fc[0], fc[1], z1 - 0.06), (fa[0], fa[1], z1 - 0.06)], "stone",
                   (-n2[0], -n2[1], 0.0), zr, col)
            b.face([(fa[0], fa[1], z1 - 0.06), (fc[0], fc[1], z1 - 0.06), (fc[0], fc[1], z1), (fa[0], fa[1], z1)], "stone",
                   (-n2[0], -n2[1], 0.0), zr, mul(col, 0.7))
        box3(b, cc, u, L / 2 + 0.02, 0.2, ZD - 0.05, ZD + 0.5, "stone", zr, (0.92, 0.88, 0.82))
        box3(b, cc, u, L / 2 + 0.06, 0.25, ZD + 0.5, ZD + 0.58, "stone_light", zr, (1.0, 0.97, 0.92))
        # planter boxes: wooden trough + flower mound
        nb = max(1, int(L / 2.2))
        for k in range(nb):
            p = lerp2(a, c, (k + 0.5) / nb)
            pc = (p[0] + n2[0] * 0.22, p[1] + n2[1] * 0.22)
            box3(b, pc, u, 0.7, 0.18, ZD + 0.58, ZD + 0.86, "wood_mid", zr, (1.0, 0.9, 0.8))
            fl = ["flower_red", "flower_pink", "flower_yel", "flower_red"][(i + k) % 4]
            box3(b, pc, u, 0.64, 0.14, ZD + 0.86, ZD + 1.02, "plant", zr, (1.0, 1.0, 1.0))
            for f in range(3):
                q = lerp2((pc[0] - u[0] * 0.45, pc[1] - u[1] * 0.45), (pc[0] + u[0] * 0.45, pc[1] + u[1] * 0.45), f / 2)
                box3(b, q, u, 0.12, 0.1, ZD + 1.0, ZD + 1.12, fl, zr, (1.0, 1.0, 1.0))
        C.box(lerp2(m, cc, 0.5), u, L / 2 + 0.02, 0.3, ZS - 0.3, ZD + 0.6)


def balustrade(b, back):
    """Stone posts and an iron rail (atlas 'kam_rail', two-sided) along the deck's back edge."""
    zr = (ZD, ZD + 1.2)
    pts = back
    for i in range(len(pts) - 1):
        a, c = pts[i], pts[i + 1]
        L = math.dist(a, c)
        if L < 0.3:
            continue
        u = norm2((c[0] - a[0], c[1] - a[1]))
        nrm = (u[1], -u[0])
        # inset 0.25 m onto the deck
        cen = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        if math.dist((cen[0] + nrm[0], cen[1] + nrm[1]), (CX, CY)) > math.dist(cen, (CX, CY)):
            nrm = (-nrm[0], -nrm[1])
        a1 = (a[0] + nrm[0] * 0.25, a[1] + nrm[1] * 0.25)
        c1 = (c[0] + nrm[0] * 0.25, c[1] + nrm[1] * 0.25)
        box3(b, a1, u, 0.14, 0.14, ZD, ZD + 1.05, "stone_light", zr, (1.0, 0.97, 0.92))
        b.quad_lm([(a1[0], a1[1], ZD + 0.05), (c1[0], c1[1], ZD + 0.05), (c1[0], c1[1], ZD + 0.98), (a1[0], a1[1], ZD + 0.98)],
                  GA.uv("kam_rail"), two_sided=True)
        box3(b, lerp2(a1, c1, 0.5), u, L / 2, 0.05, ZD + 0.98, ZD + 1.04, "metal", zr, (0.4, 0.4, 0.42))
    e = pts[-1]
    box3(b, e, (1.0, 0.0), 0.14, 0.14, ZD, ZD + 1.05, "stone_light", zr, (1.0, 0.97, 0.92))


def awning(b, o, u, w, depth, z_top, drop, cols):
    """Striped fabric awning sloping out from a wall: o = centre of the top edge, u along the wall, out = normal."""
    nrm = (-u[1], u[0])
    n = 8
    for k in range(n):
        s0, s1 = -w / 2 + w * k / n, -w / 2 + w * (k + 1) / n
        p = [(o[0] + u[0] * s0, o[1] + u[1] * s0, z_top), (o[0] + u[0] * s1, o[1] + u[1] * s1, z_top),
             (o[0] + u[0] * s1 + nrm[0] * depth, o[1] + u[1] * s1 + nrm[1] * depth, z_top - drop),
             (o[0] + u[0] * s0 + nrm[0] * depth, o[1] + u[1] * s0 + nrm[1] * depth, z_top - drop)]
        c = cols[k % 2]
        b.face(p, "awn_white", (nrm[0], nrm[1], 1.0), None, c)
        b.face(p[::-1], "awn_white", (-nrm[0], -nrm[1], -1.0), None, mul(c, 0.75))
        # valance
        v0, v1 = p[3], p[2]
        b.face([(v0[0], v0[1], v0[2] - 0.25), (v1[0], v1[1], v1[2] - 0.25), v1, v0], "awn_white", (nrm[0], nrm[1], 0.0), None, c)


def kiosk(b, centre, u, w, d, h, body_sw, body_col, sign_key, disp=None):
    """Small kiosk facing +nrm (left of u): body, flat roof slab, service window / display, awning and a sign board."""
    zr = (ZD, ZD + h + 0.6)
    nrm = (-u[1], u[0])
    box3(b, centre, u, w / 2, d / 2, ZD, ZD + h, body_sw, zr, body_col)
    box3(b, centre, u, w / 2 + 0.25, d / 2 + 0.3, ZD + h, ZD + h + 0.18, "trim", zr, (1.0, 1.0, 1.0))
    fx, fy = centre[0] + nrm[0] * (d / 2 + 0.01), centre[1] + nrm[1] * (d / 2 + 0.01)
    # window / display (atlas) on the front
    wl = (fx + u[0] * (w / 2 - 0.3), fy + u[1] * (w / 2 - 0.3))     # quads face nrm: bl on the +u side
    wr = (fx - u[0] * (w / 2 - 0.3), fy - u[1] * (w / 2 - 0.3))
    if disp:
        b.quad_lm([(wl[0], wl[1], ZD + 0.9), (wr[0], wr[1], ZD + 0.9), (wr[0], wr[1], ZD + h - 0.7), (wl[0], wl[1], ZD + h - 0.7)],
                  GA.uv(disp))
    else:
        b.face([(wl[0], wl[1], ZD + 0.95), (wr[0], wr[1], ZD + 0.95), (wr[0], wr[1], ZD + h - 0.7), (wl[0], wl[1], ZD + h - 0.7)],
               "glassLit", (nrm[0], nrm[1], 0), zr, (1, 1, 1))
    # counter
    cc = (centre[0] + nrm[0] * (d / 2 + 0.2), centre[1] + nrm[1] * (d / 2 + 0.2))
    box3(b, cc, u, w / 2 - 0.2, 0.2, ZD + 0.85, ZD + 0.95, "wood_mid", zr, (1, 1, 1))
    awning(b, (fx, fy), u, w - 0.1, 1.1, ZD + h - 0.5, 0.45, [(0.95, 0.2, 0.18), (1.0, 1.0, 1.0)])
    # sign board on the roof edge
    sx, sy = fx + nrm[0] * 0.05, fy + nrm[1] * 0.05
    bl = (sx + u[0] * (w / 2 - 0.05), sy + u[1] * (w / 2 - 0.05), ZD + h - 0.48)
    br = (sx - u[0] * (w / 2 - 0.05), sy - u[1] * (w / 2 - 0.05), ZD + h - 0.48)
    hs = min(0.62, (w - 0.1) * 38 / 248)
    b.quad_lm([bl, br, (br[0], br[1], bl[2] + hs + 0.05), (bl[0], bl[1], bl[2] + hs + 0.05)], GA.sign_uv(sign_key))
    # the sign repeated over the back (seen from the hillside and Karaköy)
    bx, by = centre[0] - nrm[0] * (d / 2 + 0.01), centre[1] - nrm[1] * (d / 2 + 0.01)
    bl2 = (bx - u[0] * (w / 2 - 0.05), by - u[1] * (w / 2 - 0.05), ZD + h - 0.75)
    br2 = (bx + u[0] * (w / 2 - 0.05), by + u[1] * (w / 2 - 0.05), ZD + h - 0.75)
    b.quad_lm([bl2, br2, (br2[0], br2[1], bl2[2] + hs + 0.05), (bl2[0], bl2[1], bl2[2] + hs + 0.05)], GA.sign_uv(sign_key))


def table_set(b, c, k):
    zr = (ZD, ZD + 2.6)
    b.g.cyl(c[0], c[1], ZD, ZD + 0.72, 0.05, 6, "metal", smooth_=False)
    b.g.cyl(c[0], c[1], ZD + 0.72, ZD + 0.76, 0.45, 10, "white", smooth_=False)
    for s in range(2):
        a = k * 1.3 + s * math.pi
        p = (c[0] + math.cos(a) * 0.8, c[1] + math.sin(a) * 0.8)
        u = (math.cos(a + math.pi / 2), math.sin(a + math.pi / 2))
        box3(b, p, u, 0.22, 0.22, ZD + 0.42, ZD + 0.47, "wood_mid", zr, (1, 1, 1))
        q = (p[0] + math.cos(a) * 0.2, p[1] + math.sin(a) * 0.2)
        box3(b, q, u, 0.22, 0.03, ZD + 0.47, ZD + 0.9, "wood_mid", zr, (1, 1, 1))
        for lx in (-0.18, 0.18):
            for ly in (-0.18, 0.18):
                lp = (p[0] + u[0] * lx + math.cos(a) * ly, p[1] + u[1] * lx + math.sin(a) * ly)
                box3(b, lp, u, 0.02, 0.02, ZD, ZD + 0.42, "metal", zr, (1, 1, 1))
    # parasol: pole + 8-gore canopy in alternating colours
    b.g.cyl(c[0], c[1], ZD + 0.76, ZD + 2.35, 0.03, 6, "wood_light", smooth_=False)
    cols = [(0.92, 0.22, 0.2), (1.0, 1.0, 1.0)] if k % 2 == 0 else [(0.2, 0.55, 0.45), (1.0, 0.96, 0.85)]
    n = 8
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0 = (c[0] + 1.25 * math.cos(a0), c[1] + 1.25 * math.sin(a0), ZD + 2.0)
        p1 = (c[0] + 1.25 * math.cos(a1), c[1] + 1.25 * math.sin(a1), ZD + 2.0)
        top = (c[0], c[1], ZD + 2.45)
        b.face([p0, p1, top], "awn_white", (math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 1.0), None, cols[i % 2])
        b.face([p1, p0, top], "awn_white", (0, 0, -1), None, mul(cols[i % 2], 0.7))


def terrace(b, C):
    front, back = deck(b, C)
    parapet(b, C, front)
    terrace_stair(b, C, front, back)
    balustrade(b, back)
    # kiosks: café on the east end, souvenirs on the west end, both facing the tower across the deck
    def facing(az, r):
        rx, ry = radial(az)
        return P(az, r)[:2], (-ry, rx)
    ce, ue = facing(171.5, 34.2)
    kiosk(b, ce, ue, 3.2, 2.2, 2.9, "orange", (1.0, 0.92, 0.85), "kahve")
    cw, uw = facing(200.5, 33.6)
    kiosk(b, cw, uw, 2.8, 2.0, 2.7, "teal_dark", (1.0, 1.0, 1.0), "hediyelik", disp="disp2")
    for k, az in enumerate((177.5, 192.5)):     # either side of the stair head
        table_set(b, P(az, 35.0)[:2], k)
    # two lamps at the balustrade corners
    for p in ((-1038.6, -704.6), (-1057.9, -700.0)):
        b.g.cyl(p[0], p[1], ZD, ZD + 3.6, 0.07, 6, "black", smooth_=False)
        b.g.sphere((p[0], p[1], ZD + 3.75), 0.22, 8, 5, "glassLit3")


def build(C):
    sq = B()
    paving(sq)
    info_board(sq, C)
    floodlights(sq, C)
    te = B()
    terrace(te, C)
    return [("lmx_galata_meydani", sq.g), ("lmx_galata_meydani_teras", te.g)]
