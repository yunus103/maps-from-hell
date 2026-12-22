"""Touch pass 1: one surface per spot. The pavement strips meeting at a corner overlap at the same height with different
paving UVs (a star of flickering wedges), and the stepped streets carry a hidden twin 2 mm under every tread.

Per tile, over all opaque meshes: an upward face that others cover completely from at most COVER above goes; where two
lie at the same height (within SAME) the later one loses the shared part. Landmark (lmx_) faces only ever win.
"""
from collections import Counter, defaultdict
from multiprocessing import Pool

import numpy as np

from touch_lib import Mesh

SAME = .0014  # m: closer than this two faces fight (Draco puts tile vertices on a 2 mm grid)
COVER = .0085
UNDER = .003  # the loser keeps this much under the winner's edge: no pinholes along the cut
WIDTH = .01  # m: narrower overlaps don't show (and are what UNDER leaves)
CELL = 3.


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def area(poly):
    x, z = poly[:, 0], poly[:, 2]
    return abs(np.dot(x, np.roll(z, -1)) - np.dot(z, np.roll(x, -1))) / 2


def split(poly, a, b, inset):
    """Convex poly (rows of 12) against the line a->b (kept side left): (inside, outside); the line moves inside by inset."""
    n = np.array([-(b[1] - a[1]), b[0] - a[0]])
    n /= np.hypot(*n)
    d = (poly[:, 0] - a[0]) * n[0] + (poly[:, 2] - a[1]) * n[1] - inset
    ins, out = [], []
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        (ins if d[i] >= 0 else out).append(poly[i])
        if (d[i] >= 0) != (d[j] >= 0):
            q = poly[i] + (poly[j] - poly[i]) * (d[i] / (d[i] - d[j]))
            ins.append(q)
            out.append(q)
    return (np.array(ins) if len(ins) > 2 else None), (np.array(out) if len(out) > 2 else None)


def subtract(poly, tri, inset=UNDER):
    """poly minus the triangle (three (x, z) corners): convex pieces, or None if they share no area."""
    if cross(*tri) < 0:
        tri = tri[::-1]
    rest, pieces = poly, []
    for k in range(3):
        rest, out = split(rest, tri[k], tri[(k + 1) % 3], inset)
        if out is not None and area(out) > 1e-6:
            pieces.append(out)
        if rest is None or area(rest) < 1e-7:
            return None
    return pieces


def pairs(P, free):
    """Index pairs (i < j) of triangles, at least one of them free, that overlap in (x, z) by more than a sliver at
    about one height."""
    lo, hi = P[:, :, [0, 2]].min(1), P[:, :, [0, 2]].max(1)
    top, low = P[:, :, 1].max(1), P[:, :, 1].min(1)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    G = np.stack([-n[:, 0] / n[:, 1], -n[:, 2] / n[:, 1], (n * P[:, 0]).sum(1) / n[:, 1]], 1)  # y = gx x + gz z + c
    cells = defaultdict(list)
    a, b = np.floor(lo / CELL).astype(int), np.floor(hi / CELL).astype(int)
    for i in range(len(P)):
        for x in range(a[i, 0], b[i, 0] + 1):
            for z in range(a[i, 1], b[i, 1] + 1):
                cells[x, z].append(i)
    found = []
    for ids in cells.values():
        ids = np.array(ids)
        own = ids[free[ids]]
        if not len(own):
            continue
        gap = np.minimum(hi[own, None], hi[None, ids]) - np.maximum(lo[own, None], lo[None, ids])
        i, j = np.nonzero((gap[..., 0] > .01) & (gap[..., 1] > .01) & (own[:, None] != ids[None]) &
                          (np.minimum(top[own, None], top[None, ids]) - np.maximum(low[own, None], low[None, ids]) > -COVER))
        i, j = own[i], ids[j]
        # Both planes at the middle of the shared box: too far apart even with their slopes' difference across it?
        mid = (np.minimum(hi[i], hi[j]) + np.maximum(lo[i], lo[j])) / 2
        reach = np.abs(np.minimum(hi[i], hi[j]) - np.maximum(lo[i], lo[j])) / 2
        d = G[i, 2] - G[j, 2] + ((G[i, :2] - G[j, :2]) * mid).sum(1)
        ok = np.abs(d) < COVER + (np.abs(G[i, :2] - G[j, :2]) * reach).sum(1)
        found.append(np.stack([np.minimum(i, j)[ok], np.maximum(i, j)[ok]], 1))
    q = np.unique(np.concatenate(found), axis=0) if found else np.empty((0, 2), int)
    if not len(q):
        return q
    ok = np.ones(len(q), bool)  # separating axes: the edge normals of both triangles
    A, B = P[q[:, 0]][:, :, [0, 2]], P[q[:, 1]][:, :, [0, 2]]
    for T in (A, B):
        for k in range(3):
            e = T[:, (k + 1) % 3] - T[:, k]
            n = np.stack([-e[:, 1], e[:, 0]], 1) / np.maximum(np.hypot(*e.T), 1e-9)[:, None]
            pa, pb = np.einsum('ijk,ik->ij', A, n), np.einsum('ijk,ik->ij', B, n)
            ok &= np.minimum(pa.max(1), pb.max(1)) - np.maximum(pa.min(1), pb.min(1)) > .008
    return q[ok]


