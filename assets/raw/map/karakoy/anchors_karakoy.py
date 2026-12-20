# Designer anchors for Karaköy–Galata (contract: src/world/tiles/anchorTypes.ts, writer tools/map/export_tiles.py),
# built into the collection ANCHORS after anchors_besiktas.apply() (same helpers: positions, ground z, empties).
# Mission slots (src/game/missions/stories.ts): regular_k1 = Kemal Hırdavat (shop), regular_k2 = Kule Manzara Apt.
# (Madam Eleni's balcony on the tower ring); A_cut_kopru (marks necmi, fisher) on the bridge's Golden Horn rail,
# A_cut_kule (bride, photographer) in front of the Kuledibi florist with the tower in shot, A_cut_karakoy_iskele
# (captain) at the pier root with the vapur at the head. Each cutscene stands by a place (the drop-off is the place
# nearest to it).
import math
import random

import plan as PL
import anchors_besiktas as AB
import layout_karakoy as K
import dress_karakoy as DK

L = PL.L
ns = None


def place_index(name_tr):
    return next(i for i, p in enumerate(L.PLACES) if p[7] == name_tr)


def pier_frame(pier):
    (x0, y0), (x1, y1) = pier
    Lp = math.hypot(x1 - x0, y1 - y0)
    u = ((x1 - x0) / Lp, (y1 - y0) / Lp)
    n = (-u[1], u[0])
    return lambda f, l: (x0 + u[0] * f + n[0] * l, y0 + u[1] * f + n[1] * l), u, Lp


def toward(p, q):
    return PL.norm((q[0] - p[0], q[1] - p[1]))


def crowd(cid, kind, density, poly, idle=None, n_idle=6, seats=()):
    rng = random.Random(cid)
    G = PL.G
    idle = idle if idle is not None else AB.inside_pts(poly, n_idle, rng)
    seat = []
    for it in ns["P"].inst:
        if it[0] in seats and G.point_in_poly(it[1], poly):
            seat.append((it[1][:2], (math.sin(it[2]), -math.cos(it[2]))))
    seat = seat[:12]
    c = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
    o = AB.empty(cid, c, 0.0, None, props=dict(type="crowd", kind=kind, density=float(density)), size=3)
    AB.poly_mesh("POLY_" + cid[2:], poly, o)
    for i, q in enumerate(idle):
        AB.empty(f"IDLE_{i + 1}", q, 0.0, None, o)
    for i, (q, d) in enumerate(seat):
        AB.empty(f"SEAT_{i + 1}", q, 0.45, d, o)
    return len(idle), len(seat)


def cut(cid, template, p, d, cam, cam_h, look, look_h, marks, fov=50.0):
    o = AB.empty(cid, p, 0.0, d, props=dict(type="cutscene", radius=8.0, template=template), size=2)
    c = AB.empty("CAM_" + cid[6:], cam, cam_h, toward(cam, look), o, dict(fov=fov))
    AB.empty("LOOK_" + cid[6:], look, look_h, None, c)
    counts = {}
    for role, q, dm in marks:
        counts[role] = counts.get(role, 0) + 1
        AB.empty(f"MARK_{role}_{counts[role]}", q, 0.0, dm, o)


def clear_shot(cam, look, half_deg, dist, keep=("K_fisherman", "K_bait_bucket", "K_quay_rail")):
    """Loose street props (not part of a building) in front of a cutscene cam, inside the wedge round its view: a
    lamp, a sign pole, a parked scooter or bunting would stand across the shot."""
    u = toward(cam, look)
    c = math.cos(math.radians(half_deg))

    def in_shot(it):
        if it[6] is not None or it[0].startswith(keep):
            return False
        dx, dy = it[1][0] - cam[0], it[1][1] - cam[1]
        d = math.hypot(dx, dy)
        return d < 1.0 or (d < dist and dx * u[0] + dy * u[1] > c * d)
    return DK.drop_inst(ns["P"], in_shot)


