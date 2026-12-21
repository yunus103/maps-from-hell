# Draws the tophane group's landmark atlas slot (lm_lib.SLOTS["tophane"] = [8]): 512 x 512 RGBA, painted (no photo
# pixels): the Tophane Çeşmesi inscription band (green lobed cartouches, gold naskh) and its arcaded fruit-bowl relief
# frieze, the fruit-tree / flower-vase relief panels, the eave soffit coffer, the clock face of the Tophane clock
# tower, a Turkish flag, the red tuğra medallion, the brass name plaque of Kılıç Ali Paşa, the Nusretiye name plaque,
# a green kitabe panel, an İznik tile lunette and a sunburst fanlight. Run with the system python (Pillow):
#   python assets/raw/map/landmarks/tophane/make_atlas.py
# Writes atlas/slot8.png and atlas/rects.json (pixel rects (x, y, w, h) inside the slot, y from the slot top, which
# build_tophane.py maps with lm_lib.lm_quad). Every sub-image keeps a >= 4 px margin to its neighbours.
import json
import math
import os
import random
import unicodedata

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "atlas")
S = 512
FONT_DIR = "C:/Windows/Fonts/"
rng = random.Random(1732)

MARBLE = (236, 232, 222)
MARBLE_D = (200, 194, 182)
GREEN = (30, 98, 82)
GREEN_D = (18, 66, 56)
GOLD = (226, 184, 82)
GOLD_D = (160, 118, 40)
RED = (227, 10, 23)

RECTS = {}
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))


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
    g = Image.new("RGBA", (w, h))
    px = g.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3)) + (255,)
        for x in range(w):
            px[x, y] = c
    return g


def put(name, x, y, im, bleed=0):
    """Paste a sub-image; opaque ones get `bleed` px of edge-replicated border (mip-map safety), never counted in
    the rect."""
    if bleed:
        import numpy as np
        a = np.pad(np.array(im), ((bleed, bleed), (bleed, bleed), (0, 0)), mode="edge")
        img.alpha_composite(Image.fromarray(a), (x - bleed, y - bleed))
    else:
        img.alpha_composite(im, (x, y))
    RECTS[name] = (x, y, im.size[0], im.size[1])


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


# ---------------------------------------------------------------- A: fountain inscription band (512 x 56)
def band_inscription():
    w, h = 504, 56
    im = vgrad(w, h, (238, 234, 225), (222, 216, 204))
    d = ImageDraw.Draw(im)
    texts = ["وجعلنا من الماء", "كل شيء حي", "ماشاءالله", "سلطان محمود خان"]
    x = 4
    k = 0
    while x < w - 20:
        cw = 108
        lobe_cartouche(d, x, 8, x + cw, h - 8, GREEN, GOLD)
        calligraphy(d, (x + 16, 10, x + cw - 16, h - 10), texts[k % len(texts)], GOLD, 26, shadow=GREEN_D)
        x += cw + 4
        if x < w - 24:          # small gold-rimmed roundel between cartouches
            d.ellipse((x, h / 2 - 9, x + 18, h / 2 + 9), fill=GOLD)
            d.ellipse((x + 3, h / 2 - 6, x + 15, h / 2 + 6), fill=GREEN)
            x += 22
        k += 1
    d.line((0, 2, w, 2), fill=MARBLE_D, width=2)
    d.line((0, h - 3, w, h - 3), fill=MARBLE_D, width=2)
    put("ces_inscription", 4, 4, soft(im, 0.4), 2)


# ---------------------------------------------------------------- B: arcaded fruit-bowl frieze (504 x 56)
def fruit_bowl(d, cx, by, s, col_f, col_b):
    d.polygon([(cx - 9 * s, by - 6 * s), (cx + 9 * s, by - 6 * s), (cx + 5 * s, by), (cx - 5 * s, by)], fill=col_b)
    d.rectangle((cx - 2 * s, by, cx + 2 * s, by + 3 * s), fill=col_b)
    for i, (dx, dy) in enumerate([(-6, -9), (0, -11), (6, -9), (-3, -15), (3, -15), (0, -19)]):
        d.ellipse((cx + dx * s - 3.4 * s, by + dy * s - 3.4 * s, cx + dx * s + 3.4 * s, by + dy * s + 3.4 * s), fill=col_f)


