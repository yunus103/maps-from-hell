# Galata Kulesi for build_galata.py, reworked from assets/raw/map/karakoy/tower/build_galata_tower.py (same proportions,
# more detail): rubble-stone shaft (the kit's cobble tile wrapped round it, 12 repeats) with put-log holes, two
# double brick string courses and a brick frieze under the corbels; the refs' window pattern (12 small arched windows
# with brick hoods under the cornice, 6 larger brick-hooded windows with round oculi between, slits); the corbel table
# and bullnose cornice; the 16-arch arcade with brick half-domes, pilasters and impost capitals; the gallery with stone
# piers + ball finials and the wrought-iron scroll railing (atlas cut-out) under a wooden handrail; the top drum's 16
# doors; the dark lead eave, the lead cone with standing seams, 4 dormers, the gilded finial and lightning rod; the
# marble entrance (fluted pilasters, festoon frieze, cornice, the baroque inscription panel) and a stone base plinth
# with steps. Built in the tower frame (+Y = entrance, z = 0 on the square) and placed by place().
import math

import gl_atlas as GA
from gl_geo import (B, TAU, Wall, box3, cell, closed_prism, cyl, h01, lathe, lerp, mul, open_prism, radial, sphere)
from gl_kit import GLASS
from kit_lib import dot, newell, tile_uv

CX, CY = -1043.0, -667.0
Z0 = 21.12                      # the square's paving under the tower foot
ENTRANCE_AZ = 210.0             # compass bearing the door faces: south-south-west, down to Karaköy
ROT = math.radians(ENTRANCE_AZ - 60.0)   # rotation taking the frame's +Y to the bearing (sin(150) = .5, cos = -.866)

NSEG = 48
DPH = TAU / NSEG
Z_FOOT = -1.5
Z_BODY = 28.6
Z_SOFFIT = 30.0
Z_ARC0, Z_ARC1 = 31.6, 37.0
Z_DECK = 37.6
Z_DRUM1 = 41.0
Z_CONE, Z_TIP = 41.95, 54.6      # refs/07 (tele, near-orthographic): the cone is 1.5 x as tall as its foot is wide
R_ARC, R_DRUM, R_DECK, R_CONE = 6.55, 5.3, 7.02, 4.3
PLINTH_R, PLINTH_H = 8.15, 0.45
DOOR_W, DOOR_TOP = 1.3, 3.15

WARM, COOL, PINK = (0.94, 0.96, 1.0), (0.82, 0.88, 1.0), (0.94, 0.9, 0.93)
LEAD = (0.72, 0.74, 0.79)
GOLD = (1.0, 0.86, 0.55)
MARBLE = (1.1, 1.06, 0.98)
BRICK = (1.0, 0.88, 0.8)


CREAM = (1.06, 0.97, 0.82)      # the limestone crown over the grey rubble (refs/01, 07)
FACETS, STONE_M = 4, 2.86       # the stone tile spans four facets; drawn lying and squeezed: flat, long stones (refs/04, 09)


class TowerB(B):
    """The crown's light stone is tinted cream; "rubble" faces are the kit's cobble tile wrapped round the shaft."""

    def face(s, pts, sw, nrm, zr, col, smooth=False):
        if sw == "rubble":
            return s.rubble(pts, nrm, col, smooth)
        if sw == "stone_light" and max(p[2] for p in pts) > Z_BODY - 1.0:
            col = [tuple(x * y for x, y in zip(c, CREAM)) for c in col] if isinstance(col[0], (tuple, list)) else \
                tuple(x * y for x, y in zip(col, CREAM))
        super().face(pts, sw, nrm, zr, col, smooth)

    def rubble(s, pts, nrm, col, smooth):
        """One facet's polygon, cut at the tile's height lines (faces never span more than one facet)."""
        cols = list(col) if isinstance(col[0], (tuple, list)) else [col] * len(pts)
        if dot(newell(pts), nrm) < 0:
            pts, cols = pts[::-1], cols[::-1]
        am = math.atan2(sum(p[0] for p in pts), sum(p[1] for p in pts)) % TAU
        k = int(am / DPH)
        poly = [(tuple(p), c) for p, c in zip(pts, cols)]
        z0, z1 = min(p[2] for p in pts), max(p[2] for p in pts)
        for j in range(math.floor(z0 / STONE_M + 1e-6), math.ceil(z1 / STONE_M - 1e-6)):
            q = cut(cut(poly, j * STONE_M, 1), (j + 1) * STONE_M, -1)
            if len(q) < 3:
                continue
            uv = []
            for p, _ in q:
                ph = math.atan2(p[0], p[1]) % TAU
                f = min(1.0, max(0.0, ((ph - k * DPH + math.pi) % TAU - math.pi) / DPH))
                uv.append(tile_uv("cobble", min(1.0, max(0.0, p[2] / STONE_M - j)), (k % FACETS + f) / FACETS))
            s.g._push([p for p, _ in q], uv, [(c[0], c[1], c[2], 1.0) for _, c in q], 0, smooth)


