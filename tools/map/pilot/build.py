"""blender -b -t 4 --factory-startup -P tools/map/pilot/build.py -- [--nobake] [--samples=96]
Builds the pilot street, bakes soft sky light and colour bounce into the vertex colours and writes
public/map/pilot/street.glb and street.json (read by src/world/pilotStreet.ts)."""
import hashlib
import json
import pickle
import sys
import tempfile
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
import blend
import ground
import quay
from core import G
from street_site import FRONT, QUAY, Site

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opts = dict(a[2:].split('=') if '=' in a else (a[2:], '') for a in args)
OUT = blend.TEX
T = time.time()


def log(*a): print(f'@{time.time() - T:.0f}s', *a, flush=True)


blend.clear()
site = Site()
lots = site.lots()
log('site')
gs = ground.build(site) + quay.build(site)
HERE = Path(__file__).parent
for name in ('houses', 'props'):
    if name in opts.get('skip', '') or not (HERE / f'{name}.py').exists():
        continue
    # Building the plots is slow Python: kept in the temp folder until a source file changes.
    src = b''.join((HERE / f).read_bytes() for f in ('core.py', 'street_site.py', f'{name}.py', 'houses.py'))
    cache = Path(tempfile.gettempdir()) / f'mfh_pilot_{name}_{hashlib.md5(src).hexdigest()}.pickle'
    if cache.exists():
        made = pickle.loads(cache.read_bytes())
    else:
        mod, made = __import__(name), []
        for d in (1, 0):
            for g in ([mod.build(l, site, d) for l in lots] if name == 'houses' else mod.build(site, lots, d)):
                made.append((f"{'near' if d else 'far'}_{g.name}", {k: getattr(g, k) for k in ('v', 'n', 'uv', 'c', 't', 'm')}))
        cache.write_bytes(pickle.dumps(made))
    for title, data in made:
        g = G(title)
        g.__dict__.update(data)
        gs.append(g)
    log(name)
blend.clear()
near, far = [], []
for g in gs:
    if g.t:
        g.name = g.name.replace(':', '_').replace('.', '_').replace(' ', '_')
        (far if g.name.startswith('far_') else near).extend(blend.to_objects(g))
log('objects', len(near), len(far))

BAKED = [o for o in near + far if not o.name.endswith(':sea')]
if 'nobake' not in opts:
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = 'GPU'
            break
        except TypeError:
            pass
    sc.cycles.samples = int(opts.get('samples', 96))
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = sc.cycles.diffuse_bounces = 3
    w = bpy.data.worlds.new('sky')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)

    def joined(objs):
        """All meshes as one object: one bake instead of one per plot."""
        v, n, t, m, uv, col, at = [], [], [], [], [], [], 0
        mats = list(bpy.data.materials)
        for o in objs:
            me = o.data
            k = len(me.vertices)

            def get(src, name, size, count, kind=np.float32):
                a = np.empty(count * size, kind)
                src.foreach_get(name, a)
                return a.reshape(count, size)
            tri = len(me.polygons)
            v.append(get(me.vertices, 'co', 3, k))
            t.append(get(me.loops, 'vertex_index', 1, tri * 3, np.int32) + at)
            nn = np.empty((k, 3), np.float32)
            nn[t[-1][:, 0] - at] = get(me.corner_normals, 'vector', 3, tri * 3)
            n.append(nn)
            uv.append(get(me.uv_layers[0].data, 'uv', 2, tri * 3))
            col.append(get(me.color_attributes['Col'].data, 'color', 4, k))
            m.append(np.full(tri, mats.index(me.materials[0]), np.int32))
            at += k
        v, n, t, m, uv, col = map(np.concatenate, (v, n, t, m, uv, col))
        # A corner covered by something thin (a wall under a window frame) would bake black and darken the whole
        # strip: it takes its light from a speck of a triangle 13 cm in front of it instead.
        tree = BVHTree.FromPolygons(v.tolist(), t.reshape(-1, 3).tolist())
        # Under something deeper (a cornice) it only keeps a floor of light, see bake().
        hits = [tree.ray_cast(Vector(p) + Vector(d) * .003, Vector(d), .45)[3] for p, d in zip(v.tolist(), n.tolist())]
        covered = [i for i, h in enumerate(hits) if h is not None]
        proxy = [i for i in covered if hits[i] < .12]
        if proxy:
            c, d = v[proxy] + n[proxy] * .13, n[proxy]
            a = np.cross(d, np.where(np.abs(d[:, 2:]) < .9, [[0, 0, 1]], [[1, 0, 0]]))
            a /= np.linalg.norm(a, axis=1, keepdims=True)
            b = np.cross(d, a)
            base, k = len(v), len(proxy)
            v = np.concatenate([v, np.stack([c, c + a * .004, c + b * .004], 1).reshape(-1, 3)])
            n = np.concatenate([n, np.repeat(d, 3, 0)])
            t = np.concatenate([t, np.arange(base, base + 3 * k, dtype=np.int32)[:, None]])
            m = np.concatenate([m, np.full(k, mats.index(bpy.data.materials['P_atlas']), np.int32)])
            uv = np.concatenate([uv, np.zeros((3 * k, 2), np.float32)])
            col = np.concatenate([col, np.ones((3 * k, 4), np.float32) * .5])
        me = bpy.data.meshes.new('bake')
        me.vertices.add(len(v))
        me.vertices.foreach_set('co', v.ravel())
        me.loops.add(len(t))
        me.loops.foreach_set('vertex_index', t.ravel())
        me.polygons.add(len(m))
        me.polygons.foreach_set('loop_start', np.arange(0, len(t), 3, np.int32))
        for x in mats:
            me.materials.append(x)
        me.polygons.foreach_set('material_index', m)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
        me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', col.ravel())
        me.color_attributes.active_color = me.color_attributes.new('Light', 'FLOAT_COLOR', 'POINT')
        me.update()
        me.polygons.foreach_set('use_smooth', np.ones(len(m), bool))
        me.normals_split_custom_set_from_vertices(n.tolist())
        o = bpy.data.objects.new('bake', me)
        sc.collection.objects.link(o)
        return o, proxy, covered, at

    def bake(objs):
        for o in near + far:
            o.hide_render = True
            o.select_set(False)
        j, proxy, covered, base = joined(objs)
        log('joined', len(j.data.vertices), 'covered corners', len(proxy))
        j.select_set(True)
        bpy.context.view_layer.objects.active = j
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, target='VERTEX_COLORS')
        li = np.empty(len(j.data.vertices) * 4, np.float32)
        j.data.color_attributes['Light'].data.foreach_get('color', li)
        li = li.reshape(-1, 4)
        li[proxy] = np.maximum(li[proxy], li[base::3][:len(proxy)])
        li[covered] = np.maximum(li[covered], .42)
        at = 0
        for o in objs:
            k = len(o.data.vertices)
            LIGHT[o.name] = li[at:at + k, :3]
            at += k
        bpy.data.objects.remove(j)
    LIGHT = {}
    everywhere = [o for o in BAKED if o.name.startswith('all_')]
    bake(everywhere + [o for o in BAKED if o.name.startswith('near_')])
    log('near baked')
    keep = {o.name: LIGHT[o.name] for o in everywhere}
    bake(everywhere + [o for o in BAKED if o.name.startswith('far_')])
    LIGHT.update(keep)
    log('far baked')
