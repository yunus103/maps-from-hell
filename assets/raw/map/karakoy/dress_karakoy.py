# Karaköy–Galata planner hooks (pure Python, no bpy). dress_besiktas.patch() calls patch(plan) last, so this only
# ever runs for MAP_LAYOUT=besiktas (the old map 'city' never imports it).
#   * Own random streams: plan.Planner draws everything from one Random(2026). Here self.rng becomes a proxy over two
#     streams (Beşiktaş / Karaköy), switched by where the planner is working (the block, the piece, the last
#     building / instance put), reseeded per block of the main loop and per later planner step, so editing Karaköy
#     never reshuffles Beşiktaş's buildings (and vice versa).
#   * Karaköy look: its own style table (taller: 4-5 storeys + ground on the hill, the kit's maximum), stone / ochre
#     colours (cream, mustard, coral, pink), cafés and lokantas on the quay streets, a hardware market in Perşembe
#     Pazarı. District ids stay the game's five; the region decides which table is read.
import math
import random

import layout_karakoy as K

PL = None
L = None
REGION = {"k": False}


def in_karakoy(p):
    return L.in_karakoy(p)


STYLE_K = {
    "mahalle": dict(w={4: 2, 6: 4, 8: 3}, fl=[3, 4, 4, 4], hip=0.25, cumba=0.65, balc=0.45, shop=0.25),
    "carsi": dict(w={4: 3, 6: 4, 8: 3}, fl=[3, 3, 4, 4], hip=0.2, cumba=0.35, balc=0.3, shop=0.92),
    "sahil": dict(w={4: 1, 6: 3, 8: 6}, fl=[3, 4, 4, 4], hip=0.25, cumba=0.3, balc=0.5, shop=0.7),
    "meydan": dict(w={4: 1, 6: 4, 8: 5}, fl=[3, 4, 4, 4], hip=0.2, cumba=0.3, balc=0.4, shop=0.9),
    "sanayi": dict(w={6: 5, 8: 5}, fl=[2, 3, 3], hip=0.3, cumba=0.0, balc=0.1, shop=0.2),
}
DECO_K = {"carsi": ["electronics", "bufe", "tea", "lokanta", "kuyumcu", "berber", "electronics", "cayocagi", "lokanta",
                    "tea", "bufe", "terzi"],
          "sahil": ["lokanta", "tea", "lokanta", "icecream", "bufe", "lokanta", "tea", "cayocagi"],
          "mahalle": ["tea", "bufe", "kuafor", "berber", "lokanta", "cayocagi", "terzi"],
          "meydan": ["lokanta", "tea", "bufe", "kuyumcu", "lokanta"], "sanayi": ["bufe", "tea"]}
BG_K = {"mahalle": [3, 4, 4, 4], "carsi": [3, 3, 4], "sahil": [3, 4, 4], "meydan": [3, 4, 4], "sanayi": [2, 3]}
COLOURS_K = ["cream", "cream", "mustard", "mustard", "coral", "pink", "cream", "sky", "mustard", "lilac"]


class RegionTable(dict):
    """A planner table (STYLE / DECO_SHOPS / BG_FLOORS) that answers with Karaköy's row while the planner works there."""

    def __init__(self, base, k):
        super().__init__(base)
        self.k = k

    def __getitem__(self, d):
        if REGION["k"] and d in self.k:
            return self.k[d]
        return dict.__getitem__(self, d)


class RegionRng:
    """Two random streams behind the planner's self.rng."""

    def __init__(self):
        self.b = random.Random(2026)
        self.kr = random.Random(1453)

    def cur(self):
        return self.kr if REGION["k"] else self.b

    def reseed(self, tag):
        self.b.seed(f"b:{tag}")
        self.kr.seed(f"k:{tag}")

    def choice(self, seq):
        if REGION["k"] and seq is PL.COLOURS:
            seq = COLOURS_K
        return self.cur().choice(seq)

    def __getattr__(self, name):
        return getattr(self.cur(), name)


def _region_of(poly_or_p):
    p = poly_or_p
    if p and isinstance(p[0], (tuple, list)):
        p = (sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p))
    return in_karakoy(p)


def _centre(poly):
    return (sum(q[0] for q in poly) / len(poly), sum(q[1] for q in poly) / len(poly))


