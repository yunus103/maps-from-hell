# Kabataş İskelesi as the Kabataş Transfer Merkezi (2025) pier terminal, its pier square, the pontoon and a docked
# Şehir Hatları vapur. Background Blender only:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/kabatas/build_kabatas.py
# Writes kabatas.blend (LM_VIS, LM_COL) + patch.json through lm_lib.save(). Atlas slot 12 (make_atlas_kabatas.py).
#
# Layout frame (F): origin on the quay at the old pier root, a along the coast (towards Beşiktaş), o seaward along
# the old pier axis, z up. The terminal stands on a platform in the water like the old head, with the crowd /
# cutscene strip (a -4..4, o 5..28) left open as the central passage through the building:
#   west wing  a -26.5..-5  green roof hill rising seawards, big stair, white fin parapets, glazed waiting hall
#   passage    a -5..5      open sky, Turkish-flag bunting, café umbrellas at the mouth
#   east wing  a 5..26.5    glazed ground floor under a fluted white volume cantilevered landwards with the blue
#                           KABATAŞ / TRANSFER MERKEZİ letters, İBB and Şehir Hatları logos (ref 02), green roof
#   pontoon    o 34..38.4   floating dock, tyres, bollards; the vapur moored beyond it
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "..", "tools", "map")))
import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from lm_lib import G  # noqa: E402

GROUP, SLOT = "kabatas", 12
RECT = {"ibb": (4, 4, 248, 248), "anchor": (260, 4, 120, 120), "cikis": (388, 4, 120, 60),
        "name": (260, 132, 248, 56), "sehir_blue": (4, 260, 504, 194), "sehir_col": (4, 458, 134, 50)}
O = (-404.0, -420.0)
_t = Vector((32.0, -26.0)).normalized()
TDIR = (-_t.y, _t.x, 0.0)                 # along the coast, Fındıklı -> Beşiktaş
F = kit_lib.Fr((O[0], O[1], 0.0), TDIR)   # F.n = seaward (the old pier axis)
DZ = 0.17                                 # deck top (anchors stand at 0.15)
WZ = -1.2                                 # water
FONT_BLACK = "C:/Windows/Fonts/ariblk.ttf"
FONT_BOLD = "C:/Windows/Fonts/arialbd.ttf"
TINT_BLUE = (0.62, 0.6, 1.0)              # kit "blue" -> the facade's royal blue


def P(a, o, z):
    return F.p(a, z, o)


def D(a, o, z=0.0):
    return tuple(F.u * a + F.n * o + Vector((0.0, 0.0, z)))


def XY(a, o):
    p = P(a, o, 0.0)
    return (p[0], p[1])


def box(g, a0, a1, o0, o1, z0, z1, sw, shade=1.0, skip=("bottom",), zr=None):
    g.fbox(F, a0, a1, z0, z1, o0, o1, sw, skip, shade, zr)


def quad(g, pts, sw, nrm, shade=1.0, zr=None):
    """pts in frame coords (a, o, z)."""
    g.face([P(*p) for p in pts], sw, D(*nrm), zr, shade)


def face2(g, pts, sw, nrm, back_shade=0.85):
    """Thin two-sided sheet (flags, pennants) in world coords. The back copy sits 3 mm behind: an exact reversed copy
    would be welded onto the front by to_mesh's remove_doubles."""
    n = Vector(nrm).normalized()
    g.face([tuple(p) for p in pts], sw, tuple(n))
    g.face([tuple(Vector(p) - n * 0.003) for p in pts[::-1]], sw, tuple(-n), None, back_shade)


COL = lm_lib.Col()


def colbox(a0, a1, o0, o1, z0, z1):
    COL.box(XY((a0 + a1) / 2, (o0 + o1) / 2), TDIR, (a1 - a0) / 2, (o1 - o0) / 2, z0, z1)


def colhull(pts):
    COL.hull([P(*p) for p in pts])


# ---------------------------------------------------------------- small props (frame coords)
def person(g, a, o, z, face_a=0.0, face_o=-1.0, shirt="red", sitting=False):
    f = Vector(D(face_a, face_o)).normalized()
    s = Vector((f.y, -f.x, 0.0))
    c = Vector(P(a, o, z))

    def at(x, y, h):
        return tuple(c + s * x + f * y + Vector((0, 0, h)))

    if sitting:
        hip = 0.45
        for k in (-0.11, 0.11):
            g.beam(at(k, 0.0, hip), at(k, 0.42, hip), 0.13, 0.13, "metal")
            g.beam(at(k, 0.42, hip), at(k, 0.46, 0.02), 0.12, 0.12, "metal")
    else:
        hip = 0.88
        for k in (-0.1, 0.1):
            g.beam(at(k, 0.0, 0.0), at(k, 0.0, hip), 0.14, 0.14, "metal" if k < 0 else "black")
    g.beam(at(0, 0, hip), at(0, 0, hip + 0.62), 0.42, 0.24, shirt)
    g.sphere(at(0, 0.0, hip + 0.8), 0.12, 6, 4, "skin_dark" if shirt in ("white", "yellow") else "bread", smooth_=False)


def lamp_square(g, a, o, z, h=7.0):
    """Kabataş square lamp: dark square mast with a crown of four spot heads (refs 01, 03)."""
    box(g, a - 0.13, a + 0.13, o - 0.13, o + 0.13, z, z + h, "metal", 0.9)
    box(g, a - 0.45, a + 0.45, o - 0.06, o + 0.06, z + h - 0.12, z + h, "metal", 0.9, skip=())
    box(g, a - 0.06, a + 0.06, o - 0.45, o + 0.45, z + h - 0.12, z + h, "metal", 0.9, skip=())
    for da, do in ((-0.42, 0), (0.42, 0), (0, -0.42), (0, 0.42)):
        box(g, a + da - 0.1, a + da + 0.1, o + do - 0.1, o + do + 0.1, z + h - 0.34, z + h - 0.12, "black", 1.0,
            skip=())
        quad(g, [(a + da - 0.07, o + do - 0.07, z + h - 0.345), (a + da + 0.07, o + do - 0.07, z + h - 0.345),
                 (a + da + 0.07, o + do + 0.07, z + h - 0.345), (a + da - 0.07, o + do + 0.07, z + h - 0.345)],
             "lamp", (0, 0, -1))
    colbox(a - 0.15, a + 0.15, o - 0.15, o + 0.15, z - 1.0, z + 4.0)


def bollard(g, a, o, z, col=True):
    p = P(a, o, z)
    g.cyl(p[0], p[1], z, z + 0.75, 0.13, 8, "metal")
    g.sphere((p[0], p[1], z + 0.75), 0.13, 8, 3, "metal", sz=0.6)
    g.cyl(p[0], p[1], z + 0.55, z + 0.62, 0.135, 8, "yellow", caps=False)
    if col:
        colbox(a - 0.15, a + 0.15, o - 0.15, o + 0.15, z - 1.0, z + 0.9)


def mooring_bitt(g, a, o, z):
    p = P(a, o, z)
    g.cyl(p[0], p[1], z, z + 0.42, 0.2, 8, "black")
    g.cyl(p[0], p[1], z + 0.42, z + 0.5, 0.27, 8, "black")


