# Mimar Sinan Güzel Sanatlar Üniversitesi, Fındıklı: the historic seafront palace (Cemile Sultan Sarayı, one of the
# Çifte Saraylar, later the Ottoman parliament) on the quay, its garden on the land side behind a stone-and-iron fence
# along Meclis-i Mebusan Caddesi, the marble name wall at the main gate, the modern entrance portico with the logo
# and name, flags, sculptures and students. Replaces the old plain block lm_msgsu.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/msgsu/build_msgsu.py
# Writes msgsu.blend (LM_VIS / LM_COL / LM_FAR) and patch.json. The atlas (slot 9) comes from make_atlas.py.
#
# Frame: s runs along the quay toward Tophane (south-west), t inland from the quay edge, z up. The palace's sea
# front follows the 13-part rhythm of the real facade (refs/msgsu/01_sea_facade.jpg): four pavilions with pediment
# hoods on their centre windows, three triplets of tall arched windows, two-window links between them, a
# semi-basement on the quay, two tall storeys, a frieze, a cornice and a terracotta hip roof with pavilion hips.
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
import lm_lib  # noqa: E402
from lm_lib import G  # noqa: E402
from kit_lib import Fr  # noqa: E402
import kit_modules as KM  # noqa: E402
import kit_modules2 as KM2  # noqa: E402

GROUP, SLOT = "msgsu", 9
RECT = {"logo": (4, 4, 248, 162), "flag": (260, 4, 246, 164), "rail": (4, 174, 252, 156),
        "fulllogo": (260, 174, 248, 104), "durak": (4, 338, 250, 150)}
SERIF = "C:/Windows/Fonts/timesbd.ttf"
SANS = "C:/Windows/Fonts/segoeuib.ttf"
rng = random.Random(1926)

# ---------------------------------------------------------------- frame
C0 = Vector((-500.2, -548.0))
US = Vector((-0.8272, -0.5620))          # along the quay, toward Tophane
NI = Vector((-0.5620, 0.8272))           # inland
SECS_K = ["P", "C", "A", "C", "P", "C", "A", "C", "P", "C", "A", "C", "P"]
NAX = {"P": 3, "C": 2, "A": 3}
PITCH, PIL = 2.3, 0.45
SECS = []
_a = 0.0
for _k in SECS_K:
    _w = NAX[_k] * PITCH + 2 * PIL
    SECS.append((_k, _a, _a + _w))
    _a += _w
L = _a                                   # 87.6 m
S_MID = 50.0
S0, S1 = S_MID - L / 2, S_MID + L / 2
T0, T1 = 7.0, 29.0                       # sea face (link walls), land face
D = T1 - T0
PROJ = {"sea": {"P": 1.0, "A": 0.35, "C": 0.0}, "land": {"P": 0.8, "A": 0.3, "C": 0.0}}
WALL, GRID, ROOF = "stone", "steel", "roof_dark"   # cream-beige render, grey-blue pilaster grid, deep terracotta
SKIRT = -0.9
# storey heights above the floor datum Z0
Z_PL, Z_B1, Z_F1, Z_M0, Z_M1, Z_F2, Z_FR, Z_C0, Z_C1, Z_EAVE = 3.0, 3.3, 3.85, 7.75, 8.3, 8.95, 12.55, 13.55, 13.8, 14.2
WIN_W, WIN_H = 1.3, 3.0
EAVE_O = 0.85
PITCH_R = math.radians(21.0)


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
    return Fr(F.p(0, 0, o), F.u)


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


def win_rect(g, F, a, z0, w, h, idx, hood=None, frame="white", grille=False):
    a0, a1, z1 = a - w / 2, a + w / 2, z0 + h
    KM.reveal(g, F, a0, a1, z0, z1, 0.24, WALL)
    KM.glass(g, F, a0, a1, z0, z1, -0.24, lit(idx))
    t = 0.05
    am, zt = (a0 + a1) / 2, z0 + h * 0.68
    quad(g, F, am - t, am + t, z0, z1, -0.2, "white")                       # mullion
    quad(g, F, a0, a1, zt - t, zt + t, -0.2, "white")                       # transom
    if grille:
        for k in (0.25, 0.75):
            ax = a0 + w * k
            quad(g, F, ax - 0.025, ax + 0.025, z0, z1, -0.08, "metal")
    fw = 0.13
    quad(g, F, a0 - fw, a0, z0, z1 + fw, 0.035, frame)                    # frame
    quad(g, F, a1, a1 + fw, z0, z1 + fw, 0.035, frame)
    quad(g, F, a0, a1, z1, z1 + fw, 0.035, frame)
    front_box(g, F, a0 - 0.17, a1 + 0.17, z0 - 0.12, z0, 0.0, 0.15, frame, sides=False)   # sill
    if hood in ("cornice", "pediment"):
        front_box(g, F, a0 - 0.3, a1 + 0.3, z1 + 0.2, z1 + 0.34, 0.0, 0.34 if hood == "pediment" else 0.22, frame,
                  sides=True)
    if hood == "pediment":
        zb = z1 + 0.34
        tri0 = [F.p(a0 - 0.34, zb, 0.0), F.p(a1 + 0.34, zb, 0.0), F.p(a, zb + 0.78, 0.0)]
        tri1 = [F.p(a0 - 0.34, zb, 0.32), F.p(a1 + 0.34, zb, 0.32), F.p(a, zb + 0.78, 0.32)]
        g.face(tri1, frame, tuple(F.n))
        g.face([tri0[0], tri0[2], tri1[2], tri1[0]], frame, tuple(Vector(F.n) * 0.2 + Vector((0, 0, 1)) - F.u * 0.5), shade=1.05)
        g.face([tri0[2], tri0[1], tri1[1], tri1[2]], frame, tuple(Vector(F.n) * 0.2 + Vector((0, 0, 1)) + F.u * 0.5), shade=1.05)
        g.face([F.p(a - 0.42, zb + 0.1, 0.325), F.p(a + 0.42, zb + 0.1, 0.325), F.p(a, zb + 0.5, 0.325)], WALL, tuple(F.n), shade=0.85)


