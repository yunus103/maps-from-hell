# Nusretiye Camii (1826, Krikor Balyan). Measured on refs 01, 02 and 09 with the dome (15.4 m) as the ruler:
#   plinth 3.3, lower cornice 8.5, main cornice 13.3, pier cornice 17.2, arch springing 14.2, tympanum radius 6.5,
#   archivolt 7.7, pierced balustrade 8.5, drum 21.9 .. 26.8 with 20 bays, dome rise 6.2 (top 33), minaret cones 40 .. 48.
# Local frame: origin = hall centre, +y = the entrance front (Meclis-i Mebusan), -y = qibla (the sea), z = 0 ground.
import math

from mathutils import Vector

import lm_lib
from tp_parts import (B, TAU, UP, GOLD, SLOT, SQ8, RECTS, Fr, Op, level, mul, alem, arch_ring, bench, blob, bx, column, cornice, crescent, dark, edges, fill,
                      finial, flat, frame_of, glazed, hip_roof, img, lathe, lead_cell, lead_dome, lead_strip, mould, obox, octagon,
                      offset, pave, pic, poplar, railing_run, rbox, rect, slab, squircle, star, street_lamp, string_course, tex_poly, wall_open,
                      window)

STONE = ("ashlar", 4.8, (1.0, 0.955, 0.86))        # warm cream limestone
MARBLE = ("ashlar", 4.8, (1.0, 0.985, 0.94))       # the kasr's paler marble, larger blocks
LEAD = (0.80, 0.90, 1.0)                           # light blue-grey lead
T = "trim"
Z1, Z2, Z3, Z4 = 3.3, 8.5, 13.3, 17.2              # plinth, lower, main and pier cornices
WD = 8.9                                           # wall plane (distance from the centre)
PI, PO, PC = 6.6, 10.0, 0.8                        # corner piers: inner edge, outer face, chamfer
ZS, RT = 14.2, 6.5                                 # arch springing, tympanum radius
DR, DZ0, DZ1 = 7.55, 21.95, 26.8                   # drum
MIN = [(-14.9, 6.4), (14.9, 6.4)]
APSE = [(-5.9, -WD), (-5.9, -10.4), (-3.1, -14.6), (3.1, -14.6), (5.9, -10.4), (5.9, -WD)]
SAD = (-23.0, 18.6)
KX0, KX1, KY0, KY1 = 11.4, 19.6, 8.6, 17.0         # kasr pavilion (right one)
FX, FY0, FY1, GATE = 27.0, -21.0, 22.6, 3.2        # precinct fence


def hall_ring():
    q = [(PO, -PO + PC), (PO, -PI), (WD, -PI), (WD, PI), (PO, PI), (PO, PO - PC)]
    out = []
    for k in range(4):
        c, s = [(1, 0), (0, 1), (-1, 0), (0, -1)][k]
        out += [(x * c - y * s, x * s + y * c) for x, y in q]
    return out


def body(g):
    ring = hall_ring()
    # plinth, walls, cornices all around the piers
    for F, L in edges(offset(ring, 0.18)):
        rect(g, F, 0, L, -0.6, Z1, 0, STONE, 0.93)
    mould(g, ring, [(0.18, Z1 - 0.25), (0.34, Z1 - 0.12), (0.34, Z1 + 0.06), (0.0, Z1 + 0.2)], T)
    for F, L in edges(ring):
        rect(g, F, 0, L, Z1, Z3, 0, STONE, au=F.o.x + F.o.y)
    mould(g, ring, cornice(Z2, 0.55, 0.42), T)
    mould(g, ring, cornice(Z3, 0.7, 0.74), T)          # carries the arches (they stand 0.7 out)
    # piers above the main cornice
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = [(PO, PI), (PO, PO - PC), (PO - PC, PO), (PI, PO), (PI, PI)]
            p = [(x * sx, y * sy) for x, y in p]
            if sx * sy < 0:
                p = p[::-1]
            for F, L in edges(p):
                rect(g, F, 0, L, Z3 + 0.6, Z4, 0, STONE)
            mould(g, p, cornice(Z4 - 0.1, 0.75, 0.62), T)
            flat(g, offset(p, 0.05), Z4 + 0.62, T)
            turret(g, sx * 8.35, sy * 8.35, Z4 + 0.6)
    # paired pilasters on the piers, one storey each
    for nx, ny in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        F = frame_of(0, 0, nx, ny, PO)
        for s in (-1, 1):
            for a in (7.05, 8.6):
                for z0, z1 in ((Z1 + 0.25, Z2 + 0.1), (Z2 + 0.6, Z3 + 0.1), (Z3 + 0.75, Z4)):
                    obox(g, F, s * a - 0.33, s * a + 0.33, z0, z1, 0, 0.13, T, shade=0.97, skip=("back", "bottom", "top"))
    # clerestory between the lower and main cornices, arches and tympana above
    for nx, ny in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        F = frame_of(0, 0, nx, ny)
        if ny != -1:
            for a in (-4.8, -1.6, 1.6, 4.8):
                window(g, F, a, 1.05, Z2 + 1.35, Z2 + 3.9, WD, t=0.2, p=0.14)
        big_arch(g, F, ny == -1)
    # lead over the corners, up to the drum
    flat(g, [(-8.5, -8.5), (8.5, -8.5), (8.5, 8.5), (-8.5, 8.5)], Z4, ("lead", 2.4, LEAD), 0.85)


