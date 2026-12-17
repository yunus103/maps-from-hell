# Shared helpers for the modular street kit: geometry builder, palette/sign atlases, materials.
# Blender coords (Z up, metres). Every module is a single mesh with two material slots:
#   0 M_kit   -> textures/kit_palette.png (RGBA: gradient cells, ground tiles, alpha leaf cards, shop interior cards)
#                + kit_palette_emit.png (glow mask). Alpha is only < 1 inside the leaf cards: use alphaTest 0.5.
#   1 M_signs -> textures/kit_signs.png (icon boards + word boards; the same image drives emission)
#   2 M_shadow -> kit_palette.png "blob" card, alpha-blended contact shadows
#   3 M_kit2  -> textures/kit2.png (RGBA 2048 x 1024: sanayi/çarşı words + icons, corrugated metal and shutter
#                tiles, garage interior, graffiti/posters, chain-link, LOD facade tiles, hanging goods) + kit2_emit.png
# plus a per-corner colour attribute "Col" (grime, contact darkening, warm-top/cool-bottom tint) multiplied into
# base colour. M_kit also multiplies a per-instance value/hue jitter (three.js: instanceColor) in the review renders.
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector

# ---------------------------------------------------------------- palette atlas layout (1024 x 1024)
AW, AH = 1024, 2048        # rows 0..1023: original layout; rows 1024..2047: 4 m asphalt tiles
CW, CH = 32, 128            # gradient cells: 16 x 4 in the bottom-left 512 x 512
ZG0, ZG1 = -1.0, 17.0       # building walls sample their cell by absolute height, so stacked modules blend

# name, sRGB hex, gradient kind (wall = strong, soft, flat, glass, louver = soft + painted shutter slats)
SWATCHES = [
    ("coral", 0xe67b5e, "wall"), ("mustard", 0xe4b35e, "wall"), ("turquoise", 0x56b4af, "wall"),
    ("mint", 0x91c9ad, "wall"), ("pink", 0xe7a59b, "wall"), ("cream", 0xf3dcae, "wall"),
    ("lilac", 0xc3afba, "wall"), ("sky", 0x8eb9c8, "wall"), ("orange", 0xeb975e, "wall"),
    ("trim", 0xfaeed2, "soft"), ("white", 0xfbf7ee, "soft"),
    ("wood_dark", 0x5a3220, "soft"), ("wood_mid", 0x8c522c, "soft"), ("wood_light", 0xc8894c, "soft"),
    ("roof", 0xd0603a, "soft"), ("roof_dark", 0x93442c, "soft"),
    ("metal", 0x33363c, "flat"), ("metal_light", 0xe2e2dc, "soft"), ("steel", 0x939ba3, "soft"),
    ("glass", 0x547888, "glass"), ("glassLit", 0x547888, "glass"), ("shopGlass", 0x507784, "glass"),
    ("stone", 0xc8b298, "wall"), ("stone_light", 0xddd3c2, "soft"), ("concrete", 0xc2bcb0, "soft"),
    ("red", 0xdc3c30, "soft"), ("green", 0x2fa458, "soft"), ("blue", 0x2f6cc4, "soft"),
    ("yellow", 0xf8c628, "soft"), ("awn_white", 0xfaf4e6, "soft"),
    ("green_dark", 0x266c46, "soft"), ("teal_dark", 0x1a706c, "soft"), ("oxblood", 0x8e2a26, "soft"),
    ("plant", 0x83ae51, "soft"), ("plant_dark", 0x497e49, "soft"),
    ("flower_red", 0xe8403a, "soft"), ("flower_pink", 0xf47aaa, "soft"), ("flower_yel", 0xf8d440, "soft"),
    ("pot", 0xc8643a, "soft"), ("lamp", 0xfff1c9, "flat"), ("screen", 0x3b5070, "flat"),
    ("cat", 0xea9448, "soft"), ("fur_white", 0xf4efe4, "soft"), ("simit", 0xb8682a, "soft"),
    ("bread", 0xdca050, "soft"), ("black", 0x2a2a30, "flat"), ("wire", 0x24242a, "flat"),
    ("sea", 0x2a9ed4, "glass"), ("hill", 0xc9b49a, "soft"), ("fabric_blue", 0x6aa0e0, "soft"),
    ("fabric_purple", 0x9c6ac8, "soft"), ("skin_dark", 0x7a5040, "soft"),
    ("shutter_green", 0x2f7a4c, "louver"), ("shutter_wood", 0x8a5230, "louver"),
    ("glassLit2", 0x547888, "glass"), ("glassLit3", 0x547888, "glass"), ("shutter_blue", 0x3a6aa8, "louver"),
    ("roof_pale", 0xe48a58, "soft"), ("rust", 0xa4552e, "soft"), ("khaki", 0xcabb94, "wall"),
]
SW = {n: (i, h, k) for i, (n, h, k) in enumerate(SWATCHES)}
assert len(SWATCHES) <= 60   # cells 60..63 hold the shadow blob
# Emissive mask (sRGB) per swatch: three warm interior tints so lit windows do not read as one flat beige.
GLOW = {"glassLit": 0xffb257, "glassLit2": 0xff9c6a, "glassLit3": 0xffd890, "shopGlass": 0xffcb88,
        "lamp": 0xfff0c8, "screen": 0x9fd4ff}
# Ground tiles (seamless): x, y, size px, metres per tile.
TILES = {"cobble": (512, 0, 512, 4.0), "paver": (0, 512, 256, 2.0), "asphalt": (512, 512, 256, 2.0),
         "cobble_warm": (768, 512, 256, 2.0),
         "asphalt_4m": (0, 1024, 512, 4.0), "asphalt_sanayi": (512, 1024, 512, 4.0), "asphalt_clean": (0, 1536, 512, 4.0)}
# Cards (x, y, w, h px): alpha leaf clusters and shop interiors (painted "behind tinted glass").
CARDS = {"ivy": (512, 768, 128, 256), "bush": (640, 768, 128, 256), "tree": (768, 768, 256, 256),
         "int_shop": (256, 512, 256, 256), "int_cafe": (256, 768, 256, 256), "int_tech": (0, 768, 256, 256),
         "blob": (384, 384, 128, 128)}   # soft contact-shadow blob (alpha), drawn only by M_shadow


def srgb2lin(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hex3(h):
    return np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255], dtype=float) / 255.0


