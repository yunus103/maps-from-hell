"""Upper storeys of the houses: P_up_w{4,6,8}_f{2,3,4}_{a..}, from GF up, front only (P_body closes them).

SPEC lists a front storey by storey with the pilot's words (W window, F french door, C timber cumba, B balcony, Y plaster
bay). The parts here are the pilot's in a leaner build: about half its triangles, no bar thinner than 25 mm.
What stands out keeps END from both ends (neighbours meet at any angle) and never reaches below LOW: shop boards hang there.
"""
import math
import random
import zlib

from core import mix
from houses import (DARK, GREY, JOIN, SURROUND, TRIMS, B, C, F, W, Y, arch, at, brush, loft, pane, rect, sash, seams,
                    shutter_leaf, surround, sweep, timber)
from houses import box as cbox
from houses import wall as plaster
from lib import FH, GF, module

END, LOW = .25, GF - .3
TR = dict(cream=TRIMS['L'][0], sand=TRIMS['L'][2], pale=mix('offwhite', 'sand', .25), stone=mix('stone', 'sand', .55))
WO = dict(oak='wood_mid', dark=mix('wood', 'wood_mid', .5), white=mix('offwhite', 'sand', .18), green=mix('green', 'wood', .35),
          blue=mix(mix('blue', 'teal', .55), 'wood', .2), teal=mix('teal', 'wood', .12), red=mix('red', 'wood', .5))
STYLES = {}     # P_up name: timber | stone | plain, for the placer to weigh by district
ROOMS = (0, .33), (2, .10), (3, .06), (1, .22), (4, .18), (5, .11)     # glass cell and its share; 0 2 3 glow at night


# ---- windows ----------------------------------------------------------------------------------------------------------
def room(g, x, z):
    """What is behind the window at (x, z), the same in the near and the far version."""
    r = random.Random(zlib.crc32(f'{g.name} {x:.2f} {z:.2f}'.encode()))
    t = r.random()
    for c, share in ROOMS:
        t -= share
        if t < 0:
            break
    return c, r.random() < .5, r.choice(((0, 1), (.24, 1), (0, .78))) if c == 4 else (0, 1)


def slab(g, x0, x1, y0, y1, z0, z1, col, k=1.0, skip='b'):
    """Box with the light painted on: sunny top, dim underside."""
    for f, m in (('t', 1.14), ('d', .8), ('flrb', 1.0)):
        g.box(x0, x1, y0, y1, z0, z1, 'plain', col, skip=skip + ''.join(q for q in 'lrfbtd' if q not in f), k=k * m)


def casing(g, x0, x1, z0, z1, y, col, w, proj=.06, d=.2):
    """Plain raised band round an opening, with its reveal."""
    def L(o, yy): return rect(x0 - o, x1 + o, z0, z1 + o, yy)
    loft(g, [L(w, y), L(w, y - proj), L(0, y - proj)], col, ['e', 1], skip=(0,))
    loft(g, [L(0, y - proj), L(0, y + d)], mix(col, DARK, .3), [(1.0, .72)], skip=(0,))


def corbel(g, x, y, out, z, h, w, col, cell='plain', k=1.0):
    """Scroll console under a soffit at z, w thick from x."""
    P = [(out, 0), (out, -.07), (out * .62, -.12 - h * .16), (.10, -h * .72), (.09, -h), (0, -h)] if g.detail else [(out, 0), (0, -h)]
    for p, q in zip(P, P[1:]):
        g.face([(x, y - p[0], z + p[1]), (x, y - q[0], z + q[1]), (x + w, y - q[0], z + q[1]), (x + w, y - p[0], z + p[1])], cell, col,
               nrm=(0, -1, -.4), k=k * (1.1 if p[0] == q[0] else .95))
        for xx, s in ((x, -1), (x + w, 1)):
            g.face([(xx, y, z), (xx, y - p[0], z + p[1]), (xx, y - q[0], z + q[1])], cell, col, nrm=(s, 0, 0), k=k * .84)


def head(g, x0, x1, z1, y, w, kind, col):
    """What crowns a window: hood, ped (triangle), key (stone)."""
    z = z1 + w + .05
    if kind == 'key':
        xm = (x0 + x1) / 2
        L = [(xm - .07, z1 - .02), (xm + .07, z1 - .02), (xm + .11, z + .03), (xm - .11, z + .03)]
        loft(g, [[(a, y, b) for a, b in L], [(a, y - .11, b) for a, b in L]], col, ['e'])
        g.face([(a, y - .11, b) for a, b in L], 'plain', col, k=1.04)
        return
    a, b = x0 - w - .06, x1 + w + .06
    if g.detail:
        sweep(g, [(a, y), (b, y)], [(0, z - .04), (.06, z - .03), (.14, z + .05), (.14, z + .1), (0, z + .13)], col)
    else:
        g.face(rect(a, b, z - .04, z + .1, y - .1), 'plain', col)
    if kind == 'ped':
        xm, zt = (a + b) / 2, z + .1 + (b - a) * .2
        yy = y - .1
        g.face([(a, yy, z + .1), (b, yy, z + .1), (xm, yy, zt)], 'plain', col, k=.97)
        for p, s in ((a, -1), (b, 1)):
            g.face([(p, yy, z + .1), (xm, yy, zt), (xm, y, zt), (p, y, z + .1)], 'plain', col, nrm=(s * .3, 0, 1), k=1.16)


