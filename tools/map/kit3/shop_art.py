"""python tools/map/kit3/shop_art.py [cell-prefix ...]
Paints the shops' own atlas in the brushwork of the pilot's textures.py: public/map/kit3_shop.webp and its night glow
kit3_shop_glow.webp (half size). With arguments only those cells are painted, as PNG into $TEX_OUT.

Cells (LAYOUT, in core.CELLS form):
  in_<trade>  the room behind the shop window, 2.1 x 2.25 m, from .35 m above the floor up
  dp_<trade>  a row of the trade's goods, 1 x .5 m: display trays, and the window goods of the far version
  bl_<icon>   hanging signs the pilot atlas does not have, 4:3
  fa_<name>   name boards, .55 m high; only as wide as the name needs: the ends are plain, shops.py stretches them
  sw<i>       flat colours that glow at night, for whatever stands in a lit window
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pilot'))
import textures as T
from textures import ATLAS, CREAMF, CREAMY, DGREEN, GOLD, INK, MUSTARD, NAVY, OXBLOOD, PARCH, TEALC, Canvas, Pen, lite, mix, oval, rect, rgb, shade, spline, step, vary

OUT = Path(__file__).resolve().parents[3] / 'public/map'
TRADES = ('bakkal manav firin pastane kasap balikci lokanta doner kahve cay berber kuafor terzi kitapci eczane baharat cicekci '
          'kunduraci hirdavat saatci antikaci oyuncakci elektronik hali giyim dondurma plakci').split()
ROOMS = [*TRADES, 'tasarim', 'muzik']                        # the last two only have arcade windows
SWATCH = (0xF6EEDD, 0xE8D3A8, 0xF3C94E, 0xEE9A3C, 0xE4652F, 0xC9372F, 0x8E2732, 0xE98C98, 0xF2B9B4, 0xB98AC6, 0x6B559E, 0x31406F,
          0x4676B4, 0x86BDD8, 0x4FAFA2, 0x23706F, 0x3E8B4F, 0x86B650, 0xC4D477, 0xD39B62, 0xA9683B, 0x74452C, 0x45302C, 0x9BA3AB)

# ---- small brushes ------------------------------------------------------------------------------------------------------
SUNNY = ((.88, .42, .28), (.95, .72, .34), (.58, .70, .40), (.82, .36, .38), (.93, .84, .64), (.42, .60, .70))


def pick(c, cols): return vary(cols[c.g.integers(len(cols))], c.g, .06, .02)


def room(c, wall, floor=(.50, .33, .25), glow=(1, .86, .58), at=(.5, .42), k=.55):
    """Back wall in its own colour, lamplight on it, a strip of floor, dark corners."""
    W, H = c.w, c.h
    y, x = np.mgrid[0:H, 0:W].astype('f4') / W
    c.a[:] = shade(wall, .30)
    c.put(np.exp(-(((x - at[0]) / .52) ** 2 + ((y - at[1]) / .50) ** 2)) * k, 0, 0, mix(lite(wall, .55), glow, .45))
    c.wash(40, 380, 170, .1, .6, .05, .02, .4, soft=.95)
    c.form(rect(-9, H * .93, W + 9, H + 9), floor, 0, grad=.3, strokes=6, sang=0)
    c.shadow(rect(0, H * .90, W, H * .93), 0, 0, 14, .45, (.2, .12, .18))


def tiles(c, col, grout, n=9, y1=1.0, x0=0.0, x1=1.0):
    """Glazed wall tiles."""
    s = c.w / n
    for j in range(int(c.h * y1 / s) + 1):
        for i in range(int(x0 * n), int(math.ceil(x1 * n))):
            q = rect(i * s + 2, j * s + 2, (i + 1) * s - 2, (j + 1) * s - 2, 4)
            c.form(q, vary(col, c.g, .04, .015), 7, .30, .22, alpha=.8)
    c.put(np.zeros((1, 1), 'f4'), 0, 0, grout)


def board(c, x0, x1, y, col=(.66, .43, .30), t=13):
    c.shadow(rect(x0, y + t * .6, x1, y + t * 1.6), 0, 9, 9, .5, (.22, .13, .18))
    c.form(rect(x0, y, x1, y + t), col, 5, .45, .4, strokes=2, sang=0)


def row(c, x0, x1, y, fn, gap=(3, 11), col=(.66, .43, .30), t=13, shelf=True):
    """A shelf from x0 to x1 at height y, filled by fn(c, x, y) -> width."""
    x = x0 + c.g.uniform(3, 10)
    while x < x1 - 14:
        x += fn(c, x, y) + c.g.uniform(*gap)
    if shelf:
        board(c, x0, x1, y, col, t)


def lamp(c, x, y, col=(.30, .50, .46), s=1.0):
    W = c.w
    yy, xx = np.mgrid[0:c.h, 0:c.w].astype('f4')
    c.put(np.exp(-(((xx - x) / (120 * s)) ** 2 + ((yy - y - 40 * s) / (95 * s)) ** 2)) * .55, 0, 0, (1, .88, .60))
    c.line([(x, -4), (x, y - 26 * s)], 4, (.24, .18, .22), curve=False)
    c.form([(x - 40 * s, y + 4), (x - 15 * s, y - 28 * s), (x + 15 * s, y - 28 * s), (x + 40 * s, y + 4)], col, 8, .4, .3)
    c.form(oval(x, y + 6, 19 * s, 9 * s), (1, .96, .78), 0)


def counter(c, x0, x1, y, col, top=None, panels=3, y1=None):
    y1 = c.h * .95 if y1 is None else y1
    c.shadow(rect(x0, y, x1, y1), 0, 0, 16, .45, (.2, .12, .18))
    c.form(rect(x0, y, x1, y1), col, 8, .2, .35, .25, strokes=6, sang=0)
    w = (x1 - x0) / panels
    for i in range(panels):
        c.form(rect(x0 + w * i + 10, y + 26, x0 + w * (i + 1) - 10, y1 - 12, 4), shade(col, .22), 7, .1, .45)
        c.form(rect(x0 + w * i + 17, y + 33, x0 + w * (i + 1) - 17, y1 - 19, 3), lite(col, .08), 6, .35, .2)
    c.form(rect(x0 - 8, y - 6, x1 + 8, y + 11, 3), top or lite(col, .35), 5, .5, .4)


def picture(c, x, y, w, h, frame, field, fn=None):
    c.shadow(rect(x, y, x + w, y + h), 3, 7, 7, .4, (.2, .12, .18))
    c.form(rect(x, y, x + w, y + h), frame, 5, .45, .4)
    c.form(rect(x + 8, y + 8, x + w - 8, y + h - 8), field, 4, .1, .2, .1)
    if fn:
        fn(x + w / 2, y + h / 2)


def ball(c, x, y, r, col, sq=.95):
    c.shadow(oval(x, y, r, r * sq), 1, 4, 5, .4, (.25, .10, .14))
    c.form(oval(x, y, r, r * sq), col, r * .8, .28, .42, .12, 60)
    c.dab(x - r * .3, y - r * .38, -.5, r * .7, r * .32, lite(col, .75), .6)


# ---- things on shelves: f(c, x, y) stands on y, starts at x, returns its width ---------------------------------------------------
def jar(c, x, y, s=1.0, cols=SUNNY, label=True):
    w, h = c.g.uniform(34, 44) * s, c.g.uniform(54, 74) * s
    col = pick(c, cols)
    c.form(rect(x, y - h, x + w, y, 9 * s), col, 9, .3, .4, .2)
    c.form(rect(x + 3, y - h - 8 * s, x + w - 3, y - h + 5, 3), pick(c, ((.86, .74, .58), (.72, .22, .18), (.90, .84, .74))), 4, .3, .3)
    if label:
        c.form(rect(x + 5, y - h * .62, x + w - 5, y - h * .28, 2), (.98, .92, .78), 0, alpha=.85)
    c.dab(x + w * .22, y - h * .55, 1.57, h * .7, 5, (1, .98, .9), .5)
    return w


def bottle(c, x, y, s=1.0, cols=((.26, .46, .32), (.55, .22, .18), (.80, .58, .26), (.40, .58, .66))):
    w, h = c.g.uniform(20, 26) * s, c.g.uniform(78, 98) * s
    col, m = pick(c, cols), x + w / 2
    c.form([(m - w * .16, y - h), (m + w * .16, y - h), (m + w * .18, y - h * .66), (x + w, y - h * .5), (x + w, y), (x, y), (x, y - h * .5), (m - w * .18, y - h * .66)], col, 7, .4, .4)
    c.form(rect(x + 2, y - h * .38, x + w - 2, y - h * .14), (.97, .90, .74), 0, alpha=.85)
    c.form(rect(m - w * .2, y - h - 5, m + w * .2, y - h + 5), (.78, .24, .20), 2)
    return w


def tin(c, x, y, s=1.0, cols=SUNNY):
    w, h = c.g.uniform(34, 46) * s, c.g.uniform(36, 52) * s
    col = pick(c, cols)
    for k in range(c.g.integers(1, 3)):
        c.form(rect(x, y - h * (k + 1), x + w, y - h * k - 1, 3), col, 9, .35, .4)
        c.form(rect(x, y - h * (k + .72), x + w, y - h * (k + .3)), (.97, .91, .78), 0, alpha=.8)
        c.form(oval(x + w / 2, y - h * (k + .5), 6 * s), shade(col, .2), 0)
    return w


def carton(c, x, y, s=1.0, cols=SUNNY):
    w, h = c.g.uniform(28, 46) * s, c.g.uniform(46, 78) * s
    col = pick(c, cols)
    c.form(rect(x, y - h, x + w, y, 2), col, 6, .35, .35, .1)
    c.form(rect(x + 5, y - h * .8, x + w - 5, y - h * .52), lite(col, .7, (1, 1, .97)), 0, alpha=.9)
    c.form(rect(x + 5, y - h * .38, x + w - 5, y - h * .3), shade(col, .3), 0, alpha=.8)
    return w


def book(c, x, y, s=1.0):
    w, h = c.g.uniform(11, 20) * s, c.g.uniform(56, 80) * s
    col = pick(c, ((.66, .20, .19), (.20, .36, .44), (.88, .66, .30), (.28, .44, .30), (.90, .82, .64), (.40, .26, .40), (.80, .44, .24)))
    lean = c.g.uniform() < .08
    d = 9 if lean else 0
    c.form([(x + d, y - h), (x + d + w, y - h), (x + w, y), (x, y)], col, 4, .4, .45)
    c.line([(x + d * .8 + 2, y - h * .8), (x + d * .8 + w - 2, y - h * .8)], 3, lite(col, .7), .8, False)
    c.line([(x + d * .2 + 2, y - h * .2), (x + d * .2 + w - 2, y - h * .2)], 3, lite(col, .7), .8, False)
    return w + d - 4


def loaf(c, x, y, s=1.0):
    w, h = c.g.uniform(66, 90) * s, c.g.uniform(34, 44) * s
    col = vary((.88, .58, .28), c.g, .06, .03)
    c.form(spline([(x, y - h * .3), (x + w * .14, y - h * .85), (x + w * .5, y - h), (x + w * .86, y - h * .85), (x + w, y - h * .3), (x + w * .85, y), (x + w * .15, y)]), col, 13, .35, .45, .2)
    for q in (.3, .5, .7):
        c.line([(x + w * q - 6, y - h * .84), (x + w * q + 5, y - h * .5)], [2, 7, 2], (.98, .85, .60), .85)
    return w


def shoe(c, x, y, s=1.0, col=None):
    col = pick(c, ((.46, .25, .16), (.72, .40, .20), (.20, .17, .20), (.66, .20, .18), (.24, .36, .50))) if col is None else col
    w, h = 62 * s, 34 * s
    boot = c.g.uniform() < .3
    t = 1.9 if boot else 1.0
    P = lambda q: [(x + a * w, y - b * h) for a, b in q]
    c.form(P([(.02, .12), (.0, 1.0 * t), (.32, 1.02 * t), (.42, .72), (.72, .55), (.96, .38), (1.0, .12)]), col, 8, .45, .45, strokes=2)
    c.form(P([(0, .14), (1.02, .14), (1.02, 0), (.40, 0), (.36, .06), (.30, 0), (0, 0)]), (.16, .11, .12), 0)
    c.line(P([(.40, .80), (.52, .58)]), [3, 4], (.95, .88, .72), .8, False)
    return w


def glassful(c, x, y, s=1.0):
    w, h = 24 * s, 40 * s
    m = x + w / 2
    out = [(m - w * .46, y - h), (m + w * .46, y - h), (m + w * .28, y - h * .45), (m + w * .42, y - h * .1), (m + w * .2, y), (m - w * .2, y), (m - w * .42, y - h * .1), (m - w * .28, y - h * .45)]
    c.form(out, (.90, .92, .90), 4, .3, .3, alpha=.8)
    c.form([(a, max(b, y - h * .78)) for a, b in out], (.74, .24, .10), 5, .4, .4)
    return w


def vase(c, x, y, s=1.0, cols=((.24, .46, .62), (.80, .52, .26), (.62, .24, .20), (.92, .86, .74), (.30, .52, .44))):
    w, h = c.g.uniform(34, 46) * s, c.g.uniform(56, 82) * s
    col, m = pick(c, cols), x + w / 2
    c.form(spline([(m - w * .22, y - h), (m + w * .22, y - h), (m + w * .12, y - h * .78), (m + w * .5, y - h * .45), (m + w * .3, y - 2), (m - w * .3, y - 2), (m - w * .5, y - h * .45), (m - w * .12, y - h * .78)], n=5), col, 10, .45, .45)
    c.line([(m - w * .42, y - h * .5), (m, y - h * .44), (m + w * .42, y - h * .5)], 4, lite(col, .6), .8)
    return w


def paint(c, x, y, s=1.0):
    w, h = 40 * s, 40 * s
    col = pick(c, ((.86, .30, .24), (.94, .74, .28), (.28, .52, .72), (.40, .64, .38), (.90, .50, .24)))
    c.form(rect(x, y - h, x + w, y, 3), (.78, .79, .80), 9, .4, .45)
    c.form(rect(x, y - h * .74, x + w, y - h * .22), col, 7, .3, .35)
    c.form(oval(x + w / 2, y - h, w / 2, 5), (.62, .63, .66), 0)
    c.line(oval(x + w / 2, y - h * .8, w * .48, h * .5, 190, 350, 10), 2.5, (.50, .50, .54), .8)
    return w


def toy(c, x, y, s=1.0, kind=None):
    kind = c.g.integers(4) if kind is None else kind
    if kind == 0:                                            # teddy bear
        col = pick(c, ((.72, .46, .26), (.90, .74, .52), (.86, .52, .56)))
        for a, b, r in ((14, 74, 9), (42, 74, 9), (12, 14, 11), (44, 14, 11), (4, 36, 9), (52, 36, 9)):
            c.form(oval(x + a * s, y - b * s, r * s), col, 6, .3, .4)
        c.form(oval(x + 28 * s, y - 28 * s, 22 * s, 25 * s), col, 12, .35, .4)
        c.form(oval(x + 28 * s, y - 60 * s, 19 * s, 17 * s), lite(col, .1), 10, .35, .4)
        c.form(oval(x + 28 * s, y - 55 * s, 9 * s, 7 * s), lite(col, .6), 0)
        for a in (21, 35, 28):
            c.form(oval(x + a * s, y - (57 if a == 28 else 65) * s, 2.8 * s), (.16, .10, .12), 0)
        return 56 * s
    if kind == 1:                                            # ball
        r = 26 * s
        cols = ((.88, .26, .22), (.97, .82, .34), (.26, .52, .76))
        ball(c, x + r, y - r, r, cols[0])
        for q in (0, 1):
            c.form(oval(x + r, y - r, r * .92, r * .92, a0=q * 180 + 20, a1=q * 180 + 100, n=14).tolist() + [(x + r, y - r)], cols[1 + q], 5, .3, .3)
        c.form(oval(x + r, y - r, 5 * s), (.98, .95, .88), 0)
        return 2 * r
    if kind == 2:                                            # car
        col = pick(c, ((.86, .24, .20), (.24, .52, .74), (.95, .74, .26)))
        c.form([(x, y - 10 * s), (x, y - 27 * s), (x + 16 * s, y - 30 * s), (x + 24 * s, y - 46 * s), (x + 50 * s, y - 46 * s), (x + 60 * s, y - 29 * s), (x + 74 * s, y - 25 * s), (x + 74 * s, y - 10 * s)], col, 8, .45, .4)
        c.form([(x + 22 * s, y - 30 * s), (x + 28 * s, y - 41 * s), (x + 47 * s, y - 41 * s), (x + 54 * s, y - 30 * s)], (.72, .88, .92), 3, .3, .2)
        for a in (17, 57):
            c.form(oval(x + a * s, y - 10 * s, 10 * s), (.18, .15, .18), 4, .4, 0)
            c.form(oval(x + a * s, y - 10 * s, 4 * s), (.90, .86, .76), 0)
        return 74 * s
    for j, n in enumerate((3, 2, 1)):                        # building blocks
        for i in range(n):
            q = x + (i * 24 + j * 12) * s
            c.form(rect(q, y - (j + 1) * 23 * s, q + 23 * s, y - j * 23 * s - 1, 2), pick(c, ((.88, .30, .24), (.96, .78, .30), (.32, .60, .74), (.42, .66, .38))), 5, .45, .4)
    return 71 * s


def cloth(c, x, y, s=1.0, cols=((.78, .30, .28), (.30, .46, .62), (.90, .76, .46), (.44, .58, .42), (.84, .58, .58), (.52, .36, .54))):
    """Bolt of cloth, end to the front."""
    r = c.g.uniform(17, 23) * s
    col = pick(c, cols)
    ball(c, x + r, y - r, r, col, 1)
    c.line([(x + r + math.cos(t) * r * (.75 - t * .045), y - r + math.sin(t) * r * (.75 - t * .045)) for t in np.linspace(0, 12, 30)], 2.4, lite(col, .55), .8)
    return 2 * r


def folded(c, x, y, s=1.0):
    w, n = 58 * s, c.g.integers(3, 6)
    for i in range(n):
        col = pick(c, ((.86, .44, .36), (.94, .86, .70), (.36, .54, .62), (.56, .66, .48), (.88, .70, .40), (.30, .30, .40)))
        c.form(rect(x + c.g.uniform(0, 3), y - (i + 1) * 13 * s, x + w - c.g.uniform(0, 3), y - i * 13 * s, 5 * s), col, 6, .4, .45)
    return w


def cup(c, x, y, s=1.0, cols=((.97, .92, .82), (.86, .38, .32), (.50, .70, .74))):
    w, h = 38 * s, 30 * s
    col = pick(c, cols)
    c.line(oval(x + w, y - h * .55, 9 * s, 10 * s, -90, 90, 10), 5 * s, shade(col, .2))
    c.form(spline([(x, y - h), (x + w, y - h), (x + w * .8, y - 4), (x + w * .2, y - 4)], n=4), col, 8, .3, .4)
    return w + 9 * s


def cake(c, x, y, s=1.0, tiers=1):
    w = 74 * s
    col = pick(c, ((.97, .80, .80), (.98, .93, .82), (.50, .28, .20), (.96, .84, .58)))
    for t in range(tiers):
        q, h = w * (1 - .28 * t), 34 * s
        a, b = x + (w - q) / 2, y - t * h
        c.form(rect(a, b - h, a + q, b, 6), col, 10, .35, .35)
        drip = lite(col, .8) if rgb(col).mean() < .6 else (.86, .34, .38)
        c.form(np.vstack([[(a, b - h - 4), (a + q, b - h - 4)], [(a + q - i * q / 8, b - h + (13 if i % 2 else 5) * s) for i in range(9)]]), drip, 4, .3, .3)
    c.form(rect(x - 6, y - 4, x + w + 6, y + 3, 3), (.95, .93, .90), 3)
    b = y - tiers * 34 * s
    for i in range(3):
        ball(c, x + w / 2 + (i - 1) * w * .16, b - 7 * s, 6 * s, (.84, .16, .18))
    return w + 8


def garment(c, x, y, s=1.0, col=None, kind=None):
    """Hangs with its shoulders at y."""
    kind = c.g.integers(3) if kind is None else kind
    col = pick(c, ((.34, .40, .52), (.80, .34, .30), (.93, .87, .74), (.50, .58, .42), (.88, .64, .36), (.48, .32, .30), (.84, .56, .60))) if col is None else col
    w, h = 74 * s, (150 if kind == 2 else 112) * s
    m = x + w / 2
    c.line([(m, y - 18 * s), (m + 6 * s, y - 12 * s), (m, y - 5 * s)], 3, (.40, .36, .38))
    if kind == 2:                                            # dress
        p = [(m - 14 * s, y - 2), (m + 14 * s, y - 2), (m + 25 * s, y + 8 * s), (m + 15 * s, y + h * .38), (x + w, y + h), (x, y + h), (m - 15 * s, y + h * .38), (m - 25 * s, y + 8 * s)]
    else:
        p = [(m - 12 * s, y - 2), (m + 12 * s, y - 2), (m + 27 * s, y + 7 * s), (x + w, y + h * .75), (x + w - 14 * s, y + h * .78), (m + 21 * s, y + h * .4), (m + 23 * s, y + h), (m - 23 * s, y + h),
             (m - 21 * s, y + h * .4), (x + 14 * s, y + h * .78), (x, y + h * .75), (m - 27 * s, y + 7 * s)]
    c.shadow(p, 4, 7, 7, .35, (.2, .12, .18))
    c.form(p, col, 10, .35, .45, .12, strokes=5, sang=1.5)
    if kind == 1:                                            # jacket
        c.form([(m - 9 * s, y), (m + 9 * s, y), (m, y + 42 * s)], (.96, .92, .84), 0)
        c.line([(m, y + 6 * s), (m, y + 36 * s)], [5, 7], (.74, .22, .20), curve=False)
        c.line([(m - 11 * s, y), (m, y + 44 * s), (m, y + h)], 3, shade(col, .5), .9, False)
        c.line([(m + 11 * s, y), (m, y + 44 * s)], 3, lite(col, .4), .9, False)
    return w * .8


def bloomers(c, x, y, s=1.0, col=None):
    """Bucket of cut flowers."""
    w, h = 54 * s, 46 * s
    col = pick(c, ((.86, .22, .26), (.97, .80, .34), (.94, .60, .68), (.97, .94, .88), (.66, .44, .74), (.94, .52, .24))) if col is None else col
    m = x + w / 2
    for i in range(12):
        a, b = m + c.g.normal(0, 17 * s), y - h - c.g.uniform(8, 44) * s
        T.sprig(c, m + (a - m) * .4, y - h + 6, a, b, 13 * s, vary((.32, .52, .28), c.g, .1, .04))
    for i in range(9):
        a, b = m + c.g.normal(0, 18 * s), y - h - c.g.uniform(16, 54) * s
        r = c.g.uniform(8, 11) * s
        for q in range(5):
            t = q * 1.2566 + i
            c.form(oval(a + math.cos(t) * r * .7, b + math.sin(t) * r * .7, r * .62), vary(col, c.g, .05, .02), 4, .35, .35)
        c.form(oval(a, b, r * .38), (.98, .84, .40) if rgb(col)[2] > .4 else (.99, .92, .70), 0)
    c.form([(x, y - h), (x + w, y - h), (x + w * .86, y), (x + w * .14, y)], pick(c, ((.62, .68, .72), (.34, .56, .56), (.86, .82, .74))), 9, .4, .4)
    return w


def fish(c, x, y, l=80, rot=0, col=None):
    col = pick(c, ((.56, .68, .76), (.46, .60, .72), (.86, .56, .46), (.66, .74, .74))) if col is None else col
    a, b = math.cos(rot), math.sin(rot)
    P = lambda q: [(x + (u * a - v * b) * l, y + (u * b + v * a) * l) for u, v in q]
    body = P([(0, 0), (.12, -.12), (.36, -.17), (.62, -.10), (.78, -.02), (1.0, -.15), (.95, 0), (1.0, .15), (.78, .03), (.62, .10), (.36, .16), (.12, .10)])
    c.shadow(body, 2, 5, 5, .35, (.16, .16, .28))
    c.form(spline(body, n=4), col, 8, .5, .3, .2)
    c.form(spline(P([(.06, .03), (.36, .15), (.70, .05), (.36, .06)]), n=4), (.95, .95, .92), 0, alpha=.75)
    c.form(P(oval(.13, -.03, .024, n=8)), (.12, .10, .16), 0)
    c.line(P([(.22, -.11), (.26, 0), (.22, .09)]), 2.5, shade(col, .4), .8)
    return l


def clock(c, x, y, r, col=(.72, .46, .22)):
    c.shadow(oval(x, y, r), 3, 6, 6, .4, (.2, .10, .14))
    c.form(oval(x, y, r), col, 8, .5, .4)
    c.form(oval(x, y, r * .78), (.98, .94, .82), 5, .1, .3)
    for q in range(12):
        t = q * math.pi / 6
        c.form(oval(x + math.cos(t) * r * .62, y + math.sin(t) * r * .62, r * (.06 if q % 3 else .09)), INK, 0)
    t = c.g.uniform(0, 6.28)
    c.line([(x, y), (x + math.cos(t) * r * .36, y + math.sin(t) * r * .36)], 5, INK, curve=False)
    c.line([(x, y), (x + math.cos(t * 3) * r * .54, y + math.sin(t * 3) * r * .54)], 3.4, INK, curve=False)


def rug(c, x0, y0, x1, y1, cols):
    """Hanging rug: nested borders, a diamond field, fringes."""
    c.shadow(rect(x0, y0, x1, y1), 4, 8, 9, .45, (.2, .10, .14))
    w = x1 - x0
    for i in range(5):
        d = w * (.0, .06, .12, .17, .20)[i]
        c.form(rect(x0 + d, y0 + d, x1 - d, y1 - d), cols[i % len(cols)], 0 if i else 6, .3, .3)
    mx, n = (x0 + x1) / 2, max(1, round((y1 - y0) / w * 1.25))
    h = (y1 - y0 - w * .42) / n
    for i in range(n):
        yy = y0 + w * .21 + h * (i + .5)
        for k, col in ((.29, cols[1]), (.20, cols[2]), (.11, cols[0]), (.05, cols[3 % len(cols)])):
            c.form([(mx, yy - h * k * 1.65), (mx + w * k, yy), (mx, yy + h * k * 1.65), (mx - w * k, yy)], cols[2] if k == .29 and cols[1] == cols[0] else col, 0)
    for i in range(int((y1 - y0) / 16)):
        for a in (x0 + w * .09, x1 - w * .09):
            c.form(oval(a, y0 + 14 + i * 16, 4), cols[(i + 2) % len(cols)], 0)
    c.wash(30, 60, 16, 1.57, .1, .06, .02, .35, box=(x0 + 6, y0 + 6, x1 - 6, y1 - 6))
    for i in range(int(w / 9)):
        c.line([(x0 + 5 + i * 9, y1), (x0 + 5 + i * 9, y1 + 13)], 3, (.93, .86, .70), .9, False)


def potted(c, x, y, s=1.0, n=14):
    for i in range(n):
        a = c.g.uniform(-2.8, -.34)
        l = c.g.uniform(40, 76) * s
        T.sprig(c, x, y - 34 * s, x + math.cos(a) * l, y - 34 * s + math.sin(a) * l, 20 * s, mix((.22, .42, .26), (.54, .74, .36), i / n))
    c.form([(x - 24 * s, y - 38 * s), (x + 24 * s, y - 38 * s), (x + 17 * s, y), (x - 17 * s, y)], (.78, .44, .30), 9, .4, .4)
    return 50 * s


def scales(c, x, y, s=1.0):
    c.form([(x - 30 * s, y), (x + 30 * s, y), (x + 20 * s, y - 34 * s), (x - 20 * s, y - 34 * s)], (.80, .28, .22), 8, .4, .4)
    c.form(oval(x, y - 17 * s, 13 * s), (.98, .95, .86), 3)
    c.line([(x, y - 17 * s), (x + 7 * s, y - 24 * s)], 3, INK, curve=False)
    c.form([(x - 42 * s, y - 48 * s), (x + 42 * s, y - 48 * s), (x + 26 * s, y - 35 * s), (x - 26 * s, y - 35 * s)], (.82, .84, .86), 5, .5, .4)


def table(c, x, y, s=1.0, col=(.80, .24, .20)):
    c.line([(x, y), (x, y + 80 * s)], 9 * s, (.36, .22, .18), curve=False)
    c.form([(x - 52 * s, y - 6 * s), (x + 52 * s, y - 6 * s), (x + 58 * s, y + 22 * s), (x - 58 * s, y + 22 * s)], (.97, .92, .82), 5, .2, .3)
    for j in range(2):
        for i in range(7):
            if (i + j) % 2:
                a = x - 52 * s + i * 14.9 * s
                c.form(rect(a, y - 6 * s + j * 14 * s, a + 14.9 * s, y + 8 * s + j * 14 * s), col, 0, alpha=.9)


# ---- rooms -------------------------------------------------------------------------------------------------------------------------
WOODY = (.60, .38, .25)


def in_bakkal(c, W, H):
    room(c, (.72, .52, .34))
    for y, f in ((.24, carton), (.45, jar), (.67, tin)):
        row(c, 0, W, y * H, f, (2, 7), WOODY)
    for x in range(20, W, 62):                               # strings of sucuk under the ceiling
        c.line([(x, -4), (x, 14), (x + 4, 34)], 13, (.60, .17, .14))
    counter(c, -9, W * .62, H * .80, (.40, .52, .42))
    scales(c, W * .17, H * .79)
    for i in range(3):
        jar(c, W * (.34 + .09 * i), H * .79, .85, ((.92, .46, .40), (.96, .80, .40), (.52, .72, .62)))
    lamp(c, W * .70, H * .14, (.78, .30, .22))


def in_manav(c, W, H):
    room(c, (.50, .62, .34), glow=(1, .92, .62))
    cols = (((.88, .28, .20), (.95, .58, .20), (.97, .82, .32), (.60, .76, .30)), ((.36, .60, .26), (.46, .28, .46), (.93, .50, .22), (.88, .30, .22)), ((.97, .84, .40), (.80, .22, .24), (.54, .72, .30), (.96, .62, .26)))
    for r, y in enumerate((.36, .60, .86)):
        for b in range(4):
            x0, x1 = W * b / 4 + 4, W * (b + 1) / 4 - 4
            c.form(rect(x0, H * y - 66, x1, H * y - 6), (.30, .20, .18), 0)
            for k in range(3):
                for q in range(4 if k % 2 else 3):
                    ball(c, x0 + 17 + (q + (0 if k % 2 else .5)) * 27, H * y - 58 + k * 21, 16, vary(cols[r][b], c.g, .05, .03))
            c.form(rect(x0 - 2, H * y - 14, x1 + 2, H * y + 13, 3), (.74, .50, .30), 6, .45, .4, strokes=2, sang=0)
            c.form(rect((x0 + x1) / 2 - 17, H * y - 11, (x0 + x1) / 2 + 17, H * y + 9, 2), (.98, .95, .84), 2)
            c.line([((x0 + x1) / 2 - 10, H * y), ((x0 + x1) / 2 + 10, H * y - 1)], 5, (.76, .20, .18), .9, False)
    for x in (.2, .5, .8):                                   # bananas on hooks
        for q in range(6):
            a = W * x + (q - 2.5) * 11
            c.line([(W * x, 4), (a + (q - 2.5) * 2, 34), (a + (q - 2.5), 66)], [6, 15, 6], vary((.97, .82, .28), c.g, .05, .02))
    c.a = np.clip(c.a, 0, 1)


def in_firin(c, W, H):
    room(c, (.86, .60, .36))
    n = 0
    for y in range(0, int(H * .93), 30):                     # brick wall round the oven
        for x in range(-40, int(W * .60), 62):
            c.form(rect(x + (n % 2) * 31 + 2, y + 2, x + (n % 2) * 31 + 59, y + 27, 3), vary((.78, .42, .27), c.g, .08, .03), 5, .3, .35)
        n += 1
    m, b = W * .29, H * .66
    c.form(np.vstack([oval(m, b - 90, 118, 100, 180, 360, 20), [(m + 118, b), (m - 118, b)]]), (.90, .80, .64), 9, .4, .4)
    c.form(np.vstack([oval(m, b - 78, 88, 76, 180, 360, 20), [(m + 88, b), (m - 88, b)]]), (.24, .10, .10), 0)
    y, x = np.mgrid[0:H, 0:W].astype('f4')
    glow = np.exp(-(((x - m) / 74) ** 2 + ((y - b + 22) / 56) ** 2))
    c.put(np.clip(glow * 1.15, 0, 1), 0, 0, (.98, .52, .14))
    for q in range(9):
        a = m - 62 + q * 15
        c.form(spline([(a - 10, b - 4), (a - 4, b - 34 - 18 * math.sin(q * 1.9)), (a + 3, b - 60 - 16 * math.sin(q * 2.7)), (a + 9, b - 28), (a + 10, b - 4)], n=4), (1, .80, .30), 0, alpha=.75)
    for q in range(3):
        loaf(c, m - 84 + q * 56, b, .74)
    c.form(rect(m - 128, b, m + 128, b + 20, 3), (.80, .74, .68), 6, .5, .4)
    for i, yy in enumerate((.20, .40, .60, .80)):
        row(c, W * .62, W, yy * H, loaf, (-14, -4), WOODY)
    c.line([(W * .60, H * .92), (W * .565, H * .08)], [9, 8], (.80, .56, .32), curve=False)
    c.form(rect(W * .53, H * .02, W * .60, H * .16, 9), (.84, .62, .38), 5, .4, .4)
    counter(c, -9, W * .60, H * .80, (.72, .46, .26))


def in_pastane(c, W, H):
    room(c, (.92, .66, .66), (.70, .50, .44), (1, .94, .80))
    for x in range(0, W, 44):
        c.form(rect(x, 0, x + 20, H * .93), (.97, .78, .76), 0, alpha=.45)
    for y, f in ((.24, lambda c, x, y: carton(c, x, y, .9, ((.96, .62, .66), (.98, .92, .82), (.56, .76, .74)))), (.46, lambda c, x, y: cake(c, x, y, .78, c.g.integers(1, 3)))):
        row(c, W * .04, W * .96, y * H, f, (7, 16), (.98, .94, .88))
    c.shadow(rect(8, H * .56, W - 8, H * .95), 0, 0, 14, .4, (.3, .14, .2))
    c.form(rect(-9, H * .55, W + 9, H * .97), (.97, .92, .86), 8, .3, .3)
    for i, y in enumerate((.68, .81, .93)):                  # glass cabinet with trays
        c.form(rect(12, H * y - 56, W - 12, H * y), (.99, .90, .76), 0)
        row(c, 14, W - 14, H * y, (lambda c, x, y: cake(c, x, y, .5)) if i % 2 == 0 else (lambda c, x, y: loaf(c, x, y, .5)), (3, 8), (.90, .72, .44), 7)
    lamp(c, W * .28, H * .07, (.90, .42, .46))
    lamp(c, W * .72, H * .07, (.90, .42, .46))


def in_kasap(c, W, H):
    room(c, (.90, .90, .86), (.56, .40, .38), (1, .97, .88))
    tiles(c, (.95, .94, .89), (.70, .70, .70), 9, .9)
    c.line([(-9, H * .10), (W + 9, H * .10)], 9, (.58, .60, .64), curve=False)
    for i, x in enumerate((.10, .28, .47, .66, .86)):        # sides of meat on hooks
        X, l = W * x, H * (.40, .33, .42, .30, .40)[i]
        c.line([(X, H * .08), (X + 7, H * .13), (X, H * .17)], 5, (.46, .48, .52))
        p = spline([(X - 13, H * .16), (X + 14, H * .16), (X + 30, H * .16 + l * .5), (X + 24, H * .16 + l * .9), (X, H * .16 + l), (X - 27, H * .16 + l * .85), (X - 28, H * .16 + l * .45)])
        c.shadow(p, 6, 9, 8, .35, (.3, .10, .14))
        c.form(p, (.80, .26, .24), 16, .4, .45, .1, strokes=5, sang=1.5)
        for q in range(3):
            c.line([(X - 18 + q * 14, H * .20 + l * .2), (X - 20 + q * 17, H * .16 + l * .52), (X - 15 + q * 13, H * .16 + l * .84)], [2, 8, 3], (.97, .84, .74), .85)
        c.form(oval(X + 1, H * .16 + l * .97, 7, 9), (.97, .92, .82), 4)
    counter(c, -9, W + 9, H * .74, (.84, .84, .82), (.93, .93, .92), 4)
    for i in range(5):
        a = 26 + i * 96
        c.form(oval(a + 34, H * .725, 38, 13), (.82, .30, .28), 6, .4, .3)
        c.line([(a + 8, H * .72), (a + 34, H * .712), (a + 60, H * .725)], 5, (.98, .86, .78), .9)
    scales(c, W * .84, H * .73, .95)
    c.form(rect(-9, H * .77, W + 9, H * .81), (.76, .16, .16), 0)


def in_balikci(c, W, H):
    room(c, (.36, .60, .70), (.36, .42, .50), (.90, .96, .92))
    tiles(c, (.52, .76, .82), (.3, .4, .5), 9, .62)
    c.line([(0, H * .08), (W * .5, H * .20), (W, H * .08)], 5, (.90, .82, .62))
    for i in range(6):                                       # fish on a line
        x = W * (.09 + .165 * i)
        y = H * (.08 + .12 * math.sin(math.pi * x / W))
        fish(c, x, y + 6, 118, 1.57 + c.g.normal(0, .05))
    x, y = W * .84, H * .47                                  # lifebuoy
    c.form(oval(x, y, 48), (.97, .95, .90), 9, .3, .4)
    for q in range(4):
        c.form(np.vstack([oval(x, y, 48, a0=q * 90 + 22, a1=q * 90 + 62, n=8), oval(x, y, 25, a0=q * 90 + 22, a1=q * 90 + 62, n=8)[::-1]]), (.84, .26, .20), 5, .3, .3)
    c.form(oval(x, y, 24), (.40, .64, .72), 0)
    c.form([(-9, H * .60), (W + 9, H * .60), (W + 9, H * .80), (-9, H * .80)], (.93, .97, .98), 5, .2, .2)
    for i in range(60):
        c.form(oval(c.g.uniform(0, W), c.g.uniform(H * .60, H * .79), c.g.uniform(6, 12)), vary((.86, .94, .97), c.g, .05, .02), 4, .5, .3)
    for r in range(3):
        for i in range(6):
            fish(c, i * 88 - 10 + r * 26, H * (.635 + r * .06), 92, c.g.normal(.06, .06))
    c.form(rect(-9, H * .80, W + 9, H * .97), (.20, .42, .58), 8, .3, .4, strokes=5, sang=0)
    c.line([(-9, H * .845), (W * .25, H * .83), (W * .5, H * .85), (W * .75, H * .83), (W + 9, H * .85)], 8, (.93, .96, .94), .9)
    lamp(c, W * .30, H * .32, (.95, .92, .84), .8)


def in_lokanta(c, W, H):
    room(c, (.93, .80, .58), (.58, .34, .24))
    c.form(rect(-9, H * .56, W + 9, H * .94), (.72, .28, .20), 0, grad=.15)
    c.form(rect(-9, H * .545, W + 9, H * .57), (.52, .28, .18), 4, .4, .4)
    picture(c, W * .06, H * .16, 104, 82, (.56, .34, .20), (.50, .72, .80), lambda x, y: (c.form([(x - 42, y + 32), (x - 10, y - 8), (x + 12, y + 14), (x + 26, y + 2), (x + 42, y + 32)], (.40, .54, .42), 0), c.form(oval(x + 20, y - 16, 9), (.99, .88, .56), 0)))
    c.form(rect(W * .60, H * .10, W * .95, H * .34, 4), (.20, .24, .22), 5, .4, .4)   # the day's dishes
    for q in range(4):
        c.line([(W * .64, H * (.15 + .05 * q)), (W * .80, H * (.148 + .05 * q))], 6, (.96, .92, .80), .9, False)
        c.line([(W * .87, H * (.15 + .05 * q)), (W * .91, H * (.15 + .05 * q))], 6, (.96, .80, .40), .9, False)
    counter(c, W * .26, W + 9, H * .64, (.66, .42, .26), (.84, .85, .86), 3)
    for i in range(4):                                       # copper pots on the hotplate
        x, w = W * (.29 + .175 * i), 76
        col = ((.86, .48, .26), (.80, .82, .84), (.86, .48, .26), (.80, .82, .84))[i]
        c.form(rect(x, H * .53, x + w, H * .63, 8), col, 12, .5, .45)
        c.form(oval(x + w / 2, H * .53, w / 2, 12), ((.84, .32, .16), (.46, .62, .28), (.94, .74, .34), (.80, .40, .20))[i], 5, .3, .3)
        for s in (-1, 1):
            c.line(oval(x + w / 2 + s * w * .5, H * .565, 9, 8, 0, 361, 10), 5, shade(col, .3), curve=False)
        T.Pen(c, x + w / 2, H * .52, .9, (.98, .95, .88)).steam(0, 0, h=52)
    table(c, W * .13, H * .74)
    glassful(c, W * .08, H * .745, .8)
    lamp(c, W * .33, H * .17, (.78, .26, .20))


def spit(c, x, y0, y1, r):
    """Doner on its spit before the glowing grill."""
    yy, xx = np.mgrid[0:c.h, 0:c.w].astype('f4')
    c.form(rect(x - r * 1.75, y0 - 18, x + r * 1.75, y1 + 26, 6), (.72, .74, .77), 9, .5, .4)
    for q in range(5):
        a = y0 + (y1 - y0) * (q + .1) / 5
        c.form(rect(x - r * 1.55, a, x + r * 1.55, a + (y1 - y0) / 6.4, 4), (1, .50, .14), 9, .2, .5)
        c.form(rect(x - r * 1.45, a + 7, x + r * 1.45, a + (y1 - y0) / 9), (1, .82, .36), 0, alpha=.9)
    c.line([(x, y0 - 34), (x, y1 + 30)], 7, (.50, .52, .56), curve=False)
    n = 9
    for q in range(n):
        t = q / (n - 1)
        w = r * (1.18 - .52 * t)
        a = y0 + (y1 - y0) * t
        c.form(oval(x, a + 6, w, (y1 - y0) / n * .86), vary((.66, .34, .17), c.g, .10, .04), 10, .5, .5, .1, strokes=3, sang=0)
        c.line([(x - w * .8, a + 4), (x, a + 10), (x + w * .8, a + 3)], [2, 7, 2], (.92, .62, .34), .8)
    ball(c, x, y0 - 16, 17, (.86, .22, .16))


def in_doner(c, W, H):
    room(c, (.95, .74, .42), (.50, .34, .28))
    tiles(c, (.97, .90, .74), (.8, .6, .4), 9, .72)
    spit(c, W * .30, H * .15, H * .60, 58)
    c.form(rect(W * .58, H * .08, W * .96, H * .30, 4), (.78, .18, .14), 6, .3, .3)
    for q in range(3):
        c.line([(W * .62, H * (.13 + .055 * q)), (W * .82, H * (.128 + .055 * q))], 7, (.99, .92, .74), .95, False)
        c.line([(W * .87, H * (.13 + .055 * q)), (W * .92, H * (.13 + .055 * q))], 7, (.98, .80, .34), .95, False)
    row(c, W * .58, W * .98, H * .52, lambda c, x, y: bottle(c, x, y, .8, ((.84, .24, .18), (.95, .76, .30), (.92, .92, .88))), (6, 12), (.80, .82, .84))
    counter(c, -9, W + 9, H * .74, (.84, .40, .22), (.86, .87, .88), 4)
    for i, col in enumerate(((.86, .26, .20), (.50, .70, .30), (.96, .92, .84), (.72, .30, .44), (.92, .66, .30))):
        a = W * (.04 + .19 * i)
        c.form(rect(a, H * .70, a + 84, H * .745, 4), (.84, .86, .88), 5, .4, .4)
        for q in range(9):
            c.form(oval(a + 10 + q * 8, H * .697 - (q % 3) * 6, 10, 8), vary(col, c.g, .08, .03), 5, .35, .35)


def in_kahve(c, W, H):
    room(c, (.52, .34, .24), (.40, .25, .19))
    beans = ((.42, .24, .15), (.56, .34, .20), (.30, .17, .13))
    row(c, 0, W, H * .22, lambda c, x, y: jar(c, x, y, 1.05, beans), (6, 12), WOODY)
    row(c, W * .46, W, H * .43, lambda c, x, y: tin(c, x, y, .95, ((.70, .20, .16), (.20, .40, .36), (.86, .62, .28))), (6, 12), WOODY)
    m = W * .22                                              # brass roaster
    c.form(rect(m - 78, H * .62, m + 78, H * .78), (.30, .26, .28), 8, .3, .4)
    c.form(oval(m, H * .50, 84, 78), (.84, .56, .26), 20, .6, .5, strokes=4)
    c.form(oval(m, H * .50, 52, 48), (.40, .22, .14), 8, .1, .4)
    for q in range(40):
        t, r = c.g.uniform(0, 6.28), math.sqrt(c.g.uniform(0, 1))
        c.form(oval(m + math.cos(t) * r * 46, H * .51 + math.sin(t) * r * 40, 7, 5, rot=c.g.uniform(0, 180)), vary((.44, .24, .14), c.g, .12, .03), 3, .5, .4)
    c.form([(m - 34, H * .29), (m + 34, H * .29), (m + 14, H * .36), (m - 14, H * .36)], (.88, .62, .30), 6, .5, .4)
    counter(c, -9, W + 9, H * .78, (.46, .28, .19), (.78, .54, .34), 4)
    for i, x in enumerate((.50, .64, .78)):
        T.i_cezve(Pen(c, W * x, H * .725, .42))
    for x in (.42, .92):
        cup(c, W * x, H * .775, .9)
    for i in range(3):
        a = W * (.50 + .17 * i)                              # sacks of beans
        c.form(spline([(a - 38, H * .97), (a - 42, H * .87), (a - 30, H * .84), (a + 30, H * .84), (a + 42, H * .87), (a + 38, H * .97)]), (.80, .66, .46), 9, .4, .4)
        c.form(oval(a, H * .845, 31, 10), (.34, .19, .13), 5, .3, .3)
    lamp(c, W * .60, H * .30, (.86, .60, .28), .9)


def in_cay(c, W, H):
    room(c, (.24, .52, .50), (.44, .30, .24))
    c.form(rect(-9, H * .60, W + 9, H * .94), (.18, .38, .38), 0)
    for y in (.20, .38):
        row(c, W * .48, W * .98, H * y, lambda c, x, y: glassful(c, x, y, 1.15), (6, 10), (.80, .56, .34))
    m = W * .23                                              # samovar
    gold = (.88, .62, .26)
    c.form(rect(m - 40, H * .62, m + 40, H * .66, 5), gold, 6, .5, .4)
    c.form(spline([(m - 26, H * .62), (m - 62, H * .46), (m - 60, H * .30), (m - 30, H * .25), (m + 30, H * .25), (m + 60, H * .30), (m + 62, H * .46), (m + 26, H * .62)]), gold, 22, .7, .5, strokes=4, sang=1.5)
    c.form(rect(m - 24, H * .19, m + 24, H * .26, 5), shade(gold, .15), 6, .5, .4)
    c.form(spline([(m - 30, H * .19), (m - 34, H * .13), (m - 14, H * .08), (m + 14, H * .08), (m + 34, H * .13), (m + 30, H * .19)]), (.90, .88, .84), 10, .5, .4)
    c.line([(m + 30, H * .13), (m + 58, H * .10)], [9, 5], (.86, .84, .80), curve=False)
    for s in (-1, 1):
        c.line(oval(m + s * 66, H * .38, 15, 24, 0, 361, 14), 7, shade(gold, .2), curve=False)
    c.line([(m, H * .55), (m, H * .60)], 12, shade(gold, .3), curve=False)
    T.Pen(c, m, H * .08, 1, (.95, .96, .92)).steam(0, 0, h=34)
    counter(c, -9, W * .50, H * .67, (.58, .34, .22), (.84, .62, .40), 2)
    for i in range(4):
        glassful(c, W * .02 + i * 28 + (120 if i > 1 else 0), H * .665, .8)
    table(c, W * .75, H * .70, 1.05, (.78, .24, .20))
    for x in (.68, .77):
        glassful(c, W * x, H * .705, .9)
    picture(c, W * .55, H * .45, 100, 70, (.80, .56, .30), (.93, .84, .64), lambda x, y: T.i_tea(Pen(c, x, y, .34)))
    lamp(c, W * .75, H * .10, (.90, .82, .62), .8)


def mirror(c, x, y, w, h, frame, round_=False):
    p, q = (oval(x + w / 2, y + h / 2, w / 2, h / 2), oval(x + w / 2, y + h / 2, w / 2 - 9, h / 2 - 9)) if round_ else (rect(x, y, x + w, y + h, 10), rect(x + 9, y + 9, x + w - 9, y + h - 9, 6))
    c.shadow(p, 3, 7, 7, .4, (.2, .12, .18))
    c.form(p, frame, 6, .5, .4)
    q = c.form(q, (.66, .80, .84), 0, grad=.2)
    for t, k in ((.25, 26), (.46, 10)):
        c.dab(x + w * t, y + h * .5, -1.05, h * 1.3, k, (.95, .99, .98), .6, q)


def armchair(c, x, y, s, col, metal=(.80, .82, .84)):
    """Barber's chair from the front."""
    c.form(rect(x - 34 * s, y - 118 * s, x + 34 * s, y - 40 * s, 12 * s), col, 10, .45, .45)
    c.form(rect(x - 17 * s, y - 146 * s, x + 17 * s, y - 122 * s, 8 * s), col, 7, .45, .45)
    c.form(rect(x - 42 * s, y - 52 * s, x + 42 * s, y - 26 * s, 9 * s), lite(col, .12), 8, .45, .45)
    for q in (-1, 1):
        c.form(rect(x + q * 47 * s - 9 * s, y - 80 * s, x + q * 47 * s + 9 * s, y - 34 * s, 6 * s), metal, 5, .5, .4)
    c.form(rect(x - 8 * s, y - 28 * s, x + 8 * s, y - 6 * s), metal, 4, .5, .4)
    c.form(oval(x, y - 3 * s, 34 * s, 8 * s), metal, 4, .5, .4)


