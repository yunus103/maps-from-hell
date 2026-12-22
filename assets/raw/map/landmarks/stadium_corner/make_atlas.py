# Atlas image of the stadium_corner group (shared slot 14 of public/map/lm_atlas.webp), drawn from scratch:
#   python -I assets/raw/map/landmarks/stadium_corner/make_atlas.py
# atlas/slot14.png (512 x 512): the park's name board, chevron board of the hairpin, sharp-bend warning triangle.
# RECTS (x, y, w, h from the slot's top-left) are read by build_stadium_corner.py.
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "atlas", "slot14.png")
FONT = "C:/Windows/Fonts/arialbd.ttf"
S, K = 512, 4   # drawn 4x and scaled down
RECTS = {
    "park": (4, 4, 504, 152),
    "chevron": (4, 164, 160, 160),
    "bend": (172, 164, 176, 160),
}
GREEN, WHITE, RED, BLACK = (26, 92, 62, 255), (250, 247, 238, 255), (206, 32, 32, 255), (28, 28, 32, 255)


def fit(text, w, h):
    size = 400
    while True:
        f = ImageFont.truetype(FONT, size)
        x0, y0, x1, y1 = f.getbbox(text)
        if x1 - x0 <= w and y1 - y0 <= h:
            return f, (x0, y0, x1, y1)
        size -= 2


def put(d, text, cx, cy, w, h, col):
    f, (x0, y0, x1, y1) = fit(text, w, h)
    d.text((cx - (x0 + x1) / 2, cy - (y0 + y1) / 2), text, font=f, fill=col)


def park(w, h):
    im = Image.new("RGBA", (w, h), GREEN)
    d = ImageDraw.Draw(im)
    b = 5 * K
    d.rounded_rectangle((b, b, w - b, h - b), 9 * K, outline=WHITE, width=3 * K)
    # broad park tree on the left
    cx, gy = 72 * K, 124 * K
    d.rectangle((cx - 6 * K, 80 * K, cx + 6 * K, gy), fill=WHITE)
    for dx, dy, r in ((-24, 66, 23), (24, 66, 23), (0, 48, 28), (0, 74, 22)):
        d.ellipse((cx + (dx - r) * K, (dy - r) * K, cx + (dx + r) * K, (dy + r) * K), fill=WHITE)
    d.rectangle((cx - 40 * K, gy, cx + 40 * K, gy + 5 * K), fill=WHITE)
    tx = (128 + (504 - 128 - 20) / 2) * K
    put(d, "MAÇKA", tx, 48 * K, 340 * K, 62 * K, WHITE)
    put(d, "DEMOKRASİ PARKI", tx, 111 * K, 344 * K, 44 * K, WHITE)
    return im


def chevron(w, h):
    im = Image.new("RGBA", (w, h), RED)
    d = ImageDraw.Draw(im)
    d.rectangle((3 * K, 3 * K, w - 3 * K, h - 3 * K), outline=WHITE, width=4 * K)
    t, m = 46 * K, h / 2      # arrow pointing right
    x0, x1 = 34 * K, 88 * K
    d.polygon([(x0, 20 * K), (x0 + t, 20 * K), (x1 + t, m), (x0 + t, h - 20 * K), (x0, h - 20 * K), (x1, m)], fill=WHITE)
    return im


def bend(w, h):
    im = Image.new("RGBA", (w, h), (250, 247, 238, 0))
    d = ImageDraw.Draw(im)
    a, b, c = (w / 2, 4 * K), (w - 4 * K, h - 8 * K), (4 * K, h - 8 * K)
    d.polygon([a, b, c], fill=RED)
    g = (w / 2, (a[1] + b[1] + c[1]) / 3)
    k = 0.70
    d.polygon([(g[0] + (p[0] - g[0]) * k, g[1] + (p[1] - g[1]) * k) for p in (a, b, c)], fill=WHITE)
    # hairpin arrow to the left
    x, y, wd = w / 2, h, 11 * K
    d.line([(x + 15 * K, y - 28 * K), (x + 15 * K, y - 66 * K)], fill=BLACK, width=wd)
    d.arc((x - 15 * K - wd / 2, y - 84 * K, x + 15 * K + wd / 2, y - 84 * K + 30 * K + wd), 180, 360, fill=BLACK, width=wd)
    d.line([(x - 15 * K, y - 66 * K), (x - 15 * K, y - 48 * K)], fill=BLACK, width=wd)
    d.polygon([(x - 28 * K, y - 50 * K), (x - 2 * K, y - 50 * K), (x - 15 * K, y - 30 * K)], fill=BLACK)
    return im


if __name__ == "__main__":
    out = Image.new("RGBA", (S, S), (128, 128, 128, 0))
    for name, fn in (("park", park), ("chevron", chevron), ("bend", bend)):
        x, y, w, h = RECTS[name]
        im = fn(w * K, h * K).resize((w, h), Image.LANCZOS)
        out.paste(im, (x, y))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT)
    print(OUT)
