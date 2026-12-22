# Galata Kulesi Meydanı for build_galata.py: the square's paving rings, plane trees on the north and east side, the red
# büfe, the visitors' queue barrier, café tables on the ring's outer sidewalk, the vine garland over Büyük Hendek
# (refs 01, 02, 07), the bronze info board and two floodlight masts, and the viewing terrace that replaces four kit houses on the ring's south side (bld_clear): a deck
# level with the square behind a planted parapet the car cannot cross, a café kiosk and a souvenir kiosk with readable
# signs, café tables under parasols, a balustrade over Karaköy and the high rubble retaining wall under it (refs 01 /
# 03: the tower stands above a tall stone wall when seen from below).
import math

import gl_atlas as GA
from gl_geo import B, box3, closed_prism, h01, mul, norm2, open_prism, sphere
from gl_houses import AWN, RUBBLE, awning as street_awning, flat_window, lm_quad
from gl_kit import Face, cards, leaf, masonry, no_foot, stamp, tiled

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
        cx, cy = x + nrm[0] * 0.115 * side, y + nrm[1] * 0.115 * side
        bl = (cx + u[0] * 0.55 * side, cy + u[1] * 0.55 * side, ZS + 0.55)
        br = (cx - u[0] * 0.55 * side, cy - u[1] * 0.55 * side, ZS + 0.55)
        b.quad_lm([bl, br, (br[0], br[1], ZS + 2.08), (bl[0], bl[1], ZS + 2.08)], GA.uv("stele"))
    C.box((x, y), u, 0.66, 0.14, ZS - 0.2, ZS + 1.6)


def floodlights(b, C):
    zr = (ZS, ZS + 7.0)
    for az in (330.0, 46.0):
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


# The crowd stands south of the tower (azimuth 110-250) and Büyük Hendek looks in from 308: trees keep to the north and
# east side, everything else to the west. The gap at 61 opens the tower's foot to the kule cutscene.
TREES = ((3.0, 11.7, 1.5), (27.0, 11.9, 1.62), (89.0, 11.8, 1.45))


def plane_trees(b, C):
    zr = (ZS - 0.5, ZS + 1.0)
    for i, (az, r, sc) in enumerate(TREES):
        x, y, _ = P(az, r)
        ring = lambda rr, z: [(x + rr * math.cos(math.pi * k / 4 + 0.39), y + rr * math.sin(math.pi * k / 4 + 0.39), z) for k in range(8)]
        open_prism(b, ring(1.15, ZS), ring(1.15, ZS + 0.4), "stone_light", zr, (0.92, 0.88, 0.82), top=True)
        b.face(ring(0.92, ZS + 0.42), "wood_dark", (0, 0, 1), zr, (0.8, 0.75, 0.7))
        stamp(b, "K_tree", (x, y, ZS + 0.42), 1.3 * i, (sc, sc, sc * 1.05), (0.98, 1.0, 0.92), skip=(2,), keep=no_foot)
        C.box((x, y), (1.0, 0.0), 1.0, 1.0, ZS - 0.2, ZS + 2.5)


