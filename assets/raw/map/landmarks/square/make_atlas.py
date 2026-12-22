# Draws the square group's atlas slot (lm_lib.SLOTS["square"] = [11]): atlas/slot11.png, 512 x 512 RGBA, painted.
#   python -I assets/raw/map/landmarks/square/make_atlas.py
# Seamless tiles that the vertex colour tints (ashlar, pantiles, lead sheets, foliage, granite, star çini), the
# iskele's çini, portal lattice, name band, calligraphy frieze and timber glazing, the eagle's tube end, planting
# tufts, the Barbaros inscription, railings, the vapur's livery, flags. The crossed-anchor mark comes from the
# official Şehir Hatları logo and the İBB emblem from the İBB logo (kabatas/refs/kabatas_iskele/logos, see SOURCES
# there); no other photo pixels.
# Writes atlas/slot11.png and atlas/rects.json (pixel rects (x, y, w, h) inside the slot, y from the slot top, which
# the build maps to UVs). Everything is drawn at 4x and packed with a bled margin.
import json
import math
import os
import random
import unicodedata

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "atlas")
S = 512
K = 4   # supersampling
PAD = 3
FONT_DIR = "C:/Windows/Fonts/"

LM = os.path.dirname(HERE)
WHITE = (238, 238, 232)
COBALT = (28, 58, 146)
TURQ = (44, 168, 186)
NAVY = (26, 34, 62)
MAROON = (96, 38, 32)
RED = (227, 10, 23)

ITEMS = []   # (name, image, wrap)


def font(name, size):
    return ImageFont.truetype(FONT_DIR + name, size)


# ---------------------------------------------------------------- minimal Arabic shaping (presentation forms)
RIGHT_ONLY = set("اأإآدذرزوةؤ")
NON_JOIN = set("ء ")
NAMES = {"ا": "ALEF", "أ": "ALEF WITH HAMZA ABOVE", "إ": "ALEF WITH HAMZA BELOW", "آ": "ALEF WITH MADDA ABOVE",
         "ب": "BEH", "ت": "TEH", "ث": "THEH", "ج": "JEEM", "ح": "HAH", "خ": "KHAH", "د": "DAL", "ذ": "THAL",
         "ر": "REH", "ز": "ZAIN", "س": "SEEN", "ش": "SHEEN", "ص": "SAD", "ض": "DAD", "ط": "TAH", "ظ": "ZAH",
         "ع": "AIN", "غ": "GHAIN", "ف": "FEH", "ق": "QAF", "ك": "KAF", "ل": "LAM", "م": "MEEM", "ن": "NOON",
         "ه": "HEH", "و": "WAW", "ي": "YEH", "ى": "ALEF MAKSURA", "ة": "TEH MARBUTA", "ء": "HAMZA",
         "ؤ": "WAW WITH HAMZA ABOVE"}


def form(ch, f):
    try:
        return unicodedata.lookup(f"ARABIC LETTER {NAMES[ch]} {f} FORM")
    except KeyError:
        return unicodedata.lookup(f"ARABIC LETTER {NAMES[ch]} ISOLATED FORM") if f != "ISOLATED" else ch


def shape(text):
    """Logical-order Arabic -> visual-order presentation forms (enough for short naskh inscriptions)."""
    text = text.replace("لا", "\ufefb")
    out = []
    chars = list(text)
    for i, c in enumerate(chars):
        if c == " ":
            out.append(" ")
            continue
        prev = chars[i - 1] if i > 0 else " "
        nxt = chars[i + 1] if i + 1 < len(chars) else " "
        joins_prev = prev not in NON_JOIN and prev not in RIGHT_ONLY and prev != "\ufefb" and prev in NAMES
        if c == "\ufefb":
            out.append("\ufefc" if joins_prev else "\ufefb")
            continue
        joins_next = c not in RIGHT_ONLY and c not in NON_JOIN and (nxt in NAMES or nxt == "\ufefb")
        if joins_prev and joins_next:
            out.append(form(c, "MEDIAL"))
        elif joins_prev:
            out.append(form(c, "FINAL"))
        elif joins_next:
            out.append(form(c, "INITIAL"))
        else:
            out.append(form(c, "ISOLATED"))
    return "".join(out[::-1])


def calligraphy(d, box, text, col, size, shadow=None):
    x0, y0, x1, y1 = box
    t = shape(text)
    f = font("timesbd.ttf", size)
    bb = d.textbbox((0, 0), t, font=f)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    k = min(1.0, (x1 - x0) / max(1, w))
    if k < 1.0:
        f = font("timesbd.ttf", max(8, int(size * k)))
        bb = d.textbbox((0, 0), t, font=f)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
    x = (x0 + x1 - w) / 2 - bb[0]
    y = (y0 + y1 - h) / 2 - bb[1]
    if shadow:
        d.text((x + 1, y + 1), t, font=f, fill=shadow)
    d.text((x, y), t, font=f, fill=col)


def soft(im, r=0.6):
    return im.filter(ImageFilter.GaussianBlur(r))


def vgrad(w, h, top, bot):
    t = np.linspace(0, 1, h)[:, None, None]
    a = np.array(top, float) * (1 - t) + np.array(bot, float) * t
    a = np.repeat(a, w, axis=1)
    return Image.fromarray(np.dstack([a, np.full((h, w), 255.0)]).astype("uint8"), "RGBA")


def put(name, im, wrap=False):
    """Queue a finished image (final pixels). wrap: a seamless tile, its margin repeats from the far side."""
    ITEMS.append((name, im.convert("RGBA"), wrap))


