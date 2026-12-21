# Rasterises an SVG logo with Blender (io_curve_svg import, flat emission, transparent film):
#   blender -b --factory-startup --python-exit-code 1 -P svg_raster.py -- <in.svg> <out.png> <width px>
import bpy, sys, addon_utils
args = sys.argv[sys.argv.index("--") + 1:]
svg, out, W = args[0], args[1], int(args[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
for mod in ("io_curve_svg",):
    try:
        addon_utils.enable(mod, default_set=True)
    except Exception as e:
        print("enable fail", mod, e)
print("has op", hasattr(bpy.ops.import_curve, "svg"))
bpy.ops.import_curve.svg(filepath=svg)
obs = [o for o in bpy.context.scene.objects if o.type == "CURVE"]
print("curves", len(obs))
from mathutils import Vector
xs, ys = [], []
for o in obs:
    for v in o.bound_box:
        p = o.matrix_world @ Vector(v)
        xs.append(p.x); ys.append(p.y)
x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
print("bbox", x0, x1, y0, y1)
for o in obs:
    for m in o.data.materials:
        if m is None: continue
        col = m.diffuse_color
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes): nt.nodes.remove(n)
        e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = col; e.inputs[1].default_value = 1.0
        o_ = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(e.outputs[0], o_.inputs[0])
sc = bpy.context.scene
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
w, h = x1 - x0, y1 - y0
cam.data.ortho_scale = max(w, h)
cam.location = ((x0 + x1) / 2, (y0 + y1) / 2, 10)
sc.render.resolution_x = W
sc.render.resolution_y = int(W * h / w)
sc.render.film_transparent = True
sc.render.engine = "BLENDER_EEVEE"
sc.view_settings.view_transform = "Standard"
sc.render.filepath = out
try:
    sc.eevee.taa_render_samples = 16
except Exception:
    pass
bpy.ops.render.render(write_still=True)