def in_berber(c, W, H):
    room(c, (.86, .88, .84), (.40, .34, .40), (1, .97, .86))
    for j in range(2):
        for i in range(10):
            if (i + j) % 2:
                c.form(rect(i * W / 10, H * (.93 + j * .04), (i + 1) * W / 10, H * (.97 + j * .04)), (.92, .90, .86), 0)
    c.form(rect(-9, H * .60, W + 9, H * .93), (.18, .30, .48), 0, grad=.12)
    c.form(rect(-9, H * .585, W + 9, H * .61), (.95, .92, .84), 4)
    for x in (.05, .53):
        mirror(c, W * x, H * .10, W * .42, H * .38, (.62, .36, .20))
        for q in range(4):
            c.form(oval(W * x + W * (.06 + .10 * q), H * .075, 9), (1, .95, .74), 4, .4, 0)
        board(c, W * x - 6, W * (x + .43), H * .56, (.72, .44, .26))
        row(c, W * x, W * (x + .42), H * .56, lambda c, x, y: bottle(c, x, y, .55, ((.30, .58, .74), (.94, .92, .86), (.40, .66, .46), (.84, .32, .26))), (10, 22), shelf=False)
        armchair(c, W * (x + .21), H * .95, 1.12, (.74, .18, .17))


def in_kuafor(c, W, H):
    room(c, (.76, .56, .74), (.52, .38, .46), (1, .90, .86))
    for x in (.06, .54):
        mirror(c, W * x, H * .08, W * .38, H * .46, (.95, .82, .50), True)
    board(c, -9, W + 9, H * .60, (.96, .92, .92))
    row(c, 0, W, H * .60, lambda c, x, y: bottle(c, x, y, .62, ((.93, .52, .62), (.60, .44, .72), (.97, .90, .80), (.50, .74, .74))), (8, 20), shelf=False)
    for x in (.25, .73):                                     # hood dryers over pink chairs
        X = W * x
        c.line([(X + 66, H * .97), (X + 66, H * .40), (X + 20, H * .36)], 7, (.86, .86, .88))
        c.form(np.vstack([oval(X, H * .47, 50, 58, 180, 360, 18), [(X + 50, H * .52), (X - 50, H * .52)]]), (.94, .92, .92), 14, .5, .45)
        c.form(oval(X, H * .52, 50, 11), (.62, .50, .60), 4, .1, .3)
        armchair(c, X, H * .97, 1.05, (.90, .42, .55))


