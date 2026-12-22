# Bahçeşehir Üniversitesi (BAU), Beşiktaş South campus on Çırağan Caddesi: the seafront main block (glazed café
# storey, two floors of blue curtain wall between white piers, the tall white attic with the diamond logo, "BAU" and
# "BAHÇEŞEHİR UNIVERSITY"), the lower right wing (blue glass, white piers, dark attic band with small windows), a
# cream annex, the sea garden (lawns, flag row, guard booth with the BAU plate, plane trees, granite planters,
# benches, café parasols, students) and the big Turkish flag on the quay. The road side copies the sea-side language
# (no photos of it were found) with an entrance canopy and the BAU plate. Replaces generic row houses.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/bau/build_bau.py
# Writes bau.blend (LM_VIS / LM_COL / LM_FAR) and patch.json. The atlas (slot 10) comes from make_atlas.py.
#
# Frame: a along Çırağan Cd toward Ortaköy (NE), d from the road centreline toward the sea, z up.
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
import kit_modules3 as KM3  # noqa: E402

GROUP, SLOT = "bau", 10
RECT = {"diamond": (4, 4, 200, 200), "full": (208, 4, 300, 108), "flag_tr": (208, 116, 150, 100),
        "flag_bau": (362, 116, 146, 100), "flag_eu": (208, 220, 150, 100), "plate": (4, 212, 200, 72)}
SERIF = "C:/Windows/Fonts/timesbd.ttf"
NAVY = "screen"                          # darkest blue swatch, for the lettering on the cream attic
SANS = "C:/Windows/Fonts/segoeuib.ttf"

O = Vector((210.0, 65.93))
U = Vector((0.9652, 0.2612))             # along the road, NE
N = Vector((0.2612, -0.9652))            # toward the sea
D0, D1 = 13.0, 27.0                      # road face, sea face
A_W, A_M0, A_M1, A_E = -3.0, 5.0, 31.0, 68.5   # annex | main block | right wing
H_ANNEX, H_MAIN, H_WING = 11.2, 15.3, 10.9


def P2(a, d):
    p = O + U * a + N * d
    return (p.x, p.y)


def P(a, d, z=0.0):
    p = O + U * a + N * d
    return (p.x, p.y, z)


# ---------------------------------------------------------------- ground (read from the render context, never written)
GROUND = []


def load_ground():
    with bpy.data.libraries.load(os.path.join(HERE, "context.blend"), link=False) as (src, dst):
        dst.meshes = [m for m in src.meshes if m.startswith(("city_land", "city_sidewalk", "city_road"))]
    for me in dst.meshes:
        if me is None:
            continue
        GROUND.append(BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons]))
        bpy.data.meshes.remove(me)


def ground(x, y):
    best = None
    for t in GROUND:
        hit = t.ray_cast(Vector((x, y, 60.0)), Vector((0, 0, -1)))
        if hit[0] is not None and (best is None or hit[0].z > best):
            best = hit[0].z
    return 0.15 if best is None else best


# ---------------------------------------------------------------- helpers
def obox(g, c, u, hx, hy, z0, z1, sw, shade=1.0, top=True):
    u = Vector((u[0], u[1])).normalized()
    n = Vector((-u.y, u.x))
    ring = lambda z: [(c[0] + u.x * a + n.x * b, c[1] + u.y * a + n.y * b, z) for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    r0, r1 = ring(z0), ring(z1)
    for i in range(4):
        j = (i + 1) % 4
        pts = [r0[i], r0[j], r1[j], r1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(2)]
        g.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], 0), None, shade)
    if top:
        g.face(r1, sw, (0, 0, 1), None, shade)


def quad(g, F, a0, a1, z0, z1, o, sw, shade=1.0):
    g.face([F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], sw, tuple(F.n), shade=shade)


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


def fquad(g, F, a0, a1, z0, z1, o, key, two_sided=False):
    lmq(g, [F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], RECT[key], two_sided=two_sided)


# ---------------------------------------------------------------- facade pieces
def curtain(g, F, a0, a1, z0, z1, o, cols, floors, seed):
    """Blue reflective curtain wall: glass panels with a little tone play, aluminium mullions and transoms."""
    r = random.Random(seed)
    KM.glass(g, F, a0, a1, z0, z1, o, "glass")
    w = (a1 - a0) / cols
    for i in range(cols):
        for j in range(floors):
            if r.random() < 0.3:
                zz0 = z0 + (z1 - z0) * j / floors
                zz1 = z0 + (z1 - z0) * (j + 1) / floors
                quad(g, F, a0 + w * i, a0 + w * (i + 1), zz0, zz1, o + 0.005, r.choice(("sky", "glass", "glassLit2")),
                     r.uniform(0.85, 1.1))
    for i in range(cols + 1):
        am = a0 + w * i
        g.fbox(F, am - 0.045, am + 0.045, z0, z1, o, o + 0.07, "metal_light", skip=("back", "bottom", "top"))
    for j in range(floors + 1):
        zz = z0 + (z1 - z0) * j / floors
        g.fbox(F, a0, a1, zz - 0.05 if j else zz, zz + 0.05 if j < floors else zz, o, o + 0.07, "metal_light",
               skip=("back", "left", "right"))