def arch_pts(a, zs, r, n=6):
    return [(a - r * math.cos(math.pi * i / n), zs + r * math.sin(math.pi * i / n)) for i in range(n + 1)]


def win_arch(g, F, a, z0, w, zs, idx, frame="white"):
    """Tall round-arched window: straight jambs to the springing zs, semicircular head (radius w / 2)."""
    r = w / 2
    a0, a1 = a - r, a + r
    arc = arch_pts(a, zs, r)
    dep = 0.26
    # reveal: jambs, sill, soffit segments
    g.face([F.p(a0, z0, 0), F.p(a0, z0, -dep), F.p(a0, zs, -dep), F.p(a0, zs, 0)], WALL, tuple(F.u), shade=0.78)
    g.face([F.p(a1, z0, 0), F.p(a1, z0, -dep), F.p(a1, zs, -dep), F.p(a1, zs, 0)], WALL, tuple(-F.u), shade=0.78)
    g.face([F.p(a0, z0, 0), F.p(a1, z0, 0), F.p(a1, z0, -dep), F.p(a0, z0, -dep)], WALL, (0, 0, 1), shade=0.9)
    for (x0, y0), (x1, y1) in zip(arc[:-1], arc[1:]):
        mx, my = (x0 + x1) / 2 - a, (y0 + y1) / 2 - zs
        nrm = Vector(F.u) * (-mx) + Vector((0, 0, -my))
        g.face([F.p(x0, y0, 0), F.p(x1, y1, 0), F.p(x1, y1, -dep), F.p(x0, y0, -dep)], WALL, tuple(nrm), shade=0.68)
    # glass: rectangle + fan
    gl = lit(idx)
    zr = (F.o.z + z0, F.o.z + zs + r)
    g.face([F.p(a0, z0, -dep), F.p(a1, z0, -dep), F.p(a1, zs, -dep), F.p(a0, zs, -dep)], gl, tuple(F.n), zr=zr)
    g.face([F.p(x, y, -dep) for x, y in arc], gl, tuple(F.n), zr=zr)
    t = 0.05
    quad(g, F, a - t, a + t, z0, zs + r, -dep + 0.04, "white")
    quad(g, F, a0, a1, zs - t, zs + t, -dep + 0.04, "white")
    quad(g, F, a0, a1, z0 + (zs - z0) * 0.45 - t, z0 + (zs - z0) * 0.45 + t, -dep + 0.04, "white")
    # moulded surround: jamb strips + arch band
    fw = 0.14
    quad(g, F, a0 - fw, a0, z0, zs, 0.035, frame)
    quad(g, F, a1, a1 + fw, z0, zs, 0.035, frame)
    outer = arch_pts(a, zs, r + fw)
    for (x0, y0), (x1, y1), (u0, v0), (u1, v1) in zip(arc[:-1], arc[1:], outer[:-1], outer[1:]):
        g.face([F.p(x0, y0, 0.035), F.p(u0, v0, 0.035), F.p(u1, v1, 0.035), F.p(x1, y1, 0.035)], frame, tuple(F.n))
    quad(g, F, a - 0.13, a + 0.13, zs + r - 0.05, zs + r + 0.3, 0.07, frame, 1.05)          # keystone
    front_box(g, F, a0 - 0.17, a1 + 0.17, z0 - 0.12, z0, 0.0, 0.15, frame, sides=False)
    return arc


def spandrels(g, F, a, zs, r, ztop, sw):
    """Wall above an arched window's head up to ztop (the hole was cut as a rectangle to ztop)."""
    arc = arch_pts(a, zs, r)
    half = len(arc) // 2
    left = arc[:half + 1]
    right = arc[half:]
    g.face([F.p(a - r, ztop)] + [F.p(x, y) for x, y in left] + [F.p(a, ztop)], sw, tuple(F.n))
    g.face([F.p(a, ztop)] + [F.p(x, y) for x, y in right] + [F.p(a + r, ztop)], sw, tuple(F.n))