def patch(plan):
    global PL, L
    PL, L = plan, plan.L
    for name, k in (("STYLE", STYLE_K), ("DECO_SHOPS", DECO_K), ("BG_FLOORS", BG_K)):
        t = getattr(PL, name)
        for d, row in k.items():   # deco shop names must exist in the planner's tables
            if name == "DECO_SHOPS":
                k[d] = [s for s in row if s in PL.DECO_ICON] or t[d]
        setattr(PL, name, RegionTable(t, k))
    P = PL.Planner
    _init, _put, _begin = P.__init__, P.put, P.begin_bldg

    def init(self, *a, **kw):
        _init(self, *a, **kw)
        self.rng = RegionRng()

    def put(self, name, loc, yaw, *a, **kw):
        REGION["k"] = in_karakoy(loc)
        return _put(self, name, loc, yaw, *a, **kw)

    def begin_bldg(self, poly, *a, **kw):
        REGION["k"] = _region_of(poly)
        return _begin(self, poly, *a, **kw)

    P.__init__, P.put, P.begin_bldg = init, put, begin_bldg
    P.run_all_steps = run_all_steps
    _sq, _wf = P.squares, P.waterfront
    P.squares = lambda self: squares(self, _sq)
    P.waterfront = lambda self: waterfront(self, _wf)


def squares(self, base):
    """Beşiktaş's squares() picks a dressing by SQUARES index: run it on its own squares only. Karaköy's: the tower
    plaza gets lamps / benches / planters round its rim (landmarks_karakoy builds the tower), the bridge median
    nothing (the tram tracks are bespoke)."""
    k0 = L.K_SQ0
    keep = self.blocks
    mine = [b for b in keep if b["square"] and any(PL.G.point_in_poly(s, b["curb"]) for s in L.SQUARES[k0:])]
    self.blocks = [b for b in keep if not any(b is m for m in mine)]
    try:
        base(self)
    finally:
        self.blocks = keep
    for blk in mine:
        if PL.G.point_in_poly(L.SQUARES[k0], blk["curb"]):
            tower_plaza(self, blk)


def tower_plaza(self, blk):
    rng = self.rng
    REGION["k"] = True
    tx, ty = K.TOWER
    z = lambda q: self.ground_z(blk, q)
    for k in range(12):
        a = math.radians(k * 30 + 15)
        r = K.RING_R - 8.6
        q = (tx + r * math.cos(a), ty + r * math.sin(a))
        yaw = a + math.pi / 2
        if k % 3 == 0:
            self.put("K_lamp_street", (q[0], q[1], z(q)), yaw, d="meydan")
        elif k % 3 == 1:
            # bench front (-y) toward the tower
            self.put("K_bench", (q[0], q[1], z(q)), a - math.pi / 2, d="meydan")
        else:
            self.put("K_planter", (q[0], q[1], z(q)), yaw, d="meydan")


def _near_line(p, line, w):
    (ax, ay), (bx, by) = line
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - dx * t, p[1] - ay - dy * t) < w


SHORE_KINDS = ("K_quay_rail_4", "K_quay_rail_end", "K_fisherman", "K_bait_bucket", "K_bench")


def waterfront(self, base):
    """Karaköy's coast is not all at kerb height (the quay streets climb a little, the bridge deck is up to 3 m over
    the quay): the railing, anglers and benches the generic pass puts at CH stand on the ground under them instead.
    No railing across the Karaköy / Kabataş pier roots. Then the bridge's anglers."""
    n0 = len(self.inst)
    base(self)
    piers = (K.KARAKOY_PIER, K.KABATAS_PIER)
    out = self.inst[:n0]
    for it in self.inst[n0:]:
        name, loc = it[0], it[1]
        if name in SHORE_KINDS and in_karakoy(loc):
            if name.startswith("K_quay_rail") and any(_near_line(loc, ln, 9.0) for ln in piers):
                continue
            if name in ("K_fisherman", "K_bait_bucket") and on_bridge(loc, K._BRO + 1):
                continue                     # the bridge gets its own anglers (bridge_anglers)
            dz = self.land_h(loc[:2]) - PL.CH
            if abs(dz) > 0.01:
                it = (name, (loc[0], loc[1], round(loc[2] + dz, 3))) + tuple(it[2:])
        out.append(it)
    self.inst = merge_rails(out, n0)
    bridge_anglers(self)


def on_bridge(p, half):
    x, y = p[0] - K.BR0[0], p[1] - K.BR0[1]
    s = x * K.BR_D[0] + y * K.BR_D[1]
    return -2 < s < K.BR_LEN + K._BRO and abs(x * K.BR_P[0] + y * K.BR_P[1]) < half


