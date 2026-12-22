"""Roofs P_roof_w{4,6,8}_{tile,gable,flat,terrace}_{a..}: origin at the eaves (z 0 = top of the walls), 10 m deep, laid out
so that a depth scale of .4-2.2 only stretches them. Only ridge tiles pass the ends 0 and w, by up to 7 cm. Also P_corner_* (corner
houses) and P_lod_* (a whole building past 240 m, on phones past 100 m)."""
import math
from types import SimpleNamespace

from core import add, cross, dot, mix, norm, sub
from houses import DARK, GREY, JOIN, SHOP, W, D, at, pane, rect, sweep
from houses import wall as plaster
from lib import DEPTH, FH, GF, SKIRT, WIDTHS, module
from grounds import GSPEC, OWN, body, flank, ground, gw, light
from uppers import P3, SPEC, TR, WO, B, C, F, Y, course, front, put, rails, room, slab, window, ww

OV, PITCH = .34, .36        # eave overhang, slope of the tiled roofs
METAL = mix('pipe', 'iron', .1)


# ---- parts --------------------------------------------------------------------------------------------------------------
def clip(poly, axis, v, keep):
    """Part of a 2D polygon on one side (keep = 1: above) of the line axis = v."""
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        a, b = (p[axis] - v) * keep, (q[axis] - v) * keep
        if a >= -1e-6:
            out.append(p)
        if min(a, b) < -1e-6 and max(a, b) > 1e-6:
            t = a / (a - b)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def tiled(g, pts, k=1.0):
    """Painted tiles on a flat convex slope whose first edge is the eave, left to right seen from outside."""
    a = norm(sub(pts[1], pts[0]))
    n = norm(cross(a, sub(pts[2], pts[1])))
    b, m = cross(n, a), 2.4
    q = [(dot(sub(p, pts[0]), a), dot(sub(p, pts[0]), b)) for p in pts]
    for i in range(math.floor(min(p[0] for p in q) / m + 1e-6), math.ceil(max(p[0] for p in q) / m - 1e-6)):
        for j in range(math.ceil(max(p[1] for p in q) / m - 1e-6)):
            c = clip(clip(clip(clip(q, 0, i * m, 1), 0, i * m + m, -1), 1, j * m, 1), 1, j * m + m, -1)
            c = [p for p, r in zip(c, c[-1:] + c[:-1]) if math.dist(p, r) > 1e-4]
            if len(c) > 2:
                uv = [(u / m - i, v / m - j) for u, v in c]
                uv = [(1 - u if i % 2 else u, 1 - v if j % 2 else v) for u, v in uv]
                g.face([add(pts[0], (a[0] * u + b[0] * v, a[1] * u + b[1] * v, a[2] * u + b[2] * v)) for u, v in c], 'roof', 'roof',
                       uv=[(min(max(u, 0), 1), min(max(v, 0), 1)) for u, v in uv], nrm=n, k=k)


def eave(g, w, wood, reach=None):
    """Front eave of a tiled slope: boarded soffit on rafter tails, fascia, gutter, and the first metre of the tiles in
    the round. reach(x): how far the slope runs up there (hipped roofs)."""
    ye, ze = -OV, -.02
    g.face([(0, ye, ze - .10), (w, ye, ze - .10), (w, 0, ze - .02), (0, 0, ze - .02)], 'wood', wood, nrm=(0, 0, -1), k=.72)
    g.face([(0, ye, ze - .10), (w, ye, ze - .10), (w, ye, ze), (0, ye, ze)], 'wood', wood, nrm=(0, -1, 0))
    if not g.detail:
        return
    n = round(w / .8)
    for i in range(n):
        x = w * (i + .5) / n
        g.box(x - .04, x + .04, ye + .05, 0, ze - .2, ze - .06, 'wood', wood, skip='bt', k=.95)
    r, yg, zg = .075, ye - .05, ze - .015
    P = [(yg - r, zg), (yg - r * .6, zg - r * .8), (yg + r * .6, zg - r * .8), (ye, zg - r * .1)]
    for (ya, za), (yb, zb), k in zip(P, P[1:], (1.1, .9, .75)):
        g.face([(0, ya, za), (w, ya, za), (w, yb, zb), (0, yb, zb)], 'plain', METAL, nrm=(0, zb - za if yb < ya else -abs(yb - ya) * .01 - abs(zb - za), -abs(yb - ya)), k=k)
    g.face([(0, yg - r, zg), (w, yg - r, zg), (w, ye, zg - .02), (0, ye, zg - .02)], 'plain', METAL, nrm=(0, 0, 1), k=.45)
    n = round(w / (.3 if w < 8 else .38))
    s = w / n
    c, d = 1 / math.hypot(1, PITCH), PITCH / math.hypot(1, PITCH)
    for i in range(n):
        x, tone = s * (i + .5), 1 + .16 * (g.rng.random() - .5)
        L = min(1.0, reach(x) if reach else 1)
        if L < .2:
            continue

        def P(o, t, h): return x + o, ye + c * t - d * h, ze + d * t + c * h
        A = [(-.42 * s, 0), (-.24 * s, .34 * s), (.24 * s, .34 * s), (.42 * s, 0)]
        for (oa, ha), (ob, hb), k in zip(A, A[1:], (.9, 1.12, .9)):
            u0, u1 = (i % 8 + .5 + oa / s) / 8, (i % 8 + .5 + ob / s) / 8
            g.face([P(oa, -.03, ha), P(ob, -.03, hb), P(ob, L, hb * .12), P(oa, L, ha * .12)], 'roof', 'roof', uv=[(u0, 0), (u1, 0), (u1, L / 2.4), (u0, L / 2.4)], k=k * tone)
        g.face([P(o, -.03, h) for o, h in A], 'plain', 'roof', nrm=(0, -1, 0), k=.5)


