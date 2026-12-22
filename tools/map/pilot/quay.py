"""The low waterfront that ends the view: a railed garden, small houses and boat sheds on today's footprints (their
colliders stay), ground cover, trees and a ferry on the water. Replaces the tall blocks of street_site.QUAY."""
import math

from core import Frame, G, mix, norm
from ground import _quay, dice, noise, raw
from core import srgb


def B(px, py):
    x, z = _quay(px, py)
    return x, -z


# id, left end, right end (seen from its front), depth, storeys height, colour, roof, trade
LOW = [
    ('Q59', (996, 372), (969, 323), 8.6, 2.9, 'coral', 'hip', 'cafe'), ('Q58', (1020, 420), (996, 372), 8.6, 3.5, 'cream', 'gable', 'house'),
    ('Q57', (1045, 483), (1020, 420), 9.2, 4.3, 'turquoise', 'hip', 'house'),
    ('Q43', (925, 385), (895, 336), 9.5, 2.4, 'sky', 'gable', 'shed'), ('Q41', (949, 440), (922, 389), 11, 2.7, 'mustard', 'hip', 'house'),
    ('Q39', (973, 493), (945, 440), 11, 2.3, 'wood_warm', 'gable', 'shed'), ('Q37', (998, 553), (975, 500), 12, 2.9, 'rose', 'flat', 'house'),
    ('Q44', (813, 450), (790, 399), 12, 2.2, 'offwhite', 'gable', 'shed'), ('Q42', (834, 500), (815, 448), 12, 2.5, 'peach', 'flat', 'house'),
    ('Q40', (859, 553), (838, 501), 12, 2.2, 'teal', 'gable', 'shed'), ('Q38', (885, 605), (860, 553), 12, 2.6, 'cream', 'hip', 'house'),
    ('Q45', (895, 318), (882, 263), 13, 2.7, 'mustard', 'flat', 'house'),
    ('Q47', (882, 257), (889, 198), 12, 2.4, 'peach', 'hip', 'house'), ('Q48', (753, 248), (762, 192), 11, 2.2, 'sky', 'gable', 'shed'),
    ('Q46', (768, 349), (763, 295), 13, 2.6, 'coral', 'flat', 'house'), ('Q77', (740, 255), (728, 200), 13, 2.3, 'cream', 'gable', 'house'),
    ('Q78', (726, 192), (713, 136), 13, 2.6, 'turquoise', 'hip', 'house'), ('Q79', (711, 128), (696, 63), 13, 2.2, 'wood_warm', 'gable', 'shed'),
    ('Q67', (631, 443), (675, 357), 9.5, 2.3, 'offwhite', 'gable', 'shed'), ('Q90', (500, 95), (514, 160), 10, 2.3, 'coral', 'hip', 'house'),
    ('Q91', (514, 162), (528, 224), 10, 2.7, 'cream', 'flat', 'house'), ('Q92', (528, 226), (543, 288), 10, 2.2, 'teal', 'gable', 'shed')]
# The nameless filler blocks in the gap (no building id) go too: outline of the area.
GAP = [_quay(*p) for p in [(415, 60), (560, 60), (650, 250), (650, 300), (535, 300), (415, 170)]]
GARDEN = [(865, 176), (959, 187), (954, 223), (954, 258), (956, 291), (866, 295)]
PATCH = [(956, 176), (958, 291), (968, 322), (1047, 483), (1000, 600), (880, 640), (720, 600), (672, 445), (630, 310), (590, 60), (705, 45)]


