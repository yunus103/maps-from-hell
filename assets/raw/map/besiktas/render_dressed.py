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
OUT = os.path.join(HERE, "..", "review", "besiktas")
SUFFIX = os.environ.get("REVIEW_SUFFIX", "")
WATER_Z = -1.2
VIEWS = [
    ("top", (-30, 40, 800), (-30, 40, 0), -880),
    ("overview", (330, -470, 300), (-40, 20, 0), 50),
    ("kartal", (6, -82, 2.6), (10, -40, 4.5), 60),
    ("iskele", (22, -124, 2.8), (58, -205, 6), 60),
    ("barbaros", (39, -144, 2.4), (54, -118, 5.5), 60),
    ("stadium", (-282, -88, 3.0), (-372, -122, 12), 62),
    ("dolmabahce", (-140, -146, 2.8), (-215, -180, 9), 62),
    ("sinanpasa", (88, -64, 2.6), (103, -27, 9), 62),
    ("akaretler", (-150, -84, 2.4), (-100, -80, 6), 62),
    ("yildiz", (262, 160, 1.8), (300, 178, 4.0), 62),
    ("carsi", (9, 10, 2.4), (3, 50, 3.0), 66),
    ("covered", (-4, 54, 2.4), (40, 48, 3.0), 66),
    ("mahalle", (10, 140, 2.6), (24, 200, 3.0), 62),
    ("coast", (70, -66, 2.8), (182, -24, 3.0), 62),
    ("abbasaga", (22, 152, 2.6), (44, 175, 2.0), 62),
    ("works", (-268, -200, 2.6), (-318, -222, 1.5), 62),
    ("oblique_carsi", (120, -120, 70), (0, 40, 0), 55),
    # close street-level checks of the signature models, each with a car-size reference (CARS)
    ("kartal_close", (8, -57, 1.7), (10, -40, 3.0), 60),
    ("barbaros_close", (40, -138, 1.7), (54, -118, 5.0), 60),
    ("iskele_close", (34, -150, 1.7), (58, -213, 7.0), 55),
    ("vapur", (14, -160, 1.7), (72, -227, 6.0), 55),
    ("saat_kulesi", (-190, -168, 1.7), (-190, -196, 12.0), 62),
    ("stadium_street", (-293, -150, 1.7), (-372, -122, 12.0), 64),
]
# car-size reference boxes (x, y, yaw): the game car is ~4.4 x 1.8 x 1.45 m
CAR_LEN = math.atan2(-46, 18)
CARS = {"kartal_close": (4, -50, 0.0), "barbaros_close": (54, -129, 0.1), "iskele_close": (40, -160, CAR_LEN),
        "vapur": (22, -160, 0.4), "saat_kulesi": (-183, -171, 0.3), "stadium_street": (-299, -135, math.pi / 2)}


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
    for o in [o for o in bpy.data.objects if o.name.startswith("REF_car")]:
        bpy.data.objects.remove(o, do_unlink=True)
    if name not in CARS:
        return
    x, y, yaw = CARS[name]
    z = ground(x, y)
    mat = bpy.data.materials.new("REF_car_red")
    mat.diffuse_color = (0.1, 0.3, 0.7, 1)
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.1, 0.3, 0.7, 1)
    for nm, (sx, sy, sz, cz) in (("REF_car_body", (4.4, 1.8, 0.8, 0.7)), ("REF_car_cab", (2.3, 1.6, 0.4, 1.3))):
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.active_object
        o.name = nm
        o.scale = (sx, sy, sz)
        o.location = (x, y, z + cz)
        o.rotation_euler = (0, 0, yaw)
        o.data.materials.append(mat)
    dark = bpy.data.materials.new("REF_car_dark")
    dark.diffuse_color = (0.03, 0.03, 0.04, 1)
    dark.use_nodes = True
    dark.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.03, 0.03, 0.04, 1)
    cy_, sy_ = math.cos(yaw), math.sin(yaw)
    for wx in (-1.4, 1.4):   # wheels, so the size reference reads as a car and not as a placeholder block
        for wy in (-0.9, 0.9):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.33, depth=0.25, vertices=12)
            o = bpy.context.active_object
            o.name = "REF_car_wheel"
            o.location = (x + wx * cy_ - wy * sy_, y + wx * sy_ + wy * cy_, z + 0.33)
            o.rotation_euler = (math.pi / 2, 0, yaw)
            o.data.materials.append(dark)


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