def ridge(g, a, b):
    if g.detail:
        g.tube([a, b], .10, 5, 'roof', 'roof', caps=True, k=.95)


def chimney(g, x, y, z, h, col, w=.5):
    """Stack standing on the roof surface; z is where it goes in."""
    g.box(x, x + w, y, y + w * .9, z, z + h, 'plaster', col, skip='d')
    slab(g, x - .06, x + w + .06, y - .06, y + w * .9 + .06, z + h, z + h + .1, 'trim_shade', skip='' if g.detail else 'db')
    if g.detail:
        for d in (.14, w - .14):
            g.lathe(x + d, y + w * .45, z + h + .1, [(.085, 0), (.075, .28), (0, .28)], 6, 'plain', 'terracotta')


def parapet(g, w, wall, hp, trim, cornice=.16, dentils=False):
    """Walls round a roof deck, their coping, the deck and the cornice of the front."""
    t, z = .22, hp - .12
    plaster(g, 0, w, 0, z, 0, wall, step=3)
    for x, s in ((0, -1), (w, 1)):
        with at(g, x, 0, 0, s * math.pi / 2):
            for a, b, col in ((0, OWN, wall), (OWN, DEPTH, flank(wall))):
                plaster(g, *sorted((s * a, s * b)), 0, z, 0, col, step=4)
    with at(g, w, DEPTH, 0, math.pi):
        plaster(g, 0, w, 0, z, 0, mix(wall, GREY, .3), step=4)
    g.box(0, w, -.07, t, z, hp, 'plain', trim, skip='tlr' if g.detail else 'tlrbd')
    g.face([(0, -.07, hp), (w, -.07, hp), (w, t, hp), (0, t, hp)], 'plain', trim, k=1.14)
    e = DEPTH - t
    for a, b, s in ((0, t, 'r'), (w - t, w, 'l')):
        g.box(a, b, t, e, z, hp, 'plain', trim, skip='dfb' + ('' if g.detail else s), k=1.05)
    g.box(0, w, e, DEPTH, z, hp, 'plain', trim, skip='d' if g.detail else 'dflr', k=1.05)
    for p, q in (((t, t), (w - t, t)), ((w - t, t), (w - t, e)), ((w - t, e), (t, e)), ((t, e), (t, t))):
        g.face([(*p, .06), (*q, .06), (*q, z), (*p, z)], 'plaster', flank(wall), nrm=(p[1] - q[1], q[0] - p[0], 0), k=.8)
    if g.detail:
        for x, s in ((0, -1), (w, 1)):
            g.face([(x, -.07, z), (x, t, z), (x, t, hp), (x, -.07, hp)], 'plain', trim, nrm=(s, 0, 0))
    g.face([(t, t, .06), (w - t, t, .06), (w - t, e, .06), (t, e, .06)], 'plain', mix('stone', 'rose', .25), nrm=(0, 0, 1), k=.85)
    c = cornice
    sweep(g, [(0, 0), (w, 0)], [(0, -.24), (.05, -.22), (.06, -.13), (c * .8, -.06), (c, .0), (c, .07), (0, .12)], trim)
    if dentils and g.detail:
        n = round(w / .44)
        for i in range(n):
            x = w * (i + .5) / n
            slab(g, x - .07, x + .07, -.125, -.03, -.215, -.09, trim, .97, skip='bt')


