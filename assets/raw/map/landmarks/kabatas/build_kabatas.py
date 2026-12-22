# Kabataş İskelesi as the Kabataş Transfer Merkezi (2025) pier terminal, its pier square, the pontoon and a docked
# Şehir Hatları vapur. Background Blender only:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/kabatas/build_kabatas.py
# Writes kabatas.blend (LM_VIS, LM_COL) + patch.json through lm_lib.save(). Atlas slot 12 (make_atlas_kabatas.py).
#
# Layout frame (F): origin on the quay at the old pier root, a along the coast (towards Beşiktaş), o seaward along
# the old pier axis, z up. The terminal stands on a platform in the water like the old head, with the crowd /
# cutscene strip (a -4..4, o 5..28) left open as the central passage through the building:
#   west wing  a -26.5..-5  the roof park (refs 01, 03): a domed lawn behind timber terraces, the big stair between two
#                           solid slanted cheek walls up to a white portal, folded white parapets climbing to the
#                           passage corner, shrubs and thin trees; the glazed waiting hall under it on the sea side
#   passage    a -5..5      open sky, Turkish-flag bunting, café umbrellas at the mouth
#   east wing  a 5..26.5    glazed ground floor under a fluted white volume cantilevered landwards with the blue
#                           KABATAŞ / TRANSFER MERKEZİ letters, İBB and Şehir Hatları logos (ref 02), green roof
#   pontoon    o 34..38.4   floating dock, tyres, bollards; the vapur (vapur.py) moored beyond it
# People, carts, parasols: ../bridge/life.py.
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "..", "tools", "map")))
import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from lm_lib import G  # noqa: E402
sys.path[:0] = [HERE, os.path.join(HERE, "..", "bridge")]
import life  # noqa: E402
import vapur as V12  # noqa: E402

GROUP, SLOT = "kabatas", 12
RECT = {"ibb": (4, 4, 248, 248), "anchor": (260, 4, 120, 120), "cikis": (388, 4, 120, 60),
        "name": (260, 132, 248, 56), "ring": (416, 72, 40, 40), "sehir_blue": (4, 260, 504, 194), "sehir_col": (4, 458, 134, 50)}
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
RND = random.Random(1911)


def person(g, a, o, z, face_a=0.0, face_o=-1.0, shirt=None, pose="stand", **kw):
    life.person(g, life.Fr(*P(a, o, z), *D(face_a, face_o)[:2]), RND, pose, top=shirt, seg=5, **kw)


