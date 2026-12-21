# Atlas slot 10 (BAU): the real Bahçeşehir University logo (diamond mark and the full horizontal logo, both from
# the vector original rasterised by svg_raster.py), and the flags in front of the campus (Turkish, BAU, EU).
#   python -I assets/raw/map/landmarks/bau/make_atlas.py
# Writes atlas/slot10.png (512 x 512 RGBA). The rects are mirrored in build_bau.py (RECT).
import math
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(HERE, "refs", "bau")
OUT = os.path.join(HERE, "atlas", "slot10.png")
BLUE = (30, 84, 174)

RECT = {"diamond": (4, 4, 200, 200), "full": (208, 4, 300, 108), "flag_tr": (208, 116, 150, 100),
        "flag_bau": (362, 116, 146, 100), "flag_eu": (208, 220, 150, 100), "plate": (4, 212, 200, 72)}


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


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    at = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    for key, fn in (("diamond", lambda w, h: diamond((w, h))), ("full", lambda w, h: full((w, h))),
                    ("flag_tr", turkish_flag), ("flag_bau", bau_flag), ("flag_eu", eu_flag), ("plate", plate)):
        x, y, w, h = RECT[key]
        at.alpha_composite(fn(w, h), (x, y))
    at.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