def bufe(b, C):
    """The red kiosk: counter window with a striped awning towards the ring road, its name on the fascia all round."""
    az, r = 292.0, 11.7
    x, y, _ = P(az, r)
    a = math.radians(az - 38.0)                     # turned a little to the south: seen from the ring and the hero street
    n = (math.sin(a), math.cos(a))
    u = (-n[1], n[0])
    w, d, h = 2.7, 2.0, 2.5
    o = (x - u[0] * w / 2 + n[0] * d / 2, y - u[1] * w / 2 + n[1] * d / 2)
    red, zr = (0.95, 0.85, 0.85), (ZS - 1, ZS + 4)
    c1 = (o[0] + u[0] * w, o[1] + u[1] * w)
    c2 = (c1[0] - n[0] * d, c1[1] - n[1] * d)
    c3 = (o[0] - n[0] * d, o[1] - n[1] * d)
    faces = ((Face(o, u, n), w), (Face(c1, (-n[0], -n[1]), u), d), (Face(c2, (-u[0], -u[1]), (-n[0], -n[1])), w),
             (Face(c3, n, (-u[0], -u[1])), d))
    z1 = ZS + h
    for i, (F, L) in enumerate(faces):
        F.quad(b, 0, L, ZS, z1, 0.0, "red", zr, red)
        F.box(b, -0.03, L + 0.03, ZS, ZS + 0.18, 0.0, 0.04, "metal", zr, (1, 1, 1), ends=False)
        F.box(b, -0.2, L + 0.2, z1, z1 + 0.62, 0.0, 0.2, "red", zr, red, top=False, ends=False)
        hs = 0.5
        ws = min(L, hs * 122 / 38)
        lm_quad(b, F, L / 2 - ws / 2, L / 2 + ws / 2, z1 + 0.06, z1 + 0.06 + hs, 0.23, GA.uv("bufe"))
        if i in (0, 1):
            F.quad(b, 0.22, L - 0.22, ZS + 0.98, z1 - 0.28, 0.02, "trim", zr, (1, 1, 1))
            lm_quad(b, F, 0.3, L - 0.3, ZS + 1.05, z1 - 0.35, 0.05, GA.uv("goods"))
            F.box(b, 0.15, L - 0.15, ZS + 0.88, ZS + 0.97, 0.0, 0.34, "trim", zr, (1, 1, 1))
            street_awning(b, F, 0.1, L - 0.1, z1 - 0.06, 0.95, AWN[0], 0.42)
        else:                                       # the back: staff door and a poster, a rolled-down shutter
            s0, s1 = (1.25, L - 0.2) if i == 2 else (0.25, L - 0.25)
            F.box(b, s0 - 0.07, s1 + 0.07, ZS + 0.95, z1 - 0.2, 0.0, 0.05, "trim", zr, (1, 1, 1))
            for k in range(6):
                za = ZS + 1.02 + k * (h - 1.29) / 6
                F.quad(b, s0, s1, za, za + (h - 1.29) / 6, 0.07, "metal_light", zr, (0.9, 0.9, 0.92) if k % 2 else (0.72, 0.72, 0.75))
            if i == 2:
                F.box(b, 0.15, 1.05, ZS + 0.18, ZS + 2.2, 0.0, 0.05, "trim", zr, (1, 1, 1), bottom=False)
                F.quad(b, 0.23, 0.97, ZS + 0.2, ZS + 2.12, 0.07, "wood_dark", zr, (1.1, 0.95, 0.9))
                F.quad(b, 0.86, 0.92, ZS + 1.0, ZS + 1.22, 0.09, "yellow", zr, (0.9, 0.8, 0.6))
                lm_quad(b, F, 1.65, 2.2, ZS + 1.15, ZS + 1.95, 0.09, GA.uv("stele"))
                for l, z0, sw in ((1.7, 0.0, "wood_mid"), (2.25, 0.0, "wood_light"), (1.95, 0.32, "wood_light")):
                    F.box(b, l - 0.25, l + 0.25, ZS + z0, ZS + z0 + 0.3, 0.06, 0.42, sw, zr, (1, 1, 1))
    F = faces[0][0]
    b.face([F.p(-0.2, 0.2, z1 + 0.62), F.p(w + 0.2, 0.2, z1 + 0.62), F.p(w + 0.2, -d - 0.2, z1 + 0.62), F.p(-0.2, -d - 0.2, z1 + 0.62)], "metal_light",
           (0, 0, 1), zr, (1, 1, 1))
    C.box((x, y), u, w / 2, d / 2, ZS - 0.2, ZS + h)


def queue(b, C):
    """The visitors' line west of the door: brass posts with a red rope along the plinth, outside the crowd sector."""
    r, pts = 9.75, []
    for i in range(6):
        x, y, _ = P(252.0 + 8.4 * i, r)
        pts.append((x, y))
        b.g.cyl(x, y, ZS + 0.03, ZS + 0.09, 0.19, 8, "metal", smooth_=False)
        b.g.cyl(x, y, ZS + 0.09, ZS + 0.98, 0.035, 6, "yellow", caps=False, smooth_=True)
        sphere(b, (x, y, ZS + 1.02), 0.075, 5, 3, "yellow", None, (0.9, 0.8, 0.6))
    for p, q in zip(pts, pts[1:]):
        zs = (0.92, 0.72, 0.66, 0.72, 0.92)
        for i in range(4):
            a, c = lerp2(p, q, i / 4), lerp2(p, q, (i + 1) / 4)
            za, zc = ZS + zs[i], ZS + zs[i + 1]
            nn = (c[1] - a[1], a[0] - c[0], 0.0)
            for sg in (1, -1):
                b.face([(a[0], a[1], za - 0.05), (c[0], c[1], zc - 0.05), (c[0], c[1], zc + 0.05), (a[0], a[1], za + 0.05)], "red",
                       tuple(sg * v for v in nn), None, (0.85, 0.6, 0.6))


