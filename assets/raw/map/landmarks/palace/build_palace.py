# Dolmabahçe Sarayı front (landmark group "palace"): the ornate street wall along Dolmabahçe / Beşiktaş Cd, the two
# monumental gates with their forecourts (Saltanat Kapısı: single arch, tuğra crest, guards in glass booths, corner
# pavilions; Hazine Kapısı: three arches, tuğra + inscription crest, the visitors' entrance with flags and lamps), the
# gardens (Has Bahçe with the swan fountain), the palace itself (Selamlık, the Muayede hall with its dome, Harem; the
# long white sea facade) and the marble sea fence with its gates. Replaces lm_palace, lm_palace_wall, lm_palace_trees.
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 \
#       -P assets/raw/map/landmarks/palace/build_palace.py
# Writes palace.blend (LM_VIS / LM_COL / LM_FAR) + patch.json next to this file. Atlas slot 7 comes from
# make_atlas.py (RECTS there is the pixel contract, parsed below).
# Layout: everything is placed in two frames. The ROAD frame follows the city.json centreline of Dolmabahçe Cd +
# Beşiktaş Cd (nodes 2..7); the street wall's road face runs 10.95 m off it (sidewalk edge at 10.5). The COAST frame
# (a along the quay from (-295, -213), d inland) holds the palace, whose sea facade stands 19 m inland, the marble
# sea fence at 12.5 m (the public promenade along the quay stays open).
import ast
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from lm_lib import G, Col  # noqa: E402

GROUP, SLOT = "palace", 7
Z0 = 0.15            # land level in the grounds (sidewalk top too)
OFF = 10.95          # street wall road face, metres from the road centreline
rng = random.Random(1856)


def load_rects():
    src = open(os.path.join(HERE, "make_atlas.py"), encoding="utf-8").read()
    i = src.index("RECTS = {")
    j = src.index("}", i)
    return ast.literal_eval(src[i + len("RECTS = "):j + 1])


RECTS = load_rects()


# ---------------------------------------------------------------- frames
class Fm:
    """Local frame: A along t, O along the left normal of t, z up from Z0 (+ zb)."""

    def __init__(s, origin, t, zb=0.0):
        s.o = Vector((origin[0], origin[1]))
        s.t = Vector((t[0], t[1])).normalized()
        s.n = Vector((-s.t.y, s.t.x))
        s.zb = zb

    def p(s, A, O, z=0.0):
        q = s.o + s.t * A + s.n * O
        return (q.x, q.y, Z0 + s.zb + z)

    def v(s, dA, dO, dz=0.0):
        q = s.t * dA + s.n * dO
        return (q.x, q.y, dz)

    def sub(s, A, O, rot=0.0, zb=None):
        """Child frame at local (A, O), turned rot radians counter-clockwise."""
        c, sn = math.cos(rot), math.sin(rot)
        t = s.t * c + s.n * sn
        return Fm(s.p(A, O)[:2], t, s.zb if zb is None else zb)

    def flip(s, O=0.0):
        """Same plane seen from the other side: origin at (0, O), A and O reversed."""
        q = s.p(0, O)
        return Fm(q[:2], -s.t, s.zb)


# ---------------------------------------------------------------- primitives on frames
def box(g, F, A0, A1, O0, O1, z0, z1, sw, shade=1.0, zr=None, skip=("bot",)):
    P = F.p
    zr = zr or (Z0 + F.zb + z0, Z0 + F.zb + z1)
    faces = {
        "+O": ([P(A0, O1, z0), P(A1, O1, z0), P(A1, O1, z1), P(A0, O1, z1)], F.v(0, 1)),
        "-O": ([P(A0, O0, z0), P(A1, O0, z0), P(A1, O0, z1), P(A0, O0, z1)], F.v(0, -1)),
        "-A": ([P(A0, O0, z0), P(A0, O1, z0), P(A0, O1, z1), P(A0, O0, z1)], F.v(-1, 0)),
        "+A": ([P(A1, O0, z0), P(A1, O1, z0), P(A1, O1, z1), P(A1, O0, z1)], F.v(1, 0)),
        "top": ([P(A0, O0, z1), P(A1, O0, z1), P(A1, O1, z1), P(A0, O1, z1)], (0, 0, 1)),
        "bot": ([P(A0, O0, z0), P(A1, O0, z0), P(A1, O1, z0), P(A0, O1, z0)], (0, 0, -1)),
    }
    for k, (pts, n) in faces.items():
        if k not in skip:
            g.face(pts, sw, n, zr, shade)


def quadO(g, F, A0, A1, z0, z1, O, sw, facing=1, shade=1.0, zr=None):
    g.face([F.p(A0, O, z0), F.p(A1, O, z0), F.p(A1, O, z1), F.p(A0, O, z1)], sw, F.v(0, facing), zr, shade)


def polyO(g, F, pts, O, sw, facing=1, shade=1.0, zr=None):
    g.face([F.p(a, O, z) for a, z in pts], sw, F.v(0, facing), zr, shade)


def flat(g, pts3, sw, shade=1.0, up=True):
    g.face([tuple(p) for p in pts3], sw, (0, 0, 1 if up else -1), None, shade)


def cyl(g, F, A, O, z0, z1, r, seg, sw, r1=None, smooth=True, shade=1.0, zr=None, caps=True, rot=0.0):
    c = F.p(A, O)
    r1 = r if r1 is None else r1
    zb = Z0 + F.zb
    ring = lambda rr, z: [(c[0] + rr * math.cos(rot + 2 * math.pi * i / seg), c[1] + rr * math.sin(rot + 2 * math.pi * i / seg), zb + z)
                          for i in range(seg)]
    r0, rr1 = ring(r, z0), ring(r1, z1)
    zr = zr or (zb + z0, zb + z1)
    for i in range(seg):
        j = (i + 1) % seg
        pts = [r0[i], r0[j], rr1[j], rr1[i]]
        m = 2 * math.pi * (i + 0.5) / seg + rot
        g.face(pts, sw, (math.cos(m), math.sin(m), (r - r1) / max(1e-6, z1 - z0)), zr, shade, smooth)
    if caps:
        g.face(rr1, sw, (0, 0, 1), zr, shade)


def lathe(g, F, A, O, prof, seg, sw, smooth=True, shade=1.0, rot=0.0, zr=None):
    """Surface of revolution through local (A, O); prof = [(r, z)] bottom to top (r = 0 closes a pole)."""
    c = F.p(A, O)
    zb = Z0 + F.zb
    zs = [z for _, z in prof]
    zr = zr or (zb + min(zs), zb + max(zs))
    ang = [rot + 2 * math.pi * i / seg for i in range(seg)]
    for (ra, za), (rb, zb_) in zip(prof, prof[1:]):
        dr, dz = rb - ra, zb_ - za
        nr, nz = dz, -dr          # outward normal in (r, z)
        for i in range(seg):
            a0, a1 = ang[i], ang[(i + 1) % seg]
            am = a0 + math.pi / seg
            P = lambda r, z, a: (c[0] + r * math.cos(a), c[1] + r * math.sin(a), zb + z)
            if ra < 1e-6 and rb < 1e-6:
                continue
            if ra < 1e-6:
                pts = [P(0, za, 0), P(rb, zb_, a0), P(rb, zb_, a1)]
            elif rb < 1e-6:
                pts = [P(ra, za, a0), P(ra, za, a1), P(0, zb_, 0)]
            else:
                pts = [P(ra, za, a0), P(ra, za, a1), P(rb, zb_, a1), P(rb, zb_, a0)]
            g.face(pts, sw, (math.cos(am) * nr, math.sin(am) * nr, nz), zr, shade, smooth)


def lmq(g, pts, rect, shade=1.0, two=False, smooth=False):
    """Atlas quad (bl, br, tr, tl) from a pixel rect of slot 7. two=True adds a back face 1.2 cm behind: to_mesh merges
    coincident vertices (an exactly reversed copy would be dropped) and the game draws M_lm front faces only."""
    x, y, w, h = rect
    uvs = [lm_lib.lm_uv(SLOT, x, y + h), lm_lib.lm_uv(SLOT, x + w, y + h), lm_lib.lm_uv(SLOT, x + w, y), lm_lib.lm_uv(SLOT, x, y)]
    pts = [tuple(p) for p in pts]
    cols = [g._col(p, shade) for p in pts]
    g._push(pts, uvs, cols, lm_lib.SLOT_M_LM, smooth)
    if two:
        v = [Vector(p) for p in pts]
        n = (v[1] - v[0]).cross(v[3] - v[0]).normalized()
        back = [tuple(q - n * 0.012) for q in v]
        g._push(back[::-1], uvs[::-1], [g._col(p, shade * 0.85) for p in back[::-1]], lm_lib.SLOT_M_LM, smooth)


def atlasO(g, F, A0, A1, z0, z1, O, key, facing=1, two=False, flip_u=False, shade=1.0):
    """Atlas picture on a vertical plane O = const, facing +O (facing=1) or -O; flip_u mirrors it (and shows it from
    both sides)."""
    # (bl, br, tr, tl) with 'left' as seen by the viewer on the facing side
    if facing > 0:
        bl, br = F.p(A1, O, z0), F.p(A0, O, z0)
        tr, tl = F.p(A0, O, z1), F.p(A1, O, z1)
    else:
        bl, br = F.p(A0, O, z0), F.p(A1, O, z0)
        tr, tl = F.p(A1, O, z1), F.p(A0, O, z1)
    if flip_u:
        lmq(g, [br, bl, tl, tr], RECTS[key], shade, two=True)
        return
    lmq(g, [bl, br, tr, tl], RECTS[key], shade, two)


def crown_card(g, F, A, w, zb, O, facing=1):
    """Carved crown cut-out (scroll pediment, volutes, wreath, shell, flame) w wide standing at zb; returns the height
    and the z of its oval's centre."""
    x, y, rw, rh = RECTS["crown"]
    h = w * rh / rw
    atlasO(g, F, A - w / 2, A + w / 2, zb, zb + h, O, "crown", facing)
    return h, zb + h * 0.47


def atlas_pts(g, pts, key, two=False, shade=1.0):
    lmq(g, pts, RECTS[key], shade, two)


def arch_pts(ac, R, spring, seg, a_from=math.pi, a_to=0.0):
    return [(ac + R * math.cos(a_from + (a_to - a_from) * i / seg), spring + R * math.sin(a_from + (a_to - a_from) * i / seg))
            for i in range(seg + 1)]


def arch_wall(g, F, A0, A1, z0, ztop, O, ac, R, spring, sw, facing=1, seg=10, shade=1.0, zr=None):
    """Wall face A0..A1 x z0..ztop at O with a round-headed opening (centre ac, radius R, spring height)."""
    quadO(g, F, A0, ac - R, z0, ztop, O, sw, facing, shade, zr)
    quadO(g, F, ac + R, A1, z0, ztop, O, sw, facing, shade, zr)
    pts = arch_pts(ac, R, spring, seg)
    for (a, z), (b, w) in zip(pts, pts[1:]):
        polyO(g, F, [(a, z), (b, w), (b, ztop), (a, ztop)], O, sw, facing, shade, zr)


def arch_soffit(g, F, ac, R, spring, z0, O0, O1, sw, seg=10, shade=0.85, zr=None):
    """Jambs and intrados of a round-headed opening through O0..O1."""
    pts = arch_pts(ac, R, spring, seg)
    for (a, z), (b, w) in zip(pts, pts[1:]):
        mid = ((a + b) / 2 - ac, (z + w) / 2 - spring)
        n = F.v(-mid[0], 0, -mid[1])
        g.face([F.p(a, O0, z), F.p(b, O0, w), F.p(b, O1, w), F.p(a, O1, z)], sw, n, zr, shade)
    for s in (-1, 1):
        a = ac + s * R
        g.face([F.p(a, O0, z0), F.p(a, O1, z0), F.p(a, O1, spring), F.p(a, O0, spring)], sw, F.v(-s, 0), zr, shade)


def arch_band(g, F, ac, R0, R1, spring, O, sw, facing=1, seg=10, shade=1.0, zr=None):
    p0, p1 = arch_pts(ac, R0, spring, seg), arch_pts(ac, R1, spring, seg)
    for i in range(seg):
        polyO(g, F, [p0[i], p0[i + 1], p1[i + 1], p1[i]], O, sw, facing, shade, zr)


def arch_glass(g, F, ac, w, z0, z1, O, sw, facing=1, seg=6, shade=1.0, zr=None):
    """Round-headed window pane: rectangle up to z1 - w/2, half-disc above."""
    R = w / 2
    spring = z1 - R
    pts = [(ac - R, z0), (ac + R, z0)] + arch_pts(ac, R, spring, seg, 0.0, math.pi)
    polyO(g, F, pts, O, sw, facing, shade, zr)


