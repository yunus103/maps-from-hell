"""Packs the backdrop for the web: public/map/besiktas/skyline_mid.glb (3D shores) and skyline.glb (far ribbons), in place.
Run after assets/raw/map/skyline/build_skyline_besiktas.py and landmarks/galata/far_standin.py:
  python tools/models/pack_skyline.py [folder with the built files] [--out public/map/besiktas]

Takes about 20 minutes. The mid layer is only ever seen from the streets, so the triangles no viewpoint there can see (back walls, houses behind
houses; visible.py) go. The rest is cut into cells (mid_<n>) that backdrop.ts draws as one batch with only the cells in
view; cells of windows and other things laid on a wall come after all the walls, since the depth buffer cannot tell them
apart at that distance and the later one wins. All Draco.
"""
import subprocess
import tempfile

from pack_lib import *

CELL = 260  # m
STEP = 70  # m between viewpoints along a street
SIDE = 9  # m either side of the middle of the street
HEIGHTS = (2, 7)  # m over the street: the chase camera
HIGH = (25, 60)  # m: cutscenes and the title, every HIGH_STEP-th viewpoint
HIGH_STEP = 4
WATER = -1.2  # m: backdrop.ts puts the skyline group at the water level
BITS = (18, 10, 12, 10, 8)
PUSH = 0.2  # m: such things move this much further off their wall, 145 m away at the nearest
LAID_ON = 0.6  # m: what sits this close in front of a parallel face is painted on it (windows, doors, bands)

argv = sys.argv[1:]
out = Path(argv.pop(argv.index('--out') + 1) if '--out' in argv else ROOT / 'public/map/besiktas')
argv = [a for a in argv if a != '--out']
src = Path(argv[0]) if argv else out


def eyes():
    city, pts = json.loads((ROOT / 'public/map/besiktas/city.json').read_text(encoding='utf8')), []
    for e in city['edges']:
        p = np.array(e['pts'], float)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        at = np.linspace(0, s[-1], max(2, int(s[-1] / STEP) + 1))
        q = np.stack([np.interp(at, s, p[:, k]) for k in range(3)], 1)
        d = np.gradient(q, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None] + 1e-9
        q += np.stack([d[:, 2], 0 * at, -d[:, 0]], 1) * np.where(np.arange(len(at)) % 2, SIDE, -SIDE)[:, None]
        pts.append(q)
    p = np.concatenate(pts) - [0, WATER, 0]
    all_ = [p + [0, h, 0] for h in HEIGHTS] + [p[::HIGH_STEP] + [0, h, 0] for h in HIGH]
    e = np.concatenate(all_)
    return np.random.default_rng(1).permutation(e)


def seen(tris):
    blender = Path(T.glob.glob('C:/Program Files/Blender Foundation/Blender */blender.exe')[-1])
    with tempfile.TemporaryDirectory() as d:
        np.savez(f'{d}/in.npz', tris=tris, eyes=eyes())
        subprocess.run([str(blender), '--background', '--factory-startup', '--python-exit-code', '1', '--python', str(HERE / 'visible.py'),
                        '--', f'{d}/in.npz', f'{d}/out.npy'], check=True)
        return np.load(f'{d}/out.npy')


def layers(tris, cell):
    """0 for walls, 1 for what is laid on them, 2 for what is laid on that ..."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    area = np.linalg.norm(n, axis=1)
    n /= area[:, None] + 1e-12
    lo, hi, mid = tris.min(1), tris.max(1), tris.mean(1)
    under = [[] for _ in tris]
    for c in np.unique(cell, axis=0):
        a = np.flatnonzero((cell == c).all(1))
        b = np.flatnonzero(((hi >= lo[a].min(0) - LAID_ON) & (lo <= hi[a].max(0) + LAID_ON)).all(1))
        d = np.einsum('ijk,jk->ij', mid[a][:, None] - tris[b, 0][None], n[b])
        near = (n[a] @ n[b].T > 0.98) & (d > 0.002) & (d < LAID_ON)
        for i, j in zip(*np.nonzero(near)):
            t, q = tris[b[j]], mid[a[i]] - n[b[j]] * d[i, j]
            if all(np.cross(t[(k + 1) % 3] - t[k], q - t[k]) @ n[b[j]] >= 0 for k in range(3)):
                under[a[i]].append(b[j])
    level = np.zeros(len(tris), int)
    for _ in range(6):
        level = np.array([1 + level[u].max() if u else 0 for u in under])
    return level


def attrs(m):
    return {'POSITION': m.P, 'NORMAL': m.N, 'COLOR_0': m.C[:, :3]}


g = T.Glb(src / 'skyline_mid.glb')
assert 'mid_0' not in [n for n, _ in g.nodes()], 'already packed: pass the folder with the built files'
meshes = {n: (nd, g.read(g.prims(nd)[0])) for n, nd in g.nodes()}
solid = [n for n in meshes if n.startswith('skyline_')]
parts = [meshes[n][1] for n in (*solid, 'mid_lights')]
base = np.cumsum([0] + [len(m.P) for m in parts])
A = {k: np.concatenate([attrs(m)[k] for m in parts]) for k in ('POSITION', 'NORMAL', 'COLOR_0')}
I = np.concatenate([m.I + b for m, b in zip(parts, base)])
keep = seen(A['POSITION'][I])
light = I[:, 0] >= base[-2]
print('mid', (~light).sum(), '->', (keep & ~light).sum(), 'lights', light.sum(), '->', (keep & light).sum())
w = Writer(materials=[{'name': 'mid'}, {'name': 'mid_lights'}])
cell = np.floor(A['POSITION'][I].mean(1)[:, [0, 2]] / CELL).astype(int)
on = np.zeros(len(I), int)
shown = np.flatnonzero(keep)
on[shown] = layers(A['POSITION'][I[shown]].astype(float), cell[shown])
print('laid on a wall', np.bincount(on[shown]), 'lights', np.bincount(on[keep & light]))
out_by = np.zeros(len(A['POSITION']), np.float32)
np.maximum.at(out_by, I[shown].reshape(-1), np.repeat(on[shown], 3))
A['POSITION'] = A['POSITION'] + A['NORMAL'] * out_by[:, None] * np.float32(PUSH)
key = np.c_[on, cell]
groups = np.unique(key[keep & ~light], axis=0)
for i, c in enumerate(groups):
    a, idx = compact(A, I[keep & ~light & (key == c).all(1)])
    w.add(f'mid_{i}', [{**w.draco(a, idx, BITS), 'material': 0}])
a, idx = compact(A, I[keep & light])
w.add('mid_lights', [{**w.draco(a, idx, BITS), 'material': 1}])
nd, m = meshes['galata_far']
w.add('galata_far', [{**w.draco(attrs(m), m.I, BITS), 'material': 0}], **{k: nd[k] for k in ('translation', 'rotation', 'scale') if k in nd})
print(len(groups), 'cells')
w.save(out / 'skyline_mid.glb')

g = T.Glb(src / 'skyline.glb')
w = Writer(materials=[{'name': m['name']} for m in g.doc['materials']])
for n, nd in g.nodes():
    p = g.prims(nd)[0]
    m = g.read(p)
    w.add(n, [{**w.draco({'POSITION': m.P, 'COLOR_0': m.C[:, :3]}, m.I, BITS), 'material': p['material']}],
          **{k: nd[k] for k in ('translation', 'rotation', 'scale') if k in nd})
w.save(out / 'skyline.glb')
