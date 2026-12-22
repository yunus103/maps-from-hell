# Beşiktaş İskelesi (1913, Ali Talat Bey), First National style. Local frame: x to the right of someone walking up to
# the portal, y towards the sea, z up from the pier deck; the portal wall stands at y = 2, the wings at y = 0.
import math

from mathutils import Vector

import sq_parts as T

ASH = ("ashlar", 2.6, (0.69, 0.715, 0.73))
ASH_D = ("ashlar", 2.6, (0.58, 0.60, 0.61))
WHITE = ("ashlar", 3.3, (0.97, 0.96, 0.93))
TILES = ("tiles", 2.3, (0.98, 0.93, 0.90))
WOOD = "wood_dark"
TINTS = {"wood_dark": (0.74, 0.82, 0.90), "stone_light": (0.86, 0.855, 0.83), "roof_dark": (0.95, 0.88, 0.85)}
XI, XO, YB = 6.8, 15.0, 13.0           # wings: inner and outer |x|, sea wall
ZW, ZC, ZT = 6.75, 8.15, 11.9          # eaves of the wings, the portal block, the towers
FX = T.Fr((0, 0, 0), (1, 0, 0))


class Keel(T.Op):
    """The flat keel arch of the portal, the curve of the atlas tile."""

    def curve(s, grow=0.0):
        n = 14
        out = []
        for i in range(n + 1):
            x = math.cos(math.pi * i / n)
            y = math.sin(math.pi * i / n) ** 0.92 * 0.93 + 0.07 * max(0.0, 1 - abs(x) / 0.42) ** 1.3
            out.append((s.a + x * (s.w / 2 + grow), s.zs + y * (s.rise + grow)))
        return out


def at_y(y):
    return T.Fr((0, y, 0), (1, 0, 0))


def side_frame(s, x):
    """Wall at local x facing +-x (s); a = y for s = 1, a = -y for s = -1."""
    return T.Fr((x, 0, 0), (0, s, 0))


def eave_roof(g, x0, x1, y0, y1, z, over, pitch, ribs=""):
    """Hipped pantile roof on a deep dark timber eave: boarded soffit, rafter ends under the sides named in `ribs`
    (n = towards the forecourt, e / w), fascia, ridge tiles."""
    X0, X1, Y0, Y1 = x0 - over, x1 + over, y0 - over, y1 + over
    w, d = X1 - X0, Y1 - Y0
    m = min(w, d) / 2
    zf = z + 0.30
    g.face([(X0, Y0, z), (X1, Y0, z), (X1, Y1, z), (X0, Y1, z)], WOOD, (0, 0, -1), None, 0.80)
    T.bx(g, X0, X1, Y0, Y1, z, zf, WOOD, 1.0, skip=("bottom", "top"))
    h = m * pitch
    if w >= d:
        ra, rb = (X0 + m, (Y0 + Y1) / 2), (X1 - m, (Y0 + Y1) / 2)
    else:
        ra, rb = ((X0 + X1) / 2, Y0 + m), ((X0 + X1) / 2, Y1 - m)
    o = 0.10                           # the tiles stand a little over the fascia
    c = [(X0 - o, Y0 - o), (X1 + o, Y0 - o), (X1 + o, Y1 + o), (X0 - o, Y1 + o)]
    ze = zf - 0.02
    g.face([(*p, ze) for p in c], WOOD, (0, 0, -1), None, 0.6)
    T.bx(g, X0 - o, X1 + o, Y0 - o, Y1 + o, ze, ze + 0.09, "roof_dark", 1.0, skip=("bottom", "top"))
    ze += 0.09
    slope = math.hypot(1.0, h / (m + o))
    for i in range(4):
        p, q = Vector(c[i]), Vector(c[(i + 1) % 4])
        L = (q - p).length
        u = (q - p) / L
        n = Vector((-u.y, u.x))
        top = [Vector(r) for r in (ra, rb)]
        top = sorted({tuple(t) for t in top}, key=lambda t: -(Vector(t) - p).dot(u))
        dist = [abs((Vector(t) - p).dot(n)) for t in top]
        keep = [t for t, e in zip(top, dist) if e < m + o + 1e-3]
        pts = [(*p, ze), (*q, ze)] + [(*t, ze + h) for t in keep]
        uv = [(0, 0), (L, 0)] + [((Vector(t) - p).dot(u), (m + o) * slope) for t in keep]
        T.tex_poly(g, pts, uv, TILES, (-n.x, -n.y, 1.0), (1.0, 0.95, 0.97, 0.93)[i])
    for p in c:
        r = min((ra, rb), key=lambda t: (Vector(t) - Vector(p)).length)
        g.beam((*p, ze + 0.03), (*r, ze + h + 0.03), 0.20, 0.13, "roof_dark")
    if (Vector(ra) - Vector(rb)).length > 0.1:
        g.beam((*ra, ze + h + 0.04), (*rb, ze + h + 0.04), 0.24, 0.16, "roof_dark")
    for side in ribs:
        if side == "n":
            k = max(2, round(w / 1.15))
            for i in range(k + 1):
                x = X0 + 0.12 + (w - 0.24) * i / k
                T.bx(g, x - 0.06, x + 0.06, Y0 + 0.05, y0 + 0.02, z - 0.15, z + 0.02, WOOD, 1.1, skip=("top",))
        else:
            k = max(2, round(d / 1.3))
            xa, xb = (X0 + 0.05, x0 + 0.02) if side == "w" else (x1 - 0.02, X1 - 0.05)
            for i in range(k + 1):
                y = Y0 + 0.12 + (d - 0.24) * i / k
                T.bx(g, xa, xb, y - 0.06, y + 0.06, z - 0.15, z + 0.02, WOOD, 1.1, skip=("top",))


