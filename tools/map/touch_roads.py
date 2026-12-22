"""Touch pass: a sound ground under the streets. The closed side roads ended in a straight cut across the main road and
its pavement: they now start at the pavement's outer edge and lie on the terrain. Pavement ends that crossed at sharp
corners stop at the kerb line, holes beside the pavement are closed, faces that lay less than 15 mm apart are lifted clear
of each other or trimmed. The broad steps before shop fronts become a paved slope on the terrain (collision too), and
nothing stands on a carriageway, in a wall, in another thing or before a door (the rules are in street_rules.py).
"""
import math
from collections import Counter, defaultdict
from multiprocessing import Pool

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, cKDTree

import touch_coplanar as flat
import touch_stairs
from street_rules import Roads, Standing, Under, Walls, before, level, prop, raster, signed, spots
from touch_lib import Glb, Mesh

WORKS, STAIRS, WALK, ROAD, LAND = 'lm_road_works', 'city_stairs', 'city_sidewalk', 'city_road', 'city_land'
NEAR = .0155  # m two faces of the ground keep between them
STREET, KERB = .03, .15  # m a closed road lies over the terrain, its pavement over the road
RAMP = 1.2  # m over which that pavement comes down to the main road's
WAY = 2.5  # m, its width
ASPHALT = np.array([[.0015, .2508], [.4985, .4992]])  # the 4 m asphalt tile on kit_palette
CLIMB = .25  # steepest terrain (mean) under a stair that a paved slope can replace
GRID = .125  # m, the raster that looks for holes
HOLE = .04  # m2, the smallest hole worth closing
OVER = .02  # m2, the smallest spill over a carriageway that counts
STRIP = .325  # m, a kerb's width
ROUNDS = 8  # of trimming
CORES = 6
LAMP = 'K_lamp_street'


# ---- polygons are rows of 12 like Mesh.soup()'s: position, normal, uv, colour
def split(poly, d):
    """A convex polygon by the signs of d at its corners: (d >= 0, d < 0), None for an empty side."""
    parts = ([], [])
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        parts[int(d[i] < 0)].append(poly[i])
        if (d[i] >= 0) != (d[j] >= 0):
            m = poly[i] + (poly[j] - poly[i]) * (d[i] / (d[i] - d[j]))
            parts[0].append(m)
            parts[1].append(m)
    return [np.array(p) if len(p) > 2 and flat.area(np.array(p)) > 1e-6 else None for p in parts]


def fan(poly):
    return [np.stack([poly[0], poly[k], poly[k + 1]]) for k in range(1, len(poly) - 1)]


def wrap(poly, cell, size):
    """Lays a texture tile (cell on the palette, size in m) over a polygon by its world position, cut at the tile's borders."""
    parts = [poly]
    for axis, k in ((0, 0), (1, 2)):
        out = []
        for p in parts:
            at = p[:, k] / size
            for n in range(math.floor(at.min() + 1e-6), math.ceil(at.max() - 1e-6)):
                q = split(p, p[:, k] / size - n)[0]
                q = q if q is None else split(q, n + 1 - q[:, k] / size)[0]
                if q is not None:
                    q[:, 6 + axis] = cell[0][axis] + np.clip(q[:, k] / size - n, 0, 1) * (cell[1] - cell[0])[axis]
                    out.append(q)
        parts = out
    return parts


def upright(a, b, drop, skin, out):
    """A vertical face from the edge ab (x, y, z each) down by drop (one per end), seen from the side `out` (x, z)."""
    q = np.array([a, b, (b[0], b[1] - drop[1], b[2]), (a[0], a[1] - drop[0], a[2])])
    n = np.cross(q[1] - q[0], q[2] - q[0])
    if np.linalg.norm(n) < 1e-7:
        return []
    if n[0] * out[0] + n[2] * out[1] < 0:
        q, n = q[::-1], -n
    return fan(np.c_[q, np.tile(np.r_[n / np.linalg.norm(n), skin], (4, 1))])


def slopes(s):
    """(How far each triangle faces up, its area.)"""
    n = np.cross(s[:, 1, :3] - s[:, 0, :3], s[:, 2, :3] - s[:, 0, :3])
    size = np.linalg.norm(n, axis=1)
    return n[:, 1] / np.maximum(size, 1e-12), size / 2