def in_terzi(c, W, H):
    room(c, (.84, .62, .54), (.54, .36, .28))
    for y in (.17, .30, .43):
        row(c, W * .52, W, H * y, lambda c, x, y: cloth(c, x, y, 1.0), (1, 5), WOODY)
    c.line([(-9, H * .085), (W * .50, H * .085)], 7, (.80, .62, .34), curve=False)
    x = 2
    for k in (1, 0, 1, 2):
        x += garment(c, x, H * .13, .92, kind=k) * .80
    m = W * .22                                              # dress form
    c.line([(m, H * .74), (m, H * .95)], 9, (.42, .26, .20), curve=False)
    c.line([(m - 34, H * .96), (m, H * .92), (m + 34, H * .96)], 8, (.42, .26, .20))
    body = spline([(m - 10, H * .44), (m + 10, H * .44), (m + 40, H * .49), (m + 34, H * .57), (m + 24, H * .63), (m + 40, H * .76), (m - 40, H * .76), (m - 24, H * .63), (m - 34, H * .57), (m - 40, H * .49)], n=5)
    c.shadow(body, 5, 8, 8, .35, (.2, .12, .18))
    c.form(body, (.90, .80, .62), 14, .45, .45, strokes=4, sang=1.5)
    c.line([(m, H * .46), (m, H * .75)], 3, (.66, .48, .36), .8, False)
    c.line([(m - 22, H * .47), (m - 6, H * .56), (m + 20, H * .60)], 7, (.95, .78, .28), .95)
    counter(c, W * .40, W + 9, H * .72, (.62, .40, .26), (.84, .62, .42), 3)
    X, Y = W * .70, H * .715                                 # sewing machine
    k = (.17, .17, .22)
    c.form(rect(X - 72, Y - 12, X + 74, Y, 3), k, 4, .4, .3)
    c.form(spline([(X + 34, Y - 10), (X + 34, Y - 56), (X - 58, Y - 60), (X - 60, Y - 84), (X + 40, Y - 88), (X + 66, Y - 70), (X + 66, Y - 10)], n=5), k, 9, .5, .4)
    c.line([(X - 50, Y - 62), (X - 50, Y - 14)], 6, (.80, .82, .84), curve=False)
    c.form(oval(X + 74, Y - 58, 12, 21), (.84, .62, .28), 6, .5, .4)
    c.line([(X - 34, Y - 74), (X + 22, Y - 76)], 5, (.90, .68, .30), .9)
    c.form([(X - 70, Y), (X - 22, Y - 3), (X - 10, Y + 34), (X - 84, Y + 40)], (.36, .52, .66), 8, .4, .4)
    for q in range(5):
        c.form(rect(W * .42 + q * 21, Y - 30, W * .42 + q * 21 + 15, Y - 1, 3), pick(c, SUNNY), 5, .4, .4)
    lamp(c, W * .60, H * .52, (.30, .46, .42), .6)