def window(g, q, c):
    """q as placed by put(), c: the house's colours and habits (trim, wood, sur, pane)."""
    x0, x1, z0, z1, y, o = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['o']
    trim, wood = o.get('trim', c['trim']), o.get('wood', c['wood'])
    sur, kind = o.get('sur', c.get('sur', 'mould')), o.get('pane') or ('french' if o.get('french') else c.get('pane', 'sash'))
    w = {'mould': SURROUND if x1 - x0 > .7 else .08, 'band': .13, 'thin': .06}[sur]
    crown = o.get('head', c.get('head'))
    cell = room(g, q['x'], z0)
    if not g.detail:
        g.face(rect(x0 - w, x1 + w, z0 - (.02 if o.get('french') else .12), z1 + w, y - .03), 'plain', trim, k=.97)
        if o.get('blind'):
            g.face(rect(x0, x1, z0, z1, y - .06), 'plaster', mix(c['col'], GREY, .3), k=.8)
        else:
            pane(g, x0 + .03, x1 - .03, z0 + .03, z1 - .03, y - .06, cell, col=mix((.60, .60, .60), wood, .32))
        if crown and crown != 'key':
            head(g, x0, x1, z1, y, w, crown, trim)
        if o.get('shut'):
            v = min(.42, (x1 - x0) * .52)
            for a in (x0 - w - .02 - v, x1 + w + .02):
                g.face(rect(a, a + v, z0, z1, y - .04), JOIN, o['shut'], k=.86)
        return
    round_ = o.get('arch')
    d = .22
    if o.get('blind'):
        surround(g, x0, x1, z0, z1, y, trim, w=w, d=.1)
        g.face(rect(x0, x1, z0, z1, y + .09), 'plaster', mix(c['col'], GREY, .3), k=[.98, .98, .8, .8])
    elif round_:
        surround(g, x0, x1, z0, z1, y, trim, w=w, d=d, shape=curve)
    elif sur == 'mould':
        surround(g, x0, x1, z0, z1, y, trim, w=w, d=d)
    else:
        casing(g, x0, x1, z0, z1, y, trim, w, .06 if sur == 'band' else .035, d)
    if crown:
        head(g, x0, x1, z1, y, w, crown, trim)
    if o.get('french'):
        slab(g, x0 - .02, x1 + .02, y - .04, y + d, z0 - .06, z0, 'step')
    elif z0 < GF + FH:
        cbox(g, x0 - w - .05, x1 + w + .05, y - .16, y + d, z0 - .12, z0, trim, .025, k=1.03)
    else:
        slab(g, x0 - w - .05, x1 + w + .05, y - .16, y + d, z0 - .12, z0, trim)
    if o.get('blind'):
        return
    ys = y + d - .06
    if round_:
        zm = z0 + (z1 - z0) * .45
        L = [curve(x0, x1, zm, z1, ys), curve(x0 + .06, x1 - .06, zm + .05, z1 - .06, ys), curve(x0 + .065, x1 - .065, zm + .055, z1 - .065, ys + .035)]
        loft(g, L, wood, [1, 'e'], JOIN)
        r = L[-1]            # the box round this pane is the upper part of the cell
        g.face(r, f'glass{cell[0]}', 'white', uv=[((p[0] - r[0][0]) / (r[1][0] - r[0][0]), .45 + .55 * (p[2] - zm - .055) / (z1 - zm - .12)) for p in r], k=.95)
        sash(g, x0, x1, z0, zm + .03, ys + .03, wood, cell=cell[0], v=(0, .45))
    elif kind == 'sash':
        zm = (z0 + z1) / 2
        plant = cell[0] == 5
        sash(g, x0, x1, zm - .025, z1, ys, wood, .07, 1 if plant else cell, (.35, 1) if plant else (.5, 1))
        sash(g, x0, x1, z0, zm + .025, ys + .035, wood, .07, cell, (0, 1) if plant else (0, .5))
    elif kind == 'pair':     # two casements
        xm = (x0 + x1) / 2
        for a, b, u in ((x0, xm, (0, .5)), (xm, x1, (.5, 1))):
            sash(g, a, b, z0, z1, ys, wood, .06, cell, u=u)
    elif kind == 'french':
        xm, zt = (x0 + x1) / 2, z1 - .45
        sash(g, x0, x1, zt - .02, z1, ys, wood, cell=cell, v=(.78, 1))
        for a, b, u in ((x0, xm, (0, .5)), (xm, x1, (.5, 1))):
            sash(g, a, b, z0 + .5, zt - .02, ys + .012, wood, .06, cell, (0, .78), u)
            loft(g, [rect(a, b, z0, z0 + .5, ys + .012), rect(a + .07, b - .07, z0 + .07, z0 + .43, ys + .012), rect(a + .09, b - .09, z0 + .09, z0 + .41, ys + .035)], wood, [1, .65], JOIN)
            g.face(rect(a + .09, b - .09, z0 + .09, z0 + .41, ys + .035), JOIN, wood, k=1.05)
    else:                    # triple: a wide light between two casements
        a, b = x0 + (x1 - x0) * .29, x1 - (x1 - x0) * .29
        for p, r, u in ((x0, a, (0, .29)), (a, b, (.29, .71)), (b, x1, (.71, 1))):
            sash(g, p, r, z0, z1, ys, wood, .06, cell, u=u)
    if o.get('shut'):
        sw = min(.42, (x1 - x0) * .52)
        for a in (x0 - w - .02 - sw, x1 + w + .02):
            shutter_leaf(g, a, a + sw, z0 - .02, z1 + .02, y, o['shut'])


def curve(x0, x1, z0, z1, y, off=0.0): return arch(x0, x1, z0, z1, y, off, 6)


def spandrels(g, q, col):
    """The wall between the square hole and the round head of an arched window, and the soffit of the arch."""
    r, xc = (q['x1'] - q['x0']) / 2, (q['x0'] + q['x1']) / 2
    for s in (-1, 1):
        p = [(xc + s * r * math.cos(math.pi / 6 * i), q['y'], q['z1'] - r + r * math.sin(math.pi / 6 * i)) for i in range(4)]
        for a, b in zip(p, p[1:]):
            g.face([(xc + s * r, q['y'], q['z1']), a, b], 'plaster', col, nrm=(0, -1, 0))
            c, d = ((v[0], v[1] + .17, v[2]) for v in (b, a))
            g.face([a, b, c, d], 'plaster', col, nrm=(2 * xc - a[0] - b[0], 0, 2 * (q['z1'] - r) - a[2] - b[2]), k=.72)


