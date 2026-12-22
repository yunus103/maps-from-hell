# Atlas slot 7 (Dolmabahçe Sarayı front) -> atlas/slot7.png, 512 x 512 RGBA. Run with system Python + Pillow:
#   python -I assets/raw/map/landmarks/palace/make_atlas.py
# Every sub-image is drawn at 4x and downsampled (soft edges; the game alpha-tests at 0.5). RECTS below is the
# contract with build_palace.py (pixel rects inside the slot, y from the slot top, 4 px margin kept round each).
# The tuğra is the real one (Abdülmecid I, refs/saltanat_kapisi/tugra_abdulmecid.png, from Wikimedia Commons),
# recoloured gold on the gate's dark green oval. The inscription is the Hazine Kapısı's real panel, a rectified crop of
# a Commons photo (refs/hazine_kapisi/inscription_clean.png, CC BY-SA 3.0, see SOURCES.txt there).
import math
import os

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "atlas", "slot7.png")
TUGRA = os.path.join(HERE, "refs", "saltanat_kapisi", "tugra_abdulmecid.png")
INSCRIPTION = os.path.join(HERE, "refs", "hazine_kapisi", "inscription_clean.png")
FONT_SERIF = "C:/Windows/Fonts/georgiab.ttf"
FONT_SANS = "C:/Windows/Fonts/arialbd.ttf"
K = 4  # supersampling

RECTS = {
    "leaf": (4, 4, 80, 256),           # left iron gate leaf, arch-quarter outline, crested top (inner edge = right)
    "panel": (92, 4, 56, 168),         # salmon veined marble side panel: white frame, wreathed oval cartouche, garland
    "crown": (156, 4, 168, 128),       # carved crown of a gate crest: scroll pediment, volutes, wreath, shell (tuğra in front)
    "relief": (332, 4, 32, 128),       # tall carved pilaster relief
    "palm": (372, 4, 96, 96),          # palm crown (side view)
    "tugra": (372, 108, 112, 84),      # gilded tuğra on the green oval, gold frame
    "cartouche": (156, 140, 56, 80),   # oval cartouche in a leaf wreath (keystones, niche heads)
    "seagate": (220, 140, 48, 80),     # round-headed double iron gate (sea-gate pavilions)
    "sign150": (276, 140, 56, 72),     # A-frame: DOLMABAHÇE SARAYI -> 150 MT (at the Saltanat Kapısı)
    "signno": (92, 180, 56, 72),       # A-frame: GEÇMEK YASAKTIR / NO ENTRANCE
    "win_twin": (340, 200, 48, 72),    # twin round-headed lights under one arch, oculus (Muayede upper floor)
    "win_arch": (396, 200, 32, 72),    # round-headed window, white frame, mullions, fanlight
    "win_ped": (436, 200, 32, 72),     # tall window with triangular pediment
    "railing": (156, 228, 96, 64),     # sea-fence cast-iron panel between marble piers
    "clock": (260, 228, 64, 64),       # clock dial
    "rosette": (4, 268, 64, 64),       # carved rosette roundel
    "flutes": (476, 200, 32, 64),      # column fluting, 4 flutes across
    "capital": (92, 260, 48, 56),      # Corinthian capital, front view
    "urn": (476, 272, 32, 48),         # marble urn with flame (crossed cards on piers and parapets)
    "scroll": (332, 280, 72, 44),      # acanthus scroll for an arch spandrel (left side; mirrored for the right)
    "inscription": (76, 332, 300, 42),  # the Hazine Kapısı's real inscription panel (photo crop, refs/hazine_kapisi)
    "lattice": (4, 382, 256, 40),      # pierced marble balustrade panel
    "flag": (412, 328, 60, 40),        # Turkish flag 3:2
    "shell": (384, 376, 64, 36),       # fluted shell half-dome for blind niches
    "balusters": (268, 382, 96, 32),   # vase balusters between rails
    "coffer": (372, 420, 64, 32),      # coffered arch soffit
    "frieze": (4, 430, 256, 24),       # rosettes + garlands frieze
}

WHITE = (240, 236, 226, 255)
IVORY = (226, 219, 203, 255)
SHADE = (170, 162, 150, 255)
DEEP = (120, 112, 104, 255)
GOLD = (214, 170, 62, 255)
GOLD_D = (150, 108, 30, 255)
GREEN = (24, 70, 52, 255)
SALMON = (230, 203, 185, 255)
VEIN = (196, 168, 156, 255)
GLASS = (52, 70, 84, 255)


def canvas(w, h, bg=(0, 0, 0, 0)):
    im = Image.new("RGBA", (w * K, h * K), bg)
    return im, ImageDraw.Draw(im)


def median(ch):
    hist, half, acc = ch.histogram(), ch.width * ch.height / 2, 0
    for v, n in enumerate(hist):
        acc += n
        if acc >= half:
            return v
    return 255


