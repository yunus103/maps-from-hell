"""Splice rebuilt signature landmarks into the Beşiktaş/Karaköy game files without a full city export.

blender -b assets/raw/map/besiktas/besiktas_dressed.blend --python-exit-code 1 \
    -P tools/map/patch_landmarks.py -- <group> [<group> ...] [--source DIR] [--dest DIR]

A full export from the dressed scene would drop the later passes baked into public/map/besiktas (polish_blocks,
ground_contacts, the stadium gore patch, the kit finish). So this tool starts from a pristine copy of the shipped
map (--source, default assets/raw/map/landmarks/_baseline/public/map/besiktas: `git archive` of the commit the
pass started from), copies it over --dest (default public/map/besiktas) and applies EVERY listed group in one go,
so a run is a pure function of (baseline, groups) and re-running with one more group is how groups go in one at a
time. Per group (assets/raw/map/landmarks/<group>/<group>.blend + patch.json, see tools/map/lm_lib.py):
  CITY      nodes named in patch.replace are deleted from every tile glb and city.glb (unused mesh data pruned);
            LM_VIS objects are cut on the 128 m grid exactly like export_tiles and added as new nodes (Draco, same
            settings), whole objects into city.glb.
  COL       the dressed scene's COL_landmarks / COL_arcade_landmarks lose the pieces inside col_clear (and inside the
            footprints of the replaced objects), COL_bld_* the boxes inside bld_clear; the edited objects are re-cut
            and replace their nodes; LM_COL objects are added as new COL_landmarks_* nodes. Each edited object is
            first checked against the baseline tiles (same triangles per tile), so a scene that drifted from the
            shipped files stops the run.
  layout    kit buildings with their centre inside bld_clear lose every placement (tile json, city_layout.json) and
            their far stand-in; loose placements inside bld_clear go too. A building holding a pickup/door anchor's
            door is never removed (the run stops). dress_clear [{poly, kinds}] drops loose placements whose module
            name starts with one of kinds (e.g. a kit railing standing in a rebuilt balustrade).
  faces     face_clear [{object, poly, vertical}] drops faces of a shipped CITY mesh with their centre inside poly
            (only near-vertical ones with vertical: true). The baseline's own meshes are decoded and edited, so passes
            baked in after the dressed scene stay as shipped; only the nodes that lose faces are rewritten.
  far       city_ground (base.glb, city.glb) loses its far-piece faces above the ground inside far_clear; LM_FAR
            objects are merged into it.
  anchors   patch.anchors (signature anchors for new places) are added to the tile of their position.
Everything else in the files stays byte-identical. The manifest's tris and bounds follow the changed tiles.
"""
import argparse
import json
import math
import os
import shutil
import struct
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
LM = ROOT / 'assets/raw/map/landmarks'
sys.path.insert(0, str(Path(__file__).parent))
import export_tiles as ET  # noqa: E402

DRACO = 'KHR_draco_mesh_compression'
DRACO_KW = dict(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                export_draco_normal_quantization=10, export_draco_texcoord_quantization=12,
                export_draco_color_quantization=8)
EDIT_COL = ('COL_landmarks', 'COL_arcade_landmarks')


# ---------------------------------------------------------------- glb containers
def read_glb(path):
    data = Path(path).read_bytes()
    magic, version, size, n, kind = struct.unpack_from('<5I', data)
    assert (magic, version, size, kind) == (0x46546C67, 2, len(data), 0x4E4F534A), path
    doc = json.loads(data[20:20 + n])
    blob = data[28 + n:]
    views = []
    for view in doc.get('bufferViews', []):
        start = view.get('byteOffset', 0)
        views.append(blob[start:start + view['byteLength']])
    return doc, views


