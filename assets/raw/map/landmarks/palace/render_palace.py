# Round renders for the palace group: appends palace.blend's LM_VIS into the context scene (lm_lib.link_context),
# hides dressing that patch.json's bld_clear removes in game, renders ref-matched and chase-camera views.
#   LM_ROUND=1 [LM_ONLY=ref_1,street_2] blender -b --factory-startup --python-exit-code 1 -P render_palace.py
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "..", "tools", "map")))
import lm_lib  # noqa: E402
import build_palace as B  # noqa: E402

RND = int(os.environ.get("LM_ROUND", "1"))
ONLY = [s for s in os.environ.get("LM_ONLY", "").split(",") if s]
OUT = os.environ.get("LM_RENDER_OUT") or os.path.join(HERE, "renders")


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(os.path.join(HERE, "palace.blend"), link=False) as (src, dst):
        dst.collections = ["LM_VIS"]
    for c in dst.collections:
        bpy.context.scene.collection.children.link(c)
    lm_lib.link_context("palace")
    patch = json.load(open(os.path.join(HERE, "patch.json"), encoding="utf-8"))
    hidden = 0
    for o in bpy.data.collections["DRESSING"].all_objects:
        if o is not None and any(B.inside(o.location[:2], poly) for poly in patch["bld_clear"]):
            o.hide_render = True
            hidden += 1
    print("dressing hidden", hidden)


def lane(st, sgn=1, off=3.6):
    """Point on the road at station st, off metres to the right of NE travel (sgn = 1) or of SW travel (sgn = -1)."""
    p, t = B.ROAD.at(st)
    q = p + Vector((t.y, -t.x)) * off * sgn
    return (q.x, q.y)


def chase(car, to):
    cam, look = lm_lib.chase_view(car, 0.0, to)
    return dict(cam=cam, look=look, fov=66)


def shots():
    FS = B.road_frame(B.S_SAL)
    FSg = FS.sub(0.0, -B.SAL_SET)
    FH = B.road_frame(B.S_HAZ)
    FHg = FH.sub(0.0, -B.HAZ_SET)
    sal_a = B.ad(FS.p(0, 0))[0]
    mua_a = (B.MUA[0] + B.MUA[1]) / 2
    gate_back_d = B.ad(FSg.p(0, -3.4))[1]
    pool = B.cf(sal_a, (B.SEL[3] + gate_back_d) / 2)
    pool_land = Vector(B.cf(sal_a, (B.SEL[3] + gate_back_d) / 2 + 19.0))
    R = "assets/raw/map/landmarks/palace/refs/"
    out = [
        ("ref_1", "ref", R + "saltanat_kapisi/01_front_full_complex.jpg", "Saltanat Kapısı complex front-on from the far kerb",
         dict(cam=FSg.p(0, 31.0, 1.7), look=FSg.p(0, 0, 7.0), fov=52)),
        ("ref_2", "ref", R + "saltanat_kapisi/02_front_close_guards.jpg", "Saltanat Kapısı close: arch, iron gate, guards, booths",
         dict(cam=FSg.p(0.6, 12.0, 1.6), look=FSg.p(0.6, 0, 6.4), fov=58)),
        ("ref_3", "ref", R + "hazine_kapisi/01_front_2015.jpg", "Hazine Kapısı front-on from the street",
         dict(cam=FHg.p(0, 19.0, 1.6), look=FHg.p(0, 0, 8.0), fov=54)),
        ("ref_4", "ref", R + "palace/01_sea_facade_front.jpg", "Muayede block and sea fence from the water",
         dict(cam=(*B.cf(mua_a, -75.0), 4.0), look=(*B.cf(mua_a, 30.0), 13.0), lens=45)),
        ("ref_5", "ref", R + "palace/02_sea_facade_bosphorus.jpg", "whole sea facade from the Bosphorus",
         dict(cam=(*B.cf(mua_a - 10, -250.0), 3.0), look=(*B.cf(mua_a - 10, 30.0), 10.0), lens=32)),
        ("ref_6", "ref", R + "palace/06_land_facade_swan_pool.jpg", "Selamlık land facade over the swan fountain",
         dict(cam=(pool_land.x, pool_land.y, 1.9), look=(*B.cf(sal_a, B.SEL[3]), 10.0), fov=50)),
        ("ref_7", "ref", R + "palace/05_overview_besiktas.jpg", "along the quay from the Dolmabahçe end",
         dict(cam=(*B.cf(-48.0, -9.0), 3.0), look=(*B.cf(230.0, 26.0), 10.0), lens=30)),
        ("street_1", "street", None, "Dolmabahçe Cd NE-bound from node 2: street wall (roundels, pilasters, lattice parapet, urns), Hazine flags ahead",
         chase(lane(4.0), lane(24.0))),
        ("street_2", "street", None, "hero: NE-bound arriving at the Saltanat Kapısı",
         chase(lane(146.0), lane(166.0))),
        ("street_3", "street", None, "SW-bound on Beşiktaş Cd: Saltanat Kapısı and the long wall on the left",
         chase(lane(214.0, -1), lane(194.0, -1))),
        ("street_4", "street", None, "NE-bound on Beşiktaş Cd towards the corner at Hayrettin İskelesi Sk",
         chase(lane(262.0), lane(282.0))),
        ("street_5", "street", None, "NE-bound alongside the Hazine Kapısı forecourt",
         chase(lane(30.0), lane(50.0))),
    ]
    return out


def main():
    setup()
    idx = []
    for name, kind, ref, what, v in shots():
        f = f"r{RND}_{name}.png"
        idx.append({"file": f, "kind": kind, "ref": ref, "what": what})
        if ONLY and name not in ONLY:
            continue
        lm_lib.render(os.path.join(OUT, f), v["cam"], v["look"], fov_y=v.get("fov"), lens=v.get("lens"))
        print("rendered", f)
    with open(os.path.join(OUT, f"r{RND}_index.json"), "w", encoding="utf-8") as fh:
        json.dump(idx, fh, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