def down(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def rosette_draw(d, cx, cy, r, petal, centre, n=12, edge=None):
    for i in range(n):
        a = 2 * math.pi * i / n
        px, py = cx + math.cos(a) * r * 0.55, cy + math.sin(a) * r * 0.55
        d.ellipse([px - r * 0.36, py - r * 0.36, px + r * 0.36, py + r * 0.36], fill=petal, outline=edge)
    d.ellipse([cx - r * 0.38, cy - r * 0.38, cx + r * 0.38, cy + r * 0.38], fill=centre, outline=edge)


# ---------------------------------------------------------------- the pieces
def leaf(w, h):
    """Left leaf of a gate's iron doors (white openwork): the outer edge follows the arch quarter's springing, the top
    rises in an ogee crest to a knob at the inner edge; ivory rosettes with thin gilt rims, gilt knob."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    R = W
    spring = R
    bar = 4 * K
    y_out, y_in = spring + 0.12 * R, 0.16 * R

    def top(x):
        u = x / W
        f = u * u * (3 - 2 * u)
        return y_out - (y_out - y_in) * f

    outline = [(x, top(x)) for x in [W * i / 24 for i in range(25)]] + [(W, H), (0, H)]
    clip = Image.new("L", (W, H), 0)
    ImageDraw.Draw(clip).polygon(outline, fill=255)
    m = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(m)
    md.line([(x, top(x) + bar / 2) for x in [W * i / 24 for i in range(25)]], fill=255, width=int(bar * 1.2))
    md.rectangle([0, 0, bar, H], fill=255)
    md.rectangle([W - bar, 0, W, H], fill=255)
    md.rectangle([0, H - bar * 2, W, H], fill=255)
    for yy in (H * 0.47, H * 0.74):
        md.rectangle([0, yy - bar * 0.5, W, yy + bar * 0.5], fill=255)
    step = 9 * K
    for k in range(-H // step - 2, H // step + W // step + 3):
        x0 = k * step
        md.line([(x0, 0), (x0 + H, H)], fill=255, width=int(1.2 * K))
        md.line([(x0, 0), (x0 - H, H)], fill=255, width=int(1.2 * K))
    # C-scrolls in the crest
    for cx, cy, r in ((W * 0.35, y_out - 0.12 * R, 0.16 * R), (W * 0.7, y_in + 0.32 * R, 0.13 * R)):
        md.arc([cx - r, cy - r, cx + r, cy + r], 120, 420, fill=255, width=int(2 * K))
    rings = ((H * 0.36, W * 0.24), (H * 0.61, W * 0.22), (H * 0.86, W * 0.2))
    for cy, r in rings:
        md.ellipse([W / 2 - r * 1.25, cy - r * 1.25, W / 2 + r * 1.25, cy + r * 1.25], outline=255, width=int(2.4 * K))
    m = Image.composite(m, Image.new("L", (W, H), 0), clip)
    im.paste(Image.new("RGBA", (W, H), WHITE), (0, 0), m)
    d = ImageDraw.Draw(im)
    for cy, r in rings:
        rosette_draw(d, W / 2, cy, r, WHITE, IVORY, 10, edge=SHADE)
        d.ellipse([W / 2 - r * 1.02, cy - r * 1.02, W / 2 + r * 1.02, cy + r * 1.02], outline=GOLD, width=int(1.0 * K))
        d.ellipse([W / 2 - r * 0.16, cy - r * 0.16, W / 2 + r * 0.16, cy + r * 0.16], fill=GOLD)
    d.ellipse([W - 0.1 * R, y_in - 0.12 * R, W + 0.1 * R, y_in + 0.06 * R], fill=GOLD, outline=GOLD_D)
    return down(im, w, h)

def lattice(w, h):
    """Pierced marble balustrade: rails, interlaced circles and diamonds, cut-out openings."""
    im, d = canvas(w, h, (0, 0, 0, 0))
    W, H = w * K, h * K
    m = Image.new("L", (W, H), 255)
    md = ImageDraw.Draw(m)
    rail = int(H * 0.17)
    cell = int((H - 2 * rail) * 1.0)
    n = max(1, round(W / cell))
    cw = W / n
    for i in range(n):
        x0 = i * cw
        cx, cy = x0 + cw / 2, H / 2
        r = (H - 2 * rail) / 2 - 2 * K
        # openings: four lens-shaped holes between a circle and the cell corners
        md.rectangle([x0 + 3 * K, rail, x0 + cw - 3 * K, H - rail], fill=0)
        md.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
        md.ellipse([cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62], fill=0)
        md.ellipse([cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3], fill=255)
        md.polygon([(x0 + 3 * K, cy), (cx, rail), (x0 + cw - 3 * K, cy), (cx, H - rail)], outline=255)
        md.line([(x0 + 3 * K, rail), (x0 + cw - 3 * K, H - rail)], fill=255, width=2 * K)
        md.line([(x0 + 3 * K, H - rail), (x0 + cw - 3 * K, rail)], fill=255, width=2 * K)
        md.rectangle([x0, rail, x0 + 3 * K, H - rail], fill=255)
    base = Image.new("RGBA", (W, H), WHITE)
    # soft relief shading: darker towards the bottom of every opening edge
    sh = m.filter(ImageFilter.GaussianBlur(2 * K))
    shade = Image.new("RGBA", (W, H), SHADE)
    base = Image.composite(base, shade, sh)
    im.paste(base, (0, 0), m)
    d = ImageDraw.Draw(im)
    d.rectangle([0, rail - 2 * K, W, rail], fill=SHADE)
    d.rectangle([0, H - rail, W, H - rail + 2 * K], fill=SHADE)
    return down(im, w, h)


def tugra(w, h):
    """Gold frame, dark green oval, the real tuğra of Abdülmecid I in gold."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    d.ellipse([0, 0, W - 1, H - 1], fill=GOLD_D)
    d.ellipse([3 * K, 3 * K, W - 3 * K, H - 3 * K], fill=GOLD)
    d.ellipse([7 * K, 7 * K, W - 7 * K, H - 7 * K], fill=GREEN)
    if os.path.exists(TUGRA):
        t = Image.open(TUGRA).convert("RGBA")
        # dark strokes on light ground -> alpha mask
        g = t.convert("L")
        a = t.split()[3]
        ink = Image.eval(g, lambda v: 255 - v)
        ink = Image.composite(ink, Image.new("L", t.size, 0), a)
        bb = ink.point(lambda v: 255 if v > 60 else 0).getbbox()
        if bb:
            ink = ink.crop(bb)
        tw, th = int(W * 0.74), int(H * 0.70)
        s = min(tw / ink.width, th / ink.height)
        ink = ink.resize((max(1, int(ink.width * s)), max(1, int(ink.height * s))), Image.LANCZOS)
        ink = ink.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MaxFilter(3))
        ink = ink.point(lambda v: 255 if v > 90 else int(v * 2.5))
        gold = Image.new("RGBA", ink.size, (240, 200, 90, 255))
        im.paste(gold, ((W - ink.width) // 2, (H - ink.height) // 2 + int(H * 0.02)), ink)
    else:
        f = ImageFont.truetype(FONT_SERIF, int(H * 0.3))
        d.text((W / 2, H / 2), "ﷲ", font=f, fill=GOLD, anchor="mm")
    return down(im, w, h)


def clock(w, h):
    im, d = canvas(w, h)
    W, H = w * K, h * K
    d.ellipse([0, 0, W - 1, H - 1], fill=GOLD_D)
    d.ellipse([4 * K, 4 * K, W - 4 * K, H - 4 * K], fill=GOLD)
    d.ellipse([8 * K, 8 * K, W - 8 * K, H - 8 * K], fill=(248, 244, 232, 255))
    cx, cy = W / 2, H / 2
    r = W / 2 - 9 * K
    f = ImageFont.truetype(FONT_SERIF, int(W * 0.11))
    roman = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    for i in range(12):
        a = -math.pi / 2 + i * math.pi / 6
        d.text((cx + math.cos(a) * r * 0.86, cy + math.sin(a) * r * 0.86), roman[i], font=f, fill=(30, 30, 34, 255), anchor="mm")
    for i in range(60):
        a = i * math.pi / 30
        r0 = r * (1.0 if i % 5 else 1.04)
        d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r * 1.08, cy + math.sin(a) * r * 1.08)],
               fill=(30, 30, 34, 255), width=K)
    for ang, ln, wd in ((-math.pi / 2 + 2 * math.pi * 10.2 / 12, 0.5, 4), (-math.pi / 2 + 2 * math.pi * 0.2, 0.75, 3)):
        d.line([(cx, cy), (cx + math.cos(ang) * r * ln, cy + math.sin(ang) * r * ln)], fill=(20, 20, 24, 255), width=wd * K)
    d.ellipse([cx - 4 * K, cy - 4 * K, cx + 4 * K, cy + 4 * K], fill=GOLD)
    return down(im, w, h)


