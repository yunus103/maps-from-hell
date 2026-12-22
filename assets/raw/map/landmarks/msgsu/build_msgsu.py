# Mimar Sinan Güzel Sanatlar Üniversitesi, Fındıklı: the historic seafront palace (Cemile Sultan Sarayı, one of the
# Çifte Saraylar, later the Ottoman parliament) on the quay with its three white penthouses, the lower second palace to
# the north-east joined by the white glazed link that carries the university's lettering, the garden on the land side
# behind a stone-and-iron fence along Meclis-i Mebusan Caddesi, and the main gate: two marble name walls splayed so
# that each one faces a driving direction. Replaces the old plain block lm_msgsu.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/msgsu/build_msgsu.py
# Writes msgsu.blend (LM_VIS / LM_COL / LM_FAR) and patch.json. The atlas (slot 9) comes from make_atlas.py.
#
# Frame: s runs along the quay toward Tophane (south-west), t inland from the quay edge, z up. The palace's sea
# front follows the 13-part rhythm of the real facade (refs/msgsu/01_sea_facade.jpg): four pavilions with pediment
# hoods on their centre windows, three triplets of tall arched windows, two-window links between them, a
# semi-basement on the quay, two tall storeys, a frieze, a cornice and a terracotta hip roof with pavilion hips.
# The land side follows refs/msgsu/06 and 09: pavilions stepping well forward, windows in grey stone strips.
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
import lm_lib  # noqa: E402  (also puts the kit folder on the path)
import street_trees  # noqa: E402
import kit_lib  # noqa: E402
from kit_lib import Fr  # noqa: E402
import kit_modules as KM  # noqa: E402
import kit_modules2 as KM2  # noqa: E402
import kit_modules3 as KM3  # noqa: E402

GROUP, SLOT = "msgsu", 9
RECT = {"logo": (4, 4, 248, 162), "flag": (260, 4, 126, 84), "uniflag": (390, 4, 118, 79), "rail": (4, 174, 252, 156),
        "durak": (4, 338, 250, 150), "banner_w": (260, 92, 118, 354), "banner_n": (384, 92, 118, 354)}
SERIF = "C:/Windows/Fonts/timesbd.ttf"
SANS = "C:/Windows/Fonts/segoeuib.ttf"
NAVY = "screen"

# Building colours: (kit swatch, vertex tint). Pale lemon render, blue-grey stone grid, white marble (refs 03, 06, 07).
PAINT = {
    "m_wall": ("trim", (1.0, 0.94, 0.76)),
    "m_plinth": ("trim", (0.88, 0.83, 0.73)),
    "m_grid": ("metal_light", (0.70, 0.765, 0.86)),
    "m_grid_l": ("metal_light", (0.84, 0.88, 0.95)),
    "m_marble": ("metal_light", (1.0, 1.0, 1.0)),
    "m_post": ("metal_light", (0.80, 0.80, 0.78)),
    "m_roof": ("roof", (0.80, 0.72, 0.70)),
    "m_ridge": ("roof", (0.95, 0.90, 0.88)),
    "m_slat": ("wood_dark", (1.15, 0.80, 0.78)),
    "m_bronze": ("steel", (0.40, 0.44, 0.47)),
    "m_navy": ("screen", (0.42, 0.42, 1.0)),
    "glass": ("glass", (0.66, 0.76, 0.94)),
    "glassLit": ("glassLit", (0.66, 0.76, 0.94)),
    "glassLit2": ("glassLit2", (0.60, 0.72, 0.92)),
    "glassLit3": ("glassLit3", (0.70, 0.78, 0.94)),
    "shopGlass": ("shopGlass", (0.72, 0.84, 0.98)),
}


class G(kit_lib.G):
    """kit_lib.G with the building colours above usable as swatch names."""

    def face(s, pts, sw, *a, **k):
        if sw in PAINT:
            sw, tint = PAINT[sw]
            old, s.tint = s.tint, tint
            super().face(pts, sw, *a, **k)
            s.tint = old
        else:
            super().face(pts, sw, *a, **k)


# ---------------------------------------------------------------- frame
C0 = Vector((-500.2, -548.0))
US = Vector((-0.8272, -0.5620))          # along the quay, toward Tophane
NI = Vector((-0.5620, 0.8272))           # inland
NAX = {"P": 3, "C": 2, "A": 3}
PITCH, PIL = 2.3, 0.45
WALL, GRID, ROOF = "m_wall", "m_grid", "m_roof"
SKIRT = -0.9
# storey heights above the floor datum Z0
Z_PL, Z_B1, Z_F1, Z_M0, Z_M1, Z_F2, Z_FR, Z_C0, Z_C1, Z_EAVE = 3.0, 3.3, 3.85, 7.75, 8.3, 8.95, 12.55, 13.55, 13.8, 14.2
WIN_W, WIN_H = 1.3, 3.0
EAVE_O = 0.85
PITCH_R = math.radians(21.0)


class Block:
    """One wing: sections along the quay from s0, plan depth t0..t1, k = vertical scale of the storey heights."""

    def __init__(b, s0, t0, t1, kinds, proj, k=1.0, plain=False):
        b.s0, b.t0, b.t1, b.k, b.proj, b.plain = s0, t0, t1, k, proj, plain
        b.secs, a = [], 0.0
        for kd in kinds:
            w = NAX[kd] * PITCH + 2 * PIL
            b.secs.append((kd, a, a + w))
            a += w
        b.L, b.s1, b.D = a, s0 + a, t1 - t0

    def eave(b):
        return Z_EAVE * b.k


S_MID = 50.0
_L = sum(NAX[k] * PITCH + 2 * PIL for k in "PCACPCACPCACP")
MAIN = Block(S_MID - _L / 2, 7.0, 29.0, "PCACPCACPCACP",
             {"sea": {"P": 1.0, "A": 0.35, "C": 0.0}, "land": {"P": 2.6, "A": 0.24, "C": 0.0}})
S0, S1, T0, T1, D = MAIN.s0, MAIN.s1, MAIN.t0, MAIN.t1, MAIN.D
NE_L = 3 * (3 * PITCH + 2 * PIL) + 2 * (2 * PITCH + 2 * PIL)
LINK_W = 9.8
ANNEX = Block(S0 - LINK_W - NE_L, 13.0, 27.0, "PCPCP",
              {"sea": {"P": 0.7, "C": 0.0}, "land": {"P": 1.4, "C": 0.0}}, k=0.88, plain=True)


class FrZ(Fr):
    """Wall frame whose heights are scaled by k (the lower wing reuses the palace's storey heights)."""

    def __init__(s, origin, u, k=1.0):
        super().__init__(origin, u)
        s.k = k

    def p(s, a, z, o=0.0):
        return super().p(a, z * s.k, o)


def W(s, t, z=0.0):
    p = C0 + US * s + NI * t
    return (p.x, p.y, z)


def W2(s, t):
    p = C0 + US * s + NI * t
    return (p.x, p.y)


def st_of(x, y):
    v = Vector((x, y)) - C0
    return v.dot(US), v.dot(NI)


# ---------------------------------------------------------------- ground (read from the render context, never written)
def load_ground():
    path = os.path.join(HERE, "context.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.meshes = [m for m in src.meshes if m.startswith(("city_land", "city_sidewalk", "city_road"))]
    trees = []
    for me in dst.meshes:
        if me is None:
            continue
        trees.append(BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons]))
        bpy.data.meshes.remove(me)
    return trees


GROUND = []


def ground(x, y):
    best = None
    for t in GROUND:
        hit = t.ray_cast(Vector((x, y, 60.0)), Vector((0, 0, -1)))
        if hit[0] is not None and (best is None or hit[0].z > best):
            best = hit[0].z
    return 0.2 if best is None else best


