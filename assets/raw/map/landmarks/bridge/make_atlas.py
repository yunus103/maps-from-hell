# Atlas slot 5 (bridge group): 512 x 512 RGBA, drawn with Pillow (system Python):
#   python -I assets/raw/map/landmarks/bridge/make_atlas.py
# Every sub-image keeps a 4 px transparent margin. RECTS (pixel rects inside the slot, y from the top) is mirrored in
# build_bridge.py.
#   lattice   the Galata Bridge balustrade infill (ref 13): interlaced eight-point stars joined by straight bars,
#             pale blue-white, holes cut out
#   fence     the tram median's black iron fence: bars + a ring band (holes cut out)
#   flag      the Turkish flag (official construction: crescent circles 0.5 / 0.4 G, star 0.25 G at 0.8208 G)
#   board0-5  lower-level fish restaurant boards, the names on the bridge in refs 03, 05, 06, 07 (Galata Balık,
#             Yaka Balık, Galata Star Balık, Balık Ekmek Salata, Meat Fish House) + a plain red panel where the
#             real row has drinks-brand boards (no third-party trademarks in the game)
#   iskele    the orange "KARAKÖY İSKELESİ" sign at the terminal entrance (white ferry square, navy square)
#   sq_sh     white square with a navy ferry mark (left end of the yellow KARAKÖY band)
#   sq_ibb    navy square with the İBB emblem (right end of the yellow KARAKÖY band; refs/logos, Commons PD)
#   metro     the tram's nose badge: the Metro İstanbul icon on white (refs/logos, Commons PD)
#   funnel    the vapur's funnel roundel: red ring on white with a ferry mark (stand-in: no Şehir Hatları logo found)
#   buoy      a red / white lifebuoy ring (alpha), hung on the vapur's upper-deck rail
#   vname     the vapur's bow name "PAŞABAHÇE" (a classic Şehir Hatları ferry name)
#   ibb_strip the red strip under the control towers' flag banners: "İSTANBUL BÜYÜKŞEHİR BELEDİYESİ" (ref 09)
#   bars      plain grey bar fence of the iskele pontoon (holes cut out)
#   louvre    the terminal's silver square-grid louvre panel (refs KI 01, 03, 05)
#   gull      a seagull in flight (alpha card)
import math
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "atlas", "slot5.png")
BOLD = "C:/Windows/Fonts/arialbd.ttf"
IMPACT = "C:/Windows/Fonts/impact.ttf"
S = 4   # supersampling

RECTS = {
    "lattice": (4, 4, 248, 80),
    "fence": (260, 4, 120, 80),
    "flag": (388, 4, 120, 80),
    **{f"board{k}": (4, 92 + 48 * k, 504, 44) for k in range(6)},
    "iskele": (4, 432, 248, 32), "sq_sh": (260, 432, 32, 32), "sq_ibb": (300, 432, 32, 32), "metro": (340, 432, 32, 32),
    "funnel": (380, 432, 32, 32), "gull": (420, 432, 48, 24),
    "ibb_strip": (4, 472, 240, 24), "bars": (252, 472, 96, 36), "louvre": (356, 472, 36, 36),
    "buoy": (400, 472, 32, 32), "vname": (436, 472, 72, 16),
}
LOGOS = os.path.join(HERE, "refs", "logos")


def canvas(w, h, bg=(0, 0, 0, 0)):
    im = Image.new("RGBA", (w * S, h * S), bg)
    return im, ImageDraw.Draw(im)


def down(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def lattice(w, h):
    """Interlaced eight-point stars (two squares at 45 degrees) on a square grid, each star tied to its neighbours by
    straight bars; frame bars top and bottom (ref 13)."""
    col = (192, 212, 222, 255)
    im, d = canvas(w, h)
    cell = 26.6 * S                    # 3 stars over the panel's height
    bar = int(2.6 * S)
    r = cell * 0.36
    for j in range(-1, int(h * S / cell) + 2):
        for i in range(-1, int(w * S / cell) + 2):
            cx, cy = (i + 0.5) * cell, (j + 0.5) * cell
            for rot in (0.0, math.pi / 4):
                sq = [(cx + r * math.cos(rot + math.pi / 4 + k * math.pi / 2),
                       cy + r * math.sin(rot + math.pi / 4 + k * math.pi / 2)) for k in range(4)]
                d.line(sq + [sq[0]], fill=col, width=bar, joint="curve")
            d.line([(cx + r, cy), (cx + cell - r, cy)], fill=col, width=bar)
            d.line([(cx, cy + r), (cx, cy + cell - r)], fill=col, width=bar)
            rr = r * 0.42
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=col, width=bar)
    fb = 5 * S
    d.rectangle((0, 0, w * S, fb), fill=col)
    d.rectangle((0, h * S - fb, w * S, h * S), fill=col)
    return down(im, w, h)


