# Atlas slot 7 (Dolmabahçe Sarayı front) -> atlas/slot7.png, 512 x 512 RGBA. System Python + Pillow, numpy, scipy:
#   python assets/raw/map/landmarks/palace/make_atlas.py
# The carved pieces are height maps lit from the upper left (class Relief: sun, cast shadow, occlusion in the
# hollows), so marble ornament keeps its depth where the model is a flat face. Drawn at 4x, then reduced; the game
# alpha-tests at 0.5 with mipmaps, so every cut-out has bars and gaps of 3+ pixels. atlas_rects.py holds the pixel
# contract shared with build_palace.py.
# The tuğra is the real one (Abdülmecid I, refs/saltanat_kapisi/tugra_abdulmecid.png, from Wikimedia Commons),
# recoloured gold on the gate's dark green oval. The inscription is the Hazine Kapısı's real panel, a rectified crop of
# a Commons photo (refs/hazine_kapisi/inscription_clean.png, CC BY-SA 3.0, see SOURCES.txt there). Both stand only on the
# street side; what the garden side says is on no photo, so it has ornament and unreadable lines.
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atlas_rects  # noqa: E402

OUT = os.path.join(HERE, "atlas", "slot7.png")
TUGRA = os.path.join(HERE, "refs", "saltanat_kapisi", "tugra_abdulmecid.png")
INSCRIPTION = os.path.join(HERE, "refs", "hazine_kapisi", "inscription_clean.png")
FONT_SERIF = "C:/Windows/Fonts/georgiab.ttf"
FONT_SANS = "C:/Windows/Fonts/arialbd.ttf"
K = 4  # supersampling
RECTS = atlas_rects.pack()

WHITE = (240, 236, 226, 255)
IVORY = (226, 219, 203, 255)
SHADE = (170, 162, 150, 255)
GOLD = (214, 170, 62, 255)
GOLD_D = (150, 108, 30, 255)
GREEN = (24, 70, 52, 255)
GOLD_L = (240, 200, 90, 255)

# base colours of the relief pieces (0..255 RGB)
MARBLE = (236, 233, 225)
VEINS = (176, 180, 184)
CARVED = (244, 240, 230)      # freshly lit carving on the greyer field
FIELD = (214, 212, 206)       # sunk ground behind ornament
SALMON = (226, 178, 152)
SALMON_V = (180, 118, 98)
RED = (150, 52, 40)
GLASS = (44, 60, 78)
IRON = (240, 238, 228)        # painted ironwork
GARDEN = (30, 44, 34)         # what shows through the fine mesh of the gates
GILT = (222, 172, 60)


def canvas(w, h, bg=(0, 0, 0, 0)):
    im = Image.new("RGBA", (w * K, h * K), bg)
    return im, ImageDraw.Draw(im)


def median(ch):
    hist, half, acc = ch.histogram(), ch.width * ch.height / 2, 0
    for v, n in enumerate(hist):
        acc += n
        if acc >= half:
            return v
    return 255


def down(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


# ---------------------------------------------------------------- relief engine
class Pen:
    """Mask painter in tile pixels (floats)."""

    def __init__(s, W, H):
        s.im = Image.new("L", (W, H), 0)
        s.d = ImageDraw.Draw(s.im)

    @staticmethod
    def _p(pts):
        return [(x * K, y * K) for x, y in pts]

    def poly(s, pts, v=255):
        s.d.polygon(s._p(pts), fill=v)
        return s

    def rect(s, x0, y0, x1, y1, v=255):
        if x1 > x0 and y1 > y0:
            s.d.rectangle([x0 * K, y0 * K, x1 * K - 1, y1 * K - 1], fill=v)
        return s

    def ell(s, cx, cy, rx, ry=None, v=255):
        ry = rx if ry is None else ry
        s.d.ellipse([(cx - rx) * K, (cy - ry) * K, (cx + rx) * K, (cy + ry) * K], fill=v)
        return s

    def line(s, pts, w, v=255):
        q = s._p(pts)
        s.d.line(q, fill=v, width=max(1, round(w * K)), joint="curve")
        r = w * K / 2
        for x, y in (q[0], q[-1]):
            s.d.ellipse([x - r, y - r, x + r, y + r], fill=v)
        return s

    def taper(s, pts, w0, w1, v=255):
        n = len(pts)
        for i, (x, y) in enumerate(pts):
            r = (w0 + (w1 - w0) * i / max(1, n - 1)) / 2
            s.ell(x, y, r, r, v)
            if i:
                s.line([pts[i - 1], pts[i]], 2 * r * 0.96, v)
        return s

    def np(s):
        return np.asarray(s.im) > 127


class Relief:
    """Height field (tile pixels) + colour, shaded by bake()."""

    def __init__(s, w, h, col=MARBLE, solid=True, seed=1, veins=0.5):
        s.w, s.h, s.W, s.H = w, h, w * K, h * K
        s.z = np.zeros((s.H, s.W))
        s.c = np.empty((s.H, s.W, 3))
        s.c[:] = col
        s.a = np.full((s.H, s.W), solid)
        s.em = np.zeros((s.H, s.W))      # 1 = colour kept as painted (no relief light)
        s.own = np.zeros((s.H, s.W), bool)   # keep the painted colour under transparent pixels here
        s.rng = random.Random(seed)
        s.nr = np.random.default_rng(seed)
        if veins:
            s.vein(veins)

    def pen(s):
        return Pen(s.W, s.H)

    def vein(s, k, col=VEINS):
        n = s.nr.standard_normal((s.H, s.W))
        f = nd.gaussian_filter(n, (6 * K, 11 * K))
        f /= f.std() + 1e-9
        g = nd.gaussian_filter(n, (1.6 * K, 4 * K))
        g /= g.std() + 1e-9
        yy = np.linspace(0, 1, s.H)[:, None] * s.h / 14
        band = np.abs(np.sin((yy + 0.55 * f + 0.05 * g + np.linspace(0, 1, s.W)[None, :] * s.w / 60) * math.pi))
        v = np.clip(1 - band * 5, 0, 1) * np.clip(0.55 + 0.45 * f, 0.1, 1) * k + 0.12 * k * np.clip(f, -1, 1)
        v = np.clip(v, 0, 1)[..., None]
        s.c = s.c * (1 - v) + np.array(col) * v

    def up(s, pen, h, r, col=None, level=None, solid=True):
        """Raise a mask by h with an edge rounded over r pixels (h < 0 cuts in); level: absolute base height."""
        m = pen.np() if isinstance(pen, Pen) else pen
        if not m.any():
            return s
        d = nd.distance_transform_edt(m) / K
        t = np.clip(d / max(r, 1e-6), 0, 1)
        p = np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1)) * h
        if level is None:
            s.z = np.where(m, s.z + p, s.z)
        else:
            s.z = np.where(m, np.maximum(s.z, level + p), s.z)
        if col is not None:
            s.c[m] = col
        if solid:
            s.a |= m
        return s

    def paint(s, pen, col, k=1.0, flat=False):
        m = pen.np() if isinstance(pen, Pen) else pen
        s.c[m] = s.c[m] * (1 - k) + np.array(col) * k
        if flat:
            s.em[m] = 1
        return s

    def cut(s, pen):
        s.a &= ~(pen.np() if isinstance(pen, Pen) else pen)
        return s

    def grade(s, top=1.0, bottom=1.0):
        s.c *= np.linspace(top, bottom, s.H)[:, None, None]
        return s

    def bake(s, amb=0.47, sun=0.52, ao=0.55, soft=0.35, shadow=0.62, lift=0.36):
        z = nd.gaussian_filter(s.z, soft * K)
        gy, gx = np.gradient(z * K)
        lx, ly, lz = -0.42, -0.62, 0.66           # towards the light: up and left
        nl = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
        dif = np.clip((-gx * lx - gy * ly + lz) * nl, 0, None) / lz
        occ = np.zeros_like(z)
        for rad, k in ((1.5, 0.7), (4, 0.5), (9, 0.35)):
            occ += k * np.clip((nd.gaussian_filter(z, rad * K, mode="nearest") - z) / rad, 0, 1.2)
        occ = np.exp(-ao * 2.6 * occ)
        sh = np.zeros_like(z)
        slope = lz / math.hypot(lx, ly)
        for i in range(1, 15):
            t = i * 0.75
            ox, oy = lx / math.hypot(lx, ly) * t * K, ly / math.hypot(lx, ly) * t * K
            q = nd.shift(z, (-oy, -ox), order=1, mode="nearest")
            sh = np.maximum(sh, np.clip((q - z - slope * t) * 1.4, 0, 1))
        sh = nd.gaussian_filter(sh, 0.4 * K)
        lit = np.clip(dif, 0, 1.35) * (1 - shadow * sh)
        warm, cool = np.array([1.03, 1.0, 0.94]), np.array([0.93, 0.98, 1.06])
        L = amb * occ[..., None] * cool + sun * (0.35 + 0.65 * occ[..., None]) * lit[..., None] * warm
        L = lift + (1 - lift) * L                 # marble glows: its hollows stay grey, never ink
        L = L * (1 - s.em[..., None]) + s.em[..., None]
        # grime in the hollows: warm grey
        gr = np.clip(1 - occ, 0, 1)[..., None] * (1 - s.em[..., None]) * 0.45
        c = s.c * (1 - gr) + s.c * np.array([0.80, 0.76, 0.70]) * gr
        rgb = np.clip(c * L, 0, 255)
        a = np.where(s.a, 255, 0)
        im = np.dstack([rgb, a]).astype(np.uint8)
        # colour under the transparent parts: nearest solid colour (no dark or white fringes)
        if not s.a.all() and s.a.any():
            idx = nd.distance_transform_edt(~s.a, return_distances=False, return_indices=True)
            near = im[..., :3][idx[0], idx[1]]
            im[..., :3] = np.where((s.own & ~s.a)[..., None], im[..., :3], near)
        im = Image.fromarray(im, "RGBA")
        rgb = im.convert("RGB").resize((s.w, s.h), Image.LANCZOS)
        al = im.split()[3].resize((s.w, s.h), Image.BOX)
        out = rgb.convert("RGBA")
        out.putalpha(al)
        return out