def height(tri, x, z):
    a, b, c = tri
    d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
    u = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / d
    v = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / d
    return a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1])


def common(a, b):
    """The shared (x, z) polygon of two triangles."""
    tri = b[:, [0, 2]]
    if cross(*tri) < 0:
        tri = tri[::-1]
    poly = a
    for k in range(3):
        poly, _ = split(poly, tri[k], tri[(k + 1) % 3], 0)
        if poly is None:
            return None
    return poly


def fix(glb, stats):
    refs, soups, up, owner, local = [], [], [], [], []
    for name, node in glb.nodes():
        if name == 'city_ground':  # the far terrain: kilometre faces, nothing lies on it
            continue
        for prim in glb.prims(node):
            if glb.material(prim) not in ('M_kit', 'M_kit2'):
                continue
            s = glb.read(prim).soup()
            n = np.cross(s[:, 1, :3] - s[:, 0, :3], s[:, 2, :3] - s[:, 0, :3])
            size = np.linalg.norm(n, axis=1)
            at = np.nonzero((size > 4e-4) & (n[:, 1] > .7 * size))[0]
            refs.append((prim, s, not name.startswith(('lmx_', 'touch_')), name))
            soups.append(s[at])
            owner += [len(refs) - 1] * len(at)
            local += at.tolist()
    if not refs:
        return set()
    T = np.concatenate(soups)
    losers = defaultdict(list)  # face -> winners at its height / just above
    for i, j in pairs(T[:, :, :3], np.array([refs[o][2] for o in owner])):
        i, j = int(i), int(j)
        shared = common(T[i][:, :3], T[j][:, :3])
        if shared is None or 2 * area(shared) < WIDTH * np.hypot(*(np.roll(shared, -1, 0) - shared)[:, [0, 2]].T).sum():
            continue
        gap = np.array([height(T[j][:, :3], x, z) - height(T[i][:, :3], x, z) for x, _, z in shared])
        free = refs[owner[i]][2], refs[owner[j]][2]
        if np.abs(gap).max() < SAME:
            if free[1]:
                losers[j].append((i, True))
            elif free[0]:
                losers[i].append((j, True))
        elif gap.min() >= 0 and gap.max() < COVER and free[0]:
            losers[i].append((j, False))
        elif gap.max() <= 0 and gap.min() > -COVER and free[1]:
            losers[j].append((i, False))
    edits = defaultdict(dict)
    gone = set()
    for f in sorted(losers):
        face = T[f]
        whole, hidden = [face], [face]
        for w, same in losers[f]:
            if w in gone:  # a face already removed covers nothing; whatever covered it is higher still
                continue
            tri = T[w][:, [0, 2]]
            hidden = [q for p in hidden for q in (lambda r: [p] if r is None else r)(subtract(p, tri, -.002))]
            if same:
                whole = [q for p in whole for q in (lambda r: [p] if r is None else r)(subtract(p, tri))]
        if sum(map(area, hidden)) < 2e-4:
            gone.add(f)
            whole = []
        elif len(whole) == 1 and whole[0] is face:
            continue
        edits[owner[f]][local[f]] = whole
    for o, faces in edits.items():
        prim, s, _, _ = refs[o]
        keep = np.ones(len(s), bool)
        keep[list(faces)] = False
        new = [np.stack([p[0], p[k], p[k + 1]]) for f in sorted(faces) for p in faces[f] if area(p) > 4e-6 for k in range(1, len(p) - 1)]
        new = [t for t in new if area(t) > 1e-6]
        if new:
            q = np.array(new)
            q[:, :, 3:6] /= np.linalg.norm(q[:, :, 3:6], axis=2, keepdims=True)
        rows = np.concatenate([s[keep], q]) if new else s[keep]
        stats['faces removed'] += sum(not v for v in faces.values())
        stats['faces trimmed'] += sum(bool(v) for v in faces.values())
        stats['triangles'] += len(rows) - len(s)
        glb.write_prim(prim, Mesh.of_soup(rows, glb.material(prim)))
    return {refs[o][3] for o in edits}


def job(args):
    key, glb = args
    stats = Counter()
    names = fix(glb, stats)
    return key, glb if names else None, stats, names


def run(city, stats):
    keys, edited = sorted(city.visual(), key=lambda k: -city.info[k]['tris']), set()
    with Pool(6) as pool:
        for key, glb, n, names in pool.imap_unordered(job, [(k, city.glb(k)) for k in keys]):
            stats.update(n)
            if glb:
                city.glbs[key] = glb
                edited |= names
    city.resync(edited)
