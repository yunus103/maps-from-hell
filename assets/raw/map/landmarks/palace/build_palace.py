# Dolmabahçe Sarayı front (landmark group "palace"): the ornate street wall along Dolmabahçe / Beşiktaş Cd, the two
# monumental gates with their forecourts (Saltanat Kapısı: single arch, tuğra crest, guards in glass booths, corner
# pavilions; Hazine Kapısı: three arches, tuğra + inscription crest, the visitors' entrance with flags and lamps), the
# gardens (Has Bahçe with the swan fountain), the palace itself (Selamlık, the Muayede hall, Harem; the
# long white sea facade) and the marble sea fence with its gates. Replaces lm_palace, lm_palace_wall, lm_palace_trees.
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python-exit-code 1 \
#       -P assets/raw/map/landmarks/palace/build_palace.py
# Writes palace.blend (LM_VIS / LM_COL / LM_FAR) + patch.json next to this file. Atlas slot 7 comes from
# make_atlas.py (atlas_rects.py is the pixel contract). Stone faces use the atlas marble (class MG, swatches 'm:<tone>')
# so carving and plain walls share one stone; the kit palette only paints people, plants and small things.
# Layout: everything is placed in two frames. The ROAD frame follows the city.json centreline of Dolmabahçe Cd +
# Beşiktaş Cd (nodes 2..7); the street wall's road face runs 10.95 m off it (sidewalk edge at 10.5). The COAST frame
# (a along the quay from (-295, -213), d inland) holds the palace, whose sea facade stands 20 m inland, the marble
# sea fence at 12.5 m (the public promenade along the quay stays open).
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
sys.path.insert(0, HERE)
import atlas_rects  # noqa: E402
import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from lm_lib import G, Col  # noqa: E402

GROUP, SLOT = "palace", 7
Z0 = 0.15            # land level in the grounds (sidewalk top too)
OFF = 10.95          # street wall road face, metres from the road centreline
rng = random.Random(1856)


RECTS = atlas_rects.pack()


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


def arch_pts(ac, R, spring, seg, a_from=math.pi, a_to=0.0):
    return [(ac + R * math.cos(a_from + (a_to - a_from) * i / seg), spring + R * math.sin(a_from + (a_to - a_from) * i / seg))
            for i in range(seg + 1)]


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
        picture(g, pts, [(0, 0), (1, 0), (1, 1), (0, 1)], "palm", shade=shade, two=True)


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


# ---------------------------------------------------------------- marble and carved pictures
# Stone tones as sRGB ratios on the veined marble picture (vertex colours are linear, hence the power).
TONES = {"white": (1.0, 1.0, 1.0), "grey": (0.87, 0.885, 0.90), "foot": (0.70, 0.71, 0.715), "warm": (1.0, 0.965, 0.90),
         "pave": (0.80, 0.78, 0.73), "court": (0.70, 0.52, 0.45), "red": (0.66, 0.26, 0.20), "lead": (0.56, 0.60, 0.65),
         "deep": (0.52, 0.53, 0.55)}
LIN = {k: tuple(c ** 2.2 for c in v) for k, v in TONES.items()}
# strips that repeat along a length: (motifs in the picture, metres per motif)
MOTIF = {"entab": (6, 0.86), "modil": (15, 0.44), "lattice": (8, 0.68), "cresting": (10, 0.46), "balusters": (9, 0.36),
         "railing": (8, 0.40), "archi": (16, 0.29)}


def picture(g, pts, uv, key, nrm=None, shade=1.0, smooth=False, two=False, tone="white"):
    """Polygon carrying an atlas picture; uv in 0..1 from its bottom left; shade: number or fn(world point)."""
    x, y, w, h = RECTS[key]
    pts, uv = [tuple(p) for p in pts], list(uv)
    if nrm is not None and kit_lib.dot(kit_lib.newell(pts), nrm) < 0:
        pts, uv = pts[::-1], uv[::-1]
    t = LIN[tone]

    def cols(q, k=1.0):
        out = []
        for p in q:
            c = g._col(p, (shade(p) if callable(shade) else shade) * k)
            out.append((c[0] * t[0], c[1] * t[1], c[2] * t[2], 1.0))
        return out

    uvs = [lm_lib.lm_uv(SLOT, x + u * w, y + (1.0 - v) * h) for u, v in uv]
    g._push(pts, uvs, cols(pts), lm_lib.SLOT_M_LM, smooth)
    if two:
        v = [Vector(p) for p in pts]
        n = Vector(kit_lib.newell(pts)).normalized()
        back = [tuple(q - n * 0.012) for q in v][::-1]
        g._push(back, uvs[::-1], cols(back, 0.82), lm_lib.SLOT_M_LM, smooth)


class MG(G):
    """kit_lib.G that also takes swatches 'm:<tone>': the atlas marble, laid flat on each face at 16 px per metre."""

    def face(s, pts, sw, nrm=None, zr=None, shade=1.0, smooth_=False, glob=None):
        if not sw.startswith("m:"):
            return super().face(pts, sw, nrm, zr, shade, smooth_, glob)
        q = [Vector(p) for p in pts]
        n = Vector(nrm) if nrm is not None else Vector(kit_lib.newell([tuple(p) for p in pts]))
        n.normalize()
        if abs(n.z) > 0.8:
            e1, e2 = Vector((1, 0, 0)), Vector((0, 1, 0))
        else:
            e1 = Vector((-n.y, n.x, 0)).normalized()
            e2 = Vector((0, 0, 1))
        us, vs = [p.dot(e1) for p in q], [p.dot(e2) for p in q]
        x, y, w, h = RECTS["marble"]
        out = []
        for c, size in ((us, w), (vs, h)):
            lo, d = min(c), max(c) - min(c)
            px = min(16.0, (size - 4) / max(d, 1e-6))
            free = max(0.0, size - 4 - d * px)
            off = 2 + free * (math.sin(lo * 12.9898 + n.x * 7.3 + n.y * 3.1) * 43758.5453 % 1.0)
            out.append([(off + (v - lo) * px) / size for v in c])
        picture(s, pts, list(zip(*out)), "marble", tuple(n), shade, smooth_, tone=sw[2:])


def pic(g, F, A0, A1, z0, z1, O, key, facing=1, crop=(0.0, 0.0, 1.0, 1.0), two=False, shade=1.0, tone="white", flip=False):
    """Picture on the plane O = const, upright as seen from the facing side; crop = (u0, v0, u1, v1), v up."""
    u0, v0, u1, v1 = crop
    if (facing > 0) != flip:
        u0, u1 = u1, u0
    picture(g, [F.p(A0, O, z0), F.p(A1, O, z0), F.p(A1, O, z1), F.p(A0, O, z1)], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], key,
            F.v(0, facing), shade, False, two, tone)


def pic_poly(g, F, pts, O, key, uvf, facing=1, shade=1.0, tone="white"):
    """Polygon [(a, z)] on the plane O = const; uvf(a, z) -> (u, v)."""
    picture(g, [F.p(a, O, z) for a, z in pts], [uvf(a, z) for a, z in pts], key, F.v(0, facing), shade, tone=tone)


def ribbon(g, P0, P1, Q1, Q0, key, nrm, shade=1.0, two=False, tone="white", smooth=False):
    """Repeating strip on the quad P0 -> P1 (foot), Q0 -> Q1 (top)."""
    P0, P1, Q0, Q1 = (Vector(p) for p in (P0, P1, Q0, Q1))
    nt, mod = MOTIF[key]
    n = max(1, round((P1 - P0).length / mod))
    k = 0
    while k < n:
        m = min(nt, n - k)
        a, b = k / n, (k + m) / n
        u = m / nt
        picture(g, [P0.lerp(P1, a), P0.lerp(P1, b), Q0.lerp(Q1, b), Q0.lerp(Q1, a)], [(0, 0), (u, 0), (u, 1), (0, 1)], key, nrm, shade,
                smooth, two, tone)
        k += m


def ribO(g, F, A0, A1, z0, z1, O, key, facing=1, two=False, shade=1.0, tone="white"):
    ribbon(g, F.p(A0, O, z0), F.p(A1, O, z0), F.p(A1, O, z1), F.p(A0, O, z1), key, F.v(0, facing), shade, two, tone)


def sweep(g, F, path, prof, closed=True, shade=1.0):
    """Moulding along a path [(A, O)] whose outside is on the left of travel; prof = [(d0, z0, d1, z1, picture or
    'm:tone')], d outwards. Corners are mitred."""
    n = len(path)
    P = [Vector(p) for p in path]
    segs = range(n if closed else n - 1)
    nor = []
    for i in segs:
        d = (P[(i + 1) % n] - P[i]).normalized()
        nor.append(Vector((-d.y, d.x)))
    M = []
    for i in range(n):
        a = nor[i - 1] if (closed or i > 0) else nor[0]
        b = nor[i % len(nor)] if (closed or i < n - 1) else nor[-1]
        M.append((a + b) / (1 + a.dot(b)))
    for i in segs:
        p, q, mp, mq = P[i], P[(i + 1) % n], M[i], M[(i + 1) % n]
        for d0, z0, d1, z1, kind in prof:
            a, b, c, e = p + mp * d0, q + mq * d0, q + mq * d1, p + mp * d1
            nr = F.v(nor[i].x * (z1 - z0), nor[i].y * (z1 - z0), -(d1 - d0))
            pts = [F.p(a.x, a.y, z0), F.p(b.x, b.y, z0), F.p(c.x, c.y, z1), F.p(e.x, e.y, z1)]
            if kind.startswith("m:") or kind not in MOTIF:
                g.face(pts, kind, nr, None, shade)
            else:
                ribbon(g, *pts, kind, nr, shade)


def cap_poly(g, F, path, z, sw, up=True, shade=1.0):
    g.face([F.p(a, o, z) for a, o in path], sw, (0, 0, 1 if up else -1), None, shade)


def rect_path(A0, A1, O0, O1):
    """Closed path round a rectangle, outside on the left of travel."""
    return [(A0, O1), (A1, O1), (A1, O0), (A0, O0)]


def vase(g, F, A, O, z, s=1.0, seg=6, cone=True, sw="m:white"):
    """Marble vase with a pine cone (the palace's finial)."""
    prof = [(0.29, 0.0), (0.12, 0.17), (0.41, 0.48), (0.46, 0.62), (0.17, 0.72)]
    prof += [(0.25, 0.90), (0.20, 1.10), (0.0, 1.48)] if cone else [(0.0, 0.80)]
    lathe(g, F, A, O, [(r * s, z + h * s) for r, h in prof], seg, sw, True)


def urn_cards(g, F, A, O, z, h, rot=0.0):
    """Two crossed cut-out urns: the small finials on the long walls."""
    w = h * RECTS["urn"][2] / RECTS["urn"][3]
    for k in range(2):
        Fk = F.sub(A, O, rot + math.pi / 4 + k * math.pi / 2)
        pic(g, Fk, -w / 2, w / 2, z, z + h, 0.0, "urn", 1, two=True)


def crossed(g, F, A, O, z, w, key, n=2, rot=0.0):
    h = w * RECTS[key][3] / RECTS[key][2]
    for k in range(n):
        pic(g, F.sub(A, O, rot + k * math.pi / n), -w / 2, w / 2, z, z + h, 0.0, key, 1, two=True)
    return h


def faces4(F, A, O, h):
    """Frames of the four faces of a square block, half-size h (their O = 0 on the face)."""
    return [F.sub(A, O + h), F.sub(A + h, O, -math.pi / 2), F.sub(A, O - h, math.pi), F.sub(A - h, O, math.pi / 2)]


def hood(g, F, c, half, z, rise, O, th=0.28, depth=0.55, seg=6, inner="tymp", back=False, tone="white"):
    """Segmental hood on the plane O (front at O + depth): moulded arch band, soffit, top, carved tympanum behind."""
    def arc(hw, rs):
        r = (hw * hw + rs * rs) / (2 * rs)
        a = math.asin(min(1.0, hw / r))
        if rs > hw:
            a = math.pi - a
        return [(c + r * math.sin(-a + 2 * a * i / seg), z + rs - r + r * math.cos(-a + 2 * a * i / seg)) for i in range(seg + 1)]
    out, inn = arc(half, rise), arc(half - th, rise - th)
    of = O + depth
    sw = "m:" + tone
    for i in range(seg):
        (a0, z0), (a1, z1), (b1, y1), (b0, y0) = out[i], out[i + 1], inn[i + 1], inn[i]
        polyO(g, F, [(b0, y0), (b1, y1), (a1, z1), (a0, z0)], of, sw, 1, 1.0)
        n = F.v(-(z1 - z0), 0, a1 - a0)
        g.face([F.p(a0, O - 0.05, z0), F.p(a1, O - 0.05, z1), F.p(a1, of, z1), F.p(a0, of, z0)], sw, n, None, 1.0)
        g.face([F.p(b0, O, y0), F.p(b1, O, y1), F.p(b1, of, y1), F.p(b0, of, y0)], sw, (-n[0], -n[1], -n[2]), None, 0.62)
    if inner:
        zt = z + rise - th
        uvf = lambda a, zz: (0.5 - (a - c) / (2 * (half - th)), (zz - z) / max(1e-6, zt - z))
        pic_poly(g, F, [(inn[0][0], z), (inn[-1][0], z)] + inn[::-1], O + 0.03, inner, uvf, 1, 0.92)


# ---------------------------------------------------------------- street wall bays
WALL_H = dict(plinth=0.75, body=5.0, cornice=5.5, rail0=5.72, rail1=6.5, top=6.66, lace=7.12, ped=6.95)
WING_H = dict(plinth=1.0, body=7.0, cornice=7.6, rail0=7.85, rail1=8.85, top=9.05, lace=9.6, ped=9.4)