def urn(g, F, A, O, z, s=1.0, seg=6, sw="white"):
    prof = [(0.17, 0), (0.27, 0.12), (0.3, 0.38), (0.19, 0.58), (0.11, 0.66), (0.15, 0.78), (0.0, 1.05)]
    lathe(g, F, A, O, [(r * s, z + h * s) for r, h in prof], seg, sw, True)


def finial(g, F, A, O, z, s=1.0, seg=6, sw="white"):
    prof = [(0.3, 0), (0.34, 0.18), (0.2, 0.3), (0.28, 0.55), (0.12, 0.85), (0.16, 1.0), (0.0, 1.45)]
    lathe(g, F, A, O, [(r * s, z + h * s) for r, h in prof], seg, sw, True)


def card_tree(g, x, y, h, w, shade=1.0, trunk_sw="wood_dark"):
    z = Z0
    tr = 0.16 * w / 6 + 0.08
    F = Fm((x, y), (1, 0))
    cyl(g, F, 0, 0, -0.2, h * 0.42, tr, 5, trunk_sw, r1=tr * 0.7, smooth=False, caps=False)
    a0 = rng.uniform(0, math.pi)
    for k in range(3):
        a = a0 + k * math.pi / 3
        d = (math.cos(a), math.sin(a))
        z0, z1 = z + h * 0.24, z + h
        pts = [(x - d[0] * w / 2, y - d[1] * w / 2, z0), (x + d[0] * w / 2, y + d[1] * w / 2, z0),
               (x + d[0] * w / 2, y + d[1] * w / 2, z1), (x - d[0] * w / 2, y - d[1] * w / 2, z1)]
        g.card(pts, "tree", (-d[1], d[0], 0), shade=shade)


def palm(g, x, y, h, shade=1.0):
    F = Fm((x, y), (1, 0))
    cyl(g, F, 0, 0, -0.2, h, 0.22, 6, "wood_mid", r1=0.17, smooth=True, caps=False)
    w = 5.2
    a0 = rng.uniform(0, math.pi)
    for k in range(2):
        a = a0 + k * math.pi / 2
        d = (math.cos(a), math.sin(a))
        z0, z1 = Z0 + h - 2.6, Z0 + h + 2.6
        pts = [(x - d[0] * w / 2, y - d[1] * w / 2, z0), (x + d[0] * w / 2, y + d[1] * w / 2, z0),
               (x + d[0] * w / 2, y + d[1] * w / 2, z1), (x - d[0] * w / 2, y - d[1] * w / 2, z1)]
        atlas_pts(g, pts, "palm", two=True, shade=shade)


# ---------------------------------------------------------------- road, wall line, coast frame
def edge_pts(pairs):
    city = json.load(open(lm_lib.CITY_JSON, encoding="utf-8"))
    pts = []
    for a, b in pairs:
        e = next(e for e in city["edges"] if e["a"] == a and e["b"] == b)
        for p in e["pts"]:
            q = Vector((p[0], -p[2]))
            if not pts or (q - pts[-1]).length > 0.01:
                pts.append(q)
    return pts


class Line:
    def __init__(s, pts):
        s.p = [Vector(p) for p in pts]
        s.cum = [0.0]
        for a, b in zip(s.p, s.p[1:]):
            s.cum.append(s.cum[-1] + (b - a).length)
        s.L = s.cum[-1]

    def at(s, st):
        st = min(max(st, 0.0), s.L)
        for i in range(len(s.p) - 1):
            if st <= s.cum[i + 1] or i == len(s.p) - 2:
                a, b = s.p[i], s.p[i + 1]
                t = (st - s.cum[i]) / max(1e-9, s.cum[i + 1] - s.cum[i])
                return a.lerp(b, t), (b - a).normalized()

    def nearest(s, q):
        q = Vector((q[0], q[1]))
        best = 1e9
        for a, b in zip(s.p, s.p[1:]):
            ab = b - a
            t = max(0.0, min(1.0, (q - a).dot(ab) / max(1e-9, ab.dot(ab))))
            best = min(best, (q - (a + ab * t)).length)
        return best


ROAD = Line(edge_pts([(2, 3), (3, 4), (4, 5), (5, 6), (6, 7)]))     # Dolmabahçe Cd + Beşiktaş Cd, 16 m
EAST = Line(edge_pts([(7, 20)]))                                     # Hayrettin İskelesi Sk, 10 m
OFF_E = 7.95


def road_frame(st):
    """Frame on the street wall's road face at road station st: A along the road (NE), O toward the road."""
    p, t = ROAD.at(st)
    return Fm(p + Vector((t.y, -t.x)) * OFF, t)


def offset_line(line, off, step=0.5):
    """Points off the right-hand (sea) side of a road centreline, dropping those that come closer than the kerb
    offset to either road (inner bends, the corner at node 7)."""
    out = []
    st = 0.0
    while st <= line.L + 1e-6:
        p, _ = line.at(st)
        p1, _ = line.at(st - 0.5)
        p2, _ = line.at(st + 0.5)
        tt = (p2 - p1).normalized()
        q = p + Vector((tt.y, -tt.x)) * off
        if ROAD.nearest(q) > OFF - 0.08 and EAST.nearest(q) > OFF_E - 0.08:
            out.append(q)
        st += step
    return out


def isect(a0, a1, b0, b1):
    da, db = a1 - a0, b1 - b0
    den = da.x * db.y - da.y * db.x
    t = ((b0.x - a0.x) * db.y - (b0.y - a0.y) * db.x) / den
    return a0 + da * t


C0 = Vector((-295.0, -213.0))
CU = Vector((245.0, 91.0)).normalized()
CM = Vector((-CU.y, CU.x))


def cf(a, d):
    q = C0 + CU * a + CM * d
    return (q.x, q.y)


def coast_frame(a, d, facing_sea=True):
    """Frame on a facade line d = const: facing the sea (+O = -d) or the land (+O = +d)."""
    if facing_sea:
        return Fm(cf(a, d), -CU)     # t = -CU -> left normal = -CM (toward the sea)
    return Fm(cf(a, d), CU)          # left normal = +CM (inland)


# ---------------------------------------------------------------- output collections
VIS = COLC = FAR = None
COLS_BY = {}
COLS = None
BLD_CLEAR = []
TRIS = {}


def use_col(spot):
    global COLS
    COLS = COLS_BY.setdefault(spot, Col())


def emit(g, name):
    me = lm_lib.to_mesh(g, name)
    lm_lib.add_mesh(VIS, name, me)
    TRIS[name] = g.tris()


def col_box(F, A0, A1, O0, O1, z0=-0.6, z1=4.0):
    ring = [F.p(A0, O0)[:2], F.p(A1, O0)[:2], F.p(A1, O1)[:2], F.p(A0, O1)[:2]]
    COLS.prism(ring, Z0 + z0, Z0 + z1)


# ---------------------------------------------------------------- street wall bays
WALL_H = dict(plinth=0.7, body=5.0, cornice=5.45, rail0=5.7, rail1=6.35, top=6.5, ped=6.75)


def wall_bay(g, F, L, ped_urn=True, roundel_back=True, rusticate=True, zr=None):
    """One bay of the palace's street wall on frame F: A 0..L along the wall, road face at O = 0, body behind."""
    h = WALL_H
    zr = zr or (Z0, Z0 + 7.0)
    box(g, F, -0.02, L + 0.02, -0.92, 0.12, -0.3, h["plinth"], "stone", 0.9, zr, skip=("bot", "-A", "+A"))
    box(g, F, -0.02, L + 0.02, -0.8, 0.0, h["plinth"], h["body"], "trim", 0.98, zr, skip=("bot", "top", "-A", "+A"))
    if rusticate:
        for z in (1.3, 1.95, 2.6):
            quadO(g, F, 0.35, L - 0.35, z, z + 0.06, 0.02, "stone", 1, 0.82, zr)
    if L > 3.0:
        atlasO(g, F, L / 2 - 0.72, L / 2 + 0.72, 2.95, 4.39, 0.012, "rosette", 1)
        if roundel_back:
            atlasO(g, F, L / 2 - 0.72, L / 2 + 0.72, 2.95, 4.39, -0.812, "rosette", -1)
    # frieze band + cornice
    quadO(g, F, 0.0, L, h["body"] - 0.42, h["body"] - 0.36, 0.008, "stone_light", 1, 0.85, zr)
    box(g, F, -0.06, L + 0.06, -1.0, 0.3, h["body"], h["cornice"], "white", 1.02, zr, skip=("-A", "+A"))
    # balustrade: base rail, pierced marble panel, top rail
    box(g, F, -0.02, L + 0.02, -0.62, -0.18, h["cornice"], h["rail0"], "white", 1.0, zr, skip=("bot", "-A", "+A"))
    if L > 1.0:
        a0, a1 = 0.36, L - 0.36
        # one lattice repeat per ~4.4 m (the image holds ~9 cells)
        n = max(1, round((a1 - a0) / 4.4))
        for k in range(n):
            b0 = a0 + (a1 - a0) * k / n
            b1 = a0 + (a1 - a0) * (k + 1) / n
            atlasO(g, F, b0, b1, h["rail0"], h["rail1"], -0.4, "lattice", 1, two=True)
    box(g, F, -0.02, L + 0.02, -0.66, -0.14, h["rail1"], h["top"], "white", 1.02, zr, skip=("bot", "-A", "+A"))


def wall_pier(g, F, A, urn_on=True, zr=None):
    """Paired pilasters on the road face + the parapet pedestal (and an urn) at wall station A."""
    h = WALL_H
    zr = zr or (Z0, Z0 + 7.0)
    for a0, a1 in ((A - 0.46, A - 0.12), (A + 0.12, A + 0.46)):
        box(g, F, a0, a1, 0.0, 0.2, h["plinth"], h["body"] - 0.45, "white", 1.04, zr, skip=("bot", "top", "-O"))
    box(g, F, A - 0.55, A + 0.55, 0.0, 0.28, h["body"] - 0.45, h["body"], "white", 1.08, zr, skip=("bot", "-O"))
    box(g, F, A - 0.36, A + 0.36, -0.76, -0.04, h["cornice"], h["ped"], "white", 1.02, zr, skip=("bot",))
    box(g, F, A - 0.43, A + 0.43, -0.83, 0.03, h["ped"], h["ped"] + 0.1, "stone_light", 1.05, zr, skip=("bot",))
    if urn_on:
        urn(g, F, A, -0.4, h["ped"] + 0.1, 1.0, 6)


def run_wall(g, pts, F_of, urn_every=2, start_pier=True, end_pier=True, back=False, sag=0.06):
    """Wall along a polyline of road-face points (list of 2D Vectors, wall body on the right of the direction of
    travel... i.e. the frame's -O side). Bays break where the line bends or every <= 5.6 m."""
    # greedy chords with <= 6 cm sagitta and <= 5.6 m length
    br = [0]
    i = 0
    while i < len(pts) - 1:
        j = i + 1
        best = j
        while j < len(pts):
            a, b = pts[i], pts[j]
            L = (b - a).length
            if L > 5.6:
                break
            ok = True
            ab = (b - a).normalized() if L > 1e-6 else Vector((1, 0))
            for k in range(i + 1, j):
                v = pts[k] - a
                if abs(v.x * ab.y - v.y * ab.x) > sag:
                    ok = False
                    break
            if not ok:
                break
            best = j
            j += 1
        br.append(best)
        i = best
    chords = [(pts[a], pts[b]) for a, b in zip(br, br[1:]) if (pts[b] - pts[a]).length > 0.2]
    for k, (a, b) in enumerate(chords):
        F = F_of(a, b)
        L = (b - a).length
        wall_bay(g, F, L, roundel_back=back)
        if k > 0 or start_pier:
            wall_pier(g, F, 0.0, urn_on=(k % urn_every == 0))
        col_box(F, -0.05, L + 0.05, -0.85, 0.15, -0.6, 4.2)
    if chords and end_pier:
        a, b = chords[-1]
        F = F_of(a, b)
        wall_pier(g, F, (b - a).length, urn_on=True)
    return chords


def left_frame(a, b):
    """Frame from a to b with +O on the left of travel (for the street wall: toward the road)."""
    return Fm(a, b - a)


def end_cap(g, F, A, sign, zr=None):
    """Close a wall end at station A (sign -1: the end faces -A)."""
    h = WALL_H
    zr = zr or (Z0, Z0 + 7.0)
    box(g, F, A - 0.45, A + 0.45, -1.0, 0.25, -0.3, h["top"] + 0.2, "white", 1.0, zr, skip=("bot",))
    urn(g, F, A, -0.38, h["top"] + 0.2, 1.1, 6)


