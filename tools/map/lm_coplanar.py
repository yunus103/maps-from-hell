"""Find overlapping faces in one plane (they flicker when the camera moves) in the landmark meshes of a patched map:

blender -b --factory-startup --python-exit-code 1 -P tools/map/lm_coplanar.py -- <map dir> <out.json>

Every opaque lmx_ face against every other lmx_ and city face of the same tile, all directions (floors, walls, soffits),
facing the same way. "fight": closer than 1.5 mm (always flickers), "near": closer than 8 mm (flickers from a distance).
Pairs that look the same over the shared area (material, texture spot, colour) are skipped: their fight can't be seen.
Reported per mesh pair and 4 m cell with the shared area, at game coordinates x, y, z.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np

MAP, OUT = (Path(a) for a in sys.argv[sys.argv.index('--') + 1:][:2])
FIGHT, NEAR, CELL = .0015, .008, 2.5
SKIP_MAT = ('M_shadow',)


def soup(ob):
    me = ob.data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    vi, li = np.empty(n * 3, 'i4'), np.empty(n * 3, 'i4')
    me.loop_triangles.foreach_get('vertices', vi)
    me.loop_triangles.foreach_get('loops', li)
    mi = np.empty(n, 'i4')
    me.loop_triangles.foreach_get('material_index', mi)
    co = np.empty(len(me.vertices) * 3, 'f4')
    me.vertices.foreach_get('co', co)
    m = np.array(ob.matrix_world)
    co = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    uv = np.zeros((len(me.loops), 2), 'f4')
    if me.uv_layers:
        buf = np.empty(len(me.loops) * 2, 'f4')
        me.uv_layers[0].data.foreach_get('uv', buf)
        uv = buf.reshape(-1, 2)
    col = np.ones((len(me.loops), 3), 'f4')
    if me.color_attributes:
        ca = me.color_attributes[0]
        buf = np.empty(len(ca.data) * 4, 'f4')
        ca.data.foreach_get('color', buf)
        buf = buf.reshape(-1, 4)[:, :3]
        col = buf if ca.domain == 'CORNER' else buf[np.array([lp.vertex_index for lp in me.loops])]
    mats = np.array([(s.material.name.split('.')[0] if s.material else '') for s in ob.material_slots] or [''])
    return co[vi].reshape(-1, 3, 3), np.concatenate([uv[li], col[li]], 1).reshape(-1, 3, 5), mats[np.minimum(mi, len(mats) - 1)]


def clip(a, b):
    """Shared polygon of two 2D triangles."""
    poly = [tuple(p) for p in a]
    if (b[1][0] - b[0][0]) * (b[2][1] - b[0][1]) - (b[1][1] - b[0][1]) * (b[2][0] - b[0][0]) < 0:
        b = b[::-1]
    for k in range(3):
        (x0, y0), (x1, y1) = b[k], b[(k + 1) % 3]
        d = [(x1 - x0) * (y - y0) - (y1 - y0) * (x - x0) for x, y in poly]
        out = []
        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            if d[i] >= 0:
                out.append(poly[i])
            if (d[i] >= 0) != (d[j] >= 0):
                t = d[i] / (d[i] - d[j])
                out.append((poly[i][0] + (poly[j][0] - poly[i][0]) * t, poly[i][1] + (poly[j][1] - poly[i][1]) * t))
        poly = out
        if len(poly) < 3:
            return None
    return np.array(poly)


def area(p):
    x, y = p[:, 0], p[:, 1]
    return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def look(tri2, att, pts):
    """Attributes (uv, colour) of a triangle at 2D points."""
    M = np.c_[tri2, np.ones(3)]
    return np.c_[pts, np.ones(len(pts))] @ np.linalg.solve(M, att)


res = defaultdict(lambda: [0., 0.])
manifest = json.loads((MAP / 'tiles/manifest.json').read_text(encoding='utf-8'))
for t in manifest['tiles']:
    path = MAP / 'tiles' / f"{t['key']}.glb"
    if not path.exists() or b'lmx_' not in path.read_bytes()[:200000]:
        continue
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    bpy.context.view_layer.update()
    objs = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    P, A, M, O, names = [], [], [], [], []
    for o in objs:
        p, a, m = soup(o)
        keep = ~np.isin(m, SKIP_MAT)
        P.append(p[keep]); A.append(a[keep]); M.append(m[keep]); O.append(np.full(keep.sum(), len(names)))
        names.append(o.name.split('.')[0])
    for o in objs:
        bpy.data.objects.remove(o)
    P, A, M, O = map(np.concatenate, (P, A, M, O))
    is_lm = np.array([n.startswith('lmx_') for n in names])[O]
    N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    size = np.linalg.norm(N, axis=1)
    ok = size > 2e-4
    P, A, M, O, is_lm, N = P[ok], A[ok], M[ok], O[ok], is_lm[ok], N[ok] / size[ok, None]
    D = (N * P[:, 0]).sum(1)
    axis = np.abs(N).argmax(1)
    lo, hi = P.min(1), P.max(1)
    for ax in range(3):
        for sg in (1, -1):
            sel = np.nonzero((axis == ax) & (np.sign(N[:, ax]) == sg))[0]
            uvw = [k for k in range(3) if k != ax]
            cells = defaultdict(list)
            a, b = np.floor((lo[sel] - .02) / CELL).astype(int), np.floor((hi[sel] + .02) / CELL).astype(int)
            for i, f in enumerate(sel):
                for x in range(a[i, 0], b[i, 0] + 1):
                    for y in range(a[i, 1], b[i, 1] + 1):
                        for z in range(a[i, 2], b[i, 2] + 1):
                            cells[x, y, z].append(f)
            found = set()
            for ids in cells.values():
                ids = np.array(ids)
                own = ids[is_lm[ids]]
                if not len(own) or len(ids) < 2:
                    continue
                par = N[own] @ N[ids].T > .9998
                gap = np.minimum(hi[own, None][..., uvw], hi[None, ids][..., uvw]) - np.maximum(lo[own, None][..., uvw], lo[None, ids][..., uvw])
                i, j = np.nonzero(par & (gap.min(-1) > .015) & (np.abs(D[own, None] - D[None, ids]) < .05))
                f, g = own[i], ids[j]
                k = f != g
                f, g = f[k], g[k]
                mid = (np.maximum(lo[f], lo[g]) + np.minimum(hi[f], hi[g])) / 2
                near = np.abs(((mid * N[f]).sum(1) - D[f]) - ((mid * N[g]).sum(1) - D[g])) < NEAR
                found.update(zip(np.minimum(f, g)[near].tolist(), np.maximum(f, g)[near].tolist()))
            for f, g in found:
                q = clip(P[f][:, uvw].tolist(), P[g][:, uvw].tolist())
                if q is None:
                    continue
                s = area(q) / abs(N[f, ax])
                if s < .004 or 2 * s < .02 * np.hypot(*(np.roll(q, -1, 0) - q).T).sum():
                    continue
                if M[f] == M[g] and np.abs(look(P[f][:, uvw], A[f], q) - look(P[g][:, uvw], A[g], q)).max() < .012:
                    continue
                h = [(D[k] - q @ N[k][uvw]) / N[k, ax] for k in (f, g)]
                d = np.abs(h[0] - h[1]).max()
                if d > NEAR:
                    continue
                c = np.empty(3)
                c[uvw], c[ax] = q.mean(0), h[0].mean()
                key = (*sorted((names[O[f]], names[O[g]])), *np.round(np.array([c[0], c[2], -c[1]]) / 4).astype(int).tolist(),
                       ('floor' if N[f, 2] > .5 else 'under' if N[f, 2] < -.5 else 'wall'))
                res[key][int(d >= FIGHT)] += s

rows = [dict(a=a, b=b, x=x * 4, y=y * 4, z=z * 4, kind=k, fight=round(v[0], 3), near=round(v[1], 3)) for (a, b, x, y, z, k), v in res.items()]
rows.sort(key=lambda r: -(r['fight'] + r['near']))
OUT.write_text(json.dumps(rows, indent=0), encoding='utf-8')
tot = defaultdict(lambda: [0., 0.])
for r in rows:
    k = r['a'] if r['a'].startswith('lmx_') else r['b']
    tot[k][0] += r['fight']
    tot[k][1] += r['near']
for k, v in sorted(tot.items(), key=lambda i: -i[1][0]):
    print(f'COPLANAR {k} fight {v[0]:.1f} m2, near {v[1]:.1f} m2')
