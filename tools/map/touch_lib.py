"""Shared core of the touch-up pass (touch_city.py): edits the shipped map files in place of a Blender export.

Glb reads and rewrites single primitives of a glTF file through Blender's Draco codec (a plain DLL, no Blender process);
every untouched primitive keeps its compressed bytes. City holds one copy of public/map/besiktas and keeps the streamed
tiles, city_layout.json and city.glb in step. Needs numpy, Pillow and an installed Blender (or BLENDER_DRACO=path to the DLL).
"""
import ctypes as ct
import glob
import io
import json
import math
import os
import struct
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
LANDMARKS = ROOT / 'assets/raw/map/landmarks'
DRACO = 'KHR_draco_mesh_compression'
MARK = 'touch_'  # nodes this pass owns: dropped and rebuilt on every run
TYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def _codec():
    found = os.environ.get('BLENDER_DRACO') or sorted(glob.glob(
        'C:/Program Files/Blender Foundation/Blender */*/scripts/addons_core/io_scene_gltf2/bf_intern_draco_bridge.dll'))[-1]
    root = Path(found).parents[4]
    for folder in (root, root / 'blender.shared', root / 'blender.crt'):  # the DLL's own dependencies
        if folder.is_dir():
            os.add_dll_directory(str(folder))
    d, v, u = ct.CDLL(str(found)), ct.c_void_p, ct.c_uint32
    for name, res, args in (
            ('decoderCreate', v, []), ('decoderRelease', None, [v]), ('decoderDecode', ct.c_bool, [v, v, ct.c_size_t]),
            ('decoderReadAttribute', ct.c_bool, [v, u, ct.c_size_t, ct.c_char_p]),
            ('decoderGetAttributeByteLength', ct.c_size_t, [v, u]), ('decoderCopyAttribute', None, [v, u, v]),
            ('decoderReadIndices', ct.c_bool, [v, ct.c_size_t]), ('decoderGetIndicesByteLength', ct.c_size_t, [v]),
            ('decoderCopyIndices', None, [v, v]), ('encoderCreate', v, [u]), ('encoderRelease', None, [v]),
            ('encoderSetCompressionLevel', None, [v, u]), ('encoderSetQuantizationBits', None, [v, u, u, u, u, u]),
            ('encoderSetIndices', None, [v, ct.c_size_t, u, v]),
            ('encoderSetAttribute', u, [v, ct.c_char_p, ct.c_size_t, ct.c_char_p, v, ct.c_bool]),
            ('encoderEncode', ct.c_bool, [v, ct.c_uint8]), ('encoderGetEncodedVertexCount', u, [v]),
            ('encoderGetEncodedIndexCount', u, [v]), ('encoderGetByteLength', ct.c_uint64, [v]), ('encoderCopy', None, [v, v])):
        getattr(d, name).restype, getattr(d, name).argtypes = res, args
    return d


_dll = None


def codec():
    global _dll
    _dll = _dll or _codec()
    return _dll


class quiet:
    """The codec prints a line per primitive from C: stdout goes nowhere meanwhile."""

    def __enter__(s):
        s.old, null = os.dup(1), os.open(os.devnull, os.O_WRONLY)
        os.dup2(null, 1)
        os.close(null)

    def __exit__(s, *_):
        ct.CDLL('ucrtbase').fflush(None)
        os.dup2(s.old, 1)
        os.close(s.old)


