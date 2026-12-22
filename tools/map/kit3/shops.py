"""Shops: P_sh_w{4,6,8}_<trade>_{a,b} whole ground floors, P_win_<trade>_w{2,3,4} flat windows for modern arcades,
P_fa_<name> name boards and P_bl_<trade> hanging signs. Pictures come from the shops' own atlas (shop_art.py).

A shop is a timber front (`front`) round a shallow lit room: the painted interior on its back wall, real goods of the trade
standing before it (SHOW) and more on the pavement (STREET). There is no glass: the frames are open.

TRADE_OF: which trade a name board belongs to. SOCKETS: where board and blade go on each shop, and the stretch of pavement
its goods take up."""
import math

import houses as H
import props as P
import shop_art
from core import CELLS, COL, mix, srgb
from houses import DARK, JOIN, D, at, box, panel, rect, sash, sweep
from lib import GF, SKIRT, module

CELLS.update(shop_art.layout())
UP, OUT = (0, 0, 1), (0, -1, 0)
FLOOR, HEAD = .04, 2.68           # floor of the shop; underside of the frieze that carries the name board
BOARD_Z, FRIEZE = 3.025, 3.40
FOOT = -.40                       # legs of street furniture end here, below the lowest pavement
SW = [srgb(c) for c in shop_art.SWATCH]


# ---- small tools ----------------------------------------------------------------------------------------------------------
def pic(g, pts, cell, u=(0, 1), v=(0, 1), k=1.0):
    """Part of a painted cell on a quad given as bottom left, bottom right, top right, top left."""
    g.face(pts, cell, uv=[(u[0], v[0]), (u[1], v[0]), (u[1], v[1]), (u[0], v[1])], mat='shop', k=k)


def round_pic(g, c, r, cell, at_, ur, n=10, k=1.0):
    """Disc facing the street with the round thing painted at at_ = (u, v) of a cell, ur its radius there."""
    a = [2 * math.pi * i / n for i in range(n)]
    g.face([(c[0] + r * math.cos(t), c[1], c[2] + r * math.sin(t)) for t in a], cell, uv=[(at_[0] + ur * math.cos(t), at_[1] + ur * math.sin(t)) for t in a], mat='shop', k=k)


def lit(g, i0, j0):
    """Move what was drawn since vertex i0, triangle j0 from the common atlas to the shop's swatches, so it glows at night."""
    faces = {}
    for j in range(j0, len(g.t)):
        if g.m[j] == 'a':
            faces.setdefault(g.t[j][0], set()).update(g.t[j])
            g.m[j] = 'shop'
    for vs in faces.values():
        c = [max(sum(g.c[i][q] for i in vs) / len(vs), 1e-4) ** .66 for q in range(3)]     # as gen.lift() would show it
        best = min(range(len(SW)), key=lambda s: sum(abs(min(c[q] / SW[s][q], 1) * SW[s][q] - c[q]) + .12 * (1 - min(c[q] / SW[s][q], 1)) for q in range(3)))
        x, y, w, h, _ = CELLS[f'sw{best}']
        for i in vs:
            g.uv[i] = ((x + w / 2) / 16, 1 - (y + h / 2) / 16)
            g.c[i] = tuple(min(max(g.c[i][q], 0) ** .66 / SW[best][q], 1) for q in range(3))


def bx(g, x, y, z, w, d, h, col, k=1.0, skip='bd', ch=0.0):
    """Box standing on z, centred at x, y."""
    if g.detail:
        g.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + h, 'plain', col, skip=skip, k=k, ch=ch)


def turn(g, x, y, z, prof, col, n=7, k=1.0):
    if g.detail:
        g.lathe(x, y, z, prof, n, 'plain', col, k=k)


def ball(g, x, y, z, r, col, n=6, m=4):
    if g.detail:
        P.blob(g, (x, y, z), r, col, n, m)


def rod(g, a, b, r=.015, col='iron', n=4):
    if g.detail:
        g.tube([a, b], r, n, 'plain', col)


spread = 1.0                      # wider gaps between goods where a front would go over its triangle budget


def along(a, b, step):
    n = max(1, round((b - a) / step / spread))
    return [a + (b - a) * (i + .5) / n for i in range(n)]


def pick(cols, i): return cols[i % len(cols)]


# ---- goods ----------------------------------------------------------------------------------------------------------------
BRIGHT = (0xC9372F, 0xF3C94E, 0x3E8B4F, 0x4676B4, 0xEE9A3C, 0xE8D3A8)
CREAMS = (0xF6EEDD, 0xF2B9B4, 0x74452C, 0xF3C94E)


def jar(g, x, y, z, col, r=.065, h=.18, lid=0xE8D3A8):
    turn(g, x, y, z, [(r, 0), (r, h * .85), (r * .75, h)], col, 6)
    turn(g, x, y, z + h, [(r * .85, 0), (r * .85, .035), (0, .04)], lid, 6)


def bottle(g, x, y, z, col, h=.26):
    turn(g, x, y, z, [(.036, 0), (.036, h * .55), (.015, h * .8), (.013, h)], col, 5)


def tin(g, x, y, z, col, r=.07, h=.15):
    turn(g, x, y, z, [(r, 0), (r, h)], col, 7)
    turn(g, x, y, z + h, [(r, 0), (0, .004)], 0xD8DCE0, 7)


def bread(g, x, y, z, l=.3, yaw=.3):
    if g.detail:
        with at(g, x, y, z, yaw):
            P.blob(g, (0, 0, .045), (.068, l / 2, .06), 0xD08C45, 6, 3, k=lambda h: .72 + .45 * max(0, h))


def cake(g, x, y, z, col, top, r=.13):
    turn(g, x, y, z, [(.07, 0), (.025, .06), (r + .03, .125)], 0xF6EEDD, 6)
    turn(g, x, y, z + .137, [(r + .03, -.012), (r, 0), (r, .11)], col, 7)
    turn(g, x, y, z + .247, [(r + .014, -.03), (r + .005, .01), (0, .02)], top, 7)
    ball(g, x, y, z + .29, .03, 0xC9372F, 5, 3)


def cloth_roll(g, x, y, z, col, l=.5, r=.06):
    if g.detail:
        g.tube([(x, y - l / 2, z + r), (x, y + l / 2, z + r)], r, 7, 'plain', col)
        P.disc(g, (x, y - l / 2, z + r), OUT, r, 7, col, k=.72)


def shoe(g, x, y, z, col, s=1.0, yaw=0.0):
    if not g.detail:
        return
    p = [(-.13, 0), (.14, 0), (.15, .035), (.05, .07), (-.01, .12), (-.12, .125), (-.14, .05)]
    with at(g, x, y, z, yaw):
        for q in (-1, 1):
            g.face([(a * s, q * .045 * s, b * s) for a, b in p], 'plain', col, nrm=(0, q, 0))
        for (a, b), (c, d) in zip(p[1:], p[2:] + p[:1]):
            g.face([(a * s, -.045 * s, b * s), (a * s, .045 * s, b * s), (c * s, .045 * s, d * s), (c * s, -.045 * s, d * s)], 'plain', col if b < .11 else DARK, nrm=(b - d or .01, 0, c - a or .01) if a < c else (d - b, 0, a - c + .02), k=1.12)


def book_pile(g, x, y, z, n, i0=0):
    for i in range(n):
        bx(g, x + .012 * ((i * 7) % 3 - 1), y, z + i * .045, .24, .17, .042, pick((0xA8322E, 0x31406F, 0xD39B62, 0x3E6B4F, 0xE8D3A8, 0x6B559E), i + i0))


def sack(g, x, y, z, fill, r=.17, h=.3, cone=.16, bag=0xD9B98A):
    turn(g, x, y, z, [(r * .92, 0), (r * 1.1, h * .5), (r * 1.02, h)], bag, 7)
    turn(g, x, y, z + h - .03, [(r * .98, .02), (r * .5, cone * .62), (0, cone)], fill, 7)


def bouquet(g, x, y, z, i, r=.15, h=.24):
    """Bucket of cut flowers: a dome of painted blooms."""
    turn(g, x, y, z, [(r * .68, 0), (r * .92, h)], pick((0x9BA3AB, 0x4FAFA2, 0xE8D3A8, 0x86BDD8), i), 6)
    if not g.detail:
        return
    u0, n = (i % 5) * .2 + .02, 6
    rings = [(r * .8, h - .01), (r * 1.4, h + .13), (0, h + .30)]
    for a, ((r0, z0), (r1, z1)) in enumerate(zip(rings, rings[1:])):
        for s in range(n):
            t0, t1 = 2 * math.pi * s / n, 2 * math.pi * (s + 1) / n
            p = [(x + q * math.cos(t), y + q * math.sin(t), z + e) for q, t, e in ((r0, t0, z0), (r0, t1, z0), (r1, t1, z1), (r1, t0, z1))]
            uv = [(u0 + .16 * (s % 2), .1 + .4 * a), (u0 + .16 * (1 - s % 2), .1 + .4 * a), (u0 + .16 * (1 - s % 2), .5 + .4 * a), (u0 + .16 * (s % 2), .5 + .4 * a)]
            m = 3 if r1 == 0 else 4
            g.face(p[:m], 'dp_cicekci', uv=uv[:m], mat='shop', k=(.8, 1.0)[a], nrm=(math.cos((t0 + t1) / 2), math.sin((t0 + t1) / 2), .3 * a))


def teddy(g, x, y, z, col, s=1.0):
    for dx, dy, dz, r in ((0, 0, .12, (.10, .085, .115)), (0, -.01, .275, .078), (-.06, 0, .345, .028), (.06, 0, .345, .028), (-.075, -.07, .035, .042), (.075, -.07, .035, .042)):
        ball(g, x + dx * s, y + dy * s, z + dz * s, tuple(q * s for q in r) if isinstance(r, tuple) else r * s, col, 6 if .1 < dz < .3 else 5, 4 if .1 < dz < .3 else 3)
    ball(g, x, y - .075 * s, z + .262 * s, .032 * s, 0xF6EEDD, 5, 3)


def blocks(g, x, y, z, s=.11):
    for i, (dx, dz) in enumerate(((-1, 0), (0, 0), (1, 0), (-.5, 1), (.5, 1), (0, 2))):
        bx(g, x + dx * (s + .008), y, z + dz * s, s, s, s, pick(BRIGHT, i))


def telly(g, x, y, z, w, i=0):
    h = w * .56
    bx(g, x, y, z, w * .3, .14, .05, 0x2A2A33)
    bx(g, x, y, z + .05, w, .06, h, 0x2A2A33)
    if g.detail:
        u0, v0, du, dv = ((.045, .075, .42, .21), (.535, .075, .42, .21))[i % 2]
        pic(g, rect(x - w / 2 + .025, x + w / 2 - .025, z + .075, z + .025 + h, y - .046), 'in_elektronik', (u0, u0 + du), (1 - v0 - dv, 1 - v0))