def umbrella(g, a, o, z, sw="yellow"):
    p = P(a, o, z)
    g.cyl(p[0], p[1], z, z + 2.3, 0.04, 5, "metal_light")
    g.cyl(p[0], p[1], z + 2.05, z + 2.55, 1.45, 8, sw, r1=0.05, caps=False, smooth_=False)
    g.face([(p[0] + 1.45 * math.cos(k * math.pi / 4), p[1] + 1.45 * math.sin(k * math.pi / 4), z + 2.05)
            for k in range(8)][::-1], sw, (0, 0, -1), None, 0.75)
    g.cyl(p[0], p[1], z + 0.72, z + 0.76, 0.42, 8, "white")
    g.cyl(p[0], p[1], z, z + 0.72, 0.05, 4, "metal")
    for k in range(3):
        ang = k * 2.1 + 0.4
        q = (p[0] + 0.75 * math.cos(ang), p[1] + 0.75 * math.sin(ang))
        g.cyl(q[0], q[1], z, z + 0.45, 0.2, 6, "wood_mid")
    g.ground_shadow(p[0], p[1], 1.3, 1.3, z + 0.005, 0.6)


def simit_cart(g, a, o, z, along=(1.0, 0.0)):
    """Red simit cart with its glass case and striped canopy (ref 01)."""
    u = Vector(D(*along)).normalized()
    n = Vector((u.y, -u.x, 0.0))
    c = Vector(P(a, o, z))

    def at(x, y, h):
        return tuple(c + u * x + n * y + Vector((0, 0, h)))

    def bx(x0, x1, y0, y1, z0, z1, sw, shade=1.0):
        fr = kit_lib.Fr(at(0, 0, 0), tuple(u))
        g.fbox(fr, x0, x1, z0, z1, y0, y1, sw, ("bottom",), shade)

    bx(-0.7, 0.7, -0.4, 0.4, 0.5, 1.05, "red")
    bx(-0.66, 0.66, -0.36, 0.36, 1.05, 1.55, "glass", 1.1)
    bx(-0.7, 0.7, -0.4, 0.4, 1.55, 1.62, "red")
    for x in (-0.66, 0.66):
        for y in (-0.36, 0.36):
            g.beam(at(x, y, 1.62), at(x, y, 2.05), 0.04, 0.04, "metal_light")
    for k in range(6):
        x0 = -0.85 + k * 0.283
        sw = "red" if k % 2 == 0 else "white"
        g.face([at(x0, -0.55, 2.05), at(x0 + 0.283, -0.55, 2.05), at(x0 + 0.283, 0.0, 2.25), at(x0, 0.0, 2.25)], sw,
               (0, 0, 1))
        g.face([at(x0, 0.55, 2.05), at(x0 + 0.283, 0.55, 2.05), at(x0 + 0.283, 0.0, 2.25), at(x0, 0.0, 2.25)], sw,
               (0, 0, 1))
    for k in range(5):
        g.torus(at(-0.45 + k * 0.22, 0.0, 1.12), 0.08, 0.03, 6, 3, "simit")
    for y in (-0.42, 0.42):
        g.wheel(at(0.2, y, 0.32), 0.3, 0.04, 10, "metal", axis="y")
    g.beam(at(-0.7, 0, 0.55), at(-1.2, 0, 0.75), 0.05, 0.05, "metal")
    g.ground_shadow(c.x, c.y, 0.9, 0.9, z + 0.005, 0.7)


def flagpole(g, a, o, z, h=11.0, flag_dir=(1.0, 0.0)):
    """Turkish flag on a white pole (flag: red field, white crescent and star as two faces)."""
    p = P(a, o, z)
    g.cyl(p[0], p[1], z, z + h, 0.08, 6, "metal_light")
    g.sphere((p[0], p[1], z + h + 0.08), 0.1, 6, 3, "yellow")
    u = Vector(D(*flag_dir)).normalized()
    top = Vector((p[0], p[1], z + h - 0.15))
    w, hh = 2.4, 1.6
    wave = (0.0, 0.0, 0.0, 0.0, 0.16)   # flat under the crescent and star, the fly end lifts
    n = Vector((u.y, -u.x, 0.0))
    for k in range(4):
        x0, x1 = k * w / 4, (k + 1) * w / 4
        pts = [top + u * x0 + n * wave[k] - Vector((0, 0, hh)), top + u * x1 + n * wave[k + 1] - Vector((0, 0, hh)),
               top + u * x1 + n * wave[k + 1], top + u * x0 + n * wave[k]]
        face2(g, pts, "red", n)
    c = top + u * 0.95 - Vector((0, 0, hh / 2))
    for side in (1, -1):
        cc = c + n * side * 0.03
        ring = [cc + u * (0.38 * math.cos(t)) + Vector((0, 0, 0.38 * math.sin(t))) for t in
                [k * math.pi / 8 for k in range(16)]]
        g.face([tuple(q) for q in (ring if side > 0 else ring[::-1])], "white", tuple(n * side))
        cc2 = cc + u * 0.12 + n * side * 0.01
        ring2 = [cc2 + u * (0.3 * math.cos(t)) + Vector((0, 0, 0.3 * math.sin(t))) for t in
                 [k * math.pi / 8 for k in range(16)]]
        g.face([tuple(q) for q in (ring2 if side > 0 else ring2[::-1])], "red", tuple(n * side))
        st = cc + u * 0.5 + n * side * 0.01
        star = [st + u * ((0.16 if k % 2 == 0 else 0.07) * math.cos(k * math.pi / 5 + math.pi / 2))
                + Vector((0, 0, (0.16 if k % 2 == 0 else 0.07) * math.sin(k * math.pi / 5 + math.pi / 2)))
                for k in range(10)]
        g.face([tuple(q) for q in (star if side > 0 else star[::-1])], "white", tuple(n * side))
    colbox(a - 0.12, a + 0.12, o - 0.12, o + 0.12, z - 1.0, z + 3.5)


def fin_rail(g, pts, z_of, h=1.1, pitch=0.5, sw="white"):
    """White vertical-fin parapet (refs 01, 04) along a frame polyline; z_of(a, o) gives the base height."""
    for (a0, o0), (a1, o1) in zip(pts, pts[1:]):
        L = math.hypot(a1 - a0, o1 - o0)
        n = max(1, int(L / pitch))
        da, do = (a1 - a0) / L, (o1 - o0) / L
        na, no = -do, da
        for i in range(n + 1):
            a, o = a0 + da * L * i / n, o0 + do * L * i / n
            z = z_of(a, o)
            fa, fo = da * 0.035, do * 0.035
            ta, to = na * 0.11, no * 0.11
            c = [(a - fa - ta, o - fo - to), (a + fa - ta, o + fo - to), (a + fa + ta, o + fo + to),
                 (a - fa + ta, o - fo + to)]
            for k in range(4):
                p0, p1 = c[k], c[(k + 1) % 4]
                quad(g, [(p0[0], p0[1], z), (p1[0], p1[1], z), (p1[0], p1[1], z + h), (p0[0], p0[1], z + h)], sw,
                     ((p0[0] + p1[0]) / 2 - a, (p0[1] + p1[1]) / 2 - o, 0), 1.0, (z, z + h))
        za, zb = z_of(a0, o0) + h, z_of(a1, o1) + h
        g.beam(P(a0, o0, za), P(a1, o1, zb), 0.12, 0.05, "white")


def railing(g, pts, z, h=1.05, sw="teal_dark", post=2.0):
    for (a0, o0), (a1, o1) in zip(pts, pts[1:]):
        L = math.hypot(a1 - a0, o1 - o0)
        n = max(1, int(L / post))
        for i in range(n + 1):
            a, o = a0 + (a1 - a0) * i / n, o0 + (o1 - o0) * i / n
            g.beam(P(a, o, z), P(a, o, z + h), 0.05, 0.05, sw)
        for zz in (z + 0.5, z + h):
            g.beam(P(a0, o0, zz), P(a1, o1, zz), 0.05, 0.05, sw)