# ---------------------------------------------------------------- gates
def column(g, F, A, O, r, z0, z1, zr, sw="white", seg=10):
    """Corinthian column (caller builds the pedestal): moulded base, fluted shaft (atlas), capital with painted acanthus
    and volutes on four faces, abacus."""
    lathe(g, F, A, O, [(r * 1.28, z0), (r * 1.28, z0 + 0.12), (r * 1.1, z0 + 0.3), (r, z0 + 0.36)], seg, "white", True, 1.0, zr=zr)
    c = F.p(A, O)
    za, zb = z0 + 0.36, z1 - 0.85
    x, y, w, h = RECTS["flutes"]
    ring = lambda rr, z: [(c[0] + rr * math.cos(2 * math.pi * i / seg), c[1] + rr * math.sin(2 * math.pi * i / seg), c[2] + z)
                          for i in range(seg)]
    r0, r1 = ring(r, za), ring(r * 0.9, zb)
    for i in range(seg):
        j = (i + 1) % seg
        u = (i % 4) * w / 4
        lmq(g, [r0[i], r0[j], r1[j], r1[i]], (x + u + 1, y, w / 4 - 2, h), 1.0, smooth=True)
    lathe(g, F, A, O, [(r * 0.9, z1 - 0.85), (r * 1.05, z1 - 0.5), (r * 1.22, z1 - 0.12)], seg, "stone_light", True, 0.95, zr=zr)
    q = r * 1.3
    for Fx in (F.sub(A, O + q), F.sub(A + q, O, -math.pi / 2), F.sub(A, O - q, math.pi), F.sub(A - q, O, math.pi / 2)):
        atlasO(g, Fx, -q, q, z1 - 0.95, z1 - 0.1, 0.0, "capital", 1)
    box(g, F, A - r * 1.42, A + r * 1.42, O - r * 1.42, O + r * 1.42, z1 - 0.12, z1, "white", 1.08, zr)


def openings_wall(g, F, A0, A1, z0, ztop, O, ops, sw, facing=1, shade=1.0, zr=None, seg=10):
    """Wall face with several round-headed openings ops = [(ac, R, spring)] (sorted, non-overlapping)."""
    a = A0
    for ac, R, spring in sorted(ops):
        if ac - R > a + 1e-4:
            quadO(g, F, a, ac - R, z0, ztop, O, sw, facing, shade, zr)
        pts = arch_pts(ac, R, spring, seg)
        for (p, z), (q, w) in zip(pts, pts[1:]):
            polyO(g, F, [(p, z), (q, w), (q, ztop), (p, ztop)], O, sw, facing, shade, zr)
        a = ac + R
    if A1 > a + 1e-4:
        quadO(g, F, a, A1, z0, ztop, O, sw, facing, shade, zr)


GATES = {
    "saltanat": dict(W=10.35, D=3.4, R=2.7, spring=5.9,
                     cols=[(-9.62, 0.42), (-8.42, 0.42), (-4.75, 0.45), (4.75, 0.45), (8.42, 0.42), (9.62, 0.42)],
                     blind=[]),
    "hazine": dict(W=12.7, D=3.4, R=2.6, spring=6.3,
                   cols=[(-12.1, 0.42), (-4.95, 0.44), (-3.72, 0.44), (3.72, 0.44), (4.95, 0.44), (12.1, 0.42)],
                   blind=[(-8.5, 1.8, 5.1), (8.5, 1.8, 5.1)]),
}
ZC = dict(ped=1.5, cap=9.7, arch2=10.2, frieze=10.95, cornice=11.6)


def gate_face(g, F, spec, kind, side, zr):
    """Columns, panels, archivolt and iron leaves of one face of a gate block (F: the face plane at O = 0)."""
    W, R, spring = spec["W"], spec["R"], spec["spring"]
    for A, r in spec["cols"]:
        Oc = r + 0.24
        box(g, F, A - r - 0.22, A + r + 0.22, -0.02, Oc + r + 0.22, -0.3, ZC["ped"], "stone_light", 0.98, zr)
        box(g, F, A - r - 0.3, A + r + 0.3, -0.02, Oc + r + 0.3, ZC["ped"] - 0.18, ZC["ped"], "white", 1.05, zr, skip=("bot",))
        column(g, F, A, Oc, r, ZC["ped"], ZC["cap"], zr)
    # archivolt, keystone, impost bands
    arch_band(g, F, 0.0, R, R + 0.48, spring, 0.05, "white", 1, 10, 1.1, zr)
    box(g, F, -0.42, 0.42, 0.0, 0.3, spring + R - 0.05, spring + R + 0.85, "white", 1.12, zr)
    atlasO(g, F, -0.62, 0.62, spring + R - 0.35, spring + R + 1.45, 0.32, "cartouche", 1)
    for s in (-1, 1):
        box(g, F, s * (R + 0.55) - 0.55, s * (R + 0.55) + 0.55, 0.0, 0.18, spring - 0.25, spring, "white", 1.06, zr, skip=("bot",))
        a = s * (R + 0.95)
        atlasO(g, F, a - 0.6, a + 0.6, spring + R * 0.55, spring + R * 0.55 + 1.2, 0.04, "rosette", 1)
    if kind == "saltanat":
        for s in (-1, 1):
            a0, a1 = sorted((s * 5.38, s * 7.86))
            atlasO(g, F, a0, a1, 1.9, 9.0, 0.012, "panel", 1)
            box(g, F, a0 - 0.14, a1 + 0.14, 0.0, 0.12, 1.75, 1.9, "white", 1.05, zr, skip=("bot",))
            box(g, F, a0 - 0.14, a1 + 0.14, 0.0, 0.12, 8.95, 9.15, "white", 1.08, zr, skip=("bot",))
            for b in (a0, a1):
                box(g, F, b - 0.14, b + 0.06 if b == a0 else b + 0.14, 0.0, 0.12, 1.9, 8.95, "white", 1.04, zr, skip=("bot", "top"))
            b0, b1 = sorted((s * 3.08, s * 4.05))
            atlasO(g, F, b0, b1, 1.8, 8.4, 0.03, "relief", 1)
        if side == "front":
            # guards' glass booths, guards, lamps, bollards with chains, the two A-frame signs
            for s in (-1, 1):
                booth(g, F, s * 6.4, 1.35)
                guard(g, F, s * 6.4, 2.3)
                lamp(g, F, s * 8.9, 2.6, double=False)
                col_box(F, s * 6.4 - 0.65, s * 6.4 + 0.65, 0.7, 2.7, -0.6, 2.6)
                col_box(F, s * 8.9 - 0.3, s * 8.9 + 0.3, 2.3, 2.9, -0.6, 3.0)
            bollards(g, F, [(-6.0, 4.6), (-3.6, 4.6), (-1.2, 4.6), (1.2, 4.6), (3.6, 4.6), (6.0, 4.6)])
            aframe(g, F, -2.2, 5.6, "sign150")
            aframe(g, F, 2.6, 5.6, "signno")
    else:
        for ac, rr, sp in spec["blind"]:
            atlasO(g, F, ac - 0.95, ac + 0.95, 7.45, 9.5, 0.04, "cartouche", 1)
            arch_band(g, F, ac, rr, rr + 0.32, sp, 0.04, "white", 1, 8, 1.08, zr)
        for s in (-1, 1):
            b0, b1 = sorted((s * 2.95, s * 3.18))
            box(g, F, b0, b1, 0.0, 0.08, 1.6, 8.6, "white", 1.0, zr, skip=("bot",))
            b0, b1 = sorted((s * 5.55, s * 6.45))
            atlasO(g, F, b0, b1, 1.6, 8.9, 0.03, "relief", 1)
            b0, b1 = sorted((s * 10.55, s * 11.45))
            atlasO(g, F, b0, b1, 1.6, 8.9, 0.03, "relief", 1)
        if side == "front":
            for s in (-1, 1):
                lamp(g, F, s * 7.0, 2.3, double=True)
                col_box(F, s * 7.0 - 0.3, s * 7.0 + 0.3, 2.0, 2.6, -0.6, 3.0)
            bollards(g, F, [(-3.4, 3.2), (-1.2, 3.2), (1.2, 3.2), (3.4, 3.2)])
    # closed iron leaves (two-sided lattice pictures) at mid-depth: drawn once, from the front face
    if side == "front":
        Om = -spec["D"] / 2
        top = spring + R
        atlasO(g, F, 0.0, R, 0.0, top, Om, "leaf", 1, two=True)
        atlasO(g, F, -R, 0.0, 0.0, top, Om, "leaf", 1, flip_u=True)


def gate_block(g, F, kind):
    """Triumphal-arch gate (front plane O = 0 facing +O, back at O = -D)."""
    spec = GATES[kind]
    W, D, R, spring = spec["W"], spec["D"], spec["R"], spec["spring"]
    zr = (Z0, Z0 + 17.0)
    ops = [(0.0, R, spring)] + [b for b in spec["blind"]]
    Fb = F.flip(-D)
    for Fx in (F, Fb):
        openings_wall(g, Fx, -W, W, 0.0, ZC["cap"], 0.0, ops, "stone_light", 1, 1.0, zr)
        # socle skirt (split round the passage)
        for a0, a1 in ((-W - 0.1, -R), (R, W + 0.1)):
            box(g, Fx, a0, a1, -0.05, 0.14, -0.3, 1.45, "stone", 0.92, zr, skip=("bot", "-O"))
        for ac, rr, sp in spec["blind"]:
            arch_soffit(g, Fx, ac, rr, sp, 1.45, -0.6, 0.0, "stone_light", 8, 0.86, zr)
            pts = [(ac - rr, 1.45), (ac + rr, 1.45)] + arch_pts(ac, rr, sp, 8, 0.0, math.pi)
            polyO(g, Fx, pts, -0.6, "white", 1, 0.96, zr)
            for k in (-0.55, 0.55):
                quadO(g, Fx, ac + k * rr - 0.04, ac + k * rr + 0.04, 1.75, sp - 0.15, -0.585, "stone", 1, 0.8, zr)
            quadO(g, Fx, ac - rr * 0.59, ac + rr * 0.59, sp - 0.19, sp - 0.11, -0.585, "stone", 1, 0.8, zr)
            atlasO(g, Fx, ac - rr, ac + rr, sp, sp + rr, -0.58, "shell", 1)
            box(g, Fx, ac - rr - 0.1, ac + rr + 0.1, -0.6, 0.12, 1.25, 1.45, "white", 1.0, zr, skip=("bot",))
    for s in (-1, 1):
        g.face([F.p(s * W, 0, 0), F.p(s * W, -D, 0), F.p(s * W, -D, ZC["cap"]), F.p(s * W, 0, ZC["cap"])], "stone_light",
               F.v(s, 0), zr, 0.94)
    arch_soffit(g, F, 0.0, R, spring, 0.0, -D, 0.0, "stone_light", 10, 0.72, zr)
    gate_face(g, F, spec, kind, "front", zr)
    gate_face(g, Fb, spec, kind, "back", zr)
    # entablature: architrave, frieze (atlas both faces), cornice
    Of = 1.36
    box(g, F, -W - 0.2, W + 0.2, -D - Of, Of, ZC["cap"], ZC["arch2"], "white", 1.05, zr)
    box(g, F, -W - 0.1, W + 0.1, -D - Of + 0.08, Of - 0.08, ZC["arch2"], ZC["frieze"], "stone_light", 0.95, zr, skip=("bot",))
    n = 3
    for k in range(n):
        a0 = -W - 0.1 + (2 * W + 0.2) * k / n
        a1 = -W - 0.1 + (2 * W + 0.2) * (k + 1) / n
        atlasO(g, F, a0, a1, ZC["arch2"] + 0.03, ZC["frieze"] - 0.03, Of - 0.06, "frieze", 1)
        atlasO(g, Fb, -a1, -a0, ZC["arch2"] + 0.03, ZC["frieze"] - 0.03, Of - 0.06, "frieze", 1)
    box(g, F, -W - 0.45, W + 0.45, -D - Of - 0.3, Of + 0.3, ZC["frieze"], ZC["cornice"], "white", 1.04, zr, skip=())
    attic(g, F, Fb, spec, kind, zr)
    col_box(F, -W - 0.5, W + 0.5, -D - 1.3, 1.45, -0.6, 9.7)


