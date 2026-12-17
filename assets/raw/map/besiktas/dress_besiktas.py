# Beşiktaş dressing data + Planner overrides (pure Python, no bpy). plan.py imports this when MAP_LAYOUT=besiktas and
# calls patch(plan): the district style tables replace the original city's, and the planner steps tied to the
# original layout (sea corridor, roundabout islands, the three squares, landmark keep-clear zones) are swapped for
# Beşiktaş ones. Everything here only emits kit instances / collision boxes through the planner, like plan.py does;
# the bespoke meshes (Tripo landmarks, palace and park walls, road works, ...) are in landmarks_besiktas.py.
import math

PL = None  # the plan module, set by patch()
L = G = None

# district: width weights, floors (upper storeys over the ground floor), hip-roof share, cumba, balcony, deco-shop share
#   carsi    dense small shops, low (3 storeys), narrow fronts
#   meydan   4-5 storeys, shops on every ground floor round Kartal Meydanı
#   sahil    the coast strip: cafés and lokantas under the flats
#   mahalle  residential slopes: cumbas, balconies, laundry (plan.module adds dishes / AC / wires as usual)
STYLE = {
    "mahalle": dict(w={4: 3, 6: 4, 8: 3}, fl=[2, 3, 3, 3, 4], hip=0.7, cumba=0.7, balc=0.4, shop=0.12),
    "carsi": dict(w={4: 6, 6: 4, 8: 1}, fl=[2, 2, 2, 3], hip=0.45, cumba=0.18, balc=0.15, shop=0.88),
    "sahil": dict(w={4: 1, 6: 4, 8: 5}, fl=[3, 3, 4, 4], hip=0.45, cumba=0.3, balc=0.55, shop=0.5),
    "meydan": dict(w={4: 2, 6: 4, 8: 5}, fl=[3, 4, 4, 4], hip=0.3, cumba=0.4, balc=0.4, shop=0.9),
    "sanayi": dict(w={6: 5, 8: 5}, fl=[2, 2, 2], hip=0.4, cumba=0.0, balc=0.1, shop=0.1),
}
DECO_SHOPS = {"carsi": ["tea", "kuafor", "terzi", "bufe", "lokanta", "baharat", "hali", "cayocagi", "berber",
                        "kuyumcu", "kunduraci", "baharat", "kuyumcu", "lokanta", "bufe", "tea"],
              "meydan": ["lokanta", "tea", "bufe", "lokanta", "kuyumcu", "cayocagi", "berber", "kebab", "bakery"],
              "sahil": ["tea", "lokanta", "bufe", "cayocagi", "tea", "lokanta", "icecream"],
              "mahalle": ["tea", "bufe", "kuafor", "terzi", "berber", "kunduraci", "cayocagi"], "sanayi": ["bufe", "tea"]}
BG_FLOORS = {"mahalle": [2, 3, 3, 4], "carsi": [2, 2, 3], "sahil": [3, 4, 4], "meydan": [3, 4, 4], "sanayi": [2, 2]}

# Hero pieces the planner keeps clear (x, y, yaw deg, scale) + radius. Only "mosque" is built by dress_city's generic
# code (bespoke.build_mosque on its avlu, plan.mosque_platform); the rest are landmarks_besiktas.py's.
# Sinanpaşa Camii: small (scale 0.6: one hall, two short minarets), across Beşiktaş Cd from the Barbaros statue, in
# the bus-station block between Barbaros and the çarşı, facing the avenue.
LANDMARKS = {"mosque": (113.0, 70.0, 0.0, 0.6)}
LM_RADIUS = {"mosque": 15.0}
AVLU = (-15.0, 15.0, -19.0, 13.0)
AVLU_RAISE = 0.9
_SP = None  # layout SPOTS, read in patch()
# keep-clear discs for the other spots (centre, radius): no planner buildings / filler there (set in patch())
CLEAR = {}
STADIUM_Z = 1.0 + 0.15   # the stadium pad: about the shore road's height + kerb (C0 / D1 are at 0, GS / KN higher)
STADIUM_C, STADIUM_YAW = (-388.0, -115.0), -51.0   # = SPOTS["stadium"]; long axis along local x
STADIUM_SHELL = (57.5, 47.5)   # the 115 x 95 m oval (contract)
STADIUM_R = (66.0, 56.0)       # levelled pad: the oval + apron
STADIUM_BLEND = 20.0      # metres outside the pad over which the ground eases back to the hill
BARBAROS_YAW = -5.0        # deg: the admiral looks out over the Bosphorus (= SPOTS["barbaros"])
ISKELE_FLIP = True        # portal (arches) faces the forecourt, berth side to the sea
# Dolmabahçe Sarayı silhouette: sea face from A to B, ~28 m inland of the quay, 18 m deep (landmarks_besiktas.palace)
PALACE_LINE = ((-265.0, -172.0), (-30.0, -84.0))
AKARETLER = ("C5", "SS1", "SS2")          # Süleyman Seba Cd: the stepped row houses
AKARETLER_COLOURS = ["cream", "cream", "sky", "lilac", "mint"]
FISH_LANE = ("O2", "K1")   # Şehit Asım Cd: the balık pazarı (fish counters: landmarks_besiktas)
MARKET_LANES = (("O2", "K1"), ("K1", "K2"), ("K1", "SA1"))


