"""Check streamed geometry, placement parity and optional pre-polish invariants.

python -B tools/map/check_city_polish.py [--baseline C:/backup/map/besiktas]
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[2]
DRACO = 'KHR_draco_mesh_compression'
EDITED = {'lm_karakoy_fascia', 'city_piers', 'city_courtyards', 'lm_msgsu', 'lm_galataport'}


def read(path):
    return json.loads(path.read_bytes())


def placement(rec):
    return json.dumps(rec, sort_keys=True, separators=(',', ':'))


def geometry(path, original):
    data = path.read_bytes()
    magic, version, size, n, kind = struct.unpack_from('<4s4I', data)
    assert (magic, version, size, kind) == (b'glTF', 2, len(data), 0x4E4F534A), path
    doc = json.loads(data[20:20+n])
    parts = {}
    triangles = 0
    for view in doc['bufferViews']:
        start = view.get('byteOffset', 0)
        assert start % 4 == 0 and start+view['byteLength'] <= size-n-28, path
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        for ix, part in enumerate(doc['meshes'][node['mesh']]['primitives']):
            count = doc['accessors'][part['indices']]['count']
            assert count > 0 and count % 3 == 0
            triangles += count//3
            attrs = part['attributes']
            assert {'POSITION', 'NORMAL', 'COLOR_0', 'TEXCOORD_0'} <= attrs.keys(), (path, node['name'])
            acc = [doc['accessors'][i] for i in [*attrs.values(), part['indices']]]
            assert len({a['count'] for a in acc[:-1]}) == 1, path
            if node['name'] in EDITED or (node['name'] == 'city_sidewalk' and path.stem in ('city', '-1_-2')):
                continue
            compressed = part.get('extensions', {}).get(DRACO)
            ids = [compressed['bufferView']] if compressed else [a['bufferView'] for a in acc]
            payloads = []
            for i in ids:
                view = doc['bufferViews'][i]
                start = 28+n+view.get('byteOffset', 0)
                payloads.append(data[start:start+view['byteLength']])
            parts[node['name'], ix] = (part, acc, payloads)
    if original:
        _, before = geometry(original, None)
        assert parts == before, f'unrelated geometry changed in {path}'
    return triangles, parts


def main(folder, base):
    tiles = folder/'tiles'
    layout = read(folder/'city_layout.json')
    manifest = read(tiles/'manifest.json')
    far = read(tiles/'far.json')
    names = layout['modules']
    assert manifest['modules'] == names
    instances = Counter(placement(p) for p in layout['instances'])
    streamed = Counter(placement(p) for p in far['fillers'])
    streamed.update(placement(b['lod']) for b in far['buildings'] if b['lod'])
    if base:
        for key in ('city_col.glb', 'tiles/far.json', 'tiles/base.glb'):
            assert (folder/key).read_bytes() == (base/key).read_bytes(), key
        old = read(base/'city_layout.json')
        assert old['buildings'] == layout['buildings'] and old['modules'] == names
        changed = 0
        for a, b in zip(old['instances'], layout['instances'], strict=True):
            if a != b:
                assert dict(a, p=b['p'], r=b['r']) == b, (a, b)
                changed += 1
        print('Adjusted transforms', changed)
    triangles = 0
    for tile in manifest['tiles']:
        key = tile['key']
        data = read(tiles/(key+'.json'))
        records = data['placements']
        assert data['key'] == key and len(records) == tile['instances']
        for rec in records:
            assert 0 <= rec['m'] < len(names)
            assert abs(math.hypot(*rec['r'])-1) < .00003, (key, rec)
            if 'b' in rec:
                assert far['buildings'][rec['b']]['tile'] == key, rec
            else:
                cell = tuple(math.floor(rec['p'][i]/manifest['size']) for i in (0, 2))
                assert cell == (tile['ix'], tile['iz']), rec
        streamed.update(map(placement, records))
        if base:
            prev = read(base/'tiles'/(key+'.json'))
            assert dict(prev, placements=records) == data, f'graph or anchors changed in {key}'
            if tile['hasCol']:
                col = key+'_col.glb'
                assert (tiles/col).read_bytes() == (base/'tiles'/col).read_bytes(), col
        if tile['hasGlb']:
            name = key+'.glb'
            n, _ = geometry(tiles/name, base/'tiles'/name if base else None)
            assert n == tile['tris'], (key, tile['tris'], n)
            triangles += n
    assert streamed == instances, (sum((streamed-instances).values()), sum((instances-streamed).values()))
    mono, _ = geometry(folder/'city.glb', base/'city.glb' if base else None)
    print(len(manifest['tiles']), 'cells,', sum(instances.values()), 'placements matched')
    print('Geometry triangles', triangles, 'streamed and', mono, 'monolithic')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, default=ROOT/'public/map/besiktas')
    parser.add_argument('--baseline', type=Path)
    opts = parser.parse_args()
    main(opts.folder, opts.baseline)
