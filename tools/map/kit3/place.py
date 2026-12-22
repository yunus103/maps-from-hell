"""Moves the shipped map from the K_ kit to the painted P_ kit: every house, shop, name board and street prop.

python tools/map/kit3/place.py [--source DIR] [--dest DIR] [--homes=12,34]     (default: public/map/besiktas in place)

Reads a map whose houses still are K_ modules (a map that was already moved is refused: run it from a K_ copy again) and
writes the tiles, city_layout.json, far.json and the manifest. The result depends on the input alone. Heights, footprints,
road graph and the delivery places' fronts stay as they are; houses that stood inside each other go or get less deep, and
their collision with them. --homes: buildings that must not be shops.
check_place.py measures the result.

Frame of a front: x along it from its left end as the street sees it, `out` towards the street, z up from the datum.
"""
import argparse
import hashlib
import inspect
import itertools
import json
import math
import pickle
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen
import lib
from lib import DEPTH, FH, GF, SKIRT

sys.path.insert(0, str(lib.HERE.parent))
import street_rules
from core import srgb
from touch_lib import ROOT, City, Glb
from touch_roads import pieces, put as put_mesh

CELL = .05
UNIT = [1, 1, 1]


def rnd(*key):
    """The same number 0..1 for the same key, whatever ran before."""
    return int.from_bytes(hashlib.blake2b(repr(key).encode(), digest_size=6).digest(), 'big') / 2 ** 48


def pick(weights, *key):
    """A key of {key: weight}."""
    total, r = sum(weights.values()), rnd(*key)
    for k, w in weights.items():
        r -= w / total
        if r <= 0:
            return k
    return k


# ---- what a module looks like from the street ------------------------------------------------------------------------------
class Shape:
    """The front of a module on a CELL grid: `out` how far the foremost surface stands before the wall plane (nan: nothing
    there), `wall` bare painted wall, `hole` window panes, doors and shop rooms. boxes: what stands out further than .28 m,
    as (x0, x1, z0, z1, out)."""

    def __init__(s, parts):
        v = np.concatenate([p['v'] for p in parts])
        s.lo, s.hi = v.min(0), v.max(0)
        s.x0, s.z0 = math.floor(s.lo[0] / CELL) * CELL, math.floor(s.lo[2] / CELL) * CELL
        n = round((s.hi[0] - s.x0) / CELL + .5), round((s.hi[2] - s.z0) / CELL + .5)
        s.out, paint, glass = np.full(n, -9.), np.zeros(n), np.zeros(n, bool)
        for p in parts:
            for t in p['t']:
                a, b, c = p['v'][t]
                d = (b[0] - a[0]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[0] - a[0])
                if abs(d) < 1e-5:
                    continue
                i0, i1 = (math.floor((f(a[0], b[0], c[0]) - s.x0) / CELL) for f in (min, max))
                j0, j1 = (math.floor((f(a[2], b[2], c[2]) - s.z0) / CELL) for f in (min, max))
                i, j = np.arange(max(i0, 0), min(i1 + 1, n[0])), np.arange(max(j0, 0), min(j1 + 1, n[1]))
                if not len(i) or not len(j):
                    continue
                X, Z = s.x0 + (i[:, None] + .5) * CELL, s.z0 + (j[None] + .5) * CELL
                u = ((X - a[0]) * (c[2] - a[2]) - (Z - a[2]) * (c[0] - a[0])) / d
                w = ((b[0] - a[0]) * (Z - a[2]) - (b[2] - a[2]) * (X - a[0])) / d
                y = -(a[1] + u * (b[1] - a[1]) + w * (c[1] - a[1]))
                part = s.out[i[0]:i[-1] + 1, j[0]:j[-1] + 1]
                hit = (u >= 0) & (w >= 0) & (u + w <= 1) & (y > part)
                part[hit] = y[hit]
                paint[i[0]:i[-1] + 1, j[0]:j[-1] + 1][hit] = p['w'][t].mean()
                glass[i[0]:i[-1] + 1, j[0]:j[-1] + 1][hit] = p['mat'] in ('glass', 'shop')
        s.out[s.out < -8] = np.nan
        with np.errstate(invalid='ignore'):
            s.wall = (paint > .3) & (np.abs(s.out) < .055)
            s.hole = glass | (s.out < -.03) | np.isnan(s.out)
        s.boxes = s.stand_out()

    def stand_out(s):
        from scipy.ndimage import label
        out = []
        z = s.z0 + (np.arange(s.out.shape[1]) + .5) * CELL
        for band in (z < 2.05, z >= 2.05):     # goods on the pavement below the awning
            lab, n = label((np.nan_to_num(s.out, nan=-1) > .28) & band[None], np.ones((3, 3)))
            for k in range(1, n + 1):
                i, j = np.nonzero(lab == k)
                if len(i) > 8:
                    out.append(tuple(round(float(q), 3) for q in (s.x0 + i.min() * CELL, s.x0 + (i.max() + 1) * CELL, s.z0 + j.min() * CELL, s.z0 + (j.max() + 1) * CELL, s.out[i, j].max())))
        return out


class Kit:
    """All modules: Shapes of what makes up a front, bounds and triangle counts of everything."""

    def __init__(s):
        items = gen.build()
        import grounds
        import shops
        import street
        import uppers
        s.doors, s.sockets, s.trade_of, s.styles = grounds.DOORS, shops.SOCKETS, shops.TRADE_OF, uppers.STYLES
        s.balcony = {f'P_up_{k}': any(q['t'] == 'b' for q in v['st'][0]) for k, v in uppers.SPEC.items()}      # on the first floor
        s.trades, s.names = list(shops.T), defaultdict(list)
        s.wood = {f'P_sh_w{w}_{t}_{v}': srgb((q | (shops.B.get(t, {}) if v == 'b' else {}))['wood']) for t, q in shops.T.items() for w in lib.WIDTHS for v in 'ab'}
        for n, t in s.trade_of.items():
            if t:
                s.names[t].append(n)
        s.swap = defaultdict(list)
        for new, old in street.REPLACES.items():
            for k in old:
                s.swap[k].append(new)
        near = {n: p for n, d, p in items if d and p}
        s.tris = {n + ('' if d else '~'): sum(len(q['t']) for q in p) for n, d, p in items}
        s.box = {n: (np.min([q['v'].min(0) for q in p], 0), np.max([q['v'].max(0) for q in p], 0)) for n, p in near.items()}
        key = hashlib.md5(b''.join(q['v'].tobytes() + q['w'].tobytes() for p in near.values() for q in p) + inspect.getsource(Shape).encode()).hexdigest()
        cache = Path(tempfile.gettempdir()) / f'mfh_shapes_{key}.pickle'
        if cache.exists():
            s.shape = {}
            for n, d in pickle.loads(cache.read_bytes()).items():       # plain dicts: place and check_place both read them
                s.shape[n] = Shape.__new__(Shape)
                s.shape[n].__dict__.update(d)
        else:
            s.shape = {n: Shape(p) for n, p in near.items() if n.startswith(('P_up', 'P_gr', 'P_sh', 'P_side'))}
            cache.write_bytes(pickle.dumps({n: h.__dict__ for n, h in s.shape.items()}))
        s.variants = {}
        s.roofs = {n: p for n, p in near.items() if n.startswith('P_roof')}

    def prop_box(s, name):
        """Footprint and height of a P_ prop, as box_of."""
        lo, hi = s.box[name]
        return lo[0], hi[0], -hi[1], -lo[1], hi[2]

    def of(s, prefix):
        """The variants of a module that exist."""
        if prefix not in s.variants:
            s.variants[prefix] = [n for n in s.box if re.fullmatch(prefix + '[a-z]', n)]
        return s.variants[prefix]