# ---------------------------------------------------------------- the palace
def facade(g, F, side):
    """One long facade, a from 0 to L on frame F (origin on the link-wall line at floor datum)."""
    pr_of = PROJ[side]
    n_sec = len(SECS)
    for i, (kind, a0, a1) in enumerate(SECS):
        pr = pr_of[kind]
        Fs = shifted(F, pr)
        axes = [a0 + PIL + PITCH * (j + 0.5) for j in range(NAX[kind])]
        arched = side == "sea" and kind == "A"
        centre = i == n_sec // 2
        holes_pl, holes_up = [], []
        # ---- plinth storey
        for j, ax in enumerate(axes):
            if side == "sea":
                if centre:
                    holes_pl.append((ax - 0.75, ax + 0.75, 0.0, 2.75))
                else:
                    holes_pl.append((ax - 0.45, ax + 0.45, 1.05, 1.95))
            else:
                if centre:
                    continue
                holes_pl.append((ax - 0.55, ax + 0.55, 0.75, 2.55))
        if side == "land" and centre:
            holes_pl.append((a0 + 0.55, a1 - 0.55, 0.0, Z_PL))
        KM.wall_holes(g, Fs, a0, a1, SKIRT, Z_PL, holes_pl, "stone_light", shade=0.93)
        for (h0, h1, z0, z1) in holes_pl:
            if side == "sea" and centre:      # glass doors to the quay
                KM.reveal(g, Fs, h0, h1, z0, z1, 0.25, "stone_light")
                KM.glass(g, Fs, h0, h1, z0, z1, -0.25, "shopGlass")
                quad(g, Fs, (h0 + h1) / 2 - 0.04, (h0 + h1) / 2 + 0.04, z0, z1, -0.2, "metal_light")
                quad(g, Fs, h0, h1, 2.05, 2.13, -0.2, "metal_light")
            elif side == "land" and centre:
                KM.reveal(g, Fs, h0, h1, z0, z1, 0.3, "stone_light")
            else:
                KM.reveal(g, Fs, h0, h1, z0, z1, 0.22, "stone_light")
                KM.glass(g, Fs, h0, h1, z0, z1, -0.22, "glass")
                for k in (0.3, 0.7):
                    ax = h0 + (h1 - h0) * k
                    quad(g, Fs, ax - 0.025, ax + 0.025, z0, z1, -0.06, "metal")
        # rusticated joints on the plinth
        KM.grooves(g, Fs, a0, a1, [0.55, 1.1, 1.65, 2.2, 2.75] if side == "sea" else [0.5, 2.9],
                   [h for h in holes_pl], "stone_light")
        # ---- the two main storeys
        for fl, zb in ((0, Z_F1), (1, Z_F2)):
            for j, ax in enumerate(axes):
                if side == "land" and centre and fl == 0:
                    continue
                if arched:
                    holes_up.append((ax - WIN_W / 2, ax + WIN_W / 2, zb, zb + WIN_H + 0.55))
                else:
                    holes_up.append((ax - WIN_W / 2, ax + WIN_W / 2, zb, zb + WIN_H))
        if side == "land" and centre:
            holes_up.append((a0 + 0.55, a1 - 0.55, Z_PL, Z_M0))
        KM.wall_holes(g, Fs, a0, a1, Z_PL, Z_C0, holes_up, WALL)
        for fl, zb in ((0, Z_F1), (1, Z_F2)):
            for j, ax in enumerate(axes):
                if side == "land" and centre and fl == 0:
                    continue
                idx = int(a0 * 7 + j * 3 + fl * 5)
                if arched:
                    zs = zb + WIN_H + 0.55 - WIN_W / 2
                    win_arch(g, Fs, ax, zb, WIN_W, zs, idx)
                    spandrels(g, Fs, ax, zs, WIN_W / 2, zb + WIN_H + 0.55, WALL)
                else:
                    hood = None
                    if kind == "P":
                        hood = "pediment" if j == 1 else "cornice"
                    elif side == "land" or kind == "C":
                        hood = "cornice" if fl == 0 else None
                    win_rect(g, Fs, ax, zb, WIN_W, WIN_H, idx, hood=hood)
                if fl == 1:      # frieze panel over the upper window
                    quad(g, Fs, ax - 0.55, ax + 0.55, Z_FR + 0.15, Z_C0 - 0.22, 0.025, "stone_light", 0.86)
        # ---- pilasters (per storey) and string courses
        pil = []
        if kind == "P":       # giant-order corner pilasters, one piece over both storeys, proud of the bands
            for p0, p1 in ((a0, a0 + PIL + 0.2), (a1 - PIL - 0.2, a1)):
                front_box(g, Fs, p0, p1, Z_B1, Z_FR, 0.0, 0.24, GRID, 1.06, top=False)
                front_box(g, Fs, p0 - 0.05, p1 + 0.05, Z_FR - 0.22, Z_FR, 0.0, 0.3, GRID, 1.1)
        else:
            pil = [(a0, a0 + PIL), (a1 - PIL, a1)]
        if kind == "A":
            pil += [(a0 + PIL + PITCH * j - 0.17, a0 + PIL + PITCH * j + 0.17) for j in (1, 2)]
        for p0, p1 in pil:
            front_box(g, Fs, p0, p1, Z_B1, Z_M0, 0.0, 0.11, GRID, top=False)
            front_box(g, Fs, p0, p1, Z_M1, Z_FR, 0.0, 0.11, GRID, top=False)
            front_box(g, Fs, p0 - 0.04, p1 + 0.04, Z_FR - 0.18, Z_FR, 0.0, 0.16, GRID, 1.04)   # capital
        ext0 = 0.6 if i == 0 else 0.0
        ext1 = 0.6 if i == n_sec - 1 else 0.0
        for z0, z1, bp, sw, sh in ((Z_PL, Z_B1, 0.16, GRID, 1.0), (Z_M0, Z_M0 + 0.18, 0.1, GRID, 0.95),
                                   (Z_M0 + 0.18, Z_M1, 0.2, GRID, 1.02), (Z_FR - 0.02, Z_FR + 0.12, 0.12, GRID, 0.98),
                                   (Z_C0, Z_C1, 0.24, GRID, 1.0), (Z_C1, Z_EAVE, 0.55, "trim", 1.0)):
            g.fbox(Fs, a0 - ext0 * 0 - (bp if i == 0 else 0), a1 + (bp if i == n_sec - 1 else 0), z0, z1, 0.0, bp, sw,
                   skip=("back",), shade=sh)
        # ---- returns where this section stands proud of its neighbours
        for nb, at in ((i - 1, a0), (i + 1, a1)):
            prn = pr_of[SECS[nb][0]] if 0 <= nb < n_sec else None
            if prn is None or prn >= pr:
                continue
            nrm = -F.u if at == a0 else F.u
            g.face([F.p(at, SKIRT, prn), F.p(at, SKIRT, pr), F.p(at, Z_EAVE, pr), F.p(at, Z_EAVE, prn)], WALL,
                   tuple(nrm), shade=0.9)
        # long Turkish flags hung from the cornice on the sea front (refs/msgsu/04_night_flags.jpg)
        if side == "sea" and kind == "C" and i in (1, 5, 7, 11):
            am = (a0 + a1) / 2
            o = pr + 0.08
            zt = Z_C0 - 0.1
            atlas_quad(g, [Fs.p(am - 0.75, zt - 3.0, o), Fs.p(am + 0.75, zt - 3.0, o), Fs.p(am + 0.75, zt, o),
                           Fs.p(am - 0.75, zt, o)], "flag", rot=3)
            quad(g, Fs, am - 0.85, am + 0.85, zt - 0.02, zt + 0.06, o + 0.02, "metal")