def pier(g, F, a0, a1, z0, z1, o0, o1, sw="white"):
    g.fbox(F, a0, a1, z0, z1, o0, o1, sw, skip=("back", "bottom"))


def awning(g, F, a0, a1, z, depth, sw="awn_white"):
    """Flat café awning: fabric slope out from the wall plus a short valance."""
    p = [F.p(a0, z, 0.0), F.p(a1, z, 0.0), F.p(a1, z - 0.45, depth), F.p(a0, z - 0.45, depth)]
    g.face(p, sw, tuple(Vector(F.n) * 0.4 + Vector((0, 0, 1))))
    g.face(p[::-1], sw, tuple(-Vector(F.n) * 0.4 - Vector((0, 0, 1))), shade=0.62)
    v = [F.p(a0, z - 0.45, depth), F.p(a1, z - 0.45, depth), F.p(a1, z - 0.75, depth), F.p(a0, z - 0.75, depth)]
    g.face(v, sw, tuple(F.n), shade=0.95)
    g.face(v[::-1], sw, tuple(-Vector(F.n)), shade=0.6)
    for aa in (a0 + 0.1, a1 - 0.1):
        g.beam(F.p(aa, z - 0.05, 0.0), F.p(aa, z - 0.47, depth), 0.04, 0.04, "metal")


def main_front(g, F, a0, a1, sea):
    """Main block face: café / lobby storey, two curtain-wall floors in three bays between white piers, attic."""
    w = a1 - a0
    pw = 1.3
    piers = [a0 + (w - pw) * k / 3 for k in range(4)]
    # ground storey: recessed glazing behind the piers
    KM.glass(g, F, a0, a1, 0.0, 4.4, -1.1, "shopGlass")
    for k in range(13):
        am = a0 + w * k / 12
        g.fbox(F, am - 0.05, am + 0.05, 0.0, 4.4, -1.1, -1.02, "metal_light", skip=("back", "bottom", "top"))
    g.fbox(F, a0, a1, 2.75, 2.85, -1.1, -1.02, "metal_light", skip=("back", "left", "right"))
    g.face([F.p(a0, 4.4, -1.1), F.p(a1, 4.4, -1.1), F.p(a1, 4.4, 0.0), F.p(a0, 4.4, 0.0)], "white", (0, 0, -1), shade=0.75)
    g.face([F.p(a0, 0.02, -1.1), F.p(a0, 0.02, 0.0), F.p(a1, 0.02, 0.0), F.p(a1, 0.02, -1.1)], "concrete", (0, 0, 1))
    # floor slab edge band between ground storey and curtain wall
    g.fbox(F, a0, a1, 4.4, 4.95, 0.0, 0.18, "white", skip=("back",))
    # curtain wall bays
    for k in range(3):
        b0, b1 = piers[k] + pw, piers[k + 1]
        curtain(g, F, b0, b1, 4.95, 11.4, 0.0, 6, 2, 17 + k + (0 if sea else 40))
        quad(g, F, b0, b1, 8.05, 8.45, 0.075, "metal", 0.9)       # spandrel at the floor line
    for pa in piers:
        pier(g, F, pa, pa + pw, 0.0, 11.4, 0.0, 0.38)
    # attic fascia + coping + roof railing
    g.fbox(F, a0 - 0.1, a1 + 0.1, 11.4, H_MAIN - 0.25, 0.0, 0.42, "cream", skip=("back",), shade=1.02)
    g.fbox(F, a0 - 0.15, a1 + 0.15, H_MAIN - 0.25, H_MAIN, -0.2, 0.5, "metal_light", skip=("back",))
    KM.railing(g, shifted(F, -0.4), a0 + 0.3, a1 - 0.3, H_MAIN, 0.0, 0.04, "metal_light", h=1.0, step=0.5)
    # awnings over the café on the sea side, over the entrance on the road side
    if sea:
        for k in range(3):
            awning(g, F, piers[k] + pw + 0.15, piers[k + 1] - 0.15, 3.75, 2.2)
    return piers


def shifted(F, o):
    return Fr(F.p(0, 0, o), F.u)


def bau_lettering(g, F, am, z_mid, o, scale, english, lines=True):
    """Diamond (atlas) + 'BAU' as channel letters + the name in two lines (each about half the BAU height), dark navy
    on the cream attic, as on the real fascia (refs/bau/05_sign_closeup.jpg). lines=False: diamond + BAU only."""
    h = 2.25 * scale
    wb = 5.0 * scale
    wl = 7.4 * scale
    total = 2.6 * scale + 0.3 * scale + wb + ((0.5 * scale + wl) if lines else 0.0)
    x = am - total / 2
    fquad(g, F, x, x + 2.6 * scale, z_mid - 1.3 * scale, z_mid + 1.3 * scale, o + 0.01, "diamond")
    x += 2.9 * scale
    lm_lib.text_faces(g, "BAU", F.p(x + wb / 2, z_mid, o), F.u, (0, 0, 1), h, NAVY, depth=0.14 * scale,
                      size_w=wb, font=SERIF)
    if not lines:
        return
    x += wb + 0.5 * scale
    l1, l2 = ("BAHÇEŞEHİR", "UNIVERSITY") if english else ("BAHÇEŞEHİR", "ÜNİVERSİTESİ")
    # text_faces fits the whole glyph box (accents included) to the height: 1.3 gives ~1.05 m capitals
    for txt, dz in ((l1, 0.6), (l2, -0.62)):
        lm_lib.text_faces(g, txt, F.p(x + wl / 2, z_mid + dz * scale, o + 0.005), F.u, (0, 0, 1), 1.3 * scale, NAVY,
                          size_w=wl, font=SERIF)


