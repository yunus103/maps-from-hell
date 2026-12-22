# House building blocks for the galata group: textured walls cut from the kit's ground tiles (an atlas cannot repeat, so
# a wall is clipped into tile cells), facades with recessed windows, and stamps of kit modules (kit.blend, read-only).
import math
import os

import bpy

import lm_lib
from gl_geo import B, lerp, mul
from kit_lib import TILES, card_uv, dot, newell, tile_uv

GLASS = (0.62, 0.7, 0.85)      # pulls the kit's glass swatch down to the map's dark navy


def clip_half(poly, axis, v, keep_less):
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        a, c = p[axis] - v, q[axis] - v
        if not keep_less:
            a, c = -a, -c
        if a <= 1e-9:
            out.append(p)
        if (a < -1e-9 and c > 1e-9) or (a > 1e-9 and c < -1e-9):
            t = a / (a - c)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def tiled(b, P, poly, tile, metres, nrm, col, off=(0.0, 0.0), smooth=False):
    """Convex polygon [(a, c)] in metres, mapped to 3D by P(a, c), covered with a kit ground tile repeating every
    `metres`. col = rgb or a function (a, c) -> rgb. On walls the setts of "cobble" are laid lying."""
    lying = tile == "cobble" and abs(nrm[2]) < 0.5
    fn = col if callable(col) else (lambda a, c: col)
    a0, a1 = min(p[0] for p in poly), max(p[0] for p in poly)
    c0, c1 = min(p[1] for p in poly), max(p[1] for p in poly)
    for i in range(math.floor((a0 - off[0]) / metres + 1e-6), math.ceil((a1 - off[0]) / metres - 1e-6)):
        for j in range(math.floor((c0 - off[1]) / metres + 1e-6), math.ceil((c1 - off[1]) / metres - 1e-6)):
            x0, y0 = off[0] + i * metres, off[1] + j * metres
            q = clip_half(clip_half(clip_half(clip_half(poly, 0, x0, False), 0, x0 + metres, True), 1, y0, False), 1, y0 + metres, True)
            q = [p for k, p in enumerate(q) if abs(p[0] - q[k - 1][0]) + abs(p[1] - q[k - 1][1]) > 1e-6]
            if len(q) < 3:
                continue
            pts = [tuple(P(*p)) for p in q]
            uv = [tile_uv(tile, *((p[1] - y0) / metres, (p[0] - x0) / metres)[::1 if lying else -1]) for p in q]
            cols = [tuple(fn(*p)) + (1.0,) for p in q]
            if dot(newell(pts), nrm) < 0:
                pts, uv, cols = pts[::-1], uv[::-1], cols[::-1]
            b.g._push(pts, uv, cols, 0, smooth)


class Face:
    """A vertical wall plane: l metres along u from o, d metres out along n, absolute z."""

    def __init__(s, o, u, n):
        s.o, s.u, s.n = o, u, n
        s.n3 = (n[0], n[1], 0.0)

    def p(s, l, d, z):
        return (s.o[0] + s.u[0] * l + s.n[0] * d, s.o[1] + s.u[1] * l + s.n[1] * d, z)

    def quad(s, b, l0, l1, z0, z1, d, sw, zr, col):
        b.face([s.p(l0, d, z0), s.p(l1, d, z0), s.p(l1, d, z1), s.p(l0, d, z1)], sw, s.n3, zr, col)

    def box(s, b, l0, l1, z0, z1, d0, d1, sw, zr, col, top=True, bottom=True, ends=True, under=0.7):
        """Box standing proud of the wall from d0 to d1 (no back face)."""
        s.quad(b, l0, l1, z0, z1, d1, sw, zr, col)
        if top:
            b.face([s.p(l0, d0, z1), s.p(l1, d0, z1), s.p(l1, d1, z1), s.p(l0, d1, z1)], sw, (0, 0, 1), zr, mul(col, 1.05))
        if bottom:
            b.face([s.p(l0, d0, z0), s.p(l1, d0, z0), s.p(l1, d1, z0), s.p(l0, d1, z0)], sw, (0, 0, -1), zr, mul(col, under))
        if ends:
            for l, sg in ((l0, -1), (l1, 1)):
                b.face([s.p(l, d0, z0), s.p(l, d1, z0), s.p(l, d1, z1), s.p(l, d0, z1)], sw,
                       (s.u[0] * sg, s.u[1] * sg, 0.0), zr, mul(col, 0.88))