def end_facade(g, F, a_lo, a_hi):
    axes = [2.6 + 3.36 * j for j in range(6)]
    holes_pl = [(ax - 0.45, ax + 0.45, 1.05, 1.95) for ax in axes]
    KM.wall_holes(g, F, a_lo, a_hi, SKIRT, Z_PL, holes_pl, "stone_light", shade=0.93)
    for h0, h1, z0, z1 in holes_pl:
        KM.reveal(g, F, h0, h1, z0, z1, 0.22, "stone_light")
        KM.glass(g, F, h0, h1, z0, z1, -0.22, "glass")
    KM.grooves(g, F, a_lo, a_hi, [0.55, 1.1, 1.65, 2.2, 2.75], holes_pl, "stone_light")
    holes = [(ax - WIN_W / 2, ax + WIN_W / 2, zb, zb + WIN_H) for zb in (Z_F1, Z_F2) for ax in axes]
    KM.wall_holes(g, F, a_lo, a_hi, Z_PL, Z_C0, holes, WALL)
    for k, (h0, h1, z0, z1) in enumerate(holes):
        win_rect(g, F, (h0 + h1) / 2, z0, WIN_W, WIN_H, k * 3, hood="cornice" if z0 < 5 else None)
        if z0 > 5:
            quad(g, F, h0 + 0.1, h1 - 0.1, Z_FR + 0.15, Z_C0 - 0.22, 0.025, "stone_light", 0.86)
    for p0, p1 in ((a_lo, a_lo + PIL), (a_hi - PIL, a_hi), (11.0 - 0.2, 11.0 + 0.2)):
        front_box(g, F, p0, p1, Z_B1, Z_M0, 0.0, 0.11, GRID, top=False)
        front_box(g, F, p0, p1, Z_M1, Z_FR, 0.0, 0.11, GRID, top=False)
    for z0, z1, bp, sw in ((Z_PL, Z_B1, 0.16, GRID), (Z_M0, Z_M0 + 0.18, 0.1, GRID),
                           (Z_M0 + 0.18, Z_M1, 0.2, GRID), (Z_FR - 0.02, Z_FR + 0.12, 0.12, GRID),
                           (Z_C0, Z_C1, 0.24, GRID), (Z_C1, Z_EAVE, 0.55, "trim")):
        g.fbox(F, a_lo - 0.7, a_hi + 0.7, z0 + 0.003, z1 + 0.003, 0.0, bp, sw, skip=("back",))


def roof(g, z_e):
    """Hip roof over the whole block + a hipped bump over every pavilion (same pitch, so valleys meet cleanly)."""
    tp = math.tan(PITCH_R)
    s_lo, s_hi = S0 - EAVE_O, S1 + EAVE_O
    t_lo, t_hi = T0 - EAVE_O, T1 + EAVE_O
    run = (t_hi - t_lo) / 2
    zr = z_e + run * tp
    tm = (t_lo + t_hi) / 2
    r_lo, r_hi = s_lo + run, s_hi - run
    E = lambda s, t, z=z_e: W(s, t, z)
    g.face([E(s_lo, t_lo), E(s_hi, t_lo), E(r_hi, tm, zr), E(r_lo, tm, zr)], ROOF, (NI.x * -1, NI.y * -1, 1.5))
    g.face([E(s_hi, t_hi), E(s_lo, t_hi), E(r_lo, tm, zr), E(r_hi, tm, zr)], ROOF, (NI.x, NI.y, 1.5), shade=0.93)
    g.face([E(s_lo, t_hi), E(s_lo, t_lo), E(r_lo, tm, zr)], ROOF, (-US.x, -US.y, 1.5), shade=0.96)
    g.face([E(s_hi, t_lo), E(s_hi, t_hi), E(r_hi, tm, zr)], ROOF, (US.x, US.y, 1.5), shade=0.9)
    # soffit and fascia
    g.face([E(s_lo, t_lo), E(s_hi, t_lo), E(s_hi, t_hi), E(s_lo, t_hi)], "stone_light", (0, 0, -1), shade=0.7)
    ring = [(s_lo, t_lo), (s_hi, t_lo), (s_hi, t_hi), (s_lo, t_hi)]
    for (sa, ta), (sb, tb) in zip(ring, ring[1:] + ring[:1]):
        mid = Vector(W2((sa + sb) / 2, (ta + tb) / 2)) - Vector(W2(S_MID, (T0 + T1) / 2))
        g.face([E(sa, ta, z_e - 0.22), E(sb, tb, z_e - 0.22), E(sb, tb, z_e + 0.02), E(sa, ta, z_e + 0.02)], "trim",
               (mid.x, mid.y, 0), shade=0.95)
    # pavilion hips
    for side, sgn, t_wall in (("sea", -1, T0), ("land", 1, T1)):
        for kind, a0, a1 in SECS:
            if kind != "P":
                continue
            pr = PROJ[side][kind]
            if side == "sea":
                sa, sb = S1 - a0, S1 - a1      # sea facade runs from S1 (a = 0) toward S0
            else:
                sa, sb = S0 + a0, S0 + a1
            s_l, s_r = min(sa, sb) - EAVE_O, max(sa, sb) + EAVE_O
            hw = (s_r - s_l) / 2
            sm = (s_l + s_r) / 2
            t_e = t_wall + sgn * (pr + EAVE_O)       # bump eave line
            t_me = t_wall + sgn * EAVE_O              # main eave line
            rise = hw * math.tan(math.radians(36.0))
            t_apex = t_e - sgn * hw
            t_back = t_me - sgn * (rise / tp)
            out = (NI.x * sgn, NI.y * sgn)
            g.face([E(s_l, t_e), E(s_r, t_e), E(sm, t_apex, z_e + rise)], ROOF, (out[0], out[1], 1.5),
                   shade=1.0 if side == "sea" else 0.93)
            g.face([E(s_l, t_e), E(sm, t_apex, z_e + rise), E(sm, t_back, z_e + rise), E(s_l, t_me)], ROOF,
                   (US.x, US.y, 1.5), shade=0.92)
            g.face([E(s_r, t_e), E(s_r, t_me), E(sm, t_back, z_e + rise), E(sm, t_apex, z_e + rise)], ROOF,
                   (-US.x, -US.y, 1.5), shade=0.97)
            g.face([E(s_l, t_e), E(s_r, t_e), E(s_r, t_me), E(s_l, t_me)], "stone_light", (0, 0, -1), shade=0.7)
            for (pa, pb, nn) in (((s_l, t_e), (s_r, t_e), out), ((s_l, t_me), (s_l, t_e), (US.x, US.y)), ((s_r, t_e), (s_r, t_me), (-US.x, -US.y))):
                g.face([E(*pa, z_e - 0.22), E(*pb, z_e - 0.22), E(*pb, z_e + 0.02), E(*pa, z_e + 0.02)], "trim", (nn[0], nn[1], 0), shade=0.95)
    # chimneys
    for s, t in ((S0 + 14, T0 + 6), (S0 + 30, T1 - 5), (S1 - 30, T0 + 6), (S1 - 14, T1 - 5), (S_MID - 4, T0 + 8), (S_MID + 4, T1 - 7)):
        x, y, _ = W(s, t)
        z = z_e + (min(t - t_lo, t_hi - t, s - s_lo, s_hi - s)) * tp
        obox(g, (x, y), US, 0.35, 0.35, z - 1.0, z + 1.1, "stone_light", 0.95)
        obox(g, (x, y), US, 0.45, 0.45, z + 1.1, z + 1.25, "stone_light", 1.0)


