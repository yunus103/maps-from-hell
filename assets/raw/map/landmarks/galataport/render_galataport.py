# Review renders of galataport.blend in its street context (lm_lib.link_context), round N:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/galataport/render_galataport.py -- <round> [only...]
# Writes renders/r<N>_<key>.png and r<N>_index.json. ref_* match a reference photo, street_* use the game's chase camera
# on the real roads (vertical FOV 66). The context has no sea, so a render-only water plane is added at z = -1.2.
import json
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
REFS = "assets/raw/map/landmarks/galataport/refs/galataport/"
O, U, N = (-948.0, -872.0), (0.75503, 0.65569), (0.65569, -0.75503)     # gp_lib.py site frame


def P(u, o, z):
    return (O[0] + U[0] * u + N[0] * o, O[1] + U[1] * u + N[1] * o, z)


VIEWS = [   # key, reference, camera, target, vertical fov, what
    ("ref_01", "01_galataport_from_sea_2026.jpg", P(166, 175, 10), P(166, 20, 9), 40, "the row from the water: İstanbul Modern, the pavilions, the ship in front"),
    ("ref_04", "04_promenade_facades_2023.jpg", P(163, 33.5, 2.3), P(200, 22.5, 6.2), 55, "promenade: rose spandrel, awnings, mauve frames, clipped trees"),
    ("ref_03", "03_pedestrian_street_2024.jpg", P(236, 3, 2.3), P(236, 18, 5.2), 55, "the passage with the glazed bridge and the directory pylon"),
    ("ref_06", "06_paket_postanesi.jpg", P(41.5, 0.5, 2.4), P(66, 11, 6.0), 55, "Paket Postanesi: curved gables, moulded windows, dark awnings"),
    ("ref_07", "07_istanbul_modern_front_2026.jpg", P(127, -44, 4.0), P(127, 11, 7.2), 42, "İstanbul Modern front: folded silver panels, zigzag stair, blue glass, roof plate"),
    ("ref_09", "09_istanbul_modern_red_cube_2023.jpg", P(86.0, 4.0, 2.2), P(101, 12.5, 4.4), 55, "the red cube in front of İstanbul Modern"),
    ("ref_11", "11_cruise_ship_berth.jpg", P(162, 175, 9), P(162, 54, 11), 50, "the cruise ship at the quay"),
    ("gate", None, P(162, -20, 3.4), P(162, 13, 7.0), 50, "the GALATAPORT gate on the axis of Galata Şarap İskelesi Sk"),
    ("aerial", None, P(60, -55, 62), P(150, 25, 3), 50, "bird's view over Kemankeş Cd"),
    ("aerial_sea", None, P(250, 130, 52), P(150, 25, 5), 50, "bird's view from the water"),
]
STREETS = [
    ("street_ne_40", (46, 0.5), (66, -0.6), "Kemankeş Cd towards Tophane, Paket Postanesi on the right"),
    ("street_ne_75", (76, -1.5), (96, -2.0), "Kemankeş Cd towards Tophane, the plaza with the red cube"),
    ("street_ne_140", (138, -2.0), (158, -2.0), "Kemankeş Cd towards Tophane, İstanbul Modern and the gate"),
    ("street_sw_270", (268, -1.0), (248, -1.0), "Kemankeş Cd towards Karaköy, the pavilions on the left"),
    ("street_sw_200", (200, -1.0), (180, -1.0), "Kemankeş Cd towards Karaköy, pavilion, gate, İstanbul Modern"),
    ("street_sw_125", (125, -1.0), (105, -1.0), "Kemankeş Cd towards Karaköy, the plaza ahead"),
    ("street_maliye", (87.5, -30), (87.5, 0), "Maliye Cd down to the plaza"),
    ("street_sarap", (161.9, -34), (161.9, 0), "Galata Şarap İskelesi Sk down to the gate"),
    ("street_mescid", (236.2, -34), (236.2, 0), "Kılıç Ali Paşa Mescidi Sk down to the passage"),
]


def water():
    me = bpy.data.meshes.new("render_water")
    me.from_pydata([P(-400, 40, -1.2), P(600, 40, -1.2), P(600, 900, -1.2), P(-400, 900, -1.2)], [], [[0, 3, 2, 1]])
    m = bpy.data.materials.new("render_water")
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.04, 0.3, 0.4, 1.0)
    b.inputs["Roughness"].default_value = 0.4
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("render_water", me))


def inside(p, poly):
    x, y = p
    c = False
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i], poly[i - 1]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.MAT.clear()
    lm_lib.link_context("galataport")
    mats = lm_lib.materials()
    with bpy.data.libraries.load(os.path.join(HERE, "galataport.blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("LM_VIS",)]
    sc = bpy.context.scene
    for c in dst.collections:
        sc.collection.children.link(c)
        for o in c.objects:
            for slot in o.material_slots:
                base = slot.material.name.split(".")[0] if slot.material else None
                if base in mats:
                    slot.material = mats[base]
    water()
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    for o in bpy.data.collections["DRESSING"].objects:       # preview dress_clear
        kind = o.name[o.name.find("K_"):]
        if any(inside(tuple(o.location)[:2], e["poly"]) and kind.startswith(tuple(e["kinds"])) for e in patch["dress_clear"]):
            o.hide_render = True


def main():
    setup()
    index = []
    for key, ref, cam, look, fov, what in VIEWS:
        index.append({"file": f"r{RND}_{key}.png", "ref": REFS + ref if ref else None, "what": what})
        if not ONLY or key in ONLY:
            # ref_07 stands where the houses across the street are: clip them away
            lm_lib.camera().data.clip_start = 40.0 if key == "ref_07" else 0.1
            lm_lib.render(os.path.join(OUT, f"r{RND}_{key}.png"), cam, look, fov_y=fov)
    for key, car, head, what in STREETS:
        index.append({"file": f"r{RND}_{key}.png", "ref": None, "what": what})
        if not ONLY or key in ONLY:
            cam, look = lm_lib.chase_view(P(*car, 0)[:2], 0.5, P(*head, 0)[:2])
            lm_lib.render(os.path.join(OUT, f"r{RND}_{key}.png"), cam, look, fov_y=66)
    with open(os.path.join(OUT, f"r{RND}_index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=1, ensure_ascii=False)


main()
