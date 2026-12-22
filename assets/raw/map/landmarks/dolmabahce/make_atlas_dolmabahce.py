# Draws atlas slot 6 (512 x 512 RGBA) for the dolmabahce group: python -I make_atlas_dolmabahce.py
# Sub-images (x, y, w, h from the slot's top-left; build_dolmabahce.py reads the same table) keep a 4 px margin:
#   dial      clock tower dial: white face, black Roman numerals and minute ring, hands (Paul Garnier style)
#   baro      the ground-floor barometer dials in the clock tower's door / window arches
#   tughra    Abdülhamid II's tughra (refs/saat_kulesi/tughra_abdulhamid_ii_500.png, public domain) gilded on a
#             dark stone oval inside a carved cream frame: the sea and land faces of the clock tower's first storey
#   railing   black cast-iron railing with gilded spear tips (alpha cut-out), mosque garden fence + sea rail
#   plaque    the marble plaque at the mosque gate: BEZM-İ ÂLEM / VALİDE SULTAN / CAMİİ / Dolmabahçe 1851
#   doorno    the red door-number plate "36" above it
#   grille    the hall's tall arched windows: green-grey iron lattice over dark glass (arch cut out by alpha)
#   flag      Turkish flag (proportions from the flag law: crescent and star placed by the standard ratios)
#   board     info board in front of the clock tower
#   balust    white stone balustrade strip (alpha cut-out): the clock tower balcony
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "atlas", "slot6.png")
FONTS = "C:/Windows/Fonts/"
RECTS = {
    "dial": (4, 4, 248, 248),
    "baro": (260, 4, 120, 120),
    "tughra": (388, 4, 120, 120),
    "railing": (260, 132, 248, 120),
    "plaque": (4, 260, 248, 168),
    "doorno": (4, 436, 72, 72),
    "balust": (84, 436, 168, 72),
    "grille": (260, 260, 88, 248),
    "flag": (356, 260, 152, 100),
    "board": (356, 372, 152, 136),
}
SS = 4  # supersampling


def font(name, size):
    return ImageFont.truetype(FONTS + name, size)


def canvas(w, h, bg=(0, 0, 0, 0)):
    return Image.new("RGBA", (w * SS, h * SS), bg)