def big_arch(g, F, apse):
    """Giant arch of one side: recessed tympanum, stepped archivolt with corbels, cartouche, pierced balustrade,
    lead vault running back into the drum."""
    D0, D1, D2, D3 = 8.45, 8.95, 9.35, 9.6
    arc = [(RT * math.cos(math.pi * i / 16), ZS + RT * math.sin(math.pi * i / 16)) for i in range(17)]
    pts = [(-RT, Z3 + 0.5), (RT, Z3 + 0.5)] + arc
    tex_poly(g, [F.p(a, z, D0) for a, z in pts], pts, STONE, tuple(F.n), 1.0, vcuts=(ZS + 4.2,))
    flat_z = Z3 + 0.728                                                   # meets the top of the cornice slope
    g.face([F.p(-PI, flat_z, D0 - 0.1), F.p(PI, flat_z, D0 - 0.1), F.p(PI, flat_z, WD), F.p(-PI, flat_z, WD)], T, (0, 0, 1))
    if apse:
        for a in (-2.9, 0.0, 2.9):
            window(g, F, a, 1.15, 17.5, 19.9 if a else 20.2, D0, t=0.22, lite=True)
    else:
        for a in (-4.7, -2.35, 0.0, 2.35, 4.7):
            window(g, F, a, 1.0, 14.55, 16.6, D0, t=0.2, p=0.16)
            if abs(a) < 4:
                blob(g, F, a, 16.98, D0 + 0.1, 0.42, 0.16, 0.14, 3, 2, T)
        for a in (-2.55, 0.0, 2.55):
            window(g, F, a, 1.1, 17.65, 19.75 if a else 20.0, D0, t=0.2, lite=True)
    op = Op(0, 2 * RT, Z3 + 0.6, ZS, RT, seg=16)
    arch_ring(g, F, op, 0.42, D0, D1, T, 0.94, outer=False)
    arch_ring(g, F, op, 0.42, D1, D2, T, 1.0, grow=0.42, outer=False)
    arch_ring(g, F, op, 0.36, D2 - 0.02, D3, T, 1.03, grow=0.84)
    # corbel ring under the outer steps
    n = 13
    for k in range(1, 1 if apse else n):
        t = math.pi * k / n
        r0, r1 = RT + 0.16, RT + 0.44
        e = Vector(F.u) * math.cos(t) + UP * math.sin(t)
        s = -Vector(F.u) * math.sin(t) + UP * math.cos(t)
        c = Vector(F.p(0, ZS, 0))
        P = lambda r, w, o: tuple(c + e * r + s * w + F.n * o)
        w, o0, o1 = 0.27, D1, D2 - 0.05
        g.face([P(r0, -w, o1), P(r0, w, o1), P(r1, w, o1), P(r1, -w, o1)], T, tuple(F.n), None, 1.02)
        g.face([P(r0, -w, o0), P(r0, w, o0), P(r0, w, o1), P(r0, -w, o1)], T, tuple(-e), None, 0.72)
        for q in (-1, 1):
            g.face([P(r0, w * q, o0), P(r1, w * q, o0), P(r1, w * q, o1), P(r0, w * q, o1)], T, tuple(s * q), None, 0.85)
    # pierced balustrade riding the arch, with its rail
    R0, R1, n, t0 = RT + 1.18, RT + 2.0, 12, math.radians(13)
    P = lambda r, t, o: F.p(r * math.cos(t), ZS + r * math.sin(t), o)
    for i in range(n):
        a, b = math.pi - t0 - (math.pi - 2 * t0) * i / n, math.pi - t0 - (math.pi - 2 * t0) * (i + 1) / n
        pic(g, [P(R0, a, D2 - 0.02), P(R0, b, D2 - 0.02), P(R1, b, D2 - 0.02), P(R1, a, D2 - 0.02)], "guilloche", 1.0, True,
            crop=(0.5 * (i % 2), 0, 0.5 * (i % 2) + 0.5, 1))
        rad = Vector(F.u) * math.cos((a + b) / 2) + UP * math.sin((a + b) / 2)
        q = [(R1 - 0.02, D2 + 0.1), (R1 + 0.13, D2 + 0.1), (R1 + 0.13, D2 - 0.14), (R1 - 0.02, D2 - 0.14)]
        for (r0, o0), (r1, o1), m, k in zip(q, q[1:], (F.n, rad, -F.n), (1.03, 1.0, 0.9)):
            g.face([P(r0, a, o0), P(r0, b, o0), P(r1, b, o1), P(r1, a, o1)], T, tuple(m), None, k)
    # cartouche on the crown
    zc = ZS + RT + 0.75
    blob(g, F, 0, zc, D3 + 0.02, 0.62, 1.05, 0.26, 4, 4, T, 1.04)
    blob(g, F, 0, zc + 0.12, D3 + 0.2, 0.34, 0.55, 0.16, 4, 3, "stone_light", 0.95)
    for q in (-1, 1):
        blob(g, F, q * 0.62, zc + 0.55, D3, 0.26, 0.26, 0.2, 3, 3, T)
        blob(g, F, q * 0.5, zc - 0.62, D3, 0.2, 0.3, 0.17, 3, 3, T)
    # vault: from the arch back into the drum
    n = 16
    R = RT + 1.2
    a, b = [], []
    for i in range(n + 1):
        t = math.pi * i / n
        x = R * math.cos(t)
        inn = math.sqrt(max(0.0, 7.95 ** 2 - x * x)) - 0.25
        a.append(F.p(x, ZS + R * math.sin(t), D3 - 0.3))
        b.append(F.p(x, ZS + R * math.sin(t), max(1.2, min(inn, D3 - 0.8))))
    lead_strip(g, a, b, LEAD, lambda i: tuple(Vector(F.u) * math.cos(math.pi * (i + 0.5) / n) + UP * math.sin(math.pi * (i + 0.5) / n)), 1.9, 0.95, True)


