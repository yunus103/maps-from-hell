# The hillside under Galata Kulesi for build_galata.py. The block between the square and Bankalar Caddesi is a flat
# courtyard at ~3 m in city.glb while its huts and trees still stand at the old slope's heights (up to 18 m), so it
# reads as a cliff with floating sheds. This piece terraces it: a smooth height field through the dressing's own
# heights (and the stairs' and terrace's edges), cut into 2.5 m garden terraces on a 2 m grid with rubble retaining
# walls and pale copings, stone plinths under the huts that stand higher than their terrace and raised planters under
# the trees. The ground stays frozen; nothing here is reachable by car (houses, the terrace parapet and the stairs'
# bollards close the block), so it carries no collision.
import math

import gl_dress
import gl_site
import gl_stairs
from gl_geo import B, box3, h01, mul, open_prism, point_in_poly

X_MIN, X_MAX = -1098.0, -976.0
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
    for kind, x, y, z, rz, sx, sy in gl_dress.PROPS:
        if kind == "hut":
            p = hut_poly(x, y, rz, sx, sy)
            cx, cy = sum(q[0] for q in p) / 4, sum(q[1] for q in p) / 4
            out.append((cx, cy, z - 0.6, 1.0))
        else:
            out.append((x, y, z, 1.0))
    # Yüksek Kaldırım's sides: the ground beside the stairs follows them a little below the steps
    Fy = gl_stairs.Frame(gl_stairs.YUK_O, gl_stairs.YUK_U)
    for a in range(10, 73, 6):
        for s in (-11.0, 11.0):
            x, y = Fy.xy(s, a)
            out.append((x, y, gl_stairs.ywalk(a) - 1.5, 0.7))
    # Kamondo's top landing and the viewing terrace's foot
    Fk = gl_stairs.Frame(gl_stairs.KAM_O, gl_stairs.KAM_U)
    for s in (-6.0, 0.0, 6.0):
        x, y = Fk.xy(s, gl_stairs.V_END + 2.0)
        out.append((x, y, gl_stairs.Z_T - 0.3, 1.0))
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
    Fk = gl_stairs.Frame(gl_stairs.KAM_O, gl_stairs.KAM_U)
    polys.append([Fk.xy(-9.4, -1.0), Fk.xy(9.4, -1.0), Fk.xy(9.4, gl_stairs.V_END + 0.4), Fk.xy(-9.4, gl_stairs.V_END + 0.4)])
    return polys


def yuksek_band(x, y):
    """True inside Yüksek Kaldırım's stair and its houses (the houses' depth is checked against gl_stairs' rows)."""
    Fy = gl_stairs.Frame(gl_stairs.YUK_O, gl_stairs.YUK_U)
    s, a = Fy.local(x, y)
    if -2.0 < a < 84.0 and abs(s) < 3.7:
        return True
    for side, a0, a1, d in gl_stairs.HOUSES:
        if a0 - 0.3 < a < a1 + 0.3 and 3.0 < s * side < 3.25 + d + 0.4:
            return True
    return False


