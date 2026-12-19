"""Patch individual dressed-scene meshes in both game exports.

blender -b assets/raw/map/besiktas/besiktas_dressed.blend --python-exit-code 1 \
    -P tools/map/polish_blocks.py -- C:/staging/besiktas

Writes only changed GLBs and tiles/manifest.json to the given staging tree.
The independent stadium repair, collisions and neighbouring compressed meshes
must survive. Do not run a full city export over the game files here.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import bpy

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'public/map/besiktas'
sys.path.insert(0, str(ROOT/'assets/raw/map/kit'))
sys.path.insert(0, str(Path(__file__).parent))
import export_tiles
from quayside import rebuild_quay, fishing_pier
from courtyard_gardens import courtyard_gardens, ihlamurdere_bend
from waterfront_fronts import campus, terminal

DRACO = 'KHR_draco_mesh_compression'


def read_glb(path):
    data = path.read_bytes()
    magic, version, size, n, kind = struct.unpack_from('<5I', data)
    assert (magic, version, size, kind) == (0x46546C67, 2, len(data), 0x4E4F534A)
    assert struct.unpack_from('<2I', data, 20+n) == (size-28-n, 0x004E4942)
    doc = json.loads(data[20:20+n])
    assert len(doc['buffers']) == 1
    blob = data[28+n:]
    views = []
    for view in doc['bufferViews']:
        start = view.get('byteOffset', 0)
        end = start + view['byteLength']
        assert end <= len(blob) and view['buffer'] == 0
        views.append(blob[start:end])
    return doc, views


def write_glb(path, doc, views):
    blob = bytearray()
    for view, data in zip(doc['bufferViews'], views, strict=True):
        view.update(byteOffset=len(blob), byteLength=len(data))
        blob.extend(data)
        blob.extend(b'\0' * (-len(blob) % 4))
    doc['buffers'][0]['byteLength'] = len(blob)
    js = json.dumps(doc, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('wb') as f:
        f.write(struct.pack('<5I', 0x46546C67, 2, 28+len(js)+len(blob), len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack('<2I', len(blob), 0x004E4942))
        f.write(blob)


def primitive(doc, name):
    node, = [n for n in doc['nodes'] if n.get('name') == name]
    assert not {'matrix', 'translation', 'rotation', 'scale'}.intersection(node)
    item, = doc['meshes'][node['mesh']]['primitives']
    assert doc['materials'][item['material']]['name'] == 'M_kit'
    assert item.get('mode', 4) == 4
    assert set(item['attributes']) == {'POSITION', 'NORMAL', 'COLOR_0', 'TEXCOORD_0'}
    return item


def add_border_piece(doc, views, name, template):
    # A wider coping can put a sliver past the original tile boundary.
    # Allocate fresh slots rather than modifying a neighbour's buffers.
    item = deepcopy(template)
    item['material'] = next(i for i, m in enumerate(doc['materials']) if m.get('name') == 'M_kit')
    item['extensions'][DRACO]['bufferView'] = len(views)
    doc['bufferViews'].append({'buffer': 0})
    views.append(b'')
    item['indices'] = len(doc['accessors'])
    doc['accessors'].append({'count': 0})
    for attr in item['attributes']:
        item['attributes'][attr] = len(doc['accessors'])
        doc['accessors'].append({})
    doc['scenes'][doc.get('scene', 0)]['nodes'].append(len(doc['nodes']))
    doc['nodes'].append({'mesh': len(doc['meshes']), 'name': name})
    doc['meshes'].append({'name': name, 'primitives': [item]})


def patch(source, replacement, names, dest, tile):
    doc, views = read_glb(source)
    new, chunks = replacement
    changed = set()
    delta = 0
    for name, part in names.items():
        b = primitive(new, part)
        if not any(n.get('name') == name for n in doc['nodes']):
            assert tile and DRACO in doc['extensionsUsed'], (source, name)
            add_border_piece(doc, views, name, b)
        a = primitive(doc, name)
        av, bv = a['extensions'][DRACO], b['extensions'][DRACO]
        assert av['attributes'] == bv['attributes']
        assert av['bufferView'] not in changed
        changed.add(av['bufferView'])
        views[av['bufferView']] = chunks[bv['bufferView']]
        delta += (new['accessors'][b['indices']]['count'] - doc['accessors'][a['indices']]['count']) // 3
        for attr, index in dict(a['attributes'], indices=a['indices']).items():
            other = b['indices'] if attr == 'indices' else b['attributes'][attr]
            acc = new['accessors'][other]
            assert 'bufferView' not in acc and 'bufferView' not in doc['accessors'][index]
            doc['accessors'][index] = acc
            if tile and attr == 'POSITION':
                lo, hi = acc['min'], acc['max']
                bounds = tile['bounds']
                for i in range(3):
                    bounds[i] = min(bounds[i], round(lo[i], 3))
                    bounds[i+3] = max(bounds[i+3], round(hi[i], 3))
    write_glb(dest, doc, views)
    # Unrelated meshes, including any uncompressed stadium patches, are
    # carried over byte-for-byte. Verify the actual written container.
    check, payloads = read_glb(dest)
    assert check == doc and payloads == views
    return delta


def export(path, objs):
    # Same settings as CITY_GLB in export_city (that module runs on import).
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
        export_apply=True, export_materials='EXPORT', export_cameras=False, export_lights=False,
        export_texcoords=True, export_normals=True, export_vertex_color='ACTIVE',
        export_image_format='NONE', export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6, export_draco_position_quantization=16,
        export_draco_normal_quantization=10, export_draco_texcoord_quantization=12,
        export_draco_color_quantization=8)


def main(source, dest, tmp):
    objects = [rebuild_quay(), fishing_pier(), ihlamurdere_bend(), courtyard_gardens(), campus(), terminal()]
    coll = bpy.data.collections.new('Polished')
    scratch = bpy.data.collections.new('Pieces')
    bpy.context.scene.collection.children.link(scratch)
    for ob in objects:
        coll.objects.link(ob)
    # Cut with the main exporter's exact border convention, then pack all
    # pieces into a temporary GLB to avoid walking the scene once per tile.
    area = export_tiles.cut_area_check(coll.name)
    per_tile, cuts, _ = export_tiles.cut_collection(coll.name)
    cut_area = sum(export_tiles.tri_area(f) for _, bm in cuts.values() for f in bm.faces)
    assert abs(cut_area-area) < max(.1, area*.0001), (cut_area, area)
    cn = {n: export_tiles.corner_normals(bm, o) if any(p.use_smooth for p in o.data.polygons) else None
          for n, (o, bm) in cuts.items()}
    groups = {'city': {o.name: o.name for o in objects}}
    for key, parts in sorted(per_tile.items()):
        for name, faces in parts:
            if name == 'city_sidewalk' and key != '-1_-2':
                continue  # preserve all other compressed pavement exactly
            ob, bm = cuts[name]
            ref = name+'@'+key
            part = export_tiles.piece(ref, ob, ref, bm, faces, len(faces) == len(bm.faces), cn[name], scratch)
            groups.setdefault(key, {})[name] = part.name
    assert 'city_sidewalk' in groups['-1_-2']
    for _, bm in cuts.values():
        bm.free()
    for ob in objects:
        scratch.objects.link(ob)
    for lc in bpy.context.view_layer.layer_collection.children:
        if lc.collection != scratch:
            lc.exclude = True
    export(tmp/'parts.glb', list(scratch.objects))
    replacement = read_glb(tmp/'parts.glb')
    assert len(replacement[0]['meshes']) == sum(map(len, groups.values()))
    manifest = json.loads((source/'tiles/manifest.json').read_bytes())
    by_key = {tile['key']: tile for tile in manifest['tiles']}
    total = 0
    for key, names in groups.items():
        if key == 'city':
            patch(source/'city.glb', replacement, names, dest/'city.glb', None)
        else:
            path = 'tiles/' + key + '.glb'
            total += patch(source/path, replacement, names, dest/path, by_key[key])
    # Count what is actually loaded, including the independent stadium
    # wall which is appended after the original manifest was written.
    for tile in by_key.values():
        if tile['hasGlb']:
            key = tile['key']
            base = dest if key in groups else source
            tile['tris'] = export_tiles.glb_tris(base/'tiles'/(key+'.glb'))
    (dest/'tiles/manifest.json').write_bytes(json.dumps(manifest, separators=(',', ':')).encode())
    print('Patched', len(groups), 'GLBs. Tile triangle delta', total)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('dest', type=Path)
    args.add_argument('--source', default=SOURCE, type=Path)
    opts = args.parse_args(sys.argv[sys.argv.index('--')+1:])
    with TemporaryDirectory() as folder:
        main(opts.source, opts.dest, Path(folder))
