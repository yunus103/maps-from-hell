# kit2 atlas (2048 x 1024 RGBA + emission mask): sanayi / çarşı / sahil words and icons (rendered with the
# sign-atlas Workbench pipeline), plus numpy-painted corrugated metal, roll-up shutter, garage interior,
# graffiti, posters, chain-link, LOD facade tiles and hanging goods. Layout: kit_lib.K2 / ICONS2 / WORDS2.
import bpy, math, os
import numpy as np
from kit_lib import (AW2, AH2, ICONS2, WORDS2, WORD2_W, WORD2_H, K2, icon2_cell, word2_cell, hex3, smooth,
                     pnoise, save_png)
import sign_atlas
from sign_atlas import Atlas, WOOD, GOLD

ICON2_BG = {"tyre": 0xf8c628, "wrench": 0xe8eef2, "car": 0x3a72c0, "ferry": 0x92d4ec, "carpet": 0xf6e8c8,
            "spice": 0xf6e8c8, "ring": 0x22262c, "boot": 0xe9d6b4}
WORD2_STYLE = {  # bg, text, frame
    "OTO TAMİR": (0xfbf7ee, 0xd0302a, 0x2a2a30), "GARAJ": (0x2f6cc4, 0xfffaf0, 0x2a2a30),
    "GALERİ": (0xd0302a, 0xfffaf0, 0x2a2a30), "LASTİKÇİ": (0xf8c628, 0x22262c, 0x2a2a30),
    "KAPORTA": (0xfbf7ee, 0x1f4a90, 0x2a2a30), "BOYA": (0x2d8c4a, 0xfffaf0, 0x2a2a30),
    "YEDEK PARÇA": (0xf4893a, 0x1c2a44, 0x2a2a30), "İSKELE": (0x1f3a6e, 0xfffaf0, 0xd9b45a),
    "BAHARAT": (0xd8962c, 0x5a1e14, WOOD), "HALI": (0x8e2a26, 0xf0d070, WOOD), "BERBER": (0xfbf7ee, 0x1f3a6e, WOOD),
    "KUYUMCU": (0x22262c, 0xe8c25a, GOLD), "KUNDURACI": (0x6a4024, 0xf6e8c8, WOOD), "BİLET": (0x2f6cc4, 0xfffaf0, 0xfbf7ee),
    "KAYNAK": (0x22262c, 0xf8c628, 0x2a2a30), "SANAYİ": (0xa8b0b4, 0x1c2a44, 0x2a2a30),
}


