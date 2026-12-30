"""Signs, posters and papers of the cutscene sets, drawn with Pillow: invented names only. The letters are set in a system
font, bent and roughened until they look painted by hand.
  python tools/models/build_sets_art.py [folder]"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else 'C:/PROJECTS/maps-from-hell/assets/raw/build_sets/tex')
FONTS = 'C:/Windows/Fonts/'
SS = 2  # drawn at twice the size


def font(name, size):
    return ImageFont.truetype(FONTS + name, int(size * SS))


def field(shape, sigma, seed):
    f = gaussian_filter(np.random.default_rng(seed).standard_normal(shape), sigma, mode='wrap')
    return f / (np.abs(f).max() + 1e-9)


def wobble(mask, amount, sigma, seed):
    """Bends a mask by a smooth random field: no two letters stay the same."""
    a = np.asarray(mask, np.float32)
    h, w = a.shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = field((h, w), sigma * SS, seed) * amount * SS
    dy = field((h, w), sigma * SS, seed + 1) * amount * SS
    fine = field((h, w), 2.2 * SS, seed + 2) * 1.1 * SS
    return Image.fromarray(map_coordinates(a, [y + dy + fine, x + dx + fine], order=1, mode='nearest').astype(np.uint8))


class Board:
    def __init__(s, w, h, ground, seed=1):
        s.w, s.h, s.seed = w * SS, h * SS, seed
        s.im = Image.new('RGB', (s.w, s.h), ground)
        s.d = ImageDraw.Draw(s.im)

    def mask(s):
        m = Image.new('L', (s.w, s.h), 0)
        return m, ImageDraw.Draw(m)

    def lay(s, mask, colour, brush=.25):
        """Paint through a mask, thin where the brush ran dry."""
        s.seed += 7
        n = field((s.h, s.w), 1.5 * SS, s.seed) * .5 + field((s.h, s.w), 9 * SS, s.seed + 3)
        streak = gaussian_filter(np.random.default_rng(s.seed).standard_normal((s.h, s.w)), (1.2 * SS, 30 * SS))
        streak /= np.abs(streak).max()
        a = np.asarray(mask, np.float32) / 255 * np.clip(1 - brush * np.clip(n + streak, 0, 1), 0, 1)
        s.im.paste(Image.new('RGB', s.im.size, colour), mask=Image.fromarray((a * 255).astype(np.uint8)))
        s.d = ImageDraw.Draw(s.im)

    def text(s, x, y, text, face, size, colour, shade=None, off=(5, 5), bend=2.5, anchor='mm', stretch=1.0, tilt=0.0, spacing=0):
        f = font(face, size)
        x, y = x * SS, y * SS
        tmp = Image.new('L', (s.w, s.h), 0)
        d = ImageDraw.Draw(tmp)
        if spacing:
            total = sum(d.textlength(c, f) for c in text) + spacing * SS * (len(text) - 1)
            cx = x - total / 2
            for c in text:
                d.text((cx, y), c, 255, f, anchor='lm')
                cx += d.textlength(c, f) + spacing * SS
        else:
            d.text((x, y), text, 255, f, anchor=anchor)
        if stretch != 1:
            t2 = tmp.resize((s.w, int(s.h * stretch)), Image.BICUBIC)
            tmp = Image.new('L', (s.w, s.h), 0)
            tmp.paste(t2, (0, int(y - y * stretch)))
        if tilt:
            tmp = tmp.rotate(tilt, center=(x, y), resample=Image.BICUBIC)
        m = wobble(tmp, bend, 34, s.seed + len(text))
        if shade:
            acc = m
            for k in range(1, max(abs(off[0]), abs(off[1])) * SS + 1):
                t = k / (max(abs(off[0]), abs(off[1])) * SS)
                acc = ImageChops.lighter(acc, ImageChops.offset(m, int(off[0] * SS * t), int(off[1] * SS * t)))
            s.lay(acc, shade)
        s.lay(m, colour)

    def line(s, pts, width, colour, bend=2.0):
        m, d = s.mask()
        d.line([(a * SS, b * SS) for a, b in pts], 255, int(width * SS), joint='curve')
        s.lay(wobble(m, bend, 40, s.seed), colour)

    def shape(s, pts, colour, bend=2.0):
        m, d = s.mask()
        d.polygon([(a * SS, b * SS) for a, b in pts], 255)
        s.lay(wobble(m, bend, 40, s.seed), colour)

    def oval(s, box, colour, bend=1.0, outline=0):
        m, d = s.mask()
        b = [v * SS for v in box]
        d.ellipse(b, None if outline else 255, 255 if outline else None, int(outline * SS))
        s.lay(wobble(m, bend, 40, s.seed), colour)

    def aged(s, tone=(120, 84, 50), amount=.35):
        a = np.asarray(s.im, np.float32)
        n = np.clip(field((s.h, s.w), 26 * SS, 5) * .7 + field((s.h, s.w), 5 * SS, 6) * .4, 0, 1)[..., None] * amount
        yy, xx = np.mgrid[0:s.h, 0:s.w]
        e = np.minimum(np.minimum(xx, s.w - xx), np.minimum(yy, s.h - yy)) / SS
        n = np.maximum(n, np.exp(-e / 14)[..., None] * amount * .8)
        s.im = Image.fromarray(np.clip(a * (1 - n) + a * np.array(tone) / 255 * n, 0, 255).astype(np.uint8))
        s.d = ImageDraw.Draw(s.im)

    def save(s, name):
        s.im.resize((s.w // SS, s.h // SS), Image.LANCZOS).save(OUT / f'{name}.png')


BOLD, HAND, COND = 'arialbd.ttf', 'segoeprb.ttf', 'impact.ttf'


def hurdaci():
    b = Board(1200, 330, (235, 224, 196), 3)
    b.line([(14, 14), (1186, 16), (1184, 316), (16, 314), (14, 14)], 12, (32, 74, 122))
    b.text(372, 122, 'HURDACI', COND, 160, (196, 32, 24), (28, 40, 66), (9, 9), 4, spacing=9)
    b.text(938, 122, 'NECMİ', COND, 126, (30, 86, 140), (240, 178, 40), (7, 7), 4, spacing=7)
    b.line([(60, 226), (1140, 222)], 5, (196, 32, 24))
    b.text(600, 268, 'DEMİR • BAKIR • ÇIKMA PARÇA', BOLD, 52, (34, 40, 52), None, bend=3)
    b.aged()
    b.save('hurdaci')


def no_touch():
    b = Board(420, 300, (238, 190, 40), 5)
    b.text(210, 88, 'KÖPEK VAR', COND, 86, (24, 22, 20), bend=3)
    b.text(210, 190, '(uyuyor)', HAND, 58, (24, 22, 20), bend=3, tilt=2)
    b.aged(amount=.45)
    b.save('dog')


def taksi():
    b = Board(420, 104, (244, 184, 30), 9)
    b.text(210, 52, 'TAKSİ', COND, 84, (22, 20, 20), bend=1, spacing=8)
    b.aged(amount=.3)
    b.save('taksi')


def riza():
    b = Board(1400, 300, (24, 74, 92), 11)
    b.line([(16, 16), (1384, 14), (1386, 286), (14, 284), (16, 16)], 9, (236, 190, 74))
    b.text(700, 122, 'RIZA USTA OTO', COND, 178, (240, 226, 190), (150, 34, 22), (9, 9), 4, spacing=12)
    b.text(700, 246, 'MOTOR • KAPORTA • ÇAY', BOLD, 50, (240, 192, 74), bend=3, spacing=5)
    b.aged((60, 44, 34), .4)
    b.save('riza')


def credit():
    b = Board(420, 520, (240, 232, 208), 21)
    b.text(210, 90, 'VERESİYE', COND, 98, (190, 30, 24), bend=3)
    b.text(210, 206, 'DÜN', COND, 120, (28, 34, 50), bend=3)
    b.text(210, 330, 'BİTTİ', COND, 120, (28, 34, 50), bend=3)
    b.text(210, 446, '- Rıza Usta', HAND, 48, (40, 70, 130), bend=2, tilt=4)
    b.aged()
    b.save('credit')


def calendar():
    b = Board(360, 520, (246, 242, 232), 31)
    d = b.d
    # a harmless picture: the Bosphorus at dusk
    for y in range(0, 270 * SS):
        t = y / (270 * SS)
        d.line([(0, y), (b.w, y)], tuple(int(p + (q - p) * t) for p, q in zip((60, 92, 150), (250, 176, 120))))
    d.rectangle([0, 200 * SS, b.w, 270 * SS], (44, 92, 128))
    d.polygon([(v * SS, w * SS) for v, w in ((0, 200), (0, 176), (60, 168), (130, 182), (200, 172), (290, 186), (360, 170), (360, 200))], (70, 64, 92))
    d.pieslice([100 * SS, 140 * SS, 170 * SS, 210 * SS], 180, 360, (52, 46, 72))
    for x in (92, 178):
        d.rectangle([x * SS, 108 * SS, (x + 5) * SS, 190 * SS], (52, 46, 72))
        d.polygon([((x - 1) * SS, 108 * SS), ((x + 6) * SS, 108 * SS), ((x + 2.5) * SS, 88 * SS)], (52, 46, 72))
    d.polygon([(v * SS, w * SS) for v, w in ((214, 226), (320, 226), (310, 240), (224, 240))], (240, 236, 226))
    d.rectangle([232 * SS, 214 * SS, 300 * SS, 226 * SS], (240, 236, 226))
    d.rectangle([262 * SS, 202 * SS, 270 * SS, 214 * SS], (220, 150, 30))
    f, g = font(COND, 46), font(BOLD, 23)
    d.text((180 * SS, 300 * SS), 'ARALIK', (190, 30, 24), f, anchor='mm')
    for i in range(31):
        c, r = i % 7, i // 7
        d.text(((42 + c * 46) * SS, (346 + r * 36) * SS), str(i + 1), (190, 30, 24) if c == 6 else (40, 40, 48), g, anchor='mm')
    m, dd = b.mask()
    dd.ellipse([(42 + 2 * 46 - 20) * SS, (346 + 4 * 36 - 18) * SS, (42 + 2 * 46 + 20) * SS, (346 + 4 * 36 + 18) * SS], outline=255, width=4 * SS)
    b.lay(wobble(m, 3, 30, 3), (40, 80, 190))
    b.aged(amount=.25)
    b.save('calendar')


def racing():
    """A poster of nothing in particular: a car's shape against stripes."""
    b = Board(520, 720, (222, 82, 38), 41)
    for i, c in enumerate(((240, 170, 50), (246, 226, 178), (30, 92, 110))):
        o = i * 74
        b.shape([(-20, 430 - o), (540, 210 - o), (540, 284 - o), (-20, 504 - o)], c, 1)
    b.shape([(40, 520), (70, 470), (150, 452), (214, 404), (330, 400), (398, 452), (466, 470), (484, 520), (470, 540), (60, 540)], (24, 24, 30), 1)
    b.shape([(172, 450), (222, 414), (270, 412), (270, 450)], (120, 190, 200), 1)
    b.shape([(284, 450), (284, 412), (324, 412), (374, 452)], (120, 190, 200), 1)
    for x in (134, 392):
        b.oval((x - 38, 500, x + 38, 576), (24, 24, 30))
        b.oval((x - 20, 518, x + 20, 558), (222, 214, 196))
    b.text(260, 92, 'SANAYİ', COND, 128, (246, 236, 206), (30, 40, 60), (5, 5), 2, spacing=5)
    b.text(260, 652, 'GRAND PRIX 1987', BOLD, 46, (246, 236, 206), bend=2)
    b.aged(amount=.3)
    b.save('racing')