# ---- roofs --------------------------------------------------------------------------------------------------------------
def tile_ridge(g, w, wall, wood, stack):
    """Ridge along the street."""
    ye, ze, yr, yb = -OV, -.02, DEPTH / 2, DEPTH + .2
    zr = ze + (yr - ye) * PITCH
    zb = zr - (yb - yr) * PITCH
    tiled(g, [(0, ye, ze), (w, ye, ze), (w, yr, zr), (0, yr, zr)])
    tiled(g, [(w, yb, zb), (0, yb, zb), (0, yr, zr), (w, yr, zr)])
    eave(g, w, wood)
    ridge(g, (.02, yr, zr), (w - .02, yr, zr))
    zf = ze + OV * PITCH - .02
    for x, s in ((0, -1), (w, 1)):
        for col, P in ((wall, [(0, 0), (OWN, 0), (OWN, zf + OWN * PITCH), (0, zf)]),
                       (flank(wall), [(OWN, 0), (DEPTH, 0), (DEPTH, zr - (DEPTH - yr) * PITCH - .02), (yr, zr - .02), (OWN, zf + OWN * PITCH)])):
            g.face([(x, y, z) for y, z in P], 'plaster', col, nrm=(s, 0, 0), uv=[(y / 10, min(z / 10 + .1, 1)) for y, z in P])
        g.face([(x, 0, ze - .02), (x, 0, zf + .02), (x, ye, ze), (x, ye, ze - .10)], 'wood', wood, nrm=(s, 0, 0))
    y = 3.1
    chimney(g, w * stack, y, ze + (y - ye) * PITCH - .1, 1.35, flank(wall))


def tile_hip(g, w, wall, wood, stack):
    """Hipped: the front slope leans back too."""
    ye, ze, yb = -OV, -.02, DEPTH + .2
    m = w / 2 * 1.02
    zr = ze + m * .5
    a, b, c, d, r, q = (0, ye, ze), (w, ye, ze), (w, yb, ze), (0, yb, ze), (w / 2, ye + m, zr), (w / 2, yb - m, zr)
    tiled(g, [a, b, r])
    tiled(g, [c, d, q])
    tiled(g, [d, a, r, q], .96)
    tiled(g, [b, c, q, r], .96)
    k = zr / m
    lean = math.hypot(1, k)
    eave_tiles = lambda x: (min(x, w - x) * m / (w / 2) - .18) * lean
    eave(g, w, wood, eave_tiles)
    ridge(g, r, q)
    for p, t in ((a, r), (b, r), (d, q), (c, q)):
        ridge(g, add(p, (0, 0, .02)), t)
    for x, s in ((0, -1), (w, 1)):
        g.face([(x, 0, ze - .02), (x, 0, ze), (x, ye, ze), (x, ye, ze - .10)], 'wood', wood, nrm=(s, 0, 0))
    chimney(g, w * stack, 4.6, zr * .55, 1.5, flank(wall))