# ---------------------------------------------------------------- generic helpers
def obox(g, c, u, hx, hy, z0, z1, sw, shade=1.0, bottom=False, top=True, zr=None):
    """Box centred on c (x, y), local x along unit u, half sizes hx, hy, from z0 to z1."""
    u = Vector(u).normalized()
    n = Vector((-u.y, u.x))
    ring = lambda z: [(c[0] + u.x * a + n.x * b, c[1] + u.y * a + n.y * b, z) for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    r0, r1 = ring(z0), ring(z1)
    cc = (c[0], c[1], (z0 + z1) / 2)
    for i in range(4):
        j = (i + 1) % 4
        pts = [r0[i], r0[j], r1[j], r1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(3)]
        g.face(pts, sw, (fc[0] - cc[0], fc[1] - cc[1], 0), zr, shade)
    if top:
        g.face(r1, sw, (0, 0, 1), zr, shade)
    if bottom:
        g.face(r0, sw, (0, 0, -1), zr, shade)


def shifted(F, o):
    return FrZ(F.p(0, 0, o), F.u, getattr(F, "k", 1.0))


def quad(g, F, a0, a1, z0, z1, o, sw, shade=1.0, nrm=None):
    g.face([F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], sw, tuple(nrm or F.n), shade=shade)


def front_box(g, F, a0, a1, z0, z1, o0, o1, sw, shade=1.0, sides=True, top=True, bottom=False):
    """Moulding proud of a wall: front face, optional ends / top / bottom (no back)."""
    skip = ["back"]
    if not sides:
        skip += ["left", "right"]
    if not top:
        skip.append("top")
    if not bottom:
        skip.append("bottom")
    g.fbox(F, a0, a1, z0, z1, o0, o1, sw, skip=tuple(skip), shade=shade)


def atlas_quad(g, pts, key, shade=1.0, two_sided=False, rot=0):
    """pts = bl, br, tr, tl; rot rotates the image by 90 degree steps (hanging flags)."""
    pts = list(pts)
    pts = pts[rot:] + pts[:rot]
    lmq(g, pts, RECT[key], shade, two_sided)


def lmq(g, pts, rect, shade=1.0, two_sided=False, mirror=False):
    """lm_quad; the back of a two-sided quad is its own quad 4 mm behind, since to_mesh's remove_doubles would weld a
    reversed copy onto the front and drop it. The back maps the image unmirrored (signs read from both sides) unless
    mirror (cloth: a flag split into panels must stay whole from behind)."""
    lm_lib.lm_quad(g, pts, SLOT, rect, shade=shade)
    if not two_sided:
        return
    p = [Vector(q) for q in pts]
    n = (p[1] - p[0]).cross(p[3] - p[0]).normalized() * 0.004
    if not mirror:
        lm_lib.lm_quad(g, [tuple(p[1] - n), tuple(p[0] - n), tuple(p[3] - n), tuple(p[2] - n)], SLOT, rect, shade=shade)
        return
    x, y, w, h = rect
    uvs = [lm_lib.lm_uv(SLOT, x, y + h), lm_lib.lm_uv(SLOT, x + w, y + h), lm_lib.lm_uv(SLOT, x + w, y), lm_lib.lm_uv(SLOT, x, y)]
    back = [tuple(q - n) for q in p]
    g._push(back[::-1], uvs[::-1], [g._col(q, shade) for q in back[::-1]], lm_lib.SLOT_M_LM, False)


# ---------------------------------------------------------------- windows
def lit(i):
    return ("glass", "glass", "glassLit", "glass", "glassLit2", "glass", "glassLit3")[i % 7]


def sash(g, F, a0, a1, z0, z1, o, cross=0.68):
    t = 0.05
    am, zt = (a0 + a1) / 2, z0 + (z1 - z0) * cross
    quad(g, F, am - t, am + t, z0, z1, o, "white")                       # mullion
    quad(g, F, a0, a1, zt - t, zt + t, o, "white")                       # transom
    quad(g, F, a0, a0 + 0.07, z0, z1, o, "white")
    quad(g, F, a1 - 0.07, a1, z0, z1, o, "white")


def win_rect(g, F, a, z0, w, h, idx, hood=None, frame="m_grid_l", ac=False):
    """Seafront window: moulded surround, sill, optional cornice or pediment hood."""
    a0, a1, z1 = a - w / 2, a + w / 2, z0 + h
    KM.reveal(g, F, a0, a1, z0, z1, 0.3, WALL)
    KM.glass(g, F, a0, a1, z0, z1, -0.3, lit(idx))
    sash(g, F, a0, a1, z0, z1, -0.25)
    fw = 0.15
    quad(g, F, a0 - fw, a0, z0, z1 + fw, 0.04, frame)                    # frame
    quad(g, F, a1, a1 + fw, z0, z1 + fw, 0.04, frame)
    quad(g, F, a0, a1, z1, z1 + fw, 0.04, frame)
    front_box(g, F, a0 - 0.17, a1 + 0.17, z0 - 0.12, z0, 0.0, 0.17, frame, bottom=True)   # sill
    if hood in ("cornice", "pediment"):
        front_box(g, F, a0 - 0.3, a1 + 0.3, z1 + 0.2, z1 + 0.34, 0.0, 0.36 if hood == "pediment" else 0.24, frame,
                  bottom=True)
    if hood == "pediment":
        zb = z1 + 0.34
        tri0 = [F.p(a0 - 0.34, zb, 0.0), F.p(a1 + 0.34, zb, 0.0), F.p(a, zb + 0.78, 0.0)]
        tri1 = [F.p(a0 - 0.34, zb, 0.36), F.p(a1 + 0.34, zb, 0.36), F.p(a, zb + 0.78, 0.36)]
        g.face(tri1, frame, tuple(F.n))
        g.face([tri0[0], tri0[2], tri1[2], tri1[0]], frame, tuple(Vector(F.n) * 0.2 + Vector((0, 0, 1)) - F.u * 0.5), shade=1.05)
        g.face([tri0[2], tri0[1], tri1[1], tri1[2]], frame, tuple(Vector(F.n) * 0.2 + Vector((0, 0, 1)) + F.u * 0.5), shade=1.05)
        g.face([F.p(a - 0.42, zb + 0.1, 0.385), F.p(a + 0.42, zb + 0.1, 0.385), F.p(a, zb + 0.5, 0.385)], WALL, tuple(F.n), shade=0.85)
    if ac:      # the split units under the real building's windows
        g.fbox(F, a - 0.36, a + 0.36, z0 - 0.78, z0 - 0.22, 0.02, 0.32, "white", skip=("back",), shade=0.92)
        quad(g, F, a - 0.3, a + 0.12, z0 - 0.72, z0 - 0.28, 0.34, "steel", 0.7)


def win_strip(g, F, a, z0, w, h, zbot, ztop, idx, side=0.3):
    """Land-side window (refs 06, 09): the opening sits in a raised strip of grey stone running from string course to
    string course, with a sunk apron under the sill."""
    a0, a1, z1 = a - w / 2, a + w / 2, z0 + h
    o = 0.09
    KM.reveal(g, shifted(F, o), a0, a1, z0, z1, 0.36, GRID)
    KM.glass(g, F, a0, a1, z0, z1, -0.27, lit(idx))
    sash(g, F, a0, a1, z0, z1, -0.22, 0.55)
    for b0, b1, c0, c1 in ((a0 - side, a0, zbot, ztop), (a1, a1 + side, zbot, ztop), (a0, a1, z1, ztop), (a0, a1, zbot, z0)):
        quad(g, F, b0, b1, c0, c1, o, GRID, 1.0 if c1 != z0 else 0.94)
    for at, s in ((a0 - side, -1), (a1 + side, 1)):
        g.face([F.p(at, zbot, 0), F.p(at, zbot, o), F.p(at, ztop, o), F.p(at, ztop, 0)], GRID, tuple(F.u * s), shade=0.85)
    g.face([F.p(a0 - side, ztop, 0), F.p(a1 + side, ztop, 0), F.p(a1 + side, ztop, o), F.p(a0 - side, ztop, o)], GRID, (0, 0, 1))
    front_box(g, F, a0 - 0.06, a1 + 0.06, z0 - 0.1, z0, o, o + 0.13, "m_grid_l", bottom=True)


def arch_pts(a, zs, r, n=6):
    return [(a - r * math.cos(math.pi * i / n), zs + r * math.sin(math.pi * i / n)) for i in range(n + 1)]


def win_arch(g, F, a, z0, w, zs, idx, frame="m_grid_l"):
    """Tall round-arched window: straight jambs to the springing zs, semicircular head (radius w / 2)."""
    r = w / 2
    a0, a1 = a - r, a + r
    arc = arch_pts(a, zs, r)
    dep = 0.32
    g.face([F.p(a0, z0, 0), F.p(a0, z0, -dep), F.p(a0, zs, -dep), F.p(a0, zs, 0)], WALL, tuple(F.u), shade=0.78)
    g.face([F.p(a1, z0, 0), F.p(a1, z0, -dep), F.p(a1, zs, -dep), F.p(a1, zs, 0)], WALL, tuple(-F.u), shade=0.78)
    g.face([F.p(a0, z0, 0), F.p(a1, z0, 0), F.p(a1, z0, -dep), F.p(a0, z0, -dep)], WALL, (0, 0, 1), shade=0.9)
    for (x0, y0), (x1, y1) in zip(arc[:-1], arc[1:]):
        mx, my = (x0 + x1) / 2 - a, (y0 + y1) / 2 - zs
        nrm = Vector(F.u) * (-mx) + Vector((0, 0, -my))
        g.face([F.p(x0, y0, 0), F.p(x1, y1, 0), F.p(x1, y1, -dep), F.p(x0, y0, -dep)], WALL, tuple(nrm), shade=0.68)
    gl = lit(idx)
    zr = (F.o.z + z0, F.o.z + zs + r)
    g.face([F.p(a0, z0, -dep), F.p(a1, z0, -dep), F.p(a1, zs, -dep), F.p(a0, zs, -dep)], gl, tuple(F.n), zr=zr)
    g.face([F.p(x, y, -dep) for x, y in arc], gl, tuple(F.n), zr=zr)
    t = 0.05
    quad(g, F, a - t, a + t, z0, zs + r - 0.03, -dep + 0.05, "white")
    quad(g, F, a0, a1, zs - t, zs + t, -dep + 0.05, "white")
    quad(g, F, a0, a1, z0 + (zs - z0) * 0.45 - t, z0 + (zs - z0) * 0.45 + t, -dep + 0.05, "white")
    fw = 0.16
    quad(g, F, a0 - fw, a0, z0, zs, 0.04, frame)
    quad(g, F, a1, a1 + fw, z0, zs, 0.04, frame)
    outer = arch_pts(a, zs, r + fw)
    for (x0, y0), (x1, y1), (u0, v0), (u1, v1) in zip(arc[:-1], arc[1:], outer[:-1], outer[1:]):
        g.face([F.p(x0, y0, 0.04), F.p(u0, v0, 0.04), F.p(u1, v1, 0.04), F.p(x1, y1, 0.04)], frame, tuple(F.n))
    front_box(g, F, a - 0.13, a + 0.13, zs + r - 0.05, zs + r + 0.3, 0.0, 0.1, frame, 1.05, bottom=True)          # keystone
    front_box(g, F, a0 - 0.17, a1 + 0.17, z0 - 0.12, z0, 0.0, 0.17, frame, bottom=True)


def spandrels(g, F, a, zs, r, ztop, sw):
    """Wall above an arched window's head up to ztop (the hole was cut as a rectangle to ztop)."""
    arc = arch_pts(a, zs, r)
    half = len(arc) // 2
    left = arc[:half + 1]
    right = arc[half:]
    g.face([F.p(a - r, ztop)] + [F.p(x, y) for x, y in left] + [F.p(a, ztop)], sw, tuple(F.n))
    g.face([F.p(a, ztop)] + [F.p(x, y) for x, y in right] + [F.p(a + r, ztop)], sw, tuple(F.n))


# ---------------------------------------------------------------- the wings
BANDS = ((Z_PL, Z_B1, 0.16, GRID, 1.0), (Z_M0, Z_M0 + 0.18, 0.1, GRID, 0.95), (Z_M0 + 0.18, Z_M1, 0.2, GRID, 1.04),
         (Z_FR - 0.02, Z_FR + 0.12, 0.12, GRID, 0.98), (Z_C0, Z_C1, 0.26, GRID, 0.96), (Z_C1, Z_EAVE, 0.55, "m_grid_l", 1.0))


def bands(g, F, a0, a1, e0, e1, dz=0.0):
    """String courses and cornice along a wall, e0 / e1: extend past the corner by the band's own projection."""
    for z0, z1, bp, sw, sh in BANDS:
        g.fbox(F, a0 - (bp if e0 else 0), a1 + (bp if e1 else 0), z0 + dz, z1 + dz, 0.0, bp, sw, skip=("back",), shade=sh)


def occlusion(b, z0):
    """Per-vertex soft shade under the string course and the cornice, darker foot (kit_lib.G.grime)."""
    marks = ((z0 + Z_C0 * b.k, 0.72), (z0 + Z_M0 * b.k, 0.86), (z0 + Z_PL * b.k, 0.92), (z0 + SKIRT * b.k, 0.7))

    def fn(p, fc):
        for z, k in marks:
            if abs(p[2] - z) < 0.03 and fc[2] < z + 0.05 or (z == marks[3][0] and abs(p[2] - z) < 0.03):
                return k
        return 1.0
    return fn


def facade(g, F, b, side):
    """One long facade of block b, a from 0 to L on frame F (origin on the link-wall line at floor datum)."""
    pr_of = b.proj[side]
    n_sec = len(b.secs)
    for i, (kind, a0, a1) in enumerate(b.secs):
        pr = pr_of[kind]
        Fs = shifted(F, pr)
        axes = [a0 + PIL + PITCH * (j + 0.5) for j in range(NAX[kind])]
        arched = side == "sea" and kind == "A"
        centre = i == n_sec // 2 and not b.plain
        door = centre and side == "land"
        holes_pl, holes_up = [], []
        # ---- plinth storey
        for ax in axes:
            if side == "sea":
                holes_pl.append((ax - 0.75, ax + 0.75, 0.0, 2.75) if centre else (ax - 0.45, ax + 0.45, 1.05, 1.95))
            elif not centre:
                holes_pl.append((ax - 0.5, ax + 0.5, 1.0, 2.2))
        if door:
            holes_pl.append((a0 + 0.55, a1 - 0.55, 0.0, Z_PL))
        KM.wall_holes(g, Fs, a0, a1, SKIRT, Z_PL, holes_pl, "m_plinth", shade=0.97)
        for (h0, h1, z0, z1) in holes_pl:
            if side == "sea" and centre:      # glass doors to the quay
                KM.reveal(g, Fs, h0, h1, z0, z1, 0.25, "m_plinth")
                KM.glass(g, Fs, h0, h1, z0, z1, -0.25, "shopGlass")
                quad(g, Fs, (h0 + h1) / 2 - 0.04, (h0 + h1) / 2 + 0.04, z0, z1, -0.2, "white")
                quad(g, Fs, h0, h1, 2.05, 2.13, -0.2, "white")
            elif door:
                KM.reveal(g, Fs, h0, h1, z0, z1, 0.5, GRID)
            else:
                KM.reveal(g, Fs, h0, h1, z0, z1, 0.26, "m_plinth")
                KM.glass(g, Fs, h0, h1, z0, z1, -0.26, "glass")
                for q0, q1, r0, r1 in ((h0 - 0.12, h0, z0 - 0.12, z1 + 0.12), (h1, h1 + 0.12, z0 - 0.12, z1 + 0.12),
                                       (h0, h1, z1, z1 + 0.12), (h0, h1, z0 - 0.12, z0)):
                    quad(g, Fs, q0, q1, r0, r1, 0.035, GRID)
                for k in (0.3, 0.7):
                    ax = h0 + (h1 - h0) * k
                    quad(g, Fs, ax - 0.03, ax + 0.03, z0, z1, -0.08, "metal")
        if side == "sea":
            for zg in (0.55, 2.45):      # rusticated lines, a small real step so they hold from a distance
                x = a0
                for c0, c1 in sorted((h[0] - 0.12, h[1] + 0.12) for h in holes_pl if h[2] - 0.1 < zg < h[3] + 0.15) + [(a1, a1)]:
                    if c0 > x + 0.05:
                        quad(g, Fs, x, c0, zg - 0.03, zg + 0.03, 0.025, "m_plinth", 0.78)
                    x = max(x, c1)
        # ---- the two main storeys
        rows = ((0, Z_F1, Z_B1, Z_M0), (1, Z_F2, Z_M1, Z_FR))
        for fl, zb, zbot, ztop in rows:
            if door and fl == 0:
                continue
            for ax in axes:
                holes_up.append((ax - WIN_W / 2, ax + WIN_W / 2, zb, zb + WIN_H + (0.55 if arched else 0.0)))
        if door:
            holes_up.append((a0 + 0.55, a1 - 0.55, Z_PL, Z_M0))
        KM.wall_holes(g, Fs, a0, a1, Z_PL, Z_C0, holes_up, WALL)
        for fl, zb, zbot, ztop in rows:
            if door and fl == 0:
                continue
            for j, ax in enumerate(axes):
                idx = int(a0 * 7 + j * 3 + fl * 5)
                if arched:
                    zs = zb + WIN_H + 0.55 - WIN_W / 2
                    win_arch(g, Fs, ax, zb, WIN_W, zs, idx)
                    spandrels(g, Fs, ax, zs, WIN_W / 2, zb + WIN_H + 0.55, WALL)
                elif side == "land":
                    win_strip(g, Fs, ax, zb, WIN_W, WIN_H, zbot, ztop, idx)
                else:
                    hood = "cornice" if kind == "C" and fl == 0 else None
                    if kind == "P":
                        hood = "pediment" if j == 1 else "cornice"
                    win_rect(g, Fs, ax, zb, WIN_W, WIN_H, idx, hood=None if b.plain else hood,
                             ac=kind == "C" and (i * 3 + j + fl) % 4 == 0)
                if fl == 1:      # frieze panel over the upper window
                    quad(g, Fs, ax - 0.62, ax + 0.62, Z_FR + 0.26, Z_C0 - 0.24, 0.035, "m_plinth" if side == "sea" else GRID, 0.95)
        # ---- pilasters (per storey), giant corner pilasters on the pavilions
        pil = []
        if kind == "P":
            for p0, p1 in ((a0, a0 + PIL + 0.2), (a1 - PIL - 0.2, a1)):
                front_box(g, Fs, p0, p1, Z_B1, Z_FR, 0.0, 0.26, GRID, 1.06, top=False)
                front_box(g, Fs, p0 - 0.05, p1 + 0.05, Z_FR - 0.22, Z_FR, 0.0, 0.32, "m_grid_l", 1.05, bottom=True)
        else:
            pil = [(a0, a0 + PIL), (a1 - PIL, a1)]
        if kind == "A" and side == "sea":
            pil += [(a0 + PIL + PITCH * j - 0.17, a0 + PIL + PITCH * j + 0.17) for j in (1, 2)]
        for p0, p1 in pil:
            if not door:
                front_box(g, Fs, p0, p1, Z_B1, Z_M0, 0.0, 0.14, GRID, top=False)
            front_box(g, Fs, p0, p1, Z_M1, Z_FR, 0.0, 0.14, GRID, top=False)
            front_box(g, Fs, p0 - 0.04, p1 + 0.04, Z_FR - 0.18, Z_FR, 0.0, 0.19, "m_grid_l", 1.04, bottom=True)   # capital
        # ---- string courses; returns where this section stands proud of its neighbours
        prl = pr_of[b.secs[i - 1][0]] if i else None
        prr = pr_of[b.secs[i + 1][0]] if i < n_sec - 1 else None
        bands(g, Fs, a0, a1, i == 0 or prl < pr, i == n_sec - 1 or prr < pr)
        for prn, at, left in ((prl, a0, True), (prr, a1, False)):
            if prn is None or prn >= pr:
                continue
            dep = pr - prn
            Fr_ = FrZ(F.p(at, 0, prn if left else pr), F.n if left else -F.n, b.k)
            cen = dep / 2
            win = dep > 2.0
            hp = [(cen - 0.4, cen + 0.4, 1.0, 2.2)] if win else []
            hu = [(cen - 0.5, cen + 0.5, zb, zb + WIN_H) for zb in (Z_F1, Z_F2)] if win else []
            KM.wall_holes(g, Fr_, 0.0, dep, SKIRT, Z_PL, hp, "m_plinth", shade=0.92)
            KM.wall_holes(g, Fr_, 0.0, dep, Z_PL, Z_C0, hu, WALL, shade=0.95)
            for h0, h1, z0, z1 in hp:
                KM.reveal(g, Fr_, h0, h1, z0, z1, 0.26, "m_plinth")
                KM.glass(g, Fr_, h0, h1, z0, z1, -0.26, "glass")
            if win:
                win_strip(g, Fr_, cen, Z_F1, 1.0, WIN_H, Z_B1, Z_M0, i, 0.24)
                win_strip(g, Fr_, cen, Z_F2, 1.0, WIN_H, Z_M1, Z_FR, i + 2, 0.24)
                c0, c1 = (dep - 0.5, dep) if left else (0.0, 0.5)
                front_box(g, Fr_, c0, c1, Z_B1, Z_FR, 0.0, 0.26, GRID, 1.0, top=False)
            for z0, z1, bp, sw, sh in BANDS:
                g.fbox(Fr_, 0.0, dep, z0 + 0.004, z1 - 0.004, 0.0, bp, sw, skip=("back", "left", "right"), shade=sh)
        # long Turkish flags hung from the cornice on the sea front (refs/msgsu/04_night_flags.jpg)
        if side == "sea" and not b.plain and i in (1, 5, 7, 11):
            am, o, zt = (a0 + a1) / 2, 0.36, Z_C0 - 0.1
            atlas_quad(g, [Fs.p(am - 0.75, zt - 3.0, o), Fs.p(am + 0.75, zt - 3.0, o), Fs.p(am + 0.75, zt, o),
                           Fs.p(am - 0.75, zt, o)], "flag", rot=3, two_sided=True)
            g.fbox(Fs, am - 0.85, am + 0.85, zt - 0.03, zt + 0.05, 0.0, o + 0.03, "metal", skip=("back",))


def end_facade(g, F, b, a_lo, a_hi, mode):
    """Short end wall. mode: 'windows' (six axes), 'blank' (hidden behind the link up to its roof), 'sign' (lower
    windows, the university's name above the string course)."""
    axes = [a_lo + (a_hi - a_lo) * (j + 0.5) / 6 for j in range(6)] if mode == "windows" else []
    if mode == "sign":
        axes = [a_lo + (a_hi - a_lo) * (j + 0.5) / 4 for j in range(4)]
    holes_pl = [(ax - 0.45, ax + 0.45, 1.05, 1.95) for ax in axes]
    KM.wall_holes(g, F, a_lo, a_hi, SKIRT, Z_PL, holes_pl, "m_plinth", shade=0.93)
    for h0, h1, z0, z1 in holes_pl:
        KM.reveal(g, F, h0, h1, z0, z1, 0.22, "m_plinth")
        KM.glass(g, F, h0, h1, z0, z1, -0.22, "glass")
    rows = [(Z_F1, Z_B1, Z_M0)] + ([(Z_F2, Z_M1, Z_FR)] if mode == "windows" else [])
    holes = [(ax - WIN_W / 2, ax + WIN_W / 2, r[0], r[0] + WIN_H) for r in rows for ax in axes]
    KM.wall_holes(g, F, a_lo, a_hi, Z_PL, Z_C0, holes, WALL)
    for zb, zbot, ztop in rows:
        for j, ax in enumerate(axes):
            win_strip(g, F, ax, zb, WIN_W, WIN_H, zbot, ztop, j * 3 + int(zb))
    mid = (a_lo + a_hi) / 2
    for p0, p1 in ((a_lo, a_lo + 0.65), (a_hi - 0.65, a_hi)) + (((mid - 0.22, mid + 0.22),) if mode == "windows" else ()):
        front_box(g, F, p0, p1, Z_B1, Z_FR, 0.0, 0.24, GRID, top=False)
    for z0, z1, bp, sw, sh in BANDS:
        g.fbox(F, a_lo - 0.02, a_hi + 0.02, z0 + 0.003, z1 + 0.003, 0.0, bp, sw, skip=("back",), shade=sh)
    if mode == "sign":
        quad(g, F, a_lo + 1.0, a_hi - 1.0, Z_M1 + 0.25, Z_FR - 0.3, 0.05, "m_marble", 0.98)
        for q0, q1, r0, r1 in ((a_lo + 0.85, a_hi - 0.85, Z_M1 + 0.1, Z_M1 + 0.25), (a_lo + 0.85, a_hi - 0.85, Z_FR - 0.3, Z_FR - 0.15),
                               (a_lo + 0.85, a_lo + 1.0, Z_M1 + 0.25, Z_FR - 0.3), (a_hi - 1.0, a_hi - 0.85, Z_M1 + 0.25, Z_FR - 0.3)):
            front_box(g, F, q0, q1, r0, r1, 0.0, 0.12, GRID, bottom=True)


def name_sign(g, F, am, z_mid, o, owl_w, cap, font=SANS, w_max=99.0, depth=0.0):
    """The university's lock-up: owl left, the name in three lines, navy."""
    lines = ("MİMAR SİNAN", "GÜZEL SANATLAR", "ÜNİVERSİTESİ")
    tw = min(w_max, cap * 11.6)
    gap = owl_w * 0.16
    x0 = am - (owl_w + gap + tw) / 2
    oh = owl_w / 1.53
    atlas_quad(g, [F.p(x0, z_mid - oh / 2, o + 0.03), F.p(x0 + owl_w, z_mid - oh / 2, o + 0.03),
                   F.p(x0 + owl_w, z_mid + oh / 2, o + 0.03), F.p(x0, z_mid + oh / 2, o + 0.03)], "logo")
    for k, t in enumerate(lines):
        # the glyph box includes the dots of İ / Ü: 1.28 x the cap height
        letters(g, t, F, x0 + owl_w + gap, z_mid + (1 - k) * cap * 1.55 + 0.1 * cap, o, cap * 1.28, tw, font, depth)


def simplify(pts, eps):
    """Douglas-Peucker on a closed contour."""
    def dp(q):
        if len(q) < 3:
            return q
        a, b = q[0], q[-1]
        d = b - a
        ln = max(1e-9, d.length)
        dist = [abs(d.x * (r.y - a.y) - d.y * (r.x - a.x)) / ln if ln > 1e-6 else (r - a).length for r in q[1:-1]]
        k = max(range(len(dist)), key=dist.__getitem__)
        return [a, b] if dist[k] < eps else dp(q[:k + 2])[:-1] + dp(q[k + 1:])
    far = max(range(len(pts)), key=lambda i: (pts[i] - pts[0]).length)
    return dp(pts[:far + 1])[:-1] + dp(pts[far:] + pts[:1])[:-1]


GLYPHS = {}


def text_mesh(text, font, eps=0.022):
    """Lettering as a light flat mesh (em units, centred): font outlines with their curves thinned out.
    Returns verts, triangles, contour edges (outward side on the right of a -> b)."""
    key = (text, font, eps)
    if key in GLYPHS:
        return GLYPHS[key]
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = text
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    src = ob.evaluated_get(dg).to_curve(dg)
    flat = bpy.data.curves.new("txt_flat", "CURVE")
    flat.dimensions, flat.fill_mode = "2D", "BOTH"
    for sp in src.splines:
        pts = []
        bz = sp.bezier_points
        for i, p in enumerate(bz):
            q = bz[(i + 1) % len(bz)]
            for k in range(4):
                t = k / 4
                c = p.co * (1 - t) ** 3 + p.handle_right * 3 * t * (1 - t) ** 2 + q.handle_left * 3 * t * t * (1 - t) + q.co * t ** 3
                pts.append(Vector((c.x, c.y)))
        clean = [p for i, p in enumerate(pts) if (p - pts[i - 1]).length > 1e-5]
        pts = simplify(clean, eps)
        if len(pts) < 3:
            continue
        ns = flat.splines.new("POLY")
        ns.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            ns.points[i].co = (p.x, p.y, 0, 1)
        ns.use_cyclic_u = True
    ob.evaluated_get(dg).to_curve_clear()
    of = bpy.data.objects.new("txt_flat", flat)
    bpy.context.scene.collection.objects.link(of)
    dg = bpy.context.evaluated_depsgraph_get()
    me = of.evaluated_get(dg).to_mesh()
    vs = [Vector((v.co.x, v.co.y)) for v in me.vertices]
    tris, count = [], {}
    for p in me.polygons:
        q = list(p.vertices)
        if sum(vs[q[i]].cross(vs[q[(i + 1) % len(q)]]) for i in range(len(q))) < 0:
            q.reverse()
        tris.append(q)
        for i in range(len(q)):
            e = (q[i], q[(i + 1) % len(q)])
            count[e] = 1
    edges = [e for e in count if (e[1], e[0]) not in count]
    of.evaluated_get(dg).to_mesh_clear()
    for o, d in ((ob, cu), (of, flat)):
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(d)
    GLYPHS[key] = (vs, tris, edges)
    return GLYPHS[key]


def letters(g, text, F, a_left, z, o, height, w_max, font, depth=0.05, sw="m_navy", shade=1.0):
    """Left-aligned lettering on frame F, height = glyph box height, depth > 0: raised letters with sides, depth 0:
    painted on, 2.5 cm off the wall."""
    vs, tris, edges = text_mesh(text, font)
    x0, x1 = min(v.x for v in vs), max(v.x for v in vs)
    y0, y1 = min(v.y for v in vs), max(v.y for v in vs)
    k = min(height / (y1 - y0), w_max / (x1 - x0))
    P = lambda i, d: F.p(a_left + (vs[i].x - x0) * k, z + (vs[i].y - (y0 + y1) / 2) * k, o + d)
    top = depth if depth > 0 else 0.025
    for q in tris:
        g.face([P(i, top) for i in q], sw, tuple(F.n), shade=shade)
    if depth > 0:
        for i, j in edges:
            e = vs[j] - vs[i]
            g.face([P(i, 0.0), P(j, 0.0), P(j, depth), P(i, depth)], sw, tuple(F.u * e.y + Vector((0, 0, -e.x))), shade=shade * 0.8)
    return k * (x1 - x0)


def tiled_slope(g, p0, p1, q1, q0, rows, cols, sw, nrm, seed, shade=1.0):
    """Roof slope (eave p0 -> p1, ridge q0 -> q1) in courses of slightly different tone: a painted tile roof."""
    r_ = random.Random(seed)
    p0, p1, q0, q1 = (Vector(v) for v in (p0, p1, q0, q1))
    at = lambda i, j: tuple(p0.lerp(p1, i / cols).lerp(q0.lerp(q1, i / cols), j / rows))
    for j in range(rows):
        for i in range(cols):
            k = shade * (0.93 + 0.11 * (j % 2) + r_.uniform(-0.045, 0.045))
            pts = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]
            if (Vector(pts[2]) - Vector(pts[3])).length < 1e-6:
                pts = pts[:3]
            g.face(pts, sw, nrm, shade=k)