def fence(w, h):
    """Tram median fence: dark iron bars every ~9 cm, a band of rings, top and bottom rails."""
    col = (38, 40, 44, 255)
    im, d = canvas(w, h)
    for x in range(0, w * S, 11 * S):
        d.rectangle((x, 0, x + int(2.2 * S), h * S), fill=col)
    yb = int(h * S * 0.22)
    for x in range(0, w * S + 22 * S, 22 * S):
        d.ellipse((x - 9 * S, yb - 9 * S, x + 9 * S, yb + 9 * S), outline=col, width=int(2.6 * S))
    for y in (0, int(h * S * 0.40), h * S - 5 * S):
        d.rectangle((0, y, w * S, y + 5 * S), fill=col)
    return down(im, w, h)


def star(cx, cy, R, rot):
    pts = []
    for k in range(10):
        a = rot + math.pi * k / 5
        r = R if k % 2 == 0 else R * 0.382
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def flag(w, h):
    G = h * S
    im, d = canvas(w, h, (227, 10, 23, 255))
    cx, cy = 0.5 * G, G / 2
    d.ellipse((cx - 0.25 * G, cy - 0.25 * G, cx + 0.25 * G, cy + 0.25 * G), fill=(255, 255, 255, 255))
    ix = cx + 0.0625 * G
    d.ellipse((ix - 0.2 * G, cy - 0.2 * G, ix + 0.2 * G, cy + 0.2 * G), fill=(227, 10, 23, 255))
    d.polygon(star(0.8208 * G, cy, 0.125 * G, math.pi), fill=(255, 255, 255, 255))
    return down(im, w, h)


def fit_font(path, text, max_w, max_h):
    size = max_h
    while size > 8:
        f = ImageFont.truetype(path, size)
        b = f.getbbox(text)
        if b[2] - b[0] <= max_w and b[3] - b[1] <= max_h:
            return f
        size -= 2
    return ImageFont.truetype(path, 8)


def fish(d, cx, cy, L, col, flip=False, eye=None):
    """A side-view fish mark: oval body, tail fin, eye."""
    sg = -1 if flip else 1
    d.ellipse((cx - L * 0.38, cy - L * 0.2, cx + L * 0.38, cy + L * 0.2), fill=col)
    tx = cx - sg * L * 0.34
    d.polygon([(tx, cy), (tx - sg * L * 0.3, cy - L * 0.22), (tx - sg * L * 0.3, cy + L * 0.22)], fill=col)
    if eye:
        e = L * 0.045
        d.ellipse((cx + sg * L * 0.22 - e, cy - L * 0.06 - e, cx + sg * L * 0.22 + e, cy - L * 0.06 + e), fill=eye)
        for k in (-0.08, 0.04):   # gill / scale lines
            d.line([(cx + sg * L * k, cy - L * 0.15), (cx + sg * L * k, cy + L * 0.15)], fill=eye, width=int(L * 0.03))


def marlin(d, cx, cy, L, col):
    """Blue marlin leaping (Yaka Balık's left mark): body arc, sail fin, bill, forked tail."""
    d.ellipse((cx - L * 0.3, cy - L * 0.13, cx + L * 0.3, cy + L * 0.13), fill=col)
    d.polygon([(cx + L * 0.25, cy - L * 0.03), (cx + L * 0.62, cy - L * 0.16), (cx + L * 0.27, cy + L * 0.04)], fill=col)
    d.polygon([(cx - L * 0.15, cy - L * 0.1), (cx + L * 0.05, cy - L * 0.42), (cx + L * 0.18, cy - L * 0.08)], fill=col)
    d.polygon([(cx - L * 0.26, cy), (cx - L * 0.5, cy - L * 0.3), (cx - L * 0.42, cy), (cx - L * 0.5, cy + L * 0.3)],
              fill=col)


def roundel(d, cx, cy, R, ring, fill, mark=None):
    d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=ring)
    d.ellipse((cx - R * 0.8, cy - R * 0.8, cx + R * 0.8, cy + R * 0.8), fill=fill)
    if mark:
        mark(cx, cy, R * 0.8)


