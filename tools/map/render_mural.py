# The painted-street trap's mural (world/traps.ts 'mural'): a real view down a mahalle street of the Blender city,
# rendered so that it is geometrically exact on a wall 14 m ahead of a car camera 2.9 m up (off-axis frustum framing
# the wall rectangle, near clip on the wall plane). The game stretches the painted curbs onto the real ones.
#   blender --background assets/raw/map/city/city_dressed.blend --python tools/map/render_mural.py
# -> public/map/mural.webp (+ assets/raw/map/review/city/mural_src.png)
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "map", "city"))
sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "map", "review"))
import render_city  # noqa: E402  (setup() only: light, sky, fog, sea, skyline)
import cameras  # noqa: E402

# Must match MURAL in src/world/traps.ts.
ROAD, SIDEWALK, H = 8.0, 2.5, 12.0   # tall enough that the painted rooflines, not the frame, end it
HALF = ROAD / 2 + SIDEWALK
WALL_D = 14.0   # wall distance from the camera
EYE = 2.9       # camera height over the road at the wall
EDGE, S_CAM, BACK = 29, 3.0, False   # mahalle street running down to the Bosphorus (not a trap in the render)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TEST = ARGS[0] == "test" if ARGS else False
if TEST:   # -- test <edge> <s_cam> <back 0|1>: low-res candidate into the review folder
    EDGE, S_CAM, BACK = int(ARGS[1]), float(ARGS[2]), ARGS[3] == "1"

render_city.setup()
sc = bpy.context.scene
# Untonemapped: the game applies its own ACES once (AgX baked in + ACES in game washed the mural out)
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
import json  # noqa: E402
e = json.load(open(cameras.CITY_JSON, encoding="utf8"))["edges"][EDGE]
Le = sum(math.dist(e["pts"][k], e["pts"][k + 1]) for k in range(len(e["pts"]) - 1))
sc_, sw_ = (Le - S_CAM, Le - S_CAM - WALL_D) if BACK else (S_CAM, S_CAM + WALL_D)
p0, d = cameras._edge_at(e, sc_)
pw, _ = cameras._edge_at(e, sw_)
if BACK:
    d = [-d[0], -d[1]]
g2b = lambda q: Vector((q[0], -q[2], q[1]))
cam_loc = g2b(p0)
cam_loc.z = pw[1] + EYE
fwd = Vector((d[0], -d[1], 0)).normalized()

cd = bpy.data.cameras.new("mural_cam")
co = bpy.data.objects.new("mural_cam", cd)
sc.collection.objects.link(co)
co.location = cam_loc
co.rotation_euler = fwd.to_track_quat("-Z", "Y").to_euler()
cd.sensor_fit = "HORIZONTAL"
cd.angle_x = 2 * math.atan(HALF / WALL_D)
cd.clip_start = WALL_D
cd.clip_end = 3000
W_PX = 1024
H_PX = round(W_PX * H / (2 * HALF))
cd.shift_y = (H / 2 - EYE) / (2 * HALF)
sc.camera = co
sc.render.resolution_x, sc.render.resolution_y = W_PX, H_PX
sc.render.resolution_percentage = 100
sc.render.use_compositing = True
# The sky stays see-through (alpha-tested in game): the wall's top edge follows the painted rooflines and the
# game's own sky shows above them, whatever the time of day.
sc.render.film_transparent = True
sc.render.image_settings.color_mode = "RGBA"
sc.render.use_compositing = False   # no baked haze: the game fogs the wall at its own distance
out_png = os.path.join(ROOT, "assets", "raw", "map", "review", "city",
                       f"mural_test_{EDGE}_{int(BACK)}.png" if TEST else "mural_src.png")
if TEST:
    sc.render.resolution_percentage = 50
sc.render.filepath = out_png
sc.render.image_settings.file_format = "PNG"
bpy.ops.render.render(write_still=True)
if TEST:
    raise SystemExit(0)
img = bpy.data.images.load(out_png)
img.file_format = "WEBP"
sc.render.image_settings.file_format = "WEBP"
sc.render.image_settings.quality = 82
img.save_render(os.path.join(ROOT, "public", "map", "mural.webp"), scene=sc)
print("MURAL_OK", W_PX, H_PX)
