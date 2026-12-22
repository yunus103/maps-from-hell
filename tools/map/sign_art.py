"""Shop texts and icon boards of the touch-up sign pass (touch_signs.py): what they say, which front they may hang on,
and the PIL drawing of the atlas half they live in. The older half (sign_atlas.py) stays as it was.

Fonts come from Windows / Office like those of sign_atlas.py; letters a font lacks (İ Ğ Ş) are put together here.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIZE = 1024  # each half of the atlas is SIZE x SIZE
ROW, SMALL_ROW, ICON = 44, 30, (128, 80)  # px: shop boards, second boards, icon boards
CAP = 7  # px at each board end that keep their size; the next pixels are the plain stretch zone
SS = 4  # drawing scale

FONT = {'rock': 'ROCKEB.TTF', 'arial': 'ariblk.ttf', 'impact': 'impact.ttf', 'georgia': 'georgiab.ttf',
        'cooper': 'COOPBL.TTF', 'segoe': 'seguibl.ttf', 'gill': 'GILSANUB.TTF', 'elephant': 'ELEPHNT.TTF'}

WOOD, GOLD = '#4a2a1a', '#d9b45a'
CREAM, WHITE, INK, YELLOW = '#faf0d8', '#fffaf0', '#2a1c18', '#f8d440'
RED, WINE, GREEN, BOTTLE, BLUE, NAVY, TEAL, ORANGE, MUSTARD, PINK, LILAC, BROWN, BLACK, SKY, MINT = (
    '#c4402f', '#8a2430', '#3fa060', '#2d6c4a', '#3a72c0', '#1f3a68', '#2a9a94', '#ee8a3c', '#f0b63c', '#f09aa8',
    '#8264b4', '#6e4426', '#24262b', '#8fd0ea', '#a4dcb6')

# Fronts by what their window and pavement show. 'open': a shop window without goods of its own; 'shut': closed
# shutter; 'fruit' / 'flower': displays of crates / plants built into the ground-floor module.
ANY = 'open shut'
# text: (trade, front kinds, icon boards, board, ink, font, frame). Two texts of one trade count as a repeat.
NEW = {
    'KÖFTECİ': ('köfte', 'meal open shut', 'skewer', RED, WHITE, 'rock', 1),
    'PİDECİ': ('pide', 'meal bakery open shut', 'pide', MUSTARD, INK, 'arial', 0),
    'ÇORBACI': ('çorba', 'meal open shut', 'soup', ORANGE, WHITE, 'cooper', 2),
    'OCAKBAŞI': ('ocakbaşı', 'meal', 'skewer soup', BLACK, YELLOW, 'rock', 2),
    'MEYHANE': ('meyhane', 'meal', 'fish cheese', NAVY, CREAM, 'elephant', 2),
    'BALIK LOKANTASI': ('balık', 'meal', 'fish', SKY, NAVY, 'rock', 1),
    'MANTI EVİ': ('mantı', 'meal tea', 'soup', CREAM, WINE, 'georgia', 1),
    'DÖNERCİ': ('döner', 'meal bufe', 'doner', YELLOW, RED, 'impact', 0),
    'KOKOREÇÇİ': ('kokoreç', 'meal bufe shut', 'skewer bread', WINE, YELLOW, 'arial', 1),
    'İŞKEMBECİ': ('işkembe', 'meal', 'soup', TEAL, WHITE, 'rock', 0),
    'PİLAVCI': ('pilav', 'meal bufe', 'soup', BLUE, YELLOW, 'cooper', 0),
    'ESNAF LOKANTASI': ('lokanta', 'meal', 'soup skewer', BOTTLE, CREAM, 'georgia', 2),
    'MİDYECİ': ('midye', 'meal bufe', 'fish', NAVY, YELLOW, 'segoe', 1),
    'GÖZLEMECİ': ('gözleme', 'meal tea', 'pide tea', GREEN, WHITE, 'cooper', 1),
    'ÇİĞ KÖFTECİ': ('çiğ köfte', 'meal bufe', 'skewer', GREEN, YELLOW, 'arial', 0),
    'HACI HASAN OĞULLARI': ('hacı hasan', 'meal tea', 'cake doner', WINE, CREAM, 'georgia', 1),
    'BÖREKÇİ': ('börek', 'tea bakery meal open', 'pide tea', MUSTARD, WINE, 'rock', 1),
    'KIRAATHANE': ('kahvehane', 'tea', 'tea coffee', BROWN, CREAM, 'georgia', 2),
    'MUHALLEBİCİ': ('muhallebi', 'tea', 'cake icecream', PINK, WINE, 'cooper', 1),
    'TATLICI': ('tatlı', 'tea', 'cake', ORANGE, WHITE, 'rock', 0),
    'PASTANE': ('pastane', 'tea bakery', 'cake coffee', PINK, WINE, 'elephant', 2),
    'BOZACI': ('boza', 'tea', 'jar nuts', CREAM, BROWN, 'elephant', 1),
    'ÇINARALTI': ('çınaraltı', 'tea', 'tea coffee', BOTTLE, YELLOW, 'cooper', 2),
    'KURU KAHVECİ': ('kahve', 'tea spice', 'coffee', BROWN, YELLOW, 'rock', 1),
    'KÜNEFECİ': ('künefe', 'tea', 'cake tea', RED, YELLOW, 'cooper', 0),
    'SİMİTÇİ': ('simit', 'tea bufe bakery', 'simit tea', TEAL, WHITE, 'arial', 0),
    'ŞEN KAHVE': ('şen kahve', 'tea', 'tea simit', BLUE, WHITE, 'georgia', 1),
    'SALEPÇİ': ('salep', 'tea', 'coffee teapot', LILAC, WHITE, 'rock', 0),
    'GAZOZCU': ('gazoz', 'tea bufe', 'jar', YELLOW, BLUE, 'segoe', 0),
    'ŞARKÜTERİ': ('şarküteri', 'fruit open shut', 'cheese', RED, CREAM, 'georgia', 2),
    'KURUYEMİŞ': ('kuruyemiş', 'fruit spice bufe open', 'nuts', BROWN, YELLOW, 'rock', 0),
    'AKTAR': ('aktar', 'fruit spice open', 'jar spice', BOTTLE, CREAM, 'elephant', 1),
    'TURŞUCU': ('turşu', 'fruit open shut', 'jar', GREEN, YELLOW, 'rock', 1),
    'PEYNİRCİ': ('peynir', 'fruit open', 'cheese', YELLOW, INK, 'cooper', 1),
    'ZEYTİNCİ': ('zeytin', 'fruit open', 'jar', BOTTLE, YELLOW, 'georgia', 0),
    'KÖY ÜRÜNLERİ': ('köy ürünleri', 'fruit', 'cheese jar', CREAM, BOTTLE, 'cooper', 2),
    'MARKET': ('market', 'fruit', 'apple bread', ORANGE, NAVY, 'arial', 0),
    'KASAP': ('kasap', ANY, 'meat', RED, WHITE, 'arial', 2),
    'BALIKÇI': ('balıkçı', ANY, 'fish', BLUE, WHITE, 'cooper', 0),
    'ANAHTARCI': ('anahtar', ANY, 'key', YELLOW, BLACK, 'impact', 1),
    'NALBUR': ('nalbur', ANY, 'hammer', ORANGE, BLACK, 'arial', 1),
    'HIRDAVAT': ('hırdavat', ANY, 'hammer key', NAVY, YELLOW, 'impact', 0),
    'SAATÇİ': ('saat', ANY + ' jewel', 'watch', BLACK, GOLD, 'elephant', 2),
    'TUHAFİYE': ('tuhafiye', ANY + ' tailor', 'spool shirt', PINK, NAVY, 'georgia', 0),
    'KİTAPÇI': ('kitap', ANY, 'book', TEAL, CREAM, 'georgia', 2),
    'SAHAF': ('sahaf', ANY + ' jewel', 'book', CREAM, WINE, 'elephant', 2),
    'EMLAK': ('emlak', ANY, 'house', WHITE, BLUE, 'segoe', 0),
    'PLAKÇI': ('plak', ANY + ' jewel', 'vinyl', LILAC, YELLOW, 'cooper', 0),
    'GÖZLÜKÇÜ': ('gözlük', ANY + ' jewel', 'glasses', WHITE, TEAL, 'gill', 0),
    'ZÜCCACİYE': ('züccaciye', ANY, 'teapot', SKY, NAVY, 'georgia', 0),
    'MANİFATURA': ('manifatura', ANY + ' tailor', 'shirt spool', WINE, WHITE, 'rock', 0),
    'KURU TEMİZLEME': ('kuru temizleme', ANY, 'shirt', SKY, NAVY, 'segoe', 1),
    'YORGANCI': ('yorgan', ANY + ' tailor', 'spool', MUSTARD, WINE, 'cooper', 0),
    'ANTİKACI': ('antika', ANY + ' jewel carpet', 'lamp', BROWN, CREAM, 'elephant', 2),
    'FOTOĞRAFÇI': ('fotoğraf', ANY, 'camera', BLACK, WHITE, 'segoe', 0),
    'BİSİKLETÇİ': ('bisiklet', ANY, 'bicycle', GREEN, WHITE, 'segoe', 0),
    'HEDİYELİK': ('hediyelik', ANY + ' jewel carpet', 'gift lamp', RED, YELLOW, 'cooper', 1),
    'OYUNCAKÇI': ('oyuncak', ANY, 'toy', YELLOW, RED, 'cooper', 0),
    'ÇANTACI': ('çanta', ANY + ' shelves', 'bag', BROWN, WHITE, 'gill', 0),
    'AYAKKABICI': ('ayakkabı', ANY + ' shelves', 'boot', TEAL, YELLOW, 'rock', 0),
    'ÜÇ KARDEŞLER': ('üç kardeşler', ANY + ' shelves', 'house', NAVY, WHITE, 'rock', 2),
    'BAKIRCI': ('bakır', ANY + ' carpet', 'teapot', '#b4602c', CREAM, 'elephant', 1),
    'ERKEK KUAFÖRÜ': ('erkek kuaförü', 'barber', 'scissors', NAVY, WHITE, 'segoe', 1),
    'LALE ÇİÇEK': ('çiçek', 'flower', 'flower', WINE, '#f8d8e4', 'cooper', 0),
    'FİDANLIK': ('fidan', 'flower', 'pot', BOTTLE, YELLOW, 'cooper', 1),
}
# The atlas' first texts: cell (kit_lib.WORDS order, or WORDS2 of the second atlas) and the same facts.
OLD = {
    'FIRIN': ('fırın', 'bakery open shut', 'bread simit'), 'BAKKAL': ('bakkal', 'fruit open shut', 'apple bread'),
    'ECZANE': ('eczane', 'open', 'pharmacy'), 'KUAFÖR': ('kuaför', 'barber open shut', 'scissors'),
    'ÇAY OCAĞI': ('çay ocağı', 'tea', 'tea'), 'LOKANTA': ('lokanta', 'meal', 'soup skewer'),
    'TERZİ': ('terzi', 'tailor open shut', 'spool scissors'), 'BÜFE': ('büfe', 'bufe open', 'simit tea bread'),
    'KEBAP': ('kebap', 'meal', 'doner'), 'LAHMACUN': ('lahmacun', 'meal', 'lahmacun'),
    'DONDURMA': ('dondurma', 'icecream tea', 'icecream'), 'ÇİÇEKÇİ': ('çiçek', 'flower', 'flower'),
    'ELEKTRONİK': ('elektronik', 'open shut', 'tv'), 'PETSHOP': ('petshop', 'open shut', 'paw'),
    'KIRTASİYE': ('kırtasiye', 'open shut', 'pencil book'), 'MANAV': ('manav', 'fruit', 'apple'),
}
OLD2 = {
    'BERBER': ('berber', 'barber open shut', 'scissors'), 'KUYUMCU': ('kuyum', 'jewel', 'ring'),
    'BAHARAT': ('baharat', 'spice', 'spice'), 'HALI': ('halı', 'carpet', 'carpet'),
    'KUNDURACI': ('kundura', 'shelves open shut', 'boot'),
}
TEXTS = {t: v[:3] for t, v in [*OLD.items(), *OLD2.items(), *NEW.items()]}
# Second boards over a restaurant's fascia.
SECOND = {'PAKET SERVİS': (YELLOW, RED), 'AİLE SALONU': (BOTTLE, CREAM), 'SULU YEMEK': (ORANGE, WHITE), 'IZGARA': (BLACK, YELLOW),
          'HER GÜN TAZE': (WHITE, BOTTLE), 'USTANIN YERİ': (WINE, CREAM), '1958\'DEN BERİ': (CREAM, WINE), 'EV YEMEKLERİ': (MINT, BOTTLE)}

ICONS1 = ['bread', 'tea', 'fish', 'coffee', 'doner', 'lahmacun', 'icecream', 'pharmacy',
          'flower', 'tv', 'paw', 'pencil', 'scissors', 'spool', 'simit', 'apple']  # kit_lib.ICONS
ICONS2 = ['tyre', 'wrench', 'car', 'ferry', 'carpet', 'spice', 'ring', 'boot']  # kit_lib.ICONS2, second atlas
WORDS1 = ['FIRIN', 'BAKKAL', 'ECZANE', 'KUAFÖR', 'ÇAY OCAĞI', 'LOKANTA', 'TERZİ', 'BÜFE',
          'KEBAP', 'LAHMACUN', 'DONDURMA', 'ÇİÇEKÇİ', 'ELEKTRONİK', 'PETSHOP', 'KIRTASİYE', 'MANAV']
WORDS2 = ['OTO TAMİR', 'GARAJ', 'GALERİ', 'LASTİKÇİ', 'KAPORTA', 'BOYA', 'YEDEK PARÇA', 'İSKELE',
          'BAHARAT', 'HALI', 'BERBER', 'KUYUMCU', 'KUNDURACI', 'BİLET', 'KAYNAK', 'SANAYİ']

_fonts = {}


def slug(text):
    """ASCII node name part."""
    return ''.join(c for c in text.translate(str.maketrans('ÇĞIİÖŞÜ', 'cgiiosu')).lower().replace(' ', '_') if c.isalnum() or c == '_')


# ---------------------------------------------------------------- lettering
def font(name, size):
    if (name, size) not in _fonts:
        _fonts[name, size] = ImageFont.truetype('C:/Windows/Fonts/' + FONT[name], size)
    return _fonts[name, size]


def _mask(f, ch, pad):
    im = Image.new('L', (int(f.getlength(ch)) + 2 * pad, 4 * pad))
    ImageDraw.Draw(im).text((pad, 3 * pad), ch, font=f, fill=255, anchor='ls')
    return np.asarray(im)


def glyph(name, size, ch):
    """Coverage of one letter and its baseline row; missing accented letters are composed from the plain one."""
    f, pad = font(name, size), size
    m = _mask(f, ch, pad)
    if ch in 'İĞŞ' and name in ('rock', 'cooper', 'gill') and (ch != 'Ş' or name != 'gill'):
        m = _mask(f, {'İ': 'I', 'Ğ': 'G', 'Ş': 'S'}[ch], pad).copy()
        im = Image.fromarray(m)
        d = ImageDraw.Draw(im)
        box = im.getbbox()
        cx, cap = (box[0] + box[2]) / 2, 3 * pad - box[1]
        if ch == 'İ':
            r = cap * .125
            d.ellipse((cx - r, box[1] - cap * .11 - 2 * r, cx + r, box[1] - cap * .11), fill=255)
        elif ch == 'Ğ':
            w, h = cap * .27, cap * .2
            d.arc((cx - w, box[1] - cap * .1 - 2 * h, cx + w, box[1] - cap * .08), 15, 165, fill=255, width=round(cap * .11))
        m = np.asarray(im)
        if ch == 'Ş':  # the cedilla of the font's own Ç
            c, plain = (np.asarray(_mask(f, k, pad)) for k in 'ÇC')
            low = c.astype(int) - plain
            low[:3 * pad - round(cap * .03)] = 0
            low = np.clip(low, 0, 255).astype(np.uint8)
            xs = np.nonzero(low.max(0))[0]
            tail, at = low[:, xs[0]:xs[-1] + 1], round(cx - (xs[-1] - xs[0]) / 2)
            m = m.copy()
            m[:, at:at + tail.shape[1]] = np.maximum(m[:, at:at + tail.shape[1]], tail)
    xs = np.nonzero(m.max(0) > 8)[0]
    return m[:, xs[0]:xs[-1] + 1], 3 * pad


def lettering(text, name, cap):
    """Coverage image of a line with capitals `cap` px high, and the row of its baseline."""
    ref = font(name, 200).getbbox('H', anchor='ls')
    size = round(200 * cap / -ref[1])
    space, track = round(cap * .42), max(1, round(cap * .075))
    parts, x = [], 0
    for ch in text:
        if ch == ' ':
            x += space
            continue
        g, base = glyph(name, size, ch)
        parts.append((x, g))
        x += g.shape[1] + track
    out = np.zeros((parts[0][1].shape[0], x - track), np.uint8)
    for at, g in parts:
        out[:, at:at + g.shape[1]] = np.maximum(out[:, at:at + g.shape[1]], g)
    return out, base


# ---------------------------------------------------------------- boards
def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def shade(h, k):
    return tuple(min(255, round(v * k)) for v in rgb(h))


def board(text, bg, ink, name, frame, h):
    """A painted board h px high, as wide as its text needs. Its ends are plain, so the mesh can stretch them."""
    H = h * SS
    cap = H * (.6 if frame == 0 else .56)
    marks = any(c in 'İĞÖÜ' for c in text), any(c in 'ÇŞ' for c in text)
    if all(marks):
        cap *= .93
    m, base = lettering(text, name, cap)
    w = math.ceil(m.shape[1] / SS) + 2 * (CAP + 5)
    im = Image.new('RGB', (w * SS, H), rgb(WOOD))
    d = ImageDraw.Draw(im)
    b = 2 * SS
    d.rectangle((b, b, w * SS - b - 1, H - b - 1), fill=rgb(bg))
    d.rectangle((b, H * .8, w * SS - b - 1, H - b - 1), fill=shade(bg, .9))
    dark = sum(rgb(bg)) < 330
    if frame:
        edge = rgb(GOLD) if dark or frame == 2 else shade(bg, .62)
        t = SS * 1.4
        lines = [(4.2, 4.2 + 1.4), (h - 4.2 - 1.4, h - 4.2)]
        for y0, y1 in lines:
            d.rectangle((b if frame == 1 else 4 * SS, y0 * SS, w * SS - (b if frame == 1 else 4 * SS) - 1, y1 * SS), fill=edge)
        if frame == 2:
            for x in (4 * SS, w * SS - 4 * SS - t):
                d.rectangle((x, 4.2 * SS, x + t, (h - 4.2) * SS), fill=edge)
    rows = np.nonzero(m.max(1) > 8)[0]
    top, bottom = base - rows[0], rows[-1] - base
    y = (H + (base - np.nonzero(m[:, :max(1, m.shape[1])].max(1) > 8)[0][0]) - bottom) / 2  # optical box centred
    y = .55 * y + .45 * (H + cap) / 2  # mostly the capitals decide, accents push a little
    y = min(max(y, top + 2.6 * SS), H - bottom - 2.6 * SS)
    at = ((w * SS - m.shape[1]) // 2, round(y) - base)
    mask = Image.fromarray(m)
    if name not in ('segoe',):
        im.paste(shade(bg, .55) if not dark else shade(bg, .45), (at[0] + SS, at[1] + round(1.2 * SS)), mask)
    im.paste(rgb(ink), at, mask)
    return im.resize((w, h), Image.LANCZOS)


# ---------------------------------------------------------------- icons (drawn on a 128 x 80 grid, y down)
class Pen:
    def __init__(s, bg):
        s.im = Image.new('RGB', (ICON[0] * SS, ICON[1] * SS), rgb(WOOD))
        s.d = ImageDraw.Draw(s.im)
        s.rect(4, 4, 124, 76, GOLD)
        s.rect(6, 6, 122, 74, bg)

    def rect(s, x0, y0, x1, y1, c, r=0):
        s.d.rounded_rectangle((x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1), r * SS, fill=rgb(c))

    def oval(s, x, y, rx, ry, c):
        s.d.ellipse(((x - rx) * SS, (y - ry) * SS, (x + rx) * SS, (y + ry) * SS), fill=rgb(c))

    def ring(s, x, y, r, w, c):
        s.d.ellipse(((x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS), outline=rgb(c), width=round(w * SS))

    def poly(s, pts, c):
        s.d.polygon([(x * SS, y * SS) for x, y in pts], fill=rgb(c))

    def line(s, pts, w, c):
        s.d.line([(x * SS, y * SS) for x, y in pts], fill=rgb(c), width=round(w * SS), joint='curve')
        for x, y in (pts[0], pts[-1]):
            s.oval(x, y, w / 2, w / 2, c)

    def arc(s, x, y, rx, ry, a0, a1, w, c):
        s.d.arc(((x - rx) * SS, (y - ry) * SS, (x + rx) * SS, (y + ry) * SS), a0, a1, fill=rgb(c), width=round(w * SS))


def _meat(p):
    p.oval(60, 41, 34, 24, '#8a2430')
    p.oval(59, 39, 31, 21, '#fbeadb')
    p.oval(58, 39, 27, 17.5, '#d8483e')
    p.oval(47, 36, 8, 6.5, '#fbeadb')
    p.oval(47, 36, 4.5, 3.5, '#e8d2b8')
    p.arc(62, 40, 15, 9, 300, 80, 2.2, '#f2a79a')
    p.arc(66, 40, 21, 13, 310, 60, 2, '#f2a79a')
    p.line([(90, 50), (102, 58)], 7, '#fbeadb')
    p.oval(105, 56, 4.5, 4.5, '#fbeadb')
    p.oval(102, 62, 4.5, 4.5, '#fbeadb')


def _key(p):
    p.ring(40, 40, 18, 8, '#24262b')
    p.rect(56, 36, 106, 44, '#24262b', 2)
    p.rect(88, 42, 95, 56, '#24262b')
    p.rect(99, 42, 106, 53, '#24262b')


def _book(p):
    p.poly([(64, 24), (24, 17), (24, 60), (64, 67), (104, 60), (104, 17)], '#8a2430')
    p.poly([(64, 24), (28, 15), (28, 56), (64, 63)], '#fffaf0')
    p.poly([(64, 24), (100, 15), (100, 56), (64, 63)], '#f0e4c8')
    for i in range(4):
        y = 26 + i * 8
        p.line([(35, y - 3), (57, y + 2)], 2, '#8a7a68')
        p.line([(93, y - 3), (71, y + 2)], 2, '#8a7a68')


def _cake(p):
    p.oval(64, 66, 40, 5, '#fffaf0')
    p.rect(34, 40, 94, 65, '#a8582c', 3)
    p.rect(34, 50, 94, 55, '#fbe8c8')
    p.rect(34, 32, 94, 43, '#fffaf0', 5)
    for x in (40, 52, 64, 76, 88):
        p.oval(x, 43, 5, 6, '#fffaf0')
    for x in (46, 64, 82):
        p.oval(x, 29, 5, 5, '#d8302a')
        p.line([(x, 25), (x + 3, 19)], 1.6, '#3a7a34')


def _hammer(p):
    p.line([(38, 66), (76, 26)], 9, '#a86a34')
    p.poly([(60, 14), (69, 8), (100, 34), (92, 43)], '#5a626c')
    p.poly([(92, 43), (100, 34), (107, 41), (99, 50)], '#3a4048')
    p.poly([(60, 14), (69, 8), (62, 7), (50, 15), (56, 19)], '#3a4048')


def _watch(p):
    p.poly([(52, 8), (76, 8), (73, 22), (55, 22)], '#8a4a26')
    p.poly([(55, 58), (73, 58), (76, 72), (52, 72)], '#8a4a26')
    p.oval(64, 40, 25, 25, '#d9b45a')
    p.oval(64, 40, 20, 20, '#fffaf0')
    for i in range(12):
        a = math.pi * i / 6
        p.oval(64 + 16.5 * math.sin(a), 40 - 16.5 * math.cos(a), 1.5, 1.5, '#24262b')
    p.line([(64, 40), (64, 28)], 3, '#24262b')
    p.line([(64, 40), (73, 45)], 3, '#c4402f')


def _glasses(p):
    for x in (41, 87):
        p.oval(x, 42, 21, 17, '#24262b')
        p.oval(x, 42, 16, 12, '#7cc4dc')
        p.line([(x - 7, 46), (x + 1, 36)], 3, '#e8fbff')
    p.arc(64, 42, 8, 8, 190, 350, 5, '#24262b')
    p.line([(20, 38), (14, 30)], 5, '#24262b')
    p.line([(108, 38), (114, 30)], 5, '#24262b')


def _shirt(p):
    p.poly([(50, 14), (78, 14), (102, 26), (94, 42), (84, 37), (84, 68), (44, 68), (44, 37), (34, 42), (26, 26)], '#fffaf0')
    p.poly([(50, 14), (64, 26), (78, 14), (72, 11), (56, 11)], '#c8d8e4')
    p.poly([(61, 25), (67, 25), (69, 48), (64, 54), (59, 48)], '#c4402f')


def _vinyl(p):
    p.oval(58, 40, 30, 30, '#1c1c20')
    for r in (25, 21, 17):
        p.ring(58, 40, r, .9, '#54545c')
    p.oval(58, 40, 11, 11, '#d8443a')
    p.oval(58, 40, 2.4, 2.4, '#fffaf0')
    p.line([(106, 14), (104, 40), (84, 52)], 3.4, '#c8ccd2')
    p.oval(106, 14, 5, 5, '#8a9098')


def _jar(p):
    p.rect(44, 20, 84, 70, '#dceee0', 8)
    p.rect(47, 30, 81, 67, '#a8c850', 6)
    for x, y in ((55, 40), (68, 37), (75, 48), (58, 53), (70, 59)):
        p.oval(x, y, 5, 8, '#4c8a34')
    p.oval(62, 46, 5, 5, '#d8443a')
    p.rect(42, 11, 86, 22, '#c4402f', 3)
    p.rect(49, 27, 53, 62, '#f4fbf4', 2)


def _cheese(p):
    p.poly([(22, 46), (88, 18), (106, 40), (106, 44)], '#ffe488')
    p.poly([(22, 46), (106, 42), (106, 64), (22, 66)], '#f0b428')
    for x, y, r in ((42, 57, 5), (64, 53, 6.5), (88, 58, 5.5), (80, 34, 4)):
        p.oval(x, y, r, r * .85, '#c98a18')


def _pide(p):
    p.poly([(12, 40), (40, 20), (88, 20), (116, 40), (88, 60), (40, 60)], '#c8803a')
    p.poly([(22, 40), (44, 26), (84, 26), (106, 40), (84, 54), (44, 54)], '#f0b850')
    for i, x in enumerate((38, 50, 62, 74, 88)):
        p.oval(x, 40 + (5 if i % 2 else -5), 5.5, 4.5, ('#c4402f', '#5a9a3a')[i % 2])
    p.oval(64, 40, 8, 7, '#fff4d8')
    p.oval(64, 40, 4.5, 4, '#f4a020')


def _soup(p):
    for x in (50, 64, 78):
        p.line([(x, 28), (x + 4, 22), (x, 16), (x + 3, 11)], 2.6, '#fffaf0')
    p.d.pieslice((26 * SS, 6 * SS, 102 * SS, 70 * SS), 0, 180, fill=rgb('#fffaf0'))
    p.rect(48, 66, 80, 71, '#e0d4bc', 2)
    p.oval(64, 38, 38, 7.5, '#e0d4bc')
    p.oval(64, 38, 33, 5.5, '#d8642c')
    for x in (52, 66, 78):
        p.oval(x, 38, 3, 1.6, '#4c8a34')


def _skewer(p):
    for y in (26, 40, 54):
        p.line([(14, y), (114, y)], 2.6, '#d4d8dc')
        for i, x in enumerate((32, 45, 58, 71, 84, 97)):
            c = ('#7a3a1c', '#4c9a3a', '#7a3a1c', '#d8443a', '#7a3a1c', '#f0c040')[(i + y // 14) % 6]
            p.rect(x - 5.5, y - 5.5, x + 5.5, y + 5.5, c, 2.5)


def _house(p):
    p.rect(40, 36, 88, 68, '#fffaf0')
    p.poly([(30, 38), (64, 10), (98, 38)], '#c4402f')
    p.rect(82, 14, 90, 30, '#8a4a26')
    p.rect(58, 46, 71, 68, '#8a4a26')
    p.rect(44, 44, 54, 55, '#4a90c8')
    p.rect(75, 44, 85, 55, '#4a90c8')


def _teapot(p):
    p.arc(92, 44, 13, 13, 270, 90, 5, '#b4602c')
    p.line([(42, 50), (28, 42), (24, 28)], 6, '#b4602c')
    p.oval(64, 47, 29, 22, '#c8743a')
    p.oval(56, 41, 9, 7, '#eaa870')
    p.oval(64, 26, 16, 5, '#9a4e22')
    p.oval(64, 18, 4.5, 4.5, '#9a4e22')
    p.rect(48, 66, 80, 71, '#9a4e22', 2)


def _camera(p):
    p.rect(46, 14, 80, 30, '#3a3e46', 4)
    p.rect(24, 24, 104, 66, '#24262b', 6)
    p.rect(24, 34, 104, 40, '#c8ccd2')
    p.oval(64, 46, 18, 18, '#c8ccd2')
    p.oval(64, 46, 14, 14, '#2a5a9a')
    p.oval(59, 41, 5, 4, '#a8d8f4')
    p.oval(94, 30, 3, 3, '#d8443a')


def _bicycle(p):
    for x in (36, 92):
        p.ring(x, 50, 19, 4, '#24262b')
    p.line([(36, 50), (52, 28), (80, 28), (60, 50), (36, 50)], 4, '#d8302a')
    p.line([(60, 50), (50, 22)], 4, '#d8302a')
    p.line([(92, 50), (78, 18), (88, 16)], 4, '#d8302a')
    p.line([(43, 21), (57, 21)], 5, '#24262b')
    p.oval(60, 50, 4.5, 4.5, '#24262b')


def _gift(p):
    p.rect(36, 34, 92, 70, '#d8302a')
    p.rect(32, 26, 96, 38, '#f04a3e')
    p.rect(59, 26, 69, 70, '#f8d440')
    p.ring(54, 18, 9, 4, '#f8d440')
    p.ring(74, 18, 9, 4, '#f8d440')


def _nuts(p):
    p.poly([(30, 40), (98, 40), (88, 70), (40, 70)], '#fffaf0')
    p.poly([(33, 48), (95, 48), (93, 55), (35, 55)], '#c4402f')
    for i, (x, y) in enumerate(((36, 36), (48, 31), (60, 27), (72, 30), (84, 32), (93, 37), (54, 38), (68, 38), (80, 39))):
        p.oval(x, y, 7.5, 5.5, ('#b8742e', '#8a5220', '#d8a860')[i % 3])


def _bag(p):
    p.arc(64, 30, 17, 18, 180, 360, 5, '#5a2e16')
    p.poly([(34, 30), (94, 30), (102, 68), (26, 68)], '#a8562a')
    p.poly([(34, 30), (94, 30), (96, 42), (64, 52), (32, 42)], '#7a3a1c')
    p.oval(64, 49, 5, 5, '#f8d440')


def _lamp(p):
    p.oval(58, 48, 32, 13, '#d8a030')
    p.poly([(80, 44), (112, 30), (114, 35), (86, 57)], '#d8a030')
    p.arc(28, 45, 11, 11, 60, 300, 4, '#d8a030')
    p.oval(56, 34, 14, 5, '#a87418')
    p.oval(56, 27, 4, 4, '#a87418')
    p.poly([(44, 60), (72, 60), (82, 69), (34, 69)], '#a87418')
    p.oval(50, 44, 13, 3.5, '#f8dc88')
    p.poly([(114, 32), (110, 22), (116, 12), (120, 24)], '#f07020')


def _pot(p):
    p.poly([(44, 48), (84, 48), (78, 71), (50, 71)], '#c4602f')
    p.rect(41, 42, 87, 51, '#d87840', 2)
    for x, y, c in ((44, 24, '#3a8a3a'), (84, 24, '#3a8a3a'), (54, 14, '#5ab04a'), (74, 14, '#5ab04a'), (64, 24, '#3f9a40')):
        p.line([(64, 43), (x, y)], 3, '#2f7a34')
        p.oval(x, y, 10, 7, c)


def _toy(p):
    p.arc(64, 34, 44, 36, 35, 145, 6, '#3a72c0')
    p.poly([(38, 34), (82, 34), (86, 52), (34, 52)], '#d8302a')
    p.poly([(76, 38), (84, 12), (104, 20), (104, 28), (92, 28), (88, 46)], '#d8302a')
    p.poly([(82, 12), (76, 30), (71, 33), (74, 14)], '#f8d440')
    for x in (42, 80):
        p.line([(x, 50), (x - 3, 63)], 6, '#d8302a')
    p.poly([(38, 34), (26, 40), (24, 54), (34, 44)], '#f8d440')
    p.rect(50, 30, 68, 40, '#f8d440', 3)
    p.oval(92, 20, 2, 2, '#24262b')


ICONS = {'meat': ('#fbeadb', _meat), 'key': (MUSTARD, _key), 'book': (TEAL, _book), 'cake': (PINK, _cake), 'hammer': (ORANGE, _hammer),
         'watch': (NAVY, _watch), 'glasses': (CREAM, _glasses), 'shirt': (BLUE, _shirt), 'vinyl': (YELLOW, _vinyl), 'jar': (CREAM, _jar),
         'cheese': (GREEN, _cheese), 'pide': (WINE, _pide), 'soup': (TEAL, _soup), 'skewer': (BLACK, _skewer), 'house': (SKY, _house),
         'teapot': (MINT, _teapot), 'camera': (YELLOW, _camera), 'bicycle': (MINT, _bicycle), 'gift': (SKY, _gift), 'nuts': (BOTTLE, _nuts),
         'bag': (CREAM, _bag), 'lamp': (WINE, _lamp), 'pot': (CREAM, _pot), 'toy': (CREAM, _toy)}


def icon(name):
    p = Pen(ICONS[name][0])
    ICONS[name][1](p)
    return p.im.resize(ICON, Image.LANCZOS)


# ---------------------------------------------------------------- the new half
def sheet():
    """(image, {key: (x, y, w, h) px}): keys are the texts, 'icon:<name>' and '2:<second board>'."""
    im, at = Image.new('RGB', (SIZE, SIZE), rgb(WOOD)), {}
    for i, name in enumerate(ICONS):
        x, y = i % 8 * ICON[0], i // 8 * ICON[1]
        im.paste(icon(name), (x, y))
        at['icon:' + name] = (x, y, *ICON)
    y0 = -(-len(ICONS) // 8) * ICON[1]
    boards = [(k, board(k, *v[3:], ROW)) for k, v in NEW.items()]
    small = [('2:' + k, board(k, *v, 'rock', 0, SMALL_ROW)) for k, v in SECOND.items()]
    rows = []  # [height, used, y]
    for key, b in sorted(boards + small, key=lambda t: (-t[1].height, -t[1].width, t[0])):
        row = next((r for r in rows if r[0] == b.height and r[1] + b.width <= SIZE), None)
        if row is None:
            row = [b.height, 0, y0]
            rows.append(row)
            y0 += b.height
        assert y0 <= SIZE, f'sign sheet full at {key}'
        im.paste(b, (row[1], row[2]))
        at[key] = (row[1], row[2], b.width, b.height)
        row[1] += b.width
    return im, at
