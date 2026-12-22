"""Touch pass: Beşiktaş square and Tophane square get inlaid paving and the life of a square around it.

The paving replaces the ground inside a region bounded by the streets' pavements. Shapes are convex (x, z) polygons laid
one after the other, a later one cutting what lies under it; each keeps its stone pattern in 2 m quads, because the
stones sit in the palette atlas and cannot repeat there. Props go where `Yard` finds room: clear of anchors, the crowd's
walks, the driving lanes, streets, landmarks and everything already standing there, otherwise they are left out.
"""
import math
from collections import defaultdict

import numpy as np

from touch_coplanar import split, subtract
from touch_lib import ROOT, Glb, Mesh, inside
from touch_squares_kit import AH, AW, STONE_M, STONES, kit, linear, rgb, sett, slab  # noqa: F401 (kit: used by touch_city)

GROUND = ('city_land', 'city_courtyards', 'city_sidewalk')
LEVEL = .05  # m: ground faces this close to the collision ground are the old paving
SEAM = .012  # m: a face reaching less than this into a region was cut by an earlier run
UNDERLAY = .04  # m below the paving: a dark bed behind the hairline cracks between the pieces
UP = np.array([0., 1, 0])


# ---- plane geometry, points are (x, z)
def lerp(a, b, t):
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def polar(c, r, deg):
    return c[0] + r * math.cos(math.radians(deg)), c[1] + r * math.sin(math.radians(deg))


def turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def ccw(poly):
    return poly if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(poly, poly[1:] + poly[:1])) > 0 else poly[::-1]


def area(p):
    q = p[:, [0, 2]].tolist()
    return abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(q, q[1:] + q[:1]))) / 2


def triangles(poly):
    """Ear clipping of a simple polygon."""
    p, out = ccw([tuple(q) for q in poly]), []
    while len(p) > 3:
        for i in range(len(p)):
            a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
            if turn(a, b, c) > 1e-9 and not any(q not in (a, b, c) and min(turn(a, b, q), turn(b, c, q), turn(c, a, q)) >= 0 for q in p):
                out.append((a, b, c))
                del p[i]
                break
        else:
            raise ValueError('polygon crosses itself')
    return [*out, tuple(p)]


def segment_gap(a, b, c, d):
    """Distance between the segments ab and cd."""
    if turn(a, b, c) * turn(a, b, d) < 0 and turn(c, d, a) * turn(c, d, b) < 0:
        return 0.

    def point(p, u, v):
        w = (v[0] - u[0]) ** 2 + (v[1] - u[1]) ** 2
        t = min(max(((p[0] - u[0]) * (v[0] - u[0]) + (p[1] - u[1]) * (v[1] - u[1])) / w, 0), 1) if w else 0
        return math.dist(p, lerp(u, v, t))
    return min(point(a, c, d), point(b, c, d), point(c, a, b), point(d, a, b))


def normals(path):
    """Mitred sideways vectors of a path's points."""
    d = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:])]
    d = [(x / math.hypot(x, z), z / math.hypot(x, z)) for x, z in d]
    out = []
    for i in range(len(path)):
        u, v = d[max(i - 1, 0)], d[min(i, len(d) - 1)]
        k = 1 + u[0] * v[0] + u[1] * v[1]
        out.append((-(u[1] + v[1]) / k, (u[0] + v[0]) / k))
    return out


def shifted(path, off):
    return [(p[0] + n[0] * off, p[1] + n[1] * off) for p, n in zip(path, normals(path))]


def crossing(a, b, c, d):
    k = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
    if abs(k) < 1e-9:
        return None
    t = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / k
    s = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / k
    return lerp(a, b, t) if -.001 <= t <= 1.001 and -.001 <= s <= 1.001 else None


def joined(paths):
    """A closed outline from paths in order, each cut where it meets the next."""
    paths = [list(p) for p in paths]
    for i in range(len(paths)):
        a, b = paths[i], paths[(i + 1) % len(paths)]
        hit = next(((m, n, q) for m in range(len(a) - 1, 0, -1) for n in range(1, len(b)) for q in [crossing(a[m - 1], a[m], b[n - 1], b[n])] if q), None)
        if hit:
            m, n, q = hit
            paths[i], paths[(i + 1) % len(paths)] = a[:m] + [q], [q] + b[n:]
    out = []
    for p in (q for path in paths for q in path):
        if not out or math.dist(p, out[-1]) > .05:
            out.append(p)
    return out[:-1] if math.dist(out[0], out[-1]) < .05 else out


def resample(path, step):
    """Points at equal distances of about `step` along a path."""
    s = [0.]
    for a, b in zip(path, path[1:]):
        s.append(s[-1] + math.dist(a, b))
    n = max(1, round(s[-1] / step))
    return [at(path, s[-1] * i / n) for i in range(n + 1)]


def smooth(path, rounds=3):
    """Corner cutting: a bent path becomes a curve with the same ends."""
    for _ in range(rounds):
        path = [path[0], *(q for a, b in zip(path, path[1:]) for q in (lerp(a, b, .25), lerp(a, b, .75))), path[-1]]
    return path


def at(path, s):
    for a, b in zip(path, path[1:]):
        d = math.dist(a, b)
        if s <= d or b is path[-1]:
            return lerp(a, b, s / d)
        s -= d


def heading(path, s):
    a, b = at(path, max(s - .1, 0)), at(path, s + .1)
    return math.atan2(-(b[1] - a[1]), b[0] - a[0])  # yaw that turns a module's x axis along the path


