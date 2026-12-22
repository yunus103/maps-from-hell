"""From the ground up: P_gr_w{4,6,8}_{a..} ground floors of homes (front only), P_body_* the flanks and the back of a
building, P_side_* a plain facade to lay over a flank or back that a street sees. All go down to SKIRT.

DOORS: where the house doors of a P_gr stand (x) and how high their sill is, so the placer can choose the variant whose
door comes out at the high end of a sloping frontage."""
import math

from core import mix
from houses import DARK, GREY, JOIN, SHOP, D, at, cloud, loft, rect, seams, span, surround, tint
from houses import door as leaf
from houses import wall as plaster
from lib import DEPTH, FH, FLOORS, GF, SKIRT, WIDTHS, module
from uppers import TR, WO, W, casing, corbel, course, cut, pane, put, room, skin, slab, spandrels, sweep, window

DOORS = {}


# ---- parts --------------------------------------------------------------------------------------------------------------
def V(x0, x1, top=2.45, **o): return dict(t='v', x0=x0, x1=x1, top=top, o=o)     # garage: roller shutter or timber gate (o gate: colour)


def grille(g, x0, x1, z0, z1, y, kind):
    """Wrought iron before a window: flat, or the pot-bellied type."""
    if not g.detail:
        return
    a, b, H = x0 - .05, x1 + .05, z1 - z0
    n = max(3, round((b - a) / .19))
    if kind == 'flat':
        for i in range(n + 1):
            x = a + (b - a) * i / n
            g.tube([(x, y - .10, z0 - .05), (x, y - .10, z1 + .06)], .017, 3, col='iron')
        bars = [(.10, z) for z in (z0 + .04, z0 + H * .4, z1 - .1)]
    else:
        P = [(.085, z1 + .1), (.09, z0 + H * .5), (.20, z0 + H * .28), (.25, z0 + H * .08), (.07, z0 - .1)]
        for i in range(n + 1):
            x = a + (b - a) * i / n
            g.tube([(x, y - o, z) for o, z in P], .018, 3, col='iron')
        bars = [(.088, z1 - .1), (.09, z0 + H * .5), (.24, z0 + H * .12)]
    for o, z in bars:
        g.tube([(a - .07, y + .01, z), (a - .06, y - o - .02, z), (b + .06, y - o - .02, z), (b + .07, y + .01, z)], .018, 3, col='iron')


def stoop(g, q, col='step'):
    """Stone under a door sill, down to the skirt so that it also stands on a slope: a flush slab, or two steps of .17 m."""
    x0, x1, z = q['x0'] - .15, q['x1'] + .15, q['z0']
    rows = [(.34, z - .17), (.17, z - .02)] if q['o'].get('steps') else [(.12, z - .02)]
    for i, (out, top) in enumerate(rows):
        low = SKIRT if i == 0 else rows[i - 1][1]
        back = -rows[i + 1][0] + .01 if i + 1 < len(rows) else 0
        for a, b in zip([low, *([-.02] if low < -.02 < top - .1 and g.detail else [])], [*([-.02] if low < -.02 < top - .1 and g.detail else []), top]):
            g.box(x0, x1, -out, 0, a, b, 'stone', col, skip='btd', k=.88 if a == SKIRT else .96)
        g.face([(x0, -out, top), (x1, -out, top), (x1, back, top), (x0, back, top)], 'stone', col, nrm=(0, 0, 1), k=1.12)


def door(g, q, c):
    o = q['o']
    x0, x1, z1 = q['x0'], q['x1'], q['z1']
    if g.detail:
        leaf(g, dict(q, o={k: v for k, v in o.items() if k != 'hood'}), c)
    else:
        g.face(rect(x0 - .13, x1 + .13, q['z0'], z1 + .17, -.03), 'plain', c['trim'], k=.97)
        g.face(rect(x0, x1, q['z0'], z1, -.06), f"door{o.get('door', 0)}", SHOP.get(o.get('col'), 'wood_mid'), uv=[(0, 0), (1, 0), (1, 1), (0, 1)], k=.75)
    stoop(g, q)
    if o.get('hood'):
        z = z1 + .24
        if g.detail:
            sweep(g, [(x0 - .28, 0), (x1 + .28, 0)], [(0, z), (.28, z), (.34, z + .08), (.34, z + .14), (0, z + .24)], c['trim'])
            for x in (x0 - .2, x1 + .06):
                corbel(g, x, 0, .24, z, .38, .14, c['trim'])
        else:
            g.box(x0 - .28, x1 + .28, -.34, 0, z, z + .16, 'plain', c['trim'], skip='b')
    if o.get('no') and g.detail:         # house number, bell
        x = x1 + .30 if o['no'] > 0 else x0 - .52
        slab(g, x, x + .22, -.03, 0, q['z0'] + 1.72, q['z0'] + 1.88, 'blue')
        g.face(rect(x + .05, x + .17, q['z0'] + 1.76, q['z0'] + 1.84, -.045), 'plain', 'white')


