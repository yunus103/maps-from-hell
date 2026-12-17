# Bespoke (non-modular) city geometry, built with the kit's own geometry builder (kit/kit_lib.G) so it shares
# the kit atlas (M_kit palette cells, ground tiles, leaf cards), the sign atlas and the per-corner "Col" colour.
# Everything here ends up in collection CITY -> public/map/city.glb. Blender coordinates, Z up.
# Objects with a local origin (landmarks, sheds) are built around (0, 0, 0) so the kit's height-based AO and
# gradient work, then placed by the object transform.
import math
import random

from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, tessellate_polygon

import kit_lib
from kit_lib import G, TILES, Fr, AW, AH

import plan as PL

LG, L = PL.G, PL.L


# ------------------------------------------------------------------ tiling helpers


# Ground tile repeat (m per tile): the setts are drawn twice as dense as the kit's own TILES step.
STEP = {k: v[3] for k, v in TILES.items()}
STEP["cobble"] /= 2.0
STEP["cobble_warm"] /= 2.0


def tile_uv(tile, fu, fv, inset=None):
    # The cobble / paver tiles wrap seamlessly, so they use (almost) their whole cell: cropping them makes a seam
    # at every tile boundary. 1.5 px keeps the atlas neighbours from bleeding at full resolution.
    if inset is None:
        inset = 1.5
    x, y, n, _ = TILES[tile]
    return ((x + inset + fu * (n - 2 * inset)) / AW, (y + inset + fv * (n - 2 * inset)) / AH)


def _clip(poly, axis, val, keep_ge):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ina = (a[axis] >= val) if keep_ge else (a[axis] <= val)
        inb = (b[axis] >= val) if keep_ge else (b[axis] <= val)
        if ina:
            out.append(a)
        if ina != inb:
            t = (val - a[axis]) / (b[axis] - a[axis])
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(3)))
    return out


def tile_poly(g, poly, tile, shade=1.0, rot=0.0):
    """Planar-ish polygon (x, y, z) tiled with a seamless atlas tile on a world grid (rotated by rot)."""
    step = STEP[tile]
    c, s = math.cos(rot), math.sin(rot)
    fw = lambda p: (p[0] * c + p[1] * s, -p[0] * s + p[1] * c, p[2])
    bw = lambda p: (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])
    loc = [fw(p) for p in poly]
    tris = tessellate_polygon([[Vector(p) for p in loc]])
    for t in tris:
        tri = [loc[i] for i in t]
        xs, ys = [p[0] for p in tri], [p[1] for p in tri]
        for i in range(math.floor(min(xs) / step), math.floor(max(xs) / step) + 1):
            for j in range(math.floor(min(ys) / step), math.floor(max(ys) / step) + 1):
                x0, y0 = i * step, j * step
                q = tri
                for ax, v, ge in ((0, x0, True), (0, x0 + step, False), (1, y0, True), (1, y0 + step, False)):
                    q = _clip(q, ax, v, ge)
                    if len(q) < 3:
                        break
                if len(q) < 3:
                    continue
                uvs = [tile_uv(tile, min(max((p[0] - x0) / step, 0), 1), min(max((p[1] - y0) / step, 0), 1)) for p in q]
                pts = [bw(p) for p in q]
                if _area(pts) < 0:
                    pts, uvs = pts[::-1], uvs[::-1]
                if abs(_area(pts)) < 1e-4:
                    continue
                g._push(pts, uvs, [g._col(p, shade) for p in pts], 0, False)


def _area(pts):
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                     for i in range(len(pts)))


def tile_ribbon(g, rows, tile, f0=0.0, f1=1.0, shade=None):
    """rows = [(s, A, B)]: cross sections (A = lateral 0, B = lateral w) at arclength s. Tiles in (s, lateral)."""
    step = STEP[tile]
    for (sa, A0, B0), (sb, A1, B1) in zip(rows, rows[1:]):
        if sb - sa < 1e-4:
            continue
        w = (math.dist(A0[:2], B0[:2]) + math.dist(A1[:2], B1[:2])) / 2
        if w < 1e-3:
            continue
        cs = [sa] + [k * step for k in range(math.floor(sa / step) + 1, math.ceil(sb / step))] + [sb]
        l0, l1 = f0 * w, f1 * w
        ls = [l0] + [k * step for k in range(math.floor(l0 / step) + 1, math.ceil(l1 / step))] + [l1]

        def P(s, l):
            fs = (s - sa) / (sb - sa)
            fl = l / w
            a = [A0[k] + (A1[k] - A0[k]) * fs for k in range(3)]
            b = [B0[k] + (B1[k] - B0[k]) * fs for k in range(3)]
            return tuple(a[k] + (b[k] - a[k]) * fl for k in range(3))
        for s0, s1 in zip(cs, cs[1:]):
            ts = math.floor((s0 + s1) / 2 / step) * step
            for q0, q1 in zip(ls, ls[1:]):
                tl = math.floor((q0 + q1) / 2 / step) * step
                corners = [(s0, q0), (s1, q0), (s1, q1), (s0, q1)]
                pts = [P(s, l) for s, l in corners]
                fu = lambda l: (l - tl) / step
                fv = lambda s: (s - ts) / step
                if tile == "asphalt_sanayi":
                    # break the tile repeat: mirror u and / or v per 4 m cell (keeps the wheel tracks along v)
                    hsh = (int(round(ts / step)) * 73856093) ^ (int(round(tl / step)) * 19349663)
                    if hsh & 1:
                        fu = lambda l: 1.0 - (l - tl) / step
                    if hsh & 2:
                        fv = lambda s: 1.0 - (s - ts) / step
                uvs = [tile_uv(tile, fu(l), fv(s)) for s, l in corners]
                if _area(pts) < 0:
                    pts, uvs = pts[::-1], uvs[::-1]
                sh = 1.0 if shade is None else shade(pts)
                g._push(pts, uvs, [g._col(p, sh) for p in pts], 0, False)


def flat_face(g, pts, sw, shade=1.0, zr=(0.0, 1.0)):
    pts = [tuple(p) for p in pts]
    if _area(pts) < 0:
        pts = pts[::-1]
    g.face(pts, sw, None, zr, shade)


# ------------------------------------------------------------------ streets, sidewalks, land
def road_tile(e):
    if e.district == "carsi":
        return "cobble"  # the bazaar is cobbled, avenues included
    if e.district == "sanayi":
        return "asphalt_sanayi"
    if e.speed == "avenue":
        return "asphalt_clean" if e.district in ("meydan", "sahil") else "asphalt_4m"
    if e.district == "meydan":
        return "cobble_warm"
    return "cobble"


def build_roads(city, in_trap=lambda p: False):
    g = G()
    for e in city.edges:
        rows = []
        for s in e.samples(e.ra, e.L - e.rb):
            p = e.pos(s)
            nl = LG.left(e.tan(s))
            z = e.z(s)
            rows.append((s, (p[0] - nl[0] * e.h, p[1] - nl[1] * e.h, z), (p[0] + nl[0] * e.h, p[1] + nl[1] * e.h, z)))
        t = road_tile(e)
        # asphalt tiles: u across the street, v along it (continuous along the edge: the wheel tracks follow v)
        tile_ribbon(g, rows, t)
        if t.startswith("asphalt"):
            markings(g, e)
            if e.district in ("sanayi", "meydan", "sahil"):
                road_wear(g, e, t, heavy=e.district == "sanayi")
        road_details(g, e, t, in_trap)
        if e.quay:
            tram_strip(g, e)
        if getattr(e, "median", 0):
            median(g, e)
    for n in range(len(city.nodes)):
        tiles = [road_tile(e) for e in city.inc[n]]
        asph = [t for t in tiles if t.startswith("asphalt")]
        t = max(set(asph), key=asph.count) if asph else max(set(tiles), key=tiles.count)
        tile_poly(g, city.junction_poly(n), t)
    return g


def _pt(e, s, l, dz):
    p, nl = e.pos(s), LG.left(e.tan(s))
    return (p[0] + nl[0] * l, p[1] + nl[1] * l, e.z(s) + dz)


