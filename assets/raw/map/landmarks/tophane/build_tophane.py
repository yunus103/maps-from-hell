# Tophane: Nusretiye Camii, Kılıç Ali Paşa Camii (with its hamam and precinct), Tophane Çeşmesi, Tophane Saat Kulesi and
# the meydan between them. Builds LM_VIS / LM_FAR / LM_COL into tophane.blend and writes patch.json.
#   python <bl.py> -b --factory-startup --python-exit-code 1 -P build_tophane.py
# Models: tp_nusretiye.py, tp_kilicali.py, tp_square.py on the shared helpers in tp_parts.py; pictures: make_atlas.py.
import json
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "..", "..", "tools", "map")]

import lm_lib
import tp_cull
import tp_kilicali as K
import tp_nusretiye as N
import tp_square as S
from tp_parts import B, GROUP, G, Cols, Place, put

NUS, NUS_YAW = (-668.0, -594.0), math.atan2(0.305, 0.952)
SAAT = (-700.0, -612.0)
CES, CES_YAW = (-748.0, -600.0), math.radians(19)
KAP, KAP_YAW = (-796.8, -626.7), math.atan2(0.599, 0.801)

vis, col, far = lm_lib.new_scene()
Pn, Ps, Pc = Place(NUS, NUS_YAW), Place(SAAT, NUS_YAW), Place(CES, CES_YAW)
Pk = Place(KAP, KAP_YAW, at=(K.CX, K.CY))
Ph = Place(KAP, KAP_YAW, at=(-18.0, -7.0))
tris, full, worlds = {}, {}, {}
CULL = "cull" in sys.argv


def emit(name, build, P, follow=False, coll=vis, **env):
    local = B(**env)
    build(local)
    world = G()
    if P is None:                                  # built in world coordinates
        world.merge(local, lambda v: v)
    else:
        put(world, local, P, follow)
    full[name] = world.tris()
    if coll is vis:
        worlds[name] = world                       # leaves the faces no camera sees out below
    else:
        lm_lib.add_mesh(coll, name, lm_lib.to_mesh(world, name))


def kap_body(g):
    K.hall(g)
    K.portico(g)
    K.minaret(g)


emit("lmx_nusretiye", N.mosque, Pn, foot=2.2, under=(N.Z1, N.Z2, N.Z3, N.Z4), top=30)
emit("lmx_nusretiye_court", lambda g: N.court(g, Pn), Pn, True, foot=0.0, top=5)
emit("lmx_kilic_ali_pasa", kap_body, Pk, foot=2.0, under=(K.ZM, K.ZC), top=20, tints=K.TINTS)
emit("lmx_kilic_ali_pasa_hamam", K.hamam, Ph, foot=1.6, under=(6.0,), top=9, tints=K.TINTS)
emit("lmx_kilic_ali_pasa_court", lambda g: K.court(g, Pk), Pk, True, foot=1.2, top=5, tints=K.TINTS)
emit("lmx_tophane_cesmesi", S.cesme, Pc, foot=1.1, under=(S.CZ,), top=8, tints=S.MARBLE_TINTS)
emit("lmx_tophane_saat", S.saat, Ps, foot=1.2, under=(4.62, 8.2, 11.0), top=14, tint=(1.0, 0.95, 0.87))
emit("lmx_tophane_meydan", lambda g: S.meydan(g, Pn), Pn, True, foot=0.0, top=4)
emit("lmx_tophane_ground", S.finish_paving, None, foot=0.0)
emit("far_nusretiye", N.far, Pn, coll=far, foot=2.0, top=20)
emit("far_kilic_ali_pasa", K.far, Pk, coll=far, foot=2.0, top=20, tints=K.TINTS)


def closed(x, y):
    """Where no camera stands: inside the two precincts (more than 4 m from the wall: the chase camera swings over it)
    and inside the solids."""
    a, b = Pn.l(x, y)
    if abs(a) < 23.0 and -17.0 < b < 18.6:
        return True
    a, b = Pk.l(x, y)
    if -27.0 < a < 24.0 and -11.0 < b < 3.4:
        return True
    a, b = Pc.l(x, y)
    if max(abs(a), abs(b)) < 4.4:
        return True
    a, b = Ps.l(x, y)
    return max(abs(a), abs(b)) < 2.8


# shot, chase and anchor cameras (game x, y, z), the aerial one with a little room around it
CAMS = [(-641.93, 6.25, 546.83), (-718, 4, 590), (-768, 6, 606), (-742, 3.5, 584), (-833.41, 6.49, 629.94), (-794.92, 6.11, 550.64), (-764.93, 2.47, 675.49)]
CAMS += [(-740 + a, 48 + b, 510 + c) for a, b, c in ((0, 0, 0), (-12, 0, 0), (12, 0, 0), (0, 9, -6), (0, -8, 6))]
if CULL:
    tp_cull.compute(worlds, [NUS, SAAT, CES, KAP], closed, [(x, -z, y) for x, y, z in CAMS])
hid = tp_cull.load()
if hid["digest"] != tp_cull.digest(worlds):
    print("CULL cull.json was made for another state of the model: run with `-- cull` before shipping")
for name, world in worlds.items():
    tp_cull.drop(world, name, set(hid["keys"].get(name, ())))
    tris[name] = world.tris()
    lm_lib.add_mesh(vis, name, lm_lib.to_mesh(world, name))


