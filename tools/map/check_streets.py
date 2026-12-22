"""Sweeps the shipped map for faults of its streets and prints the count per class; exits 1 if any is left.

python tools/map/check_streets.py [map folder] [-v]    -v lists every fault

  street under ground   pavement, land or a closed road lies over a carriageway (m2 and spots)
  hole                  one looks through the ground beside a street
  coplanar ground       two upward faces that look different less than 15 mm apart
  prop ...              a standing thing (street plates and signs of the game included) on a street, in a wall, in another
                        thing or before a door; a house's own pots and cats at its door are not counted
  shop behind steps     a signed shop with stairs within 5 m of its front
  shop out of reach     no way on foot from a pavement to the shop's front (collision, steps of at most .3 m)
"""
import argparse
import sys
import time
from collections import Counter, defaultdict
from multiprocessing import Pool

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import touch_coplanar as flat
from street_rules import Standing, Under, Walls, before, level, raster, signed, spots
from touch_lib import ROOT, City, Glb
from touch_roads import GRID, HOLE, LAND, ROAD, STAIRS, WALK, WORKS, close, glazed, slopes, soup, spills

APART = .015  # m, the least gap of parallel faces
CORES = 12
PACE, STEP = .5, .3  # m, the walker's grid and the highest step he takes


def tile(args):
    """The ground faults of one tile: [(class, m2, x, z, note)]."""
    key, glb, ix, iz, size = args
    refs, out = flat.load(glb), []
    n, x0, z0 = int(size / GRID), ix * size, iz * size
    of = lambda *names: [r[1][:, :, :3] for r in refs if r[3] in names]
    top = lambda parts: raster(np.concatenate(parts), x0, z0, n, GRID) if parts else np.full((n, n), -1e9)
    if of(ROAD):
        road = top(of(ROAD))
        for name in (WALK, LAND, 'city_courtyards', WORKS):
            for part in of(name):
                out += [('street under ground', *h[:3], name) for h in spills(np.concatenate(of(ROAD)), part, (ix, iz), size)[0]]
        near = ndimage.distance_transform_edt(np.maximum(road, top(of(WALK))) < -1e8) * GRID < 3.6
        gap = near & (top([level(t, .02) for t in (glazed(glb), *[r[1][:, :, :3] for r in refs])]) < -1e8)
        gap[[0, -1]] = gap[:, [0, -1]] = False  # the neighbour's faces are not here
        out += [('hole', m, x, z, '') for m, x, z, _ in spots(ndimage.binary_opening(gap, np.ones((2, 2))), x0, z0, GRID) if m >= HOLE]
    faces, names = [], []
    for r in refs:
        up, area = slopes(r[1])
        faces.append(r[1][(up > .7) & (area > 2e-4)])
        names += [r[3]] * len(faces[-1])
    faces = np.concatenate(faces)
    for i, j, shared, gap in close(faces, APART, np.ones(len(faces), bool)):
        if np.abs(gap).max() < APART - .0005 and not flat.alike(faces[i], faces[j], shared):
            x, _, z = shared[:, :3].mean(0)
            out.append(('coplanar ground', flat.area(shared), x, z, ' - '.join(sorted((names[i], names[j])))))
    return out


