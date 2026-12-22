"""Shop signs: enough trades and names that one street view does not repeat itself.

kit: the sign atlas gets a second half (sign_art.py) under the old one. A texture transform on M_signs keeps every
existing UV valid (v 0..1 = the old half, 1..2 = the new one), so landmark lettering stays as it is. The shop fronts,
ground floors, hanging boards and blades lose their painted-on signs; each text and icon becomes its own small module
(K_sign_f_ fascia, K_sign_b_ blade, K_sign_i_ icon board, K_sign_2_ second board).
run: hangs those back on the bare boards. Texts are chosen by position alone: trades that suit the front, as unlike as
possible to every sign that shares a street view with it. Fronts inside the landmark footprints keep their old texts.
"""
import math
from collections import defaultdict

import numpy as np
from PIL import Image

import sign_art as art
from touch_lib import City

FAMILY = {'lokanta': 'meal', 'kebab': 'meal', 'lahmacun': 'meal', 'cayocagi': 'tea', 'tea': 'tea', 'berber': 'barber',
          'kuafor': 'barber', 'terzi': 'tailor', 'bufe': 'bufe', 'bakery': 'bakery', 'icecream': 'icecream', 'kuyumcu': 'jewel',
          'baharat': 'spice', 'hali': 'carpet', 'kunduraci': 'shelves', 'grocer': 'fruit', 'florist': 'flower'}
SHAPES = (5, 7, 10.4)  # fascia boards, width : height
BLADE_SHAPE = 8.
SHOP_BOARD, GROUND_BOARD = .54, .44  # tallest board the fascia timber takes (m)
MIN_BOARD = .26
KEEP_LANDMARK_SHOPS = True  # the ordinary shops inside the landmark footprints keep their old texts
LOOSE = 'tea bread scissors spool key coffee simit flower book watch glasses camera shirt nuts cake jar bag gift teapot'.split()
VIEW, STEP, CONE, ASIDE = 65, 10, math.cos(math.radians(48)), 35  # what one street view takes in (m)
SWAPS = {(1782, 'K_ground_w8_cream_f'): 'K_ground_w8_turquoise_e'}  # cityMap.ts shows another module here
KIT2 = (2048, 1024)


# ---------------------------------------------------------------- signs painted on the base kit
def quads(m):
    """(centre, normal, right, up, uv centre) of every sign quad of a primitive; right and up span the quad."""
    out = []
    for a, b in zip(m.I[::2], m.I[1::2]):
        ids = np.unique(np.r_[a, b])
        P, U = m.P[ids].astype(float), m.UV[ids].astype(float)
        X = np.linalg.lstsq(np.c_[U, np.ones(len(ids))], P, rcond=None)[0]
        du, dv = np.ptp(U, 0)
        out.append((P.mean(0), m.N[ids].mean(0), X[0] * du, -X[1] * dv, U.mean(0)))
    return out