def anatomy():
    """An engine chart: a cross-section with numbers nobody reads."""
    b = Board(520, 720, (222, 212, 180), 51)
    ink = (34, 60, 96)
    b.text(260, 60, 'MOTOR', COND, 82, ink, bend=1)
    b.line([(120, 640), (120, 300), (180, 240), (180, 140), (340, 140), (340, 240), (400, 300), (400, 640), (120, 640)], 7, ink, 1)
    b.line([(180, 240), (340, 240)], 5, ink, 1)
    b.shape([(196, 270), (324, 270), (324, 370), (196, 370)], (196, 92, 48), 1)
    b.line([(196, 300), (324, 300)], 4, ink, 1)
    b.line([(196, 320), (324, 320)], 4, ink, 1)
    b.line([(260, 350), (220, 520)], 22, (120, 126, 130), 1)
    b.oval((160, 440, 360, 640), ink, 1, 7)
    b.oval((196, 494, 244, 542), (196, 92, 48))
    b.oval((234, 514, 286, 566), ink)
    for i, (x, y, u, v) in enumerate(((324, 280, 470, 250), (340, 180, 470, 150), (350, 500, 470, 470), (250, 430, 60, 400), (120, 600, 56, 610))):
        b.line([(x, y), (u, v)], 3, (150, 40, 30), 1)
        b.text(u + (14 if u > 260 else -14), v, str(i + 1), BOLD, 30, (150, 40, 30), bend=1)
    b.text(260, 690, 'USTAYA KARIŞMA', BOLD, 34, ink, bend=1)
    b.aged(amount=.35)
    b.save('anatomy')