# ---------------------------------------------------------------- ornament vocabulary (all sizes in tile pixels)
def leafy(p, x, y, ang, ln, wd, lobes=4):
    """Acanthus leaf outline from (x, y) along ang (radians, y down)."""
    ca, sa = math.cos(ang), math.sin(ang)
    side = []
    n = 26
    for i in range(n + 1):
        t = i / n
        w = wd / 2 * math.sin(math.pi * min(1.0, t * 0.92 + 0.06)) ** 0.7 * (0.72 + 0.28 * abs(math.sin(math.pi * lobes * t)))
        side.append((t * ln, w))
    pts = [(a, w) for a, w in side] + [(a, -w) for a, w in reversed(side)]
    p.poly([(x + a * ca - b * sa, y + a * sa + b * ca) for a, b in pts])
    return p


def acanthus(R, x, y, ang, ln, wd, h=2.2, lobes=4, col=CARVED):
    R.up(leafy(R.pen(), x, y, ang, ln, wd, lobes), h, wd * 0.32, col)
    ca, sa = math.cos(ang), math.sin(ang)
    R.up(R.pen().line([(x + ca * ln * 0.08, y + sa * ln * 0.08), (x + ca * ln * 0.86, y + sa * ln * 0.86)], max(0.5, wd * 0.09)),
         -h * 0.45, 0.6, solid=False)


def dome(R, x, y, r, h=None, col=CARVED, ry=None):
    R.up(R.pen().ell(x, y, r, ry), h if h is not None else r * 0.8, r, col)


def ring(R, x, y, r, w, h=1.4, col=CARVED, ry=None):
    ry = r if ry is None else ry
    p = R.pen().ell(x, y, r + w / 2, ry + w / 2)
    p.ell(x, y, r - w / 2, ry - w / 2, 0)
    R.up(p, h, w / 2, col)


def rosette_r(R, x, y, r, n=12, h=2.2, ground=FIELD, rim=True):
    if rim:
        R.up(R.pen().ell(x, y, r), 1.0, 0.6, CARVED)
        R.up(R.pen().ell(x, y, r * 0.86), -1.9, 0.8, ground)
        rr = r * 0.80
    else:
        rr = r
    for i in range(n):
        a = 2 * math.pi * i / n
        p = R.pen()
        p.poly([(x + math.cos(a) * rr * 0.22, y + math.sin(a) * rr * 0.22),
                (x + math.cos(a - 0.62 * math.pi / n) * rr * 0.72, y + math.sin(a - 0.62 * math.pi / n) * rr * 0.72),
                (x + math.cos(a) * rr * 0.98, y + math.sin(a) * rr * 0.98),
                (x + math.cos(a + 0.62 * math.pi / n) * rr * 0.72, y + math.sin(a + 0.62 * math.pi / n) * rr * 0.72)])
        R.up(p, h, rr * 0.13, CARVED)
    dome(R, x, y, rr * 0.27, h * 1.3)


def shell_r(R, cx, cy, r, h=2.4, n=9, a0=math.pi, a1=2 * math.pi, col=CARVED):
    for i in range(n):
        a = a0 + (a1 - a0) * (i + 0.5) / n
        da = (a1 - a0) / n * 0.48
        p = R.pen().poly([(cx + math.cos(a) * r * 0.1, cy + math.sin(a) * r * 0.1),
                          (cx + math.cos(a - da) * r * 0.9, cy + math.sin(a - da) * r * 0.9),
                          (cx + math.cos(a) * r, cy + math.sin(a) * r),
                          (cx + math.cos(a + da) * r * 0.9, cy + math.sin(a + da) * r * 0.9)])
        R.up(p, h, r * math.sin(da) * 0.75, col)
    dome(R, cx, cy, r * 0.16, h, col)


def swag(R, x0, y0, x1, y1, sag, r, n=None):
    """Fruit and leaf garland."""
    L = abs(x1 - x0)
    n = n or max(7, int((L + 2 * abs(sag)) / (r * 0.7)))
    for i in range(n + 1):
        u = i / n
        x = x0 + (x1 - x0) * u
        y = y0 + (y1 - y0) * u + sag * math.sin(math.pi * u)
        k = r * (0.55 + 0.55 * math.sin(math.pi * u))
        for j in range(3):
            dx, dy = R.rng.uniform(-0.5, 0.5) * k, R.rng.uniform(-0.75, 0.75) * k
            dome(R, x + dx, y + dy, k * R.rng.uniform(0.45, 0.65), 1.6)


def wreath(R, x, y, rx, ry, w, n=22):
    for i in range(n):
        a = 2 * math.pi * i / n
        px, py = x + math.cos(a) * rx, y + math.sin(a) * ry
        t = math.atan2(math.cos(a) * ry, -math.sin(a) * rx)
        acanthus(R, px - math.cos(t) * w * 0.7, py - math.sin(t) * w * 0.7, t + (0.35 if i % 2 else -0.35), w * 1.7, w, 1.8, 2)


def spiral(cx, cy, r0, r1, a0, turns, n=40):
    return [(cx + math.cos(a0 + turns * 2 * math.pi * t) * (r0 + (r1 - r0) * t),
             cy + math.sin(a0 + turns * 2 * math.pi * t) * (r0 + (r1 - r0) * t)) for t in [i / n for i in range(n + 1)]]


def volute(R, cx, cy, r, a0=0.0, turns=1.6, w=None, h=2.4, sgn=1, col=CARVED):
    w = w or r * 0.34
    R.up(R.pen().taper(spiral(cx, cy, r, r * 0.16, a0, sgn * turns), w, w * 0.55), h, w * 0.5, col)
    dome(R, cx, cy, r * 0.24, h, col)


def bezier(p, n=30):
    out = []
    for i in range(n + 1):
        t = i / n
        q = list(p)
        while len(q) > 1:
            q = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(q, q[1:])]
        out.append(q[0])
    return out


def moulding(R, y, h, lift=1.6, x0=0.0, x1=None, col=CARVED):
    R.up(R.pen().rect(x0, y, R.w if x1 is None else x1, y + h), lift, h * 0.5, col)


def segment(x0, x1, y, rise, n=24):
    """Points of a circular segment arch from (x0, y) to (x1, y) rising by rise."""
    c = (x1 - x0) / 2
    r = (c * c + rise * rise) / (2 * rise)
    cx, cy = (x0 + x1) / 2, y - rise + r
    a = math.asin(min(1, c / r))
    if rise > c:
        a = math.pi - a
    return [(cx + math.sin(-a + 2 * a * i / n) * r, cy - math.cos(-a + 2 * a * i / n) * r) for i in range(n + 1)]


# ---------------------------------------------------------------- the pieces
def marble(w, h):
    R = Relief(w, h, MARBLE, seed=4, veins=0.75)
    R.em[:] = 1
    return R.bake()