def cut(poly, z, sg):
    """Part of [(point, colour)] above (sg 1) or below (sg -1) height z."""
    out = []
    for i in range(len(poly)):
        (p, c), (q, e) = poly[i], poly[(i + 1) % len(poly)]
        a, d = (p[2] - z) * sg, (q[2] - z) * sg
        if a >= -1e-7:
            out.append((p, c))
        if (a < -1e-7 and d > 1e-7) or (a > 1e-7 and d < -1e-7):
            t = a / (a - d)
            out.append((lerp(p, q, t), lerp(c, e, t)))
    return out


def r_body(z):
    if z < 1.2:
        return 6.85 + (z - Z_FOOT) * (r_body(1.2) - 6.85) / (1.2 - Z_FOOT)
    return 6.6 - 0.35 * z / Z_BODY


def to_world(p):
    c, s = math.cos(ROT), math.sin(ROT)
    return (CX + p[0] * c - p[1] * s, CY + p[0] * s + p[1] * c, Z0 + p[2])


def place(b):
    b.g.v = [to_world(v) for v in b.g.v]


# ---------------------------------------------------------------- shaft levels and masonry
BRICK_COURSES = [(10.6, 10.74), (10.88, 11.02), (16.2, 16.34), (16.48, 16.62), (27.25, 27.37), (27.85, 27.97)]
FRIEZE = (27.37, 27.85)
ROW_A = (25.1, 26.9)      # 12 small arched windows (2-facet cells)
ROW_B = (20.9, 24.0)      # 6 larger windows
ROW_O = (21.6, 23.2)      # 6 oculi
DOOR = (PLINTH_H, 4.0)


def body_levels():
    forced = sorted({Z_FOOT, -0.75, 0.0, PLINTH_H, DOOR[1], *[z for c in BRICK_COURSES for z in c], *FRIEZE,
                     *ROW_A, *ROW_B, *ROW_O, Z_BODY, *(STONE_M * i for i in range(1, 10))})
    lv = [forced[0]]
    for a, b_ in zip(forced, forced[1:]):
        n = max(1, round((b_ - a) / STONE_M))
        lv += [round(a + (b_ - a) * (i + 1) / n, 4) for i in range(n)]
    return lv


