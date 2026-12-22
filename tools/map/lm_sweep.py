"""Find old city pieces that collide with the rebuilt landmarks in a patched map folder:

blender -b --factory-startup --python-exit-code 1 -P tools/map/lm_sweep.py -- <map dir> <out.json>

Reported per landmark group (public coordinates are the game's x, z):
  mesh   faces of the shipped city meshes (city_courtyards beds, stairs, old lm_* pieces) that cut through lmx_* faces or
         stand above a new lmx_* paving, clustered to pieces of about 3 m
  prop   loose kit placements (trees, lamps, benches, wires, signs) whose mesh cuts through lmx_* walls, or that stand
         on new paving's steps or on a carriageway beside a landmark
Contact with the ground is normal and ignored. The list is a to-do for the groups' face_clear / dress_clear rules.
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
MAP, OUT = (Path(a) for a in sys.argv[sys.argv.index('--') + 1:][:2])
GROUND = ('city_land', 'city_road', 'city_sidewalk', 'city_quay_wall', 'city_ground', 'city_piers')
GROUPS = {'galata': ('galata_k', 'galata_m', 'galata_y', 'kamondo', 'yuksek'), 'bridge': ('galata_koprusu', 'karakoy_iskele'),
          'palace': ('dolmabahce_sarayi', 'hazine', 'saltanat'), 'dolmabahce': ('dolmabahce_camii', 'saat_kulesi'),
          'tophane': ('nusretiye', 'tophane', 'kilic'), 'stadium_corner': ('hairpin', 'macka'), 'stadium': ('stadium',),
          'kabatas': ('kabatas',), 'msgsu': ('msgsu',), 'bau': ('bau',), 'galataport': ('galataport',),
          'square': ('kartal', 'barbaros', 'iskele')}


def group_of(name):
    key = name[4:]
    return max(((len(p), g) for g, ps in GROUPS.items() for p in ps if key.startswith(p)), default=(0, 'other'))[1]


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return [o for o in bpy.data.objects if o not in before and o.type == 'MESH']


def tris(ob, mat=None):
    me = ob.data
    me.calc_loop_triangles()
    m = mat if mat is not None else ob.matrix_world
    vs = [m @ v.co for v in me.vertices]
    return vs, [tuple(t.vertices) for t in me.loop_triangles]


def normal_z(vs, f):
    n = (vs[f[1]] - vs[f[0]]).cross(vs[f[2]] - vs[f[0]])
    return abs(n.z) / n.length if n.length > 1e-9 else 1.0


manifest = json.loads((MAP / 'tiles/manifest.json').read_text(encoding='utf-8'))
modules = manifest['modules']
lm, old = defaultdict(lambda: ([], [])), []
for t in manifest['tiles']:
    p = MAP / 'tiles' / f"{t['key']}.glb"
    if not p.exists():
        continue
    objs = load(p)
    bpy.context.view_layer.update()
    for o in objs:
        name = o.name.split('.')[0]
        if name.startswith('lmx_'):
            vs, fs = tris(o)
            V, F = lm[group_of(name)]
            n = len(V)
            V.extend(vs)
            F.extend(tuple(i + n for i in f) for f in fs)
        elif not name.startswith(GROUND):
            old.append((name, *tris(o)))
    for o in objs:
        bpy.data.objects.remove(o)

solid, paving = {}, {}   # steep faces a piece may not cut, flat faces a piece may not stick out of
for g, (V, F) in lm.items():
    flat = [f for f in F if normal_z(V, f) > 0.9]
    steep = [f for f in F if normal_z(V, f) <= 0.9]
    xs, ys = [v.x for v in V], [v.y for v in V]
    box = (min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1)
    solid[g] = (box, BVHTree.FromPolygons(V, steep), V, steep)
    paving[g] = BVHTree.FromPolygons(V, flat)

found = defaultdict(list)


def over_paving(g, c):
    """Height of a point above the group's new paving right below it (None: none within 2.5 m)."""
    hit = paving[g].ray_cast(c, Vector((0, 0, -1)), 2.5)
    return None if hit[0] is None or hit[1].z < 0.9 else hit[3]


