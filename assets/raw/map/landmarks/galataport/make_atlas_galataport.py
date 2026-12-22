# Atlas slot 13 (Galataport): the official GALATAPORT İSTANBUL logo in white (vertex colour tints it), the red cube's
# lettering, small names (white on transparent) and two opaque panels (exhibition poster, directory pylon). Run with
# system Python (Pillow):  python -I make_atlas_galataport.py
# Rects are (x, y, w, h) from the slot's top-left and are mirrored in build_galataport.py (RECT).
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
LOGOS = os.path.join(HERE, "refs", "galataport", "logos")
OUT = os.path.join(HERE, "atlas", "slot13.png")
FONTS = "C:/Windows/Fonts/"
RECT = {"logo": (4, 4, 504, 160), "cube": (4, 170, 248, 122), "paket": (258, 170, 250, 40), "ship": (258, 214, 250, 36),
        "istanbul": (80, 118, 354, 46), "poster": (4, 300, 124, 208), "pylon": (134, 300, 100, 208),
        "emblem": (240, 380, 128, 128)}
WORDS = ["KAHVE", "LOKANTA", "KİTAP", "DONDURMA", "MODA", "TASARIM", "ÇİKOLATA", "BALIK"]
WORD = {w: (374 + 0, 300 + 26 * i, 134, 24) for i, w in enumerate(WORDS)}


def crop_alpha(im):
    a = np.array(im)[..., 3]
    ys, xs = np.nonzero(a > 8)
    return im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


def white(alpha):
    """Mask (L image) -> white RGBA, alpha hardened a little so thin strokes survive the 0.5 alpha test."""
    a = np.clip((np.asarray(alpha, dtype=np.float32) - 40) * 1.6, 0, 255).astype(np.uint8)
    out = np.full((*a.shape, 4), 255, dtype=np.uint8)
    out[..., 3] = a
    return Image.fromarray(out, "RGBA")