def rosette(w, h):
    im, d = canvas(w, h)
    W, H = w * K, h * K
    cx, cy = W / 2, H / 2
    d.ellipse([0, 0, W - 1, H - 1], fill=SHADE)
    d.ellipse([3 * K, 3 * K, W - 3 * K, H - 3 * K], fill=IVORY)
    d.ellipse([7 * K, 7 * K, W - 7 * K, H - 7 * K], fill=SHADE)
    for i in range(16):
        a = 2 * math.pi * i / 16
        pts = [(cx, cy)]
        for t in (-0.16, 0.0, 0.16):
            rr = W * (0.40 if t == 0 else 0.30)
            pts.append((cx + math.cos(a + t) * rr, cy + math.sin(a + t) * rr))
        d.polygon(pts, fill=WHITE if i % 2 else IVORY, outline=SHADE)
    rosette_draw(d, cx, cy, W * 0.16, WHITE, SHADE, 8, edge=SHADE)
    return down(im, w, h)


def flag(w, h):
    im, d = canvas(w, h, (227, 10, 23, 255))
    W, H = w * K, h * K
    # proportions from the flag law: crescent outer circle 0.5 G, inner 0.4 G offset 0.0625 G, star 0.25 G
    G_ = H
    cx = W * 0.0 + 0.5 * G_
    d.ellipse([cx - 0.25 * G_, H / 2 - 0.25 * G_, cx + 0.25 * G_, H / 2 + 0.25 * G_], fill=(255, 255, 255, 255))
    ci = cx + 0.0625 * G_
    d.ellipse([ci - 0.2 * G_, H / 2 - 0.2 * G_, ci + 0.2 * G_, H / 2 + 0.2 * G_], fill=(227, 10, 23, 255))
    sx = ci + 0.2 * G_ + 0.0333 * G_ + 0.125 * G_
    pts = []
    for i in range(10):
        a = math.pi + i * math.pi / 5
        r = 0.125 * G_ if i % 2 == 0 else 0.125 * G_ * 0.382
        pts.append((sx + math.cos(a) * r, H / 2 + math.sin(a) * r))
    d.polygon(pts, fill=(255, 255, 255, 255))
    return down(im, w, h)


