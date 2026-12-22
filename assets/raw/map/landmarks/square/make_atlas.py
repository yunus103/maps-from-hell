# Draws the square group's atlas slot (lm_lib.SLOTS["square"] = [11]): atlas/slot11.png, 512 x 512 RGBA.
#   python -I assets/raw/map/landmarks/square/make_atlas.py
# Painted panels for detail that geometry cannot carry at game scale: the Kartal statue's stainless tube ends, the
# iskele portal (keel arch with its lattice, the "BEŞİKTAŞ İSKELESİ" band, the çini calligraphy frieze, çini tiles,
# the tower's lattice window), the Barbaros inscription and bronze reliefs, the Kartal plaque and the Turkish flag.
# RECTS below is the single source of the pixel rects; build_square.py imports it. Every sub-image keeps a 4 px bleed
# (painted, or transparent where the geometry is cut out); the geometry maps the inner rect.
import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = "C:/Windows/Fonts/"
SS = 4  # supersampling

RECTS = {  # name: (x, y, w, h) in slot pixels from the slot's top-left (outer rect incl. the 4 px bleed)
    "tubes": (0, 0, 256, 256),
    "tympanum": (256, 0, 256, 136),
    "sign": (256, 136, 256, 40),
    "frieze": (256, 176, 256, 40),
    "cini": (0, 256, 128, 128),
    "lattice": (128, 256, 64, 128),
    "inscription": (256, 216, 256, 96),
    "relief_a": (0, 384, 128, 96),
    "relief_b": (128, 384, 128, 96),
    "plaque": (256, 312, 128, 40),
    "flag": (384, 312, 128, 88),
    "sh_sign": (256, 400, 256, 48),
    "tubes_side": (192, 256, 64, 128),
}
M = 4


def inner(name):
    x, y, w, h = RECTS[name]
    return (x + M, y + M, w - 2 * M, h - 2 * M)


def canvas(w, h, bg=(0, 0, 0, 0)):
    im = Image.new("RGBA", (w * SS, h * SS), bg)
    return im, ImageDraw.Draw(im)


