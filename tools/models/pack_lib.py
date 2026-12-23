"""Shared by the model packers: Draco primitives with any attributes (through tools/map/touch_lib.py's codec), a small
GLB writer and the meshoptimizer bridge. Needs numpy, Pillow, an installed Blender (its Draco DLL) and node."""
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools/map'))
import touch_lib as T  # noqa: E402

COMP = {np.dtype(np.int16): 5122, **{np.dtype(v): k for k, v in T.TYPES.items()}}
KIND = {1: 'SCALAR', 2: 'VEC2', 3: 'VEC3', 4: 'VEC4', 16: 'MAT4'}
WIDTH = {v: k for k, v in KIND.items()}


def accessor(g, i):
    """An uncompressed accessor of a touch_lib.Glb as (n, width)."""
    a = g.doc['accessors'][i]
    t, w = np.dtype(T.TYPES.get(a['componentType'], np.int16)), WIDTH[a['type']]
    v = g.doc['bufferViews'][a['bufferView']]
    assert v.get('byteStride') in (None, t.itemsize * w)
    return np.frombuffer(g.views[a['bufferView']], t, a['count'] * w, a.get('byteOffset', 0)).reshape(-1, w)


def simplify(P, attrs, weights, I, target, error, lock=None, options=()):
    """meshoptimizer's attribute-aware edge collapse: triangles of I on the same vertices. `error` is in metres."""
    head = {'n': len(P), 'k': attrs.shape[1], 'weights': list(weights), 'target': int(target) * 3, 'error': error,
            'lock': lock is not None, 'options': list(options)}
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d, 'in'), Path(d, 'out')
        raw = json.dumps(head).encode()
        raw += b' ' * (-len(raw) % 4)
        a.write_bytes(struct.pack('<I', len(raw)) + raw + P.astype(np.float32).tobytes() + attrs.astype(np.float32).tobytes()
                      + I.astype(np.uint32).tobytes() + (lock.astype(np.uint8).tobytes() if lock is not None else b''))
        subprocess.run(['node', str(HERE / 'simplify.mjs'), str(a), str(b)], check=True)
        out = np.fromfile(b, np.uint32)
    return out.reshape(-1, 3).astype(np.int64)


def compact(attrs, I):
    """Drops the vertices I does not use."""
    used, inv = np.unique(I, return_inverse=True)
    return {k: v[used] for k, v in attrs.items()}, inv.reshape(-1, 3)


class Writer:
    """Collects nodes, meshes and raw views into one GLB. Materials, images, skins and node trees are copied by the caller."""

    def __init__(s, **doc):
        s.doc = {'asset': {'version': '2.0', 'generator': 'tools/models'}, 'accessors': [], 'bufferViews': [], **doc}
        s.views = []

    def view(s, data):
        s.views.append(bytes(data))
        s.doc['bufferViews'].append({'buffer': 0})
        return len(s.views) - 1

    def raw(s, a, normalized=False, bounds=False):
        """A plain accessor."""
        a = np.ascontiguousarray(a)
        out = {'bufferView': s.view(a.tobytes()), 'componentType': COMP[a.dtype], 'count': len(a), 'type': KIND[a.shape[1]]}
        if normalized:
            out['normalized'] = True
        if bounds:
            out['min'], out['max'] = ([float(x) for x in f(0)] for f in (a.min, a.max))
        s.doc['accessors'].append(out)
        return len(s.doc['accessors']) - 1

    def draco(s, attrs, I, bits, level=7):
        """attrs: {glTF name: array}, integers normalised except JOINTS_*. bits: quantisation (position, normal, uv,
        colour, other)."""
        d, n, I = T.codec(), len(attrs['POSITION']), I.reshape(-1).astype(np.uint32)
        enc, ids, acc = d.encoderCreate(n), {}, {}
        for name, a in attrs.items():
            a = np.ascontiguousarray(a)
            norm = a.dtype != np.float32 and not name.startswith('JOINTS')
            ids[name] = d.encoderSetAttribute(enc, name.encode(), COMP[a.dtype], KIND[a.shape[1]].encode(), a.tobytes(), norm)
            acc[name] = {'componentType': COMP[a.dtype], 'type': KIND[a.shape[1]], **({'normalized': True} if norm else {})}
        acc['POSITION'].update(min=[float(x) for x in attrs['POSITION'].min(0)], max=[float(x) for x in attrs['POSITION'].max(0)])
        d.encoderSetIndices(enc, 5125, len(I), I.tobytes())
        d.encoderSetCompressionLevel(enc, level)
        d.encoderSetQuantizationBits(enc, *bits)
        with T.quiet():
            assert d.encoderEncode(enc, 0)
        buf = bytes(d.encoderGetByteLength(enc))
        d.encoderCopy(enc, buf)
        nv, ni = d.encoderGetEncodedVertexCount(enc), d.encoderGetEncodedIndexCount(enc)
        d.encoderRelease(enc)
        prim = {'attributes': {}, 'extensions': {T.DRACO: {'bufferView': s.view(buf), 'attributes': ids}}}
        for name, a in acc.items():
            s.doc['accessors'].append({**a, 'count': nv})
            prim['attributes'][name] = len(s.doc['accessors']) - 1
        s.doc['accessors'].append({'componentType': 5125 if nv > 65535 else 5123, 'count': ni, 'type': 'SCALAR'})
        prim['indices'] = len(s.doc['accessors']) - 1
        for key in ('extensionsUsed', 'extensionsRequired'):
            if T.DRACO not in s.doc.setdefault(key, []):
                s.doc[key].append(T.DRACO)
        return prim

    @classmethod
    def open(cls, path):
        """A file to add to: everything it has stays as it is."""
        g = T.Glb(path)
        w = cls(**g.doc)
        w.views = [bytes(v) for v in g.views]
        return w

    def add(s, name, prims, **node):
        """A mesh of its own under a new root node."""
        s.doc.setdefault('meshes', []).append({'name': name, 'primitives': prims})
        s.doc.setdefault('nodes', []).append({'name': name, 'mesh': len(s.doc['meshes']) - 1, **node})
        scene = s.doc.setdefault('scenes', [{'nodes': []}])[0]
        s.doc['scene'] = 0
        scene['nodes'].append(len(s.doc['nodes']) - 1)

    def save(s, path):
        blob = bytearray()
        for v, meta in zip(s.views, s.doc['bufferViews']):
            blob += b'\0' * (-len(blob) % 4)
            meta.update(byteOffset=len(blob), byteLength=len(v))
            blob += v
        blob += b'\0' * (-len(blob) % 4)
        s.doc['buffers'] = [{'byteLength': len(blob)}]
        text = json.dumps(s.doc, separators=(',', ':'), ensure_ascii=False).encode()
        text += b' ' * (-len(text) % 4)
        Path(path).write_bytes(struct.pack('<5I', 0x46546C67, 2, 28 + len(text) + len(blob), len(text), 0x4E4F534A) + text
                               + struct.pack('<2I', len(blob), 0x004E4942) + blob)
        print(f'{path}: {Path(path).stat().st_size / 1e6:.2f} MB')
