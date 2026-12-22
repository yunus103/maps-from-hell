# Atlas slot 12 (Kabataş): the real İBB and Şehir Hatları logos, the funnel crest of the vapur, the ÇIKIŞ sign and
# the vapur's name board. Run with system Python (Pillow):  python -I make_atlas_kabatas.py
# Sources: refs/kabatas_iskele/logos/*_orig.png (see SOURCES.txt). Rects are (x, y, w, h) from the slot's top-left
# and are mirrored in build_kabatas.py (RECT).
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
LOGOS = os.path.join(HERE, "refs", "kabatas_iskele", "logos")
OUT = os.path.join(HERE, "atlas", "slot12.png")
SRC = os.path.join(HERE, "atlas", "src")
FONT = "C:/Windows/Fonts/arialbd.ttf"
BLUE = (31, 63, 208)
RECT = {"ibb": (4, 4, 248, 248), "anchor": (260, 4, 120, 120), "cikis": (388, 4, 120, 60),
        "name": (260, 132, 248, 56), "sehir_blue": (4, 260, 504, 194), "sehir_col": (4, 458, 134, 50),
        "white": (388, 72, 16, 16), "ring": (416, 72, 40, 40)}


def crop_alpha(im, pad=0):
    a = np.array(im)[..., 3]
    ys, xs = np.nonzero(a > 8)
    return im.crop((max(0, xs.min() - pad), max(0, ys.min() - pad), min(im.width, xs.max() + 1 + pad),
                    min(im.height, ys.max() + 1 + pad)))


def fit(im, w, h):
    """Scale into w x h keeping the aspect, centred on a transparent canvas; alpha hardened so the 0.5 alpha test
    keeps thin strokes."""
    k = min(w / im.width, h / im.height)
    sm = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    a = np.array(sm).astype(np.float32)
    a[..., 3] = np.clip((a[..., 3] - 60) * 1.6, 0, 255)
    sm = Image.fromarray(a.astype(np.uint8), "RGBA")
    c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    c.alpha_composite(sm, ((w - sm.width) // 2, (h - sm.height) // 2))
    return c


def put(slot, key, im):
    x, y, w, h = RECT[key]
    slot.alpha_composite(fit(im, w, h), (x, y))


os.makedirs(SRC, exist_ok=True)
slot = Image.new("RGBA", (512, 512), (0, 0, 0, 0))

ibb = crop_alpha(Image.open(os.path.join(LOGOS, "ibb_emblem_orig.png")).convert("RGBA"))
ibb.save(os.path.join(SRC, "ibb_logo.png"))
put(slot, "ibb", ibb)

sh = Image.open(os.path.join(LOGOS, "sehir_hatlari_logo_orig.png")).convert("RGBA")
sh = crop_alpha(sh)
sh.save(os.path.join(SRC, "sehir_hatlari_logo.png"))
put(slot, "sehir_col", sh)
# the monochrome blue variant the transfer centre's facade carries (ref 02): every inked pixel blue, the white
# funnel body stays white
a = np.array(sh).astype(np.float32)
lum = a[..., :3].mean(axis=2)
sat = a[..., :3].max(axis=2) - a[..., :3].min(axis=2)
white = (lum > 225) & (sat < 30)
blue = a.copy()
blue[..., :3] = np.where(white[..., None], 255.0, np.array(BLUE, dtype=np.float32))
# "1851" stays readable: dark ink in the funnel's bottom band turns white (white on blue, as on the facade)
hh, ww = lum.shape
yy, xx = np.mgrid[0:hh, 0:ww]
year = (lum < 110) & (yy > hh * 0.78) & (xx < ww * 0.5)
blue[..., :3] = np.where(year[..., None], 255.0, blue[..., :3])
blue_im = Image.fromarray(blue.astype(np.uint8), "RGBA")
blue_im.save(os.path.join(SRC, "sehir_hatlari_logo_blue.png"))
put(slot, "sehir_blue", blue_im)
# funnel crest: the red anchors, crescent and star inside the funnel shape
red = (a[..., 0] > 150) & (a[..., 1] < 110) & (a[..., 2] < 120) & (a[..., 3] > 100)
ys, xs = np.nonzero(red)
crest = sh.crop((xs.min() - 4, ys.min() - 4, xs.max() + 5, ys.max() + 5))
ca = np.array(crest)
rr = (ca[..., 0] > 150) & (ca[..., 1] < 110) & (ca[..., 2] < 120)
ca[..., 3] = np.where(rr, 255, 0).astype(np.uint8)
crest = Image.fromarray(ca, "RGBA")
crest.save(os.path.join(SRC, "sehir_hatlari_crest.png"))
put(slot, "anchor", crest)

# ÇIKIŞ / Exit wayfinding sign (ref 02, yellow panel, black arrow and text)
x, y, w, h = RECT["cikis"]
d = ImageDraw.Draw(slot)
d.rectangle([x, y, x + w - 1, y + h - 1], fill=(250, 200, 20, 255))
d.rectangle([x + 4, y + 4, x + 44, y + h - 5], fill=(20, 20, 24, 255))
d.polygon([(x + 10, y + 30), (x + 24, y + 16), (x + 24, y + 25), (x + 38, y + 25), (x + 38, y + 35), (x + 24, y + 35),
           (x + 24, y + 44)], fill=(250, 200, 20, 255))
d.text((x + 50, y + 8), "ÇIKIŞ", font=ImageFont.truetype(FONT, 22), fill=(20, 20, 24, 255))
d.text((x + 52, y + 34), "Exit", font=ImageFont.truetype(FONT, 17), fill=(20, 20, 24, 255))
# vapur name lettering (dark on transparent): the photographed ship of ref 06
x, y, w, h = RECT["name"]
f = ImageFont.truetype(FONT, 34)
tw = d.textlength("ŞH-BEYKOZ", font=f)
d.text((x + (w - tw) / 2, y + 8), "ŞH-BEYKOZ", font=f, fill=(24, 30, 48, 255))
# plain white cell (lit panels)
x, y, w, h = RECT["white"]
d.rectangle([x, y, x + w - 1, y + h - 1], fill=(255, 255, 255, 255))

# life ring: orange with white bands (vapur.py)
x, y, w, h = RECT["ring"]
big = Image.new("RGBA", (w * 6, h * 6), (0, 0, 0, 0))
bd = ImageDraw.Draw(big)
W = w * 6
for q in range(4):
    bd.pieslice((4, 4, W - 5, W - 5), 90 * q + 12, 90 * q + 78, fill=(232, 78, 30, 255))
    bd.pieslice((4, 4, W - 5, W - 5), 90 * q - 12, 90 * q + 12, fill=(250, 248, 242, 255))
bd.ellipse((W * 0.24, W * 0.24, W * 0.76, W * 0.76), fill=(0, 0, 0, 0))
slot.alpha_composite(big.resize((w, h), Image.LANCZOS), (x, y))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
slot.save(OUT)
print("slot12 ->", OUT)
