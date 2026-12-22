"""Ground of the pilot street: today's road and pavement triangles inside ZONE again (same surface, so the car drives
as before), cut into 1 m cells for the bake, with street-following cobbles, brick paving, kerb stones and gutters."""
import math
import random

from core import G, mix, srgb

COBBLE, PAVING = 4.0, 2.4   # metres one texture tile covers


def _plan(px, py): return -1262 + px / 11, 610 + py / 11
def _quay(px, py): return -1345 + px / 9, 690 + py / 9


# Game x, z outline of what the pilot redraws (the loader drops the city's triangles inside it by their centres).
ZONE = [_plan(*p) for p in [(1125, 55), (1312, 55), (1248, 430), (1036, 430), (1030, 402), (910, 494), (846, 555), (720, 705),
                            (594, 888), (497, 1035)]] + \
       [_quay(*p) for p in [(1118, 258), (1212, 447), (1022, 440), (962, 322), (950, 290), (950, 185), (1076, -2)]] + \
       [(-1246.0, 703.0), (-1236.5, 686.0)] + \
       [_plan(*p) for p in [(418, 872), (517, 722), (580, 632), (706, 474), (800, 382), (922, 284), (1062, 182), (1100, 155)]]


def _grown(d):
    """ZONE pushed out by d: what lies under the facades' feet belongs to the pilot too."""
    n = len(ZONE)
    area = sum(ZONE[i][0] * ZONE[(i + 1) % n][1] - ZONE[(i + 1) % n][0] * ZONE[i][1] for i in range(n))
    out = []
    for i in range(n):
        (ax, az), (bx, bz), (cx, cz) = ZONE[i - 1], ZONE[i], ZONE[(i + 1) % n]
        l1, l2 = math.dist((ax, az), (bx, bz)), math.dist((bx, bz), (cx, cz))
        nx, nz = (bz - az) / l1 + (cz - bz) / l2, -(bx - ax) / l1 - (cx - bx) / l2
        l = math.hypot(nx, nz)
        k = d * min(2 / l, 1.6) / l * (1 if area > 0 else -1)
        out.append((bx + nx * k, bz + nz * k))
    return out


ZONE = _grown(1.4)

# The stepped lane between R9 and S0, a blank white slab today.
STEPS = [(-1246, 656), (-1206, 656), (-1206, 682), (-1246, 682)]


def inside(x, z, poly=None):
    poly = poly or ZONE
    hit, j = False, len(poly) - 1
    for i in range(len(poly)):
        (ax, az), (bx, bz) = poly[i], poly[j]
        if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
            hit = not hit
        j = i
    return hit


def noise(x, y, seed=0):
    """Smooth value noise, 0..1, one cell per unit."""
    def h(i, j):
        v = math.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453
        return v - math.floor(v)
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def split(poly, axis, at):
    """Convex polygon cut by the plane p[axis] = at: (below, above)."""
    lo, hi = [], []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        da, db = a[axis] - at, b[axis] - at
        if da <= 0:
            lo.append(a)
        if da >= 0:
            hi.append(a)
        if da * db < 0:
            t = da / (da - db)
            p = tuple(x + (y - x) * t for x, y in zip(a, b))
            lo.append(p)
            hi.append(p)
    return lo, hi


def dice(poly, step):
    out = [poly]
    for axis in (0, 1):
        nxt = []
        for p in out:
            i = math.floor(min(q[axis] for q in p) / step) + 1
            while i * step < max(q[axis] for q in p) - 1e-4:
                lo, p = split(p, axis, i * step)
                if len(lo) > 2:
                    nxt.append(lo)
                if len(p) < 3:
                    break
                i += 1
            if len(p) > 2:
                nxt.append(p)
        out = nxt
    return out


def raw(g, pts, nrm, uv, col, mat):
    """Face in world coordinates with free (repeating) texture coordinates."""
    a, b, c = pts[0], pts[1], pts[2]
    n = [(b[i] - a[i]) for i in range(3)], [(c[i] - a[i]) for i in range(3)]
    n = (n[0][1] * n[1][2] - n[0][2] * n[1][1], n[0][2] * n[1][0] - n[0][0] * n[1][2], n[0][0] * n[1][1] - n[0][1] * n[1][0])
    if sum(p * q for p, q in zip(n, nrm)) < 0:
        pts, uv, col = pts[::-1], uv[::-1], col[::-1]
    i0 = len(g.v)
    g.v += pts
    g.n += [nrm] * len(pts)
    g.uv += uv
    g.c += col
    for j in range(1, len(pts) - 1):
        g.t.append((i0, i0 + j, i0 + j + 1))
        g.m.append(mat)


def normal(f):
    a, b, c = f[:3]
    u, v = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    l = math.sqrt(sum(q * q for q in n)) or 1
    s = -1 if n[2] < 0 else 1
    return tuple(q / l * s for q in n), l / 2