def low(l, h, colour, roof, trade, detail):
    g = G('far_' + l.id if not detail else 'near_' + l.id, l.frame, detail, seed=l.id)
    w, d, rng = l.w, l.depth, g.rng
    lo = min(l.gz(x, y) for x in (0, w) for y in (0, -.5)) - .3
    e = .42   # eaves
    n = 2 if w > 5 else 1
    door = w * rng.choice([.2, .78])
    holes, wins = [(door - .5, door + .5, 0, 2.05)], []
    rows = [.95] if h < 4 else [.95, 2.75]
    for r, z in enumerate(rows):
        for i in range(n + 1):
            x = w * (i + .5) / (n + 1)
            if r == 0 and abs(x - door) < 1.15:
                continue
            wins.append((x - .42, x + .42, z, min(z + 1.15, h - .3)))
    grad = lambda x, z: .72 + .3 * min(max(z / 1.6, 0), 1)
    cell = 'wood' if trade == 'shed' else 'plaster'
    g.grid(0, w, lo, h, 0, cell, colour, holes + wins, 1.0, grad)
    for x0, sgn in ((0, -1), (w, 1)):
        for a in range(3 if detail else 1):
            q = 3 if detail else 1
            y0, y1 = d * a / q, d * (a + 1) / q
            g.face([(x0, y0, lo), (x0, y1, lo), (x0, y1, h), (x0, y0, h)], cell, colour, nrm=(sgn, 0, 0), k=.92)
    g.face([(0, d, lo), (w, d, lo), (w, d, h), (0, d, h)], cell, colour, nrm=(0, 1, 0))
    if detail:
        g.box(-.03, w + .03, -.07, .05, lo, .32, 'stone', 'stone', .02, 'bd')
    x0, x1, z0, z1 = holes[0]
    g.face([(x0, .1, z0), (x1, .1, z0), (x1, .1, z1), (x0, .1, z1)], f'door{rng.randrange(4)}', 'white', uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    for i, (x0, x1, z0, z1) in enumerate(wins):
        g.face([(x0, .09, z0), (x1, .09, z0), (x1, .09, z1), (x0, .09, z1)], f'glass{rng.randrange(4)}', 'white', uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    if detail:
        for x0, x1, z0, z1 in holes + wins:
            for a, b, c, e2 in ((x0 - .12, x0, z0, z1), (x1, x1 + .12, z0, z1), (x0 - .16, x1 + .16, z1, z1 + .13), (x0 - .16, x1 + .16, z0 - .1, z0)):
                if z0 > 0 or e2 != z0:
                    g.box(a, b, -.05, .1, c, e2, 'plain', 'trim', .015, 'b')
    col = mix(mix('roof', 'terracotta', rng.random()), rng.choice([0xB98A6A, 0xE8A878, 0xA8705C]), rng.uniform(.1, .5))
    if roof == 'flat':   # terrace: parapet, pale floor, pots
        g.box(-.06, w + .06, -.08, .2, h, h + .45, 'plaster', 'trim', .03)
        for x in (-.06, w - .14):
            g.box(x, x + .2, .2, d, h, h + .45, 'plaster', 'trim', .03, 'f')
        g.face([(0, 0, h + .05), (w, 0, h + .05), (w, d, h + .05), (0, d, h + .05)], 'plain', 0xD9A98C, nrm=(0, 0, 1))
        for i in range(5 if detail else 0):
            x, e = w * (i + .5) / 5, rng.uniform(.5, .9)
            g.lathe(x, .5, h + .05, [(.13, 0), (.18, .32), (.2, .34)], 7, 'plain', 'terracotta')
            for t in (0, 1.05, 2.1):
                a, b = math.cos(t) * e / 2, math.sin(t) * e / 2
                g.face([(x - a, .5 - b, h + .3), (x + a, .5 + b, h + .3), (x + a, .5 + b, h + .3 + e), (x - a, .5 - b, h + .3 + e)],
                       f'leaf{i % 4}', 'leaf', uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        return g
    r = min(w, 7) * .24
    A, Bq, C, D = (-e, -e, h), (w + e, -e, h), (w + e, d + e, h), (-e, d + e, h)
    if roof == 'hip':
        m = min(w / 2 + e, d / 2)
        p, q = (w / 2, m - e, h + r), (w / 2, d - m + e, h + r)
        fs = [[A, Bq, p], [Bq, C, q, p], [C, D, q], [D, A, p, q]]
    else:
        p, q = (w / 2, -e, h + r), (w / 2, d + e, h + r)
        fs = [[Bq, C, q, p], [D, A, p, q]]
        for y, s in ((0, -1), (d, 1)):
            g.face([(0, y, h), (w, y, h), (w / 2, y, h + r)], cell, colour, nrm=(0, s, 0))
    for f in fs:
        g.face(f, 'roof', col, nrm=(0, 0, 1))
    if detail:
        g.box(-e, w + e, -e - .05, -e + .06, h - .12, h + .02, 'wood', 'wood_mid', .015)
        for x in (-e, w + e):
            g.box(x - .05, x + .05, -e, d + e, h - .12, h + .02, 'wood', 'wood_mid', .015)
        g.face([(-e, -e, h - .01), (w + e, -e, h - .01), (w + e, 0, h - .01), (-e, 0, h - .01)], 'wood', 'wood_mid', nrm=(0, 0, -1), k=.7)
        cx = w * rng.uniform(.3, .7)
        g.box(cx - .25, cx + .25, d * .4, d * .4 + .5, h, h + r + .55, 'plaster', 'trim', .03)
    if trade == 'cafe':
        n = 8 if detail else 4
        for i in range(n):
            a, b = .3 + (w - .6) * i / n, .3 + (w - .6) * (i + 1) / n
            g.face([(a, -1.3, 2.05), (b, -1.3, 2.05), (b, -.02, 2.6), (a, -.02, 2.6)], 'plain', 'offwhite' if i % 2 else 'teal', nrm=(0, 0, 1))
            g.face([(a, -1.3, 1.85), (b, -1.3, 1.85), (b, -1.3, 2.05), (a, -1.3, 2.05)], 'plain', 'offwhite' if i % 2 else 'teal', nrm=(0, -1, 0), k=.9)
    return g


def tree(g, x, y, z, h, r, seed=0, tone='leaf'):
    """Trunk with soft round crowns and leaf cards on them. World frame of g."""
    rng = g.rng
    g.tube([(x, y, z - .2), (x + .1, y, z + h * .35), (x + .05, y + .08, z + h * .62)], [.17, .13, .08], 7, 'wood', 'wood_mid')
    blobs = [(0, 0, h - r * .8, r * .8)] + [(math.cos(a) * r * .7, math.sin(a) * r * .7, h - r * rng.uniform(1.0, 1.4), r * rng.uniform(.5, .66))
                                       for a in [seed + i * 1.4 for i in range(5)]]
    top, low = z + h, z + h - 2.4 * r
    for bx, by, bz, br in blobs:
        cx, cy, cz = x + bx, y + by, z + bz
        rows = 4 if g.detail else 3
        q = br * (.86 if g.detail else 1.1)
        prof = [(max(q * math.sin(math.pi * i / rows), 0), -q * .85 * math.cos(math.pi * i / rows)) for i in range(rows + 1)]
        for i, (a, b) in enumerate(zip(prof, prof[1:])):
            u = min(max((cz + (a[1] + b[1]) / 2 - low) / (top - low), 0), 1)
            g.lathe(cx, cy, cz, [a, b], 8, 'plain', mix('leaf_dark', tone, u * .9))
        for _ in range(int(34 * br) if g.detail else 0):
            t, u = rng.uniform(0, 6.283), rng.uniform(-.7, 1)
            s = math.sqrt(1 - u * u)
            n = (math.cos(t) * s, math.sin(t) * s, u)
            c = (cx + n[0] * br, cy + n[1] * br, cz + n[2] * br * .85)
            e, w = rng.uniform(.3, .46), rng.uniform(-.5, .5)
            a = (-math.sin(t), math.cos(t), 0)
            up = (n[1] * a[2] - n[2] * a[1], n[2] * a[0] - n[0] * a[2], n[0] * a[1] - n[1] * a[0])
            ps = [tuple(c[i] + (a[i] * p + up[i] * q + n[i] * (.35 * w * p + .25 * q)) * e for i in range(3)) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            v = min(max((c[2] - low) / (top - low), 0), 1)
            soft = norm((n[0] * .6, n[1] * .6, n[2] * .6 + .5))
            g.face(ps, f'leaf{rng.randrange(4)}', mix(mix('leaf_dark', tone, .35 + v * .65), 'leaf_light', max(v - .45, 0) * rng.uniform(.4, 1.3)),
                   uv=[(0, 0), (1, 0), (1, 1), (0, 1)], normals=[soft] * 4, nrm=n)


def garden(site, detail):
    g = G(('near' if detail else 'far') + '_Qgarden', None, detail, seed=7)
    pts = [B(*p) for p in GARDEN]
    near = 1.0
    for a, b in zip(pts, pts[1:]):
        w = math.dist(a, b)
        # the wall stands on the collider line, its face to the outside
        f = Frame((b[0], b[1], 0), (a[0] - b[0], a[1] - b[1]))
        z = [site.ground(*f((x, -.3, 0))[:2], near) for x in (0, w)]
        H = .95
        n = max(1, round(w / 2.4)) if detail else 1
        for i in range(n):
            x0, x1 = w * i / n, w * (i + 1) / n
            za, zb = z[0] + (z[1] - z[0]) * i / n, z[0] + (z[1] - z[0]) * (i + 1) / n
            zt = max(za, zb) + H
            g.f = f
            g.face([(x0, 0, za - .3), (x1, 0, zb - .3), (x1, 0, zt), (x0, 0, zt)], 'plaster', 'trim', nrm=(0, -1, 0), k=[.8, .8, 1, 1])
            g.face([(x0, .3, za - .3), (x1, .3, zb - .3), (x1, .3, zt), (x0, .3, zt)], 'plaster', 'trim', nrm=(0, 1, 0), k=[.8, .8, 1, 1])
            g.box(x0, x1, -.06, .36, zt, zt + .12, 'stone', 'trim', .025, 'lr')
            g.box(x0 - .2, x0 + .2, -.07, .37, min(za, zb) - .3, zt + .75, 'plaster', 'cream', .03, 'd')
            if detail:
                g.box(x0 - .26, x0 + .26, -.13, .43, zt + .75, zt + .87, 'stone', 'trim', .03)
                for zz in (zt + .25, zt + .68):
                    g.box(x0 + .2, x1 - .2, .12, .16, zz, zz + .04, 'metal', 'iron', 0, 'lr')
                m = int((x1 - x0 - .4) / .16)
                for j in range(m):
                    x = x0 + .2 + (j + .5) * (x1 - x0 - .4) / m
                    g.box(x - .012, x + .012, .128, .152, zt + .12, zt + .82, 'metal', 'iron', 0, 'td')
    g.f = Frame()
    for i, (px, py, h, r, t) in enumerate([(905, 192, 3.6, 1.35, 'leaf'), (880, 215, 4.2, 1.5, 'leaf_light'), (925, 205, 2.7, .9, 'olive'),
                                           (890, 280, 3.4, 1.15, 'leaf'), (925, 278, 2.6, .9, 'leaf_light')]):
        x, y = B(px, py)
        tree(g, x, y, site.ground(x, y, near), h, r, i, t)
    for i in range(16 if detail else 0):   # flower beds behind the railing
        px, py = 944 + g.rng.uniform(-3, 3), 196 + i * 5.6
        x, y = B(px, py)
        z = site.ground(x, y, near)
        c = g.rng.choice(['leaf', 'leaf_light', 'leaf_dark'])
        for k in range(4):
            t = k * .8 + i
            dx, dy, e = math.cos(t) * .4, math.sin(t) * .4, g.rng.uniform(.6, .95)
            g.face([(x - dx, y - dy, z), (x + dx, y + dy, z), (x + dx, y + dy, z + e), (x - dx, y - dy, z + e)], f'leaf{g.rng.randrange(4)}', c,
                   uv=[(0, 0), (1, 0), (1, 1), (0, 1)], k=[.7, .7, 1.1, 1.1])
    return g


def patch(site):
    g = G('all_Qpatch')
    a, b, grass, grass2 = srgb(0xE9CDB4), srgb(0xD8BFB6), srgb(0xA9BF6A), srgb(0x86AE5C)
    poly = [(*B(*p), 0.0) for p in PATCH]
    gx = [B(*p) for p in [(870, 182), (952, 192), (948, 286), (870, 290)]]
    for tri in [(poly[0], poly[i], poly[i + 1]) for i in range(1, len(poly) - 1)]:
        for p in dice(list(tri), 1.5):
            pts = [(q[0], q[1], site.ground(q[0], q[1], 1.0) + .04) for q in p]
            col = []
            for q in p:
                m = noise(q[0] * .4, q[1] * .4)
                green = min(x for x, _ in gx) < q[0] < max(x for x, _ in gx) and min(y for _, y in gx) < q[1] < max(y for _, y in gx)
                u, v = (grass, grass2) if green else (a, b)
                col.append(tuple(s + (t - s) * m for s, t in zip(u, v)))
            raw(g, pts, (0, 0, 1), [(q[0] / 2.4, q[1] / 2.4) for q in p], col, 'pave')
    return g


def ferry(site):
    """City-line ferry out on the axis; its own fog-free class, since the city fog would swallow it."""
    x, y = -1398, -850   # in the gap of the roofs as seen from the top of the street
    g = G('all_ferry', Frame((x, y, -.1), (.97, .24)))
    haze = 0xCFE6EE

    def c(q, t=.28): return mix(q, haze, t)

    def f(*a, **k): g.face(*a, mat='sea', **k)

    def box(x0, x1, y0, y1, z0, z1, col, k=1.0):
        for pts, n, s in (([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0), 1), ([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0), 1),
                          ([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], (-1, 0, 0), .85), ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0), .85),
                          ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1), 1.05)):
            f(pts, 'plain', col, nrm=n, k=k * s)
    L, W = 19, 4.2
    out = [(-L, 0), (-L + 3, -W * .7), (-L + 7, -W), (L - 7, -W), (L - 3, -W * .7), (L, 0)]
    ring = out + [(p, -q) for p, q in out[-2:0:-1]]
    for (a, b), (d, e) in zip(ring, ring[1:] + ring[:1]):
        n = (e - b, a - d, 0)
        if n[0] * (a + d) + n[1] * (b + e) < 0:
            n = (-n[0], -n[1], 0)
        f([(a * .95, b * .9, 0), (d * .95, e * .9, 0), (d, e, 1.1), (a, b, 1.1)], 'plain', c('iron'), nrm=n)
        f([(a, b, 1.1), (d, e, 1.1), (d * 1.01, e * 1.02, 2.6), (a * 1.01, b * 1.02, 2.6)], 'plain', c('white', .05), nrm=n)
    f([(a, b, 2.5) for a, b in ring], 'plain', c('trim'), nrm=(0, 0, 1))
    box(-13.5, 13.5, -3.5, 3.5, 2.5, 4.7, c('white', .05))
    box(-11, 11, -3.3, 3.3, 4.9, 6.9, c('white', .05))
    box(-14.5, 14.5, -3.9, 3.9, 4.7, 4.9, c('trim', .1))
    box(-12, 12, -3.7, 3.7, 6.9, 7.1, c('trim', .1))
    box(-8.5, -5, -2, 2, 7.1, 9, c('white', .05))
    box(-1.4, 1.4, -1.1, 1.1, 7.1, 10.6, c('yellow', .1))
    box(-1.45, 1.45, -1.15, 1.15, 9.7, 10.65, c('iron'))
    for s in (-1, 1):
        for i in range(12):
            x = -12.4 + i * 2.1
            f([(x, s * 3.53, 3.2), (x + 1.5, s * 3.53, 3.2), (x + 1.5, s * 3.53, 4.2), (x, s * 3.53, 4.2)], 'plain', c('blue', .35), nrm=(0, s, 0), k=.8)
            if i < 10:
                f([(x + 1.9, s * 3.33, 5.4), (x + 3.4, s * 3.33, 5.4), (x + 3.4, s * 3.33, 6.4), (x + 1.9, s * 3.33, 6.4)], 'plain', c('blue', .35), nrm=(0, s, 0), k=.8)
    for i in range(6):   # wake
        x = -L - 2 - i * 5
        f([(x, -1 - i * .5, .16), (x + 4, -1 - i * .4, .16), (x + 4, 1 + i * .4, .16), (x, 1 + i * .5, .16)], 'plain', c('white', .1 + .1 * i), nrm=(0, 0, 1))
    return g