def roof(g, b, z_e):
    """Hip roof over a wing + a hipped bump over every pavilion (same main pitch, so valleys meet cleanly)."""
    tp = math.tan(PITCH_R)
    s_lo, s_hi = b.s0 - EAVE_O, b.s1 + EAVE_O
    t_lo, t_hi = b.t0 - EAVE_O, b.t1 + EAVE_O
    run = (t_hi - t_lo) / 2
    zr = z_e + run * tp
    tm = (t_lo + t_hi) / 2
    r_lo, r_hi = s_lo + run, s_hi - run
    E = lambda s, t, z=z_e: W(s, t, z)
    rows = max(5, int(run / 1.25))
    cols = int((s_hi - s_lo) / 5.0)
    tiled_slope(g, E(s_lo, t_lo), E(s_hi, t_lo), E(r_hi, tm, zr), E(r_lo, tm, zr), rows, cols, ROOF, (-NI.x, -NI.y, 1.5), 1)
    tiled_slope(g, E(s_hi, t_hi), E(s_lo, t_hi), E(r_lo, tm, zr), E(r_hi, tm, zr), rows, cols, ROOF, (NI.x, NI.y, 1.5), 2, 0.97)
    tiled_slope(g, E(s_lo, t_hi), E(s_lo, t_lo), E(r_lo, tm, zr), E(r_lo, tm, zr), rows, 4, ROOF, (-US.x, -US.y, 1.5), 3, 0.98)
    tiled_slope(g, E(s_hi, t_lo), E(s_hi, t_hi), E(r_hi, tm, zr), E(r_hi, tm, zr), rows, 4, ROOF, (US.x, US.y, 1.5), 4, 0.95)
    cap = lambda p, q: g.beam(p, q, 0.34, 0.2, "m_ridge")
    cap(E(r_lo, tm, zr), E(r_hi, tm, zr))
    # corner pavilions carry the hips outward: the corner hip starts at the back of their own ridge
    hc = {sd: (b.secs[0][2] - b.secs[0][1] + 2 * EAVE_O) / 2 for sd in ("sea", "land")}
    for s, t, ds, dt, rr in ((s_lo, t_lo, 1, 1, r_lo), (s_lo, t_hi, 1, -1, r_lo), (s_hi, t_lo, -1, 1, r_hi), (s_hi, t_hi, -1, -1, r_hi)):
        h = hc["sea"]
        cap(E(s + ds * h, t + dt * h, z_e + h * tp), E(rr, tm, zr))
    # soffit and fascia
    g.face([E(s_lo, t_lo), E(s_hi, t_lo), E(s_hi, t_hi), E(s_lo, t_hi)], "stone_light", (0, 0, -1), shade=0.62)
    ring = [(s_lo, t_lo), (s_hi, t_lo), (s_hi, t_hi), (s_lo, t_hi)]
    for (sa, ta), (sb, tb) in zip(ring, ring[1:] + ring[:1]):
        mid = Vector(W2((sa + sb) / 2, (ta + tb) / 2)) - Vector(W2((s_lo + s_hi) / 2, tm))
        g.face([E(sa, ta, z_e - 0.24), E(sb, tb, z_e - 0.24), E(sb, tb, z_e + 0.02), E(sa, ta, z_e + 0.02)], "m_ridge",
               (mid.x, mid.y, 0), shade=0.7)
    # pavilion hips
    for side, sgn, t_wall in (("sea", -1, b.t0), ("land", 1, b.t1)):
        for i, (kind, a0, a1) in enumerate(b.secs):
            if kind != "P":
                continue
            corner = i in (0, len(b.secs) - 1)
            pr = b.proj[side][kind]
            sa, sb = (b.s1 - a0, b.s1 - a1) if side == "sea" else (b.s0 + a0, b.s0 + a1)
            s_l, s_r = min(sa, sb) - EAVE_O, max(sa, sb) + EAVE_O
            hw = (s_r - s_l) / 2
            sm = (s_l + s_r) / 2
            t_e = t_wall + sgn * (pr + EAVE_O)       # bump eave line
            t_me = t_wall + sgn * EAVE_O              # main eave line
            # at the corners the main pitch, so the outer slope runs on into the end hip without a step
            rise = hw * tp if corner else min(hw * math.tan(math.radians(36.0)), (zr - z_e) * 0.82)
            t_apex = t_e - sgn * hw
            t_back = t_me - sgn * (rise / tp)
            out = (NI.x * sgn, NI.y * sgn)
            top, bk = E(sm, t_apex, z_e + rise), E(sm, t_back, z_e + rise)
            tiled_slope(g, E(s_l, t_e), E(s_r, t_e), top, top, 4, 2, ROOF, (out[0], out[1], 1.5), 5, 1.02)
            g.face([E(s_l, t_e), top, bk, E(s_l, t_me)], ROOF, (US.x, US.y, 1.5) if US.dot(Vector(W2(s_l, 0)) - Vector(W2(sm, 0))) > 0
                   else (-US.x, -US.y, 1.5), shade=0.94)
            g.face([E(s_r, t_e), E(s_r, t_me), bk, top], ROOF, (US.x, US.y, 1.5) if US.dot(Vector(W2(s_r, 0)) - Vector(W2(sm, 0))) > 0
                   else (-US.x, -US.y, 1.5), shade=0.99)
            cap(top, bk)
            cap(E(s_l, t_e), top)
            cap(E(s_r, t_e), top)
            if pr < 0.05:        # flush with the wing: the main eave already carries the soffit and the fascia
                continue
            g.face([E(s_l, t_e), E(s_r, t_e), E(s_r, t_me), E(s_l, t_me)], "stone_light", (0, 0, -1), shade=0.62)
            for (pa, pb, nn) in (((s_l, t_e), (s_r, t_e), out), ((s_l, t_me), (s_l, t_e), (-US.x, -US.y)), ((s_r, t_e), (s_r, t_me), (US.x, US.y))):
                g.face([E(*pa, z_e - 0.24), E(*pb, z_e - 0.24), E(*pb, z_e + 0.02), E(*pa, z_e + 0.02)], "m_ridge", (nn[0], nn[1], 0), shade=0.7)
    return zr