def clock(g, x, y, z, r, i=0):
    if g.detail:
        at_, ur = (((.13, .86), .078), ((.56, .83), .092), ((.33, .65), .086), ((.76, .62), .088))[i % 4]
        with at(g, x, y, z):
            for s in range(10):
                a, b = 2 * math.pi * s / 10, 2 * math.pi * (s + 1) / 10
                g.face([(r * math.cos(a), 0, r * math.sin(a)), (r * math.cos(a), .05, r * math.sin(a)), (r * math.cos(b), .05, r * math.sin(b)), (r * math.cos(b), 0, r * math.sin(b))],
                       'plain', 'mustard', nrm=(math.cos((a + b) / 2), 0, math.sin((a + b) / 2)))
        round_pic(g, (x, y, z), r, 'in_saatci', at_, ur)


def record(g, x, y, z, r, i=0):
    if g.detail:
        round_pic(g, (x, y, z), r, 'in_plakci', ((.14, .85), (.40, .87), (.66, .84), (.89, .87))[i % 4], .101, 12)


def vase(g, x, y, z, col, h=.36):
    turn(g, x, y, z, [(h * .16, 0), (h * .30, h * .35), (h * .26, h * .55), (h * .10, h * .8), (h * .16, h)], col, 7)


def gramophone(g, x, y, z):
    bx(g, x, y, z, .3, .26, .13, 0x74452C, ch=.012)
    turn(g, x, y, z + .13, [(.12, 0), (.12, .02), (0, .022)], 0x2A2A33, 9)
    if g.detail:
        rod(g, (x + .1, y + .08, z + .13), (x + .1, y + .08, z + .36), .014, 'mustard')
        gold, n = 0xD99A3E, 8
        c0, c1 = (x + .09, y + .05, z + .36), (x - .06, y - .16, z + .5)
        for s in range(n):
            a, b = 2 * math.pi * s / n, 2 * math.pi * (s + 1) / n
            q = lambda c, r, t: (c[0] + r * math.cos(t), c[1] + r * .25 * math.cos(t), c[2] + r * math.sin(t))
            m = (math.cos((a + b) / 2), 0, math.sin((a + b) / 2))
            g.face([q(c0, .02, a), q(c0, .02, b), q(c1, .19, b), q(c1, .19, a)], 'plain', gold, nrm=(m[0], .5, m[2]), k=.85)
            g.face([q(c1, .19, a), q(c1, .19, b), q((x + .05, y - .02, z + .4), .03, b), q((x + .05, y - .02, z + .4), .03, a)], 'plain', gold, nrm=(-m[0], -.8, -m[2]), k=1.05 if m[2] < 0 else .8)


def form(g, x, y, z, col, kind='dress', stand=.55, skin=0xE8D3A8):
    """Shop-window mannequin without head: dress, suit or bare tailor's form."""
    turn(g, x, y, z, [(.13, 0), (.13, .02), (.02, .035), (.02, stand)], 0x74452C, 7)
    z += stand
    prof = {'dress': [(.25, -.35), (.17, .05), (.105, .24), (.15, .46), (.125, .57), (.045, .62)], 'suit': [(.165, -.12), (.155, .1), (.13, .24), (.18, .5), (.14, .58), (.05, .62)],
            'form': [(.13, -.02), (.15, .1), (.105, .24), (.15, .46), (.125, .57), (.045, .62)]}[kind]
    turn(g, x, y, z, prof, col, 7)
    turn(g, x, y, z + .62, [(.045, 0), (.042, .08), (0, .1)], skin, 5)
    if kind == 'suit' and g.detail:
        g.face([(x - .05, y - .17, z + .58), (x, y - .185, z + .3), (x + .05, y - .17, z + .58)], 'plain', 'offwhite', nrm=OUT)
        g.face([(x - .018, y - .19, z + .56), (x, y - .205, z + .32), (x + .018, y - .19, z + .56)], 'plain', 'red', nrm=OUT)


def garment(g, x, y, z, col, long=.62, w=.40):
    """Hangs with its shoulders at z, seen from the front."""
    if g.detail:
        o = [(-.05, 0), (-w * .32, -.03), (-w * .5, -long * .55), (-w * .36, -long * .58), (-w * .332, -long * .3), (-w * .36, -long)]
        L = [(x + a, y, z + b) for a, b in o]
        R = [(2 * x - a, b, c) for a, b, c in L]
        g.face([L[1], L[4], L[5], R[5], R[4], R[1], R[0], L[0]], 'plain', col, nrm=OUT)
        g.face([L[1], L[2], L[3], L[4]], 'plain', col, nrm=OUT, k=.86)
        g.face([R[1], R[2], R[3], R[4]], 'plain', col, nrm=OUT, k=.86)
        rod(g, (x, y, z), (x, y, z + .07), .013)


def meat(g, x, y, z, l=.6):
    if g.detail:
        rod(g, (x, y, z), (x, y, z - .08), .013, 'pipe')
        g.lathe(x, y, z - .08 - l, [(0, 0), (.09, .07), (.115, l * .3), (.075, l * .72), (.03, l)], 7, 'plain', 0xC9372F)
        for t in (-2.1, -1.1):
            g.face([(x + .118 * math.cos(t) - .012, y + .118 * math.sin(t), z - .08 - l * .74), (x + .118 * math.cos(t) + .02, y + .118 * math.sin(t), z - .08 - l * .74), (x + .055 * math.cos(t) + .008, y + .085 * math.sin(t), z - .08 - l * .22), (x + .055 * math.cos(t) - .008, y + .085 * math.sin(t), z - .08 - l * .22)], 'plain', 0xF6DCCB, nrm=OUT)


def tulip(g, x, y, z):
    """Glass of tea on its saucer."""
    turn(g, x, y, z, [(.06, .012), (.03, .013), (.036, .035), (.024, .075), (.037, .13), (0, .125)], 0xB5421E, 5)


def fish(g, x, y, z, col=0x9FB9CC, l=.34, yaw=0.0):
    if g.detail:
        with at(g, x, y, z, yaw):
            P.blob(g, (0, 0, 0), (l * .4, .045, .06), col, 6, 4)
            g.face([(l * .36, 0, 0), (l * .56, 0, -.055), (l * .56, 0, .06)], 'plain', col, nrm=OUT, k=.85)


def pan(g, x, y, z, col, food, r=.15, h=.17):
    turn(g, x, y, z, [(r * .92, 0), (r, h * .2), (r * 1.03, h), (r * .95, h - .015)], col, 7)
    turn(g, x, y, z + h - .03, [(r * .96, 0), (0, .02)], food, 7)
    for s in (-1, 1):
        bx(g, x + s * (r + .02), y, z + h * .62, .05, .06, .03, col, .8, skip='')


def samovar(g, x, y, z, s=1.0):
    gold = 0xD99A3E
    turn(g, x, y, z, [(q * s, h * s) for q, h in ((.13, 0), (.13, .04), (.05, .09), (.05, .13), (.17, .25), (.18, .45), (.11, .56), (.06, .62))], gold, 8)
    turn(g, x, y, z + .62 * s, [(.09 * s, 0), (.11 * s, .07 * s), (0, .16 * s)], 0xF6EEDD, 7)
    for q in (-1, 1):
        bx(g, x + q * .2 * s, y, z + .36 * s, .05 * s, .04, .1 * s, gold, .75, skip='')
    bx(g, x, y - .2 * s, z + .2 * s, .035, .1, .035, gold, .8, skip='')


def spit(g, x, y, z, h=.95, r=.2):
    """Doner on its spit in front of the grill."""
    bx(g, x, y + r + .08, z, r * 2.7, .04, h + .12, 'pipe', skip='bd')
    if g.detail:
        for i in range(4):
            g.face(rect(x - r * 1.15, x + r * 1.15, z + .08 + i * h / 4, z + .02 + (i + 1) * h / 4, y + r + .04), 'plain', 0xF08030, k=1.2)
    turn(g, x, y, z, [(r * 1.3, 0), (r * 1.3, .03), (r * .4, .035)], 'pipe', 8)
    for i in range(5):
        q, a = r * (.6 + .48 * i / 4), .06 + i * h * .18
        turn(g, x, y, z + a, [(q * .82, 0), (q, h * .11), (q * .84, h * .18)], (0x6B3418, 0x8E4A22)[i % 2], 8)
    turn(g, x, y, z + .06 + h * .9, [(r * .9, 0), (0, .05)], 0x8E4A22, 8)
    rod(g, (x, y, z + h * .95), (x, y, z + h + .12), .016, 'pipe')
    ball(g, x, y, z + h + .02, .055, 0xC9372F, 6, 4)


def chair(g, x, y, z, col, s=1.0):
    """Barber's chair."""
    turn(g, x, y, z, [(.2 * s, 0), (.2 * s, .03), (.05, .05), (.05, .3 * s)], 'pipe', 8)
    bx(g, x, y, z + .3 * s, .46 * s, .44 * s, .12 * s, col, ch=.02, skip='d')
    bx(g, x, y + .2 * s, z + .42 * s, .42 * s, .1, .5 * s, col, ch=.02, skip='d')
    bx(g, x, y + .2 * s, z + .95 * s, .22 * s, .08, .13 * s, col, skip='d')
    for q in (-1, 1):
        bx(g, x + q * .26 * s, y, z + .55 * s, .06, .36 * s, .05, 'pipe', skip='')