def turret(g, x, y, z):
    """Bulbous baroque corner turret: gadrooned bowl, tapering windowed body, bell-shaped lead cap, gilded finial."""
    sq = squircle(5.0)
    gad = lambda t: sq(t) * (1.0 - 0.06 * (round(t * 16 / TAU) % 2))
    lathe(g, x, y, [(1.5, z), (1.94, z + 0.32), (2.09, z + 0.82), (1.94, z + 1.32), (1.62, z + 1.72)], 16, T, False, 1.0, gad,
          shades=[0.72, 0.88, 1.0, 1.03])
    lathe(g, x, y, [(1.6, z + 1.66), (1.72, z + 1.86), (1.46, z + 1.98)], 12, T, False, 1.0, sq, th=SQ8)
    prof = [(1.48, z + 1.96), (1.30, z + 2.9), (1.16, z + 4.1)]
    lathe(g, x, y, prof, 12, T, False, 0.98, sq, shades=[0.94, 1.0], th=SQ8)
    lathe(g, x, y, [(1.14, z + 4.0), (1.5, z + 4.3), (1.5, z + 4.5), (1.3, z + 4.56)], 12, T, False, 1.0, sq, th=SQ8)
    zc = z + 4.54
    cap = [(1.42, zc), (0.98, zc + 0.36), (0.56, zc + 0.95), (0.27, zc + 1.5)]
    rows = [[(x + r * sq(t) * math.cos(t), y + r * sq(t) * math.sin(t), h) for t in SQ8] for r, h in cap]
    for A, C in zip(rows, rows[1:]):
        for i in range(8):
            k = (i + 1) % 8
            lead_cell(g, [A[i], A[k], C[k], C[i]], i, LEAD, None, True, 0.95)
    lathe(g, x, y, [(0.40, zc + 1.44), (0.40, zc + 1.56), (0.0, zc + 1.58)], 6, T)
    finial(g, x, y, zc + 1.54, 1.3)
    for nx, ny in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        F = frame_of(x, y, nx, ny)
        s = lambda h: 1.30 + (1.16 - 1.30) * (h - 2.9) / 1.2 if h > 2.9 else 1.48 + (1.30 - 1.48) * (h - 1.96) / 0.94
        for name, w, h0, h1, o in ((None, 0.92, 2.22, 3.95, 0.05), ("win_nus", 0.66, 2.34, 3.8, 0.09)):
            q = [F.p(-w / 2, z + h0, s(h0) + o), F.p(w / 2, z + h0, s(h0) + o), F.p(w / 2, z + h1, s(h1) + o), F.p(-w / 2, z + h1, s(h1) + o)]
            if name:
                pic(g, q, name)
            else:
                op = Op(0, w, h0, h1 - w / 2, seg=6)
                g.face([F.p(a, z + h, s(h) + o) for a, h in op.outline()], "white", tuple(F.n))


def drum(g):
    """Tall drum: 20 arched windows between engaged columns, a cornice broken out over every column, gilded finials;
    the ribbed lead dome and its great alem."""
    lathe(g, 0, 0, [(7.95, 14.5), (7.95, DZ0)], 24, "steel", True, (0.95, 1.05, 1.12))
    lathe(g, 0, 0, [(7.95, DZ0 - 0.08), (8.35, DZ0 + 0.1), (8.35, DZ0 + 0.34), (DR - 0.05, DZ0 + 0.46)], 24, T, True)
    n = 20
    for i in range(n):
        t0, t1 = TAU * (i - 0.5) / n, TAU * (i + 0.5) / n
        p, q = (DR * math.cos(t0), DR * math.sin(t0)), (DR * math.cos(t1), DR * math.sin(t1))
        F, L = edges([p, q], False)[0]
        rect(g, F, 0, L, DZ0 + 0.4, DZ1 - 0.6, 0, STONE, 1.0, au=1.2 * i)
        window(g, F, L / 2, 1.08, DZ0 + 0.95, DZ0 + 3.72, 0.0, t=0.17, lite=True)
        # engaged column on the corner, its block of cornice and the finial
        c, s = math.cos(t1), math.sin(t1)
        lathe(g, c * (DR + 0.12), s * (DR + 0.12), [(0.5, DZ0 + 0.42), (0.36, DZ0 + 0.8), (0.33, DZ1 - 1.15), (0.52, DZ1 - 0.75)], 3, T,
              True, 1.0, a0=t1 - math.pi / 2, span=math.pi)
        rbox(g, (c * (DR + 0.42), s * (DR + 0.42)), (-s, c), 0.56, 0.6, DZ1 - 0.78, DZ1 + 0.12, T, 1.0, True)
        finial(g, c * (DR + 0.5), s * (DR + 0.5), DZ1 + 0.1, 1.45, double=True)
    lathe(g, 0, 0, [(DR - 0.05, DZ1 - 0.68), (DR + 0.62, DZ1 - 0.24), (DR + 0.62, DZ1 - 0.02), (DR - 0.3, DZ1 + 0.08)], 24, T, True)
    top = lead_dome(g, 0, 0, DZ1 + 0.02, DR - 0.05, 6.2, 32, 6, LEAD, p=1.12)
    lathe(g, 0, 0, [(1.05, top - 0.16), (0.86, top + 0.05), (0.5, top + 0.18)], 12, "steel", True)
    alem(g, 0, 0, top + 0.05, 1.55, (1.0, 0.35), 8)


def apse(g):
    """Five-sided mihrab projection: two window storeys between pilasters, semidome."""
    for (F, L), k in zip(edges(APSE, False), range(5)):
        rect(g, F, 0, L, -0.6, Z3, 0, STONE, au=7.3 * k)
        if k in (1, 2, 3):
            w = 1.3
            window(g, F, L / 2, w, 4.3, 6.6, 0, "win_grille", t=0.24, p=0.12, rise=0, hood=0.14)
            window(g, F, L / 2, 1.2, Z2 + 1.3, Z2 + 3.95, 0, t=0.2, p=0.14)
            blob(g, F, L / 2, 7.35, 0.05, 0.75, 0.32, 0.12, 4, 3, T)
        for a in (0.35, L - 0.35):
            for z0, z1 in ((Z1 + 0.22, Z2 - 0.02), (Z2 + 0.6, Z3 - 0.02)):
                if L > 2:
                    obox(g, F, a - 0.28, a + 0.28, z0, z1, 0, 0.12, T, shade=0.97, skip=("back", "bottom", "top"))
    mould(g, APSE, [(0.0, Z1 - 0.3), (0.2, Z1 - 0.12), (0.2, Z1 + 0.06), (0.0, Z1 + 0.2)], T, False)
    mould(g, APSE, cornice(Z2, 0.55, 0.36), T, False)
    mould(g, APSE, cornice(Z3, 0.7, 0.52), T, False)
    flat(g, offset(APSE, 0.05, False), Z3 + 0.71, "steel")
    lathe(g, 0, -WD, [(5.75, Z3 + 0.7), (5.75, Z3 + 1.0), (5.55, Z3 + 1.04)], 20, T, True, a0=math.pi, span=math.pi)
    lead_dome(g, 0, -WD, Z3 + 1.0, 5.6, 3.7, 20, 6, LEAD, a0=math.pi, span=math.pi)
    finial(g, 0, -WD - 1.2, Z3 + 4.55, 1.5)


