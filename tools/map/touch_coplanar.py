"""Touch pass: one surface per spot. The pavement strips meeting at a corner overlap at the same height with different
paving UVs (a star of flickering wedges), and the stepped streets carry a hidden twin 2 mm under every tread.

Per tile, over all opaque meshes: an upward face that others cover completely from at most COVER above goes; where two
lie at the same height (within SAME), touch or cross, one loses the shared part. Landmark (lmx_) faces only ever win.
"""
from collections import Counter, defaultdict
from multiprocessing import Pool

import numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from touch_lib import Mesh

SAME = .0014  # m: closer than this two faces fight (Draco puts tile vertices on a 2 mm grid)
COVER = .0085
UNDER = .003  # the loser keeps this much under the winner's edge: no pinholes along the cut
WIDTH = .01  # m: narrower overlaps don't show (and are what UNDER leaves)
CELL = 3.
PAVING = np.array([[.0011, .6259], [.2489, .7491]])  # the pavement's texture tile on kit_palette
ROUNDS = 5  # trimming can uncover a new pair; most tiles are done after two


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


def pairs(P, free, fresh):
    """Index pairs (i < j) of triangles, at least one of them free and one fresh, that overlap in (x, z) by more than a sliver at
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
        own = ids[fresh[ids]]
        if not len(own):
            continue
        gap = np.minimum(hi[own, None], hi[None, ids]) - np.maximum(lo[own, None], lo[None, ids])
        i, j = np.nonzero((gap[..., 0] > .01) & (gap[..., 1] > .01) & (own[:, None] != ids[None]) & (free[own, None] | free[None, ids]) &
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


def alike(a, b, poly):
    """Do two faces look the same over the shared polygon (texture spot, tint)? Then their fight can't be seen."""
    d = [np.array([height(np.c_[t[:, 0], t[:, k], t[:, 2]], x, z) for t in (a, b)]) for x, _, z in poly[:, :3] for k in range(6, 12)]
    return max(abs(u - v) for u, v in d) < .004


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


def load(glb):
    """[primitive, triangles, may lose, node name, which triangles are new] per opaque mesh."""
    return [[prim, soup, not name.startswith(('lmx_', 'touch_')), name, np.ones(len(soup), bool)]
            for name, node in glb.nodes() if name != 'city_ground'  # the far terrain: kilometre faces, nothing lies on it
            for prim in glb.prims(node) if glb.material(prim) in ('M_kit', 'M_kit2')
            for soup in [glb.read(prim).soup()]]


def fix(refs, stats):
    """One round over the meshes, looking only at pairs with a triangle that is new; returns the indices edited."""
    soups, owner, local, new = [], [], [], []
    for o, (_, s, _, _, fresh, *_) in enumerate(refs):
        n = np.cross(s[:, 1, :3] - s[:, 0, :3], s[:, 2, :3] - s[:, 0, :3])
        size = np.linalg.norm(n, axis=1)
        at = np.nonzero((size > 4e-4) & (n[:, 1] > .7 * size))[0]
        soups.append(s[at])
        owner += [o] * len(at)
        local += at.tolist()
        new.append(fresh[at])
    if not owner:
        return set()
    T = np.concatenate(soups)
    losers = defaultdict(list)  # face -> winners at its height / just above
    for i, j in pairs(T[:, :, :3], np.array([refs[o][2] for o in owner]), np.concatenate(new)):
        i, j = int(i), int(j)
        shared = common(T[i][:, :3], T[j][:, :3])
        if shared is None or 2 * area(shared) < WIDTH * np.hypot(*(np.roll(shared, -1, 0) - shared)[:, [0, 2]].T).sum():
            continue
        gap = np.array([height(T[j][:, :3], x, z) - height(T[i][:, :3], x, z) for x, _, z in shared])
        free = refs[owner[i]][2], refs[owner[j]][2]
        if np.abs(gap).max() < SAME:
            loser, winner = (j, i) if free[1] else (i, j)
            losers[loser].append((winner, not alike(T[i], T[j], shared)))
        elif gap.min() >= SAME and gap.max() < COVER and free[0]:
            losers[i].append((j, False))
        elif gap.max() <= -SAME and gap.min() > -COVER and free[1]:
            losers[j].append((i, False))
        elif np.abs(gap).max() < COVER and (free[0] or free[1]):  # they touch or cross: the higher one on the whole stays
            loser, winner = (i, j) if free[0] and (gap.mean() > 0 or not free[1]) else (j, i)
            losers[loser].append((winner, True))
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
        s = refs[o][1]
        keep = np.ones(len(s), bool)
        keep[list(faces)] = False
        cut = [np.stack([p[0], p[k], p[k + 1]]) for f in sorted(faces) for p in faces[f] if area(p) > 4e-6 for k in range(1, len(p) - 1)]
        cut = np.array([t for t in cut if area(t) > 1e-6]).reshape(-1, 3, 12)
        if len(cut):
            cut[:, :, 3:6] /= np.linalg.norm(cut[:, :, 3:6], axis=2, keepdims=True)
        stats['faces removed'] += sum(not v for v in faces.values())
        stats['faces trimmed'] += sum(bool(v) for v in faces.values())
        stats['triangles'] += int(keep.sum()) + len(cut) - len(s)
        refs[o][1] = np.concatenate([s[keep], cut])
        refs[o][4] = np.r_[np.zeros(keep.sum(), bool), np.ones(len(cut), bool)]
    for o in set(range(len(refs))) - set(edits):
        refs[o][4][:] = False
    return set(edits)


