# Atlas slot 9 (MSGSÜ): the university logo glyph (real image, recoloured to the official navy), a Turkish flag,
# a cast-iron railing panel, the İETT stop plate and the full logo with the name. Run with system Python:
#   python -I assets/raw/map/landmarks/msgsu/make_atlas.py
# Writes atlas/slot9.png (512 x 512 RGBA). The rects below are mirrored in build_msgsu.py (RECT).
import math
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(HERE, "refs", "msgsu")
OUT = os.path.join(HERE, "atlas", "slot9.png")
NAVY = (6, 3, 141)
FONT_B = "C:/Windows/Fonts/segoeuib.ttf"
FONT_A = "C:/Windows/Fonts/arialbd.ttf"

RECT = {"logo": (4, 4, 248, 162), "flag": (260, 4, 246, 164), "rail": (4, 174, 252, 156),
        "fulllogo": (260, 174, 248, 104), "durak": (4, 338, 250, 150)}


def glyph(size):
    src = Image.open(os.path.join(REFS, "logo_msgsu_glyph_original.png")).convert("RGBA")
    a = src.getchannel("A")
    im = Image.new("RGBA", src.size, NAVY + (255,))
    im.putalpha(a)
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
    ink = (34, 34, 40, 255)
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


def durak(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (20, 20, 20, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((6 * k, 6 * k, W - 6 * k, H - 6 * k), fill=(246, 196, 18, 255))
    f1 = ImageFont.truetype(FONT_A, 34 * k)
    f2 = ImageFont.truetype(FONT_A, 17 * k)
    for txt, f, y in (("İETT", f1, 26), ("DURAĞI", f1, 66), ("MİMAR SİNAN ÜNİVERSİTESİ", f2, 116)):
        bb = d.textbbox((0, 0), txt, font=f)
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y * k - (bb[3] - bb[1]) / 2 - bb[1]), txt, font=f, fill=(20, 20, 20, 255))
    return im.resize((w, h), Image.LANCZOS)


def full_logo(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gh = int(H * 0.62)
    gl = glyph((int(gh * 1.53), gh))
    im.alpha_composite(gl, (0, (H - gh) // 2))
    d = ImageDraw.Draw(im)
    x0 = gl.size[0] + 6 * k
    lines = ("MİMAR SİNAN", "GÜZEL SANATLAR", "ÜNİVERSİTESİ")
    size = 40 * k
    while True:     # largest font that fits the three lines into the space right of the glyph
        f = ImageFont.truetype(FONT_B, size)
        wmax = max(d.textbbox((0, 0), t, font=f)[2] for t in lines)
        if wmax <= W - x0 - 2 * k and size * 1.12 * 3 <= H:
            break
        size -= k
    lh = H / 3
    for i, line in enumerate(lines):
        bb = d.textbbox((0, 0), line, font=f)
        d.text((x0, i * lh + (lh - (bb[3] - bb[1])) / 2 - bb[1]), line, font=f, fill=(16, 16, 22, 255))
    return im.resize((w, h), Image.LANCZOS)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    at = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    x, y, w, h = RECT["logo"]
    at.alpha_composite(glyph((w, h)), (x, y))
    x, y, w, h = RECT["flag"]
    at.alpha_composite(turkish_flag(w, h), (x, y))
    x, y, w, h = RECT["rail"]
    at.alpha_composite(railing(w, h), (x, y))
    x, y, w, h = RECT["durak"]
    at.alpha_composite(durak(w, h), (x, y))
    x, y, w, h = RECT["fulllogo"]
    at.alpha_composite(full_logo(w, h), (x, y))
    at.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
