# Atlas images for the stadium group (slots 0-3 of public/map/lm_atlas.webp), drawn from the reference logos:
#   python -I assets/raw/map/landmarks/stadium/make_atlas.py
# atlas/crest.png  slot 0: the real Beşiktaş JK crest (refs/stadium/logo_bjk_crest_original.png, Wikimedia Commons),
#                  scaled into 512 x 512 with a 4 px transparent margin; every crest quad maps the full slot.
# atlas/slot1.png  roof word BEŞİKTAŞ, Turkish flag, Tüpraş drop mark (cut from the official stadium logo), club
#                  stripes, the two seat-lettering panels of the stands, seat textures.
# atlas/slot2.png  the pitch (mown stripes + markings) and the Kartal Yuvası shop window display.
# atlas/slot3.png  black bar fence panel, granite paving tile, ashlar tile (tower), the real "Tüpraş" and "Stadyumu"
#                  letterforms cut from the official stadium logo (one-line sign), roof wordmark, ticket windows,
#                  four supporter scarves (held up by the fans, hung on the sellers' racks).
# Rects used by build_stadium.py are in RECTS below (x, y, w, h from the slot's top-left).
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(HERE, "refs", "stadium")
OUT = os.path.join(HERE, "atlas")
FONTS = "C:/Windows/Fonts/"
S = 512

RECTS = {
    "roof_word": (4, 4, 504, 100),
    "tr_flag": (4, 112, 240, 160),
    "drop": (252, 112, 128, 128),
    "stripes": (388, 112, 120, 120),
    "gise_456": (256, 248, 160, 20),
    "seat_bjk": (4, 284, 504, 64),
    "seat_tupras": (4, 356, 504, 64),
    "seats_light": (4, 428, 248, 80),
    "seats_dark": (260, 428, 248, 80),
    "pitch": (4, 4, 504, 326),
    "shop": (4, 340, 504, 168),
    "fence": (4, 4, 248, 116),
    "paving": (256, 4, 124, 124),
    "ashlar": (384, 4, 124, 124),
    "tupras": (4, 132, 340, 112),
    "ticket": (348, 132, 160, 112),
    "stadyumu": (4, 248, 504, 112),
    "roof_tupras": (4, 364, 504, 64),
    "scarf_0": (4, 434, 250, 36),
    "scarf_1": (258, 434, 250, 36),
    "scarf_2": (4, 474, 250, 34),
    "scarf_3": (258, 474, 250, 34),
}

RED = (227, 10, 23)
BLACK = (24, 24, 26)
WHITE = (250, 250, 248)


def bleed(im, rgb):
    """Transparent texels take a neutral colour so bilinear filtering does not pull dark fringes into the edges."""
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a < 8:
                px[x, y] = (*rgb, 0)
    return im


def fit(src, w, h):
    k = min(w / src.width, h / src.height)
    pm = src.convert("RGBa").resize((max(1, round(src.width * k)), max(1, round(src.height * k))), Image.LANCZOS)
    return pm.convert("RGBA")