def pole(g, x, y, z, h=.62, r=.055):
    """Barber's pole on two brackets at the wall."""
    if g.detail:
        cols = 'red', 'offwhite', 'blue', 'offwhite'
        for j in range(8):
            for s in range(8):
                t0, t1 = 2 * math.pi * s / 8, 2 * math.pi * (s + 1) / 8
                if math.sin((t0 + t1) / 2) > .75:
                    continue
                p = [(x + r * math.cos(t), y + r * math.sin(t), z + h * q / 8) for t, q in ((t0, j), (t1, j), (t1, j + 1), (t0, j + 1))]
                g.face(p, 'plain', cols[(s + j) // 2 % 4], nrm=(math.cos((t0 + t1) / 2), math.sin((t0 + t1) / 2), 0))
    for q in (-.07, h):
        turn(g, x, y, z + q, [(r * .6, 0), (r * 1.25, .02), (r * 1.25, .05), (r * .6, .07)], 'mustard', 8)
        bx(g, x, y + .06, z + q + .02, .03, .1, .03, 'iron', skip='')


# ---- window displays: f(g, a, b, z, y, dy) fills a..b on the deck at z, from depth y over dy ---------------------------------
def tier(g, a, b, z, y, dy, h, col):
    """Second step of a display deck."""
    g.box(a, b, y + dy * .5, y + dy, z, z + h, 'plain', col, skip='bdlr')
    return z + h


def show_bakkal(g, a, b, z, y, dy):
    t = tier(g, a, b, z, y, dy, .2, 'wood_warm')
    for i, x in enumerate(along(a, b, .42)):
        (tin if i % 3 else jar)(g, x, y + dy * .24, z, pick(BRIGHT, i))
        (jar if i % 2 else tin)(g, x + .16, y + dy * .75, t, pick(BRIGHT, i * 2 + 1))
    for x in along(a, b, .6):                                # sucuk under the lintel
        turn(g, x, y + .1, 1.98, [(0, 0), (.028, .03), (.028, .3), (0, .33)], 0x8E2732, 5)


def show_manav(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .8)):                  # bananas, garlic
        if i % 2:
            for q in range(4):
                ball(g, x + .04 * (-1) ** q, y + .06, 2.4 - q * .1, .05, 0xF6EEDD, 5, 3)
        else:
            for q in range(4):
                rod(g, (x, y + .08, 2.45), (x + (q - 1.5) * .08, y + .02, 2.12), .03, 0xF3C94E)


def show_firin(g, a, b, z, y, dy):
    t = tier(g, a, b, z, y, dy, .2, 'wood_warm')
    for i, x in enumerate(along(a, b, .27)):
        bread(g, x, y + dy * .24, z + .01, .28, .25)
        if i % 2:
            bread(g, x - .1, y + dy * .24, z + .085, .28, -.15)
        else:
            bread(g, x + .04, y + dy * .78, t, .32, .1)
    x = b - .18
    rod(g, (x, y + .12, z), (x, y + .12, z + .8), .014, 'wood_mid')
    if g.detail:
        for i in range(4):
            P.torus(g, (x, y + .12, z + .3 + i * .09), UP, .085, .036, 7, 3, 0xC27C36)


def show_pastane(g, a, b, z, y, dy):
    t = tier(g, a, b, z, y, dy, .24, 0xF6EEDD)
    for i, x in enumerate(along(a, b, .5)):
        cake(g, x, y + dy * .22, z, pick(CREAMS, i), pick((0xE98C98, 0x74452C, 0xF6EEDD, 0xC9372F), i))
        bx(g, x + .2, y + dy * .76, t, .16, .14, .12, pick((0xE98C98, 0x86BDD8, 0xF3C94E), i))
        if i % 2:
            cake(g, x - .02, y + dy * .76, t, pick(CREAMS, i + 2), pick((0x74452C, 0xF6EEDD, 0xE98C98), i), .1)


def show_kasap(g, a, b, z, y, dy):
    rod(g, (a, y + .2, 2.4), (b, y + .2, 2.4), .02, 'pipe')
    for i, x in enumerate(along(a, b, .36)):
        meat(g, x, y + .2, 2.4, (.62, .5, .68)[i % 3])


def show_balikci(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .4)):
        fish(g, x, y + .05 + .13 * (i % 2), z + .05 + .05 * (i % 2), pick((0x9FB9CC, 0xD98A7A, 0x7F9FBE), i), .36, .35 - .7 * (i % 2))
    for x in along(a, b, .5):
        with at(g, x, y + .1, 2.2):
            if g.detail:
                g.lathe(0, 0, 0, [(0, 0), (.05, .1), (.045, .22), (0, .36)], 6, 'plain', 0x9FB9CC)
                g.face([(-.05, 0, -.06), (.05, 0, -.06), (0, 0, .04)], 'plain', 0x7F9FBE, nrm=OUT)


def show_lokanta(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .5)):
        pan(g, x, y + dy * .4, z, pick((0xD27A45, 0xCDD3D8), i), pick((0xC9502F, 0x86A84A, 0xE8D3A8, 0xA9683B), i))


def show_doner(g, a, b, z, y, dy):
    x = a + .42
    spit(g, x, y + .12, z, r=.18)
    for i, q in enumerate(along(a + .85, b, .3) if b - a > 1.2 else ()):
        bx(g, q, y + dy * .4, z, .26, .3, .07, 'pipe')
        for j in range(3):
            ball(g, q - .07 + j * .07, y + dy * .4 - .04 + .06 * (j % 2), z + .08, .045, pick((0xC9372F, 0x6FA03E, 0xF6EEDD, 0x9C3E62), i), 5, 3)


def show_kahve(g, a, b, z, y, dy):
    x = a + .3
    copper = 0xC9743C                                        # grinder
    turn(g, x, y + dy * .45, z, [(.12, 0), (.1, .03), (.1, .2), (.03, .24), (.05, .28), (.15, .46), (.15, .48)], copper, 9)
    rod(g, (x, y + dy * .45, z + .4), (x, y + dy * .45, z + .6), .014, 'mustard')
    rod(g, (x, y + dy * .45, z + .6), (x + .16, y + dy * .45 - .04, z + .6), .014, 'mustard')
    for i, q in enumerate(along(a + .55, b, .38)):
        if i % 2:
            turn(g, q, y + dy * .4, z, [(.075, 0), (.08, .05), (.05, .12), (.065, .16)], copper, 8)
            rod(g, (q + .06, y + dy * .4 - .02, z + .13), (q + .24, y + dy * .4 - .1, z + .2), .014, 'wood')
        else:
            sack(g, q, y + dy * .45, z, 0x4A2A1C, .14, .2, .1)


def show_cay(g, a, b, z, y, dy):
    samovar(g, a + .32, y + dy * .45, z, 1.15)
    for i, x in enumerate(along(a + .65, b, .26)):
        tulip(g, x, y + dy * (.2 + .4 * (i % 2)), z)


def show_berber(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, 1.05)):
        chair(g, x, y + .2, z, pick((0xB03A34, 0x9C2F2C), i), .92)
    for i, x in enumerate(along(a, b, .24)):
        if i % 4 in (0, 3):
            bottle(g, x, y + .06, z, pick((0x4676B4, 0x4FAFA2, 0xF3C94E), i))


def show_kuafor(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .8)):                 # wigs on stands
        turn(g, x, y + dy * .45, z, [(.1, 0), (.03, .03), (.025, .3)], 'offwhite', 6)
        ball(g, x, y + dy * .45, z + .4, (.085, .09, .115), 0xF2D8C4, 6, 4)
        col = pick((0x74452C, 0xD99A3E, 0x45302C, 0xB5482E), i)
        ball(g, x, y + dy * .45 + .03, z + .45, (.13, .11, .12), col, 7, 4)
        for s in (-1, 1):
            ball(g, x + s * .1, y + dy * .45 + .03, z + .34, (.045, .07, .13), col, 5, 3)
        bottle(g, x + .3, y + dy * .3, z, pick((0xE98C98, 0x6B559E, 0x4FAFA2), i))


def show_terzi(g, a, b, z, y, dy):
    form(g, a + .3, y + dy * .45, z, 0xD9786E, 'dress')
    if b - a > 1.7:
        form(g, b - .3, y + dy * .45, z, 0x3B4A66, 'suit')
    for i, x in enumerate(along(a + .62, b - (.6 if b - a > 1.7 else .05), .14)):
        cloth_roll(g, x, y + dy * .5, z, pick((0xC9502F, 0x4676B4, 0xE8C36A, 0x6F9A5E, 0xD98A9A, 0x7A5590), i), dy * .8, .062)
        if i % 2:
            cloth_roll(g, x - .07, y + dy * .5, z + .108, pick((0xE8D3A8, 0x23706F, 0xB03A34), i), dy * .8, .062)


def show_kitapci(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .33)):
        if i % 2:
            book_pile(g, x, y + dy * .3, z, 3 + i % 4, i)
        elif g.detail:                                       # a book on a stand, cover to the street
            c = pick((0xA8322E, 0x23706F, 0xE0A53C, 0x6B559E), i // 2)
            q = [(x - .1, y + dy * .35, z), (x + .1, y + dy * .35, z), (x + .1, y + dy * .35 + .08, z + .29), (x - .1, y + dy * .35 + .08, z + .29)]
            g.face(q, 'plain', c, nrm=OUT)
            g.face([(x - .06, y + dy * .35 + .03, z + .17), (x + .06, y + dy * .35 + .03, z + .17), (x + .06, y + dy * .35 + .045, z + .22), (x - .06, y + dy * .35 + .045, z + .22)], 'plain', 'cream', nrm=OUT)


def show_eczane(g, a, b, z, y, dy):
    m, green = (a + b) / 2, 0x2F9A5E                         # the cross, hung in the window
    bx(g, m, y + .1, 1.52, .17, .07, .51, green, skip='')
    bx(g, m - .17, y + .1, 1.69, .17, .07, .17, green, skip='')
    bx(g, m + .17, y + .1, 1.69, .17, .07, .17, green, skip='')
    rod(g, (m, y + .1, 2.03), (m, y + .1, 2.62), .013, 'pipe')
    for i, x in enumerate(along(a, b, .52)):
        for j, (dx, h) in enumerate(((-.12, 0), (.03, 0), (-.045, .17))):
            bx(g, x + dx, y + dy * .35, z + h, .14, .1, .165, pick((0xF6EEDD, 0x86BDD8, 0xE4806A, 0xC4D477), i + j))
        bottle(g, x + .18, y + dy * .3, z, 0xA9683B, .22)


SPICE = (0xB8321E, 0xE8B030, 0x7F9A3E, 0xE07A28, 0x7A4526, 0xD8505A)


def show_baharat(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .6)):
        sack(g, x, y + dy * .4, z, pick(SPICE, i), .19, .17, .2)
    for i, x in enumerate(along(a, b, .95)):                 # dried peppers and aubergines
        col = 0x9C2420 if i % 2 else 0x4E2C44
        for q in range(5):
            ball(g, x + .035 * (-1) ** q, y + .06, 2.45 - q * .1, (.032, .032, .06), col, 5, 3)


def show_cicekci(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .5)):
        bouquet(g, x, y + dy * .4, z, i * 2)


def show_kunduraci(g, a, b, z, y, dy):
    t = tier(g, a, b, z, y, dy, .22, 0xC9A06A)
    cols = (0x74452C, 0x2E2A33, 0xA8322E, 0xC98A4A, 0x31406F)
    for i, x in enumerate(along(a, b, .38)):
        shoe(g, x, y + dy * .24, z, pick(cols, i), 1.05, .5)
        shoe(g, x + .03, y + dy * .74, t, pick(cols, i + 2), 1.05, .5)
        shoe(g, x + .16, y + dy * .76, t, pick(cols, i + 2), 1.05, .5) if i % 2 and x + .4 < b else None