def side(g, sx):
    """Side gallery of one flank: blind arches in the plinth, four great red-brown windows, three lead domelets with
    gilded finials, the scrolled lead buttress; behind it the two-storey link to the kasr."""
    x0, x1 = WD + 0.5, 13.0
    ya, yb, yc = -6.5, 3.4, KY0 + 0.2
    ring = [(x0, ya), (x1, ya), (x1, yb), (x0, yb)] if sx > 0 else [(-x0, yb), (-x1, yb), (-x1, ya), (-x0, ya)]
    E = edges(ring)
    long_i = 1
    for i, (F, L) in enumerate(E):
        if i == 3:
            continue
        if i == long_i:
            n = 4
            low = [Op(L * (k + 0.5) / n, 1.5, 0.5, 1.75, 0.62, seg=6, back=dark("wood_dark", 0.42)) for k in range(n)]
            wall_open(g, F, 0, L, -0.6, Z1, 0.0, low, STONE, 0.35, shade=0.95)
            big = [Op(L * (k + 0.5) / n, 1.95, Z1 + 0.62, Z1 + 3.45, seg=8, back=glazed("win_nus", 1.05)) for k in range(n)]
            wall_open(g, F, 0, L, Z1, Z2, 0.0, big, MARBLE, 0.34, rev=T, rev_shade=0.75)
            for op in big:
                arch_ring(g, F, Op(op.a, op.w, op.zs, op.zs, op.rise, seg=8), 0.2, 0, 0.1, "white", 1.0, legs=False, inner=False)
            for k in range(n + 1):
                a = min(max(L * k / n, 0.2), L - 0.2)
                p = F.p(a, 0, 0.12)
                column(g, p[0], p[1], Z1 + 0.6, Z1 + 3.4, 0.15, "white")
                obox(g, F, a - 0.24, a + 0.24, Z1 + 3.4, Z1 + 3.6, 0, 0.36, "white", skip=("back",))
            obox(g, F, 0, L, Z1 + 0.44, Z1 + 0.6, 0, 0.32, "white", skip=("back",))
        else:
            rect(g, F, 0, L, -0.6, Z2, 0, STONE)
    op_ring = ring[:4]
    mould(g, op_ring, [(0.0, Z1 - 0.26), (0.18, Z1 - 0.12), (0.18, Z1 + 0.06), (0.0, Z1 + 0.18)], T)
    mould(g, op_ring, cornice(Z2, 0.5, 0.4), T)
    flat(g, offset(op_ring, 0.03), Z2 + 0.52, ("lead", 2.4, LEAD), 0.9)
    cx = sx * (x0 + x1) / 2
    for y in (-3.7, -0.9, 1.9):
        lathe(g, cx, y, [(1.3, Z2 + 0.5), (1.3, Z2 + 0.72)], 10, T, False)
        top = lead_dome(g, cx, y, Z2 + 0.7, 1.28, 0.95, 10, 3, LEAD)
        finial(g, cx, y, top - 0.05, 1.25)
    # scroll buttress against the corner pier
    prof = [(x1 - 0.1, Z2 + 0.5), (x1 - 0.3, Z2 + 0.85), (x1 - 1.1, Z2 + 1.05), (x1 - 1.9, Z2 + 1.6), (x1 - 2.3, Z2 + 2.5), (x1 - 2.9, Z2 + 2.75), (x0, Z2 + 2.6)]
    ys = (ya + 0.05, ya + 0.75)
    for (xa, za), (xb, zb) in zip(prof, prof[1:]):
        lead_cell(g, [(sx * xa, ys[0], za), (sx * xa, ys[1], za), (sx * xb, ys[1], zb), (sx * xb, ys[0], zb)], 0, LEAD, (sx * 0.5, 0, 1), False, 0.95)
    for y, ny in ((ys[0], -1), (ys[1], 1)):
        for (xa, za), (xb, zb) in zip(prof, prof[1:]):
            g.face([(sx * xa, y, Z2 + 0.45), (sx * xb, y, Z2 + 0.45), (sx * xb, y, zb), (sx * xa, y, za)], T, (0, ny, 0), None, 0.95)
    # link block, two storeys
    ring = [(x0, yb), (x1, yb), (x1, yc), (x0, yc)] if sx > 0 else [(-x0, yc), (-x1, yc), (-x1, yb), (-x0, yb)]
    H = 11.0
    for i, (F, L) in enumerate(edges(ring)):
        if i == 3:
            continue
        rect(g, F, 0, L, -0.6, H, 0, MARBLE)
        if i == 1:
            window(g, F, L / 2, 2.0, Z1 + 0.62, Z1 + 4.4, 0, t=0.2, p=0.13)
            for a in (L / 2 - 1.15, L / 2 + 1.15):
                window(g, F, a, 0.95, Z2 + 0.75, Z2 + 2.35, 0, "win_kasr", t=0.16, p=0.1, rise=0, hood=0.1)
        elif (i == 0) == (sx > 0):
            window(g, F, L / 2, 0.95, Z2 + 0.95, Z2 + 2.4, 0, "win_kasr", t=0.16, p=0.1, rise=0)
    mould(g, ring, string_course(Z2 - 0.1, 0.35, 0.16), T)
    mould(g, ring, cornice(H - 0.55, 0.6, 0.45), T)
    hip_roof(g, min(sx * x0, sx * x1), max(sx * x0, sx * x1), yb, yc, H + 0.06, 0.9, 0.5, LEAD, None)