def lobster(d, cx, cy, R, col):
    """A lobster seen from above: body, tail fan, two claws (Yaka Balık's right roundel)."""
    d.ellipse((cx - R * 0.18, cy - R * 0.45, cx + R * 0.18, cy + R * 0.35), fill=col)
    d.polygon([(cx, cy + R * 0.3), (cx - R * 0.3, cy + R * 0.7), (cx + R * 0.3, cy + R * 0.7)], fill=col)
    for sg in (-1, 1):
        d.ellipse((cx + sg * R * 0.25 - R * 0.17, cy - R * 0.75, cx + sg * R * 0.25 + R * 0.17, cy - R * 0.35),
                  fill=col)
        d.line([(cx + sg * R * 0.1, cy - R * 0.2), (cx + sg * R * 0.25, cy - R * 0.4)], fill=col, width=int(R * 0.1))


def board(w, h, lines, bg, left=None, right=None, border=None, font=None):
    """Restaurant board: coloured panel, one or two lines of coloured words, a mark at either end.
    lines: [(words [(text, colour)], height fraction)]; left / right: fn(d, cx, cy, H)."""
    im, d = canvas(w, h, bg)
    W, H = w * S, h * S
    if border:
        d.rectangle((0, 0, W - 1, H - 1), outline=border, width=3 * S)
    side = int(H * 1.3)
    max_w = W - 2 * side
    font = font or BOLD
    y0 = H * (0.5 - sum(fr for _, fr in lines) / 2)
    for words, fr in lines:
        text = " ".join(t for t, _ in words)
        f = fit_font(font, text, max_w, int(H * fr))
        x = (W - f.getlength(text)) / 2
        asc = f.getbbox("ÇBALIKĞ")
        y = y0 + (H * fr - (asc[3] - asc[1])) / 2 - asc[1]
        for t, c in words:
            d.text((x, y), t, font=f, fill=c)
            x += f.getlength(t + " ")
        y0 += H * fr
    if left:
        left(d, side * 0.5, H / 2, H)
    if right:
        right(d, W - side * 0.5, H / 2, H)
    return down(im, w, h)


def ferry_mark(d, cx, cy, r, col):
    """Simplified ferry silhouette (hull, deck house, funnel): a stand-in, not the operator's real logo."""
    d.polygon([(cx - r * 0.85, cy + r * 0.05), (cx + r * 0.9, cy + r * 0.05), (cx + r * 0.6, cy + r * 0.5),
               (cx - r * 0.65, cy + r * 0.5)], fill=col)
    d.rectangle((cx - r * 0.5, cy - r * 0.28, cx + r * 0.5, cy + r * 0.05), fill=col)
    d.rectangle((cx - r * 0.06, cy - r * 0.7, cx + r * 0.16, cy - r * 0.28), fill=col)


def ibb_emblem(box):
    """The İBB emblem (the domes above the waves), cut from the logo's top part, white on transparent."""
    im = Image.open(os.path.join(LOGOS, "istanbul_buyuksehir_belediyesi.png")).convert("RGBA")
    top = im.crop((0, 0, im.width, int(im.height * 0.47)))
    px = top.load()
    out = Image.new("RGBA", top.size, (0, 0, 0, 0))
    po = out.load()
    for y in range(top.height):
        for x in range(top.width):
            r, g, b, a = px[x, y]
            v = min(r, g, b)
            if a > 0 and v > 120:
                po[x, y] = (255, 255, 255, min(255, int((v - 120) * 2.0)))
    out = out.crop(out.getbbox())
    k = min(box[0] / out.width, box[1] / out.height)
    return out.resize((max(1, int(out.width * k)), max(1, int(out.height * k))), Image.LANCZOS)