def pic_back(name, n=1):
    """Opening filled with n atlas pictures side by side."""
    def f(g, F, op, o):
        for i in range(n):
            T.img(g, F, name, op.a - op.w / 2 + op.w * (i + 0.5) / n, op.z0, op.w / n, op.zs - op.z0, o)
    return f


def window(a, w, z0, h, name="iron_win", n=1):
    return T.Op(a, w, z0, z0 + h, 0, back=pic_back(name, n))


def sill(g, F, a, w, z, sw="stone_light"):
    T.obox(g, F, a - w / 2 - 0.10, a + w / 2 + 0.10, z - 0.13, z, 0.0, 0.14, sw, skip=("back",), shade=1.05)


def tile_panel(g, F, a, z0, w, h, o=0.0):
    """A çini panel in a stone frame."""
    T.obox(g, F, a - w / 2 - 0.07, a + w / 2 + 0.07, z0 - 0.07, z0 + h + 0.07, o, o + 0.05, "stone_light", skip=("back",), shade=0.98)
    T.img(g, F, "panel", a, z0, w, h, o + 0.075)


def wall(g, F, a0, a1, z0, z1, ops=(), mat=ASH, depth=0.24, rev="stone_light"):
    T.wall_open(g, F, a0, a1, z0, z1, 0.0, list(ops), mat, depth, rev, 0.66)


def plinth(g, F, a0, a1, h=0.55):
    T.rect(g, F, a0, a1, 0.0, h, 0.09, ASH_D)
    g.face([F.p(a0, h, 0.09), F.p(a1, h, 0.09), F.p(a1, h + 0.07, 0.0), F.p(a0, h + 0.07, 0.0)], "stone_light", (0, 0, 1), None, 0.85)


def band(g, F, a0, a1, z, h=0.22, o=0.10, sw="stone_light", shade=1.0):
    T.obox(g, F, a0, a1, z, z + h, 0.0, o, sw, skip=("back",), shade=shade)


def canopy(g, F, a0, a1, z, out=0.85):
    """Small lead-covered hood on timber brackets."""
    pts = [F.p(a0, z, out), F.p(a1, z, out), F.p(a1, z + 0.42, 0.0), F.p(a0, z + 0.42, 0.0)]
    T.lead_roof(g, pts, (0.70, 0.74, 0.80), tuple(F.n + T.UP), 0.7, 1.4)
    T.obox(g, F, a0, a1, z - 0.13, z, 0.02, out, WOOD, skip=("back",), shade=0.95)
    for a in (a0, a1):
        s = -1 if a == a0 else 1
        g.face([F.p(a, z, 0), F.p(a, z, out), F.p(a, z + 0.42, 0)], WOOD, tuple(F.u * s), None, 0.8)
    k = max(1, round((a1 - a0) / 2.6))
    for i in range(k + 1):
        a = a0 + 0.12 + (a1 - a0 - 0.24) * i / k
        g.beam(F.p(a, z - 0.80, 0.02), F.p(a, z - 0.10, out - 0.12), 0.10, 0.10, WOOD)