# ---- the ground
class Ground:
    """Heights of the collision ground."""

    def __init__(s, city):
        s.city, s.cells, s.done = city, defaultdict(list), set()

    def tile(s, key):
        s.done.add(key)
        if key not in s.city.info:
            return
        g = Glb(s.city.src / f'tiles/{key}_col.glb')
        for name, node in g.nodes():
            if name in ('COL_land', 'COL_sidewalk'):
                for prim in g.prims(node):
                    m = g.read(prim)
                    for t in m.P[m.I].astype(float):
                        n = np.cross(t[1] - t[0], t[2] - t[0])
                        if abs(n[1]) > .8 * np.linalg.norm(n):
                            lo, hi = np.floor(t.min(0) / 4).astype(int), np.floor(t.max(0) / 4).astype(int)
                            for i in range(lo[0], hi[0] + 1):
                                for j in range(lo[2], hi[2] + 1):
                                    s.cells[i, j].append(t)

    def __call__(s, x, z):
        key = s.city.key(x, z)
        if key not in s.done:
            s.tile(key)
        best = None
        for reach in (1e-6, .02, .3):  # a point in a hairline gap takes the nearest face
            for a, b, c in s.cells[math.floor(x / 4), math.floor(z / 4)]:
                d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
                u = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / d
                v = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / d
                if min(u, v, 1 - u - v) >= -reach:
                    y = a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1])
                    best = y if best is None else max(best, y)
            if best is not None:
                return best
        raise ValueError(f'no ground at {x:.1f}, {z:.1f}')

    def lean(s, x, z, r=1.):
        """The ground's unit normal around a point."""
        n = np.array([s(x - r, z) - s(x + r, z), 2 * r, s(x, z - r) - s(x, z + r)])
        return n / np.linalg.norm(n)


# ---- paving
TONE = {k: np.array(rgb(v)) for k, v in dict(
    black=0x343338, dark=0x5B554F, grey=0x8E867E, light=0xBCB1A1, white=0xEFE8DB, sand=0xD3BD98, cream=0xEADCC0,
    rose=0xC08C77, brick=0xA45840, sett=0x9A8D7E, setwarm=0xB59A78, bed=0x4A453F, slate=0x50697A).items()}
MEAN = {'slab': linear(slab()).mean((0, 1)), 'sett': linear(sett()).mean((0, 1))}


def tint(tone, stone, i=0, j=0):
    """Vertex colour that turns the near-white stone into the tone; neighbouring quads differ a little."""
    h = ((i * 73856093) ^ (j * 19349663)) % 97 / 96
    return np.clip(linear(TONE[tone]) / MEAN[stone] * (.95 + .08 * h), 0, 1)


def stone_uv(stone, u, v):
    x, y, n = STONES[stone]
    return (x + 1 + u * (n - 2)) / AW, 1 - (y + 1 + v * (n - 2)) / AH


class Region:
    """A simple polygon and the counter-clockwise triangles it consists of."""

    def __init__(s, outline):
        s.outline = ccw(outline)
        s.parts = [ccw(list(t)) for t in triangles(outline)]
        s.box = [(np.min(t, 0), np.max(t, 0)) for t in s.parts]
        a = np.array(s.outline)
        s.a, s.d = a, np.roll(a, -1, 0) - a

    def border(s, c):
        """Distance of a point to the outline."""
        w = np.asarray(c) - s.a
        t = np.clip((w * s.d).sum(1) / (s.d ** 2).sum(1), 0, 1)
        return np.hypot(*(w - s.d * t[:, None]).T).min()

    def holds(s, p):
        """Does a convex piece (rows of x, y, z...) lie inside (True), outside (False) or across the outline (None)?"""
        q = p[:, [0, 2]]
        c = q.mean(0)
        if s.border(c) > np.hypot(*(q - c).T).max() + SEAM:
            return inside(*c, s.outline)
        if not all(s.border(v) < .004 or inside(*v, s.outline) for v in q):
            return None
        shape = ccw([tuple(v) for v in q])  # touching the outline from inside, unless one of its corners pokes in
        poked = any(min(turn(a, b, v) / math.dist(a, b) for a, b in zip(shape, shape[1:] + shape[:1])) > .004 for v in s.outline
                    if q[:, 0].min() < v[0] < q[:, 0].max() and q[:, 1].min() < v[1] < q[:, 1].max())
        return None if poked or not inside(*c, s.outline) else True

    def near(s, p):
        """The triangles whose bounding box meets the piece's."""
        lo, hi = p[:, [0, 2]].min(0), p[:, [0, 2]].max(0)
        return [t for t, (a, b) in zip(s.parts, s.box) if a[0] < hi[0] and b[0] > lo[0] and a[1] < hi[1] and b[1] > lo[1]]


def bounds(p):
    x, z = p[:, 0].tolist(), p[:, 2].tolist()
    return p, min(x), max(x), min(z), max(z)


