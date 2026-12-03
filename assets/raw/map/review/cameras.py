# Fixed review cameras for the city (Blender coordinates, Z up). Every map stage (blockout, kit dressing,
# skyline) renders these same views so the images compare 1:1.
# Use from a headless script with city.blend open:
#   sys.path.insert(0, r"...\assets\raw\map\review"); import cameras; cameras.render_all(out_dir)
# Street views sit in the right lane at car-camera height (~2.5 m over the road), 70 deg vertical FOV.
import math
import os

import bpy
from mathutils import Vector

CAMERAS = [
    # name, location, target, ortho scale (None = perspective)
    ("overview", (-15.0, 15.0, 600.0), (-15.0, 15.0, 0.0), 660.0),
    ("overview_legend", (-15.0, 15.0, 600.0), (-15.0, 15.0, 0.0), 660.0),  # district colours + legend
    ("sea_corridor", (35.5, 191.5, 9.0), (260.0, 176.0, 0.5), None),  # mahalle hill street down to the Bosphorus
    ("mahalle_stairs", (-57.6, 141.1, 6.7), (-43.6, 183.6, 9.0), None),  # uphill alley (stairs trap candidate)
    ("mahalle_crest", (-65.6, 229.0, 12.5), (-19.1, 249.7, 11.5), None),  # crest lane east, toward the mosque precinct
    ("carsi_alley", (-146.1, -11.5, 2.5), (-168.1, -42.6, 1.5), None),  # into the covered bazaar street
    ("meydan_hub", (-0.5, -58.2, 2.5), (0.0, 0.0, 3.0), None),  # shift spawn, north to the roundabout
    ("sahil_quay", (181.4, 87.5, 2.5), (232.0, 10.0, 1.0), None),  # quay avenue round the cove to the cape
    ("sanayi_ramp", (6.2, -140.6, 2.5), (65.5, -131.5, 1.5), None),  # ramp avenue, east
]
FOV_DEG = 70.0


def _setup(sc):
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        try:
            sc.render.engine = engine
            break
        except Exception:
            pass
    sc.view_settings.view_transform = "Standard"
    if not sc.world:
        sc.world = bpy.data.worlds.new("review_world")
    w = sc.world
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.55, 0.72, 0.88, 1)
    bg.inputs["Strength"].default_value = 0.45
    sun = bpy.data.objects.get("review_sun")
    if not sun:
        ld = bpy.data.lights.new("review_sun", "SUN")
        ld.energy = 1.6
        ld.color = (1.0, 0.94, 0.84)
        ld.angle = math.radians(2)
        sun = bpy.data.objects.new("review_sun", ld)
        sc.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(48), 0, math.radians(-35))


def _camera(sc, name, loc, target, ortho):
    cd = bpy.data.cameras.get("review_cam") or bpy.data.cameras.new("review_cam")
    co = bpy.data.objects.get("review_cam") or bpy.data.objects.new("review_cam", cd)
    if co.name not in sc.collection.objects:
        sc.collection.objects.link(co)
    cd.clip_start, cd.clip_end = 0.1, 5000
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho
    else:
        cd.type = "PERSP"
        cd.sensor_fit = "VERTICAL"
        cd.angle_y = math.radians(FOV_DEG)
    co.location = loc
    up = "Y"
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", up).to_euler()
    sc.camera = co
    return co


def render_all(out_dir, names=None, size=(1600, 900), overview_size=(1400, 1400)):
    sc = bpy.context.scene
    _setup(sc)
    os.makedirs(out_dir, exist_ok=True)
    done = []
    for name, loc, target, ortho in CAMERAS:
        if names and name not in names:
            continue
        _camera(sc, name, loc, target, ortho)
        sc.render.resolution_x, sc.render.resolution_y = overview_size if ortho else size
        sc.render.filepath = os.path.join(out_dir, name + ".png")
        bpy.ops.render.render(write_still=True)
        done.append(sc.render.filepath)
    return done
