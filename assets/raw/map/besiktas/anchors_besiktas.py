# Designer anchors for Beşiktaş (contract: src/world/tiles/anchorTypes.ts, writer tools/map/export_tiles.py),
# placed by hand here and built into the collection ANCHORS by landmarks_besiktas.dress() -> apply().
# Positions are given on the street graph where that is what they mean (street a -> b at fraction t, lat metres left
# of travel; lat "kerb" / "walk" = just inside the kerb / middle of the sidewalk on that side), else as Blender x, y.
# z always comes from the ground under the point (roads, sidewalks, land, the pier head, the stadium apron).
# Heading = the empty's +Y; given as a direction (dx, dy) or "street" (along a -> b) / "back" (b -> a).
import math

import bpy
from mathutils import Vector

import plan as PL
import dress_besiktas as DB

L = PL.L
SW = PL.SW

# ---------------------------------------------------------------- data
# crowd: kind, density, the walkable outline (street corridor t0..t1 incl. both sidewalks, or a named planner
# area), IDLE spots, SEATs (benches / stools taken from the dressing inside the outline)
CROWDS = [
    dict(id="A_crowd_carsi", kind="carsi", density=3.0, street=("K1", "K2", 0.12, 0.88),   # Köyiçi Cd
         idle=[("K1", "K2", 0.2, "walk"), ("K1", "K2", 0.35, "-walk"), ("K1", "K2", 0.5, "walk"),
               ("K1", "K2", 0.62, "-walk"), ("K1", "K2", 0.75, "walk"), ("K1", "K2", 0.85, "-walk")]),
    dict(id="A_crowd_balikpazari", kind="carsi", density=2.5, street=("O2", "K1", 0.1, 0.9),   # Şehit Asım Cd
         idle=[("O2", "K1", 0.2, "kerb"), ("O2", "K1", 0.35, "-kerb"), ("O2", "K1", 0.5, "kerb"),
               ("O2", "K1", 0.65, "-kerb"), ("O2", "K1", 0.8, "kerb")]),
    dict(id="A_crowd_kartal", kind="meydan", density=2.5, area="kartal_plaza", n_idle=6, seats=("K_bench",)),
    dict(id="A_crowd_iskele", kind="iskele", density=3.0, area="pier", n_idle=7, seats=("K_bench",)),
    dict(id="A_crowd_durak", kind="durak", density=2.0, stop=("B1", "B2", 0.3), n_idle=4),
    dict(id="A_crowd_stadium", kind="stadium", density=1.0, area="stadium_apron", n_idle=5),
]
# cutscene: radius, template, the anchor point + heading, CAM (point, height) + LOOK (point, height), MARKs
# Dec 20 2026 staging pass: cams and marks given as plain (x, y) points and heading vectors were re-staged in the game
# (figures out of the fountain / stall / road, the water in the pier shot) and copied back here from the tile JSON.
CUTSCENES = [
    dict(id="A_cut_iskele", template="iskele_arrival", radius=8.0, p=("pier", -6.0, 0.0), heading="pier_out",
         cam=((93.5, -102.0), 1.7), look=((80.0, -106.5), 1.85),
         marks=[("passenger", (85.8, -105.4), "pier_in"), ("courier", (84.0, -104.6), "pier_out")]),
    # in front of the fountain, not in it (the eagle's rock and pool have no collider)
    dict(id="A_cut_kartal", template="meydan_meet", radius=8.0, p=("kartal_plaza_near", 0, 0), heading="to_kartal",
         cam=((51.5, 1.0), 1.75), look=((40.0, 4.2), 2.45),
         marks=[("courier", (43.4, 4.9), (0.565, -0.825)), ("friend", (43.6, 3.1), (0.598, 0.801))]),
    dict(id="A_cut_balikpazari", template="pazarlik", radius=8.0, p=("O2", "K1", 0.5, "kerb"), heading="street",
         cam=((16.8, 105.6), 1.5), look=((11.4, 110.4), 1.0),
         marks=[("fishmonger", (11.0, 108.4), (0.919, -0.395)), ("customer", ("O2", "K1", 0.5, "kerb"), "to_shop")]),
    # Dec 21 2026: the map has no stepped street, so the neighbour stands by an Akaretler house's door steps (P_30's
    # door) and the courier off to the side, not filling the frame from behind
    dict(id="A_cut_akaretler", template="merdiven", radius=8.0, p=("C4", "SS2", 0.5, 0.0), heading="street",
         cam=((-58.6, 44.2), 1.5), look=((-63.4, 39.2), 0.85),
         marks=[("courier", (-64.1, 40.9), (0.296, -0.955)), ("neighbour", (-64.4, 39.3), (0.239, 0.971))]),
    # Dec 21 2026: down on the shore promenade by the monument (the old spot up Barbaros, a closed-in side street,
    # had no Bosphorus in view); p is on the coast road where the car stops. The couple's offsets (stories.ts teklif,
    # moments.ts barbaros_selfie) are measured from the courier mark: keep its heading
    dict(id="A_cut_barbaros_view", template="manzara", radius=8.0, p=(160.0, 52.0), heading=(-0.682, -0.732),
         cam=((169.3, 7.9), 1.6), look=((166.6, -1.3), 0.9),
         marks=[("courier", (164.5, 2.5), (-0.682, -0.732))]),
]
# signature: name_en / name_tr / radius; point (x, y) or a named one
SIGNATURES = [
    dict(id="A_sig_kartal", name_en="The Eagle of Beşiktaş", name_tr="Kartal Heykeli", radius=18.0, p="kartal"),
    dict(id="A_sig_carsi", name_en="Beşiktaş Bazaar", name_tr="Beşiktaş Çarşısı", radius=45.0, p=(50.0, 92.0)),
    dict(id="A_sig_iskele", name_en="Beşiktaş Pier", name_tr="Beşiktaş İskelesi", radius=30.0, p="iskele"),
    dict(id="A_sig_stadium", name_en="The Stadium", name_tr="Stadyum", radius=80.0, p=DB.STADIUM_C),
    dict(id="A_sig_barbaros", name_en="Barbaros Monument", name_tr="Barbaros Anıtı", radius=14.0, p="statue"),
    dict(id="A_sig_dolmabahce", name_en="Dolmabahçe Palace", name_tr="Dolmabahçe Sarayı", radius=110.0,
         p=(-130.0, -120.0)),
    dict(id="A_sig_dolmabahce_camii", name_en="Dolmabahçe Mosque", name_tr="Dolmabahçe Camii", radius=25.0,
         p=tuple(L.SPOTS["mosque"][:2])),
    dict(id="A_sig_saat_kulesi", name_en="Dolmabahçe Clock Tower", name_tr="Dolmabahçe Saat Kulesi", radius=12.0,
         p=tuple(L.SPOTS["saat_kulesi"][:2])),
    dict(id="A_sig_sinanpasa", name_en="Sinan Pasha Mosque", name_tr="Sinanpaşa Camii", radius=22.0, p="mosque"),
    dict(id="A_sig_akaretler", name_en="Akaretler Row Houses", name_tr="Akaretler Sıraevleri", radius=40.0,
         p=(-60.0, 40.0)),
    dict(id="A_sig_yildiz", name_en="Yıldız Park", name_tr="Yıldız Parkı", radius=60.0, p="yildiz_gate"),
    dict(id="A_sig_uskudar", name_en="View of Üsküdar", name_tr="Üsküdar Manzarası", radius=25.0, p=(150.0, -10.0),
         heading=(0.55, -0.83)),
]
# regular customers: slot, role, the place they live / work at (PLACES index in layout_besiktas.py)
REGULARS = [
    dict(slot="regular_1", role="home", place=15),   # Lale Apt., Maçka-side slope
    dict(slot="regular_2", role="home", place=17),   # Martı Apt., on the quay (kapıcı)
    dict(slot="regular_3", role="home", place=23),   # Abbasağa Apt., the hill (balcony basket)
    dict(slot="regular_4", role="shop", place=4),    # Köyiçi Fırını, the çarşı
    dict(slot="regular_5", role="shop", place=2),    # Dayı Lahmacun, tucked in the Akaretler stair alley
]