def cartouche(w, h):
    """Oval cartouche in a carved leaf wreath with a shell crest and a drop (keystones, niche heads)."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    cx, cy = W / 2, H * 0.52
    rx, ry = W * 0.34, H * 0.28
    for i in range(22):
        a = 2 * math.pi * i / 22
        x, y = cx + math.cos(a) * rx * 1.12, cy + math.sin(a) * ry * 1.1
        lw = W * 0.09
        d.ellipse([x - lw, y - lw * 0.7, x + lw, y + lw * 0.7], fill=WHITE if i % 2 else IVORY, outline=SHADE)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=WHITE, outline=SHADE, width=K)
    d.ellipse([cx - rx * 0.72, cy - ry * 0.72, cx + rx * 0.72, cy + ry * 0.72], fill=IVORY, outline=SHADE, width=K)
    for i in range(9):
        a = math.pi + math.pi * i / 8
        d.line([(cx, H * 0.17), (cx + math.cos(a) * W * 0.2, H * 0.17 + math.sin(a) * H * 0.13)], fill=SHADE, width=K)
    d.pieslice([cx - W * 0.22, H * 0.03, cx + W * 0.22, H * 0.3], 180, 360, outline=SHADE, width=K)
    for k in range(4):
        y = H * (0.86 + 0.035 * k)
        r = W * (0.1 - 0.018 * k)
        d.ellipse([cx - r, y - r * 0.6, cx + r, y + r * 0.6], fill=WHITE, outline=SHADE)
    return down(im, w, h)

def inscription(w, h):
    """The real panel: gold celî lines in four cartouches on white marble (photo crop, see the module docstring)."""
    im = Image.open(INSCRIPTION).convert("RGB").resize((w * K, h * K), Image.LANCZOS)
    # white-balance on the marble (the photo's shade is cold), then lift the gilt so it reads at distance
    med = [median(ch) for ch in im.split()]
    tgt = (234, 230, 222)
    im = Image.merge("RGB", [ch.point(lambda v, k=t / max(1, m): min(255, int(v * k))) for ch, m, t in zip(im.split(), med, tgt)])
    r, g, b = im.split()
    warm = Image.merge("RGB", (r, g, b)).point(lambda v: v)
    mask = Image.new("L", im.size)
    mp, rp, bp = mask.load(), r.load(), b.load()
    for y in range(im.height):
        for x in range(im.width):
            mp[x, y] = max(0, min(255, (rp[x, y] - bp[x, y] - 22) * 5))
    gilt = ImageEnhance.Color(warm).enhance(1.8)
    out = Image.composite(gilt, im, mask.filter(ImageFilter.GaussianBlur(K * 0.5)))
    return down(out.convert("RGBA"), w, h)

def frieze(w, h):
    im, d = canvas(w, h, IVORY)
    W, H = w * K, h * K
    d.rectangle([0, 0, W, 3 * K], fill=SHADE)
    d.rectangle([0, H - 3 * K, W, H], fill=SHADE)
    n = 8
    for i in range(n):
        cx = (i + 0.5) * W / n
        rosette_draw(d, cx, H / 2, H * 0.32, WHITE, SHADE, 10, edge=SHADE)
        # garland swags between rosettes
        x0, x1 = cx + H * 0.4, cx + W / n - H * 0.4
        for t in range(7):
            u = t / 6
            x = x0 + (x1 - x0) * u
            y = H * 0.35 + H * 0.28 * math.sin(math.pi * u)
            d.ellipse([x - 2.5 * K, y - 2.5 * K, x + 2.5 * K, y + 2.5 * K], fill=WHITE, outline=SHADE)
    return down(im, w, h)


def railing(w, h):
    """Sea-fence cast iron between the marble piers: white rails, bars with C-scroll pairs, a band of rings, gilt tips."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    col = (238, 238, 232, 255)
    lw = int(1.6 * K)
    for y in (H * 0.12, H * 0.62, H * 0.70, H * 0.97):
        d.rectangle([0, y - lw, W, y + lw], fill=col)
    n = 12
    for i in range(n + 1):
        x = i * W / n
        d.rectangle([x - lw, H * 0.06, x + lw, H], fill=col)
        d.polygon([(x - 2.5 * K, H * 0.08), (x + 2.5 * K, H * 0.08), (x, 0)], fill=GOLD)
        if i < n:
            xm = x + W / n / 2
            r = W / n * 0.42
            d.arc([xm - r, H * 0.22, xm + r, H * 0.22 + 2 * r], 180, 360, fill=col, width=lw)
            d.arc([xm - r, H * 0.62 - 2 * r, xm + r, H * 0.62], 0, 180, fill=col, width=lw)
            d.ellipse([xm - r * 0.5, H * 0.42 - r * 0.5, xm + r * 0.5, H * 0.42 + r * 0.5], outline=col, width=lw)
            d.ellipse([xm - r * 0.7, H * 0.83 - r * 0.7, xm + r * 0.7, H * 0.83 + r * 0.7], outline=col, width=lw)
    return down(im, w, h)

def palm(w, h):
    im, d = canvas(w, h)
    W, H = w * K, h * K
    cx, cy = W / 2, H * 0.42
    import random
    rng = random.Random(3)
    for i in range(15):
        a = math.pi * (0.05 + 0.9 * i / 14) + rng.uniform(-0.08, 0.08)
        ln = W * rng.uniform(0.38, 0.48)
        droop = rng.uniform(0.25, 0.45)
        pts = []
        for t in range(9):
            u = t / 8
            x = cx - math.cos(a) * ln * u
            y = cy - math.sin(a) * ln * u * (1 - droop * u) + droop * ln * u * u * 0.9
            pts.append((x, y))
        g = (60 + rng.randint(-10, 15), 110 + rng.randint(-15, 20), 48, 255)
        for j in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[j], pts[j + 1]
            wd = (1 - j / 8) * 7 * K + 2 * K
            nx, ny = -(y1 - y0), (x1 - x0)
            ln2 = math.hypot(nx, ny) or 1
            nx, ny = nx / ln2 * wd, ny / ln2 * wd
            d.polygon([(x0 - nx, y0 - ny), (x1 - nx * 0.8, y1 - ny * 0.8), (x1 + nx * 0.8, y1 + ny * 0.8), (x0 + nx, y0 + ny)], fill=g)
    d.ellipse([cx - 6 * K, cy - 3 * K, cx + 6 * K, cy + 9 * K], fill=(110, 84, 50, 255))
    return down(im, w, h)