def window(b, F, l0, l1, z0, z1, depth=0.22, trim="trim", tcol=(1, 1, 1), rcol=(0.8, 0.76, 0.7), lit=None, hood=True,
           grille=False, shutters=None, bars=True, surround=0.12):
    """Recess (reveals + glass + cross bars) with a proud surround and sill. The wall leaves the hole."""
    zr = (z0 - 0.2, z1 + 0.2)
    lm, w = (l0 + l1) / 2, l1 - l0
    for l, sg in ((l0, 1), (l1, -1)):
        b.face([F.p(l, 0, z0), F.p(l, -depth, z0), F.p(l, -depth, z1), F.p(l, 0, z1)], trim, (F.u[0] * sg, F.u[1] * sg, 0.0), zr, mul(rcol, 0.8))
    b.face([F.p(l0, 0, z1), F.p(l1, 0, z1), F.p(l1, -depth, z1), F.p(l0, -depth, z1)], trim, (0, 0, -1), zr, mul(rcol, 0.55))
    b.face([F.p(l0, 0, z0), F.p(l1, 0, z0), F.p(l1, -depth, z0), F.p(l0, -depth, z0)], trim, (0, 0, 1), zr, rcol)
    F.quad(b, l0, l1, z0, z1, -depth, lit or "glass", (z0 - 0.1, z0 + 2.2 * (z1 - z0)), (1, 1, 1) if lit else GLASS)
    if bars:
        F.quad(b, lm - 0.035, lm + 0.035, z0, z1, -depth + 0.03, trim, zr, tcol)
        zc = z0 + (z1 - z0) * 0.66
        F.quad(b, l0, l1, zc - 0.03, zc + 0.03, -depth + 0.035, trim, zr, tcol)
    if surround:
        s = surround
        for a, c, y0, y1 in ((l0 - s, l0, z0, z1 + s), (l1, l1 + s, z0, z1 + s), (l0, l1, z1, z1 + s)):
            F.quad(b, a, c, y0, y1, 0.04, trim, zr, tcol)
        for l, sg in ((l0 - s, -1), (l1 + s, 1)):
            b.face([F.p(l, 0, z0), F.p(l, 0.04, z0), F.p(l, 0.04, z1 + s), F.p(l, 0, z1 + s)], trim, (F.u[0] * sg, F.u[1] * sg, 0.0), zr, mul(tcol, 0.8))
    F.box(b, l0 - 0.2, l1 + 0.2, z0 - 0.12, z0, 0, 0.16, trim, zr, tcol)
    if hood:
        F.box(b, l0 - 0.24, l1 + 0.24, z1 + 0.16, z1 + 0.3, 0, 0.2, trim, zr, tcol)
    if grille:
        n = max(3, int(w / 0.22))
        for k in range(1, n):
            l = l0 + w * k / n
            F.quad(b, l - 0.02, l + 0.02, z0, z1, -0.04, "black", None, (1, 1, 1))
        for t in (0.12, 0.5, 0.88):
            zz = z0 + (z1 - z0) * t
            F.quad(b, l0, l1, zz - 0.02, zz + 0.02, -0.03, "black", None, (1, 1, 1))
    if shutters:
        for a, c in ((l0 - 0.06 - w * 0.48, l0 - 0.06), (l1 + 0.06, l1 + 0.06 + w * 0.48)):
            F.box(b, a, c, z0, z1, 0.0, 0.07, shutters, zr, (1, 1, 1), bottom=False, top=False)


def wall(b, F, l0, l1, z0, z1, holes, paint):
    """Wall quads round rectangular holes [(l0, l1, z0, z1)]: z bands minus the holes, equal bands merged.
    paint(l0, l1, z0, z1) draws one rectangle."""
    zs = sorted({z0, z1, *(min(max(h[k], z0), z1) for h in holes for k in (2, 3))})
    open_ = {}
    for za, zb in zip(zs, zs[1:]):
        if zb - za < 1e-6:
            continue
        cut = sorted((h[0], h[1]) for h in holes if h[2] < zb - 1e-6 and h[3] > za + 1e-6)
        spans, a = [], l0
        for c0, c1 in cut:
            if c0 > a + 1e-6:
                spans.append((a, c0))
            a = max(a, c1)
        if a < l1 - 1e-6:
            spans.append((a, l1))
        for sp in [s for s in open_ if s not in spans]:
            paint(*sp, *open_.pop(sp))
        for sp in spans:
            open_[sp] = (open_[sp][0], zb) if sp in open_ else (za, zb)
    for sp, zz in open_.items():
        paint(*sp, *zz)


