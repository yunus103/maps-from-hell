# Building blocks of the square group's models (sq_kartal.py, sq_barbaros.py, sq_iskele.py, sq_vapur.py): a face
# builder with painted occlusion, seamless atlas textures split on their own tile grid, walls with real openings,
# mouldings swept around plans, arches, finials (same toolkit as the tophane group's tp_parts.py).
# A "mat" is a kit swatch name or (atlas tile, metres per tile, tint).
import json
import math
import os

from mathutils import Vector

import lm_lib
from lm_lib import G, kit_lib

Fr = kit_lib.Fr
HERE = os.path.dirname(os.path.abspath(__file__))
GROUP = "square"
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
            shade = tuple(a * b for a, b in zip(mul(shade, 1.0), s.tints[sw]))
        if sw in ("stone_light", "white"):      # undersides sit in the sky's shade: the warm bounce light turns them orange
            n = Vector(kit_lib.newell(pts)).normalized()
            if n.z * (-1 if nrm and n.dot(Vector(nrm)) < 0 else 1) < -0.4:
                shade = tuple(a * b for a, b in zip(mul(shade, 1.0), (0.62, 0.76, 0.95)))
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


def octagon(cx, cy, r):
    """Counter-clockwise octagon of circumradius r with flat sides towards the axes."""
    return [(cx + r * math.cos(math.pi * (k + 0.5) / 4), cy + r * math.sin(math.pi * (k + 0.5) / 4)) for k in range(8)]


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


def obox(g, F, a0, a1, z0, z1, o0, o1, sw, skip=("back", "bottom"), shade=1.0):
    g.fbox(F, a0, a1, z0, z1, o0, o1, sw, skip=skip, shade=shade)


def bx(g, x0, x1, y0, y1, z0, z1, sw, shade=1.0, skip=("bottom",)):
    g.box(x0, x1, y0, y1, z0, z1, sw, skip=skip, shade=shade)


def flat(g, ring, z, mat, shade=1.0, down=False):
    """Horizontal convex polygon."""
    paint(g, [(x, y, z) for x, y in ring], list(ring), mat, (0, 0, -1 if down else 1), shade)


def slab(g, ring, z0, z1, mat, top=None, shade=1.0):
    """Walls of a counter-clockwise ring + its top."""
    for F, L in edges(ring):
        rect(g, F, 0, L, z0, z1, 0.0, mat, shade)
    flat(g, ring, z1, top or mat, shade)


# ---------------------------------------------------------------- lathes and domes
def lathe(g, cx, cy, prof, seg, sw, smooth=True, shade=1.0, sec=None, a0=0.0, span=TAU, shades=None):
    """Turned profile [(r, z), ...] bottom to top. sec(theta) scales the radius (lobes, squares). shade per ring via
    shades[j]."""
    full = abs(span - TAU) < 1e-6
    n = seg if full else seg + 1
    th = [a0 + span * i / seg for i in range(n)]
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


def lead_roof(g, pts, tint, nrm, w=1.15, l=2.2, shade=1.0):
    """Planar convex lead roof: u along the first edge, seams running up the slope."""
    P = [Vector(p) for p in pts]
    u = (P[1] - P[0]).normalized()
    n = Vector(kit_lib.newell(pts)).normalized()
    v = n.cross(u)
    uv = [((p - P[0]).dot(u), (p - P[0]).dot(v)) for p in P]
    tex_poly(g, pts, uv, ("lead", w * 2, tint), nrm, shade)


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


# ---------------------------------------------------------------- gilding
def crescent(g, x, y, z, r, u):
    """Upright crescent open to the top, in the plane of u."""
    c = Vector((x, y, z))
    uu = Vector((u[0], u[1], 0.0)).normalized()
    n = uu.cross(UP)
    T = [math.radians(a) for a in range(-225, 46, 30)]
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
    pr = ((0.10, 0.0), (0.25, 0.27), (0.06, 0.5), (0.14, 0.66), (0.0, 1.0)) if double else ((0.10, 0.0), (0.24, 0.32), (0.07, 0.62), (0.0, 1.0))
    lathe(g, x, y, [(r * s, z + h * s) for r, h in pr], seg, sw, True)


# ---------------------------------------------------------------- trees and small dressing
