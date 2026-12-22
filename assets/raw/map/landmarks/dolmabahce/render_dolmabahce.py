# Renders dolmabahce.blend in its context (context.blend: city, dressing, anchors; the replaced landmarks hidden):
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/dolmabahce/render_dolmabahce.py -- <round> [view ...]
# Writes renders/r<round>_*.png and renders/r<round>_index.json (merged with an existing index of that round).
# The game's sea is a shader plane at y = -1.2 (src/world/sea.ts); a flat stand-in in its shallow colour is added here.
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
OUT = os.environ.get("LM_RENDER_OUT", os.path.join(HERE, "renders"))  # scratch renders elsewhere
REFS = "assets/raw/map/landmarks/dolmabahce/refs/"


def frame(origin, yaw):
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return lambda x, y, z=0.0: (origin[0] + x * ca - y * sa, origin[1] + x * sa + y * ca, 0.15 + z)


M = frame((-354.0, -258.0), -118.0)   # mosque: x along the road (SW), y toward the sea
C = frame((-313.5, -203.0), -131.0)   # clock tower: door (-y) to the road, sea behind (+y)


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.materials()
    lm_lib.link_context("dolmabahce")
    with bpy.data.libraries.load(os.path.join(HERE, "dolmabahce.blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("LM_VIS",)]
    sc = bpy.context.scene
    for c in dst.collections:
        sc.collection.children.link(c)
    for o in bpy.data.collections["LM_VIS"].objects:   # the session's M_lm (atlas preview with every slot)
        for i, m in enumerate(o.data.materials):
            if m and m.name.startswith("M_lm") and m is not lm_lib.MAT["M_lm"]:
                o.data.materials[i] = lm_lib.MAT["M_lm"]
    hide_cleared_dressing()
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


def inside(p, poly):
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < x0 + (p[1] - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def hide_cleared_dressing():
    """Show the street as the patch leaves it: loose dressing inside bld_clear, or matching dress_clear, is hidden."""
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    bpy.context.view_layer.update()   # freshly appended objects report their world matrix only after an update
    for o in bpy.data.collections["DRESSING"].all_objects:
        if o is None:
            continue
        p, module = o.matrix_world.translation[:2], o.name.split("_", 1)[-1]
        gone = any(inside(p, poly) for poly in patch.get("bld_clear", []))
        gone |= any(module.startswith(tuple(e["kinds"])) and inside(p, e["poly"]) for e in patch.get("dress_clear", []))
        if gone:
            o.hide_render = True
            print("hidden by the patch:", o.name)


def chase(car, ahead):
    cam, look = lm_lib.chase_view(car[:2], 0.0, ahead[:2])
    return cam, look


# name: (kind, ref file or None, what, cam, target, lens or None (chase: fov 66))
VIEWS = {
    "ref_m01_front": ("ref", "dolmabahce_camii/01_front_from_road.jpg", "mosque front from across Meclis-i Mebusan Cd",
                      M(0, -37.5, 1.7), M(0, 0, 14), 18),
    "ref_m03_oblique": ("ref", "dolmabahce_camii/03_front_oblique.jpg", "mosque front, oblique from across the road",
                        M(-10, -37, 1.6), M(4, 0, 14), 20),
    "ref_m05_harbour": ("ref", "dolmabahce_camii/05_side_from_harbour.jpg", "hall side + sea face from the SW harbour side",
                        M(62, 24, 3.0), M(0, 4, 14), 30),
    "ref_m06_sea": ("ref", "dolmabahce_camii/06_sea_side.jpg", "sea face from the Bosphorus", M(0, 170, 4), M(0, 0, 16), 85),
    "ref_m08_minaret": ("ref", "dolmabahce_camii/08_minaret_balcony.jpg", "minaret serefe (Corinthian capital) close up",
                        M(30, -34, 1.7), M(17.0, -5.8, 26.3), 100),
    "ref_m12_plaque": ("ref", "dolmabahce_camii/12_inscription_plaque.jpg", "gate pier with the marble plaque and the 36 plate",
                       M(2.7, -21.2, 1.75), M(2.4, -18.6, 1.75), 35),
    "ref_c04_front": ("ref", "saat_kulesi/04_full_cc0.jpg", "clock tower, door face, whole height", C(0, -24, 1.7),
                      C(0, 0, 13.5), 16),
    "ref_c03_platform": ("ref", "saat_kulesi/03_full_platform.jpg", "clock tower on its platform, from a corner",
                         C(9, -15, 1.6), C(0, 0, 12.5), 16),
    "ref_c01_street": ("ref", "saat_kulesi/01_full_street.jpg", "clock tower from the palace-side approach, mosque behind",
                       C(-13, -19.5, 1.7), C(0, 0, 12), 20),
    "ref_c07_crown": ("ref", "saat_kulesi/07_crowning.jpg", "clock storey: dial, balcony balustrade, frieze openings, cornice",
                      C(3, 55, 4.0), C(0, 0, 23.2), 100),
    "ref_c10_door": ("ref", "saat_kulesi/10_base_door.jpg", "ground storey: door, paired columns, barometer",
                     C(0, -14.5, 1.6), C(0, 0, 6.0), 20),
    "ref_c11_sea": ("ref", "saat_kulesi/11_from_bosphorus.jpg", "clock tower from the Bosphorus", C(0, 160, 4),
                    C(0, 0, 14), 85),
    "street_s1_from_kabatas": ("street", None, "chase, heading NE from Kabatas: mosque ahead right",
                               *chase(M(56.0, -24.8), M(30, -30.3)), None),
    "street_s2_mosque_front": ("street", None, "chase, heading NE passing the mosque front",
                               *chase(M(12, -27), M(-20, -27)), None),
    "street_s3_hero_from_palace": ("street", None, "HERO: chase heading SW on Dolmabahce Cd from the palace: dome, both "
                                   "minarets and the fan-window arch ahead left, clock tower at the left edge",
                              *chase(M(-94.0, -17.3), M(-50, -30.5)), None),
    "street_s4_clock": ("street", None, "chase, heading NE: clock tower ahead right",
                        *chase(M(-12.0, -27.0), M(-60, -27.0)), None),
    "street_s5_both": ("street", None, "chase heading SW, inner lane, swinging left toward the sea: clock tower and "
                       "mosque together", *chase(M(-100.4, -13.7), M(-40.0, -12.0)), None),
    "street_s6_clock_alone": ("street", None, "driver's eye from the far lane, across the road: the clock tower on "
                              "its own, mosque out of frame", C(6, -38, 1.7), C(-1, 0, 12), 24),
}


# close-ups for checking details while building (rendered only when named on the command line)
DEBUG = {
    "dbg_fence": ("debug", None, "", M(8, -24, 1.8), M(8, -18.6, 1.2), 24),
    "dbg_fence_l": ("debug", None, "", M(-8, -24, 1.8), M(-8, -18.6, 1.2), 24),
    "dbg_top": ("debug", None, "", M(-20, -10, 140), M(-20, -10, 0), 18),
    "dbg_fence_back": ("debug", None, "", M(10, -13.5, 1.7), M(10, -18.6, 1.0), 24),
    "dbg_flags": ("debug", None, "", M(0, -15.5, 3.0), M(0, -11, 3.6), 18),
    "dbg_k_top": ("debug", None, "", C(-13, -17, 27), C(0, 0, 22.5), 50),
    "dbg_k_mid": ("debug", None, "", C(-13, -19, 11), C(0, 0, 12.5), 42),
    "dbg_k_base": ("debug", None, "", C(-9, -14, 2.2), C(0, 0, 4.3), 26),
    "dbg_k_plaza": ("debug", None, "", C(-40, -34, 16), C(-6, -4, 2), 28),
    "dbg_k_under": ("debug", None, "", C(5, -9, 2.2), C(0, 0, 17), 30),
    "dbg_rail_back": ("debug", None, "", C(-21.5, -6.0, 1.7), C(-14.5, -3.0, 0.8), 24),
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
        if kind == "street" and lens is None:
            lm_lib.render(os.path.join(OUT, fn), cam, target, fov_y=66)
        else:
            lm_lib.render(os.path.join(OUT, fn), cam, target, lens=lens)
        if kind != "debug" and fn not in done:
            index.append({"file": fn, "kind": kind, "ref": (REFS + ref) if ref else None, "what": what})
    with open(idx_path, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1, ensure_ascii=False)


main()