# ---- boxes in the world ----------------------------------------------------------------------------------------------------
class Boxes:
    """Upright boxes on any footprint: which of them reach into another?"""
    SIZE = 8

    def __init__(s):
        s.all, s.aabb, s.grid = [], [], defaultdict(set)

    def cells(s, a):
        return [(x, z) for x in range(int(a[0] // s.SIZE), int(a[2] // s.SIZE) + 1) for z in range(int(a[1] // s.SIZE), int(a[3] // s.SIZE) + 1)]

    @staticmethod
    def around(quad):
        x, z = [p[0] for p in quad], [p[1] for p in quad]
        return min(x), min(z), max(x), max(z)

    def add(s, quad, y0, y1, *tag):
        a = s.around(quad)
        for c in s.cells(a):
            s.grid[c].add(len(s.all))
        s.all.append((np.asarray(quad, float), y0, y1, *tag))
        s.aabb.append(a)

    def hits(s, quad, y0, y1, reach=.03):
        """Boxes that share more than `reach` with this one."""
        a = s.around(quad)
        for i in sorted({i for c in s.cells(a) for i in s.grid.get(c, ())}):
            b, q = s.aabb[i], s.all[i]
            if q[1] < y1 - reach and q[2] > y0 + reach and b[0] < a[2] and a[0] < b[2] and b[1] < a[3] and a[1] < b[3] and street_rules.depth(np.asarray(quad), q[0]) > reach:
                yield q


class Front:
    """One facade: origin o (x, z) and datum y, yaw, metres along it; W the module width it is made of."""

    def __init__(s, p, r, width, floors, b=None, d=None, kind='main'):
        s.p, s.r, s.w, s.f, s.b, s.d, s.kind = p, r, width, floors, b, d, kind
        s.W = min(lib.WIDTHS, key=lambda k: abs(math.log(width / k)))
        s.sx, s.y, a = width / s.W, p[1], 2 * math.atan2(r[1], r[3])
        s.a, s.o, s.u, s.n = a, np.array([p[0], p[2]]), np.array([math.cos(a), -math.sin(a)]), np.array([math.sin(a), math.cos(a)])
        s.up, s.ground, s.units = None, None, []       # ground: [(module, x of its origin, width scale)]
        s.kerb = None

    def at(s, x, out=0.):
        return s.o + s.u * x + s.n * out

    def quad(s, x0, x1, out0, out1):
        return np.array([s.at(x0, out0), s.at(x1, out0), s.at(x1, out1), s.at(x0, out1)])

    def local(s, q):
        v = np.asarray(q, float) - s.o
        return v @ s.u, v @ s.n

    def stands_out(s, kit, module, x=0., sx=None, z=0.):
        """World boxes of what a module on this front holds out over the street: (quad, y0, y1)."""
        sx = sx or s.sx
        for a, b, c, d, e in kit.shape[module].boxes:
            yield s.quad(x + a * sx, x + b * sx, 0, e), s.y + z + c, s.y + z + d


# ---- reading the K_ map -----------------------------------------------------------------------------------------------------
def size(name):
    return int(re.search(r'_w(\d+)', name)[1])


def flat(rec):
    return rec.get('s', UNIT)[2] < .1


class House:
    def __init__(s, b, parts):
        s.b, s.parts = b, parts
        s.roof, s.lod = (next(((n, r) for n, r in parts if n.startswith(k)), None) for k in ('K_roof', 'K_lod_'))
        s.d = s.roof[1].get('d')
        n, r = s.roof
        s.depth = r.get('s', UNIT)[2]
        w = size(n) * r.get('s', UNIT)[0]
        at_roof = lambda q: math.hypot(q['p'][0] - r['p'][0], q['p'][2] - r['p'][2])
        mine = [(m, q) for m, q in parts if re.match('K_(ground|shop)', m) and at_roof(q) < .5 and abs(q['r'][1] - r['r'][1]) < 1e-3]
        s.shop_name, g = mine[0]
        s.corner = 'corner' in s.shop_name
        floors = round((r['p'][1] - g['p'][1] - GF) / FH)
        s.main = Front(g['p'], g['r'], w, floors, b, s.d)
        s.signed = s.shop_name.startswith('K_shop') or any(m.startswith('K_sign_f') for m, _ in parts)
        s.fronts, s.sides = [s.main], []       # fronts: the main one and full facades on another street
        for m, q in parts:
            if m.startswith('K_ground_w') and q is not g:
                f = Front(q['p'], q['r'], size(m) * q.get('s', UNIT)[0], floors, b, s.d, 'side' if q.get('k') else 'back')
                (s.sides if q.get('k') else s.fronts).append(f)
        x, z = s.main.w / 2, s.depth * DEPTH / 2
        s.centre = s.main.at(x, -z)
        s.shrink = {round(math.degrees(f.a - s.main.a)) % 360 for f in s.fronts[1:]}
        s.top = s.main.y + GF + floors * FH
        s.shop, s.place, s.paint = False, None, None


class Row:
    """A house nobody drives up to: only its stand-in (layout and far.json), or a hut (ground floor and roof)."""

    def __init__(s, name, rec, floors):
        s.name, s.rec, w = name, rec, size(name) * rec.get('s', UNIT)[0]
        s.d, s.main, s.depth = rec.get('d'), Front(rec['p'], rec['r'], w, floors), rec.get('s', UNIT)[2]
        s.centre, s.top, s.b = s.main.at(w / 2, -s.depth * 5), rec['p'][1] + GF + FH * floors, None


# ---- the ground -------------------------------------------------------------------------------------------------------------
def surfaces(city):
    """Heights of whatever one can stand on."""
    out = []
    for k in ('base', *city.visual()):
        g = city.glb(k)
        for name, node in g.nodes():
            if re.match('city_(ground|land|road|sidewalk|courtyards|stairs|piers|quay)|lm_road|lmx_|touch_', name):
                for p in g.prims(node):
                    m = g.read(p)
                    out.append(street_rules.level(m.P[m.I].astype(float), .8))
    return street_rules.Under(np.concatenate(out))


def level(front, under, x):
    """Height of the pavement before the front at x, against its datum (0 where nothing is known)."""
    q = front.at(x, .8)
    y = under.at(*q, front.y, 2.5)
    return 0. if y is None else y - front.y


# ---- paint ------------------------------------------------------------------------------------------------------------------
def mixed(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(srgb(a), srgb(b)))


TONES = dict(          # the pilot's walls, by hue
    coral=[srgb('coral'), mixed('coral', 'peach', .3), mixed('coral', 'rose', .35)],
    peach=[srgb('peach'), mixed('peach', 'cream', .25)],
    mustard=[srgb('mustard'), mixed('mustard', 'ochre', .25), mixed('mustard', 'cream', .25)],
    teal=[srgb('turquoise'), mixed('turquoise', 'sky', .25), mixed('turquoise', 'cream', .18)],
    sage=[mixed('olive', 'cream', .3), mixed(mixed('olive', 'turquoise', .3), 'cream', .25)],
    sky=[srgb('sky'), mixed('sky', 'turquoise', .15), mixed('sky', 'white', .2)],
    rose=[srgb('rose'), mixed('rose', 'cream', .35)],
    pale=[srgb('cream'), mixed('cream', 'yellow', .2), mixed('cream', 'offwhite', .5), mixed('stone', 'cream', .62)],
    ochre=[srgb('sand'), mixed('sand', 'ochre', .35), mixed('ochre', 'cream', .4)],
)
PAINT = dict(
    carsi=dict(coral=12, peach=8, mustard=12, teal=13, sage=6, sky=8, rose=7, pale=20, ochre=14),
    mahalle=dict(coral=10, peach=9, mustard=11, teal=11, sage=7, sky=9, rose=7, pale=22, ochre=14),
    sahil=dict(coral=4, peach=7, mustard=6, teal=5, sage=5, sky=9, rose=6, pale=42, ochre=16),
    meydan=dict(coral=5, peach=7, mustard=7, teal=5, sage=4, sky=8, rose=6, pale=42, ochre=16),
    sanayi=dict(peach=4, sage=8, sky=10, rose=7, pale=45, ochre=26),
)


def paint_hex(rgb):
    """Placement.c: the sRGB hex of the lifted colour (gen.lift)."""
    v = np.clip(rgb, 0, 1) ** gen.LIFT
    s = np.where(v <= .0031308, 12.92 * v, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055)
    r, g, b = (int(q) for q in np.round(s * 255))
    return r << 16 | g << 8 | b


def paint(houses):
    """A hue per house that no neighbour has."""
    solid = Boxes()
    for i, h in enumerate(houses):
        solid.add(h.main.quad(0, h.main.w, 0, -h.depth * DEPTH), h.main.y, h.top, i)
    hue = {}
    for i in sorted(range(len(houses)), key=lambda i: (houses[i].main.p[0], houses[i].main.p[2])):
        h = houses[i]
        q = h.main.quad(-.6, h.main.w + .6, .6, -h.depth * DEPTH - .6)
        near = Counter(hue[t[3]] for t in solid.hits(q, h.main.y - 9, h.top + 9, .01) if t[3] in hue)
        want = PAINT[h.d or 'mahalle']
        free = {k: w for k, w in want.items() if k not in near} or {k: 1 for k in want if near[k] == min(near[j] for j in want)}
        hue[i] = pick(free, 'hue', *h.main.p)
        h.paint = paint_hex(np.array(TONES[hue[i]][int(rnd('tone', *h.main.p) * len(TONES[hue[i]]))]) * (.97 + .05 * rnd('shade', *h.main.p)))
    return Counter(hue.values())


# ---- the delivery places ------------------------------------------------------------------------------------------------------
PLACE_TRADE = dict(kebab='doner', lahmacun='firin', bakery='firin', grocer='bakkal', icecream='dondurma', pharmacy='eczane', florist='cicekci',
                   electronics='elektronik', petshop='oyuncakci', stationery='kitapci')     # petshop: the kit has none, soft toys come closest
BY_NAME = (('manav', 'manav'), ('balık', 'balikci'), ('hırdavat', 'hirdavat'), ('pide', 'firin'))     # the name on the board says more than the tag


def place_trade(place):
    name = place['name']['tr'].lower()
    return next((t for k, t in BY_NAME if k in name), PLACE_TRADE[place['shop']])


SIGN = dict(board=(3.70, 4.62, .2), blade=(.02, .46, 3.65, 5.95), plate=(2.80, 3.20, .8))      # what src/world/signs.ts hangs on a place's front


# ---- trades --------------------------------------------------------------------------------------------------------------------
CAY = .04            # share of tea houses
APART, STREET, SAME_NAME = 30, 45, 120      # m between two shops of one trade, along one street, between two boards of one name
MIX = dict(
    carsi=dict(bakkal=4, manav=6, firin=6, pastane=5, kasap=4, balikci=4, lokanta=8, doner=7, kahve=5, cay=3, berber=4, kuafor=3, terzi=5, kitapci=5,
               eczane=3, baharat=7, cicekci=4, kunduraci=6, hirdavat=4, saatci=4, antikaci=4, oyuncakci=4, elektronik=4, hali=4, giyim=5, dondurma=3, plakci=3),
    meydan=dict(bakkal=5, manav=3, firin=7, pastane=6, balikci=3, lokanta=9, doner=8, kahve=8, cay=3, kitapci=8, eczane=5, cicekci=5, saatci=3,
                elektronik=4, giyim=5, dondurma=6, plakci=3, oyuncakci=3, antikaci=2),
    sahil=dict(bakkal=5, manav=3, firin=6, pastane=5, balikci=7, lokanta=10, doner=5, kahve=8, cay=4, berber=2, kitapci=5, eczane=3, baharat=3, cicekci=5,
               hirdavat=4, antikaci=6, elektronik=2, hali=3, giyim=3, dondurma=6, plakci=2),
    mahalle=dict(bakkal=11, manav=8, firin=9, pastane=4, kasap=6, balikci=2, lokanta=6, doner=3, kahve=4, cay=3, berber=8, kuafor=6, terzi=8, kitapci=4,
                 eczane=4, baharat=5, cicekci=4, kunduraci=5, hirdavat=6, saatci=2, antikaci=4, oyuncakci=3, elektronik=4, hali=2, giyim=3, dondurma=2, plakci=2),
)
MIX['sanayi'] = dict(hirdavat=1, lokanta=1, cay=1)


class Unit:
    """One shop: a stretch of a front with a trade of its own."""

    def __init__(s, front, x, W, house):
        s.front, s.x, s.W, s.house, s.d = front, x, W, house, front.d
        s.w, s.at = W * front.sx, front.at(x + W * front.sx / 2)
        s.trade = s.module = s.name = s.blade = None
        s.fits = {}          # trade: modules that stand clear
        s.edge = s.street = None


class Streets:
    def __init__(s, city):
        s.edges = city['edges']
        rows = [(i, a[0], a[2], b[0], b[2], (a[1] + b[1]) / 2) for i, e in enumerate(s.edges) for a, b in zip(e['pts'], e['pts'][1:])]
        s.t = np.array(rows)

    def of(s, p, n, y):
        """The road edge a front at p looks at, and how far its kerb is."""
        a, d = s.t[:, 1:3], s.t[:, 3:5] - s.t[:, 1:3]
        t = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
        v = a + d * t[:, None] - p
        dist = np.hypot(*v.T)
        dist = dist + 40 * (v @ n < .3 * dist) + 10 * (np.abs(s.t[:, 5] - y) > 6)
        i = dist.argmin()
        e = int(s.t[i, 0])
        return e, s.edges[e].get('name') or e, dist[i] - s.edges[e]['width'] / 2


def assign(units, limit):
    """A trade and a name for every unit (no name where all of its trade hang near by); returns the units without a trade."""
    near = [[] for _ in units]          # (other unit, distance, same street)
    from scipy.spatial import cKDTree
    P = np.array([u.at for u in units])
    for i, j in cKDTree(P).query_pairs(SAME_NAME):
        d, same = math.dist(P[i], P[j]), units[i].street == units[j].street
        near[i].append((j, d, same))
        near[j].append((i, d, same))
    used, count, by_d = Counter(u.trade for u in units if u.trade), Counter(u.name for u in units if u.name), Counter(u.d for u in units)
    share = {d: sum(MIX[d].values()) for d in MIX}
    want = Counter()
    for d, n in by_d.items():
        for t, w in MIX[d].items():
            want[t] += n * w / share[d]

    def allowed(i):
        """{trade: names still free here}"""
        u, taken, seen = units[i], set(), set()
        for j, d, same in near[i]:
            o = units[j]
            if o.trade and d < (STREET if same else APART):
                taken.add(o.trade)
            if o.name:
                seen.add(o.name)
        out = {}
        for t in u.fits:
            if t in taken or t == 'cay' and used['cay'] >= limit:
                continue
            out[t] = [n for n in KIT.names[t] if n not in seen]
        return out

    def give(i, choice):
        u = units[i]
        mix = MIX[u.d]
        t = min(choice, key=lambda t: ((used[t] + 1) / max(want[t], .5) + 3 * (not choice[t]) + .9 * (t not in mix) + .5 * rnd('trade', *u.at, t)) / (1 + .08 * mix.get(t, 0)))
        u.trade, u.name = t, min(choice[t], key=lambda n: (count[n], rnd('name', *u.at, n)), default=None)
        used[t] += 1
        count[u.name] += 1

    def clear(i):
        used[units[i].trade] -= 1
        count[units[i].name] -= 1
        units[i].trade = units[i].name = None

    todo = {i for i, u in enumerate(units) if not u.trade}
    fixed = set(range(len(units))) - todo
    order = [rnd('order', *u.at) for u in units]
    options = {i: allowed(i) for i in todo}
    failed = Counter()
    for _ in range(20 * len(units)):
        if not todo:
            break
        i = min(todo, key=lambda i: (len(options[i]), order[i]))
        if not options[i]:        # make room: take one trade away from the few neighbours that hold it here
            failed[i] += 1
            if failed[i] > 8:
                todo.discard(i)
                continue
            best = None
            for t in units[i].fits:
                if t == 'cay':
                    continue
                for n in (*KIT.names[t], None):
                    foes = {j for j, d, same in near[i] if units[j].trade == t and d < (STREET if same else APART) or n and units[j].name == n}
                    if not foes & fixed:
                        cost = len(foes) + .8 * (n is None) + sum(failed[j] for j in foes) + rnd('swap', i, t, n, failed[i])
                        if best is None or cost < best[0]:
                            best = cost, t, n, foes
            if not best:
                todo.discard(i)
                continue
            for j in best[3]:
                clear(j)
                todo.add(j)
            units[i].trade, units[i].name = best[1:3]
            used[best[1]] += 1
            count[best[2]] += 1
            changed = {i, *best[3]}
        else:
            give(i, options[i])
            changed = {i}
        todo.discard(i)
        for c in changed:
            for j in (c, *(j for j, _, _ in near[c])):
                if j in todo:
                    options[j] = allowed(j)
        if units[i].trade == 'cay' and used['cay'] >= limit:
            options = {j: allowed(j) for j in todo}
    return [i for i, u in enumerate(units) if not u.trade]


# ---- the pass --------------------------------------------------------------------------------------------------------------------
KIT = None
STYLE = dict(carsi=dict(timber=5, plain=2, stone=2), mahalle=dict(timber=5, plain=3, stone=1.6), sahil=dict(timber=1.6, plain=1.6, stone=5),
             meydan=dict(timber=1.6, plain=1.4, stone=5), sanayi=dict(timber=1, plain=5, stone=1))
CROWN = {'K_tree': (1.15, 2.3, 4.7), 'K_tree_park': (1.7, 3.0, 6.6), 'K_tree_plane': (2.6, 4.0, 9.2)}     # radius that may not reach a cumba, from, to
FIXED = ('K_lamp_street', 'K_tree', 'K_bus', 'K_elecbox', 'K_bench', 'K_stall', 'K_kamyonet', 'K_container', 'K_festoon', 'K_shed', 'K_corr', 'touch_',
         'K_parasol', 'K_sign_iskele', 'K_simit_cart', 'K_tup_cart', 'K_tea_counter', 'K_quay_rail', 'K_planter')
OWN_GOODS = re.compile(r'K_(crate|stool|tea_|aframe|chairs|bucket|freezer|sacks|rail_|parasol|simit|pallet)')
SEATS, SEATED = re.compile(r'K_(stool|tea_table|chairs)'), ('cay', 'kahve', 'lokanta', 'doner', 'pastane')     # loose ones stay near these
STRAY = re.compile(r'K_(crate|aframe|bucket|freezer|sacks|stool|tea_table|chairs)')
GONE = re.compile(r'K_(dress|cumba|balcony|awning|grille|sicon|sign_[f2bi]_|sign_(?!iskele)|blade|fascia|lodu|lodm|steps_3|water_tank|poster)')


OLD_KIT = json.loads((ROOT / 'assets/raw/map/kit/kit_manifest.json').read_text(encoding='utf8'))['modules']


def box_of(name):
    """Footprint and height of a K_ prop: (x0, x1, out0, out1, z1)."""
    m = OLD_KIT.get(name)
    b = m['bbox'] if m else [-.5, -.5, 0, .5, .5, 2]
    return b[0], b[3], -b[4], -b[1], b[5]


def prop_quad(rec, box):
    f = Front(rec['p'], [0, math.sin(street_rules.yaw(rec) / 2), 0, math.cos(street_rules.yaw(rec) / 2)], 1, 0)
    s = rec.get('s', UNIT)
    return f.quad(box[0] * s[0], box[1] * s[0], box[2] * s[2], box[3] * s[2])


def stand_in(f, roof, up):
    """The far version (roofs.py) of the house behind a front: up = letter of its upper storeys, or k for a corner house."""
    shop = ''
    if f.ground and f.ground[0][0].startswith('P_sh'):
        r, g, b = KIT.wood[f.ground[0][0]]
        shop = '_s' if r > max(g, b) else '_t'
    return f'P_lod_w{f.W}_f{f.f}_{roof}' + ('' if up == 'c' else f'_{up}') + shop


class Placer:
    def __init__(s, city, homes=()):
        s.city, s.stats = city, Counter()
        recs = [(city.name(r), r) for r in city.layout['instances']]
        if any(n.startswith('P_up') for n, _ in recs):
            raise SystemExit('the houses of this map are P_ modules already: start from a K_ copy (--source)')
        s.stand = {id(r) for r in city.lods if r is not None}
        by = defaultdict(list)
        s.loose, s.rows, huts = [], [], {}
        for n, r in recs:
            if 'b' in r:
                by[r['b']].append((n, r))
            elif n.startswith('K_lod_'):
                s.rows.append(Row(n, r, int(re.search(r'_f(\d)', n)[1])))
            else:
                s.loose.append((n, r))
        s.houses, s.other = [], []           # other: sheds and yards, they keep their K_ parts
        for b, parts in sorted(by.items()):
            if any(n.startswith('K_roof') for n, _ in parts):
                s.houses.append(House(b, parts))
            else:
                s.other += parts
        s.skins = [(n, r) for n, r in s.loose if n.startswith('K_facade')]
        s.huts = [Row(n, r, 0) for n, r in s.loose if n.startswith('K_ground') and not flat(r)]
        s.loose = [(n, r) for n, r in s.loose if not re.match('K_(facade|ground|roof)', n)]
        s.gone, s.new = [], []               # K_ records to take out, records to put in
        s.streets, s.roads = Streets(city.city), street_rules.Roads(city.city)
        s.under = surfaces(city)
        s.homes = set(homes)
        s.baskets = [(a['door'][0], a['door'][2]) for t in city.tiles.values() for a in t['anchors'] if a.get('balcony')]     # doors with a figure on a balcony
        s.by_b = {h.b: h for h in s.houses}
        for i, p in enumerate(city.city['places']):
            f = p.get('front')
            if f and f['kind'] != 'shed':
                h = next((h for h in s.houses if math.dist(h.main.p, f['o']) < .5), None)
                if h:
                    h.place = i, p
                elif p['kind'] == 'shop':
                    s.stats['places without a kit front'] += 1

    def shorten(s):
        """Houses whose back corner comes out through another house's front get shorter, down to 3 m."""
        fronts, s.solid = Boxes(), Boxes()       # solid: where they stood before, the collision still does
        for h in s.houses:
            for f in h.fronts:
                fronts.add(f.quad(.05, f.w - .05, -.3, 1.2), f.y, h.top, h, f)
        for h in s.houses:
            m, y = h.main, (h.main.y, h.top + .8)
            cuts = lambda d: {id(t[4]) for t in fronts.hits(m.quad(0, m.w, 0, -d * DEPTH), *y) if t[3] is not h}
            stay = cuts(.3)          # there the house stands before the other one with its own front
            if cuts(h.depth) <= stay:
                continue
            if 180 in {round(math.degrees(f.a - m.a) / 90) * 90 % 360 for f in h.fronts + h.sides} or len(h.fronts) > 1 or h.corner:
                s.stats['houses cut into another front, bound by their own second one'] += 1
                continue
            s.solid.add(m.quad(0, m.w, 0, -h.depth * DEPTH), *y)
            while h.depth > .3 and not cuts(h.depth) <= stay:
                h.depth = round(max(.3, h.depth - .05), 4)
            s.stats['houses shortened, out of another front'] += 1
            sides, h.sides = h.sides, []             # their flank facades with them
            for f in sides:
                (x, a), (_, b) = m.local(f.o), m.local(f.at(f.w))
                k = -h.depth * DEPTH
                a, b = np.clip((a, b), k, 0) if abs(a - b) > .5 else (a, b)
                if abs(a - b) > 1.2:
                    o = m.at(x, a)
                    h.sides.append(Front([o[0], f.p[1], o[1]], f.r, abs(a - b), f.f, f.b, f.d, f.kind))

    def drop_covered(s):
        """Houses nobody can see the fronts of, because others stand on the same ground, go; so do those before a mission's
        shop. The main fronts still partly covered are marked: no shops there."""
        solid = Boxes()
        for h in s.houses:
            solid.add(h.main.quad(0, h.main.w, 0, -h.depth * DEPTH), h.main.y, h.top, h)
        gone = set()

        def cover(f):
            xs = np.arange(.25, f.w, .5)
            hits = [{t[3].b for t in solid.hits(f.quad(x - .05, x + .05, .05, .6), f.y + 1, f.y + 3, .02)} - gone - {f.b} for x in xs]
            return sum(map(bool, hits)) / len(xs), set().union(*hits)
        for h in s.houses:
            if h.place:
                gone |= {b for b in cover(h.main)[1] if not s.by_b[b].place}
        for h in sorted(s.houses, key=lambda h: h.main.w * h.depth):
            if h.b not in gone and not h.place and all(cover(f)[0] > .6 for f in h.fronts):
                gone.add(h.b)
        for h in sorted(s.houses, key=lambda h: h.main.w * h.depth):         # more than half inside one that a second front binds
            if h.b not in gone and not h.place:
                spots = [(x, out) for x in np.arange(.25, h.main.w, .5) for out in np.arange(.25, h.depth * DEPTH, .5)]
                over = Counter(o for x, out in spots for o in {t[3] for t in solid.hits(h.main.quad(x - .05, x + .05, -out - .05, -out + .05), h.main.y + 1, h.main.y + 3)} if o is not h and o.b not in gone and len(o.fronts + o.sides) > 1)
                if over and max(over.values()) > len(spots) / 2:
                    gone.add(h.b)
        for h in s.houses:
            if h.b in gone:
                s.gone += [r for _, r in h.parts]
                s.city.lods[h.b] = None
        s.houses = [h for h in s.houses if h.b not in gone]
        s.by_b = {h.b: h for h in s.houses}
        s.homes |= {h.b for h in s.houses if cover(h.main)[0] > .1}
        s.stats['houses inside other houses, gone'] = len(gone)

    def flanks(s):
        """Bare flanks and backs that a street sees get a plain facade over the part no other house covers."""
        NARROW, solid = 1.8, Boxes()
        for h in [*s.houses, *s.rows, *s.huts]:
            solid.add(h.main.quad(0, h.main.w, 0, -h.depth * DEPTH), h.main.y, h.top, h)
        for h in s.houses:
            m, D = h.main, h.depth * DEPTH
            have = {round(math.degrees(f.a - m.a) / 90) * 90 % 360 for f in h.fronts + h.sides}
            if h.corner or not m.f:
                continue
            for turn, w, o in ((90, D, (m.w, 0)), (180, m.w, (m.w, -D)), (270, D, (0, -D))):
                if turn in have or w < NARROW:
                    continue
                a = m.a + math.radians(turn)
                f = Front([(q := m.at(*o))[0], m.y, q[1]], [0., round(math.sin(a / 2), 5), 0., round(math.cos(a / 2), 5)], w, m.f, h.b, h.d, 'side')
                free = lambda x, out, y: not any(t[3] is not h for t in solid.hits(f.quad(x - .1, x + .1, .02, out), y, y + 1, .01))
                xs = np.arange(.1, w, .2)
                runs, run = [], []
                for x in [*xs, None]:
                    if x is not None and free(x, .5, m.y + 1):
                        run.append(x)
                    elif run:
                        runs.append(run)
                        run = []
                for run in runs:
                    x0, x1 = max(0, run[0] - .1), min(w, run[-1] + .1)
                    mid = (x0 + x1) / 2
                    if x1 - x0 < NARROW or not free(mid, 1.5, m.y + 1) or s.roads.gap(*f.at(mid), m.y) > 30:
                        continue
                    q = f.at(x0)
                    h.sides.append(Front([q[0], m.y, q[1]], f.r, x1 - x0, m.f, h.b, h.d, 'side'))
                    s.stats['bare flanks given windows'] += 1

    def turn_over(s):
        """Ground triangles that face down with nothing above them are holes to whoever stands there: they get turned."""
        names = {'city_sidewalk', 'city_road', 'city_courtyards', 'city_land'}
        seen = s.under.t[np.cross(s.under.t[:, 1] - s.under.t[:, 0], s.under.t[:, 2] - s.under.t[:, 0])[:, 1] > 0]
        above = street_rules.Under(seen)
        road = street_rules.Under(np.concatenate([street_rules.level(m.P[m.I].astype(float), .8) for key in s.city.visual() for g in [s.city.glb(key)]
                                                  for n, node in g.nodes() if n == 'city_road' for p in g.prims(node) for m in [g.read(p)]]))
        for key in s.city.visual():
            g = s.city.glb(key)
            for n, node in g.nodes():
                for p in g.prims(node) if n in names else ():
                    soup = g.read(p).soup()
                    q = soup[:, :, :3].astype(float)
                    up = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
                    size = np.linalg.norm(up, axis=1)
                    bare = lambda x, y, z: (top := above.at(x, z, y, .15)) is None or top < y - .02
                    spots = lambda t: [np.array([a, b, 1 - a - b]) @ t for a in np.arange(.02, 1, .08) for b in np.arange(.02, 1 - a, .08)]
                    bad = [i for i in np.nonzero((up[:, 1] < -.7 * size) & (size > 1e-3))[0] if np.mean([bare(*c) for c in spots(q[i])]) > .15
                           and (n == 'city_road' or np.mean([road.at(c[0], c[2], c[1], .4) is not None for c in spots(q[i])]) < .3)]
                    if bad:
                        turned = street_rules.Under([])
                        soup[bad] = soup[bad][:, ::-1]
                        for i in sorted(bad, key=lambda i: -size[i]):          # what overlaps lies in steps, one under the other
                            soup[i, :, 1] -= .035 * (1 + max(len(turned(c[0], c[2])) for c in spots(q[i])))
                            turned = street_rules.Under([*turned.t, q[i]])
                        soup[bad, :, 3:6] = -(up[bad] / size[bad, None])[:, None]
                        put_mesh(g, p, soup)
                        s.stats['ground triangles that faced down, turned'] += len(bad)
        s.city.resync(names)
        s.under = surfaces(s.city)

    def trim_paving(s):
        """Paving laid over the kerb stones at the corners is cut back to them; what is left out on the street goes."""
        def split(p, a, b, side):
            """The part of a convex polygon (rows of vertex attributes) on one side of the line a-b, seen from above."""
            d = side * ((b[0] - a[0]) * (p[:, 2] - a[2]) - (b[2] - a[2]) * (p[:, 0] - a[0])) / math.dist(a[[0, 2]], b[[0, 2]])
            out = []
            for i in range(len(p)):
                j = (i + 1) % len(p)
                if d[i] >= 0:
                    out.append(p[i])
                if d[i] * d[j] < 0:
                    out.append(p[i] + (p[j] - p[i]) * d[i] / (d[i] - d[j]))
            return np.array(out) if len(out) > 2 else None

        def area(p):
            return 0 if p is None else abs(sum(p[i - 1, 0] * p[i, 2] - p[i, 0] * p[i - 1, 2] for i in range(len(p)))) / 2

        def flat_up(q):
            n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            return n[:, 1] > .7 * np.linalg.norm(n, axis=1)

        is_paving = lambda soup: (soup[:, :, 6].mean(1) < .25) & (abs(soup[:, :, 7].mean(1) - .6875) < .0625)
        road, kerb, paving = [], [], []
        for key in s.city.visual():
            g = s.city.glb(key)
            for n, node in g.nodes():
                for p in g.prims(node) if n in ('city_road', 'city_sidewalk') else ():
                    soup = g.read(p).soup().astype(float)
                    up, brick = flat_up(soup[:, :, :3]), is_paving(soup)
                    if n == 'city_road':
                        road.append(soup[up, :, :3])
                    else:
                        kerb.append(soup[up & ~brick, :, :3])
                        paving.append(soup[up & brick, :, :3])
        road, kerb, paving = (street_rules.Under(np.concatenate(q)) for q in (road, kerb, paving))
        street = lambda x, y, z: road.at(x, z, y, .35) is not None and kerb.at(x, z, y, .1) is None

        def outer(t):
            """Is this a kerb stone at a street, not one buried in a pavement?"""
            c = t.mean(0)
            return any(street(x, c[1], z) and paving.at(x, z, c[1], .1) is None
                       for a in np.arange(0, 2 * math.pi, .5) for x, z in [(c[0] + .6 * math.cos(a), c[2] + .6 * math.sin(a))])
        edge, laid = {}, street_rules.Under([])

        for key in s.city.visual():
            g = s.city.glb(key)
            for n, node in g.nodes():
                for p in g.prims(node) if n == 'city_sidewalk' else ():
                    soup = g.read(p).soup()
                    keep, new = np.ones(len(soup), bool), []
                    for i in np.nonzero(flat_up(soup[:, :, :3].astype(float)) & is_paving(soup))[0]:
                        t = soup[i].astype(float)
                        lo, hi = t.min(0), t.max(0)
                        near = {j for x in range(math.floor(lo[0] / 4), math.floor(hi[0] / 4) + 1) for z in range(math.floor(lo[2] / 4), math.floor(hi[2] / 4) + 1)
                                for j in kerb.grid.get((x, z), ())}
                        parts, cut = [t], False
                        for j in near:
                            k = kerb.t[j]
                            if (k.max(0)[[0, 2]] < lo[[0, 2]]).any() or (k.min(0)[[0, 2]] > hi[[0, 2]]).any() or abs(k[:, 1].mean() - t[:, 1].mean()) > .12:
                                continue
                            next_parts = []
                            for part in parts:
                                inside, rest = part, []
                                for a, b in ((k[0], k[1]), (k[1], k[2]), (k[2], k[0])):
                                    if inside is not None:
                                        rest.append(split(inside, a, b, 1))      # up-facing triangles run clockwise from above
                                        inside = split(inside, a, b, -1)
                                if area(inside) > .01 and edge.setdefault(j, outer(k)):
                                    next_parts += [q for q in rest if area(q) > 1e-4]
                                    cut = True
                                else:
                                    next_parts.append(part)
                            parts = next_parts
                        if cut:
                            keep[i] = False
                            # the paving lies in layers there: the cut one goes to a height none of the others has
                            spots = [np.array([a, b, 1 - a - b]) @ t[:, :3] for a in np.arange(.05, 1, .1) for b in np.arange(.05, 1 - a, .1)]
                            rest = [(y, np.concatenate([np.delete(q, np.abs(q - y).argmin()) if len(q) else q, laid(x, z)])) for x, y, z in spots for q in [paving(x, z)]]
                            down = next((d for d in np.arange(0, .13, .018) if all((np.abs(q - y + d) > .015).all() for y, q in rest)), 0)
                            for q in parts:
                                q[:, 1] -= down
                            laid = street_rules.Under([*laid.t, t[:, :3] - [0, down, 0]])
                            for q in parts:
                                if not (area(q) < .4 and street(*q[:, :3].mean(0))):
                                    new += [[q[0], q[m], q[m + 1]] for m in range(1, len(q) - 1)]
                    if not keep.all():
                        put_mesh(g, p, np.concatenate([soup[keep], np.array(new, soup.dtype).reshape(-1, 3, soup.shape[2])]))
                        s.stats['paving triangles over a kerb, cut back'] += int((~keep).sum())
        s.city.resync({'city_sidewalk'})
        s.under = surfaces(s.city)

    def old_masonry(s):
        """The doorsteps and planters modelled into the yards' ground along the streets belong to the old doors: they go.
        Loose planters of the kit take the places of the planters."""
        small = lambda q: np.ptp(q[:, :, [0, 2]], axis=(0, 1)).max() < 4.5 and np.ptp(q[:, :, 1]) < 3
        yaw = lambda q: max(((math.dist(a[[0, 2]], b[[0, 2]]), math.atan2(a[2] - b[2], b[0] - a[0])) for t in q for a, b in zip(t, t[[1, 2, 0]]) if abs(a[1] - b[1]) < .02), default=(0, 0))[1]

        def clear(key, name, test):
            g = s.city.glb(key)
            for n, node in list(g.nodes()):
                for p in list(g.prims(node)) if n == name else ():
                    soup = g.read(p).soup()
                    own = pieces(soup)
                    out = [k for k in range(own.max() + 1) if small(soup[own == k]) and test(soup[own == k])]
                    if out:
                        rest = soup[~np.isin(own, out)]
                        put_mesh(g, p, rest)

        close = Boxes()
        for h in s.houses:
            for f in h.fronts:
                close.add(f.quad(0, f.w, 0, street_rules.FRONT), f.y - 2, f.y + 2)

        def dressing(rows):
            q = rows[:, :, :3]
            lo, hi = q.min((0, 1)), q.max((0, 1))
            x, z = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
            u, v = rows[:, :, 6].mean(1) * 16, rows[:, :, 7].mean(1) * 32
            stone, leaf = (u // 1 == 3) & (v // 1 >= 28) & (v < 30), np.isin(v // 1, (26, 27, 30, 31))
            if s.roads.gap(x, z, lo[1]) > 6 or not (stone | leaf).all():
                return False
            if stone.any() and hi[1] - lo[1] > .04 or not stone.any():
                if stone.any() and not stone.all():
                    a = yaw(q[stone])
                    y = s.under.at(x, z, hi[1], 4)
                    r = {'p': [x, y, z], 'r': [0., math.sin(a / 2), 0., math.cos(a / 2)]}
                    if y is not None and not any(True for _ in close.hits(prop_quad(r, box_of('K_planter')), y, y + 1)):
                        s.loose.append(('K_planter', {'m': s.city.module('K_planter'), 'p': [round(x, 3), round(float(y), 3), round(z, 3)], 'r': [0., round(math.sin(a / 2), 5), 0., round(math.cos(a / 2), 5)]}))
                        s.stats['planters in place of the old masonry'] += 1
                s.stats['pieces of old doorsteps and planters, gone'] += 1
                return True
            return False
        for key in s.city.visual():
            clear(key, 'city_courtyards', dressing)
        s.city.resync({'city_courtyards'})

    def collision(s, before):
        """The boxes of houses that went or got shorter, `before` = {house: its old depth}, follow them."""
        quads = {h: h.main.quad(0, h.main.w, 0, -d * DEPTH) for h, d in before.items()}
        tree = cKDTree(np.concatenate(list(quads.values())))
        near = tree.query_ball_tree(tree, .05)
        corner = {h: {min(near[4 * i + k]) for k in range(4)} for i, h in enumerate(quads)}
        kept = {h.b for h in s.houses}
        same = {h for h, d in before.items() if h.b in kept and h.depth == d}
        walls = {frozenset(e) for h in same for e in itertools.combinations(corner[h], 2)}
        todo = defaultdict(list)
        for h in quads.keys() - same:
            for c in corner[h]:
                todo[c].append(h)
        left = set(quads.keys() - same)
        for key in ['../city_col'] + [f'{k}_col' for k, t in s.city.info.items() if t['hasCol']]:
            g, seen = s.city.glb(key), {}
            for n, node in list(g.nodes()):
                for p in list(g.prims(node)) if n.startswith('COL_bld_') else ():
                    soup = g.read(p).soup()
                    d, at = tree.query(soup[:, :, [0, 2]].reshape(-1, 2))
                    at = np.array([min(near[i]) if e < .06 else -1 for e, i in zip(d, at)]).reshape(-1, 3)
                    out, new = np.zeros(len(soup), bool), []
                    owns = defaultdict(list)
                    for i, t in enumerate(at):
                        ids = set(t.tolist())
                        if -1 in ids or len(ids) == 2 and frozenset(ids) in walls:
                            continue
                        for h in todo.get(t[0], ()):
                            if ids <= corner[h]:
                                out[i] = True
                                owns[h].append(i)
                    for h, own in owns.items():
                        left.discard(h)
                        y = soup[own][:, :, 1]
                        a, b = seen.get(h, (y.min(), y.max()))
                        if h.b in kept and h not in seen:
                            q = h.main.quad(0, h.main.w, 0, -h.depth * DEPTH)
                            v = np.array([(x, yy, z) for yy in (a, b) for x, z in q])
                            new += [v[list(t)] for k in range(4) for l in [(k + 1) % 4] for t in ((k, l, l + 4), (k, l + 4, k + 4))]
                            new += [v[list(t)] for t in ((0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6))]
                        seen[h] = a, b
                    if not out.any():
                        continue
                    rows = np.zeros((len(new), 3, soup.shape[2]))
                    if new:
                        rows[:, :, :3] = new
                    rest = np.concatenate([soup[~out], rows])
                    put_mesh(g, p, rest)
                    if len(rest):          # collision carries positions only
                        p['attributes'] = {'POSITION': p['attributes']['POSITION']}
                        draco = p['extensions'][next(iter(p['extensions']))]
                        draco['attributes'] = {'POSITION': draco['attributes']['POSITION']}
        s.stats['houses whose collision follows them'] = len(quads) - len(same) - len(left)
        s.stats['houses changed without a collision box'] = len(left)

    # ---- records
    def put(s, name, front, x=0., out=0., z=0., scale=None, c=None, r=None, b='front', d=None):
        q = front.at(x, out)
        rec = {'m': s.city.module(name), 'p': [round(float(v), 3) for v in (q[0], front.y + z, q[1])], 'r': list(r or front.r)}
        if scale and any(abs(v - 1) > 5e-4 for v in scale):
            rec['s'] = [round(float(v), 4) for v in scale]
        if front.d:
            rec['d'] = front.d
        b = front.b if b == 'front' else b
        if b is not None:
            rec['b'] = b
        if c is not None:
            rec['c'] = c
        s.new.append(rec)
        return rec

    # ---- what stands around the fronts
    def obstacles(s):
        s.walls, s.things = Boxes(), Boxes()        # houses; street furniture, then whatever the chosen fronts hold out
        for h in [*s.houses, *s.rows, *s.huts]:
            s.walls.add(h.main.quad(0, h.main.w, -.02, -h.depth * DEPTH), h.main.y - 1.5, h.top, h.b, h)
        for n, r in [*s.other, *s.loose]:
            if n.startswith(FIXED):
                x, y, z = r['p']
                k = next((k for k in sorted(CROWN, key=len, reverse=True) if n.startswith(k)), None)
                if k:
                    e, y0, y1 = CROWN[k]
                    size_ = r.get('s', UNIT)
                    s.things.add([(x - e, z - e), (x + e, z - e), (x + e, z + e), (x - e, z + e)], y + y0 * size_[1], y + y1 * size_[1], 'crown')
                    s.things.add([(x - .2, z - .2), (x + .2, z - .2), (x + .2, z + .2), (x - .2, z + .2)], y, y + y0, 'post')
                elif n.startswith('K_lamp_street'):
                    s.things.add(prop_quad(r, (-.2, .2, -.2, .2)), y, y + 4.9, 'post')
                    s.things.add(prop_quad(r, (-.2, .2, .2, 1.17)), y + 4., y + 5, 'post')
                else:
                    q = box_of(n)
                    s.things.add(prop_quad(r, q), y, y + q[4], 'prop')

    def clashes(s, front, boxes):
        """How far world boxes of a front run into walls of other houses, things, the carriageway (0: stands clear)."""
        n = 0
        if front.kerb is None:
            front.kerb = min(s.roads.gap(*front.at(x), front.y) for x in np.linspace(0, front.w, 5))
        for q, y0, y1 in boxes:
            n += sum(1 + 3 * street_rules.depth(q, t[0]) for t in s.walls.hits(q, y0, y1, .02) if t[3] != front.b or t[4].b is None)
            n += sum(.6 + street_rules.depth(q, t[0]) for t in s.things.hits(q, y0, y1))
            if front.kerb < 2.2 and y0 < front.y + 5 and min(s.roads.gap(*p, front.y) for p in q[2:]) < -.02:
                street = s.under.at(*q[2:].mean(0), front.y, 2.5)
                n += 3 * (y0 - (front.y if street is None else street) < 4.5)
        return n

    # ---- shops
    def choose_shops(s):
        quiet = []
        for h in s.houses:
            if h.place and h.place[1]['kind'] == 'shop':
                h.shop = True
            elif h.signed and not h.place and not h.corner and h.b not in s.homes and h.d != 'sanayi':
                h.shop = True
                if h.d == 'mahalle':
                    e, _, _ = s.streets.of(h.main.at(h.main.w / 2), h.main.n, h.main.y)
                    e = s.streets.edges[e]
                    quiet.append((rnd('quiet', h.b) + (.5 if e['speed'] == 'alley' else 0) - (.6 if e['speed'] == 'avenue' else 0) + .3 * h.shop_name.startswith('K_ground'), h.b))
        for _, b in sorted(quiet, reverse=True)[:round(len(quiet) * .30)]:       # the rest of the third falls to the rules below
            s.by_b[b].shop = False
            s.stats['mahalle shops now homes'] += 1
        s.mahalle = len(quiet)

    def fits(s, u):
        """The trades whose shop fits on the unit, with their modules."""
        u.fits = {}
        f = u.front
        ground = [level(f, s.under, u.x + u.w * k) for k in (.2, .5, .8)]
        reachable = min(ground) > -.75 and max(ground) < .5
        for t in KIT.trades:
            ok = [m for m in KIT.of(f'P_sh_w{u.W}_{t}_') if reachable and not s.clashes(f, f.stands_out(KIT, m, u.x, f.sx))]
            if ok:
                u.fits[t] = ok

    def unit(s, h, x, W):
        u = Unit(h.main, x, W, h)
        s.fits(u)
        u.edge, u.street, _ = s.streets.of(u.at, h.main.n, h.main.y)
        return u

    def shops(s):
        units = []
        for h in s.houses:
            if not h.shop:
                continue
            f = h.main
            two = f.W == 8 and not h.place and rnd('two', h.b) < dict(mahalle=.3, carsi=.3).get(h.d, .5)
            new = [s.unit(h, 0, 4), s.unit(h, 4 * f.sx, 4)] if two else [s.unit(h, 0, f.W)]
            for u in new:
                if h.place:
                    u.trade = place_trade(h.place[1])
                    door = h.place[1]['front']['door'] / f.sx
                    mods = KIT.of(f'P_sh_w{f.W}_{u.trade}_')
                    middle = lambda m: abs(sum(KIT.sockets[m]['goods']) / 2 - f.W / 2)
                    u.module = min(u.fits.get(u.trade) or mods, key=lambda m: (middle(m), m))
                    if u.trade not in u.fits:
                        s.stats['place shops that touch something'] += 1
            if not h.place and not all(u.fits for u in new) and two:
                new = [s.unit(h, 0, 8)]
            if all(u.fits or u.trade for u in new):
                units += new
            else:
                h.shop = False
                s.stats['shops without room, now homes'] += 1
        while True:
            for u in units:
                if not u.house.place:
                    u.trade = u.name = None
            bad = {units[i].house.b for i in assign(units, int(CAY * len(units)))}
            if not bad:
                break
            for b in sorted(bad):                # no trade left within the rules: one big shop, or people live there
                h = s.by_b[b]
                mine = [u for u in units if u.house is h]
                units = [u for u in units if u.house is not h]
                if len(mine) > 1:
                    units.append(s.unit(h, 0, 8))
                if len(mine) < 2 or not units[-1].fits:
                    units, h.shop = [u for u in units if u.house is not h], False
                    s.stats[f'{h.d}: no trade left, now homes'] += 1
        turn = defaultdict(int)
        for u in sorted(units, key=lambda u: (u.edge, *u.at)):
            f = u.front
            if not u.module:
                mods = u.fits[u.trade]
                k = turn[u.trade] % len(mods)
                u.module = min(mods[k:] + mods[:k], key=lambda m: round(s.clashes(f, f.stands_out(KIT, m, u.x, f.sx)), 2))
                turn[u.trade] += 1
                if s.clashes(f, f.stands_out(KIT, u.module, u.x, f.sx)) > .3:      # its goods and those of a shop round an inner corner
                    u.house.shop = False
                    s.stats['shops without room, now homes'] += 1
                    continue
            f.units.append(u)
            for q in f.stands_out(KIT, u.module, u.x, f.sx):
                s.things.add(*q, 'front', f)
        s.units = [u for u in units if u.house.shop]
        for h in s.houses:
            if h.shop:
                h.main.ground = [(u.module, u.x, h.main.sx) for u in sorted(h.main.units, key=lambda u: u.x)]

    # ---- homes and upper storeys
    def door_cost(s, front, name, sx):
        """Doors below the pavement or hanging over it; garages likewise."""
        cost = 0
        for x, z in KIT.doors[name]:
            g = level(front, s.under, x * sx)
            cost += 600 * max(0, g - z - .04) + 20 * max(0, z - g - .30) + 600 * max(0, z - g - .95)
        return cost

    def choose_grounds(s, fronts):
        last = {}
        for f in fronts:
            if f.ground:
                continue
            mods, cost = KIT.of(f'P_gr_w{f.W}_'), {}
            left = [g for q in s.beside(f) for g in last.get(id(q), ())]
            for m in mods:
                c = s.door_cost(f, m, f.sx) + 1.2 * rnd('ground', *f.p, m) + 1.5 * left.count(m)
                c += .5 * (m[-1] in 'df' and f.W > 4 or m == 'P_gr_w4_c')       # garages: now and then
                c -= .5 * (m[-1] == 'e' and f.d in ('sahil', 'meydan'))
                c += 25 * s.clashes(f, f.stands_out(KIT, m))
                p = s.by_b[f.b].place if f.kind == 'main' and f.b in s.by_b else None
                if p:                                                          # its name plate hangs over the door
                    door = p[1]['front']['door']
                    a, b, half = SIGN['plate']
                    c += 200 * max(0, min(abs(x * f.sx - door) for x, _ in KIT.doors[m]) - .06)
                    c += 40 * (s.look(f, m, door - half, door + half, a, b) > .09)
                cost[m] = c
            m = min(cost, key=cost.get)
            f.ground = [(m, 0, f.sx)]
            last[id(f)] = [m]
            for q in f.stands_out(KIT, m):
                s.things.add(*q, 'front', f)

    @staticmethod
    def look(front, module, x0, x1, z0, z1, sx=None):
        """How far the module stands out within a rectangle of the front."""
        h, sx = KIT.shape[module], sx or front.sx
        i0, i1 = (int((x / sx - h.x0) / CELL) for x in (x0, x1))
        j0, j1 = (int((z - h.z0) / CELL) for z in (z0, z1))
        part = h.out[max(i0, 0):i1 + 1, max(j0, 0):j1 + 1]
        return float(np.nanmax(part)) if part.size and not np.isnan(part).all() else -1.

    def beside(s, f):
        """The fronts that go on where this one ends, and the ones after them."""
        return s.next_to[id(f)]

    def choose_uppers(s, fronts):
        flush = lambda f: any(not KIT.shape[m].boxes for m in KIT.of(f'P_up_w{f.W}_f{f.f}_'))
        for f in sorted(fronts, key=lambda f: (flush(f), f.kind != 'main', f.p[0] + f.p[2])):       # those with a flat variant can give way
            cost, place = {}, s.by_b[f.b].place if f.kind == 'main' else None
            basket = any(0 < f.local(q)[0] < f.w and abs(f.local(q)[1]) < 1.5 for q in s.baskets)
            next_door = [q for q in s.beside(f)[:2] if q.up]
            near = [q.up for q in next_door]
            far = [q.up for q in s.beside(f)[2:] if q.up]
            for m in KIT.of(f'P_up_w{f.W}_f{f.f}_'):
                c = -math.log(max(1e-9, rnd('upper', *f.p, m))) / STYLE[f.d or 'mahalle'][KIT.styles[m]]
                c += 100 * s.clashes(f, f.stands_out(KIT, m)) + 40 * near.count(m) + 1.5 * far.count(m) + sum(s.crowd(f, m, q) for q in next_door)
                if basket and KIT.balcony[m]:
                    c -= 60
                if place and place[1]['kind'] == 'shop':
                    a, b, _ = SIGN['board']
                    half = min(f.w - .9, 4) / 2
                    c += 60 * (s.look(f, m, f.w / 2 - half, f.w / 2 + half, a, b) > .16)
                    a, b, y0, y1 = SIGN['blade']
                    c += 60 * (s.look(f, m, a, b, y0, y1) > .2)
                cost[m] = c
            f.up = min(cost, key=cost.get)
            if cost[f.up] >= 100:
                s.stats['fronts without a variant that stays clear'] += 1
            for q in f.stands_out(KIT, f.up):
                s.things.add(*q, 'front', f)

    @staticmethod
    def crowd(f, m, q):
        """Two houses in a row that both start with a cumba look alike, more so when the cumbas nearly touch."""
        mine, theirs = ([b for b in KIT.shape[k].boxes if b[2] < 4.5] for k in (m, q.up))
        cost = .8 * (KIT.styles[m] == KIT.styles[q.up] == 'timber' and bool(mine) and bool(theirs))
        for a in mine:
            for b in theirs:
                x0, x1 = sorted(f.local(q.at(x * q.sx))[0] for x in b[:2])
                cost += 1.2 * (max(a[0] * f.sx - x1, x0 - a[1] * f.sx) < 1)
        return cost

    def neighbours(s, fronts):
        """Fronts that stand next to each other on one line of houses."""
        from scipy.spatial import cKDTree
        ends = np.array([f.at(k * f.w) for f in fronts for k in (0, 1)])
        tree, first = cKDTree(ends), []
        for i, f in enumerate(fronts):
            js = {j // 2 for k in (0, 1) for j in tree.query_ball_point(ends[2 * i + k], 1.2)} - {i}
            first.append([j for j in sorted(js) if f.n @ fronts[j].n > .3])
        s.next_to = {id(f): [fronts[j] for j in first[i]] + [fronts[k] for j in first[i] for k in first[j] if k != i and k not in first[i]] for i, f in enumerate(fronts)}

    # ---- writing the houses
    def build(s, h):
        """Shell, fronts and boards of one house."""
        f, c = h.main, h.paint
        kind = h.roof[0]
        s.gone += [r for n, r in h.parts if re.match('K_(ground|facade|shop|roof|corner)', n)]
        if h.corner:
            s.put(f'P_corner_w{f.W}_f{f.f}', f, scale=[f.sx, 1, h.depth], c=c)
        elif f.f:
            s.shell(f, h.depth, c, h.shrink)
        else:
            s.low_shell(f, h.depth, c)
        flat_ = 'flat' in kind or h.depth < .55          # squeezed into a shallow house a tiled roof gets steep
        v = 'terrace_a' if 'terrace' in kind else 'gable_a' if 'gable_front' in kind and not flat_ else None
        v = v or (f"flat_{'ab'[rnd('roof', h.b) < .5]}" if flat_ else 'tile_b' if h.corner else f"tile_{'ab'[rnd('roof', h.b) < .35]}")
        h.roof_name = f'P_roof_w{f.W}_{v}'
        s.put(h.roof_name, f, z=GF + f.f * FH, scale=[f.sx, 1, h.depth], c=c)
        if h.lod:
            h.lod[1].pop('tint', None)
            new = stand_in(f, 'flat' if flat_ else 'tile', 'k' if h.corner else f.up[-1])
            h.lod[1].update(m=s.city.module(new), s=[round(f.sx, 4), 1.0, h.depth], c=c)
        for q in h.fronts if not h.corner else h.fronts[1:]:
            for m, x, sx in q.ground:
                s.put(m, q, x=x, scale=[sx, 1, 1], c=c)
            if q.up:
                s.put(q.up, q, scale=[q.sx, 1, 1], c=c)
        for i, q in enumerate(h.sides):
            s.side(q, c, .03, i)

    def shell(s, f, depth, c, shrink=()):
        """Flanks and back; behind a second full front they step back, so its windows can be recessed."""
        back, x0, x1 = .3 if 180 in shrink else 0, .35 if 270 in shrink else 0, .35 if 90 in shrink else 0
        s.put(f'P_body_w{f.W}_f{f.f}', f, x=x0, scale=[(f.w - x0 - x1) / f.W, 1, depth - back / DEPTH], c=c)

    def low_shell(s, f, depth, c):
        """One storey high: the smallest body, squeezed."""
        k = (GF - SKIRT) / (GF + 2 * FH - SKIRT)
        s.put(f'P_body_w{f.W}_f2', f, z=SKIRT - SKIRT * k, scale=[f.sx, k, depth], c=c)

    def side(s, f, c, out, i=0):
        """A plain facade on a visible flank, `out` before it (the K_ skins stood 6 cm before it)."""
        v = 'ab'[(rnd('side', *f.p) < .5) ^ (i % 2)]
        s.put(f'P_side_w{f.W}_f{f.f}_{v}', f, out=out - .06, scale=[f.sx, 1, 1], c=c)

    def boards(s):
        """Name boards, and blades where nothing is in the way."""
        for u in s.units:
            if u.house.place:
                continue
            f, k = u.front, KIT.sockets[u.module]
            x, y, z, w = k['board']
            if u.name:
                s.put(f'P_fa_{u.name}', f, x=u.x + x * f.sx, out=-y, z=z, scale=[min(1, w * f.sx / 3), 1, 1])
            if rnd('blade', *u.at) < .52 or not u.name:
                x, y, z = k['blade']
                lo, hi = KIT.box[f'P_bl_{u.trade}']
                x = u.x + x * f.sx
                box = f.quad(x - .1, x + .1, .02, -lo[1]), f.y + z + lo[2], f.y + z + hi[2]
                if not s.clashes(f, [box]):
                    u.blade = f'P_bl_{u.trade}'
                    s.put(u.blade, f, x=x, out=-y, z=z)
                    s.things.add(*box, 'front', f)

    def background(s):
        """Fillers, the skins on their flanks, and the huts in the yards."""
        near = Boxes()
        for h in [*s.rows, *s.houses]:
            near.add(h.main.quad(0, h.main.w, 0, -h.depth * DEPTH), h.main.y, h.top, h)
        for h in s.rows:
            f = h.main
            roof = 'tile' if rnd('filler', *f.p) < .62 else 'flat'
            h.rec.pop('tint', None)
            up = pick({m[-1]: 1 for m in KIT.of(f'P_up_w{f.W}_f{f.f}_')}, 'filler front', *f.p)
            h.rec.update(m=s.city.module(stand_in(f, roof, up)), s=[round(f.sx, 4), 1.0, h.depth], c=h.paint)
        for i, (n, r) in enumerate(s.skins):
            f = Front(r['p'], r['r'], size(n) * r.get('s', UNIT)[0], int(re.search(r'_f(\d)', n)[1]), None, r.get('d'))
            on = max(near.hits(f.quad(.3, f.w - .3, .1, -.5), f.y + 1, f.y + 5), key=lambda t: street_rules.depth(f.quad(.3, f.w - .3, .1, -.5), t[0]), default=None)
            s.side(f, on[3].paint if on else paint_hex(srgb('cream')), .06, i)
        for h in s.huts:
            f = h.main
            s.low_shell(f, h.depth, h.paint)
            s.put(f'P_roof_w{f.W}_flat_{"ab"[rnd("hut", *f.p) < .5]}' if h.depth < .55 else f'P_roof_w{f.W}_tile_a', f, z=GF, scale=[f.sx, .7, h.depth], c=h.paint)
            m, x, sx = f.ground[0]
            s.put(m, f, scale=[sx, 1, 1], c=h.paint)

    # ---- things on the walls
    def wall_pieces(s, h):
        for f in h.fronts:
            if h.corner and f is h.main:
                continue
            Wall(s, h, f).dress([(n, r) for n, r in h.parts if s.belongs(f, h, r)])
        s.gone += [r for n, r in h.parts if GONE.match(n) or re.match('K_(ac|drainpipe|laundry_w3|pot_hanging|pot_box|lamp_wall|ivy|antenna|graffiti)', n)]
        for n, r in h.parts:
            if n == 'K_antenna':
                s.antenna(h)
                break
        for n, r in h.parts:
            if n == 'K_wire_wall_8' and not s.wire_free(h, r):
                s.gone.append(r)
                s.stats['wall wires dropped'] += 1

    @staticmethod
    def belongs(f, h, r):
        x, out = f.local((r['p'][0], r['p'][2]))
        return abs(r['r'][1] - f.r[1]) < .02 and -.3 < x < f.w + .3 and abs(out) < 1.2

    def wire_free(s, h, r):
        f = next((f for f in h.fronts if s.belongs(f, h, r)), None)
        if not f or h.corner or h.shop and f is h.main:
            return False
        x0, z, k = f.local((r['p'][0], r['p'][2]))[0], r['p'][1] - f.y, r.get('s', UNIT)[0]
        (g, _, _), drop = f.ground[0], x0 + 5.4 * k
        return s.look(f, f.up, x0 + .3 * k, x0 + 7.7 * k, z - .38, z + .05) < .13 and s.look(f, g, drop - .12, drop + .12, z - 2.4, GF - .1) < .13 and \
            not Wall.holes(f, g, drop - .15, drop + .15, z - 2.4, GF - .1)

    def antenna(s, h):
        """On the deck of a flat roof or on the ridge of a tiled one."""
        P = KIT.roofs[h.roof_name]
        v, t = np.concatenate([p['v'] for p in P]), []
        at = 0
        for p in P:
            t.append(p['t'] + at)
            at += len(p['v'])
        tri = v[np.concatenate(t)][:, :, [0, 2, 1]].astype(float)       # x, height, y
        up = street_rules.Under(street_rules.level(tri, .3))
        spots = []
        for i in range(12):
            x, y = .8 + (h.main.W - 1.6) * rnd('ax', h.b, i), (DEPTH / 2 if '_tile' in h.roof_name else 2 + 6 * rnd('ay', h.b, i))
            z = [q.max() if len(q) else 9 for q in (up(x + a, y + b) for a, b in ((0, 0), (.3, 0), (-.3, 0), (0, .3), (0, -.3)))]
            spots.append((max(z) - min(z) + (max(z) if '_tile' not in h.roof_name else 0), x, y, z[0]))
        gap, x, y, z = min(spots)
        if gap < .45:
            s.put('P_deco_antenna', h.main, x=x * h.main.sx, out=-y * h.depth, z=GF + h.main.f * FH + z - .03)

    # ---- things on the pavement
    def free_zone(s, h):
        """What must stay open before the doors of a house, and the pavement its shops use."""
        for f in h.fronts:
            for m, x, sx in f.ground or ():
                if m.startswith('P_sh'):
                    yield f.quad(x, x + int(m[6]) * sx, -.2, max([b[4] for b in KIT.shape[m].boxes if b[2] < 1] + [.95]) + .05), f
                else:
                    for a, _ in KIT.doors[m]:
                        yield f.quad(x + (a - .65) * sx, x + (a + .65) * sx, -.2, 1.15), f
                    if m[-1] in 'df' and m[6] != '4' or m == 'P_gr_w4_c':
                        a, b = GARAGE[m[5:]]
                        yield f.quad(x + (a - .1) * sx, x + (b + .1) * sx, -.2, 2.2), f
        if h.corner:
            f = h.main
            yield f.quad(f.w * .3, f.w * .75, -.2, 1.15), f
            yield np.array([f.at(.2, -3.6), f.at(.2, -6.4), f.at(-1.15, -6.4), f.at(-1.15, -3.6)]), f

    def street(s):
        """Swaps the loose props and moves or drops what is in the way of the new fronts."""
        zones, taken = Boxes(), Boxes()
        for h in s.houses:
            for q, f in s.free_zone(h):
                zones.add(q, f.y - 1.2, f.y + 2.2, f)
        for h in s.huts:
            for a, _ in KIT.doors[h.main.ground[0][0]]:
                zones.add(h.main.quad((a - .65) * h.main.sx, (a + .65) * h.main.sx, -.2, 1.15), h.main.y - 1.2, h.main.y + 2.2, h.main)
        order = lambda q: 0 if q[0].startswith(FIXED) else 1
        house_props = [(n, r) for h in s.houses for n, r in h.parts if not GONE.match(n)]
        gone = {id(r) for r in s.gone}
        for n, r in sorted([*s.loose, *s.other, *house_props], key=order):
            if id(r) in gone:
                continue
            h = s.by_b.get(r.get('b'))
            if h and OWN_GOODS.match(n):              # the shop modules bring their own
                s.gone.append(r)
                s.stats['loose goods of the old shops'] += 1
                continue
            if STRAY.match(n) and not (SEATS.match(n) and any(math.dist(u.at, (r['p'][0], r['p'][2])) < 6 for u in s.units if u.trade in SEATED)):
                s.gone.append(r)
                s.stats['stray goods without their shop'] += 1
                continue
            small = re.match('K_(pot|cat|crate|stool|tea_table|chairs|aframe|bucket|trash|scooter|planter|bollard|tup_cart|bench)', n)
            new = [q for q in KIT.swap.get(n, ()) if q in KIT.box]
            pose = new and new[int(rnd('prop', *r['p']) * len(new))]
            if n.startswith('K_wire_span') and not s.held(r):
                s.gone.append(r)
                s.stats['wires with a loose end or over a road sign, dropped'] += 1
                continue
            if n.startswith('K_tree') and s.in_front(r):
                s.gone.append(r)
                s.stats['trees in a cumba or awning, dropped'] += 1
                continue
            if small:
                box = KIT.prop_box(pose) if new else box_of(n)
                spot = s.spot(n, r, box, zones, taken, h)
                if spot is None:
                    s.gone.append(r)
                    s.stats[f'{n} in the way, dropped'] += 1
                    continue
                if spot is not r:
                    s.stats['props in the way, moved'] += 1
                    s.gone.append(r)
                    if not new:
                        s.new.append(spot)
                    r = spot
                taken.add(prop_quad(r, box), r['p'][1], r['p'][1] + box[4], n)
            if new:
                rec = {k: v for k, v in r.items() if k not in ('m', 'tint', 'touch')}
                s.gone.append(r)
                s.new.append(dict(rec, m=s.city.module(pose)))
            elif n in KIT.swap:
                s.stats[f'no P_ module for {n}'] += 1

    def held(s, wire):
        """Does the wire reach a house at both ends, clear of the signs over the road?"""
        end = box_of(s.city.name(wire))[1] * wire.get('s', UNIT)[0]
        f = Front(wire['p'], wire['r'], end, 0)
        for g in s.city.city['signs']:                # the sign over the road stays readable
            x, out = f.local((g['x'], g['z']))
            if g['mount'] == 'gantry' and abs(out) < 14 and -6 < x < end + 6:
                return False
        return all(any(True for _ in s.walls.hits(f.quad(x - .7, x + .7, -.7, .7), f.y - .5, f.y + .5)) for x in (0, end))

    def in_front(s, tree):
        x, y, z = tree['p']
        e, y0, y1 = CROWN[next(k for k in sorted(CROWN, key=len, reverse=True) if s.city.name(tree).startswith(k))]
        k = tree.get('s', UNIT)[1]
        crown = [(x - e, z - e), (x + e, z - e), (x + e, z + e), (x - e, z + e)]
        trunk = [(x - .2, z - .2), (x + .2, z - .2), (x + .2, z + .2), (x - .2, z + .2)]
        return any(t[3] == 'front' for a, lo, hi in ((crown, y0, y1), (trunk, 0, y0)) for t in s.things.hits(a, y + lo * k, y + hi * k))

    def spot(s, n, r, box, zones, taken, h):
        """The prop's record as it stands if it is out of the way, one moved along its house front, or None."""
        def ok(q):
            quad = prop_quad(q, box)
            y0, y1 = q['p'][1] + .05, q['p'][1] + box[4]
            cat = n.startswith('K_cat')
            return not any(True for _ in zones.hits(quad, y0, y1)) and not any(True for t in taken.hits(quad, y0, y1, .06) if not (cat and t[3].startswith('K_bench'))) and \
                not any(True for _ in s.walls.hits(quad, y0, y1, .06))
        if ok(r):
            return r
        if n.startswith('K_cat') or not h:
            return None
        f = min(h.fronts, key=lambda f: abs(f.local((r['p'][0], r['p'][2]))[1]))
        x0, out = f.local((r['p'][0], r['p'][2]))
        half = max(box[1] - box[0], box[3] - box[2]) / 2
        for x in sorted(np.arange(half, f.w - half, .3), key=lambda x: abs(x - x0)):
            y = s.under.at(*f.at(x, half + .1), f.y, 1.2)
            if y is None or y - f.y > .5:
                continue
            p = f.at(x, half + .1)
            q = dict(r, p=[round(float(p[0]), 3), round(y, 3), round(float(p[1]), 3)])
            if ok(q):
                return q

    # ---- everything
    def run(s):
        s.turn_over()
        s.trim_paving()
        s.old_masonry()
        before = {h: h.depth for h in s.houses}
        s.shorten()
        s.drop_covered()
        s.collision(before)
        s.flanks()
        s.obstacles()
        s.choose_shops()
        s.shops()
        fronts = [f for h in s.houses for f in (h.fronts[1:] if h.corner else h.fronts)]
        s.neighbours(fronts + [h.main for h in s.huts])
        s.choose_grounds(fronts + [h.main for h in s.huts])
        s.choose_uppers([f for f in fronts if f.f])
        s.hues = paint([*s.houses, *s.rows, *s.huts])
        for h in s.houses:
            s.build(h)
        s.boards()
        for h in s.houses:
            s.wall_pieces(h)
        s.background()
        s.gone += [r for n, r in ((s.city.name(r), r) for r in s.city.layout['instances']) if 'b' not in r and re.match('K_(facade|ground|roof)', n)]
        s.street()
        spot = lambda r: [(r['p'][0] + a, r['p'][2] + b) for a, b in ((-.2, -.2), (.2, -.2), (.2, .2), (-.2, .2))]
        s.new = [r for r in s.new if not s.city.name(r).startswith('P_prop') or not any(s.solid.hits(spot(r), r['p'][1], r['p'][1] + .5))]
        for u in s.units:
            s.stats[f'shops {u.d}'] += 1
        s.stats['shops'] = len(s.units)
        s.stats['shops with a blade instead of a board'] = sum(not u.name and bool(u.blade) for u in s.units if not u.house.place)
        s.stats['shops without any sign'] = sum(not u.name and not u.blade for u in s.units if not u.house.place)
        homes = sum(v for k, v in s.stats.items() if k.startswith('mahalle'))
        s.stats['mahalle: signed fronts before'], s.stats['mahalle: of them homes now'] = s.mahalle, homes


GARAGE = dict(w4_c=(.45, 2.35), w6_d=(.5, 3.1), w6_f=(3.2, 5.5), w8_d=(.5, 3.2), w8_f=(4.9, 7.5))


class Wall:
    """Finds places for loose pieces on one finished front: bare wall for what is screwed to it."""

    def __init__(s, placer, house, front):
        s.p, s.h, s.f = placer, house, front
        s.nx, s.nz = int(front.w / CELL), int((GF + front.f * FH - SKIRT) / CELL)
        s.bare, s.out, s.hole = np.zeros((s.nx, s.nz), bool), np.full((s.nx, s.nz), 9.), np.ones((s.nx, s.nz), bool)
        for m, x, sx in [*front.ground, *([(front.up, 0, front.sx)] if front.up else [])]:
            q = KIT.shape[m]
            i = np.arange(max(0, int(x / CELL)), min(s.nx, int((x + int(m[6]) * sx) / CELL)))
            k = np.clip((((i + .5) * CELL - x) / sx - q.x0) / CELL, 0, q.out.shape[0] - 1).astype(int)
            z = SKIRT + (np.arange(s.nz) + .5) * CELL
            j = np.nonzero((z >= q.z0) & (z < q.z0 + q.out.shape[1] * CELL))[0]
            l = np.clip(((z[j] - q.z0) / CELL).astype(int), 0, q.out.shape[1] - 1)
            out = np.nan_to_num(q.out[np.ix_(k, l)], nan=-1)
            old = s.out[np.ix_(i, j)]
            up = (old > 8) | (out > old)          # cumba feet hang over the ground floor
            for a, b in ((s.out, out), (s.bare, q.wall[np.ix_(k, l)]), (s.hole, q.hole[np.ix_(k, l)])):
                part = a[np.ix_(i, j)]
                part[up] = b[up]
                a[np.ix_(i, j)] = part
        if house.shop and front is house.main:
            s.block(0, front.w, 2.6, 3.42)
            s.bare[:, :int((GF - SKIRT) / CELL)] = False
        if house.place and front is house.main:
            a, b, _ = SIGN['board']
            s.block(.3, front.w - .3, a, b)
            s.block(*SIGN['blade'])

    @staticmethod
    def holes(f, module, x0, x1, z0, z1):
        h = KIT.shape[module]
        i0, i1 = (int((x / f.sx - h.x0) / CELL) for x in (x0, x1))
        j0, j1 = (int((z - h.z0) / CELL) for z in (z0, z1))
        return bool(h.hole[max(i0, 0):i1 + 1, max(j0, 0):j1 + 1].any())

    def block(s, x0, x1, z0, z1):
        """Nothing else goes here."""
        i0, i1, j0, j1 = max(0, int(x0 / CELL)), int(x1 / CELL) + 1, max(0, int((z0 - SKIRT) / CELL)), int((z1 - SKIRT) / CELL) + 1
        s.bare[i0:i1, j0:j1] = False
        s.hole[i0:i1, j0:j1] = True

    def fit(s, name, ok, x, z, reach, pad=.05, z_reach=None):
        """Nearest spot to (x, z) where the piece covers only cells of `ok` and stands clear of the houses next door."""
        lo, hi = KIT.box[name]
        a, b = round((lo[0] - pad) / CELL), round((hi[0] + pad) / CELL)
        c, d = round((lo[2] - pad) / CELL), round((hi[2] + pad) / CELL)
        bad = np.pad((~ok).astype(np.int32).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        i, j = np.arange(-a, s.nx - b), np.arange(-c, s.nz - d)
        if not len(i) or not len(j):
            return
        n = bad[np.ix_(i + b, j + d)] - bad[np.ix_(i + a, j + d)] - bad[np.ix_(i + b, j + c)] + bad[np.ix_(i + a, j + c)]
        X, Z = i * CELL, SKIRT + j * CELL
        far = np.abs(X - x)[:, None] + np.abs(Z - z)[None]
        far[(n > 0) | (np.abs(X - x)[:, None] > reach) | (np.abs(Z - z)[None] > (reach if z_reach is None else z_reach))] = 99
        for k in np.argsort(far, axis=None, kind='stable')[:200:20]:
            u, v = np.unravel_index(k, far.shape)
            if far[u, v] > 98:
                return
            box = s.f.quad(X[u] + lo[0], X[u] + hi[0], .03, -lo[1]), s.f.y + Z[v] + lo[2], s.f.y + Z[v] + hi[2]
            if not s.p.clashes(s.f, [box]):
                return float(X[u]), float(Z[v]), box

    def hang(s, name, spot, scale=None, out=0.):
        x, z, box = spot
        lo, hi = KIT.box[name]
        s.p.put(name, s.f, x=x, z=z, out=out, scale=scale)
        s.block(x + lo[0], x + hi[0], z + lo[2], z + hi[2])
        s.p.things.add(*box, 'front', s.f)
        s.p.stats[name.rsplit('_', 1)[0] if name[-2] == '_' else name] += 1

    def dress(s, old):
        f, top = s.f, GF + s.f.f * FH
        at = lambda r: (f.local((r['p'][0], r['p'][2]))[0], r['p'][1] - f.y)
        kinds = defaultdict(list)
        for n, r in old:
            kinds[n].append(at(r))
        key = (*f.p, round(f.a, 3))
        shallow = (s.out < .14) & ~s.hole
        for x, _ in kinds['K_drainpipe_h10'][:1]:
            s.pipe(x, shallow, top)
        for x, z in kinds['K_ac']:
            m = f"P_deco_ac_{'ab'[rnd('ac', x, *key) < .5]}"
            spot = s.fit(m, s.bare, min(max(x, .7), f.w - .7), z, 4)
            if spot:
                s.hang(m, spot)
        for x, z in kinds['K_laundry_w3']:
            m = f"P_deco_laundry_{'ab'[rnd('wash', *key) < .5]}"
            shallow = (s.out < .14) & ~s.hole
            floor = GF + FH * max(1, round((z - GF) / FH))
            spot = s.fit(m, shallow, x, floor + .5, 5, 0, .35)
            if spot:
                s.hang(m, spot)
        boxes = kinds['K_pot_box'] + [q for q in kinds['K_pot_hanging'] if rnd('box', *q, *key) < .45]
        for x, z in boxes:
            s.window_box(x, z, key)
        for x, z in kinds['K_pot_hanging'][:2]:
            if (x, z) not in boxes:
                spot = s.fit('P_prop_pot_g', s.bare, x, z, 1.5)
                if spot:
                    s.hang('P_prop_pot_g', spot)
        home = not (s.h.shop and f is s.h.main)
        if home:
            doors = KIT.doors[f.ground[0][0]]
            if kinds['K_lamp_wall'] and doors:
                spot = s.fit('P_deco_lampwall', s.bare, doors[0][0] * f.sx + .8, 2.45, 1.6, z_reach=.5)
                if spot:
                    s.hang('P_deco_lampwall', spot)
            if rnd('meter', *key) < .3 and doors:
                spot = s.fit('P_deco_meter', s.bare, doors[0][0] * f.sx - .9, 1.6, 2.5, z_reach=.35)
                if spot:
                    s.hang('P_deco_meter', spot)
        if kinds['K_ivy'] or home and rnd('ivy', *key) < .06:
            m = f"P_deco_ivy_{'ab'[rnd('ivy2', *key) < .5]}"
            spot = s.fit(m, s.bare, f.w / 2, GF + 2, f.w, z_reach=2)
            if spot:
                s.hang(m, spot)

    def pipe(s, x, ok, top):
        name = 'P_deco_pipe_h10'
        lo, hi = KIT.box[name]
        low = level(s.f, s.p.under, x)
        k = (top - .28 - low) / hi[2]
        j0 = int((max(low, -1) + .05 - SKIRT) / CELL)
        good = ok[:, j0:int((top - .3 - SKIRT) / CELL)].all(1)
        spots = [i for i in range(3, s.nx - 3) if good[i - 2:i + 3].all()]
        for i in sorted(spots, key=lambda i: min(i, s.nx - i)):
            q = i * CELL
            if min(q, s.f.w - q) > .9:
                return
            box = s.f.quad(q - .13, q + .13, .03, -lo[1]), s.f.y + low, s.f.y + top - .3
            if not s.p.clashes(s.f, [box]):
                s.p.put(name, s.f, x=q, z=low, scale=[1, k, 1])
                s.block(q - .15, q + .15, SKIRT, top)
                s.p.things.add(*box, 'front', s.f)
                s.p.stats['P_deco_pipe'] += 1
                return

    def window_box(s, x, z, key):
        """A flower box on the sill of the nearest plain window upstairs."""
        if not s.f.up:
            return
        best = None
        for x0, x1, z0, z1 in windows(s.f.up):
            c = (x0 + x1) / 2 * s.f.sx
            i, j = int(c / CELL), int((z0 - SKIRT) / CELL)
            if (x1 - x0) * s.f.sx < .6 or s.out[i, max(j - 8, 0):j + 8].max() > .3 or not s.window_free(c, z0):
                continue
            d = abs(c - x) + abs(z0 - z)
            if d < 4 and (best is None or d < best[0]):
                best = d, c, z0, (x1 - x0) * s.f.sx
        if best:
            _, c, z0, w = best
            m = f"P_deco_flowerbox_{'abc'[int(rnd('fb', c, z0, *key) * 3)]}"
            lo, hi = KIT.box[m]
            k = min(1, w / (hi[0] - lo[0]))
            out, z = .1, z0 - .02
            box = s.f.quad(c - .5, c + .5, .03, .33), s.f.y + z, s.f.y + z + hi[2]
            if not s.p.clashes(s.f, [box]):
                s.p.put(m, s.f, x=c, z=z, out=out, scale=[k, 1, 1])
                s.used.append((c, z0))
                s.block(c - .5, c + .5, z0 - .2, z0 + .45)
                s.p.things.add(*box, 'front', s.f)
                s.p.stats['P_deco_flowerbox'] += 1

    used = ()

    def window_free(s, c, z0):
        if not s.used:
            s.used = []
        return all(abs(c - a) > .5 or abs(z0 - b) > .5 for a, b in s.used)


_windows = {}


def windows(module):
    """Glazed openings in the wall plane of a module, by its glass: (x0, x1, z0, z1)."""
    if module not in _windows:
        from scipy.ndimage import binary_closing, label
        q = KIT.shape[module]
        lab, n = label(binary_closing(q.hole & (np.nan_to_num(q.out, nan=9) < .02), np.ones((5, 5))))
        out = []
        for k in range(1, n + 1):
            i, j = np.nonzero(lab == k)
            b = q.x0 + i.min() * CELL, q.x0 + (i.max() + 1) * CELL, q.z0 + j.min() * CELL, q.z0 + (j.max() + 1) * CELL
            if b[1] - b[0] > .45 and .9 < b[3] - b[2] < 1.95:
                out.append(b)
        _windows[module] = out
    return _windows[module]


# ---- writing ----------------------------------------------------------------------------------------------------------------------
def write(placer, dest):
    """Carries the changes into the tiles, the layout, the far layer and the manifest."""
    city = placer.city
    gone = {id(r) for r in placer.gone}
    idents = {City.ident(r) for r in placer.gone}
    stand = {id(r) for r in city.lods if r is not None}
    assert not gone & stand
    for k, t in city.tiles.items():
        t['placements'] = [r for r in t['placements'] if City.ident(r) not in idents]
    city.layout['instances'] = [r for r in city.layout['instances'] if id(r) not in gone]
    for r in placer.new:
        k = city.far['buildings'][r['b']]['tile'] if 'b' in r else city.key(r['p'][0], r['p'][2])
        city.tiles[k]['placements'].append(r)
        city.layout['instances'].append(dict(r))
    for b, r in zip(city.far['buildings'], city.lods):
        b['lod'] = r
    city.far['fillers'] = [h.rec for h in placer.rows]
    used = sorted({r['m'] for r in city.layout['instances']})       # the module list holds what stands in the city, no more
    index = {m: i for i, m in enumerate(used)}
    names = [city.modules[m] for m in used]
    seen = set()
    for r in [*city.layout['instances'], *(r for t in city.tiles.values() for r in t['placements']), *(b['lod'] for b in city.far['buildings'] if b['lod']), *city.far['fillers']]:
        if id(r) not in seen:
            seen.add(id(r))
            r['m'] = index[r['m']]
    city.modules = city.manifest['modules'] = city.layout['modules'] = names
    city.touched, city.relayout = set(city.tiles), True
    city.save(dest)
    (Path(dest) / 'tiles/far.json').write_bytes(json.dumps(city.far, separators=(',', ':'), ensure_ascii=False).encode('utf8'))
    kit = Glb(ROOT / 'public/map/kit.glb')      # the map's own copy, with only what stands in it
    kit.drop(lambda n: n not in names)
    kit.save(Path(dest) / 'kit.glb')


def main():
    global KIT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--source', type=Path, default=ROOT / 'public/map/besiktas')
    ap.add_argument('--dest', type=Path)
    ap.add_argument('--homes', default='', help='building ids, comma separated')
    o = ap.parse_args()
    KIT = Kit()
    placer = Placer(City(o.source), [int(b) for b in o.homes.split(',') if b])
    placer.run()
    write(placer, o.dest or o.source)
    for k, v in placer.stats.most_common():
        print(f'{v:6} {k}')
    print('hues', dict(placer.hues.most_common()))
    print('trades', dict(Counter(u.trade for u in placer.units).most_common()))


if __name__ == '__main__':
    main()
