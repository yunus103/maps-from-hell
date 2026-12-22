"""Packs the signature-landmark atlas from the builders' slot images (system Python + Pillow):
    python tools/map/lm_atlas.py [out.webp]   (another file for a try-out, see lm_shots.mjs --atlas)
reads assets/raw/map/landmarks/<group>/atlas/slot<N>.png (512 x 512 RGBA, the slots tools/map/lm_lib.py SLOTS gives
each group) and writes public/map/lm_atlas.webp (2048 x 2048, lossless alpha), slot 0 left empty: the Beşiktaş crest
comes from public/map/lm_crest.png at runtime (src/world/landmarkAtlas.ts), copied here from
assets/raw/map/landmarks/stadium/atlas/crest.png when that exists. To swap the crest, replace public/map/lm_crest.png.
Without an argument it also writes public/map/lm_glow.png from GLOW: how bright each part of the atlas shines at night.
"""
import ast
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
LM = ROOT / 'assets/raw/map/landmarks'
src = (Path(__file__).parent / 'lm_lib.py').read_text(encoding='utf-8')
SLOTS = next(ast.literal_eval(n.value) for n in ast.parse(src).body
             if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'SLOTS')
ATLAS, SLOT, CREST = 2048, 512, 0
GLOW_SIZE = 512
# slot: [(x, y, w, h, level)] in slot pixels, later ones on top. Whatever is not listed stays dark: stone, carvings,
# railings, enamel plates. Lit: 1 signs, shop windows and logos, about .8 clock dials, about .5 flags and banners.
GLOW = {
    0: [(0, 0, 512, 512, 1)],
    1: [(0, 0, 512, 422, 1), (0, 108, 244, 166, .5), (384, 108, 128, 126, .5)],
    2: [(0, 338, 512, 174, 1)],
    3: [(0, 132, 512, 296, 1), (0, 432, 512, 80, .5)],
    4: [(342, 0, 68, 146, 1), (410, 0, 102, 146, .4), (0, 148, 512, 364, 1), (82, 368, 44, 29, 0)],
    5: [(384, 0, 128, 86, .5), (0, 88, 512, 146, 1), (0, 238, 251, 191, .5), (254, 264, 258, 166, 1), (0, 430, 512, 82, 1),
        (246, 468, 266, 44, 0)],
    6: [(280, 254, 112, 76, .5), (84, 246, 192, 196, .8), (306, 148, 116, 108, .4)],
    7: [(252, 292, 102, 82, .5), (412, 336, 74, 50, .5), (446, 154, 58, 76, .3), (352, 270, 62, 76, .3)],
    8: [(238, 110, 124, 124, .8), (350, 248, 108, 74, .5), (194, 322, 258, 98, .2)],
    9: [(0, 0, 254, 170, 1), (258, 0, 254, 512, .6), (0, 336, 256, 154, 1)],
    10: [(0, 0, 512, 512, 1), (204, 114, 308, 208, .6), (0, 286, 204, 226, .6)],
    11: [(354, 90, 114, 78, .5), (138, 192, 160, 68, 1), (0, 324, 66, 46, 1), (230, 316, 114, 50, .5), (66, 368, 294, 40, .5),
         (0, 408, 294, 40, 1)],
    12: [(0, 0, 512, 512, 1), (384, 68, 80, 48, 0), (0, 256, 266, 196, .4), (0, 454, 74, 58, .4)],
    13: [(0, 0, 346, 114, 1), (0, 168, 512, 344, 1)],
    14: [(0, 0, 512, 512, .5)],
}

out = Image.new('RGBA', (ATLAS, ATLAS), (0, 0, 0, 0))
used = []
for group, slots in SLOTS.items():
    for s in slots:
        p = LM / group / 'atlas' / f'slot{s}.png'
        if s == CREST or not p.exists():
            continue
        im = Image.open(p).convert('RGBA')
        assert im.size == (SLOT, SLOT), (p, im.size)
        out.paste(im, ((s % 4) * SLOT, (s // 4) * SLOT))
        used.append(f'{group}:{s}')
dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'public/map/lm_atlas.webp'
out.save(dest, 'WEBP', lossless=True, quality=100, method=6)
crest = LM / 'stadium/atlas/crest.png'
if crest.exists() and len(sys.argv) == 1:
    im = Image.open(crest).convert('RGBA')
    assert im.size == (SLOT, SLOT), im.size
    shutil.copyfile(crest, ROOT / 'public/map/lm_crest.png')
if len(sys.argv) == 1:
    glow, k = Image.new('L', (GLOW_SIZE, GLOW_SIZE), 0), GLOW_SIZE / ATLAS
    draw = ImageDraw.Draw(glow)
    for s, areas in GLOW.items():
        for x, y, w, h, level in areas:
            x0, y0 = (s % 4) * SLOT + x, (s // 4) * SLOT + y
            draw.rectangle([round(x0 * k), round(y0 * k), round((x0 + w) * k) - 1, round((y0 + h) * k) - 1], fill=round(level * 255))
    glow.save(ROOT / 'public/map/lm_glow.png', optimize=True)
print('lm_atlas', dest.stat().st_size, 'bytes, slots', used, '| crest', crest.exists())