def flutes(g, a0, a1, o, side, z0, z1, pitch=0.5, depth=0.12, along_o=False, sw="white", shade=1.0):
    """Zig-zag vertical flutes (the transfer centre's fluted white cladding, ref 02) on a wall plane. Wall along a at
    o (along_o False) or along o at a = o-argument (along_o True); side +-1 is the outward direction."""
    L = a1 - a0
    n = max(1, int(round(L / pitch)))
    p = L / n
    for i in range(n):
        x0, xm, x1 = a0 + i * p, a0 + (i + 0.5) * p, a0 + (i + 1) * p
        for xa, xb, da, db in ((x0, xm, 0.0, depth), (xm, x1, depth, 0.0)):
            if along_o:
                pts = [(o + side * da, xa, z0), (o + side * db, xb, z0), (o + side * db, xb, z1),
                       (o + side * da, xa, z1)]
                nrm = (side * 1.0, (da - db) / p * 2.0, 0.0)
            else:
                pts = [(xa, o + side * da, z0), (xb, o + side * db, z0), (xb, o + side * db, z1),
                       (xa, o + side * da, z1)]
                nrm = ((da - db) / p * 2.0, side * 1.0, 0.0)
            quad(g, pts, sw, nrm, shade, (z0, z1))


def letters(g, text, centre, right, height, depth, size_w=None, font=FONT_BLACK, sw="blue", shade=1.0):
    """Blue channel letters (kit blue tinted to the facade's royal blue)."""
    gb = G(tint=TINT_BLUE) if sw == "blue" else G()
    lm_lib.text_faces(gb, text, centre, right, (0, 0, 1), height, sw, depth, size_w, font, shade)
    g.merge(gb, lambda v: v)


def atlas_panel(g, centre, right, w, h, key, shade=1.0, two_sided=False, rect=None):
    c, r, u = Vector(centre), Vector(right).normalized(), Vector((0, 0, 1))
    pts = [c - r * w / 2 - u * h / 2, c + r * w / 2 - u * h / 2, c + r * w / 2 + u * h / 2, c - r * w / 2 + u * h / 2]
    lm_lib.lm_quad(g, [tuple(p) for p in pts], SLOT, rect or RECT[key], shade, two_sided)


# ---------------------------------------------------------------- deck, platform, pontoon
def deck(g):
    zr = (WZ - 0.4, DZ)
    for a0, a1, o0, o1 in ((-6.0, 6.0, -1.0, 6.0), (-28.0, 28.0, 6.0, 34.0)):
        # paving rows (light granite, alternating shade every 2 m like ref 04's pavers)
        k = 0
        o = o0
        while o < o1 - 1e-6:
            oe = min(o1, o + 2.0)
            quad(g, [(a0, o, DZ), (a1, o, DZ), (a1, oe, DZ), (a0, oe, DZ)], "stone_light", (0, 0, 1),
                 0.93 if k % 2 else 0.98)
            o, k = oe, k + 1
    # fascia (concrete apron over the water) with the wet line
    edges = [((-6, -1.0), (-6, 6)), ((-28, 6), (-6, 6)), ((-28, 6), (-28, 34)), ((28, 34), (28, 6)), ((6, 6), (28, 6)),
             ((6, 6), (6, -1.0))]
    for (a0, o0), (a1, o1) in edges:
        nrm = (-1, 0, 0) if a0 == a1 and a0 < 0 else (1, 0, 0) if a0 == a1 else (0, -1, 0)
        if a0 == a1 == 28:
            nrm = (1, 0, 0)
        quad(g, [(a0, o0, WZ - 0.6), (a1, o1, WZ - 0.6), (a1, o1, DZ), (a0, o0, DZ)], "concrete", nrm, 0.85, zr)
        quad(g, [(a0, o0, WZ - 0.15), (a1, o1, WZ - 0.15), (a1, o1, WZ + 0.35), (a0, o0, WZ + 0.35)], "plant_dark",
             nrm, 0.55, zr)
    # sea edge of the platform beside the pontoon ends
    for a0, a1 in ((-28, -24), (20, 28)):
        quad(g, [(a0, 34, WZ - 0.6), (a1, 34, WZ - 0.6), (a1, 34, DZ), (a0, 34, DZ)], "concrete", (0, 1, 0), 0.85, zr)
    # pontoon: dark steel hull, light deck, yellow edge, tyre fenders on its sea face
    pz = DZ - 0.04
    box(g, -24.0, 20.0, 34.0, 38.4, WZ - 0.5, pz, "metal", 0.95, skip=("bottom", "back"))
    for a0, a1 in ((-24, 20),):
        quad(g, [(a0, 34.05, pz + 0.002), (a1, 34.05, pz + 0.002), (a1, 38.4, pz + 0.002), (a0, 38.4, pz + 0.002)],
             "concrete", (0, 0, 1), 0.9)
        quad(g, [(a0, 38.05, pz + 0.006), (a1, 38.05, pz + 0.006), (a1, 38.35, pz + 0.006), (a0, 38.35, pz + 0.006)],
             "yellow", (0, 0, 1))
    for i in range(9):
        a = -21.5 + i * 5.0
        g.wheel(P(a, 38.55, WZ + 0.55), 0.42, 0.16, 8, "black", axis="x")
    for a in (-22.0, -8.0, 6.0, 18.5):
        mooring_bitt(g, a, 37.7, pz)
    # life rings on posts at the pontoon ends
    for a in (-23.0, 19.0):
        p = P(a, 35.0, pz)
        g.cyl(p[0], p[1], pz, pz + 1.5, 0.05, 6, "metal_light")
        q = P(a, 35.06, pz + 1.15)
        g.wheel(q, 0.32, 0.08, 10, "orange", axis="x" if abs(F.n.x) > abs(F.n.y) else "y")
    # gangway onto the vapur (white rails)
    for a in (-12.0, 4.0):
        box(g, a - 1.0, a + 1.0, 37.9, 39.6, pz, pz + 0.25, "metal_light", 1.0, skip=())
        railing(g, [(a - 1.0, 37.9), (a - 1.0, 39.6)], pz + 0.25, 1.0, "white", 1.7)
        railing(g, [(a + 1.0, 37.9), (a + 1.0, 39.6)], pz + 0.25, 1.0, "white", 1.7)
    # platform edge railings (the ends of the platform and the stem; the pontoon side stays open)
    railing(g, [(-6.0, 0.6), (-6.0, 6.0), (-27.7, 6.0), (-27.7, 33.7), (-24.0, 33.7)], DZ)
    railing(g, [(6.0, 0.6), (6.0, 6.0), (27.7, 6.0), (27.7, 33.7), (20.0, 33.7)], DZ)
    # collision: deck slabs, edge rails, pontoon
    colbox(-6.0, 6.0, -1.0, 6.2, -3.0, DZ)
    colbox(-28.0, 28.0, 6.0, 34.0, -3.0, DZ)
    colbox(-24.0, 20.0, 34.0, 38.4, -3.0, pz)
    for a0, a1, o0, o1 in ((-6.15, -5.85, 0.6, 6.0), (5.85, 6.15, 0.6, 6.0), (-27.85, -27.55, 6.0, 34.0),
                           (27.55, 27.85, 6.0, 34.0), (-27.7, -6.0, 5.85, 6.15), (6.0, 27.7, 5.85, 6.15),
                           (-27.7, -24.0, 33.55, 33.85), (20.0, 27.7, 33.55, 33.85), (-24.0, 20.0, 38.3, 38.6)):
        colbox(a0, a1, o0, o1, DZ - 0.3, DZ + 1.15)