def roof_z(b, z_e, s, t):
    """Height of the main slopes at plan point (s, t)."""
    m = min(t - b.t0 + EAVE_O, b.t1 + EAVE_O - t, s - b.s0 + EAVE_O, b.s1 + EAVE_O - s)
    return z_e + m * math.tan(PITCH_R)


def penthouses(g, z_e, zr):
    """The three white boxes on the ridge (refs 01, 03): 24-37 %, 44-57 % and 64-77 % of the front from the Tophane
    end, a row of windows to the sea and to the land, the last one with the sloped glazed top."""
    tm = (T0 + T1) / 2
    for i, (f0, f1) in enumerate(((0.24, 0.37), (0.44, 0.57), (0.64, 0.77))):
        sa, sb = S1 - MAIN.L * f1, S1 - MAIN.L * f0
        ta, tb = tm - 5.6, tm + 5.6
        zb = roof_z(MAIN, z_e, (sa + sb) / 2, ta) - 0.5
        zt = zr + 1.55
        fr = (Fr(W(sb, ta, zb), (-US.x, -US.y, 0)), Fr(W(sa, tb, zb), (US.x, US.y, 0)))
        h = zt - zb
        w = sb - sa
        for F in fr:
            holes = [(w * (0.12 + 0.2 * j), w * (0.12 + 0.2 * j) + w * 0.155, h - 1.75, h - 0.5) for j in range(4)]
            KM.wall_holes(g, F, 0, w, 0, h, holes, "m_marble", 0.98)
            for a0, a1, z0, z1 in holes:
                KM.reveal(g, F, a0, a1, z0, z1, 0.16, "m_marble")
                KM.glass(g, F, a0, a1, z0, z1, -0.16, "glass")
                quad(g, F, (a0 + a1) / 2 - 0.05, (a0 + a1) / 2 + 0.05, z0, z1, -0.12, "white")
        for F in (Fr(W(sa, ta, zb), (NI.x, NI.y, 0)), Fr(W(sb, tb, zb), (-NI.x, -NI.y, 0))):
            quad(g, F, 0, tb - ta, 0, h, 0, "m_marble", 0.9)
        cx, cy = W2((sa + sb) / 2, tm)
        obox(g, (cx, cy), US, w / 2 + 0.35, 5.95, zt, zt + 0.22, "m_grid_l", 1.0, bottom=True)
        if i == 2:       # sloped glazing with white bars
            r0 = [W(sa + 0.6, tm - 4.6, zt + 0.22), W(sb - 0.6, tm - 4.6, zt + 0.22), W(sb - 0.6, tm + 4.6, zt + 0.22), W(sa + 0.6, tm + 4.6, zt + 0.22)]
            r1 = [W(sa + 2.6, tm - 1.4, zt + 1.9), W(sb - 2.6, tm - 1.4, zt + 1.9), W(sb - 2.6, tm + 1.4, zt + 1.9), W(sa + 2.6, tm + 1.4, zt + 1.9)]
            g.prism(r0, r1, "shopGlass", True)
            for k in range(4):
                j = (k + 1) % 4
                for m in range(6 if k % 2 == 0 else 5):
                    f = m / (6 if k % 2 == 0 else 5)
                    a, c = Vector(r0[k]).lerp(Vector(r0[j]), f), Vector(r1[k]).lerp(Vector(r1[j]), f)
                    g.beam(tuple(a), tuple(c), 0.09, 0.09, "white")


def link(g, col, z0):
    """The white glazed link between the two palaces: tall narrow windows between fins on two storeys, the entrance
    of the painting-and-sculpture side, and the attic panel with owl + name to the quay and to the street (ref 03)."""
    sa, sb, ta, tb = S0 - LINK_W, S0, 8.2, 28.6
    h1, h2, hp = 4.0, 8.0, 11.35
    for side, F in (("sea", Fr(W(sb, ta, z0), (-US.x, -US.y, 0))), ("land", Fr(W(sa, tb, z0), (US.x, US.y, 0)))):
        w = sb - sa
        KM.glass(g, F, 0, w, 0.0, h1 - 0.3, -0.35, "shopGlass")
        KM.glass(g, F, 0, w, h1 + 0.35, h2 - 0.3, -0.35, "glass")
        n = 8
        for k in range(n + 1):
            am = 0.2 + (w - 0.4) * k / n
            g.fbox(F, am - 0.17, am + 0.17, SKIRT, h2 - 0.3, -0.35, 0.0, "m_marble", skip=("back", "bottom", "top"))
            if k < n:
                a0, a1 = am + 0.17, 0.2 + (w - 0.4) * (k + 1) / n - 0.17
                for z in ((1.0, 2.6) if k not in (3, 4) else (2.6,)) + (h1 + 1.6, h1 + 2.9):
                    quad(g, F, a0, a1, z - 0.045, z + 0.045, -0.3, "white")
        g.fbox(F, 0, w, h1 - 0.3, h1 + 0.35, -0.35, 0.16, "m_grid_l", skip=("back",))
        g.fbox(F, 0, w, h2 - 0.3, hp, -0.35, 0.1, "m_marble", skip=("back",), shade=1.0)
        g.fbox(F, -0.0, w, hp, hp + 0.2, -0.5, 0.28, "m_grid_l", skip=("back",))
        name_sign(g, F, w / 2, (h2 - 0.3 + hp) / 2 + 0.02, 0.1, 2.7, 0.5, w_max=5.9)
        g.fbox(F, 0.0, w, SKIRT, 0.02, -0.35, 1.4 if side == "land" else 0.6, "m_grid_l", skip=("back", "bottom"))
        # door canopy: slab with a deep edge on two brackets
        g.fbox(F, w / 2 - 1.8, w / 2 + 1.8, 2.72, 3.02, 0.0, 1.3, "m_grid_l", skip=("back",))
        for a in (w / 2 - 1.5, w / 2 + 1.5):
            g.beam(F.p(a, 2.1, 0.02), F.p(a, 2.75, 1.05), 0.08, 0.08, "metal")
            g.beam(F.p(a, 2.05, 0.04), F.p(a, 2.75, 0.04), 0.08, 0.06, "metal")
    g.face([W(sa, ta, z0 + hp - 0.05), W(sb, ta, z0 + hp - 0.05), W(sb, tb, z0 + hp - 0.05), W(sa, tb, z0 + hp - 0.05)], "concrete", (0, 0, 1))
    pts = [W2(sa - 0.2, ta), W2(sb + 0.2, ta), W2(sb + 0.2, tb), W2(sa - 0.2, tb)]
    col.prism(pts, z0 - 1.0, z0 + hp)


def portico(g, F, z0):
    """Modern entrance on the land side, centre section (refs/msgsu/06_entrance_portico_sign.jpg): a pale grey concrete
    frame, dark slatted soffit, the fascia with owl + name, a two-storey glazed entrance, the faculty band."""
    kind, a0, a1 = MAIN.secs[len(MAIN.secs) // 2]
    pr = MAIN.proj["land"][kind]
    Fs = shifted(F, pr)
    g0, g1 = a0 + 0.55, a1 - 0.55
    KM.glass(g, Fs, g0, g1, 0.0, Z_M0, -0.5, "shopGlass")
    for k in range(4):          # grey stone fins split the opening into three tall lights
        ax = g0 + (g1 - g0) * k / 3
        g.fbox(Fs, max(g0, ax - 0.2), min(g1, ax + 0.2), 0.0, Z_M0, -0.5, -0.05, GRID, skip=("back", "bottom", "top"))
    for k in range(3):
        b0 = g0 + (g1 - g0) * k / 3 + (0.2 if k else 0.2)
        b1 = g0 + (g1 - g0) * (k + 1) / 3 - 0.2
        quad(g, Fs, (b0 + b1) / 2 - 0.04, (b0 + b1) / 2 + 0.04, 0.0, Z_M0, -0.45, "white")
        for z in (1.1, 4.4, 5.9):
            quad(g, Fs, b0, b1, z - 0.04, z + 0.04, -0.45, "white")
    g.fbox(Fs, g0, g1, 2.55, 2.95, -0.5, 0.02, "m_slat", skip=("back", "left", "right"))
    letters(g, "GÜZEL SANATLAR FAKÜLTESİ", Fs, (g0 + g1) / 2 - 2.15, 2.75, 0.03, 0.27, 4.3, SANS, 0.0, "white")
    # canopy frame
    c0, c1, dep, zc0, zc1 = a0 - 2.7, a1 + 2.7, 5.2, 7.0, 8.1
    g.fbox(Fs, c0, c1, zc0 + 0.28, zc1, 0.0, dep, "m_grid_l", skip=("back",))
    g.fbox(Fs, c0, c1, zc0, zc0 + 0.28, dep - 0.4, dep, "m_grid_l", skip=())
    for e0, e1 in ((c0, c0 + 0.4), (c1 - 0.4, c1)):
        g.fbox(Fs, e0, e1, zc0, zc0 + 0.28, 0.0, dep - 0.4, "m_grid_l", skip=("back", "front"))
    n = 9
    for k in range(n):
        o = 0.15 + (dep - 0.75) * k / n
        g.fbox(Fs, c0 + 0.4, c1 - 0.4, zc0 + 0.1, zc0 + 0.22, o, o + 0.34, "m_slat", skip=("left", "right"), shade=0.9)
    g.fbox(Fs, c0 - 0.12, c1 + 0.12, zc1, zc1 + 0.12, 0.0, dep + 0.12, "metal_light", skip=("back",), shade=0.9)
    for px in (c0 + 0.48, c1 - 0.48):
        g.fbox(Fs, px - 0.48, px + 0.48, SKIRT, zc0 + 0.001, dep - 0.98, dep - 0.02, "m_grid_l", skip=("top", "bottom"), shade=0.97)
    lw = 1.25
    zm = (zc0 + zc1) / 2 + 0.02
    x = c0 + 0.7
    atlas_quad(g, [Fs.p(x, zm - lw / 3.06, dep + 0.03), Fs.p(x + lw, zm - lw / 3.06, dep + 0.03),
                   Fs.p(x + lw, zm + lw / 3.06, dep + 0.03), Fs.p(x, zm + lw / 3.06, dep + 0.03)], "logo")
    letters(g, "MİMAR SİNAN GÜZEL SANATLAR ÜNİVERSİTESİ", Fs, x + lw + 0.2, zm, dep, 0.5, c1 - c0 - lw - 1.5, SANS, 0.0)
    # marble platform with the blue mat
    g.fbox(Fs, c0 + 0.1, c1 - 0.1, SKIRT, 0.0, 0.0, dep, "m_marble", skip=("back", "bottom"))
    g.face([Fs.p(a, 0.03, o) for a, o in (((a0 + a1) / 2 - 1.1, 0.4), ((a0 + a1) / 2 + 1.1, 0.4), ((a0 + a1) / 2 + 1.1, dep - 0.3), ((a0 + a1) / 2 - 1.1, dep - 0.3))],
           "blue", (0, 0, 1), shade=0.8)
    return Fs, c0, c1, dep


# ---------------------------------------------------------------- people, props
SKIN = ("skin_dark", "wood_light", "bread", "cat")
TOPS = ("red", "mustard", "green_dark", "white", "fabric_purple", "teal_dark", "coral", "sky", "oxblood", "fabric_blue")
LEGS = ("fabric_blue", "black", "khaki", "wood_dark", "fabric_blue")


def person(g, x, y, z, yaw, seed, pose="stand", carry=None):
    """Low-poly student: legs, torso, arms, head with hair; carry = 'bag' | 'portfolio' | None."""
    r = random.Random(seed)
    top, leg, skin = r.choice(TOPS), r.choice(LEGS), r.choice(SKIN)
    hair = r.choice(("black", "wood_dark", "wood_mid", "black"))
    h = r.uniform(0.92, 1.05)
    fw = Vector((math.cos(yaw), math.sin(yaw), 0))
    rt = Vector((math.sin(yaw), -math.cos(yaw), 0))
    P = lambda f, s, zz: (x + fw.x * f + rt.x * s, y + fw.y * f + rt.y * s, z + zz * h)
    hip = 0.82
    if pose == "sit":
        hip = 0.48
        for s in (-0.1, 0.1):
            g.beam(P(0.0, s, hip), P(0.42, s, hip), 0.13, 0.14, leg)
            g.beam(P(0.42, s, hip), P(0.45, s, 0.05), 0.11, 0.12, leg)
            g.beam(P(0.42, s, 0.0), P(0.58, s, 0.0), 0.1, 0.1, "black")
    else:
        stride = 0.18 if pose == "walk" else 0.0
        for s, k in ((-0.1, 1), (0.1, -1)):
            g.beam(P(stride * k, s, 0.04), P(0.0, s, hip), 0.13, 0.14, leg)
            g.beam(P(stride * k - 0.02, s, 0.0), P(stride * k + 0.18, s, 0.0), 0.1, 0.1, "black")
    g.beam(P(0, 0, hip - 0.04), P(0, 0, hip + 0.6), 0.36, 0.22, top)
    g.beam(P(0, 0, hip + 0.56), P(0, 0, hip + 0.64), 0.42, 0.24, top, )
    for s, k in ((-0.23, 1), (0.23, -1)):
        sw = 0.12 if pose == "walk" else 0.04
        g.beam(P(0, s, hip + 0.6), P(sw * k, s * 1.08, hip + 0.1), 0.09, 0.09, top)
        g.beam(P(sw * k, s * 1.08, hip + 0.1), P(sw * k + 0.02, s * 1.08, hip + 0.0), 0.07, 0.07, skin)
    g.beam(P(0, 0, hip + 0.64), P(0, 0, hip + 0.72), 0.09, 0.09, skin)
    g.sphere(P(0.0, 0, hip + 0.84), 0.115, 7, 4, skin)
    g.sphere(P(-0.03, 0, hip + 0.88), 0.122, 7, 3, hair, sz=0.85)
    if carry == "bag":
        g.beam(P(-0.18, 0, hip + 0.18), P(-0.18, 0, hip + 0.55), 0.3, 0.14, r.choice(("black", "red", "teal_dark", "mustard")))
    elif carry == "portfolio":
        g.beam(P(-0.05, 0.3, hip - 0.25), P(0.25, 0.3, hip - 0.25), 0.05, 0.6, "black")
    g.ground_shadow(x, y, 0.32, 0.32, z, 0.8)


def bench(g, x, y, z, yaw):
    b = KM2.p_bench()
    c, s = math.cos(yaw), math.sin(yaw)
    g.merge(b, lambda v: Vector((x + v.x * c - v.y * s, y + v.x * s + v.y * c, z + v.z)))


def lamp(g, x, y, z, yaw):
    b = KM.p_lamp_street()
    c, s = math.cos(yaw), math.sin(yaw)
    g.merge(b, lambda v: Vector((x + v.x * c - v.y * s, y + v.x * s + v.y * c, z + v.z)))


def flagpole(g, x, y, z, h, yaw, key="flag", fw=2.4):
    g.cyl(x, y, z, z + h, 0.07, 8, "metal_light", r1=0.045)
    g.sphere((x, y, z + h + 0.06), 0.09, 6, 3, "yellow")
    obox(g, (x, y), (1, 0), 0.3, 0.3, z - 0.2, z + 0.25, "concrete")
    u = Vector((math.cos(yaw), math.sin(yaw), 0))
    fh = fw / 1.5
    zt = z + h - 0.1
    # two panels with a fold so the flag reads as cloth in the wind
    p0 = Vector((x, y, zt - fh))
    mid = p0 + u * fw * 0.5 + Vector((u.y, -u.x, 0)) * 0.18
    end = p0 + u * fw
    pts_a = [tuple(p0), tuple(mid), tuple(mid + Vector((0, 0, fh))), (x, y, zt)]
    pts_b = [tuple(mid), tuple(end), tuple(end + Vector((0, 0, fh))), tuple(mid + Vector((0, 0, fh)))]
    xr, yr, wr, hr = RECT[key]
    lmq(g, pts_a, (xr, yr, wr / 2, hr), two_sided=True, mirror=True)
    lmq(g, pts_b, (xr + wr / 2, yr, wr / 2, hr), two_sided=True, mirror=True)


def lumpy(g, c, rx, ry, rz, seg, rings, sw, amp, seed):
    r_ = random.Random(seed)
    rows = []
    for j in range(rings + 1):
        ph = math.pi * j / rings
        row = []
        for i in range(seg):
            th = 2 * math.pi * i / seg
            k = 1.0 + r_.uniform(-amp, amp) if 0 < j < rings else 1.0
            row.append((c[0] + rx * math.sin(ph) * math.cos(th) * k, c[1] + ry * math.sin(ph) * math.sin(th) * k,
                        c[2] - rz * math.cos(ph) * k))
        rows.append(row)
    for j in range(rings):
        for i in range(seg):
            k = (i + 1) % seg
            if j == 0:
                pts = [rows[0][0], rows[1][k], rows[1][i]]
            elif j == rings - 1:
                pts = [rows[j][i], rows[j][k], rows[rings][0]]
            else:
                pts = [rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]]
            fc = [sum(p[q] for p in pts) / len(pts) for q in range(3)]
            g.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], fc[2] - c[2]), None, 1.0 + r_.uniform(-0.08, 0.08))