class Mesh:
    """Triangles in glTF space (y up): P, N float (n, 3), UV float (n, 2, v down), C uint16 (n, 4), I int (t, 3)."""

    def __init__(s, P, N, UV, C, I, mat='M_kit'):
        s.P, s.N, s.UV = (np.asarray(a, np.float32) for a in (P, N, UV))
        C = np.asarray(C)
        if C.dtype != np.uint16:
            C = np.clip(np.round(C.astype(np.float64) * 65535), 0, 65535).astype(np.uint16)
        s.C = C if C.shape[1] == 4 else np.concatenate([C, np.full((len(C), 1), 65535, np.uint16)], 1)
        s.I, s.mat = np.asarray(I, np.int64).reshape(-1, 3), mat

    def soup(s):
        """Per-corner rows (t, 3, 12): position, normal, uv, colour 0..1."""
        rows = np.concatenate([s.P, s.N, s.UV, s.C / 65535.0], 1).astype(np.float64)
        return rows[s.I]

    @staticmethod
    def of_soup(tris, mat):
        """Welds identical corners again."""
        r = np.asarray(tris, np.float64).reshape(-1, 12)
        key = np.round(r * np.array([1e4] * 3 + [500] * 3 + [8192] * 2 + [1000] * 4))
        _, first, inv = np.unique(key.astype(np.int64), axis=0, return_index=True, return_inverse=True)
        order = np.argsort(first)  # corners stay in first-use order: runs of the same input give the same bytes
        rank = np.empty_like(order)
        rank[order] = np.arange(len(order))
        q = r[first[order]]
        return Mesh(q[:, :3], q[:, 3:6], q[:, 6:8], q[:, 8:12], rank[inv.reshape(-1)], mat)


