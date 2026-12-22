# Draws atlas slot 4 of the landmark atlas (galata group): 512 x 512 RGBA, assets/raw/map/landmarks/galata/atlas/slot4.png.
# Run with the system Python (Pillow):  python assets/raw/map/landmarks/galata/make_atlas.py
# Everything is drawn here (no photos): the tower's inscription panel (photo layout, its script worn to unreadable
# lines) and door frieze, the gallery's wrought-iron scroll panel (alpha cut-out), the info board, the shop and street
# signs (real lettering, Arial Bold), and three shop-window displays (instruments, souvenirs). RECTS below is the
# layout the Blender build reads (gl_atlas.py keeps the same numbers).
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "atlas", "slot4.png")
FB = "C:/Windows/Fonts/arialbd.ttf"
FR = "C:/Windows/Fonts/arial.ttf"
FS = "C:/Windows/Fonts/georgiab.ttf"
S = 4   # supersampling

RECTS = {   # x, y, w, h inside the slot (y from the top); every rect keeps >= 4 px clear of its neighbours
    "inscr": (4, 4, 200, 108), "frieze": (4, 118, 200, 26), "rail": (212, 4, 128, 80), "stele": (412, 4, 96, 140),
    "kam_rail": (212, 90, 128, 54), "blade0": (346, 4, 29, 140), "blade1": (379, 4, 29, 140),
    "sign0": (4, 150, 248, 38), "sign1": (260, 150, 248, 38), "sign2": (4, 194, 248, 38), "sign3": (260, 194, 248, 38),
    "sign4": (4, 238, 248, 38), "sign5": (260, 238, 248, 38), "sign6": (4, 282, 248, 38), "sign7": (260, 282, 248, 38),
    "sign8": (4, 326, 248, 38), "plate": (260, 326, 84, 38), "goods": (4, 370, 76, 38), "kam_plaque": (84, 370, 40, 25), "bufe": (130, 370, 122, 38), "sign11": (260, 370, 248, 38),
    "disp0": (4, 414, 164, 94), "disp1": (174, 414, 164, 94), "disp2": (344, 414, 164, 94),
}
SIGNS = [   # text, board colour, letter colour, frame colour, sub line
    ("GALATA MÜZİK", (150, 28, 30), (255, 214, 120), (60, 20, 10), "müzik aletleri"),
    ("SAZ EVİ", (32, 70, 120), (255, 240, 210), (230, 190, 90), "bağlama · ud · saz"),
    ("GİTAR DÜNYASI", (25, 25, 30), (240, 240, 240), (200, 60, 50), "akustik · elektro"),
    ("DAVUL & ZİL", (190, 120, 30), (40, 20, 10), (90, 50, 20), "darbuka · bendir"),
    ("NEY ATÖLYESİ", (40, 95, 70), (250, 236, 200), (210, 180, 110), "ney · kaval"),
    ("PLAK & KASET", (230, 220, 200), (150, 30, 40), (40, 40, 40), "plak · kaset · pikap"),
    ("KULE KAHVESİ", (34, 72, 50), (250, 236, 200), (200, 160, 90), "Türk kahvesi · çay"),
    ("HEDİYELİK EŞYA", (120, 30, 80), (255, 226, 140), (250, 200, 90), "nazar · lamba · kilim"),
    ("Yüksek Kaldırım Cd.", (22, 60, 130), (255, 255, 255), (255, 255, 255), "Beyoğlu"),
    None,   # its rect carries the plate at Kamondo
    None,   # its rect carries the kiosk's goods and board and Kamondo's plaque
    ("AKUSTİK", (90, 60, 40), (250, 220, 150), (40, 25, 15), "keman · piyano · nota"),
]


def big(w, h, bg=(0, 0, 0, 0)):
    return Image.new("RGBA", (w * S, h * S), bg)


def put(slot, name, im):
    x, y, w, h = RECTS[name]
    slot.alpha_composite(im.resize((w, h), Image.LANCZOS), (x, y))


def font(path, px):
    return ImageFont.truetype(path, int(px))


def fit_text(d, text, path, max_w, max_h):
    px = max_h
    while px > 6:
        f = font(path, px)
        bb = d.textbbox((0, 0), text, font=f)
        if bb[2] - bb[0] <= max_w and bb[3] - bb[1] <= max_h:
            return f, bb
        px -= 1
    f = font(path, 6)
    return f, d.textbbox((0, 0), text, font=f)