def patch(plan):
    global PL, L, G
    PL, L, G = plan, plan.L, plan.G
    CLEAR.update({"statue": (tuple(L.SPOTS["barbaros"][:2]), 9.0), "kartal": (tuple(L.SPOTS["kartal"][:2]), 8.0),
                  "dolmabahce_camii": (tuple(L.SPOTS["mosque"][:2]), 22.0),
                  "saat_kulesi": (tuple(L.SPOTS["saat_kulesi"][:2]), 9.0)})
    PL.STYLE.update(STYLE)
    PL.DECO_SHOPS.update(DECO_SHOPS)
    PL.BG_FLOORS.update(BG_FLOORS)
    PL.LANDMARKS = LANDMARKS
    PL.LM_RADIUS = LM_RADIUS
    PL.AVLU = AVLU
    PL.AVLU_RAISE = AVLU_RAISE
    P = PL.Planner
    P.sea_corridors = lambda self: []
    P.islands_at_hub = islands_at_hub
    P.squares = squares
    _near = P.near_landmark
    P.near_landmark = lambda self, p, pad=0.0: _near(self, p, pad) or near_extra(p, pad)
    _emit = P.emit_segments
    P.emit_segments = lambda self, line, segs, d, blk, chamfer=False: emit_akaretler(self, _emit, line, segs, d, blk,
                                                                                    chamfer)
    _ln = P.land_natural
    P.land_natural = lambda self, p: stadium_level(p, _ln(self, p))
    _wf = P.waterfront
    P.waterfront = lambda self: (coast_reversed(_wf, self), besiktas_props(self))
    _run = P.run_all
    P.run_all = lambda self: road_clear(_run(self))
    _skin_exposed, _skin = P.skin_exposed, P.skin

    def skin(self, b, k, rich=False):
        self._skinned = getattr(self, "_skinned", set())
        self._skinned.add((id(b), k))
        return _skin(self, b, k, rich)
    P.skin = skin
    P.skin_exposed = lambda self: (_skin_exposed(self), skin_open_walls(self))
    import dress_karakoy as DK   # Karaköy–Galata on the same map (karakoy/, on sys.path from layout_besiktas)
    DK.patch(plan)
    P.run_all = lambda self: road_clear(DK.run_all_steps(self))


def skin_open_walls(self):
    """Side walls that look onto open ground (plazas, the promenade, park edges) and not a street: the generic pass
    only skins walls within ~22 m of a street, which left blank flanks over Beşiktaş's open squares."""
    boxes = PL.Grid(20.0)
    for i, b in enumerate(self.bldgs):
        boxes.add(b["c2"], i)

    def inside_other(q, me):
        # a neighbour two or more floors lower still leaves the upper flank bare (corner rows stepping down)
        return any(j != me and self.bldgs[j]["fl"] >= self.bldgs[me]["fl"] - 1 and G.point_in_poly(q, self.bldgs[j]["poly"])
                   for _, j in boxes.near(q, 30))
    for i, b in enumerate(self.bldgs):
        if b["kind"] not in ("street", "bg") or not b["fl"]:
            continue
        poly = b["poly"]
        for k in (1, 3):
            if (id(b), k) in getattr(self, "_skinned", set()):
                continue
            a, c = poly[k], poly[(k + 1) % 4]
            L_ = math.hypot(c[0] - a[0], c[1] - a[1])
            if L_ < 4.5:
                continue
            u = ((c[0] - a[0]) / L_, (c[1] - a[1]) / L_)
            out = (u[1], -u[0])
            mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
            if any(inside_other((mid[0] + out[0] * d, mid[1] + out[1] * d), i) for d in (1.2, 4.0, 8.0)):
                continue
            self.skin(b, k)


# solid loose props (game colliders) that must never stand inside a road's width (drive QA: oil drums in the road)
SOLID_LOOSE = ("drum", "crate", "pallet", "barrel", "tire", "tyre", "sack", "cylinder", "box", "cart", "shed",
               "elecbox", "dumpster")


def in_sightline(p, w=6.0):
    """Within w m of a sight line from a road to the iskele (L.ISKELE_VIEWS): trees there hid the terminal."""
    return any(G.dist_to_polyline(p, list(s)) < w for s in getattr(L, "ISKELE_VIEWS", ()))


