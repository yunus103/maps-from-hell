# Draws the tophane group's landmark atlas slot (lm_lib.SLOTS["tophane"] = [8]): 512 x 512 RGBA, painted (no photo
# pixels). Seamless building tiles that the vertex colour tints (ashlar courses, lead sheets with standing seams,
# plaza setts, brick-and-stone banding), window cut-outs (Nusretiye's red-brown sashes, Kılıç Ali Paşa's stucco
# honeycomb and iron grilles), the pierced guilloche balustrade of Nusretiye's arches, the Tophane Çeşmesi
# inscription bands (two rows of green cartouches, read right to left), its fruit-bowl arcade and reliefs, the eave
# soffit, the clock dial, flag, tuğra, name plaques, kitabe, railing and lattice.
#   python assets/raw/map/landmarks/tophane/make_atlas.py
# Writes atlas/slot8.png and atlas/rects.json (pixel rects (x, y, w, h) inside the slot, y from the slot top, which
# build_tophane.py maps to UVs). Everything is drawn at 4x and packed with a bled margin.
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

MARBLE = (236, 232, 222)
MARBLE_D = (200, 194, 182)
GREEN = (26, 92, 82)
GREEN_D = (14, 58, 52)
GOLD = (232, 190, 88)
GOLD_D = (160, 118, 40)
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
    print("atlas slot8 rows used", best[0])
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
            v = 1.0 + r.normal(0, 0.018)
            t = r.normal(0, 1)
            col = base * v * np.array([1 + 0.006 * t, 1.0, 1 - 0.014 * t])
            if r.random() < 0.12:
                col *= np.array([0.96, 0.94, 0.91])
            xs = (np.arange(x, x + w) + off) % N
            c[j * rh:(j + 1) * rh][:, xs] = col
            hm[j * rh:(j + 1) * rh, (x + off) % N] = 0
            hm[j * rh:(j + 1) * rh, (x + off + 1) % N] = 0
            hm[j * rh:(j + 1) * rh, (x + off + 2) % N] = 0
        hm[j * rh:j * rh + 4] = 0
    sh = carve(hm, (255, 255, 255), 0.9, wrap=True, ao=0.3) / 255
    grain = 0.955 + 0.06 * noise(N, N, 34, 3) + 0.03 * noise(N, N, 10, 4)
    c = c * np.clip(sh, 0.80, 1.04) * grain[:, :, None]
    mort = (hm < 0.5)[:, :, None]
    c = np.where(mort, c * np.array([0.95, 0.92, 0.88]), c)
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