def cell(uv, mat):
    """What an old cell says: ('word' | 'icon', name) or None."""
    if mat == 'M_signs':
        x, y = uv * 1024
        # rows run bottom-up in the painted order
        return ('word', art.WORDS1[(7 - int(y // 48)) * 2 + int(x // 512)]) if y < 384 else \
            ('icon', art.ICONS1[(3 - int((y - 384) // 160)) * 4 + int(x // 256)])
    x, y = uv * KIT2
    if x > 1024 or y < 192:
        return None
    return ('word', art.WORDS2[(7 - int((y - 192) // 64)) * 2 + int(x // 512)]) if y < 704 else \
        ('icon', art.ICONS2[(1 - int((y - 704) // 160)) * 4 + int(x // 256)])


def bare(name):
    """Modules that hand their signs over to separate ones; the delivery places' fronts (_n) keep theirs."""
    if name.endswith(('_n', '_mechanic')) or name == 'K_sign_iskele':
        return False
    return name.startswith(('K_shop_', 'K_ground_', 'K_blade_')) or name.startswith('K_sign_') and name[7:] in art.ICONS1


class Front:
    """Where a module carries signs: fascia / second (centre, width, height, word), blades and icon boards."""

    def __init__(s, glb, name, node):
        s.name, s.fascia, s.second, s.blades, s.icons, shutter = name, None, None, [], [], False
        for p in glb.prims(node):
            mat = glb.material(p)
            if mat not in ('M_signs', 'M_kit2'):
                continue
            for c, n, r, u, uv in quads(glb.read(p)):
                what = cell(uv, mat)
                if what is None:
                    x, y = uv * KIT2
                    shutter |= 1024 <= x < 1280 and 512 <= y < 768
                    continue
                w, h = np.linalg.norm(r), np.linalg.norm(u)
                if n[2] > .9:
                    if w < 1.5:
                        continue  # freezer labels
                    if c[1] > 3.6:
                        s.second = c, w, h, what[1]
                    else:
                        s.fascia = c, w, h, what[1]
                elif n[0] > .9:  # one entry per board: its two faces are centred on it
                    c = c - [.031 if what[0] == 'word' else .036, 0, 0]
                    (s.blades if what[0] == 'word' else s.icons).append((c, w, h, math.atan2(u[2], u[1]), what[1]))
        if s.fascia:
            c, w, h, word = s.fascia
            if name.startswith('K_shop_'):
                s.fascia = c, int(name[8]) - .5, SHOP_BOARD, word
                s.family = FAMILY.get(name.split('_', 3)[3])  # none for the delivery places' fronts
            else:
                s.fascia = c, w, GROUND_BOARD, word
                is_open = name.endswith('_e') or not shutter
                s.family = {'BAKKAL': 'fruit', 'ÇİÇEKÇİ': 'flower'}.get(word, 'open') if is_open else 'shut'


def fronts(glb):
    return {n: f for n, node in glb.nodes() if n.startswith(('K_shop_', 'K_ground_', 'K_blade_', 'K_sign_'))
            and not n.endswith('_mechanic') and n != 'K_sign_iskele'
            for f in [Front(glb, n, node)] if f.fascia or f.blades or f.icons}


# ---------------------------------------------------------------- kit modules
def strips(glb, sheet_at):
    """{key: (material, six u stops px, y px, height px, texture size)}: end, stretch, text, stretch, end."""
    out = {}
    for key, (x, y, w, h) in sheet_at.items():
        if not key.startswith('icon:'):
            k = art.CAP
            out[key] = 'M_signs', [x, x + k, x + k + 2, x + w - k - 2, x + w - k, x + w], y + 1024, h, (1024, 1024)
    for words, size, h, top, image, mat, k, known in ((art.WORDS1, (1024, 1024), 48, 0, 'kit_signs', 'M_signs', 7, art.OLD),
                                                      (art.WORDS2, KIT2, 64, 192, 'kit2', 'M_kit2', 16, art.OLD2)):
        px = np.asarray(glb.image(image).convert('RGB')).astype(int)
        for i, word in enumerate(words):
            if word not in known:
                continue
            x, y = i % 2 * 512, top + (7 - i // 2) * h
            row = px[y + h // 4:y + h * 3 // 4, x + 40:x + 472]
            ink = np.nonzero((abs(row - row[:, :1]).sum(2) > 90).any(0))[0]
            a, b = x + 40 + ink[0] - 6, x + 40 + ink[-1] + 7
            out[word] = mat, [x + 1, x + 1 + k, x + 3 + k, a, b, x + 509 - k, x + 511 - k, x + 511], y + 1, h - 2, size
    return out


def natural(stops):
    """Board width in px without any stretch."""
    return stops[1] - stops[0] + stops[-1] - stops[-2] + stops[-3 if len(stops) == 6 else 4] - stops[2 if len(stops) == 6 else 3] + 4


def shapes(strip):
    n = natural(strip[1]) / strip[3]
    return [a for a in SHAPES if a >= n] or [round(n, 2)]


class Builder:
    """Sign quads as plain glTF buffers in two shared views: a fraction of a Draco primitive's overhead each."""

    def __init__(s, glb):
        s.glb, s.pos, s.uv, s.nodes, s.shared = glb, [], [], [], {}

    def add(s, name, mat, P, N, U):
        """Rows of vertices: P (faces, columns, 2, 3), N (faces, 3), U (faces, columns, 2, 2)."""
        s.nodes.append((name, mat, np.asarray(P, np.float32), np.asarray(N, np.float32), np.asarray(U, np.float32)))

    def view(s, raw, stride=None):
        s.glb.views.append(raw)
        s.glb.doc['bufferViews'].append({'buffer': 0, **({'byteStride': stride} if stride else {})})
        return len(s.glb.views) - 1

    def flush(s):
        doc = s.glb.doc
        acc, mats = doc['accessors'], [m['name'] for m in doc['materials']]
        pos, uv = (np.concatenate([n[k].reshape(-1, w) for n in s.nodes]) for k, w in ((2, 3), (4, 2)))
        vp, vu = s.view(pos.tobytes(), 12), s.view(uv.tobytes(), 8)

        def accessor(view, at, count, comp, kind, **more):
            acc.append({'bufferView': view, 'byteOffset': at, 'componentType': comp, 'count': count, 'type': kind, **more})
            return len(acc) - 1
        at = 0
        for name, mat, P, N, U in s.nodes:
            faces, cols = P.shape[:2]
            n, flat = faces * cols * 2, P.reshape(-1, 3)
            key = faces, cols, N.tobytes()
            if key not in s.shared:
                tri = [i + f * cols * 2 for f in range(faces) for c in range(cols - 1) for i in (2*c, 2*c + 2, 2*c + 3, 2*c, 2*c + 3, 2*c + 1)]
                s.shared[key] = [accessor(s.view(np.repeat(N, cols * 2, 0).tobytes()), 0, n, 5126, 'VEC3'),
                                 accessor(s.view(np.full((n, 4), 65535, np.uint16).tobytes()), 0, n, 5123, 'VEC4', normalized=True),
                                 accessor(s.view(np.array(tri, np.uint16).tobytes()), 0, len(tri), 5123, 'SCALAR')]
            normal, colour, index = s.shared[key]
            position = accessor(vp, at * 12, n, 5126, 'VEC3', min=[float(v) for v in flat.min(0)], max=[float(v) for v in flat.max(0)])
            doc['meshes'].append({'primitives': [{'attributes': {
                'POSITION': position, 'NORMAL': normal, 'TEXCOORD_0': accessor(vu, at * 8, n, 5126, 'VEC2'), 'COLOR_0': colour},
                'indices': index, 'material': mats.index(mat)}]})
            doc['nodes'].append({'mesh': len(doc['meshes']) - 1, 'name': name})
            doc['scenes'][doc.get('scene', 0)]['nodes'].append(len(doc['nodes']) - 1)
            at += n
        s.glb.dirty = True


def board(strip, shape):
    """A board of height 1 and width `shape` around the origin: (columns, 2) x / y and uv, bottom vertex first."""
    _, u, y, h, (tw, th) = strip
    slack = (shape * h - natural(u)) / 2
    if len(u) == 6:
        x = [0, u[1] - u[0], u[2] - u[0] + slack, u[3] - u[0] + slack, u[4] - u[0] + 2 * slack, u[5] - u[0] + 2 * slack]
    else:  # an old cell: its own plain margin is skipped
        k, t = u[1] - u[0], u[4] - u[3]
        x = [0, k, k + 2 + slack, k + 2 + slack, k + 2 + slack + t, k + 2 + slack + t, k + 4 + 2 * slack + t, 2 * k + 4 + 2 * slack + t]
    xy = [[(q / h - shape / 2, -.5), (q / h - shape / 2, .5)] for q in x]
    return np.array(xy), np.array([[(q / tw, (y + h) / th), (q / tw, y / th)] for q in u])


def kit(glb):
    sheet, at = art.sheet()
    parts = strips(glb, at)
    b = Builder(glb)
    for key, strip in parts.items():
        second = key.startswith('2:')
        name = art.slug(key.removeprefix('2:'))
        for i, shape in enumerate([natural(strip[1]) / strip[3]] if second else shapes(strip)):
            xy, uv = board(strip, shape)
            P = np.concatenate([xy, np.zeros((*xy.shape[:2], 1))], 2)
            b.add(f'K_sign_2_{name}' if second else f'K_sign_f_{name}_{i}', strip[0], [P], [(0, 0, 1)], [uv])
        if not second:
            xy, uv = board(strip, max(BLADE_SHAPE, natural(strip[1]) / strip[3]))
            faces = [np.stack([np.full(xy.shape[:2], k * .031), xy[..., 0], k * xy[..., 1]], 2) for k in (1, -1)]
            b.add('K_sign_b_' + name, strip[0], faces, [(1, 0, 0), (-1, 0, 0)], [uv, uv])
    for name in [*art.ICONS1, *art.ICONS2, *art.ICONS]:
        mat, size = 'M_signs', (1024, 1024)
        if name in art.ICONS:
            x, y, w, h = at['icon:' + name]
            y += 1024
        else:
            k = (art.ICONS1 if name in art.ICONS1 else art.ICONS2).index(name)
            x, y, w, h = k % 4 * 256 + 2, 384 + (3 - k // 4) * 160 + 2, 252, 156
            if name in art.ICONS2:
                y, mat, size = 704 + (1 - k // 4) * 160 + 2, 'M_kit2', KIT2
        uv = np.array([[(q / size[0], (y + h) / size[1]), (q / size[0], y / size[1])] for q in (x, x + w)])
        faces = [[[(k * .036, v, -k * u) for v in (-.3, .3)] for u in (-.5, .5)] for k in (1, -1)]
        b.add('K_sign_i_' + name, mat, faces, [(1, 0, 0), (-1, 0, 0)], [uv, uv])
    b.flush()

    for name, node in glb.nodes():
        if bare(name):
            keep = []
            for p in glb.prims(node):
                mat = glb.material(p)
                sign = mat == 'M_signs' or mat == 'M_kit2' and all(cell(q[4], mat) for q in quads(glb.read(p)))
                if not sign:
                    keep.append(p)
            glb.doc['meshes'][node['mesh']]['primitives'] = keep

    both = Image.new('RGB', (1024, 2048))
    both.paste(glb.image('kit_signs').convert('RGB'), (0, 0))
    both.paste(sheet, (0, 1024))
    glb.set_image('kit_signs', both, 84)
    m = next(m for m in glb.doc['materials'] if m['name'] == 'M_signs')
    for info in (m['pbrMetallicRoughness']['baseColorTexture'], m['emissiveTexture']):
        info['extensions'] = {'KHR_texture_transform': {'scale': [1, .5]}}
    glb.doc['extensionsUsed'].append('KHR_texture_transform')


# ---------------------------------------------------------------- placements
def turn(q, v):
    v, w = np.asarray(v, float), np.array(q[:3])
    t = 2 * np.cross(w, v)
    return v + q[3] * t + np.cross(w, t)


def tilted(q, a):
    """q after a turn by a about the local x axis."""
    x, y, z, w = q
    s, c = math.sin(a / 2), math.cos(a / 2)
    return [w * s + x * c, y * c + z * s, z * c - y * s, w * c - x * s]


class Spot:
    """A placement that carries signs, in the frame cityMap.ts draws it in."""

    def __init__(s, rec, front):
        s.rec, s.front, s.b = rec, front, rec.get('b')
        s.q, s.s = rec['r'], np.array(rec.get('s') or [1., 1., 1.])
        s.o = np.array(rec['p'], float)
        s.n = turn(s.q, (0, 0, 1))
        if rec.get('tint') == .5 and front.name.startswith('K_ground_w') and front.name.endswith(('_d', '_e')):
            s.o += s.n * max(0., .29 * s.s[2] - .05)  # returnClearance in cityMap.ts
        s.text, s.icons, s.old = None, None, front.fascia and front.fascia[3]

    def at(s, c):
        return s.o + turn(s.q, c * s.s)


def order(r):
    return r['p'][0], r['p'][2], r['p'][1], r['r'][1], r['m']


def shared_views(city, P, N):
    """1 where two signs show up in one street view, more when they are close neighbours."""
    n = len(P)
    W = np.zeros((n, n), np.float32)
    for e in city.city['edges']:
        pts = np.array(e['pts'], float)[:, [0, 2]]
        seg = np.hypot(*np.diff(pts, axis=0).T)
        run = np.r_[0, np.cumsum(seg)]
        for d in np.arange(0, run[-1] + STEP, STEP):
            k = min(np.searchsorted(run, min(d, run[-1]), 'right') - 1, len(seg) - 1)
            v = (pts[k + 1] - pts[k]) / seg[k]
            rel = P - (pts[k] + v * (min(d, run[-1]) - run[k]))
            dist, ahead = np.hypot(*rel.T), rel @ v
            seen = (dist < VIEW) & (dist > 3) & (abs(rel @ [-v[1], v[0]]) < ASIDE) & ((rel * N).sum(1) < -.5)
            for way in (1, -1):
                i = np.nonzero(seen & (ahead * way > dist * CONE))[0]
                W[np.ix_(i, i)] = 1
    near = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1])
    W = np.maximum(W, .15 * (near < 30))
    W += .5 * (near < 22) * (W == 1)
    np.fill_diagonal(W, 0)
    return W, near


def spread(W, K, unary, fixed):
    """Picks a column of `unary` per row so that sum of W[i, j] * K[pick i, pick j] stays low: greedy, then sweeps."""
    n, t = unary.shape
    pick, C, use = np.full(n, -1), np.zeros((n, t)), np.zeros(t)

    def put(i, k):
        for old, sign in ((pick[i], -1), (k, 1)):
            if old >= 0:
                C[:] += sign * W[:, i, None] * K[old]
                use[old] += sign
        pick[i] = k
    for i in range(n):
        if fixed[i] >= 0:
            put(i, fixed[i])
    for sweep in range(12):
        moved = 0
        for i in range(n):
            if fixed[i] >= 0:
                continue
            cost = np.round(C[i] + unary[i] + .02 * (use - (np.arange(t) == pick[i])), 4)
            k = int(np.argmin(cost))
            if pick[i] < 0 or cost[k] < cost[pick[i]] - 1e-3:
                put(i, k)
                moved += 1
        if not moved:
            break
    return pick


def run(city: City, stats):
    from touch_city import base_kit
    glb = base_kit()
    known, parts = fronts(glb), strips(glb, art.sheet()[1])
    spots = []
    for r in sorted(city.layout['instances'], key=order):
        name = city.name(r)
        name = SWAPS.get((r.get('b'), name), name)
        if name in known:
            spots.append(Spot(r, known[name]))
    shops = [s for s in spots if s.front.fascia]
    texts = list(art.TEXTS)
    column = {t: i for i, t in enumerate(texts)}
    trade, kinds, icons = ([v[k] for v in art.TEXTS.values()] for k in range(3))
    first = [i.split()[0] for i in icons]
    same = lambda a: np.array([[x == y for y in a] for x in a], float)
    K = 10 * same(texts) + 8 * same(trade) + 1.5 * same(first)
    kept = {id(s) for s in spots if KEEP_LANDMARK_SHOPS and city.landmark(s.o[0], s.o[2])}
    frozen = lambda s: not bare(s.front.name) or id(s) in kept

    # fascia boards: the size every text would get on every front
    unary, fits = np.zeros((len(shops), len(texts))), {}
    for i, s in enumerate(shops):
        _, w, h, _ = s.front.fascia
        for j, t in enumerate(texts):
            best = [(min(h * s.s[1], w * s.s[0] / a), k) for k, a in enumerate(shapes(parts[t]))]
            tall = max(b[0] for b in best)
            fits[i, j] = max((k, b) for b, k in best if b > .93 * tall)
            unary[i, j] = (0 if s.front.family in kinds[j].split() else 500) + (50 if tall < MIN_BOARD else 9 * max(0, .4 - tall))
    P, N = (np.array([v[[0, 2]] for v in a]) for a in ([s.at(s.front.fascia[0]) for s in shops], [s.n for s in shops]))
    W, _ = shared_views(city, P, N)
    pick = spread(W, K, unary, [column[s.old] if frozen(s) else -1 for s in shops])
    for s, k in zip(shops, pick):
        s.text, s.icons = texts[k], icons[k].split()

    of_building = defaultdict(list)
    for s in shops:
        of_building[s.b].append(s)
    alone = []
    for s in spots:
        if not s.front.fascia:
            own = of_building.get(s.b, []) if s.b is not None else []
            owner = min(own, key=lambda o: math.dist(o.at(o.front.fascia[0] * [1, 0, 0]), s.o), default=None)
            if owner is not None:
                s.text, s.icons = owner.text, owner.icons
            else:
                alone.append(s)
    # signs without a shop of their own: blades take any trade, icon boards a general one
    if alone:
        names = [*texts, *LOOSE]
        U = np.array([[0 if (n in column) == bool(s.front.blades) else 500 for n in names] for s in alone], float)
        keep = [names.index(s.front.blades[0][4]) if s.front.blades and frozen(s) else -1 for s in alone]
        P2, N2 = np.array([s.o[[0, 2]] for s in alone]), np.array([s.n[[0, 2]] for s in alone])
        W2, _ = shared_views(city, P2, N2)
        icon_of = first + LOOSE
        for s, k in zip(alone, spread(W2, 8 * same(icon_of), U, keep)):
            s.text, s.icons = names[k], [icon_of[k]]

    seconds = [s for s in shops if s.front.second and bare(s.front.name)]
    extra = list(art.SECOND)
    if seconds:
        P3, N3 = np.array([s.o[[0, 2]] for s in seconds]), np.array([s.n[[0, 2]] for s in seconds])
        for s, k in zip(seconds, spread(shared_views(city, P3, N3)[0], 8 * same(extra), np.zeros((len(seconds), len(extra))), [-1] * len(seconds))):
            s.extra = extra[k]

    # ---- hang them up
    out = []

    def hang(kind, name, s, c, scale, q=None):
        more = {'b': s.b} if s.b is not None else {}
        out.append((f'K_sign_{kind}_{name}', s.at(c), scale, s.q if q is None else q, more))
        stats[kind] += 1
    index = {id(s): i for i, s in enumerate(shops)}
    for s in spots:
        f = s.front
        if not bare(f.name):
            continue
        old = id(s) in kept
        name = art.slug(s.text)
        if f.fascia:
            k, h = fits[index[id(s)], column[s.text]]
            hang('f', f'{name}_{k}', s, f.fascia[0], [h, h, 1])
        if f.second:
            c, w, h, word = f.second
            if old:
                k, a = len(shapes(parts[word])) - 1, shapes(parts[word])[-1]
                hang('f', f'{art.slug(word)}_{k}', s, c, [min(h, w * s.s[0] / a)] * 2 + [1])
            else:
                strip = parts['2:' + s.extra]
                h = min(.34, w * s.s[0] * strip[3] / natural(strip[1]))
                hang('2', art.slug(s.extra), s, c, [h, h, 1])
        for c, w, h, _, word in f.blades:
            t = word if old else s.text
            strip = parts[t]
            a = max(BLADE_SHAPE, natural(strip[1]) / strip[3])
            k = min(w * s.s[1] / a, h * s.s[2])
            hang('b', art.slug(t), s, c, [s.s[0], k, k])
        for i, (c, w, h, tilt, icon) in enumerate(f.icons):
            k = min(w * s.s[2], h / .6 * s.s[1])
            hang('i', icon if old else s.icons[i % len(s.icons)], s, c, [s.s[0], k, k], tilted(s.q, tilt))
    # cityMap.ts carries a wall return's offset on to the records of the same lot after it: other lots come between
    last = {k: next((r for r in reversed(t['placements']) if 'touch' not in r), {}).get('b') for k, t in city.tiles.items()}
    out.sort(key=lambda t: t[4].get('b') == last[city.key(t[1][0], t[1][2])])
    for name, p, scale, q, more in out:
        city.place(name, p, q=q, scale=None if all(abs(v - 1) < 5e-4 for v in scale) else scale, **more)