def down(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def pack():
    """Skyline packing; the best of 400 seeded shuffles of "wide bands, then tall images first" wins. Every image gets a
    PAD px bled margin so mip-maps never pull in a neighbour."""
    size = lambda e: (e[1].size[0] + 2 * PAD, e[1].size[1] + 2 * PAD)
    r = random.Random(1)
    best = None
    for k in range(400):
        order = sorted(ITEMS, key=lambda e: (e[1].size[0] < 300, -e[1].size[1] * (1 + (r.random() - 0.5) * 0.9 * (k > 0)), e[0]))
        top = np.zeros(S, dtype=int)    # used height per column
        spots = []
        for e in order:
            w, h = size(e)
            y0, x0 = min((int(top[x:x + w].max()), x) for x in range(0, S - w + 1, 2))
            top[x0:x0 + w] = y0 + h
            spots.append((e, x0, y0))
        if best is None or top.max() < best[0]:
            best = (int(top.max()), spots)
        if best[0] <= S:
            break
    assert best[0] <= S, f"atlas slot full: {best[0]} rows"
    img = np.zeros((S, S, 4), dtype=np.uint8)
    rects = {}
    for (name, im, wrap), x0, y0 in best[1]:
        w, h = im.size[0] + 2 * PAD, im.size[1] + 2 * PAD
        img[y0:y0 + h, x0:x0 + w] = np.pad(np.array(im), ((PAD, PAD), (PAD, PAD), (0, 0)), mode="wrap" if wrap else "edge")
        rects[name] = (x0 + PAD, y0 + PAD, im.size[0], im.size[1])
    print("atlas slot11 rows used", best[0])
    return Image.fromarray(img, "RGBA"), rects


# ---------------------------------------------------------------- carved stone: height map -> painted light
def noise(h, w, cell, seed, wrap=True):
    r = np.random.default_rng(seed)
    gh, gw = max(2, h // cell), max(2, w // cell)
    g = r.random((gh, gw))
    if wrap:
        g = np.pad(g, ((0, 1), (0, 1)), mode="wrap")
    else:
        g = np.pad(g, ((0, 1), (0, 1)), mode="edge")
    yy, xx = np.linspace(0, gh, h, endpoint=False), np.linspace(0, gw, w, endpoint=False)
    y0, x0 = yy.astype(int), xx.astype(int)
    fy, fx = (yy - y0)[:, None], (xx - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a = g[y0][:, x0] * (1 - fx) + g[y0][:, x0 + 1] * fx
    b = g[y0 + 1][:, x0] * (1 - fx) + g[y0 + 1][:, x0 + 1] * fx
    return a * (1 - fy) + b * fy


def carve(hm, col, k=1.0, wrap=False, ao=0.35):
    """Paints a height map (float, 1 = 1 unit proud) as carved stone lit from the upper left, with soft occlusion."""
    im = Image.fromarray(np.clip(hm * 120 + 60, 0, 255).astype("uint8"))
    s = np.array(im.filter(ImageFilter.GaussianBlur(1.6)), float) / 120
    if wrap:
        gx = (np.roll(s, -1, 1) - np.roll(s, 1, 1))
        gy = (np.roll(s, -1, 0) - np.roll(s, 1, 0))
    else:
        gy, gx = np.gradient(s)
        gx, gy = gx * 2, gy * 2
    light = (gx + gy * 1.25)
    wide = np.array(im.filter(ImageFilter.GaussianBlur(9)), float) / 120
    occ = np.clip(wide - s, 0, 1)
    v = 1.0 + np.clip(light * 2.6 * k, -0.42, 0.22) - occ * ao
    c = np.array(col, float)[None, None, :] * v[:, :, None]
    warm = np.clip(-light * 2.2, 0, 0.3)[:, :, None]      # shaded sides go a little warmer
    c = c * (1 - warm * np.array([0.0, 0.10, 0.22])[None, None, :])
    return np.clip(c, 0, 255)


def rgba(c, a=None):
    h, w = c.shape[:2]
    return Image.fromarray(np.dstack([c, np.full((h, w), 255.0) if a is None else a]).astype("uint8"), "RGBA")


def hmap(w, h):
    im = Image.new("L", (w, h), 0)
    return im, ImageDraw.Draw(im)


# ---------------------------------------------------------------- seamless tiles
def ashlar():
    """3.6 m of coursed limestone, eight courses; light and warm so a vertex colour can make it cream or grey."""
    n = 112
    N = n * K
    rows = 8
    rh = N // rows
    r = np.random.default_rng(7)
    c = np.zeros((N, N, 3))
    hm = np.ones((N, N))
    base = np.array([244, 234, 212], float)
    for j in range(rows):
        off = int(r.integers(0, N))
        x = 0
        cuts = []
        while x < N - 26 * K // 2:
            w = int(r.integers(15, 30) * K)
            if N - (x + w) < 12 * K:
                w = N - x
            cuts.append((x, w))
            x += w
        if x < N:
            cuts[-1] = (cuts[-1][0], N - cuts[-1][0])
        for x, w in cuts:
            v = 1.0 + r.normal(0, 0.035)
            t = r.normal(0, 1)
            col = base * v * np.array([1 + 0.006 * t, 1.0, 1 - 0.014 * t])
            if r.random() < 0.22:      # a weathered, greyer block here and there
                col *= np.array([0.915, 0.91, 0.90])
            xs = (np.arange(x, x + w) + off) % N
            c[j * rh:(j + 1) * rh][:, xs] = col
            hm[j * rh:(j + 1) * rh, (x + off) % N] = 0
            hm[j * rh:(j + 1) * rh, (x + off + 1) % N] = 0
        hm[j * rh:j * rh + 3] = 0
    sh = carve(hm, (255, 255, 255), 0.6, wrap=True, ao=0.2) / 255
    grain = 0.955 + 0.06 * noise(N, N, 34, 3) + 0.03 * noise(N, N, 10, 4)
    c = c * np.clip(sh, 0.86, 1.03) * grain[:, :, None]
    mort = (hm < 0.5)[:, :, None]
    c = np.where(mort, c * np.array([0.93, 0.91, 0.88]), c)
    put("ashlar", down(rgba(np.clip(c, 0, 255)), n, n), True)


def lead():
    """2 x 2 lead sheets with standing seams and staggered welts."""
    n = 64
    N = n * K
    base = np.array([182, 192, 202], float)
    g = 0.93 + 0.12 * noise(N, N, 60, 11) + 0.04 * noise(N, N, 14, 12)
    c = base[None, None, :] * g[:, :, None]
    half = N // 2
    for i in range(2):
        for j in range(2):
            y = (j * half + (half // 2 if i else 0)) % N
            v = 1.0 + (0.045 if (i + j) % 2 else -0.045)
            ys = np.arange(y, y + half) % N
            c[ys, i * half:(i + 1) * half] *= v
            for d, f in ((0, 0.62), (1, 0.62), (2, 0.66), (3, 0.72), (4, 1.12), (5, 1.10)):
                c[(y + d) % N, i * half:(i + 1) * half] *= f
        for d, f in ((-5, 1.08), (-4, 1.16), (-3, 1.2), (-2, 1.2), (-1, 1.12), (0, 0.7), (1, 0.58), (2, 0.58), (3, 0.62), (4, 0.72), (5, 0.86)):
            c[:, (i * half + d) % N] *= f
    put("lead", down(rgba(np.clip(c, 0, 255)), n, n), True)


# ---------------------------------------------------------------- the eagle and its bed
def tube_end():
    """Open end of a stainless tube seen along its bore: a bright cut rim, the dark upper wall, light on the lower lip."""
    n = 56
    N = n * K
    yy, xx = np.mgrid[0:N, 0:N] / N * 2 - 1
    r = np.hypot(xx, yy)
    c = np.zeros((N, N, 3))
    c[:] = (236, 238, 240)
    bore = r < 0.80
    lit = np.clip((yy + 0.15) / 0.95, 0, 1) ** 1.6              # daylight falls on the lower inner wall
    side = 0.75 + 0.25 * np.cos(np.arctan2(xx, yy) * 2.0)
    v = 26 + 170 * lit * side * np.clip((r - 0.12) / 0.55, 0, 1)
    for k, t in enumerate((0.97, 1.0, 1.06)):
        c[:, :, k] = np.where(bore, v * t, c[:, :, k])
    rim = np.clip((r - 0.80) / 0.06, 0, 1)
    edge = 0.80 + 0.20 * np.clip(-yy * 0.9 + 0.4, 0, 1)
    c = c * np.where(bore, 1.0, 0.72 + 0.28 * rim * edge)[:, :, None]
    put("tube", down(rgba(np.clip(c, 0, 255)), n, n))


def leaves():
    """Seamless clipped foliage, near white so that a vertex colour makes it heather, lavender or nandina."""
    n = 64
    N = n * K
    r = np.random.default_rng(31)
    im = Image.new("RGB", (N, N), (92, 96, 88))
    d = ImageDraw.Draw(im)
    for k in range(900):
        x, y = r.integers(0, N, 2)
        a = r.random() * math.pi
        t = k / 900
        L, w = r.uniform(3.2, 6.0) * K, r.uniform(0.9, 1.7) * K
        v = int(110 + 130 * t * r.uniform(0.75, 1.05))
        col = (v, min(255, int(v * r.uniform(0.97, 1.04))), int(v * r.uniform(0.80, 0.95)))
        dx, dy = math.cos(a), math.sin(a)
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                X, Y = x + ox, y + oy
                if -L < X < N + L and -L < Y < N + L:
                    d.polygon([(X - dx * L / 2, Y - dy * L / 2), (X - dy * w / 2, Y + dx * w / 2), (X + dx * L / 2, Y + dy * L / 2),
                               (X + dy * w / 2, Y - dx * w / 2)], fill=col)
    put("leaves", down(im.convert("RGBA"), n, n), True)


def tuft(name, kind, seed):
    """Cut-out clump: grass blades / heather spikes / nandina sprays, near white, darker at the foot."""
    w, h = 72, 48
    W, H = w * K, h * K
    r = np.random.default_rng(seed)
    im = Image.new("RGBA", (W, H), (150, 150, 140, 0))
    d = ImageDraw.Draw(im)
    cnt = {"blade": 70, "heather": 42, "spray": 44}[kind]
    for k in range(cnt):
        t = k / cnt
        x0 = W * (0.5 + (r.random() - 0.5) * 0.62)
        lean = (x0 / W - 0.5) * 1.3 + r.normal(0, 0.16)
        L = H * r.uniform(0.55, 0.96) * (1 - 0.45 * abs(x0 / W - 0.5) * 2)
        x1, y1 = x0 + lean * L * 0.8, H - L
        x1 = min(W - 3 * K, max(3 * K, x1))
        v = int(135 + 115 * t)
        steps = 7
        for i in range(steps):
            a, b = i / steps, (i + 1) / steps
            q = lambda s: (x0 + (x1 - x0) * s ** 1.4, H - L * s)
            f = 0.45 + 0.55 * b
            col = (int(v * f), int(v * f), int(v * f * 0.92), 255)
            wd = (2.4 if kind == "blade" else 1.7) * K * (1.05 - 0.75 * b)
            d.line([q(a), q(b)], fill=col, width=max(2, int(wd)))
            if kind == "heather" and b > 0.35:
                px, py = q(b)
                rr = 2.1 * K * (1.25 - 0.6 * b)
                d.ellipse([px - rr, py - rr * 1.2, px + rr, py + rr * 1.2], fill=col)
            if kind == "spray" and b > 0.3:
                px, py = q(b)
                for s in (-1, 1):
                    ln = 5.2 * K * r.uniform(0.7, 1.1)
                    ang = -0.9 + r.normal(0, 0.3)
                    qx, qy = px + s * ln * math.cos(ang), py + ln * math.sin(ang) * 0.6
                    d.polygon([(px, py), ((px + qx) / 2, (py + qy) / 2 - 1.6 * K), (qx, qy), ((px + qx) / 2, (py + qy) / 2 + 1.6 * K)], fill=col)
    a = np.array(im, float)
    vis = a[:, :, 3] > 0
    a[~vis, :3] = a[vis, :3].mean(axis=0)
    put(name, down(Image.fromarray(a.astype("uint8"), "RGBA"), w, h))


def granite():
    """Seamless speckled granite (boulder, polished kerb)."""
    n = 64
    N = n * K
    g = 0.80 + 0.20 * noise(N, N, 60, 41) + 0.10 * (noise(N, N, 20, 42) - 0.5)
    r = np.random.default_rng(43)
    sp = r.random((n * 2, n * 2))
    sp = np.kron(sp, np.ones((K // 2, K // 2)))
    f = np.where(sp > 0.93, 0.62, np.where(sp < 0.10, 1.10, 1.0))
    c = np.array([236, 230, 218], float)[None, None, :] * (g * f)[:, :, None]
    put("granite", down(rgba(np.clip(c, 0, 255)), n, n), True)


# ---------------------------------------------------------------- iskele
def pantiles():
    """Seamless clay pantiles: 4 rolls x 4 courses, warm with a few pale and dark tiles."""
    n = 64
    N = n * K
    r = np.random.default_rng(51)
    c = np.zeros((N, N, 3))
    cell = N // 4
    for j in range(4):
        for i in range(4):
            t = r.normal(0, 1)
            col = np.array([214, 108, 66], float) * (1 + 0.07 * t) * np.array([1, 1 + 0.03 * r.normal(), 1 + 0.05 * r.normal()])
            u = np.linspace(0, 1, cell, endpoint=False)
            roll = 0.58 + 0.50 * np.sin(np.pi * np.clip(u / 0.72, 0, 1)) ** 0.8          # the barrel
            roll = np.where(u > 0.72, 0.50 + 0.10 * np.sin(np.pi * (u - 0.72) / 0.28), roll)  # the pan
            lap = np.ones(cell)
            lap[-3 * K // 2:] = 0.52
            lap[:2 * K] = 1.10
            c[j * cell:(j + 1) * cell, i * cell:(i + 1) * cell] = col[None, None, :] * (lap[:, None] * roll[None, :])[:, :, None]
    c *= (0.90 + 0.16 * noise(N, N, 60, 52))[:, :, None]
    put("tiles", down(rgba(np.clip(c, 0, 255)), n, n), True)


def star8(cx, cy, R, r, rot=0.0, n=8):
    return [(cx + (R if k % 2 == 0 else r) * math.cos(rot + k * math.pi / n), cy + (R if k % 2 == 0 else r) * math.sin(rot + k * math.pi / n)) for k in range(2 * n)]


def cini_star():
    """Seamless star-and-cross çini: white and cobalt eight-point stars on turquoise."""
    n = 64
    N = n * K
    im = Image.new("RGB", (N, N), TURQ)
    d = ImageDraw.Draw(im)
    c = N // 2
    for i in range(-1, 3):
        for j in range(-1, 3):
            x, y = i * c, j * c
            odd = (i + j) % 2
            d.polygon(star8(x, y, c * 0.53, c * 0.40), fill=WHITE)
            d.polygon(star8(x, y, c * 0.44, c * 0.33), fill=COBALT if odd else (226, 232, 234))
            d.polygon(star8(x, y, c * 0.30, c * 0.17), fill=WHITE if odd else COBALT)
            d.ellipse([x - c * 0.09, y - c * 0.09, x + c * 0.09, y + c * 0.09], fill=(190, 60, 48) if odd else TURQ)
            X, Y = x + c // 2, y + c // 2
            d.ellipse([X - c * 0.10, Y - c * 0.10, X + c * 0.10, Y + c * 0.10], fill=WHITE)
    a = np.array(im, float) * (0.93 + 0.10 * noise(N, N, 60, 61))[:, :, None]
    put("cini", down(rgba(np.clip(a, 0, 255)), n, n), True)


def scroll(d, cx, cy, s, col, w, flip=1):
    """A rumi tendril: a spiral with leaves."""
    pts = []
    for k in range(40):
        t = k / 39 * 2.2 * math.pi
        rr = s * (1 - k / 46)
        pts.append((cx + flip * rr * math.cos(t), cy + rr * math.sin(t)))
    d.line(pts, fill=col, width=w, joint="curve")
    for k in range(3, 38, 6):
        x, y = pts[k]
        d.ellipse([x - w * 1.6, y - w * 1.1, x + w * 1.6, y + w * 1.1], fill=col)


def arabesque(name, w, h, arch=False):
    """Cobalt panel with white and turquoise rumi scrolls; arch = pointed tympanum (transparent outside)."""
    W, H = w * K, h * K
    im = Image.new("RGB", (W, H), COBALT)
    d = ImageDraw.Draw(im)
    for sx in (-1, 1):
        for j, (fy, s) in enumerate(((0.70, 0.22), (0.36, 0.17))):
            if arch and j == 1:
                fy, s = 0.42, 0.12
            fx = 0.5 + sx * (0.24 if not (arch and j) else 0.15)
            scroll(d, W * fx, H * fy, s * W, WHITE, int(1.5 * K), sx)
            scroll(d, W * fx, H * fy, s * W * 0.55, TURQ, int(1.2 * K), -sx)
    d.polygon(star8(W / 2, H * 0.55, W * 0.13, W * 0.09), fill=WHITE)
    d.polygon(star8(W / 2, H * 0.55, W * 0.09, W * 0.05), fill=(196, 62, 50))
    d.line([(W / 2, H * 0.68), (W / 2, H)], fill=WHITE, width=int(1.6 * K))
    d.line([(W / 2, H * 0.42), (W / 2, H * 0.12)], fill=WHITE, width=int(1.4 * K))
    alpha = np.full((H, W), 255.0)
    if arch:
        pts = pointed(W, H, 0)
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon(pts, fill=255)
        alpha = np.array(m, float)
        for ins, col in ((0, WHITE), (2.2 * K, TURQ), (4.6 * K, WHITE)):
            q = pointed(W, H, ins + 1.0 * K)
            d.line(q + [q[0]], fill=col, width=int(2.4 * K))
    else:
        for ins, col in ((1.2 * K, WHITE), (3.6 * K, TURQ), (5.8 * K, WHITE)):
            d.rectangle([ins, ins, W - ins, H - ins], outline=col, width=int(1.8 * K) if col == WHITE else int(2.6 * K))
    a = np.array(im, float) * (0.94 + 0.09 * noise(H, W, 40, 62, False))[:, :, None]
    put(name, down(rgba(np.clip(a, 0, 255), alpha), w, h))


def pointed(W, H, ins, spring=0.0):
    """Closed pointed-arch outline filling W x H (springing at spring * H above the foot), inset by ins."""
    r = W / 2 - ins
    base = H - ins
    zs = H * spring
    hgt = H - zs - ins * 1.3
    R = (r * r + hgt * hgt) / (2 * r)
    th = math.asin(min(1.0, hgt / R))
    half = [(r - R + R * math.cos(th * i / 14), R * math.sin(th * i / 14)) for i in range(15)]
    cx = W / 2
    pts = [(cx - r, base), (cx + r, base)] + [(cx + x, H - zs - y) for x, y in half] + [(cx - x, H - zs - y) for x, y in half[-2::-1]]
    return pts


def star_grid(d, W, H, step, col, wd):
    """The iskele's white iron grille: a net of eight-point stars and crosses."""
    for i in range(-1, int(W / step) + 2):
        for j in range(-1, int(H / step) + 2):
            x, y = i * step + W / 2 % step, H - j * step
            p = star8(x, y, step * 0.52, step * 0.39)
            d.line(p + [p[0], p[1]], fill=col, width=wd, joint="curve")
            q = star8(x, y, step * 0.24, step * 0.17)
            d.line(q + [q[0], q[1]], fill=col, width=max(1, int(wd * 0.8)))
            for k in range(0, 16, 4):
                d.line([p[k], q[k]], fill=col, width=max(1, int(wd * 0.8)))


def dark_glass(W, H, lo=(20, 28, 42), hi=(74, 98, 118)):
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    t = np.clip(1.05 - y * 1.2 + 0.25 * x, 0, 1) ** 1.6
    band = 0.12 * (np.abs(((x * 1.1 + y * 0.6) % 0.62) - 0.2) < 0.05)
    t = np.clip(t * 0.8 + band, 0, 1)[:, :, None]
    return np.array(lo, float) * (1 - t) + np.array(hi, float) * t


def grille(name, w, h, spring, step, wd):
    """Pointed window behind the white star grille (transparent outside its outline)."""
    W, H = w * K, h * K
    im = Image.fromarray(np.clip(dark_glass(W, H), 0, 255).astype("uint8"))
    d = ImageDraw.Draw(im)
    star_grid(d, W, H, step * K, (40, 46, 56), int(wd * K * 1.7))     # the bars' shadow on the glass
    star_grid(d, W, H - int(0.7 * K), step * K, (226, 224, 214), int(wd * K))
    q = pointed(W, H, 1.6 * K, spring)
    d.line(q + [q[0]], fill=(214, 210, 198), width=int(3.4 * K))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(pointed(W, H, 0, spring), fill=255)
    put(name, down(rgba(np.array(im, float), np.array(m, float)), w, h))


def portal():
    """The great portal arch: star lattice before dark maroon glazing, a round keel arch (transparent outside)."""
    w, h = 176, 84
    W, H = w * K, h * K
    c = dark_glass(W, H, (30, 20, 22), (96, 84, 86))
    im = Image.fromarray(np.clip(c, 0, 255).astype("uint8"))
    d = ImageDraw.Draw(im)
    for k in range(1, 8):
        d.line([(W * k / 8, 0), (W * k / 8, H)], fill=(84, 34, 30), width=int(2.6 * K))
    for k in range(1, 4):
        d.line([(0, H * k / 4), (W, H * k / 4)], fill=(84, 34, 30), width=int(2.2 * K))
    star_grid(d, W, H, 13.2 * K, (34, 26, 28), int(2.7 * K))
    star_grid(d, W, H - int(0.8 * K), 13.2 * K, (232, 228, 216), int(1.6 * K))
    q = keel(W, H, 1.8 * K)
    d.line(q + [q[0]], fill=(222, 216, 202), width=int(4 * K))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(keel(W, H, 0), fill=255)
    put("portal", down(rgba(np.array(im, float), np.array(m, float)), w, h))


def keel(W, H, ins):
    """Round-shouldered arch with a slight point; the build cuts its stone with the same curve (sq_iskele.keel_pts)."""
    r, hh = W / 2 - ins, H - 2 * ins
    pts = []
    for k in range(25):
        t = math.pi * k / 24
        x = math.cos(t)
        y = math.sin(t) ** 0.92 * 0.93 + 0.07 * max(0.0, 1 - abs(x) / 0.42) ** 1.3
        pts.append((W / 2 + r * x, H - ins - hh * y))
    return pts


def anchors(px, col=None):
    """The Şehir Hatları crossed anchors with the crescent and star, cut from the official logo (red on alpha)."""
    im = Image.open(os.path.join(LM, "kabatas", "refs", "kabatas_iskele", "logos", "sehir_hatlari_logo_orig.png")).convert("RGBA")
    a = np.array(im, float)[40:206, 96:236]
    red = np.clip((a[:, :, 0] - a[:, :, 1]) / 190.0, 0, 1) * (a[:, :, 2] < 200) * (a[:, :, 1] < 200)
    out = np.zeros(a.shape)
    out[:, :, :3] = np.array(col or (214, 28, 48))
    out[:, :, 3] = red * 255
    ys, xs = np.where(red > 0.5)
    q = Image.fromarray(out.astype("uint8"), "RGBA").crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    k = px / q.height
    return q.resize((max(1, int(q.width * k)), int(px)), Image.LANCZOS)


def text_c(d, cx, cy, t, f, col, spacing=0):
    if spacing:
        ws = [d.textlength(ch, font=f) for ch in t]
        tot = sum(ws) + spacing * (len(t) - 1)
        bb = d.textbbox((0, 0), "ŞI", font=f)
        x = cx - tot / 2
        for ch, w in zip(t, ws):
            d.text((x, cy - (bb[1] + bb[3]) / 2), ch, font=f, fill=col)
            x += w + spacing
        return
    bb = d.textbbox((0, 0), t, font=f)
    d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), t, font=f, fill=col)


def sign():
    """Name band over the doors: white tiles with a blue border, navy serif letters, the red anchors at both ends."""
    w, h = 288, 34
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), (240, 240, 232, 255))
    d = ImageDraw.Draw(im)
    for k in range(1, 12):
        d.line([(W * k / 12, 0), (W * k / 12, H)], fill=(222, 222, 214, 255), width=K // 2)
    d.rectangle([0, 0, W - 1, H - 1], outline=(46, 74, 150, 255), width=int(2.2 * K))
    d.rectangle([3 * K, 3 * K, W - 3 * K, H - 3 * K], outline=(120, 150, 200, 255), width=int(0.8 * K))
    text_c(d, W / 2, H / 2 + K * 0.6, "BEŞİKTAŞ  İSKELESİ", font("timesbd.ttf", 21 * K), (28, 34, 66, 255), 0.9 * K)
    a = anchors(25 * K)
    for cx in (18 * K, W - 18 * K):
        im.alpha_composite(a, (int(cx - a.width / 2), int(H / 2 - a.height / 2)))
    put("sign", down(im, w, h))


def frieze():
    """Blue çini frieze above the portal: the Ottoman name "بشكطاش اسكله سى" between the dates 1267 and 1329."""
    w, h = 288, 34
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), (206, 198, 180, 255))
    d = ImageDraw.Draw(im)
    r = random.Random(3)
    for a, b in ((3, 58), (64, 224), (230, 285)):
        d.rectangle([a * K, 2 * K, b * K, H - 2 * K], fill=WHITE + (255,))
        d.rectangle([(a + 1.4) * K, 3.4 * K, (b - 1.4) * K, H - 3.4 * K], fill=TURQ + (255,))
        d.rectangle([(a + 3.4) * K, 5.4 * K, (b - 3.4) * K, H - 5.4 * K], fill=COBALT + (255,))
        for k in range(int((b - a) * 1.1)):
            x, y = r.uniform(a + 5, b - 5) * K, r.uniform(7, h - 7) * K
            s = r.uniform(0.7, 1.3) * K
            d.ellipse([x - s, y - s, x + s, y + s], fill=(96, 150, 206, 255))
    cream = (250, 248, 238, 255)
    calligraphy(d, (70 * K, 6 * K, 218 * K, H - 6 * K), "بشكطاش اسكله سى", cream, 25 * K)
    f = ImageFont.truetype(FONT_DIR + "timesbd.ttf", 20 * K)
    text_c(d, 30.5 * K, H / 2, "١٢٦٧", f, cream)
    text_c(d, 257.5 * K, H / 2, "١٣٢٩", f, cream)
    put("frieze", down(im, w, h))


def timber(name, w, h, cols, rows, panel=0.0, lites=0.0):
    """Maroon joinery with small panes: panel = share of the height with solid panels at the foot, lites = share of
    stained glass at the head."""
    W, H = w * K, h * K
    c = np.zeros((H, W, 3))
    grain = 0.9 + 0.2 * noise(H, W, 10, 71, False)
    c[:] = np.array(MAROON, float)
    c *= grain[:, :, None]
    hm = np.ones((H, W))
    fr = int(3.0 * K)
    bar = int(1.4 * K)
    y0, y1 = fr + int(H * lites), int(H * (1 - panel)) - (fr if panel else fr)
    glass = dark_glass(W, H)
    cw = (W - 2 * fr) / cols
    rh = (y1 - y0) / rows
    r = np.random.default_rng(72)
    for i in range(cols):
        xa, xb = int(fr + i * cw + bar), int(fr + (i + 1) * cw - bar)
        for j in range(rows):
            ya, yb = int(y0 + j * rh + bar), int(y0 + (j + 1) * rh - bar)
            c[ya:yb, xa:xb] = glass[ya:yb, xa:xb] * r.uniform(0.75, 1.15)
            hm[ya:yb, xa:xb] = 0
        if lites:
            ya, yb = fr, int(H * lites) - bar
            c[ya:yb, xa:xb] = np.array([(214, 168, 52), (176, 58, 44), (58, 120, 156)][i % 3], float) * 0.8
            hm[ya:yb, xa:xb] = 0
        if panel:
            ya, yb = int(H * (1 - panel)) + bar, H - fr
            c[ya:yb, xa:xb] *= 0.86
            hm[ya:yb, xa:xb] = 0.6
    sh = carve(hm, (255, 255, 255), 0.9, ao=0.3) / 255
    c = np.where((hm > 0.3)[:, :, None], c * np.clip(sh, 0.55, 1.35), c * np.clip(sh, 0.55, 1.1))
    put(name, down(rgba(np.clip(c, 0, 255)), w, h))


def iron_window():
    """Ground-floor window: dark glass behind an ornamental iron grille."""
    w, h = 48, 60
    W, H = w * K, h * K
    im = Image.fromarray(np.clip(dark_glass(W, H), 0, 255).astype("uint8"))
    d = ImageDraw.Draw(im)
    ink = (22, 22, 26)
    for k in range(9):
        x = W * k / 8
        d.line([(x, 0), (x, H)], fill=ink, width=int(1.1 * K))
    for f in (0.0, 0.16, 0.5, 0.84, 1.0):
        d.line([(0, H * f), (W, H * f)], fill=ink, width=int(1.5 * K))
    for k in range(4):
        x = W * (k + 0.5) / 4
        for fy in (0.33, 0.67):
            rr = W / 9
            d.ellipse([x - rr, H * fy - rr, x + rr, H * fy + rr], outline=ink, width=int(1.2 * K))
    put("iron_win", down(im.convert("RGBA"), w, h))


def quay_rail():
    """Quay railing panel: posts, two rails, the drooping chain pattern (cut out)."""
    w, h = 96, 48
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), (30, 32, 36, 0))
    d = ImageDraw.Draw(im)
    ink = (34, 36, 40, 255)
    d.rectangle([0, 1 * K, W, 4 * K], fill=ink)
    d.rectangle([0, H - 7 * K, W, H - 5 * K], fill=ink)
    for x in (0, W):
        d.rectangle([x - 2.2 * K, 0, x + 2.2 * K, H], fill=ink)
    for k in range(2):
        cx = W * (k + 0.5) / 2
        d.arc([cx - W / 4, -H * 0.42, cx + W / 4, H * 0.52], 0, 180, fill=ink, width=int(1.8 * K))
        d.arc([cx - W / 6, -H * 0.20, cx + W / 6, H * 0.36], 0, 180, fill=ink, width=int(1.4 * K))
    for k in range(1, 16):
        x = W * k / 16
        u = ((x / W * 2) % 1.0) * 2 - 1
        top = H * 0.05 + H * 0.47 * math.sqrt(max(0.0, 1 - u * u))
        d.line([(x, top), (x, H - 6 * K)], fill=ink, width=int(1.3 * K))
    put("quay_rail", down(im, w, h))


# ---------------------------------------------------------------- Barbaros
def inscription():
    """Bronze-lettered dedication on the back of the stele."""
    w, h = 176, 96
    W, H = w * K, h * K
    r = np.random.default_rng(81)
    im = Image.new("RGB", (W, H), (70, 62, 50))
    d = ImageDraw.Draw(im)
    for ins, col, wd in ((2, (170, 146, 98), 1.4), (5, (128, 108, 74), 0.8)):
        d.rectangle([ins * K, ins * K, W - ins * K, H - ins * K], outline=col, width=int(wd * K))
    gold = (236, 212, 150)
    for t, y, s in (("BARBAROS", 21, 21), ("HAYREDDİN PAŞA", 43, 17), ("KAPTAN-I DERYA", 63, 11)):
        f = font("timesbd.ttf", s * K)
        text_c(d, W / 2 + K * 0.6, y * K + K * 0.6, t, f, (34, 28, 22), 0.8 * K)
        text_c(d, W / 2, y * K, t, f, gold, 0.8 * K)
    d.line([(W * 0.28, 73 * K), (W * 0.72, 73 * K)], fill=(170, 146, 98), width=K)
    text_c(d, W / 2, 82 * K, "1944", font("timesbd.ttf", 12 * K), gold, 1.5 * K)
    a = np.array(im, float) * (0.92 + 0.14 * noise(H, W, 40, 82, False))[:, :, None]
    put("inscription", down(rgba(np.clip(a, 0, 255)), w, h))


def kitabe():
    """Çini inscription panel over the türbe door."""
    w, h = 96, 28
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), COBALT + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W - 1, H - 1], outline=TURQ + (255,), width=int(2 * K))
    d.rectangle([2.6 * K, 2.6 * K, W - 2.6 * K, H - 2.6 * K], outline=WHITE + (255,), width=int(0.9 * K))
    calligraphy(d, (7 * K, 4 * K, W - 7 * K, H - 4 * K), "خير الدين پاشا".replace("پ", "ب"), (250, 248, 238, 255), 20 * K)
    put("kitabe", down(im, w, h))