# ---------------------------------------------------------------- west wing: the green-roof hill
WA0, WA1, WO0, WO1 = -26.5, -5.0, 10.0, 30.0
LAWN0, LAWN1, LAWN_O1 = 1.3, 8.4, 27.5


def hill_z(o):
    """Lawn height of the west wing at o."""
    if o <= WO0:
        return LAWN0
    if o >= LAWN_O1:
        return LAWN1
    return LAWN0 + (LAWN1 - LAWN0) * (o - WO0) / (LAWN_O1 - WO0)


def west_wing(g):
    zr = (DZ, 9.5)
    # side walls: section polygon in (o, z), extruded 0.4 m thick
    sec = [(WO0, DZ), (WO1, DZ), (WO1, LAWN1 + 0.3), (LAWN_O1, LAWN1 + 0.3), (WO0, LAWN0 + 0.3)]
    for a_out, a_in, side in ((WA0, WA0 + 0.4, -1), (WA1, WA1 - 0.4, 1)):
        quad(g, [(a_out, o, z) for o, z in sec], "white", (side, 0, 0), 1.0, zr)
        quad(g, [(a_in, o, z) for o, z in sec], "white", (-side, 0, 0), 0.92, zr)
        for (oa, za), (ob, zb) in zip(sec[1:], sec[2:] + sec[:1]):
            if za < DZ + 0.01 and zb < DZ + 0.01:
                continue
            dn = (0.0, zb - za, -(ob - oa))   # sec runs counter-clockwise in (o, z): outward = (dz, -do)
            quad(g, [(a_out, oa, za), (a_in, oa, za), (a_in, ob, zb), (a_out, ob, zb)], "white", dn, 1.02, zr)
    # land-end retaining wall with timber seating steps in front of it (ref 01's tribune)
    box(g, WA0 + 0.4, WA1 - 0.4, WO0 - 0.01, WO0 + 0.4, DZ, LAWN0, "white", 0.95, skip=("bottom",), zr=zr)
    for k, (oo, hz) in enumerate(((WO0 - 1.6, 0.45), (WO0 - 0.8, 0.9))):
        box(g, -18.5, WA1 - 0.4, oo, oo + 0.8, DZ, DZ + hz, "wood_mid", 0.95 - 0.05 * k, zr=(DZ, DZ + 1.2))
    colbox(-18.5, WA1 - 0.4, WO0 - 1.6, WO0, DZ - 1.0, DZ + 0.9)
    # lawn: the slope and the flat top
    a0, a1 = WA0 + 0.4, WA1 - 0.4
    steps_a0, steps_a1 = -24.6, -19.4
    for (sa0, sa1) in ((a0, steps_a0 - 0.35), (steps_a1 + 0.35, a1)):
        quad(g, [(sa0, WO0 + 0.4, LAWN0), (sa1, WO0 + 0.4, LAWN0), (sa1, LAWN_O1, LAWN1), (sa0, LAWN_O1, LAWN1)],
             "plant", (0, -(LAWN1 - LAWN0), LAWN_O1 - WO0), 1.0, (0, 10))
    quad(g, [(a0, LAWN_O1, LAWN1), (a1, LAWN_O1, LAWN1), (a1, WO1, LAWN1), (a0, WO1, LAWN1)], "plant", (0, 0, 1), 1.0,
         (0, 10))
    # big stair up the hill (ref 01): treads + risers between two white cheek walls
    n = 26
    o_s0, o_s1 = WO0 - 2.6, LAWN_O1
    for i in range(n):
        oa = o_s0 + (o_s1 - o_s0) * i / n
        ob = o_s0 + (o_s1 - o_s0) * (i + 1) / n
        za = DZ + (LAWN1 - DZ) * i / n
        zb = DZ + (LAWN1 - DZ) * (i + 1) / n
        quad(g, [(steps_a0, oa, za), (steps_a1, oa, za), (steps_a1, oa, zb), (steps_a0, oa, zb)], "stone",
             (0, -1, 0), 0.8, (0, 10))
        quad(g, [(steps_a0, oa, zb), (steps_a1, oa, zb), (steps_a1, ob, zb), (steps_a0, ob, zb)], "stone_light",
             (0, 0, 1), 1.0, (0, 10))
    for a_c, side in ((steps_a0 - 0.35, -1), (steps_a1, 1)):
        cheek = [(o_s0, DZ), (o_s0, DZ + 0.6), (o_s1, LAWN1 + 0.6), (o_s1, LAWN1)]
        for a_f, s2 in ((a_c, -1), (a_c + 0.35, 1)):
            quad(g, [(a_f, o, z) for o, z in cheek], "white", (s2, 0, 0), 0.97, (0, 10))
        quad(g, [(a_c, o_s0, DZ + 0.6), (a_c + 0.35, o_s0, DZ + 0.6), (a_c + 0.35, o_s1, LAWN1 + 0.6),
                 (a_c, o_s1, LAWN1 + 0.6)], "white", (0, -(LAWN1 - DZ), o_s1 - o_s0), 1.05, (0, 10))
        quad(g, [(a_c, o_s0, DZ), (a_c + 0.35, o_s0, DZ), (a_c + 0.35, o_s0, DZ + 0.6), (a_c, o_s0, DZ + 0.6)],
             "white", (0, -1, 0), 0.95, (0, 10))
    for a_h in (steps_a0 + 0.15, steps_a1 - 0.15):   # handrails
        g.beam(P(a_h, o_s0 + 0.5, DZ + 1.0), P(a_h, o_s1, LAWN1 + 1.0), 0.05, 0.05, "metal")
    colhull([(steps_a0 - 0.4, o_s0, DZ - 1.0), (steps_a1 + 0.4, o_s0, DZ - 1.0), (steps_a0 - 0.4, WO0, DZ - 1.0),
             (steps_a1 + 0.4, WO0, DZ - 1.0), (steps_a0 - 0.4, o_s0, DZ + 0.25),
             (steps_a1 + 0.4, o_s0, DZ + 0.25), (steps_a0 - 0.4, WO0, DZ + 1.0), (steps_a1 + 0.4, WO0, DZ + 1.0)])
    # sea face: the glazed waiting hall towards the pontoon
    zg0, zg1 = DZ + 0.25, 7.5
    quad(g, [(WA1, WO1, zg0), (WA0, WO1, zg0), (WA0, WO1, zg1), (WA1, WO1, zg1)], "glass", (0, 1, 0), 1.0, (zg0, zg1))
    box(g, WA0, WA1, WO1, WO1 + 0.05, DZ, zg0, "metal", 0.8, skip=("bottom", "back"))
    box(g, WA0 - 0.2, WA1 + 0.1, WO1 - 0.2, WO1 + 1.2, 7.5, LAWN1 + 0.3, "white", 1.05, skip=("back",), zr=zr)
    a = WA0
    while a < WA1 - 0.1:
        box(g, a - 0.06, a + 0.06, WO1, WO1 + 0.12, zg0, zg1, "metal_light", 1.0, skip=("bottom", "top", "back"))
        a += 2.5
    box(g, WA0, WA1, WO1, WO1 + 0.1, 3.6, 3.72, "metal_light", 1.0, skip=("back",))
    for a in (-17.0, -12.5):   # hall doors to the boarding strip
        quad(g, [(a - 1.0, WO1 + 0.02, zg0), (a + 1.0, WO1 + 0.02, zg0), (a + 1.0, WO1 + 0.02, 2.6),
                 (a - 1.0, WO1 + 0.02, 2.6)], "shopGlass", (0, 1, 0), 1.0)
    atlas_panel(g, P(-15.75, WO1 + 1.23, 8.15), D(1, 0), 2.6, 1.0, "sehir_blue")
    # Fındıklı side: a low glazed band under the slope and the hall's upper glazing at the sea end
    for o0, o1, z0, z1 in ((15.5, WO1 - 0.4, DZ + 0.35, 2.9), (24.5, WO1 - 0.4, 3.4, 6.6)):
        quad(g, [(WA0 - 0.02, o1, z0), (WA0 - 0.02, o0, z0), (WA0 - 0.02, o0, z1), (WA0 - 0.02, o1, z1)], "glass",
             (-1, 0, 0), 1.0, (z0, z1))
        o = o0
        while o <= o1 + 0.01:
            box(g, WA0 - 0.12, WA0, o - 0.05, o + 0.05, z0, z1, "metal_light", 1.0, skip=("bottom", "top", "right"))
            o += 2.2
        box(g, WA0 - 0.14, WA0, o0, o1, z1, z1 + 0.12, "metal_light", 1.0, skip=("right",))
    # passage side: café shopfront under the slope wall (ref 01's café with the yellow umbrellas)
    for a_f in (WA1 + 0.01,):
        quad(g, [(a_f, 14.0, DZ + 0.1), (a_f, 28.5, DZ + 0.1), (a_f, 28.5, 3.4), (a_f, 14.0, 3.4)], "shopGlass",
             (1, 0, 0), 1.0)
        box(g, WA1, WA1 + 0.12, 14.0, 28.5, 3.4, 3.55, "metal", 0.9, skip=("left",))
        for o in (14.0, 17.0, 20.0, 23.0, 26.0, 28.5):
            box(g, WA1, WA1 + 0.1, o - 0.05, o + 0.05, DZ, 3.4, "metal", 0.9, skip=("left", "top", "bottom"))
        g.card([P(a_f + 0.02, 14.4, DZ + 0.2), P(a_f + 0.02, 22.0, DZ + 0.2), P(a_f + 0.02, 22.0, 3.0),
                P(a_f + 0.02, 14.4, 3.0)], "int_cafe", D(1, 0), two_sided=False)
    # white fin parapets along the slope edges and the sea edge (refs 01, 04)
    top = lambda a, o: hill_z(o) + 0.3
    fin_rail(g, [(WA0 + 0.2, WO0), (WA0 + 0.2, LAWN_O1), (WA0 + 0.2, WO1 - 0.2), (WA1 - 0.2, WO1 - 0.2),
                 (WA1 - 0.2, LAWN_O1), (WA1 - 0.2, WO0)], top)
    # collision: the hill as one wedge, the sea-end hall as a box
    colhull([(WA0, WO0, DZ - 1.0), (WA1, WO0, DZ - 1.0), (WA0, WO1, DZ - 1.0), (WA1, WO1, DZ - 1.0),
             (WA0, WO0, LAWN0 + 0.3), (WA1, WO0, LAWN0 + 0.3), (WA0, WO1, LAWN1 + 0.3), (WA1, WO1, LAWN1 + 0.3)])
    return zr