def road_details(g, e, tile, in_trap):
    """Ground-level detail for the lower half of the chase view (flat, nothing to drive into): manhole covers in
    the lanes, drain grates at the kerbs, puddles (dark wet blob + a sky-tinted sheen), a painted yellow bus
    bay on the avenues. Kept out of the trap zones."""
    r = random.Random(e.id * 104729 + 7)
    a, b = e.ra + 4.0, e.L - e.rb - 4.0
    if b - a < 6:
        return
    s = a + r.uniform(2, 10)
    while s < b:   # manholes
        l = r.choice((-1, 1)) * e.h * r.uniform(0.25, 0.45)
        c = _pt(e, s, l, 0.0)
        if not in_trap(c):
            g.cyl(c[0], c[1], c[2] - 0.05, c[2] + 0.012, 0.36, 12, "metal", smooth_=False, zr=(0, 1))
            g.cyl(c[0], c[1], c[2] - 0.05, c[2] + 0.008, 0.46, 12, "steel", smooth_=False, zr=(0, 1))
        s += r.uniform(22, 34)
    for side in (-1, 1):   # drain grates along the kerb
        s = a + r.uniform(0, 8)
        while s < b:
            l = side * (e.h - 0.3)
            if not in_trap(_pt(e, s, l, 0)):
                flat_face(g, [_pt(e, s - 0.45, l - 0.2, 0.01), _pt(e, s + 0.45, l - 0.2, 0.01),
                              _pt(e, s + 0.45, l + 0.2, 0.01), _pt(e, s - 0.45, l + 0.2, 0.01)], "black", 0.8, (0, 1))
                for i in range(5):
                    ss = s - 0.36 + i * 0.18
                    flat_face(g, [_pt(e, ss - 0.03, l - 0.17, 0.013), _pt(e, ss + 0.03, l - 0.17, 0.013),
                                  _pt(e, ss + 0.03, l + 0.17, 0.013), _pt(e, ss - 0.03, l + 0.17, 0.013)], "steel", 0.6,
                              (0, 1))
            s += r.uniform(14, 22)
    n_p = 0   # puddles off: the sky-tinted sheen read as glass shards on the cobbles (round-8 critique)
    for i in range(r.randint(0, n_p)):   # puddles
        s, l = r.uniform(a, b), r.uniform(-e.h + 0.8, e.h - 0.8)
        c = _pt(e, s, l, 0.0)
        if in_trap(c):
            continue
        t, nl = e.tan(s), LG.left(e.tan(s))
        rx, ry = r.uniform(0.9, 2.0), r.uniform(0.6, 1.2)
        g.shadow((c[0], c[1], c[2] + 0.004), (t[0] * rx, t[1] * rx, 0), (nl[0] * ry, nl[1] * ry, 0), 0.01, 0.3)
        ring = []
        for k in range(9):
            ang = 2 * math.pi * k / 9
            f = r.uniform(0.45, 0.7)
            ring.append(_pt(e, s + math.cos(ang) * rx * f, l + math.sin(ang) * ry * f, 0.011))
        flat_face(g, ring, "sky", 0.55, (0, 1))
    if e.speed == "avenue" and e.district in ("meydan", "sahil") and b - a > 30 and r.random() < 0.7:
        side = r.choice((-1, 1))   # yellow hatched bus bay along the kerb
        s0 = r.uniform(a + 4, b - 18)
        l0, l1 = side * (e.h - 2.4), side * (e.h - 0.15)
        if not in_trap(_pt(e, s0 + 6, (l0 + l1) / 2, 0)):
            for p0, p1 in (((s0, l0), (s0 + 13, l0)), ((s0, l0), (s0, l1)), ((s0 + 13, l0), (s0 + 13, l1))):
                (sa, la), (sb, lb) = p0, p1
                w = 0.08
                if sa == sb:
                    q = [_pt(e, sa - w, la, 0.02), _pt(e, sa + w, la, 0.02), _pt(e, sa + w, lb, 0.02), _pt(e, sa - w, lb, 0.02)]
                else:
                    q = [_pt(e, sa, la - w, 0.02), _pt(e, sb, la - w, 0.02), _pt(e, sb, la + w, 0.02), _pt(e, sa, la + w, 0.02)]
                flat_face(g, q, "yellow", 0.95, (0, 1))
            for k in range(1, 9):   # zig-zag hatch
                sa = s0 + k * 1.45
                q = [_pt(e, sa - 0.06, l0, 0.02), _pt(e, sa + 0.06, l0, 0.02), _pt(e, sa + 0.76, l1, 0.02),
                     _pt(e, sa + 0.64, l1, 0.02)]
                flat_face(g, q, "yellow", 0.95, (0, 1))


def tram_strip(g, e):
    """The quay avenue's tram strip: a paved 3 m band down the middle with two embedded rails and kerb-white
    edge lines, which breaks up the wide grey carriageway. Flat; trams and cars both run over it."""
    a, b = e.ra + 2.0, e.L - e.rb - 2.0
    if b - a < 6:
        return
    rows = [(s, _pt(e, s, -1.5, 0.006), _pt(e, s, 1.5, 0.006)) for s in e.samples(a, b)]
    tile_ribbon(g, rows, "paver", shade=lambda pts: 0.8)
    for l0, l1, sw, z in ((-1.5, -1.38, "awn_white", 0.016), (1.38, 1.5, "awn_white", 0.016),
                          (-0.78, -0.7, "steel", 0.018), (0.7, 0.78, "steel", 0.018)):
        ss = e.samples(a, b)
        for s0, s1 in zip(ss, ss[1:]):
            flat_face(g, [_pt(e, s0, l0, z), _pt(e, s1, l0, z), _pt(e, s1, l1, z), _pt(e, s0, l1, z)], sw,
                      0.9 if sw == "steel" else 0.92, (0, 1))


def tile_face(g, pts, tile, shade):
    """Flat decal in the road tile's own colour (a texel from the middle of its cell), darker or lighter."""
    uv = tile_uv(tile, 0.5, 0.5)
    pts = [tuple(p) for p in pts]
    if _area(pts) < 0:
        pts = pts[::-1]
    g._push(pts, [uv] * len(pts), [g._col(p, shade) for p in pts], 0, False)


def road_wear(g, e, tile, heavy):
    """Worn asphalt: darker / lighter patch repairs, crack lines and oil stains (M_shadow blob decals). Flat
    decals a few mm over the carriageway, under the paint; heavy in the sanayi, light elsewhere."""
    r = random.Random(e.id * 7919 + 13)

    def P(s, l, dz):
        p, nl = e.pos(s), LG.left(e.tan(s))
        return (p[0] + nl[0] * l, p[1] + nl[1] * l, e.z(s) + dz)
    s = e.ra + 3 + r.uniform(0, 4)
    end = e.L - e.rb - 3
    while s < end:
        l = r.uniform(-e.h + 0.6, e.h - 0.6)
        k = r.random()
        if k < (0.3 if heavy else 0.55):   # patch repair
            ln, w = r.uniform(1.2, 3.5), r.uniform(0.8, 2.0)
            l = max(-e.h + w / 2 + 0.2, min(e.h - w / 2 - 0.2, l))
            pts = [P(s, l - w / 2, 0.008), P(min(end, s + ln), l - w / 2, 0.008), P(min(end, s + ln), l + w / 2, 0.008),
                   P(s, l + w / 2, 0.008)]
            # the road's own colour, a touch darker or lighter
            tile_face(g, pts, tile, r.choice([r.uniform(0.85, 0.93), r.uniform(0.9, 0.95), 1.06]))
        elif k < (0.6 if heavy else 0.9):  # crack: a thin zigzag
            a = r.uniform(0, math.pi)
            q = (s, l)
            for i in range(r.randint(3, 6)):
                a += r.uniform(-0.7, 0.7)
                q2 = (q[0] + math.cos(a) * r.uniform(0.3, 0.8), max(-e.h + 0.2, min(e.h - 0.2, q[1] + math.sin(a) * 0.6)))
                if not (e.ra < q2[0] < e.L - e.rb):
                    break
                ds, dl = q2[0] - q[0], q2[1] - q[1]
                n_ = math.hypot(ds, dl) or 1.0
                ws, wl = -dl / n_ * 0.03, ds / n_ * 0.03
                tile_face(g, [P(q[0] - ws, q[1] - wl, 0.01), P(q2[0] - ws, q2[1] - wl, 0.01),
                              P(q2[0] + ws, q2[1] + wl, 0.01), P(q[0] + ws, q[1] + wl, 0.01)], tile, 0.62)
                q = q2
        elif heavy and k < 0.75:           # tyre marks: a pair of dark arcs
            ln = r.uniform(5, 10)
            bend = r.uniform(-1.2, 1.2)
            for off in (-0.8, 0.8):
                for i in range(6):
                    f0, f1 = i / 6, (i + 1) / 6
                    s0_, s1_ = s + f0 * ln, s + f1 * ln
                    if s1_ > end:
                        break
                    c0 = l + off + bend * math.sin(math.pi * f0)
                    c1 = l + off + bend * math.sin(math.pi * f1)
                    c0, c1 = max(-e.h + 0.2, min(e.h - 0.2, c0)), max(-e.h + 0.2, min(e.h - 0.2, c1))
                    tile_face(g, [P(s0_, c0 - 0.11, 0.009), P(s1_, c1 - 0.11, 0.009), P(s1_, c1 + 0.11, 0.009),
                                  P(s0_, c0 + 0.11, 0.009)], tile, 0.7)
        elif heavy or k < 0.97:            # oil stain
            c = P(s, l, 0.004)
            t, nl = e.tan(s), LG.left(e.tan(s))
            rx, ry = r.uniform(0.5, 1.4), r.uniform(0.4, 1.0)
            g.shadow(c, (t[0] * rx, t[1] * rx, 0), (nl[0] * ry, nl[1] * ry, 0), 0.01, r.uniform(0.28, 0.42))
        s += r.uniform(3.5, 7.0) if heavy else r.uniform(9.0, 18.0)