def reach(solid, floor, walk, shops):
    """The shops that a walker can't get to from any pavement."""
    x0, z0 = floor[:, :, 0].min() - 1, floor[:, :, 2].min() - 1
    n = int(max(floor[:, :, 0].max() - x0, floor[:, :, 2].max() - z0) / PACE) + 3
    y = raster(floor, x0, z0, n, PACE)
    roof, foot = raster(solid, x0, z0, n, PACE), -raster(solid * [1, -1, 1], x0, z0, n, PACE)
    free = (y > -1e8) & ~((roof > y + STEP) & (foot < y + 1.5))
    at, rows = np.where(free, np.arange(n * n).reshape(n, n), -1), []
    for a, b, ya, yb in ((at[1:], at[:-1], y[1:], y[:-1]), (at[:, 1:], at[:, :-1], y[:, 1:], y[:, :-1])):
        ok = (a >= 0) & (b >= 0) & (np.abs(ya - yb) <= STEP)
        rows.append(np.stack([a[ok], b[ok]]))
    a, b = np.concatenate(rows, 1)
    _, own = connected_components(coo_matrix((np.ones(len(a), bool), (a, b)), (n * n, n * n)), directed=False)
    own = own.reshape(n, n)
    paved = free & (raster(walk, x0, z0, n, PACE) > y - .05) & (y > -1e8)
    good = np.bincount(own[paved], minlength=own.max() + 1) > 400  # 100 m2 of pavement: the streets, not a corner of a yard
    out = []
    for s in shops:
        _, _, x, _, z, (u, v) = s
        cells = [(int((z + v * d + u * k - z0) / PACE), int((x + u * d - v * k - x0) / PACE)) for d in (1., 1.5, 2.) for k in (-1., -.5, 0, .5, 1.)]
        if not any(free[c] and good[own[c]] for c in cells):
            out.append(s)
    return out


def collision(source, test):
    g = Glb(source / 'city_col.glb')
    return np.concatenate([g.read(p).soup()[:, :, :3] for n, node in g.nodes() if test(n) for p in g.prims(node)])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source', nargs='?', default=ROOT / 'public/map/besiktas')
    ap.add_argument('-v', action='store_true')
    o = ap.parse_args()
    start, city, found = time.time(), City(o.source), []
    records, modules = city.layout['instances'], city.modules
    with Pool(CORES) as pool:
        jobs = pool.imap_unordered(tile, [(k, city.glb(k), city.info[k]['ix'], city.info[k]['iz'], city.size)
                                          for k in sorted(city.visual(), key=lambda k: -city.info[k]['tris'])])
        hard = lambda n: n.startswith(('COL_bld', 'COL_landmarks'))
        solid = collision(city.src, hard)
        road, stub = (Under(level(soup(city, n))[:, :, :3]) for n in (ROAD, WORKS))
        street = Standing(records, modules, city.city, Walls(solid), road, stub)
        for i, p in enumerate(street.all):
            why = street.fault(p, i)
            if why:
                found.append(('prop ' + why, 0, *p.quad.mean(0), p.name))
        shops = signed(records, modules)
        steps = cKDTree(level(soup(city, STAIRS))[:, :, [0, 2]].mean(1))
        found += [('shop behind steps', 0, s[2], s[4], f'{s[0]} {s[1]}') for s in shops if before(s, steps)]
        floor = level(collision(city.src, lambda n: not hard(n) and n != 'COL_block_cores'), .3)
        found += [('shop out of reach', 0, s[2], s[4], f'{s[0]} {s[1]}') for s in reach(solid, floor, collision(city.src, lambda n: n == 'COL_sidewalk'), shops)]
        for part in jobs:
            found += part
    classes = ['street under ground', 'hole', 'coplanar ground', 'prop on a street', 'prop in a wall', 'prop in each other', 'prop before a door',
               'shop behind steps', 'shop out of reach']
    for c in classes:
        mine = sorted((f for f in found if f[0] == c), key=lambda f: -f[1])
        area = sum(f[1] for f in mine)
        print(f'{c:22}{len(mine):6}' + (f'{area:10.2f} m2' if area else ''))
        notes = defaultdict(float) if area else Counter()
        for f in mine:
            notes[f[4]] += f[1] if area else 1
        top = sorted(notes.items(), key=lambda q: -q[1])
        print(''.join(f'    {v:8.2f}  {k}\n' if area else f'    {v:5}  {k}\n' for k, v in (top if o.v else top[:4]) if k), end='')
        for _, m, x, z, note in mine if o.v else mine[:3]:
            print(f'      ({x:.1f}, {z:.1f}) {note}' + (f' {m:.2f} m2' if m else ''))
    print(f'{len(found)} faults, {time.time() - start:.0f} s')
    sys.exit(1 if found else 0)


if __name__ == '__main__':
    main()
