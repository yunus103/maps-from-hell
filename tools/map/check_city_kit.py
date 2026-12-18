"""Check module references, swappable windows and geometry totals without Blender."""
import argparse
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[2]
TILES = ROOT / 'public/map/besiktas/tiles'


def read_kit(path):
    with path.open('rb') as stream:
        magic, version, length, size, kind = struct.unpack('<4s4I', stream.read(20))
        assert magic == b'glTF' and version == 2 and length == path.stat().st_size and kind == 0x4e4f534a
        gltf = json.loads(stream.read(size))
    modules = {}
    for node in gltf['nodes']:
        name = node['name']
        assert name not in modules, name
        vertices = triangles = 0
        for part in gltf['meshes'][node['mesh']]['primitives']:
            attrs = part['attributes']
            assert {'POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0'} <= attrs.keys(), name
            count = gltf['accessors'][part['indices']]['count']
            assert count and count % 3 == 0, name
            triangles += count // 3
            vertices += gltf['accessors'][attrs['POSITION']]['count']
        modules[name] = triangles, vertices
    return modules, {m['name'] for m in gltf['materials']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path, nargs='?', default=ROOT / 'public/map/kit.glb')
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    modules, materials = read_kit(args.kit)
    assert {'M_Luleci', 'M_kit', 'M_signs', 'M_shadow', 'M_kit2'} <= materials
    manifest = json.loads((TILES/'manifest.json').read_text())
    needed = set(manifest['modules'])
    needed.update(['K_simit_cart', 'K_ground_w8_turquoise_e', 'K_facade_w8_f3_turquoise_c'])
    for name in manifest['modules']:
        if name.startswith('K_facade_w') and not name.endswith('_c'):
            needed.update(name[:-1]+suffix for suffix in 'abd')
    assert not needed.difference(modules), sorted(needed.difference(modules))
    for label, current in [('triangles', 0), ('vertices', 1)]:
        print(label, sum(row[current] for row in modules.values()))
    print('modules', len(modules), 'bytes', args.kit.stat().st_size)
    if args.baseline:
        old, _ = read_kit(args.baseline)
        assert not old.keys() - modules.keys(), old.keys() - modules.keys()
        print('restored modules', sorted(modules.keys() - old.keys()))
        print('changed triangle counts', sum(modules[k][0] != old[k][0] for k in old))


if __name__ == '__main__':
    main()