def wing_front(g, F, a0, a1, sea, seed):
    """Right wing face: glazed ground storey, one curtain-wall floor between white piers, dark attic band with a row
    of small windows (refs/bau/02_front_bau_sign.jpg, right)."""
    w = a1 - a0
    n = 7
    pw = 0.75
    bay = (w - pw) / n
    KM.glass(g, F, a0, a1, 0.0, 4.1, -0.6, "shopGlass")
    g.face([F.p(a0, 4.1, -0.6), F.p(a1, 4.1, -0.6), F.p(a1, 4.1, 0.0), F.p(a0, 4.1, 0.0)], "white", (0, 0, -1), shade=0.75)
    g.face([F.p(a0, 0.02, -0.6), F.p(a0, 0.02, 0.0), F.p(a1, 0.02, 0.0), F.p(a1, 0.02, -0.6)], "concrete", (0, 0, 1))
    g.fbox(F, a0, a1, 4.1, 4.5, 0.0, 0.14, "white", skip=("back",))
    for k in range(n):
        b0 = a0 + pw + bay * k
        b1 = b0 + bay - pw
        for j in range(3):
            am = b0 + (b1 - b0) * (j + 1) / 3
            g.fbox(F, am - 0.04, am + 0.04, 0.0, 4.1, -0.6, -0.53, "metal_light", skip=("back", "bottom", "top"))
        curtain(g, F, b0, b1, 4.5, 7.7, 0.0, 3, 1, seed + k)
        if sea and k % 2 == 0:
            awning(g, F, b0 + 0.2, b1 - 0.2, 3.6, 1.9)
    for k in range(n + 1):
        pa = a0 + bay * k
        pier(g, F, pa, pa + pw, 0.0, 7.7, 0.0, 0.3)
    # attic band: dark cladding with small square windows
    holes = []
    for k in range(n):
        b0 = a0 + pw + bay * k
        for j in range(3):
            am = b0 + (bay - pw) * (j + 0.5) / 3
            holes.append((am - 0.42, am + 0.42, 8.55, 9.4))
    KM.wall_holes(g, shifted(F, 0.32), a0, a1, 7.7, 10.6, holes, "wood_dark", shade=0.95)
    for i, (h0, h1, z0, z1) in enumerate(holes):
        KM.reveal(g, shifted(F, 0.32), h0, h1, z0, z1, 0.15, "white")
        KM.glass(g, shifted(F, 0.32), h0, h1, z0, z1, -0.15, ("glass", "glassLit", "glass", "sky")[i % 4])
    g.fbox(F, a0, a1, 7.7, 7.85, 0.0, 0.42, "white", skip=("back",))
    g.fbox(F, a0 - 0.1, a1 + 0.1, 10.6, H_WING, -0.2, 0.46, "metal_light", skip=("back",))
    KM.railing(g, shifted(F, -0.4), a0 + 0.3, a1 - 0.3, H_WING, 0.0, 0.04, "metal_light", h=1.0, step=0.5)


def annex_front(g, F, a0, a1, sea):
    """Cream annex: shopfront storey, two storeys of ribbon windows, flat roof with a parapet."""
    KM.wall_holes(g, F, a0, a1, 0.0, H_ANNEX - 0.6, [(a0 + 0.6, a1 - 0.6, 0.3, 3.9), (a0 + 0.6, a1 - 0.6, 4.9, 6.7),
                                                      (a0 + 0.6, a1 - 0.6, 8.0, 9.8)], "cream")
    for (z0, z1, sw) in ((0.3, 3.9, "shopGlass"), (4.9, 6.7, "glass"), (8.0, 9.8, "glass")):
        KM.reveal(g, F, a0 + 0.6, a1 - 0.6, z0, z1, 0.2, "white")
        KM.glass(g, F, a0 + 0.6, a1 - 0.6, z0, z1, -0.2, sw)
        k = 5
        for i in range(1, k):
            am = a0 + 0.6 + (a1 - a0 - 1.2) * i / k
            quad(g, F, am - 0.04, am + 0.04, z0, z1, -0.17, "white")
    g.fbox(F, a0, a1, 4.2, 4.55, 0.0, 0.2, "white", skip=("back",))
    g.fbox(F, a0 - 0.05, a1 + 0.05, H_ANNEX - 0.6, H_ANNEX, 0.0, 0.25, "white", skip=("back",))
    if sea:
        awning(g, F, a0 + 0.7, a1 - 0.7, 3.7, 1.8, "red")