def pavilion(g, sx):
    """Kasr pavilion (hünkâr mahfili): ground-floor arcade of round arches with sunburst grilles, red-brown sashes
    between pilasters upstairs, low lead hip roof with its gilded finial."""
    x0, x1 = (KX0, KX1) if sx > 0 else (-KX1, -KX0)
    ring = [(x0, KY0), (x1, KY0), (x1, KY1), (x0, KY1)]
    ZF, H = 5.35, 10.3

    def arc_back(gg, F, op, o):
        # shaded arcade behind the arch: back wall, red-brown transom, sunburst fanlight in the head
        fill(gg, F, op, o - 0.02, "wood_dark", 0.55, 0.05)
        obox(gg, F, op.a - op.w / 2, op.a + op.w / 2, op.zs - 0.2, op.zs, o, o + 0.24, "oxblood", skip=("back", "left", "right"))
        img(gg, F, "fanlight", op.a, op.zs, op.w, op.rise, o + 0.14)
        obox(gg, F, op.a - 0.05, op.a + 0.05, op.z0, op.zs, o + 0.02, o + 0.1, "oxblood", skip=("back", "bottom"))
    for i, (F, L) in enumerate(edges(ring)):
        n = 3
        inner = (i == 3 and sx > 0) or (i == 1 and sx < 0)
        rect(g, F, 0, L, -0.6, 0.45, 0.12, STONE, 0.9)
        # the inner flank: the portico covers all but its outer bay
        ops = [] if i == 0 else [Op(L * (k + 0.5) / n, L / n - 0.72, 0.45, 3.15, seg=6, back=arc_back) for k in range(n) if not inner or k == (0 if sx > 0 else 2)]
        wall_open(g, F, 0, L, 0.45, ZF, 0, ops, MARBLE, 0.34, rev="white", rev_shade=0.72)   # < corner pier: recesses of two sides must not meet
        for op in ops:
            arch_ring(g, F, Op(op.a, op.w, op.zs, op.zs, op.rise, seg=6), 0.17, 0, 0.09, "white", 1.0, legs=False, inner=False)
        if ops:
            for k in range(n + 1):
                if inner and k not in ((0, 1) if sx > 0 else (2, 3)):
                    continue
                a = min(max(L * k / n, 0.3), L - 0.3)
                obox(g, F, a - 0.24, a + 0.24, 0.45, 2.85, 0, 0.1, "white", skip=("back", "bottom", "top"))
                obox(g, F, a - 0.33, a + 0.33, 2.85, 3.15, 0, 0.16, "white", skip=("back",))
        rect(g, F, 0, L, ZF, H, 0, MARBLE)
        m = 4 if not inner else 3
        for k in range(m):
            a = L * (k + 0.5) / m
            if (i == 0 and k in (0, m - 1)) or (inner and k != (0 if sx > 0 else m - 1)):
                continue
            window(g, F, a, 1.1, 6.55, 8.75, 0, "win_kasr", t=0.17, p=0.1, rise=0, hood=0.12 if i else None, lite=not i)
        for k in range(m + 1):
            a = min(max(L * k / m, 0.22), L - 0.22)
            obox(g, F, a - 0.19, a + 0.19, ZF + 0.42, 9.46, 0, 0.09, "white", skip=("back", "bottom", "top"))
    mould(g, ring, string_course(ZF - 0.05, 0.45, 0.2), "white")
    mould(g, ring, cornice(9.35, 0.9, 0.5), "white")
    top = hip_roof(g, x0, x1, KY0, KY1, H, 1.9, 0.75, LEAD, "wood_mid", "steel", 0.16)
    finial(g, top[0], top[1], top[2] - 0.08, 1.6)


def portico(g):
    """Raised entrance loggia between the pavilions: marble stair, five round arches on columns, pierced parapet, the
    portal with its gilded kitabe under a cartouche, lead domelets."""
    X, y0, y1, zf, H = KX0, WD, 13.6, 1.75, 7.7
    F = frame_of(0, y1, 0, 1)
    rect(g, F, -X, -2.6, -0.6, zf, 0, STONE, 0.95)
    rect(g, F, 2.6, X, -0.6, zf, 0, STONE, 0.95)
    flat(g, [(-X, y0), (X, y0), (X, y1 - 0.5), (-X, y1 - 0.5)], zf, ("setts", 4.0, (1.0, 0.97, 0.9)))
    n = 8
    for k in range(n):       # stair: its top tread carries on from the threshold, its ends stand inside the cheek walls
        z = zf * (n - k) / n
        obox(g, F, -2.6, 2.6, z - zf / n - 0.02, z, 0.36 * k, 0.36 * (k + 1), "white", shade=0.96, skip=("back", "bottom", "left", "right"))
    for s in (-1, 1):
        obox(g, F, s * 2.6 - 0.18, s * 2.6 + 0.18, -0.5, zf + 0.35, 0, 1.4, "white")
        obox(g, F, s * 2.6 - 0.18, s * 2.6 + 0.18, -0.5, zf - 0.45, 1.4, 2.95, "white")
    m = 5
    bay = 2 * X / m
    ops = [Op(-X + bay * (k + 0.5), bay - 0.9, zf, 4.9, 1.72, seg=10) for k in range(m)]
    wall_open(g, F, -X, X, zf, H - 0.4, 0, ops, MARBLE, 0.5, rev="white", rev_shade=0.82)
    Fi = frame_of(0, y1 - 0.5, 0, -1)
    for k in range(m):   # inner face of the arcade
        rect(g, Fi, -X + bay * k, -X + bay * k + 0.45, zf, 6.7, 0, "stone_light", 0.6)
        rect(g, Fi, -X + bay * (k + 1) - 0.45, -X + bay * (k + 1), zf, 6.7, 0, "stone_light", 0.6)
    for op in ops:
        arch_ring(g, F, Op(op.a, op.w, op.zs, op.zs, op.rise, seg=10), 0.24, 0, 0.12, "white", legs=False, inner=False)
        blob(g, F, op.a, op.top + 0.1, 0.16, 0.2, 0.34, 0.14, 3, 3, "white")
        if abs(op.a) > 0.1:
            railing_run(g, F.p(op.a + op.w / 2, 0, -0.25), F.p(op.a - op.w / 2, 0, -0.25), zf, 0.95, 1.4, 1.0, True, "lattice")
    for k in range(m + 1):
        a = -X + bay * k
        for d in ((0,) if k in (0, m) else (-0.22, 0.22)):
            p = F.p(max(-X + 0.25, min(X - 0.25, a + d)), 0, 0.14)
            column(g, p[0], p[1], zf, 4.72, 0.18, "white", base=True)
        obox(g, F, max(-X, a - 0.5), min(X, a + 0.5), 4.72, 4.92, 0, 0.42, "white", skip=("back",))
    mould(g, [(X, y1), (-X, y1)], cornice(H - 0.55, 0.65, 0.5), T, False)
    g.face([(-X, y0, H - 0.6), (X, y0, H - 0.6), (X, y1 - 0.4, H - 0.6), (-X, y1 - 0.4, H - 0.6)], "stone", (0, 0, -1), None, 0.55)
    flat(g, [(-X, y0), (X, y0), (X, y1), (-X, y1)], H + 0.1, ("lead", 2.4, LEAD), 0.9)
    for x, r in ((-7.8, 1.75), (0.0, 1.95), (7.8, 1.75)):
        lathe(g, x, 11.3, [(r + 0.05, H + 0.08), (r + 0.05, H + 0.5), (r - 0.05, H + 0.55)], 12, T, False)
        top = lead_dome(g, x, 11.3, H + 0.5, r, r * 0.72, 12, 3, LEAD)
        finial(g, x, 11.3, top - 0.05, 1.35)
    # portal on the hall wall
    W = frame_of(0, 0, 0, 1, WD)
    # it stands out from the wall, so the plinth and its moulding die into the jambs
    door = Op(0, 2.1, zf, zf + 2.55, 0.5, seg=8)
    fill(g, W, door, 0.38, "wood_mid", 0.8)
    obox(g, W, -0.04, 0.04, zf, zf + 3.0, 0.38, 0.43, "wood_dark", skip=("back",))
    for s in (-1, 1):
        for z0, z1 in ((0.25, 1.05), (1.25, 2.35)):
            obox(g, W, s * 0.52 - 0.34, s * 0.52 + 0.34, zf + z0, zf + z1, 0.38, 0.42, "wood_mid", shade=1.1, skip=("back",))
    arch_ring(g, W, door, 0.34, 0.0, 0.56, "white", inner=True)
    obox(g, W, -1.65, 1.65, zf + 3.42, zf + 3.6, 0.0, 0.6, "white", skip=("back",))
    obox(g, W, -1.38, 1.38, zf + 3.64, zf + 4.62, 0.0, 0.16, "white", skip=("back", "bottom"))
    img(g, W, "kitabe_nus", 0, zf + 3.73, 2.4, 0.80, 0.19)
    for s in (-1, 1):
        for a in (4.4, 8.2):
            window(g, W, s * a, 1.35, Z1 + 0.42, Z1 + 2.35, 0, "win_grille", t=0.2, p=0.12, rise=0, hood=0.12, sill=False)