def worn(d, x0, y0, x1, y1, rng):
    """A line of carved script weathered beyond reading: a band of short, faint, slanting nicks, no letter shapes."""
    ym, h = (y0 + y1) / 2, y1 - y0
    d.line([(x0, ym + h * 0.12), (x1, ym + h * 0.12)], fill=(204, 192, 164, 255), width=int(h * 0.3))
    x = x0
    while x < x1:
        t, up = h * (0.15 + 0.3 * rng.random()), h * (0.1 + 0.3 * rng.random())
        d.line([(x, ym + h * 0.25), (min(x + t, x1), ym - up)], fill=rng.choice([(190, 174, 136, 255), (178, 166, 142, 255), (208, 194, 160, 255)]), width=S)
        x += h * (0.16 + 0.2 * rng.random())


def inscription():
    W, H = 200 * S, 108 * S
    im = big(200, 108)
    d = ImageDraw.Draw(im)
    marble, edge, gold = (236, 230, 216, 255), (196, 188, 172, 255), (206, 184, 132, 255)
    # outline: scrolled top (cartouche) over a rectangular panel
    top = []
    for i in range(41):
        t = i / 40
        x = W * (0.07 + 0.86 * t)
        y = H * (0.42 - 0.3 * math.sin(math.pi * t) ** 0.7) - H * 0.06 * math.sin(3 * math.pi * t) ** 2
        top.append((x, y))
    poly = [(W * 0.02, H), (W * 0.02, H * 0.44), (W * 0.07, H * 0.42)] + top + [(W * 0.93, H * 0.42), (W * 0.98, H * 0.44), (W * 0.98, H)]
    d.polygon(poly, fill=marble, outline=edge)
    d.line(top, fill=edge, width=3 * S)
    # shell crest at the top
    cx, cy = W * 0.5, H * 0.12
    for k in range(9):
        a = math.pi * (0.1 + 0.8 * k / 8)
        d.line([(cx, cy + H * 0.08), (cx - math.cos(a) * W * 0.06, cy + H * 0.08 - math.sin(a) * H * 0.13)], fill=edge, width=2 * S)
    # oval medallion (blank: its relief is gone in the photos) + two star rosettes
    d.ellipse([W * 0.43, H * 0.2, W * 0.57, H * 0.38], outline=edge, width=2 * S)
    rng = random.Random(7)
    for sx in (0.33, 0.67):
        for k in range(6):
            a = TAU6 * k
            d.line([(W * sx, H * 0.3), (W * sx + math.cos(a) * W * 0.025, H * 0.3 + math.sin(a) * W * 0.025)], fill=edge, width=2 * S)
    # the panel: a 4 x 4 grid of cartouches with worn script, a header line with three medallions, the date line
    d.rectangle([W * 0.05, H * 0.44, W * 0.95, H * 0.97], outline=edge, width=2 * S)
    for k, sx in enumerate((0.2, 0.5, 0.8)):
        d.ellipse([W * (sx - 0.06), H * 0.47, W * (sx + 0.06), H * 0.55], outline=gold, width=2 * S)
        worn(d, W * (sx - 0.045), H * 0.475, W * (sx + 0.045), H * 0.545, rng)
    for r in range(4):
        for c in range(4):
            x0, x1 = W * (0.07 + 0.22 * c), W * (0.07 + 0.22 * c + 0.2)
            y0, y1 = H * (0.575 + 0.088 * r), H * (0.575 + 0.088 * r + 0.075)
            d.rounded_rectangle([x0, y0, x1, y1], radius=int(H * 0.035), fill=(226, 218, 200, 255), outline=edge, width=S)
            worn(d, x0 + 5 * S, y0 + 1.5 * S, x1 - 5 * S, y1 - 1.5 * S, rng)
    for sx in (0.12, 0.5, 0.88):
        worn(d, W * (sx - 0.05), H * 0.93, W * (sx + 0.05), H * 0.965, rng)
    return im


TAU6 = math.pi / 3


