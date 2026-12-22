# Renders bridge.blend in its context (context.blend: city, dressing, anchors; the replaced landmarks hidden):
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/bridge/render_bridge.py -- <round> [view ...]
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
sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "map", "karakoy"))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import lm_lib  # noqa: E402
import layout_karakoy as K  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["1"]
RND = ARGS[0]
ONLY = set(ARGS[1:])
OUT = os.path.join(HERE, "renders")
BR0, BD, BP = K.BR0, K.BR_D, K.BR_P
REFS = "assets/raw/map/landmarks/bridge/refs/"


def P(s, l, z):
    return (BR0[0] + BD[0] * s + BP[0] * l, BR0[1] + BD[1] * s + BP[1] * l, z)


def inside(pt, poly):
    x, y = pt
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def integrate():
    """Show the patched game state: hide the kit placements patch.json's dress_clear drops and delete the CITY faces
    its face_clear drops (same rules as tools/map/patch_landmarks.py)."""
    import bmesh
    import re
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    bpy.context.view_layer.update()     # the appended instance empties' world matrices
    hidden = 0
    for o in [o for o in bpy.data.objects if re.match(r"^I\d+_K_", o.name)]:      # the kit placements (instances)
        m = re.sub(r"^I\d+_", "", o.name.split(".")[0])
        pt = tuple(o.matrix_world.translation[:2])
        if any(m.startswith(tuple(e["kinds"])) and inside(pt, e["poly"]) for e in patch.get("dress_clear", [])):
            o.hide_render = True
            o.hide_viewport = True
            hidden += 1
    gone = 0
    for e in patch.get("face_clear", []):
        ob = bpy.data.objects.get(e["object"])
        if ob is None:
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        mw = ob.matrix_world
        drop = []
        for f in bm.faces:
            c = mw @ f.calc_center_median()
            nz = (mw.to_3x3() @ f.normal).normalized().z
            if inside((c.x, c.y), e["poly"]) and (not e.get("vertical") or abs(nz) < 0.3):
                drop.append(f)
        bmesh.ops.delete(bm, geom=drop, context="FACES_ONLY")
        bm.to_mesh(ob.data)
        bm.free()
        gone += len(drop)
    print(f"integrate: {hidden} kit placements hidden, {gone} CITY faces dropped")


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lm_lib.materials()
    lm_lib.link_context("bridge")
    integrate()
    with bpy.data.libraries.load(os.path.join(HERE, "bridge.blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("LM_VIS",)]
    sc = bpy.context.scene
    for c in dst.collections:
        sc.collection.children.link(c)
    # use the session's M_lm (atlas preview with every slot) on the appended meshes
    for o in bpy.data.collections["LM_VIS"].objects:
        for i, m in enumerate(o.data.materials):
            if m and m.name.startswith("M_lm") and m is not lm_lib.MAT["M_lm"]:
                o.data.materials[i] = lm_lib.MAT["M_lm"]
    # sea stand-in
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
    sc.render.film_transparent = False


def road_z(s):
    pts = PROFILE
    if s <= pts[0][0]:
        return pts[0][1]
    for (s0, z0), (s1, z1) in zip(pts, pts[1:]):
        if s <= s1:
            return z0 + (z1 - z0) * (s - s0) / max(1e-6, s1 - s0)
    return pts[-1][1]


def load_profile():
    d = json.load(open(lm_lib.CITY_JSON, encoding="utf-8"))
    pts = {}
    for e in d["edges"]:
        if e.get("name") != "Galata Köprüsü":
            continue
        for p in e["pts"]:
            x, y = p[0] - BR0[0], -p[2] - BR0[1]
            s, l = x * BD[0] + y * BD[1], x * BP[0] + y * BP[1]
            if l < -3.0 and 0 <= s <= K.BR_LEN + 1:
                pts[round(s, 2)] = p[1]
    return sorted(pts.items())


PROFILE = load_profile()


def car_cam(s, lat, ahead=20.0, dlat=0.0):
    car = P(s, lat, 0)
    to = P(s + ahead, lat + dlat, 0)
    return lm_lib.chase_view(car[:2], road_z(min(s, K.BR_LEN)) + 0.0, to[:2])


def main():
    setup()
    os.makedirs(OUT, exist_ok=True)
    idx_path = os.path.join(OUT, f"r{RND}_index.json")
    index = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else []
    shots = [
        # street (chase camera, vertical FOV 66)
        ("street_1", "street", None, "chase cam, east carriageway towards Eminönü at s 95: anglers, balustrade, lamps, tram",
         car_cam(95, 8.5), 66),
        ("street_2", "street", None, "chase cam at s 138 approaching the U-turn: the near control towers frame the bascule span",
         car_cam(138, 8.5), 66),
        ("street_3", "street", None, "chase cam on the west carriageway back towards Karaköy at s 120: balustrade, anglers, median fence, Karaköy ahead",
         car_cam(120, -8.5, -20.0), 66),
        ("street_4", "street", None, "chase cam on the approach from Karaköy square (bridge foot) onto the bridge",
         car_cam(6, 0.0, 20.0, 6.0), 66),
        ("street_5", "street", None, "chase cam in the U-turn looking out to the closure, the works and the far towers",
         car_cam(176, 6.0, 20.0, -2.0), 66),
        ("street_6", "street", None, "chase cam on the east carriageway at s 60, looking along the east railing",
         car_cam(60, 9.5, 20.0, 2.5), 66),
    ]
    shots += [
        ("street_7", "street", None, "chase cam on Rıhtım Caddesi at the pier root, turned towards Karaköy İskelesi",
         lm_lib.chase_view((-961.2, -871.7), 0.25, (-950.0, -936.0)), 66),
        ("street_8", "street", None, "chase cam on Rıhtım Caddesi eastbound turning off towards the pier root: the "
         "terminal and the vapur ahead right", lm_lib.chase_view((-986.2, -862.2), 0.4, (-961.2, -880.0)), 66),
        ("street_9", "street", None, "chase cam on the east carriageway towards Karaköy at s 76: the T1 tram stopped "
         "at the Karaköy stop on the median, its platform and canopy, the median nose at the bridge foot",
         car_cam(76, 8.5, -20.0, -1.0), 66),
    ]
    for name, kind, ref, what, (cam, look), fov in shots:
        if ONLY and name not in ONLY:
            continue
        path = os.path.join(OUT, f"r{RND}_{name}.png")
        lm_lib.render(path, cam, look, fov_y=fov)
        index = [e for e in index if e["file"] != os.path.basename(path)]
        index.append({"file": os.path.basename(path), "kind": kind, "ref": ref, "what": what})
    # reference-matched views
    refs = [
        ("ref_1", REFS + "galata_koprusu/08_bascule_towers_side.jpg",
         "from the water south-east of the span: the control towers, arch, leaf girder, lower level",
         P(150, 95, 1.0), P(190, 16, 4.0), 32),
        ("ref_2", REFS + "galata_koprusu/02_anglers_bilevel_side.jpg",
         "the east side from the water: anglers at the lattice balustrade above the restaurant boards",
         P(105, 34, 2.4), P(115, 16, 2.0), 40),
        ("ref_3", REFS + "galata_koprusu/06_yaka_balik_side.jpg",
         "restaurant front from the water: board on the fascia, glazing, tables, pipe railing",
         P(120, 30, 0.3), P(120, 16, 0.6), 45),
        ("ref_4", REFS + "galata_koprusu/01_deck_anglers_railing.jpg",
         "deck level along the west railing: anglers, rods out over the water, domed posts",
         P(100, -14.2, D_(100) + 1.6), P(118, -17.5, D_(118) + 0.4), 50),
        ("ref_5", REFS + "galata_koprusu/10_aerial_from_galata_tower.jpg",
         "aerial from the Galata Tower side: deck, tram, towers, lower level",
         P(-20, 105, 48), P(120, 0, 0), 32),
        ("ref_6", REFS + "galata_koprusu/04_lower_promenade.jpg",
         "on the lower promenade looking along the restaurant fronts",
         P(92, 18.8, -1.05 + 1.6), P(130, 17.2, 0.2), 50),
    ]
    IR = REFS + "karakoy_iskele/"
    refs += [
        ("ref_7", IR + "01_terminal_from_water_karakoy_sign.jpg",
         "Karaköy İskelesi from the water south-west: roof on tree columns, terracotta and louvres, KARAKÖY band",
         Q(78, -45, 2.0), Q(38, -2, 4.0), 35),
        ("ref_8", IR + "02_entrance_iskelesi_signs.jpg",
         "the terminal entrance seen from the pier stem: İSKELESİ signs on the pylons, KARAKÖY band, tree columns",
         Q(18, 1.5, 1.7), Q(34, -2, 3.2), 24),
        ("ref_9", IR + "04_end_face_portholes.jpg",
         "the west end over the water: portholes, KARAKÖY band, the roof overhang on its tree columns",
         Q(42, -48, 1.6), Q(38, -15, 4.2), 40),
        ("ref_10", IR + "07_vapur_classic_side.jpg",
         "the docked vapur broadside from the sea: black hull, orange line, two window decks, funnel, masts",
         Q(100, 6, 1.6), Q(51.7, 2, 4.0), 35),
        ("ref_11", None, "the iskele cutscene camera (A_cut_karakoy_iskele): down the pier to the terminal and vapur",
         (-964.66, -887.14, 2.6), (-941.2, -948.4, 3.0), 30),
        ("ref_12", REFS + "galata_koprusu/14_tram_on_deck.jpg",
         "the stopped Citadis from the median nose: red cab with the Metro İstanbul badge, platform, ornamental fence",
         P(13.0, 3.4, D_(13) + 1.6), P(32.0, 1.4, D_(32) + 1.5), 30),
        ("ref_13", REFS + "galata_koprusu/13_railing_lattice_closeup.jpg",
         "the balustrade from the sea side (lattice back faces), anglers behind it, the restaurant boards below",
         P(96.0, 21.5, D_(96) + 0.9), P(104.0, 16.3, D_(104) + 0.3), 35),
        ("ref_14", REFS + "galata_koprusu/09_tower_flag_closeup.jpg",
         "a control tower from the water: panel-clad block, big arch, white stairs, flag banner + İBB strip, glazed cab",
         P(128.0, 62.0, 2.0), P(153.0, 20.0, 5.0), 35),
    ]
    for name, ref, what, cam, look, lens in refs:
        if ONLY and name not in ONLY:
            continue
        path = os.path.join(OUT, f"r{RND}_{name}.png")
        lm_lib.render(path, cam, look, lens=lens)
        index = [e for e in index if e["file"] != os.path.basename(path)]
        index.append({"file": os.path.basename(path), "kind": "ref", "ref": ref, "what": what})
    json.dump(sorted(index, key=lambda e: e["file"]), open(idx_path, "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)


R0 = K.KARAKOY_PIER[0]
_U = Vector((K.KARAKOY_PIER[1][0] - R0[0], K.KARAKOY_PIER[1][1] - R0[1])).normalized()


def Q(t, l, z):
    return (R0[0] + _U.x * t - _U.y * l, R0[1] + _U.y * t + _U.x * l, z)


def D_(s):
    return road_z(min(s, K.BR_LEN)) + 0.15


main()