def sculpture_white(g, x, y, z, seed):
    obox(g, (x, y), US, 0.7, 0.7, z - 0.2, z + 0.45, "concrete")
    lumpy(g, (x, y, z + 1.05), 0.45, 0.4, 0.65, 8, 5, "white", 0.22, seed)
    lumpy(g, (x + 0.1, y, z + 1.95), 0.3, 0.34, 0.42, 7, 4, "white", 0.25, seed + 1)


def sculpture_bronze(g, x, y, z, yaw, seed):
    obox(g, (x, y), US, 0.65, 0.65, z - 0.2, z + 0.55, "stone_light")
    sub = G(ao=False)
    person(sub, 0, 0, 0, 0, seed, "stand")
    for i in range(len(sub.col)):
        sub.col[i] = (0.55, 0.42, 0.3, 1.0)
    c, s = math.cos(yaw), math.sin(yaw)
    g.merge(sub, lambda v: Vector((x + (v.x * c - v.y * s) * 1.25, y + (v.x * s + v.y * c) * 1.25, z + 0.55 + v.z * 1.25)))


# ---------------------------------------------------------------- street side: road, fence, gate
def road_line():
    """Meclis-i Mebusan Cd centreline near the campus, NE -> SW (Blender XY)."""
    data = json.load(open(lm_lib.CITY_JSON, encoding="utf-8"))
    pts = []
    for e in data["edges"]:
        if e.get("name") != "Meclis-i Mebusan Caddesi":
            continue
        for p in e["pts"]:
            q = (p[0], -p[2])
            if -680 < q[0] < -400 and -600 < q[1] < -410:
                pts.append(q)
    pts = sorted(set(pts), key=lambda q: -q[0])
    out = [pts[0]]
    for q in pts[1:]:
        if math.dist(q, out[-1]) > 1.0:
            out.append(q)
    return out


def offset_line(pts, off):
    """Offset to the sea side (right of travel NE -> SW)."""
    res = []
    for i, p in enumerate(pts):
        a = Vector(pts[max(0, i - 1)])
        b = Vector(pts[min(len(pts) - 1, i + 1)])
        d = (b - a).normalized()
        n = Vector((-d.y, d.x))          # left of NE->SW travel = south-east = sea side? check below
        if n.dot(Vector((0.43, -0.9))) < 0:
            n = -n
        res.append(tuple(Vector(p) + n * off))
    return res


def ray_hit_line(o, d, line):
    """First intersection of the ray o + k d (k > 0) with the polyline: (point, segment index)."""
    o, d = Vector(o), Vector(d)
    best = None
    for i, (a, b) in enumerate(zip(line, line[1:])):
        a, b = Vector(a), Vector(b)
        e = b - a
        den = d.x * e.y - d.y * e.x
        if abs(den) < 1e-9:
            continue
        w = a - o
        k = (w.x * e.y - w.y * e.x) / den
        m = (w.x * d.y - w.y * d.x) / den
        if k > 0 and -1e-6 <= m <= 1 + 1e-6 and (best is None or k < best[0]):
            best = (k, tuple(o + d * k), i)
    return best[1], best[2]


def sub_line(line, p0, i0, p1, i1):
    return [p0] + [line[k] for k in range(i0 + 1, i1 + 1)] + [p1]


def resample(poly, step):
    out = []
    for a, b in zip(poly, poly[1:]):
        n = max(1, int(math.ceil(math.dist(a, b) / step)))
        for k in range(n):
            out.append(tuple(Vector(a).lerp(Vector(b), k / n)))
    out.append(poly[-1])
    # merge into roughly equal panels along the whole line
    total = sum(math.dist(a, b) for a, b in zip(out, out[1:]))
    n = max(1, int(round(total / step)))
    res, acc, j = [out[0]], 0.0, 0
    seg = [(a, b, math.dist(a, b)) for a, b in zip(out, out[1:])]
    target = total / n
    pos = 0.0
    for k in range(1, n):
        want = k * target
        while pos + seg[j][2] < want - 1e-9:
            pos += seg[j][2]
            j += 1
        a, b, ln = seg[j]
        res.append(tuple(Vector(a).lerp(Vector(b), (want - pos) / ln)))
    res.append(out[-1])
    return res


def fence_run(g, col, pts, inward):
    """Stone posts + low stone base + cast-iron railing panels (atlas) along pts; inward = garden side normal."""
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        a, b = Vector(a), Vector(b)
        u = (b - a).normalized()
        za, zb = ground(*a), ground(*b)
        zlo = min(za, zb)
        c = (a + b) / 2
        hl = (b - a).length / 2
        obox(g, c, u, hl, 0.17, zlo - 0.3, zlo + 0.45, "stone_light", 0.98)
        obox(g, c, u, hl, 0.21, zlo + 0.45, zlo + 0.53, "stone_light", 1.05)
        pa = a + u * 0.22
        pb = b - u * 0.22
        z0, z1 = zlo + 0.53, zlo + 2.12
        atlas_quad(g, [(pa.x, pa.y, z0), (pb.x, pb.y, z0), (pb.x, pb.y, z1), (pa.x, pa.y, z1)], "rail", two_sided=True)
        col.box(tuple(c), tuple(u), hl, 0.22, zlo - 0.5, zlo + 2.3)
    for p in pts:
        z = ground(*p)
        d = Vector(pts[1]) - Vector(pts[0])
        obox(g, p, d, 0.22, 0.22, z - 0.3, z + 2.3, "stone_light", 1.02)
        obox(g, p, d, 0.28, 0.28, z + 2.3, z + 2.42, "stone_light", 1.08)




# ---------------------------------------------------------------- kit pieces, garden parts
KIT = {}


def kit_piece(name):
    """A kit piece (assets/raw/map/kit/kit.blend, read-only) as G faces: same UVs, vertex colours, material slots."""
    if name in KIT:
        return KIT[name]
    with bpy.data.libraries.load(os.path.join(lm_lib.KIT_DIR, "kit.blend"), link=False) as (src, dst):
        dst.objects = [name]
    ob = dst.objects[0]
    street_trees.dress_tree(ob, name)      # the crowns the game's own street trees are exported with
    me = ob.data
    slot_of = {"M_kit": 0, "M_signs": 1, "M_shadow": 2, "M_kit2": 3}
    g = G()
    uvl, ca = me.uv_layers[0].data, me.color_attributes["Col"]
    for p in me.polygons:
        pts = [tuple(me.vertices[me.loops[li].vertex_index].co) for li in p.loop_indices]
        cols = [tuple(ca.data[li if ca.domain == "CORNER" else me.loops[li].vertex_index].color) for li in p.loop_indices]
        g._push(pts, [tuple(uvl[li].uv) for li in p.loop_indices], cols,
                slot_of[me.materials[p.material_index].name.split(".")[0]], p.use_smooth)
    mats = list(me.materials)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    for m in mats:
        if m is not None and m.users == 0:
            bpy.data.materials.remove(m)
    KIT[name] = g
    return g


def place(g, sub, x, y, z, yaw=0.0, s=1.0, sz=None):
    c, si = math.cos(yaw), math.sin(yaw)
    sz = s if sz is None else sz
    g.merge(sub, lambda v: Vector((x + (v.x * c - v.y * si) * s, y + (v.x * si + v.y * c) * s, z + v.z * sz)))


def noise(x, y):
    return (math.sin(x * 0.31 + 1.3 * math.sin(y * 0.23)) + math.sin(y * 0.41 + 0.9 * math.sin(x * 0.17 + 2.0))) * 0.5


def lawn_cell(g, pts, sw="plant"):
    """Grass quad with soft painted tone changes (same tone on shared corners)."""
    for p in pts:
        pass
    uvs = [kit_lib.pal_uv(sw, (p[0], p[1], 0.35 + 0.1 * noise(p[0], p[1])), (0.0, 1.0)) for p in pts]
    cols = []
    for p in pts:
        k = 0.90 + 0.13 * noise(p[0] * 1.7, p[1] * 1.7)
        cols.append((k * 0.98, k, k * 0.86, 1.0))
    if kit_lib.newell(pts)[2] < 0:
        pts, uvs, cols = pts[::-1], uvs[::-1], cols[::-1]
    g._push(pts, uvs, cols, 0, True)


def strip_lawn(g, sa, sb, t_lo, t_hi, lift=0.06, step=2.6):
    """Lawn between two functions of s (land side and sea side edge)."""
    n = max(1, int(abs(sb - sa) / step))
    for i in range(n):
        a, b = sa + (sb - sa) * i / n, sa + (sb - sa) * (i + 1) / n
        m = max(1, int(max(t_hi(a) - t_lo(a), t_hi(b) - t_lo(b)) / step))
        P = lambda s, j: (lambda t: (*W2(s, t), ground(*W2(s, t)) + lift))(t_lo(s) + (t_hi(s) - t_lo(s)) * j / m)
        for j in range(m):
            lawn_cell(g, [P(a, j), P(b, j), P(b, j + 1), P(a, j + 1)])


def cobbles(g, sa, sb, ta, tb, lift=0.03, tint=(0.80, 0.84, 0.90)):
    """Granite setts (kit cobble tile, 4 m) on a rectangle of the s, t frame."""
    s = sa
    while s < sb - 1e-6:
        se = min(sb, s + 4.0)
        t = ta
        while t < tb - 1e-6:
            te = min(tb, t + 4.0)
            q = [(s, t, 0, 0), (se, t, (se - s) / 4, 0), (se, te, (se - s) / 4, (te - t) / 4), (s, te, 0, (te - t) / 4)]
            pts = [(*W2(a, b), ground(*W2(a, b)) + lift) for a, b, _, _ in q]
            uvs = [kit_lib.tile_uv("cobble", u, v) for _, _, u, v in q]
            if kit_lib.newell(pts)[2] < 0:
                pts, uvs = pts[::-1], uvs[::-1]
            g._push(pts, uvs, [(*tint, 1.0)] * 4, 0, False)
            t = te
        s = se


def hedge(g, a, b, w=0.4, h=0.75):
    """Clipped hedge between two (s, t) points: bevelled block in short pieces so the tone and height vary."""
    a, b = Vector(a), Vector(b)
    n = max(1, int((b - a).length / 3.2))
    for i in range(n):
        p, q = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
        p2, q2 = Vector(W2(*p)), Vector(W2(*q))
        c, u = (p2 + q2) / 2, (q2 - p2).normalized()
        z = ground(*c)
        k = 0.92 + 0.12 * noise(c.x * 2, c.y * 2)
        hh = h * (1.0 + 0.05 * noise(c.y * 3, c.x))
        nn = Vector((-u.y, u.x))
        L = (q2 - p2).length / 2
        ring = lambda e, zz, w_: [(c.x + u.x * x + nn.x * y, c.y + u.y * x + nn.y * y, zz) for x, y in ((-L, -w_), (L, -w_), (L, w_), (-L, w_))]
        r0, r1, r2 = ring(0, z - 0.1, w), ring(0, z + hh * 0.8, w), ring(0, z + hh, w * 0.72)
        for lo, hi, sh in ((r0, r1, 0.85), (r1, r2, 1.02)):
            for e in range(4):
                f = (e + 1) % 4
                mid = [(lo[e][x] + lo[f][x]) / 2 - (c.x, c.y)[x] for x in (0, 1)]
                g.face([lo[e], lo[f], hi[f], hi[e]], "plant_dark", (mid[0], mid[1], 0.2 if lo is r0 else 1.0), shade=sh * k)
        g.face(r2, "plant_dark", (0, 0, 1), shade=1.12 * k)