def in_kitapci(c, W, H):
    room(c, (.50, .32, .24), (.42, .27, .20))
    for y in (.16, .33, .50, .67, .84):
        row(c, 0, W, H * y, book, (0, 2), (.56, .35, .23))
    for x in (0, .5, 1):
        c.form(rect(W * x - 9, 0, W * x + 9, H * .93), (.52, .32, .21), 5, .4, .4)
    for s in (0, 46):                                        # ladder
        c.line([(W * .70 + s, H * .96), (W * .78 + s * .8, 0)], 8, (.86, .62, .38), curve=False)
    for q in range(9):
        t = (q + .6) / 9.4
        c.line([(W * (.70 + .08 * t), H * (.96 - .96 * t)), (W * (.70 + .08 * t) + 46 - 9 * t, H * (.96 - .96 * t))], 6, (.90, .68, .44), curve=False)
    m = W * .22                                              # globe on a reading table
    counter(c, -9, W * .50, H * .82, (.44, .28, .20), (.74, .50, .32), 2)
    c.form(oval(m, H * .70, 43), (.36, .62, .74), 13, .4, .5)
    for p in ([(-26, -16), (-8, -26), (2, -10), (-12, 6)], [(4, 2), (24, -8), (28, 12), (10, 26)]):
        c.form(spline([(m + a, H * .70 + b) for a, b in p]), (.60, .72, .36), 4, .3, .3)
    c.line(oval(m, H * .70, 51, 51, 60, 250, 18), 5, (.86, .62, .28))
    c.form(rect(m - 24, H * .80, m + 24, H * .82), (.84, .60, .28), 4)
    lamp(c, W * .40, H * .12, (.26, .46, .36))


def in_eczane(c, W, H):
    room(c, (.88, .93, .89), (.62, .64, .60), (1, 1, .94))
    med = ((.98, .97, .94), (.62, .82, .84), (.94, .60, .52), (.98, .86, .56), (.52, .74, .56), (.78, .80, .90))
    for y in (.20, .38, .56):
        row(c, 0, W * .36, H * y, lambda c, x, y: carton(c, x, y, .72, med), (1, 4), (.98, .98, .95))
        row(c, W * .64, W, H * y, lambda c, x, y: carton(c, x, y, .72, med) if c.g.uniform() < .7 else jar(c, x, y, .7, ((.60, .34, .18), (.90, .90, .84))), (1, 4), (.98, .98, .95))
    for x in (.36, .64):
        c.form(rect(W * x - 6, 0, W * x + 6, H * .62), (.97, .97, .94), 4, .3, .4)
    m, y = W * .5, H * .26                                   # the green cross
    for k, col in ((1.18, (.97, .98, .95)), (1, (.16, .60, .36))):
        for a, b in ((60, 20), (20, 60)):
            c.form(rect(m - a * k, y - b * k, m + a * k, y + b * k, 5), col, 7, .3, .3)
    c.line([(m, y - 38), (m - 12, y - 14), (m + 12, y + 8), (m, y + 38)], 6, (.95, .99, .92))
    counter(c, W * .05, W * .95, H * .72, (.36, .66, .50), (.98, .98, .95), 3)
    c.form(rect(W * .60, H * .62, W * .76, H * .715, 4), (.30, .34, .38), 5, .4, .4)
    scales(c, W * .26, H * .715, .8)


def in_baharat(c, W, H):
    room(c, (.88, .62, .30), (.50, .32, .22))
    for y in (.20, .40):
        row(c, 0, W, H * y, lambda c, x, y: jar(c, x, y, .95, ((.80, .24, .14), (.92, .66, .20), (.44, .52, .24), (.56, .30, .16), (.95, .84, .54))), (4, 9), WOODY)
    for x in (.08, .30, .52, .74, .95):                      # dried peppers and aubergines
        col = (.74, .14, .12) if x in (.08, .52, .95) else (.40, .20, .30)
        for q in range(9):
            c.form(oval(W * x + (10 if q % 2 else -10), H * .02 + q * 15, 8, 15, rot=25 if q % 2 else -25), vary(col, c.g, .10, .03), 5, .5, .4)
    cols = ((.78, .20, .12), (.95, .72, .20), (.50, .56, .24), (.90, .46, .16), (.46, .26, .16), (.88, .30, .30))
    for r, (y, n) in enumerate(((.66, 5), (.88, 4))):        # heaps in their sacks
        for i in range(n):
            x, w = W * (i + .5) / n, W / n * .47
            col = cols[(i * 2 + r) % 6]
            c.form(spline([(x - w * .95, H * y - 4), (x - w * .4, H * y - 52), (x, H * y - 74), (x + w * .4, H * y - 52), (x + w * .95, H * y - 4)], n=5), col, 16, .5, .4, strokes=4, sang=-.9)
            c.form(spline([(x - w, H * y - 12), (x, H * y + 4), (x + w, H * y - 12), (x + w * .9, H * y + 50), (x - w * .9, H * y + 50)], n=6), (.82, .68, .46), 9, .4, .4)
            c.form(rect(x - 3, H * y - 88, x + 34, H * y - 62, 2), (.98, .94, .82), 2)
            c.line([(x + 4, H * y - 75), (x + 28, H * y - 76)], 4, INK, .8, False)
    lamp(c, W * .5, H * .48, (.84, .54, .24), .7)


def in_cicekci(c, W, H):
    room(c, (.60, .74, .52), (.50, .44, .38), (1, .97, .78))
    for i in range(46):                                      # greenery under the ceiling
        a, b = c.g.uniform(0, W), c.g.uniform(-12, 26)
        T.sprig(c, a, b, a + c.g.normal(0, 26), b + c.g.uniform(34, 76), 22, vary((.34, .56, .30), c.g, .14, .05))
    for r, y in enumerate((.42, .65, .90)):
        board(c, -9, W + 9, H * y, (.86, .78, .66), 15)
        x = -8 + 20 * (r % 2)
        k = r
        cols = ((.86, .20, .26), (.98, .82, .34), (.95, .60, .70), (.97, .95, .88), (.66, .44, .76), (.95, .50, .26))
        while x < W:
            x += bloomers(c, x, H * y, 1.12, cols[k % 6]) + 9
            k += 1