def merge_rails(inst, n0):
    """Karaköy's coast points are dense (curves, resampling): one railing panel per coast segment came out < 1 m.
    Join consecutive straight-ish panels into ~4 m ones (fewer instances, one collider box per panel in the game)."""
    out, cur = inst[:n0], None

    def flush():
        if cur:
            (x0, y0, z0), yaw, L_, it = cur
            out.append((it[0], (x0, y0, z0), round(yaw, 5), (round(L_ / 4.0, 4), 1.0, 1.0)) + tuple(it[4:]))
    for it in inst[n0:]:
        if it[0] != "K_quay_rail_4" or not in_karakoy(it[1]):
            out.append(it)
            continue
        L_ = it[3][0] * 4.0
        if cur:
            (x0, y0, z0), yaw, Lc, _ = cur
            ex, ey = x0 + math.cos(yaw) * Lc, y0 + math.sin(yaw) * Lc
            dyaw = abs((it[2] - yaw + math.pi) % (2 * math.pi) - math.pi)
            if math.hypot(it[1][0] - ex, it[1][1] - ey) < 0.25 and dyaw < 0.1 and Lc + L_ < 4.5 and \
                    abs(it[1][2] - z0) < 0.12:
                nx, ny = it[1][0] + math.cos(it[2]) * L_, it[1][1] + math.sin(it[2]) * L_
                cur = ((x0, y0, z0), math.atan2(ny - y0, nx - x0), math.hypot(nx - x0, ny - y0), cur[3])
                continue
            flush()
        cur = (it[1], it[2], L_, it)
    flush()
    return out


def bridge_anglers(self):
    """Anglers all along both bridge railings (the Galata Bridge's signature), facing the water, bait buckets."""
    rng = self.rng
    REGION["k"] = True
    for side in (-1, 1):
        for i, s in enumerate(range(14, 170, 22)):
            s_ = s + rng.uniform(-3, 3) + (6 if side > 0 else 0)
            lat = side * (K._BRO - 0.9)
            p = K.br(s_, lat)
            sea = (K.BR_P[0] * side, K.BR_P[1] * side)
            u = (-sea[1], sea[0])          # the sea on the right of +x: the angler faces it
            yaw = math.atan2(u[1], u[0]) + rng.uniform(-0.25, 0.25)
            z = self.land_h(p)
            self.put("K_fisherman", (p[0], p[1], round(z, 3)), yaw, d="sahil")
            b = K.br(s_ + 1.3, lat - side * 0.7)
            self.put("K_bait_bucket", (b[0], b[1], round(self.land_h(b), 3)), rng.uniform(0, 6.28), d="sahil")


STEPS = ("pavilions_for_places", "background", "infill", "sanayi_towers", "spans", "street_props", "curb_life",
         "covered_bazaar", "waterfront", "squares", "courtyards", "sea_terrace", "islands_at_hub", "skin_exposed",
         "clear_landmark_footprints", "clear_roadways")


def run_all_steps(self):
    """plan.Planner.run_all with per-block / per-step reseeding and the region switch (same steps, same order)."""
    nb = nk = 0
    for blk in self.blocks:
        if blk["square"]:
            continue
        k = in_karakoy(_centre(blk["curb"]))
        if k:
            nk += 1
        else:
            nb += 1
        REGION["k"] = k
        self.rng.reseed(f"blk{nk if k else nb}" if not blk["outer"] else "outer")
        for pc in self.pieces(blk["foot"], blk["outer"]):
            line = pc.get("line")
            p = pc["P"] if pc["kind"] == "corner" else (line.at(line.L / 2) if line else None)
            if p is not None:
                REGION["k"] = in_karakoy(p[:2])
            if pc["kind"] == "corner":
                pc["outer"] = blk["outer"]
                self.corner(pc)
            else:
                self.piece(pc, blk)
    for step in STEPS:
        REGION["k"] = False
        self.rng.reseed(step)
        getattr(self, step)()
    REGION["k"] = False
    # the bridge's tram median carries the tracks and catenary (landmarks_karakoy), nothing from the generic passes
    drop_inst(self, lambda it: on_bridge(it[1], 3.9))
    return self


def drop_inst(P, pred):
    """Drop the planner's instances matching pred. P.mid_keep holds planner indices: renumbered with the survivors."""
    keep = [(k, it) for k, it in enumerate(P.inst) if not pred(it)]
    old = {k: n for n, (k, _) in enumerate(keep)}
    P.mid_keep = {old[k] for k in P.mid_keep if k in old}
    n = len(P.inst) - len(keep)
    P.inst = [it for _, it in keep]
    return n
