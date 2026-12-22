"""What a sound street is, shared by the pass that repairs it (touch_roads.py) and the sweep that checks it
(check_streets.py): carriageways, standing props and their footprints, the runtime street plates, doors, shop fronts.

Everything is in game axes (x, y up, z). Needs numpy and scipy.
"""
import json
import math
import re
from collections import defaultdict, namedtuple

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from touch_lib import ROOT

KIT = {n: m['bbox'] for n, m in json.loads((ROOT / 'assets/raw/map/kit/kit_manifest.json').read_text(encoding='utf8'))['modules'].items()}
# The painted kit's boxes are in game axes; like the others they are kept in the module's own: x, depth, up.
KIT.update((n, [m['min'][0], -m['max'][2], m['min'][1], m['max'][0], -m['min'][2], m['max'][1]])
           for n, m in json.loads((ROOT / 'public/map/kit3.json').read_text(encoding='utf8')).items())
PAINTED = {'P_prop_' + a: 'K_' + b for a, b in (
    ('lamp', 'lamp_street'), ('tree', 'tree'), ('bench', 'bench'), ('bin', 'trash'), ('board', 'aframe'), ('bollard', 'bollard'), ('bucket', 'bucket_f'),
    ('chairs', 'chairs'), ('crate', 'crate'), ('elecbox', 'elecbox'), ('planter', 'planter'), ('pot_g', 'pot_hang'), ('pot', 'pot'), ('scooter', 'scooter'),
    ('simit', 'simit_cart'), ('stool', 'stool'), ('teatable', 'tea'), ('tup', 'tup_cart'))}  # which kind a painted prop is
CLEAR = .05  # m two footprints may share
APART = .7  # m between the middles of two posts
FRONT = .9  # m kept free before a house front
STEPS = 5.  # m before a shop front without a stair

# ---- standing things: name prefix, rank (the lower one gives way), half footprint of a post (else the module's box)
Kind = namedtuple('Kind', 'prefix rank post')
KINDS = [Kind(*k) for k in (
    ('K_lamp_street', 100, .2), ('K_bus_stop', 90, .28), ('K_bus_shelter', 90, 0), ('K_sign_iskele', 88, .2), ('touch_', 85, 0), ('K_stall', 80, 0),
    ('K_elecbox', 75, 0), ('K_festoon_pole', 74, .15), ('K_kamyonet', 70, 0), ('K_container', 69, 0), ('K_tree', 60, .3), ('K_bench', 55, 0),
    ('K_parasol', 54, .25), ('K_tea', 52, 0), ('K_planter', 50, 0), ('K_simit_cart', 46, 0), ('K_tup_cart', 45, 0), ('K_bollard', 42, .18),
    ('K_trash', 40, 0), ('K_scooter', 35, 0), ('K_chairs', 30, 0), ('K_freezer', 29, 0), ('K_engine', 28, 0), ('K_oil', 28, 0), ('K_tyre', 28, 0),
    ('K_pallet', 28, 0), ('K_jerry', 28, 0), ('K_sacks', 28, 0), ('K_aframe', 25, 0), ('K_crate', 20, 0), ('K_stool', 18, 0),
    ('K_pot_hang', 0, 0), ('K_pot', 15, .22), ('K_bucket_f', 12, 0), ('K_cat', 5, 0))]
MAJOR = 35  # from this rank on nothing may stand in it; the small dressing below may touch its like
FLAT = re.compile('touch_(light|bunting|grate|pigeon|core_bed|bed|hedge|parasol)')  # laid out by touch_squares as one group
SETS = [{'K_tea', 'K_stool', 'K_parasol', 'K_chairs', 'K_crate', 'K_cat'}, {'K_kamyonet', 'K_oil', 'K_tyre', 'K_pallet', 'K_engine', 'K_jerry', 'K_crate', 'K_sacks'},
        {'K_stall', 'K_crate', 'K_stool', 'K_tea', 'K_cat'}]  # made to stand together
Prop = namedtuple('Prop', 'rec name kind quad y0 y1')


def kind_of(name):
    name = next((k for p, k in PAINTED.items() if name.startswith(p)), name)
    k = next((k for k in KINDS if name.startswith(k.prefix)), None)
    return k if k and k.rank and not FLAT.match(name) else None


def yaw(rec):
    x, y, z, w = rec['r']
    return math.atan2(2 * (x * z + w * y), 1 - 2 * (x * x + y * y))


