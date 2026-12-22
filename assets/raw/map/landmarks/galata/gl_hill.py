# The hillside under Galata Kulesi for build_galata.py. The block between the square and Bankalar Caddesi is a flat
# courtyard at ~3 m in city.glb with sheds floating at the old slope's heights. This piece rebuilds the slope: 2.5 m
# rubble terraces through the old heights, and on them rows of 2-4 storey houses shoulder to shoulder with narrow lanes
# between, facing downhill. Roofs stay under the sight line from Kamondo's foot to the tower and under the viewing
# terrace. Kit trees that still fit keep their place on planters; the sheds and everything else a house covers go
# (dress_clear). Nothing here is reachable by car, so it carries no collision.
import math

import gl_dress
import gl_kamondo
import gl_site
import gl_stairs
from gl_geo import B, box3, h01, mul, open_prism, point_in_poly
from gl_houses import RUBBLE, House, hill_house, hill_top, tower_cap
from gl_kit import tiled

X_MIN, X_MAX = -1126.0, -976.0
WEST_Z = 4.0                # floor of the lowest houses west of Kamondo: the courtyard rises to 3.95 m there
# what stands west of gl_dress's mask (same rows): (kind, x, y, z, rz, sx, sy)
WEST = [("hut", -1111.58, -710.97, 4.33, -0.681, 1.0, 0.55), ("hut", -1118.96, -705.18, 4.38, -0.704, 1.0, 0.55),
        ("hut", -1118.82, -694.89, 5.76, -0.713, 1.0, 0.55), ("tree", -1113.67, -696.06, 6.39, -2.567, 1.3, 1.3), ("tree", -1103.46, -714.08, 4.71, 2.66, 1.23, 1.23)]
PROPS = gl_dress.PROPS + WEST
Z_BASE, STEP = 3.0, 2.5
WALL_FOOT = 1.0


def hut_poly(x, y, rz, sx, sy, grow=0.0):
    u, v = (math.cos(rz), math.sin(rz)), (-math.sin(rz), math.cos(rz))
    L, D = 4.0 * sx, 10.0 * sy
    a, b0, b1 = -grow, L + grow, D + grow
    return [(x + u[0] * a - v[0] * grow, y + u[1] * a - v[1] * grow), (x + u[0] * b0 - v[0] * grow, y + u[1] * b0 - v[1] * grow),
            (x + u[0] * b0 + v[0] * b1, y + u[1] * b0 + v[1] * b1), (x + u[0] * a + v[0] * b1, y + u[1] * a + v[1] * b1)]


def samples():
    """(x, y, z, weight) the height field passes through."""
    out = []
    for kind, x, y, z, rz, sx, sy in PROPS:
        if kind == "hut":
            p = hut_poly(x, y, rz, sx, sy)
            cx, cy = sum(q[0] for q in p) / 4, sum(q[1] for q in p) / 4
            out.append((cx, cy, z - 0.6, 1.0))
        else:
            out.append((x, y, z, 1.0))
    # Yüksek Kaldırım's sides: the ground beside the stairs follows them a little below the steps
    Fy = gl_stairs.Frame(gl_stairs.YUK_O, gl_stairs.YUK_U)
    for a in range(10, 73, 6):
        for s in (-13.0, 13.0):
            x, y = Fy.xy(s, a)
            out.append((x, y, gl_stairs.ywalk(a) - 0.5, 0.7))
    # Kamondo's top landing and the viewing terrace's foot
    Fk = gl_stairs.Frame(gl_kamondo.KAM_O, gl_kamondo.KAM_U)
    for s in (-6.0, 0.0, 6.0):
        x, y = Fk.xy(s, gl_kamondo.V_END + 2.0)
        out.append((x, y, gl_kamondo.Z_T - 0.3, 1.0))
    for p in gl_site.DECK_BACK:
        out.append((p[0], p[1] - 3.0, 17.5, 0.7))
    return out