def write_glb(path, doc, views):
    blob = bytearray()
    for view, data in zip(doc['bufferViews'], views, strict=True):
        view.update(byteOffset=len(blob), byteLength=len(data))
        blob.extend(data)
        blob.extend(b'\0' * (-len(blob) % 4))
    doc['buffers'] = [{'byteLength': len(blob)}]
    js = json.dumps(doc, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'wb') as f:
        f.write(struct.pack('<5I', 0x46546C67, 2, 28 + len(js) + len(blob), len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack('<2I', len(blob), 0x004E4942))
        f.write(blob)


def empty_doc(template):
    return {'asset': deepcopy(template['asset']), 'extensionsUsed': [DRACO], 'extensionsRequired': [DRACO],
            'scene': 0, 'scenes': [{'name': 'Scene', 'nodes': []}], 'nodes': [], 'meshes': [], 'accessors': [],
            'bufferViews': [], 'buffers': [{'byteLength': 0}]}


def node_names(doc):
    return [doc['nodes'][i].get('name') for i in doc['scenes'][doc.get('scene', 0)]['nodes']]


def prune(doc, views, drop):
    """Removes the scene's top-level nodes named in drop, then every mesh / accessor / view / material left unused."""
    sc = doc['scenes'][doc.get('scene', 0)]
    sc['nodes'] = [i for i in sc['nodes'] if doc['nodes'][i].get('name') not in drop]
    keep_nodes, stack = [], list(sc['nodes'])
    while stack:
        i = stack.pop()
        keep_nodes.append(i)
        stack += doc['nodes'][i].get('children', [])
    nmap = {o: k for k, o in enumerate(sorted(keep_nodes))}
    meshes = sorted({doc['nodes'][i]['mesh'] for i in nmap if 'mesh' in doc['nodes'][i]})
    mmap = {o: k for k, o in enumerate(meshes)}
    accs, mats, vws = set(), set(), set()
    for m in meshes:
        for p in doc['meshes'][m]['primitives']:
            accs.update(p['attributes'].values())
            if 'indices' in p:
                accs.add(p['indices'])
            if 'material' in p:
                mats.add(p['material'])
            if DRACO in p.get('extensions', {}):
                vws.add(p['extensions'][DRACO]['bufferView'])
    for a in accs:
        if 'bufferView' in doc['accessors'][a]:
            vws.add(doc['accessors'][a]['bufferView'])
    amap = {o: k for k, o in enumerate(sorted(accs))}
    vmap = {o: k for k, o in enumerate(sorted(vws))}
    tmap = {o: k for k, o in enumerate(sorted(mats))}
    nodes = []
    for o in sorted(nmap):
        nd = deepcopy(doc['nodes'][o])
        if 'mesh' in nd:
            nd['mesh'] = mmap[nd['mesh']]
        if 'children' in nd:
            nd['children'] = [nmap[c] for c in nd['children']]
        nodes.append(nd)
    new_meshes = []
    for o in meshes:
        me = deepcopy(doc['meshes'][o])
        for p in me['primitives']:
            p['attributes'] = {k: amap[v] for k, v in p['attributes'].items()}
            if 'indices' in p:
                p['indices'] = amap[p['indices']]
            if 'material' in p:
                p['material'] = tmap[p['material']]
            if DRACO in p.get('extensions', {}):
                ext = p['extensions'][DRACO]
                ext['bufferView'] = vmap[ext['bufferView']]
        new_meshes.append(me)
    new_acc = []
    for o in sorted(accs):
        a = deepcopy(doc['accessors'][o])
        if 'bufferView' in a:
            a['bufferView'] = vmap[a['bufferView']]
        new_acc.append(a)
    doc['nodes'], doc['meshes'], doc['accessors'] = nodes, new_meshes, new_acc
    if 'materials' in doc:
        doc['materials'] = [doc['materials'][o] for o in sorted(mats)]
        if not doc['materials']:
            del doc['materials']
    doc['bufferViews'] = [doc['bufferViews'][o] for o in sorted(vws)]
    views[:] = [views[o] for o in sorted(vws)]
    sc['nodes'] = [nmap[i] for i in sc['nodes']]


def add_nodes(doc, views, src, src_views, picks):
    """Copies src's top-level nodes {src node name: new name} (meshes, Draco payloads, materials by name)."""
    by_name = {nd.get('name'): nd for nd in src['nodes']}
    for sname, name in picks.items():
        nd = by_name[sname]
        assert not {'matrix', 'translation', 'rotation', 'scale', 'children'}.intersection(nd), sname
        me = deepcopy(src['meshes'][nd['mesh']])
        me['name'] = name
        for p in me['primitives']:
            amap = {}
            for key in list(p['attributes'].values()) + [p['indices']]:
                if key not in amap:
                    a = deepcopy(src['accessors'][key])
                    assert 'bufferView' not in a, (sname, 'uncompressed primitive')
                    doc['accessors'].append(a)
                    amap[key] = len(doc['accessors']) - 1
            p['attributes'] = {k: amap[v] for k, v in p['attributes'].items()}
            p['indices'] = amap[p['indices']]
            ext = p['extensions'][DRACO]
            doc['bufferViews'].append({'buffer': 0})
            views.append(src_views[ext['bufferView']])
            ext['bufferView'] = len(doc['bufferViews']) - 1
            if 'material' in p:
                mat = src['materials'][p['material']]
                mats = doc.setdefault('materials', [])
                idx = next((i for i, m in enumerate(mats) if m.get('name') == mat.get('name')), None)
                if idx is None:
                    m = deepcopy(mat)
                    for k in ('pbrMetallicRoughness',):
                        m.get(k, {}).pop('baseColorTexture', None)
                    m.pop('normalTexture', None)
                    m.pop('emissiveTexture', None)
                    mats.append(m)
                    idx = len(mats) - 1
                    for e in m.get('extensions', {}):
                        if e not in doc.setdefault('extensionsUsed', []):
                            doc['extensionsUsed'].append(e)
                p['material'] = idx
        doc['meshes'].append(me)
        doc['nodes'].append({'mesh': len(doc['meshes']) - 1, 'name': name})
        doc['scenes'][doc.get('scene', 0)]['nodes'].append(len(doc['nodes']) - 1)


def tri_counts(doc):
    out = {}
    for i in doc['scenes'][doc.get('scene', 0)]['nodes']:
        nd = doc['nodes'][i]
        if 'mesh' in nd:
            out[nd.get('name')] = sum(doc['accessors'][p['indices']]['count'] // 3 for p in doc['meshes'][nd['mesh']]['primitives'])
    return out


def pos_bounds(doc, names):
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for i in doc['scenes'][doc.get('scene', 0)]['nodes']:
        nd = doc['nodes'][i]
        if nd.get('name') in names and 'mesh' in nd:
            for p in doc['meshes'][nd['mesh']]['primitives']:
                a = doc['accessors'][p['attributes']['POSITION']]
                lo = [min(x, y) for x, y in zip(lo, a['min'])]
                hi = [max(x, y) for x, y in zip(hi, a['max'])]
    return lo, hi


# ---------------------------------------------------------------- geometry helpers
def inside(pt, poly):
    x, y = pt
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def in_any(pt, polys):
    return any(inside(pt, p) for p in polys)


class Coverage:
    """1 m cells under an object's faces (seen from above), dilated by one cell: where its old collision stood."""

    def __init__(s):
        s.cells = set()

    def add(s, ob):
        mw = ob.matrix_world
        ob.data.calc_loop_triangles()
        for t in ob.data.loop_triangles:
            p = [(mw @ ob.data.vertices[i].co).xy for i in t.vertices]
            x0, x1 = math.floor(min(q.x for q in p)), math.floor(max(q.x for q in p))
            y0, y1 = math.floor(min(q.y for q in p)), math.floor(max(q.y for q in p))
            for ix in range(x0, x1 + 1):
                for iy in range(y0, y1 + 1):
                    if s._hit(p, ix, iy):
                        s.cells.update((ix + a, iy + b) for a in (-1, 0, 1) for b in (-1, 0, 1))

    @staticmethod
    def _hit(p, ix, iy):
        # the cell overlaps the triangle if one of its 5 sample points is inside or a corner lies in the cell
        if any(ix <= q.x < ix + 1 and iy <= q.y < iy + 1 for q in p):
            return True
        for sx, sy in ((0.5, 0.5), (0, 0), (1, 0), (0, 1), (1, 1)):
            x, y = ix + sx, iy + sy
            d = [(p[(k + 1) % 3].x - p[k].x) * (y - p[k].y) - (p[(k + 1) % 3].y - p[k].y) * (x - p[k].x) for k in range(3)]
            if all(v >= 0 for v in d) or all(v <= 0 for v in d):
                return True
        return False

    def __contains__(s, c):
        return (math.floor(c[0]), math.floor(c[1])) in s.cells


def canon_materials(objs):
    """Appended group scenes bring their own M_kit/M_lm/...: rebind every slot to the one named exactly so (the game
    binds materials by name), and make Col the active colour attribute (exported as COLOR_0)."""
    canon = {}
    for m in bpy.data.materials:
        base = m.name.split('.')[0]
        if base in ('M_kit', 'M_signs', 'M_kit2', 'M_shadow', 'M_lm') and (base not in canon or m.name == base):
            canon[base] = m
    if 'M_lm' in canon and canon['M_lm'].name != 'M_lm' and not canon['M_lm'].library:
        canon['M_lm'].name = 'M_lm'
    for o in objs:
        for slot in o.material_slots:
            if slot.material:
                base = slot.material.name.split('.')[0]
                assert base in canon, (o.name, slot.material.name)
                slot.material = canon[base]
        me = o.data
        if 'Col' in me.color_attributes:
            me.color_attributes.active_color_name = 'Col'
            me.color_attributes.render_color_index = me.color_attributes.find('Col')


def drop_components(ob, test):
    """Deletes the connected components of ob whose centroid passes test((x, y, z)). Returns faces removed."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    seen, dead = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        comp, stack = [], [f]
        seen.add(f.index)
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        vs = {v for g in comp for v in g.verts}
        c = sum((v.co for v in vs), Vector()) / len(vs)
        if test((c.x, c.y, c.z)):
            dead += comp
    n = len(dead)
    if dead:
        bmesh.ops.delete(bm, geom=dead, context='FACES')
    bm.transform(ob.matrix_world.inverted())
    bm.to_mesh(ob.data)
    bm.free()
    return n


def drop_faces(ob, test):
    """Deletes the faces of ob for which test(world centre, world normal) holds. Returns faces removed."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    mw = ob.matrix_world
    nm = mw.to_3x3()
    dead = [f for f in bm.faces if test(tuple(mw @ f.calc_center_median()), (nm @ f.normal).normalized())]
    n = len(dead)
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bm.to_mesh(ob.data)
    bm.free()
    return n


def face_test(rules):
    """drop_faces test for face_clear rules [(poly, walls only)]."""
    return lambda c, n: any(inside(c[:2], poly) and (not vert or abs(n.z) < 0.3) for poly, vert in rules)


def edit_shipped(doc, views, name, key, test, scratch):
    """Decodes node `name` of a baseline glb, drops the faces for which test(centre, normal) holds and leaves the rest
    in scratch as `name@key`. Returns (faces removed, that object's name, None when no face is left)."""
    d, v = deepcopy(doc), list(views)
    prune(d, v, {n for n in node_names(d) if n != name})
    d.pop('images', None)
    d.pop('textures', None)
    path = Path(TMP) / 'shipped.glb'
    write_glb(path, d, v)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    assert len(new) == 1 and new[0].type == 'MESH', (name, key, [o.name for o in new])
    ob, ref, made = new[0], f'{name}@{key}', None
    ob.data.transform(ob.matrix_world)
    ob.matrix_world.identity()
    ob.data.color_attributes.active_color_index = 0
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    keep = [f.index for f in bm.faces if not test(tuple(f.calc_center_median()), f.normal)]
    gone = len(bm.faces) - len(keep)
    if gone and keep:
        cn = [tuple(c.vector) for c in ob.data.corner_normals]
        made = ET.piece(ref, ob, ref, bm, keep, False, cn, scratch).name
        assert made == ref, (made, ref)
    bm.free()
    bpy.data.objects.remove(ob)
    return gone, made


def cut_counts(ob):
    """Triangles per tile key that export_tiles would give ob (for the drift check)."""
    bm = ET.cut(ob)
    out = {}
    for f in bm.faces:
        c = f.calc_center_median()
        k = ET.tkey(*ET.tile_of(c.x, -c.y))
        out[k] = out.get(k, 0) + 1
    bm.free()
    return out


# ---------------------------------------------------------------- export
def isolate(scratch):
    hidden = [lc for lc in bpy.context.view_layer.layer_collection.children if lc.collection != scratch and not lc.exclude]
    for lc in hidden:
        lc.exclude = True
    return hidden


def export(path, objs, materials, pos_bits):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
        export_materials='EXPORT' if materials else 'NONE', export_cameras=False, export_lights=False,
        export_texcoords=materials, export_normals=True, export_vertex_color='ACTIVE' if materials else 'NONE',
        export_image_format='NONE', export_draco_position_quantization=pos_bits, **DRACO_KW)


def pieces(objs, scratch, tag):
    """Cuts objs on the tile grid (export_tiles' rules). Returns ({key: {name: piece object name}}, [pieces])."""
    coll = bpy.data.collections.new('_cut_' + tag)
    bpy.context.scene.collection.children.link(coll)
    for o in objs:
        coll.objects.link(o)
    per_tile, cuts, _ = ET.cut_collection(coll.name)
    out, made = {}, []
    for key, parts in sorted(per_tile.items()):
        for name, faces in parts:
            ob, bm = cuts[name]
            smooth = any(p.use_smooth for p in ob.data.polygons)
            cn = ET.corner_normals(bm, ob) if smooth else None
            ref = f'{name}@{key}'
            made.append(ET.piece(ref, ob, ref, bm, faces, len(faces) == len(bm.faces), cn, scratch))
            out.setdefault(key, {})[ref] = name
    for _, bm in cuts.values():
        bm.free()
    for o in objs:
        coll.objects.unlink(o)
    bpy.data.collections.remove(coll)
    return out, made


def whole_copies(objs, scratch):
    made = {}
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        ref = o.name + '@city'
        c = bpy.data.objects.new(ref, me)
        me.name = ref
        scratch.objects.link(c)
        made[ref] = o.name
    return made


# ---------------------------------------------------------------- main
def load_group(group):
    path = LM / group / f'{group}.blend'
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ('LM_VIS', 'LM_COL', 'LM_FAR')]
    out = {}
    for c in dst.collections:
        if c is None:
            continue
        kind = c.name.split('.')[0]
        out[kind] = [o for o in c.objects if o.type == 'MESH' and len(o.data.polygons)]
        c.name = f'_{group}_{kind}'
    patch = json.loads((LM / group / 'patch.json').read_text(encoding='utf-8'))
    return out, patch