def show_hirdavat(g, a, b, z, y, dy):
    paint = (0xC9372F, 0xF3C94E, 0x4676B4, 0x3E8B4F, 0xEE9A3C)
    for i, x in enumerate(along(a, b, .75)):                 # pyramids of paint
        for j, (dx, h) in enumerate(((-.16, 0), (0, 0), (.16, 0), (-.08, .16), (.08, .16))):
            tin(g, x + dx, y + dy * .35, z + h, pick(paint, i + j), .075, .15)
    rod(g, (a, y + .06, 2.2), (b, y + .06, 2.2), .014, 'pipe')
    for i, x in enumerate(along(a, b, .36)):                  # tools on a rail
        if i % 2:
            bx(g, x, y + .06, 1.82, .035, .03, .34, 'wood_warm', skip='b')
            bx(g, x, y + .06, 1.76, .16, .07, .07, 'iron', skip='b')
        else:
            bx(g, x, y + .06, 2.02, .045, .035, .14, pick(paint, i // 2), skip='b')
            bx(g, x, y + .06, 1.8, .028, .028, .22, 'pipe', skip='b')


def show_saatci(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .5)):
        clock(g, x, y + dy * .3, z + .19 + .05 * (i % 2), .16, i)
        bx(g, x, y + dy * .3 + .03, z, .2, .1, .06 + .05 * (i % 2), 0x74452C)
        clock(g, x + .1, y + .07, 1.98 + .1 * (i % 2), .14, i + 2)
        rod(g, (x + .1, y + .09, 2.12 + .1 * (i % 2)), (x + .1, y + .09, 2.56), .013, 'mustard')


def show_antikaci(g, a, b, z, y, dy):
    gramophone(g, a + .3, y + dy * .5, z)
    for i, x in enumerate(along(a + .6, b, .38)):
        if i % 3 == 1:
            turn(g, x, y + dy * .4, z, [(.07, 0), (.02, .04), (.02, .24), (.05, .26), (.05, .28)], 'mustard', 7)   # candlestick
            turn(g, x, y + dy * .4, z + .28, [(.02, 0), (.02, .14), (0, .16)], 0xF6EEDD, 5)
        else:
            vase(g, x, y + dy * .4, z, pick((0x4676B4, 0xB5482E, 0x4FAFA2, 0xE8D3A8), i), .3 + .1 * (i % 2))


def show_oyuncakci(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .52)):
        if i % 3 == 0:
            teddy(g, x, y + dy * .5, z, pick((0xB9793F, 0xE98C98), i // 3), 1.25)
        elif i % 3 == 1:
            blocks(g, x, y + dy * .35, z)
        else:
            ball(g, x - .04, y + dy * .4, z + .13, .13, 0xC9372F, 7, 5)
            if g.detail:
                P.torus(g, (x - .04, y + dy * .4, z + .13), UP, .118, .028, 10, 3, 'yellow')


def show_elektronik(g, a, b, z, y, dy):
    n = max(1, round((b - a) / 1.1))
    for i, x in enumerate(along(a, b, (b - a) / n)):
        telly(g, x, y + dy * .55, z, min(.86, (b - a) / n - .24), i)
        for s in (-1, 1):
            if (i + s) % 2 or n == 1:
                bx(g, x + s * (b - a) / n * .46, y + dy * .4, z, .15, .16, .42, 0x45302C)
                if g.detail:
                    P.disc(g, (x + s * (b - a) / n * .46, y + dy * .4 - .096, z + .13), OUT, .055, 7, 0x9BA3AB)
                    P.disc(g, (x + s * (b - a) / n * .46, y + dy * .4 - .096, z + .31), OUT, .034, 6, 0x9BA3AB)


RUG_COLS = (0x9C2A2A, 0x31506F, 0xC98446, 0x3E6B5E, 0xE0C48A)


def rug(g, x0, x1, z0, z1, y, i=0):
    pic(g, rect(x0, x1, z0, z1, y), 'in_hali', ((.04, .33), (.38, .65), (.70, .97))[i % 3], ((.39, .955), (.45, .955), (.41, .955))[i % 3])


def rug_roll(g, x, y, z, col, l=1.3, r=.1):
    """Rolled rug standing on end."""
    if not g.detail:
        g.face(rect(x - r, x + r, z, z + l, y - r), 'plain', col)
    else:
        g.tube([(x, y, z), (x, y + .06, z + l)], r, 8, 'plain', col)
        P.disc(g, (x, y + .06, z + l), UP, r, 8, col, k=1.15)
        for q in (.12, l - .12):
            g.tube([(x, y + .06 * q / l, z + q - .035), (x, y + .06 * q / l, z + q + .035)], r + .022, 8, 'plain', 'cream')


def show_hali(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .75)):
        if g.detail:
            rug(g, x - .32, x + .32, 1.18, 2.4, y + dy * .3 + .04 * (i % 2), i)
    for i, x in enumerate(along(a, b, .24)):
        cloth_roll(g, x, y + dy * .4, z, pick(RUG_COLS, i), .3, .1)


def show_giyim(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .72)):
        form(g, x, y + dy * .45, z, pick((0xC9502F, 0x31406F, 0xE3C27A, 0x4F7F6A, 0x9C3E62), i), ('dress', 'suit')[i % 2], .62)


def show_dondurma(g, a, b, z, y, dy):
    cols = (0xF2A0AE, 0xF6EEDD, 0x74452C, 0xB9D47C, 0xF3C94E, 0xB98AC6)
    for i, x in enumerate(along(a, b, .4)):
        bx(g, x, y + dy * .4, z, .34, .34, .06, 'pipe')
        ball(g, x, y + dy * .4, z + .07, (.15, .15, .1), pick(cols, i), 7, 4)
    for i, x in enumerate(along(a, b, 1.0)):                 # cones on a rail
        turn(g, x, y + .1, 1.85, [(0, 0), (.075, .26)], 0xD9A05A, 7)
        ball(g, x, y + .1, 2.15, .085, pick(cols, i * 2), 7, 4)


def show_plakci(g, a, b, z, y, dy):
    for i, x in enumerate(along(a, b, .5)):
        record(g, x, y + .05 + .03 * (i % 2), 2.02 - .1 * (i % 2), .19, i)
        if g.detail:                                         # sleeves leaning at each other
            for j in range(2):
                q = x - .12 + .22 * j
                c = pick((0xE4652F, 0x23706F, 0xF3C94E, 0x6B559E, 0xE8D3A8), i * 2 + j)
                g.face([(q - .14, y + .14 + .04 * j, z), (q + .14, y + .14 + .04 * j, z), (q + .14, y + .2 + .04 * j, z + .28), (q - .14, y + .2 + .04 * j, z + .28)], 'plain', c, nrm=OUT)
                P.disc(g, (q, y + .145 + .04 * j, z + .14), (0, -1, .2), .08, 7, pick(('cream', 0xC9372F, 0x31406F), i + j))


# ---- on the pavement: f(g, x0, x1, col) in front of a window, nothing beyond 1.2 m -------------------------------------------
def trays(g, x0, x1, trade, n=2, col='wood_warm', h=.42, depth=.34, up=.15, rise=.24, top=None, base=True):
    """Tiers of trays, each holding the trade's painted goods; lying (greengrocer) or almost upright (bookstall)."""
    w, long = x1 - x0, math.hypot(depth, up)
    tiles = max(1, round(w / (2 * long)))
    front = -.1 - n * depth
    for i in range(n):
        yf, zf = front + i * depth, h + i * rise
        for t in range(tiles):
            a, b = x0 + w * t / tiles, x0 + w * (t + 1) / tiles
            pic(g, [(a, yf + .02, zf), (b, yf + .02, zf), (b, yf + depth, zf + up), (a, yf + depth, zf + up)], f'dp_{trade}', (1, 0) if (t + i) % 2 else (0, 1))
        if not g.detail:
            continue
        g.box(x0 - .02, x1 + .02, yf - .02, yf + .015, zf - .1, zf + .045, 'plain', col, ch=.008, skip='bd')
        for x, s in ((x0 - .02, -1), (x1 + .02, 1)):
            yb = yf + depth - (.02 if i + 1 < n else 0)
            g.face([(x, yf + .015, zf - .1), (x, yb, zf - .1), (x, yb, zf + up + .03), (x, yf + .015, zf + .045)], 'plain', col, nrm=(s, 0, 0), k=.88)
        if i:
            g.face(rect(x0, x1, zf - rise, zf - .1, yf + .05), 'plain', col, k=.55)
        i0, j0 = len(g.v), len(g.t)
        for j, x in enumerate(along(x0 + .06, x1 - .06, .44)) if top else ():
            t = .3 + .4 * ((j + i) % 2)
            top(g, x, yf + depth * t, zf + up * t + .02, i, j, w)
        lit(g, i0, j0)
    k = .8 if g.detail else .9
    if base:
        z = h - .1
        g.face(rect(x0, x1, FOOT, z, front + .03), 'plain', col, k=[.55, .55, k, k])
        for x, s in ((x0, -1), (x1, 1)):
            g.face([(x, front + .03, FOOT), (x, -.08, FOOT), (x, -.08, z), (x, front + .03, z)], 'plain', col, nrm=(s, 0, 0), k=.62)
        for x in along(x0, x1, .42) if g.detail else ():
            g.box(x - .17, x + .17, front + .005, front + .03, FOOT, z - .03, 'plain', col, skip='bdt', k=.92)
    elif g.detail:
        for x in (x0 + .03, x1 - .03):
            for y in (front + .06, -.14):
                bx(g, x, y, FOOT, .05, .05, h - .1 - FOOT, col, .8, skip='td')
        g.face([(x0, front + .02, h - .1), (x1, front + .02, h - .1), (x1, -.1, h - .1), (x0, -.1, h - .1)], 'plain', col, nrm=(0, 0, -1), k=.5)
    if g.detail and depth < .25:                              # upright racks: their back is seen from the side
        z = h + (n - 1) * rise + up
        g.face(rect(x0 - .02, x1 + .02, z + .0, z + .06, -.1), 'plain', col, k=1.1)


FRUITS = (0xC9372F, 0x86B650, 0xEE9A3C, 0x6B3A5E)


def fruit(g, x, y, z, i, j, w):
    ball(g, x, y, z + .02, .058, pick(FRUITS, j + i), 5, 3)


def table(g, x, y, r=.31, h=.68, cloth=0xC9372F, glasses=True):
    """Small square table with a checked cloth."""
    for a in (-1, 1):
        for b in (-1, 1):
            bx(g, x + a * (r - .05), y + b * (r - .05), FOOT, .045, .045, h - FOOT - .02, 'wood_mid', .85, skip='td')
    if not g.detail:
        g.box(x - r, x + r, y - r, y + r, h - .1, h, 'plain', mix(cloth, 'cream', .5) if cloth else 'wood_warm', skip='bdlr')
        for a in (-1, 1):
            g.face(rect(x + a * (r - .04) - .03, x + a * (r - .04) + .03, FOOT, h - .1, y - r + .02), 'plain', 'wood_mid')
        return
    if cloth:
        n = 3
        s = 2 * r / n
        for i in range(n):
            for j in range(n):
                p, q = x - r + i * s, y - r + j * s
                g.face([(p, q, h), (p + s, q, h), (p + s, q + s, h), (p, q + s, h)], 'plain', cloth if (i + j) % 2 else 'cream', nrm=UP)
        g.box(x - r, x + r, y - r, y + r, h - .14, h, 'plain', mix(cloth, 'cream', .25), skip='td')
    else:
        g.box(x - r, x + r, y - r, y + r, h - .05, h, 'plain', 'wood_warm', ch=.012)
    if glasses:
        for a, b in ((-.12, -.1), (.13, .08)):
            tulip(g, x + a, y + b, h)


def stool(g, x, y, col='wood_warm', seat=0xC9A25E, h=.42):
    for a in (-1, 1):
        for b in (-1, 1):
            bx(g, x + a * .14, y + b * .14, FOOT, .036, .036, h - FOOT - .03, col, .82, skip='td')
    g.box(x - .18, x + .18, y - .18, y + .18, h - .05, h, 'plain', seat, skip='d' if g.detail else 'bdlr')
    if not g.detail:
        g.face(rect(x - .13, x + .13, FOOT, h - .05, y - .1), 'plain', col, k=.6)


def terrace(cloth, seat=0xC9A25E, col='wood_warm', glasses=True):
    """Tables and stools."""
    def f(g, x0, x1, _):
        for x in along(x0, x1, 1.5):
            table(g, x, -.66, cloth=cloth, glasses=glasses)
            for s in (-1, 1):
                stool(g, x + s * .54, -.62, col, seat)
    return f