def road_clear(self):
    import json
    import os
    man = json.load(open(os.path.join(os.path.dirname(PL.__file__), "..", "kit", "kit_manifest.json")))["modules"]
    rad = {k: max(abs(v) for v in (m["bbox"][0], m["bbox"][1], m["bbox"][3], m["bbox"][4])) for k, m in man.items()}
    cl = self._cl_grid()

    def on_road(loc):
        """Base inside a carriageway at its level (a lamp or bin left on the inside of a tight bend), medians aside."""
        for _, eid in cl.near(loc[:2], 20.0):
            e = self.city.edges[eid]
            for s_ in e.samples(0, e.L, 1.0):
                p = e.pos(s_)
                d = math.hypot(p[0] - loc[0], p[1] - loc[1])
                if e.median / 2 + 0.3 < d < e.h - 0.3 and abs(loc[2] - e.z(s_)) < 0.6:
                    return True
        return False

    keep, n = [], 0
    for rec in self.inst:
        nm, loc = rec[0], rec[1]
        if "tree" in nm.lower() and in_sightline(loc[:2]):
            n += 1
            continue
        bb = man.get(nm, {}).get("bbox")
        if rec[6] is None and bb and (bb[5] - bb[2]) * rec[3][2] > 0.3 and on_road(loc):
            n += 1
            continue
        if rec[6] is None and (any(w in nm.lower() for w in SOLID_LOOSE) or man.get(nm, {}).get("cat", "").endswith("_prop")):
            r = rad.get(nm, 0.5) * max(rec[3][0], rec[3][1])
            bad = False
            for _, eid in cl.near(loc[:2], 20.0):
                e = self.city.edges[eid]
                for s_ in e.samples(0, e.L, 1.0):
                    p = e.pos(s_)
                    if math.hypot(p[0] - loc[0], p[1] - loc[1]) < e.h + r:   # its footprint reaches past the kerb
                        bad = True
                        break
                if bad:
                    break
            if bad:
                n += 1
                continue
        keep.append(rec)
    self.inst = keep
    self.notes.append(f"besiktas road clear: {n} loose props out of the carriageway")
    return self


# ---------------------------------------------------------------- helpers
def edge_pt(self, a, b, t, lat=0.0):
    """Point at fraction t of a->b, `lat` metres left of travel; (x, y, z road), unit tangent a->b, left normal."""
    e = self.city.edge(a, b)
    fwd = self.city.nid[a] == e.a
    s = (t if fwd else 1 - t) * e.L
    p, tn = e.pos(s), e.tan(s)
    if not fwd:
        tn = (-tn[0], -tn[1])
    nl = PL.left(tn)
    return (p[0] + nl[0] * lat, p[1] + nl[1] * lat, e.z(s)), tn, nl, e


def near_extra(p, pad):
    for (x, y), r in CLEAR.values():
        if r > 0 and math.hypot(p[0] - x, p[1] - y) < r + pad:
            return True
    for poly in L.KEEP_OUT:
        if G.point_in_poly(p, poly) or (pad > 0 and G.dist_to_polyline(p, poly + poly[:1]) < pad):
            return True
    return False


def stadium_level(p, h):
    """The stadium sits on a levelled oval (the hill would show through its pitch), easing back to the natural ground
    over STADIUM_BLEND m: a grass bank up to the gate road at the north end."""
    (cx, cy), (rx, ry) = STADIUM_C, STADIUM_R
    ca, sa = math.cos(math.radians(STADIUM_YAW)), math.sin(math.radians(STADIUM_YAW))
    lx, ly = (p[0] - cx) * ca + (p[1] - cy) * sa, -(p[0] - cx) * sa + (p[1] - cy) * ca
    k = math.hypot(lx / rx, ly / ry)
    if k <= 1.0:
        return STADIUM_Z
    d = (k - 1.0) * min(rx, ry)
    if d >= STADIUM_BLEND:
        return h
    t = d / STADIUM_BLEND
    t = t * t * (3 - 2 * t)
    return STADIUM_Z * (1 - t) + h * t


def on_akaretler(self, line):
    if not hasattr(self, "_aka"):
        self._aka = [self.city.edge(a, b) for a, b in zip(AKARETLER, AKARETLER[1:])]
    m = line.at(line.L / 2)
    for e in self._aka:
        for s in e.samples(0, e.L, 4.0):
            q = e.pos(s)
            if math.hypot(q[0] - m[0], q[1] - m[1]) < e.h + PL.SW + 6.0:
                return True
    return False


def emit_akaretler(self, emit, line, segs, d, blk, chamfer):
    """Akaretler row houses: Süleyman Seba Cd's frontage as one terrace, every house 3 storeys with a pitched roof,
    no shops, a narrow pale palette; the slope steps them (plan.module puts each module at its own kerb height)."""
    if d != "mahalle" or not on_akaretler(self, line):
        return emit(self, line, segs, d, blk, chamfer)
    keep_style, keep_cols = dict(PL.STYLE[d]), PL.COLOURS
    PL.STYLE[d].update(w={6: 5, 8: 2}, fl=[3], hip=1.0, cumba=0.0, balc=0.85, shop=0.0)
    PL.COLOURS = AKARETLER_COLOURS
    try:
        emit(self, line, segs, d, blk, chamfer)
    finally:
        PL.STYLE[d].clear()
        PL.STYLE[d].update(keep_style)
        PL.COLOURS = keep_cols