def gable(g, w, wall, c):
    """Ridge at right angles to the street: a triangular front with an attic window under raking boards."""
    m, rise = w / 2, {4: 1.55, 6: 1.9, 8: 2.25}[w]
    s = rise / m

    def zz(x): return rise - abs(x - m) * s
    a, b = m - .33, m + .33
    z0, z1 = .3, .3 + (.85 if w > 4 else .72)
    f = [[(0, 0), (w, 0), (m, rise)]] if not g.detail else [
        [(0, 0), (a, 0), (a, zz(a))], [(b, 0), (w, 0), (b, zz(b))], [(a, 0), (b, 0), (b, z0), (a, z0)],
        [(a, z1), (m, z1), (m, rise), (a, zz(a))], [(m, z1), (b, z1), (b, zz(b)), (m, rise)]]
    for q in f:
        g.face([(x, 0, z) for x, z in q], 'plaster', wall, nrm=(0, -1, 0))
    window(g, dict(x=m, x0=a, x1=b, z0=z0, z1=z1, y=0, o=dict(pane='sash')), c)
    h = .1                      # thickness of the roof
    for t in (-1, 1):
        x1 = m + t * m
        p, r = (x1, -OV, h), (x1, DEPTH + .2, h)
        q, u = (m, -OV, rise + h), (m, DEPTH + .2, rise + h)
        tiled(g, [r, p, q, u] if t < 0 else [p, r, u, q])
        g.face([(m, -OV, rise - .02), (x1, -OV, -.02), (x1, 0, -.02), (m, 0, rise - .02)], 'wood', c['wood'], nrm=(-t * s, 0, -1), k=.75)
        g.face([(m, -OV, rise - .05), (x1, -OV, -.05), (x1, -OV, h), (m, -OV, rise + h)], 'plain', c['trim'], nrm=(0, -1, 0))
        g.face([(x1, -OV, 0), (x1, DEPTH + .2, 0), (x1, DEPTH + .2, h), (x1, -OV, h)], 'plain', c['trim'], nrm=(t, 0, 0), k=.9)
        if g.detail:
            n = round(m / .62)
            for i in range(n):          # cover tiles of the verge
                p, r = ((m + t * m * v, -OV + .06, rise + h + .05 - m * v * s) for v in (i / n * .97, ((i + 1) / n + .02) * .97))
                g.tube([p, r], [.07, .095], 5, 'roof', 'roof', k=.92 + .16 * g.rng.random())
    ridge(g, (m, -OV - .02, rise + h), (m, DEPTH + .2, rise + h))
    with at(g, w, DEPTH, 0, math.pi):
        g.face([(0, 0, 0), (w, 0, 0), (m, 0, rise)], 'plaster', mix(wall, GREY, .3), nrm=(0, -1, 0), uv=[(0, 0), (1, 0), (.5, .4)])
    chimney(g, w * .68, 4.4, .62, 1.7, flank(wall))


def dish(g, x, y, z, r=.42):
    """Satellite dish on a short mast, looking up over the street."""
    if g.detail:
        g.tube([(x, y, z), (x, y, z + .75)], .025, 4, col='iron')
        g.tube([(x + .02, y - .1, z + .5), (x + .1, y - .5, z + .72)], .016, 3, col='iron')
    n = 10 if g.detail else 6
    u, v = norm((1, .25, 0)), norm((-.1, .38, .9))
    ax = norm(cross(u, v))              # points at the street and up
    C = (x, y - .08, z + .8)

    def P(t, q, d): return tuple(C[i] + (u[i] * math.cos(t) + v[i] * math.sin(t)) * q + ax[i] * d for i in range(3))
    for i in range(n):
        a, b = math.tau * i / n, math.tau * (i + 1) / n
        g.face([P(a, r, .0), P(b, r, .0), tuple(C[j] - ax[j] * .12 for j in range(3))], 'plain', 'dish', nrm=ax, k=[1.05, 1.05, .85])
        if g.detail:
            g.face([P(a, r, -.01), P(b, r, -.01), tuple(C[j] - ax[j] * .14 for j in range(3))], 'plain', 'dish', nrm=(-ax[0], -ax[1], -ax[2]), k=.7)


def tank(g, x, y, z):
    """Water tank and sun collector on a frame."""
    g.lathe(x, y, z + .5, [(.5, 0), (.5, .95), (.2, 1.12), (0, 1.12)], 10, 'plain', mix('offwhite', 'sky', .25))
    g.box(x - .55, x + .55, y - .55, y + .55, z, z + .5, 'metal', METAL, skip='d', k=.7)
    P = [(x + .8, y - .5, z + .15), (x + 2.0, y - .5, z + .15), (x + 2.0, y + .5, z + .95), (x + .8, y + .5, z + .95)]
    g.face(P, 'glass1', 'white', uv=[(0, 0), (1, 0), (1, 1), (0, 1)], nrm=(0, -1, 1), mat='a')
    if g.detail:
        g.face([(p[0], p[1] + .03, p[2] - .04) for p in P], 'metal', METAL, nrm=(0, 1, -1), k=.6)
        for p in P[2:]:
            g.tube([(p[0], p[1], z), p], .025, 3, col='pipe')