def minaret(g, x, y):
    """Slender fluted shaft on a bulbous gadrooned base, two lobed baroque balconies, long dark lead cone."""
    fl = star(8, 0.07)
    sq = squircle(6)
    # square foot standing in the corner behind the pavilion
    bx(g, x - 1.35, x + 1.35, y - 1.35, y + 1.35, -0.6, 11.3, T, 0.98)
    ring = [(x - 1.35, y - 1.35), (x + 1.35, y - 1.35), (x + 1.35, y + 1.35), (x - 1.35, y + 1.35)]
    for z in (Z1, Z2):
        mould(g, ring, string_course(z - 0.1, 0.4, 0.16), T)
    mould(g, ring, cornice(10.75, 0.7, 0.35), T)
    gad = lambda t: 1.0 - 0.07 * (round(t * 16 / TAU) % 2)
    lathe(g, x, y, [(1.05, 11.4), (1.43, 11.8), (1.5, 12.35), (1.2, 13.15), (0.98, 13.6)], 16, T, False, 1.0, gad,
          shades=[0.76, 0.97, 1.02, 0.96])
    lathe(g, x, y, [(0.96, 13.5), (1.2, 13.75), (0.88, 13.95)], 12, T, False)
    lathe(g, x, y, [(0.88, 13.9), (0.80, 25.0)], 16, "white", False, 0.97, fl)

    def balcony(z, r):
        lobes = lambda t: 1.0 - 0.07 * (round(t * 12 / TAU) % 2)
        lathe(g, x, y, [(r, z - 2.2), (r + 0.18, z - 2.05), (r, z - 1.85)], 8, T, False)
        lathe(g, x, y, [(r * 1.02, z - 1.75), (r + 0.42, z - 0.95), (r + 0.3, z - 0.62), (r + 0.88, z + 0.12)], 12, T,
              False, 1.0, lobes, shades=[0.76, 0.96, 0.74])
        lathe(g, x, y, [(r + 0.8, z + 0.1), (r + 0.72, z + 0.45), (r + 0.92, z + 1.05), (r + 0.7, z + 1.14)], 12, "white", False, 1.0,
              lobes, shades=[0.88, 1.0, 1.0])
        flat(g, octagon(x, y, r + 0.72, 0, 12), z + 0.9, T, 0.62)
    balcony(27.0, 0.80)
    lathe(g, x, y, [(0.78, 27.0), (0.74, 31.6)], 16, "white", False, 0.97, fl)
    balcony(33.7, 0.74)
    lathe(g, x, y, [(0.72, 33.7), (0.69, 39.0)], 16, "white", False, 0.97, fl)
    lathe(g, x, y, [(0.72, 38.9), (0.95, 39.45), (0.95, 39.8), (0.86, 39.9)], 12, T, False)
    n = 12
    rows = [(0.90, 39.86), (0.62, 42.4), (0.34, 45.2), (0.10, 47.9)]
    for (r0, z0), (r1, z1) in zip(rows, rows[1:]):
        for i in range(n):
            a, b = TAU * i / n, TAU * (i + 1) / n
            lead_cell(g, [(x + r0 * math.cos(a), y + r0 * math.sin(a), z0), (x + r0 * math.cos(b), y + r0 * math.sin(b), z0),
                          (x + r1 * math.cos(b), y + r1 * math.sin(b), z1), (x + r1 * math.cos(a), y + r1 * math.sin(a), z1)], i, (0.40, 0.45, 0.52), None, True)
    alem(g, x, y, 47.7, 0.85, (1.0, 0.35), 6, bell=False)


def mosque(g):
    body(g)
    drum(g)
    apse(g)
    for s in (-1, 1):
        side(g, s)
        pavilion(g, s)
        hood(g, s)
    portico(g)
    for m in MIN:
        minaret(g, *m)