def garage(g, q, c):
    x0, x1, z1, col = q['x0'], q['x1'], q['top'], q['o'].get('gate')
    steel = mix('pipe', 'iron', .25)
    if not g.detail:
        g.face(rect(x0 - .13, x1 + .13, SKIRT, z1 + .13, -.03), 'plain', c['trim'], k=.95)
        g.face(rect(x0, x1, SKIRT, z1, -.06), JOIN if col else 'shutter', col or steel, k=.72 if col else .8)
        return
    if col:
        surround(g, x0, x1, SKIRT, z1, 0, c['trim'], w=.13, d=.22)
        n, xm = 2, (x0 + x1) / 2
        for a, b in ((x0, xm), (xm, x1)):
            for i in range(3):          # planks
                p, r = a + (b - a) * i / 3, a + (b - a) * (i + 1) / 3
                g.face(rect(p + .012, r - .012, 0, z1, .15), JOIN, col, k=[.92, .92, .78, .78])
            for z in (.35, 1.25, z1 - .35):
                slab(g, a + .03, b - .03, .115, .15, z - .08, z + .08, col, 1.08)
        g.face(rect(x0, x1, 0, z1, .17), JOIN, col, k=.35)
        g.tube([(xm + .1, .1, .95), (xm + .1, .1, 1.2)], .02, 4, col='iron')
    else:
        casing(g, x0, x1, SKIRT, z1, 0, c['trim'], .13, .05, .2)
        n = round(z1 / .16)
        h = z1 / n
        for i in range(n):
            va, vb = span(h * i, h * i + h, 2.0)
            for (ya, za), (yb, zb), k in (((.15, 0), (.12, h * .5), .74), ((.12, h * .5), (.15, h), 1.12)):
                g.face([(x0, ya, h * i + za), (x1, ya, h * i + za), (x1, yb, h * i + zb), (x0, yb, h * i + zb)], 'plain', steel, k=k)
        slab(g, x0 - .06, x1 + .06, -.26, 0, z1 - .02, z1 + .28, mix('iron', 'rose', .22), skip='b')
    g.box(x0, x1, .02, .2, SKIRT, .0, 'stone', 'step', skip='bdlr', k=.95)


def plinth(g, w, h, col, gaps, o=.045, cell='plaster'):
    """Painted base from the skirt up, broken at doors."""
    for a, b in cut(0, w, gaps):
        for p, q in zip(seams(a, b, 2, 2 if g.detail else None), seams(a, b, 2, 2 if g.detail else None)[1:]):
            for z0, z1, k in ((SKIRT, -.4, (.80, .84)), (-.4, h, (.86, 1.0))) if g.detail else ((SKIRT, h, (.9, .9)),):
                g.face(rect(p, q, z0, z1, -o), cell, col, k=[k[0], k[0], k[1], k[1]])
        g.face([(a, -o, h), (b, -o, h), (b, 0, h + .04), (a, 0, h + .04)], cell, col, k=1.1)
        if g.detail:
            for x, s in ((a, -1), (b, 1)):
                if .01 < x < w - .01:
                    g.face([(x, -o, SKIRT), (x, 0, SKIRT), (x, 0, h + .04), (x, -o, h)], cell, col, nrm=(s, 0, 0), k=.9)