def leaf(w, h):
    """One leaf of the iron gates (refs/saltanat_kapisi/01, 02): white cast iron, a solid foot panel with a roundel, a
    bar-and-lozenge mesh round two medallions, an openwork crest rising to a pine cone in the middle, all white (hazine 07, saltanat 02). The
    openings are cut out, and the garden's dark green stays under them so that far mip levels darken, not whiten."""
    R = Relief(w, h, GARDEN, solid=False, veins=0)
    R.own = np.ones((R.H, R.W), bool)
    st, y_sh, y_mid, y_low = 5.5, h * 0.235, h * 0.66, h * 0.70
    yy = np.arange(R.H)[:, None] / K
    body = np.broadcast_to(yy >= y_sh, (R.H, R.W))
    # foot panel: solid, painted
    p = R.pen().rect(0, y_mid, w, h)
    R.up(p, 0.4, 0.3, IRON)
    R.up(R.pen().rect(st + 3, y_low + 6, w - st - 3, h - 11), -1.6, 0.8, (206, 206, 196))
    R.up(R.pen().rect(st + 7, y_low + 10, w - st - 7, h - 15), 1.2, 0.8, IRON)
    # mesh: verticals + lozenges
    n = 5
    x0, x1 = st, w - st
    cw = (x1 - x0) / n
    for i in range(1, n):
        x = x0 + cw * i
        R.up(R.pen().rect(x - 1.9, y_sh, x + 1.9, y_mid), 1.6, 1.2, IRON)
    for k in range(-14, 24):
        for sg in (-1, 1):
            a = x0 + k * cw
            p = R.pen().line([(a, y_mid), (a + sg * (y_mid - y_sh) * 0.62, y_sh)], 2.6)
            m = p.np() & (yy >= y_sh) & (yy <= y_mid)
            m[:, :int(st * K)] = False
            m[:, int((w - st) * K):] = False
            R.up(m, 1.2, 1.0, IRON)
    # stiles and rails
    for a, b in ((0, st), (w - st, w)):
        R.up(R.pen().rect(a, y_sh - 3, b, h), 2.6, 1.6, IRON)
    for y, t in ((y_sh - 3, 6), (y_mid - 3, 6), (h - 9, 9)):
        R.up(R.pen().rect(0, y, w, y + t), 2.6, 1.8, IRON)
    for y in (y_sh + 4, y_mid - 9):
        R.up(R.pen().rect(st, y, w - st, y + 2.6), 1.6, 1.2, IRON)
    # medallions with raised rims
    for cy, r in ((h * 0.355, 17.0), (h * 0.535, 19.0), ((y_low + h) / 2 - 1, 21.0)):
        R.up(R.pen().ell(w / 2, cy, r + 2.6), 2.2, 1.4, IRON)
        R.up(R.pen().ell(w / 2, cy, r), -1.6, 1.0, (228, 226, 214))
        rosette_r(R, w / 2, cy, r * 0.96, 10, 2.4, rim=False)
        dome(R, w / 2, cy, r * 0.2, 3.0, IRON)
    # crest: volutes stepping up to the middle, shell, pine cone; cut out
    c = w / 2
    yb = y_sh - 2
    for sg in (-1, 1):
        volute(R, c + sg * w * 0.36, yb - 9, 8.5, math.pi / 2, 1.3, 4.0, 2.4, sg, IRON)
        volute(R, c + sg * w * 0.19, yb - 21, 9.0, math.pi / 2, 1.3, 4.2, 2.4, sg, IRON)
        R.up(R.pen().taper(bezier([(c + sg * w * 0.47, yb), (c + sg * w * 0.42, yb - 24), (c + sg * w * 0.2, yb - 22), (c + sg * 4, yb - 42)]), 4.6, 3.4),
             2.4, 1.8, IRON)
        acanthus(R, c + sg * w * 0.33, yb - 16, -math.pi / 2 + sg * 0.35, 13, 7, 2.2, 3, IRON)
        dome(R, c + sg * (w / 2 - 3.2), yb - 4, 3.2, 3.0, IRON)
    shell_r(R, c, yb - 6, 13, 2.4, 7, col=IRON)
    R.up(R.pen().rect(c - 2.6, yb - 44, c + 2.6, yb - 16), 2.4, 1.6, IRON)
    dome(R, c, yb - 34, 6.0, 3.6, IRON)
    dome(R, c, yb - 46, 5.2, 4.0, IRON, 7.0)
    # openings
    solid = np.zeros((R.H, R.W), bool)
    solid |= (R.z > 0.05) | (yy >= y_mid)
    R.a = solid
    R.own &= body
    R.em[~solid] = 1
    return R.bake(amb=0.56, sun=0.52)


def lattice(w, h):
    """Pierced marble balustrade: interlaced rings between dies, sunk ground cut out."""
    R = Relief(w, h, CARVED, solid=False, veins=0)
    n = 8
    cw = w / n
    for i in range(n):
        cx, cy = (i + 0.5) * cw, h / 2
        ring(R, cx, cy, cw * 0.36, 3.6, 2.2)
        dome(R, cx, cy, 3.0, 2.2)
        for sx in (-1, 1):
            for sy in (-1, 1):
                R.up(R.pen().line([(cx + sx * 2.0, cy + sy * 2.0), (cx + sx * cw * 0.5, cy + sy * h * 0.5)], 3.2), 1.8, 1.4, CARVED)
    for i in range(n + 1):
        R.up(R.pen().rect(i * cw - 1.8, 0, i * cw + 1.8, h), 2.2, 1.4, CARVED)
    for y in (0, h - 3.2):
        R.up(R.pen().rect(0, y, w, y + 3.2), 2.0, 1.4, CARVED)
    return R.bake()


def cresting(w, h):
    """Lace cresting standing on the balustrades (refs 07, 13): trefoils between small palmettes."""
    R = Relief(w, h, CARVED, solid=False, veins=0)
    n = 10
    cw = w / n
    for i in range(n):
        cx = (i + 0.5) * cw
        ring(R, cx, h - 6.2, 3.9, 2.8, 1.8)
        dome(R, cx, h - 12.4, 2.7, 2.0)
        R.up(R.pen().poly([(cx - 1.4, h - 11), (cx + 1.4, h - 11), (cx, 0.4)]), 1.8, 1.0, CARVED)
        acanthus(R, i * cw, h - 1, -math.pi / 2, 8.5, 5.0, 1.8, 2)
        acanthus(R, (i + 1) * cw, h - 1, -math.pi / 2, 8.5, 5.0, 1.8, 2)
    R.up(R.pen().rect(0, h - 3, w, h), 2.0, 1.2, CARVED)
    return R.bake()


def entab(w, h):
    """Architrave in two fasciae with little drops, rosette frieze in sunk panels between scroll consoles, bed mould."""
    R = Relief(w, h, MARBLE, veins=0.4, seed=8)
    n = 6
    cw = w / n
    y1, y2, y3 = h * 0.12, h * 0.66, h * 0.76      # bed mould / frieze / upper fascia
    R.up(R.pen().rect(0, 0, w, y1), 3.0, 1.6, CARVED)
    R.up(R.pen().rect(0, y1, w, y2), -1.2, 0.8, FIELD)
    R.up(R.pen().rect(0, y2, w, y3), 2.4, 1.6, CARVED)
    R.up(R.pen().rect(0, y3 + 0.6, w, h * 0.88), 0.8, 0.6)
    for i in range(n):
        cx = (i + 0.5) * cw
        cy = (y1 + y2) / 2
        R.up(R.pen().rect(cx - cw * 0.32, y1 + 1.5, cx + cw * 0.32, y2 - 1.5), -1.0, 0.7, FIELD)
        rosette_r(R, cx, cy, min(cw * 0.32, (y2 - y1) * 0.46), 10, 2.6, rim=False)
        for x in (i * cw, (i + 1) * cw):
            R.up(R.pen().poly([(x - 3.4, y1), (x + 3.4, y1), (x + 2.2, y2 + 1), (x - 2.2, y2 + 1)]), 4.6, 2.0, CARVED)
            dome(R, x, y1 + 4.2, 3.4, 2.0)
            dome(R, x, y2 - 1.5, 2.2, 1.6)
            R.up(R.pen().rect(x - 2.6, y3, x + 2.6, y3 + 5.0), 2.0, 1.2, CARVED)
    return R.bake(shadow=0.7)


def modil(w, h):
    """Cornice soffit (top = outer lip): square dentils, two close greys, so that it reads as cut stone at a distance."""
    R = Relief(w, h, (214, 214, 212), veins=0)
    n = 15
    for i in range(n):
        x = (i + 0.5) * w / n
        R.up(R.pen().rect(x - 2.3, 3.4, x + 2.3, h - 3.0), 2.2, 0.8, (238, 237, 233))
    R.up(R.pen().rect(0, 0, w, 3.0), 2.6, 1.2, CARVED)
    R.up(R.pen().rect(0, h - 2.6, w, h), 1.6, 1.0, CARVED)
    im = np.asarray(R.bake(shadow=0.22, ao=0.26, lift=0.62)).astype(float)
    # the game lights undersides with a warm ground colour: the stone starts cool, or the cornices read as timber
    im[..., :3] *= (0.74, 0.86, 1.0)
    return Image.fromarray(im.clip(0, 255).astype("uint8"))


def archi(w, h):
    """Archivolt: bead, leaf band, plain fillet, outer roll (bottom = the opening's edge)."""
    R = Relief(w, h, FIELD, veins=0)
    R.up(R.pen().rect(0, 0, w, 3.0), 3.0, 1.5, CARVED)
    R.up(R.pen().rect(0, h - 3.4, w, h), 2.4, 1.6, CARVED)
    n = 16
    for i in range(n):
        x = (i + 0.5) * w / n
        R.up(leafy(R.pen(), x, h - 3.6, -math.pi / 2, h - 7.2, 6.4, 2), 2.4, 1.8, CARVED)
        dome(R, i * w / n, h - 5.4, 1.5, 1.6)
        dome(R, (i + 1) * w / n, h - 5.4, 1.5, 1.6)
    return R.bake(shadow=0.7)