def lamp_square(g, a, o, z, h=7.0):
    """Kabataş square lamp: dark square mast with a crown of four spot heads (refs 01, 03)."""
    box(g, a - 0.13, a + 0.13, o - 0.13, o + 0.13, z, z + h, "metal", 0.9)
    box(g, a - 0.45, a + 0.45, o - 0.06, o + 0.06, z + h - 0.12, z + h, "metal", 0.9, skip=())
    box(g, a - 0.06, a + 0.06, o - 0.45, o + 0.45, z + h - 0.09, z + h + 0.03, "metal", 0.9, skip=())
    for da, do in ((-0.42, 0), (0.42, 0), (0, -0.42), (0, 0.42)):
        box(g, a + da - 0.1, a + da + 0.1, o + do - 0.1, o + do + 0.1, z + h - 0.34, z + h - 0.12, "black", 1.0,
            skip=())
        quad(g, [(a + da - 0.07, o + do - 0.07, z + h - 0.365), (a + da + 0.07, o + do - 0.07, z + h - 0.365),
                 (a + da + 0.07, o + do + 0.07, z + h - 0.365), (a + da - 0.07, o + do + 0.07, z + h - 0.365)],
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


def umbrella(g, a, o, z, sw="yellow", guests=2):
    """Yellow café parasol over a set table (ref 01) with chairs and guests."""
    Fp = life.Fr(*P(a, o, z), *D(1, 0)[:2])
    life.parasol(g, Fp.sub(0.0, 0.0), sw, "mustard" if sw == "yellow" else "awn_white", 2.6, 1.5, 8)
    life.table_set(g, Fp, "white")
    for k, turn in enumerate((0.0, math.pi)):
        Fc = Fp.sub(0, -0.74 if k == 0 else 0.74, 0, turn)
        life.chair_lite(g, Fc, "wood_dark")
        if k < guests:
            life.person_lite(g, Fc.sub(0, -0.04), RND, "sit")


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
            quad(g, [(a0, o, DZ), (a1, o, DZ), (a1, oe, DZ), (a0, oe, DZ)], "stone", (0, 0, 1),
                 1.0 if k % 2 else 1.08)
            o, k = oe, k + 1
    for a0, a1 in ((-27.6, -5.6), (5.6, 27.6)):            # the dark drain strip across the pavers (ref 04)
        quad(g, [(a0, 6.55, DZ + 0.02), (a1, 6.55, DZ + 0.02), (a1, 6.95, DZ + 0.02), (a0, 6.95, DZ + 0.02)], "metal", (0, 0, 1), 1.0)
    # fascia (concrete apron over the water) with the wet line
    edges = [((-6, -1.0), (-6, 6)), ((-28, 6), (-6, 6)), ((-28, 6), (-28, 34)), ((28, 34), (28, 6)), ((6, 6), (28, 6)),
             ((6, 6), (6, -1.0))]
    for (a0, o0), (a1, o1) in edges:
        nrm = (-1, 0, 0) if a0 == a1 and a0 < 0 else (1, 0, 0) if a0 == a1 else (0, -1, 0)
        if a0 == a1 == 28:
            nrm = (1, 0, 0)
        for z0, z1, sw, sh in ((WZ - 0.6, WZ + 0.35, "plant_dark", 0.55), (WZ + 0.35, DZ, "concrete", 0.85)):
            quad(g, [(a0, o0, z0), (a1, o1, z0), (a1, o1, z1), (a0, o0, z1)], sw, nrm, sh, zr)
    # sea edge of the platform beside the pontoon ends
    for a0, a1 in ((-28, -24), (20, 28)):
        quad(g, [(a0, 34, WZ - 0.6), (a1, 34, WZ - 0.6), (a1, 34, DZ), (a0, 34, DZ)], "concrete", (0, 1, 0), 0.85, zr)
    # pontoon: dark steel hull, light deck, yellow edge, tyre fenders on its sea face
    pz = DZ - 0.04
    box(g, -24.0, 20.0, 34.0, 38.4, WZ - 0.5, pz, "metal", 0.95, skip=("bottom", "back", "top"))
    for a0, a1 in ((-24, 20),):
        for o0, o1, sw in ((34.0, 38.05, "concrete"), (38.05, 38.4, "yellow")):
            quad(g, [(a0, o0, pz), (a1, o0, pz), (a1, o1, pz), (a0, o1, pz)], sw, (0, 0, 1), 0.9 if sw == "concrete" else 1.0)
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
LAWN0, LAWN1, LAWN_O1 = 1.6, 7.2, 27.5
ST0, ST1, ST_O0, ST_O1, ST_Z = -19.8, -13.6, 7.2, 20.0, 6.9        # the stair: across, foot, head, landing height
CHK = 0.45                                                         # its cheek walls
WALL_P = ((WO0, 5.2), (WO1, 8.3))                                  # top of the passage wall (o, z)
WALL_F = ((WO0 - 2.8, DZ + 0.6), (16.0, 5.15), (WO1, 8.2))         # top of the Fındıklı side wall


def along(line, o):
    for (o0, z0), (o1, z1) in zip(line, line[1:]):
        if o <= o1:
            return z0 + (z1 - z0) * (o - o0) / (o1 - o0)
    return line[-1][1]


def hill_z(o, a=-10.0):
    """Lawn height of the roof park: a mound, steep at the terraces and flattening out to the crest."""
    t = min(1.0, max(0.0, (o - WO0) / (LAWN_O1 - WO0)))
    swell = 0.35 * math.sin(math.pi * t) * math.sin(math.pi * min(1.0, max(0.0, (a - WA0) / (WA1 - WA0))))
    return LAWN0 + (LAWN1 - LAWN0) * (1.0 - (1.0 - t) ** 1.5) + swell


def lawn(g, a0, a1, o0, o1, na, no):
    """Patch of the mound, smooth, with soft light and dark drifts in the vertex colours."""
    def vert(i, k):
        a, o = a0 + (a1 - a0) * i / na, o0 + (o1 - o0) * k / no
        z = hill_z(o, a)
        sh = 0.92 + 0.12 * (z / LAWN1) + 0.09 * math.sin(a * 0.9 + o * 0.55) * math.sin(o * 0.8 - a * 0.35)
        return P(a, o, z), sh
    for i in range(na):
        for k in range(no):
            q = [vert(i, k), vert(i + 1, k), vert(i + 1, k + 1), vert(i, k + 1)]
            pts, sh = [p for p, _ in q], [c for _, c in q]
            if (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[3]) - Vector(pts[0])).z < 0:
                pts, sh = pts[::-1], sh[::-1]
            g._push(pts, [kit_lib.pal_uv("plant", p, (0, 10)) for p in pts], [g._col(p, c) for p, c in zip(pts, sh)], 0, True)