def _paint(g, e, s0, s1, l0, l1, z=0.02):
    """Painted quad on the carriageway: s along the edge, l lateral (left +)."""
    pts = []
    for s, l in ((s0, l0), (s1, l0), (s1, l1), (s0, l1)):
        p, nl = e.pos(s), LG.left(e.tan(s))
        pts.append((p[0] + nl[0] * l, p[1] + nl[1] * l, e.z(s) + z))
    flat_face(g, pts, "awn_white", 0.92, (0, 1))


def markings(g, e):
    """Lane paint on the asphalt streets: dashed centre line (two-way), edge lines, zebra crossings at both
    junction mouths. Flat paint only: nothing to drive into."""
    a, b = e.ra + 6.5, e.L - e.rb - 6.5
    if b - a < 6:
        return
    if not e.one_way and not e.quay and not getattr(e, "median", 0):   # quay avenue: tram strip; Barbaros: median
        s = a
        while s < b - 3:
            _paint(g, e, s, min(s + 3.0, b), -0.08, 0.08)
            s += 7.5
    for side in (-1, 1):
        l = side * (e.h - 0.45)
        _paint(g, e, a, b, l - 0.07, l + 0.07)
    for s0 in (e.ra + 1.2, e.L - e.rb - 4.4):
        x = -e.h + 0.5
        while x < e.h - 0.6:
            _paint(g, e, s0, s0 + 3.2, x, x + 0.5)
            x += 1.0


MEDIAN_H = 0.18


def median_spans(e, step=2.5):
    """(s0, s1) pieces of a divided road's central strip, kept 3 m short of both junction discs."""
    a, b = e.ra + 3.0, e.L - e.rb - 3.0
    if b - a < 4:
        return []
    n = max(1, math.ceil((b - a) / step))
    return [(a + (b - a) * k / n, a + (b - a) * (k + 1) / n) for k in range(n)]


def median(g, e):
    """Barbaros' central strip: a low kerbed hedge bed down the middle, following the road's slope."""
    w = e.median / 2
    P = lambda s, l, dz: (lambda p, nl: (p[0] + nl[0] * l, p[1] + nl[1] * l, e.z(s) + dz))(e.pos(s), LG.left(e.tan(s)))
    spans = median_spans(e)
    for s0, s1 in spans:
        for l in (-w, w):   # kerb faces
            q = [P(s0, l, -0.05), P(s1, l, -0.05), P(s1, l, MEDIAN_H), P(s0, l, MEDIAN_H)]
            g.face(q if l > 0 else q[::-1], "stone", None, (-0.2, 0.4), 0.9)
        flat_face(g, [P(s0, -w, MEDIAN_H), P(s1, -w, MEDIAN_H), P(s1, -w + 0.25, MEDIAN_H), P(s0, -w + 0.25, MEDIAN_H)],
                  "stone_light", 0.97)
        flat_face(g, [P(s0, w - 0.25, MEDIAN_H), P(s1, w - 0.25, MEDIAN_H), P(s1, w, MEDIAN_H), P(s0, w, MEDIAN_H)],
                  "stone_light", 0.97)
        flat_face(g, [P(s0, -w + 0.25, MEDIAN_H + 0.02), P(s1, -w + 0.25, MEDIAN_H + 0.02),
                      P(s1, w - 0.25, MEDIAN_H + 0.02), P(s0, w - 0.25, MEDIAN_H + 0.02)], "plant", 0.95)
    if spans:
        for s_, l0, l1 in ((spans[0][0], w, -w), (spans[-1][1], -w, w)):   # nose caps
            g.face([P(s_, l0, -0.05), P(s_, l1, -0.05), P(s_, l1, MEDIAN_H), P(s_, l0, MEDIAN_H)], "stone", None,
                   (-0.2, 0.4), 0.9)


def median_col(e):
    """Collision prisms (poly2d, zb, zt) for the strip, 1 m tall: no cutting across Barbaros mid-block."""
    w = e.median / 2
    out = []
    for s0, s1 in median_spans(e, 5.0):
        q = []
        for s, l in ((s0, -w), (s1, -w), (s1, w), (s0, w)):
            p, nl = e.pos(s), LG.left(e.tan(s))
            q.append((p[0] + nl[0] * l, p[1] + nl[1] * l))
        z = min(e.z(s0), e.z(s1))
        out.append((q, z - 0.5, max(e.z(s0), e.z(s1)) + 1.0))
    return out


def build_islands(islands):
    """Splitter islands where the hub avenues meet the roundabout: kerbed, planted, a bollard at each nose."""
    g = G()
    for (cx, cy), u, ln, w, z in islands:
        n = LG.left(u)
        P = lambda a, b, h: (cx + u[0] * a + n[0] * b, cy + u[1] * a + n[1] * b, z + h)
        ring = [(-ln / 2, 0), (-ln / 2 + 1.2, -w / 2), (ln / 2 - 1.2, -w / 2), (ln / 2, 0), (ln / 2 - 1.2, w / 2),
                (-ln / 2 + 1.2, w / 2)]
        g.prism([P(a, b, -0.1) for a, b in ring], [P(a, b, 0.3) for a, b in ring], "stone_light", zr=(0, 1))
        inner = [(a * 0.82, b * 0.6) for a, b in ring]
        g.face([P(a, b, 0.31) for a, b in inner], "plant", (0, 0, 1), (0, 1))
        for k in range(5):
            a = -ln / 2 + 2 + k * (ln - 4) / 4
            c = P(a, 0, 0.55)
            g.sphere(c, 0.42, 6, 4, ["plant_dark", "flower_red", "plant", "flower_yel", "plant_dark"][k], sz=0.7)
    return g


def build_sidewalks(blocks):
    g = G()
    ch = L.CURB_H
    for b in blocks:
        C, F = b["curb"], b["ring"]
        n = len(C)
        rows = []
        s = 0.0
        for i in range(n + 1):
            k = i % n
            if i:
                s += math.dist(C[k][:2], C[i - 1][:2])
            rows.append((s, (C[k][0], C[k][1], C[k][2] + ch), (F[k][0], F[k][1], F[k][2] + ch)))
        tile_ribbon(g, rows, "paver", 0.13, 1.0)
        for (sa, A0, B0), (sb, A1, B1) in zip(rows, rows[1:]):
            m0 = tuple(A0[q] + (B0[q] - A0[q]) * 0.13 for q in range(3))
            m1 = tuple(A1[q] + (B1[q] - A1[q]) * 0.13 for q in range(3))
            flat_face(g, [A0, A1, m1, m0], "stone_light", 0.97)
        for i in range(n):
            j = (i + 1) % n
            c0, c1 = C[i], C[j]
            pts = [(c0[0], c0[1], c0[2] - 0.05), (c1[0], c1[1], c1[2] - 0.05), (c1[0], c1[1], c1[2] + ch),
                   (c0[0], c0[1], c0[2] + ch)]
            g.face(pts, "stone", None, (-0.2, 0.4), 0.9)
    return g


TERRACE_WALL = PL.TW  # sahil café terrace wall over the sidewalk top (m); plan.sea_terrace adds the railing