# ---------------------------------------------------------------- vapur
def hull_logo():
    im = Image.new("RGBA", (40 * K, 48 * K), (214, 28, 48, 0))
    a = anchors(46 * K)
    im.alpha_composite(a, ((im.width - a.width) // 2, K))
    q = np.array(im)
    q[q[:, :, 3] == 0, :3] = (214, 28, 48)
    put("anchors", down(Image.fromarray(q, "RGBA"), 40, 48))


def ship_name():
    w, h = 100, 16
    im = Image.new("RGBA", (w * K, h * K), (24, 26, 34, 0))
    text_c(ImageDraw.Draw(im), w * K / 2, h * K / 2, "BEŞİKTAŞ-1", font("arialbi.ttf", 14 * K), (24, 26, 34, 255), 1.0 * K)
    put("ship_name", down(im, w, h))


def ship_windows():
    """Two saloon windows of the vapur: dark glass with a white rounded frame (tiles along the deck)."""
    w, h = 48, 28
    W, H = w * K, h * K
    im = Image.new("RGB", (W, H), (240, 240, 236))
    d = ImageDraw.Draw(im)
    for k in range(2):
        x0, x1 = W * (k + 0.17) / 2, W * (k + 0.83) / 2
        d.rounded_rectangle([x0 - 1.2 * K, H * 0.08 - 1.2 * K, x1 + 1.2 * K, H * 0.92 + 1.2 * K], 3 * K, fill=(196, 198, 198))
        d.rounded_rectangle([x0, H * 0.08, x1, H * 0.92], 2.4 * K, fill=(28, 40, 56))
        d.polygon([(x0 + 2 * K, H * 0.86), (x0 + 6 * K, H * 0.14), (x0 + 10 * K, H * 0.14), (x0 + 6 * K, H * 0.86)], fill=(62, 84, 104))
    put("ship_win", down(im.convert("RGBA"), w, h))


def ship_rail():
    """White deck railing with orange life rings (cut out)."""
    w, h = 96, 32
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), (236, 236, 232, 0))
    d = ImageDraw.Draw(im)
    ink = (240, 240, 236, 255)
    for f in (0.06, 0.34, 0.62, 0.93):
        d.line([(0, H * f), (W, H * f)], fill=ink, width=int((2.2 if f < 0.1 else 1.4) * K))
    for k in range(9):
        d.line([(W * k / 8, 0), (W * k / 8, H)], fill=ink, width=int(1.7 * K))
    for cx in (W * 0.25, W * 0.75):
        R = H * 0.42
        cy = H * 0.52
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(236, 92, 34, 255), width=int(4.4 * K))
        for q in range(4):
            a = q * 90 + 45
            d.arc([cx - R, cy - R, cx + R, cy + R], a - 13, a + 13, fill=(246, 246, 240, 255), width=int(4.4 * K))
    put("ship_rail", down(im, w, h))


