# Building blocks shared by the tophane group's models (build_tophane.py, tp_nusretiye.py, tp_kilicali.py,
# tp_square.py): a face builder with painted occlusion, seamless atlas textures split on their own tile grid, walls
# with real openings, mouldings swept around plans, lead domes with standing seams, arches, minarets, gilded finials.
# Local frames: x right, y = the building's front, z up from its ground. A "mat" is a kit swatch name or
# (atlas tile, metres per tile, tint).
import json
import math
import os

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import lm_lib
from lm_lib import G, kit_lib

Fr = kit_lib.Fr
HERE = os.path.dirname(os.path.abspath(__file__))
GROUP = "tophane"
SLOT = lm_lib.SLOTS[GROUP][0]
RECTS = json.load(open(os.path.join(HERE, "atlas", "rects.json"), encoding="utf-8"))
TAU = 2 * math.pi
UP = Vector((0, 0, 1))
GOLD = "yellow"


# ---------------------------------------------------------------- builder with painted light
class B(G):
    """kit_lib.G whose vertex colours carry a painted environment: `foot` darkens the wall base, `under` = heights of
    projecting cornices (soft occlusion for 1.1 m below each), `top` the height where walls are fully lit. shade may be
    a number or an (r, g, b) tint. tints = {swatch: (r, g, b)} recolours a kit swatch throughout the model."""

    def __init__(s, foot=1.8, under=(), top=16.0, tint=(1.0, 1.0, 1.0), tints=None):
        super().__init__()
        s.tints = tints or {}
        s.foot, s.under, s.top, s.base = foot, tuple(under), top, tint

    def env(s, z):
        k = 0.90 + 0.10 * min(1.0, max(0.0, z / s.top))
        if s.foot:
            t = min(1.0, max(0.0, (z + 0.3) / s.foot))
            k *= 0.66 + 0.34 * t * t * (3 - 2 * t)
        for zc in s.under:
            if zc - 1.1 < z < zc + 0.02:
                k *= 1.0 - 0.34 * (z - zc + 1.1) / 1.1
        return k

    def face(s, pts, sw, nrm=None, zr=None, shade=1.0, smooth_=False, glob=None):
        if sw in s.tints:
            t = shade if isinstance(shade, tuple) else (shade, shade, shade)
            shade = tuple(a * b for a, b in zip(t, s.tints[sw]))
        super().face(pts, sw, nrm, zr, shade, smooth_, glob)

    def cuts(s, z0, z1):
        """Heights where a wall needs a vertex row to show the painted occlusion."""
        c = [s.foot * 0.7] if s.foot else []
        for zc in s.under:
            c += [zc - 1.1, zc]
        return [z for z in sorted(set(c)) if z0 + 0.15 < z < z1 - 0.15]

    def _col(s, p, shade, fc=None):
        k = s.env(p[2])
        t = shade if isinstance(shade, tuple) else (shade, shade, shade)
        return (min(1.0, k * t[0] * s.base[0]), min(1.0, k * t[1] * s.base[1]), min(1.0, k * t[2] * s.base[2]), 1.0)


def mul(t, k):
    return tuple(a * k for a in t) if isinstance(t, tuple) else (t * k,) * 3


# ---------------------------------------------------------------- textured polygons
def _clip(poly, k, v, below):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ia = a[k] <= v + 1e-9 if below else a[k] >= v - 1e-9
        ib = b[k] <= v + 1e-9 if below else b[k] >= v - 1e-9
        if ia:
            out.append(a)
        if ia != ib:
            t = (v - a[k]) / (b[k] - a[k])
            out.append(tuple(x + (y - x) * t for x, y in zip(a, b)))
    res = []
    for p in out:
        if not res or max(abs(x - y) for x, y in zip(p[2:], res[-1][2:])) > 1e-4:
            res.append(p)
    if len(res) > 1 and max(abs(x - y) for x, y in zip(res[0][2:], res[-1][2:])) <= 1e-4:
        res.pop()
    return res if len(res) >= 3 else None


def tex_poly(g, pts, uv, mat, nrm=None, shade=1.0, smooth=False, vcuts=()):
    """Convex planar polygon with plane coordinates uv (metres), split on the tile grid of its atlas tile."""
    name, size, tint = mat
    x, y, w, h = RECTS[name]
    sh = size * h / w
    P = [tuple(p) for p in pts]
    poly = [(q[0], q[1], *p) for p, q in zip(P, uv)]
    if nrm is not None and kit_lib.dot(kit_lib.newell(P), nrm) < 0:
        poly = poly[::-1]
    col = tuple(a * b for a, b in zip(tint, shade)) if isinstance(shade, tuple) else mul(tint, shade)
    u0, u1 = min(p[0] for p in poly), max(p[0] for p in poly)
    v0, v1 = min(p[1] for p in poly), max(p[1] for p in poly)
    vlines = sorted(set([j * sh for j in range(math.floor(v0 / sh + 1e-6), math.ceil(v1 / sh - 1e-6) + 1)] + [c for c in vcuts if v0 < c < v1]))
    for i in range(math.floor(u0 / size + 1e-6), math.ceil(u1 / size - 1e-6)):
        c1 = _clip(poly, 0, i * size, False)
        c1 = c1 and _clip(c1, 0, (i + 1) * size, True)
        if not c1:
            continue
        for a, b in zip(vlines, vlines[1:]):
            c2 = _clip(c1, 1, a, False)
            c2 = c2 and _clip(c2, 1, b, True)
            if not c2:
                continue
            j = math.floor((a + b) / 2 / sh)
            uvs = [lm_lib.lm_uv(SLOT, x + min(1.0, max(0.0, p[0] / size - i)) * w,
                                y + (1 - min(1.0, max(0.0, p[1] / sh - j))) * h) for p in c2]
            q = [p[2:] for p in c2]
            g._push(q, uvs, [g._col(p, col) for p in q], lm_lib.SLOT_M_LM, smooth)


