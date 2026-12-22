"""python tools/map/pilot/textures.py [cell-prefix ...]
Paints the texture set of the ?pilot street with numpy + Pillow into public/map/pilot/: atlas.webp (layout = CELLS in
core.py), atlas_glow.webp (night glow, same layout at half size), cobble.webp (4 x 4 m), paving.webp (2.4 x 2.4 m).
With arguments only those cells are painted and saved as PNG into $TEX_OUT (previews; nothing in public/ is touched).

Everything is painted at twice the final size and averaged down. Colours are sRGB floats 0..1; a painter mixes in
sRGB, so the brushes do too. Light comes from the top left: warm on lit edges, cool violet in the shade.
"""
import math
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from core import ATLAS, CELLS

OUT = Path(__file__).resolve().parents[3] / 'public/map/pilot'
FONTS = 'C:/Windows/Fonts/'
S = 2                                   # supersampling
PX = ATLAS // 16 * S                    # working pixels per atlas unit
WARM, COOL = np.array((1, .93, .76), 'f4'), np.array((.36, .27, .46), 'f4')
DUSK = np.array((.50, .44, .49), 'f4')  # shade of the near-neutral cells, whose hue comes from the vertex colour


# ---- colour -------------------------------------------------------------------------------------------------------
def rgb(c):
    if isinstance(c, int):
        c = ((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255)
    return np.array(c, 'f4')


def mix(a, b, t): return rgb(a) * (1 - t) + rgb(b) * t
def lite(c, k, to=WARM): return mix(c, np.maximum(to, rgb(c)) if to is WARM else to, k)


def shade(c, k, tone=COOL):
    """Into the shadow: darker and towards violet, never grey."""
    c = rgb(c)
    return c * (1 - k) + (c * tone * 1.1 + tone * .12) * k


def vary(c, g, v=.04, h=.015):
    """The same colour as the painter's next brush load: a little lighter or darker, warmer or cooler."""
    a, b = 1 + np.clip(g.normal(0, v), -1.7 * v, 1.7 * v), np.clip(g.normal(0, h), -1.7 * h, 1.7 * h)   # no odd one out
    return np.clip(rgb(c) * a * np.array((1 + b, 1, 1 - b), 'f4'), 0, 1)


# ---- filters ------------------------------------------------------------------------------------------------------
def blur(a, r, wrap=False):
    """Gaussian of sigma r (three box passes)."""
    k = int(round((math.sqrt(4 * r * r + 1) - 1) / 2))
    if k < 1:
        return a
    for axis in (0, 1):
        a = np.moveaxis(a, axis, 0)
        for _ in range(3):
            p = np.pad(a, [(k + 1, k)] + [(0, 0)] * (a.ndim - 1), mode='wrap' if wrap else 'edge')
            c = np.cumsum(p, 0, dtype='f8')
            a = ((c[2 * k + 1:] - c[:-2 * k - 1]) / (2 * k + 1)).astype('f4')
        a = np.moveaxis(a, 0, axis)
    return a


def noise(w, h, r, g, wrap=False):
    """Smooth field of feature size r, mean 0, sd 1."""
    q = max(1, int(r // 4))             # painted small, scaled up
    n = blur(g.normal(size=(max(4, h // q), max(4, w // q))).astype('f4'), r / q, wrap)
    if q > 1:
        n = sample(n, *np.meshgrid(np.arange(w) * n.shape[1] / w, np.arange(h) * n.shape[0] / h), wrap)
    return (n - n.mean()) / (n.std() + 1e-9)


def sample(a, x, y, wrap=False):
    """Bilinear lookup."""
    h, w = a.shape[:2]
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0).astype('f4'), (y - y0).astype('f4')
    if a.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    i = (lambda v, n: v % n) if wrap else (lambda v, n: np.clip(v, 0, n - 1))
    xa, xb, ya, yb = i(x0, w), i(x0 + 1, w), i(y0, h), i(y0 + 1, h)
    return (a[ya, xa] * (1 - fx) + a[ya, xb] * fx) * (1 - fy) + (a[yb, xa] * (1 - fx) + a[yb, xb] * fx) * fy


def wobble(a, amp, r, g, wrap=False):
    """Hand-cut edges: shifts the picture by a smooth field of a few pixels."""
    h, w = a.shape[:2]
    x, y = np.meshgrid(np.arange(w), np.arange(h))
    return sample(a, x + noise(w, h, r, g, wrap) * amp, y + noise(w, h, r, g, wrap) * amp, wrap)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---- curves -------------------------------------------------------------------------------------------------------
def spline(pts, closed=True, n=8):
    """Catmull-Rom through the points."""
    p = np.array(pts, 'f8')
    p = np.vstack([p[-1:], p, p[:2]]) if closed else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
           for a, b, c, d in zip(p, p[1:], p[2:], p[3:])]
    if not closed:
        out.append(p[-2:-1])
    return np.vstack(out)


def ribbon(pts, w):
    """Outline of a brush line of width w (number or one per control point, spread along the line)."""
    p = np.array(pts, 'f8')
    d = np.gradient(p, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1) / (np.hypot(*d.T)[:, None] + 1e-9)
    w = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, np.size(w)), np.atleast_1d(w))[:, None] / 2
    return np.vstack([p + n * w, (p - n * w)[::-1]])


def oval(cx, cy, rx, ry=None, a0=0, a1=360, n=40, rot=0):
    ry = rx if ry is None else ry
    t = np.radians(np.linspace(a0, a1, n, endpoint=a1 - a0 != 360))
    x, y, c, s = np.cos(t) * rx, np.sin(t) * ry, math.cos(math.radians(rot)), math.sin(math.radians(rot))
    return np.stack([cx + x * c - y * s, cy + x * s + y * c], 1)


def rect(x0, y0, x1, y1, r=0):
    if r <= 0:
        return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 'f8')
    return np.vstack([oval(x1 - r, y0 + r, r, a0=-90, a1=0, n=6), oval(x1 - r, y1 - r, r, a0=0, a1=90, n=6),
                      oval(x0 + r, y1 - r, r, a0=90, a1=180, n=6), oval(x0 + r, y0 + r, r, a0=180, a1=270, n=6)])


# ---- canvas and brushes -------------------------------------------------------------------------------------------
_bg = np.random.default_rng(5)
BRISTLE = np.stack([np.interp(np.linspace(0, 8, 65), np.arange(9), _bg.uniform(0, 1, 9)) * .6
                    + np.interp(np.linspace(0, 22, 65), np.arange(23), _bg.uniform(0, 1, 23)) * .4 for _ in range(48)])


class Canvas:
    def __init__(self, w, h, col=(1, 1, 1), wrap=False, seed='x', tone=COOL):
        self.w, self.h, self.wrap, self.tone, self.light = int(w), int(h), wrap, tone, WARM
        self.a = np.empty((self.h, self.w, 3), 'f4')
        self.a[:] = rgb(col)
        self.g = np.random.default_rng(zlib.crc32(str(seed).encode()))

    def window(self, x0, y0, x1, y1):
        """Index of a rectangle: (array index, slice of the patch that lands on the canvas). None if outside."""
        if self.wrap:
            return np.ix_(np.arange(y0, y1) % self.h, np.arange(x0, x1) % self.w), (slice(None), slice(None))
        X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x1, self.w), min(y1, self.h)
        if X0 >= X1 or Y0 >= Y1:
            return None
        return (slice(Y0, Y1), slice(X0, X1)), (slice(Y0 - y0, Y1 - y0), slice(X0 - x0, X1 - x0))

    def put(self, m, x0, y0, col):
        """Blend a colour (or picture) through the mask patch m at (x0, y0)."""
        q = self.window(x0, y0, x0 + m.shape[1], y0 + m.shape[0])
        if q is None:
            return
        i, s = q
        m = m[s][..., None]
        col = np.asarray(col, 'f4')
        b = self.a[i]
        self.a[i] = b + ((col[s] if col.ndim == 3 else col) - b) * m

    def dab(self, x, y, ang, L, W, col, alpha=.5, clip=None, soft=.5):
        """One brush stroke: length L, width W, ragged bristle ends, soft sides. clip: (mask, x0, y0)."""
        c, s = math.cos(ang), math.sin(ang)
        ex, ey = (abs(c) * L + abs(s) * W) / 2 + 1, (abs(s) * L + abs(c) * W) / 2 + 1
        x0, x1, y0, y1 = int(x - ex), int(x + ex) + 1, int(y - ey), int(y + ey) + 1
        if clip:
            m, cx, cy = clip
            x0, y0, x1, y1 = max(x0, cx), max(y0, cy), min(x1, cx + m.shape[1]), min(y1, cy + m.shape[0])
            if x0 >= x1 or y0 >= y1:
                return
        dx, dy = np.arange(x0, x1, dtype='f4') - x, (np.arange(y0, y1, dtype='f4') - y)[:, None]
        t, v = np.abs((dx * c + dy * s) / (L / 2)), (dy * c - dx * s) / (W / 2)
        br = BRISTLE[self.g.integers(48)].astype('f4')
        b = br[np.clip((v + 1) * 32, 0, 64).astype(int)]
        k = step(0, soft, 1 - np.abs(v)) * step(0, .25 + .5 * soft, 1 - t - (1 - b) * .3) * (.7 + .3 * b) * alpha
        if clip:
            k = k * m[y0 - cy:y1 - cy, x0 - cx:x1 - cx]
        self.put(k, x0, y0, col)

    def mask(self, pts, pad=2):
        """Anti-aliased polygon as (mask, x0, y0)."""
        p = np.asarray(pts, 'f8')
        x0, y0 = np.floor(p.min(0)).astype(int) - pad
        x1, y1 = np.ceil(p.max(0)).astype(int) + pad + 1
        im = Image.new('L', ((x1 - x0) * 3, (y1 - y0) * 3))
        ImageDraw.Draw(im).polygon([((x - x0) * 3 + 1, (y - y0) * 3 + 1) for x, y in p], fill=255)
        return np.asarray(im.reduce(3), 'f4') / 255, x0, y0

    def at(self, x, y):
        return self.a[int(y) % self.h, int(x) % self.w]

    def wash(self, n, L, W, ang, spread=.3, v=.03, h=.01, alpha=.4, clip=None, box=None, soft=.6, col=None):
        """n broad strokes, each loaded with the colour under it, slightly varied: the hand in flat areas."""
        g = self.g
        x0, y0, x1, y1 = box or (0, 0, self.w, self.h)
        for _ in range(n):
            x, y, k = g.uniform(x0, x1), g.uniform(y0, y1), g.uniform(.6, 1.3)
            base = col if col is not None else self.at(min(max(x, 0), self.w - 1), min(max(y, 0), self.h - 1))
            self.dab(x, y, ang + g.normal(0, spread), L * k, W * g.uniform(.6, 1.3) * k, vary(base, g, v, h),
                     alpha, clip, soft)

    def form(self, pts, col, r=6, hi=.25, lo=.3, grad=0, gang=90, strokes=0, sv=.04, sang=None, alpha=1, soft=0,
             e=0, eh=.5, el=.4):
        """A painted shape: flat colour, gradient (grad: how much darker towards direction gang), a few strokes inside,
        a soft turn of the form at the edge (width r: hi lit top-left, lo shaded bottom-right) and, with e, the thin
        crisp edge light and edge shade a gouache painter puts last. Returns its (mask, x0, y0)."""
        m, x0, y0 = q = self.mask(pts, pad=int(max(r, e)) + 2)
        if soft:
            m = blur(m, soft)
            q = (m, x0, y0)
        col = rgb(col)
        h, w = m.shape
        pic = np.empty((h, w, 3), 'f4')
        pic[:] = col
        if grad:
            a = math.radians(gang)
            y, x = np.mgrid[0:h, 0:w]
            t = (x - w / 2) * math.cos(a) / w + (y - h / 2) * math.sin(a) / h
            t = np.clip(t + .5, 0, 1)[..., None].astype('f4')
            pic = lite(col, grad * .5, self.light) * (1 - t) + shade(col, grad, self.tone) * t
        self.put(m * alpha, x0, y0, pic)
        for _ in range(strokes):                             # loaded with the shape's own colour, so nothing smears in
            L = max(h, w)
            self.dab(x0 + self.g.uniform(0, w), y0 + self.g.uniform(0, h),
                     (self.g.uniform(-.5, .5) if sang is None else sang) + self.g.normal(0, .2),
                     L * self.g.uniform(.5, 1), min(h, w) * self.g.uniform(.25, .6), vary(col, self.g, sv, .012),
                     .45 * alpha, q, .7)
        if r and (hi or lo):
            b = blur(np.pad(m, 1), r * .5)
            lx = (b[1:-1, 2:] - b[1:-1, :-2]) * .7 + (b[2:, 1:-1] - b[:-2, 1:-1]) * .72
            lx = lx * r * 1.25
            self.put(np.clip(lx, 0, 1) * m * hi * alpha * 2, x0, y0, lite(col, .75, self.light))
            self.put(np.clip(-lx, 0, 1) * m * lo * alpha * 2, x0, y0, shade(col, .8, self.tone))
        if e:
            k = int(e)
            p = np.pad(m, k)
            up, dn = p[:-2 * k, :-2 * k], p[2 * k:, 2 * k:]
            self.put(blur(m * np.clip(m - up, 0, 1), .6) * eh * alpha, x0, y0, lite(col, .7, self.light))
            self.put(blur(m * np.clip(m - dn, 0, 1), .6) * el * alpha, x0, y0, shade(col, .7, self.tone))
        return q

    def shadow(self, pts, dx, dy, r, k=.35, col=COOL * .55, clip=None):
        m, x0, y0 = self.mask(pts, pad=int(r * 2.5) + 2)
        self.put(blur(m, r) * k, x0 + int(dx), y0 + int(dy), col)

    def line(self, pts, w, col, alpha=1, curve=True, n=8):
        """A hand-inked line; w may be a list (thick and thin)."""
        p = spline(pts, False, n) if curve and len(pts) > 2 else np.array(pts, 'f8')
        if len(p) == 2:
            p = np.linspace(p[0], p[1], 6)
        # quads and round joints: a self-crossing outline would leave holes at tight corners
        w = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, np.size(w)), np.atleast_1d(w)) / 2
        r = w.max() + 2
        x0, y0 = np.floor(p.min(0) - r).astype(int)
        x1, y1 = np.ceil(p.max(0) + r).astype(int) + 1
        im = Image.new('L', ((x1 - x0) * 3, (y1 - y0) * 3))
        d = ImageDraw.Draw(im)
        q = (p - (x0, y0)) * 3 + 1
        for a, b, ra, rb in zip(q, q[1:], w * 3, w[1:] * 3):
            v = b - a
            v = np.array((-v[1], v[0])) / (np.hypot(*v) + 1e-9)
            d.polygon([tuple(a + v * ra), tuple(b + v * rb), tuple(b - v * rb), tuple(a - v * ra)], fill=255)
            d.ellipse((a[0] - ra, a[1] - ra, a[0] + ra, a[1] + ra), fill=255)
        self.put(np.asarray(im.reduce(3), 'f4') / 255 * alpha, x0, y0, rgb(col))