def flat(g, w, wall, trim, kind):
    hp = .55 if kind == 'a' else .72
    parapet(g, w, wall, hp, trim, dentils=kind == 'b')
    if kind == 'a':
        chimney(g, w * .6, 5, .06, 1.65, flank(wall))
        dish(g, w * .22, .6, .3)
        # stair house at the back
        g.box(w * .1, w * .1 + 1.7, 7, 9.2, .06, 2.1, 'plaster', flank(wall), skip='d')
        slab(g, w * .1 - .1, w * .1 + 1.8, 6.9, 9.3, 2.1, 2.24, trim, skip='')
    else:
        # raised middle of the parapet with a plaque
        m, h = w / 2, min(w * .3, 1.9) / 2 + .1
        g.box(m - h, m + h, .0, .22, hp, hp + .4, 'plaster', wall, skip='d')
        slab(g, m - h - .06, m + h + .06, -.07, .28, hp + .4, hp + .5, trim, skip='')
        tank(g, w * .28 if w > 4 else 1.1, 4.5, .06)
        chimney(g, w * .78, 6.5, .06, 1.5, flank(wall))


def terrace(g, w, wall, c):
    """Roof terrace behind a railing, with a set-back top storey and a pergola."""
    hp, y, h, i = .34, 3.2, 2.5, .35
    parapet(g, w, wall, hp, c['trim'], .14)
    rails(g, [(.08, .11), (w - .08, .11)], hp, .65, .8)
    col = mix(wall, 'cream', .35)
    plaster(g, i, w - i, .06, h, y, col, step=2)
    with at(g, 0, y + .03, 0, 0):
        for x, ww, z, hh in ((1.05 + i, .95, .24, 1.85), (w - 1.35 - i, 1.3, .9, 1.2)) if w > 4 else ((1.0 + i, .85, .24, 1.85), (w - 1.05, .7, .95, 1.15)):
            light(g, x, ww, z, hh, dict(c, col=col))
    g.box(i, w - i, y, DEPTH - .4, .06, h, 'plaster', col, skip='dft', k=.95)
    slab(g, i - .22, w - i + .22, y - .3, DEPTH - .2, h, h + .16, c['trim'], skip='')
    if g.detail:
        z = h - .12
        for x in (i + .1, w - i - .2):
            g.box(x, x + .1, 1.0, 1.1, .06, z, 'wood', 'wood_mid', skip='dt')
        g.box(i - .05, w - i + .05, 1.0, 1.1, z, z + .1, 'wood', 'wood_mid', k=1.05)
        n = round((w - 2 * i) / 1.3)
        for k in range(n + 1):
            x = i + (w - 2 * i - .07) * k / n
            g.box(x, x + .07, .8, y, z + .1, z + .19, 'wood', 'wood_mid', skip='bd')


def kit(w):
    col = lambda t, o='oak': dict(trim=TR[t], wood=WO[o])
    module(f'P_roof_w{w}_tile_a', 'roof')(lambda g, wall: tile_ridge(g, w, wall, 'wood_mid', .22))
    module(f'P_roof_w{w}_tile_b', 'roof')(lambda g, wall: tile_hip(g, w, wall, WO['dark'], .66))
    module(f'P_roof_w{w}_gable_a', 'roof')(lambda g, wall: gable(g, w, wall, dict(col('cream'), col=wall)))
    module(f'P_roof_w{w}_flat_a', 'roof')(lambda g, wall: flat(g, w, wall, TR['cream'], 'a'))
    module(f'P_roof_w{w}_flat_b', 'roof')(lambda g, wall: flat(g, w, wall, TR['pale'], 'b'))
    module(f'P_roof_w{w}_terrace_a', 'roof')(lambda g, wall: terrace(g, w, wall, dict(col('sand'), col=wall)))


for _w in WIDTHS:
    kit(_w)


