"""Touch pass: shop windows of the landmark buildings.
Galataport's arcades, the instrument shops of Yüksek Kaldırım, the café beside the Kamondo stairs and the one on Kabataş
pier were built with a few flat pictures behind bars. Every opening gets a painted kit window (P_win_<trade>_w<n>) of the
trade on its own sign; the picture and its bars are cut out of the building. The openings come from the builders' own
numbers (assets/raw/map/landmarks: galataport/build_galataport.py, galata/gl_stairs.py and gl_kamondo.py, kabatas/
build_kabatas.py), not from the mesh, so the pass can run on its own output.
"""
import math
from collections import namedtuple

import numpy as np
from touch_lib import Mesh

EPS = .003
# Shops round a building's corner would show each other's goods: the long front's room ends .216 m deep there, the end
# front's starts behind a jamb of .22 m.
CORNER, JAMB = .45, .22
DARK = (.33, .9462), (1527, 1878, 2433, 65535)  # the palette cell and tint of the panels below the windows
# A wall in Blender's plan: a point, the direction to a viewer's right, the direction out of the wall.
Wall = namedtuple('Wall', 'p d n')
# a and z ranges on the wall; o: the window's own plane; deep: its y scale; cuts: (z0, z1, o0, o1) emptied over `hole`, the
# opening's whole a range
Opening = namedtuple('Opening', 'mesh wall a z o deep trade cuts hole')
WORDS = {'KAHVE': 'kahve', 'LOKANTA': 'lokanta', 'KİTAP': 'kitapci', 'DONDURMA': 'dondurma', 'BALIK': 'balikci'}  # in atlas order


def wall(p, d):
    d = np.array(d) / math.hypot(*d)
    return Wall(np.array(p), d, np.array([d[1], -d[0]]))


# ---- Galataport ----------------------------------------------------------------------------------------------------------
SITE = wall((-948., -872.), (.75503, .65569))


def sides(u0, u1, o0, o1):
    """The four fronts of a block on the site: street, sea, and the ends at u0 and u1."""
    at = lambda u, o: SITE.p + SITE.d * u + SITE.n * o
    return wall(at(u1, o0), -SITE.d), wall(at(u0, o1), SITE.d), wall(at(u0, o0), SITE.n), wall(at(u1, o1), -SITE.n)


def at_corner(front, i, n, a0, a1):
    """Window i of n on a front of sides(): its a range and its y scale."""
    if front < 2:
        return (a0, a1), 1. if 0 < i < n - 1 else CORNER
    return (a0 + JAMB * (i == 0), a1 - JAMB * (i == n - 1)), 1.


# Trades from a viewer's left to right. Capitals: the word on that shop's awning. The old post office repeated words next
# to each other, so its awnings get these ones; the pavilions keep theirs (giyim MODA, tasarim TASARIM, kitapci KİTAP).
POST = ('KAHVE KİTAP BALIK LOKANTA DONDURMA KAHVE LOKANTA', 'BALIK DONDURMA KİTAP KAHVE LOKANTA BALIK KAHVE',
        'cicekci tasarim saatci', 'oyuncakci antikaci pastane')
PAVILIONS = (
    (168., 231., ('giyim kahve giyim saatci kitapci pastane tasarim cicekci giyim kunduraci giyim dondurma kitapci plakci tasarim oyuncakci',
                  'antikaci kitapci giyim hali kahve lokanta dondurma elektronik cicekci kitapci kunduraci pastane balikci cay oyuncakci saatci',
                  'pastane plakci kahve', 'lokanta giyim cicekci')),
    (241., 266., ('kitapci kahve tasarim oyuncakci giyim kuafor', 'plakci giyim dondurma lokanta kahve kitapci',
                  'saatci pastane cicekci', 'elektronik tasarim kunduraci')))


def post_office():
    for k, (w, row) in enumerate(zip(sides(46., 80., 10.5, 25.5), POST)):
        row = row.split()
        spans = [(.42, 4.08, 0.), (5.4, 10.6, .35), *((11.92 + i * 11 / 3, 11.08 + (i + 1) * 11 / 3, 0.) for i in range(3)), (23.4, 28.6, .35),
                 (29.92, 33.58, 0.)] if len(row) == 7 else [(.42, 3.58, 0.), (4.9, 10.1, .35), (11.42, 14.58, 0.)]
        for i, ((a0, a1, o), t) in enumerate(zip(spans, row, strict=True)):
            a, deep = at_corner(k, i, len(row), a0, a1)
            yield Opening('lmx_galataport_west', w, a, (.8, 3.15), o - .4, deep, WORDS.get(t, t), [(.8, 3.15, o - .46, o - .36)], (a0, a1))