def build(site):
    """[G]: 'road' and 'pave' pieces, kerbs. World frame."""
    cells = {}

    def cell(kind, x, y):   # 24 m pieces: they cull off screen and keep their export precision
        key = f'all_{kind}{math.floor(x / 24)}_{math.floor(y / 24)}'.replace('-', 'm')
        return cells.setdefault(key, G(key))
    warm, cool, dark = srgb(0xFFF4E6), srgb(0xECE9EC), srgb(0xAA9FA4)
    brick, brick2 = srgb(0xFFF0E6), srgb(0xF0DAD6)

    def lerp(a, b, t): return tuple(x + (y - x) * t for x, y in zip(a, b))

    def pick(name):
        for f in site.meshes.get(name, []):
            cx, cy = sum(p[0] for p in f[:3]) / 3, sum(p[1] for p in f[:3]) / 3
            if len(f) == 3 and inside(cx, -cy):
                yield [tuple(p) for p in f]

    kerbs = []
    for name, mat, tile in (('city_road', 'road', COBBLE), ('city_sidewalk', 'pave', PAVING), ('city_land', 'pave', PAVING)):
        for f in pick(name):
            nrm, area = normal(f)
            if area < 1e-6:
                continue
            if abs(nrm[2]) < .5:   # kerb face: hidden behind the kerb stones, remembered as their line
                kerbs.append(f)
                continue
            if name == 'city_land':   # bare earth showing between pavement and walls
                f = [(q[0], q[1], q[2] + .008) for q in f]
            for p in dice(f, 1.0):
                uv, col = [], []
                for q in p:
                    s, off = site.locate(q[0], q[1])
                    uv.append((off / tile, -s / tile))
                    m = min(max(noise(q[0] * .28, q[1] * .28) * 1.6 - .3, 0), 1)
                    if mat == 'road':
                        c = lerp(warm, cool, m)
                        # polished wheel tracks, dirt in the gutters
                        tr = math.exp(-((abs(abs(off) - 2.1) - .85) / .45) ** 2) if s > -4 else 0
                        gut = min(max((abs(off) - 3.9) / 1.1, 0), 1) if abs(off) < 5.2 else 0
                        c = lerp(c, warm, .35 * tr)
                        c = lerp(c, dark, .5 * gut * gut)
                        v = .86 + .2 * noise(q[0] * .9, q[1] * .9, 3)
                    else:
                        c = lerp(brick, brick2, m)
                        v = .86 + .2 * noise(q[0] * .8, q[1] * .8, 5)
                    col.append(tuple(min(x * v, 1) for x in c))
                raw(cell('ground', p[0][0], p[0][1]), p, nrm, uv, col, mat)
    for f in site.meshes.get('city_stairs', []):
        cx, cy = sum(q[0] for q in f) / 3, sum(q[1] for q in f) / 3
        if len(f) != 3 or not inside(cx, -cy, STEPS):
            continue
        nrm, area = normal(f)
        if area < 1e-6:
            continue
        up = abs(nrm[2]) > .5
        for p in dice(f, 1.2):
            if up:
                uv = [((q[0] + 1224) / COBBLE, (q[1] + 668) / COBBLE) for q in p]   # near 0: the export quantises
            else:
                uv = [(((q[0] + 1224) * nrm[1] - (q[1] + 668) * nrm[0]) / COBBLE, q[2] / COBBLE) for q in p]
            col = [tuple(x * (.8 + .25 * noise(q[0] * .8, q[1] * .8, 9)) * (1 if up else .72) for x in srgb(0xE8E4DE)) for q in p]
            raw(cell('ground', p[0][0], p[0][1]), [tuple(q) for q in p], nrm, uv, col, 'road')
    # The pavement runs on under the facades, over whatever today's one leaves open there.
    for l in site.lots():
        for frame, w in [(l.frame, l.w)] + ([l.other] if l.other else []):
            for i in range(math.ceil(w)):
                x0, x1 = i * w / math.ceil(w), (i + 1) * w / math.ceil(w)
                pts = []
                for x, y in ((x0, -.75), (x1, -.75), (x1, .5), (x0, .5)):
                    q = frame((x, y, 0))
                    pts.append((q[0], q[1], site.ground(q[0], q[1], frame.o[2]) + .012))
                uv = [(site.locate(*q[:2])[1] / PAVING, -site.locate(*q[:2])[0] / PAVING) for q in pts]
                col = [lerp(brick, brick2, noise(q[0] * .35, q[1] * .35)) for q in pts]
                raw(cell('ground', *pts[0][:2]), pts, (0, 0, 1), uv, col, 'pave')
    stones(cell, site, kerbs)
    return list(cells.values())