def prop(rec, name):
    """The thing's footprint, or None for what doesn't stand on the ground."""
    k = kind_of(name)
    if not k:
        return None
    box = KIT.get(name, [-.5, -.5, 0, .5, .5, 2])
    s, a = rec.get('s', [1, 1, 1]), yaw(rec)
    x0, y0, x1, y1 = (-k.post, -k.post, k.post, k.post) if k.post else (box[0], box[1], box[3], box[4])
    c, n = math.cos(a), math.sin(a)
    quad = np.array([(rec['p'][0] + x * s[0] * c - y * s[2] * n, rec['p'][2] - x * s[0] * n - y * s[2] * c)
                     for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    return Prop(rec, name, k, quad, rec['p'][1], rec['p'][1] + box[5] * s[1])


def post(x, z, y, name, half=.1):
    return Prop(None, name, Kind(name, 200, half), np.array([(x - half, z - half), (x + half, z - half), (x + half, z + half), (x - half, z + half)]), y, y + 3)


def depth(a, b):
    """How far two convex quads reach into each other (m; <= 0: apart)."""
    d = 99.
    for q in (a, b):
        for k in range(2):
            e = q[k + 1] - q[k]
            n = np.array([-e[1], e[0]]) / max(math.hypot(*e), 1e-9)
            p, s = a @ n, b @ n
            d = min(d, min(p.max(), s.max()) - max(p.min(), s.min()))
    return d


def clash(a, b):
    """Do two props stand in each other?"""
    if a.y0 > b.y1 - .1 or b.y0 > a.y1 - .1 or abs(a.y0 - b.y0) > 1.5:
        return False
    ka, kb = a.kind.prefix, b.kind.prefix
    if any(ka in s and kb in s for s in SETS) or (ka == kb == 'touch_'):
        return False
    if a.kind.post and b.kind.post and min(a.kind.rank, b.kind.rank) >= MAJOR and math.dist(a.quad.mean(0), b.quad.mean(0)) < APART:
        return True
    d = depth(a.quad, b.quad)
    if max(a.kind.rank, b.kind.rank) >= MAJOR:
        return d > CLEAR
    side = min(math.dist(q[k], q[k + 1]) for q in (a.quad, b.quad) for k in range(2))
    return d > .6 * side


# ---- point queries on triangles
class Under:
    """Heights of the triangles over / under a point."""
    CELL = 4

    def __init__(s, tris):
        s.t, s.grid = np.asarray(tris, float), defaultdict(list)
        if len(s.t):
            lo, hi = (np.floor(f(s.t[:, :, [0, 2]], 1) / s.CELL).astype(int) for f in (np.min, np.max))
            for i in range(len(s.t)):
                for x in range(lo[i, 0], hi[i, 0] + 1):
                    for z in range(lo[i, 1], hi[i, 1] + 1):
                        s.grid[x, z].append(i)

    def __call__(s, x, z):
        ids = s.grid.get((math.floor(x / s.CELL), math.floor(z / s.CELL)))
        if not ids:
            return np.empty(0)
        t = s.t[ids]
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        f = lambda p, q: (q[:, 0] - p[:, 0]) * (z - p[:, 2]) - (q[:, 2] - p[:, 2]) * (x - p[:, 0])
        u, v, w = f(a, b), f(b, c), f(c, a)
        k = ((u >= 0) & (v >= 0) & (w >= 0)) | ((u <= 0) & (v <= 0) & (w <= 0))
        t, u, v, w = t[k], u[k], v[k], w[k]
        return (v * t[:, 0, 1] + w * t[:, 1, 1] + u * t[:, 2, 1]) / (u + v + w)

    def at(s, x, z, y, reach=.6):
        """The height closest to y within reach, or None."""
        q = s(x, z)
        q = q[np.abs(q - y) <= reach]
        return float(q[np.abs(q - y).argmin()]) if len(q) else None


def level(tris, least=.7):
    """The triangles that lie flat (either way up)."""
    n = np.cross(tris[:, 1, :3] - tris[:, 0, :3], tris[:, 2, :3] - tris[:, 0, :3])
    size = np.linalg.norm(n, axis=1)
    return tris[(size > 1e-6) & (np.abs(n[:, 1]) > least * size)]


class Walls:
    """The solid boxes of the houses and landmarks."""

    def __init__(s, tris):
        s.under = Under(level(tris, .3)[:, :, :3])

    def __call__(s, x, z, y):
        q = s.under(x, z)
        return len(q) > 1 and q.min() - .3 < y + .5 < q.max()


# ---- the road graph's carriageways
class Roads:
    def __init__(s, city):
        s.city = city
        rows = [(a[0], a[2], b[0], b[2], a[1], b[1], e['width'] / 2) for e in city['edges'] for a, b in zip(e['pts'], e['pts'][1:])]
        s.seg = np.array(rows)

    def gap(s, x, z, y):
        """Distance to the nearest kerb line of the streets at this height: negative on a carriageway."""
        a, d = s.seg[:, :2], s.seg[:, 2:4] - s.seg[:, :2]
        t = np.clip(((np.array([x, z]) - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
        g = np.hypot(*(a + d * t[:, None] - [x, z]).T) - s.seg[:, 6]
        g[np.abs(s.seg[:, 4] + (s.seg[:, 5] - s.seg[:, 4]) * t - y) > 3] = 99
        return float(g.min())


# ---- street-name plates: the rule of src/world/streetSigns.ts (keep the two in step)
PLATE = dict(w=1.1, along=1.5, post=.04, clear=.3)


def mouth(pts):
    x0, _, z0 = pts[0]
    for k in range(1, len(pts)):
        dx, dz = pts[k][0] - x0, pts[k][2] - z0
        if dx * dx + dz * dz >= 4 or k == len(pts) - 1:
            size = math.hypot(dx, dz)
            return (dx / size, dz / size) if size > 1e-4 else None


def plates(city, roads):
    """[(post x, z, ground y, plate's middle x, z, name)], one per junction and street name that has a free corner."""
    arms = [[] for _ in city['nodes']]
    for i, e in enumerate(city['edges']):
        arms[e['a']].append((i, True))
        arms[e['b']].append((i, False))
    out = []
    for node, inc in zip(city['nodes'], arms):
        names = {city['edges'][i].get('name') for i, _ in inc} - {None, ''}
        if not names or (len(inc) < 3 and len(names) < 2):
            continue
        done = set()
        for i, start in inc:
            e = city['edges'][i]
            d = mouth(e['pts'] if start else e['pts'][::-1])
            if not e.get('name') or e['name'] in done or not d:
                continue
            done.add(e['name'])
            spot = plate_spot(city, roads, node, e, d)
            if spot:
                out.append((*spot, e['name']))
    return out


def plate_spot(city, roads, node, e, d):
    right, side = (d[1], -d[0]), e['width'] / 2 + city['sidewalk'] * .45
    for more in (0, 1.5, 3):
        for s in (1, -1):
            dist = node['radius'] + PLATE['along'] + more
            x, z = (node[k] + d[j] * dist + right[j] * side * s for j, k in enumerate('xz'))
            far = PLATE['w'] / 2 + PLATE['post'] + .01
            ends = [(x + right[0] * far * k, z + right[1] * far * k) for k in (-1, 1)]
            if all(roads.gap(*q, node['y']) >= PLATE['clear'] for q in ends):
                return (*ends[0 if s > 0 else 1], node['y'] + city['curbH'], x, z)


# ---- fronts and doors
Front = namedtuple('Front', 'o u n width y door shop building')
DOOR = {4: 1.1, 6: 3., 8: 3.2}  # along a K_ground; a K_shop's is .95 m from its right end
HALF_DOOR = .4


def fronts(records, modules):
    out = []
    for r in records:
        m = re.match(r'(K|P)_(ground|shop|gr|sh)[a-z]*(?:_corner)?_w(\d)', modules[r['m']])
        if not m:
            continue
        size, a, s = int(m[3]), yaw(r), r.get('s', [1, 1, 1])[0]
        shop = m[2] in ('shop', 'sh')
        door = None if m[1] == 'P' else (size - .95 if shop else DOOR[size]) * s
        out.append(Front(np.array([r['p'][0], r['p'][2]]), np.array([math.cos(a), -math.sin(a)]), np.array([math.sin(a), math.cos(a)]),
                         size * s, r['p'][1], door, shop, r.get('b')))
    return out


class Fronts:
    def __init__(s, records, modules):
        s.all = fronts(records, modules)
        s.tree = cKDTree([f.o + f.u * f.width / 2 for f in s.all])

    def blocked(s, p):
        """The front that a prop stands before too closely: a big thing anywhere along it, a small one or the
        house's own dressing only at its door."""
        for i in s.tree.query_ball_point(p.quad.mean(0), 8):
            f = s.all[i]
            if f.building is None or abs(f.y - p.y0) > 2:
                continue
            a, h = (p.quad - f.o) @ f.u, (p.quad - f.o) @ f.n
            if h.max() < 0 or h.min() > FRONT - .02:
                continue
            whole = p.kind.rank >= MAJOR and p.rec.get('b') != f.building  # a shop's own tables stand before its window
            lo, hi = (0, f.width) if whole else (f.door - HALF_DOOR, f.door + HALF_DOOR) if f.door is not None else (0, 0)
            if a.max() > lo + .02 and a.min() < hi - .02:
                return f


def signed(records, modules):
    """[(building id, trade, x, y, z, outward normal)] of the shops: by their fascia, or by the painted kit's shop front."""
    out = []
    for r in records:
        name, a = modules[r['m']], yaw(r)
        painted = re.match(r'P_sh_w(\d)_(\w+)', name)
        if name.startswith('K_sign_f_') or painted and 'b' in r:
            x, y, z = r['p']
            if painted:  # its origin is the left end
                half = int(painted[1]) * r.get('s', [1])[0] / 2
                x, z = x + math.cos(a) * half, z - math.sin(a) * half
            out.append((r['b'], painted[2] if painted else name[9:], x, y, z, (math.sin(a), math.cos(a))))
    return out


def before(sign, steps):
    """Does a tread of the tree `steps` lie within STEPS m in front of this shop?"""
    _, _, x, _, z, n = sign
    return any(steps.query_ball_point((x + n[0] * d, z + n[1] * d), 1.2) for d in (1.5, 3, 4.5))


# ---- the faults of a standing thing
def dressing(p):
    """A house's own pots, cats and crates at its door: part of the house kit, not street furniture."""
    return p.rec is not None and 'b' in p.rec and p.kind.rank <= 20


class Standing:
    """Every prop of the map plus the posts the game adds at run time (street plates, direction signs)."""

    def __init__(s, records, modules, city, walls, road, stub):
        s.roads, s.walls, s.road, s.stub, s.front = Roads(city), walls, road, stub, Fronts(records, modules)
        s.all = [p for p in (prop(r, modules[r['m']]) for r in records) if p]
        s.count = len(s.all)  # the posts after these stay where they are
        s.all += [post(x, z, y, 'plate') for x, z, y, *_ in plates(city, s.roads)]
        s.all += [post(g['x'], g['z'], g['y'], 'sign') for g in city['signs'] if g['mount'] == 'post']
        s.alive = np.ones(len(s.all), bool)
        s.tree = cKDTree([p.quad.mean(0) for p in s.all])
        s.moved = []  # the ones that no longer stand where the tree has them

    def near(s, x, z):
        return [*s.tree.query_ball_point((x, z), 5), *s.moved]

    def fault(s, p, me=-1):
        """What is wrong with p, or None; of two things in each other only the lower one (rank, then order) is at fault."""
        x, z = p.quad.mean(0)
        if s.road.at(x, z, p.y0) is not None or s.stub.at(x, z, p.y0) is not None:
            return 'on a street'
        if s.walls(x, z, p.y0):
            return 'in a wall'
        if p.rec is not None and not dressing(p) and s.front.blocked(p):
            return 'before a door'
        for j in s.near(x, z):
            if j != me and s.alive[j] and clash(p, s.all[j]) and (me < 0 or (s.all[j].kind.rank, j) > (p.kind.rank, me)):
                return 'in each other'


# ---- rasters: the highest surface over each cell of a square, -1e9 where there is none
def raster(tris, x0, z0, cells, grid):
    top = np.full((cells, cells), -1e9)
    q = (tris[:, :, [0, 2]] - [x0, z0]) / grid - .5
    lo, hi = np.maximum(np.ceil(q.min(1)).astype(int), 0), np.minimum(np.floor(q.max(1)).astype(int), cells - 1)
    span = hi - lo + 1
    ok = (span > 0).all(1)
    q, lo, span, y = q[ok], lo[ok], span[ok], tris[ok][:, :, 1]
    size = span[:, 0] * span[:, 1]
    ends = np.r_[0, np.cumsum(size)]
    i = 0
    while i < len(q):
        j = max(i + 1, np.searchsorted(ends, ends[i] + 2_000_000) - 1)
        r = np.repeat(np.arange(i, j), size[i:j])
        k = np.arange(ends[j] - ends[i]) - np.repeat(ends[i:j] - ends[i], size[i:j])
        cx, cz = lo[r, 0] + k % span[r, 0], lo[r, 1] + k // span[r, 0]
        a, b, c = q[r, 0], q[r, 1] - q[r, 0], q[r, 2] - q[r, 0]
        with np.errstate(all='ignore'):
            d = b[:, 0] * c[:, 1] - c[:, 0] * b[:, 1]
            u = ((cx - a[:, 0]) * c[:, 1] - c[:, 0] * (cz - a[:, 1])) / d
            v = (b[:, 0] * (cz - a[:, 1]) - (cx - a[:, 0]) * b[:, 1]) / d
            m = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        r = r[m]
        np.maximum.at(top, (cz[m], cx[m]), y[r, 0] + u[m] * (y[r, 1] - y[r, 0]) + v[m] * (y[r, 2] - y[r, 0]))
        i = j
    return top


def spots(mask, x0, z0, grid):
    """The connected areas of a raster mask: [(m2, middle x, middle z, their cells' middles)]."""
    lab, _ = ndimage.label(mask)
    out = []
    for i, box in enumerate(ndimage.find_objects(lab), 1):
        iz, ix = np.nonzero(lab[box] == i)
        at = np.c_[x0 + (ix + box[1].start + .5) * grid, z0 + (iz + box[0].start + .5) * grid]
        out.append((len(at) * grid * grid, *at.mean(0), at))
    return out
