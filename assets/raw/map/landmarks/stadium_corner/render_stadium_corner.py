# Review renders of stadium_corner.blend in its street context (the shots.json cameras), round N:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/stadium_corner/render_stadium_corner.py -- <round> [ids...]
# Writes renders/r<N>_<id>.png and renders/r<N>_index.json. patch.json's face_clear / bld_clear / dress_clear are
# applied to the context first, so the replaced street and houses do not show through.
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools", "map"), HERE]
import bmesh  # noqa: E402
import bpy  # noqa: E402

import lm_lib  # noqa: E402
from corner_plan import inside  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RND = int(ARGS[0]) if ARGS else 1
ONLY = set(ARGS[1:])
OUT = os.path.join(HERE, "renders")


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.MAT.clear()
    lm_lib.SLOTS["stadium_corner"] = [14]
    lm_lib.link_context("stadium_corner")
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    rules = {}
    for r in patch["face_clear"]:
        rules.setdefault(r["object"], []).append(r["poly"])
    # whole buildings go by their centre, loose pieces by their own spot (the patcher's rule)
    far = json.load(open(os.path.join(lm_lib.LM_DIR, "_baseline", "public", "map", "besiktas", "tiles", "far.json"), encoding="utf-8"))
    in_any = lambda p, polys: any(inside(p, q) for q in polys)
    gone = {b for b, rec in enumerate(far["buildings"]) if in_any((rec["c"][0], -rec["c"][1]), patch["bld_clear"])}
    for o in list(bpy.context.scene.objects):
        polys = rules.get(o.name.split(".")[0])
        if polys and o.type == "MESH":
            mw = o.matrix_world
            bm = bmesh.new()
            bm.from_mesh(o.data)
            dead = [f for f in bm.faces if any(inside(tuple(mw @ f.calc_center_median())[:2], p) for p in polys)]
            bmesh.ops.delete(bm, geom=dead, context="FACES")
            bm.to_mesh(o.data)
            bm.free()
        elif o.type == "EMPTY":
            p = tuple(o.matrix_world.translation)[:2]
            kind = o.name.split("_", 1)[-1]
            if o.get("b") in gone if "b" in o else in_any(p, patch["bld_clear"]) or any(
                    kind.startswith(tuple(d["kinds"])) and inside(p, d["poly"]) for d in patch["dress_clear"]):
                o.hide_render = True
    mats = lm_lib.materials()
    with bpy.data.libraries.load(os.path.join(HERE, "stadium_corner.blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c == "LM_VIS"]
    for c in dst.collections:
        bpy.context.scene.collection.children.link(c)
        for o in c.objects:
            for slot in o.material_slots:
                base = slot.material.name.split(".")[0] if slot.material else None
                if base in mats:
                    slot.material = mats[base]


def road_z(x, y):
    return min(lm_lib.road_points(x, y, 15.0, 1.0), key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)[2]


setup()
index = []
for v in json.load(open(os.path.join(HERE, "shots.json"), encoding="utf-8")):
    if ONLY and v["id"] not in ONLY:
        continue
    fov = v.get("fov", 66.0)
    if "cam" in v:   # game x, y, z
        cam, look = [(p[0], -p[2], p[1]) for p in (v["cam"], v["look"])]
    else:
        car, to = (v["car"][0], -v["car"][1]), (v["heading"][0], -v["heading"][1])
        cam, look = lm_lib.chase_view(car, road_z(*car), to)
    name = f"r{RND}_{v['id']}.png"
    lm_lib.render(os.path.join(OUT, name), cam, look, fov_y=fov)
    index.append({"file": name, "cam": list(cam), "look": list(look), "fov": fov})
json.dump(index, open(os.path.join(OUT, f"r{RND}_index.json"), "w", encoding="utf-8"), indent=1)
print("RENDER_OK", len(index))