def stones(cell, site, faces):
    """Kerb stones along the city's kerb faces: joined into polylines, then laid as single chamfered blocks."""
    segs = []
    for f in faces:
        q = sorted({(round(p[0], 2), round(p[1], 2)) for p in f})
        if len(q) < 2:
            continue
        a, b = max(((a, b) for a in q for b in q), key=lambda e: math.dist(*e))
        if math.dist(a, b) > .05:
            segs.append((a, b))
    segs = list({tuple(sorted(s)) for s in segs})
    # Chain by shared ends.
    ends = {}
    for i, (a, b) in enumerate(segs):
        for p in (a, b):
            ends.setdefault((round(p[0], 1), round(p[1], 1)), []).append(i)
    used, chains = set(), []
    for i in range(len(segs)):
        if i in used:
            continue
        used.add(i)
        chain = list(segs[i])
        for _ in range(2):
            while True:
                p = chain[-1]
                nxt = next((j for dx in (0, -.1, .1) for dy in (0, -.1, .1)
                            for j in ends.get((round(round(p[0], 1) + dx, 1), round(round(p[1], 1) + dy, 1)), []) if j not in used), None)
                if nxt is None:
                    break
                used.add(nxt)
                a, b = segs[nxt]
                chain.append(b if math.dist(a, p) < math.dist(b, p) else a)
            chain.reverse()
        chains.append(chain)
    rng = random.Random(5)
    for ch in chains:
        L = [0.0]
        for a, b in zip(ch, ch[1:]):
            L.append(L[-1] + math.dist(a, b))

        def at(d):
            d = min(max(d, 0), L[-1])
            i = max(j for j in range(len(L) - 1) if L[j] <= d + 1e-9)
            t = (d - L[i]) / ((L[i + 1] - L[i]) or 1)
            return ch[i][0] + (ch[i + 1][0] - ch[i][0]) * t, ch[i][1] + (ch[i + 1][1] - ch[i][1]) * t
        d = 0.0
        while d < L[-1] - .15:
            n = rng.uniform(.7, 1.15)
            if L[-1] - d - n < .45:
                n = L[-1] - d
            a, b = at(d + .012), at(d + n - .012)
            stone(cell('kerb', *a), site, a, b, rng)
            d += n


def stone(k, site, a, b, rng):
    l = math.dist(a, b)
    if l < .05:
        return
    ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    s, off = site.locate(mx, my)
    if 6 < s < 102 and abs(off) < 4.6:   # a leftover edge inside the carriageway
        return
    # the pavement is the higher side
    near = site.ground(mx, my)
    h = [site.ground(mx + s * -uy * .3, my + s * ux * .3, near) for s in (1, -1)]
    if abs(h[0] - h[1]) < .05:   # a tile seam in the carriageway, not a kerb
        return
    if h[0] < h[1]:   # pavement to the right: walk the stone the other way round
        a, b, ux, uy, h = b, a, -ux, -uy, h[::-1]
    nx, ny = -uy, ux   # towards the pavement
    lift = rng.uniform(.004, .016)
    za, zb = (site.ground(p[0] + nx * .25, p[1] + ny * .25, near) + lift for p in (a, b))
    lo = min(site.ground(p[0] - nx * .15, p[1] - ny * .15, near) for p in (a, b)) - .04
    if max(za, zb) - lo > .6:
        return
    w0, w1, c = -.035, .2, .022
    col = mix(0xB3AAB2, rng.choice([0xC6BAB4, 0xA49DAE, 0xBDB0A6]), rng.random())
    v = rng.uniform(.86, 1.05)

    def P(p, w, z): return (p[0] + nx * w, p[1] + ny * w, z)
    ai, bi = (a[0] + ux * c, a[1] + uy * c), (b[0] - ux * c, b[1] - uy * c)
    out = (-nx, -ny, 0)
    k.face([P(a, w0, lo), P(b, w0, lo), P(b, w0, zb - c), P(a, w0, za - c)], 'stone', col, nrm=out, k=[.62 * v, .62 * v, v, v])
    k.face([P(a, w0, za - c), P(b, w0, zb - c), P(bi, w0 + c, zb), P(ai, w0 + c, za)], 'stone', col, nrm=(-nx, -ny, 1), k=1.28 * v)
    k.face([P(ai, w0 + c, za), P(bi, w0 + c, zb), P(bi, w1, zb), P(ai, w1, za)], 'stone', col, nrm=(0, 0, 1), k=[1.08 * v, 1.08 * v, .96 * v, .96 * v])
    for p, q, z, sg in ((a, ai, za, -1), (b, bi, zb, 1)):
        k.face([P(p, w0, z - c), P(q, w0 + c, z), P(q, w1, z), P(p, w1, z - c)], 'stone', col, nrm=(ux * sg, uy * sg, 1), k=.8 * v)