def plaster(b, F, sw, zr, col, foot=None):
    """paint function for wall(): a kit swatch, darker towards `foot` (z range over which the dirt fades)."""
    def shade(z):
        if not foot:
            return col
        t = min(1.0, max(0.0, (z - foot[0]) / (foot[1] - foot[0])))
        return mul(col, 0.72 + 0.28 * t)

    def paint(l0, l1, z0, z1):
        cuts = [z0] + ([foot[1]] if foot and z0 < foot[1] < z1 else []) + [z1]
        for a, c in zip(cuts, cuts[1:]):
            b.face([F.p(l0, 0, a), F.p(l1, 0, a), F.p(l1, 0, c), F.p(l0, 0, c)], sw, F.n3, zr, [shade(a), shade(a), shade(c), shade(c)])
    return paint


def masonry(b, F, tile, metres, col, foot=None, off=(0.0, 0.0)):
    """paint function for wall(): one of the kit's stone tiles."""
    def shade(l, z):
        if not foot:
            return col
        t = min(1.0, max(0.0, (z - foot[0]) / (foot[1] - foot[0])))
        return mul(col, 0.68 + 0.32 * t)

    def paint(l0, l1, z0, z1):
        tiled(b, lambda l, z: F.p(l, 0, z), [(l0, z0), (l1, z0), (l1, z1), (l0, z1)], tile, metres, F.n3, shade, off)
    return paint


def cards(b, c, w, h, card="bush", n=2, yaw=0.0, shade=1.0):
    """n crossed leaf cards standing on c, darker at the foot."""
    for i in range(n):
        th = yaw + math.pi * i / n
        r = (math.cos(th) * w / 2, math.sin(th) * w / 2)
        pts = [(c[0] - r[0], c[1] - r[1], c[2]), (c[0] + r[0], c[1] + r[1], c[2]),
               (c[0] + r[0], c[1] + r[1], c[2] + h), (c[0] - r[0], c[1] - r[1], c[2] + h)]
        leaf(b, pts, card, shade)


def leaf(b, pts, card="ivy", shade=1.0, lo=0.62):
    """One leaf card (bl, br, tr, tl). The game draws leaves double-sided, so one copy is enough."""
    lo_, hi = shade * lo, shade * 1.12
    cols = [(lo_, lo_, lo_, 1.0)] * 2 + [(hi, hi, hi * 0.92, 1.0)] * 2
    b.g._push([tuple(p) for p in pts], [card_uv(card, *f) for f in ((0, 0), (1, 0), (1, 1), (0, 1))], cols, 0, False)


# ---------------------------------------------------------------- kit modules
_KIT = {}


def kit_faces(name):
    if name not in _KIT:
        with bpy.data.libraries.load(os.path.join(lm_lib.KIT_DIR, "kit.blend"), link=False) as (src, dst):
            assert name in src.objects, name
            dst.objects = [name]
        ob = dst.objects[0]
        me = ob.data
        uv, ca = me.uv_layers[0].data, me.color_attributes["Col"]
        assert ca.domain == "CORNER", name
        out = []
        for p in me.polygons:
            out.append(([tuple(me.vertices[me.loops[i].vertex_index].co) for i in p.loop_indices],
                        [tuple(uv[i].uv) for i in p.loop_indices], [tuple(ca.data[i].color) for i in p.loop_indices],
                        p.material_index, p.use_smooth))
        slots = [m.name.split(".")[0] for m in me.materials]
        assert slots[:4] == ["M_kit", "M_signs", "M_shadow", "M_kit2"], (name, slots)
        bpy.data.objects.remove(ob)
        _KIT[name] = out
    return _KIT[name]


def no_foot(pts):
    """stamp keep: K_tree without its kerb plate and earth, which lie 5 mm apart (flicker)."""
    return max(q[2] for q in pts) > 0.05


def stamp(b, name, pos, rz=0.0, scale=1.0, tint=(1, 1, 1), skip=(), keep=None, grow=None):
    """Copies a kit module's faces into the builder. skip = material slots left out (2 = contact blobs)."""
    c, s = math.cos(rz) , math.sin(rz)
    sc = scale if isinstance(scale, tuple) else (scale,) * 3
    for pts, uv, col, slot, sm in kit_faces(name):
        if slot in skip or (keep and not keep(pts)):
            continue
        q = [(p[0] * sc[0], p[1] * sc[1], p[2] * sc[2]) for p in pts]
        if slot == 1:       # the kit's sign faces are 1 mm off their boards: 2 cm here, or they flicker
            n = newell(q)
            L = math.sqrt(dot(n, n))
            q = [tuple(p[i] + 0.02 * n[i] / L for i in range(3)) for p in q]
        b.g._push([(pos[0] + c * x - s * y, pos[1] + s * x + c * y, pos[2] + z) for x, y, z in q], list(uv),
                  [(r * tint[0], g * tint[1], bl * tint[2], a) for r, g, bl, a in col], slot, sm)
