# Shared pieces of build_galataport.py: the site frame, a geometry builder with named colours, walls with real
# recessed openings, planters / trees / lamps, the GALATAPORT stroke lettering and the collision helpers.
#
# Site frame: u along Kemankeş Cd (towards Fındıklı), o seaward, z up; origin Blender (-948, -872).
#   road o -6.5..2.5, sidewalk to ~5, open paving to the quay edge at o 40; ground z 0.65 at the street, 0.17 at the quay.
# Facade frames (kit_lib.Fr: a to the viewer's right, o outward): FS street side, FQ sea side, FL facing -u, FR facing +u.
import json
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "..", "tools", "map")))
import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from kit_lib import Fr, G  # noqa: E402

SLOT = 13
RECT = {"logo": (4, 4, 340, 108), "istanbul": (54, 80, 240, 32), "cube": (4, 170, 248, 122), "paket": (258, 170, 250, 40),
        "ship": (258, 214, 250, 36), "flag": (288, 254, 190, 42), "poster": (4, 300, 124, 208), "pylon": (134, 300, 100, 208),
        "emblem": (240, 434, 74, 74), "rose": (351, 5, 156, 78), "slab": (351, 89, 156, 78), "edge": (5, 117, 248, 48), "hatch": (259, 117, 84, 48)}
PLAIN = {"cube": (6, 172, 4, 4), "flag": (262, 258, 4, 4)}      # a patch of bare background: the same colour as the lettered tile
for _i, _w in enumerate(("KAHVE", "LOKANTA", "KİTAP", "DONDURMA", "MODA", "TASARIM", "ÇİKOLATA", "BALIK")):
    RECT[_w] = (374, 300 + 26 * _i, 134, 24)
for _i, _w in enumerate(("KAHVE", "LOKANTA", "KİTAP", "DONDURMA", "BALIK")):
    RECT["p_" + _w] = (240, 300 + 26 * _i, 130, 24)

O = Vector((-948.0, -872.0, 0.0))
U = Vector((0.75503, 0.65569, 0.0)).normalized()
N = Vector((U.y, -U.x, 0.0))
F0 = Fr(O, U)          # a = u, o = o
ZG = 0.65              # paving at the street
FONT_LIGHT, FONT_BOLD = "C:/Windows/Fonts/GOTHIC.TTF", "C:/Windows/Fonts/GOTHICB.TTF"


def P(u, o, z=0.0):
    return tuple(O + U * u + N * o + Vector((0.0, 0.0, z)))


def XY(u, o):
    return P(u, o)[:2]