# ---- corner houses ------------------------------------------------------------------------------------------------------
CORNER = {
    'w6_f3': (dict(trim='cream', items=[*gw(1.35, grille='flat'), D(3.2, .1, 1.1, 2.4, door=2, hood=1, col='wood_warm'), *gw(4.9, grille='flat')]),
              dict(trim='cream', items=[*gw(1.4, 3.4, 6.6, 8.6, grille='flat'), D(5.0, .1, door=0, col='green')]),
              dict(band=1, st=[[C(.7, 2.9, .9), W(4.5)], [W(1.5), B(3.3, 5.6, .7), F(4.45)], ww(1.5, 3, 4.5)]),
              dict(band=1, st=[[W(1.5), W(3.6), Y(5.0, 9.3, .7, [W(1.1), W(3.2)], [W(1.1), W(3.2)], span=2, deck=1)], ww(1.5, 3.6), [W(1.5), W(3.6), F(6.1), W(8.2)]])),
    'w8_f4': (dict(trim='sand', wood='dark', items=[*gw(1.3, 2.9, **dict(grille='bulge')), D(4.7, .1, 1.3, 2.4, door=2, tr=1, hood=1, col='green'), *gw(6.7, grille='flat')]),
              dict(trim='sand', wood='dark', items=[*gw(1.3, 3.2, 5.0, 6.8, 8.6, grille='flat')]),
              dict(trim='sand', wood='dark', band=1, st=[[C(.8, 3.0, .9, span=2, wood='wood_mid'), W(4.6), W(6.7)], ww(4.6, 6.7), [W(1.3), B(2.3, 5.3, .65), F(3.0), F(4.6), W(6.7)], ww(1.3, 3, 4.7, 6.7)]),
              dict(trim='sand', wood='dark', band=1, st=[[W(1.3), W(3.2), W(5.0), C(6.6, 9.2, .9, wood='wood_mid', deck=1)], [*ww(1.3, 3.2, 5.0), F(7.9)], [B(.8, 3.7, .65), F(1.5), F(3.0), W(5), W(7.9, **P3)], ww(1.3, 3.2, 5.0, 6.9, 8.6)])),
}


def corner(g, wall, w, f, s):
    """A house with a second front along x = 0 (it looks to -x), DEPTH long; the plain flank is at x = w."""
    top = GF + f * FH
    ground(g, w, s[0], wall)
    front(g, w, s[2], wall)
    with at(g, 0, DEPTH, 0, -math.pi / 2):
        ground(g, DEPTH, s[1], wall)
        front(g, DEPTH, s[3], wall)
        course(g, [(0, 0), (DEPTH, 0)], top - .22, TR[s[0]['trim']], .13, .24)
    trim = TR[s[0]['trim']]
    for i in range(f):          # the string courses and the plinth meet at the corner
        z = GF + i * FH - (.09 if i else 0)
        slab(g, -.09, 0, -.09, 0, z, z + (.2 if i else .2), trim, skip='rb')
    g.box(-.045, 0, -.045, 0, SKIRT, .47, 'plaster', mix(wall, DARK, .38), skip='rbd')
    if g.detail:
        g.tube([(.012, .012, .5), (.012, .012, top)], .03, 4, 'plaster', wall, k=1.12)
    body(g, wall, w, top, 'r')


for _k, _s in CORNER.items():
    module('P_corner_' + _k, 'body')(lambda g, wall, s=_s, w=int(_k[1]), f=int(_k[4]): corner(g, wall, w, f, s))


# ---- the whole building, far away ---------------------------------------------------------------------------------------
# One stand-in per front of uppers.SPEC, with its windows, cumbas, balconies and courses in their places. The last letter
# is the ground floor: none = a home, s / t = a shop in warm / cool paint. Front c, a plain row of windows, goes without
# its letter. k = the corner house, seen from both streets.
FRAME, PANE = .10, .20      # how far they stand before the wall: at 340 m the depth buffer cannot tell 7 cm apart
MANY = 12                   # more windows than these on a front, and they go without frames
HOME = {4: 'abf', 6: 'abc', 8: 'acb'}       # ground floors with a door and few windows
SHOPS = dict(s=(0x94492F, 'stripe0', (.95, .82, .70), (6, 1, 10)), t=(0x3B6E70, 'stripe2', (.78, .90, 1), (15, 5, 11)))   # wood, awning and its tint, boards
UNIT = [(0, 0), (1, 0), (1, 1), (0, 1)]


def lod_window(g, q, c, name):
    """Frame and pane; the pane shows the room of the near window, so the same windows are lit at night. Fronts with many
    windows (c lean) do without the frame: their panes reach into the white cells above and below theirs in the atlas."""
    x0, x1, z0, z1, y, o = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['o']
    sur, wood = o.get('sur', c.get('sur', 'mould')), o.get('wood', c['wood'])
    cell, flip, v = room(SimpleNamespace(name=name), q['x'], z0)
    col, a, b = mix((.60, .60, .60), wood, .32), 0, 0
    if o.get('shut'):
        g.face(rect(x0 - .5, x1 + .5, z0, z1, y - FRAME), JOIN, o['shut'], k=.9)
    elif sur != 'thin' and c.get('lean'):
        a, b, v = .18 * (cell < 4), .22, (0, 1)
        col = mix(col, c['trim'], .25)
    elif sur != 'thin':
        e = .13 if x1 - x0 > .7 else .08
        g.face(rect(x0 - e, x1 + e, z0 + (.2 if o.get('french') else -.12), z1 + (.26 if o.get('head', c.get('head')) in ('hood', 'ped') else e), y - FRAME), 'plain', c['trim'], k=.97)
    h = z1 - z0
    pane(g, x0 + .03, x1 - .03, z0 + .03 - a, z1 - .03 + b, y - PANE, (cell, flip, v), v=(-a / h, 1 + b / h), col=col)