def ashlar(g, w, z0, z1, col, holes):
    """Painted joints of a dressed stone wall, round the openings (x0, x1, z0, z1)."""
    if not g.detail:
        return
    n = round((z1 - z0) / .44)
    h, L, y, t, ink = (z1 - z0) / n, .98, -.03, .016, dict(cell='plain', col=col, k=.66)
    for i in range(n + 1):
        z = z0 + h * i
        for p, q in cut(0, w, [(a - .08, b + .08) for a, b, c, d in holes if c - .1 < z < d + .08]):
            g.face(rect(p, q, z - t, z + t, y), **ink)
        for j in range(round(w / L) + 1 if i < n else 0):
            x = L * (j + (.5 if i % 2 else 1))
            if .3 < x < w - .3 and not any(a - .2 < x < b + .2 and c - .2 < z + h and z < d + .15 for a, b, c, d in holes):
                g.face(rect(x - t, x + t, z + t, z + h - t, y), **ink)


# ---- ground floors ------------------------------------------------------------------------------------------------------
def ground(g, w, s, wall):
    c = dict(col=wall, trim=TR[s.get('trim', 'cream')], wood=WO[s.get('wood', 'oak')], **{k: s[k] for k in ('sur', 'pane', 'head') if k in s})
    h = s.get('plinth', .45)
    items = []
    for it in s['items']:
        if it['t'] == 'w':
            items += put([it], 0, 0, 0, 9)
        elif it['t'] == 'd':
            items.append(dict(it, y=0, x0=it['x'] - it['w'] / 2, x1=it['x'] + it['w'] / 2, z0=it['z'], z1=it['z'] + it['h']))
        else:
            items.append(dict(it, y=0, z0=SKIRT, z1=it['top']))
    holes = [(q['x0'], q['x1'], q['z0'] - (.3 if q['t'] == 'd' else 0), q['z1']) for q in items]
    base = wall if not s.get('stone') else mix(wall, 'stone', .55)
    skin(g, 0, w, h, GF, 0, dict(c, col=base), holes, [(0, w, GF, .08)])
    gaps = [(q['x0'] - .14, q['x1'] + .14) for q in items if q['t'] in 'dv']
    plinth(g, w, h, mix(base, DARK, .38), gaps)
    if s.get('stone'):
        ashlar(g, w, h + .3, GF - .5, base, [(q['x0'], q['x1'], q['z0'], q['z1'] + (.25 if q['o'].get('hood') or q['o'].get('head') else 0)) for q in items])
    for q in items:
        if q['t'] == 'w':
            window(g, q, c)
            if q['o'].get('grille'):
                grille(g, q['x0'], q['x1'], q['z0'], q['z1'], 0, q['o']['grille'])
            if q['o'].get('arch') and g.detail:
                spandrels(g, q, base)
        elif q['t'] == 'd':
            door(g, q, c)
        else:
            garage(g, q, c)
    if s.get('cornice'):
        course(g, [(0, 0), (w, 0)], GF - .26, c['trim'], .07, .18)


def gw(*xs, **o): return [W(x, **dict(dict(w=.9, h=1.45, sill=1.02), **o)) for x in xs]