class Floor:
    def __init__(s, region):
        s.region, s.pieces = region, []  # pieces: rows of a Mesh soup with their (x, z) bounds

    def cut(s, shape):
        shape = ccw(list(shape))
        (x0, z0), (x1, z1) = np.min(shape, 0), np.max(shape, 0)
        out = []
        for b in s.pieces:
            rest = None if b[2] <= x0 or b[1] >= x1 or b[4] <= z0 or b[3] >= z1 else minus(b[0], shape)
            out += [b] if rest is None else map(bounds, rest)
        s.pieces = out

    def quad(s, corners, stone, tone, u=(0., 1.), v=(0., 1.), i=0, j=0):
        """One quad with its own piece of the stone pattern; corners run u0v0, u1v0, u1v1, u0v1."""
        c = tint(tone, stone, i, j)
        rows = [[x, 0, z, *UP, *stone_uv(stone, a, b), *c, 1] for (x, z), a, b in zip(corners, (u[0], u[1], u[1], u[0]), (v[0], v[0], v[1], v[1]))]
        s.pieces.append(bounds(np.array(rows if turn(*corners[:3]) > 0 else rows[::-1])))

    def lay(s, shape, stone, tone, at=(0., 0.), deg=0.):
        """A convex shape in one stone; the pattern starts at `at` and is turned by deg."""
        shape = ccw(list(shape))
        s.cut(shape)
        c, n = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        local = [((x - at[0]) * c + (z - at[1]) * n, -(x - at[0]) * n + (z - at[1]) * c) for x, z in shape]
        lo, hi = (np.floor(f(local, 0) / STONE_M + e).astype(int) for f, e in ((np.min, 1e-6), (np.max, 1 - 1e-6)))
        first = len(s.pieces)
        for i in range(lo[0], hi[0]):
            for j in range(lo[1], hi[1]):
                q = [(at[0] + x * c - z * n, at[1] + x * n + z * c) for x, z in ((a * STONE_M, b * STONE_M) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)))]
                flip = (0., 1.) if (i * 7 + j * 3) % 5 < 3 else (1., 0.)
                s.quad(q, stone, tone, flip, i=i, j=j)
        whole, s.pieces[first:] = s.pieces[first:], []
        s.pieces += [bounds(k) for p, *_ in whole for k in [clip(p, shape)] if k is not None]

    def strip(s, path, bands, closed=False):
        """Bands of stone along a path: (from, to, stone, tone) in metres to its side; tones may alternate ('a/b'). A closed
        outline keeps its corners."""
        if closed:
            path = [*path, path[0]]
            pts = [lerp(a, b, k / n) for a, b in zip(path, path[1:]) for n in [math.ceil(math.dist(a, b) / STONE_M - .4)] for k in range(n)]
            nrm = normals([pts[-1], *pts, *pts[:2]])[1:-1]
            pts.append(pts[0])
        else:
            pts = resample(path, STONE_M)
            nrm = normals(pts)
        side = lambda k, o: (pts[k][0] + nrm[k][0] * o, pts[k][1] + nrm[k][1] * o)
        lo, hi = min(b[0] for b in bands), max(b[1] for b in bands)
        for k in range(len(pts) - 1):
            s.cut([side(k, lo), side(k + 1, lo), side(k + 1, hi), side(k, hi)])
        for a, b, stone, tone in bands:
            tones, n = tone.split('/'), max(1, math.ceil((b - a) / STONE_M - .01))
            for k in range(len(pts) - 1):
                for m in range(n):
                    u, w = a + (b - a) * m / n, a + (b - a) * (m + 1) / n
                    s.quad([side(k, u), side(k + 1, u), side(k + 1, w), side(k, w)], stone, tones[k % len(tones)],
                           v=(0., (b - a) / n / STONE_M), i=k, j=m)

    def ring(s, c, r0, r1, n, stone, tone, deg=0.):
        """A ring of n pieces; tones may alternate ('a/b')."""
        tones = tone.split('/')
        for k in range(n):
            a, b = deg + 360 * k / n, deg + 360 * (k + 1) / n
            q = [polar(c, r0, a), polar(c, r0, b), polar(c, r1, b), polar(c, r1, a)]
            s.cut(q)
            s.quad(q, stone, tones[k % len(tones)], (0., min(1., 2 * math.pi * r1 / n / STONE_M)), (0., min(1., (r1 - r0) / STONE_M)), k, 0)

    def disc(s, c, r, n, stone, tone, deg=0.):
        s.lay([polar(c, r, deg + 360 * k / n) for k in range(n)], stone, tone, c, deg)

    def finish(s, ground, size):
        """Pieces cut to the region and to the tiles, at ground height, with the bed under them: {tile key: [Mesh]}."""
        rows = defaultdict(list)
        lo, hi = s.region.a.min(0), s.region.a.max(0)
        bed = []
        for x in np.arange(math.floor(lo[0] / 8) * 8, hi[0], 8):
            for z in np.arange(math.floor(lo[1] / 8) * 8, hi[1], 8):
                q = [(x, z), (x + 8, z), (x + 8, z + 8), (x, z + 8)]
                bed.append(np.array([[a, 0, b, *UP, *stone_uv('slab', .5, .5), *tint('bed', 'slab'), 1] for a, b in q]))
        for pieces, drop in (([b[0] for b in s.pieces], 0.), (bed, UNDERLAY)):
            for p in pieces:
                for q in s.within(p):
                    for key, r in tiled(q, size):
                        r[:, 1] = [ground(x, z) - drop for x, z in r[:, [0, 2]]]
                        rows[key] += [[r[0], r[i + 1], r[i]] for i in range(1, len(r) - 1)]
        return {k: [Mesh.of_soup(np.array(t), 'M_kit')] for k, t in sorted(rows.items())}

    def within(s, p):
        """The parts of a convex piece inside the region."""
        held = s.region.holds(p)
        if held is not None:
            return [p] if held else []
        return [k for t in s.region.near(p) for k in [clip(p, t)] if k is not None]


def clip(p, shape):
    """The part of a convex piece inside a counter-clockwise convex shape."""
    for a, b in zip(shape, shape[1:] + shape[:1]):
        p, _ = split(p, a, b, 0.)
        if p is None:
            return None
    return p if area(p) > 2e-4 else None


def minus(p, shape):
    """A convex piece without a counter-clockwise convex shape: convex pieces, or None if they share no area."""
    out = []
    for a, b in zip(shape, shape[1:] + shape[:1]):
        p, rest = split(p, a, b, 0.)
        if rest is not None and area(rest) > 2e-4:
            out.append(rest)
        if p is None or area(p) < 1e-5:
            return None
    return out


def tiled(p, size):
    """A piece cut along the borders of the streamed tiles."""
    todo = [p]
    for k in (0, 2):
        out = []
        for q in todo:
            for line in range(math.floor(q[:, k].min() / size) + 1, math.ceil(q[:, k].max() / size)):
                a, b = ((line * size, 1.), (line * size, 0.)) if k == 0 else ((0., line * size), (1., line * size))
                q, rest = split(q, a, b, 0.)
                out += [rest] if rest is not None and area(rest) > 1e-6 else []
                if q is None:
                    break
            out += [q] if q is not None else []
        todo = out
    return [(f'{math.floor(c[0] / size)}_{math.floor(c[2] / size)}', q) for q in todo for c in [q[:, :3].mean(0)]]