def relief(w, h):
    im, d = canvas(w, h, IVORY)
    W, H = w * K, h * K
    d.rectangle([0, 0, W, H], outline=SHADE, width=2 * K)
    y = 8 * K
    while y < H - 10 * K:
        d.ellipse([W * 0.2, y, W * 0.8, y + W * 0.6], fill=WHITE, outline=SHADE, width=K)
        d.line([(W / 2, y + W * 0.6), (W / 2, y + W * 0.9)], fill=SHADE, width=K)
        for s in (-1, 1):
            d.arc([W / 2 + s * W * 0.05 - W * 0.3, y + W * 0.55, W / 2 + s * W * 0.05 + W * 0.3, y + W * 1.1], 200 if s < 0 else -20, 340 if s < 0 else 160, fill=SHADE, width=K)
        y += W * 1.15
    return down(im, w, h)


def seagate(w, h):
    """Round-headed double iron gate for the sea-gate pavilions: white openwork, ivory medallions with gilt rims."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    col = (238, 238, 232, 255)
    R = W / 2
    clip = Image.new("L", (W, H), 0)
    cd = ImageDraw.Draw(clip)
    cd.rectangle([0, R, W, H], fill=255)
    cd.ellipse([0, 0, W, 2 * R], fill=255)
    m = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(m)
    lw = int(1.8 * K)
    md.ellipse([lw, lw, W - lw, 2 * R - lw], outline=255, width=lw * 2)
    for x in (lw, W / 2, W - lw):
        md.rectangle([x - lw, R, x + lw, H], fill=255)
    for y in (R, H * 0.62, H - lw * 2):
        md.rectangle([0, y - lw, W, y + lw], fill=255)
    for i in range(1, 10):
        x = i * W / 10
        md.line([(x, 0), (x, H)], fill=255, width=K)
    m = Image.composite(m, Image.new("L", (W, H), 0), clip)
    im.paste(Image.new("RGBA", (W, H), col), (0, 0), m)
    d = ImageDraw.Draw(im)
    for cx in (W * 0.25, W * 0.75):
        r = W * 0.13
        rosette_draw(d, cx, H * 0.47, r, WHITE, IVORY, 10, edge=SHADE)
        d.ellipse([cx - r * 1.05, H * 0.47 - r * 1.05, cx + r * 1.05, H * 0.47 + r * 1.05], outline=GOLD, width=K)
    return down(im, w, h)

def aframe(lines, arrow):
    def draw(w, h):
        im, d = canvas(w, h, (252, 250, 244, 255))
        W, H = w * K, h * K
        d.rectangle([0, 0, W - 1, H - 1], outline=(40, 40, 44, 255), width=int(1.5 * K))
        y = H * 0.1
        k = w / 72
        for txt, sz, col in lines:
            sz *= k
            f = ImageFont.truetype(FONT_SANS, int(sz * K))
            d.text((W / 2, y), txt, font=f, fill=col, anchor="mt")
            y += sz * K * 1.25
        if arrow:
            d.rectangle([W * 0.12, H * 0.72, W * 0.88, H * 0.9], fill=(200, 30, 30, 255))
            f = ImageFont.truetype(FONT_SANS, int(7 * K * w / 72))
            d.text((W * 0.42, H * 0.81), "150 MT", font=f, fill=(255, 255, 255, 255), anchor="mm")
            d.polygon([(W * 0.72, H * 0.75), (W * 0.84, H * 0.81), (W * 0.72, H * 0.87)], fill=(255, 255, 255, 255))
        return down(im, w, h)
    return draw


def balusters(w, h):
    im, d = canvas(w, h)
    W, H = w * K, h * K
    rail = H * 0.16
    d.rectangle([0, 0, W, rail], fill=WHITE)
    d.rectangle([0, H - rail, W, H], fill=IVORY)
    n = 9
    for i in range(n):
        cx = (i + 0.5) * W / n
        bw = W / n * 0.36
        y0, y1 = rail, H - rail
        pts = []
        for t in range(13):
            u = t / 12
            r = bw * (0.45 + 0.55 * math.sin(math.pi * min(1, u * 1.25)) ** 2) if u < 0.8 else bw * 0.4
            pts.append((cx + r, y0 + (y1 - y0) * u))
        poly = pts + [(2 * cx - x, y) for x, y in reversed(pts)]
        d.polygon(poly, fill=WHITE, outline=SHADE)
    return down(im, w, h)


def flutes(w, h):
    im, d = canvas(w, h, WHITE)
    W, H = w * K, h * K
    n = 4
    for i in range(n):
        x0 = i * W / n
        for j in range(16):
            t = j / 15
            c = int(150 + 95 * math.sin(math.pi * t) ** 0.7)
            col = (c, c - 4, c - 12, 255)
            d.rectangle([x0 + t * W / n, 0, x0 + (t + 1 / 15) * W / n, H], fill=col)
        d.rectangle([x0, 0, x0 + W / n * 0.08, H], fill=WHITE)
    return down(im, w, h)


def capital(w, h):
    im, d = canvas(w, h)
    W, H = w * K, h * K
    d.rectangle([0, 0, W, H * 0.12], fill=WHITE, outline=SHADE, width=K)               # abacus
    d.polygon([(W * 0.14, H * 0.12), (W * 0.86, H * 0.12), (W * 0.78, H), (W * 0.22, H)], fill=SHADE)  # bell
    for cx in (W * 0.1, W * 0.9):                                                        # volutes
        d.ellipse([cx - W * 0.11, H * 0.1, cx + W * 0.11, H * 0.32], fill=WHITE, outline=SHADE, width=K)
        d.ellipse([cx - W * 0.05, H * 0.16, cx + W * 0.05, H * 0.26], fill=SHADE)
    for row, (y0, y1, n) in enumerate(((0.62, 1.0, 4), (0.34, 0.74, 3))):              # acanthus rows
        for i in range(n):
            cx = W * (0.2 + 0.6 * (i + (0.5 if n == 3 else 0.0)) / (n - (0 if n == 3 else 1)) if n > 1 else 0.5)
            lw = W * 0.2
            pts = [(cx - lw / 2, H * y1), (cx - lw * 0.62, H * (y0 + 0.12)), (cx - lw * 0.2, H * (y0 + 0.02)),
                   (cx, H * (y0 - 0.04)), (cx + lw * 0.2, H * (y0 + 0.02)), (cx + lw * 0.62, H * (y0 + 0.12)), (cx + lw / 2, H * y1)]
            d.polygon(pts, fill=WHITE if row == 0 else IVORY)
            d.line(pts + [pts[0]], fill=DEEP, width=2 * K)
            d.line([(cx, H * y0), (cx, H * y1)], fill=DEEP, width=K)
            d.arc([cx - lw * 0.7, H * (y0 - 0.02), cx - lw * 0.1, H * (y0 + 0.16)], 200, 340, fill=DEEP, width=K)
            d.arc([cx + lw * 0.1, H * (y0 - 0.02), cx + lw * 0.7, H * (y0 + 0.16)], 200, 340, fill=DEEP, width=K)
    return down(im, w, h)


def crown(w, h):
    """Carved crown over a gate's crest: broken scroll pediment with volutes, a wreathed oval frame for the tuğra
    (or a rosette on the pavilions), flower garland and shell below, flame finial on top. Cut-out silhouette."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    cx, cy = W / 2, H * 0.53
    rx, ry = W * 0.25, H * 0.27
    lw = W * 0.05
    # solid backing inside the outline (the carved body)
    body = [(W * 0.1, H * 0.95), (W * 0.1, H * 0.62), (W * 0.2, H * 0.4), (W * 0.32, H * 0.2), (cx, H * 0.1),
            (W * 0.68, H * 0.2), (W * 0.8, H * 0.4), (W * 0.9, H * 0.62), (W * 0.9, H * 0.95)]
    d.polygon(body, fill=IVORY)
    # base band
    d.rectangle([W * 0.04, H * 0.88, W * 0.96, H], fill=WHITE, outline=SHADE, width=K)
    d.line([(W * 0.04, H * 0.93), (W * 0.96, H * 0.93)], fill=SHADE, width=K)
    # side volutes (C-scrolls standing on the base, curling inwards at the top)
    for sg in (-1, 1):
        x0 = cx + sg * W * 0.37
        d.arc([x0 - W * 0.12, H * 0.42, x0 + W * 0.12, H * 0.9], 90 if sg < 0 else -90, 270 if sg < 0 else 90, fill=WHITE, width=int(lw))
        d.arc([x0 - W * 0.12, H * 0.42, x0 + W * 0.12, H * 0.9], 90 if sg < 0 else -90, 270 if sg < 0 else 90, fill=SHADE, width=K)
        ex, ey = x0 + sg * W * 0.0, H * 0.84
        d.ellipse([ex - W * 0.05, ey - W * 0.05, ex + W * 0.05, ey + W * 0.05], fill=WHITE, outline=SHADE, width=K)
        d.ellipse([ex - W * 0.02, ey - W * 0.02, ex + W * 0.02, ey + W * 0.02], fill=SHADE)
        # flame on the volute's top
        fx = x0 + sg * W * 0.02
        d.polygon([(fx - W * 0.025, H * 0.43), (fx + W * 0.025, H * 0.43), (fx, H * 0.3)], fill=WHITE, outline=SHADE)
    # broken scroll pediment over the oval
    d.arc([W * 0.17, H * 0.12, W * 0.83, H * 0.98], 200, 340, fill=WHITE, width=int(lw * 1.2))
    d.arc([W * 0.17, H * 0.12, W * 0.83, H * 0.98], 200, 340, fill=SHADE, width=K)
    d.arc([W * 0.2, H * 0.17, W * 0.8, H * 0.93], 205, 335, fill=SHADE, width=K)
    for sg in (-1, 1):
        ex, ey = cx + sg * W * 0.3, H * 0.4
        d.ellipse([ex - W * 0.04, ey - W * 0.04, ex + W * 0.04, ey + W * 0.04], fill=WHITE, outline=SHADE, width=K)
    # acanthus wreath round the oval
    for i in range(28):
        a = 2 * math.pi * i / 28
        x, y = cx + math.cos(a) * rx * 1.13, cy + math.sin(a) * ry * 1.12
        r = W * 0.03
        d.ellipse([x - r, y - r * 0.75, x + r, y + r * 0.75], fill=WHITE if i % 2 else IVORY, outline=SHADE)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=SHADE, outline=DEEP, width=K)
    # flower garland and shell under the oval
    for i in range(11):
        u = i / 10
        x = W * (0.24 + 0.52 * u)
        y = H * (0.8 + 0.05 * math.sin(math.pi * u))
        rosette_draw(d, x, y, W * 0.026, WHITE, IVORY, 6, edge=SHADE)
    for i in range(9):
        a = math.pi + math.pi * i / 8
        d.line([(cx, H * 0.95), (cx + math.cos(a) * W * 0.07, H * 0.95 + math.sin(a) * H * 0.11)], fill=SHADE, width=K)
    d.pieslice([cx - W * 0.075, H * 0.83, cx + W * 0.075, H * 1.07], 180, 360, outline=SHADE, width=K)
    # flame finial
    d.ellipse([cx - W * 0.04, H * 0.08, cx + W * 0.04, H * 0.15], fill=WHITE, outline=SHADE)
    d.polygon([(cx - W * 0.03, H * 0.1), (cx + W * 0.03, H * 0.1), (cx, 0)], fill=WHITE, outline=SHADE)
    return down(im, w, h)