def lod_box(g, q, col, side, cell='plain', k=1.0):
    """What stands out: front and both cheeks."""
    x0, x1, z0, z1, y, p = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['proj']
    g.face(rect(x0, x1, z0, z1, y - p), cell, col, k=k)
    for x, s in ((x0, -1), (x1, 1)):
        g.face([(x, y, z0), (x, y - p, z0), (x, y - p, z1), (x, y, z1)], cell, side, nrm=(s, 0, 0), k=k * .85)


def lod_cap(g, q, col, k):
    """Roof of a cumba or bay."""
    x0, x1, z, y, v = q['x0'], q['x1'], q['z1'], q['y'], .15
    g.face([(x0 - v, y - q['proj'] - v, z), (x1 + v, y - q['proj'] - v, z), (x1 - .4, y, z + q['cap']), (x0 + .4, y, z + q['cap'])], 'plain', col, nrm=(0, -.1, 1), k=k)


def lod_front(g, w, s, wall, name, **o):
    c = dict(col=wall, trim=TR[s.get('trim', 'cream')], wood=WO[s.get('wood', 'oak')], **{k: s[k] for k in ('sur', 'head') if k in s} | o)
    items = [q for i, st in enumerate(s['st']) for q in put(st, GF + FH * i, 0, i, len(s['st']))]
    c['lean'] = c.get('lean') or sum(q['t'] == 'w' and not q['o'].get('shut') for i in items for q in (i, *i.get('inner', ()))) > MANY
    for q in items:
        if q['t'] == 'w':
            lod_window(g, q, c, name)
        elif q['t'] == 'b':
            z, y, solid = q['z0'], q['y'] - q['proj'], q['o'].get('solid')
            g.face(rect(q['x0'], q['x1'], z - .2, z + (.86 if solid else 0), y), *(('plaster', wall) if solid else ('plain', c['trim'])), k=.86 if solid else .95)
        elif q['t'] == 'c':
            wood = q['o'].get('wood', 'wood')
            glass = mix((.60, .60, .60), wood, .4)
            lod_box(g, q, wood, mix(wood, (.10, .15, .20), .3), k=1.25)
            for zf in q['levels']:
                pane(g, q['x0'] + .12, q['x1'] - .12, zf + .92, min(zf + 2.42, q['z1'] - .38), q['y'] - q['proj'] - FRAME, room(SimpleNamespace(name=name), q['x0'] + 3.12, zf + .92), col=glass)
            if not q['o'].get('deck'):
                lod_cap(g, q, mix(wood, 'wood_warm', .45), 1.0)
        else:
            lod_box(g, q, wall, wall, 'plaster', .6)
            with at(g, q['x0'], q['y'] - q['proj'], 0):
                for r in q['inner']:
                    lod_window(g, r, c, name)
            if not q['o'].get('deck'):
                lod_cap(g, q, 'roof', .86)


def lod_ground(g, w, s, wall):
    trim = TR[s.get('trim', 'cream')]
    for q in s['items']:
        a, b = q['x'] - q['w'] / 2, q['x'] + q['w'] / 2
        if q['t'] == 'd':
            g.face(rect(a, b, q['z'], q['z'] + q['h'], -FRAME), f"door{q['o'].get('door', 0)}", SHOP.get(q['o'].get('col'), 'wood_mid'), uv=UNIT, k=.75)
        else:
            lod_window(g, dict(q, x0=a, x1=b, z0=q['sill'], z1=q['sill'] + q['h'], y=0), dict(trim=trim, wood=WO[s.get('wood', 'oak')], sur='thin'), g.name)