def in_kunduraci(c, W, H):
    room(c, (.76, .56, .38), (.46, .30, .22))
    for y in (.17, .34, .51, .68):
        row(c, W * .02, W * .98, H * y, lambda c, x, y: shoe(c, x, y, .95), (9, 16), (.62, .39, .25))
    counter(c, W * .30, W + 9, H * .83, (.52, .32, .22), (.80, .56, .36), 3)
    for i, col in enumerate(((.74, .42, .22), (.24, .20, .22))):
        shoe(c, W * (.44 + .22 * i), H * .82, 1.15, col)
    c.form(spline([(W * .03, H * .95), (W * .02, H * .80), (W * .08, H * .74), (W * .20, H * .74), (W * .26, H * .80), (W * .25, H * .95)]), (.70, .20, .18), 14, .4, .45)
    lamp(c, W * .5, H * .06, (.86, .62, .30), .8)


def in_hirdavat(c, W, H):
    room(c, (.44, .54, .60), (.42, .40, .42), (1, .92, .74))
    c.form(rect(W * .02, H * .04, W * .98, H * .50, 4), (.88, .68, .40), 6, .3, .3)
    for i in range(20):
        for j in range(9):
            c.form(oval(W * .05 + i * W * .0475, H * .075 + j * H * .05, 2.6), (.56, .38, .24), 0)
    wood, steel, red = (.78, .50, .28), (.76, .80, .84), (.84, .24, .18)
    X, Y = W * .12, H * .08                                  # hammer, saw, spanner, screwdrivers, pliers
    c.form(rect(X - 7, Y + 14, X + 7, Y + 150, 4), wood, 5, .4, .4)
    c.form(rect(X - 30, Y, X + 30, Y + 28, 5), (.40, .42, .48), 6, .5, .4)
    X = W * .37
    c.form([(X - 62, Y + 32), (X + 52, Y + 4), (X + 52, Y + 52), (X - 62, Y + 48)], steel, 5, .4, .3)
    c.form(spline([(X + 48, Y - 4), (X + 86, Y + 4), (X + 88, Y + 50), (X + 50, Y + 58)], n=5), wood, 7, .4, .4)
    X = W * .28
    c.form(rect(X - 6, Y + 96, X + 100, Y + 112, 5), steel, 5, .5, .4)
    for q in (0, 1):
        c.form(oval(X - 8 + q * 114, Y + 104, 19), steel, 6, .5, .4)
        c.form(rect(X - 34 + q * 138, Y + 97, X - 8 + q * 138, Y + 111), (.82, .62, .38), 0)
    for i, col in enumerate((red, (.96, .76, .28), (.26, .50, .70), red)):
        X = W * (.64 + .065 * i)
        c.form(rect(X - 7, Y, X + 7, Y + 46, 5), col, 5, .5, .4)
        c.form(rect(X - 3, Y + 46, X + 3, Y + 104), steel, 0)
    X = W * .92
    for s in (-1, 1):
        c.line([(X, Y + 44), (X + s * 9, Y + 90), (X + s * 16, Y + 138)], [8, 10, 9], red)
        c.form([(X, Y + 50), (X + s * 13, Y + 36), (X + s * 5, Y), (X, Y + 6)], (.40, .42, .48), 4, .5, .4)
    row(c, 0, W, H * .66, paint, (3, 8), (.50, .52, .56))
    row(c, 0, W, H * .84, lambda c, x, y: carton(c, x, y, .78, ((.90, .52, .24), (.86, .80, .64), (.36, .52, .62))) if c.g.uniform() < .5 else paint(c, x, y, 1.0), (3, 8), (.50, .52, .56))


def in_saatci(c, W, H):
    room(c, (.56, .24, .24), (.40, .24, .20))
    for x, y, r in ((.13, .14, 40), (.35, .11, 32), (.56, .17, 47), (.82, .13, 38), (.10, .37, 32), (.33, .35, 44), (.76, .38, 45), (.55, .42, 28)):
        clock(c, W * x, H * y, r, pick(c, ((.80, .54, .26), (.46, .28, .20), (.88, .68, .34), (.30, .42, .44))))
    X = W * .93                                              # pendulum clock
    c.form(rect(X - 30, H * .28, X + 30, H * .70, 5), (.52, .30, .18), 7, .4, .4)
    clock(c, X, H * .35, 25, (.84, .62, .30))
    c.form(rect(X - 18, H * .43, X + 18, H * .67, 3), (.26, .15, .13), 3)
    c.line([(X, H * .43), (X + 6, H * .60)], 4, GOLD, curve=False)
    c.form(oval(X + 6, H * .61, 12), GOLD, 5, .5, .4)
    for y in (.60,):
        row(c, W * .02, W * .80, H * y, lambda c, x, y: (c.form(rect(x, y - 40, x + 34, y, 9), (.72, .46, .24), 6, .4, .4), clock(c, x + 17, y - 23, 14), 34)[2], (12, 22), WOODY)
    counter(c, -9, W + 9, H * .76, (.44, .25, .18), (.74, .50, .30), 4)
    for i in range(7):
        a = 24 + i * 72
        c.form(rect(a, H * .725, a + 48, H * .75, 6), (.24, .20, .36), 4, .3, .3)
        c.form(oval(a + 24, H * .73, 10), GOLD, 4, .5, .4)
    lamp(c, W * .45, H * .55, (.28, .46, .36), .7)


def in_antikaci(c, W, H):
    room(c, (.44, .32, .40), (.36, .22, .20))
    gold = (.86, .62, .28)
    picture(c, W * .04, H * .08, 128, 100, gold, (.34, .48, .56), lambda x, y: c.form([(x - 50, y + 38), (x - 20, y - 6), (x + 6, y + 18), (x + 30, y - 2), (x + 50, y + 38)], (.40, .46, .32), 0))
    picture(c, W * .72, H * .06, 98, 124, gold, (.62, .34, .28), lambda x, y: (c.form(rect(x - 8, y - 4, x + 8, y + 26, 3), (.30, .44, .50), 3), c.form(oval(x, y - 18, 20, 17), (.95, .80, .50), 7, .4, .4)))
    m = W * .5                                               # chandelier
    c.line([(m, -4), (m, H * .10)], 5, gold, curve=False)
    for s in (-1, 1):
        for q in (24, 52):
            c.line([(m, H * .17), (m + s * q * .6, H * .20), (m + s * q, H * .15)], 5, gold)
            c.form(rect(m + s * q - 5, H * .105, m + s * q + 5, H * .15, 2), (.98, .94, .82), 0)
            c.form(oval(m + s * q, H * .092, 6, 10), (1, .86, .46), 0)
    c.form(oval(m, H * .16, 13, 22), gold, 6, .5, .4)
    row(c, 0, W * .36, H * .46, vase, (8, 16), (.50, .30, .20))
    row(c, W * .66, W, H * .46, vase, (8, 16), (.50, .30, .20))
    X, Y = W * .50, H * .665                                 # gramophone on a chest
    c.form(rect(X - 46, Y - 34, X + 46, Y, 4), (.60, .34, .20), 7, .4, .4)
    c.form(oval(X, Y - 36, 42, 9), (.18, .14, .17), 3, .4, .2)
    c.line([(X + 34, Y - 36), (X + 44, Y - 70), (X + 14, Y - 92)], 9, gold)
    c.form(spline([(X + 20, Y - 80), (X - 16, Y - 150), (X - 74, Y - 140), (X - 80, Y - 92), (X - 40, Y - 66), (X + 10, Y - 84)]), gold, 18, .6, .5, strokes=4)
    c.form(oval(X - 50, Y - 108, 36, 25, rot=-55), (.56, .30, .14), 8, .1, .4)
    counter(c, W * .22, W * .80, H * .67, (.52, .28, .20), (.72, .46, .28), 3)
    for x, k in ((.09, 1.5), (.90, 1.5)):
        vase(c, W * x - 32, H * .95, k)


def in_oyuncakci(c, W, H):
    room(c, (.52, .76, .84), (.78, .58, .36), (1, .97, .80))
    for i in range(5):
        c.form(oval(W * (.1 + .22 * i), H * (.07 + .05 * (i % 2)), 34, 15), (.97, .97, .94), 6, .2, .2, alpha=.8)
    k = [0]

    def any_toy(c, x, y):
        k[0] += 1
        return toy(c, x, y, 1.12, (0, 2, 1, 3, 0, 1, 3, 2, 1, 0, 2, 3)[k[0] % 12])
    for y in (.32, .54, .76):
        row(c, 0, W, H * y, any_toy, (10, 18), (.97, .82, .40), 15)
    row(c, 0, W, H * .95, lambda c, x, y: any_toy(c, x, y), (10, 18), shelf=False)
    X, Y = W * .78, H * .08                                  # kite
    c.form([(X, Y - 36), (X + 34, Y), (X, Y + 48), (X - 34, Y)], (.88, .28, .24), 6, .4, .3)
    c.form([(X, Y - 36), (X + 34, Y), (X, Y)], (.98, .82, .36), 3)
    c.form([(X, Y), (X, Y + 48), (X - 34, Y)], (.98, .82, .36), 3)


def screen(c, x, y, w, h, i):
    """Television with a moving picture."""
    c.shadow(rect(x, y, x + w, y + h), 0, 5, 8, .5, (.08, .08, .16))
    c.form(rect(x, y, x + w, y + h, 5), (.15, .15, .19), 5, .5, .3)
    a, b, p, q = x + 7, y + 7, x + w - 7, y + h - 9
    sky, land = (((.42, .76, .92), (.40, .68, .38)), ((.98, .66, .34), (.44, .26, .44)), ((.36, .70, .42), (.26, .56, .32)), ((.40, .50, .88), (.88, .40, .52)))[i % 4]
    c.form(rect(a, b, p, q), sky, 0, grad=.2)
    c.form([(a, q), (a, b + (q - b) * .7), (a + (p - a) * .3, b + (q - b) * .45), (a + (p - a) * .55, b + (q - b) * .75), (a + (p - a) * .8, b + (q - b) * .5), (p, b + (q - b) * .72), (p, q)], land, 0)
    c.form(oval(a + (p - a) * .7, b + (q - b) * .25, 8), (1, .95, .74), 0)
    c.dab(a + (p - a) * .2, (b + q) / 2, -1.0, h, 12, (1, 1, 1), .28)


