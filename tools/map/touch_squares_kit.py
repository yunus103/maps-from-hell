"""Kit side of the squares pass (touch_squares.py): paving stones and kiosk lettering in the palette's free 512 px block, and
the touch_ modules of Beşiktaş square (and of the Tophane one, which the landmark group has built over since).

Modules are built like the kit's own (assets/raw/map/kit/kit_lib.py): z up, metres, front towards -y, coloured from the
palette's gradient cells.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from touch_lib import Mesh

AW, AH = 1024, 2048  # palette size; coordinates below count y from the bottom, like kit_lib
CELLS = ('coral mustard turquoise mint pink cream lilac sky orange trim white wood_dark wood_mid wood_light roof roof_dark '
         'metal metal_light steel glass glassLit shopGlass stone stone_light concrete red green blue yellow awn_white green_dark teal_dark '
         'oxblood plant plant_dark flower_red flower_pink flower_yel pot lamp screen cat fur_white simit bread black wire sea '
         'hill fabric_blue fabric_purple skin_dark').split()
CARDS = {'bush': (640, 768, 128, 256), 'int_shop': (256, 512, 256, 256), 'int_cafe': (256, 768, 256, 256), 'blob': (384, 384, 128, 128)}
BLOCK = (512, 1536)
STONES = {'slab': (512, 1536, 256), 'sett': (768, 1536, 256)}  # seamless, STONE_M metres wide, neutral: tinted by vertex colour
STONE_M = 2.
WORDS = {  # text: x, y in the block, width (48 px high), board, letters
    'BALIK EKMEK': (0, 256, 512, 0x2F6CC4, 0xFFF6DC), 'GAZETE': (0, 304, 256, 0x266C46, 0xF8D440), 'PİYANGO': (256, 304, 256, 0xF8C628, 0xB8281E),
    'KİTAP': (0, 352, 256, 0x8E2A26, 0xFFF0C8), 'NARGİLE': (256, 352, 256, 0x1A706C, 0xF8D440)}
ART = {'grate': (0, 400, 112, 112), 'covers': (112, 400, 112, 112), 'kilim': (224, 400, 112, 112), 'scarf': (336, 400, 112, 112),
       'chess': (448, 400, 64, 56), 'tickets': (448, 456, 64, 56)}
SIGNS = {'BÜFE': 7, 'ÇAY OCAĞI': 4, 'ÇİÇEKÇİ': 11}  # words of the kit's own sign atlas
FONTS = ('C:/Windows/Fonts/ROCKEB.TTF', 'C:/Windows/Fonts/georgiab.ttf')


def linear(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def rgb(h):
    return np.array([h >> 16 & 255, h >> 8 & 255, h & 255]) / 255


# ---- textures
def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(n, sigma, rng):
    f = np.exp(-(np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n) ** 2) * sigma ** 2 * 20)
    o = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * f))
    return o / np.abs(o).max()


def stones(n, u, v, nu, nv, joint, seed, spread):
    """Stones in nv rows of nu, given each pixel's position in stone units; light bevels and a painted grain, near white."""
    rng = np.random.default_rng(seed)
    row = np.floor(v).astype(int) % nv
    u = u + .5 * (row % 2)
    col = np.floor(u).astype(int) % nu
    dx, dy = u % 1 - .5, v % 1 - .5
    grain, wave = noise(n, 1.2, rng), noise(n, 9, rng)
    edge = np.minimum((.5 - abs(dx)) * nv / nu, .5 - abs(dy)) + .012 * grain
    lit = np.where(.5 - abs(dy) < (.5 - abs(dx)) * nv / nu, np.sign(dy), -.6 * np.sign(dx))
    tone = 1 + spread * (rng.random((nv, nu))[row, col] - .5)
    warm = .025 * (rng.random((nv, nu))[row, col] - .5)
    k = tone * (1 + .035 * wave + .025 * grain) * (.95 + .08 * lit * (1 - smooth(joint, joint * 3.5, edge)))
    body = np.stack([k * (.955 + warm), k * .945, k * (.925 - warm)], -1)
    seam = np.stack([.66 + .05 * grain, .635 + .05 * grain, .60 + .05 * grain], -1)
    m = smooth(joint * .35, joint, edge)[..., None]
    return np.clip(seam + (body - seam) * m, 0, 1)


def slab(n=256):
    v, u = (np.indices((n, n)) + .5) / n
    return stones(n, u * 3, v * 4, 3, 4, .028, 5, .10)


def sett(n=256):
    """Granite setts laid in segmental arcs, two arcs per tile."""
    v, u = (np.indices((n, n)) + .5) / n
    arc = (u * 2) % 1 - .5
    return stones(n, u * 16, (v + .16 * (1 - (2 * arc) ** 2)) * 16, 16, 16, .10, 9, .22)


def board(size, text, ground, ink):
    w, h = size
    k = 4
    im = Image.new('RGB', (w * k, h * k), ground)
    d = ImageDraw.Draw(im)
    d.rectangle([3 * k, 3 * k, w * k - 3 * k - 1, h * k - 3 * k - 1], outline=ink, width=2 * k)
    path = next(f for f in FONTS if Path(f).exists())
    plain = text.replace('İ', 'I')  # the slab face has no dotted capital: the dot is drawn, like in the kit's own atlas
    s = h * k
    while True:
        font = ImageFont.truetype(path, s)
        x0, y0, x1, y1 = d.textbbox((0, 0), plain, font=font)
        if x1 - x0 < w * k - 26 * k and y1 - y0 < h * k * .6:
            break
        s -= 2
    x, y = (w * k - x0 - x1) / 2, (h * k - y0 - y1) / 2 + 2 * k
    d.text((x, y), plain, font=font, fill=ink)
    for i, c in enumerate(text):
        if c == 'İ':
            m, r = x + (d.textlength(plain[:i], font=font) + d.textlength(plain[:i + 1], font=font)) / 2, s * .085
            d.ellipse([m - r, y + y0 - 2.7 * r, m + r, y + y0 - .7 * r], fill=ink)
    return im.resize(size, Image.LANCZOS)