def frames(s):
    """Per triangle the affine map (x, z, 1) -> (u, v), and the paving's direction (0..pi) from it."""
    A = np.concatenate([s[:, :, [0, 2]], np.ones((len(s), 3, 1))], 2)
    M = np.linalg.solve(A, s[:, :, 6:8])  # (t, 3, 2)
    return M, np.arctan2(M[:, 1, 0], M[:, 0, 0]) % np.pi


def repave(refs, stats):
    """The pavement turns each corner in a fan of narrow wedges, every one paved in its own direction: a star. Lay each
    fan in the direction of the nearest straight piece instead, cut along that paving's 2 m texture squares."""
    for ref in refs:
        if ref[3] != 'city_sidewalk' or ref[0].get('extras', {}).get('touch') == 'paved':  # done by an earlier run
            continue
        s = ref[1]
        n = np.cross(s[:, 1, :3] - s[:, 0, :3], s[:, 2, :3] - s[:, 0, :3])
        size, uv = np.linalg.norm(n, axis=1), s[:, :, 6:8]
        lo, hi = uv.min(1), uv.max(1)
        paved = np.nonzero((n[:, 1] > .7 * size) & (size > 2e-3) & (lo > PAVING[0] - .002).all(1) & (hi < PAVING[1] + .002).all(1)
                           & (np.abs(np.cross(uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0])) > 1e-7))[0]
        if not len(paved):
            continue
        t = s[paved].astype(float)
        M, way = frames(t)
        mid, big = t[:, :, :3].mean(1), size[paved] / 2
        near = cKDTree(mid)
        turn = lambda a, b: np.abs((a - b + np.pi / 2) % np.pi - np.pi / 2)
        straight = np.nonzero(big > .5)[0]
        if not len(straight):
            continue
        small = big < 1  # and not laid like a straight piece close by
        for i, others in enumerate(cKDTree(mid[straight]).query_ball_point(mid, 6)):
            if small[i] and others and turn(way[i], way[straight[others]]).min() < .03:
                small[i] = False
        fan = np.zeros(len(t), bool)
        for i, j in near.query_pairs(1.2):
            if turn(way[i], way[j]) > .1:
                fan[i] |= small[i]
                fan[j] |= small[j]
        straight = straight[~fan[straight]]
        if not fan.any() or not len(straight):
            continue
        f = np.nonzero(fan)[0]
        links = near.sparse_distance_matrix(near, 1.6).tocsr()[f][:, f]
        _, corner = connected_components(links, directed=False)
        keep, new = np.ones(len(s), bool), []
        for c in range(corner.max() + 1):
            own = f[corner == c]
            lead = straight[np.argmin(np.linalg.norm(mid[straight] - np.average(mid[own], axis=0, weights=big[own]), axis=1))]
            if np.linalg.norm(mid[lead] - mid[own], axis=1).min() > 4:
                continue
            for i in own:
                keep[paved[i]] = False
                poly = t[i].copy()
                poly[:, 6:8] = np.c_[poly[:, [0, 2]], np.ones(3)] @ M[lead]
                new += squares(poly)
            stats['corners re-paved'] += 1
        ref[1] = np.concatenate([s[keep], np.array(new, s.dtype).reshape(-1, 3, 12)])
        ref[4] = np.ones(len(ref[1]), bool)
        stats['re-paving triangles'] += len(ref[1]) - len(s)
        ref[0]['extras'] = {'touch': 'paved'}
        ref.append('paved')


def squares(poly):
    """Triangles of a polygon whose UVs run on past the paving tile: cut at the tile's borders and wrapped into it."""
    parts, step = [poly], PAVING[1] - PAVING[0]
    for axis in (0, 1):
        out = []
        for p in parts:
            at = (p[:, 6 + axis] - PAVING[0][axis]) / step[axis]
            for k in range(int(np.floor(at.min() + 1e-4)), int(np.ceil(at.max() - 1e-4))):
                q = clip(clip(p, at - k), None, k + 1, axis)
                if q is not None and len(q) > 2 and area(q) > 1e-5:
                    q = q.copy()
                    q[:, 6 + axis] -= k * step[axis]
                    out.append(q)
        parts = out
    return [np.stack([p[0], p[k], p[k + 1]]) for p in parts for k in range(1, len(p) - 1)]


def clip(poly, d, upto=None, axis=0):
    """The part of a polygon where d >= 0 (or where its UV on the axis stays under tile border `upto`)."""
    if poly is None or len(poly) < 3:
        return None
    if d is None:
        d = upto - (poly[:, 6 + axis] - PAVING[0][axis]) / (PAVING[1] - PAVING[0])[axis]
    out = []
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        if d[i] >= 0:
            out.append(poly[i])
        if (d[i] >= 0) != (d[j] >= 0):
            out.append(poly[i] + (poly[j] - poly[i]) * (d[i] / (d[i] - d[j])))
    return np.array(out) if len(out) > 2 else None


def job(args):
    key, glb = args
    stats, refs = Counter(), load(glb)
    repave(refs, stats)
    edited = {o for o, r in enumerate(refs) if r[-1] is not r[4]}
    for _ in range(ROUNDS):
        now = fix(refs, stats)
        edited |= now
        if not now:
            break
    for o in edited:
        prim, rows = refs[o][:2]
        glb.write_prim(prim, Mesh.of_soup(rows, glb.material(prim)))
    return key, glb if edited else None, stats, {refs[o][3] for o in edited}


def run(city, stats):
    keys, edited = sorted(city.visual(), key=lambda k: -city.info[k]['tris']), set()
    with Pool(6) as pool:
        for key, glb, n, names in pool.imap_unordered(job, [(k, city.glb(k)) for k in keys]):
            stats.update(n)
            if glb:
                city.glbs[key] = glb
                edited |= names
    city.resync(edited)