def main(groups, source, dest):
    assert source.resolve() != dest.resolve()
    sc = bpy.context.scene
    scratch = bpy.data.collections.new('_scratch')
    sc.collection.children.link(scratch)
    vis, col, far, replace, col_clear, bld_clear, far_clear, new_anchors = [], [], [], set(), [], [], [], []
    dress_clear, face_clear = [], []
    cover = Coverage()
    for g in groups:
        objs, patch = load_group(g)
        vis += objs.get('LM_VIS', [])
        col += objs.get('LM_COL', [])
        far += objs.get('LM_FAR', [])
        for name in patch.get('replace', []):
            ob = bpy.data.objects.get(name)
            assert ob is not None and name.startswith('lm_'), (g, name)
            replace.add(name)
            cover.add(ob)
        col_clear += [list(map(tuple, p)) for p in patch.get('col_clear', [])]
        bld_clear += [list(map(tuple, p)) for p in patch.get('bld_clear', [])]
        far_clear += [list(map(tuple, p)) for p in patch.get('far_clear', [])]
        new_anchors += patch.get('anchors', [])
        dress_clear += [(list(map(tuple, e['poly'])), tuple(e['kinds'])) for e in patch.get('dress_clear', [])]
        face_clear += [(e['object'], list(map(tuple, e['poly'])), e.get('vertical', False))
                       for e in patch.get('face_clear', [])]
        print(f'group {g}: {len(objs.get("LM_VIS", []))} vis, {len(objs.get("LM_COL", []))} col, '
              f'{len(objs.get("LM_FAR", []))} far, replaces {patch.get("replace", [])}')
    canon_materials(vis + far)
    new_vis = {o.name for o in vis}
    clash = new_vis & {o.name for o in bpy.data.collections['CITY'].objects}
    assert not clash and all(o.name.startswith('lmx_') for o in vis), clash
    assert all(o.name.startswith('COL_landmarks_') for o in col), [o.name for o in col]

    print('copying baseline ->', dest)
    shutil.copytree(source, dest, dirs_exist_ok=True)
    tiles = dest / 'tiles'
    manifest = json.loads((tiles / 'manifest.json').read_text())
    by_key = {t['key']: t for t in manifest['tiles']}
    far_json = json.loads((tiles / 'far.json').read_text())
    tile_json = {}

    def tj(key):
        if key not in tile_json:
            p = tiles / f'{key}.json'
            tile_json[key] = json.loads(p.read_text(encoding='utf-8')) if p.exists() else \
                {'version': ET.VERSION, 'key': key, 'placements': [], 'graph': {'nodes': [], 'edges': []}, 'anchors': []}
        return tile_json[key]

    # ---- layout: buildings and loose placements inside bld_clear
    doors = []
    for t in manifest['tiles']:
        for a in tj(t['key'])['anchors']:
            if a['type'] in ('pickup', 'door') and 'door' in a:
                doors.append((a['id'], (a['door'][0], -a['door'][2])))
    gone_b = {b for b, rec in enumerate(far_json['buildings']) if in_any((rec['c'][0], -rec['c'][1]), bld_clear)}

    def loose_gone(pl, modules):
        if 'b' in pl:
            return False
        pt = (pl['p'][0], -pl['p'][2])
        return in_any(pt, bld_clear) or any(modules[pl['m']].startswith(kinds) and inside(pt, poly)
                                            for poly, kinds in dress_clear)

    removed = 0
    if bld_clear or dress_clear:
        boxes = {}
        for t in manifest['tiles']:
            for pl in tj(t['key'])['placements']:
                if pl.get('b') in gone_b:
                    bx = boxes.setdefault(pl['b'], [math.inf, math.inf, -math.inf, -math.inf])
                    x, y = pl['p'][0], -pl['p'][2]
                    bx[:] = [min(bx[0], x), min(bx[1], y), max(bx[2], x), max(bx[3], y)]
        for b, (x0, y0, x1, y1) in boxes.items():
            for aid, (x, y) in doors:
                assert not (x0 - 1 <= x <= x1 + 1 and y0 - 1 <= y <= y1 + 1), f'building {b} holds the door of {aid}'
        for t in manifest['tiles']:
            d = tj(t['key'])
            keep = [pl for pl in d['placements'] if pl.get('b') not in gone_b and not loose_gone(pl, manifest['modules'])]
            removed += len(d['placements']) - len(keep)
            if len(keep) != len(d['placements']):
                d['placements'] = keep
                t['instances'] = len(keep)
        for b in gone_b:
            far_json['buildings'][b]['lod'] = None
        far_json['fillers'] = [f for f in far_json['fillers'] if not in_any((f['p'][0], -f['p'][2]), bld_clear)]
        lay_path = dest / 'city_layout.json'
        lay = json.loads(lay_path.read_text())
        keep_idx = [i for i, inst in enumerate(lay['instances'])
                    if inst.get('b') not in gone_b and not loose_gone(inst, lay['modules'])]
        imap = {o: k for k, o in enumerate(keep_idx)}
        lay['instances'] = [lay['instances'][i] for i in keep_idx]
        for b, rec in enumerate(lay.get('buildings', [])):
            rec['lod'] = imap.get(rec['lod'], -1) if rec['lod'] >= 0 else -1
        lay_path.write_text(json.dumps(lay, separators=(',', ':')))
    print(f'layout: {len(gone_b)} buildings, {removed} tile placements removed')

    # ---- anchors for new places
    for a in new_anchors:
        bx, by, bz = a['p']
        rec = {'id': a['id'], 'type': 'signature', 'p': [round(bx, 3), round(bz, 3), round(-by, 3)],
               'heading': a.get('heading', 0.0), 'name': {'en': a['name_en'], 'tr': a['name_tr']}, 'radius': a['radius']}
        key = ET.tkey(*ET.tile_of(bx, -by))
        d = tj(key)
        d['anchors'] = [x for x in d['anchors'] if x['id'] != a['id']] + [rec]

    # ---- collision: edit the dressed scene's objects (checked against the baseline first)
    colls = {}
    for t in manifest['tiles']:
        if t['hasCol']:
            colls[t['key']] = read_glb(tiles / f'{t["key"]}_col.glb')
    base_counts = {}
    for key, (doc, _) in colls.items():
        for name, n in tri_counts(doc).items():
            base_counts.setdefault(name, {})[key] = n
    edited, changed = [], {}
    for o in bpy.data.collections['COL'].objects:
        test = None
        if o.name in EDIT_COL and (col_clear or cover.cells):
            test = lambda c: c in cover or in_any(c[:2], col_clear)
        elif o.name.startswith('COL_bld') and bld_clear:
            test = lambda c: in_any(c[:2], bld_clear)
        rules = [(poly, vert) for name, poly, vert in face_clear if name == o.name]
        if test is None and not rules:
            continue
        want = cut_counts(o)
        have = base_counts.get(o.name, {})
        assert want == have, f'{o.name}: dressed scene differs from the baseline tiles {want} vs {have}'
        n = drop_components(o, test) if test else 0
        if rules:
            n += drop_faces(o, face_test(rules))
        if n:
            edited.append(o)
            after = cut_counts(o)
            changed[o.name] = {k for k in set(want) | set(after) if want.get(k) != after.get(k)}
            print(f'collision: {o.name} -{n} faces in tiles {sorted(changed[o.name])}')
    col_objs = edited + col
    if col_objs:
        hidden = isolate(scratch)
        cut_map, made = pieces(col_objs, scratch, 'col')
        tmp_col = Path(TMP) / 'col_parts.glb'
        export(tmp_col, made, False, 18)
        src, src_views = read_glb(tmp_col)
        city = whole_copies(col_objs, scratch)
        export(Path(TMP) / 'col_city.glb', [bpy.data.objects[r] for r in city], False, 18)
        csrc, csrc_views = read_glb(Path(TMP) / 'col_city.glb')
        for lc in hidden:
            lc.exclude = False
        names = {o.name for o in col_objs}
        # only the tiles whose pieces really change: an edited object keeps its untouched tiles byte-identical
        touched = {k: {o.name for o in col} | {n for n, ks in changed.items() if k in ks}
                   for k in set(cut_map) | {k for ks in changed.values() for k in ks}}
        for key in sorted(touched):
            if key in colls:
                doc, views = colls[key]
            else:
                doc, views = empty_doc(src), []
                colls[key] = (doc, views)
            prune(doc, views, touched[key])
            add_nodes(doc, views, src, src_views, {r: n for r, n in cut_map.get(key, {}).items() if n in touched[key]})
            write_glb(tiles / f'{key}_col.glb', doc, views)
            t = by_key.get(key)
            if t is None:
                ix, iz = map(int, key.split('_'))
                t = by_key[key] = {'key': key, 'ix': ix, 'iz': iz, 'bounds': [math.inf] * 3 + [-math.inf] * 3,
                                   'instances': 0, 'tris': 0, 'hasGlb': False, 'hasCol': True}
                manifest['tiles'].append(t)
                tj(key)
            t['hasCol'] = bool(doc['scenes'][0]['nodes'])
        doc, views = read_glb(dest / 'city_col.glb')
        prune(doc, views, names)
        add_nodes(doc, views, csrc, csrc_views, city)
        write_glb(dest / 'city_col.glb', doc, views)
        for ob in list(scratch.objects):
            bpy.data.objects.remove(ob)

    # ---- far pieces into city_ground (base.glb + city.glb)
    ground = bpy.data.objects['city_ground']
    if far_clear or far:
        base_doc, base_views = read_glb(tiles / 'base.glb')
        ground.data.calc_loop_triangles()
        have = tri_counts(base_doc).get('city_ground')
        assert len(ground.data.loop_triangles) == have, f'city_ground differs from base.glb ({have} tris)'
        n = drop_faces(ground, lambda c, _: c[2] > 0.5 and in_any(c[:2], far_clear))
        print(f'far: city_ground -{n} faces, +{len(far)} far pieces')
        for f in far:
            c = f.copy()
            c.data = f.data.copy()
            sc.collection.objects.link(c)
            bpy.ops.object.select_all(action='DESELECT')
            c.select_set(True)
            ground.select_set(True)
            bpy.context.view_layer.objects.active = ground
            bpy.ops.object.join()
        canon_materials([ground])
        for c in list(ground.users_collection):
            c.objects.unlink(ground)
        scratch.objects.link(ground)
        hidden = isolate(scratch)
        export(Path(TMP) / 'ground.glb', [ground], True, 16)
        gsrc, gviews = read_glb(Path(TMP) / 'ground.glb')
        for lc in hidden:
            lc.exclude = False
        prune(base_doc, base_views, {'city_ground'})
        add_nodes(base_doc, base_views, gsrc, gviews, {'city_ground': 'city_ground'})
        write_glb(tiles / 'base.glb', base_doc, base_views)
        cdoc, cviews = read_glb(dest / 'city.glb')
        prune(cdoc, cviews, {'city_ground'})
        add_nodes(cdoc, cviews, gsrc, gviews, {'city_ground': 'city_ground'})
        write_glb(dest / 'city.glb', cdoc, cviews)
        scratch.objects.unlink(ground)

    # ---- visual geometry
    if vis or replace or face_clear:
        hidden = isolate(scratch)
        cut_map, made = pieces(vis, scratch, 'vis') if vis else ({}, [])
        city = whole_copies(vis, scratch)
        # shipped CITY meshes losing faces (face_clear): the baseline's own nodes, tile by tile and in city.glb
        by_mesh, face_changed = {}, {}
        for name, poly, vert in face_clear:
            if not name.startswith('COL_'):
                by_mesh.setdefault(name, []).append((poly, vert))
        cdoc, cviews = read_glb(dest / 'city.glb')
        for name, rules in sorted(by_mesh.items()):
            xs = [p[0] for poly, _ in rules for p in poly]
            ys = [p[1] for poly, _ in rules for p in poly]
            total = 0
            for t in manifest['tiles']:
                b = t['bounds']  # game x, y, z = Blender x, z, -y
                if not t['hasGlb'] or b[0] > max(xs) or b[3] < min(xs) or -b[5] > max(ys) or -b[2] < min(ys):
                    continue
                doc, views = read_glb(tiles / f'{t["key"]}.glb')
                if name not in node_names(doc):
                    continue
                n, ref = edit_shipped(doc, views, name, t['key'], face_test(rules), scratch)
                total += n
                if n:
                    face_changed.setdefault(t['key'], set()).add(name)
                if ref:
                    made.append(bpy.data.objects[ref])
                    cut_map.setdefault(t['key'], {})[ref] = name
            print(f'faces: {name} -{total} faces in tiles {sorted(k for k, v in face_changed.items() if name in v)}')
            assert total, f'face_clear on {name} hits no face'
            if name in node_names(cdoc):  # city_gore_wall is in the tiles only
                _, ref = edit_shipped(cdoc, cviews, name, 'city', face_test(rules), scratch)
                if ref:
                    city[ref] = name
        canon_materials(made + [bpy.data.objects[r] for r in city])
        if made:
            export(Path(TMP) / 'vis_parts.glb', made, True, 16)
            src, src_views = read_glb(Path(TMP) / 'vis_parts.glb')
            export(Path(TMP) / 'vis_city.glb', [bpy.data.objects[r] for r in city], True, 16)
            csrc, csrc_views = read_glb(Path(TMP) / 'vis_city.glb')
        for lc in hidden:
            lc.exclude = False
        drop = replace | new_vis
        for t in list(manifest['tiles']):
            key = t['key']
            drop_k = drop | face_changed.get(key, set())
            if not t['hasGlb'] and key not in cut_map:
                continue
            path = tiles / f'{key}.glb'
            if t['hasGlb']:
                doc, views = read_glb(path)
                if not (drop_k & set(node_names(doc))) and key not in cut_map:
                    continue
            else:
                doc, views = empty_doc(src), []
            prune(doc, views, drop_k)
            if key in cut_map:
                add_nodes(doc, views, src, src_views, cut_map[key])
            write_glb(path, doc, views)
            t['hasGlb'] = bool(doc['scenes'][0]['nodes'])
            t['tris'] = ET.glb_tris(path) if t['hasGlb'] else 0
            lo, hi = pos_bounds(doc, set(cut_map.get(key, {}).values()))
            t['bounds'] = [round(min(a, b), 3) for a, b in zip(t['bounds'][:3], lo)] + \
                          [round(max(a, b), 3) for a, b in zip(t['bounds'][3:], hi)]
        for key in cut_map:
            assert key in by_key, f'new geometry in tile {key} outside the manifest'
        prune(cdoc, cviews, drop | set(by_mesh))
        if made:
            add_nodes(cdoc, cviews, csrc, csrc_views, city)
        write_glb(dest / 'city.glb', cdoc, cviews)

    # ---- json out + checks
    for key, d in tile_json.items():
        (tiles / f'{key}.json').write_text(json.dumps(d, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
    (tiles / 'far.json').write_text(json.dumps(far_json, separators=(',', ':')))
    for t in manifest['tiles']:
        if t['hasGlb']:
            t['tris'] = ET.glb_tris(tiles / f'{t["key"]}.glb')
    (tiles / 'manifest.json').write_text(json.dumps(manifest, separators=(',', ':')))
    left = []
    for t in manifest['tiles']:
        if t['hasGlb']:
            left += [n for n in node_names(read_glb(tiles / f'{t["key"]}.glb')[0]) if n in replace]
    assert not left, f'old nodes left: {left}'
    print('PATCH_OK', groups)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('groups', nargs='+')
    ap.add_argument('--source', type=Path, default=LM / '_baseline/public/map/besiktas')
    ap.add_argument('--dest', type=Path, default=ROOT / 'public/map/besiktas')
    opts = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    with TemporaryDirectory() as TMP:
        main(opts.groups, opts.source, opts.dest)