# ---------------------------------------------------------------- the parts
def portal(g):
    """Portal block: the keel arch with its star lattice, the name, glazed doors, turquoise tile lines, the frieze."""
    F = at_y(2.0)
    W = 5.2
    op = Keel(0.0, W, 0.0, 3.96, 2.48)
    D = 0.55

    def back(g_, F_, op_, o):
        T.fill(g_, F_, op_, o, "screen", 0.42, 0.05)
        T.img(g_, F_, "portal", 0.0, op_.zs, W, op_.rise, o + 0.22, 1.0)
        for s in (-1, 1):
            T.img(g_, F_, "door", s * 1.215, 0.0, 2.43, 3.40, o + 0.10)
            T.obox(g_, F_, s * 2.515 - 0.085, s * 2.515 + 0.085, 0.0, 3.40, o, o + 0.16, WOOD)
        T.obox(g_, F_, -0.07, 0.07, 0.0, 3.40, o, o + 0.17, WOOD)
    op.back = back
    wall(g, F, -XI, XI, 0.0, ZC, [op], ASH, D)
    for s in (-1, 1):
        a, b = sorted((s * (W / 2 + 0.02), s * XI))
        plinth(g, F, a, b)
        T.rect(g, F, *sorted((s * (W / 2 + 0.62), s * (XI - 0.35))), 1.02, 1.42, 0.03, ("cini", 0.80, (0.98, 0.98, 0.98)))
        band(g, F, *sorted((s * (W / 2 + 0.52), s * (XI - 0.25))), 1.42, 0.08, 0.07)
        band(g, F, *sorted((s * (W / 2 + 0.52), s * (XI - 0.25))), 0.94, 0.08, 0.07)
        for j, (r, z0) in enumerate(((0.12, 3.02), (0.21, 3.16), (0.30, 3.29))):      # shell corbels carry the name band
            T.obox(g, F, s * (W / 2 + 0.02) - r, s * (W / 2 + 0.02) + r, z0, z0 + 0.14, 0.0, 0.07 + r * 0.55, "stone_light", skip=("back",), shade=1.0)
        lx = s * 4.15                                                                   # wall lanterns
        T.obox(g, F, lx - 0.03, lx + 0.03, 2.72, 2.78, 0.0, 0.34, "black", skip=("back",))
        T.obox(g, F, lx - 0.13, lx + 0.13, 2.34, 2.72, 0.21, 0.47, "lamp", skip=())
        T.obox(g, F, lx - 0.17, lx + 0.17, 2.72, 2.80, 0.17, 0.51, "black", skip=())
    T.obox(g, F, -2.88, 2.88, 3.40, 4.02, -D, 0.10, "stone_light", skip=("back",), shade=1.0)
    T.img(g, F, "sign", 0.0, 3.42, 4.90, 0.58, 0.125)
    # the turquoise tile lines: a tall frame, and the arch line that joins it at the springing
    tq = lambda pts: g.face([F.p(a, z, 0.03) for a, z in pts], "turquoise", tuple(F.n), None, 1.0)
    X, zt, t = 4.0, 6.86, 0.10
    for s in (-1, 1):
        a, b = sorted((s * X, s * (X - t)))
        tq([(a, 3.05), (b, 3.05), (b, zt), (a, zt)])
        a, b = sorted((s * (X - t), s * (W / 2 + 0.36)))
        tq([(a, 3.05), (b, 3.05), (b, 3.05 + t), (a, 3.05 + t)])
        a, b = sorted((s * (W / 2 + 0.36), s * (W / 2 + 0.36 + t)))
        tq([(a, 3.05 + t), (b, 3.05 + t), (b, op.zs), (a, op.zs)])
    tq([(-X + t, zt - t), (X - t, zt - t), (X - t, zt), (-X + t, zt)])
    c0, c1 = op.curve(0.36), op.curve(0.36 + t)
    c1 = [(x, min(z, zt - t - 0.02)) for x, z in c1]
    for i in range(len(c0) - 1):
        tq([c0[i], c1[i], c1[i + 1], c0[i + 1]])
    band(g, F, -XI, XI, 6.93, 0.10, 0.08)
    T.img(g, F, "frieze", 0.0, 7.07, 7.4, 0.874, 0.05)
    for s in (-1, 1):
        tile_panel(g, F, s * 5.15, 7.12, 1.18, 0.78)
    # sea wall and the block's flanks above the wings
    B = T.Fr((0, YB, 0), (-1, 0, 0))
    wall(g, B, -XI, XI, 0.0, ZC, [window(a, 2.2, 4.7, 1.9, "sash", 2) for a in (-4.2, 0.0, 4.2)])
    for i in range(5):       # the waiting rooms' doors behind the arcade
        T.img(g, B, "door", -8.8 + 4.4 * i, 0.0, 2.35, 3.15, 0.04, 0.8)
    for s in (-1, 1):
        S = side_frame(s, s * XI)
        T.rect(g, S, *sorted((s * 2.0, s * YB)), ZW, ZC, 0.0, ASH)
    eave_roof(g, -XI, XI, 2.0, YB, ZC, 1.15, 0.30, "n")