def band_arcade():
    w, h = 504, 56
    im = vgrad(w, h, (232, 228, 218), (214, 208, 196))
    d = ImageDraw.Draw(im)
    n = 9
    cw = w / n
    for i in range(n):
        x0 = i * cw + 4
        x1 = (i + 1) * cw - 4
        # niche: shadowed recess with a round head
        d.rectangle((x0, 22, x1, h - 6), fill=(196, 188, 174))
        d.ellipse((x0, 6, x1, 38), fill=(196, 188, 174))
        d.rectangle((x0 + 3, 24, x1 - 3, h - 8), fill=(214, 206, 192))
        d.ellipse((x0 + 3, 9, x1 - 3, 39), fill=(214, 206, 192))
        fruit_bowl(d, (x0 + x1) / 2, h - 12, 1.25, (240, 236, 228), (226, 220, 208))
    put("ces_arcade", 4, 64, soft(im, 0.6), 2)


# ---------------------------------------------------------------- C: relief panels (tree in pot, flower vase)
def relief_panel(kind):
    w, h = 92, 212
    im = vgrad(w, h, (238, 234, 226), (220, 214, 202))
    d = ImageDraw.Draw(im)
    d.rectangle((2, 2, w - 3, h - 3), outline=(200, 192, 178), width=3)
    d.rectangle((8, 8, w - 9, h - 9), fill=(222, 216, 204))
    lit, sh = (246, 243, 236), (190, 182, 168)
    cx = w / 2
    if kind == "tree":
        # pot on a little stand, a trunk and a round crown of fruit
        d.polygon([(cx - 18, h - 52), (cx + 18, h - 52), (cx + 12, h - 26), (cx - 12, h - 26)], fill=sh)
        d.polygon([(cx - 16, h - 54), (cx + 16, h - 54), (cx + 11, h - 28), (cx - 11, h - 28)], fill=lit)
        d.rectangle((cx - 16, h - 26, cx + 16, h - 18), fill=sh)
        d.rectangle((cx - 2, h - 100, cx + 2, h - 54), fill=sh)
        for k in range(26):
            a = rng.random() * math.tau
            r = 30 * math.sqrt(rng.random())
            x, y = cx + math.cos(a) * r, h - 128 + math.sin(a) * r * 1.25
            d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=sh)
            d.ellipse((x - 5, y - 6, x + 4, y + 3), fill=lit)
    else:
        # flower vase: tall vase and a fan of stems with blossoms
        d.ellipse((cx - 16, h - 78, cx + 16, h - 34), fill=sh)
        d.ellipse((cx - 14, h - 79, cx + 13, h - 37), fill=lit)
        d.rectangle((cx - 6, h - 96, cx + 6, h - 74), fill=lit)
        d.rectangle((cx - 12, h - 34, cx + 12, h - 22), fill=sh)
        for k in range(9):
            a = math.radians(-70 + 140 * k / 8)
            x, y = cx + math.sin(a) * 34, h - 100 - math.cos(a) * 70
            d.line((cx, h - 96, x, y), fill=sh, width=3)
            d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=sh)
            d.ellipse((x - 6, y - 7, x + 5, y + 4), fill=lit)
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=sh)
    return soft(im, 0.7)


# ---------------------------------------------------------------- D: eave soffit coffer (124 x 124)
def soffit():
    w = 124
    im = Image.new("RGBA", (w, w), (226, 214, 186, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, w - 1), outline=(150, 52, 40), width=5)
    d.rectangle((7, 7, w - 8, w - 8), outline=GREEN, width=4)
    for i in range(1, 8):          # lattice
        p = 12 + i * (w - 24) / 8
        d.line((p, 12, p, w - 12), fill=(70, 120, 100), width=2)
        d.line((12, p, w - 12, p), fill=(70, 120, 100), width=2)
    c = w / 2
    d.ellipse((c - 26, c - 26, c + 26, c + 26), fill=(226, 214, 186))
    for k in range(12):            # rosette
        a = k * math.tau / 12
        x, y = c + math.cos(a) * 15, c + math.sin(a) * 15
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=GREEN)
    d.ellipse((c - 9, c - 9, c + 9, c + 9), fill=GOLD)
    return soft(im, 0.4)


# ---------------------------------------------------------------- E: clock face (124 x 124, round cut-out)
def clock():
    w = 124
    im = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = w / 2
    d.ellipse((1, 1, w - 2, w - 2), fill=(30, 30, 34, 255))
    d.ellipse((7, 7, w - 8, w - 8), fill=(250, 248, 240, 255))
    d.ellipse((13, 13, w - 14, w - 14), outline=(30, 30, 34, 255), width=1)
    f = font("timesbd.ttf", 13)
    roman = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    for k in range(12):
        a = math.radians(k * 30 - 90)
        x, y = c + math.cos(a) * 42, c + math.sin(a) * 42
        bb = d.textbbox((0, 0), roman[k], font=f)
        d.text((x - (bb[2] - bb[0]) / 2 - bb[0], y - (bb[3] - bb[1]) / 2 - bb[1]), roman[k], font=f, fill=(30, 30, 34))
        x2, y2 = c + math.cos(a) * 52, c + math.sin(a) * 52
        d.ellipse((x2 - 1.5, y2 - 1.5, x2 + 1.5, y2 + 1.5), fill=(30, 30, 34))
    # hands at 10:10 (the classic dial pose)
    for ang, ln, wd in ((math.radians(-90 - 60 + 5), 26, 5), (math.radians(-90 + 60), 38, 3)):
        d.line((c, c, c + math.cos(ang) * ln, c + math.sin(ang) * ln), fill=(20, 20, 24), width=wd)
    d.ellipse((c - 4, c - 4, c + 4, c + 4), fill=(20, 20, 24))
    return im


