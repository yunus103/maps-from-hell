"""Roofs P_roof_w{4,6,8}_{tile,gable,flat,terrace}_{a..}: origin at the eaves (z 0 = top of the walls), 10 m deep, laid out
so that a depth scale of .4-2.2 only stretches them. Only ridge tiles pass the ends 0 and w, by up to 7 cm. Also P_corner_* (corner
houses) and P_lod_* (a whole building past 240 m)."""
import math

from core import add, cross, dot, mix, norm, sub
from houses import DARK, GREY, W, D, at, rect, sweep
from houses import wall as plaster
from lib import DEPTH, FH, FLOORS, GF, SKIRT, WIDTHS, module
from grounds import OWN, body, flank, ground, gw, light
from uppers import P3, TR, WO, B, C, F, Y, course, front, rails, slab, window, ww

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
COLS = {4: (1.2, 2.8), 6: (1.2, 3.0, 4.8), 8: (1.25, 3.1, 4.9, 6.75)}


def lod(g, wall, w, f, roof):
    top, trim, y = GF + f * FH, TR['sand'], -.14     # windows well before the wall: planes 3 cm apart flicker at 1 km
    tone = dict(k=.95)
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    g.face(rect(0, w, GF, top, 0), 'plaster', wall, uv=uv, k=.76)
    g.face(rect(0, w, .45, GF, 0), 'plaster', wall, uv=uv, k=[.48, .48, .66, .66])
    g.face(rect(0, w, SKIRT, .45, 0), 'plaster', mix(wall, DARK, .38), k=.48)
    for x, s in ((0, -1), (w, 1)):
        g.face([(x, 0, SKIRT), (x, DEPTH, SKIRT), (x, DEPTH, top), (x, 0, top)], 'plaster', flank(wall), nrm=(s, 0, 0), uv=uv, **tone)
    g.face([(0, DEPTH, SKIRT), (w, DEPTH, SKIRT), (w, DEPTH, top), (0, DEPTH, top)], 'plaster', mix(wall, GREY, .3), nrm=(0, 1, 0), uv=uv, **tone)
    pic = mix(trim, (.13, .17, .21), .84)        # trim, pane and frame of one window
    for i in range(f + 1):
        z = GF + (i - 1) * FH + .62 if i else .9
        for x in COLS[w]:
            g.face(rect(x - .56, x + .56, z, z + (1.95 if i else 1.65), y), 'plain', pic, k=.94 if i else .8)
    if roof == 'tile':
        zr = -.02 + (DEPTH / 2 + OV) * PITCH
        a, b = top - .02, top + zr
        g.face([(0, -OV, a), (w, -OV, a), (w, DEPTH / 2, b), (0, DEPTH / 2, b)], 'plain', 'roof', nrm=(0, -1, 2), k=.77)
        g.face([(0, DEPTH + .2, a), (w, DEPTH + .2, a), (w, DEPTH / 2, b), (0, DEPTH / 2, b)], 'plain', 'roof', nrm=(0, 1, 2), k=.77)
        g.face([(0, -OV, a - .1), (w, -OV, a - .1), (w, -OV, a), (0, -OV, a)], 'plain', 'wood_mid', nrm=(0, -1, 0))
        for x, s in ((0, -1), (w, 1)):
            g.face([(x, 0, top), (x, DEPTH, top), (x, DEPTH / 2, b)], 'plaster', flank(wall), nrm=(s, 0, 0), uv=[(0, 0), (1, 0), (.5, .2)], **tone)
    else:
        h = top + .55
        g.box(0, w, 0, DEPTH, top, h, 'plaster', wall, skip='td')
        g.face([(0, 0, h), (w, 0, h), (w, DEPTH, h), (0, DEPTH, h)], 'plain', mix('stone', 'rose', .25), nrm=(0, 0, 1), k=.85)
        g.face(rect(0, w, top - .2, top + .1, y), 'plain', trim)


for _w in WIDTHS:
    for _f in FLOORS:
        for _r in ('tile', 'flat'):
            module(f'P_lod_w{_w}_f{_f}_{_r}', 'lod', far=False)(lambda g, wall, w=_w, f=_f, r=_r: lod(g, wall, w, f, r))