def clear(city, ground, region, stats):
    """Takes the old paving out of a region."""
    lo, hi = region.a.min(0), region.a.max(0)
    names = set()
    for key in city.visual():
        b = city.info[key]['bounds']
        if b[0] > hi[0] or b[3] < lo[0] or b[2] > hi[1] or b[5] < lo[1]:
            continue
        glb = city.glb(key)
        for name, node in glb.nodes():
            for prim in glb.prims(node) if name in GROUND else ():
                if glb.material(prim) != 'M_kit':
                    continue
                names.add(name)  # rewritten in the single file even when nothing goes: a second run then stores it in the same order
                soup = glb.read(prim).soup()
                P = soup[:, :, :3]
                n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
                hit = (n[:, 1] > .8 * np.linalg.norm(n, axis=1)) & (P[:, :, 0].min(1) < hi[0]) & (P[:, :, 0].max(1) > lo[0]) \
                    & (P[:, :, 2].min(1) < hi[1]) & (P[:, :, 2].max(1) > lo[1])
                gone, extra = [], []
                for i in np.nonzero(hit)[0]:
                    held = region.holds(soup[i])
                    over = region.near(soup[i]) if held is None else ()
                    if held is False or held is None and not any(subtract(soup[i], t, SEAM) is not None for t in over):
                        continue
                    inner = next((m for t in over for q in [clip(soup[i], t)] if q is not None for m in [q[:, :3].mean(0)]), P[i].mean(0))
                    if abs(ground(inner[0], inner[2]) - inner[1]) > LEVEL:
                        continue
                    rest = [soup[i]] if held is None else []
                    for t in over:
                        rest = [q for r in rest for c in [subtract(r, t)] for q in ([r] if c is None else c)]
                    gone.append(i)
                    for r in rest:
                        m = r[:, [0, 2]].mean(0)
                        if not inside(*m, region.outline) or region.border(m) < SEAM:  # no slivers along the inner diagonals
                            extra += [t for k in range(1, len(r) - 1) for t in [np.array([r[0], r[k], r[k + 1]])] if region.holds(t) is not True]
                if gone:
                    soup = np.delete(soup, gone, 0)
                    if extra:
                        soup = np.concatenate([soup, np.array(extra)])
                    glb.write_prim(prim, Mesh.of_soup(soup, 'M_kit'))
                    stats['ground faces out'] += len(gone) - len(extra)
    if names:
        city.resync(names)


# ---- props
# Half length and half width of what stands on the ground, by name prefix (first match).
SIZE = (('K_tree_plane', .5, .5), ('K_tree_park', .25, .25), ('K_tree', .62, .62), ('K_lamp_street', .2, .2), ('K_simit_cart', 1.1, .5),
        ('K_planter', .84, .34), ('K_tea_counter', 2., .5), ('K_bench', .9, .33), ('K_tea_table', .75, .4), ('K_stool', .2, .2), ('K_trash', .35, .4),
        ('K_scooter', .9, .3), ('K_bus_stop', .3, .3), ('K_festoon_pole', .15, .15), ('K_cat', .25, .2), ('K_parasol', .22, .22), ('K_', .4, .4),
        ('touch_bed_ring', 2.2, 2.2), ('touch_bed', 2., .8), ('touch_hedge', 1.2, .32), ('touch_grate', .5, .5), ('touch_havuz', 2.35, 2.35),
        ('touch_bufe', 1.45, 1.2), ('touch_gazete', 1.2, 1.3), ('touch_cay', 1.7, 1.3), ('touch_balik', 1.5, .6), ('touch_cicek', 2., .8),
        ('touch_piyango', .6, .8), ('touch_stall', 1.35, .65), ('touch_chess', .45, 1.), ('touch_nargile', .35, .35), ('touch_sedir', .95, .4),
        ('touch_gunes', .5, .5), ('touch_pigeons', 1.3, .9), ('touch_piece', .22, .22), ('touch_boyaci', .4, .9), ('touch_tabela', 1., .2),
        ('touch_parasol', .22, .22), ('touch_', .5, .5))
SOFT = ('K_cat', 'touch_pigeons', 'touch_grate')  # no collider: they may stand on the crowd's walks, not in the lanes
LEANS = ('touch_bed', 'touch_grate', 'touch_havuz', 'touch_hedge', 'touch_pigeons')  # wide and low: follow the slope


def body(name, x, z, yaw):
    """The footprint as a segment with a radius."""
    a, b = next((a, b) for p, a, b in SIZE if name.startswith(p))
    r, d = min(a, b), abs(a - b)
    c, n = (math.cos(yaw), -math.sin(yaw)) if a >= b else (math.sin(yaw), math.cos(yaw))
    return (x - c * d, z - n * d), (x + c * d, z + n * d), r


