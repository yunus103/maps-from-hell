# Writes shots.json (tools/map/lm_shots.mjs cameras) for Galataport from the build's (u along Kemankeş Cd, o seaward) frame.
import json
import os

U, N, O = (0.75503, 0.65569), (0.65569, -0.75503), (-948.0, -872.0)


def XZ(u, o):   # game coordinates
    return [round(O[0] + U[0] * u + N[0] * o, 2), round(-(O[1] + U[1] * u + N[1] * o), 2)]


def chase(i, car, head):
    return {"id": i, "car": XZ(*car), "heading": XZ(*head)}


def free(i, car, cam, look, fov=50):
    c, k = XZ(*cam[:2]), XZ(*look[:2])
    return {"id": i, "car": XZ(*car), "heading": XZ(car[0] + 10, car[1]), "cam": [c[0], cam[2], c[1]],
            "look": [k[0], look[2], k[1]], "fov": fov}


SHOTS = [
    chase("gp_warm", (200, -1.0), (180, -1.0)),      # first shot of a run: the colliders are still streaming in
    chase("gp_sw_270", (272, -1.0), (250, -1.0)), chase("gp_sw_200", (200, -1.0), (180, -1.0)),
    chase("gp_sw_125", (125, -1.0), (105, -1.0)), chase("gp_ne_40", (46, 0.5), (66, -0.6)),
    chase("gp_ne_75", (76, -1.5), (96, -2.0)), chase("gp_ne_140", (138, -2.0), (158, -2.0)),
    chase("gp_maliye", (87.5, -30), (87.5, 0)), chase("gp_sarap", (161.9, -34), (161.9, 0)),
    chase("gp_mescid", (236.2, -34), (236.2, 0)), chase("gp_quay", (72, 30.5), (100, 33.0)),
    free("gp_prom", (100, 30), (98, 33.5, 2.6), (170, 24, 6.5), 60),
    free("gp_sea", (150, 30), (118, 128, 7), (156, 40, 11), 60),
    free("gp_aerial", (110, 30), (42, 96, 36), (140, 30, 6), 55),
    free("gp_land_air", (120, -2), (70, -45, 42), (130, 20, 4), 55),
    free("gp_sw_sea", (62, 32), (18, 74, 5), (110, 46, 9), 55),
    free("gp_modern", (150, -2), (138, -4.4, 6.5), (122, 11.5, 7.5), 75),
    free("gp_cube", (110, -1), (84, 1.5, 2.6), (99, 13, 5.0), 60),
    free("gp_paket", (72, -1.5), (40, 0.5, 2.6), (62, 11, 6.2), 60),
    # the ship on the skyline: from Galata Bridge and from the tower's gallery (game coordinates)
    {"id": "gp_bridge", "car": [-1075.0, 955.0], "heading": XZ(150, 50), "cam": [-1073.0, 9.0, 952.0], "look": [XZ(160, 50)[0], 14, XZ(160, 50)[1]], "fov": 40},
    free("gp_iskele", (-40, 0), (-22, 34, 3.2), (130, 50, 14), 55),
    {"id": "gp_tower", "car": [-983.68, 779.55], "heading": [-960, 790], "cam": [-1030, 57, 674], "look": [-800, 2, 812], "fov": 45},
]
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots.json"), "w", encoding="utf-8") as f:
    f.write("[\n" + ",\n".join(json.dumps(s) for s in SHOTS) + "\n]\n")