def frieze():
    im = big(200, 26)
    W, H = 200 * S, 26 * S
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, H], fill=(232, 226, 212, 255))
    d.line([(0, 2 * S), (W, 2 * S)], fill=(200, 192, 176, 255), width=2 * S)
    d.line([(0, H - 2 * S), (W, H - 2 * S)], fill=(200, 192, 176, 255), width=2 * S)
    sh = (176, 166, 150, 255)
    for k in range(3):   # rosettes over the pilasters and the middle, swags between them (refs 09, 12)
        cx = W * (0.07 + 0.43 * k)
        for a in range(12):
            t = TAU6 / 2 * a
            d.ellipse([cx + math.cos(t) * H * 0.2 - 2.5 * S, H / 2 + math.sin(t) * H * 0.2 - 2.5 * S,
                       cx + math.cos(t) * H * 0.2 + 2.5 * S, H / 2 + math.sin(t) * H * 0.2 + 2.5 * S], outline=sh, width=S)
        d.ellipse([cx - 3 * S, H / 2 - 3 * S, cx + 3 * S, H / 2 + 3 * S], fill=sh)
        if k < 2:
            x0, x1 = cx + W * 0.09, cx + W * 0.34
            d.arc([x0, H * 0.05, x1, H * 0.85], 20, 160, fill=sh, width=3 * S)
            d.arc([x0 + 3 * S, H * 0.12, x1 - 3 * S, H * 0.78], 25, 155, fill=(200, 190, 172, 255), width=2 * S)
    return im


def rail():
    """Wrought-iron gallery railing between two piers: wooden handrail on top, lyre / S scrolls, alpha elsewhere."""
    W, H = 128 * S, 80 * S
    im = big(128, 80)
    d = ImageDraw.Draw(im)
    iron = (28, 26, 30, 255)
    lw = 3 * S
    d.rectangle([0, 0, W, 7 * S], fill=(92, 48, 28, 255))            # wooden handrail
    d.rectangle([0, 7 * S, W, 10 * S], fill=iron)
    d.rectangle([0, H - 6 * S, W, H], fill=iron)                       # bottom bar
    d.rectangle([0, H * 0.56, W, H * 0.56 + 2 * S], fill=iron)         # middle bar
    n = 4
    for k in range(n):
        x0, x1 = W * k / n, W * (k + 1) / n
        cx = (x0 + x1) / 2
        d.line([(x0, 10 * S), (x0, H)], fill=iron, width=lw)
        # lyre: two opposed C scrolls in the upper field
        d.arc([x0 + 2 * S, 12 * S, cx + 2 * S, H * 0.56], 270, 90, fill=iron, width=lw)
        d.arc([cx - 2 * S, 12 * S, x1 - 2 * S, H * 0.56], 90, 270, fill=iron, width=lw)
        d.ellipse([cx - 3 * S, H * 0.3 - 3 * S, cx + 3 * S, H * 0.3 + 3 * S], fill=iron)
        # S scroll in the lower field
        d.arc([x0 + 3 * S, H * 0.58, cx + 3 * S, H * 0.8], 180, 360, fill=iron, width=lw)
        d.arc([cx - 3 * S, H * 0.76, x1 - 3 * S, H - 6 * S], 0, 180, fill=iron, width=lw)
    d.line([(W - 1, 10 * S), (W - 1, H)], fill=iron, width=lw)
    return im


def kam_rail():
    """Plain balcony railing (Kamondo top terrace, viewing terrace): bars, two rails, a scroll every third bar."""
    W, H = 128 * S, 54 * S
    im = big(128, 54)
    d = ImageDraw.Draw(im)
    iron = (32, 32, 36, 255)
    d.rectangle([0, 0, W, 5 * S], fill=iron)
    d.rectangle([0, H - 5 * S, W, H], fill=iron)
    for k in range(17):
        x = W * k / 16
        d.line([(x, 0), (x, H)], fill=iron, width=2 * S)
        if k % 3 == 1 and k < 16:
            d.arc([x, H * 0.3, x + W / 16 * 2, H * 0.7], 180, 360, fill=iron, width=2 * S)
    return im


def stele():
    W, H = 96 * S, 140 * S
    im = big(96, 140, (64, 50, 36, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([3 * S, 3 * S, W - 3 * S, H - 3 * S], outline=(196, 160, 90, 255), width=2 * S)
    f, bb = fit_text(d, "GALATA", FS, W * 0.8, H * 0.11)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], H * 0.06), "GALATA", font=f, fill=(236, 200, 120, 255))
    f, bb = fit_text(d, "KULESİ", FS, W * 0.8, H * 0.11)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], H * 0.19), "KULESİ", font=f, fill=(236, 200, 120, 255))
    d.line([(W * 0.15, H * 0.35), (W * 0.85, H * 0.35)], fill=(196, 160, 90, 255), width=S)
    rng = random.Random(3)
    y = H * 0.41
    while y < H * 0.92:     # body text as grey lines (not readable at game scale)
        x1 = W * (0.12 + 0.76 * (0.7 + 0.3 * rng.random()))
        d.line([(W * 0.12, y), (x1, y)], fill=(200, 190, 170, 255), width=int(1.6 * S))
        y += H * 0.035
    return im


