# Cuts a render context for one landmark group out of the dressed Beşiktaş/Karaköy scene, so landmark builders can
# render their model in its real street without loading (or touching) the whole city:
#   blender -b assets/raw/map/besiktas/besiktas_dressed.blend --python-exit-code 1 -P tools/map/lm_context.py -- \
#       <group> <x> <y> <radius> [old object names ...]
# Writes assets/raw/map/landmarks/<group>/context.blend (kit still linked from assets/raw/map/kit/kit.blend) and two
# survey renders (survey_oblique.png, survey_top.png) next to it. Never saves the source scene.
# The context keeps: kit dressing within radius + 25 m, the CITY meshes cut to radius + 15 m, the ANCHORS near the
# spot (cutscene cameras / marks), a game-like sun and sky. The named old landmark objects go to collection OLD,
# hidden in renders (builders compare against them, the patch replaces them in the game files).
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
args = sys.argv[sys.argv.index("--") + 1:]
GROUP, CX, CY, R = args[0], float(args[1]), float(args[2]), float(args[3])
OLD = args[4:]
OUT = os.path.join(ROOT, "assets", "raw", "map", "landmarks", GROUP)
os.makedirs(OUT, exist_ok=True)
C = Vector((CX, CY))


def near(p, r):
    return (Vector((p[0], p[1])) - C).length <= r


sc = bpy.context.scene
drop = set()
for name in ("GRAPH", "REGIONS", "LANDMARKS", "COL", "DRESSING_MID", "DRESSING_LOD"):
    col = bpy.data.collections.get(name)
    if col:
        drop.update(col.objects)
for o in bpy.data.collections["DRESSING"].objects:
    if not near(o.matrix_world.translation, R + 25):
        drop.add(o)
anchors = bpy.data.collections.get("ANCHORS")
if anchors:
    for o in anchors.objects:
        root = o
        while root.parent:
            root = root.parent
        if not near(root.matrix_world.translation, R + 25):
            drop.add(o)
bpy.data.batch_remove(list(drop))
for name in ("GRAPH", "REGIONS", "LANDMARKS", "COL", "DRESSING_MID", "DRESSING_LOD"):
    col = bpy.data.collections.get(name)
    if col:
        bpy.data.collections.remove(col)

old = bpy.data.collections.new("OLD")
sc.collection.children.link(old)
for o in list(bpy.data.collections["CITY"].objects):
    if o.type != "MESH":
        continue
    if o.name in OLD:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        old.objects.link(o)
        continue
    me = o.data
    if me.users > 1:
        o.data = me = me.copy()
    bm = bmesh.new()
    bm.from_mesh(me)
    mw = o.matrix_world
    dead = [f for f in bm.faces if not near(mw @ f.calc_center_median(), R + 15)]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    if not bm.faces:
        bm.free()
        bpy.data.objects.remove(o)
        continue
    bm.to_mesh(me)
    bm.free()
old.hide_render = True

# game-like daylight (src/lighting.ts DAY): sun elevation 50, azimuth 235 (0 = game +Z = Blender -Y)
for o in [o for o in sc.objects if o.type == "LIGHT"]:
    bpy.data.objects.remove(o)
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy = 4.2
sun.color = (1.0, 0.89, 0.75)
sun.angle = math.radians(2.0)
so = bpy.data.objects.new("Sun", sun)
sc.collection.objects.link(so)
az, el = math.radians(235), math.radians(50)
d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
so.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
w = sc.world or bpy.data.worlds.new("World")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.55, 0.72, 0.95, 1.0)
bg.inputs["Strength"].default_value = 0.9
sc.render.engine = "BLENDER_EEVEE"
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.film_transparent = False
try:
    sc.eevee.taa_render_samples = 16
    sc.eevee.use_shadows = True
except AttributeError:
    pass

cam = bpy.data.cameras.new("SurveyCam")
co = bpy.data.objects.new("SurveyCam", cam)
sc.collection.objects.link(co)
sc.camera = co
gz = 2.0


def look(cam_pos, target):
    co.location = cam_pos
    co.rotation_euler = (Vector(target) - Vector(cam_pos)).to_track_quat("-Z", "Y").to_euler()


# oblique from the sea side's opposite (south-west of the spot, 45 deg down) and a top-down plan
cam.type = "PERSP"
cam.lens = 30
dist = max(R * 1.2, 60)
look((CX - dist * 0.6, CY - dist * 0.6, gz + dist * 0.75), (CX, CY, gz))
sc.render.filepath = os.path.join(OUT, "survey_oblique.png")
bpy.ops.render.render(write_still=True)
cam.type = "ORTHO"
cam.ortho_scale = R * 2.0
look((CX, CY, 400.0), (CX, CY, 0.0))
co.rotation_euler = (0.0, 0.0, 0.0)
sc.render.resolution_x = sc.render.resolution_y = 1024
sc.render.filepath = os.path.join(OUT, "survey_top.png")
bpy.ops.render.render(write_still=True)
cam.type = "PERSP"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "context.blend"), relative_remap=True, compress=True)
print("CONTEXT", GROUP, "objects", len(sc.objects), "->", OUT)