for name, V, F in old:
    for g, (box, tree, _, _) in solid.items():
        near = [f for f in F if box[0] < V[f[0]].x < box[2] and box[1] < V[f[0]].y < box[3]]
        if not near:
            continue
        cut = {a for a, _ in BVHTree.FromPolygons(V, near).overlap(tree)}
        pts = []
        for i, f in enumerate(near):
            c = sum((V[j] for j in f), Vector()) / 3
            up = over_paving(g, c)
            if (i in cut and normal_z(V, f) < 0.98) or (up is not None and 0.05 < up < 2.0):
                pts.append((c, max(V[j].z for j in f) - min(V[j].z for j in f), i in cut))
        cells = defaultdict(list)
        for p in pts:
            cells[(round(p[0].x / 3), round(p[0].y / 3))].append(p)
        for ps in cells.values():
            c = sum((p[0] for p in ps), Vector()) / len(ps)
            found[g].append(dict(kind='mesh', name=name, x=round(c.x, 1), z=round(-c.y, 1), y=round(c.z, 2), faces=len(ps),
                                 cut=sum(p[2] for p in ps)))

city = json.loads((MAP / 'city.json').read_text(encoding='utf-8'))


def on_road(x, z):
    for e in city['edges']:
        for (ax, _, az), (bx, _, bz) in zip(e['pts'], e['pts'][1:]):
            dx, dz = bx - ax, bz - az
            l2 = dx * dx + dz * dz or 1
            u = min(max(((x - ax) * dx + (z - az) * dz) / l2, 0), 1)
            if math.hypot(ax + dx * u - x, az + dz * u - z) < e['width'] / 2 - 0.3:
                return True
    return False


kit = {o.name.split('.')[0]: o for o in load(ROOT / 'public/map/kit.glb')}
bpy.context.view_layer.update()
g2b = Matrix.Rotation(math.pi / 2, 4, 'X')
cache = {}
for t in manifest['tiles']:
    p = MAP / 'tiles' / f"{t['key']}.json"
    if not p.exists():
        continue
    for pl in json.loads(p.read_text(encoding='utf-8'))['placements']:
        name = modules[pl['m']]
        x, y, z = pl['p']
        gs = [g for g, (b, *_) in solid.items() if b[0] < x < b[2] and b[1] < -z < b[3]]
        if not gs or name not in kit:
            continue
        if name not in cache:
            vs, fs = tris(kit[name])
            cache[name] = ([Vector((v.x, v.z, -v.y)) for v in vs], fs)   # back to the glTF frame
        q = pl.get('r', [0, 0, 0, 1])
        s = pl.get('s', [1, 1, 1])
        m = g2b @ Matrix.LocRotScale(Vector(pl['p']), Quaternion((q[3], q[0], q[1], q[2])), Vector(s))
        vs, fs = cache[name]
        W = [m @ v for v in vs]
        if not fs:
            continue
        tree = BVHTree.FromPolygons(W, fs)
        low = min(v.z for v in W)
        high = max(v.z for v in W)
        for g in gs:
            _, st, V, S = solid[g]
            # the lowest 25 cm of a prop sits on kerbs and steps: only what is hit above that counts
            hits = [b for _, b in tree.overlap(st) if max(V[i].z for i in S[b]) > low + 0.25]
            road = 'b' not in pl and high - low > 0.4 and low < y + 0.5 and on_road(x, z) and 'manhole' not in name
            if hits or road:
                found[g].append(dict(kind='house' if 'b' in pl else 'prop', name=name, x=round(x, 1), z=round(z, 1), y=round(y, 2),
                                     hits=len(hits), road=road, b=pl.get('b')))

OUT.write_text(json.dumps(found, indent=0, ensure_ascii=False), encoding='utf-8')
for g in sorted(solid):
    r = found.get(g, [])
    print('SWEEP', g, {k: sum(i['kind'] == k for i in r) for k in ('mesh', 'prop', 'house')})
