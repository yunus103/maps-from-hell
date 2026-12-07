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
FOV = {}       # per-view vertical FOV override (deg)
SUFFIX = ""    # render file suffix, e.g. "_v8" (set by the caller)

# ---- chase-camera views (the game's default chase camera: 6.2 m behind the car, 2.9 m up, ~66 deg, aimed ~8 m
# ahead), placed on the exported road graph (public/map/city.json, game coords x, y up, z = -Blender y).
CITY_JSON = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..",
                                          "public", "map", "city.json"))


def _edge_at(e, s):
    pts = e["pts"]
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]
        L = math.dist(a, b)
        if s <= L or k == len(pts) - 2:
            f = max(0.0, min(1.0, s / L))
            p = [a[i] + (b[i] - a[i]) * f for i in range(3)]
            d = [(b[0] - a[0]) / L, (b[2] - a[2]) / L]
            return p, d
        s -= L


def chase(edge, s_car, forward=True, lane=1.0, behind=6.2, up=2.9, ahead=8.0, look_h=0.6):
    """Camera (loc, target) in Blender coords for a car at arc length s_car on `edge`, driving a->b (forward)
    or b->a, in the right-hand lane `lane` lanes' width off the centre line."""
    import json
    e = json.load(open(CITY_JSON, encoding="utf8"))["edges"][edge]
    L = sum(math.dist(e["pts"][k], e["pts"][k + 1]) for k in range(len(e["pts"]) - 1))
    s = s_car if forward else L - s_car
    p, d = _edge_at(e, s)
    if not forward:
        d = [-d[0], -d[1]]
    right = (-d[1], d[0])            # game x/z: right of travel
    off = lane * e["width"] / 4
    car = (p[0] + right[0] * off, p[1], p[2] + right[1] * off)
    cam = (car[0] - d[0] * behind, car[1] + up, car[2] - d[1] * behind)
    tgt = (car[0] + d[0] * ahead, car[1] + look_h, car[2] + d[1] * ahead)
    g2b = lambda q: (q[0], -q[2], q[1])
    return g2b(cam), g2b(tgt)


def facing(edge, target_b, back=7.0, up=2.9, look_h=1.2):
    """Chase-height camera on `edge` at its point nearest the Blender-coords target, stepped `back` m away from it,
    looking at it."""
    import json
    e = json.load(open(CITY_JSON, encoding="utf8"))["edges"][edge]
    tx, tz = target_b[0], -target_b[1]
    p = min(e["pts"], key=lambda q: math.hypot(q[0] - tx, q[2] - tz))
    dx, dz = p[0] - tx, p[2] - tz
    n = math.hypot(dx, dz)
    cam = (p[0] + dx / n * back, p[1] + up, p[2] + dz / n * back)
    return (cam[0], -cam[2], cam[1]), (target_b[0], target_b[1], p[1] + look_h)


CHASE_FOV = 66.0
# round 8 (Dec 4): storefronts, the painted-road trap, the sahil terrace, from the new chase camera
CHASE_VIEWS = [
    ("chase_mechanic", lambda: chase(19, 30.0, True)),             # Oto Tamir Hüseyin (pavilion on the Çınaraltı square)
    ("chase_kirtasiye", lambda: chase(19, 4.0, False)),            # Okul Kırtasiye, opposite side of the same street
    ("chase_kebab", lambda: chase(24, 12.0, True)),                # Usta Kebap
    ("chase_mural", lambda: chase(57, 14.0, True)),                # FTUE painted-street trap (preview piece)
    ("chase_mural_near", lambda: chase(57, 25.0, True)),           # ... 9 m before the wall
    ("chase_terrace", lambda: facing(79, (161.5, 164.6, 0.0), back=4.0)),  # sahil café terrace over its low wall
    ("chase_sahil_skyline", lambda: chase(97, 6.0, True)),         # quay avenue: Bosphorus + far shore
    ("chase_mosque_w", lambda: chase(34, 40.0, True)),             # moved mosque from the west (edge 34 into node 21)
    ("chase_mosque_avlu", lambda: chase(37, 30.0, True)),          # along E_37 past the avlu wall and steps
    ("chase_mosque_e", lambda: chase(37, 25.0, False)),            # westbound on E_37 from node 22
    ("chase_meydan", lambda: chase(24, 45.0, True)),
    ("chase_mosque_n22", lambda: chase(37, 6.0, False)),           # westbound E_37 just off node 22               # the old precinct meydan, mosque beyond
]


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