def spandrel(w, h):
    """Left edge = the keystone's axis, bottom = springing: roundel in the outer corner, acanthus rinceau from the
    keystone down the outer side (refs/hazine_kapisi/01, saltanat 01 crop)."""
    R = Relief(w, h, FIELD, seed=12, veins=0.5)
    m = w / 4.0                          # pixels per metre (tile = 4.0 m wide)
    ro = 3.22 * m
    # raised outer frame
    f = R.pen().rect(0, 0, w, h)
    f.rect(0, 5, w - 5, h, 0)
    R.up(f, 2.6, 1.8, CARVED)
    f = R.pen().rect(0, 7.5, w - 7.5, h)
    f.rect(0, 9.5, w - 9.5, h, 0)
    R.up(f, 1.2, 0.9, CARVED)
    cx, cy, r = w - 30.0, 30.0, 19.0
    R.up(R.pen().ell(cx, cy, r + 2.5), 1.6, 1.4, CARVED)
    rosette_r(R, cx, cy, r, 12, 2.8)
    # rinceau along the arch: from the keystone over the roundel's left, and down its right side
    P = lambda ang, rr: (math.cos(ang) * rr * m, h - math.sin(ang) * rr * m)
    for a0, a1, sg in ((1.38, 1.02, 1), (0.10, 0.56, -1)):
        pts = [P(a0 + (a1 - a0) * i / 16, 3.42 + 0.12 * math.sin(i / 16 * math.pi)) for i in range(17)]
        R.up(R.pen().taper(pts, 4.4, 2.2), 2.4, 1.6, CARVED)
        for i in (1, 5, 9, 13):
            x, y = pts[i]
            x2, y2 = pts[i + 3]
            t = math.atan2(y2 - y, x2 - x)
            acanthus(R, x, y, t - sg * 0.75, 15 - i * 0.35, 8.5, 2.6, 3)
            acanthus(R, x, y, t + sg * 0.2, 9, 5.5, 2.0, 2)
    volute(R, 24.0, 24.0, 7.5, 0.6, 1.4, 3.6, 2.4, 1)
    acanthus(R, 32, 26, -0.35, 24, 11, 2.6, 4)
    acanthus(R, 14, 20, -1.2, 11, 7, 2.2, 3)
    volute(R, w - 17, h * 0.55, 6.2, 1.4, 1.4, 3.2, 2.4, -1)
    acanthus(R, w - 16, h * 0.60, 1.5, 24, 9.5, 2.6, 4)
    acanthus(R, w - 14, h * 0.50, -1.4, 14, 8, 2.4, 3)
    # the opening's moulded edge drawn under the archivolt
    p = R.pen().ell(0, h, ro + 3)
    p.ell(0, h, ro, None, 0)
    R.up(p, 1.6, 1.2, CARVED)
    p = R.pen().ell(0, h, ro)
    R.paint(p, (150, 146, 140))
    R.z[p.np()] = -3.0
    return R.bake(shadow=0.72, ao=0.7)


def courses(R, y0, y1, n, x0=0, x1=None, depth=-1.5, joints=True):
    x1 = R.w if x1 is None else x1
    p = R.pen()
    for i in range(1, n):
        y = y0 + (y1 - y0) * i / n
        p.rect(x0, y - 0.7, x1, y + 0.7)
    R.up(p, depth, 0.6)