def sign(i):
    text, bg, fg, fr, sub = SIGNS[i]
    W, H = 248 * S, 38 * S
    street = i == 8
    im = big(248, 38)
    d = ImageDraw.Draw(im)
    rad = 3 * S if street else 6 * S
    d.rounded_rectangle([0, 0, W - 1, H - 1], radius=rad, fill=bg + (255,))
    d.rounded_rectangle([2 * S, 2 * S, W - 2 * S - 1, H - 2 * S - 1], radius=rad, outline=fr + (255,), width=2 * S)
    if sub:
        f, bb = fit_text(d, text, FB, W * 0.88, H * (0.42 if street else 0.46))
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], H * (0.17 if street else 0.14) - bb[1]), text, font=f, fill=fg + (255,))
        f2, bb2 = fit_text(d, sub, FR if not street else FB, W * 0.8, H * (0.2 if street else 0.26))
        d.text(((W - (bb2[2] - bb2[0])) / 2 - bb2[0], H * (0.68 if street else 0.64) - bb2[1]), sub, font=f2, fill=fg + (255,))
    else:
        f, bb = fit_text(d, text, FB, W * 0.88, H * 0.62)
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], (H - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=fg + (255,))
    return im


def goods():
    """The kiosk's counter: a simit stand, tulip glasses of tea, water bottles."""
    W, H = 76 * S, 38 * S
    im = big(76, 38)
    d = ImageDraw.Draw(im)
    for y in range(H):
        k = 1 - 0.35 * y / H
        d.line([(0, y), (W, y)], fill=(int(250 * k), int(222 * k), int(170 * k), 255))
    d.rectangle([0, H * 0.47, W, H * 0.52], fill=(150, 96, 54, 255))
    d.rectangle([0, H * 0.92, W, H], fill=(150, 96, 54, 255))
    for row, y in enumerate((0.28, 0.72)):          # rings of sesame bread on two shelves
        for k in range(4):
            x, r = W * (0.09 + 0.115 * k), H * 0.17
            d.ellipse([x - r, H * y - r, x + r, H * y + r], fill=(176, 98, 36, 255))
            d.ellipse([x - r * 0.72, H * y - r * 0.78, x + r * 0.72, H * y + r * 0.66], fill=(212, 140, 60, 255))
            d.ellipse([x - r * 0.36, H * y - r * 0.36, x + r * 0.36, H * y + r * 0.36], fill=(110, 66, 36, 255))
    for k in range(4):                               # tea
        x = W * (0.58 + 0.115 * k)
        d.ellipse([x - H * 0.11, H * 0.43, x + H * 0.11, H * 0.48], fill=(245, 245, 245, 255))
        d.polygon([(x - H * 0.075, H * 0.14), (x + H * 0.075, H * 0.14), (x + H * 0.045, H * 0.28), (x + H * 0.07, H * 0.44),
                   (x - H * 0.07, H * 0.44), (x - H * 0.045, H * 0.28)], fill=(178, 40, 22, 255))
    for k in range(5):                               # water
        x = W * (0.56 + 0.095 * k)
        d.rounded_rectangle([x - H * 0.06, H * 0.64, x + H * 0.06, H * 0.92], radius=2 * S, fill=(120, 190, 232, 255))
        d.rectangle([x - H * 0.06, H * 0.74, x + H * 0.06, H * 0.83], fill=(250, 250, 250, 255))
        d.rectangle([x - H * 0.03, H * 0.58, x + H * 0.03, H * 0.64], fill=(30, 90, 190, 255))
    return im


def kam_plaque():
    """The brushed steel plate in Kamondo's upper niche; no photo shows its wording, so only faint lines."""
    W, H = 40 * S, 25 * S
    im = big(40, 25)
    d = ImageDraw.Draw(im)
    for x in range(W):       # sheen of the bowed sheet
        k = 0.72 + 0.28 * math.exp(-((x / W - 0.36) / 0.2) ** 2)
        d.line([(x, 0), (x, H)], fill=(int(226 * k), int(232 * k), int(238 * k), 255))
    d.rectangle([0, 0, W - 1, H - 1], outline=(120, 124, 128, 255), width=S)
    for k in range(5):
        y, m = H * (0.24 + 0.14 * k), W * (0.16 + 0.08 * (k % 2))
        d.line([(m, y), (W - m, y)], fill=(150, 154, 160, 255), width=S)
    return im