def ibb_square(w, h, bg):
    im = Image.new("RGBA", (w, h), bg)
    e = ibb_emblem((int(w * 0.8), int(h * 0.8)))
    im.alpha_composite(e, ((w - e.width) // 2, (h - e.height) // 2))
    return im


def metro_badge(w, h):
    im, d = canvas(w, h, (0, 0, 0, 0))
    d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), radius=5 * S, fill=(255, 255, 255, 255))
    im = down(im, w, h)
    ic = Image.open(os.path.join(LOGOS, "metro_istanbul_icon.png")).convert("RGBA")
    k = min((w - 6) / ic.width, (h - 6) / ic.height)
    ic = ic.resize((max(1, int(ic.width * k)), max(1, int(ic.height * k))), Image.LANCZOS)
    im.alpha_composite(ic, ((w - ic.width) // 2, (h - ic.height) // 2))
    return im


def buoy(w, h):
    im, d = canvas(w, h)
    W = w * S
    c, ro, ri = W / 2, W * 0.47, W * 0.27
    for k in range(4):   # red and white quarters
        d.pieslice((c - ro, c - ro, c + ro, c + ro), 90 * k - 20, 90 * k + 70,
                   fill=(220, 34, 34, 255) if k % 2 == 0 else (250, 250, 246, 255))
    d.ellipse((c - ri, c - ri, c + ri, c + ri), fill=(0, 0, 0, 0))
    return down(im, w, h)


def vname(w, h):
    im, d = canvas(w, h)
    t = "PAŞABAHÇE"
    f = fit_font(BOLD, t, int(w * S * 0.96), int(h * S * 0.8))
    asc = f.getbbox("PŞÇ")
    d.text(((w * S - f.getlength(t)) / 2, (h * S - (asc[3] - asc[1])) / 2 - asc[1]), t, font=f, fill=(30, 34, 40, 255))
    return down(im, w, h)


def square(w, h, bg, fg):
    im, d = canvas(w, h, bg)
    ferry_mark(d, w * S / 2, h * S / 2, w * S * 0.4, fg)
    return down(im, w, h)


def iskele(w, h):
    """Entrance sign: white square (ferry mark), orange panel with "KARAKÖY İSKELESİ", navy square."""
    navy, orange = (22, 44, 110, 255), (232, 140, 48, 255)
    im, d = canvas(w, h, orange)
    W, H = w * S, h * S
    d.rectangle((0, 0, H, H), fill=(255, 255, 255, 255))
    ferry_mark(d, H / 2, H / 2, H * 0.4, navy)
    d.rectangle((W - H, 0, W, H), fill=navy)
    t = "KARAKÖY İSKELESİ"
    f = fit_font(BOLD, t, int((W - 2 * H) * 0.9), int(H * 0.5))
    b = f.getbbox(t)
    asc = f.getbbox("KÖİ")
    d.text(((W - (b[2] - b[0])) / 2 - b[0], (H - (asc[3] - asc[1])) / 2 - asc[1]), t, font=f, fill=(40, 30, 25, 255))
    im = down(im, w, h)
    e = ibb_emblem((int(h * 0.8), int(h * 0.8)))
    im.alpha_composite(e, (w - h + (h - e.width) // 2, (h - e.height) // 2))
    return im


def funnel(w, h):
    im, d = canvas(w, h, (0, 0, 0, 0))
    W = w * S
    roundel(d, W / 2, W / 2, W * 0.48, (214, 30, 40, 255), (255, 255, 255, 255),
            lambda cx, cy, r: ferry_mark(d, cx, cy, r * 0.8, (214, 30, 40, 255)))
    return down(im, w, h)


def ibb_strip(w, h):
    im, d = canvas(w, h, (227, 10, 23, 255))
    W, H = w * S, h * S
    t = "İSTANBUL BÜYÜKŞEHİR BELEDİYESİ"
    f = fit_font(BOLD, t, int(W * 0.92), int(H * 0.62))
    asc = f.getbbox("İŞÜ")
    d.text(((W - f.getlength(t)) / 2, (H - (asc[3] - asc[1])) / 2 - asc[1]), t, font=f, fill=(255, 255, 255, 255))
    return down(im, w, h)


def bars(w, h):
    col = (120, 124, 128, 255)
    im, d = canvas(w, h)
    W, H = w * S, h * S
    for x in range(0, W, 8 * S):
        d.rectangle((x, 0, x + int(1.8 * S), H), fill=col)
    for y in (0, H - 4 * S, int(H * 0.12)):
        d.rectangle((0, y, W, y + 4 * S), fill=col)
    return down(im, w, h)


def louvre(w, h):
    """Square-grid louvre panel (ref KI 05): silver frame and bars, dark square openings."""
    im, d = canvas(w, h, (205, 208, 212, 255))
    W, H = w * S, h * S
    n, bar, fr = 6, 1.4 * S, 2.2 * S
    cw = (W - 2 * fr - (n - 1) * bar) / n
    for i in range(n):
        for j in range(n):
            x = fr + i * (cw + bar)
            y = fr + j * (cw + bar)
            d.rectangle((x, y, x + cw, y + cw), fill=(62, 68, 74, 255))
    return down(im, w, h)


def gull(w, h):
    im, d = canvas(w, h)
    W, H = w * S, h * S
    c = (248, 248, 246, 255)
    d.polygon([(W * 0.02, H * 0.35), (W * 0.3, H * 0.2), (W * 0.5, H * 0.62), (W * 0.7, H * 0.2), (W * 0.98, H * 0.35),
               (W * 0.7, H * 0.38), (W * 0.52, H * 0.85), (W * 0.48, H * 0.85), (W * 0.3, H * 0.38)], fill=c)
    d.polygon([(W * 0.02, H * 0.35), (W * 0.1, H * 0.3), (W * 0.1, H * 0.36)], fill=(60, 60, 64, 255))
    d.polygon([(W * 0.98, H * 0.35), (W * 0.9, H * 0.3), (W * 0.9, H * 0.36)], fill=(60, 60, 64, 255))
    return down(im, w, h)


def main():
    out = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    put = lambda name, im: out.paste(im, RECTS[name][:2])
    x, y, w, h = RECTS["lattice"]
    put("lattice", lattice(w, h))
    x, y, w, h = RECTS["fence"]
    put("fence", fence(w, h))
    x, y, w, h = RECTS["flag"]
    put("flag", flag(w, h))
    WHITE, RED, MAROON = (250, 248, 240, 255), (214, 32, 38, 255), (120, 22, 36, 255)
    YEL, GRN, BLK, MBLUE = (255, 214, 40, 255), (70, 200, 80, 255), (24, 24, 28, 255), (40, 110, 200, 255)
    bubble = lambda d, cx, cy, H: roundel(d, cx, cy, H * 0.4, WHITE, (235, 235, 235, 255))
    redfish = lambda d, cx, cy, H: fish(d, cx, cy, H * 1.05, RED, flip=True, eye=BLK)
    boards = [
        ([([("GALATA", WHITE), ("BALIK", WHITE)], 0.6)], BLK, bubble, redfish, None),
        ([([("YAKA", RED), ("BALIK", RED)], 0.64)], WHITE, lambda d, cx, cy, H: marlin(d, cx, cy, H * 1.1, MBLUE),
         lambda d, cx, cy, H: roundel(d, cx, cy, H * 0.42, RED, WHITE, lambda x, y, r: lobster(d, x, y, r, RED)),
         (205, 205, 205, 255)),
        ([([("GALATA", WHITE)], 0.26), ([("STAR", WHITE), ("BALIK", WHITE)], 0.56)], MAROON,
         lambda d, cx, cy, H: roundel(d, cx, cy, H * 0.38, WHITE, MAROON),
         lambda d, cx, cy, H: roundel(d, cx, cy, H * 0.38, WHITE, MAROON), None),
        ([([("BALIK", RED), ("EKMEK", YEL), ("SALATA", GRN)], 0.6)], BLK, None, None, (255, 120, 40, 255)),
        ([([("MEAT", RED), ("FISH", BLK), ("HOUSE", RED)], 0.58)], WHITE, None,
         lambda d, cx, cy, H: fish(d, cx, cy, H * 0.95, RED, flip=True, eye=WHITE), (200, 40, 40, 255)),
        ([([("", WHITE)], 0.5)], RED, lambda d, cx, cy, H: roundel(d, cx, cy, H * 0.4, WHITE, RED),
         lambda d, cx, cy, H: roundel(d, cx, cy, H * 0.4, WHITE, RED), None),
    ]
    for i, (lines, bg, left, right, border) in enumerate(boards):
        x, y, w, h = RECTS[f"board{i}"]
        put(f"board{i}", board(w, h, lines, bg, left, right, border))
    for name, fn in (("metro", metro_badge), ("funnel", funnel), ("buoy", buoy), ("vname", vname), ("ibb_strip", ibb_strip), ("bars", bars),
                     ("louvre", louvre), ("gull", gull)):
        x, y, w, h = RECTS[name]
        put(name, fn(w, h))
    x, y, w, h = RECTS["iskele"]
    put("iskele", iskele(w, h))
    x, y, w, h = RECTS["sq_sh"]
    put("sq_sh", square(w, h, (255, 255, 255, 255), (22, 44, 110, 255)))
    x, y, w, h = RECTS["sq_ibb"]
    put("sq_ibb", ibb_square(w, h, (22, 44, 110, 255)))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    out.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