def wall_bay(g, F, L, H, back=True):
    """One bay of the palace's street wall on frame F: A 0..L along the wall, road face at O = 0, body behind."""
    e = 0.02
    box(g, F, -e, L + e, -0.95, 0.16, -0.3, H["plinth"], "m:foot", 1.0, skip=("bot", "-A", "+A"))
    hgt = H["body"] - H["plinth"]
    w_full = hgt * 5.6 / 4.25
    cu = min(1.0, L / w_full) / 2
    crop = (0.5 - cu, 0.0, 0.5 + cu, 1.0) if L > 0.62 * hgt else (0.0, 0.0, min(0.2, L / w_full), 1.0)
    pic(g, F, -e, L + e, H["plinth"], H["body"], 0.0, "bay", 1, crop)
    if back:
        pic(g, F, -e, L + e, H["plinth"], H["body"], -0.8, "bay", -1, (0.0, 0.0, 0.2, 1.0), shade=0.92)
    zc = H["cornice"]
    zm = H["body"] + (zc - H["body"]) * 0.45
    ribO2(g, F, -e, L + e, 0.02, H["body"], 0.30, zm, "modil")
    box(g, F, -e, L + e, -1.05, 0.32, zm, zc, "m:white", 1.0, skip=("bot", "-A", "+A"))
    # balustrade: base rail, pierced marble, top rail, lace cresting
    box(g, F, -e, L + e, -0.62, -0.10, zc, H["rail0"], "m:white", 1.0, skip=("bot", "-A", "+A"))
    if L > 0.9:
        a0, a1 = 0.34, L - 0.34
        ribO(g, F, a0, a1, H["rail0"], H["rail1"], -0.36, "lattice", 1, two=True)
        ribO(g, F, a0, a1, H["top"], H["lace"], -0.36, "cresting", 1, two=True)
    box(g, F, -e, L + e, -0.60, -0.12, H["rail1"], H["top"], "m:white", 1.0, skip=("-A", "+A"))


def ribO2(g, F, A0, A1, O0, z0, O1, z1, key, shade=1.0):
    """Sloping strip: foot at (O0, z0), top at (O1, z1), facing out and down (a cornice's soffit)."""
    ribbon(g, F.p(A0, O0, z0), F.p(A1, O0, z0), F.p(A1, O1, z1), F.p(A0, O1, z1), key, F.v(0, z1 - z0, -(O1 - O0)), shade)


def shaft3(g, F, A, z0, z1, r, tone="white"):
    """Engaged column: three faces of an octagon standing on the wall face."""
    pts = [(A - r, 0.0), (A - r * 0.55, r * 0.95), (A + r * 0.55, r * 0.95), (A + r, 0.0)]
    for (a0, o0), (a1, o1) in zip(pts, pts[1:]):
        g.face([F.p(a0, o0, z0), F.p(a1, o1, z0), F.p(a1, o1, z1), F.p(a0, o0, z1)], "m:" + tone, F.v(-(o1 - o0), a1 - a0), None, 1.0, True)


def wall_pier(g, F, A, H, urn_on=True):
    """Coupled engaged columns on a common pedestal, their piece of cornice, the parapet die with a palmette or urn."""
    zp, zb, zc = H["plinth"], H["body"], H["cornice"]
    k = (zb - zp) / 4.25
    hw = 0.56 * k
    box(g, F, A - hw, A + hw, 0.0, 0.34, -0.3, zp + 0.42 * k, "m:grey", 0.95, skip=("bot", "-O"))
    for s in (-1, 1):
        a = A + s * 0.27 * k
        shaft3(g, F, a, zp + 0.42 * k, zb - 0.5 * k, 0.17 * k)
        pic(g, F, a - 0.25 * k, a + 0.25 * k, zb - 0.52 * k, zb, 0.21 * k, "capital", 1)
    box(g, F, A - hw - 0.02, A + hw + 0.02, 0.0, 0.40, zb, zb + (zc - zb) * 0.45, "m:white", 0.98, skip=("top", "-O"))
    box(g, F, A - hw - 0.12, A + hw + 0.12, 0.0, 0.50, zb + (zc - zb) * 0.45, zc, "m:white", 1.0, skip=("-O",))
    box(g, F, A - 0.36, A + 0.36, -0.74, 0.02, zc, H["ped"], "m:white", 1.0, skip=("bot",))
    if urn_on:
        urn_cards(g, F, A, -0.36, H["ped"], 1.15 * max(1.0, k * 0.9))
    else:
        pic(g, F, A - 0.36, A + 0.36, H["ped"], H["ped"] + 0.42, 0.0, "tymp", 1, two=True)


def run_wall(g, pts, H=WALL_H, urn_every=2, start_pier=True, end_pier=True, sag=0.06, lmax=5.6, back=True):
    """Wall along a polyline of road-face points (2D Vectors, the wall's body on the right of travel). Bays break
    where the line bends or every <= lmax metres."""
    br = [0]
    i = 0
    while i < len(pts) - 1:
        j = i + 1
        best = j
        while j < len(pts):
            a, b = pts[i], pts[j]
            L = (b - a).length
            if L > lmax:
                break
            ab = (b - a).normalized() if L > 1e-6 else Vector((1, 0))
            if any(abs((pts[k] - a).x * ab.y - (pts[k] - a).y * ab.x) > sag for k in range(i + 1, j)):
                break
            best = j
            j += 1
        br.append(best)
        i = best
    chords = [(pts[a], pts[b]) for a, b in zip(br, br[1:]) if (pts[b] - pts[a]).length > 0.2]
    for k, (a, b) in enumerate(chords):
        F = left_frame(a, b)
        L = (b - a).length
        wall_bay(g, F, L, H, back)
        if k > 0 or start_pier:
            wall_pier(g, F, 0.0, H, urn_on=(k % urn_every == 0))
        col_box(F, -0.05, L + 0.05, -0.85, 0.15, -0.6, 4.2)
    if chords and end_pier:
        a, b = chords[-1]
        wall_pier(g, left_frame(a, b), (b - a).length, H, urn_on=True)
    return chords


def left_frame(a, b):
    """Frame from a to b with +O on the left of travel (for the street wall: toward the road)."""
    return Fm(a, b - a)


def end_cap(g, F, A, H=WALL_H):
    """Free-standing pier closing a wall end."""
    box(g, F, A - 0.62, A + 0.62, -1.05, 0.36, -0.3, H["plinth"], "m:foot", 1.0, skip=("bot",))
    box(g, F, A - 0.52, A + 0.52, -0.95, 0.26, H["plinth"], H["body"], "m:white", 1.0, skip=("bot", "top"))
    for Ff in (F.sub(A, 0.27), F.sub(A, -0.96, math.pi)):
        pic(g, Ff, -0.36, 0.36, H["plinth"] + 0.2, H["body"] - 0.2, 0.012, "relief", 1)
    sweep(g, F, rect_path(A - 0.52, A + 0.52, -0.95, 0.26),
          [(0.02, H["body"], 0.24, H["body"] + 0.2, "modil"), (0.26, H["body"] + 0.2, 0.26, H["cornice"], "m:white")])
    cap_poly(g, F, rect_path(A - 0.78, A + 0.78, -1.21, 0.52), H["cornice"], "m:white")
    box(g, F, A - 0.42, A + 0.42, -0.77, 0.07, H["cornice"], H["ped"], "m:white", 1.0, skip=("bot",))
    vase(g, F, A, -0.35, H["ped"], 1.15, 8)


