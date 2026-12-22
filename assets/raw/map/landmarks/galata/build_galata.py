# Galata landmark group: Galata Kulesi with its square, the viewing terrace on the square's south side, the terraced
# hillside of houses down to Bankalar Caddesi, Kamondo Merdivenleri and Yüksek Kaldırım. Writes galata.blend (LM_VIS / LM_COL /
# LM_FAR) and patch.json through tools/map/lm_lib.py.
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python-exit-code 1
#       -P assets/raw/map/landmarks/galata/build_galata.py
# The atlas slot (atlas/slot4.png) comes from make_atlas.py (system Python + Pillow); run that first after changing it.
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "map", "kit"))
sys.path.insert(0, HERE)

import lm_lib  # noqa: E402
import gl_tower  # noqa: E402
import gl_site  # noqa: E402
import gl_kamondo  # noqa: E402
import gl_stairs  # noqa: E402
import gl_hill  # noqa: E402

GROUP = "galata"


def main():
    vis, col, far = lm_lib.new_scene()
    C = {}

    def colset(name):
        return C.setdefault(name, lm_lib.Col())

    tower = gl_tower.build_near()
    gl_tower.place(tower)
    lm_lib.add_mesh(vis, "lmx_galata_kulesi", lm_lib.to_mesh(tower.g, "lmx_galata_kulesi"))
    ftw = gl_tower.build_far()
    gl_tower.place(ftw)
    lm_lib.add_mesh(far, "far_galata_kulesi", lm_lib.to_mesh(ftw.g, "far_galata_kulesi"))
    gl_tower.col_pieces(colset("galata_kulesi"))

    for name, g in gl_site.build(colset("galata_meydani")):
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(g, name))
    for name, g in gl_kamondo.build_kamondo(colset("kamondo")):
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(g, name))
    for name, g in gl_stairs.build_yuksek(colset("yuksek_kaldirim")):
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(g, name))
    for name, g in gl_hill.build(colset("galata_yamac")):
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(g, name))

    for spot, c in C.items():
        if c.v:
            lm_lib.add_mesh(col, f"COL_landmarks_{spot}", c.mesh(f"COL_landmarks_{spot}"))

    tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in vis.objects}
    for k, v in sorted(tris.items()):
        print(f"TRIS {k:32s} {v}")
    print("TRIS LM_VIS", lm_lib.stats(vis), "LM_FAR", lm_lib.stats(far), "LM_COL pieces",
          sum(len(c.f) for c in C.values()) // 6)

    patch = {
        "replace": ["lm_galata_kulesi", "lm_kamondo", "lm_yuksek_kaldirim"],
        "bld_clear": [gl_site.BLD_CLEAR],
        "col_clear": gl_site.COL_CLEAR,
        "far_clear": gl_site.FAR_CLEAR,
        # city_courtyards' 2 m garden wall closes the block edge across both stair feet and Yüksek Kaldırım's top
        "face_clear": [{"object": "city_courtyards", "poly": p, "vertical": True} for p in [gl_kamondo.court_wall(), *gl_stairs.court_wall_clear()]] +
                      [{"object": "city_courtyards", "poly": gl_site.stair_clear_poly(), "vertical": False}],
        "dress_clear": [{"poly": gl_kamondo.street_clear(), "kinds": gl_kamondo.STREET_KINDS}, gl_site.CLUTTER, *gl_hill.CLEAR],
        "spots": {"galata_kulesi": [gl_tower.CX, gl_tower.CY], "kamondo": list(gl_kamondo.KAM_SPOT),
                  "yuksek_kaldirim": list(gl_stairs.YUK_SPOT)},
    }
    lm_lib.save(GROUP, patch)
    print("SAVED", os.path.join(HERE, f"{GROUP}.blend"))


main()