def easel(g, x, y=-.62, col='wood_warm'):
    """Chalk board on legs, a few painted lines."""
    if not g.detail:
        g.face(rect(x - .25, x + .25, 0, .86, y), 'plain', mix(0x2F4A48, col, .3))
        return
    for s in (-1, 1):
        bx(g, x + s * .24, y, FOOT, .045, .05, .9 - FOOT, col, skip='bd')
    bx(g, x, y + .005, .84, .44, .045, .05, col, skip='b')
    g.face(rect(x - .22, x + .22, .14, .84, y), 'plain', 0x2F4A48)
    g.face([(x + .27, y + .03, 0), (x - .27, y + .03, 0), (x - .27, y + .03, .88), (x + .27, y + .03, .88)], 'plain', col, k=.7)
    for i, (w, z, c) in enumerate(((.3, .70, 'mustard'), (.34, .56, 'cream'), (.26, .45, 'cream'), (.32, .34, 'pink'))):
        g.face(rect(x - w / 2, x + w / 2, z, z + (.06 if not i else .032), y - .016), 'plain', c)


def planter(g, x, y=-.3, w=.7, bloom=1):
    """Box of flowers by a pilaster."""
    if not g.detail:
        g.box(x - w / 2, x + w / 2, y - .18, y + .18, FOOT, .36, 'plain', 'wood_warm', skip='bdt')
        pic(g, [(x - w / 2, y - .2, .34), (x + w / 2, y - .2, .34), (x + w / 2, y + .12, .62), (x - w / 2, y + .12, .62)], 'dp_cicekci')
        return
    g.box(x - w / 2, x + w / 2, y - .18, y + .18, FOOT, .36, 'plain', 'wood_warm', ch=.012, skip='d')
    for i, q in enumerate(along(x - w / 2, x + w / 2, .3)):
        bouquet(g, q, y, .2, i * 2 + bloom, .13, .14)


def st_bakkal(g, x0, x1, col):
    trays(g, x0, x1 - .45, 'manav', 1, 'wood_warm', .5, .42, .16, top=fruit)
    for i, h in enumerate((0, .27)):                          # drinks crates
        x = x1 - .2
        if g.detail:
            g.box(x - .19, x + .19, -.52, -.16, FOOT if not i else h, h + .25, 'plain', (0xC9372F, 0xF3C94E)[i], ch=.01, skip='bd')
    for i in range(3):
        bottle(g, x1 - .31 + .11 * i, -.42 + .12 * (i % 2), .4, 0x3E6B4F, .24)


def st_manav(g, x0, x1, col): trays(g, x0, x1, 'manav', 3, col, .38, .34, .13, .25, top=fruit)


def st_firin(g, x0, x1, col):
    trays(g, x0, min(x1, x0 + 1.5), 'firin', 2, 'wood_warm', .5, .2, .36, .46, base=False)


def st_pastane(g, x0, x1, col):
    table(g, x0 + .75, -.62, .3, .68, 0xE98C98)
    for s in (-1, 1):
        stool(g, x0 + .75 + s * .54, -.6, 'offwhite', 0xF2B9B4)


def st_kasap(g, x0, x1, col): easel(g, x0 + .4)


def st_balikci(g, x0, x1, col):
    trays(g, x0, x1, 'balikci', 2, 0x3F6FA0, .5, .40, .17, .22,
          top=lambda g, x, y, z, i, j, w: fish(g, x, y, z + .02, pick((0x9FB9CC, 0xD98A7A, 0x7F9FBE), j), .32, .25) if j % 2 else None)


def st_lokanta(g, x0, x1, col):
    terrace(0xC9372F)(g, x0, min(x1, x0 + 1.5), col)
    if x1 - x0 > 1.95:
        easel(g, x1 - .25)


def st_doner(g, x0, x1, col):
    terrace(None, 0xC9372F, 'iron')(g, x0, min(x1, x0 + 1.5), col)
    if x1 - x0 > 1.95:
        easel(g, x1 - .25)


def st_kahve(g, x0, x1, col):
    for i, x in enumerate(along(x0, min(x1, x0 + 1.35), .45)):
        sack(g, x, -.42, FOOT, pick((0x4A2A1C, 0x7A4526, 0x33201A), i), .2, .5 - FOOT, .12)
    if not g.detail:
        g.box(x0, min(x1, x0 + 1.35), -.6, -.2, FOOT, .55, 'plain', 0xB9976A, skip='bd')
    if x1 - x0 > 2.6:
        terrace(None)(g, x1 - 1.4, x1, col)


def st_berber(g, x0, x1, col):
    """Bench, and the day's towels drying."""
    b = min(x1, x0 + 1.2)
    if g.detail:
        for z, y in ((.44, -.5), (.44, -.32)):
            g.box(x0, b, y - .08, y + .08, z, z + .045, 'plain', 'wood_warm', ch=.01)
        g.box(x0, b, -.2, -.16, .66, .82, 'plain', 'wood_warm', ch=.01)
        for x in (x0 + .1, b - .1):
            bx(g, x, -.4, FOOT, .05, .36, .44 - FOOT, 'iron', skip='td')
            bx(g, x, -.15, FOOT, .05, .04, .8 - FOOT, 'iron', skip='bd')
    else:
        g.box(x0, b, -.58, -.24, .3, .48, 'plain', 'wood_warm', skip='bd')
    if x1 - b > .85:
        towels(g, x1 - .8, x1, (0xF6EEDD, 0x86BDD8, 0xF6EEDD))


def towels(g, x0, x1, cols):
    y = -.45
    for x in (x0, x1):
        rod(g, (x, y - .2, FOOT), (x, y, .95), .016, 'pipe')
        rod(g, (x, y + .2, FOOT), (x, y, .95), .016, 'pipe')
    rod(g, (x0, y, .95), (x1, y, .95), .016, 'pipe')
    n = len(cols)
    for i, c in enumerate(cols):
        a, b = x0 + .03 + (x1 - x0 - .06) * i / n, x0 + .01 + (x1 - x0 - .06) * (i + 1) / n
        for q, s in ((-.025, -1), (.025, 1)):
            g.face([(a, y + q * 1.6, .42 + .06 * (i % 2)), (b, y + q * 1.6, .42 + .06 * (i % 2)), (b, y + q, .975), (a, y + q, .975)], 'plain', c, nrm=(0, s, 0), k=[.86, .86, 1, 1])


def st_kuafor(g, x0, x1, col):
    towels(g, x0 + .05, x0 + 1.1, (0xE98C98, 0xF6EEDD, 0xB98AC6, 0xF6EEDD))
    if x1 - x0 > 1.9:
        planter(g, x1 - .4)


def rail(g, x0, x1, cols):
    """Clothes rail."""
    y = -.55
    for x in (x0, x1):
        rod(g, (x, y, FOOT), (x, y, 1.5), .018, 'iron')
    rod(g, (x0, y, 1.5), (x1, y, 1.5), .018, 'iron')
    for i, x in enumerate(along(x0 + .08, x1 - .08, .26)):
        c = pick(cols, i)
        if g.detail:
            garment(g, x, y - .05 - .03 * (i % 2), 1.4, c, .72 if i % 3 else .95, .34)
            q = y + .05 - .03 * (i % 2)
            g.face([(x + .13, q, .7), (x - .13, q, .7), (x - .1, q, 1.38), (x + .1, q, 1.38)], 'plain', c, k=.8)
        else:
            g.face(rect(x - .1, x + .1, .68 if i % 3 else .45, 1.4, y), 'plain', c)


CLOTHES = (0xC9502F, 0x31506F, 0xE3C27A, 0x4F7F6A, 0xD98A9A, 0x6B4A3A)


def st_terzi(g, x0, x1, col): rail(g, x0 + .05, min(x1, x0 + 1.4), (0x3B4A66, 0x7A4A44, 0xE0D2B4, 0x55604A))


def st_kitapci(g, x0, x1, col): trays(g, x0, min(x1, x0 + 2.1), 'kitapci', 2, 'wood_warm', .48, .26, .30, .36)


def st_eczane(g, x0, x1, col):
    planter(g, x0 + .4)
    if x1 - x0 > 2.6:
        planter(g, x1 - .4, bloom=0)


def st_baharat(g, x0, x1, col):
    for i, x in enumerate(along(x0, x1, .56)):
        sack(g, x, -.76, FOOT, pick(SPICE, i), .22, .42 - FOOT, .2)
    trays(g, x0, x1, 'baharat', 1, 'wood_warm', .62, .36, .14)


def st_cicekci(g, x0, x1, col):
    c = 0xE6DDC8
    for i, (yf, z) in enumerate(((-1.02, .12), (-.68, .38), (-.36, .64))):
        if g.detail:
            g.box(x0, x1, yf, yf + .3, z - .05, z, 'plain', c, ch=.01, skip='b')
            for j, x in enumerate(along(x0 + .05, x1 - .05, .46 if i % 2 else .52)):
                bouquet(g, x, yf + .15, z, j + i * 2, .15, .2)
        else:
            pic(g, [(x0, yf, z + .1), (x1, yf, z + .1), (x1, yf + .3, z + .45), (x0, yf + .3, z + .45)], 'dp_cicekci')
    for x in (x0 + .03, x1 - .03):
        for y, z in ((-.95, .08), (-.61, .34), (-.29, .6)):
            bx(g, x, y, FOOT, .05, .05, z - FOOT, c, .8, skip='td')


def st_kunduraci(g, x0, x1, col):
    trays(g, x0, min(x1, x0 + 1.7), 'kunduraci', 2, 'wood_mid', .42, .24, .28, .36)


def st_hirdavat(g, x0, x1, col):
    trays(g, x0, x0 + 1.05, 'hirdavat', 2, 0x4A6A8A, .4, .2, .34, .42)
    x = x0 + 1.3
    for i, c in enumerate((0x3E8B4F, 0xC9372F)):              # nested buckets
        turn(g, x, -.38, .0 + i * .1, [(.11, FOOT if not i else .1), (.16, .26), (.175, .26), (.15, .22)], c, 9)
    if x1 - x0 > 2:                                           # ladder and brooms against the front
        for s in (0, .36):
            rod(g, (x1 - .55 + s, -.5, FOOT), (x1 - .55 + s, -.12, 1.95), .022, 'yellow')
        for q in range(6):
            t = (q + 1.4) / 7
            rod(g, (x1 - .55, -.5 + .38 * t, FOOT + (1.95 - FOOT) * t), (x1 - .19, -.5 + .38 * t, FOOT + (1.95 - FOOT) * t), .016, 'yellow')


def st_saatci(g, x0, x1, col): planter(g, x0 + .35, w=.6)


def st_antikaci(g, x0, x1, col):
    x = x0 + .4
    if g.detail:                                              # chest of drawers with a vase, and a framed picture
        g.box(x - .38, x + .38, -.62, -.18, FOOT, .72, 'plain', 0x8A4E30, ch=.02, skip='d')
        for z in (.12, .4):
            g.box(x - .33, x + .33, -.65, -.62, z, z + .24, 'plain', 0xA8623C, ch=.01, skip='b')
            for s in (-1, 1):
                P.disc(g, (x + s * .17, -.668, z + .12), OUT, .025, 6, 'mustard')
        vase(g, x - .15, -.38, .72, 0x4676B4, .42)
        vase(g, x + .16, -.4, .72, 0xE0A53C, .3)
        if x1 - x0 > 1.5:
            q = x0 + 1.25
            g.box(q - .3, q + .3, -.26, -.2, FOOT + .3, .82, 'plain', 'mustard', ch=.02, skip='bd')
            pic(g, rect(q - .24, q + .24, .1, .76, -.276), 'in_antikaci', (.735, .895), (.715, .925))
            stool(g, q + .1, -.62, 0x74452C, 0x9C2A2A)
    else:
        g.box(x - .38, x + .38, -.62, -.18, FOOT, .72, 'plain', 0x8A4E30, skip='bd')