def art(name, w, h):
    k = 4
    im = Image.new('RGB', (w * k, h * k), (40, 40, 44))
    d, W, H = ImageDraw.Draw(im), w * k, h * k
    rng = np.random.default_rng(len(name) * 7)
    box = lambda x0, y0, x1, y1, c: d.rectangle([x0 * W, y0 * H, x1 * W, y1 * H], fill=c)
    if name == 'grate':  # cast-iron tree grate: rays and rings around the trunk hole
        d.rectangle([0, 0, W, H], fill=(58, 55, 52))
        d.rectangle([.03 * W, .03 * H, .97 * W, .97 * H], fill=(104, 98, 92))
        for r, c in ((.44, (36, 32, 30)), (.415, (104, 98, 92)), (.31, (36, 32, 30)), (.29, (104, 98, 92))):
            d.ellipse([(.5 - r) * W, (.5 - r) * H, (.5 + r) * W, (.5 + r) * H], fill=c)
        for i in range(32):
            a = 2 * math.pi * (i + .5) / 32
            for r0, r1 in ((.2, .28), (.33, .405)):
                d.line([(.5 + r0 * math.cos(a)) * W, (.5 + r0 * math.sin(a)) * H, (.5 + r1 * math.cos(a)) * W, (.5 + r1 * math.sin(a)) * H], fill=(30, 27, 25), width=int(.022 * W))
        d.ellipse([.33 * W, .33 * H, .67 * W, .67 * H], fill=(70, 46, 32))
    elif name == 'covers':  # newspapers and magazines, four by three
        inks = [(220, 60, 48), (47, 108, 196), (248, 198, 40), (26, 112, 108), (244, 122, 170), (42, 42, 48)]
        for i in range(4):
            for j in range(3):
                x, y = i / 4 + .012, j / 3 + .015
                news = (i + j) % 3 == 0
                c = inks[int(rng.integers(6))]
                box(x, y, x + .225, y + .3, (246, 242, 230) if news else c)
                box(x, y, x + .225, y + .07, c if news else (250, 246, 236))
                if news:
                    box(x + .02, y + .1, x + .115, y + .2, (150, 150, 150))
                    for q in range(5):
                        box(x + .13, y + .1 + q * .022, x + .205, y + .108 + q * .022, (120, 120, 120))
                    for q in range(3):
                        box(x + .02, y + .225 + q * .022, x + .205, y + .233 + q * .022, (120, 120, 120))
                else:
                    d.ellipse([(x + .06) * W, (y + .11) * H, (x + .17) * W, (y + .24) * H], fill=inks[int(rng.integers(6))])
    elif name == 'kilim':
        red, cream, navy, gold = (168, 44, 36), (240, 222, 186), (34, 52, 92), (224, 160, 52)
        box(0, 0, 1, 1, red)
        for y0, c in ((0, navy), (.06, gold), (.09, red), (.91, gold), (.94, navy)):
            box(0, y0, 1, y0 + .06, c)
        for i in range(4):
            cx, cy = (i + .5) / 4, .5
            for r, c in ((.36, cream), (.29, navy), (.2, gold), (.1, red)):
                d.polygon([((cx - r * .34) * W, cy * H), (cx * W, (cy - r) * H), ((cx + r * .34) * W, cy * H), (cx * W, (cy + r) * H)], fill=c)
            for y in (.18, .82):
                d.polygon([((cx - .05) * W + W / 8, y * H), (cx * W + W / 8, (y - .06) * H), ((cx + .05) * W + W / 8, y * H), (cx * W + W / 8, (y + .06) * H)], fill=cream)
    elif name == 'scarf':  # black and white, four scarf patterns side by side
        for i in range(4):
            x = i / 4
            box(x, 0, x + .25, 1, (244, 240, 230))
            for q in range(10):
                if i == 0:
                    box(x, q * .1, x + .25, q * .1 + .05, (32, 32, 36))
                elif i == 1:
                    box(x, q * .1, x + .25, q * .1 + .075, (32, 32, 36))
                elif i == 2:
                    box(x, q * .2, x + .25, q * .2 + .1, (32, 32, 36))
            if i == 3:
                box(x, 0, x + .125, 1, (32, 32, 36))
            box(x, 0, x + .25, .03, (150, 146, 138))
    elif name == 'chess':
        box(0, 0, 1, 1, (230, 220, 198))
        for i in range(8):
            for j in range(8):
                if (i + j) % 2:
                    box(.06 + i * .11, .06 + j * .11, .06 + i * .11 + .108, .06 + j * .11 + .108, (62, 54, 50))
    elif name == 'tickets':
        box(0, 0, 1, 1, (120, 74, 40))
        for i in range(4):
            for j in range(5):
                x, y = i / 4 + .02, j / 5 + .02
                box(x, y, x + .21, y + .16, [(250, 214, 90), (242, 150, 150), (150, 206, 232), (190, 224, 160)][(i * 3 + j) % 4])
                box(x + .02, y + .03, x + .19, y + .06, (190, 40, 34))
                box(x + .05, y + .09, x + .16, y + .13, (70, 70, 80))
    return im.resize((w, h), Image.LANCZOS)


def textures(glb):
    col, glow = glb.image('kit_palette').convert('RGBA'), glb.image('kit_palette_emit').convert('RGB')
    x0, top = BLOCK[0], AH - BLOCK[1]
    col.paste((150, 142, 132, 255), (x0, top - 512, x0 + 512, top))
    for fn, (x, y, n) in ((slab, STONES['slab']), (sett, STONES['sett'])):
        im = Image.fromarray((fn(n)[::-1] * 255).round().astype(np.uint8))
        col.paste(im, (x, AH - y - n))
    for text, (x, y, w, ground, ink) in WORDS.items():
        im = board((w, 48), text, *(tuple(int(v) for v in rgb(c) * 255) for c in (ground, ink)))
        at = (x0 + x, top - y - 48)
        col.paste(im, at)
        glow.paste(im.point(lambda v: v * .55), at)
    for name, (x, y, w, h) in ART.items():
        col.paste(art(name, w, h), (x0 + x, top - y - h))
    glb.set_image('kit_palette', col, 92)
    glb.set_image('kit_palette_emit', glow)


# ---- geometry
def add(a, b, k=1.):
    return a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k


def sub(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def unit(a):
    n = math.sqrt(dot(a, a)) or 1.
    return a[0] / n, a[1] / n, a[2] / n


def newell(pts):
    n = [0., 0., 0.]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return tuple(n)


def centre(pts):
    return tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))