def shrub(g, a, o, z, r, sw="plant_dark"):
    p = P(a, o, z)
    g.sphere((p[0], p[1], z + r * 0.55), r, 7, 4, sw, sz=0.8, smooth_=True)
    q = P(a + r * 0.75, o + r * 0.2, z)
    g.sphere((q[0], q[1], z + r * 0.35), r * 0.65, 6, 3, "plant", sz=0.85, smooth_=True)


def thin_tree(g, a, o, z, h):
    """The park's young slender trees (ref 03)."""
    p = P(a, o, z)
    g.cyl(p[0], p[1], z - 0.1, z + h * 0.55, 0.07, 5, "wood_dark", caps=False)
    for dz, r, sw in ((0.45, 0.62, "plant_dark"), (0.68, 0.55, "plant"), (0.88, 0.36, "plant")):
        g.sphere((p[0] + 0.1 * math.sin(dz * 9), p[1] + 0.1 * math.cos(dz * 7), z + h * dz), r, 7, 4, sw, sz=1.15, smooth_=True)


def slant_wall(g, a, thick, line, z_of_foot, side):
    """White wall in the plane a (thickness towards -side), its top along `line` [(o, z)]: both faces, coping, ends."""
    b = a - side * thick
    zr = (DZ, 9.5)
    for (o0, z0), (o1, z1) in zip(line, line[1:]):
        for aa, sd, sh in ((a, side, 1.0), (b, -side, 0.9)):
            quad(g, [(aa, o0, z_of_foot), (aa, o1, z_of_foot), (aa, o1, z1), (aa, o0, z0)], "white", (sd, 0, 0), sh, zr)
        quad(g, [(a, o0, z0), (a, o1, z1), (b, o1, z1), (b, o0, z0)], "white", (0, -(z1 - z0), o1 - o0), 1.06, zr)
    for (oo, zz), sd in ((line[0], -1), (line[-1], 1)):
        quad(g, [(a, oo, z_of_foot), (b, oo, z_of_foot), (b, oo, zz), (a, oo, zz)], "white", (0, sd, 0), 0.97, zr)