def build(C):
    b = B()
    zr = (0.0, 22.0)
    S = samples()
    H = height_field(S)
    polys = excluded_polys()
    mask = gl_dress.MASK
    X0, Y0, CELL = gl_dress.MASK_X0, gl_dress.MASK_Y0, gl_dress.MASK_CELL
    NY, NX = len(mask), len(mask[0])
    # caps: a cell under or next to a prop may not stand above that prop's foot
    caps = []
    for kind, x, y, z, rz, sx, sy in gl_dress.PROPS:
        if kind == "hut":
            caps.append((hut_poly(x, y, rz, sx, sy, 1.2), None, z - 0.25))
        else:
            caps.append((None, (x, y, 1.6 if kind == "tree" else 1.0), z - 0.05))
    level = {}
    for j in range(NY):
        for i in range(NX):
            x0, y0 = X0 + CELL * i, Y0 + CELL * j
            cx, cy = x0 + CELL / 2, y0 + CELL / 2
            if mask[j][i] != "#" or not (X_MIN <= cx <= X_MAX):
                continue
            corners = [(x0, y0), (x0 + CELL, y0), (x0 + CELL, y0 + CELL), (x0, y0 + CELL), (cx, cy)]
            if any(point_in_poly(p, poly) for p in corners for poly in polys):
                continue
            if any(yuksek_band(*p) for p in corners):
                continue
            h = H(cx, cy)
            for poly, circ, zc in caps:
                if poly is not None:
                    if any(point_in_poly(p, poly) for p in corners):
                        h = min(h, zc)
                elif min(math.hypot(p[0] - circ[0], p[1] - circ[1]) for p in corners) < circ[2]:
                    h = min(h, zc)
            lv = Z_BASE + math.floor((h - Z_BASE) / STEP + 1e-6) * STEP
            if lv > Z_BASE + 0.1:
                level[(i, j)] = lv
    # tops: greedy rectangles per level
    done = set()
    tops = 0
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
        tops += 1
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
            col = mul((1.0, 0.97, 0.9), 0.78 + 0.14 * h01(round(line), t0, 7))
            b.face([(p0[0], p0[1], lo), (p1[0], p1[1], lo), (p1[0], p1[1], hi - 0.22), (p0[0], p0[1], hi - 0.22)], "stone", nrm, zr,
                   [mul(col, 0.8), mul(col, 0.8), col, col])
            # coping: a pale band on the wall head, 5 cm proud
            o = (nrm[0] * 0.05, nrm[1] * 0.05)
            b.face([(p0[0] + o[0], p0[1] + o[1], hi - 0.22), (p1[0] + o[0], p1[1] + o[1], hi - 0.22),
                    (p1[0] + o[0], p1[1] + o[1], hi + 0.04), (p0[0] + o[0], p0[1] + o[1], hi + 0.04)], "stone_light", nrm, zr,
                   (1.0, 0.98, 0.94))
            walls += 1
    # plinths under huts standing above their terrace, planters under trees
    def lv_at(x, y):
        i, j = int((x - X0) // CELL), int((y - Y0) // CELL)
        return level.get((i, j))

    plinths = 0
    for kind, x, y, z, rz, sx, sy in gl_dress.PROPS:
        if not (X_MIN <= x <= X_MAX):
            continue
        if kind == "hut":
            poly = hut_poly(x, y, rz, sx, sy, 0.15)
            lvs = [lv_at(*p) for p in poly]
            known = [v for v in lvs if v is not None]
            base = min(known) if known else 2.6
            if z - 1.45 > base + 0.05:
                ring0 = [(p[0], p[1], base - 0.1) for p in poly]
                ring1 = [(p[0], p[1], z - 1.4) for p in poly]
                open_prism(b, ring0, ring1, "stone", zr, (0.86, 0.83, 0.78), top=True)
                plinths += 1
        elif kind == "tree":
            base = lv_at(x, y)
            base = base if base is not None else 2.6
            if z > base + 0.12:
                r = 1.25
                ring = [(x + r * math.cos(2 * math.pi * k / 8), y + r * math.sin(2 * math.pi * k / 8)) for k in range(8)]
                open_prism(b, [(p[0], p[1], base - 0.1) for p in ring], [(p[0], p[1], z + 0.08) for p in ring], "stone", zr,
                           (0.9, 0.86, 0.8), top=False)
                b.face([(p[0], p[1], z + 0.08) for p in ring], "plant_dark", (0, 0, 1), zr, (1.0, 1.0, 1.0))
                plinths += 1
        else:
            base = lv_at(x, y)
            base = base if base is not None else 2.6
            if z > base + 0.12:
                box3(b, (x + 0.6, y + 0.2), (1.0, 0.0), 1.4, 0.9, base - 0.1, z, "stone", zr, (0.88, 0.85, 0.8))
                plinths += 1
    print("HILL cells", len(level), "tops", tops, "walls", walls, "plinths", plinths)
    return [("lmx_galata_yamac", b.g)]