def smooth(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lowfreq(h, w, gh, gw, rng):
    g = rng.random((gh, gw))
    xi, yi = np.linspace(0, gw - 1, w), np.linspace(0, gh - 1, h)
    tmp = np.array([np.interp(xi, np.arange(gw), g[r]) for r in range(gh)])
    return np.array([np.interp(yi, np.arange(gh), tmp[:, c]) for c in range(w)]).T


def pnoise(n, sigma, rng, m=None):
    # Seamless smooth noise in [-1, 1] (periodic by construction: FFT low-pass).
    m = m or n
    w = rng.standard_normal((n, m))
    fy, fx = np.fft.fftfreq(n)[:, None], np.fft.fftfreq(m)[None, :]
    filt = np.exp(-(fx ** 2 + fy ** 2) * (sigma ** 2) * 20)
    o = np.real(np.fft.ifft2(np.fft.fft2(w) * filt))
    return o / (np.abs(o).max() + 1e-9)


def grad_cell(c, kind, rng):
    t = ((np.arange(CH) + 0.5) / CH)[:, None]
    s = ((np.arange(CW) + 0.5) / CW)[None, :]
    if kind == "glass":
        bot, top = c * 0.65, c * 0.45 + np.array([0.86, 0.94, 0.98]) * 0.55
        k = smooth(0.0, 1.0, t)[..., None] ** 1.4
        return np.clip(np.broadcast_to(bot * (1 - k) + top * k, (CH, CW, 3)), 0, 1)
    st = {"wall": 1.0, "soft": 0.5, "flat": 0.15, "louver": 0.5}[kind]
    # painterly wall gradient: darker and warmer at the base, sun-bleached and lighter toward the top
    bot = c * (1 - st * np.array([0.21, 0.26, 0.28]))
    top = c * (1 - st * 0.32) + np.array([1.0, 0.96, 0.88]) * st * 0.32
    k1, k2 = smooth(0.0, 0.5, t)[..., None], smooth(0.5, 1.0, t)[..., None]
    out = np.where(t[..., None] < 0.5, bot * (1 - k1) + c * k1, c * (1 - k2) + top * k2)
    out = np.broadcast_to(out, (CH, CW, 3)).copy()
    m = (lowfreq(CH, CW, 7, 3, rng) - 0.5) * 0.09 * (0.4 + st)
    out *= (1 + m)[..., None]
    drift = (s - 0.5) * 0.05 * st
    out[..., 0] -= drift[0] * 0.6
    out[..., 2] += drift[0] * 0.6
    if kind == "louver":
        y = np.arange(CH)[:, None]
        ph = (y % 11) / 11.0
        out *= (0.72 + 0.28 * smooth(0.0, 0.35, ph) * (1 - 0.25 * ph))[..., None]
    return np.clip(out, 0, 1)


def tile_cobble(rng, N=512, n=15, jit=0.24, cols=(0xdccab4, 0xd2c2bc, 0xe0cfb8, 0xcfbfbb, 0xd8c4a8, 0xe4d6c6, 0xcdbcae),
                mortar=0xa49088):
    # Rounded setts: jittered grid Voronoi, each pixel only tests the 3x3 neighbouring cells (seamless wrap).
    ij = np.stack(np.meshgrid(np.arange(n), np.arange(n), indexing="ij"), -1).astype(float)  # [i, j, (x, y)]
    off = rng.uniform(-jit, jit, (n, n, 2))
    pts = (ij + 0.5 + off) / n
    px = (np.arange(N) + 0.5) / N
    X, Y = np.meshgrid(px, px, indexing="xy")
    ci, cj = (X * n).astype(int), (Y * n).astype(int)
    ds, ids = [], []
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            ii, jj = (ci + di) % n, (cj + dj) % n
            p = pts[ii, jj]
            dx = (X - p[..., 0] + 0.5) % 1 - 0.5
            dy = (Y - p[..., 1] + 0.5) % 1 - 0.5
            ds.append(np.sqrt(dx * dx + dy * dy) * n)
            ids.append(ii * n + jj)
    ds, ids = np.stack(ds, -1), np.stack(ids, -1)
    order = np.argsort(ds, -1)
    f1 = np.take_along_axis(ds, order[..., :1], -1)[..., 0]
    f2 = np.take_along_axis(ds, order[..., 1:2], -1)[..., 0]
    idx = np.take_along_axis(ids, order[..., :1], -1)[..., 0]
    edge = f2 - f1
    stone = smooth(0.07, 0.2, edge) * (1 - smooth(0.5, 0.66, f1))   # round the corners off
    dome = 0.9 + 0.12 * (1 - smooth(0.0, 0.75, f1)) ** 0.8
    pal = np.array([hex3(c) for c in cols])
    sc = pal[rng.integers(0, len(cols), n * n)] * rng.uniform(0.95, 1.04, (n * n, 1))
    img = sc[idx] * dome[..., None]
    img *= (1 + 0.03 * pnoise(N, 50, rng))[..., None]
    mo = hex3(mortar) * (1 + 0.05 * pnoise(N, 30, rng))[..., None]
    return img * stone[..., None] + mo * (1 - stone[..., None])


def tile_paver(rng, N=256):
    img = np.zeros((N, N, 3))
    base = hex3(0xd6b4a0)
    y = np.arange(N)
    for r in range(8):
        off = 32 if r % 2 else 0
        for cidx in range(5):
            col = base * rng.uniform(0.88, 1.06) * np.array([1, rng.uniform(0.94, 1.04), rng.uniform(0.93, 1.05)])
            x0 = cidx * 64 - off
            xs = np.arange(x0, x0 + 64) % N
            img[r * 32:(r + 1) * 32][:, xs] = col
    m = np.zeros((N, N), bool)
    m[(y % 32) < 2, :] = True
    for r in range(8):
        off = 32 if r % 2 else 0
        for cidx in range(5):
            x = (cidx * 64 - off) % N
            m[r * 32:(r + 1) * 32, x:x + 2] = True
    img[m] = hex3(0xe2d4c4)
    img *= (1 + 0.06 * pnoise(N, 30, rng))[..., None]
    return img


def tile_asphalt(rng, N=256):
    img = np.broadcast_to(hex3(0x56504f), (N, N, 3)).copy()
    img *= (1 + 0.07 * pnoise(N, 25, rng) + 0.03 * pnoise(N, 6, rng))[..., None]
    img[rng.random((N, N)) < 0.03] *= 1.25
    return img


def tile_asphalt4(rng, kind, N=512):
    # Painterly 4 m asphalt (seamless): warm mid-grey, soft multi-scale grain, aggregate speckle, two lighter
    # worn wheel tracks along v, low-contrast sealed cracks and patch seams. kind: base / sanayi / clean.
    base = {"base": 0x847a74, "sanayi": 0x736960, "clean": 0x8a8178}[kind]
    img = np.broadcast_to(hex3(base), (N, N, 3)).copy()
    grain = 0.025 * pnoise(N, 40, rng) + 0.03 * pnoise(N, 12, rng) + 0.02 * pnoise(N, 3, rng)
    img *= (1 + grain)[..., None]
    img[..., 0] *= 1 + 0.02 * pnoise(N, 30, rng)          # faint warm/cool drift
    x = (np.arange(N) + 0.5) / N
    track = sum(np.exp(-((x - c) / 0.045) ** 2) for c in (0.3, 0.7)) * (0.6 + 0.4 * (pnoise(N, 20, rng) * 0.5 + 0.5))
    img *= (1 + {"base": 0.06, "sanayi": 0.04, "clean": 0.035}[kind] * track)[..., None]
    for p, k in ((0.05, 1.18), (0.04, 0.82), (0.008, 1.35)):        # aggregate speckle
        m = rng.random((N, N)) < p * (0.6 if kind == "clean" else 1.0)
        img[m] *= k
    def wrap_line(pts, w, k):
        # darken once along the polyline (mask max, so overlapping steps don't stack)
        m = np.zeros((N, N))
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            n = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
            for t in np.linspace(0, 1, n):
                cx, cy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                for dx in range(-w, w + 1):
                    for dy in range(-w, w + 1):
                        yy, xx = int(cy + dy) % N, int(cx + dx) % N
                        m[yy, xx] = max(m[yy, xx], 1.0 / (1 + dx * dx + dy * dy))
        img[...] = img * (1 - (1 - k) * m)[..., None]
    # irregular repair patches: thresholded smooth noise (no rectangles), soft tone shift, faint rim
    pm = pnoise(N, 18, rng)
    th = {"base": 0.55, "sanayi": 0.45, "clean": 0.7}[kind]
    blob = smooth(th, th + 0.08, pm)
    rim = np.clip(1 - np.abs(pm - th - 0.04) / 0.025, 0, 1)
    img *= (1 - 0.035 * blob - 0.04 * rim)[..., None]
    for _ in range({"base": 4, "sanayi": 5, "clean": 2}[kind]):   # sealed cracks: meandering, low contrast
        x, y = rng.uniform(0, N, 2)
        ang = rng.uniform(0, 2 * np.pi)
        pts = [(x, y)]
        for _ in range(rng.integers(4, 9)):
            ang += rng.normal(0, 0.6)
            x, y = x + 9 * np.cos(ang), y + 9 * np.sin(ang)
            pts.append((x, y))
        wrap_line(pts, 0, 0.88)
    if kind == "sanayi":   # oil stains with a faint cool sheen
        wob = pnoise(N, 8, rng)
        Y, X = np.mgrid[0:N, 0:N]
        for cx, cy, r in ((0.22 * N, 0.31 * N, 95), (0.71 * N, 0.62 * N, 120), (0.48 * N, 0.88 * N, 70)):
            dx, dy = (X - cx + N / 2) % N - N / 2, (Y - cy + N / 2) % N - N / 2
            m = np.clip(1 - np.hypot(dx * 1.2, dy) / (r * (1 + 0.35 * wob)), 0, 1) ** 1.5
            img *= (1 - 0.14 * m)[..., None]
            img += (m * 0.012)[..., None] * np.array([-0.2, 0.1, 0.6])
        img *= (1 + 0.05 * pnoise(N, 15, rng))[..., None]
    return np.clip(img, 0, 1)


def card_leaves(rng, w, h, kind):
    # Painted leaf cluster with a cut-out alpha: many small rotated leaves, dark inside, sunlit toward the top.
    img = np.zeros((h, w, 3))
    a = np.zeros((h, w))
    Y, X = np.mgrid[0:h, 0:w]
    if kind == "tree":
        n, cx, cy = 460, w / 2, h / 2
        rad = lambda: rng.uniform(0, 1) ** 0.6 * w * 0.45
        size = (9, 15)
    elif kind == "ivy":
        n = 170
        size = (7, 12)
    else:
        n, size = 160, (8, 13)
    for i in range(n):
        if kind == "tree":
            ang, r = rng.uniform(0, 2 * np.pi), rad()
            x, yv = cx + r * np.cos(ang), cy + r * np.sin(ang) * 0.92
        elif kind == "ivy":
            yv = rng.uniform(4, h - 4)
            spread = 18 + 40 * (yv / h)       # wider at the top (y grows upward), thin strands at the tip
            x = w / 2 + rng.normal(0, spread * 0.5)
        else:
            yv = rng.uniform(10, h * 0.95) ** 1.0
            x = w / 2 + rng.normal(0, 30 * (1 - 0.5 * yv / h))
        L, Wd = rng.uniform(*size), rng.uniform(size[0] * 0.5, size[0] * 0.8)
        th = rng.uniform(0, np.pi)
        dx, dy = X - x, Y - yv
        u = dx * np.cos(th) + dy * np.sin(th)
        v = -dx * np.sin(th) + dy * np.cos(th)
        d = (u / L) ** 2 + (v / Wd) ** 2
        mask = d < 1
        lit = np.clip(yv / h, 0, 1)
        base = np.array([0.22, 0.42, 0.14]) * (0.7 + 0.5 * lit) + np.array([0.12, 0.08, -0.02]) * lit
        base *= rng.uniform(0.85, 1.12)
        if rng.random() < 0.12:
            base = base * 0.8 + np.array([0.35, 0.4, 0.05]) * 0.4
        shade = (1.0 - 0.25 * np.clip(d, 0, 1))[..., None]
        img[mask] = (base * shade)[mask]
        a[mask] = 1.0
    if kind == "ivy":
        for k in range(5):  # a few visible stems
            x0 = w / 2 + rng.normal(0, 12)
            for yy in range(4, h - 4):
                xx = int(x0 + 6 * np.sin(yy / 17 + k))
                if 0 <= xx < w and a[yy, xx] == 0:
                    img[yy, xx] = (0.25, 0.3, 0.12)
                    a[yy, xx] = 1
    return img, a


def card_interior(rng, w, h, kind):
    # Dim shop interior seen through tinted glass: back wall, shelves of goods, a counter and a silhouette,
    # then a cool glass tint and two diagonal reflection streaks. Emission is a warm top-lit gradient.
    t = (np.arange(h)[:, None] + 0.5) / h
    img = np.broadcast_to(np.array([0.55, 0.42, 0.3]) * (0.55 + 0.45 * t)[..., None], (h, w, 3)).copy()
    cols = [hex3(c) for c in (0xd8443a, 0xf8c628, 0x2f6cc4, 0x2fa458, 0xf47aaa, 0xeb975e, 0xfaf4e6, 0x9c6ac8)]
    if kind == "int_tech":
        cols = [hex3(c) for c in (0x22262c, 0x30343a, 0x9fd4ff, 0x6aa0e0)]
    shelves = [0.28, 0.5, 0.72] if kind != "int_cafe" else [0.62, 0.8]
    for sy in shelves:
        y0 = int(sy * h)
        img[y0 - 3:y0, :] = (0.32, 0.2, 0.12)
        x = 2
        while x < w - 4:
            bw = rng.integers(5, 14)
            bh = rng.integers(8, 26) if kind != "int_tech" else rng.integers(14, 22)
            c = cols[rng.integers(0, len(cols))] * rng.uniform(0.75, 1.0)
            img[y0:y0 + bh, x:x + bw] = c
            if kind == "int_tech" and bw > 8:
                img[y0 + 2:y0 + bh - 2, x + 2:x + bw - 2] = hex3(0x9fd4ff) * 0.9
            x += bw + rng.integers(1, 4)
    # counter + silhouettes
    img[: int(0.2 * h), :] = (0.34, 0.22, 0.14)
    Y, X = np.mgrid[0:h, 0:w]
    for k in range(1 if kind != "int_cafe" else 3):
        cx = w * rng.uniform(0.2, 0.8)
        body = ((X - cx) / 16) ** 2 + ((Y - 0.32 * h) / 34) ** 2 < 1
        head = ((X - cx) / 9) ** 2 + ((Y - 0.47 * h) / 10) ** 2 < 1
        img[(body | head) & (Y > 0.18 * h)] = (0.2, 0.16, 0.16)
    if kind == "int_cafe":
        for k in range(4):  # tea glasses on the counter
            cx = int(w * (0.15 + 0.22 * k))
            img[int(0.2 * h):int(0.2 * h) + 9, cx:cx + 4] = (0.75, 0.22, 0.1)
    # glass tint + reflections
    img = img * np.array([0.78, 0.86, 0.95]) + np.array([0.04, 0.07, 0.1])
    for x0, wd in ((0.15, 0.12), (0.62, 0.05)):
        band = np.abs((X / w - x0) - (Y / h) * 0.35) < wd
        img[band] = img[band] * 0.7 + np.array([0.8, 0.88, 0.95]) * 0.3
    emit = np.clip(img * 1.5, 0, 1) * (np.array([1.0, 0.78, 0.5]) * (0.55 + 0.45 * t)[..., None])
    return np.clip(img, 0, 1), np.clip(emit, 0, 1)


def build_palette(path_col, path_emit):
    rng = np.random.default_rng(11)
    img = np.zeros((AH, AW, 3))
    alpha = np.ones((AH, AW))
    emi = np.zeros((AH, AW, 3))
    for name, (i, h, k) in SW.items():
        x0, y0 = (i % 16) * CW, (i // 16) * CH
        img[y0:y0 + CH, x0:x0 + CW] = grad_cell(hex3(h), k, rng)
        if name in GLOW:
            t = ((np.arange(CH) + 0.5) / CH)[:, None, None]
            emi[y0:y0 + CH, x0:x0 + CW] = hex3(GLOW[name]) * (0.7 + 0.3 * t)
    tiles = {"cobble": tile_cobble(rng), "paver": tile_paver(rng), "asphalt": tile_asphalt(rng),
             "cobble_warm": tile_cobble(rng, N=256, n=14, jit=0.15, cols=(0xc2a88a, 0xb0987e, 0xd0bca0, 0xa89a8c), mortar=0x5a4c40),
             "asphalt_4m": tile_asphalt4(rng, "base"), "asphalt_sanayi": tile_asphalt4(rng, "sanayi"),
             "asphalt_clean": tile_asphalt4(rng, "clean")}
    for k, (x0, y0, n, _) in TILES.items():
        img[y0:y0 + n, x0:x0 + n] = np.clip(tiles[k], 0, 1)
    for k, (x0, y0, w, h) in CARDS.items():
        if k == "blob":
            yy, xx = np.mgrid[0:h, 0:w]
            rr = np.sqrt(((xx + 0.5) / w - 0.5) ** 2 + ((yy + 0.5) / h - 0.5) ** 2) * 2
            img[y0:y0 + h, x0:x0 + w] = (0.1, 0.07, 0.06)
            alpha[y0:y0 + h, x0:x0 + w] = (1 - smooth(0.15, 1.0, rr)) ** 1.6
        elif k.startswith("int_"):
            c, e = card_interior(rng, w, h, k)
            img[y0:y0 + h, x0:x0 + w] = c
            emi[y0:y0 + h, x0:x0 + w] = e
        else:
            c, a = card_leaves(rng, w, h, k)
            img[y0:y0 + h, x0:x0 + w] = c
            alpha[y0:y0 + h, x0:x0 + w] = a
    save_png(img, path_col, alpha)
    save_png(emi, path_emit)


def save_png(arr, path, alpha=None):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(os.path.basename(path), w, h, alpha=alpha is not None)
    a = np.ones((h, w, 1)) if alpha is None else alpha[..., None]
    rgba = np.concatenate([arr, a], -1).astype(np.float32)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    if alpha is not None:
        im.alpha_mode = "STRAIGHT"
    im.save()
    bpy.data.images.remove(im)


def pal_uv(sw, p, zr):
    i = SW[sw][0]
    col, row = i % 16, i // 16
    if zr is None:
        t = (p[2] - ZG0) / (ZG1 - ZG0)
    else:
        span = zr[1] - zr[0]
        t = 0.12 + 0.76 * (p[2] - zr[0]) / span if span > 1e-6 else 0.5
    t = min(max(t, 0.0), 1.0)
    ph = (p[0] * 0.41 + p[1] * 0.29 + p[2] * 0.13) / 3.0
    w = 4 * abs(ph - math.floor(ph + 0.5)) - 1  # triangle wave -1..1
    u = (col * CW + CW * 0.5 + w * CW * 0.3) / AW
    v = (row * CH + 3 + t * (CH - 6)) / AH
    return (u, v)


def card_uv(name, fu, fv):
    x, y, w, h = CARDS[name]
    return ((x + 1 + fu * (w - 2)) / AW, (y + 1 + fv * (h - 2)) / AH)


def tile_uv(tile, fu, fv):
    x, y, n, _ = TILES[tile]
    return ((x + 1 + fu * (n - 2)) / AW, (y + 1 + fv * (n - 2)) / AH)


# ---------------------------------------------------------------- kit2 atlas layout (2048 x 1024, slot 3)
AW2, AH2 = 2048, 1024
ICONS2 = ["tyre", "wrench", "car", "ferry", "carpet", "spice", "ring", "boot"]   # 4 x 2 cells of 256 x 160
WORDS2 = ["OTO TAMİR", "GARAJ", "GALERİ", "LASTİKÇİ", "KAPORTA", "BOYA", "YEDEK PARÇA", "İSKELE",
          "BAHARAT", "HALI", "BERBER", "KUYUMCU", "KUNDURACI", "BİLET", "KAYNAK", "SANAYİ"]   # 2 x 8 cells of 512 x 64
WORD2_W, WORD2_H = 512, 64
K2 = {  # x, y, w, h px; tiles marked in K2_TILE repeat every K2_TILE[name] metres
    "graffiti_a": (0, 832, 384, 192), "graffiti_b": (384, 832, 384, 192), "chainlink": (768, 832, 128, 128),
    "corr_blue": (1024, 0, 256, 256), "corr_rust": (1280, 0, 256, 256), "corr_galv": (1536, 0, 256, 256),
    "corr_green": (1792, 0, 256, 256), "kepenk": (1024, 256, 256, 256), "int_garage": (1280, 256, 512, 256),
    "poster_0": (1808, 256, 96, 128), "poster_1": (1936, 256, 96, 128), "poster_2": (1808, 384, 96, 128),
    "poster_3": (1936, 384, 96, 128), "lod_up_a": (1024, 512, 512, 256), "lod_up_b": (1536, 512, 512, 256),
    "lod_gf_a": (1024, 768, 512, 128), "lod_gf_b": (1536, 768, 512, 128), "carpets": (1024, 896, 512, 128),
    "bags": (1536, 896, 256, 128), "lamps": (1792, 896, 256, 128), "durak": (896, 832, 128, 192),
}
K2_TILE = {"corr_blue": 2.0, "corr_rust": 2.0, "corr_galv": 2.0, "corr_green": 2.0, "chainlink": 1.0}


class SRect(tuple):
    # (u0, v0, u1, v1) plus the material slot the rect lives in (1 = kit_signs, 3 = kit2)
    slot = 1


def _srect(u0, v0, u1, v1, slot):
    r = SRect((u0, v0, u1, v1))
    r.slot = slot
    return r


def icon2_cell(name):
    i = ICONS2.index(name)
    return (i % 4) * 256, (i // 4) * 160


def word2_cell(word):
    i = WORDS2.index(word)
    return (i % 2) * WORD2_W, 320 + (i // 2) * WORD2_H


def k2_uv(name, fu, fv):
    x, y, w, h = K2[name]
    return ((x + 1 + fu * (w - 2)) / AW2, (y + 1 + fv * (h - 2)) / AH2)


# ---------------------------------------------------------------- sign atlas layout (1024 x 1024)
ICONS = ["bread", "tea", "fish", "coffee", "doner", "lahmacun", "icecream", "pharmacy",
         "flower", "tv", "paw", "pencil", "scissors", "spool", "simit", "apple"]
WORDS = ["FIRIN", "BAKKAL", "ECZANE", "KUAFÖR", "ÇAY OCAĞI", "LOKANTA", "TERZİ", "BÜFE",
         "KEBAP", "LAHMACUN", "DONDURMA", "ÇİÇEKÇİ", "ELEKTRONİK", "PETSHOP", "KIRTASİYE", "MANAV"]
SA = 1024
ICON_W, ICON_H = 256, 160      # 4 x 4 icons occupy y 0..640
WORD_W, WORD_H = 512, 48       # 2 x 8 words occupy y 640..1024


def icon_cell(name):
    i = ICONS.index(name)
    return (i % 4) * ICON_W, (i // 4) * ICON_H


def word_cell(word):
    i = WORDS.index(word)
    return (i % 2) * WORD_W, 640 + (i // 2) * WORD_H


def icon_rect(name):
    if name in ICONS2:
        x, y = icon2_cell(name)
        return _srect((x + 2) / AW2, (y + 2) / AH2, (x + 254) / AW2, (y + 158) / AH2, 3)
    x, y = icon_cell(name)
    return _srect((x + 2) / SA, (y + 2) / SA, (x + ICON_W - 2) / SA, (y + ICON_H - 2) / SA, 1)


def word_rect(word):
    if word in WORDS2:
        x, y = word2_cell(word)
        return _srect((x + 1) / AW2, (y + 1) / AH2, (x + WORD2_W - 1) / AW2, (y + WORD2_H - 1) / AH2, 3)
    x, y = word_cell(word)
    return _srect((x + 1) / SA, (y + 1) / SA, (x + WORD_W - 1) / SA, (y + WORD_H - 1) / SA, 1)


# ---------------------------------------------------------------- geometry builder
def newell(pts):
    n = [0.0, 0.0, 0.0]
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return n


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


class Fr:
    """Vertical wall frame: a along u (viewer's right), z up, o outward along n = u x Z."""
    def __init__(s, origin, u):
        s.o = Vector(origin)
        s.u = Vector(u).normalized()
        s.n = s.u.cross(Vector((0, 0, 1)))

    def p(s, a, z, o=0.0):
        return tuple(s.o + s.u * a + s.n * o + Vector((0, 0, z)))


F0 = Fr((0, 0, 0), (1, 0, 0))  # facade on the y = 0 plane, outward = -y


class G:
    def __init__(s, glob=False, ao=False, tint=(1.0, 1.0, 1.0)):
        s.v, s.f, s.uv, s.col, s.slot, s.sm = [], [], [], [], [], []
        s.glob, s.ao, s.tint = glob, ao, tint
        s.zr = None  # module-wide local gradient range (else each primitive spans its own cell)
        s.grime = None  # optional fn(p, face_centre) -> multiplier (streaks under sills)

    def _push(s, pts, uvs, cols, slot, smooth_):
        b = len(s.v)
        s.v += pts
        s.f.append(list(range(b, b + len(pts))))
        s.uv += uvs
        s.col += cols
        s.slot.append(slot)
        s.sm.append(smooth_)

    def _col(s, p, shade, fc=None):
        k = shade
        r, g_, b = s.tint
        if s.ao:
            # grime at the base + cool-bottom / warm-top tint across the building height
            k *= 0.66 + 0.34 * float(smooth(-0.4, 1.4, p[2]))
            t = float(smooth(0.0, 16.0, p[2]))
            r *= 1.03 - 0.02 * t
            g_ *= 0.99 + 0.01 * t
            b *= 0.93 + 0.08 * t
        if s.grime and fc is not None:
            k *= s.grime(p, fc)
        return (k * r, k * g_, k * b, 1.0)

    def face(s, pts, sw, nrm=None, zr=None, shade=1.0, smooth_=False, glob=None):
        pts = [tuple(p) for p in pts]
        if nrm is not None and dot(newell(pts), nrm) < 0:
            pts = pts[::-1]
        g = s.glob if glob is None else glob
        if not g and zr is None:
            zs = [p[2] for p in pts]
            zr = s.zr or (min(zs), max(zs))
        fc = tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))
        s._push(pts, [pal_uv(sw, p, None if g else zr) for p in pts], [s._col(p, shade, fc) for p in pts], 0, smooth_)

    def card(s, pts, name, nrm, uvs=((0, 0), (1, 0), (1, 1), (0, 1)), shade=1.0, two_sided=True):
        # Alpha / painted card from the palette atlas (leaf clusters, shop interiors). pts = bl, br, tr, tl.
        pts = [tuple(p) for p in pts]
        uv = [card_uv(name, *f) for f in uvs]
        if dot(newell(pts), nrm) < 0:
            pts, uv = pts[::-1], uv[::-1]
        s._push(pts, uv, [s._col(p, shade) for p in pts], 0, False)
        if two_sided:
            s._push(pts[::-1], uv[::-1], [s._col(p, shade * 0.8) for p in pts[::-1]], 0, False)

    def merge(s, o, fn):
        # Append another builder's faces with a vertex transform fn(Vector) -> Vector (dressing clusters).
        for f, slot, sm in zip(o.f, o.slot, o.sm):
            b = len(s.v)
            s.v += [tuple(fn(Vector(o.v[i]))) for i in f]
            s.uv += [o.uv[i] for i in f]
            s.col += [o.col[i] for i in f]
            s.f.append(list(range(b, b + len(f))))
            s.slot.append(slot)
            s.sm.append(sm)

    def shadow(s, c, ax, ay, lift=0.01, strength=1.0):
        # Soft contact-shadow decal (material slot 2 = M_shadow, alpha-blended). c = centre, ax/ay = half-axes;
        # the quad faces ax x ay and is nudged out along that normal by `lift`.
        c, ax, ay = Vector(c), Vector(ax), Vector(ay)
        n = ax.cross(ay).normalized()
        c = c + n * lift
        pts = [tuple(c - ax - ay), tuple(c + ax - ay), tuple(c + ax + ay), tuple(c - ax + ay)]
        uv = [card_uv("blob", *f) for f in ((0, 0), (1, 0), (1, 1), (0, 1))]
        k = strength
        s._push(pts, uv, [(k, k, k, 1.0)] * 4, 2, False)

    def ground_shadow(s, x, y, rx, ry, z=0.0, strength=1.0):
        s.shadow((x, y, z), (rx, 0, 0), (0, ry, 0), 0.012, strength)

    def wall_shadow(s, x, z, rx, rz, strength=1.0):
        # on the y = 0 facade plane, facing -y
        s.shadow((x, 0, z), (rx, 0, 0), (0, 0, rz), 0.012, strength)

    def xform(s, start, fn):
        # Apply fn(Vector) -> Vector to every vertex added since len(s.v) == start (tilting a sign, etc.).
        for i in range(start, len(s.v)):
            s.v[i] = tuple(fn(Vector(s.v[i])))

    def sign(s, center, right, w, h, rect, up=(0, 0, 1), shade=1.0):
        c, r, u = Vector(center), Vector(right).normalized(), Vector(up).normalized()
        pts = [tuple(c - r * w / 2 - u * h / 2), tuple(c + r * w / 2 - u * h / 2),
               tuple(c + r * w / 2 + u * h / 2), tuple(c - r * w / 2 + u * h / 2)]
        u0, v0, u1, v1 = rect
        s._push(pts, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [s._col(p, shade) for p in pts], getattr(rect, "slot", 1), False)

    # --- kit2 atlas (slot 3)
    def k2(s, pts, name, nrm, uvs=((0, 0), (1, 0), (1, 1), (0, 1)), col=(1.0, 1.0, 1.0), shade=1.0, two_sided=False):
        # Quad (bl, br, tr, tl) textured from a kit2 region; col multiplies the vertex colour (LOD wall tint).
        pts = [tuple(p) for p in pts]
        uv = [k2_uv(name, *f) for f in uvs]
        if dot(newell(pts), nrm) < 0:
            pts, uv = pts[::-1], uv[::-1]
        cc = lambda p, k: tuple(a * b for a, b in zip(s._col(p, shade * k), tuple(col) + (1.0,)))
        s._push(pts, uv, [cc(p, 1.0) for p in pts], 3, False)
        if two_sided:
            s._push(pts[::-1], uv[::-1], [cc(p, 0.8) for p in pts[::-1]], 3, False)

    def k2_wall(s, F, a0, a1, z0, z1, o, name, col=(1.0, 1.0, 1.0), shade=1.0, step=None, two_sided=False):
        # Wall rectangle on frame F, split into atlas-tile cells (step metres, default the tile's own size).
        step = step or K2_TILE[name]
        a = a0
        while a < a1 - 1e-6:
            ae = min(a1, (math.floor(a / step + 1e-6) + 1) * step)
            z = z0
            while z < z1 - 1e-6:
                ze = min(z1, (math.floor(z / step + 1e-6) + 1) * step)
                fu0, fu1 = a / step - math.floor(a / step + 1e-6), ae / step - math.floor(a / step + 1e-6)
                fv0, fv1 = z / step - math.floor(z / step + 1e-6), ze / step - math.floor(z / step + 1e-6)
                s.k2([F.p(a, z, o), F.p(ae, z, o), F.p(ae, ze, o), F.p(a, ze, o)], name, tuple(F.n),
                     ((fu0, fv0), (fu1, fv0), (fu1, fv1), (fu0, fv1)), col, shade, two_sided)
                z = ze
            a = ae

    def tile_plane(s, x0, x1, y0, y1, z, tile):
        step = TILES[tile][3]
        x = x0
        while x < x1 - 1e-6:
            xe = min(x + step, x1)
            y = y0
            while y < y1 - 1e-6:
                ye = min(y + step, y1)
                fu, fv = (xe - x) / step, (ye - y) / step
                pts = [(x, y, z), (xe, y, z), (xe, ye, z), (x, ye, z)]
                uvs = [tile_uv(tile, 0, 0), tile_uv(tile, fu, 0), tile_uv(tile, fu, fv), tile_uv(tile, 0, fv)]
                s._push(pts, uvs, [s._col(p, 1.0) for p in pts], 0, False)
                y = ye
            x = xe

    # --- convex primitives (faces oriented away from the primitive centroid)
    def poly_out(s, faces, sw, center, zr, shade=1.0, smooth_=False):
        for pts in faces:
            fc = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
            s.face(pts, sw, (fc[0] - center[0], fc[1] - center[1], fc[2] - center[2]), zr, shade, smooth_)

    def fbox(s, F, a0, a1, z0, z1, o0, o1, sw, skip=(), shade=1.0, zr=None, glob=None):
        P = F.p
        named = {
            "back": ([P(a0, z0, o0), P(a1, z0, o0), P(a1, z1, o0), P(a0, z1, o0)], -F.n),
            "front": ([P(a0, z0, o1), P(a1, z0, o1), P(a1, z1, o1), P(a0, z1, o1)], F.n),
            "left": ([P(a0, z0, o0), P(a0, z0, o1), P(a0, z1, o1), P(a0, z1, o0)], -F.u),
            "right": ([P(a1, z0, o0), P(a1, z0, o1), P(a1, z1, o1), P(a1, z1, o0)], F.u),
            "bottom": ([P(a0, z0, o0), P(a1, z0, o0), P(a1, z0, o1), P(a0, z0, o1)], Vector((0, 0, -1))),
            "top": ([P(a0, z1, o0), P(a1, z1, o0), P(a1, z1, o1), P(a0, z1, o1)], Vector((0, 0, 1))),
        }
        g = s.glob if glob is None else glob
        if zr is None and not g:
            zr = s.zr or (F.o.z + z0, F.o.z + z1)
        for k, (pts, n) in named.items():
            if k not in skip:
                s.face(pts, sw, tuple(n), zr, shade, glob=g)

    def box(s, x0, x1, y0, y1, z0, z1, sw, skip=(), shade=1.0, zr=None, glob=None):
        # world-axis box; skip uses fbox names with front = -y side
        s.fbox(F0, x0, x1, z0, z1, -y1, -y0, sw, skip, shade, zr, glob)

    def prism(s, r0, r1, sw, caps=True, smooth_=False, zr=None, shade=1.0):
        n = len(r0)
        allp = r0 + r1
        c = [sum(p[i] for p in allp) / len(allp) for i in range(3)]
        if zr is None:
            zs = [p[2] for p in allp]
            zr = s.zr or (min(zs), max(zs))
        for i in range(n):
            j = (i + 1) % n
            pts = [r0[i], r0[j], r1[j], r1[i]]
            fc = [sum(p[k] for p in pts) / 4 for k in range(3)]
            s.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], fc[2] - c[2]), zr, shade, smooth_)
        if caps:
            for ring in (r0, r1):
                fc = [sum(p[k] for p in ring) / n for k in range(3)]
                s.face(list(ring), sw, (fc[0] - c[0], fc[1] - c[1], fc[2] - c[2]), zr, shade)

    def cyl(s, cx, cy, z0, z1, r, seg, sw, r1=None, caps=True, smooth_=True, rot=0.0, zr=None):
        r1 = r if r1 is None else r1
        a = [rot + 2 * math.pi * i / seg for i in range(seg)]
        s.prism([(cx + r * math.cos(t), cy + r * math.sin(t), z0) for t in a],
                [(cx + r1 * math.cos(t), cy + r1 * math.sin(t), z1) for t in a], sw, caps, smooth_, zr)

    def beam(s, a, b, w, d, sw, zr=None, smooth_=False):
        ax = Vector(b) - Vector(a)
        L = ax.length
        ax /= L
        ref = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
        u = ax.cross(ref).normalized()
        v = ax.cross(u).normalized()
        cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ring = lambda p: [tuple(Vector(p) + u * cu * w / 2 + v * cv * d / 2) for cu, cv in cs]
        s.prism(ring(a), ring(b), sw, True, smooth_, zr)

    def polyline(s, pts, w, sw, zr=None):
        for i in range(len(pts) - 1):
            s.beam(pts[i], pts[i + 1], w, w, sw, zr)

    def sphere(s, c, r, seg, rings, sw, sz=1.0, sx=1.0, smooth_=True, zr=None):
        rows = []
        for j in range(1, rings):
            ph = math.pi * j / rings
            rows.append([(c[0] + r * sx * math.sin(ph) * math.cos(2 * math.pi * i / seg),
                          c[1] + r * math.sin(ph) * math.sin(2 * math.pi * i / seg),
                          c[2] - r * sz * math.cos(ph)) for i in range(seg)])
        bot, top = (c[0], c[1], c[2] - r * sz), (c[0], c[1], c[2] + r * sz)
        if zr is None:
            zr = (bot[2], top[2])
        for i in range(seg):
            k = (i + 1) % seg
            for tri, apex in (([rows[0][k], rows[0][i]], bot), ([rows[-1][i], rows[-1][k]], top)):
                pts = [apex] + tri
                fc = [sum(p[q] for p in pts) / 3 for q in range(3)]
                s.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], fc[2] - c[2]), zr, 1.0, smooth_)
            for j in range(len(rows) - 1):
                pts = [rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]]
                fc = [sum(p[q] for p in pts) / 4 for q in range(3)]
                s.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], fc[2] - c[2]), zr, 1.0, smooth_)

    def torus(s, c, R, r, seg, tseg, sw, zr=None):
        # Horizontal ring (simit, wheel when rotated by caller is not needed).
        P = lambda i, j: (c[0] + (R + r * math.cos(2 * math.pi * j / tseg)) * math.cos(2 * math.pi * i / seg),
                          c[1] + (R + r * math.cos(2 * math.pi * j / tseg)) * math.sin(2 * math.pi * i / seg),
                          c[2] + r * math.sin(2 * math.pi * j / tseg))
        for i in range(seg):
            for j in range(tseg):
                pts = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
                a = 2 * math.pi * (i + 0.5) / seg
                ctr = (c[0] + R * math.cos(a), c[1] + R * math.sin(a), c[2])
                fc = [sum(p[q] for p in pts) / 4 for q in range(3)]
                s.face(pts, sw, (fc[0] - ctr[0], fc[1] - ctr[1], fc[2] - ctr[2]), zr, 1.0, True)

    def wheel(s, c, R, r, seg, sw, axis="x"):
        # Torus around the given horizontal axis (cart wheels).
        cx, cy, cz = c
        for i in range(seg):
            for j in range(4):
                def P(ii, jj):
                    a, b = 2 * math.pi * ii / seg, 2 * math.pi * jj / 4
                    rr = R + r * math.cos(b)
                    if axis == "x":
                        return (cx + r * math.sin(b), cy + rr * math.cos(a), cz + rr * math.sin(a))
                    return (cx + rr * math.cos(a), cy + r * math.sin(b), cz + rr * math.sin(a))
                pts = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
                a = 2 * math.pi * (i + 0.5) / seg
                ctr = (cx, cy + R * math.cos(a), cz + R * math.sin(a)) if axis == "x" else (cx + R * math.cos(a), cy, cz + R * math.sin(a))
                fc = [sum(p[q] for p in pts) / 4 for q in range(3)]
                s.face(pts, sw, (fc[0] - ctr[0], fc[1] - ctr[1], fc[2] - ctr[2]), (cz - R, cz + R), 1.0, True)

    def tris(s):
        return sum(len(f) - 2 for f in s.f)