def zg(u, o):
    """Height of the shipped paving, sampled from city_land (within 2 cm)."""
    def lerp(t, x):
        for (x0, y0), (x1, y1) in zip(t, t[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * max(0.0, (x - x0) / (x1 - x0))
        return t[-1][1]
    return (lerp([(46, 0.45), (61.4, 0.54), (73.4, 0.61), (85, 0.65), (242, 0.65), (253.4, 0.555), (265.4, 0.42), (277, 0.4)], u) +
            lerp([(14, 0.0), (22, -0.03), (25, -0.05), (28, -0.07), (32, -0.12)], o))


with open(os.path.join(HERE, "ground.json")) as _f:
    GROUND = json.load(_f)
# the railing line of the shipped quay: straight at o 39.8 along the berth, bending in towards Karaköy
EDGE = [(38.0, 32.6), (43.3, 33.6), (51.9, 35.2), (56.2, 35.9), (69.2, 37.0), (86.5, 38.6), (99.5, 39.7), (103.9, 39.8), (240.0, 39.8), (274.0, 39.7)]


def edge(u):
    for (u0, o0), (u1, o1) in zip(EDGE, EDGE[1:]):
        if u <= u1:
            return o0 + (o1 - o0) * (u - u0) / (u1 - u0)
    return EDGE[-1][1]


def gz(u, o):
    """Height of the shipped quay paving from the sampled table (sample_ground.py)."""
    z = GROUND["z"]
    a = min(max(u - GROUND["u0"], 0.0), len(z) - 1.001)
    b = min(max((o - GROUND["o0"]) * 2, 0.0), len(z[0]) - 1.001)
    i, j = int(a), int(b)
    at = lambda i, j: next(z[i][k] for k in range(j, -1, -1) if z[i][k] is not None)       # beyond the edge: the cope's height
    p, q = a - i, b - j
    return (at(i, j) * (1 - p) + at(i + 1, j) * p) * (1 - q) + (at(i, j + 1) * (1 - p) + at(i + 1, j + 1) * p) * q


def FS(u1, o):
    return Fr(P(u1, o), -U)


def FQ(u0, o):
    return Fr(P(u0, o), U)


def FL(u, o0):
    return Fr(P(u, o0), N)


def FR(u, o1):
    return Fr(P(u, o1), -N)


# ---------------------------------------------------------------- colours: kit swatch x vertex tint (linear)
def _lin(h):
    return [float(c) for c in kit_lib.srgb2lin(kit_lib.hex3(h))]


def hexcol(h, sw="white"):
    b = _lin(kit_lib.SW[sw][1])
    return sw, tuple(min(1.0, c / d) for c, d in zip(_lin(h), b))


PAL = {
    # Paket Postanesi: pale warm grey stucco, white mouldings, near-black joinery
    "pp": hexcol(0xc6c7c8), "pp_trim": hexcol(0xeef2f6), "pp_foot": hexcol(0x9b9187), "pp_roof": hexcol(0x545c66),
    # the game's sun and tone mapping warm everything up, so silver, stucco white and ship white are set cool here
    "silver": hexcol(0xbccbdd), "silver_d": hexcol(0x9dabba), "steel_d": hexcol(0x66727f), 
    # undersides only get the warm light off the ground: a blue tint brings them out as light grey metal
    "soffit": hexcol(0x8cb4fa), "soffit_j": hexcol(0x5f7eb4),
    # the pavilions: rose stone, mauve frames, bronze-brown infill
    "rose": hexcol(0xcfa098), "rose_d": hexcol(0xa67b75), "frame": hexcol(0xae9799), "brown": hexcol(0x7a4a37),
    "brown_d": hexcol(0x4e3026),
    "lime": hexcol(0xe6dccb), "lime_d": hexcol(0xd4c7b3), "conc": hexcol(0xd6cfc2), "conc_d": hexcol(0xb3aca1),
    "dark": hexcol(0x2f343b), "navy": hexcol(0x143d58), "mred": hexcol(0xc8232b), "fabric": hexcol(0xb9b2a8),
    "cream_f": hexcol(0xe9ddc0), "greige": hexcol(0xa39b90), "letter": hexcol(0x2c3138), "bronze": hexcol(0x54422f),
    "glassN": ("glass", tuple(a / b for a, b in zip(_lin(0x33506e), _lin(0x547888)))),
    "glassS": ("shopGlass", tuple(a / b for a, b in zip(_lin(0x35516a), _lin(0x507784)))),
    "glassL": ("glassLit", tuple(a / b for a, b in zip(_lin(0x33506e), _lin(0x547888)))),
    "glassB": ("glass", (0.62, 0.86, 1.0)), "glassP": ("glass", (0.8, 1.0, 0.86)), "glassPL": ("glassLit", (0.8, 1.0, 0.86)),
    "wicker": hexcol(0x8a6a4c), "timber": hexcol(0xb98a5a), "yellow_l": hexcol(0xe9b92a),
    # the ship
    "s_white": hexcol(0xd9e6fa), "s_navy": hexcol(0x1b3f6b), "s_red": hexcol(0xa8322c), "s_rail": hexcol(0xb9d3de),
    "s_deck": hexcol(0xc9a888), "s_shade": hexcol(0xcdd6dd),
}


def _ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class B(G):
    """kit_lib.G with the PAL names and shade as a number or a function of the world point; walls darken at the foot."""

    def __init__(s, foot=True):
        super().__init__()
        s.foot, s._wall = foot, False

    def face(s, pts, sw, nrm=None, zr=None, shade=1.0, smooth_=False, glob=None):
        old = s.tint
        if sw in PAL:
            sw, s.tint = PAL[sw]
        n = nrm or kit_lib.newell(pts)
        s._wall = s.foot and abs(n[2]) < 0.6 * math.hypot(n[0], n[1])
        super().face(pts, sw, nrm, zr, shade, smooth_, glob)
        s.tint, s._wall = old, False

    def _col(s, p, shade, fc=None):
        k = shade(p) if callable(shade) else shade
        r, g_, b = s.tint
        if s._wall:
            t = _ss(0.4, 2.6, p[2])
            k *= 0.76 + 0.24 * t
            r *= 1.0 + 0.02 * (1 - t)
            b *= 0.93 + 0.07 * t
        return (min(1.0, k * r), min(1.0, k * g_), min(1.0, k * b), 1.0)


def box(g, u0, u1, o0, o1, z0, z1, sw, shade=1.0, skip=("bottom",), zr=None):
    g.fbox(F0, u0, u1, z0, z1, o0, o1, sw, skip, shade, zr)


def att(g, F, a0, a1, z0, z1, o0, o1, sw, shade=1.0, skip=("back",), zr=None):
    """Box on a facade frame, without its hidden back face."""
    g.fbox(F, a0, a1, z0, z1, o0, o1, sw, skip, shade, zr)


def quad(g, F, a0, a1, z0, z1, o, sw, shade=1.0, zr=None):
    g.face([F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], sw, tuple(F.n), zr, shade)


def flat(g, u0, u1, o0, o1, z, sw, shade=1.0, up=1):
    g.face([P(u0, o0, z), P(u1, o0, z), P(u1, o1, z), P(u0, o1, z)], sw, (0, 0, up), None, shade)


def wall(g, F, a0, a1, z0, z1, o, sw, ops=(), shade=1.0, zr=None):
    """Wall rectangle at depth o with rectangular holes ops = [(a0, a1, z0, z1)] (sorted column strips)."""
    zr = zr or (z0, z1)
    xs = sorted({a0, a1, *[x for op in ops for x in op[:2] if a0 < x < a1]})
    # neighbouring columns without a hole merge
    cols = []
    for xa, xb in zip(xs, xs[1:]):
        m = (xa + xb) / 2
        h = sorted((op[2], op[3]) for op in ops if op[0] < m < op[1])
        if cols and cols[-1][2] == h:
            cols[-1][1] = xb
        else:
            cols.append([xa, xb, h])
    for xa, xb, holes in cols:
        z = z0
        for ha, hb in holes + [(z1, z1)]:
            if ha > z + 1e-6:
                quad(g, F, xa, xb, z, ha, o, sw, shade, zr)
            z = max(z, hb)


def recess(g, F, a0, a1, z0, z1, o, d, sw, shade=0.86, sides="lrtb", zr=None):
    """The reveals of a hole: jambs, head and sill from depth o back to o - d."""
    q = [("l", [(a0, z0), (a0, z1)], F.u), ("r", [(a1, z0), (a1, z1)], -F.u),
         ("b", [(a0, z0), (a1, z0)], Vector((0, 0, 1))), ("t", [(a0, z1), (a1, z1)], Vector((0, 0, -1)))]
    for k, ((aa, za), (ab, zb)), n in q:
        if k in sides:
            g.face([F.p(aa, za, o), F.p(ab, zb, o), F.p(ab, zb, o - d), F.p(aa, za, o - d)], sw, tuple(n), zr or (z0, z1 + 1),
                   shade * (0.72 if k == "t" else 1.0))


def shopglass(g, F, a0, a1, z0, z1, o, sw, flip=0):
    """One shop pane: a painted interior of the kit (int_*) or plain glass."""
    if not sw.startswith("int_"):
        return quad(g, F, a0, a1, z0, z1, o, sw, 0.95)
    x0, x1 = (1, 0) if flip else (0, 1)
    g.card([F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], sw, tuple(F.n), ((x0, 0.1), (x1, 0.1), (x1, 0.86), (x0, 0.86)), 1.0, False)


def gquad(g, F, a0, a1, z0, z1, o, c0, c1):
    """Panel painted with a vertical gradient between two sRGB colours."""
    pts = [F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)]
    w = _lin(kit_lib.SW["white"][1])
    cols = [tuple(min(1.0, a / b) for a, b in zip(_lin(c), w)) + (1.0,) for c in (c0, c0, c1, c1)]
    g._push(pts, [kit_lib.pal_uv("white", q, (z0, z1)) for q in pts], cols, 0, False)


def lounge(g, F, a0, a1, z0, z1, o, seed=0):
    """Café window: a warm room with pendant lamps; either a timber counter and a green wall or tables under pictures."""
    w = a1 - a0
    if seed % 2:
        gquad(g, F, a0, a1, z0, z1, o, 0x6b4d38, 0xb48d62)
        for t in (0.27, 0.73):
            quad(g, F, a0 + (t - 0.16) * w, a0 + (t + 0.16) * w, z0 + 0.62, z0 + 0.7, o + 0.03, "s_white", 0.95)
            quad(g, F, a0 + t * w - 0.05, a0 + t * w + 0.05, z0, z0 + 0.62, o + 0.03, "dark")
            quad(g, F, a0 + (t - 0.12) * w, a0 + (t + 0.12) * w, z0 + 1.05, z0 + 1.62, o + 0.03, "navy" if t < 0.5 else "mred", 0.9)
            quad(g, F, a0 + t * w - 0.16, a0 + t * w + 0.16, z1 - 0.5, z1 - 0.3, o + 0.03, "lamp")
        return
    gquad(g, F, a0, a1, z0, z1, o, 0x5d4634, 0x8d6a47)
    quad(g, F, a0 + 0.08 * w, a0 + 0.62 * w, z0, z0 + 0.9, o + 0.03, "timber", 0.8)
    quad(g, F, a0 + 0.08 * w, a0 + 0.62 * w, z0 + 0.9, z0 + 0.97, o + 0.03, "s_white", 0.9)
    quad(g, F, a0 + 0.7 * w, a0 + 0.93 * w, z0 + 0.5, z1 - 0.35, o + 0.03, "plant", 0.6)
    for t in (0.18, 0.36, 0.54):
        quad(g, F, a0 + t * w - 0.13, a0 + t * w + 0.13, z1 - 0.85, z1 - 0.62, o + 0.03, "lamp")


def boutique(g, F, a0, a1, z0, z1, o, seed=0):
    """Clothes shop window: light back wall, a rail and three garments."""
    w = a1 - a0
    gquad(g, F, a0, a1, z0, z1, o, 0xa89a86, 0xe8dcc4)
    quad(g, F, a0 + 0.1 * w, a0 + 0.9 * w, z1 - 0.52, z1 - 0.47, o + 0.03, "dark")
    for k, t in enumerate((0.24, 0.5, 0.76)):
        c, h = a0 + t * w, (1.15, 1.35, 0.95)[(k + seed) % 3]
        g.face([F.p(c - 0.34, z1 - 0.52 - h, o + 0.03), F.p(c + 0.34, z1 - 0.52 - h, o + 0.03), F.p(c + 0.2, z1 - 0.52, o + 0.03), F.p(c - 0.2, z1 - 0.52, o + 0.03)],
               ("mred", "s_navy", "yellow_l", "s_white", "plant_dark")[(k * 2 + seed) % 5], tuple(F.n))


def display(g, F, a0, a1, z0, z1, o, kind, seed=0):
    if kind == "lounge":
        lounge(g, F, a0, a1, z0, z1, o, seed)
    elif kind == "boutique":
        boutique(g, F, a0, a1, z0, z1, o, seed)
    else:
        shopglass(g, F, a0, a1, z0, z1, o, kind, seed % 2)


WINDOW = {"KAHVE": "lounge", "LOKANTA": "lounge", "DONDURMA": "lounge", "BALIK": "lounge", "KİTAP": "int_shop", "ÇİKOLATA": "int_shop",
          "MODA": "boutique", "TASARIM": "boutique"}


def glaze(g, F, a0, a1, z0, z1, o, sw="glassN", nv=1, nh=(), bar="dark", w=0.07, edge=0.08, shade=1.0, zr=None):
    """Glass at depth o with flat bars 5 cm in front: nv inner verticals, transoms at the fractions nh, an edge frame.
    sw None = the bars alone."""
    if sw and sw.startswith("int_"):
        shopglass(g, F, a0, a1, z0, z1, o, sw)
    elif sw:
        quad(g, F, a0, a1, z0, z1, o, sw, shade, zr)
    f = o + 0.05
    if edge:
        for x0, x1, y0, y1 in ((a0, a0 + edge, z0, z1), (a1 - edge, a1, z0, z1), (a0 + edge, a1 - edge, z0, z0 + edge),
                               (a0 + edge, a1 - edge, z1 - edge, z1)):
            quad(g, F, x0, x1, y0, y1, f, bar)
    for i in range(nv):
        x = a0 + (a1 - a0) * (i + 1) / (nv + 1)
        quad(g, F, x - w / 2, x + w / 2, z0 + edge, z1 - edge, f, bar)
    for k in nh:
        z = z0 + (z1 - z0) * k
        quad(g, F, a0 + edge, a1 - edge, z - w / 2, z + w / 2, f + 0.03, bar)


def surround(g, F, a0, a1, z0, z1, o, sw, w=0.17, p=0.08, hood=0.0, sill=0.12):
    """Moulded frame round an opening: jambs, head (optionally with a small hood) and a sill."""
    for x0, x1 in ((a0 - w, a0), (a1, a1 + w)):
        att(g, F, x0, x1, z0, z1, o, o + p, sw, 1.0, ("back", "bottom", "top"))
    att(g, F, a0 - w, a1 + w, z1, z1 + w, o, o + p, sw, 1.0, ("back", "bottom"))
    if hood:
        att(g, F, a0 - w - 0.08, a1 + w + 0.08, z1 + w, z1 + w + 0.12, o, o + hood, sw, 1.0)
    if sill:
        att(g, F, a0 - w - 0.05, a1 + w + 0.05, z0 - 0.13, z0, o, o + sill, sw, 0.97)


def awning(g, F, a0, a1, z0, z1, o, out, sw="fabric", word=None, shade=1.0):
    """Sloped fabric awning with a valance; word = atlas key for the lettering on the valance."""
    f, zv = o + out, z0 - 0.32
    g.face([F.p(a0, z1, o), F.p(a1, z1, o), F.p(a1, z0, f), F.p(a0, z0, f)], sw, tuple(F.n + Vector((0, 0, 1))), (zv, z1), shade)
    g.face([F.p(a0, z1 - 0.03, o), F.p(a1, z1 - 0.03, o), F.p(a1, z0 - 0.03, f - 0.02), F.p(a0, z0 - 0.03, f - 0.02)], sw,
           tuple(-F.n - Vector((0, 0, 1))), (zv, z1), shade * 0.62)
    quad(g, F, a0, a1, zv, z0, f, sw, shade * 0.94, (zv - 1, z1))
    g.face([F.p(a0, zv, f - 0.03), F.p(a1, zv, f - 0.03), F.p(a1, z0, f - 0.03), F.p(a0, z0, f - 0.03)], sw, tuple(-F.n), None, shade * 0.6)
    for a, s in ((a0, -1), (a1, 1)):
        g.face([F.p(a, z1, o), F.p(a, z0, f), F.p(a, zv, f), F.p(a, z1 - 0.3, o)], sw, tuple(F.u * s), None, shade * 0.85)
        g.face([F.p(a - s * 0.02, z1, o), F.p(a - s * 0.02, z0, f), F.p(a - s * 0.02, zv, f), F.p(a - s * 0.02, z1 - 0.3, o)], sw, tuple(-F.u * s),
               None, shade * 0.6)
    if word:        # the word is painted on a tile of the cloth's own colour
        h = 0.3
        w = h * RECT[word][2] / RECT[word][3]
        c = (a0 + a1) / 2
        decal(g, F, c - w / 2, c + w / 2, z0 - 0.16 - h / 2, z0 - 0.16 + h / 2, f + 0.03, word, tuple(_lin(0xb9b2a8)), shade * 0.94)


def decal(g, F, a0, a1, z0, z1, o, key, tint=(1.0, 1.0, 1.0), shade=1.0):
    """Atlas picture on a facade frame, tinted by vertex colour."""
    old, g.tint = g.tint, tint
    lm_lib.lm_quad(g, [F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], SLOT, RECT[key], shade)
    g.tint = old


def plain(g, pts, key, n, shade=1.0):
    """Face in the bare background colour of a lettered tile, so that the tile's edge does not show on it."""
    x, y, w, h = PLAIN[key]
    uv = lm_lib.lm_uv(SLOT, x + w / 2, y + h / 2)
    pts = [tuple(q) for q in pts]
    if Vector(kit_lib.newell(pts)).dot(Vector(n)) < 0:
        pts = pts[::-1]
    g._push(pts, [uv] * len(pts), [g._col(q, shade) for q in pts], lm_lib.SLOT_M_LM, False)


# ---------------------------------------------------------------- the GALATAPORT wordmark as stroke geometry
# Centre lines measured on the official logo (atlas slot, px; strokes 8 px wide, cap height 52..145). "s" = sharp corner.
STROKES = [
    ([(43.5, 73.5), (43.5, 56), (8, 56), (8, 141), (43.5, 141), (43.5, 102.6)], False), ([(26, 98.7), (47.5, 98.7)], False),
    ([(101, 145), (93.3, 56), (67.7, 56), (63.2, 112), (94, 112)], False), ([(60, 145), (62.7, 117)], False),
    ([(117, 52), (117, 141), (143, 141)], False),
    ([(155, 145), (162.7, 56), (188.3, 56), (193.3, 108)], False), ([(161.5, 112), (193, 112), (196, 145)], False),
    ([(199, 56), (219, 56)], False), ([(250, 56), (224.5, 56), (224.5, 145)], False),
    ([(294, 145), (286.3, 56), (260.7, 56), (256.2, 108)], False), ([(287.5, 112), (256, 112), (253, 145)], False),
    ([(313.5, 108), (318, 56, "s"), (346.5, 56), (341.5, 112), (313, 112), (310, 145)], False),
    ([(364, 56), (399.6, 56), (393, 141), (357.4, 141)], True),
    ([(415.5, 108), (420, 56, "s"), (448.6, 56), (443.6, 112), (415, 112), (412, 145)], False),
    ([(437.5, 114), (443.2, 114), (440.6, 145)], False),
    ([(457, 56), (481.6, 56), (475, 145)], False), ([(486.5, 56), (508, 56)], False),
]


def _round(pts, closed, r=11.0, n=2):
    out, m = [], len(pts)
    for i, q in enumerate(pts):
        p = Vector(q[:2])
        if not closed and i in (0, m - 1) or len(q) > 2:
            out.append(p)
            continue
        a, b = Vector(pts[i - 1][:2]), Vector(pts[(i + 1) % m][:2])
        la, lb = (a - p).length, (b - p).length
        k = min(r, la * 0.5, lb * 0.5)
        pa, pb = p + (a - p) / la * k, p + (b - p) / lb * k
        for j in range(n + 1):
            t = j / n
            out.append(pa * (1 - t) ** 2 + p * 2 * t * (1 - t) + pb * t ** 2)
    return out


def wordmark(g, F, ac, zc, width, o, depth, sw="s_white", stroke=8.0, side=0.62):
    """GALATAPORT centred on (ac, zc) of facade frame F, strokes standing `depth` proud of plane o."""
    k = width / 504.0
    M = lambda p, d: F.p(ac + (p.x - 256.0) * k, zc + (98.5 - p.y) * k, o + d)
    for pts, closed in STROKES:
        c = _round(pts, closed)
        m = len(c)
        L, R = [], []
        for i, p in enumerate(c):
            if closed or 0 < i < m - 1:
                d0, d1 = (p - c[i - 1]).normalized(), (c[(i + 1) % m] - p).normalized()
            else:
                d0 = d1 = (c[1] - c[0] if i == 0 else c[-1] - c[-2]).normalized()
            n0, n1 = Vector((-d0.y, d0.x)), Vector((-d1.y, d1.x))
            t = (n0 + n1).normalized()
            t *= stroke / 2 / max(0.5, t.dot(n1))
            L.append(p + t)
            R.append(p - t)
        for i in range(m if closed else m - 1):
            j = (i + 1) % m
            g.face([M(L[i], depth), M(L[j], depth), M(R[j], depth), M(R[i], depth)], sw, tuple(F.n), None, 1.0)
            for e, f in ((L, 1), (R, -1)):
                d = e[j] - e[i]
                nn = Vector((-d.y, d.x)) * f
                g.face([M(e[i], depth), M(e[j], depth), M(e[j], 0), M(e[i], 0)], sw, tuple(F.u * nn.x - Vector((0, 0, nn.y))), None, side)
        if not closed:
            for i, s in ((0, -1), (m - 1, 1)):
                d = (c[1] - c[0] if i == 0 else c[-1] - c[-2]) * s
                g.face([M(L[i], depth), M(R[i], depth), M(R[i], 0), M(L[i], 0)], sw, tuple(F.u * d.x - Vector((0, 0, d.y))), None, side)


def letters(g, F, text, ac, zc, o, width, depth, sw="letter", font=FONT_BOLD, track=1.1, side=0.8):
    """Raised lettering `width` long with opened spacing; shallow sides so that it stays readable at a slant."""
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body, cu.font = text, bpy.data.fonts.load(font, check_existing=True)
    cu.align_x, cu.align_y, cu.resolution_u, cu.space_character = "CENTER", "CENTER", 2, track
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
    k, cx, cy = width / (max(xs) - min(xs)), (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    at = lambda i, d: F.p(ac + (me.vertices[i].co.x - cx) * k, zc + (me.vertices[i].co.y - cy) * k, o + d)
    count = {}
    for p in me.polygons:
        g.face([at(i, depth) for i in p.vertices], sw, tuple(F.n))
        for e in p.edge_keys:
            count[e] = count.get(e, 0) + 1
    for p in me.polygons:
        vs = list(p.vertices)
        for a, b in zip(vs, vs[1:] + vs[:1]):
            if count[tuple(sorted((a, b)))] == 1:
                d = me.vertices[b].co - me.vertices[a].co
                g.face([at(a, 0.0), at(b, 0.0), at(b, depth), at(a, depth)], sw, tuple(F.u * d.y - Vector((0, 0, d.x))), None, side)
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)


# ---------------------------------------------------------------- collision
COL = lm_lib.Col()


def colbox(u0, u1, o0, o1, z0, z1):
    COL.box(XY((u0 + u1) / 2, (o0 + o1) / 2), (U.x, U.y), (u1 - u0) / 2, (o1 - o0) / 2, z0, z1)


# ---------------------------------------------------------------- planting and street furniture
def leaf(g, c, d, size, roll, k, back=True):
    d = Vector(d).normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    u = d.cross(up).normalized()
    v = u.cross(d).normalized()
    R = Matrix.Rotation(roll, 3, d)
    u, v = R @ u * size / 2, R @ v * size / 2
    pts = [tuple(c - u - v), tuple(c + u - v), tuple(c + u + v), tuple(c - u + v)]
    uv = [kit_lib.card_uv("tree", *f) for f in ((0, 0), (1, 0), (1, 1), (0, 1))]
    cols = [k(p[2]) for p in pts]
    g._push(pts, uv, cols, 0, False)
    if not back:
        return
    n = d * 0.004      # the back copy stands off a little, else to_mesh welds it away
    g._push([tuple(Vector(p) - n) for p in pts[::-1]], uv[::-1], [(a * 0.8, b * 0.8, e * 0.8, 1.0) for a, b, e, _ in cols[::-1]], 0, False)


def crown(g, u, o, z0, z1, r, seed, cards=16, seg=6, rings=4, back=True):
    """Clipped evergreen crown (refs 02, 04, 06): a dark soft core under leaf cards, light at the top."""
    rr = random.Random(seed)
    c, hz = Vector(P(u, o, (z0 + z1) / 2)), (z1 - z0) / 2

    def k(z):
        v = 0.55 + 0.55 * min(1.0, max(0.0, (z - z0) / (z1 - z0)))
        return (v * 1.02, v, v * 0.86, 1.0)
    g.sphere(tuple(c), r * 0.8, seg, rings, "plant_dark", sz=hz / r * 1.05, smooth_=True)
    for j in range(cards):
        t = (j + 0.5) / cards * 2 - 1
        ph = j * 2.39996 + rr.uniform(-0.2, 0.2)
        q = math.sqrt(1 - t * t)
        d = Vector((math.cos(ph) * q, math.sin(ph) * q, t))
        p = c + Vector((d.x * r * 0.82, d.y * r * 0.82, d.z * hz * 0.86))
        leaf(g, p, (d.x + rr.uniform(-0.25, 0.25), d.y + rr.uniform(-0.25, 0.25), d.z * 0.7 + 0.15), r * rr.uniform(0.95, 1.25), rr.uniform(0, 3.1), k, back)


def hedge(g, u0, u1, o, z, h=0.5, hw=0.26, seed=0):
    """Clipped hedge: a dark block behind leaf cards whose ragged tops stand over it (none on the shop side)."""
    rr = random.Random(seed)
    box(g, u0, u1, o - hw, o + hw, z - 0.05, z + h, "plant_dark", lambda p: 0.62 + 0.16 * _ss(z, z + h, p[2]))
    n = max(2, round((u1 - u0) / 0.85))
    w = (u1 - u0) / n
    for F in ((FQ(u0, o + hw),) if o > 26 else (FS(u1, o - hw), FQ(u0, o + hw))):
        for i in range(n):
            a, t, e = i * w, z + h + rr.uniform(0.14, 0.3), 0.025 * (i % 2)       # neighbours overlap: never in one plane
            m = rr.random() < 0.5
            uv = ((m, 0.1), (not m, 0.1), (not m, 1), (m, 1))
            g.card([F.p(a - 0.07, z - 0.02, 0.05 + e), F.p(a + w + 0.07, z - 0.02, 0.05 + e), F.p(a + w + 0.07, t, 0.02 + e), F.p(a - 0.07, t, 0.02 + e)], "tree",
                   tuple(F.n), uv, rr.uniform(0.86, 1.06), False)
    for i in range(n):
        a, b = u0 + i * w, z + h + 0.05 + 0.025 * (i % 2)
        g.card([P(a - 0.05, o - hw - 0.02, b), P(a + w + 0.05, o - hw - 0.02, b), P(a + w + 0.05, o + hw + 0.02, b + 0.04),
                P(a - 0.05, o + hw + 0.02, b + 0.04)], "tree", (0, 0, 1), ((0, 0), (1, 0), (1, 1), (0, 1)), rr.uniform(0.98, 1.12), False)


def planter_tree(g, u, o, seed, h=5.0, r=0.95, half=0.62):
    """Square pale-concrete planter with one clipped tree (ref 06)."""
    z = zg(u, o)
    box(g, u - half, u + half, o - half, o + half, z - 0.25, z + 0.95, "conc", 1.0)
    box(g, u - half + 0.1, u + half - 0.1, o - half + 0.1, o + half - 0.1, z + 0.95, z + 0.99, "plant_dark", 0.8, ("bottom",))
    p = P(u, o)
    g.cyl(p[0], p[1], z + 0.95, z + h - 2.7, 0.085, 6, "wood_mid", caps=False)
    crown(g, u, o, z + h - 3.1, z + h, r, seed)
    if o < 26:
        g.ground_shadow(p[0], p[1], 1.15, 1.15, z + 0.015, 0.8)
    colbox(u - half, u + half, o - half, o + half, z - 1, z + 3.0)


def lamp(g, u, o, z, h=6.4):
    """Tall slim black promenade post with a cross arm and two small heads (refs 02, 04)."""
    p = P(u, o)
    g.cyl(p[0], p[1], z + 0.35, z + h, 0.085, 5, "dark", r1=0.06, caps=False)
    g.cyl(p[0], p[1], z - 0.1, z + 0.38, 0.15, 5, "dark")
    box(g, u - 0.8, u + 0.8, o - 0.04, o + 0.04, z + h - 0.2, z + h - 0.12, "dark", 1.0, ("left", "right"))
    for s in (-1, 1):
        q = P(u + s * 0.72, o)
        g.cyl(q[0], q[1], z + h - 0.62, z + h - 0.2, 0.11, 4, "lamp", caps=False)
        g.cyl(q[0], q[1], z + h - 0.2, z + h - 0.02, 0.13, 4, "dark")
    colbox(u - 0.12, u + 0.12, o - 0.12, o + 0.12, z - 1, z + 3.5)


def bench(g, u0, u1, o, z):
    """Timber seat on two pale stone feet."""
    box(g, u0, u1, o - 0.24, o + 0.24, z + 0.38, z + 0.47, "timber", 1.0, ())
    for u in (u0 + 0.2, u1 - 0.5):
        box(g, u, u + 0.3, o - 0.2, o + 0.2, z - 0.05, z + 0.38, "conc", 0.9, ("bottom", "top"))
    colbox(u0, u1, o - 0.24, o + 0.24, -1, z + 1.8)


def parasol(g, u, o, z, half=1.5, h=2.75, sw="greige"):
    """Square greige café parasol (ref 02): four slopes, a valance on every side, a light underside."""
    p = P(u, o)
    g.cyl(p[0], p[1], z, z + h + 0.55, 0.045, 5, "dark", caps=False)
    c = [(u - half, o - half), (u + half, o - half), (u + half, o + half), (u - half, o + half)]
    zt, z0, z1 = z + h + 0.62, z + h - 0.18, z + h + 0.04
    for i in range(4):
        a, b = c[i], c[(i + 1) % 4]
        n = U * ((a[0] + b[0]) / 2 - u) + N * ((a[1] + b[1]) / 2 - o)
        up = Vector((0, 0, 1))
        g.face([P(*a, z1), P(*b, z1), P(u, o, zt)], sw, tuple(n + up * 2), (z0 - 1, zt))
        g.face([P(*a, z1 - 0.03), P(*b, z1 - 0.03), P(u, o, zt - 0.05)], sw, tuple(-n - up * 2), (z0 - 1, zt), 0.72)
        g.face([P(*a, z0), P(*b, z0), P(*b, z1), P(*a, z1)], sw, tuple(n), (z0 - 1, zt), 0.93)
        k = 1 - 0.03 / half
        a, b = [(u + (q[0] - u) * k, o + (q[1] - o) * k) for q in (a, b)]
        g.face([P(*a, z0), P(*b, z0), P(*b, z1), P(*a, z1)], sw, tuple(-n), (z0 - 1, zt), 0.66)


def seat(g, u, o, z, du, do):
    """Wicker armchair looking along (du, do)."""
    from kit_lib import Fr as _Fr
    d = (U * du + N * do).normalized()
    F = _Fr(Vector(P(u, o, 0.0)), Vector((-d.y, d.x, 0.0)))        # n = d
    att(g, F, -0.27, 0.27, z - 0.05, z + 0.4, -0.26, 0.26, "wicker", 0.85, ("top", "bottom"))
    g.face([F.p(-0.27, z + 0.4, -0.26), F.p(0.27, z + 0.4, -0.26), F.p(0.27, z + 0.4, 0.26), F.p(-0.27, z + 0.4, 0.26)], "s_white", (0, 0, 1), None, 0.88)
    att(g, F, -0.27, 0.27, z + 0.4, z + 0.82, -0.26, -0.18, "wicker", 1.0, ("bottom",))


def table(g, u, o, z, chairs):
    p = P(u, o)
    g.cyl(p[0], p[1], z, z + 0.7, 0.05, 4, "dark", caps=False)
    box(g, u - 0.36, u + 0.36, o - 0.36, o + 0.36, z + 0.7, z + 0.75, "s_white", 0.95, ())
    for du, do in chairs:
        seat(g, u - du * 0.74, o - do * 0.74, z, du, do)


def flag(g, foot, h, d, w=2.7, kind="tr"):
    """White pole with a flag flying along the unit vector d: Turkish (crescent and star as faces) or the white
    Galataport logo on navy."""
    f, d = Vector(foot), Vector(d).normalized()
    g.cyl(f.x, f.y, f.z, f.z + h, 0.08, 6, "metal_light", r1=0.05)
    g.sphere((f.x, f.y, f.z + h + 0.07), 0.1, 6, 3, "yellow")
    hh = w / 1.5
    top, n = f + Vector((0, 0, h - 0.12)) + d * 0.06, Vector((d.y, -d.x, 0.0))
    for s in (1, -1):
        off = n * (0.012 * s)
        for i in range(3):      # the fly end lifts a little
            x0, x1 = (0.0, 0.72, 0.9)[i] * w, (0.72, 0.9, 1.0)[i] * w
            b0, b1 = (0.0, 0.0, 0.1)[i], (0.0, 0.1, 0.02)[i]
            q = [top + d * x0 + n * b0 - Vector((0, 0, hh)), top + d * x1 + n * b1 - Vector((0, 0, hh)), top + d * x1 + n * b1, top + d * x0 + n * b0]
            q = [tuple(v + off) for v in q]
            if kind == "tr":
                g.face(q, "red", tuple(n * s), None, 1.0)
                continue
            plain(g, q, "flag", n * s)
            # the wordmark in the same three folds; seen from behind it runs from the fly end to the pole
            xa, xb, lh = 0.05 * w, 0.95 * w, 0.9 * w * RECT["flag"][3] / RECT["flag"][2]
            e0, e1 = max(x0, xa), min(x1, xb)
            bb = lambda x: b0 + (b1 - b0) * (x - x0) / (x1 - x0)
            t = lambda x: (x - xa) / (xb - xa) if s > 0 else (xb - x) / (xb - xa)
            l, r = (e0, e1) if t(e0) < t(e1) else (e1, e0)
            v = lambda x, z: tuple(top + d * x + n * (bb(x) + 0.03 * s) - Vector((0, 0, hh / 2 - z)))
            rx, ry, rw, rh = RECT["flag"]
            lm_lib.lm_quad(g, [v(l, -lh / 2), v(r, -lh / 2), v(r, lh / 2), v(l, lh / 2)], SLOT, (rx + t(l) * rw, ry, (t(r) - t(l)) * rw, rh))
        c = top + n * (0.045 * s) - Vector((0, 0, hh / 2))
        if kind == "tr":
            disc = lambda x, r, k, m=14: [tuple(c + n * (k * s) + d * (x + r * math.cos(i * 2 * math.pi / m)) + Vector((0, 0, r * math.sin(i * 2 * math.pi / m)))) for i in range(m)]
            g.face(disc(hh * 0.5, hh * 0.25, 0.0), "white", tuple(n * s))
            g.face(disc(hh * 0.5625, hh * 0.2, 0.012), "red", tuple(n * s))
            sr = hh * 0.125
            st = [tuple(c + n * (0.012 * s) + d * (hh * 0.795 + (sr if i % 2 == 0 else sr * 0.4) * math.cos(math.pi + i * math.pi / 5)) +
                        Vector((0, 0, (sr if i % 2 == 0 else sr * 0.4) * math.sin(i * math.pi / 5)))) for i in range(10)]
            g.face(st, "white", tuple(n * s))