# ---- walls ------------------------------------------------------------------------------------------------------------
def skin(g, x0, x1, z0, z1, y, c, holes=(), occ=(), step=1.1):
    """Wall of a front: plaster, or painted weatherboards (c['clad'])."""
    if not c.get('clad') or not g.detail:
        plaster(g, x0, x1, z0, z1, y, mix(c['col'], 'wood', .06) if c.get('clad') else c['col'], holes if g.detail else (), occ, step=step)
        return
    i0 = len(g.v)

    def k(x, z): return min([1.0] + [1 - s * max(0, 1 - (zz - z) / .35) for a, b, zz, s in occ if z <= zz + .01 and a <= x <= b])
    g.grid(x0, x1, z0, z1, y, 'wood', c['col'], holes=[*holes, *((9e5, 9e6, zz - .35, zz) for _, _, zz, _ in occ)], step=step, k=k)
    brush(g, i0)


def course(g, path, z, col, o=.09, h=.2):
    """String course with its underside at z."""
    sweep(g, path, [(0, z), (o, z), (o, z + h - .03), (0, z + h)], col)


# ---- what stands out ----------------------------------------------------------------------------------------------------
def rails(g, path, z, h=.95, gap=.23):
    """Iron balustrade along a plan path."""
    if not g.detail:
        for a, b in zip(path, path[1:]):
            g.face([(*a, z + h - .06), (*b, z + h - .06), (*b, z + h), (*a, z + h)], 'metal', 'iron')
        return
    for zz, r in ((z + h, .024), (z + .1, .016)):
        g.tube([(*p, zz) for p in path], r, 4, col='iron')
    for a, b in zip(path, path[1:]):
        n = max(1, round(math.dist(a, b) / gap))
        for i in range(n):
            x, yy = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
            g.tube([(x, yy, z), (x, yy, z + h)], .024 if i == 0 else .015, 4 if i == 0 else 3, col='iron')


def balcony(g, q, c):
    x0, x1, z, y, p, o = q['x0'], q['x1'], q['z0'], q['y'], q['proj'], q['o']
    path = [(x0, y), (x0, y - p), (x1, y - p), (x1, y)]
    t, trim = .2, c['trim']
    g.face([(*v, z - t) for v in path], 'plain', trim, nrm=(0, 0, -1), k=.7)
    g.face([(*v, z) for v in path], 'plain', 'step', nrm=(0, 0, 1))
    n, h = 2 if x1 - x0 < 2.6 else 3, min(.32, z - t - LOW)
    if h > .2:
        for i in range(n):
            corbel(g, x0 + .15 + (x1 - x0 - .3 - .15) * i / (n - 1), y, p * .72, z - t, h, .15, trim)
    if o.get('solid'):      # plastered parapet of the apartment houses
        hp = .82
        sweep(g, path, [(0, z - t), (0, z + hp)], c['col'], 'plaster', caps=False)
        inner = [(x0 + .1, y), (x0 + .1, y - p + .1), (x1 - .1, y - p + .1), (x1 - .1, y)]
        for a, b in zip(inner, inner[1:]):
            g.face([(*b, z), (*a, z), (*a, z + hp), (*b, z + hp)], 'plaster', c['col'], k=.8)
        sweep(g, path, [(0, z + hp), (.03, z + hp), (.03, z + hp + .07), (-.13, z + hp + .07)], trim, caps=False)
        return
    sweep(g, path, [(0, z - t), (.05, z - .1), (.05, z - .015), (0, z)], trim, caps=False)
    i = .04
    rails(g, [(x0 + i, y), (x0 + i, y - p + i), (x1 - i, y - p + i), (x1 - i, y)], z)