def draw_icon2(A, name):
    W, H = 256, 160
    A.rect(3, 3, W - 6, H - 6, WOOD if name not in ("tyre", "wrench", "car") else 0x2a2a30)
    A.rect(13, 13, W - 26, H - 26, GOLD if name not in ("tyre", "wrench", "car") else 0xd8dde2)
    A.rect(16, 16, W - 32, H - 32, ICON2_BG[name])
    cx, cy = W / 2, H / 2
    if name == "tyre":
        A.circ(cx, cy, 58, 0x22262c)
        for i in range(16):
            a = i * math.pi / 8
            A.rect(cx + 56 * math.cos(a) - 5, cy + 56 * math.sin(a) - 5, 10, 10, 0x22262c, math.degrees(a))
        A.circ(cx, cy, 32, 0xb8c0c8)
        A.circ(cx, cy, 12, 0x5a6068)
        for i in range(5):
            a = i * 2 * math.pi / 5
            A.circ(cx + 21 * math.cos(a), cy + 21 * math.sin(a), 4, 0x5a6068)
    elif name == "wrench":
        A.rect(cx - 70, cy - 9, 140, 18, 0x5a6068, 35)
        for s in (-1, 1):
            x, y = cx + s * 58 * math.cos(math.radians(35)), cy + s * 58 * math.sin(math.radians(35))
            A.circ(x, y, 22, 0x5a6068)
            A.rect(x - 9 + s * 8, y - 9 + s * 6, 18, 18, ICON2_BG[name], 35)
        A.rect(cx - 70, cy - 4, 140, 6, 0x8a9098, 35)
    elif name == "car":
        A.poly([(46, 54), (210, 54), (214, 84), (170, 88), (150, 116), (96, 116), (78, 88), (42, 84)], 0xd0302a)
        A.poly([(100, 90), (124, 90), (124, 110), (102, 110)], 0x9fd4ff)
        A.poly([(130, 90), (156, 90), (144, 110), (130, 110)], 0x9fd4ff)
        for x in (82, 176):
            A.circ(x, 54, 20, 0x22262c)
            A.circ(x, 54, 8, 0xb8c0c8)
        A.rect(200, 70, 10, 8, 0xf8d440)
    elif name == "ferry":
        A.rect(16, 16, W - 32, 34, 0x2a7ec0)
        A.poly([(40, 44), (216, 44), (200, 70), (56, 70)], 0xfbf7ee)
        A.rect(56, 66, 144, 8, 0x1f3a6e)
        A.poly([(72, 74), (184, 74), (184, 100), (72, 100)], 0xfbf7ee)
        for x in range(80, 180, 16):
            A.rect(x, 82, 10, 10, 0x2a4a6e)
        A.rect(118, 100, 20, 26, 0xfbf7ee)
        A.rect(118, 120, 20, 6, 0xd0302a)
    elif name == "carpet":
        A.rect(64, 30, 128, 100, 0x8e2a26)
        A.rect(72, 38, 112, 84, 0x1f3a6e)
        A.rect(80, 46, 96, 68, 0xb8402e)
        A.poly([(128, 54), (162, 80), (128, 106), (94, 80)], 0xf0d070)
        A.poly([(128, 66), (146, 80), (128, 94), (110, 80)], 0x1f3a6e)
        for x in range(64, 194, 8):
            A.rect(x, 24, 3, 6, 0xf6e8c8)
            A.rect(x, 130, 3, 6, 0xf6e8c8)
    elif name == "spice":
        for x, c in ((78, 0xd0302a), (128, 0xf0a020), (178, 0x7a4a2a)):
            A.poly([(x - 34, 38), (x + 34, 38), (x + 30, 60), (x - 30, 60)], 0x8a5a34)
            A.poly([(x - 30, 60), (x + 30, 60), (x + 6, 104), (x - 6, 104)], c)
            A.circ(x, 102, 7, c)
    elif name == "ring":
        A.ring(cx, cy - 10, 26, 36, 0xe8c25a)
        A.poly([(cx - 16, cy + 26), (cx + 16, cy + 26), (cx + 24, cy + 40), (cx, cy + 58), (cx - 24, cy + 40)], 0x9fe0ff)
        A.poly([(cx - 8, cy + 30), (cx + 8, cy + 30), (cx, cy + 52)], 0xe8f8ff)
    elif name == "boot":
        A.poly([(84, 34), (196, 34), (198, 52), (180, 64), (132, 70), (126, 126), (84, 126)], 0x6a3a1e)
        A.rect(80, 30, 120, 8, 0x22262c)
        A.rect(84, 118, 46, 10, 0x8a5a34)
        for y in range(80, 118, 10):
            A.rect(116, y, 14, 3, 0xf6e8c8)


def draw_word2(A, word):
    bg, fg, fr = WORD2_STYLE[word]
    W, H = WORD2_W, WORD2_H
    A.rect(1, 1, W - 2, H - 2, fr)
    A.rect(6, 6, W - 12, H - 12, bg)
    A.rect(12, 11, W - 24, 3, fg)
    A.rect(12, H - 14, W - 24, 3, fg)
    A.text(word, W / 2, H / 2, W - 60, H - 26, fg)


GRAFFITI = {"graffiti_a": ("SOKAK", r"C:\Windows\Fonts\BAUHS93.TTF", 0xf4a2ac, 0xf8c628, 0x2f6cc4),
            "graffiti_b": ("MAHALLE", r"C:\Windows\Fonts\JOKERMAN.TTF", 0x6ad0e0, 0x2fa458, 0xd0302a)}
