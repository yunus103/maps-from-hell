"""Packs the pedestrians (public/models/people/people_m.glb, people_f.glb) in place: Draco meshes, clips without the
channels that stand still. pedRig.ts bakes the clips into a texture at load, so the nodes' own pose is free: it takes the
value most clips hold. Run after assets/raw/people/build/build_people.py:
  python tools/models/pack_people.py [folder with the built files] [--out public/models/people]
"""
from collections import Counter

from pack_lib import *

BITS = (14, 9, 12, 8, 12)
STILL = 1e-5  # a channel that moves less is constant

argv = sys.argv[1:]
out = Path(argv.pop(argv.index('--out') + 1) if '--out' in argv else ROOT / 'public/models/people')
argv = [a for a in argv if a != '--out']
src = Path(argv[0]) if argv else out

for rig in 'mf':
    path = src / f'people_{rig}.glb'
    g = T.Glb(path)
    doc = g.doc
    assert T.DRACO not in doc.get('extensionsUsed', []), f'{path.name} is already packed: pass the folder with the built files'
    w = Writer(**{k: doc[k] for k in ('scene', 'scenes', 'nodes', 'skins', 'materials')}, meshes=[], animations=[])
    for skin in w.doc['skins']:
        skin['inverseBindMatrices'] = w.raw(accessor(g, skin['inverseBindMatrices']))
    for m in w.doc['materials']:  # the game goes by the names
        m.pop('doubleSided', None)
        m.pop('pbrMetallicRoughness', None)
    for mesh in doc['meshes']:
        prims = []
        for p in mesh['primitives']:
            attrs = {k: accessor(g, i) for k, i in p['attributes'].items()}
            attrs['WEIGHTS_0'] = attrs['WEIGHTS_0'].astype(np.float32)
            prims.append({**w.draco(attrs, accessor(g, p['indices']).reshape(-1, 3), BITS), 'material': p['material']})
        w.doc['meshes'].append({'name': mesh['name'], 'primitives': prims})

    clips = []
    for a in doc['animations']:
        chans = {}
        for c in a['channels']:
            s = a['samplers'][c['sampler']]
            chans[c['target']['node'], c['target']['path']] = (accessor(g, s['input'])[:, 0], accessor(g, s['output']), s.get('interpolation', 'LINEAR'))
        clips.append((a['name'], chans))
    held = {}
    for _, chans in clips:
        for key, (_, v, _) in chans.items():
            if np.ptp(v, axis=0).max() < STILL:
                held.setdefault(key, []).append(tuple(np.round(v[0], 6).tolist()))
    rest = {key: Counter(v).most_common(1)[0][0] for key, v in held.items()}
    for (node, prop), v in rest.items():
        w.doc['nodes'][node].pop('matrix', None)
        w.doc['nodes'][node][prop] = list(v)
    shared = {}

    def pooled(a, **how):
        key = (a.dtype, a.shape, a.tobytes())
        if key not in shared:
            shared[key] = w.raw(a, **how)
        return shared[key]

    for name, chans in clips:
        end = max(t[-1] for t, _, _ in chans.values())
        samplers, channels = [], []
        for (node, prop), (t, v, how) in chans.items():
            still = np.ptp(v, axis=0).max() < STILL
            if still and np.abs(v[0] - rest[node, prop]).max() < 2 * STILL:
                continue
            if still:
                t, v = np.array([0, end], np.float32), v[[0, 0]]
            if prop == 'rotation':
                v = np.round(v / np.linalg.norm(v, axis=1, keepdims=True) * 32767).astype(np.int16)
            samplers.append({'input': pooled(t[:, None].astype(np.float32), bounds=True), 'output': pooled(v, normalized=v.dtype == np.int16),
                             **({'interpolation': how} if how != 'LINEAR' and not still else {})})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': node, 'path': prop}})
        # The clip's length is its longest track's.
        assert any(abs(chans[c['target']['node'], c['target']['path']][0][-1] - end) < 1e-6 for c in channels)
        w.doc['animations'].append({'name': name, 'samplers': samplers, 'channels': channels})
        print(name, len(channels), end=', ')
    w.save(out / path.name)
