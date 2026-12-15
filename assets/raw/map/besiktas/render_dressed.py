# Review renders of the dressed Beşiktaş -> assets/raw/map/review/besiktas/dressed_<view>.png, with the original
# city's review light (render_city.setup + render_v8.warm_grade: warm low sun, sky + hemisphere fill, EEVEE AO, mist)
# and the Beşiktaş skyline cards (public/map/besiktas/skyline*.glb, sea level = WATER_Z, as backdrop.ts places them).
#   blender --background assets/raw/map/besiktas/besiktas_dressed.blend --python assets/raw/map/besiktas/render_dressed.py [-- names]
# Views: (name, camera (x, y, h over ground), target (x, y, h over ground), vertical fov). Ground = the first hit
# straight down, so the cameras follow the slopes.
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "review"))
sys.path.insert(0, os.path.join(HERE, "..", "city"))
import cameras  # noqa: E402
import render_city  # noqa: E402
import render_v8  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.join(HERE, "..", "review", "besiktas", "s3b")
SUFFIX = os.environ.get("REVIEW_SUFFIX", "")
WATER_Z = -1.2
VIEWS = [
    ("top", (-40, -10, 800), (-40, -10, 0), -900),
    ("sw_air", (-350, -190, 500), (-350, -190, 0), -280),
    ("overview", (300, -450, 300), (-40, 20, 0), 50),
    ("kartal", (44, -18, 2.6), (36, 4, 4.5), 60),
    ("iskele", (40, -22, 2.8), (78, -93, 6), 60),
    ("iskele_road", (36, -40, 1.8), (82, -112, 6), 60),   # from Hayrettin İskelesi Sk
    ("iskele_cezayir", (97, 2, 1.8), (82, -112, 6), 60),
    ("barbaros", (148, 92, 2.4), (148, 6, 5.0), 55),
    ("barbaros_axis", (151, 190, 3.0), (148, 0, 3.0), 55),
    ("stadium", (-334, -74, 2.2), (-388, -115, 22), 95),
    ("stadium_shore", (-322, -172, 2.0), (-388, -115, 14), 75),   # from Meclis-i Mebusan Cd: the stadium free behind its forecourt
    ("stadium_base", (-322, -170, 1.6), (-360, -140, 4), 45),
    ("dolmabahce", (-330, -182, 2.8), (-354, -258, 9), 62),
    ("mosque", (-383, -245, 1.8), (-354, -258, 9), 74),   # from the shore road: the sea should sit right behind it
    ("saat_kulesi", (-288, -170, 1.7), (-313.5, -203, 12.0), 62),
    ("sinanpasa", (132, 38, 2.6), (113, 70, 9), 62),
    ("akaretler", (-2, 14, 2.4), (-62, 44, 6), 62),
    ("carsi", (55, 32, 2.4), (14, 93, 3.0), 66),
    ("balik", (13, 97, 2.4), (24, 123, 2.0), 66),
    ("shore_east", (180, 62, 2.8), (360, 112, 3.0), 62),
    ("shore_west", (-81, -14, 2.8), (-292, -138, 3.0), 62),
    ("serencebey", (177, 57, 2.4), (217, 160, 6.0), 62),
    ("oblique_carsi", (200, -150, 90), (40, 70, 0), 55),
]
CARS = {}


GROUND_OBJS = ("city_road", "city_sidewalk", "city_land", "city_courtyards", "lm_iskele_head", "city_piers")


def ground(x, y):
    best = None
    for n in GROUND_OBJS:
        o = bpy.data.objects.get(n)
        if not o:
            continue
        hit, loc, *_ = o.ray_cast(Vector((x, y, 300)), Vector((0, 0, -1)))
        if hit and (best is None or loc.z > best):
            best = loc.z
    return best or 0.0


def car_ref(name):
    """Size reference: the game's own traffic taxi (public/models/traffic/taxi.glb, ~4.4 m) parked in the view."""
    for o in [o for o in bpy.data.objects if o.name.startswith("REF_car")]:
        bpy.data.objects.remove(o, do_unlink=True)
    if name not in CARS:
        return
    x, y, yaw = CARS[name]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, "public", "models", "traffic", "taxi.glb"))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        o.name = "REF_car_" + o.name
        if o.parent is None:
            o.location = (x, y, ground(x, y))
            o.rotation_euler = (0, 0, yaw)


def skylines():
    for f in ("skyline.glb", "skyline_mid.glb"):
        p = os.path.join(ROOT, "public", "map", "besiktas", f)
        if not os.path.exists(p):
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=p)
        for o in set(bpy.data.objects) - before:
            if o.parent is None:
                o.location.z += WATER_Z


def main():
    render_city.ROOT = os.path.join(ROOT, "_none_")   # setup() would import the original city's skyline
    render_city.setup()
    render_v8.warm_grade(bpy.context.scene)
    skylines()
    sc = bpy.context.scene
    os.makedirs(OUT, exist_ok=True)
    for name, (cx, cy, ch), (tx, ty, th), fov in VIEWS:
        if ARGS and name not in ARGS:
            continue
        high = name.startswith(("overview", "oblique", "top"))
        cz = ch if high else ground(cx, cy) + ch
        tz = th if high else ground(tx, ty) + th
        cameras._camera(sc, name, (cx, cy, cz), (tx, ty, tz), -fov if fov < 0 else None)
        if fov > 0:
            sc.camera.data.angle_y = math.radians(fov)
        sc.world.mist_settings.start = 450 if high else 70
        sc.render.use_compositing = True
        sc.render.resolution_x, sc.render.resolution_y = (1600, 1600) if fov < 0 else (1600, 900)
        sc.render.resolution_percentage = 100
        car_ref(name)
        sc.render.filepath = os.path.join(OUT, f"dressed_{name}{SUFFIX}.png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", sc.render.filepath)


main()