# ---------------------------------------------------------------- east wing: the KABATAŞ volume
EA0, EA1, EO0, EO1 = 5.0, 26.5, 8.5, 30.0   # upper volume (cantilevered landwards to EO0)
GF_O0 = 13.5                                 # ground-floor glass line under the cantilever
UZ0, UZ1 = 4.6, 11.0


def east_wing(g):
    zr = (DZ, UZ1)
    # ground floor: glazing on the land side (under the cantilever), the passage side and the sea side
    quad(g, [(EA1 - 0.3, GF_O0, DZ), (EA0 + 0.3, GF_O0, DZ), (EA0 + 0.3, GF_O0, UZ0), (EA1 - 0.3, GF_O0, UZ0)],
         "glass", (0, -1, 0), 1.0, (DZ, UZ0))
    quad(g, [(EA0 + 0.3, GF_O0, DZ), (EA0 + 0.3, EO1, DZ), (EA0 + 0.3, EO1, UZ0), (EA0 + 0.3, GF_O0, UZ0)], "glass",
         (-1, 0, 0), 1.0, (DZ, UZ0))
    quad(g, [(EA0 + 0.3, EO1 - 0.3, DZ), (EA1 - 0.3, EO1 - 0.3, DZ), (EA1 - 0.3, EO1 - 0.3, UZ0),
             (EA0 + 0.3, EO1 - 0.3, UZ0)], "glass", (0, 1, 0), 1.0, (DZ, UZ0))
    box(g, EA1 - 0.3, EA1, GF_O0, EO1, DZ, UZ0, "white", 0.95, skip=("bottom", "top"))
    for a in [EA0 + 0.3 + k * 2.15 for k in range(11)]:
        box(g, a - 0.05, a + 0.05, GF_O0 - 0.1, GF_O0, DZ, UZ0, "metal", 0.9, skip=("bottom", "top", "front"))
    for o in [GF_O0 + k * 2.1 for k in range(9)]:
        box(g, EA0 + 0.2, EA0 + 0.3, o - 0.05, o + 0.05, DZ, UZ0, "metal", 0.9, skip=("bottom", "top", "right"))
    box(g, EA0 + 0.3, EA1 - 0.3, GF_O0 - 0.1, GF_O0, 2.75, 2.85, "metal", 0.9, skip=("front",))
    for a in (9.0, 15.5):    # entrance doors (darker glass)
        quad(g, [(a + 1.1, GF_O0 - 0.02, DZ), (a - 1.1, GF_O0 - 0.02, DZ), (a - 1.1, GF_O0 - 0.02, 2.75),
                 (a + 1.1, GF_O0 - 0.02, 2.75)], "shopGlass", (0, -1, 0), 0.8)
    g.card([P(EA0 + 0.32, 16.0, DZ + 0.1), P(EA0 + 0.32, 27.0, DZ + 0.1), P(EA0 + 0.32, 27.0, 2.7),
            P(EA0 + 0.32, 16.0, 2.7)], "int_shop", D(-1, 0), two_sided=False)
    # soffit of the cantilever with downlights
    quad(g, [(EA0, EO0, UZ0), (EA1, EO0, UZ0), (EA1, GF_O0, UZ0), (EA0, GF_O0, UZ0)], "white", (0, 0, -1), 0.7)
    for a in (7.5, 11.0, 14.5, 18.0, 21.5, 25.0):
        for o in (10.0, 12.2):
            quad(g, [(a - 0.15, o - 0.15, UZ0 - 0.01), (a + 0.15, o - 0.15, UZ0 - 0.01),
                     (a + 0.15, o + 0.15, UZ0 - 0.01), (a - 0.15, o + 0.15, UZ0 - 0.01)], "lamp", (0, 0, -1))
    # upper volume: fluted white skin; ribbon windows on the passage and east faces (ref 02)
    wz0, wz1 = 6.6, 9.6
    flutes(g, EA0, EA1, EO0, -1, UZ0, UZ1)                          # land face (letters)
    flutes(g, EA0, EA1, EO1, 1, UZ0, UZ1)                           # sea face
    for a_face, side in ((EA0, -1), (EA1, 1)):
        flutes(g, EO0, EO1, a_face, side, UZ0, wz0, along_o=True)
        flutes(g, EO0, EO1, a_face, side, wz1, UZ1, along_o=True)
        flutes(g, EO0, 11.5, a_face, side, wz0, wz1, along_o=True)
        quad(g, [(a_face + side * 0.02, 11.5 if side < 0 else EO1, wz0),
                 (a_face + side * 0.02, EO1 if side < 0 else 11.5, wz0),
                 (a_face + side * 0.02, EO1 if side < 0 else 11.5, wz1),
                 (a_face + side * 0.02, 11.5 if side < 0 else EO1, wz1)], "glass", (side, 0, 0), 1.05, (wz0, wz1))
        for o in [11.5 + k * 1.85 for k in range(11)]:
            box(g, a_face + side * 0.02 - 0.04, a_face + side * 0.02 + 0.04, o - 0.04, o + 0.04, wz0, wz1,
                "metal_light", 1.0, skip=("bottom", "top"))
    # roof: lawn + white fin parapet
    quad(g, [(EA0, EO0, UZ1), (EA1, EO0, UZ1), (EA1, EO1, UZ1), (EA0, EO1, UZ1)], "plant", (0, 0, 1), 0.95)
    box(g, EA0 - 0.05, EA1 + 0.05, EO0 - 0.15, EO1 + 0.15, UZ1 - 0.25, UZ1 + 0.12, "white", 1.08, skip=("bottom",))
    fin_rail(g, [(EA0 + 0.2, EO0 + 0.1), (EA1 - 0.2, EO0 + 0.1), (EA1 - 0.2, EO1 - 0.1), (EA0 + 0.2, EO1 - 0.1),
                 (EA0 + 0.2, EO0 + 0.1)], lambda a, o: UZ1 + 0.12)
    # lettering on the land face, read from the square (viewer's right = -a): KABATAŞ / TRANSFER MERKEZİ / 2025,
    # then the İBB and Şehir Hatları logos (ref 02)
    right = D(-1, 0)
    face_o = EO0 - 0.13
    letters(g, "KABATAŞ", P(19.5, face_o, 9.05), right, 2.6, 0.3, size_w=13.0)
    letters(g, "TRANSFER MERKEZİ", P(19.5, face_o, 7.05), right, 0.82, 0.14, size_w=12.6, font=FONT_BOLD)
    letters(g, "2025", P(14.0, face_o, 6.2), right, 0.45, 0.1, font=FONT_BOLD)
    atlas_panel(g, P(11.6, face_o - 0.14, 7.9), right, 2.6, 2.6, "ibb")
    atlas_panel(g, P(11.6, face_o - 0.1, 7.9), right, 2.6, 2.6, "ibb", shade=0.45)
    atlas_panel(g, P(7.6, face_o - 0.14, 7.8), right, 4.6, 1.77, "sehir_blue")
    atlas_panel(g, P(7.6, face_o - 0.1, 7.8), right, 4.6, 1.77, "sehir_blue", shade=0.45)
    # sea face: the pier name for arriving ferries
    letters(g, "KABATAŞ", P(15.75, EO1 + 0.13, 8.3), D(1, 0), 2.0, 0.2, size_w=12.0)
    # ÇIKIŞ wayfinding sign hanging under the soffit, the Biletmatik kiosk and the turnstile gates (ref 02)
    atlas_panel(g, P(12.2, 9.6, UZ0 - 0.55), D(-1, 0), 1.4, 0.7, "cikis", two_sided=True)
    g.beam(P(12.2, 9.6, UZ0 - 0.2), P(12.2, 9.6, UZ0), 0.03, 0.03, "metal")
    box(g, 22.6, 23.6, 11.0, 11.7, DZ, 2.0, "blue", 0.95, skip=("bottom",))
    quad(g, [(23.4, 10.99, 1.0), (22.8, 10.99, 1.0), (22.8, 10.99, 1.7), (23.4, 10.99, 1.7)], "screen", (0, -1, 0))
    colbox(22.6, 23.6, 11.0, 11.7, DZ - 1.0, 2.0)
    for i in range(6):
        a = 7.0 + i * 1.15
        box(g, a - 0.12, a + 0.12, 12.4, 13.4, DZ, DZ + 1.0, "metal_light", 1.0, skip=("bottom",))
        box(g, a - 0.13, a + 0.13, 12.35, 12.6, DZ + 1.0, DZ + 1.08, "blue", 1.0)
        g.beam(P(a + 0.12, 12.9, DZ + 0.85), P(a + 0.55, 12.9, DZ + 0.85), 0.04, 0.04, "steel")
    colbox(6.8, 13.0, 12.4, 13.4, DZ - 1.0, DZ + 1.0)
    # collision: the glazed ground floor footprint
    colbox(EA0 + 0.3, EA1, GF_O0, EO1, DZ - 1.0, UZ0)