def build_courtyards(blocks, in_corridor=lambda pts: False):
    """Inner-block ground behind the buildings, the open squares and the hedged garden walls of the block cores.
    Where a sea-view corridor opens a block to the street, the core is a paved terrace behind a stone-clad
    retaining wall (ivy, stairs and seating are kit instances: plan.sea_terrace)."""
    g = G()
    ch = L.CURB_H
    for b in blocks:
        if b["outer"]:
            continue
        foot = [(p[0], p[1], p[2] + ch) for p in b["foot"]]
        if b["square"]:
            tile = "cobble_warm" if LG.point_in_poly((40, 35), b["curb"]) else "paver"
            tile_poly(g, foot, tile, rot=math.radians(8))
            continue
        sw = {"mahalle": "hill", "sahil": "hill", "carsi": "stone", "meydan": "concrete",
              "sanayi": "concrete"}[b["district"]]
        terrace = b["district"] == "sahil" and bool(b["core"]) and \
            in_corridor([q[:2] for q in b["core"]] + [q[:2] for q in b["foot"]])
        if terrace:
            tile_poly(g, foot, "paver", rot=math.radians(3))
        else:
            tris = tessellate_polygon([[Vector(p) for p in foot]])
            for t in tris:
                flat_face(g, [foot[i] for i in t], sw, 0.9)
        if b["core"]:
            core = b["core"]
            for i in range(len(core)):
                p, q = core[i], core[(i + 1) % len(core)]
                if math.dist(p[:2], q[:2]) < 0.05:
                    continue
                # low garden wall with a clipped hedge on top: where a block core shows (a gap, a corner), it reads
                # as a garden behind a wall, not as a blank box
                pts = [(p[0], p[1], p[2] - 0.5), (q[0], q[1], q[2] - 0.5), (q[0], q[1], q[2] + ch + 1.0),
                       (p[0], p[1], p[2] + ch + 1.0)]
                m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                if terrace and in_corridor([m]):
                    # low stone-clad terrace wall (TERRACE_WALL over the sidewalk, a railing on top: plan.sea_terrace)
                    # so the café terrace reads from the chase camera instead of hiding behind a 2 m wall
                    tw = ch + TERRACE_WALL
                    g.face([(p[0], p[1], p[2] - 0.5), (q[0], q[1], q[2] - 0.5), (q[0], q[1], q[2] + tw),
                            (p[0], p[1], p[2] + tw)], "stone", None, (-0.5, 1.0), 1.0)
                    g.face([(p[0], p[1], p[2] + ch + 0.3), (q[0], q[1], q[2] + ch + 0.3),
                            (q[0], q[1], q[2] + ch + 0.35), (p[0], p[1], p[2] + ch + 0.35)],
                           "stone_light", None, (0, 3), 0.85)
                    g.face([(p[0], p[1], p[2] + tw), (q[0], q[1], q[2] + tw),
                            (q[0], q[1], q[2] + tw + 0.12), (p[0], p[1], p[2] + tw + 0.12)], "stone_light", None, (0, 3),
                           1.0)
                    continue
                g.face(pts, "stone", None, (0, 3), 0.95)
                # in a cleared block (KEEP_OUT: stadium forecourt) the hedge read as a black band: stone coping
                bare = any(LG.point_in_poly(m, k) for k in getattr(LG, "KEEP_OUT", []))
                g.face([(p[0], p[1], p[2] + ch + 1.0), (q[0], q[1], q[2] + ch + 1.0), (q[0], q[1], q[2] + ch + 1.9),
                        (p[0], p[1], p[2] + ch + 1.9)], "stone_light" if bare else "plant_dark", None, (0, 3), 0.9)
    return g


