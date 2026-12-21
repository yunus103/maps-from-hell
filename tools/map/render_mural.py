# The painted-street trap's murals (world/traps.ts 'mural'): at each authored spot in src/world/muralSpots.json the
# wall carries the real view of that same street beyond it, rendered from the Beşiktaş blend so that it is
# geometrically exact from the chase camera of a car approaching in its lane (camera WALL_D before the wall, EYE above
# the road under the car; off-axis frustum framing the painted face, near clip on its plane). One render per
# face, side by side in one image: left = the face a car driving a->b sees (looking towards b), right = b->a.
#   blender --background assets/raw/map/besiktas/besiktas_dressed.blend --python tools/map/render_mural.py [-- ids]
#     -> public/map/besiktas/murals/<id>.webp
#   ... -- test <edge> <s_wall> [<edge> <s_wall> ...]: half-res candidates (no spot needed) into the scratch dir
#     MURAL_TEST_DIR (default assets/raw/map/review/besiktas/murals)
# Spot geometry must match traps.ts: the wall spans building line to building line (edge width / 2 + sidewalk each
# side), MURAL_H tall, centred on the edge's centreline point nearest the spot's (x, z).
import json
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "map", "city"))
import render_city  # noqa: E402  (setup() only: light, sky, sea)

MAP = "besiktas"
CITY_JSON = os.path.join(ROOT, "public", "map", MAP, "city.json")
SPOTS_JSON = os.path.join(ROOT, "src", "world", "muralSpots.json")
OUT_DIR = os.path.join(ROOT, "public", "map", MAP, "murals")
TEST_DIR = os.environ.get("MURAL_TEST_DIR", os.path.join(ROOT, "assets", "raw", "map", "review", MAP, "murals"))
WATER_Z = -1.2   # Beşiktaş skyline cards' sea level (as backdrop.ts places them)

# Must match src/world/traps.ts (MURAL) and the chase camera (6.2 m behind the car, 2.9 m up).
H = 12.0          # wall height: tall enough that the painted rooflines, not the frame, end it
FACE_D = 0.3      # each painted face sits this far from the wall's centre line
WALL_D = 14.0     # camera distance from the painted face
CAM_BACK = 6.2    # camera behind the car: the car (and the road height under it) is WALL_D - CAM_BACK from the wall
EYE = 2.9         # camera height over the road under the car
W_PX = 1024       # per face

# The game's daytime light (src/lighting.ts DAY), so the paint matches the street around it: the wall is unlit in game
# (scaled by the time of day there), so this render is the lit street itself. Stored 2 stops down (EXPOSURE) so lit
# facades above 1.0 survive the 8-bit image; traps.ts GAIN brings it back (and is calibrated in game).
EXPOSURE = -2.0
SUN = {"azimuth": 235, "elevation": 50, "color": 0xffdfb5, "strength": 3.05}   # azimuth 0 = game +Z
# three.js lights a Lambert surface with hemisphere intensity / pi; a Blender world of strength S gives S: so / pi.
HEMI = {"sky": 0xbeddfd, "ground": 0xf0b88d, "strength": 1.65 / math.pi}
# Game fog (three.js Fog: smoothstep over planar view depth), baked in for everything beyond the wall: the colour is
# lighting.ts's fog by day, skyHorizon lerped to skyTop by FOG_BLUE + 0.16, in linear sRGB.
FOG = {"near": 22.0, "far": 270.0, "color": (0.568, 0.651, 0.726)}

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TEST = bool(ARGS) and ARGS[0] == "test"

city = json.load(open(CITY_JSON, encoding="utf8"))
SIDEWALK = city["sidewalk"]


def cum_of(e):
    c = [0.0]
    for k in range(1, len(e["pts"])):
        c.append(c[-1] + math.dist(e["pts"][k - 1], e["pts"][k]))
    return c


