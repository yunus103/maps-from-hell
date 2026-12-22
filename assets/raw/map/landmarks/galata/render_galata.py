# Renders of the galata group in its context (round N): appends galata.blend's LM_VIS (and LM_FAR, hidden) into the
# context cut and renders the views below; writes renders/r<N>_*.png and renders/r<N>_index.json.
#   blender -b --factory-startup --python-exit-code 1 -P render_galata.py -- <round> [view,view,...] [--far] [--out DIR]
# A view list renders only those views (index untouched); --far shows LM_FAR instead of LM_VIS (inside check);
# --out writes elsewhere (work renders that are not a round).
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
import lm_lib  # noqa: E402

TW = (-1043.0, -667.0)
# name: (kind, ref, what, cam, target, fov_y)   street views: (car_xy, car_z, heading_to) through lm_lib.chase_view
VIEWS = {
    "ref_front_south": ("ref", "galata_kulesi/02_day_full_direct.jpg",
                        "whole tower from a street below it (Lüleci Hendek, south-east), looking up",
                        (-1014.7, -700.7, 21.7), (-1035.4, -661.8, 41.3), 62),
    "ref_low_body": ("ref", "galata_kulesi/04_day_low_body.jpg", "tower base and shaft from the square, low",
                     (-1069.1, -660.0, 22.8), (-1043.0, -667.0, 37.2), 75),
    "ref_entrance": ("ref", "galata_kulesi/09_entrance_inscription.jpg", "entrance with the inscription panel",
                     (-1048.3, -677.2, 22.8), (-1044.6, -670.8, 25.2), 55),
    "ref_gallery": ("ref", "galata_kulesi/10_gallery_balcony_railing.jpg",
                    "on the gallery: piers with ball finials, iron railing, wooden handrail, the drum wall",
                    (-1045.05, -672.64, 60.32), (-1049.62, -670.09, 59.2), 60),
    "ref_top_detail": ("ref", "galata_kulesi/01_day_top_detail.jpg", "top: cornice, arcade, cone, finial (tele)",
                       (-995.0, -735.0, 45.0), (-1043.0, -667.0, 64.5), 17),
    "ref_far_skyline": ("ref", "galata_kulesi/07_far_skyline_rooftops.jpg", "far silhouette over Karaköy rooftops",
                        (-1000.0, -900.0, 6.0), (-1043.0, -667.0, 52.0), 14),
    "ref_kamondo": ("ref", "kamondo/01_camondo_stairs_front.jpg", "Kamondo stairs from across Bankalar Cd.",
                    None, None, 60),
    "ref_yuksek": ("ref", "yuksek_kaldirim/01_yuksek_kaldirim_up.jpg", "Yüksek Kaldırım looking up from Kemeraltı",
                   None, None, 60),
    "ref_square_street": ("ref", "galata_meydani/01_square.jpg",
                          "on foot up Büyük Hendek Cd. (cafés, awnings), the tower closing the street",
                          (-1097.8, -626.2, 18.9), (-1043.0, -667.0, 45.0), 60),
    "game_kamondo": ("work", None, "same camera as the in-game shot kamondo", (-1088.0, -760.0, 5.0), (-1080.0, -735.0, 9.0), 64),
    "work_kam_top": ("work", None, "Kamondo from above", (-1094.0, -765.0, 22.0), (-1079.5, -737.0, 5.0), 55),
    "work_terrace": ("work", None, "the south viewing terrace from the ring sidewalk", None, None, 66),
    "work_yfoot": ("work", None, "Yüksek Kaldırım foot from above", (-983.0, -802.0, 16.0), (-998.0, -768.0, 4.0), 55),
    "work_terrace_top": ("work", None, "terrace from above", (-1030.0, -680.0, 34.0), (-1048.0, -702.0, 19.0), 55),
    "work_aerial": ("work", None, "aerial over the hillside block", (-985.0, -805.0, 55.0), (-1045.0, -725.0, 12.0), 50),
    "street_hero_buyukhendek": ("street", None, "hero: Büyük Hendek Cd. from the north-west, the tower dead ahead (95 m)", ((-1116.3, -606.5), 14.38, (-1114.4, -608.1)), None, None, 66),
    "street_serdar": ("street", None, "Serdar-ı Ekrem Cd. from the north-east, the tower ahead (80 m)", ((-982.5, -614.7), 22.5, (-984.1, -616.6)), None, None, 66),
    "street_ring_south": ("street", None, "ring road south side driving east past the terrace and the tower base", ((-1050.0, -688.0), 21.0, (-1036.0, -689.0)), None, None, 66),
    "street_bankalar": ("street", None, "Bankalar Cd. driving west, Kamondo opening on the right", ((-1082.9, -756.5), 2.78, (-1085.1, -755.3)), None, None, 66),
    "street_kemeralti": ("street", None, "Kemeraltı Cd. driving north-east, Yüksek Kaldırım foot on the left", ((-989.1, -787.7), 1.02, (-987.8, -785.7)), None, None, 66),
}


