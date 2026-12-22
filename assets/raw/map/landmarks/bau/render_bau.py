# Renders bau.blend in its context (context.blend: city, dressing, anchors):
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/bau/render_bau.py -- <round> [view ...]
# Writes renders/r<round>_*.png and renders/r<round>_index.json (merged with an existing index of that round).
# The kit row houses and loose placements that patch.json's bld_clear removes are hidden; the game's sea (a shader
# plane at y = -1.2, src/world/sea.ts) gets a flat stand-in.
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

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["1"]
RND = ARGS[0]
ONLY = set(ARGS[1:])
OUT = os.environ.get("LM_RENDER_OUT", os.path.join(HERE, "renders"))
REFS = "assets/raw/map/landmarks/bau/refs/bau/"

O = Vector((210.0, 65.93))
U = Vector((0.9652, 0.2612))       # along Ciragan Cd toward Ortakoy (NE)
N = Vector((0.2612, -0.9652))      # toward the sea


def P(a, d, z=0.0):
    p = O + U * a + N * d
    return (p.x, p.y, z)


def inside(pt, poly):
    x, y = pt
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def hide_cleared():
    """Hide exactly what tools/map/patch_landmarks.py drops, read from the shipped tiles (read-only): every placement of
    a building whose far.json centre is inside bld_clear, loose placements inside bld_clear, and loose placements that
    match a dress_clear rule. DRESSING names do not carry the tile index, so each dropped placement hides the nearest
    DRESSING instance of the same module (the context's small props are jittered up to ~1 m)."""
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    polys = [[tuple(p) for p in poly] for poly in patch.get("bld_clear", [])]
    rules = [([tuple(p) for p in e["poly"]], tuple(e["kinds"])) for e in patch.get("dress_clear", [])]
    tiles = os.path.join(ROOT, "public", "map", "besiktas", "tiles")
    man = json.load(open(os.path.join(tiles, "manifest.json"), encoding="utf-8"))
    far = json.load(open(os.path.join(tiles, "far.json"), encoding="utf-8"))
    mods = man["modules"]
    gone = {b for b, rec in enumerate(far["buildings"]) if any(inside((rec["c"][0], -rec["c"][1]), p) for p in polys)}
    drop = []
    for t in man["tiles"]:
        path = os.path.join(tiles, t["key"] + ".json")
        if not os.path.exists(path):
            continue
        for pl in json.load(open(path, encoding="utf-8"))["placements"]:
            m, pt = mods[pl["m"]], (pl["p"][0], -pl["p"][2])
            if pl.get("b") in gone or ("b" not in pl and (any(inside(pt, p) for p in polys) or
                                                          any(m.startswith(k) and inside(pt, p) for p, k in rules))):
                drop.append((m, Vector((pt[0], pt[1], pl["p"][1]))))
    by_mod = {}
    for o in bpy.data.collections["DRESSING"].all_objects:
        if o is not None and "_" in o.name:
            by_mod.setdefault(o.name.split("_", 1)[1].split(".")[0], []).append(o)
    hidden, missed = set(), 0
    for m, p in drop:
        cand = [((o.location - p).length, o.name, o) for o in by_mod.get(m, []) if o.name not in hidden]
        cand = [c for c in cand if c[0] < 1.2]
        if not cand:
            missed += 1
            continue
        o = min(cand)[2]
        o.hide_render = o.hide_viewport = True
        hidden.add(o.name)
    print("cleared buildings:", len(gone), "dropped placements:", len(drop), "hidden:", len(hidden), "not found:", missed)


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.materials()
    lm_lib.link_context("bau")
    with bpy.data.libraries.load(os.path.join(HERE, "bau.blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("LM_VIS",)]
    sc = bpy.context.scene
    for c in dst.collections:
        sc.collection.children.link(c)
    for o in bpy.data.collections["LM_VIS"].objects:
        for i, m in enumerate(o.data.materials):
            if m and m.name.startswith("M_lm") and m is not lm_lib.MAT["M_lm"]:
                o.data.materials[i] = lm_lib.MAT["M_lm"]
    hide_cleared()
    me = bpy.data.meshes.new("sea")
    me.from_pydata([(-3000, -3000, -1.2), (1000, -3000, -1.2), (1000, 1000, -1.2), (-3000, 1000, -1.2)], [],
                   [[0, 1, 2, 3]])
    ob = bpy.data.objects.new("sea", me)
    sc.collection.objects.link(ob)
    m = bpy.data.materials.new("sea")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.03, 0.30, 0.42, 1.0)
    b.inputs["Roughness"].default_value = 0.25
    me.materials.append(m)


def chase(a, a_to, lane):
    """Chase camera on Ciragan Cd (a straight line here): car at station a, lane metres toward the sea."""
    car = P(a, lane)
    to = P(a_to, lane)
    return lm_lib.chase_view(car[:2], 0.15, to[:2])


# name: (kind, ref file or None, what, cam, target, lens or None (chase: fov 66))
VIEWS = {
    "ref_1_front_lawn": ("ref", "01_sea_front_view.png", "main block sea front from the lawn: flags, booth, curtain wall, "
                         "attic lettering", P(14.0, 41.5, 1.6), P(17.0, 27.0, 8.0), 16),
    "ref_2_garden": ("ref", "02_front_bau_sign.jpg", "wide shot from the promenade (SW end): granite planters and benches, "
                     "booth, flags, parasols, main block left, right wing right", P(14.0, 42.0, 1.7), P(28.0, 27.0, 6.0), 15),
    "ref_3_bosphorus": ("ref", "03_from_bosphorus_flag.jpg", "campus from the Bosphorus with the big flag on the quay",
                        P(32.0, 190.0, 4.0), P(32.0, 27.0, 11.0), 45),
    "ref_4_sea_lettering": ("ref", "04_from_sea_lettering.jpg", "main block and its neighbours from the water",
                            P(14.0, 105.0, 3.0), P(18.0, 27.0, 8.5), 35),
    "ref_5_sign": ("ref", "05_sign_closeup.jpg", "attic sign (diamond, BAU, BAHCESEHIR UNIVERSITY) over the cafe terrace",
                   P(30.0, 36.5, 1.6), P(20.0, 27.0, 12.0), 22),
    "street_1_ne_approach": ("street", None, "chase heading NE on Ciragan Cd from Besiktas, inner lane: the road front "
                             "appears past the kept row houses on the right", *chase(-14.0, 16.0, 1.5), None),
    "street_2_ne_front": ("street", None, "chase heading NE passing the annex and the main block's road front: attic "
                          "lettering, curtain wall", *chase(-6.0, 24.0, 3.5), None),
    "street_3_sw_approach": ("street", None, "chase heading SW from Ortakoy: right wing and main block ahead left",
                             *chase(98.0, 68.0, -3.5), None),
    "street_4_sw_front": ("street", None, "HERO: chase heading SW passing the main block's road front: "
                          "diamond + BAU + BAHCESEHIR UNIVERSITESI on the attic, curtain wall, entrance canopy",
                          *chase(42.0, 12.0, -3.5), None),
}

DEBUG = {
    "dbg_top": ("debug", None, "", P(30, 22, 150), P(30, 22, 0), 22),
    "dbg_west": ("debug", None, "", P(-4.5, 1.0, 2.5), P(-4.5, 20.0, 5.0), 24),
    "dbg_east": ("debug", None, "", P(70.5, 1.0, 2.5), P(70.5, 20.0, 5.0), 24),
    "dbg_fe": ("debug", None, "", P(104.2, -3.5, 3.0), P(31.0, 20.0, 13.0), 85),
    "dbg_sea_w": ("debug", None, "", P(-9.0, 41.0, 2.0), P(-2.0, 27.0, 5.0), 22),
}


def main():
    setup()
    VIEWS.update({k: v for k, v in DEBUG.items() if k in ONLY})
    idx_path = os.path.join(OUT, f"r{RND}_index.json")
    index = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else []
    done = {e["file"] for e in index}
    for name, (kind, ref, what, cam, target, lens) in VIEWS.items():
        if ONLY and name not in ONLY:
            continue
        fn = f"r{RND}_{name}.png"
        if kind == "street":
            lm_lib.render(os.path.join(OUT, fn), cam, target, fov_y=66)
        else:
            lm_lib.render(os.path.join(OUT, fn), cam, target, lens=lens)
        if kind != "debug" and fn not in done:
            index.append({"file": fn, "kind": kind, "ref": (REFS + ref) if ref else None, "what": what})
    with open(idx_path, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1, ensure_ascii=False)


main()