# ---------------------------------------------------------------- F: Turkish flag (126 x 84), tuğra medallion
def flag():
    w, h = 126, 84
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
    for txt, y, sz in (("KAPTAN-I DERYA", 20, 15), ("KILIÇ ALİ PAŞA CAMİİ", 47, 22), ("MİMAR SİNAN 1580-1587", 74, 13)):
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


# ---------------------------------------------------------------- H: İznik tile lunette, fanlight
def tile():
    w, h = 64, 48
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.pieslice((0, 0, w - 1, 2 * h - 2), 180, 360, fill=(246, 244, 238))
    d.rectangle((0, h - 1, w - 1, h - 1), fill=(246, 244, 238))
    blue, turq, red = (34, 76, 160), (40, 150, 160), (196, 50, 40)
    d.arc((2, 2, w - 3, 2 * h - 4), 180, 360, fill=blue, width=4)
    c = (w / 2, h - 2)
    for k in range(5):
        a = math.radians(200 + k * 35)
        x, y = c[0] + math.cos(a) * 20, c[1] + math.sin(a) * 20
        d.line((c[0], c[1], x, y), fill=turq, width=2)
        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=blue if k % 2 else red)
    d.ellipse((c[0] - 7, c[1] - 7, c[0] + 7, c[1] + 7), fill=red)
    return im


def fanlight():
    w, h = 92, 46
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.pieslice((0, 0, w - 1, 2 * h - 2), 180, 360, fill=(54, 76, 86))
    c = (w / 2, h - 1)
    wood = (120, 62, 34)
    for k in range(9):
        a = math.radians(180 + k * 22.5)
        d.line((c[0], c[1], c[0] + math.cos(a) * w / 2, c[1] + math.sin(a) * h), fill=wood, width=3)
    d.arc((0, 0, w - 1, 2 * h - 2), 180, 360, fill=wood, width=4)
    d.arc((w / 2 - 14, h - 14, w / 2 + 14, h + 14), 180, 360, fill=wood, width=3)
    d.rectangle((0, h - 3, w - 1, h - 1), fill=wood)
    return im


# ---------------------------------------------------------------- I: iron railing panel (tiles horizontally)
def railing():
    """Cream-painted Ottoman railing: two rails, bars with spear tips, a ring band. Alpha cut-out; vertex colour
    tints it (cream at Nusretiye, near-black at Kılıç Ali Paşa)."""
    w, h = 72, 92
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = (236, 226, 196, 255)
    for x in range(6, w, 12):
        d.rectangle((x - 2, 8, x + 1, h - 3), fill=c)
        d.polygon([(x - 4, 9), (x - 0.5, 0), (x + 3, 9)], fill=c)
        d.ellipse((x + 2, 30, x + 10, 38), outline=c, width=2)
    d.rectangle((0, 12, w - 1, 15), fill=c)
    d.rectangle((0, 40, w - 1, 42), fill=c)
    d.rectangle((0, h - 9, w - 1, h - 5), fill=c)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    band_inscription()                       # (4, 4, 504, 56)
    band_arcade()                            # (4, 64, 504, 56)
    put("relief_tree", 4, 128, relief_panel("tree"), 2)
    put("relief_vase", 102, 128, relief_panel("vase"), 2)
    put("soffit", 202, 128, soffit(), 2)
    put("clock", 334, 128, clock())
    put("flag", 202, 262, flag(), 2)
    put("tugra", 336, 262, tugra())
    put("plaque_kap", 4, 354, plaque_kap())
    put("plaque_nus", 266, 362, plaque_nus(), 2)
    put("kitabe", 266, 430, kitabe(), 2)
    put("tile", 4, 456, tile())
    put("fanlight", 78, 456, fanlight())
    put("railing", 434, 262, railing())
    img.save(os.path.join(OUT, "slot8.png"))
    with open(os.path.join(OUT, "rects.json"), "w", encoding="utf-8") as f:
        json.dump(RECTS, f, indent=1)
    print("atlas slot8:", len(RECTS), "images")


if __name__ == "__main__":
    main()