def end_wall(g, F, a0, a1, h, glass_band=None):
    if glass_band:
        g0, g1 = glass_band
        KM.wall_holes(g, F, a0, a1, 0.0, h, [(g0, g1, 0.0, h - 1.2)], "white")
        curtain(g, F, g0, g1, 0.0, h - 1.2, -0.1, 2, 3, 91)
    else:
        g.face([F.p(a0, 0.0), F.p(a1, 0.0), F.p(a1, h), F.p(a0, h)], "white", tuple(F.n))


def roof(g, a0, a1, h, z0, sw="concrete"):
    g.face([P(a0, D0, z0 + h - 0.02), P(a0, D1, z0 + h - 0.02), P(a1, D1, z0 + h - 0.02), P(a1, D0, z0 + h - 0.02)],
           sw, (0, 0, 1), shade=0.95)


# ---------------------------------------------------------------- props, people
SKIN = ("skin_dark", "wood_light", "bread", "cat")
TOPS = ("red", "mustard", "green_dark", "white", "fabric_purple", "teal_dark", "coral", "sky", "oxblood", "fabric_blue")
LEGS = ("fabric_blue", "black", "khaki", "wood_dark", "fabric_blue")


def person(g, x, y, z, yaw, seed, pose="stand", carry=None):
    r = random.Random(seed)
    top, leg, skin = r.choice(TOPS), r.choice(LEGS), r.choice(SKIN)
    hair = r.choice(("black", "wood_dark", "wood_mid", "black"))
    h = r.uniform(0.92, 1.05)
    fw = Vector((math.cos(yaw), math.sin(yaw), 0))
    rt = Vector((math.sin(yaw), -math.cos(yaw), 0))
    Q = lambda f, s, zz: (x + fw.x * f + rt.x * s, y + fw.y * f + rt.y * s, z + zz * h)
    hip = 0.82
    if pose == "sit":
        hip = 0.48
        for s in (-0.1, 0.1):
            g.beam(Q(0.0, s, hip), Q(0.42, s, hip), 0.13, 0.14, leg)
            g.beam(Q(0.42, s, hip), Q(0.45, s, 0.05), 0.11, 0.12, leg)
            g.beam(Q(0.42, s, 0.0), Q(0.58, s, 0.0), 0.1, 0.1, "black")
    else:
        stride = 0.18 if pose == "walk" else 0.0
        for s, k in ((-0.1, 1), (0.1, -1)):
            g.beam(Q(stride * k, s, 0.04), Q(0.0, s, hip), 0.13, 0.14, leg)
            g.beam(Q(stride * k - 0.02, s, 0.0), Q(stride * k + 0.18, s, 0.0), 0.1, 0.1, "black")
    g.beam(Q(0, 0, hip - 0.04), Q(0, 0, hip + 0.6), 0.36, 0.22, top)
    g.beam(Q(0, 0, hip + 0.56), Q(0, 0, hip + 0.64), 0.42, 0.24, top)
    for s, k in ((-0.23, 1), (0.23, -1)):
        sw = 0.12 if pose == "walk" else 0.04
        g.beam(Q(0, s, hip + 0.6), Q(sw * k, s * 1.08, hip + 0.1), 0.09, 0.09, top)
        g.beam(Q(sw * k, s * 1.08, hip + 0.1), Q(sw * k + 0.02, s * 1.08, hip + 0.0), 0.07, 0.07, skin)
    g.beam(Q(0, 0, hip + 0.64), Q(0, 0, hip + 0.72), 0.09, 0.09, skin)
    g.sphere(Q(0.0, 0, hip + 0.84), 0.115, 7, 4, skin)
    g.sphere(Q(-0.03, 0, hip + 0.88), 0.122, 7, 3, hair, sz=0.85)
    if carry == "bag":
        g.beam(Q(-0.18, 0, hip + 0.18), Q(-0.18, 0, hip + 0.55), 0.3, 0.14, r.choice(("black", "red", "teal_dark", "mustard")))
    g.ground_shadow(x, y, 0.32, 0.32, z, 0.8)


def place(g, sub, x, y, z, yaw, s=1.0):
    c, si = math.cos(yaw), math.sin(yaw)
    g.merge(sub, lambda v: Vector((x + (v.x * c - v.y * si) * s, y + (v.x * si + v.y * c) * s, z + v.z * s)))


def flagpole(g, x, y, z, h, yaw, key, fw=2.4, r=0.07):
    g.cyl(x, y, z, z + h, r, 8, "metal_light", r1=r * 0.65)
    g.sphere((x, y, z + h + 0.06), r * 1.3, 6, 3, "metal_light")
    u = Vector((math.cos(yaw), math.sin(yaw), 0))
    fh = fw / 1.5
    zt = z + h - 0.1
    p0 = Vector((x, y, zt - fh))
    mid = p0 + u * fw * 0.5 + Vector((u.y, -u.x, 0)) * fw * 0.07
    end = p0 + u * fw
    up = Vector((0, 0, fh))
    xr, yr, wr, hr = RECT[key]
    lmq(g, [tuple(p0), tuple(mid), tuple(mid + up), tuple(p0 + up)], (xr, yr, wr / 2, hr), two_sided=True, mirror=True)
    lmq(g, [tuple(mid), tuple(end), tuple(end + up), tuple(mid + up)], (xr + wr / 2, yr, wr / 2, hr), two_sided=True,
        mirror=True)


