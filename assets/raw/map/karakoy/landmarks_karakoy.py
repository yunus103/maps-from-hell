# Karaköy–Galata bespoke pieces, run from landmarks_besiktas.dress() (same dress_city globals, same lmc / lm_world /
# AT / LANDMARK_NAMES as Beşiktaş):
#   Galata Tower (tower/galata_tower.blend: near piece in its tile, the far piece merged into city_ground, which is
#   always loaded, the prisms into COL_landmarks), the Galata Bridge (raised deck sides with the restaurant arcade
#   underneath, tram median with catenary, lamps, the closed Eminönü end: barriers, sign, the deck going on to the
#   peninsula as scenery), the coast fascia where the quay land stands over kerb height, Karaköy and Kabataş iskeles
#   (+ a vapur each), Nusretiye (the Tripo Dolmabahçe Camii, smaller), Kılıç Ali Paşa (the kit mosque), the Tophane
#   fountain and clock tower, the Galataport terminal + promenade, the Yüksek Kaldırım and Kamondo stairs (solid,
#   bollards keep cars off), Fındıklı park, the MSGSÜ facade, the Kabataş tram stop.
import json
import math
import os
import random

import bpy
from mathutils import Matrix

import kit_lib
from kit_lib import G
import plan as PL
import bespoke as BS
import landmarks_besiktas as LB
import layout_karakoy as K

HERE = os.path.dirname(os.path.abspath(__file__))
L, LG = PL.L, PL.G
CH, SW = PL.CH, PL.SW
ns = None
rng = random.Random(1773)
obox, rect, col_box = LB.obox, LB.rect, LB.col_box


def ground(p):
    return ns["P"].land_h(p)


def sq_block(pt):
    return next(b for b in ns["P"].blocks if b["square"] and LG.point_in_poly(pt, b["curb"]))


def put(name, loc, yaw, scale=(1.0, 1.0, 1.0), d="sahil"):
    P = ns["P"]
    keep = getattr(P, "cur_b", None)
    P.cur_b = None
    P.put(name, tuple(loc), yaw, scale, rng.random(), d)
    P.cur_b = keep


def street_clear(p):
    """Metres from p to the nearest carriageway edge (negative: on the road)."""
    return min(LG.dist_to_polyline(p, [q[:2] for q in e.pts]) - e.h for e in ns["P"].city.edges)


def load_fresh(names):
    """New copies of tripo_prepped.blend objects (Beşiktaş already placed and rotated its own)."""
    with bpy.data.libraries.load(os.path.join(LB.HERE, "tripo_prepped.blend"), link=False) as (src, dst):
        dst.objects = ["TRIPO_" + n for n in names]
    out = {}
    for n, ob in zip(names, dst.objects):
        ob.data.materials.clear()
        ob.data.materials.append(kit_lib.MAT["M_kit"])
        out[n] = ob
    return out