def sample(e, s):
    """roadGraph.sample at arc length s (3D, clamped): point (game coords) and the segment's unit XZ direction."""
    pts, c = e["pts"], cum_of(e)
    s = min(max(s, 0.0), c[-1])
    i = 1
    while i < len(pts) - 1 and c[i] < s:
        i += 1
    p, q = pts[i - 1], pts[i]
    seg = c[i] - c[i - 1]
    k = (s - c[i - 1]) / seg if seg > 0 else 0.0
    l = math.hypot(q[0] - p[0], q[2] - p[2]) or 1.0
    return [p[j] + (q[j] - p[j]) * k for j in range(3)], ((q[0] - p[0]) / l, (q[2] - p[2]) / l)


def project(e, x, z):
    """Nearest centreline point to (x, z): (arc length, XZ distance), as roadGraph's project()."""
    pts, c = e["pts"], cum_of(e)
    best = (0.0, math.inf)
    for i in range(1, len(pts)):
        p, q = pts[i - 1], pts[i]
        dx, dz = q[0] - p[0], q[2] - p[2]
        l2 = dx * dx + dz * dz
        u = min(max(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0.0), 1.0) if l2 > 0 else 0.0
        d = math.hypot(p[0] + dx * u - x, p[2] + dz * u - z)
        if d < best[1]:
            best = (c[i - 1] + u * (c[i] - c[i - 1]), d)
    return best


def resolve(spot):
    """The edge a spot sits on and the wall's arc length (traps.ts muralCandidates does the same)."""
    best = None
    for i, e in enumerate(city["edges"]):
        s, d = project(e, spot["x"], spot["z"])
        if d <= 3 and (best is None or d < best[2]):
            best = (i, s, d)
    if best is None:
        raise SystemExit(f"spot {spot['id']}: no street within 3 m of ({spot['x']}, {spot['z']})")
    return best[0], best[1]


def ground_xz(e, x, z):
    s, _ = project(e, x, z)
    return sample(e, s)[0][1]


g2b = lambda x, y, z: Vector((x, -z, y))


def setup():
    render_city.ROOT = os.path.join(ROOT, "_none_")   # setup() would import the original city's skyline
    render_city.setup()
    sc = bpy.context.scene
    # Untonemapped: the game applies its own tone mapping once (AgX baked in + the game's ACES washed it out).
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = EXPOSURE
    sc.render.film_transparent = True   # sky see-through (alpha-tested in game): the game's own sky shows above
    sc.render.image_settings.color_mode = "RGBA"
    game_light(sc)
    game_fog(sc)
    for f in ("skyline.glb", "skyline_mid.glb"):
        p = os.path.join(ROOT, "public", "map", MAP, f)
        if os.path.exists(p):
            before = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=p)
            for o in set(bpy.data.objects) - before:
                if o.parent is None:
                    o.location.z += WATER_Z
    cd = bpy.data.cameras.new("mural_cam")
    co = bpy.data.objects.new("mural_cam", cd)
    sc.collection.objects.link(co)
    sc.camera = co
    return sc, co, cd


def game_light(sc):
    sun = bpy.data.objects["city_sun"]
    az, el = math.radians(SUN["azimuth"]), math.radians(SUN["elevation"])
    to_sun = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))   # game -> Blender
    sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = SUN["strength"]
    sun.data.color = render_city.srgb(SUN["color"])
    # render_city's world: camera rays see its sky (cut out anyway), every other ray its hemisphere fill.
    nt = sc.world.node_tree
    fill = [n for n in nt.nodes if n.type == "BACKGROUND" and n.inputs["Color"].is_linked
            and n.inputs["Strength"].default_value != 1.0][0]
    fill.inputs["Strength"].default_value = HEMI["strength"]
    mix = fill.inputs["Color"].links[0].from_node
    mix.inputs[6].default_value = (*render_city.srgb(HEMI["ground"]), 1)
    mix.inputs[7].default_value = (*render_city.srgb(HEMI["sky"]), 1)