def granite_tub(g, x, y, z, seed):
    """Round pink granite planter with a shrub (refs/bau/02)."""
    g.cyl(x, y, z, z + 0.32, 0.62, 10, "coral", r1=0.7)
    g.cyl(x, y, z + 0.32, z + 0.62, 0.7, 10, "coral", r1=0.6)
    g.sphere((x, y, z + 0.85), 0.5, 7, 4, "plant", sz=0.7)


def booth(g, col, x, y, z, yaw):
    """Guard booth: white box with blue bands, windows all round, flat roof, BAU plate on top (refs/bau/01, 02)."""
    u = (math.cos(yaw), math.sin(yaw))
    obox(g, (x, y), u, 0.85, 0.85, z, z + 0.9, "white")
    obox(g, (x, y), u, 0.86, 0.86, z + 0.9, z + 1.0, "blue")
    obox(g, (x, y), u, 0.8, 0.8, z + 1.0, z + 2.15, "glassLit", top=False)
    for k in (-1, 1):
        for axis in (0, 1):
            uu = Vector(u) if axis == 0 else Vector((-u[1], u[0]))
            c = Vector((x, y)) + uu * 0.8 * k
            vv = Vector((-uu.y, uu.x))
            g.beam((c.x - vv.x * 0.8, c.y - vv.y * 0.8, z + 1.0), (c.x - vv.x * 0.8, c.y - vv.y * 0.8, z + 2.15), 0.08, 0.08, "white")
    obox(g, (x, y), u, 0.86, 0.86, z + 2.15, z + 2.3, "blue")
    obox(g, (x, y), u, 1.05, 1.05, z + 2.3, z + 2.45, "white")
    # plate on the roof, both faces
    U2 = Vector((u[0], u[1], 0))
    base = Vector((x, y, z + 2.45))
    pts = [tuple(base - U2 * 0.95), tuple(base + U2 * 0.95), tuple(base + U2 * 0.95 + Vector((0, 0, 0.68))),
           tuple(base - U2 * 0.95 + Vector((0, 0, 0.68)))]
    lmq(g, pts, RECT["plate"], two_sided=True)
    col.box((x, y), u, 0.86, 0.86, z - 0.5, z + 2.4)


def cafe_set(g, x, y, z, seed):
    r = random.Random(seed)
    g.cyl(x, y, z, z + 0.72, 0.04, 5, "metal")
    g.cyl(x, y, z + 0.72, z + 0.76, 0.38, 8, "white")
    for k in range(2):
        ang = r.uniform(0, math.pi) + k * math.pi
        cx, cy = x + math.cos(ang) * 0.6, y + math.sin(ang) * 0.6
        g.box(cx - 0.2, cx + 0.2, cy - 0.2, cy + 0.2, z + 0.42, z + 0.47, "wood_mid")
        g.beam((cx, cy, z), (cx, cy, z + 0.42), 0.05, 0.05, "metal")


# Exposed walls of kept kit buildings, measured by ray casts against context.blend with the cleared placements hidden:
# (a, d) plan ends in this file's frame (outward side on the right of p0 -> p1, i.e. toward the viewer), roof line,
# window rows (sill heights), column fractions, ground-floor awning swatch or None.
SKINS = (
    ((71.92, 10.7), (72.13, 19.8), 13.3, (1.0, 4.7, 7.8, 10.9), (0.3, 0.7), None),             # 431, west side
    ((69.68, 22.4), (68.99, 35.8), 16.5, (1.0, 4.7, 7.8, 10.9, 14.0), (0.3, 0.55, 0.8), None),  # 2857, west side
    ((-4.72, 20.4), (-4.72, 10.6), 13.3, (1.0, 4.7, 7.8, 10.9), (0.3, 0.7), None),             # 442, east side
    ((-6.16, 36.19), (-7.21, 22.5), 8.4, (1.0, 4.6), (0.25, 0.5, 0.75), None),                 # 2868, east side
    ((-12.2, 36.93), (-6.25, 36.53), 8.4, (1.0, 4.6), (0.25, 0.5, 0.75), "red"),               # 2868, sea back
    ((69.1, 36.2), (74.9, 36.56), 16.5, (1.0, 4.7, 7.8, 10.9, 14.0), (0.3, 0.7), None),        # 2857, sea back
)


