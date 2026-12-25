"""Packs the city's atlases for the GPUs of phones (ASTC): a quarter of the memory or less, at the same resolution.

    python tools/map/pack_astc.py <path to astcenc> [part of a name ...]

or with the encoder's path in ASTCENC (https://github.com/ARM-software/astc-encoder, 5.x). Rerun it whenever one of the
images in PACK changes, lm_crest.png included: phones only see the packed copy, everything else the image itself.

Next to each image goes <name>.astc: the encoder's 16 byte header (block size, then width, height and layers of the
image), then the blocks of every mip level, largest first, layer by layer (src/bootAssets.ts reads it).
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

MAP = Path(__file__).resolve().parents[2] / 'public' / 'map'
# Block sizes: 4x4 is the best there is. The larger ones had no visible loss at 1:1 (PSNR 40+), and save download.
PACK = {
    'pilot/atlas.webp': '4x4',
    'lm_atlas.webp': '4x4',  # logos and lettering with hard, cut-out edges
    'kit3_shop.webp': '5x5',
    'pilot/atlas_glow.webp': '5x5',
    'kit3_shop_glow.webp': '5x5',
    'ground_layers.webp': '6x6',
    'pilot/cobble.webp': '6x6',
    'pilot/paving.webp': '6x6',
    **{f'besiktas/murals/{p.name}': '5x5' for p in sorted((MAP / 'besiktas/murals').glob('*.webp'))},
}
CREST_SLOTS = 4  # lm_crest.png covers the first of the landmark atlas's 4 x 4 slots (src/world/landmarkAtlas.ts)
GROUND_LAYERS = 4  # stacked in one image; phones get them at half size (src/world/groundLook.ts)


def pictures(name):
    """The layers of an image as the game shows it."""
    im = Image.open(MAP / name)
    if name == 'lm_atlas.webp':
        slot = im.width // CREST_SLOTS
        im.paste(Image.open(MAP / 'lm_crest.png').convert('RGBA').resize((slot, slot), Image.LANCZOS), (0, 0))
        # A 2D canvas, which puts the two together elsewhere, keeps no colour where nothing is opaque.
        px = np.array(im)
        px[px[..., 3] == 0] = 0
        return [Image.fromarray(px)]
    if name == 'ground_layers.webp':
        s = im.width
        return [im.crop((0, i * s, s, (i + 1) * s)).resize((s // 2, s // 2), Image.BOX) for i in range(GROUND_LAYERS)]
    return [im]


def mips(im):
    """Halved down to 1 x 1, averaged in linear light like the GPU does for an sRGB texture."""
    yield im
    v = np.asarray(im).astype(np.float32) / 255
    v[..., :3] = np.where(v[..., :3] <= 0.04045, v[..., :3] / 12.92, ((v[..., :3] + 0.055) / 1.055) ** 2.4)
    size = im.size
    while size != (1, 1):
        size = tuple(max(s // 2, 1) for s in size)
        v = np.dstack([np.asarray(Image.fromarray(c).resize(size, Image.BOX)) for c in np.moveaxis(v, -1, 0)])
        out = v.copy()
        out[..., :3] = np.where(v[..., :3] <= 0.0031308, v[..., :3] * 12.92, 1.055 * np.maximum(v[..., :3], 0) ** (1 / 2.4) - 0.055)
        yield Image.fromarray((out * 255 + 0.5).clip(0, 255).astype(np.uint8))


def encode(encoder, im, block, tmp):
    png, astc = Path(tmp) / 'level.png', Path(tmp) / 'level.astc'
    im.save(png, compress_level=1)
    subprocess.run([encoder, '-cs', png, astc, block, '-thorough', '-silent'], check=True)
    data = astc.read_bytes()
    return data[:16], data[16:]


def main():
    args = sys.argv[1:]
    encoder = os.environ.get('ASTCENC') or (args.pop(0) if args else None)
    if not encoder:
        sys.exit(__doc__)
    for name, block in PACK.items():
        if args and not any(a in name for a in args):
            continue
        layers = [list(mips(im)) for im in pictures(name)]
        out = b''
        with tempfile.TemporaryDirectory() as tmp:
            for level in zip(*layers):
                for im in level:
                    head, blocks = encode(encoder, im, block, tmp)
                    out = out or head[:13] + len(layers).to_bytes(3, 'little')
                    out += blocks
        to = (MAP / name).with_suffix('.astc')
        to.write_bytes(out)
        print(f'{to.relative_to(MAP)}: {block}, {len(layers[0])} levels, {len(out) / 1e6:.2f} MB')


main()
