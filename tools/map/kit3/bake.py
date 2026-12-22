"""Run by build.py inside Blender: soft sky light and colour bounce per vertex.
blender -b --factory-startup -P bake.py -- in.npz out.npy samples

in: v, n, t, col of everything in one array, with the surroundings (ground, walls next door) as extra triangles at the end."""
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

src, dest, samples = sys.argv[sys.argv.index('--') + 1:]
d = np.load(src)
v, n, t, col, count = d['v'], d['n'], d['t'], d['col'], int(d['count'])
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        for q in prefs.devices:
            q.use = q.type == kind
        sc.cycles.device = 'GPU'
        break
    except TypeError:
        pass
sc.cycles.samples = int(samples)
sc.cycles.use_denoising = False
sc.cycles.max_bounces = sc.cycles.diffuse_bounces = 3
sc.world = bpy.data.worlds.new('sky')
sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
mat = bpy.data.materials.new('m')
mat.use_nodes = True
vc = mat.node_tree.nodes.new('ShaderNodeVertexColor')
vc.layer_name = 'Col'
mat.node_tree.links.new(vc.outputs['Color'], mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])

# A corner covered by something thin (a wall under a window frame) would bake black and darken the whole strip: it takes
# its light from a speck of a triangle 13 cm in front of it instead. Under something deeper it keeps a floor of light.
tree = BVHTree.FromPolygons(v.tolist(), t.tolist())
hits = [tree.ray_cast(Vector(p) + Vector(q) * .003, Vector(q), .45)[3] for p, q in zip(v[:count].tolist(), n[:count].tolist())]
covered = [i for i, h in enumerate(hits) if h is not None]
proxy = [i for i in covered if hits[i] < .12]
base = len(v)
if proxy:
    c, q = v[proxy] + n[proxy] * .13, n[proxy]
    a = np.cross(q, np.where(np.abs(q[:, 2:]) < .9, [[0, 0, 1]], [[1, 0, 0]]))
    a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6)
    b = np.cross(q, a)
    v = np.concatenate([v, np.stack([c, c + a * .004, c + b * .004], 1).reshape(-1, 3)])
    n = np.concatenate([n, np.repeat(q, 3, 0)])
    t = np.concatenate([t, np.arange(base, base + 3 * len(proxy)).reshape(-1, 3)])
    col = np.concatenate([col, np.full((3 * len(proxy), 3), .5)])
me = bpy.data.meshes.new('bake')
me.vertices.add(len(v))
me.vertices.foreach_set('co', v.astype(np.float32).ravel())
me.loops.add(t.size)
me.loops.foreach_set('vertex_index', t.astype(np.int32).ravel())
me.polygons.add(len(t))
me.polygons.foreach_set('loop_start', np.arange(0, t.size, 3, np.int32))
me.materials.append(mat)
me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.concatenate([col, np.ones((len(col), 1))], 1).astype(np.float32).ravel())
me.color_attributes.active_color = me.color_attributes.new('Light', 'FLOAT_COLOR', 'POINT')
me.update()
me.polygons.foreach_set('use_smooth', np.ones(len(t), bool))
me.normals_split_custom_set_from_vertices(n.tolist())
o = bpy.data.objects.new('bake', me)
sc.collection.objects.link(o)
o.select_set(True)
bpy.context.view_layer.objects.active = o
bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, target='VERTEX_COLORS')
li = np.empty(len(v) * 4, np.float32)
me.color_attributes['Light'].data.foreach_get('color', li)
li = li.reshape(-1, 4)[:, :3]
li[proxy] = np.maximum(li[proxy], li[base::3][:len(proxy)])
li[covered] = np.maximum(li[covered], .42)
np.save(dest, li[:count])