def tower(g, s):
    """Square tower beside the portal: çini frieze under the eave, a tall grille window under a tiled tympanum."""
    x0, x1 = sorted((s * 4.6, s * 8.4))
    y0, y1 = 3.4, 7.2
    z0 = 7.4
    for F, L in T.edges([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]):
        op = T.Op(L / 2, 1.02, 8.35, 9.85, 0.80, "pointed", 6)

        def back(g_, F_, op_, o):
            T.fill(g_, F_, op_, o, "screen", 0.5, 0.05)
            T.img(g_, F_, "grille", op_.a, 8.35, 0.98, 2.36, o + 0.05)
        op.back = back
        wall(g, F, 0, L, z0, ZT, [op], ASH, 0.20)
        T.arch_ring(g, F, op, 0.13, 0.0, 0.06, "stone_light", 1.0, legs=True, inner=False)
        for a in (0.16, L - 0.16):      # corner shafts
            T.obox(g, F, a - 0.11, a + 0.11, z0, 10.72, 0.0, 0.07, "stone_light", skip=("back",), shade=0.96)
        band(g, F, 0, L, 10.72, 0.12, 0.09)
        T.rect(g, F, 0.12, L - 0.12, 10.84, 11.62, 0.04, ("cini", 1.04, (1.0, 1.0, 1.0)), au=0.13)
        T.img(g, F, "panel", L / 2, 10.86, 1.12, 0.76, 0.07)
        band(g, F, 0, L, 11.62, 0.30, 0.12)
    eave_roof(g, x0, x1, y0, y1, ZT, 1.20, 0.44, "nwe")


