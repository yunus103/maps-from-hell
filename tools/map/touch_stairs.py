"""Touch pass: the stepped streets were blank slabs half a metre and more apart. Treads get the pavement's stone, laid along
each slab, with a plain light strip at the front edge; the faces under it go darker, and stair steps of ordinary height
lead down to the next slab. The yards around them, one flat colour so far, are paved as well.
"""
from collections import namedtuple

import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from touch_coplanar import PAVING, area, squares
from touch_lib import Mesh

NAME = 'city_stairs'
TILE = 2.0  # m the paving texture covers
NOSE = .28  # m of plain stone at a step's front edge
DARK = .74  # riser shade
RISE, GOING = .17, .3  # m, the added steps
Tread = namedtuple('Tread', 'along across lo hi noses')


def faces(s):
    n = np.cross(s[:, 1, :3] - s[:, 0, :3], s[:, 2, :3] - s[:, 0, :3])
    size = np.linalg.norm(n, axis=1)
    return n[:, 1] / np.maximum(size, 1e-12), size / 2


def treads(s):
    """The steps of the whole map: ((x, y * 20, z) of every tread face as a tree, its step's index, the steps)."""
    up, size = faces(s)
    t = s[(up > .7) & (size > 1e-4)][:, :, :3]
    mid = t.mean(1)
    tree = cKDTree(mid * [1, 200, 1])  # 1 cm of height counts as 2 m: a step holds together, its neighbours stay apart
    n, own = connected_components(tree.sparse_distance_matrix(tree, 7).tocsr(), directed=False)
    out = []
    for i in range(n):
        p = t[own == i]
        e = (np.roll(p, -1, 1) - p)[:, :, [0, 2]].reshape(-1, 2)
        size, way = np.linalg.norm(e, axis=1), np.arctan2(e[:, 1], e[:, 0])
        bins = np.bincount((np.round(np.degrees(way)).astype(int) % 90), size, 90)
        k = bins.argmax()
        near = np.abs((np.degrees(way) - k + 45) % 90 - 45) < 1.5
        a = np.radians(k) + np.average(np.radians((np.degrees(way[near]) - k + 45) % 90 - 45), weights=size[near])
        along, across, q = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)]), p[:, :, [0, 2]].reshape(-1, 2)
        lo, hi = np.array([(q @ along).min(), (q @ across).min()]), np.array([(q @ along).max(), (q @ across).max()])
        out.append(Tread(along, across, lo, hi, (p[:, :, 1].mean(), [])))
    flat = cKDTree(mid[:, [0, 2]])
    for i, r in enumerate(out):  # a side is a front edge when the next step's tread lies just past it, lower
        y, c = r.noses[0], (r.lo + r.hi) / 2
        for axis, side in ((0, -1), (0, 1), (1, -1), (1, 1)):
            at = c.copy()
            at[axis] = (r.lo if side < 0 else r.hi)[axis] + side * .25
            x, z = at[0] * r.along + at[1] * r.across
            for j in {own[k] for k in flat.query_ball_point([x, z], 6)} - {i}:
                b = out[j]
                u, v = np.dot([x, z], b.along), np.dot([x, z], b.across)
                if b.lo[0] < u < b.hi[0] and b.lo[1] < v < b.hi[1] and .04 < y - b.noses[0] < .8:
                    r.noses[1].append((axis, side, y - b.noses[0]))
                    break
    return tree, own, out


def cut(poly, d):
    """The convex polygon's parts where d >= 0 and where d < 0."""
    parts = ([], [])
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        parts[int(d[i] < 0)].append(poly[i])
        if (d[i] >= 0) != (d[j] >= 0):
            m = poly[i] + (poly[j] - poly[i]) * (d[i] / (d[i] - d[j]))
            parts[0].append(m)
            parts[1].append(m)
    return [np.array(p) if len(p) > 2 and area(np.array(p)) > 1e-5 else None for p in parts]