def portico(g, F, z0):
    """Modern entrance on the land side, centre section (refs/msgsu/06_entrance_portico_sign.jpg): two square piers,
    a flat canopy whose fascia carries the logo and the university's name, a two-storey glazed entrance, steps."""
    kind, a0, a1 = SECS[len(SECS) // 2]
    pr = PROJ["land"][kind]
    Fs = shifted(F, pr)
    g0, g1 = a0 + 0.55, a1 - 0.55
    # glazed entrance in the opening
    KM.glass(g, Fs, g0, g1, 0.0, Z_M0, -0.3, "shopGlass")
    for k in range(6):
        ax = g0 + (g1 - g0) * k / 5
        quad(g, Fs, ax - 0.05, ax + 0.05, 0.0, Z_M0, -0.26, "metal_light")
    for z in (2.7, 5.2):
        quad(g, Fs, g0, g1, z - 0.06, z + 0.06, -0.26, "metal_light")
    # canopy
    c0, c1, dep, zc0, zc1 = a0 - 1.6, a1 + 1.6, 4.4, 7.35, 8.15
    g.fbox(Fs, c0, c1, zc0, zc1, 0.0, dep, "white", skip=("back",), shade=1.0)
    g.fbox(Fs, c0 + 0.1, c1 - 0.1, zc1, zc1 + 0.06, 0.0, dep - 0.1, "metal_light", skip=("back", "bottom"))
    for px in (c0 + 0.6, c1 - 0.6):
        g.fbox(Fs, px - 0.38, px + 0.38, SKIRT, zc0, dep - 1.0, dep - 0.24, "white", skip=("top",), shade=0.97)
    # fascia: logo + name (dark navy letters, as on the real canopy)
    of = dep + 0.004
    cm = (c0 + c1) / 2
    lh = 0.36
    atlas_quad(g, [Fs.p(c0 + 0.35, zc0 + 0.1, of), Fs.p(c0 + 1.25, zc0 + 0.1, of), Fs.p(c0 + 1.25, zc0 + 0.69, of),
                   Fs.p(c0 + 0.35, zc0 + 0.69, of)], "logo")
    lm_lib.text_faces(g, "MİMAR SİNAN GÜZEL SANATLAR ÜNİVERSİTESİ", Fs.p(cm + 0.55, (zc0 + zc1) / 2, of), Fs.u,
                      (0, 0, 1), lh, "blue", depth=0.0, size_w=(c1 - c0) - 1.9, font=SANS, shade=0.55)
    # entrance platform (granite)
    g.fbox(Fs, g0 - 0.6, g1 + 0.6, SKIRT, 0.0, 0.0, 1.6, "concrete", skip=("back",))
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
            if -680 < q[0] < -470 and -600 < q[1] < -460:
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


def build():
    vis, colc, far = lm_lib.new_scene()
    GROUND.extend(load_ground())
    z0 = max(ground(*W2(s, t)) for s in (S0, S_MID, S1) for t in (T0, T1)) + 0.02
    print("floor datum", round(z0, 3))
    g = G(glob=True, ao=True)
    col = lm_lib.Col()
    # ---------------- palace
    F_sea = Fr(W(S1, T0, z0), (-US.x, -US.y, 0))
    F_land = Fr(W(S0, T1, z0), (US.x, US.y, 0))
    facade(g, F_sea, "sea")
    facade(g, F_land, "land")
    F_ne = Fr(W(S0, T0, z0), (NI.x, NI.y, 0))
    F_sw = Fr(W(S1, T1, z0), (-NI.x, -NI.y, 0))
    end_facade(g, F_ne, -PROJ["sea"]["P"], D + PROJ["land"]["P"])
    end_facade(g, F_sw, -PROJ["land"]["P"], D + PROJ["sea"]["P"])
    roof(g, z0 + Z_EAVE)
    Fs_p, c0, c1, dep = portico(g, F_land, z0)
    # collision: main block + pavilions + arched groups + portico piers + steps
    def col_rect(s_a, s_b, t_a, t_b, zz0, zz1):
        pts = [W2(s_a, t_a), W2(s_b, t_a), W2(s_b, t_b), W2(s_a, t_b)]
        col.prism(pts, zz0, zz1)
    col_rect(S0, S1, T0, T1, z0 - 1.0, z0 + Z_EAVE)
    for side, t_wall, sgn in (("sea", T0, -1), ("land", T1, 1)):
        for kind, a0, a1 in SECS:
            pr = PROJ[side][kind]
            if pr <= 0:
                continue
            sa, sb = (S1 - a1, S1 - a0) if side == "sea" else (S0 + a0, S0 + a1)
            ta, tb = sorted((t_wall, t_wall + sgn * pr))
            col_rect(sa + 0.01, sb - 0.01, ta - 0.02 * sgn if sgn < 0 else ta, tb, z0 - 1.0, z0 + Z_C0)
    kind, a0, a1 = SECS[len(SECS) // 2]
    for px in (c0 + 0.6, c1 - 0.6):
        p = Fs_p.p(px, 0, dep - 0.62)
        col.box((p[0], p[1]), (US.x, US.y), 0.4, 0.4, z0 - 1.0, z0 + 7.3)
    p = Fs_p.p((a0 + a1) / 2, 0, 0.7)
    col.box((p[0], p[1]), (US.x, US.y), (a1 - a0) / 2 - 0.0, 0.72, z0 - 1.0, z0 + 0.0)
    # ---------------- quay: sculptures, students, benches
    q = G(ao=True)
    sc_s = S_MID + 1.0
    x, y = W2(sc_s, T0 - 3.3)
    sculpture_white(q, x, y, ground(x, y), 11)
    col.box((x, y), (US.x, US.y), 0.72, 0.72, ground(x, y) - 0.5, ground(x, y) + 2.4)
    for k, (s, t, yaw, pose, carry) in enumerate(((S_MID - 3.0, T0 - 2.2, 2.4, "stand", "bag"), (S_MID - 2.3, T0 - 2.6, -0.9, "stand", None),
                                                  (S_MID + 6.5, T0 - 4.0, 0.3, "walk", "portfolio"), (S_MID - 18, T0 - 3.0, 2.0, "walk", "bag"),
                                                  (S_MID + 22, T0 - 2.6, -2.2, "stand", None), (S_MID + 23.0, T0 - 2.0, 0.9, "stand", "bag"))):
        x, y = W2(s, t)
        yaw_w = math.atan2(US.y, US.x) + yaw
        person(q, x, y, ground(x, y), yaw_w, 100 + k, pose, carry)
    # ---------------- garden + street front
    road = road_line()
    fence = offset_line(road, 11.0)
    ne_pt, ne_i = ray_hit_line(W2(S0 + 0.3, T1 + 0.5), NI, fence)
    sw_pt, sw_i = ray_hit_line(W2(S1 - 0.3, T1 + 0.5), NI, fence)
    gate_c, gate_i = ray_hit_line(W2(S_MID, T1 + 4.0), NI, fence)
    gate_c = Vector(gate_c)
    line = sub_line(fence, ne_pt, ne_i, sw_pt, sw_i)
    # split at the gate and the name wall (name wall NE of the gate)
    def cut_at(poly, dist_from_start):
        acc = 0.0
        for i, (a, b) in enumerate(zip(poly, poly[1:])):
            ln = math.dist(a, b)
            if acc + ln >= dist_from_start:
                p = tuple(Vector(a).lerp(Vector(b), (dist_from_start - acc) / ln))
                return poly[:i + 1] + [p], [p] + poly[i + 1:]
            acc += ln
        return poly, [poly[-1]]
    s_gate = 0.0
    acc = 0.0
    best = (1e9, 0)
    for a, b in zip(line, line[1:]):
        ln = math.dist(a, b)
        for k in range(21):
            p = Vector(a).lerp(Vector(b), k / 20)
            dd = (p - gate_c).length
            if dd < best[0]:
                best = (dd, acc + ln * k / 20)
        acc += ln
    s_gate = best[1]
    GATE_W, WALL_L = 7.0, 13.5
    part_a, rest = cut_at(line, s_gate - GATE_W / 2 - WALL_L)
    wall_part, rest2 = cut_at(rest, WALL_L)
    gate_part, part_b = cut_at(rest2, GATE_W)
    fg = G(ao=True)
    inward = Vector((-NI.x, -NI.y))
    fence_run(fg, col, resample(part_a, 2.9), inward)
    fence_run(fg, col, resample(part_b, 2.9), inward)
    # side fences (straight, from the building corners to the street fence)
    for corner, hit in ((W2(S0 + 0.3, T1 + 0.5), ne_pt), (W2(S1 - 0.3, T1 + 0.5), sw_pt)):
        fence_run(fg, col, resample([corner, hit], 2.9), US)
    # ---- marble name wall (refs/msgsu/07_gate_marble_lettering.jpg)
    wa, wb = Vector(wall_part[0]), Vector(wall_part[-1])
    wu = (wb - wa).normalized()
    wc = (wa + wb) / 2
    zw = min(ground(*wa), ground(*wb), ground(*wc))
    road_n = Vector((wu.y, -wu.x))
    if road_n.dot(Vector((NI.x, NI.y))) < 0:
        road_n = -road_n                       # outward = toward the road (inland)
    WH = 3.0
    obox(fg, wc, wu, WALL_L / 2, 0.35, zw - 0.4, zw + 0.25, "concrete", 0.9)
    obox(fg, wc, wu, WALL_L / 2 - 0.05, 0.3, zw + 0.25, zw + WH, "white", 1.0)
    obox(fg, wc, wu, WALL_L / 2 + 0.05, 0.36, zw + WH, zw + WH + 0.12, "stone_light", 1.08)
    col.box(tuple(wc), tuple(wu), WALL_L / 2, 0.36, zw - 0.5, zw + WH)
    of = 0.305
    O = lambda a, z, o=of: (wc.x + wu.x * a + road_n.x * o, wc.y + wu.y * a + road_n.y * o, zw + z)
    right = Vector((-road_n.y, road_n.x, 0))
    if Vector((right.x, right.y, 0)).cross(Vector((0, 0, 1))).dot(Vector((road_n.x, road_n.y, 0))) < 0:
        right = -right
    lm_lib.text_faces(fg, "MİMAR SİNAN", O(0, 2.32), right, (0, 0, 1), 0.62, "metal", depth=0.0,
                      size_w=WALL_L - 1.6, font=SERIF, shade=0.9)
    lm_lib.text_faces(fg, "GÜZEL SANATLAR ÜNİVERSİTESİ", O(0, 1.5), right, (0, 0, 1), 0.52, "metal", depth=0.0,
                      size_w=WALL_L - 1.0, font=SERIF, shade=0.9)
    lp = Vector(O(0, 0.0))
    lw, lh2 = 1.1, 1.1 / 1.53
    rr = Vector(right)
    atlas_quad(fg, [tuple(lp - rr * lw / 2 + Vector((0, 0, 0.35))), tuple(lp + rr * lw / 2 + Vector((0, 0, 0.35))),
                    tuple(lp + rr * lw / 2 + Vector((0, 0, 0.35 + lh2))), tuple(lp - rr * lw / 2 + Vector((0, 0, 0.35 + lh2)))], "logo")
    # ---- gate: marble piers, closed sliding iron gate, lanterns
    ga, gb = Vector(gate_part[0]), Vector(gate_part[-1])
    gu = (gb - ga).normalized()
    zg = min(ground(*ga), ground(*gb))
    for p in (ga, gb):
        obox(fg, p, gu, 0.5, 0.5, zg - 0.4, zg + 3.3, "white", 0.98)
        obox(fg, p, gu, 0.6, 0.6, zg + 3.3, zg + 3.45, "stone_light", 1.06)
        col.box(tuple(p), tuple(gu), 0.5, 0.5, zg - 0.5, zg + 3.3)
        KM.lantern(fg, (p.x, p.y, zg + 3.95), 1.2)
        fg.cyl(p.x, p.y, zg + 3.45, zg + 3.5, 0.06, 6, "metal")
    p0, p1 = ga + gu * 0.5, gb - gu * 0.5
    mid = (p0 + p1) / 2
    for qa, qb in ((p0, mid), (mid, p1)):
        atlas_quad(fg, [(qa.x, qa.y, zg + 0.08), (qb.x, qb.y, zg + 0.08), (qb.x, qb.y, zg + 2.15), (qa.x, qa.y, zg + 2.15)],
                   "rail", two_sided=True)
    fg.beam((p0.x, p0.y, zg + 0.08), (p1.x, p1.y, zg + 0.08), 0.08, 0.08, "metal")
    col.box(tuple((p0 + p1) / 2), tuple(gu), (p1 - p0).length / 2, 0.12, zg - 0.5, zg + 2.15)
    # guard booth inside, SW of the gate
    bc = gb + gu * 2.6 + Vector((NI.x, NI.y)) * -3.2
    bz = ground(*bc)
    obox(fg, bc, gu, 1.1, 1.1, bz - 0.2, bz + 2.5, "white")
    obox(fg, bc, gu, 1.3, 1.3, bz + 2.5, bz + 2.7, "metal_light", 1.0)
    Fb = Fr((bc.x - gu.x * 1.1 + road_n.x * 1.1, bc.y - gu.y * 1.1 + road_n.y * 1.1, bz), (gu.x, gu.y, 0))
    if Vector(Fb.n).dot(Vector((road_n.x, road_n.y, 0))) < 0:
        Fb = Fr((bc.x + gu.x * 1.1 + road_n.x * 1.1, bc.y + gu.y * 1.1 + road_n.y * 1.1, bz), (-gu.x, -gu.y, 0))
    KM.glass(fg, Fb, 0.25, 1.95, 1.0, 2.1, 0.01, "glassLit")
    # flag pole inside the gate (state university), and the İETT stop plate at the fence line
    fp = ga - gu * 3.0 - road_n * 4.5
    flagpole(fg, fp.x, fp.y, ground(*fp), 11.5, math.atan2(gu.y, gu.x) + 0.25)
    dp = gb + gu * 9.0 + road_n * 1.9
    dz = ground(*dp)
    # IETT stop plate on a dark red pole with two arms (refs/msgsu/08_street_bus_stop.jpg), plate on the garden side
    fg.cyl(dp.x, dp.y, dz - 0.2, dz + 3.05, 0.055, 6, "oxblood")
    du = Vector((-road_n.x, -road_n.y, 0))
    pw, ph = 0.95, 0.57
    base = Vector((dp.x, dp.y, dz + 2.3))
    for zz in (0.1, ph - 0.1):
        fg.beam(tuple(base + Vector((0, 0, zz))), tuple(base + du * 0.12 + Vector((0, 0, zz))), 0.04, 0.04, "oxblood")
    q0 = base + du * 0.1
    atlas_quad(fg, [tuple(q0), tuple(q0 + du * pw), tuple(q0 + du * pw + Vector((0, 0, ph))), tuple(q0 + Vector((0, 0, ph)))],
               "durak", two_sided=True)
    # ---- garden: path, lawns with clipped hedges, sculptures, benches, lamps, students
    gg = G(ao=True)
    portico_front = Vector(W2(S_MID, T1 + PROJ["land"]["A"] + dep))
    pdir = (gate_c - portico_front).normalized()
    plen = (gate_c - portico_front).length
    pn = Vector((-pdir.y, pdir.x))
    nseg = 8
    for k in range(nseg):
        a = portico_front + pdir * (plen * k / nseg)
        b = portico_front + pdir * (plen * (k + 1) / nseg)
        pts = [a - pn * 2.2, b - pn * 2.2, b + pn * 2.2, a + pn * 2.2]
        gg.face([(p.x, p.y, ground(p.x, p.y) + 0.03) for p in pts], "stone_light", (0, 0, 1), shade=1.04)
    # lawns: either side of the path, from the palace to 3 m short of the fence
    def lawn(sa, sb, shade):
        sl = sorted((sa, sb))
        tl0 = T1 + 4.0
        for k in range(6):
            s_a = sl[0] + (sl[1] - sl[0]) * k / 6
            s_b = sl[0] + (sl[1] - sl[0]) * (k + 1) / 6
            ta = ray_hit_line(W2(s_a, tl0), NI, fence)[0]
            tb = ray_hit_line(W2(s_b, tl0), NI, fence)[0]
            t_a = st_of(*ta)[1] - 3.5
            t_b = st_of(*tb)[1] - 3.5
            m = 4
            for j in range(m):
                q = [(s_a, tl0 + (t_a - tl0) * j / m), (s_b, tl0 + (t_b - tl0) * j / m),
                     (s_b, tl0 + (t_b - tl0) * (j + 1) / m), (s_a, tl0 + (t_a - tl0) * (j + 1) / m)]
                gg.face([(*W2(s, t), ground(*W2(s, t)) + 0.06) for s, t in q], "plant", (0, 0, 1),
                        shade=shade * (0.95 + 0.1 * ((k + j) % 2)))
            # hedge along the path side and the palace side
        return sl
    for sa, sb in ((S0 + 6.0, S_MID - 4.5), (S_MID + 4.5, S1 - 6.0)):
        lawn(sa, sb, 1.0)
        for s_edge in (sa, sb):
            ta = st_of(*ray_hit_line(W2(s_edge, T1 + 4.0), NI, fence)[0])[1] - 3.5
            a = Vector(W2(s_edge, T1 + 4.5))
            b = Vector(W2(s_edge, ta))
            c = (a + b) / 2
            hz = ground(*c)
            obox(gg, c, (b - a).normalized(), (b - a).length / 2, 0.35, hz - 0.1, hz + 0.6, "plant_dark", 0.9)
        a = Vector(W2(sa, T1 + 4.0))
        b = Vector(W2(sb, T1 + 4.0))
        c = (a + b) / 2
        obox(gg, c, (b - a).normalized(), (b - a).length / 2, 0.35, ground(*c) - 0.1, ground(*c) + 0.6, "plant_dark", 0.9)
    # sculptures on the lawns (fine-arts school): bronze figure and a white abstract stone
    x, y = W2(S_MID - 13.0, T1 + 9.0)
    sculpture_bronze(gg, x, y, ground(x, y), math.atan2(-NI.y, -NI.x) * 0 + math.atan2(NI.y, NI.x), 7)
    x, y = W2(S_MID + 14.0, T1 + 10.0)
    sculpture_white(gg, x, y, ground(x, y), 23)
    # benches along the path + students
    for k, (s, t, yaw) in enumerate(((S_MID - 3.4, T1 + 12, 0.0), (S_MID + 3.4, T1 + 12, math.pi), (S_MID - 3.4, T1 + 18, 0.0))):
        x, y = W2(s, t)
        yaw_w = math.atan2(US.y, US.x) + yaw + math.pi / 2
        bench(gg, x, y, ground(x, y), yaw_w)
    students = ((S_MID - 0.8, T1 + 8.0, 1.0, "walk", "portfolio"), (S_MID + 0.9, T1 + 13.5, -1.2, "walk", "bag"),
                (S_MID + 0.4, T1 + 7.2, 2.6, "stand", "bag"), (S_MID - 0.2, T1 + 6.6, -0.7, "stand", None),
                (S_MID - 3.0, T1 + 12.0, 0.0, "sit", None), (S_MID + 3.0, T1 + 12.0, math.pi, "sit", "bag"),
                (S_MID - 9.0, T1 + 14.0, 0.6, "sit", None), (S_MID - 8.2, T1 + 14.6, 2.6, "sit", "portfolio"),
                (S_MID + 10.0, T1 + 6.0, -2.0, "stand", "portfolio"), (S_MID + 10.7, T1 + 6.4, 1.3, "stand", None),
                (S_MID - 1.5, T1 + 20.0, -1.6, "walk", "bag"))
    for k, (s, t, yaw, pose, carry) in enumerate(students):
        x, y = W2(s, t)
        yaw_w = math.atan2(US.y, US.x) + yaw
        if pose == "sit" and k in (4, 5):
            yaw_w = math.atan2(US.y, US.x) + (math.pi / 2 if k == 4 else -math.pi / 2)
        person(gg, x, y, ground(x, y) + (0.0 if pose != "sit" or k > 5 else 0.0), yaw_w, 300 + k, pose, carry)
    for s, t in ((S_MID - 6.0, T1 + 6.0), (S_MID + 6.0, T1 + 6.0)):
        x, y = W2(s, t)
        lamp(gg, x, y, ground(x, y), math.atan2(US.y, US.x))
    # ---------------- meshes
    parts = (("lmx_msgsu", g), ("lmx_msgsu_quay", q), ("lmx_msgsu_front", fg), ("lmx_msgsu_garden", gg))
    tris = 0
    for name, gx in parts:
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(gx, name))
        tris += gx.tris()
        print("mesh", name, gx.tris())
    lm_lib.add_mesh(colc, "COL_landmarks_msgsu", col.mesh("COL_landmarks_msgsu"))
    print("LM_VIS triangles", lm_lib.stats(vis), "collision pieces verts", len(col.v))
    # ---------------- patch
    foot = [W2(S0 - 1.5, T0 - 1.5), W2(S1 + 1.5, T0 - 1.5), W2(S1 + 1.5, T1 + 5.5), W2(S0 - 1.5, T1 + 5.5)]
    old_poly = [tuple(p) for p in offset_line(road_line(), 12.0) if -598 < p[0] < -515] + \
               [tuple(p) for p in reversed(offset_line(road_line(), 29.0)) if -600 < p[0] < -512]
    strip = [tuple(p) for p in offset_line(line, 0.9)] + [tuple(p) for p in reversed(offset_line(line, -0.9))]
    on_fence = loose_inside(strip)
    print("loose placements on the fence line:", on_fence)
    kinds = sorted({m for _, m, _, _ in on_fence if not m.startswith("K_tree")})
    patch = {
        "replace": ["lm_msgsu"],
        "col_clear": [[list(p) for p in old_poly]],
        "far_clear": [[list(p) for p in old_poly]],
        "bld_clear": [[list(p) for p in foot]],
        "spots": {"msgsu": list(W2(S_MID, (T0 + T1) / 2))},
    }
    # the sidewalk lamp standing right in front of the marble name wall (it hid the lettering)
    lx, ly = -561.57, -525.02
    patch["dress_clear"] = [{"poly": [[lx - 1.0, ly - 1.0], [lx + 1.0, ly - 1.0], [lx + 1.0, ly + 1.0], [lx - 1.0, ly + 1.0]],
                             "kinds": ["K_lamp_street"]}]
    if kinds:
        patch["dress_clear"].append({"poly": [list(p) for p in strip], "kinds": kinds})
    lm_lib.save(GROUP, patch)
    print("SAVED", GROUP, "tris", tris)


def loose_inside(poly):
    lay = json.load(open(os.path.join(ROOT, "public", "map", "besiktas", "city_layout.json"), encoding="utf-8"))
    out = []
    for i, ins in enumerate(lay["instances"]):
        if "b" in ins:
            continue
        x, y = ins["p"][0], -ins["p"][2]
        if not (-650 < x < -480 and -640 < y < -490):
            continue
        if point_in_poly((x, y), poly):
            out.append([i, lay["modules"][ins["m"]], round(x, 2), round(y, 2)])
    return out


def point_in_poly(p, poly):
    x, y = p
    inside = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


build()