class Yard:
    def __init__(s, city, ground, box, lanes, stats):
        s.city, s.ground, s.stats = city, ground, stats
        near = lambda x, z, m=0.: box[0] - m < x < box[1] + m and box[2] - m < z < box[3] + m
        s.solid, s.free = [], []  # (a, b, radius) of what stands there; (a, b, distance to keep) of what must stay open
        for t in city.tiles.values():
            for r in t['placements']:
                name, (x, _, z), q = city.name(r), r['p'], r['r']
                if near(x, z, 3) and 'b' not in r and next((True for p, *_ in SIZE if name.startswith(p)), False) and not name.startswith(('K_festoon_10', 'K_bunting')):
                    s.solid.append(body(name, x, z, 2 * math.atan2(q[1], q[3])))
            for a in t['anchors']:
                x, _, z = a['p']
                reach = a.get('radius', 1.5)
                if not near(x, z, reach):
                    continue
                if a['type'] != 'crowd':
                    s.free.append(((x, z), (x, z), reach))
                flat = lambda p: (p[0], p[2])
                if a.get('door'):
                    s.free.append(((x, z), flat(a['door']), 1.5))
                if a.get('cam'):
                    s.free.append((flat(a['cam']['p']), flat(a['cam']['look']), 1.2))
                for m in a.get('marks', []):
                    s.free.append((flat(a['cam']['p']), flat(m['p']), 1.2))
                idle = [flat(p) for p in a.get('idle', [])]
                s.free += [(p, p, 1.3) for p in idle] + [(p, q, .5) for i, p in enumerate(idle) for q in idle[:i]]
        for path, half in lanes:
            s.free += [(p, q, half) for p, q in zip(path, path[1:])]
        for e in city.city['edges']:
            pts = [(p[0], p[2]) for p in e['pts']]
            if any(near(*p, 20) for p in pts):
                s.free += [(p, q, e['width'] / 2 + .5) for p, q in zip(pts, pts[1:])]

    def fits(s, name, x, z, yaw, gap=.2):
        a, b, r = body(name, x, z, yaw)
        if any(s.city.landmark(*p) for p in (a, b, (x, z))):
            return False
        if name.startswith(SOFT):
            return True
        return all(segment_gap(a, b, c, d) > r + k + gap for c, d, k in s.solid) and all(segment_gap(a, b, c, d) > r + k for c, d, k in s.free)

    def room(s, name, x, z, yaw):
        """The spot, or the nearest one around it that has room."""
        for r, n in ((0, 1), (.35, 8), (.7, 12), (1.05, 16)):
            for k in range(n):
                p = polar((x, z), r, 360 * k / n)
                if s.fits(name, *p, yaw):
                    return p
        s.stats['no room'] += 1
        print('  no room for', name, round(x, 1), round(z, 1))

    def put(s, name, x, z, yaw=0., scale=None, check=True, stands=True, up=0.):
        """Places the module where there is room and returns the spot; yaw 0 faces +z."""
        if check:
            spot = s.room(name, x, z, yaw)
            if not spot:
                return None
            x, z = spot
        y, q = s.ground(x, z) + up, None
        if name.startswith(LEANS):
            n = s.ground.lean(x, z)
            t = np.array([n[2], 0, -n[0], 1 + n[1]]) / math.sqrt(2 + 2 * n[1])  # from straight up to the slope's normal
            c, w = math.sin(yaw / 2), math.cos(yaw / 2)
            q = [t[0] * w - t[2] * c, t[3] * c, t[2] * w + t[0] * c, t[3] * w]
        s.city.place(name, (x, y, z), yaw, scale, q)
        s.stats['props'] += 1
        if stands and not name.startswith(SOFT):
            s.solid.append(body(name, x, z, yaw))
        return x, z

    def facing(s, name, x, z, to, **more):
        return s.put(name, x, z, math.atan2(to[0] - x, to[1] - z), **more)

    def round_bed(s, name, x, z, tree=None, yaw=0.):
        """A round bed with its collider slabs, and a tree or whatever grows in the middle."""
        spot = s.put(name, x, z, yaw)
        if spot:
            s.core('touch_core_bed', *spot)
            if tree:
                s.put(tree, *spot, yaw + .7, check=False, stands=False, up=.3)

    def core(s, name, x, z):
        for k in range(3):
            s.put(name, x, z, k * math.pi / 3, check=False, stands=False)

    def tree(s, name, x, z, yaw):
        spot = s.put(name, x, z, yaw)
        if spot:
            s.put('touch_grate', *spot, yaw, check=False, stands=False)

    def tea(s, x, z, yaw, shade=None, seats=2, beside=()):
        """A tea table, its stools (guests sit on them), a parasol, and things (name, right, front) next to it."""
        spot = s.put('K_tea_table', x, z, yaw)
        if not spot:
            return
        c, n = math.cos(yaw), math.sin(yaw)
        local = lambda a, b: (spot[0] + a * c + b * n, spot[1] - a * n + b * c)
        for a, b in ((.55, 0), (-.55, 0), (0, .58), (0, -.58))[:seats]:
            s.put('K_stool', *local(a, b), yaw, check=False, stands=False)
        if shade:
            s.put(shade, *local(-.5, .62), yaw, check=False)
        for name, a, b in beside:
            s.put(name, *local(a, b), yaw)

    def row(s, name, path, starts, yaw=0., **more):
        """The same thing at several distances along a path, turned with it."""
        for d in starts:
            x, z = at(path, d)
            s.put(name, x, z, heading(path, d) + yaw, **more)

    def span(s, name, a, b, high, length=10.):
        """A string of lights or pennants from a to b, with a pole at each end; an end may share an earlier pole."""
        ends = []
        for p in (a, b):
            old = next((q for q, _, k in s.solid if k == .15 and math.dist(p, q) < 1.2), None)
            spot = old or s.room('K_festoon_pole', *p, 0.)
            if not spot:
                return
            ends.append((spot, old is None))
        (a, _), (b, _) = ends
        d, yaw = math.dist(a, b), math.atan2(-(b[1] - a[1]), b[0] - a[0])
        for p, new in ends:
            if new:
                s.put('K_festoon_pole', *p, yaw, (1, high / 3.4, 1), check=False)
        ya, yb = (s.ground(*p) + high - .06 for p in (a, b))
        roll = math.atan2(yb - ya, d) / 2
        c, n = math.cos(yaw / 2), math.sin(yaw / 2)
        s.city.place(name, (a[0], ya, a[1]), scale=(d / length, d / length, 1), q=[n * math.sin(roll), n * math.cos(roll), c * math.sin(roll), c * math.cos(roll)])
        s.stats['props'] += 1


def kerb(city, start, probes):
    """Inner edge of the pavement along the streets passing the probe points, from `start` on, the square to the right."""
    out, end = [], start
    for x, z in probes:
        gap = lambda e: min(segment_gap((a[0], a[2]), (b[0], b[2]), (x, z), (x, z)) for a, b in zip(e['pts'], e['pts'][1:]))
        e = min(city.city['edges'], key=gap)
        pts = [(p[0], p[2]) for p in e['pts']]
        if math.dist(end, pts[-1]) < math.dist(end, pts[0]):
            pts = pts[::-1]
        out += pts[1:] if out else pts
        end = out[-1]
    return shifted(out, e['width'] / 2 + city.city['sidewalk'] - .05)


# ---- Beşiktaş: a busy ferry and market square; a black and white wing spreads from the eagle over the paving
KARTAL = (33., -4.6)
CARSI = smooth([(53.6, -16.5), (56.2, 0), (58.4, 14), (59.6, 26), (63, 36), (69.6, 45)])  # market promenade, main road to the shore
ISKELE = smooth([(58.5, .6), (72, 1.6), (86, 4), (99, 3.6)])  # from the promenade to the bakeries
PARK = smooth([(28.6, 18.4), (36, 18), (45, 14.6), (58, 10.6)])  # from the palace wall
FIVE = (69., 9.4)