N, FL, BU = dict(no=1), dict(grille='flat'), dict(grille='bulge')
GSPEC = {
    'w4_a': dict(items=[D(1.1, .1, door=1, no=1), *gw(2.85, **BU)]),
    'w4_b': dict(trim='sand', wood='white', items=[*gw(1.15, **FL), D(2.95, .1, door=3, col='teal', hood=1, no=-1)]),
    'w4_c': dict(trim='pale', wood='white', items=[V(.45, 2.35), D(3.2, .1, .85, door=0, col='green')]),
    'w4_d': dict(trim='cream', items=[D(2.0, .32, 1.1, 2.3, door=2, steps=1, hood=1), *gw(.68, 3.32, w=.6, **FL)]),
    'w4_e': dict(trim='stone', wood='dark', stone=1, cornice=1, items=[D(1.15, .1, door=2, col='wood_warm'), *gw(2.85, arch=1)]),
    'w4_f': dict(trim='sand', wood='green', plinth=.7, items=[*gw(1.3, w=1.5, pane='triple', **FL), D(3.1, .32, .95, 2.2, door=3, col='green', steps=1)]),
    'w6_a': dict(items=[D(1.2, .1, door=1, no=1, hood=1), *gw(3.05, **BU), *gw(4.75, **BU)]),
    'w6_b': dict(trim='sand', wood='white', items=[*gw(1.1, 4.9, **FL), D(3, .1, 1.3, 2.4, door=2, tr=1, col='blue', no=1)]),
    'w6_c': dict(trim='cream', wood='green', plinth=.6, items=[*gw(1.15, 2.85, **BU), D(4.75, .32, door=3, col='green', steps=1, hood=1, no=-1)]),
    'w6_d': dict(trim='pale', wood='white', items=[V(.5, 3.1), D(4.0, .1, .95, door=0, col='teal'), *gw(5.25, w=.62)]),
    'w6_e': dict(trim='stone', wood='dark', stone=1, cornice=1, items=[*gw(1.25, 4.75, w=1.0, h=1.6, arch=1), D(3, .32, 1.35, 2.35, door=2, steps=1, col='wood_warm', hood=1)]),
    'w6_f': dict(trim='sand', wood='dark', plinth=.5, items=[V(3.2, 5.5, 2.5, gate=WO['green']), D(1.0, .1, .95, door=3), *gw(2.25, w=.62, **FL)]),
    'w8_a': dict(items=[D(1.2, .1, door=1, no=1, hood=1), *gw(3.1, 4.9, **BU), *gw(6.7)]),
    'w8_b': dict(trim='sand', wood='white', items=[*gw(1.2, 2.8, **FL), D(4.6, .1, 1.3, 2.4, door=2, tr=1, col='red', no=1), *gw(6.6, w=1.5, pane='triple', **FL)]),
    'w8_c': dict(trim='cream', wood='teal', plinth=.6, items=[*gw(1.2), *gw(3.0, 4.8, **BU), D(6.65, .32, door=3, col='teal', steps=1, hood=1)]),
    'w8_d': dict(trim='pale', wood='white', items=[V(.5, 3.2), *gw(4.2, w=.7, **FL), D(5.4, .1, .95, door=0, col='blue'), *gw(6.85, **FL)]),
    'w8_e': dict(trim='stone', wood='dark', stone=1, cornice=1, items=[*gw(1.2, 2.65, 5.35, 6.8, w=.86, h=1.6, arch=1), D(4, .32, 1.35, 2.35, door=2, steps=1, col='wood_warm', hood=1)]),
    'w8_f': dict(trim='sand', wood='dark', plinth=.5, items=[V(4.9, 7.5, 2.5, gate=WO['teal']), *gw(1.1, **FL), D(2.6, .1, 1.0, door=3), *gw(3.95, w=.62, **FL)]),
}
for _k, _s in GSPEC.items():
    DOORS['P_gr_' + _k] = [(it['x'], it['z']) for it in _s['items'] if it['t'] == 'd']
    module('P_gr_' + _k, 'ground')(lambda g, wall, s=_s, w=int(_k[1]): ground(g, w, s, wall))


# ---- the rest of a building ---------------------------------------------------------------------------------------------
def flank(col): return mix(col, GREY, .42)


OWN = .5        # the stretch of a flank next to the street carries the front's paint


def body(g, wall, w, top, sides='lr', back=1):
    """Flanks and back. A strip behind the front's edges keeps their joint shut."""
    for e, x, t in (('l', 0, -1), ('r', w, 1)):
        if e not in sides:
            continue
        with at(g, x, 0, 0, t * math.pi / 2):
            for a, b, col in ((0, OWN, wall), (OWN, DEPTH, flank(wall))):
                i0 = len(g.v)
                plaster(g, *sorted((t * a, t * b)), SKIRT, top, 0, col, occ=[(-DEPTH, DEPTH, top, .1)], step=2.4)
                if g.detail:        # weather: broad patches of older and fresher paint
                    tint(g, i0, lambda x, _, z: (1 + cloud(x / 2.6 + w, z / 2.2) * .10,) * 3)
        g.face(rect(*sorted((x, x - t * .06)), SKIRT, top, .03), 'plaster', wall, k=.9)
    if back:
        with at(g, w, DEPTH, 0, math.pi):
            plaster(g, 0, w, SKIRT, top, 0, mix(wall, GREY, .3), step=3)