class Glb:
    def __init__(s, path):
        data = Path(path).read_bytes()
        magic, version, size, n, kind = struct.unpack_from('<5I', data)
        assert (magic, version, size, kind) == (0x46546C67, 2, len(data), 0x4E4F534A), path
        s.doc, blob, s.dirty = json.loads(data[20:20 + n]), data[28 + n:], False
        s.views = [blob[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']] for v in s.doc.get('bufferViews', [])]

    def nodes(s):
        """Top-level mesh nodes: (name, node). The map's nodes carry no transform."""
        for i in s.doc['scenes'][s.doc.get('scene', 0)]['nodes']:
            nd = s.doc['nodes'][i]
            if 'mesh' in nd:
                yield nd.get('name'), nd

    def material(s, prim):
        return s.doc['materials'][prim['material']]['name']

    def prims(s, node):
        return s.doc['meshes'][node['mesh']]['primitives']

    def read(s, prim):
        acc, out, ext = s.doc['accessors'], {}, prim.get('extensions', {}).get(DRACO)
        if ext:
            d, dec, raw = codec(), None, s.views[ext['bufferView']]
            dec = d.decoderCreate()
            with quiet():
                assert d.decoderDecode(dec, raw, len(raw))
            for name, did in ext['attributes'].items():
                a = acc[prim['attributes'][name]]
                assert d.decoderReadAttribute(dec, did, a['componentType'], a['type'].encode())
                buf = bytes(d.decoderGetAttributeByteLength(dec, did))
                d.decoderCopyAttribute(dec, did, buf)
                out[name] = np.frombuffer(buf, TYPES[a['componentType']]).reshape(-1, WIDTH[a['type']])
            a = acc[prim['indices']]
            assert d.decoderReadIndices(dec, a['componentType'])
            buf = bytes(d.decoderGetIndicesByteLength(dec))
            d.decoderCopyIndices(dec, buf)
            out['I'] = np.frombuffer(buf, TYPES[a['componentType']])
            d.decoderRelease(dec)
        else:
            for name, i in dict(prim['attributes'], I=prim['indices']).items():
                a = acc[i]
                v, t, w = s.doc['bufferViews'][a['bufferView']], np.dtype(TYPES[a['componentType']]), WIDTH[a['type']]
                step = v.get('byteStride') or t.itemsize * w
                raw = np.frombuffer(s.views[a['bufferView']], np.uint8)[a.get('byteOffset', 0):]
                at = np.arange(a['count'])[:, None] * step + np.arange(t.itemsize * w)
                out[name] = np.frombuffer(raw[at].tobytes(), t).reshape(-1, w)
        n = len(out['POSITION'])  # collision meshes carry positions only
        out = {'NORMAL': np.zeros((n, 3), np.float32), 'TEXCOORD_0': np.zeros((n, 2), np.float32), 'COLOR_0': np.full((n, 4), 65535, np.uint16), **out}
        c = out['COLOR_0']
        if c.dtype == np.uint8:
            c = c.astype(np.uint16) * 257
        return Mesh(out['POSITION'], out['NORMAL'], out['TEXCOORD_0'], c, out['I'].astype(np.int64), s.material(prim) if 'material' in prim else '')

    def encode(s, m, bits=16):
        """A Draco primitive of m (material index not set)."""
        d = codec()
        enc = d.encoderCreate(len(m.P))
        ids, idx = {}, m.I.reshape(-1).astype(np.uint32)
        for name, a, kind, comp, norm in (('POSITION', m.P, 'VEC3', 5126, False), ('NORMAL', m.N, 'VEC3', 5126, False),
                                          ('TEXCOORD_0', m.UV, 'VEC2', 5126, False), ('COLOR_0', m.C, 'VEC4', 5123, True)):
            ids[name] = d.encoderSetAttribute(enc, name.encode(), comp, kind.encode(), a.tobytes(), norm)
        d.encoderSetIndices(enc, 5125, len(idx), idx.tobytes())
        d.encoderSetCompressionLevel(enc, 6)
        d.encoderSetQuantizationBits(enc, bits, 10, 12, 8, 12)
        with quiet():
            assert d.encoderEncode(enc, 0)
        buf = bytes(d.encoderGetByteLength(enc))
        d.encoderCopy(enc, buf)
        nv, ni = d.encoderGetEncodedVertexCount(enc), d.encoderGetEncodedIndexCount(enc)
        d.encoderRelease(enc)
        s.views.append(buf)
        s.doc.setdefault('bufferViews', []).append({'buffer': 0})
        acc, first = s.doc['accessors'], len(s.doc['accessors'])
        acc += [{'componentType': 5126, 'count': nv, 'max': [float(v) for v in m.P.max(0)], 'min': [float(v) for v in m.P.min(0)], 'type': 'VEC3'},
                {'componentType': 5126, 'count': nv, 'type': 'VEC3'}, {'componentType': 5126, 'count': nv, 'type': 'VEC2'},
                {'componentType': 5123, 'count': nv, 'normalized': True, 'type': 'VEC4'},
                {'componentType': 5125 if nv > 65535 else 5123, 'count': ni, 'type': 'SCALAR'}]
        names = ('POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0')
        for key in ('extensionsUsed', 'extensionsRequired'):
            if DRACO not in s.doc.setdefault(key, []):
                s.doc[key].append(DRACO)
        s.dirty = True
        return {'attributes': {k: first + i for i, k in enumerate(names)}, 'indices': first + 4, 'mode': 4,
                'extensions': {DRACO: {'bufferView': len(s.views) - 1, 'attributes': ids}}}

    def write_prim(s, prim, m, bits=18):
        """Replaces the primitive's geometry; its material and marks stay. 18 bits: vertices already on the 16-bit grid of the
        shipped piece land within a fraction of a millimetre, so seams to the neighbouring tiles hold."""
        new = s.encode(m, bits)
        new.update({k: prim[k] for k in ('material', 'extras') if k in prim})
        prim.clear()
        prim.update(new)

    def add_node(s, name, meshes, bits=16):
        """One node with a primitive per mesh; materials by name (created bare if the file has none of that name)."""
        prims = []
        for m in meshes:
            p, mats = s.encode(m, bits), s.doc.setdefault('materials', [])
            p['material'] = next((i for i, x in enumerate(mats) if x['name'] == m.mat), len(mats))
            if p['material'] == len(mats):
                mats.append({'name': m.mat, 'pbrMetallicRoughness': {'metallicFactor': 0}})
            prims.append(p)
        s.doc['meshes'].append({'name': name, 'primitives': prims})
        s.doc['nodes'].append({'mesh': len(s.doc['meshes']) - 1, 'name': name})
        s.doc['scenes'][s.doc.get('scene', 0)]['nodes'].append(len(s.doc['nodes']) - 1)

    def image(s, name):
        """A texture of the file as a PIL image."""
        im = next(i for i in s.doc['images'] if i['name'] == name)
        return Image.open(io.BytesIO(s.views[im['bufferView']]))

    def set_image(s, name, image, quality=90):
        im, buf = next(i for i in s.doc['images'] if i['name'] == name), io.BytesIO()
        image.save(buf, 'WEBP', quality=quality, method=6)
        s.views[im['bufferView']] = buf.getvalue()
        s.dirty = True

    def drop(s, test):
        sc = s.doc['scenes'][s.doc.get('scene', 0)]
        keep = [i for i in sc['nodes'] if not test(s.doc['nodes'][i].get('name') or '')]
        s.dirty |= len(keep) != len(sc['nodes'])
        sc['nodes'] = keep

    def tris(s):
        return sum(s.doc['accessors'][p['indices']]['count'] // 3 for _, nd in s.nodes() for p in s.prims(nd))

    def save(s, path):
        """Drops whatever no scene node uses any more, then writes the container."""
        d, sc = s.doc, s.doc['scenes'][s.doc.get('scene', 0)]
        used, stack = set(), list(sc['nodes'])
        while stack:
            i = stack.pop()
            used.add(i)
            stack += d['nodes'][i].get('children', [])

        def keep(name, ids):
            order = sorted(ids)
            d[name] = [d[name][i] for i in order]
            return {o: k for k, o in enumerate(order)}
        nmap = keep('nodes', used)
        for nd in d['nodes']:
            if 'children' in nd:
                nd['children'] = [nmap[c] for c in nd['children']]
        sc['nodes'] = [nmap[i] for i in sc['nodes']]
        mmap = keep('meshes', {nd['mesh'] for nd in d['nodes'] if 'mesh' in nd})
        for nd in d['nodes']:
            if 'mesh' in nd:
                nd['mesh'] = mmap[nd['mesh']]
        prims = [p for m in d['meshes'] for p in m['primitives']]
        amap = keep('accessors', {i for p in prims for i in [*p['attributes'].values(), p['indices']]})
        for p in prims:
            p['attributes'] = {k: amap[v] for k, v in p['attributes'].items()}
            p['indices'] = amap[p['indices']]
        exts = [p['extensions'][DRACO] for p in prims if DRACO in p.get('extensions', {})]
        holders = exts + [a for a in d['accessors'] if 'bufferView' in a] + [i for i in d.get('images', []) if 'bufferView' in i]
        vids = sorted({h['bufferView'] for h in holders})
        s.views = [s.views[i] for i in vids]
        vmap = keep('bufferViews', vids)
        for h in holders:
            h['bufferView'] = vmap[h['bufferView']]
        blob = bytearray()
        for v, raw in zip(d['bufferViews'], s.views, strict=True):
            v.update(byteOffset=len(blob), byteLength=len(raw))
            blob += raw + b'\0' * (-len(raw) % 4)
        d['buffers'] = [{'byteLength': len(blob)}]
        js = json.dumps(d, separators=(',', ':')).encode()
        js += b' ' * (-len(js) % 4)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(struct.pack('<5I', 0x46546C67, 2, 28 + len(js) + len(blob), len(js), 0x4E4F534A) + js +
                               struct.pack('<2I', len(blob), 0x004E4942) + blob)


def inside(x, z, poly):
    c = False
    for (x1, z1), (x2, z2) in zip(poly, poly[1:] + poly[:1]):
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            c = not c
    return c


def turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def segment_gap(a, b, c, d):
    """Distance between the segments ab and cd."""
    if turn(a, b, c) * turn(a, b, d) < 0 and turn(c, d, a) * turn(c, d, b) < 0:
        return 0.

    def point(p, u, v):
        w = (v[0] - u[0]) ** 2 + (v[1] - u[1]) ** 2
        t = min(max(((p[0] - u[0]) * (v[0] - u[0]) + (p[1] - u[1]) * (v[1] - u[1])) / w, 0), 1) if w else 0
        return math.dist(p, (u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t))
    return min(point(a, c, d), point(b, c, d), point(c, a, b), point(d, a, b))


class City:
    """public/map/besiktas: edits go to the tiles and the single-file copy alike; save() writes only changed files."""

    def __init__(s, source):
        s.src = Path(source)
        read = lambda p: json.loads((s.src / p).read_bytes())
        s.manifest, s.layout, s.city, s.far = (read(p) for p in ('tiles/manifest.json', 'city_layout.json', 'city.json', 'tiles/far.json'))
        s.info = {t['key']: t for t in s.manifest['tiles']}
        s.tiles = {k: read(f'tiles/{k}.json') for k in s.info}
        s.glbs, s.touched, s.relayout = {}, set(), False
        s.size = s.manifest['size']
        assert s.manifest['modules'] == s.layout['modules']
        s.modules = s.manifest['modules']
        s.lods = [None if b['lod'] < 0 else s.layout['instances'][b['lod']] for b in s.layout['buildings']]
        s.keep_out, s.built = [], []  # (x, z) polygons: all the landmark groups cleared or built on; the cells they built on
        for f in sorted(LANDMARKS.glob('*/patch.json')):
            j = json.loads(f.read_text(encoding='utf8'))
            game = lambda poly: [(x, -y) for x, y in poly]  # the files are in Blender's axes
            s.keep_out += [game(poly) for k in ('col_clear', 'bld_clear', 'far_clear') for poly in j.get(k, [])]
            s.keep_out += [game(r['poly']) for k in ('dress_clear', 'face_clear') for r in j.get(k, [])]
            s.built += [game(r['poly']) for r in j.get('dress_clear', []) if not r['kinds']]
        s.boxes = np.array([(*np.min(p, 0), *np.max(p, 0)) for p in s.keep_out])

    def landmark(s, a, b=None, r=0.):
        """Does a landmark group's ground hold the point a, or come within r of the segment ab?"""
        b = a if b is None else b
        x0, z0, x1, z1 = s.boxes.T
        near = (x0 <= max(a[0], b[0]) + r) & (x1 >= min(a[0], b[0]) - r) & (z0 <= max(a[1], b[1]) + r) & (z1 >= min(a[1], b[1]) - r)
        return any(inside(*a, p) or (b is not a or r) and any(segment_gap(a, b, c, d) <= r for c, d in zip(p, p[1:] + p[:1]))
                   for p in (s.keep_out[i] for i in np.nonzero(near)[0]))

    def key(s, x, z):
        return f'{math.floor(x / s.size)}_{math.floor(z / s.size)}'

    def glb(s, key):
        """A tile's visual GLB, 'base', or 'city' (the single-file copy)."""
        if key not in s.glbs:
            s.glbs[key] = Glb(s.src / ('city.glb' if key == 'city' else f'tiles/{key}.glb'))
        return s.glbs[key]

    def visual(s):
        return [k for k, t in s.info.items() if t['hasGlb']]

    # ---- placements: a record is {m, p, r, s?, b?, tint?, k?, d?}, the same dict values in its tile and the layout
    def name(s, rec):
        return s.modules[rec['m']]

    def module(s, name):
        if name not in s.modules:
            s.modules.append(name)
            if s.layout['modules'] is not s.modules:
                s.layout['modules'].append(name)
        return s.modules.index(name)

    @staticmethod
    def ident(rec):
        return json.dumps(rec, sort_keys=True)

    def edit(s, change):
        """change(rec, name) -> None (keep), False (remove) or a new record; must depend on the record alone, as it runs
        over the tiles and over the layout. Returns how many tile records changed."""
        n = 0

        def over(records):
            nonlocal hits
            out = []
            for r in records:
                q = change(r, s.name(r))
                hits += q is not None
                if q is not False:
                    out.append(r if q is None else q)
            return out
        for k, t in s.tiles.items():
            hits = 0
            new = over(t['placements'])
            if hits:
                t['placements'] = new
                s.touched.add(k)
                n += hits
        hits, old = 0, s.layout['instances']
        stand = {id(r) for r in s.lods if r is not None}
        out = []
        for r in old:
            q = None if id(r) in stand else change(r, s.name(r))
            hits += q is not None
            if q is not False:
                out.append(r if q is None else q)
        s.layout['instances'] = out
        s.relayout |= hits > 0
        return n

    def drop_own(s):
        """Takes out what an earlier run added."""
        s.edit(lambda rec, _: False if 'touch' in rec else None)
        for k in [*s.visual(), 'city']:
            s.glb(k).drop(lambda name: name.startswith(MARK))

    def place(s, name, p, yaw=0., scale=None, q=None, **more):
        """A kit placement in the tile of its position, or of its building when `b` names one; `touch` marks it as ours."""
        r = [0., math.sin(yaw / 2), 0., math.cos(yaw / 2)] if q is None else q
        rec = {'m': s.module(name), 'p': [round(float(v), 3) for v in p], 'r': [round(float(v), 5) + 0. for v in r]}
        if scale:
            rec['s'] = [round(float(v), 3) for v in scale]
        rec.update(more, touch=1)
        k = s.far['buildings'][rec['b']]['tile'] if 'b' in rec else s.key(rec['p'][0], rec['p'][2])
        assert k in s.tiles, (name, p, 'outside the tiled map')
        s.tiles[k]['placements'].append(rec)
        s.layout['instances'].append(dict(rec))
        s.touched.add(k)
        s.relayout = True

    def add_mesh(s, name, meshes):
        """New bespoke geometry (name gets the pass's prefix), given per 128 m tile it lies in: {tile key: [Mesh]}."""
        for k, parts in meshes.items():
            assert s.info[k]['hasGlb'], k
            s.glb(k).add_node(MARK + name, parts)
        s.glb('city').add_node(MARK + name, [m for parts in meshes.values() for m in parts])

    def resync(s, names):
        """Rebuilds the named bespoke meshes of the single-file copy from their edited tile pieces."""
        soups = {}
        for k in s.visual():
            g = s.glb(k)
            for name, nd in g.nodes():
                if name in names:
                    for p in g.prims(nd):
                        soups.setdefault((name, g.material(p)), []).append(g.read(p).soup())
        g = s.glb('city')
        for name, nd in g.nodes():
            for p in g.prims(nd) if name in names else ():
                mat = g.material(p)
                g.write_prim(p, Mesh.of_soup(np.concatenate(soups[name, mat]), mat))

    def save(s, dest):
        dest = Path(dest)

        def dump(path, data):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(json.dumps(data, separators=(',', ':'), ensure_ascii=False).encode('utf8'))
        written = []
        for k, g in s.glbs.items():
            if not g.dirty:
                continue
            g.save(dest / ('city.glb' if k == 'city' else f'tiles/{k}.glb'))
            written.append(k)
            if k in s.info:
                t = s.info[k]
                t['tris'] = g.tris()
                for _, nd in g.nodes():
                    for p in g.prims(nd):
                        a = g.doc['accessors'][p['attributes']['POSITION']]
                        for i in range(3):
                            t['bounds'][i] = min(t['bounds'][i], round(a['min'][i], 3))
                            t['bounds'][i + 3] = max(t['bounds'][i + 3], round(a['max'][i], 3))
        for k in s.touched:
            s.info[k]['instances'] = len(s.tiles[k]['placements'])
            dump(dest / f'tiles/{k}.json', s.tiles[k])
        if s.relayout:
            at = {id(r): i for i, r in enumerate(s.layout['instances'])}
            for b, r in zip(s.layout['buildings'], s.lods):
                b['lod'] = -1 if r is None else at[id(r)]
            dump(dest / 'city_layout.json', s.layout)
        if written or s.touched:
            dump(dest / 'tiles/manifest.json', s.manifest)
        print('wrote', len(written), 'glb,', len(s.touched), 'tile json')