# ---------------------------------------------------------------- gates
def column(g, F, A, O, r, z0, z1, seg=10, cap=0.95, front_only=False):
    """Corinthian column (the caller builds its pedestal): moulded base, fluted shaft, painted capital on four faces."""
    if front_only:
        ang = [math.pi * (i / (seg // 2 + 1)) for i in range(seg // 2 + 2)]
        n = len(ang) - 1
    else:
        ang = [2 * math.pi * i / seg for i in range(seg + 1)]
        n = seg
    P = lambda rr, z, a: F.p(A + rr * math.cos(a), O + rr * math.sin(a), z)
    zb0, zb1, zs = z0, z0 + 0.16, z0 + 0.36
    zt = z1 - cap
    for i in range(n):
        a0, a1 = ang[i], ang[i + 1]
        am = (a0 + a1) / 2
        nr = F.v(math.cos(am), math.sin(am))
        g.face([P(r * 1.3, zb0, a0), P(r * 1.3, zb0, a1), P(r * 1.3, zb1, a1), P(r * 1.3, zb1, a0)], "m:white", nr, None, 0.95, True)
        g.face([P(r * 1.3, zb1, a0), P(r * 1.3, zb1, a1), P(r, zs, a1), P(r, zs, a0)], "m:white", (nr[0], nr[1], 0.7), None, 1.0, True)
        u = (i % 2) * 0.5
        picture(g, [P(r, zs, a0), P(r, zs, a1), P(r * 0.88, zt, a1), P(r * 0.88, zt, a0)],
                [(u, 0), (u + 0.5, 0), (u + 0.5, 1), (u, 1)], "flutes", nr, 1.0, True)
        g.face([P(r * 0.98, zt, a0), P(r * 0.98, zt, a1), P(r * 1.12, z1 - 0.12, a1), P(r * 1.12, z1 - 0.12, a0)], "m:grey", nr, None, 0.8, True)
    q = r * 1.24
    fr = faces4(F, A, O, q)
    for Fx in fr[:1] + (fr[1:2] + fr[3:] if front_only else fr[1:]):
        pic(g, Fx, -q * 1.08, q * 1.08, zt - 0.03, z1 - 0.06, 0.0, "capital", 1)
    box(g, F, A - r * 1.42, A + r * 1.42, O - r * 1.42, O + r * 1.42, z1 - 0.12, z1, "m:white", 1.0)


GATES = {
    "saltanat": dict(W=10.35, D=3.4, R=2.7, spring=5.95, ped=1.5, cap=9.7, cols=[(9.55, 0.42), (8.42, 0.42), (4.75, 0.46)],
                     groups=[(7.80, 10.45), (4.05, 5.45)], span=4.0, blind=None, coffer="coffer"),
    "hazine": dict(W=12.7, D=3.4, R=2.6, spring=6.75, ped=1.6, cap=10.45, cols=[(12.0, 0.44), (4.95, 0.45), (3.74, 0.45)],
                   groups=[(11.32, 12.8), (3.05, 5.64)], span=3.3, blind=(8.5, 1.8, 6.1), coffer="coffer_r"),
}
ENT = 1.42           # architrave + frieze (picture 'entab')
CORN = 0.72          # soffit + fascia
P0, P1 = 0.16, 1.20  # how far the entablature stands out over the wall / over the columns


def gate_path(spec):
    """Entablature line: breaks forward over the columns on both faces."""
    D = spec["D"]
    W = spec["W"] + 0.1
    grp = sorted([(a, b) for a, b in spec["groups"]] + [(-b, -a) for a, b in spec["groups"]])
    front = []
    for a, b in grp:
        a, b = max(a, -W), min(b, W)
        front += ([] if a <= -W + 1e-6 else [(a, P0)]) + [(a, P1), (b, P1)] + ([] if b >= W - 1e-6 else [(b, P0)])
    back = [(-a, -D - o) for a, o in front]
    return front + back


def gate_face(g, F, spec, kind, side):
    """One face of a gate (F: the face plane at O = 0, outwards +O)."""
    W, R, sp, cap, ped = spec["W"], spec["R"], spec["spring"], spec["cap"], spec["ped"]
    top = lambda p: 1.0 - 0.30 * max(0.0, min(1.0, (p[2] - Z0 - cap + 1.6) / 1.6))      # shade under the entablature
    deep = lambda p: 0.80 * top(p)
    seg = 16 if side == "front" else 10
    span = spec["span"]
    hs = cap - sp
    # spandrels with the arch cut out, jamb strips under them
    pts = arch_pts(0.0, R + 0.12, sp, seg)
    uvs = lambda a, z: (min(1.0, abs(a) / span), (z - sp) / hs)
    for (a, z), (b, w) in zip(pts, pts[1:]):
        pic_poly(g, F, [(a, z), (b, w), (b, cap), (a, cap)], 0.0, "spandrel", uvs, 1, top)
    for s in (-1, 1):
        a0, a1 = sorted((s * (R + 0.12), s * span))
        pic_poly(g, F, [(a0, sp), (a1, sp), (a1, cap), (a0, cap)], 0.0, "spandrel", uvs, 1, top)
        quadO(g, F, a0, a1, 0.0, sp, 0.0, "m:grey", 1, 0.95)
        b0, b1 = sorted((s * (R + 0.18), s * (span - 0.06)))
        if b1 - b0 > 0.4:
            pic(g, F, b0, b1, ped + 0.1, sp - 0.5, 0.05, "relief", 1)
            box(g, F, b0, b1, 0.0, 0.05, ped + 0.1, sp - 0.5, "m:white", 1.0, skip=("bot", "-O", "+O"))
        box(g, F, a0 - 0.02, a1 + 0.02, 0.0, 0.24, sp - 0.42, sp, "m:white", 1.0, skip=("-O",))
        box(g, F, a0 - 0.02, a1 + 0.02, 0.0, 0.20, -0.3, ped, "m:foot", 1.0, skip=("bot", "-O"))
    # archivolt in relief: carved face, outer edge, keystone
    d = 0.17
    a_in, a_out = arch_pts(0.0, R, sp, seg), arch_pts(0.0, R + 0.52, sp, seg)
    for i in range(seg):
        u0, u1 = (i % 8) / 8, (i % 8 + 1) / 8
        picture(g, [F.p(a_in[i][0], d, a_in[i][1]), F.p(a_in[i + 1][0], d, a_in[i + 1][1]), F.p(a_out[i + 1][0], d, a_out[i + 1][1]),
                    F.p(a_out[i][0], d, a_out[i][1])], [(u0, 0), (u1, 0), (u1, 1), (u0, 1)], "archi", F.v(0, 1), 1.0)
        m = math.pi * (1 - (i + 0.5) / seg)
        g.face([F.p(a_out[i][0], 0, a_out[i][1]), F.p(a_out[i + 1][0], 0, a_out[i + 1][1]), F.p(a_out[i + 1][0], d, a_out[i + 1][1]),
                F.p(a_out[i][0], d, a_out[i][1])], "m:white", F.v(math.cos(m), 0, math.sin(m)), None, 0.95)
    zk = sp + R
    kh = min(1.55, cap - zk + 0.35)
    box(g, F, -0.34, 0.34, 0.0, 0.38, zk - 0.12, zk + kh - 0.35, "m:white", 1.0, skip=("-O",))
    pic(g, F, -0.68, 0.68, zk - 0.42, zk - 0.42 + 1.75, 0.42, "cartouche", 1, two=True)
    # wall between the columns
    if kind == "saltanat":
        for s in (-1, 1):
            quadO(g, F, *sorted((s * span, s * 5.55)), 0.0, cap, 0.0, "m:grey", 1, deep)
            quadO(g, F, *sorted((s * 7.72, s * W)), 0.0, cap, 0.0, "m:grey", 1, deep)
            a0, a1 = sorted((s * 5.55, s * 7.72))
            pic(g, F, a0, a1, ped + 0.15, cap - 0.35, 0.0, "panel", 1, shade=top)
            quadO(g, F, a0, a1, cap - 0.35, cap, 0.0, "m:white", 1, 0.7)
            box(g, F, a0, a1, 0.0, 0.16, -0.3, ped + 0.15, "m:foot", 1.0, skip=("bot", "-O"))
            for b in (a0, a1):
                box(g, F, b - 0.13, b + 0.13, 0.0, 0.18, ped, cap - 0.2, "m:white", 1.0, skip=("bot", "top", "-O"))
            box(g, F, a0, a1, 0.0, 0.14, cap - 0.42, cap - 0.2, "m:white", 1.0, skip=("-O",))
    else:
        nc, nr_, ns = spec["blind"]
        for s in (-1, 1):
            quadO(g, F, *sorted((s * span, s * 5.7)), 0.0, cap, 0.0, "m:grey", 1, deep)
            quadO(g, F, *sorted((s * 11.3, s * W)), 0.0, cap, 0.0, "m:grey", 1, deep)
            c = s * nc
            x0, x1 = c - 2.2, c + 2.2
            zt = ns + 3.9
            ap = arch_pts(c, nr_, ns, 10)
            tuv = lambda a, z, c=c: ((a - c) / 4.4 + 0.5, (z - ns) / 3.9)
            for (a, z), (b, w) in zip(ap, ap[1:]):
                pic_poly(g, F, [(a, z), (b, w), (b, zt), (a, zt)], 0.0, "trophy", tuv, 1, top)
            for a, b in ((x0, c - nr_), (c + nr_, x1)):
                pic_poly(g, F, [(a, ns), (b, ns), (b, zt), (a, zt)], 0.0, "trophy", tuv, 1, top)
                quadO(g, F, a, b, 0.0, ns, 0.0, "m:grey", 1, 0.95)
            quadO(g, F, x0, x1, zt, cap, 0.0, "m:white", 1, 0.72)
            box(g, F, x0, x1, 0.0, 0.10, zt - 0.05, zt + 0.14, "m:white", 1.0, skip=("-O",))
            for a, b in ((s * 5.7, x0 if s > 0 else x1), (s * 11.3, x1 if s > 0 else x0)):
                a, b = sorted((a, b))
                quadO(g, F, a, b, 0.0, cap, 0.0, "m:grey", 1, top)
                if b - a > 0.45:
                    pic(g, F, a + 0.04, b - 0.04, ped + 0.2, cap - 0.3, 0.05, "relief", 1, shade=top)
            # niche: jambs, back wall, shell half-dome, sill, archivolt
            dn, zs = -0.75, 1.75
            for i in range(10):
                (a, z), (b, w) = ap[i], ap[i + 1]
                m = math.pi * (1 - (i + 0.5) / 10)
                g.face([F.p(a, dn, z), F.p(b, dn, w), F.p(b, 0, w), F.p(a, 0, z)], "m:grey", F.v(-math.cos(m), 0, -math.sin(m)), None, 0.55)
            for t in (-1, 1):
                a = c + t * nr_
                g.face([F.p(a, dn, zs), F.p(a, 0, zs), F.p(a, 0, ns), F.p(a, dn, ns)], "m:grey", F.v(-t, 0), None, 0.8)
            for k in range(3):
                pic(g, F, c - nr_ + k * nr_ * 2 / 3, c - nr_ + (k + 1) * nr_ * 2 / 3, zs, ns, dn, "flutes", 1, shade=0.86)
            box(g, F, c - nr_, c + nr_, dn, dn + 0.12, ns - 0.22, ns, "m:white", 0.9, skip=("-O", "-A", "+A"))
            vase(g, F, c, dn + 0.50, zs, 1.1, 6)
            picture(g, [F.p(c - nr_, dn + 0.02, ns), F.p(c + nr_, dn + 0.02, ns), F.p(c + nr_, dn + 0.02, ns + nr_), F.p(c - nr_, dn + 0.02, ns + nr_)],
                    [(0, 0), (1, 0), (1, 1), (0, 1)], "shell", F.v(0, 1), 0.9)
            polyO(g, F, [(c - nr_, ns), (c + nr_, ns)] + arch_pts(c, nr_, ns, 10, 0.0, math.pi), dn, "m:grey", 1, 0.8)
            box(g, F, c - nr_, c + nr_, dn, 0.22, 1.5, zs, "m:white", 1.0, skip=("bot", "-O"))
            box(g, F, x0, x1, 0.0, 0.16, -0.3, 1.5, "m:foot", 1.0, skip=("bot", "-O"))
            o2 = arch_pts(c, nr_ + 0.34, ns, 10)
            for i in range(10):
                u0, u1 = (i % 5) / 5, (i % 5 + 1) / 5
                picture(g, [F.p(ap[i][0], 0.09, ap[i][1]), F.p(ap[i + 1][0], 0.09, ap[i + 1][1]), F.p(o2[i + 1][0], 0.09, o2[i + 1][1]),
                            F.p(o2[i][0], 0.09, o2[i][1])], [(u0, 0), (u1, 0), (u1, 1), (u0, 1)], "archi", F.v(0, 1), 1.0)
    # columns on their pedestals
    for A, r in spec["cols"]:
        for s in (-1, 1):
            a, Oc = s * A, 0.70
            q = r + 0.26
            box(g, F, a - q, a + q, 0.0, Oc + q, -0.3, 0.32, "m:foot", 1.0, skip=("bot", "-O"))
            box(g, F, a - q + 0.08, a + q - 0.08, 0.0, Oc + q - 0.08, 0.32, ped - 0.2, "m:grey", 1.0, skip=("bot", "-O", "top"))
            pic(g, F, a - 0.3, a + 0.3, 0.5, 1.1, Oc + q - 0.068, "rosette", 1)
            box(g, F, a - q, a + q, 0.0, Oc + q, ped - 0.2, ped, "m:white", 1.0, skip=("-O",))
            column(g, F, a, Oc, r, ped, cap, 10, front_only=side != "front")
            box(g, F, a - r * 0.95, a + r * 0.95, 0.0, 0.12, ped, cap, "m:grey", 0.85, skip=("bot", "top", "-O"))


def leaves(g, F, spec, kind):
    """The white-and-gilt iron leaves: closed at the Saltanat Kapısı, folded open at the visitors' Hazine Kapısı."""
    R = spec["R"]
    H = (spec["spring"] + R) * 0.905
    zs = H * (1 - 0.235)
    for s in (-1, 1):
        if kind == "saltanat":
            Fl = F.sub(0.0, -spec["D"] * 0.42)
            a0, a1 = sorted((s * 0.02, s * (R - 0.02)))
            pic(g, Fl, a0, a1, 0.06, H, 0.0, "leaf", 1, two=True)
            for a in (0.05, R - 0.08):                      # stiles: iron you can see the thickness of
                box(g, Fl, s * a - 0.07, s * a + 0.07, -0.08, 0.08, 0.05, zs + 0.05, "white", 0.92, skip=("bot",))
        else:
            th = math.radians(68)
            hinge = F.p(s * (R - 0.10), -0.75)
            d = F.v(-s * math.cos(th), -math.sin(th))
            Fl = Fm(hinge[:2], d[:2])
            pic(g, Fl, 0.0, R - 0.05, 0.06, H, 0.0, "leaf", 1, two=True)
            for a in (0.0, R - 0.05):
                box(g, Fl, a - 0.07, a + 0.07, -0.08, 0.08, 0.05, zs + 0.05, "white", 0.92, skip=("bot",))


def gate_block(g, F, kind):
    """Triumphal-arch gate (front plane O = 0 facing +O, back at O = -D)."""
    spec = GATES[kind]
    W, D, R, sp, cap = spec["W"], spec["D"], spec["R"], spec["spring"], spec["cap"]
    Fb = F.flip(-D)
    gate_face(g, F, spec, kind, "front")
    gate_face(g, Fb, spec, kind, "back")
    for s in (-1, 1):
        g.face([F.p(s * W, 0, -0.3), F.p(s * W, -D, -0.3), F.p(s * W, -D, cap), F.p(s * W, 0, cap)], "m:grey", F.v(s, 0), None, 0.95)
    # passage: coffered vault, relief strips on the jambs, stone floor
    d = 0.17
    seg = 10
    pts = arch_pts(0.0, R, sp, seg)
    for i in range(seg):
        (a, z), (b, w) = pts[i], pts[i + 1]
        m = math.pi * (1 - (i + 0.5) / seg)
        n = F.v(-math.cos(m), 0, -math.sin(m))
        reps = 2 if kind == "hazine" else 1
        vr = (0.0, 0.5) if i % 2 else (0.5, 1.0)
        vr = vr if kind == "hazine" else (0.0, 1.0)
        for k in range(reps):
            o0, o1 = d - (D + 2 * d) * k / reps, d - (D + 2 * d) * (k + 1) / reps
            picture(g, [F.p(a, o0, z), F.p(b, o0, w), F.p(b, o1, w), F.p(a, o1, z)], [(0, vr[0]), (0, vr[1]), (1, vr[1]), (1, vr[0])],
                    spec["coffer"], n, 0.72)
    for s in (-1, 1):
        a = s * R
        g.face([F.p(a, d, -0.3), F.p(a, -D - d, -0.3), F.p(a, -D - d, sp), F.p(a, d, sp)], "m:grey", F.v(-s, 0), None, 0.78)
        Fj = Fm(F.p(a, -D / 2)[:2], F.v(0, s)[:2])
        for c in (-1.05, 0.0, 1.05):
            pic(g, Fj, c - 0.42, c + 0.42, 1.0, sp - 0.4, 0.02, "relief", 1, shade=0.82)
    leaves(g, F, spec, kind)
    # entablature with ressauts, modillion cornice, sloping top
    path = gate_path(spec)
    z1, z2 = cap + ENT, cap + ENT + CORN
    sweep(g, F, path, [(0.0, cap, 0.0, z1, "entab"), (0.0, z1, 0.40, z1 + 0.30, "modil"), (0.44, z1 + 0.30, 0.50, z2 - 0.08, "m:white"),
                       (0.50, z2 - 0.08, 0.10, z2, "m:grey")])
    cap_poly(g, F, path, cap, "m:grey", False, 0.55)
    grow = [(a + math.copysign(0.10, a), o + (0.10 if o > -D / 2 else -0.10)) for a, o in path]
    cap_poly(g, F, grow, z2, "m:grey")
    if kind == "saltanat":
        attic_saltanat(g, F, Fb, spec, z2)
    else:
        attic_hazine(g, F, Fb, spec, z2)
    for s in (-1, 1):
        a0, a1 = sorted((s * R, s * (W + 0.35)))
        col_box(F, a0, a1, -D - 1.42, 1.42, -0.6, 9.7)
    col_box(F, -R, R, -D * 0.42 - 0.12, -D * 0.42 + 0.12, -0.6, 7.0) if kind == "saltanat" else col_box(F, -R, R, -D - 0.2, -D, -0.6, 4.0)


def balustrade(g, F, D, a0, a1, z, key="lattice", h=1.25):
    """Attic balustrade on both faces with its lace cresting."""
    for O, fac in ((0.05, 1), (-D - 0.05, -1)):
        box(g, F, a0, a1, O - 0.24, O + 0.24, z - 0.10, z + 0.26, "m:white", 1.0, skip=("bot", "-A", "+A"))
        ribO(g, F, a0, a1, z + 0.26, z + 0.26 + h, O, key, fac, two=True)
        box(g, F, a0, a1, O - 0.26, O + 0.26, z + 0.26 + h, z + 0.46 + h, "m:white", 1.0, skip=("-A", "+A"))
        ribO(g, F, a0, a1, z + 0.46 + h, z + 1.0 + h, O, "cresting", fac, two=True)


def aedicule(g, F, A, O, z, w, h, s=0.8, seg=8):
    """Attic aedicule: carved faces with round hoods on four sides, a curved cap and a vase with a pine cone."""
    q = w / 2
    v = 0.685                         # the picture's wall part; above it the hood is cut out
    box(g, F, A - q + 0.02, A + q - 0.02, O - q + 0.02, O + q - 0.02, z, z + h * v, "m:grey", 0.9, skip=("bot", "+O", "-O", "+A", "-A"))
    for Fx in faces4(F, A, O, q):
        pic(g, Fx, -q, q, z, z + h, 0.0, "pinn", 1)
    r = q * math.sqrt(2)
    lathe(g, F, A, O, [(r * 0.98, z + h * v), (r * 0.72, z + h * 0.92), (r * 0.36, z + h * 1.02)], 4, "m:white", False, 0.95, rot=math.pi / 4 + math.atan2(F.t.y, F.t.x))
    vase(g, F, A, O, z + h * 1.0, s, seg)


def tugra_block(g, F, Fb, D, half, z, zc_oval, wo, top, back="clock"):
    """The crest's body: carved block with the gilt tuğra to the street and a clock to the garden."""
    f = 0.45
    box(g, F, -half, half, -D - f, f, z, top, "m:white", 1.0, skip=("bot",))
    ho = wo * RECTS["tugra"][3] / RECTS["tugra"][2]
    for Fx in (F, Fb):
        ring_o = f + 0.10
        # oval marble frame standing off the block, leaf spray and garland round it
        seg = 12
        for i in range(seg):
            t0, t1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            tm = (t0 + t1) / 2
            E = lambda k, t: (math.cos(t) * (wo / 2 + k), zc_oval + math.sin(t) * (ho / 2 + k))
            polyO(g, Fx, [E(-0.04, t0), E(-0.04, t1), E(0.26, t1), E(0.26, t0)], ring_o, "m:white", 1, 1.0)
            a, b = E(0.26, t0), E(0.26, t1)
            g.face([Fx.p(a[0], f, a[1]), Fx.p(b[0], f, b[1]), Fx.p(b[0], ring_o, b[1]), Fx.p(a[0], ring_o, a[1])], "m:white",
                   Fx.v(math.cos(tm), 0, math.sin(tm)), None, 0.9)
    pic(g, F, -wo / 2, wo / 2, zc_oval - ho / 2, zc_oval + ho / 2, f + 0.13, "tugra", 1)
    if back == "clock":
        pic(g, Fb, -ho / 2, ho / 2, zc_oval - ho / 2, zc_oval + ho / 2, f + 0.13, "clock", 1)
    else:
        pic(g, Fb, -wo / 2, wo / 2, zc_oval - ho / 2, zc_oval + ho / 2, f + 0.13, "tugra", 1)
    for Fx in (F, Fb):
        gw = wo * 1.15
        pic(g, Fx, -gw / 2, gw / 2, zc_oval - ho / 2 - 0.62, zc_oval - ho / 2 + 0.05, f + 0.16, "garland", 1)
        shw = wo * 0.7
        pic(g, Fx, -shw / 2, shw / 2, zc_oval + ho / 2 + 0.05, zc_oval + ho / 2 + 0.05 + shw / 2, f + 0.12, "shell", 1)


def attic_saltanat(g, F, Fb, spec, z):
    """Balustrades, aedicules over the columns, the tuğra block between two higher aedicules, the heaped crest.
    The cornice top slopes down outwards: what stands on it starts 0.10 lower."""
    D = spec["D"]
    for s in (-1, 1):
        balustrade(g, F, D, *sorted((s * 2.75, s * 4.0)), z)
        balustrade(g, F, D, *sorted((s * 5.5, s * 7.7)), z)
        for O, big in ((0.42, True), (-D - 0.42, False)):
            for c, w, h, k, st in ((4.75, 1.36, 2.5, 0.85, 1.35), (9.1, 1.75, 2.9, 1.05, 1.0)):
                q = w / 2 + 0.12
                box(g, F, s * c - q, s * c + q, O - q, O + q, z - 0.10, z + st, "m:white", 1.0, skip=("bot",))
                aedicule(g, F, s * c, O, z + st, w, h, k, 8 if big else 5)
        # wall linking the outer die to the corner so the attic has no gap seen from the side
        box(g, F, *sorted((s * 8.4, s * 9.8)), -D + 0.2, -0.2, z - 0.10, z + 1.7, "m:grey", 0.95, skip=("bot", "-O", "+O"))
    half = 2.7
    top = z + 3.75
    box(g, F, -half - 0.12, half + 0.12, -D - 0.62, 0.62, z - 0.10, z + 0.75, "m:grey", 0.96, skip=("bot",))
    for Fx in (F, Fb):
        for s in (-1, 1):
            pic(g, Fx, s * 1.62 - 0.40, s * 1.62 + 0.40, z + 0.92, z + 1.72, 0.47, "rosette", 1)
            box(g, Fx, s * 2.36 - 0.30, s * 2.36 + 0.30, 0.45, 0.62, z + 0.75, top, "m:white", 1.0, skip=("bot", "top", "-O"))
            pic(g, Fx, s * 2.36 - 0.24, s * 2.36 + 0.24, z + 0.85, top - 0.1, 0.635, "relief", 1)
    tugra_block(g, F, Fb, D, half, z + 0.75, z + 2.35, 2.45, top)
    sweep(g, F, rect_path(-half, half, -D - 0.45, 0.45), [(0.0, top, 0.24, top + 0.18, "modil"), (0.28, top + 0.18, 0.28, top + 0.36, "m:white")])
    cap_poly(g, F, rect_path(-half - 0.28, half + 0.28, -D - 0.73, 0.73), top + 0.36, "m:grey")
    zt = top + 0.36
    for s in (-1, 1):
        for O in (0.05, -D - 0.05):
            aedicule(g, F, s * 2.25, O, zt, 0.98, 1.75, 0.70, 6)
    crest_heap(g, F, D, zt, 3.6)
    cyl(g, F, 0.0, -D / 2, zt + 2.6, zt + 5.0, 0.05, 5, "metal_light", smooth=False)


def crest_heap(g, F, D, z, w):
    """The carved heap over a tuğra: two faces of the crest picture, their thickness, a cross card for the side view."""
    h = w * RECTS["crest"][3] / RECTS["crest"][2]
    for O, fac in ((-0.05, 1), (-D + 0.05, -1)):
        pic(g, F, -w / 2, w / 2, z, z + h, O, "crest", fac, two=True)
    box(g, F, -w * 0.30, w * 0.30, -D + 0.12, -0.12, z, z + h * 0.42, "m:grey", 0.9, skip=("bot",))
    Fs = F.sub(0.0, -D / 2, math.pi / 2)
    pic(g, Fs, -w * 0.42, w * 0.42, z, z + h * 0.94, 0.0, "crest", 1, two=True)
    vase(g, F, 0.0, -D / 2, z + h * 0.52, w * 0.33, 8)


def attic_hazine(g, F, Fb, spec, z):
    """Inscription block with the tuğra aedicule and broken scroll pediment, side crests with garlanded roundels over
    the coupled columns, balustrades and end vases (refs/hazine_kapisi/01, 02, 04)."""
    D = spec["D"]
    for s in (-1, 1):
        balustrade(g, F, D, *sorted((s * 5.75, s * 11.35)), z, "lattice", 1.35)
        # end die
        box(g, F, s * 12.02 - 0.72, s * 12.02 + 0.72, -D - 1.05, 1.05, z - 0.10, z + 1.9, "m:white", 1.0, skip=("bot",))
        for Fx, t in ((F, 1), (Fb, -1)):
            pic(g, Fx, t * s * 12.02 - 0.45, t * s * 12.02 + 0.45, z + 0.5, z + 1.4, 1.06, "rosette", 1)
        for O in (0.35, -D - 0.35):
            vase(g, F, s * 12.02, O, z + 1.9, 1.35, 8 if O > 0 else 5)
        # side crest over the pair
        c = s * 4.35
        w, h = 2.45, 2.86
        box(g, F, c - w / 2 - 0.12, c + w / 2 + 0.12, -D - 1.12, 1.12, z - 0.10, z + 0.45, "m:white", 1.0, skip=("bot",))
        z1 = z + 0.45
        box(g, F, c - w / 2, c + w / 2, -D - 1.0, 1.0, z1, z1 + h, "m:grey", 0.95, skip=("bot", "+O", "-O"))
        pic(g, F, c - w / 2, c + w / 2, z1, z1 + h, 1.0, "hside", 1)
        pic(g, Fb, -c - w / 2, -c + w / 2, z1, z1 + h, 1.0, "hside", 1)
        for Fx, a in ((F, c), (Fb, -c)):
            hood(g, Fx, a, w / 2 + 0.05, z1 + h - 0.55, 1.25, 1.0, 0.22, 0.24, 6, inner=None)
            pic_poly(g, Fx, [(a - w / 2 + 0.2, z1 + h), (a + w / 2 - 0.2, z1 + h), (a, z1 + h + 0.55)], 1.02, "marble", lambda p, q: (0.5, 0.5), 1)
        vase(g, F, c, 0.25, z1 + h + 0.35, 1.45, 8)
        for t in (-1, 1):
            vase(g, F, c + t * 0.95, 0.72, z1 + h, 0.78, 6)
        vase(g, F, c, -D - 0.25, z1 + h + 0.35, 1.2, 5)
    half = 2.95
    box(g, F, -half - 0.1, half + 0.1, -D - 0.55, 0.55, z - 0.10, z + 0.42, "m:grey", 0.95, skip=("bot",))
    box(g, F, -half, half, -D - 0.45, 0.45, z + 0.42, z + 1.95, "m:white", 1.0, skip=("bot",))
    for Fx in (F, Fb):
        pic(g, Fx, -2.45, 2.45, z + 0.78, z + 1.55, 0.47, "inscription", 1)
    zi = z + 1.95
    sweep(g, F, rect_path(-half, half, -D - 0.45, 0.45), [(0.0, zi, 0.16, zi + 0.10, "m:white"), (0.16, zi + 0.10, 0.16, zi + 0.24, "m:white")])
    cap_poly(g, F, rect_path(-half - 0.16, half + 0.16, -D - 0.61, 0.61), zi + 0.24, "m:grey")
    z2 = zi + 0.24
    top = z2 + 3.1
    tugra_block(g, F, Fb, D, 2.2, z2, z2 + 1.62, 2.4, top)
    for s in (-1, 1):
        for O in (0.30, -D - 0.30):
            q = 0.36
            box(g, F, s * 2.5 - q, s * 2.5 + q, O - q, O + q, z2, top - 0.1, "m:white", 1.0, skip=("bot",))
            for Fx in faces4(F, s * 2.5, O, q)[:3 if O > 0 else 4]:
                pic(g, Fx, -q + 0.04, q - 0.04, z2 + 0.1, top - 0.3, 0.012, "relief", 1)
            box(g, F, s * 2.5 - q - 0.12, s * 2.5 + q + 0.12, O - q - 0.12, O + q + 0.12, top - 0.1, top + 0.16, "m:white", 1.0)
            vase(g, F, s * 2.5, O, top + 0.16, 1.05, 8 if O > 0 else 5)
    # broken pediment: two rising quarter scrolls either side of the crowning vase
    for Fx in (F, Fb):
        for s in (-1, 1):
            n = 7
            ro, ri = 1.75, 1.35
            cx = s * 0.42
            arc = lambda r, i: (cx + s * r * math.cos(math.pi / 2 * i / n), top + r * 0.98 * math.sin(math.pi / 2 * i / n))
            for i in range(n):
                a, b, c_, e = arc(ri, i), arc(ri, i + 1), arc(ro, i + 1), arc(ro, i)
                polyO(g, Fx, [a, b, c_, e], 0.52, "m:white", 1, 1.0)
                t = math.pi / 2 * (i + 0.5) / n
                nn = (s * math.cos(t), math.sin(t))
                g.face([Fx.p(e[0], -0.6, e[1]), Fx.p(c_[0], -0.6, c_[1]), Fx.p(c_[0], 0.52, c_[1]), Fx.p(e[0], 0.52, e[1])], "m:white",
                       Fx.v(nn[0], 0, nn[1]), None, 1.0)
                g.face([Fx.p(a[0], -0.2, a[1]), Fx.p(b[0], -0.2, b[1]), Fx.p(b[0], 0.52, b[1]), Fx.p(a[0], 0.52, a[1])], "m:grey",
                       Fx.v(-nn[0], 0, -nn[1]), None, 0.6)
            Fr = Fx.sub(cx, 0.0)
            pic(g, Fr, -0.46, 0.46, top + 1.1, top + 2.02, 0.55, "rosette", 1, two=True)
        fill = [(-1.8, top), (1.8, top), (1.45, top + 0.95), (0.42, top + 1.35), (-0.42, top + 1.35), (-1.45, top + 0.95)]
        polyO(g, Fx, fill, 0.25, "m:grey", 1, 0.85)
    box(g, F, -0.62, 0.62, -D / 2 - 0.62, -D / 2 + 0.62, top, top + 1.7, "m:white", 1.0, skip=("bot",))
    box(g, F, -0.62, 0.62, -0.45, 0.60, top, top + 1.55, "m:white", 1.0, skip=("bot",))
    vase(g, F, 0.0, 0.05, top + 1.55, 2.3, 10)
    for s in (-1, 1):
        crossed(g, F, s * 1.25, 0.0, top + 1.15, 1.1, "garland", 1)
    vase(g, F, 0.0, -D - 0.05, top + 1.4, 1.6, 6)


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
        picture(g, pts, [(0, 0), (1, 0), (1, 1), (0, 1)], key)
        g.face([tuple(Vector(p) - Vector(F.v(0, s * 0.02))) for p in pts[::-1]], "metal", F.v(0, -s, 0.2), zr, 0.8)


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
    for (q0, q1, u0, u1) in ((p0, pm, 0, 0.5), (pm, p1, 0.5, 1.0)):
        pts = [q0, q1, tuple(Vector(q1) + up), tuple(Vector(q0) + up)]
        picture(g, pts, [(u0, 0), (u1, 0), (u1, 1), (u0, 1)], "flag", two=True)
    col_box(F, A - 0.35, A + 0.35, O - 0.35, O + 0.35, -0.6, 3.0)


def pavilion(g, F, A, O, size=6.2):
    """Corner pavilion (refs/saltanat_kapisi/07, 11, 13): arched ground stage under round hoods, a narrower carved stage
    with oval rosettes and corner vases, a curved cap with the carved heap on top."""
    h = size / 2
    zb, zt = 1.0, 7.5
    box(g, F, A - h - 0.16, A + h + 0.16, O - h - 0.16, O + h + 0.16, -0.3, zb, "m:foot", 1.0, skip=("bot",))
    for Ff in faces4(F, A, O, h):
        pic(g, Ff, -h, h, zb - 0.2, zt, 0.0, "pavface", 1)
        for s in (-1, 1):
            a0, a1 = sorted((s * (h - 0.62), s * (h + 0.10)))
            box(g, Ff, a0, a1, 0.0, 0.14, zb, zt, "m:white", 1.0, skip=("bot", "top", "-O"))
            pic(g, Ff, a0 + 0.04, a1 - 0.04, zt - 0.95, zt, 0.17, "capital", 1)
    path = rect_path(A - h - 0.1, A + h + 0.1, O - h - 0.1, O + h + 0.1)
    z1 = zt + 0.95
    sweep(g, F, path, [(0.06, zt, 0.06, z1 - 0.28, "entab"), (0.06, z1 - 0.28, 0.42, z1 - 0.06, "modil"), (0.46, z1 - 0.06, 0.46, z1 + 0.16, "m:white")])
    e = 0.56
    cap_poly(g, F, rect_path(A - h - e, A + h + e, O - h - e, O + h + e), z1 + 0.16, "m:grey")
    cap_poly(g, F, rect_path(A - h - 0.16, A + h + 0.16, O - h - 0.16, O + h + 0.16), zt, "m:grey", False, 0.6)
    z2 = z1 + 0.16
    for Ff in faces4(F, A, O, h):
        hood(g, Ff, 0.0, 2.15, z2, 1.35, 0.0, 0.28, 0.50, 6)
    # upper stage
    c = 1.85
    z3 = z2 + 0.75
    lathe(g, F, A, O, [((h + 0.1) * math.sqrt(2), z2), (c * math.sqrt(2) * 1.12, z3)], 4, "m:grey", False, 0.9,
          rot=math.pi / 4 + math.atan2(F.t.y, F.t.x))
    zt2 = z3 + 4.3
    for Ff in faces4(F, A, O, c):
        pic(g, Ff, -c, c, z3 - 0.1, zt2, 0.0, "pavtop", 1)
    for sa in (-1, 1):
        for so in (-1, 1):
            cyl(g, F, A + sa * (c + 0.12), O + so * (c + 0.12), z3 - 0.2, z3 + 2.6, 0.19, 6, "m:white", caps=False)
            vase(g, F, A + sa * (c + 0.12), O + so * (c + 0.12), z3 + 2.55, 0.8, 6)
            vase(g, F, A + sa * (h - 0.25), O + so * (h - 0.25), z2 - 0.02, 1.25, 6)
    path = rect_path(A - c, A + c, O - c, O + c)
    sweep(g, F, path, [(0.02, zt2, 0.30, zt2 + 0.2, "modil"), (0.34, zt2 + 0.2, 0.34, zt2 + 0.4, "m:white")])
    cap_poly(g, F, rect_path(A - c - 0.34, A + c + 0.34, O - c - 0.34, O + c + 0.34), zt2 + 0.4, "m:grey")
    z4 = zt2 + 0.4
    for Ff in faces4(F, A, O, c):
        hood(g, Ff, 0.0, 1.35, z4, 0.95, -0.15, 0.2, 0.34, 6)
    lathe(g, F, A, O, [(c * 1.38, z4), (c * 1.02, z4 + 0.5), (c * 0.74, z4 + 1.1), (c * 0.62, z4 + 1.5)], 4, "m:white", False, 0.95,
          rot=math.pi / 4 + math.atan2(F.t.y, F.t.x))
    crossed(g, F, A, O, z4 + 1.35, 2.5, "crest", 2, math.pi / 4)
    vase(g, F, A, O, z4 + 2.35, 1.0, 8)
    col_box(F, A - h - 0.2, A + h + 0.2, O - h - 0.2, O + h + 0.2, -0.6, 8.0)


def plaza(gg, F, poly, sw, shade=1.0, lift=0.02):
    """Paving overlay: convex polygon in local (A, O) fanned from its centroid."""
    ca = sum(a for a, _ in poly) / len(poly)
    co = sum(o for _, o in poly) / len(poly)
    for (a, o), (b, q) in zip(poly, poly[1:] + poly[:1]):
        gg.face([F.p(ca, co, lift), F.p(a, o, lift), F.p(b, q, lift)], sw, (0, 0, 1), (Z0, Z0 + 1), shade)


def flags_floor(g, F, A0, A1, O0, O1, lift, tone, step=3.4):
    """Slab paving: courses of the wall picture laid flat, joints across the way in."""
    n = max(1, round((A1 - A0) / step))
    m = max(1, round((O1 - O0) / 4.2))
    for i in range(n):
        for j in range(m):
            a0, a1 = A0 + (A1 - A0) * i / n, A0 + (A1 - A0) * (i + 1) / n
            o0, o1 = O0 + (O1 - O0) * j / m, O0 + (O1 - O0) * (j + 1) / m
            picture(g, [F.p(a0, o0, lift), F.p(a1, o0, lift), F.p(a1, o1, lift), F.p(a0, o1, lift)],
                    [(0.0, 0.3), (0.2, 0.3), (0.2, 0.97), (0.0, 0.97)], "bay", (0, 0, 1), 0.92, tone=tone)


# ---------------------------------------------------------------- palace blocks
def roofline(g, F, A0, A1, ztop, step=4.4, lat="balusters", urn_h=1.5, urn_every=1):
    """Modillion cornice, parapet with dies and urns along a facade top (O = 0 plane)."""
    ribO2(g, F, A0 - 0.3, A1 + 0.3, 0.05, ztop - 1.0, 0.55, ztop - 0.62, "modil")
    box(g, F, A0 - 0.5, A1 + 0.5, -0.4, 0.62, ztop - 0.62, ztop - 0.28, "m:white", 1.0, skip=("bot", "-O"))
    ribO(g, F, A0, A1, ztop - 0.28, ztop + 0.8, 0.24, lat, 1, two=True)
    box(g, F, A0 - 0.1, A1 + 0.1, 0.05, 0.42, ztop + 0.8, ztop + 0.98, "m:white", 1.0, skip=("bot", "-O"))
    m = max(1, round((A1 - A0) / step))
    for k in range(m + 1):
        a = A0 + (A1 - A0) * k / m
        box(g, F, a - 0.3, a + 0.3, -0.05, 0.50, ztop - 0.28, ztop + 1.06, "m:white", 1.0, skip=("bot", "-O"))
        if urn_h and k % urn_every == 0:
            urn_cards(g, F, a, 0.22, ztop + 1.06, urn_h)


def wing_facade(g, F, A0, A1, ztop, cols=False, urns=1):
    """Two-storey palace wing: one picture per window bay, coupled pilasters (or half columns), string course."""
    L = A1 - A0
    n = max(1, round(L / 4.4))
    w = L / n
    zc = ztop - 1.0
    for k in range(n):
        pic(g, F, A0 + k * w, A0 + (k + 1) * w, -0.3, zc, 0.0, "wing", 1)
    zs = -0.3 + (7.65) / 13.5 * (zc + 0.3)
    for k in range(n + 1):
        a = A0 + k * w
        b0, b1 = max(A0, a - 0.52), min(A1, a + 0.52)
        if cols:
            for s in (-1, 1):
                if A0 - 0.01 < a + s * 0.27 < A1 + 0.01:
                    for z0, z1 in ((1.1, zs - 0.25), (zs + 0.25, zc)):
                        shaft3(g, F, a + s * 0.27, z0, z1, 0.21)
                        pic(g, F, a + s * 0.27 - 0.27, a + s * 0.27 + 0.27, z1 - 0.62, z1, 0.25, "capital", 1)
            box(g, F, b0, b1, 0.0, 0.34, -0.3, 1.1, "m:grey", 0.95, skip=("bot", "-O"))
            box(g, F, b0, b1, 0.0, 0.34, zs - 0.25, zs + 0.25, "m:white", 1.0, skip=("-O",))
        else:
            box(g, F, b0, b1, 0.0, 0.16, -0.3, zc, "m:white", 0.98, skip=("bot", "top", "-O"))
            pic(g, F, b0, b1, zc - 0.85, zc, 0.18, "capital", 1)
    roofline(g, F, A0, A1, ztop, step=w, urn_every=urns)


def pediment(g, F, A0, A1, zb, h, depth, medallion=None):
    """Triangular pediment (front at O = depth) with a carved field and a crest of vases."""
    c = (A0 + A1) / 2
    polyO(g, F, [(A0, zb), (A1, zb), (c, zb + h)], depth, "m:grey", 1, 0.95)
    polyO(g, F, [(A0, zb), (A1, zb), (c, zb + h)], -0.3, "m:grey", -1, 0.9)
    L = math.hypot((A1 - A0) / 2, h)
    t = 0.42
    for s in (-1, 1):
        ao = A0 if s < 0 else A1
        n = F.v(s * h / L, 0, (A1 - A0) / 2 / L)
        g.face([F.p(ao + s * 0.3, -0.3, zb + 0.06), F.p(ao + s * 0.3, depth + 0.35, zb + 0.06), F.p(c, depth + 0.35, zb + h + 0.3),
                F.p(c, -0.3, zb + h + 0.3)], "m:lead", n, None, 0.95)
        g.face([F.p(ao + s * 0.3, depth + 0.35, zb + 0.06), F.p(c, depth + 0.35, zb + h + 0.3), F.p(c, depth + 0.35, zb + h + 0.3 - t),
                F.p(ao - s * 0.6, depth + 0.35, zb + 0.06)], "m:white", F.v(0, 1), None, 1.0)
        g.face([F.p(ao - s * 0.6, depth, zb + 0.06), F.p(ao - s * 0.6, depth + 0.35, zb + 0.06), F.p(c, depth + 0.35, zb + h + 0.3 - t),
                F.p(c, depth, zb + h + 0.3 - t)], "m:grey", (-n[0], -n[1], -n[2]), None, 0.6)
    ribO2(g, F, A0 - 0.2, A1 + 0.2, depth, zb - 0.42, depth + 0.35, zb - 0.18, "modil")
    box(g, F, A0 - 0.35, A1 + 0.35, -0.3, depth + 0.42, zb - 0.18, zb + 0.06, "m:white", 1.0, skip=("-O",))
    if medallion:
        mh = h * 0.60
        if medallion == "crest":
            mw = mh * RECTS["crest"][2] / RECTS["crest"][3]
        else:
            mw = mh * RECTS[medallion][2] / RECTS[medallion][3]
        pic(g, F, c - mw / 2, c + mw / 2, zb + 0.12, zb + 0.12 + mh, depth + 0.04, medallion, 1)
    vase(g, F, c, depth * 0.5, zb + h + 0.2, 1.1, 6)


def portico(g, F, A0, A1, ncol, depth, zc):
    """Columned porch in front of a facade (columns on the O = depth line), balcony with balusters on top."""
    for k in range(ncol):
        a = A0 + (A1 - A0) * k / (ncol - 1)
        box(g, F, a - 0.62, a + 0.62, depth - 0.62, depth + 0.62, -0.3, 1.1, "m:grey", 0.95, skip=("bot",))
        column(g, F, a, depth, 0.42, 1.1, zc, 8)
    sweep(g, F, [(A0 - 0.9, 0.0), (A0 - 0.9, depth + 0.9), (A1 + 0.9, depth + 0.9), (A1 + 0.9, 0.0)],
          [(-0.2, zc, -0.2, zc + 0.72, "entab"), (-0.2, zc + 0.72, 0.16, zc + 0.9, "modil"), (0.2, zc + 0.9, 0.2, zc + 1.08, "m:white")], closed=False)
    cap_poly(g, F, [(A0 - 1.1, 0.0), (A0 - 1.1, depth + 1.1), (A1 + 1.1, depth + 1.1), (A1 + 1.1, 0.0)], zc + 1.08, "m:grey")
    cap_poly(g, F, [(A0 - 0.7, 0.0), (A0 - 0.7, depth + 0.7), (A1 + 0.7, depth + 0.7), (A1 + 0.7, 0.0)], zc, "m:grey", False, 0.55)
    zb = zc + 1.08
    ribO(g, F, A0 - 0.6, A1 + 0.6, zb, zb + 0.95, depth + 0.7, "balusters", 1, two=True)
    box(g, F, A0 - 0.8, A1 + 0.8, depth + 0.55, depth + 0.85, zb + 0.95, zb + 1.1, "m:white", 1.0)
    for a in (A0 - 0.7, A1 + 0.7):
        box(g, F, a - 0.2, a + 0.2, 0.0, depth + 0.9, zb, zb + 1.1, "m:white", 1.0, skip=("bot",))
    for k in range(4):
        box(g, F, A0 + 1.5, A1 - 1.5, depth + 0.6 + k * 0.45, depth + 1.05 + k * 0.45, -0.3, 1.0 - k * 0.27, "m:white", 0.98, skip=("bot", "-O"))


def coast_sides(a0, a1, d0, d1):
    return {"sea": (Fm(cf(a1, d0), -CU), a1 - a0), "land": (Fm(cf(a0, d1), CU), a1 - a0),
            "sw": (Fm(cf(a0, d0), CM), d1 - d0), "ne": (Fm(cf(a1, d1), -CM), d1 - d0)}


def flat_roof(g, a0, a1, d0, d1, z):
    flat(g, [(*cf(a0, d0), Z0 + z), (*cf(a1, d0), Z0 + z), (*cf(a1, d1), Z0 + z), (*cf(a0, d1), Z0 + z)], "m:lead", 0.9)


def hip_roof(g, a0, a1, d0, d1, z, h, ins, inset=0.8):
    """Low hipped lead roof with standing seams, ins = how far the ridge ends stand in from the short sides."""
    b = [(a0 + inset, d0 + inset), (a1 - inset, d0 + inset), (a1 - inset, d1 - inset), (a0 + inset, d1 - inset)]
    dm = (d0 + d1) / 2
    r0, r1 = (a0 + ins, dm), (a1 - ins, dm)
    P = lambda q, zz: (*cf(*q), Z0 + zz)
    for quad in ((b[0], b[1], r1, r0), (b[1], b[2], r1), (b[2], b[3], r0, r1), (b[3], b[0], r0)):
        pts = [P(q, z if q in b else z + h) for q in quad]
        n = Vector(kit_lib.newell(pts))
        n = n if n.z > 0 else -n
        g.face(pts, "m:lead", tuple(n), None, 0.92)
    return r0, r1


def wing_block(g, spec, ztop, sides, spans=None, urns=2):
    a0, a1, d0, d1 = spec
    fr = coast_sides(*spec)
    for side, (F, L) in fr.items():
        A0, A1 = 0.0, L
        if side in sides:
            if spans and side in spans:
                A0, A1 = spans[side]
            wing_facade(g, F, A0, A1, ztop, urns=urns)
        for c0, c1 in ((0.0, A0), (A1, L)) if side in sides else ((0.0, L),):
            if c1 - c0 > 0.01:
                quadO(g, F, c0, c1, -0.3, ztop, 0.0, "m:warm", 1, 0.9)
    flat_roof(g, a0, a1, d0, d1, ztop - 0.25)


def projection(g, F, A0, A1, ztop, out, med, cols=True, ph=3.2):
    """Forward block of a wing with half columns, its own roofline and a pediment."""
    Fp = F.sub(0.0, out)
    wing_facade(g, Fp, A0, A1, ztop, cols=cols, urns=1)
    for a, s in ((A0, -1), (A1, 1)):
        g.face([F.p(a, 0, -0.3), F.p(a, out, -0.3), F.p(a, out, ztop), F.p(a, 0, ztop)], "m:warm", F.v(s, 0), None, 0.95)
    flat(g, [F.p(A0, -0.6, ztop - 0.25), F.p(A1, -0.6, ztop - 0.25), F.p(A1, out, ztop - 0.25), F.p(A0, out, ztop - 0.25)], "m:lead", 0.9)
    if med:
        c = (A0 + A1) / 2
        hw = min((A1 - A0) / 2 - 0.8, 6.5)
        pediment(g, Fp, c - hw, c + hw, ztop + 0.2, ph, 0.7, medallion=med)


def muayede(g):
    """The ceremonial hall (refs/palace/01-05): seven bays of two tall storeys, coupled columns on both, arched windows
    below, twin lights under one arch above, urns on every pier and a low hipped lead roof; no dome shows outside."""
    a0, a1, d0, d1 = MUA
    fr = coast_sides(*MUA)
    top = MUA_TOP
    zc = top - 1.6
    z1a, z1b, z2a, z2b = 1.7, 10.6, 12.0, zc       # lower and upper order
    for side, (F, L) in fr.items():
        # part of the short sides is covered by the wings
        A0, A1 = {"sw": (SEL[3] - d0, L), "ne": (0.0, d1 - HAR[3])}.get(side, (0.0, L))
        n = 7 if side in ("sea", "land") else max(1, round((A1 - A0) / 6.3))
        w = (A1 - A0) / n
        quadO(g, F, 0.0, L, -0.3, zc, 0.0, "m:warm", 1, 0.95)
        full = side in ("sea", "land")
        box(g, F, A0, A1, 0.0, 0.5, -0.3, z1a, "m:grey", 0.95, skip=("bot", "-O"))
        box(g, F, A0, A1, 0.0, 0.42, z1b, z2a, "m:white", 1.0, skip=("-O",))
        ribO(g, F, A0, A1, z1b + 0.1, z2a - 0.15, 0.44, "entab")
        for k in range(n):
            a = A0 + (k + 0.5) * w
            pic(g, F, a - 1.65, a + 1.65, z1a + 0.35, z1b - 0.55, 0.03, "win_arch", 1)
            pic(g, F, a - 2.1, a + 2.1, z2a + 0.35, z2b - 0.45, 0.03, "win_twin", 1)
        for k in range(n + 1):
            a = A0 + k * w
            ss = (-1, 1) if 0 < k < n else ((1,) if k == 0 else (-1,))
            for s in ss:
                b = a + s * 0.52
                for z0, z1 in ((z1a, z1b), (z2a, z2b)):
                    if full:
                        box(g, F, b - 0.48, b + 0.48, 0.0, 1.06, z0 - (z1a + 0.3 if z0 == z1a else 0.0), z0 + (0.8 if z0 == z1a else 0.5),
                            "m:grey", 1.0, skip=("bot", "-O"))
                        column(g, F, b, 0.56, 0.36, z0 + (0.8 if z0 == z1a else 0.5), z1, 8, 0.85, front_only=True)
                    else:
                        box(g, F, b - 0.40, b + 0.40, 0.0, 0.18, z0, z1, "m:white", 0.98, skip=("bot", "top", "-O"))
                        pic(g, F, b - 0.45, b + 0.45, z1 - 0.95, z1, 0.20, "capital", 1)
            if full:                                    # the entablatures break forward over the pairs
                c0, c1 = max(A0, a - 1.06), min(A1, a + 1.06)
                box(g, F, c0, c1, 0.0, 1.04, z1b, z2a, "m:white", 1.0, skip=("-O",))
                box(g, F, c0, c1, 0.0, 1.04, zc, zc + 0.8, "m:white", 1.0, skip=("-O",))
        ribO(g, F, A0, A1, zc, zc + 0.75, 0.10, "entab")
        ribO2(g, F, A0 - 0.6, A1 + 0.6, 0.1, zc + 0.75, 1.3, zc + 1.15, "modil")
        box(g, F, A0 - 1.35, A1 + 1.35, -0.3, 1.4, zc + 1.15, zc + 1.5, "m:white", 1.0, skip=("bot", "-O"))
        zp = zc + 1.5
        ribO(g, F, A0, A1, zp, zp + 1.25, 0.55, "lattice", 1, two=True)
        box(g, F, A0, A1, 0.35, 0.75, zp + 1.25, zp + 1.45, "m:white", 1.0, skip=("bot",))
        for k in range(n + 1):
            a = A0 + k * w
            box(g, F, a - 0.55, a + 0.55, 0.0, 1.05, zp, zp + 1.6, "m:white", 1.0, skip=("bot",))
            vase(g, F, a, 0.52, zp + 1.6, 1.35, 6)
    zr = zc + 1.4
    flat_roof(g, a0, a1, d0, d1, zr)
    r0, r1 = hip_roof(g, a0, a1, d0, d1, zr + 0.05, 6.2, 17.0, 2.0)
    Fr = Fm(cf((a0 + a1) / 2, (d0 + d1) / 2), CU)
    box(g, Fr, -5.4, 5.4, -0.35, 0.35, zr + 6.0, zr + 6.5, "m:lead", 0.8, skip=("bot",))
    vase(g, Fr, 0.0, 0.0, zr + 6.4, 1.4, 6)
    COLS.prism([cf(a0, d0), cf(a1, d0), cf(a1, d1), cf(a0, d1)], Z0 - 0.6, Z0 + 8.0)


def pier_fence(g, F, A0, A1, step=5.2, gate_at=(), z=0.0, col=True, end_piers=(True, True)):
    """The palace's fence (refs/palace/01, 04): tall white marble piers with urns, white iron railings sagging between
    them on a low plinth. gate_at: panel indices that hold an ornate sea gate. The clock-tower plaza uses it too."""
    n = max(1, round((A1 - A0) / step))
    bw = (A1 - A0) / n
    for k in range(n):
        a0, a1 = A0 + k * bw + 0.40, A0 + (k + 1) * bw - 0.40
        am = (a0 + a1) / 2
        if k in gate_at:
            sea_gate(g, F, am, bw, z)
        else:
            box(g, F, a0, a1, -0.26, 0.26, z - 0.3, z + 0.62, "m:grey", 0.98, skip=("bot", "-A", "+A"))
            for b0, b1, h0, h1 in ((a0, am, 2.9, 2.35), (am, a1, 2.35, 2.9)):    # railings sag to the middle
                nt, mod = MOTIF["railing"]
                m = max(1, round((b1 - b0) / mod))
                u0, u1 = (0.0, m / nt) if b0 == a0 else (1 - m / nt, 1.0)
                for fac in (1, -1):
                    o = 0.0 if fac > 0 else -0.012
                    picture(g, [F.p(b0, o, z + 0.62), F.p(b1, o, z + 0.62), F.p(b1, o, z + h1), F.p(b0, o, z + h0)],
                            [(u0, 0), (u1, 0), (u1, 1), (u0, 1)], "railing", F.v(0, fac), 1.0 if fac > 0 else 0.85)
        if col:
            col_box(F, A0 + k * bw - 0.04, A0 + (k + 1) * bw + 0.04, -0.35, 0.35, z - 0.6, z + 3.0)
    for k in range(n + 1):
        if (k == 0 and not end_piers[0]) or (k == n and not end_piers[1]):
            continue
        a = A0 + k * bw
        box(g, F, a - 0.50, a + 0.50, -0.50, 0.50, z - 0.3, z + 0.75, "m:foot", 1.0, skip=("bot",))
        box(g, F, a - 0.38, a + 0.38, -0.38, 0.38, z + 0.75, z + 3.35, "m:white", 1.0, skip=("bot", "top"))
        for Ff in (F.sub(a, 0.39), F.sub(a, -0.39, math.pi)):
            pic(g, Ff, -0.24, 0.24, z + 0.95, z + 3.15, 0.005, "relief", 1)
        box(g, F, a - 0.54, a + 0.54, -0.54, 0.54, z + 3.35, z + 3.62, "m:white", 1.0)
        urn_cards(g, F, a, 0.0, z + 3.62, 1.25)


def sea_gate(g, F, A, bw, z=0.0):
    """Marble sea gate: arched iron leaves between coupled piers, a curved hood with the carved heap on top."""
    w = bw - 1.9
    hw = w / 2
    H = w * RECTS["seagate"][3] / RECTS["seagate"][2]
    pic(g, F, A - hw, A + hw, z + 0.05, z + H, 0.0, "seagate", 1, two=True)
    for s in (-1, 1):
        box(g, F, A + s * (hw + 0.5) - 0.5, A + s * (hw + 0.5) + 0.5, -0.6, 0.6, z - 0.3, z + H + 0.55, "m:white", 1.0, skip=("bot",))
        for Ff, t in ((F, 1), (F.flip(0.0), -1)):
            pic(g, Ff, t * (A + s * (hw + 0.5)) - 0.36, t * (A + s * (hw + 0.5)) + 0.36, z + 0.7, z + H + 0.2, 0.62, "relief", 1)
        vase(g, F, A + s * (hw + 0.5), 0.0, z + H + 0.95, 1.2, 6)
    box(g, F, A - hw - 1.12, A + hw + 1.12, -0.72, 0.72, z + H + 0.55, z + H + 0.95, "m:white", 1.0)
    # wall over the arch
    for Ff, t in ((F, 1), (F.flip(0.0), -1)):
        c = t * A
        p = arch_pts(c, hw - 0.04, z + H - hw, 10)
        for (a, z0), (b, z1) in zip(p, p[1:]):
            polyO(g, Ff, [(a, z0), (b, z1), (b, z + H + 0.56), (a, z + H + 0.56)], 0.30, "m:white", 1, 1.0)
            m = ((a + b) / 2 - c, (z0 + z1) / 2 - (z + H - hw))
            g.face([Ff.p(a, 0.0, z0), Ff.p(b, 0.0, z1), Ff.p(b, 0.30, z1), Ff.p(a, 0.30, z0)], "m:grey", Ff.v(-m[0], 0, -m[1]), None, 0.75)
        hood(g, Ff, c, hw + 0.2, z + H + 0.95, 1.2, 0.1, 0.24, 0.45, 6)
    crossed(g, F, A, 0.0, z + H + 1.7, 2.3, "crest", 1)


# ---------------------------------------------------------------- layout
S_HAZ, S_SAL = 46.0, 168.0           # road stations of the two gates
HAZ_SET, SAL_SET = 4.5, 9.0          # gate fronts behind the street wall's face
HAZ_CUT, SAL_CUT = 22.0, 26.5        # street wall stops this far either side of a gate axis
SEA_D = 12.5                         # marble sea fence (coast frame d); the promenade in front stays public
SEL = (85.0, 205.0, 20.0, 48.0)      # Selamlık a0, a1, d0, d1
MUA = (205.0, 249.0, 18.0, 62.0)     # Muayede hall
HAR = (249.0, 335.0, 20.0, 44.0)     # Harem
WING_TOP = 14.2
MUA_TOP = 23.6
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


# ---------------------------------------------------------------- the build
def apron(g, wall_pts):
    """Stone strip from the pavement's back edge to the wall foot (the map leaves a seam of lawn there), wide at the
    bend where the pavement ends early."""
    q = [Vector(p) for p in wall_pts]
    # measured on city_sidewalk: (metres along the wall, gap between the wall face and the pavement's back edge)
    gap = [(0, 0.5), (72, 0.5), (75, 0.9), (78, 1.75), (81, 2.6), (84, 3.05), (87, 3.1), (90, 2.45), (93, 1.6), (96, 0.75), (99, 0.5), (999, 0.5)]
    along = [0.0]
    for a, b in zip(q, q[1:]):
        along.append(along[-1] + (b - a).length)
    out = []
    for i in range(0, len(q), 3):
        a, b = q[max(0, i - 2)], q[min(len(q) - 1, i + 2)]
        t = (b - a).normalized()
        n = Vector((-t.y, t.x))
        w = 0.22 + max(g0 + (g1 - g0) * (along[i] - s0) / (s1 - s0) for (s0, g0), (s1, g1) in zip(gap, gap[1:]) if s0 <= along[i] <= s1)
        out.append((q[i] + n * w, q[i] - n * 0.4))
    z = Z0 + 0.03
    for (a, b), (c, d) in zip(out, out[1:]):
        if (a - c).length < 0.05:
            continue
        g.face([(*a, z), (*c, z), (*d, z), (*b, z)], "m:pave", (0, 0, 1), None, 0.95)


def hedge(g, F, A0, A1, O0, O1, h, sw="plant_dark"):
    box(g, F, A0, A1, O0, O1, -0.1, h, sw, 0.95, (Z0 - 0.6, Z0 + h))


def cone_tree(g, F, A, O, h, r, sw="plant_dark"):
    lathe(g, F, A, O, [(r * 0.55, 0.15), (r, h * 0.22), (r * 0.72, h * 0.55), (r * 0.34, h * 0.84), (0.0, h)], 7, sw, True, 0.95,
          zr=(Z0 - h * 0.3, Z0 + h))


def red_court(g, F):
    """The Hazine-i Hassa court behind the gate: oxblood walls with white dressings either side of the drive
    (refs/hazine_kapisi/01, 09, 10)."""
    for s in (-1, 1):
        A0, A1 = sorted((s * 7.2, s * 21.0))
        O0, O1 = -27.0, -12.5
        h = 8.6
        n = 4
        w = (A1 - A0) / n
        quadO(g, F, A0, A1, -0.3, h, O1, "m:red", 1, 1.0)
        ai, sgn = (A0, -1) if s > 0 else (A1, 1)
        g.face([F.p(ai, O0, -0.3), F.p(ai, O1, -0.3), F.p(ai, O1, h), F.p(ai, O0, h)], "m:red", F.v(sgn, 0), None, 0.9)
        Fi = Fm(F.p(ai, (O0 + O1) / 2)[:2], F.v(0, 1 if s > 0 else -1)[:2])
        for Fx, L0, L1, o, m in ((F, A0, A1, O1, n), (Fi, -(O1 - O0) / 2, (O1 - O0) / 2, 0.0, n)):
            bw = (L1 - L0) / m
            for k in range(m):
                a = L0 + (k + 0.5) * bw
                pic(g, Fx, a - 0.95, a + 0.95, 1.5, 6.3, o + 0.03, "win_arch", 1)
            for k in range(m + 1):
                a = L0 + k * bw
                box(g, Fx, max(L0, a - 0.3), min(L1, a + 0.3), o, o + 0.18, -0.3, h, "m:white", 1.0, skip=("bot", "top", "-O"))
            box(g, Fx, L0, L1, o, o + 0.12, -0.3, 0.9, "m:grey", 1.0, skip=("bot", "-O"))
            ribO2(g, Fx, L0 - 0.3, L1 + 0.3, o + 0.02, h - 0.1, o + 0.45, h + 0.25, "modil")
            box(g, Fx, L0 - 0.45, L1 + 0.45, o - 0.3, o + 0.5, h + 0.25, h + 0.6, "m:white", 1.0, skip=("bot", "-O"))
        A = (A0 + A1) / 2
        for quad in (([(A0 - 0.4, O1 + 0.4), (A1 + 0.4, O1 + 0.4)], [(A1 - 3, (O0 + O1) / 2), (A0 + 3, (O0 + O1) / 2)]),
                     ([(ai + sgn * 0.4, O0), (ai + sgn * 0.4, O1 + 0.4)], [(ai - sgn * 3.4, (O0 + O1) / 2)])):
            lo, hi = quad
            pts = [F.p(a, o, h + 0.6) for a, o in lo] + [F.p(a, o, h + 2.8) for a, o in hi]
            nn = Vector(kit_lib.newell(pts))
            g.face(pts, "roof", tuple(nn if nn.z > 0 else -nn), (Z0 + h, Z0 + h + 3), 0.9)
        COLS.prism([F.p(A0, O0)[:2], F.p(A1, O0)[:2], F.p(A1, O1)[:2], F.p(A0, O1)[:2]], Z0 - 0.6, Z0 + 8.0)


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
    gw = MG(ao=True)
    w0 = w_a[0]
    sw_end = Vector(cf(ad(w0)[0], SEA_D + 0.6))
    sw_pts = [sw_end.lerp(w0, i / 40) for i in range(41)]
    run_wall(gw, sw_pts[:-1] + [w0], urn_every=2)
    run_wall(gw, w_a, urn_every=2, start_pier=False, end_pier=False)
    run_wall(gw, w_b, urn_every=2, start_pier=False, end_pier=False)
    run_wall(gw, w_c, urn_every=2, start_pier=False)
    end_cap(gw, left_frame(w0, w_a[1]), 0.0)
    apron(gw, wall_pts)
    emit(gw, "lmx_dolmabahce_sarayi_wall")

    # ---- Saltanat Kapısı (Imperial Gate) complex
    use_col("saltanat_kapisi")
    gs = MG(ao=True)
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
        run_wall(gs, [Vector(FS.p(a, o)[:2]) for a, o in loc], WING_H, urn_every=2, sag=0.22, lmax=3.9, start_pier=sgn < 0, end_pier=sgn > 0)
        wings[sgn] = loc
    court = wings[1][::-1] + wings[-1][::-1]
    plaza(gs, FS, [(-SAL_CUT + 2 * pav, 0.75), (SAL_CUT - 2 * pav, 0.75)] + court, "m:court", 1.0, lift=0.04)
    flags_floor(gs, FSg, -3.6, 3.6, 1.6, SAL_SET + 0.7, 0.065, "court", 1.8)
    # guards in their glass booths, lamp posts before the side panels, chained bollards, the two A-frame signs
    for s in (-1, 1):
        booth(gs, FSg, s * 6.1, 2.35)
        guard(gs, FSg, s * 6.1, 3.3)
        lamp(gs, FSg, s * 7.75, 3.4)
        col_box(FSg, s * 6.1 - 0.65, s * 6.1 + 0.65, 1.7, 3.7, -0.6, 2.6)
        col_box(FSg, s * 7.75 - 0.3, s * 7.75 + 0.3, 3.1, 3.7, -0.6, 3.0)
    bollards(gs, FSg, [(-6.0, 5.2), (-3.6, 5.2), (-1.2, 5.2), (1.2, 5.2), (3.6, 5.2), (6.0, 5.2)])
    aframe(gs, FSg, -2.2, 6.2, "sign150")
    aframe(gs, FSg, 2.6, 6.2, "signno")
    # inside: the drive between hedges and clipped cypresses (dark behind the white iron), flag, lamps
    Fin = FSg.sub(0.0, -GATES["saltanat"]["D"])
    flags_floor(gs, Fin, -3.4, 3.4, -9.0, GATES["saltanat"]["D"] + 1.6, 0.03, "pave", 1.8)
    for s in (-1, 1):
        hedge(gs, Fin, *sorted((s * 3.6, s * 9.5)), -9.0, -3.0, 1.25)
        for k, (a, o, h) in enumerate(((4.6, -3.9, 6.6), (4.7, -8.2, 7.4), (7.6, -5.8, 8.2))):
            cone_tree(gs, Fin, s * a, o, h, 1.25 + 0.1 * k)
        for o in (-2.0, -11.0):
            lamp(gs, Fin, s * 3.9, o)
    flagpole(gs, Fin, -9.0, -12.0, h=19.5, flag_w=5.4)
    BLD_CLEAR.append(local_rect(FS, -SAL_CUT - 1.0, SAL_CUT + 1.0, 0.6, -SAL_SET - 3.4 - 8.0))
    emit(gs, "lmx_saltanat_kapisi")

    # ---- Hazine Kapısı (Treasury Gate) complex: the visitors' entrance
    use_col("hazine_kapisi")
    gh = MG(ao=True)
    FHg = FH.sub(0.0, -HAZ_SET)
    gate_block(gh, FHg, "hazine")
    for s in (-1, 1):
        lamp(gh, FHg, s * 7.0, 2.9, double=True)
        col_box(FHg, s * 7.0 - 0.3, s * 7.0 + 0.3, 2.6, 3.2, -0.6, 3.0)
    bollards(gh, FHg, [(-3.4, 3.6), (-1.2, 3.6), (1.2, 3.6), (3.4, 3.6)])
    for sgn in (-1, 1):
        a = w_a[-1] if sgn < 0 else w_b[0]
        b = Vector(FH.p(sgn * GATES["hazine"]["W"], -HAZ_SET - 0.6)[:2])
        pts = [a.lerp(b, i / 20) for i in range(21)]
        if sgn > 0:
            pts = pts[::-1]
        run_wall(gh, pts, WING_H, urn_every=2, lmax=4.6, start_pier=sgn < 0, end_pier=sgn > 0)
        end_cap(gh, FH.sub(sgn * (HAZ_CUT + 0.2), -0.1), 0.0, dict(WING_H, body=7.0))
        flagpole(gh, FH, sgn * (HAZ_CUT - 4.2), -1.3, h=12.5, flag_w=3.9)
    plaza(gh, FH, [(-HAZ_CUT - 0.6, 0.75), (HAZ_CUT + 0.6, 0.75), (HAZ_CUT + 0.6, -0.9), (GATES["hazine"]["W"], -HAZ_SET - 1.4),
                   (-GATES["hazine"]["W"], -HAZ_SET - 1.4), (-HAZ_CUT - 0.6, -0.9)], "m:pave", 1.0, lift=0.04)
    flags_floor(gh, FHg, -3.4, 3.4, -GATES["hazine"]["D"] - 1.6, HAZ_SET + 0.7, 0.065, "pave", 1.7)
    hz = FHg.sub(0.0, -GATES["hazine"]["D"])
    red_court(gh, hz)
    BLD_CLEAR.append(local_rect(FH, -HAZ_CUT - 1.0, HAZ_CUT + 1.0, 0.6, -HAZ_SET - 3.4 - 30.0))
    emit(gh, "lmx_hazine_kapisi")

    # ---- the palace: Selamlık, Muayede hall, Harem
    use_col("dolmabahce_sarayi")
    gp = MG(ao=True)
    a0, a1, d0, d1 = SEL
    wing_block(gp, SEL, WING_TOP, ("sea", "land", "sw"))
    sal_a = ad(FS.p(0, 0))[0]
    Fsea, Fland = coast_sides(*SEL)["sea"][0], coast_sides(*SEL)["land"][0]
    for pa0, pa1, med in ((a0, a0 + 14.0, None), ((a0 + a1) / 2 - 11.0, (a0 + a1) / 2 + 11.0, "crest"), (a1 - 14.0, a1, None)):
        projection(gp, Fsea, a1 - pa1, a1 - pa0, WING_TOP + 1.6, 1.6, med)
    # land side: the Medhal portico on the Saltanat Kapısı's axis
    A0, A1 = sal_a - a0 - 12.0, sal_a - a0 + 12.0
    projection(gp, Fland, A0, A1, WING_TOP + 2.4, 2.2, "crest", ph=4.0)
    portico(gp, Fland.sub(0.0, 2.2), A0 + 2.5, A1 - 2.5, 6, 4.2, 6.6)
    flagpole(gp, Fland.sub(0.0, 1.0), (A0 + A1) / 2 + 0.1, -4.0, h=WING_TOP + 2.4 + 10.5, flag_w=5.4)
    muayede(gp)
    a0, a1, d0, d1 = HAR
    wing_block(gp, HAR, WING_TOP - 0.6, ("sea", "land", "ne"))
    Fhs = coast_sides(*HAR)["sea"][0]
    for pa0, pa1, med in ((a1 - 14.0, a1, None), (a0 + 30.0, a0 + 44.0, "crest")):
        projection(gp, Fhs, a1 - pa1, a1 - pa0, WING_TOP + 1.0, 1.4, med)
    for (a0_, a1_, d0_, d1_) in (SEL, MUA, HAR):
        COLS.prism([cf(a0_, d0_), cf(a1_, d0_), cf(a1_, d1_), cf(a0_, d1_)], Z0 - 0.6, Z0 + 8.0)
        BLD_CLEAR.append([list(cf(a0_ - 3, d0_ - 3)), list(cf(a1_ + 3, d0_ - 3)), list(cf(a1_ + 3, d1_ + 3)), list(cf(a0_ - 3, d1_ + 3))])
    flat(gp, [(*cf(SEL[0] - 2, SEA_D + 0.9), Z0 + 0.03), (*cf(HAR[1] + 2, SEA_D + 0.9), Z0 + 0.03),
              (*cf(HAR[1] + 2, 20.0), Z0 + 0.03), (*cf(SEL[0] - 2, 20.0), Z0 + 0.03)], "m:pave", 1.0)
    emit(gp, "lmx_dolmabahce_sarayi")

    # ---- sea fence
    gq = MG(ao=True)
    a_sw = ad(w0)[0]
    a_ne = ad(wall_pts[-1])[0]
    Fq = Fm(cf(a_ne, SEA_D), -CU)
    L = a_ne - a_sw
    n = max(1, round(L / 6.6))
    use_col("dolmabahce_sarayi")
    pier_fence(gq, Fq, 0.0, L, L / n, {round(n * f) for f in (0.2, 0.42, 0.6, 0.8)})
    emit(gq, "lmx_dolmabahce_sarayi_sea")

    # ---- gardens: Has Bahçe with the swan fountain, drives, beds, palms, trees
    gg = MG(ao=True)
    gate_d = ad(FSg.p(0, -3.4))[1]
    pc_a, pc_d = sal_a, (SEL[3] + gate_d) / 2
    Fg = Fm(cf(pc_a, pc_d), CU)
    plaza(gg, Fg, [(-4.0, gate_d - pc_d - 9.0), (4.0, gate_d - pc_d - 9.0), (4.0, 9.0), (-4.0, 9.0)], "m:pave", 1.0)
    plaza(gg, Fg, [(-4.0, -9.0), (4.0, -9.0), (4.0, SEL[3] + 2.0 - pc_d), (-4.0, SEL[3] + 2.0 - pc_d)], "m:pave", 1.0)
    ring = [(13.0 * math.cos(2 * math.pi * i / 16), 13.0 * math.sin(2 * math.pi * i / 16)) for i in range(16)]
    plaza(gg, Fg, ring, "m:pave", 1.0, lift=0.05)
    # Kuğulu Havuz: marble basin, tiered fountain with four swans
    lathe(gg, Fg, 0.0, 0.0, [(9.2, -0.1), (9.2, 0.6), (8.5, 0.68), (8.4, 0.3)], 20, "m:white", False, 1.0)
    flat(gg, [Fg.p(8.4 * math.cos(2 * math.pi * i / 20), 8.4 * math.sin(2 * math.pi * i / 20), 0.45) for i in range(20)], "sea", 1.05)
    lathe(gg, Fg, 0.0, 0.0, [(2.0, 0.3), (1.7, 0.9), (0.7, 1.2), (0.6, 1.5), (3.1, 1.7), (3.0, 2.0), (0.6, 2.1), (0.45, 3.3),
                             (1.9, 3.6), (1.8, 3.85), (0.4, 3.95), (0.35, 4.8), (0.75, 5.0), (0.0, 5.7)], 10, "m:white", True, 1.0)
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2
        ca, sa_ = math.cos(ang), math.sin(ang)
        Fsw = Fg.sub(2.15 * ca, 2.15 * sa_, ang + math.pi / 2)
        box(gg, Fsw, -0.45, 0.45, -0.28, 0.28, 2.0, 2.5, "white", 1.12)
        box(gg, Fsw, 0.25, 0.42, -0.08, 0.08, 2.5, 3.2, "white", 1.12, skip=("bot",))
        box(gg, Fsw, 0.25, 0.62, -0.09, 0.09, 3.1, 3.3, "white", 1.12, skip=("bot",))
    # flower beds with box hedges either side of the drive, flowering shrubs, palms
    for sa in (-1, 1):
        for o0, o1 in ((2.0, min(17.0, gate_d - pc_d - 2.0)), (-2.0, max(-17.0, SEL[3] + 8.0 - pc_d))):
            lo, hi = sorted((o0, o1))
            if hi - lo < 4.0:
                continue
            a0_, a1_ = sorted((sa * 15.0, sa * 27.0))
            plaza(gg, Fg, [(a0_, lo), (a1_, lo), (a1_, hi), (a0_, hi)], "plant_dark", 1.0, lift=0.04)
            rows = 3
            for k in range(rows):           # rows of flowers with green between them
                b0 = a0_ + 1.2 + (a1_ - a0_ - 2.4) * (k + 0.18) / rows
                b1 = a0_ + 1.2 + (a1_ - a0_ - 2.4) * (k + 0.82) / rows
                plaza(gg, Fg, [(b0, lo + 1.1), (b1, lo + 1.1), (b1, hi - 1.1), (b0, hi - 1.1)],
                      ("flower_pink", "flower_yel", "flower_red")[k], 0.92, lift=0.09)
            box(gg, Fg, a0_, a1_, lo, lo + 0.5, -0.1, 0.55, "plant_dark", 0.9)
            box(gg, Fg, a0_, a1_, hi - 0.5, hi, -0.1, 0.55, "plant_dark", 0.9)
            for k in range(4):
                x, y = Fg.p(a0_ + 1.6 + k * (a1_ - a0_ - 3.2) / 3, (lo + hi) / 2)[:2]
                for ang in (0.3, 0.3 + math.pi / 2):
                    d = (math.cos(ang) * 0.9, math.sin(ang) * 0.9)
                    gg.card([(x - d[0], y - d[1], Z0), (x + d[0], y + d[1], Z0), (x + d[0], y + d[1], Z0 + 1.9),
                             (x - d[0], y - d[1], Z0 + 1.9)], "bush", (-d[1], d[0], 0), shade=1.05)
    for sa in (-1, 1):
        for so in (-1, 1):
            if so < 0 and -13.0 < SEL[3] + 6.0 - pc_d:
                continue
            palm(gg, *Fg.p(sa * 11.0, so * 11.0)[:2], 8.5 + 0.8 * (sa + so))
        for o in (14.0, 22.0, 30.0):
            if o < gate_d - pc_d - 12.0:
                lamp(gg, Fg, sa * 4.9, o)
    plaza(gg, hz, [(-6.9, 0.0), (6.9, 0.0), (6.9, -30.0), (-6.9, -30.0)], "m:pave", 1.0)
    for sa in (-1, 1):
        palm(gg, *hz.p(sa * 9.5, -5.0)[:2], 8.0)
    # trees: the old card trees, kept where nothing stands now
    keep = []
    pool = Vector(cf(pc_a, pc_d))
    gate_zones = [local_rect(FS, -SAL_CUT - 2.0, SAL_CUT + 2.0, 2.0, -SAL_SET - 3.4 - 13.0),
                  local_rect(FH, -HAZ_CUT - 2.0, HAZ_CUT + 2.0, 2.0, -HAZ_SET - 3.4 - 31.0),
                  local_rect(FS, -9.0, 9.0, 0.0, -60.0)]
    wl = Line(wall_pts)
    for x, y, h in OLD_TREES:
        a, d = ad((x, y))
        if d < SEA_D + 2.5:
            continue
        if any(inside((x, y), z) for z in BLD_CLEAR[2:] + gate_zones):
            continue
        if (Vector((x, y)) - pool).length < 26.0 and abs(a - pc_a) < 22.0:
            continue
        if wl.nearest((x, y)) < 5.0:
            continue
        if a < a_sw - 1.0 and (Vector((x, y)) - Vector((-313.5, -203.0))).length < 24.0:
            continue
        keep.append((x, y, h))
    for x, y, h in keep:
        card_tree(gg, x, y, h, h * 0.78, shade=0.92 + 0.16 * rng.random())
        if ad((x, y))[0] < a_sw - 1.0:
            COLS.box((x, y), (1.0, 0.0), 0.3, 0.3, Z0 - 0.6, Z0 + 3.0)
    # plane trees close behind the street wall: the avenue's green canopy without a trunk in front of the wall
    n_av = 0
    s = 14.0
    while s < wl.L - 10.0:
        p, t = wl.at(s)
        q = p + Vector((t.y, -t.x)) * (5.6 + 0.8 * rng.random())
        s += 8.0 + 3.0 * rng.random()
        if ad(q)[1] < 50.0 or any(inside(tuple(q), z) for z in BLD_CLEAR[2:] + gate_zones):
            continue
        if any((Vector((x, y)) - q).length < 3.5 for x, y, _ in keep):
            continue
        h = 12.0 + 3.0 * rng.random()
        card_tree(gg, q.x, q.y, h, h * 0.80, shade=0.95 + 0.14 * rng.random())
        n_av += 1
    print("TREES kept", len(keep), "of", len(OLD_TREES), "+ behind the wall", n_av)
    emit(gg, "lmx_dolmabahce_sarayi_garden")

    # ---- collision objects
    for spot, col in COLS_BY.items():
        lm_lib.add_mesh(COLC, f"COL_landmarks_{spot}", col.mesh(f"COL_landmarks_{spot}"))

    # ---- far silhouette (inset 8 cm)
    gf = MG()

    def far_box(pts, z0, z1, side_sw, top_sw):
        for p, q in zip(pts, pts[1:] + pts[:1]):
            n = Vector((q[1] - p[1], p[0] - q[0], 0))
            c = sum((Vector(v[:2]) for v in pts), Vector((0, 0))) / len(pts)
            if n.to_2d().dot(Vector(p[:2]) - c) < 0:
                n = -n
            gf.face([(p[0], p[1], Z0 + z0), (q[0], q[1], Z0 + z0), (q[0], q[1], Z0 + z1), (p[0], p[1], Z0 + z1)], side_sw, tuple(n), (Z0, Z0 + z1), 0.92)
        gf.face([(p[0], p[1], Z0 + z1) for p in pts], top_sw, (0, 0, 1), None, 0.95)

    # The far meshes are drawn together with the near ones: a box through the gate filled its arch with a white slab.
    for (a0, a1, d0, d1), zt in ((SEL, WING_TOP - 0.7), (MUA, MUA_TOP - 0.6), (HAR, WING_TOP - 1.3)):
        e = 0.08
        far_box([cf(a0 + e, d0 + e), cf(a1 - e, d0 + e), cf(a1 - e, d1 - e), cf(a0 + e, d1 - e)], 0.0, zt, "m:warm", "m:lead")
    hip_roof(gf, *MUA, MUA_TOP - 0.5, 6.0, 17.0, 2.4)
    for F_, k in ((FSg, "saltanat"), (FHg, "hazine")):
        W_, D_ = GATES[k]["W"] - 0.08, GATES[k]["D"]
        zt = GATES[k]["cap"] + ENT + CORN - 0.1
        r_, dn = GATES[k]["R"] + 0.12, 0.95 if GATES[k]["blind"] else 0.1        # behind the blind niches too
        rect = lambda a0, a1, o0, o1: [F_.p(a0, o0)[:2], F_.p(a1, o0)[:2], F_.p(a1, o1)[:2], F_.p(a0, o1)[:2]]
        zc_ = GATES[k]["spring"] + r_
        for a0, a1 in ((-W_, -r_), (r_, W_)):
            far_box(rect(a0, a1, -D_ + dn, -dn), 0.0, zt, "m:white", "m:white")
        far_box(rect(-r_, r_, -D_ + dn, -dn), zc_, zt, "m:white", "m:white")
        far_box(rect(-2.1, 2.1, -D_ + 0.1, -0.1), zt, zt + (3.8 if k == "saltanat" else 5.0), "m:white", "m:white")
    for sgn in (-1, 1):
        c, h = sgn * (SAL_CUT - pav), pav - 0.1
        far_box([FS.p(c - h, -pav + 0.2 - h)[:2], FS.p(c + h, -pav + 0.2 - h)[:2], FS.p(c + h, -pav + 0.2 + h)[:2], FS.p(c - h, -pav + 0.2 + h)[:2]],
                0.0, 8.4, "m:white", "m:white")
        h = 1.7
        far_box([FS.p(c - h, -pav + 0.2 - h)[:2], FS.p(c + h, -pav + 0.2 - h)[:2], FS.p(c + h, -pav + 0.2 + h)[:2], FS.p(c - h, -pav + 0.2 + h)[:2]],
                8.4, 13.9, "m:white", "m:white")
    lm_lib.add_mesh(FAR, "far_dolmabahce_sarayi", lm_lib.to_mesh(gf, "far_dolmabahce_sarayi"))
    TRIS["far"] = gf.tris()

    # ---- patch
    grounds = [list(w) for w in ([cf(a_sw, SEA_D - 0.5)] + [tuple(q) for q in wall_pts[::8]] + [tuple(wall_pts[-1]),
                                                                                                cf(a_ne, SEA_D - 0.5)])]
    # street furniture off the two forecourts; the park trees that stand on the wall line at the bend (stations 74-122)
    front = ["K_lamp_street", "K_trash", "K_planter", "K_scooter", "K_crate"]
    band = lambda s0, s1, o0, o1, k=8: [list((ROAD.at(s0 + (s1 - s0) * i / k)[0] + ROAD.at(s0 + (s1 - s0) * i / k)[1].orthogonal() * -o0)[:]) for i in range(k + 1)] + \
        [list((ROAD.at(s1 - (s1 - s0) * i / k)[0] + ROAD.at(s1 - (s1 - s0) * i / k)[1].orthogonal() * -o1)[:]) for i in range(k + 1)]
    patch = {
        "replace": ["lm_palace", "lm_palace_wall", "lm_palace_trees"],
        "col_clear": [grounds],
        "bld_clear": BLD_CLEAR,
        "dress_clear": [
            {"poly": band(S_HAZ - 24.0, S_HAZ + 23.0, 6.5, 13.0), "kinds": front},
            {"poly": band(S_SAL - 28.0, S_SAL + 28.0, 6.5, 13.0), "kinds": front},
            {"poly": band(74.0, 122.0, 9.5, 15.6, 16), "kinds": ["K_tree"]},
        ],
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