def cypress(g, x, y, z, h, r, seed):
    """Dark cypress: stacked lumpy rings, pointed top."""
    r_ = random.Random(seed)
    g.cyl(x, y, z - 0.1, z + 0.9, 0.14, 6, "wood_dark", caps=False)
    prof = ((0.0, 0.45), (0.10, 0.92), (0.30, 1.0), (0.55, 0.80), (0.78, 0.48), (0.93, 0.18), (1.0, 0.0))
    rows, seg = [], 9
    for f, k in prof:
        rows.append([(x + r * k * r_.uniform(0.9, 1.1) * math.cos(2 * math.pi * i / seg), y + r * k * r_.uniform(0.9, 1.1) * math.sin(2 * math.pi * i / seg),
                      z + 0.7 + (h - 0.7) * f) for i in range(seg)])
    for j in range(len(rows) - 1):
        for i in range(seg):
            q = (i + 1) % seg
            pts = [rows[j][i], rows[j][q], rows[j + 1][q], rows[j + 1][i]] if j < len(rows) - 2 else [rows[j][i], rows[j][q], rows[-1][0]]
            a = 2 * math.pi * (i + 0.5) / seg
            g.face(pts, "plant_dark", (math.cos(a), math.sin(a), 0.3), shade=(0.62 + 0.09 * j) * r_.uniform(0.92, 1.08), smooth_=True)
    g.face(rows[0], "plant_dark", (0, 0, -1), shade=0.45)


def flower_strip(g, a, b, w, seed, sw=("flower_red", "flower_red", "flower_yel")):
    """Rose bed along a wall foot (ref 07): earth, low green mounds, red flowers. a, b are world xy."""
    r_ = random.Random(seed)
    a, b = Vector(a), Vector(b)
    u = (b - a).normalized()
    n = Vector((-u.y, u.x))
    L = (b - a).length
    c = (a + b) / 2
    z = ground(*c)
    obox(g, c, u, L / 2, w / 2, z - 0.1, z + 0.12, "m_post", 0.95)
    obox(g, c, u, L / 2 - 0.08, w / 2 - 0.08, z, z + 0.16, "wood_dark", 0.9)
    k = int(L / 0.8)
    for i in range(k):
        p = a + u * (L * (i + 0.5) / k) + n * r_.uniform(-0.12, 0.12) * w
        g.sphere((p.x, p.y, z + 0.2), 0.34, 6, 3, "plant" if i % 3 else "plant_dark", sz=0.75)
        if i % 4 != 3:
            f = p + n * r_.uniform(-0.12, 0.12)
            g.sphere((f.x, f.y, z + 0.41), 0.1, 5, 3, r_.choice(sw))


def mast_banner(g, col, x, y, along, key, h=6.5):
    """Lamp-post style mast with a tall cloth across the driving direction: read from both lanes."""
    z = ground(x, y)
    along = Vector(along).normalized()
    out = Vector((-along.y, along.x))
    if out.dot(NI) < 0:
        out = -out
    g.cyl(x, y, z - 0.2, z + h, 0.075, 7, "metal", r1=0.06)
    g.cyl(x, y, z - 0.2, z + 0.35, 0.16, 7, "metal", r1=0.12)
    g.sphere((x, y, z + h + 0.08), 0.12, 6, 3, "metal")
    w, bh = 1.25, 3.75
    zt = z + h - 0.25
    o3 = Vector((out.x, out.y, 0))
    for zz in (zt + 0.04, zt - bh - 0.04):
        g.beam((x, y, zz), tuple(Vector((x, y, zz)) + o3 * (w + 0.22)), 0.05, 0.05, "metal")
    p0 = Vector((x, y, zt - bh)) + o3 * 0.14
    pts = [p0, p0 + o3 * w, p0 + o3 * w + Vector((0, 0, bh)), p0 + Vector((0, 0, bh))]
    lmq(g, [tuple(p) for p in pts], RECT[key], two_sided=True)
    col.box((x, y), tuple(along), 0.13, 0.13, z - 0.5, z + 2.6)


def slab_sculpture(g, col, x, y, z):
    """The slotted white marble slabs with the boulder at their foot, before the portico (ref 09)."""
    for k in (-1, 1):
        obox(g, Vector((x, y)) + US * 0.52 * k, US, 0.42, 0.22, z - 0.1, z + 4.3, "m_marble", 1.0 if k < 0 else 0.94)
    lumpy(g, (x + NI.x * 0.55, y + NI.y * 0.55, z + 0.5), 0.62, 0.45, 0.62, 8, 5, "wood_mid", 0.2, 5)
    col.box((x, y), tuple(US), 0.95, 0.9, z - 0.5, z + 2.6)


def ring_sculpture(g, col, x, y, z):
    """White marble table on two legs, the bead ring and the copper ball above it (ref 09)."""
    c = Vector((x, y))
    obox(g, c, US, 1.0, 0.6, z - 0.1, z + 0.16, "m_marble")
    for k in (-1, 1):
        obox(g, c + US * 0.42 * k, US, 0.2, 0.22, z + 0.16, z + 2.1, "m_marble", 0.95)
    obox(g, c, US, 1.35, 0.42, z + 2.1, z + 2.36, "m_marble", 1.04, bottom=True)
    for k in (-1, 1):
        g.beam((x + US.x * 0.32 * k, y + US.y * 0.32 * k, z + 2.36), (x + US.x * 0.06 * k, y + US.y * 0.06 * k, z + 3.1), 0.14, 0.14, "m_marble")
    zc = z + 3.55
    for i in range(14):
        a, b = 2 * math.pi * i / 14, 2 * math.pi * (i + 1) / 14
        P = lambda t, r: (x + US.x * r * math.cos(t), y + US.y * r * math.cos(t), zc + r * math.sin(t))
        g.beam(P(a, 1.0), P(b, 1.0), 0.05, 0.05, "metal")
        g.sphere(P(a, 1.0), 0.1, 5, 3, "metal")
    g.sphere((x, y, zc), 0.42, 9, 6, "rust")
    col.box((x, y), tuple(US), 1.0, 0.6, z - 0.5, z + 2.4)