def attic(g, F, Fb, spec, kind, zr):
    """Attic over the cornice: pedestals, pierced balustrades on both faces (kept forward so the street sees them),
    trophies / pinnacles, side crests (Hazine) and the central crest."""
    W, D = spec["W"], spec["D"]
    zc = ZC["cornice"]
    Om = -D / 2
    if kind == "saltanat":
        peds = [(-10.25, -7.85), (-5.35, -4.15), (4.15, 5.35), (7.85, 10.25)]
        lat = [(-7.85, -5.35), (5.35, 7.85), (-4.15, -1.85), (1.85, 4.15)]
    else:
        peds = [(-12.9, -11.3), (-5.6, -3.15), (3.15, 5.6), (11.3, 12.9)]
        lat = [(-11.3, -5.6), (5.6, 11.3)]
    for a0, a1 in peds:
        box(g, F, a0, a1, -D - 0.75, 0.75, zc, zc + 2.15, "white", 1.0, zr, skip=("bot",))
        box(g, F, a0 - 0.12, a1 + 0.12, -D - 0.87, 0.87, zc + 2.15, zc + 2.35, "stone_light", 1.05, zr, skip=("bot",))
        atlasO(g, F, (a0 + a1) / 2 - 0.5, (a0 + a1) / 2 + 0.5, zc + 0.55, zc + 1.55, 0.76, "rosette", 1)
        atlasO(g, Fb, -(a0 + a1) / 2 - 0.5, -(a0 + a1) / 2 + 0.5, zc + 0.55, zc + 1.55, 0.76, "rosette", 1)
    key = "lattice" if kind == "saltanat" else "balusters"
    for a0, a1 in lat:
        for O, fac in ((0.45, 1), (-D - 0.45, -1)):
            box(g, F, a0, a1, O - 0.22, O + 0.22, zc, zc + 0.22, "white", 1.0, zr, skip=("bot", "-A", "+A"))
            atlasO(g, F, a0, a1, zc + 0.22, zc + 1.7, O, key, fac)
            box(g, F, a0, a1, O - 0.25, O + 0.25, zc + 1.7, zc + 1.88, "white", 1.03, zr, skip=("bot", "-A", "+A"))
    zt = zc + 2.35
    if kind == "saltanat":
        # big trophies over the outer column pairs, aedicule pinnacles over the inner columns
        for s in (-1, 1):
            finial(g, F, s * 9.05, Om, zt, 1.35, 8)
            box(g, F, s * 4.75 - 0.4, s * 4.75 + 0.4, Om - 0.4, Om + 0.4, zt, zt + 1.1, "white", 1.04, zr, skip=("bot",))
            finial(g, F, s * 4.75, Om, zt + 1.1, 0.95, 6)
        crest(g, F, Fb, D, zc, 1.85, 4.6, zr, front_key="tugra", back_key="clock", insc=False)
    else:
        for s in (-1, 1):
            finial(g, F, s * 12.1, Om, zt, 1.15, 8)
            # side crests over the paired columns with rosette roundels
            box(g, F, s * 4.35 - 0.7, s * 4.35 + 0.7, -D - 0.7, 0.7, zt, zt + 1.6, "white", 1.03, zr, skip=("bot",))
            for Fx, a in ((F, s * 4.35), (Fb, -s * 4.35)):
                h, zo = crown_card(g, Fx, a, 3.2, zt, 0.72)
                atlasO(g, Fx, a - 0.62, a + 0.62, zo - 0.62, zo + 0.62, 0.75, "rosette", 1)
            finial(g, F, s * 4.35, Om, zt + 1.6, 1.15, 8)
        crest(g, F, Fb, D, zc, 3.15, 4.4, zr, front_key="tugra", back_key="clock", insc=True)


def crest(g, F, Fb, D, zc, half, hgt, zr, front_key, back_key, insc):
    """Central crest of a gate, as deep as the attic so its faces stand over the cornice: base block (inscription or
    lattice band), raised medallion block framed by the carved crown cut-out (tuğra to the street, clock to the
    garden), pinnacles, urn finial."""
    Om = -D / 2
    fo, bo = 0.8, -D - 0.8
    z1 = zc + 2.0
    box(g, F, -half, half, bo, fo, zc, z1, "white", 1.02, zr, skip=("bot",))
    band = "inscription" if insc else "lattice"
    atlasO(g, F, -half + 0.3, half - 0.3, zc + 0.45, zc + 1.55, fo + 0.01, band, 1)
    atlasO(g, Fb, -half + 0.3, half - 0.3, zc + 0.45, zc + 1.55, fo + 0.01, band, 1)
    box(g, F, -half - 0.12, half + 0.12, bo - 0.12, fo + 0.12, z1, z1 + 0.2, "stone_light", 1.05, zr, skip=("bot",))
    zm0 = z1 + 0.2
    zm1 = zm0 + hgt - 1.6
    hw = 1.55
    mf, mb = fo - 0.25, bo + 0.25
    box(g, F, -hw, hw, mb, mf, zm0, zm1, "white", 1.04, zr, skip=("bot",))
    mw, mh = 1.28, 1.92
    zc_m = (zm0 + zm1) / 2
    cw = 6.0
    for Fx in (F, Fb):
        crown_card(g, Fx, 0.0, cw, zc_m - 0.47 * cw * RECTS["crown"][3] / RECTS["crown"][2], mf + 0.1)
    atlasO(g, F, -mw, mw, zc_m - mh / 2, zc_m + mh / 2, mf + 0.13, front_key, 1)
    if back_key == "clock":
        atlasO(g, Fb, -0.95, 0.95, zc_m - 0.95, zc_m + 0.95, mf + 0.13, "clock", 1)
    else:
        atlasO(g, Fb, -mw, mw, zc_m - mh / 2, zc_m + mh / 2, mf + 0.13, back_key, 1)
    for s in (-1, 1):
        for O in (mf - 0.25, mb + 0.25):
            box(g, F, s * (hw + 0.3) - 0.28, s * (hw + 0.3) + 0.28, O - 0.28, O + 0.28, z1 + 0.2, zm1 + 0.3, "white", 1.06, zr,
                skip=("bot",))
            finial(g, F, s * (hw + 0.3), O, zm1 + 0.3, 0.9, 6)
    finial(g, F, 0.0, Om, zm1, 1.3, 8, "white")
    cyl(g, F, 0.0, Om, zm1 + 1.8, zm1 + 3.2, 0.045, 4, "metal", smooth=False)


def booth(g, F, A, O):
    """Glass sentry booth with a brass frame."""
    zr = (Z0, Z0 + 2.6)
    box(g, F, A - 0.6, A + 0.6, O - 0.6, O + 0.6, -0.1, 0.12, "stone_light", 0.9, zr)
    for a in (A - 0.55, A + 0.55):
        for o in (O - 0.55, O + 0.55):
            box(g, F, a - 0.04, a + 0.04, o - 0.04, o + 0.04, 0.12, 2.35, "yellow", 0.7, zr, skip=("bot", "top"))
    for s in (-1, 1):
        quadO(g, F, A - 0.52, A + 0.52, 0.2, 2.3, O + s * 0.52, "glass", s, 1.15, zr)
        g.face([F.p(A + s * 0.52, O - 0.52, 0.2), F.p(A + s * 0.52, O + 0.52, 0.2), F.p(A + s * 0.52, O + 0.52, 2.3),
                F.p(A + s * 0.52, O - 0.52, 2.3)], "glass", F.v(s, 0), zr, 1.15)
    box(g, F, A - 0.62, A + 0.62, O - 0.62, O + 0.62, 2.35, 2.5, "yellow", 0.75, zr, skip=())


def guard(g, F, A, O):
    """Standing honour guard: olive uniform, white helmet, belt and gloves, facing the road (+O)."""
    zr = (Z0, Z0 + 1.9)
    box(g, F, A - 0.36, A + 0.36, O - 0.3, O + 0.3, -0.05, 0.1, "stone_light", 0.9, zr)
    for s in (-1, 1):
        box(g, F, A + s * 0.1 - 0.08, A + s * 0.1 + 0.08, O - 0.08, O + 0.1, 0.1, 0.95, "khaki", 0.45, zr, skip=("bot",))
        box(g, F, A + s * 0.1 - 0.09, A + s * 0.1 + 0.09, O - 0.09, O + 0.15, 0.1, 0.18, "black", 1.0, zr, skip=("bot",))
        box(g, F, A + s * 0.27 - 0.06, A + s * 0.27 + 0.06, O - 0.06, O + 0.06, 0.95, 1.5, "khaki", 0.45, zr, skip=("bot",))
        box(g, F, A + s * 0.27 - 0.06, A + s * 0.27 + 0.06, O - 0.06, O + 0.06, 0.85, 0.95, "white", 1.1, zr, skip=())
    box(g, F, A - 0.21, A + 0.21, O - 0.12, O + 0.13, 0.95, 1.55, "khaki", 0.5, zr, skip=("bot",))
    box(g, F, A - 0.22, A + 0.22, O - 0.13, O + 0.14, 1.0, 1.08, "white", 1.15, zr, skip=("bot", "top"))
    box(g, F, A - 0.08, A + 0.08, O - 0.08, O + 0.08, 1.55, 1.66, "skin_dark", 1.4, zr, skip=("bot",))
    lathe(g, F, A, O + 0.01, [(0.0, 1.62), (0.1, 1.64), (0.115, 1.74), (0.1, 1.82), (0.0, 1.86)], 6, "white", True, 1.1, zr=zr)
    box(g, F, A - 0.07, A + 0.07, O + 0.07, O + 0.11, 1.62, 1.72, "skin_dark", 1.4, zr, skip=("bot", "top"))


def lamp(g, F, A, O, double=False):
    """White cast-iron lamp post (single globe at the Saltanat Kapısı, a two-armed one at the Hazine Kapısı)."""
    zr = (Z0, Z0 + 4.6)
    lathe(g, F, A, O, [(0.26, -0.1), (0.26, 0.25), (0.16, 0.5), (0.12, 1.0), (0.09, 1.2)], 6, "white", True, 1.0, zr=zr)
    cyl(g, F, A, O, 1.2, 3.6, 0.07, 6, "white", r1=0.06, zr=zr, caps=False)
    if double:
        for s in (-1, 1):
            g.beam(F.p(A, O, 3.5), F.p(A + s * 0.55, O, 3.75), 0.07, 0.07, "white", zr)
            lathe(g, F, A + s * 0.55, O, [(0.0, 3.72), (0.14, 3.78), (0.2, 3.95), (0.16, 4.15), (0.0, 4.22)], 6, "lamp", True, 1.2, zr=zr)
    else:
        lathe(g, F, A, O, [(0.06, 3.6), (0.13, 3.7), (0.22, 3.95), (0.2, 4.2), (0.12, 4.32), (0.0, 4.45)], 6, "lamp", True, 1.2, zr=zr)
        lathe(g, F, A, O, [(0.15, 4.3), (0.05, 4.5), (0.0, 4.62)], 6, "white", True, 1.0, zr=zr)


def bollards(g, F, pts):
    """White marble bollards joined by a sagging dark chain; one low collision strip along them."""
    zr = (Z0, Z0 + 1.0)
    for A, O in pts:
        lathe(g, F, A, O, [(0.16, -0.05), (0.16, 0.1), (0.12, 0.2), (0.11, 0.62), (0.15, 0.7), (0.12, 0.82), (0.0, 0.95)], 6, "white", True, 1.0, zr=zr)
    for (a, o), (b, q) in zip(pts, pts[1:]):
        m = ((a + b) / 2, (o + q) / 2)
        g.beam(F.p(a, o, 0.7), F.p(m[0], m[1], 0.42), 0.035, 0.035, "wire", zr)
        g.beam(F.p(m[0], m[1], 0.42), F.p(b, q, 0.7), 0.035, 0.035, "wire", zr)
    a0, o0 = pts[0]
    a1, o1 = pts[-1]
    col_box(F, min(a0, a1) - 0.2, max(a0, a1) + 0.2, min(o0, o1) - 0.2, max(o0, o1) + 0.2, -0.6, 0.95)


def aframe(g, F, A, O, key):
    zr = (Z0, Z0 + 1.0)
    for s in (-1, 1):
        pts = [F.p(A + 0.34, O + s * 0.3, 0.0), F.p(A - 0.34, O + s * 0.3, 0.0),
               F.p(A - 0.34, O + s * 0.04, 0.92), F.p(A + 0.34, O + s * 0.04, 0.92)]
        if s < 0:
            pts = [pts[1], pts[0], pts[3], pts[2]]
        atlas_pts(g, pts, key, two=False)
        g.face(pts[::-1], "metal", F.v(0, -s, 0.2), zr, 0.8)


def flagpole(g, F, A, O, h=13.0, flag_w=3.6):
    zr = (Z0, Z0 + h)
    lathe(g, F, A, O, [(0.32, -0.1), (0.32, 0.3), (0.12, 0.5)], 6, "stone_light", True, 0.95, zr=zr)
    cyl(g, F, A, O, 0.4, h, 0.08, 6, "metal_light", r1=0.05, zr=zr, caps=False)
    lathe(g, F, A, O, [(0.0, h - 0.05), (0.12, h + 0.05), (0.0, h + 0.2)], 6, "yellow", True, 1.0, zr=zr)
    fh = flag_w * 2 / 3
    # slight wave: two panels at an angle
    p0 = F.p(A, O, h - 0.25 - fh)
    pm = F.p(A + flag_w * 0.5, O + 0.25, h - 0.25 - fh)
    p1 = F.p(A + flag_w, O - 0.05, h - 0.25 - fh)
    up = Vector((0, 0, fh))
    x, y, w_, hh = RECTS["flag"]
    for (q0, q1, u0, u1) in ((p0, pm, 0, 0.5), (pm, p1, 0.5, 1.0)):
        pts = [q0, q1, tuple(Vector(q1) + up), tuple(Vector(q0) + up)]
        lmq(g, pts, (x + w_ * u0, y, w_ * (u1 - u0), hh), 1.0, two=True)
    col_box(F, A - 0.35, A + 0.35, O - 0.35, O + 0.35, -0.6, 3.0)