def fit(mask, w, h):
    k = min(w / mask.width, h / mask.height)
    sm = mask.resize((max(1, round(mask.width * k)), max(1, round(mask.height * k))), Image.LANCZOS)
    c = Image.new("L", (w, h), 0)
    c.paste(sm, ((w - sm.width) // 2, (h - sm.height) // 2))
    return c


def text(words, font, size, track=0):
    """One line as a tight L mask at 4x; words = [(string)] with extra tracking in px."""
    f = ImageFont.truetype(FONTS + font, size)
    x, im = 20, Image.new("L", (size * len(words) * 2, size * 2), 0)
    d = ImageDraw.Draw(im)
    for ch in words:
        d.text((x, size * 0.3), ch, font=f, fill=255)
        x += d.textlength(ch, font=f) + track
    return im.crop(im.getbbox())


slot = np.zeros((512, 512, 4), dtype=np.uint8)
slot[..., :3] = 255


def put(im, rect):
    x, y, w, h = rect
    slot[y:y + h, x:x + w] = np.array(im)


logo = crop_alpha(Image.open(os.path.join(LOGOS, "galataport_logo_white_orig.png")).convert("RGBA")).getchannel("A")
put(white(fit(logo, 504, 160)), RECT["logo"])

# the red cube: light İSTANBUL over bold MODERN, both set to the same width (ref 09)
x, y, w, h = RECT["cube"]
c = Image.new("L", (w * 4, h * 4), 0)
for word, font, yy in (("İSTANBUL", "GOTHIC.TTF", 0.0), ("MODERN", "GOTHICB.TTF", 0.53)):
    m = text(word, font, 300, 6)
    hh = int(h * 4 * (0.50 if yy == 0 else 0.42))     # İSTANBUL carries the dot of the İ
    c.paste(m.resize((w * 4 - 24, hh), Image.LANCZOS), (12, int(h * 4 * yy) + (0 if yy == 0 else 8)))
m = np.asarray(c, dtype=np.uint8)
c = Image.fromarray(np.maximum(m, np.roll(m, 5, axis=1)))   # the light weight needs a little more body
put(white(c.resize((w, h), Image.LANCZOS)), RECT["cube"])

put(white(fit(text("PAKET POSTANESİ", "GOTHICB.TTF", 160, 14), 246, 38).resize((250, 40))), RECT["paket"])
put(white(fit(text("BOSPHORUS PEARL", "GOTHICB.TTF", 160, 18), 246, 34).resize((250, 36))), RECT["ship"])
masks = {wd: text(wd, "GOTHICB.TTF", 120, 14) for wd in WORD}
kw = min(130 / max(m.width for m in masks.values()), 23 / max(m.height for m in masks.values()))   # one letter size
for wd, r in WORD.items():
    m = masks[wd].resize((round(masks[wd].width * kw), round(masks[wd].height * kw)), Image.LANCZOS)
    c = Image.new("L", (r[2], r[3]), 0)
    c.paste(m, ((r[2] - m.width) // 2, (r[3] - m.height) // 2))
    put(white(c), r)

# exhibition poster: a mosaic of triangles in reds, ochres, black and blue (the banner of ref 09), a white title foot
rnd = random.Random(9)
x, y, w, h = RECT["poster"]
S = 4
im = Image.new("RGB", (w * S, h * S), (236, 230, 216))
d = ImageDraw.Draw(im)
cols = [(196, 40, 36), (214, 74, 40), (232, 168, 60), (36, 34, 40), (240, 232, 214), (38, 92, 140), (150, 30, 40), (90, 140, 120)]
n, m = 6, 8
g = [[(i * w * S / n + (rnd.uniform(-20, 20) if 0 < i < n else 0), j * h * S * 0.8 / m + (rnd.uniform(-20, 20) if 0 < j < m else 0))
      for i in range(n + 1)] for j in range(m + 1)]
last = None
for j in range(m):
    for i in range(n):
        a, b, c1, e = g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]
        for tri in ((a, b, c1), (a, c1, e)) if (i + j) % 2 else ((a, b, e), (b, c1, e)):
            k = rnd.choice([q for q in cols if q != last])
            last = k
            d.polygon(tri, fill=k)
d.rectangle((0, h * S * 0.8, w * S, h * S), fill=(196, 34, 40))
t = text("SERGİ", "GOTHICB.TTF", 120, 8).resize((int(w * S * 0.72), int(h * S * 0.1)), Image.LANCZOS)
im.paste((255, 255, 255), (int(w * S * 0.14), int(h * S * 0.85)), t)
put(im.resize((w, h), Image.LANCZOS).convert("RGBA"), RECT["poster"])

# directory pylon (ref 03): concrete head with the logo, dark panel with white lines
x, y, w, h = RECT["pylon"]
im = Image.new("RGB", (w * S, h * S), (52, 56, 62))
d = ImageDraw.Draw(im)
d.rectangle((0, 0, w * S, h * S * 0.24), fill=(176, 176, 172))
lg = fit(logo, int(w * S * 0.86), int(h * S * 0.16))
im.paste((30, 40, 52), (int(w * S * 0.07), int(h * S * 0.04)), lg)
f = ImageFont.truetype(FONTS + "GOTHICB.TTF", 38)
for i, line in enumerate(("↑", "BLOKLAR", "SAAT KULESİ", "İSKELE", "OTOPARK", "", "←", "TERMİNAL", "MÜZE")):
    if line in ("↑", "←"):
        yy = h * S * (0.29 + 0.075 * i) + 16
        d.line((30, yy, 90, yy), fill=(255, 255, 255), width=8)
        d.polygon([(30, yy - 18), (30, yy + 18), (6, yy)], fill=(255, 255, 255))
    else:
        d.text((24, h * S * (0.29 + 0.075 * i)), line, font=f, fill=(240, 240, 236))
put(im.resize((w, h), Image.LANCZOS).convert("RGBA"), RECT["pylon"])

# funnel emblem: a white ring with a pearl over two waves
x, y, w, h = RECT["emblem"]
im = Image.new("L", (w * S, h * S), 0)
d = ImageDraw.Draw(im)
q = w * S
d.ellipse((12, 12, q - 12, q - 12), fill=255)
d.ellipse((52, 52, q - 52, q - 52), fill=0)
d.ellipse((q * 0.34, q * 0.22, q * 0.66, q * 0.54), fill=255)
for yy in (0.62, 0.74):
    pts = [(q * (0.2 + 0.6 * i / 30), q * yy + 14 * np.sin(i / 30 * 4 * np.pi)) for i in range(31)]
    d.line(pts, fill=255, width=26)
put(white(im.resize((w, h), Image.LANCZOS)), RECT["emblem"])

Image.fromarray(slot, "RGBA").save(OUT)
print("slot13 ->", OUT)