def st_oyuncakci(g, x0, x1, col):
    b = min(x1, x0 + 1.6)
    trays(g, x0, b, 'oyuncakci', 1, 0xE9B949, .5, .3, .42)
    if x1 - b > .5:                                           # a big teddy on a stool
        stool(g, x1 - .25, -.5)
        teddy(g, x1 - .25, -.46, .42, 0xD99A5E, 1.7)


def st_elektronik(g, x0, x1, col):
    for i, x in enumerate(along(x0, min(x1, x0 + 1.4), .7)):  # washing machines
        g.box(x - .3, x + .3, -.72, -.14, FOOT, .82, 'plain', 0xF2F2F0, ch=.02, skip='bd')
        if g.detail:
            g.face(rect(x - .27, x + .27, .66, .78, -.736), 'plain', 0xB9C2CB)
            P.disc(g, (x, -.736, .34), OUT, .2, 12, 0x9BA3AB)
            P.disc(g, (x, -.752, .34), OUT, .155, 12, 0x31406F)
            P.disc(g, (x + .18, -.752, .72), OUT, .03, 6, 0x4A4A55)


def st_hali(g, x0, x1, col):
    for i, x in enumerate(along(x0, min(x1, x0 + 1.0), .25)):
        rug_roll(g, x, -.32 - .06 * (i % 2), FOOT, pick(RUG_COLS, i), (1.2, 1.4, 1.1)[i % 3] - FOOT)
    if x1 - x0 > 1.6:                                         # rugs over a trestle
        for i, x in enumerate(along(x0 + 1.15, x1, .85)):
            rug(g, x - .36, x + .36, .1, 1.05, -.62, i + 1)
            if g.detail:
                g.box(x - .36, x + .36, -.6, -.5, 1.0, 1.05, 'plain', 'wood_mid', skip='bd')
                for s in (-1, 1):
                    bx(g, x + s * .33, -.55, FOOT, .05, .05, 1.0 - FOOT, 'wood_mid', .8, skip='td')


def st_giyim(g, x0, x1, col): rail(g, x0 + .05, min(x1, x0 + 1.7), CLOTHES)


def st_dondurma(g, x0, x1, col):
    x = x0 + .35                                              # a cone as tall as a child
    if g.detail:
        turn(g, x, -.5, FOOT, [(.24, 0), (.24, .06 - FOOT), (.06, .1 - FOOT), (.06, .2 - FOOT)], 0xF6EEDD, 8)
        turn(g, x, -.5, .16, [(.05, 0), (.21, .72), (.235, .73), (.235, .8), (.2, .8)], 0xD9A05A, 8)
    else:
        g.lathe(x, -.5, .1, [(.08, 0), (.22, .85)], 6, 'plain', 0xD9A05A)
        g.lathe(x, -.5, .95, [(.24, 0), (.2, .25), (0, .4)], 6, 'plain', 0xF2A0AE)
    for dx, dz, c in ((-.1, 1.05, 0xF2A0AE), (.11, 1.06, 0xF6EEDD), (0, 1.25, 0x74452C)):
        ball(g, x + dx, -.5, dz, .17, c, 7, 5)
    if x1 - x0 > 2:
        terrace(None, 0xF2A0AE, 'offwhite')(g, x1 - 1.35, x1, col)


def st_plakci(g, x0, x1, col): trays(g, x0, min(x1, x0 + 1.8), 'plakci', 2, 'wood_warm', .44, .28, .28, .34)


# ---- instruments, design: arcade windows only --------------------------------------------------------------------------------
def guitar(g, x, y, z, col, s=1.0):
    """Stands with its face to the street, 1 m tall."""
    if g.detail:
        for r, h, d in ((.17, .17, 0), (.13, .38, .016)):
            g.tube([(x, y + d, z + h * s), (x, y + .08 - d, z + h * s)], r * s, 9, 'plain', col, caps=True)
        P.disc(g, (x, y - .016, z + .33 * s), (0, -1, 0), .045 * s, 7, 'iron')
        bx(g, x, y - .016, z + .33 * s, .05 * s, .03, .55 * s, 0x45302C, skip='b')
        bx(g, x, y - .016, z + .88 * s, .09 * s, .035, .13 * s, 0x45302C, skip='b')


def saz(g, x, y, z, col, l=1.1):
    turn(g, x, y, z, [(0, 0), (.11, .05), (.145, .17), (.10, .33), (.02, .44)], col, 7)
    if g.detail:
        bx(g, x, y - .02, z + .4, .035, .035, l - .4, 0x74452C, skip='b')
        for i in range(3):
            bx(g, x, y, z + l - .05 - .06 * i, .1, .025, .025, 'cream', skip='b')


def drum(g, x, y, z, r, col, d=.2):
    """Lies on its shell, skin to the street."""
    if g.detail:
        g.tube([(x, y, z + r), (x, y + d, z + r)], r, 12, 'plain', col)
        for q, k in ((r + .015, 'mustard'), (r - .025, 'cream')):
            P.disc(g, (x, y - (.01 if k == 'mustard' else .03), z + r), (0, -1, 0), q, 12, k)


def cymbal(g, x, y, z, h, r=.2):
    rod(g, (x, y, z), (x, y, z + h), .014)
    turn(g, x, y, z + h, [(r, 0), (.05, .03), (0, .06)], 'mustard', 10)


def show_gitar(g, a, b, z, y, dy):
    for i, x in enumerate(along(a + .05, b - .05, .46)):
        guitar(g, x, y + dy * (.55 - .3 * (i % 2)), z, pick((0xD9862E, 0x9C2A2A, 0xE0B870, 0x31506F, 0x2A2A33, 0xB5602E), i), 1.0 + .12 * (i % 3))


def show_saz(g, a, b, z, y, dy):
    for i, x in enumerate(along(a + .05, b - .05, .42)):
        saz(g, x, y + dy * (.6 - .3 * (i % 2)), z, pick((0xB5602E, 0xD99A3E, 0x8E4A22, 0xE0B870), i), 1.25 - .18 * (i % 3))