def collision(name, *parts):
    """One COL object per spot. parts = (function, place) pairs."""
    cl = Cols(parts[0][1])
    for fn, P in parts:
        cl.P = P
        fn(cl)
    lm_lib.add_mesh(col, f"COL_landmarks_{name}", cl.mesh(f"COL_landmarks_{name}"))


collision("nusretiye", (N.cols, Pn))
collision("kilic_ali_pasa", (K.cols, Pk), (K.court_cols, Pk))
collision("tophane_cesmesi", (S.cesme_cols, Pc))
collision("tophane_saat", (S.saat_cols, Ps))
collision("tophane_meydan", (S.meydan_cols, Pn))


# ---------------------------------------------------------------- patch
def poly(P, pts):
    return [[round(v, 2) for v in P.w(*p)] for p in pts]


def bbox(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def around(x, y, r):
    return bbox(x - r, y - r, x + r, y + r)


# footprints (+1 m) of the first-generation models: both mosques with their platforms, the fountain, the clock tower
OLD = [bbox(-689.7, -614.5, -646.5, -572.5), bbox(-812.3, -641.9, -781.6, -611.0), bbox(-756.5, -608.5, -739.5, -591.5),
       bbox(-705.5, -617.0, -695.0, -606.5)]
# Generic houses without a door anchor that hid the landmarks: the corner house on the fountain's kerb, the two corner
# houses inside the Kılıç Ali Paşa block (the hamam stands there now). The patcher tests the building's centre.
HOUSES = [around(-756.89, -596.94, 2.5), around(-821.05, -639.23, 2.5), around(-813.38, -651.08, 2.5)]
LOOSE = ["K_tree", "K_bench", "K_planter", "K_pot", "K_crate", "K_aframe", "K_laundry", "K_bucket", "K_trash"]
patch = {
    "replace": ["lm_nusretiye", "lm_nusretiye_platform", "lm_kilic_ali_pasa", "lm_kilic_ali_pasa_platform", "lm_tophane"],
    "col_clear": OLD,
    "bld_clear": HOUSES,
    "dress_clear": [
        {"poly": poly(Pn, [(-28.3, -17.5), (28.3, -17.5), (28.3, 23.6), (-28.3, 23.6)]), "kinds": ["K_tree", "K_bench"]},
        # the square north of its southern row of trees, and the two kerb trees in the sight lines from the avenue
        {"poly": poly(Pn, [(-90.4, 2.4), (-27.0, 2.4), (-27.0, 28.6), (-90.4, 28.6)]), "kinds": LOOSE},
        {"poly": poly(Pn, [(-54.0, -9.0), (-27.0, -9.0), (-27.0, 2.4), (-54.0, 2.4)]), "kinds": LOOSE},
        {"poly": poly(Pn, [(-92.6, 11.0), (-90.0, 11.0), (-90.0, 23.0), (-92.6, 23.0)]), "kinds": LOOSE},
        # in front of the two mosque gates and the name plate
        {"poly": poly(Pn, [(-3.0, 25.2), (8.6, 25.2), (8.6, 27.6), (-3.0, 27.6)]), "kinds": ["K_tree", "K_pot", "K_scooter"]},
        {"poly": poly(Pk, [(-17.5, 8.4), (-11.0, 8.4), (-11.0, 11.4), (-17.5, 11.4)]), "kinds": ["K_lamp_street", "K_scooter"]},
        {"poly": around(-773.3, -604.6, 0.8), "kinds": ["K_scooter"]},
        # trees whose pits cut through the walls and hedges of the new lawns, one against Nusretiye's fence
        *({"poly": around(x, -z, 0.8), "kinds": ["K_tree"]} for x, z in ((-745.6, 624.9), (-742.4, 634.4), (-737.7, 616.5), (-732.6, 634.1), (-720.6, 625.3), (-651.2, 614.1))),
        # the washing line that hung from one of those houses
        {"poly": poly(Pk, [(-31.0, 5.5), (-25.5, 5.5), (-25.5, 10.5), (-31.0, 10.5)]), "kinds": ["K_laundry"]},
        # and the two cables strung to them: the other end would hang in the air
        {"poly": around(-837.15, -651.21, 1.0), "kinds": ["K_wire_span"]},
        {"poly": around(-803.0, -668.56, 1.0), "kinds": ["K_wire_span"]},
    ],
    # the generic courtyard wall of the Kılıç Ali Paşa block (the precinct wall stands on its line)
    # and the flower bed that lay along its Tophane side (its faces only: the court's floor has none centred in the strip)
    "face_clear": [{"object": "city_courtyards", "vertical": True, "poly": poly(Pk, [(-32.6, -15.0), (22.0, -11.2), (27.5, -8.8), (31.8, 8.4), (-32.6, 8.4)])},
                   {"object": "city_courtyards", "vertical": False, "poly": poly(Pk, [(25.0, -7.4), (26.4, -7.4), (30.8, 7.7), (25.0, 7.7)])}],
    "far_clear": OLD,
    "spots": {"nusretiye": list(NUS), "kilic_ali_pasa": list(KAP), "tophane_cesmesi": list(CES), "tophane_saat": list(SAAT)},
}
print("TRIS", json.dumps(tris), "uncut", json.dumps(full), "LM_VIS", lm_lib.stats(vis), "LM_FAR",
      lm_lib.stats(far), "LM_COL", len(col.objects))
lm_lib.save(GROUP, patch)