def in_elektronik(c, W, H):
    room(c, (.22, .32, .52), (.30, .30, .40), (.60, .84, 1), k=.5)
    for i, (x, y, w, h) in enumerate(((.03, .06, .45, .24), (.52, .06, .45, .24), (.03, .35, .30, .18), (.36, .35, .30, .18), (.69, .35, .28, .18))):
        screen(c, W * x, H * y, W * w, H * h, i)
    board(c, -9, W + 9, H * .73, (.80, .84, .90), 9)
    x = 8
    for i in range(6):                                       # radios and speakers
        if i % 2:
            c.form(rect(x, H * .73 - 78, x + 50, H * .73, 4), (.24, .22, .27), 6, .5, .4)
            for yy, r in ((22, 11), (53, 18)):
                c.form(oval(x + 25, H * .73 - 78 + yy, r), (.62, .64, .70), 5, .4, .4)
                c.form(oval(x + 25, H * .73 - 78 + yy, r * .5), (.20, .18, .22), 3, .3, .2)
            x += 60
        else:
            c.form(rect(x, H * .73 - 56, x + 98, H * .73, 7), ((.86, .32, .24), (.92, .78, .46), (.36, .62, .62))[i // 2], 7, .45, .4)
            c.form(oval(x + 27, H * .73 - 27, 19), (.28, .22, .24), 4, .3, .3)
            c.form(rect(x + 54, H * .73 - 44, x + 88, H * .73 - 28, 2), (.98, .93, .74), 2)
            for q in (60, 80):
                c.form(oval(x + q, H * .73 - 14, 6), (.95, .92, .84), 3)
            x += 108
    counter(c, -9, W + 9, H * .80, (.30, .40, .58), (.84, .88, .94), 4)
    for q in range(5):
        c.form(oval(W * (.1 + .2 * q), H * .022, 24, 6), (.90, .98, 1), 0)


RUGS = (((.62, .14, .16), (.93, .80, .54), (.17, .24, .42), (.86, .52, .24)), ((.16, .28, .42), (.90, .74, .48), (.70, .20, .18), (.92, .86, .70)),
        ((.80, .46, .24), (.44, .14, .18), (.94, .84, .60), (.24, .42, .42)), ((.24, .42, .38), (.92, .80, .56), (.66, .18, .18), (.90, .60, .28)))


def in_hali(c, W, H):
    room(c, (.76, .48, .36), (.44, .26, .22))
    c.line([(-9, H * .035), (W + 9, H * .035)], 9, (.80, .58, .32), curve=False)
    rug(c, W * .03, H * .04, W * .34, H * .62, RUGS[0])
    rug(c, W * .37, H * .04, W * .66, H * .56, RUGS[1])
    rug(c, W * .69, H * .04, W * .98, H * .60, RUGS[2])
    for j, n in enumerate((7, 6, 5)):                        # rolled rugs, ends to the front
        for i in range(n):
            col = pick(c, ((.66, .18, .18), (.20, .32, .46), (.86, .56, .28), (.30, .48, .42), (.90, .78, .56)))
            x, y, r = 38 + (i + j * .5) * 73, H * .885 - j * 56, 33
            ball(c, x, y, r, col, 1)
            c.line([(x + math.cos(t) * r * (.82 - t * .045), y + math.sin(t) * r * (.82 - t * .045)) for t in np.linspace(0, 14, 40)], 3.4, lite(col, .6), .85)


def in_giyim(c, W, H):
    room(c, (.88, .80, .70), (.66, .52, .42), (1, .97, .88))
    c.line([(W * .02, H * .11), (W * .62, H * .11)], 7, (.36, .32, .36), curve=False)
    x = 4
    for k in (0, 1, 2, 0, 1, 2):
        x += garment(c, x, H * .15, 1.02, kind=k) * .78
    for y in (.20, .37, .54):
        row(c, W * .68, W, H * y, folded, (8, 14), (.97, .93, .86))
    c.form(rect(-9, H * .56, W * .62, H * .575), (.60, .44, .34), 3)
    row(c, W * .02, W * .60, H * .70, lambda c, x, y: shoe(c, x, y, .85), (10, 18), (.97, .93, .86))
    counter(c, W * .10, W + 9, H * .80, (.90, .86, .78), (.62, .44, .32), 3)
    for q in range(3):
        folded(c, W * (.24 + .22 * q), H * .795, 1.1)
    for x in (.2, .5, .84):
        lamp(c, W * x, H * .055, (.24, .22, .26), .55)


def in_dondurma(c, W, H):
    room(c, (.62, .86, .78), (.80, .62, .54), (1, .98, .86))
    for i in range(12):
        c.form(rect(i * W / 6, 0, (i + .5) * W / 6, H * .93), (.96, .97, .90), 0, alpha=.35)
    pal = ((.98, .70, .74), (.98, .92, .76), (.52, .30, .20), (.70, .84, .52), (.98, .80, .44), (.66, .46, .66))
    for i in range(4):                                       # giant cones on the wall
        x, y = W * (.13 + .25 * i), H * .20
        c.form([(x - 27, y), (x + 27, y), (x, y + 92)], (.90, .64, .34), 7, .4, .4)
        for q in range(3):
            c.line([(x - 22 + q * 16, y + 2), (x - 6 + q * 7, y + 48)], 3, (.66, .40, .20), .8, False)
        for a, b, k in ((-15, -9, 0), (15, -9, 1), (0, -35, 2)):
            ball(c, x + a, y + b, 22, pal[(i * 2 + k) % 6])
    row(c, W * .03, W * .97, H * .53, lambda c, x, y: cup(c, x, y, 1.0, pal[:2] + ((.40, .68, .72),)), (10, 18), (.98, .96, .92))
    c.form(rect(-9, H * .60, W + 9, H * .97), (.97, .94, .90), 8, .3, .3)
    for i in range(6):                                       # tubs
        x = W * (i + .5) / 6
        c.form(rect(x - 38, H * .64, x + 38, H * .74, 5), (.80, .83, .85), 5, .4, .4)
        c.form(spline([(x - 34, H * .71), (x - 27, H * .645), (x - 6, H * .625), (x + 16, H * .635), (x + 32, H * .66), (x + 34, H * .71)]), pal[i], 13, .5, .35, strokes=3)
    for i in range(12):
        c.form(rect(i * W / 12, H * .77, (i + 1) * W / 12, H * .97), (.93, .46, .52) if i % 2 else (.99, .95, .88), 4, .2, .2, .1)
    c.form(rect(-9, H * .745, W + 9, H * .775), (.86, .88, .90), 4, .5, .4)


def record(c, x, y, r, col):
    c.shadow(oval(x, y, r), 3, 6, 6, .4, (.12, .06, .14))
    c.form(oval(x, y, r), (.12, .11, .14), 6, .4, .2)
    for q in (.86, .72, .58):
        c.line(oval(x, y, r * q, a1=361), 1.6, (.36, .35, .40), .8, False)
    c.line(oval(x, y, r * .72, a0=200, a1=250, n=8), r * .2, (.70, .70, .76), .4)
    c.form(oval(x, y, r * .36), col, 5, .3, .3)
    c.form(oval(x, y, r * .07), (.98, .95, .86), 0)


def sleeve(c, x, y, s=1.0):
    w = 62 * s
    a = pick(c, ((.90, .42, .28), (.96, .78, .34), (.28, .54, .60), (.60, .34, .56), (.90, .84, .70), (.24, .24, .34)))
    c.form(rect(x, y - w, x + w, y, 1), a, 5, .35, .35)
    b = pick(c, ((.98, .92, .76), (.92, .34, .30), (.30, .62, .66), (.98, .78, .34)))
    k = c.g.integers(3)
    if k == 0:
        c.form(oval(x + w / 2, y - w / 2, w * .3), b, 5, .3, .3)
    elif k == 1:
        c.form([(x, y), (x + w, y - w), (x + w, y - w * .4), (x + w * .6, y)], b, 0)
    else:
        for q in range(3):
            c.form(rect(x + 8, y - w * (.8 - .25 * q), x + w - 8, y - w * (.68 - .25 * q)), b, 0)
    return w


def in_plakci(c, W, H):
    room(c, (.44, .30, .50), (.38, .24, .26), (1, .78, .60))
    for i, (x, y) in enumerate(((.14, .15), (.40, .13), (.66, .16), (.89, .13))):
        record(c, W * x, H * y, 52, ((.88, .28, .24), (.97, .78, .30), (.30, .62, .64), (.92, .52, .30))[i])
    for y in (.45, .64):
        row(c, 0, W, H * y, sleeve, (5, 10), (.58, .36, .26))
    for i in range(3):                                       # crates full of sleeves
        a = W * (.02 + .33 * i)
        for q in range(15):
            c.form(rect(a + 6 + q * 9, H * .735 - (q * 37 % 11), a + 13 + q * 9, H * .84), pick(c, ((.90, .42, .28), (.96, .80, .40), (.30, .56, .62), (.62, .36, .58), (.94, .88, .76))), 3, .4, .4)
        c.form(rect(a, H * .80, a + W * .31, H * .93, 3), (.80, .56, .34), 6, .4, .4, strokes=3, sang=0)
        c.line([(a, H * .865), (a + W * .31, H * .865)], 4, (.46, .28, .20), .8, False)
    lamp(c, W * .53, H * .30, (.96, .66, .26), .6)


def in_tasarim(c, W, H):
    """Design shop: a pale gallery wall, large plain pictures, a chair, things on plinths."""
    room(c, (.80, .82, .76), (.66, .52, .40), (1, .95, .80), (.5, .36))
    ink, sun, sea, clay = (.20, .28, .44), (.96, .74, .28), (.28, .58, .58), (.88, .42, .30)

    def moon(x, y): c.form(oval(x, y - 14, 34, 34), sun, 5, .3, .3); c.form(rect(x - 62, y + 16, x + 62, y + 58), sea, 0); c.form(rect(x - 62, y + 38, x + 62, y + 58), ink, 0)

    def shapes(x, y): c.form(oval(x - 12, y + 18, 30, 40), clay, 4, .3, .3); c.form(oval(x + 16, y - 26, 26, 26), ink, 4, .3, .3); c.form(rect(x - 34, y - 60, x - 20, y + 4), sun, 0)
    picture(c, W * .06, H * .13, 150, 142, (.30, .26, .28), (.96, .90, .78), moon)
    picture(c, W * .43, H * .10, 108, 160, (.88, .72, .48), (.90, .88, .82), shapes)
    c.form(rect(W * .70, H * .20, W, H * .235, 2), (.72, .52, .34), 4, .3, .3)
    c.form(rect(W * .70, H * .42, W, H * .455, 2), (.72, .52, .34), 4, .3, .3)
    for x, y, k in ((.72, .20, .8), (.86, .20, 1.0), (.75, .42, 1.0), (.89, .42, .8)):
        vase(c, W * x, H * y, k, (clay, sea, sun, ink))
    c.line(spline([(W * .15, H * .92), (W * .10, H * .62), (W * .22, H * .47), (W * .36, H * .55)]), 5, (.82, .62, .30), curve=False)       # arc lamp
    c.form(oval(W * .36, H * .575, 32, 20), sun, 7, .5, .4)
    c.form(oval(W * .15, H * .925, 28, 7), (.30, .26, .28), 0)
    X, Y = W * .47, H * .92                                  # shell chair
    for q in (-26, 28):
        c.line([(X, Y - 60), (X + q, Y)], 6, (.72, .50, .30), curve=False)
    c.form(spline([(X - 46, Y - 132), (X - 14, Y - 128), (X + 2, Y - 84), (X + 52, Y - 78), (X + 46, Y - 54), (X - 22, Y - 52), (X - 50, Y - 92)]), clay, 12, .5, .4)
    for x, h, col in ((.70, 92, sea), (.86, 128, clay)):
        c.form(rect(W * x - 30, H * .93 - h, W * x + 30, H * .93, 2), (.95, .93, .87), 6, .3, .3)
        c.form(oval(W * x, H * .93 - h - 24, 25, 25), col, 9, .5, .4)


def guitar(c, x, y, s, col, neck=(.36, .20, .15)):
    """Hangs by its head from (x, y)."""
    c.form(rect(x - 5 * s, y, x + 5 * s, y + 92 * s, 1), neck, 3, .4, .4)
    c.form(rect(x - 9 * s, y - 14 * s, x + 9 * s, y + 6 * s, 3), neck, 3, .4, .4)
    c.form(spline([(x, y + 80 * s), (x + 24 * s, y + 88 * s), (x + 20 * s, y + 114 * s), (x + 34 * s, y + 142 * s), (x + 20 * s, y + 168 * s), (x - 20 * s, y + 168 * s), (x - 34 * s, y + 142 * s), (x - 20 * s, y + 114 * s), (x - 24 * s, y + 88 * s)]), col, 9, .5, .4)
    c.form(oval(x, y + 116 * s, 9 * s, 9 * s), (.22, .13, .12), 0)
    c.form(rect(x - 12 * s, y + 144 * s, x + 12 * s, y + 149 * s, 1), neck, 0)


def in_muzik(c, W, H):
    """Instrument shop: strings on the wall, a piano, a drum kit."""
    room(c, (.72, .52, .34), (.46, .28, .20), (1, .84, .54))
    c.form(rect(0, H * .045, W, H * .07), (.48, .29, .20), 4, .4, .4)
    for i, x in enumerate((.09, .25, .41, .57, .73, .90)):
        guitar(c, W * x, H * (.09 + .02 * (i % 2)), .98, ((.88, .54, .24), (.68, .22, .18), (.93, .74, .42), (.24, .38, .50), (.60, .32, .18), (.90, .62, .30))[i])
    X, Y = W * .24, H * .92                                  # drum kit
    for q, h in ((-86, 126), (92, 138)):
        c.line([(X + q, Y), (X + q, Y - h)], 4, (.62, .62, .64), curve=False)
        c.form(oval(X + q, Y - h, 40, 9), (.95, .76, .32), 4, .5, .3)
    for q in (-30, 32):
        c.form(rect(X + q - 27, Y - 122, X + q + 27, Y - 84, 5), (.76, .20, .18), 7, .5, .4)
        c.form(oval(X + q, Y - 122, 27, 8), (.96, .92, .82), 3, .3, .2)
    c.form(oval(X, Y - 46, 50, 48), (.76, .20, .18), 7, .5, .4)
    c.form(oval(X, Y - 46, 40, 38), (.96, .92, .82), 5, .3, .3)
    a, b = W * .54, W * .97                                  # upright piano
    c.form(rect(a, H * .585, b, H * .92, 4), (.34, .19, .16), 9, .5, .4)
    c.form(rect(a - 8, H * .725, b + 8, H * .775, 3), (.44, .25, .19), 5, .5, .4)
    c.form(rect(a + 4, H * .715, b - 4, H * .737), (.97, .94, .86), 0)
    for i in range(17):
        if i % 7 not in (2, 6):
            c.form(rect(a + 12 + i * 12, H * .715, a + 18 + i * 12, H * .728), (.16, .12, .14), 0)
    c.form(rect(a + 70, H * .62, b - 70, H * .70, 2), (.97, .93, .82), 4, .3, .3)
    lamp(c, W * .50, H * .34, (.90, .52, .24), .6)


# ---- rows of goods ---------------------------------------------------------------------------------------------------------------------
def heaps(c, W, H, cols, tray=(.80, .66, .44)):
    n = len(cols)
    for i, col in enumerate(cols):
        x, w = W * (i + .5) / n, W / n * .48
        c.form(spline([(x - w, H * .80), (x - w * .5, H * .36), (x, H * .16), (x + w * .5, H * .36), (x + w, H * .80)], n=5), col, 14, .5, .4, strokes=5, sang=-.8)
        c.form(rect(x - w, H * .68, x + w, H * .98, 4), tray, 7, .4, .4)


def line_up(fn, y=.94, bg=(.44, .29, .22), gap=(3, 9)):
    def f(c, W, H):
        c.a[:] = rgb(bg)
        c.wash(8, 160, 60, 0, .3, .06, .02, .5)
        row(c, -6, W + 12, H * y, fn, gap, lite(bg, .3), 9)
    return f


def dp_manav(c, W, H):
    c.a[:] = rgb((.30, .20, .18))
    for b, col in enumerate(((.86, .26, .20), (.52, .70, .28), (.96, .60, .22), (.44, .27, .46))):
        for k in range(4):
            for q in range(3 + k % 2):
                ball(c, W * b / 4 + 12 + (q + (0 if k % 2 else .5)) * 18, 16 + k * 28, 14, vary(col, c.g, .05, .03))
        if b:
            c.form(rect(W * b / 4 - 4, 0, W * b / 4 + 4, H), (.74, .52, .32), 4, .5, .5)


def dp_kasap(c, W, H):
    c.a[:] = rgb((.92, .92, .90))
    for i in range(4):
        x, y = 34 + i * 63, H * .36
        c.form(spline([(x - 28, y), (x - 12, y - 27), (x + 16, y - 23), (x + 28, y + 5), (x + 8, y + 27), (x - 20, y + 20)]), (.97, .88, .80), 5, .3, .3)
        c.form(spline([(x - 22, y), (x - 9, y - 20), (x + 13, y - 17), (x + 21, y + 4), (x + 5, y + 20), (x - 15, y + 14)]), (.80, .22, .22), 8, .4, .3)
        c.line([(x - 12, y - 4), (x + 2, y - 8), (x + 10, y + 6)], [2, 5, 2], (.98, .84, .78), .9)
    for i in range(9):
        c.form(oval(16 + i * 29, H * .84, 16, 10), vary((.70, .24, .18), c.g, .06, .02), 7, .5, .4)
    c.line([(0, H * .64), (W, H * .64)], 5, (.36, .62, .34), .9, False)


def dp_balikci(c, W, H):
    c.a[:] = rgb((.86, .93, .96))
    for i in range(70):
        c.form(oval(c.g.uniform(0, W), c.g.uniform(0, H), c.g.uniform(5, 10)), vary((.88, .95, .98), c.g, .05, .02), 4, .5, .35)
    for r in range(3):
        for i in range(4):
            fish(c, i * 74 - 22 + r * 20, H * (.20 + r * .31), 78, c.g.normal(0, .08))
    for i in range(3):
        c.form(oval(40 + i * 86, H * .5 + 22 * (i % 2), 11, 7), (.98, .86, .32), 4, .4, .3)


def dp_lokanta(c, W, H):
    c.a[:] = rgb((.80, .82, .84))
    for i, col in enumerate(((.84, .32, .16), (.44, .60, .26), (.94, .80, .46), (.62, .32, .18))):
        x0, x1 = W * i / 4 + 5, W * (i + 1) / 4 - 5
        c.form(rect(x0, 9, x1, H - 9, 7), shade(col, .3), 6, .1, .5)
        for q in range(16):
            c.form(oval(c.g.uniform(x0 + 9, x1 - 9), c.g.uniform(20, H - 20), c.g.uniform(7, 12), c.g.uniform(6, 9)), vary(col, c.g, .12, .05), 5, .45, .35)


def dp_baharat(c, W, H):
    c.a[:] = rgb((.40, .26, .19))
    heaps(c, W, H, ((.78, .18, .10), (.96, .72, .18), (.48, .56, .22), (.90, .48, .16)))


def dp_kahve(c, W, H):
    c.a[:] = rgb((.40, .26, .19))
    heaps(c, W, H, ((.36, .20, .13), (.52, .31, .18), (.27, .15, .12)), (.82, .70, .50))
    for _ in range(60):
        c.form(oval(c.g.uniform(0, W), c.g.uniform(H * .35, H * .66), 5, 3.6, rot=c.g.uniform(0, 180)), vary((.48, .27, .16), c.g, .16, .03), 2, .5, .4)


def dp_cicekci(c, W, H):
    c.a[:] = rgb((.28, .44, .24))
    for i in range(60):
        a, b = c.g.uniform(0, W), c.g.uniform(0, H)
        T.sprig(c, a, b, a + c.g.normal(0, 22), b - c.g.uniform(10, 34), 12, vary((.40, .62, .32), c.g, .14, .05))
    cols = ((.88, .22, .28), (.98, .82, .34), (.95, .60, .70), (.98, .95, .90), (.68, .46, .78))
    for i in range(44):
        a, b, r = (i * .618 % 1) * W, c.g.uniform(8, H - 14), c.g.uniform(9, 13)
        col = cols[int(a / W * 4.99)]
        for q in range(5):
            t = q * 1.2566 + i
            c.form(oval(a + math.cos(t) * r * .7, b + math.sin(t) * r * .7, r * .6), vary(col, c.g, .05, .02), 4, .35, .35)
        c.form(oval(a, b, r * .36), (.99, .88, .46), 0)


def dp_saatci(c, W, H):
    c.a[:] = rgb((.32, .16, .22))
    for i in range(4):
        clock(c, 32 + i * 64, H * .42, 27, pick(c, ((.86, .64, .30), (.76, .78, .82), (.52, .30, .20))))
        c.form(rect(20 + i * 64, H * .78, 44 + i * 64, H * .94, 3), (.86, .64, .30), 4, .4, .4)


def dp_hali(c, W, H):
    for i in range(3):
        rug(c, W * i / 3 + 2, -30, W * (i + 1) / 3 - 2, H - 16, RUGS[i])


def dp_dondurma(c, W, H):
    c.a[:] = rgb((.84, .87, .89))
    for i, col in enumerate(((.98, .70, .74), (.98, .92, .76), (.50, .29, .20), (.70, .84, .52))):
        x = W * (i + .5) / 4
        c.form(rect(x - 28, 7, x + 28, H - 7, 8), (.64, .68, .72), 6, .2, .5)
        c.form(spline([(x - 23, H * .82), (x - 24, H * .34), (x - 6, H * .16), (x + 14, H * .20), (x + 24, H * .44), (x + 22, H * .84)]), col, 13, .5, .35, strokes=5)
        c.line([(x - 14, H * .60), (x, H * .40), (x + 14, H * .56)], [3, 7, 3], lite(col, .6), .8)


def dp_elektronik(c, W, H):
    c.a[:] = rgb((.24, .30, .46))
    for i in range(2):
        screen(c, 6 + i * 126, 10, 116, H * .74, i)
        c.form(rect(46 + i * 126, H * .82, 82 + i * 126, H * .92), (.16, .16, .20), 3)


def dp_plakci(c, W, H):
    c.a[:] = rgb((.32, .20, .28))
    x = 4
    while x < W:
        x += sleeve(c, x, H * .90, .98) + 5
    c.form(rect(-4, H * .86, W + 4, H + 4), (.80, .56, .34), 5, .4, .4)


def two(a, b):
    def f(c, x, y):
        c.flip = not getattr(c, 'flip', False)
        return (a if c.flip else b)(c, x, y)
    return f


STRIPS = dict(bakkal=line_up(two(lambda c, x, y: jar(c, x, y, 1.15), lambda c, x, y: tin(c, x, y, .95))), manav=dp_manav, firin=line_up(lambda c, x, y: (loaf(c, x + 14, y - 34, 1.0), loaf(c, x, y, 1.08))[1], gap=(-10, -4)),
              pastane=line_up(lambda c, x, y: cake(c, x, y, .98, c.g.integers(1, 3)), bg=(.86, .62, .60)), kasap=dp_kasap, balikci=dp_balikci, lokanta=dp_lokanta,
              doner=lambda c, W, H: (c.a.__setitem__(slice(None), rgb((.84, .86, .88))), heaps(c, W, H, ((.86, .24, .18), (.50, .70, .28), (.96, .92, .84), (.70, .28, .42)), (.80, .82, .85))),
              kahve=dp_kahve, cay=line_up(lambda c, x, y: glassful(c, x, y, 1.9), bg=(.20, .42, .40), gap=(6, 12)), berber=line_up(lambda c, x, y: bottle(c, x, y, .98, ((.30, .58, .74), (.94, .92, .86), (.40, .66, .46), (.84, .32, .26))), bg=(.24, .32, .46), gap=(8, 16)),
              kuafor=line_up(lambda c, x, y: bottle(c, x, y, .98, ((.93, .52, .62), (.60, .44, .72), (.97, .90, .80), (.50, .74, .74))), bg=(.62, .44, .60), gap=(8, 16)),
              terzi=line_up(lambda c, x, y: (cloth(c, x + 20, y - 40, 1.15), cloth(c, x, y, 1.15))[1], gap=(0, 3), bg=(.50, .32, .28)), kitapci=line_up(lambda c, x, y: book(c, x, y, 1.35), gap=(0, 1)),
              eczane=line_up(lambda c, x, y: carton(c, x, y, 1.2, ((.98, .97, .94), (.60, .82, .84), (.94, .60, .52), (.98, .86, .56), (.50, .74, .56))), bg=(.66, .78, .70), gap=(2, 6)), baharat=dp_baharat, cicekci=dp_cicekci,
              kunduraci=line_up(lambda c, x, y: shoe(c, x, y, 1.75), y=.80, bg=(.80, .64, .46), gap=(8, 12)), hirdavat=line_up(lambda c, x, y: (paint(c, x + 3, y - 47, 1.12), paint(c, x, y, 1.12))[1], bg=(.36, .40, .46), gap=(2, 6)), saatci=dp_saatci,
              antikaci=line_up(lambda c, x, y: vase(c, x, y, 1.3), bg=(.34, .24, .30), gap=(8, 16)), oyuncakci=line_up(lambda c, x, y: toy(c, x, y, 1.25), bg=(.46, .68, .76), gap=(8, 14)), elektronik=dp_elektronik,
              hali=dp_hali, giyim=line_up(lambda c, x, y: folded(c, x, y, 1.4), bg=(.74, .64, .54), gap=(6, 12)), dondurma=dp_dondurma, plakci=dp_plakci)


# ---- icons the pilot does not have, same pen --------------------------------------------------------------------------------------------
def i_meat(p):
    p.line([(52, 30), (88, 62)], 24, p.ink)
    p.line([(52, 30), (86, 60)], 13, (.98, .92, .82))
    p.fill([(-70, -34), (-20, -60), (36, -50), (64, -10), (54, 34), (8, 50), (-46, 40), (-80, 6)], (.97, .86, .78), r=14)
    p.fill([(-54, -26), (-14, -45), (30, -36), (48, -6), (38, 24), (4, 36), (-38, 28), (-62, 4)], (.80, .22, .20), 4.5, r=14, hi=.6)
    p.fill(oval(-22, -6, 13, 11), (.98, .90, .80), 3.5, False, 5, strokes=0)
    p.line([(6, -26), (22, -8), (14, 18)], [2, 7, 2], (.98, .76, .70), .9)


def i_doner(p):
    p.line([(0, -84), (0, 80)], [7, 7], p.ink)
    for q in range(6):
        w = 58 - q * 6
        p.fill(oval(0, -44 + q * 19, w, 14), ((.72, .38, .18), (.82, .48, .24))[q % 2], 4.5, False, 8)
    p.fill(oval(0, -64, 15), (.84, .22, .16), 4.5, False, 6)
    p.fill(rect(-46, 66, 46, 78, 4), (.80, .82, .85), 4.5, False, 5, strokes=0)


def i_spice(p):
    for x, col in ((-50, (.80, .20, .12)), (50, (.52, .60, .26)), (0, (.95, .70, .20))):
        y = 14 if x == 0 else 0
        p.fill([(x - 34, y), (x - 14, y - 38), (x, y - 52), (x + 14, y - 38), (x + 34, y)], col, 5, r=12, hi=.6)
        p.fill([(x - 40, y - 4), (x, y + 8), (x + 40, y - 4), (x + 34, y + 50), (x - 34, y + 50)], (.86, .72, .48), 5, r=10)


def i_cross(p):
    p.fill([(-24, -72), (24, -72), (24, -24), (72, -24), (72, 24), (24, 24), (24, 72), (-24, 72), (-24, 24), (-72, 24), (-72, -24), (-24, -24)], (.18, .62, .36), 6, False, 12)
    p.line([(0, 50), (0, -50)], [6, 6], (.96, .98, .92))
    p.line([(14, -42), (-16, -26), (16, -4), (-14, 16), (10, 34)], [4, 8, 8, 8, 3], (.96, .98, .92))


def i_teddy(p):
    col = (.78, .50, .28)
    for x, y, r in ((-38, -52, 17), (38, -52, 17), (-46, 26, 17), (46, 26, 17), (-28, 66, 18), (28, 66, 18)):
        p.fill(oval(x, y, r), col, 5, False, 8, strokes=0)
    p.fill(oval(0, 34, 42, 40), col, 5, False, 14)
    p.fill(oval(0, -26, 45, 38), lite(col, .12), 5, False, 14)
    p.fill(oval(0, -14, 20, 15), (.98, .88, .70), 3.5, False, 5, strokes=0)
    for x, y in ((-18, -36), (18, -36), (0, -20)):
        p.c.form(p.P(oval(x, y, 5.5)), p.ink, 0)
    p.fill([(0, 6), (-20, -4), (-20, 16), (0, 8), (20, 16), (20, -4)], (.82, .22, .20), 3.5, False, 4, strokes=0)


def i_tv(p):
    p.line([(-26, -84), (0, -52), (30, -88)], [5, 6, 5])
    p.fill(rect(-80, -54, 80, 52, 14), (.62, .36, .22), 5.5, False, 12)
    p.fill(rect(-66, -42, 38, 40, 10), (.52, .80, .86), 4.5, False, 9)
    p.line([(-54, 22), (-30, -4), (-10, 14), (12, -14), (28, 6)], [5, 6, 5], (.98, .92, .60))
    for y in (-24, 0):
        p.fill(oval(59, y, 9), (.95, .84, .56), 3.5, False, 4, strokes=0)
    for x in (-46, 46):
        p.line([(x, 54), (x * 1.2, 72)], 9, curve=False)


def i_carpet(p):
    for i, (d, col) in enumerate(((0, (.72, .18, .17)), (11, (.95, .80, .50)), (19, (.18, .28, .46)))):
        p.fill(rect(-78 + d, -50 + d, 78 - d, 50 - d), col, 5.5 if not i else 0, False, 6 if not i else 0, strokes=3)
    for x in (-32, 0, 32):
        p.fill([(x, -26), (x + 15, 0), (x, 26), (x - 15, 0)], (.90, .52, .24), 3, False, 4, strokes=0)
        p.c.form(p.P([(x, -11), (x + 7, 0), (x, 11), (x - 7, 0)]), (.97, .90, .68), 0)
    for y in range(-46, 50, 11):
        for s in (-1, 1):
            p.line([(s * 80, y), (s * 93, y)], [5, 3], (.94, .84, .62), curve=False)


def i_dress(p):
    p.line([(0, -58), (6, -72), (-6, -82), (-12, -72)], [5, 5])
    p.line([(-36, -44), (0, -60), (36, -44)], [6, 7, 6])
    p.fill([(-26, -52), (-12, -50), (0, -38), (12, -50), (26, -52), (30, -22), (18, 4), (58, 72), (-58, 72), (-18, 4), (-30, -22)], (.86, .30, .34), 5.5, False, 12, hi=.6)
    p.line([(-20, 3), (20, 3)], [9, 9], (.98, .84, .46), curve=False)
    for x in (-24, 0, 26):
        p.line([(x * .4, 12), (x, 66)], [2, 6], (.97, .62, .60), .8, False)


def i_cone(p):
    p.fill([(-32, -2), (32, -2), (4, 84), (-4, 84)], (.90, .62, .30), 5.5, False, 10)
    for q in range(3):
        p.line([(-22 + q * 18, 2), (-6 + q * 9, 40)], [3, 3], (.58, .32, .16), curve=False)
        p.line([(22 - q * 18, 2), (6 - q * 9, 40)], [3, 3], (.58, .32, .16), curve=False)
    for x, y, col in ((-22, -18, (.97, .64, .70)), (22, -18, (.98, .92, .72)), (0, -48, (.52, .30, .20))):
        p.fill(oval(x, y, 26), col, 5, False, 14, hi=.7)


def i_vinyl(p):
    p.fill(oval(-8, 0, 74), (.14, .12, .15), 5, False, 10)
    for r in (62, 52, 42):
        p.line(oval(-8, 0, r, a1=361), 2.2, (.46, .44, .50), curve=False)
    p.fill(oval(-8, 0, 27), (.88, .30, .22), 3.5, False, 6, strokes=0)
    p.c.form(p.P(oval(-8, 0, 5)), (.98, .94, .82), 0)
    p.line([(84, -66), (78, -8), (34, 26)], [9, 8, 7])
    p.line([(84, -64), (78, -9), (36, 24)], [4, 4, 3], (.88, .88, .90))


def i_dryer(p):
    p.fill([(-10, 20), (22, 20), (30, 78), (0, 78)], (.62, .30, .50), 5.5, False, 8)
    p.fill([(-84, -34), (-20, -46), (40, -50), (72, -20), (60, 16), (30, 28), (-20, 18), (-84, 10)], (.90, .44, .58), 5.5, r=16, hi=.6)
    p.fill(rect(-98, -40, -78, 16, 4), (.28, .22, .30), 4.5, False, 4, strokes=0)
    p.fill(oval(36, -12, 17), (.98, .86, .80), 4, False, 5, strokes=0)


def i_hammer(p):
    p.fill([(-66, 64), (-54, 76), (34, -22), (22, -34)], (.80, .52, .28), 5.5, False, 8)
    p.fill([(-10, -60), (12, -78), (76, -14), (60, 6), (38, -14), (22, -30)], (.58, .64, .70), 5.5, False, 8, hi=.6)
    p.line([(-62, -40), (-26, -8), (40, 52), (66, 74)], [16, 20, 18, 12])
    p.line([(-60, -38), (-26, -8), (40, 52), (64, 72)], [7, 9, 8, 5], (.80, .84, .88))
    p.fill(oval(-66, -46, 21), (.80, .84, .88), 5, False, 7, strokes=0)
    p.fill([(-72, -76), (-58, -76), (-60, -48), (-72, -48)], PARCH, 0, False, 0, strokes=0)


def i_apple(p):
    for x, y, r, col in ((-34, 20, 40, (.84, .24, .18)), (36, 24, 37, (.94, .56, .18)), (4, -26, 34, (.60, .74, .28))):
        p.fill(oval(x, y, r), col, 5.5, False, 16, hi=.6)
    p.line([(4, -56), (8, -76)], [6, 4])
    p.fill([(8, -66), (30, -86), (48, -72), (28, -58)], (.36, .58, .28), 4)


def i_house(p):
    p.fill(rect(-48, -12, 48, 66), (.97, .90, .74), 5.5, False, 9)
    p.fill([(-72, -8), (0, -74), (72, -8)], (.80, .28, .20), 5.5, False, 9)
    p.fill(rect(-13, 22, 13, 66), (.34, .50, .52), 4.5, False, 5, strokes=0)


BLADES = dict(apple=((.88, .92, .76), (.42, .58, .28), i_apple), meat=((.95, .88, .78), (.66, .18, .17), i_meat), doner=((.95, .76, .38), (.62, .20, .16), i_doner), spice=((.24, .42, .40), (.86, .58, .24), i_spice), cross=((.95, .96, .90), (.16, .54, .34), i_cross),
              ewer=((.30, .25, .42), (.80, .56, .26), T.i_ewer), teddy=((.52, .76, .84), (.92, .66, .26), i_teddy), tv=((.92, .84, .66), (.22, .34, .56), i_tv), carpet=((.93, .82, .60), (.52, .18, .20), i_carpet), dress=((.86, .89, .86), (.44, .32, .40), i_dress),
              cone=((.64, .86, .80), (.90, .46, .50), i_cone), vinyl=((.95, .74, .36), (.42, .26, .48), i_vinyl), cake=((.96, .84, .80), (.70, .28, .38), T.i_cake), dryer=((.95, .88, .84), (.56, .38, .64), i_dryer), hammer=(PARCH, (.24, .36, .50), i_hammer), apron=((.93, .87, .72), (.58, .32, .20), T.i_jar))

# ---- name boards --------------------------------------------------------------------------------------------------------------------------
#           field, border, letters
PAL = dict(g=(DGREEN, GOLD, CREAMY), c=(CREAMF, (.62, .30, .18), (.60, .16, .13)), t=(TEALC, CREAMY, CREAMY), r=((.74, .20, .16), GOLD, CREAMY), m=(MUSTARD, (.55, .16, .14), (.46, .12, .12)),
           n=(NAVY, (.84, .62, .30), CREAMY), w=(OXBLOOD, GOLD, GOLD), b=((.31, .21, .20), (.86, .62, .34), (.97, .86, .64)), p=((.95, .77, .74), (.70, .24, .32), (.62, .14, .26)), o=((.88, .46, .20), CREAMY, CREAMY),
           s=((.62, .80, .84), (.20, .32, .48), (.16, .24, .42)), l=((.42, .32, .54), (.93, .80, .56), (.99, .90, .70)), v=((.46, .60, .30), CREAMY, CREAMY), e=((.93, .95, .88), (.18, .54, .34), (.12, .46, .28)), k=((.17, .17, .20), (.88, .66, .32), (.97, .82, .46)))
COOP, ELEPH, ROCK, BROAD, GEO, SHOW, BOOK, GILL, IMP, BERN, BRL, ALG, SCHL = ('COOPBL.TTF', 'ELEPHNT.TTF', 'ROCKEB.TTF', 'BROADW.TTF', 'georgiaz.ttf', 'SHOWG.TTF', 'BOOKOSB.TTF', 'GILLUBCD.TTF', 'impact.ttf', 'BERNHC.TTF', 'BRLNSB.TTF', 'ALGER.TTF', 'SCHLBKB.TTF')
NAMES = {  # K_sign_f_<name>: (text, font, PAL, icon)
    'aktar': ('AKTAR', ELEPH, 'g', i_spice), 'anahtarci': ('ANAHTARCI', IMP, 'm', T.i_key), 'antikaci': ('ANTİKACI', ALG, 'b', T.i_ewer), 'ayakkabici': ('AYAKKABICI', SCHL, 't', T.i_shoe),
    'baharat': ('BAHARAT', COOP, 'o', i_spice), 'bakirci': ('BAKIRCI', ELEPH, 'w', T.i_cezve), 'bakkal': ('BAKKAL', BRL, 'm', T.i_grapes), 'baklavaci': ('BAKLAVACI', BOOK, 'w', None),
    'balik_lokantasi': ('BALIK LOKANTASI', BERN, 's', T.i_fish), 'balikci': ('BALIKÇI', BERN, 't', T.i_fish), 'berber': ('BERBER', BROAD, 'n', T.i_barber), 'bisikletci': ('BİSİKLETÇİ', GILL, 'v', None),
    'borekci': ('BÖREKÇİ', ROCK, 'm', None), 'bozaci': ('BOZACI', ELEPH, 'c', None), 'bufe': ('BÜFE', GILL, 'r', T.i_cup), 'cantaci': ('ÇANTACI', BOOK, 'b', None), 'cay_ocagi': ('ÇAY OCAĞI', COOP, 'g', T.i_tea),
    'cicekci': ('ÇİÇEKÇİ', COOP, 'v', T.i_pot), 'cig_kofteci': ('ÇİĞ KÖFTECİ', GILL, 'v', None), 'cinaralti': ('ÇINARALTI', COOP, 'g', T.i_tea), 'corbaci': ('ÇORBACI', SHOW, 'o', T.i_soup),
    'dondurma': ('DONDURMA', COOP, 'p', i_cone), 'donerci': ('DÖNERCİ', IMP, 'm', i_doner), 'eczane': ('ECZANE', GILL, 'e', i_cross), 'elektronik': ('ELEKTRONİK', GILL, 'n', i_tv), 'emlak': ('EMLAK', GILL, 's', i_house),
    'erkek_kuaforu': ('ERKEK KUAFÖRÜ', BERN, 'n', T.i_scissors), 'esnaf_lokantasi': ('ESNAF LOKANTASI', BERN, 'g', T.i_soup), 'fidanlik': ('FİDANLIK', COOP, 'g', T.i_pot), 'firin': ('FIRIN', ELEPH, 'c', T.i_bread),
    'fotografci': ('FOTOĞRAFÇI', GILL, 'k', None), 'gazozcu': ('GAZOZCU', SHOW, 'm', None), 'gozlemeci': ('GÖZLEMECİ', BRL, 'v', None), 'gozlukcu': ('GÖZLÜKÇÜ', GILL, 'e', None), 'hali': ('HALI', ALG, 'w', i_carpet),
    'hediyelik': ('HEDİYELİK', COOP, 'r', None), 'hirdavat': ('HIRDAVAT', IMP, 'n', i_hammer), 'iskembeci': ('İŞKEMBECİ', ROCK, 't', T.i_soup), 'kasap': ('KASAP', ROCK, 'r', i_meat), 'kebap': ('KEBAP', SHOW, 'r', i_doner),
    'kiraathane': ('KIRAATHANE', BOOK, 'b', T.i_tea), 'kirtasiye': ('KIRTASİYE', BRL, 's', None), 'kitapci': ('KİTAPÇI', BOOK, 'b', T.i_book), 'kofteci': ('KÖFTECİ', ROCK, 'r', None), 'kokorecci': ('KOKOREÇÇİ', IMP, 'w', None),
    'koy_urunleri': ('KÖY ÜRÜNLERİ', BERN, 'c', T.i_jar), 'kuafor': ('KUAFÖR', BROAD, 'l', i_dryer), 'kunduraci': ('KUNDURACI', SCHL, 'g', T.i_shoe), 'kunefeci': ('KÜNEFECİ', COOP, 'o', None),
    'kuru_kahveci': ('KURU KAHVECİ', BERN, 'b', T.i_cezve), 'kuru_temizleme': ('KURU TEMİZLEME', BERN, 's', i_dress), 'kuruyemis': ('KURUYEMİŞ', ROCK, 'b', None), 'kuyumcu': ('KUYUMCU', GEO, 'k', None),
    'lahmacun': ('LAHMACUN', SHOW, 'o', None), 'lale_cicek': ('LALE ÇİÇEK', BRL, 'p', T.i_pot), 'lokanta': ('LOKANTA', SHOW, 'r', T.i_soup), 'manav': ('MANAV', GILL, 'v', T.i_pomegranate), 'manifatura': ('MANİFATURA', BOOK, 'w', None),
    'manti_evi': ('MANTI EVİ', BRL, 'c', T.i_soup), 'market': ('MARKET', GILL, 'o', i_apple), 'meyhane': ('MEYHANE', ELEPH, 'n', T.i_grapes), 'midyeci': ('MİDYECİ', BERN, 'n', T.i_fish), 'muhallebici': ('MUHALLEBİCİ', BERN, 'p', T.i_cake),
    'nalbur': ('NALBUR', IMP, 'o', i_hammer), 'ocakbasi': ('OCAKBAŞI', ROCK, 'k', None), 'oyuncakci': ('OYUNCAKÇI', COOP, 'm', i_teddy), 'pastane': ('PASTANE', ELEPH, 'p', T.i_cake), 'petshop': ('PETSHOP', GILL, 't', None),
    'peynirci': ('PEYNİRCİ', COOP, 'm', None), 'pideci': ('PİDECİ', ROCK, 'm', None), 'pilavci': ('PİLAVCI', COOP, 't', T.i_soup), 'plakci': ('PLAKÇI', BROAD, 'l', i_vinyl), 'saatci': ('SAATÇİ', GEO, 'w', T.i_clock),
    'sahaf': ('SAHAF', ELEPH, 'c', T.i_book), 'salepci': ('SALEPÇİ', ROCK, 'l', T.i_cup), 'sarkuteri': ('ŞARKÜTERİ', BOOK, 'r', None), 'sen_kahve': ('ŞEN KAHVE', GEO, 't', T.i_cezve), 'simitci': ('SİMİTÇİ', COOP, 't', T.i_simit),
    'tatlici': ('TATLICI', ROCK, 'o', T.i_cake), 'terzi': ('TERZİ', BOOK, 'p', T.i_thread), 'tuhafiye': ('TUHAFİYE', SCHL, 'p', None), 'tursucu': ('TURŞUCU', COOP, 'v', T.i_jar), 'uc_kardesler': ('ÜÇ KARDEŞLER', BERN, 'n', None),
    'yorganci': ('YORGANCI', COOP, 'm', None), 'zeytinci': ('ZEYTİNCİ', GEO, 'g', None), 'zuccaciye': ('ZÜCCACİYE', SCHL, 's', T.i_ewer)}

BOARD_H, END, CAP, ICON = 66, 13, 34, 58   # px in the atlas: board height, plain end of a board, height of the capitals, room of an icon


def text_width(text, font):
    f = ImageFont.truetype(T.FONTS + font, 200)
    return math.ceil((f.getlength(text.translate(str.maketrans('İŞĞ', 'ISG'))) + 5 * len(text)) * CAP / -f.getbbox('H', anchor='ls')[1])


def layout():
    """Cells in core.CELLS form: (x, y, w, h in 128 px units, metres of the width)."""
    out = {}

    def cell(name, x, y, w, h, m): out[name] = x / 128, y / 128, w / 128, h / 128, m
    for i, t in enumerate(TRADES):
        cell(f'in_{t}', i % 8 * 256, i // 8 * 256, 256, 256, 2.1)
        col = i // 4 if i < 20 else 9
        cell(f'dp_{t}', *((768 + col * 128, 768 + i % 4 * 64) if i < 24 else (1152 + (i - 24) * 128, 1982)), 128, 64, 1.0)
    for i, t in enumerate(ROOMS[len(TRADES):]):
        cell(f'in_{t}', 1408 + i * 256, 768, 256, 256, 2.1)
    for i in range(len(SWATCH)):
        cell(f'sw{i}', i * 48, 1982, 48, 48, .5)
    for i, k in enumerate(BLADES):
        cell(f'bl_{k}', i * 128, 1024, 128, 96, .9)
    rows = []
    for k in sorted(NAMES, key=lambda k: (-board_width(k), k)):
        w = board_width(k)
        r = next((r for r in rows if r[0] + w <= ATLAS), None)
        if r is None:
            rows.append(r := [0, 1120 + len(rows) * BOARD_H])
            assert r[1] + BOARD_H <= 1982, f'no room for {k}'
        cell(f'fa_{k}', r[0], r[1], w, BOARD_H, w / BOARD_H * .55)
        r[0] += w
    return out


def board_width(k):
    text, font, _, icon = NAMES[k]
    room_ = 360 - 2 * END - (ICON if icon else 0)            # 3 m of board at most
    return (min(text_width(text, font), room_) + 2 * END + (ICON if icon else 0) + 1) // 2 * 2


# ---- painting one cell ------------------------------------------------------------------------------------------------------------------------
def night_of(c, k=1.0):
    """The same picture by lamplight: warm, but every trade keeps its colours."""
    lights = T.lamplight(c, .5, .5 * c.h / c.w, .62).a * .55 + rgb((1, .86, .60)) * .45
    pic = c.a * .82 + c.a.mean(2, keepdims=True) * .18
    return np.clip(lights * (.10 + 1.02 * pic) * k, 0, 1)


def fascia(c, k):
    text, font, pal, icon = NAMES[k]
    field, border, ink = PAL[pal]
    W, H, g = c.w, c.h, c.g
    T.board(c, field, border, 8, border, 3)
    dark = rgb(field).mean() < rgb(ink).mean()
    end = END * 2
    x0, x1 = end, W - end
    if icon:
        left = sum(map(ord, k)) % 3 > 0
        ix = end + 57 if left else W - end - 57
        s = .52
        if rgb(field).mean() < .66 and icon is not T.i_fish:
            c.form(oval(ix, H / 2, 51), border, 6, .4, .4)
            c.form(oval(ix, H / 2, 46), CREAMF, 7, .1, .2)
            s = .43
        icon(Pen(c, ix, H / 2 + 1, s))
        x0, x1 = (x0 + ICON * 2 - 2, x1) if left else (x0, x1 - ICON * 2 + 2)
    x0, x1 = x0 + 5, x1 - 5
    marked = any(q in 'İĞÖÜŞÇ' for q in text)
    m, mid = T.lettering(text, font, CAP * 2 - (4 if marked else 0), x1 - x0, g)
    lim = H - 42
    if m.shape[0] > lim:                                     # accents above and below: a little smaller
        m, mid = T.lettering(text, font, (CAP * 2 - 4) * lim / m.shape[0], x1 - x0, g)
    m = T.wobble(m, .7, 16, g)
    h, w = m.shape
    X, Y = int((x0 + x1 - w) / 2), int(np.clip(H / 2 + 2 - mid, 21, H - 20 - h))
    pad = np.pad(m, 12)
    c.put(T.blur(pad, 1.4) * (.75 if dark else .5), X - 12 + 4, Y - 12 + 5, shade(field, .8) if dark else mix(field, (.62, .40, .30), .5))
    t = np.linspace(0, 1, h)[:, None, None]
    c.put(m, X, Y, ((lite(ink, .35 if dark else .07) * (1 - t) + shade(ink, .16) * t) * np.ones((1, w, 1))).astype('f4'))


def paint_cell(name):
    kind, _, k = name.partition('_')
    x, y, w, h, _ = layout()[name]
    c = Canvas(round(w * T.PX), round(h * T.PX), (.5, .4, .35), seed=name)
    if kind == 'in':
        globals()[name](c, c.w, c.h)
        c.a = T.blur(c.a, .9)
        yy, xx = np.mgrid[0:c.h, 0:c.w].astype('f4')
        c.put(step(c.h * .16, 0, yy) * .34, 0, 0, (.16, .10, .16))          # under the ceiling
        glow = night_of(c, 1.05)
        c.a = np.clip(c.a, 0, 1) ** .78                      # it always stands in the shade of the shop
    elif kind == 'dp':
        STRIPS[k](c, c.w, c.h)
        glow = night_of(c, .92)
    elif kind == 'bl':
        field, rim, icon = BLADES[k]
        T.board(c, field, rim, 20)
        icon(Pen(c, c.w / 2, c.h / 2 + 3, .84))
        glow = c.a * .35
    elif kind == 'fa':
        fascia(c, k)
        glow = c.a * .35
    else:
        c.a[:] = rgb(SWATCH[int(name[2:])])
        c.wash(8, 50, 26, .5, .6, .03, .01, .4)
        glow = night_of(c, .55)
    return name, T.small(c.a), T.small(T.small(glow))


def main(want):
    cells = layout()
    names = [n for n in cells if not want or n.startswith(tuple(want))]
    with ProcessPoolExecutor(8) as pool:
        done = list(pool.map(paint_cell, names, chunksize=2))
    if want:
        for n, p, q in done:
            T.to_image(p).save(Path(os.environ.get('TEX_OUT', '.')) / f'{n}.png')
            T.to_image(q).save(Path(os.environ.get('TEX_OUT', '.')) / f'{n}_glow.png')
        return
    atlas, glow = np.full((ATLAS, ATLAS, 3), .45, 'f4'), np.zeros((ATLAS // 2, ATLAS // 2, 3), 'f4')
    for n, p, q in done:
        x, y = (round(v * 128) for v in cells[n][:2])
        atlas[y:y + p.shape[0], x:x + p.shape[1]] = p
        glow[y // 2:y // 2 + q.shape[0], x // 2:x // 2 + q.shape[1]] = q
    for a, f, quality in ((atlas, 'kit3_shop.webp', 88), (glow, 'kit3_shop_glow.webp', 80)):
        T.to_image(a).save(OUT / f, quality=quality, method=6)
        print(f, os.path.getsize(OUT / f) // 1024, 'KB')


if __name__ == '__main__':
    main(sys.argv[1:])
