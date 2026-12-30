# Puts what YOLDAS wears (kasket.svg, kral.svg) on every one of her faces, moving pictures frame by frame, because she
# bobs up and down in them: public/ui/yoldas/<look>/<face>.webp. Needs Pillow and numpy. The .png beside each .svg is
# the same picture drawn 960 px wide by a browser (raster.mjs).
# python tools/yoldas_looks/bake.py
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).parent
FACES = HERE.parents[1] / 'public/ui/yoldas'
SIZE = 160
SHRINK = 0.86  # makes room for the hat above the pin

# The middle and radius of the cream disc inside the orange pin, in shares of the picture. The radius is told by the pin's
# width: open mouths and thumbs do not bother that one.
def face(im):
    a = np.asarray(im).astype(int)
    h, w = a.shape[:2]
    r, g, b, alpha = (a[..., i] for i in range(4))
    ys, xs = np.nonzero((alpha > 200) & (r > 190) & (b < 70) & (g > 70) & (g < 150))
    left, right, top = np.percentile(xs, .3) / w, np.percentile(xs, 99.7) / w, ys.min() / h
    wide = right - left
    return (left + right) / 2, top + wide * .475, wide * .318

# Orange dashes and a siren around the pin mislead face(): these two are told by hand.
BY_HAND = {'panic': (.49, .435, .178), 'recalc': (.497, .47, .152)}

def dress(im, look, at):
    im = im.convert('RGBA')
    k = SIZE * SHRINK
    small = im.resize((round(k * 4), round(k * 4)), Image.LANCZOS)
    big = Image.new('RGBA', (SIZE * 4, SIZE * 4))
    x0, y0 = (SIZE * 4 - small.width) // 2, SIZE * 4 - small.height
    big.alpha_composite(small, (x0, y0))
    cx, cy, r = at
    side = round(4.8 * r * k * 4)
    hat = look.resize((side, side), Image.LANCZOS)
    x, y = round(x0 + cx * k * 4 - side / 2), round(y0 + cy * k * 4 - side / 2)
    layer = Image.new('RGBA', big.size)
    layer.paste(hat, (x, y))
    big.alpha_composite(layer)
    return big.resize((SIZE, SIZE), Image.LANCZOS)

for name in ('kasket', 'kral'):
    look = Image.open(HERE / f'{name}.png').convert('RGBA')  # 4.8 face radii across
    out = FACES / name
    out.mkdir(exist_ok=True)
    total = 0
    for f in sorted(FACES.glob('*.*')):
        im = Image.open(f)
        frames, times = [], []
        for i in range(getattr(im, 'n_frames', 1)):
            im.seek(i)
            frame = im.convert('RGBA')
            frames.append(dress(frame, look, BY_HAND.get(f.stem) or face(frame)))
            times.append(im.info.get('duration', 0))
        to = out / (f.stem + '.webp')
        more = dict(save_all=True, append_images=frames[1:], duration=times, loop=0) if len(frames) > 1 else {}
        frames[0].save(to, 'WEBP', quality=82, method=4, **more)
        total += to.stat().st_size
    print(name, len(list(out.iterdir())), 'pictures', total // 1024, 'kB')