def game_fog(sc):
    sc.view_layers[0].use_pass_z = True
    ng = bpy.data.node_groups.new("mural_fog", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    mr = ng.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value = FOG["near"]
    mr.inputs["From Max"].default_value = FOG["far"]
    ng.links.new(rl.outputs["Depth"], mr.inputs["Value"])
    mix = ng.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    ng.links.new(mr.outputs["Result"], mix.inputs[0])
    ng.links.new(rl.outputs["Image"], mix.inputs[6])
    mix.inputs[7].default_value = (*FOG["color"], 1)
    alpha = ng.nodes.new("CompositorNodeSetAlpha")
    ng.links.new(mix.outputs[2], alpha.inputs["Image"])
    ng.links.new(rl.outputs["Alpha"], alpha.inputs["Alpha"])
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(alpha.outputs[0], out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True


def face(sc, co, cd, e, s_wall, sign, path, scale):
    """Render the face a car sees driving along the edge in direction `sign` (+1 = a->b) into `path`."""
    wall, d = sample(e, s_wall)
    dx, dz = d[0] * sign, d[1] * sign                         # travel direction (game XZ)
    half = e["width"] / 2 + SIDEWALK
    lat = 0.0 if e["oneWay"] else e["width"] / 4              # right-hand lane centre (one-way: the middle)
    rx, rz = -dz, dx                                          # right of travel (game: left is (dz, -dx))
    back = WALL_D + FACE_D
    cx, cz = wall[0] - dx * back + rx * lat, wall[2] - dz * back + rz * lat
    car_d = back - CAM_BACK
    cy = ground_xz(e, wall[0] - dx * car_d, wall[2] - dz * car_d) + EYE
    co.location = g2b(cx, cy, cz)
    co.rotation_euler = Vector((dx, -dz, 0)).to_track_quat("-Z", "Y").to_euler()
    cd.type = "PERSP"
    cd.sensor_fit = "HORIZONTAL"
    cd.angle_x = 2 * math.atan(half / WALL_D)
    cd.clip_start = WALL_D
    cd.clip_end = 3000
    cd.shift_x = -lat / (2 * half)
    cd.shift_y = (wall[1] + H / 2 - cy) / (2 * half)
    sc.render.resolution_x = W_PX
    sc.render.resolution_y = round(W_PX * H / (2 * half))
    sc.render.resolution_percentage = scale
    sc.render.filepath = path
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def side_by_side(left, right, out_webp):
    a = bpy.data.images.load(left)
    b = bpy.data.images.load(right)
    w, h = a.size
    import numpy as np
    pa = np.array(a.pixels[:], dtype=np.float32).reshape(h, w, 4)
    pb = np.array(b.pixels[:], dtype=np.float32).reshape(h, w, 4)
    img = bpy.data.images.new("mural_atlas", 2 * w, h, alpha=True)
    img.pixels = np.concatenate([pa, pb], axis=1).ravel()
    img.filepath_raw = out_webp
    img.file_format = "WEBP"
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "WEBP"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.image_settings.quality = 82
    img.save_render(out_webp, scene=sc)
    sc.render.image_settings.file_format = "PNG"


def main():
    sc, co, cd = setup()
    if TEST:
        os.makedirs(TEST_DIR, exist_ok=True)
        pairs = ARGS[1:]
        for k in range(0, len(pairs), 2):
            ei, s_wall = int(pairs[k]), float(pairs[k + 1])
            e = city["edges"][ei]
            for sign, tag in ((1, "ab"), (-1, "ba")):
                face(sc, co, cd, e, s_wall, sign, os.path.join(TEST_DIR, f"test_{ei}_{int(s_wall)}_{tag}.png"), 50)
            print("MURAL_TEST", ei, s_wall)
        return
    spots = json.load(open(SPOTS_JSON, encoding="utf8"))[MAP]
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(TEST_DIR, exist_ok=True)
    for spot in spots:
        if ARGS and spot["id"] not in ARGS:
            continue
        ei, s_wall = resolve(spot)
        e = city["edges"][ei]
        pngs = []
        for sign, tag in ((1, "ab"), (-1, "ba")):
            pngs.append(os.path.join(TEST_DIR, f"{spot['id']}_{tag}.png"))
            face(sc, co, cd, e, s_wall, sign, pngs[-1], 100)
        side_by_side(pngs[0], pngs[1], os.path.join(OUT_DIR, f"{spot['id']}.webp"))
        print("MURAL_OK", spot["id"], "edge", ei, "s", round(s_wall, 1))


main()
