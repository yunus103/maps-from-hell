# Dressing planner (pure Python, no bpy): turns B's street graph + lots into kit-module instances (by name) and
# specs for the bespoke pieces (corner fillers). Blender coordinates (X east, Y north,
# Z up). Every instance is (module, (x, y, z), yaw, (sx, sy, sz), tint seed, district, building id or None).
# Kit snap convention (kit/kit_modules.py): origin = ground-front-left of the lot, facade on y = 0 facing -y,
# x = 0..W, depth +y (10 m), ground floor 0..3.6, upper floors 3.2, roofs at 3.6 + n * 3.2, z = 0 = sidewalk top.
import math
import random

import lots as LT

G, L = LT.G, LT.L
GF, FH, D = 3.6, 3.2, 10.0
CH = L.CURB_H
SW = L.SIDEWALK
COLOURS = ["coral", "mustard", "turquoise", "mint", "pink", "cream", "lilac", "sky"]
WX = {4: [2.0], 6: [1.55, 4.45], 8: [1.45, 4.0, 6.55]}
GROUND_WINS = {4: [("win", 2.85)], 6: [("win", 1.2), ("win", 4.8)], 8: [("win", 1.3), ("win", 5.1), ("win", 6.85)]}
DOOR = {4: 1.1, 6: 3.0, 8: 3.2}
SHOP_W = {"kebab": 6, "lahmacun": 6, "bakery": 6, "grocer": 6, "icecream": 4, "pharmacy": 6, "florist": 4,
          "electronics": 6, "petshop": 4, "stationery": 4, "tea": 4, "kuafor": 4, "terzi": 4, "bufe": 4,
          "lokanta": 8, "baharat": 6, "hali": 6, "cayocagi": 6, "berber": 4, "kuyumcu": 4, "kunduraci": 4}
SHOP_SIGN = {"kebab": ("kebap", "doner"), "lahmacun": ("lahmacun", "lahmacun"), "bakery": ("firin", "bread"),
             "grocer": ("bakkal", "apple"), "icecream": ("dondurma", "icecream"), "pharmacy": ("eczane", "pharmacy"),
             "florist": ("cicekci", "flower"), "electronics": ("elektronik", "tv"), "petshop": ("petshop", "paw"),
             "stationery": ("kirtasiye", "pencil")}
DECO_SHOPS = {"carsi": ["tea", "kuafor", "terzi", "bufe", "lokanta", "baharat", "hali", "cayocagi", "berber",
                        "kuyumcu", "kunduraci", "baharat", "hali", "kuyumcu"],
              "meydan": ["lokanta", "tea", "bufe", "lokanta", "kuyumcu", "cayocagi", "berber"],
              "sahil": ["tea", "lokanta", "bufe", "cayocagi"],
              "mahalle": ["tea", "bufe", "kuafor", "terzi", "berber", "kunduraci", "cayocagi"], "sanayi": ["bufe", "tea"]}
# district: width weights, floors (min, max, weights), hip-roof share, cumba share, balcony share, deco-shop share
STYLE = {
    "mahalle": dict(w={4: 3, 6: 4, 8: 3}, fl=[2, 3, 3, 3, 4, 4], hip=0.75, cumba=0.6, balc=0.25, shop=0.16),
    "carsi": dict(w={4: 5, 6: 4, 8: 1}, fl=[2, 2, 3, 3, 3], hip=0.5, cumba=0.15, balc=0.12, shop=0.62),
    "sahil": dict(w={4: 1, 6: 4, 8: 5}, fl=[3, 3, 4, 4], hip=0.6, cumba=0.25, balc=0.4, shop=0.18),
    "meydan": dict(w={4: 2, 6: 4, 8: 5}, fl=[3, 3, 4, 4], hip=0.3, cumba=0.45, balc=0.35, shop=0.6),
    "sanayi": dict(w={6: 5, 8: 5}, fl=[2, 2, 2], hip=0.4, cumba=0.0, balc=0.1, shop=0.1),
}
TW = 0.6  # sahil café terrace wall over the sidewalk top (bespoke.build_courtyards builds it; railing on top here)
HILL = 2.0  # the land beyond the streets exaggerates B's terrain() so the mahalle hill reads from above
# Hero landmarks: name -> (x, y, yaw deg, scale). Positions follow B's LM_* anchors except the ferry terminal,
# which moves onto the ferry-avenue axis (hub -> RE -> e2 -> Q5) so the avenue ends on it.
# The mosque stands across E_37 from its precinct (the precinct triangle is too small for it: at 24, 228 it sat
# on E_37 and on both diagonal streets), on a terrace cut into the hill (land_h), >= 6 m clear of every roadway.
LANDMARKS = {"mosque": (24.0, 288.0, 0.0, 1.45), "clocktower": (30.0, 26.0, 0.0, 1.0),
             "planetree": (-24.0, 100.0, 0.0, 1.5), "ferry_terminal": (262.0, 23.0, 9.0, 1.8),
             "monument": (0.0, 0.0, 0.0, 1.0)}
PLANE_TREE_SCALE = 2.2  # K_tree_plane (10.8 m) on the Çınaraltı ring: ~24 m tall, ~21 m across
AVLU = (-18.5, 18.5, -23.8, 14.0)   # mosque platform, landmark-local (x0, x1, y0, y1) x its scale
AVLU_RAISE = 1.8                    # over the street in front: retaining wall + steps
LM_RADIUS = {"mosque": 30.0, "clocktower": 9.0, "planetree": 14.0, "ferry_terminal": 22.0, "monument": 0.0}
DECO_ICON = {"tea": ["tea", "coffee"], "kuafor": ["scissors"], "terzi": ["spool", "scissors"],
             "bufe": ["simit", "coffee", "doner"], "lokanta": ["fish", "doner", "bread"], "cayocagi": ["tea"],
             "berber": ["scissors"], "kunduraci": ["spool"], "baharat": [], "hali": [], "kuyumcu": [],
             "kebab": ["doner"], "lahmacun": ["lahmacun"], "bakery": ["bread", "simit"], "icecream": ["icecream"]}
DECO_WORD = {"tea": "cay_ocagi", "kuafor": "kuafor", "terzi": "terzi", "bufe": "bufe", "lokanta": "lokanta",
             "kebab": "kebap", "lahmacun": "lahmacun", "bakery": "firin", "icecream": "dondurma"}
# ground floors facing the meydan squares: food shops (LOKANTA, KEBAP, ...) under awnings
SQUARE_FOOD = {4: ["tea", "bufe", "icecream"], 6: ["kebab", "kebab", "lahmacun", "bakery", "cayocagi"], 8: ["lokanta"]}
NO_AWNING = {"lahmacun", "electronics", "pharmacy", "hali", "kuafor", "terzi", "berber", "kuyumcu"}
AWNING_COLS = ["red", "blue", "green", "orange", "turquoise", "yellow"]
# sanayi: shed colours / shutter states, workshop board per place kind, generic boards for the rest
CORR = ["blue", "rust", "galv", "green"]
WORK_SIGN = {"mechanic": "oto_tamir", "garage": "garaj", "dealer": "galeri"}
SANAYI_SIGNS = ["lastikci", "kaporta", "boya", "yedek_parca", "kaynak", "sanayi", "oto_tamir", "lastikci", "kaporta"]
SIGN_ICON = {"lastikci": "tyre", "kaporta": "car", "boya": "car", "yedek_parca": "wrench", "kaynak": "wrench",
             "sanayi": "wrench", "oto_tamir": "wrench", "garaj": "car", "galeri": "car"}
YARD_PROPS = ["K_pallet_stack", "K_oil_drums", "K_tyre_stack", "K_engine_block", "K_jerrycans", "K_pallet",
              "K_tyre_stack_low", "K_oil_drum"]
POTS = ["K_pot_a", "K_pot_b", "K_pot_box", "K_bucket_flowers", "K_pot_teneke_a", "K_pot_teneke_b", "K_pot_fig",
        "K_pot_snake", "K_pot_lemon", "K_pot_a"]
BG_FLOORS = {"mahalle": [2, 3, 3, 4], "carsi": [2, 3, 3], "sahil": [3, 4, 4], "meydan": [3, 4, 4], "sanayi": [2, 2]}


def norm(a):
    d = math.hypot(a[0], a[1])
    return (a[0] / d, a[1] / d) if d > 1e-9 else (0.0, 0.0)


def left(u):
    return (-u[1], u[0])


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


class Line:
    """Open polyline (x, y, z) with arclength lookup."""

    def __init__(self, pts):
        self.p = [tuple(q[:3]) for q in pts]
        self.cum = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.cum.append(self.cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        self.L = self.cum[-1]

    def at(self, s):
        s = min(max(s, 0.0), self.L)
        for i in range(len(self.p) - 1):
            if self.cum[i + 1] >= s or i == len(self.p) - 2:
                seg = self.cum[i + 1] - self.cum[i]
                f = (s - self.cum[i]) / seg if seg > 1e-9 else 0.0
                a, b = self.p[i], self.p[i + 1]
                return tuple(a[k] + (b[k] - a[k]) * f for k in range(3))
        return self.p[-1]

    def sub(self, s0, s1):
        s0, s1 = max(0.0, s0), min(self.L, s1)
        out = [self.at(s0)]
        out += [p for p, c in zip(self.p, self.cum) if s0 + 0.05 < c < s1 - 0.05]
        out.append(self.at(s1))
        return out

    def project(self, q):
        best = (1e9, 0.0)
        for i in range(len(self.p) - 1):
            a, b = self.p[i], self.p[i + 1]
            d = (b[0] - a[0], b[1] - a[1])
            l2 = dot(d, d)
            t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((q[0] - a[0]) * d[0] + (q[1] - a[1]) * d[1]) / l2))
            dd = math.hypot(q[0] - a[0] - d[0] * t, q[1] - a[1] - d[1] * t)
            if dd < best[0]:
                best = (dd, self.cum[i] + t * math.sqrt(l2))
        return best