def west_wing(g):
    zr = (DZ, 9.5)
    # the folded white walls: the Fındıklı side from the ground up, the passage side from its high corner to the sea,
    # and the front return climbing from the terraces to that corner (ref 01)
    slant_wall(g, WA0, 0.4, WALL_F, DZ, -1)
    slant_wall(g, WA1, 0.4, WALL_P, DZ, 1)
    fa0, fz0, fz1 = -10.3, 1.95, WALL_P[0][1]
    for oo, sd, sh in ((WO0 - 0.02, -1, 1.0), (WO0 + 0.35, 1, 0.9)):
        quad(g, [(fa0, oo, DZ), (WA1, oo, DZ), (WA1, oo, fz1), (fa0, oo, fz0)], "white", (0, sd, 0), sh, zr)
    quad(g, [(fa0, WO0 - 0.02, fz0), (WA1, WO0 - 0.02, fz1), (WA1, WO0 + 0.35, fz1), (fa0, WO0 + 0.35, fz0)], "white",
         (-(fz1 - fz0), 0, WA1 - fa0), 1.06, zr)
    quad(g, [(fa0, WO0 - 0.02, DZ), (fa0, WO0 + 0.35, DZ), (fa0, WO0 + 0.35, fz0), (fa0, WO0 - 0.02, fz0)], "white", (-1, 0, 0), 0.97, zr)
    # timber terraces on both sides of the stair: three seats with light nosings, the lawn starts behind the top one
    for a0, a1 in ((WA0 + 0.4, ST0 - CHK), (ST1 + CHK, fa0)):
        for k in range(3):
            oo, hz = WO0 - 2.4 + 0.8 * k, 0.48 * (k + 1)
            zb = DZ + 0.48 * k
            quad(g, [(a0, oo, zb), (a1, oo, zb), (a1, oo, DZ + hz), (a0, oo, DZ + hz)], "wood_dark", (0, -1, 0), 0.95, (DZ, DZ + 2))
            quad(g, [(a0, oo, DZ + hz), (a1, oo, DZ + hz), (a1, oo + 0.8, DZ + hz), (a0, oo + 0.8, DZ + hz)], "wood_mid", (0, 0, 1), 0.9,
                 (DZ, DZ + 2))
            quad(g, [(a0, oo - 0.02, DZ + hz - 0.1), (a1, oo - 0.02, DZ + hz - 0.1), (a1, oo - 0.02, DZ + hz + 0.01),
                     (a0, oo - 0.02, DZ + hz + 0.01)], "wood_light", (0, -1, 0), 0.95, (DZ, DZ + 2))
        if a1 == fa0:       # open end beside the café
            for k in range(3):
                quad(g, [(a1, WO0 - 2.4 + 0.8 * k, DZ), (a1, WO0 - 1.6 + 0.8 * k, DZ), (a1, WO0 - 1.6 + 0.8 * k, DZ + 0.48 * (k + 1)), (a1, WO0 - 2.4 + 0.8 * k, DZ + 0.48 * (k + 1))],
                     "wood_dark", (1, 0, 0), 0.8, (DZ, DZ + 2))
        colbox(a0, a1, WO0 - 2.4, WO0, DZ - 1.0, DZ + 0.9)
        lawn(g, a0, a1, WO0, ST_O1 + 2.7, 5 if a1 < -15 else 3, 9)
        z = lambda o, a: hill_z(o, a)
        quad(g, [(a0, WO0, DZ + 1.4), (a1, WO0, DZ + 1.4), (a1, WO0, LAWN0), (a0, WO0, LAWN0)], "white", (0, -1, 0), 0.95, zr)
    lawn(g, fa0, WA1 - 0.4, WO0 + 0.35, ST_O1 + 2.7, 3, 9)
    lawn(g, WA0 + 0.4, WA1 - 0.4, ST_O1 + 2.7, LAWN_O1, 9, 3)
    a0, a1 = WA0 + 0.4, WA1 - 0.4
    quad(g, [(a0, LAWN_O1, LAWN1), (a1, LAWN_O1, LAWN1), (a1, WO1, LAWN1), (a0, WO1, LAWN1)], "plant", (0, 0, 1), 1.0, (0, 10))
    # the big stair and its solid cheek walls, level round the landing
    n = 22
    for i in range(n):
        oa, ob = ST_O0 + (ST_O1 - ST_O0) * i / n, ST_O0 + (ST_O1 - ST_O0) * (i + 1) / n
        za, zb = DZ + (ST_Z - DZ) * i / n, DZ + (ST_Z - DZ) * (i + 1) / n
        quad(g, [(ST0, oa, za), (ST1, oa, za), (ST1, oa, zb), (ST0, oa, zb)], "stone", (0, -1, 0), 0.72, (0, 10))
        quad(g, [(ST0, oa, zb), (ST1, oa, zb), (ST1, ob, zb), (ST0, ob, zb)], "stone_light", (0, 0, 1), 0.98, (0, 10))
    o_l = ST_O1 + 2.7
    quad(g, [(ST0, ST_O1, ST_Z), (ST1, ST_O1, ST_Z), (ST1, o_l, ST_Z), (ST0, o_l, ST_Z)], "stone_light", (0, 0, 1), 0.95, (0, 10))
    cheek = ((ST_O0 - 0.25, DZ + 0.75), (ST_O1, ST_Z + 0.95), (o_l, ST_Z + 0.95))
    slant_wall(g, ST0 - CHK, CHK, cheek, DZ, -1)
    slant_wall(g, ST1 + CHK, CHK, cheek, DZ, 1)
    # the portal at the head of the stair: white frame, dark doorway, no lettering (ref 01)
    pz = ST_Z + 2.6
    box(g, ST0 - CHK, ST1 + CHK, o_l, o_l + 0.5, LAWN1 - 0.4, pz, "white", 1.0, skip=("bottom",), zr=zr)
    quad(g, [(ST0 + 1.6, o_l - 0.02, ST_Z), (ST1 - 1.6, o_l - 0.02, ST_Z), (ST1 - 1.6, o_l - 0.02, ST_Z + 1.75), (ST0 + 1.6, o_l - 0.02, ST_Z + 1.75)],
         "glass", (0, -1, 0), 0.8, zr)
    for a_h in (ST0 + 0.18, (ST0 + ST1) / 2, ST1 - 0.18):   # handrails with their posts
        g.beam(P(a_h, ST_O0 + 0.4, DZ + 1.15), P(a_h, ST_O1, ST_Z + 0.95), 0.06, 0.06, "metal")
        for i in range(5):
            t = (i + 0.3) / 5
            o = ST_O0 + (ST_O1 - ST_O0) * t
            zf = DZ + (ST_Z - DZ) * t
            g.beam(P(a_h, o, zf), P(a_h, o, zf + 0.97), 0.05, 0.05, "metal")
    colhull([(ST0 - CHK, ST_O0 - 0.25, DZ - 1.0), (ST1 + CHK, ST_O0 - 0.25, DZ - 1.0), (ST0 - CHK, WO0, DZ - 1.0),
             (ST1 + CHK, WO0, DZ - 1.0), (ST0 - CHK, ST_O0 - 0.25, DZ + 0.25), (ST1 + CHK, ST_O0 - 0.25, DZ + 0.25),
             (ST0 - CHK, WO0, DZ + 1.3), (ST1 + CHK, WO0, DZ + 1.3)])
    # planting: shrubs along the crest and the walls, a few slender trees
    r = random.Random(34)
    for a in (-25.2, -22.8, -21.2, -11.6, -9.4, -7.4, -6.2):
        shrub(g, a, 26.4 + r.uniform(-0.6, 0.6), LAWN1 - 0.05, r.uniform(0.42, 0.7))
    for a, o in ((-25.0, 13.2), (-21.3, 11.3), (-12.2, 11.6), (-8.0, 14.0), (-6.4, 19.5), (-24.6, 21.0)):
        shrub(g, a, o, hill_z(o, a) - 0.05, r.uniform(0.35, 0.55), "plant" if o < 12 else "plant_dark")
    for a, o, h in ((-23.4, 17.0, 3.0), (-9.6, 17.6, 3.2), (-22.6, 24.6, 2.6), (-7.2, 24.0, 2.7)):
        thin_tree(g, a, o, hill_z(o, a), h)
    # sea face: the glazed waiting hall towards the pontoon
    zg0, zg1 = DZ + 0.25, 6.4
    quad(g, [(WA1, WO1, zg0), (WA0, WO1, zg0), (WA0, WO1, zg1), (WA1, WO1, zg1)], "glass", (0, 1, 0), 1.0, (zg0, zg1))
    box(g, WA0, WA1, WO1, WO1 + 0.05, DZ, zg0, "metal", 0.8, skip=("bottom", "back"))
    box(g, WA0 - 0.2, WA1 + 0.1, WO1 - 0.2, WO1 + 1.2, 6.4, LAWN1 + 0.3, "white", 1.05, skip=("back",), zr=zr)
    a = WA0
    while a < WA1 - 0.1:
        box(g, a - 0.06, a + 0.06, WO1, WO1 + 0.12, zg0, zg1, "metal_light", 1.0, skip=("bottom", "top", "back"))
        a += 2.5
    box(g, WA0, WA1, WO1, WO1 + 0.1, 3.6, 3.72, "metal_light", 1.0, skip=("back",))
    for a in (-17.0, -12.5):   # hall doors to the boarding strip
        quad(g, [(a - 1.0, WO1 + 0.02, zg0), (a + 1.0, WO1 + 0.02, zg0), (a + 1.0, WO1 + 0.02, 2.6),
                 (a - 1.0, WO1 + 0.02, 2.6)], "shopGlass", (0, 1, 0), 1.0)
    atlas_panel(g, P(-15.75, WO1 + 1.23, 6.95), D(1, 0), 2.6, 1.0, "sehir_blue")
    # Fındıklı side: a low glazed band under the slope and the hall's upper glazing at the sea end
    for o0, o1, z0, z1 in ((15.5, WO1 - 0.4, DZ + 0.35, 2.9), (24.5, WO1 - 0.4, 3.4, 6.0)):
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
    # white fins along the passage wall, the thin rail along the crest and the sea edge (refs 01, 04)
    fin_rail(g, [(WA1 - 0.2, WO1 - 0.2), (WA1 - 0.2, WO0 + 2.0)], lambda a, o: along(WALL_P, o), h=0.75, pitch=0.6)
    railing(g, [(WA0 + 0.6, WO1 - 0.2), (WA1 - 0.6, WO1 - 0.2)], LAWN1 + 0.3, 0.95, "metal_light", 1.8)
    # collision: the hill as two wedges (steep front, flat crest)
    for (o0, z0), (o1, z1) in (((WO0, LAWN0 + 0.3), (17.0, 5.0)), ((17.0, 5.0), (WO1, LAWN1 + 0.6))):
        colhull([(a, o, z) for a in (WA0, WA1) for o, z in ((o0, DZ - 1.0), (o1, DZ - 1.0), (o0, z0), (o1, z1))])
    return zr