def panel(w, h):
    """Side panel of the Saltanat Kapısı: pale salmon marble with grey veins in a white moulded frame, a big oval
    cartouche in a leaf wreath, a garland with a bow above, a small rosette below."""
    import random
    rng = random.Random(11)
    im, d = canvas(w, h, SALMON)
    W, H = w * K, h * K
    for _ in range(14):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        pts = []
        for t in range(8):
            x += rng.uniform(-6, 6) * K
            y += rng.uniform(4, 12) * K
            pts.append((x, y))
        d.line(pts, fill=VEIN if rng.random() < 0.6 else (240, 222, 210, 255), width=K)
    fw = 3.5 * K
    d.rectangle([0, 0, W, H], outline=WHITE, width=int(fw))
    d.rectangle([fw, fw, W - fw, H - fw], outline=SHADE, width=K)
    cx, cy = W / 2, H * 0.5
    rx, ry = W * 0.34, H * 0.16
    for i in range(24):
        a = 2 * math.pi * i / 24
        x, y = cx + math.cos(a) * rx * 1.15, cy + math.sin(a) * ry * 1.12
        r = W * 0.07
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=WHITE if i % 2 else IVORY, outline=SHADE)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=WHITE, outline=SHADE, width=K)
    d.ellipse([cx - rx * 0.7, cy - ry * 0.7, cx + rx * 0.7, cy + ry * 0.7], fill=(238, 214, 198, 255), outline=SHADE, width=K)
    for i in range(9):
        u = i / 8
        x = W * (0.14 + 0.72 * u)
        y = H * (0.07 + 0.06 * math.sin(math.pi * u))
        d.ellipse([x - 3 * K, y - 2.4 * K, x + 3 * K, y + 2.4 * K], fill=WHITE, outline=SHADE)
    d.polygon([(cx - 5 * K, H * 0.04), (cx + 5 * K, H * 0.04), (cx, H * 0.08)], fill=WHITE, outline=SHADE)
    rosette_draw(d, cx, H * 0.85, W * 0.15, WHITE, IVORY, 10, edge=SHADE)
    return down(im, w, h)