def coast_reversed(fn, *a):
    """plan.waterfront / bespoke.build_quay assume the original coast (listed with the sea on the right of travel);
    Beşiktaş lists it with the sea on the left: run them on the reversed line."""
    keep = G.COAST
    G.COAST = keep[::-1]
    try:
        return fn(*a)
    finally:
        G.COAST = keep


def islands_at_hub(self):
    """No roundabout in the S3b layout: the kartal stands on its own island in the square (landmarks_besiktas)."""
    return


def grid_pts(poly, step, rng, jit=0.0):
    xs, ys = [q[0] for q in poly], [q[1] for q in poly]
    out = []
    y = min(ys) + step / 2
    while y < max(ys):
        x = min(xs) + step / 2
        while x < max(xs):
            p = (x + rng.uniform(-jit, jit), y + rng.uniform(-jit, jit))
            if G.point_in_poly(p, poly):
                out.append(p)
            x += step
        y += step
    return out


# ---------------------------------------------------------------- squares
def squares(self):
    for blk in self.blocks:
        if not blk["square"]:
            continue
        which = next(i for i, s in enumerate(L.SQUARES) if G.point_in_poly(s, blk["curb"]))
        (kartal_plaza, iskele_square, abbasaga_park)[which](self, blk)   # S3b: only [0], Beşiktaş meydanı


def _edge_ring(self, blk, d, inset, step, fn):
    ring = G.offset_poly(blk["foot"], inset)
    line = PL.Line(ring + ring[:1])
    s, k = step / 2, 0
    while s < line.L - 1:
        p = line.at(s)
        if not self.in_trap_zone(p, 8) and not self.near_landmark(p, 1.5) and not self.in_pavilion(p, 4.0):
            fn(p, k, line, s)
        k += 1
        s += step
    return ring


def kartal_plaza(self, blk):
    """The plaza beside the Kartal roundabout: plane-shaded edge, a çay ocağı corner with parasols, benches facing
    the eagle, flower planters, simit carts and the odd cat."""
    rng, d = self.rng, "meydan"
    z = lambda q: self.ground_z(blk, q)

    def edge(p, k, line, s):
        if k % 3 == 1:
            self.put("K_lamp_street", (p[0], p[1], z(p)), rng.uniform(0, 6.28), d=d)
        else:
            kk = rng.uniform(1.05, 1.3)
            self.put("K_tree", (p[0], p[1], z(p)), rng.uniform(0, 6.28), (kk, kk, kk * 1.1), rng.random(), d)
    ring = _edge_ring(self, blk, d, 1.6, 7.0, edge)
    inner = G.offset_poly(blk["foot"], 3.2)   # a small triangle: a 6 m inset folds over itself
    ok = lambda q, r: G.point_in_poly(q, inner) and G.dist_to_polyline(q, inner + inner[:1]) > r and \
        not self.in_pavilion(q, 2.0) and not self.in_trap_zone(q, 6)
    walk = G.offset_poly(blk["foot"], 1.0)
    cx = sum(q[0] for q in inner) / len(inner)
    cy = sum(q[1] for q in inner) / len(inner)
    kx, ky = CLEAR["kartal"][0]
    toward = PL.norm((kx - cx, ky - cy))
    # çay corner on the far side from the eagle, benches on the eagle side
    taken = []
    free = lambda q, r: all(math.hypot(q[0] - t[0], q[1] - t[1]) > r for t in taken)
    cand = grid_pts(inner, 1.0, rng)
    back = sorted(cand, key=lambda q: (q[0] - cx) * toward[0] + (q[1] - cy) * toward[1])
    for q in back:
        if ok(q, 1.0) and free(q, 3.0):
            self.put("K_tea_counter", (q[0], q[1], z(q)), math.atan2(toward[1], toward[0]) - math.pi / 2, d=d)
            taken.append(q)
            break
    n_t = 0
    for q in back[5:]:
        if n_t >= 3:
            break
        if ok(q, 1.0) and free(q, 3.1):
            self.put("K_tea_table", (q[0], q[1], z(q)), rng.uniform(0, 6.28), d=d)
            self.put(("K_parasol_red", "K_parasol_green", "K_parasol_blue")[n_t % 3], (q[0], q[1], z(q)), 0.0, d=d)
            for sg in (-1, 1):
                self.put("K_stool", (q[0] + sg * 0.8, q[1] + rng.uniform(-0.2, 0.2), z(q)), rng.uniform(0, 6.28), d=d)
            taken.append(q)
            n_t += 1
    front = back[::-1]
    n_b = 0
    for q in front:
        if n_b >= 3:
            break
        if ok(q, 0.6) and free(q, 2.6):
            self.put("K_bench", (q[0], q[1], z(q)), math.atan2(toward[1], toward[0]) + math.pi / 2, d=d)
            taken.append(q)
            n_b += 1
    for nm in ("K_simit_cart", "K_simit_cart", "K_planter", "K_planter", "K_planter", "K_bucket_flowers",
               "K_cat_loaf", "K_cat_sit", "K_trash"):
        for q in rng.sample(cand, len(cand)):
            if ok(q, 0.8) and free(q, 2.2):
                self.put(nm, (q[0], q[1], z(q)), rng.uniform(0, 6.28), d=d)
                taken.append(q)
                break
    self.crowd_spots = getattr(self, "crowd_spots", {})
    self.crowd_spots["kartal_plaza"] = dict(poly=[tuple(q[:2]) for q in walk])