def hood(g, sx):
    """The sultan's door on the outer flank of the pavilion: double leaf between piers, under a canopy whose carved
    red-brown edge rises over the door and dips on both sides (refs/nusretiye/05)."""
    F = frame_of(sx * KX1, 0, sx, 0)
    a, z, n = sx * (KY0 + KY1) / 2, 4.5, 14
    bump = lambda u, w: math.exp(-(u / w) ** 2)
    out, inn = [], []
    for i in range(n + 1):
        t = math.pi * i / n
        u, v = math.cos(t), math.sin(t)
        out.append(Vector(F.p(a + 2.15 * u, z + 0.55 * bump(u, 0.45) + 0.42 * u ** 4, 0.02 + 1.85 * v ** 0.75)))
        inn.append(Vector(F.p(a + 1.85 * u, z + 0.95 + 0.4 * bump(u, 0.5), 0.02)))
    H, R = UP * 0.3, UP * 0.38
    for i in range(n):
        p, q, r, s = out[i], out[i + 1], inn[i], inn[i + 1]
        m = (p + q) / 2 - Vector(F.p(a, z, 0))
        m = (m.x, m.y, 0)
        lead_cell(g, [q + R, p + R, r, s], i, mul(LEAD, 0.8), (0, 0, 1), True)
        g.face([tuple(p), tuple(q), tuple(q + H), tuple(p + H)], "oxblood", m, None, 0.95)
        g.face([tuple(p + H), tuple(q + H), tuple(q + R), tuple(p + R)], "steel", m, None, 0.6)
        g.face([tuple(p), tuple(q), tuple(s - UP * 0.3), tuple(r - UP * 0.3)], "white", (0, 0, -1), None, 0.68)
    for s in (-1, 1):
        obox(g, F, a + s * 1.4 - 0.27, a + s * 1.4 + 0.27, 0.3, 5.1, 0.0, 0.42, "white", skip=("back", "bottom"))
        obox(g, F, a + s * 1.4 - 0.36, a + s * 1.4 + 0.36, 3.95, 4.3, 0.0, 0.54, "white", skip=("back",))
        obox(g, F, a + s * 0.5 - 0.48, a + s * 0.5 + 0.48, 0.45, 2.95, -0.24, -0.16, "wood_mid", skip=("back", "bottom", "top"))
        for z0, z1 in ((0.75, 1.55), (1.75, 2.7)):
            obox(g, F, a + s * 0.5 - 0.3, a + s * 0.5 + 0.3, z0, z1, -0.16, -0.12, "wood_mid", shade=1.2, skip=("back",))
    obox(g, F, a - 1.7, a + 1.7, -0.5, 0.3, 0.1, 1.0, "white", skip=("back", "bottom"), shade=0.95)


def fence_run(g, p0, p1, z=0.75, post=5.2):
    u = Vector((p1[0] - p0[0], p1[1] - p0[1], 0))
    L = u.length
    u.normalize()
    n = max(1, round(L / post))
    for i in range(n):
        a = (p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n)
        b = (p0[0] + (p1[0] - p0[0]) * (i + 1) / n, p0[1] + (p1[1] - p0[1]) * (i + 1) / n)
        pr = [(-0.24, -0.4), (-0.24, z - 0.12), (-0.31, z - 0.12), (-0.31, z), (0.31, z), (0.31, z - 0.12), (0.24, z - 0.12), (0.24, -0.4)]
        q = lambda p, o, h: (p[0] - u.y * o, p[1] + u.x * o, h)
        for k, ((o0, h0), (o1, h1)) in enumerate(zip(pr, pr[1:])):
            if k in (1, 5):                                                # a 7 cm underside just above the ground
                continue
            nr = (-u.y * (h0 - h1), u.x * (h0 - h1), o1 - o0)              # outward normal of the section's edge
            g.face([q(a, o0, h0), q(b, o0, h0), q(b, o1, h1), q(a, o1, h1)], "stone_light" if k in (0, 6) else T, nr, None, 0.98)
        railing_run(g, a, b, z, 1.75, 1.75)
    for p in (p0, p1):                              # piers close the notch where two runs meet at a corner
        rbox(g, p, (u.x, u.y), 0.34, 0.34, -0.5, z + 0.05, T, 1.0)
    for i in range(n + 1):
        p = (p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n)
        lathe(g, p[0], p[1], [(0.12, z), (0.15, z + 1.9), (0.0, z + 2.25)], 4, "khaki", False, (1.12, 1.05, 0.86), a0=math.pi / 4)


def court(g, P):
    """Precinct (rides the ground): paved front court, cream iron fence on a stone base, gate with the name plaque,
    şadırvan with its tent-like lead roof, poplars, benches, lamps."""
    X, Y0, Y1, G0 = FX, FY0, FY1, GATE
    pave(g, P, [(-X, Y0), (X, Y0), (X, Y1), (-X, Y1)], ("setts", 4.0, (1.0, 0.97, 0.92)), 0.06,
         holes=[[(-19.6, 8.6), (19.6, 8.6), (19.6, 17.0), (-19.6, 17.0)], [(-13, -7), (13, -7), (13, 9), (-13, 9)], [(-9.8, -8.9), (9.8, -8.9), (9.8, 9), (-9.8, 9)]])
    for p0, p1 in (((-X, Y0), (X, Y0)), ((X, Y0), (X, Y1)), ((-X, Y1), (-X, Y0)), ((X, Y1), (G0 + 4.6, Y1)), ((-G0 - 4.6, Y1), (-X, Y1))):
        fence_run(g, p0, p1)
    F = frame_of(0, Y1, 0, 1)
    for s in (-1, 1):
        level(g, P, lambda q, x=s * (G0 + 0.45): gate_pier(q, x, Y1), (s * (G0 + 0.45), Y1))
        xa, xb = sorted((s * (G0 + 0.9), s * (G0 + 4.6)))
        bx(g, xa, xb, Y1 - 0.3, Y1 + 0.3, -0.5, 2.35, "stone_light")
        bx(g, xa - 0.06, xb + 0.06, Y1 - 0.4, Y1 + 0.4, 2.35, 2.55, T, skip=())
    img(g, F, "plaque_nus", G0 + 2.66, 0.77, 3.0, 1.01, 0.34)               # stands behind the gate in reality, drivers could not read it there
    obox(g, F, -G0 - 4.14, -G0 - 1.18, 0.62, 2.0, 0.3, 0.35, "white", shade=0.98, skip=("back",))     # a plain raised panel on the other wall
    railing_run(g, (-G0, Y1), (G0, Y1), 0.12, 2.7, 1.6)
    level(g, P, sadirvan, SAD)
    for i, (px, py, h) in enumerate(((-23.6, 3.0, 17.0), (-23.0, -3.4, 15.0), (23.4, 1.6, 16.5), (23.2, -5.4, 14.5))):
        poplar(g, px, py, h, 1.55, i)
    for px in (-16.0, -8.5, 8.5, 16.0):
        street_lamp(g, px, 20.9, 3.6)
    for px, r in ((-13.0, 0.0), (-6.5, 0.0), (6.5, 0.0), (13.0, 0.0)):
        bench(g, px, 18.6, r)