def pavilion(g, F, A, O, size=6.2, tall=0.0, door_side=None, zr=None):
    """Square corner pavilion (guardhouse) with paired corner pilasters, arched windows, an ornate crest stage crowned
    by carved crowns on all four faces and an urn finial. door_side: +1/-1 -> wooden doors on the +A / -A face."""
    h = size / 2
    zr = zr or (Z0, Z0 + 15.0 + tall)
    zb, zt = 1.0, 7.6 + tall
    box(g, F, A - h - 0.12, A + h + 0.12, O - h - 0.12, O + h + 0.12, -0.3, zb, "stone_light", 0.92, zr)
    box(g, F, A - h, A + h, O - h, O + h, zb, zt, "stone_light", 1.0, zr, skip=("bot", "top"))
    Fs = [F.sub(A, O + h, 0.0), F.sub(A + h, O, -math.pi / 2), F.sub(A, O - h, math.pi), F.sub(A - h, O, math.pi / 2)]
    names = ["+O", "+A", "-O", "-A"]
    for Ff, nm in zip(Fs, names):
        for s in (-1, 1):
            for k in (0.25, 0.85):
                box(g, Ff, s * (h - k) - 0.17, s * (h - k) + 0.17, 0.0, 0.18, zb, zt - 0.4, "white", 1.05, zr, skip=("bot", "top", "-O"))
        door = (door_side == 1 and nm == "+A") or (door_side == -1 and nm == "-A")
        sw = "wood_mid" if door else "glass"
        z0w = 0.05 if door else 1.6
        arch_glass(g, Ff, 0.0, 1.5, z0w, 5.6 + tall * 0.5, 0.03, sw, 1, 6, 0.9 if door else 1.0, zr)
        arch_glass(g, Ff, 0.0, 2.1, z0w - 0.15, 5.95 + tall * 0.5, 0.015, "stone_light", 1, 6, 1.05, zr)
        box(g, Ff, -1.3, 1.3, 0.0, 0.3, 6.1 + tall * 0.5, 6.45 + tall * 0.5, "white", 1.1, zr, skip=("bot",))
        if door:
            box(g, Ff, -0.9, 0.9, 0.0, 0.5, -0.3, 0.05, "stone_light", 0.95, zr)
    box(g, F, A - h - 0.25, A + h + 0.25, O - h - 0.25, O + h + 0.25, zt, zt + 0.7, "white", 1.05, zr, skip=("bot",))
    box(g, F, A - h - 0.42, A + h + 0.42, O - h - 0.42, O + h + 0.42, zt + 0.7, zt + 1.0, "stone_light", 1.08, zr)
    zc = zt + 1.0
    c = h - 1.0
    box(g, F, A - c, A + c, O - c, O + c, zc, zc + 2.6, "white", 1.02, zr, skip=("bot",))
    for Ff in (F.sub(A, O + c), F.sub(A + c, O, -math.pi / 2), F.sub(A, O - c, math.pi), F.sub(A - c, O, math.pi / 2)):
        atlasO(g, Ff, -0.8, 0.8, zc + 0.5, zc + 2.1, 0.012, "rosette", 1)
    for sa in (-1, 1):
        for so in (-1, 1):
            box(g, F, A + sa * (h - 0.55) - 0.4, A + sa * (h - 0.55) + 0.4, O + so * (h - 0.55) - 0.4, O + so * (h - 0.55) + 0.4,
                zc, zc + 0.9, "white", 1.06, zr, skip=("bot",))
            urn(g, F, A + sa * (h - 0.55), O + so * (h - 0.55), zc + 0.9, 1.05, 6)
    box(g, F, A - c - 0.2, A + c + 0.2, O - c - 0.2, O + c + 0.2, zc + 2.6, zc + 2.85, "stone_light", 1.08, zr, skip=("bot",))
    zd = zc + 2.85
    box(g, F, A - 0.8, A + 0.8, O - 0.8, O + 0.8, zd, zd + 2.2, "white", 1.03, zr, skip=("bot",))
    for Ff in (F.sub(A, O + c + 0.21), F.sub(A + c + 0.21, O, -math.pi / 2), F.sub(A, O - c - 0.21, math.pi),
               F.sub(A - c - 0.21, O, math.pi / 2)):
        h_, zo = crown_card(g, Ff, 0.0, 2 * c + 0.4, zd, 0.0)
        atlasO(g, Ff, -0.72, 0.72, zo - 0.72, zo + 0.72, 0.02, "rosette", 1)
    finial(g, F, A, O, zd + 2.2, 1.1, 6)
    col_box(F, A - h - 0.15, A + h + 0.15, O - h - 0.15, O + h + 0.15, -0.6, 8.0)


def wing_path(F, gate_side, pav_side, sgn, n=10):
    """Concave wing from the gate's side (A, O) to the pavilion's inner face (A, O), quarter ellipse, world points
    ordered so the forecourt is on the left of travel."""
    (ga, go), (pa, po) = gate_side, pav_side
    ca, co = ga, po
    ra, ro = pa - ga, po - go
    pts = []
    for i in range(n + 1):
        t = (math.pi / 2) * i / n
        pts.append((ca + ra * math.sin(t), co - ro * math.cos(t)))
    pts = [(sgn * a, o) for a, o in pts]
    if sgn < 0:
        pts = pts[::-1]
    return [Vector(F.p(a, o)[:2]) for a, o in pts], pts


def plaza(gg, F, poly, sw, shade=1.0, lift=0.02):
    """Paving overlay: convex polygon in local (A, O) fanned from its centroid."""
    ca = sum(a for a, _ in poly) / len(poly)
    co = sum(o for _, o in poly) / len(poly)
    for (a, o), (b, q) in zip(poly, poly[1:] + poly[:1]):
        gg.face([F.p(ca, co, lift), F.p(a, o, lift), F.p(b, q, lift)], sw, (0, 0, 1), (Z0, Z0 + 1), shade)


# ---------------------------------------------------------------- palace blocks
def facade(g, F, A0, A1, bay, storeys, ztop, zr, pil=True, plinth=True):
    """Palace facade on plane O = 0 facing +O, A0..A1: wall, plinth, window bays (storeys = [(z0, z1, kind)] with kind
    'arch' round-headed, 'ped' pedimented, 'sq' plain), paired pilasters, string courses."""
    L = A1 - A0
    n = max(1, round(L / bay))
    w = L / n
    quadO(g, F, A0, A1, -0.3, ztop, 0.0, "trim", 1, 1.0, zr)
    if plinth:
        box(g, F, A0, A1, -0.25, 0.22, -0.3, storeys[0][0] - 0.35, "stone_light", 0.88, zr, skip=("bot", "-O", "-A", "+A"))
    for z0, z1, kind in storeys[1:]:
        box(g, F, A0, A1, -0.2, 0.2, z0 - 0.95, z0 - 0.7, "stone_light", 1.02, zr, skip=("bot", "-O", "-A", "+A"))
    ww = min(1.55, w * 0.4)
    for k in range(n):
        ac = A0 + (k + 0.5) * w
        for z0, z1, kind in storeys:
            if kind == "arch":
                arch_glass(g, F, ac, ww + 0.55, z0 - 0.18, z1 + 0.28, 0.05, "stone_light", 1, 5, 1.04, zr)
                arch_glass(g, F, ac, ww, z0, z1, 0.1, "glass", 1, 5, 1.0, zr)
            else:
                quadO(g, F, ac - ww / 2 - 0.24, ac + ww / 2 + 0.24, z0 - 0.18, z1 + 0.18, 0.05, "stone_light", 1, 1.04, zr)
                quadO(g, F, ac - ww / 2, ac + ww / 2, z0, z1, 0.1, "glass", 1, 1.0, zr)
                if kind == "ped":
                    polyO(g, F, [(ac - ww / 2 - 0.5, z1 + 0.42), (ac + ww / 2 + 0.5, z1 + 0.42), (ac, z1 + 1.05)], 0.16, "white", 1, 1.1, zr)
                    box(g, F, ac - ww / 2 - 0.55, ac + ww / 2 + 0.55, 0.0, 0.2, z1 + 0.22, z1 + 0.42, "white", 1.08, zr, skip=("bot", "-O"))
            box(g, F, ac - ww / 2 - 0.32, ac + ww / 2 + 0.32, 0.0, 0.18, z0 - 0.32, z0 - 0.16, "white", 1.05, zr, skip=("bot", "-O"))
    if pil:
        for k in range(n + 1):
            a = A0 + k * w
            for s_ in (-1, 1):
                if (k == 0 and s_ < 0) or (k == n and s_ > 0):
                    continue
                b0, b1 = sorted((a + s_ * 0.12, a + s_ * 0.5))
                box(g, F, b0, b1, 0.0, 0.15, storeys[0][0] - 0.35, ztop - 1.0, "white", 1.06, zr, skip=("bot", "top", "-O"))


def roofline(g, F, A0, A1, ztop, zr, urns=True, step=10.5):
    """Cornice, balustraded parapet and urn finials along a facade top (O = 0 plane)."""
    box(g, F, A0 - 0.35, A1 + 0.35, -0.4, 0.55, ztop - 1.0, ztop - 0.6, "white", 1.02, zr, skip=("-O",))
    box(g, F, A0 - 0.5, A1 + 0.5, -0.4, 0.75, ztop - 0.6, ztop - 0.3, "stone_light", 1.08, zr, skip=("-O",))
    L = A1 - A0
    n = max(1, round(L / 3.2))
    for k in range(n):
        atlasO(g, F, A1 - L * (k + 1) / n, A1 - L * k / n, ztop - 0.3, ztop + 0.75, 0.25, "balusters", 1)
    box(g, F, A0 - 0.1, A1 + 0.1, 0.05, 0.4, ztop + 0.75, ztop + 0.9, "white", 1.05, zr, skip=("bot", "-O"))
    if urns:
        m = max(1, round(L / step))
        for k in range(m + 1):
            a = A0 + L * k / m
            box(g, F, a - 0.3, a + 0.3, -0.05, 0.5, ztop - 0.3, ztop + 0.95, "white", 1.04, zr, skip=("bot", "-O"))
            urn(g, F, a, 0.22, ztop + 0.95, 0.85, 5)


def pediment(g, F, A0, A1, zb, h, depth, zr, medallion=None):
    """Triangular pediment on a facade (front at O = 0 + projection), with an optional atlas medallion."""
    c = (A0 + A1) / 2
    for O, fac in ((depth, 1), (0.0, -1)):
        polyO(g, F, [(A0, zb), (A1, zb), (c, zb + h)], O, "white", fac, 1.06, zr)
    L = math.hypot((A1 - A0) / 2, h)
    for s_ in (-1, 1):
        a_out = A0 if s_ < 0 else A1
        n = F.v(s_ * h / L, 0, (A1 - A0) / 2 / L)
        g.face([F.p(a_out - s_ * 0.0, -0.3, zb), F.p(a_out, depth + 0.25, zb), F.p(c, depth + 0.25, zb + h + 0.25),
                F.p(c, -0.3, zb + h + 0.25)], "stone_light", n, zr, 1.08)
    box(g, F, A0 - 0.25, A1 + 0.25, -0.3, depth + 0.3, zb - 0.35, zb, "stone_light", 1.06, zr, skip=())
    if medallion:
        mh = h * 0.62
        atlasO(g, F, c - mh * 0.68, c + mh * 0.68, zb + 0.15, zb + 0.15 + mh, depth + 0.02, medallion, 1)
    finial(g, F, c, depth * 0.5, zb + h + 0.1, 0.8, 5)


def portico(g, F, A0, A1, ncol, depth, zc, zr):
    """Columned porch in front of a facade (columns on the O = depth line), balcony with balusters on top."""
    for k in range(ncol):
        a = A0 + (A1 - A0) * k / (ncol - 1)
        box(g, F, a - 0.62, a + 0.62, depth - 0.62, depth + 0.62, -0.3, 1.1, "stone_light", 0.95, zr)
        column(g, F, a, depth, 0.42, 1.1, zc, zr, seg=8)
    box(g, F, A0 - 0.9, A1 + 0.9, 0.0, depth + 0.9, zc, zc + 0.9, "white", 1.04, zr, skip=())
    for (b0, b1, O, fac) in ((A0 - 0.8, A1 + 0.8, depth + 0.8, 1),):
        L = b1 - b0
        n = max(1, round(L / 3.2))
        for k in range(n):
            atlasO(g, F, b1 - L * (k + 1) / n, b1 - L * k / n, zc + 0.9, zc + 1.95, O, "balusters", 1)
    box(g, F, A0 - 0.8, A1 + 0.8, depth + 0.6, depth + 0.9, zc + 1.95, zc + 2.1, "white", 1.05, zr, skip=("bot",))
    box(g, F, A0 - 0.95, A0 - 0.65, 0.0, depth + 0.9, zc + 0.9, zc + 2.1, "white", 1.05, zr, skip=("bot",))
    box(g, F, A1 + 0.65, A1 + 0.95, 0.0, depth + 0.9, zc + 0.9, zc + 2.1, "white", 1.05, zr, skip=("bot",))
    # steps
    for k in range(4):
        box(g, F, A0 + 1.5 + k * 0.0, A1 - 1.5, depth + 0.6 + k * 0.45, depth + 1.05 + k * 0.45, -0.3, 1.0 - k * 0.27,
            "stone_light", 0.98, zr, skip=("bot", "-O"))