def cumba(g, q, c):
    """Timber bay over q['levels'] storeys: moulded base on consoles, panelled aprons, windows all round, hipped cap or an
    open deck (o deck) for the storey above."""
    x0, x1, z0, z1, y, p, o = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['proj'], q['o']
    col = o.get('wood', 'wood')
    cap, ps, a = o.get('cap', mix(col, 'wood_warm', .45)), mix(col, 'wood_mid', .6), o.get('cant', 0)
    path = [(x0, y), (x0 + a, y - p), (x1 - a, y - p), (x1, y)]
    n0 = o.get('bays') or max(1, round((x1 - x0 - 2 * a - .1) / .85))
    zc = z1 - .22
    g.face([(*v, z0) for v in path], JOIN, col, nrm=(0, 0, -1), k=.55)
    if g.detail:
        sweep(g, path, [(0, z0), (.07, z0), (.07, z0 + .1), (0, z0 + .15)], col, 'wood', caps=False, k=1.05)
        sweep(g, path, [(0, zc), (.05, zc + .03), (.15, zc + .14), (.15, z1)], col, 'wood', caps=False, k=1.12)
    else:
        sweep(g, path, [(.1, zc + .06), (.1, z1)], col, JOIN, caps=False, k=1.2)
    for i, (s, e) in enumerate(zip(path, path[1:])):
        w, t = math.dist(s, e), .12
        n = n0 if i == 1 else 1
        with at(g, s[0], s[1], 0, math.atan2(e[1] - s[1], e[0] - s[0])):
            i0 = len(g.v)
            if not g.detail:
                g.face(rect(0, w, z0, z1 - .1, 0), JOIN, col, uv=[(0, 0), (.9, 0), (.9, 1), (0, 1)], k=1.2)
            for j, zf in enumerate(q['levels']):
                last = zf == q['levels'][-1]
                zp, zs, zh = zf + (.15 if not j else .06), zf + .92, min(zf + 2.42, z1 - .38)
                zt = zc if last else zf + FH - .06
                xs = [t + (w - 2 * t + .09) * m / n for m in range(n + 1)]
                holes = [(b, d - .09) for b, d in zip(xs, xs[1:])]
                if g.detail:
                    for m in range(n):
                        b, d, v = w * m / n, w * (m + 1) / n, .10
                        loft(g, [rect(b, d, zp, zs - .06, 0), rect(b + v, d - v, zp + v, zs - .06 - v, 0), rect(b + v + .02, d - v - .02, zp + v + .02, zs - .08 - v, .035)], col, [1, 'r'], 'wood')
                        timber(g, b + v + .02, d - v - .02, zp + v + .02, zs - .08 - v, .035, col, 1.02, 3, up=True)
                    edge = [0] + [v for h in holes for v in h] + [w]
                    for b, d in zip(edge[::2], edge[1::2]):
                        timber(g, b, d, zs, zh, 0, col)
                    timber(g, 0, w, zh, zt, 0, col, 1.04)
                for b, d in holes:
                    cell = room(g, x0 + b + i * 3, zs)
                    if not g.detail:
                        pane(g, b, d, zs, zh, -.03, cell, col=mix((.62, .62, .62), ps, .3))
                        continue
                    L = [rect(b, d, zs, zh, 0), rect(b, d, zs, zh, .05), rect(b + .05, d - .05, zs + .05, zh - .05, .05), rect(b + .055, d - .055, zs + .055, zh - .055, .085)]
                    loft(g, L[:2], col, ['r'], 'wood')
                    loft(g, L[1:], ps, [1, 'e'], JOIN)
                    pane(g, b + .055, d - .055, zs + .055, zh - .055, .085, cell)
                    zm = (zs + zh) / 2
                    slab(g, b + .05, d - .05, .035, .085, zm - .03, zm + .03, ps, skip='blr')
            tint_side(g, i0, 1.08 if i == 1 else .9)
    if g.detail:
        for v in path[1:3]:
            g.tube([(v[0], v[1], z0 + .15), (v[0], v[1], zc)], .03, 4, JOIN, col, k=1.35)
        for zf in q['levels']:
            if zf != z0:     # belt between two storeys
                sweep(g, path, [(0, zf - .1), (.06, zf - .08), (.06, zf + .03), (0, zf + .06)], col, 'wood', caps=False, k=1.1)
            sweep(g, path, [(0, zf + .84), (.06, zf + .86), (.06, zf + .91), (0, zf + .93)], col, 'wood', caps=False, k=1.16)
    v = .15
    E = [(x0 - v, y), (x0 + a - (v if not a else v * .55), y - p - v), (x1 - a + (v if not a else v * .55), y - p - v), (x1 + v, y)]
    if o.get('deck'):
        g.face([(*b, z1) for b in E], 'plain', 'step', nrm=(0, 0, 1))
        i = .06
        rails(g, [(x0 + i, y), (x0 + a + i, y - p + i), (x1 - a - i, y - p + i), (x1 - i, y)], z1, .92)
    else:
        r0, r1, zr = (x0 + (x1 - x0) * .27, y), (x1 - (x1 - x0) * .27, y), z1 + q['cap']
        for f in ([(*E[0], z1), (*E[1], z1), (*r0, zr)], [(*E[1], z1), (*E[2], z1), (*r1, zr), (*r0, zr)], [(*E[2], z1), (*E[3], z1), (*r1, zr)]):
            g.face(f, JOIN, cap, nrm=(0, -.1, 1), k=[1.05, 1.05, .92, .92][:len(f)])
        if g.detail:
            for b, d in ((E[1], r0), (E[2], r1)):
                g.tube([(*b, z1 + .005), (*d, zr)], .024, 4, JOIN, cap, k=1.35)
    n = 2 if x1 - x0 < 2.5 else 3
    for i in range(n):
        corbel(g, x0 + a * .6 + .12 + (x1 - x0 - a * 1.2 - .24 - .15) * i / (n - 1), y, p * .8, z0, min(.45, z0 - LOW), .15, col, 'wood' if g.detail else JOIN, 1.08)


def tint_side(g, i0, f):
    for i in range(i0, len(g.c)):
        g.c[i] = tuple(v * f for v in g.c[i])