def flight(step, uv):
    """The small steps from this slab's front edges down to the next slab."""
    out = []
    for axis, side, drop in step.noses[1]:
        n, y0 = max(1, round(drop / RISE)), step.noses[0] - drop
        a, b = step.lo[1 - axis] + .02, step.hi[1 - axis] - .02
        edge = (step.lo if side < 0 else step.hi)[axis]
        point = lambda s, out_, y: np.array([*(s * (step.across, step.along)[axis] + (edge + side * out_) * (step.along, step.across)[axis]), y])[[0, 2, 1]]
        mid = point((a + b) / 2, -.5, y0)
        for k in range(1, n):
            y, far, back = y0 + drop * k / n, (n - k) * GOING, (n - k - 1) * GOING
            low = y0 + drop * (k - 1) / n - (.02 if k == 1 else 0)
            quads = [((a, back, y), (b, back, y), (b, far, y), (a, far, y), 1), ((a, far, low), (b, far, low), (b, far, y), (a, far, y), DARK),
                     ((a, 0, y0), (a, far, y0), (a, far, y), (a, 0, y), DARK), ((b, 0, y0), (b, far, y0), (b, far, y), (b, 0, y), DARK)]
            for *q, shade in quads:
                q = np.array([point(*c) for c in q])
                normal = np.cross(q[1] - q[0], q[2] - q[0])
                normal /= np.linalg.norm(normal)
                if normal @ (q.mean(0) - mid - [0, -5 * (shade == 1), 0]) < 0:
                    q, normal = q[::-1], -normal
                rows = np.c_[q, np.tile(normal, (4, 1)), np.tile(uv, (4, 1)), np.full((4, 3), shade), np.ones(4)]
                out += [rows[[0, 1, 2]], rows[[0, 2, 3]]]
    return out


def yards(city, near, stats):
    """Paves the plain ground (the flat beige at the top of the palette's first column) within 12 m of a step."""
    for key in city.visual():
        g = city.glb(key)
        for name, nd in g.nodes():
            for prim in g.prims(nd) if name == 'city_land' else ():
                s = g.read(prim).soup()
                up, size = faces(s)
                uv = s[:, :, 6:8]
                plain = (up > .7) & (size > .01) & (uv.reshape(len(s), -1)[:, ::2].max(1) < .0625)
                plain &= (uv[:, :, 1].min(1) > .7501) & (uv[:, :, 1].max(1) < .755)
                plain[plain] = near.query(s[plain][:, :, [0, 2]].mean(1))[0] < 12
                if not plain.any():
                    continue
                new = []
                for t in s[plain]:
                    t = t.copy()
                    t[:, 6:8] = PAVING[0] + t[:, [0, 2]] / TILE * (PAVING[1] - PAVING[0])
                    new += squares(t)
                stats['yard m2'] += int(size[plain].sum())
                stats['triangles'] += len(new) - plain.sum()
                g.write_prim(prim, Mesh.of_soup(np.concatenate([s[~plain], np.array(new)]), g.material(prim)))
    city.resync({'city_land'})


def run(city, stats):
    whole = [city.glb('city').read(p).soup() for n, nd in city.glb('city').nodes() if n == NAME for p in city.glb('city').prims(nd)]
    tree, own, steps = treads(np.concatenate(whole))
    stats['steps'] = len(steps)
    done = set()
    for key in city.visual():
        g = city.glb(key)
        for name, nd in g.nodes():
            for prim in g.prims(nd) if name == NAME else ():
                s = g.read(prim).soup()
                uv = s[:, :, 6:8]
                if ((uv.max(1) < PAVING[1] + .002).all(1) & (uv.min(1) > PAVING[0] - .002).all(1)).any():
                    continue  # an earlier run's
                up, size = faces(s)
                ours = np.array([not city.landmark(c) for c in s[:, :, [0, 2]].mean(1)])
                top = (up > .7) & (size > 1e-4) & ours
                if not top.any():
                    continue
                new = []
                for t in s[top]:
                    i = own[tree.query(t[:, :3].mean(0) * [1, 200, 1])[1]]
                    step = steps[i]
                    if i not in done:
                        done.add(i)
                        new += flight(step, t[0, 6:8])
                    poly = t
                    for axis, side, _ in step.noses[1]:
                        d = poly[:, [0, 2]] @ (step.along, step.across)[axis]
                        poly, nose = cut(poly, (step.hi[axis] - NOSE - d) if side > 0 else (d - step.lo[axis] - NOSE))
                        if nose is not None:
                            new += [np.stack([nose[0], nose[k], nose[k + 1]]) for k in range(1, len(nose) - 1)]
                        if poly is None:
                            break
                    if poly is None:
                        continue
                    poly, xz = poly.copy(), poly[:, [0, 2]]
                    at = np.c_[xz @ step.along - step.lo[0], xz @ step.across - step.lo[1]] / TILE
                    poly[:, 6:8] = PAVING[0] + at * (PAVING[1] - PAVING[0])
                    new += squares(poly)
                rest = s[~top].copy()
                rest[(np.abs(up) < .3)[~top] & ours[~top], :, 8:11] *= DARK
                stats['triangles'] += len(new) - top.sum()
                g.write_prim(prim, Mesh.of_soup(np.concatenate([rest, np.array(new)]), g.material(prim)))
    if not done:
        return  # an earlier run did all of it, the yards too
    city.resync({NAME})
    yards(city, cKDTree(tree.data[:, [0, 2]]), stats)