def plate():
    """Street plate of the municipality on Kamondo Han's round corner, wording and colours of refs/kamondo 02 and 05."""
    W, H = 84 * S, 38 * S
    im = big(84, 38, (166, 30, 46, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, H * 0.8, W, H], fill=(104, 70, 150, 255))
    d.rectangle([0, H * 0.76, W, H * 0.81], fill=(240, 240, 240, 255))
    for text, y, h in (("BEREKETZADE", 0.07, 0.24), ("MEDRESESİ", 0.34, 0.24), ("SOKAĞI", 0.61, 0.13), ("BEYOĞLU", 0.85, 0.11)):
        f, bb = fit_text(d, text, FB, W * 0.88, H * h)
        d.text((W * 0.06 - bb[0], H * y - bb[1]), text, font=f, fill=(255, 255, 255, 255))
    return im


def bufe():
    W, H = 122 * S, 38 * S
    im = big(122, 38)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, H], fill=(196, 34, 34, 255))
    d.rectangle([0, H * 0.86, W, H], fill=(255, 255, 255, 255))
    f, bb = fit_text(d, "KULE BÜFE", FB, W * 0.86, H * 0.42)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], H * 0.1 - bb[1]), "KULE BÜFE", font=f, fill=(255, 255, 255, 255))
    f, bb = fit_text(d, "simit · çay · su", FB, W * 0.8, H * 0.2)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], H * 0.6 - bb[1]), "simit · çay · su", font=f, fill=(255, 226, 140, 255))
    return im


def blade(text, bg, fg, fr):
    """Tall board read from top to bottom, one letter per line (hangs across the stairs of Yüksek Kaldırım)."""
    W, H = 29 * S, 140 * S
    im = big(29, 140)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, H], fill=bg + (255,))
    d.rectangle([1.5 * S, 1.5 * S, W - 1.5 * S, H - 1.5 * S], outline=fr + (255,), width=int(1.5 * S))
    n = len(text)
    ch = H * 0.92 / n
    for k, c in enumerate(text):
        f = font(FB, ch * 0.8)
        bb = d.textbbox((0, 0), "Ü", font=f)
        w = d.textlength(c, font=f)
        d.text(((W - w) / 2, H * 0.04 + ch * k + ch * 0.06 - bb[1]), c, font=f, fill=fg + (255,))
    return im