def height_field(S):
    def H(x, y):
        num = den = 0.0
        for sx, sy, sz, w in S:
            d2 = (x - sx) ** 2 + (y - sy) ** 2
            k = w / (d2 + 9.0) ** 1.6
            num += k * sz
            den += k
        return num / den
    return H


def excluded_polys():
    polys = []
    for _, pts in gl_dress.BUILDINGS.values():
        cx, cy = sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4
        polys.append([(cx + (p[0] - cx) * 1.06, cy + (p[1] - cy) * 1.06) for p in pts])
    # the terrace deck (+ wall), Kamondo's footprint, Yüksek Kaldırım's stair and shop band
    deck = gl_site.deck_outline()
    cx, cy = sum(p[0] for p in deck) / len(deck), sum(p[1] for p in deck) / len(deck)
    polys.append([(cx + (p[0] - cx) * 1.12, cy + (p[1] - cy) * 1.12) for p in deck])
    Fk = gl_stairs.Frame(gl_kamondo.KAM_O, gl_kamondo.KAM_U)
    polys.append([Fk.xy(-9.4, -1.0), Fk.xy(9.4, -1.0), Fk.xy(9.4, gl_kamondo.V_END + 0.4), Fk.xy(-9.4, gl_kamondo.V_END + 0.4)])
    return polys


def is_yard(i, j):
    """Courtyard under mask cell (i, j); west of the snapshot it goes on between the kit houses (excluded_polys)."""
    if not 0 <= j < len(gl_dress.MASK) or i >= len(gl_dress.MASK[0]):
        return False
    return gl_dress.MASK[j][i] == "#" if i >= 0 else j >= 25