def setts():
    """4 m of plaza paving: grey andesite setts, every tile framed by a pale stone band (the light grid of the square)."""
    n = 112
    N = n * K
    r = np.random.default_rng(21)
    c = np.zeros((N, N, 3))
    hm = np.zeros((N, N))
    b = 5 * K                      # half band on each side of the tile
    cells = 12
    m = N - 2 * b
    for j in range(cells):
        y0, y1 = b + m * j // cells, b + m * (j + 1) // cells
        x = -int(r.integers(0, 8)) * K
        while x < m:
            w = int(r.integers(7, 13)) * K
            xa, xb = max(0, x), min(m, x + w)
            if xb > xa:
                v = 1 + r.normal(0, 0.07)
                t = r.normal(0, 1)
                c[y0:y1, b + xa:b + xb] = np.array([168, 160, 156]) * v * np.array([1 + 0.03 * t, 1.0, 1 - 0.035 * t])
                hm[y0 + 4:y1 - 2, b + xa + 3:b + xb - 2] = 1
            x += w
    band = np.array([224, 208, 182], float)
    mask = np.ones((N, N), bool)
    mask[b:N - b, b:N - b] = False
    c[mask] = band
    hm[mask] = 1
    for q in range(4):             # joints of the band slabs
        p = (N * q // 4 + N // 8)
        for d in (0, 1, 2):
            hm[p + d, :b] = hm[p + d, N - b:] = 0
            hm[:b, p + d] = 0
            hm[N - b:, p + d] = 0
    for e in (b, N - b - 1):
        hm[b - 2:N - b + 2, max(0, e - 1):e + 2] = 0
        hm[max(0, e - 1):e + 2, b - 2:N - b + 2] = 0
    sh = carve(hm, (255, 255, 255), 0.8, wrap=True, ao=0.25) / 255
    c = c * np.clip(sh, 0.6, 1.08) * (0.95 + 0.09 * noise(N, N, 60, 5))[:, :, None]
    put("setts", down(rgba(np.clip(c, 0, 255)), n, n), True)


def banded():
    """2 m of the hamam's masonry: two brick courses, one tall limestone course."""
    w, h = 64, 64
    W, H = w * K, h * K
    r = np.random.default_rng(5)
    c = np.zeros((H, W, 3))
    hm = np.zeros((H, W))
    y = 0
    for kind, rh in (("s", 20), ("b", 6), ("b", 6), ("s", 20), ("b", 6), ("b", 6)):
        rh *= K
        x = 0
        off = int(r.integers(0, W))
        while x < W:
            bw = int((r.integers(13, 24) if kind == "s" else r.integers(8, 11)) * K)
            if W - x - bw < 6 * K:
                bw = W - x
            v = 1 + r.normal(0, 0.05)
            col = np.array([232, 216, 190] if kind == "s" else [186, 96, 72], float) * v
            xs = (np.arange(x + 3, x + bw) + off) % W
            c[y:y + rh][:, (np.arange(x, x + bw) + off) % W] = np.array([214, 196, 172])
            c[y + 3:y + rh][:, xs] = col
            for xx in xs:
                hm[y + 3:y + rh, xx] = 1
            x += bw
        y += rh
    sh = carve(hm, (255, 255, 255), 0.7, wrap=True, ao=0.2) / 255
    c = c * np.clip(sh, 0.7, 1.08) * (0.95 + 0.08 * noise(H, W, 40, 6))[:, :, None]
    put("banded", down(rgba(np.clip(c, 0, 255)), w, h), True)


# ---------------------------------------------------------------- windows (alpha cut-outs)
def glass_fill(W, H, hi=(96, 128, 152), lo=(26, 40, 58)):
    t = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    k = np.clip(0.55 * (1 - t) + 0.30 * (1 - x) - 0.08, 0, 1)
    band = np.exp(-((x * 0.9 + t * 0.55 - 0.52) / 0.07) ** 2) * 0.22
    k = np.clip(k + band, 0, 1)[:, :, None]
    return np.array(lo, float) * (1 - k) + np.array(hi, float) * k


def arch_mask(W, H, inset=0):
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    r = W / 2 - inset
    d.ellipse((inset, inset, W - inset - 1, inset + 2 * r), fill=255)
    d.rectangle((inset, inset + r, W - inset - 1, H - inset - 1 if inset else H), fill=255)
    return im


def win_nus():
    """Round-headed sash of Nusretiye: navy panes, red-brown frame and muntins, the head fanned."""
    w, h = 40, 88
    W, H = w * K, h * K
    im = rgba(glass_fill(W, H))
    d = ImageDraw.Draw(im)
    wood, lit = (140, 58, 34, 255), (190, 96, 58, 255)
    yb = W // 2 + 4 * K
    for x in (W / 3, 2 * W / 3):
        d.line((x, yb, x, H), fill=wood, width=int(2.2 * K))
        d.line((x - K, yb, x - K, H), fill=lit, width=K // 2)
    for i in range(6):
        y = yb + (H - yb) * i / 5
        d.line((0, y, W, y), fill=wood, width=int((2.8 if i in (0, 5) else 1.7) * K))
    cx, cy = W / 2, yb
    for a in (30, 60, 90, 120, 150):
        d.line((cx, cy, cx + math.cos(math.radians(a)) * W, cy - math.sin(math.radians(a)) * W), fill=wood, width=int(1.7 * K))
    d.ellipse((cx - 6 * K, cy - 6 * K, cx + 6 * K, cy + 6 * K), fill=wood)
    outer, inner = arch_mask(W, H), arch_mask(W, H, int(3.0 * K))
    fr = Image.new("RGBA", (W, H), wood)
    m = np.array(outer, int) - np.array(inner, int)
    im.paste(fr, (0, 0), Image.fromarray(np.clip(m, 0, 255).astype("uint8")))
    im.putalpha(outer)
    put("win_nus", down(im, w, h))


def win_kasr():
    """Rectangular kasr window: red-brown sash behind a fine lattice."""
    w, h = 32, 56
    W, H = w * K, h * K
    im = rgba(glass_fill(W, H, (110, 92, 84), (44, 34, 38)))
    d = ImageDraw.Draw(im)
    wood = (132, 52, 32, 255)
    for i in range(-H, W + H, 5 * K):
        d.line((i, 0, i + H, H), fill=(112, 48, 32, 255), width=K)
        d.line((i, H, i + H, 0), fill=(112, 48, 32, 255), width=K)
    d.rectangle((0, 0, W - 1, H - 1), outline=wood, width=int(2.6 * K))
    d.line((W / 2, 0, W / 2, H), fill=wood, width=int(2.2 * K))
    d.line((0, H * 0.42, W, H * 0.42), fill=wood, width=int(2.0 * K))
    put("win_kasr", down(im, w, h))


def win_kap():
    """Sinan's stucco window: white honeycomb of round lights in a round-headed frame."""
    w, h = 40, 72
    W, H = w * K, h * K
    c = np.array([226, 218, 202], float)[None, None, :] * (0.95 + 0.07 * noise(H, W, 30, 8, False))[:, :, None]
    im = rgba(np.clip(c, 0, 255))
    d = ImageDraw.Draw(im)
    step = 7.4 * K
    j = 0
    y = 5.6 * K
    while y < H - 2 * K:
        x = (4.0 if j % 2 else 0.3) * K + 1.5 * K
        while x < W:
            r = 2.75 * K
            d.ellipse((x - r, y - r, x + r, y + r), fill=(38, 50, 66, 255))
            d.ellipse((x - r * 0.75, y - r * 0.2, x + r * 0.55, y + r * 0.95), fill=(58, 78, 98, 255))
            x += step
        y += step * 0.86
        j += 1
    outer, inner = arch_mask(W, H), arch_mask(W, H, int(3.0 * K))
    m = np.array(outer, int) - np.array(inner, int)
    im.paste(Image.new("RGBA", (W, H), (206, 196, 178, 255)), (0, 0), Image.fromarray(np.clip(m, 0, 255).astype("uint8")))
    im.putalpha(outer)
    put("win_kap", down(im, w, h))


def win_grille():
    """Rectangular lower window: dark panes behind a forged iron grille with ring knots."""
    w, h = 40, 52
    W, H = w * K, h * K
    im = rgba(glass_fill(W, H, (74, 96, 112), (22, 32, 44)))
    d = ImageDraw.Draw(im)
    iron, lit = (58, 54, 52, 255), (120, 112, 104, 255)
    for i in range(1, 5):
        x = W * i / 5
        d.line((x, 0, x, H), fill=iron, width=int(1.5 * K))
        d.line((x - 0.6 * K, 0, x - 0.6 * K, H), fill=lit, width=max(1, K // 3))
    for j in range(1, 7):
        y = H * j / 7
        d.line((0, y, W, y), fill=iron, width=int(1.5 * K))
        for i in range(1, 5):
            x = W * i / 5
            d.ellipse((x - 1.7 * K, y - 1.7 * K, x + 1.7 * K, y + 1.7 * K), fill=iron)
    d.rectangle((0, 0, W - 1, H - 1), outline=(70, 64, 60, 255), width=int(1.6 * K))
    put("win_grille", down(im, w, h))


def fanlight():
    w, h = 80, 40
    W, H = w * K, h * K
    im = rgba(glass_fill(W, H, (96, 120, 136), (34, 46, 60)))
    d = ImageDraw.Draw(im)
    wood = (136, 58, 34, 255)
    c = (W / 2, H - 1)
    for k in range(13):
        a = math.radians(180 + k * 15)
        d.line((c[0], c[1], c[0] + math.cos(a) * W / 2, c[1] + math.sin(a) * W / 2), fill=wood, width=int(1.7 * K))
    for r, t in ((W / 2 - 1, 3.2), (W * 0.29, 1.8)):
        d.arc((c[0] - r, c[1] - r, c[0] + r, c[1] + r), 180, 360, fill=wood, width=int(t * K))
    d.pieslice((c[0] - 7 * K, c[1] - 7 * K, c[0] + 7 * K, c[1] + 7 * K), 180, 360, fill=wood)
    d.rectangle((0, H - 3 * K, W, H), fill=wood)
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse((0, 0, W - 1, 2 * H - 1), fill=255)
    im.putalpha(m)
    put("fanlight", down(im, w, h))


# ---------------------------------------------------------------- pierced balustrade of the Nusretiye arches
def guilloche():
    """Interlaced pierced circles between two rails, white marble cut-out (repeats along x)."""
    w, h = 96, 32
    W, H = w * K, h * K
    im, d = hmap(W, H)
    n = 4
    p = W / n
    cy = H / 2
    for i in range(-1, n + 1):
        cx = (i + 0.5) * p
        for r, t in ((p * 0.46, 3.2),):
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=int(t * K))
        r = p * 0.17
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
        for a in (45, 135, 225, 315):
            d.line((cx, cy, cx + math.cos(math.radians(a)) * p * 0.45, cy + math.sin(math.radians(a)) * p * 0.45), fill=255, width=int(2.0 * K))
        d.polygon([(cx + p / 2 - 3.4 * K, cy), (cx + p / 2, cy - 6 * K), (cx + p / 2 + 3.4 * K, cy), (cx + p / 2, cy + 6 * K)], fill=255)
    d.rectangle((0, 0, W, int(3.4 * K)), fill=255)
    d.rectangle((0, H - int(4.2 * K), W, H), fill=255)
    a = np.array(im)
    c = carve(a / 255.0, (252, 246, 232), 0.7, ao=0.15)
    put("guilloche", down(rgba(np.maximum(c, 120), a.astype(float)), w, h))


def garland():
    """Festooned stucco band (swags and drops) for friezes: carved cream, opaque."""
    w, h = 64, 24
    W, H = w * K, h * K
    im, d = hmap(W, H)
    for i in range(3):
        cx = (i + 0.5) * W / 2 - W / 4
        r = W / 4
        d.arc((cx - r, -H * 0.55, cx + r, H * 0.72), 10, 170, fill=255, width=int(4.2 * K))
        for q in range(9):
            a = math.radians(20 + 140 * q / 8)
            x, y = cx + math.cos(a) * r, H * 0.085 + math.sin(a) * H * 0.6
            d.ellipse((x - 2.4 * K, y - 2.4 * K, x + 2.4 * K, y + 2.4 * K), fill=200 + 55 * (q % 2))
    for i in range(3):
        x = i * W / 2
        d.ellipse((x - 4 * K, 1 * K, x + 4 * K, 9 * K), fill=255)
        d.polygon([(x - 3 * K, 8 * K), (x + 3 * K, 8 * K), (x, 20 * K)], fill=230)
    d.rectangle((0, 0, W, int(1.6 * K)), fill=255)
    d.rectangle((0, H - int(1.8 * K), W, H), fill=255)
    c = carve(np.array(im) / 255.0, (244, 236, 216), 0.9, wrap=True, ao=0.5)
    put("garland", down(rgba(c), w, h), True)


def lattice():
    """White pierced marble parapet (balconies of the kasr, the şerefe), cut-out."""
    w, h = 48, 32
    W, H = w * K, h * K
    im, d = hmap(W, H)
    st = W / 4
    for i in range(-6, 12):
        d.line((i * st, 0, i * st + H, H), fill=255, width=int(3.0 * K))
        d.line((i * st, H, i * st + H, 0), fill=255, width=int(3.0 * K))
    d.rectangle((0, 0, W, int(4.4 * K)), fill=255)
    d.rectangle((0, H - int(3.6 * K), W, H), fill=255)
    for x in (0, W):
        d.rectangle((x - 2 * K, 0, x + 2 * K, H), fill=255)
    a = np.array(im)
    c = carve(a / 255.0, (250, 245, 234), 0.7, ao=0.1)
    put("lattice", down(rgba(np.maximum(c, 130), a.astype(float)), w, h))


# ---------------------------------------------------------------- fountain
def band_inscription():
    """Two rows of green cartouches with gold naskh; every row reads right to left ("ve ce'alnâ mine'l-mâ'" first)."""
    w, h = 500, 58
    W, H = w * 2, h * 2
    im = rgba(np.clip(np.array([238, 230, 212], float)[None, None, :] * (0.95 + 0.07 * noise(H, W, 60, 9, False))[:, :, None], 0, 255))
    d = ImageDraw.Draw(im)
    rows = (["وجعلنا من الماء", "كل شيء حي", "ماشاءالله", "سلطان محمود خان"],
            ["بسم الله", "الرحمن الرحيم", "وجعلنا من الماء", "كل شيء حي"])
    n, gap = 4, 10
    cw = (W - gap * (n + 1)) / n
    for j, row in enumerate(rows):
        y0 = 7 + j * (H - 8) / 2
        y1 = y0 + (H - 8) / 2 - 7
        for i, t in enumerate(row):
            x1 = W - gap - i * (cw + gap)          # first text at the right end
            x0 = x1 - cw
            lobe_cartouche(d, x0, y0, x1, y1, GREEN, GOLD)
            calligraphy(d, (x0 + 34, y0 + 4, x1 - 34, y1 - 4), t, GOLD, 40, shadow=GREEN_D)
    d.line((0, 2, W, 2), fill=(196, 184, 162), width=3)
    d.line((0, H - 3, W, H - 3), fill=(196, 184, 162), width=3)
    put("ces_inscription", down(im, w, h))


def fruit(d, cx, by, s, lit=255):
    d.polygon([(cx - 8 * s, by - 6 * s), (cx + 8 * s, by - 6 * s), (cx + 4 * s, by), (cx - 4 * s, by)], fill=200)
    d.rectangle((cx - 5 * s, by, cx + 5 * s, by + 1.6 * s), fill=190)
    for dx, dy in ((-6, -9), (0, -10), (6, -9), (-4, -14), (4, -14), (-7, -17), (7, -17), (0, -18), (-3, -22), (3, -22), (0, -26)):
        r = 2.5 * s
        d.ellipse((cx + dx * s - r, by + dy * s - r, cx + dx * s + r, by + dy * s + r), fill=lit)


def band_arcade():
    w, h = 500, 40
    W, H = w * K, h * K
    im, d = hmap(W, H)
    d.rectangle((0, 0, W, H), fill=150)
    n = 14
    cw = W / n
    for i in range(n):
        x0, x1 = i * cw + 2.6 * K, (i + 1) * cw - 2.6 * K
        r = (x1 - x0) / 2
        d.ellipse((x0, 3 * K, x1, 3 * K + 2 * r), fill=30)
        d.rectangle((x0, 3 * K + r, x1, H - 5 * K), fill=30)
        fruit(d, (x0 + x1) / 2, H - 8.5 * K, 0.98 * K, 215)
    d.rectangle((0, 0, W, 2 * K), fill=210)
    d.rectangle((0, H - 3 * K, W, H), fill=210)
    c = carve(np.array(im) / 255.0, (238, 229, 210), 1.0, ao=0.6)
    put("ces_arcade", down(rgba(c), w, h))


def relief(kind):
    """Carved panels of the fountain: a fruit tree in a footed bowl / a vase of tulips and roses / rumi scrolls."""
    w, h = {"tree": (60, 132), "vase": (40, 132), "scroll": (52, 52)}[kind]
    W, H = w * K, h * K
    im, d = hmap(W, H)
    d.rectangle((0, 0, W, H), fill=170)
    d.rectangle((3 * K, 3 * K, W - 3 * K, H - 3 * K), fill=60)
    r = np.random.default_rng(4)
    cx = W / 2
    if kind == "tree":
        d.polygon([(cx - 15 * K, H - 26 * K), (cx + 15 * K, H - 26 * K), (cx + 7 * K, H - 13 * K), (cx - 7 * K, H - 13 * K)], fill=215)
        d.rectangle((cx - 9 * K, H - 12 * K, cx + 9 * K, H - 8 * K), fill=205)
        d.line((cx, H - 26 * K, cx, 34 * K), fill=170, width=int(3 * K))
        for i in range(7):
            y = H - (38 + i * 11) * K
            s = (19 - i * 1.7) * K
            for q in (-1, 1):
                d.line((cx, y + 7 * K, cx + q * s, y - 3 * K), fill=150, width=int(1.7 * K))
                for f in (0.5, 0.98):
                    x, yy = cx + q * s * f, y + 7 * K - 10 * K * f
                    d.ellipse((x - 3.6 * K, yy - 3.6 * K, x + 3.6 * K, yy + 3.6 * K), fill=250)
            d.ellipse((cx - 3.4 * K, y - 5 * K, cx + 3.4 * K, y + 1.8 * K), fill=250)
        # scalloped head of the panel
        for i in range(5):
            x = 3 * K + (W - 6 * K) * (i + 0.5) / 5
            rr = (W - 6 * K) / 10
            d.ellipse((x - rr, 3 * K - rr, x + rr, 3 * K + rr * 1.2), fill=165)
    elif kind == "vase":
        for m in range(3):
            by = H - (8 + m * 41) * K
            d.polygon([(cx - 8 * K, by - 9 * K), (cx + 8 * K, by - 9 * K), (cx + 4 * K, by), (cx - 4 * K, by)], fill=210)
            for q, l in ((-10, 24), (0, 31), (10, 24), (-6, 17), (6, 17)):
                d.line((cx, by - 9 * K, cx + q * K, by - l * K), fill=150, width=int(1.5 * K))
                d.ellipse((cx + q * K - 3.3 * K, by - l * K - 3.3 * K, cx + q * K + 3.3 * K, by - l * K + 3.3 * K), fill=250)
            if m:
                d.rectangle((3 * K, by + 2 * K, W - 3 * K, by + 4 * K), fill=170)
    else:
        for sx in (-1, 1):
            for q in range(3):
                x, y, rr = cx + sx * (9 + 6 * (q % 2)) * K, (11 + q * 15) * K, (7.5 - q % 2) * K
                d.arc((x - rr, y - rr, x + rr, y + rr), 20, 330, fill=235, width=int(2.4 * K))
                d.ellipse((x - 3 * K, y - 3 * K, x + 3 * K, y + 3 * K), fill=250)
        d.line((cx, 6 * K, cx, H - 6 * K), fill=200, width=int(2 * K))
        for q in range(4):
            y = (9 + q * 11.4) * K
            d.ellipse((cx - 3.4 * K, y - 3.4 * K, cx + 3.4 * K, y + 3.4 * K), fill=245)
    c = carve(np.array(im) / 255.0, (238, 229, 210), 1.15, ao=0.55)
    put({"tree": "relief_tree", "vase": "relief_vase", "scroll": "relief_scroll"}[kind], down(rgba(c), w, h))


def soffit():
    """One coffer of the painted eave: red ribs, green moulding, cream field with a green lattice and a boss."""
    n = 80
    N = n * K
    im = Image.new("RGBA", (N, N), (236, 218, 182, 255))
    d = ImageDraw.Draw(im)
    green, red = (30, 96, 84), (172, 66, 46)
    for i in range(1, 9):
        p = 9 * K + i * (N - 18 * K) / 9
        d.line((p, 9 * K, p, N - 9 * K), fill=green, width=int(1.3 * K))
        d.line((9 * K, p, N - 9 * K, p), fill=green, width=int(1.3 * K))
    d.rectangle((0, 0, N - 1, N - 1), outline=red, width=int(5 * K))
    d.rectangle((5 * K, 5 * K, N - 5 * K, N - 5 * K), outline=(214, 176, 92), width=int(1.4 * K))
    d.rectangle((6.6 * K, 6.6 * K, N - 6.6 * K, N - 6.6 * K), outline=green, width=int(2.6 * K))
    c = N / 2
    d.ellipse((c - 17 * K, c - 17 * K, c + 17 * K, c + 17 * K), fill=(236, 218, 182))
    for k in range(16):
        a = k * math.tau / 16
        x, y = c + math.cos(a) * 11 * K, c + math.sin(a) * 11 * K
        d.ellipse((x - 4.2 * K, y - 4.2 * K, x + 4.2 * K, y + 4.2 * K), fill=green)
    d.ellipse((c - 9 * K, c - 9 * K, c + 9 * K, c + 9 * K), fill=(22, 74, 66))
    d.ellipse((c - 4.6 * K, c - 4.6 * K, c + 4.6 * K, c + 4.6 * K), fill=GOLD)
    put("soffit", down(im, n, n))


# ---------------------------------------------------------------- clock dial
def clock():
    """White enamel dial, black Eastern Arabic numerals (as on the tower), heavy black hands at ten past ten."""
    w = 120
    W = w * K
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = W / 2
    ink = (18, 18, 22, 255)
    R = W / 2 - 1
    d.ellipse((c - R, c - R, c + R, c + R), fill=ink)
    r = R - 4.5 * K
    d.ellipse((c - r, c - r, c + r, c + r), fill=(214, 176, 92, 255))
    r -= 1.6 * K
    d.ellipse((c - r, c - r, c + r, c + r), fill=(253, 251, 244, 255))
    for k in range(60):
        a = math.radians(k * 6)
        l = 4.2 if k % 5 == 0 else 2.2
        d.line((c + math.cos(a) * (r - 1.2 * K), c + math.sin(a) * (r - 1.2 * K), c + math.cos(a) * (r - (1.2 + l) * K),
                c + math.sin(a) * (r - (1.2 + l) * K)), fill=ink, width=int((1.7 if k % 5 == 0 else 0.7) * K))
    f = font("arialbd.ttf", 17 * K)
    for k in range(12):
        t = "".join(chr(0x660 + int(q)) for q in str(k or 12))
        a = math.radians(k * 30 - 90)
        x, y = c + math.cos(a) * 36.5 * K, c + math.sin(a) * 36.5 * K
        bb = d.textbbox((0, 0), t, font=f)
        d.text((x - (bb[0] + bb[2]) / 2, y - (bb[1] + bb[3]) / 2), t, font=f, fill=ink, stroke_width=K // 3, stroke_fill=ink)

    def hand(deg, ln, wd):
        a = math.radians(deg - 90)
        u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        q = lambda s, t: (c + u[0] * s * K + n[0] * t * K, c + u[1] * s * K + n[1] * t * K)
        d.polygon([q(-7, -wd * 0.5), q(ln * 0.62, -wd), q(ln, 0), q(ln * 0.62, wd), q(-7, wd * 0.5)], fill=ink)
    hand(305, 27, 3.0)
    hand(60, 41, 2.1)
    d.ellipse((c - 4.2 * K, c - 4.2 * K, c + 4.2 * K, c + 4.2 * K), fill=ink)
    d.ellipse((c - 1.6 * K, c - 1.6 * K, c + 1.6 * K, c + 1.6 * K), fill=(214, 176, 92, 255))
    put("clock", down(im, w, w))


# ---------------------------------------------------------------- iron railing panel (tiles horizontally)
def railing():
    """Cast-iron Ottoman railing: spear tips, ring band, two rails. Alpha cut-out, tinted by the vertex colour."""
    w, h = 72, 84
    W, H = w * K, h * K
    im = Image.new("RGBA", (W, H), (232, 216, 168, 0))
    d = ImageDraw.Draw(im)
    c, lit, sh = (232, 216, 168, 255), (250, 240, 206, 255), (182, 160, 108, 255)
    d.rectangle((0, 15 * K, W, 18.4 * K), fill=c)
    d.rectangle((0, 33 * K, W, 35.6 * K), fill=c)
    d.rectangle((0, H - 10 * K, W, H - 5.4 * K), fill=c)
    for q in range(6):
        x = (q + 0.5) * W / 6
        d.rectangle((x - 1.8 * K, 9 * K, x + 1.8 * K, H - 3 * K), fill=c)
        d.rectangle((x - 1.8 * K, 9 * K, x - 0.6 * K, H - 3 * K), fill=lit)
        d.rectangle((x + 1.0 * K, 9 * K, x + 1.8 * K, H - 3 * K), fill=sh)
        d.polygon([(x - 3.6 * K, 9 * K), (x, 0), (x + 3.6 * K, 9 * K), (x, 13 * K)], fill=c)
        d.ellipse((x - 2.9 * K, 56 * K, x + 2.9 * K, 62 * K), fill=c)
        xr = q * W / 6
        for xx in (xr, xr + W) if q == 0 else (xr,):
            d.ellipse((xx - 5.6 * K, 20.4 * K, xx + 5.6 * K, 31.6 * K), outline=c, width=int(2.1 * K))
    put("railing", down(im, w, h))


def lobe_cartouche(d, x0, y0, x1, y1, fill, edge):
    """Lobed (ogee-ended) cartouche like the Tophane fountain's inscription panels."""
    h = y1 - y0
    pts = []
    n = 14
    for i in range(n + 1):           # right lobe
        a = -math.pi / 2 + math.pi * i / n
        pts.append((x1 - h * 0.5 + math.cos(a) * h * 0.5 + 0.18 * h * math.cos(3 * a) * 0.4, (y0 + y1) / 2 + math.sin(a) * h * 0.5))
    for i in range(n + 1):           # left lobe
        a = math.pi / 2 + math.pi * i / n
        pts.append((x0 + h * 0.5 + math.cos(a) * h * 0.5 + 0.18 * h * math.cos(3 * a) * 0.4, (y0 + y1) / 2 + math.sin(a) * h * 0.5))
    d.polygon(pts, fill=edge)
    inner = [((p[0] - (x0 + x1) / 2) * 0.96 + (x0 + x1) / 2, (p[1] - (y0 + y1) / 2) * 0.86 + (y0 + y1) / 2) for p in pts]
    d.polygon(inner, fill=fill)



def flag():
    w, h = 432, 288
    im = Image.new("RGBA", (w, h), RED + (255,))
    d = ImageDraw.Draw(im)
    G = h
    cx, cy = 0.5 * G, h / 2
    d.ellipse((cx - 0.25 * G, cy - 0.25 * G, cx + 0.25 * G, cy + 0.25 * G), fill=(255, 255, 255))
    cx2 = cx + 0.0625 * G
    d.ellipse((cx2 - 0.2 * G, cy - 0.2 * G, cx2 + 0.2 * G, cy + 0.2 * G), fill=RED)
    sx, sr = cx2 + 0.2 * G + 0.333 * G * 0.5, 0.125 * G
    pts = []
    for k in range(10):
        a = math.pi + k * math.pi / 5
        r = sr if k % 2 == 0 else sr * 0.4
        pts.append((sx + math.cos(a) * r, cy + math.sin(a) * r))
    d.polygon(pts, fill=(255, 255, 255))
    return im


def tugra():
    w = 92
    im = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = w / 2
    d.ellipse((1, 1, w - 2, w - 2), fill=GOLD_D)
    d.ellipse((5, 5, w - 6, w - 6), fill=(176, 36, 32))
    # stylised tuğra: three tall shafts with banners, the big left loops and a sweeping base
    g = GOLD
    for k, x in enumerate((c - 2, c + 6, c + 14)):
        d.line((x, c + 14, x + 2, c - 30), fill=g, width=3)
        d.line((x + 2, c - 30, x + 8, c - 24), fill=g, width=2)
    d.ellipse((c - 34, c - 6, c + 2, c + 22), outline=g, width=3)
    d.ellipse((c - 26, c, c - 4, c + 18), outline=g, width=2)
    d.line((c - 30, c + 24, c + 30, c + 16), fill=g, width=3)
    d.arc((c - 10, c + 4, c + 34, c + 34), 200, 340, fill=g, width=2)
    return soft(im, 0.3)


# ---------------------------------------------------------------- G: plaques
def plaque_kap():
    w, h = 252, 92
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), fill=(120, 86, 30))
    base = vgrad(w - 6, h - 6, (232, 196, 92), (196, 152, 58))
    im.alpha_composite(base, (3, 3))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, w - 7, h - 7), outline=(110, 76, 24), width=2)
    ink = (28, 22, 14)
    for txt, y, sz in (("KAPTAN-I DERYA", 20, 15), ("KILIÇ ALİ PAŞA CAMİİ", 47, 21), ("MİMAR SİNAN 1580-1587", 74, 13)):
        f = font("arialbd.ttf", sz)
        bb = d.textbbox((0, 0), txt, font=f)
        d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], y - (bb[3] - bb[1]) / 2 - bb[1]), txt, font=f, fill=ink)
    return im