def feathers(floor, c, rows, a0, a1):
    """Overlapping rows of feathers around a point, the outermost first; each row: inner and outer radius, count, first tone.
    The gap left between them shows the dark bed."""
    for r0, r1, n, first in rows:
        for k in range(n):
            a, b = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
            m, w = (a + b) / 2, r1 * math.radians(b - a) / 2
            tip = r1 - w * .8
            arc = [(tip + w * .8 * math.sin(math.radians(t)), w * .98 * math.cos(math.radians(t))) for t in (0, 30, 60, 90, 120, 150, 180)]
            pts = [polar(c, r0, b), *(polar(c, r, m + math.degrees(o / r)) for r, o in arc), polar(c, r0, a)]
            mid = polar(c, (r0 + r1) / 2, m)
            floor.cut(pts)
            floor.lay([lerp(p, mid, .09 / math.dist(p, mid)) for p in pts], 'slab', ('black', 'white')[(k + first) % 2], polar(c, r0, m), m)


def modules(floor, origin, deg, tones, size=3, band=.5):
    """A field of slabs in squares of size x size stones, framed by bands of setts."""
    c, n = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    step = size * STONE_M + band
    p = lambda u, v: (origin[0] + u * c - v * n, origin[1] + u * n + v * c)
    box = np.array([((x - origin[0]) * c + (z - origin[1]) * n, -(x - origin[0]) * n + (z - origin[1]) * c) for x, z in floor.region.outline])
    lo, hi = np.floor(box.min(0) / step).astype(int), np.ceil(box.max(0) / step).astype(int)
    square = lambda u, v, w, h: [p(u, v), p(u + w, v), p(u + w, v + h), p(u, v + h)]
    field, line, knot = tones
    for i in range(lo[0], hi[0]):
        for j in range(lo[1], hi[1]):
            u, v = i * step, j * step
            floor.quad(square(u, v, band, band), 'sett', knot, (0, band / 2), (0, band / 2))
            for k in range(size):
                d = band + k * STONE_M
                floor.quad(square(u + d, v, STONE_M, band), 'sett', line, (0, 1), (0, band / 2), i, k)
                floor.quad([p(u, v + d + STONE_M), p(u, v + d), p(u + band, v + d), p(u + band, v + d + STONE_M)], 'sett', line, (0, 1), (0, band / 2), k, j)
                for m in range(size):
                    a, b = i * 5 + k, j * 5 + m
                    floor.quad(square(u + d, v + band + m * STONE_M, STONE_M, STONE_M), 'slab', field, (0., 1.) if (a * 7 + b * 3) % 5 < 3 else (1., 0.), i=a, j=b)


def besiktas(city, ground, stats):
    region = Region(joined([kerb(city, (-9, -11), [(24, -20), (72, -30)]), kerb(city, (88, -33), [(94, -12)]),
                     kerb(city, (117, 8), [(90, 35)]), kerb(city, (64, 62), [(30, 32)])]))
    f = Floor(region)
    modules(f, (57, -28), -14, ('light', 'grey', 'dark'))
    feathers(f, KARTAL, ((14.5, 21, 26, 0), (10, 16.5, 22, 1), (5, 12, 18, 0)), -40, 220)
    f.lay([(43.6, 20.2), (54.8, 17.0), (56.2, 27.5), (58.8, 36.6), (50.4, 38.4), (42.9, 26.)], 'sett', 'setwarm', (43.6, 20.2), -14)
    f.strip(PARK, [(-2.6, -2.2, 'slab', 'dark'), (-2.2, 2.2, 'sett', 'setwarm'), (2.2, 2.6, 'slab', 'dark')])
    edge = [(-3.3, -2.9, 'slab', 'black/white'), (2.9, 3.3, 'slab', 'white/black')]
    f.strip(ISKELE, [*edge, (-2.9, 2.9, 'sett', 'grey')])
    f.strip(CARSI, [*edge, (-2.9, 2.9, 'sett', 'grey')])
    c = at(CARSI, 17.4)  # five stones where the ways meet: the name of the place
    f.ring(c, 4.4, 5., 32, 'slab', 'white/black')
    f.disc(c, 4.4, 32, 'sett', 'dark')
    for k in range(5):
        f.disc(polar(c, 2.6, 72 * k - 14), 1.02, 12, 'slab', 'white')
    f.disc(c, .8, 10, 'slab', 'rose')
    f.disc(FIVE, 3.4, 24, 'sett', 'dark')
    f.ring(FIVE, 3.4, 3.8, 24, 'slab', 'white/black')
    f.strip(region.outline, [(.0, .5, 'slab', 'dark'), (.5, 1.1, 'sett', 'grey')], closed=True)
    clear(city, ground, region, stats)
    city.add_mesh('meydan_besiktas', f.finish(ground, city.size))

    y = Yard(city, ground, (5, 118, -40, 62), [(PARK, 2.55), (ISKELE, 2.95), (CARSI, 2.95)], stats)
    # north of the way to the bakeries: kiosks, backs to the main road
    y.facing('touch_bufe', 63.2, -5.4, (63.6, 1))
    y.facing('touch_gazete', 70.4, -5.0, (70.6, 1))
    y.facing('touch_piyango', 73.9, -4.2, (73.6, 1))
    y.facing('touch_boyaci', 60.4, -5.6, (55, -4))
    # the market along the promenade
    y.facing('touch_stall_atki', 64.4, 12.9, (57, 13.6))
    y.facing('touch_cicek', 64.8, 17.3, (57, 18.6))
    y.facing('touch_stall_kitap', 71.2, 28.2, (60, 26))
    y.facing('touch_balik', 83.2, 24.4, (78, 19))
    # five mooring stones in a round bed
    y.round_bed('touch_bed_ring_red', *FIVE, tree='touch_bestas')
    y.round_bed('touch_bed_ring_mix', 84.8, -5.4, tree='K_tree_park')
    y.round_bed('touch_bed_ring_mix', 60.8, 42.2, tree='K_tree_park')
    # tea garden in front of the ice cream shop, black and white like the whole neighbourhood
    y.facing('touch_cay', 45.9, 27.0, (50, 23.5))
    y.tree('K_tree_plane', 49.6, 21.6, .4)
    y.tree('K_tree_plane', 52.2, 32.0, 2.2)
    for x, z, a, shade in ((45.6, 21.4, .3, 1), (52.8, 18.6, -.4, 1), (53.4, 23.4, .7, 1), (49.4, 26.2, .1, 0), (53.6, 27.8, -.2, 1), (48.6, 32.4, .9, 1),
                           (55.6, 34.0, -.5, 1), (45.2, 24.0, 1.3, 0)):
        y.tea(x, z, a, 'touch_parasol' if shade else None)
    west = shifted(CARSI, 3.75)
    y.row('touch_hedge', west, (37.2, 39.8, 46.6, 49.2, 56.), yaw=0.)
    y.row('touch_bed_red', shifted(PARK, 3.7), (17.5, 23.6))
    # the old tea garden by the shore grows
    for x, z, a, k in ((92.4, 9.6, .5, 'red'), (87.8, 10.4, -.3, 'blue'), (88.8, 14.4, .9, 'blue'), (84.2, 14.6, -.6, 'red'), (82.2, 19.4, .3, 'green')):
        y.tea(x, z, a, 'K_parasol_' + k)
    # green edge along the streets, the driveways between the trees stay open
    y.put('touch_bed_red', 60.4, -15.2, math.atan2(16.5, 66))
    y.put('touch_bed_mix', 67.2, -16.8, math.atan2(5, 31) + .08)
    y.put('touch_bed_mix', 78.6, 33.6, math.atan2(54, 53))
    for i, d in enumerate((30, 38.5, 47)):  # pennants over the promenade
        a, b = at(shifted(CARSI, -3.9), d), at(shifted(CARSI, 3.9), d + (.6, -.6)[i % 2])
        y.span('touch_bunting', a, b, 5.4)
    for a, b in (((47.6, 19.2), (55.0, 25.4)), ((55.0, 25.4), (47.2, 31.8))):
        y.span('touch_lights', a, b, 3.9)
    for name, x, z in (('a', 48.2, 3.4), ('b', 76.4, 10.4)):
        y.put('touch_pigeons_' + name, x, z, x)
    y.put('K_lamp_street', *at(shifted(CARSI, -4.2), 26), 1.6)
    y.put('K_lamp_street', *at(shifted(CARSI, 4.2), 60), -1.6)
    y.put('K_lamp_street', 76.2, 7.6, 2.6)