KEY = 0xff00ff


def draw_graffiti(A, word, font, fill, fill2, shade):
    # Tag on a magenta key (keyed to alpha afterwards): drop shadow, dark outline, two-tone fill, shine.
    w, h = 384, 192
    A.rect(0, 0, w, h, KEY)
    if os.path.exists(font):
        A.font = bpy.data.fonts.load(font, check_existing=True)
    cx, cy, mw, mh = w / 2, h / 2, w - 40, h - 60
    A.text(word, cx + 8, cy - 8, mw, mh, shade)
    for i in range(12):
        a = 2 * math.pi * i / 12
        A.text(word, cx + 6 * math.cos(a), cy + 6 * math.sin(a), mw, mh, 0x1a1a1e)
    A.text(word, cx, cy, mw, mh, fill2)
    A.text(word, cx, cy + 4, mw, mh, fill)
    for x, y in ((40, 150), (330, 40), (300, 160)):
        A.poly([(x, y - 12), (x + 3, y - 3), (x + 12, y), (x + 3, y + 3), (x, y + 12), (x - 3, y + 3), (x - 12, y), (x - 3, y - 3)], 0xfffaf0)


def render_signs(path):
    A = Atlas(path)
    font = A.font
    for name, (word, f, c1, c2, c3) in GRAFFITI.items():
        A.ox, A.oy = K2[name][:2]
        draw_graffiti(A, word, f, c1, c2, c3)
    A.font = font
    for n in ICONS2:
        A.ox, A.oy = icon2_cell(n)
        draw_icon2(A, n)
    for w in WORDS2:
        A.ox, A.oy = word2_cell(w)
        draw_word2(A, w)
    A.render()
    sc = A.sc
    for o in list(sc.collection.objects):
        d = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if isinstance(d, bpy.types.Mesh):
            bpy.data.meshes.remove(d)
        elif isinstance(d, bpy.types.Curve):
            bpy.data.curves.remove(d)
    bpy.data.scenes.remove(sc)
    for m in sign_atlas._mats.values():
        bpy.data.materials.remove(m)
    sign_atlas._mats.clear()
    im = bpy.data.images.load(path)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px.reshape(h, w, 4)[..., :3].astype(float)


# ---------------------------------------------------------------- painters (arrays are [y, x], y up)
def corrugated(rng, n, base, kind):
    x = (np.arange(n) + 0.5) / n
    y = (np.arange(n) + 0.5) / n
    rib = np.sin(x * 2 * np.pi * 16)                      # 16 ribs per 2 m tile
    sh = 0.84 + 0.16 * rib + 0.1 * np.clip(np.sin(x * 2 * np.pi * 16 + 0.9), 0, 1) ** 6
    img = np.broadcast_to(base * sh[None, :, None], (n, n, 3)).copy()
    nz = pnoise(n, 0.09, rng)
    img *= (1 + 0.07 * nz)[..., None]
    if kind == "galv":   # spangle mottling
        img *= (1 + 0.06 * pnoise(n, 0.02, rng))[..., None]
    streak_w = (0.5 + 0.5 * np.sin(x * 2 * np.pi * 3 + 1.3)) * (0.5 + 0.5 * np.sin(x * 2 * np.pi * 7 + 0.4))
    rust = hex3(0x8a4a24)
    amt = {"rust": 0.55, "blue": 0.22, "green": 0.22, "galv": 0.16}[kind]
    k = (streak_w[None, :] ** 3 * (0.4 + 0.6 * smooth(0.2, 1.0, 1 - y)[:, None]) + 0.35 * np.clip(nz, 0, 1)) * amt
    img = img * (1 - k[..., None]) + rust * sh[None, :, None] * k[..., None]
    for fy in (0.1, 0.6):     # fastener rows
        r = slice(int(fy * n), int(fy * n) + 2)
        img[r] *= np.where(np.sin(x * 2 * np.pi * 8) > 0.9, 0.55, 1.0)[None, :, None]
    return np.clip(img, 0, 1)