def wing(g, s):
    """Two-storey wing: iron-grilled windows under a lead hood, a ribbon of timber sashes between çini panels, a timber
    bay on stone corbels at the side."""
    F = FX
    A = lambda a: s * a
    rng = lambda a, b: sorted((s * a, s * b))
    a0, a1 = rng(XI, XO)
    lows = (8.35, 13.45) if s > 0 else (8.35, 10.9, 13.45)
    wall(g, F, a0, a1, 0.0, 3.72, [window(A(a), 1.55, 1.0, 1.95) for a in lows], ASH, 0.26)
    wall(g, F, a0, a1, 3.72, ZW, [window(A(10.9), 5.0, 4.36, 1.40, "sash", 4)], ASH, 0.22, WOOD)
    plinth(g, F, a0, a1)
    for a in lows:
        sill(g, F, A(a), 1.55, 1.0)
    if s > 0:
        T.obox(g, F, 9.58, 12.22, 1.52, 2.66, 0.0, 0.10, "metal", skip=("back",))
        T.img(g, F, "sh_sign", 10.9, 1.56, 2.56, 1.06, 0.125)
    canopy(g, F, *rng(XI + 0.45, XO - 0.45), 3.12)
    band(g, F, a0, a1, 3.72, 0.20, 0.12)
    sill(g, F, A(10.9), 5.0, 4.36)
    T.obox(g, F, A(10.9) - 2.62, A(10.9) + 2.62, 5.76, 5.90, 0.0, 0.10, WOOD, skip=("back",))
    for q in range(5):
        x = A(10.9) - 2.5 + 1.25 * q
        T.obox(g, F, x - 0.07, x + 0.07, 4.36, 5.76, -0.22, 0.04, WOOD, skip=("back",))
    for a in (7.60, 14.20):
        tile_panel(g, F, A(a), 5.42, 1.12, 0.76)
    T.rect(g, F, *rng(8.45, 13.35), 6.06, 6.52, 0.03, ("cini", 0.92, (1.0, 1.0, 1.0)))
    # the wall towards the forecourt, two metres of it in front of the portal
    I = side_frame(-s, s * XI)
    i0, i1 = sorted((0.0, -s * 2.0))
    wall(g, I, i0, i1, 0.0, ZW, [window(-s * 1.0, 0.95, 1.0, 1.95)], ASH, 0.22)
    plinth(g, I, i0, i1)
    band(g, I, i0, i1, 3.72, 0.20, 0.12)
    T.img(g, I, "sash", -s * 1.0, 4.36, 1.12, 1.40, 0.03)
    # outer side
    O = side_frame(s, s * XO)
    r = lambda a, b: sorted((s * a, s * b))
    o0, o1 = r(0.0, YB)
    wall(g, O, o0, o1, 0.0, 3.72, [window(s * y, 1.55, 1.0, 1.95) for y in (1.6, 4.4, 7.2)], ASH, 0.26)
    T.rect(g, O, o0, o1, 3.72, ZW, 0.0, ASH)
    plinth(g, O, o0, o1)
    band(g, O, *r(0.0, 2.35), 3.72, 0.20, 0.12)
    tile_panel(g, O, s * 1.2, 5.42, 1.12, 0.76)
    b0, b1 = r(2.5, 8.1)
    T.obox(g, O, b0, b1, 4.02, ZW, 0.0, 0.62, WOOD, skip=("back",))
    for i in range(4):
        T.img(g, O, "sash", b0 + 0.75 + 1.367 * i, 4.55, 1.16, 1.45, 0.645)
        T.obox(g, O, b0 + 0.20 + 1.367 * i, b0 + 1.30 + 1.367 * i, 4.12, 4.42, 0.62, 0.66, WOOD, skip=("back",), shade=1.25)
    T.obox(g, O, b0 - 0.06, b1 + 0.06, 4.44, 4.54, 0.0, 0.72, WOOD, skip=("back",), shade=1.2)
    for i in range(5):
        a = b0 + 0.18 + (b1 - b0 - 0.36) * i / 4
        T.obox(g, O, a - 0.13, a + 0.13, 3.42, 3.72, 0.0, 0.30, "stone_light", skip=("back",))
        T.obox(g, O, a - 0.13, a + 0.13, 3.72, 4.02, 0.0, 0.58, "stone_light", skip=("back",), shade=1.03)
    # sea wall
    B = T.Fr((0, YB, 0), (-1, 0, 0))
    e0, e1 = sorted((-s * XI, -s * XO))
    wall(g, B, e0, e1, 0.0, ZW, [window(-s * 9.0, 2.2, 4.4, 1.6, "sash", 2)], ASH)
    x0, x1 = rng(XI, XO)
    eave_roof(g, x0, x1, 0.0, YB, ZW, 0.95, 0.34, "n" + ("e" if s > 0 else "w"))


def lantern(g, s):
    """The sea corner: stone octagon, a glazed timber octagon over it, the small stone lantern with its alem."""
    cx, cy = s * 13.6, 11.8
    oct_ = lambda r: T.octagon(cx, cy, r)
    outer = lambda F: F.n.x * s + F.n.y > -0.1      # only the faces inside the wing are left out
    for F, L in T.edges(oct_(2.6)):
        if outer(F):
            wall(g, F, 0, L, 0.0, 3.72, [window(L / 2, 1.05, 1.0, 1.95)], ASH, 0.24)
            plinth(g, F, 0, L)
    T.mould(g, oct_(2.6), [(0.0, 3.60), (0.18, 3.74), (0.18, 3.92), (-0.12, 3.96)], "stone_light")
    for F, L in T.edges(oct_(2.48)):
        if outer(F):
            T.rect(g, F, 0, L, 3.92, 6.72, 0.0, WOOD)
            T.img(g, F, "sash", L / 2, 4.62, L - 0.30, 1.80, 0.03)
            T.obox(g, F, 0.10, L - 0.10, 4.46, 4.58, 0.0, 0.12, WOOD, skip=("back",), shade=1.2)
    skirt(g, oct_(3.55), oct_(1.72), 6.72, 0.30, 8.05)
    for F, L in T.edges(oct_(1.78)):
        T.rect(g, F, 0, L, 7.6, 9.70, 0.0, ASH)
        T.img(g, F, "lantern", L / 2, 8.40, 0.86, 1.02, 0.03)
    T.mould(g, oct_(1.78), [(0.0, 8.10), (0.12, 8.18), (0.12, 8.30), (0.0, 8.34)], "stone_light")
    skirt(g, oct_(2.45), [(cx, cy)] * 8, 9.70, 0.22, 11.05)
    T.alem(g, cx, cy, 11.0, 0.40, seg=6)


