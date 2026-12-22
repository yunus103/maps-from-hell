# Tüpraş Stadyumu (Beşiktaş JK, ex Vodafone Park), built from scratch for the signature-landmark pass:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/stadium/build_stadium.py
# Writes stadium.blend (LM_VIS, LM_COL, LM_FAR) + patch.json next to this file. Deterministic.
# Reads (never writes) the group's context.blend for ground heights, atlas/*.png (make_atlas.py) for M_lm.
#
# The real building (refs/stadium/, owner photos in assets/raw/map/besiktas/refs/stadium_owner/): a rounded-rectangle
# bowl ringed by a colonnade of tall, wide cream stone piers under a stone entablature; above it an open gallery of
# slim steel columns carrying the white membrane roof (pillowed radial bays, rolled outer edge on a steel gutter);
# the club name painted on the roof. Dolmabahçe side (here the south-east end, towards the clock tower): a raised
# stone terrace with a grand stair, the square stone "Maraton" tower, the free-standing "Beşiktaş JK" letters on a
# black plinth, the club store under the terrace. Long sides: the sponsor lettering centred above the entablature,
# black railings with crest plaques on the podium, gates with turnstiles.
#
# Frame: local (lx, ly) with lx along the long axis (yaw -51 deg, towards the south-east), ly towards the north-east;
# W() maps to Blender XY. Heights are absolute Blender z. The site slopes ~4 m down towards the south-east: the
# building stands on a level podium (ZPOD) that is buried at the north-west end and a stone wall at the south-east.
import bisect
import json
import math
import os
import random
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from lm_lib import G  # noqa: E402

GROUP = "stadium"
CTX = os.path.join(HERE, "context.blend")
CX, CY, YAW = -388.0, -115.0, math.radians(-51.0)
CA, SA = math.cos(YAW), math.sin(YAW)

ZPOD = 3.4                 # podium / colonnade foot
Z_ENT0 = ZPOD + 10.0       # entablature soffit (pier tops)
Z_ENT1 = ZPOD + 12.6       # entablature top = gallery floor (the band carries the sponsor sign, ref 01)
Z_GUT = ZPOD + 17.9        # roof gutter underside
NP = 84                    # piers round the ring
PIER_W, PIER_D = 2.2, 1.8  # pier width along the facade, depth
BACK = -3.6                # recess back wall offset (pier fronts at 0)
LEDGE = 2.0                # podium ledge in front of the piers
TERR_LX = 62.5            # south-east terrace front line (its half width TERR_LY is set on a pier below)

RNG = random.Random(1903)