# ---------------------------------------------------------------- passage dressing, square, flags
def passage_and_square(g):
    # bunting of Turkish pennants across the passage (refs 01, 04)
    for o in (13.0, 18.0, 23.0):
        za = hill_z(o) + 1.45
        zb = 7.2
        n = 16
        pts = []
        for i in range(n + 1):
            t = i / n
            pts.append((WA1 + (EA0 - WA1) * t, o, za + (zb - za) * t - 0.55 * math.sin(math.pi * t)))
        for (a0, o0, z0), (a1, o1, z1) in zip(pts, pts[1:]):
            g.beam(P(a0, o0, z0), P(a1, o1, z1), 0.02, 0.02, "metal")
        for i in range(n):
            (a0, o0, z0), (a1, o1, z1) = pts[i], pts[i + 1]
            sw = "red" if i % 3 else ("blue" if i % 2 else "white")
            tri = [P(a0, o, z0), P(a1, o, z1), P((a0 + a1) / 2, o, (z0 + z1) / 2 - 0.42)]
            face2(g, tri, sw, D(0, -1))
    # café umbrellas and tables at the passage mouth, on the strip in front of the hill
    for a in (-8.6, -12.2):
        umbrella(g, a, 7.9, DZ)
        colbox(a - 0.5, a + 0.5, 7.4, 8.4, DZ - 1.0, DZ + 0.8)
    # bollards across the stem mouth (keep cars off the crowd strip)
    for i in range(7):
        bollard(g, -6.0 + i * 2.0, -0.6, 0.2)
    # square lamps on the pier square and on the platform corners
    lamp_square(g, -9.8, -6.8, 0.2)
    lamp_square(g, 10.4, -9.2, 0.2)
    lamp_square(g, -27.0, 7.0, DZ, 6.0)
    lamp_square(g, 27.0, 7.0, DZ, 6.0)
    # Turkish flags on the platform's land corners and on the east roof
    flagpole(g, -27.0, 33.0, DZ, 10.0, (0, 1))
    flagpole(g, 27.0, 33.0, DZ, 10.0, (0, 1))
    # "şehir hatları 175" block letters (ref 01): yellow blocks with dark lettering, the red 175 block. They face the
    # road (viewer's right = -a), so the 175 block sits on the -a side to read last.
    a, o, z = -15.5, -8.5, 0.22
    for (a0, a1, z0, z1, txt) in ((a - 1.9, a + 1.9, z, z + 0.95, "hatları"), (a - 1.4, a + 1.4, z + 0.95, z + 1.9,
                                                                               "şehir")):
        box(g, a0, a1, o - 0.45, o + 0.45, z0, z1, "yellow", 1.0, skip=("bottom",))
        letters(g, txt, P((a0 + a1) / 2, o - 0.46, (z0 + z1) / 2), D(-1, 0), 0.62, 0.05, size_w=(a1 - a0) - 0.3,
                font=FONT_BOLD, sw="teal_dark")
    box(g, a - 3.3, a - 2.0, o - 0.45, o + 0.45, z, z + 1.9, "red", 1.0, skip=("bottom",))
    letters(g, "175", P(a - 2.65, o - 0.46, z + 0.95), D(-1, 0), 0.62, 0.05, size_w=1.1, font=FONT_BOLD, sw="white")
    g.ground_shadow(*XY(a - 0.6, o), 3.0, 1.2, z + 0.005, 0.5)
    colbox(a - 3.35, a + 1.95, o - 0.5, o + 0.5, z - 1.0, z + 1.9)
    # Şehir Hatları pier totem on the square by the road, faces along the road both ways
    ta, to, tz = 3.5, -21.5, 0.15
    box(g, ta - 0.3, ta + 0.3, to - 1.25, to + 1.25, tz, tz + 0.35, "concrete", 0.9)
    box(g, ta - 0.18, ta + 0.18, to - 1.1, to + 1.1, tz + 0.35, tz + 5.4, "blue", 0.62)
    for side in (1, -1):
        af = ta + side * 0.19
        right = D(0, -side)
        quad(g, [(af, to - side * 1.0, tz + 4.35), (af, to + side * 1.0, tz + 4.35), (af, to + side * 1.0, tz + 5.2),
                 (af, to - side * 1.0, tz + 5.2)], "white", (side, 0, 0))
        atlas_panel(g, P(af + side * 0.01, to, tz + 4.77), right, 1.9, 0.73, "sehir_blue")
        letters(g, "KABATAŞ", P(af, to, tz + 3.7), right, 0.5, 0.04, size_w=1.9, font=FONT_BLACK, sw="white")
        letters(g, "İSKELESİ", P(af, to, tz + 3.15), right, 0.3, 0.03, size_w=1.5, font=FONT_BOLD, sw="white")
    colbox(ta - 0.3, ta + 0.3, to - 1.25, to + 1.25, tz - 1.0, tz + 3.0)
    # simit cart by the stem
    simit_cart(g, -7.4, -3.6, 0.2, (1.0, 0.0))
    colbox(-8.2, -6.6, -4.1, -3.1, -0.8, 1.6)
    # people: on the green roof, the stair, under the cantilever and at the pontoon (out of the crowd strip)
    for a, o, z, sit, sh in ((-22.0, 22.0, hill_z(22.0), True, "blue"), (-14.0, 26.0, hill_z(26.0), True, "white"),
                             (-11.5, 25.6, hill_z(25.6), True, "red"), (-9.0, 16.0, hill_z(16.0), True, "yellow"),
                             (-21.2, 18.5, DZ + (LAWN1 - DZ) * (18.5 - 7.4) / (27.5 - 7.4), False, "green"),
                             (18.0, 10.5, DZ, False, "fabric_blue"), (20.5, 11.8, DZ, False, "coral"),
                             (-18.0, 36.2, DZ, False, "mustard"), (11.0, 36.5, DZ, False, "teal_dark")):
        person(g, a, o, z, 0.0, -1.0 if o < 30 else 1.0, sh, sit)