# ---------------------------------------------------------------- resolve
ns = None
extra = None
GROUND = ("city_road", "city_sidewalk", "city_land", "city_courtyards", "lm_iskele_head", "city_piers",
          "lm_stadium_apron", "lm_barbaros_plinth")


def gz(x, y):
    best = None
    for n in GROUND:
        o = bpy.data.objects.get(n)
        if not o:
            continue
        hit, loc, *_ = o.ray_cast(Vector((x, y, 300)), Vector((0, 0, -1)))
        if hit and (best is None or loc.z > best):
            best = loc.z
    return best if best is not None else ns["P"].land_h((x, y))


def pier():
    (x0, y0), (x1, y1) = L.FERRY_PIER
    Lp = math.hypot(x1 - x0, y1 - y0)
    u = ((x1 - x0) / Lp, (y1 - y0) / Lp)
    return (x0, y0), u, (-u[1], u[0]), Lp


def street_lat(a, b, lat):
    e = ns["P"].city.edge(a, b)
    if isinstance(lat, str):
        sg = -1 if lat.startswith("-") else 1
        k = lat.lstrip("-")
        off = {"kerb": e.h + 0.4, "walk": e.h + SW * 0.55, "behind": e.h + 2.1}[k]
        return sg * off
    return lat


def point(spec):
    """(x, y) of a position spec."""
    P = ns["P"]
    if isinstance(spec, str):
        spec = (spec, 0, 0)
    if len(spec) == 2 and all(isinstance(v, (int, float)) for v in spec):
        return tuple(spec)
    if len(spec) == 4:
        a, b, t, lat = spec
        p, *_ = DB.edge_pt(P, a, b, t, street_lat(a, b, lat))
        return p[:2]
    name, f, l = spec
    if name == "pier":
        o, u, n, Lp = pier()
        return (o[0] + u[0] * (Lp + f) + n[0] * l, o[1] + u[1] * (Lp + f) + n[1] * l)
    if name == "kartal":
        return tuple(L.SPOTS["kartal"][:2])
    if name == "statue":
        return DB.CLEAR["statue"][0]
    if name == "mosque":
        return DB.LANDMARKS["mosque"][:2]
    if name == "iskele":
        return point(("pier", 1.0, 0.0))
    if name == "yildiz_gate":
        return tuple(extra["yildiz_gate"])
    if name == "kartal_plaza_near":
        poly = P.crowd_spots["kartal_plaza"]["poly"]
        k = L.SPOTS["kartal"][:2]
        q = min(poly, key=lambda v: math.dist(v, k))
        c = (sum(v[0] for v in poly) / len(poly), sum(v[1] for v in poly) / len(poly))
        q = (q[0] + (c[0] - q[0]) * 0.25, q[1] + (c[1] - q[1]) * 0.25)   # a little inside the plaza
        d = PL.norm((k[0] - q[0], k[1] - q[1]))
        return (q[0] + d[0] * f - d[1] * l, q[1] + d[1] * f + d[0] * l)
    if name == "caybahcesi":
        c = P.crowd_spots["caybahcesi"]["centre"]
        return (c[0] + f, c[1] + l)
    if name == "caybahcesi_seat":
        return P.crowd_spots["caybahcesi"]["seats"][f][0]
    raise KeyError(spec)