def setup():
    lm_lib.link_context("galata")
    with bpy.data.libraries.load(os.path.join(HERE, "galata.blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("LM_VIS", "LM_FAR")]
    sc = bpy.context.scene
    for c in dst.collections:
        sc.collection.children.link(c)
    # houses this group clears (patch bld_clear) leave the context too
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "map", "kit"))
    import gl_dress
    import gl_site
    from gl_geo import point_in_poly
    gone = set()
    for i, (_, pts) in gl_dress.BUILDINGS.items():
        c = (sum(p[0] for p in pts) / 4, sum(p[1] for p in pts) / 4)
        if any(point_in_poly(c, poly) for poly in gl_site.BLD_CLEAR_ALL()):
            gone.add(i)
    for o in bpy.data.collections["DRESSING"].objects:
        if o.get("b") in gone:
            o.hide_render = True
    print("CLEARED houses", sorted(gone))
    # preview of the patch's face_clear (the garden-wall faces across the stair feet and the terrace stair go)
    import bmesh
    with open(os.path.join(HERE, "patch.json"), encoding="utf-8") as f:
        rules = json.load(f).get("face_clear", [])
    for name in sorted({e["object"] for e in rules}):
        o = bpy.data.objects[name]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        mw = o.matrix_world
        dead = [f for f in bm.faces
                if any(point_in_poly(tuple((mw @ f.calc_center_median())[:2]), e["poly"]) and
                       (not e["vertical"] or abs(f.normal.z) < 0.3) for e in rules if e["object"] == name)]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
        print("COURT WALL faces removed", len(dead))
    # ... and of its dress_clear (loose placements only)
    with open(os.path.join(HERE, "patch.json"), encoding="utf-8") as f:
        dress = json.load(f).get("dress_clear", [])
    n = 0
    for o in bpy.data.collections["DRESSING"].objects:
        src = o.data.name if o.data else (o.instance_collection.name if o.instance_collection else o.name)
        if o.get("b") is None and any(any(src.startswith(k) or o.name.startswith(k) for k in e["kinds"]) and
                                      point_in_poly((o.matrix_world.translation.x, o.matrix_world.translation.y), e["poly"]) for e in dress):
            o.hide_render = True
            n += 1
    print("DRESS cleared", n)
    img = atlas_preview()
    for m in bpy.data.materials:
        if m.name.startswith("M_lm") and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE":
                    n.image = img
    return {c.name: c for c in dst.collections}


def atlas_preview():
    """The landmark atlas from the slot PNGs. lm_lib.materials()' preview comes out blank here (Blender 5.2: setting
    the colour space after the pixels regenerates a generated image, and it is not kept packed), so renders refill it,
    colour space first."""
    import numpy as np
    A, S = lm_lib.ATLAS, lm_lib.SLOT
    im = bpy.data.images.new("lm_atlas_render", A, A, alpha=True)
    im.colorspace_settings.name = "sRGB"
    px = np.zeros((A, A, 4), dtype=np.float32)
    for group, slots in lm_lib.SLOTS.items():
        for s in slots:
            p = lm_lib.slot_png(group, s)
            if not os.path.exists(p):
                continue
            src = bpy.data.images.load(p, check_existing=False)
            if tuple(src.size) != (S, S):
                src.scale(S, S)
            a = np.array(src.pixels[:], dtype=np.float32).reshape(S, S, 4)
            x0, y0, _, _ = lm_lib.slot_rect(s)
            px[A - y0 - S:A - y0, x0:x0 + S] = a
            bpy.data.images.remove(src)
    im.pixels[:] = px.ravel()
    im.update()
    return im


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    rnd = int(argv[0]) if argv else 1
    only = None
    far = "--far" in argv
    out = os.path.join(HERE, "renders")
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]
    skip = {argv[argv.index(k) + 1] for k in ("--out", "--only") if k in argv}
    rest = [a for a in argv[1:] if not a.startswith("--") and a not in skip]
    if rest:
        only = rest[0].split(",")
    cols = setup()
    cols["LM_FAR"].hide_render = not (far or "--both" in argv)   # --both: as the game draws it (far always on)
    cols["LM_VIS"].hide_render = far
    if "--only" in argv:   # work renders: keep just the LM_VIS objects whose name starts with this
        keep = argv[argv.index("--only") + 1]
        for o in cols["LM_VIS"].objects:
            o.hide_render = not o.name.startswith(keep)
        if "--nocity" in argv:
            for c in ("CITY", "DRESSING"):
                bpy.data.collections[c].hide_render = True
    index = []
    for name, v in VIEWS.items():
        kind, ref, what = v[0], v[1], v[2]
        if (only and name not in only) or (not only and kind == "work"):
            continue
        if kind == "street":
            car_xy, car_z, head = v[3]
            cam, look = lm_lib.chase_view(car_xy, car_z, head)
            fov = v[6]
        else:
            cam, look, fov = v[3], v[4], v[5]
            if cam is None:
                cam, look = CAMS[name]
        fn = f"r{rnd}_{name}.png"
        lm_lib.render(os.path.join(out, fn), cam, look, fov_y=fov)
        index.append({"file": fn, "kind": kind, "ref": ref, "what": what})
    if not only and out == os.path.join(HERE, "renders"):
        with open(os.path.join(out, f"r{rnd}_index.json"), "w", encoding="utf-8") as f:
            json.dump(index, f, indent=1, ensure_ascii=False)


CAMS = {
    "ref_kamondo": ((-1090.7, -756.8, 4.7), (-1081.2, -739.2, 6.0)),
    "ref_yuksek": ((-990.35, -787.8, 2.9), (-1003.0, -743.5, 11.0)),
    "work_terrace": ((-1029.0, -687.5, 22.9), (-1050.0, -701.0, 21.8)),
}
main()