def _ss(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def build_land(ex, land_h, loops=()):
    """The land beyond the street network: a terrain-following CDT mesh (B's plate was one flat-ish ngon), with
    the promenade along the quay tiled in pavers."""
    ch = L.CURB_H
    outer = [p for p in ex["land"]]
    net = [p for p in ex["network"]]
    net2 = [p[:2] for p in net] + [net[0][:2]]
    netz = [p[2] for p in net] + [net[0][2]]
    verts, edges, zs = [], [], []
    for lp in loops:   # extra constraint loops with their own heights (the mosque platform edge + its wall band)
        b = len(verts)
        for p in lp:
            verts.append((p[0], p[1]))
            zs.append(p[2])
        edges += [(b + i, b + (i + 1) % len(lp)) for i in range(len(lp))]
    loop_polys = [[p[:2] for p in lp] for lp in loops]
    for loop in (outer, net):
        b = len(verts)
        coast_pts = set((round(c[0], 3), round(c[1], 3)) for c in LG.COAST)
        for p in loop:
            verts.append((p[0], p[1]))
            if loop is outer:
                zs.append(ch if (round(p[0], 3), round(p[1], 3)) in coast_pts else land_h(p))
            else:
                zs.append(p[2] + ch)
        edges += [(b + i, b + (i + 1) % len(loop)) for i in range(len(loop))]
    xs, ys = [p[0] for p in outer], [p[1] for p in outer]
    out2 = [p[:2] for p in outer]
    step = 9.0
    y = min(ys)
    while y < max(ys):
        x = min(xs)
        while x < max(xs):
            q = (x + (step / 2 if int(y / step) % 2 else 0), y)
            if LG.point_in_poly(q, out2) and not LG.point_in_poly(q, net2) and \
                    LG.dist_to_polyline(q, net2) > 3 and LG.dist_to_polyline(q, LG.COAST) > 3 and                     not any(LG.point_in_poly(q, lp) or LG.dist_to_polyline(q, lp + lp[:1]) < 2.0 for lp in loop_polys):
                verts.append(q)
                zs.append(land_h(q))
            x += step
        y += step
    res = delaunay_2d_cdt([Vector(v) for v in verts], edges, [], 0, 1e-4)
    vout, _, fout, orig, _, _ = res
    z_of = []
    for i, v in enumerate(vout):
        z_of.append(zs[orig[i][0]] if orig[i] else land_h((v.x, v.y)))
    g = G()
    pav = G()
    for f in fout:
        c = (sum(vout[i].x for i in f) / 3, sum(vout[i].y for i in f) / 3)
        if not LG.point_in_poly(c, out2) or LG.point_in_poly(c, net2):
            continue
        pts = [(vout[i].x, vout[i].y, z_of[i]) for i in f]
        if LG.dist_to_polyline(c, LG.COAST) < 48 or LG.dist_to_polyline(c, net2) < 4:
            tile_poly(pav, pts, "paver")
        else:
            zc = sum(p[2] for p in pts) / 3
            flat_face(g, pts, "hill", 0.78 + 0.012 * min(zc, 25.0))
    g.merge(pav, lambda v: v)
    # skirt round the land edge (not along the coast: the quay wall is there)
    coast = set((round(p[0], 3), round(p[1], 3)) for p in LG.COAST)
    for p, q in zip(outer, outer[1:] + outer[:1]):
        if (round(p[0], 3), round(p[1], 3)) in coast and (round(q[0], 3), round(q[1], 3)) in coast:
            continue
        zp, zq = land_h(p), land_h(q)
        g.face([(q[0], q[1], -0.3), (p[0], p[1], -0.3), (p[0], p[1], zp), (q[0], q[1], zq)], "stone", None,
               (-0.3, 2), 0.8)
    return g


def build_ground():
    g = G()
    gp = [(-1500, 1500)] + [(LG.COAST[0][0], 1500)] + LG.COAST + (
        [L.SEA_TAIL[0]] if hasattr(L, "SEA_TAIL") else [(LG.COAST[-1][0], -1500), (-1500, -1500)])
    flat_face(g, [(p[0], p[1], -0.3) for p in gp], "hill", 0.75)
    return g


def build_quay():
    g = G()
    ch = L.CURB_H
    C = LG.COAST
    for p, q in zip(C, C[1:]):
        d = LG.norm((q[0] - p[0], q[1] - p[1]))
        n = (d[1], -d[0])  # toward the sea (coast runs north -> south, sea east)
        g.face([(p[0], p[1], -4.0), (q[0], q[1], -4.0), (q[0], q[1], ch - 0.02), (p[0], p[1], ch - 0.02)], "stone",
               (n[0], n[1], 0), (-4, ch), 0.9)
        a0 = (p[0] + n[0] * 0.25, p[1] + n[1] * 0.25)
        a1 = (q[0] + n[0] * 0.25, q[1] + n[1] * 0.25)
        b0 = (p[0] - n[0] * 0.45, p[1] - n[1] * 0.45)
        b1 = (q[0] - n[0] * 0.45, q[1] - n[1] * 0.45)
        g.prism([(a0[0], a0[1], ch - 0.1), (a1[0], a1[1], ch - 0.1), (b1[0], b1[1], ch - 0.1), (b0[0], b0[1], ch - 0.1)],
                [(a0[0], a0[1], ch + 0.12), (a1[0], a1[1], ch + 0.12), (b1[0], b1[1], ch + 0.12),
                 (b0[0], b0[1], ch + 0.12)], "stone_light", zr=(0, 1))
        # tide line and weed band low on the wall
        g.face([(p[0] + n[0] * 0.01, p[1] + n[1] * 0.01, L.WATER_Z - 0.4), (q[0] + n[0] * 0.01, q[1] + n[1] * 0.01,
                L.WATER_Z - 0.4), (q[0] + n[0] * 0.01, q[1] + n[1] * 0.01, L.WATER_Z + 0.35),
                (p[0] + n[0] * 0.01, p[1] + n[1] * 0.01, L.WATER_Z + 0.35)], "plant_dark", (n[0], n[1], 0), (0, 1), 0.6)
    return g


def _strip(line, d0, d1):
    a, b = LG.offset_line(line, d0), LG.offset_line(line, d1)
    return a + b[::-1]


def build_piers():
    g = G()
    ch = L.CURB_H
    for line, w, deck in ((LG.densify(L.FERRY_PIER, 4), 7.0, "stone_light"), (LG.densify(L.FISH_PIER, 3), 2.0,
                                                                              "wood_mid")):
        top = [(p[0], p[1], ch) for p in _strip(line, w, -w)]
        bot = [(p[0], p[1], -3.0) for p in _strip(line, w, -w)]
        g.prism(bot, top, "stone", caps=False, zr=(-3, ch))
        if deck == "wood_mid":
            flat_face(g, top, deck, 1.0)
        else:
            tile_poly(g, top, "paver", rot=math.atan2(line[-1][1] - line[0][1], line[-1][0] - line[0][0]))
        # piles
        for p in line[1::2]:
            for s in (-1, 1):
                q = LG.offset_line([line[0], line[-1]], s * (w + 0.1))
                u = LG.norm((line[-1][0] - line[0][0], line[-1][1] - line[0][1]))
                nl = LG.left(u)
                c = (p[0] + nl[0] * s * (w - 0.3), p[1] + nl[1] * s * (w - 0.3))
                g.cyl(c[0], c[1], -3.5, ch - 0.05, 0.28, 8, "wood_dark", zr=(-3.5, 0))
    (fx0, fy0), (fx1, fy1) = L.FISH_PIER
    u = LG.norm((fx1 - fx0, fy1 - fy0))
    n_ = LG.left(u)
    head = [LG.add((fx1, fy1), LG.add(LG.mul(n_, s * 9), LG.mul(u, t))) for s, t in ((-1, -2), (1, -2), (1, 2), (-1, 2))]
    g.prism([(p[0], p[1], -3) for p in head], [(p[0], p[1], ch) for p in head], "wood_mid", zr=(-3, ch))
    return g


def build_stairs(steps):
    g = G()
    for base, zb, zt, _ in steps:
        g.prism([(p[0], p[1], zb) for p in base], [(p[0], p[1], zt) for p in base], "stone", zr=(zb, zt))
        g.face([(p[0], p[1], zt + 0.002) for p in base], "stone_light", (0, 0, 1), (0, 1))
    return g


def build_railway():
    g = G()
    line = LG.densify(L.RAIL, 4)
    H, W = L.RAIL_H, L.RAIL_W
    g.prism([(p[0], p[1], -1.0) for p in _strip(line, W / 2, -W / 2)], [(p[0], p[1], H - 0.4) for p in
                                                                         _strip(line, W / 2 - 1.5, -W / 2 + 1.5)],
            "stone", zr=(-1, H))
    top = [(p[0], p[1], H - 0.4) for p in _strip(line, W / 2 - 1.5, -W / 2 + 1.5)]
    flat_face(g, top, "concrete", 0.8)
    for c in (-2.2, 2.2):
        g.prism([(p[0], p[1], H - 0.4) for p in _strip(line, c + 1.4, c - 1.4)],
                [(p[0], p[1], H - 0.15) for p in _strip(line, c + 1.2, c - 1.2)], "hill", zr=(H - 1, H))
    dense = LG.densify(L.RAIL, 1.2)
    for i in range(len(dense) - 1):
        p, q = dense[i], dense[i + 1]
        u = LG.norm((q[0] - p[0], q[1] - p[1]))
        n = LG.left(u)
        for c in (-2.2, 2.2):
            a = (p[0] + n[0] * (c - 1.25), p[1] + n[1] * (c - 1.25), H - 0.1)
            b = (p[0] + n[0] * (c + 1.25), p[1] + n[1] * (c + 1.25), H - 0.1)
            g.beam(a, b, 0.22, 0.12, "wood_dark", zr=(0, 1))
    for c in (-2.2, 2.2):
        for r in (-0.75, 0.75):
            g.prism([(p[0], p[1], H - 0.04) for p in _strip(line, c + r + 0.05, c + r - 0.05)],
                    [(p[0], p[1], H + 0.1) for p in _strip(line, c + r + 0.05, c + r - 0.05)], "steel", zr=(0, 1))
    e = line[-1]
    g.box(e[0] - 3, e[0] + 1, e[1] - 4, e[1] + 4, H - 0.2, H + 1.4, "red", zr=(H, H + 1.4))
    # catenary masts every 40 m
    for p in LG.densify(L.RAIL, 40)[:-1]:
        g.cyl(p[0], p[1] + 5.2, H - 0.4, H + 6.5, 0.14, 6, "metal")
        g.beam((p[0], p[1] + 5.2, H + 6.0), (p[0], p[1] - 3.5, H + 6.0), 0.12, 0.12, "metal")
    return g


def build_arcade(city):
    """The covered bazaar street's stone posts on the sidewalk edge (they match B's COL_arcade). The fabric bays
    between them are kit instances (K_canopy_fabric_6, plan.covered_bazaar) with the eave at 4.2 m."""
    g = G()
    for e in city.edges:
        if not e.covered:
            continue
        for s in e.samples(e.ra + 2, e.L - e.rb - 2, 5.0):
            p, nl = e.pos(s), LG.left(e.tan(s))
            z = e.z(s)
            for side in (-1, 1):
                c = LG.add(p, LG.mul(nl, side * (e.h + 0.6)))
                g.box(c[0] - 0.22, c[0] + 0.22, c[1] - 0.22, c[1] + 0.22, z, z + 4.1, "stone_light", zr=(z, z + 5))
                g.box(c[0] - 0.3, c[0] + 0.3, c[1] - 0.3, c[1] + 0.3, z + 3.85, z + 4.1, "stone", zr=(z, z + 5))
    return g


# ------------------------------------------------------------------ landmarks (local origin at the base)
def build_mosque():
    """Crest mosque in the skyline's style: cream stone hall, lead-grey cascading domes, two slim minarets."""
    g = G(ao=True)
    S, LEAD, TRIM, WIN = "stone", "steel", "stone_light", "glass"
    g.zr = None
    hw, H = 11.0, 11.0
    g.box(-hw, hw, -hw, hw, -3.0, H, S, zr=(-3, 30))
    g.box(-hw - 0.3, hw + 0.3, -hw - 0.3, hw + 0.3, H, H + 0.6, TRIM, zr=(-3, 30))
    # two rows of arched windows on each side (recess + glass + pointed lintel)
    for k in range(4):
        F = [Fr((-hw, -hw, 0), (1, 0, 0)), Fr((hw, -hw, 0), (0, 1, 0)), Fr((hw, hw, 0), (-1, 0, 0)),
             Fr((-hw, hw, 0), (0, -1, 0))][k]
        for a in (3.5, 7.5, 11.0, 14.5, 18.5):
            for z0, z1 in ((1.8, 4.6), (6.4, 8.8)):
                g.fbox(F, a - 0.75, a + 0.75, z0, z1, 0.0, 0.02, WIN, skip=("back",), zr=(0, 12))
                g.fbox(F, a - 0.95, a + 0.95, z1, z1 + 0.25, 0.0, 0.12, TRIM, skip=("back",), zr=(0, 12))
                g.beam(F.p(a - 0.95, z1 + 0.25, 0.06), F.p(a, z1 + 0.95, 0.06), 0.18, 0.12, TRIM, zr=(0, 12))
                g.beam(F.p(a + 0.95, z1 + 0.25, 0.06), F.p(a, z1 + 0.95, 0.06), 0.18, 0.12, TRIM, zr=(0, 12))
    # corner turrets with small domes
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (hw - 1.6), sy * (hw - 1.6)
            g.cyl(cx, cy, H, H + 2.2, 1.5, 12, S, zr=(0, 30))
            _dome(g, cx, cy, H + 2.2, 1.6, LEAD)
            g.cyl(cx, cy, H + 3.7, H + 4.5, 0.06, 4, "yellow", r1=0.02, smooth_=False)
    # half domes on the four sides, then drum + main dome
    for ang in (0, 90, 180, 270):
        a = math.radians(ang)
        cx, cy = math.cos(a) * 5.0, math.sin(a) * 5.0
        _dome(g, cx, cy, H + 0.6, 4.6, LEAD, squash=0.75)
    g.cyl(0, 0, H + 0.6, H + 4.0, 6.2, 24, S, zr=(0, 30))
    for k in range(16):
        a = 2 * math.pi * (k + 0.5) / 16
        F = Fr((math.cos(a) * 6.2, math.sin(a) * 6.2, 0), (-math.sin(a), math.cos(a), 0))
        g.fbox(F, -0.35, 0.35, H + 1.4, H + 3.2, 0.0, 0.03, WIN, skip=("back",), zr=(0, 30))
    g.cyl(0, 0, H + 4.0, H + 4.35, 6.5, 24, TRIM, zr=(0, 30))
    _dome(g, 0, 0, H + 4.35, 6.3, LEAD, squash=0.85)
    g.cyl(0, 0, H + 9.6, H + 11.6, 0.09, 6, "yellow", r1=0.03)
    g.sphere((0, 0, H + 10.2), 0.25, 8, 4, "yellow")
    # portico on the qibla-opposite (south) side: arcade + three small domes
    for k, x in enumerate((-6.5, 0.0, 6.5)):
        g.box(x - 3.2, x + 3.2, -hw - 6.2, -hw, 5.4, 6.0, TRIM, zr=(0, 30))
        _dome(g, x, -hw - 3.1, 6.0, 2.4, LEAD, squash=0.8)
    for x in (-9.6, -3.25, 3.25, 9.6):
        g.cyl(x, -hw - 5.8, 0.0, 5.4, 0.32, 10, "stone_light", zr=(0, 30))
    g.box(-9.9, 9.9, -hw - 6.4, -hw, -0.6, 0.0, "stone_light", zr=(-1, 30))
    # minarets at the front corners
    for sx in (-1, 1):
        _minaret(g, sx * (hw + 1.9), -hw - 1.9, 40.0)
    return g


def _dome(g, cx, cy, z, r, sw, squash=0.9, seg=20):
    rings = 6
    prev = None
    for j in range(rings + 1):
        ph = (math.pi / 2) * j / rings
        rr, zz = r * math.cos(ph), z + r * squash * math.sin(ph)
        ring = [(cx + rr * math.cos(2 * math.pi * i / seg), cy + rr * math.sin(2 * math.pi * i / seg), zz)
                for i in range(seg)]
        if prev:
            for i in range(seg):
                k = (i + 1) % seg
                if j == rings:
                    pts = [prev[i], prev[k], ring[0]]
                else:
                    pts = [prev[i], prev[k], ring[k], ring[i]]
                fc = [sum(p[q] for p in pts) / len(pts) for q in range(3)]
                g.face(pts, sw, (fc[0] - cx, fc[1] - cy, fc[2] - z), (z - r * 0.5, z + r), 1.0, True)
        prev = ring
    g.cyl(cx, cy, z - 0.25, z + 0.02, r + 0.12, seg, "stone_light", smooth_=False, zr=(0, 30))


def _minaret(g, x, y, h):
    g.box(x - 1.6, x + 1.6, y - 1.6, y + 1.6, -2.0, 6.0, "stone", zr=(0, 30))
    g.cyl(x, y, 6.0, h, 1.05, 12, "stone_light", r1=0.9, smooth_=False, zr=(0, 50))
    for zb in (h * 0.55, h * 0.82):
        g.cyl(x, y, zb - 0.6, zb, 1.0, 12, "stone", r1=1.45, smooth_=False, zr=(0, 50))
        g.cyl(x, y, zb, zb + 0.9, 1.5, 12, "stone_light", caps=True, smooth_=False, zr=(0, 50))
    g.cyl(x, y, h, h + 5.0, 1.0, 12, "steel", r1=0.02, smooth_=False, zr=(0, 50))
    g.cyl(x, y, h + 5.0, h + 6.2, 0.06, 4, "yellow", smooth_=False)


def build_clocktower():
    """Meydan clock tower: rusticated stone shaft, clock stage with four faces, lantern + pyramid roof.
    ~31 m tall at scale 1 (the shaft is SH; everything above it is offset by SH - 22)."""
    g = G(ao=True)
    SH = 15.0
    k = SH - 22.0
    zr = (0, 38 + k)
    g.box(-4.2, 4.2, -4.2, 4.2, -1.0, 1.2, "stone", zr=zr)
    g.box(-3.4, 3.4, -3.4, 3.4, 1.2, SH, "cream", zr=zr)
    for z in range(2, int(SH), 2):
        g.box(-3.48, 3.48, -3.48, 3.48, z, z + 0.12, "stone_light", zr=zr)
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.box(sx * 3.4 - 0.45, sx * 3.4 + 0.45, sy * 3.4 - 0.45, sy * 3.4 + 0.45, 1.2, SH + 0.5, "stone_light", zr=zr)
    faces = [Fr((-3.4, -3.4, 0), (1, 0, 0)), Fr((3.4, -3.4, 0), (0, 1, 0)), Fr((3.4, 3.4, 0), (-1, 0, 0)),
             Fr((-3.4, 3.4, 0), (0, -1, 0))]
    for F in faces:
        g.fbox(F, 2.8, 4.0, 4.0, 6.6, 0.0, 0.02, "glass", skip=("back",), zr=zr)  # door slot window
        g.fbox(F, 3.0, 3.8, 9.0, 11.6, 0.0, 0.02, "glass", skip=("back",), zr=zr)
    g.box(-4.4, 4.4, -4.4, 4.4, 22.0 + k, 23.0 + k, "stone_light", zr=zr)
    g.box(-3.9, 3.9, -3.9, 3.9, 23.0 + k, 28.0 + k, "stone", zr=zr)
    for F in [Fr((-3.9, -3.9, 0), (1, 0, 0)), Fr((3.9, -3.9, 0), (0, 1, 0)), Fr((3.9, 3.9, 0), (-1, 0, 0)),
              Fr((-3.9, 3.9, 0), (0, -1, 0))]:
        c = Vector(F.p(3.9, 25.5 + k, 0.06))
        n = F.n
        ring = [tuple(c + F.u * math.cos(t) * 1.75 + Vector((0, 0, 1)) * math.sin(t) * 1.75)
                for t in [2 * math.pi * i / 20 for i in range(20)]]
        g.face(ring, "white", tuple(n), zr)
        ring2 = [tuple(c + F.u * math.cos(t) * 1.95 + Vector((0, 0, 1)) * math.sin(t) * 1.95 - n * 0.03)
                 for t in [2 * math.pi * i / 20 for i in range(20)]]
        g.face(ring2, "wood_dark", tuple(n), zr)
        cf = c + n * 0.03
        g.beam(tuple(cf), tuple(cf + Vector((0, 0, 1)) * 1.2), 0.12, 0.04, "black")
        g.beam(tuple(cf), tuple(cf + F.u * 0.85 + Vector((0, 0, 1)) * 0.3), 0.12, 0.04, "black")
    g.box(-4.3, 4.3, -4.3, 4.3, 28.0 + k, 28.6 + k, "stone_light", zr=zr)
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.box(sx * 3.0 - 0.35, sx * 3.0 + 0.35, sy * 3.0 - 0.35, sy * 3.0 + 0.35, 28.6 + k, 31.6 + k, "stone_light", zr=zr)
    g.box(-3.3, 3.3, -3.3, 3.3, 31.6 + k, 32.2 + k, "stone_light", zr=zr)
    g.poly_out([[(-3.6, -3.6, 32.2 + k), (3.6, -3.6, 32.2 + k), (0, 0, 36.5 + k)], [(3.6, -3.6, 32.2 + k), (3.6, 3.6, 32.2 + k), (0, 0, 36.5 + k)],
                [(3.6, 3.6, 32.2 + k), (-3.6, 3.6, 32.2 + k), (0, 0, 36.5 + k)], [(-3.6, 3.6, 32.2 + k), (-3.6, -3.6, 32.2 + k), (0, 0, 36.5 + k)]],
               "roof", (0, 0, 33 + k), (32 + k, 37 + k))
    g.cyl(0, 0, 36.4 + k, 38.0 + k, 0.06, 4, "yellow", smooth_=False)
    return g


def build_planetree():
    """Çınaraltı: the raised stone ring with a bench seat under the old plane tree. The tree itself is the kit's
    K_tree_plane, instanced on the ring by plan.squares (PLANE_TREE_SCALE)."""
    g = G(ao=False)
    g.cyl(0, 0, -0.5, 0.55, 5.2, 24, "stone", zr=(0, 1))
    g.cyl(0, 0, 0.55, 0.65, 5.4, 24, "stone_light", zr=(0, 1))
    g.cyl(0, 0, 0.6, 0.66, 4.6, 24, "plant_dark", zr=(0, 1))
    return g


def _pyramid(g, cx, cy, z, hw, h, sw):
    g.poly_out([[(cx - hw, cy - hw, z), (cx + hw, cy - hw, z), (cx, cy, z + h)],
                [(cx + hw, cy - hw, z), (cx + hw, cy + hw, z), (cx, cy, z + h)],
                [(cx + hw, cy + hw, z), (cx - hw, cy + hw, z), (cx, cy, z + h)],
                [(cx - hw, cy + hw, z), (cx - hw, cy - hw, z), (cx, cy, z + h)]], sw, (cx, cy, z + h * 0.3), (z, z + h))


def _clock(g, F, a, z, r, zr):
    c = Vector(F.p(a, z, 0.05))
    ring = lambda rr, o: [tuple(c + F.u * math.cos(t) * rr + Vector((0, 0, math.sin(t) * rr)) + F.n * o)
                          for t in [2 * math.pi * i / 20 for i in range(20)]]
    g.face(ring(r * 1.12, -0.02), "wood_dark", tuple(F.n), zr)
    g.face(ring(r, 0.0), "white", tuple(F.n), zr)
    cf = c + F.n * 0.03
    g.beam(tuple(cf), tuple(cf + Vector((0, 0, 1)) * r * 0.7), r * 0.07, 0.03, "black")
    g.beam(tuple(cf), tuple(cf + F.u * r * 0.5 + Vector((0, 0, 1)) * r * 0.2), r * 0.07, 0.03, "black")


def build_ferry_terminal():
    """Ferry terminal (iskele) at the end of the ferry avenue, in the Kadıköy / Haydarpaşa spirit: a long cream
    hall with tall arched glazing, two corner turrets and a central clock tower with a slate spire facing the
    avenue (-x), a timber canopy toward the pier (+x). Local x = along the avenue toward the sea."""
    g = G(ao=True)
    zr = (0, 24)
    g.box(-8, 8, -10, 10, -0.6, 0.15, "stone_light", zr=zr)
    g.box(-7, 7, -9, 9, 0.15, 7.5, "cream", zr=zr)
    g.box(-7.3, 7.3, -9.3, 9.3, 7.5, 8.1, "white", zr=zr)
    g.box(-7.2, 7.2, -9.2, 9.2, 0.15, 1.0, "stone", zr=zr)
    fronts = [(Fr((-7, 9, 0), (0, -1, 0)), 18), (Fr((7, -9, 0), (0, 1, 0)), 18), (Fr((-7, -9, 0), (1, 0, 0)), 14),
              (Fr((7, 9, 0), (-1, 0, 0)), 14)]
    for F, Lf in fronts:
        n = int(Lf / 3.0)
        for i in range(n):
            a = (i + 0.5) * Lf / n
            if F is fronts[0][0] and abs(a - Lf / 2) < 2.6:
                continue
            g.fbox(F, a - 0.8, a + 0.8, 1.2, 5.6, 0.0, 0.02, "glass", skip=("back",), zr=zr)
            g.fbox(F, a - 1.0, a + 1.0, 5.6, 5.85, 0.0, 0.12, "white", skip=("back",), zr=zr)
            g.beam(F.p(a - 1.0, 5.85, 0.06), F.p(a, 6.6, 0.06), 0.2, 0.12, "white", zr=zr)
            g.beam(F.p(a + 1.0, 5.85, 0.06), F.p(a, 6.6, 0.06), 0.2, 0.12, "white", zr=zr)
    g.poly_out([[(-7.6, -9.6, 8.1), (7.6, -9.6, 8.1), (3.5, 0, 11.5), (-3.5, 0, 11.5)],
                [(7.6, 9.6, 8.1), (-7.6, 9.6, 8.1), (-3.5, 0, 11.5), (3.5, 0, 11.5)],
                [(-7.6, 9.6, 8.1), (-7.6, -9.6, 8.1), (-3.5, 0, 11.5)], [(7.6, -9.6, 8.1), (7.6, 9.6, 8.1), (3.5, 0, 11.5)]],
               "roof", (0, 0, 9), (8, 12))
    # corner turrets
    for sy in (-1, 1):
        cx, cy = -6.2, sy * 8.2
        g.box(cx - 1.9, cx + 1.9, cy - 1.9, cy + 1.9, 0.15, 10.5, "white", zr=zr)
        g.box(cx - 2.1, cx + 2.1, cy - 2.1, cy + 2.1, 10.5, 11.0, "stone_light", zr=zr)
        for F in (Fr((cx - 1.9, cy - 1.9, 0), (1, 0, 0)), Fr((cx - 1.9, cy + 1.9, 0), (0, -1, 0))):
            g.fbox(F, 1.3, 2.5, 7.8, 9.8, 0.0, 0.02, "glass", skip=("back",), zr=zr)
        _dome(g, cx, cy, 11.0, 1.9, "steel", squash=0.8, seg=14)   # lead domelets: Ottoman iskele, not a town hall
        g.cyl(cx, cy, 12.4, 13.4, 0.05, 4, "yellow", smooth_=False)
    # central clock tower on the avenue front, with an arched entrance under it
    tx = -7.0
    g.box(tx - 1.0, tx + 3.0, -2.4, 2.4, 0.15, 13.0, "white", zr=zr)
    g.box(tx - 1.2, tx + 3.2, -2.6, 2.6, 13.0, 13.5, "stone_light", zr=zr)
    F = Fr((tx - 1.0, 2.4, 0), (0, -1, 0))
    g.fbox(F, 1.0, 3.8, 0.15, 4.4, 0.0, 0.02, "glass", skip=("back",), zr=zr)
    g.fbox(F, 0.8, 4.0, 4.4, 4.7, 0.0, 0.15, "stone_light", skip=("back",), zr=zr)
    _clock(g, F, 2.4, 10.8, 1.3, zr)   # one face, toward the avenue
    _dome(g, tx + 1.0, 0.0, 13.5, 2.3, "steel", squash=0.85, seg=16)
    g.cyl(tx + 1.0, 0.0, 15.4, 17.0, 0.06, 4, "yellow", smooth_=False)
    g.sphere((tx + 1.0, 0.0, 15.9), 0.2, 8, 4, "yellow")
    # canopy toward the pier (+x) on cast-iron columns
    g.box(7.0, 17.0, -6.0, 6.0, 5.2, 5.5, "wood_mid", zr=zr)
    g.box(6.9, 17.2, -6.2, 6.2, 5.5, 5.7, "white", zr=zr)
    for x in (11.0, 16.5):
        for y in (-5.6, 5.6):
            g.cyl(x, y, 0.15, 5.2, 0.16, 8, "metal", zr=zr)
    return g


def build_monument():
    """Roundabout island: planted stone drum carrying an Ottoman sebil / çeşme: octagonal kiosk on a stepped
    plinth, slender columns with pointed-arch heads and bronze grilles between them, a deep lead saçak (eave),
    a drum and a lead dome with a gilded alem. Marble basins on the four axis faces. ~12 m tall."""
    g = G(ao=True)
    R = L.ISLAND_R
    g.cyl(0, 0, -0.2, 0.32, R, 32, "stone_light", zr=(0, 1))
    g.cyl(0, 0, 0.32, 0.4, R - 0.5, 32, "plant", zr=(0, 1))
    for k in range(18):
        a = 2 * math.pi * k / 18
        g.sphere((math.cos(a) * (R - 1.1), math.sin(a) * (R - 1.1), 0.6), 0.45, 6, 4,
                 ["flower_red", "flower_yel", "flower_pink"][k % 3], sz=0.7)
    zr = (0, 13)
    oct_ = math.pi / 8   # octagon faces on the axes
    g.cyl(0, 0, 0.3, 0.7, 4.3, 8, "stone", smooth_=False, rot=oct_, zr=zr)
    g.cyl(0, 0, 0.7, 1.05, 3.95, 8, "stone_light", smooth_=False, rot=oct_, zr=zr)
    rc = 3.45 / math.cos(math.pi / 8)  # column ring through the octagon corners
    g.cyl(0, 0, 1.05, 5.8, 3.1, 8, "wood_dark", smooth_=False, rot=oct_, zr=zr)   # dark inner chamber
    corners = [(rc * math.cos(oct_ + k * math.pi / 4), rc * math.sin(oct_ + k * math.pi / 4)) for k in range(8)]
    for x, y in corners:
        g.cyl(x, y, 1.05, 5.75, 0.2, 8, "white", zr=zr)
        g.box(x - 0.28, x + 0.28, y - 0.28, y + 0.28, 1.05, 1.35, "stone_light", zr=zr)
        g.box(x - 0.26, x + 0.26, y - 0.26, y + 0.26, 4.15, 4.4, "stone_light", zr=zr)
    for k in range(8):
        (x0, y0), (x1, y1) = corners[k], corners[(k + 1) % 8]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        nx, ny = mx / math.hypot(mx, my), my / math.hypot(mx, my)
        ux, uy = x1 - x0, y1 - y0
        P = lambda f, z, o=0.0: (x0 + ux * f + nx * o, y0 + uy * f + ny * o, z)
        # bronze grille: rails + bars
        for z in (1.5, 4.1):
            g.beam(P(0.06, z), P(0.94, z), 0.07, 0.07, "green_dark")
        for i in range(1, 9):
            g.beam(P(i / 9, 1.5), P(i / 9, 4.1), 0.04, 0.04, "green_dark")
        # pointed-arch head: a marble spandrel panel with the arch cut out of its lower edge
        arch = [P(f, 4.4 + 0.75 * (1 - (2 * f - 1) ** 2) ** 0.5 + 0.18 * (1 - abs(2 * f - 1)), 0.02)
                for f in [i / 10 for i in range(11)]]
        pts = [P(0, 5.75, 0.02), P(0, 4.4, 0.02)] + arch[1:-1] + [P(1, 4.4, 0.02), P(1, 5.75, 0.02)]
        g.face(pts, "cream", (nx, ny, 0), zr)
        g.beam(P(0, 5.65, 0.04), P(1, 5.65, 0.04), 0.12, 0.08, "stone_light")
        if k % 2 == 0:   # çeşme basin + spout on the axis faces
            g.beam((mx + nx * 0.45, my + ny * 0.45, 0.7), (mx + nx * 0.45, my + ny * 0.45, 1.25), 1.4, 0.7, "white")
            g.beam((mx + nx * 0.1, my + ny * 0.1, 1.9), (mx + nx * 0.4, my + ny * 0.4, 1.8), 0.08, 0.08, "yellow")
    # saçak: deep sloping lead eave on a timber band, then the drum and the dome
    g.cyl(0, 0, 5.75, 6.0, 4.0, 8, "wood_dark", smooth_=False, rot=oct_, zr=zr)
    g.cyl(0, 0, 6.0, 6.75, 4.9, 8, "steel", r1=3.2, smooth_=False, rot=oct_, zr=zr)
    g.cyl(0, 0, 6.75, 7.5, 3.0, 8, "stone_light", smooth_=False, rot=oct_, zr=zr)
    g.cyl(0, 0, 7.45, 7.6, 3.15, 8, "stone", smooth_=False, rot=oct_, zr=zr)
    _dome(g, 0, 0, 7.6, 3.05, "steel", squash=0.95, seg=16)
    g.cyl(0, 0, 10.4, 11.4, 0.07, 6, "yellow", smooth_=False)
    g.sphere((0, 0, 11.0), 0.2, 8, 4, "yellow")
    g.torus((0, 0, 11.75), 0.4, 0.09, 14, 5, "yellow")
    return g


# ------------------------------------------------------------------ sanayi street-end markers
def build_chimney():
    """Brick factory chimney (~30 m) with a concrete plinth and red / white aviation bands at the top."""
    g = G(ao=True)
    zr = (0, 31)
    g.box(-2.0, 2.0, -2.0, 2.0, -1.0, 3.0, "concrete", zr=zr)
    g.cyl(0, 0, 3.0, 27.0, 1.5, 12, "roof_dark", r1=1.0, zr=zr)
    for k, (z0, sw) in enumerate(((27.0, "white"), (28.0, "red"), (29.0, "white"))):
        g.cyl(0, 0, z0, z0 + 1.0, 1.0 + 0.04 * k, 12, sw, r1=1.0 + 0.04 * k, zr=zr)
    g.cyl(0, 0, 30.0, 30.4, 1.18, 12, "metal", zr=zr)
    return g


def build_water_tower():
    """Steel water tower (~27 m): four braced legs, a cylindrical tank and a conical cap."""
    g = G(ao=True)
    zr = (0, 28)
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.beam((sx * 2.6, sy * 2.6, -0.5), (sx * 1.6, sy * 1.6, 19.0), 0.35, 0.35, "steel")
    for z in (5.0, 11.0, 17.0):
        f = 2.6 - (2.6 - 1.6) * z / 19.0
        for a, b in (((-f, -f), (f, -f)), ((f, -f), (f, f)), ((f, f), (-f, f)), ((-f, f), (-f, -f))):
            g.beam((a[0], a[1], z), (b[0], b[1], z), 0.18, 0.18, "steel")
    g.cyl(0, 0, 19.0, 24.5, 3.2, 16, "metal_light", zr=zr)
    g.cyl(0, 0, 21.5, 22.2, 3.25, 16, "red", zr=zr)
    g.cyl(0, 0, 24.5, 27.0, 3.3, 16, "steel", r1=0.2, zr=zr)
    return g


def build_mosque_avlu(rect, top, natural, road_z):
    """The mosque's raised forecourt (avlu), world coordinates: stone retaining walls round the platform rect (front
    over the street with steps up the middle and a railing; sides / back holding the hill), paving, a şadırvan
    (ablution fountain) on the axis, cypresses at the corners and along the hill above the walls."""
    x0, x1, y0, y1 = rect
    g = G(ao=True)
    zr = (road_z - 1, top + 12)
    cx = (x0 + x1) / 2
    STEP_W, STEP_D, BAND = 6.0, 3.2, 0.7
    # paving
    g.box(x0, x1, y0, y1, top - 0.08, top + 0.02, "stone_light", skip=("bottom",), zr=zr)
    # retaining walls on the band outside the edge, 2 m panels following the ground
    def wall(a, b, out, front=False):
        L_ = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(L_ / 2.0))
        for i in range(n):
            p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            q = (a[0] + (b[0] - a[0]) * (i + 1) / n, a[1] + (b[1] - a[1]) * (i + 1) / n)
            if front and abs((p[0] + q[0]) / 2 - cx) < STEP_W / 2:
                continue
            m = ((p[0] + q[0]) / 2 + out[0] * BAND, (p[1] + q[1]) / 2 + out[1] * BAND)
            nat = natural(m)
            lo, hi = min(top, nat) - 0.6, max(top + (0.45 if front else 0.15), nat + 0.3)
            xs = sorted((p[0], q[0], p[0] + out[0] * BAND, q[0] + out[0] * BAND))
            ys = sorted((p[1], q[1], p[1] + out[1] * BAND, q[1] + out[1] * BAND))
            g.box(xs[0], xs[-1], ys[0], ys[-1], lo, hi, "stone", zr=zr)
            g.box(xs[0] - 0.05, xs[-1] + 0.05, ys[0] - 0.05, ys[-1] + 0.05, hi, hi + 0.12, "stone_light", zr=zr)
    wall((x0, y0), (x1, y0), (0, -1), front=True)
    wall((x1, y0), (x1, y1), (1, 0))
    wall((x1, y1), (x0, y1), (0, 1))
    wall((x0, y1), (x0, y0), (-1, 0))
    # steps up the middle of the front, flanked by low cheek walls
    n = 9
    for i in range(n):
        z = road_z + (top - road_z) * (i + 1) / n
        yy = y0 - STEP_D + STEP_D * i / n
        g.box(cx - STEP_W / 2, cx + STEP_W / 2, yy, y0, z - (top - road_z) / n, z, "stone_light", zr=zr)
    for sx in (-1, 1):
        xx = cx + sx * (STEP_W / 2 + 0.3)
        g.box(xx - 0.3, xx + 0.3, y0 - STEP_D, y0, road_z - 0.3, top + 0.45, "stone", zr=zr)
    # railing on the front wall (teal, posts every 2 m) either side of the steps
    for a0, a1 in ((x0, cx - STEP_W / 2 - 0.6), (cx + STEP_W / 2 + 0.6, x1)):
        g.box(a0, a1, y0 - BAND / 2 - 0.03, y0 - BAND / 2 + 0.03, top + 1.45, top + 1.52, "teal_dark", zr=zr)
        k = int((a1 - a0) / 2.0)
        for i in range(k + 1):
            xx = a0 + (a1 - a0) * i / max(1, k)
            g.box(xx - 0.04, xx + 0.04, y0 - BAND / 2 - 0.04, y0 - BAND / 2 + 0.04, top + 0.57, top + 1.5, "teal_dark", zr=zr)
    # şadırvan: octagonal basin, eight posts, a wide lead roof with a small dome, on the axis
    sy = y0 + 4.2
    g.cyl(cx, sy, top, top + 0.7, 2.0, 8, "stone_light", smooth_=False, zr=zr)
    g.cyl(cx, sy, top + 0.62, top + 0.72, 1.75, 8, "sea", smooth_=False, zr=zr)
    g.cyl(cx, sy, top + 0.7, top + 1.6, 0.55, 8, "stone", smooth_=False, zr=zr)
    for i in range(8):
        a = 2 * math.pi * (i + 0.5) / 8
        g.cyl(cx + 2.35 * math.cos(a), sy + 2.35 * math.sin(a), top, top + 3.0, 0.12, 6, "stone_light", zr=zr)
    g.cyl(cx, sy, top + 3.0, top + 3.9, 3.1, 8, "steel", r1=1.3, smooth_=False, zr=zr)
    _dome(g, cx, sy, top + 3.9, 1.3, "steel", squash=0.9, seg=12)
    # cypresses: forecourt corners and along the hill above the side / back walls
    def cypress(x, y, z, h):
        g.cyl(x, y, z, z + 0.6, 0.18, 6, "wood_dark", zr=zr)
        g.cyl(x, y, z + 0.5, z + h, 0.85, 8, "plant_dark", r1=0.05, zr=zr)
    for xx in (x0 + 2.0, x1 - 2.0):
        cypress(xx, y0 + 2.0, top, 8.5)
    for t in range(1, 6):
        for xx, yy in ((x0 - 2.5, y0 + (y1 - y0) * t / 6), (x1 + 2.5, y0 + (y1 - y0) * t / 6),
                       (x0 + (x1 - x0) * t / 6, y1 + 2.5)):
            cypress(xx, yy, natural((xx, yy)) - 0.2, 7.0 + (t % 2) * 2.0)
    return g

