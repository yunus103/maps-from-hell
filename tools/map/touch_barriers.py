"""Touch-up pass: collision follows what is drawn, so that nothing stops a car that the player cannot see.

The blocks' solid cores reached up to the pavement's edge line and stuck out in front of the houses at most street corners:
they draw back behind the fronts, except where the ground or a garden wall needs them. The green strips of Barbaros are
as high as they are drawn, a bump instead of a metre-high wall. A few single pieces are listed in PIECES and STRAY.
Check: node tools/runSim.mjs walls. On its own: python tools/map/touch_barriers.py (in place, safe to run again).
"""
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import shapely
from scipy import ndimage
from shapely.geometry import Polygon, box

sys.path.insert(0, str(Path(__file__).parent))
from street_rules import Under, level, raster  # noqa: E402
from touch_lib import ROOT, City, Mesh  # noqa: E402

CORES = 'COL_block_cores'
BACK = 3.  # m the cores draw back
GRID = .25
HOUSE = 8.  # m from a house on which they do; in front of a park or the stadium nothing would be gained
STRIP = 'COL_landmarks'
STRIP_OVER = (.7, 1.6)  # m a strip's box stood over its grass

# Placements the hand-built street hides but draws nothing in place of: (module, x, z).
STRAY = [('P_prop_bin', -1212.9, 739.8), ('P_prop_tup', -1173.7, 634.5), ('P_prop_tup', -1188.2, 645.8), ('P_prop_pot_e', -1216.4, 703.3)]
STRAY_NEAR = 1.5
# Corners of single pieces that move to where the drawn piece ends: node, from (x, z), to (x, z).
PIECES = [
    ('COL_bld_sahil', (-1043.257, 872.639), (-1043.21, 874.0)),  # Karaköy: a house's drawn end had nothing behind it
    ('COL_bld_sahil', (-1046.159, 871.853), (-1046.82, 872.99)),
    ('COL_road', (-362.49, 28.42), (-361.4, 28.3)),  # the hairpin's upper road reached through its wall, over the lower one
    ('COL_road', (-361.12, 31.26), (-359.3, 31.5)),
]
# Drawn walls without collision: tile, foot, top, corners (x, z).
ADDED = [('COL_landmarks_galata_teras', 20.85, 23.75, [(-1034.64, 695.45), (-1034.34, 695.45), (-1034.12, 699.75), (-1034.42, 699.75)])]
# Railings that close a gap a car fell through: height, from (x, z), to (x, z). Both on the turning loop of Galata Bridge,
# between the bridge's own railing and the loop's concrete edge, where the pavement ends short of either.
RAILS = [(3.15, (-1133.4, 1023.4), (-1136.1, 1031.9)), (3.15, (-1105.0, 1037.6), (-1111.0, 1045.6))]
RAIL, RAIL_LONG = 'K_quay_rail_4', 4.
# Collision with nothing drawn: node, a point inside each box.
GONE = [
    ('COL_landmarks_stadium_corner', [(-361.42, 29.70), (-360.57, 31.08)]),
    ('COL_bld_mahalle', [(256.6, -247.2), (255.5, -246.9), (160.9, -126.9), (160.75, -128.2)]),  # houses that went, left over where a tile's border cut them
]


def soups(g, name):
    return [(p, g.read(p).soup()) for n, node in list(g.nodes()) if n == name for p in list(g.prims(node))]


def bare(prim):
    """Collision carries positions only."""
    prim['attributes'] = {'POSITION': prim['attributes']['POSITION']}
    draco = next(iter(prim['extensions'].values()))
    draco['attributes'] = {'POSITION': draco['attributes']['POSITION']}


def write(g, prim, rows, **extras):
    if not len(rows):
        name = next(n for n, node in g.nodes() if any(q is prim for q in g.prims(node)))
        return g.drop(lambda n: n == name)
    g.write_prim(prim, Mesh.of_soup(rows, ''))
    bare(prim)
    if extras:
        prim['extras'] = {**prim.get('extras', {}), **extras}