def shell(w, h):
    """Fluted scallop half-dome for a blind niche head (cut-out half disc)."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    cx, cy, r = W / 2, H, min(W / 2, H)
    n = 13
    for i in range(n):
        a0 = math.pi + math.pi * i / n
        a1 = math.pi + math.pi * (i + 1) / n
        pts = [(cx, cy)] + [(cx + math.cos(a0 + (a1 - a0) * t / 4) * r * 0.97, cy + math.sin(a0 + (a1 - a0) * t / 4) * r * 0.97) for t in range(5)]
        d.polygon(pts, fill=WHITE if i % 2 else IVORY, outline=SHADE)
    d.arc([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=SHADE, width=int(2 * K))
    d.pieslice([cx - r * 0.2, cy - r * 0.2, cx + r * 0.2, cy + r * 0.2], 180, 360, fill=SHADE)
    return down(im, w, h)


def scroll(w, h):
    """Acanthus scroll filling a left arch spandrel (cut-out): a rising stem curling into a spiral, leaves along it."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    pts = []
    for t in range(40):
        u = t / 39
        a = 3.2 * math.pi * u
        r = W * 0.2 * (1 - 0.75 * u)
        x = W * (0.12 + 0.55 * u) + math.cos(a) * r * u
        y = H * (0.9 - 0.55 * u) - math.sin(a) * r * u * 0.8
        pts.append((x, y))
    d.line(pts, fill=WHITE, width=int(3.2 * K), joint="curve")
    d.line(pts, fill=SHADE, width=K)
    for i in range(0, 36, 4):
        x, y = pts[i]
        r = W * (0.07 - 0.0012 * i)
        d.ellipse([x - r, y - r * 1.4 - r, x + r, y - r * 0.2], fill=WHITE, outline=SHADE)
        d.ellipse([x - r * 0.4, y + r * 0.1, x + r * 1.6, y + r * 1.1], fill=IVORY, outline=SHADE)
    rosette_draw(d, pts[-1][0], pts[-1][1], W * 0.07, WHITE, IVORY, 8, edge=SHADE)
    return down(im, w, h)


def coffer(w, h):
    """Coffered arch underside: two rows of square coffers with rosettes between white ribs."""
    im, d = canvas(w, h, WHITE)
    W, H = w * K, h * K
    nx, ny = 4, 2
    cw, ch = W / nx, H / ny
    for i in range(nx):
        for j in range(ny):
            x0, y0 = i * cw, j * ch
            d.rectangle([x0 + 2 * K, y0 + 2 * K, x0 + cw - 2 * K, y0 + ch - 2 * K], fill=SHADE)
            d.rectangle([x0 + 4 * K, y0 + 4 * K, x0 + cw - 4 * K, y0 + ch - 4 * K], fill=IVORY)
            rosette_draw(d, x0 + cw / 2, y0 + ch / 2, min(cw, ch) * 0.22, WHITE, SHADE, 8, edge=SHADE)
    return down(im, w, h)