def crest():
    src = Image.open(os.path.join(REFS, "logo_bjk_crest_original.png")).convert("RGBA")
    src = src.crop(src.getbbox())
    c = fit(src, S - 8, S - 8)
    out = Image.new("RGBA", (S, S), (255, 255, 255, 0))
    out.paste(c, ((S - c.width) // 2, (S - c.height) // 2), c)
    return bleed(out, (255, 255, 255))


def text_box(draw, rect, text, font_file, fill, pad=4, stretch=1.0):
    """Largest font size that fits text into rect, centred."""
    x, y, w, h = rect
    lo, hi = 4, 400
    while lo < hi:
        mid = (lo + hi + 1) // 2
        f = ImageFont.truetype(font_file, mid)
        b = draw.textbbox((0, 0), text, font=f)
        if (b[2] - b[0]) <= w - 2 * pad and (b[3] - b[1]) <= h - 2 * pad:
            lo = mid
        else:
            hi = mid - 1
    f = ImageFont.truetype(font_file, lo)
    b = draw.textbbox((0, 0), text, font=f)
    draw.text((x + (w - (b[2] - b[0])) / 2 - b[0], y + (h - (b[3] - b[1])) / 2 - b[1]), text, font=f, fill=fill)


def star(cx, cy, r, rot):
    import math
    pts = []
    for i in range(10):
        a = rot + math.pi * i / 5
        rr = r if i % 2 == 0 else r * 0.382
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def slot1():
    im = Image.new("RGBA", (S, S), (255, 255, 255, 0))
    d = ImageDraw.Draw(im)
    # roof lettering: black block capitals painted on the membrane (refs 05/06: the club name round the roof)
    text_box(d, RECTS["roof_word"], "BEŞİKTAŞ", FONTS + "ariblk.ttf", BLACK + (255,))
    # Turkish flag (official proportions, simplified): G = height, crescent and star toward the hoist
    x, y, w, h = RECTS["tr_flag"]
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=RED + (255,))
    G = h
    cx = x + 0.5 * G
    cy = y + h / 2
    d.ellipse([cx - 0.25 * G, cy - 0.25 * G, cx + 0.25 * G, cy + 0.25 * G], fill=WHITE + (255,))
    ci = cx + 0.0625 * G
    d.ellipse([ci - 0.2 * G, cy - 0.2 * G, ci + 0.2 * G, cy + 0.2 * G], fill=RED + (255,))
    import math
    d.polygon(star(cx + 0.0625 * G + 0.2 * G + 0.125 * G - 0.02 * G, cy, 0.125 * G, math.pi), fill=WHITE + (255,))
    # Tüpraş drop mark: the red ring-drop of the official "Tüpraş Stadyumu" logo (refs/stadium/logo_tupras_stadyumu.png)
    lg = Image.open(os.path.join(REFS, "logo_tupras_stadyumu.png")).convert("RGBA")
    reg = lg.crop((0, 760, 560, 1300))
    px = reg.load()
    for yy in range(reg.height):
        for xx in range(reg.width):
            r, g, b, a = px[xx, yy]
            if not (r > 150 and g < 110 and b < 110 and a > 100):
                px[xx, yy] = (r, g, b, 0)
    reg = reg.crop(reg.getbbox())
    x, y, w, h = RECTS["drop"]
    c = fit(reg, w - 8, h - 8)
    im.paste(c, (x + (w - c.width) // 2, y + (h - c.height) // 2), c)
    # club stripes for the flags: black, white, black, white, black (the shirt's çubuklu)
    x, y, w, h = RECTS["stripes"]
    for i in range(5):
        d.rectangle([x + i * w // 5, y, x + (i + 1) * w // 5 - 1, y + h - 1], fill=(BLACK if i % 2 == 0 else WHITE) + (255,))
    # numbers of the second trio of ticket windows, laid over the label row of slot 3's "ticket"
    x, y, w, h = RECTS["gise_456"]
    d.rectangle([x - 2, y - 2, x + w + 1, y + h + 1], fill=(38, 39, 44, 255))
    for k in range(3):
        wx0 = x + 8 + k * (w - 16) / 3
        text_box(d, (int(wx0), y + 3, int((w - 16) / 3 - 8), 16), f"GİŞE {k + 4}", FONTS + "arialbd.ttf", (214, 214, 208, 255), pad=1)
    # stands lettering (ref 09): BEŞİKTAŞ JK black on white seats (lower tier), Tüpraş Stadyumu white on black (upper)
    x, y, w, h = RECTS["seat_bjk"]
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=(236, 236, 232, 255))
    text_box(d, RECTS["seat_bjk"], "BEŞİKTAŞ JK", FONTS + "ariblk.ttf", BLACK + (255,), pad=8)
    x, y, w, h = RECTS["seat_tupras"]
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=(40, 40, 44, 255))
    text_box(d, RECTS["seat_tupras"], "Tüpraş Stadyumu", FONTS + "arialbd.ttf", (238, 238, 234, 255), pad=8)
    # seat rows: light (mostly white seats with black flecks) and dark (black with white flecks), orange aisles
    import random
    rnd = random.Random(7)
    for key, base, fleck in (("seats_light", (232, 232, 228), (40, 40, 44)), ("seats_dark", (44, 44, 48), (226, 226, 222))):
        x, y, w, h = RECTS[key]
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=base + (255,))
        for row in range(0, h, 5):
            d.line([x, y + row + 4, x + w - 1, y + row + 4], fill=tuple(int(c * 0.82) for c in base) + (255,))
            for col in range(0, w, 4):
                if rnd.random() < 0.18:
                    d.rectangle([x + col, y + row, x + col + 2, y + row + 2], fill=fleck + (255,))
        d.rectangle([x, y, x + 5, y + h - 1], fill=(238, 150, 40, 255))
    return im


def slot2():
    im = Image.new("RGBA", (S, S), (255, 255, 255, 0))
    d = ImageDraw.Draw(im)
    x, y, w, h = RECTS["pitch"]
    for i in range(14):
        c = (74, 152, 62) if i % 2 == 0 else (88, 168, 72)
        d.rectangle([x + i * w / 14, y, x + (i + 1) * w / 14, y + h - 1], fill=c + (255,))
    L = (244, 246, 240, 255)
    m = 10                     # the pitch quad covers the run-off; lines sit m px in
    X0, Y0, X1, Y1 = x + m, y + m, x + w - 1 - m, y + h - 1 - m
    k = (X1 - X0) / 105.0      # px per metre of a 105 x 68 pitch
    lw = 2
    d.rectangle([X0, Y0, X1, Y1], outline=L, width=lw)
    xm, ym = (X0 + X1) / 2, (Y0 + Y1) / 2
    d.line([xm, Y0, xm, Y1], fill=L, width=lw)
    r = 9.15 * k
    d.ellipse([xm - r, ym - r, xm + r, ym + r], outline=L, width=lw)
    d.ellipse([xm - 2, ym - 2, xm + 2, ym + 2], fill=L)
    for side in (0, 1):
        sx = X0 if side == 0 else X1
        sg = 1 if side == 0 else -1
        d.rectangle([min(sx, sx + sg * 16.5 * k), ym - 20.16 * k, max(sx, sx + sg * 16.5 * k), ym + 20.16 * k], outline=L, width=lw)
        d.rectangle([min(sx, sx + sg * 5.5 * k), ym - 9.16 * k, max(sx, sx + sg * 5.5 * k), ym + 9.16 * k], outline=L, width=lw)
        px_ = sx + sg * 11 * k
        d.ellipse([px_ - 2, ym - 2, px_ + 2, ym + 2], fill=L)
        a0, a1 = (-53, 53) if side == 0 else (127, 233)
        d.arc([px_ - r, ym - r, px_ + r, ym + r], a0, a1, fill=L, width=lw)
        d.rectangle([min(sx, sx - sg * 2.0 * k), ym - 3.66 * k, max(sx, sx - sg * 2.0 * k), ym + 3.66 * k], outline=L, width=lw)
    # shop window display (ref 10: black ceiling, red counters, racks of black / white / red shirts, spots)
    x, y, w, h = RECTS["shop"]
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=(36, 36, 40, 255))
    d.rectangle([x, y + h * 0.78, x + w - 1, y + h - 1], fill=(120, 120, 126, 255))       # polished floor
    d.rectangle([x, y, x + w - 1, y + 14], fill=(18, 18, 20, 255))
    for i in range(14):
        sx = x + 12 + i * (w - 24) / 13
        d.ellipse([sx - 4, y + 18, sx + 4, y + 26], fill=(255, 244, 214, 255))
    import random
    rnd = random.Random(3)
    for rack in range(4):
        rx0 = x + 16 + rack * (w - 32) / 4
        rx1 = rx0 + (w - 32) / 4 - 16
        d.rectangle([rx0, y + 46, rx1, y + 49], fill=(200, 200, 205, 255))
        sx = rx0 + 2
        while sx < rx1 - 10:
            col = rnd.choice([(20, 20, 22), (245, 245, 242), (200, 30, 36), (20, 20, 22), (245, 245, 242)])
            d.polygon([(sx, y + 50), (sx + 12, y + 50), (sx + 13, y + 96), (sx - 1, y + 96)], fill=col + (255,))
            if col == (245, 245, 242) and rnd.random() < 0.5:
                for st in range(3):
                    d.line([sx + 2 + st * 4, y + 52, sx + 2 + st * 4, y + 95], fill=(20, 20, 22, 255), width=2)
            sx += 14
    d.rectangle([x + w * 0.70, y + h * 0.55, x + w * 0.98, y + h * 0.80], fill=(205, 30, 36, 255))     # red counter
    for mx in (x + w * 0.42, x + w * 0.52):                                                           # mannequins
        d.rectangle([mx - 7, y + 64, mx + 7, y + 104], fill=(245, 245, 242, 255))
        d.ellipse([mx - 5, y + 52, mx + 5, y + 63], fill=(210, 210, 210, 255))
        d.rectangle([mx - 6, y + 104, mx + 6, y + 128], fill=(20, 20, 22, 255))
        d.rectangle([mx - 9, y + 128, mx + 9, y + 134], fill=(60, 140, 60, 255))
    return im


def logo_word(rows):
    """Black letters of the stadium logo between pixel rows (top, bottom): RGBA crop + (cap top, baseline, bottom) of the
    crop measured on its first glyph, so words can be set on one line with matching cap heights."""
    lg = Image.open(os.path.join(REFS, "logo_tupras_stadyumu.png")).convert("RGBA")
    src = lg.crop((0, rows[0], lg.width, rows[1] + 1))
    px = src.load()
    out = Image.new("RGBA", src.size, (0, 0, 0, 0))
    po = out.load()
    for y in range(src.height):
        for x in range(src.width):
            r, g, b, a = px[x, y]
            if a > 0 and r < 120 and g < 120 and b < 120:
                po[x, y] = (24, 24, 26, a)
    out = out.crop(out.getbbox())
    po = out.load()
    cols = [any(po[x, y][3] > 128 for y in range(out.height)) for x in range(out.width)]
    x1 = cols.index(False)
    rows_ = [y for y in range(out.height) if any(po[x, y][3] > 128 for x in range(x1))]
    return out, (rows_[0], rows_[-1], out.height - 1)


def tile_blocks(im, rect, rows, base, joint, spread, rnd, speckle=0):
    """Seamless running-bond blocks: rows of equal height, random block lengths wrapping round the tile."""
    x0, y0, w, h = rect
    d = ImageDraw.Draw(im)
    rh = h / rows
    for r in range(rows):
        xs = 0.0
        off = rnd.uniform(0, w)
        widths = []
        while xs < w - 1:
            bw = rnd.uniform(*spread) * w
            if w - xs - bw < spread[0] * w * 0.6:
                bw = w - xs
            widths.append(bw)
            xs += bw
        x = off
        for bw in widths:
            k = rnd.uniform(-1, 1)
            c = tuple(max(0, min(255, int(v * (1 + 0.06 * k)))) for v in base)
            for xx in range(int(x), int(x + bw)):
                xm = x0 + (xx % w)
                d.line([(xm, y0 + int(r * rh)), (xm, y0 + int((r + 1) * rh) - 1)], fill=c + (255,))
            jx = x0 + int(x) % w
            d.line([(jx, y0 + int(r * rh)), (jx, y0 + int((r + 1) * rh) - 1)], fill=joint + (255,), width=2)
            x += bw
        d.line([(x0, y0 + int(r * rh)), (x0 + w - 1, y0 + int(r * rh))], fill=joint + (255,), width=2)
    if speckle:
        px = im.load()
        for _ in range(speckle):
            x, y = x0 + rnd.randrange(w), y0 + rnd.randrange(h)
            r, g, b, a = px[x, y]
            k = rnd.uniform(0.86, 1.08)
            px[x, y] = (min(255, int(r * k)), min(255, int(g * k)), min(255, int(b * k)), a)


def wrap_gutter(im, rect, left=4, right=4, top=4, bottom=4):
    """Continues a repeating tile into the gap around its rect: without it the far mips pull the transparent gap in and
    a dotted light line shows at every tile joint."""
    x0, y0, w, h = rect
    px = im.load()
    for y in range(-top, h + bottom):
        for x in range(-left, w + right):
            if not (0 <= x < w and 0 <= y < h):
                px[x0 + x, y0 + y] = px[x0 + x % w, y0 + y % h]


def scarf(im, rect, text, ground, ink, ends):
    """Knitted supporter scarf: striped ends, fringe, club word in the middle."""
    x, y, w, h = rect
    d = ImageDraw.Draw(im)
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=ground + (255,))
    for side in (0, 1):
        for k, c in enumerate(ends):
            a = x + 6 + k * 7 if side == 0 else x + w - 6 - (k + 1) * 7
            d.rectangle([a, y, a + 6, y + h - 1], fill=c + (255,))
        a = x if side == 0 else x + w - 6
        for yy in range(y, y + h, 4):
            d.rectangle([a, yy, a + 5, yy + 1], fill=ink + (255,))
    m = 8 + 7 * len(ends)
    text_box(d, (x + m, y, w - 2 * m, h), text, FONTS + "ariblk.ttf", ink + (255,), pad=5)


