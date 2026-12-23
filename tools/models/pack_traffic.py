"""Adds distance LODs (<name>_lod1, <name>_lod2) to the traffic vehicles (public/models/traffic/*.glb), in place, and joins
their parts by what agentMesh.ts tells apart: `paint` (tinted per car), `lamp` (glows at night), `body` (the rest). Run after
assets/raw/vehicles/build_traffic.py:
  python tools/models/pack_traffic.py [folder with the built files] [--out public/models/traffic]
"""
from pack_lib import *

# share of the triangles to aim for, largest error (m); agentMesh.ts shows them from LOD_DIST on, where a pixel is wider
LODS = ((.35, .012), (.1, .04))
WEIGHTS = (.02, .02, .02, .15, .15, .15)  # normal, colour, against metres
BITS = (13, 8, 8, 9, 8)

argv = sys.argv[1:]
out = Path(argv.pop(argv.index('--out') + 1) if '--out' in argv else ROOT / 'public/models/traffic')
argv = [a for a in argv if a != '--out']
src = Path(argv[0]) if argv else out

for path in sorted(src.glob('*.glb')):
    g = T.Glb(path)
    (name, nd), = [*g.nodes()][:1]
    assert len([*g.nodes()]) == 1, f'{path.name} is already packed: pass the folder with the built files'
    kinds = ('body', 'paint', 'lamp')
    A, I, kind, base = [], [], [], 0
    for p in g.prims(nd):
        m = g.read(p)
        A.append(np.concatenate([m.P, m.N, m.C[:, :3] / 65535], 1))
        I.append(m.I + base)
        kind.append(np.full(len(m.P), kinds.index(m.mat) if m.mat in kinds else 0))
        base += len(m.P)
    A, I, kind = np.concatenate(A).astype(np.float32), np.concatenate(I), np.concatenate(kind)
    w = Writer(materials=[{'name': k} for k in kinds])

    def add(n, tri):
        prims = []
        for k in range(len(kinds)):
            t = tri[kind[tri[:, 0]] == k]
            if len(t):
                a, idx = compact({'a': A}, t)
                a = a['a']
                prims.append({**w.draco({'POSITION': a[:, :3], 'NORMAL': a[:, 3:6], 'COLOR_0': np.round(a[:, 6:] * 65535).astype(np.uint16)}, idx, BITS), 'material': k})
        w.add(n, prims)
        return len(tri)

    sizes = [add(name, I)]
    for i, (share, error) in enumerate(LODS, 1):
        sizes.append(add(f'{name}_lod{i}', simplify(A[:, :3], A[:, 3:], WEIGHTS, I, len(I) * share, error, options=['Prune'])))
    print(name, sizes)
    w.save(out / path.name)