def urn(w, h):
    """Marble urn with a flame lid (cut-out; drawn on crossed cards over piers and parapets)."""
    im, d = canvas(w, h)
    W, H = w * K, h * K
    cx = W / 2
    prof = [(0.28, 1.0), (0.3, 0.94), (0.16, 0.86), (0.14, 0.8), (0.38, 0.66), (0.42, 0.55), (0.3, 0.42), (0.18, 0.37),
            (0.24, 0.32), (0.2, 0.26), (0.08, 0.2), (0.1, 0.12), (0.0, 0.0)]
    right = [(cx + r * W, y * H) for r, y in prof]
    left = [(cx - r * W, y * H) for r, y in reversed(prof)]
    d.polygon(right + left, fill=WHITE, outline=SHADE)
    d.polygon([(cx, H * 0.38)] + [(cx + r * W, y * H) for r, y in prof[3:7]], fill=IVORY)
    for y in (0.86, 0.55, 0.37, 0.26):
        d.line([(cx - W * 0.36, H * y), (cx + W * 0.36, H * y)], fill=SHADE, width=K)
    d.polygon(right + left, outline=SHADE)
    return down(im, w, h)


def window(kind):
    def draw(w, h):
        """Palace window, white moulded frame on dark glass: 'arch' round-headed with mullion, transom and fanlight;
        'twin' two round-headed lights under one arch with an oculus; 'ped' tall window under a triangular pediment."""
        im, d = canvas(w, h)
        W, H = w * K, h * K
        fw = 3 * K
        if kind == "ped":
            d.polygon([(0, H * 0.17), (W, H * 0.17), (W / 2, H * 0.03)], fill=WHITE, outline=SHADE)
            d.rectangle([0, H * 0.17, W, H * 0.21], fill=IVORY, outline=SHADE)
            top = H * 0.23
            d.rectangle([W * 0.06, top, W * 0.94, H * 0.94], fill=WHITE)
            d.rectangle([W * 0.06 + fw, top + fw, W * 0.94 - fw, H * 0.94 - fw], fill=GLASS)
            d.line([(W / 2, top), (W / 2, H * 0.94)], fill=WHITE, width=int(1.5 * K))
            d.line([(W * 0.06, H * 0.42), (W * 0.94, H * 0.42)], fill=WHITE, width=int(1.5 * K))
        else:
            R = W / 2
            d.rectangle([0, R, W, H * 0.94], fill=WHITE)
            d.ellipse([0, 0, W, 2 * R], fill=WHITE)
            d.rectangle([fw, R, W - fw, H * 0.94 - fw], fill=GLASS)
            d.ellipse([fw, fw, W - fw, 2 * R - fw], fill=GLASS)
            if kind == "arch":
                d.line([(W / 2, fw), (W / 2, H * 0.94)], fill=WHITE, width=int(1.5 * K))
                d.line([(fw, R), (W - fw, R)], fill=WHITE, width=int(1.5 * K))
                for i in range(1, 6):
                    a = math.pi + math.pi * i / 6
                    d.line([(W / 2, R), (W / 2 + math.cos(a) * R, R + math.sin(a) * R)], fill=WHITE, width=K)
                d.polygon([(W / 2 - 2.5 * K, 0), (W / 2 + 2.5 * K, 0), (W / 2 + 1.5 * K, 5 * K), (W / 2 - 1.5 * K, 5 * K)], fill=IVORY)
            else:
                r2 = W * 0.2
                for cx in (W * 0.27, W * 0.73):
                    d.rectangle([cx - r2 - 1.5 * K, R + r2 * 0.4, cx + r2 + 1.5 * K, H * 0.94], fill=WHITE)
                    d.rectangle([cx - r2, R + r2 * 0.4, cx + r2, H * 0.94 - fw], fill=GLASS)
                    d.ellipse([cx - r2, R - r2 * 0.6, cx + r2, R + r2 * 1.4], fill=GLASS, outline=WHITE, width=int(1.5 * K))
                d.rectangle([W / 2 - 2 * K, R, W / 2 + 2 * K, H * 0.94], fill=WHITE)
                d.ellipse([W / 2 - W * 0.12, R * 0.45, W / 2 + W * 0.12, R * 0.45 + W * 0.24], fill=GLASS, outline=WHITE, width=int(1.5 * K))
        d.rectangle([0, H * 0.94, W, H], fill=WHITE, outline=SHADE)
        return down(im, w, h)
    return draw


def main():
    slot = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    fns = {"leaf": leaf, "lattice": lattice, "tugra": tugra, "clock": clock, "rosette": rosette, "flag": flag,
           "cartouche": cartouche, "inscription": inscription, "frieze": frieze, "railing": railing, "palm": palm,
           "relief": relief, "balusters": balusters, "flutes": flutes, "capital": capital, "seagate": seagate,
           "crown": crown, "panel": panel, "shell": shell, "scroll": scroll, "coffer": coffer, "urn": urn,
           "win_arch": window("arch"), "win_twin": window("twin"), "win_ped": window("ped"),
           "sign150": aframe([("DOLMABAHÇE", 8.5, (20, 30, 90, 255)), ("SARAYI", 8.5, (20, 30, 90, 255)),
                              ("DOLMABAHÇE", 6, (60, 60, 64, 255)), ("PALACE", 6, (60, 60, 64, 255))], True),
           "signno": aframe([("GEÇMEK", 9, (200, 30, 30, 255)), ("YASAKTIR", 9, (200, 30, 30, 255)),
                             ("NO", 9, (30, 30, 34, 255)), ("ENTRANCE", 8, (30, 30, 34, 255))], False)}
    for k, (x, y, w, h) in RECTS.items():
        piece = fns[k](w, h)
        slot.alpha_composite(piece, (x, y))
        # bleed: repeat the edge pixels' colour (not alpha) one pixel out so filtering never pulls in black
    rgb = slot.convert("RGB")
    a = slot.split()[3]
    bleed = rgb.filter(ImageFilter.MaxFilter(5))
    mask = a.point(lambda v: 255 if v > 0 else 0)
    rgb = Image.composite(rgb, bleed, mask)
    out = rgb.convert("RGBA")
    out.putalpha(a)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