def corners(points):
    """Triangle rows (t, 3, 12) of bare positions (t, 3, 3)."""
    out = np.zeros((len(points), 3, 12))
    out[:, :, :3] = points
    return out


def prism(poly, foot, top, open_at=()):
    """A block from foot to top, open below, where nothing gets; edges that lie on a line x or z = one of open_at (a tile's border) get no wall."""
    tris = []
    for t in shapely.constrained_delaunay_triangles(poly).geoms:
        a, b, c = [(x, z) for x, z in t.exterior.coords[:3]]
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0:  # up in y-up space: clockwise in (x, z)
            b, c = c, b
        tris.append([(x, top, z) for x, z in (a, b, c)])
    for ring in (poly.exterior, *poly.interiors):
        line = list(ring.coords)
        if (ring is poly.exterior) != ring.is_ccw:
            line.reverse()
        for (ax, az), (bx, bz) in zip(line, line[1:]):
            if any((abs(ax - v) < 1e-6 and abs(bx - v) < 1e-6) or (abs(az - v) < 1e-6 and abs(bz - v) < 1e-6) for v in open_at):
                continue
            tris += [[(ax, foot, az), (ax, top, az), (bx, top, bz)], [(ax, foot, az), (bx, top, bz), (bx, foot, bz)]]
    return np.array(tris)


def polygons(shape):
    parts = shape.geoms if hasattr(shape, 'geoms') else [shape]
    return [p for p in parts if isinstance(p, Polygon) and p.area > .2]


def blocks(tris):
    """The cores as (outline, foot, top)."""
    n = np.cross(tris[:, 1, :3] - tris[:, 0, :3], tris[:, 2, :3] - tris[:, 0, :3])
    lids = tris[n[:, 1] > .9 * np.linalg.norm(n, axis=1)][:, :, :3]
    feet = tris[n[:, 1] < -.9 * np.linalg.norm(n, axis=1)][:, :, :3]
    out = []
    for top in np.unique(lids[:, :, 1].round(2)):
        own = lids[np.abs(lids[:, 0, 1] - top) < .02]
        whole = shapely.union_all([Polygon(t[:, [0, 2]]).buffer(.01, join_style='mitre') for t in own]).buffer(-.01, join_style='mitre')
        for p in polygons(whole):
            under = [f[0, 1] for f in feet if p.contains(shapely.Point(f[:, [0, 2]].mean(0)))]
            out.append((p, min(under), float(top)))
    return out


