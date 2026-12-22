# "Moda" (Haliç, 1986), a classic Şehir Hatları vapur, sister of Beşiktaş-1 (refs/iskele/13): black hull, long white two-deck superstructure with
# rows of dark windows, open stern decks, loading bay amidships, yellow funnel with the red crossed anchors, raked
# ochre masts. Local frame: x to starboard, y to the bow, z up from the water.
import math

from mathutils import Vector

import sq_parts as T

BM, YS, YB, YF = 5.5, -28.0, 15.5, 28.5      # half beam, stern, start of the bow curve, stem
Z1, Z2, Z3 = 1.70, 4.35, 7.05                # main deck, upper deck, roof
ST = [15.5, 18.0, 20.5, 23.0, 25.0, 27.0, 28.5]
SA = [-28.0, -26.6, -24.8, -22.0]
OCHRE = (1.0, 0.80, 0.50)
OP0, OP1 = 6.5, 12.3                         # the open promenade of the upper deck


def hull(y, z):
    """Starboard point of the hull skin."""
    fz = min(1.0, max(0.0, (z + 0.9) / 6.5))
    k = 0.93 + 0.07 * min(1.0, (z + 0.9) / 2.4)
    if y > YB:
        t = (y - YB) / (YF - YB)
        return Vector((BM * k * max(0.0, 1 - t ** (1.5 + 1.2 * fz)), y - (1 - fz) * 2.8 * t ** 1.5, z))
    if y < SA[-1]:
        return Vector((BM * k * (0.72 + 0.28 * math.sin((y - YS) / (SA[-1] - YS) * math.pi / 2)), y, z))
    return Vector((BM * k, y, z))


def rail_top(y):
    return 4.85 + 1.15 * ((y - YB) / (YF - YB)) ** 1.5