class G:
    """Polygon list: (points, uvs, tint, material, smoothing group)."""

    def __init__(s, grime=0.):
        s.f, s.groups, s.grime = [], 0, grime  # grime: how much darker the foot of the module is

    def push(s, pts, uvs, shade=1., mat='M_kit', group=0):
        s.f.append(([tuple(map(float, p)) for p in pts], uvs, (shade,) * 3 if isinstance(shade, (int, float)) else shade, mat, group))

    def uv(s, sw, p, z0, z1):
        i = CELLS.index(sw)
        t = min(max(.12 + .76 * (p[2] - z0) / (z1 - z0) if z1 - z0 > 1e-6 else .5, 0), 1)
        w = 4 * abs((h := (p[0] * .41 + p[1] * .29 + p[2] * .13) / 3) - math.floor(h + .5)) - 1
        return (i % 16 * 32 + 16 + w * 9.6) / AW, (i // 16 * 128 + 3 + t * 122) / AH

    def face(s, pts, sw, out=None, zr=None, shade=1., group=0):
        """A flat polygon in a palette colour, turned towards `out`."""
        pts = [tuple(p) for p in pts]
        if out is not None and dot(newell(pts), out) < 0:
            pts.reverse()
        z0, z1 = zr or (min(p[2] for p in pts), max(p[2] for p in pts))
        s.push(pts, [s.uv(sw, p, z0, z1) for p in pts], shade, 'M_kit', group)

    def quad(s, pts, rect, out, shade=1., mat='M_kit', both=False):
        """A textured quad: bottom left, bottom right, top right, top left as seen from `out`."""
        u0, v0, u1, v1 = rect
        uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        if dot(newell(pts), out) < 0:
            pts, uv = pts[::-1], uv[::-1]
        s.push(pts, uv, shade, mat)
        if both:
            s.push(pts[::-1], uv[::-1], shade * .85, mat)

    def panel(s, c, right, w, h, rect, up=(0, 0, 1), mat='M_kit', both=False):
        r, u = unit(right), unit(up)
        at = lambda a, b: add(add(c, r, a * w / 2), u, b * h / 2)
        s.quad([at(-1, -1), at(1, -1), at(1, 1), at(-1, 1)], rect, cross(r, u), mat=mat, both=both)

    def solid(s, r0, r1, sw, zr=None, group=0, caps=(1, 1), shade=1.):
        """The hull between two rings of equally many points."""
        c = centre(r0 + r1)
        zr = zr or (min(p[2] for p in r0 + r1), max(p[2] for p in r0 + r1))
        for i in range(len(r0)):
            j = (i + 1) % len(r0)
            pts = [r0[i], r0[j], r1[j], r1[i]]
            s.face(pts, sw, sub(centre(pts), c), zr, shade, group)
        for ring, on in zip((r0, r1), caps):
            if on:
                s.face(ring, sw, sub(centre(ring), c), zr, shade)

    def box(s, x0, x1, y0, y1, z0, z1, sw, c=0., bottom=False, shade=1.):
        """A box, its upper edges chamfered by c."""
        ring = lambda i, z: [(x0 + i, y0 + i, z), (x1 - i, y0 + i, z), (x1 - i, y1 - i, z), (x0 + i, y1 - i, z)]
        zr = z0, z1
        s.solid(ring(0, z0), ring(0, z1 - c), sw, zr, 0, (bottom, not c), shade)
        if c:
            s.solid(ring(0, z1 - c), ring(c, z1), sw, zr, 0, (0, 1), shade)

    def lathe(s, x, y, profile, n, sw, soft=False, rot=0., zr=None, sx=1.):
        """A profile of (radius, z) turned around the vertical through (x, y); sw one colour or one per band."""
        rings = [[(x + r * sx * math.cos(rot + 2 * math.pi * i / n), y + r * math.sin(rot + 2 * math.pi * i / n), z) for i in range(n)] for r, z in profile]
        s.groups += 1
        zr = zr or (min(z for _, z in profile), max(z for _, z in profile))
        for k, (a, b) in enumerate(zip(rings, rings[1:])):
            (r0, z0), (r1, z1) = profile[k:k + 2]
            for i in range(n):
                j = (i + 1) % n
                pts = [a[i], a[j], b[j], b[i]]
                pts = [p for q, p in enumerate(pts) if p != pts[q - 1]]
                if len(pts) < 3:
                    continue
                m = rot + 2 * math.pi * (i + .5) / n
                out = ((z1 - z0) * math.cos(m), (z1 - z0) * math.sin(m), r0 - r1)
                s.face(pts, sw if isinstance(sw, str) else sw[k], out, zr, 1., s.groups if soft else 0)

    def cyl(s, x, y, z0, z1, r, n, sw, r1=None, soft=True, cap=True):
        r1 = r if r1 is None else r1
        s.lathe(x, y, [(r, z0), (r1, z1)], n, sw, soft)
        if cap and r1 > 0:
            s.face([(x + r1 * math.cos(2 * math.pi * i / n), y + r1 * math.sin(2 * math.pi * i / n), z1) for i in range(n)], sw, (0, 0, 1), (z0, z1))

    def ball(s, c, r, n, rings, sw, sz=1., sx=1., low=0.):
        """An ellipsoid, or its part above the share `low` of its height (domes)."""
        a = [math.acos(1 - 2 * (low + (1 - low) * k / rings)) if low else math.pi * k / rings for k in range(rings + 1)]
        s.lathe(c[0], c[1], [(max(r * math.sin(t), 0) if 1e-6 < t < math.pi - 1e-6 else 0, c[2] - r * sz * math.cos(t)) for t in a], n, sw, True, sx=sx)

    def beam(s, a, b, w, sw, d=None):
        ax = unit(sub(b, a))
        u = unit(cross(ax, (0, 0, 1) if abs(ax[2]) < .9 else (1, 0, 0)))
        v = cross(ax, u)
        d = w if d is None else d
        ring = lambda p: [add(add(p, u, i * w / 2), v, j * d / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        s.solid(ring(a), ring(b), sw)

    def line(s, pts, w, sw):
        for a, b in zip(pts, pts[1:]):
            s.beam(a, b, w, sw)

    def shadow(s, x, y, rx, ry, k=1., z=.012):
        s.quad([(x - rx, y - ry, z), (x + rx, y - ry, z), (x + rx, y + ry, z), (x - rx, y + ry, z)], card('blob'), (0, 0, 1), k, 'M_shadow')

    def merge(s, o, x=0., y=0., yaw=0., k=1., z=0.):
        c, n = math.cos(yaw), math.sin(yaw)
        for pts, uv, shade, mat, g in o.f:
            s.f.append(([(x + k * (p[0] * c - p[1] * n), y + k * (p[0] * n + p[1] * c), z + k * p[2]) for p in pts], uv, shade, mat, g and g + s.groups))
        s.groups += o.groups

    def meshes(s):
        """One Mesh per material in glTF space."""
        soft = {}
        normals = [unit(newell(f[0])) for f in s.f]
        for (pts, _, _, _, g), n in zip(s.f, normals):
            for p in pts if g else ():
                k = g, round(p[0], 4), round(p[1], 4), round(p[2], 4)
                soft[k] = add(soft.get(k, (0, 0, 0)), n)
        rows = {}
        for (pts, uv, shade, mat, g), n in zip(s.f, normals):
            corner = []
            for p, t in zip(pts, uv):
                m = unit(soft[g, round(p[0], 4), round(p[1], 4), round(p[2], 4)]) if g else n
                d = 1 - s.grime * (1 - min(max(p[2] / .5, 0), 1)) if mat == 'M_kit' else 1
                corner.append((p[0], p[2], -p[1], m[0], m[2], -m[1], t[0], 1 - t[1], *(min(c * d, 1) for c in shade), 1))
            rows.setdefault(mat, []).extend([corner[0], corner[i], corner[i + 1]] for i in range(1, len(corner) - 1))
        return [Mesh.of_soup(np.array(t), mat) for mat, t in rows.items()]


def rect(x, y, w, h, pad=1.):
    return (x + pad) / AW, (y + pad) / AH, (x + w - pad) / AW, (y + h - pad) / AH


def card(name):
    return rect(*CARDS[name])


def picture(name):
    x, y, w, h = ART[name]
    return rect(BLOCK[0] + x, BLOCK[1] + y, w, h)


def part(r, u0, u1, v0=0., v1=1.):
    return r[0] + (r[2] - r[0]) * u0, r[1] + (r[3] - r[1]) * v0, r[0] + (r[2] - r[0]) * u1, r[1] + (r[3] - r[1]) * v1


def word(g, text, c, right, w, h, up=(0, 0, 1), both=False):
    """A lettered board: the kit's sign atlas where it has the word, this pass's own block otherwise."""
    if text in SIGNS:
        i = SIGNS[text]
        x, y = i % 2 * 512 / 1024, (640 + i // 2 * 48) / 1024
        g.panel(c, right, w, h, (x + .004, y + .003, x + .496, y + 45 / 1024), up, 'M_signs', both)
    else:
        x, y, n = WORDS[text][:3]
        g.panel(c, right, w, h, rect(BLOCK[0] + x, BLOCK[1] + y, n, 48), up, 'M_kit', both)


def icon(g, i, c, right, w, h):
    x, y = i % 4 * 256 / 1024, i // 4 * 160 / 1024
    g.panel(c, right, w, h, (x + .012, y + .012, x + .238, y + .144), mat='M_signs')


# ---- parts
def awning(g, x0, x1, y0, y1, z0, z1, n, a, b, drop=.2):
    """Striped canvas from the wall (y1, z1) out to (y0, z0), with a cut valance."""
    for i in range(n):
        xa, xb = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        c = (a, b)[i % 2]
        q = [(xa, y0, z0), (xb, y0, z0), (xb, y1, z1), (xa, y1, z1)]
        g.face(q, c, (0, -.3, 1), (z0 - .4, z1))
        g.face(q, c, (0, .3, -1), (z0 - .4, z1), .62)
        v = [(xa, y0, z0), (xb, y0, z0), (xb, y0, z0 - drop * .75), ((xa + xb) / 2, y0, z0 - drop), (xa, y0, z0 - drop * .75)]
        g.face(v, c, (0, -1, 0), (z0 - .4, z1))


def canopy(g, r, ze, zt, n, a, b, drop=.18):
    """Parasol cloth with a valance."""
    for i in range(n):
        t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p, q = ((r * math.cos(t), r * math.sin(t), ze) for t in (t0, t1))
        c, m = (a, b)[i % 2], (math.cos((t0 + t1) / 2), math.sin((t0 + t1) / 2), 0)
        g.face([p, q, (0, 0, zt)], c, (0, 0, 1), (ze - .3, zt))
        g.face([p, q, (0, 0, zt - .02)], c, (0, 0, -1), (ze - .3, zt), .6)
        g.face([p, q, (q[0], q[1], ze - drop), (p[0], p[1], ze - drop)], c, m, (ze - .3, zt))
    g.cyl(0, 0, zt, zt + .14, .05, 5, 'wood_light', 0)


def blob(g, x, y, z, r, sw, k=.8, n=6):
    """A clipped tuft: the low dome the monument's bed is planted with."""
    g.lathe(x, y, [(r, z + r * k * .2), (r * .66, z + r * k * .9), (0, z + r * k * 1.12)], n, sw, False, rot=x * 7 + y * 3, zr=(z - r * .3, z + r * k * 1.12))


def bird(g, x, y, yaw, sw, peck):
    b = G()
    b.ball((0, 0, .12), .06, 6, 3, sw, 1., 1.75)
    h = (.125, 0, .07) if peck else (.1, 0, .215)
    if not peck:
        b.lathe(.075, 0, [(.045, .13), (.026, .2)], 5, 'teal_dark')
    b.ball(h, .036, 5, 2, 'metal' if sw == 'steel' else sw)
    b.solid([add(h, q) for q in ((.03, -.01, 0), (.03, .01, 0), (.03, 0, .014))], [add(h, (.065, 0, -.008))] * 3, 'bread', caps=(0, 0))
    b.solid([(-.08, -.03, .13), (-.08, .03, .13), (-.08, 0, .1)], [(-.19, -.035, .1), (-.19, .035, .1), (-.19, 0, .09)], 'metal')
    for s in (-1, 1):
        b.lathe(.005, s * .022, [(.008, 0), (.008, .08)], 3, 'red')
    g.merge(b, x, y, yaw)


# ---- modules
def kiosk(w, d, body, trim, sill=1.0, head=2.05, top=2.4, grime=.25):
    """A small booth: plinth, panelled foot, glazed opening on the front and both sides, corner posts, cornice."""
    g = G(grime)
    x, y = w / 2, d / 2
    g.box(-x - .06, x + .06, -y - .06, y + .06, 0, .12, 'stone_light', .03)
    g.box(-x, x, -y, y, .12, sill, body)
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.box(*sorted((sx * x, sx * (x - .1))), *sorted((sy * y, sy * (y - .1))), sill, top, trim)
    n = max(2, round(w / .65))
    for i in range(n):  # raised panels on the foot
        a = -x + .08 + (w - .16) * i / n
        g.box(a + .05, a + (w - .16) / n - .05, -y - .025, -y, .24, sill - .14, trim)
    for s in (-1, 1):
        g.box(*sorted((s * x, s * (x + .025))), -y + .14, y - .14, .24, sill - .14, trim)
    g.box(-x - .05, x + .05, -y - .22, -y + .06, sill, sill + .06, 'wood_light', .015, True)  # counter
    g.box(-x, x, -y, y, head, top, trim, bottom=True)
    g.box(-x, x, y - .08, y, sill, head, body)
    g.quad([(-x + .1, y - .1, sill), (x - .1, y - .1, sill), (x - .1, y - .1, head), (-x + .1, y - .1, head)], card('int_shop'), (0, -1, 0))
    g.face([(-x, -y, sill + .01), (x, -y, sill + .01), (x, y, sill + .01), (-x, y, sill + .01)], 'wood_mid', (0, 0, 1), shade=.7)
    for s in (-1, 1):
        g.face([(s * (x - .04), -y + .1, sill), (s * (x - .04), y - .1, sill), (s * (x - .04), y - .1, head), (s * (x - .04), -y + .1, head)], 'shopGlass', (s, 0, 0))
        g.box(*sorted((s * x, s * (x - .06))), -.03, .03, sill, head, trim)
    g.shadow(0, 0, x + .55, y + .6)
    return g


def hip(g, x, y, z, h, sw, over=.28, flat=.25):
    lo = [(-x - over, -y - over, z), (x + over, -y - over, z), (x + over, y + over, z), (-x - over, y + over, z)]
    up = [(p[0] * flat, p[1] * flat, z + h) for p in lo]
    low = [(p[0], p[1], z - .09) for p in lo]
    g.solid(low, lo, 'trim', caps=(1, 0))
    g.solid(lo, up, sw, caps=(0, 1))


def bufe():
    g = kiosk(2.7, 2.0, 'teal_dark', 'trim')
    x, y = 1.35, 1.
    g.box(-x - .14, x + .14, -y - .14, y + .14, 2.4, 2.54, 'orange', .04, True)
    awning(g, -x, x, -y - .75, -y, 2.1, 2.36, 7, 'orange', 'awn_white')
    for s in (-1, 1):
        g.box(-x + .15, x - .15, *sorted((s * (y + .02), s * (y - .05))), 2.54, 2.98, 'wood_dark', .02)
        word(g, 'BÜFE', (0, s * (y + .03), 2.76), (-s, 0, 0), 2.1, .36)
        icon(g, (3, 14)[s > 0], (s * (x + .03), .1, .62), (0, s, 0), .8, .5)
    for i, c in enumerate(('red', 'yellow', 'green', 'blue', 'orange', 'pink', 'yellow', 'red')):  # sweets and crisps
        a = -1.15 + i * .2
        g.box(a, a + .16, -1.16, -.98, 1.06, 1.2 + .07 * (i % 3), c)
    for i in range(6):  # bottles on the upper shelf
        g.cyl(.55 + i * .11, -1.08, 1.06, 1.3, .035, 5, ('green', 'orange', 'sea')[i % 3], .02)
    g.box(-1.0, -.2, -y - .02, -y + .05, 1.98, 2.06, 'wood_mid')
    for i in range(5):  # crisp bags on a string
        g.box(-.95 + i * .15, -.84 + i * .15, -y - .03, -y, 1.72, 1.96, ('red', 'yellow', 'green', 'flower_pink', 'blue')[i])
    return g


def gazete():
    g = kiosk(2.2, 1.7, 'green_dark', 'green_dark')
    x, y = 1.1, .85
    hip(g, x, y, 2.45, .5, 'green_dark')
    g.lathe(0, 0, [(.1, 2.95), (.05, 3.05), (.09, 3.13), (0, 3.26)], 6, 'yellow')
    for s in (-1, 1):
        g.box(-.86, .86, *sorted((s * (y + .24), s * (y + .16))), 2.5, 2.86, 'wood_dark', .02, True)
        word(g, 'GAZETE', (0, s * (y + .25), 2.68), (-s, 0, 0), 1.62, .3)
    r = picture('covers')
    up = unit((0, .32, 1))
    g.solid([(-1.02, -y - .5, .3), (1.02, -y - .5, .3), (1.02, -y - .04, .3), (-1.02, -y - .04, .3)],
            [(-1.02, -y - .16, .95), (1.02, -y - .16, .95), (1.02, -y - .04, .95), (-1.02, -y - .04, .95)], 'wood_mid')
    g.panel((0, -y - .345, .625), (1, 0, 0), 1.96, .68, part(r, 0, 1, 0, .667), unit((0, .34, .65)))
    for s in (-1, 1):  # racks of magazines on both flanks and the back
        g.box(*sorted((s * x, s * (x + .1))), -y + .1, y - .1, .3, 1.95, 'wood_mid', bottom=True)
        g.panel((s * (x + .105), 0, 1.12), (0, s, 0), 1.44, 1.56, r)
    g.panel((0, y + .005, 1.3), (-1, 0, 0), 1.9, 1.3, r)
    for i in range(4):  # today's papers in piles on the counter
        g.box(-.95 + i * .36, -.65 + i * .36, -1.05, -.83, 1.06, 1.12 + .03 * (i % 2), 'fur_white')
    return g


def cay():
    """Tea house: timber booth, brass samovar on the counter, a stove pipe."""
    g = kiosk(3.2, 2.2, 'wood_mid', 'wood_dark', top=2.45)
    x, y = 1.6, 1.1
    hip(g, x, y, 2.5, .62, 'roof', .5, .3)
    g.cyl(1.0, .5, 2.7, 3.55, .07, 6, 'metal')
    g.lathe(1.0, .5, [(.15, 3.5), (.02, 3.66)], 6, 'metal')
    for s in (-1, 1):
        g.box(-1.0, 1.0, *sorted((s * (y + .52), s * (y + .45))), 2.42, 2.8, 'wood_dark', .02, True)
        word(g, 'ÇAY OCAĞI', (0, s * (y + .53), 2.61), (-s, 0, 0), 1.9, .3)
    g.lathe(.95, -1.12, [(.17, 1.06), (.17, 1.12), (.11, 1.16), (.17, 1.34), (.17, 1.5), (.08, 1.6), (.08, 1.64), (0, 1.66)], 8, 'yellow', True)
    g.ball((.95, -1.12, 1.74), .09, 6, 4, 'trim')
    g.beam((.95, -1.28, 1.3), (.95, -1.38, 1.26), .035, 'metal')
    g.box(-.5, .5, -1.3, -1.02, 1.06, 1.08, 'steel')
    for i in range(10):  # tulip glasses
        g.lathe(-.42 + i % 5 * .21, -1.23 + i // 5 * .14, [(.028, 1.08), (.02, 1.12), (.034, 1.18)], 5, 'flower_red')
        g.cyl(-.42 + i % 5 * .21, -1.23 + i // 5 * .14, 1.08, 1.085, .05, 6, 'white')
    for i in range(4):
        g.box(-1.45 + i * .2, -1.29 + i * .2, -1.28, -1.1, 1.06, 1.3, ('red', 'yellow', 'red', 'green')[i], .02)
    g.box(-1.62, -1.45, -.9, -.2, 1.2, 1.9, 'green_dark')
    return g


def balik():
    """Fish and bread from a boat-shaped cart."""
    g = G(.15)
    hull = lambda k, z, dx=0.: [((p[0] * k) + dx, p[1] * k, z) for p in ((-1.2, -.42), (.55, -.5), (1.1, -.28), (1.45, 0), (1.1, .28), (.55, .5), (-1.2, .42))]
    g.solid(hull(.74, .34), hull(1., .82), 'blue', (.2, 1.), caps=(1, 0))
    g.solid(hull(1.04, .82), hull(1.06, .94), 'white', (.5, 1.0), caps=(1, 0))
    g.solid(hull(1.06, .94), hull(1.0, .97), 'red', (.7, 1.0))
    g.solid([(p[0] * .8, p[1] * .8, .62) for p in hull(1., .62)], [(p[0] * .8, p[1] * .8, .655) for p in hull(1.06, .62)], 'yellow', caps=(0, 0))
    for s in (-1, 1):
        wheel(g, (-.5, s * .47, .33), .32, 'red')
    g.beam((-.5, -.47, .33), (-.5, .47, .33), .05, 'metal')
    g.beam((.75, 0, 0), (.75, 0, .4), .07, 'metal')
    g.box(-.55, .35, -.34, .34, .97, 1.1, 'metal')
    for i in range(6):  # grill bars and fish
        g.box(-.52 + i * .15, -.5 + i * .15, -.33, .33, 1.1, 1.115, 'steel')
    for i in range(8):
        cx, cy = -.42 + i % 4 * .2, -.17 + i // 4 * .32
        f = G()
        f.ball((0, 0, 0), .055, 6, 2, 'steel' if i % 3 else 'simit', .5, 2.4)
        f.solid([(-.1, 0, -.01), (-.1, 0, .012), (-.1, .004, 0)], [(-.18, -.05, 0), (-.18, .05, .012), (-.18, .05, 0)], 'metal', caps=(0, 0))
        g.merge(f, cx, cy, 1.5, z=1.135)
    for i in range(7):  # loaves
        g.ball((-1.02 + i % 2 * .2, -.27 + i // 2 * .17, 1.02 + .07 * (i % 2)), .09, 6, 3, 'bread', .75, 1.7)
    for i in range(5):
        g.ball((.62 + i % 3 * .13, -.1 + i // 3 * .16, 1.01), .055, 5, 3, 'yellow')
    for px in (-1.1, .95):
        for s in (-1, 1):
            g.beam((px, s * (.38 if px < 0 else .28), .95), (px, s * .46, 2.12), .04, 'white')
    for s in (-1, 1):
        for i in range(8):
            xa, xb = -1.35 + 2.6 * i / 8, -1.35 + 2.6 * (i + 1) / 8
            c = ('blue', 'awn_white')[i % 2]
            q = [(xa, 0, 2.42), (xb, 0, 2.42), (xb, s * .75, 2.1), (xa, s * .75, 2.1)]
            g.face(q, c, (0, s * .3, 1), (1.7, 2.5))
            g.face(q, c, (0, -s * .3, -1), (1.7, 2.5), .62)
            g.face([(xa, s * .75, 2.1), (xb, s * .75, 2.1), ((xa + xb) / 2, s * .75, 1.92)], c, (0, s, 0), (1.7, 2.5))
    g.box(-.98, .88, -.03, .03, 2.44, 2.82, 'wood_dark', .015)
    for s in (-1, 1):
        word(g, 'BALIK EKMEK', (-.05, s * .035, 2.63), (-s, 0, 0), 1.78, .28)
    g.shadow(.05, 0, 1.5, .75)
    return g


def wheel(g, c, r, sw, n=10):
    """A spoked cart wheel in the x-z plane."""
    at = lambda i, k, o: (c[0] + k * math.cos(2 * math.pi * i / n), c[1] + o, c[2] + k * math.sin(2 * math.pi * i / n))
    for i in range(n):
        m = (math.cos(2 * math.pi * (i + .5) / n), 0, math.sin(2 * math.pi * (i + .5) / n))
        for o in (-.03, .03):
            g.face([at(i, r, o), at(i + 1, r, o), at(i + 1, r - .07, o), at(i, r - .07, o)], sw, (0, o, 0), (0, 2 * r))
        g.face([at(i, r, -.03), at(i + 1, r, -.03), at(i + 1, r, .03), at(i, r, .03)], sw, m, (0, 2 * r))
    for i in range(3):
        a = math.pi * i / 3
        d = (r - .05) * math.cos(a), 0, (r - .05) * math.sin(a)
        g.beam(add(c, d), add(c, d, -1), .03, 'awn_white')


def cicek():
    """Flower seller: buckets of blooms on three steps under a parasol, cut foliage and wrapping paper on a table."""
    g = G(.12)
    for k in range(3):
        g.box(-1.35, 1.35, -.55 + k * .38, .6, k * .26, k * .26 + .26, 'wood_mid' if k % 2 else 'wood_light', .02)
    tone = 'flower_red flower_pink white flower_yel fabric_purple orange flower_pink flower_red'.split()
    for k in range(3):
        for i in range(6):
            x, y, z = -1.12 + i * .45 + (k % 2) * .03, -.37 + k * .38, k * .26 + .26
            c = tone[(i * 3 + k * 2) % 8]
            g.cyl(x, y, z, z + .26, .1, 5, ('steel', 'metal_light', 'green')[(i + k) % 3], .135, cap=False)
            g.lathe(x, y, [(.1, z + .24), (.2, z + .4)], 5, 'plant')
            blob(g, x, y, z + .36, .17, c, 1.15, 5)
    g.cyl(0, .78, 0, .1, .22, 8, 'concrete')
    p = G()
    p.cyl(0, 0, .1, 2.72, .03, 5, 'wood_light')
    canopy(p, 1.75, 2.28, 2.75, 8, 'flower_pink', 'awn_white')
    g.merge(p, 0, .3)
    g.box(1.5, 2.1, -.5, .3, .62, .68, 'wood_light', .015, True)
    for a in (1.54, 2.06):
        for b in (-.46, .26):
            g.beam((a, b, 0), (a, b, .62), .05, 'wood_mid')
    for i in range(3):  # bouquets waiting on the table
        g.lathe(1.66 + .17 * i, -.2 + .17 * (i % 2), [(.03, .68), (.1, .92)], 6, ('fur_white', 'pink', 'sky')[i])
        blob(g, 1.66 + .17 * i, -.2 + .17 * (i % 2), .9, .11, tone[i * 2], 1., 5)
    word(g, 'ÇİÇEKÇİ', (0, -.575, .14), (1, 0, 0), 1.5, .2)
    g.shadow(.2, .05, 1.9, .95)
    return g


def piyango():
    """Lottery seller: ticket board, a small table, a yellow parasol and his stool."""
    g = G(.12)
    g.box(-.55, .55, -.25, .25, .7, .75, 'yellow', .015, True)
    g.box(-.5, .5, -.22, .22, .1, .7, 'blue')
    word(g, 'PİYANGO', (0, -.225, .42), (1, 0, 0), .96, .24)
    g.box(-.5, .5, .1, .15, .75, 1.55, 'wood_dark', .01)
    g.panel((0, .095, 1.15), (1, 0, 0), .94, .74, picture('tickets'))
    g.panel((0, .155, 1.15), (-1, 0, 0), .94, .74, picture('tickets'))
    for i in range(3):
        g.box(-.42 + i * .24, -.24 + i * .24, -.18, .02, .75, .78 + .02 * i, ('fur_white', 'pink', 'mint')[i])
    p = G()
    p.cyl(0, 0, 0, .08, .2, 8, 'concrete')
    p.cyl(0, 0, .08, 2.5, .025, 5, 'steel')
    canopy(p, 1.15, 2.1, 2.5, 8, 'yellow', 'blue', .15)
    g.merge(p, .15, .42)
    g.cyl(-.35, .75, .4, .45, .17, 8, 'red')
    for i in range(3):
        a = i * 2.09
        g.beam((-.35 + .13 * math.cos(a), .75 + .13 * math.sin(a), 0), (-.35 + .08 * math.cos(a), .75 + .08 * math.sin(a), .4), .03, 'wood_mid')
    g.shadow(0, .15, .95, .8)
    return g


def stall(top, w=2.6, d=1.15):
    g = G(.1)
    for x in (-w / 2, w / 2):
        for y, z in ((-d / 2, 2.2), (d / 2, 2.5)):
            g.beam((x, y, 0), (x, y, z), .05, 'wood_mid')
    g.box(-w / 2, w / 2, -d / 2, d / 2, .72, .8, 'wood_light', .015, True)
    g.face([(-w / 2, -d / 2 - .01, .74), (w / 2, -d / 2 - .01, .74), (w / 2, -d / 2 - .01, .12), (-w / 2, -d / 2 - .01, .12)], top[0], (0, -1, 0))
    awning(g, -w / 2 - .12, w / 2 + .12, -d / 2 - .4, d / 2 + .1, 2.14, 2.52, 8, *top)
    g.shadow(0, 0, w / 2 + .4, d / 2 + .5, .9)
    return g


def atki():
    """Scarves and woolly hats in the neighbourhood's black and white."""
    g = stall(('black', 'awn_white'))
    r = picture('scarf')
    g.beam((-1.3, -.56, 1.98), (1.3, -.56, 1.98), .03, 'wood_dark')
    g.beam((-1.3, .5, 2.2), (1.3, .5, 2.2), .03, 'wood_dark')
    for i in range(9):
        x = -1.16 + i * .29
        h = .72 + .1 * (i % 3)
        g.panel((x, .5, 2.2 - h / 2), (1, 0, 0), .24, h, part(r, i % 4 / 4 + .01, i % 4 / 4 + .24), both=True)
    for i in (0, 1, 7, 8):
        g.panel((-1.16 + i * .29, -.56, 1.98 - .27), (1, 0, 0), .22, .54, part(r, (i + 1) % 4 / 4 + .01, (i + 1) % 4 / 4 + .24, 0, .75), both=True)
    for i in range(6):  # folded piles
        x = -1.05 + i * .42
        for k in range(3):
            g.box(x - .16, x + .16, -.42, -.1, .8 + k * .06, .855 + k * .06, ('black', 'fur_white')[(i + k) % 2], .012)
    for i in range(6):  # hats
        x = -1.05 + i * .42
        g.lathe(x, .12, [(.12, .8), (.125, .87), (.08, .98), (0, 1.02)], 7, ('fur_white', 'black', 'black')[:3] if i % 2 else ('black', 'fur_white', 'fur_white'))
        g.ball((x, .12, 1.04), .035, 5, 3, 'fur_white' if i % 2 else 'black')
    return g


def kitap():
    """Second-hand books: open boxes of spines, covers propped up behind."""
    g = stall(('oxblood', 'awn_white'))
    r = picture('covers')
    g.box(-1.0, 1.0, -.645, -.605, 1.92, 2.2, 'wood_dark', .01, True)
    word(g, 'KİTAP', (0, -.65, 2.06), (1, 0, 0), 1.5, .24)
    inks = 'oxblood teal_dark mustard green_dark blue trim roof_dark cream'.split()
    for i in range(3):
        a = -1.24 + i * .84
        for y0, y1, x0, x1 in ((-.5, -.47, a, a + .78), (-.14, -.11, a, a + .78), (-.5, -.11, a, a + .03), (-.5, -.11, a + .75, a + .78)):
            g.box(x0, x1, y0, y1, .8, .97, 'wood_mid')
        x = a + .05
        k = 0
        while x < a + .7:
            t = .035 + .012 * ((k * 5 + i) % 3)
            g.box(x, x + t, -.45, -.16, .8, 1.0 + .03 * ((k * 7 + i) % 3), inks[(k * 3 + i) % 8])
            x += t + .004
            k += 1
    g.panel((0, .32, 1.18), (1, 0, 0), 2.4, .66, part(r, 0, 1, 0, .667), unit((0, .35, 1)), both=True)
    for i in range(4):
        g.box(-1.0 + i * .55, -.62 + i * .55, 0, .22, .8, .84 + .05 * (i % 3 + 1), inks[i * 2], .008)
    return g


def tulip(g, x, y, z, sw, h=.26, r=.085):
    """A closed bloom, chunky enough to read from a car."""
    g.lathe(x, y, [(0, z), (r, z + h * .42), (0, z + h)], 4, sw, rot=x * 9 + y * 5, zr=(z - h, z + h))


def bed(length, width, tones, seed):
    """Raised bed: granite kerb, a mound of leaves, tulips in drifts of one colour each."""
    g = G(.2)
    x, y, c = length / 2, width / 2, .22
    for a, b, d, e in ((-x, x, -y, -y + c), (-x, x, y - c, y), (-x, -x + c, -y + c, y - c), (x - c, x, -y + c, y - c)):
        g.box(a, b, d, e, 0, .4, 'stone_light', .035)
    rng = np.random.default_rng(seed)
    n = 8
    rows = [[(-x + c + (2 * x - 2 * c) * i / (n - 1), v, z + (.05 * rng.random() if z > .4 else 0)) for v, z in ((-y + c, .34), (-y + c + .16, .47), (y - c - .16, .47), (y - c, .34))]
            for i in range(n)]
    for a, b in zip(rows, rows[1:]):
        for k in range(3):
            g.face([a[k], b[k], b[k + 1], a[k + 1]], 'plant' if k == 1 else 'plant_dark', (0, (-1, 0, 1)[k], 1), (.1, .55), 1 - .12 * rng.random())
    g.face(rows[0], 'plant_dark', (-1, 0, 0), (.1, .55))
    g.face(rows[-1], 'plant_dark', (1, 0, 0), (.1, .55))
    nx, ny = round((length - 2 * c) / .27), 4
    for i in range(nx):
        for j in range(ny):
            if (i * 3 + j * 5) % 7 == 0:
                continue
            u, v = (i + .5) / nx - .5, (j + .5) / ny - .5
            u, v = u * (length - 2 * c - .1) + .07 * (rng.random() - .5), v * (width - 2 * c - .12) + .07 * (rng.random() - .5)
            tulip(g, u, v, .44 + .05 * rng.random(), tones[int((i + (j if j < 2 else 3 - j) * 1.6) / nx * len(tones) * .92) % len(tones)])
    g.shadow(0, 0, x + .35, y + .35, .9)
    return g


def ring_bed(tones, r=2.1, n=12):
    """Round planter with a timber seat, open in the middle for a tree trunk."""
    g = G(.2)
    g.lathe(0, 0, [(r - .06, 0), (r - .06, .36), (r - .02, .4)], n, 'stone_light')
    g.lathe(0, 0, [(r + .06, .36), (r + .06, .43), (r + .03, .455), (r - .42, .455), (r - .42, .3)], n, ('wood_light', 'wood_light', 'wood_light', 'wood_mid'))
    for i in range(n):  # gaps between the seat's boards
        a = 2 * math.pi * i / n
        p = lambda k, o: (k * math.cos(a) - o * math.sin(a), k * math.sin(a) + o * math.cos(a), .459)
        g.face([p(r - .42, -.012), p(r + .05, -.012), p(r + .05, .012), p(r - .42, .012)], 'wood_dark', (0, 0, 1))
    g.lathe(0, 0, [(r - .41, .34), (r - .56, .49), (r - .98, .51), (0, .4)], n, ('plant_dark', 'plant', 'wood_dark'), zr=(.1, .55))
    for m, rad, c in ((24, r - .6, tones[0]), (17, r - .86, tones[1])):
        for i in range(m):
            a = 2 * math.pi * (i + (.5 if m < 20 else 0)) / m
            tulip(g, rad * math.cos(a), rad * math.sin(a), .45 + .04 * (i * 7 % 3) / 2, c)
    g.shadow(0, 0, r + .45, r + .45, .9)
    return g


def hedge(length=2.4, w=.62, h=.78):
    """Clipped box hedge on a kerb."""
    g = G(.3)
    g.box(-length / 2, length / 2, -w / 2, w / 2, 0, .16, 'stone_light', .03)
    rng = np.random.default_rng(3)
    n = 7
    prof = ((-w / 2 + .07, .12), (-w / 2 + .03, .5), (-w / 2 + .1, h), (w / 2 - .1, h), (w / 2 - .03, .5), (w / 2 - .07, .12))
    rows = []
    for i in range(n):
        x = (-1 + 2 * i / (n - 1)) * (length / 2 - .05)
        end = i in (0, n - 1)
        rows.append([(x + (0 if end else .06 * (rng.random() - .5)), y + .05 * (rng.random() - .5), z + (.06 * (rng.random() - .5) if z > .2 else 0)) for y, z in prof])
    for a, b in zip(rows, rows[1:]):
        for j in range(5):
            m = (0, prof[j][0] + prof[j + 1][0], prof[j][1] + prof[j + 1][1] - .8)
            for tri in ([a[j], b[j], b[j + 1]], [a[j], b[j + 1], a[j + 1]]):
                g.face(tri, 'plant_dark' if j in (0, 4) else 'plant', m, (0, h), 1. - .1 * rng.random())
    for row, s in ((rows[0], -1), (rows[-1], 1)):
        g.face(row, 'plant_dark', (s, 0, 0), (0, h))
    g.shadow(0, 0, length / 2 + .25, w / 2 + .25, .9)
    return g


def grate():
    g = G()
    g.box(-.95, .95, -.95, .95, 0, .016, 'metal')
    g.quad([(-.93, -.93, .018), (.93, -.93, .018), (.93, .93, .018), (-.93, .93, .018)], picture('grate'), (0, 0, 1))
    return g


def chess():
    """Stone chess table with two stools."""
    g = G(.2)
    g.lathe(0, 0, [(.3, 0), (.3, .06), (.14, .12), (.12, .56), (.26, .66)], 8, 'stone_light')
    g.box(-.42, .42, -.42, .42, .66, .75, 'stone_light', .02, True)
    g.quad([(-.34, -.34, .753), (.34, -.34, .753), (.34, .34, .753), (-.34, .34, .753)], picture('chess'), (0, 0, 1))
    for i, (a, b) in enumerate(((-3, -2), (-1, -3), (2, -3), (3, -2), (1, 0), (-2, 1), (0, 2), (-3, 3), (3, 3))):
        g.lathe(a * .083 + .04, b * .083, [(.028, .753), (.012, .81), (.02, .82 + .02 * (i % 3)), (0, .84 + .02 * (i % 3))], 4, 'white' if b > 0 else 'wood_dark')
    for s in (-1, 1):
        g.lathe(0, s * .78, [(.2, 0), (.2, .05), (.13, .1), (.13, .36), (.21, .42), (.21, .46), (.17, .48), (0, .48)], 8, 'stone_light')
        g.shadow(0, s * .78, .32, .32, .8)
    g.shadow(0, 0, .6, .6)
    return g


def nargile():
    g = G()
    g.lathe(0, 0, [(.1, 0), (.12, .06), (.11, .16), (.045, .26), (.05, .28)], 8, 'fabric_blue', True)
    g.lathe(0, 0, [(.05, .28), (.03, .31), (.022, .42), (.05, .47), (.022, .52), (.02, .66), (.035, .69)], 6, 'yellow', True)
    g.lathe(0, 0, [(.1, .69), (.11, .7), (.02, .705)], 8, 'yellow')
    g.lathe(0, 0, [(.03, .70), (.05, .77), (0, .775)], 6, 'pot')
    g.ball((0, 0, .785), .03, 5, 3, 'red', .5)
    g.line([(.05, 0, .5), (.2, .05, .52), (.34, .02, .32), (.36, -.12, .08), (.22, -.3, .03), (-.02, -.36, .03), (-.2, -.3, .1)], .026, 'oxblood')
    g.beam((-.2, -.3, .1), (-.32, -.24, .2), .02, 'yellow')
    g.shadow(0, 0, .26, .26)
    return g


def sedir():
    """Low divan with a kilim and bolsters."""
    g = G(.2)
    for x in (-.86, .86):
        for y in (-.3, .3):
            g.box(x - .05, x + .05, y - .05, y + .05, 0, .3, 'wood_dark')
    g.box(-.95, .95, -.38, .38, .24, .34, 'wood_mid', .015, True)
    g.box(-.93, .93, -.36, .36, .34, .43, 'oxblood', .03)
    k = picture('kilim')
    g.quad([(-.8, -.33, .433), (.8, -.33, .433), (.8, .33, .433), (-.8, .33, .433)], k, (0, 0, 1))
    g.quad([(-.8, -.383, .2), (.8, -.383, .2), (.8, -.383, .425), (-.8, -.383, .425)], part(k, 0, 1, 0, .4), (0, -1, 0))
    for i, c in enumerate(('teal_dark', 'mustard', 'red')):
        a = -.62 + i * .62
        g.solid([(a - .26, .2, .43), (a + .26, .2, .43), (a + .26, .36, .43), (a - .26, .36, .43)],
                [(a - .22, .31, .74), (a + .22, .31, .74), (a + .22, .4, .74), (a - .22, .4, .74)], c)
    g.shadow(0, 0, 1.15, .6)
    return g


def havuz():
    """Marble pool of an old tea garden: octagonal basin on a step, a bowl on a stem, thin jets."""
    g = G(.15)
    t = math.pi / 8
    g.lathe(0, 0, [(2.35, 0), (2.35, .12), (2.3, .15), (1.98, .15)], 8, 'stone', rot=t)
    g.lathe(0, 0, [(1.98, .15), (1.92, .22), (1.9, .46), (2.02, .54), (2.02, .6), (1.98, .63), (1.66, .63), (1.62, .6), (1.62, .3)], 8, 'stone_light', rot=t)
    for i in range(8):  # carved panel on every side
        a = 2 * math.pi * i / 8
        c, r = (1.79 * math.cos(a), 1.79 * math.sin(a), .34), (-math.sin(a), math.cos(a), 0)
        n = (math.cos(a), math.sin(a), 0)
        for w, h, o, sw in ((.98, .2, .012, 'stone'), (.8, .1, .02, 'stone_light')):
            p = lambda u, v: add(add(add(c, r, u * w / 2), (0, 0, 1), v * h / 2), n, o)
            g.face([p(-1, -1), p(1, -1), p(1, 1), p(-1, 1)], sw, n)
    g.face([(1.64 * math.cos(t + 2 * math.pi * i / 8), 1.64 * math.sin(t + 2 * math.pi * i / 8), .5) for i in range(8)], 'sea', (0, 0, 1), (.2, .6))
    g.lathe(0, 0, [(.34, .4), (.34, .56), (.16, .66), (.12, .9), (.2, 1.02), (.62, 1.14), (.66, 1.2), (.58, 1.2), (.1, 1.12)], 8, 'stone_light')
    g.lathe(0, 0, [(.56, 1.18), (0, 1.18)], 8, 'sea')
    g.lathe(0, 0, [(.08, 1.12), (.06, 1.4), (.24, 1.5), (.26, 1.54), (0, 1.54)], 8, 'stone_light')
    g.lathe(0, 0, [(.03, 1.54), (.015, 2.05), (0, 2.12)], 4, 'white')
    for i in range(8):  # jets: from the upper bowl to the lower, from the lower to the basin
        a = 2 * math.pi * i / 8
        for r0, z0, r1, z1 in ((.25, 1.54, .45, 1.2), (.64, 1.2, 1.15, .5)):
            p = [((r0 + (r1 - r0) * q) * math.cos(a), (r0 + (r1 - r0) * q) * math.sin(a), z0 + .1 * math.sin(math.pi * q) - (z0 - z1) * q * q) for q in (0, .4, .75, 1)]
            o = (-math.sin(a) * .02, math.cos(a) * .02, 0)
            for u, v in zip(p, p[1:]):
                q = [add(u, o), add(u, o, -1), add(v, o, -1), add(v, o)]
                g.face(q, 'white', (math.cos(a), math.sin(a), .5))
                g.face(q, 'white', (-math.cos(a), -math.sin(a), -.5))
    g.shadow(0, 0, 2.75, 2.75, .8)
    return g


def gunes():
    """Sundial: a marble table on a fluted stem with a bronze gnomon."""
    g = G(.15)
    g.box(-.5, .5, -.5, .5, 0, .16, 'stone', .03)
    g.lathe(0, 0, [(.32, .16), (.32, .22), (.2, .3), (.17, .8), (.27, .92)], 8, 'stone_light')
    g.lathe(0, 0, [(.27, .92), (.52, .95), (.55, .98), (.55, 1.04), (.52, 1.07), (0, 1.07)], 16, 'stone_light')
    for i in range(13):
        a = math.pi * i / 12
        c, n = math.cos(a), math.sin(a)
        p = lambda r, o: (r * c - o * n, r * n + o * c - .06, 1.074)
        g.face([p(.3 if i % 3 else .22, -.008), p(.46, -.008), p(.46, .008), p(.3 if i % 3 else .22, .008)], 'wood_dark', (0, 0, 1))
    g.solid([(-.012, -.08, 1.07), (.012, -.08, 1.07), (.012, .3, 1.07), (-.012, .3, 1.07)], [(-.012, .28, 1.36), (.012, .28, 1.36), (.012, .3, 1.36), (-.012, .3, 1.36)], 'yellow')
    g.shadow(0, 0, .75, .75)
    return g


def bestas():
    """The five mooring stones the neighbourhood is named after, roped together; stands in the middle of a round bed."""
    g = G(.1)
    g.lathe(0, 0, [(.98, .4), (.98, .54), (.92, .58), (0, .58)], 10, 'stone')
    tops = []
    for i, (h, r) in enumerate(((1.75, .2), (1.35, .19), (1.55, .21), (1.2, .19), (1.45, .2))):
        a = 2 * math.pi * i / 5 + .3
        x, y = .62 * math.cos(a), .62 * math.sin(a)
        g.lathe(x, y, [(r * 1.12, .56), (r * .94, h - .32), (r * .74, h - .25), (r * 1.08, h - .1), (r * .9, h), (0, h + .04)], 7, ('stone_light', 'stone', 'stone_light', 'concrete', 'stone_light')[i], rot=a)
        tops.append((x, y, h - .22))
    for a, b in zip(tops, tops[1:] + tops[:1]):
        m = add(centre([a, b]), (0, 0, -.2))
        g.line([a, add(m, sub(a, m), .45), add(m, sub(b, m), .45), b], .05, 'bread')
    return g


def tabela():
    """Standing board of the nargile garden."""
    g = G(.15)
    for x in (-.82, .82):
        g.box(x - .05, x + .05, -.05, .05, 0, 1.95, 'wood_dark')
        g.box(x - .14, x + .14, -.14, .14, 0, .12, 'stone_light', .03)
    g.box(-.8, .8, -.03, .03, 1.3, 1.78, 'wood_mid', bottom=True)
    for s in (-1, 1):
        word(g, 'NARGİLE', (0, s * .034, 1.54), (-s, 0, 0), 1.5, .36)
        g.face([(-1.02, 0, 2.12), (1.02, 0, 2.12), (1.02, s * .2, 1.94), (-1.02, s * .2, 1.94)], 'roof', (0, s, 1), (1.8, 2.12))
        g.face([(-1.02, 0, 2.1), (1.02, 0, 2.1), (1.02, s * .2, 1.92), (-1.02, s * .2, 1.92)], 'wood_dark', (0, 0, -1))
    g.shadow(0, 0, 1.1, .35, .8)
    return g


def core(r):
    """Slab hidden in the ground under a round module: three of them, 60 degrees apart, give it a collider that follows the circle."""
    g = G()
    g.face([(-.96 * r, -.5 * r, -.3), (.96 * r, -.5 * r, -.3), (.96 * r, .5 * r, -.3), (-.96 * r, .5 * r, -.3)], 'wood_dark', (0, 0, 1))
    return g


def pigeons(seed, n):
    g = G()
    rng = np.random.default_rng(seed)
    placed = []
    while len(placed) < n:
        x, y = (rng.random(2) - .5) * (2.6, 1.8)
        if all(math.hypot(x - a, y - b) > .34 for a, b in placed):
            placed.append((x, y))
            bird(g, x, y, rng.random() * 6.28, ('steel', 'steel', 'concrete', 'steel', 'fur_white')[len(placed) % 5], len(placed) % 3 == 0)
    return g


def bunting(length=10., sag=.7):
    """Pennants in black and white along +x from the origin."""
    g = G()
    n = 20
    p = [(length * i / n, 0, -4 * sag * (i / n) * (1 - i / n)) for i in range(n + 1)]
    for a, b in zip(p[::2], p[2::2]):
        g.beam(a, b, .015, 'wire')
    for i, (a, b) in enumerate(zip(p, p[1:])):
        q = [add(a, sub(b, a), .12), add(a, sub(b, a), .88), add(centre([a, b]), (0, 0, -.34))]
        c = 'black' if i % 2 else 'awn_white'
        g.face(q, c, (0, -1, 0))
        g.face(q, c, (0, 1, 0), shade=.9)
    return g


def lights(length=10., sag=.8):
    """A string of warm bulbs along +x from the origin."""
    g = G()
    n = 14
    p = [(length * i / n, 0, -4 * sag * (i / n) * (1 - i / n)) for i in range(n + 1)]
    for a, b in zip(p[::2], p[2::2]):
        g.solid([add(a, q) for q in ((0, -.012, 0), (0, .012, 0), (0, 0, -.02))], [add(b, q) for q in ((0, -.012, 0), (0, .012, 0), (0, 0, -.02))], 'wire', caps=(0, 0))
    for x, y, z in p[1:-1]:
        g.lathe(x, y, [(.03, z), (.035, z - .05)], 4, 'wire')
        g.lathe(x, y, [(.035, z - .05), (.085, z - .14), (0, z - .23)], 5, 'lamp', True)
    return g


def parasol():
    g = G()
    g.cyl(0, 0, 0, .08, .22, 8, 'concrete')
    g.cyl(0, 0, .08, 2.8, .03, 5, 'wood_light')
    canopy(g, 1.45, 2.25, 2.75, 8, 'black', 'awn_white')
    g.shadow(0, 0, 1.3, 1.3, .55)
    return g


def boyaci():
    """Shoe shiner: brass box with bottles, his stool and the customer's chair."""
    g = G(.1)
    g.box(-.3, .3, -.16, .16, .05, .34, 'yellow', .02, True)
    for s in (-1, 1):
        g.lathe(s * .24, 0, [(.045, .34), (.045, .42), (.06, .44), (0, .47)], 6, 'yellow')
        g.box(s * .16 - .09, s * .16 + .09, -.168, -.16, .1, .28, 'red')
    g.box(-.1, .1, -.05, .05, .34, .4, 'wood_dark', .01)
    g.box(-.08, .08, -.12, .1, .4, .43, 'wood_mid', .01, True)
    for i in range(5):
        g.cyl(-.17 + i * .085, .1, .34, .45, .022, 5, ('black', 'wood_dark', 'oxblood', 'blue', 'black')[i], .015)
    g.box(-.17, .17, .42, .7, .22, .27, 'wood_light', .01, True)
    for x in (-.13, .13):
        for y in (.46, .66):
            g.beam((x, y, 0), (x, y, .22), .035, 'wood_mid')
    g.box(-.2, .2, -.95, -.55, .4, .45, 'green_dark', .01, True)
    for x in (-.17, .17):
        for y in (-.92, -.58):
            g.beam((x, y, 0), (x, y, .4 if y > -.9 else .9), .035, 'metal')
    g.box(-.2, .2, -.95, -.92, .62, .88, 'green_dark')
    g.shadow(0, 0, .5, .35)
    g.shadow(0, -.75, .35, .35, .7)
    return g


MODULES = {
    'bufe': bufe, 'gazete': gazete, 'cay': cay, 'balik': balik, 'cicek': cicek, 'piyango': piyango, 'stall_atki': atki, 'stall_kitap': kitap,
    'bed_red': lambda: bed(4., 1.6, ('flower_red', 'flower_yel', 'flower_red'), 1), 'bed_mix': lambda: bed(4., 1.6, ('fabric_purple', 'flower_pink', 'white'), 2),
    'bed_ring_red': lambda: ring_bed(('flower_red', 'flower_yel')), 'bed_ring_mix': lambda: ring_bed(('flower_pink', 'fabric_purple')),
    'hedge': hedge, 'grate': grate, 'chess': chess, 'nargile': nargile, 'sedir': sedir, 'havuz': havuz, 'gunes': gunes,
    'pigeons_a': lambda: pigeons(3, 7), 'pigeons_b': lambda: pigeons(8, 5), 'bunting': bunting, 'lights': lights, 'parasol': parasol, 'boyaci': boyaci,
    'bestas': bestas, 'tabela': tabela, 'core_bed': lambda: core(2.16), 'core_havuz': lambda: core(2.35),
    **{f'piece_{k}_{n}': lambda k=k, c=c: piece(k, c) for k in ('pawn', 'rook', 'king') for n, c in (('w', 'fur_white'), ('b', 'wood_dark'))}}


def piece(kind, sw):
    """Knee-high piece for the board laid in the paving."""
    g = G(.1)
    foot = [(.2, 0), (.2, .07), (.13, .13), (.08, .36)]
    if kind == 'pawn':
        g.lathe(0, 0, [*foot, (.12, .4), (.07, .43)], 8, sw)
        g.ball((0, 0, .52), .105, 7, 4, sw)
    elif kind == 'rook':
        g.lathe(0, 0, [*foot, (.15, .5), (.15, .64), (.1, .64), (.1, .58), (0, .58)], 8, sw)
    else:
        g.lathe(0, 0, [*foot, (.075, .55), (.14, .62), (.1, .66), (.15, .84), (.05, .9), (0, .91)], 8, sw)
        g.box(-.02, .02, -.02, .02, .9, 1.06, sw)
        g.box(-.06, .06, -.02, .02, .96, 1.0, sw)
    g.shadow(0, 0, .3, .3)
    return g


def kit(glb):
    textures(glb)
    for name, make in MODULES.items():
        glb.add_node('touch_' + name, make().meshes())