def fish_sculpture(g, col, x, y, z, yaw):
    """The big dark bronze fish on a post over the hedge (ref 10)."""
    c, s = math.cos(yaw), math.sin(yaw)
    P = lambda a, b, zz: (x + a * c - b * s, y + a * s + b * c, z + zz)
    prof = ((-1.75, 0.16, 0.07), (-1.2, 0.44, 0.24), (-0.4, 0.78, 0.44), (0.5, 0.80, 0.46), (1.25, 0.52, 0.32), (1.75, 0.2, 0.14))
    seg = 10
    rows = [[P(a, w * math.sin(2 * math.pi * i / seg), 2.4 + h * math.cos(2 * math.pi * i / seg)) for i in range(seg)] for a, h, w in prof]
    for r0, r1 in zip(rows, rows[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            m = 2 * math.pi * (i + 0.5) / seg
            g.face([r0[i], r0[j], r1[j], r1[i]], "m_bronze", (-s * math.sin(m), c * math.sin(m), math.cos(m)),
                   shade=1.05 + 0.3 * math.cos(m), smooth_=True)
    g.face(rows[0], "m_bronze", (-c, -s, 0), shade=0.8)
    g.face(rows[-1], "m_bronze", (c, s, 0), shade=0.8)

    def fin(pts):
        for d in (-1, 1):
            g.face([P(a, 0.03 * d, zz) for a, zz in pts], "m_bronze", (-s * d, c * d, 0), shade=0.92)
        for (a0, z0_), (a1, z1_) in zip(pts, pts[1:] + pts[:1]):
            ca, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            mx, mz = (a0 + a1) / 2 - ca, (z0_ + z1_) / 2 - cz
            g.face([P(a0, -0.03, z0_), P(a1, -0.03, z1_), P(a1, 0.03, z1_), P(a0, 0.03, z0_)], "m_bronze", (c * mx, s * mx, mz))
    fin([(-1.7, 2.45), (-2.55, 3.1), (-2.4, 2.4), (-2.55, 1.7), (-1.7, 2.35)])
    fin([(-0.7, 3.02), (0.55, 3.1), (-0.35, 3.72), (-0.95, 3.66)])
    for k in (-1, 1):
        g.sphere(P(1.07, 0.35 * k, 2.6), 0.09, 6, 3, "m_bronze")
    g.cyl(x, y, z - 0.1, z + 1.75, 0.09, 6, "metal")
    obox(g, (x, y), US, 0.5, 0.5, z - 0.1, z + 0.3, "m_post")
    col.box((x, y), tuple(US), 0.5, 0.5, z - 0.5, z + 1.5)


def beacon(g, col, x, y, z):
    """The small green-and-white harbour light at the Tophane end of the quay (refs 03, 05)."""
    r = lambda f: 0.62 - 0.22 * f
    n = 7
    for i in range(n):
        f0, f1 = i / n, (i + 1) / n
        g.cyl(x, y, z + 6.0 * f0, z + 6.0 * f1, r(f0), 12, "green" if i in (2, 4) else "white", r1=r(f1), caps=False, zr=(z - 1, z + 8))
    g.cyl(x, y, z + 6.0, z + 6.15, 0.62, 12, "m_grid_l")
    g.cyl(x, y, z + 6.15, z + 6.85, 0.26, 8, "green")
    g.sphere((x, y, z + 6.95), 0.27, 8, 4, "green_dark")
    col.box((x, y), tuple(US), 0.6, 0.6, z - 0.5, z + 3.0)


def quay_cafe(g, col, sa, sb, ta, tb, z):
    """Low glazed quay café with the grey standing-seam lean-to roof (refs 01, 03)."""
    h = 2.7
    for F, w in ((Fr(W(sb, ta, z), (-US.x, -US.y, 0)), sb - sa), (Fr(W(sa, tb, z), (US.x, US.y, 0)), sb - sa),
                 (Fr(W(sa, ta, z), (NI.x, NI.y, 0)), tb - ta), (Fr(W(sb, tb, z), (-NI.x, -NI.y, 0)), tb - ta)):
        KM.glass(g, F, 0, w, 0.55, h, 0.0, "shopGlass")
        g.fbox(F, 0, w, -0.2, 0.55, 0.0, 0.06, "green_dark", skip=("back", "bottom"))
        n = max(2, int(w / 1.7))
        for k in range(n + 1):
            a = w * k / n
            g.fbox(F, max(0, a - 0.05), min(w, a + 0.05), 0.55, h, 0.0, 0.07, "white", skip=("back", "bottom", "top"))
        g.fbox(F, -0.03, w + 0.03, h - 0.12, h + 0.1, 0.0, 0.1, "white", skip=("back",))
    e = 0.7
    lo, hi, th = z + h + 0.1, z + h + 1.15, 0.12
    r0 = [W(sa - e, ta - e, lo), W(sb + e, ta - e, lo), W(sb + e, tb + e, hi), W(sa - e, tb + e, hi)]
    g.prism(r0, [(p[0], p[1], p[2] + th) for p in r0], "steel", True)
    n = 12
    for k in range(n + 1):
        s = sa - e + (sb - sa + 2 * e) * k / n
        g.beam(W(s, ta - e, lo + th + 0.02), W(s, tb + e, hi + th + 0.02), 0.07, 0.07, "steel")
    for F, w in ((Fr(W(sa, tb, z), (US.x, US.y, 0)), sb - sa),):
        g.fbox(F, 0, w, h + 0.1, h + 1.02, -0.06, 0.0, "white", skip=("bottom", "left", "right"))
    for s, d in ((sa, -1), (sb, 1)):
        g.face([W(s, ta, z + h + 0.1), W(s, tb, z + h + 0.1), W(s, tb, z + h + 1.03)], "white", (US.x * d, US.y * d, 0), shade=0.9)
    col.prism([W2(sa, ta), W2(sb, ta), W2(sb, tb), W2(sa, tb)], z - 0.5, z + h + 1.0)


def cafe_table(g, x, y, z, seed):
    r = random.Random(seed)
    g.cyl(x, y, z, z + 0.72, 0.04, 5, "metal")
    g.cyl(x, y, z + 0.72, z + 0.76, 0.4, 8, "wood_light")
    for k in range(3):
        ang = r.uniform(0, 1.0) + k * 2 * math.pi / 3
        cx, cy = x + math.cos(ang) * 0.72, y + math.sin(ang) * 0.72
        obox(g, (cx, cy), (math.cos(ang), math.sin(ang)), 0.2, 0.2, z + 0.42, z + 0.47, "wood_mid", bottom=True)
        b = Vector((cx, cy)) + Vector((math.cos(ang), math.sin(ang))) * 0.19
        obox(g, b, (math.cos(ang), math.sin(ang)), 0.02, 0.2, z + 0.47, z + 0.88, "wood_mid")
        for q in (-0.16, 0.16):
            g.beam((cx + q, cy + q, z), (cx + q, cy + q, z + 0.42), 0.04, 0.04, "metal")


# the carved lower lines of the real wall, wording and dates as in refs/msgsu/07_gate_marble_lettering.jpg
HISTORY = "\n".join(("1982  MİMAR SİNAN ÜNİVERSİTESİ  2004", "1928 · GÜZEL SANATLAR AKADEMİSİ · 1982",
                     "1883 · SANAYİ-İ NEFİSE MEKTEB-İ ÂLİSİ · 1928"))


def clip_half(poly, p, n):
    """Part of a convex xy polygon on the side of the line through p that n points to."""
    out = []
    for q, r in zip(poly, poly[1:] + poly[:1]):
        dq, dr = (q - p).dot(n), (r - p).dot(n)
        if dq >= 0:
            out.append(q)
        if (dq >= 0) != (dr >= 0):
            out.append(q.lerp(r, dq / (dq - dr)))
    return out


def forecourt(g, line, dg, gu, rn, reach, planes):
    """Granite setts between the splayed name walls, from the gate to just past the fence line, closed by a flush kerb."""
    gc = line.at(dg)
    c, over = 2.0, 0.75
    n = int(reach / c) + 1
    for i in range(-n, n):
        t = line.tangent(dg + (i + 0.5) * c)
        inward = Vector((-t.y, t.x))
        inward = inward if inward.dot(rn) < 0 else -inward
        for j in range(-5, 3):
            poly = [gc + gu * (a * c) + rn * (b * c) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            for p, nrm in planes + [(line.at(dg + (i + 0.5) * c) - inward * over, inward)]:
                poly = clip_half(poly, p, nrm)
            if len(poly) < 3 or abs(sum(p.x * q.y - q.x * p.y for p, q in zip(poly, poly[1:] + poly[:1]))) < 0.02:
                continue
            pts = [(p.x, p.y, ground(*p) + 0.05) for p in poly]
            uvs = [kit_lib.tile_uv("cobble", (p - gc).dot(gu) / 4 - i // 2, (p - gc).dot(rn) / 4 - j // 2) for p in poly]
            if kit_lib.newell(pts)[2] < 0:
                pts, uvs = pts[::-1], uvs[::-1]
            g._push(pts, uvs, [(0.80, 0.84, 0.90, 1.0)] * len(pts), 0, False)
    for k in range(24):
        a, b = (line.at(dg + d) + rn * over for d in (reach * (k / 12 - 1), reach * ((k + 1) / 12 - 1)))
        obox(g, (a + b) / 2, b - a, (b - a).length / 2 + 0.01, 0.13, ground(*((a + b) / 2)) - 0.1, ground(*((a + b) / 2)) + 0.08, "m_grid_l", 0.95)


def gate_wall(g, col, inner, outer, face, seed, history):
    """One marble name wall (ref 07): two tiers of slabs with open joints, the carved name, the owl, the history lines
    below, roses at the foot. inner = gate pier end, outer = fence end (xy), face = outward normal (toward the road)."""
    a, b = Vector(inner), Vector(outer)
    face = Vector(face).normalized()
    # frame seen from the road: u = viewer's right, u x Z = face
    u3 = Vector((-face.y, face.x))
    if Vector((u3.x, u3.y, 0)).cross(Vector((0, 0, 1))).dot(Vector((face.x, face.y, 0))) < 0:
        u3 = -u3
    left = a if (b - a).dot(u3) > 0 else b
    L = (b - a).length
    z = min(ground(*a), ground(*b), ground(*((a + b) / 2)))
    F = Fr((left.x + face.x * 0.26, left.y + face.y * 0.26, z), (u3.x, u3.y, 0))
    c = (a + b) / 2
    obox(g, c, u3, L / 2, 0.36, z - 0.4, z + 0.2, "concrete", 0.85)
    obox(g, c, u3, L / 2 - 0.04, 0.22, z + 0.2, z + 3.86, "m_post", 0.62)            # core seen in the joints
    n, j = 7, 0.045
    r_ = random.Random(seed)
    for z0, z1 in ((0.2, 1.36), (1.44, 3.86)):
        for k in range(n):
            a0, a1 = L * k / n + (j / 2 if k else 0), L * (k + 1) / n - (j / 2 if k < n - 1 else 0)
            sh = 1.0 + r_.uniform(-0.035, 0.02)
            for o0, o1, skip in ((-0.06, 0.0, ("back",)), (-0.52, -0.46, ("front",))):
                g.fbox(F, a0, a1, z0, z1, o0, o1, "m_marble", skip=skip, shade=sh)
    obox(g, c, u3, L / 2 + 0.05, 0.36, z + 3.86, z + 4.0, "m_grid", 1.0, bottom=True)
    name_sign(g, F, L / 2, 2.64, 0.0, 3.0, 0.52, SERIF, L - 5.0)
    if history:
        vs = text_mesh(HISTORY, SERIF)[0]
        w, h = (max(v[i] for v in vs) - min(v[i] for v in vs) for i in (0, 1))
        letters(g, HISTORY, F, L / 2 - 0.86 * w / h / 2, 0.89, 0.0, 0.86, 99.0, SERIF, 0.0)
    d = face * 0.95
    e = (b - a).normalized() * 0.6
    flower_strip(g, tuple(a + d + e), tuple(b + d - e), 0.9, seed)
    col.box(tuple(c), tuple(u3), L / 2, 0.3, z - 0.5, z + 3.9)


class Path2:
    """Polyline with arc-length access."""

    def __init__(s, pts):
        s.pts = [Vector(p) for p in pts]
        s.acc = [0.0]
        for a, b in zip(s.pts, s.pts[1:]):
            s.acc.append(s.acc[-1] + (b - a).length)
        s.L = s.acc[-1]

    def at(s, d):
        d = max(0.0, min(s.L, d))
        i = next(k for k in range(1, len(s.acc)) if s.acc[k] >= d - 1e-9)
        ln = s.acc[i] - s.acc[i - 1]
        return s.pts[i - 1].lerp(s.pts[i], (d - s.acc[i - 1]) / ln)

    def tangent(s, d):
        return (s.at(d + 0.5) - s.at(d - 0.5)).normalized()

    def cut(s, d0, d1):
        return [tuple(s.at(d0))] + [tuple(p) for p, a in zip(s.pts, s.acc) if d0 + 1e-6 < a < d1 - 1e-6] + [tuple(s.at(d1))]

    def nearest(s, p):
        p = Vector(p)
        return min((s.L * k / 4000 for k in range(4001)), key=lambda d: (s.at(d) - p).length)


def quay_t(s):
    """Quay edge (rail line) as t over s."""
    if s >= -1.0:
        return 0.0
    if s >= -52.0:
        return 0.1 + (-1.0 - s) * 0.153
    return 7.9 + (-52.0 - s) * 0.24


def build():
    vis, colc, far = lm_lib.new_scene()
    GROUND.extend(load_ground())
    z0 = max(ground(*W2(s, t)) for s in (S0, S_MID, S1) for t in (T0, T1)) + 0.02
    print("floor datum", round(z0, 3), "palace s", round(S0, 1), round(S1, 1), "annex s", round(ANNEX.s0, 1), round(ANNEX.s1, 1))
    g = G(glob=True, ao=True)
    col = lm_lib.Col()
    # ---------------- the two palaces and the link
    for b in (MAIN, ANNEX):
        g.grime = occlusion(b, z0)
        facade(g, FrZ(W(b.s1, b.t0, z0), (-US.x, -US.y, 0), b.k), b, "sea")
        facade(g, FrZ(W(b.s0, b.t1, z0), (US.x, US.y, 0), b.k), b, "land")
        F_ne = FrZ(W(b.s0, b.t0, z0), (NI.x, NI.y, 0), b.k)
        F_sw = FrZ(W(b.s1, b.t1, z0), (-NI.x, -NI.y, 0), b.k)
        ps, pl = b.proj["sea"]["P"], b.proj["land"]["P"]
        end_facade(g, F_ne, b, -ps, b.D + pl, "blank" if b is MAIN else "sign")
        end_facade(g, F_sw, b, -pl, b.D + ps, "windows" if b is MAIN else "blank")
        g.grime = None
        zr = roof(g, b, z0 + b.eave())
        if b is MAIN:
            zr_main = zr
            penthouses(g, z0 + b.eave(), zr)
        else:
            name_sign(g, F_ne, (b.D + pl - ps) / 2, (Z_M1 + Z_FR) / 2 - 0.02, 0.05, 3.5, 0.72, SANS, 8.6)
    # chimneys on the palace
    for s, t in ((S0 + 9, T0 + 5), (S0 + 12, T1 - 5), (S1 - 9, T0 + 5), (S1 - 12, T1 - 5), (ANNEX.s0 + 12, 24.0), (ANNEX.s0 + 24, 16.0)):
        b = MAIN if s > S0 else ANNEX
        x, y = W2(s, t)
        z = roof_z(b, z0 + b.eave(), s, t)
        obox(g, (x, y), US, 0.4, 0.4, z - 0.6, z + 1.3, "m_plinth", 0.95)
        obox(g, (x, y), US, 0.5, 0.5, z + 1.3, z + 1.45, "m_grid_l", 1.0, bottom=True)
    link(g, col, z0)
    Fs_p, c0, c1, dep = portico(g, FrZ(W(S0, T1, z0), (US.x, US.y, 0)), z0)

    # ---------------- building collision
    def col_rect(s_a, s_b, t_a, t_b, zz0, zz1):
        col.prism([W2(s_a, t_a), W2(s_b, t_a), W2(s_b, t_b), W2(s_a, t_b)], zz0, zz1)
    for b in (MAIN, ANNEX):
        col_rect(b.s0, b.s1, b.t0, b.t1, z0 - 1.0, z0 + b.eave())
        for side, t_wall, sgn in (("sea", b.t0, -1), ("land", b.t1, 1)):
            for kind, a0, a1 in b.secs:
                pr = b.proj[side][kind]
                if pr <= 0:
                    continue
                sa, sb = (b.s1 - a1, b.s1 - a0) if side == "sea" else (b.s0 + a0, b.s0 + a1)
                ta, tb = sorted((t_wall, t_wall + sgn * pr))
                col_rect(sa + 0.01, sb - 0.01, ta, tb, z0 - 1.0, z0 + b.eave() - 0.5)
    for px in (c0 + 0.48, c1 - 0.48):
        p = Fs_p.p(px, 0, dep - 0.5)
        col.box((p[0], p[1]), (US.x, US.y), 0.48, 0.48, z0 - 1.0, z0 + 7.0)
    # ---------------- quay: sculptures, students, café terrace, harbour light
    q = G(ao=True)
    x, y = W2(S_MID + 5.4, T0 - 3.3)
    sculpture_white(q, x, y, ground(x, y), 11)
    col.box((x, y), (US.x, US.y), 0.72, 0.72, ground(x, y) - 0.5, ground(x, y) + 2.4)
    para = KM3.p_parasol("fabric_blue")
    for i, (s, t) in enumerate(((-9.0, 7.8), (-4.2, 5.6), (1.0, 5.4), (6.0, 4.9), (11.0, 4.6))):
        x, y = W2(s, t)
        place(q, para, x, y, ground(x, y), 0.3 * i, 1.15)
        cafe_table(q, x + 0.3, y + 0.2, ground(x, y), i)
    x, y = W2(96.6, 4.2)
    beacon(q, col, x, y, ground(x, y))
    quay_cafe(q, col, 101.5, 117.5, 4.6, 10.2, ground(*W2(109, 7)))
    for k, (s, t, yaw, pose, carry) in enumerate(((S_MID + 7.9, T0 - 2.2, 2.4, "stand", "bag"), (S_MID + 8.6, T0 - 2.6, -0.9, "stand", None),
                                                  (S_MID + 0.5, T0 - 4.6, 0.3, "walk", "portfolio"), (S_MID - 18, T0 - 3.0, 2.0, "walk", "bag"),
                                                  (S_MID + 22, T0 - 2.6, -2.2, "stand", None), (S_MID + 23.0, T0 - 2.0, 0.9, "stand", "bag"))):
        x, y = W2(s, t)
        person(q, x, y, ground(x, y), math.atan2(US.y, US.x) + yaw, 100 + k, pose, carry)
    # ---------------- street front: fence, splayed name walls, gate
    fence = offset_line(road_line(), 11.0)
    ne_pt, ne_i = ray_hit_line(W2(ANNEX.s0 - 0.6, 29.0), NI, fence)
    sw_pt, sw_i = ray_hit_line(W2(S1 - 0.3, T1 + 0.5), NI, fence)
    gate_c, _ = ray_hit_line(W2(S_MID, T1 + 4.0), NI, fence)
    line = Path2(sub_line(fence, ne_pt, ne_i, sw_pt, sw_i))
    dg = line.nearest(gate_c)
    gc, gu = line.at(dg), line.tangent(dg)
    rn = Vector((-gu.y, gu.x))
    if rn.dot(NI) < 0:
        rn = -rn
    HALF, RUN, SET = 4.3, 13.2, 6.0
    in_a, in_b = gc - gu * HALF - rn * SET, gc + gu * HALF - rn * SET
    out_a, out_b = line.at(dg - HALF - RUN), line.at(dg + HALF + RUN)
    fg = G(ao=True)
    part_a, part_b = line.cut(0.0, dg - HALF - RUN), line.cut(dg + HALF + RUN, line.L)
    inward = Vector((-NI.x, -NI.y))
    fence_run(fg, col, resample(part_a, 3.3), inward)
    fence_run(fg, col, resample(part_b, 3.3), inward)
    for corner, hit in ((W2(ANNEX.s0 - 0.6, ANNEX.t1 + 1.6), ne_pt), (W2(S1 - 0.3, T1 + 2.9), sw_pt)):
        fence_run(fg, col, resample([corner, hit], 3.3), US)
    for a, b, sd in ((in_a, out_a, 31), (in_b, out_b, 32)):
        w = (b - a).normalized()
        nrm = Vector((-w.y, w.x))
        # the school's history is carved on the wall that meets the fence on the viewer's right (ref 07)
        gate_wall(fg, col, tuple(a - w * -0.55), tuple(b), nrm if nrm.dot(rn) > 0 else -nrm, sd, (b - gc).dot(Vector((-rn.y, rn.x))) > 0)
    zg = min(ground(*in_a), ground(*in_b))
    for p in (in_a, in_b):
        obox(fg, p, gu, 0.62, 0.62, zg - 0.4, zg + 4.4, "m_marble", 0.97)
        obox(fg, p, gu, 0.76, 0.76, zg + 4.4, zg + 4.6, "m_grid", 1.0, bottom=True)
        obox(fg, p, gu, 0.70, 0.70, zg - 0.1, zg + 0.45, "m_grid", 0.95)
        col.box(tuple(p), tuple(gu), 0.62, 0.62, zg - 0.5, zg + 4.4)
        KM.lantern(fg, (p.x, p.y, zg + 5.1), 1.5)
        fg.cyl(p.x, p.y, zg + 4.6, zg + 4.7, 0.07, 6, "metal")
    p0, p1 = in_a + gu * 0.62, in_b - gu * 0.62
    for k in range(3):
        qa, qb = p0.lerp(p1, k / 3), p0.lerp(p1, (k + 1) / 3)
        atlas_quad(fg, [(qa.x, qa.y, zg + 0.1), (qb.x, qb.y, zg + 0.1), (qb.x, qb.y, zg + 2.3), (qa.x, qa.y, zg + 2.3)],
                   "rail", two_sided=True)
    fg.beam((p0.x, p0.y, zg + 0.1), (p1.x, p1.y, zg + 0.1), 0.09, 0.09, "metal")
    col.box(tuple((p0 + p1) / 2), tuple(gu), (p1 - p0).length / 2, 0.12, zg - 0.5, zg + 2.3)
    # guard booth behind the gate, flags of the republic and of the university either side
    bc = in_b + gu * 1.4 - rn * 3.2
    bz = ground(*bc)
    obox(fg, bc, gu, 1.2, 1.2, bz - 0.2, bz + 1.0, "m_marble")
    obox(fg, bc, gu, 1.12, 1.12, bz + 1.0, bz + 2.2, "glassLit", top=False)
    for k1 in (-1, 1):
        for k2 in (-1, 1):
            obox(fg, bc + gu * 1.12 * k1 + rn * 1.12 * k2, gu, 0.08, 0.08, bz + 1.0, bz + 2.2, "white", top=False)
    obox(fg, bc, gu, 1.45, 1.45, bz + 2.2, bz + 2.45, "m_grid_l", 1.0, bottom=True)
    col.box(tuple(bc), tuple(gu), 1.2, 1.2, bz - 0.5, bz + 2.4)
    for p, key, yaw in ((in_a - gu * 2.6 - rn * 2.4, "flag", 0.25), (in_b + gu * 5.2 - rn * 1.0, "uniflag", 0.25)):
        flagpole(fg, p.x, p.y, ground(*p), 13.0, math.atan2(gu.y, gu.x) + yaw, key, 3.3)
        col.box(tuple(p), tuple(gu), 0.3, 0.3, ground(*p) - 0.5, ground(*p) + 2.0)
    # mast banners along the fence, across the driving direction
    for i, s in enumerate((-33.0, -17.5, 2.0, 15.0, 27.0, 74.5, 88.0)):
        p = Vector(ray_hit_line(W2(s, 34.0), NI, fence)[0])
        d = line.nearest(p)
        p = p - Vector((-line.tangent(d).y, line.tangent(d).x)) * (0.62 if Vector((-line.tangent(d).y, line.tangent(d).x)).dot(NI) > 0 else -0.62)
        mast_banner(fg, col, p.x, p.y, line.tangent(d), "banner_n" if i % 2 else "banner_w")
    # İETT stop plate on a dark red pole with two arms (refs/msgsu/08_street_bus_stop.jpg)
    dd = dg + HALF + RUN + 4.5
    dp = line.at(dd) + rn * 1.6
    dz = ground(*dp)
    fg.cyl(dp.x, dp.y, dz - 0.2, dz + 3.05, 0.055, 6, "oxblood")
    du = Vector((-rn.x, -rn.y, 0))
    pw, ph = 0.95, 0.57
    base = Vector((dp.x, dp.y, dz + 2.3))
    for zz in (0.1, ph - 0.1):
        fg.beam(tuple(base + Vector((0, 0, zz))), tuple(base + du * 0.12 + Vector((0, 0, zz))), 0.04, 0.04, "oxblood")
    q0 = base + du * 0.1
    atlas_quad(fg, [tuple(q0), tuple(q0 + du * pw), tuple(q0 + du * pw + Vector((0, 0, ph))), tuple(q0 + Vector((0, 0, ph)))],
               "durak", two_sided=True)
    # ---------------- garden
    gg = G(ao=True)
    edge = [tuple(p) for p in part_a] + [tuple(in_a), tuple(in_b)] + [tuple(p) for p in part_b]
    lim = lambda s: st_of(*ray_hit_line(W2(s, 30.5), NI, edge)[0])[1]
    cobbles(gg, ANNEX.s0 + 1.0, S1 - 0.8, T1 - 3.0, 33.6)
    t_gate = max(lim(45.5), lim(54.5)) + 0.6
    cobbles(gg, 44.6, 55.4, 33.6, t_gate)
    planes = [(Vector(W2(50.0, t_gate)), Vector(NI))]
    for a, b in ((in_a, out_a), (in_b, out_b)):
        w = (b - a).normalized()
        nrm = Vector((-w.y, w.x))
        nrm = nrm if nrm.dot(rn) > 0 else -nrm
        planes.append((a + nrm * 0.3, nrm))
    forecourt(fg, line, dg, gu, rn, HALF + RUN - 1.9, planes)
    for s in (44.6, 55.4, 48.2, 51.8):       # white stone lines in the setts (ref 06)
        a, b = W2(s - 0.12, 34.8), W2(s + 0.12, 34.8)
        c, d = W2(s + 0.12, t_gate - 0.8), W2(s - 0.12, t_gate - 0.8)
        gg.face([(*p, ground(*p) + 0.06) for p in (a, b, c, d)], "m_marble", (0, 0, 1))
    for sa, sb in ((ANNEX.s0 + 1.2, 43.6), (56.4, S1 - 1.4)):
        strip_lawn(gg, sa, sb, lambda s: 34.3, lambda s: lim(s) - (1.4 if not 31 < s < 69 else 1.9))
    hedge(gg, (ANNEX.s0 + 1.2, 34.1), (-0.8, 34.1))
    hedge(gg, (3.4, 34.1), (43.6, 34.1))
    hedge(gg, (56.4, 34.1), (S1 - 1.4, 34.1))
    hedge(gg, (43.9, 34.5), (43.9, lim(44.0) - 1.6))
    hedge(gg, (56.1, 34.5), (56.1, lim(56.0) - 1.6))
    # sculptures of the fine-arts school (refs 09, 10)
    for fn, s, t in ((slab_sculpture, 46.6, 37.4), (ring_sculpture, 53.0, 38.6)):
        x, y = W2(s, t)
        fn(gg, col, x, y, ground(x, y) + 0.03)
    x, y = W2(21.0, 43.6)
    fish_sculpture(gg, col, x, y, ground(x, y) + 0.04, math.atan2(US.y, US.x) + 0.25)
    x, y = W2(29.0, 39.5)
    sculpture_bronze(gg, x, y, ground(x, y), math.atan2(NI.y, NI.x), 7)
    x, y = W2(75.0, 42.0)
    sculpture_white(gg, x, y, ground(x, y), 23)
    # low shrubs along the inside of the fence, in loose groups
    r_ = random.Random(5)
    for s0, n in ((9.0, 3), (17.0, 4), (24.5, 3), (70.5, 3), (78.0, 4)):
        for k in range(n):
            s = s0 + 0.95 * k
            x, y = W2(s, lim(s) - 2.6 - r_.uniform(0.0, 0.7))
            rad = r_.uniform(0.48, 0.72)
            gg.sphere((x, y, ground(x, y) + 0.2), rad, 7, 4, "plant_dark" if k % 2 else "plant", sz=0.8)
    # trees: planes at the ends of the garden and beside the link, cypresses by the entrance and behind the name walls
    for i, (s, t, sc) in enumerate(((ANNEX.s0 + 5.0, 41.5, 1.0), (86.0, 46.5, 1.05))):
        x, y = W2(s, t)
        place(gg, kit_piece("K_tree_plane"), x, y, ground(x, y) + 0.04, 1.3 * i, sc)
        col.box((x, y), tuple(US), 0.4, 0.4, ground(x, y) - 0.5, ground(x, y) + 3.0)
    for i, (s, t, h, r) in enumerate(((40.2, 35.6, 8.6, 1.05), (59.8, 35.6, 8.6, 1.05), (34.6, 44.0, 7.6, 1.0), (31.4, 42.6, 6.4, 0.9),
                                      (66.0, 45.6, 7.8, 1.0), (69.4, 45.0, 6.2, 0.9))):
        x, y = W2(s, t)
        cypress(gg, x, y, ground(x, y) + 0.03, h, r, 40 + i)
        col.box((x, y), tuple(US), 0.5, 0.5, ground(x, y) - 0.5, ground(x, y) + 3.0)
    for k, (s, t, yaw) in enumerate(((45.6, 41.5, 0.0), (54.4, 41.5, math.pi), (45.6, 44.6, 0.0))):
        x, y = W2(s, t)
        bench(gg, x, y, ground(x, y) + 0.03, math.atan2(US.y, US.x) + yaw + math.pi / 2)
    students = ((49.4, 41.0, 1.0, "walk", "portfolio"), (50.9, 43.5, -1.2, "walk", "bag"), (48.6, 36.0, 2.6, "stand", "bag"),
                (46.0, 41.5, 0.0, "sit", None), (54.0, 41.5, math.pi, "sit", "bag"),
                (38.0, 40.0, 0.6, "sit", None), (38.9, 40.6, 2.6, "sit", "portfolio"), (62.0, 32.0, -2.0, "stand", "portfolio"),
                (-1.0, 32.0, -0.4, "walk", "bag"))
    for k, (s, t, yaw, pose, carry) in enumerate(students):
        x, y = W2(s, t)
        yaw_w = math.atan2(US.y, US.x) + yaw
        if k in (3, 4):
            yaw_w = math.atan2(US.y, US.x) + (math.pi / 2 if k == 3 else -math.pi / 2)
        person(gg, x, y, ground(x, y) + 0.03, yaw_w, 300 + k, pose, carry)
    # two students on the sidewalk before the name wall
    for k, (dd_, yaw) in enumerate(((dg - 9.0, 0.3), (dg + 18.5, 3.4))):
        p = line.at(dd_) + rn * 1.2
        person(gg, p.x, p.y, ground(*p), math.atan2(gu.y, gu.x) + yaw, 380 + k, "walk", ("bag", "portfolio")[k])
    # ---------------- Fındıklı Parkı (north-east) and the green toward Tophane: lawns with stone edging, paths between
    pk = G(ao=True)
    road_t = lambda s: st_of(*ray_hit_line(W2(s, 20.0), NI, fence)[0])[1]

    def patch_lawn(sa, sb, t_lo, t_hi):
        strip_lawn(pk, sa, sb, t_lo, t_hi, 0.055, 3.4)
        n = max(2, int((sb - sa) / 6.0))
        ring = [(sa + (sb - sa) * i / n, t_lo) for i in range(n + 1)] + [(sa + (sb - sa) * i / n, t_hi) for i in range(n, -1, -1)]
        ring = [(s, f(s)) for s, f in ring]
        for p, r in zip(ring, ring[1:] + ring[:1]):
            a, b = Vector(W2(*p)), Vector(W2(*r))
            c = (a + b) / 2
            obox(pk, c, b - a, (b - a).length / 2 + 0.1, 0.13, ground(*c) - 0.1, ground(*c) + 0.12, "m_post", 1.0)
    for sa, sb in ((-83.0, -62.5), (-58.5, -41.5)):
        patch_lawn(sa, sb, lambda s: quay_t(s) + 8.5, lambda s: 29.5)
        patch_lawn(sa, sb, lambda s: 33.5, lambda s: road_t(s) - 1.4)
    patch_lawn(98.5, 121.0, lambda s: 15.0, lambda s: 31.0)
    patch_lawn(98.5, 121.0, lambda s: 35.0, lambda s: road_t(s) - 1.6)
    # ---------------- meshes
    parts = (("lmx_msgsu", g), ("lmx_msgsu_quay", q), ("lmx_msgsu_front", fg), ("lmx_msgsu_garden", gg), ("lmx_msgsu_park", pk))
    tris = 0
    for name, gx in parts:
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(gx, name))
        tris += gx.tris()
        print("mesh", name, gx.tris())
    lm_lib.add_mesh(colc, "COL_landmarks_msgsu", col.mesh("COL_landmarks_msgsu"))
    # far stand-in: plain bodies well inside the walls, roofs under the near roofs
    fr = G(glob=True)
    INS = 0.8
    for b in (MAIN, ANNEX):
        ze = z0 + b.eave() - 0.35
        pts = [(b.s0 + INS, b.t0 + INS), (b.s1 - INS, b.t0 + INS), (b.s1 - INS, b.t1 - INS), (b.s0 + INS, b.t1 - INS)]
        fr.prism([W(*p, z0) for p in pts], [W(*p, ze) for p in pts], "m_wall", False)
        tm, run = (b.t0 + b.t1) / 2, (b.t1 - b.t0) / 2 - INS
        zz = ze + run * math.tan(PITCH_R)
        r0, r1 = W(b.s0 + INS + run, tm, zz), W(b.s1 - INS - run, tm, zz)
        c = [W(*p, ze) for p in pts]
        for f, n in (([c[0], c[1], r1, r0], (-NI.x, -NI.y, 1)), ([c[2], c[3], r0, r1], (NI.x, NI.y, 1)),
                     ([c[3], c[0], r0], (-US.x, -US.y, 1)), ([c[1], c[2], r1], (US.x, US.y, 1))):
            fr.face(f, "m_roof", n)
    a, b = S0 - LINK_W, S0
    pts = [(a, 9.0), (b, 9.0), (b, 27.8), (a, 27.8)]
    fr.prism([W(*p, z0) for p in pts], [W(*p, z0 + 11.0) for p in pts], "m_marble", True)
    lm_lib.add_mesh(far, "lmf_msgsu", lm_lib.to_mesh(fr, "lmf_msgsu"))
    print("LM_VIS triangles", lm_lib.stats(vis), "LM_FAR", lm_lib.stats(far), "collision pieces verts", len(col.v))
    # ---------------- patch
    foot = [W2(S0 - 1.5, T0 - 1.5), W2(S1 + 1.5, T0 - 1.5), W2(S1 + 1.5, T1 + 5.5), W2(S0 - 1.5, T1 + 5.5)]
    road = road_line()
    old_poly = [tuple(p) for p in offset_line(road, 12.0) if -598 < p[0] < -515] + \
               [tuple(p) for p in reversed(offset_line(road, 29.0)) if -600 < p[0] < -512]
    A0 = ANNEX.s0 - 1.6
    campus = [W2(A0, 11.6), W2(-4.8, 11.6), W2(-4.8, 7.0), W2(S0 - 0.5, 7.0), W2(S0 - 0.5, 5.2), W2(S1 + 1.6, 5.2)] + \
             [tuple(p + rn * 0.8) for p in reversed([Vector(p) for p in line.cut(0, line.L)])]
    # the forecourt between the splayed walls and the sidewalk edge is inside the fence line already
    sq = lambda sa, sb, ta, tb: [list(W2(sa, ta)), list(W2(sb, ta)), list(W2(sb, tb)), list(W2(sa, tb))]
    patch = {
        "replace": ["lm_msgsu"],
        "col_clear": [[list(p) for p in old_poly]],
        "far_clear": [[list(p) for p in old_poly]],
        "bld_clear": [[list(p) for p in foot]],
        "spots": {"msgsu": list(W2(S_MID, (T0 + T1) / 2))},
        "dress_clear": [
            {"poly": [list(p) for p in campus], "kinds": ["K_"]},
            # sidewalk trees (with the pots at their feet) and lamps between the lanes and the name walls / facades
            {"poly": sq(-3.5, 1.5, 49.0, 52.5), "kinds": ["K_tree", "K_pot"]},
            {"poly": sq(23.0, 28.0, 50.0, 54.0), "kinds": ["K_tree", "K_pot"]},
            {"poly": sq(36.0, 40.0, 52.0, 55.0), "kinds": ["K_lamp_street"]},
            {"poly": sq(49.5, 54.0, 53.0, 56.6), "kinds": ["K_tree", "K_pot"]},
            {"poly": sq(62.5, 66.0, 56.0, 59.0), "kinds": ["K_lamp_street"]},
            {"poly": sq(75.5, 80.5, 58.0, 61.8), "kinds": ["K_tree", "K_pot", "K_bucket"]},
            {"poly": sq(94.5, 109.5, 50.0, 59.0), "kinds": ["K_tree"]},
            # park trees whose planting beds cut the new lawn edging (tools/map/lm_sweep.py)
            {"poly": sq(119.3, 122.3, 31.1, 34.1), "kinds": ["K_tree"]},
            {"poly": sq(116.6, 119.6, 39.5, 42.5), "kinds": ["K_tree"]},
            {"poly": sq(-53.1, -50.1, 15.0, 18.0), "kinds": ["K_tree"]},
            {"poly": sq(-62.5, -59.5, 16.5, 19.5), "kinds": ["K_tree"]},
            # quay: trees against the second palace's sea front, the café's site
            {"poly": sq(A0, -4.0, 6.5, 12.5), "kinds": ["K_tree"]},
            # park trees against the name on the second palace's end wall
            {"poly": sq(-50.0, A0, 9.0, 31.0), "kinds": ["K_tree"]},
            {"poly": sq(96.0, 119.5, 3.8, 13.0), "kinds": ["K_tree", "K_lamp"]},
        ],
    }
    lm_lib.save(GROUP, patch)
    print("SAVED", GROUP, "tris", tris)


build()