def block(g, a0, a1, d0, d1, storeys, ztop, sides, zr, bay=4.4, urns=True, spans=None):
    """Rectangular palace block in the coast frame: facades on the listed sides ('sea', 'land', 'sw', 'ne'), flat
    lead roof. spans: {side: (A0, A1)} limits a side's dressed facade to the part not hidden by a neighbour."""
    fr = {
        "sea": (Fm(cf(a1, d0), -CU), 0.0, a1 - a0),
        "land": (Fm(cf(a0, d1), CU), 0.0, a1 - a0),
        "sw": (Fm(cf(a0, d0), CM), 0.0, d1 - d0),
        "ne": (Fm(cf(a1, d1), -CM), 0.0, d1 - d0),
    }
    for side in sides:
        F, A0, A1 = fr[side]
        if spans and side in spans:
            B0, B1 = spans[side]
            for c0, c1 in ((A0, B0), (B1, A1)):
                if c1 - c0 > 0.01:
                    quadO(g, F, c0, c1, -0.3, ztop, 0.0, "trim", 1, 0.9, zr)
            A0, A1 = B0, B1
        facade(g, F, A0, A1, bay, storeys, ztop, zr)
        roofline(g, F, A0, A1, ztop, zr, urns)
    for side in fr:
        if side not in sides:
            F, A0, A1 = fr[side]
            quadO(g, F, A0, A1, -0.3, ztop, 0.0, "trim", 1, 0.9, zr)
    flat(g, [(*cf(a0, d0), Z0 + ztop), (*cf(a1, d0), Z0 + ztop), (*cf(a1, d1), Z0 + ztop), (*cf(a0, d1), Z0 + ztop)], "steel", 0.72)


# ---------------------------------------------------------------- layout
S_HAZ, S_SAL = 46.0, 168.0           # road stations of the two gates
HAZ_SET, SAL_SET = 4.5, 9.0          # gate fronts behind the street wall's face
HAZ_CUT, SAL_CUT = 22.0, 26.5        # street wall stops this far either side of a gate axis
SEA_D = 12.5                         # marble sea fence (coast frame d); the promenade in front stays public
SEL = (85.0, 205.0, 20.0, 48.0)      # Selamlık a0, a1, d0, d1
MUA = (205.0, 249.0, 18.0, 62.0)     # Muayede hall
HAR = (249.0, 335.0, 20.0, 44.0)     # Harem
WING_ST = [(1.6, 6.2, "arch"), (8.0, 12.0, "ped")]
WING_TOP = 14.2
MUA_TOP = 25.4
OLD_TREES = [(-305.2, -165.0, 11.7), (-304.9, -170.0, 12.9), (-301.5, -162.0, 9.8), (-299.5, -193.4, 12.0), (-298.3, -173.8, 8.4),
             (-296.5, -180.1, 10.2), (-292.3, -162.6, 10.7), (-292.3, -154.5, 10.5), (-289.5, -192.2, 11.0), (-288.0, -172.4, 12.4),
             (-287.0, -183.0, 13.6), (-282.1, -154.5, 11.6), (-281.8, -181.0, 11.1), (-281.7, -163.3, 12.5), (-280.3, -170.6, 13.6),
             (-274.2, -182.0, 11.1), (-273.4, -174.4, 12.8), (-265.3, -143.2, 14.1), (-262.2, -179.6, 13.3), (-252.3, -173.8, 13.9),
             (-242.8, -171.4, 10.4), (-241.9, -137.3, 9.5), (-238.1, -129.3, 9.3), (-234.9, -170.0, 14.1), (-229.2, -165.6, 11.6),
             (-228.4, -125.4, 11.8), (-216.7, -120.3, 9.9), (-215.6, -126.7, 9.9), (-214.7, -165.6, 9.2), (-208.8, -162.9, 12.3),
             (-207.5, -117.3, 10.3), (-201.9, -160.8, 9.3), (-200.1, -107.5, 10.3), (-197.9, -118.4, 10.0), (-196.8, -156.2, 10.7),
             (-196.7, -100.7, 13.4), (-192.1, -98.0, 11.3), (-191.9, -156.2, 8.8), (-189.3, -91.7, 11.4), (-187.6, -110.6, 9.3),
             (-184.2, -98.1, 9.2), (-182.0, -82.4, 10.5), (-181.5, -151.8, 12.9), (-180.6, -93.4, 12.1), (-180.0, -75.7, 8.7),
             (-178.9, -106.8, 11.1), (-175.4, -107.3, 12.5), (-175.3, -70.9, 11.1), (-175.2, -88.6, 9.5), (-172.6, -100.5, 9.6),
             (-170.6, -83.0, 8.3), (-166.3, -148.2, 11.5), (-166.0, -88.6, 8.3), (-164.8, -71.1, 8.5), (-163.3, -82.2, 11.1),
             (-162.6, -100.8, 13.0), (-156.5, -81.4, 9.0), (-156.5, -73.2, 10.7), (-156.1, -92.1, 10.7), (-153.9, -65.4, 8.9),
             (-152.6, -101.9, 14.0), (-151.9, -136.6, 10.7), (-148.4, -73.8, 13.5), (-147.2, -79.6, 14.0), (-146.2, -92.8, 9.1),
             (-145.4, -134.1, 8.5), (-144.5, -66.6, 13.4), (-142.6, -56.5, 14.1), (-139.1, -71.6, 12.6), (-137.9, -67.2, 12.8),
             (-136.9, -83.5, 12.2), (-136.5, -136.0, 12.2), (-135.6, -53.6, 10.0), (-134.2, -88.5, 12.7), (-129.8, -71.7, 13.5),
             (-129.2, -64.9, 9.7), (-129.0, -92.1, 13.0), (-128.8, -129.5, 12.3), (-127.9, -82.8, 12.2), (-125.2, -53.7, 14.0),
             (-120.0, -61.7, 8.3), (-119.4, -81.4, 10.7), (-119.1, -56.6, 14.1), (-116.7, -73.0, 11.2), (-116.0, -125.9, 13.5),
             (-112.2, -62.7, 10.8), (-112.1, -127.4, 12.6), (-111.1, -44.8, 8.7), (-109.2, -72.3, 12.9), (-107.4, -55.4, 11.3),
             (-107.0, -83.2, 8.6), (-103.3, -56.8, 11.7), (-102.6, -119.6, 13.1), (-98.6, -43.5, 9.6), (-98.2, -61.8, 12.5),
             (-97.7, -82.3, 9.1), (-97.6, -76.4, 13.3), (-94.0, -72.8, 13.6), (-93.4, -39.9, 9.8), (-93.2, -119.8, 12.9),
             (-92.4, -64.9, 9.6), (-89.9, -57.2, 10.0), (-89.6, -45.0, 11.7), (-84.3, -64.0, 9.9), (-83.8, -53.3, 8.5),
             (-82.0, -35.5, 13.6), (-81.1, -44.8, 9.8), (-80.6, -75.9, 12.5), (-75.6, -74.0, 11.1), (-75.5, -57.8, 14.0),
             (-72.3, -65.8, 12.5), (-72.0, -109.0, 11.8), (-64.6, -27.2, 12.6), (-64.3, -71.1, 8.4), (-63.1, -22.2, 10.6),
             (-62.9, -38.1, 9.1), (-62.3, -108.6, 9.9), (-57.9, -21.3, 13.5), (-57.3, -48.3, 10.2), (-56.0, -39.7, 13.5),
             (-55.2, -28.9, 13.9), (-49.2, -16.6, 8.4), (-49.0, -45.9, 10.6), (-47.8, -55.8, 10.7), (-47.4, -34.5, 12.1),
             (-46.4, -28.4, 8.7), (-40.0, -53.4, 9.5), (-37.6, -45.5, 13.5), (-35.4, -36.6, 9.6), (-35.0, -31.3, 13.4),
             (-34.5, -19.7, 12.4), (-30.9, -99.3, 8.7), (-30.9, -53.4, 13.0), (-30.9, -48.3, 13.1), (-30.9, -18.2, 11.6),
             (-29.5, -93.7, 10.3), (-27.9, -30.2, 10.9), (-27.9, -8.1, 9.5), (-27.4, -66.3, 10.0), (-27.3, -36.8, 11.5),
             (-22.1, -13.4, 13.3), (-21.4, -39.0, 10.4), (-19.6, -61.6, 14.0), (-19.2, -53.7, 10.1), (-18.6, -73.4, 11.6),
             (-17.5, -44.5, 11.6), (-17.4, -30.8, 10.2), (-16.9, -90.2, 10.5), (-16.9, -17.1, 13.9), (-16.7, -80.9, 14.0),
             (-11.7, -17.4, 12.0), (-10.9, -29.1, 13.2), (-10.1, -79.8, 13.1), (-9.7, -10.0, 12.3), (-8.4, -46.6, 12.3),
             (-8.4, -38.5, 12.5), (-8.1, -73.1, 10.7), (-8.1, -64.7, 10.8), (-8.0, -56.4, 9.9), (-3.3, -66.3, 10.4),
             (-2.6, -58.1, 12.7), (-2.2, -74.2, 11.4), (-1.0, -80.1, 12.3), (-0.8, -29.0, 12.4), (-0.1, -21.4, 14.1),
             (0.2, -7.6, 9.0), (0.6, -39.2, 9.1), (1.2, -44.5, 12.4), (5.3, -64.1, 12.3), (5.4, -31.5, 12.2), (6.7, -36.1, 10.7),
             (7.2, -13.5, 12.5), (8.6, -70.7, 13.7), (8.9, -84.4, 12.8), (9.4, -46.1, 9.1), (9.5, -55.0, 10.9), (9.9, -18.4, 8.4),
             (15.1, -75.0, 10.5), (15.8, -54.2, 8.6), (16.1, -26.5, 9.6), (17.4, -45.9, 11.1), (18.4, -39.7, 9.4), (19.0, -64.4, 8.4),
             (23.0, -49.1, 13.6), (23.5, -66.3, 13.8), (23.9, -37.9, 9.2), (26.0, -74.0, 12.2), (26.3, -55.7, 10.6),
             (33.6, -57.9, 13.7), (34.3, -74.3, 12.9), (36.9, -62.7, 11.4), (41.7, -64.0, 10.4)]   # lm_palace_trees, replanted


def ad(p):
    r = Vector((p[0], p[1])) - C0
    return r.dot(CU), r.dot(CM)


def inside(pt, poly):
    x, y = pt
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def local_rect(F, A0, A1, O0, O1):
    return [list(F.p(a, o)[:2]) for a, o in ((A0, O0), (A1, O0), (A1, O1), (A0, O1))]


def split_wall(pts, F, cut):
    """Remove the stretch of a wall polyline with |A| < cut in gate frame F; returns (before, after) with exact end
    points at A = -cut / +cut."""
    A = [(q - F.o).dot(F.t) for q in pts]
    before, after = [], []
    for i, q in enumerate(pts):
        if A[i] <= -cut:
            before.append(q)
            if i + 1 < len(pts) and A[i + 1] > -cut:
                t = (-cut - A[i]) / (A[i + 1] - A[i])
                before.append(q.lerp(pts[i + 1], t))
        elif A[i] >= cut:
            if i > 0 and A[i - 1] < cut:
                t = (cut - A[i - 1]) / (A[i] - A[i - 1])
                after.append(pts[i - 1].lerp(q, t))
            after.append(q)
    return before, after


def wall_polyline():
    """Street wall road face: Dolmabahçe Cd + Beşiktaş Cd (10.95 m off), round the corner at node 7, down Hayrettin
    İskelesi Sk (7.95 m off) and on along the grounds' east boundary to the sea fence."""
    w1 = offset_line(ROAD, OFF)
    w2 = offset_line(EAST, OFF_E)
    w2 = [q for q in w2 if q.y > -50.0]
    corner = isect(w1[-2], w1[-1], w2[0], w2[1])
    w1 = [q for q in w1 if (q - w1[0]).length < (corner - w1[0]).length - 0.3]
    w2 = [q for q in w2 if (q - corner).dot(w2[-1] - corner) > 0.3]
    end = w2[-1]
    k = Vector((0.64, -0.768))
    step = 0.5
    out = w1 + [corner] + w2
    t = step
    while True:
        q = end + k * t
        if ad(q)[1] <= SEA_D + 0.6:
            break
        out.append(q)
        t += step
    return out


def street_wall(g, pts, start_pier=True, end_pier=True):
    run_wall(g, pts, left_frame, urn_every=3, start_pier=start_pier, end_pier=end_pier)