def heading(h, at=None, spec=None):
    P = ns["P"]
    if isinstance(h, tuple):
        return PL.norm(h)
    if h in ("street", "back", "to_road", "to_shop"):
        a, b, t, lat = spec
        _, tn, nl, _ = DB.edge_pt(P, a, b, t)
        if h == "street":
            return tn
        if h == "back":
            return (-tn[0], -tn[1])
        side = 1 if street_lat(a, b, lat) > 0 else -1
        away = (nl[0] * side, nl[1] * side)
        return (-away[0], -away[1]) if h == "to_road" else away
    if h in ("pier_out", "pier_in"):
        _, u, _, _ = pier()
        return u if h == "pier_out" else (-u[0], -u[1])
    if h in ("to_kartal", "from_kartal"):
        k = L.SPOTS["kartal"][:2]
        d = PL.norm((k[0] - at[0], k[1] - at[1]))
        return d if h == "to_kartal" else (-d[0], -d[1])
    if h == "seat":
        return None
    raise KeyError(h)


def yaw_of(d):
    return math.atan2(-d[0], d[1])   # the empty's +Y along d


def empty(name, xy, h=0.0, d=None, parent=None, props=None, size=1.0):
    o = bpy.data.objects.new(name, None)
    o.empty_display_type = "SINGLE_ARROW" if d else "PLAIN_AXES"
    o.empty_display_size = size
    o.location = (xy[0], xy[1], gz(*xy) + h)
    if d:
        o.rotation_euler = (0, 0, yaw_of(d))
    for k, v in (props or {}).items():
        o[k] = v
    ns["ANCH"].objects.link(o)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