def paint(g, pts, uv, mat, nrm, shade=1.0, vcuts=()):
    if isinstance(mat, str):
        g.face(pts, mat, nrm, None, shade)
    else:
        tex_poly(g, pts, uv, mat, nrm, shade, vcuts=vcuts)


def rect(g, F, a0, a1, z0, z1, o, mat, shade=1.0, au=0.0):
    """Wall rectangle on frame F at offset o. au shifts the texture along the wall."""
    if a1 - a0 < 1e-3 or z1 - z0 < 1e-3:
        return
    zs = [z0, *g.cuts(z0, z1), z1] if hasattr(g, "cuts") else [z0, z1]
    if isinstance(mat, str):
        for a, b in zip(zs, zs[1:]):
            g.face([F.p(a0, a, o), F.p(a1, a, o), F.p(a1, b, o), F.p(a0, b, o)], mat, tuple(F.n), None, shade)
    else:
        tex_poly(g, [F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)],
                 [(a0 + au, z0), (a1 + au, z0), (a1 + au, z1), (a0 + au, z1)], mat, tuple(F.n), shade, vcuts=zs[1:-1])


def img(g, F, name, a, z0, w, h, o=0.05, shade=1.0, two_sided=False, crop=None):
    """Atlas picture on frame F (a = centre, z0 = bottom). crop = (fx0, fy0, fx1, fy1) fractions from the top left."""
    r = RECTS[name]
    if crop:
        r = (r[0] + r[2] * crop[0], r[1] + r[3] * crop[1], r[2] * (crop[2] - crop[0]), r[3] * (crop[3] - crop[1]))
    lm_lib.lm_quad(g, [F.p(a - w / 2, z0, o), F.p(a + w / 2, z0, o), F.p(a + w / 2, z0 + h, o), F.p(a - w / 2, z0 + h, o)],
                   SLOT, r, shade, two_sided)


def pic(g, pts, name, shade=1.0, two_sided=False, crop=None):
    r = RECTS[name]
    if crop:
        r = (r[0] + r[2] * crop[0], r[1] + r[3] * crop[1], r[2] * (crop[2] - crop[0]), r[3] * (crop[3] - crop[1]))
    lm_lib.lm_quad(g, pts, SLOT, r, shade, two_sided)


# ---------------------------------------------------------------- frames, boxes, mouldings
def frame_of(cx, cy, nx, ny, d=0.0):
    """Wall frame with outward normal (nx, ny) through (cx + nx d, cy + ny d); a runs to the viewer's right."""
    return Fr((cx + nx * d, cy + ny * d, 0.0), (-ny, nx, 0.0))


def edges(ring, closed=True):
    """(frame, length) of every edge of a counter-clockwise plan ring; frame origin = the edge's start."""
    n = len(ring)
    out = []
    for i in range(n if closed else n - 1):
        p, q = ring[i], ring[(i + 1) % n]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        out.append((Fr((p[0], p[1], 0.0), (q[0] - p[0], q[1] - p[1], 0.0)), L))
    return out


def offset(ring, d, closed=True):
    """Mitred offset of a counter-clockwise plan ring, d > 0 outward."""
    n = len(ring)
    nr = []
    for i in range(n if closed else n - 1):
        p, q = ring[i], ring[(i + 1) % n]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        nr.append(((q[1] - p[1]) / L, -(q[0] - p[0]) / L))
    out = []
    for i in range(n):
        if closed:
            a, b = nr[i - 1], nr[i]
        else:
            a, b = nr[max(0, i - 1)], nr[min(n - 2, i)]
        k = 1 + a[0] * b[0] + a[1] * b[1]
        out.append((ring[i][0] + d * (a[0] + b[0]) / k, ring[i][1] + d * (a[1] + b[1]) / k))
    return out


def mould(g, ring, prof, sw, closed=True, shade=1.0, shades=None):
    """Sweeps a moulding profile [(projection, z), ...] (bottom to top) around a counter-clockwise plan ring."""
    rs = [(offset(ring, o, closed) if abs(o) > 1e-6 else list(ring), z) for o, z in prof]
    n = len(ring)
    for j in range(len(rs) - 1):
        (r0, z0), (r1, z1) = rs[j], rs[j + 1]
        k = shade if shades is None else shades[j]
        for i in range(n if closed else n - 1):
            m = (i + 1) % n
            g.face([(*r0[i], z0), (*r0[m], z0), (*r1[m], z1), (*r1[i], z1)], sw, None, None, k)
    if not closed:
        for i, flip in ((0, 1), (n - 1, 0)):
            pts = [(*r[i], z) for r, z in rs]
            if len(pts) >= 3:
                g.face(pts[::-1] if flip else pts, sw, None, None, shade)


def cornice(z0, h, o):
    """Cove, corona, top slope. Starts on the wall: an offset foot leaves a slot one can see the sky through."""
    return [(0.0, z0), (o, z0 + h * 0.56), (o, z0 + h * 0.94), (0.0, z0 + h * 1.04)]


def string_course(z0, h, o):
    return [(0.0, z0), (o, z0 + h * 0.3), (o, z0 + h * 0.85), (0.0, z0 + h)]


def obox(g, F, a0, a1, z0, z1, o0, o1, sw, skip=("back", "bottom"), shade=1.0):
    g.fbox(F, a0, a1, z0, z1, o0, o1, sw, skip=skip, shade=shade)


def bx(g, x0, x1, y0, y1, z0, z1, sw, shade=1.0, skip=("bottom",)):
    g.box(x0, x1, y0, y1, z0, z1, sw, skip=skip, shade=shade)


