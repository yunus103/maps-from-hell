# Tiny top-down raster canvas for the Beşiktaş reference / review PNGs: polygon fill, thick lines, discs and a 5x7
# bitmap label font (ASCII-folded Turkish). numpy + OpenImageIO only, both bundled with Blender, so run it with
# Blender's own python: "<blender>/5.2/python/bin/python.exe" -I <script>.
import math

import numpy as np

FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110", "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 10001 11001 10101 10011 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 10101 01010", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111", "3": "11111 00010 00100 00010 00001 10001 01110",
    "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100",
    " ": "00000 00000 00000 00000 00000 00000 00000", ".": "00000 00000 00000 00000 00000 01100 01100",
    "-": "00000 00000 00000 11111 00000 00000 00000", "/": "00000 00001 00010 00100 01000 10000 00000",
    ":": "00000 01100 01100 00000 01100 01100 00000", "(": "00010 00100 01000 01000 01000 00100 00010",
    ")": "01000 00100 00010 00010 00010 00100 01000", "+": "00000 00100 00100 11111 00100 00100 00000",
    ",": "00000 00000 00000 00000 01100 00100 01000", "%": "11000 11001 00010 00100 01000 10011 00011",
    "=": "00000 00000 11111 00000 11111 00000 00000", "?": "01110 10001 00001 00010 00100 00000 00100",
}
FOLD = str.maketrans("şŞıİçÇğĞöÖüÜâÂ–", "sSiIcCgGoOuUaA-")


class Canvas:
    """World rectangle (x0, y0)-(x1, y1) in metres (Y north) mapped to a w-pixel-wide image."""

    def __init__(self, x0, y0, x1, y1, w, bg=(0.96, 0.95, 0.92)):
        self.x0, self.y1 = x0, y1
        self.s = w / (x1 - x0)
        self.w, self.h = w, int(round((y1 - y0) * self.s))
        self.img = np.empty((self.h, self.w, 3), np.float32)
        self.img[:] = bg

    def px(self, p):
        return ((p[0] - self.x0) * self.s, (self.y1 - p[1]) * self.s)

    def _mask_poly(self, pts):
        # pts in pixel space; even-odd fill over the bounding box.
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bx0, bx1 = max(int(math.floor(min(xs))), 0), min(int(math.ceil(max(xs))) + 1, self.w)
        by0, by1 = max(int(math.floor(min(ys))), 0), min(int(math.ceil(max(ys))) + 1, self.h)
        if bx0 >= bx1 or by0 >= by1:
            return None
        X, Y = np.meshgrid(np.arange(bx0, bx1) + 0.5, np.arange(by0, by1) + 0.5)
        inside = np.zeros(X.shape, bool)
        n = len(pts)
        for i in range(n):
            (xa, ya), (xb, yb) = pts[i], pts[(i + 1) % n]
            if ya == yb:
                continue
            cond = (ya > Y) != (yb > Y)
            xi = xa + (Y - ya) * (xb - xa) / (yb - ya)
            inside ^= cond & (X < xi)
        return (by0, by1, bx0, bx1), inside

    def _blend(self, m, color, alpha):
        if m is None:
            return
        (y0, y1, x0, x1), mask = m
        reg = self.img[y0:y1, x0:x1]
        reg[mask] = reg[mask] * (1 - alpha) + np.asarray(color, np.float32) * alpha

    def poly(self, pts, color, alpha=1.0):
        if len(pts) >= 3:
            self._blend(self._mask_poly([self.px(p) for p in pts]), color, alpha)

    def line(self, pts, width_m, color, alpha=1.0, min_px=1.0):
        hw = max(width_m * self.s, min_px) / 2
        P = [self.px(p) for p in pts]
        for (xa, ya), (xb, yb) in zip(P, P[1:]):
            dx, dy = xb - xa, yb - ya
            d = math.hypot(dx, dy)
            if d < 1e-6:
                continue
            nx, ny = -dy / d * hw, dx / d * hw
            self._blend(self._mask_poly([(xa + nx, ya + ny), (xb + nx, yb + ny), (xb - nx, yb - ny), (xa - nx, ya - ny)]),
                        color, alpha)
        if hw > 1.5:
            for q in P[1:-1]:
                self._disc_px(q, hw, color, alpha)

    def _disc_px(self, c, r, color, alpha):
        k = max(8, int(r))
        self._blend(self._mask_poly([(c[0] + r * math.cos(2 * math.pi * i / k), c[1] + r * math.sin(2 * math.pi * i / k))
                                     for i in range(k)]), color, alpha)

    def disc(self, p, r_px, color, alpha=1.0):
        self._disc_px(self.px(p), r_px, color, alpha)

    def text(self, p, s, color=(0.1, 0.1, 0.1), scale=2, halo=(1, 1, 1), center=False, px_offset=(0, 0)):
        s = s.translate(FOLD).upper()
        cx, cy = self.px(p) if p is not None else (0, 0)
        cx, cy = cx + px_offset[0], cy + px_offset[1]
        if center:
            cx -= len(s) * 6 * scale / 2
            cy -= 7 * scale / 2
        cells = []
        for k, ch in enumerate(s):
            rows = FONT.get(ch, FONT["?"]).split()
            for r, row in enumerate(rows):
                for c, bit in enumerate(row):
                    if bit == "1":
                        cells.append((int(cx + (k * 6 + c) * scale), int(cy + r * scale)))
        for col, grow in ((halo, 1), (color, 0)):
            if col is None:
                continue
            for x, y in cells:
                y0, y1 = max(y - grow, 0), min(y + scale + grow, self.h)
                x0, x1 = max(x - grow, 0), min(x + scale + grow, self.w)
                if y0 < y1 and x0 < x1:
                    self.img[y0:y1, x0:x1] = col

    def scale_bar(self, metres, color=(0.1, 0.1, 0.1)):
        x0, y = 30, self.h - 30
        L = metres * self.s
        self.img[y - 3:y + 3, x0:int(x0 + L)] = color
        for x in (x0, int(x0 + L / 2), int(x0 + L) - 2):
            self.img[y - 10:y + 3, x:x + 2] = color
        self.text(None, f"{metres} M", color, 2, px_offset=(x0, y - 30))

    def grid(self, step, color=(0.75, 0.75, 0.75), label=True):
        x = math.ceil(self.x0 / step) * step
        while (x - self.x0) * self.s < self.w:
            u = int((x - self.x0) * self.s)
            self.img[:, u:u + 1] = color
            if label:
                self.text(None, str(int(x)), (0.4, 0.4, 0.4), 1, None, px_offset=(u + 2, 2))
            x += step
        y = math.floor(self.y1 / step) * step
        while (self.y1 - y) * self.s < self.h:
            v = int((self.y1 - y) * self.s)
            self.img[v:v + 1, :] = color
            if label:
                self.text(None, str(int(y)), (0.4, 0.4, 0.4), 1, None, px_offset=(2, v + 2))
            y -= step

    def save(self, path):
        import OpenImageIO as oiio
        spec = oiio.ImageSpec(self.w, self.h, 3, oiio.UINT8)
        out = oiio.ImageOutput.create(path)
        out.open(path, spec)
        out.write_image((np.clip(self.img, 0, 1) * 255 + 0.5).astype(np.uint8))
        out.close()