def standing(tris, floor, x0, z0):
    """The cells in which something drawn stands at a bumper's height over the floor, thin walls included."""
    out = np.zeros(floor.shape, bool)
    parts = np.ceil(np.linalg.norm(tris - np.roll(tris, 1, 1), axis=2).max(1) / (GRID * .7)).astype(int).clip(1, 400)
    for k in np.unique(parts):
        i, j = np.nonzero(np.add.outer(np.arange(k + 1), np.arange(k + 1)) <= k)
        for t in np.array_split(tris[parts == k], (parts == k).sum() * len(i) // 2_000_000 + 1):
            p = np.einsum('kc,tcd->tkd', np.stack([i, j, k - i - j], 1) / k, t).reshape(-1, 3)
            u, v = (np.floor((p[:, a] - o) / GRID).astype(int) for a, o in ((0, x0), (2, z0)))
            ok = (u >= 0) & (v >= 0) & (u < len(floor)) & (v < len(floor))
            u, v, y = u[ok], v[ok], p[ok, 1]
            hit = (y > floor[v, u] + .4) & (y < floor[v, u] + 1.2)
            out[v[hit], u[hit]] = True
    return out


def drawn_back(poly, ground, seen, hard, houses):
    """The outline BACK m further in, but as it was wherever the strip in front has no ground a car can stand on at the
    pavement's height, or something drawn there needs it as its collision, or no house is near."""
    x0, z0, x1, z1 = poly.bounds
    x0, z0, n = x0 - 2, z0 - 2, int((max(x1 - x0, z1 - z0) + 4) / GRID) + 1
    near = lambda t: t[(t[:, :, 0].max(1) > x0) & (t[:, :, 0].min(1) < x0 + n * GRID) & (t[:, :, 2].max(1) > z0) & (t[:, :, 2].min(1) < z0 + n * GRID)]
    floor, picture, roof = (raster(near(t), x0, z0, n, GRID) for t in (ground, seen, houses))
    gx, gz = np.meshgrid(x0 + (np.arange(n) + .5) * GRID, z0 + (np.arange(n) + .5) * GRID)
    within = shapely.contains_xy(poly, gx, gz)
    street = ndimage.distance_transform_edt(within | (floor < -1e8), return_distances=False, return_indices=True)
    height = floor[street[0], street[1]]
    bad = (np.abs(floor - height) > 1.) | (np.abs(picture - floor) > .3) | (ndimage.distance_transform_edt(roof < -1e8) * GRID > HOUSE)
    inner = poly.buffer(-BACK, join_style='mitre')
    strip = within & ~shapely.contains_xy(inner, gx, gz)
    strip &= ndimage.binary_opening(strip & bad, np.ones((2, 2))) | standing(near(hard)[:, :, :3], floor, x0, z0)
    keep = shapely.union_all([box(gx[j, i] - GRID, gz[j, i] - GRID, gx[j, i] + GRID, gz[j, i] + GRID) for j, i in zip(*np.nonzero(strip))])
    return shapely.make_valid(shapely.union_all([inner, keep.intersection(poly)]).buffer(.3, join_style='mitre').buffer(-.3, join_style='mitre').simplify(.45).intersection(poly))


def pull_cores(city, whole, tiles, stats):
    prim, rows = soups(whole, CORES)[0]
    if 'back' in prim.get('extras', {}):
        return
    col = {n: np.concatenate([whole.read(p).soup() for p in whole.prims(node)]) for n, node in whole.nodes()}
    ground = np.concatenate([level(col[n]) for n in ('COL_sidewalk', 'COL_land', 'COL_road')])
    drawn = [(n, city.glb(k).read(p).soup()) for k in city.visual() for n, node in city.glb(k).nodes() for p in city.glb(k).prims(node)]
    flat = np.concatenate([level(t) for n, t in drawn if n.startswith(('city_courtyards', 'city_sidewalk', 'city_land', 'lm'))])
    houses = np.concatenate([level(t) for n, t in col.items() if n.startswith('COL_bld')])
    under = Under(ground[:, :, :3])
    seen = flat[[under.at(x, z, y, .3) is not None for x, y, z in flat[:, :, :3].mean(1)]]
    hard = np.concatenate([t for n, t in drawn if n.startswith(('city_courtyards', 'lm'))])
    new = []
    for poly, foot, top in blocks(rows):
        shape = drawn_back(poly, ground, seen, hard, houses)
        stats['core m2 before'] += round(poly.area)
        stats['core m2'] += round(shape.area)
        new += [(p, foot, top) for p in polygons(shape)]
    write(whole, prim, corners(np.concatenate([prism(*b) for b in new])), back=BACK)
    for k, g in tiles.items():
        for prim, _ in soups(g, CORES):
            ix, iz, size = city.info[k]['ix'], city.info[k]['iz'], city.size
            x0, z0, x1, z1 = ix * size, iz * size, (ix + 1) * size, (iz + 1) * size
            cut = [(q, foot, top) for p, foot, top in new for q in polygons(p.intersection(box(x0, z0, x1, z1)))]
            write(g, prim, corners(np.concatenate([prism(*b, open_at=(x0, z0, x1, z1)) for b in cut])) if cut else [], back=BACK)


def pieces(rows):
    """The mesh's corners (n, 3), which of them each triangle has (t, 3), and the piece each corner belongs to (n)."""
    points, at = np.unique(rows[:, :, :3].reshape(-1, 3).round(3), axis=0, return_inverse=True)
    faces, piece = at.reshape(-1, 3), np.arange(len(points))
    while True:
        new = piece.copy()
        np.minimum.at(new, faces.ravel(), np.repeat(piece[faces].min(1), 3))
        if (new == piece).all():
            return points, faces, piece
        piece = new


def lower_strips(city, files, stats):
    """The boxes over the green strips of divided roads come down to the grass, following its slope."""
    grass = Under(np.concatenate([level(t) for k in city.visual() for _, t in soups(city.glb(k), 'city_road')])[:, :, :3])
    middle, reach = sum(STRIP_OVER) / 2, (STRIP_OVER[1] - STRIP_OVER[0]) / 2
    for g in files:
        for prim, rows in soups(g, STRIP):
            points, faces, piece = pieces(rows)
            moved = points.copy()
            for i in np.unique(piece):
                own = np.nonzero(piece == i)[0]
                lid, mid = own[points[own, 1] > points[own, 1].max() - .02], points[own].mean(0)
                over = [grass.at(*(v + (mid - v) * .05)[[0, 2]], v[1] - middle, reach) for v in points[lid]]
                if None not in over:
                    moved[lid, 1] = over
                    stats['strip boxes lowered'] += 1
            if (moved != points).any():
                rows[:, :, :3] = moved[faces]
                write(g, prim, rows)


def fit_pieces(files, stats):
    for g in files:
        for name in {n for n, *_ in PIECES}:
            for prim, rows in soups(g, name):
                old = rows.copy()
                for _, a, b in [p for p in PIECES if p[0] == name]:
                    hit = np.hypot(old[:, :, 0] - a[0], old[:, :, 2] - a[1]) < .05
                    rows[hit, 0], rows[hit, 2] = b
                if (rows != old).any():
                    write(g, prim, rows)
                    stats['pieces fitted'] += 1
        for name, spots in GONE:
            for prim, rows in soups(g, name):
                points, faces, piece = pieces(rows)
                gone = [i for i in np.unique(piece) if any(shapely.MultiPoint(points[piece == i][:, [0, 2]]).convex_hull.contains(shapely.Point(p)) for p in spots)]
                out = np.isin(piece[faces[:, 0]], gone)
                if out.any():
                    write(g, prim, rows[~out])
                    stats['pieces gone'] += len(gone)


def close_gaps(city, stats):
    at = [(y, *(np.array(a) + (np.array(b) - a) * k / 2), math.atan2(a[1] - b[1], b[0] - a[0]), math.dist(a, b) / 2 / RAIL_LONG)
          for y, a, b in RAILS for k in (0, 1)]
    spots = {(round(float(x), 3), round(float(z), 3)) for _, x, z, *_ in at}
    there = city.edit(lambda rec, name: False if name == RAIL and (rec['p'][0], rec['p'][2]) in spots else None)
    for y, x, z, yaw, scale in at:
        city.place(RAIL, (x, y, z), yaw, scale=(scale, 1, 1))
    stats['railings added'] = len(at) - there


def run(city, stats):
    whole = city.glb('../city_col')  # City.save() writes these too
    tiles = {k: city.glb(f'{k}_col') for k, t in city.info.items() if t['hasCol']}
    files = [whole, *tiles.values()]
    lower_strips(city, files, stats)
    pull_cores(city, whole, tiles, stats)
    fit_pieces(files, stats)
    close_gaps(city, stats)
    for name, foot, top, line in ADDED:
        for g in (whole, tiles[city.key(*np.mean(line, 0))]):
            g.drop(lambda n: n == name)
            g.add_node(name, [Mesh.of_soup(corners(prism(Polygon(line), foot, top)), '')])
            prim = g.prims(next(node for n, node in g.nodes() if n == name))[0]
            prim.pop('material')
            bare(prim)

    def stray(rec, name):
        return False if any(name.startswith(n) and np.hypot(rec['p'][0] - x, rec['p'][2] - z) < STRAY_NEAR for n, x, z in STRAY) else None
    stats['posts of hidden props gone'] = city.edit(stray)


if __name__ == '__main__':
    city, stats = City(ROOT / 'public/map/besiktas'), Counter()
    run(city, stats)
    print(dict(stats))
    city.save(Path(sys.argv[1]) if len(sys.argv) > 1 else city.src)