def skirt(g, lo, hi, z, f, zt):
    """Octagonal tile roof from the eave ring lo up to the ring hi."""
    g.face([(*p, z) for p in lo], WOOD, (0, 0, -1), None, 0.75)
    for F, L in T.edges(lo):
        g.face([F.p(0, z), F.p(L, z), F.p(L, z + f), F.p(0, z + f)], WOOD, tuple(F.n), None, 1.0)
    for i in range(8):
        j = (i + 1) % 8
        p, q, r, t = Vector(lo[i]), Vector(lo[j]), Vector(hi[j]), Vector(hi[i])
        L = (q - p).length
        u = (q - p) / L
        n = Vector((-u.y, u.x))
        rise = math.hypot((r - q).dot(n), zt - z - f)
        pts = [(*p, z + f), (*q, z + f), (*r, zt)] + ([(*t, zt)] if (t - r).length > 1e-3 else [])
        uv = [(0, 0), (L, 0), ((r - p).dot(u), rise), ((t - p).dot(u), rise)][:len(pts)]
        T.tex_poly(g, pts, uv, TILES, (-n.x, -n.y, 1.0), 0.94 + 0.06 * (i % 2))
        g.beam((*p, z + f + 0.02), (*t, zt + 0.02), 0.13, 0.10, "roof_dark")


def loggia(g):
    """White terrace on the sea side: pointed arches between the two lanterns, a panelled parapet."""
    B = T.Fr((0, YB + 2.0, 0), (-1, 0, 0))
    X = 11.0
    ops = [T.Op(-8.8 + 4.4 * i, 3.1, 0.0, 1.75, 1.45, "pointed", 6) for i in range(5)]
    T.wall_open(g, B, -X, X, 0.0, 3.55, 0.0, ops, WHITE, 0.45, "white", 0.8)
    I = T.Fr((0, YB + 1.55, 0), (1, 0, 0))
    for a in [-X + 0.32] + [-8.8 + 2.2 + 4.4 * i for i in range(4)] + [X - 0.32]:
        T.rect(g, I, max(-X, a - 0.65), min(X, a + 0.65), 0.0, 3.55, 0.0, "white", 0.7)
    g.face([(-X, YB, 3.52), (X, YB, 3.52), (X, YB + 2.0, 3.52), (-X, YB + 2.0, 3.52)], "white", (0, 0, -1), None, 0.6)
    T.bx(g, -X, X, YB, YB + 2.14, 3.55, 3.78, "white", 0.98, skip=("bottom",))
    g.face([(-X, YB + 2.0, 3.55), (X, YB + 2.0, 3.55), (X, YB + 2.14, 3.55), (-X, YB + 2.14, 3.55)], "white", (0, 0, -1), None, 0.7)
    T.bx(g, -X, X, YB + 1.90, YB + 2.06, 3.78, 4.55, "white", 0.95)
    for i in range(6):
        x = -X + 0.2 + (2 * X - 0.4) * i / 5
        T.bx(g, x - 0.18, x + 0.18, YB + 1.82, YB + 2.14, 3.78, 4.72, "white", 1.0)


def terminal():
    g = T.B(foot=1.8, under=(ZW, ZC, ZT), top=12.0, tints=TINTS)
    portal(g)
    for s in (-1, 1):
        tower(g, s)
        wing(g, s)
        lantern(g, s)
    loggia(g)
    return g


def railing(g, pts, h=1.05, step=2.3, z=0.0):
    """Quay railing: cast posts with a ball, a top rail, the hanging-chain panel between them."""
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        L = math.hypot(xb - xa, yb - ya)
        n = max(1, round(L / step))
        F = T.Fr((xa, ya, z), (xb - xa, yb - ya, 0))
        for i in range(n):
            a0, a1 = L * i / n, L * (i + 1) / n
            T.pic(g, [F.p(a0 + 0.05, 0.06), F.p(a1 - 0.05, 0.06), F.p(a1 - 0.05, h), F.p(a0 + 0.05, h)], "quay_rail", 1.0, True)
        for i in range(n + 1):
            c = F.p(L * i / n, 0)
            T.bx(g, c[0] - 0.055, c[0] + 0.055, c[1] - 0.055, c[1] + 0.055, z, z + h + 0.10, "black", 1.0)
        g.beam(F.p(0, h), F.p(L, h), 0.07, 0.05, "black")