def price():
    b = Board(420, 560, (32, 62, 52), 61)
    chalk = (226, 228, 214)
    b.text(210, 58, 'FİYAT', HAND, 60, chalk, bend=2)
    for i, (a, p) in enumerate((('Yağ', '400'), ('Balata', '650'), ('Fikir', '50'), ('Akıl', 'yok'), ('Çay', 'bizden'))):
        b.text(40, 150 + i * 78, a, HAND, 46, chalk, bend=2, anchor='lm')
        b.text(385, 150 + i * 78, p, HAND, 46, (240, 206, 110), bend=2, anchor='rm')
    b.save('price')


def flag():
    """By the law's proportions (G = height)."""
    g = 480
    b = Board(720, g, (200, 20, 28), 81)
    d = b.d

    def disc(cx, r, c):
        d.ellipse([(cx - r) * g * SS, (.5 - r) * g * SS, (cx + r) * g * SS, (.5 + r) * g * SS], fill=c)
    disc(.5, .25, (248, 246, 240))
    disc(.5625, .2, (200, 20, 28))
    cx, r = .5625 - .2 + 1 / 3 + .125, .125
    pts = []
    for i in range(10):
        a, q = math.pi + i * math.pi / 5, r if i % 2 == 0 else r * .381966
        pts.append(((cx + q * math.cos(a)) * g * SS, (.5 + q * math.sin(a)) * g * SS))
    d.polygon(pts, fill=(248, 246, 240))
    b.save('flag')