def pieces(tris, tol=.01):
    """The connected piece each triangle belongs to."""
    _, inv = np.unique(np.round(tris[:, :, :3].reshape(-1, 3) / tol).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.reshape(-1, 3)
    n = inv.max() + 1
    _, own = connected_components(coo_matrix((np.ones(2 * len(inv)), (np.r_[inv[:, 0], inv[:, 0]], np.r_[inv[:, 1], inv[:, 2]])), (n, n)), directed=False)
    return own[inv[:, 0]]


def bounds(xz):
    """The smallest rectangle around points: (corner, long axis, short axis, length, width)."""
    p, best = xz[ConvexHull(xz).vertices], None
    for a, b in zip(p, np.roll(p, -1, 0)):
        u = (b - a) / np.hypot(*(b - a))
        v = np.array([-u[1], u[0]])
        lo, hi = np.array([(p @ u).min(), (p @ v).min()]), np.array([(p @ u).max(), (p @ v).max()])
        if best is None or np.prod(hi - lo) < best[0]:
            best = np.prod(hi - lo), u, v, lo, hi
    _, u, v, lo, hi = best
    if hi[0] - lo[0] < hi[1] - lo[1]:
        u, v, lo, hi = v, -u, np.array([lo[1], -hi[0]]), np.array([hi[1], -lo[0]])
    return u * lo[0] + v * lo[1], u, v, *(hi - lo)


def prims(city, name):
    """(tile key, glb, primitive) of a mesh's opaque pieces."""
    for key in city.visual():
        g = city.glb(key)
        for n, node in g.nodes():
            for p in g.prims(node) if n == name else ():
                if g.material(p) == 'M_kit':
                    yield key, g, p


def soup(city, name):
    return np.concatenate([g.read(p).soup() for _, g, p in prims(city, name)])


def put(g, prim, rows):
    """Writes a primitive's new triangles; one without any goes."""
    if len(rows):
        return g.write_prim(prim, Mesh.of_soup(rows, g.material(prim) if 'material' in prim else ''))
    g.dirty = True
    for name, node in list(g.nodes()):
        if any(q is prim for q in g.prims(node)):
            g.prims(node)[:] = [q for q in g.prims(node) if q is not prim]
            if not g.prims(node):
                g.drop(lambda n: n == name)


def solids(city, test):
    """Triangles of the collision meshes whose name passes."""
    g = Glb(city.src / 'city_col.glb')
    parts = [g.read(p).soup()[:, :, :3] for n, node in g.nodes() if test(n) for p in g.prims(node)]
    return np.concatenate(parts)


# ---- 1. the closed side roads
def stubs(city, stats):
    """Rebuilds the flat parts of every closed road; one that houses stand on keeps only its barrier and sign. Returns the
    points where a road went, for paving."""
    todo = [(k, g, p, g.read(p).soup()) for k, g, p in prims(city, WORKS) if 'touch' not in p.get('extras', {})]
    if not todo:
        return []
    s = np.concatenate([t[3] for t in todo])
    up, _ = slopes(s)
    uv, mid = s[:, :, 6:8].mean(1), s[:, :, [0, 2]].mean(1)
    asphalt = (up > .9) & (uv[:, 0] < .5) & (uv[:, 1] > .25) & (uv[:, 1] < .5)
    paver = (up > .9) & (uv[:, 0] < .25) & (uv[:, 1] > .625) & (uv[:, 1] < .75)
    near = cKDTree(mid[asphalt])
    _, own = connected_components(near.sparse_distance_matrix(near, 9).tocsr(), directed=False)
    main = Under(level(np.concatenate([soup(city, WALK), soup(city, ROAD)]))[:, :, :3])
    land = [(k, g.read(p).soup()) for k, g, p in prims(city, LAND)]
    ground, roads = Under(level(np.concatenate([t for _, t in land]))[:, :, :3]), Roads(city.city)
    houses = Walls(solids(city, lambda n: n.startswith('COL_bld')))
    stone = next(t for t in soup(city, WALK) if abs(t[0, 4]) < .1)[0, 6:]
    keep, built, bare = np.ones(len(s), bool), defaultdict(list), []
    for i in range(own.max() + 1):
        road = s[asphalt][own == i]
        o, u, v, length, width = bounds(road[:, :, [0, 2]].reshape(-1, 2))
        o, y, half, tone = o + v * width / 2, road[:, :, 1].mean(), width / 2, road[:, :, 8:].mean((0, 1))
        if roads.gap(*(o + u * length), y) < roads.gap(*o, y):  # u leads away from the main road
            o, u, v = o + u * length, -u, -v
        t, l = (mid - o) @ u, (s[:, :, [0, 2]] - o) @ v
        inside = (t > -.3) & (t < length + .3) & (np.abs(l).max(1) < half + WAY + .2)
        kerb = (np.abs(up) < .05) & (np.abs(np.abs(l) - half).max(1) < .05)
        keep &= ~(inside & (asphalt | paver | kerb))
        loose = np.nonzero(inside & keep & (t < 9))[0]
        if len(loose):  # cones that stood where the main road runs
            tree = cKDTree(s[loose][:, :, :3].reshape(-1, 3))
            thing = connected_components(tree.sparse_distance_matrix(tree, .3).tocsr(), directed=False)[1][::3]
            out = [k for k in set(thing.tolist()) if any(len(main(*q)) for q in mid[loose[thing == k]])]
            keep[loose[np.isin(thing, out)]] = False
        grid = [o + u * a + v * b for a in np.arange(1, length, 2) for b in np.arange(1 - half, half, 2)]
        if np.mean([houses(*q, float(h)) for q in grid for h in ground(*q)[:1]]) > .04:
            keep &= ~(inside & ((t < 16) | (t > 18.6)) & (np.abs(t - 12) > .3))  # but for barrier and sign: they are solid
            bare += grid
            stats['closed roads under houses'] += 1
            continue
        line = [(b, pavement_end(main, o + v * b, u)) for b in np.linspace(-half - WAY, half + WAY, 41)]
        for lo, hi, foot in ((-half - WAY, -half, True), (-half, half, False), (half, half + WAY, True)):
            knots = simplify([(lo, float(np.interp(lo, *zip(*line)))), *[q for q in line if lo + .05 < q[0] < hi - .05], (hi, float(np.interp(hi, *zip(*line))))])
            for key, tris in land:
                close = np.abs(tris[:, :, [0, 2]].mean(1) - (o + u * length / 2)).max(1) < length
                for tri in tris[close]:
                    for a, b in zip(knots, knots[1:]):
                        built[key] += lay(tri, o, u, v, a, b, length, half, foot, tone, stone)
        stats['closed roads'] += 1
    at = 0
    for key, g, p, own_ in todo:
        rest = own_[keep[at:at + len(own_)]]
        at += len(own_)
        put(g, p, np.concatenate([rest, np.array(built.pop(key, [])).reshape(-1, 3, 12)]))
        p['extras'] = {'touch': 'roads'}
    assert not any(built.values()), list(built)
    city.resync({WORKS})
    return bare


def pavement_end(main, p, u):
    """How far along u from p the main road's pavement reaches."""
    far = max((a for a in np.arange(-3, 12, .1) if len(main(*(p + u * a)))), default=0.)
    lo, hi = far, far + .1
    for _ in range(7):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if len(main(*(p + u * mid))) else (lo, mid)
    return lo


def simplify(line, tol=.02):
    """Fewer points for a polyline of (l, t), none off by more than tol."""
    (l0, t0), (l1, t1) = line[0], line[-1]
    off = [abs(t - t0 - (t1 - t0) * (l - l0) / (l1 - l0)) for l, t in line]
    k = int(np.argmax(off))
    return simplify(line[:k + 1], tol)[:-1] + simplify(line[k:], tol) if off[k] > tol else [line[0], line[-1]]


def lay(tri, o, u, v, a, b, length, half, foot, tone, stone):
    """The part of a closed road's lane (between the knots a and b of its near end) over one terrain triangle, with its edges."""
    grade = (b[1] - a[1]) / (b[0] - a[0])
    along = lambda p: (p[:, [0, 2]] - o) @ u
    across = lambda p: (p[:, [0, 2]] - o) @ v
    past = lambda p: along(p) - a[1] - grade * (across(p) - a[0])  # m from the near end
    poly = tri
    for d in (lambda p: across(p) - a[0], lambda p: b[0] - across(p), past, lambda p: length - along(p)):
        poly = split(poly, d(poly))[0]
        if poly is None:
            return []
    out = []
    for part, ramp in zip(split(poly, past(poly) - RAMP), (False, True)) if foot else [(poly, False)]:
        if part is None:
            continue
        lift = STREET + (KERB * np.clip(past(part) / RAMP, 0, 1) if foot else 0) + np.zeros(len(part))
        top = part.copy()
        top[:, 1] += lift
        top[:, 8:] = 1 if foot else tone
        for q in wrap(top, flat.PAVING, 2.) if foot else wrap(top, ASPHALT, 4.):
            out += fan(q)
        edges = [(past(part), -u), (length - along(part), u)]
        if foot:
            edges += [(half - np.abs(across(part)), -v * np.sign(a[0] + b[0])), (half + WAY - np.abs(across(part)), v * np.sign(a[0] + b[0]))]
        for d, way in edges:
            for i in range(len(part)):
                j = (i + 1) % len(part)
                if abs(d[i]) < 1e-4 and abs(d[j]) < 1e-4:
                    out += upright(top[i, :3], top[j, :3], (lift[i] + .02, lift[j] + .02), stone, way)
    return out


# ---- 2. stairs before shops
def shop_stairs(city, stats):
    """Takes out every flight that a signed shop looks at, where the terrain under it is gentle enough to walk up. Returns
    where it stood, for paving."""
    g = Glb(city.src / 'city_col.glb')
    col = np.concatenate([g.read(p).soup() for n, node in g.nodes() if n == 'COL_stairs' for p in g.prims(node)])
    own, land = pieces(col), Under(level(soup(city, LAND))[:, :, :3])
    treads = level(soup(city, STAIRS))[:, :, [0, 2]].mean(1)
    works = level(soup(city, WORKS))[:, :, [0, 2]].mean(1)
    signs, gone, left = signed(city.layout['instances'], city.modules), [], set()
    for i in np.nonzero(np.bincount(own) > 20)[0]:
        plan = col[own == i][:, :, [0, 2]].reshape(-1, 2)
        if np.linalg.svd(plan - plan.mean(0), compute_uv=False)[1] < .1:
            continue  # squeezed to a line
        o, u, v, length, width = bounds(plan)
        on = lambda q, more=0., o=o, u=u, v=v, length=length, width=width: (np.abs((q - o) @ u - length / 2) < length / 2 + more) & (np.abs((q - o) @ v - width / 2) < width / 2 + more)
        mine = treads[on(treads, .6)]
        shops = {s[0] for s in signs if len(mine) and before(s, cKDTree(mine))}
        blind = on(works, -1).sum() > 3  # it climbs from a closed road to nowhere
        if not shops and not blind:
            continue
        line = [land(*(o + v * width / 2 + u * a)) for a in (.5, length - .5)]
        if blind or all(map(len, line)) and abs(line[0].max() - line[1].max()) / length <= CLIMB:
            gone.append((on, o + (u * length + v * width) / 2, o, u, v, length, width))
        else:
            left |= shops
    if left:
        print('  shops that keep steps before them, to become homes:', sorted(left))
    stats['shops left with steps'] = len(left)
    if not gone:
        return []
    hit = lambda q, more: np.any([f[0](q, more) for f in gone], axis=0)
    for key in city.visual():
        stats['stair triangles removed'] += thin_out(city.glb(key), STAIRS, lambda q: hit(q, .6))
    city.resync({STAIRS})
    for key in [f'{k}_col' for k, t in city.info.items() if t['hasCol']] + ['../city_col']:  # City.save() writes these too
        thin_out(city.glb(key), 'COL_stairs', lambda q: hit(q, .1), solid=True)
    stats['flights turned into slopes'] = len(gone)

    def ground(rec, name):
        """What stood on the steps comes down to the slope."""
        if 'b' in rec or not prop(rec, name) or not hit(np.array([[rec['p'][0], rec['p'][2]]]), .3)[0]:
            return None
        h = land(rec['p'][0], rec['p'][2])
        return dict(rec, p=[rec['p'][0], round(float(h.max()), 3), rec['p'][2]]) if len(h) and abs(h.max() - rec['p'][1]) > .02 else None
    stats['props brought down'] = city.edit(ground)
    return [o + u * a + v * b for _, _, o, u, v, length, width in gone for a in np.arange(0, length + 1, 2) for b in np.arange(0, width + 1, 2)]


def thin_out(g, name, test, solid=False):
    """Takes the triangles whose middle (x, z) passes out of a mesh; returns how many."""
    n = 0
    for node_name, node in list(g.nodes()):
        for p in list(g.prims(node)) if node_name == name else ():
            m = g.read(p)
            out = test(m.P[m.I].mean(1)[:, [0, 2]].astype(float))
            if not out.any():
                continue
            n += int(out.sum())
            put(g, p, m.soup()[~out])
            if solid and not out.all():  # collision carries positions only
                p['attributes'] = {'POSITION': p['attributes']['POSITION']}
                draco = p['extensions'][next(iter(p['extensions']))]
                draco['attributes'] = {'POSITION': draco['attributes']['POSITION']}
    return n


# ---- 3. the ground's faces, tile by tile
def kerb_lines(roads, q, y):
    """The kerb lines (a point on it, the unit normal into the pavement) that a point lies beyond, on the carriageway."""
    a, d = roads.seg[:, :2], roads.seg[:, 2:4] - roads.seg[:, :2]
    size = np.maximum(np.hypot(*d.T), 1e-9)
    t = ((q - a) * d).sum(1) / size
    n = np.c_[-d[:, 1], d[:, 0]] / size[:, None]
    off = ((q - a) * n).sum(1)
    h = roads.seg[:, 4] + (roads.seg[:, 5] - roads.seg[:, 4]) * np.clip(t / size, 0, 1)
    for i in np.nonzero((t > -1) & (t < size + 1) & (np.abs(off) < roads.seg[:, 6] - .06) & (np.abs(h - y) < 3))[0]:
        s = 1 if off[i] >= 0 else -1
        yield a[i] + n[i] * s * roads.seg[i, 6], n[i] * s


def spills(road, ground, tile, size):
    """Where ground lies over a carriageway: [(m2, x, z, cells)], and the height of that ground per cell."""
    n, x0, z0 = int(size / GRID), tile[0] * size, tile[1] * size
    low, top = (raster(level(t[:, :, :3], .5), x0, z0, n, GRID) for t in (road, ground))
    over = (low > -1e8) & (top > low - .005) & (top < low + 1)
    height = lambda q: top[int((q[1] - z0) / GRID), int((q[0] - x0) / GRID)]
    return [h for h in spots(ndimage.binary_opening(over, np.ones((3, 3))), x0, z0, GRID) if h[0] >= OVER], height


def corners(ref, road, roads, tile, size, stats):
    """Pavement strips meet at a corner by running on past each other: takes what lies on the carriageway off along the
    kerb lines and sets a kerb there."""
    if 'kerbs' in ref[0].get('extras', {}):  # cut by an earlier run
        return False
    s = ref[1]
    found, height = spills(road, s, tile, size)
    if not found:
        return False
    ref[0]['extras'] = {**ref[0].get('extras', {}), 'kerbs': 'cut'}
    bad = np.concatenate([h[3] for h in found])
    near, lines = cKDTree(bad), {}
    for q in bad:
        for p, n in kerb_lines(roads, q, height(q)):
            lines.setdefault((round(math.atan2(n[1], n[0]), 2), round(float(p @ n), 1)), (p, n))
    mid = s[:, :, [0, 2]].mean(1)
    work = near.query(mid)[0] < 4
    beyond = lambda poly, p, n: (poly[:, [0, 2]] - p) @ n  # >= 0: on the pavement's side
    parts = [t for t in s[work]]
    for p, n in lines.values():
        parts = [q for part in parts for q in split_any(part, beyond(part, p, n))]
    off = lambda q: near.query(q[:, [0, 2]].mean(0))[0] < .3 and roads.gap(*q[:, [0, 2]].mean(0), q[:, 1].mean()) < -.03
    gone = [off(q) for q in parts]
    stay, lost = [q for q, g in zip(parts, gone) if not g], [q for q, g in zip(parts, gone) if g]
    stone = next(t for t in s if abs(t[0, 4]) < .1)[0, 6:]
    lid = next(t for t in s if t[0, 4] > .7 and not paved(t))[0, 6:]
    for p, n in lines.values():
        way = np.array([-n[1], n[0]])
        rims = []
        for side, some in ((1, stay), (-1, lost)):  # where the two part along this line
            edge = [q[np.abs(beyond(q, p, n)) < 2e-3] for q in some if abs(q[0, 4]) > .5 and (beyond(q, p, n) * side).max() > .01]
            edge = [e for e in edge if len(e) > 1]
            rims.append(np.concatenate(edge) if edge else np.empty((0, 12)))
        if not (len(rims[0]) and len(rims[1])):
            continue
        at = [(r[:, [0, 2]] - p) @ way for r in rims]
        lo, hi = max(at[0].min(), at[1].min()), min(at[0].max(), at[1].max())
        if hi - lo < .1:
            continue
        order = np.argsort(at[0])
        ends = [np.array([*(p + way * t), np.interp(t, at[0][order], rims[0][order, 1])])[[0, 2, 1]] for t in (lo, hi)]
        inner = [e + [n[0] * STRIP, 0, n[1] * STRIP] for e in ends]
        # The strip along the new kerb: out with the paving there, in with one clean piece of stone.
        rest = []
        for q in stay:
            u = (q[:, [0, 2]] - p) @ way
            if abs(q[0, 4]) < .5 or beyond(q, p, n).max() < 1e-3 or beyond(q, p, n).min() > STRIP or u.max() < lo or u.min() > hi:
                rest.append(q)
                continue
            for cut in (lambda r: beyond(r, p, n) - STRIP, lambda r: lo - (r[:, [0, 2]] - p) @ way, lambda r: (r[:, [0, 2]] - p) @ way - hi, lambda r: -beyond(r, p, n)):
                out, q = split(q, cut(q))
                if out is not None:
                    rest.append(out)
                if q is None:
                    break
        stay = rest + fan(np.c_[[ends[0], ends[1], inner[1], inner[0]], np.tile(np.r_[0, 1, 0, lid], (4, 1))])
        if np.cross(stay[-1][1, :3] - stay[-1][0, :3], stay[-1][2, :3] - stay[-1][0, :3])[1] < 0:
            stay[-2:] = [t[::-1] for t in stay[-2:]]
        stay += upright(*ends, (KERB + .05,) * 2, stone, -n)
        stats['kerbs set'] += 1
    ref[1] = np.concatenate([s[~work], *[np.array(fan(q)) for q in stay]])
    ref[4] = np.ones(len(ref[1]), bool)
    stats['pavement ends cut back'] += len(found)
    return True


def paved(tri):
    uv = tri[:, 6:8].mean(0)
    return uv[0] < .25 and .625 < uv[1] < .75


def split_any(part, d):
    """split() for upright faces too: their area in plan is nil."""
    if (d >= -1e-4).all() or (d <= 1e-4).all():
        return [part]
    out = ([], [])
    for i in range(len(part)):
        j = (i + 1) % len(part)
        out[int(d[i] < 0)].append(part[i])
        if (d[i] >= 0) != (d[j] >= 0):
            m = part[i] + (part[j] - part[i]) * (d[i] / (d[i] - d[j]))
            out[0].append(m)
            out[1].append(m)
    return [np.array(p) for p in out if len(p) > 2]


def close(T, reach, some):
    """Pairs (lower, upper, shared polygon, gaps at its corners) of up-facing triangles at most reach apart where they overlap."""
    held, flat.COVER = flat.COVER, reach
    found = flat.pairs(T[:, :, :3], np.ones(len(T), bool), some)
    flat.COVER = held
    for i, j in found:
        shared = flat.common(T[i][:, :3], T[j][:, :3])
        if shared is None or 2 * flat.area(shared) < flat.WIDTH * np.hypot(*(np.roll(shared, -1, 0) - shared)[:, [0, 2]].T).sum():
            continue
        gap = np.array([flat.height(T[j][:, :3], x, z) - flat.height(T[i][:, :3], x, z) for x, _, z in shared])
        yield (int(i), int(j), shared, gap) if gap.mean() > 0 else (int(j), int(i), shared, -gap)


def lift(ref, stats):
    """Paint, patches, manhole covers and thin slabs lay 2 to 14 mm over what is under them: lifts each clear of it."""
    s = ref[1]
    up, size = slopes(s)
    own = pieces(s, .004)
    slab = np.ones(own.max() + 1, bool)
    slab[own[(up < .7) & (size > 1e-5)]] = False  # a piece with side faces stays
    at = np.nonzero((up > .7) & (size > 2e-4))[0]
    gaps = {}
    for i, j, shared, gap in close(s[at], .06, np.ones(len(at), bool)):
        a, b = own[at[i]], own[at[j]]
        if a != b and not flat.alike(s[at[i]], s[at[j]], shared):
            gaps.setdefault((min(a, b), max(a, b)), []).append((flat.area(shared), gap if a < b else -gap))
    rows = []
    for (a, b), g in gaps.items():
        low, high = min(x.min() for _, x in g), max(x.max() for _, x in g)
        if sum(m * x.mean() for m, x in g) < 0:
            a, b, low, high = b, a, -high, -low
        if low < .06 and high - low < .03:
            rows.append((a, b, low))
    move = np.zeros(len(slab))
    for _ in range(8):
        still = True
        for a, b, low in rows:
            need = NEAR - low - move[b] + move[a]
            if need > 1e-5 and slab[b] and move[b] + need < .05:
                move[b] += math.ceil(need / .002) * .002
                still = False
        if still:
            break
    moved = move[own] > 0
    s[moved, :, 1] += move[own][moved][:, None]
    stats['thin layers lifted'] += int((move > 0).sum())
    return moved.any()


def trim(refs, stats):
    """One round over all meshes of a tile: of two faces less than 15 mm apart the lower loses what the upper covers, its new
    edge rising to the upper one. Returns the refs changed."""
    soups, owner, local, new = [], [], [], []
    for o, (_, s, _, _, fresh, *_) in enumerate(refs):
        up, size = slopes(s)
        at = np.nonzero((up > .7) & (size > 2e-4))[0]
        soups.append(s[at])
        owner += [o] * len(at)
        local += at.tolist()
        new.append(fresh[at])
    T = np.concatenate(soups)
    over = defaultdict(list)
    for i, j, shared, gap in close(T, NEAR, np.concatenate(new)):
        if np.abs(gap).max() < NEAR - .0004 and not flat.alike(T[i], T[j], shared):
            if refs[owner[j]][2] and not refs[owner[i]][2]:  # a landmark's own face stays whole
                i, j = j, i
            if i not in {w for w in over.get(j, ())}:
                over[i].append(j)
    edits = defaultdict(dict)
    for f, winners in over.items():
        parts = [T[f]]
        for w in winners:
            tri, left = T[w][:, [0, 2]], []
            for p in parts:
                cut = flat.subtract(p, tri)
                if cut is None:
                    left.append(p)
                    continue
                for q in cut:
                    for k in range(len(q)):
                        old = (np.abs(p[:, :3] - q[k, :3]).max(1) < 1e-6).any()
                        if not old:
                            q[k, 1] = flat.height(T[w][:, :3], q[k, 0], q[k, 2]) - .0005
                    left.append(q)
            parts = left
        edits[owner[f]][local[f]] = parts
    for o, r in enumerate(refs):
        if o not in edits:
            r[4][:] = False
            continue
        keep = np.ones(len(r[1]), bool)
        keep[list(edits[o])] = False
        cut = [t for f in sorted(edits[o]) for q in edits[o][f] if flat.area(q) > 1e-5 for t in fan(q) if flat.area(t) > 1e-6]
        stats['faces trimmed'] += int((~keep).sum())
        r[1] = np.concatenate([r[1][keep], np.array(cut).reshape(-1, 3, 12)])
        r[4] = np.r_[np.zeros(keep.sum(), bool), np.ones(len(cut), bool)]
    return set(edits)


def glazed(glb):
    """Triangles of the meshes in a material of their own (landmarks, water): they close the ground too."""
    parts = [glb.read(p).soup()[:, :, :3] for _, node in glb.nodes() for p in glb.prims(node) if glb.material(p) not in ('M_kit', 'M_kit2')]
    return np.concatenate(parts) if parts else np.empty((0, 3, 3))


def holes(refs, others, tile, size):
    """Spots at the streets where one looks through the ground: [(m2, x, z, cells)]."""
    n = int(size / GRID)
    x0, z0 = tile[0] * size, tile[1] * size
    everything = np.concatenate([others, *[r[1][:, :, :3] for r in refs]])
    up, area_ = slopes(everything)
    street = [r[1][:, :, :3] for r in refs if r[3] in (ROAD, WALK)]
    if not street:
        return []
    near = ndimage.distance_transform_edt(raster(np.concatenate(street), x0, z0, n, GRID) < -1e8) * GRID < 3.6
    open_ = near & (raster(everything[(np.abs(up) > .02) & (area_ > 1e-6)], x0, z0, n, GRID) < -1e8)
    open_[[0, -1]] = open_[:, [0, -1]] = False  # the neighbour's faces are not here
    return [h for h in spots(ndimage.binary_opening(open_, np.ones((2, 2))), x0, z0, GRID) if h[0] >= HOLE]


def job(args):
    key, glb, tile, size, city = args
    stats, roads, names = Counter(), Roads(city), set()
    for again in range(6):  # what is written snaps to a 2 mm grid, so look at it once more
        refs, edited = flat.load(glb), set()
        street = [r[1] for r in refs if r[3] == ROAD]
        if street and not again:
            road = np.concatenate(street)
            edited |= {o for o, r in enumerate(refs) if r[3] == WALK and corners(r, road, roads, tile, size, stats)}
        edited |= {o for o, r in enumerate(refs) if r[3] not in (LAND, WALK, WORKS, 'city_courtyards') and len(r[1]) and lift(r, stats)}
        for step in (trim, flat.fix):  # the coplanar pass's own step as well: its next run must find nothing in the new edges
            for r in refs:
                r[4] = np.ones(len(r[1]), bool)
            for _ in range(ROUNDS):
                now = step(refs, stats)
                edited |= now
                if not now:
                    break
        for o in edited:
            put(glb, *refs[o][:2])
        names |= {refs[o][3] for o in edited}
        if not edited:
            break
    return key, glb if names else None, stats, names, holes(refs, glazed(glb), tile, size)


def ground(city, stats):
    keys, edited, gaps = sorted(city.visual(), key=lambda k: -city.info[k]['tris']), set(), []
    with Pool(CORES) as pool:
        for key, glb, n, names, found in pool.imap_unordered(job, [(k, city.glb(k), (city.info[k]['ix'], city.info[k]['iz']), city.size, city.city) for k in keys]):
            stats.update(n)
            gaps += [(key, *h) for h in found]
            if glb:
                city.glbs[key] = glb
                edited |= names
    city.resync({n for n in edited if not n.startswith('touch_')})
    fill(city, sorted(gaps, key=lambda h: h[:4]), stats)


def fill(city, gaps, stats):
    """A piece of paving under every hole, a little below the lowest ground around it."""
    if not gaps:
        return
    around = Under(np.concatenate([level(soup(city, n))[:, :, :3] for n in (WALK, ROAD, LAND, 'city_courtyards')]))
    out = defaultdict(list)
    for key, m2, x, z, cells in gaps:
        ring = [q + d for q in cells[::1 + len(cells) // 40] for d in np.array([(.35, 0), (-.35, 0), (0, .35), (0, -.35)])]
        near = [h for q in ring for h in around(*q)]
        if not near:
            continue
        y = np.median(near)
        low = min([h for h in near if abs(h - y) < .5], default=y) - .02
        c = np.concatenate([cells + d for d in ((-.2, -.2), (-.2, .2), (.2, -.2), (.2, .2))])
        hull = c[ConvexHull(c).vertices]
        poly = np.array([(q[0], low, q[1], 0, 1, 0, 0, 0, 1, 1, 1, 1) for q in hull])
        for q in wrap(poly, flat.PAVING, 2.):
            for t in fan(q):
                out[key].append(t if np.cross(t[1, :3] - t[0, :3], t[2, :3] - t[0, :3])[1] > 0 else t[::-1])
        stats['holes closed'] += 1
    city.add_mesh('fill', {k: [Mesh.of_soup(np.array(t), 'M_kit')] for k, t in out.items()})


# ---- 4. what stands on it
def props(city, walls, stats):
    """Moves every prop that breaks a rule to a sound spot close by, or takes it out; a lamp keeps to the kerb."""
    road, stub = (Under(level(soup(city, n))[:, :, :3]) for n in (ROAD, WORKS))
    street = Standing(city.layout['instances'], city.modules, city.city, walls, road, stub)
    wrong = [i for i in range(street.count) if street.fault(street.all[i], i)]
    ground = Under(np.concatenate([level(soup(city, n))[:, :, :3] for n in (WALK, LAND, 'city_courtyards')]))
    changes = {}
    for i in sorted(wrong, key=lambda i: (-street.all[i].kind.rank, i)):
        p = street.all[i]
        why = street.fault(p, i)
        if not why:
            continue  # what it stood in has moved
        street.alive[i] = False
        stats[why] += 1
        new = spot(city, street, ground, p) if not ('b' in p.rec or why == 'in a wall' and p.kind.prefix == 'K_tree') else None
        assert new or p.kind.prefix != LAMP, ('no kerb for a lamp', p.rec)
        stats['moved' if new else 'removed'] += 1
        changes[city.ident(p.rec)] = new.rec if new else False
        if new:
            street.all[i], street.alive[i] = new, True
            street.moved.append(i)
    if changes:
        city.edit(lambda rec, name: changes.get(city.ident(rec)))


def spot(city, street, ground, p):
    """The nearest place where a prop is no fault: on the ground beside the streets, in the same tile."""
    x, y, z = p.rec['p']
    lamp = p.kind.prefix == LAMP
    for r in np.arange(.25, 8.1 if lamp else 2.6, .25):
        for a in np.arange(16) * math.pi / 8:
            q = x + math.cos(a) * r, z + math.sin(a) * r
            h = ground.at(*q, y)
            if h is None or city.key(*q) != city.key(x, z):
                continue
            gap = street.roads.gap(*q, h)
            if gap < .3 or lamp and gap > .8:
                continue
            new = prop(dict(p.rec, p=[round(q[0], 3), round(h, 3), round(q[1], 3)]), p.name)
            if min(street.roads.gap(*c, h) for c in new.quad) > .05 and street.fault(new) is None:
                return new


def run(city, stats):
    walls = Walls(solids(city, lambda n: n.startswith(('COL_bld', 'COL_landmarks'))))
    bare = [*stubs(city, stats), *shop_stairs(city, stats)]
    if bare:
        touch_stairs.yards(city, cKDTree(np.array(bare)), stats)
    ground(city, stats)
    props(city, walls, stats)