class Grid:
    """Spatial hash of items keyed by 2D points."""

    def __init__(self, cell=12.0):
        self.c, self.h = cell, {}

    def add(self, p, item):
        self.h.setdefault((int(p[0] // self.c), int(p[1] // self.c)), []).append((p, item))

    def near(self, p, r):
        out = []
        k = int(r // self.c) + 1
        cx, cy = int(p[0] // self.c), int(p[1] // self.c)
        for i in range(cx - k, cx + k + 1):
            for j in range(cy - k, cy + k + 1):
                for q, it in self.h.get((i, j), ()):
                    if math.hypot(q[0] - p[0], q[1] - p[1]) <= r:
                        out.append((q, it))
        return out


class Planner:
    def __init__(self, avail, tris=None):
        self.avail = set(avail)
        self.tris = tris or {}
        self.city, self.blocks, self.ex, self.lots = LT.build()
        self.rng = random.Random(2026)
        self.inst = []
        self.col = []  # collision boxes: (poly2d, zb, zt, district)
        self.fillers = []  # bespoke kit-style wedge fillers (unused corners)
        self.fronts = Grid(10.0)  # building front samples -> (colour, top z, district)
        self.colours = Grid(16.0)
        self.used_modules = set()
        self.notes = []
        self.bldgs = []  # every building box: poly (CCW, edge 0 = front), z0, fl, top, kind, d, street
        self.islands = []  # splitter islands at the hub mouths: (centre, u, length, width, z)
        self.skins = 0
        self.prev = {}  # repetition memory along the current frontage
        # LOD: every dressed building gets an id; instances put while it is current carry it (inst[6]).
        # buildings[b] = dict(c=centre, lod=index into self.lods or -1); lods = K_lod stand-ins (same record shape).
        self.buildings = []
        self.lods = []
        self.cur_b = None
        self.lod_only = 0
        self.lamp_pts = []
        self.shed_hist = []  # last sanayi units (w, colour, state): no repeat within 3 lots
        self.sign_hist = []  # last sanayi boards: no repeat within 2
        self.towers = []  # sanayi street-end markers: (x, y, z, "chimney" | "water_tower")
        # game places: where each one's storefront stands (signs.ts mounts its name board / blade there), keyed by
        # place index: o = ground-front-left of the frontage, u = along it, w = its length, kind = shop | shed | home
        self.storefronts = {}
        self.cur_place = None   # the place whose building module() is building (named: floor 0 kept clear)
        self.pavilions = []     # stand-alone storefronts on squares / the quay: polygons the square dressing avoids
        self.mid_keep = set()   # instance indices that stay in the mid LOD tier (skins), exported as k = 1
        self.extras = []        # bespoke pieces dress_city builds: ("sebil", (x, y), z)
        self._places()
        self._coverage()
        self.trap_zones = self._traps()
        self.corridors = self.sea_corridors()
        net = self.ex["network"]
        self.net2 = [p[:2] for p in net] + [net[0][:2]]
        self.netz = [p[2] for p in net] + [net[0][2]]

    # ---------------- inputs ----------------
    def sea_corridors(self):
        b4, b5 = L.NODES["b4"], L.NODES["b5"]
        u = norm((b5[0] - b4[0], b5[1] - b4[1]))
        start = (b5[0] + u[0] * 40, b5[1] + u[1] * 40)  # past the e5 junction
        return [(start, (start[0] + u[0] * 120, start[1] + u[1] * 120), 9.0)]

    def _on_edge(self, a, b, t, side=0):
        e = self.city.edge(a, b)
        if self.city.nid[a] != e.a:
            t, side = 1 - t, -side
        return e, t, side

    def _places(self):
        self.places = []
        for i, (a, b, t, side, kind, shop, en, tr, *_) in enumerate(L.PLACES):
            e, t, side = self._on_edge(a, b, t, side)
            s = t * e.L
            p, nl = e.pos(s), left(e.tan(s))
            f = (p[0] + nl[0] * side * (e.h + SW), p[1] + nl[1] * side * (e.h + SW))
            self.places.append(dict(i=i, edge=e.id, t=t, side=side, kind=kind, shop=shop, name=en, front=f))

    def _traps(self):
        zones = []
        for a, b, t, kinds, ftue in L.TRAPS:
            e, t, _ = self._on_edge(a, b, t)
            zones.append((e.id, t * e.L))
        return zones

    def in_corridor(self, pts, pad=0.0):
        """Sea view corridors: strips continuing a street axis to the coast are kept free of buildings."""
        for (ax, ay), (bx, by), hw in self.corridors:
            u = norm((bx - ax, by - ay))
            Lc = math.hypot(bx - ax, by - ay)
            for p in pts:
                s = (p[0] - ax) * u[0] + (p[1] - ay) * u[1]
                if 0 < s < Lc and abs(cross(u, (p[0] - ax, p[1] - ay))) < hw + pad:
                    return True
        return False

    def land_h(self, p):
        return self.mosque_terrace(p, self.land_natural(p))

    def land_natural(self, p):
        """Ground height of the land beyond the streets (city.glb's land mesh uses the same function): the
        sidewalk edge height near the network, easing into the exaggerated hill further out."""
        best, bi = 1e18, 0
        for i in range(0, len(self.net2) - 1):
            a, b = self.net2[i], self.net2[i + 1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
            dd = (p[0] - a[0] - dx * t) ** 2 + (p[1] - a[1] - dy * t) ** 2
            if dd < best:
                best, bi = dd, i
        d = math.sqrt(best)
        t = min(max((d - 6.0) / 70.0, 0.0), 1.0)
        t = t * t * (3 - 2 * t)
        return (self.netz[bi] + CH) * (1 - t) + (HILL * L.terrain(p[0], p[1]) + CH) * t

    def mosque_platform(self):
        """The mosque's raised avlu (forecourt + the ground under the mosque): world rect (x0, x1, y0, y1) and its
        top z, AVLU_RAISE over the street in front. bespoke.build_mosque_avlu walls it in (steps at the front)."""
        x, y, _, s = LANDMARKS["mosque"]
        if not hasattr(self, "_mz"):
            self._mz = self.land_natural((x, y + AVLU[2] * s - 4.0)) + AVLU_RAISE
        return (x + AVLU[0] * s, x + AVLU[1] * s, y + AVLU[2] * s, y + AVLU[3] * s), self._mz

    def platform_loops(self, band=0.7, step=3.0):
        """Constraint loops for the land mesh: the platform edge at its top and a ring `band` outside it on the
        natural ground; the retaining walls stand on the band."""
        (x0, x1, y0, y1), top = self.mosque_platform()
        def ring(o, zf):
            cs = [(x0 - o, y0 - o), (x1 + o, y0 - o), (x1 + o, y1 + o), (x0 - o, y1 + o)]
            out = []
            for a, b in zip(cs, cs[1:] + cs[:1]):
                n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
                for i in range(n):
                    q = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
                    out.append((q[0], q[1], zf(q)))
            return out
        return [ring(0.0, lambda q: top), ring(band, self.land_natural)]

    def mosque_terrace(self, p, h):
        (x0, x1, y0, y1), top = self.mosque_platform()
        return top if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 else h

    def near_landmark(self, p, pad=0.0):
        for k, (x, y, _, sc) in LANDMARKS.items():
            if math.hypot(p[0] - x, p[1] - y) < LM_RADIUS[k] + pad:
                return True
        return False

    def add_bldg(self, poly, z0, fl, top, kind, d, street, c=None):
        self.bldgs.append(dict(poly=[tuple(q[:2]) for q in poly], z0=z0, fl=fl, top=top, kind=kind, d=d,
                               street=street, c=c, b=self.cur_b))

    def in_trap_zone(self, p, r=12.0):
        for eid, s in self.trap_zones:
            e = self.city.edges[eid]
            q = e.pos(s)
            if math.hypot(p[0] - q[0], p[1] - q[1]) < r + e.h + SW:
                return True
        return False

    def _coverage(self):
        self.cov = Grid(20.0)
        for lt in self.lots:
            if lt["kind"] in ("row", "corner") and lt["row"] == 0:
                xs = [p[0] for p in lt["poly"]]
                ys = [p[1] for p in lt["poly"]]
                c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
                self.cov.add(c, lt["poly"])

    def covered(self, p):
        for _, poly in self.cov.near(p, 30.0):
            if G.point_in_poly(p, poly):
                return True
        return False

    # ---------------- emit helpers ----------------
    def has(self, name):
        return name in self.avail

    def put(self, name, loc, yaw, scale=(1.0, 1.0, 1.0), tint=0.5, d="meydan"):
        if name not in self.avail:
            self.notes.append("missing module " + name)
            return
        self.used_modules.add(name)
        self.inst.append((name, tuple(round(v, 3) for v in loc), round(yaw, 5),
                          tuple(round(v, 4) for v in scale), round(tint, 3), d, self.cur_b))

    def begin_bldg(self, poly, d, lod=None, shop=False, mid=True):
        """Start a building: later puts carry its id until end_bldg(). lod = (W, floors, colour, loc, yaw, scale,
        tint) adds the matching K_lod stand-in (same footprint, floors, colour)."""
        b = len(self.buildings)
        c = (sum(q[0] for q in poly) / len(poly), sum(q[1] for q in poly) / len(poly))
        rec = dict(c=c, lod=-1)
        if lod:
            W, fl, col, loc, yaw, sc, t = lod
            nm = f"K_lod_w{W}_f{min(4, max(2, fl))}_{col}"
            if nm in self.avail:
                rec["lod"] = len(self.lods)
                self.used_modules.add(nm)
                self.lods.append((nm, tuple(round(v, 3) for v in loc), round(yaw, 5),
                                  tuple(round(v, 4) for v in sc), round(t, 3), d, b))
        self.buildings.append(rec)
        self.cur_b = b
        if lod and mid and 2 <= lod[1] <= 4:
            # mid LOD (cityMap: 45..140 m): atlas-window walls under the building's own roof / cumbas / signs;
            # over a shopfront module (shop) the walls start at the first floor
            W, fl, col, loc, yaw, sc, t = lod
            self.put(f"K_lodu_w{W}_f{fl}_{col}", loc, yaw, sc, t, d)   # over the kept ground floor (shop or not)
        return b

    def end_bldg(self):
        self.cur_b = None

    def far_from_streets(self, p, r=50.0):
        if not hasattr(self, "_clg"):
            self._clg = self._cl_grid()
        return not self._clg.near(p, r)

    def roof_name(self, W, hip):
        """Roof variety: hip / pale hip / dark hip / gable / front gable, or plain / tanks / dishes / terrace flat;
        never the neighbour's."""
        if hip:
            opts = [("", 4), ("_b", 2), ("_c", 2), ("gable", 2), ("gable_front", 2)]
        else:
            opts = [("", 4), ("_tanks", 2), ("_dishes", 1.5), ("_terrace", 2.5)]
        prev = self.prev.get("roof")
        while True:
            r = self.rng.random() * sum(w for _, w in opts)
            for v, w in opts:
                r -= w
                if r <= 0:
                    break
            if v.startswith("gable"):
                nm = f"K_roof_{v}_w{W}"
            else:
                nm = f"K_roof_{'hip' if hip else 'flat'}_w{W}{v}"
            if nm != prev or len(opts) == 1:
                break
        if nm not in self.avail:
            nm = f"K_roof_{'hip' if hip else 'flat'}_w{W}"
        self.prev["roof"] = nm
        return nm

    @staticmethod
    def frame(o, u, sx, sy, z0):
        n = left(u)

        def P(x, y, z):
            return (o[0] + u[0] * x * sx + n[0] * y * sy, o[1] + u[1] * x * sx + n[1] * y * sy, z0 + z)
        return P

    def pick_colour(self, p, avoid=()):
        near = {it for _, it in self.colours.near(p, 15.0)}
        opts = [c for c in COLOURS if c not in near and c not in avoid]
        if not opts:
            opts = [c for c in COLOURS if c not in avoid] or COLOURS
        return self.rng.choice(opts)

    def cheap_facade(self, W, n, c):
        """Background buildings (seen over roofs / far down a street): the lightest variant of the facade."""
        names = [f"K_facade_w{W}_f{n}_{c}_{v}" for v in "abcd" if self.has(f"K_facade_w{W}_f{n}_{c}_{v}")]
        return min(names, key=lambda nm: self.tris.get(nm, 0)) if names else f"K_facade_w{W}_f{n}_{c}_a"

    def facade_var(self, W, n, c, d):
        pool = [v for v in "abcd" if v != self.prev.get("var")]
        for v in sorted(pool, key=lambda v: self.rng.random()):
            if self.has(f"K_facade_w{W}_f{n}_{c}_{v}"):
                return v
        return "a"

    # ---------------- frontage pieces ----------------
    def pieces(self, foot, outer):
        groups = G.split_runs(foot)
        runs = []
        for kind, pts in groups:
            if kind != "run":
                continue
            e = self.city.edges[pts[0][3]]
            ln = Line(pts)
            runs.append(dict(line=ln, edge=e.id, skip=(outer and e.quay) or ln.L < 1.0, a=0.0, b=0.0,
                             pre=None, post=None))
        n = len(runs)
        extra = []  # chamfer / corner-module pieces
        for i in range(n if n > 1 else 0):
            A, B = runs[i], runs[(i + 1) % n]
            if A["skip"] or B["skip"]:
                continue
            la, lb = A["line"], B["line"]
            ae, bs = la.p[-1], lb.p[0]
            qa, qb = la.at(la.L - min(3.0, la.L)), lb.at(min(3.0, lb.L))
            dA, dB = norm((ae[0] - qa[0], ae[1] - qa[1])), norm((qb[0] - bs[0], qb[1] - bs[1]))
            if dA == (0.0, 0.0) or dB == (0.0, 0.0):
                continue
            tau = math.degrees(math.atan2(cross(dA, dB), dot(dA, dB)))
            den = cross(dA, dB)
            w = (bs[0] - ae[0], bs[1] - ae[1])
            if abs(den) < 0.1:
                P = ((ae[0] + bs[0]) / 2, (ae[1] + bs[1]) / 2)
                ta, tb = math.hypot(P[0] - ae[0], P[1] - ae[1]), -math.hypot(P[0] - bs[0], P[1] - bs[1])
            else:
                ta, tb = cross(w, dB) / den, cross(w, dA) / den  # P = ae + dA*ta = bs + dB*tb
                if abs(ta) > 14 or abs(tb) > 14:
                    P = ((ae[0] + bs[0]) / 2, (ae[1] + bs[1]) / 2)
                    ta, tb = math.hypot(P[0] - ae[0], P[1] - ae[1]), -math.hypot(P[0] - bs[0], P[1] - bs[1])
                else:
                    P = (ae[0] + dA[0] * ta, ae[1] + dA[1] * ta)
            zP = (ae[2] + bs[2]) / 2
            room_a, room_b = la.L + ta, lb.L - tb  # frontage left on each side of P
            if 84 <= tau <= 96 and room_a > 16 and room_b > 12:
                W = 8 if room_b > 22 and self.rng.random() < 0.5 else 6
                extra.append(dict(kind="corner", P=(P[0], P[1], zP), u=dB, W=W, back=dA, edgeA=A["edge"],
                                  edgeB=B["edge"]))
                A["a"], B["b"] = ta - D, tb + W
            elif tau >= 60 and room_a > 8 and room_b > 8:
                t = max(abs(ta), abs(tb), 2.1 / math.sin(math.radians(tau) / 2))
                QA = (P[0] - dA[0] * t, P[1] - dA[1] * t, zP)
                QB = (P[0] + dB[0] * t, P[1] + dB[1] * t, zP)
                extra.append(dict(kind="chamfer", line=Line([QA, QB]), edge=-1))
                A["a"], B["b"] = ta - t, tb + t
            else:
                A["a"], B["b"] = ta, tb
        out = []
        for r in runs:
            if r["skip"]:
                continue
            ln = r["line"]
            pts = list(ln.p)
            dA = norm((pts[-1][0] - ln.at(ln.L - 2)[0], pts[-1][1] - ln.at(ln.L - 2)[1]))
            dB = norm((ln.at(2)[0] - pts[0][0], ln.at(2)[1] - pts[0][1]))
            s0, s1 = 0.0, ln.L
            pre = post = None
            if r["b"] > 0:
                s0 = r["b"]
            elif r["b"] < 0:
                pre = (pts[0][0] + dB[0] * r["b"], pts[0][1] + dB[1] * r["b"], pts[0][2])
            if r["a"] < 0:
                s1 = ln.L + r["a"]
            elif r["a"] > 0:
                post = (pts[-1][0] + dA[0] * r["a"], pts[-1][1] + dA[1] * r["a"], pts[-1][2])
            if s1 - s0 < 2.0:
                continue
            q = ln.sub(s0, s1)
            if pre:
                q = [pre] + q
            if post:
                q = q + [post]
            out.append(dict(kind="run", line=Line(q), edge=r["edge"]))
        return out + extra

    # ---------------- widths ----------------
    def widths(self, length, d, allowed=None):
        st = STYLE[d]["w"]
        ws = [w for w in st if not allowed or w in allowed]
        wts = [st[w] for w in ws]
        best = None
        for _ in range(40):
            seq, s = [], 0.0
            while s < length - 2.0:
                w = self.rng.choices(ws, wts)[0]
                seq.append(w)
                s += w
            if not seq:
                seq = [min(ws)]
                s = seq[0]
            for cand in (seq, seq[:-1]):
                if cand:
                    k = length / sum(cand)
                    err = abs(math.log(k))
                    if best is None or err < best[0]:
                        best = (err, list(cand))
            if best[0] < 0.04:
                break
        return best[1]

    def layout_piece(self, line, pins, d):
        """Module slots along a frontage: pins = [(s_centre, W, payload)], fills the rest. Returns
        [(s0, s1, W, payload)] in arclength."""
        Lp = line.L
        pins = sorted(pins, key=lambda p: p[0])
        out, cur = [], 0.0
        fixed = []
        for s, W, pay in pins:
            a = max(cur, min(s - W / 2, Lp - W))
            if a + W > Lp + 0.5:
                continue
            fixed.append((a, a + W, W, pay))
            cur = a + W
        segs, cur = [], 0.0
        for f in fixed + [(Lp, Lp, 0, None)]:
            gap = f[0] - cur
            if gap >= 2.8:
                ws = self.widths(gap, d)
                k = gap / sum(ws)
                x = cur
                for w in ws:
                    segs.append((x, x + w * k, w, None))
                    x += w * k
            elif gap > 0.4 and segs:
                a0, a1, w, pay = segs[-1]
                segs[-1] = (a0, a1 + gap, w, pay)
            elif gap > 0.4 and f[2]:
                f = (cur, f[1], f[2], f[3])
            if f[2]:
                segs.append(f)
            cur = f[1]
        return segs

    # ---------------- buildings ----------------
    def run_all(self):
        for blk in self.blocks:
            if blk["square"]:
                continue
            for pc in self.pieces(blk["foot"], blk["outer"]):
                if pc["kind"] == "corner":
                    pc["outer"] = blk["outer"]
                    self.corner(pc)
                else:
                    self.piece(pc, blk)
        self.pavilions_for_places()
        self.background()
        self.infill()
        self.sanayi_towers()
        self.spans()
        self.street_props()
        self.curb_life()
        self.covered_bazaar()
        self.waterfront()
        self.squares()
        self.courtyards()
        self.sea_terrace()
        self.islands_at_hub()
        self.skin_exposed()
        self.clear_landmark_footprints()
        self.clear_roadways()
        return self

    def clear_roadways(self, margin=0.3):
        """Building collision boxes never reach into a roadway: a corner vertex inside an edge's half width (+margin)
        is pushed out across the curb (the drivable-corridor check in review found sheds and a çarşı corner up to
        0.4 m into the carriageway)."""
        grid = Grid(8.0)
        for e in self.city.edges:
            s_ = 0.0
            while s_ <= e.L:
                p, tn = e.pos(s_), e.tan(s_)
                grid.add(p[:2], (p, left(tn), e.h))
                s_ += 1.0
        moved = 0
        for k, (poly, zb, zt, d) in enumerate(self.col):
            new = []
            for v in poly:
                q = v
                for _, (p, n, h) in grid.near(v, 3.0):
                    lat = (q[0] - p[0]) * n[0] + (q[1] - p[1]) * n[1]
                    along = math.hypot(q[0] - p[0] - n[0] * lat, q[1] - p[1] - n[1] * lat)
                    if along <= 0.6 and abs(lat) < h + margin:
                        sg = 1.0 if lat >= 0 else -1.0
                        q = (q[0] + n[0] * (sg * (h + margin) - lat), q[1] + n[1] * (sg * (h + margin) - lat))
                        moved += 1
                new.append(q)
            # a box side can still cut the carriageway between its corners (diagonal sheds at junctions): shrink
            # it about its centre until no curb-line sample of a nearby edge is inside
            cx = sum(q[0] for q in new) / len(new)
            cy = sum(q[1] for q in new) / len(new)
            for _ in range(12):
                if not any(G.point_in_poly((p[0] + n[0] * sg * h, p[1] + n[1] * sg * h), new)
                           for _, (p, n, h) in grid.near((cx, cy), 14.0) for sg in (-1.0, 1.0)):
                    break
                new = [(cx + (q[0] - cx) * 0.95, cy + (q[1] - cy) * 0.95) for q in new]
                moved += 1
            self.col[k] = (new, zb, zt, d)
        self.notes.append(f"roadway clear: {moved} collider fixes") if moved else None

    def clear_landmark_footprints(self):
        """Nothing loose inside the mosque's footprint: it stands on blockout street E_37 (closed in the game
        graph, tools/map/export_city.py), whose lamps and curb life were planned like any street's."""
        (x0, x1, y0, y1), _ = self.mosque_platform()
        x0, x1, y0, y1 = x0 - 3.0, x1 + 3.0, y0 - 4.5, y1 + 3.0   # + the front steps, a clear margin
        inside = lambda q: x0 <= q[0] <= x1 and y0 <= q[1] <= y1
        # buildings touching the avlu (a blue block stood against the rear wall): dropped whole
        drop_b = {b.get("b") for b in self.bldgs if b.get("b") is not None and
                  (any(inside(q) for q in b["poly"]) or any(G.point_in_poly(c, b["poly"]) for c in
                                                             ((x0, y0), (x1, y0), (x1, y1), (x0, y1))))}
        drop_poly = [b["poly"] for b in self.bldgs if b.get("b") in drop_b]
        self.col = [c for c in self.col if [tuple(q[:2]) for q in c[0]] not in drop_poly]
        self.bldgs = [b for b in self.bldgs if b.get("b") not in drop_b]
        # their K_lod stand-ins go too (buildings[].lod indexes self.lods: renumber)
        lods = [(i, l) for i, l in enumerate(self.lods) if l[6] not in drop_b]
        new_i = {i: n for n, (i, _) in enumerate(lods)}
        self.lods = [l for _, l in lods]
        for bi, r in enumerate(self.buildings):
            r["lod"] = new_i.get(r["lod"], -1) if bi not in drop_b else -1
        keep = []
        for k, it in enumerate(self.inst):
            if it[6] in drop_b or (it[6] is None and inside(it[1])):
                continue
            keep.append((k, it))
        # mid_keep holds planner indices: renumber it with the survivors
        old = {k: n for n, (k, _) in enumerate(keep)}
        self.mid_keep = {old[k] for k in self.mid_keep if k in old}
        self.inst = [it for _, it in keep]

    # ---------------- places with no frontage (on a square, the quay promenade): a stand-alone storefront ----------------
    def in_pavilion(self, p, pad=1.5):
        return any(G.dist_to_polyline(p, poly + [poly[0]]) < pad or G.point_in_poly(p, poly) for poly in self.pavilions)

    def pavilions_for_places(self):
        """Every game place needs a building the player can see. Places facing an open square or the promenade
        (no block frontage, so the street dressing skipped them) get a stand-alone one: a single-storey shop
        pavilion with a hip roof (shops, mechanics), a narrow two-storey house (homes)."""
        rng = self.rng
        for pl in self.places:
            if pl["i"] in self.storefronts:
                continue
            e = self.city.edges[pl["edge"]]
            s_ = pl["t"] * e.L
            p, tn = e.pos(s_), e.tan(s_)
            nl = left(tn)
            away = (nl[0] * pl["side"], nl[1] * pl["side"])
            u = (away[1], -away[0])                  # left(u) == away: the facade faces the street
            f = (p[0] + away[0] * (e.h + SW), p[1] + away[1] * (e.h + SW))
            d = G.district_at(f)
            kind = pl["kind"]
            if kind == "shop":
                tag, W = pl["shop"], SHOP_W[pl["shop"]]
            elif kind == "mechanic":
                tag, W = "mechanic", 8
            else:
                tag, W = None, 6
            # the hero repair bay 10 m wide, narrow shops stretched to 6 m: a lone pavilion has to fill the chase view
            sx = 1.25 if tag == "mechanic" else (1.5 if tag and W == 4 else 1.0)
            Ws = W * sx
            # depth: as deep as the land allows (the promenade ends at the sea), 3.5 .. 10 m
            dep = 10.0 if not tag else 6.0
            while dep > 3.5 and any(G.in_water((f[0] + away[0] * dep + u[0] * x, f[1] + away[1] * dep + u[1] * x))
                                    for x in (-Ws / 2, 0, Ws / 2)) or                     self.near_landmark((f[0] + away[0] * dep, f[1] + away[1] * dep)):
                dep -= 0.5
            if dep <= 3.5:
                self.notes.append(f"no room for {pl['name']}")
                continue
            sy = dep / D
            a = (f[0] - u[0] * Ws / 2, f[1] - u[1] * Ws / 2)
            z0 = e.z(s_) + CH
            P = self.frame(a, u, sx, sy, z0)
            yaw = math.atan2(u[1], u[0])
            poly = [P(0, 0, 0)[:2], P(W, 0, 0)[:2], P(W, D, 0)[:2], P(0, D, 0)[:2]]
            self.pavilions.append(poly)
            c = self.pick_colour(f)
            t = rng.random()
            sc = (sx, sy, 1.0)
            if tag:
                top = GF
                self.begin_bldg(poly, d)
                nm = f"K_shop_w{W}_{tag}" + ("" if tag == "mechanic" else "_n")
                self.put(nm, P(0, 0, 0), yaw, sc, t, d)
                self.put(f"K_roof_flat_w{W}", P(0, 0, GF), yaw, sc, t, d)   # parapet: the name board stands on it
                # side = depth: signs.ts paints the name big on both side walls, which face the oncoming traffic
                # (the mechanic has its roof board instead: three copies of the name stacked up was too many)
                self.storefronts[pl["i"]] = dict(o=P(0, 0, 0), u=u, w=Ws, kind="shop", door=0.0,
                                                 side=0.0 if tag == "mechanic" else dep)
                if tag != "mechanic":
                    self.trade_goods(P, W, yaw, d, tag)
                    self.plants(P, 0.5, yaw, d)
                    side_props = [("K_crate_stack", 0.0), ("K_planter", 0.0)]
                else:   # the yard spills round the sides: engine on a pallet, drums, tyres, jerrycans
                    side_props = [("K_engine_block", 0.3), ("K_tyre_stack", 0.0), ("K_oil_drums", 0.0),
                                  ("K_pallet_stack", 0.0), ("K_tyre_stack_low", 0.0), ("K_jerrycans", 0.0)]
                # free-standing: its side walls are seen across the square, give them street life (the painted
                # name board takes the middle of each wall: ivy at the back corners, goods stacked along the foot)
                for k_, (xs, rs) in enumerate(((-1, -math.pi / 2), (1, math.pi / 2))):
                    xw = 0.0 if xs < 0 else W
                    self.put("K_ivy", P(xw, D * 0.88, GF), yaw + rs, d=d)
                    for j, (nm_, _) in enumerate(side_props[k_::2]):
                        self.put(nm_, P(xw + xs * 0.75 / sx, D * (0.2 + 0.3 * j), 0), yaw + rs + rng.uniform(-0.2, 0.2), d=d)
                self.put("K_drainpipe_h10", P(W - 0.12, 0, 0), yaw, (1, 1, GF / 10), t, d)
                fl = 0
            else:
                fl = 2
                top = GF + fl * FH
                self.begin_bldg(poly, d, (W, fl, c, P(0, 0, 0), yaw, sc, t))
                self.put(f"K_ground_w{W}_{c}" + rng.choice(["", "_b"]), P(0, 0, 0), yaw, sc, t, d)
                self.put(f"K_facade_w{W}_f{fl}_{c}_{self.facade_var(W, fl, c, d)}", P(0, 0, 0), yaw, sc, t, d)
                self.put(self.roof_name(W, True), P(0, 0, top), yaw, sc, t, d)
                self.storefronts[pl["i"]] = dict(o=P(0, 0, 0), u=u, w=float(W), kind="home", door=DOOR[W])
                self.plants(P, DOOR[W] + 1.0, yaw, d)
                if rng.random() < 0.5:
                    self.put("K_balcony_w3_b", P(WX[W][1], 0, GF + FH), yaw, (1, 1, 1), t, d)
            self.col.append((poly, z0 - 1.5, z0 + top, d))
            self.add_bldg(poly, z0, fl, top, "pavilion", d, True, c)   # free-standing: dressed on all sides, no skins
            for k in range(0, W + 1, 2):
                self.fronts.add(P(k, 0, 0)[:2], (c, z0 + top, d))
            self.end_bldg()
            if tag == "mechanic":   # rooftop sign on steel legs over the parapet: reads over the parked cars
                self.put("K_roofsign_oto_tamir", P(W / 2, 1.6, GF + 0.15), yaw, (1.2, 1.0, 1.2), d=d)

    # ---------------- open squares: meydan plaza, Çınaraltı tea garden, mosque precinct ----------------
    @staticmethod
    def ground_z(blk, p):
        num = den = 0.0
        for q in blk["foot"]:
            w = 1.0 / (max(1.0, (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 1.5)
            num += w * q[2]
            den += w
        return num / den + CH

    def squares(self):
        rng = self.rng
        lm = {k: (v[0], v[1]) for k, v in LANDMARKS.items()}
        for blk in self.blocks:
            if not blk["square"]:
                continue
            curb = blk["curb"]
            which = next(i for i, s in enumerate(L.SQUARES) if G.point_in_poly(s, curb))
            d = ["meydan", "mahalle", "mahalle"][which]
            inset = Line(G.offset_poly(blk["foot"], 3.0) + [G.offset_poly(blk["foot"], 3.0)[0]])
            # perimeter trees + lamps (keep the plaza readable from the streets)
            s, k = 4.0, 0
            while s < inset.L - 2:
                p = inset.at(s)
                z = self.ground_z(blk, p)
                if not self.in_trap_zone(p, 10) and not self.near_landmark(p, 2) and not self.in_pavilion(p, 5.0):
                    if k % 2 == 0 and which == 1:
                        self.put("K_tree_park", (p[0], p[1], z), rng.uniform(0, 6.28), (1.0, 1.0, rng.uniform(0.9, 1.1)),
                                 rng.random(), d)
                    elif k % 2 == 0:
                        self.put("K_tree", (p[0], p[1], z), rng.uniform(0, 6.28), (1.15, 1.15, 1.25), rng.random(), d)
                    else:
                        self.put("K_lamp_street", (p[0], p[1], z), rng.uniform(0, 6.28), d=d)
                k += 1
                s += 11.0 if which == 0 else 9.0
            centre = lm[["clocktower", "planetree", "mosque"][which]]
            if which == 1:
                x, y, yaw_d, sc_ = LANDMARKS["planetree"]
                self.put("K_tree_plane", (x, y, self.ground_z(blk, (x, y)) + 0.65 * sc_), math.radians(yaw_d + 20),
                         (PLANE_TREE_SCALE,) * 3, 0.5, d)
            if which == 2:   # the old precinct, across E_37 from the mosque now: a neighbourhood meydan
                self.precinct_meydan(blk, d)
                continue
            # tea garden / café tables in a ring round the landmark
            r0 = 15.0 if which == 0 else 11.0
            n = 10 if which == 0 else 8
            for i in range(n):
                a = 2 * math.pi * i / n + rng.uniform(-0.15, 0.15)
                r = r0 + rng.uniform(-1, 2.5)
                p = (centre[0] + math.cos(a) * r, centre[1] + math.sin(a) * r)
                if not G.point_in_poly(p, blk["foot"]) or self.in_pavilion(p):
                    continue
                z = self.ground_z(blk, p)
                yaw = a + math.pi / 2
                self.put("K_tea_table", (p[0], p[1], z), yaw, d=d)
                for side in (-1, 1):
                    q = (p[0] + math.cos(a) * side * 0.75, p[1] + math.sin(a) * side * 0.75)
                    self.put("K_stool", (q[0], q[1], z), yaw + rng.uniform(-0.4, 0.4), d=d)
            if which == 0:
                for a in (0.6, 2.4, 4.1):
                    p = (centre[0] + math.cos(a) * 24, centre[1] + math.sin(a) * 24)
                    if G.point_in_poly(p, blk["foot"]) and not self.in_pavilion(p):
                        self.put("K_simit_cart", (p[0], p[1], self.ground_z(blk, p)), a, d=d)
            self.put("K_cat_loaf", (centre[0] + 6.0, centre[1] - 2.0, self.ground_z(blk, centre)), 1.0, d=d)

    def precinct_meydan(self, blk, d):
        """Plane tree with a ring of benches in the middle, a small sebil fountain toward the mosque, a çay
        garden with parasols and a counter, the simit cart, a kids' corner, planters round the edge. Only inside
        the 3 m inset of the square, so nothing reaches the streets."""
        rng = self.rng
        inset = G.offset_poly(blk["foot"], 3.0)
        ok = lambda q, r=0.0: G.point_in_poly(q, inset) and G.dist_to_polyline(q, inset + inset[:1]) > r
        z = lambda q: self.ground_z(blk, q)
        cx = sum(q[0] for q in blk["foot"]) / len(blk["foot"])
        cy = sum(q[1] for q in blk["foot"]) / len(blk["foot"])
        c = (cx, cy)
        self.put("K_tree_plane", (cx, cy, z(c)), rng.uniform(0, 6.28), (PLANE_TREE_SCALE * 0.75,) * 3, 0.5, d)
        for i in range(7):
            a = 2 * math.pi * i / 7
            q = (cx + math.cos(a) * 5.5, cy + math.sin(a) * 5.5)
            if ok(q, 1.0):
                self.put("K_bench", (q[0], q[1], z(q)), a + math.pi / 2, d=d)   # backs to the tree trunk
        mx, my = LANDMARKS["mosque"][:2]
        u = norm((mx - cx, my - cy))
        side = (-u[1], u[0])
        xs, ys = [q[0] for q in inset], [q[1] for q in inset]
        cand = [(x_, y_) for x_ in [min(xs) + 1.0 * i for i in range(int(max(xs) - min(xs)) + 1)]
                for y_ in [min(ys) + 1.0 * j for j in range(int(max(ys) - min(ys)) + 1)]
                if ok((x_, y_), 2.2) and math.hypot(x_ - cx, y_ - cy) > 7.5]
        taken = [c]
        def spot(dirv, clear):
            """The free candidate furthest along dirv (unit, from the tree), clear of what is placed."""
            best = None
            for q in cand:
                if not ok(q, clear) or any(math.hypot(q[0] - t[0], q[1] - t[1]) < clear + 2.5 for t in taken):
                    continue
                sc_ = (q[0] - cx) * dirv[0] + (q[1] - cy) * dirv[1] - 0.15 * math.hypot(q[0] - cx, q[1] - cy)
                if best is None or sc_ > best[0]:
                    best = (sc_, q)
            if best:
                taken.append(best[1])
                return best[1]
        q = spot(u, 3.0)   # sebil toward the mosque
        if q:
            self.extras.append(("sebil", q, z(q)))
        for nm, dirv, cl in (("K_tea_counter", side, 2.0), ("K_simit_cart", (-side[0], -side[1]), 1.5),
                             ("K_playground", (-u[0], -u[1]), 2.8)):
            q = spot(dirv, cl)
            if q:
                self.put(nm, (q[0], q[1], z(q)), math.atan2(cy - q[1], cx - q[0]) - math.pi / 2, d=d)
        for i in range(6):   # çay garden round the counter's side
            q = spot((side[0] * 0.8 + u[0] * 0.6 * (1 if i % 2 else -1), side[1] * 0.8 + u[1] * 0.6 * (1 if i % 2 else -1)), 1.2)
            if not q:
                continue
            self.put("K_tea_table", (q[0], q[1], z(q)), 0.0, d=d)
            self.put(["K_parasol_red", "K_parasol_green"][i % 2], (q[0], q[1], z(q)), 0.0, d=d)
            for sgn in (-1, 1):
                self.put("K_stool", (q[0] + sgn * 0.8, q[1], z(q)), rng.uniform(0, 6.28), d=d)
        line = Line(inset + inset[:1])
        s_ = 3.0
        while s_ < line.L - 2:   # planters with the odd pot cluster round the edge
            q = line.at(s_)
            if not self.in_trap_zone(q, 8):
                self.put("K_planter", (q[0], q[1], z(q)), rng.uniform(0, 6.28), d=d)
            s_ += 7.5

    # ---------------- courtyards: trees, small annexes, tanks (the overview showed empty voids) ----------------
    def courtyards(self):
        rng = self.rng
        boxes = Grid(20.0)
        for b in self.bldgs:
            c = (sum(q[0] for q in b["poly"]) / 4, sum(q[1] for q in b["poly"]) / 4)
            boxes.add(c, b["poly"])
        for blk in self.blocks:
            if blk["outer"] or blk["square"] or self.is_terrace(blk):
                continue
            foot = [q[:2] for q in blk["foot"]]
            loop = foot + [foot[0]]
            xs, ys = [q[0] for q in foot], [q[1] for q in foot]
            d = blk["district"]
            y = min(ys) + 4
            while y < max(ys):
                x = min(xs) + 4
                while x < max(xs):
                    p = (x + rng.uniform(-2.5, 2.5), y + rng.uniform(-2.5, 2.5))
                    x += 7.5
                    if not G.point_in_poly(p, foot) or G.dist_to_polyline(p, loop) < 11.5:
                        continue
                    if any(G.point_in_poly(p, poly) for _, poly in boxes.near(p, 25)):
                        continue
                    if any(G.point_in_poly(p, k) for k in G.KEEP_OUT):   # stadium bowl, palace grounds, parks
                        continue
                    z = self.ground_z(blk, p)
                    r = rng.random()
                    if r < 0.5:
                        k = rng.uniform(0.9, 1.35)
                        self.put("K_tree", (p[0], p[1], z), rng.uniform(0, 6.28), (k, k, k), rng.random(), d)
                    elif r < 0.72 and d != "meydan":
                        i = min(range(len(foot)), key=lambda j: (foot[j][0] - p[0]) ** 2 + (foot[j][1] - p[1]) ** 2)
                        u = norm((foot[(i + 1) % len(foot)][0] - foot[i][0], foot[(i + 1) % len(foot)][1] - foot[i][1]))
                        c = rng.choice(COLOURS)
                        yaw = math.atan2(u[1], u[0])
                        Pf = self.frame((p[0] - u[0] * 2, p[1] - u[1] * 2), u, 1.0, 0.55, z)
                        self.put(f"K_ground_w4_{c}", Pf(0, 0, 0), yaw, (1, 0.55, 1), rng.random(), d)
                        self.put("K_roof_hip_w4", Pf(0, 0, GF), yaw, (1, 0.55, 1), rng.random(), d)
                        poly = [Pf(0, 0, 0)[:2], Pf(4, 0, 0)[:2], Pf(4, D, 0)[:2], Pf(0, D, 0)[:2]]
                        self.col.append((poly, z - 1.5, z + GF, d))
                        boxes.add(p, poly)
                    elif r < 0.8:
                        self.put("K_water_tank", (p[0], p[1], z), rng.uniform(0, 6.28), d=d)
                        self.put(rng.choice(POTS), (p[0] + 1.6, p[1] + 0.4, z), 0.0, d=d)
                y += 7.5

    def is_terrace(self, blk):
        """Sahil block opened by the sea-view corridor (bespoke.build_courtyards paves it, same test)."""
        return blk["district"] == "sahil" and bool(blk["core"]) and \
            self.in_corridor([q[:2] for q in blk["core"]] + [q[:2] for q in blk["foot"]], 12.0)

    def sea_terrace(self):
        """The corridor-opened sahil block: a paved café terrace / park on the plateau behind its stone retaining
        wall. Ivy over the wall, two stairs up from the sidewalks, tea tables and benches looking down the
        corridor to the sea, park trees only off the view axis, pots along the wall top."""
        if not self.corridors:
            return
        rng = self.rng
        cl = self._cl_grid()
        (ax, ay), (bx, by), hw = self.corridors[0]
        cu = norm((bx - ax, by - ay))
        for blk in self.blocks:
            if blk["outer"] or blk["square"] or not self.is_terrace(blk):
                continue
            core = blk["core"]
            n = len(core)
            cx = sum(q[0] for q in core) / n
            cy = sum(q[1] for q in core) / n
            d = blk["district"]
            # low wall top (bespoke.TERRACE_WALL): a teal railing along it, potted flowers on the coping now and then,
            # ivy spilling over here and there
            for i in range(n):
                p, q = core[i], core[(i + 1) % n]
                L_ = math.hypot(q[0] - p[0], q[1] - p[1])
                if L_ < 0.3:
                    continue
                u = ((q[0] - p[0]) / L_, (q[1] - p[1]) / L_)
                inward = left(u) if dot(left(u), (cx - p[0], cy - p[1])) > 0 else (-left(u)[0], -left(u)[1])
                x_ax = (inward[1], -inward[0])   # local +y = inward, so the module faces out over the sidewalk
                yaw = math.atan2(x_ax[1], x_ax[0])
                if not self.in_corridor([((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)]):
                    continue
                k = max(1, round(L_ / 4.0))
                for j in range(k):
                    a_ = (p[0] + (q[0] - p[0]) * j / k + inward[0] * 0.15, p[1] + (q[1] - p[1]) * j / k + inward[1] * 0.15)
                    zt = p[2] + (q[2] - p[2]) * (j + 0.5) / k + CH + TW + 0.12
                    self.put("K_quay_rail_4", (a_[0], a_[1], zt), math.atan2(u[1], u[0]), (L_ / k / 4.0, 1, 1), d=d)
                    m = (a_[0] + (q[0] - p[0]) / k / 2, a_[1] + (q[1] - p[1]) / k / 2)
                    r = rng.random()
                    if r < 0.3:
                        self.put("K_ivy", (m[0] - inward[0] * 0.17, m[1] - inward[1] * 0.17, zt - 0.02), yaw, d=d)
                    elif r < 0.6:
                        self.put(rng.choice(["K_pot_a", "K_pot_b"]), (m[0] + inward[0] * 0.25, m[1] + inward[1] * 0.25, zt),
                                 0.0, d=d)
                self.put("K_quay_rail_end", (q[0] + inward[0] * 0.15, q[1] + inward[1] * 0.15, q[2] + CH + TW + 0.12), 0.0,
                         (0.55, 0.55, 1.0), d=d)
            # terrace furniture on a grid inside the core
            foot2 = [q[:2] for q in core]
            loop = foot2 + [foot2[0]]
            zc = sum(q[2] for q in core) / n + CH
            xs, ys = [q[0] for q in foot2], [q[1] for q in foot2]
            y = min(ys) + 2.6
            yaw_sea = math.atan2(cu[0], -cu[1])   # benches: front (-y) toward the sea
            # string lights round the terrace on timber poles just inside the wall corners
            poles = []
            for q in core:
                v = (cx - q[0], cy - q[1])
                lv = math.hypot(*v) or 1.0
                poles.append((q[0] + v[0] / lv * 0.9, q[1] + v[1] / lv * 0.9))
            for i, pp in enumerate(poles):
                qq = poles[(i + 1) % n]
                Lp = math.hypot(qq[0] - pp[0], qq[1] - pp[1])
                if Lp < 3.0:
                    continue
                self.put("K_festoon_pole", (pp[0], pp[1], zc), 0.0, d=d)
                self.put("K_festoon_10", (pp[0], pp[1], zc + 3.25), math.atan2(qq[1] - pp[1], qq[0] - pp[0]), (Lp / 10.0, 1, 1), d=d)
            for i in range(0, n // 2, 2):   # and a few strings criss-crossing over the tables (more alias into a band)
                pp, qq = poles[i], poles[(i + n // 2) % n]
                Lp = math.hypot(qq[0] - pp[0], qq[1] - pp[1])
                if Lp > 4.0:
                    self.put("K_festoon_10", (pp[0], pp[1], zc + 3.25), math.atan2(qq[1] - pp[1], qq[0] - pp[0]),
                             (Lp / 10.0, 1, 1.4), d=d)
            # the çay counter at the back of the terrace (landward), facing the sea
            pts_in = [(x_, y_) for x_ in range(int(min(xs)), int(max(xs)) + 1) for y_ in range(int(min(ys)), int(max(ys)) + 1)
                      if G.point_in_poly((x_, y_), foot2) and G.dist_to_polyline((x_, y_), loop) > 3.0]
            counters = []
            if pts_in:   # one at the landward back, one on the side street's flank, where the street sees it
                c1 = min(pts_in, key=lambda q: dot(cu, (q[0] - ax, q[1] - ay)) + 0.3 * abs(cross(cu, (q[0] - ax, q[1] - ay))))
                c2 = max(pts_in, key=lambda q: abs(cross(cu, (q[0] - ax, q[1] - ay))))
                counters = [c1] + ([c2] if math.hypot(c2[0] - c1[0], c2[1] - c1[1]) > 8 else [])
                for c_ in counters:
                    self.put("K_tea_counter", (c_[0], c_[1], zc), yaw_sea, d=d)
            par = ["K_parasol_red", "K_parasol_blue", "K_parasol_green"]
            while y < max(ys):
                x = min(xs) + 3.0
                while x < max(xs):
                    pt = (x + rng.uniform(-0.8, 0.8), y + rng.uniform(-0.8, 0.8))
                    x += 3.6
                    if not G.point_in_poly(pt, foot2) or G.dist_to_polyline(pt, loop) < 1.8:
                        continue
                    if any(math.hypot(pt[0] - c_[0], pt[1] - c_[1]) < 3.2 for c_ in counters):
                        continue
                    lat = abs(cross(cu, (pt[0] - ax, pt[1] - ay)))
                    r = rng.random()
                    if lat > 6.5 and r < 0.12:
                        self.put("K_tree_park", (pt[0], pt[1], zc), rng.uniform(0, 6.28),
                                 (1.0, 1.0, rng.uniform(0.85, 1.05)), rng.random(), d)
                    elif r < 0.12:   # on the view axis: planters split the plaza into café rooms
                        self.put("K_planter", (pt[0], pt[1], zc), yaw_sea, d=d)
                    elif r < 0.78:
                        self.put("K_tea_table", (pt[0], pt[1], zc), yaw_sea, d=d)
                        if rng.random() < 0.7:
                            self.put(par[int(pt[0] * 7 + pt[1] * 3) % 3], (pt[0], pt[1], zc), 0.0, d=d)
                        for k in (-0.85, 0.85):
                            self.put("K_stool", (pt[0] + cu[1] * k, pt[1] - cu[0] * k, zc), yaw_sea + rng.uniform(-0.4, 0.4),
                                     d=d)
                    elif r < 0.84:
                        self.put("K_bench", (pt[0], pt[1], zc), yaw_sea, d=d)
                    elif r < 0.92:
                        self.put(rng.choice(POTS), (pt[0], pt[1], zc), rng.uniform(0, 6.28), d=d)
                    elif r < 0.95:
                        self.put(rng.choice(["K_cat_sit", "K_cat_loaf", "K_cat_sit_white"]), (pt[0], pt[1], zc),
                                 rng.uniform(0, 6.28), d=d)
                    else:
                        self.put("K_simit_cart", (pt[0], pt[1], zc), yaw_sea, d=d)
                y += 3.6

    # ---------------- splitter islands where the four hub avenues meet the roundabout ----------------
    # Their collision is dress_city's COL_landmarks box only: an island box in self.col went through
    # clear_roadways, which pushed its corners out past both curbs into an invisible 0.35 m slab across the avenue.
    def islands_at_hub(self):
        H = self.city.nid["H"]
        for e in self.city.inc[H]:
            if e.speed != "avenue":
                continue
            s = e.ra + 5.0 if e.a == H else e.L - e.rb - 5.0
            p, u = e.pos(s), e.tan(s)
            self.islands.append(((p[0], p[1]), u, 8.0, 1.5, e.z(s)))

    # ---------------- dressed skins on blank walls that face a street or end a street view ----------------
    def _cl_grid(self):
        g = Grid(15.0)
        for e in self.city.edges:
            for s in e.samples(0, e.L, 4.0):
                g.add(e.pos(s), e.id)
        return g

    def skin_exposed(self):
        boxes = Grid(20.0)
        for i, b in enumerate(self.bldgs):
            c = (sum(q[0] for q in b["poly"]) / 4, sum(q[1] for q in b["poly"]) / 4)
            b["c2"] = c
            boxes.add(c, i)
        cl = self._cl_grid()
        targets = {}

        def inside_other(q, me):
            return any(j != me and G.point_in_poly(q, self.bldgs[j]["poly"]) for _, j in boxes.near(q, 30))

        # a) every street view: from each junction, look on along the arriving street; the first wall hit
        #    must be a front (or something dressed)
        self.vista_fixes = 0
        for e in self.city.edges:
            for n in (e.a, e.b):
                s = 0.0 if n == e.a else e.L
                t = e.tan(s)
                dr = (-t[0], -t[1]) if n == e.a else t
                o = self.city.nodes[n][:2]
                best = None
                for _, j in boxes.near((o[0] + dr[0] * 80, o[1] + dr[1] * 80), 100):
                    poly = self.bldgs[j]["poly"]
                    for k in range(4):
                        a, b = poly[k], poly[(k + 1) % 4]
                        w = (b[0] - a[0], b[1] - a[1])
                        den = cross(dr, w)
                        if abs(den) < 1e-9:
                            continue
                        q = (a[0] - o[0], a[1] - o[1])
                        tt, uu = cross(q, w) / den, cross(q, dr) / den
                        if 3.0 < tt < 160 and 0 <= uu <= 1 and (best is None or tt < best[0]):
                            best = (tt, j, k)
                if best and best[2] != 0 and self.bldgs[best[1]]["kind"] not in ("shed", "corner", "pavilion"):
                    targets[(best[1], best[2])] = "vista"
        # b) side walls left bare next to a street (pasaj gaps, row ends, chamfer joints)
        for i, b in enumerate(self.bldgs):
            # a home pavilion's back (wall 2) is blank: on a square edge it can face the next street
            walls = (1, 3) if b["kind"] in ("street", "bg") else (2,) if b["kind"] == "pavilion" and b["fl"] else ()
            poly = b["poly"]
            for k in walls:
                a, c = poly[k], poly[(k + 1) % 4]
                L_ = math.hypot(c[0] - a[0], c[1] - a[1])
                if L_ < 4.5:
                    continue
                u = ((c[0] - a[0]) / L_, (c[1] - a[1]) / L_)
                out = (u[1], -u[0])
                m = ((a[0] + c[0]) / 2 + out[0] * 1.2, (a[1] + c[1]) / 2 + out[1] * 1.2)
                if inside_other(m, i):
                    continue
                near_street = any(math.hypot(q[0] - m[0], q[1] - m[1]) < (22 if b["kind"] == "street" else 14)
                                  for q, _ in cl.near(m, 25))
                if near_street:
                    targets.setdefault((i, k), "side")
                elif self.in_corridor([m], 4.0):
                    targets[(i, k)] = "vista"   # walls looking onto a sea-view corridor are seen head-on
        for (i, k), why in targets.items():
            self.skin(self.bldgs[i], k, rich=why == "vista")
            self.vista_fixes += why == "vista"

    def skin(self, b, k, rich=False):
        """Thin kit facade (ground + upper floors, 0.4 m deep) on wall k of building b, so a party wall or the
        back of a house reads as a dressed front. Same floor count, so cornices line up."""
        poly = b["poly"]
        a, c = poly[k], poly[(k + 1) % 4]
        L_ = math.hypot(c[0] - a[0], c[1] - a[1])
        u = ((c[0] - a[0]) / L_, (c[1] - a[1]) / L_)
        n = left(u)
        fl = b["fl"] if b["fl"] in (2, 3, 4) else 2
        col = b["c"] or self.rng.choice(COLOURS)
        ws = [8] if 6.5 < L_ <= 9.5 else [6] if 4.5 < L_ <= 6.5 else [4] if L_ <= 4.5 else self.widths(L_, "sahil")
        kx = L_ / sum(ws)
        x = 0.0
        yaw = math.atan2(u[1], u[0])
        self.cur_b = b.get("b")
        i0 = len(self.inst)
        # depth: as deep as the building allows behind this wall, so the facade relief (sills, cornices,
        # shutters) is not squashed flat; the module's back part stays inside the building box
        c2 = poly[(k + 2) % 4]
        sy = min(1.0, max(0.04, (math.hypot(c2[0] - c[0], c2[1] - c[1]) - 0.3) / D)) if rich else 0.04
        for W in ws:
            o = (a[0] + u[0] * x - n[0] * 0.06, a[1] + u[1] * x - n[1] * 0.06)
            P = self.frame(o, u, kx, sy, b["z0"])
            if rich:
                vs = [f"K_facade_w{W}_f{fl}_{col}_{v}" for v in "abd" if self.has(f"K_facade_w{W}_f{fl}_{col}_{v}")]
                fac = max(vs, key=lambda nm: self.tris.get(nm, 0)) if vs else f"K_facade_w{W}_f{fl}_{col}_a"
                gnd = f"K_ground_w{W}_{col}_{self.rng.choice('de')}"
            else:
                fac = self.cheap_facade(W, fl, col) if not b["street"] else f"K_facade_w{W}_f{fl}_{col}_{self.rng.choice('ad')}"
                gnd = f"K_ground_w{W}_{col}"
            self.put(gnd if self.has(gnd) else f"K_ground_w{W}_{col}", P(0, 0, 0), yaw, (kx, sy, 1), 0.5, b["d"])
            self.put(fac, P(0, 0, 0), yaw, (kx, sy, 1), 0.5, b["d"])
            if rich:
                for f in range(fl):
                    if self.rng.random() < 0.6:
                        self.put(f"K_dress_floor_w{W}_{self.rng.choice('abc')}", P(0, 0, GF + f * FH), yaw, (kx, 1, 1),
                                 0.5, b["d"])
                    elif self.rng.random() < 0.5:
                        self.put("K_pot_hanging", P(self.rng.choice(WX[W]), 0, GF + f * FH + 2.1), yaw, d=b["d"])
                if W >= 6 and fl >= 2 and self.rng.random() < 0.6:
                    self.put(self.rng.choice(["K_cumba_a", "K_cumba_b"]), P(self.rng.choice(WX[W]), 0, GF), yaw,
                             (1, 1, 1), 0.5, b["d"])
            x += W * kx
        # a skin is the wall the street sees (its own colour / quoins): it stays in the mid LOD tier, where the
        # mid box's plain side wall would otherwise swap in
        self.mid_keep.update(range(i0, len(self.inst)))
        self.end_bldg()
        self.skins += 1

    def depth_at(self, p, n, blk):
        """Free depth from a front point along the inward normal n (half the block width for inner blocks)."""
        if blk["outer"]:
            return L.LOTS[G.district_at(p)][1]
        foot = blk["foot"]
        best = 60.0
        q0 = (p[0] + n[0] * 0.5, p[1] + n[1] * 0.5)
        for i in range(len(foot)):
            a, b = foot[i - 1], foot[i]
            dseg = (b[0] - a[0], b[1] - a[1])
            den = cross(n, dseg)
            if abs(den) < 1e-9:
                continue
            w = (a[0] - q0[0], a[1] - q0[1])
            t = cross(w, dseg) / den
            u = cross(w, n) / den
            if t > 0 and 0 <= u <= 1:
                best = min(best, t + 0.5)
        return best / 2 if best < 40 else best - 10

    def piece(self, pc, blk):
        line = pc["line"]
        mid = line.at(line.L / 2)
        d = G.district_at(mid)
        pins = []
        for pl in self.places:
            if pl["edge"] != pc["edge"]:
                continue
            dist, s = line.project(pl["front"])
            if dist > 4.5:
                continue
            if pl["kind"] == "shop":
                pins.append((s, SHOP_W[pl["shop"]], ("shop", pl)))
            elif pl["kind"] == "home":
                pins.append((s, 6 if d != "carsi" else 4, ("home", pl)))
            else:
                pins.append((s, 12 if d == "sanayi" else 8, ("work", pl)))
        if d == "sanayi":
            segs = self.layout_sanayi(line, pins)
        else:
            segs = self.layout_piece(line, pins, d)
        self.emit_segments(line, segs, d, blk, chamfer=pc["kind"] == "chamfer")

    def layout_sanayi(self, line, pins):
        Lp = line.L
        pins = sorted(pins, key=lambda p: p[0])
        segs, cur = [], 0.0
        for s, W, pay in pins + [(Lp + 99, 0, None)]:
            a = min(max(cur, s - W / 2), Lp - W) if W else Lp
            gap = a - cur
            x = cur
            while gap > 2.8:
                if gap < 9:
                    w = gap
                    kind = ("kit", min((4, 6, 8), key=lambda q: abs(q - w)))
                else:
                    w = min(gap, self.rng.choice([10, 12, 14, 16, 8, 6]))
                    if gap - w < 3:
                        w = gap
                    kind = ("shed", None) if w >= 9 else ("kit", min((6, 8), key=lambda q: abs(q - w)))
                if kind[0] == "kit":
                    segs.append((x, x + w, kind[1], None))
                else:
                    segs.append((x, x + w, 0, ("shed", None)))
                x += w
                gap -= w
            if W and a + W <= Lp + 0.5:
                segs.append((a, a + W, 0 if pay[0] == "work" else W, pay))
                cur = a + W
        return segs

    def emit_segments(self, line, segs, d, blk, chamfer=False):
        S = STYLE[d]
        self.prev = {}
        prev_colour = None
        bld = None
        for s0, s1, W, pay in segs:
            a, b = line.at(s0), line.at(s1)
            u = norm((b[0] - a[0], b[1] - a[1]))
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            if length < 2.0 or u == (0.0, 0.0):
                continue
            n = left(u)
            midf = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if blk["outer"]:
                if not (self.covered((midf[0] + n[0] * 1.2, midf[1] + n[1] * 1.2))
                        or self.covered((midf[0] + n[0] * 3.5, midf[1] + n[1] * 3.5))) and not (pay and pay[0] == "shop"):
                    continue  # B's pasajlar, stair lanes and edge gaps stay open (a named shop still gets its front)
            elif any(math.hypot(midf[0] + n[0] * 2 - gx, midf[1] + n[1] * 2 - gy) < gr for gx, gy, gr in L.GAPS):
                continue  # inner blocks: only the authored pocket gaps (B's lots there are just partitions)
            if self.in_corridor([a, b, (a[0] + n[0] * D, a[1] + n[1] * D), (b[0] + n[0] * D, b[1] + n[1] * D)]):
                continue
            if self.near_landmark(midf) or self.near_landmark((midf[0] + n[0] * 8, midf[1] + n[1] * 8)):
                continue
            z0 = max(a[2], b[2]) + CH
            dep = min(D, max(4.0, self.depth_at(midf, n, blk)))
            if blk["outer"]:
                dep = max(dep, D)
            if pay and pay[0] in ("work", "shed") or W == 0:
                self.shed(a, u, length, dep, z0, d, pay)
                bld = None
                continue
            if W not in (4, 6, 8):
                W = 4
            sx, sy = length / W, dep / D
            # building = 1..2 modules sharing colour, floors, roof
            if bld is None or bld["left"] <= 0 or pay:
                c = self.pick_colour(midf, (prev_colour,))
                fl = self.rng.choice(S["fl"])
                bld = dict(c=c, fl=fl, hip=self.rng.random() < S["hip"], tint=self.rng.random(),
                           left=1 if (d in ("meydan", "sahil") and self.rng.random() < 0.45) else 0,
                           shop=self.rng.random() < S["shop"])
                if chamfer:
                    bld["fl"] = max(fl, 3)
            else:
                bld["left"] -= 1
            prev_colour = bld["c"]
            self.colours.add(midf, bld["c"])
            gtype = "res"
            tag = None
            if pay and pay[0] == "shop":
                gtype, tag = "shop", pay[1]["shop"]
            elif pay and pay[0] == "home":
                gtype = "res"
            elif d == "meydan" and self.on_square(midf) and W in SQUARE_FOOD:
                gtype, tag = "deco", self.rng.choice(SQUARE_FOOD[W])
            elif d == "sahil" and self.on_quay(midf) and not chamfer and self.rng.random() < 0.8:
                opts = [t for t in ("tea", "lokanta", "bufe", "cayocagi", "kebab", "icecream", "bakery", "lahmacun")
                        if SHOP_W[t] == W]
                if opts:
                    gtype, tag = "deco", self.rng.choice(opts)
            elif bld["shop"] and not chamfer:
                opts = [t for t in DECO_SHOPS[d] if SHOP_W[t] == W]
                if opts:
                    gtype, tag = "deco", self.rng.choice(opts)
            self.cur_place = pay[1] if pay and pay[0] in ("shop", "home") else None
            self.module(a, u, W, sx, sy, z0, d, bld, gtype, tag, line, s0, s1, blk)
            self.cur_place = None

    def module(self, a, u, W, sx, sy, z0, d, bld, gtype, tag, line, s0, s1, blk):
        rng = self.rng
        yaw = math.atan2(u[1], u[0])
        P = self.frame(a, u, sx, sy, z0)
        c, n_fl, t = bld["c"], bld["fl"], bld["tint"]
        sc = (sx, sy, 1.0)
        self.begin_bldg([P(0, 0, 0), P(W, 0, 0), P(W, D, 0), P(0, D, 0)], d, (W, n_fl, c, P(0, 0, 0), yaw, sc, t),
                        shop=gtype in ("shop", "deco"))
        named = self.cur_place
        if named:
            self.storefronts[named["i"]] = dict(o=P(0, 0, 0), u=u, w=W * sx, kind="shop" if gtype == "shop" else "home",
                                                door=DOOR[W] * sx)
        # ground floor
        if gtype in ("shop", "deco"):
            nm = f"K_shop_w{W}_{tag}" + ("_n" if named and self.has(f"K_shop_w{W}_{tag}_n") else "")
            self.put(nm, P(0, 0, 0), yaw, sc, t, d)
        elif named:
            gv = "_b" if rng.random() < 0.5 else ""   # door at DOOR[W]: the name plate goes over it
            self.prev["gv"] = gv
            self.put(f"K_ground_w{W}_{c}{gv}", P(0, 0, 0), yaw, sc, t, d)
        else:
            # rotate the residential ground floor: plain / plinth / garage / plain door / small shop / shuttered
            # shop, never the neighbour's
            g = f"K_ground_w{W}_{c}"
            opts = [("", 2), ("_b", 2.0), ("_c", 1.2), ("_d", 2.2), ("_e", 1.6), ("_f", 1.6)]
            opts = [(v, w) for v, w in opts if v != self.prev.get("gv") and (v == "" or self.has(g + v))]
            r = rng.random() * sum(w for _, w in opts)
            for gv, w in opts:
                r -= w
                if r <= 0:
                    break
            self.prev["gv"] = gv
            self.put(g + gv, P(0, 0, 0), yaw, sc, t, d)
            if gv in ("_c", "_d", "_e", "_f"):
                gtype = "plain"  # own door / shopfront / garage: no grilles or ground dressing over it
            elif rng.random() < 0.5:   # bare plinths read procedural: a tag sprayed under a window, over the plinth
                ax = rng.choice([a for k_, a in GROUND_WINS[W]])
                self.put(f"K_graffiti_{rng.choice('ab')}", P(ax, -0.07, 0.12), yaw, (0.45, 1.0, 0.5), d=d)
        var = self.facade_var(W, n_fl, c, d)
        self.prev["var"] = var
        self.put(f"K_facade_w{W}_f{n_fl}_{c}_{var}", P(0, 0, 0), yaw, sc, t, d)
        top = GF + n_fl * FH
        hip = bld["hip"]
        roof = self.roof_name(W, hip)
        self.put(roof, P(0, 0, top), yaw, sc, t, d)
        if roof == f"K_roof_flat_w{W}":
            if rng.random() < 0.55:
                self.put("K_water_tank", P(W * 0.3, 3.5, top), yaw + rng.choice([0, math.pi / 2]), d=d)
            if rng.random() < 0.4:
                self.put("K_antenna", P(W * 0.65, 6.0, top), yaw, d=d)
        elif rng.random() < 0.25:
            rng.uniform(-0.6, 0.6)   # (keeps the rng stream) no dish on pitched roofs: it floated off the slope
        for k in range(int(W * sx / 2) + 1):
            self.fronts.add(P(min(W, k * 2 / sx), 0, 0)[:2], (c, z0 + top, d))
        poly = [P(0, 0, 0)[:2], P(W, 0, 0)[:2], P(W, D, 0)[:2], P(0, D, 0)[:2]]
        self.col.append((poly, z0 - 1.5, z0 + top, d))
        self.add_bldg(poly, z0, n_fl, top, "street", d, True, c)
        # facade dressing: only street fronts are dressed
        S = STYLE[d]
        busy = set()
        pc = self.prev.get("cumba")
        p_cumba = S["cumba"] * ((0.6 if d == "mahalle" else 0.35) if pc else 1.0)
        cumba = None
        if named:
            busy |= {(ax, 0) for ax in WX[W]}   # the name board / blade band over the ground floor stays clear
        if var != "c" and W >= 6 and rng.random() < p_cumba:
            ax = rng.choice(WX[W])
            opts = [nm for nm in ("K_cumba_a", "K_cumba_b", "K_cumba_c") if nm != pc and (nm != "K_cumba_c" or (n_fl >= 3 and not named))]
            cumba = rng.choice(opts)
            if cumba == "K_cumba_c":
                self.put(cumba, P(ax, 0, GF), yaw, (1, 1, 1), t, d)
                busy |= {(ax, 0), (ax, 1)}
            else:
                f = 0 if rng.random() < 0.6 else rng.choice(list(range(min(n_fl, 3))))   # first floor first
                if named:
                    f = max(1, f) if n_fl > 1 else -1
                if f < 0:
                    cumba = None
                if cumba:
                    self.put(cumba, P(ax, 0, GF + f * FH), yaw, (1, 1, 1), t, d)
                    busy.add((ax, f))
        elif not named and var != "c" and W == 4 and n_fl >= 3 and pc != "K_cumba_d" and rng.random() < p_cumba:
            cumba = "K_cumba_d"
            self.put(cumba, P(2.0, 0, GF + FH * rng.choice([0, 1])), yaw, (1, 1, 1), t, d)
            busy.add((2.0, 1))
        self.prev["cumba"] = cumba
        if rng.random() < S["balc"]:
            fl_b = [f for f in range(n_fl) if not any((ax, f) in busy for ax in WX[W])]
            if fl_b:
                ax = rng.choice(WX[W])
                rows = rng.sample(fl_b, min(len(fl_b), rng.choice([1, 1, 2])))
                for f in rows:
                    nm = "K_balcony_w4_c" if (W == 8 and rng.random() < 0.4) else rng.choice(["K_balcony_w3_a",
                                                                                          "K_balcony_w3_b"])
                    self.put(nm, P(ax, 0, GF + f * FH), yaw, (1, 1, 1), t, d)
                    busy.add((ax, f))
        pd = {"mahalle": 0.42, "carsi": 0.38, "sahil": 0.3, "meydan": 0.25, "sanayi": 0.2}[d]
        for f in range(n_fl):
            if any((ax, f) in busy for ax in WX[W]) and (W < 8 or (named and f == 0)):
                continue
            if rng.random() < pd:
                if var == "c":
                    nm = f"K_dress_floor_alt_w{W}_{rng.choice('ab')}"
                else:
                    nm = f"K_dress_floor_w{W}_{rng.choice('abc')}"
                if self.has(nm) and nm != self.prev.get(("dress", f)):
                    self.put(nm, P(0, 0, GF + f * FH), yaw, (sx, 1, 1), t, d)
                    self.prev[("dress", f)] = nm
            elif rng.random() < 0.45:
                ax = rng.choice(WX[W])
                side = rng.choice((-1, 1))
                self.put("K_ac", P(ax + side * rng.uniform(0.95, 1.25), 0, GF + f * FH + rng.uniform(0.4, 2.2)),
                         yaw, d=d)
            if rng.random() < (0.4 if d in ("mahalle", "meydan") else 0.18) and self.has("K_pot_hanging"):
                self.put("K_pot_hanging", P(rng.choice(WX[W]) + rng.uniform(-0.8, 0.8), 0,
                                            GF + f * FH + rng.uniform(1.9, 2.5)), yaw, d=d)
        if d in ("mahalle", "carsi", "meydan", "sahil") and rng.random() < (0.5 if d == "mahalle" else 0.33):
            lf = rng.choice([0, 0, 1, min(2, n_fl - 1)])   # low enough to read from the chase camera
            if named:
                lf = max(1, min(lf, n_fl - 1))
            self.put("K_laundry_w3", P(max(0.3, WX[W][0] - 1.4), 0, GF + FH * lf + 0.25), yaw,
                     (min(1.0, (W - 0.6) / 3) * sx, 1, 1), t, d)
        if rng.random() < 0.33 and not self.prev.get("swag"):
            zz = rng.choice([GF - 0.15, GF + FH - 0.2, GF + 2 * FH - 0.2] if not named else [GF + FH - 0.2]) + rng.uniform(-0.1, 0.6)
            self.put("K_wire_wall_8", P(0, 0, min(zz, top - 0.8)), yaw, (W * sx / 8, 1, 1), t, d)
            self.prev["swag"] = True
        else:
            self.prev["swag"] = False
        if rng.random() < 0.35:
            self.put("K_drainpipe_h10", P(0.12 if rng.random() < 0.5 else W - 0.12, 0, 0), yaw, (1, 1, top / 10), t, d)
        # ground-level dressing
        if gtype == "res":
            r = rng.random()
            if r < 0.45:
                nm = f"K_dress_ground_w{W}_{rng.choice('ab')}"
                if nm == self.prev.get("dg"):
                    nm = nm[:-1] + ("a" if nm.endswith("b") else "b")
                self.put(nm, P(0, 0, 0), yaw, (sx, 1, 1), t, d)
                self.prev["dg"] = nm
            else:
                self.prev["dg"] = None
                if r < 0.8:
                    for kind, a_ in GROUND_WINS[W]:
                        if rng.random() < 0.6:
                            self.put("K_grille", P(a_, 0, 1.0), yaw, d=d)
                if rng.random() < 0.5 and not named:
                    self.put("K_lamp_wall", P(DOOR[W] + rng.choice((-0.85, 0.85)) + rng.uniform(-0.1, 0.1), 0,
                                              rng.uniform(2.8, 3.2)), yaw, d=d)
            if d in ("mahalle", "carsi", "sahil") and rng.random() < 0.55:
                self.plants(P, DOOR[W] + rng.choice((-1.0, 1.0)), yaw, d)
            if rng.random() < 0.18:
                self.put(rng.choice(["K_cat_sit", "K_cat_sit_white", "K_cat_loaf"]),
                         P(DOOR[W] - 0.25 + rng.uniform(-0.3, 0.3), -0.35, 0.0), yaw + rng.uniform(-0.8, 0.8), d=d)
            door_s = s0 + DOOR[W] * sx
            drop = z0 - (line.at(door_s)[2] + CH)
            if drop > 0.22:
                self.put("K_steps_3", P(DOOR[W], 0, -drop), yaw, (1, 1, min(2.5, drop / 0.48)), d=d)
                if d != "sanayi" and rng.random() < 0.7:   # pots on the step ends
                    for k in (-1, 1):
                        if rng.random() < 0.75:
                            self.put(rng.choice(POTS), P(DOOR[W] + k * 0.5, -0.5, -drop + min(2.5, drop / 0.48) * 0.16),
                                     rng.uniform(0, 6.28), d=d)
        elif gtype == "plain":
            if d in ("mahalle", "carsi", "sahil") and rng.random() < 0.4:
                self.plants(P, rng.uniform(0.6, W - 0.6), yaw, d)
            if rng.random() < 0.12:
                self.put(rng.choice(["K_cat_sit", "K_cat_sit_white", "K_cat_loaf"]),
                         P(rng.uniform(0.5, W - 0.5), -0.4, 0.0), yaw + rng.uniform(-0.8, 0.8), d=d)
        elif gtype == "shop":
            if not named:
                word, icon = SHOP_SIGN[tag]
                if tag == "grocer" and "Greengrocer" in str(self._pin_name(line, s0, s1)):
                    word = "manav"
                self.put(f"K_blade_{word}", P(0.2, 0, 3.75), yaw, d=d)
                self.put(f"K_sign_{icon}", P(W - 0.25, 0, 4.6), yaw, d=d)
            else:
                self.trade_goods(P, W, yaw, d, tag)
            if rng.random() < 0.5:
                self.plants(P, rng.uniform(0.4, W - 0.4), yaw, d)
        elif gtype == "deco":
            if DECO_ICON[tag]:
                self.put(f"K_sign_{rng.choice(DECO_ICON[tag])}", P(rng.choice([0.25, W - 0.25]), 0,
                                                                   rng.uniform(3.9, 4.5)), yaw, d=d)
            if tag in DECO_WORD and rng.random() < (0.9 if d == "meydan" else 0.55) and self.has(f"K_blade_{DECO_WORD[tag]}"):
                self.put(f"K_blade_{DECO_WORD[tag]}", P(0.2, 0, 3.75), yaw, d=d)
            if tag in NO_AWNING and d in ("meydan", "sahil"):
                aw = 5 if W >= 6 else 3
                self.put(f"K_awning_w{aw}_{rng.choice(AWNING_COLS)}", P((W - aw) / 2, 0, 3.3), yaw, d=d)
            spill = d == "carsi" and not self.in_trap_zone(P(W / 2, -1.0, 0))
            if spill and tag in ("hali", "baharat", "kunduraci", "terzi", "bufe", "kuyumcu"):
                # wall rail of goods beside / over the shop door (hangs below the rail)
                rail = {"hali": "K_rail_carpets_4", "kunduraci": "K_rail_bags_3", "terzi": "K_rail_bags_3"}.get(
                    tag, rng.choice(["K_rail_lamps_3", "K_rail_bags_3"]))
                rl = 4.0 if rail.endswith("_4") else 3.0
                if rl <= W * sx - 0.4:
                    self.put(rail, P(min(0.2, W - rl / sx), -0.02, 3.25), yaw, (1, 1, 1), d=d)
            if spill and tag == "baharat":
                self.put("K_sacks", P(W * 0.3, -0.9, 0), yaw, d=d)
                self.put("K_sacks", P(W * 0.7, -0.9, 0), yaw + rng.uniform(-0.3, 0.3), d=d)
            elif d == "carsi" and rng.random() < 0.75:
                for k in range(rng.randint(1, 3)):
                    self.put(rng.choice(["K_crate_stand", "K_bucket_flowers", "K_crate_orange", "K_crate_green",
                                         "K_crate_red"]), P(rng.uniform(0.5, W - 0.5), -rng.uniform(0.5, 1.0), 0),
                             yaw + rng.uniform(-0.25, 0.25), d=d)
            if tag in ("tea", "lokanta") and d in ("meydan", "sahil", "carsi", "mahalle"):
                for k in range(1 if W == 4 else 2):
                    x = W * (0.3 + 0.4 * k)
                    self.put("K_tea_table", P(x, -1.35, 0), yaw, d=d)
                    self.put("K_stool", P(x - 0.8, -1.35, 0), yaw + rng.uniform(-0.5, 0.5), d=d)
                    self.put("K_stool", P(x + 0.8, -1.4, 0), yaw + rng.uniform(-0.5, 0.5), d=d)
            if tag == "bufe" and self.has("K_freezer") and rng.random() < 0.7:
                self.put("K_freezer", P(W - 0.8, -0.6, 0), yaw, d=d)
        if not named and rng.random() < (0.35 if d == "carsi" else 0.12):
            ic = rng.choice(["tea", "coffee", "fish", "simit", "bread", "doner", "scissors", "spool"])
            self.put(f"K_sign_{ic}", P(rng.choice([0.25, W - 0.25]), 0, rng.uniform(4.0, 5.2)), yaw, d=d)
        self.end_bldg()

    TRADE_GOODS = {"kebab": ["K_chairs_plastic_b"], "lahmacun": ["K_crate_stack", "K_chairs_plastic_a"],
                   "bakery": ["K_crate_stack", "K_aframe_simit"], "grocer": ["K_crate_stand", "K_crate_orange", "K_crate_green"],
                   "icecream": ["K_chairs_plastic_a"], "pharmacy": ["K_planter"], "florist": ["K_bucket_flowers", "K_bucket_flowers"],
                   "electronics": ["K_crate_stack"], "petshop": ["K_sacks"], "stationery": ["K_crate_stand"]}

    def trade_goods(self, P, W, yaw, d, tag):
        """A named shop spills its trade onto the sidewalk (beyond the module's own window goods)."""
        if self.in_trap_zone(P(W / 2, -1.0, 0)):
            return
        rng = self.rng
        goods = self.TRADE_GOODS.get(tag, [])
        for k, nm in enumerate(goods):
            x = 0.9 + k * 1.1
            if x > W - 1.9:
                break
            self.put(nm, P(x, -1.25 - (0.1 if nm.startswith("K_chairs") else 0.0), 0), yaw + rng.uniform(-0.2, 0.2), d=d)

    def plants(self, P, x, yaw, d):
        """A cluster of 2-4 pots / buckets by a door or shop window (instead of one lonely pot)."""
        rng = self.rng
        for k in range(rng.randint(2, 4)):
            self.put(rng.choice(POTS), P(x + rng.uniform(-0.55, 0.55), -rng.uniform(0.25, 0.6), 0),
                     rng.uniform(0, 6.28), d=d)

    def _pin_name(self, line, s0, s1):
        for pl in self.places:
            dist, s = line.project(pl["front"])
            if dist < 4.5 and s0 - 1 <= s <= s1 + 1:
                return pl["name"]
        return ""

    def corner(self, pc):
        P0, u, W = pc["P"], pc["u"], pc["W"]
        d = G.district_at(P0)
        if d == "sanayi" or (pc["outer"] and not self.covered((P0[0] + u[0] * 2 + left(u)[0] * 2,
                                                                  P0[1] + u[1] * 2 + left(u)[1] * 2))):
            return
        n_fl = 3 if W == 6 else 4
        c = self.pick_colour(P0[:2])
        self.colours.add(P0[:2], c)
        t = self.rng.random()
        yaw = math.atan2(u[1], u[0])
        z0 = P0[2] + CH
        Pf = self.frame(P0, u, 1.0, 1.0, z0)
        # corner pieces (chamfer, quoins on both fronts) don't fit a mid box: full detail until the far stand-in
        self.begin_bldg([Pf(0, 0, 0), Pf(W, 0, 0), Pf(W, D, 0), Pf(0, D, 0)], d,
                        (W, n_fl, c, Pf(0, 0, 0), yaw, (1.0, 1.0, 1.0), t), mid=False)
        self.put(f"K_ground_corner_w{W}_{c}", Pf(0, 0, 0), yaw, tint=t, d=d)
        self.put(f"K_corner_w{W}_f{n_fl}_{c}", Pf(0, 0, 0), yaw, tint=t, d=d)
        top = GF + n_fl * FH
        self.put(self.roof_name(W, self.rng.random() < STYLE[d]['hip']), Pf(0, 0, top), yaw, tint=t, d=d)
        for f in range(n_fl):
            if self.rng.random() < 0.4:
                self.put(f"K_dress_floor_w{W}_{self.rng.choice('abc')}", Pf(0, 0, GF + f * FH), yaw, tint=t, d=d)
        poly = [Pf(0, 0, 0)[:2], Pf(W, 0, 0)[:2], Pf(W, D, 0)[:2], Pf(0, D, 0)[:2]]
        self.col.append((poly, z0 - 1.5, z0 + top, d))
        self.add_bldg(poly, z0, n_fl, top, "corner", d, True, c)
        for k in range(0, W + 1, 2):
            self.fronts.add(Pf(k, 0, 0)[:2], (c, z0 + top, d))
        for k in range(0, int(D) + 1, 2):
            self.fronts.add(Pf(0, k, 0)[:2], (c, z0 + top, d))
        self.end_bldg()

    def on_quay(self, p, r=16.0):
        """Front point across the quay avenue from the promenade."""
        for e in self.city.edges:
            if e.quay:
                for s in e.samples(0, e.L, 6.0):
                    q = e.pos(s)
                    if math.hypot(q[0] - p[0], q[1] - p[1]) < r:
                        return True
        return False

    def on_square(self, p, r=18.0):
        """Front point across the street from an open square (the square blocks' kerb polygons)."""
        return any(G.dist_to_polyline(p, [q[:2] for q in blk["curb"]] + [blk["curb"][0][:2]]) < r
                   for blk in self.blocks if blk["square"])

    def sanayi_towers(self):
        """Sanayi streets end on open sky over the low sheds: put a factory chimney or a water tower on the axis
        beyond each street end (off the streets, on land), so every sanayi vista ends on a silhouette."""
        cl = self._cl_grid()
        for e in self.city.edges:
            if e.district != "sanayi":
                continue
            for n, s in ((e.a, 0.0), (e.b, e.L)):
                t = e.tan(s)
                dr = (-t[0], -t[1]) if s == 0.0 else t
                o = self.city.nodes[n]
                for dist in (38, 50, 62, 76):
                    q = (o[0] + dr[0] * dist, o[1] + dr[1] * dist)
                    if G.in_water(q) or cl.near(q, 13.0) or self.in_corridor([q]) or self.near_landmark(q, 10):
                        continue
                    if G.district_at(q) != "sanayi" or any(math.hypot(q[0] - x, q[1] - y) < 55 for x, y, _, _ in self.towers):
                        break
                    kind = "chimney" if len(self.towers) % 2 == 0 else "water_tower"
                    self.towers.append((q[0], q[1], self.land_h(q) - CH, kind))
                    r = 1.8 if kind == "chimney" else 3.2
                    self.col.append(([(q[0] - r, q[1] - r), (q[0] + r, q[1] - r), (q[0] + r, q[1] + r), (q[0] - r, q[1] + r)],
                                     self.land_h(q) - 1.5, self.land_h(q) + 30, "sanayi"))
                    break

    def near_ramp(self, p, r=14.0):
        """The sanayi jump ramp edge: F builds the kicker in code there, so nothing bulky goes near it."""
        for e in self.city.edges:
            if e.ramp:
                for s in e.samples(0, e.L, 4.0):
                    q = e.pos(s)
                    if math.hypot(q[0] - p[0], q[1] - p[1]) < r + e.h:
                        return True
        return False

    def shed(self, a, u, length, dep, z0, d, pay, street=True):
        """Sanayi frontage (or a workshop ground floor elsewhere), all from kit modules: K_shed units (clad on
        every side), boards and icons on the sign band, yard walls with graffiti, clutter on the sidewalk."""
        rng = self.rng
        place = pay[1] if pay and pay[0] == "work" else None
        kind = place["kind"] if place else "shed"
        yaw = math.atan2(u[1], u[0])
        n = left(u)
        if d != "sanayi":
            self.garage(a, u, length, dep, z0, d, kind, place)
            return
        dep = min(max(dep, 8.0), 18.0)
        sy = min(1.4, max(0.7, dep / 12.0))
        ws, rem = [], length
        if place:
            ws = [min((6, 8, 10, 12), key=lambda w: abs(w - length))]
        else:
            while rem > 3.5:
                c = [w for w in (6, 8, 10, 12) if w <= rem + 1.0 and (rem - w < 0.5 or rem - w >= 5.0)]
                w = rng.choice(c) if c else min((6, 8, 10, 12), key=lambda q: abs(q - rem))
                ws.append(w)
                rem -= w
        ws = ws or [6]
        kx = length / sum(ws)
        yard = rng.randrange(1, len(ws)) if street and not place and len(ws) >= 2 and rng.random() < 0.7 else -1
        x = 0.0
        prev_c = self.prev.get("shed_c")
        for i, w in enumerate(ws):
            o = (a[0] + u[0] * x, a[1] + u[1] * x, z0)
            P = self.frame(o, u, kx, sy, z0)
            x += w * kx
            poly = [P(0, 0, 0)[:2], P(w, 0, 0)[:2], P(w, 12, 0)[:2], P(0, 12, 0)[:2]]
            front = P(w / 2, -1.0, 0)
            busy = self.in_trap_zone(front) or self.near_ramp(front)
            recent = self.shed_hist[-3:]
            combos = [(c, st_) for c in CORR for st_ in (["open"] if place else ["open", "half", "half", "closed", "closed"])
                      if c != prev_c and (w, c, st_) not in recent]
            col, st = rng.choice(combos) if combos else (rng.choice([c for c in CORR if c != prev_c]), "half")
            prev_c = col
            self.begin_bldg(poly, d)
            if i == yard:
                self.yard(P, w, kx, col, yaw, d, busy)
                self.col.append(([P(0, -0.1, 0)[:2], P(w, -0.1, 0)[:2], P(w, 0.1, 0)[:2], P(0, 0.1, 0)[:2]],
                                 z0 - 1.5, z0 + 5.1, d))
                self.end_bldg()
                continue
            self.shed_hist.append((w, col, st))
            self.put(f"K_shed_w{w}_{col}_{st}", P(0, 0, 0), yaw, (kx, sy, 1.0), rng.random(), d)
            if place:
                self.storefronts[place["i"]] = dict(o=P(0, 0, 0), u=u, w=w * kx, kind="shed", door=0.0)
            if street:
                word = None if place else (rng.choice([w_ for w_ in SANAYI_SIGNS if w_ not in self.sign_hist[-2:]])
                                                           if rng.random() < 0.6 else None)
                if word:
                    self.sign_hist.append(word)
                if word:
                    self.put(f"K_ssign_{word}", P(w / 2, -0.05, 4.25), yaw, d=d)
                if word and rng.random() < 0.65 or place:
                    ic = SIGN_ICON.get(word or WORK_SIGN.get(kind, "sanayi"), "wrench")
                    self.put(f"K_sicon_{ic}_hang", P(0.15, 0, 3.75), yaw, d=d)
                if w == 8 and rng.random() < 0.6:
                    self.put(f"K_poster_{rng.randrange(4)}", P(5.6, -0.03, rng.uniform(0.9, 1.4)), yaw, d=d)
                if not busy:
                    self.shed_clutter(P, w, yaw, d, kind if place else "shed")
            top = 6.0
            self.col.append((poly, z0 - 1.5, z0 + top, d))
            self.add_bldg(poly, z0, 0, top, "shed", d, street)
            self.fronts.add(P(w / 2, 0, 0)[:2], ("shed", z0 + top, d))
            self.end_bldg()
        self.prev["shed_c"] = prev_c

    def shed_clutter(self, P, w, yaw, d, kind):
        rng = self.rng
        if kind == "mechanic":
            self.put("K_car_lift", P(w * 0.4, 0.9, 0), yaw, d=d)
            self.put("K_tyre_stack", P(w - 0.6, -0.6, 0), rng.uniform(0, 6.28), d=d)
            self.put("K_engine_block", P(w * 0.75, -0.8, 0), yaw + rng.uniform(-0.4, 0.4), d=d)
            return
        if kind == "dealer":
            self.put(rng.choice(["K_kamyonet_white", "K_kamyonet_blue"]), P(w / 2, -1.35, 0), yaw, d=d)
            return
        for k in range(rng.choice([0, 1, 1, 2, 3])):
            nm = rng.choice(YARD_PROPS)
            self.put(nm, P(rng.uniform(0.8, w - 0.8), -rng.uniform(0.6, 1.0), 0), yaw + rng.uniform(-0.5, 0.5), d=d)
        r = rng.random()
        if r < 0.25:
            self.put(rng.choice(["K_kamyonet_white", "K_kamyonet_blue"]), P(w / 2, -1.35, 0), yaw, d=d)
        elif r < 0.5:   # the workers' tea table by the shutter
            x = rng.uniform(1.2, w - 1.2)
            self.put("K_tea_table", P(x, -1.1, 0), yaw, d=d)
            for k in (-0.85, 0.85):
                self.put("K_stool", P(x + k, -1.15, 0), yaw + rng.uniform(-0.5, 0.5), d=d)
        if rng.random() < 0.4:
            self.put("K_tyre_stack", P(rng.choice([0.6, w - 0.6]), -0.5, 0), rng.uniform(0, 6.28), d=d)

    def yard(self, P, w, kx, col, yaw, d, busy):
        """A walled storage yard between two sheds: corrugated (or chain-link) front with graffiti, a container
        and pallets inside."""
        rng = self.rng
        if rng.random() < 0.7:
            self.put(f"K_corr_wall_{col}_l8", P(0, 0, 0), yaw, (w * kx / 8, 1, 1), rng.random(), d)
            self.put(f"K_graffiti_{rng.choice('ab')}", P(rng.uniform(1.6, w - 1.6), -0.11, rng.uniform(0.3, 0.9)), yaw, d=d)
            if rng.random() < 0.5:
                self.put("K_posters_wall", P(rng.uniform(1.4, w - 1.4), -0.11, 0.6), yaw, d=d)
        else:
            for k in range(int(round(w / 4))):
                self.put("K_fence_chain_4", P(k * 4, 0, 0), yaw, (kx, 1, 1), d=d)
        self.put(f"K_container_{rng.choice(['blue', 'rust'])}", P(w / 2, 6.5, 0), yaw + rng.uniform(-0.15, 0.15), d=d)
        for k in range(rng.randint(1, 3)):
            self.put(rng.choice(["K_pallet_stack", "K_oil_drums", "K_tyre_stack_low", "K_pallet"]),
                     P(rng.uniform(1.0, w - 1.0), rng.uniform(1.5, 3.5), 0), rng.uniform(0, 6.28), d=d)

    def garage(self, a, u, length, dep, z0, d, kind, place=None):
        """Workshop outside the sanayi: garage-door ground floor (K_ground_*_c) under two kit floors, with its
        OTO TAMIR / GARAJ / GALERI board over the door."""
        rng = self.rng
        W = 8 if length > 7 else 6
        sx, sy = length / W, min(dep, D) / D
        c = self.pick_colour(a[:2])
        self.colours.add(a[:2], c)
        n_fl = 2
        yaw = math.atan2(u[1], u[0])
        P = self.frame(a, u, sx, sy, z0)
        t = rng.random()
        poly = [P(0, 0, 0)[:2], P(W, 0, 0)[:2], P(W, D, 0)[:2], P(0, D, 0)[:2]]
        mech = kind == "mechanic" and self.has(f"K_shop_w{W}_mechanic")
        self.begin_bldg(poly, d, (W, n_fl, c, P(0, 0, 0), yaw, (sx, sy, 1), t), shop=mech)
        if mech:   # the neighbourhood mechanic: open bay, car with its bonnet up, tyres, oil cans (one kit module)
            self.put(f"K_shop_w{W}_mechanic", P(0, 0, 0), yaw, (sx, sy, 1), t, d)
        else:
            self.put(f"K_ground_w{W}_{c}_c", P(0, 0, 0), yaw, (sx, sy, 1), t, d)
        self.put(f"K_facade_w{W}_f{n_fl}_{c}_{self.facade_var(W, n_fl, c, d)}", P(0, 0, 0), yaw, (sx, sy, 1), t, d)
        top = GF + n_fl * FH
        self.put(self.roof_name(W, True), P(0, 0, top), yaw, (sx, sy, 1), t, d)
        if place:
            self.storefronts[place["i"]] = dict(o=P(0, 0, 0), u=u, w=W * sx, kind="shop", door=0.0)
        if not mech:
            gx = 3.2 if W == 6 else 5.65  # garage-door centre of K_ground_*_c
            self.put(f"K_ssign_{WORK_SIGN.get(kind, 'oto_tamir')}", P(gx, -0.05, 2.8), yaw, d=d)
            self.put(f"K_sicon_{SIGN_ICON[WORK_SIGN.get(kind, 'oto_tamir')]}_hang", P(0.2, 0, 3.4), yaw, d=d)
        front = P(W / 2, -1.0, 0)
        if not mech and not self.in_trap_zone(front):
            self.put("K_tyre_stack", P(0.7, -0.6, 0), rng.uniform(0, 6.28), d=d)
            self.put(rng.choice(["K_oil_drum", "K_jerrycans", "K_tyre_stack_low"]), P(W - 0.9, -0.6, 0),
                     yaw + rng.uniform(-0.4, 0.4), d=d)
        self.col.append((poly, z0 - 1.5, z0 + top, d))
        self.add_bldg(poly, z0, n_fl, top, "street", d, True, c)
        for k in range(int(W * sx / 2) + 1):
            self.fronts.add(P(min(W, k * 2 / sx), 0, 0)[:2], (c, z0 + top, d))
        self.end_bldg()

    # ---------------- background city (outer rows, filler cells, past the railway) ----------------
    def background(self):
        for lt in self.lots:
            if lt["kind"] == "corner" or (lt["kind"] == "row" and lt["row"] == 0):
                continue
            poly = lt["poly"]
            a0, a1, b0 = poly[0], poly[1], poly[3]
            fl_len = math.hypot(a1[0] - a0[0], a1[1] - a0[1])
            dep = math.hypot(b0[0] - a0[0], b0[1] - a0[1])
            if fl_len < 3 or dep < 3:
                continue
            u = norm((a1[0] - a0[0], a1[1] - a0[1]))
            n = left(u)
            if dot(n, (b0[0] - a0[0], b0[1] - a0[1])) < 0:  # make the lot interior lie left of the front
                a0, a1 = a1, poly[0]
                u = (-u[0], -u[1])
            c2 = (sum(p[0] for p in poly) / 4, sum(p[1] for p in poly) / 4)
            d = lt["district"]
            if self.in_corridor(list(poly) + [c2]):
                continue
            if self.near_landmark(c2, 6):
                continue
            # break the carpet: rotate each lot a little about its centre, sometimes leave a garden of trees
            ang = math.radians(self.rng.uniform(-7, 7)) if lt["kind"] in ("filler", "rail") or lt["row"] > 0 else 0.0
            ca, sa = math.cos(ang), math.sin(ang)
            rot = lambda q: (c2[0] + (q[0] - c2[0]) * ca - (q[1] - c2[1]) * sa, c2[1] + (q[0] - c2[0]) * sa + (q[1] - c2[1]) * ca)
            a0, a1 = rot(a0), rot(a1)
            u = (u[0] * ca - u[1] * sa, u[0] * sa + u[1] * ca)
            corners = [a0, a1, (a1[0] + left(u)[0] * dep, a1[1] + left(u)[1] * dep),
                       (a0[0] + left(u)[0] * dep, a0[1] + left(u)[1] * dep)]
            z0 = min(self.land_h(q) for q in corners)
            if lt["kind"] == "filler" and self.rng.random() < 0.1:
                for k in range(self.rng.randint(2, 4)):
                    q = (c2[0] + self.rng.uniform(-7, 7), c2[1] + self.rng.uniform(-7, 7))
                    sc_ = self.rng.uniform(1.0, 1.5)
                    self.put("K_tree", (q[0], q[1], self.land_h(q)), self.rng.uniform(0, 6.28), (sc_, sc_, sc_),
                             self.rng.random(), d)
                continue
            if d == "sanayi" and self.rng.random() < 0.7:
                self.shed((a0[0], a0[1], z0), u, fl_len, min(dep, 18), z0, d, ("shed", None), street=False)
                continue
            ws = self.widths(fl_len, d if d != "sanayi" else "carsi")
            k = fl_len / sum(ws)
            x = 0.0
            fl = self.rng.choice(BG_FLOORS[d])
            for W in ws:
                o = (a0[0] + u[0] * x, a0[1] + u[1] * x)
                c = self.rng.choice(COLOURS)
                if self.rng.random() < 0.6:
                    fl = self.rng.choice(BG_FLOORS[d] + [2, 4])
                t = self.rng.random()
                sy = min(dep, 22.0) / D
                yaw = math.atan2(u[1], u[0])
                P = self.frame(o, u, k, sy, z0)
                self.bg_house(P, W, fl, c, yaw, (k, sy, 1), t, d, 0.35 if d == "meydan" else 0.7)
                x += W * k

    def bg_house(self, P, W, fl, c, yaw, sc, t, d, p_hip):
        """Background house. Far from every street (map-edge filler): the K_lod block alone. Otherwise the cheap
        kit stack with its K_lod stand-in (the game swaps by distance)."""
        top = GF + fl * FH
        poly = [P(0, 0, 0)[:2], P(W, 0, 0)[:2], P(W, D, 0)[:2], P(0, D, 0)[:2]]
        cen = (sum(q[0] for q in poly) / 4, sum(q[1] for q in poly) / 4)
        lod = f"K_lod_w{W}_f{min(4, max(2, fl))}_{c}"
        if self.far_from_streets(cen) and self.has(lod):
            fl = min(4, max(2, fl))
            top = GF + fl * FH
            self.put(lod, P(0, 0, 0), yaw, sc, t, d)
            self.lod_only += 1
        else:
            self.begin_bldg(poly, d, (W, fl, c, P(0, 0, 0), yaw, sc, t))
            gv = self.rng.choice(["_e", "_f", "_e", "_d", ""])
            self.put(f"K_ground_w{W}_{c}{gv}" if self.has(f"K_ground_w{W}_{c}{gv}") else f"K_ground_w{W}_{c}",
                     P(0, 0, 0), yaw, sc, t, d)
            self.put(self.cheap_facade(W, fl, c), P(0, 0, 0), yaw, sc, t, d)
            roof = self.roof_name(W, self.rng.random() < p_hip)
            self.put(roof, P(0, 0, top), yaw, sc, t, d)
        self.col.append((poly, P(0, 0, 0)[2] - 1.5, P(0, 0, 0)[2] + top, d))
        self.add_bldg(poly, P(0, 0, 0)[2], fl, top, "bg", d, False, c)
        self.end_bldg()
        return poly

    def infill(self):
        """Open land left between the edge rows and the filler cells reads as an unfinished map edge from the
        streets: fill it with more background houses (square-ish lots, rotated like the nearby street)."""
        boxes = Grid(20.0)
        for poly, zb, zt, d in self.col:
            c = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
            boxes.add(c, poly)
        net = [p[:2] for p in self.ex["network"]]
        net_l = net + [net[0]]
        land = [p[:2] for p in self.ex["land"]]

        def occupied(p, r):
            for _, poly in boxes.near(p, r + 16):
                if G.point_in_poly(p, poly):
                    return True
                cx = sum(q[0] for q in poly) / len(poly)
                cy = sum(q[1] for q in poly) / len(poly)
                if math.hypot(cx - p[0], cy - p[1]) < r:
                    return True
            return False
        step = 13.0
        ys = [p[1] for p in land]
        xs = [p[0] for p in land]
        y = min(ys) + 8
        while y < max(ys) - 8:
            x = min(xs) + 8
            while x < max(xs) - 8:
                p = (x + self.rng.uniform(-2, 2), y + self.rng.uniform(-2, 2))
                x += step
                if not G.point_in_poly(p, land) or G.point_in_poly(p, net) or G.in_water(p):
                    continue
                if G.dist_to_polyline(p, net_l) < 10.5 or G.dist_to_polyline(p, G.COAST) < 34 or \
                        G.dist_to_polyline(p, L.RAIL) < L.RAIL_W / 2 + 8 or self.in_corridor([p]) or occupied(p, 8.5):
                    continue
                if math.dist(p, (L.FERRY_PIER[0][0], L.FERRY_PIER[0][1])) < 40 or self.near_landmark(p, 10):
                    continue
                d = G.district_at(p)
                # orient like the nearest network edge
                i = min(range(len(net)), key=lambda k: (net[k][0] - p[0]) ** 2 + (net[k][1] - p[1]) ** 2)
                u = norm((net[(i + 1) % len(net)][0] - net[i][0], net[(i + 1) % len(net)][1] - net[i][1]))
                n = left(u)
                W = self.rng.choice([6, 8])
                k = 11.0 / W
                sy = 1.1
                o = (p[0] - u[0] * 5.5 - n[0] * 5.5, p[1] - u[1] * 5.5 - n[1] * 5.5)
                z0 = min(self.land_h(q) for q in ((p[0] - 6, p[1] - 6), (p[0] + 6, p[1] - 6), (p[0] + 6, p[1] + 6),
                                                   (p[0] - 6, p[1] + 6)))
                fl = self.rng.choice(BG_FLOORS[d] + [2, 4])
                u = (u[0] * math.cos(0.1) - u[1] * math.sin(0.1), u[0] * math.sin(0.1) + u[1] * math.cos(0.1)) \
                    if self.rng.random() < 0.5 else u
                n = left(u)
                o = (p[0] - u[0] * 5.5 - n[0] * 5.5, p[1] - u[1] * 5.5 - n[1] * 5.5)
                c = self.rng.choice(COLOURS)
                t = self.rng.random()
                yaw = math.atan2(u[1], u[0])
                P = self.frame(o, u, k, sy, z0)
                poly = self.bg_house(P, W, fl, c, yaw, (k, sy, 1), t, d, 0.7)
                boxes.add(p, poly)
            y += step

    # ---------------- overhead spans ----------------
    def spans(self):
        for e in self.city.edges:
            if e.district not in ("mahalle", "carsi", "meydan", "sahil") or e.quay:
                continue
            dense = e.district in ("mahalle", "carsi", "meydan") and e.speed != "avenue"
            if not dense and self.rng.random() < (0.6 if e.district == "sahil" else 0.2):
                continue
            s = e.ra + self.rng.uniform(4, 9)
            while s < e.L - e.rb - 4:
                p, nl = e.pos(s), left(e.tan(s))
                off = e.h + SW
                pl = (p[0] + nl[0] * off, p[1] + nl[1] * off)
                pr = (p[0] - nl[0] * off, p[1] - nl[1] * off)
                fl = self.fronts.near(pl, 2.2)
                fr = self.fronts.near(pr, 2.2)
                if fl and fr:
                    top = min(min(it[1] for _, it in fl), min(it[1] for _, it in fr))
                    zr = e.z(s)
                    z = top - self.rng.uniform(1.2, 4.0)
                    if z > zr + 6.0:
                        span = math.hypot(pr[0] - pl[0], pr[1] - pl[1])
                        if e.district == "carsi":
                            nm = self.rng.choice(["K_bunting_10", "K_laundry_span_10", "K_bunting_10", "K_wire_span_10_b"])
                        elif e.district == "mahalle":
                            nm = self.rng.choice(["K_laundry_span_10", "K_wire_span_10_b", "K_laundry_span_10",
                                                  "K_bunting_10", "K_wire_span_14"])
                        elif e.district == "meydan":
                            nm = self.rng.choice(["K_wire_span_10", "K_bunting_10", "K_laundry_span_10", "K_wire_span_14",
                                                  "K_bunting_10"])
                        else:
                            nm = self.rng.choice(["K_wire_span_10", "K_bunting_10", "K_wire_span_14"])
                        base = 14.0 if nm.endswith("_14") else 10.0
                        yaw = math.atan2(pl[1] - pr[1], pl[0] - pr[0])
                        self.put(nm, (pr[0], pr[1], z), yaw, (span / base, 1, 1), self.rng.random(), e.district)
                        # mahalle / meydan: a second, skewed wire crossing the first (cables strung corner to corner)
                        if e.district in ("mahalle", "meydan") and self.rng.random() < 0.55:
                            k_ = self.rng.choice((-1, 1)) * self.rng.uniform(3.0, 5.0)
                            t_ = e.tan(s)
                            q0 = (pr[0] - t_[0] * k_, pr[1] - t_[1] * k_)
                            q1 = (pl[0] + t_[0] * k_, pl[1] + t_[1] * k_)
                            sp = math.hypot(q1[0] - q0[0], q1[1] - q0[1])
                            nm2 = self.rng.choice(["K_wire_span_14", "K_wire_span_10_b"])
                            self.put(nm2, (q0[0], q0[1], z + self.rng.uniform(0.6, 1.6)),
                                     math.atan2(q1[1] - q0[1], q1[0] - q0[0]),
                                     (sp / (14.0 if nm2.endswith("_14") else 10.0), 1, 1), self.rng.random(), e.district)
                if dense:
                    s += (self.rng.uniform(8, 12) if e.district != "carsi" else self.rng.uniform(12, 17))                         if (fl and fr) else 3.0
                else:
                    s += self.rng.uniform(12, 20)

    # ---------------- street furniture ----------------
    def street_props(self):
        rng = self.rng
        # named storefronts keep their signs (wall board, blade, side boards, the mechanic's roof board) clear of
        # lamp heads: no lamp within the frontage + 2.5 m of its middle
        sf_mid = [(sf["o"][0] + sf["u"][0] * sf["w"] / 2, sf["o"][1] + sf["u"][1] * sf["w"] / 2, sf["w"] / 2 + 2.5)
                  for sf in self.storefronts.values()]
        for e in self.city.edges:
            d = e.district
            spacing = 26.0 if e.speed == "avenue" else (22.0 if e.speed == "street" else 20.0)
            for side in (1, -1):
                s = e.ra + 4 + (0 if side == 1 else spacing / 2)
                while s < e.L - e.rb - 4:
                    p, tn = e.pos(s), e.tan(s)
                    nl = left(tn)
                    nrm = (nl[0] * side, nl[1] * side)  # away from the road
                    q = (p[0] + nrm[0] * (e.h + 0.45), p[1] + nrm[1] * (e.h + 0.45))
                    if any(math.hypot(q[0] - m[0], q[1] - m[1]) < m[2] for m in sf_mid):
                        s += 3.0   # slide past the storefront
                        continue
                    if not self.in_trap_zone(q) and not (e.quay and side == -1 and False):
                        x_ax = (nrm[1], -nrm[0])  # local x such that local +y = away from the road
                        yaw = math.atan2(x_ax[1], x_ax[0])
                        z = e.z(s) + CH
                        self.put("K_lamp_street", (q[0], q[1], z), yaw, d=d)
                        self.lamp_pts.append(q)
                        # a little street life next to some lamps
                        r = rng.random()
                        q2 = (p[0] + nrm[0] * (e.h + 0.7) + tn[0] * 1.6, p[1] + nrm[1] * (e.h + 0.7) + tn[1] * 1.6)
                        if r < 0.12:
                            self.put("K_trash", (q2[0], q2[1], z), yaw, d=d)
                        elif r < 0.2 and d in ("carsi", "meydan", "sahil"):
                            q3 = (p[0] + nrm[0] * (e.h + 1.3) + tn[0] * 3.5, p[1] + nrm[1] * (e.h + 1.3) + tn[1] * 3.5)
                            self.put("K_simit_cart", (q3[0], q3[1], z), yaw + math.pi / 2, d=d)
                        elif r < 0.27:
                            self.put("K_elecbox", (q2[0], q2[1], z), yaw, d=d)
                        elif r < 0.42:
                            self.put(rng.choice(["K_cat_sit", "K_cat_loaf", "K_cat_sit_white"]), (q2[0], q2[1], z),
                                     rng.uniform(0, 6.28), d=d)
                        # half way to the next lamp: a planted tree pit on the wide streets (meydan, sahil)
                        if d in ("meydan", "sahil") and e.speed != "alley" and not e.quay:
                            sm = s + spacing / 2
                            if sm < e.L - e.rb - 4:
                                pm, tm = e.pos(sm), e.tan(sm)
                                nm_ = left(tm)
                                qm = (pm[0] + nm_[0] * side * (e.h + 0.9), pm[1] + nm_[1] * side * (e.h + 0.9))
                                if not self.in_trap_zone(qm):
                                    k_ = rng.uniform(0.9, 1.2)
                                    self.put("K_tree", (qm[0], qm[1], e.z(sm) + CH), rng.uniform(0, 6.28), (k_, k_, k_),
                                             rng.random(), d)
                                    for j in range(2):
                                        self.put(rng.choice(POTS), (qm[0] + tm[0] * (1.0 + j * 0.6), qm[1] + tm[1] * (1.0 + j * 0.6),
                                                                     e.z(sm) + CH), rng.uniform(0, 6.28), d=d)
                    s += spacing
        # sahil promenade: the sea side of the quay avenue (no buildings): trees, lamps, bollards, tea garden
        for e in self.city.edges:
            if not e.quay:
                continue
            s = e.ra + 3
            k = 0
            while s < e.L - e.rb - 3:
                p, tn = e.pos(s), e.tan(s)
                nl = left(tn)
                sea = (-nl[0], -nl[1])
                probe = (p[0] + sea[0] * 30, p[1] + sea[1] * 30)
                if not G.in_water(probe):
                    sea = nl
                z = e.z(s) + CH
                q = (p[0] + sea[0] * (e.h + 4.5), p[1] + sea[1] * (e.h + 4.5))
                if not G.in_water(q) and not self.in_trap_zone(q, 10):
                    if k % 2 == 0:
                        self.put("K_tree_park", (q[0], q[1], z), rng.uniform(0, 6.28),
                                 (1.0, 1.0, rng.uniform(0.9, 1.1)), rng.random(), "sahil")
                    else:
                        x_ax = (sea[1], -sea[0])
                        yaw = math.atan2(x_ax[1], x_ax[0])
                        r2 = rng.random()
                        if r2 < 0.4:   # tea stand: board + table + stools
                            self.put("K_tea_table", (q[0], q[1], z), yaw, d="sahil")
                            for dx in (-0.9, 0.9):
                                self.put("K_stool", (q[0] + x_ax[0] * dx, q[1] + x_ax[1] * dx, z), yaw, d="sahil")
                            qa = (q[0] + x_ax[0] * 2.2, q[1] + x_ax[1] * 2.2)
                            self.put("K_aframe_tea", (qa[0], qa[1], z), yaw + rng.uniform(-0.4, 0.4), d="sahil")
                        elif k % 6 == 3:   # İETT stop: shelter open to the road, back to the sea
                            self.put("K_bus_shelter", (q[0], q[1], z), yaw, d="sahil")
                        elif r2 < 0.75:   # bench facing the sea
                            self.put("K_bench", (q[0], q[1], z), math.atan2(sea[0], -sea[1]), d="sahil")
                        else:
                            self.put("K_simit_cart", (q[0], q[1], z), yaw, d="sahil")
                    qb = (p[0] + sea[0] * (e.h + 0.5), p[1] + sea[1] * (e.h + 0.5))
                    self.put("K_bollard", (qb[0], qb[1], z), 0.0, d="sahil")
                k += 1
                s += 8.0

    def curb_life(self):
        """Lower-frame life along the kerbs (sidewalk edge, never the carriageway): cats, crates, sacks, simit
        carts, A-frame boards, bins; tyres / drums / jerrycans in the sanayi. Clear of lamps, traps and the ramp."""
        rng = self.rng
        sc_ = ["K_scooter_box", "K_scooter_blue", "K_scooter_white", "K_scooter_mustard", "K_scooter_green_dark"]
        kinds = {
            "mahalle": ["K_cat_sit", "K_cat_loaf", "K_cat_sit_white", "K_crate_orange", "K_crate_green", "K_sacks",
                        "K_trash", "K_bucket_flowers", "K_crate_stand", "K_tup_cart", "K_planter"] + sc_,
            "carsi": ["K_cat_sit", "K_cat_loaf", "K_crate_red", "K_sacks", "K_trash", "K_crate_stand",
                      "K_bucket_flowers"] + sc_,
            "meydan": ["K_simit_cart", "K_aframe_tea", "K_aframe_simit", "K_trash", "K_cat_sit", "K_crate_stand",
                       "K_cat_loaf", "K_bucket_flowers", "K_planter", "K_planter"] + sc_,
            "sahil": ["K_aframe_tea", "K_cat_sit_white", "K_simit_cart", "K_cat_loaf", "K_trash", "K_crate_red",
                      "K_planter"] + sc_[:3],
            "sanayi": ["K_tyre_stack_low", "K_oil_drum", "K_jerrycans", "K_pallet", "K_tyre_stack", "K_trash",
                       "K_oil_drums", "K_cat_sit", "K_scooter_box"],
        }
        # by the house fronts: plastic chair sets, crate stacks, the gas seller's cart (where nothing stands yet)
        wall = {"mahalle": ["K_chairs_plastic_a", "K_chairs_plastic_b", "K_crate_stack", "K_tup_cart", "K_cat_loaf"],
                "carsi": ["K_chairs_plastic_a", "K_crate_stack", "K_chairs_plastic_b"],
                "meydan": ["K_chairs_plastic_a", "K_crate_stack"], "sahil": ["K_chairs_plastic_b", "K_crate_stack"]}
        BLDG = ("K_ground", "K_facade", "K_shop", "K_roof", "K_lod", "K_corner", "K_shed", "K_corr", "K_dress", "K_wire",
                "K_laundry", "K_bunting", "K_cumba", "K_balcony", "K_ac", "K_drainpipe", "K_pot_hanging", "K_sign",
                "K_blade", "K_lamp_wall", "K_dish", "K_antenna", "K_water_tank", "K_tree_plane")
        taken = Grid(4.0)
        for it in self.inst:
            if not it[0].startswith(BLDG):
                taken.add(it[1][:2], it[0])
        sf_pts = []
        for sf in self.storefronts.values():   # named storefronts keep a clear sidewalk in front of their signs
            o, u_, w_ = sf["o"], sf["u"], sf["w"]
            sf_pts.append((o[0] + u_[0] * w_ / 2, o[1] + u_[1] * w_ / 2, w_ / 2 + 1.5))
        for e in self.city.edges:
            d = e.district
            if d not in wall:
                continue
            for side in (1, -1):
                s = e.ra + rng.uniform(4, 12)
                while s < e.L - e.rb - 4:
                    p, tn = e.pos(s), e.tan(s)
                    nl = left(tn)
                    nrm = (nl[0] * side, nl[1] * side)
                    s += rng.uniform(11, 20)
                    q = (p[0] + nrm[0] * (e.h + SW - 0.75), p[1] + nrm[1] * (e.h + SW - 0.75))
                    front = (p[0] + nrm[0] * (e.h + SW), p[1] + nrm[1] * (e.h + SW))
                    fr = self.fronts.near(front, 2.5)
                    if not fr or any(it[0] == "shed" for _, it in fr) or self.in_trap_zone(q) or taken.near(q, 1.6) \
                            or any(math.hypot(q[0] - x, q[1] - y) < r for x, y, r in sf_pts):
                        continue
                    nm = rng.choice(wall[d])
                    x_ax = (nrm[1], -nrm[0])
                    yaw = math.atan2(x_ax[1], x_ax[0]) + rng.uniform(-0.4, 0.4)
                    self.put(nm, (q[0], q[1], e.z(s) + CH), yaw, d=d)
                    taken.add(q, nm)
        for e in self.city.edges:
            d = e.district
            if d not in kinds:
                continue
            for side in (1, -1):
                s = e.ra + rng.uniform(3, 9)
                while s < e.L - e.rb - 3:
                    p, tn = e.pos(s), e.tan(s)
                    nl = left(tn)
                    nrm = (nl[0] * side, nl[1] * side)
                    s += rng.uniform(4.5, 8) if d != "sahil" else rng.uniform(7, 11)
                    q = (p[0] + nrm[0] * (e.h + 0.75), p[1] + nrm[1] * (e.h + 0.75))
                    if e.quay and G.in_water((p[0] + nrm[0] * 30, p[1] + nrm[1] * 30)):
                        continue   # the promenade side has its own life
                    if self.in_trap_zone(q) or any(math.hypot(q[0] - a[0], q[1] - a[1]) < 2.2 for a in self.lamp_pts)                             or any(math.hypot(q[0] - x, q[1] - y) < r for x, y, r in sf_pts):
                        continue
                    nm = rng.choice(kinds[d])
                    if nm in ("K_simit_cart", "K_tyre_stack", "K_oil_drums") and (d == "sanayi" and self.near_ramp(q)):
                        continue
                    x_ax = (nrm[1], -nrm[0])
                    yaw = math.atan2(x_ax[1], x_ax[0])
                    if nm.startswith("K_cat"):
                        yaw = rng.uniform(0, 6.28)
                    elif nm.startswith("K_scooter"):   # parked along the kerb, either way round
                        yaw += rng.choice((0.0, math.pi)) + rng.uniform(-0.2, 0.2)
                        q = (p[0] + nrm[0] * (e.h + 0.55), p[1] + nrm[1] * (e.h + 0.55))
                    elif nm == "K_simit_cart":
                        yaw += math.pi / 2
                    else:
                        yaw += rng.uniform(-0.3, 0.3)
                    self.put(nm, (q[0], q[1], e.z(s) + CH), yaw, d=d)
        self.bus_stops()

    def bus_stops(self):
        """İETT stop poles along the avenues and longer streets (plate facing the traffic), clear of lamps,
        traps and the places' fronts."""
        for e in self.city.edges:
            if e.district == "sanayi" or e.quay or e.speed == "alley" or e.L < 60:
                continue
            side = 1 if e.id % 2 else -1
            for s in (e.L * 0.4, e.L * 0.6, e.L * 0.5):
                p, tn = e.pos(s), e.tan(s)
                nl = left(tn)
                nrm = (nl[0] * side, nl[1] * side)
                q = (p[0] + nrm[0] * (e.h + 0.4), p[1] + nrm[1] * (e.h + 0.4))
                if self.in_trap_zone(q) or any(math.hypot(q[0] - a[0], q[1] - a[1]) < 3.0 for a in self.lamp_pts) or \
                        any(math.hypot(q[0] - pl["front"][0], q[1] - pl["front"][1]) < 12 for pl in self.places):
                    continue
                x_ax = (nrm[1], -nrm[0])
                self.put("K_bus_stop", (q[0], q[1], e.z(s) + CH), math.atan2(x_ax[1], x_ax[0]) + math.pi / 2, d=e.district)
                break

    def covered_bazaar(self):
        """The covered çarşı street: K_canopy_fabric_6 bays between B's arcade posts (one bay per 5 m post
        interval, scaled to the post span) and market stalls on the sidewalks between the posts."""
        rng = self.rng
        n_fruit = 0
        for e in self.city.edges:
            if not e.covered:
                continue
            ss = e.samples(e.ra + 2, e.L - e.rb - 2, 5.0)
            for k, (s0, s1) in enumerate(zip(ss, ss[1:])):
                p0, p1 = e.pos(s0), e.pos(s1)
                L_ = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
                u = norm((p1[0] - p0[0], p1[1] - p0[1]))
                self.put("K_canopy_fabric_6_b" if k % 2 else "K_canopy_fabric_6", (p0[0], p0[1], e.z(s0)),
                         math.atan2(u[1], u[0]), (L_ / 6.0, (e.h + 0.6) / 4.0, 1.0), 0.5, "carsi")
                if k % 2 == 0 or rng.random() < 0.35:
                    continue
                sm = (s0 + s1) / 2
                pm, tn = e.pos(sm), e.tan(sm)
                for side in (1, -1):
                    if rng.random() < 0.4:
                        continue
                    nl = left(tn)
                    nrm = (nl[0] * side, nl[1] * side)
                    q = (pm[0] + nrm[0] * (e.h + 1.3), pm[1] + nrm[1] * (e.h + 1.3))
                    if self.in_trap_zone(q) or any(math.hypot(q[0] - a[0], q[1] - a[1]) < 2.5 for a in self.lamp_pts):
                        continue
                    kind = rng.choice(["fruit", "spice", "textile", "spice", "textile"] + (["fruit"] if n_fruit < 5 else []))
                    if kind == "fruit":
                        if n_fruit >= 5:
                            kind = "spice"
                        n_fruit += kind == "fruit"
                    x_ax = (nrm[1], -nrm[0])
                    self.put(f"K_stall_{kind}", (q[0], q[1], e.z(sm) + CH), math.atan2(x_ax[1], x_ax[0]), d="carsi")
                    if rng.random() < 0.5:
                        qs = (q[0] + tn[0] * 2.0 * rng.choice((-1, 1)), q[1] + tn[1] * 2.0 * rng.choice((-1, 1)))
                        self.put("K_sacks", (qs[0], qs[1], e.z(sm) + CH), math.atan2(x_ax[1], x_ax[0]), d="carsi")

    def waterfront(self):
        """Sahil: quay railing along the coast (gaps at the piers), anglers with bait buckets, benches facing the
        sea, kayıks moored in the cove and along the fishing pier, the İSKELE sign + ticket booth at the ferry."""
        rng = self.rng
        z = CH + 0.12
        piers = [(L.FERRY_PIER, 9.5), (L.FISH_PIER, 4.0)]

        def at_pier(p):
            return any(G.dist_to_polyline(p, ln) < w for ln, w in piers)
        coast = G.densify(list(G.COAST), 4.0)
        run, k = [], 0
        for p, q in zip(coast, coast[1:]):
            dx, dy = q[0] - p[0], q[1] - p[1]
            L_ = math.hypot(dx, dy)
            if L_ < 0.5:
                continue
            u = (dx / L_, dy / L_)
            land = left(u)  # the coast runs north -> south with the sea on its right
            o = (p[0] + land[0] * 0.2, p[1] + land[1] * 0.2)
            m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            if at_pier(m) or G.district_at(m) != "sahil" or self.in_corridor([m]):
                if run:
                    self.put("K_quay_rail_end", run[-1], 0.0, d="sahil")
                run = []
                continue
            if not run:
                self.put("K_quay_rail_end", (o[0], o[1], z), 0.0, d="sahil")
            yaw = math.atan2(u[1], u[0])
            self.put("K_quay_rail_4", (o[0], o[1], z), yaw, (L_ / 4.0, 1, 1), d="sahil")
            run.append((o[0] + u[0] * L_, o[1] + u[1] * L_, z))
            k += 1
            r = rng.random()
            if k % 7 == 3 and r < 0.6:
                self.put("K_fisherman", (o[0] + u[0] * 2, o[1] + u[1] * 2, z - 0.12), yaw + rng.uniform(-0.2, 0.2),
                         d="sahil")
                self.put("K_bait_bucket", (o[0] + u[0] * 3.2 + land[0] * 0.7, o[1] + u[1] * 3.2 + land[1] * 0.7, z - 0.12),
                         rng.uniform(0, 6.28), d="sahil")
            elif k % 7 == 6 and r < 0.7:
                b = (o[0] + u[0] * 2 + land[0] * 2.2, o[1] + u[1] * 2 + land[1] * 2.2)
                if not self.in_trap_zone(b, 8):
                    self.put("K_bench", (b[0], b[1], z - 0.12), yaw, d="sahil")
            # kayıks in the cove (coast y 60..150)
            if 60 < m[1] < 150 and k % 5 == 0:
                c = (m[0] - land[0] * 3.4, m[1] - land[1] * 3.4)
                self.put("K_boat_moored", (c[0], c[1], L.WATER_Z), yaw + rng.uniform(-0.15, 0.15), d="sahil")
        if run:
            self.put("K_quay_rail_end", run[-1], 0.0, d="sahil")
        # along the fishing pier (half width 2): boats both sides, a couple of anglers on the deck edge
        (x0, y0), (x1, y1) = L.FISH_PIER
        u = norm((x1 - x0, y1 - y0))
        n = left(u)
        for i, t in enumerate((12.0, 22.0, 34.0, 44.0)):
            side = 1 if i % 2 else -1
            c = (x0 + u[0] * t + n[0] * side * 5.2, y0 + u[1] * t + n[1] * side * 5.2)
            xa = (u[0] * -side, u[1] * -side)  # local +y (mooring line) toward the pier
            self.put("K_boat_moored", (c[0], c[1], L.WATER_Z), math.atan2(xa[1], xa[0]) + rng.uniform(-0.1, 0.1),
                     d="sahil")
        for t, side in ((28.0, 1), (40.0, -1)):
            c = (x0 + u[0] * t + n[0] * side * 1.8, y0 + u[1] * t + n[1] * side * 1.8)
            xa = (u[0] * -side, u[1] * -side)
            self.put("K_fisherman", (c[0], c[1], CH), math.atan2(xa[1], xa[0]), d="sahil")
            self.put("K_bait_bucket", (c[0] + n[0] * -side * 0.8, c[1] + n[1] * -side * 0.8, CH), 0.0, d="sahil")
        # ferry pier root: İSKELE sign + ticket booth on the deck edge, the carriageway left clear
        (x0, y0), (x1, y1) = L.FERRY_PIER
        u = norm((x1 - x0, y1 - y0))
        n = left(u)
        yaw = math.atan2(u[1], u[0])
        for t, side, nm in ((5.0, 1, "K_sign_iskele"), (9.0, -1, "K_ticket_booth"), (16.0, 1, "K_bench"),
                            (21.0, 1, "K_bench")):
            c = (x0 + u[0] * t + n[0] * side * 5.3, y0 + u[1] * t + n[1] * side * 5.3)
            # sign + booth face the land (local -y toward the quay); benches look out to sea
            ry = yaw - math.pi / 2 if nm != "K_bench" else yaw + (math.pi if side == 1 else 0.0)
            self.put(nm, (c[0], c[1], CH), ry, d="sahil")


# Other maps (env MAP_LAYOUT, citygen): assets/raw/map/<MAP>/dress_<MAP>.py overrides the tables above and Planner
# steps that are tied to the original layout (its patch() runs once, here; the original city never takes this path).
if G.MAP:
    import importlib
    import sys
    importlib.import_module(f"dress_{G.MAP}").patch(sys.modules[__name__])


if __name__ == "__main__":
    import collections
    import json
    import os
    man = json.load(open(os.path.join(LT.HERE, "..", "kit", "kit_manifest.json")))["modules"]
    pl = Planner(man.keys(), {k: v["tris"] for k, v in man.items()}).run_all()
    cnt = collections.Counter(i[0] for i in pl.inst)
    tris = sum(man[k]["tris"] * v for k, v in cnt.items() if k in man)
    print("instances", len(pl.inst), "modules", len(cnt), "tris", tris, "col", len(pl.col))
    print(collections.Counter(n for n in pl.notes).most_common(12))
    print(collections.Counter(i[5] for i in pl.inst))
    full = sum(man[i[0]]["tris"] for i in pl.inst if i[6] is not None)
    rest = sum(man[i[0]]["tris"] for i in pl.inst if i[6] is None)
    lodt = sum(man[i[0]]["tris"] for i in pl.lods)
    print("buildings", len(pl.buildings), "with lod", sum(b["lod"] >= 0 for b in pl.buildings), "lod-only", pl.lod_only,
          "| tris building-full", full, "lod", lodt, "unowned", rest)