def lod_shop(g, w, look, i):
    """Painted front, lit shelves behind the glass, name board and awning."""
    wood, stripe, tint_, boards = look
    x0, x1 = (.2, 3.8) if w == 4 else (.3, w - .3)
    g.face(rect(x0, x1, .04, 3.5, -FRAME), 'plain', wood, k=.72)
    g.face(rect(x0 + .15, x1 - .15, .6, 2.6, -PANE), f'glass{6 + i % 2}', 'white', uv=UNIT, k=.6)
    m, h = (x0 + x1) / 2, min(3.0, x1 - x0 - .3) / 2
    g.face(rect(m - h, m + h, 2.76, 3.3, -PANE), f'fascia{boards[i % 3]}', 'white', uv=UNIT, k=.85)
    for a, b in ((x0, m), (m, x1)) if w > 4 else ((x0, x1),):
        g.face([(a, -.95, 2.18), (b, -.95, 2.18), (b, -.22, 2.71), (a, -.22, 2.71)], stripe, tint_, uv=UNIT, nrm=(0, -1, 1), k=.85)


def lod(g, wall, w, f, roof, front_, below, near, side=None):
    top, tile, bare = GF + f * FH, roof == 'tile', dict(lean=True) if side else {}
    high = top if tile else top + .55
    ridge = [(DEPTH / 2, top - .02 + (DEPTH / 2 + OV) * PITCH)] if tile else []
    g.face(rect(0, w, .45, high, 0), 'plaster', wall, uv=UNIT, k=[.58, .58, .73, .73])
    g.face(rect(0, w, SKIRT, .45, 0), 'plaster', mix(wall, DARK, .38), k=.6)
    for x, s in ((0, -1), (w, 1)):
        P = [(0, SKIRT), (DEPTH, SKIRT), (DEPTH, high), *ridge, (0, high)]
        g.face([(x, y, z) for y, z in P], 'plaster', wall if side and x == 0 else flank(wall), nrm=(s, 0, 0), uv=[(y / DEPTH, (z - SKIRT) / 20) for y, z in P], k=.95)
    g.face([(0, DEPTH, SKIRT), (w, DEPTH, SKIRT), (w, DEPTH, high), (0, DEPTH, high)], 'plaster', mix(wall, GREY, .3), nrm=(0, 1, 0), uv=UNIT, k=.95)
    if tile:
        (yr, zr), a = ridge[0], top - .02
        for y in (-OV, DEPTH + .2):
            g.face([(0, y, a), (w, y, a), (w, yr, zr), (0, yr, zr)], 'plain', 'roof', nrm=(0, 0, 1), k=.77)
    else:
        g.face([(0, 0, high), (w, 0, high), (w, DEPTH, high), (0, DEPTH, high)], 'plain', mix('stone', 'rose', .25), nrm=(0, 0, 1), k=.85)
        g.face(rect(0, w, top - .2, top + .1, -FRAME), 'plain', TR[front_.get('trim', 'cream')])
    lod_front(g, w, front_, wall, near, **bare)
    if isinstance(below, dict):
        lod_ground(g, w, below, wall)
    else:
        lod_shop(g, w, below, len(front_['st'][0]) + w)
    if side:
        with at(g, 0, DEPTH, 0, -math.pi / 2):
            lod_ground(g, DEPTH, side[0], wall)
            lod_front(g, DEPTH, side[1], wall, near, **bare)
    if front_.get('band') or front_.get('sills'):
        for i in range(f):
            z = GF + FH * i - (.09 if i else 0) + (.7 if front_.get('sills') else 0)
            g.face(rect(0, w, z, z + .2, -FRAME), 'plain', TR[front_.get('trim', 'cream')])


def stand_in(w, f, v, front_, side=None):
    i = 'abcdefk'.index(v)
    home = CORNER[f'w{w}_f{f}'][0] if side else GSPEC[f'w{w}_{HOME[w][i % 3]}']
    near = f'P_corner_w{w}_f{f}' if side else f'P_up_w{w}_f{f}_{v}'
    for below, look in (('', home), *(() if side else ((f'_{t}', SHOPS[t]) for t in SHOPS))):
        for r in ('tile', 'flat'):
            module(f'P_lod_w{w}_f{f}_{r}' + (f'_{v}' if v != 'c' else '') + below, 'lod', far=False)(
                lambda g, wall, look=look, r=r: lod(g, wall, w, f, r, front_, look, near, side))


for _k, _s in SPEC.items():
    stand_in(int(_k[1]), int(_k[4]), _k[6], _s)
for _k, _s in CORNER.items():
    stand_in(int(_k[1]), int(_k[4]), 'k', _s[2], (_s[1], _s[3]))