def pavilions():
    for u0, u1, rows in PAVILIONS:
        for k, (w, row, ln) in enumerate(zip(sides(u0, u1, 11.8, 24.7), rows, (u1 - u0, u1 - u0, 12.9, 12.9))):
            row = row.split()
            n, m = len(row), (ln - 2.4) / len(row)
            for i, t in enumerate(row):
                hole = 1.2 + i * m + (.32 if i else 0), 1.2 + (i + 1) * m - (.32 if i < n - 1 else 0)
                a, deep = at_corner(k, i, n, *hole)
                yield Opening('lmx_galataport_east', w, a, (.75, 3.1), -1.2, deep, t, [(.7, 3.15, -1.25, -1.195), (.75, 3.1, -1.19, -1.17)], hole)


# ---- Galata --------------------------------------------------------------------------------------------------------------
STAIR = wall((-992., -782.), (-.27472, .96152))  # n points to the climber's right
LOT = (72.8 - 7.6) / 12
SIGNS = 'davul gitar saz plakci saz gitar antikaci kahve'.split()  # DAVUL, GİTAR, SAZ EVİ, PLAK, NEY, AKUSTİK, HEDİYELİK, KAHVE
SHOPS = (  # lots with a house on each side of the stairs: number -> floor of the display
    (-1, dict(enumerate((3.58, 5.13, 6.68, 8.23, 9.78, 11.33, 12.88, 14.43, 15.98, 17.53, 19.08)))),
    (1, {1: 4.91, 3: 8.01, 4: 9.56, 5: 11.11, 6: 12.66, 7: 14.21, 8: 15.76, 9: 17.31, 10: 18.86}))


def shopfront(w, a0, a1, z, trade, deep=.7):
    return Opening('lmx_yuksek_kaldirim', w, (a0, a1), (z, z + 1.7), -.1, deep, trade, [(z, z + 1.7, -.41, -.05)], (a0, a1))


def stairs():
    at = lambda s, v: STAIR.p + STAIR.d * v + STAIR.n * s
    for side, lots in SHOPS:
        for c, z in lots.items():
            w = wall(at(side * 3.25, 7.6 + (c + (side > 0)) * LOT), STAIR.d * -side)
            a0, a1 = (.22, LOT - 1.62) if side < 0 else (1.62, LOT - .22)
            yield shopfront(w, a0, a1, z, SIGNS[(c + (0 if side < 0 else 3)) % 8], .7 if c else CORNER)
    yield shopfront(wall(at(-11.25, 7.6), STAIR.n), 8 - 5 + 1.62, 8 - .22, 2.15, 'gitar', CORNER)  # GALATA MÜZİK
    yield shopfront(wall(at(3.25, 7.6 + LOT), STAIR.n), .22, 3.1 - 1.62, 2.1, 'gitar', CORNER)  # AKUSTİK


def cafe():
    c = wall((-1085., -746.2), (.4735, .8808))
    z0, z1 = 3.1, 5.75
    yield Opening('lmx_kamondo', wall(c.p + c.n * 6.3, c.n), (.62, 2.3), (z0, z1), -.35, .7, 'kahve', [(z0, z1, -.36, -.31)], (.62, 2.3))


def pier():
    """The glazed front on Kabataş pier's passage; the panes above the windows stay."""
    c = wall((-404., -420.), (26., 32.))
    posts = (28.5, 26., 23., 20., 17., 14.)
    for b0, b1, t in zip(posts, posts[1:], 'kitapci dondurma cay pastane kahve'.split(), strict=False):
        a, z = (.05 - b0, -.05 - b1), (.27, 2.87)
        yield Opening('lmx_kabatas_iskele', wall(c.p - c.d * 4.99, -c.n), a, z, 0., .8, t, [(*z, -.02, .03), (z[1], 3.05, .012, .03)], a)  # a wall stands .41 m behind


def openings():
    return [*post_office(), *pavilions(), *stairs(), *cafe(), *pier()]


def module(op):
    """The kit window that is stretched least, and its scale."""
    wide, tall = op.a[1] - op.a[0], (op.z[1] - op.z[0]) / 2.6
    w = min(max(round(wide / tall), 2), 5)
    return f'P_win_{op.trade}_w{w}', (wide / w, tall, op.deep)


# ---- the edits -----------------------------------------------------------------------------------------------------------
def on_wall(P, w):
    """Game coordinates -> (a, z, o) on a wall."""
    x, y = P[..., 0] - w.p[0], -P[..., 2] - w.p[1]
    return np.stack([x * w.d[0] + y * w.d[1], P[..., 1], x * w.n[0] + y * w.n[1]], -1)