# ---------------------------------------------------------------- signs and flags
def plaque():
    """The red İBB "100" plaque on the eagle's boulder."""
    w, h = 104, 44
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), (246, 244, 238, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W * 0.33, H], fill=(206, 24, 36, 255))
    text_c(d, W * 0.165, H * 0.42, "100", font("arialbd.ttf", 17 * K), (255, 255, 255, 255))
    text_c(d, W * 0.165, H * 0.75, "YIL", font("arialbd.ttf", 8 * K), (255, 255, 255, 255))
    text_c(d, W * 0.66, H * 0.20, "KARTAL ANITI", font("arialbd.ttf", 9 * K), (30, 30, 34, 255))
    for k in range(4):
        d.rectangle([W * 0.39, H * (0.38 + k * 0.12), W * (0.92 - 0.09 * (k % 2)), H * (0.38 + k * 0.12) + 1.6 * K], fill=(120, 120, 124, 255))
    put("plaque", down(im, w, h))


def sh_sign():
    """The Şehir Hatları board on the terminal: the official logo on white."""
    w, h = 150, 62
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), (250, 250, 248, 255))
    lg = Image.open(os.path.join(LM, "kabatas", "refs", "kabatas_iskele", "logos", "sehir_hatlari_logo_orig.png")).convert("RGBA")
    k = (W - 12 * K) / lg.width
    lg = lg.resize((int(lg.width * k), int(lg.height * k)), Image.LANCZOS)
    im.alpha_composite(lg, (6 * K, (H - lg.height) // 2))
    ImageDraw.Draw(im).rectangle([0, 0, W - 1, H - 1], outline=(70, 74, 82, 255), width=int(1.4 * K))
    put("sh_sign", down(im, w, h))


def flag():
    """Turkish flag, TS 2193 proportions."""
    w, h = 108, 72
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), RED + (255,))
    d = ImageDraw.Draw(im)
    G_, cy, white = H, H / 2, (255, 255, 255, 255)
    x = 0.5 * G_
    d.ellipse([x - 0.25 * G_, cy - 0.25 * G_, x + 0.25 * G_, cy + 0.25 * G_], fill=white)
    x = 0.5625 * G_
    d.ellipse([x - 0.2 * G_, cy - 0.2 * G_, x + 0.2 * G_, cy + 0.2 * G_], fill=RED + (255,))
    sx, R = 0.8208 * G_, 0.125 * G_
    d.polygon([(sx + (R if k % 2 == 0 else R * 0.382) * math.cos(math.pi + k * math.pi / 5),
                cy + (R if k % 2 == 0 else R * 0.382) * math.sin(math.pi + k * math.pi / 5)) for k in range(10)], fill=white)
    put("flag", down(im, w, h))


