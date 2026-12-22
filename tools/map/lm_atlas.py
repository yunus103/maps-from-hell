"""Packs the signature-landmark atlas from the builders' slot images (system Python + Pillow):
    python tools/map/lm_atlas.py [out.webp]   (another file for a try-out, see lm_shots.mjs --atlas)
reads assets/raw/map/landmarks/<group>/atlas/slot<N>.png (512 x 512 RGBA, the slots tools/map/lm_lib.py SLOTS gives
each group) and writes public/map/lm_atlas.webp (2048 x 2048, lossless alpha), slot 0 left empty: the Beşiktaş crest
comes from public/map/lm_crest.png at runtime (src/world/landmarkAtlas.ts), copied here from
assets/raw/map/landmarks/stadium/atlas/crest.png when that exists. To swap the crest, replace public/map/lm_crest.png.
"""
import ast
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
LM = ROOT / 'assets/raw/map/landmarks'
src = (Path(__file__).parent / 'lm_lib.py').read_text(encoding='utf-8')
SLOTS = next(ast.literal_eval(n.value) for n in ast.parse(src).body
             if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'SLOTS')
ATLAS, SLOT, CREST = 2048, 512, 0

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
print('lm_atlas', dest.stat().st_size, 'bytes, slots', used, '| crest', crest.exists())