# ---------------------------------------------------------------- Galata Tower
def tower():
    path = os.path.join(HERE, "tower", "galata_tower.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = ["galata_near", "galata_far", "COL_galata"]
    near, far, col = dst.objects
    (x, y), yaw = LB.spot("galata_kulesi", (*K.TOWER, 180.0))
    z = PL.Planner.ground_z(sq_block(K.TOWER), K.TOWER) - 0.05
    for ob in (near, far):
        ob.data.materials.clear()
        ob.data.materials.append(kit_lib.MAT["M_kit"])
    zt = max(v.co.z for v in near.data.vertices)
    LB.place(near, "galata_kulesi", (x, y, z), yaw, [(0, 0, zt * 0.75), (0, 0, zt * 0.55), (0, 0, zt * 0.35)])
    LB.AT["galata_kulesi"] = (x, y, z)
    ca, sa = math.cos(yaw), math.sin(yaw)
    for poly, z0, z1 in json.loads(col["prisms"]):
        ns["lmc"].append(([(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in poly], z + z0, z + z1))
    # the far stand-in goes into skyline_mid.glb (skyline/build_skyline_besiktas.py): the fog-free mid layer, so the
    # tower still reads from the link and Beşiktaş past the 300 m fog end
    bpy.data.objects.remove(far, do_unlink=True)
    bpy.data.objects.remove(col, do_unlink=True)


# ---------------------------------------------------------------- coast fascia
def coast_fascia():
    """The quay wall (bespoke.build_quay) stops at kerb height; where the land at the water's edge is higher (the
    bridge deck, the quay streets) the stone face goes on up to it, so no slit opens under the land's edge."""
    g = G(ao=True)
    C = K.COAST_TAIL
    n_ = 0
    for p, q in zip(C, C[1:]):
        zp, zq = ground(p), ground(q)
        if max(zp, zq) < CH + 0.04:
            continue
        d = LG.norm((q[0] - p[0], q[1] - p[1]))
        n = (-d[1], d[0])          # the sea is on the left of the Beşiktaş coast's travel
        g.face([(p[0], p[1], CH - 0.05), (q[0], q[1], CH - 0.05), (q[0], q[1], zq), (p[0], p[1], zp)], "stone",
               (n[0], n[1], 0), (-2, 5), 0.9)
        n_ += 1
    ns["add_obj"]("lm_karakoy_fascia", g)
    return n_


# ---------------------------------------------------------------- Galata Bridge
def deck_z(s, lat=0.0):
    return ground(K.br(s, lat))


def arcade_bay(g, s0, s1, side, z_top, lit):
    """One bay of the lower-level restaurant arcade on the deck's side wall: lit glazing between piers, an awning,
    the waterside walkway, the upper deck's cornice."""
    sea = (K.BR_P[0] * side, K.BR_P[1] * side)
    lat = side * (K._BRO + 0.03)
    at = lambda s, l, zz: (*K.br(s, lat + side * l), zz)
    z0, z1 = L.WATER_Z + 0.55, z_top - 1.25
    if z1 - z0 < 1.6:
        return
    m0, m1 = s0 + 0.45, s1 - 0.45
    g.face([at(m0, 0, z0), at(m1, 0, z0), at(m1, 0, z1), at(m0, 0, z1)] if side < 0 else
           [at(m1, 0, z0), at(m0, 0, z0), at(m0, 0, z1), at(m1, 0, z1)], "glassLit" if lit else "glass",
           (sea[0], sea[1], 0), (z0, z1), 1.0)
    for sp in (s0, s1):    # piers
        c = K.br(sp, side * (K._BRO + 0.25))
        obox(g, c, K.BR_D, 0.4, 0.25, L.WATER_Z - 0.3, z_top - 0.4, "stone_light", 1.0, (-2, 5))
    # awning over the glazing, sloping out
    a0, a1 = at(s0, 0.05, z1 + 0.35), at(s1, 0.05, z1 + 0.35)
    b0, b1 = at(s0, 1.7, z1 - 0.25), at(s1, 1.7, z1 - 0.25)
    g.face([a0, a1, b1, b0] if side > 0 else [a1, a0, b0, b1], "red" if lit else "awn_white", None, (0, 1), 1.0)
    g.face([b0, b1, a1, a0] if side > 0 else [b1, b0, a0, a1], "red" if lit else "awn_white", None, (0, 1), 0.7)
    # walkway on the water + its edge
    c = K.br((s0 + s1) / 2, side * (K._BRO + 1.4))
    obox(g, c, K.BR_D, (s1 - s0) / 2, 1.4, L.WATER_Z - 0.4, L.WATER_Z + 0.5, "stone", 0.95, (-2, 5))
    # upper deck cornice (stops just under the land's edge)
    c = K.br((s0 + s1) / 2, side * (K._BRO + 0.35))
    obox(g, c, K.BR_D, (s1 - s0) / 2, 0.45, z_top - 0.55, z_top - 0.03, "stone_light", 1.05, (-2, 5))


def bridge():
    P = ns["P"]
    g = G(ao=True)
    zr = (-2, 9)
    Ls = K.BR_LEN
    # restaurant arcade under both sides of the deck
    for side in (-1, 1):
        s = 18.0
        k = 0
        while s < Ls - 2:
            arcade_bay(g, s, s + 6.5, side, deck_z(s + 3.25, side * (K._BRO - 0.3)), k % 3 != 1)
            s += 6.5
            k += 1
    # tram median: two tracks, catenary poles + wires, fences along both edges (solid)
    try:
        med = sq_block(K.br(Ls * 0.5, 0.0))
        mz = lambda s, l=0.0: PL.Planner.ground_z(med, K.br(s, l))
    except StopIteration:
        print("bridge median: no square block, ground used")
        mz = lambda s, l=0.0: ground(K.br(s, l)) + CH
    S1 = Ls + 262.0                               # the tracks go on along the scenery deck, to the Eminönü shore
    vz = deck_z(Ls, 0.0) - 0.08

    def tz(s, l=0.0):
        return mz(s, l) if s <= Ls - 6 else vz + 0.02
    for l in (-2.32, -0.88, 0.88, 2.32):
        s = 3.0
        while s < S1:
            s2 = min(S1, s + 8.0)
            a, b = K.br(s, l), K.br(s2, l)
            g.beam((a[0], a[1], tz(s, l) + 0.04), (b[0], b[1], tz(s2, l) + 0.04), 0.08, 0.1, "steel", zr)
            s = s2
    s = 10.0
    wires = []
    while s < S1:
        c = K.br(s, 0.0)
        zz = tz(s)
        if s <= Ls - 6 and street_clear(c) < 0.5:
            s += 26.0
            continue
        g.cyl(c[0], c[1], zz, zz + 7.2, 0.13, 8, "metal", smooth_=False)
        a, b = K.br(s, -3.0), K.br(s, 3.0)
        g.beam((a[0], a[1], zz + 6.6), (b[0], b[1], zz + 6.6), 0.08, 0.08, "metal", zr)
        if s <= Ls - 6:
            LB.col_circle(c, 0.2, zz - 1.0, zz + 7.2, 8)
        wires.append((s, zz))
        s += 26.0
    for (s0, z0), (s1, z1) in zip(wires, wires[1:]):
        for l in (-1.6, 1.6):
            a, b = K.br(s0, l), K.br(s1, l)
            g.beam((a[0], a[1], z0 + 6.25), (b[0], b[1], z1 + 6.25), 0.03, 0.03, "black", zr)
    for side in (-1, 1):
        l = side * 3.35
        s = 6.0
        while s < Ls - 8:
            s2 = min(Ls - 8, s + 6.0)
            a, b = K.br(s, l), K.br(s2, l)
            if min(street_clear(a), street_clear(b), street_clear(K.br((s + s2) / 2, l))) < 0.35:
                s = s2
                continue
            za, zb = mz(s, l), mz(s2, l)
            g.cyl(a[0], a[1], za, za + 1.0, 0.05, 6, "teal_dark", smooth_=False)
            for hh in (0.5, 1.0):
                g.beam((a[0], a[1], za + hh), (b[0], b[1], zb + hh), 0.06, 0.06, "teal_dark", zr)
            c = K.br((s + s2) / 2, l)
            col_box(c, K.BR_D, (s2 - s) / 2, 0.15, min(za, zb) - 0.5, max(za, zb) + 1.05)
            s = s2
    # lamp posts along both railings
    for side in (-1, 1):
        for s in range(20, int(Ls) - 5, 22):
            c = K.br(s + (11 if side > 0 else 0), side * (K._BRO - 0.7))
            if street_clear(c) < 0.5:
                continue
            zz = ground(c)
            g.cyl(c[0], c[1], zz, zz + 6.5, 0.1, 8, "black", smooth_=False)
            a = K.br(s + (11 if side > 0 else 0), side * (K._BRO - 1.9))
            g.beam((c[0], c[1], zz + 6.4), (a[0], a[1], zz + 6.4), 0.07, 0.07, "black", zr)
            g.sphere((a[0], a[1], zz + 6.2), 0.3, 8, 4, "lamp")
            LB.col_circle(c, 0.18, zz - 1.0, zz + 6.5, 8)
    ns["add_obj"]("lm_galata_koprusu", g)
    m = K.br(Ls * 0.5, 0.0)
    LB.AT["galata_koprusu"] = (m[0], m[1], mz(Ls * 0.5))
    eminonu_end(vz, S1)


def eminonu_end(vz, S1):
    """The drivable bridge ends at the U-turn: jersey barriers round the tip, the closure sign facing the cars; the
    deck carries on to Eminönü as scenery (no colliders past the railing: nothing out there is reachable)."""
    g = G(ao=True)
    zr = (-2, 9)
    Ls = K.BR_LEN
    M = K.br(Ls, 0.0)
    fwd, P_ = K.BR_D, K.BR_P
    tip = lambda r, a: (M[0] + r * (P_[0] * math.cos(a) + fwd[0] * math.sin(a)),
                        M[1] + r * (P_[1] * math.cos(a) + fwd[1] * math.sin(a)))
    k = 0
    for deg in range(18, 166, 9):
        a = math.radians(deg)
        c = tip(14.8, a)
        if street_clear(c) < 0.4:
            continue
        t = (-math.sin(a) * P_[0] + math.cos(a) * fwd[0], -math.sin(a) * P_[1] + math.cos(a) * fwd[1])
        zz = ground(c)
        obox(g, c, t, 1.15, 0.33, zz, zz + 0.95, "red" if k % 2 == 0 else "white", 1.0, zr)
        obox(g, c, t, 1.15, 0.18, zz + 0.95, zz + 1.05, "concrete", 1.0, zr)
        col_box(c, t, 1.2, 0.4, zz - 1.0, zz + 1.1)
        k += 1
    # sign: facing back along the bridge (the driver comes along +fwd)
    cs = tip(15.75, math.radians(90))          # between the jersey line and the railing, out of the U-turn
    zz = ground(cs)
    for sg in (-1, 1):
        pc = (cs[0] + P_[0] * sg * 1.6, cs[1] + P_[1] * sg * 1.6)
        g.cyl(pc[0], pc[1], zz, zz + 3.6, 0.06, 6, "metal_light", smooth_=False)
    obox(g, cs, P_, 2.0, 0.05, zz + 1.9, zz + 3.6, "yellow", 1.1, zr)
    face = (-fwd[0], -fwd[1])
    right = (-P_[0], -P_[1], 0)   # reads left -> right for a driver looking along +fwd
    o = (cs[0] + face[0] * 0.08, cs[1] + face[1] * 0.08, zz + 3.15)
    LB.text_faces(g, "EMİNÖNÜ YOLU KAPALI", o, right, (0, 0, 1), 0.36, "black", size_w=3.6)
    o = (cs[0] + face[0] * 0.08, cs[1] + face[1] * 0.08, zz + 2.4)
    LB.text_faces(g, "TRAMVAY ÇALIŞMASI", o, right, (0, 0, 1), 0.3, "red", size_w=3.2)
    col_box(cs, P_, 2.0, 0.2, zz - 0.5, zz + 3.6)
    # the scenery deck: one solid causeway block per 30 m (sides with the lit arcade), rails, lamps
    s = Ls + 2.0
    k = 0
    while s < S1:
        s2 = min(S1, s + 30.0)
        c = K.br((s + s2) / 2, 0.0)
        obox(g, c, fwd, (s2 - s) / 2, K._BRO, L.WATER_Z - 0.6, vz, "concrete", 0.95, zr, skip_bottom=True)
        for side in (-1, 1):
            b = s
            while b < s2 - 1:
                arcade_bay(g, b, min(s2, b + 6.5), side, vz, (k + int(b)) % 3 != 1)
                b += 6.5
            l = side * (K._BRO - 0.3)
            a_, b_ = K.br(s, l), K.br(s2, l)
            for hh in (0.55, 1.05):
                g.beam((a_[0], a_[1], vz + hh), (b_[0], b_[1], vz + hh), 0.07, 0.07, "teal_dark", zr)
            for q in range(0, int(s2 - s), 4):
                p = K.br(s + q, l)
                g.cyl(p[0], p[1], vz, vz + 1.05, 0.05, 6, "teal_dark", smooth_=False)
            p = K.br(s + 15, side * (K._BRO - 0.7))
            g.cyl(p[0], p[1], vz, vz + 6.5, 0.1, 8, "black", smooth_=False)
            g.sphere((p[0], p[1], vz + 6.5), 0.3, 8, 4, "lamp")
        k += 1
        s = s2
    # works on the closed deck: boards, a sand heap, cones
    for i, (s_, l) in enumerate(((Ls + 26, -4.0), (Ls + 31, 5.0), (Ls + 44, 1.0))):
        c = K.br(s_, l)
        LB.lumpy(g, (c[0], c[1], vz), 2.6, 2.0, 1.2, 10, 5, "hill", 0.18, 31 + i, z_floor=vz)
    for j in range(6):
        c = K.br(Ls + 20, -9 + j * 3.6)
        obox(g, c, P_, 0.95, 0.3, vz, vz + 0.95, "red" if j % 2 == 0 else "white", 1.0, zr)
    ns["add_obj"]("lm_eminonu_works", g)


# ---------------------------------------------------------------- iskeles
def ferry_pier(key, pier, T):
    """A pier stem from the quay + landmarks_besiktas.iskele's head, terminal and vapur on it (run on this pier)."""
    g = G(ao=True)
    line = LG.densify(pier, 4)
    top = [(p[0], p[1], CH) for p in BS._strip(line, 6.0, -6.0)]
    bot = [(p[0], p[1], -3.0) for p in BS._strip(line, 6.0, -6.0)]
    g.prism(bot, top, "stone", caps=False, zr=(-3, CH))
    BS.tile_poly(g, top, "paver", rot=math.atan2(pier[1][1] - pier[0][1], pier[1][0] - pier[0][0]))
    ns["add_obj"](f"lm_{key}_pier", g)
    ns["lmc"].append(([(p[0], p[1]) for p in top], -3.0, CH))
    (x0, y0), (x1, y1) = pier
    Lp = math.hypot(x1 - x0, y1 - y0)
    u = ((x1 - x0) / Lp, (y1 - y0) / Lp)
    n = (-u[1], u[0])
    for sg in (-1, 1):   # stem railings (kit rail: a collider per panel in the game)
        s = 3.0
        while s < Lp - 8.5:
            L_ = min(4.0, Lp - 8.5 - s)
            o = (x0 + u[0] * s + n[0] * sg * 5.7, y0 + u[1] * s + n[1] * sg * 5.7)
            put("K_quay_rail_4", (o[0], o[1], CH + 0.12), math.atan2(u[1], u[0]), (L_ / 4.0, 1, 1))
            s += 4.0
    keep = L.FERRY_PIER, dict(ns["lm_world"]), dict(LB.AT)
    L.FERRY_PIER = pier
    try:
        LB.iskele(T)
    finally:
        L.FERRY_PIER = keep[0]
    for old, new in (("iskele", key), ("vapur", key + "_vapur")):
        ob, tg = ns["lm_world"].pop(old)
        ob.name = "lm_" + new
        ns["lm_world"][new] = (ob, tg)
    ns["lm_world"].update({k: v for k, v in keep[1].items() if k in ("iskele", "vapur")})
    LB.AT[key] = LB.AT["iskele"]
    LB.AT["iskele"] = keep[2]["iskele"]
    head = [o for o in bpy.data.objects if o.name.startswith("lm_iskele_head.")]
    for o in head:
        o.name = f"lm_{key}_head"


# ---------------------------------------------------------------- mosques
def nusretiye():
    T = load_fresh(["mosque"])
    ob = T["mosque"]
    k = 0.8
    ob.data.transform(Matrix.Scale(k, 4))
    (mx, my), _ = LB.spot("nusretiye", (-668.0, -594.0, 0.0))
    # front (local -y) to the nearest point of the link road
    q = min((p_[:2] for e in ns["P"].city.edges if {ns["P"].city.names[e.a], ns["P"].city.names[e.b]} & {"LK3", "TP"}
             for p_ in e.pts), key=lambda p_: math.dist(p_, (mx, my)))
    yaw = math.atan2(q[1] - my, q[0] - mx) + math.pi / 2
    z = ground((mx, my))
    lo = [v.co for v in ob.data.vertices if 1.2 < v.co.z < 13.0]
    x0, x1 = min(v.x for v in lo), max(v.x for v in lo)
    y0, y1 = min(v.y for v in lo), max(v.y for v in lo)
    ca, sa = math.cos(yaw), math.sin(yaw)
    lc = ((x0 + x1) / 2, (y0 + y1) / 2)
    c = (mx + lc[0] * ca - lc[1] * sa, my + lc[0] * sa + lc[1] * ca)
    u = (ca, sa)
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    zt = max(v.co.z for v in ob.data.vertices)
    LB.place(ob, "nusretiye", (mx, my, z - 0.75), yaw, [(0, 0, zt * 0.45), (0, 0, zt * 0.7), (0, 0, zt * 0.25)])
    g = G(ao=True)
    obox(g, c, u, hx + 3.0, hy + 3.0, z - 0.6, z + 0.3, "stone", 0.95)
    obox(g, c, u, hx + 2.0, hy + 2.0, z + 0.3, z + 0.6, "stone_light", 1.05)
    ns["add_obj"]("lm_nusretiye_platform", g)
    col_box(c, u, hx + 3.0, hy + 3.0, z - 1.0, z + 0.6)
    col_box(c, u, hx, hy, z - 1.0, z + 16.0)
    LB.AT["nusretiye"] = (mx, my, z)


def kilic_ali_pasa():
    (x, y), yaw = LB.spot("kilic_ali_pasa", (*K.uv(275, 86), 221.0))
    k = 0.65
    z = ground((x, y))
    ob = ns["add_obj"]("lm_kilic_ali_pasa", BS.build_mosque(), loc=(x, y, z), rot=yaw)
    ob.scale = (k, k, k)
    ca, sa = math.cos(yaw), math.sin(yaw)
    W = lambda tx, ty: (x + (tx * ca - ty * sa) * k, y + (tx * sa + ty * ca) * k)
    for x0, y0, x1, y1, z1 in [(-11, -11.3, 11, 11, 30), (-14.5, -14.5, -11.3, -11.3, 46), (11.3, -14.5, 14.5, -11.3, 46)]:
        ns["lmc"].append(([W(x0, y0), W(x1, y0), W(x1, y1), W(x0, y1)], z - 1.0, z + z1 * k))
    ns["lm_world"]["kilic_ali_pasa"] = (ob, [(*W(tx, ty), z + tz * k) for tx, ty, tz in
                                             [(0, 0, 21), (-12.9, -12.9, 45), (12.9, -12.9, 45)]])
    g = G(ao=True)
    obox(g, (x, y), (ca, sa), 15.5 * k, 15.5 * k, z - 0.8, z + 0.05, "stone", 0.95)
    ns["add_obj"]("lm_kilic_ali_pasa_platform", g)
    LB.AT["kilic_ali_pasa"] = (x, y, z)


# ---------------------------------------------------------------- Tophane
def tophane():
    """The Tophane fountain (a square marble kiosk, niches on every face, deep eaves, a lead dome) and the small
    clock tower by it."""
    g = G(ao=True)
    zr = (-1, 9)
    (x, y), yaw = LB.spot("tophane_cesmesi", (-748.0, -600.0, 30.0))
    z = ground((x, y))
    u = (math.cos(yaw), math.sin(yaw))
    n = (-u[1], u[0])
    obox(g, (x, y), u, 3.9, 3.9, z - 0.5, z + 0.35, "stone", 0.95, zr)                 # plinth
    obox(g, (x, y), u, 3.4, 3.4, z + 0.35, z + 4.3, "white", 1.0, zr)                  # marble body
    for k_ in range(4):        # three niches per face: shallow recessed panels with a darker arch head + grille
        d = [u, n, (-u[0], -u[1]), (-n[0], -n[1])][k_]
        t = (-d[1], d[0])
        for j in (-1, 0, 1):
            c = (x + d[0] * 3.42 + t[0] * j * 2.05, y + d[1] * 3.42 + t[1] * j * 2.05)
            w = 0.8 if j else 0.95
            a = (c[0] - t[0] * w, c[1] - t[1] * w)
            b = (c[0] + t[0] * w, c[1] + t[1] * w)
            g.face([(a[0], a[1], z + 0.9), (b[0], b[1], z + 0.9), (b[0], b[1], z + 3.4), (a[0], a[1], z + 3.4)],
                   "metal" if j == 0 else "stone_light", (d[0], d[1], 0), zr, 0.8)
            g.face([(a[0], a[1], z + 3.4), (b[0], b[1], z + 3.4), (c[0], c[1], z + 3.95)], "stone", (d[0], d[1], 0),
                   zr, 0.85)
    obox(g, (x, y), u, 4.6, 4.6, z + 4.3, z + 4.65, "wood_dark", 0.8, zr, skip_bottom=False)   # deep eaves
    obox(g, (x, y), u, 4.7, 4.7, z + 4.65, z + 4.8, "steel", 1.0, zr)
    g.cyl(x, y, z + 4.8, z + 5.3, 2.2, 16, "steel")
    g.sphere((x, y, z + 5.3), 2.2, 16, 6, "steel", sz=0.75)
    g.cyl(x, y, z + 6.9, z + 7.7, 0.08, 6, "metal_light")
    LB.col_box((x, y), u, 3.9, 3.9, z - 1.0, z + 5.5)
    # clock tower: square stone shaft, clock faces, a lead cap
    (cx, cy), cyaw = LB.spot("tophane_saat", (-700.0, -612.0, 0.0))
    if street_clear((cx, cy)) > SW + 2.5:
        cz = ground((cx, cy))
        cu = (math.cos(cyaw), math.sin(cyaw))
        cn = (-cu[1], cu[0])
        obox(g, (cx, cy), cu, 2.0, 2.0, cz - 0.5, cz + 1.0, "stone", 0.95, zr)
        obox(g, (cx, cy), cu, 1.6, 1.6, cz + 1.0, cz + 11.0, "stone_light", 1.0, zr)
        obox(g, (cx, cy), cu, 1.85, 1.85, cz + 11.0, cz + 11.4, "stone", 1.0, zr)
        for d in (cu, cn, (-cu[0], -cu[1]), (-cn[0], -cn[1])):
            c = (cx + d[0] * 1.62, cy + d[1] * 1.62)
            t = (-d[1], d[0])
            a, b = (c[0] - t[0] * 0.8, c[1] - t[1] * 0.8), (c[0] + t[0] * 0.8, c[1] + t[1] * 0.8)
            g.face([(a[0], a[1], cz + 8.6), (b[0], b[1], cz + 8.6), (b[0], b[1], cz + 10.2), (a[0], a[1], cz + 10.2)],
                   "white", (d[0], d[1], 0), zr, 1.1)
            h = (c[0] + d[0] * 0.02, c[1] + d[1] * 0.02)
            g.beam((h[0], h[1], cz + 9.4), (h[0], h[1], cz + 10.0), 0.08, 0.03, "black", zr)
            g.beam((h[0], h[1], cz + 9.4), (h[0] + t[0] * 0.45, h[1] + t[1] * 0.45, cz + 9.4), 0.08, 0.03, "black", zr)
        g.cyl(cx, cy, cz + 11.4, cz + 12.6, 1.4, 8, "steel", r1=0.15)
        LB.col_box((cx, cy), cu, 2.0, 2.0, cz - 1.0, cz + 12.0)
    ns["add_obj"]("lm_tophane", g)
    LB.AT["tophane_cesmesi"] = (x, y, z)
    ns["lm_world"]["tophane_cesmesi"] = (bpy.data.objects["lm_tophane"], [(x, y, z + 5.5), (x, y, z + 3.0)])


# ---------------------------------------------------------------- Galataport
def galataport():
    """Long low cruise terminal pavilions (glass between stone fins, a roof terrace) and the promenade by the water:
    trees, benches, lamps (kit pieces)."""
    g = G(ao=True)
    zr = (-1, 10)
    U, V = K._U, K._V
    zgp = None
    for u0, u1 in ((48, 112), (126, 190), (204, 262)):
        c = K.uv((u0 + u1) / 2, -18.0)
        z = min(ground(K.uv(uu, vv)) for uu in (u0, u1) for vv in (-11, -25))
        zgp = z if zgp is None else zgp
        hx, hy = (u1 - u0) / 2, 7.0
        obox(g, c, U, hx, hy, z - 0.6, z + 0.25, "stone", 0.95, zr)
        obox(g, c, U, hx - 0.3, hy - 0.3, z + 0.25, z + 4.2, "glassLit", 1.0, zr)
        obox(g, c, U, hx - 0.1, hy - 0.1, z + 4.2, z + 4.7, "concrete", 1.05, zr)
        obox(g, c, U, hx - 0.3, hy - 0.3, z + 4.7, z + 8.0, "glass", 1.0, zr)
        obox(g, c, U, hx + 0.6, hy + 0.6, z + 8.0, z + 8.5, "white", 1.1, zr)
        for f in range(int(u0) + 2, int(u1) - 1, 4):     # stone fins on both long sides
            for sv in (-1, 1):
                p = K.uv(f, -18.0 + sv * (hy - 0.05))
                obox(g, p, U, 0.25, 0.35, z + 0.25, z + 8.0, "stone_light", 1.0, zr)
        for f in (u0 + 6, (u0 + u1) / 2, u1 - 6):          # roof terrace planters
            p = K.uv(f, -18.0)
            obox(g, p, U, 2.0, 1.0, z + 8.5, z + 9.1, "concrete", 1.0, zr)
            put("K_tree", (p[0], p[1], z + 9.1), rng.uniform(0, 6.28), (0.7, 0.7, 0.7))
        LB.col_box(c, U, hx, hy, z - 1.0, z + 8.6)
    ns["add_obj"]("lm_galataport", g)
    # promenade dressing between the terminal and the railing
    for f in range(46, 296, 9):
        p = K.uv(f, -31.5)
        if LG.in_water(p) or street_clear(p) < SW + 1:
            continue
        z = ground(p)
        if f % 27 == 1:
            put("K_lamp_street", (p[0], p[1], z), 0.0)
        elif f % 18 == 10:
            put("K_bench", (p[0], p[1], z), math.atan2(-V[0], V[1]))   # front (-y) to the sea
        else:
            kk = rng.uniform(0.9, 1.2)
            put("K_tree", (p[0], p[1], z), rng.uniform(0, 6.28), (kk, kk, kk))
    c = K.uv(155, -18.0)
    LB.AT["galataport"] = (c[0], c[1], zgp)
    ns["lm_world"]["galataport"] = (bpy.data.objects["lm_galataport"], [(c[0], c[1], zgp + 6), (c[0], c[1], zgp + 3)])


# ---------------------------------------------------------------- stairs
def stairs(key, a, b, half_w):
    """A stepped street up the hill between two streets: the flight runs from the back of one sidewalk to the back of
    the other (searched along the line), steps <= 0.17 m, parapets both sides, bollards at both ends (no cars)."""
    g = G(ao=True)
    zr = (-1, 30)
    Lab = math.dist(a, b)
    u = ((b[0] - a[0]) / Lab, (b[1] - a[1]) / Lab)
    n = (-u[1], u[0])
    at = lambda f, l=0.0: (a[0] + u[0] * f + n[0] * l, a[1] + u[1] * f + n[1] * l)
    clear = lambda f: street_clear(at(f)) > SW + 0.3
    f0 = 0.0
    while not clear(f0) and f0 < Lab / 2:      # foot: the back of the first sidewalk
        f0 += 0.5
    while f0 > -20 and clear(f0 - 0.5):
        f0 -= 0.5
    f1 = Lab                                   # top: the authored end, on to the next sidewalk if it is close
    while f1 < Lab + 15 and clear(f1 + 0.5) and street_clear(at(f1 + 0.5)) < street_clear(at(f1)):
        f1 += 0.5
    z0, z1 = ground(at(f0 - 0.5)), ground(at(f1 + 0.5))
    if z1 < z0:                                # always build bottom -> top
        a, u, n = at(f1), (-u[0], -u[1]), (-n[0], -n[1])
        f0, f1, z0, z1 = 0.0, f1 - f0, z1, z0
        at = lambda f, l=0.0: (a[0] + u[0] * f + n[0] * l, a[1] + u[1] * f + n[1] * l)
    run = f1 - f0
    nst = max(1, math.ceil((z1 - z0) / 0.17))
    dz, ds = (z1 - z0) / nst, run / nst
    over = 0.0
    prev = z0
    tops = []
    for i in range(nst):
        s0, s1 = f0 + i * ds, f0 + (i + 1) * ds
        c = at((s0 + s1) / 2)
        # never under the land (it would poke through the treads), never down
        hi = max(ground(at(f, l)) for f in (s0, s1) for l in (-half_w, 0, half_w))
        top = max(prev, z0 + (i + 1) * dz, hi + 0.05)
        over = max(over, top - prev)
        prev = top
        tops.append((s0, s1, top))
        zl = min(ground(at(s0, l)) for l in (-half_w, half_w)) - 0.6
        obox(g, c, u, ds / 2 + 0.01, half_w, min(zl, top - 0.3), top, "stone_light" if i % 2 else "stone", 1.0, zr)
        ns["lmc"].append((rect(c, u, ds / 2, half_w), top - 1.5, top))
    # parapets + their colliders, lamps
    for sg in (-1, 1):
        k = 0
        s = f0
        while s < f1 - 0.1:
            s2 = min(f1, s + 4.0)
            c = at((s + s2) / 2, sg * (half_w + 0.2))
            zt = max([t for a_, b_, t in tops if b_ > s and a_ < s2] or [z1]) + 0.9
            zb = min(ground(at(s, sg * (half_w + 0.2))), ground(at(s2, sg * (half_w + 0.2)))) - 0.4
            obox(g, c, u, (s2 - s) / 2 + 0.05, 0.2, zb, zt, "stone", 0.9, zr)
            ns["lmc"].append((rect(c, u, (s2 - s) / 2, 0.2), zb - 0.5, zt))
            if k % 4 == 2:
                p = at((s + s2) / 2, sg * (half_w - 0.4))
                zz = next((t for a_, b_, t in tops if a_ <= (s + s2) / 2 <= b_), z1)
                g.cyl(p[0], p[1], zz, zz + 3.6, 0.07, 6, "black", smooth_=False)
                g.sphere((p[0], p[1], zz + 3.75), 0.22, 8, 4, "lamp")
            k += 1
            s = s2
    for f, zz in ((f0 - 0.6, z0), (f1 + 0.6, z1)):      # bollards: 1.3 m gaps, people pass, cars do not
        for l in [x * 1.45 for x in range(-int(half_w / 1.45), int(half_w / 1.45) + 1)]:
            p = at(f, l)
            g.cyl(p[0], p[1], zz - 0.2, zz + 0.95, 0.14, 8, "black", smooth_=False)
            LB.col_circle(p, 0.16, zz - 1.0, zz + 0.95, 8)
    ns["add_obj"]("lm_" + key, g)
    m = at((f0 + f1) / 2)
    LB.AT[key] = (m[0], m[1], (z0 + z1) / 2)
    print(f"STAIRS {key}: {run:.0f} m, {z0:.1f} -> {z1:.1f} m, {nst} steps of {ds:.2f} m "
          f"(highest riser {over:.2f} m)")


# ---------------------------------------------------------------- Fındıklı / Kabataş
def link_side(t, a="LK2", b="LK3"):
    """(sign of the sea side as a lat for a -> b, edge)."""
    P = ns["P"]
    import dress_besiktas as DB
    q, tn, nl, e = DB.edge_pt(P, a, b, t)
    sea = 1 if LG.in_water((q[0] + nl[0] * 90, q[1] + nl[1] * 90)) else -1
    return sea, DB


def msgsu():
    """The long neoclassical university front by the water at Fındıklı: three storeys, a central portico."""
    g = G(ao=True)
    zr = (-1, 15)
    sea, DB = link_side(0.5)
    P = ns["P"]
    built = 0
    for t0, t1 in ((0.2, 0.42), (0.42, 0.64)):
        e = P.city.edge("LK2", "LK3")
        off = sea * (e.h + SW + 4.0)
        pa, *_ = DB.edge_pt(P, "LK2", "LK3", t0, off)
        pb, *_ = DB.edge_pt(P, "LK2", "LK3", t1, off)
        u = LG.norm((pb[0] - pa[0], pb[1] - pa[1]))
        n = (-u[1] * sea, u[0] * sea)       # toward the sea
        hx = math.dist(pa[:2], pb[:2]) / 2 - 0.5
        dep = 13.0
        while dep > 7 and any(LG.in_water((pa[0] + n[0] * (dep + 3) + u[0] * x, pa[1] + n[1] * (dep + 3) + u[1] * x))
                              for x in (0, hx, 2 * hx)):
            dep -= 1.0
        c = ((pa[0] + pb[0]) / 2 + n[0] * dep / 2, (pa[1] + pb[1]) / 2 + n[1] * dep / 2)
        z = min(ground(pa[:2]), ground(pb[:2]))
        obox(g, c, u, hx, dep / 2, z - 0.6, z + 1.2, "stone", 0.95, zr)
        obox(g, c, u, hx - 0.2, dep / 2 - 0.2, z + 1.2, z + 12.0, "cream", 1.0, zr)
        obox(g, c, u, hx + 0.3, dep / 2 + 0.3, z + 12.0, z + 12.7, "stone_light", 1.05, zr)
        obox(g, c, u, hx - 0.5, dep / 2 - 0.5, z + 12.7, z + 14.4, "roof_dark", 0.9, zr)
        for side in (-1, 1):            # window rows on both long faces
            fn = (-n[0] * side, -n[1] * side) if side < 0 else n
            for f in [x * 3.2 for x in range(-int(hx / 3.2) + 1, int(hx / 3.2))]:
                for zz in (z + 2.2, z + 5.6, z + 9.0):
                    p = (c[0] + u[0] * f + fn[0] * (dep / 2 - 0.17), c[1] + u[1] * f + fn[1] * (dep / 2 - 0.17))
                    a_, b_ = (p[0] - u[0] * 0.65, p[1] - u[1] * 0.65), (p[0] + u[0] * 0.65, p[1] + u[1] * 0.65)
                    g.face([(a_[0], a_[1], zz), (b_[0], b_[1], zz), (b_[0], b_[1], zz + 2.0), (a_[0], a_[1], zz + 2.0)]
                           if side > 0 else
                           [(b_[0], b_[1], zz), (a_[0], a_[1], zz), (a_[0], a_[1], zz + 2.0), (b_[0], b_[1], zz + 2.0)],
                           "glassLit" if (int(f) + int(zz)) % 5 == 0 else "glass", (fn[0], fn[1], 0), zr, 1.0)
        # portico on the road face
        for f in (-6.0, -2.0, 2.0, 6.0):
            p = (c[0] + u[0] * f - n[0] * (dep / 2 + 1.6), c[1] + u[1] * f - n[1] * (dep / 2 + 1.6))
            g.cyl(p[0], p[1], z + 1.2, z + 10.5, 0.42, 10, "white")
        pc = (c[0] - n[0] * (dep / 2 + 1.3), c[1] - n[1] * (dep / 2 + 1.3))
        obox(g, pc, u, 7.6, 1.8, z + 10.5, z + 11.6, "white", 1.1, zr)
        LB.col_box(c, u, hx, dep / 2, z - 1.0, z + 14.0)
        for f in (-6.0, -2.0, 2.0, 6.0):
            p = (c[0] + u[0] * f - n[0] * (dep / 2 + 1.6), c[1] + u[1] * f - n[1] * (dep / 2 + 1.6))
            LB.col_circle(p, 0.45, z - 1.0, z + 10.5, 8)
        built += 1
    ns["add_obj"]("lm_msgsu", g)


def findikli_park(avoid):
    """Trees, benches and lamps on the open sea side of the link (Fındıklı park, Salıpazarı), clear of the pieces."""
    poly = L.KEEP_OUT[L.K_KEEP_OUT0]
    coast = list(LG.COAST)
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    n_t = 0
    y = min(ys) + 4
    while y < max(ys):
        x = min(xs) + 4 + (y * 0.37) % 6
        while x < max(xs):
            p = (x + rng.uniform(-2, 2), y + rng.uniform(-2, 2))
            if LG.point_in_poly(p, poly) and not LG.in_water(p) and LG.dist_to_polyline(p, coast) > 5.0 and \
                    street_clear(p) > SW + 2.0 and all(math.dist(p, c) > r for c, r in avoid):
                z = ground(p)
                r = rng.random()
                if r < 0.62:
                    kk = rng.uniform(0.95, 1.35)
                    put("K_tree", (p[0], p[1], z), rng.uniform(0, 6.28), (kk, kk, kk * 1.1), d="meydan")
                    n_t += 1
                elif r < 0.7:
                    put("K_bench", (p[0], p[1], z), rng.uniform(0, 6.28), d="meydan")
                elif r < 0.74:
                    put("K_lamp_street", (p[0], p[1], z), 0.0, d="meydan")
            x += 9.0
        y += 9.0
    return n_t


def tram_stop():
    """Kabataş: the tram terminus shelter on the link's sea-side sidewalk (a bus shelter + stop post from the kit)."""
    sea, DB = link_side(0.25, "LK1", "LK2")
    P = ns["P"]
    e = P.city.edge("LK1", "LK2")
    q, tn, nl, _ = DB.edge_pt(P, "LK1", "LK2", 0.25, sea * (e.h + 1.3))
    nrm = (nl[0] * sea, nl[1] * sea)
    x_ax = (nrm[1], -nrm[0])
    yaw = math.atan2(x_ax[1], x_ax[0])
    put("K_bus_shelter", (q[0], q[1], q[2] + CH), yaw, d="meydan")
    sp, *_ = DB.edge_pt(P, "LK1", "LK2", 0.31, sea * (e.h + 0.4))
    put("K_bus_stop", (sp[0], sp[1], sp[2] + CH), yaw + math.pi / 2, d="meydan")


# ---------------------------------------------------------------- names
NAMES = {
    "galata_kulesi": ("Galata Tower", "Galata Kulesi", 12.0),
    "galata_koprusu": ("Galata Bridge", "Galata Köprüsü", 30.0),
    "karakoy_iskele": ("Karaköy Pier", "Karaköy İskelesi", 22.0),
    "kabatas_iskele": ("Kabataş Pier", "Kabataş İskelesi", 22.0),
    "nusretiye": ("Nusretiye Mosque", "Nusretiye Camii", 16.0),
    "kilic_ali_pasa": ("Kılıç Ali Paşa Mosque", "Kılıç Ali Paşa Camii", 12.0),
    "tophane_cesmesi": ("Tophane Fountain", "Tophane Çeşmesi", 5.0),
    "galataport": ("Galataport", "Galataport", 60.0),
    "yuksek_kaldirim": ("Yüksek Kaldırım Stairs", "Yüksek Kaldırım", 10.0),
    "kamondo": ("Kamondo Stairs", "Kamondo Merdivenleri", 8.0),
}


def dress(globs):
    global ns
    ns = globs
    LB.LANDMARK_NAMES.update(NAMES)
    tower()
    nf = coast_fascia()
    bridge()
    for key, pier in (("karakoy_iskele", K.KARAKOY_PIER), ("kabatas_iskele", K.KABATAS_PIER)):
        ferry_pier(key, pier, load_fresh(["iskele"]))
    nusretiye()
    kilic_ali_pasa()
    tophane()
    galataport()
    for key in ("yuksek_kaldirim", "kamondo"):
        a, b = L.SPOTS[key]
        stairs(key, a, b, 3.2 if key == "yuksek_kaldirim" else 2.4)
    msgsu()
    avoid = [(LB.AT["nusretiye"][:2], 26.0), (LB.AT["tophane_cesmesi"][:2], 9.0), (L.SPOTS["tophane_saat"][:2], 6.0),
             (K.KABATAS_PIER[0], 14.0)]
    nt = findikli_park(avoid)
    tram_stop()
    print("KARAKOY_LANDMARKS_OK fascia", nf, "park trees", nt)
