# Atlas slot 10 (BAU): the real Bahçeşehir University logo (diamond mark and the full horizontal logo, both from
# the vector original rasterised by svg_raster.py), the flags in front of the campus (İBB, BAU, EU, Turkish) and the
# street-front dressing: pier banners, library shelves, event posters, shop signs, café menu.
#   python -I assets/raw/map/landmarks/bau/make_atlas.py
# Writes atlas/slot10.png (512 x 512 RGBA). The rects are mirrored in build_bau.py (RECT).
import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(HERE, "refs", "bau")
OUT = os.path.join(HERE, "atlas", "slot10.png")
BLUE = (30, 84, 174)

RECT = {"diamond": (4, 4, 200, 200), "full": (208, 4, 300, 108), "flag_tr": (208, 116, 150, 100),
        "flag_bau": (362, 116, 146, 100), "flag_eu": (208, 220, 150, 100), "plate": (4, 212, 200, 72),
        "flag_ibb": (362, 220, 146, 100), "ban_pink": (4, 288, 64, 220), "ban_navy": (72, 288, 64, 220),
        "ban_white": (140, 288, 64, 220), "books": (208, 324, 150, 90), "posters": (362, 324, 146, 90),
        "sg_lib": (208, 418, 148, 28), "sg_cafe": (208, 450, 148, 28), "sg_copy": (208, 482, 148, 26),
        "sg_kiosk": (362, 418, 146, 28), "menu": (362, 450, 66, 58), "flag_blue": (432, 450, 76, 50)}
FONT_B = "C:/Windows/Fonts/segoeuib.ttf"
FONT_S = "C:/Windows/Fonts/timesbd.ttf"
NAVY = (18, 40, 104)


def logo():
    return Image.open(os.path.join(REFS, "logo_bau_horizontal_raster.png")).convert("RGBA")


def diamond(size):
    im = logo()
    w, h = im.size
    d = im.crop((0, 0, int(h * 1.006), h))           # the diamond mark is the square left part of the logo
    bb = d.getchannel("A").getbbox()
    d = d.crop(bb)
    d.save(os.path.join(REFS, "logo_bau_diamond.png"))
    return d.resize(size, Image.LANCZOS)


def full(size):
    im = logo()
    im = im.crop(im.getchannel("A").getbbox())
    return im.resize(size, Image.LANCZOS)


def turkish_flag(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (227, 10, 23, 255))
    d = ImageDraw.Draw(im)
    G = H
    cx, cy, r = 0.5 * G, H / 2, 0.25 * G
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255))
    cx2, r2 = cx + 0.0625 * G, 0.2 * G
    d.ellipse((cx2 - r2, cy - r2, cx2 + r2, cy + r2), fill=(227, 10, 23, 255))
    sx, rs = cx2 + G / 3, 0.125 * G
    pts = [(sx + (rs if i % 2 == 0 else rs * 0.382) * math.cos(math.pi + i * math.pi / 5),
            cy + (rs if i % 2 == 0 else rs * 0.382) * math.sin(math.pi + i * math.pi / 5)) for i in range(10)]
    d.polygon(pts, fill=(255, 255, 255, 255))
    return im.resize((w, h), Image.LANCZOS)


