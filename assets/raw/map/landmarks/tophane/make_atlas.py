# Draws the tophane group's landmark atlas slot (lm_lib.SLOTS["tophane"] = [8]): 512 x 512 RGBA, painted (no photo
# pixels; Ottoman panels only take the outline of their strokes from the photos in refs/, see strokes()). Seamless building tiles that the vertex colour tints (ashlar courses, lead sheets with standing seams,
# plaza setts, brick-and-stone banding), window cut-outs (Nusretiye's red-brown sashes, Kılıç Ali Paşa's stucco
# honeycomb and iron grilles), the pierced guilloche balustrade of Nusretiye's arches, the Tophane Çeşmesi
# inscription band (two rows of green cartouches), its fruit-bowl arcade and reliefs, the eave
# soffit, the clock dial, bedding flowers, flue bricks, flag, tuğra, name plaques, the two kitabes, railing and lattice.
#   python assets/raw/map/landmarks/tophane/make_atlas.py
# Writes atlas/slot8.png and atlas/rects.json (pixel rects (x, y, w, h) inside the slot, y from the slot top, which
# build_tophane.py maps to UVs). Everything is drawn at 4x and packed with a bled margin.
import json
import math
import os
import random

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


# ---------------------------------------------------------------- inscriptions
# No inscription is typed from imagination: Ottoman panels take the stroke shapes of the panel in the reference photo.
def strokes(photo, box, w, h, lo, hi, dark=False):
    """Mask (0-1, h x w) of the gilded (or, dark, the inked) strokes inside box (x0, y0, x1, y1) of a refs/ photo. The
    photos are not in the repository, so every mask is kept in atlas/traces/ and read from there without them."""
    trace = os.path.join(OUT, "traces", "%s_%d_%d.png" % (photo.replace("/", "_")[:-4], box[0], box[1]))
    src = os.path.join(HERE, "refs", photo)
    if os.path.exists(src):
        a = np.asarray(Image.open(src).convert("RGB").crop(box).resize((w, h), Image.LANCZOS)).astype(float)
        m = np.clip(((a.max(2) if dark else a[..., 0]) - lo) / (hi - lo), 0, 1)
        os.makedirs(os.path.dirname(trace), exist_ok=True)
        Image.fromarray(((1 - m if dark else m) * 255).astype("uint8")).save(trace, optimize=True)
    return np.asarray(Image.open(trace)).astype(float) / 255