def poly_mesh(name, pts, parent):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(p[0], p[1], gz(*p) + 0.05) for p in pts], [], [list(range(len(pts)))])
    me.validate()
    me.update()
    o = bpy.data.objects.new(name, me)
    o.hide_render = True
    o.display_type = "WIRE"
    ns["ANCH"].objects.link(o)
    o.parent = parent
    o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o


def inside_pts(poly, n, rng):
    G = PL.G
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    out = []
    tries = 0
    while len(out) < n and tries < 4000:
        tries += 1
        q = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
        if G.point_in_poly(q, poly) and G.dist_to_polyline(q, poly + poly[:1]) > 1.0 and \
                all(math.dist(q, o) > 2.5 for o in out):
            out.append(q)
    return out


def street_poly(a, b, t0, t1):
    P = ns["P"]
    e = P.city.edge(a, b)
    w = e.h + SW - 0.2
    left, right = [], []
    for k in range(9):
        t = t0 + (t1 - t0) * k / 8
        left.append(DB.edge_pt(P, a, b, t, w)[0][:2])
        right.append(DB.edge_pt(P, a, b, t, -w)[0][:2])
    return left + right[::-1]


def crowd(c, rng):
    P = ns["P"]
    G = PL.G
    seats = []
    if "street" in c:
        poly = street_poly(*c["street"])
        idle = [point(s) for s in c["idle"]]
    elif "stop" in c:
        a, b, t = c["stop"]
        e = P.city.edge(a, b)
        q, tn, nl, _ = DB.edge_pt(P, a, b, t, -(e.h + 1.3))
        nrm = (-nl[0], -nl[1])                                  # away from the road (east side of Barbaros)
        x_ax = (nrm[1], -nrm[0])
        yaw = math.atan2(x_ax[1], x_ax[0])
        P.put("K_bus_shelter", (q[0], q[1], q[2] + PL.CH), yaw, d="meydan")
        sp, *_ = DB.edge_pt(P, a, b, t + 0.06, -(e.h + 0.4))
        P.put("K_bus_stop", (sp[0], sp[1], sp[2] + PL.CH), yaw + math.pi / 2, d="meydan")
        poly = []
        for tt in (t - 0.06, t + 0.08):
            poly.append(DB.edge_pt(P, a, b, tt, -(e.h + 0.15))[0][:2])
        for tt in (t + 0.08, t - 0.06):
            poly.append(DB.edge_pt(P, a, b, tt, -(e.h + SW - 0.15))[0][:2])
        poly = [poly[0], poly[1], poly[2], poly[3]]
        idle = inside_pts(poly, c["n_idle"], rng)
        face_road = (-nrm[0], -nrm[1])
        for s in (-0.8, 0.8):
            seats.append(((q[0] + nrm[0] * 0.55 + tn[0] * s, q[1] + nrm[1] * 0.55 + tn[1] * s), face_road))
    else:
        area = c["area"]
        if area == "pier":
            o, u, n, Lp = pier()
            at = lambda f, l: (o[0] + u[0] * f + n[0] * l, o[1] + u[1] * f + n[1] * l)
            poly = [at(3.0, -6.2), at(Lp - 4.8, -6.2), at(Lp - 4.8, 6.2), at(3.0, 6.2)]
        elif area == "stadium_apron":
            # the apron arc on the Kadırgalar side (local +y of the rotated stadium oval)
            (cx, cy), (rx, ry), yaw = DB.STADIUM_C, DB.STADIUM_SHELL, math.radians(DB.STADIUM_YAW)
            ca, sa = math.cos(yaw), math.sin(yaw)
            angs = [math.radians(a) for a in range(60, 121, 10)]
            W = lambda a, k: (cx + (rx + k) * math.cos(a) * ca - (ry + k) * math.sin(a) * sa,
                              cy + (rx + k) * math.cos(a) * sa + (ry + k) * math.sin(a) * ca)
            poly = [W(a, 1.5) for a in angs] + [W(a, 6.5) for a in reversed(angs)]
        else:
            poly = [tuple(v) for v in P.crowd_spots[area]["poly"]]
        idle = inside_pts(poly, c["n_idle"], rng)
        names = c.get("seats", ())
        tables = [it[1] for it in P.inst if it[0] == "K_tea_table" and G.point_in_poly(it[1], poly)]
        for it in P.inst:
            if it[0] in names and G.point_in_poly(it[1], poly):
                if it[0] == "K_bench":   # front (-y) is where you look
                    d = (math.sin(it[2]), -math.cos(it[2]))
                else:                    # stools face their table
                    tb = min(tables, key=lambda t: math.dist(t, it[1])) if tables else it[1]
                    d = PL.norm((tb[0] - it[1][0], tb[1] - it[1][1])) if tables else (0.0, 1.0)
                seats.append((it[1][:2], d))
        seats = seats[:12]
        idle = [q for q in idle if all(math.dist(q, s[0]) > 1.5 for s in seats)]
    c_ = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
    o = empty(c["id"], c_, 0.0, None, props=dict(type="crowd", kind=c["kind"], density=float(c["density"])), size=3)
    poly_mesh("POLY_" + c["id"][2:], poly, o)
    for i, q in enumerate(idle):
        empty(f"IDLE_{i + 1}", q, 0.0, None, o)
    for i, (q, d) in enumerate(seats):
        empty(f"SEAT_{i + 1}", q, 0.45, d, o)
    return len(idle), len(seats)


