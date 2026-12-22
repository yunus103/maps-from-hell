# Review renders of tophane.blend in its street context (lm_lib.link_context), round N:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/tophane/render_tophane.py -- <round> [only...]
# Writes renders/r<N>_ref_<k>.png (matching the key reference photos), r<N>_street_<k>.png (game chase camera on the
# real roads, vertical FOV 66) and r<N>_index.json. `only` renders just the named views (index is still complete).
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
REFS = "assets/raw/map/landmarks/tophane/refs/"

FRAMES = {   # origin, yaw of local +x, ground z (build_tophane.py)
    "nus": ((-668.0, -594.0), math.atan2(0.305, 0.952), 0.53),
    "saat": ((-700.0, -612.0), math.atan2(0.305, 0.952), 0.77),
    "ces": ((-748.0, -600.0), math.radians(19.0), 1.03),
    "kap": ((-796.8, -626.7), math.atan2(0.599, 0.801), 1.2),
}


def L(frame, lx, ly, lz):
    (ox, oy), yaw, z0 = FRAMES[frame]
    c, s = math.cos(yaw), math.sin(yaw)
    return (ox + lx * c - ly * s, oy + lx * s + ly * c, z0 + lz)


# key: (kind, ref file or None, camera, target, lens mm or None (street: chase FOV), what)
VIEWS = [
    ("ref_1", "nusretiye/01_oblique_minarets_kasr.jpg", L("nus", -58, 17, 1.7), L("nus", 0, 2, 19), 20,
     "Nusretiye from the west side: kasr left, side annex arcade, tympanum, drum, dome, both minarets"),
    ("ref_2", "nusretiye/02_from_south_square_with_clock.jpg", L("nus", -52, -46, 1.7), L("nus", -14, 0, 13), 24,
     "Tophane square: clock tower with flag left, Nusretiye right"),
    ("ref_3", "nusretiye/09_side_full_minarets.jpg", L("nus", -8, -82, 6), L("nus", 0, 0, 20), 45,
     "Nusretiye from the qibla side: apse semidome, drum, dome, the two minarets"),
    ("ref_4", "kilic_ali_pasa/03_side_tympanum_minaret.jpg", L("kap", 52, -2, 1.7), L("kap", -4, -3, 12), 26,
     "Kılıç Ali Paşa from the Tophane side: precinct wall, side tympanum, drum, dome, porch roof, minaret"),
    ("ref_5", "kilic_ali_pasa/07_with_tophane_fountain.jpg", (-727.0, -609.0, 2.6), (-760.0, -608.0, 5.5), 20,
     "Tophane Çeşmesi in front, Kılıç Ali Paşa behind left"),
    ("ref_6", "tophane_cesmesi/01_overview_eaves_dome.jpg", L("ces", 9, -10.5, 1.5), L("ces", 0, 0, 4.2), 20,
     "Tophane Çeşmesi close: eave with upturned corners, soffit, inscription band, niches, dome"),
    ("ref_7", "tophane_cesmesi/07_street_view_kerb.jpg", L("ces", -14, -8, 1.6), L("ces", 0, 0, 3.6), 26,
     "Tophane Çeşmesi from Tophane İskele Cd kerb"),
    ("ref_8", "tophane_saat/01_full_with_flag.jpg", L("saat", -33, 5, 1.6), L("saat", 0, 0, 13.0), 22,
     "Tophane clock tower: four storeys, clock faces, dome, flagpole with flag, cannonballs, chain rail"),
]
STREETS = [   # car on the road (x, y), heading toward (x, y)
    ("street_1", (-648.0, -550.5), (-674.0, -559.0), "Meclis-i Mebusan Cd westbound: Nusretiye on the left (hero)"),
    ("street_2", (-712.0, -569.0), (-760.0, -584.0), "Meclis-i Mebusan Cd westbound into Tophane: fountain, Kılıç Ali Paşa behind"),
    ("street_3", (-819.0, -622.3), (-790.0, -600.5), "Kemeraltı Cd northeast: Kılıç Ali Paşa wall, gate and mosque on the right (hero)"),
    ("street_4", (-772.6, -591.0), (-766.0, -608.4), "Tophane İskele Cd southbound: fountain left, Kılıç Ali Paşa right"),
    ("street_5", (-765.0, -585.0), (-735.0, -576.0), "Meclis-i Mebusan Cd eastbound from the junction: clock tower and Nusretiye on the right"),
    ("street_6", (-781.0, -567.0), (-773.5, -588.0), "Boğazkesen Cd southbound into the Tophane junction: fountain left, Kılıç Ali Paşa right"),
    ("street_7", (-598.7, -529.5), (-650.0, -547.8), "Approach, 75 m: Meclis-i Mebusan Cd westbound towards Nusretiye"),
    ("street_8", (-857.5, -652.1), (-829.4, -629.7), "Approach, 65 m: Kemeraltı Cd from Karaköy towards Kılıç Ali Paşa"),
]


def road_z(x, y):
    pts = lm_lib.road_points(x, y, 8.0, 2.0)
    if not pts:
        return 1.0
    p = min(pts, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
    return p[2]


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.MAT.clear()
    lm_lib.link_context("tophane")
    mats = lm_lib.materials()
    with bpy.data.libraries.load(os.path.join(HERE, "tophane.blend"), link=False) as (src, dst):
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
    """Preview the patch as the patch tool applies it: buildings go by their centre in bld_clear, loose placements by their
    own point in bld_clear / dress_clear."""
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    polys = patch.get("bld_clear", [])
    dress = patch.get("dress_clear", [])
    with open(os.path.join(ROOT, "public", "map", "besiktas", "city_layout.json"), encoding="utf-8") as fh:
        gone = {b for b, rec in enumerate(json.load(fh)["buildings"]) if any(inside((rec["c"][0], -rec["c"][1]), q) for q in polys)}
    n = 0
    for o in bpy.data.collections["DRESSING"].objects:
        p = tuple(o.location)[:2]
        kind = o.name.split("_", 1)[1] if "_" in o.name else o.name
        if o["b"] in gone if "b" in o else (any(inside(p, q) for q in polys) or any(
                inside(p, e["poly"]) and kind.startswith(tuple(e["kinds"])) for e in dress)):
            o.hide_render = True
            n += 1
    print("hidden by the patch:", n)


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
            cam, look = lm_lib.chase_view(car, road_z(*car), head)
            lm_lib.render(os.path.join(OUT, f), cam, look, fov_y=66)
    with open(os.path.join(OUT, f"r{RND}_index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=1, ensure_ascii=False)


main()