def slot3():
    import random
    im = Image.new("RGBA", (S, S), (255, 255, 255, 0))
    d = ImageDraw.Draw(im)
    # bar fence: one 3.9 m x 1.8 m panel, rails top and bottom, vertical bars with small spear tips
    x, y, w, h = RECTS["fence"]
    ink = (28, 28, 31, 255)
    d.rectangle([x, y + 10, x + w - 1, y + 15], fill=ink)
    d.rectangle([x, y + h - 9, x + w - 1, y + h - 4], fill=ink)
    # few wide bars, and a dark fill at alpha 0.45 between the rails: cut away up close (alphaTest 0.5) but the
    # averaged far mips stay above 0.5, so the run reads as a dark band instead of aliasing into a zigzag
    d.rectangle([x, y + 16, x + w - 1, y + h - 10], fill=(28, 28, 31, 115))
    for k in range(11):
        bx = x + 4 + k * (w - 9) / 10
        d.rectangle([bx - 4.5, y + 8, bx + 4.5, y + h - 4], fill=ink)
        d.polygon([(bx - 6.5, y + 9), (bx, y + 1), (bx + 6.5, y + 9)], fill=ink)
    d.rectangle([x, y, x + 3, y + h - 1], fill=ink)
    d.rectangle([x + w - 4, y, x + w - 1, y + h - 1], fill=ink)
    rnd = random.Random(1903)
    tile_blocks(im, RECTS["paving"], 4, (206, 200, 189), (160, 154, 146), (0.18, 0.34), rnd, speckle=900)
    tile_blocks(im, RECTS["ashlar"], 4, (217, 194, 168), (168, 148, 126), (0.30, 0.55), rnd, speckle=2200)
    wrap_gutter(im, RECTS["paving"], left=2, right=2)
    wrap_gutter(im, RECTS["ashlar"], left=2)
    meta = {}
    for key, rows in (("tupras", (802, 1265)), ("stadyumu", (1305, 1580))):
        word, (top, base, bot) = logo_word(rows)
        x, y, w, h = RECTS[key]
        c = fit(word, w - 8, h - 8)
        k = c.height / word.height
        ox, oy = x + (w - c.width) // 2, y + (h - c.height) // 2
        im.paste(c, (ox, oy), c)
        # cap top / baseline / bottom of the letters and their width, in slot pixels
        meta[key] = [ox, oy + top * k, oy + base * k, oy + bot * k, ox + c.width]
    text_box(d, RECTS["roof_tupras"], "TÜPRAŞ STADYUMU", FONTS + "FRAHV.TTF", (58, 58, 62, 255), pad=6)
    # ticket hall front: dark panel, three windows with an attendant and a counter, kept dim: the white and red
    # Beşiktaş JK letters stand in front of it for a northbound driver and must win
    x, y, w, h = RECTS["ticket"]
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=(38, 39, 44, 255))
    for k in range(3):
        wx0 = x + 8 + k * (w - 16) / 3
        wx1 = wx0 + (w - 16) / 3 - 8
        d.rectangle([wx0, y + 22, wx1, y + 80], fill=(112, 122, 128, 255))
        d.rectangle([wx0 + 6, y + 46, wx1 - 6, y + 80], fill=(52, 55, 64, 255))      # attendant
        d.ellipse([(wx0 + wx1) / 2 - 7, y + 32, (wx0 + wx1) / 2 + 7, y + 48], fill=(134, 98, 78, 255))
        d.rectangle([wx0 - 2, y + 80, wx1 + 2, y + 87], fill=(150, 152, 154, 255))  # counter
        text_box(d, (int(wx0), y + 4, int(wx1 - wx0), 16), f"GİŞE {k + 1}", FONTS + "arialbd.ttf", (214, 214, 208, 255), pad=1)
    scarf(im, RECTS["scarf_0"], "BEŞİKTAŞ", BLACK, WHITE, (WHITE, BLACK, WHITE, BLACK))
    scarf(im, RECTS["scarf_1"], "KARA KARTAL", WHITE, BLACK, (BLACK, WHITE, BLACK, WHITE))
    scarf(im, RECTS["scarf_2"], "SİYAH BEYAZ", BLACK, WHITE, (RED, WHITE, RED, BLACK))
    scarf(im, RECTS["scarf_3"], "1903 BJK 1903", WHITE, BLACK, (BLACK, RED, BLACK, WHITE))
    RECTS["_meta"] = meta
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    crest().save(os.path.join(OUT, "crest.png"))
    import json
    bleed(slot1(), (255, 255, 255)).save(os.path.join(OUT, "slot1.png"))
    bleed(slot2(), (255, 255, 255)).save(os.path.join(OUT, "slot2.png"))
    bleed(slot3(), (255, 255, 255)).save(os.path.join(OUT, "slot3.png"))
    with open(os.path.join(OUT, "rects.json"), "w", encoding="utf-8") as f:
        json.dump(RECTS, f, indent=1)
    print("atlas written to", OUT)


if __name__ == "__main__":
    main()