def stone_col(k, j, z):
    """Tint of the rubble: patches of repaired, greyer or pinker stone, darker towards the foot and under the crown."""
    v = 0.94 + 0.1 * h01(k // 2, j, 1)
    t = h01(k // 3, j, 2)
    tn = COOL if t < 0.3 else (PINK if t < 0.45 else WARM)
    foot = min(1.0, 0.72 + 0.28 * max(0.0, z) / 5.0)
    crown = 1.0 - 0.22 * max(0.0, min(1.0, (z - 26.0) / 2.6))
    return mul(tn, v * foot * crown)


def build_near():
    b = TowerB()
    ZR_BODY = (Z_FOOT, 32.0)
    ZR_UP = (26.0, 43.0)
    W = Wall(NSEG, r_body)
    levels = body_levels()
    nb = len(levels) - 1

    def snap(z0, z1):
        j0 = max(j for j in range(nb + 1) if levels[j] <= z0 + 1e-6)
        j1 = min(j for j in range(nb + 1) if levels[j] >= z1 - 1e-6)
        return j0, j1

    REV = ("stone", mul(WARM, 0.66))
    HOOD = [mul(BRICK, 0.95), (1.02, 0.98, 0.92), mul(BRICK, 0.85), (1.0, 0.97, 0.9)]   # brick / stone voussoirs
    cells = []

    def window(k0, k1, zz, w, h, sill_off, depth=0.3, n=6, back="glass", rise=None):
        j0, j1 = snap(*zz)
        z0, z1 = levels[j0], levels[j1]
        rr = w / 2 if rise is None else rise
        spring = z1 - 0.24 - rr - h
        cells.append((k0, k1, j0, j1, dict(w=w, sill=z0 + sill_off, spring=spring, h=h, n=n, depth=depth, rise=rise,
                                           hood_sw="rust", hood_cols=HOOD, rev_sw=REV[0], rev_col=REV[1],
                                           back_sw=back, back_col=mul(GLASS, 0.75))))

    for i in range(12):                                # row A: k0 = 1 + 4i -> centres 15 + 30 i deg
        window(1 + 4 * i, 3 + 4 * i, ROW_A, 0.5, 0.13, 0.22, n=4)
    for i in range(6):                                 # row B under every other row-A window
        window(1 + 8 * i, 3 + 8 * i, ROW_B, 0.92, 0.18, 0.25, n=6)
    for i in range(6):                                 # oculi between them
        j0, j1 = snap(*ROW_O)
        cells.append((5 + 8 * i, 7 + 8 * i, j0, j1, dict(shape="circle", c=(0.0, 0.5 * (levels[j0] + levels[j1])),
                                                        r=0.24, h=0.13, n=8, depth=0.3, hood_sw="rust", hood_cols=HOOD,
                                                        rev_sw=REV[0], rev_col=REV[1], back_sw="glass",
                                                        back_col=mul(GLASS, 0.6))))
    j0, j1 = snap(*DOOR)                               # the entrance (flat-arched, frame added below)
    cells.append((-1, 1, j0, j1, dict(w=DOOR_W, sill=levels[j0], spring=DOOR_TOP - 0.1, rise=0.1, h=0.0, n=4,
                                      depth=0.62, hood_sw="stone_light", hood_col=MARBLE, rev_sw="stone_light",
                                      rev_col=(0.86, 0.84, 0.8), rev_top_sw="stone_light", rev_top_col=(0.7, 0.68, 0.65),
                                      back_sw="wood_dark", back_col=(1.0, 0.92, 0.85))))

    occ = {}
    for ci, (k0, k1, j0, j1, op) in enumerate(cells):
        for k in range(k0, k1):
            for j in range(j0, j1):
                assert (k % NSEG, j) not in occ, ("overlapping cells", k, j)
                occ[(k % NSEG, j)] = ci
    for ci, (k0, k1, j0, j1, op) in enumerate(cells):
        cell(b, W, k0, k1, levels[j0], levels[j1], levels, op, ZR_BODY,
             lambda a, z, k0=k0: ("rubble", stone_col(k0, int(z / 1.3) + 100, z)))
    brick_rows = {j for j in range(nb) for bz in BRICK_COURSES if abs(levels[j] - bz[0]) < 1e-3}
    frieze_rows = {j for j in range(nb) if FRIEZE[0] - 1e-3 <= levels[j] < FRIEZE[1] - 1e-3}
    for j in range(nb):
        z0, z1 = levels[j], levels[j + 1]
        for k in range(NSEG):
            if (k, j) in occ:
                continue
            pts = [cyl(k * DPH, z0, r_body(z0)), cyl((k + 1) * DPH, z0, r_body(z0)),
                   cyl((k + 1) * DPH, z1, r_body(z1)), cyl(k * DPH, z1, r_body(z1))]
            if j in brick_rows:
                c = mul(BRICK, 0.82 + 0.16 * h01(k, j, 3))
                b.face(pts, "rust", radial((k + 0.5) * DPH), ZR_BODY, c, True)
            elif j in frieze_rows:      # brick / stone chequer under the corbels
                c = mul(BRICK, 0.9) if k % 2 else (1.02, 0.98, 0.9)
                b.face(pts, "rust" if k % 2 else "stone_light", radial((k + 0.5) * DPH), ZR_BODY, c, True)
            else:
                c0, c1 = stone_col(k, j, z0), stone_col(k, j, z1)
                b.face(pts, "rubble", radial((k + 0.5) * DPH), ZR_BODY, [c0, c0, c1, c1], True)
    # put-log holes and slits: small dark quads proud of the wall
    for i in range(34):
        z = 1.6 + 25.0 * h01(i, 41)
        ph = TAU * h01(i, 42)
        k = int(ph / DPH) % NSEG
        j = max(jj for jj in range(nb) if levels[jj] <= z)
        if any((kk % NSEG, jj) in occ for kk in (k - 1, k, k + 1) for jj in (j - 1, j, j + 1)):
            continue
        hw, hh = (0.09, 0.22) if i % 3 == 0 else (0.11, 0.1)
        r = r_body(z) * math.cos(DPH / 2) + 0.012
        nrm = radial(ph)
        t = (math.cos(ph), -math.sin(ph))
        cx, cy = nrm[0] * r, nrm[1] * r
        b.face([(cx - t[0] * hw, cy - t[1] * hw, z - hh), (cx + t[0] * hw, cy + t[1] * hw, z - hh),
                (cx + t[0] * hw, cy + t[1] * hw, z + hh), (cx - t[0] * hw, cy - t[1] * hw, z + hh)],
               "black", nrm, ZR_BODY, (0.55, 0.52, 0.5))
    # bottom cap (underground)
    b.face([cyl(k * DPH, Z_FOOT, r_body(Z_FOOT)) for k in range(NSEG)], "stone", (0, 0, -1), ZR_BODY, (0.6, 0.6, 0.6))

    entrance(b)
    plinth(b)

    # corbel table: 48 wedge corbels under a soffit, then the bullnose cornice
    for k in range(NSEG):
        ph = (k + 0.5) * DPH
        nn = radial(ph)
        t = (math.cos(ph), -math.sin(ph))
        r0, r1 = r_body(Z_BODY) - 0.05, 6.7
        P = lambda r, s, z: (nn[0] * r + t[0] * s, nn[1] * r + t[1] * s, z)
        ring0 = [P(r0, -0.16, Z_BODY - 0.25), P(r0 + 0.12, -0.16, Z_BODY - 0.25), P(r0 + 0.12, 0.16, Z_BODY - 0.25), P(r0, 0.16, Z_BODY - 0.25)]
        ring1 = [P(r0, -0.16, Z_SOFFIT), P(r1, -0.16, Z_SOFFIT), P(r1, 0.16, Z_SOFFIT), P(r0, 0.16, Z_SOFFIT)]
        open_prism(b, ring0, ring1, "stone_light", ZR_UP, (0.92, 0.9, 0.86), bottom=True, top=False)
    rb = r_body(Z_BODY)
    band = [(rb, Z_BODY), (rb - 0.02, Z_SOFFIT), (6.74, Z_SOFFIT), (6.74, 30.18), (6.86, 30.3), (6.94, 30.52),
            (6.98, 30.82), (6.95, 31.12), (6.86, 31.32), (6.74, 31.44), (6.68, 31.52), (6.68, Z_ARC0), (R_ARC, Z_ARC0)]
    band_sw = lambda j: "stone" if j == 0 else "stone_light"
    band_col = lambda i, j: (mul(WARM, 0.55) if j == 0 else (0.6, 0.58, 0.56) if j == 1 else
                             mul((1.0, 0.98, 0.94), 0.88 + 0.08 * math.sin(j * 1.3) + 0.04 * h01(i, j)))
    lathe(b, band, NSEG, band_sw, ZR_UP, band_col)

    # arcade: 16 arches on stone piers, 0.95 m deep, brick vaults and brick half-domes over the round-headed windows
    AW = Wall(NSEG, lambda z: R_ARC)
    CONCH = [(0.86, 0.6, 0.5), (0.68, 0.46, 0.38), (0.95, 0.7, 0.58), (0.62, 0.42, 0.36)]
    for i in range(16):
        op = dict(w=1.9, sill=32.05, spring=35.05, h=0.17, n=8, depth=0.95, hood_sw="stone_light", hood_col=(1.06, 1.04, 1.0),
                  rev_sw="stone_light", rev_col=(0.74, 0.7, 0.64), rev_top_sw="rust", rev_top_col=(0.72, 0.5, 0.42),
                  win=dict(w=1.12, sill=32.3, spring=34.35, depth=0.14, n=6, back_sw="stone_light",
                           back_col=(0.74, 0.7, 0.64), back_top_sw="rust", back_top_col=(0.8, 0.58, 0.48),
                           conch=CONCH, glass_sw="glass", glass_col=mul(GLASS, 0.8), glass_zr=(31.6, 39.0)))
        cell(b, AW, 3 * i, 3 * (i + 1), Z_ARC0, Z_ARC1, [], op, ZR_UP,
             lambda a, z, i=i: ("stone_light", mul((1.0, 0.98, 0.95), 0.9 + 0.05 * h01(i, 1))))
        ph = i * TAU / 16
        nn = radial(ph)
        t = (math.cos(ph), -math.sin(ph))
        for wd, dp, z0, z1, k in ((0.31, 0.06, 31.65, 31.95, 1.0), (0.27, 0.03, 31.95, 34.85, 0.98), (0.4, 0.12, 34.85, 35.0, 0.96),
                                  (0.44, 0.17, 35.0, 35.14, 1.06)):       # pier foot, shaft, moulded impost
            c = (nn[0] * (R_ARC - 0.1 + dp), nn[1] * (R_ARC - 0.1 + dp))
            box3(b, c, (t[0], t[1]), wd, 0.12, z0, z1, "stone_light", ZR_UP, mul((1.03, 1.01, 0.97), k), skip_bottom=k > 0.97 and wd < 0.35)
        # dark mullion and transom of the window
        phc = (i + 0.5) * TAU / 16
        nn, t = radial(phc), (math.cos(phc), -math.sin(phc))
        rg = (R_ARC * math.cos(DPH / 2)) - 0.95 - 0.1
        P = lambda s_, z: (nn[0] * rg + t[0] * s_, nn[1] * rg + t[1] * s_, z)
        for s0, s1, z0, z1 in ((-0.035, 0.035, 32.3, 34.88), (-0.55, 0.55, 34.28, 34.36)):
            b.face([P(s0, z0), P(s1, z0), P(s1, z1), P(s0, z1)], "black", nn, ZR_UP, (0.9, 0.9, 1.0))
    # gallery deck with its cornice
    deck = [(R_ARC, Z_ARC1), (6.68, 37.03), (6.84, 37.16), (6.97, 37.32), (R_DECK, 37.4), (R_DECK, Z_DECK), (R_DRUM, Z_DECK)]
    lathe(b, deck, NSEG, lambda j: "stone_light", ZR_UP,
          lambda i, j: (0.9, 0.88, 0.84) if j < 2 else mul((1.0, 0.98, 0.94), 0.96 + 0.05 * h01(i // 2, j)) if j < 5 else (0.84, 0.82, 0.78))
    gallery(b, ZR_UP)

    # top drum: 16 arched doors onto the gallery
    DW = Wall(NSEG, lambda z: R_DRUM)
    for i in range(16):
        op = dict(w=0.9, sill=37.8, spring=39.7, h=0.12, n=4, depth=0.28, hood_sw="stone_light", hood_col=(1.05, 1.03, 0.98),
                  rev_sw="stone_light", rev_col=(0.8, 0.78, 0.75), back_sw="glass", back_col=mul(GLASS, 0.7))
        cell(b, DW, 3 * i, 3 * (i + 1), Z_DECK, Z_DRUM1, [], op, ZR_UP,
             lambda a, z, i=i: ("stone_light", mul((1.0, 0.98, 0.95), 0.94 + 0.05 * h01(i, 7))))
    roof(b)
    return b


def entrance(b):
    """The marble frontispiece of ref 09: fluted pilasters, the festoon frieze, a cornice, the scrolled inscription panel."""
    zr = (0.0, 6.0)
    y0 = r_body(2.0) * math.cos(1.5 * DPH) - 0.04        # back plane, sunk into the curving wall
    for sx in (-1, 1):                                    # long and short marble blocks bond the portal into the rubble
        z = PLINTH_H
        for i, h in enumerate((0.5, 0.42, 0.5, 0.42, 0.5, 0.42, 0.42)):
            x1 = DOOR_W / 2 + (0.95 if i % 2 == 0 else 0.62)
            on = lambda x, zz: (sx * x, math.sqrt(r_body(zz) ** 2 - x * x) + 0.05, zz)      # 5 cm proud of the round wall
            closed_prism(b, *([(sx * 0.7, y0 - 0.3, zz), (sx * x1, y0 - 0.5, zz), on(x1, zz), on(0.7, zz)][::sx] for zz in (z + 0.012, z + h - 0.012)),
                         "stone_light", zr, mul(MARBLE, 0.8 + 0.1 * h01(i, sx, 5)), 0.92)
            z += h
    yd = y0 - 0.2                                         # two panelled leaves with a brass pull under a dark fanlight
    hd = DOOR_W / 2 + 0.03
    b.face([(hd, yd - 0.03, PLINTH_H), (-hd, yd - 0.03, PLINTH_H), (-hd, yd - 0.03, DOOR_TOP + 0.02), (hd, yd - 0.03, DOOR_TOP + 0.02)],
           "wood_dark", (0, 1, 0), zr, (0.95, 0.88, 0.8))
    for sx in (-1, 1):
        xa, xb = sorted((sx * 0.02, sx * (DOOR_W / 2 - 0.05)))
        for z0, z1 in ((PLINTH_H + 0.12, 1.05), (1.17, 1.75), (1.87, 2.45)):
            b.face([(xb - 0.09, yd, z0), (xa + 0.09, yd, z0), (xa + 0.09, yd, z1), (xb - 0.09, yd, z1)], "wood_mid", (0, 1, 0), zr, (0.95, 0.85, 0.75))
        b.face([(xb, yd, 2.55), (xa, yd, 2.55), (xa, yd, DOOR_TOP - 0.12), (xb, yd, DOOR_TOP - 0.12)], "glass", (0, 1, 0), (0.0, 7.0), GLASS)
        box3(b, (sx * 0.1, yd + 0.03), (1.0, 0.0), 0.02, 0.03, 1.2, 1.62, "yellow", zr, (0.8, 0.65, 0.4))
    for sx in (-1, 1):                                    # pilasters with flutes (light / shadow stripes)
        x0, x1 = sx * DOOR_W / 2, sx * (DOOR_W / 2 + 0.32)
        xa, xb = min(x0, x1), max(x0, x1)
        closed_prism(b, [(xa, y0, PLINTH_H), (xb, y0, PLINTH_H), (xb, y0 + 0.36, PLINTH_H), (xa, y0 + 0.36, PLINTH_H)],
                     [(xa, y0, DOOR_TOP), (xb, y0, DOOR_TOP), (xb, y0 + 0.36, DOOR_TOP), (xa, y0 + 0.36, DOOR_TOP)],
                     "stone_light", zr, MARBLE, 0.9)
        for f in range(3):
            fx = xa + 0.06 + f * 0.1
            b.face([(fx, y0 + 0.365, PLINTH_H + 0.25), (fx + 0.04, y0 + 0.365, PLINTH_H + 0.25),
                    (fx + 0.04, y0 + 0.365, DOOR_TOP - 0.15), (fx, y0 + 0.365, DOOR_TOP - 0.15)],
                   "stone_light", (0, 1, 0), zr, (0.74, 0.72, 0.68))
    xw = DOOR_W / 2 + 0.4
    closed_prism(b, [(-xw, y0, DOOR_TOP), (xw, y0, DOOR_TOP), (xw, y0 + 0.34, DOOR_TOP), (-xw, y0 + 0.34, DOOR_TOP)],
                 [(-xw, y0, DOOR_TOP + 0.48), (xw, y0, DOOR_TOP + 0.48), (xw, y0 + 0.34, DOOR_TOP + 0.48), (-xw, y0 + 0.34, DOOR_TOP + 0.48)],
                 "stone_light", zr, MARBLE, 0.9)
    b.quad_lm([(xw - 0.02, y0 + 0.345, DOOR_TOP + 0.03), (-xw + 0.02, y0 + 0.345, DOOR_TOP + 0.03),
               (-xw + 0.02, y0 + 0.345, DOOR_TOP + 0.45), (xw - 0.02, y0 + 0.345, DOOR_TOP + 0.45)], GA.uv("frieze"))
    zc = DOOR_TOP + 0.48
    xc = xw + 0.12
    closed_prism(b, [(-xc, y0, zc), (xc, y0, zc), (xc, y0 + 0.48, zc), (-xc, y0 + 0.48, zc)],
                 [(-xc, y0, zc + 0.14), (xc, y0, zc + 0.14), (xc, y0 + 0.48, zc + 0.14), (-xc, y0 + 0.48, zc + 0.14)],
                 "stone_light", zr, (1.0, 0.99, 0.96), 0.8)
    # inscription panel: the scrolled outline of make_atlas.inscription(), as a slab, the drawing on its face
    PW, PH = 2.5, 1.35
    TH = 0.3
    zb = zc + 0.16
    out = []
    out.append((0.02, 0.0))
    out.append((0.02, 0.56))
    out.append((0.07, 0.58))
    for i in range(1, 20):
        t = i / 20
        u = 0.07 + 0.86 * t
        v = 1 - (0.42 - 0.3 * math.sin(math.pi * t) ** 0.7 - 0.06 * math.sin(3 * math.pi * t) ** 2)
        out.append((u, v))
    out += [(0.93, 0.58), (0.98, 0.56), (0.98, 0.0)]
    pts = [((u - 0.5) * PW, zb + v * PH) for u, v in out]
    ring0 = [(x, y0, z) for x, z in pts]
    ring1 = [(x, y0 + TH, z) for x, z in pts]
    n = len(pts)
    for i in range(n):            # sides only + back skipped: the front is the drawing
        j = (i + 1) % n
        q = [ring0[i], ring0[j], ring1[j], ring1[i]]
        mx = (ring0[i][0] + ring0[j][0]) / 2
        mz = (ring0[i][2] + ring0[j][2]) / 2
        b.face(q, "stone_light", (mx, 0.0, mz - (zb + PH * 0.5)), zr, (0.86, 0.84, 0.8))
    b.face(list(reversed(ring1)), "stone_light", (0, 1, 0), zr, MARBLE)   # marble face under the drawing
    b.quad_lm([(PW / 2, y0 + TH + 0.005, zb), (-PW / 2, y0 + TH + 0.005, zb), (-PW / 2, y0 + TH + 0.005, zb + PH), (PW / 2, y0 + TH + 0.005, zb + PH)],
              GA.uv("inscr"))


def plinth(b):
    """Stone base: a 0.45 m plinth ring round the foot with a moulded coping, open at the door, three steps up."""
    zr = (-1.0, 3.0)
    gap = math.radians(15.0)
    n = 40
    r0, r1 = r_body(PLINTH_H) - 0.05, PLINTH_R
    prof = [(r1, -0.3), (r1, PLINTH_H - 0.12), (r1 + 0.05, PLINTH_H - 0.07), (r1 + 0.05, PLINTH_H - 0.02), (r1 - 0.03, PLINTH_H)]
    for i in range(n):
        a0 = gap + (TAU - 2 * gap) * i / n
        a1 = gap + (TAU - 2 * gap) * (i + 1) / n
        col = mul((1.0, 0.97, 0.92), 0.84 + 0.12 * h01(i, 77))
        for (ra, za), (rb_, zb_) in zip(prof, prof[1:]):
            nr, nz = zb_ - za, -(rb_ - ra)
            am = (a0 + a1) / 2
            b.face([cyl(a0, za, ra), cyl(a1, za, ra), cyl(a1, zb_, rb_), cyl(a0, zb_, rb_)], "stone",
                   (nr * math.sin(am), nr * math.cos(am), nz), zr, col)
        b.face([cyl(a0, PLINTH_H, r1 - 0.03), cyl(a1, PLINTH_H, r1 - 0.03), cyl(a1, PLINTH_H, r0), cyl(a0, PLINTH_H, r0)],
               "stone_light", (0, 0, 1), zr, mul((1.0, 0.98, 0.94), 0.9 + 0.08 * h01(i, 78)))
    for a in (gap, -gap):          # end faces at the door gap
        b.face([cyl(a, -0.3, r0), cyl(a, -0.3, r1), cyl(a, PLINTH_H, r1), cyl(a, PLINTH_H, r0)], "stone",
               (math.cos(a) * (1 if a > 0 else -1), -math.sin(a) * (1 if a > 0 else -1), 0), zr, (0.8, 0.78, 0.74))
    # steps and the landing in front of the door
    hw = r0 * math.sin(gap) - 0.04
    for y_a, y_b, zt in ((r0 - 0.3, r1 - 0.62, PLINTH_H), (r1 - 0.62, r1 - 0.2, 0.3), (r1 - 0.2, r1 + 0.28, 0.15)):
        closed_prism(b, [(-hw, y_a, -0.3), (hw, y_a, -0.3), (hw, y_b, -0.3), (-hw, y_b, -0.3)],
                     [(-hw, y_a, zt), (hw, y_a, zt), (hw, y_b, zt), (-hw, y_b, zt)], "stone_light", zr,
                     (0.95, 0.93, 0.9), 0.85)
    for sx in (-1, 1):          # cheek blocks between the steps and the plinth's ends
        q = [(hw, r0 - 0.4), (r0 * math.sin(gap) + 0.02, r0 - 0.4), (r1 * math.sin(gap) + 0.02, r1 * math.cos(gap)), (hw, r1 * math.cos(gap) + 0.05)]
        closed_prism(b, [(sx * x, y, -0.3) for x, y in q][::sx], [(sx * x, y, PLINTH_H + 0.14) for x, y in q][::sx], "stone_light", zr,
                     (0.9, 0.88, 0.84), 0.85)


def gallery(b, zr):
    """16 stone piers with ball finials; between them the wrought-iron scroll panel (two-sided atlas cut-out) and a
    wooden handrail."""
    RR = 6.84
    D = Z_DECK
    uv = GA.uv("rail")
    for i in range(16):
        ph = i * TAU / 16
        nn = radial(ph)
        c = (nn[0] * RR, nn[1] * RR)
        box3(b, c, (nn[0], nn[1]), 0.16, 0.16, D - 0.02, D + 1.05, "stone_light", zr, (0.95, 0.93, 0.88))
        box3(b, c, (nn[0], nn[1]), 0.21, 0.21, D + 1.05, D + 1.15, "stone_light", zr, (1.02, 1.0, 0.95))
        b.g.cyl(c[0], c[1], D + 1.15, D + 1.25, 0.075, 8, "stone_light", caps=False, smooth_=True, zr=zr)
        sphere(b, (c[0], c[1], D + 1.42), 0.2, 6, 4, "stone_light", zr, (1.02, 1.0, 0.95))
        a0, a1 = ph + 0.17 / RR, ph + TAU / 16 - 0.17 / RR
        p0, p1 = cyl(a0, 0, RR), cyl(a1, 0, RR)
        b.quad_lm([(p1[0], p1[1], D), (p0[0], p0[1], D), (p0[0], p0[1], D + 1.02), (p1[0], p1[1], D + 1.02)], uv,
                  two_sided=True)
        L = math.dist(p0, p1)
        u = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        box3(b, mid, u, L / 2 + 0.03, 0.055, D + 0.97, D + 1.06, "wood_dark", zr, (0.95, 0.88, 0.82))


def roof(b):
    ZR = (40.5, 54.0)
    # dark lead eave brim over the gallery, the flare and the cone
    prof = [(R_DRUM, Z_DRUM1), (5.86, Z_DRUM1 + 0.02), (5.95, 41.07), (5.95, 41.17), (5.84, 41.22), (5.5, 41.32),
            (5.1, 41.45), (4.6, 41.7), (R_CONE, Z_CONE)]
    CT = [0.0, 0.16, 0.38, 0.62, 0.84, 1.0]
    prof += [(R_CONE * (1 - t) ** 1.12, Z_CONE + t * (Z_TIP - Z_CONE)) for t in CT[1:]]
    ne = 8   # profile rows up to the cone base
    lathe(b, prof, NSEG, lambda j: "steel", ZR,
          lambda i, j: ((1.2, 1.16, 1.05) if j == 0 else mul(LEAD, 0.45) if j < 4 else mul(LEAD, 0.62) if j < ne else
                        mul(LEAD, (0.84 + 0.06 * (j % 2)) * (1.08 if i % 3 == 0 else 1.0))))
    # standing seams: 16 ribs up the cone
    for k in range(16):
        ph = k * TAU / 16 + TAU / 32
        nn, tt = radial(ph), (math.cos(ph), -math.sin(ph), 0.0)
        secs = []
        for t in CT[:-1]:
            r = R_CONE * (1 - t) ** 1.12
            z = Z_CONE + t * (Z_TIP - Z_CONE)
            s = 0.04 * (1 - 0.6 * t)
            P = lambda rr, ss: (nn[0] * rr + tt[0] * ss, nn[1] * rr + tt[1] * ss, z)
            secs.append([P(r - 0.03, -s), P(r - 0.03, s), P(r + 0.05, 0.0)])
        for a, c in zip(secs, secs[1:]):
            for i in range(3):
                j = (i + 1) % 3
                pts = [a[i], a[j], c[j], c[i]]
                mid = [sum(p[q] for p in pts) / 4 for q in range(3)]
                ax = [sum(p[q] for p in a + c) / 6 for q in range(3)]
                b.face(pts, "steel", tuple(mid[q] - ax[q] for q in range(3)), ZR, mul(LEAD, 1.12))
        b.face(secs[0], "steel", (0, 0, -1), ZR, mul(LEAD, 1.0))
        b.face(secs[-1], "steel", (0, 0, 1), ZR, mul(LEAD, 1.0))
    # four small gabled dormers low on the cone
    for k in range(4):
        ph = math.radians(45 + 90 * k)
        nn, tt = radial(ph), (math.cos(ph), -math.sin(ph))
        P = lambda r, s, z: (nn[0] * r + tt[0] * s, nn[1] * r + tt[1] * s, z)
        rf, ri, zd = 3.25, 1.9, 44.9      # a third of the way up the cone (refs/07)
        open_prism(b, [P(ri, -0.34, zd), P(rf, -0.34, zd), P(rf, 0.34, zd), P(ri, 0.34, zd)],
                   [P(ri, -0.34, zd + 0.8), P(rf, -0.34, zd + 0.8), P(rf, 0.34, zd + 0.8), P(ri, 0.34, zd + 0.8)],
                   "steel", ZR, mul(LEAD, 0.95), top=False)
        gab = lambda r: [P(r, -0.44, zd + 0.75), P(r, 0.44, zd + 0.75), P(r, 0.0, zd + 1.22)]
        closed_prism(b, gab(ri), gab(rf + 0.1), "steel", ZR, mul(LEAD, 0.8))
        gl = lambda r: [P(r, -0.19, zd + 0.15), P(r, 0.19, zd + 0.15), P(r, 0.19, zd + 0.55), P(r, 0.0, zd + 0.66),
                        P(r, -0.19, zd + 0.55)]
        closed_prism(b, gl(rf - 0.04), gl(rf + 0.03), "black", ZR, (1.0, 1.0, 1.2))
    # gilded finial (refs/01, 07): neck, big ball, a spindle swelling at its foot, a small ball and the long rod
    fin = finial([(0.0, -0.3), (0.34, -0.2), (0.3, 0.05), (0.15, 0.2), (0.15, 0.36), *ball(0.56, 0.9, 8), (0.14, 1.44), (0.14, 1.6),
                  (0.3, 1.78), (0.34, 2.0), (0.27, 2.5), (0.19, 3.1), (0.11, 3.5), (0.1, 3.6), *ball(0.17, 3.76, 4), (0.06, 3.96), (0.05, 5.2),
                  (0.0, 5.3)])
    lathe(b, fin, 12, lambda j: "yellow", (Z_TIP - 1.0, Z_TIP + 6.0), lambda i, j: mul(GOLD, 0.86 + 0.14 * (i % 2)))


def ball(r, z, n):
    return [(r * math.sin(math.pi * k / n), z - r * math.cos(math.pi * k / n)) for k in range(1, n)]


def finial(prof):
    return [(r, z + Z_TIP - 0.25) for r, z in prof]


# ---------------------------------------------------------------- FAR (<= 400 tris, inside the near piece)
def build_far():
    """A 10-sided lathe kept inside the near piece and 0.3 m inside the skyline's stand-in (far_standin.py), which is
    drawn from every distance: the two carry different haze and may not come close to each other."""
    b = TowerB()
    n = 10
    st = mul((1.0, 0.97, 0.93), 0.8)
    LT = (0.98, 0.96, 0.92)
    prof = [  # (r, z, swatch, colour of the band above this row)
        (5.5, Z_FOOT, "stone", st),
        (5.45, Z_BODY, "stone_light", (0.62, 0.6, 0.58)),
        (5.65, Z_SOFFIT - 0.05, "stone_light", (0.62, 0.6, 0.58)),
        (6.15, Z_SOFFIT + 0.3, "stone_light", (0.9, 0.88, 0.84)),
        (6.3, 30.75, "stone_light", (0.88, 0.86, 0.82)),
        (5.25, 31.3, "stone", (0.6, 0.58, 0.56)),
        (4.8, Z_ARC0 + 0.05, "stone", (0.62, 0.58, 0.56)),
        (4.8, Z_ARC1 + 0.1, "stone_light", (0.84, 0.82, 0.78)),
        (6.3, 37.46, "stone_light", LT),
        (4.35, 37.54, "stone_light", LT),
        (4.35, Z_DRUM1 - 0.05, "steel", mul(LEAD, 0.45)),
        (5.0, 41.06, "steel", mul(LEAD, 0.6)),
        (3.45, 41.9, "steel", mul(LEAD, 0.85)),
        (0.95, 49.2, "steel", mul(LEAD, 0.85)),
        (0.0, Z_TIP - 2.0, "steel", mul(LEAD, 0.85)),
    ]
    for j in range(len(prof) - 1):
        r0, z0, sw, col = prof[j]
        r1, z1 = prof[j + 1][0], prof[j + 1][1]
        nr, nz = (z1 - z0), -(r1 - r0)
        zr = {"stone": (Z_FOOT, 32.0), "stone_light": (26.0, 43.0), "steel": (40.5, 54.0)}[sw]
        for i in range(n):
            a0, a1 = TAU * i / n, TAU * (i + 1) / n
            pts = [cyl(a0, z0, r0), cyl(a1, z0, r0), cyl(a1, z1, r1), cyl(a0, z1, r1)]
            if r1 < 1e-6:
                pts = pts[:3]
            am = (a0 + a1) / 2
            b.face(pts, sw, (nr * math.sin(am), nr * math.cos(am), nz), zr, col)
    lathe(b, finial([(0.0, -0.2), (0.1, 0.1), (0.1, 0.45), (0.4, 0.72), (0.4, 1.05), (0.08, 1.42), (0.22, 1.95), (0.08, 3.2), (0.0, 4.6)]), 5,
          lambda j: "yellow", (Z_TIP - 1.0, Z_TIP + 6.0), lambda i, j: GOLD, smooth=False)
    return b


def col_pieces(C):
    """Collision: the body + plinth as eight 45-degree wedges (centre + three rim points, r 8.3) and the steps."""
    w = lambda p: to_world(p)[:2]
    eps = math.radians(0.2)
    for k in range(8):
        a0, a1 = TAU * k / 8 + eps, TAU * (k + 1) / 8 - eps
        am = (a0 + a1) / 2
        ring = [w(cyl(am, 0, 0.08)), w(cyl(a0, 0, PLINTH_R + 0.15)), w(cyl(am, 0, (PLINTH_R + 0.15) / math.cos(TAU / 32))),
                w(cyl(a1, 0, PLINTH_R + 0.15))]
        C.prism(ring, Z0 - 2.0, Z0 + Z_BODY)
    r1 = PLINTH_R
    hw = (r_body(PLINTH_H) - 0.05) * math.sin(math.radians(15.0))
    C.prism([w((-hw, r1 + 0.05, 0)), w((hw, r1 + 0.05, 0)), w((hw, r1 + 0.3, 0)), w((-hw, r1 + 0.3, 0))], Z0 - 1.0, Z0 + 0.15)