# ---------------------------------------------------------------- the vapur
def vapur(g):
    """Şehir Hatları vapur (refs 06, 07): white, dark green boot-top, orange line, two cabin decks with window rows,
    stern awning deck, wheelhouse, funnel white with orange band and black top + the crest, yellow masts, orange
    life rings. Moored along the pontoon, bow towards Beşiktaş."""
    L2, B2 = 33.0, 6.5
    VF = kit_lib.Fr(P(-3.0, 45.0, WZ), TDIR)   # x along the ship (bow +), y = o (seaward +), z from the waterline

    def V(x, y, z):
        return VF.p(x, z, y)

    def hw(x):
        if x > 17.0:
            t = (x - 17.0) / (L2 - 17.0)
            return B2 * math.sqrt(max(0.0, 1.0 - t ** 1.7))
        if x < -27.0:
            t = (-27.0 - x) / (L2 - 27.0)
            return B2 * math.sqrt(max(0.0, 1.0 - t * t))
        return B2

    xs = [-L2 + 0.02] + [-L2 + k * 1.5 for k in range(1, 4)] + [-27.0 + k * 4.4 for k in range(11)] + \
         [17.0 + k * 2.0 for k in range(1, 8)] + [L2 - 0.01]
    xs = sorted(set(round(x, 3) for x in xs))

    def ring(z, k=1.0, inset=0.0):
        r = [(x, max(0.05, hw(x) * k - inset)) for x in xs]
        return [(x, y, z) for x, y in r] + [(x, -y, z) for x, y in r[::-1]]

    def band(z0, z1, k0, k1, sw, shade=1.0, inset=0.0):
        r0, r1 = ring(z0, k0, inset), ring(z1, k1, inset)
        for i in range(len(r0)):
            j = (i + 1) % len(r0)
            a, b, c, d = r0[i], r0[j], r1[j], r1[i]
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            g.face([V(*a), V(*b), V(*c), V(*d)], sw, tuple(VF.u * mx * 0.02 + VF.n * my), (z0 - 1, z1 + 1), shade)

    # hull: boot-top, white sides with the orange line, deck cap
    band(-0.9, 0.45, 0.9, 0.97, "green_dark", 0.9)
    band(0.45, 2.55, 0.97, 1.0, "white", 1.0)
    band(2.55, 2.72, 1.0, 1.0, "orange", 1.0)
    band(2.72, 3.1, 1.0, 1.0, "white", 1.0)
    g.face([V(*p) for p in ring(3.1)], "concrete", (0, 0, 1), None, 0.9)
    # open lower-deck windows in the hull (dark), port and starboard
    for side in (1, -1):
        for k in range(26):
            x = -25.0 + k * 1.6
            if x > 16.0:
                break
            y = side * (B2 + 0.02)
            g.face([V(x, y, 1.25), V(x + 1.1, y, 1.25), V(x + 1.1, y, 2.2), V(x, y, 2.2)], "black", tuple(VF.n * side),
                   None, 0.9)
        # name board at the bow
        lm_lib.lm_quad(g, _board(VF, 23.5, side * (hw(23.5) + 0.08), 1.85, side), SLOT, RECT["name"])
    # main deck cabin (windows), upper cabin, stern awning deck, wheelhouse
    band(3.1, 5.7, 1.0, 1.0, "white", 1.0, inset=0.55)
    g.face([V(*p) for p in ring(5.7, 1.0, 0.55)], "white", (0, 0, 1), None, 0.95)
    for side in (1, -1):
        y = side * (B2 - 0.55 + 0.02)
        for k in range(22):
            x = -24.0 + k * 1.85
            if x > 15.5:
                break
            g.face([V(x, y, 3.95), V(x + 1.3, y, 3.95), V(x + 1.3, y, 5.0), V(x, y, 5.0)], "glass", tuple(VF.n * side),
                   None, 0.85)
    ux0, ux1, uy = -17.0, 13.0, B2 - 1.3
    g.fbox(VF, ux0, ux1, 5.7, 8.0, -uy, uy, "white", ("bottom",), 1.0)
    for side in (1, -1):
        y = side * (uy + 0.02)
        for k in range(16):
            x = ux0 + 1.0 + k * 1.8
            if x > ux1 - 1.6:
                break
            g.face([V(x, y, 6.5), V(x + 1.2, y, 6.5), V(x + 1.2, y, 7.4), V(x, y, 7.4)], "glass", tuple(VF.n * side),
                   None, 0.85)
    for x in (-29.0, -25.0, -21.0, -17.2):          # stern awning deck posts + roof
        for y in (-uy, uy):
            g.beam(V(x, y, 5.7), V(x, y, 8.0), 0.08, 0.08, "white")
    g.fbox(VF, -30.0, ux0, 8.0, 8.18, -uy - 0.3, uy + 0.3, "white", (), 1.05)
    g.fbox(VF, 13.0, 18.5, 5.7, 9.9, -3.2, 3.2, "white", ("bottom",), 1.0)
    g.fbox(VF, 13.0, 18.7, 8.5, 9.5, -3.22, 3.22, "glass", ("bottom", "top", "left"), 0.8)
    g.fbox(VF, 12.6, 19.0, 9.9, 10.05, -3.6, 3.6, "white", (), 1.05)
    # railings round the upper deck edge + orange life rings
    for side in (1, -1):
        y = side * (B2 - 0.62)
        for x0 in (-29.5, 0.0):
            x1 = x0 + 28.0 if x0 < 0 else 12.5
            pts = [V(x0, y, 6.75), V(x1, y, 6.75)]
            g.beam(*pts, 0.05, 0.05, "white")
        for k in range(9):
            x = -28.0 + k * 3.4
            c = V(x, side * (B2 - 0.5), 5.0 if x < ux0 else 4.55)
            g.wheel(c, 0.32, 0.07, 8, "orange", axis="x" if abs(VF.n.x) > abs(VF.n.y) else "y")
    # funnel: oval, orange band, white, black top, crest both sides
    fx, fz0 = 2.0, 8.0
    for z0, z1, sw in ((fz0, fz0 + 1.1, "orange"), (fz0 + 1.1, fz0 + 3.9, "white"), (fz0 + 3.9, fz0 + 4.8, "black")):
        pts0 = [V(fx + 2.3 * math.cos(t), 1.45 * math.sin(t), z0) for t in [k * math.pi / 8 for k in range(16)]]
        pts1 = [V(fx + 2.2 * math.cos(t), 1.4 * math.sin(t), z1) for t in [k * math.pi / 8 for k in range(16)]]
        g.prism(pts0, pts1, sw, caps=(sw == "black"), smooth_=True, zr=(z0 - 1, z1 + 1))
    for side in (1, -1):
        c = Vector(V(fx, side * 1.47, fz0 + 2.5))
        r = VF.u * side   # viewer's right on the side facing side * VF.n
        pts = [c - r * 0.9 - Vector((0, 0, 0.9)), c + r * 0.9 - Vector((0, 0, 0.9)), c + r * 0.9 + Vector((0, 0, 0.9)),
               c - r * 0.9 + Vector((0, 0, 0.9))]
        lm_lib.lm_quad(g, [tuple(p) for p in pts], SLOT, RECT["anchor"])
    # masts (yellow) with yards, the Turkish ensign at the stern
    for x, z0, h in ((20.5, 9.9, 16.0), (-27.5, 8.18, 12.5)):   # local heights above the waterline
        b = V(x, 0, 0)
        g.cyl(b[0], b[1], WZ + z0, WZ + h, 0.13, 6, "yellow", r1=0.08)
        g.beam(V(x, -1.6, h - 2.4), V(x, 1.6, h - 2.4), 0.08, 0.08, "yellow")
    sp = V(-32.2, 0, 3.1)
    g.cyl(sp[0], sp[1], sp[2], sp[2] + 3.5, 0.05, 5, "metal_light")
    for k in range(3):
        u = VF.u * -1
        top = Vector(V(-32.2, 0, 6.5))
        x0, x1 = k * 0.5, (k + 1) * 0.5
        pts = [top + u * x0 - Vector((0, 0, 1.0)), top + u * x1 - Vector((0, 0, 1.0)), top + u * x1, top + u * x0]
        face2(g, pts, "red", VF.n)
    # passengers on the stern deck (person() takes frame F coords)
    for x, y, sh in ((-26.0, 4.6, "red"), (-24.0, 4.7, "white"), (-21.5, 4.5, "blue"), (-27.5, -4.5, "yellow"),
                     (-23.0, -4.6, "green")):
        p = Vector(V(x, y, 5.7))
        a_ = (p - F.o).dot(F.u)
        o_ = (p - F.o).dot(F.n)
        person(g, a_, o_, p.z, 0.0, -1.0 if y > 0 else 1.0, sh)
    # collision: the hull
    colbox(-3.0 - L2, -3.0 + L2, 45.0 - B2, 45.0 + B2, -3.0, 4.0)


