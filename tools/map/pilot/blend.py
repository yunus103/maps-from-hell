"""Blender side of the pilot: G -> mesh objects, materials, light bake, preview renders."""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
TEX = ROOT / 'public/map/pilot'
SUN = (-.527, .369, .766)   # towards the sun at noon (src/lighting.ts DAY), Blender axes
MATS = {'a': 'P_atlas', 'leaf': 'P_leaf', 'glass': 'P_glass', 'road': 'P_road', 'pave': 'P_pave', 'sea': 'P_sea'}


def material(key):
    name = MATS[key]
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = .3 if key == 'glass' else .9
    vc = nt.nodes.new('ShaderNodeVertexColor')
    vc.layer_name = 'Col'
    file = TEX / {'road': 'cobble.webp', 'pave': 'paving.webp'}.get(key, 'atlas.webp')
    if file.exists():
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(file), check_existing=True)
        mul = nt.nodes.new('ShaderNodeMix')
        mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
        mul.inputs['Factor'].default_value = 1
        nt.links.new(tex.outputs['Color'], mul.inputs['A'])
        nt.links.new(vc.outputs['Color'], mul.inputs['B'])
        nt.links.new(mul.outputs['Result'], bsdf.inputs['Base Color'])
        if key == 'leaf':
            nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    else:
        nt.links.new(vc.outputs['Color'], bsdf.inputs['Base Color'])
    m.use_backface_culling = key != 'leaf'   # what the game shows: a face wound the wrong way is a hole
    return m


def to_objects(g, collection=None):
    """One object per material class of the G: <name>:<key>. Point-domain colours (no shared vertices)."""
    out = []
    v, n, uv, c = (np.array(a, np.float32) for a in (g.v, g.n, g.uv, g.c))
    # Weld what is identical, so flat areas share corners.
    key = np.concatenate([np.round(v * 2000), np.round(n * 100), np.round(uv * 8192), np.round(c * 500)], 1).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v, n, uv, c = v[first], n[first], uv[first], c[first]
    t, mats = inv.reshape(-1)[np.array(g.t, np.int64)].astype(np.int32), np.array(g.m)
    keep = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    t, mats = t[keep], mats[keep]
    for key in sorted(set(g.m)):
        tri = t[mats == key]
        used, inv = np.unique(tri, return_inverse=True)
        tri = inv.reshape(-1, 3)
        me = bpy.data.meshes.new(f'{g.name}:{key}')
        me.from_pydata(v[used].tolist(), [], tri.tolist())
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv[used][tri.ravel()].ravel())
        col = np.ones((len(used), 4), np.float32)
        col[:, :3] = c[used]
        me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', col.ravel())
        me.polygons.foreach_set('use_smooth', np.ones(len(tri), bool))
        me.normals_split_custom_set_from_vertices(n[used].tolist())
        me.materials.append(material(key))
        o = bpy.data.objects.new(me.name, me)
        (collection or bpy.context.scene.collection).objects.link(o)
        out.append(o)
    return out


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def camera(p, look, fov=60, aspect=1376 / 768):
    cam = bpy.data.cameras.new('cam')
    o = bpy.data.objects.new('cam', cam)
    bpy.context.scene.collection.objects.link(o)
    o.location = p
    o.rotation_euler = (Vector(look) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
    cam.sensor_fit = 'VERTICAL'
    cam.angle_y = math.radians(fov)   # vertical, as in three.js
    cam.clip_start, cam.clip_end = .1, 1500
    bpy.context.scene.camera = o
    return o


def render(path, p, look, fov=60, size=(1376, 768), samples=16):
    """Quick EEVEE preview in the game's noon light."""
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.eevee.taa_render_samples = samples
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform = 'Standard'
    if 'sun' not in bpy.data.objects:
        l = bpy.data.lights.new('sun', 'SUN')
        l.energy, l.color, l.angle = 3.0, (1, .80, .55), .01
        s = bpy.data.objects.new('sun', l)
        s.rotation_euler = Vector(SUN).to_track_quat('Z', 'Y').to_euler()
        sc.collection.objects.link(s)
        w = sc.world or bpy.data.worlds.new('w')
        sc.world = w
        w.use_nodes = True
        w.node_tree.nodes['Background'].inputs[0].default_value = (.55, .72, .95, 1)
        w.node_tree.nodes['Background'].inputs[1].default_value = .75
    camera(p, look, fov, size[0] / size[1])
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