# ---------------------------------------------------------------- materials
MAT = {}


def make_materials(tex_dir):
    pal = bpy.data.images.load(os.path.join(tex_dir, "kit_palette.png"), check_existing=True)
    emi = bpy.data.images.load(os.path.join(tex_dir, "kit_palette_emit.png"), check_existing=True)
    sig = bpy.data.images.load(os.path.join(tex_dir, "kit_signs.png"), check_existing=True)
    k2c = bpy.data.images.load(os.path.join(tex_dir, "kit2.png"), check_existing=True)
    k2e = bpy.data.images.load(os.path.join(tex_dir, "kit2_emit.png"), check_existing=True)
    for im in (pal, emi, sig, k2c, k2e):
        im.colorspace_settings.name = "sRGB"
    for name, col_img, emi_img, rough in (("M_kit", pal, emi, 0.88), ("M_signs", sig, sig, 0.7), ("M_kit2", k2c, k2e, 0.8)):
        m = bpy.data.materials.new(name)
        try:
            m.use_nodes = True
        except Exception:
            pass
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        tc = nt.nodes.new("ShaderNodeTexImage"); tc.image = col_img
        te = tc if emi_img is col_img else nt.nodes.new("ShaderNodeTexImage")
        te.image = emi_img
        if name in ("M_kit", "M_kit2"):
            tc.interpolation = "Linear"
        ca = nt.nodes.new("ShaderNodeVertexColor"); ca.layer_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(tc.outputs["Color"], mix.inputs[6])
        nt.links.new(ca.outputs["Color"], mix.inputs[7])
        out = mix.outputs[2]
        if name == "M_kit":
            # per-instance value/hue jitter (+-8 %), the review-render stand-in for three.js instanceColor
            oi = nt.nodes.new("ShaderNodeObjectInfo")
            chans = []
            for k, mul in ((0, 1.0), (1, 7.13), (2, 13.7)):
                m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; m1.inputs[1].default_value = mul
                nt.links.new(oi.outputs["Random"], m1.inputs[0])
                fr = nt.nodes.new("ShaderNodeMath"); fr.operation = "FRACT"
                nt.links.new(m1.outputs[0], fr.inputs[0])
                chans.append(fr)
            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            for k, fr in enumerate(chans):
                ma = nt.nodes.new("ShaderNodeMath"); ma.operation = "MULTIPLY_ADD"
                nt.links.new(fr.outputs[0], ma.inputs[0])
                ma.inputs[1].default_value = 0.16 if k == 0 else 0.06
                ma.inputs[2].default_value = 0.92 if k == 0 else 0.97
                chans[k] = ma
            # value from chan 0, hue tilt from chans 1/2
            v = nt.nodes.new("ShaderNodeVectorMath"); v.operation = "SCALE"
            cr = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(chans[1].outputs[0], cr.inputs[0]); cr.inputs[1].default_value = 1.0
            nt.links.new(chans[2].outputs[0], cr.inputs[2])
            nt.links.new(cr.outputs[0], v.inputs[0]); nt.links.new(chans[0].outputs[0], v.inputs["Scale"])
            m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"
            m2.inputs["Factor"].default_value = 1.0
            nt.links.new(out, m2.inputs[6]); nt.links.new(v.outputs[0], m2.inputs[7])
            out = m2.outputs[2]
        if name in ("M_kit", "M_kit2"):   # three.js: alphaTest 0.5
            nt.links.new(tc.outputs["Alpha"], b.inputs["Alpha"])
            for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "CLIP")):
                try:
                    setattr(m, attr, val)
                except Exception:
                    pass
        nt.links.new(out, b.inputs["Base Color"])
        nt.links.new(te.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.0
        b.inputs["Roughness"].default_value = rough
        try:
            b.inputs["Specular IOR Level"].default_value = 0.3
        except Exception:
            pass
        m.use_backface_culling = True
        MAT[name] = m
    m = bpy.data.materials.new("M_shadow")   # three.js: MeshBasicMaterial, map = kit_palette, transparent, depthWrite off
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = pal
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    df = nt.nodes.new("ShaderNodeBsdfDiffuse")
    nt.links.new(tx.outputs["Color"], df.inputs["Color"])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 0.6
    nt.links.new(tx.outputs["Alpha"], mul.inputs[0])
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mul.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(df.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND"), ("use_transparent_shadow", True)):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    m.use_backface_culling = True
    MAT["M_shadow"] = m
    return MAT


def set_glow(g):
    MAT["M_kit"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = g
    MAT["M_signs"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = g * 0.35
    if "M_kit2" in MAT:
        MAT["M_kit2"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = g


def to_mesh(g, name):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in g.v], [], g.f)
    me.materials.append(MAT["M_kit"])
    me.materials.append(MAT["M_signs"])
    me.materials.append(MAT["M_shadow"])
    if "M_kit2" in MAT:   # absent when an older consumer (dress_city) only binds the first three
        me.materials.append(MAT["M_kit2"])
    me.polygons.foreach_set("material_index", g.slot)
    me.polygons.foreach_set("use_smooth", g.sm)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [c for t in g.uv for c in t])
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    ca.data.foreach_set("color", [c for t in g.col for c in t])
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return me