def iskele_square(self, blk):
    """The iskele square: Barbaros on his plinth (landmarks_besiktas), park trees round the edge, benches facing the
    statue, the dolmuş / bus stop on the street side, simit carts and tea A-frames for the ferry crowd."""
    rng, d = self.rng, "sahil"
    z = lambda q: self.ground_z(blk, q)
    sx, sy = CLEAR["statue"][0]

    def edge(p, k, line, s):
        if k % 2:
            self.put("K_lamp_street", (p[0], p[1], z(p)), rng.uniform(0, 6.28), d=d)
        else:
            self.put("K_tree_park", (p[0], p[1], z(p)), rng.uniform(0, 6.28), (1.0, 1.0, rng.uniform(0.9, 1.15)),
                     rng.random(), d)
    _edge_ring(self, blk, d, 2.4, 9.0, edge)
    inner = G.offset_poly(blk["foot"], 5.0)
    ok = lambda q, r: G.point_in_poly(q, inner) and G.dist_to_polyline(q, inner + inner[:1]) > r and \
        not self.in_pavilion(q, 2.0) and not self.in_trap_zone(q, 6)
    for i in range(8):   # bench ring round the statue (plinth radius ~ 5.5 m)
        a = 2 * math.pi * i / 8 + 0.2
        q = (sx + math.cos(a) * 9.5, sy + math.sin(a) * 9.5)
        if ok(q, 1.0):
            self.put("K_bench", (q[0], q[1], z(q)), a + math.pi / 2, d=d)
    cand = grid_pts(inner, 2.0, rng)
    taken = [(sx, sy)]
    free = lambda q, r: all(math.hypot(q[0] - t[0], q[1] - t[1]) > r for t in taken)
    for nm in ("K_simit_cart", "K_simit_cart", "K_aframe_tea", "K_aframe_simit", "K_planter", "K_planter",
               "K_cat_sit_white", "K_trash", "K_bucket_flowers", "K_tea_table"):
        for q in rng.sample(cand, len(cand)):
            if ok(q, 1.0) and free(q, 11.5 if not taken[1:] else 3.0) and math.hypot(q[0] - sx, q[1] - sy) > 11.5:
                self.put(nm, (q[0], q[1], z(q)), rng.uniform(0, 6.28), d=d)
                taken.append(q)
                break
    for q in grid_pts(inner, 8.0, rng, 1.0):   # shade trees and bollard pairs over the open paving
        if ok(q, 1.5) and free(q, 4.0) and math.hypot(q[0] - sx, q[1] - sy) > 15.0:
            kk = rng.uniform(0.95, 1.2)
            self.put("K_tree_park", (q[0], q[1], z(q)), rng.uniform(0, 6.28), (kk, kk, kk), rng.random(), d)
            taken.append(q)
    self.crowd_spots = getattr(self, "crowd_spots", {})
    self.crowd_spots["iskele_square"] = dict(poly=[tuple(q[:2]) for q in inner])