def small(a):
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4


def flat_mean(a, target, r):
    """Take out the big blotches (feature size r) and set the mean, so the tile repeats quietly."""
    low = blur(a, r)
    a = a - (low - low.mean((0, 1))) * .7
    return a * (target / a.mean())


# ---- neutral surfaces ---------------------------------------------------------------------------------------------
def plaster(c):
    g = c.g
    c.wash(150, 640, 280, -1.05, .4, .042, .012, .38, soft=.95)
    c.wash(230, 320, 120, -1.2, .5, .030, .008, .34, soft=.85)
    c.a = flat_mean(c.a, .9, 210)
    # worn coats: big soft-edged islands where an older, lighter or duller coat shows
    for r, lvl, col, k in ((95, .75, (.975, .965, .945), .42), (120, .85, (.80, .79, .795), .22), (60, 1.25, (.985, .97, .94), .34)):
        c.put(wobble(step(lvl - .3, lvl + .3, noise(c.w, c.h, r, g)), 34, 46, g) * k, 0, 0, col)
    c.wash(190, 190, 58, -1.1, .55, .020, .007, .42, soft=.75)
    c.wash(26, 150, 44, -.9, .35, .008, .004, .34, soft=.7, col=(.965, .955, .93))
    c.a *= .9 / c.a.mean()


def wood(c):
    n, g = 14, c.g
    for i in range(n):
        y0, y1 = i * c.h / n, (i + 1) * c.h / n
        base = vary((.9, .888, .88), g, .045, .008)
        q = (np.ones((int(y1) - int(y0), c.w), 'f4'), 0, int(y0))
        h = q[0].shape[0]
        c.put(q[0], 0, int(y0), base)
        c.wash(22, 520, 26, 0, .012, .045, .009, .5, q, (0, y0, c.w, y1))
        c.wash(46, 330, 7, 0, .012, .10, .012, .5, q, (0, y0, c.w, y1), soft=.8)
        # drawn grain: long wavering lines that part around a knot here and there
        kx, ky = g.uniform(0, c.w), y0 + h * g.uniform(.4, .65)
        knot = g.uniform() < .45
        xs = np.linspace(-20, c.w + 20, 34)
        for r in range(5):
            f = (r + .5) / 5
            yy = y0 + h * (.14 + .76 * f) + 2.2 * np.sin(xs / g.uniform(90, 170) + g.uniform(0, 6))
            if knot:
                yy = yy + np.sign(yy - ky) * 8 * np.exp(-((xs - kx) / 55) ** 2)
            a, b = sorted(g.integers(0, 34, 2))
            if b - a > 6:
                c.line(np.stack([xs[a:b], yy[a:b]], 1), [.5, g.uniform(2, 3.6), g.uniform(1.5, 3), .5], (.58, .52, .53), .42, False)
        if knot:
            c.form(oval(kx, ky, 15, 6), (.62, .55, .55), 4, .1, .3, alpha=.7)
        t = np.linspace(0, 1, h)[:, None]
        c.put(np.repeat(step(.45, 1, t) * .18, c.w, 1).astype('f4'), 0, int(y0), (.55, .48, .52))
        for _ in range(11):                                  # worn light upper edge, laid in broken strokes
            c.dab(g.uniform(0, c.w), y0 + g.uniform(6, 10), 0, g.uniform(120, 420), g.uniform(8, 17), (1, .99, .96), .62, q)
        for _ in range(3):                                   # and rubbed spots on the face
            c.dab(g.uniform(0, c.w), y0 + h * g.uniform(.3, .7), 0, g.uniform(90, 260), h * .4, (1, .985, .95), .26, q, .9)
        wob = noise(c.w, 1, 60, g)[0] * .8
        yy = np.arange(-7, 8)[:, None]
        for ye in (y0, y1):
            c.put((np.exp(-((yy - wob) / 2.6) ** 2) * .62).astype('f4'), 0, int(ye) - 7, (.42, .35, .38))
    c.a = np.minimum(c.a * (.868 / c.a.mean()), 1)


def roof(c):
    n, p = 8, c.w / 8
    c.a[:] = (.52, .46, .47)
    for r in range(n, -1, -1):
        for i in range(n):
            x, y = i * p, (r - 1) * p
            jx, jy = c.g.normal(0, 2), c.g.normal(0, 3.5)
            tip = p * 1.17 + jy
            pts = np.vstack([[(x + 6 + jx, y - 12)], [(x + p - 6 + jx, y - 12)], [(x + p - 2 + jx, y + tip - 34)],
                             oval(x + p / 2 + jx, y + tip - 34, p / 2 - 2, 30, 0, 180, 14)])
            c.shadow(pts, 3, 12, 8, .62, (.36, .29, .34))
            base = vary((.90, .88, .865), c.g, .035, .010)
            m, x0, y0 = q = c.mask(pts)
            h, w = m.shape
            u = np.linspace(-1, 1, w)[None, :]
            v = np.linspace(0, 1, h)[:, None]
            k = np.clip(np.abs(u + .15) ** 2 * .50, 0, 1) * .62 + step(.55, 1, v) * .10
            pic = base * (1 - k[..., None]) + shade(base, .8, DUSK) * k[..., None]
            c.put(m, x0, y0, pic.astype('f4'))
            for _ in range(4):
                c.dab(x0 + c.g.uniform(.15, .85) * w, y0 + c.g.uniform(.1, .9) * h, 1.57 + c.g.normal(0, .1), 100, 24,
                      vary(base, c.g, .04, .012), .32, q)
            c.dab(x + p * .40 + jx, y + p * .55, 1.57, p * .7, 22, lite(base, .6), .35, q)
            c.line(oval(x + p / 2 + jx, y + tip - 37, p / 2 - 7, 28, 25, 165, 12), [1, 5, 1], lite(base, .8), .6)
    c.a = blur(c.a, .7)
    c.a *= .84 / c.a.mean()


def stone(c):
    c.wash(60, 420, 150, .25, .5, .03, .010, .4, soft=.9)
    c.wash(120, 170, 50, .1, .5, .02, .007, .4, soft=.8)
    c.a = flat_mean(c.a, .9, 100)
    c.wash(60, 130, 12, .15, .3, .022, .012, .35, soft=.8)


def plain(c):
    c.wash(50, 420, 180, .9, .5, .014, .01, .35, soft=.9)
    c.a = flat_mean(c.a, .915, 100)


def shutter(c):
    n = 20
    p = c.h / n
    y = (np.arange(c.h) + .5) / p % 1
    prof = .90 + .09 * step(.02, .22, y) * (1 - step(.22, .95, y)) - .17 * step(.55, .97, y) - .12 * (y < .06)
    c.a = (c.a * 0 + prof[:, None, None] * np.array((1, .99, .985))).astype('f4')
    c.a = blur(c.a, 1.2)
    for i in range(n):
        c.wash(3, 420, p * .8, 0, .01, .025, .01, .4, box=(0, i * p + 4, c.w, i * p + p - 4))
    c.a *= .87 / c.a.mean()


def metal(c):
    c.wash(70, 520, 60, 1.57, .03, .035, .012, .4, soft=.9)
    c.a = flat_mean(c.a, .9, 120)
    c.wash(60, 260, 16, 1.57, .04, .03, .01, .35, soft=.8)


# ---- doors, air conditioner, awnings ------------------------------------------------------------------------------
LEAF = (.9, .885, .87)


def panel(c, x0, y0, x1, y1, col=LEAF, arch=0):
    """Recessed frame with a raised field in it."""
    def shape(i):
        p = rect(x0 + i, y0 + i, x1 - i, y1 - i, 2)
        if arch:
            top = [(x0 + i, y0 + i + arch), ((x0 * 3 + x1) / 4 + i * .4, y0 + i + arch * .28), ((x0 + x1) / 2, y0 + i),
                   ((x0 + x1 * 3) / 4 - i * .4, y0 + i + arch * .28), (x1 - i, y0 + i + arch)]
            p = np.vstack([spline(top, False), [(x1 - i, y1 - i), (x0 + i, y1 - i)]])
        return p
    c.form(shape(-4), lite(col, .55), 0)                     # moulding: lit rim, then the drop into the shade
    c.form(shape(0), shade(col, .50, DUSK), 0, grad=.25, gang=60)
    c.shadow(shape(10), 1, 3, 3, .35, DUSK * .7)
    c.form(shape(13), col, 14, .22, .22, .16, 75, 9, .02, 1.5, e=3, eh=.8, el=.45)


def leaf_base(c, col=LEAF):
    c.a[:] = rgb(col)
    c.wash(50, 700, 60, 1.57, .03, .03, .012, .4)
    c.wash(60, 420, 14, 1.57, .02, .04, .01, .35)


def knob(c, x, y, r=13):
    c.shadow(oval(x, y, r * 1.5), 5, 8, 6, .45)
    c.form(oval(x, y, r * 1.5), (.86, .66, .36), 5, .4, .4)
    c.form(oval(x, y, r), (1, .88, .55), r, .5, .4)
    c.form(oval(x - r * .35, y - r * .4, r * .28), (1, 1, .92), 0)


def slot(c, x, y):
    c.shadow(rect(x - 44, y - 13, x + 44, y + 13, 5), 3, 6, 4, .45)
    c.form(rect(x - 44, y - 13, x + 44, y + 13, 5), (1, .8, .45), 6, .5, .45)
    c.form(rect(x - 33, y - 4, x + 33, y + 4, 2), (.4, .27, .24), 0)


def door_edge(c, two=False):
    """The leaf's own outline, so it reads as set into its frame."""
    y, x = np.mgrid[0:c.h, 0:c.w]
    d = np.minimum(np.minimum(x, c.w - 1 - x), np.minimum(y, c.h - 1 - y))
    if two:
        d = np.minimum(d, np.abs(x - c.w / 2))
    c.put((1 - step(2, 11, d)).astype('f4') * .55, 0, 0, (.4, .32, .36))
    c.put((step(10, 13, d) * (1 - step(13, 18, d))).astype('f4') * .5, 0, 0, (1, .98, .94))