def wall_skin(g, p0, p1, z0, ztop, rows, cols, awn):
    """Windows (white frame, glass, sill) laid 5 cm proud of a blank wall, plus a cornice line at the roof."""
    p0, p1 = Vector(p0), Vector(p1)
    u = (p1 - p0).normalized()
    F = Fr((p0.x, p0.y, z0), (u.x, u.y, 0))
    L = (p1 - p0).length
    o = 0.0      # the plan ends already sit 5 cm proud of the measured wall
    for k, zb in enumerate(rows):
        h = 1.55 if zb > 2 else 1.9
        for j, f in enumerate(cols):
            am = L * f
            quad(g, F, am - 0.6, am + 0.6, zb - 0.1, zb + h + 0.1, o, "white", 0.98)
            quad(g, F, am - 0.48, am + 0.48, zb, zb + h, o + 0.01, ("glass", "glassLit", "glass", "glassLit2")[(k + j) % 4])
            quad(g, F, am - 0.03, am + 0.03, zb, zb + h, o + 0.02, "white")
            g.fbox(F, am - 0.66, am + 0.66, zb - 0.18, zb - 0.08, o, o + 0.12, "white", skip=("back",))
    g.fbox(F, 0.0, L, ztop - 0.35, ztop - 0.15, o, o + 0.14, "white", skip=("back",))
    if awn:
        awning(g, shifted(F, o), 0.4, L - 0.4, 3.4, 1.6, awn)