def bakkal():
    """The grocer's over the road: board and window."""
    b = Board(620, 116, (196, 44, 30), 81)
    b.line([(12, 12), (608, 12), (608, 104), (12, 104), (12, 12)], 4, (246, 226, 180), 1)
    b.text(310, 58, 'BAKKAL ŞEN', COND, 84, (250, 238, 206), (92, 16, 12), (3, 3), bend=1.5, spacing=4)
    b.save('bakkal')
    b = Board(620, 520, (250, 208, 132), 83)
    r = np.random.default_rng(8)
    warm = ((214, 66, 40), (240, 168, 44), (70, 132, 78), (60, 112, 160), (238, 226, 196), (176, 84, 52), (222, 116, 150), (120, 74, 44))
    for y in (110, 200, 290):  # shelves inside
        x = 20
        while x < 590:
            w, h = r.uniform(14, 34), r.uniform(34, 66)
            b.d.rectangle([x * SS, (y - h) * SS, (x + w) * SS, y * SS], fill=warm[r.integers(len(warm))])
            x += w + r.uniform(1, 6)
        b.d.rectangle([0, y * SS, 620 * SS, (y + 9) * SS], fill=(134, 88, 50))
    b.d.rectangle([0, 300 * SS, 620 * SS, 520 * SS], fill=(150, 100, 62))
    for k, c in enumerate(((236, 128, 28), (206, 44, 34), (112, 158, 52), (238, 196, 52), (150, 60, 100))):  # crates of fruit outside
        x0 = 12 + k * 120
        for _ in range(70):
            x, y = x0 + r.uniform(8, 104), 372 + r.uniform(-34, 26)
            q, f = r.uniform(9, 13), r.uniform(.8, 1.12)
            b.d.ellipse([(x - q) * SS, (y - q) * SS, (x + q) * SS, (y + q) * SS], fill=tuple(int(min(v * f, 255)) for v in c))
            b.d.ellipse([(x - q * .5) * SS, (y - q * .6) * SS, (x - q * .1) * SS, (y - q * .2) * SS], fill=tuple(int(min(v * f + 50, 255)) for v in c))
        for i in range(3):
            b.d.rectangle([x0 * SS, (400 + i * 38) * SS, (x0 + 112) * SS, (432 + i * 38) * SS], fill=(188 - i * 12, 142 - i * 10, 88 - i * 8))
    for x in (0, 206, 412, 612):  # window frame
        b.d.rectangle([x * SS, 0, (x + 8) * SS, 335 * SS], fill=(66, 92, 84))
    b.d.rectangle([0, 0, 620 * SS, 9 * SS], fill=(66, 92, 84))
    b.save('vitrin')


def terzi():
    b = Board(620, 116, (226, 168, 52), 87)
    b.text(310, 58, 'TERZİ NURİ', COND, 84, (40, 52, 76), bend=1.5, spacing=4)
    b.save('terzi')


def oil_label():
    b = Board(512, 256, (214, 60, 34), 71)
    b.shape([(0, 90), (512, 60), (512, 170), (0, 200)], (240, 206, 90), 1)
    b.text(256, 126, 'YAĞ 20W-50', COND, 80, (30, 30, 36), bend=2)
    b.save('oil')


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (hurdaci, no_touch, taksi, riza, credit, calendar, racing, anatomy, price, flag, bakkal, terzi, oil_label):
        if not sys.argv[2:] or f.__name__ in sys.argv[2:]:
            f()