def down(im):
    return im.resize((im.width // SS, im.height // SS), Image.LANCZOS)


def font(name, px):
    return ImageFont.truetype(FONTS + name, int(px * SS))


def tubes(w, h, side=False):
    """Stainless tube ends in staggered rows: a bright rim, the dark bore, a soft highlight (the wing faces)."""
    rng = random.Random(7)
    im, d = canvas(w, h, (88, 92, 98, 255))
    if side:  # long tube flanks (the back of the legs / body): vertical cylinders
        n = 7
        cw = w * SS / n
        for i in range(n + 1):
            x0 = i * cw - cw * 0.5
            for k in range(int(cw)):
                t = k / cw
                v = int(120 + 120 * math.sin(math.pi * t) ** 0.6 * (0.75 + 0.25 * math.cos(6.0 * t)))
                d.line([(x0 + k, 0), (x0 + k, h * SS)], fill=(v, v + 3, v + 8, 255))
        return down(im)
    r = 8.6 * SS
    dx, dy = 2 * r * 0.97, 2 * r * 0.8
    rows = int(h * SS / dy) + 2
    cols = int(w * SS / dx) + 2
    for j in range(-1, rows):
        for i in range(-1, cols):
            cx = i * dx + (dx / 2 if j % 2 else 0) + rng.uniform(-0.5, 0.5) * SS
            cy = j * dy + rng.uniform(-0.5, 0.5) * SS
            rr = r * rng.uniform(0.95, 1.03)
            ry = rr * 0.84
            d.ellipse([cx - rr + 1.5 * SS, cy - ry + 2.5 * SS, cx + rr + 1.5 * SS, cy + ry + 2.5 * SS], fill=(52, 55, 62, 255))
            for k in range(7, 0, -1):  # rim: graded bright steel, lit from the top-left
                f = k / 7
                v = int(168 + 84 * (1 - f) ** 1.5)
                o = (1 - f) * 1.2 * SS
                d.ellipse([cx - rr * f - o, cy - ry * f - o, cx + rr * f - o, cy + ry * f - o], fill=(v, v + 2, v + 5, 255))
            br, bry = rr * 0.6, ry * 0.58
            d.ellipse([cx - br, cy - bry, cx + br, cy + bry], fill=(92, 97, 106, 255))          # bore wall
            d.ellipse([cx - br * 0.8, cy - bry * 0.55, cx + br * 0.9, cy + bry * 0.95], fill=(150, 156, 166, 255))  # lit far wall
            d.ellipse([cx - br * 0.55, cy - bry * 0.7, cx + br * 0.45, cy + bry * 0.25], fill=(70, 74, 82, 255))  # deep shadow
            d.arc([cx - rr * 0.8, cy - ry * 0.8, cx + rr * 0.8, cy + ry * 0.8], 200, 250, fill=(255, 255, 252, 255), width=int(1.6 * SS))
    return down(im)


def keel_arch(w, h, pad):
    """Points of the portal's low keel arch filling a w x h box: springs at the bottom corners, a nearly round
    shoulder and a slight point at the apex (top centre)."""
    x0, x1, y_spring, y_apex = pad, w - pad, h - pad, pad
    cx, rx = (x0 + x1) / 2, (x1 - x0) / 2
    ry = (y_spring - y_apex) * 0.9
    pts = []
    for k in range(0, 33):
        t = k / 32
        x = cx - rx * math.cos(math.pi / 2 * t)
        y = y_spring - ry * math.sin(math.pi / 2 * t) - (y_spring - y_apex - ry) * max(0.0, (t - 0.55) / 0.45) ** 2
        pts.append((x, y))
    right = [(2 * cx - x, y) for x, y in reversed(pts[:-1])]
    return pts + right


def tympanum(w, h):
    im, d = canvas(w, h)
    P = lambda pts: [(x * SS, y * SS) for x, y in pts]
    outer = keel_arch(w, h, 1)
    d.polygon(P(outer), fill=(42, 170, 200, 255))           # turquoise tile outline
    mid = keel_arch(w, h, 5)
    d.polygon(P(mid), fill=(226, 224, 216, 255))             # stone voussoir band
    glass = keel_arch(w, h, 13)
    d.polygon(P(glass), fill=(46, 54, 66, 255))              # dark glass behind the lattice
    # star / octagon lattice: a square grid rotated 45 deg plus octagon rings, white bars, clipped to the glass
    lat, ld = canvas(w, h)
    step = 17 * SS
    bw = int(2.6 * SS)
    for k in range(-20, 30):
        ld.line([(k * step, 0), (k * step + h * SS, h * SS)], fill=(240, 240, 236, 255), width=bw)
        ld.line([(k * step, 0), (k * step - h * SS, h * SS)], fill=(240, 240, 236, 255), width=bw)
    for i in range(-2, 16):
        for j in range(-2, 12):
            cx, cy = i * step + step / 2, j * step
            rr = step * 0.33
            oct_ = [(cx + rr * math.cos(math.pi / 8 + k * math.pi / 4), cy + rr * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)]
            ld.polygon(oct_, outline=(240, 240, 236, 255), width=bw)
    # frame bars round the lattice following the arch
    mask = Image.new("L", lat.size, 0)
    ImageDraw.Draw(mask).polygon(P(glass), fill=255)
    im.paste(lat, (0, 0), Image.composite(lat, Image.new("RGBA", lat.size), mask).split()[3])
    d.line(P(glass) + [P(glass)[0]], fill=(240, 240, 236, 255), width=int(4 * SS))
    d.line([(13 * SS, (h - 13) * SS), ((w - 13) * SS, (h - 13) * SS)], fill=(240, 240, 236, 255), width=int(4 * SS))
    return down(im)


def anchor(d, cx, cy, s, col):
    d.line([(cx, cy - s), (cx, cy + s)], fill=col, width=max(1, int(s * 0.22)))
    d.line([(cx - s * 0.5, cy - s * 0.55), (cx + s * 0.5, cy - s * 0.55)], fill=col, width=max(1, int(s * 0.2)))
    d.arc([cx - s * 0.85, cy - s * 0.2, cx + s * 0.85, cy + s * 1.05], 20, 160, fill=col, width=max(1, int(s * 0.22)))
    d.ellipse([cx - s * 0.22, cy - s * 1.25, cx + s * 0.22, cy - s * 0.82], outline=col, width=max(1, int(s * 0.14)))


def sign(w, h):
    im, d = canvas(w, h, (240, 234, 214, 255))
    d.rectangle([0, 0, w * SS - 1, h * SS - 1], outline=(120, 104, 84, 255), width=3 * SS)
    f = font("georgiab.ttf", 18)
    txt = "BEŞİKTAŞ  İSKELESİ"
    bb = d.textbbox((0, 0), txt, font=f)
    tw = bb[2] - bb[0]
    d.text(((w * SS - tw) / 2 - bb[0], (h * SS - (bb[3] - bb[1])) / 2 - bb[1]), txt, font=f, fill=(30, 36, 58, 255))
    for cx in (15 * SS, (w - 15) * SS):
        anchor(d, cx, h * SS / 2 + 1 * SS, 7 * SS, (196, 46, 40, 255))
    return down(im)


def frieze(w, h):
    """Blue çini frieze: the Ottoman name panel in the middle, the two date panels (1267 / 1329) either side."""
    rng = random.Random(3)
    im, d = canvas(w, h, (205, 196, 176, 255))
    panels = [(4, 50), (56, 200), (206, 252)]
    for a, b in panels:
        d.rectangle([a * SS, 6 * SS, b * SS, (h - 6) * SS], fill=(28, 52, 128, 255), outline=(230, 228, 220, 255), width=2 * SS)
        for k in range(int((b - a) / 7)):  # tiny white floral dots
            x = (a + 4 + k * 7) * SS
            d.ellipse([x, 9 * SS, x + 2 * SS, 11 * SS], fill=(120, 170, 220, 255))
            d.ellipse([x, (h - 11) * SS, x + 2 * SS, (h - 9) * SS], fill=(120, 170, 220, 255))
    fd = font("arial.ttf", 16)
    for (a, b), t in ((panels[0], "١٢٦٧"), (panels[2], "١٣٢٩")):
        bb = d.textbbox((0, 0), t, font=fd)
        d.text((((a + b) / 2) * SS - (bb[2] - bb[0]) / 2 - bb[0], h * SS / 2 - (bb[3] - bb[1]) / 2 - bb[1]), t, font=fd, fill=(250, 250, 246, 255))
    # calligraphy: flowing white strokes with tall verticals (thuluth-like rhythm, not a real text)
    a, b = panels[1]
    x = (a + 10) * SS
    while x < (b - 10) * SS:
        hgt = rng.choice([8, 14, 18]) * SS
        base = (h / 2 + 6) * SS
        d.line([(x, base), (x, base - hgt)], fill=(250, 250, 246, 255), width=int(2.4 * SS))
        wv = rng.uniform(6, 12) * SS
        d.arc([x - wv * 0.1, base - 6 * SS, x + wv, base + 4 * SS], 0, 180, fill=(250, 250, 246, 255), width=int(2.2 * SS))
        if rng.random() < 0.5:
            d.ellipse([x + wv * 0.4, base - hgt * 0.6, x + wv * 0.4 + 3 * SS, base - hgt * 0.6 + 3 * SS], fill=(250, 250, 246, 255))
        x += wv * 0.9
    return down(im)


def cini(w, h):
    """İznik-style tile: white ground, cobalt and turquoise rosette with saz leaves, a border."""
    im, d = canvas(w, h, (236, 238, 234, 255))
    W_, H_ = w * SS, h * SS
    d.rectangle([0, 0, W_ - 1, H_ - 1], outline=(30, 60, 150, 255), width=7 * SS)
    d.rectangle([7 * SS, 7 * SS, W_ - 7 * SS, H_ - 7 * SS], outline=(40, 170, 190, 255), width=3 * SS)
    cx, cy = W_ / 2, H_ / 2
    for k in range(8):
        a = k * math.pi / 4
        px, py = cx + math.cos(a) * 30 * SS, cy + math.sin(a) * 30 * SS
        d.ellipse([px - 15 * SS, py - 9 * SS, px + 15 * SS, py + 9 * SS], fill=(36, 70, 170, 255))
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        px, py = cx + math.cos(a) * 22 * SS, cy + math.sin(a) * 22 * SS
        d.ellipse([px - 8 * SS, py - 8 * SS, px + 8 * SS, py + 8 * SS], fill=(40, 176, 196, 255))
    d.ellipse([cx - 16 * SS, cy - 16 * SS, cx + 16 * SS, cy + 16 * SS], fill=(196, 50, 44, 255))
    d.ellipse([cx - 8 * SS, cy - 8 * SS, cx + 8 * SS, cy + 8 * SS], fill=(240, 240, 236, 255))
    for qx, qy in ((0, 0), (W_, 0), (0, H_), (W_, H_)):  # corner quarter rosettes join into the next tile
        d.ellipse([qx - 24 * SS, qy - 24 * SS, qx + 24 * SS, qy + 24 * SS], fill=(36, 70, 170, 255))
        d.ellipse([qx - 12 * SS, qy - 12 * SS, qx + 12 * SS, qy + 12 * SS], fill=(40, 176, 196, 255))
    return down(im)


def lattice_window(w, h):
    """The square tower's tall window: stone frame, pointed head, white star grille over dark glass."""
    im, d = canvas(w, h, (214, 210, 200, 255))
    W_, H_ = w * SS, h * SS
    pts = [(8 * SS, H_ - 6 * SS), (8 * SS, 30 * SS), (W_ / 2, 8 * SS), (W_ - 8 * SS, 30 * SS), (W_ - 8 * SS, H_ - 6 * SS)]
    d.polygon(pts, fill=(40, 46, 58, 255))
    step = 11 * SS
    for k in range(-12, 24):
        d.line([(k * step, 0), (k * step + H_, H_)], fill=(232, 232, 228, 255), width=int(2 * SS))
        d.line([(k * step, 0), (k * step - H_, H_)], fill=(232, 232, 228, 255), width=int(2 * SS))
    d.polygon([(0, 0), (W_ / 2, 0), (W_ / 2, 8 * SS), (8 * SS, 30 * SS), (8 * SS, H_), (0, H_)], fill=(214, 210, 200, 255))
    d.polygon([(W_, 0), (W_ / 2, 0), (W_ / 2, 8 * SS), (W_ - 8 * SS, 30 * SS), (W_ - 8 * SS, H_), (W_, H_)], fill=(214, 210, 200, 255))
    d.rectangle([0, H_ - 6 * SS, W_, H_], fill=(214, 210, 200, 255))
    d.line(pts, fill=(120, 116, 108, 255), width=int(2 * SS))
    return down(im)


def inscription(w, h):
    rng = random.Random(11)
    im, d = canvas(w, h, (62, 66, 60, 255))
    W_, H_ = w * SS, h * SS
    d.rectangle([3 * SS, 3 * SS, W_ - 3 * SS, H_ - 3 * SS], outline=(150, 132, 96, 255), width=2 * SS)
    f = font("timesbd.ttf", 16)
    t = "BARBAROS HAYREDDİN PAŞA"
    bb = d.textbbox((0, 0), t, font=f)
    d.text(((W_ - (bb[2] - bb[0])) / 2 - bb[0], 9 * SS - bb[1]), t, font=f, fill=(226, 206, 150, 255))
    # four engraved verse lines (illegible strokes at this size), then the date and a laurel branch
    for k in range(4):
        y = (40 + k * 11) * SS
        x = (22 + rng.uniform(0, 8)) * SS
        end = (w - 22 - rng.uniform(0, 14)) * SS
        while x < end:
            ww = rng.uniform(5, 16) * SS
            d.rectangle([x, y, min(x + ww, end), y + 3 * SS], fill=(196, 178, 128, 255))
            x += ww + rng.uniform(2.5, 4.5) * SS
    fd = font("timesbd.ttf", 11)
    d.text((W_ - 46 * SS, H_ - 17 * SS), "1944", font=fd, fill=(226, 206, 150, 255))
    for k in range(6):
        x = (20 + k * 6) * SS
        d.ellipse([x, H_ - 13 * SS - (k % 2) * 3 * SS, x + 5 * SS, H_ - 10 * SS - (k % 2) * 3 * SS], fill=(196, 178, 128, 255))
    d.line([(18 * SS, H_ - 9 * SS), (58 * SS, H_ - 12 * SS)], fill=(196, 178, 128, 255), width=SS)
    return down(im)


def figure(d, cx, base, s, col, turban=False, arm=0.0):
    """Relief figure silhouette (head, torso, kaftan / legs), s = height in px (supersampled)."""
    hw = s * 0.12
    d.ellipse([cx - s * 0.07, base - s, cx + s * 0.07, base - s * 0.86], fill=col)
    if turban:
        d.ellipse([cx - s * 0.1, base - s * 1.06, cx + s * 0.1, base - s * 0.93], fill=col)
    d.polygon([(cx - hw, base - s * 0.84), (cx + hw, base - s * 0.84), (cx + hw * 1.5, base - s * 0.1), (cx - hw * 1.5, base - s * 0.1)], fill=col)
    d.rectangle([cx - hw * 0.9, base - s * 0.12, cx - hw * 0.25, base], fill=col)
    d.rectangle([cx + hw * 0.25, base - s * 0.12, cx + hw * 0.9, base], fill=col)
    d.line([(cx + hw, base - s * 0.78), (cx + hw + s * 0.25, base - s * (0.62 + arm))], fill=col, width=int(s * 0.06))


def relief(w, h, kind):
    rng = random.Random(5 if kind == "a" else 6)
    im, d = canvas(w, h, (58, 62, 56, 255))
    W_, H_ = w * SS, h * SS
    d.rectangle([2 * SS, 2 * SS, W_ - 2 * SS, H_ - 2 * SS], outline=(120, 120, 104, 255), width=3 * SS)
    lit = (124, 126, 110, 255)
    if kind == "a":  # Preveza: galleys with lateen sails on waves
        for k in range(3):
            cx = (24 + k * 40) * SS
            by = (64 - (k % 2) * 10) * SS
            d.polygon([(cx - 18 * SS, by), (cx + 18 * SS, by), (cx + 12 * SS, by + 7 * SS), (cx - 14 * SS, by + 7 * SS)], fill=lit)
            d.line([(cx, by), (cx, by - 34 * SS)], fill=lit, width=2 * SS)
            d.polygon([(cx - 14 * SS, by - 4 * SS), (cx + 2 * SS, by - 36 * SS), (cx + 2 * SS, by - 4 * SS)], fill=lit)
            for o in range(-3, 4):
                d.line([(cx + o * 5 * SS, by + 7 * SS), (cx + o * 5 * SS - 4 * SS, by + 13 * SS)], fill=lit, width=SS)
        for k in range(10):
            x = (6 + k * 12) * SS
            d.arc([x, (76 + rng.uniform(0, 3)) * SS, x + 12 * SS, (84 + rng.uniform(0, 3)) * SS], 180, 360, fill=lit, width=2 * SS)
    else:  # Barbaros before the sultan: standing figures, the throne at the right
        for k, (cx, s, tb) in enumerate(((18, 56, True), (38, 60, True), (58, 64, True), (80, 58, False), (98, 54, False))):
            figure(d, cx * SS, 82 * SS, s * SS, lit, tb, 0.1 * (k % 2))
        d.rectangle([108 * SS, 40 * SS, 120 * SS, 82 * SS], fill=lit)
    return down(im)


def plaque(w, h):
    im, d = canvas(w, h, (246, 244, 238, 255))
    W_, H_ = w * SS, h * SS
    d.rectangle([0, 0, W_ * 0.3, H_], fill=(206, 32, 40, 255))
    f = font("arialbd.ttf", 16)
    bb = d.textbbox((0, 0), "100", font=f)
    d.text((W_ * 0.15 - (bb[2] - bb[0]) / 2 - bb[0], H_ / 2 - (bb[3] - bb[1]) / 2 - bb[1]), "100", font=f, fill=(255, 255, 255, 255))
    for k in range(4):
        y = (8 + k * 7) * SS
        d.rectangle([W_ * 0.36, y, W_ * (0.9 - 0.08 * (k % 2)), y + 2.5 * SS], fill=(40, 40, 46, 255))
    d.ellipse([W_ * 0.8, H_ - 13 * SS, W_ * 0.8 + 9 * SS, H_ - 4 * SS], fill=(20, 20, 24, 255))
    return down(im)


def sh_sign(w, h):
    """The blue İstanbul Şehir Hatları name board on the terminal (white lettering, a wave line)."""
    im, d = canvas(w, h, (22, 64, 140, 255))
    W_, H_ = w * SS, h * SS
    d.rectangle([2 * SS, 2 * SS, W_ - 2 * SS, H_ - 2 * SS], outline=(240, 240, 240, 255), width=2 * SS)
    for k in range(3):
        y = (14 + k * 6) * SS
        d.arc([10 * SS, y - 6 * SS, 26 * SS, y + 6 * SS], 200, 340, fill=(90, 200, 230, 255), width=2 * SS)
        d.arc([24 * SS, y - 6 * SS, 40 * SS, y + 6 * SS], 20, 160, fill=(90, 200, 230, 255), width=2 * SS)
    f1 = font("arialbd.ttf", 12)
    f2 = font("arialbd.ttf", 19)
    d.text((48 * SS, 6 * SS), "İSTANBUL", font=f1, fill=(255, 255, 255, 255))
    d.text((48 * SS, 20 * SS), "ŞEHİR HATLARI", font=f2, fill=(255, 255, 255, 255))
    return down(im)


def turkish_flag(w, h):
    """Turkish flag (TS 2193 proportions, red 0xE30A17), drawn into the w x h rect (3:2 inside the bleed)."""
    im, d = canvas(w, h, (227, 10, 23, 255))
    G_ = (h - 2 * M) * SS  # flag height G
    x0, y0 = M * SS, M * SS
    cy = y0 + G_ / 2
    cx1 = x0 + 0.5 * G_
    d.ellipse([cx1 - 0.25 * G_, cy - 0.25 * G_, cx1 + 0.25 * G_, cy + 0.25 * G_], fill=(255, 255, 255, 255))
    cx2 = x0 + 0.5625 * G_
    d.ellipse([cx2 - 0.2 * G_, cy - 0.2 * G_, cx2 + 0.2 * G_, cy + 0.2 * G_], fill=(227, 10, 23, 255))
    sx = x0 + (0.5 + 0.333) * G_
    R, r = 0.125 * G_, 0.125 * G_ * 0.382
    star = []
    for k in range(10):
        a = math.pi + k * math.pi / 5
        rr = R if k % 2 == 0 else r
        star.append((sx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(star, fill=(255, 255, 255, 255))
    return down(im)


def main():
    slot = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    parts = {
        "tubes": tubes(256, 256),
        "tubes_side": tubes(64, 128, side=True),
        "tympanum": tympanum(256, 136),
        "sh_sign": sh_sign(256, 48),
        "sign": sign(256, 40),
        "frieze": frieze(256, 40),
        "cini": cini(128, 128),
        "lattice": lattice_window(64, 128),
        "inscription": inscription(256, 96),
        "relief_a": relief(128, 96, "a"),
        "relief_b": relief(128, 96, "b"),
        "plaque": plaque(128, 40),
        "flag": turkish_flag(128, 88),
    }
    for name, im in parts.items():
        x, y, w, h = RECTS[name]
        assert im.size == (w, h), (name, im.size)
        slot.paste(im, (x, y))
    out = os.path.join(HERE, "atlas", "slot11.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    slot.save(out)
    with open(os.path.join(HERE, "atlas", "rects.json"), "w", encoding="utf-8") as f:
        json.dump({k: list(inner(k)) for k in RECTS}, f, indent=1)
    print("wrote", out)


if __name__ == "__main__":
    main()