def quay(city, ground, stats):
    """The promenade along the railing east of the square: waves of dark and white stone."""
    rail = sorted({(r['p'][0], r['p'][2]) for t in city.tiles.values() for r in t['placements'] if city.name(r).startswith('K_quay_rail')
                   and 130 < r['p'][0] < 188 and -9 < r['p'][2] < 26})
    if len(rail) < 5:
        return
    near, far = -.35, -4.75
    region = Region([*shifted(rail, near), *shifted(rail, far)[::-1]])
    f = Floor(region)
    pts = resample(rail, 1.)
    nrm = normals(pts)
    side = lambda k, o: (pts[k][0] + nrm[k][0] * o, pts[k][1] + nrm[k][1] * o)
    last = len(pts) - 2
    wave = lambda k, m: far + (near - far) * m / 7 + (.42 * math.sin(2 * math.pi * k / 7) if 0 < m < 7 else 0)
    for k in range(last + 1):
        for m in range(7):
            f.quad([side(k, wave(k, m)), side(k + 1, wave(k + 1, m)), side(k + 1, wave(k + 1, m + 1)), side(k, wave(k, m + 1))], 'sett',
                   ('dark', 'white', 'slate', 'white', 'slate', 'white', 'dark')[m if 0 < k < last else 0], (k % 2 / 2, k % 2 / 2 + .5), (0, .32), k // 2, m)
    clear(city, ground, region, stats)
    city.add_mesh('kordon_besiktas', f.finish(ground, city.size))


# ---- Tophane: calmer; an old tea garden under planes, a marble pool in a compass rose, chess players
HAVUZ = (-727., 607.)
CADDE = smooth([(-725.4, 579), (-724.9, 590), (-724.7, 598)])
SAHIL = smooth([(-719, 609.4), (-711.5, 614.5), (-706.2, 625), (-703.3, 634), (-696, 644.5)])
SOKAK = smooth([(-733.6, 610.2), (-741, 614.6), (-756, 620.8)])
BOARD = (-724.2, 643.4)
CHESS = (-706.8, 597.2)


def tophane(city, ground, stats):
    wall = [(-702.5, 574), (-700.7, 580.5), (-687.1, 622.4)]  # the mosque court
    shore = smooth([(-687.1, 622.4), (-687.5, 630), (-697, 641.5), (-709, 654.5), (-722, 661.5), (-736, 663.5)], 2)
    region = Region(joined([kerb(city, (-773, 588), [(-737, 578)]), wall, shore, kerb(city, (-740, 689), [(-740, 660), (-753, 636), (-767, 606)])]))
    f = Floor(region)
    modules(f, HAVUZ, -15, ('sand', 'rose', 'brick'))
    garden = [(-744.6, 620.4), (-737.8, 617.6), (-729.2, 617.8), (-727.6, 624), (-728.4, 632), (-734, 636.6), (-741.8, 637)]
    f.lay(garden, 'sett', 'setwarm', garden[0], -20)
    f.strip(garden, [(-.2, .25, 'slab', 'brick')], closed=True)
    side = [(-2.7, -2.3, 'slab', 'cream'), (-2.3, 2.3, 'sett', 'sett'), (2.3, 2.7, 'slab', 'cream')]
    for path in (CADDE, SOKAK, SAHIL):
        f.strip(path, side)
    f.disc(HAVUZ, 9.4, 40, 'slab', 'cream')
    f.ring(HAVUZ, 8.7, 9.4, 40, 'sett', 'dark')
    f.ring(HAVUZ, 8.2, 8.7, 40, 'slab', 'brick')
    for r, w, off, tones in ((6.9, 3.6, 22.5, ('rose', 'brick')), (8.2, 3.2, 0, ('sett', 'dark'))):
        for k in range(8 if off else 4):
            a = (45 if off else 90) * k + off - 15
            half = 22.5 if off else 45
            for sgn, tone in zip((-1, 1), tones):
                f.lay([HAVUZ, polar(HAVUZ, r, a), polar(HAVUZ, w, a + sgn * half)], 'slab', tone, HAVUZ, a)
    f.ring(HAVUZ, 2.2, 3.2, 24, 'sett', 'dark')
    f.ring(CHESS, 4.9, 5.4, 28, 'slab', 'brick')
    f.disc(CHESS, 4.9, 28, 'sett', 'setwarm', -15)
    c, n = math.cos(math.radians(-15)), math.sin(math.radians(-15))
    spot = lambda u, v: (BOARD[0] + u * c - v * n, BOARD[1] + u * n + v * c)
    f.lay([spot(*q) for q in ((-3.9, -3.9), (3.9, -3.9), (3.9, 3.9), (-3.9, 3.9))], 'sett', 'dark', spot(-3.9, -3.9), -15)
    for i in range(8):
        for j in range(8):
            u, v = i * .85 - 3.4, j * .85 - 3.4
            f.lay([spot(u, v), spot(u + .85, v), spot(u + .85, v + .85), spot(u, v + .85)], 'slab', ('white', 'black')[(i + j) % 2], spot(u, v), -15)
    f.strip(region.outline, [(0., .55, 'slab', 'brick'), (.55, 1.2, 'sett', 'sett')], closed=True)
    clear(city, ground, region, stats)
    city.add_mesh('meydan_tophane', f.finish(ground, city.size))

    y = Yard(city, ground, (-770, -684, 574, 668), [(CADDE, 2.6), (SOKAK, 2.6), (SAHIL, 2.6)], stats)
    y.put('touch_havuz', *HAVUZ, math.radians(15))
    y.core('touch_core_havuz', *HAVUZ)
    for a in (-47, 60, 82, 104, 126):  # benches around the pool, hedges behind them
        y.facing('K_bench', *polar(HAVUZ, 8.25, a), HAVUZ)
        x, z = polar(HAVUZ, 9.5, a)
        y.facing('touch_hedge', x, z, HAVUZ)
    # tea and water pipes under the plane
    y.tree('K_tree_plane', -736.2, 626.2, .5)
    y.facing('touch_cay', -742.0, 629.4, (-736, 627))
    y.facing('touch_tabela', -733.4, 617.9, (-733, 610))
    for i, (x, z, a) in enumerate(((-739.4, 621.6, .2), (-733.4, 621.2, -.3), (-730.6, 624.6, 1.2), (-731.4, 629.6, .5), (-736.8, 631.6, 0.1), (-739.2, 634.4, .7), (-741.6, 624.6, .9))):
        y.tea(x, z, a, ('K_parasol_green', None, 'K_parasol_red')[i % 3], beside=[('touch_nargile', .3, 1.05), *([('touch_sedir', 0, -1.2)] if i % 2 == 0 else [])])
    y.facing('K_tea_counter', -736.4, 635.4, (-736, 628))
    for a, b in (((-742.6, 621.6), (-733.8, 624.2)), ((-733.8, 624.2), (-740.2, 632.6))):
        y.span('touch_lights', a, b, 3.8)
    # chess in the shade by the mosque wall
    y.tree('K_tree_park', *CHESS, .3)
    for a in (75, 165, 255, 345):
        y.put('touch_chess', *polar(CHESS, 3.3, a), math.radians(-a))
    for x in (-4.6, 4.6):  # a flower bed on either side of the way in from the main road
        y.put('touch_bed_mix', -724.9 + x, 592.4, math.pi / 2)
    foot = shifted(wall, 1.15)
    y.row('touch_bed_mix', foot, (12, 22.5, 44))
    y.row('K_bench', foot, (16.4, 27., 39.8))
    y.facing('touch_gunes', -709.8, 606.4, (-709.8, 590))
    # a board for giants
    y.round_bed('touch_bed_ring_red', -716.6, 645.0, tree='K_tree_plane')
    men = {(0, 0): 'rook_b', (4, 0): 'king_b', (7, 0): 'rook_b', (1, 1): 'pawn_b', (2, 1): 'pawn_b', (4, 2): 'pawn_b', (6, 1): 'pawn_b',
           (0, 6): 'pawn_w', (3, 5): 'pawn_w', (5, 6): 'pawn_w', (6, 6): 'pawn_w', (1, 7): 'rook_w', (5, 7): 'king_w', (7, 5): 'rook_w'}
    for (i, j), name in men.items():
        y.put('touch_piece_' + name, *spot(i * .85 - 2.975, j * .85 - 2.975), .2, stands=False, check=(i, j) == (0, 0))
    y.facing('K_bench', *spot(0, -5.2), BOARD)
    y.facing('K_bench', *spot(-5.2, 0), BOARD)
    edge = shifted(shore, 2.4)
    y.row('touch_bed_red', edge, (28.5, 35, 41.5))
    for x, z in ((-719.4, 612.6), (-733.6, 599.6), (-713.4, 627.4), (-730.6, 653.0)):
        y.facing('K_lamp_street', x, z, HAVUZ)
    for name, x, z, a in (('touch_pigeons_a', -721.2, 605.6, .4), ('touch_pigeons_b', -712.2, 621.8, 2), ('K_cat_loaf', -739.8, 627.2, 1), ('K_cat_sit', -735.0, 627.6, 2.2),
                          ('K_cat_sit_white', -707.6, 596.2, .3), ('K_cat_loaf', -714.2, 643.6, 4), ('K_cat_sit', -729.8, 609.8, 2.5)):
        y.put(name, x, z, a)


def run(city, stats):
    ground = Ground(city)
    besiktas(city, ground, stats)
    quay(city, ground, stats)
    tophane(city, ground, stats)