def build():
    vis, colc, far = lm_lib.new_scene()
    load_ground()
    z0 = max(ground(*P2(a, d)) for a in (A_W, A_M1, A_E) for d in (D0, D1)) + 0.02
    print("floor datum", round(z0, 3))
    g = G(glob=True, ao=True)
    col = lm_lib.Col()
    sea_F = lambda a0: Fr(P(a0, D1, z0), (U.x, U.y, 0))
    road_F = lambda a1: Fr(P(a1, D0, z0), (-U.x, -U.y, 0))
    # ---------------- buildings
    piers_sea = main_front(g, sea_F(A_M0), 0.0, A_M1 - A_M0, True)
    main_front(g, road_F(A_M1), 0.0, A_M1 - A_M0, False)
    wing_front(g, sea_F(A_M1), 0.0, A_E - A_M1, True, 300)
    wing_front(g, road_F(A_E), 0.0, A_E - A_M1, False, 400)
    annex_front(g, sea_F(A_W), 0.0, A_M0 - A_W, True)
    annex_front(g, road_F(A_M0), 0.0, A_M0 - A_W, False)
    # ends: west (outward -U), east (outward +U); the main block's exposed sides above its neighbours
    end_wall(g, Fr(P(A_W, D0, z0), (N.x, N.y, 0)), 0.0, D1 - D0, H_ANNEX, (4.0, 10.0))
    end_wall(g, Fr(P(A_E, D1, z0), (-N.x, -N.y, 0)), 0.0, D1 - D0, H_WING, (4.0, 10.0))
    Fw = Fr(P(A_M0, D0, z0 + H_ANNEX), (N.x, N.y, 0))
    g.face([Fw.p(0, 0), Fw.p(D1 - D0, 0), Fw.p(D1 - D0, H_MAIN - H_ANNEX), Fw.p(0, H_MAIN - H_ANNEX)], "cream", tuple(Fw.n))
    bau_lettering(g, Fw, (D1 - D0) / 2, (H_MAIN - 0.25 - H_ANNEX) / 2 + 0.1, 0.0, 0.85, False, lines=False)
    Fe = Fr(P(A_M1, D1, z0 + H_WING), (-N.x, -N.y, 0))
    g.face([Fe.p(0, 0), Fe.p(D1 - D0, 0), Fe.p(D1 - D0, H_MAIN - H_WING), Fe.p(0, H_MAIN - H_WING)], "cream", tuple(Fe.n))
    bau_lettering(g, Fe, (D1 - D0) / 2, (H_MAIN - 0.25 - H_WING) / 2 + 0.1, 0.0, 0.95, False, lines=False)
    # window skins on the kept neighbours' walls that the clearance leaves exposed (planes measured in context.blend)
    for p0, p1, ztop, rows, cols, awn in SKINS:
        wall_skin(g, P2(*p0), P2(*p1), z0, ztop, rows, cols, awn)
    roof(g, A_W, A_M0, H_ANNEX, z0)
    roof(g, A_M0, A_M1, H_MAIN, z0)
    roof(g, A_M1, A_E, H_WING, z0)
    # rooftop plant on the main block and the wing
    for a, d, hx, hy, hh in ((10.0, 18.0, 1.6, 1.0, 1.4), (24.0, 21.0, 2.2, 1.2, 1.1), (45.0, 18.0, 1.5, 1.0, 1.0),
                             (60.0, 21.0, 1.2, 1.2, 1.2)):
        zt = z0 + (H_MAIN if a < A_M1 else H_WING)
        obox(g, P2(a, d), U, hx, hy, zt, zt + hh, "metal_light", 0.9)
    # ---------------- lettering
    Fs = sea_F(A_M0)
    am = (A_M1 - A_M0) / 2
    bau_lettering(g, Fs, am, (11.4 + H_MAIN - 0.25) / 2, 0.42, 1.0, True)
    Fr_ = road_F(A_M1)
    bau_lettering(g, Fr_, am, (11.4 + H_MAIN - 0.25) / 2, 0.42, 0.85, False)
    # road-side entrance canopy with the plate (refs/bau/08 shows the group's street signage)
    c0, c1 = am - 4.2, am + 4.2
    g.fbox(Fr_, c0, c1, 3.6, 4.15, 0.0, 2.2, "white", skip=("back",))
    fquad(g, Fr_, am - 1.3, am + 1.3, 3.635, 4.115, 2.205, "plate")
    for px in (c0 + 0.3, c1 - 0.3):
        g.cyl(*Fr_.p(px, 0, 2.0)[:2], z0, z0 + 3.6, 0.09, 8, "metal_light")
    # ---------------- building collision
    for a0, a1, h in ((A_W, A_M0, H_ANNEX), (A_M0, A_M1, H_MAIN), (A_M1, A_E, H_WING)):
        col.prism([P2(a0, D0), P2(a1, D0), P2(a1, D1), P2(a0, D1)], z0 - 1.0, z0 + h)
    for pa in piers_sea:
        q = sea_F(A_M0)
        col.box(q.p(pa + 0.65, 0, 0.19)[:2], (U.x, U.y), 0.65, 0.19, z0 - 1.0, z0 + 4.4)
    # ---------------- sea garden
    q = G(ao=True)
    # terrace paving along the façades, lawn strip, front path to the main entrance
    def pave(a0, a1, d0, d1, sw, zoff, shade=1.0, nx=1):
        for i in range(nx):
            aa0 = a0 + (a1 - a0) * i / nx
            aa1 = a0 + (a1 - a0) * (i + 1) / nx
            q.face([(*P2(aa0, d0), z0 + zoff), (*P2(aa1, d0), z0 + zoff), (*P2(aa1, d1), z0 + zoff),
                    (*P2(aa0, d1), z0 + zoff)], sw, (0, 0, 1), shade=shade * (0.96 + 0.08 * (i % 2)))
    pave(A_W - 1.0, A_E + 1.0, D1, 31.0, "stone_light", 0.02, 1.0, 8)
    lawns = ((A_W, 15.5), (22.5, 44.0), (47.0, A_E))
    for a0, a1 in lawns:
        pave(a0, a1, 31.5, 34.6, "plant", 0.05, 1.0, 4)
        for d0, d1 in ((31.5, 31.85), (34.25, 34.6)):
            c = P2((a0 + a1) / 2, (d0 + d1) / 2)
            obox(q, c, U, (a1 - a0) / 2, (d1 - d0) / 2, z0, z0 + 0.45, "plant_dark", 0.9)
    pave(15.5, 22.5, 31.0, 35.2, "stone_light", 0.02, 1.04)
    for a0, a1 in ((23.5, 43.5), (47.5, A_E - 0.5)):
        c = P2((a0 + a1) / 2, 31.45)
        obox(q, c, U, (a1 - a0) / 2, 0.3, z0, z0 + 0.65, "rust", 0.92)
        obox(q, c, U, (a1 - a0) / 2 - 0.05, 0.22, z0 + 0.65, z0 + 0.9, "plant_dark", 1.0)
        col.box(c, (U.x, U.y), (a1 - a0) / 2, 0.3, z0 - 0.5, z0 + 0.65)
    pave(44.0, 47.0, 31.0, 35.2, "stone_light", 0.02, 1.04)
    # flag row in front of the main block (refs/bau/01): Turkish, BAU, EU, Turkish
    for i, key in enumerate(("flag_tr", "flag_bau", "flag_eu", "flag_tr")):
        x, y = P2(1.0 + i * 2.5, 33.0)
        flagpole(q, x, y, z0 + 0.05, 9.5, math.atan2(U.y, U.x) + 0.35, key, 1.9)
        obox(q, (x, y), U, 0.25, 0.25, z0, z0 + 0.3, "concrete")
        col.box((x, y), (U.x, U.y), 0.25, 0.25, z0 - 0.5, z0 + 0.3)
    # guard booth by the path
    bx, by = P2(23.8, 33.4)
    booth(q, col, bx, by, z0 + 0.03, math.atan2(U.y, U.x))
    # café parasols and tables on the terrace
    para = KM3.p_parasol("awn_white")
    for i, a in enumerate((34.0, 39.5, 50.5, 56.0, 61.5, 9.0)):
        x, y = P2(a, 29.0)
        place(q, para, x, y, z0 + 0.02, 0.2 * i, 1.15)
        cafe_set(q, x + 0.6, y + 0.2, z0 + 0.02, i)
    # granite tubs with benches between them along the promenade edge (refs/bau/02)
    bench = KM2.p_bench()
    for i, a in enumerate((-1.0, 6.0, 13.0, 26.0, 33.0, 40.0, 50.0, 57.0, 64.0)):
        x, y = P2(a, 35.7)
        granite_tub(q, x, y, z0 + 0.02, i)
        col.box((x, y), (U.x, U.y), 0.7, 0.7, z0 - 0.5, z0 + 0.62)
        if i not in (2, 6, 8):
            bx2, by2 = P2(a + 3.5, 35.7)
            place(q, bench, bx2, by2, z0 + 0.02, math.atan2(N.y, N.x) + math.pi / 2)
            col.box((bx2, by2), (U.x, U.y), 0.95, 0.3, z0 - 0.5, z0 + 0.45)
    # plane trees (çınar) in the lawns, a tall double lamp, the big flag on the quay
    for i, (a, d) in enumerate(((35.5, 33.0), (55.0, 33.2), (1.5, 33.0))):
        t = G()
        KM.tree(t, 3 + i * 5, H=(16.5, 10.0, 9.0)[i], R=(6.0, 3.8, 3.4)[i], n=6, trunk=(4.2, 3.3, 3.3)[i],
                tr=(0.55, 0.4, 0.4)[i], cards=26, plane=True)
        x, y = P2(a, d)
        place(q, t, x, y, z0 + 0.04, 0.9 * i)
        col.box((x, y), (U.x, U.y), 0.4, 0.4, z0 - 0.5, z0 + 3.0)
    x, y = P2(45.5, 35.2)
    q.cyl(x, y, z0, z0 + 9.0, 0.11, 8, "metal", r1=0.07)
    for s in (-1, 1):
        e = Vector((x, y, z0 + 8.9)) + Vector((U.x, U.y, 0)) * 0.9 * s
        q.beam((x, y, z0 + 8.7), tuple(e), 0.06, 0.06, "metal")
        KM.lantern(q, tuple(e - Vector((0, 0, 0.35))), 1.3)
    fx, fy = P2(60.0, 37.3)
    fz = ground(fx, fy)
    q.cyl(fx, fy, fz, fz + 0.5, 0.75, 10, "stone_light")
    flagpole(q, fx, fy, fz + 0.5, 25.0, math.atan2(U.y, U.x) - 0.3, "flag_tr", 7.2, r=0.2)
    col.box((fx, fy), (U.x, U.y), 0.75, 0.75, fz - 0.5, fz + 0.5)
    # students: café terrace, path, lawn, by the booth and the flags
    people = ((33.4, 28.6, 0.4, "sit", None), (35.2, 29.4, 3.5, "sit", "bag"), (50.0, 29.6, 2.0, "sit", None),
              (51.4, 28.7, -1.0, "sit", None), (8.5, 29.4, 1.2, "sit", "bag"), (19.0, 33.0, 1.5, "walk", "bag"),
              (20.2, 31.8, -1.7, "walk", None), (18.2, 29.0, 0.2, "stand", "bag"), (18.9, 28.8, 3.3, "stand", None),
              (24.9, 32.6, 2.8, "stand", None), (45.5, 33.5, 1.6, "walk", "bag"), (28.0, 35.6, 0.0, "stand", None),
              (12.0, 31.0, 0.5, "walk", "bag"), (60.5, 29.5, 2.2, "stand", None), (61.2, 30.1, -0.9, "stand", "bag"))
    for k, (a, d, yaw, pose, carry) in enumerate(people):
        x, y = P2(a, d)
        person(q, x, y, z0 + 0.03, math.atan2(U.y, U.x) + yaw, 500 + k, pose, carry)
    # ---------------- road side: forecourt paving, bollards, planters, people at the door
    r = G(ao=True)
    for a0, a1 in ((A_W - 1.0, A_E + 1.0),):
        for i in range(8):
            aa0 = a0 + (a1 - a0) * i / 8
            aa1 = a0 + (a1 - a0) * (i + 1) / 8
            r.face([(*P2(aa0, 10.6), z0 + 0.0), (*P2(aa1, 10.6), z0 + 0.0), (*P2(aa1, D0), z0 + 0.0), (*P2(aa0, D0), z0 + 0.0)],
                   "concrete", (0, 0, 1), shade=0.97 + 0.05 * (i % 2))
    boll = KM.p_bollard()
    for a in list(range(-2, 9, 3)) + list(range(28, 68, 3)):
        x, y = P2(a + 0.5, 11.0)
        place(r, boll, x, y, z0, 0.0)
        col.box((x, y), (U.x, U.y), 0.12, 0.12, z0 - 0.5, z0 + 0.9)
    for k, (a, d, yaw, pose, carry) in enumerate(((16.5, 11.6, 1.6, "walk", "bag"), (19.5, 12.0, -1.5, "stand", None),
                                                  (20.1, 11.7, 1.4, "stand", "bag"), (40.0, 11.4, 0.0, "walk", None))):
        x, y = P2(a, d)
        person(r, x, y, z0, math.atan2(U.y, U.x) + yaw, 700 + k, pose, carry)
    # ---------------- meshes
    parts = (("lmx_bau", g), ("lmx_bau_garden", q), ("lmx_bau_front", r))
    tris = 0
    for name, gx in parts:
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(gx, name))
        tris += gx.tris()
        print("mesh", name, gx.tris())
    lm_lib.add_mesh(colc, "COL_landmarks_bau", col.mesh("COL_landmarks_bau"))
    print("LM_VIS triangles", lm_lib.stats(vis))
    # ---------------- patch
    clear = [P2(-5.5, 10.6), P2(70.6, 10.6), P2(70.6, 35.5), P2(-5.5, 35.5)]
    patch = {
        "bld_clear": [[list(p) for p in clear]],
        "spots": {"bau": list(P2((A_M0 + A_M1) / 2, (D0 + D1) / 2))},
    }
    lm_lib.save(GROUP, patch)
    print("SAVED", GROUP, "tris", tris)


build()