def abbasaga_park(self, blk):
    """Abbasağa Parkı: a canopy of park trees, a çay bahçesi in the middle (counter, tables under parasols, festoon
    lights), a playground, benches along the edge paths."""
    rng, d = self.rng, "mahalle"
    z = lambda q: self.ground_z(blk, q)

    def edge(p, k, line, s):
        if k % 3 == 2:
            self.put("K_lamp_street", (p[0], p[1], z(p)), rng.uniform(0, 6.28), d=d)
        else:
            self.put("K_tree_park", (p[0], p[1], z(p)), rng.uniform(0, 6.28), (1.0, 1.0, rng.uniform(0.95, 1.2)),
                     rng.random(), d)
    _edge_ring(self, blk, d, 2.4, 5.5, edge)
    inner = G.offset_poly(blk["foot"], 6.5)
    cx = sum(q[0] for q in inner) / len(inner)
    cy = sum(q[1] for q in inner) / len(inner)
    ok = lambda q, r: G.point_in_poly(q, inner) and G.dist_to_polyline(q, inner + inner[:1]) > r and \
        not self.in_trap_zone(q, 6)
    # the tea garden: a 14 x 10 m room round the centre
    garden = [(cx - 7, cy - 5), (cx + 7, cy - 5), (cx + 7, cy + 5), (cx - 7, cy + 5)]
    seats = []
    self.put("K_tea_counter", (cx, cy + 6.2, z((cx, cy))), math.pi, d=d)
    k = 0
    for gy in (-3.6, 0.0, 3.6):
        for gx in (-5.4, -1.8, 1.8, 5.4):
            q = (cx + gx + rng.uniform(-0.4, 0.4), cy + gy + rng.uniform(-0.4, 0.4))
            if not ok(q, 1.0):
                continue
            self.put("K_tea_table", (q[0], q[1], z(q)), rng.uniform(0, 6.28), d=d)
            if k % 2 == 0:
                self.put(("K_parasol_red", "K_parasol_green", "K_parasol_blue")[k % 3], (q[0], q[1], z(q)), 0.0, d=d)
            for sg in (-1, 1):
                st = (q[0] + sg * 0.8, q[1] + rng.uniform(-0.2, 0.2))
                self.put("K_stool", (st[0], st[1], z(st)), rng.uniform(0, 6.28), d=d)
                seats.append((st, math.atan2(q[1] - st[1], q[0] - st[0])))
            k += 1
    poles = [(cx - 7.8, cy - 5.8), (cx + 7.8, cy - 5.8), (cx + 7.8, cy + 5.8), (cx - 7.8, cy + 5.8)]
    for i, p in enumerate(poles):
        q = poles[(i + 1) % 4]
        Lp = math.hypot(q[0] - p[0], q[1] - p[1])
        self.put("K_festoon_pole", (p[0], p[1], z(p)), 0.0, d=d)
        self.put("K_festoon_10", (p[0], p[1], z(p) + 3.25), math.atan2(q[1] - p[1], q[0] - p[0]), (Lp / 10.0, 1, 1), d=d)
    in_garden = lambda q, pad: (cx - 8.5 - pad < q[0] < cx + 8.5 + pad) and (cy - 7.0 - pad < q[1] < cy + 7.5 + pad)
    taken = []
    for q in sorted(grid_pts(inner, 2.0, rng), key=lambda q: -math.hypot(q[0] - cx, q[1] - cy)):
        if ok(q, 3.0) and not in_garden(q, 3.0):
            self.put("K_playground", (q[0], q[1], z(q)), rng.uniform(0, 6.28), d=d)
            taken.append(q)
            break
    for q in grid_pts(inner, 7.0, rng, 1.5):   # canopy: trees everywhere but the garden and the playground
        if ok(q, 1.5) and not in_garden(q, 1.0) and all(math.hypot(q[0] - t[0], q[1] - t[1]) > 5 for t in taken):
            kk = rng.uniform(0.9, 1.25)
            self.put("K_tree_park" if rng.random() < 0.7 else "K_tree", (q[0], q[1], z(q)), rng.uniform(0, 6.28),
                     (kk, kk, kk), rng.random(), d)
            taken.append(q)
    ring = G.offset_poly(blk["foot"], 4.8)
    line = PL.Line(ring + ring[:1])
    s = 3.0
    while s < line.L - 2:   # benches along the edge path, backs to the street
        p = line.at(s)
        if not self.in_trap_zone(p, 6):
            tn = line.at(s + 0.5)
            yaw = math.atan2(tn[1] - p[1], tn[0] - p[0])
            self.put("K_bench", (p[0], p[1], z(p)), yaw + math.pi, d=d)
        s += 13.0
    self.crowd_spots = getattr(self, "crowd_spots", {})
    self.crowd_spots["caybahcesi"] = dict(poly=garden, seats=seats, centre=(cx, cy))
    # landmarks_besiktas.park_lawn() lays grass over the block, keeping the paths and the garden paved
    self.park_lawn = dict(poly=[tuple(q[:2]) for q in G.offset_poly(blk["foot"], 1.2)], garden=(cx, cy, 8.5, 7.0))


# ---------------------------------------------------------------- Beşiktaş set dressing through the planner
def besiktas_props(self):
    balik_pazari(self)
    park_edges(self)
    promenade(self)


