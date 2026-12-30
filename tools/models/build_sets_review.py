"""Pictures of a finished set as the game shows it (build_sets_run.py review): the GLB unlit in Eevee, the raw supercar under
real-time lights that follow the bake."""
import bpy
import numpy as np

import build_sets_kit as K


def patch():
    """The soft shadow the game lays under the car."""
    s = K.Mat('patch')
    x, y, _ = s.xyz()
    d = s.math('SQRT', s.add(s.math('POWER', s.max(s.sub(s.math('ABSOLUTE', x), .55), 0), 2), s.math('POWER', s.max(s.sub(s.math('ABSOLUTE', y), 1.75), 0), 2)))
    clear(s, 0x0c0805, s.mul(s.step(d, .55, .0), .92))
    return K.grid(3.6, 6.2, 2, 2, s.m, loc=(0, 0, .012), name='patch')


def clear(s, colour, alpha):
    e, t = s.node('ShaderNodeEmission', {0: colour, 1: 1.0}), s.node('ShaderNodeBsdfTransparent')
    m = s.node('ShaderNodeMixShader', {0: alpha, 1: t.outputs[0], 2: e.outputs[0]})
    s.t.links.new(m.outputs[0], s.node('ShaderNodeOutputMaterial').inputs[0])
    s.m.surface_render_method = 'BLENDED'


def picture(path):
    im = bpy.data.images.load(path)
    im.colorspace_settings.name = 'Non-Color'
    a = K.pixels(im)
    bpy.data.images.remove(im)
    return a


def review(mod, folder, glb, names, stand_in, log):
    bpy.ops.import_scene.gltf(filepath=glb)
    parts = {o.name: o for o in bpy.data.objects if o.type == 'MESH'}
    log({k: sum(len(p.vertices) - 2 for p in o.data.polygons) for k, o in parts.items()})
    for k, o in parts.items():
        if k.endswith('rays'):  # the importer leaves vertex alpha out of unlit materials
            s = K.Mat(k)
            c, a = s.attr(o.data.color_attributes[0].name)
            clear(s, c, a)
            o.data.materials.clear()
            o.data.materials.append(s.m)
    mod.stage()
    if 'bare' not in names:
        stand_in()
        patch()
    black = K.Mat('black').glow(0x000000, 0)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = 'Standard'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False

    def shot(path):
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        return picture(path)
    for name in [n for n in names if n != 'bare'] or mod.CAMS:
        eye, target, fov, size = mod.CAMS[name]
        K.camera(eye, target, fov, size)
        added = mod.pose(parts, name)  # the node whose light is added on the screen, if it shows
        tmp, out = f'{folder}tmp.png', f'{folder}{mod.NAME}_{name}.jpg'
        for o in added:
            o.hide_render = True
        a = shot(tmp)
        if added:
            held = {}
            for o in bpy.data.objects:
                if o.type == 'MESH' and o not in added:
                    held[o] = [s.material for s in o.material_slots]
                    for s in o.material_slots:
                        s.material = black
            beams = [o for o in bpy.data.objects if (o.name.endswith('rays') or o.name == 'patch') and not o.hide_render]
            for o in added:
                o.hide_render = False
            for o in beams:
                o.hide_render = True
            strength, sc.world.node_tree.nodes['Background'].inputs[1].default_value = sc.world.node_tree.nodes['Background'].inputs[1].default_value, 0
            a = np.minimum(a + shot(tmp), 1)
            sc.world.node_tree.nodes['Background'].inputs[1].default_value = strength
            for o in beams:
                o.hide_render = False
            for o, ms in held.items():
                for s, m in zip(o.material_slots, ms):
                    s.material = m
        K.save_png(a, out)
    log('done')