def spar(g, a, b, ra, rb, sw, seg=6, shade=1.0):
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    u = d.cross(Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))).normalized()
    w = d.cross(u)
    A = [a + (u * math.cos(T.TAU * i / seg) + w * math.sin(T.TAU * i / seg)) * ra for i in range(seg)]
    C = [b + (u * math.cos(T.TAU * i / seg) + w * math.sin(T.TAU * i / seg)) * rb for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        g.face([tuple(A[i]), tuple(A[j]), tuple(C[j]), tuple(C[i])], sw, tuple((A[i] + A[j]) / 2 - a), None, shade, True)
    g.face([tuple(p) for p in C], sw, tuple(d), None, shade)


def side(s):
    """Wall frame along one side, a = s * y."""
    return T.Fr((s * BM, 0, 0), (0, s, 0))


def decal(g, s, name, y0, y1, z0, z1, out=0.05):
    """Atlas picture bent round the bow, split at the hull's stations; it reads left to right on either side."""
    cuts = [y0] + [y for y in ST if y0 < y < y1] + [y1]
    for ya, yb in zip(cuts, cuts[1:]):
        def P(y, z):
            i = max(k for k in range(len(ST) - 1) if ST[k] <= y + 1e-6)
            f = (y - ST[i]) / (ST[i + 1] - ST[i])
            p = hull(ST[i], z).lerp(hull(ST[i + 1], z), f)
            e = hull(ST[i + 1], z) - hull(ST[i], z)
            p = p + Vector((e.y, -e.x, 0)).normalized() * out
            return (s * p.x, p.y, p.z)
        fa, fb = (ya - y0) / (y1 - y0), (yb - y0) / (y1 - y0)
        if s > 0:
            T.pic(g, [P(ya, z0), P(yb, z0), P(yb, z1), P(ya, z1)], name, 1.0, False, (fa, 0, fb, 1))
        else:
            T.pic(g, [P(yb, z0), P(ya, z0), P(ya, z1), P(yb, z1)], name, 1.0, False, (1 - fb, 0, 1 - fa, 1))


def skin(g, s, ys, z0, z1, sw, shade=1.0, smooth=True):
    """Hull plating between two heights (numbers or functions of y) along the stations."""
    f0 = z0 if callable(z0) else (lambda y: z0)
    f1 = z1 if callable(z1) else (lambda y: z1)
    for ya, yb in zip(ys, ys[1:]):
        q = [hull(ya, f0(ya)), hull(yb, f0(yb)), hull(yb, f1(yb)), hull(ya, f1(ya))]
        q = [(s * p.x, p.y, p.z) for p in q]
        if (Vector(q[1]) - Vector(q[2])).length < 1e-3:
            q = [q[0], q[1], q[3]]
        g.face(q, sw, (s, 0.35 * (1 if ya >= YB else -1 if yb <= SA[-1] else 0), 0), None, shade, smooth)


def gusset(g, F, a, z, da, dz, sw="white", th=0.12, n=4):
    """Rounded corner of a cut-out: the area between the corner (a, z) and an arc, on both faces."""
    arc = [(a + da * (1 - math.sin(math.pi / 2 * i / n)), z + dz * (1 - math.cos(math.pi / 2 * i / n))) for i in range(n + 1)]
    for p, q in zip(arc, arc[1:]):
        g.face([F.p(a, z), F.p(*p), F.p(*q)], sw, tuple(F.n), None, 1.0)
        g.face([F.p(a, z, -th), F.p(*p, -th), F.p(*q, -th)], sw, tuple(-F.n), None, 0.8)
        m = F.u * da + T.UP * dz
        g.face([F.p(*p), F.p(*q), F.p(*q, -th), F.p(*p, -th)], sw, tuple(m), None, 0.85)


def rails(g, F, a0, a1, z, o=0.0, w=2.9):
    n = max(1, round(abs(a1 - a0) / w))
    for i in range(n):
        a, b = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        T.pic(g, [F.p(a, z, o), F.p(b, z, o), F.p(b, z + 1.0, o), F.p(a, z + 1.0, o)], "ship_rail", 1.0, True)


def windows(g, F, a0, a1, z):
    """Row of saloon windows, each tile a pair, with a slim drip edge above."""
    n = max(1, round((a1 - a0) / 1.95))
    for i in range(n):
        w = (a1 - a0) / n
        T.img(g, F, "ship_win", a0 + w * (i + 0.5), z, w, 1.14, 0.03)
    T.obox(g, F, a0, a1, z + 1.16, z + 1.22, 0.0, 0.09, "white", skip=("back",), shade=0.9)


def build():
    g = T.B(foot=0, top=0.5, tints={"white": (0.96, 0.96, 0.94), "yellow": OCHRE})
    for s in (-1, 1):
        for ys in (SA + [YB], ST):
            skin(g, s, ys, -0.9, 0.22, "green_dark", 0.8)
            skin(g, s, ys, 0.22, 1.55, "black", 1.0)
        skin(g, s, SA + [YB], 1.55, 1.75, "white", 1.0)
        skin(g, s, ST, 1.55, 4.28, "white", 1.0)
        skin(g, s, ST, 4.28, rail_top, "white", 1.0)
        F = side(s)
        A = lambda y0, y1: sorted((s * y0, s * y1))
        T.obox(g, F, *A(SA[-1], YB), 1.44, 1.62, -0.02, 0.13, "black", skip=("back",), shade=1.3)      # rubbing strake
        # main deck: saloon wall with the loading bay
        bay = T.Op(0.0, 5.6, Z1 + 0.08, 3.62, 0.34, "round", 6)

        def inside(g_, F_, op, o):
            T.fill(g_, F_, op, o, "screen", 0.35, 0.05)
            T.obox(g_, F_, -2.7, 2.7, Z1 + 0.08, Z1 + 1.15, o + 0.9, o + 0.98, "wood_mid", skip=("bottom",), shade=0.85)
            for q in range(4):
                T.obox(g_, F_, -2.05 + 1.35 * q, -1.95 + 1.35 * q, Z1 + 0.08, Z1 + 1.30, o + 0.98, o + 1.04, "wood_dark", skip=("back", "bottom"))
        bay.back = inside
        a0, a1 = A(-19.0, YB)
        T.wall_open(g, F, a0, a1, 1.75, 4.22, 0.0, [bay], "white", 1.4, "white", 0.7)
        for y0, y1 in ((-18.7, -3.2), (3.2, 15.2)):
            windows(g, F, *A(y0, y1), 2.52)
        # the orange line under the upper deck, sweeping up to the bow
        T.obox(g, F, *A(SA[-1], YB), 4.22, 4.40, 0.0, 0.07, "yellow", skip=("back",), shade=(1.0, 0.72, 0.42))
        for ya, yb in zip(ST, ST[1:]):
            q = [(hull(y, z), y) for y, z in ((ya, 4.22), (yb, 4.22), (yb, 4.40), (ya, 4.40))]
            e = q[1][0] - q[0][0]
            n = Vector((e.y, -e.x, 0)).normalized() * 0.05
            pts = [(s * (p.x + n.x), p.y + n.y, p.z) for p, _ in q]
            g.face(pts, "yellow", (s, 0.4, 0), None, (1.0, 0.72, 0.42), True)
        # upper deck: saloon, open promenade under the bridge, the solid fore part
        T.rect(g, F, *A(-19.0, OP0), 4.40, Z3, 0.0, "white")
        T.rect(g, F, *A(OP1, YB), 4.40, Z3, 0.0, "white")
        T.rect(g, F, *A(OP0, OP1), 6.62, Z3, 0.0, "white")
        windows(g, F, *A(-18.7, OP0 - 0.4), 5.18)
        windows(g, F, *A(OP1 + 0.5, YB - 0.4), 5.18)
        rails(g, F, *A(OP0, OP1), Z2 + 0.05, -0.05)
        gusset(g, F, s * OP0, 6.62, s * 1.1, -1.0)
        gusset(g, F, s * OP1, 6.62, -s * 1.1, -1.0)
        for z in (Z1, Z2):                       # the two open stern decks
            c = [hull(y, z) for y in SA] + [Vector((BM, -19.0, z))]
            for p, q in zip(c, c[1:]):
                R = T.Fr((s * p.x, p.y, 0), ((q - p).x * s, (q - p).y, 0)) if s > 0 else T.Fr((s * q.x, q.y, 0), ((p - q).x * s, (p - q).y, 0))
                rails(g, R, 0.0, (q - p).length, z + 0.05, -0.06)
        gusset(g, F, s * -19.0, 4.22, -s * 1.3, -1.2)
        gusset(g, F, s * -19.0, Z3, -s * 1.3, -1.2)
        for y in SA[:3]:
            p = hull(y, Z1)
            g.beam((s * (p.x - 0.12), y + 0.1, Z1), (s * (p.x - 0.12), y + 0.1, Z3), 0.11, 0.11, "white")
        # name, anchor
        decal(g, s, "ship_name", 20.3, 25.3, 2.95, 3.75)
        P = lambda y, z: (s * (hull(y, z).x + 0.13), y, z)      # clear of the plating
        g.sphere(P(26.2, 3.52), 0.17, 6, 3, "black")
        g.beam(P(26.2, 3.45), P(26.2, 2.30), 0.12, 0.12, "black")
        g.beam(P(25.86, 3.24), P(26.54, 3.24), 0.08, 0.08, "black")
        for d in (-1, 1):
            g.beam(P(26.2, 2.30), P(26.2 + 0.42 * d, 2.44), 0.13, 0.13, "black")
            g.beam(P(26.2 + 0.42 * d, 2.40), P(26.2 + 0.56 * d, 2.86), 0.15, 0.10, "black")
    # transom
    p0, p1, p2 = hull(YS, -0.9), hull(YS, 1.55), hull(YS, 1.75)
    g.face([(-p0.x, YS, -0.9), (p0.x, YS, -0.9), (p1.x, YS, 1.55), (-p1.x, YS, 1.55)], "black", (0, -1, 0), None, 1.0)
    g.face([(-p1.x, YS, 1.55), (p1.x, YS, 1.55), (p2.x, YS, 1.75), (-p2.x, YS, 1.75)], "white", (0, -1, 0), None, 1.0)
    R = T.Fr((0, YS, 0), (1, 0, 0))
    T.obox(g, R, -2.3, 2.3, 0.55, 1.35, 0.0, 0.05, "white", skip=("back",))
    T.img(g, R, "ship_name", 0.0, 0.62, 4.0, 0.64, 0.075)
    for z in (Z1, Z2):
        rails(g, R, -hull(YS, z).x, hull(YS, z).x, z + 0.05, -0.06)
    # decks and ceilings
    for z, top, bot in ((Z1, "wood_light", None), (Z2, "wood_light", "white"), (Z3 + 0.16, "concrete", None), (Z3, None, "white")):
        for ya, yb in zip(SA, SA[1:] + [None]):
            yb = -18.9 if yb is None else yb
            xa, xb = hull(ya, 3.0).x + (0.12 if z >= Z3 else 0), hull(yb, 3.0).x + (0.12 if z >= Z3 else 0)
            if top:
                g.face([(-xa, ya, z), (xa, ya, z), (xb, yb, z), (-xb, yb, z)], top, (0, 0, 1), None, 0.85)
            if bot:
                zb = z - (0.16 if z == Z2 else 0.0)
                g.face([(-xa, ya, zb), (xa, ya, zb), (xb, yb, zb), (-xb, yb, zb)], bot, (0, 0, -1), None, 0.7)
                for s in (-1, 1) if z == Z3 or ya != SA[-1] else ():      # past the last station the saloon wall takes over
                    g.face([(s * xa, ya, zb), (s * xb, yb, zb), (s * xb, yb, zb + 0.18), (s * xa, ya, zb + 0.18)], "white", (s, -0.3, 0), None, 1.0)
                if ya == YS:
                    g.face([(-xa, ya, zb), (xa, ya, zb), (xa, ya, zb + 0.18), (-xa, ya, zb + 0.18)], "white", (0, -1, 0), None, 1.0)
    # roof over the saloon, with a raised edge
    T.bx(g, -BM - 0.14, BM + 0.14, -18.9, YB + 0.25, Z3, Z3 + 0.16, "white", 1.0, skip=("bottom", "top", "front"))
    g.face([(-BM - 0.14, -18.9, Z3 + 0.16), (BM + 0.14, -18.9, Z3 + 0.16), (BM + 0.14, YB + 0.25, Z3 + 0.16), (-BM - 0.14, YB + 0.25, Z3 + 0.16)],
           "concrete", (0, 0, 1), None, 0.85)
    for s in (-1, 1):
        g.face([(s * BM, -18.9, Z3), (s * (BM + 0.14), -18.9, Z3), (s * (BM + 0.14), YB, Z3), (s * BM, YB, Z3)], "white", (0, 0, -1), None, 0.7)
    # bulkheads: stern saloon doors, the promenade's ends and floor
    K = T.Fr((0, -19.0, 0), (1, 0, 0))
    for z in (Z1, Z2):
        T.rect(g, K, -BM, BM, z, z + 2.55, 0.0, "white", 0.86)
        for a in (-2.0, 2.0):
            T.obox(g, K, a - 0.75, a + 0.75, z, z + 2.05, 0.0, 0.05, "wood_mid", skip=("back",), shade=0.9)
        T.img(g, K, "ship_win", 0.0, z + 0.9, 1.7, 1.0, 0.03)
        for a in (-4.1, 4.1):
            T.img(g, K, "ship_win", a, z + 0.9, 1.7, 1.0, 0.03)
    g.face([(-BM, OP0, Z2 + 0.03), (BM, OP0, Z2 + 0.03), (BM, OP1, Z2 + 0.03), (-BM, OP1, Z2 + 0.03)], "wood_light", (0, 0, 1), None, 0.7)
    g.face([(-BM, OP0, 6.98), (BM, OP0, 6.98), (BM, OP1, 6.98), (-BM, OP1, 6.98)], "white", (0, 0, -1), None, 0.6)
    for y, d in ((OP0, 1), (OP1, -1)):
        E = T.Fr((0, y, 0), (-d, 0, 0))
        T.rect(g, E, -BM, BM, Z2, Z3, 0.0, "white", 0.72)
        T.img(g, E, "ship_win", -2.6, 5.2, 1.7, 1.0, 0.03)
        T.img(g, E, "ship_win", 2.6, 5.2, 1.7, 1.0, 0.03)
    for s in (-1, 1):                            # the fascia's inner face
        g.face([(s * (BM - 0.12), OP0, 6.62), (s * (BM - 0.12), OP1, 6.62), (s * (BM - 0.12), OP1, 7.0), (s * (BM - 0.12), OP0, 7.0)], "white", (-s, 0, 0), None, 0.7)
        g.face([(s * (BM - 0.12), OP0, 6.62), (s * BM, OP0, 6.62), (s * BM, OP1, 6.62), (s * (BM - 0.12), OP1, 6.62)], "white", (0, 0, -1), None, 0.7)
    W = T.Fr((0, YB, 0), (-1, 0, 0))             # front of the upper deck
    T.rect(g, W, -BM, BM, 4.2, Z3, 0.0, "white")
    windows(g, W, -4.9, 4.9, 5.18)
    # fore deck inside its bulwark
    zd = 4.28
    for ya, yb in zip(ST, ST[1:]):
        a, b = hull(ya, zd), hull(yb, zd)
        g.face([(-a.x, a.y, zd), (a.x, a.y, zd), (b.x, b.y, zd)] + ([(-b.x, b.y, zd)] if b.x > 0.01 else []), "wood_light", (0, 0, 1), None, 0.85)
        for s in (-1, 1):
            at, bt = hull(ya, rail_top(ya)), hull(yb, rail_top(yb))
            i_ = lambda p: (s * max(0.0, p.x - 0.12), p.y - (0.12 if p.x < 0.2 else 0.0), p.z)
            pts = [i_(a), i_(b), i_(bt), i_(at)]
            g.face(pts, "white", (-s, -0.3, 0), None, 0.8)
            g.face([(s * at.x, at.y, at.z), (s * bt.x, bt.y, bt.z), i_(bt), i_(at)], "white", (0, 0, 1), None, 1.0)
    for s in (-1, 1):
        g.cyl(s * 1.4, 22.6, zd, zd + 0.55, 0.16, 6, "black")
    T.bx(g, -0.7, 0.7, 23.6, 24.8, zd, zd + 0.7, "steel", 0.9)
    bridge(g)
    funnel(g)
    masts(g)
    return g


def bridge(g):
    z = Z3 + 0.16
    T.bx(g, -2.5, 2.5, -0.6, 3.2, z, z + 1.95, "white", 1.0)
    T.bx(g, -2.65, 2.65, -0.75, 3.2, z + 1.95, z + 2.07, "white", 1.0, skip=())
    x, y0, y1 = 2.95, 3.2, 7.6
    T.bx(g, -x, x, y0, y1, z, z + 1.15, "white", 1.0)
    T.bx(g, -x + 0.12, x - 0.12, y0 + 0.12, y1 - 0.12, z + 1.15, z + 2.15, "screen", 0.55, skip=("bottom", "top"))
    for i in range(6):
        a = -x + 0.09 + (2 * x - 0.18) * i / 5
        for y in (y0, y1 - 0.12):
            T.bx(g, a - 0.07, a + 0.07, y, y + 0.12, z + 1.15, z + 2.15, "white", 1.0, skip=("bottom", "top"))
    for i in range(1, 4):
        y = y0 + (y1 - y0) * i / 4
        for s in (-1, 1):
            T.bx(g, *sorted((s * x, s * (x - 0.12))), y - 0.07, y + 0.07, z + 1.15, z + 2.15, "white", 1.0, skip=("bottom", "top"))
    T.bx(g, -x - 0.35, x + 0.35, y0 - 0.2, y1 + 0.45, z + 2.15, z + 2.36, "white", 1.0, skip=())
    for s in (-1, 1):                            # bridge wings with their dodgers
        T.bx(g, *sorted((s * x, s * (BM + 0.1))), 5.0, 6.9, z, z + 0.10, "white", 0.95, skip=())
        T.bx(g, *sorted((s * (BM + 0.02), s * (BM + 0.1))), 5.0, 6.9, z + 0.1, z + 1.0, "white", 1.0)
        T.bx(g, *sorted((s * x, s * (BM + 0.1))), 6.82, 6.9, z + 0.1, z + 1.0, "white", 1.0)
    T.lathe(g, 1.6, 1.4, [(0.0, z + 2.5), (0.42, z + 2.72), (0.42, z + 2.95), (0.0, z + 3.25)], 8, "white")
    g.cyl(1.6, 1.4, z + 2.0, z + 2.6, 0.10, 6, "white")


def funnel(g):
    """Oval funnel raked aft: yellow foot, white band with the crossed anchors, yellow line, black top."""
    z, y0 = Z3 + 0.16, -3.6
    n = 14
    H = 4.3
    ring = lambda h: [((1.28 - 0.20 * h / H) * math.cos(T.TAU * i / n), y0 - 0.10 * h + (2.05 - 0.32 * h / H) * math.sin(T.TAU * i / n), z + h) for i in range(n)]
    for h0, h1, sw, k in ((0.0, 1.35, "yellow", 1.0), (1.35, 3.10, "white", 1.02), (3.10, 3.45, "yellow", 1.0), (3.45, H, "black", 1.0)):
        a, b = ring(h0), ring(h1)
        for i in range(n):
            j = (i + 1) % n
            g.face([a[i], a[j], b[j], b[i]], sw, (a[i][0] + a[j][0], a[i][1] + a[j][1] - 2 * (y0 - 0.1 * h0), 0), None, k, True)
    g.face([(x * 0.9, y, z_ - 0.12) for x, y, z_ in ring(H)], "black", (0, 0, 1), None, 0.6)
    a, b = ring(H), [(x * 0.9, y, z_ - 0.12) for x, y, z_ in ring(H)]
    for i in range(n):
        j = (i + 1) % n
        g.face([a[i], a[j], b[j], b[i]], "black", (0, 0, 1), None, 0.8)
    for s in (-1, 1):
        F = T.Fr((s * 1.255, y0 - 0.22, 0), (0, s, 0))
        q = [F.p(-0.62, z + 1.50, 0.0), F.p(0.62, z + 1.50, 0.0), F.p(0.62, z + 2.98, -0.07), F.p(-0.62, z + 2.98, -0.07)]
        T.pic(g, q, "anchors")


def masts(g):
    z = Z3 + 0.16
    spar(g, (0, -12.0, z), (0, -14.3, z + 10.6), 0.30, 0.12, "yellow", 7)
    spar(g, (0, -14.3, z + 10.5), (0, -14.6, z + 12.0), 0.07, 0.04, "yellow", 5)
    g.beam((-1.7, -13.75, z + 8.0), (1.7, -13.75, z + 8.0), 0.12, 0.12, "yellow")
    for s in (-1, 1):                            # stays
        g.beam((s * 1.6, -13.75, z + 8.0), (s * 4.6, -15.5, z), 0.06, 0.06, "metal")
    g.beam((0, -14.2, z + 10.2), (0, -3.9, z + 4.4), 0.06, 0.06, "metal")
    spar(g, (0, 19.0, 4.3), (0, 18.1, 13.4), 0.17, 0.07, "yellow", 6)
    g.beam((-0.9, 18.35, 11.0), (0.9, 18.35, 11.0), 0.09, 0.09, "yellow")
    spar(g, (0, 4.4, z + 2.3), (0, 4.1, z + 5.6), 0.11, 0.05, "yellow", 6)
    g.beam((-0.8, 4.2, z + 4.4), (0.8, 4.2, z + 4.4), 0.08, 0.08, "yellow")
    spar(g, (0, -27.6, Z2), (0, -29.0, Z2 + 3.6), 0.06, 0.04, "white", 5)
    for x, y in ((-2.6, -16.8), (2.6, -16.8), (-2.8, -9.0), (2.8, -9.0), (-3.4, 11.6), (3.4, 11.6)):   # mushroom vents
        T.lathe(g, x, y, [(0.16, z), (0.16, z + 0.55), (0.36, z + 0.60), (0.0, z + 0.86)], 7, "yellow", shades=(1.0, 0.8, 1.0))
    for s in (-1, 1):                            # life rafts in their cradles
        for y in (-7.0, 9.4):
            spar(g, (s * 4.35, y - 0.62, z + 0.42), (s * 4.35, y + 0.62, z + 0.42), 0.36, 0.36, "white", 8)
            g.face([(s * 4.35 + 0.36 * math.cos(T.TAU * (i + 0.5) / 8), y - 0.62, z + 0.42 + 0.36 * math.sin(T.TAU * (i + 0.5) / 8)) for i in range(8)], "white", (0, -1, 0))
            T.bx(g, s * 4.35 - 0.3, s * 4.35 + 0.3, y - 0.3, y + 0.3, z, z + 0.14, "black", 1.0)
        F = side(s)
        rails(g, F, *sorted((s * -6.0, s * 2.8)), z, -0.45)