def bay(g, q, c):
    """Plastered part of the front standing forward over q['levels'] storeys, on consoles, under a tiled skirt or a flat
    cornice (o deck: the balcony of the storey above)."""
    x0, x1, z0, z1, y, p, o = q['x0'], q['x1'], q['z0'], q['z1'], q['y'], q['proj'], q['o']
    w, trim = x1 - x0, c['trim']
    path = [(x0, y), (x0, y - p), (x1, y - p), (x1, y)]
    for x, yy, yaw, sg in ((x0, y, -math.pi / 2, 1), (x1, y - p, math.pi / 2, -1)):
        with at(g, x, yy, 0, yaw):
            skin(g, 0, p, z0, z1, 0, c, step=1.7)
    with at(g, x0, y - p, 0):
        inner = q['inner']
        skin(g, 0, w, z0, z1, 0, c, [(r['x0'], r['x1'], r['z0'], r['z1']) for r in inner], [(0, w, z1, .16)])
        for r in inner:
            window(g, r, c)
            if r['o'].get('arch') and g.detail:
                spandrels(g, r, c['col'])
    g.face([(*v, z0) for v in path], 'plain', c['col'], nrm=(0, 0, -1), k=.72)
    if g.detail:
        for x in (x0 + .012, x1 - .012):
            g.tube([(x, y - p + .012, z0), (x, y - p + .012, z1)], .03, 4, 'plaster', c['col'], k=1.12)
    course(g, path, z0 + .02, trim, .07, .17)
    for zf in q['levels'][1:]:
        if c.get('band'):
            course(g, path, zf - .08, trim, .06, .16)
    e = .13
    if o.get('deck'):
        sweep(g, path, [(0, z1 - .2), (.05, z1 - .17), (e, z1 - .07), (e, z1)], trim, caps=False)
        g.face([(x0 - e, y, z1), (x0 - e, y - p - e, z1), (x1 + e, y - p - e, z1), (x1 + e, y, z1)], 'plain', 'step', nrm=(0, 0, 1))
        i = .05
        rails(g, [(x0 + i, y), (x0 + i, y - p + i), (x1 - i, y - p + i), (x1 - i, y)], z1, .92)
    else:
        sweep(g, path, [(0, z1 - .14), (.05, z1 - .11), (e, z1 - .04), (e, z1)], trim, caps=False)
        zr, r = z1 + q['cap'], min(.35, p * .6)
        E, R = [(x0 - e, y), (x0 - e, y - p - e), (x1 + e, y - p - e), (x1 + e, y)], [(x0 + r, y), (x1 - r, y)]
        for f in ([(*E[0], z1), (*E[1], z1), (*R[0], zr)], [(*E[2], z1), (*E[3], z1), (*R[1], zr)]):
            g.face(f, 'plain', 'roof', nrm=(0, 0, 1), k=.86)
        ts = seams(0, w + 2 * e, 2.4)
        for a, b in zip(ts, ts[1:]):    # painted tiles, running up the slope
            f = [(E[1][0] + a, E[1][1], z1), (E[1][0] + b, E[1][1], z1)]
            t = [(min(max(v[0], R[0][0]), R[1][0]), y, zr) for v in f]
            g.face([*f, *(t[::-1] if t[0] != t[1] else t[:1])], 'roof', 'roof', nrm=(0, -1, 1), uv=[(0, 0), ((b - a) / 2.4, 0), ((b - a) / 2.4, .45), (0, .45)][:4 if t[0] != t[1] else 3])
    n = max(2, round(w / 1.4) + 1)
    for i in range(n):
        corbel(g, x0 + .08 + (w - .32) * i / (n - 1), y, p * .85, z0, min(.45, z0 - LOW), .16, trim)


# ---- a front ----------------------------------------------------------------------------------------------------------
def put(items, z, y, i, n):
    """Items of storey i of n (floor at z) with absolute x0 x1 z0 z1. o span: how many storeys a bay or cumba runs up."""
    out = []
    for it in items:
        q, o = dict(it, y=y), it['o']
        if q['t'] == 'w':
            q.update(x0=q['x'] - q['w'] / 2, x1=q['x'] + q['w'] / 2, z0=z + q['sill'], z1=z + q['sill'] + q['h'])
        elif q['t'] == 'b':
            q.update(z0=z)
        else:
            m = o.get('span', 1)
            q['levels'] = [z + FH * j for j in range(m)]
            top = z + FH * m
            if o.get('deck'):
                q.update(z0=z, z1=top, cap=0)
            elif i + m == n:                     # under the eaves
                q.update(z0=z, z1=top - (.68 if q['t'] == 'c' else .62), cap=.34)
            else:
                q.update(z0=z, z1=top - (.26 if q['t'] == 'c' else .34), cap=.46)
            if q['t'] == 'y':                    # items: one list per storey, x from the bay's left end
                rows = q['items'] if isinstance(q['items'][0], (list, tuple)) else [q['items']]
                q['inner'] = [r for j, row in enumerate(rows) for r in put(row, z + FH * j, 0, 0, 9)]
        out.append(q)
    return out


def cut(a, b, spans):
    """[a, b] without the spans."""
    out = []
    for p, q in sorted(spans):
        if p > a + .03:
            out.append((a, min(p, b)))
        a = max(a, q)
    return out + [(a, b)] * (b - a > .03)


def quoins(g, w, z0, z1, col, wide=(.44, .28)):
    """Corner stones up both ends of a front."""
    if not g.detail:
        for a, b in ((0, .36), (w - .36, w)):
            g.face(rect(a, b, z0, z1, -.03), 'plain', col, k=.96)
        return
    n = round((z1 - z0) / .5)
    h = (z1 - z0) / n
    for i in range(n):
        v, z, k = wide[i % 2], z0 + h * i, .95 + .1 * g.rng.random()
        for a, b, x in ((0, v, v), (w - v, w, w - v)):
            g.face(rect(a, b, z + .018, z + h - .018, -.05), 'stone', col, k=k)
            g.face([(x, -.05, z + .018), (x, 0, z + .018), (x, 0, z + h - .018), (x, -.05, z + h - .018)], 'stone', col, nrm=(1 if a == 0 else -1, 0, 0), k=k * .9)
            g.face([(a, -.05, z + h - .018), (b, -.05, z + h - .018), (b, 0, z + h), (a, 0, z + h)], 'stone', col, k=k * 1.15)


def strips(g, w, z0, z1, col, v=.28):
    """Flat pilasters at both ends."""
    for a, b in ((.02, v), (w - v, w - .02)):
        if not g.detail:
            g.face(rect(a, b, z0, z1, -.06), 'plain', col, k=.97)
            continue
        for p, q in zip(seams(z0 + .3, z1 - .16, 99, 1.6), seams(z0 + .3, z1 - .16, 99, 1.6)[1:]):
            g.box(a, b, -.06, 0, p, q, 'plain', col, skip='btd')
        for p, q, e in ((z0, z0 + .3, .115), (z1 - .16, z1, .115)):
            slab(g, a, b, -e, 0, p, q, col)