def rbox(g, c, u, hx, hy, z0, z1, sw, shade=1.0, bottom=False):
    n = (-u[1], u[0])
    ring = lambda z: [(c[0] + u[0] * a + n[0] * b, c[1] + u[1] * a + n[1] * b, z)
                      for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    r0, r1 = ring(z0), ring(z1)
    for i in range(4):
        j = (i + 1) % 4
        g.face([r0[i], r0[j], r1[j], r1[i]], sw, (r0[i][0] + r0[j][0] - 2 * c[0], r0[i][1] + r0[j][1] - 2 * c[1], 0), None, shade)
    g.face(r1, sw, (0, 0, 1), None, shade)
    if bottom:
        g.face(r0, sw, (0, 0, -1), None, shade)


def flat(g, ring, z, mat, shade=1.0, down=False):
    """Horizontal convex polygon."""
    paint(g, [(x, y, z) for x, y in ring], list(ring), mat, (0, 0, -1 if down else 1), shade)


def slab(g, ring, z0, z1, mat, top=None, shade=1.0):
    """Walls of a counter-clockwise ring + its top."""
    for F, L in edges(ring):
        rect(g, F, 0, L, z0, z1, 0.0, mat, shade)
    flat(g, ring, z1, top or mat, shade)


# ---------------------------------------------------------------- lathes and domes
def lathe(g, cx, cy, prof, seg, sw, smooth=True, shade=1.0, sec=None, a0=0.0, span=TAU, shades=None, th=None):
    """Turned profile [(r, z), ...] bottom to top. sec(theta) scales the radius (lobes, squares). shade per ring via
    shades[j]. th: uneven angles of a closed section."""
    full = abs(span - TAU) < 1e-6
    seg = len(th) if th else seg
    n = seg if full else seg + 1
    th = th or [a0 + span * i / seg for i in range(n)]
    k = [sec(t) if sec else 1.0 for t in th]
    rows = []
    for r, z in prof:
        rows.append([(cx + r * q * math.cos(t), cy + r * q * math.sin(t), z) for t, q in zip(th, k)] if r > 1e-4 else [(cx, cy, z)])
    for j in range(len(rows) - 1):
        A, C = rows[j], rows[j + 1]
        sh = shades[j] if shades else shade
        for i in range(seg):
            m = (i + 1) % n
            if len(A) == 1 and len(C) == 1:
                continue
            if len(A) == 1:
                g.face([A[0], C[m], C[i]], sw, None, None, sh, smooth)
            elif len(C) == 1:
                g.face([A[i], A[m], C[0]], sw, None, None, sh, smooth)
            else:
                g.face([A[i], A[m], C[m], C[i]], sw, None, None, sh, smooth)


def star(n, d):
    """Fluted section: n flutes of depth d (use 2 n segments)."""
    return lambda t: 1.0 - d * (round(t * 2 * n / TAU) % 2)


SQ8 = [math.radians(90 * k + d) for k in range(4) for d in (-31, 31)]     # rounded square from eight corners


def squircle(p=6.0):
    """Rounded square of half width 1."""
    return lambda t: 1.0 / (abs(math.cos(t)) ** p + abs(math.sin(t)) ** p) ** (1 / p)


def lead_cell(g, q, col, tint, nrm=None, smooth=False, shade=1.0):
    """Quad or triangle (bl, br, tr[, tl]) = one lead sheet with its seam and welt."""
    x, y, w, h = RECTS["lead"]
    hw, hh = w / 2, h / 2
    x0, y0 = x + (hw if col % 2 else 0), y + (hh / 2 if col % 2 else 0)
    uv = [(x0, y0 + hh), (x0 + hw, y0 + hh), (x0 + hw, y0), (x0, y0)]
    if len(q) == 3:
        uv = [uv[0], uv[1], (x0 + hw / 2, y0)]
    pts = [tuple(p) for p in q]
    if nrm is not None and kit_lib.dot(kit_lib.newell(pts), nrm) < 0:
        pts, uv = pts[::-1], uv[::-1]
    c = mul(tint, shade)
    g._push(pts, [lm_lib.lm_uv(SLOT, *t) for t in uv], [g._col(p, c) for p in pts], lm_lib.SLOT_M_LM, smooth)


def lead_dome(g, cx, cy, z, r, rise, seg, rings, tint, a0=0.0, span=TAU, ry=None, smooth=True, p=1.0):
    """Lead-sheet dome (or semidome: span < TAU, a0 = start angle) springing at z. ry: second radius for a squashed
    plan (applied to the local y of angle 0 .. TAU). p > 1 makes it fuller."""
    full = abs(span - TAU) < 1e-6
    ry = r if ry is None else ry
    n = seg if full else seg + 1
    prev = None
    for j in range(rings + 1):
        ph = (math.pi / 2) * j / rings
        c, s = math.cos(ph) ** (1 / p), math.sin(ph)
        ring = [(cx + r * c * math.cos(a0 + span * i / seg), cy + ry * c * math.sin(a0 + span * i / seg), z + rise * s) for i in range(n)]
        if prev:
            lit = 0.84 + 0.16 * j / rings
            for i in range(seg):
                k = (i + 1) % n
                if j == rings:
                    lead_cell(g, [prev[i], prev[k], ring[0]], i, tint, None, smooth, lit)
                else:
                    lead_cell(g, [prev[i], prev[k], ring[k], ring[i]], i, tint, None, smooth, lit)
        prev = ring
    return z + rise


def lead_strip(g, a, b, tint, nrm, w=1.7, shade=1.0, smooth=False, col0=0):
    """Quad strip between two polylines (eave a, ridge b, same count), split into sheets about w long."""
    for i in range(len(a) - 1):
        A0, A1, B0, B1 = Vector(a[i]), Vector(a[i + 1]), Vector(b[i]), Vector(b[i + 1])
        n = max(1, round(max((B0 - A0).length, (B1 - A1).length) / w))
        for j in range(n):
            q = [A0.lerp(B0, j / n), A1.lerp(B1, j / n), A1.lerp(B1, (j + 1) / n), A0.lerp(B0, (j + 1) / n)]
            if (q[0] - q[1]).length < 1e-3:
                q = [q[0], q[2], q[3]]
            elif (q[2] - q[3]).length < 1e-3:
                q = q[:3]
            m = nrm if not callable(nrm) else nrm(i)
            lead_cell(g, q, i + col0, tint, m, smooth, shade)


def lead_roof(g, pts, tint, nrm, w=1.15, l=2.2, shade=1.0):
    """Planar convex lead roof: u along the first edge, seams running up the slope."""
    P = [Vector(p) for p in pts]
    u = (P[1] - P[0]).normalized()
    n = Vector(kit_lib.newell(pts)).normalized()
    v = n.cross(u)
    uv = [((p - P[0]).dot(u), (p - P[0]).dot(v)) for p in P]
    tex_poly(g, pts, uv, ("lead", w * 2, tint), nrm, shade)


def hip_roof(g, x0, x1, y0, y1, z, h, over, tint, soffit="wood_dark", fascia="trim", ft=0.22):
    """Low lead hip roof with a fascia and a soffit. Returns the ridge centre."""
    X0, X1, Y0, Y1 = x0 - over, x1 + over, y0 - over, y1 + over
    w, d = X1 - X0, Y1 - Y0
    zt = z + ft
    if w >= d:
        r0, r1 = (X0 + d / 2, (Y0 + Y1) / 2, zt + h), (X1 - d / 2, (Y0 + Y1) / 2, zt + h)
        faces = [[(X0, Y0, zt), (X1, Y0, zt), r1, r0], [(X1, Y1, zt), (X0, Y1, zt), r0, r1], [(X0, Y1, zt), (X0, Y0, zt), r0],
                 [(X1, Y0, zt), (X1, Y1, zt), r1]]
    else:
        r0, r1 = ((X0 + X1) / 2, Y0 + w / 2, zt + h), ((X0 + X1) / 2, Y1 - w / 2, zt + h)
        faces = [[(X1, Y0, zt), (X1, Y1, zt), r1, r0], [(X0, Y1, zt), (X0, Y0, zt), r0, r1], [(X0, Y0, zt), (X1, Y0, zt), r0],
                 [(X1, Y1, zt), (X0, Y1, zt), r1]]
    for i, f in enumerate(faces):
        f = [p for k, p in enumerate(f) if k == 0 or (Vector(p) - Vector(f[k - 1])).length > 1e-3]
        lead_roof(g, f, tint, (0, 0, 1))
    ring = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    for F, L in edges(ring):
        g.face([F.p(0, z, 0), F.p(L, z, 0), F.p(L, zt, 0), F.p(0, zt, 0)], fascia, tuple(F.n))
    if soffit:
        g.face([(x, y, z) for x, y in ring], soffit, (0, 0, -1), None, 0.75)
    return ((r0[0] + r1[0]) / 2, (r0[1] + r1[1]) / 2, zt + h)


def blob(g, F, a, z, o, ra, rz, ro, seg, rings, sw, shade=1.0):
    """Ellipsoid ornament on a wall frame (its front half; seg = segments of the half)."""
    c = Vector(F.p(a, z, o))
    P = lambda i, j: tuple(c + F.u * (ra * math.sin(math.pi * j / rings) * math.cos(math.pi * i / seg)) + F.n * (ro * math.sin(math.pi * j / rings) * math.sin(math.pi * i / seg))
                           - UP * (rz * math.cos(math.pi * j / rings)))
    for j in range(rings):
        for i in range(seg):
            pts = [P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)]
            if j == 0:
                pts = [pts[0], pts[2], pts[3]]
            elif j == rings - 1:
                pts = pts[:3]
            fc = sum((Vector(p) for p in pts), Vector()) / len(pts)
            g.face(pts, sw, tuple(fc - c), None, shade, True)