def _board(VF, x, y, z, side):
    """Name-board quad on the hull side (bl, br, tr, tl seen from outside)."""
    c = Vector(VF.p(x, z, y))
    r = VF.u * side
    h = 0.5
    w = 4.4
    return [tuple(c - r * w / 2 - Vector((0, 0, h / 2))), tuple(c + r * w / 2 - Vector((0, 0, h / 2))),
            tuple(c + r * w / 2 + Vector((0, 0, h / 2))), tuple(c - r * w / 2 + Vector((0, 0, h / 2)))]


# ---------------------------------------------------------------- main
def main():
    vis, col, far = lm_lib.new_scene()
    g = G(ao=True)
    deck(g)
    west_wing(g)
    east_wing(g)
    gd = G(ao=True)
    passage_and_square(gd)
    gv = G(ao=True)
    vapur(gv)
    for name, gg in (("lmx_kabatas_iskele", g), ("lmx_kabatas_iskele_dress", gd), ("lmx_kabatas_iskele_vapur", gv)):
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(gg, name))
    lm_lib.add_mesh(col, "COL_landmarks_kabatas_iskele", COL.mesh("COL_landmarks_kabatas_iskele"))
    tris = lm_lib.stats(vis)
    # patch: the old pier, head, Tripo terminal and vapur go; the old stem railings (kit placements) and the loose
    # bench / fisherman at the pier mouth go with a bld_clear over the pier mouth and the water area
    old_col = [XY(-30.0, -1.5), XY(30.0, -1.5), XY(30.0, 62.0), XY(-30.0, 62.0)]
    patch = {
        "replace": ["lm_kabatas_iskele", "lm_kabatas_iskele_head", "lm_kabatas_iskele_pier", "lm_kabatas_iskele_vapur"],
        "col_clear": [[list(p) for p in old_col]],
        "bld_clear": [[list(XY(-5.9, -3.2)), list(XY(5.9, -3.2)), list(XY(5.9, 1.0)), list(XY(-5.9, 1.0))],
                      [list(p) for p in [XY(-29.0, 1.2), XY(29.0, 1.2), XY(29.0, 60.0), XY(-29.0, 60.0)]]],
        "far_clear": [],
        "spots": {"kabatas_iskele": list(XY(0.0, 20.0))},
    }
    lm_lib.save(GROUP, patch)
    print("KABATAS_OK tris", tris, "col pieces", len(COL.f) // 6, "objects", [o.name for o in vis.objects])


main()