def shore(site):
    """The old city's silhouette over the water: an imperial mosque above massed small houses, painted in haze."""
    ox, oy = -1704, -1080
    d = norm((ox + 1162.6, oy + 635.2, 0))
    g = G('all_shore', Frame((ox, oy, 0), (d[1], -d[0])), seed=3)   # x to the right seen from the street, -y towards it
    far, near = 0x6E86AC, 0xC4C0BC
    scale = [1.45]   # the mosque reads as a landmark, the houses below it stay small
    face = g.face

    def lit(P, cell, col, nrm, **kw):   # haze flattens the light: every face looks half up
        k = scale[0]
        return face([(x * k, y * k, 34 + (z - 34) * k) for x, y, z in P], cell, col, nrm=nrm,
                    normals=[(nrm[0] * .4, nrm[1] * .4, 1)] * len(P), **kw)
    g.face = lit

    def dome(x, y, z, r, col, h=.62):
        n = 5
        prof = [(r * math.cos(math.pi / 2 * i / n), r * h * 1.25 * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
        for a, b in zip(prof, prof[1:]):
            k = .92 + .12 * a[1] / (r * h * 1.25)
            for i in range(12):
                t0, t1 = math.pi * 2 * i / 12, math.pi * 2 * (i + 1) / 12
                P = [(x + q[0] * math.cos(t), y + q[0] * math.sin(t), z + q[1]) for q, t in ((a, t0), (a, t1), (b, t1), (b, t0))]
                m = (t0 + t1) / 2
                g.face(P if b[0] > .01 else P[:3], 'plain', col, nrm=(math.cos(m), math.sin(m), .5), k=k, mat='sea')

    def block(x0, x1, y0, y1, z0, z1, col, k=1.0):
        for P, n, s in (([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0), 1), ([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], (-1, 0, 0), .94),
                        ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0), .9), ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1), 1.03)):
            g.face(P, 'plain', col, nrm=n, k=k * s, mat='sea')
    z = 35
    block(-30, 30, -4, 34, z - 26, z + 13, far)
    block(-20, 20, 0, 30, z + 13, z + 20, far, 1.02)
    dome(0, 15, z + 20, 15.5, far, .7)
    for x in (-19, 19):
        dome(x, 6, z + 13, 7, far)
    for x in (-10, 0, 10):
        dome(x, -1, z + 13, 5, far)
    for x, y, h in ((-34, 0, 60), (34, 0, 60), (-30, 34, 52), (30, 34, 52)):
        for r, a, b in ((1.9, 0, .55), (1.5, .55, .8), (1.15, .8, .9)):
            block(x - r, x + r, y - r, y + r, z - 10 + h * a, z - 10 + h * b, far)
        for a in (.55, .8):
            block(x - 2.7, x + 2.7, y - 2.7, y + 2.7, z - 10 + h * a - 1, z - 10 + h * a, far, .95)
        for n, P in (((0, -1, .2), (-1.3, 1.3)),):
            g.face([(x - 1.3, y, z - 10 + h * .9), (x + 1.3, y, z - 10 + h * .9), (x, y, z - 10 + h * 1.06)], 'plain', far, nrm=n, mat='sea')
    scale[0] = 1
    rng = g.rng

    def hill(x, y):   # height of the slope: a long back towards the mosque, falling to both sides and to the water
        t = min(max((y + 118) / 112, 0), 1)
        return -1.5 + 37 * t * t * (3 - 2 * t) * max(1 - (abs(x) / 205) ** 2.2, 0) + 3 * noise(x * .03, y * .03)
    for i in range(-14, 14):
        for j in range(-9, 4):
            P = [((i + a) * 15, (j + b) * 14, hill((i + a) * 15, (j + b) * 14)) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            col = mix(0x7FA07C, 0xA3B08A, noise(i * .7, j * .7, 2))
            for T in ((P[0], P[1], P[2]), (P[0], P[2], P[3])):
                g.face(T, 'plain', col, nrm=(0, 0, 1), mat='sea')
    for row in range(9):   # small houses in loose rows, trees between them
        y, x = -112 + row * 11.5, -188 + rng.uniform(0, 6)
        while x < 188:
            w, h = rng.uniform(4.2, 7.5), rng.uniform(4, 7.5)
            z0 = hill(x + w / 2, y)
            if z0 > 0 and not (abs(x) < 52 and y > -14):
                if rng.random() < .24:
                    for k in range(2):
                        e = rng.uniform(2.2, 3.6)
                        dome(x + k * 3, y + 2, z0, e, mix(0x6F9070, 0x8CA67C, rng.random()), 1.0)
                else:
                    c = mix(rng.choice([0xD8B0A0, 0xE2CDAE, 0xBFC6D2, 0xD3A9A4, 0xB9CCC4, 0xEADFCB]), near, .25)
                    block(x, x + w, y, y + 6, z0 - 5, z0 + h, c)
                    zt = z0 + h
                    r = mix(rng.choice([0xCF7F62, 0xC98B6E, 0xB9705C]), near, .2)
                    g.face([(x - .3, y - .3, zt), (x + w + .3, y - .3, zt), (x + w, y + 3, zt + 1.9), (x, y + 3, zt + 1.9)], 'plain', r, nrm=(0, -1, 1), mat='sea')
                    for q in range(int(w / 1.9)):
                        for lv in range(int(h / 2.9)):
                            wx, wz = x + .7 + q * 1.8, z0 + 1 + lv * 2.7
                            g.face([(wx, y - .06, wz), (wx + .8, y - .06, wz), (wx + .8, y - .06, wz + 1.3), (wx, y - .06, wz + 1.3)], 'plain', 0x8A90A4, nrm=(0, -1, 0), mat='sea')
            x += w + rng.uniform(.2, 4.5)
    return g


def build(site):
    out = [patch(site), ferry(site), shore(site)]
    for detail in (1, 0):
        out.append(garden(site, detail))
        for id, a, b, d, h, colour, roof, trade in LOW:
            l = site.lot(id, B(*a), B(*b), depth=d)
            out.append(low(l, h, colour, roof, trade, detail))
    return out