def cutscene(c):
    p = point(c["p"])
    d = heading(c["heading"], p, c["p"] if isinstance(c["p"], tuple) and len(c["p"]) == 4 else None)
    o = empty(c["id"], p, 0.0, d, props=dict(type="cutscene", radius=float(c["radius"]), template=c["template"]), size=2)
    (cs, ch), (ls, lh) = c["cam"], c["look"]
    cp, lp = point(cs), point(ls)
    cam = empty("CAM_" + c["id"][6:], cp, ch, PL.norm((lp[0] - cp[0], lp[1] - cp[1])), o, dict(fov=50.0))
    empty("LOOK_" + c["id"][6:], lp, lh, None, cam)
    counts = {}
    for role, spec, h in c["marks"]:
        q = point(spec)
        if h == "seat":
            seat = ns["P"].crowd_spots["caybahcesi"]["seats"][spec[1]]
            dm = seat[1]
            dm = (math.cos(dm), math.sin(dm))
        else:
            dm = heading(h, q, spec if len(spec) == 4 else None)
        counts[role] = counts.get(role, 0) + 1
        empty(f"MARK_{role}_{counts[role]}", q, 0.0, dm, o)


def apply(globs, extra_):
    global ns, extra
    ns, extra = globs, extra_
    import random
    rng = random.Random(1903)
    sc = bpy.context.scene
    co = bpy.data.collections.get("ANCHORS") or bpy.data.collections.new("ANCHORS")
    if co.name not in sc.collection.children:
        sc.collection.children.link(co)
    ns["ANCH"] = co
    report = []
    for c in CROWDS:
        report.append((c["id"], crowd(c, rng)))
    for c in CUTSCENES:
        cutscene(c)
    for s in SIGNATURES:
        p = point(s["p"])
        empty(s["id"], p, 0.0, s.get("heading"), props=dict(type="signature", name_en=s["name_en"], name_tr=s["name_tr"],
                                                           radius=float(s["radius"])), size=4)
    for r in REGULARS:
        tgt = bpy.data.objects[f"P_{r['place']}"]
        o = empty("A_" + r["slot"], tgt.location[:2], 0.0, None, props=dict(type="regular", slot=r["slot"], role=r["role"],
                                                                            target=tgt.name))
    print("ANCHORS crowd", report, "cutscene", len(CUTSCENES), "signature", len(SIGNATURES), "regular", len(REGULARS))
