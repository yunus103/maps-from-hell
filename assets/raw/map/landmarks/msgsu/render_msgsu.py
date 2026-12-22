# Renders msgsu.blend in its context (context.blend: city, dressing, anchors; the old lm_msgsu block hidden):
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/msgsu/render_msgsu.py -- <round> [view ...]
# Writes renders/r<round>_*.png and renders/r<round>_index.json (merged with an existing index of that round).
# Loose kit placements that patch.json's bld_clear / dress_clear remove are hidden; the game's sea (a shader plane at
# y = -1.2, src/world/sea.ts) gets a flat stand-in.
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
REFS = "assets/raw/map/landmarks/msgsu/refs/msgsu/"

C0 = Vector((-500.2, -548.0))
US = Vector((-0.8272, -0.5620))     # along the quay toward Tophane (SW)
NI = Vector((-0.5620, 0.8272))      # inland


def W(s, t, z=0.0):
    p = C0 + US * s + NI * t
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
    # context.blend predates the shipped tiles, so props they no longer hold are matched by position as well
    for o in bpy.data.collections["DRESSING"].all_objects:
        if o is not None and any(o.name.split("_", 1)[-1].startswith(k) and inside(tuple(o.location[:2]), p) for p, k in rules):
            o.hide_render = o.hide_viewport = True
            hidden.add(o.name)
    print("cleared buildings:", len(gone), "dropped placements:", len(drop), "hidden:", len(hidden), "not found:", missed)


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.materials()
    lm_lib.link_context("msgsu")
    with bpy.data.libraries.load(os.path.join(HERE, "msgsu.blend"), link=False) as (src, dst):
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


def road_centre():
    data = json.load(open(lm_lib.CITY_JSON, encoding="utf-8"))
    pts = []
    for e in data["edges"]:
        if e.get("name") == "Meclis-i Mebusan Caddesi":
            pts += [(p[0], -p[2]) for p in e["pts"] if -720 < p[0] < -420]
    return sorted(set(pts), key=lambda q: -q[0])


ROAD = road_centre()


def on_road(s, lane):
    """Point of the road centreline straight inland of quay station s, shifted lane metres inland."""
    o = Vector(W(s, 0)[:2])
    best = None
    for a, b in zip(ROAD, ROAD[1:]):
        a, b = Vector(a), Vector(b)
        e = b - a
        den = NI.x * e.y - NI.y * e.x
        if abs(den) < 1e-9:
            continue
        w = a - o
        k = (w.x * e.y - w.y * e.x) / den
        m = (w.x * NI.y - w.y * NI.x) / den
        if k > 0 and -1e-6 <= m <= 1 + 1e-6 and (best is None or k < best):
            best = k
    p = o + NI * (best + lane)
    return (p.x, p.y)


def chase(s, s_to, lane):
    car = on_road(s, lane)
    to = on_road(s_to, lane)
    return lm_lib.chase_view(car, 0.1, to)


WALL_C, WALL_U, ROAD_N = Vector((-561.95, -528.05)), Vector((-0.88, -0.47)), Vector((-0.47, 0.88))
DURAK, GATE_U = Vector((-583.13, -536.66)), Vector((-0.897, -0.441))


def at(v, z):
    return (v.x, v.y, z)


# name: (kind, ref file or None, what, cam, target, lens or None (chase: fov 66))
VIEWS = {
    "ref_1_sea": ("ref", "01_sea_facade.jpg", "sea front from the Bosphorus, square on", W(50, -175, 3.0),
                  W(50, 18, 8.5), 70),
    "ref_2_oblique": ("ref", "03_shore_oblique.jpg", "sea front from the water off the Tophane end, receding NE",
                      W(150, -95, 3.0), W(45, 18, 8.0), 50),
    "ref_3_portico": ("ref", "06_entrance_portico_sign.jpg", "land-side entrance portico: canopy with logo + name",
                      W(45.5, 45.5, 1.6), W(50.5, 31, 5.0), 20),
    "ref_4_gate_wall": ("ref", "07_gate_marble_lettering.jpg", "marble name wall at the main gate, from the sidewalk",
                        at(WALL_C - WALL_U * 7.5 + ROAD_N * 6.0, 1.7), at(WALL_C + WALL_U * 1.0, 1.9), 24),
    "ref_5_durak": ("ref", "08_street_bus_stop.jpg", "IETT stop plate 'Mimar Sinan Universitesi' on the sidewalk",
                    at(DURAK + GATE_U * 3.2 + ROAD_N * 0.6, 1.4), at(DURAK, 2.6), 26),
    "street_1_sw_approach": ("street", None, "chase heading SW on Meclis-i Mebusan Cd from Findikli park: campus "
                             "fence, name wall and palace roof ahead left", *chase(-30, 0, 3.5), None),
    "street_2_sw_gate": ("street", None, "HERO: chase heading SW passing the name wall and gate, palace and portico "
                         "beyond the garden on the left", *chase(22, 50, 3.5), None),
    "street_3_ne_approach": ("street", None, "chase heading NE from Tophane: fence, garden and palace ahead right",
                             *chase(110, 80, -3.5), None),
    "street_4_ne_gate": ("street", None, "chase heading NE passing the gate: booth, flag, name wall ahead right",
                         *chase(75, 50, -3.5), None),
}

DEBUG = {
    "dbg_top": ("debug", None, "", W(50, 30, 160), W(50, 30, 0), 22),
    "dbg_gate": ("debug", None, "", at(WALL_C + WALL_U * 6 + ROAD_N * 9, 3.5), at(WALL_C + WALL_U * 6, 1.5), 22),
    "dbg_quay": ("debug", None, "", W(30, -6, 1.7), W(60, 4, 6), 22),
    "dbg_fence_in": ("debug", None, "", W(30, 38, 1.7), W(40, 56, 1.4), 24),
    "dbg_roof": ("debug", None, "", W(-20, -40, 40), W(40, 18, 10), 30),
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
    if any(k != "debug" for k, *_ in VIEWS.values()):
        with open(idx_path, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=1, ensure_ascii=False)


main()