def in_mask(x, y):
    i, j = int((x - gl_dress.MASK_X0) // gl_dress.MASK_CELL), int((y - gl_dress.MASK_Y0) // gl_dress.MASK_CELL)
    return X_MIN <= x <= X_MAX and is_yard(i, j)


def in_yuksek(x, y, grow=0.0):
    """True on Yüksek Kaldırım's street or inside one of its houses."""
    s, a = gl_stairs.Frame(gl_stairs.YUK_O, gl_stairs.YUK_U).local(x, y)
    return (-2.0 < a < 84.0 and abs(s) < gl_stairs.HW + 0.45 + grow) or any(in_house(h, x, y, grow) for h in gl_stairs.HOUSES)


def in_house(h, x, y, grow=0.0):
    dx, dy = x - h.o[0], y - h.o[1]
    l, m = dx * h.u[0] + dy * h.u[1], -(dx * h.n[0] + dy * h.n[1])
    return -grow < l < h.w + grow and -grow < m < h.d + grow


def near_street(x, y):
    """Close enough to one of the two stairs for a wall there to be looked at."""
    s, a = gl_stairs.Frame(gl_stairs.YUK_O, gl_stairs.YUK_U).local(x, y)
    s2, v = gl_stairs.Frame(gl_kamondo.KAM_O, gl_kamondo.KAM_U).local(x, y)
    return (abs(s) < 9.0 and a < 85.0) or (abs(s2) < 16.0 and v < 34.0)


ROW_V, ROW_D, LANE = gl_kamondo.V_END + 3.3, 7.6, 2.3       # Banker Sokak's house row above Kamondo; the rows' depth


def plan(level_of, polys):
    """[(House, floor z, storeys, k, near)]: rows across the slope in Kamondo's frame."""
    F = gl_stairs.Frame(gl_kamondo.KAM_O, gl_kamondo.KAM_U)
    deck = gl_site.deck_outline()
    cd = (sum(p[0] for p in deck) / len(deck), sum(p[1] for p in deck) / len(deck))

    def fits(s, v, w, d):
        nl, nm = math.ceil(w) + 1, math.ceil(d) + 1
        for i in range(nl + 1):
            for j in range(nm + 1):
                x, y = F.xy(s - 0.25 + (w + 0.5) * i / nl, v - 0.4 + (d + 0.8) * j / nm)
                if not in_mask(x, y) or in_yuksek(x, y, 0.5) or any(point_in_poly((x, y), p) for p in polys):
                    return False
        return True

    out = []
    for r in range(-3, 7):
        v = ROW_V + r * (ROW_D + LANE)
        s, run = -72.0, 0
        while s < 112.0:
            k = r * 40 + int(s * 3)
            near = r == 0 and -13.0 < s < 9.0
            w = 5.2 + 2.0 * h01(k, 1)
            opt = next(((ww, d) for ww, d in ((w, ROW_D), (5.2, 6.4), (4.6, 5.0)) if fits(s, v, ww, d)), None)
            if not opt:
                s, run = s + 0.7, 0
                continue
            w, d = opt
            H = House(F.xy(s, v), F.n, w, d)
            mid = H.p(w / 2, 0.0, 0)
            zf = gl_kamondo.Z_T if near else level_of(mid[0], mid[1])
            if mid[0] < -1096.0:
                zf = max(zf, WEST_Z)
            floors = 3 + int(h01(k, 2) * 1.8)
            cap = tower_cap(H.corners)
            if math.dist(H.p(w / 2, d / 2, 0)[:2], cd) < 26.0:
                cap = min(cap, 23.5)
            while floors > 2 and hill_top(zf, floors) + 0.8 > cap:
                floors -= 1
            out.append((H, zf, floors, k, near, (r, round(s, 2), round(s + w, 2))))
            s, run = s + w + 0.02, run + 1
            if run == 4:
                s, run = s + 2.0, 0
    return out


def props():
    """The old dressing inside the block: (sheds, everything else)."""
    ps = [p for p in PROPS if in_mask(p[1], p[2])]
    return [p for p in ps if p[0] == "hut"], [p for p in ps if p[0] != "hut"]


CLEAR = []       # dress_clear rules, filled by build()
CUT = {(-976.5, -721.2), (-1082.3, -691.9), (-1103.5, -714.1)}      # old trees whose crowns grow through the new walls (lm_sweep)


def clear_rules(houses):
    huts, rest = props()
    r = lambda pts: [[round(x, 2), round(y, 2)] for x, y in pts]
    rules = [dict(poly=r(hut_poly(p[1], p[2], p[4], p[5], p[6], 0.6)), kinds=["K_ground_w4", "K_roof_hip_w4"]) for p in huts]
    kept = []
    for p in rest:
        x, y = p[1], p[2]
        g = 1.7 * p[5] if p[0] == "tree" else 0.9
        if (round(x, 1), round(y, 1)) in CUT or in_yuksek(x, y, g) or any(in_house(h[0], x, y, g) for h in houses):
            rules.append(dict(poly=r([(x - 0.5, y - 0.5), (x + 0.5, y - 0.5), (x + 0.5, y + 0.5), (x - 0.5, y + 0.5)]),
                              kinds=["K_tree", "K_water_tank", "K_pot"]))
        else:
            kept.append(p)
    return rules, kept


def build(C):
    b = B()
    zr = (0.0, 22.0)
    H = height_field(samples())
    polys = excluded_polys()
    level_of = lambda x, y: max(Z_BASE, Z_BASE + math.floor((H(x, y) - Z_BASE) / STEP + 1e-6) * STEP)
    houses = plan(level_of, polys)
    rules, kept = clear_rules(houses)
    CLEAR.extend(rules)
    mask = gl_dress.MASK
    X0, Y0, CELL = gl_dress.MASK_X0, gl_dress.MASK_Y0, gl_dress.MASK_CELL
    NY, NX = len(mask), len(mask[0])
    # caps: a cell next to a kept tree may not stand above its foot, nor one in front of a house above its floor
    caps = [(x, y, 1.6, z - 0.05) for kind, x, y, z, rz, sx, sy in kept]
    level = {}
    for j in range(NY):
        for i in range(int((X_MIN - X0) // CELL), NX):
            x0, y0 = X0 + CELL * i, Y0 + CELL * j
            cx, cy = x0 + CELL / 2, y0 + CELL / 2
            if not is_yard(i, j) or not (X_MIN <= cx <= X_MAX):
                continue
            corners = [(x0, y0), (x0 + CELL, y0), (x0 + CELL, y0 + CELL), (x0, y0 + CELL), (cx, cy)]
            if any(point_in_poly(p, poly) for p in corners for poly in polys) or any(in_yuksek(*p) for p in corners):
                continue
            if any(all(in_house(h[0], *p) for p in corners) for h in houses):
                continue
            h = H(cx, cy)
            for x, y, r, zc in caps:
                if min(math.hypot(p[0] - x, p[1] - y) for p in corners) < r:
                    h = min(h, zc)
            for hs in houses:
                f = hs[0].p(hs[0].w / 2, -0.6, 0)
                if abs(f[0] - cx) + abs(f[1] - cy) < 6.0 and any(in_house(hs[0], *p, 1.0) and -1.0 < -((p[0] - hs[0].o[0]) * hs[0].n[0] + (p[1] - hs[0].o[1]) * hs[0].n[1]) < 0.3 for p in corners):
                    h = min(h, hs[1])
            lv = Z_BASE + math.floor((h - Z_BASE) / STEP + 1e-6) * STEP
            if lv > Z_BASE + 0.1:
                level[(i, j)] = lv
    # tops: greedy rectangles per level
    done = set()
    for (i, j), lv in sorted(level.items(), key=lambda t: (t[0][1], t[0][0])):
        if (i, j) in done:
            continue
        i1 = i
        while (i1 + 1, j) in level and level[(i1 + 1, j)] == lv and (i1 + 1, j) not in done:
            i1 += 1
        j1 = j
        while all((ii, j1 + 1) in level and level[(ii, j1 + 1)] == lv and (ii, j1 + 1) not in done for ii in range(i, i1 + 1)):
            j1 += 1
        for ii in range(i, i1 + 1):
            for jj in range(j, j1 + 1):
                done.add((ii, jj))
        xa, xb = X0 + CELL * i, X0 + CELL * (i1 + 1)
        ya, yb = Y0 + CELL * j, Y0 + CELL * (j1 + 1)
        k = int(round((lv - Z_BASE) / STEP))
        col = mul((0.95, 1.0, 0.86), 0.88 + 0.1 * h01(i, j, 3)) if k % 2 else mul((1.0, 0.98, 0.85), 0.9 + 0.08 * h01(i, j, 4))
        b.face([(xa, ya, lv), (xb, ya, lv), (xb, yb, lv), (xa, yb, lv)], "hill", (0, 0, 1), zr, col)
    # walls: every cell edge where this cell stands higher than its neighbour (or the neighbour is courtyard ground)
    runs = {}
    for (i, j), lv in level.items():
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = level.get((i + di, j + dj))
            lo = nb if nb is not None else WALL_FOOT
            if lo >= lv - 1e-6:
                continue
            if di:   # vertical line x = const, runs along y
                xl = X0 + CELL * (i + (1 if di > 0 else 0))
                key = ("x", round(xl, 3), di, lo, lv)
                runs.setdefault(key, []).append(j)
            else:
                yl = Y0 + CELL * (j + (1 if dj > 0 else 0))
                key = ("y", round(yl, 3), dj, lo, lv)
                runs.setdefault(key, []).append(i)
    walls = 0
    for (ax, line, d, lo, hi), idx in runs.items():
        idx.sort()
        segs = []
        for t in idx:
            if segs and t == segs[-1][1] + 1:
                segs[-1][1] = t
            else:
                segs.append([t, t])
        for t0, t1 in segs:
            if ax == "x":
                p0, p1 = (line, Y0 + CELL * t0), (line, Y0 + CELL * (t1 + 1))
                nrm = (d, 0, 0)
            else:
                p0, p1 = (X0 + CELL * t0, line), (X0 + CELL * (t1 + 1), line)
                nrm = (0, d, 0)
            if not near_street((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2):
                b.face([(p0[0], p0[1], lo), (p1[0], p1[1], lo), (p1[0], p1[1], hi - 0.22), (p0[0], p0[1], hi - 0.22)], "stone", nrm, zr, mul(RUBBLE[2], 0.95))
                continue
            tiled(b, (lambda t, z: (line, t, z)) if ax == "x" else (lambda t, z: (t, line, z)),
                  [(p0[1] if ax == "x" else p0[0], lo), (p1[1] if ax == "x" else p1[0], lo), (p1[1] if ax == "x" else p1[0], hi - 0.22),
                   (p0[1] if ax == "x" else p0[0], hi - 0.22)], "cobble", 5.0, nrm, RUBBLE[2], off=(0.0, Z_BASE))
            # coping: a pale band on the wall head, 5 cm proud
            o = (nrm[0] * 0.05, nrm[1] * 0.05)
            b.face([(p0[0] + o[0], p0[1] + o[1], hi - 0.22), (p1[0] + o[0], p1[1] + o[1], hi - 0.22),
                    (p1[0] + o[0], p1[1] + o[1], hi + 0.04), (p0[0] + o[0], p0[1] + o[1], hi + 0.04)], "stone_light", nrm, zr,
                   (1.0, 0.98, 0.94))
            walls += 1
    # planters under the kept trees, a stone foot under kept tanks and pots
    planters = 0
    for kind, x, y, z, rz, sx, sy in kept:
        lv = level.get((int((x - X0) // CELL), int((y - Y0) // CELL)), 2.6)
        if z < lv + 0.12:
            continue
        planters += 1
        if kind == "tree":
            ring = [(x + 1.25 * math.cos(2 * math.pi * k / 8), y + 1.25 * math.sin(2 * math.pi * k / 8)) for k in range(8)]
            open_prism(b, [(p[0], p[1], lv - 0.1) for p in ring], [(p[0], p[1], z + 0.08) for p in ring], "stone", zr, (0.9, 0.86, 0.8), top=False)
            b.face([(p[0], p[1], z + 0.08) for p in ring], "plant_dark", (0, 0, 1), zr, (1.0, 1.0, 1.0))
        else:
            box3(b, (x + 0.6, y + 0.2), (1.0, 0.0), 1.4, 0.9, lv - 0.1, z, "stone", zr, (0.88, 0.85, 0.8))
    # Banker Sokak: the lane along the house row above Kamondo's landing
    Fk = gl_stairs.Frame(gl_kamondo.KAM_O, gl_kamondo.KAM_U)
    lane = [(-13.0, gl_kamondo.V_END + 0.5), (13.0, gl_kamondo.V_END + 0.5), (13.0, ROW_V + 0.3), (-13.0, ROW_V + 0.3)]
    tiled(b, lambda s_, v: Fk.p(s_, v, gl_kamondo.Z_T - 0.03), lane, "cobble", 4.0, (0, 0, 1), (0.9, 0.84, 0.76))
    # the houses
    tops = {h[5]: hill_top(h[1], h[2]) for h in houses}
    for hs, zf, floors, k, near, (r, s0, s1) in houses:
        left = next((t for (r2, a, c), t in tops.items() if r2 == r and abs(c - s0) < 0.1), 0.0)
        right = next((t for (r2, a, c), t in tops.items() if r2 == r and abs(a - s1) < 0.1), 0.0)
        zb = min(level_of(*q) for q in hs.corners) - 2.6
        cover = sum(max(0.0, min(s1, c) - max(s0, a)) for r2, a, c in tops if r2 == r - 1)
        hill_house(b, hs, zb, zf, floors, k, near, left, right, cover > 0.6 * (s1 - s0))
    print("HILL cells", len(level), "walls", walls, "planters", planters, "houses", len(houses), "cleared", len(rules), "kept", len(kept))
    return [("lmx_galata_yamac", b.g)]