def ibb_flag():
    """The İBB's flag beside the Turkish one on the pier: the white emblem on blue."""
    w, h = 60, 40
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), (22, 74, 156, 255))
    e = Image.open(os.path.join(LM, "kabatas", "refs", "kabatas_iskele", "logos", "ibb_emblem_orig.png")).convert("RGBA")
    e = np.array(e.crop((75, 0, 225, 180)))
    e[:, :, :3] = 255
    e = Image.fromarray(e, "RGBA").resize((int(30 * K), int(36 * K)), Image.LANCZOS)
    im.alpha_composite(e, ((W - e.width) // 2, 2 * K))
    put("ibb_flag", down(im, w, h))


def main():
    tube_end()
    leaves()
    tuft("grass", "blade", 32)
    tuft("heather", "heather", 33)
    tuft("spray", "spray", 34)
    granite()
    ashlar()
    lead()
    pantiles()
    cini_star()
    arabesque("panel", 88, 60)
    arabesque("tymp", 64, 60, arch=True)
    grille("grille", 48, 118, 0.80, 12.0, 1.5)
    grille("lantern", 44, 52, 0.45, 11.0, 1.5)
    portal()
    sign()
    frieze()
    timber("door", 60, 84, 4, 4, panel=0.36, lites=0.14)
    timber("sash", 48, 60, 3, 4)
    iron_window()
    quay_rail()
    inscription()
    kitabe()
    hull_logo()
    ship_name()
    ship_windows()
    ship_rail()
    plaque()
    sh_sign()
    flag()
    ibb_flag()
    img, rects = pack()
    os.makedirs(os.path.join(HERE, "atlas"), exist_ok=True)
    img.save(os.path.join(HERE, "atlas", "slot11.png"))
    with open(os.path.join(HERE, "atlas", "rects.json"), "w", encoding="utf-8") as f:
        json.dump({k: list(v) for k, v in sorted(rects.items())}, f, indent=1)


if __name__ == "__main__":
    main()