def front(g, w, s, wall, z=GF):
    """Draws the storeys s['st'] on the plane y = 0."""
    c = dict(col=wall, trim=TR[s.get('trim', 'cream')], wood=WO[s.get('wood', 'oak')], **{k: s[k] for k in ('sur', 'pane', 'head', 'clad', 'band') if k in s})
    n = len(s['st'])
    top = z + FH * n
    rows = [put(items, z + FH * i, 0, i, n) for i, items in enumerate(s['st'])]
    items = [q for r in rows for q in r]
    big = [q for q in items if q['t'] in 'cy']
    holes = [(q['x0'], q['x1'], q['z0'], q['z1']) for q in items if q['t'] == 'w'] + [(q['x0'] + .04, q['x1'] - .04, q['z0'] + .04, q['z1'] - .04) for q in big]
    occ = [(0, w, top, .2)]
    lines = [z, *([z + FH * i for i in range(1, n)] if s.get('band') and g.detail else []), top]     # a string course hides the seams
    for a, b in zip(lines, lines[1:]):
        skin(g, 0, w, a, b, 0, c, [h for h in holes if h[2] < b and h[3] > a], occ)
    for q in items:
        assert q['t'] == 'w' or END <= q['x0'] - .15 * (q['t'] == 'c') - .13 * (q['t'] == 'y') and q['x1'] + .15 * (q['t'] == 'c') + .13 * (q['t'] == 'y') <= w - END + 1e-6, (g.name, q['t'], q['x0'], q['x1'])
        dict(w=window, b=balcony, c=cumba, y=bay)[q['t']](g, q, c)
        if q['o'].get('arch') and g.detail:
            spandrels(g, q, c['col'])
    deep = []       # string courses, broken where something larger covers them
    if s.get('band'):
        deep += [(z + FH * i - (.09 if i else -.0), .09 if i else .1, .2) for i in range(n)]
    if s.get('sills'):
        deep += [(z + FH * i + .74 - .125, .06, .13) for i in range(n)]
    for zz, o, h in deep:
        over = [(q['x0'] - v, q['x1'] + v) for q in big for v in [-.3 if zz + h > q['z1'] else .08 if zz < q['z0'] + .2 else .055 * (q['t'] == 'y')] if q['z0'] - .01 <= zz < q['z1'] + q['cap'] * .5]
        over += [(q['x0'], q['x1']) for q in items if q['t'] == 'b' and q['z0'] - .3 < zz < q['z0'] + (1 if q['o'].get('solid') else 0)]
        over += [(q['x0'] - .16, q['x1'] + .16) for q in items if q['t'] == 'w' and q['z0'] - .13 < zz + h and zz < q['z1'] + .1]
        ends = .45 if s.get('edge') == 'quoins' and o < .07 else 0
        for a, b in cut(ends, w - ends, over):
            course(g, [(a, 0), (b, 0)], zz, c['trim'], o, h)
    if s.get('edge') == 'quoins':
        quoins(g, w, z + .2, top - .22, mix(c['trim'], 'stone', .2))
    elif s.get('edge') == 'strips':
        strips(g, w, z + .2, top - .24, c['trim'])


def ww(*xs, **o): return [W(x, **o) for x in xs]