def plaque_nus():
    w, h = 240, 60
    im = Image.new("RGBA", (w, h), GOLD_D + (255,))
    im.alpha_composite(vgrad(w - 6, h - 6, (34, 104, 86), (20, 72, 60)), (3, 3))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, w - 7, h - 7), outline=GOLD, width=2)
    txt = "NUSRETİYE CAMİİ"
    sz = 30
    while True:
        f = font("timesbd.ttf", sz)
        bb = d.textbbox((0, 0), txt, font=f)
        if bb[2] - bb[0] <= w - 24 or sz <= 10:
            break
        sz -= 1
    d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1]), txt, font=f, fill=GOLD)
    return im


def kitabe():
    w, h = 240, 44
    im = Image.new("RGBA", (w, h), GOLD_D + (255,))
    im.alpha_composite(vgrad(w - 4, h - 4, (34, 100, 84), (22, 76, 62)), (2, 2))
    d = ImageDraw.Draw(im)
    for i, t in enumerate(("محمد رسول الله", "لا اله الا الله")):   # right half reads first
        calligraphy(d, (8 + i * (w - 8) / 2, 4, (i + 1) * (w - 8) / 2, h - 4), t, GOLD, 28, shadow=GREEN_D)
    d.line((w / 2, 6, w / 2, h - 6), fill=GOLD, width=1)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    for fn in (ashlar, lead, setts, banded, win_nus, win_kasr, win_kap, win_grille, fanlight, guilloche, garland, lattice,
               band_inscription, band_arcade, soffit, clock, railing):
        fn()
    for k in ("tree", "vase", "scroll"):
        relief(k)
    put("flag", down(flag(), 108, 72))
    put("tugra", down(tugra(), 56, 56))
    put("plaque_kap", plaque_kap())
    put("plaque_nus", plaque_nus())
    put("kitabe", kitabe())
    img, rects = pack()
    img.save(os.path.join(OUT, "slot8.png"))
    with open(os.path.join(OUT, "rects.json"), "w", encoding="utf-8") as f:
        json.dump(rects, f, indent=1)
    print("atlas slot8:", len(rects), "images")


if __name__ == "__main__":
    main()