def bay(w, h):
    """Street-wall bay (refs/saltanat_kapisi/07, 13): rusticated courses bent round a rosette roundel, shade under the
    cornice, weathered foot."""
    R = Relief(w, h, MARBLE, seed=21, veins=0.7)
    cx, cy, r = w / 2, h * 0.40, 9.4
    courses(R, 0, h, 8)
    # voussoirs fanning round the roundel
    fan = R.pen().ell(cx, cy, r + 7)
    R.z[fan.np()] = 0
    p = R.pen()
    for i in range(14):
        a = 2 * math.pi * (i + 0.5) / 14
        p.line([(cx + math.cos(a) * r, cy + math.sin(a) * r), (cx + math.cos(a) * (r + 7), cy + math.sin(a) * (r + 7))], 1.0)
    p2 = R.pen().ell(cx, cy, r + 7.2)
    p2.ell(cx, cy, r + 6.2, None, 0)
    R.up(p.np() | p2.np(), -1.4, 0.6)
    R.up(R.pen().ell(cx, cy, r + 1.5), 2.2, 1.6, CARVED)
    rosette_r(R, cx, cy, r, 10, 2.4)
    im = R.bake(shadow=0.7)
    # cornice shade and foot grime
    a = np.asarray(im).astype(float)
    y = np.linspace(0, 1, h)[:, None, None]
    n = nd.gaussian_filter(np.random.default_rng(3).standard_normal((h, w)), (9, 2.2))
    n = (n / n.std())[..., None]
    k = (1 - 0.34 * np.clip(1 - y * 9, 0, 1)) * (1 - 0.26 * np.clip((y - 0.72 + 0.03 * n) / 0.28, 0, 1)) * (1 - 0.05 * np.clip(n - 0.6, 0, 1.4))
    a[..., :3] = np.clip(a[..., :3] * k * np.where(y > 0.72, [0.99, 0.985, 0.96], [1, 1, 1]), 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def glass(R, pen, dark=GLASS):
    m = pen.np()
    R.z[m] = -3.2
    y = np.linspace(0, 1, R.H)[:, None, None]
    x = np.linspace(0, 1, R.W)[None, :, None]
    c = np.array(dark) * (0.86 + 0.38 * (1 - y)) * (1 + 0.22 * (np.abs((x * 1.3 + y * 0.8) % 0.5 - 0.25) < 0.045))
    R.c = np.where(m[..., None], c, R.c)
    return m


def arched(p, cx, w, ztop, zbot, v=255):
    """Round-headed opening in tile pixels: top edge at ztop."""
    r = w / 2
    p.ell(cx, ztop + r, r, None, v)
    p.rect(cx - r, ztop + r, cx + r, zbot, v)
    return p


def pavwin(w, h):
    """Arched window of a corner pavilion (refs/saltanat_kapisi/11, 13): dark glass, brown frame, round-headed twin lights."""
    R = Relief(w, h, (112, 78, 52), solid=False, seed=31, veins=0)
    c = w / 2
    shape = arched(R.pen(), c, w, 0, h)
    R.up(shape, 0.4, 0.2, (112, 78, 52))
    g = R.pen()
    y0 = c + 3                                              # transom below the fan
    fan = arched(R.pen(), c, w - 9, 4.5, y0 - 2).rect(0, y0 - 2, w, h, 0)
    glass(R, fan)
    for sg in (-1, 1):
        x = c + sg * (w - 9) / 4 + sg * 0.6
        glass(R, arched(R.pen(), x, (w - 9) / 2 - 2.4, y0 + 2.5, h * 0.66).rect(0, h * 0.66, w, h, 0))
        glass(R, R.pen().rect(x - (w - 9) / 4 + 1.2, h * 0.66 + 3, x + (w - 9) / 4 - 1.2, h - 5))
    m = fan.np()
    for a in (0.25, 0.5, 0.75):
        t = math.pi * a
        g.line([(c, y0 - 2), (c - math.cos(t) * c, y0 - 2 - math.sin(t) * c)], 1.9)
    g.ell(c, y0 - 2, 6.5)
    R.up(g.np() & m, 2.6, 0.9, (132, 94, 62))
    a = np.asarray(R.bake(shadow=0.6)).copy()
    k = np.asarray(Image.fromarray((shape.np() * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS))
    a[..., 3] = k
    a[..., :3] = np.where(k[..., None] < 200, np.array((112, 78, 52), np.uint8), a[..., :3])
    return Image.fromarray(a, "RGBA")


def pavtop(w, h):
    """Carved upper stage of a corner pavilion: oval rosette in a wreath under a round hood, colonnettes with vases."""
    R = Relief(w, h, FIELD, seed=41, veins=0.5)
    c = w / 2
    R.up(R.pen().rect(0, h - 9, w, h), 3.0, 1.8, CARVED)
    R.up(R.pen().rect(0, 0, w, 6), 3.0, 1.8, CARVED)
    p = R.pen().ell(c, h * 0.44, 24, 30)
    p.ell(c, h * 0.44, 19.5, 25.5, 0)
    R.up(p, 3.0, 2.0, CARVED)
    wreath(R, c, h * 0.46, 13.5, 18.5, 5.5, 18)
    R.up(R.pen().ell(c, h * 0.46, 11, 15.5), 1.4, 1.2, CARVED)
    for i in range(12):
        a = 2 * math.pi * i / 12
        R.up(R.pen().line([(c + math.cos(a) * 3, h * 0.46 + math.sin(a) * 4), (c + math.cos(a) * 9, h * 0.46 + math.sin(a) * 13)], 2.4), 2.0, 1.2, CARVED)
    dome(R, c, h * 0.46, 3.4, 3.0)
    shell_r(R, c, h * 0.86, 11, 2.6, 7)
    for sg in (-1, 1):
        x = c + sg * 28
        R.up(R.pen().rect(x - 4.5, h * 0.74, x + 4.5, h - 9), 2.6, 1.4, CARVED)
        R.up(R.pen().rect(x - 3, h * 0.2, x + 3, h * 0.74), 3.0, 2.8, CARVED)
        for y in (0.2, 0.36, 0.52, 0.74):
            R.up(R.pen().rect(x - 4.6, h * y - 1.6, x + 4.6, h * y + 1.6), 2.0, 1.4, CARVED)
        volute(R, c + sg * 17, h * 0.84, 5.5, 0, 1.4, 2.8, 2.2, sg)
        acanthus(R, c + sg * 20, 16, -math.pi / 2 + sg * 0.9, 13, 9, 2.4, 3)
    return R.bake(shadow=0.72, ao=0.7)


def tymp(w, h):
    """Segmental hood tympanum: shell and scrolls."""
    R = Relief(w, h, FIELD, seed=43, veins=0.4)
    c = w / 2
    shell_r(R, c, h - 5, 15, 2.8, 9)
    for sg in (-1, 1):
        volute(R, c + sg * 24, h - 12, 7, 0, 1.4, 3.4, 2.4, sg)
        acanthus(R, c + sg * 29, h - 6, 0 if sg > 0 else math.pi, 13, 8, 2.4, 3)
        acanthus(R, c + sg * 15, h - 18, -math.pi / 2 + sg * 0.7, 11, 7, 2.2, 3)
    R.up(R.pen().rect(0, h - 4, w, h), 2.4, 1.6, CARVED)
    return R.bake(shadow=0.72, ao=0.7)


def panel(w, h):
    """Saltanat side panel (refs/saltanat_kapisi/01, 06): salmon marble in a white moulded frame, a wreathed oval, a
    garland with a bow above, a drop with a rosette below."""
    R = Relief(w, h, SALMON, seed=11, veins=0)
    R.vein(0.95, SALMON_V)
    R.vein(0.5, (240, 214, 196))
    f = R.pen().rect(0, 0, w, h)
    f.rect(4.5, 4.5, w - 4.5, h - 4.5, 0)
    R.up(f, 3.0, 2.0, CARVED)
    f = R.pen().rect(7, 7, w - 7, h - 7)
    f.rect(8.6, 8.6, w - 8.6, h - 8.6, 0)
    R.up(f, 1.0, 0.7, (244, 220, 202))
    c, cy = w / 2, h * 0.47
    R.up(R.pen().ell(c, cy, 16, 22), 1.6, 1.4, CARVED)
    wreath(R, c, cy, 14.5, 20.5, 6.0, 20)
    R.up(R.pen().ell(c, cy, 10.5, 16), 3.0, 8.0, (246, 226, 210))
    swag(R, 11, 18, w - 11, 18, 10, 3.6)
    for sg in (-1, 1):
        acanthus(R, c, 14, math.pi / 2 - sg * 1.2, 12, 6, 2.2, 2)
        R.up(R.pen().taper([(c + sg * 15.5, 20), (c + sg * 16.5, 30), (c + sg * 15.5, 38)], 3.6, 1.6), 1.8, 1.4, CARVED)
        acanthus(R, c + sg * 3, cy - 21, -math.pi / 2 + sg * 0.8, 11, 7, 2.4, 3)
        acanthus(R, c + sg * 3, cy + 21, math.pi / 2 - sg * 0.8, 11, 7, 2.4, 3)
    dome(R, c, 14, 3.4, 2.8)
    for k in range(4):
        dome(R, c, cy + 28 + k * 5.4, 3.2 - 0.45 * k, 2.4)
    rosette_r(R, c, h - 24, 9.5, 10, 2.6, SALMON, rim=False)
    return R.bake(shadow=0.7)


def trophy(w, h):
    """Hazine: the field over a blind niche (4.4 m x 3.9 m, niche arch R 1.8 at the foot): lozenge ground, broken
    pediment with an urn, swags at the sides."""
    R = Relief(w, h, MARBLE, seed=51, veins=0.4)
    m = w / 4.4
    for k in range(-14, 26):
        for sg in (-1, 1):
            R.up(R.pen().line([(k * 7.0, 0), (k * 7.0 + sg * h, h)], 1.0), -0.9, 0.5)
    c = w / 2
    ro = 2.12 * m
    acanthus(R, c, 24, -math.pi / 2, 22, 15, 3.0, 4)
    dome(R, c, 27, 5.5, 4.0, CARVED, 7.5)
    for y, r in ((38, 4.4), (46, 3.4)):
        dome(R, c, y, r, 3.0)
    for sg in (-1, 1):
        R.up(R.pen().taper(bezier([(c + sg * 24, 26), (c + sg * 22, 8), (c + sg * 10, 6), (c + sg * 6, 12)]), 5.0, 3.2), 3.0, 2.0, CARVED)
        R.up(R.pen().rect(c + min(sg * 12, sg * 26), 25, c + max(sg * 12, sg * 26), 29), 2.6, 1.6, CARVED)
        R.up(R.pen().rect(c + min(sg * 14, sg * 20), 29, c + max(sg * 14, sg * 20), 45), 2.2, 1.6, CARVED)
        volute(R, c + sg * 28, 34, 5.0, 0, 1.4, 2.6, 2.4, sg)
        swag(R, c + sg * 22, 38, c + sg * 40, 32, 13, 3.4)
        acanthus(R, c + sg * 40, 32, -math.pi / 2, 14, 8, 2.4, 3)
        for k in range(4):
            dome(R, c + sg * 40, 42 + k * 7, 3.0, 2.4)
        acanthus(R, c + sg * 40, h - 14, math.pi / 2, 12, 8, 2.4, 3)
    p = R.pen().ell(c, h, ro)
    R.paint(p, (150, 146, 140))
    R.z[p.np()] = -3.0
    return R.bake(shadow=0.72, ao=0.7)


def hside(w, h):
    """Hazine side crest (refs/hazine_kapisi/01, 02): rosette roundel under a round hood, garland, shell, corner leaves."""
    R = Relief(w, h, MARBLE, seed=61, veins=0.4)
    c = w / 2
    R.up(R.pen().rect(0, h - 7, w, h), 2.4, 1.6, CARVED)
    p = R.pen().ell(c, 24, 21)
    p.ell(c, 24, 17, None, 0)
    R.up(p, 3.0, 2.0, CARVED)
    rosette_r(R, c, 24, 15, 12, 2.8)
    swag(R, 12, 36, w - 12, 36, 16, 5.0)
    shell_r(R, c, h - 8, 10, 2.6, 7)
    for sg in (-1, 1):
        x = c + sg * (w / 2 - 7)
        R.up(R.pen().rect(x - 5, 30, x + 5, 36), 3.0, 1.8, CARVED)
        for k in range(3):
            dome(R, x, 41 + k * 6.4, 3.8, 2.8)
        acanthus(R, x, h - 8, -math.pi / 2, 13, 10, 2.8, 3)
        acanthus(R, x, 28, -math.pi / 2 + sg * 0.1, 15, 9, 2.6, 3)
    return R.bake(shadow=0.72, ao=0.7)


def pinn(w, h):
    """Attic aedicule face: twin consoles, a sunk panel with a roundel, a segmental hood with a shell."""
    R = Relief(w, h, MARBLE, seed=71, veins=0.3)
    c = w / 2
    R.up(R.pen().rect(0, h - 7, w, h), 3.0, 1.8, CARVED)
    R.up(R.pen().rect(0, 24, w, 30), 3.4, 2.0, CARVED)
    R.up(R.pen().rect(9.5, 32, w - 9.5, h - 9), -1.6, 0.8, FIELD)
    rosette_r(R, c, (32 + h - 9) / 2 - 4, 8.5, 9, 2.4, rim=False)
    acanthus(R, c, h - 10, -math.pi / 2, 14, 9, 2.4, 3)
    for sg in (-1, 1):
        x = c + sg * (w / 2 - 4.8)
        R.up(R.pen().poly([(x - 3.8, 30), (x + 3.8, 30), (x + 2.6, h - 9), (x - 2.6, h - 9)]), 3.0, 2.0, CARVED)
        dome(R, x, 36, 3.6, 2.4)
        dome(R, x, h - 14, 2.8, 2.0)
    arc = segment(2, w - 2, 24, 20)
    R.up(R.pen().line(arc, 5.0), 3.2, 2.0, CARVED)
    shell_r(R, c, 23, 12, 2.8, 7)
    out = R.pen().poly([(0, 24)] + segment(0, w, 24, 23.5) + [(w, 24), (w, h), (0, h)])
    R.a = out.np()
    return R.bake(shadow=0.72, ao=0.7)


def crest(w, h):
    """The crest over a gate (Saltanat ref 01 crop): curved hood, heaped foliage and fruit, volutes, vase, pine cone."""
    R = Relief(w, h, CARVED, solid=False, seed=81, veins=0)
    c = w / 2
    body = [(c - w * 0.40, h), (c - w * 0.36, h * 0.72), (c - w * 0.27, h * 0.50), (c - w * 0.16, h * 0.34), (c, h * 0.24),
            (c + w * 0.16, h * 0.34), (c + w * 0.27, h * 0.50), (c + w * 0.36, h * 0.72), (c + w * 0.40, h)]
    R.up(R.pen().poly(body), 0.6, 0.5, FIELD)
    R.up(R.pen().rect(0, h - 8, w, h), 3.0, 2.0, CARVED)
    for sg in (-1, 1):
        pts = bezier([(c + sg * w * 0.47, h - 9), (c + sg * w * 0.45, h * 0.62), (c + sg * w * 0.24, h * 0.60), (c + sg * w * 0.15, h * 0.32)])
        R.up(R.pen().taper(pts, 8.5, 5.5), 3.6, 3.0, CARVED)
        volute(R, c + sg * w * 0.40, h - 19, 9.5, math.pi / 2, 1.5, 4.6, 3.2, sg)
        volute(R, c + sg * w * 0.24, h * 0.47, 8.0, math.pi / 2, 1.5, 4.2, 3.2, sg)
        acanthus(R, c + sg * w * 0.33, h * 0.62, -math.pi / 2 + sg * 0.55, 20, 12, 3.0, 4)
        acanthus(R, c + sg * w * 0.13, h * 0.36, -math.pi / 2 + sg * 0.45, 18, 11, 3.0, 4)
        acanthus(R, c + sg * 10, h * 0.62, -math.pi / 2 + sg * 0.6, 20, 11, 3.0, 4)
        acanthus(R, c + sg * 13, h - 12, sg * 0.0 if sg > 0 else math.pi, 22, 11, 3.0, 4)
    wreath(R, c, h * 0.66, 15, 13, 7, 18)
    dome(R, c, h * 0.66, 11, 5.0, CARVED, 9.5)
    shell_r(R, c, h - 10, 14, 3.0, 9)
    swag(R, c - w * 0.27, h * 0.66, c + w * 0.27, h * 0.66, h * 0.20, 4.6)
    # vase and pine cone
    R.up(R.pen().poly([(c - 6, h * 0.40), (c + 6, h * 0.40), (c + 11, h * 0.26), (c + 7, h * 0.21), (c - 7, h * 0.21), (c - 11, h * 0.26)]), 4.0, 5.0, CARVED)
    R.up(R.pen().rect(c - 9, h * 0.195, c + 9, h * 0.225), 3.6, 1.6, CARVED)
    for sg in (-1, 1):
        acanthus(R, c + sg * 5, h * 0.21, -math.pi / 2 + sg * 0.8, 12, 7, 3.0, 3)
    dome(R, c, h * 0.105, 6.6, 6.0, CARVED, h * 0.095)
    for i in range(4):
        R.up(R.pen().rect(c - 6, h * (0.05 + 0.035 * i), c + 6, h * (0.05 + 0.035 * i) + 0.9).np() & (R.z > 3), -1.6, 0.5, solid=False)
    return R.bake(shadow=0.72, ao=0.75)


def relief(w, h):
    R = Relief(w, h, FIELD, seed=91, veins=0.3)
    f = R.pen().rect(0, 0, w, h)
    f.rect(2.6, 2.6, w - 2.6, h - 2.6, 0)
    R.up(f, 2.4, 1.6, CARVED)
    c = w / 2
    n = 4
    for k in range(n):
        y = 8 + k * (h - 16) / n
        dh = (h - 16) / n
        dome(R, c, y + 4, 3.6, 3.0)
        for sg in (-1, 1):
            acanthus(R, c, y + 9, math.pi / 2 - sg * 0.95, 9, 5.5, 2.4, 2)
            volute(R, c + sg * 4.6, y + dh * 0.72, 3.4, 0, 1.2, 1.9, 1.8, sg)
        acanthus(R, c, y + dh - 1, -math.pi / 2, 12, 6.5, 2.4, 3)
    return R.bake(shadow=0.72)


def railing(w, h):
    """Sea fence (refs/palace/04): white bars, scroll band above, ring band below, gilt tips."""
    R = Relief(w, h, IRON, solid=False, veins=0)
    n = 8
    cw = w / n
    for y, t in ((h * 0.16, 3.0), (h * 0.40, 2.6), (h * 0.80, 2.6), (h - 3.2, 3.2)):
        R.up(R.pen().rect(0, y, w, y + t), 2.0, 1.4, IRON)
    for i in range(n + 1):
        x = i * cw
        R.up(R.pen().rect(x - 1.7, h * 0.10, x + 1.7, h), 2.0, 1.4, IRON)
        R.up(R.pen().poly([(x - 2.6, h * 0.11), (x + 2.6, h * 0.11), (x, 0)]), 2.0, 1.4, GILT)
    for i in range(n):
        x = (i + 0.5) * cw
        ring(R, x, h * 0.295, cw * 0.27, 2.8, 1.8, IRON)
        ring(R, x, h * 0.885, cw * 0.24, 2.6, 1.8, IRON)
        R.up(R.pen().rect(x - 1.2, h * 0.42, x + 1.2, h * 0.80), 1.6, 1.0, IRON)
    return R.bake(amb=0.56, sun=0.52)


def seagate(w, h):
    """Leaves of the sea gates: round-headed, white bars, medallions with gilt rims (dark sea shows through)."""
    R = Relief(w, h, IRON, solid=False, veins=0)
    r = w / 2
    out = arched(R.pen(), r, w, 0, h).np()
    inn = arched(R.pen(), r, w - 7, 3.5, h - 6).np()
    R.up(out & ~inn, 2.6, 1.8, IRON)
    p = R.pen().rect(r - 2.4, 0, r + 2.4, h).rect(0, r, w, r + 3.4).rect(0, h * 0.68, w, h * 0.68 + 3.4)
    R.up(p.np() & out, 2.4, 1.6, IRON)
    q = R.pen()
    for i in range(1, 8):
        if i != 4:
            q.rect(i * w / 8 - 1.3, 0, i * w / 8 + 1.3, h)
    R.up(q.np() & out, 1.6, 1.0, IRON)
    R.up(R.pen().rect(5, h * 0.72, w - 5, h - 6), 1.0, 0.6, (222, 220, 208))
    for x in (w * 0.26, w * 0.74):
        for y, k in ((h * 0.53, 8.0), (h * 0.83, 6.8)):
            R.up(R.pen().ell(x, y, k + 1.6), 2.2, 1.2, GILT)
            rosette_r(R, x, y, k, 9, 2.2, rim=False)
    return R.bake(amb=0.56, sun=0.52)


def window_into(R, cx, w, ztop, zbot, kind):
    """Palace window carved into R (tile pixels): moulded surround, dark glass, white bars."""
    fr = max(2.2, w * 0.12)
    if kind == "ped":
        R.up(R.pen().rect(cx - w / 2 - fr, ztop - fr, cx + w / 2 + fr, zbot + fr), 1.8, 1.4, CARVED)
        R.up(R.pen().poly([(cx - w / 2 - fr * 2.2, ztop - fr * 1.4), (cx + w / 2 + fr * 2.2, ztop - fr * 1.4), (cx, ztop - fr * 4.2)]), 2.6, 1.6, CARVED)
        R.up(R.pen().rect(cx - w / 2 - fr * 2, ztop - fr * 1.6, cx + w / 2 + fr * 2, ztop - fr * 0.7), 2.4, 1.2, CARVED)
        p = R.pen().rect(cx - w / 2, ztop, cx + w / 2, zbot)
        glass(R, p)
        bars = R.pen().rect(cx - 0.9, ztop, cx + 0.9, zbot).rect(cx - w / 2, ztop + (zbot - ztop) * 0.3, cx + w / 2, ztop + (zbot - ztop) * 0.3 + 1.7)
        R.up(bars.np() & p.np(), 1.6, 0.8, IRON)
    else:
        R.up(arched(R.pen(), cx, w + 2 * fr, ztop - fr, zbot + fr * 0.6), 2.0, 1.4, CARVED)
        if kind == "arch":
            p = arched(R.pen(), cx, w, ztop, zbot)
            glass(R, p)
            y = ztop + w / 2
            bars = R.pen().rect(cx - 0.9, ztop, cx + 0.9, zbot).rect(cx - w / 2, y, cx + w / 2, y + 1.7)
            bars.rect(cx - w / 2, (y + zbot) / 2, cx + w / 2, (y + zbot) / 2 + 1.5)
            for k in (-1, 1):
                bars.line([(cx, y), (cx + k * w * 0.36, y - w * 0.36)], 1.4)
        else:
            r = w * 0.215
            p = arched(R.pen(), cx - w * 0.25, r * 2, ztop + w * 0.34, zbot)
            arched(p, cx + w * 0.25, r * 2, ztop + w * 0.34, zbot)
            p.ell(cx, ztop + w * 0.21, w * 0.125)
            glass(R, p)
            y = ztop + w * 0.34 + r
            bars = R.pen()
            for k in (-1, 1):
                x = cx + k * w * 0.25
                bars.rect(x - 0.8, ztop, x + 0.8, zbot).rect(x - r, y, x + r, y + 1.5).rect(x - r, (y + zbot) / 2, x + r, (y + zbot) / 2 + 1.5)
        R.up(bars.np() & p.np(), 1.6, 0.8, IRON)
        acanthus(R, cx, ztop + fr * 0.6, -math.pi / 2, fr * 2.8, fr * 2.2, 2.6, 2)
    R.up(R.pen().rect(cx - w / 2 - fr * 1.6, zbot + fr * 0.4, cx + w / 2 + fr * 1.6, zbot + fr * 1.7), 3.0, 1.4, CARVED)


WALL = (238, 231, 216)      # palace body: warm off-white plaster and marble


def wing(w, h):
    """One bay (4.4 m) of the palace wings from the ground to the cornice (13.5 m)."""
    R = Relief(w, h, WALL, seed=101, veins=0.18)
    m = h / 13.5
    Y = lambda z: h - (z + 0.3) * m
    courses(R, Y(7.0), h, 10)
    R.up(R.pen().rect(0, Y(1.1), w, h), 1.6, 1.0, (214, 212, 204))
    R.up(R.pen().rect(0, Y(7.35), w, Y(6.95)), 2.6, 1.6, CARVED)
    R.up(R.pen().rect(0, 0, w, 3), 1.6, 1.0, CARVED)
    window_into(R, w / 2, 23, Y(6.1), Y(1.7), "arch")
    window_into(R, w / 2, 22, Y(11.4), Y(8.2), "ped")
    for sg in (-1, 1):
        swag(R, w / 2 - 11, Y(12.7), w / 2 + 11, Y(12.7), 5, 2.2) if sg > 0 else None
    return R.bake(shadow=0.72)


def win_arch(w, h):
    R = Relief(w, h, WALL, solid=False, veins=0)
    window_into(R, w / 2, 26, 9, h - 10, "arch")
    return R.bake(shadow=0.72)


def win_twin(w, h):
    R = Relief(w, h, WALL, solid=False, veins=0)
    window_into(R, w / 2, 34, 9, h - 10, "twin")
    return R.bake(shadow=0.72)


def balusters(w, h):
    R = Relief(w, h, CARVED, solid=False, veins=0)
    n = 9
    for i in range(n):
        x = (i + 0.5) * w / n
        dome(R, x, h * 0.60, 3.3, 3.0, CARVED, h * 0.22)
        R.up(R.pen().rect(x - 1.6, 2, x + 1.6, h - 2), 2.4, 1.6, CARVED)
        R.up(R.pen().rect(x - 2.8, h * 0.80, x + 2.8, h), 2.4, 1.4, CARVED)
    R.up(R.pen().rect(0, 0, w, 3.4), 2.6, 1.6, CARVED)
    R.up(R.pen().rect(0, h - 3.4, w, h), 2.6, 1.6, CARVED)
    return R.bake()


def coffer(w, h):
    """Saltanat passage vault: white coffers with cartouches."""
    R = Relief(w, h, CARVED, veins=0)
    for i in range(3):
        cx, cy = (i + 0.5) * w / 3, h / 2
        cw = w / 3
        R.up(R.pen().rect(cx - cw / 2 + 2, 3, cx + cw / 2 - 2, h - 3), -2.6, 1.2, FIELD)
        f = R.pen().rect(cx - cw / 2 + 4, 5.5, cx + cw / 2 - 4, h - 5.5)
        f.rect(cx - cw / 2 + 5.4, 7, cx + cw / 2 - 5.4, h - 7, 0)
        R.up(f, 1.2, 0.8, CARVED)
        rosette_r(R, cx, cy, 6.0, 8, 2.2, rim=False)
        for sg in (-1, 1):
            acanthus(R, cx, cy + sg * 5, sg * math.pi / 2, 9, 6, 2.0, 2)
    return R.bake(shadow=0.7)


def coffer_r(w, h):
    """Hazine passage vault: oxblood ground, white rosettes and ribs."""
    R = Relief(w, h, RED, veins=0)
    for i in range(2):
        for j in range(2):
            cx, cy = (i + 0.5) * w / 2, (j + 0.5) * h / 2
            rosette_r(R, cx, cy, 6.4, 8, 2.0, rim=False)
    p = R.pen()
    for i in range(3):
        p.rect(i * w / 2 - 1.8, 0, i * w / 2 + 1.8, h)
    for j in range(3):
        p.rect(0, j * h / 2 - 1.8, w, j * h / 2 + 1.8)
    R.up(p, 2.4, 1.4, CARVED)
    return R.bake(shadow=0.7)


def flutes(w, h):
    """Column shaft: four flutes across, joints of the drums."""
    R = Relief(w, h, CARVED, veins=0.25)
    for i in range(4):
        x = (i + 0.5) * w / 4
        R.up(R.pen().rect(x - 2.7, 0, x + 2.7, h), -2.8, 2.6, (214, 211, 204))
    return R.bake(shadow=0.6, ao=0.75)


def capital(w, h):
    R = Relief(w, h, CARVED, solid=False, veins=0)
    c = w / 2
    R.up(R.pen().poly([(c - 13, 7), (c + 13, 7), (c + 10, h), (c - 10, h)]), 0.8, 1.0, FIELD)
    for i in range(4):
        x = c + (i - 1.5) * 6.6
        acanthus(R, x, h, -math.pi / 2, 17, 7.4, 3.0, 3)
    for i in range(3):
        x = c + (i - 1) * 8.4
        acanthus(R, x, h * 0.72, -math.pi / 2, 17, 8.4, 3.0, 3)
    for sg in (-1, 1):
        volute(R, c + sg * 15, 11.5, 4.6, math.pi / 2, 1.4, 2.6, 3.2, sg)
        R.up(R.pen().taper([(c + sg * 3, 21), (c + sg * 8, 11), (c + sg * 15, 7.4)], 2.0, 3.0), 2.8, 1.4, CARVED)
    dome(R, c, 8, 3.4, 3.4)
    R.up(R.pen().rect(0, 0, w, 5.4), 4.0, 2.0, CARVED)
    return R.bake(shadow=0.75, ao=0.75)


def urn(w, h):
    R = Relief(w, h, CARVED, solid=False, veins=0)
    c = w / 2
    prof = [(0.30, 1.0), (0.30, 0.93), (0.15, 0.87), (0.13, 0.80), (0.40, 0.64), (0.46, 0.52), (0.36, 0.44), (0.22, 0.38), (0.30, 0.34),
            (0.24, 0.28), (0.14, 0.22), (0.16, 0.12), (0.02, 0.0)]
    pts = [(c + r * w, y * h) for r, y in prof] + [(c - r * w, y * h) for r, y in reversed(prof)]
    R.up(R.pen().poly(pts), 5.0, 8.0, CARVED)
    for sg in (-1, 0, 1):
        acanthus(R, c + sg * 5, h * 0.78, -math.pi / 2 + sg * 0.35, 12, 6, 1.8, 2)
    for y in (0.53, 0.355, 0.94):
        R.up(R.pen().rect(1, y * h - 1.2, w - 1, y * h + 1.2).np() & R.a, 1.6, 1.0, CARVED)
    return R.bake()


def rosette(w, h):
    R = Relief(w, h, CARVED, solid=False, veins=0)
    rosette_r(R, w / 2, h / 2, w / 2 - 0.5, 14, 2.8)
    return R.bake(shadow=0.7)


def shell(w, h):
    R = Relief(w, h, (200, 202, 204), solid=False, veins=0)
    R.up(R.pen().ell(w / 2, h, w / 2, h), 0.5, 0.5, (196, 198, 202))
    shell_r(R, w / 2, h - 1, h - 1.5, 2.6, 11, col=(232, 230, 224))
    return R.bake(shadow=0.7)


def cartouche(w, h):
    """Keystone: shield in a leaf wreath under a palmette, drop below."""
    R = Relief(w, h, CARVED, solid=False, veins=0)
    c, cy = w / 2, h * 0.54
    R.up(R.pen().ell(c, cy, w * 0.36, h * 0.30), 1.0, 1.0, FIELD)
    for sg in (-1, 1):
        for a, ln, wd in ((-1.15, 17, 10), (-0.35, 16, 10), (0.55, 17, 10), (1.2, 16, 9)):
            t = a if sg > 0 else math.pi - a
            acanthus(R, c + math.cos(t) * 10, cy + math.sin(t) * 9, t, ln, wd, 3.0, 3)
        volute(R, c + sg * 13, h * 0.24, 5.4, math.pi / 2, 1.4, 3.0, 2.8, sg)
    shell_r(R, c, h * 0.27, 14, 3.0, 7)
    dome(R, c, cy, 12.5, 6.0, CARVED, 13.5)
    ring(R, c, cy, 11.5, 2.4, 1.6, CARVED, 12.5)
    acanthus(R, c, h * 0.80, math.pi / 2, h * 0.19, 9, 3.0, 3)
    return R.bake(shadow=0.72, ao=0.7)


def garland(w, h):
    R = Relief(w, h, CARVED, solid=False, seed=5, veins=0)
    swag(R, 9, 7, w - 9, 7, h - 15.5, 5.6)
    for sg in (-1, 1):
        x = w / 2 + sg * (w / 2 - 7.0)
        dome(R, x, 6.8, 4.2, 3.0)
        acanthus(R, x, 9, math.pi / 2, 11, 7, 2.6, 3)
    return R.bake(shadow=0.7)


def oval(w, h):
    """Gilt frame round a dark green oval."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    d.ellipse([0, 0, W - 1, H - 1], fill=GOLD_D)
    d.ellipse([3 * K, 3 * K, W - 3 * K, H - 3 * K], fill=GOLD)
    d.ellipse([7 * K, 7 * K, W - 7 * K, H - 7 * K], fill=GREEN)
    return im, d


def laurel(d, pts, n, ln):
    """A gilt laurel branch along pts, n leaf pairs."""
    d.line([(x * K, y * K) for x, y in pts], fill=GOLD_L, width=int(0.9 * K))
    for i in range(1, n + 1):
        k = min(len(pts) - 2, int(i * (len(pts) - 1) / n))
        (x, y), (x1, y1) = pts[k], pts[k + 1]
        a = math.atan2(y1 - y, x1 - x)
        for sg in (-1, 1):
            b = a + sg * 0.75
            u, v = (math.cos(b), math.sin(b)), (-math.sin(b), math.cos(b))
            m = ln * (1.0 - 0.35 * i / n)
            d.polygon([((x + u[0] * m * t + v[0] * m * o) * K, (y + u[1] * m * t + v[1] * m * o) * K)
                       for t, o in ((0, 0), (0.35, 0.17), (0.7, 0.13), (1, 0), (0.7, -0.13), (0.35, -0.17))], fill=GOLD_L)


def tugra(w, h):
    """The street-side oval of both gates (refs/hazine_kapisi/07, 11; refs/saltanat_kapisi/01, 07): the real tuğra of
    Abdülmecid I with the laurel spray at its right."""
    im, d = oval(w, h)
    W, H = w * K, h * K
    t = Image.open(TUGRA).convert("RGBA")
    # dark strokes on light ground -> alpha mask
    ink = Image.composite(Image.eval(t.convert("L"), lambda v: 255 - v), Image.new("L", t.size, 0), t.split()[3])
    ink = ink.crop(ink.point(lambda v: 255 if v > 60 else 0).getbbox())
    s = min(W * 0.66 / ink.width, H * 0.66 / ink.height)
    ink = ink.resize((int(ink.width * s), int(ink.height * s)), Image.LANCZOS).filter(ImageFilter.MaxFilter(3))
    ink = ink.point(lambda v: 255 if v > 90 else int(v * 2.5))
    im.paste(Image.new("RGBA", ink.size, GOLD_L), (int(W * 0.46 - ink.width / 2), (H - ink.height) // 2 + int(H * 0.03)), ink)
    laurel(d, bezier([(w * 0.80, h * 0.56), (w * 0.79, h * 0.42), (w * 0.73, h * 0.30), (w * 0.62, h * 0.22)]), 5, 6.5)
    return down(im, w, h)


def spray(w, h):
    """The gates' garden-side oval: no photo shows its wording, so it carries only the laurel spray that stands beside the
    tuğra on the street side (refs/hazine_kapisi/07), twice, tied at the foot."""
    im, d = oval(w, h)
    for sg in (-1, 1):
        laurel(d, bezier([(w / 2 + sg * 2, h * 0.76), (w / 2 + sg * 20, h * 0.72), (w / 2 + sg * 27, h * 0.48), (w / 2 + sg * 13, h * 0.24)]), 8, 8.0)
    d.ellipse([(w / 2 - 2.6) * K, (h * 0.76 - 2.2) * K, (w / 2 + 2.6) * K, (h * 0.76 + 2.2) * K], fill=GOLD_L)
    return down(im, w, h)


def gpanel(w, h):
    """Hazine, garden side (refs/hazine_kapisi/09): four cartouches of gilt lines on dark green. The photo is too far to
    read them, so they are broken strokes on purpose, not letters."""
    im, d = canvas(w, h, GREEN)
    d.rectangle([0, 0, w * K - 1, h * K - 1], outline=GOLD, width=int(1.6 * K))
    d.line([(w * K / 2, 0), (w * K / 2, h * K)], fill=GOLD, width=int(1.4 * K))
    d.line([(0, h * K / 2), (w * K, h * K / 2)], fill=GOLD, width=int(1.0 * K))
    d.ellipse([(w / 2 - 4) * K, (h / 2 - 4) * K, (w / 2 + 4) * K, (h / 2 + 4) * K], fill=GOLD)
    rng = random.Random(9)
    for col in range(2):
        for row in range(2):
            x, x1 = w / 2 * col + 7, w / 2 * (col + 1) - 7
            y = h / 4 + row * h / 2
            while x < x1 - 2:
                ln, bow, dy = rng.uniform(3.0, 6.5), rng.uniform(-1.9, 1.9), rng.uniform(-0.9, 0.9)
                pts = [((x + ln * t / 6) * K, (y + dy + bow * math.sin(math.pi * t / 6)) * K) for t in range(7)]
                d.line(pts, fill=(206, 164, 74, 255), width=int(rng.uniform(0.8, 1.4) * K), joint="curve")
                x += ln * rng.uniform(0.55, 0.9)
    return down(im, w, h)


def flag(w, h):
    im, d = canvas(w, h, (227, 10, 23, 255))
    W, H = w * K, h * K
    # proportions from the flag law: crescent outer circle 0.5 G, inner 0.4 G offset 0.0625 G, star 0.25 G
    G_ = H
    cx = W * 0.0 + 0.5 * G_
    d.ellipse([cx - 0.25 * G_, H / 2 - 0.25 * G_, cx + 0.25 * G_, H / 2 + 0.25 * G_], fill=(255, 255, 255, 255))
    ci = cx + 0.0625 * G_
    d.ellipse([ci - 0.2 * G_, H / 2 - 0.2 * G_, ci + 0.2 * G_, H / 2 + 0.2 * G_], fill=(227, 10, 23, 255))
    sx = ci + 0.2 * G_ + 0.0333 * G_ + 0.125 * G_
    pts = []
    for i in range(10):
        a = math.pi + i * math.pi / 5
        r = 0.125 * G_ if i % 2 == 0 else 0.125 * G_ * 0.382
        pts.append((sx + math.cos(a) * r, H / 2 + math.sin(a) * r))
    d.polygon(pts, fill=(255, 255, 255, 255))
    return down(im, w, h)


def inscription(w, h):
    """The real panel: gold celî lines in four cartouches on white marble (photo crop, see the module docstring)."""
    im = Image.open(INSCRIPTION).convert("RGB").resize((w * K, h * K), Image.LANCZOS)
    # white-balance on the marble (the photo's shade is cold), then lift the gilt so it reads at distance
    med = [median(ch) for ch in im.split()]
    tgt = (186, 186, 180)
    im = Image.merge("RGB", [ch.point(lambda v, k=t / max(1, m): min(255, int(v * k))) for ch, m, t in zip(im.split(), med, tgt)])
    r, g, b = im.split()
    warm = Image.merge("RGB", (r, g, b)).point(lambda v: v)
    mask = Image.new("L", im.size)
    mp, rp, bp = mask.load(), r.load(), b.load()
    for y in range(im.height):
        for x in range(im.width):
            mp[x, y] = max(0, min(255, (rp[x, y] - bp[x, y] - 22) * 5))
    gilt = ImageEnhance.Brightness(ImageEnhance.Color(warm).enhance(2.4)).enhance(1.25)
    out = Image.composite(gilt, im, mask.filter(ImageFilter.GaussianBlur(K * 0.5)))
    return down(out.convert("RGBA"), w, h)


def frond(w, h):
    """One palm frond seen from above, stem from the left: a rib with leaflets swept toward the tip."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    rnd = random.Random(3)
    c = H / 2
    n = 30
    for i in range(n):
        u = 0.05 + 0.93 * i / (n - 1)
        ln = H * 0.49 * min(1.0, 0.45 + 2.6 * u) * (1.0 - 0.80 * max(0.0, u - 0.45) / 0.55)
        for sg in (-1, 1):
            x = W * u + rnd.uniform(-0.4, 0.4) * K
            sw = ln * rnd.uniform(0.75, 1.05)
            tip = (min(W - K, x + sw), c + sg * ln * rnd.uniform(0.90, 1.0))
            q = rnd.uniform(-14, 16)
            col = (int(78 + q), int(128 + q), int(52 + q * 0.5), 255) if sg < 0 else (int(62 + q), int(110 + q), 46, 255)
            b = 1.55 * K
            d.polygon([(x - b, c), (x + b, c), ((x + tip[0]) / 2 + b * 0.9, (c + tip[1]) / 2), tip, ((x + tip[0]) / 2 - b * 0.9, (c + tip[1]) / 2)], fill=col)
    d.polygon([(0, c - 1.7 * K), (W * 0.97, c - 0.5 * K), (W * 0.97, c + 0.5 * K), (0, c + 1.7 * K)], fill=(146, 150, 78, 255))
    a = np.asarray(down(im, w, h)).copy()
    a[a[..., 3] < 8, :3] = (66, 112, 46)             # the cut-out keeps the leaf colour under it
    return Image.fromarray(a, "RGBA")


def setts(w, h):
    """Granite setts in offset rows."""
    R = Relief(w, h, (150, 149, 146), seed=77, veins=0)
    rnd = random.Random(8)
    rows, n = 6, 5
    p = R.pen()
    for i in range(rows):
        y0, y1 = h * i / rows, h * (i + 1) / rows
        for k in range(n + 1):
            x0 = (k - (i % 2) * 0.5) * w / n
            v = rnd.randint(-15, 15)
            if x0 + w / n > 0 and x0 < w:
                R.paint(R.pen().rect(max(0, x0), y0, min(w, x0 + w / n), y1), (158 + v, 156 + v, 151 + v), 0.9)
            if 0 < x0 < w:
                p.rect(x0 - 0.5, y0, x0 + 0.5, y1)
        p.rect(0, y0 - 0.5, w, y0 + 0.5)
    R.up(p, -1.2, 0.5, (112, 110, 106))
    return R.bake(soft=0.3)


def aframe(lines, arrow):
    def draw(w, h):
        im, d = canvas(w, h, (252, 250, 244, 255))
        W, H = w * K, h * K
        d.rectangle([0, 0, W - 1, H - 1], outline=(40, 40, 44, 255), width=int(1.8 * K))
        y = H * 0.1
        k = w / 72
        for txt, sz, col in lines:
            sz *= k
            f = ImageFont.truetype(FONT_SANS, int(sz * K))
            d.text((W / 2, y), txt, font=f, fill=col, anchor="mt")
            y += sz * K * 1.25
        if arrow:
            d.rectangle([W * 0.12, H * 0.72, W * 0.88, H * 0.9], fill=(200, 30, 30, 255))
            f = ImageFont.truetype(FONT_SANS, int(7 * K * w / 72))
            d.text((W * 0.42, H * 0.81), "150 MT", font=f, fill=(255, 255, 255, 255), anchor="mm")
            d.polygon([(W * 0.72, H * 0.75), (W * 0.84, H * 0.81), (W * 0.72, H * 0.87)], fill=(255, 255, 255, 255))
        return down(im, w, h)
    return draw


def main():
    fns = {k: globals()[k] for k in RECTS if k not in ("sign150", "signno")}
    fns["sign150"] = aframe([("DOLMABAHÇE", 8.5, (20, 30, 90, 255)), ("SARAYI", 8.5, (20, 30, 90, 255)),
                             ("DOLMABAHÇE", 7, (60, 60, 64, 255)), ("PALACE", 7, (60, 60, 64, 255))], True)
    fns["signno"] = aframe([("GEÇMEK", 9, (30, 30, 34, 255)), ("YASAKTIR", 9, (30, 30, 34, 255)),
                            ("NO", 9, (30, 30, 34, 255)), ("ENTRANCE", 8, (30, 30, 34, 255))], False)
    S, B = atlas_rects.SLOT_PX, atlas_rects.PAD
    out = np.zeros((S, S, 4), np.uint8)
    for k, (x, y, w, h) in RECTS.items():
        a = np.asarray(fns[k](w, h).convert("RGBA"))
        # repeat the border pixels into the gutter: filtering and mip levels never pull in a neighbour
        out[y - B:y + h + B, x - B:x + w + B] = np.pad(a, ((B, B), (B, B), (0, 0)), mode="edge")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    Image.fromarray(out, "RGBA").save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