for _w in WIDTHS:
    for _f in FLOORS:
        module(f'P_body_w{_w}_f{_f}', 'body')(lambda g, wall, w=_w, f=_f: body(g, wall, w, GF + f * FH))


def light(g, x, w, z, h, c, blind=False):
    """Plain window of side walls and roof storeys: painted flat, the wall runs on behind it."""
    y, s = -.03, .09
    x0, x1, z1 = x - w / 2, x + w / 2, z + h
    cell = room(g, x, z)
    if g.detail:
        def L(o, yy): return rect(x0 - o, x1 + o, z - o, z1 + o, yy)
        loft(g, [L(s, y), L(s, y - .032), L(0, y - .032)], c['trim'], ['e', 1])
        slab(g, x0 - s - .04, x1 + s + .04, -.08, y, z - s - .06, z - s + .03, c['trim'], skip='blrd')
        if blind:
            g.face(rect(x0, x1, z, z1, y - .017), 'plaster', mix(c['col'], GREY, .35), k=.85)
            return
        loft(g, [L(0, y - .032), L(-.06, y - .032)], c['wood'], [1], JOIN)
        pane(g, x0 + .04, x1 - .04, z + .04, z1 - .04, y - .016, cell)
        zm = (z + z1) / 2
        g.face(rect(x0 + .05, x1 - .05, zm - .03, zm + .03, y - .032), JOIN, c['wood'])
        return
    g.face(rect(x0 - s, x1 + s, z - s - .05, z1 + s, y - .03), 'plain', c['trim'], k=.97)
    if blind:
        g.face(rect(x0, x1, z, z1, y - .06), 'plaster', mix(c['col'], GREY, .35), k=.85)
    else:
        pane(g, x0 + .03, x1 - .03, z + .03, z1 - .03, y - .06, cell, col=mix((.64, .64, .64), c['wood'], .3))


SIDE = {  # x and width of the window columns, blind ones
    (4, 'a'): [(2.0, .85)], (4, 'b'): [(1.2, .6), (2.9, .85)],
    (6, 'a'): [(1.5, .85), (4.4, .85)], (6, 'b'): [(3.6, .85)],
    (8, 'a'): [(1.6, .85), (4.0, .6), (6.4, .85)], (8, 'b'): [(2.2, .85), (5.8, .85)],
}


def side(g, wall, w, f, v):
    """A wall of its own 30 mm before the flank; nothing stands out more than 80 mm (90 in the far version)."""
    c = dict(col=mix(wall, GREY, .12), trim=TR['sand' if v == 'a' else 'pale'], wood=WO['oak' if v == 'a' else 'white'])
    top, y = GF + f * FH, -.03
    base = mix(c['col'], DARK, .36)
    wins = []
    for i in range(f + 1):
        for j, (x, ww) in enumerate(SIDE[w, v]):
            if j == 1 and (i == 0 or w == 8 and v == 'a' and i % 2 == 0):
                continue
            z, h = (GF + (i - 1) * FH + (.8 if ww > .7 else 1.0), 1.6 if ww > .7 else 1.1) if i else (1.5, .8)
            wins.append((x, ww, z, h, (i * 5 + j * 3 + f + w + (v == 'b')) % 7 == 3))
    plaster(g, 0, w, .5, top, y, c['col'], occ=[(0, w, top, .12)], step=3.2)
    plinth(g, w, .5, base, [], .06)
    for x, s in ((0, -1), (w, 1)):
        g.face([(x, y, SKIRT), (x, 0, SKIRT), (x, 0, top), (x, y, top)], 'plaster', c['col'], nrm=(s, 0, 0))
    g.face([(0, y, top), (w, y, top), (w, 0, top), (0, 0, top)], 'plaster', c['col'], nrm=(0, 0, 1))
    for q in wins:
        light(g, *q[:4], c, q[4])
    if v == 'b':
        for i in range(1, f + 1):
            zz = GF + (i - 1) * FH - .08
            course(g, [(0, y), (w, y)], zz, c['trim'], .045, .16)


for _w in WIDTHS:
    for _f in FLOORS:
        for _v in 'ab':
            module(f'P_side_w{_w}_f{_f}_{_v}', 'body')(lambda g, wall, w=_w, f=_f, v=_v: side(g, wall, w, f, v))