# ---------------------------------------------------------------- ground (context.blend CITY meshes, read only)
def load_ground():
    bpy.ops.wm.open_mainfile(filepath=CTX)
    verts, polys = [], []
    for o in bpy.data.collections["CITY"].objects:
        if o.type != "MESH" or o.name.startswith("lm_") or not o.data.polygons:
            continue
        b = len(verts)
        mw = o.matrix_world
        verts += [mw @ v.co for v in o.data.vertices]
        polys += [[b + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(verts, polys)


GROUND = load_ground()


def gz(x, y):
    hit = GROUND.ray_cast(Vector((x, y, 80.0)), Vector((0, 0, -1)), 200.0)
    if hit[0] is None:
        lx, ly = loc(x, y)
        return 2.62 - 0.0371 * lx + 0.0023 * ly
    return hit[0].z


# ---------------------------------------------------------------- frame
def W(lx, ly):
    return (CX + lx * CA - ly * SA, CY + lx * SA + ly * CA)


def W3(lx, ly, z):
    return (CX + lx * CA - ly * SA, CY + lx * SA + ly * CA, z)


def Wd(dx, dy, dz=0.0):
    return (dx * CA - dy * SA, dx * SA + dy * CA, dz)


def loc(x, y):
    dx, dy = x - CX, y - CY
    return (dx * CA + dy * SA, -dx * SA + dy * CA)


def gzl(lx, ly):
    return gz(*W(lx, ly))


class Curve:
    """Superellipse |x/A|^n + |y/B|^n = 1 (local frame), parametrised by arclength fraction from (A, 0), CCW."""

    def __init__(s, A, B, n, N=3600):
        s.P = []
        for i in range(N):
            t = 2 * math.pi * i / N
            c, sn = math.cos(t), math.sin(t)
            s.P.append((A * math.copysign(abs(c) ** (2 / n), c), B * math.copysign(abs(sn) ** (2 / n), sn)))
        s.cum = [0.0]
        for i in range(N):
            a, b = s.P[i], s.P[(i + 1) % N]
            s.cum.append(s.cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        s.L, s.N = s.cum[-1], N

    def at(s, frac):
        d = (frac % 1.0) * s.L
        i = min(bisect.bisect_right(s.cum, d) - 1, s.N - 1)
        a, b = s.P[i], s.P[(i + 1) % s.N]
        seg = s.cum[i + 1] - s.cum[i]
        t = (d - s.cum[i]) / seg if seg > 0 else 0.0
        tx, ty = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
        return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, tx, ty, ty, -tx

    def pt(s, frac, off=0.0, along=0.0):
        x, y, tx, ty, nx, ny = s.at(frac)
        return x + nx * off + tx * along, y + ny * off + ty * along


F = Curve(56.0, 43.0, 2.6)       # pier fronts
RI = Curve(30.0, 19.5, 2.3)      # roof opening
S0 = Curve(30.0, 19.5, 6.0)      # pitch wall / lower tier front
S1 = Curve(39.0, 28.0, 4.0)      # lower tier back
S2 = Curve(40.5, 29.5, 3.8)      # upper tier front
PF = [(i + 0.5) / NP for i in range(NP)]   # pier fractions


def FW(frac, off=0.0, z=0.0, along=0.0, c=F):
    return W3(*c.pt(frac, off, along), z)


def FN(frac, c=F):
    x, y, tx, ty, nx, ny = c.at(frac)
    return Wd(nx, ny)


def FT(frac, c=F):
    x, y, tx, ty, nx, ny = c.at(frac)
    return Wd(tx, ty)


def frac_near(lx, ly, c=F):
    """Arclength fraction of the curve point nearest a local point."""
    best, bf = 1e9, 0.0
    for i in range(720):
        f = i / 720
        x, y = c.pt(f)
        d = (x - lx) ** 2 + (y - ly) ** 2
        if d < best:
            best, bf = d, f
    lo, hi = bf - 1 / 720, bf + 1 / 720
    for _ in range(30):
        m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        p1, p2 = c.pt(m1), c.pt(m2)
        if (p1[0] - lx) ** 2 + (p1[1] - ly) ** 2 < (p2[0] - lx) ** 2 + (p2[1] - ly) ** 2:
            hi = m2
        else:
            lo = m1
    return (lo + hi) / 2 % 1.0


def pier_near(lx, ly):
    f = frac_near(lx, ly)
    return min(range(NP), key=lambda i: min(abs(PF[i] - f), 1 - abs(PF[i] - f)))


TERR_LY = abs(F.pt(PF[min(range(NP), key=lambda i: math.dist(F.pt(PF[i]), (50.0, 26.0)))])[1])


def xf(ly):
    """Facade (pier front) lx at a local ly on the south-east end."""
    return 56.0 * max(0.0, 1.0 - (abs(ly) / 43.0) ** 2.6) ** (1 / 2.6)


def in_terrace(lx, ly):
    return lx > 40.0 and abs(ly) < TERR_LY


TOWER = (54.5, 63.0, 7.0, 15.5)    # lx0, lx1, ly0, ly1


def in_tower(lx, ly, m=0.0):
    return TOWER[0] - m < lx < TOWER[1] + m and TOWER[2] - m < ly < TOWER[3] + m


# ---------------------------------------------------------------- geometry helpers
def lm_uvs(slot, rect):
    x, y, w, h = rect
    return [lm_lib.lm_uv(slot, x, y + h), lm_lib.lm_uv(slot, x + w, y + h), lm_lib.lm_uv(slot, x + w, y),
            lm_lib.lm_uv(slot, x, y)]


CREST_UV = lm_uvs(0, (0, 0, 512, 512))


def lmq(g, pts, uvs, nrm, shade=1.0, two_sided=False, tint=None):
    """Atlas quad/poly with explicit UVs, wound to face nrm (M_lm)."""
    pts = [tuple(p) for p in pts]
    uvs = list(uvs)
    if kit_lib.dot(kit_lib.newell(pts), nrm) < 0:
        pts, uvs = pts[::-1], uvs[::-1]

    def col(p, k):
        c = g._col(p, shade * k)
        if tint:
            c = (c[0] * tint[0], c[1] * tint[1], c[2] * tint[2], 1.0)
        return c

    g._push(pts, uvs, [col(p, 1.0) for p in pts], lm_lib.SLOT_M_LM, False)
    if two_sided:
        # 3 mm behind: an exact reversed copy is welded onto the front by to_mesh's remove_doubles and dropped
        n = Vector(kit_lib.newell(pts)).normalized() * 0.003
        back = [tuple(Vector(p) - n) for p in pts[::-1]]
        g._push(back, uvs[::-1], [col(p, 0.85) for p in back], lm_lib.SLOT_M_LM, False)


def crest(g, c, right, up, size, nrm, two_sided=False, shade=1.0):
    """The crest: one quad mapping the full slot 0 rect (square; the image keeps its own aspect inside)."""
    c, r, u = Vector(c), Vector(right).normalized() * size / 2, Vector(up).normalized() * size / 2
    lmq(g, [c - r - u, c + r - u, c + r + u, c - r + u], CREST_UV, nrm, shade, two_sided)


def obox(g, c, u, hx, hy, z0, z1, sw, shade=1.0, skip=("bottom",), zr=None, glob=None):
    """Box centred on world xy c, local x along unit u (world xy), half sizes hx / hy."""
    ux, uy = u
    nx, ny = -uy, ux
    P = lambda a, b, z: (c[0] + ux * a + nx * b, c[1] + uy * a + ny * b, z)
    faces = {
        "xp": ([P(hx, -hy, z0), P(hx, hy, z0), P(hx, hy, z1), P(hx, -hy, z1)], (ux, uy, 0)),
        "xn": ([P(-hx, -hy, z0), P(-hx, hy, z0), P(-hx, hy, z1), P(-hx, -hy, z1)], (-ux, -uy, 0)),
        "yp": ([P(-hx, hy, z0), P(hx, hy, z0), P(hx, hy, z1), P(-hx, hy, z1)], (nx, ny, 0)),
        "yn": ([P(-hx, -hy, z0), P(hx, -hy, z0), P(hx, -hy, z1), P(-hx, -hy, z1)], (-nx, -ny, 0)),
        "top": ([P(-hx, -hy, z1), P(hx, -hy, z1), P(hx, hy, z1), P(-hx, hy, z1)], (0, 0, 1)),
        "bottom": ([P(-hx, -hy, z0), P(hx, -hy, z0), P(hx, hy, z0), P(-hx, hy, z0)], (0, 0, -1)),
    }
    for k, (pts, n) in faces.items():
        if k not in skip:
            sh = shade * (0.9 if k in ("xn", "yn") else 1.0)
            g.face(pts, sw, n, zr, sh, glob=glob)


def lbox(g, lx, ly, ux, uy, hx, hy, z0, z1, sw, **kw):
    """obox from local centre / local direction."""
    d = Wd(ux, uy)
    ln = math.hypot(d[0], d[1])
    obox(g, W(lx, ly), (d[0] / ln, d[1] / ln), hx, hy, z0, z1, sw, **kw)


def quad_n(g, pts, sw, nrm, shade=1.0, zr=None, glob=None, smooth=False):
    g.face(pts, sw, nrm, zr, shade, smooth, glob)


def cyl(g, c, z0, z1, r, seg, sw, r1=None, caps=(False, True), shade=1.0):
    r1 = r if r1 is None else r1
    a = [2 * math.pi * i / seg for i in range(seg)]
    lo = [(c[0] + r * math.cos(t), c[1] + r * math.sin(t), z0) for t in a]
    hi = [(c[0] + r1 * math.cos(t), c[1] + r1 * math.sin(t), z1) for t in a]
    for i in range(seg):
        j = (i + 1) % seg
        am = (a[i] + a[j]) / 2
        if j == 0:
            am += math.pi
        g.face([lo[i], lo[j], hi[j], hi[i]], sw, (math.cos(am), math.sin(am), 0), None, shade)
    if caps[1]:
        g.face(hi, sw, (0, 0, 1), None, shade)
    if caps[0]:
        g.face(lo, sw, (0, 0, -1), None, shade)


def text_measure(text, height, font):
    t = G()
    lm_lib.text_faces(t, text, (0, 0, 0), (1, 0, 0), (0, 0, 1), height, "black", 0.0, None, font)
    xs = [v[0] for v in t.v]
    zs = [v[2] for v in t.v]
    return max(xs) - min(xs), min(zs), max(zs)


def text_on_curve(g, text, frac, off, zc, height, sw, depth, font, shade=1.0, curve=F):
    """Channel letters centred on the curve point at frac, bent along the curve (faces outward)."""
    start = len(g.v)
    lm_lib.text_faces(g, text, (0, 0, zc), (1, 0, 0), (0, 0, 1), height, sw, depth, None, font, shade)
    L = curve.L
    # flat text faces -y with letters extruded towards -y; curve frame: along = tangent, out = normal.
    # Seen from outside, the CCW tangent points to the viewer's right, so text x runs with increasing frac.
    def fn(v):
        x, y, z = v
        f = frac + x / L
        return Vector(FW(f, off - y, z, 0.0, curve))
    g.xform(start, fn)


# ---------------------------------------------------------------- the stadium body
def build_body(g):
    """Piers, recess back wall, floor + soffit, entablature with cornice, gallery columns, rail, stands' back wall."""
    tower_skip = set()
    for i in range(NP):
        x, y = F.pt(PF[i])
        if in_tower(x, y, 1.2):
            tower_skip.add(i)
    for i in range(NP):
        f = PF[i]
        x, y, tx, ty, nx, ny = F.at(f)
        P = lambda a, o, z: W3(x + tx * a + nx * o, y + ty * a + ny * o, z)
        hw, ch = PIER_W / 2, 0.07   # small chamfer + darker sides: the piers read square, not round, in game
        nW, tW = Wd(nx, ny), Wd(tx, ty)
        zb = ZPOD - 0.02
        if i not in tower_skip:
            # pier: chamfered front corners, sides back to the recess
            zr = (zb, Z_ENT0)
            quad_n(g, [P(-hw + ch, 0, zb), P(hw - ch, 0, zb), P(hw - ch, 0, Z_ENT0), P(-hw + ch, 0, Z_ENT0)], "trim", nW, 0.97, zr)
            for sgn in (-1, 1):
                a0, a1 = sgn * (hw - ch), sgn * hw
                cn = Wd(nx + tx * sgn, ny + ty * sgn)
                quad_n(g, [P(a0, 0, zb), P(a1, -ch, zb), P(a1, -ch, Z_ENT0), P(a0, 0, Z_ENT0)], "trim", cn, 0.86, zr)
                quad_n(g, [P(a1, -ch, zb), P(a1, -PIER_D, zb), P(a1, -PIER_D, Z_ENT0), P(a1, -ch, Z_ENT0)], "trim",
                       Wd(tx * sgn, ty * sgn), 0.72, zr)
            # plinth block at the foot
            zp1 = ZPOD + 0.55
            quad_n(g, [P(-hw - 0.1, 0.12, zb), P(hw + 0.1, 0.12, zb), P(hw + 0.1, 0.12, zp1), P(-hw - 0.1, 0.12, zp1)], "stone", nW, 0.92)
            quad_n(g, [P(-hw - 0.1, 0.12, zp1), P(hw + 0.1, 0.12, zp1), P(hw + 0.1, 0, zp1 + 0.08), P(-hw - 0.1, 0, zp1 + 0.08)], "stone_light", (0, 0, 1), 0.95)
            for sgn in (-1, 1):
                a1 = sgn * (hw + 0.1)
                quad_n(g, [P(a1, 0.12, zb), P(a1, -PIER_D, zb), P(a1, -PIER_D, zp1), P(a1, 0.12, zp1)], "stone",
                       Wd(tx * sgn, ty * sgn), 0.85)
        # bay to the next pier: back wall, recess floor, soffit, entablature, cornice
        f1 = PF[(i + 1) % NP]
        fm = (f + (f1 - f) % 1.0 / 2) % 1.0
        A = lambda o, z: FW(f, o, z)
        B = lambda o, z: FW(f1, o, z)
        nm = FN(fm)
        gate = BAY_KIND.get(i)
        zb0 = ZPOD - 0.05
        s1, s2 = ZPOD + 3.6, ZPOD + 7.4
        if gate in ("gate", "store_bay"):
            quad_n(g, [A(BACK, zb0), B(BACK, zb0), B(BACK, s1), A(BACK, s1)], "black", nm, 0.7)
        else:
            quad_n(g, [A(BACK, zb0), B(BACK, zb0), B(BACK, s1), A(BACK, s1)], "metal", nm, 0.8)
        quad_n(g, [A(BACK, s1), B(BACK, s1), B(BACK, s1 + 0.5), A(BACK, s1 + 0.5)], "concrete", nm, 0.8)
        quad_n(g, [A(BACK, s1 + 0.5), B(BACK, s1 + 0.5), B(BACK, s2), A(BACK, s2)], "metal", nm, 0.75)
        quad_n(g, [A(BACK, s2), B(BACK, s2), B(BACK, s2 + 0.5), A(BACK, s2 + 0.5)], "concrete", nm, 0.75)
        quad_n(g, [A(BACK, s2 + 0.5), B(BACK, s2 + 0.5), B(BACK, Z_ENT0), A(BACK, Z_ENT0)], "metal", nm, 0.62)
        zr0 = ZPOD - 0.02                                  # under the terrace strips that reach into the recess
        quad_n(g, [A(0.0, zr0), B(0.0, zr0), B(BACK, zr0), A(BACK, zr0)], "stone_light", (0, 0, 1), 0.78)
        quad_n(g, [A(0.1, Z_ENT0), B(0.1, Z_ENT0), B(BACK, Z_ENT0), A(BACK, Z_ENT0)], "stone_light", (0, 0, -1), 0.7)
        # entablature: plain band, then a projecting cornice; its top is the gallery floor
        zr = (Z_ENT0, Z_ENT1)
        quad_n(g, [A(0.1, Z_ENT0), B(0.1, Z_ENT0), B(0.1, Z_ENT1 - 0.45), A(0.1, Z_ENT1 - 0.45)], "trim", nm, 1.0, zr)
        quad_n(g, [A(0.1, Z_ENT1 - 0.45), B(0.1, Z_ENT1 - 0.45), B(0.38, Z_ENT1 - 0.3), A(0.38, Z_ENT1 - 0.3)], "stone_light", (nm[0], nm[1], -1.0), 0.78, zr)
        quad_n(g, [A(0.38, Z_ENT1 - 0.3), B(0.38, Z_ENT1 - 0.3), B(0.38, Z_ENT1), A(0.38, Z_ENT1)], "trim", nm, 1.0, zr)
        quad_n(g, [A(0.38, Z_ENT1), B(0.38, Z_ENT1), B(-4.4, Z_ENT1), A(-4.4, Z_ENT1)], "concrete", (0, 0, 1), 0.92)
        # gallery: glass balustrade with a steel top rail, the stands' back parapet behind
        fence(g, A(-0.15, 0), B(-0.15, 0), Z_ENT1, Z_ENT1 + 1.0, tint=(1.9, 1.9, 2.0))
        quad_n(g, [A(-0.12, Z_ENT1 + 1.0), B(-0.12, Z_ENT1 + 1.0), B(-0.12, Z_ENT1 + 1.12), A(-0.12, Z_ENT1 + 1.12)], "steel", nm, 1.0)
        quad_n(g, [A(-0.12, Z_ENT1 + 1.12), B(-0.12, Z_ENT1 + 1.12), B(-0.24, Z_ENT1 + 1.12), A(-0.24, Z_ENT1 + 1.12)], "steel", (0, 0, 1), 1.1)
        quad_n(g, [A(-4.4, Z_ENT1), B(-4.4, Z_ENT1), B(-4.4, ZPOD + 15.0), A(-4.4, ZPOD + 15.0)], "concrete", nm, 0.82)
        quad_n(g, [A(-4.4, ZPOD + 15.0), B(-4.4, ZPOD + 15.0), B(-4.4, Z_GUT + 1.0), A(-4.4, Z_GUT + 1.0)], "metal", nm, 0.7)
    # gallery columns on every second pier (the roof ribs)
    for i in range(0, NP, 2):
        f = PF[i]
        x, y = F.pt(f, -0.55)
        tW = FT(f)
        obox(g, W(x, y), (tW[0], tW[1]), 0.22, 0.22, Z_ENT1, Z_GUT + 0.05, "steel", 0.95, skip=("bottom", "top"))


# ---------------------------------------------------------------- roof
LIP = [(1.55, 18.45), (1.62, 19.2), (1.42, 19.95), (0.95, 20.45), (0.3, 20.65)]
TOPF = [0.2, 0.4, 0.6, 0.8, 1.0]
NCOL = NP * 2                 # 4 roof columns per bay of two piers
Z_IN_TOP, Z_IN_BOT = 18.75, 18.0


def col_frac(m):
    return ((m / 2.0) + 0.5) / NP


def bump(m):
    return math.sin(math.pi * (m % 4) / 4.0)


def amp(f):
    return 0.85 * math.sin(math.pi * f) + 0.25 * f


PILLOW = {}      # roof column -> pillow height factor: the painted parts lie calm, so letters keep straight edges


def roof_top(m, f):
    """Point on the membrane top: f = 0 at the top of the rolled lip, 1 at the inner edge."""
    fr = col_frac(m)
    ox, oy = F.pt(fr, 0.3)
    ix, iy = RI.pt(fr)
    z = ZPOD + 20.65 + (Z_IN_TOP - 20.65) * f
    z += amp(f) * bump(m) * PILLOW.get(m % NCOL, 1.0)
    return W3(ox + (ix - ox) * f, oy + (iy - oy) * f, z)


def roof_row(m, r):
    """Row r of the membrane cross-section: 0..4 the lip, 5..9 the top (TOPF)."""
    if r < len(LIP):
        o, z = LIP[r]
        return FW(col_frac(m), o, ZPOD + z)
    return roof_top(m, TOPF[r - len(LIP)])


def build_roof(g):
    nrow = len(LIP) + len(TOPF)
    for m in range(NCOL):
        m1 = m + 1
        for r in range(nrow - 1):
            a, b, c, d = roof_row(m, r), roof_row(m1, r), roof_row(m1, r + 1), roof_row(m, r + 1)
            n0 = len(g.v)
            quad_n(g, [a, b, c, d], "white", (0, 0, 1) if r >= 3 else FN(col_frac(m + 0.5)), 0.97, glob=True, smooth=True)
            if m % 4 == 0 or m1 % 4 == 0:
                for vi in range(n0, len(g.v)):
                    q = Vector(g.v[vi])
                    on_m = min((q - Vector(a)).length, (q - Vector(d)).length) < 1e-3
                    if (m if on_m else m1) % 4 == 0:
                        cc = g.col[vi]
                        g.col[vi] = (cc[0] * 0.74, cc[1] * 0.75, cc[2] * 0.79, cc[3])   # welded seam between bays
        fr0, fr1 = col_frac(m), col_frac(m1)
        # inner fascia (scalloped top) and the underside back to the gutter
        it0, it1 = roof_top(m, 1.0), roof_top(m1, 1.0)
        ib0, ib1 = W3(*RI.pt(fr0), ZPOD + Z_IN_BOT), W3(*RI.pt(fr1), ZPOD + Z_IN_BOT)
        quad_n(g, [ib0, ib1, it1, it0], "white", Wd(*[-v for v in RI.at(col_frac(m + 0.5))[4:6]]), 0.92, glob=True)
        gi0, gi1 = FW(fr0, 0.6, Z_GUT), FW(fr1, 0.6, Z_GUT)
        mid = lambda fr, ib: tuple((Vector(FW(fr, 0.6, Z_GUT)) + Vector(W3(*RI.pt(fr), ZPOD + Z_IN_BOT))) / 2 + Vector((0, 0, 0.12)))
        u0, u1 = mid(fr0, ib0), mid(fr1, ib1)
        quad_n(g, [gi0, gi1, u1, u0], "steel", (0, 0, -1), 1.0, glob=True)
        quad_n(g, [u0, u1, ib1, ib0], "steel", (0, 0, -1), 1.0, glob=True)
        # steel gutter under the rolled edge: outer face and underside
        go = lambda fr, z: FW(fr, 1.6, z)
        quad_n(g, [go(fr0, Z_GUT), go(fr1, Z_GUT), go(fr1, ZPOD + 18.45), go(fr0, ZPOD + 18.45)], "metal", FN(col_frac(m + 0.5)), 1.1)
        quad_n(g, [go(fr0, Z_GUT), go(fr1, Z_GUT), gi1, gi0], "metal", (0, 0, -1), 0.9)
    # radial trusses under the membrane, one per gallery column
    for m in range(0, NCOL, 4):
        fr = col_frac(m)
        a = Vector(FW(fr, -0.55, Z_GUT - 0.05))
        b = Vector(W3(*RI.pt(fr), ZPOD + Z_IN_BOT - 0.05))
        mid = (a + b) / 2 - Vector((0, 0, 0.9))
        for p, q in ((a, mid), (mid, b)):
            g.beam(tuple(p), tuple(q), 0.15, 0.15, "metal")
        g.beam(tuple(a), tuple(b), 0.08, 0.08, "metal")
    # catwalk ring with floodlight boxes under the inner edge
    for m in range(0, NCOL, 2):
        fr0, fr1 = col_frac(m), col_frac(m + 2)
        p0, p1 = Vector(W3(*RI.pt(fr0, 1.2), ZPOD + Z_IN_BOT - 0.5)), Vector(W3(*RI.pt(fr1, 1.2), ZPOD + Z_IN_BOT - 0.5))
        g.beam(tuple(p0), tuple(p1), 0.5, 0.3, "metal")


def roof_decal(g, m0, m1, fa, fb, slot, rect, outward_top=True, shade=1.0):
    """Atlas image painted on the membrane over columns m0..m1, rows fa..fb (f grid of TOPF + 0); follows the pillows.
    Letter tops point to the outer edge; reading left to right as seen from across the bowl."""
    fs = [0.0] + TOPF
    rows = [f for f in fs if fa - 1e-6 <= f <= fb + 1e-6]
    X, Y, Wr, Hr = rect
    for m in range(m0, m1):
        for fi in range(len(rows) - 1):
            f0, f1 = rows[fi], rows[fi + 1]
            P = lambda mm, ff: tuple(Vector(roof_top(mm, ff)) + Vector((0, 0, 0.1)))
            xi = lambda mm: X + Wr * (m1 - mm) / (m1 - m0)
            yi = lambda ff: Y + Hr * (ff - fa) / (fb - fa)
            pts = [P(m + 1, f1), P(m, f1), P(m, f0), P(m + 1, f0)]
            uvs = [lm_lib.lm_uv(slot, xi(m + 1), yi(f1)), lm_lib.lm_uv(slot, xi(m), yi(f1)),
                   lm_lib.lm_uv(slot, xi(m), yi(f0)), lm_lib.lm_uv(slot, xi(m + 1), yi(f0))]
            lmq(g, pts, uvs, (0, 0, 1), shade)


# ---------------------------------------------------------------- bowl
ZP = None   # pitch level, set from the ground under it


def build_bowl(g):
    global ZP
    zmax = max(gzl(*S0.pt(i / 64)) for i in range(64))
    zmax = max(zmax, max(gzl(x, y) for x in range(-28, 29, 4) for y in range(-18, 19, 4)))
    ZP = max(ZPOD + 0.5, zmax + 0.15)
    zl1, zl2, zu1 = ZP + 5.1, ZP + 6.7, ZPOD + 14.0
    nseg = NP
    sl = RECT["seats_light"]
    sd = RECT["seats_dark"]
    for k in range(nseg):
        f0, f1 = k / nseg, (k + 1) / nseg
        # grass floor fan
        quad_n(g, [W3(0, 0, ZP), W3(*S0.pt(f0), ZP), W3(*S0.pt(f1), ZP)], "plant", (0, 0, 1), 1.0)
        # pitch wall (advertising boards: dark with a white top line)
        inn = Wd(*[-v for v in S0.at((f0 + f1) / 2)[4:6]])
        quad_n(g, [W3(*S0.pt(f0), ZP), W3(*S0.pt(f1), ZP), W3(*S0.pt(f1), ZP + 1.0), W3(*S0.pt(f0), ZP + 1.0)], "black", inn, 0.9)
        # lower tier: light seats, with BEŞİKTAŞ JK across the north-east side
        a0, a1 = Vector(W3(*S0.pt(f0), ZP + 1.0)), Vector(W3(*S0.pt(f1), ZP + 1.0))
        b0, b1 = Vector(W3(*S1.pt(f0), zl1)), Vector(W3(*S1.pt(f1), zl1))
        nrm = tuple((b0 - a0).cross(a1 - a0).normalized())
        if nrm[2] < 0:
            nrm = tuple(-v for v in nrm)
        if SEAT_BJK[0] <= k < SEAT_BJK[1]:
            x, y, w, h = RECT["seat_bjk"]
            u0 = x + w * (SEAT_BJK[1] - k) / (SEAT_BJK[1] - SEAT_BJK[0])
            u1 = x + w * (SEAT_BJK[1] - k - 1) / (SEAT_BJK[1] - SEAT_BJK[0])
            uvs = [lm_lib.lm_uv(1, u0, y + h), lm_lib.lm_uv(1, u1, y + h), lm_lib.lm_uv(1, u1, y), lm_lib.lm_uv(1, u0, y)]
        else:
            x, y, w, h = sl
            q = k % 4
            uvs = [lm_lib.lm_uv(1, x + w * q / 4, y + h), lm_lib.lm_uv(1, x + w * (q + 1) / 4, y + h),
                   lm_lib.lm_uv(1, x + w * (q + 1) / 4, y), lm_lib.lm_uv(1, x + w * q / 4, y)]
        lmq(g, [a0, a1, b1, b0], uvs, nrm, 1.0)
        # boxes band and walkway
        inn1 = Wd(*[-v for v in S1.at((f0 + f1) / 2)[4:6]])
        quad_n(g, [tuple(b0), tuple(b1), W3(*S1.pt(f1), zl2), W3(*S1.pt(f0), zl2)], "glass", inn1, 0.7)
        quad_n(g, [W3(*S1.pt(f0), zl2), W3(*S1.pt(f1), zl2), W3(*S2.pt(f1), zl2), W3(*S2.pt(f0), zl2)], "concrete", (0, 0, 1), 0.8)
        # upper tier: dark seats, "Tüpraş Stadyumu" across the north-east side, up to the back parapet
        c0, c1 = Vector(W3(*S2.pt(f0), zl2)), Vector(W3(*S2.pt(f1), zl2))
        d0, d1 = Vector(FW(f0 * 1.0, -4.75, zu1)), Vector(FW(f1, -4.75, zu1))
        nrm = tuple((d0 - c0).cross(c1 - c0).normalized())
        if nrm[2] < 0:
            nrm = tuple(-v for v in nrm)
        if SEAT_TUP[0] <= k < SEAT_TUP[1]:
            x, y, w, h = RECT["seat_tupras"]
            u0 = x + w * (SEAT_TUP[1] - k) / (SEAT_TUP[1] - SEAT_TUP[0])
            u1 = x + w * (SEAT_TUP[1] - k - 1) / (SEAT_TUP[1] - SEAT_TUP[0])
            uvs = [lm_lib.lm_uv(1, u0, y + h), lm_lib.lm_uv(1, u1, y + h), lm_lib.lm_uv(1, u1, y), lm_lib.lm_uv(1, u0, y)]
        else:
            x, y, w, h = sd
            q = k % 4
            uvs = [lm_lib.lm_uv(1, x + w * q / 4, y + h), lm_lib.lm_uv(1, x + w * (q + 1) / 4, y + h),
                   lm_lib.lm_uv(1, x + w * (q + 1) / 4, y), lm_lib.lm_uv(1, x + w * q / 4, y)]
        lmq(g, [c0, c1, d1, d0], uvs, nrm, 1.0)
        quad_n(g, [tuple(d0), tuple(d1), FW(f1, -4.75, ZPOD + 15.0), FW(f0, -4.75, ZPOD + 15.0)], "concrete",
               Wd(*[-v for v in F.at((f0 + f1) / 2)[4:6]]), 0.85)
    # the pitch itself (atlas), 52 x 33.6 m incl. run-off
    x, y, w, h = RECT["pitch"]
    pw, ph = 26.0, 26.0 * h / w
    lmq(g, [W3(-pw, -ph, ZP + 0.03), W3(pw, -ph, ZP + 0.03), W3(pw, ph, ZP + 0.03), W3(-pw, ph, ZP + 0.03)],
        lm_uvs(2, RECT["pitch"]), (0, 0, 1))
    # two goal frames
    for sx in (-1, 1):
        gx = sx * (pw - 1.0)
        for gy in (-1.9, 1.9):
            g.beam(W3(gx, gy, ZP), W3(gx, gy, ZP + 1.25), 0.1, 0.1, "white")
        g.beam(W3(gx, -1.9, ZP + 1.25), W3(gx, 1.9, ZP + 1.25), 0.1, 0.1, "white")
    # two video screens under the roof at the ends
    for sx in (-1, 1):
        f = 0.0 if sx > 0 else 0.5
        p = Vector(FW(f, -9.0, ZPOD + 15.6))
        nrm = FN(f)
        tW = Vector(FT(f))
        n_in = Vector((-nrm[0], -nrm[1], 0))
        c = p
        quad_n(g, [tuple(c - tW * 5 + Vector((0, 0, -1.6))), tuple(c + tW * 5 + Vector((0, 0, -1.6))),
                   tuple(c + tW * 5 + Vector((0, 0, 1.6))), tuple(c - tW * 5 + Vector((0, 0, 1.6)))], "screen", tuple(n_in), 1.0)


# ---------------------------------------------------------------- podium ledge, railings, gate stairs
BAY_KIND = {}    # pier index i -> bay kind for the bay between pier i and i+1


def build_podium(g, gp, col):
    run = 0.0                                                  # wall length so far: the stone courses run on from bay to bay
    for i in range(NP):
        f, f1 = PF[i], PF[(i + 1) % NP]
        fm = (f + (f1 - f) % 1.0 / 2) % 1.0
        xm, ym = F.pt(fm)
        if in_terrace(xm, ym) or in_tower(xm, ym, 1.0):
            continue
        # ledge segments run pier centre to pier centre
        A = lambda o, z: FW(f, o, z)
        B = lambda o, z: FW(f1, o, z)
        ga, gb = gz(*A(LEDGE, 0)[:2]), gz(*B(LEDGE, 0)[:2])
        nm = FN(fm)
        kind = BAY_KIND.get(i)
        if kind == "gate" and min(ga, gb) < ZPOD - 0.25:
            build_gate_stair(g, i, f, f1, min(ga, gb))
            continue
        if min(ga, gb) > ZPOD + 0.05 and min(gz(*A(0, 0)[:2]), gz(*B(0, 0)[:2])) > ZPOD + 0.05:
            continue
        quad_n(g, [A(0.0, ZPOD), B(0.0, ZPOD), B(LEDGE, ZPOD), A(LEDGE, ZPOD)], "stone_light", (0, 0, 1), 0.9)
        if min(ga, gb) < ZPOD - 0.05:
            p0, p1 = Vector(A(LEDGE, 0)), Vector(B(LEDGE, 0))
            ln = (p1 - p0).length
            ashlar_poly(g, lambda u, z: tuple(p0.lerp(p1, (u - run) / ln) + Vector((0, 0, z))),
                        [(run, ga - 0.3), (run + ln, gb - 0.3), (run + ln, ZPOD - 0.22), (run, ZPOD - 0.22)], ZPOD - 0.22, nm, 0.95)
            run += ln
            quad_n(g, [A(LEDGE + 0.15, ZPOD - 0.22), B(LEDGE + 0.15, ZPOD - 0.22), B(LEDGE + 0.15, ZPOD + 0.06), A(LEDGE + 0.15, ZPOD + 0.06)], "stone_light", nm, 1.0)
            quad_n(g, [A(LEDGE, ZPOD - 0.22), B(LEDGE, ZPOD - 0.22), B(LEDGE + 0.15, ZPOD - 0.22), A(LEDGE + 0.15, ZPOD - 0.22)], "stone", (0, 0, -1), 0.7)
            quad_n(g, [A(LEDGE + 0.15, ZPOD + 0.06), B(LEDGE + 0.15, ZPOD + 0.06), B(LEDGE - 0.1, ZPOD + 0.06), A(LEDGE - 0.1, ZPOD + 0.06)], "stone_light", (0, 0, 1), 1.0)
            # black railing on the ledge edge where the drop is real, crest plaques every fourth bay
            if ZPOD - min(ga, gb) > 0.7:
                for p_ in (A, ):
                    c = p_(LEDGE - 0.1, 0)
                    obox(g, c[:2], FT(f)[:2], 0.05, 0.05, ZPOD, ZPOD + 1.3, "black", skip=("bottom",))
                fence(g, A(LEDGE - 0.1, 0), B(LEDGE - 0.1, 0), ZPOD + 0.04, ZPOD + 1.3)
                quad_n(g, [A(LEDGE - 0.05, ZPOD + 1.25), B(LEDGE - 0.05, ZPOD + 1.25), B(LEDGE - 0.05, ZPOD + 1.32), A(LEDGE - 0.05, ZPOD + 1.32)], "black", nm, 1.0)
                quad_n(g, [A(LEDGE - 0.05, ZPOD + 1.32), B(LEDGE - 0.05, ZPOD + 1.32), B(LEDGE - 0.15, ZPOD + 1.32), A(LEDGE - 0.15, ZPOD + 1.32)], "black", (0, 0, 1), 1.0)
                c = Vector(FW(fm, LEDGE - 0.04, ZPOD + 0.72))
                crest(g, c, FT(fm), (0, 0, 1), 0.5, nm)


def build_gate_stair(g, i, f, f1, gbase):
    """Gate: a stair cut into the podium ledge up to the recess, cheek walls left and right."""
    rise = ZPOD - gbase
    n = max(2, int(math.ceil(rise / 0.18)))
    h = rise / n
    nm = FN((f + (f1 - f) % 1.0 / 2) % 1.0)
    A = lambda o, z: FW(f, o, z)
    B = lambda o, z: FW(f1, o, z)
    for k in range(n):
        o0 = LEDGE - LEDGE * k / n
        o1 = LEDGE - LEDGE * (k + 1) / n
        z0, z1 = gbase + h * k, gbase + h * (k + 1)
        quad_n(g, [A(o0, z0 - 0.02), B(o0, z0 - 0.02), B(o0, z1), A(o0, z1)], "stone", nm, 0.85)
        quad_n(g, [A(o0, z1), B(o0, z1), B(o1, z1), A(o1, z1)], "stone_light", (0, 0, 1), 0.95)
    for fr, sgn in ((f, -1), (f1, 1)):
        side = Wd(*[v * sgn for v in F.at(fr)[2:4]])
        side = (-side[0], -side[1], 0)
        P = lambda o, z: FW(fr, o, z)
        quad_n(g, [P(LEDGE, gbase - 0.4), P(0.0, gbase - 0.4), P(0.0, ZPOD), P(LEDGE, ZPOD)], "stone", side, 0.8)
        # cheek wall cap
        quad_n(g, [P(LEDGE, gbase - 0.4), P(LEDGE, ZPOD + 0.06), FW(fr, LEDGE, ZPOD + 0.06, 0.35 * sgn), FW(fr, LEDGE, gbase - 0.4, 0.35 * sgn)],
               "stone", nm, 0.9)


# ---------------------------------------------------------------- the south-east (Dolmabahçe) entrance
def build_entrance(g, col):
    """Terrace with parapet, grand stair, Maraton tower, club store under the terrace, free-standing letters."""
    lt = TERR_LX
    # terrace top: strips from the facade curve out to the front line, either side of the stair
    stair_w = 5.0
    for y0, y1 in ((-TERR_LY, -stair_w), (stair_w, TERR_LY)):
        n = 10
        for k in range(n):
            ya, yb = y0 + (y1 - y0) * k / n, y0 + (y1 - y0) * (k + 1) / n
            quad_n(g, [W3(xf(ya), ya, ZPOD), W3(xf(yb), yb, ZPOD), W3(lt, yb, ZPOD), W3(lt, ya, ZPOD)], "stone_light", (0, 0, 1), 0.92)
    # front wall (rusticated stone) with the parapet; store + café openings are cut into it
    zpar = ZPOD + 1.0
    store = (-22.4, -8.2)
    cafe = (16.8, 24.0)
    segs = [(-TERR_LY, store[0]), (store[1], -stair_w), (stair_w, TOWER[2]), (TOWER[3], cafe[0]), (cafe[1], TERR_LY)]
    zc = zpar - 0.18                                           # underside of the coping
    front = lambda u, z: W3(lt, u - TERR_LY, z)
    for a, b in segs:
        ashlar_poly(g, front, [(a + TERR_LY, gzl(lt, a) - 0.4), (b + TERR_LY, gzl(lt, b) - 0.4), (b + TERR_LY, zc), (a + TERR_LY, zc)], zc, Wd(1, 0), 0.97)
        coping(g, (lt, a - (0.1 if a == -TERR_LY else 0.0)), (lt, b + (0.1 if b == TERR_LY else 0.0)), (1, 0), zpar,
               a == -TERR_LY, b == TERR_LY)
    for a, b in ((store[0], store[1]), (cafe[0], cafe[1])):
        # lintel above the shop opening
        ga = min(gzl(lt, a), gzl(lt, b))
        zt = ga + 2.75
        ashlar_poly(g, front, [(a + TERR_LY, zt), (b + TERR_LY, zt), (b + TERR_LY, zc), (a + TERR_LY, zc)], zc, Wd(1, 0), 0.97)
        coping(g, (lt, a), (lt, b), (1, 0), zpar)
    # sides of the terrace
    for sgn in (-1, 1):
        ly = sgn * TERR_LY
        x0 = xf(ly)
        ashlar_poly(g, lambda u, z: W3(lt - u, ly, z), [(0.0, gzl(lt, ly) - 0.4), (lt - x0, gzl(x0, ly) - 0.4), (lt - x0, zc), (0.0, zc)], zc, Wd(0, sgn), 0.93)
        coping(g, (x0, ly), (lt - 0.45, ly), (0, sgn), zpar)
    # parapet inner faces (seen from the terrace)
    for a, b in segs + [store, cafe]:
        quad_n(g, [W3(lt - 0.45, a, ZPOD), W3(lt - 0.45, b, ZPOD), W3(lt - 0.45, b, zpar), W3(lt - 0.45, a, zpar)], "stone_light", Wd(-1, 0), 0.85)
    for sgn in (-1, 1):
        yi = sgn * (TERR_LY - 0.45)
        x0 = xf(sgn * TERR_LY)
        quad_n(g, [W3(x0, yi, ZPOD), W3(lt - 0.45, yi, ZPOD), W3(lt - 0.45, yi, zpar), W3(x0, yi, zpar)], "stone_light", Wd(0, -sgn), 0.85)
    # grand stair: from the plaza at the front line up to the terrace, cheek walls with planters
    gb = gzl(lt + 0.5, 0.0)
    rise = ZPOD - gb
    n = int(math.ceil(rise / 0.17))
    h = rise / n
    run = 0.34
    top_lx = lt - run * n
    for k in range(n):
        x0, x1 = lt - run * k, lt - run * (k + 1)
        z0, z1 = gb + h * k, gb + h * (k + 1)
        quad_n(g, [W3(x0, -stair_w, z0 - 0.02), W3(x0, stair_w, z0 - 0.02), W3(x0, stair_w, z1), W3(x0, -stair_w, z1)], "stone", Wd(1, 0), 0.82)
        quad_n(g, [W3(x0, -stair_w, z1), W3(x0, stair_w, z1), W3(x1, stair_w, z1), W3(x1, -stair_w, z1)], "stone_light", (0, 0, 1), 0.98)
    # landing between the stair top and the colonnade
    xa = xf(stair_w)
    quad_n(g, [W3(top_lx, -stair_w, ZPOD), W3(top_lx, stair_w, ZPOD), W3(xa, stair_w, ZPOD), W3(xa, -stair_w, ZPOD)], "stone_light", (0, 0, 1), 0.95)
    for sgn in (-1, 1):
        y = sgn * stair_w
        # cheek wall: stone slab stepping down with the stair, 0.5 m above the treads
        pts = [(lt + 0.4, y), (top_lx, y)]
        for (a, b) in zip(pts, pts[1:]):
            ls = a[0] - b[0]
            ashlar_poly(g, lambda u, z: W3(a[0] - u, y, z), [(0.0, gb - 0.3), (ls, ZPOD - 0.4), (ls, ZPOD + 1.0), (0.0, gb + 0.9)], ZPOD + 1.0, Wd(0, -sgn), 0.9)
            ashlar_poly(g, lambda u, z: W3(a[0] - u, y + sgn * 0.5, z), [(0.0, gb - 0.3), (0.4, gb - 0.3), (ls, ZPOD - 0.1), (ls, ZPOD + 1.0), (0.0, gb + 0.9)],
                        ZPOD + 1.0, Wd(0, sgn), 0.93)
            quad_n(g, [W3(a[0], y, gb + 0.9), W3(b[0], y, ZPOD + 1.0), W3(b[0], y + sgn * 0.5, ZPOD + 1.0), W3(a[0], y + sgn * 0.5, gb + 0.9)],
                   "stone_light", (0, 0, 1), 1.0)
        ashlar_poly(g, lambda u, z: W3(lt + 0.4, y + sgn * u, z), [(0.0, gb - 0.3), (0.5, gb - 0.3), (0.5, gb + 0.9), (0.0, gb + 0.9)], gb + 0.9, Wd(1, 0), 0.97)
    # collision: stair as a ramp along the nosings, terrace blocks either side, the tower
    col.hull([W3(lt + 0.4, -stair_w, gb - 0.5), W3(lt + 0.4, stair_w, gb - 0.5), W3(lt + 0.4, -stair_w, gb + 0.02),
              W3(lt + 0.4, stair_w, gb + 0.02), W3(top_lx, -stair_w, ZPOD), W3(top_lx, stair_w, ZPOD),
              W3(top_lx, -stair_w, gb - 0.5), W3(top_lx, stair_w, gb - 0.5)])
    col.prism([W(top_lx - 0.01, -stair_w + 0.01), W(top_lx - 0.01, stair_w - 0.01), W(xa - 1.0, stair_w - 0.01), W(xa - 1.0, -stair_w + 0.01)], gb - 0.5, ZPOD)
    for ya, yb in ((-TERR_LY, -stair_w - 0.01), (stair_w + 0.01, TERR_LY)):
        xin = xf(ya) + 0.15
        xin2 = xf(yb) + 0.15
        col.prism([W(min(xin, xin2) - 0.5, ya), W(lt + 0.12, ya), W(lt + 0.12, yb), W(min(xin, xin2) - 0.5, yb)], gb - 1.0, ZPOD)
        col.prism([W(lt - 0.45, ya + 0.005), W(lt + 0.12, ya + 0.005), W(lt + 0.12, yb - 0.005), W(lt - 0.45, yb - 0.005)], ZPOD + 0.005, zpar)
    # Maraton tower
    tx0, tx1, ty0, ty1 = TOWER
    zt = ZPOD + 14.6
    gt = min(gzl(tx1, ty0), gzl(tx1, ty1)) - 0.5
    for (a, b, nrm, sh) in (((tx1, ty0), (tx1, ty1), (1, 0), 1.0), ((tx1, ty1), (tx0, ty1), (0, 1), 0.92),
                            ((tx0, ty0), (tx1, ty0), (0, -1), 0.9)):
        ashlar_wall(g, a, b, gt, zt, nrm, sh)
    # thin cornice; its coping is the tower's only top face
    for (a, b, nrm) in (((tx1 + 0.25, ty0 - 0.25), (tx1 + 0.25, ty1 + 0.25), (1, 0)), ((tx1 + 0.25, ty1 + 0.25), (tx0, ty1 + 0.25), (0, 1)),
                        ((tx0, ty0 - 0.25), (tx1 + 0.25, ty0 - 0.25), (0, -1))):
        quad_n(g, [W3(*a, zt - 0.6), W3(*b, zt - 0.6), W3(*b, zt), W3(*a, zt)], "stone", Wd(*nrm), 1.08)
    quad_n(g, [W3(tx0, ty0 - 0.25, zt), W3(tx1 + 0.25, ty0 - 0.25, zt), W3(tx1 + 0.25, ty1 + 0.25, zt), W3(tx0, ty1 + 0.25, zt)], "stone", (0, 0, 1), 0.95)
    # the old İnönü tower's slit windows: one column of small dark squares on each street face (refs 03, 04)
    def window(c, nrm_l, s=0.62):
        nx, ny = nrm_l
        tx_, ty_ = -ny, nx
        P = lambda a, b, o: W3(c[0] + tx_ * a + nx * o, c[1] + ty_ * a + ny * o, c[2] + b)
        quad_n(g, [P(-s / 2, -s / 2, 0.03), P(s / 2, -s / 2, 0.03), P(s / 2, s / 2, 0.03), P(-s / 2, s / 2, 0.03)], "black", Wd(nx, ny), 0.75)
        quad_n(g, [P(-s / 2 - 0.08, -s / 2 - 0.1, 0.04), P(s / 2 + 0.08, -s / 2 - 0.1, 0.04), P(s / 2 + 0.08, -s / 2, 0.04),
                   P(-s / 2 - 0.08, -s / 2, 0.04)], "stone", Wd(nx, ny), 1.05)
    for k in range(5):
        z = ZPOD + 1.8 + 2.45 * k
        if k < 3:                                     # the crest takes the top of this face
            window((tx0 + (tx1 - tx0) * 0.55, ty1, z), (0, 1))
        window((tx0 + (tx1 - tx0) * 0.55, ty0, z), (0, -1))
        window((tx1, ty0 + 1.05, z), (1, 0))
    yc = (ty0 + ty1) / 2
    gd = gzl(tx1, yc)
    quad_n(g, [W3(tx1 + 0.02, yc - 0.8, gd), W3(tx1 + 0.02, yc + 0.8, gd), W3(tx1 + 0.02, yc + 0.8, gd + 2.4), W3(tx1 + 0.02, yc - 0.8, gd + 2.4)], "wood_dark", Wd(1, 0), 0.8)
    quad_n(g, [W3(tx1 + 0.03, yc - 0.95, gd + 2.4), W3(tx1 + 0.03, yc + 0.95, gd + 2.4), W3(tx1 + 0.03, yc + 0.95, gd + 2.55), W3(tx1 + 0.03, yc - 0.95, gd + 2.55)], "black", Wd(1, 0), 1.0)
    # the big crest on the tower front, facing the clock tower square
    crest(g, W3(tx1 + 0.05, yc + 0.6, ZPOD + 10.3), Wd(0, 1), (0, 0, 1), 5.2, Wd(1, 0))
    # and on the face a southbound driver sees
    crest(g, W3((tx0 + tx1) / 2 + 0.3, ty1 + 0.05, ZPOD + 10.7), Wd(-1, 0), (0, 0, 1), 5.0, Wd(0, 1))
    col.prism([W(tx0 - 0.5, ty0 - 0.3), W(tx1 + 0.3, ty0 - 0.3), W(tx1 + 0.3, ty1 + 0.3), W(tx0 - 0.5, ty1 + 0.3)], gt - 0.5, zt)
    # club store "KARTAL YUVASI" under the terrace (left of the stair seen from the square)
    a, b = store
    ga = min(gzl(lt, a), gzl(lt, b))
    zt_ = ga + 2.75
    depth = 0.45
    shop = RECT["shop"]
    nb = 4
    for k in range(nb):
        y0 = a + (b - a) * k / nb
        y1 = a + (b - a) * (k + 1) / nb
        x, y, w, h = shop
        uvs = lm_uvs(2, (x + w * k / nb, y, w / nb, h))
        lmq(g, [W3(lt - depth, y0, ga), W3(lt - depth, y1, ga), W3(lt - depth, y1, zt_ - 0.25), W3(lt - depth, y0, zt_ - 0.25)],
            uvs, Wd(1, 0), 1.0, tint=(0.9, 0.95, 1.0))
        # mullions
        lbox(g, lt - depth + 0.06, y0, 1, 0, 0.06, 0.06, ga, zt_ - 0.25, "black")
    lbox(g, lt - depth + 0.06, b, 1, 0, 0.06, 0.06, ga, zt_ - 0.25, "black")
    quad_n(g, [W3(lt - depth, a, zt_ - 0.25), W3(lt - depth, b, zt_ - 0.25), W3(lt - depth, b, zt_), W3(lt - depth, a, zt_)], "black", Wd(1, 0), 0.9)
    quad_n(g, [W3(lt - depth, a, zt_), W3(lt - depth, b, zt_), W3(lt, b, zt_), W3(lt, a, zt_)], "black", (0, 0, -1), 0.6)
    for yy, sg in ((a, 1), (b, -1)):
        quad_n(g, [W3(lt, yy, ga), W3(lt - depth, yy, ga), W3(lt - depth, yy, zt_), W3(lt, yy, zt_)], "stone", Wd(0, sg), 0.8)
    # sign: black fascia on the parapet, white channel letters, the crest, a red line under it
    zs0, zs1 = zt_ + 0.05, zt_ + 1.15
    fx = lt + 0.12
    lbox(g, lt + 0.06, (a + b) / 2, 0, 1, (b - a) / 2 + 0.25, 0.08, zs0, zs1, "black", skip=("bottom", "xn"))
    quad_n(g, [W3(fx + 0.01, a - 0.25, zs0 - 0.12), W3(fx + 0.01, b + 0.25, zs0 - 0.12), W3(fx + 0.01, b + 0.25, zs0), W3(fx + 0.01, a - 0.25, zs0)], "red", Wd(1, 0), 1.0)
    crest(g, W3(fx + 0.02, a + 0.75, (zs0 + zs1) / 2), Wd(0, 1), (0, 0, 1), 1.0, Wd(1, 0))
    sx = (a + 1.4 + b - 0.2) / 2
    lm_lib.text_faces(g, "KARTAL YUVASI", W3(fx + 0.01, sx, (zs0 + zs1) / 2), Wd(0, 1), (0, 0, 1), 0.62, "white", 0.07,
                      (b - a) - 2.2, FONT_STORE)
    # café / ticket hall on the other side of the tower: glazed, with a BİLET sign
    a, b = cafe
    ga = min(gzl(lt, a), gzl(lt, b))
    for k in range(2):
        y0, y1 = a + (b - a) * k / 2, a + (b - a) * (k + 1) / 2
        lmq(g, [W3(lt - 0.4, y0, ga), W3(lt - 0.4, y1, ga), W3(lt - 0.4, y1, ga + 2.5), W3(lt - 0.4, y0, ga + 2.5)],
            lm_uvs(3, RECT["ticket"]), Wd(1, 0), 1.0)
        if k == 1:                                             # the second trio of windows has its own numbers
            z0, z1 = ga + 2.5 * (1 - 20 / 112), ga + 2.5
            lmq(g, [W3(lt - 0.38, y0, z0), W3(lt - 0.38, y1, z0), W3(lt - 0.38, y1, z1), W3(lt - 0.38, y0, z1)], lm_uvs(1, RECT["gise_456"]), Wd(1, 0), 1.0)
        lbox(g, lt - 0.34, y0, 1, 0, 0.05, 0.05, ga, ga + 2.5, "black")
    quad_n(g, [W3(lt - 0.4, a, ga + 2.5), W3(lt - 0.4, b, ga + 2.5), W3(lt - 0.4, b, ga + 2.75), W3(lt - 0.4, a, ga + 2.75)], "black", Wd(1, 0), 0.9)
    quad_n(g, [W3(lt - 0.4, a, ga + 2.75), W3(lt - 0.4, b, ga + 2.75), W3(lt, b, ga + 2.75), W3(lt, a, ga + 2.75)], "stone", (0, 0, -1), 0.6)
    for yy, sg in ((a, 1), (b, -1)):
        quad_n(g, [W3(lt, yy, ga), W3(lt - 0.4, yy, ga), W3(lt - 0.4, yy, ga + 2.75), W3(lt, yy, ga + 2.75)], "stone", Wd(0, sg), 0.8)
    zs0, zs1 = ga + 2.8, ga + 3.9
    lbox(g, lt + 0.06, (a + b) / 2, 0, 1, (b - a) / 2 + 0.25, 0.08, zs0, zs1, "black", skip=("bottom", "xn"))
    quad_n(g, [W3(fx + 0.01, a - 0.25, zs0 - 0.12), W3(fx + 0.01, b + 0.25, zs0 - 0.12), W3(fx + 0.01, b + 0.25, zs0), W3(fx + 0.01, a - 0.25, zs0)], "red", Wd(1, 0), 1.0)
    lm_lib.text_faces(g, "BİLET GİŞESİ", W3(fx + 0.01, (a + b) / 2, (zs0 + zs1) / 2), Wd(0, 1), (0, 0, 1), 0.74, "white", 0.06,
                      (b - a) - 0.5, FONT_STORE)
    # free-standing "Beşiktaş JK" letters on a black plinth in the square, turned 30 degrees towards the
    # northbound approach on Meclis-i Mebusan Cd (they still read from across the avenue)
    bjk_letters(g, col, (lt + 4.0, 12.0), -30.0)
    return top_lx


# ---------------------------------------------------------------- dressing: flags, lamps, trees, booths, fans
WIND = Vector((0.82, 0.57, 0.0)).normalized()


def flag(g, col, x, y, z, kind, h=9.0, w=2.7, fh=1.8, collide=True, phase=0.0):
    cyl(g, (x, y), z - 0.3, z + h, 0.085, 6, "metal_light", r1=0.06)
    g.box(x - 0.11, x + 0.11, y - 0.11, y + 0.11, z + h, z + h + 0.2, "yellow")
    if collide:
        col.prism([(x - 0.15, y - 0.15), (x + 0.15, y - 0.15), (x + 0.15, y + 0.15), (x - 0.15, y + 0.15)], z - 0.5, z + 3.0)
    d = WIND
    side = Vector((-d.y, d.x, 0))
    ncol = 4
    top, bot = z + h - 0.15, z + h - 0.15 - fh
    rect = RECT["stripes"] if kind == "bjk" else RECT["tr_flag"]
    X, Y, Wr, Hr = rect
    pts = []
    for k in range(ncol + 1):
        t = k / ncol
        o = 0.22 * math.sin(phase + t * 3.2) * t
        p = Vector((x, y, 0)) + d * (0.1 + w * t) + side * o
        pts.append(p)
    for k in range(ncol):
        p0, p1 = pts[k], pts[k + 1]
        q = [(p0.x, p0.y, bot - 0.08 * k), (p1.x, p1.y, bot - 0.08 * (k + 1)), (p1.x, p1.y, top), (p0.x, p0.y, top)]
        u0, u1 = X + Wr * k / ncol, X + Wr * (k + 1) / ncol
        uvs = [lm_lib.lm_uv(1, u0, Y + Hr), lm_lib.lm_uv(1, u1, Y + Hr), lm_lib.lm_uv(1, u1, Y), lm_lib.lm_uv(1, u0, Y)]
        n = tuple((p1 - p0).cross(Vector((0, 0, 1))).normalized())
        lmq(g, q, uvs, n, 1.0, two_sided=True)
    if kind == "bjk":
        pm = (pts[2] + pts[1]) / 2 * 0.0 + pts[2]
        n = (pts[3] - pts[1]).cross(Vector((0, 0, 1))).normalized()
        c = Vector((pm.x, pm.y, (top + bot) / 2 - 0.08)) + n * 0.03
        tan = (pts[3] - pts[1]).normalized()
        crest(g, c, tan, (0, 0, 1), 1.2, tuple(n))
        crest(g, c - n * 0.06, -tan, (0, 0, 1), 1.2, tuple(-n))


def lamp(g, col, x, y, z, toward):
    cyl(g, (x, y), z - 0.3, z + 6.5, 0.1, 6, "black", r1=0.07)
    d = Vector((toward[0], toward[1], 0)).normalized()
    a = Vector((x, y, z + 6.4))
    b = a + d * 1.2 + Vector((0, 0, 0.15))
    g.beam(tuple(a), tuple(b), 0.08, 0.08, "black")
    obox(g, (b.x, b.y), (d.x, d.y), 0.35, 0.16, b.z - 0.18, b.z + 0.02, "black", skip=())
    obox(g, (b.x, b.y), (d.x, d.y), 0.3, 0.12, b.z - 0.22, b.z - 0.18, "lamp", skip=("top",))
    col.prism([(x - 0.15, y - 0.15), (x + 0.15, y - 0.15), (x + 0.15, y + 0.15), (x - 0.15, y + 0.15)], z - 0.5, z + 3.0)


def tree(g, x, y, z, h, r):
    cyl(g, (x, y), z - 0.2, z + h * 0.45, 0.14, 5, "wood_dark", caps=(False, False))
    a = RNG.uniform(0, math.pi)
    for k in range(2):
        t = a + k * math.pi / 2
        dx, dy = math.cos(t) * r, math.sin(t) * r
        g.card([(x - dx, y - dy, z + h * 0.25), (x + dx, y + dy, z + h * 0.25), (x + dx, y + dy, z + h), (x - dx, y - dy, z + h)],
               "tree", (-dy, dx, 0))


def planter(g, col, lx, ly, ux, uy, length, width=1.2, trees=0, z=None):
    x, y = W(lx, ly)
    z = gzl(lx, ly) if z is None else z
    d = Wd(ux, uy)
    ln = math.hypot(d[0], d[1])
    u = (d[0] / ln, d[1] / ln)
    obox(g, (x, y), u, length / 2, width / 2, z - 0.3, z + 0.6, "concrete", 0.95)
    obox(g, (x, y), u, length / 2 - 0.12, width / 2 - 0.12, z + 0.6, z + 0.75, "plant_dark", 1.0, skip=("bottom",))
    for k in range(int(length / 1.5)):
        t = (k + 0.5) / int(length / 1.5) - 0.5
        px, py = x + u[0] * t * length, y + u[1] * t * length
        g.card([(px - u[0] * 0.8, py - u[1] * 0.8, z + 0.6), (px + u[0] * 0.8, py + u[1] * 0.8, z + 0.6),
                (px + u[0] * 0.8, py + u[1] * 0.8, z + 1.5), (px - u[0] * 0.8, py - u[1] * 0.8, z + 1.5)], "bush", (-u[1], u[0], 0))
    for k in range(trees):
        t = (k + 0.5) / trees - 0.5
        tree(g, x + u[0] * t * length, y + u[1] * t * length, z + 0.6, RNG.uniform(5.5, 7.0), RNG.uniform(1.8, 2.4))
    col.prism([(x + u[0] * a - u[1] * b, y + u[1] * a + u[0] * b) for a, b in
               ((-length / 2, -width / 2), (length / 2, -width / 2), (length / 2, width / 2), (-length / 2, width / 2))], z - 0.5, z + 0.75)


BOOTHS = ((TERR_LX + 3.0, -31.0), (TERR_LX + 1.0, -35.5), (-23.0, -49.6))    # the BİLET kiosks


def booth(g, col, lx, ly, ux, uy, word="BİLET"):
    x, y = W(lx, ly)
    z = gzl(lx, ly)
    d = Wd(ux, uy)
    ln = math.hypot(d[0], d[1])
    u = (d[0] / ln, d[1] / ln)       # the booth's front faces +u
    n = (-u[1], u[0])
    obox(g, (x, y), u, 1.0, 1.3, z - 0.2, z + 2.5, "black", 1.0)
    obox(g, (x, y), u, 1.3, 1.6, z + 2.5, z + 2.75, "white", 1.0, skip=())
    fx, fy = x + u[0] * 1.01, y + u[1] * 1.01
    quad_n(g, [(fx - n[0] * 1.0, fy - n[1] * 1.0, z + 1.0), (fx + n[0] * 1.0, fy + n[1] * 1.0, z + 1.0),
               (fx + n[0] * 1.0, fy + n[1] * 1.0, z + 2.2), (fx - n[0] * 1.0, fy - n[1] * 1.0, z + 2.2)], "metal", (u[0], u[1], 0), 0.9)
    k = 0.8
    lmq(g, [(fx - n[0] * k + u[0] * 0.01, fy - n[1] * k + u[1] * 0.01, z + 1.05), (fx + n[0] * k + u[0] * 0.01, fy + n[1] * k + u[1] * 0.01, z + 1.05),
            (fx + n[0] * k + u[0] * 0.01, fy + n[1] * k + u[1] * 0.01, z + 2.15), (fx - n[0] * k + u[0] * 0.01, fy - n[1] * k + u[1] * 0.01, z + 2.15)],
        lm_uvs(3, (RECT["ticket"][0], RECT["ticket"][1] + 21, RECT["ticket"][2], RECT["ticket"][3] - 21)), (u[0], u[1], 0), 1.0)
    obox(g, (x + u[0] * 1.15, y + u[1] * 1.15), u, 0.15, 1.1, z + 0.95, z + 1.0, "steel", 1.0, skip=())
    for sg in (1, -1):
        c = (x + u[0] * 1.27 * sg, y + u[1] * 1.27 * sg)
        obox(g, c, u, 0.03, 1.45, z + 2.75, z + 3.4, "black", 1.0, skip=("bottom",))
        obox(g, (c[0] + u[0] * 0.02 * sg, c[1] + u[1] * 0.02 * sg), u, 0.03, 1.45, z + 2.75, z + 2.82, "red", 1.0, skip=("bottom",))
        lm_lib.text_faces(g, word, (c[0] + u[0] * 0.045 * sg, c[1] + u[1] * 0.045 * sg, z + 3.11), (n[0] * sg, n[1] * sg, 0), (0, 0, 1),
                          0.42, "white", 0.0, 2.5, FONT_STORE)
    g.shadow((x, y, z), (u[0] * 1.6, u[1] * 1.6, 0), (n[0] * 1.9, n[1] * 1.9, 0), 0.015, 0.8)
    col.prism([(x + u[0] * a - u[1] * b, y + u[1] * a + u[0] * b) for a, b in ((-1.0, -1.3), (1.0, -1.3), (1.0, 1.3), (-1.0, 1.3))], z - 0.5, z + 2.75)


SKIN = ["skin_dark", "wood_light", "cream", "simit"]
HAIR = ["black", "wood_dark", "wire", "wood_mid"]


def loft(g, c, r, f, rings, seg, sw, zr, shade=1.0, cap=True, stripe=False):
    """Body part round a vertical axis: rings (z, half width, half depth, side offset, forward offset), low to high."""
    P = lambda ring, a: (c[0] + r.x * (ring[3] + ring[1] * math.cos(a)) + f.x * (ring[4] + ring[2] * math.sin(a)),
                         c[1] + r.y * (ring[3] + ring[1] * math.cos(a)) + f.y * (ring[4] + ring[2] * math.sin(a)), ring[0])
    for lo, hi in zip(rings, rings[1:]):
        for i in range(seg):
            a0, a1 = 2 * math.pi * (i + 0.5) / seg, 2 * math.pi * (i + 1.5) / seg
            am = (a0 + a1) / 2
            n = (r.x * math.cos(am) + f.x * math.sin(am), r.y * math.cos(am) + f.y * math.sin(am), 0.0)
            pts = [P(lo, a0), P(lo, a1), P(hi, a1), P(hi, a0)]
            if stripe:
                x, y, w, h = RECT["stripes"]
                lmq(g, pts, lm_uvs(1, (x + w * 0.2 * (i % 2), y + 4, w * 0.6, h - 8)), n, shade)
            else:
                g.face(pts, sw, n, zr, shade, True)
    if cap:
        top = rings[-1]
        g.face([P(top, 2 * math.pi * (i + 0.5) / seg) for i in range(seg)], sw, (0, 0, 1), zr, shade, True)


def limb(g, a, b, r0, r1, sw, zr):
    """Three-sided tapered arm segment."""
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    ref = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    u = ax.cross(ref).normalized()
    v = ax.cross(u)
    ang = [2 * math.pi * k / 3 for k in range(3)]
    for k in range(3):
        t0, t1 = ang[k], ang[(k + 1) % 3]
        d0, d1 = u * math.cos(t0) + v * math.sin(t0), u * math.cos(t1) + v * math.sin(t1)
        g.face([tuple(a + d0 * r0), tuple(a + d1 * r0), tuple(b + d1 * r1), tuple(b + d0 * r1)], sw, tuple(d0 + d1), zr, 1.0, True)


def scarf_quad(g, p, right, up, w, h, key, nrm, vertical=False):
    """One readable side of a scarf, centred on p; vertical hangs it with the first letter on top."""
    p, r, u = Vector(p), Vector(right).normalized() * w / 2, Vector(up).normalized() * h / 2
    x, y, wr, hr = RECT[key]
    uvs = lm_uvs(3, (x, y, wr, hr))
    pts = [p - r - u, p + r - u, p + r + u, p - r + u]
    if vertical:
        uvs = [uvs[1], uvs[2], uvs[3], uvs[0]]
    lmq(g, pts, uvs, nrm, 1.0)


def fan(g, x, y, z, face, pose=None, shirt=None):
    """A static low-poly supporter (about 130 tris): black / white / striped shirt, a scarf round the neck or held up."""
    f = Vector((face[0], face[1], 0)).normalized()
    r = Vector((f.y, -f.x, 0))
    rng = RNG
    shirt = shirt or rng.choice(["black", "white", "stripe", "stripe", "white"])
    sw = "white" if shirt == "stripe" else shirt
    legs = rng.choice(["metal", "black", "blue", "khaki"])
    skin = rng.choice(SKIN)
    hair = rng.choice(HAIR + ["black", "white"])
    pose = pose or rng.choice(["neck", "neck", "up", "wave"])
    s = rng.uniform(0.93, 1.05)
    c = (x, y)
    zr = (z - 0.25, z + 1.8 * s)
    Z = lambda h: z + h * s
    P = lambda a, b, h: (x + r.x * a * s + f.x * b * s, y + r.y * a * s + f.y * b * s, Z(h))
    for sg in (-1, 1):
        loft(g, c, r, f, [(Z(0.05), 0.055 * s, 0.06 * s, sg * 0.1 * s, 0.0), (Z(0.88), 0.09 * s, 0.1 * s, sg * 0.085 * s, 0.0)], 4, legs, zr, cap=False)
        o = P(sg * 0.105, 0.05, 0)
        obox(g, o[:2], (f.x, f.y), 0.14 * s, 0.055 * s, z, Z(0.09), "white" if legs != "khaki" else "black", skip=("bottom", "xn"))
    # torso: hem, chest, shoulders
    loft(g, c, r, f, [(Z(0.8), 0.17 * s, 0.12 * s, 0, 0), (Z(1.2), 0.2 * s, 0.13 * s, 0, 0), (Z(1.41), 0.2 * s, 0.11 * s, 0, 0)], 6, sw, zr,
         cap=False, stripe=shirt == "stripe")
    loft(g, c, r, f, [(Z(1.41), 0.2 * s, 0.11 * s, 0, 0), (Z(1.49), 0.07 * s, 0.07 * s, 0, 0)], 6, sw, zr, cap=False)
    # head and hair (or a black / white beanie)
    loft(g, c, r, f, [(Z(1.45), 0.05 * s, 0.05 * s, 0, 0), (Z(1.55), 0.085 * s, 0.095 * s, 0, 0.01), (Z(1.72), 0.09 * s, 0.1 * s, 0, 0.01)], 6, skin,
         (Z(1.2), Z(1.8)), cap=False)
    loft(g, c, r, f, [(Z(1.66), 0.1 * s, 0.108 * s, 0, -0.012), (Z(1.76), 0.09 * s, 0.098 * s, 0, -0.012), (Z(1.81), 0.045 * s, 0.05 * s, 0, -0.012)], 6, hair,
         (Z(1.4), Z(1.85)))
    ups = {"up": (-1, 1), "wave": (1,)}.get(pose, ())
    for sg in (-1, 1):
        sh = P(sg * 0.2, 0.0, 1.38)
        if sg in ups:
            el, ha = P(sg * 0.36, 0.05, 1.52), P(sg * (0.36 if pose == "up" else 0.3), 0.08, 1.86)
        else:
            el, ha = P(sg * 0.27, -0.02, 1.12), P(sg * 0.23, 0.08, 0.88)
        limb(g, sh, el, 0.065 * s, 0.05 * s, sw, zr)
        limb(g, el, ha, 0.048 * s, 0.04 * s, skin, zr)
    key = f"scarf_{rng.randrange(4)}"
    up = Vector((0, 0, 1))
    if pose == "up":
        p = Vector(P(0, 0.08, 1.9))
        scarf_quad(g, p + f * 0.02, -r, up, 1.12 * s, 0.17 * s, key, f)
        scarf_quad(g, p, r, up, 1.12 * s, 0.17 * s, key, -f)
    else:
        dark = rng.random() < 0.5
        loft(g, c, r, f, [(Z(1.4), 0.135 * s, 0.13 * s, 0, 0.005), (Z(1.52), 0.095 * s, 0.1 * s, 0, 0.005)], 6, "black" if dark else "red", zr, cap=False)
        scarf_quad(g, Vector(P(0.08, 0.15, 1.2)), -r, up, 0.09 * s, 0.42 * s, "scarf_0" if dark else "scarf_2", f, vertical=True)
    g.shadow((x, y, z), (r.x * 0.35, r.y * 0.35, 0), (f.x * 0.3, f.y * 0.3, 0), 0.015, 0.7)


def fan_group(g, lx, ly, n, face_l, spread=1.6, zfix=None):
    placed = []
    for k in range(n):
        a = RNG.uniform(0, 2 * math.pi)
        rr = spread * math.sqrt(RNG.random())
        px, py = lx + math.cos(a) * rr, ly + math.sin(a) * rr
        for _ in range(6):                                     # nobody stands inside a neighbour
            for qx, qy in placed:
                dd = math.dist((px, py), (qx, qy))
                if dd < 0.62:
                    px, py = qx + (px - qx) * 0.64 / max(dd, 1e-3), qy + (py - qy) * 0.64 / max(dd, 1e-3)
        placed.append((px, py))
        z = zfix if zfix is not None else gzl(px, py) + 0.06
        fl = Vector((face_l[0], face_l[1])).normalized()
        jit = RNG.uniform(-0.6, 0.6)
        fx, fy = fl.x * math.cos(jit) - fl.y * math.sin(jit), fl.x * math.sin(jit) + fl.y * math.cos(jit)
        fan(g, *W(px, py), z, Wd(fx, fy)[:2])


def stand_frame(lx, ly, face_l, z=None):
    """Frame of a street stand: P(a, b, h) with a to the viewer's right, b towards the customer, h above the ground."""
    d = Vector(Wd(*face_l)).normalized()
    r = Vector((-d.y, d.x, 0.0))
    x, y = W(lx, ly)
    z = gzl(lx, ly) + 0.06 if z is None else z
    return (lambda a, b, h: (x + r.x * a + d.x * b, y + r.y * a + d.y * b, z + h)), d, r, (d.x, d.y), z


def stand_box(g, P, u, a, b, ha, hb, z, h0, h1, sw, shade=1.0, skip=("bottom",)):
    obox(g, P(a, b, 0)[:2], u, hb, ha, z + h0, z + h1, sw, shade, skip=skip)


def scarf_stall(g, col, lx, ly, face_l):
    """Match-day scarf seller: a table with a striped cloth, a rack of scarves, a black and white umbrella."""
    P, d, r, u, z = stand_frame(lx, ly, face_l)
    up = Vector((0, 0, 1))
    stand_box(g, P, u, 0, 0, 1.2, 0.4, z, 0.0, 0.8, "black")
    x, y, w, h = RECT["stripes"]
    for k in range(3):
        a0, a1 = -1.2 + 0.8 * k, -0.4 + 0.8 * k
        lmq(g, [P(a0, 0.415, 0.04), P(a1, 0.415, 0.04), P(a1, 0.415, 0.8), P(a0, 0.415, 0.8)], lm_uvs(1, (x, y + 4, w, h - 8)), d, 1.0)
    stand_box(g, P, u, 0, 0, 1.26, 0.46, z, 0.8, 0.85, "white")
    for k, sw in enumerate(("black", "white", "red", "white", "black", "red", "black", "white")):
        stand_box(g, P, u, -1.0 + 0.285 * k, 0.12 * (-1) ** k, 0.11, 0.15, z, 0.85, 0.93 + 0.04 * (k % 3), sw)
    # rack
    for a in (-1.25, 1.25):
        stand_box(g, P, u, a, -0.75, 0.03, 0.03, z, 0.0, 2.1, "steel")
    stand_box(g, P, u, 0, -0.75, 1.3, 0.025, z, 2.06, 2.11, "steel", skip=())
    for k in range(9):
        p = Vector(P(-1.08 + 0.27 * k, -0.71, 1.42))
        scarf_quad(g, p, r, up, 0.21, 1.24, f"scarf_{(k * 3) % 4}", d, vertical=True)
        scarf_quad(g, p - d * 0.08, -r, up, 0.21, 1.24, f"scarf_{(k * 3) % 4}", -d, vertical=True)
    # umbrella
    stand_box(g, P, u, 1.36, 0.1, 0.03, 0.03, z, 0.0, 2.95, "steel")
    c, n = P(0.35, 0.05, 0.0), 8
    rim = [(c[0] + 1.75 * math.cos(2 * math.pi * k / n), c[1] + 1.75 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    apex = (c[0], c[1], z + 3.05)
    for k in range(n):
        q0, q1 = rim[k], rim[(k + 1) % n]
        sw = "black" if k % 2 == 0 else "white"
        am = 2 * math.pi * (k + 0.5) / n
        out = (math.cos(am), math.sin(am), 0.0)
        g.face([(*q0, z + 2.45), (*q1, z + 2.45), apex], sw, (out[0], out[1], 3.0), None, 1.0)
        g.face([(*q0, z + 2.42), (*q1, z + 2.42), (apex[0], apex[1], apex[2] - 0.05)], sw, (0, 0, -1), None, 0.7)
        g.face([(*q0, z + 2.24), (*q1, z + 2.24), (*q1, z + 2.45), (*q0, z + 2.45)], sw, out, None, 1.0)
        i0, i1 = ((q[0] - out[0] * 0.02, q[1] - out[1] * 0.02) for q in (q0, q1))
        g.face([(*i0, z + 2.24), (*i1, z + 2.24), (*i1, z + 2.45), (*i0, z + 2.45)], sw, (-out[0], -out[1], 0), None, 0.7)
    # the pole of the umbrella runs up to the crown
    g.beam(P(1.36, 0.1, 2.9), (apex[0], apex[1], apex[2] - 0.02), 0.05, 0.05, "steel")
    fan(g, *P(-0.5, -0.45, 0)[:2], z, u, "wave", "black")
    for a, b in ((-0.9, 1.15), (0.5, 1.25)):
        q = P(a, b, 0)
        fan(g, *q[:2], z, (-u[0], -u[1]), "neck")
    g.shadow(P(0, -0.1, 0), r * 1.7, d * 1.3, 0.015, 0.8)
    col.prism([P(a, b, 0)[:2] for a, b in ((-1.35, -0.85), (1.45, -0.85), (1.45, 0.45), (-1.35, 0.45))], z - 0.4, z + 2.2)


def disc_wheel(g, c, axis, r, th, sw="black"):
    v = Vector((0, 0, 1))
    ax = Vector(axis).normalized()
    s = v.cross(ax)
    ring = lambda k, rr: [tuple(Vector(c) + ax * k + s * rr * math.cos(2 * math.pi * i / 10) + v * rr * math.sin(2 * math.pi * i / 10)) for i in range(10)]
    g.prism(ring(-th, r), ring(th, r), sw)
    g.face(ring(th + 0.01, r * 0.55), "steel", tuple(ax), None, 1.0)
    g.face(ring(-th - 0.01, r * 0.55), "steel", tuple(-ax), None, 1.0)


def kofte_cart(g, col, lx, ly, face_l):
    """The köfte-ekmek cart of every match day: red body, grill with a chimney, striped awning, the word on top."""
    P, d, r, u, z = stand_frame(lx, ly, face_l)
    B = lambda *q, **kw: stand_box(g, P, u, q[0], q[1], q[2], q[3], z, *q[4:], **kw)
    B(0, 0, 1.2, 0.5, 0.38, 1.0, "red", skip=())
    B(0, 0, 1.23, 0.53, 0.62, 0.72, "white")
    B(0, 0.02, 1.3, 0.62, 1.0, 1.07, "steel", skip=())
    for a in (-0.8, 0.8):
        for b in (-0.52, 0.52):
            disc_wheel(g, P(a, b, 0.34), d, 0.34, 0.05)
    # grill with patties, bread, tomatoes and peppers behind a low glass
    B(-0.6, -0.05, 0.5, 0.33, 1.07, 1.2, "black")
    for k in range(8):
        B(-0.95 + 0.23 * (k % 4), -0.17 + 0.25 * (k // 4), 0.075, 0.075, 1.2, 1.24, "wood_dark")
    for k in range(3):
        B(0.2 + 0.26 * k, -0.12, 0.1, 0.24, 1.07, 1.2, "bread")
    B(0.98, 0.0, 0.12, 0.12, 1.07, 1.17, "red")
    B(0.98, -0.3, 0.12, 0.12, 1.07, 1.17, "green")
    B(0.0, 0.52, 1.15, 0.012, 1.07, 1.36, "glass")
    g.cyl(*P(-1.24, -0.2, 0)[:2], z + 1.0, z + 3.15, 0.08, 6, "steel")
    g.cyl(*P(-1.24, -0.2, 0)[:2], z + 3.15, z + 3.25, 0.14, 6, "metal", r1=0.03)
    # posts and awning
    for a in (-1.15, 1.15):
        for b in (-0.45, 0.45):
            B(a, b, 0.03, 0.03, 1.0, 2.3, "white")
    n = 8
    for k in range(n):
        a0, a1 = -1.4 + 2.8 * k / n, -1.4 + 2.8 * (k + 1) / n
        sw = "red" if k % 2 == 0 else "awn_white"
        g.face([P(a0, 0.95, 2.22), P(a1, 0.95, 2.22), P(a1, -0.6, 2.5), P(a0, -0.6, 2.5)], sw, (0, 0, 1), None, 1.0)
        for b, nn in ((0.95, 1), (0.93, -1)):
            g.face([P(a0, b, 1.98), P(a1, b, 1.98), P(a1, b, 2.22), P(a0, b, 2.22)], sw, tuple(d * nn), None, 1.0 if nn > 0 else 0.7)
    g.face([P(-1.4, 0.95, 2.19), P(1.4, 0.95, 2.19), P(1.4, -0.6, 2.47), P(-1.4, -0.6, 2.47)], "awn_white", (0, 0, -1), None, 0.7)
    for sg in (-1, 1):
        g.face([P(1.4 * sg, 0.95, 1.98), P(1.4 * sg, -0.6, 2.26), P(1.4 * sg, -0.6, 2.5), P(1.4 * sg, 0.95, 2.22)], "red", tuple(r * sg), None, 0.95)
        g.face([P(1.38 * sg, 0.95, 1.98), P(1.38 * sg, -0.6, 2.26), P(1.38 * sg, -0.6, 2.5), P(1.38 * sg, 0.95, 2.22)], "red", tuple(r * -sg), None, 0.7)
    # the word on both sides of the board
    B(0, 0.3, 1.35, 0.03, 2.36, 2.92, "red", skip=("bottom",))
    for sg in (1, -1):
        lm_lib.text_faces(g, "KÖFTE EKMEK", P(0, 0.3 + 0.04 * sg, 2.66), tuple(r * sg), (0, 0, 1), 0.36, "white", 0.0, 2.45, FONT_STORE)
    fan(g, *P(0.1, -0.95, 0)[:2], z, u, "neck", "white")
    for a, b in ((-0.7, 1.45), (0.25, 1.6), (0.9, 1.35)):
        fan(g, *P(a, b, 0)[:2], z, (-u[0], -u[1]), "neck")
    g.shadow(P(0, 0.1, 0), r * 1.7, d * 1.2, 0.015, 0.8)
    col.prism([P(a, b, 0)[:2] for a, b in ((-1.35, -0.65), (1.35, -0.65), (1.35, 0.65), (-1.35, 0.65))], z - 0.4, z + 2.3)


def barrier(g, a, b, za, zb):
    """Steel crowd barrier between two local points."""
    A, B = Vector(W3(*a, za)), Vector(W3(*b, zb))
    H = lambda t, h: tuple(A.lerp(B, t) + Vector((0, 0, h)))
    for h in (0.22, 1.05):
        g.beam(H(0, h), H(1, h), 0.05, 0.05, "steel")
    for t in (0.0, 1.0):
        g.beam(H(t, 0.0), H(t, 1.07), 0.05, 0.05, "steel")
    dv = (B - A).normalized()
    nv = Vector((dv.y, -dv.x, 0.0))
    for k in range(1, 9):
        p = A.lerp(B, k / 9)
        for sg in (1, -1):
            q = [p - dv * 0.014, p + dv * 0.014]
            g.face([tuple(q[0] + Vector((0, 0, 0.22))), tuple(q[1] + Vector((0, 0, 0.22))), tuple(q[1] + Vector((0, 0, 1.05))), tuple(q[0] + Vector((0, 0, 1.05)))],
                   "steel", tuple(nv * sg), None, 0.95)


def bench(g, lx, ly, face_l):
    P, d, r, u, z = stand_frame(lx, ly, face_l)
    for a in (-0.7, 0.7):
        stand_box(g, P, u, a, 0, 0.08, 0.2, z, 0.0, 0.4, "concrete")
    stand_box(g, P, u, 0, 0, 0.95, 0.23, z, 0.4, 0.47, "wood_mid", skip=())


def guide_board(g, sign, rows):
    """Fills the bare steel back of a landmark sign of the game (city.json signs): crest + gate directions."""
    n = Vector((math.sin(sign["heading"]), -math.cos(sign["heading"]), 0.0))   # the sign's own face, Blender xy
    m = -n                                                                      # the board looks the other way
    r = Vector((-m.y, m.x, 0.0))
    c = Vector((sign["x"], -sign["z"], 0.0)) + m * 0.2
    mid = c - m * 0.07
    h = 0.6 * len(sign["lines"])
    z0 = sign["y"] + 2.2 - 0.05
    z1 = z0 + h + 0.1
    obox(g, (mid.x, mid.y), (m.x, m.y), 0.1, 1.06, z0, z1, "black", 1.0, skip=())     # from the sign's back over its post
    F = lambda a, z, o: tuple(c + r * a + m * (0.03 + o) + Vector((0, 0, z)))
    for a0, a1, b0, b1 in ((-1.03, 1.03, z0 + 0.03, z0 + 0.06), (-1.03, 1.03, z1 - 0.06, z1 - 0.03),
                           (-1.03, -1.0, z0 + 0.06, z1 - 0.06), (1.0, 1.03, z0 + 0.06, z1 - 0.06)):
        g.face([F(a0, b0, 0.02), F(a1, b0, 0.02), F(a1, b1, 0.02), F(a0, b1, 0.02)], "white", tuple(m), None, 1.0)
    crest(g, F(-0.62, (z0 + z1) / 2, 0.045), r, (0, 0, 1), 0.86, tuple(m))
    for k, (arrow, text) in enumerate(rows):
        zc = z1 - 0.05 - h * (k + 0.5) / len(rows)
        lm_lib.text_faces(g, text, F(0.5, zc, 0.045), tuple(r), (0, 0, 1), 0.27, "white", 0.0, 0.92, FONT_STORE)
        s = 0.15
        q = [(0, s), (0.9 * s, 0), (0.35 * s, 0), (0.35 * s, -s), (-0.35 * s, -s), (-0.35 * s, 0), (-0.9 * s, 0)]
        if arrow == "left":
            q = [(-b, a) for a, b in q]
        for part in ((q[0], q[1], q[6]), (q[2], q[3], q[4], q[5])):
            g.face([F(-0.12 + a, zc + b, 0.065) for a, b in part], "white", tuple(m), None, 1.0)


def landmark_signs():
    """The game's own landmark signs round the block: {local (lx, ly): sign}."""
    data = json.load(open(lm_lib.CITY_JSON, encoding="utf-8"))
    return {loc(q["x"], -q["z"]): q for q in data["signs"] if q["kind"] == "landmark"}


def turnstiles(g, i):
    """Two waist-high turnstiles in the recess of gate bay i (between piers i and i+1)."""
    f, f1 = PF[i], PF[(i + 1) % NP]
    fm = (f + (f1 - f) % 1.0 / 2) % 1.0
    t = FT(fm)
    zf = max(ZPOD, gz(*FW(fm, -1.1, 0)[:2]))
    for a in (-0.45, 0.45):
        c = FW(fm, -1.1, 0, a)
        obox(g, c[:2], t[:2], 0.12, 0.45, zf - 0.1, zf + 1.0, "steel", skip=("bottom",))
        tip = Vector(FW(fm, -1.1, zf + 0.9, a + 0.12))
        for k in range(3):
            ang = 2 * math.pi * k / 3
            off = Vector(FT(fm)) * math.cos(ang) * 0.42 + Vector(FN(fm)) * math.sin(ang) * 0.42
            g.beam(tuple(tip), tuple(tip + off * 1.0 + Vector((0, 0, -0.1))), 0.04, 0.04, "metal_light")


def gate_sign(g, i, text):
    f, f1 = PF[i], PF[(i + 1) % NP]
    fm = (f + (f1 - f) % 1.0 / 2) % 1.0
    c = Vector(FW(fm, 0.06, max(ZPOD, gz(*FW(fm, 0.5, 0)[:2])) + 4.6))
    t = Vector(FT(fm))
    n = FN(fm)
    obox(g, (c.x, c.y), (t.x, t.y), 1.6, 0.07, c.z - 0.5, c.z + 0.5, "black", skip=())
    obox(g, (c.x, c.y), (t.x, t.y), 1.6, 0.085, c.z - 0.6, c.z - 0.5, "red", skip=())
    lm_lib.text_faces(g, text, tuple(c + Vector(n) * 0.08), tuple(t), (0, 0, 1), 0.62, "white", 0.0, 2.9, FONT_STORE)


def banner(g, i, side):
    """Vertical striped banner with the crest hanging on the front of pier i."""
    f = PF[i]
    t = Vector(FT(f))
    n = Vector(FN(f))
    c = Vector(FW(f, 0.05, 0))
    z0, z1 = ZPOD + 4.2, Z_ENT0 - 0.4
    X, Y, Wr, Hr = RECT["stripes"]
    pts = [tuple(c + t * 0.85 + Vector((0, 0, z0))), tuple(c - t * 0.85 + Vector((0, 0, z0))),
           tuple(c - t * 0.85 + Vector((0, 0, z1))), tuple(c + t * 0.85 + Vector((0, 0, z1)))]
    lmq(g, pts, lm_uvs(1, RECT["stripes"]), tuple(n), 1.0)
    crest(g, c + n * 0.03 + Vector((0, 0, z1 - 1.0)), t, (0, 0, 1), 1.45, tuple(n))


def sign_word(g, key, f_left, off, z_base, cap):
    """One word cut from the official logo (slot 3), its baseline at z_base, cap height cap, bent along the facade from
    f_left towards increasing frac (the viewer's right). Returns its width in metres."""
    ox, ctop, base, bot, right = RECT["_meta"][key]
    x, y, w, h = RECT[key]
    k = cap / (base - ctop)
    width = (right - ox) * k
    z_of = lambda py: z_base + (base - py) * k
    n = max(1, int(math.ceil(width / 0.9)))
    for j in range(n):
        u0, u1 = j / n, (j + 1) / n
        fa, fb = f_left + u0 * width / F.L, f_left + u1 * width / F.L
        px0, px1 = ox + (right - ox) * u0, ox + (right - ox) * u1
        pts = [FW(fa, off, z_of(y + h)), FW(fb, off, z_of(y + h)), FW(fb, off, z_of(y)), FW(fa, off, z_of(y))]
        uvs = [lm_lib.lm_uv(3, px0, y + h), lm_lib.lm_uv(3, px1, y + h), lm_lib.lm_uv(3, px1, y), lm_lib.lm_uv(3, px0, y)]
        lmq(g, pts, uvs, FN((fa + fb) / 2), 1.0)
    return width


def word_width(key, cap):
    ox, ctop, base, bot, right = RECT["_meta"][key]
    return (right - ox) * cap / (base - ctop)


def build_sponsor(g, frac):
    """Tüpraş Stadyumu on the entablature band (ref 01: the sign sits on the stone band): the red drop, then the real
    "Tüpraş" and "Stadyumu" letterforms on one line, cap height ~60 % of the band."""
    band0, band1 = Z_ENT0, Z_ENT1 - 0.45
    cap = 1.35
    zb = band0 + ((band1 - band0) - 1.19 * cap) / 2 + 0.19 * cap
    drop, gap1, gap2 = 1.55, 0.45, 0.55
    total = drop + gap1 + word_width("tupras", cap) + gap2 + word_width("stadyumu", cap)
    f = frac - total / 2 / F.L
    c = Vector(FW(f + drop / 2 / F.L, 0.16, zb + 0.5 * cap))
    t, n = Vector(FT(f + drop / 2 / F.L)), FN(f + drop / 2 / F.L)
    lmq(g, [tuple(c - t * drop / 2 - Vector((0, 0, drop / 2))), tuple(c + t * drop / 2 - Vector((0, 0, drop / 2))),
            tuple(c + t * drop / 2 + Vector((0, 0, drop / 2))), tuple(c - t * drop / 2 + Vector((0, 0, drop / 2)))],
        lm_uvs(1, RECT["drop"]), n, 1.0)
    f += (drop + gap1) / F.L
    f += (sign_word(g, "tupras", f, 0.16, zb, cap) + gap2) / F.L
    sign_word(g, "stadyumu", f, 0.16, zb, cap)


def hanging_flag(g, frac, along):
    """Big Turkish flag hanging from the roof gutter in front of the gallery (ref 12)."""
    t = Vector(FT(frac))
    n = Vector(FN(frac))
    c = Vector(FW(frac, 1.75, 0, along))
    top, bot = Z_GUT - 0.1, Z_GUT - 8.6
    w = 5.6
    x, y, wr, hr = RECT["tr_flag"]
    # rotated: the flag's hoist at the top, crescent near the gutter
    pts = [tuple(c - t * w / 2 + Vector((0, 0, bot))), tuple(c + t * w / 2 + Vector((0, 0, bot))),
           tuple(c + t * w / 2 + Vector((0, 0, top))), tuple(c - t * w / 2 + Vector((0, 0, top)))]
    uvs = [lm_lib.lm_uv(1, x + wr, y + hr), lm_lib.lm_uv(1, x + wr, y), lm_lib.lm_uv(1, x, y), lm_lib.lm_uv(1, x, y + hr)]
    lmq(g, pts, uvs, tuple(n), 1.0, two_sided=True)


FONT_TUPRAS = "C:/Windows/Fonts/FRAHV.TTF"     # Franklin Gothic Heavy ~ the Tüpraş wordmark
FONT_LETTERS = "C:/Windows/Fonts/segoeuib.ttf"  # the rounded sans of the "Beşiktaş JK" letters
FONT_STORE = "C:/Windows/Fonts/arialbd.ttf"
RECT = json.load(open(os.path.join(HERE, "atlas", "rects.json"), encoding="utf-8"))
SEAT_BJK = (NP * 6 // 32, NP * 10 // 32)      # north-east side (frac 0.25 +- 1/16)
SEAT_TUP = (NP * 6 // 32, NP * 10 // 32)


def build_collision(col):
    """The building ring: 64 convex pieces from the outer face (pier fronts or podium edge) 6 m inwards."""
    nseg = 64
    for k in range(nseg):
        f0, f1 = k / nseg, (k + 1) / nseg
        fm = (f0 + f1) / 2
        xm, ym = F.pt(fm)
        exposed = False
        for fr in (f0, fm, f1):
            if gz(*FW(fr, LEDGE, 0)[:2]) < ZPOD - 0.1:
                exposed = True
        if in_terrace(xm, ym) or (in_terrace(*F.pt(f0)) and in_terrace(*F.pt(f1))):
            exposed = False
        o = LEDGE + 0.17 if exposed else 0.12
        o += 0.25  # chord sagitta allowance
        e = 0.004 / F.L
        a, b = f0 + e, f1 - e
        zlo = min(gz(*FW(fr, o, 0)[:2]) for fr in (a, fm, b)) - 1.0
        ring = [W(*F.pt(a, o)), W(*F.pt(b, o)), W(*F.pt(b, -6.0)), W(*F.pt(a, -6.0))]
        col.prism(ring, zlo, ZPOD + 13.0)


def build_far(far):
    """Silhouette for the always-loaded far layer, everywhere 5+ cm inside the near mesh."""
    nseg = 28
    zlo = min(gzl(*F.pt(k / nseg)) for k in range(nseg)) - 1.0
    for k in range(nseg):
        f0, f1 = k / nseg, (k + 1) / nseg
        fm = (f0 + f1) / 2
        nm = FN(fm)
        quad_n(far, [FW(f0, -4.0, zlo), FW(f1, -4.0, zlo), FW(f1, -4.0, Z_ENT1 - 0.1), FW(f0, -4.0, Z_ENT1 - 0.1)], "stone_light", nm, 0.95)
        # roof: outer face inside the gutter/lip, sloped top under the valleys, inner face, underside
        o_out = 1.3
        fin = 0.96

        def ro(fr, f, z):
            ox, oy = F.pt(fr, 0.3)
            ix, iy = RI.pt(fr)
            return W3(ox + (ix - ox) * f, oy + (iy - oy) * f, z)
        A0, A1 = FW(f0, o_out, ZPOD + 18.1), FW(f1, o_out, ZPOD + 18.1)
        B0, B1 = FW(f0, o_out, ZPOD + 19.0), FW(f1, o_out, ZPOD + 19.0)
        C0, C1 = FW(f0, 0.3, ZPOD + 20.4), FW(f1, 0.3, ZPOD + 20.4)
        D0, D1 = ro(f0, fin, ZPOD + 20.4 + (18.6 - 20.4) * fin), ro(f1, fin, ZPOD + 20.4 + (18.6 - 20.4) * fin)
        E0, E1 = ro(f0, fin, ZPOD + 18.3), ro(f1, fin, ZPOD + 18.3)
        A0, A1 = FW(f0, o_out, ZPOD + 18.25), FW(f1, o_out, ZPOD + 18.25)
        quad_n(far, [A0, A1, B1, B0], "white", nm, 1.0, glob=True)
        quad_n(far, [B0, B1, C1, C0], "white", (nm[0], nm[1], 1.0), 1.0, glob=True)
        quad_n(far, [C0, C1, D1, D0], "white", (0, 0, 1), 1.0, glob=True)
        quad_n(far, [E0, E1, D1, D0], "white", (-nm[0], -nm[1], 0), 0.9, glob=True)
        quad_n(far, [A0, A1, E1, E0], "trim", (0, 0, -1), 0.9, glob=True)
    # the green of the pitch, under the bowl floor
    ring = [W3(27.0 * math.cos(2 * math.pi * k / 12), 17.0 * math.sin(2 * math.pi * k / 12), ZP - 0.1) for k in range(12)]
    quad_n(far, ring, "plant", (0, 0, 1), 1.0)


def plan_bays():
    """Which bays are gates / the store; returns gate list for dressing."""
    gates = []
    for name, (lx, ly) in (("KAPI 1", (14.0, 43.0)), ("KAPI 2", (-12.0, 43.0)), ("KAPI 3", (6.0, -43.0)),
                           ("KAPI 4", (-30.0, -38.0)), ("KAPI 5", (-56.0, 0.0))):
        i = pier_near(lx, ly)
        BAY_KIND[i] = "gate"
        gates.append((name, i))
    return gates


# ---------------------------------------------------------------- fence, ashlar, letters, perimeter, paving, parking
def fence(g, a, b, z0, z1, tint=None, dz_b=0.0):
    """Black bar fence (slot 3, alpha cut, two-sided) between world points a, b; bottom z0 at a, z0 + dz_b at b."""
    a, b = Vector((a[0], a[1], 0.0)), Vector((b[0], b[1], 0.0))
    d = b - a
    if d.length < 0.05:
        return
    n = Vector((d.y, -d.x, 0.0)).normalized()
    k = max(1, int(math.ceil(d.length / 3.9)))
    uvs = lm_uvs(3, RECT["fence"])
    for j in range(k):
        p, q = a + d * (j / k), a + d * ((j + 1) / k)
        zp, zq = z0 + dz_b * j / k, z0 + dz_b * (j + 1) / k
        lmq(g, [(p.x, p.y, zp), (q.x, q.y, zq), (q.x, q.y, zq + z1 - z0), (p.x, p.y, zp + z1 - z0)], uvs, tuple(n), 1.0, True, tint)


def inset(rect, k=1):
    x, y, w, h = rect
    return x + k, y + k, w - 2 * k, h - 2 * k


def ashlar_wall(g, a, b, z0, z1, nrm_l, shade=1.0, cell=2.4):
    """Rough limestone blocks (slot 3 tile, 2.4 m) on a vertical wall between local points a, b."""
    x, y, w, h = inset(RECT["ashlar"])
    L = math.dist(a, b)
    nu, nv = int(math.ceil(L / cell - 1e-6)), int(math.ceil((z1 - z0) / cell - 1e-6))
    for i in range(nu):
        u0, u1 = i * cell, min(L, (i + 1) * cell)
        pa = (a[0] + (b[0] - a[0]) * u0 / L, a[1] + (b[1] - a[1]) * u0 / L)
        pb = (a[0] + (b[0] - a[0]) * u1 / L, a[1] + (b[1] - a[1]) * u1 / L)
        for j in range(nv):
            v0, v1 = z0 + j * cell, min(z1, z0 + (j + 1) * cell)
            fu, fv = (u1 - u0) / cell, (v1 - v0) / cell
            uvs = [lm_lib.lm_uv(3, x, y + h), lm_lib.lm_uv(3, x + w * fu, y + h), lm_lib.lm_uv(3, x + w * fu, y + h * (1 - fv)),
                   lm_lib.lm_uv(3, x, y + h * (1 - fv))]
            lmq(g, [W3(*pa, v0), W3(*pb, v0), W3(*pb, v1), W3(*pa, v1)], uvs, Wd(*nrm_l), shade)


def ashlar_poly(g, frame, poly, ztop, nrm, shade=1.0, cell=2.4):
    """The same blocks on any convex outline in (u, z); frame(u, z) gives the world point. Courses hang from ztop."""
    x, y, w, h = inset(RECT["ashlar"])
    us, zs = [q[0] for q in poly], [q[1] for q in poly]
    for i in range(int(math.floor(min(us) / cell + 1e-6)), int(math.ceil(max(us) / cell - 1e-6))):
        for j in range(int(math.floor((ztop - max(zs)) / cell + 1e-6)), int(math.ceil((ztop - min(zs)) / cell - 1e-6))):
            u0, z1 = i * cell, ztop - j * cell
            part = poly
            for a, n in (((u0, 0), (1, 0)), ((u0 + cell, 0), (-1, 0)), ((0, z1), (0, -1)), ((0, z1 - cell), (0, 1))):
                part = clip_half(part, a, n) if part else part
            part = [q for k, q in enumerate(part) if math.dist(q, part[k - 1]) > 1e-4]
            if len(part) < 3 or abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(part, part[1:] + part[:1]))) < 0.01:
                continue
            lmq(g, [frame(*q) for q in part], [lm_lib.lm_uv(3, x + w * (q[0] - u0) / cell, y + h * (z1 - q[1]) / cell) for q in part], nrm, shade)


def coping(g, a, b, nrm_l, ztop, end_a=False, end_b=False, inner=0.45, over=0.1, h=0.18):
    """Light stone coping on a wall between local points a, b: top, front lip, underside, optional end faces."""
    P = lambda q, o, z: W3(q[0] + nrm_l[0] * o, q[1] + nrm_l[1] * o, z)
    quad_n(g, [P(a, over, ztop), P(b, over, ztop), P(b, -inner, ztop), P(a, -inner, ztop)], "stone_light", (0, 0, 1), 1.0)
    quad_n(g, [P(a, over, ztop - h), P(b, over, ztop - h), P(b, over, ztop), P(a, over, ztop)], "stone_light", Wd(*nrm_l), 1.0)
    quad_n(g, [P(a, over, ztop - h), P(b, over, ztop - h), P(b, 0, ztop - h), P(a, 0, ztop - h)], "stone", (0, 0, -1), 0.7)
    for on, q, o in ((end_a, a, b), (end_b, b, a)):
        if on:
            d = ((q[0] - o[0]), (q[1] - o[1]))
            quad_n(g, [P(q, over, ztop - h), P(q, -inner, ztop - h), P(q, -inner, ztop), P(q, over, ztop)], "stone_light", Wd(*d), 0.95)


def text_flat(g, text, o, right, up, height, depth, size_w, font, colours, back=False, rim=None):
    """Channel letters like lm_lib.text_faces, but one flat palette colour per character (colours[i]) and optional
    back faces for free-standing letters. o = bottom centre of the lettering. rim = (width in font units, the scale a
    former call returned): the same letters grown by the width, faces only (a dark edge round the letters)."""
    import bmesh
    sws = sorted(set(colours))
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = text
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.align_x = "CENTER"
    cu.size = 1.0
    cu.resolution_u = 2 if rim else 3
    cu.offset = rim[0] if rim else 0.0
    mats = [bpy.data.materials.new(f"txt_{k}") for k in range(len(sws))]
    for m in mats:
        cu.materials.append(m)
    for i in range(len(text)):
        cu.body_format[i].material_index = sws.index(colours[i])
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
    k = min(height / (max(ys) - min(ys)), size_w / (max(xs) - min(xs)))
    xm, y0 = (max(xs) + min(xs)) / 2, min(ys)
    if rim:
        k, xm, y0 = rim[1]
    o, r, u = Vector(o), Vector(right).normalized(), Vector(up).normalized()
    n = r.cross(u)
    P = lambda co, d: tuple(o + r * ((co.x - xm) * k) + u * ((co.y - y0) * k) + n * d)
    flat = {sw: kit_lib.pal_uv(sw, (0.0, 0.0, 0.0), (-1.0, 1.0)) for sw in sws}

    def push(pts, sw, nrm, shade):
        if kit_lib.dot(kit_lib.newell(pts), tuple(nrm)) < 0:
            pts = pts[::-1]
        g._push(pts, [flat[sw]] * len(pts), [g._col(q, shade) for q in pts], 0, False)

    for p in me.polygons:
        sw = sws[p.material_index]
        push([P(me.vertices[i].co, depth) for i in p.vertices], sw, n, 1.0)
        if back:
            push([P(me.vertices[i].co, 0.0) for i in p.vertices], sw, -n, 0.85)
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:
        if len(e.link_faces) == 1 and not rim:
            f = e.link_faces[0]
            a, b = e.verts
            loop = next(l for l in f.loops if l.edge == e)
            if loop.vert != a:
                a, b = b, a
            sw = sws[f.material_index]
            pts = [P(a.co, 0.0), P(b.co, 0.0), P(b.co, depth), P(a.co, depth)]
            g._push(pts, [flat[sw]] * 4, [g._col(q, 0.5) for q in pts], 0, False)
    bm.free()
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    for m in mats:
        bpy.data.materials.remove(m)
    return k, xm, y0


# loose kit pieces that stand between a driver and the letters, the crest, the lettering or a gate (local polygon, kinds)
DRESS_CLEAR = [
    ([(72.6, -14.0), (78.2, -14.0), (78.2, 16.6), (72.6, 16.6)], ["K_tree", "K_pot_", "K_lamp_street", "K_aframe_", "K_scooter_"]),
    ([(72.0, 25.6), (74.4, 25.6), (74.4, 29.6), (72.0, 29.6)], ["K_lamp_street", "K_trash"]),          # ticket hall
    ([(70.4, 38.6), (72.6, 38.6), (72.6, 42.0), (70.4, 42.0)], ["K_tree", "K_pot_"]),                 # tower crest, southbound
    ([(12.0, 56.4), (14.0, 56.4), (14.0, 58.4), (12.0, 58.4)], ["K_lamp_street"]),                    # KAPI 1
    ([(-14.0, 58.1), (-12.0, 58.1), (-12.0, 60.1), (-14.0, 60.1)], ["K_lamp_street"]),                # KAPI 2
    ([(10.4, -61.4), (15.0, -61.4), (15.0, -59.0), (10.4, -59.0)], ["K_tree", "K_pot_", "K_bucket_", "K_aframe_"]),  # KAPI 3
    ([(-28.6, -49.7), (-24.6, -49.7), (-24.6, -45.7), (-28.6, -45.7)], ["K_tree", "K_pot_"]),         # in the booth's roof
    ([(31.0, -53.2), (34.4, -53.2), (34.4, -50.8), (31.0, -50.8)], ["K_tree", "K_pot_"]),             # long-side lettering
]


def bjk_letters(g, col, c_l, ang):
    """The free-standing Beşiktaş JK letters (ref 03): white with "aş" and "K" in red, on a black plinth."""
    a = math.radians(ang)
    r_l, n_l = (-math.sin(a), math.cos(a)), (math.cos(a), math.sin(a))
    ln, height, depth = 13.8, 2.35, 0.42
    gl = min(gzl(c_l[0] + r_l[0] * t, c_l[1] + r_l[1] * t) for t in (-ln / 2, 0.0, ln / 2))
    zt = gl + 0.45
    obox(g, W(*c_l), Wd(*r_l)[:2], ln / 2 + 0.5, 0.6, gl - 0.3, zt, "black", skip=("bottom",))
    colours = ["red" if i in (6, 7, 10) else "white" for i in range(len("Beşiktaş JK"))]
    o = Vector(W3(c_l[0], c_l[1], zt)) - Vector(Wd(*n_l)) * 0.2
    fit = text_flat(g, "Beşiktaş JK", o, Wd(*r_l), (0, 0, 1), height, depth, ln, FONT_LETTERS, colours, back=True)
    # a thin black rim half way in the letters' depth: the white J and the red words keep their shape on any background
    text_flat(g, "Beşiktaş JK", o + Vector(Wd(*n_l)) * (depth / 2 - 0.015), Wd(*r_l), (0, 0, 1), height, 0.03, ln, FONT_LETTERS,
              ["black"] * len(colours), back=True, rim=(0.03, fit))
    ring = [W(c_l[0] + r_l[0] * s1 * (ln / 2 + 0.5) + n_l[0] * s2 * 0.6, c_l[1] + r_l[1] * s1 * (ln / 2 + 0.5) + n_l[1] * s2 * 0.6)
            for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    col.prism(ring, gl - 0.5, zt + height)


# the block's edge = the base map's COL_block_cores outline (an invisible barrier for cars), clockwise, local frame
BLOCK_L = [(-95.6, -6.3), (-90.0, 25.0), (-75.9, 60.1), (67.7, 50.8), (76.5, -32.4), (-18.1, -69.5)]
# old courtyard wall faces the game files drop (patch face_clear), slightly larger than the block
# (the notches leave the front-garden beds of the houses in the west corner their kerbs: without them the flowers float)
BLOCK_WALL = [(-80.0, 63.5), (68.5, 54.0), (77.5, -32.0),
              (-5.9, -65.36), (-5.9, -64.3), (-7.1, -64.3), (-7.1, -65.84),
              (-13.4, -68.36), (-13.4, -67.4), (-15.4, -67.4), (-15.4, -69.16),
              (-17.6, -70.04), (-17.6, -66.3), (-21.8, -66.3), (-21.8, -69.54),
              (-100.0, -6.0), (-96.5, 6.1), (-91.3, 6.1), (-91.3, 16.1), (-93.6, 16.1)]
# edge, treatment, openings (local point, half width), part of the edge used (t0, t1)
PERIM = [
    (0, "hedge", [], (0.717, 1.0)),                # from the end of the red house's flower bed
    (1, "hedge", [], (0.0, 1.0)),
    (2, "fence", [((-12.0, 55.0), 4.5), ((14.0, 54.0), 4.5), ((57.0, 52.0), 4.0)], (0.0, 1.0)),
    (3, "hedge", [((72.2, 9.5), 16.5)], (0.0, 1.0)),
    (4, "fence", [((6.0, -60.0), 4.5), ((68.0, -36.0), 4.0)], (0.0, 0.862)),   # up to the lokanta's wall
]
# context houses and garage sheds in the block's west corner (convex, counter-clockwise): paving and dressing end at
# their back walls
HOUSES = [
    [(-86.3, -15.8), (-24.0, -66.2), (-17.9, -58.0), (-79.8, -7.9)],                                   # sheds, containers
    [(-24.0, -68.5), (-12.0, -71.0), (-4.0, -66.3), (-9.9, -56.0), (-21.0, -57.5)],                    # corner: büfe, lokanta
    [(-97.7, -8.3), (-92.0, -11.2), (-83.6, -12.4), (-82.0, -9.9), (-84.7, 4.8), (-95.2, 6.9)],        # red house
    [(-93.9, 6.2), (-91.3, 6.2), (-91.3, 16.1), (-93.9, 16.1)],                                        # its flower bed
]
# back-yard huts of the old block: one stands in the facade beside KAPI 4, one on the forecourt, one before KAPI 5
HUTS = [
    [(-36.2, -42.0), (-31.0, -46.4), (-27.0, -40.5), (-31.0, -37.0)],
    [(-19.0, -51.7), (-14.2, -49.4), (-10.6, -55.4), (-16.8, -58.4)],
    [(-77.2, -8.2), (-72.2, -12.6), (-68.2, -6.6), (-72.1, -3.2)],
]


def free_of_houses(pt, r):
    """Is a circle round the local point clear of the context houses?"""
    for hull in HOUSES:
        d = max(((pt[0] - a[0]) * (b[1] - a[1]) - (pt[1] - a[1]) * (b[0] - a[0])) / math.dist(a, b)
                for a, b in zip(hull, hull[1:] + hull[:1]))
        if d < r:
            return False
    return True


def in_poly(pt, poly):
    x, y = pt
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def build_perimeter(g):
    """Low stone wall with the black bar fence (Kadırgalar, Gazhane: refs 01, 08) or a hedge planter (Dolmabahçe side,
    ref 02) on the block edge where the game's block collision stands; bollards where people walk in."""
    for ei, kind, opens, (t0, t1) in PERIM:
        a, b = Vector(BLOCK_L[ei]), Vector(BLOCK_L[(ei + 1) % len(BLOCK_L)])
        d = b - a
        L = d.length
        dh = d / L
        n_in = Vector((dh.y, -dh.x))          # clockwise outline: the inside is on the right
        cuts = sorted((max(0.0, (Vector(p) - a).dot(dh) - hw), min(L, (Vector(p) - a).dot(dh) + hw)) for p, hw in opens)
        runs, s0 = [], t0 * L
        for c0, c1 in cuts:
            if c0 > s0:
                runs.append((s0, min(c0, t1 * L)))
            s0 = max(s0, c1)
        if s0 < t1 * L:
            runs.append((s0, t1 * L))
        P = lambda sx, o: a + dh * sx + n_in * o
        zg = lambda sx: gzl(*P(sx, 0.4))
        wide = 0.45 if kind == "fence" else 0.95
        hgt = 0.55 if kind == "fence" else 0.6
        for r0, r1 in runs:
            if r1 - r0 < 0.3:
                continue
            m = max(1, int(math.ceil((r1 - r0) / 3.9)))
            for j in range(m):
                sa, sb = r0 + (r1 - r0) * j / m, r0 + (r1 - r0) * (j + 1) / m
                za, zb = zg(sa), zg(sb)
                A0, B0, A1, B1 = P(sa, 0.03), P(sb, 0.03), P(sa, wide), P(sb, wide)
                out = Wd(-n_in.x, -n_in.y)
                quad_n(g, [W3(*A0, za - 0.3), W3(*B0, zb - 0.3), W3(*B0, zb + hgt), W3(*A0, za + hgt)], "stone", out, 0.95)
                quad_n(g, [W3(*A1, za - 0.3), W3(*B1, zb - 0.3), W3(*B1, zb + hgt), W3(*A1, za + hgt)], "stone", Wd(n_in.x, n_in.y), 0.85)
                C0, D0, C1, D1 = P(sa, -0.04), P(sb, -0.04), P(sa, wide + 0.04), P(sb, wide + 0.04)
                quad_n(g, [W3(*C0, za + hgt), W3(*D0, zb + hgt), W3(*D1, zb + hgt), W3(*C1, za + hgt)], "stone_light", (0, 0, 1), 1.0)
                if kind == "fence":
                    F0, F1 = P(sa, wide / 2), P(sb, wide / 2)
                    fence(g, W(*F0), W(*F1), za + hgt, za + hgt + 1.5, dz_b=zb - za)
                    if (j + int(r0)) % 3 == 1:
                        cm = P((sa + sb) / 2, wide / 2 - 0.03)
                        crest(g, W3(*cm, (za + zb) / 2 + hgt + 0.8), (-out[1], out[0], 0), (0, 0, 1), 0.55, out)
                else:
                    H0, H1, H2, H3 = P(sa, 0.12), P(sb, 0.12), P(sa, wide - 0.12), P(sb, wide - 0.12)
                    zh = 0.45
                    quad_n(g, [W3(*H0, za + hgt), W3(*H1, zb + hgt), W3(*H1, zb + hgt + zh), W3(*H0, za + hgt + zh)], "plant_dark", out, 0.9)
                    quad_n(g, [W3(*H2, za + hgt), W3(*H3, zb + hgt), W3(*H3, zb + hgt + zh), W3(*H2, za + hgt + zh)], "plant_dark", Wd(n_in.x, n_in.y), 0.85)
                    quad_n(g, [W3(*H0, za + hgt + zh), W3(*H1, zb + hgt + zh), W3(*H3, zb + hgt + zh), W3(*H2, za + hgt + zh)], "plant", (0, 0, 1), 0.95)
        # bollards across the openings
        for c0, c1 in cuts:
            c0, c1 = max(c0, t0 * L), min(c1, t1 * L)
            if c1 - c0 < 1.0:
                continue
            nb = int((c1 - c0) / 1.7)
            for j in range(nb + 1):
                sx = c0 + 0.4 + (c1 - c0 - 0.8) * j / max(1, nb)
                p = P(sx, 0.3)
                if any(math.dist(p, q) < 2.3 for q in BOOTHS):
                    continue
                z = gzl(*p)
                obox(g, W(*p), Wd(*dh)[:2], 0.1, 0.1, z, z + 0.8, "black", 1.0)
                obox(g, W(*p), Wd(*dh)[:2], 0.12, 0.12, z + 0.62, z + 0.7, "white", 1.0)


def clip_half(poly, a, nrm, keep_pos=True):
    """Sutherland-Hodgman against the line through a with normal nrm (keeps nrm.(p - a) >= 0)."""
    out = []
    dist = lambda p: (p[0] - a[0]) * nrm[0] + (p[1] - a[1]) * nrm[1]
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        dp, dq = dist(p), dist(q)
        if dp >= 0:
            out.append(p)
        if (dp >= 0) != (dq >= 0):
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def minus_convex(poly, hull):
    """Cell minus a convex CCW obstacle, cut along the obstacle edge that best separates the cell (small cells only)."""
    edges = [(hull[i], hull[(i + 1) % len(hull)]) for i in range(len(hull))]
    norms = [(b[1] - a[1], -(b[0] - a[0])) for a, b in edges]
    norms = [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in norms]
    sd = lambda p: max((p[0] - a[0]) * nx + (p[1] - a[1]) * ny for (a, _), (nx, ny) in zip(edges, norms))
    ds = [sd(p) for p in poly]
    if min(ds) >= 0:
        return poly
    if max(ds) <= 0:
        return []
    c = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
    k = max(range(len(edges)), key=lambda i: (c[0] - edges[i][0][0]) * norms[i][0] + (c[1] - edges[i][0][1]) * norms[i][1])
    return clip_half(poly, edges[k][0], norms[k])


def build_paving(g):
    """Granite paving (slot 3 tile, 3 m) over the stadium's own plaza: block edge to the podium / terrace / tower."""
    T = 3.0
    x, y, w, h = inset(RECT["paving"])
    hull_body = []
    for k in range(160):
        f = k / 160
        off = LEDGE + 0.04 if gz(*FW(f, LEDGE, 0)[:2]) < ZPOD + 0.05 else 0.12
        hull_body.append(F.pt(f, off))
    lt = TERR_LX
    hull_terr = [(40.0, -TERR_LY), (lt + 0.02, -TERR_LY), (lt + 0.02, TERR_LY), (40.0, TERR_LY)]
    tx0, tx1, ty0, ty1 = TOWER
    hull_tower = [(tx0, ty0 - 0.3), (tx1 + 0.05, ty0 - 0.3), (tx1 + 0.05, ty1 + 0.3), (tx0, ty1 + 0.3)]
    blk = BLOCK_L[::-1]                              # counter-clockwise for the inside clip
    bn = []
    for i in range(len(blk)):
        a, b = blk[i], blk[(i + 1) % len(blk)]
        nx, ny = -(b[1] - a[1]), b[0] - a[0]
        ln = math.hypot(nx, ny)
        bn.append((a, (nx / ln, ny / ln)))
    n_cells = 0
    for ix in range(-34, 27):
        for iy in range(-25, 22):
            x0, y0 = ix * T, iy * T
            cell = [(x0, y0), (x0 + T, y0), (x0 + T, y0 + T), (x0, y0 + T)]
            for a, nrm in bn:
                cell = clip_half(cell, a, nrm)
                if not cell:
                    break
            for hull in (hull_body, hull_terr, hull_tower, *HOUSES):
                if cell:
                    cell = minus_convex(cell, hull)
            if len(cell) < 3:
                continue
            area = 0.5 * abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(cell, cell[1:] + cell[:1])))
            if area < 0.05:
                continue
            pts = [W3(px, py, gzl(px, py) + 0.06) for px, py in cell]
            uvs = [lm_lib.lm_uv(3, x + w * (px - x0) / T, y + h * (1 - (py - y0) / T)) for px, py in cell]
            # darker granite bands from the street to the facade every 12 m, a slight tone change per slab field
            band = ix % 4 == 0
            k = (0.7 if band else 1.0) * (1.0 - 0.05 * ((ix * 7 + iy * 13) % 5) / 4)
            lmq(g, pts, uvs, (0, 0, 1), k, tint=(1.0, 0.97, 0.92))
            n_cells += 1
    return n_cells


def wheel(g, P, s0, side, half, r, depth):
    """Round wheel on the flank of a parked car: tyre and rim on the outside, the tread that shows under the body."""
    ring = lambda o, rr, n: [P(s0 + rr * math.cos(2 * math.pi * (k + 0.5) / n), side * o, r + rr * math.sin(2 * math.pi * (k + 0.5) / n)) for k in range(n)]
    out = tuple(Vector(P(0, side, 0)) - Vector(P(0, 0, 0)))
    g.face(ring(half + 0.02, r, 10), "black", out, None, 1.0)
    g.face(ring(half + 0.04, r * 0.58, 6), "steel", out, None, 1.0)
    a, b = ring(half + 0.02, r, 10), ring(half - depth, r, 10)
    for k in range(5, 9):
        m = (Vector(a[k]) + Vector(a[k + 1])) / 2 - Vector(P(s0, side * (half + 0.02), r))
        g.face([a[k], a[k + 1], b[k + 1], b[k]], "black", tuple(m), None, 0.8)


def car_frame(c_l, dir_l, length):
    """P(s, o, h) of a parked vehicle: s to the front, o to its left, h above the paving, tilted with the ground."""
    d = Vector(dir_l).normalized()
    n = Vector((-d.y, d.x))
    at = lambda s, o: gzl(c_l[0] + d.x * s + n.x * o, c_l[1] + d.y * s + n.y * o) + 0.06
    z, ks, ko = at(0, 0), (at(length / 2, 0) - at(-length / 2, 0)) / length, (at(0, 1) - at(0, -1)) / 2
    return lambda s, o, h: W3(c_l[0] + d.x * s + n.x * o, c_l[1] + d.y * s + n.y * o, z + ks * s + ko * o + h)


def panel(g, P, q, sw, nrm, shade=1.0):
    """Quad from (s, o, h) corners, facing the direction nrm = (s, o, h)."""
    o = Vector(P(0, 0, 0))
    v = (Vector(P(1, 0, 0)) - o) * nrm[0] + (Vector(P(0, 1, 0)) - o) * nrm[1] + Vector((0, 0, nrm[2]))
    g.face([P(*c) for c in q], sw, tuple(v), None, shade)


def parked_car(g, c_l, dir_l, body, hatch):
    """Static car on the plaza, about 140 tris (no collision: the plaza is closed to traffic)."""
    L, W2 = 2.1, 0.86
    P = car_frame(c_l, dir_l, 2 * L)
    # lower body: side outline swept over the width
    side = [(L, 0.27), (L, 0.68), (L - 0.14, 0.82), (0.86, 0.98), (-1.4, 0.98), (-L + 0.1, 0.94), (-L, 0.82), (-L, 0.27)]
    for sg in (-1, 1):
        g.face([P(a, sg * W2, h) for a, h in side], body, tuple(Vector(P(0, sg, 0)) - Vector(P(0, 0, 0))), None, 0.95)
    for (a0, h0), (a1, h1) in zip(side, side[1:]):
        panel(g, P, [(a0, -W2, h0), (a0, W2, h0), (a1, W2, h1), (a1, -W2, h1)], body, (h1 - h0, 0, a0 - a1))
    panel(g, P, [(-L, -W2, 0.27), (L, -W2, 0.27), (L, W2, 0.27), (-L, W2, 0.27)], "black", (0, 0, -1))    # closes the cast shadow
    # cabin: tapered, with inset glass on all four sides
    bf, bb, rf, rb, hr = 0.95, (-1.95 if hatch else -1.5), 0.2, (-1.62 if hatch else -0.92), 1.46
    wb, wr, hb = W2 - 0.05, W2 - 0.2, 0.96
    B, T = lambda a, sg: (a, sg * wb, hb), lambda a, sg: (a, sg * wr, hr)
    panel(g, P, [T(rb, -1), T(rf, -1), T(rf, 1), T(rb, 1)], body, (0, 0, 1))
    walls = (((B(bf, -1), B(bf, 1), T(rf, 1), T(rf, -1)), (0.55, 0, 0.8), ((0.08, 0.92),)),
             ((B(bb, 1), B(bb, -1), T(rb, -1), T(rb, 1)), (-0.8, 0, 0.55), ((0.1, 0.9),)),
             ((B(bb, -1), B(bf, -1), T(rf, -1), T(rb, -1)), (0, -0.95, 0.3), ((0.1, 0.47), (0.52, 0.86))),
             ((B(bf, 1), B(bb, 1), T(rb, 1), T(rf, 1)), (0, 0.95, 0.3), ((0.14, 0.48), (0.53, 0.9))))
    for q, n, panes in walls:
        panel(g, P, q, body, n, 0.95)
        c = [Vector(k) for k in q]
        for u0, u1 in panes:
            pt = lambda u, v: tuple(c[0].lerp(c[1], u).lerp(c[3].lerp(c[2], u), v) + Vector(n) * 0.025)
            panel(g, P, [pt(u0, 0.16), pt(u1, 0.16), pt(u1, 0.88), pt(u0, 0.88)], "glass", n, 0.8)
    for sg, lamp_sw in ((1, "cream"), (-1, "red")):
        x = sg * (L + 0.02)
        for o0, o1 in ((-0.8, -0.46), (0.46, 0.8)):
            panel(g, P, [(x, o0, 0.55), (x, o1, 0.55), (x, o1, 0.69), (x, o0, 0.69)], lamp_sw, (sg, 0, 0))
        panel(g, P, [(x, -W2, 0.27), (x, W2, 0.27), (x, W2, 0.42), (x, -W2, 0.42)], "black", (sg, 0, 0))
        panel(g, P, [(x, -0.26, 0.45), (x, 0.26, 0.45), (x, 0.26, 0.56), (x, -0.26, 0.56)], "white", (sg, 0, 0))
        for a in (-1.3, 1.3):
            wheel(g, P, a, sg, W2, 0.31, 0.2)
    o = Vector(P(0, 0, 0))
    g.shadow(P(0, 0, 0), tuple((Vector(P(1, 0, 0)) - o) * L * 1.08), tuple((Vector(P(0, 1, 0)) - o) * W2 * 1.2), 0.015, 0.85)


def coach(g, c_l, dir_l):
    """The team coach: white, club name and crest along the sides (no collision: the plaza is closed to traffic)."""
    L, W2, H = 6.0, 1.27, 3.25
    P = car_frame(c_l, dir_l, 2 * L)
    o = Vector(P(0, 0, 0))
    fwd, left = Vector(P(1, 0, 0)) - o, Vector(P(0, 1, 0)) - o
    for q, n in (([(L, -W2), (L, W2)], (1, 0, 0)), ([(-L, W2), (-L, -W2)], (-1, 0, 0)), ([(-L, -W2), (L, -W2)], (0, -1, 0)), ([(L, W2), (-L, W2)], (0, 1, 0))):
        panel(g, P, [(*q[0], 0.32), (*q[1], 0.32), (*q[1], H), (*q[0], H)], "white", n)
    panel(g, P, [(-L, -W2, H), (L, -W2, H), (L, W2, H), (-L, W2, H)], "white", (0, 0, 1))
    panel(g, P, [(-L, -W2, 0.32), (L, -W2, 0.32), (L, W2, 0.32), (-L, W2, 0.32)], "black", (0, 0, -1))    # closes the cast shadow
    for sg in (-1, 1):
        y = sg * (W2 + 0.02)
        for a0, a1 in ((-5.6, -3.65), (-3.55, -1.6), (-1.5, 0.45), (0.55, 2.5), (2.6, 4.55)):
            panel(g, P, [(a0, y, 1.75), (a1, y, 1.75), (a1, y, 2.75), (a0, y, 2.75)], "glass", (0, sg, 0), 0.8)
        panel(g, P, [(4.7, y, 0.5), (5.6, y, 0.5), (5.6, y, 2.75), (4.7, y, 2.75)], "glass", (0, sg, 0), 0.7)       # door
        r_ = tuple(-fwd * sg)
        n = tuple(left * sg)
        cc = Vector(P(-0.6, y + sg * 0.01, 1.3))
        ax, up = Vector(r_).normalized() * 3.3, Vector((0, 0, 0.34))
        lmq(g, [tuple(cc - ax - up), tuple(cc + ax - up), tuple(cc + ax + up), tuple(cc - ax + up)], lm_uvs(1, RECT["roof_word"]), n, 1.0)
        crest(g, cc + Vector(r_).normalized() * 3.9 * (1 if sg < 0 else -1) + Vector((0, 0, 0.04)), r_, (0, 0, 1), 0.8, n)
        for a in (-4.2, -3.1, 3.9):
            wheel(g, P, a, sg, W2, 0.48, 0.3)
        x = sg * (L + 0.02)
        panel(g, P, [(x, -1.12, 1.3 if sg > 0 else 1.9), (x, 1.12, 1.3 if sg > 0 else 1.9), (x, 1.12, 2.8), (x, -1.12, 2.8)], "glass", (sg, 0, 0), 0.8)
        for o0, o1 in ((-1.15, -0.8), (0.8, 1.15)):
            panel(g, P, [(x, o0, 0.7), (x, o1, 0.7), (x, o1, 0.95), (x, o0, 0.95)], "cream" if sg > 0 else "red", (sg, 0, 0))
        panel(g, P, [(x, -W2, 0.32), (x, W2, 0.32), (x, W2, 0.55), (x, -W2, 0.55)], "black", (sg, 0, 0))
    g.shadow(P(0, 0, 0), tuple(fwd * L * 1.05), tuple(left * W2 * 1.2), 0.015, 0.85)


def build_parking(g):
    """North-west end: the team coach and a row of parked cars on the free part of the plaza, trees along the edge."""
    e = Vector(BLOCK_L[2]) - Vector(BLOCK_L[1])
    e.normalize()
    coach(g, (-83.2, 34.0), (e.x, e.y))
    cols = ["white", "red", "black", "sky", "white", "metal_light"]
    for k, ly in enumerate((17.0, 19.8, 22.6, 28.2, 31.0, 36.6)):
        parked_car(g, (-74.5, ly), (-1.0 if k in (1, 4) else 1.0, 0.0), cols[k], k % 2 == 1)
    for ly in (15.6, 18.4, 21.2, 24.0, 26.8, 29.6, 32.4, 35.2, 38.0):
        p0, p1 = W(-77.0, ly), W(-72.0, ly)
        n = Wd(0.0, 1.0)
        quad_n(g, [(p0[0] - n[0] * 0.06, p0[1] - n[1] * 0.06, gzl(-77.0, ly) + 0.08), (p1[0] - n[0] * 0.06, p1[1] - n[1] * 0.06, gzl(-72.0, ly) + 0.08),
                   (p1[0] + n[0] * 0.06, p1[1] + n[1] * 0.06, gzl(-72.0, ly) + 0.08), (p0[0] + n[0] * 0.06, p0[1] + n[1] * 0.06, gzl(-77.0, ly) + 0.08)],
               "white", (0, 0, 1), 0.95)
    # trees along the north-west edge, inside the hedge
    for ei, ts in ((0, (0.7, 0.9)), (1, (0.12, 0.35, 0.58, 0.81))):
        a, b = Vector(BLOCK_L[ei]), Vector(BLOCK_L[ei + 1])
        d = (b - a).normalized()
        n_in = Vector((d.y, -d.x))
        for t in ts:
            p = a + (b - a) * t + n_in * 2.6
            tree(g, *W(*p), gzl(*p), RNG.uniform(6.5, 8.0), RNG.uniform(2.2, 2.8))


def main():
    vis, colc, farc = lm_lib.new_scene()
    gates = plan_bays()
    col = lm_lib.Col()
    body, roof, bowl, ent, dress, signs, far = G(), G(), G(), G(), G(), G(), G()
    build_body(body)
    build_podium(body, None, col)
    # roof (owner photos 2.png, 3.png): BEŞİKTAŞ with the crest beside its first letter on the south-west side,
    # the red drop + TÜPRAŞ STADYUMU on the north-east side; letter tops point to the outer edge
    m_sw = int(round(0.75 * NCOL - 1))
    m_ne = int(round(0.25 * NCOL - 1))
    m_crest, m_drop = m_sw + 21, m_ne + 27
    for c0, c1, k in ((m_sw - 24, m_sw + 17, 0.2), (m_ne - 24, m_ne + 24, 0.2), (m_crest - 5, m_crest + 5, 0.0), (m_drop - 4, m_drop + 4, 0.0)):
        for m in range(c0, c1 + 1):
            PILLOW[m % NCOL] = k
    build_roof(roof)
    roof_decal(roof, m_sw - 22, m_sw + 15, 0.2, 0.8, 1, RECT["roof_word"])
    roof_decal(roof, m_ne - 22, m_ne + 22, 0.4, 0.8, 3, RECT["roof_tupras"])
    for m_, size, uv in ((m_crest, 10.5, CREST_UV), (m_drop, 8.0, lm_uvs(1, RECT["drop"]))):
        fr = col_frac(m_)
        c = Vector(roof_top(m_, 0.5)) + Vector((0, 0, 0.14))
        out = Vector(FW(fr, 0.3, 0)) - Vector(W3(*RI.pt(fr), 0))
        out.z = 0
        out.normalize()
        up = (out - Vector((0, 0, (Z_IN_TOP - 20.65) / 25.0))).normalized()
        right = out.cross(Vector((0, 0, 1)))
        rr, uu = right * size / 2, up * size / 2
        lmq(roof, [c - rr - uu, c + rr - uu, c + rr + uu, c - rr + uu], uv, (0, 0, 1), 1.0)
    build_bowl(bowl)
    top_lx = build_entrance(ent, col)
    # gates: turnstiles, signs, banners, fans
    for name, i in gates:
        turnstiles(dress, i)
        gate_sign(dress, i, name)
        banner(dress, i, -1)
        banner(dress, (i + 1) % NP, 1)
    # sponsor lettering on both long sides
    build_sponsor(signs, 0.25)
    build_sponsor(signs, 0.75)
    build_sponsor(signs, frac_near(56.0, -4.0))     # Dolmabahçe end, over the stair, beside the tower
    # Turkish flags hanging from the gutter at the Dolmabahçe end
    hanging_flag(signs, frac_near(48, -31), 0.0)
    hanging_flag(signs, frac_near(56, 22), 0.0)
    build_collision(col)
    dress_plazas(dress, col, gates, top_lx)
    plaza = G()
    print("PAVING cells", build_paving(plaza))
    build_perimeter(plaza)
    build_parking(plaza)
    build_far(far)
    for gname, gg in (("lmx_stadium", body), ("lmx_stadium_roof", roof), ("lmx_stadium_bowl", bowl),
                      ("lmx_stadium_entrance", ent), ("lmx_stadium_dressing", dress), ("lmx_stadium_signs", signs),
                      ("lmx_stadium_plaza", plaza)):
        lm_lib.add_mesh(vis, gname, lm_lib.to_mesh(gg, gname))
    lm_lib.add_mesh(colc, "COL_landmarks_stadium", col.mesh("COL_landmarks_stadium"))
    lm_lib.add_mesh(farc, "far_stadium", lm_lib.to_mesh(far, "far_stadium"))
    poly = [list(W(64.0 * math.copysign(abs(math.cos(t)) ** (2 / 2.6), math.cos(t)),
                   57.0 * math.copysign(abs(math.sin(t)) ** (2 / 2.6), math.sin(t)))) for t in
            [2 * math.pi * k / 32 for k in range(32)]]
    poly = [[round(p[0], 2), round(p[1], 2)] for p in poly]
    patch = {"replace": ["lm_stadium", "lm_stadium_shell", "lm_stadium_apron"], "far_clear": [poly], "col_clear": [poly],
             "face_clear": [{"object": "city_courtyards", "vertical": True,
                             "poly": [[round(v, 2) for v in W(*q)] for q in BLOCK_WALL]}],
             "dress_clear": [{"poly": [[round(v, 2) for v in W(*q)] for q in poly_], "kinds": kinds} for poly_, kinds in DRESS_CLEAR],
             "bld_clear": [[[round(v, 2) for v in W(*q)] for q in poly_] for poly_ in HUTS],
             "spots": {"stadium": [CX, CY]}}
    tris = lm_lib.stats(vis)
    print("STADIUM tris LM_VIS", tris, "LM_FAR", lm_lib.stats(farc), "COL pieces", len(col.f) // 6,
          {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in vis.objects})
    lm_lib.save(GROUP, patch)


def dress_plazas(g, col, gates, top_lx):
    lt = TERR_LX
    # south-east square: a row of flags along the kerb side, lamps, ticket booths, supporters
    for k, (lx, ly) in enumerate([(70.5, -30), (70.5, -21), (70.5, -12), (63.0, 46.5), (60.5, 37.5)]):
        x, y = W(lx, ly)
        flag(g, col, x, y, gzl(lx, ly), "bjk" if k % 2 == 0 else "tr", phase=k * 0.9)
    for ly in (-26.0, 34.0):
        x, y = W(lt + 6.0, ly)
        lamp(g, col, x, y, gzl(lt + 6.0, ly), Wd(-1, 0)[:2])
    booth(g, col, *BOOTHS[0], 1, 0.25)
    booth(g, col, *BOOTHS[1], 1, 0.45)
    # terrace dressing: planters on the parapet line, supporters on the terrace and at the stair
    for ly in (-18.0, -11.0, 20.5):
        planter(g, col, lt - 1.2, ly, 0, 1, 4.0, 1.0, z=ZPOD)
    fan_group(g, lt + 2.5, -15.0, 6, (1, 0.2))           # at the store window
    fan_group(g, lt + 3.0, -2.5, 4, (-1, 0.1))           # at the foot of the stair
    for ly in (18.0, 20.4, 22.8):                        # queue at the ticket windows
        for k in range(2):
            fan(g, *W(lt + 1.0 + 0.9 * k, ly + RNG.uniform(-0.15, 0.15)), gzl(lt + 1.0 + 0.9 * k, ly) + 0.06, Wd(-1, RNG.uniform(-0.2, 0.2))[:2], "neck")
    # supporters on the grand stair, each on a tread
    gb = gzl(lt + 0.5, 0.0)
    nst = int(math.ceil((ZPOD - gb) / 0.17))
    hst = (ZPOD - gb) / nst
    for j in range(7):
        k = RNG.randrange(1, nst - 1)
        lx, ly = lt - 0.34 * (k + 0.5), RNG.uniform(-4.2, 4.2)
        fan(g, *W(lx, ly), gb + hst * (k + 1), Wd(1, RNG.uniform(-0.3, 0.3))[:2])
    fan_group(g, top_lx - 0.8, 0.0, 5, (1, 0.0), 1.4, ZPOD)   # on the landing
    fan_group(g, lt - 3.0, 18.3, 3, (1, 0.3), 0.9, ZPOD)      # terrace beside the tower, over the ticket hall
    # gates on the long sides and the ends: a group in front of each
    for name, i in gates:
        f, f1 = PF[i], PF[(i + 1) % NP]
        fm = (f + (f1 - f) % 1.0 / 2) % 1.0
        x, y = F.pt(fm, LEDGE + 2.3)                       # clear of the gate stair
        tx, ty, nx, ny = F.at(fm)[2:6]
        if name in ("KAPI 1", "KAPI 2"):
            # the game's crowd walks the forecourt from 5 m off the facade outwards: supporters and the queue barriers
            # stay in the strip along the podium (the way from the bollards to the gate is free)
            for sg in (-1, 1):
                q0, q1 = F.pt(fm, LEDGE + 0.35, sg * 1.75), F.pt(fm, LEDGE + 2.25, sg * 1.75)
                barrier(g, q0, q1, gzl(*q0) + 0.06, gzl(*q1) + 0.06)
                for along, off, pose in ((2.5, 1.0, "neck"), (3.2, 1.5, "up"), (4.1, 0.9, "wave"), (4.9, 1.4, "neck")):
                    p = F.pt(fm, LEDGE + off, sg * along)
                    look = (nx, ny) if pose == "up" else (-tx * sg - nx * 0.2 * sg, -ty * sg - ny * 0.2 * sg)
                    fan(g, *W(*p), gzl(*p) + 0.06, Wd(*look)[:2], pose)
            p = F.pt(fm, LEDGE + 1.3, 0.35)
            fan(g, *W(*p), gzl(*p) + 0.06, Wd(-nx, -ny)[:2], "neck")
            continue
        fan_group(g, x, y, 7, (-nx, -ny), 1.8)
    # flags on the north-east podium ledge (between the facade and the crowd area)
    for k, (lx, ly) in enumerate(((-34.0, 38.0), (-22.0, 41.0), (24.0, 41.0), (34.0, 38.0))):
        fr = frac_near(lx, ly)
        p = F.pt(fr, LEDGE - 0.5)
        z = max(ZPOD, gzl(*p))
        flag(g, col, *W(*p), z, "bjk" if k % 2 == 0 else "tr", h=8.0, phase=k * 1.3)
    # north-east plaza, clear of the crowd area (|lx| < 32): trees in planters along the fence, benches, the sellers
    a, b = Vector(BLOCK_L[2]), Vector(BLOCK_L[3])
    dh = (b - a).normalized()
    n_in = Vector((dh.y, -dh.x))
    on_edge = lambda lx, o: a + dh * ((lx - a.x) / dh.x) + n_in * o
    for lx in (35.5, 42.5, -36.0, -44.0, -52.0, -60.0):
        p = on_edge(lx, 2.6)
        planter(g, col, p.x, p.y, dh.x, dh.y, 4.4, 1.4, trees=0 if lx in (42.5, -36.0) else 1)   # the stalls stay in view
        q = on_edge(lx, 4.2)
        bench(g, q.x, q.y, tuple(n_in))
    kofte_cart(g, col, 52.0, 41.5, (0.75, 0.66))
    scarf_stall(g, col, 43.0, 43.6, (0.55, 0.84))
    scarf_stall(g, col, -38.0, 47.0, (-0.25, 0.97))
    for lx in (-46.0, -58.0):
        p = on_edge(lx, 12.0)
        flag(g, col, *W(p.x, p.y), gzl(p.x, p.y), "bjk" if lx > -50 else "tr", phase=lx)
    for lx in (-28.0, 28.0):
        p = on_edge(lx, 1.6)
        lamp(g, col, *W(p.x, p.y), gzl(p.x, p.y), Wd(n_in.x, n_in.y)[:2])
    signs = landmark_signs()
    for at, rows in (((72.7, 25.2), (("left", "BİLET"), ("up", "KAPI 1-2"))), ((14.2, 56.6), (("left", "KAPI 1"), ("up", "KAPI 2")))):
        guide_board(g, min(signs.items(), key=lambda kv: math.dist(kv[0], at))[1], rows)
    # south-west square: planters with trees, lamps, flags, a booth, benches
    for k, lx in enumerate(range(-36, 46, 12)):
        fr = frac_near(lx, -43.0)
        p = F.pt(fr, LEDGE + 7.5)
        if lx < 40 and free_of_houses(p, 3.0):
            planter(g, col, p[0], p[1], *F.at(fr)[2:4], 5.0, 1.4, trees=1)
        q = F.pt(fr, LEDGE + 3.2)
        x, y = W(*q)
        if not free_of_houses(q, 1.2):
            continue
        if k % 2 == 0:
            flag(g, col, x, y, gzl(*q), "bjk" if (k // 2) % 2 == 0 else "tr", phase=k * 0.7)
        else:
            lamp(g, col, x, y, gzl(*q), Wd(*[-v for v in F.at(fr)[4:6]])[:2])
    booth(g, col, *BOOTHS[2], 1.0, 0.35)          # its windows look at the way to KAPI 4
    # north-west end: trees, flags, lamps on the high ground
    for k, ly in enumerate((-30, -18, 18, 30)):
        fr = frac_near(-50.0, ly)
        p = F.pt(fr, 6.0)
        if free_of_houses(p, 1.2):
            flag(g, col, *W(*p), gzl(*p), "bjk" if k % 2 == 0 else "tr", phase=k)
        q = F.pt(fr, 12.0)
        if free_of_houses(q, 3.2):
            tree(g, *W(*q), gzl(*q), RNG.uniform(6, 8), RNG.uniform(2.0, 2.6))
    for lx, ly in ((-76.0, -6.2), (-66.5, -13.9)):         # along the back walls of the sheds
        planter(g, col, lx, ly, 0.777, -0.629, 5.0, 1.4, trees=1)
        bench(g, lx + 0.629 * 1.6, ly + 0.777 * 1.6, (0.629, 0.777))
    for ly in (-8.0, 8.0):
        fr = frac_near(-56.0, ly)
        p = F.pt(fr, 6.0)
        lamp(g, col, *W(*p), gzl(*p), Wd(*[-v for v in F.at(fr)[4:6]])[:2])


if __name__ == "__main__":
    main()