def gate_pier(g, x, y):
    bx(g, x - 0.45, x + 0.45, y - 0.45, y + 0.45, -0.6, 3.35, "stone_light")
    mould(g, [(x - 0.45, y - 0.45), (x + 0.45, y - 0.45), (x + 0.45, y + 0.45), (x - 0.45, y + 0.45)], cornice(3.3, 0.4, 0.2), T)
    lathe(g, x, y, [(0.3, 3.7), (0.34, 3.95), (0.0, 4.25)], 8, T)
    finial(g, x, y, 4.15, 0.9)


def sadirvan(g):
    """Ablution fountain under a tent-like lead roof."""
    x, y = SAD
    lathe(g, x, y, [(3.0, -0.4), (3.0, 0.3), (0.0, 0.37)], 16, "stone_light", False)
    lathe(g, x, y, [(1.25, 0.36), (1.25, 1.7), (1.4, 1.75), (1.4, 1.9), (0.0, 2.1)], 8, "white", False)
    for i in range(8):
        t = TAU * (i + 0.5) / 8
        column(g, x + 2.45 * math.cos(t), y + 2.45 * math.sin(t), 0.36, 3.3, 0.13, "white")
    lathe(g, x, y, [(0.0, 3.32), (3.0, 3.3), (3.48, 3.48), (3.45, 3.72)], 16, "oxblood", True, shades=[0.7, 0.75, 1.0])
    prof = [(3.42, 3.7), (2.5, 4.35), (1.65, 5.2), (0.95, 6.3), (0.4, 7.5), (0.12, 8.1)]
    for (ra, za), (rb, zb) in zip(prof, prof[1:]):
        for i in range(16):
            a, b = TAU * i / 16, TAU * (i + 1) / 16
            lead_cell(g, [(x + ra * math.cos(a), y + ra * math.sin(a), za), (x + ra * math.cos(b), y + ra * math.sin(b), za), (x + rb * math.cos(b), y + rb * math.sin(b), zb),
                          (x + rb * math.cos(a), y + rb * math.sin(a), zb)], i, LEAD, None, True, 0.95)
    finial(g, x, y, 8.0, 1.5)


def cols(cl):
    r = PO + 0.2
    cl.box(0, 0, WD, WD, 14.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cl.box(sx * 8.4, sy * 8.4, 1.75, 1.75, 18.0)
        cl.box(sx * 11.2, 1.1, 1.9, 7.7, 9.0)
        cl.box(sx * (KX0 + KX1) / 2, (KY0 + KY1) / 2, (KX1 - KX0) / 2 + 0.12, (KY1 - KY0) / 2 + 0.12, 10.4)
        cl.box(sx * 14.9, 6.4, 1.4, 1.4, 12.0)
    cl.box(0, 11.2, 11.3, 2.5, 7.5)
    cl.box(0, 15.0, 2.8, 1.5, 1.2)
    cl.poly([(-5.9, -8.8), (-5.9, -10.4), (-3.1, -14.6), (3.1, -14.6), (5.9, -10.4), (5.9, -8.8)], 13.5)
    X, Y0, Y1 = FX, FY0, FY1
    cl.box(0, Y0, X + 0.2, 0.3, 2.6, follow=True)
    for s in (-1, 1):
        cl.box(s * X, (Y0 + Y1) / 2, 0.3, (Y1 - Y0) / 2 + 0.2, 2.6, follow=True)
        cl.box(s * (GATE + X) / 2, Y1, (X - GATE) / 2 + 0.3, 0.42, 2.6, follow=True)
    cl.box(0, Y1, GATE + 0.9, 0.46, 3.4, follow=True)
    cl.poly(octagon(*SAD, 3.0), 2.0)


def far(g):
    """Stand-in for the distance (inside the detailed model everywhere)."""
    bx(g, -8.6, 8.6, -8.3, 8.6, -0.5, 13.2, "trim", 0.95)
    for r0, z0, r1, z1, sw in ((7.6, 13.0, 7.4, 21.8, "trim"), (7.35, 21.8, 7.35, 26.7, "trim")):
        lathe(g, 0, 0, [(r0, z0), (r1, z1)], 10, sw, False)
    lathe(g, 0, 0, [(7.3, 26.7), (6.6, 29.0), (4.3, 31.6), (0.0, 32.85)], 10, "steel", True)
    for s in (-1, 1):
        x0, x1 = sorted((s * (KX0 + 0.95), s * (KX1 - 0.95)))
        bx(g, x0, x1, KY0 + 0.2, KY1 - 0.95, -0.5, 10.2, "trim", 0.95)
        bx(g, *sorted((s * 8.6, s * 12.5)), -6.2, 8.6, -0.5, 8.3, "trim", 0.95)
        x, y = s * 14.9, 6.4
        lathe(g, x, y, [(0.72, 11.0), (0.6, 39.5)], 4, "trim", False)
        lathe(g, x, y, [(0.6, 39.5), (0.0, 47.5)], 4, "steel", False, 0.7)
    lathe(g, 0, -WD, [(5.3, -0.5), (5.3, 13.4), (4.2, 16.0), (0.0, 17.4)], 6, "trim", False, 0.95, a0=math.pi, span=math.pi)