def cafes(b, C):
    """Tables under parasols on the ring's outer sidewalk, either side of Büyük Hendek's mouth."""
    for i, (az, kind) in enumerate(((260.5, "red"), (267.5, "green"), (274.5, "red"), (320.5, "green"), (328.0, "red"), (335.0, "green"))):
        x, y, _ = P(az, 28.55)
        stamp(b, f"K_parasol_{kind}", (x, y, ZS), 0.4 * i, 0.9, skip=(2,))
        b.g.cyl(x, y, ZS + 0.7, ZS + 0.75, 0.42, 8, "white", smooth_=False)
        for t in (-1, 1):
            qx, qy, _ = P(az + 1.75 * t, 28.55 + 0.12 * t)
            u = norm2((x - qx, y - qy))
            v = (-u[1], u[0])
            zr = (ZS, ZS + 1.2)
            box3(b, (qx, qy), u, 0.2, 0.2, ZS + 0.4, ZS + 0.46, "wood_light", zr, (1, 1, 1))
            box3(b, (qx - u[0] * 0.19, qy - u[1] * 0.19), v, 0.2, 0.025, ZS + 0.46, ZS + 0.92, "wood_light", zr, (0.95, 0.9, 0.85))
            for lu, lv in ((-0.16, -0.16), (0.16, 0.16), (-0.16, 0.16), (0.16, -0.16)):
                c = (qx + u[0] * lu + v[0] * lv, qy + u[1] * lu + v[1] * lv)
                b.face([(c[0] - v[0] * 0.02, c[1] - v[1] * 0.02, ZS), (c[0] + v[0] * 0.02, c[1] + v[1] * 0.02, ZS),
                        (c[0] + v[0] * 0.02, c[1] + v[1] * 0.02, ZS + 0.4), (c[0] - v[0] * 0.02, c[1] - v[1] * 0.02, ZS + 0.4)], "wood_mid",
                       (u[0] * lu, u[1] * lu, 0.0), zr, (1, 1, 1))
        C.box((x, y), (1.0, 0.0), 0.35, 0.35, ZS - 0.2, ZS + 1.2)


HERO = (-1102.86, -620.85)         # Büyük Hendek's middle, 76 m before the tower


def garland(b):
    """The vine that grows across Büyük Hendek on a cable between the last houses (refs 01, 07)."""
    d = norm2((CX - HERO[0], CY - HERO[1]))
    n = (d[1], -d[0])
    at = lambda a, s_, z: (HERO[0] + d[0] * a + n[0] * s_, HERO[1] + d[1] * a + n[1] * s_, z)
    for a, s0, s1, z0, sag, cnt in ((40.6, -3.0, 11.4, 29.2, 1.5, 20), (41.6, -3.0, 11.4, 28.3, 1.0, 15)):
        z = lambda t: z0 - sag * 4 * t * (1 - t)
        for i in range(8):
            t0, t1 = i / 8, (i + 1) / 8
            p, q = at(a, s0 + (s1 - s0) * t0, z(t0)), at(a, s0 + (s1 - s0) * t1, z(t1))
            for sg in (1, -1):
                b.face([p, q, (q[0], q[1], q[2] + 0.07), (p[0], p[1], p[2] + 0.07)], "wood_dark", (d[0] * sg, d[1] * sg, 0.0), None, (0.8, 0.8, 0.8))
        for i in range(cnt):
            t = (i + 0.5) / cnt
            end = abs(2 * t - 1)                    # fuller at the walls, where the plants climb up
            w = 1.25 + 0.5 * h01(i, cnt, 1)
            h = (1.3 + 1.1 * h01(i, cnt, 2)) * (1.0 + 0.9 * max(0.0, end - 0.6) / 0.4)
            s_, zt = s0 + (s1 - s0) * t, z(t) + 0.45
            yaw = 0.5 * (h01(i, cnt, 3) - 0.5)
            off = 0.5 * (h01(i, cnt, 4) - 0.5)
            pt = lambda e, zz: at(a + off + e * w / 2 * math.sin(yaw), s_ + e * w / 2 * math.cos(yaw), zz)
            leaf(b, [pt(-1, zt - h), pt(1, zt - h), pt(1, zt), pt(-1, zt)], "ivy" if i % 3 else "bush", 0.92 + 0.2 * h01(i, cnt, 5))
    for s_ in (-2.75, 10.9):                        # the climbers on the walls
        for k in range(4):
            zt = 30.4 - 1.9 * k
            leaf(b, [at(40.2 + 0.5 * (k % 2), s_ - 0.9, zt - 2.3), at(41.4, s_ + 0.9, zt - 2.3), at(41.4, s_ + 0.9, zt), at(40.2 + 0.5 * (k % 2), s_ - 0.9, zt)], "ivy", 0.95)