# ---------------------------------------------------------------- east wing: the KABATAŞ volume
EA0, EA1, EO0, EO1 = 5.0, 26.5, 8.5, 30.0   # upper volume (cantilevered landwards to EO0)
GF_O0 = 13.5                                 # ground-floor glass line under the cantilever
UZ0, UZ1 = 4.6, 12.0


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
        ow = 11.5 if side < 0 else 20.75       # the Beşiktaş side keeps a solid panel for its lettering
        flutes(g, EO0, ow, a_face, side, wz0, wz1, along_o=True)
        quad(g, [(a_face + side * 0.02, ow if side < 0 else EO1, wz0),
                 (a_face + side * 0.02, EO1 if side < 0 else ow, wz0),
                 (a_face + side * 0.02, EO1 if side < 0 else ow, wz1),
                 (a_face + side * 0.02, ow if side < 0 else EO1, wz1)], "glass", (side, 0, 0), 1.05, (wz0, wz1))
        for o in [11.5 + k * 1.85 for k in range(0 if side < 0 else 5, 11)]:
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
    letters(g, "KABATAŞ", P(18.15, face_o, 9.75), right, 3.1, 0.34, size_w=15.4)
    letters(g, "TRANSFER MERKEZİ", P(18.15, face_o, 7.4), right, 0.98, 0.16, size_w=15.2, font=FONT_BOLD)
    letters(g, "2025", P(11.9, face_o, 6.3), right, 0.5, 0.1, font=FONT_BOLD)
    for off, sh in ((0.14, 1.0), (0.1, 0.45)):
        atlas_panel(g, P(8.6, face_o - off, 10.15), right, 2.7, 2.7, "ibb", shade=sh)
        atlas_panel(g, P(7.75, face_o - off, 7.15), right, 4.9, 1.88, "sehir_blue", shade=sh)
    # the name again on the Beşiktaş side: what the lane from Beşiktaş towards Karaköy sees first
    letters(g, "KABATAŞ", P(EA1 + 0.13, 14.7, 8.55), D(0, -1), 2.35, 0.26, size_w=11.4)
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
        za = along(WALL_P, o) + 0.55
        zb = 7.6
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
    for a in (-8.75, -5.65):
        umbrella(g, a, 8.45, DZ)
        colbox(a - 0.5, a + 0.5, 8.0, 8.9, DZ - 1.0, DZ + 0.8)
    # bollards across the stem mouth (keep cars off the crowd strip)
    for i in range(7):
        bollard(g, -6.0 + i * 2.0, -0.6, 0.2)
    # square lamps on the pier square and on the platform corners
    lamp_square(g, -21.0, -6.8, 0.2)       # clear of the letters from the pickup, the plaza and the two lanes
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
    ta, to, tz = -26.5, -21.6, 0.15       # right of the hill from the pickup, out of every view of the letters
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
    life.simit_cart(g, life.Fr(*P(-7.4, -3.6, 0.2), *D(0.3, -1.0)[:2]), RND)
    colbox(-8.4, -6.4, -4.4, -2.9, -0.8, 1.6)
    # low planting beds with grasses where the plaza trees hid the terminal (ref 01's bed), a long bench at each
    r = random.Random(12)
    for a, o in ((-9.8, -15.4), (8.4, -13.8)):
        box(g, a - 2.4, a + 2.4, o - 0.95, o + 0.95, 0.12, 0.52, "stone", 0.95, skip=("bottom",))
        quad(g, [(a - 2.25, o - 0.8, 0.54), (a + 2.25, o - 0.8, 0.54), (a + 2.25, o + 0.8, 0.54), (a - 2.25, o + 0.8, 0.54)], "plant_dark", (0, 0, 1), 0.8)
        for i in range(30):                    # tufts of long grass: a fan of three blades each
            x, y, h = a + r.uniform(-2.0, 2.0), o + r.uniform(-0.55, 0.55), r.uniform(0.5, 0.95)
            t = r.uniform(0, math.pi)
            for q in range(3):
                q_ = t + q * 1.05
                dx, dy, lean = math.cos(q_), math.sin(q_), r.uniform(0.1, 0.32)
                face2(g, [P(x - dx * 0.05, y - dy * 0.05, 0.54), P(x + dx * 0.05, y + dy * 0.05, 0.54), P(x + dx * lean, y + dy * lean, 0.54 + h)],
                      ("plant", "plant_dark", "khaki", "plant")[(i + q) % 4], D(-dy, dx))
        colbox(a - 2.4, a + 2.4, o - 0.95, o + 0.95, -0.8, 0.52)
        Fb = life.Fr(*P(a, o - 1.75, 0.15), *D(0, -1)[:2])
        life.bench(g, Fb, 3.6, "wood_dark")
        colbox(a - 1.8, a + 1.8, o - 2.0, o - 1.5, -0.8, 0.6)
        for q in (-1.1, 0.7):
            life.person(g, Fb.sub(q, 0.0), r, "sit", seg=5)
    # people: on the lawn, the terraces, the stair, under the cantilever, at the pontoon (out of the crowd strip)
    for a, o, sh in ((-23.6, 14.6, "blue"), (-22.4, 14.9, "white"), (-11.4, 15.8, "red"), (-10.2, 16.0, "yellow"), (-8.4, 21.0, "teal_dark")):
        person(g, a, o, hill_z(o, a) - 0.36, 0.2, -1.0, sh, "sit")
    for a, k, sh in ((-25.3, 1, None), (-22.6, 0, None), (-21.4, 0, None), (-12.6, 1, None), (-11.4, 0, None)):
        person(g, a, WO0 - 2.4 + 0.8 * k + 0.12, DZ + 0.48 * (k + 1) - 0.45, 0, -1.0, sh, "sit")
    for a, i, d, kw in ((-18.4, 5, 1, dict(carry="bag")), (-15.0, 9, -1, dict(hat="scarf")), (-17.2, 14, 1, {}), (-15.8, 17, -1, {})):
        oo = ST_O0 + (ST_O1 - ST_O0) * (i + 0.5) / 22
        person(g, a, oo, DZ + (ST_Z - DZ) * (i + 1) / 22, 0, d, None, "stand", **kw)
    for a, o, fa, fo, pose, kw in ((18.0, 10.5, 0.4, -1, "stand", dict(carry="bag")), (20.5, 11.8, -1, 0.2, "stand", dict(hat="scarf", skirt=True, legs="oxblood")),
                                   (15.6, 11.4, 0, 1, "walk", {}), (24.6, 9.6, 0.2, -1, "wave", {}), (-18.0, 36.2, 0, 1, "stand", {}),
                                   (11.0, 36.5, 0.3, 1, "stand", {}), (12.0, 36.2, -0.5, 1, "stand", dict(hat="scarf")), (-13.6, 36.0, 0.6, 1, "walk", dict(carry="bag"))):
        person(g, a, o, DZ, fa, fo, None, pose, **kw)