else:
    LIGHT = {}

stats = {}
for o in near + far:
    me = o.data
    n = len(me.vertices)
    col = np.empty(n * 4, np.float32)
    me.color_attributes['Col'].data.foreach_get('color', col)
    col = col.reshape(-1, 4)
    if o.name.split(':')[1] in ('a', 'leaf'):
        col[:, :3] = np.clip(col[:, :3], 0, 1) ** .66   # the game's grading darkens and saturates: pre-lift the hues
    if o.name in LIGHT:
        li = LIGHT[o.name]
        lum = li @ np.array([.3, .59, .11], np.float32)[:, None]
        # Painterly: open sky stays 1, corners sink to a cool half shade and keep the bounced hue.
        amount = np.clip(lum, 0, 1) ** .75
        tint = np.clip(li / np.maximum(lum, .02), .6, 1.6)
        shade = .62 + .42 * amount if o.name.endswith(':leaf') else .30 + .74 * amount
        cool = np.array([.95, .97, 1.10], np.float32)
        hue = tint ** .85 * (cool + (1 - cool) * amount)
        col[:, :3] *= shade * hue
    col[:, :3] = np.clip(col[:, :3], 0, 1)
    col[:, 3] = 1
    me.color_attributes['Col'].data.foreach_set('color', col.ravel())
    me.color_attributes.active_color = me.color_attributes['Col']
    me.color_attributes.render_color_index = me.color_attributes.active_color_index
    key = o.name.split('_')[0], o.name.split(':')[1]
    stats[key] = stats.get(key, 0) + len(me.polygons)
    o.name = o.name.replace(':', '-')
    me.materials.clear()
print('tris', stats)
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=str(OUT / 'street.glb'), export_format='GLB', use_selection=True, export_yup=True,
                          export_materials='NONE', export_vertex_color='ACTIVE', export_all_vertex_colors=False, export_animations=False,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                          export_draco_position_quantization=14, export_draco_normal_quantization=7,
                          export_draco_texcoord_quantization=12, export_draco_color_quantization=8)
(OUT / 'street.json').write_text(json.dumps(dict(
    hide=sorted({*FRONT, *QUAY}),
    props=['K_wire_span', 'K_laundry_span', 'K_bunting', 'K_cat', 'K_crate', 'K_tup_cart', 'K_chairs_plastic', 'K_planter', 'K_bucket', 'K_pot', 'K_lamp_street', 'K_scooter', 'K_elecbox', 'K_trash'],
    gap=[[round(x, 2), round(z, 2)] for x, z in quay.GAP],
    zone=[[round(x, 2), round(z, 2)] for x, z in ground.ZONE], steps=ground.STEPS)))
log('written', (OUT / 'street.glb').stat().st_size)
