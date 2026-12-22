"""Contact sheet of captured views: python tools/map/kit3/sheet.py <dir> <suffix[,suffix2]> <out.jpg> [names]"""
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

folder, suffixes, out = Path(sys.argv[1]), sys.argv[2].split(','), sys.argv[3]
names = sys.argv[4].split(',') if len(sys.argv) > 4 else [v['name'] for v in json.loads((Path(__file__).parent / 'views.json').read_text())]
cells = [(n, s) for n in names for s in suffixes if (folder / f'{n}_{s}.jpg').exists()]
cols = 2 if len(suffixes) == 2 else 3
W, H = 688, 384
sheet = Image.new('RGB', (cols * W, -(-len(cells) // cols) * H))
for i, (n, s) in enumerate(cells):
    im = Image.open(folder / f'{n}_{s}.jpg').resize((W, H))
    ImageDraw.Draw(im).text((8, 6), f'{n} {s}', fill='white', stroke_width=2, stroke_fill='black')
    sheet.paste(im, (i % cols * W, i // cols * H))
sheet.save(out, quality=85)
