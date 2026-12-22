# Atlas slot 9 (MSGSÜ): the university logo glyph (real image, recoloured to the official navy), a Turkish flag,
# the university's own flag, a cast-iron railing panel, the İETT stop plate, two mast banners (white and navy) and the
# carved history lines of the gate wall (refs/msgsu/07_gate_marble_lettering.jpg). Run with system Python:
#   python -I assets/raw/map/landmarks/msgsu/make_atlas.py
# Writes atlas/slot9.png (512 x 512 RGBA). The rects below are mirrored in build_msgsu.py (RECT).
import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(HERE, "refs", "msgsu")
OUT = os.path.join(HERE, "atlas", "slot9.png")
NAVY = (6, 3, 141)
FONT_B = "C:/Windows/Fonts/segoeuib.ttf"
FONT_A = "C:/Windows/Fonts/arialbd.ttf"

RECT = {"logo": (4, 4, 248, 162), "flag": (260, 4, 126, 84), "uniflag": (390, 4, 118, 79), "rail": (4, 174, 252, 156),
        "durak": (4, 338, 250, 150), "banner_w": (260, 92, 118, 354), "banner_n": (384, 92, 118, 354),
        "history": (260, 452, 248, 56)}
FONT_S = "C:/Windows/Fonts/timesbd.ttf"


def glyph(size, ink=NAVY):
    src = Image.open(os.path.join(REFS, "logo_msgsu_glyph_original.png")).convert("RGBA")
    im = Image.new("RGBA", src.size, ink + (255,))
    im.putalpha(src.getchannel("A"))
    if ink == NAVY:
        im.save(os.path.join(REFS, "logo_msgsu_glyph_navy.png"))
    return im.resize(size, Image.LANCZOS)


def turkish_flag(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (227, 10, 23, 255))
    d = ImageDraw.Draw(im)
    G = H
    cx, cy = 0.5 * G, H / 2
    r = 0.25 * G
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255))
    cx2, r2 = cx + 0.0625 * G, 0.2 * G
    d.ellipse((cx2 - r2, cy - r2, cx2 + r2, cy + r2), fill=(227, 10, 23, 255))
    sx, rs = cx2 + G / 3, 0.125 * G
    pts = []
    for i in range(10):
        ang = math.pi + i * math.pi / 5          # first point toward the hoist
        rr = rs if i % 2 == 0 else rs * 0.382
        pts.append((sx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    d.polygon(pts, fill=(255, 255, 255, 255))
    return im.resize((w, h), Image.LANCZOS)


def railing(w, h):
    """Cast-iron fence panel: bottom and top rails, bars with spear tips, a mid rail with rings."""
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ink = (24, 46, 40, 255)
    d.rectangle((0, H - 9 * k, W, H - 4 * k), fill=ink)             # bottom rail
    d.rectangle((0, 20 * k, W, 25 * k), fill=ink)                    # top rail
    d.rectangle((0, H * 0.62, W, H * 0.62 + 4 * k), fill=ink)       # mid rail
    n = 12
    for i in range(n):
        x = (i + 0.5) * W / n
        d.rectangle((x - 2.6 * k, 11 * k, x + 2.6 * k, H - 5 * k), fill=ink)
        d.polygon([(x - 6 * k, 12 * k), (x + 6 * k, 12 * k), (x, 1 * k)], fill=ink)   # spear
        if i < n - 1:
            xm = (i + 1) * W / n
            cy = H * 0.62 + 16 * k
            d.ellipse((xm - 8 * k, cy - 8 * k, xm + 8 * k, cy + 8 * k), outline=ink, width=int(2.6 * k))
    return im.resize((w, h), Image.LANCZOS)


def centred(d, txt, f, cx, cy, fill):
    bb = d.textbbox((0, 0), txt, font=f)
    d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), txt, font=f, fill=fill)


def fit(d, txt, font, size, w):
    while size > 4:
        f = ImageFont.truetype(font, size)
        bb = d.textbbox((0, 0), txt, font=f)
        if bb[2] - bb[0] <= w:
            return f
        size -= 1