# ---------------------------------------------------------------- arches and openings
def arch_pts(w, zs, rise, seg=8, kind="round"):
    """Arch curve from the right springing (+w/2, zs) to the left one. round = half ellipse; pointed = two arcs."""
    r = w / 2
    if rise <= 0:
        return [(r, zs), (-r, zs)]
    if kind == "pointed":
        h = max(rise, 1.2 * r)                  # two arcs only meet in a point above half the width: flatter ones are squashed
        R = (r * r + h * h) / (2 * r)
        th = math.asin(min(1.0, h / R))
        half = [(r - R + R * math.cos(th * i / (seg // 2)), zs + rise / h * R * math.sin(th * i / (seg // 2))) for i in range(seg // 2 + 1)]
        return half + [(-a, z) for a, z in half[-2::-1]]
    return [(r * math.cos(math.pi * i / seg), zs + rise * math.sin(math.pi * i / seg)) for i in range(seg + 1)]


class Op:
    """A wall opening: centre a, width w, sill z0, springing zs, rise (0 = flat lintel)."""

    def __init__(s, a, w, z0, zs, rise=None, kind="round", seg=8, back=None):
        s.a, s.w, s.z0, s.zs, s.kind, s.seg, s.back = a, w, z0, zs, kind, seg, back
        s.rise = w / 2 if rise is None else rise
        s.top = zs + s.rise

    def curve(s, grow=0.0):
        k = (s.w / 2 + grow) / (s.w / 2)
        return [(s.a + x * k, s.zs + (z - s.zs) * (s.rise + grow) / s.rise if s.rise > 0 else z + grow) for x, z in arch_pts(s.w, s.zs, s.rise, s.seg, s.kind)]

    def outline(s, grow=0.0):
        """Closed polygon (viewer's side counter-clockwise)."""
        return [(s.a - s.w / 2 - grow, s.z0), (s.a + s.w / 2 + grow, s.z0)] + s.curve(grow)


def wall_open(g, F, a0, a1, z0, z1, o, ops, mat, depth=0.45, rev="trim", rev_shade=0.8, shade=1.0, au=0.0):
    """Wall rectangle with real openings: each gets its reveal (depth) and op.back(g, F, op, o - depth)."""
    cur = a0
    P = lambda a, z, q=0.0: F.p(a, z, o - q)
    for op in sorted(ops, key=lambda q: q.a):
        L, R = op.a - op.w / 2, op.a + op.w / 2
        rect(g, F, cur, L, z0, z1, o, mat, shade, au)
        rect(g, F, L, R, z0, op.z0, o, mat, shade, au)
        c = op.curve()
        if op.rise > 0:
            for (x0, h0), (x1, h1) in zip(c, c[1:]):
                paint(g, [P(x1, h1), P(x0, h0), P(x0, z1), P(x1, z1)], [(x1 + au, h1), (x0 + au, h0), (x0 + au, z1), (x1 + au, z1)], mat,
                      tuple(F.n), shade)
        else:
            rect(g, F, L, R, op.zs, z1, o, mat, shade, au)
        if depth is None:                                                 # the far side of a thin arcade: no reveal of its own
            cur = R
            continue
        loop = [(R, op.z0)] + c + [(L, op.z0)]
        cx, cz = op.a, (op.z0 + op.top) / 2
        for (x0, h0), (x1, h1) in zip(loop, loop[1:]):
            m = F.u * (cx - (x0 + x1) / 2) + UP * (cz - (h0 + h1) / 2)
            if abs(x0 - x1) < 1e-6:
                m = F.u * (cx - x0)
            g.face([P(x0, h0), P(x1, h1), P(x1, h1, depth), P(x0, h0, depth)], rev, tuple(m), None, rev_shade)
        if op.z0 < op.zs - 1e-3 and (op.z0 > z0 + 1e-3 or op.z0 > 0):      # an arcade above its columns has no sill
            g.face([P(L, op.z0), P(R, op.z0), P(R, op.z0, depth), P(L, op.z0, depth)], rev, (0, 0, 1), None, 1.0)
        if op.back:
            op.back(g, F, op, o - depth)
        cur = R
    rect(g, F, cur, a1, z0, z1, o, mat, shade, au)


def fill(g, F, op, o, sw, shade=1.0, grow=0.0):
    """Solid face the shape of an opening. Set behind the end of the reveal it needs some grow, or its rim is a slit."""
    pts = [(a, z - (grow if i < 2 else 0.0)) for i, (a, z) in enumerate(op.outline(grow))]
    g.face([F.p(a, z, o) for a, z in pts], sw, tuple(F.n), None, shade)


def glazed(name, shade=1.0, dark="glass", dshade=0.5):
    """Opening back: a solid dark face with the atlas window in front of it."""
    def back(g, F, op, o):
        fill(g, F, op, o - 0.05, dark, dshade, 0.1)
        img(g, F, name, op.a, op.z0, op.w, op.top - op.z0, o, shade)
    return back


def dark(sw="wood_dark", shade=0.5):
    return lambda g, F, op, o: fill(g, F, op, o, sw, shade)


def arch_ring(g, F, op, t, o0, o1, sw, shade=1.0, legs=True, inner=True, grow=0.0, outer=True):
    """Moulded surround of an opening: t wide, from o0 to o1 off the wall."""
    ci, cu = op.curve(grow), op.curve(grow + t)
    if legs:
        ci = [(op.a + op.w / 2 + grow, op.z0)] + ci + [(op.a - op.w / 2 - grow, op.z0)]
        cu = [(op.a + op.w / 2 + grow + t, op.z0)] + cu + [(op.a - op.w / 2 - grow - t, op.z0)]
    for k in range(len(ci) - 1):
        i0, i1, u0, u1 = ci[k], ci[k + 1], cu[k], cu[k + 1]
        g.face([F.p(*i0, o1), F.p(*u0, o1), F.p(*u1, o1), F.p(*i1, o1)], sw, tuple(F.n), None, shade)
        m = F.u * ((u0[0] + u1[0]) / 2 - op.a) + UP * max(0.0, (u0[1] + u1[1]) / 2 - op.zs)
        if outer:
            g.face([F.p(*u0, o0), F.p(*u1, o0), F.p(*u1, o1), F.p(*u0, o1)], sw, tuple(m), None, shade * 0.95)
        if inner:
            g.face([F.p(*i0, o0), F.p(*i1, o0), F.p(*i1, o1), F.p(*i0, o1)], sw, tuple(-m), None, shade * 0.7)


def window(g, F, a, w, z0, z1, o, name="win_nus", t=0.17, p=0.13, sw="trim", sill=True, rise=None, kind="round", seg=5, shade=1.0,
           hood=None, lite=False):
    """Window applied to a wall: projecting moulded frame, atlas glazing, sill. lite = frame without side faces."""
    r = (w / 2 if rise is None else rise)
    if r > 0:
        op = Op(a, w, z0, z1 - r, r, kind, seg)
        if lite:
            g.face([F.p(x, z, o + 0.05) for x, z in Op(a, w + 2 * t, z0 - t * 0.6, z1 - r, r + t, kind, seg).outline()], sw, tuple(F.n), None, shade)
            img(g, F, name, a, z0, w, z1 - z0, o + 0.085)
        else:
            arch_ring(g, F, op, t, o, o + p, sw, shade, inner=False)
            img(g, F, name, a, z0, w, z1 - z0, o + 0.035)
    else:
        obox(g, F, a - w / 2 - t, a + w / 2 + t, z0 - (0.0 if sill else t), z1 + t, o, o + p * 0.6, sw, shade=shade, skip=("back", "bottom"))
        img(g, F, name, a, z0, w, z1 - z0, o + p * 0.6 + 0.03)
    if sill and not lite:
        obox(g, F, a - w / 2 - t - 0.06, a + w / 2 + t + 0.06, z0 - 0.16, z0, o, o + p + 0.07, sw, shade=shade, skip=("back", "left", "right"))
    if hood:
        obox(g, F, a - w / 2 - t - 0.1, a + w / 2 + t + 0.1, z1 + t + 0.02, z1 + t + 0.02 + hood, o, o + p + 0.14, sw, shade=shade, skip=("back",))


def column(g, x, y, z0, z1, r, sw, seg=5, shade=1.0, base=False):
    """Column with a flared capital (and base)."""
    h = min(0.55, (z1 - z0) * 0.13)
    foot = [(r * 1.5, z0), (r, z0 + 0.24)] if base else [(r * 1.08, z0)]
    lathe(g, x, y, foot + [(r * 0.9, z1 - h), (r * 1.7, z1)], seg, sw, True, shade)


# ---------------------------------------------------------------- gilding
def crescent(g, x, y, z, r, u):
    """Upright crescent open to the top, in the plane of u."""
    c = Vector((x, y, z))
    uu = Vector((u[0], u[1], 0.0)).normalized()
    n = uu.cross(UP)
    T = [math.radians(a) for a in range(-225, 46, 45)]
    outer = [c + uu * math.cos(t) * r + UP * math.sin(t) * r for t in T]
    inner = [c + UP * 0.24 * r + uu * math.cos(t) * 0.74 * r + UP * math.sin(t) * 0.74 * r for t in T]
    d = n * 0.05
    for i in range(len(T) - 1):
        q = [outer[i], outer[i + 1], inner[i + 1], inner[i]]
        g.face([tuple(p + d) for p in q], GOLD, tuple(n))
        g.face([tuple(p - d) for p in q], GOLD, tuple(-n))
        g.face([tuple(outer[i] - d), tuple(outer[i + 1] - d), tuple(outer[i + 1] + d), tuple(outer[i] + d)], GOLD,
               tuple((outer[i] + outer[i + 1]) / 2 - c), None, 0.85)


def alem(g, x, y, z, s=1.0, u=(1.0, 0.0), seg=8, bell=True):
    """Gilded finial with its crescent: bell foot, three diminishing balls. Height about 3.4 s."""
    pr = [(0.42, 0.0), (0.30, 0.16), (0.12, 0.42), (0.10, 0.6)] if bell else [(0.10, 0.0), (0.09, 0.5)]
    pr += [(0.33, 0.95), (0.08, 1.3), (0.23, 1.58), (0.06, 1.86), (0.15, 2.04), (0.045, 2.24), (0.0, 2.52)]
    lathe(g, x, y, [(r * s, z + h * s) for r, h in pr], seg, GOLD, True)
    crescent(g, x, y, z + 2.9 * s, 0.42 * s, u)


def finial(g, x, y, z, s=1.0, sw=GOLD, seg=5, double=False):
    """Gilded ball and tip, 1.0 s high; double = the two-ball kind of Nusretiye's drum."""
    pr = ((0.25, 0.2), (0.06, 0.5), (0.15, 0.68), (0.0, 1.05)) if double else ((0.10, 0.0), (0.24, 0.32), (0.07, 0.62), (0.0, 1.0))
    lathe(g, x, y, [(r * s, z + h * s) for r, h in pr], 4 if double else seg, sw, True)


# ---------------------------------------------------------------- trees and small dressing
def leaves(g, pts, nrm, col, e=0, k=0.62):
    """Triangle with the kit trees' foliage picture (M_kit u 0.75-1, v 0.375-0.5); k = how far it reaches from the
    dense middle of the picture into its ragged rim."""
    uv = [((0.876 + k * u, 0.443 + k * v)) for u, v in ((-0.115, -0.056), (0.115, -0.056), (0.0, 0.052))]
    uv = [uv[(e + s) % 3] for s in range(3)]
    if (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[2]) - Vector(pts[0])).dot(Vector(nrm)) < 0:
        pts, uv, col = pts[::-1], uv[::-1], col[::-1]
    g._push([tuple(p) for p in pts], uv, col, 0, True)


def poplar(g, x, y, h, r, seed=0, n=8, m=7, tone=(1.0, 1.0, 1.0)):
    """Tall Lombardy poplar (they flank Nusretiye in every photo): tapering column of upswept leaf clumps, each ring
    turned against the one below so the outline stays ragged."""
    lathe(g, x, y, [(0.22, -0.3), (0.16, 2.2)], 4, "wood_mid", True, 0.8)
    rows = []
    for j in range(m + 1):
        t = j / m
        w = r * (0.55 + 1.6 * t if t < 0.28 else 1.0 - 0.86 * ((t - 0.28) / 0.72) ** 1.5)
        rows.append([])
        for i in range(n):
            a = TAU * (i + 0.5 * (j % 2)) / n
            k = 1.0 + 0.17 * math.sin(seed * 2.1 + j * 2.7 + i * 2.4) + (0.1 if (i + j) % 2 else -0.08)
            rows[-1].append((x + w * k * math.cos(a), y + w * k * math.sin(a), 1.3 + (h - 1.9) * t + 0.22 * math.sin(i * 2.9 + j + seed)))
    for j in range(m):
        A, C = rows[j], rows[j + 1]
        for i in range(n):
            k = (i + 1) % n
            tri = ((A[i], A[k], C[i]), (A[k], C[k], C[i])) if j % 2 == 0 else ((A[i], A[k], C[k]), (A[i], C[k], C[i]))
            for q, pts in enumerate(tri):
                c = [sum(p[e] for p in pts) / 3 for e in range(3)]
                v = 0.60 + 0.24 * j / m + (0.09 if q else -0.03) + 0.06 * math.sin(i * 1.9 + j * 3.1)
                leaves(g, pts, (c[0] - x, c[1] - y, 0.25), [(v * 0.96 * tone[0], v * tone[1], v * 0.86 * tone[2], 1.0)] * 3, i + q)
    top = (x, y, h)
    for i in range(n):
        p, q = rows[-1][i], rows[-1][(i + 1) % n]
        g.face([p, q, top], "plant_dark", ((p[0] + q[0]) / 2 - x, (p[1] + q[1]) / 2 - y, 0.5), None, tone, True)


def cypress(g, x, y, h, seed=0):
    """Graveyard cypress: the poplar's leaf column, slimmer and darker."""
    poplar(g, x, y, h, 0.78, seed, 6, 4, (0.62, 0.70, 0.80))


def plane_tree(g, x, y, h, r, seed=0):
    """Old plane tree with a broad crown: flecked pale trunk forking into three limbs, seven overlapping leaf masses,
    darker underneath."""
    bark = (1.15, 1.05, 0.92)
    lathe(g, x, y, [(0.055 * h, -0.4), (0.034 * h, 0.12 * h), (0.028 * h, 0.40 * h)], 6, "wood_light", True, bark)
    top = Vector((x, y, 0.36 * h))
    for k in range(3):
        t = seed + TAU * k / 3
        g.beam(tuple(top), (x + 0.5 * r * math.cos(t), y + 0.5 * r * math.sin(t), 0.62 * h), 0.024 * h, 0.024 * h, "wood_light")
    phi = (1 + 5 ** 0.5) / 2
    V = [Vector(v).normalized() for v in ((-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0), (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi),
                                          (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1))]
    T = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6),
         (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    masses = [(0.0, 0.0, 0.80, 0.52, 0.20)]
    masses += [(0.56 * math.cos(seed + 1.05 * k), 0.56 * math.sin(seed + 1.05 * k), 0.60 + 0.09 * (k % 2), 0.46 + 0.05 * math.sin(2.1 * k + seed), 0.17) for k in range(6)]
    for q, (mx, my, mz, mr, mh) in enumerate(masses):
        c = Vector((x + mx * r, y + my * r, mz * h))
        rot = seed * 1.7 + q * 1.3
        cs, sn = math.cos(rot), math.sin(rot)
        P = []
        for i, v in enumerate(V):
            k = 1.0 + 0.16 * math.sin(i * 2.4 + q * 1.9 + seed)
            P.append(c + Vector(((v.x * cs - v.y * sn) * mr * r * k, (v.x * sn + v.y * cs) * mr * r * k, v.z * mh * h * k)))
        for e, (i, j, k) in enumerate(T):
            pts = [tuple(P[i]), tuple(P[j]), tuple(P[k])]
            col = []
            for p in pts:
                lit = min(1.0, max(0.0, (p[2] - 0.42 * h) / (0.55 * h)))
                w = 0.50 + 0.46 * lit + 0.05 * math.sin(e * 1.7 + q)
                col.append((w * 0.96, w, w * 0.86, 1.0))
            leaves(g, pts, sum((Vector(p) for p in pts), Vector()) / 3 - c, col, e, 0.85)


def street_lamp(g, x, y, h=4.0, white=True):
    """The square's white cast-iron lamp: banded post, glass lantern with a crown."""
    c = "white" if white else "metal"
    lathe(g, x, y, [(0.2, -0.2), (0.08, 0.8), (0.05, h - 0.12), (0.16, h)], 4, c, True, 0.92)
    lathe(g, x, y, [(0.15, h), (0.23, h + 0.5)], 4, "lamp", False)
    lathe(g, x, y, [(0.2, h + 0.49), (0.31, h + 0.5), (0.0, h + 0.95)], 4, c, False, 0.95)


def bench(g, x, y, rot):
    """Slatted bench on iron legs; its back towards local -y of rot."""
    u = (math.cos(rot), math.sin(rot))
    n = (-u[1], u[0])
    rbox(g, (x, y), u, 0.9, 0.225, 0.38, 0.47, "wood_light", 1.0)
    rbox(g, (x - n[0] * 0.27, y - n[1] * 0.27), u, 0.9, 0.025, 0.62, 0.9, "wood_light", 0.95)
    q = lambda a, b, z: (x + u[0] * a + n[0] * b, y + u[1] * a + n[1] * b, z)
    for s in (-0.72, 0.72):                         # cast-iron side plates
        for d in (-1, 1):
            for b0, b1, z0, z1 in ((-0.26, 0.22, -0.1, 0.40), (-0.30, -0.22, 0.40, 0.88)):
                a = s + 0.035 * d
                g.face([q(a, b0, z0), q(a, b1, z0), q(a, b1, z1), q(a, b0, z1)], "metal", (u[0] * d, u[1] * d, 0))


def railing_run(g, p0, p1, z0, h, tile=1.7, shade=1.0, two_sided=True, name="railing"):
    """Cut-out railing between two local points."""
    p0, p1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    n = max(1, round((p1 - p0).length / tile))
    for i in range(n):
        a, b = p0.lerp(p1, i / n), p0.lerp(p1, (i + 1) / n)
        lm_lib.lm_quad(g, [(a.x, a.y, z0), (b.x, b.y, z0), (b.x, b.y, z0 + h), (a.x, a.y, z0 + h)], SLOT, RECTS[name], shade, two_sided)


def octagon(cx, cy, r, rot=math.pi / 8, n=8):
    return [(cx + r * math.cos(rot + TAU * i / n), cy + r * math.sin(rot + TAU * i / n)) for i in range(n)]


# ---------------------------------------------------------------- ground
def load_ground():
    path = os.path.join(HERE, "context.blend")
    names = ("city_land", "city_sidewalk", "city_courtyards", "city_road")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in names]
    trees = []
    for ob in dst.objects:
        mw = ob.matrix_world
        trees.append(BVHTree.FromPolygons([mw @ v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]))
    return trees


TREES = load_ground()
_gz = {}


def gz(x, y):
    """Height of the city ground at a world point."""
    key = (round(x, 2), round(y, 2))
    if key not in _gz:
        hits = [h[0].z for h in (t.ray_cast(Vector((x, y, 200.0)), Vector((0, 0, -1))) for t in TREES) if h[0] is not None]
        _gz[key] = max(hits) if hits else 0.0
    return _gz[key]


class Place:
    """Local frame: origin (x, y), yaw of local +x."""

    def __init__(s, origin, yaw, at=(0.0, 0.0)):
        s.o = origin
        s.ex = (math.cos(yaw), math.sin(yaw))
        s.ey = (-math.sin(yaw), math.cos(yaw))
        s.z = gz(*s.w(*at))

    def w(s, lx, ly):
        return (s.o[0] + s.ex[0] * lx + s.ey[0] * ly, s.o[1] + s.ex[1] * lx + s.ey[1] * ly)

    def l(s, x, y):
        dx, dy = x - s.o[0], y - s.o[1]
        return (dx * s.ex[0] + dy * s.ex[1], dx * s.ey[0] + dy * s.ey[1])

    def wz(s, lx, ly):
        return gz(*s.w(lx, ly))


def level(g, P, build, at):
    """For builders merged with follow=True: `build` draws on one height, the ground's at `at`, instead of riding it."""
    sub = B(g.foot, g.under, g.top, g.base, g.tints)
    build(sub)
    z = P.wz(*at)
    g.merge(sub, lambda v: Vector((v.x, v.y, v.z + z - P.wz(v.x, v.y))))


def put(world, local, P, follow=False):
    """Merge a local builder into a world builder. follow: every vertex rides the ground, else one height (P.z)."""
    if follow:
        def fn(v):
            X, Y = P.w(v.x, v.y)
            return Vector((X, Y, v.z + gz(X, Y)))
    else:
        def fn(v):
            X, Y = P.w(v.x, v.y)
            return Vector((X, Y, v.z + P.z))
    world.merge(local, fn)


def clip_convex(poly, clip):
    """Convex polygon ∩ convex counter-clockwise polygon (plan)."""
    out = list(poly)
    n = len(clip)
    for i in range(n):
        a, b = clip[i], clip[(i + 1) % n]
        side = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        res = []
        for k in range(len(out)):
            p, q = out[k], out[(k + 1) % len(out)]
            sp, sq = side(p), side(q)
            if sp >= -1e-9:
                res.append(p)
            if (sp > 1e-9 and sq < -1e-9) or (sp < -1e-9 and sq > 1e-9):
                t = sp / (sp - sq)
                res.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        out = res
        if len(out) < 3:
            return []
    return out


def pave(g, P, ring, mat, lift=0.055, holes=(), shade=1.0, flat_tol=0.02):
    """Paving draped over the city ground: the tile grid of `mat` clipped by a convex counter-clockwise ring (local to P).
    Cells whose ground bulges above their own plane are split. holes: convex rings left out where a cell lies fully
    inside. Vertices are local plan, height above the ground (merge with follow=True)."""
    name, size, tint = mat
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]

    def inside(p, c):
        return all((c[(i + 1) % len(c)][0] - c[i][0]) * (p[1] - c[i][1]) - (c[(i + 1) % len(c)][1] - c[i][1]) * (p[0] - c[i][0]) >= -1e-6 for i in range(len(c)))

    def cell(x0, y0, s, depth):
        sq = [(x0, y0), (x0 + s, y0), (x0 + s, y0 + s), (x0, y0 + s)]
        poly = clip_convex(sq, ring)
        if len(poly) < 3 or any(all(inside(p, h) for p in poly) for h in holes):
            return
        if depth < 2:
            zc = [P.wz(*q) for q in sq]
            worst = 0.0
            for i in range(5):
                for j in range(5):
                    a, b = i / 4, j / 4
                    z = P.wz(x0 + a * s, y0 + b * s)
                    # both triangulations of the quad: the rendered plane is at least the lower one
                    t1 = zc[0] + (zc[1] - zc[0]) * a + (zc[2] - zc[1]) * b if a >= b else zc[0] + (zc[2] - zc[3]) * a + (zc[3] - zc[0]) * b
                    t2 = zc[0] + (zc[1] - zc[0]) * a + (zc[3] - zc[0]) * b if a + b <= 1 else zc[2] + (zc[3] - zc[2]) * (1 - a) + (zc[1] - zc[2]) * (1 - b)
                    worst = max(worst, z - min(t1, t2))
            if worst > flat_tol:
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    cell(x0 + a * s / 2, y0 + b * s / 2, s / 2, depth + 1)
                return
        tex_poly(g, [(*p, lift) for p in poly], poly, mat, (0, 0, 1), shade)
    for i in range(math.floor(min(xs) / size), math.ceil(max(xs) / size)):
        for j in range(math.floor(min(ys) / size), math.ceil(max(ys) / size)):
            cell(i * size, j * size, size, 0)


# ---------------------------------------------------------------- collision (world)
class Cols:
    def __init__(s, P):
        s.c, s.P = lm_lib.Col(), P

    def box(s, cx, cy, hx, hy, z1, rot=0.0, z0=-1.0, follow=False):
        """Local box from under its lowest corner to z1 above P's ground (follow: above its own highest corner)."""
        u = (math.cos(rot), math.sin(rot))
        n = (-u[1], u[0])
        ring = [s.P.w(cx + u[0] * a + n[0] * b, cy + u[1] * a + n[1] * b) for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        zs = [gz(*p) for p in ring]
        s.c.prism(ring, min(zs + [s.P.z]) + z0, (max(zs) if follow else s.P.z) + z1)

    def poly(s, pts, z1, z0=-1.0, inset=0.015, follow=False):
        """Convex local polygon split into pieces of at most four corners, each shrunk a little so none share vertices."""
        ring = [s.P.w(*p) for p in pts]
        zs = [gz(*p) for p in ring]
        i = 1
        while i < len(ring) - 1:
            j = min(i + 2, len(ring) - 1)
            piece = [ring[0]] + ring[i:j + 1]
            cx, cy = sum(p[0] for p in piece) / len(piece), sum(p[1] for p in piece) / len(piece)
            s.c.prism([(p[0] + (cx - p[0]) * inset, p[1] + (cy - p[1]) * inset) for p in piece], min(zs + [s.P.z]) + z0,
                      (max(zs) if follow else s.P.z) + z1)
            i = j

    def mesh(s, name):
        return s.c.mesh(name)