def pocket(b, C):
    """The gap in the houses left of Büyük Hendek, right beside the tower in the driver's view: the two bare slabs before
    the set-back house get paving, a rubble wall with plants and a small tree; the yellow house's blank side a painted sign and ivy."""
    g = lambda *q: [(x, -z) for x, z in q]
    up, pale = (0, 0, 1), (1.0, 0.97, 0.92)
    # the ground comes up through the second slab's far end: its paving climbs with it
    z2 = lambda x, y: 20.13 + 0.15 * max(0.0, ((x + 1077.43) * 0.732 + (-y - 635.37) * 0.682) / 6.6)
    for z, q in ((z2, g((-1077.43, 635.37), (-1072.60, 639.87), (-1070.56, 637.67), (-1075.39, 633.18))),
                 (20.36, g((-1075.39, 633.18), (-1070.56, 637.67), (-1069.6, 636.65), (-1074.43, 632.1))),
                 (19.23, g((-1083.64, 629.45), (-1078.89, 634.0), (-1076.80, 631.83), (-1081.58, 627.26))),
                 (19.46, g((-1081.58, 627.26), (-1076.80, 631.83), (-1075.6, 630.6), (-1080.4, 626.0)))):
        tiled(b, lambda x, y, z=z: (x, y, z(x, y) if callable(z) else z), q, "paver", 2.0, up, pale)
    b.face([(x, -z, h) for x, z, h in ((-1072.6, 639.87, 20.28), (-1071.32, 641.01, 20.43), (-1069.05, 638.38, 20.51), (-1070.56, 637.67, 20.33))],
           "stone_light", up, None, (0.95, 0.92, 0.86))
    zw = 20.52
    for o, e in (((-1077.43, -635.37), (-1072.60, -639.87)), ((-1074.7, -632.45), (-1077.43, -635.37))):
        u, L = norm2((e[0] - o[0], e[1] - o[1])), math.dist(o, e)
        F = Face(o, u, (u[1], -u[0]))
        F = Face(F.p(0, 0.06, 0)[:2], F.u, F.n)
        masonry(b, F, *RUBBLE, off=(0.0, zw))(0, L + 0.06, 19.2, zw)
        F.quad(b, 0, L, 20.1, zw, -0.36, "stone", None, (0.8, 0.77, 0.7))
        F.box(b, -0.05, L + 0.1, zw, zw + 0.09, -0.4, 0.06, "stone_light", None, (1.0, 0.97, 0.9))
        C.box(F.p(L / 2, -0.17, 0)[:2], u, L / 2, 0.2, 19.0, zw + 0.3)
        for k in range(round(L / 1.1)):
            c = F.p(0.7 + 1.1 * k, -0.75, 20.12)
            cards(b, c, 1.15 + 0.3 * h01(k, 3), 0.85 + 0.35 * h01(k, 4), n=2, yaw=h01(k, 5) * 3)
    stamp(b, "K_tree", (-1072.3, -637.6, 20.12), 0.7, 0.85, (0.98, 1.0, 0.92), skip=(2,), keep=no_foot)
    b.face([(-1072.3 + 0.55 * math.cos(math.pi * k / 4), -637.6 + 0.55 * math.sin(math.pi * k / 4), 20.31) for k in range(8)], "wood_dark", up, None, (0.8, 0.75, 0.7))
    C.box((-1072.3, -637.6), (1.0, 0.0), 0.3, 0.3, 19.9, 22.6)
    u = (-0.652, -0.758)                            # along the yellow wall towards the street corner
    F = Face((-1068.71, -637.98), u, (u[1], -u[0]))
    lm_quad(b, F, 0.35, 3.85, 23.6, 23.6 + 3.5 * 38 / 248, 0.05, GA.sign_uv("kahve"))
    for l, z, d in ((2.9, 27.0, 0.12), (3.2, 29.6, 0.16), (2.75, 24.7, 0.08)):
        leaf(b, [F.p(l - 0.8, d, z), F.p(l + 0.8, d, z), F.p(l + 0.8, d, z + 3.0), F.p(l - 0.8, d, z + 3.0)], "ivy", 0.95)
    flat_window(b, F, 2.4, 21.75, 0.9, 1.35)