# ---------------------------------------------------------------- the vapur
def vapur(g):
    """A Şehir Hatları vapur of the Beykoz type (refs 06, 07; vapur.py) moored along the pontoon, bow towards Beşiktaş,
    the Turkish ensign at the stern."""
    L2, B2 = 33.0, 6.5
    ship = V12.build(g, P(-3.0, 45.0, WZ), (F.u.x, F.u.y), L2, B2, SLOT, RECT["name"], "big", people=14, seed=6)
    V = ship["V"]
    a, b = Vector(V(-32.2, 0, 6.8)), Vector(V(-33.6, 0, 11.6))
    g.beam(tuple(a), tuple(b), 0.08, 0.08, "white")
    w, h = 2.7, 1.8
    top = b - Vector((0, 0, 0.1))
    u = -F.u
    lm_lib.lm_quad(g, [tuple(top + u * (w if k in (1, 2) else 0.05) - Vector((0, 0, h if k < 2 else 0.0))) for k in range(4)], 5, (388, 4, 120, 80), 1.05, True)
    # collision: the hull
    colbox(-3.0 - L2, -3.0 + L2, 45.0 - B2, 45.0 + B2, -3.0, 4.0)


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
    rect = lambda a0, a1, o0, o1: [list(XY(a0, o0)), list(XY(a1, o0)), list(XY(a1, o1)), list(XY(a0, o1))]
    patch = {
        "replace": ["lm_kabatas_iskele", "lm_kabatas_iskele_head", "lm_kabatas_iskele_pier", "lm_kabatas_iskele_vapur"],
        "col_clear": [[list(p) for p in old_col]],
        "bld_clear": [[list(XY(-5.9, -3.2)), list(XY(5.9, -3.2)), list(XY(5.9, 1.0)), list(XY(-5.9, 1.0))],
                      [list(p) for p in [XY(-29.0, 1.2), XY(29.0, 1.2), XY(29.0, 60.0), XY(-29.0, 60.0)]]],
        "far_clear": [],
        "dress_clear": [
            # plaza trees between the road and the KABATAŞ letters: from the pickup and from the lane towards Karaköy
            {"poly": rect(-13.0, 10.5, -28.0, -11.0), "kinds": ["K_tree"]},
            {"poly": rect(29.0, 39.0, -33.5, -15.0), "kinds": ["K_tree"]},
            {"poly": rect(43.0, 58.0, -37.5, -26.0), "kinds": ["K_tree"]},
            {"poly": rect(63.0, 69.5, -52.0, -36.0), "kinds": ["K_tree"]},
            {"poly": rect(-35.0, -28.0, -23.0, 1.5), "kinds": ["K_tree"]},
            # the quay railing piece that ran into the platform's west end
            {"poly": rect(-31.5, -28.0, 5.0, 10.0), "kinds": ["K_quay_rail"]},
        ],
        "spots": {"kabatas_iskele": list(XY(0.0, 20.0))},
    }
    lm_lib.save(GROUP, patch)
    print("KABATAS_OK tris", tris, "col pieces", len(COL.f) // 6, "objects", [o.name for o in vis.objects])


main()