def promenade(self):
    """The sahil land between the coast road / quay streets and the sea (the iskele forecourt, the strip east of
    it): rows parallel to the quay (trees + lamps, benches facing the sea with planters) and a looser zone behind
    (trees, kiosks, carts, cats) with open paving left for the crowds; Barbaros gets a bench ring and trees. The
    walk from the square to the pier root stays clear."""
    rng, d = self.rng, "sahil"
    coast = G.densify(G.COAST[::-1], 1.0)   # sea on the right of travel
    cum = [0.0]
    for a, b in zip(coast, coast[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    cl = self._cl_grid()
    boxes = PL.Grid(20.0)
    for poly, zb, zt, dd in self.col:
        boxes.add((sum(q[0] for q in poly) / len(poly), sum(q[1] for q in poly) / len(poly)), poly)
    (sx, sy), _ = CLEAR["statue"]
    (px0, py0), (px1, py1) = L.FERRY_PIER
    walk = [(px0, py0), (px0 - (px1 - px0) * 0.9, py0 - (py1 - py0) * 0.9)]
    taken = PL.Grid(6.0)

    def clear(q, r_road):
        if G.in_water(q) or G.district_at(q) != "sahil" or near_extra(q, 1.0) or self.in_pavilion(q, 2.0):
            return False
        for _, eid in cl.near(q, 25.0):
            e = self.city.edges[eid]
            for s_ in e.samples(0, e.L, 2.0):
                p = e.pos(s_)
                if math.hypot(p[0] - q[0], p[1] - q[1]) < e.h + PL.SW + r_road:
                    return False
        if any(G.point_in_poly(q, poly) or G.dist_to_polyline(q, poly + poly[:1]) < 1.5 for _, poly in boxes.near(q, 22)):
            return False
        if G.dist_to_polyline(q, walk) < 5.5 or math.hypot(q[0] - sx, q[1] - sy) < 7.0:
            return False
        return not taken.near(q, 2.4)

    def put(nm, q, yaw, scale=(1.0, 1.0, 1.0)):
        self.put(nm, (q[0], q[1], self.land_h(q)), yaw, scale, rng.random(), d)
        taken.add(q, nm)

    i, k = 0, 0
    s = 2.0
    while s < cum[-1] - 2:
        while cum[i + 1] < s:
            i += 1
        a, b = coast[i], coast[i + 1]
        u = PL.norm((b[0] - a[0], b[1] - a[1]))
        land = PL.left(u)
        f = (s - cum[i]) / max(1e-6, cum[i + 1] - cum[i])
        o = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        sea_yaw = math.atan2(-land[0], land[1]) + math.pi   # bench front (-y) toward the sea
        for row, dc in enumerate((5.5, 10.5, 15.5, 20.0, 24.5, 29.0, 33.5, 38.0, 42.5)):
            q = (o[0] + land[0] * dc + rng.uniform(-0.6, 0.6), o[1] + land[1] * dc + rng.uniform(-0.6, 0.6))
            if not clear(q, 1.2 if row < 2 else 1.0):
                continue
            if row == 0:
                if k % 2 == 0:
                    kk = rng.uniform(0.95, 1.2)
                    put("K_tree_park" if k % 4 == 0 else "K_tree", q, rng.uniform(0, 6.28), (kk, kk, kk))
                else:
                    put("K_lamp_street", q, sea_yaw)
            elif row == 1:
                if k % 2 == 1:
                    put("K_bench", q, sea_yaw)
                elif rng.random() < 0.6:
                    put(rng.choice(["K_planter", "K_planter", "K_pot_fig", "K_bucket_flowers"]), q, rng.uniform(0, 6.28))
            elif row == 2:   # a second tree row, benches and planters between the trees
                if k % 2 == 0:
                    kk = rng.uniform(0.95, 1.2)
                    put("K_tree_park" if k % 4 == 0 else "K_tree", q, rng.uniform(0, 6.28), (kk, kk, kk))
                else:
                    put("K_bench" if rng.random() < 0.5 else "K_planter", q, sea_yaw)
            else:
                r = rng.random()
                if r < 0.18:
                    kk = rng.uniform(0.9, 1.25)
                    put("K_tree_park" if r < 0.1 else "K_tree", q, rng.uniform(0, 6.28), (kk, kk, kk))
                elif r < 0.26:
                    put("K_simit_cart" if r < 0.23 else "K_tup_cart", q, rng.uniform(0, 6.28))
                elif r < 0.34:
                    put("K_tea_table", q, rng.uniform(0, 6.28))
                    for sg in (-1, 1):
                        self.put("K_stool", (q[0] + sg * 0.8, q[1], self.land_h(q)), rng.uniform(0, 6.28), d=d)
                elif r < 0.44:
                    put("K_bench", q, sea_yaw)
                elif r < 0.54:
                    put(rng.choice(["K_planter", "K_pot_fig", "K_bucket_flowers"]), q, rng.uniform(0, 6.28))
                elif r < 0.58:
                    put(rng.choice(["K_cat_sit", "K_cat_loaf", "K_cat_sit_white"]), q, rng.uniform(0, 6.28))
                elif r < 0.62:
                    put("K_tea_counter", q, sea_yaw)
                elif r < 0.68:
                    put(rng.choice(["K_scooter_blue", "K_scooter_white", "K_scooter_mustard"]), q, rng.uniform(0, 6.28))
                elif r < 0.72:
                    put("K_trash", q, rng.uniform(0, 6.28))
        k += 1
        s += 5.5
    # Barbaros plaza: a bench ring facing the statue, trees and planters beyond it
    for j in range(10):
        a = 2 * math.pi * j / 10 + 0.15
        q = (sx + math.cos(a) * 8.6, sy + math.sin(a) * 8.6)
        if clear(q, 0.5):
            nm = "K_bench" if j % 2 == 0 else "K_planter"
            self.put(nm, (q[0], q[1], self.land_h(q)), a + math.pi / 2, d=d)
        q = (sx + math.cos(a + 0.3) * 12.5, sy + math.sin(a + 0.3) * 12.5)
        if j % 2 == 0 and clear(q, 1.0):
            kk = rng.uniform(1.0, 1.2)
            put("K_tree_park", q, rng.uniform(0, 6.28), (kk, kk, kk))
    # the wider plaza round it (kept tight: S3 review found the paving over-wide): tree, planter and bollard rings
    for j in range(14):
        a = 2 * math.pi * j / 14
        q = (sx + math.cos(a) * 15.0, sy + math.sin(a) * 15.0)
        if clear(q, 1.0):
            kk = rng.uniform(1.0, 1.25)
            put("K_tree_park" if j % 2 else "K_tree", q, rng.uniform(0, 6.28), (kk, kk, kk))
        q = (sx + math.cos(a + 0.22) * 18.0, sy + math.sin(a + 0.22) * 18.0)
        if clear(q, 0.6):
            nm = ("K_bench", "K_planter", "K_bucket_flowers", "K_bench", "K_simit_cart", "K_planter", "K_bollard")[j % 7]
            put(nm, q, a + math.pi / 2)
        q = (sx + math.cos(a + 0.11) * 20.5, sy + math.sin(a + 0.11) * 20.5)
        if clear(q, 0.4):
            put("K_bollard", q, 0.0)


def balik_pazari(self):
    """Köyiçi fish market lane (K1-K2) and its continuation: stalls on both sidewalks, fish signs, crates of ice,
    buckets, a fishmonger's freezer, cats waiting. The FTUE market trap keeps its carriageway."""
    rng, d = self.rng, "carsi"
    stalls = []
    for a, b in MARKET_LANES:
        e = self.city.edge(a, b)
        for side in (1, -1):
            s = e.ra + 3.0
            k = 0
            while s < e.L - e.rb - 3.0:
                p, tn = e.pos(s), e.tan(s)
                nl = PL.left(tn)
                nrm = (nl[0] * side, nl[1] * side)
                q = (p[0] + nrm[0] * (e.h + 1.25), p[1] + nrm[1] * (e.h + 1.25))
                x_ax = (nrm[1], -nrm[0])
                yaw = math.atan2(x_ax[1], x_ax[0])
                zz = e.z(s) + PL.CH
                if not any(math.hypot(q[0] - l[0], q[1] - l[1]) < 2.0 for l in self.lamp_pts) and \
                        not any(math.hypot(q[0] - sf["o"][0] - sf["u"][0] * sf["w"] / 2,
                                           q[1] - sf["o"][1] - sf["u"][1] * sf["w"] / 2) < sf["w"] / 2 + 1.0
                                for sf in self.storefronts.values()):
                    nm = ("K_stall_fruit", "K_stall_spice", "K_stall_fruit")[k % 3] if (a, b) != FISH_LANE else None
                    if nm:
                        self.put(nm, (q[0], q[1], zz), yaw, d=d)
                    else:
                        stalls.append(((q[0], q[1], zz), yaw))   # fish counters: landmarks_besiktas builds them
                    q2 = (q[0] + tn[0] * 1.9, q[1] + tn[1] * 1.9)
                    self.put(rng.choice(["K_crate_stack", "K_crate_red", "K_crate_stand", "K_bucket_flowers"]),
                             (q2[0], q2[1], zz), yaw + rng.uniform(-0.3, 0.3), d=d)
                    if rng.random() < 0.35:
                        q3 = (q[0] - tn[0] * 1.6 + nrm[0] * 0.3, q[1] - tn[1] * 1.6 + nrm[1] * 0.3)
                        self.put(rng.choice(["K_cat_sit", "K_cat_loaf", "K_cat_sit_white"]), (q3[0], q3[1], zz),
                                 rng.uniform(0, 6.28), d=d)
                    k += 1
                s += 4.2
    self.fish_stalls = stalls


def park_edges(self):
    """Park trees along the inside of the Yıldız Parkı wall and the palace wall: the full kit trees only in the front
    row seen from the street (landmarks_besiktas fills the depth with cheap card trees)."""
    rng = self.rng
    cl = self._cl_grid()
    for k, d in ((1, "sahil"), (2, "mahalle")):
        poly = L.KEEP_OUT[k]
        loop = poly + poly[:1]
        for a, b in zip(loop, loop[1:]):
            Lab = math.hypot(b[0] - a[0], b[1] - a[1])
            u = ((b[0] - a[0]) / Lab, (b[1] - a[1]) / Lab)
            nin = PL.left(u)
            mid = ((a[0] + b[0]) / 2 + nin[0] * 2, (a[1] + b[1]) / 2 + nin[1] * 2)
            if not G.point_in_poly(mid, poly):
                nin = (-nin[0], -nin[1])
            s = 4.0
            while s < Lab - 4.0:
                q = (a[0] + u[0] * s + nin[0] * 6.5, a[1] + u[1] * s + nin[1] * 6.5)
                s += rng.uniform(8.5, 11.0)
                if not G.point_in_poly(q, poly) or G.in_water(q) or not cl.near(q, 30.0) or cl.near(q, 11.0):
                    continue
                kk = rng.uniform(1.0, 1.35)
                self.put("K_tree_park", (q[0], q[1], self.land_h(q)), rng.uniform(0, 6.28), (kk, kk, kk), rng.random(), d)