def near_pt(x, z, r=0.5):
    """Square of side 2 r round a placement at game (x, z)."""
    return [[round(x + a * r, 2), round(-z + c * r, 2)] for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


# dress_clear: crates and buckets that the street dressing scattered on the square's kerb, the lamp on the door's axis, and
# the overhead cables that cross the gallery and the cone from Büyük Hendek and from the kule cutscene's side
CLUTTER = [dict(poly=poly_circle(CX, CY, 18.2), kinds=["K_crate", "K_bucket_flowers"]),
           dict(poly=near_pt(-1052.77, 680.33), kinds=["K_lamp_street"])]
CLUTTER += [dict(poly=near_pt(*p), kinds=["K_wire_span"]) for p in
            ((-1082.32, 651.29), (-1079.93, 653.48), (-1094.91, 639.42), (-1097.57, 636.86), (-1006.9, 654.0), (-1000.53, 647.46), (-989.67, 635.37))]
CLUTTER += [dict(poly=near_pt(-992.76, 638.89), kinds=["K_laundry_span"]),       # hung before the gallery in the kule cutscene
            dict(poly=near_pt(-1082.3, 691.89), kinds=["K_tree"])]                 # grows through a hillside house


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
    run = 0.0
    nn = [outward(a, c, out) for a, c in zip(wall_line, wall_line[1:])]
    lip = []                                # the coping's outer edge, mitred at the corners
    for i, p in enumerate(wall_line):
        n0, n1 = nn[max(0, i - 1)], nn[min(i, len(nn) - 1)]
        k = 0.12 / (1.0 + n0[0] * n1[0] + n0[1] * n1[1])
        lip.append((p[0] + (n0[0] + n1[0]) * k, p[1] + (n0[1] + n1[1]) * k))
    for i in range(len(wall_line) - 1):
        a, c = wall_line[i], wall_line[i + 1]
        L = math.dist(a, c)
        if L < 0.05:
            continue
        u = norm2((c[0] - a[0], c[1] - a[1]))
        tiled(b, lambda l, z: (a[0] + u[0] * (l - run), a[1] + u[1] * (l - run), z), [(run, Z_FOOT - 0.5), (run + L, Z_FOOT - 0.5), (run + L, ZD - 0.2), (run, ZD - 0.2)],
              RUBBLE[0], 5.0, outward(a, c, out), lambda l, z: mul(RUBBLE[2], 0.74 + 0.26 * min(1.0, (z - Z_FOOT + 0.5) / 9.0)), off=(0.0, ZD))
        run += L
        nrm, a2, c2 = nn[i], lip[i], lip[i + 1]
        b.face([(a[0], a[1], ZD + 0.02), (a2[0], a2[1], ZD + 0.02), (c2[0], c2[1], ZD + 0.02), (c[0], c[1], ZD + 0.02)], "stone_light", (0, 0, 1), zr,
               (0.95, 0.92, 0.86))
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


def court_clear():
    """face_clear entries (poly, vertical). city_courtyards' garden wall + hedge (20.5-23.05, r ~30.4) runs across the stair
    notch: its faces are ~3.5 m long and go by their centre, so the band takes the two that cross the notch whole (the rest
    is hidden behind the deck's front wall). The flower bed behind house 1792 comes out through the deck's east wall."""
    arc = [P(179.0 + 11.5 * k / 6, 29.8)[:2] for k in range(7)] + [P(190.5 - 11.5 * k / 6, 31.3)[:2] for k in range(7)]
    bed = [(-1042.2, -695.4), (-1036.9, -695.4), (-1030.4, -702.6), (-1030.9, -704.2), (-1036.6, -701.5), (-1042.2, -698.4)]
    return [([[round(x, 2), round(y, 2)] for x, y in q], False) for q in (arc, bed)]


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
            at = lambda s_, t: (pc[0] + u[0] * s_ + n2[0] * t, pc[1] + u[1] * s_ + n2[1] * t)
            for f in range(3):
                h = h01(i, k, f)
                cards(b, (*at(-0.42 + 0.42 * f, 0.0), ZD + 0.8), 0.62, 0.42 + 0.2 * h, "bush", 2, h * 3, 1.15)
            for f in range(5):              # blossoms on both sides of the leaves
                h = h01(i, k, f + 5)
                sphere(b, (*at(-0.52 + 0.26 * f, 0.12 if f % 2 else -0.12), ZD + 1.0 + 0.14 * h), 0.075, 4, 2, fl, zr, (1.0, 1.0, 1.0))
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
    plane_trees(sq, C)
    bufe(sq, C)
    queue(sq, C)
    cafes(sq, C)
    garland(sq)
    pocket(sq, C)
    te = B()
    terrace(te, C)
    return [("lmx_galata_meydani", sq.g), ("lmx_galata_meydani_teras", te.g)]