def kepenk(rng, n):
    y = (np.arange(n) + 0.5) / n
    sl = np.sin(y * 2 * np.pi * 18)
    sh = 0.82 + 0.13 * sl + 0.1 * np.clip(np.sin(y * 2 * np.pi * 18 + 1.0), 0, 1) ** 8
    img = np.broadcast_to(hex3(0xb4b8ba) * sh[:, None, None], (n, n, 3)).copy()
    img *= (1 + 0.05 * pnoise(n, 0.08, rng))[..., None]
    img *= (0.72 + 0.28 * smooth(0.0, 0.25, y))[:, None, None]      # road dirt at the bottom
    img[:10] = hex3(0x5a5e62)                                       # bottom rail + lock
    img[10:16, n // 2 - 10:n // 2 + 10] = hex3(0x3a3a3e)
    return np.clip(img, 0, 1)


def garage_interior(rng, w, h):
    t = ((np.arange(h) + 0.5) / h)[:, None]
    img = np.broadcast_to(hex3(0x8c8a84) * (0.55 + 0.35 * t)[..., None], (h, w, 3)).copy()
    emi = np.zeros((h, w, 3))
    Y, X = np.mgrid[0:h, 0:w]
    img[: int(0.16 * h)] = hex3(0x4a4844)                                   # oily floor
    img[int(0.16 * h):int(0.18 * h)] = hex3(0x2e2c2a)
    img[int(0.6 * h):int(0.62 * h)] = hex3(0xd8c440)                         # safety stripe
    # pegboard with tool silhouettes
    x0, x1, y0, y1 = int(0.05 * w), int(0.3 * w), int(0.35 * h), int(0.85 * h)
    img[y0:y1, x0:x1] = hex3(0xb8925a)
    for i in range(14):
        tx, ty = rng.integers(x0 + 6, x1 - 10), rng.integers(y0 + 8, y1 - 30)
        img[ty:ty + rng.integers(18, 34), tx:tx + 4] = hex3(0x30343a)
        img[ty + 16:ty + 22, tx - 3:tx + 7] = hex3(0xc03028) if i % 3 == 0 else hex3(0x30343a)
    # two-post lift with a car raised on it
    for px in (0.38, 0.72):
        img[int(0.16 * h):int(0.92 * h), int(px * w):int(px * w) + 10] = hex3(0x2f6cc4)
    cy0, cy1, cx0, cx1 = int(0.55 * h), int(0.72 * h), int(0.4 * w), int(0.72 * w)
    img[cy0:cy1, cx0:cx1] = hex3(0xd0402e)
    img[cy1:int(0.82 * h), cx0 + 30:cx1 - 40] = hex3(0xb03424)
    img[cy1 + 4:int(0.8 * h), cx0 + 40:cx0 + 80] = hex3(0x6a8aa8)
    img[cy1 + 4:int(0.8 * h), cx0 + 86:cx1 - 50] = hex3(0x6a8aa8)
    for wx in (cx0 + 26, cx1 - 26):
        m = ((X - wx) / 16) ** 2 + ((Y - cy0) / 16) ** 2 < 1
        img[m] = hex3(0x1e1e22)
    img[int(0.16 * h):cy0, int(0.55 * w):int(0.57 * w)] = hex3(0x3a3a3e)   # lift arm column
    # tyre stacks on the right
    for k, bx in enumerate((0.8, 0.9)):
        for j in range(5 - k):
            cx_, cy_ = int(bx * w), int((0.2 + 0.075 * j) * h)
            m = ((X - cx_) / 22) ** 2 + ((Y - cy_) / 9) ** 2 < 1
            img[m] = hex3(0x1e1e22) * (1.0 + 0.15 * (j % 2))
    # workbench + oil drum
    img[int(0.16 * h):int(0.32 * h), int(0.06 * w):int(0.3 * w)] = hex3(0x5a3a22)
    img[int(0.3 * h):int(0.33 * h), int(0.05 * w):int(0.31 * w)] = hex3(0x7a5432)
    img[int(0.16 * h):int(0.42 * h), int(0.32 * w):int(0.36 * w)] = hex3(0x2f6cc4)
    # fluorescent tube
    img[int(0.94 * h):int(0.965 * h), int(0.2 * w):int(0.8 * w)] = hex3(0xf4fbff)
    emi += np.clip(img * 0.9, 0, 1) * (np.array([0.85, 0.95, 1.0]) * (0.35 + 0.65 * t)[..., None])
    emi[int(0.94 * h):int(0.965 * h), int(0.2 * w):int(0.8 * w)] = 1.0
    img *= (1 + 0.05 * pnoise(max(h, w), 0.05, rng)[:h, :w])[..., None]
    return np.clip(img, 0, 1), np.clip(emi, 0, 1)


def poster(rng, w, h, k):
    pal = [(0xf8c628, 0xd0302a, 0x1c2a44), (0x2f6cc4, 0xfbf7ee, 0xf8c628), (0xfbf7ee, 0x2d8c4a, 0x22262c),
           (0xd0302a, 0xfbf7ee, 0x22262c)][k]
    img = np.broadcast_to(hex3(pal[0]), (h, w, 3)).copy()
    Y, X = np.mgrid[0:h, 0:w]
    if k % 2 == 0:
        m = ((X - w / 2) / (w * 0.32)) ** 2 + ((Y - h * 0.6) / (w * 0.32)) ** 2 < 1
        img[m] = hex3(pal[1])
    else:
        img[int(h * 0.45):int(h * 0.85), 8:w - 8] = hex3(pal[1])
    img[int(h * 0.86):int(h * 0.94), 10:w - 10] = hex3(pal[2])
    for i, yy in enumerate((0.3, 0.22, 0.14)):
        img[int(h * yy):int(h * yy) + 5, 12:w - 12 - i * 14] = hex3(pal[2])
    img *= (0.9 + 0.1 * smooth(0, 1, Y / h))[..., None]
    a = np.ones((h, w))
    edge = rng.integers(0, 6, size=w)
    a[Y < edge[None, :]] = 0
    a[Y > h - 1 - rng.integers(0, 4, size=w)[None, :]] = 0
    tear = (X > w * 0.55) & (Y < (X - w * 0.55) * 1.6 + rng.integers(0, 4, size=(h, w)))
    img[tear] = hex3(0xece4d2)
    if k == 3:
        a[tear] = 0
    return np.clip(img, 0, 1), a


def chainlink(n):
    Y, X = np.mgrid[0:n, 0:n] + 0.5
    p = n / 8   # 8 diamonds per metre-tile edge
    d1 = np.abs(((X + Y) / p) % 1 - 0.5)
    d2 = np.abs(((X - Y) / p) % 1 - 0.5)
    m = (d1 > 0.44) | (d2 > 0.44)
    img = np.broadcast_to(hex3(0xb8bec4), (n, n, 3)).copy()
    img *= (0.8 + 0.2 * (d1 > 0.47))[..., None]
    return img, m.astype(float)


def lod_tile(rng, w, h, floors, kind):
    # Painted facade for far LOD blocks: neutral wall (tinted by vertex colour), 4 bays per tile.
    img = np.ones((h, w, 3)) * 0.93
    emi = np.zeros((h, w, 3))
    bw, fh = w // 4, h // floors
    t = (np.arange(h) % fh) / fh
    img *= (0.88 + 0.12 * t)[:, None, None]
    for f in range(floors):
        y0 = f * fh
        img[y0:y0 + 4] *= 0.78                               # floor band shadow
        for b in range(4):
            x0 = b * bw
            if kind == "gf":
                if b == 1:      # door
                    img[y0 + 4:y0 + int(fh * 0.72), x0 + 40:x0 + 88] = hex3(0x5a3220)
                    img[y0 + 4:y0 + int(fh * 0.72), x0 + 36:x0 + 40] = 0.98
                    img[y0 + 4:y0 + int(fh * 0.72), x0 + 88:x0 + 92] = 0.98
                    continue
                if b == 2 and rng.random() < 0.7:   # shop window + striped awning
                    img[y0 + 14:y0 + int(fh * 0.62), x0 + 10:x0 + bw - 10] = hex3(0x6a5a48)
                    emi[y0 + 14:y0 + int(fh * 0.62), x0 + 10:x0 + bw - 10] = hex3(0xffcb88) * 0.8
                    for i in range(0, bw - 20, 12):
                        img[y0 + int(fh * 0.64):y0 + int(fh * 0.78), x0 + 10 + i:x0 + 16 + i] = hex3(0xdc3c30)
                        img[y0 + int(fh * 0.64):y0 + int(fh * 0.78), x0 + 16 + i:x0 + 22 + i] = 0.98
                    continue
                wy0, wy1 = y0 + int(fh * 0.3), y0 + int(fh * 0.72)
            else:
                wy0, wy1 = y0 + int(fh * 0.22), y0 + int(fh * 0.8)
            wx0, wx1 = x0 + 38, x0 + bw - 38
            img[wy0 - 4:wy1 + 6, wx0 - 6:wx1 + 6] = 0.99                    # surround
            img[wy0 - 7:wy0 - 3, wx0 - 9:wx1 + 9] = 0.75                    # sill shadow
            lit = rng.random() < 0.38
            g = hex3(0x2c4a62) if not lit else hex3(0x7a6a50)
            img[wy0:wy1, wx0:wx1] = g
            img[wy0 + (wy1 - wy0) // 2:wy1, wx0:wx1] *= 1.25
            img[wy0:wy1, (wx0 + wx1) // 2 - 1:(wx0 + wx1) // 2 + 2] = 0.95
            if lit:
                emi[wy0:wy1, wx0:wx1] = hex3((0xffb257, 0xff9c6a, 0xffd890)[rng.integers(0, 3)]) * 0.9
            sh = rng.random()
            if kind == "b" and sh < 0.55 or kind == "a" and sh < 0.2:   # shutters, some closed
                c = hex3((0x2f7a4c, 0x8a5230, 0x3a6aa8)[rng.integers(0, 3)])
                if rng.random() < 0.4:
                    img[wy0:wy1, wx0:wx1] = c
                    emi[wy0:wy1, wx0:wx1] = 0
                else:
                    img[wy0:wy1, wx0 - 26:wx0 - 6] = c
                    img[wy0:wy1, wx1 + 6:wx1 + 26] = c
            if kind == "b" and f == 0 and b % 2 == 0:                   # small balcony slab + rail
                img[wy0 - 10:wy0 - 4, x0 + 20:x0 + bw - 20] = 0.6
                for xx in range(x0 + 22, x0 + bw - 20, 7):
                    img[wy0 - 4:wy0 + 20, xx:xx + 2] = 0.25
                img[wy0 + 18:wy0 + 21, x0 + 20:x0 + bw - 20] = 0.25
    img *= (1 + 0.03 * pnoise(max(h, w), 0.1, rng)[:h, :w])[..., None]
    return np.clip(img, 0, 1), np.clip(emi, 0, 1)


def carpets(rng, w, h):
    img = np.zeros((h, w, 3))
    a = np.zeros((h, w))
    n = 5
    cw = w // n
    pals = [(0x8e2a26, 0x1f3a6e, 0xf0d070), (0x1f3a6e, 0xb8402e, 0xf6e8c8), (0xb85a2a, 0x2a5a3a, 0xf0d070),
            (0x6a2a4a, 0xd8962c, 0xf6e8c8), (0xa8302a, 0xf6e8c8, 0x1f3a6e)]
    for i in range(n):
        c0, c1, c2 = (hex3(c) for c in pals[i])
        x0, x1 = i * cw + 6, (i + 1) * cw - 6
        y0, y1 = 4, h - 2
        img[y0:y1, x0:x1] = c0
        img[y0 + 6:y1 - 6, x0 + 6:x1 - 6] = c1
        img[y0 + 10:y1 - 10, x0 + 10:x1 - 10] = c0
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        Y, X = np.mgrid[0:h, 0:w]
        m = (np.abs(X - cx) / ((x1 - x0) * 0.3) + np.abs(Y - cy) / ((y1 - y0) * 0.28)) < 1
        img[m] = c2
        m2 = (np.abs(X - cx) / ((x1 - x0) * 0.15) + np.abs(Y - cy) / ((y1 - y0) * 0.14)) < 1
        img[m2] = c1
        a[y0:y1, x0:x1] = 1
        a[0:y0, x0:x1:3] = 1          # fringe
        img[0:y0, x0:x1] = hex3(0xf6e8c8)
    img *= (1 + 0.06 * pnoise(w, 0.06, rng)[:h, :w])[..., None]
    return np.clip(img, 0, 1), a


def bags(rng, w, h):
    img = np.zeros((h, w, 3))
    a = np.zeros((h, w))
    Y, X = np.mgrid[0:h, 0:w]
    cols = [0x8a5230, 0xd0302a, 0x2a2a30, 0xc8894c, 0x2f6cc4, 0x6a4024]
    for i in range(6):
        cx = (i + 0.5) * w / 6
        c = hex3(cols[i])
        body = (np.abs(X - cx) < 15) & (Y > 18) & (Y < 70 + (i % 2) * 20)
        handle = (np.abs(np.hypot(X - cx, Y - 82 - (i % 2) * 20) - 9) < 2.5) & (Y > 70 + (i % 2) * 20)
        img[body] = c * (0.85 + 0.15 * (Y[body] / h))[..., None]
        img[handle] = c * 0.7
        a[body | handle] = 1
        img[(np.abs(X - cx) < 15) & (np.abs(Y - 50) < 2) & body] = hex3(0xe8c25a)
    hook = (Y > h - 12)
    a[hook & (X % (w // 6) == w // 12)] = 1
    return img, a


def lamps(rng, w, h):
    img = np.zeros((h, w, 3))
    emi = np.zeros((h, w, 3))
    a = np.zeros((h, w))
    Y, X = np.mgrid[0:h, 0:w]
    cols = [0xd0302a, 0x2f6cc4, 0xf8c628, 0x2fa458, 0x9c6ac8]
    for i in range(5):
        cx, cy, r = (i + 0.5) * w / 5, 40 + (i % 2) * 18, 20 - (i % 3) * 2
        g = np.hypot(X - cx, (Y - cy) * 1.1) < r
        mos = ((X // 4 + Y // 4) % 3 == 0)
        c = hex3(cols[i])
        img[g] = c
        img[g & mos] = hex3(cols[(i + 2) % 5])
        img[g & (Y > cy + r * 0.55)] = hex3(0xe8c25a)
        chain = (np.abs(X - cx) < 1.2) & (Y > cy + r) & (Y < h)
        img[chain] = hex3(0xb08a3a)
        cap = (np.abs(X - cx) < 5) & (Y > cy - r - 6) & (Y < cy - r + 2)
        img[cap] = hex3(0xb08a3a)
        a[g | chain | cap] = 1
        emi[g] = np.clip(img[g] * 1.3, 0, 1)
    return img, emi, a


def durak(w, h):
    # İETT stop plate: blue field with a white bus pictogram over a white panel of route-number rows.
    img = np.broadcast_to(hex3(0xfbf7ee), (h, w, 3)).copy()
    Y, X = np.mgrid[0:h, 0:w]
    top = Y < h * 0.56
    img[top] = hex3(0x1f5fb4)
    img[(Y >= h * 0.56) & (Y < h * 0.56 + 6)] = hex3(0xd0302a)
    # bus front: rounded body, windscreen, wheels, headlights
    cx, y0, y1, bw = w / 2, 16, 92, 34
    body = (np.abs(X - cx) < bw) & (Y > y0) & (Y < y1)
    corner = ((np.abs(X - cx) > bw - 8) & (Y < y0 + 8)) & ~(np.hypot(np.abs(X - cx) - (bw - 8), Y - (y0 + 8)) < 8)
    img[body & ~corner] = hex3(0xfbf7ee)
    img[(np.abs(X - cx) < bw - 7) & (Y > y0 + 12) & (Y < y0 + 44)] = hex3(0x1f5fb4)
    img[(np.abs(X - cx) < bw - 2) & (Y > y0 + 3) & (Y < y0 + 8)] = hex3(0x1f5fb4)
    for sx in (-1, 1):
        img[np.hypot(X - (cx + sx * (bw - 12)), Y - (y1 - 14)) < 5] = hex3(0xf8c628)
        img[(np.abs(X - (cx + sx * (bw - 9))) < 6) & (Y >= y1) & (Y < y1 + 12)] = hex3(0xfbf7ee)
    # route rows: number chip + text bars
    for i in range(4):
        yy = int(h * 0.56) + 18 + i * 19
        img[(Y > yy) & (Y < yy + 11) & (X > 10) & (X < 38)] = hex3((0xd0302a, 0x1f5fb4, 0x2d8c4a, 0x22262c)[i])
        img[(Y > yy + 2) & (Y < yy + 9) & (X > 44) & (X < 44 + 40 + (i * 23) % 36)] = hex3(0x3a3e46)
    img[(X < 3) | (X >= w - 3) | (Y < 3) | (Y >= h - 3)] = hex3(0x9aa2aa)
    return img


def build_kit2(path_col, path_emit, tmp_signs):
    rng = np.random.default_rng(23)
    img = np.zeros((AH2, AW2, 3))
    emi = np.zeros((AH2, AW2, 3))
    alpha = np.ones((AH2, AW2))
    sg = render_signs(tmp_signs)                              # 1024 x 1024, cells in y 0..832
    img[0:832, 0:1024] = sg[0:832, 0:1024]
    emi[0:832, 0:1024] = sg[0:832, 0:1024] * 0.35

    def put(name, arr, a=None, e=None):
        x, y, w, h = K2[name]
        img[y:y + h, x:x + w] = arr
        if a is not None:
            alpha[y:y + h, x:x + w] = a
        if e is not None:
            emi[y:y + h, x:x + w] = e
    for nm, base, kind in (("corr_blue", 0x7a9cb4, "blue"), ("corr_rust", 0xa65a32, "rust"),
                           ("corr_galv", 0xb4bcc0, "galv"), ("corr_green", 0x6a9468, "green")):
        put(nm, corrugated(rng, 256, hex3(base), kind))
    put("kepenk", kepenk(rng, 256))
    c, e = garage_interior(rng, 512, 256)
    put("int_garage", c, e=e)
    for nm, (_, _, c1, _, _) in GRAFFITI.items():
        x, y, w, h = K2[nm]
        c = sg[y:y + h, x:x + w].copy()
        a = ((np.minimum(c[..., 0], c[..., 2]) - c[..., 1]) < 0.3).astype(float)
        for xx in np.nonzero(rng.random(w) < 0.025)[0]:    # paint drips under the letters
            col = np.nonzero(a[:, xx] > 0)[0]
            if len(col):
                yb, L = col.min(), rng.integers(8, 34)
                c[max(0, yb - L):yb, xx:xx + 2] = hex3(c1)
                a[max(0, yb - L):yb, xx:xx + 2] = 1
        put(nm, c, a)
    put("chainlink", *chainlink(128))
    put("durak", durak(128, 192), np.ones((192, 128)), durak(128, 192) * 0.25)
    for k in range(4):
        put(f"poster_{k}", *poster(rng, 96, 128, k))
    for nm, kind, fl in (("lod_up_a", "a", 2), ("lod_up_b", "b", 2), ("lod_gf_a", "gf", 1), ("lod_gf_b", "gf", 1)):
        c, e = lod_tile(rng, K2[nm][2], K2[nm][3], fl, kind)
        put(nm, c, e=e)
    put("carpets", *carpets(rng, 512, 128))
    put("bags", *bags(rng, 256, 128))
    c, e, a = lamps(rng, 256, 128)
    put("lamps", c, a, e)
    save_png(img, path_col, alpha)
    save_png(emi, path_emit)