def ink_on(im, xy, mask, col):
    """Paint col through a stroke mask."""
    im.paste(Image.new("RGBA", mask.shape[::-1], tuple(col) + (255,)), xy, Image.fromarray((mask * 255).astype("uint8")))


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
    """Skyline packing; the best of 4000 seeded shuffles of "wide bands, then tall images first" wins. Every image gets a
    PAD px bled margin so mip-maps never pull in a neighbour."""
    size = lambda e: (e[1].size[0] + 2 * PAD, e[1].size[1] + 2 * PAD)
    r = random.Random(1)
    best = None
    for k in range(4000):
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
    """Two rows of six green cartouches; the gilded verses keep the strokes of photo tophane_cesmesi/02."""
    w, h = 500, 58
    W, H = w * K, h * K
    im = rgba(np.clip(np.array([238, 230, 212], float)[None, None, :] * (0.95 + 0.07 * noise(H, W, 60, 9, False))[:, :, None], 0, 255))
    d = ImageDraw.Draw(im)
    n, gap = 6, 14
    cw, ch = (W - gap * (n + 1)) // n, (H - 16) // 2 - 12
    for j, (py0, py1) in enumerate(((480, 545), (548, 614))):
        for i, px0 in enumerate((171, 438, 708, 977, 1241, 1506)):
            x0, y0 = gap + i * (cw + gap), 14 + j * ((H - 16) // 2)
            lobe_cartouche(d, x0, y0, x0 + cw, y0 + ch, GREEN, GOLD)
            m = strokes("tophane_cesmesi/02_face_niches.jpg", (px0 + 24, py0 + 7, px0 + 208, py1 - 7), cw - 72, ch - 22, 72, 132)
            ink_on(im, (x0 + 36, y0 + 11), m, GOLD)
    d.line((0, 4, W, 4), fill=(196, 184, 162), width=6)
    d.line((0, H - 6, W, H - 6), fill=(196, 184, 162), width=6)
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
    """Coffers of the painted eave (photo 05): cream field, teal line and lattice, brick-red ribs; every other one with
    a carved teal rosette on an oval cream field."""
    cream, teal, red = (246, 234, 212), (44, 104, 96), (184, 88, 66)
    for name, n in (("soffit", 76), ("soffit_lat", 44)):
        N, u = n * K, n * K / 80
        im = Image.new("RGBA", (N, N), cream + (255,))
        d = ImageDraw.Draw(im)
        frame = lambda o, w, c: d.rectangle((o * u, o * u, N - 1 - o * u, N - 1 - o * u), outline=c, width=max(1, round(w * u)))
        frame(0, 4.2, red)
        frame(4.2, 1.5, teal)
        frame(8.6, 1.6, teal)
        if name == "soffit_lat":
            for i in range(1, 9):
                q = 9.4 * u + i * (N - 18.8 * u) / 9
                d.line((q, 9.4 * u, q, N - 9.4 * u), fill=teal, width=round(1.7 * u))
                d.line((9.4 * u, q, N - 9.4 * u, q), fill=teal, width=round(1.7 * u))
        else:
            c = N / 2
            for sx in (-1, 1):                    # leaves in the corners of the field
                for sy in (-1, 1):
                    x, y = c + sx * 24 * u, c + sy * 24 * u
                    d.ellipse((x - 4 * u, y - 4 * u, x + 4 * u, y + 4 * u), fill=teal)
                    d.ellipse((x - 2 * u + sx * 3 * u, y - 2 * u + sy * 3 * u, x + 2 * u + sx * 3 * u, y + 2 * u + sy * 3 * u), fill=teal)
            for r, m, w, col in ((17.5, 22, 3.0, (36, 90, 83)), (12.5, 18, 2.7, (58, 122, 112)), (7.5, 12, 2.4, (40, 96, 88))):
                for k in range(m):
                    t = math.tau * k / m
                    x, y = c + math.cos(t) * r * u, c + math.sin(t) * r * u
                    d.ellipse((x - w * u, y - w * u, x + w * u, y + w * u), fill=col)
                d.ellipse((c - r * u, c - r * u, c + r * u, c + r * u), fill=tuple(int(v * 0.86) for v in col))
            d.ellipse((c - 4 * u, c - 4 * u, c + 4 * u, c + 4 * u), fill=(78, 144, 132))
        put(name, down(im, n, n))


# ---------------------------------------------------------------- clock dial
def clock():
    """The dial of photo tophane_saat/02: white enamel in a black ring, black wedges for the hours between thin radial
    dividers, a black inner ring with a line of script and the red crossed anchors of the navy, black hands."""
    w = 120
    W = w * K
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = W / 2
    ink, white, red = (18, 18, 22, 255), (250, 249, 244, 255), (196, 38, 34, 255)
    disc = lambda r, col: d.ellipse((c - r * K, c - r * K, c + r * K, c + r * K), fill=col)
    pol = lambda deg, r: (c + math.sin(math.radians(deg)) * r * K, c - math.cos(math.radians(deg)) * r * K)
    disc(59.7, ink)
    disc(54.5, white)
    for k in range(12):
        d.line((*pol(k * 30 + 15, 29), *pol(k * 30 + 15, 55)), fill=ink, width=round(1.1 * K))
        a = k * 30
        d.polygon([pol(a - 7.5, 52), pol(a, 53), pol(a + 7.5, 52), pol(a + 2.0, 40), pol(a, 33), pol(a - 2.0, 40)], fill=ink)
    disc(30.5, ink)
    disc(27.6, white)
    m = strokes("tophane_saat/02_clock_face_close.jpg", (915, 639, 985, 668), 20 * K, 9 * K, 70, 125, dark=True)
    m[:, m.mean(0) > 0.8] = 0                     # the hand that crosses the line in the photo
    ink_on(im, (round(c - 10 * K), round(c - 21 * K)), m, ink[:3])
    for s in (-1, 1):                             # crossed anchors
        q = lambda x, y: (c + (x * 0.7071 * s - y * 0.7071 * s) * K, c + 14 * K + (x * 0.7071 + y * 0.7071) * K)
        d.line((*q(0, -9), *q(0, 8)), fill=red, width=round(2.0 * K))
        d.line((*q(-3.4, -5.6), *q(3.4, -5.6)), fill=red, width=round(1.7 * K))
        d.line([q(5.2 * math.cos(t), 3.2 + 5.2 * math.sin(t)) for t in [math.pi * i / 10 for i in range(11)]], fill=red, width=round(1.9 * K))
        x, y = q(0, -9.6)
        d.ellipse((x - 1.9 * K, y - 1.9 * K, x + 1.9 * K, y + 1.9 * K), outline=red, width=round(1.1 * K))

    def hand(deg, ln, wd):
        a = math.radians(deg - 90)
        u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        q = lambda s, t: (c + u[0] * s * K + n[0] * t * K, c + u[1] * s * K + n[1] * t * K)
        d.polygon([q(-7, -wd * 0.6), q(ln * 0.62, -wd * 0.6), q(ln * 0.74, -wd * 1.5), q(ln, 0), q(ln * 0.74, wd * 1.5), q(ln * 0.62, wd * 0.6), q(-7, wd * 0.6)], fill=ink)
    hand(305, 30, 2.9)
    hand(60, 46, 2.2)
    disc(4.2, ink)
    put("clock", down(im, w, w))


# ---------------------------------------------------------------- small tiles: bedding flowers, flue bricks
def flowers():
    """Dense bedding tulips, red and white, over dark foliage."""
    for name, n, cols, seed in (("bloom_red", 40, ((226, 38, 40), (200, 22, 34), (240, 74, 60)), 5), ("bloom_white", 28, ((252, 250, 244), (236, 232, 224), (250, 240, 214)), 9)):
        N = n * K
        r = random.Random(seed)
        im = Image.new("RGBA", (N, N), (46, 84, 40, 255))
        d = ImageDraw.Draw(im)
        for k in range(int(n * n / 7)):
            x, y, col = r.uniform(0, N), r.uniform(0, N), r.choice(cols)
            q = r.uniform(1.5, 2.5) * K
            for dx in (-N, 0, N):
                for dy in (-N, 0, N):
                    d.ellipse((x + dx - q, y + dy - q * 0.85, x + dx + q, y + dy + q), fill=tuple(int(v * 0.62) for v in col))
                    d.ellipse((x + dx - q, y + dy - q, x + dx + q, y + dy + q * 0.62), fill=col)
        put(name, down(im, n, n), True)


def brick():
    """Old pale Ottoman flue brick."""
    w, h = 40, 32
    W, H = w * K, h * K
    r = random.Random(3)
    im = Image.new("RGBA", (W, H), (196, 178, 154, 255))
    d = ImageDraw.Draw(im)
    for j in range(5):
        y0, y1 = j * H / 5 + 0.55 * K, (j + 1) * H / 5 - 0.55 * K
        for i in range(-1, 4):
            x0 = (i + 0.5 * (j % 2)) * W / 3 + 0.6 * K
            r.seed(j * 7 + i % 3)
            v = r.uniform(0.86, 1.08)
            d.rectangle((x0, y0, x0 + W / 3 - 1.2 * K, y1), fill=tuple(int(q * v) for q in (176, 112, 84)))
    put("brick", down(im, w, h), True)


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
    """Gilded tuğra on a red disc in a gold wreath (strokes of photo tophane_saat/07)."""
    w = 48 * K
    im = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((1, 1, w - 2, w - 2), fill=GOLD_D)
    d.ellipse((9, 9, w - 10, w - 10), fill=GOLD)
    d.ellipse((22, 22, w - 23, w - 23), fill=(150, 26, 30))
    m = strokes("tophane_saat/07_front_full.jpg", (805, 2086, 847, 2128), w, w, 150, 215)
    y, x = np.mgrid[0:w, 0:w] - (w - 1) / 2
    ink_on(im, (0, 0), m * (np.hypot(x, y) < w / 2 - 24), GOLD)
    return im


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
    """The glass name plate behind Nusretiye's gate (wording of photo nusretiye/06)."""
    w, h = 220, 74
    im = Image.new("RGBA", (w * K, h * K), (96, 112, 104, 255))
    im.alpha_composite(vgrad((w - 4) * K, (h - 4) * K, (206, 216, 204), (180, 196, 184)), (2 * K, 2 * K))
    d = ImageDraw.Draw(im)
    for txt, y, mx in (("NUSRETİYE CAMİİ", 23, 200), ("BANİSİ : SULTAN II. MAHMUD", 45, 168), ("İNŞASI : 1823 – 1826", 60, 112)):
        sz = 40 * K
        while True:
            f = font("timesbd.ttf", sz)
            bb = d.textbbox((0, 0), txt, font=f)
            if bb[2] - bb[0] <= mx * K:
                break
            sz -= 1
        base = d.textbbox((0, 0), "HA", font=f)          # centred on the capitals: dots and cedillas hang outside
        d.text(((w * K - (bb[2] - bb[0])) / 2 - bb[0], y * K - (base[1] + base[3]) / 2), txt, font=f, fill=(26, 48, 52))
    for x in (8, w - 8):
        for y in (8, h - 8):
            d.ellipse((x * K - 5, y * K - 5, x * K + 5, y * K + 5), fill=(80, 70, 56))
    return down(im, w, h)


def kitabe_kap():
    """Gate panel of Kılıç Ali Paşa: four gilded verse cartouches on green (strokes of photo kilic_ali_pasa/09)."""
    w, h = 138, 54
    im = vgrad(w * K, h * K, (30, 92, 72), (24, 80, 62))
    ink_on(im, (0, 0), strokes("kilic_ali_pasa/09_gate_portal.jpg", (730, 844, 1270, 1052), w * K, h * K, 118, 170), GOLD)
    return down(im, w, h)


def kitabe_nus():
    """Verse panel over Nusretiye's door: four by six gilded lines on black (strokes of photo nusretiye/06)."""
    w, h = 126, 42
    im = Image.new("RGBA", (w * K, h * K), (22, 20, 18, 255))
    ink_on(im, (0, 0), strokes("nusretiye/06_gate_railings_portico.jpg", (858, 204, 1064, 272), w * K, h * K, 30, 88), GOLD)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w * K - 1, h * K - 1), outline=GOLD_D, width=K)
    return down(im, w, h)


def main():
    os.makedirs(OUT, exist_ok=True)
    for fn in (ashlar, lead, setts, banded, win_nus, win_kasr, win_kap, win_grille, fanlight, guilloche, garland, lattice,
               band_inscription, band_arcade, soffit, clock, railing, flowers, brick):
        fn()
    for k in ("tree", "vase", "scroll"):
        relief(k)
    put("flag", down(flag(), 102, 68))
    put("tugra", down(tugra(), 48, 48))
    put("plaque_kap", plaque_kap())
    put("plaque_nus", plaque_nus())
    put("kitabe_kap", kitabe_kap())
    put("kitabe_nus", kitabe_nus())
    img, rects = pack()
    img.save(os.path.join(OUT, "slot8.png"))
    with open(os.path.join(OUT, "rects.json"), "w", encoding="utf-8") as f:
        json.dump(rects, f, indent=1)
    print("atlas slot8:", len(rects), "images")


if __name__ == "__main__":
    main()
