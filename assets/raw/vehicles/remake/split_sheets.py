# Splits a 2x2 Flow concept sheet (front | left / back | front 3/4) into square, padded PNGs for Tripo multiview.
#   python split_sheets.py <sheet.jpg> <out_dir> <id>
import sys, os
import numpy as np
from PIL import Image, ImageOps

src, out, vid = sys.argv[1:4]
THR = float(sys.argv[4]) if len(sys.argv) > 4 else 18
im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
H, W = im.shape[:2]
cells = {"front": (0, 0), "left": (0, 1), "back": (1, 0), "q34": (1, 1)}
os.makedirs(out, exist_ok=True)
for name, (r, c) in cells.items():
    m = 14  # keep clear of the grid lines
    cell = im[r * H // 2 + m:(r + 1) * H // 2 - m, c * W // 2 + m:(c + 1) * W // 2 - m]
    border = np.concatenate([cell[:6].reshape(-1, 3), cell[-6:].reshape(-1, 3), cell[:, :6].reshape(-1, 3), cell[:, -6:].reshape(-1, 3)])
    bg = np.median(border, 0)
    # per-row background: some sheets have a soft horizontal gradient band
    rowbg = np.median(np.concatenate([cell[:, :8], cell[:, -8:]], 1), 1)[:, None, :]
    fg = np.abs(cell - rowbg).max(2) > THR
    # drop speckle: need a few fg pixels per row/col
    rows = np.nonzero(fg.sum(1) > 3)[0]
    cols = np.nonzero(fg.sum(0) > 3)[0]
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    crop = cell[y0:y1, x0:x1]
    side = int(max(crop.shape[:2]) * 1.12)
    sq = np.empty((side, side, 3), np.float32)
    sq[:] = bg
    oy, ox = (side - crop.shape[0]) // 2, (side - crop.shape[1]) // 2
    sq[oy:oy + crop.shape[0], ox:ox + crop.shape[1]] = crop
    img = Image.fromarray(np.clip(sq, 0, 255).astype(np.uint8))
    img.save(os.path.join(out, f"{vid}_{name}.png"))
    if name == "left":
        ImageOps.mirror(img).save(os.path.join(out, f"{vid}_right.png"))
    print(vid, name, img.size, "bg", bg.round())