def show_davul(g, a, b, z, y, dy):
    for i, x in enumerate(along(a + .15, b - .15, .62)):
        if i % 2:
            cymbal(g, x, y + dy * .6, z, .85, .22)
            turn(g, x, y + dy * .3, z, [(.12, 0), (.15, .26)], pick((0x23706F, 0xD9862E), i // 2), 9)
            P.disc(g, (x, y + dy * .3, z + .26), UP, .15, 9, 'cream')
        else:
            drum(g, x, y + dy * .35, z, .27, pick((0xC9372F, 0x31506F, 0x9C2A2A), i // 2))
            turn(g, x, y + dy * .5, z + .56, [(.12, 0), (.12, .16)], pick((0xF3C94E, 0xC9372F, 0x4FAFA2), i // 2), 9)
            P.disc(g, (x, y + dy * .5, z + .72), UP, .12, 9, 'cream')


def show_tasarim(g, a, b, z, y, dy):
    cols = (0xE0693E, 0x3F8F8F, 0xF0BE48, 0x33476E)
    for i, x in enumerate(along(a + .1, b - .1, .62)):
        h, q, c = (.34, .62, .46)[i % 3], y + dy * .5, pick(cols, i)
        bx(g, x, q, z, .30, .26, h, 'cream', ch=.01)
        if i % 4 == 0:
            vase(g, x, q, z + h, c, .46)
        elif i % 4 == 1:
            ball(g, x, q, z + h + .15, .15, c, 9, 6)
        elif i % 4 == 2:                                     # table lamp
            turn(g, x, q, z + h, [(.09, 0), (.02, .03), (.02, .24)], 'mustard', 7)
            turn(g, x, q, z + h + .22, [(.17, 0), (.08, .2), (0, .2)], c, 9)
        else:                                                # blocks balancing on each other
            for j, (w, e) in enumerate(((.20, 0), (.12, .03), (.16, -.02))):
                bx(g, x + e, q, z + h + .14 * j, w, .12, .14, pick(cols, i + j), ch=.008)


# ---- the trades -----------------------------------------------------------------------------------------------------------
# wood: joinery; awn: two stripes, or None; side: swatch of the room's side walls; blade: pilot cell or shop_art.BLADES;
# open: a counter instead of a window
T = dict(
    bakkal=dict(wood=0x3F7A55, awn=(0x3E8B4F, 0xF6EEDD), side=20, blade=10),
    manav=dict(wood=0x5C8A3C, awn=(0x86B650, 0xF6EEDD), side=17, blade='apple', open=1),
    firin=dict(wood=0xB0713C, awn=(0xEE9A3C, 0xF6EEDD), side=19, blade=2),
    pastane=dict(wood=0xE08C98, awn=(0xE98C98, 0xF6EEDD), side=8, blade='cake'),
    kasap=dict(wood=0xB3302C, awn=(0xC9372F, 0xF6EEDD), side=0, blade='meat', open=1),
    balikci=dict(wood=0x2F6A9A, awn=(0x4676B4, 0xF6EEDD), side=13, blade=4, open=1),
    lokanta=dict(wood=0x8E2F28, awn=(0x9C2A2A, 0xE8D3A8), side=1, blade=3),
    doner=dict(wood=0xD9632E, awn=(0xE4652F, 0xF3C94E), side=2, blade='doner', open=1),
    kahve=dict(wood=0x5A3826, awn=(0x74452C, 0xE8D3A8), side=21, blade=12),
    cay=dict(wood=0x23706F, awn=(0x23706F, 0xE8D3A8), side=15, blade=0),
    berber=dict(wood=0x2F4578, awn=None, side=0, blade=7),
    kuafor=dict(wood=0x8A66A8, awn=(0xB98AC6, 0xF6EEDD), side=9, blade='dryer'),
    terzi=dict(wood=0xA85A5E, awn=(0xB5605E, 0xF2D8C4), side=8, blade=9),
    kitapci=dict(wood=0x2F5A48, awn=(0x2F5A48, 0x3F6F5A), side=20, blade=13),
    eczane=dict(wood=0xE6EBE2, awn=None, side=0, blade='cross'),
    baharat=dict(wood=0xC98232, awn=(0xD9862E, 0x9C2A2A), side=19, blade='spice', open=1),
    cicekci=dict(wood=0x8FC4A8, awn=(0x7FBFA0, 0xF6EEDD), side=18, blade=15, open=1),
    kunduraci=dict(wood=0x7A5030, awn=(0x6F7F3E, 0xE8D3A8), side=19, blade=11),
    hirdavat=dict(wood=0x3F6488, awn=(0xF3C94E, 0x31506F), side=23, blade='hammer'),
    saatci=dict(wood=0x6E2A34, awn=None, side=6, blade=14),
    antikaci=dict(wood=0x5A3F6A, awn=(0x6B4A7A, 0xD9B45E), side=10, blade='ewer'),
    oyuncakci=dict(wood=0x4FA0C4, awn=(0xF3C94E, 0xC9372F), side=13, blade='teddy'),
    elektronik=dict(wood=0x3A4258, awn=None, side=11, blade='tv'),
    hali=dict(wood=0x8A4030, awn=(0x9C2A2A, 0xD99A3E), side=20, blade='carpet'),
    giyim=dict(wood=0x3E3A42, awn=(0x3E3A42, 0xE8D3A8), side=1, blade='dress'),
    dondurma=dict(wood=0x6FC4B4, awn=(0xF2A0AE, 0xF6EEDD), side=8, blade='cone', open=1),
    plakci=dict(wood=0x6B4A90, awn=(0xEE9A3C, 0x6B4A90), side=10, blade='vinyl'),
)
ARCADE = dict(
    tasarim=dict(wood=0x8E8A86, side=0), gitar=dict(wood=0x7A5030, side=19, room='muzik'), saz=dict(wood=0x7A5030, side=19, room='muzik'), davul=dict(wood=0x7A5030, side=19, room='muzik'))
B = dict(     # the other look of the common trades
    bakkal=dict(wood=0xB84A34, awn=(0xC9502F, 0xF3E2C0)), manav=dict(wood=0x2F6A4A, awn=(0x2F7A52, 0xF3C94E)), firin=dict(wood=0xE6D8BC, awn=(0xB5482E, 0xF3E2C0)),
    lokanta=dict(wood=0x2F6A5E, awn=(0x2F7F76, 0xF3E2C0)), berber=dict(wood=0xA83A34, awn=(0xC9372F, 0xF6EEDD)), kitapci=dict(wood=0x9A5A34, awn=None),
    baharat=dict(wood=0x8E3A2E, awn=(0xB5482E, 0xF3C94E)), kunduraci=dict(wood=0x2F4F5E, awn=None), terzi=dict(wood=0x4F6F8A, awn=(0x5F86A4, 0xF6EEDD)))
LOOK = T | ARCADE
SHOW = {t: globals()[f'show_{t}'] for t in LOOK}
STREET = {t: globals()[f'st_{t}'] for t in T if t != 'cay'} | {'cay': terrace(0xC9372F)}


# ---- the shopfront --------------------------------------------------------------------------------------------------------
def awning(g, x0, x1, c1, c2, z=2.71, out=.92, drop=.40, val=.16):
    """Striped cloth on two folding arms."""
    n = max(5, round((x1 - x0) / .3)) // 2 * 2 + 1
    prof = [(-.12, z), (-out * .55, z - drop * .48), (-out, z - drop)] if g.detail else [(-.12, z), (-out, z - drop)]
    X = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    for i, (a, b) in enumerate(zip(X, X[1:])):
        c, m = c2 if i % 2 else c1, (a + b) / 2
        for (ya, za), (yb, zb) in zip(prof, prof[1:]):
            g.face([(a, yb, zb), (b, yb, zb), (b, ya, za), (a, ya, za)], 'plain', c, nrm=UP, k=1.0)
        low = z - drop - val
        if g.detail:
            for y, s, k in ((-out, -1, .94), (-out + .016, 1, .6)):
                g.face([(a, y, low + .05), (m, y, low), (b, y, low + .05), (b, y, z - drop), (a, y, z - drop)], 'plain', c, nrm=(0, s, 0), k=k)
    c = mix(c1, c2, .5)
    if not g.detail:
        g.face(rect(x0, x1, z - drop - val + .02, z - drop, -out), 'plain', c, k=.94)
        return
    for (ya, za), (yb, zb) in zip(prof, prof[1:]):
        g.face([(x0, yb, zb - .016), (x1, yb, zb - .016), (x1, ya, za - .016), (x0, ya, za - .016)], 'plain', c, nrm=(0, 0, -1), k=.62)
    for x in (x0 + .06, x1 - .06):
        rod(g, (x, -.08, z - .62), (x, -out + .05, z - drop - .03), .016)


def pictures(spans, za, zb):
    """How the painted room is cut over the spans, one picture per 2.2 m, every other one mirrored: (x0, x1, u)."""
    out = []
    for a, b in spans:
        n = max(1, round((b - a) / 2.2))
        for j in range(n):
            p, q = a + (b - a) * j / n, a + (b - a) * (j + 1) / n
            u = 0, min(1, (q - p) / (zb - za) / .93)          # narrow spans show a part of the picture, unsquashed
            out.append((p, q, u[::-1] if len(out) % 2 else u))
    return out


def painted(trade): return f"in_{LOOK[trade].get('room', trade)}"


def room(g, x0, x1, za, zb, yf, yb, trade, spans):
    """Painted interior on the back wall; plain side walls and ceiling."""
    s = f"sw{LOOK[trade]['side']}"
    for p, q, u in pictures([(x0 if a == spans[0][0] else a, x1 if b == spans[-1][1] else b) for a, b in spans], za, zb):
        pic(g, rect(p, q, za, zb, yb), painted(trade), u)
    for x, n in ((x0, 1), (x1, -1)):
        g.face([(x, yf, za), (x, yb, za), (x, yb, zb), (x, yf, zb)], s, nrm=(n, 0, 0), mat='shop', k=[1, .8, .7, .9])
    g.face([(x0, yf, zb), (x1, yf, zb), (x1, yb, zb), (x0, yb, zb)], s, nrm=(0, 0, -1), mat='shop', k=.7)


def front(g, x0, x1, trade, wood, awn, door, y0=0.0):
    """Shopfront between x0 and x1; door: 'l', 'r' or 'c'. Returns its window spans."""
    p, o, dw = .18, T[trade].get('open'), .94
    da = {'l': x0 + p, 'r': x1 - p - dw, 'c': (x0 + x1 - dw) / 2}[door]
    db = da + dw
    bays = [(a, b) for a, b in ((x0 + p, da), (db, x1 - p)) if b - a > .3]
    zr = .80 if o else .52                                   # top of counter or stall riser
    trim, light = mix(wood, 'cream', .22), mix(wood, 'cream', .5 if sum(srgb(wood)) < 1.2 else 0)
    yb = .74
    if not g.detail:
        g.face(rect(x0, x1, FLOOR, HEAD, -.04), JOIN, wood, k=.95)
        g.face(rect(x0 - .04, x1 + .04, HEAD, FRIEZE, -.1), JOIN, wood)
        g.box(x0 - .04, x1 + .04, -.2, 0, FRIEZE - .02, FRIEZE + .1, JOIN, trim, skip='bdlr')
        for q, e, u in pictures(sorted([*bays, (da, db)]), .42, HEAD):
            door_ = abs((q + e) / 2 - (da + db) / 2) < .1
            z = .78 if door_ else zr
            pic(g, rect(q + (.1 if door_ else .04), e - (.1 if door_ else .04), z, HEAD - .06, -.075), f'in_{trade}', u, ((z - .42) / (HEAD - .42), 1), k=.55 if door_ else .72)
        return bays, (da, db)
    for x in (x0, x1 - p):                                    # pilasters
        box(g, x, x + p, -.05, .02, FLOOR, HEAD, wood, .014, skip='btd', cell=JOIN)
        box(g, x - .02, x + p + .02, -.08, 0, FLOOR, .30, wood, .014, skip='bd', cell=JOIN, k=.95)
        box(g, x - .02, x + p + .02, -.08, 0, HEAD - .2, HEAD, trim, .014, skip='bt', cell=JOIN)
    ys = .02
    i0, j0 = len(g.v), len(g.t)
    room(g, x0 + p - .02, x1 - p + .02, .42, HEAD, ys, yb, trade, sorted([*bays, (da, db)]))
    for a, b in bays:
        g.box(a, b, ys + .05, yb, zr - .04, zr, 'plain', mix(wood, 'wood_warm', .6), skip='bdlrf')
        SHOW[trade](g, a + .06, b - .06, zr + (.13 if o else .002), ys + .12, .44)   # open counters slope up
    lit(g, i0, j0)
    for a, b in bays:
        n = max(1, round((b - a) / .95))
        for i in range(n):
            panel(g, a + (b - a) * i / n, a + (b - a) * (i + 1) / n, FLOOR, zr - .05, ys, wood, .08, .03)
        if o:                                                 # sloping counter top with the goods on it
            box(g, a - .016, b + .016, ys - .10, ys + .02, zr - .06, zr + .03, trim, .014, skip='b', cell=JOIN)
            t = max(1, round((b - a) / 1.0))
            for i in range(t):
                q, r = a + (b - a) * i / t, a + (b - a) * (i + 1) / t
                pic(g, [(q, ys + .02, zr + .02), (r, ys + .02, zr + .02), (r, ys + .48, zr + .2), (q, ys + .48, zr + .2)], f'dp_{trade}', (1, 0) if i % 2 else (0, 1))
            continue
        box(g, a - .016, b + .016, ys - .08, ys + .05, zr - .05, zr + .01, trim, .014, skip='b', cell=JOIN)
        m = max(1, round((b - a) / 1.35))
        for i in range(m):
            q, r = a + (b - a) * i / m, a + (b - a) * (i + 1) / m
            sash(g, q, r, zr + .01, 2.26, ys, light, .055, None)
            for s in range(2):
                sash(g, q + (r - q) * s / 2, q + (r - q) * (s + 1) / 2, 2.26, HEAD, ys, light, .045, None)
    yd = .34                                                  # recessed door
    for x, s in ((da, 1), (db, -1)):
        g.face([(x, ys, FLOOR), (x, yd, FLOOR), (x, yd, HEAD), (x, ys, HEAD)], JOIN, wood, nrm=(s, 0, 0), k=[.95, .62, .55, .8])
        if x0 + p + .1 < x < x1 - p - .1:
            y, z = ys if o else ys + .06, zr + .04
            g.face([(x - s * .03, y, z), (x - s * .03, yd, z), (x - s * .03, yd, HEAD), (x - s * .03, y, HEAD)], JOIN, wood, nrm=(-s, 0, 0), k=.7)
            if o:
                g.face(rect(min(x, x - s * .03), max(x, x - s * .03), z, HEAD, ys), JOIN, wood)
    sash(g, da, db, 2.26, HEAD, yd, light, .055, None)
    sash(g, da, db, .74, 2.26, yd, wood, .1, None)
    panel(g, da, db, FLOOR, .74, yd, wood, .1, .03)
    hx = db - .06 if door != 'r' else da + .06
    rod(g, (hx, yd - .05, .95), (hx, yd - .05, 1.3), .016, 'mustard', 5)
    g.face([(da, ys, FLOOR), (db, ys, FLOOR), (db, yd, FLOOR), (da, yd, FLOOR)], 'stone', 'step', nrm=UP)
    box(g, x0 - .04, x1 + .04, -.1, ys, HEAD, FRIEZE, wood, .015, skip='bt', cell=JOIN)
    sweep(g, [(x0 - .057, 0), (x1 + .057, 0)], [(.1, FRIEZE - .05), (.15, FRIEZE - .03), (.21, FRIEZE + .02), (.21, FRIEZE + .07), (0, FRIEZE + .13)], trim, JOIN)
    return bays, (da, db)


SOCKETS = {}


def shop(name, w, trade, look, door, house=False):
    s = T[trade] | (B[trade] if look == 'b' else {})
    x0, x1 = (.2, 3.8) if w == 4 else (.3, w - .3 if not house else 5.7)
    p, dw = .18, .94
    da = {'l': x0 + p, 'r': x1 - p - dw, 'c': (x0 + x1 - dw) / 2}[door]
    spans = [(a, b) for a, b in ((x0 + p, da - .06), (da + dw + .06, x1 - p)) if b - a > .4]
    SOCKETS[name] = dict(board=((x0 + x1) / 2, -.10, BOARD_Z, min(3.0, x1 - x0 - .3)), blade=(x0 / 2, 0, 3.36),
                         goods=[round(min(a for a, _ in spans), 3), round(max(b for _, b in spans), 3)])

    @module(name, 'ground')
    def _(g, wall):
        global spread
        spread = (1.7 if w == 8 else 1.0) * {'pastane': 1.8, 'cay': 1.2, 'firin': 1.25, 'bakkal': 1.15, 'hirdavat': 1.15}.get(trade, 1)
        wood = s['wood']
        hole = [(x0, x1, SKIRT, FRIEZE)]
        if house:
            q = D(6.85, .1, door=1)
            q = dict(q, y=0, x0=q['x'] - q['w'] / 2, x1=q['x'] + q['w'] / 2, z0=q['z'], z1=q['z'] + q['h'])
            hole.append((q['x0'], q['x1'], q['z0'] - .3, q['z1']))
        H.wall(g, 0, w, .45, GF, 0, wall, [h for h in hole if h[3] > .45], step=.8)
        dark = mix(wall, DARK, .38)
        for a, b in ((0, x0), (x1, w)) if not house else ((0, x0), (x1, q['x0'] - (.1 if g.detail else .14)), (q['x1'] + (.1 if g.detail else .14), w)):
            for za, zb in ((SKIRT, -.3), (-.3, .45)):
                g.face(rect(a, b, za, zb, -.045), 'plaster', dark, k=.86 if zb < 0 else [.88, .88, 1, 1])
            g.face([(a, -.045, .45), (b, -.045, .45), (b, 0, .48), (a, 0, .48)], 'plaster', dark, k=1.1)
        for za, zb, k in ((SKIRT, -.35, .84), (-.35, FLOOR, .96)):   # stone under the front
            for i in range(n := 1 if not g.detail else max(1, round((x1 - x0) / 1.8))):
                g.face(rect(x0 - .03 + (x1 - x0 + .06) * i / n, x0 - .03 + (x1 - x0 + .06) * (i + 1) / n, za, zb, -.1), 'stone', 'step', k=k)
        if g.detail:
            g.face([(x0 - .03, -.1, FLOOR), (x1 + .03, -.1, FLOOR), (x1 + .03, .02, FLOOR), (x0 - .03, .02, FLOOR)], 'stone', 'step', nrm=UP, k=1.12)
            for x, n in ((x0 - .03, -1), (x1 + .03, 1)):
                g.face([(x, -.1, SKIRT), (x, 0, SKIRT), (x, 0, FLOOR), (x, -.1, FLOOR)], 'stone', 'step', nrm=(n, 0, 0), k=.85)
        if house:
            a, b, za, zb, trim = q['x0'], q['x1'], q['z0'], q['z1'], H.TRIMS['L'][0]
            if g.detail:
                H.door(g, q, dict(col=wall, trim=trim, wood='wood_mid'))
            else:
                g.face(rect(a - .14, b + .14, za, zb + .14, -.035), 'plain', trim)
                g.face(rect(a, b, za, zb, -.07), 'door1', 'wood_mid', uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
            g.box(q['x0'] - .15, q['x1'] + .15, -.12, 0, SKIRT, .08, 'stone', 'step', skip='bd', ch=.015)
        front(g, x0, x1, trade, wood, s['awn'], door)
        if s['awn']:
            awning(g, x0, x1, *s['awn'])
        if trade == 'berber':
            pole(g, da - .09 if door == 'r' else da + dw + .09 if door == 'l' else x0 + .09, -.17, 1.35)
        for a, b in spans:
            STREET[trade](g, a, b, mix(wood, 'wood_warm', .15))


W8 = 'bakkal manav firin lokanta kahve kitapci antikaci giyim eczane hali'.split()
for _i, _t in enumerate(T):
    shop(f'P_sh_w4_{_t}_a', 4, _t, 'a', 'rl'[_i % 2])
    shop(f'P_sh_w6_{_t}_a', 6, _t, 'a', 'crl'[_i % 3])
    if _t in B:
        shop(f'P_sh_w4_{_t}_b', 4, _t, 'b', 'lr'[_i % 2])
        shop(f'P_sh_w6_{_t}_b', 6, _t, 'b', 'rlc'[_i % 3])
    if _t in W8:
        shop(f'P_sh_w8_{_t}_a', 8, _t, 'a', 'c' if W8.index(_t) % 2 else 'l', house=W8.index(_t) % 2 == 0)


# ---- arcade windows ---------------------------------------------------------------------------------------------------------
def window(trade, w):
    @module(f'P_win_{trade}_w{w}', 'ground')
    def _(g, wall):
        global spread
        spread = 1.0
        c, h = 0x35333B, 2.6
        if not g.detail:
            g.face(rect(0, w, 0, h, 0), JOIN, c)
            n = max(1, round(w / 2.1))
            for i in range(n):
                pic(g, rect(w * i / n + .06, w * (i + 1) / n - .06, .12, h - .06, -.035), painted(trade), (1, 0) if i % 2 else (0, 1), k=.78)
            return
        n = max(1, round(w / 1.6))
        i0, j0 = len(g.v), len(g.t)
        room(g, .03, w - .03, .1, h - .04, .03, .48, trade, [(.03, w - .03)])
        g.face([(.03, .03, .16), (w - .03, .03, .16), (w - .03, .48, .16), (.03, .48, .16)], 'plain', mix(LOOK[trade]['wood'], 'wood_warm', .5), nrm=UP)
        SHOW[trade](g, .1, w - .1, .162, .06, .38)
        lit(g, i0, j0)
        for i in range(n):
            sash(g, w * i / n, w * (i + 1) / n, 0, h, -.03, c, .06, None)
        g.face(rect(.06, w - .06, .06, .16, .025), 'plain', c, k=.8)


for _t in T:
    for _w in (2, 3, 4):
        window(_t, _w)
for _n in 'tasarim_3 tasarim_5 kitapci_5 kahve_5 dondurma_5 balikci_5 plakci_5 antikaci_5 gitar_5 davul_5 saz_5 gitar_2'.split():      # touch_windows.py
    window(*(int(v) if v.isdigit() else v for v in _n.split('_')))


# ---- name boards --------------------------------------------------------------------------------------------------------------
def fascia(name):
    @module(f'P_fa_{name}', 'prop')
    def _(g, wall):
        px = shop_art.board_width(name)
        hw, hh, y = 1.5, .275, -.045
        m = 2 * hh / shop_art.BOARD_H                         # metres per atlas pixel
        end = shop_art.END                                    # rim, one stretched pixel of plain field, lettering
        text = min((px - 2 * end) * m, 2 * hw - 2 * end * m)
        stops = [(-hw, 3), (-hw + (end - 2) * m, end - 2), (-text / 2, end - 1), (text / 2, px - end + 1), (hw - (end - 2) * m, px - end + 2), (hw, px - 3)]
        for (a, p), (b, q) in zip(stops, stops[1:]):
            pic(g, rect(a, b, -hh, hh, y), f'fa_{name}', ((p - 3) / (px - 6), (q - 3) / (px - 6)))
        if g.detail:
            rim = shop_art.PAL[shop_art.NAMES[name][2]][1]
            g.box(-hw, hw, y, 0, -hh, hh, 'plain', srgb(sum(round(v * 255) << s for v, s in zip(rim, (16, 8, 0)))), skip='fb', k=.8)


for _n in shop_art.NAMES:
    fascia(_n)


# ---- hanging signs -------------------------------------------------------------------------------------------------------------
def blade(trade):
    b = T[trade]['blade']
    rim = P.RIM[b] if isinstance(b, int) else srgb(sum(round(v * 255) << s for v, s in zip(shop_art.BLADES[b][1], (16, 8, 0))))
    cell, mat = (f'blade{b}', 'glass') if isinstance(b, int) else (f'bl_{b}', 'shop')

    @module(f'P_bl_{trade}', 'prop')
    def _(g, wall):
        y0, y1, z0, z1, t = -.14, -.98, -.74, -.11, .035        # a .84 x .63 board across the pavement, hung from an arm
        uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
        for s in (-1, 1):
            a, b_ = (y0, y1) if s < 0 else (y1, y0)
            g.face([(s * t, a, z0), (s * t, b_, z0), (s * t, b_, z1), (s * t, a, z1)], cell, uv=uv, nrm=(s, 0, 0), mat=mat)
        if not g.detail:
            g.face(rect(-t, t, z0, z1, y1), 'plain', rim)
            return
        f = .035
        for a, b_, c, d in ((y1 - f, y0 + f, z1 - .01, z1 + f), (y1 - f, y0 + f, z0 - f, z0 + .01), (y1 - f, y1 + .01, z0 + .01, z1 - .01), (y0 - .01, y0 + f, z0 + .01, z1 - .01)):
            g.box(-t - .018, t + .018, a, b_, c, d, 'plain', rim, ch=.01)
        g.tube([(0, 0, 0), (0, -1.04, 0)], .02, 6, 'plain', 'iron', caps=True)
        g.tube([(0, -.01, -.26), (0, -.05, -.12), (0, -.13, -.05), (0, -.3, -.01)], .014, 5, 'plain', 'iron')
        g.box(-.045, .045, -.02, 0, -.32, .07, 'plain', 'iron', ch=.008, skip='b')
        P.blob(g, (0, -1.06, 0), .036, 'iron', 6, 4)
        for y in (y0 - .16, y1 + .16):
            g.box(-.014, .014, y - .014, y + .014, z1 + f, .0, 'plain', 'iron', skip='td')


for _t in T:
    blade(_t)

# ---- which trade a name goes with -----------------------------------------------------------------------------------------------
_OF = dict(
    bakkal='bakkal market sarkuteri tursucu zeytinci peynirci koy_urunleri uc_kardesler gazozcu bufe', manav='manav', firin='firin borekci simitci pideci lahmacun gozlemeci',
    pastane='pastane baklavaci kunefeci muhallebici tatlici', kasap='kasap', balikci='balikci', lokanta='lokanta balik_lokantasi corbaci esnaf_lokantasi iskembeci kofteci manti_evi meyhane midyeci pilavci ocakbasi',
    doner='donerci kebap kokorecci cig_kofteci', kahve='kuru_kahveci sen_kahve bozaci salepci', cay='cay_ocagi cinaralti kiraathane', berber='berber erkek_kuaforu', kuafor='kuafor', terzi='terzi tuhafiye yorganci manifatura',
    kitapci='kitapci sahaf kirtasiye', eczane='eczane', baharat='baharat aktar kuruyemis', cicekci='cicekci fidanlik lale_cicek', kunduraci='kunduraci ayakkabici cantaci', hirdavat='hirdavat anahtarci nalbur',
    saatci='saatci', antikaci='antikaci bakirci zuccaciye hediyelik', oyuncakci='oyuncakci', elektronik='elektronik', hali='hali', giyim='kuru_temizleme', dondurma='dondurma', plakci='plakci')
TRADE_OF = {n: t for t, ns in _OF.items() for n in ns.split()}
TRADE_OF = {n: TRADE_OF.get(n) for n in shop_art.NAMES}        # None: emlak, gozlukcu, kuyumcu, ...
