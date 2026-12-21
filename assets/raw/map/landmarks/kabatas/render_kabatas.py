# Review renders of kabatas.blend in its street context (lm_lib.link_context), round N:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/kabatas/render_kabatas.py -- <round> [only...]
# Writes renders/r<N>_ref_<k>.png (matching the key reference photos), r<N>_street_<k>.png (game chase camera on the
# real roads, vertical FOV 66) and r<N>_index.json. `only` renders just the named views (index is still complete).
# The context has no sea surface, so a render-only water plane is added at the game's water level.
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
import bpy  # noqa: E402

import lm_lib  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RND = int(ARGS[0]) if ARGS else 1
ONLY = set(ARGS[1:])
OUT = os.path.join(HERE, "renders")
REFS = "assets/raw/map/landmarks/kabatas/refs/kabatas_iskele/"

O = (-404.0, -420.0)                     # build_kabatas.py frame: a along the coast (NE), o seaward
U = (0.6306, 0.7761)
N = (U[1], -U[0])


def P(a, o, z):
    return (O[0] + U[0] * a + N[0] * o, O[1] + U[1] * a + N[1] * o, z)


def XY(a, o):
    return P(a, o, 0.0)[:2]


VIEWS = [
    ("ref_1", "01_pier_aug2026_01.jpg", P(-10.0, -16.0, 1.6), P(-11.0, 14.0, 3.2), 22,
     "pier square towards the terminal: hill stair left, passage with bunting, square lamps, simit cart"),
    ("ref_2", "02_pier_aug2026_02.jpg", P(21.0, 3.5, 1.6), P(14.0, 8.4, 7.4), 20,
     "under the east wing: fluted white volume with KABATAŞ / TRANSFER MERKEZİ / 2025, İBB and Şehir Hatları logos"),
    ("ref_4", "04_pier_aug2026_04.jpg", P(9.0, -15.0, 1.6), P(-7.0, 12.0, 3.0), 18,
     "the paved square in front of the long white terminal front, bunting over the passage"),
    ("ref_5", "05_kabatas_2013.jpg", P(-70.0, -6.0, 1.7), P(0.0, 22.0, 4.0), 35,
     "along the Fındıklı quay towards the pier: the terminal and the moored vapur"),
    ("ref_6", "06_vapur_beykoz_2023.jpg", P(-14.0, 120.0, 7.0), P(-3.0, 40.0, 5.0), 40,
     "the moored vapur from the water: white hull, window rows, funnel, masts, the terminal behind"),
]
STREETS = [   # car on the road (a, o) heading toward (a, o), frame coords; within the context cut (~95 m)
    ("street_1", (-62.0, -30.0), (-40.0, -30.0),
     "Meclis-i Mebusan Cd north-east bound from Fındıklı: the terminal and the vapur on the right (hero)"),
    ("street_2", (-40.0, -30.0), (-15.0, -34.0),
     "Meclis-i Mebusan Cd north-east bound passing the pier square"),
    ("street_3", (40.0, -49.0), (20.0, -42.0),
     "Meclis-i Mebusan Cd south-west bound from Dolmabahçe: the KABATAŞ letters on the left (hero)"),
    ("street_4", (22.0, -43.0), (2.0, -38.0),
     "Meclis-i Mebusan Cd south-west bound at the pier square"),
]


def road_z(x, y):
    pts = lm_lib.road_points(x, y, 8.0, 2.0)
    if not pts:
        return 0.2
    p = min(pts, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
    return p[2]


def water():
    me = bpy.data.meshes.new("render_water")
    c = P(0.0, 40.0, 0.0)
    r = 700.0
    me.from_pydata([(c[0] - r, c[1] - r, -1.2), (c[0] + r, c[1] - r, -1.2), (c[0] + r, c[1] + r, -1.2),
                    (c[0] - r, c[1] + r, -1.2)], [], [[0, 1, 2, 3]])
    m = bpy.data.materials.new("render_water")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.03, 0.16, 0.24, 1.0)
    b.inputs["Roughness"].default_value = 0.25
    me.materials.append(m)
    ob = bpy.data.objects.new("render_water", me)
    bpy.context.scene.collection.objects.link(ob)


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.MAT.clear()
    lm_lib.link_context("kabatas")
    mats = lm_lib.materials()
    with bpy.data.libraries.load(os.path.join(HERE, "kabatas.blend"), link=False) as (src, dst):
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
    water()
    hide_cleared()


def inside(p, poly):
    x, y = p
    c = False
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i], poly[i - 1]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def hide_cleared():
    """Preview the patch: DRESSING placements inside patch.json bld_clear / dress_clear are hidden."""
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    polys = patch.get("bld_clear", [])
    dress = patch.get("dress_clear", [])
    n = 0
    for o in bpy.data.collections["DRESSING"].objects:
        p = tuple(o.location)[:2]
        kind = o.name.split("_", 1)[1] if "_" in o.name else o.name
        if any(inside(p, q) for q in polys) or any(inside(p, e["poly"]) and kind.startswith(tuple(e["kinds"]))
                                                   for e in dress):
            o.hide_render = True
            n += 1
    print("hidden by bld_clear:", n)


def main():
    setup()
    index = []
    for key, ref, cam, look, lens, what in VIEWS:
        f = f"r{RND}_{key}.png"
        index.append({"file": f, "kind": "ref", "ref": REFS + ref, "what": what})
        if not ONLY or key in ONLY:
            lm_lib.render(os.path.join(OUT, f), cam, look, lens=lens)
    for key, car, head, what in STREETS:
        f = f"r{RND}_{key}.png"
        index.append({"file": f, "kind": "street", "ref": None, "what": what})
        if not ONLY or key in ONLY:
            cxy = XY(*car)
            cam, look = lm_lib.chase_view(cxy, road_z(*cxy), XY(*head))
            lm_lib.render(os.path.join(OUT, f), cam, look, fov_y=66)
    with open(os.path.join(OUT, f"r{RND}_index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=1, ensure_ascii=False)


main()