def door(c, i):
    W, H = c.w, c.h
    leaf_base(c)
    if i == 0:                                               # six panels and a letter slot
        for y0, y1 in ((62, 330), (400, 640), (730, 958)):
            panel(c, 62, y0, W / 2 - 24, y1)
            panel(c, W / 2 + 24, y0, W - 62, y1)
        slot(c, W / 2, 684)
        knob(c, W - 34, 560)
    elif i == 1:                                             # glazed upper light, two panels below
        c.form(rect(54, 54, W - 54, 474, 4), shade(LEAF, .5, DUSK), 0)
        c.form(rect(48, 48, W - 48, 480, 4), lite(LEAF, .6), 0, alpha=.35)
        for x0, x1 in ((66, W / 2 - 11), (W / 2 + 11, W - 66)):
            q = c.form(rect(x0, 66, x1, 462, 3), (.62, .76, .92), 0)
            pane(c, (x0, 66, x1, 462), q)
        panel(c, 62, 556, W / 2 - 22, 950)
        panel(c, W / 2 + 22, 556, W - 62, 950)
        knob(c, W - 36, 516)
    elif i == 2:                                             # Ottoman double leaf
        for x0, x1 in ((34, W / 2 - 22), (W / 2 + 22, W - 34)):
            panel(c, x0, 40, x1, 400, arch=88)
            panel(c, x0, 452, x1, 560)
            panel(c, x0, 612, x1, 966)
            mx = (x0 + x1) / 2
            for k, col in ((1.10, shade(LEAF, .45, DUSK)), (1, lite(LEAF, .1)), (.62, shade(LEAF, .3, DUSK)), (.52, lite(LEAF, .2))):
                c.form([(mx, 789 - 128 * k), (mx + 70 * k, 789), (mx, 789 + 128 * k), (mx - 70 * k, 789)], col, 0, grad=.1,
                       e=3, eh=.7, el=.4)
        for x in (W / 2 - 40, W / 2 + 40):
            c.line(oval(x, 604, 15, 20), 7, (.62, .42, .26))
            c.line(oval(x - 1, 602, 15, 20), 4, (1, .82, .46))
            c.form(oval(x, 584, 10), (1, .84, .5), 6, .5, .5)
    else:                                                    # two tall slits of glass over one wide panel
        for x0, x1 in ((96, W / 2 - 40), (W / 2 + 40, W - 96)):
            c.form(rect(x0 - 12, 72, x1 + 12, 560, 4), shade(LEAF, .5, DUSK), 0)
            c.form(rect(x0 - 16, 68, x1 + 16, 564, 4), lite(LEAF, .5), 0, alpha=.25)
            q = c.form(rect(x0, 84, x1, 548, 3), (.60, .74, .92), 0)
            pane(c, (x0, 84, x1, 548), q)
        panel(c, 74, 690, W - 74, 950)
        slot(c, W / 2, 624)
        knob(c, 40, 624)
    door_edge(c, i == 2)


def pane(c, b, clip):
    """Small glass in a door. Pale on purpose: the door's tint darkens it."""
    x0, y0, x1, y1 = b
    w, h = x1 - x0, y1 - y0
    c.dab((x0 + x1) / 2, y1 - 10, 0, w * 2.4, h * .95, (.42, .56, .64), .7, clip, .98)
    c.dab((x0 + x1) / 2, y0 + h * .16, 0, w * 2.4, h * .7, (.93, .98, 1), .6, clip, .98)
    c.wash(8, h * .7, w * .9, 1.57, .3, .03, .02, .4, clip, b, soft=.95)
    c.dab((x0 + x1) / 2, y0, 0, w * 2, 26, (.30, .30, .46), .5, clip, .9)


def ac(c):
    W = c.w
    body = (.93, .92, .905)
    c.a[:] = rgb(body)
    c.wash(30, 300, 120, 1.2, .4, .012, .008, .4)
    c.form(rect(0, 0, W, W), body, 20, .2, .16)
    c.form(rect(18, 18, W - 18, W - 18, 26), body, 10, .35, .2, .10, 60, 8, .012, e=3)
    cx, cy, R = 206, 256, 166
    c.shadow(oval(cx, cy, R + 8), 5, 9, 9, .3)
    c.form(oval(cx, cy, R + 10), (.80, .80, .81), 8, .55, .45)
    c.form(oval(cx, cy, R), (.27, .27, .36), 26, -.0, .0, .35, 235)
    for i in range(3):                                       # blades seen through the grille
        a = i * 120 + 20
        pts = np.vstack([oval(cx, cy, 30, a0=a, a1=a + 70, n=8), oval(cx, cy, R - 14, a0=a + 75, a1=a + 5, n=14)])
        c.form(pts, (.37, .38, .48), 0, grad=.3, gang=70, soft=2)
    for r in range(26, R, 23):
        c.line(oval(cx, cy, r, n=61, a1=361), 5, (.62, .63, .69), .9, False)
    for a in range(0, 180, 45):
        t = math.radians(a + 22)
        d = np.array((math.cos(t), math.sin(t))) * (R - 2)
        c.line([(cx - d[0], cy - d[1]), (cx + d[0], cy + d[1])], 5, (.62, .63, .69), .9)
    c.form(oval(cx, cy, 25), (.76, .76, .78), 12, .5, .5)
    x0 = 404                                                 # label strip
    c.form(rect(x0, 70, W - 40, 300, 5), (.97, .965, .95), 4, .3, .3)
    c.form(rect(x0 + 8, 80, W - 48, 118, 3), (.86, .33, .27), 0)
    c.form(rect(x0 + 8, 128, W - 48, 196, 3), (.42, .63, .82), 0, grad=.2)
    for y in range(212, 292, 15):
        c.form(rect(x0 + 10, y, W - (52 if y % 2 else 60), y + 5), (.66, .67, .72), 0)
    for y in range(350, 442, 18):                            # vents
        c.form(rect(x0, y, W - 40, y + 8, 3), (.55, .55, .62), 0)
        c.form(rect(x0, y + 8, W - 40, y + 11, 1), (1, .99, .97), 0)