def display(kind):
    """Lit shop window: guitars and saz (0), drums, neys and records (1) or souvenirs (2) as simple painted silhouettes."""
    W, H = 164 * S, 94 * S
    im = big(164, 94)
    d = ImageDraw.Draw(im)
    top, low = ((206, 222, 224), (112, 140, 150)) if kind == 1 else ((250, 214, 150), (190, 144, 90))
    for y in range(H):   # back-lit gradient
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, low)) + (255,))
    d.rectangle([0, H * 0.86, W, H], fill=(120, 80, 50, 255))          # shelf / floor
    rng = random.Random(11 + kind)
    if kind == 0:
        x = W * 0.06
        while x < W * 0.92:
            col = rng.choice([(150, 80, 30), (190, 120, 50), (90, 50, 25), (200, 60, 40), (40, 40, 45), (230, 190, 110)])
            if rng.random() < 0.6:     # guitar: body + neck
                bw = W * 0.09
                cy = H * 0.62
                d.ellipse([x, cy, x + bw, cy + H * 0.2], fill=col + (255,))
                d.ellipse([x + bw * 0.12, cy - H * 0.1, x + bw * 0.88, cy + H * 0.06], fill=col + (255,))
                d.rectangle([x + bw * 0.44, H * 0.12, x + bw * 0.56, cy], fill=(60, 35, 20, 255))
                d.ellipse([x + bw * 0.38, cy + H * 0.04, x + bw * 0.62, cy + H * 0.1], fill=(30, 20, 15, 255))
                x += bw * 1.25
            else:              # bağlama / ud: pear body, long neck
                bw = W * 0.08
                d.ellipse([x, H * 0.55, x + bw, H * 0.84], fill=col + (255,))
                d.rectangle([x + bw * 0.43, H * 0.1, x + bw * 0.57, H * 0.6], fill=(70, 40, 20, 255))
                x += bw * 1.3
    elif kind == 1:
        d.rectangle([0, H * 0.4, W, H * 0.44], fill=(120, 80, 50, 255))
        for k in range(5):     # records on the upper shelf
            x, r = W * (0.05 + 0.185 * k), H * 0.15
            d.rectangle([x, H * 0.08, x + 2 * r, H * 0.4], fill=((200, 60, 50), (240, 190, 70), (50, 110, 170))[k % 3] + (255,))
            d.ellipse([x + r * 0.2, H * 0.1, x + r * 1.8, H * 0.1 + r * 1.6], fill=(24, 24, 28, 255))
            d.ellipse([x + r * 0.8, H * 0.1 + r * 0.6, x + r * 1.2, H * 0.1 + r], fill=(240, 220, 180, 255))
        for k, x in enumerate((0.04, 0.2, 0.58, 0.8)):
            x, bw, col = W * x, W * 0.13, ((178, 40, 36), (206, 140, 50), (40, 96, 90), (120, 66, 34))[k]
            if k % 2:          # darbuka
                d.polygon([(x, H * 0.56), (x + bw, H * 0.56), (x + bw * 0.68, H * 0.7), (x + bw * 0.8, H * 0.86),
                           (x + bw * 0.2, H * 0.86), (x + bw * 0.32, H * 0.7)], fill=col + (255,))
                d.ellipse([x, H * 0.52, x + bw, H * 0.6], fill=(240, 232, 214, 255))
            else:              # davul with its zigzag lacing
                d.rectangle([x, H * 0.6, x + bw, H * 0.86], fill=col + (255,))
                d.ellipse([x, H * 0.55, x + bw, H * 0.65], fill=(240, 232, 214, 255))
                pts = [(x + bw * i / 6, H * (0.64 if i % 2 else 0.84)) for i in range(7)]
                d.line(pts, fill=(240, 226, 190, 255), width=S)
        for k in range(5):     # neys and zurnas leaning on the wall
            x = W * (0.37 + 0.035 * k)
            d.line([(x, H * 0.86), (x + W * 0.012, H * 0.48)], fill=((222, 184, 110), (150, 92, 44))[k % 2] + (255,), width=3 * S)
    else:
        for k in range(14):    # mosaic lamps hanging from the top
            x = W * (0.04 + 0.07 * k)
            y = H * (0.15 + 0.15 * (k % 3))
            d.line([(x + W * 0.025, 0), (x + W * 0.025, y)], fill=(60, 40, 30, 255), width=S)
            col = rng.choice([(220, 60, 60), (60, 120, 220), (240, 180, 60), (80, 180, 120), (180, 80, 200)])
            d.ellipse([x, y, x + W * 0.05, y + H * 0.12], fill=col + (255,))
        for k in range(9):     # nazar beads on the shelf
            x = W * (0.05 + 0.1 * k)
            r = H * 0.07
            d.ellipse([x, H * 0.7, x + 2 * r, H * 0.7 + 2 * r], fill=(30, 70, 190, 255))
            d.ellipse([x + r * 0.45, H * 0.7 + r * 0.45, x + r * 1.55, H * 0.7 + r * 1.55], fill=(250, 250, 250, 255))
            d.ellipse([x + r * 0.75, H * 0.7 + r * 0.75, x + r * 1.25, H * 0.7 + r * 1.25], fill=(20, 20, 40, 255))
    # glass sheen + frame mullion
    d.line([(W * 0.5, 0), (W * 0.5, H)], fill=(60, 40, 25, 255), width=2 * S)
    return im


def main():
    slot = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    put(slot, "inscr", inscription())
    put(slot, "frieze", frieze())
    put(slot, "rail", rail())
    put(slot, "kam_rail", kam_rail())
    put(slot, "stele", stele())
    for i in range(len(SIGNS)):
        if SIGNS[i]:
            put(slot, f"sign{i}", sign(i))
    put(slot, "goods", goods())
    put(slot, "kam_plaque", kam_plaque())
    put(slot, "plate", plate())
    put(slot, "bufe", bufe())
    put(slot, "blade0", blade("MÜZİK", (150, 28, 30), (255, 226, 150), (255, 226, 150)))
    put(slot, "blade1", blade("GİTAR", (24, 60, 110), (255, 255, 255), (240, 190, 70)))
    for k in range(3):
        put(slot, f"disp{k}", display(k))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    slot.save(OUT)
    print("ATLAS", OUT)


if __name__ == "__main__":
    main()
