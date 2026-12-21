# Atlas slot 13 (Galataport): the official GALATAPORT İSTANBUL logo in its navy and white versions (galataport.com
# logo page). Run with system Python (Pillow):  python -I make_atlas_galataport.py
# Rects are (x, y, w, h) from the slot's top-left and are mirrored in build_galataport.py (RECT).
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
LOGOS = os.path.join(HERE, "refs", "galataport", "logos")
OUT = os.path.join(HERE, "atlas", "slot13.png")
SRC = os.path.join(HERE, "atlas", "src")
RECT = {"navy": (4, 4, 504, 252), "white": (4, 264, 504, 244)}


def crop_alpha(im, pad=0):
    a = np.array(im)[..., 3]
    ys, xs = np.nonzero(a > 8)
    return im.crop((max(0, xs.min() - pad), max(0, ys.min() - pad), min(im.width, xs.max() + 1 + pad),
                    min(im.height, ys.max() + 1 + pad)))


def fit(im, w, h):
    """Scale into w x h keeping the aspect (centred, transparent); the alpha is hardened a little so the thin
    strokes of the wordmark survive the 0.5 alpha test."""
    k = min(w / im.width, h / im.height)
    sm = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    a = np.array(sm).astype(np.float32)
    a[..., 3] = np.clip((a[..., 3] - 40) * 1.8, 0, 255)
    sm = Image.fromarray(a.astype(np.uint8), "RGBA")
    c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    c.alpha_composite(sm, ((w - sm.width) // 2, (h - sm.height) // 2))
    return c


os.makedirs(SRC, exist_ok=True)
slot = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
for key, name in (("navy", "galataport_logo_navy_orig.png"), ("white", "galataport_logo_white_orig.png")):
    im = crop_alpha(Image.open(os.path.join(LOGOS, name)).convert("RGBA"))
    im.save(os.path.join(SRC, f"galataport_logo_{key}.png"))
    x, y, w, h = RECT[key]
    slot.alpha_composite(fit(im, w, h), (x, y))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
slot.save(OUT)
print("slot13 ->", OUT, {k: v for k, v in RECT.items()})
