"""Look at modules without the game: blender -b --factory-startup -P tools/map/kit3/preview.py -- <kit.glb> <out.jpg> name[,name...] [--cols=4] [--yaw=20] [--pitch=8] [--size=1600x900] [--night]

A name is a module, or modules stacked with + and an optional @x/y/z offset in metres (Blender axes: x right, y into the
building, z up): P_gr_w6_a+P_up_w6_f3_a+P_roof_w6_tile@0/0/13.2. End a name with ~ for its far version. Paints alternate."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index('--') + 1:]
opts = dict(a[2:].split('=') if '=' in a else (a[2:], '') for a in args if a.startswith('--'))
src, out, names = [a for a in args if not a.startswith('--')]
MAP = Path(__file__).resolve().parents[3] / 'public/map'
PAINTS = [0xE8745C, 0xE9B949, 0x55B5A6, 0xF1DDB2, 0xF0A77F, 0xA9B45C, 0x86B9CC, 0xD98A86]
SUN = (-.527, .369, .766)


def lin(h): return [((v / 12.92) if v <= .04045 else ((v + .055) / 1.055) ** 2.4) ** .66 for v in ((h >> s & 255) / 255 for s in (16, 8, 0))]


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.import_scene.gltf(filepath=str(Path(src).resolve()))
roots = {o.name.split('.')[0]: o for o in bpy.data.objects if o.parent is None}
for o in bpy.data.objects:
    o.hide_render = True


def material(name, paint):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, bsdf = m.node_tree, m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = .85
    tex, vc = nt.nodes.new('ShaderNodeTexImage'), nt.nodes.new('ShaderNodeVertexColor')
    shop = name.startswith('P_shop')
    tex.image = bpy.data.images.load(str(MAP / ('kit3_shop.webp' if shop else 'pilot/atlas.webp')), check_existing=True)
    vc.layer_name = 'Color'
    share, white, mix, mul = nt.nodes.new('ShaderNodeMapRange'), nt.nodes.new('ShaderNodeVectorMath'), nt.nodes.new('ShaderNodeVectorMath'), nt.nodes.new('ShaderNodeVectorMath')
    share.inputs['From Min'].default_value, share.inputs['From Max'].default_value = .55, 1
    white.operation, mix.operation, mul.operation = 'SCALE', 'ADD', 'MULTIPLY'
    white.inputs[0].default_value = [c - 1 for c in paint]
    link = nt.links.new
    link(vc.outputs['Alpha'], share.inputs['Value'])
    link(share.outputs[0], white.inputs['Scale'])
    link(vc.outputs['Color'], mix.inputs[0])
    link(white.outputs[0], mix.inputs[1])
    link(mix.outputs[0], mul.inputs[0])
    link(tex.outputs['Color'], mul.inputs[1])
    link(mul.outputs[0], bsdf.inputs['Base Color'])
    if name.startswith('P_leaf'):
        link(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    if 'night' in opts and name.startswith(('P_glass', 'P_shop')):
        glow = nt.nodes.new('ShaderNodeTexImage')
        glow.image = bpy.data.images.load(str(MAP / ('kit3_shop_glow.webp' if shop else 'pilot/atlas_glow.webp')), check_existing=True)
        link(glow.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = 1.6
    m.use_backface_culling = not name.startswith('P_leaf')  # a face wound the wrong way is a hole, as in the game
    return m


items, W, H = names.split(','), 0, 0
yaw = math.radians(float(opts.get('yaw', 20)))
cols = int(opts.get('cols', min(4, len(items))))
groups = []
for i, item in enumerate(items):
    paint, made, lo, hi = lin(PAINTS[i % 8]), [], Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for piece in item.split('+'):
        name, _, at = piece.partition('@')
        off = Vector([float(v) for v in at.split('/')] if at else (0, 0, 0))
        root = roots.get(name) or sys.exit(f'no module {name}')
        for o in [root, *root.children_recursive]:
            if o.type != 'MESH':
                continue
            c = o.copy()
            c.data, c.parent, c.hide_render = o.data.copy(), None, False
            c.matrix_world = Matrix.Translation(off) @ o.matrix_world
            for k, m in enumerate(c.data.materials):
                c.data.materials[k] = material(m.name, paint)
            bpy.context.scene.collection.objects.link(c)
            made.append(c)
            for v in c.bound_box:
                p = c.matrix_world @ Vector(v)
                lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
    groups.append((made, lo, hi))
    W, H = max(W, (hi.x - lo.x) * math.cos(yaw) + min(hi.y - lo.y, 4) * abs(math.sin(yaw)) + .6), max(H, hi.z - lo.z + .6)
for i, (made, lo, hi) in enumerate(groups):
    spin = Matrix.Translation((i % cols * W + W / 2, 0, -(i // cols) * H - lo.z)) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Translation((-(lo.x + hi.x) / 2, -lo.y, 0))
    for o in made:
        o.matrix_world = spin @ o.matrix_world
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.eevee.taa_render_samples = 24
rows = -(-len(items) // cols)
rx, ry = map(int, opts['size'].split('x')) if 'size' in opts else (1600, max(200, min(1800, round(1600 * rows * H / (cols * W)))))
sc.render.resolution_x, sc.render.resolution_y = rx, ry
sc.view_settings.view_transform = 'Standard'
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy, sun.data.color, sun.data.angle = (.15 if 'night' in opts else 3.2), (1, .84, .62), .01
sun.rotation_euler = Vector((-.45, -.6, .7)).to_track_quat('Z', 'Y').to_euler()
sc.collection.objects.link(sun)
sc.world = bpy.data.worlds.new('w')
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes['Background']
bg.inputs[0].default_value, bg.inputs[1].default_value = (.62, .74, .95, 1), (.12 if 'night' in opts else .9)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = max(cols * W, rows * H * rx / ry) if rx >= ry else max(rows * H, cols * W * ry / rx)
centre = Vector((cols * W / 2, 0, H / 2 - (rows - 1) * H / 2))
a = math.radians(float(opts.get('pitch', 8)))
cam.location = centre + Vector((0, -60 * math.cos(a), 60 * math.sin(a)))
cam.rotation_euler = (centre - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.camera = cam
sc.render.image_settings.file_format = 'JPEG'
sc.render.filepath = str(Path(out).resolve())
bpy.ops.render.render(write_still=True)