# ---------------------------------------------------------------- the build
def build():
    global VIS, COLC, FAR
    VIS, COLC, FAR = lm_lib.new_scene()
    wall_pts = wall_polyline()
    FH = road_frame(S_HAZ)
    FS = road_frame(S_SAL)
    w_a, rest = split_wall(wall_pts, FH, HAZ_CUT)
    w_b, w_c = split_wall(rest, FS, SAL_CUT)

    # ---- street wall
    use_col("dolmabahce_sarayi")
    gw = G(ao=True)
    w0 = w_a[0]
    sw_end = Vector(cf(ad(w0)[0], SEA_D + 0.6))
    sw_pts = [sw_end.lerp(w0, i / 40) for i in range(41)]
    run_wall(gw, sw_pts[:-1] + [w0], left_frame, urn_every=3, back=True)
    street_wall(gw, w_a, start_pier=False, end_pier=False)
    street_wall(gw, w_b, start_pier=False, end_pier=False)
    street_wall(gw, w_c, start_pier=False, end_pier=True)
    F0 = left_frame(w0, w_a[1])
    end_cap(gw, F0, 0.0, -1)
    emit(gw, "lmx_dolmabahce_sarayi_wall")

    # ---- Saltanat Kapısı (Imperial Gate) complex
    use_col("saltanat_kapisi")
    gs = G(ao=True)
    FSg = FS.sub(0.0, -SAL_SET)
    gate_block(gs, FSg, "saltanat")
    pav = 3.1
    wings = {}
    for sgn in (-1, 1):
        pavilion(gs, FS, sgn * (SAL_CUT - pav), -pav + 0.2, size=2 * pav)
        p0 = (sgn * (SAL_CUT - 2 * pav), -1.2)
        p1 = (sgn * GATES["saltanat"]["W"], -SAL_SET - 0.6)
        c = (sgn * (SAL_CUT - 2 * pav - 3.8), -SAL_SET + 1.8)
        loc = [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0], (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1])
               for t in [i / 24 for i in range(25)]]
        if sgn > 0:
            loc = loc[::-1]
        run_wall(gs, [Vector(FS.p(a, o)[:2]) for a, o in loc], left_frame, urn_every=2, sag=0.22)
        wings[sgn] = loc
    court = wings[1][::-1] + wings[-1][::-1]
    plaza(gs, FS, [(-SAL_CUT + 2 * pav, 0.1), (SAL_CUT - 2 * pav, 0.1)] + court, "stone_light", 0.86)
    # inside: drive, flagpole with the Turkish flag, lamps
    Fin = FSg.sub(0.0, -GATES["saltanat"]["D"])
    plaza(gs, Fin, [(-6.0, 0.0), (6.0, 0.0), (5.0, -14.0), (-5.0, -14.0)], "stone_light", 0.8)
    flagpole(gs, Fin, -9.0, -7.0, h=16.0, flag_w=4.8)
    for sgn in (-1, 1):
        for o in (-4.0, -11.0):
            lamp(gs, Fin, sgn * 6.4, o, double=False)
    BLD_CLEAR.append(local_rect(FS, -SAL_CUT - 1.0, SAL_CUT + 1.0, 0.6, -SAL_SET - 3.4 - 8.0))
    emit(gs, "lmx_saltanat_kapisi")

    # ---- Hazine Kapısı (Treasury Gate) complex: the visitors' entrance
    use_col("hazine_kapisi")
    gh = G(ao=True)
    FHg = FH.sub(0.0, -HAZ_SET)
    gate_block(gh, FHg, "hazine")
    for sgn in (-1, 1):
        a = w_a[-1] if sgn < 0 else w_b[0]
        b = Vector(FH.p(sgn * GATES["hazine"]["W"], -HAZ_SET - 0.6)[:2])
        pts = [a.lerp(b, i / 20) for i in range(21)]
        if sgn > 0:
            pts = pts[::-1]
        run_wall(gh, pts, left_frame, urn_every=2)
        Fp = FH.sub(sgn * (HAZ_CUT + 0.2), -0.4)
        end_cap(gh, Fp, 0.0, sgn)
        flagpole(gh, FH, sgn * (HAZ_CUT - 4.0), -1.6, h=11.0, flag_w=3.3)
    plaza(gh, FH, [(-HAZ_CUT, 0.1), (HAZ_CUT, 0.1), (GATES["hazine"]["W"], -HAZ_SET - 0.2),
                   (-GATES["hazine"]["W"], -HAZ_SET - 0.2)], "stone_light", 0.88)
    BLD_CLEAR.append(local_rect(FH, -HAZ_CUT - 1.0, HAZ_CUT + 1.0, 0.6, -HAZ_SET - 3.4 - 9.0))
    emit(gh, "lmx_hazine_kapisi")

    # ---- the palace
    use_col("dolmabahce_sarayi")
    gp = G(ao=True)
    zr = (Z0, Z0 + 40.0)
    a0, a1, d0, d1 = SEL
    block(gp, a0, a1, d0, d1, WING_ST, WING_TOP, ("sea", "land", "sw"), zr)
    # Selamlık: end pavilions + centre on the sea side, the Medhal portico on the land side (Saltanat axis)
    sal_a = ad(FS.p(0, 0))[0]
    Fsea = Fm(cf(a1, d0), -CU)
    Fland = Fm(cf(a0, d1), CU)
    for pa0, pa1 in ((a0, a0 + 14.0), ((a0 + a1) / 2 - 11.0, (a0 + a1) / 2 + 11.0), (a1 - 14.0, a1)):
        A0, A1 = a1 - pa1, a1 - pa0
        Fp = Fsea.sub(0.0, 1.6)
        facade(gp, Fp, A0, A1, 4.6, WING_ST, WING_TOP + 1.6, zr)
        box(gp, Fsea, A0, A1, 0.0, 1.6, -0.3, WING_TOP + 1.6, "trim", 0.93, zr, skip=("bot", "top", "+O", "-O"))
        roofline(gp, Fp, A0, A1, WING_TOP + 1.6, zr, urns=True, step=7.0)
        flat(gp, [Fsea.p(A0, 0.0, WING_TOP + 1.6), Fsea.p(A1, 0.0, WING_TOP + 1.6), Fsea.p(A1, 1.6, WING_TOP + 1.6),
                  Fsea.p(A0, 1.6, WING_TOP + 1.6)], "steel", 0.72)
        pediment(gp, Fp, A0 + 1.0, A1 - 1.0, WING_TOP + 1.9, 3.2, 0.5, zr, medallion="rosette")
    # land side Medhal portico centred on the Saltanat axis
    A0, A1 = sal_a - a0 - 12.0, sal_a - a0 + 12.0
    Fp = Fland.sub(0.0, 2.2)
    facade(gp, Fp, A0, A1, 4.0, WING_ST, WING_TOP + 2.4, zr)
    box(gp, Fland, A0, A1, 0.0, 2.2, -0.3, WING_TOP + 2.4, "trim", 0.93, zr, skip=("bot", "top", "+O", "-O"))
    roofline(gp, Fp, A0, A1, WING_TOP + 2.4, zr, urns=True, step=6.0)
    flat(gp, [Fland.p(A0, 0.0, WING_TOP + 2.4), Fland.p(A1, 0.0, WING_TOP + 2.4), Fland.p(A1, 2.2, WING_TOP + 2.4),
              Fland.p(A0, 2.2, WING_TOP + 2.4)], "steel", 0.72)
    pediment(gp, Fp, A0 + 1.5, A1 - 1.5, WING_TOP + 2.7, 4.2, 0.6, zr, medallion="tugra")
    portico(gp, Fp, A0 + 2.5, A1 - 2.5, 6, 4.2, 6.9, zr)
    flagpole(gp, Fp, (A0 + A1) / 2 + 0.1, -1.0 + 0.0, h=WING_TOP + 2.4 + 9.0, flag_w=4.2)

    # Muayede hall: three tiers, dome with lantern
    a0, a1, d0, d1 = MUA
    MST = [(1.8, 7.6, "arch"), (9.8, 15.2, "ped"), (17.4, 22.6, "arch")]
    block(gp, a0, a1, d0, d1, MST, MUA_TOP, ("sea", "land", "sw", "ne"), zr, bay=4.9,
          spans={"sw": (SEL[3] - d0, d1 - d0), "ne": (0.0, d1 - HAR[3])})
    Fm_sea = Fm(cf(a1, d0), -CU)
    mc = (a1 - a0) / 2
    box(gp, Fm_sea, mc - 9.4, mc + 9.4, 0.0, 1.7, MUA_TOP - 1.3, MUA_TOP + 0.1, "white", 1.06, zr, skip=("bot",))
    pediment(gp, Fm_sea, mc - 9.2, mc + 9.2, MUA_TOP + 0.4, 4.8, 1.4, zr, medallion="tugra")
    for k in range(6):
        a = (a1 - a0) / 2 - 7.5 + k * 3.0
        box(gp, Fm_sea, a - 0.7, a + 0.7, 0.0, 1.4, -0.3, 1.6, "stone_light", 0.95, zr)
        column(gp, Fm_sea, a, 0.8, 0.5, 1.6, MUA_TOP - 1.3, zr, seg=8)
    cx, cy = cf((a0 + a1) / 2, (d0 + d1) / 2)
    Fd = Fm((cx, cy), CU)
    zd = MUA_TOP - 0.3
    lathe(gp, Fd, 0.0, 0.0, [(15.5, zd), (15.5, zd + 2.3), (16.1, zd + 2.6), (15.2, zd + 2.9)], 16, "white", False, 1.02, zr=zr)
    lathe(gp, Fd, 0.0, 0.0, [(15.2, zd + 2.9), (14.4, zd + 5.1), (12.4, zd + 7.5), (9.0, zd + 9.7), (4.6, zd + 11.1), (2.0, zd + 11.5)],
          16, "steel", True, 0.92, zr=zr)
    cyl(gp, Fd, 0.0, 0.0, zd + 11.5, zd + 13.7, 2.0, 8, "white", smooth=False, zr=zr)
    lathe(gp, Fd, 0.0, 0.0, [(2.3, zd + 13.7), (1.8, zd + 14.5), (0.8, zd + 15.1), (0.0, zd + 15.4)], 8, "steel", True, 0.9, zr=zr)
    finial(gp, Fd, 0.0, 0.0, zd + 15.3, 0.9, 6, "yellow")

    # Harem
    a0, a1, d0, d1 = HAR
    block(gp, a0, a1, d0, d1, WING_ST, WING_TOP - 0.6, ("sea", "land", "ne"), zr)
    Fh_sea = Fm(cf(a1, d0), -CU)
    for pa0, pa1 in ((a1 - 14.0, a1), (a0 + 30.0, a0 + 44.0)):
        A0, A1 = a1 - pa1, a1 - pa0
        Fp = Fh_sea.sub(0.0, 1.4)
        facade(gp, Fp, A0, A1, 4.6, WING_ST, WING_TOP + 1.0, zr)
        box(gp, Fh_sea, A0, A1, 0.0, 1.4, -0.3, WING_TOP + 1.0, "trim", 0.93, zr, skip=("bot", "top", "+O", "-O"))
        roofline(gp, Fp, A0, A1, WING_TOP + 1.0, zr, urns=True, step=7.0)
        flat(gp, [Fh_sea.p(A0, 0.0, WING_TOP + 1.0), Fh_sea.p(A1, 0.0, WING_TOP + 1.0), Fh_sea.p(A1, 1.4, WING_TOP + 1.0),
                  Fh_sea.p(A0, 1.4, WING_TOP + 1.0)], "steel", 0.72)
        pediment(gp, Fp, A0 + 1.0, A1 - 1.0, WING_TOP + 1.3, 3.0, 0.5, zr, medallion="rosette")
    for (a0_, a1_, d0_, d1_) in (SEL, MUA, HAR):
        ring = [cf(a0_, d0_), cf(a1_, d0_), cf(a1_, d1_), cf(a0_, d1_)]
        COLS.prism(ring, Z0 - 0.6, Z0 + 8.0)
        BLD_CLEAR.append([list(cf(a0_ - 3, d0_ - 3)), list(cf(a1_ + 3, d0_ - 3)), list(cf(a1_ + 3, d1_ + 3)), list(cf(a0_ - 3, d1_ + 3))])
    # marble terrace on the sea side
    flat(gp, [(*cf(SEL[0] - 2, SEA_D + 0.9), Z0 + 0.03), (*cf(HAR[1] + 2, SEA_D + 0.9), Z0 + 0.03),
              (*cf(HAR[1] + 2, 20.0), Z0 + 0.03), (*cf(SEL[0] - 2, 20.0), Z0 + 0.03)], "stone_light", 0.94)
    emit(gp, "lmx_dolmabahce_sarayi")

    # ---- sea fence: marble piers with urns, white iron railings, the ornate sea gates
    gq = G(ao=True)
    a_sw = ad(w0)[0]
    a_ne = ad(wall_pts[-1])[0]
    Fq = Fm(cf(a_ne, SEA_D), -CU)
    L = a_ne - a_sw
    n = max(1, round(L / 7.2))
    bw = L / n
    gates = {round(n * f) for f in (0.33, 0.5, 0.72)}
    for k in range(n):
        A0 = k * bw
        if k in gates:
            box(gq, Fq, A0 + 0.45, A0 + bw - 0.45, -0.2, 0.2, -0.3, 0.3, "stone_light", 0.9, skip=("bot",))
            atlasO(gq, Fq, A0 + 0.9, A0 + bw - 0.9, 0.3, 4.2, 0.0, "seagate", 1, two=True)
            for s_ in (0.9, bw - 0.9):
                box(gq, Fq, A0 + s_ - 0.55, A0 + s_ + 0.55, -0.55, 0.55, -0.3, 4.6, "white", 1.03)
                urn(gq, Fq, A0 + s_, 0.0, 4.6, 1.1, 6)
            arch_band(gq, Fq, A0 + bw / 2, bw / 2 - 1.45, bw / 2 - 0.9, 4.2, 0.0, "white", 1, 8, 1.06)
            arch_band(gq, Fq, A0 + bw / 2, bw / 2 - 1.45, bw / 2 - 0.9, 4.2, 0.0, "white", -1, 8, 1.0)
        else:
            box(gq, Fq, A0 + 0.3, A0 + bw - 0.3, -0.3, 0.3, -0.3, 0.55, "stone_light", 0.92, skip=("bot", "-A", "+A"))
            atlasO(gq, Fq, A0 + 0.35, A0 + bw - 0.35, 0.55, 2.7, 0.0, "railing", 1, two=True)
        COLS.prism([Fq.p(A0 - 0.04, -0.35)[:2], Fq.p(A0 + bw + 0.04, -0.35)[:2], Fq.p(A0 + bw + 0.04, 0.35)[:2],
                    Fq.p(A0 - 0.04, 0.35)[:2]], Z0 - 0.6, Z0 + 3.0)
    for k in range(n + 1):
        A = k * bw
        box(gq, Fq, A - 0.42, A + 0.42, -0.42, 0.42, -0.3, 2.9, "white", 1.0)
        box(gq, Fq, A - 0.5, A + 0.5, -0.5, 0.5, 2.9, 3.1, "stone_light", 1.06, skip=("bot",))
        if k % 3 == 0:
            urn(gq, Fq, A, 0.0, 3.1, 0.9, 5)
    emit(gq, "lmx_dolmabahce_sarayi_sea")

    # ---- gardens: Has Bahçe with the swan fountain, drives, beds, palms, trees
    gg = G(ao=True)
    pc_a, pc_d = sal_a, (SEL[3] + ad(FSg.p(0, -3.4))[1]) / 2
    Fg = Fm(cf(pc_a, pc_d), CU)
    gate_d = ad(FSg.p(0, -3.4))[1]
    plaza(gg, Fg, [(-4.0, gate_d - pc_d), (4.0, gate_d - pc_d), (4.0, 9.0), (-4.0, 9.0)], "stone_light", 0.9)
    plaza(gg, Fg, [(-4.0, -9.0), (4.0, -9.0), (4.0, SEL[3] + 2.0 - pc_d), (-4.0, SEL[3] + 2.0 - pc_d)], "stone_light", 0.9)
    ring = [(13.0 * math.cos(2 * math.pi * i / 16), 13.0 * math.sin(2 * math.pi * i / 16)) for i in range(16)]
    plaza(gg, Fg, ring, "stone_light", 0.9)
    # Kuğulu Havuz: marble basin, tiered fountain with four swans
    lathe(gg, Fg, 0.0, 0.0, [(9.2, -0.1), (9.2, 0.6), (8.5, 0.68), (8.4, 0.3)], 20, "white", False, 1.0)
    flat(gg, [Fg.p(8.4 * math.cos(2 * math.pi * i / 20), 8.4 * math.sin(2 * math.pi * i / 20), 0.45) for i in range(20)], "sea", 1.05)
    lathe(gg, Fg, 0.0, 0.0, [(2.0, 0.3), (1.7, 0.9), (0.7, 1.2), (0.6, 1.5), (3.1, 1.7), (3.0, 2.0), (0.6, 2.1), (0.45, 3.3),
                             (1.9, 3.6), (1.8, 3.85), (0.4, 3.95), (0.35, 4.8), (0.75, 5.0), (0.0, 5.7)], 12, "white", True, 1.02)
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2
        ca, sa_ = math.cos(ang), math.sin(ang)
        Fsw = Fg.sub(2.15 * ca, 2.15 * sa_, ang + math.pi / 2)
        box(gg, Fsw, -0.45, 0.45, -0.28, 0.28, 2.0, 2.5, "white", 1.12)
        box(gg, Fsw, 0.25, 0.42, -0.08, 0.08, 2.5, 3.2, "white", 1.12, skip=("bot",))
        box(gg, Fsw, 0.25, 0.62, -0.09, 0.09, 3.1, 3.3, "white", 1.12, skip=("bot",))
    # flower beds with box-hedge borders either side of the drive, flowering shrubs, palms
    for sa in (-1, 1):
        for o0, o1 in ((2.0, min(17.0, gate_d - pc_d - 2.0)), (-2.0, max(-17.0, SEL[3] + 8.0 - pc_d))):
            lo, hi = sorted((o0, o1))
            if hi - lo < 4.0:
                continue
            a0_, a1_ = sorted((sa * 15.0, sa * 27.0))
            plaza(gg, Fg, [(a0_, lo), (a1_, lo), (a1_, hi), (a0_, hi)], "plant_dark", 1.0, lift=0.04)
            plaza(gg, Fg, [(a0_ + 0.7, lo + 0.7), (a1_ - 0.7, lo + 0.7), (a1_ - 0.7, hi - 0.7), (a0_ + 0.7, hi - 0.7)],
                  "flower_pink" if o0 > 0 else "flower_red", 1.0, lift=0.07)
            box(gg, Fg, a0_, a1_, lo, lo + 0.5, -0.1, 0.55, "plant_dark", 0.9)
            box(gg, Fg, a0_, a1_, hi - 0.5, hi, -0.1, 0.55, "plant_dark", 0.9)
            for k in range(4):
                bx = a0_ + 1.6 + k * (a1_ - a0_ - 3.2) / 3
                for by in ((lo + hi) / 2,):
                    x, y = Fg.p(bx, by)[:2]
                    for ang in (0.3, 0.3 + math.pi / 2):
                        d = (math.cos(ang) * 0.9, math.sin(ang) * 0.9)
                        gg.card([(x - d[0], y - d[1], Z0), (x + d[0], y + d[1], Z0), (x + d[0], y + d[1], Z0 + 1.9),
                                 (x - d[0], y - d[1], Z0 + 1.9)], "bush", (-d[1], d[0], 0), shade=1.05)
    for sa in (-1, 1):
        for so in (-1, 1):
            if so < 0 and -13.0 < SEL[3] + 6.0 - pc_d:
                continue
            palm(gg, *Fg.p(sa * 11.0, so * 11.0)[:2], 8.5 + 0.8 * (sa + so))
    for sa in (-1, 1):
        for o in (14.0, 22.0, 30.0):
            if o < gate_d - pc_d - 2.0:
                lamp(gg, Fg, sa * 4.9, o, double=False)
    # Hazine court: gravel from the gate to the Selamlık's SW end
    hz = FHg.sub(0.0, -GATES["hazine"]["D"])
    plaza(gg, hz, [(-8.0, 0.0), (8.0, 0.0), (8.0, -10.0), (-8.0, -10.0)], "stone_light", 0.88)
    for sa in (-1, 1):
        palm(gg, *hz.p(sa * 9.5, -4.0)[:2], 8.0)
    # trees: the old card trees, kept where nothing stands now
    keep = []
    pool = Vector(cf(pc_a, pc_d))
    gate_zones = [local_rect(FS, -SAL_CUT - 2.0, SAL_CUT + 2.0, 2.0, -SAL_SET - 3.4 - 9.0),
                  local_rect(FH, -HAZ_CUT - 2.0, HAZ_CUT + 2.0, 2.0, -HAZ_SET - 3.4 - 12.0)]
    wl = Line(wall_pts)
    for x, y, h in OLD_TREES:
        a, d = ad((x, y))
        if d < SEA_D + 2.5:
            continue
        if any(inside((x, y), z) for z in BLD_CLEAR[2:] + gate_zones):
            continue
        if (Vector((x, y)) - pool).length < 26.0 and abs(a - pc_a) < 22.0:
            continue
        if wl.nearest((x, y)) < 3.5:
            continue
        if a < a_sw - 1.0:
            if (Vector((x, y)) - Vector((-313.5, -203.0))).length < 18.0:
                continue
        keep.append((x, y, h))
    for x, y, h in keep:
        card_tree(gg, x, y, h, h * 0.78, shade=0.92 + 0.16 * rng.random())
        if ad((x, y))[0] < a_sw - 1.0:
            COLS.box((x, y), (1.0, 0.0), 0.3, 0.3, Z0 - 0.6, Z0 + 3.0)
    print("TREES kept", len(keep), "of", len(OLD_TREES))
    emit(gg, "lmx_dolmabahce_sarayi_garden")

    # ---- collision objects
    for spot, col in COLS_BY.items():
        lm_lib.add_mesh(COLC, f"COL_landmarks_{spot}", col.mesh(f"COL_landmarks_{spot}"))

    # ---- far silhouette (inset 8 cm)
    gf = G()
    for (a0, a1, d0, d1), zt in ((SEL, WING_TOP - 0.08), (MUA, MUA_TOP - 0.08), (HAR, WING_TOP - 0.68)):
        e = 0.08
        r0 = [(*cf(a0 + e, d0 + e), Z0), (*cf(a1 - e, d0 + e), Z0), (*cf(a1 - e, d1 - e), Z0), (*cf(a0 + e, d1 - e), Z0)]
        for i in range(4):
            p, q = r0[i], r0[(i + 1) % 4]
            gf.face([p, q, (q[0], q[1], Z0 + zt), (p[0], p[1], Z0 + zt)], "white", None, (Z0, Z0 + zt), 1.0)
        gf.face([(p[0], p[1], Z0 + zt) for p in r0], "steel", (0, 0, 1), None, 0.75)
    Fd = Fm(cf((MUA[0] + MUA[1]) / 2, (MUA[2] + MUA[3]) / 2), CU)
    zd = MUA_TOP - 0.3
    lathe(gf, Fd, 0.0, 0.0, [(15.4, zd + 0.1), (15.4, zd + 2.7), (14.2, zd + 5.1), (12.2, zd + 7.4), (8.8, zd + 9.6), (0.0, zd + 11.0)],
          8, "steel", False, 0.9)
    for F_, W_, D_ in ((FSg, GATES["saltanat"]["W"], GATES["saltanat"]["D"]), (FHg, GATES["hazine"]["W"], GATES["hazine"]["D"])):
        e, zt = 0.08, 11.5
        r0 = [F_.p(-W_ + e, -D_ + e), F_.p(W_ - e, -D_ + e), F_.p(W_ - e, -e), F_.p(-W_ + e, -e)]
        for i in range(4):
            p, q = r0[i], r0[(i + 1) % 4]
            gf.face([p, q, (q[0], q[1], Z0 + zt), (p[0], p[1], Z0 + zt)], "white", None, (Z0, Z0 + zt), 1.0)
        gf.face([(p[0], p[1], Z0 + zt) for p in r0], "white", (0, 0, 1), None, 1.0)
    lm_lib.add_mesh(FAR, "far_dolmabahce_sarayi", lm_lib.to_mesh(gf, "far_dolmabahce_sarayi"))
    TRIS["far"] = gf.tris()

    # ---- patch
    grounds = [list(w) for w in ([cf(a_sw, SEA_D - 0.5)] + [tuple(q) for q in wall_pts[::8]] + [tuple(wall_pts[-1]),
                                                                                                cf(a_ne, SEA_D - 0.5)])]
    patch = {
        "replace": ["lm_palace", "lm_palace_wall", "lm_palace_trees"],
        "col_clear": [grounds],
        "bld_clear": BLD_CLEAR,
        "far_clear": [grounds],
        "spots": {
            "saltanat_kapisi": [round(v, 2) for v in FSg.p(0, -1.7)[:2]],
            "hazine_kapisi": [round(v, 2) for v in FHg.p(0, -1.7)[:2]],
            "dolmabahce_sarayi": [round(v, 2) for v in cf((MUA[0] + MUA[1]) / 2, 40.0)],
        },
    }
    lm_lib.save(GROUP, patch)
    vis = lm_lib.stats(VIS)
    print("TRIS", {k: v for k, v in TRIS.items()}, "LM_VIS", vis, "LM_FAR", lm_lib.stats(FAR), "LM_COL objects",
          len(COLC.objects))


if __name__ == "__main__":
    build()