def durak(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (20, 20, 20, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((6 * k, 6 * k, W - 6 * k, H - 6 * k), fill=(246, 196, 18, 255))
    ink = (20, 20, 20, 255)
    centred(d, "İETT", ImageFont.truetype(FONT_A, 34 * k), W / 2, 28 * k, ink)
    centred(d, "DURAĞI", ImageFont.truetype(FONT_A, 34 * k), W / 2, 68 * k, ink)
    d.rectangle((60 * k, 90 * k, W - 60 * k, 93 * k), fill=ink)
    centred(d, "MİMAR SİNAN ÜNİVERSİTESİ", fit(d, "MİMAR SİNAN ÜNİVERSİTESİ", FONT_A, 22 * k, W - 36 * k), W / 2, 118 * k, ink)
    return im.resize((w, h), Image.LANCZOS)


def uni_flag(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (250, 250, 250, 255))
    gw = int(W * 0.62)
    gl = glyph((gw, int(gw / 1.53)))
    im.alpha_composite(gl, ((W - gw) // 2, (H - gl.size[1]) // 2))
    return im.resize((w, h), Image.LANCZOS)


def banner(w, h, navy):
    """Tall mast banner: the owl, MSGSÜ, the school's name in small lines, a band of paint strokes at the foot."""
    k = 4
    W, H = w * k, h * k
    bg, ink = ((14, 16, 122), (252, 251, 246)) if navy else ((252, 250, 244), NAVY)
    im = Image.new("RGBA", (W, H), bg + (255,))
    d = ImageDraw.Draw(im)
    gw = int(W * 0.84)
    gl = glyph((gw, int(gw / 1.53)), ink)
    im.alpha_composite(gl, ((W - gw) // 2, int(H * 0.055)))
    centred(d, "MSGSÜ", fit(d, "MSGSÜ", FONT_B, 60 * k, W * 0.86), W / 2, H * 0.385, ink + (255,))
    for i, t in enumerate(("GÜZEL", "SANATLAR")):
        centred(d, t, fit(d, "SANATLAR", FONT_B, 40 * k, W * 0.80), W / 2, H * (0.50 + 0.062 * i), ink + (255,))
    # paint strokes, one colour each, ragged ends
    strokes = ((226, 58, 44), (248, 186, 40), (34, 150, 190), (40, 152, 92))
    r = random.Random(1883)
    y = H * 0.665
    for c in strokes:
        th = H * 0.058
        x0, x1 = W * r.uniform(0.04, 0.12), W * r.uniform(0.84, 0.96)
        n = 9
        for j in range(n):
            yy = y + th * j / n
            d.rectangle((x0 + r.uniform(-0.03, 0.03) * W, yy, x1 + r.uniform(-0.06, 0.04) * W, yy + th / n + k),
                        fill=tuple(int(max(0, min(255, q * r.uniform(0.92, 1.06)))) for q in c) + (255,))
        y += th * 1.28
    return im.resize((w, h), Image.LANCZOS)


def history(w, h):
    """The carved lower lines of the real wall, wording and dates as in refs/msgsu/07_gate_marble_lettering.jpg."""
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (44, 44, 62, 0))
    d = ImageDraw.Draw(im)
    rows = ("1982  MİMAR SİNAN ÜNİVERSİTESİ  2004", "1928 · GÜZEL SANATLAR AKADEMİSİ · 1982",
            "1883 · SANAYİ-İ NEFİSE MEKTEB-İ ÂLİSİ · 1928")
    f = fit(d, rows[2], FONT_S, 30 * k, W * 0.98)
    for i, t in enumerate(rows):
        centred(d, t, f, W / 2, H * (i + 0.5) / 3, (44, 44, 62, 255))
    return im.resize((w, h), Image.LANCZOS)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    at = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    make = {"logo": lambda w, h: glyph((w, h)), "flag": turkish_flag, "uniflag": uni_flag, "rail": railing, "durak": durak,
            "banner_w": lambda w, h: banner(w, h, False), "banner_n": lambda w, h: banner(w, h, True), "history": history}
    for key, (x, y, w, h) in RECT.items():
        at.alpha_composite(make[key](w, h), (x, y))
    at.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