def stripe(c, i):
    col = rgb((0xC93A34, 0xEE8E3C, 0x3E9A72, 0x4E6FC4)[i])
    cream = rgb(0xF7EBD2)
    x = (np.arange(c.w) + .5) / c.w * 4
    k = (x.astype(int) % 2 == 0)[None, :, None]
    e = np.abs(x - np.round(x)) * c.w / 4
    c.a[:] = np.where(k, col, cream)
    c.a = blur(c.a, .8)
    c.wash(46, 320, 34, 1.57, .03, .045, .02, .45, soft=.7)
    # cloth folds: soft light and shade between the ribs, a dip in shadow at the lower edge
    for q in range(4):
        cx = (q + .5) * c.w / 4
        c.dab(cx + c.g.uniform(-14, 14), c.h * c.g.uniform(.2, .7), 1.57, c.h * .9, 34, lite(c.a[c.h // 2, int(cx)], .5), .2, soft=.9)
    c.put(np.repeat(np.exp(-(e / 5) ** 2)[None].astype('f4') * .3, c.h, 0), 0, 0, COOL * .8)
    v = np.linspace(0, 1, c.h)[:, None]
    c.put(np.repeat(step(.75, 1, v) * .16, c.w, 1).astype('f4'), 0, 0, COOL)


# ---- glass --------------------------------------------------------------------------------------------------------
# GLASS CELLS  day: 0 1 plain, 2 lace curtains, 3 drapes + table lamp, 4 half blind, 5 plant on the sill, 6 7 shop shelves
# NIGHT SPLIT  lit: 0 2 3 6 7 | faint: 4 | dark: 1 5   (houses.py: for ~45 % lit give 0 2 3 together 45 % of the house panes)
EMBER, AMBER, HONEY = (.44, .19, .08), (.93, .53, .19), (1, .77, .39)    # night: corners, walls, lamp light


def sky(c, top, mid, low):
    """Pale sky above, the shaded street below; broad quiet strokes only: anything thin reads as rain."""
    v = np.linspace(0, 1, c.h)
    c.a = np.stack([np.interp(v, (0, .12, .52, 1), q) for q in zip(top, top, mid, low)], 1)[:, None] * np.ones((1, c.w, 1))
    c.a = c.a.astype('f4')
    c.wash(26, 460, 270, .2, .5, .035, .022, .40, soft=.98)


def lamplight(c, cx=.5, cy=.64, r=.42):
    """Night picture of a lit room: embers in the corners, amber walls, honey round the lamp, uneven like gouache."""
    q = Canvas(c.w, c.h, EMBER, seed=f'night{cx}{cy}{c.g.integers(99)}')
    y, x = np.mgrid[0:c.h, 0:c.w].astype('f4') / c.w
    d = np.hypot((x - cx) / 1.05, y - cy) + noise(c.w, c.h, 70, q.g) * .035
    q.put(1 - step(r * .55, r * 1.75, d), 0, 0, AMBER)
    q.put((1 - step(r * .10, r * 1.05, d)) * .95, 0, 0, HONEY)
    q.wash(34, 240, 130, .3, .8, .07, .03, .4, soft=.95)
    return q


def framed(glow):
    """The sash and the reveal shade the rim of the lit pane."""
    h, w = glow.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    e = step(0, 60, y + 6) * step(0, 40, x + 8) * step(0, 40, w - x + 7) * step(0, 26, h - y + 8)
    return glow * (.40 + .60 * e[..., None])


def glass(c, i):
    """Paints the day pane and returns its night glow."""
    W, H, g = c.w, c.h, c.g
    night = np.zeros((H, W, 3), 'f4')
    if i < 6:
        sky(c, *(((.80, .89, .90), (.55, .71, .79), (.33, .44, .60)), ((.62, .77, .76), (.42, .59, .63), (.27, .38, .47)),
                 ((.70, .82, .86), (.47, .62, .72), (.31, .40, .56)), ((.73, .83, .82), (.49, .62, .67), (.33, .41, .51)),
                 ((.70, .82, .86), (.52, .68, .76), (.32, .43, .58)), ((.80, .89, .86), (.58, .74, .76), (.37, .49, .58)))[i])
    if i == 0:
        # one broad pale reflection and, faintly, the roofs across the street
        c.form([(0, H), (0, H * .62), (W * .22, H * .62), (W * .34, H * .52), (W * .46, H * .62), (W * .46, H * .70),
                (W * .78, H * .70), (W * .78, H * .58), (W, H * .58), (W, H)], (.30, .40, .57), 0, alpha=.30, soft=10)
        y, x = np.mgrid[0:H, 0:W].astype('f4') / W
        c.put(np.exp(-((x - .30 + (y - .4) * .10) / .17) ** 2) * (1 - step(.35, .95, y)) * .34, 0, 0, (.93, .97, .95))
        q = lamplight(c, .46, .66)                           # night: wardrobe, a picture, the table edge
        q.form(rect(W * .74, H * .30, W * 1.1, H), (.55, .25, .10), 0, alpha=.75, soft=7)
        q.form(rect(W * .16, H * .26, W * .36, H * .46), (.60, .29, .12), 0, alpha=.65, soft=5)
        q.form(rect(0, H * .90, W, H * 1.1), (.50, .22, .09), 0, alpha=.7, soft=6)
        night = q.a
    elif i == 1:
        # deeper bottle-green pane: a room seen dimly, wall below, light patch of the far window
        c.form(rect(W * .56, H * .34, W * .82, H * .66), (.66, .79, .77), 0, alpha=.22, soft=9)
        c.form(rect(-9, H * .76, W + 9, H + 9), (.24, .32, .40), 0, alpha=.45, soft=12)
    elif i == 2:
        q = lamplight(c, .5, .68)
        lace(c, q)
        night = q.a
    elif i == 3:
        q = lamplight(c, .5, .60, .36)
        lamp(c, False)
        drapes(c, (.84, .60, .50), .86)
        lamp(q, True)
        drapes(q, (.66, .29, .13), 1)
        night = q.a
    elif i == 4:
        blind(c, (.90, .86, .77), (.66, .62, .63))
        q = lamplight(c, .5, .75, .30)
        blind(q, (.80, .44, .17), (.50, .23, .09))
        night = q.a * .30
    elif i == 5:
        c.form(rect(0, H * .92, W, H), (.56, .55, .58), 5, .5, 0)
        pot = [(W * .33, H * .67), (W * .69, H * .67), (W * .64, H * .93), (W * .38, H * .93)]
        for q in range(30):
            a = g.uniform(-2.85, -.30)
            L = g.uniform(95, 195)
            bx, by = W * .51 + g.normal(0, 24), H * .68
            sprig(c, bx, by, bx + math.cos(a) * L, by + math.sin(a) * L * 1.05, 44,
                  mix((.24, .42, .36), (.50, .69, .40), q / 30))
        c.form(pot, (.72, .42, .34), 14, .3, .4, .15)
        c.form(rect(W * .31, H * .655, W * .71, H * .715, 4), (.78, .47, .38), 6, .4, .4)
        c.a = c.a * .88 + rgb((.60, .74, .78)) * .12         # behind the glass
    else:
        night = shop(c, i)
    # the reveal throws a soft shadow on the top and left of the pane
    d = np.minimum(np.arange(H)[:, None] * 1.0, np.arange(W)[None] * 1.6)
    c.put((1 - step(0, 40, d)).astype('f4') * .34, 0, 0, (.20, .22, .36))
    return framed(night)


def lamp(c, on):
    """Table lamp on the sill, lit or not."""
    W, H = c.w, c.h
    if on:
        y, x = np.mgrid[0:H, 0:W].astype('f4') / W
        c.put(np.exp(-(((x - .5) / .26) ** 2 + ((y - .60) / .26) ** 2)) * .85, 0, 0, (1, .84, .50))
    dark = (.42, .18, .08) if on else (.50, .40, .42)
    c.form(rect(-9, H * .93, W + 9, H + 9), dark if on else (.60, .57, .60), 0, alpha=.9, soft=2)
    c.form([(W * .47, H * .66), (W * .53, H * .66), (W * .55, H * .84), (W * .58, H * .93), (W * .42, H * .93), (W * .45, H * .84)],
           dark, 6, .2, .3)
    c.form([(W * .42, H * .44), (W * .58, H * .44), (W * .66, H * .68), (W * .34, H * .68)], (1, .90, .62) if on else (.95, .88, .72),
           0 if on else 14, .2, .3, 0 if on else .12)


def drapes(c, col, k):
    """Heavy cloth hanging straight at both sides under a short pelmet."""
    W, H, g = c.w, c.h, c.g
    for side in (0, 1):
        X = (lambda v: W - v) if side else (lambda v: v)
        hem = [(W * .285, -9), (W * .27, H * .3), (W * .30, H * .62), (W * .275, H * .85), (W * .29, H + 9)]
        out = [(X(x), y) for x, y in np.vstack([spline(hem, False, 8), [(-9, H + 9), (-9, -9)]])]
        c.shadow(out, 0, 6, 12, .35, shade(col, .8))
        clip = c.form(out, col, 9, .2, .3, alpha=k)
        for q in range(6):
            x = X(W * (.022 + .048 * q))
            c.dab(x, H * .5, math.pi / 2 + g.normal(0, .012), H * 1.4, W * .028, shade(col, .45), .55, clip, .8)
            c.dab(x + W * .020, H * .5, math.pi / 2 + g.normal(0, .012), H * 1.4, W * .022, lite(col, .4), .5, clip, .8)
    top = np.vstack([[(W + 9, -9), (-9, -9)], [(W * q / 6, H * (.135 if q % 2 else .105)) for q in range(7)]])
    c.shadow(top, 0, 9, 9, .35, shade(col, .8))
    c.form(top, lite(col, .12), 8, .2, .35)
    c.line(top[2:], 5, lite(col, .55), .8)


def blind(c, col, gap):
    W, H, g = c.w, c.h, c.g
    e = H * .47
    c.form(rect(-9, -9, W + 9, e), col, 0)
    for q in range(8):
        y = e * (q + 1) / 8
        c.line([(-9, y - 2), (W + 9, y - 2 + g.normal(0, 1))], 6, gap, .75)
        c.line([(-9, y + 5), (W + 9, y + 5)], 7, lite(col, .5), .55)
    c.shadow(rect(-9, e - 9, W + 9, e + 16), 0, 14, 10, .4, shade(gap, .6))
    c.form(rect(-9, e - 4, W + 9, e + 15), lite(col, .2), 6, .3, .4)
    c.line([(W * .8, e + 12), (W * .8, H * .70)], 4, lite(col, .2), .9)
    c.form(oval(W * .8, H * .72, 9, 14), lite(col, .2), 5)


def sprig(c, x0, y0, x1, y1, w, col, hi=.35):
    """One simple pointed leaf from base to tip: two halves of different light and a midrib."""
    a, b = np.array((x0, y0), 'f8'), np.array((x1, y1), 'f8')
    d = b - a
    n = np.array((-d[1], d[0])) / (np.hypot(*d) + 1e-9) * w / 2
    if n[1] > 0:
        n = -n                                               # n points up, to the light
    L = [a + d * .12 + n * .45, a + d * .38 + n, a + d * .72 + n * .72]
    R = [a + d * .72 - n * .72, a + d * .38 - n, a + d * .12 - n * .45]
    q = c.form(spline([a, *L, b, *R]), col, w * .16, .35, .35)
    m, X, Y = c.mask(spline([a, *L, b, a + d * .7, a + d * .4], n=5))
    c.put(m * hi * .7, X, Y, lite(col, .55))
    c.line([a, a + d * .5 + n * .06, a + d * .93], [w * .10, w * .07, 1], lite(col, .5), .5)
    return q


def lace(c, q):
    """Cream net curtains tied at the sides, on the day pane c and, glowing through, on the night picture q."""
    W, H = c.w, c.h
    reach, tie = .50, .66
    edge = [(reach, -.02), (reach * .97, .18), (reach * .80, .38), (reach * .48, tie - .08), (.115, tie),
            (.17, tie + .10), (.215, .84), (.23, 1.03)]
    e = spline(edge, False, 10)
    for p, cream, dark in ((c, rgb((.94, .89, .80)), (.36, .42, .56)), (q, rgb((.90, .55, .23)), (.42, .19, .08))):
        for side in (0, 1):
            f = (lambda pts: np.array([(W - a * W if side else a * W, b * H) for a, b in pts]))
            out = f(np.vstack([e, [(-.03, 1.03), (-.03, -.03)]]))
            p.shadow(out, 4, 8, 11, .40, dark)
            clip = p.form(out, cream, 10, .25, .3)
            for r in range(15):                              # folds fan out from the tie
                t = (r + .5) / 15
                col = shade(cream, .34) if r % 2 else lite(cream, .7)
                for pts, w in (([(reach * t * 1.02 - .01, -.02), (reach * t * .72, .33), (.02 + .09 * t, tie)], [15, 9, 4]),
                               ([(.02 + .09 * t, tie), (.05 + .15 * t, .85), (.02 + .22 * t, 1.03)], [4, 10, 15])):
                    m, x0, y0 = p.mask(ribbon(spline(f(pts), False), w), 6)
                    p.put(blur(m, 2.5) * .42, x0, y0, col)
            pts = f(e)
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
            for t in np.arange(6, L[-1], 15):                # scalloped hem
                p.form(oval(np.interp(t, L, pts[:, 0]), np.interp(t, L, pts[:, 1]), 8), lite(cream, .5), 0, alpha=.85)
            p.line(pts + (6 if side else -6, 0), 2.5, shade(cream, .4), .5, False)
            p.form(f(rect(-.02, tie - .022, .135, tie + .026, .01)), (.84, .52, .47) if p is c else (.62, .26, .12), 6, .3, .3)
    c.a = blur(c.a, .9) * .90 + rgb((.60, .72, .80)) * .10   # behind the glass


def shop(c, i):
    """Lit shelves with goods. Returns the night glow."""
    W, H, g = c.w, c.h, c.g
    v = np.linspace(0, 1, H)[:, None, None]
    y, x = np.mgrid[0:H, 0:W].astype('f4') / W
    c.a = ((rgb((.42, .34, .40)) * (1 - v) + rgb((.52, .33, .28)) * v) * np.ones((1, W, 1))).astype('f4')
    c.put(np.exp(-(((x - .5) / .6) ** 2 + ((y - .55) / .55) ** 2)) * .75, 0, 0, (.90, .66, .42))
    c.wash(24, 420, 200, 0, .4, .05, .02, .4, soft=.95)
    rows, big = ((.36, .64, .93), 1) if i == 6 else ((.50, .93), 1.42)
    if i == 7:                                               # a lamp over the counter
        c.put(np.exp(-(((x - .5) / .30) ** 2 + ((y - .12) / .22) ** 2)) * .6, 0, 0, (1, .84, .55))
        c.form([(W * .5 - 44, 58), (W * .5 - 16, 22), (W * .5 + 16, 22), (W * .5 + 44, 58)], (.36, .56, .50), 8, .3, .3)
        c.form(oval(W * .5, 62, 20, 9), (1, .95, .76), 0)
        c.line([(W * .5, 0), (W * .5, 24)], 4, (.28, .2, .24))
    for r, yy in enumerate(rows):
        yy *= H
        xx = g.uniform(4, 16)
        while xx < W - 8:
            kind = ('jar', 'cup', 'loaf')[r] if i == 6 else 'cup' if r and g.uniform() < .6 else 'jar'
            if kind == 'jar':
                w, h = g.uniform(38, 54) * big, g.uniform(64, 98) * big
                col = vary([(.88, .46, .30), (.95, .72, .36), (.60, .70, .40), (.82, .38, .38), (.93, .84, .64)]
                           [g.integers(5)], g, .06, .03)
                c.form(rect(xx, yy - h, xx + w, yy, 9), col, 10, .25, .4, .2)
                c.form(rect(xx + 3, yy - h - 9, xx + w - 3, yy - h + 5, 3), (.84, .74, .62), 4, .3, .3)
                c.form(rect(xx + 6, yy - h * .62, xx + w - 6, yy - h * .28, 2), (.98, .92, .78), 0, alpha=.8)
            elif kind == 'cup':
                w, h = g.uniform(44, 58) * big, g.uniform(34, 46) * big
                col = vary([(.97, .92, .82), (.88, .42, .36), (.56, .74, .78)][g.integers(3)], g, .04, .02)
                c.line(oval(xx + w, yy - h * .55, 11, 12, -90, 90, 10), 6, shade(col, .2))
                c.form(spline([(xx, yy - h), (xx + w, yy - h), (xx + w * .8, yy - 5), (xx + w * .2, yy - 5)], n=4), col, 9, .25, .4)
                w += 14
            else:
                w, h = g.uniform(76, 118), g.uniform(42, 60)
                col = vary((.92, .63, .34), g, .07, .03)
                p = spline([(xx, yy - h * .3), (xx + w * .14, yy - h * .85), (xx + w * .5, yy - h), (xx + w * .86, yy - h * .85),
                            (xx + w, yy - h * .3), (xx + w * .85, yy), (xx + w * .15, yy)])
                c.form(p, col, 14, .3, .4, .2)
                for q in (.3, .5, .7):
                    c.line([(xx + w * q - 7, yy - h * .86), (xx + w * q + 6, yy - h * .5)], [2, 7, 2], lite(col, .6), .8)
            xx += w + g.uniform(4, 12)
        c.form(rect(-9, yy, W + 9, yy + 13), (.70, .46, .33), 5, .4, .4)
        c.shadow(rect(0, yy + 8, W, yy + 18), 0, 8, 8, .5, (.24, .15, .20))
    c.a = blur(c.a, 1.6)
    # lamp light on the goods: their own picture, warmed through and through
    room = lamplight(c, .5, .55, .55).a * .7 + rgb((1, .85, .56)) * .3
    goods = c.a * .6 + c.a.mean(2, keepdims=True) * .4
    night = room * (.18 + 1.0 * goods)
    c.a = c.a * .88 + rgb((.52, .60, .68)) * .10             # the street mirrored faintly in the shop glass
    return np.clip(night, 0, 1)


# ---- leaves: colour + hard alpha ----------------------------------------------------------------------------------
GREENS = ((.15, .29, .13), (.26, .46, .15), (.41, .62, .18), (.59, .77, .24), (.79, .89, .38))


class Card(Canvas):
    """Canvas that also remembers where it was painted."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.m = np.zeros((self.h, self.w), 'f4')
        self.light = np.array((.95, .96, .52), 'f4')

    def form(self, *a, **k):
        q = super().form(*a, **k)
        m, x0, y0 = q
        i, s = self.window(x0, y0, x0 + m.shape[1], y0 + m.shape[0]) or (None, None)
        if i:
            self.m[i] = np.maximum(self.m[i], m[s])
        return q


def green(g, k):
    """k 0..1 from the shaded back to the sunlit front."""
    k = min(max(k + g.normal(0, .10), 0), 1) * 3.99
    i = int(k)
    return vary(mix(GREENS[i], GREENS[i + 1], k - i), g, .04, .03)


def outline(kind):
    """Half leaf from stem to tip: (along, half width). Geranium, ivy, oleander."""
    if kind == 'round':
        a = np.radians(np.linspace(12, 180, 15))
        r = .92 + .09 * np.abs(np.cos(a * 3.4))
        return [(.5 - .5 * math.cos(t) * k, math.sin(t) * k) for t, k in zip(a, r)]
    if kind == 'ivy':
        return [(.04, .02), (-.07, .40), (.02, .86), (.22, .60), (.40, 1.04), (.58, .52), (.76, .36), (1, 0)]
    return [(0, .02), (.14, .55), (.38, 1), (.66, .74), (.88, .28), (1, 0)]


def broad(c, x, y, ang, L, w, col, kind, sun=0):
    """One leaf hanging from (x, y): a flat dark half, a flat light half, pale veins; sun: light caught by the tip."""
    d, n = np.array((math.cos(ang), math.sin(ang))), np.array((-math.sin(ang), math.cos(ang)))
    if n[1] > 0:
        n = -n
    curl = c.g.normal(0, .10)
    P = lambda t, s: np.array((x, y)) + d * L * t + n * (w / 2 * s + L * curl * t * t)
    half = outline(kind)
    c.shadow(spline([P(*p) for p in half] + [P(t, -q) for t, q in half[-2:0:-1]], n=4), 2, 8, 6, .62, (.05, .15, .11))
    clip = c.form(spline([P(*p) for p in half] + [P(t, -q) for t, q in half[-2:0:-1]], n=4),
                  col, w * .10, .10, .16, .16, math.degrees(ang) + 180, 4, .07, ang, e=2, eh=.35, el=.3)
    m, X, Y = c.mask(spline([P(t, q * .95) for t, q in half] + [P(.5, .05)], n=4), 6)
    c.put(m * .36, X, Y, lite(col, .42, c.light))
    if sun > 0:
        c.dab(*P(.86, .1), ang, L * .85, w * .95, lite(col, .72, c.light), sun, clip, .85)
    if kind == 'lance':
        c.line([P(.02, 0), P(.5, .03), P(.94, 0)], [w * .09, w * .07, 1], lite(col, .6, c.light), .6)
    else:
        for t, q in ((.88, 0), (.62, .62), (.62, -.62), (.22, .74), (.22, -.74)):
            c.line([P(.10, 0), P(t * .55 + .04, q * .52), P(t, q)], [w * .05, w * .035, 1], lite(col, .55, c.light), .5)


def leaf(c, i):
    W, H, g = c.w, c.h, c.g
    e = 13                                                   # clear border, so mips do not catch the neighbour
    if i in (0, 3):                                          # 0 geranium: round leaves; 3 oleander: narrow ones, flowers
        n = 170 if i == 0 else 300
        for q in range(n):
            k = q / n
            a, r = g.uniform(0, 2 * math.pi), math.sqrt(g.uniform(0, 1)) * (1 - .20 * k)
            r *= min(1 / max(abs(math.cos(a)), abs(math.sin(a))), 1.22 if i == 0 else 1.12) * g.uniform(.86, 1.05)
            r *= .97 + .09 * math.sin(4 * a + 1 + i) + .06 * math.sin(7 * a + 2 * i)       # a bush, not a cushion
            dx, dy = math.cos(a) * r, math.sin(a) * r
            L = (g.uniform(88, 126) if i == 0 else g.uniform(116, 162)) * (1.08 - .22 * k)
            ang = math.atan2(dy + (.45 if i == 0 else .15), dx) + g.normal(0, .42)
            x, y = W / 2 + dx * 224 - math.cos(ang) * L / 2, H / 2 + dy * 224 - math.sin(ang) * L / 2 - 2
            ex, ey = x + math.cos(ang) * L, y + math.sin(ang) * L
            pad = e + L * (.36 if i == 0 else .12)
            mx, my, half = (x + ex) / 2, (y + ey) / 2, e + L * (.46 if i == 0 else .2)
            if not (e < ex < W - e and e + 8 < ey < H - e and pad < x < W - pad and pad < y < H - pad
                    and half < mx < W - half and half < my < H - half):
                continue
            lit = .16 + .52 * k - .34 * dy - .12 * dx            # the crown catches the sun, the foot sinks into shade
            broad(c, x, y, ang, L, L * (.94 if i == 0 else .42), green(g, lit), 'round' if i == 0 else 'lance',
                  .75 * step(.45, .95, lit))
        if i == 3:
            for x, y in ((112, 132), (252, 78), (394, 150), (186, 246), (318, 262), (430, 286), (86, 306), (250, 388), (372, 402)):
                flower(c, x + g.normal(0, 8), y + g.normal(0, 8), g.uniform(31, 41))
    elif i == 1:                                             # hanging strand
        stems = [[(262, -10), (240, 120), (276, 250), (250, 372), (268, 490)], [(160, -10), (136, 90), (164, 190), (146, 330)],
                 [(360, -10), (384, 100), (352, 210), (372, 290), (356, 390)], [(74, -10), (62, 70), (86, 150)],
                 [(440, -10), (452, 80), (430, 176)]]
        todo = []
        for s, st in enumerate(stems):
            p = spline(st, False, 11)
            c.form(ribbon(p, [9, 5]), (.30, .36, .20), 2)
            for q, (x, y) in enumerate(p):
                f = q / len(p)
                for side in (-1, 1):
                    if g.uniform() < .10 + .14 * f:
                        continue
                    ang = math.pi / 2 - side * (g.uniform(.25, 1.0) if g.uniform() < .55 else g.uniform(1.0, 1.75))
                    L = g.uniform(78, 114) * (1.14 - .34 * f)
                    todo.append((g.uniform(), x + side * g.uniform(0, 16), y - 8, ang, L, f))
        for z, x, y, ang, L, f in sorted(todo):
            ex, ey = x + math.cos(ang) * L, y + math.sin(ang) * L
            if e < ex < W - e and ey < H - e and y > 4 and e + L * .5 < (x + ex) / 2 < W - e - L * .5:
                lit = .04 + .74 * z ** 1.2 + .14 * (1 - f)
                broad(c, x, y, ang, L, L * g.uniform(.92, 1.08), green(g, lit), 'ivy', .7 * step(.5, .9, lit))
    else:                                                    # broad spiky fan
        fan = []
        for q in range(33):
            t = q / 32
            back = q % 3
            ang = -math.pi / 2 + (t - .5) * 2.75 + g.normal(0, .05)
            fan.append((back, ang, (510, 470, 340)[back] * g.uniform(.94, 1.05)))
        for back, ang, L in sorted(fan, key=lambda f: f[0]):
            x0, y0 = W / 2 + (ang + math.pi / 2) * 40, H + 2 - 34 * abs(ang + math.pi / 2)
            bend = (ang + math.pi / 2) * .34
            for _ in range(30):                              # shorten until it stays on the card
                mid = np.array((x0 + math.cos(ang) * L * .55, y0 + math.sin(ang) * L * .55))
                tip = mid + np.array((math.cos(ang + bend), math.sin(ang + bend))) * L * .46
                if e + 8 < tip[0] < W - e - 8 and e < tip[1] < H - 34:
                    break
                L *= .95
            blade(c, (x0, y0), mid, tip, (108, 104, 86)[back], green(g, (.20, .46, .68)[back]), (.25, .5, .75)[back])


def blade(c, a, b, t, w, col, sun):
    p = spline([a, b, t], False, 12)
    out = ribbon(p, [w * .6, w, w * .75, 2])
    ang = math.atan2(*(np.subtract(t, a)[::-1]))
    c.shadow(out, 4, 7, 6, .5, (.06, .17, .12))
    clip = c.form(out, col, w * .12, .12, .2, .22, 90, 4, .05, ang, e=2, eh=.5)
    d = np.gradient(p, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1) / (np.hypot(*d.T)[:, None] + 1e-9)
    s = -1 if n[4][1] * 1.2 + n[4][0] > 0 else 1
    ww = np.interp(np.linspace(0, 1, len(p)), (0, .33, .66, 1), (w * .3, w * .5, w * .37, 1))[:, None] * .82
    m, X, Y = c.mask(np.vstack([p, (p + n * ww * s)[::-1]]))
    c.put(m * .36, X, Y, lite(col, .42, c.light))
    c.dab(*p[int(len(p) * .8)], ang, np.hypot(*np.subtract(t, a)) * .5, w * 1.2, lite(col, .65, c.light), sun, clip, .9)
    c.line(p, [w * .08, w * .08, 1], shade(col, .35), .5, False)


def flower(c, x, y, r):
    c.light = WARM
    col = vary((.93, .45, .42) if c.g.uniform() < .6 else (.95, .60, .64), c.g, .04, .03)
    a0 = c.g.uniform(0, 72)
    for q in range(5):
        a = math.radians(a0 + q * 72)
        c.form(oval(x + math.cos(a) * r * .55, y + math.sin(a) * r * .55, r * .56, r * .46, rot=math.degrees(a)),
               vary(col, c.g, .04, .02), r * .3, .45, .4)
    c.form(oval(x, y, r * .24), (.98, .82, .42), r * .15, .3, .4)


def bleed(rgbm, a):
    """Spread the painted colour under the transparent part, so filtering never finds a foreign fringe."""
    out, w = rgbm * a[..., None], a.copy()
    acc, ww = out.copy(), w.copy()
    for r in (2, 5, 12, 30, 80):
        k = blur(w, r)[..., None]
        fill = blur(out, r) / np.maximum(k, 1e-4)
        need = np.clip(1 - ww, 0, 1)[..., None] * (k > 1e-3)
        acc += fill * need
        ww += need[..., 0]
    return acc / np.maximum(ww, 1e-4)[..., None]


# ---- market stalls ------------------------------------------------------------------------------------------------
def produce(c, i):
    W, H, g = c.w, c.h, c.g
    c.a[:] = rgb((.30, .19, .20))
    if i == 0:
        cols = ((.86, .27, .20), (.94, .56, .20), (.96, .80, .30))
        for b, col in enumerate(cols):
            x0, x1 = b * W / 3 + 10, (b + 1) * W / 3 - 4
            for r in range(6):
                y, R = 26 + r * 43, 21 + r * 1.9
                n = 4
                for q in range(n + r % 2):
                    x = x0 + (q + (.0 if r % 2 else .5)) * (x1 - x0) / n
                    x, yy = min(max(x, x0 + R * .7), x1 - R * .7) + g.normal(0, 2), y + g.normal(0, 3)
                    ball = oval(x, yy, R * (1.12 if b == 2 else 1), R * .96)
                    cc = vary(col, g, .045, .04)
                    c.shadow(ball, 2, 6, 6, .5, (.25, .08, .14))
                    c.form(ball, cc, R * .8, .26, .45, .12, 60)
                    c.dab(x - R * .3, yy - R * .4, -.5, R * .75, R * .34, lite(cc, .7), .55)
                    if b == 0:
                        for a in range(0, 360, 72):
                            t = math.radians(a + q * 20)
                            c.line([(x, yy - R * .35), (x + math.cos(t) * R * .42, yy - R * .35 + math.sin(t) * R * .26)],
                                   [6, 2], (.30, .50, .24))
        for x in (W / 3 + 3, W * 2 / 3 + 3):
            c.form(rect(x - 7, 0, x + 7, H), (.72, .50, .33), 6, .5, .5)
    else:
        for r in range(5):                                   # loaves
            for q in range(3):
                x, y = 46 + q * 78 + (r % 2) * 18, 30 + r * 52
                a = g.normal(-.42, .12)
                col = vary((.86, .59, .32), g, .06, .03)
                p = oval(x, y, 58, 26, rot=math.degrees(a))
                c.shadow(p, 2, 8, 7, .5, (.20, .08, .12))
                c.form(p, col, 18, .26, .45, .2, strokes=3)
                for t in (-.5, -.05, .4):
                    bx, by = x + math.cos(a) * 58 * t, y + math.sin(a) * 58 * t
                    c.line([(bx - 7, by - 15), (bx + 3, by - 2), (bx + 9, by + 7)], [3, 9, 3], (.97, .83, .58), .9)
        for r in range(5):                                   # simit rings
            for q in range(4):
                x, y = 300 + q * 62 + (r % 2) * 22, 22 + r * 53
                col = vary((.77, .43, .19), g, .06, .03)
                o = oval(x, y, 41, 33, n=30)
                c.shadow(o, 2, 8, 6, .5, (.20, .08, .12))
                c.form(o, col, 13, .32, .45, .1)
                c.form(oval(x, y + 1, 15, 11), (.30, .16, .16), 5, 0, 0)
                c.line(oval(x, y, 28, 22, 190, 330, 10), [3, 9, 3], lite(col, .55), .6)
                for _ in range(16):
                    t, rr = g.uniform(0, 6.28), g.uniform(.62, .9)
                    c.form(oval(x + math.cos(t) * 41 * rr, y + math.sin(t) * 33 * rr, 3.2, 2, n=8), (.98, .88, .64), 0)
        c.form(rect(W / 2 - 6, 0, W / 2 + 8, H), (.72, .50, .33), 6, .5, .5)
    c.a = c.a * .97


# ---- signs --------------------------------------------------------------------------------------------------------
INK = (.31, .11, .11)
PARCH = (.93, .80, .58)


class Pen:
    """Icon painter: local units, origin in the middle, about -100..100 by -85..85."""
    def __init__(self, c, ox, oy, k, ink=INK):
        self.c, self.o, self.k, self.ink = c, np.array((ox, oy), 'f8'), k, ink

    def P(self, pts): return np.asarray(pts, 'f8') * self.k + self.o

    def fill(self, pts, col, ink=5.5, curve=True, r=9, hi=.4, lo=.4, grad=.12, strokes=5, sang=None):
        p = self.P(pts)
        p = spline(p) if curve else p
        q = self.c.form(p, col, r * self.k, hi * .42, lo * .5, grad, 60, strokes, .05, sang)
        if ink:
            self.edge(p, ink)
        return q

    def edge(self, p, w=5.5, col=None):
        """Outline of uneven pressure."""
        p = np.vstack([p, p[:2]])
        t = np.linspace(0, 6.283 * 2, 24)
        self.c.line(p, (w + np.sin(t + self.c.g.uniform(0, 6)) * w * .22) * self.k, self.ink if col is None else col,
                    1, False)

    def line(self, pts, w, col=None, alpha=1, curve=True):
        self.c.line(self.P(pts), np.asarray(w) * self.k, self.ink if col is None else col, alpha, curve)

    def steam(self, x, y, col=None, h=42):
        for d in (-13, 11):
            self.line([(x + d, y), (x + d - 9, y - h * .3), (x + d + 5, y - h * .62), (x + d - 2, y - h)], [2, 7, 6, 1.5], col)


def i_tea(p):
    p.fill(oval(0, 62, 66, 15), (.95, .91, .82), curve=False, r=6)
    for a in range(0, 360, 30):
        t = math.radians(a)
        p.c.form(oval(*p.P((math.cos(t) * 54, 62 + math.sin(t) * 11)), 4 * p.k), (.80, .24, .20), 0)
    side = [(33, -66), (26, -38), (17, -14), (22, 8), (32, 26), (31, 46), (18, 60)]
    body = np.array(side + [(-x, y) for x, y in side[::-1]], 'f8')
    p.fill(body, (.80, .86, .84), 0, r=8, strokes=0)
    tea = np.array([(28.5, -46)] + side[1:] + [(-x, y) for x, y in side[:0:-1]] + [(-28.5, -46)], 'f8') * (.90, .97)
    p.c.form(p.P(np.vstack([spline(tea[:7], False), spline(tea[7:], False)])), (.76, .26, .11), 16 * p.k, .2, .5, .35, 80)
    p.c.form(p.P(oval(0, -45, 27, 5)), (.93, .48, .20), 0)
    p.line([(-19, -36), (-13, -12), (-19, 14), (-23, 32)], [3, 8, 9, 3], (1, .82, .60), .75)
    p.edge(spline(p.P(body)))
    p.steam(0, -74, (.98, .93, .82), 26)


def i_cup(p, col=(.76, .16, .15)):
    p.fill(oval(-4, 60, 84, 17), shade(col, .12), curve=False, r=8)
    p.line(oval(58, 8, 26, 22, -100, 110, 14), 19, p.ink)
    p.line(oval(58, 8, 26, 22, -100, 110, 14), 9, col)
    p.fill([(-62, -28), (-58, 14), (-38, 46), (-16, 56), (10, 56), (32, 46), (52, 14), (56, -28), (28, -31), (-32, -31)],
           col, r=16)
    p.fill(oval(-3, -28, 59, 11), (.97, .90, .80), curve=False, r=3, strokes=0)
    p.c.form(p.P(oval(-3, -25, 47, 6.5)), (.42, .20, .14), 0)
    p.line([(-45, -8), (-40, 18), (-28, 36)], [2, 8, 2], (.95, .55, .48), .8)
    p.steam(-2, -46, None, 40)


def i_bread(p):
    a = math.radians(-18)
    R = np.array(((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))))
    T = lambda q: np.asarray(q, 'f8') @ R.T
    p.fill(T([(-100, 8), (-88, -22), (-50, -38), (0, -43), (52, -38), (88, -20), (100, 6), (84, 28), (40, 38), (-40, 38),
              (-84, 30)]), (.83, .52, .22), r=24, hi=.55, lo=.55, grad=.2)
    for x in (-54, -18, 18, 54):
        q = T([(x - 12, -34), (x + 2, -22), (x + 9, -4), (x + 6, 10)])
        p.line(q, [3, 17, 15, 3], p.ink)
        p.line(q + (1, 0), [1, 9, 8, 1], (.97, .82, .56))


def i_soup(p):
    p.line([(46, -34), (70, -58), (92, -76)], [9, 8, 13], p.ink)
    p.line([(46, -34), (70, -58), (92, -76)], [3, 3, 7], (.83, .66, .42))
    p.fill([(-86, -18), (-74, 22), (-46, 52), (-22, 60), (22, 60), (46, 52), (74, 22), (86, -18), (40, -22), (-40, -22)],
           (.72, .33, .20), r=18)
    p.fill(oval(0, -18, 86, 17), (.93, .86, .72), curve=False, r=4, strokes=0)
    p.c.form(p.P(oval(0, -16, 72, 11)), (.90, .50, .18), 6 * p.k, .4, .3)
    for x, y in ((-34, -18), (-6, -12), (22, -20), (44, -14)):
        p.c.form(p.P(oval(x, y, 7, 3.4)), (.42, .60, .28), 0)
    p.fill(oval(0, 62, 34, 7), (.60, .26, .17), curve=False, r=3, strokes=0)
    p.line([(-62, 14), (-10, 24), (62, 14)], [3, 8, 3], (.95, .78, .50), .9)
    p.steam(-6, -40, None, 36)


def i_fish(p, line=(.95, .95, .88), body=None):
    b = [(-96, 2), (-70, -28), (-26, -42), (24, -30), (58, -6), (92, -36), (84, 2), (92, 38), (58, 10), (24, 32), (-26, 44),
         (-70, 30)]
    pts = np.vstack([spline(b[:5], False), spline(b[5:8], False, 6), spline(b[8:] + b[:1], False)])
    q = p.P(pts)
    if body:
        p.c.form(q, body, 16 * p.k, .4, .4, .2)
    p.edge(q, 7, line)
    p.line([(-50, -34), (-36, 0), (-50, 36)], [4, 7, 4], line)
    p.line(oval(-68, -7, 6, n=14, a1=361), 4.5, line, curve=False)
    for x, y in ((-14, -14), (10, -12), (-4, 4), (20, 4), (-14, 20), (8, 19)):
        p.line(oval(x, y, 9, 8, -70, 70, 8), [2, 5.5, 2], line)
    for y in (-16, 2, 20):
        p.line([(70, y * .5 + 1), (82, y * .8 + 1)], [4, 2], line)


def i_simit(p):
    p.fill(oval(0, 4, 84, 71), (.82, .48, .18), curve=False, r=20, hi=.6, lo=.55)
    p.c.form(p.P(oval(0, 6, 42, 33)), (.62, .14, .14), 0)
    p.edge(p.P(oval(0, 6, 42, 33)), 5.5)
    for a in range(0, 360, 24):                              # two strands twisted into a ring
        t = math.radians(a)
        q = [(math.cos(t + s * .42) * (45 + 36 * s), 5 + math.sin(t + s * .42) * (36 + 32 * s)) for s in (0, .33, .66, 1)]
        p.line(q, [2, 6, 2], (.52, .24, .11), .9)
        q = [(math.cos(t + .10 + s * .42) * (47 + 32 * s), 5 + math.sin(t + .10 + s * .42) * (38 + 28 * s)) for s in (0, .33, .66, 1)]
        p.line(q, [1, 6, 1], (.96, .70, .36), .7)
    g = np.random.default_rng(3)
    for _ in range(80):
        t, r = g.uniform(0, 6.28), g.uniform(.58, .94)
        p.c.form(oval(*p.P((math.cos(t) * 84 * r, 4 + math.sin(t) * 71 * r)), 3.8 * p.k, 2.3 * p.k, rot=g.uniform(0, 180),
                      n=10), (1, .91, .70), 0)


def i_pomegranate(p):
    p.fill([(-20, -52), (-60, -36), (-76, 6), (-58, 50), (-14, 68), (32, 62), (66, 28), (66, -14), (42, -44), (14, -52)],
           (.79, .19, .18), r=26, hi=.5, lo=.55, grad=.2)
    p.fill([(-22, -50), (-28, -82), (-12, -70), (-2, -88), (8, -70), (24, -80), (16, -50)], (.86, .36, .22), 5, False, 6)
    wedge = [(6, -26), (44, -14), (50, 18), (28, 44), (-6, 42), (-18, 10)]
    p.fill(wedge, (.98, .85, .66), 4.5, r=5, strokes=0)
    for x, y in ((8, -8), (26, -4), (38, 10), (-2, 10), (16, 12), (30, 26), (6, 28), (-6, 24)):
        p.c.form(p.P(oval(x, y, 8.5, 9.5)), (.80, .10, .17), 6 * p.k, .8, .4)
    p.line([(-56, -8), (-58, 16), (-46, 38)], [2, 10, 2], (.98, .62, .52), .8)


def i_scissors(p):
    for s in (1, -1):
        p.fill([(-8, 6 * s), (74, -38 * s), (92, -40 * s), (84, -28 * s), (4, 18 * s)], (.80, .84, .88), 5, False, 6)
        p.line(oval(-52, 27 * s, 25, 18, 0, 361, 30, -28 * s), 21, p.ink, curve=False)
        p.line(oval(-52, 27 * s, 25, 18, 0, 361, 30, -28 * s), 11, (.80, .20, .18), curve=False)
    p.c.form(p.P(oval(6, 0, 7)), (.96, .80, .44), 4 * p.k, .5, .5)
    p.edge(p.P(oval(6, 0, 7)), 4)


def i_barber(p):
    q = Pen(p.c, *p.P((-4, -24)), p.k * .92, p.ink)
    i_scissors(q)
    p.fill(rect(-84, 40, 84, 58, 5), (.93, .68, .28), 5, False, 6, strokes=0)
    for x in range(-78, 80, 13):
        p.fill(rect(x, 57, x + 8, 82, 2), (.93, .68, .28), 3.4, False, 3, strokes=0)


def i_key(p):
    p.fill(rect(-16, -9, 92, 11, 5), (.88, .62, .24), 5.5, False, 7)
    p.fill([(56, 10), (56, 38), (68, 38), (68, 26), (76, 26), (76, 42), (90, 42), (90, 10)], (.88, .62, .24), 5.5, False, 5)
    p.fill([(-22, 0), (-32, 30), (-58, 40), (-84, 26), (-94, 0), (-84, -26), (-58, -40), (-32, -30)], (.90, .65, .26), r=14)
    p.c.form(p.P(oval(-60, 0, 16, 17)), (.52, .15, .14), 0)
    p.edge(p.P(oval(-60, 0, 16, 17)), 5)
    p.line([(-12, -2), (50, -3)], [2, 5], (1, .93, .70), .8)


def i_thread(p):
    p.fill(rect(-62, -62, 22, -42, 6), (.80, .56, .32), 5.5, False, 6)
    p.fill(rect(-62, 44, 22, 66, 6), (.80, .56, .32), 5.5, False, 6)
    p.fill([(-50, -42), (10, -42), (14, 0), (10, 44), (-50, 44), (-54, 0)], (.26, .45, .72), 5.5, True, 14)
    for y in range(-32, 42, 11):
        p.line([(-50, y - 3), (-20, y + 3), (10, y - 3)], [2, 4, 2], (.64, .79, .94), .85)
    p.line([(10, 26), (44, 48), (66, 20), (46, -14), (70, -50)], [4, 4, 4], (.26, .45, .72))
    p.line([(88, -78), (68, -20), (46, 72)], [13, 11, 3], p.ink)
    p.line([(88, -78), (68, -20), (48, 64)], [6, 5, 1], (.86, .88, .90))
    p.line([(84, -66), (80, -52)], [3, 3], p.ink)


def i_grapes(p):
    p.fill([(48, -80), (66, -80), (66, -50), (82, -28), (84, 70), (32, 70), (34, -28), (48, -50)], (.28, .46, .32), 5.5, False, 12)
    p.fill(rect(36, -2, 80, 42, 2), (.95, .87, .68), 4, False, 4, strokes=0)
    p.fill(rect(46, -86, 68, -68, 3), (.62, .22, .18), 4, False, 4, strokes=0)
    p.line([(-34, -52), (-28, -74), (-10, -84)], [9, 7, 5], (.45, .28, .18))
    p.fill([(-36, -54), (-70, -80), (-92, -58), (-80, -34), (-52, -36)], (.42, .60, .27), 4.5)
    for r, n in enumerate((4, 4, 3, 2, 1)):
        for q in range(n):
            x, y = -36 + (q - (n - 1) / 2) * 29, -34 + r * 25
            b = oval(x, y, 17)
            p.c.form(p.P(b), vary((.47, .26, .53), p.c.g, .07, .05), 13 * p.k, .16, .3, .1)
            p.c.form(p.P(oval(x - 5, y - 6, 4.5, 3.4, rot=-30)), (.80, .66, .84), 0)
            p.edge(p.P(b), 3.8)


def i_shoe(p):
    p.fill([(-88, -34), (-60, -40), (-34, -36), (-14, -10), (22, 6), (68, 14), (92, 30), (92, 46), (-84, 46), (-90, 6)],
           (.63, .33, .17), r=18, hi=.55, lo=.5)
    p.fill([(-90, 44), (94, 44), (92, 58), (-30, 58), (-36, 68), (-86, 68)], (.30, .17, .15), 4.5, False, 4)
    p.line([(-84, -30), (-58, -34), (-36, -29)], [4, 5, 3], (.88, .62, .40), .9)
    for x, y in ((-30, -22), (-16, -8), (0, 2)):
        p.line([(x - 10, y + 7), (x + 9, y - 7)], [5, 7, 5], (.97, .90, .74))
    p.line([(38, 14), (34, 28), (40, 42)], [2, 5, 2], p.ink, .8)
    p.line([(56, 20), (74, 25), (84, 34)], [2, 8, 2], (.92, .66, .42), .8)


def i_cezve(p):
    p.line([(4, -26), (50, -34), (98, -50)], [15, 13, 19], p.ink)
    p.line([(4, -26), (50, -34), (96, -49)], [6, 5, 10], (.55, .32, .20))
    p.fill([(-42, -42), (-34, -20), (-54, 12), (-58, 44), (-40, 62), (12, 62), (30, 44), (26, 12), (8, -20), (14, -42), (-14, -46)],
           (.82, .45, .24), r=20, hi=.65, lo=.55)
    p.fill([(-46, -44), (-14, -37), (18, -44), (12, -52), (-14, -54), (-52, -52)], (.93, .66, .42), 5, r=4, strokes=0)
    p.line([(-42, 10), (-46, 34), (-36, 50)], [2, 10, 2], (1, .86, .66), .9)
    for x in range(-44, 26, 14):
        p.line([(x, 6), (x + 7, 12), (x + 14, 6)], [3, 3], (.52, .24, .15), .8)
    p.steam(-16, -62, None, 28)


def i_book(p):
    p.fill([(-92, -34), (-92, 52), (0, 64), (92, 52), (92, -34), (0, -20)], (.66, .19, .17), 5.5, False, 6)
    for s in (1, -1):
        p.fill([(0, -26), (24 * s, -46), (54 * s, -52), (84 * s, -42), (84 * s, 40), (54 * s, 34), (24 * s, 40), (0, 56)],
               (.98, .92, .78), 5, False, 14, strokes=3)
        for y in range(-26, 26, 13):
            p.line([(16 * s, y - 4), (44 * s, y - 12), (72 * s, y - 6)], [3, 3], (.60, .46, .40), .8)
    p.line([(0, -24), (0, 56)], [4, 6], p.ink)


def i_clock(p):
    p.fill([(-14, -72), (-8, -86), (8, -86), (14, -72)], (.86, .62, .28), 5, False, 5, strokes=0)
    p.fill(oval(0, 2, 76), (.86, .61, .26), curve=False, r=16, hi=.6)
    p.fill(oval(0, 2, 58), (.98, .93, .80), 4.5, False, 9, .1, .3, 0)
    for a in range(0, 360, 30):
        t = math.radians(a)
        d = np.array((math.sin(t), -math.cos(t)))
        big = a % 90 == 0
        p.line([d * (40 if big else 45) + (0, 2), d * 51 + (0, 2)], 6 if big else 3.5)
    p.line([(0, 2), (-20, -18)], [9, 6])
    p.line([(0, 2), (26, -30)], [7, 4])
    p.c.form(p.P(oval(0, 2, 6)), (.80, .20, .17), 0)


def i_pot(p):
    for a, b, w in (((-4, 12), (-66, -26), 30), ((4, 12), (66, -22), 30), ((0, 8), (-36, -4), 24), ((0, 8), (40, 0), 24)):
        sprig(p.c, *p.P(a), *p.P(b), w * p.k, (.36, .58, .28))
    for x, y in ((0, -50), (-38, -40), (38, -42)):
        p.line([(0, 14), (x * .5, y * .5 + 6), (x, y)], [5, 5], (.28, .46, .24))
    for (x, y), col in zip(((-38, -44), (38, -46), (0, -62)), ((.93, .72, .28), (.93, .52, .56), (.84, .24, .22))):
        for q in range(6):
            t = q * math.pi / 3
            p.fill(oval(x + math.cos(t) * 13, y + math.sin(t) * 13, 11, 9, rot=math.degrees(t)), col, 2.6, False, 5, strokes=0)
        p.c.form(p.P(oval(x, y, 8)), (.99, .88, .52), 4 * p.k, .3, .4)
    p.fill([(-36, 18), (36, 18), (28, 74), (-28, 74)], (.80, .42, .26), 5.5, False, 13)
    p.fill(rect(-44, 6, 44, 26, 4), (.86, .48, .30), 5.5, False, 7)


def i_jar(p):
    p.fill(rect(-46, -48, 46, 74, 18), (.76, .84, .72), 0, False, 10, strokes=0)
    p.c.form(p.P(rect(-41, -26, 41, 69, 15)), (.74, .74, .36), 12 * p.k, .3, .4)
    for x, y, a in ((-20, 6, 60), (12, -4, 100), (26, 34, 70), (-14, 44, 110), (4, 22, 80)):
        p.fill(oval(x, y, 23, 9, rot=a), (.42, .56, .22), 3.5, False, 6, strokes=0)
    for x, y in ((-30, 28), (28, 6), (8, 56)):
        p.fill(oval(x, y, 9), (.84, .24, .18), 3, False, 5, strokes=0)
    p.edge(p.P(rect(-46, -48, 46, 74, 18)))
    p.fill(rect(-42, -72, 42, -48, 5), (.80, .22, .18), 5.5, False, 6)
    p.line([(-34, -16), (-35, 20), (-32, 48)], [2, 7, 2], (1, 1, .92), .75)


def i_ewer(p):
    p.line([(-26, -30), (-70, -26), (-66, 14), (-34, 26)], 15, p.ink)
    p.line([(-26, -30), (-70, -26), (-66, 14), (-34, 26)], 6, (.86, .60, .26))
    p.fill([(24, 24), (54, 4), (62, -30), (80, -44), (82, -34), (70, 8), (36, 44)], (.86, .60, .26), 5, True, 8)
    p.fill([(-14, -58), (14, -58), (12, -26), (38, 8), (34, 42), (10, 56), (-10, 56), (-34, 42), (-38, 8), (-12, -26)],
           (.88, .62, .28), r=18, hi=.65, lo=.55)
    p.fill([(-24, 72), (-10, 54), (10, 54), (24, 72)], (.80, .52, .24), 5, False, 6)
    p.fill([(-18, -58), (0, -86), (18, -58)], (.88, .62, .28), 5, False, 6)
    p.line([(-24, 8), (-24, 28), (-14, 42)], [2, 8, 2], (1, .93, .72), .9)
    p.line([(-36, 14), (0, 22), (36, 14)], [4, 4], (.48, .20, .14), .8)


def i_cake(p):
    p.fill([(-84, 6), (-84, 54), (0, 70), (84, 54), (84, 6), (0, 20)], (.96, .84, .64), 5.5, False, 9)
    p.line([(-82, 30), (0, 45), (82, 30)], [10, 12, 10], (.78, .30, .27))
    p.fill([(-88, 8), (-60, -14), (0, -22), (60, -14), (88, 8), (78, 24), (56, 12), (36, 30), (12, 17), (-12, 33), (-36, 14),
            (-58, 26), (-78, 22)], (.97, .66, .68), 5.5, True, 10)
    p.fill(oval(0, -34, 19), (.83, .17, .19), 5, False, 10)
    p.line([(2, -52), (8, -70), (24, -80)], [4, 5, 3], (.36, .50, .24))


#        field, rim, icon, icon ink
BLADES = [((.17, .47, .49), (.85, .61, .25), i_tea, INK), (PARCH, (.44, .38, .70), i_cup, INK),
          (PARCH, (.29, .53, .32), i_bread, INK), (PARCH, (.83, .60, .23), i_soup, INK),
          ((.16, .47, .52), (.72, .22, .20), i_fish, INK), ((.71, .19, .17), (.93, .80, .55), i_simit, INK),
          ((.95, .85, .65), (.48, .56, .30), i_pomegranate, INK), ((.90, .86, .76), (.24, .34, .56), i_barber, INK),
          ((.24, .43, .42), (.62, .20, .18), i_key, (.22, .11, .12)), ((.91, .67, .58), (.45, .32, .55), i_thread, INK),
          ((.94, .84, .62), (.32, .47, .30), i_grapes, INK), ((.55, .72, .70), (.45, .27, .20), i_shoe, INK),
          ((.95, .74, .42), (.47, .24, .20), i_cezve, INK), ((.20, .29, .47), (.87, .65, .29), i_book, INK),
          (PARCH, (.18, .49, .48), i_clock, INK), ((.66, .80, .80), (.85, .44, .36), i_pot, INK)]


def board(c, field, rim, b, line=None, lw=5):
    """Field with a thick painted wooden rim of width b."""
    g = c.g
    W, H = c.w, c.h
    c.a[:] = rgb(rim)
    c.wash(26, 300, 34, 0, .04, .05, .03, .5, box=(0, 0, W, b))
    c.wash(26, 300, 34, 0, .04, .05, .03, .5, box=(0, H - b, W, H))
    c.wash(20, 240, 30, 1.57, .04, .05, .03, .5, box=(0, 0, b, H))
    c.wash(20, 240, 30, 1.57, .04, .05, .03, .5, box=(W - b, 0, W, H))
    c.form(rect(0, 0, W, H), rim, 0, 0, 0, .14, 70, alpha=.45, e=max(3, b * .14), eh=.55, el=.5)
    inner = rect(b, b, W - b, H - b, b * .35)
    c.form(rect(b - 4, b - 4, W - b + 4, H - b + 4, b * .4), shade(rim, .55), 0)
    q = c.form(inner, field, 0, 0, 0, .10, 60)
    light = rgb(field).mean() > .6
    c.wash(46, 230, 90, .5, .8, .03, .02, .4, q, (b + 20, b + 20, W - b - 20, H - b - 20), soft=.9)
    # rubbed corners: blots of a rustier tone with soft, uneven borders
    y, x = np.mgrid[0:H, 0:W].astype('f4')
    d = np.hypot((np.minimum(x, W - x) - b) / (H * .62), (np.minimum(y, H - y) - b) / (H * .40))
    blot = step(.15, 1.0, 1 - d + noise(W, H, 34, g) * .20)
    m, x0, y0 = q
    m = m * blot[y0:y0 + m.shape[0], x0:x0 + m.shape[1]]
    c.put(m * (.40 if light else .30), x0, y0, mix(field, (.83, .40, .28), .75) if light else shade(field, .6))
    m, x0, y0 = c.mask(inner, 8)
    c.put(m * (1 - blur(m, 7)), x0, y0, shade(field, .75))
    if line is not None:
        c.line(np.vstack([(p := rect(b + lw * 2.4, b + lw * 2.4, W - b - lw * 2.4, H - b - lw * 2.4, b * .3)), p[:1]]), lw, line, .9, False)


def sign(c, i):
    field, rim, icon, ink = BLADES[i]
    board(c, field, rim, 33)
    icon(Pen(c, c.w / 2, c.h / 2 + 5, 1.6, ink))
    c.a = wobble(c.a, 1.5, 20, c.g)


#            text, font, field, border, letters, icon, scale
CREAMY, GOLD = (.98, .91, .74), (.96, .76, .36)
DGREEN, OXBLOOD, NAVY, MUSTARD, TEALC, CREAMF = ((.15, .33, .25), (.50, .13, .14), (.15, .21, .38), (.90, .68, .28),
                                                 (.14, .43, .46), (.95, .86, .67))
FASCIAS = [('ÇINARALTI ÇAY OCAĞI', 'COOPBL.TTF', DGREEN, GOLD, CREAMY, i_tea),
           ('BEREKET FIRINI', 'ELEPHNT.TTF', CREAMF, (.62, .30, .18), (.60, .16, .13), i_bread),
           ('HALİÇ BALIKÇISI', 'BERNHC.TTF', TEALC, CREAMY, CREAMY, i_fish),
           ('NAZLI TERZİ', 'MTCORSVA.TTF', (.89, .66, .60), (.50, .16, .24), (.45, .12, .22), i_thread),
           ('YOKUŞ BAKKALİYESİ', 'BRLNSB.TTF', MUSTARD, (.55, .16, .14), (.50, .13, .13), i_grapes),
           ('USTA BERBER', 'BROADW.TTF', NAVY, (.84, .28, .24), CREAMY, i_barber),
           ('SAATÇİ HAYRİ', 'georgiaz.ttf', OXBLOOD, GOLD, GOLD, i_clock),
           ('LEZZET LOKANTASI', 'SHOWG.TTF', (.80, .32, .20), CREAMY, CREAMY, i_soup),
           ('KİTAP & KAHVE', 'BOOKOSB.TTF', (.31, .22, .22), (.86, .62, .34), (.97, .86, .64), i_book),
           ('GÜL ÇİÇEKÇİLİK', 'segoescb.ttf', (.92, .88, .78), (.42, .58, .34), (.74, .22, .30), i_pot),
           ('ANAHTARCI NURİ', 'impact.ttf', MUSTARD, (.20, .26, .40), (.17, .23, .40), i_key),
           ('KUNDURACI SAMİ', 'SCHLBKB.TTF', DGREEN, (.90, .78, .52), (.96, .82, .48), i_shoe),
           ('MANAV CEMAL', 'GILLUBCD.TTF', (.44, .58, .27), CREAMY, CREAMY, i_pomegranate),
           ('PASTANE', 'SNAP____.TTF', (.95, .78, .74), (.70, .24, .32), (.66, .17, .26), i_cake),
           ('ANTİKA', 'ALGER.TTF', NAVY, GOLD, GOLD, i_ewer),
           ('TURŞUCU', 'COOPBL.TTF', TEALC, (.93, .80, .42), (.98, .86, .48), i_jar)]
MARKS = {'İ': ('I', 'dot'), 'Ş': ('S', 'cedilla'), 'Ğ': ('G', 'breve')}


def lettering(text, font, height, width, g):
    """Mask of a hand-set line that fits width x height; fonts without İ, Ş, Ğ get the mark painted on."""
    f = ImageFont.truetype(FONTS + font, 200)
    void = bytes(f.getmask('\uFFFE'))
    has = {c for c in MARKS if bytes(f.getmask(c)) != void and f.getmask(c).size[0]}
    cap = f.getbbox('H', anchor='ls')
    im = Image.new('L', (int(f.getlength(text) * 1.3) + 400, 520))
    d = ImageDraw.Draw(im)
    x, base = 120.0, 330
    for a, b in zip(text, text[1:] + ' '):
        ch, mark = (a, None) if a not in MARKS or a in has else MARKS[a]
        dy = g.normal(0, 2.4)
        d.text((x, base + dy), ch, font=f, fill=255, anchor='ls')
        l, t, r, bt = f.getbbox(ch, anchor='ls')
        mx, th = x + (l + r) / 2, max(16, (f.getbbox('I', anchor='ls')[2] - f.getbbox('I', anchor='ls')[0]) * .5)
        th = min(th, 25)
        if mark == 'dot':
            d.ellipse((mx - th * .85, base + dy + cap[1] - th * 2.5, mx + th * .85, base + dy + cap[1] - th * .8), fill=255)
        elif mark == 'breve':
            d.line([tuple(p) for p in oval(mx, base + dy + cap[1] - th * 2.6, th * 1.9, th * 1.5, 15, 165, 14)], fill=255,
                   width=int(th * .85), joint='curve')
        elif mark == 'cedilla':
            d.line([(mx + 2, base + dy - 4), (mx - 3, base + dy + th * .7)], fill=255, width=int(th * .7))
            d.line([tuple(p) for p in oval(mx - 3, base + dy + th * 1.45, th * .95, th * .85, -95, 120, 14)], fill=255,
                   width=int(th * .72), joint='curve')
        n = 'I' if b == 'İ' else 'S' if b == 'Ş' else 'G' if b == 'Ğ' else b
        x += f.getlength(ch + n) - f.getlength(n) + 5
    bb = im.getbbox()
    im = im.crop(bb)
    k = min(height / -cap[1], width / im.width, 122 / im.height)      # the cap height rules, marks must stay on the board
    im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    return np.asarray(im, 'f4') / 255, (base + cap[1] / 2 - bb[1]) * k


def fascia(c, i):
    text, font, field, border, ink, icon = FASCIAS[i]
    W, H, g = c.w, c.h, c.g
    board(c, field, border, 11, border, 4)
    dark = rgb(field).mean() < rgb(ink).mean()               # light letters on a dark board
    k = .74
    side = i % 2
    ix = W - 96 if side else 96
    if rgb(field).mean() < .66 and icon is not i_fish:                          # a cream roundel carries the icon on dark boards
        c.form(oval(ix, H / 2, 73), border, 7, .4, .4)
        c.form(oval(ix, H / 2, 66), CREAMF, 9, .1, .2)
        k = .60
    icon(Pen(c, ix, H / 2 + 1, k))
    x0, x1 = (40, ix - 96) if side else (ix + 96, W - 40)
    m, mid = lettering(text, font, 92, x1 - x0, g)
    m = wobble(m, .9, 16, g)
    h, w = m.shape
    X, Y = int((x0 + x1 - w) / 2), int(np.clip(H / 2 + 3 - mid, 31, H - 31 - h))
    pad = np.pad(m, 14)
    c.put(blur(pad, 1.6) * (.75 if dark else .5), X - 14 + 5, Y - 14 + 6, shade(field, .8) if dark else mix(field, (.62, .40, .30), .5))
    t = np.linspace(0, 1, h)[:, None, None]
    pic = (lite(ink, .35 if dark else .07) * (1 - t) + shade(ink, .16) * t) * np.ones((1, w, 1))
    c.put(m, X, Y, pic.astype('f4'))
    q = (m, X, Y)
    c.wash(int(w / 16), 80, 30, .9, .3, .05, .02, .4, q, (X, Y, X + w, Y + h), col=ink)


# ---- the ground ---------------------------------------------------------------------------------------------------
OCHRE, LILAC = rgb((.775, .712, .625)), rgb((.712, .682, .702))
ODD = ((.655, .665, .690), (.745, .675, .635), (.700, .690, .660))      # stones that ignore the patch they lie in


def cobble():
    N = 1024 * S                                             # 4 m
    c = Canvas(N, N, (.56, .49, .48), True, 'cobble')
    g = c.g
    c.wash(420, 260, 90, 0, .9, .07, .04, .5, soft=.8)
    # rows of uneven depth with a slow wave, stones of very uneven width, corners shared and then pulled about
    R = 21
    d = g.uniform(.135, .235, R)
    rows = np.r_[0, np.cumsum(d / d.sum())] * N
    wave = [sum(g.uniform(.4, 1) * 7 * np.sin(np.arange(N) * 2 * np.pi * f / N + g.uniform(0, 6.3)) for f in (1, 2, 3, 5))
            for _ in range(R)]
    wave.append(wave[0])
    off = 0
    stones = []
    for r in range(R):
        w = g.choice((.62, .85, 1.0, 1.2, 1.5), int(g.integers(14, 17)), p=(.16, .24, .26, .22, .12)) * g.uniform(.92, 1.08)
        off += N / 15 * g.uniform(.38, .62)
        xs = np.r_[0, np.cumsum(w / w.sum())] * N + off
        for a, b in zip(xs, xs[1:]):
            y = lambda j, x: rows[j] + wave[j][int(x) % N]
            stones.append((a, b, y(r, a), y(r, b), y(r + 1, a), y(r + 1, b)))
    # large patches of ochre and of lilac wander over the tile
    drift = (noise(N, N, 210, g, True) + noise(N, N, 100, g, True) * .7) * .8
    for a, b, ya, yb, za, zb in stones:
        j = lambda s: g.normal(0, s)
        gap = np.clip(g.normal(3.9, 1.4, 4), 2.2, 8)        # half joints, px
        P = [(a + gap[3] + j(4), ya + gap[0] + j(5)), (b - gap[1] + j(7), yb + gap[0] + j(5)),
             (b - gap[1] + j(7), zb - gap[2] + j(5)), (a + gap[3] + j(7), za - gap[2] + j(5))]
        pts = []
        ctr = np.mean(P, 0)
        for q in range(4):
            p, prv, nxt = np.array(P[q]), np.array(P[q - 1]), np.array(P[(q + 1) % 4])
            u, v = prv - p, nxt - p
            lu, lv = np.hypot(*u), np.hypot(*v)
            cu, cv = min(9 + g.exponential(8), lu * .32), min(9 + g.exponential(8), lv * .32)
            pu, pv = p + u / lu * cu, p + v / lv * cv
            pts += [pu, (pu + pv) / 2 * .5 + p * .5, pv]
            mid = p + v * g.uniform(.38, .62)
            pts.append(mid + (mid - ctr) / np.hypot(*(mid - ctr)) * g.uniform(-2.2, 4.2))
        pts = spline(pts, n=5)
        warm = 1 / (1 + math.exp(-1.7 * (drift[int(ctr[1]) % N, int(ctr[0]) % N] + g.normal(.1, .18))))
        col = mix(LILAC, OCHRE, warm)
        if g.uniform() < .10:
            col = mix(col, ODD[g.integers(3)], .6)
        col = vary(col, g, .062, .006)
        c.shadow(pts, 2, 4, 2, .62, (.29, .23, .27))
        clip = c.form(pts, col, 0, 0, 0)
        mk, x0, y0 = clip
        h, w = mk.shape
        # worn planes: broad flat strokes, now and then with a visible edge
        ang = g.choice((-.45, .3, 1.2)) + g.normal(0, .2)
        for _ in range(3):
            c.dab(x0 + g.uniform(.1, .9) * w, y0 + g.uniform(.1, .9) * h, ang, w * 1.2, h * g.uniform(.45, .9),
                  vary(col, g, .032, .007), .6, clip, g.choice((.15, .5, .9)))
        # rounded back: light pooled on the upper edge, the foot turning into violet shade
        c.dab(x0 + w * .46, y0 + h * .20, g.normal(0, .06), w * .95, h * .50, lite(col, .34), .52, clip, .97)
        c.dab(x0 + w * .54, y0 + h * .96, g.normal(0, .06), w * 1.1, h * .42, shade(col, .30), .42, clip, .97)
        rim = np.pad(mk, 1)
        bl = blur(rim, 7)
        lx = ((bl[1:-1, 2:] - bl[1:-1, :-2]) * .62 + (bl[2:, 1:-1] - bl[:-2, 1:-1]) * .78) * 9
        c.put(np.clip(lx, 0, 1) * mk * .10, x0, y0, lite(col, .6))
        c.put(np.clip(-lx, 0, 1) * mk * .24, x0, y0, shade(col, .55))
        # a dark crack, pressed in below and beside the stone with the tip of the brush
        n = len(pts)
        for q0, q1, pr in ((.46, .80, .75), (.22, .50, .5)):
            if g.uniform() < pr:
                a0, a1 = int(n * (q0 + g.uniform(0, .10))), int(n * (q1 - g.uniform(0, .10)))
                seg = pts[a0:a1:2] + (1.2, 1.8)
                if len(seg) > 3:
                    c.line(seg, [.6, g.uniform(3, 5.5), g.uniform(2, 4), .6], (.30, .245, .285), .62, False)
        # the crisp worn edge: light on top and left, dark below and right, broken where the brush ran dry
        k = 3
        p = np.pad(mk, k)
        dry = .15 + .85 * step(-.5, .7, noise(w, h, 18, g))
        c.put(blur(mk * np.clip(mk - p[:-2 * k, :-2 * k][:h, :w], 0, 1), .7) * .50 * dry, x0, y0, lite(col, .58))
        c.put(blur(mk * np.clip(mk - p[2 * k:, 2 * k:], 0, 1), .8) * .42 * dry[::-1], x0, y0, shade(col, .6))
    return small(c.a)


def paving():
    N = 512 * S
    c = Canvas(N, N, (.67, .475, .435), True, 'paving')
    g = c.g
    cols = [((.835, .610, .525), 44), ((.810, .575, .500), 26), ((.855, .680, .580), 13), ((.770, .580, .555), 12),
            ((.795, .625, .560), 12)]
    cum = np.cumsum([w for _, w in cols]) / sum(w for _, w in cols)
    bw, bh = N / 10, N / 20
    for r in range(20):
        for q in range(10):
            x, y = (q + (r % 2) * .5) * bw, r * bh
            j = lambda: g.normal(0, 1.9)
            p = [(x + 3 + j(), y + 3 + j() * .7), (x + bw / 2, y + 2.6 + j() * .8), (x + bw - 3 + j(), y + 3 + j() * .7),
                 (x + bw - 3 + j(), y + bh - 3 + j() * .7), (x + bw / 2, y + bh - 2.6 + j() * .8),
                 (x + 3 + j(), y + bh - 3 + j() * .7)]
            col = vary(cols[int(np.searchsorted(cum, g.uniform()))][0], g, .03, .018)
            clip = c.form(p, col, 7, .10, .20, soft=.8, e=3, eh=.35, el=.3)
            c.wash(3, 90, 18, 0, .1, .035, .018, .5, clip, (x, y, x + bw, y + bh))
    c.wash(120, 240, 50, 0, .25, .025, .02, .28, soft=.9)
    return small(c.a)


# ---- assembly -----------------------------------------------------------------------------------------------------
def paint(name):
    """One cell: (picture at final size as RGBA floats, glow at half that size or None)."""
    x, y, w, h, _ = CELLS[name]
    kind = name.rstrip('0123456789')
    i = int(name[len(kind):] or 0)
    own = kind in ('glass', 'blade', 'fascia', 'leaf', 'produce', 'stripe')      # full colour, the rest is tinted
    c = (Card if kind == 'leaf' else Canvas)(round(w * PX), round(h * PX), (.9, .895, .885), seed=name,
                                             tone=COOL if own else DUSK)
    glow = alpha = None
    if kind == 'glass':
        glow = glass(c, i)
    elif kind in ('blade', 'fascia', 'door', 'stripe', 'leaf', 'produce'):
        dict(blade=sign, fascia=fascia, door=door, stripe=stripe, leaf=leaf, produce=produce)[kind](c, i)
        if kind in ('blade', 'fascia'):
            glow = c.a * .35
    else:
        globals()[name](c)
    if kind == 'leaf':
        alpha = (small(c.m) > .5).astype('f4')
        pic = bleed(small(c.a * c.m[..., None]) / np.maximum(small(c.m), 1e-3)[..., None], (small(c.m) > .9).astype('f4'))
    else:
        pic = small(c.a)
        alpha = np.ones(pic.shape[:2], 'f4')
    return name, np.dstack([pic, alpha]), None if glow is None else small(small(glow))


def ground(name):
    return name, globals()[name](), None


def to_image(a):
    # a whisper of dither: soft gradients would band in 8 bits
    n = np.random.default_rng(1).uniform(-.5, .5, a.shape[:2] + (1,)) if a.shape[2] == 3 else 0
    return Image.fromarray(np.clip(a * 255 + .5 + n * .6, 0, 255).astype('u1'))


def main(want):
    names = [n for n in CELLS if not want or n.startswith(tuple(want))]
    grounds = [n for n in ('cobble', 'paving') if not want or n in want]
    # the slow ones first, so no worker is left with a long tail
    names.sort(key=lambda n: -CELLS[n][2] * CELLS[n][3])
    with ProcessPoolExecutor(min(10, os.cpu_count() or 4)) as pool:
        jobs = [pool.submit(ground, n) for n in grounds] + [pool.submit(paint, n) for n in names]
        done = {n: (p, q) for n, p, q in (j.result() for j in jobs)}
    if want:
        out = Path(os.environ.get('TEX_OUT', '.'))
        for n, (p, q) in done.items():
            to_image(p).save(out / f'{n}.png')
            if q is not None:
                to_image(q).save(out / f'{n}_glow.png')
        return
    atlas, glow = np.zeros((ATLAS, ATLAS, 4), 'f4'), np.zeros((ATLAS // 2, ATLAS // 2, 3), 'f4')
    for n in names:
        p, q = done[n]
        x, y = (round(v * ATLAS / 16) for v in CELLS[n][:2])
        atlas[y:y + p.shape[0], x:x + p.shape[1]] = p
        if q is not None:
            glow[y // 2:y // 2 + q.shape[0], x // 2:x // 2 + q.shape[1]] = q
    OUT.mkdir(parents=True, exist_ok=True)
    to_image(atlas).save(OUT / 'atlas.webp', quality=90, method=6, exact=True, alpha_quality=100)
    to_image(glow).save(OUT / 'atlas_glow.webp', quality=82, method=6)
    to_image(done['cobble'][0]).save(OUT / 'cobble.webp', quality=88, method=6)
    to_image(done['paving'][0]).save(OUT / 'paving.webp', quality=88, method=6)
    for f in ('atlas', 'atlas_glow', 'cobble', 'paving'):
        print(f, os.path.getsize(OUT / f'{f}.webp') // 1024, 'KB')


if __name__ == '__main__':
    main(sys.argv[1:])