def star(d, cx, cy, r, col):
    pts = [(cx + (r if i % 2 == 0 else r * 0.382) * math.cos(-math.pi / 2 + i * math.pi / 5),
            cy + (r if i % 2 == 0 else r * 0.382) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
    d.polygon(pts, fill=col)


def eu_flag(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (0, 51, 153, 255))
    d = ImageDraw.Draw(im)
    for i in range(12):
        a = 2 * math.pi * i / 12
        star(d, W / 2 + H / 3 * math.sin(a), H / 2 - H / 3 * math.cos(a), H / 18, (255, 204, 0, 255))
    return im.resize((w, h), Image.LANCZOS)


def bau_flag(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (250, 250, 250, 255))
    lg = full((int(H * 0.5 * 300 / 107 * 1.0), int(H * 0.5)))
    im.alpha_composite(lg, ((W - lg.size[0]) // 2, (H - lg.size[1]) // 2))
    return im.resize((w, h), Image.LANCZOS)


def plate(w, h):
    """White sign plate with the full logo (guard booth, road gate)."""
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (250, 250, 248, 255))
    lg = full((int(H * 0.8 * 300 / 108), int(H * 0.8)))
    im.alpha_composite(lg, ((W - lg.size[0]) // 2, (H - lg.size[1]) // 2))
    return im.resize((w, h), Image.LANCZOS)


def centred(d, txt, f, cx, cy, fill):
    bb = d.textbbox((0, 0), txt, font=f)
    d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), txt, font=f, fill=fill)


def fit(d, txt, font, size, w):
    while size > 6:
        f = ImageFont.truetype(font, size)
        bb = d.textbbox((0, 0), txt, font=f)
        if bb[2] - bb[0] <= w:
            break
        size -= 1
    return f


def ibb_flag(w, h):
    """Istanbul municipality flag, simplified: white tulip-shaped crest with domes and minarets on red."""
    k = 4
    W, H = w * k, h * k
    red, wh = (214, 20, 32, 255), (252, 252, 250, 255)
    im = Image.new("RGBA", (W, H), red)
    d = ImageDraw.Draw(im)
    cx, cy, s = W / 2, H * 0.52, H * 0.34
    outer = [(cx + s * x, cy + s * y) for x, y in ((0, -1.05), (0.34, -0.62), (0.78, -0.86), (0.86, -0.2), (0.72, 0.42), (0.36, 0.86), (0, 1.02),
                                                    (-0.36, 0.86), (-0.72, 0.42), (-0.86, -0.2), (-0.78, -0.86), (-0.34, -0.62))]
    d.polygon(outer, fill=wh)
    d.pieslice((cx - s * 0.36, cy - s * 0.30, cx + s * 0.36, cy + s * 0.42), 180, 360, fill=red)
    d.rectangle((cx - s * 0.56, cy + s * 0.04, cx + s * 0.56, cy + s * 0.20), fill=red)
    for m in (-0.58, 0.58):
        d.polygon([(cx + s * (m - 0.05), cy + s * 0.2), (cx + s * (m - 0.05), cy - s * 0.3), (cx + s * m, cy - s * 0.52),
                   (cx + s * (m + 0.05), cy - s * 0.3), (cx + s * (m + 0.05), cy + s * 0.2)], fill=red)
    for i in range(7):
        x = cx + s * (-0.48 + 0.16 * i)
        d.polygon([(x - s * 0.07, cy + s * 0.46), (x + s * 0.07, cy + s * 0.46), (x, cy + s * 0.30)], fill=red)
    return im.resize((w, h), Image.LANCZOS)


def blue_flag(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (24, 74, 166, 255))
    n = int(H * 0.72)
    im.alpha_composite(diamond((n, n)), ((W - n) // 2, (H - n) // 2))
    return im.resize((w, h), Image.LANCZOS)


def banner(w, h, bg, ink, lines):
    """Tall pier banner: diamond, BAU, three short lines, a paint band."""
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), bg + (255,))
    d = ImageDraw.Draw(im)
    n = int(W * 0.78)
    im.alpha_composite(diamond((n, n)), ((W - n) // 2, int(H * 0.04)))
    centred(d, "BAU", fit(d, "BAU", FONT_S, 120 * k, W * 0.84), W / 2, H * 0.37, ink + (255,))
    f = fit(d, max(lines, key=lambda t: d.textlength(t, font=ImageFont.truetype(FONT_B, 40))), FONT_B, 30 * k, W * 0.86)
    for i, t in enumerate(lines):
        centred(d, t, f, W / 2, H * (0.52 + 0.062 * i), ink + (255,))
    r = random.Random(len(lines) * 7 + bg[0])
    cols = ((248, 190, 44), (34, 160, 196), (232, 74, 52), (252, 250, 244))
    for i in range(4):
        y0 = H * (0.76 + 0.056 * i)
        d.polygon([(0, y0 + H * 0.02), (W, y0 - H * r.uniform(0.0, 0.03)), (W, y0 + H * 0.03), (0, y0 + H * 0.056)], fill=cols[i] + (255,))
    return im.resize((w, h), Image.LANCZOS)


def books(w, h):
    """Library shelves seen through the glass."""
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (66, 40, 26, 255))
    d = ImageDraw.Draw(im)
    r = random.Random(1998)
    cols = ((196, 52, 44), (236, 176, 52), (40, 112, 150), (56, 128, 84), (232, 220, 190), (120, 60, 110), (28, 50, 92), (214, 110, 52))
    rows = 4
    for j in range(rows):
        y1 = H * (j + 1) / rows - 3 * k
        x = 3 * k
        while x < W - 4 * k:
            bw = r.uniform(2.4, 5.2) * k
            bh = H / rows * r.uniform(0.60, 0.84)
            if r.random() < 0.06:
                x += bw * 1.6
                continue
            c = r.choice(cols)
            q = r.uniform(0.78, 1.1)
            d.rectangle((x, y1 - bh, x + bw - k * 0.5, y1), fill=tuple(int(min(255, v * q)) for v in c) + (255,))
            d.rectangle((x, y1 - bh * 0.78, x + bw - k * 0.5, y1 - bh * 0.70), fill=(244, 234, 206, 255))
            x += bw
        d.rectangle((0, y1, W, y1 + 3 * k), fill=(122, 78, 46, 255))
    return im.resize((w, h), Image.LANCZOS)


def posters(w, h):
    """Three campus event posters on a white board."""
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (244, 240, 230, 255))
    d = ImageDraw.Draw(im)
    data = (((226, 62, 48), "BAHAR", "ŞENLİĞİ"), ((26, 88, 170), "KARİYER", "GÜNLERİ"), ((248, 186, 44), "TİYATRO", "KULÜBÜ"))
    pw = W / 3
    for i, (c, a, b) in enumerate(data):
        x0, x1 = pw * i + 4 * k, pw * (i + 1) - 4 * k
        d.rectangle((x0, 5 * k, x1, H - 5 * k), fill=c + (255,))
        ink = (40, 34, 60, 255) if i == 2 else (252, 248, 236, 255)
        cx = (x0 + x1) / 2
        if i == 0:
            for a_ in range(8):
                t = a_ * math.pi / 4
                d.ellipse((cx + 10 * k * math.cos(t) - 5 * k, 26 * k + 10 * k * math.sin(t) - 5 * k, cx + 10 * k * math.cos(t) + 5 * k,
                           26 * k + 10 * k * math.sin(t) + 5 * k), fill=(248, 200, 70, 255))
            d.ellipse((cx - 6 * k, 20 * k, cx + 6 * k, 32 * k), fill=(252, 248, 236, 255))
        elif i == 1:
            for j, hh in enumerate((10, 18, 28)):
                d.rectangle((cx - 15 * k + j * 11 * k, 42 * k - hh * k, cx - 7 * k + j * 11 * k, 42 * k), fill=(250, 196, 60, 255))
        else:
            d.ellipse((cx - 13 * k, 13 * k, cx + 13 * k, 41 * k), fill=(252, 248, 236, 255))
            d.arc((cx - 7 * k, 20 * k, cx + 7 * k, 36 * k), 20, 160, fill=(40, 34, 60, 255), width=2 * k)
            for e in (-5, 5):
                d.ellipse((cx + e * k - 2 * k, 21 * k, cx + e * k + 2 * k, 25 * k), fill=(40, 34, 60, 255))
        f = fit(d, a if len(a) >= len(b) else b, FONT_B, 12 * k, x1 - x0 - 4 * k)
        centred(d, a, f, cx, 57 * k, ink)
        centred(d, b, f, cx, 69 * k, ink)
    return im.resize((w, h), Image.LANCZOS)


def sign(w, h, txt, bg, ink):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), bg + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle((2 * k, 2 * k, W - 2 * k, H - 2 * k), outline=ink + (255,), width=int(1.2 * k))
    centred(d, txt, fit(d, txt, FONT_B, 17 * k, W * 0.88), W / 2, H / 2, ink + (255,))
    return im.resize((w, h), Image.LANCZOS)


def menu(w, h):
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGBA", (W, H), (38, 46, 44, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W - 1, H - 1), outline=(150, 98, 56, 255), width=3 * k)
    f = ImageFont.truetype(FONT_B, 11 * k)
    for i, (t, c) in enumerate((("ÇAY", (250, 236, 200)), ("KAHVE", (248, 186, 44)), ("TOST", (250, 236, 200)))):
        centred(d, t, f, W / 2, H * (0.23 + 0.27 * i), c + (255,))
    return im.resize((w, h), Image.LANCZOS)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    at = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    cream, blue, wood = (252, 248, 236), (24, 74, 166), (110, 66, 38)
    make = {"diamond": lambda w, h: diamond((w, h)), "full": lambda w, h: full((w, h)), "flag_tr": turkish_flag, "flag_bau": bau_flag,
            "flag_eu": eu_flag, "plate": plate, "flag_ibb": ibb_flag, "flag_blue": blue_flag, "books": books, "posters": posters, "menu": menu,
            "ban_pink": lambda w, h: banner(w, h, (214, 38, 110), cream, ("BAHAR", "ŞENLİĞİ")),
            "ban_navy": lambda w, h: banner(w, h, (20, 60, 146), cream, ("GÜNEY", "KAMPÜSÜ")),
            "ban_white": lambda w, h: banner(w, h, (250, 249, 244), NAVY, ("BEŞİKTAŞ", "KAMPÜSÜ")),
            "sg_lib": lambda w, h: sign(w, h, "KÜTÜPHANE", blue, cream), "sg_cafe": lambda w, h: sign(w, h, "KAMPÜS KAFE", wood, cream),
            "sg_copy": lambda w, h: sign(w, h, "KIRTASİYE • FOTOKOPİ", (246, 190, 40), (30, 30, 40)),
            "sg_kiosk": lambda w, h: sign(w, h, "SİMİT • ÇAY • TOST", (206, 44, 38), cream)}
    for key, (x, y, w, h) in RECT.items():
        at.alpha_composite(make[key](w, h), (x, y))
    at.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
