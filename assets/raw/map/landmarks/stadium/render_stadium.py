# Review renders of stadium.blend in its street context (lm_lib.link_context), round N:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/stadium/render_stadium.py -- <round> [only...]
# Writes renders/r<N>_ref_<k>.png (matching the key reference photos), r<N>_street_<k>.png (game chase camera on the
# real roads, vertical FOV 66) and r<N>_index.json. Views are given in the stadium's local frame (build_stadium.py).
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import lm_lib  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RND = int(ARGS[0]) if ARGS else 1
ONLY = set(ARGS[1:])
OUT = os.path.join(HERE, "renders")
CX, CY, YAW = -388.0, -115.0, math.radians(-51.0)
CA, SA = math.cos(YAW), math.sin(YAW)
REFS = "assets/raw/map/landmarks/stadium/refs/stadium/"
OWNER = "assets/raw/map/besiktas/refs/stadium_owner/"


def W3(lx, ly, z):
    return (CX + lx * CA - ly * SA, CY + lx * SA + ly * CA, z)


def W(lx, ly):
    return W3(lx, ly, 0)[:2]


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.MAT.clear()
    lm_lib.link_context("stadium")
    mats = lm_lib.materials()
    with bpy.data.libraries.load(os.path.join(HERE, "stadium.blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("LM_VIS", "LM_FAR")]
    sc = bpy.context.scene
    for c in dst.collections:
        sc.collection.children.link(c)
        if c.name.startswith("LM_FAR"):
            c.hide_render = True
        for o in c.objects:
            for slot in o.material_slots:
                base = slot.material.name.split(".")[0] if slot.material else None
                if base in mats:
                    slot.material = mats[base]
    sc.render.film_transparent = False


def road_z(x, y):
    pts = lm_lib.road_points(x, y, 12.0, 2.0)
    if not pts:
        return None
    p = min(pts, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
    return p[2]


def chase(name, car_l, head_l, lane=2.5, what=""):
    """Car on the road near local car_l, driving towards local head_l, in the right-hand lane."""
    cx, cy = W(*car_l)
    hx, hy = W(*head_l)
    d = Vector((hx - cx, hy - cy)).normalized()
    right = Vector((d.y, -d.x))
    # snap to the nearest road centreline point, then move into the lane
    pts = lm_lib.road_points(cx, cy, 15.0, 1.0)
    p = min(pts, key=lambda q: (q[0] - cx) ** 2 + (q[1] - cy) ** 2)
    car = (p[0] + right.x * lane, p[1] + right.y * lane)
    cam, look = lm_lib.chase_view(car, p[2], (car[0] + d.x * 50, car[1] + d.y * 50))
    return {"name": name, "kind": "street", "cam": cam, "look": look, "fov": 66.0, "what": what, "road": p[3]}


VIEWS = [
    # reference-matched views (local frame: lx towards the south-east end, ly towards Kadırgalar Cd)
    {"name": "ref_1", "kind": "ref", "ref": REFS + "01_long_side_sign_street.jpg", "cam": W3(8.0, 66.0, 4.6),
     "look": W3(2.0, 43.0, 12.5), "lens": 20, "what": "long side from the road: colonnade, entablature, sponsor lettering, roof edge"},
    {"name": "ref_2", "kind": "ref", "ref": REFS + "02_main_entrance_tower_stair_street.jpg", "cam": W3(92.0, 18.0, 1.8),
     "look": W3(56.0, 2.0, 9.0), "lens": 24, "what": "Dolmabahçe-side entrance across the avenue: tower, grand stair, terrace, store"},
    {"name": "ref_3", "kind": "ref", "ref": REFS + "03_besiktas_jk_letters_tower.jpg", "cam": W3(80.0, 2.0, 1.6),
     "look": W3(64.0, 12.0, 5.5), "lens": 22, "what": "the Beşiktaş JK letters in front of the stone tower"},
    {"name": "ref_4", "kind": "ref", "ref": REFS + "04_entrance_tower_letters_booth.jpg", "cam": W3(84.0, -14.0, 1.6),
     "look": W3(58.0, 8.0, 9.0), "lens": 20, "what": "entrance square: tower, stair, letters, store, booths, flags"},
    {"name": "ref_5", "kind": "ref", "ref": REFS + "05_aerial_roof_colonnade.jpg", "cam": W3(150.0, 95.0, 70.0),
     "look": W3(0.0, 0.0, 8.0), "lens": 32, "what": "high oblique: white pillowed roof, BEŞİKTAŞ lettering, colonnade"},
    {"name": "ref_6", "kind": "ref", "ref": REFS + "06_aerial_roof_top.png", "cam": W3(0.0, -150.0, 120.0),
     "look": W3(0.0, 0.0, 5.0), "lens": 35, "what": "drone over the south-west side: roof crest, bowl, pitch, seat lettering"},
    {"name": "ref_7", "kind": "ref", "ref": OWNER + "4.webp", "cam": W3(-190.0, 60.0, 130.0),
     "look": W3(40.0, -25.0, 0.0), "lens": 30, "what": "owner photo: aerial from the north-west towards the Bosphorus"},
    {"name": "ref_8", "kind": "ref", "ref": REFS + "07_colonnade_close_night.jpg", "cam": W3(24.0, 60.0, 4.2),
     "look": W3(12.0, 43.0, 9.0), "lens": 22, "what": "colonnade close-up from the road: piers, railing with crests, gallery"},
    {"name": "ref_9", "kind": "ref", "ref": REFS + "08_gazhane_street_side.jpg", "cam": W3(6.0, -66.0, 4.1),
     "look": W3(80.0, -36.0, 4.0), "lens": 22, "what": "Dolmabahçe Gazhane Cd: the stadium on the left, the road down to the sea"},
    {"name": "ref_10", "kind": "ref", "ref": REFS + "09_interior_stands_lettering.jpg", "cam": W3(-20.0, -20.0, 9.0),
     "look": W3(0.0, 30.0, 10.0), "lens": 18, "what": "inside the bowl: seat lettering, roof underside, trusses"},
    {"name": "back_1", "kind": "check", "cam": W3(5.0, -50.0, 4.0), "look": W3(45.0, -46.0, 2.2), "lens": 22,
     "what": "inside the Gazhane-side plaza: perimeter fence and pole flags seen from behind (two-sided check)"},
]


def street_views():
    return [
        chase("street_1", (-55.0, 69.0), (0.0, 65.0), what="Kadırgalar Cd downhill, stadium on the right: gates, flags, sponsor lettering"),
        chase("street_2", (55.0, 61.5), (0.0, 64.0), what="Kadırgalar Cd uphill from Dolmabahçe Cd, stadium on the left"),
        chase("street_3", (88.0, -36.0), (79.0, 55.0), what="HERO: Meclis-i Mebusan Cd northbound towards Beşiktaş, the Dolmabahçe entrance (tower, crest, letters, store) ahead-left"),
        chase("street_4", (79.0, 72.0), (87.0, -30.0), what="Dolmabahçe / Meclis-i Mebusan Cd towards Kabataş: the north-east corner and the entrance square ahead-right"),
        chase("street_5", (-8.0, -75.0), (60.0, -47.0), what="Dolmabahçe Gazhane Cd downhill, stadium on the left"),
        chase("street_6", (78.0, -41.0), (-19.0, -80.0), what="Dolmabahçe Gazhane Cd uphill from the avenue, the south-west long side on the right"),
    ]


# The stadium block's city_courtyards mesh has a ~2 m perimeter wall behind the sidewalks; patch.json face_clear drops
# it from the game files, so every render drops it from the context too (same polygon as build_stadium.BLOCK_WALL).
BLOCK = [(-80.0, 63.5), (68.5, 54.0), (77.5, -32.0), (-20.0, -71.0), (-100.0, -6.0)]


def inside(pt, poly):
    x, y = pt
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def drop_block_wall():
    import bmesh
    n = 0
    for ob in bpy.data.objects:
        if not ob.name.startswith("city_courtyards") or ob.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        mw = ob.matrix_world
        dead = []
        for f in bm.faces:
            nz = (mw.to_3x3() @ f.normal).normalized().z
            c = mw @ f.calc_center_median()
            dx, dy = c.x - CX, c.y - CY
            if abs(nz) < 0.3 and inside((dx * CA + dy * SA, -dx * SA + dy * CA), BLOCK):
                dead.append(f)
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(ob.data)
        bm.free()
        n += len(dead)
    print("BLOCK WALL faces dropped (patch face_clear)", n, "world polygon", [tuple(round(v, 1) for v in W(*q)) for q in BLOCK])


def drop_dressing():
    """Mirror of patch.json dress_clear / bld_clear: hide the loose kit pieces the patch removes."""
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    rules = patch["dress_clear"] + [{"poly": p, "kinds": [""]} for p in patch["bld_clear"]]
    gone = []
    for ob in bpy.data.objects:
        mod = ob.name.split("_", 1)[-1]
        t = ob.location  # no parent; matrix_world is stale until a depsgraph update
        if ob.type == "EMPTY" and any(mod.startswith(tuple(r["kinds"])) and inside((t.x, t.y), r["poly"]) for r in rules):
            ob.hide_render = ob.hide_viewport = True
            gone.append(ob.name)
    print("DRESS cleared (patch dress_clear)", gone)


def main():
    setup()
    drop_block_wall()
    drop_dressing()
    views = VIEWS + street_views()
    index = []
    for v in views:
        fn = f"r{RND}_{v['name']}.png"
        index.append({"file": fn, "kind": v["kind"], "ref": v.get("ref"), "what": v["what"]})
        if ONLY and v["name"] not in ONLY:
            continue
        lm_lib.render(os.path.join(OUT, fn), v["cam"], v["look"], fov_y=v.get("fov"), lens=v.get("lens"))
        print("RENDERED", fn, v.get("road", ""))
    index = [e for e in index if os.path.exists(os.path.join(OUT, e["file"]))]
    with open(os.path.join(OUT, f"r{RND}_index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1, ensure_ascii=False)


main()