G_, T_, L_, M_ = WO['green'], WO['teal'], WO['blue'], WO['white']
P3 = dict(w=1.5, pane='triple')
SPEC = {
    # ---- 6 m, 3 storeys
    'w6_f3_a': dict(style='timber', band=1, st=[[C(.62, 2.7), W(4.45)], [W(1.65), B(3.35, 5.55, .7), F(4.45)], ww(1.65, 4.45)]),
    'w6_f3_b': dict(style='timber', clad=1, trim='pale', wood='white', st=[[W(.95, .8), C(1.95, 4.05, .8, wood=M_, span=2), W(5.05, .8)], ww(.95, 5.05, w=.8), ww(.95, 3, 5.05, w=.8)]),
    'w6_f3_c': dict(style='stone', trim='stone', wood='dark', band=1, edge='quoins', st=[ww(1.25, 3, 4.75, w=.86, h=1.8, arch=1), [W(1.25, .86), B(2.1, 3.9, .6), F(3), W(4.75, .86)], ww(1.25, 3, 4.75, w=.86)]),
    'w6_f3_d': dict(style='plain', trim='sand', wood='oak', st=[[W(.85, .62), Y(1.55, 5.55, .7, [W(1.0), W(2.95)], [W(1.0), W(2.95)], span=2)], [W(.85, .62)], [W(1.2), W(3.4, **P3), W(5.0, .7)]]),
    'w6_f3_e': dict(style='plain', trim='pale', wood='white', sur='thin', pane='pair', st=[[W(1.4, **P3), B(3.0, 5.6, .8, solid=1), F(3.75), W(4.85, .8, 1.5, .65)], [W(1.4, **P3), B(3.0, 5.6, .8, solid=1), F(3.75), W(4.85, .8, 1.5, .65)], [W(1.4, **P3), W(4.3, **P3)]]),
    'w6_f3_f': dict(style='stone', trim='cream', wood='green', band=1, st=[ww(1.35, 3.0, 4.65, w=.76, h=1.62, head='hood'), ww(1.35, 4.65, w=.76, shut=G_) + [W(3, .76)], ww(1.35, 4.65, w=.76, shut=G_) + [W(3, .76)]]),
    # ---- 6 m, 4 storeys
    'w6_f4_a': dict(style='timber', band=1, wood='dark', st=[[C(1.7, 4.3, .92), W(.8, .72), W(5.2, .72)], ww(1.15, 3, 4.85), [W(1.15), B(1.95, 4.05, .7), F(3), W(4.85)], ww(1.15, 3, 4.85)]),
    'w6_f4_b': dict(style='timber', trim='sand', wood='teal', st=[[W(1.45), C(3.0, 5.4, .85, wood=T_, deck=1, span=2)], [W(1.45)], [W(1.45), F(4.2)], ww(1.45, 4.2)]),
    'w6_f4_c': dict(style='stone', trim='pale', wood='oak', band=1, edge='strips', head='ped', st=[[*ww(1.3, 4.7, w=.84, h=1.45), W(3, .84, 1.45, head='hood')], [*ww(1.3, 4.7, w=.84, h=1.45), B(2.0, 4.0, .65), F(3, head=None)], ww(1.3, 3, 4.7, w=.84, h=1.45), ww(1.3, 3, 4.7, w=.84, h=1.45, head=None)]),
    'w6_f4_d': dict(style='plain', trim='cream', wood='dark', band=1, st=[[Y(.6, 5.4, .55, [W(.95), W(2.4), W(3.85)], [W(.95), W(2.4), W(3.85)], [W(.95), W(2.4), W(3.85)], span=3, deck=1)], [], [], [W(1.2), F(3), W(4.8)]]),
    'w6_f4_e': dict(style='plain', trim='pale', wood='white', sur='thin', pane='pair', st=[[B(.45, 3.1, .8, solid=1), F(1.15), W(2.35, .8, 1.5, .65), W(4.6, **P3)]] * 3 + [[W(1.75, **P3), W(4.6, **P3)]]),
    'w6_f4_f': dict(style='stone', trim='sand', wood='blue', sills=1, st=[ww(1.05, 2.35, 3.65, 4.95, w=.74, arch=1), ww(1.05, 2.35, 3.65, 4.95, w=.74), [W(1.05, .74), B(1.75, 4.25, .6), F(2.35, .8), F(3.65, .8), W(4.95, .74)], ww(1.05, 2.35, 3.65, 4.95, w=.74)]),
    # ---- 8 m, 3 storeys
    'w8_f3_a': dict(style='timber', band=1, st=[[W(1.2), C(2.7, 5.3, .92, bays=3), W(6.8)], [W(1.2), B(2.7, 5.3, .65), F(4), W(6.8)], ww(1.2, 4, 6.8)]),
    'w8_f3_b': dict(style='timber', clad=1, trim='pale', wood='white', band=1, st=[[C(.75, 2.75, .8, wood=M_), W(4), C(5.25, 7.25, .8, wood=M_)], ww(1.75, 4, 6.25), [W(1.75), W(4, **P3), W(6.25)]]),
    'w8_f3_c': dict(style='stone', trim='stone', wood='dark', band=1, edge='quoins', st=[ww(1.3, 3.1, 4.9, 6.7, w=.88, h=1.8, arch=1), [W(1.3, .88), B(2.25, 5.75, .65), F(3.1), F(4.9), W(6.7, .88)], ww(1.3, 3.1, 4.9, 6.7, w=.88)]),
    'w8_f3_d': dict(style='plain', trim='cream', wood='oak', st=[[Y(.6, 4.2, .75, [W(1.0), W(2.6)], [W(1.8, **P3)], span=2), W(5.4), W(6.9)], ww(5.4, 6.9), ww(1.5, 3.3, 5.4, 6.9)]),
    'w8_f3_e': dict(style='plain', trim='sand', wood='white', sur='band', pane='pair', st=[[W(1.45, **P3), B(2.95, 5.05, .8), F(4, 1.1), W(6.55, **P3)], [W(1.45, **P3), B(2.95, 5.05, .8), F(4, 1.1), W(6.55, **P3)], [W(1.45, **P3), W(4), W(6.55, **P3)]]),
    'w8_f3_f': dict(style='stone', trim='pale', wood='teal', band=1, st=[[W(1.4, .78, shut=T_), W(4, 1.5, 1.62, pane='triple', head='hood'), W(6.6, .78, shut=T_)]] * 2 + [[W(1.4, .78), W(4, **P3), W(6.6, .78)]]),
    # ---- 8 m, 4 storeys
    'w8_f4_a': dict(style='timber', band=1, wood='dark', st=[[W(1.15), C(2.6, 5.0, .92, wood='wood_mid'), W(6.7)], [W(1.15), W(3.8), B(5.55, 7.6, .7), F(6.6)], ww(1.15, 3.8, 6.6), [W(1.15), W(3.8, **P3), W(6.6)]]),
    'w8_f4_b': dict(style='timber', trim='sand', wood='green', band=1, st=[[C(.7, 2.9, .85, wood=G_, span=2), W(4.15, .8), C(5.1, 7.3, .85, wood=G_, span=2)], [W(4.15, .8)], ww(1.8, 4.15, 6.2), ww(1.8, 4.15, 6.2)]),
    'w8_f4_c': dict(style='stone', trim='pale', wood='oak', band=1, edge='strips', st=[ww(1.35, 6.65, w=.86, h=1.45, head='ped') + ww(3.1, 4.9, w=.86, h=1.45, head='hood'), [W(1.35, .86), B(2.3, 5.7, .65), F(3.1), F(4.9), W(6.65, .86)], ww(1.35, 3.1, 4.9, 6.65, w=.86, h=1.6, head='hood'), ww(1.35, 3.1, 4.9, 6.65, w=.86, h=1.45)]),
    'w8_f4_d': dict(style='plain', trim='stone', wood='dark', st=[[W(1.15), Y(2.2, 7.4, .6, [W(.95), W(2.6), W(4.25)], [W(.95), W(2.6), W(4.25)], span=2, deck=1)], [W(1.15)], [W(1.15), F(3.3), F(6.3), W(4.8, **P3)], ww(1.15, 3.3, 4.8, 6.3)]),
    'w8_f4_e': dict(style='plain', trim='pale', wood='white', sur='thin', pane='pair', st=[[B(.45, 2.95, .8, solid=1), F(1.1), W(2.25, .8, 1.5, .65), W(4, .9), B(5.05, 7.55, .8, solid=1), W(5.75, .8, 1.5, .65), F(6.9)]] * 3 + [[W(1.7, **P3), W(4, .9), W(6.3, **P3)]]),
    'w8_f4_f': dict(style='stone', trim='cream', wood='red', sills=1, edge='quoins', st=[ww(1.3, 3.1, 4.9, 6.7, w=.84, head='key'), [W(1.3, .84, head='key'), C(2.6, 5.4, .8, wood=WO['red'], bays=3), W(6.7, .84, head='key')], ww(1.3, 3.1, 4.9, 6.7, w=.84), ww(1.3, 3.1, 4.9, 6.7, w=.84)]),
    # ---- 4 m
    'w4_f3_a': dict(style='timber', band=1, st=[[C(.95, 3.05)], ww(1.15, 2.85), ww(1.15, 2.85)]),
    'w4_f3_b': dict(style='plain', trim='sand', wood='white', sur='band', pane='pair', st=[[W(2, **P3)], [B(.7, 3.3, .75), F(1.45), W(2.65, .8, 1.45, .7)], [W(2, **P3)]]),
    'w4_f3_c': dict(style='stone', trim='stone', wood='dark', band=1, st=[ww(1.2, 2.8, w=.84, h=1.8, arch=1), [B(1.0, 3.0, .6), F(2, 1.1)], ww(1.2, 2.8, w=.84)]),
    'w4_f3_d': dict(style='timber', clad=1, trim='pale', wood='white', st=[[Y(.6, 3.4, .6, [W(.75, .78), W(2.05, .78)], [W(.75, .78), W(2.05, .78)], span=2)], [], ww(1.2, 2.8, w=.8)]),
    'w4_f4_a': dict(style='timber', band=1, wood='dark', st=[[C(.85, 3.15, .88, span=2, wood='wood_mid')], [], ww(1.15, 2.85), ww(1.15, 2.85)]),
    'w4_f4_b': dict(style='plain', trim='pale', wood='white', sur='thin', pane='pair', st=[[B(.6, 3.4, .8, solid=1), F(1.3), W(2.6, .85, 1.5, .65)]] * 3 + [[W(2, **P3)]]),
    'w4_f4_c': dict(style='stone', trim='cream', wood='green', band=1, st=[ww(1.2, 2.8, w=.76, h=1.6, head='hood'), ww(1.15, 2.85, w=.7, shut=G_), ww(1.15, 2.85, w=.7, shut=G_), ww(1.2, 2.8, w=.76, h=1.4)]),
    'w4_f4_d': dict(style='plain', trim='sand', wood='oak', st=[[W(1.2), W(2.8)], [Y(.6, 3.4, .55, [W(1.4, **P3)], [W(1.4, **P3)], span=2)], [], ww(1.2, 2.8)]),
    'w4_f2_a': dict(style='timber', band=1, st=[[C(.8, 2.6, .85), W(3.3, .6)], ww(1.15, 2.85)]),
    'w4_f2_b': dict(style='plain', trim='cream', wood='blue', st=[[B(.9, 3.1, .7), F(2, 1.1)], ww(1.2, 2.8)]),
    'w4_f2_c': dict(style='stone', trim='sand', wood='oak', band=1, st=[ww(1.1, 2.9, w=.68, shut=T_)] * 2),
    'w4_f2_d': dict(style='timber', clad=1, trim='pale', wood='white', st=[ww(1.2, 2.8, w=.84), [C(.9, 3.1, .75, wood=M_)]]),
    # ---- 2 storeys
    'w6_f2_a': dict(style='timber', band=1, wood='dark', st=[[W(1.2), C(2.7, 5.0, .92)], [W(1.2), W(3.85, **P3)]]),
    'w6_f2_b': dict(style='timber', clad=1, trim='pale', wood='white', st=[ww(1.1, 3, 4.9, w=.84), [W(1.1, .84), Y(1.75, 4.25, .55, W(1.25, **P3)), W(4.9, .84)]]),
    'w6_f2_c': dict(style='stone', trim='stone', wood='dark', band=1, edge='quoins', st=[[W(1.3, .84, arch=1), B(2.05, 3.95, .65), F(3), W(4.7, .84, arch=1)], ww(1.3, 3, 4.7, w=.84)]),
    'w6_f2_d': dict(style='plain', trim='sand', wood='green', st=[[W(1.6, .8, shut=G_), B(3.15, 5.55, .75), F(4.35)], [W(1.6, .8, shut=G_), W(4.35, .8, shut=G_)]]),
    'w8_f2_a': dict(style='timber', band=1, st=[[C(.7, 2.9, .9), W(4.2), C(5.1, 7.3, .9)], ww(1.8, 4.2, 6.2)]),
    'w8_f2_b': dict(style='plain', trim='cream', wood='oak', band=1, st=[[Y(1.5, 6.5, .6, [W(1.35), W(3.65)], deck=1)], [W(1.2), F(2.9), W(4.3, .8), F(5.7), W(7.0, .7)]]),
    'w8_f2_c': dict(style='stone', trim='pale', wood='oak', band=1, edge='strips', st=[ww(1.5, 6.5, w=.86, h=1.45, head='ped') + [W(4, 1.5, 1.45, pane='triple', head='hood')], [W(1.5, .86), B(2.3, 5.7, .65), F(3.1), F(4.9), W(6.5, .86)]]),
    'w8_f2_d': dict(style='timber', clad=1, trim='pale', wood='white', st=[ww(1.2, 2.9, 5.1, 6.8, w=.84), [W(1.2, .84), C(2.7, 5.3, .8, wood=M_, bays=3), W(6.8, .84)]]),
}
for _k, _s in SPEC.items():
    STYLES['P_up_' + _k] = _s['style']
    module('P_up_' + _k, 'up')(lambda g, wall, s=_s, w=int(_k[1]): front(g, w, s, wall))