def down(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def dial(w):
    im = canvas(w, w)
    d = ImageDraw.Draw(im)
    W = w * SS
    c = W / 2
    R = W / 2 - 2 * SS
    d.ellipse([c - R, c - R, c + R, c + R], fill=(250, 248, 240, 255), outline=(30, 30, 34, 255), width=int(5 * SS))
    d.ellipse([c - R * 0.93, c - R * 0.93, c + R * 0.93, c + R * 0.93], outline=(30, 30, 34, 255), width=int(1.5 * SS))
    for k in range(60):  # minute ring
        a = math.radians(k * 6)
        r0 = R * (0.86 if k % 5 == 0 else 0.895)
        x0, y0 = c + math.sin(a) * r0, c - math.cos(a) * r0
        x1, y1 = c + math.sin(a) * R * 0.93, c - math.cos(a) * R * 0.93
        d.line([x0, y0, x1, y1], fill=(30, 30, 34, 255), width=int((2.2 if k % 5 == 0 else 1.0) * SS))
    f = font("timesbd.ttf", int(25 * SS * w / 248))
    nums = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    for k, t in enumerate(nums):  # numerals radial, feet toward the centre (as on the Dolmabahçe dials)
        a = k * 30
        g = Image.new("RGBA", (int(R), int(R * 0.3)), (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        bb = gd.textbbox((0, 0), t, font=f)
        gd.text(((g.width - (bb[2] - bb[0])) / 2 - bb[0], (g.height - (bb[3] - bb[1])) / 2 - bb[1]), t, font=f,
                fill=(26, 26, 30, 255))
        g = g.rotate(-a, resample=Image.BICUBIC, expand=True)
        rr = R * 0.71
        x, y = c + math.sin(math.radians(a)) * rr, c - math.cos(math.radians(a)) * rr
        im.alpha_composite(g, (int(x - g.width / 2), int(y - g.height / 2)))
    # hands at 10:09, the hour hand with a pierced tip, the minute hand long and thin
    def hand(angle, length, width, tail):
        a = math.radians(angle)
        sx, sy = math.sin(a), -math.cos(a)
        px, py = -sy, sx
        pts = [(c - sx * tail + px * width, c - sy * tail + py * width), (c + sx * length, c + sy * length),
               (c - sx * tail - px * width, c - sy * tail - py * width)]
        d.polygon(pts, fill=(22, 22, 26, 255))
    hand(10 * 30 + 9 * 0.5, R * 0.5, 7 * SS, R * 0.1)
    d.ellipse([c + math.sin(math.radians(304.5)) * R * 0.4 - 9 * SS, c - math.cos(math.radians(304.5)) * R * 0.4 - 9 * SS,
               c + math.sin(math.radians(304.5)) * R * 0.4 + 9 * SS, c - math.cos(math.radians(304.5)) * R * 0.4 + 9 * SS],
              outline=(22, 22, 26, 255), width=int(3 * SS))
    hand(9 * 6, R * 0.8, 4.5 * SS, R * 0.14)
    d.ellipse([c - 8 * SS, c - 8 * SS, c + 8 * SS, c + 8 * SS], fill=(22, 22, 26, 255))
    return down(im, w, w)


def baro(w):
    im = canvas(w, w)
    d = ImageDraw.Draw(im)
    W = w * SS
    c, R = W / 2, W / 2 - 2 * SS
    d.ellipse([c - R, c - R, c + R, c + R], fill=(245, 242, 232, 255), outline=(60, 50, 40, 255), width=int(4 * SS))
    for k in range(41):  # graduated arc over the upper 270 degrees
        a = math.radians(-135 + k * 270 / 40)
        r0 = R * (0.72 if k % 5 == 0 else 0.8)
        d.line([c + math.sin(a) * r0, c - math.cos(a) * r0, c + math.sin(a) * R * 0.88, c - math.cos(a) * R * 0.88],
               fill=(40, 36, 34, 255), width=int(1.6 * SS))
    a = math.radians(20)
    d.line([c, c, c + math.sin(a) * R * 0.85, c - math.cos(a) * R * 0.85], fill=(20, 20, 24, 255), width=int(3 * SS))
    d.ellipse([c - 6 * SS, c - 6 * SS, c + 6 * SS, c + 6 * SS], fill=(150, 120, 60, 255))
    return down(im, w, w)


def tughra(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    d.ellipse([2 * SS, 2 * SS, W - 2 * SS, H - 2 * SS], fill=(238, 228, 206, 255))          # carved cream frame
    d.ellipse([9 * SS, 9 * SS, W - 9 * SS, H - 9 * SS], fill=(74, 64, 54, 255))              # dark stone field
    d.ellipse([12 * SS, 12 * SS, W - 12 * SS, H - 12 * SS], outline=(212, 170, 70, 255), width=int(2 * SS))
    src = Image.open(os.path.join(HERE, "refs", "saat_kulesi", "tughra_abdulhamid_ii_500.png")).convert("LA")
    a = src.getchannel("A") if "A" in src.getbands() else src.convert("L").point(lambda v: 255 - v)
    lum = src.getchannel("L")
    mask = Image.eval(lum, lambda v: 255 - v)
    mask = Image.composite(mask, Image.new("L", src.size, 0), a)
    tw = int(W * 0.78)
    th = int(tw * src.height / src.width)
    mask = mask.resize((tw, th), Image.LANCZOS)
    gold = Image.new("RGBA", (tw, th), (232, 190, 82, 255))
    gold.putalpha(mask)
    im.alpha_composite(gold, ((W - tw) // 2, (H - th) // 2 + int(2 * SS)))
    return down(im, w, h)


def railing(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    iron = (28, 30, 32, 255)
    gold = (214, 172, 64, 255)
    d.rectangle([0, H * 0.86, W, H * 0.92], fill=iron)                      # bottom rail
    d.rectangle([0, H * 0.22, W, H * 0.27], fill=iron)                      # top rail
    d.rectangle([0, H * 0.70, W, H * 0.735], fill=iron)                     # lower rail
    n = 16
    for k in range(n):  # bars with spear tips
        x = (k + 0.5) * W / n
        bw = 2.2 * SS
        d.rectangle([x - bw, H * 0.12, x + bw, H * 0.92], fill=iron)
        d.polygon([(x - 6 * SS, H * 0.13), (x, H * 0.02), (x + 6 * SS, H * 0.13)], fill=gold)
        d.ellipse([x - 3.4 * SS, H * 0.135, x + 3.4 * SS, H * 0.175], fill=gold)
    for k in range(n):  # rings between the lower rails
        x = (k + 1.0) * W / n
        r = (W / n) * 0.42
        cy = (H * 0.735 + H * 0.86) / 2
        d.ellipse([x - r, cy - r * 0.9, x + r, cy + r * 0.9], outline=iron, width=int(2.4 * SS))
    for k in range(n):  # small scrolls under the top rail
        x = (k + 1.0) * W / n
        d.arc([x - 9 * SS, H * 0.27, x + 9 * SS, H * 0.38], 0, 180, fill=iron, width=int(2 * SS))
    return down(im, w, h)


def plaque(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    d.rounded_rectangle([0, 0, W - 1, H - 1], radius=10 * SS, fill=(236, 233, 226, 255), outline=(170, 162, 150, 255),
                        width=int(3 * SS))
    for x, y in ((14, 14), (w - 14, 14), (14, h - 14), (w - 14, h - 14)):  # screw heads
        d.ellipse([(x - 4) * SS, (y - 4) * SS, (x + 4) * SS, (y + 4) * SS], fill=(90, 84, 78, 255))
    gold, shadow = (196, 150, 52, 255), (120, 92, 40, 255)
    lines = [("BEZM-İ ÂLEM", 30), ("VALİDE SULTAN", 30), ("CAMİİ", 30), ("Dolmabahçe  1851", 30)]
    y = 16 * SS
    for t, s in lines:
        f = font("timesbd.ttf", int(s * SS))
        bb = d.textbbox((0, 0), t, font=f)
        tw = bb[2] - bb[0]
        k = min(1.0, (W - 30 * SS) / tw)
        if k < 1.0:
            f = font("timesbd.ttf", int(s * SS * k))
            bb = d.textbbox((0, 0), t, font=f)
            tw = bb[2] - bb[0]
        x = (W - tw) / 2 - bb[0]
        d.text((x + 1.5 * SS, y + 1.5 * SS - bb[1]), t, font=f, fill=shadow)
        d.text((x, y - bb[1]), t, font=f, fill=gold)
        y += (bb[3] - bb[1]) + 10 * SS
    return down(im, w, h)


def doorno(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    d.rounded_rectangle([2 * SS, 6 * SS, W - 2 * SS, H - 6 * SS], radius=5 * SS, fill=(196, 34, 40, 255),
                        outline=(240, 240, 236, 255), width=int(3 * SS))
    f = font("arialbd.ttf", int(40 * SS))
    bb = d.textbbox((0, 0), "36", font=f)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], (H - (bb[3] - bb[1])) / 2 - bb[1]), "36", font=f, fill=(250, 250, 248, 255))
    return down(im, w, h)


def balust(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    stone, dark = (240, 234, 220, 255), (196, 186, 168, 255)
    d.rectangle([0, 0, W, H * 0.16], fill=stone)                    # handrail
    d.rectangle([0, H * 0.13, W, H * 0.17], fill=dark)
    d.rectangle([0, H * 0.86, W, H], fill=stone)                    # plinth
    n = 7
    for k in range(n):  # turned balusters: vase profile from stacked ellipses
        x = (k + 0.5) * W / n
        bw = W / n * 0.36
        d.rectangle([x - bw * 0.55, H * 0.16, x + bw * 0.55, H * 0.24], fill=stone)
        d.ellipse([x - bw * 0.42, H * 0.22, x + bw * 0.42, H * 0.40], fill=stone)
        d.rectangle([x - bw * 0.22, H * 0.36, x + bw * 0.22, H * 0.50], fill=stone)
        d.ellipse([x - bw, H * 0.46, x + bw, H * 0.82], fill=stone)
        d.ellipse([x - bw * 0.9, H * 0.66, x + bw * 0.9, H * 0.82], fill=dark)
        d.rectangle([x - bw * 0.7, H * 0.78, x + bw * 0.7, H * 0.87], fill=stone)
    return down(im, w, h)


def grille(w, h):
    im = canvas(w, h)
    W, H = w * SS, h * SS
    glass = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(glass)
    for y in range(H):  # dark glass, lighter toward the top (sky reflection)
        t = y / H
        col = (int(48 + 40 * (1 - t)), int(62 + 44 * (1 - t)), int(70 + 50 * (1 - t)), 255)
        g.line([0, y, W, y], fill=col)
    d = ImageDraw.Draw(glass)
    iron = (52, 66, 60, 255)
    step = W / 5
    for k in range(-12, 18):  # diamond lattice
        x0 = k * step
        d.line([x0, H, x0 + H * 0.6, 0], fill=iron, width=int(2.2 * SS))
        d.line([x0, 0, x0 + H * 0.6, H], fill=iron, width=int(2.2 * SS))
    for k in range(1, 6):  # rosettes on the lattice
        cy = H * (0.25 + 0.13 * k)
        d.ellipse([W / 2 - 7 * SS, cy - 7 * SS, W / 2 + 7 * SS, cy + 7 * SS], outline=iron, width=int(2 * SS))
    d.rectangle([0, H * 0.62, W, H * 0.645], fill=iron)                     # transom bar
    d.rectangle([W / 2 - 1.6 * SS, 0, W / 2 + 1.6 * SS, H], fill=iron)    # centre mullion
    d.rectangle([0, 0, 3 * SS, H], fill=iron)
    d.rectangle([W - 3 * SS, 0, W, H], fill=iron)
    d.rectangle([0, H - 4 * SS, W, H], fill=iron)
    mask = Image.new("L", (W, H), 0)
    m = ImageDraw.Draw(mask)
    r = W / 2
    m.rectangle([0, r, W, H], fill=255)
    m.ellipse([0, 0, W, 2 * r], fill=255)
    d.arc([1 * SS, 1 * SS, W - 1 * SS, 2 * r - 1 * SS], 180, 360, fill=iron, width=int(3 * SS))
    glass.putalpha(mask)
    return down(glass, w, h)


def flag(w, h):
    # Türk Bayrağı Kanunu ratios on the hoist G = h: outer crescent circle centre 0.5G from the hoist, diameter 0.5G;
    # inner circle 0.0625G further, diameter 0.4G; star circle (diameter 0.25G) 1/3 G beyond the inner circle
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    G_ = H
    red, white = (227, 10, 23, 255), (255, 255, 255, 255)
    d.rectangle([0, 0, W, H], fill=red)
    cx, cy = 0.5 * G_, H / 2
    r1 = 0.25 * G_
    d.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], fill=white)
    cx2, r2 = cx + 0.0625 * G_, 0.2 * G_
    d.ellipse([cx2 - r2, cy - r2, cx2 + r2, cy + r2], fill=red)
    sx = cx2 + r2 + G_ / 3 + 0.125 * G_
    rs = 0.125 * G_
    pts = []
    for k in range(10):
        a = math.radians(180 + k * 36)
        rr = rs if k % 2 == 0 else rs * 0.382
        pts.append((sx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, fill=white)
    return down(im, w, h)


def board(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    d.rectangle([0, 0, W, H], fill=(24, 34, 44, 255))
    d.rectangle([4 * SS, 4 * SS, W - 4 * SS, H - 4 * SS], outline=(212, 172, 72, 255), width=int(2 * SS))
    lines = [("DOLMABAHÇE", "arialbd.ttf", 22, (250, 246, 236, 255)), ("SAAT KULESİ", "arialbd.ttf", 22, (250, 246, 236, 255)),
             ("Sultan II. Abdülhamid", "arial.ttf", 13, (212, 172, 72, 255)), ("1890 – 1895", "arial.ttf", 13, (212, 172, 72, 255)),
             ("Mimar Sarkis Balyan", "arial.ttf", 12, (220, 220, 214, 255))]
    y = 14 * SS
    for t, fn, s, col in lines:
        f = font(fn, int(s * SS))
        bb = d.textbbox((0, 0), t, font=f)
        tw = bb[2] - bb[0]
        k = min(1.0, (W - 20 * SS) / tw)
        if k < 1:
            f = font(fn, int(s * SS * k))
            bb = d.textbbox((0, 0), t, font=f)
            tw = bb[2] - bb[0]
        d.text(((W - tw) / 2 - bb[0], y - bb[1]), t, font=f, fill=col)
        y += (bb[3] - bb[1]) + (9 if s > 20 else 7) * SS
    return down(im, w, h)


def main():
    slot = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    makers = {"dial": lambda w, h: dial(w), "baro": lambda w, h: baro(w), "tughra": tughra, "railing": railing,
              "plaque": plaque, "doorno": doorno, "balust": balust, "grille": grille, "flag": flag, "board": board}
    for k, (x, y, w, h) in RECTS.items():
        sub = makers[k](w, h)
        slot.alpha_composite(sub, (x, y))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    slot.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