def split(poly, dist):
    """A polygon's corner rows on the negative and on the positive side of a line, given every corner's distance to it."""
    out = [], []
    for i, (p, d) in enumerate(zip(poly, dist)):
        q, e = poly[i - 1], dist[i - 1]
        if (d > EPS and e < -EPS) or (d < -EPS and e > EPS):
            cut = q + (p - q) * (e / (e - d))
            out[0].append(cut)
            out[1].append(cut)
        if d <= EPS:
            out[0].append(p)
        if d >= -EPS:
            out[1].append(p)
    return out


def without(tri, w, box):
    """What is left of a triangle outside the rectangle box = (a0, a1, z0, z1) of a wall."""
    left, rest = [], list(tri)
    for axis, at, side in ((0, box[0], 1), (0, box[1], -1), (1, box[2], 1), (1, box[3], -1)):
        away, rest = split(rest, side * (on_wall(np.array(rest)[:, :3], w)[:, axis] - at))
        flat = on_wall(np.array(away)[:, :3], w)[:, axis] - at if away else np.zeros(1)
        if np.abs(flat).max() > EPS:
            left += [(away[0], away[i], away[i + 1]) for i in range(1, len(away) - 1)]
        if len(rest) < 3:
            break
    return left


def cut(soup, ops):
    """The soup without the pictures and bars of the openings, and the number of triangles that changed."""
    n = 0
    for op in ops:
        for z0, z1, o0, o1 in op.cuts:
            q = on_wall(soup[:, :, :3], op.wall)
            a0, a1 = op.hole
            hit = (q.max(1) > (a0 + EPS, z0 + EPS, o0)).all(1) & (q.min(1) < (a1 - EPS, z1 - EPS, o1)).all(1)
            hit &= (q[:, :, 2] > o0).all(1) & (q[:, :, 2] < o1).all(1)
            if hit.any():
                left = [t for tri in soup[hit] for t in without(tri, op.wall, (a0, a1, z0, z1))]
                soup = np.concatenate([soup[~hit], np.array(left).reshape(-1, 3, soup.shape[2])])
                n += int(hit.sum())
    return soup, n


def reword(soup, words):
    """Other words on the post office's awnings: the lettering sits in equal cells of the landmark atlas (slot 13)."""
    for op, word in words:
        q, c = on_wall(soup[:, :, :3], op.wall), sum(op.a) / 2
        hit = ((q > (c - .85, 2.7, op.o + 1.7)) & (q < (c + .85, 3.08, op.o + 1.9))).all((1, 2))
        if hit.any():
            shown = (soup[hit, :, 7].mean() * 2048 - 1536 - 300) // 26
            soup[hit, :, 7] += (list(WORDS).index(word) - shown) * 26 / 2048
    return soup


def jamb(op, a0, a1):
    """A dark panel between the opening's edge and the window."""
    P = [op.wall.p + op.wall.d * a + op.wall.n * (op.o + .01) for a in (a0, a1, a1, a0)]
    return Mesh([(x, z, -y) for (x, y), z in zip(P, np.repeat(op.z, 2))], [(op.wall.n[0], 0, -op.wall.n[1])] * 4, [DARK[0]] * 4,
                np.array([DARK[1]] * 4, np.uint16), [(0, 1, 2), (0, 2, 3)])


def merged(meshes):
    return Mesh.of_soup(np.concatenate([m.soup() for m in meshes]), 'M_kit')


def run(city, stats):
    ops = openings()
    names = {op.mesh for op in ops}
    words = [(op, w) for op, w in zip(post_office(), ' '.join(POST[:2]).split())]
    for k in city.visual():
        g = city.glb(k)
        for name, nd in g.nodes():
            for p in g.prims(nd) if name in names else ():
                mat = g.material(p)
                if mat == 'M_shadow':
                    continue
                old = g.read(p).soup()
                new, n = cut(old, [op for op in ops if op.mesh == name])
                if mat == 'M_lm' and name == 'lmx_galataport_west':
                    uv = new[:, :, 7].copy()
                    new = reword(new, words)
                    n += int((np.abs(new[:, :, 7] - uv) > 1e-4).any(1).sum())
                if n:
                    g.write_prim(p, Mesh.of_soup(new, mat))
                    stats['faces cut or reworded'] += n
    if stats:
        city.resync(names)
    jambs = {}
    for op in ops:
        name, scale = module(op)
        x, y = op.wall.p + op.wall.d * op.a[0] + op.wall.n * op.o
        city.place(name, (x, op.z[0], -y), math.atan2(op.wall.d[1], op.wall.d[0]), scale)
        stats[op.mesh] += 1
        for a0, a1 in ((op.hole[0], op.a[0]), (op.a[1], op.hole[1])):
            if a1 > a0:
                jambs.setdefault(city.key(x, -y), []).append(jamb(op, a0, a1))
    city.add_mesh('windows', {k: [merged(m)] for k, m in jambs.items()})