def apply(globs):
    global ns
    ns = globs
    AB.ns = globs
    AB.GROUND = AB.GROUND + ("lm_karakoy_iskele_head", "lm_kabatas_iskele_head", "lm_karakoy_iskele_pier",
                             "lm_kabatas_iskele_pier")
    P = ns["P"]
    br, Ls, BRO = K.br, K.BR_LEN, K._BRO
    west = (-K.BR_P[0], -K.BR_P[1])
    rep = []
    # ---- crowds
    for side, nm in ((-1, "w"), (1, "e")):   # anglers' strips along both bridge railings ('iskele': oltacı spots)
        poly = [br(18, side * 13.7), br(Ls - 6, side * 13.7), br(Ls - 6, side * (BRO - 0.5)), br(18, side * (BRO - 0.5))]
        idle = [br(s + (6 if side > 0 else 0), side * (BRO - 0.9)) for s in range(22, int(Ls) - 8, 12)]
        rep.append(crowd(f"A_crowd_kopru_{nm}", "iskele", 3.0, poly, idle))
    for key, pier in (("karakoy_iskele", K.KARAKOY_PIER), ("kabatas_iskele", K.KABATAS_PIER)):
        at, u, Lp = pier_frame(pier)
        poly = [at(3.0, -5.0), at(Lp - 9.0, -5.0), at(Lp - 9.0, 5.0), at(3.0, 5.0)]
        rep.append(crowd(f"A_crowd_{key}", "iskele", 3.0, poly, n_idle=6))
    tx, ty = K.TOWER
    arc = lambda r, a: (tx + r * math.cos(math.radians(a)), ty + r * math.sin(math.radians(a)))
    poly = [arc(14.4, a) for a in range(200, 341, 20)] + [arc(8.6, a) for a in range(340, 199, -20)]
    rep.append(crowd("A_crowd_kule", "meydan", 2.5, poly, n_idle=6, seats=("K_bench",)))
    fx, fy = L.SPOTS["tophane_cesmesi"][:2]
    poly = [(fx + 12 * math.cos(math.radians(a)), fy + 12 * math.sin(math.radians(a))) for a in range(0, 360, 45)]
    poly = [q for q in poly if not PL.G.in_water(q)]
    rep.append(crowd("A_crowd_tophane", "meydan", 2.0,
                     poly, [q for q in AB.inside_pts(poly, 9, random.Random(5)) if math.dist(q, (fx, fy)) > 5.0][:5]))
    poly = [K.uv(48, -27.0), K.uv(292, -27.0), K.uv(292, -36.5), K.uv(48, -36.5)]
    rep.append(crowd("A_crowd_galataport", "park", 2.0, poly, n_idle=8, seats=("K_bench",)))
    for cid, (a, b) in (("A_crowd_kemankes", ("MH1", "MH2")), ("A_crowd_bankalar", ("BK1", "BK3")),
                        ("A_crowd_serdar", ("TW2", "SE1")), ("A_crowd_persembe", ("TS1", "TS2"))):
        poly = AB.street_poly(a, b, 0.12, 0.88)
        idle = [AB.point((a, b, t, lat)) for t, lat in ((0.2, "walk"), (0.38, "-walk"), (0.55, "walk"),
                                                         (0.7, "-walk"), (0.84, "walk"))]
        rep.append(crowd(cid, "carsi", 2.5, poly, idle))
    # ---- cutscenes
    # on the west sidewalk at the Golden Horn rail, between the anglers at s 14 and 36 and the lamps at 20 and 42;
    # the cam looks past them out over the Golden Horn to the peninsula skyline (40 deg off the bridge axis)
    pc = br(26.75, -15.0)
    v = (math.cos(math.radians(40)), -math.sin(math.radians(40)))     # (s, lat)
    kc, kl = br(26.75 - 6.5 * v[0], -15.6 - 6.5 * v[1]), br(26.75 + 120 * v[0], -15.6 + 120 * v[1])
    cut("A_cut_kopru", "spot", pc, west, kc, 1.7, kl, 5.0,
        [("necmi", br(25.5, -15.6), west), ("fisher", br(28.0, -15.6), west)])
    cleared = [clear_shot(kc, kl, 42.0, 14.0)]
    # up Serdar-ı Ekrem: the classic street view of the whole tower, cone included (clear sight line, no pole or
    # tree across it); the photographer shoots the bride in the foreground, the tower between them
    e = P.city.edge("TW2", "SE1")
    q, tn = e.pos(52.2), e.tan(52.2)
    kc = (q[0] + tn[1] * (e.h + 1.3), q[1] - tn[0] * (e.h + 1.3))
    u = toward(kc, K.TOWER)
    n = (-u[1], u[0])
    pk = (kc[0] + u[0] * 7.0, kc[1] + u[1] * 7.0)
    pb = (kc[0] + u[0] * 9.5 + n[0] * 1.9, kc[1] + u[1] * 9.5 + n[1] * 1.9)
    pp = (kc[0] + u[0] * 5.0 - n[0] * 1.3, kc[1] + u[1] * 5.0 - n[1] * 1.3)
    PHOTOG = (-989.3, -628.4)   # Dec 20 2026 staging pass: beside the bride, clear of the car at the kerb stop
    cut("A_cut_kule", "spot", pk, u, kc, 1.6, K.TOWER, 18.0,
        [("bride", pb, toward(pb, pp)), ("photographer", PHOTOG, toward(PHOTOG, pb))], fov=55.0)
    cleared.append(clear_shot(kc, K.TOWER, 12.0, 45.0))      # the strip in front of the tower
    at, u, Lp = pier_frame(K.KARAKOY_PIER)
    back = (-u[0], -u[1])
    cut("A_cut_karakoy_iskele", "spot", at(-6.0, 0.0), u, at(-13.0, -4.0), 2.2, at(Lp + 14.0, 6.0), 4.0,
        [("captain", (-961.4, -895.2), back)])   # Dec 20 2026: in the open, clear of the bench and lamp post
    # ---- signatures
    yk, km = L.SPOTS["yuksek_kaldirim"], L.SPOTS["kamondo"]
    mid = lambda ab: ((ab[0][0] + ab[1][0]) / 2, (ab[0][1] + ab[1][1]) / 2)
    sigs = [
        ("A_sig_galata", "Galata Tower", "Galata Kulesi", 30.0, K.TOWER, None),
        ("A_sig_kopru", "Galata Bridge", "Galata Köprüsü", 60.0, br(Ls * 0.5, 0.0), None),
        ("A_sig_halic", "View of the Golden Horn", "Haliç Manzarası", 20.0, br(30.0, -12.0), west),
        ("A_sig_karakoy_iskele", "Karaköy Pier", "Karaköy İskelesi", 28.0, at(Lp, 0.0), None),
        ("A_sig_kabatas", "Kabataş Pier", "Kabataş İskelesi", 28.0, pier_frame(K.KABATAS_PIER)[0](20.0, 0.0), None),
        ("A_sig_nusretiye", "Nusretiye Mosque", "Nusretiye Camii", 25.0, L.SPOTS["nusretiye"][:2], None),
        ("A_sig_tophane", "Tophane Fountain", "Tophane Çeşmesi", 14.0, L.SPOTS["tophane_cesmesi"][:2], None),
        ("A_sig_kilicali", "Kılıç Ali Paşa Mosque", "Kılıç Ali Paşa Camii", 20.0, L.SPOTS["kilic_ali_pasa"][:2], None),
        ("A_sig_galataport", "Galataport", "Galataport", 110.0, K.uv(155, -18.0), None),
        ("A_sig_yuksek_kaldirim", "Yüksek Kaldırım", "Yüksek Kaldırım", 30.0, mid(yk), None),
        ("A_sig_kamondo", "Kamondo Stairs", "Kamondo Merdivenleri", 14.0, mid(km), None),
        ("A_sig_persembe", "Perşembe Pazarı", "Perşembe Pazarı", 50.0, AB.point(("TS1", "TS2", 0.5, 0.0)), None),
        ("A_sig_findikli", "Fındıklı Park", "Fındıklı Parkı", 60.0, L.SPOTS["findikli_park"][:2], None),
    ]
    for sid, en, tr, r, p, h in sigs:
        AB.empty(sid, p, 0.0, h, props=dict(type="signature", name_en=en, name_tr=tr, radius=float(r)), size=4)
    # ---- regulars
    import bpy
    for slot, role, name in (("regular_k1", "shop", "Kemal Hırdavat"), ("regular_k2", "home", "Kule Manzara Apt.")):
        tgt = bpy.data.objects[f"P_{place_index(name)}"]
        AB.empty("A_" + slot, tgt.location[:2], 0.0, None, props=dict(type="regular", slot=slot, role=role,
                                                                      target=tgt.name))
    # the drop-off of each spot scene is the place nearest to it: report the distances
    near = {}
    for cid, q in (("A_cut_kopru", pc), ("A_cut_kule", pk), ("A_cut_karakoy_iskele", at(-6.0, 0.0))):
        best = min((math.dist(q, o.location[:2]), o.name) for o in bpy.data.objects if o.name.startswith("P_")
                   and o.get("kind") in ("home", "shop"))
        near[cid] = (round(best[0], 1), best[1])
    print("KARAKOY_ANCHORS crowd", rep, "cutscene 3 signature", len(sigs), "regular 2; nearest places", near,
          "props cleared from the kopru / kule shots", cleared)
