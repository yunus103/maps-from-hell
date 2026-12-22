# Kılıç Ali Paşa Camii (1580-87, Mimar Sinan): the small Hagia Sophia, compressed into the ~20 m deep block. Ratios
# from refs 03 and 08 (dome top without alem = 1): flank cornice 0.51, great arch crown 0.70, square base 0.75, drum
# 0.84; minaret 1.4, its balcony at 75 %. Grey ashlar below, dark lead above: the opposite of cream Nusretiye.
# Local frame: origin KAP, +x = Tophane (the arcaded flank), +y = Kemeraltı Cd (the double portico), z = 0 the ground
# at the mosque. The court follows the ground.
import math

from mathutils import Vector

from tp_parts import (TAU, UP, Fr, Op, level, alem, arch_ring, bench, bx, column, cornice, cypress, edges, fill, finial, flat, frame_of, img, lathe,
                      lead_cell, lead_dome, lead_roof, lead_strip, mould, obox, octagon, offset, pave, rbox, rect, star,
                      street_lamp, string_course, tex_poly, wall_open, window)

# the game's sun is strongly yellow: these cool tints come out as weathered warm-grey ashlar
STONE = ("ashlar", 3.0, (0.56, 0.585, 0.65))
WALL = ("ashlar", 3.0, (0.53, 0.55, 0.61))
BAND = ("banded", 2.0, (0.74, 0.745, 0.76))
SLABS = ("ashlar", 4.8, (0.66, 0.68, 0.72))          # grey stone paving of the precinct
TINTS = {"concrete": (0.72, 0.77, 0.87), "stone_light": (0.80, 0.85, 0.93), "stone": (0.62, 0.68, 0.80)}
LEAD = (0.50, 0.56, 0.64)
CLAD = ("lead", 1.9, (0.44, 0.49, 0.56))
T = "concrete"
TS = (0.98, 0.93, 0.85)
X0, X1, Y0, Y1 = -0.8, 16.8, -10.7, 1.6            # hall
CX, CY = (X0 + X1) / 2, (Y0 + Y1) / 2
ZM, ZC = 5.3, 11.0                                 # storey course, main cornice
ZB, ZD = 16.0, 18.1                                # square base top, drum top
DR = 4.7
PY, OY = 3.5, 6.1                                  # inner portico front, porch column line
MIN = (-2.95, 0.1)
# the block's courtyard outline (outer face of the old generic wall, measured from city_courtyards)
RING = [(-29.58, -13.73), (20.44, -10.04), (24.9, -9.5), (25.56, -7.72), (30.0, 7.11), (-31.15, 7.11)]
GATE_X = -13.5                                     # street gate on Kemeraltı Cd, clear of the road sign at x = -7.4
PLAQUE = 30.0 - GATE_X + 4.6                       # the name plate west of it
SEBIL = (21.6, 5.9)
SAD = (-10.6, 1.2)
WH = 2.15


def honey(shade=1.0):
    def b(g, F, op, o):
        fill(g, F, op, o - 0.05, "metal", 0.8, 0.1)
        img(g, F, "win_kap", op.a, op.z0, op.w, op.top - op.z0, o, shade)
    return b


def flank(g, F, L, n):
    """Two arcaded storeys: stucco lunettes below, tall arched bays with a pair of grilled windows and a honeycomb
    window above."""
    rect(g, F, 0, L, -0.6, 0.7, 0.12, STONE, 0.9)
    g.face([F.p(0, 0.7, 0.12), F.p(L, 0.7, 0.12), F.p(L, 0.76, -0.02), F.p(0, 0.76, -0.02)], T, (0, 0, 1), None, 0.95)
    low = [Op(L * (k + 0.5) / n, L / n - 0.85, 1.9, 3.2, 1.0, seg=8, back=honey()) for k in range(n)]
    wall_open(g, F, 0, L, 0.7, ZM, 0, low, STONE, 0.42, rev=T, rev_shade=0.7)

    def bay(gg, F, op, o):
        fill(gg, F, op, o, "stone", 0.62)
        for s in (-1, 1):
            obox(gg, F, op.a + s * 0.52 - 0.42, op.a + s * 0.52 + 0.42, op.z0 + 0.25, op.z0 + 1.75, o, o + 0.06, T, skip=("back",), shade=0.95)
            img(gg, F, "win_grille", op.a + s * 0.52, op.z0 + 0.35, 0.64, 1.3, o + 0.09)
        img(gg, F, "win_kap", op.a, op.z0 + 2.05, 0.95, 1.5, o + 0.05)
    up = [Op(L * (k + 0.5) / n, L / n - 0.62, ZM + 0.75, ZM + 3.45, None, seg=8, back=bay) for k in range(n)]
    wall_open(g, F, 0, L, ZM, ZC, 0, up, STONE, 0.5, rev=T, rev_shade=0.72)
    for op in up + low:
        arch_ring(g, F, Op(op.a, op.w, op.zs, op.zs, op.rise, seg=8), 0.16, 0, 0.08, T, TS[0], legs=False, inner=False)


def hall(g):
    ring = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    E = edges(ring)
    flank(g, E[1][0], E[1][1], 4)
    flank(g, E[3][0], E[3][1], 4)
    F, L = E[0]                                    # back, on the neighbour's party wall
    rect(g, F, 0, L, -0.6, ZC, 0, STONE)
    for k in range(6):
        a = L * (k + 0.5) / 6
        window(g, F, a, 1.0, 6.6, 9.4, 0, "win_kap", t=0.17, sw=T, lite=True)
        g.face([F.p(a - 0.78, 1.72, 0.05), F.p(a + 0.78, 1.72, 0.05), F.p(a + 0.78, 3.98, 0.05), F.p(a - 0.78, 3.98, 0.05)], T, tuple(F.n), None, 0.95)
        img(g, F, "win_grille", a, 1.9, 1.2, 1.9, 0.085)
    F, L = E[2]
    rect(g, F, 0, L, -0.6, ZC, 0, STONE)
    for k in range(5):
        if k != 2:
            window(g, F, L * (k + 0.5) / 5, 0.95, 8.3, 10.0, 0, "win_kap", t=0.15, p=0.1, sw=T, lite=True)
    mould(g, ring, string_course(ZM - 0.15, 0.42, 0.2), T, shade=0.96)
    mould(g, ring, cornice(ZC - 0.3, 0.6, 0.42), T, shade=1.0)
    flat(g, ring, ZC + 0.32, CLAD, 1.1)
    # square lead-clad base of the dome, stepped weight towers at its corners
    h = 4.95
    base = [(CX - h, CY - h), (CX + h, CY - h), (CX + h, CY + h), (CX - h, CY + h)]
    for F, L in edges(base):
        rect(g, F, 0, L, ZC, ZB, 0, CLAD)
    mould(g, base, [(0.0, ZB - 0.3), (0.2, ZB - 0.18), (0.2, ZB), (0.0, ZB + 0.1)], T, shade=0.85)
    flat(g, base, ZB + 0.06, CLAD, 1.05)
    for sx in (-1, 1):
        for sy in (-1, 1):
            # two-step buttress towers climbing the drum on the diagonals
            for r, w, z in ((5.75, 0.95, ZB + 0.75), (5.0, 0.8, ZB + 1.6)):
                c = (CX + sx * r * 0.7071, CY + sy * r * 0.7071)
                u = (sx * 0.7071, sy * 0.7071)
                rbox(g, c, u, 0.75, w, ZB - 0.2, z, "steel", (0.62, 0.68, 0.76))
                rbox(g, c, u, 0.83, w + 0.08, z, z + 0.14, T, 0.85, True)
            # corner domelets over the aisles
            cx, cy = CX + sx * 7.35, CY + sy * 4.75
            lathe(g, cx, cy, [(1.42, ZC + 0.25), (1.42, ZC + 0.85), (1.55, ZC + 0.92), (1.55, ZC + 1.05), (1.2, ZC + 1.1)], 8, T, False, 0.92)
            top = lead_dome(g, cx, cy, ZC + 1.05, 1.35, 1.0, 10, 3, LEAD)
            finial(g, cx, cy, top - 0.05, 1.0)
    for sx in (-1, 1):
        great_arch(g, sx)
    for sy in (-1, 1):
        semidome(g, sy)
    drum(g)


def great_arch(g, sx):
    """Side tympanum: deep great arch filled with honeycomb windows, an open flying arch on either side, sloping lead
    shoulders."""
    F = frame_of(CX, CY, sx, 0)
    D, r, zs, H, S = 6.55, 3.15, ZC + 0.95, ZB - 0.25, 6.1
    op = Op(0, 2 * r, ZC + 0.3, zs, r, seg=14)
    fly = [Op(s * 4.62, 1.35, ZC + 0.3, ZC + 1.75, seg=6) for s in (-1, 1)]
    # centre and shoulders: wall columns whose top follows the stepped silhouette
    top = lambda a: H if abs(a) <= 3.75 else H - 0.35 - (abs(a) - 3.75) * 0.62
    segs = sorted({-S, S, -3.75, 3.75} | {q.a + d * q.w / 2 for q in fly for d in (-1, 1)} | {-r, r})
    for a0, a1 in zip(segs, segs[1:]):
        m = (a0 + a1) / 2
        cur = None
        for q in [op] + fly:
            if q.a - q.w / 2 < m < q.a + q.w / 2:
                cur = q
        ta, tb = top(a0 + 1e-3), top(a1 - 1e-3)
        if cur is None:
            pts = [(a0, ZC + 0.2), (a1, ZC + 0.2), (a1, tb), (a0, ta)]
            tex_poly(g, [F.p(a, z, D) for a, z in pts], pts, CLAD, tuple(F.n))
        else:
            c = cur.curve()
            tt = lambda a: ta + (tb - ta) * (a - a0) / (a1 - a0)
            for (p0, h0), (p1, h1) in zip(c, c[1:]):
                pts = [(p1, h1), (p0, h0), (p0, tt(p0)), (p1, tt(p1))]
                tex_poly(g, [F.p(a, z, D) for a, z in pts], pts, CLAD, tuple(F.n))
        # sloping lead top back to the square base
        lead_strip(g, [F.p(a0, ta, D + 0.12), F.p(a1, tb, D + 0.12)], [F.p(a0, ta + 0.2, 4.9), F.p(a1, tb + 0.2, 4.9)], LEAD, (0, 0, 1), 1.8)
        g.face([F.p(a0, ta - 0.16, D + 0.12), F.p(a1, tb - 0.16, D + 0.12), F.p(a1, tb, D + 0.12), F.p(a0, ta, D + 0.12)], T, tuple(F.n), None, 0.9)
    for s in (-1, 1):   # ends of the wall, and the back of the shoulders where they stand clear of the square base
        z = top(S)
        g.face([F.p(s * 4.9, ZC + 0.2, 4.9), F.p(s * S, ZC + 0.2, 4.9), F.p(s * S, z + 0.2, 4.9), F.p(s * 4.9, top(4.9) + 0.2, 4.9)], "steel", tuple(-F.n), None,
               (0.55, 0.61, 0.69))
        pts = [(D, ZC + 0.2), (D, z), (4.9, z + 0.2), (4.9, ZC + 0.2)]
        tex_poly(g, [F.p(s * S, h, o) for o, h in pts], pts, CLAD, tuple(F.u * s))
        g.face([F.p(s * 3.75, H - 0.4, D), F.p(s * 3.75, H, D), F.p(s * 3.75, H + 0.2, 4.9), F.p(s * 3.75, H - 0.4, 4.9)], "steel", tuple(F.u * s), None, (0.6, 0.66, 0.74))
    for q in [op] + fly:   # soffits
        c = [(q.a + q.w / 2, q.z0)] + q.curve() + [(q.a - q.w / 2, q.z0)]
        d = 0.95 if q is op else D - 4.96
        for (p0, h0), (p1, h1) in zip(c, c[1:]):
            m = F.u * (q.a - (p0 + p1) / 2) + UP * min(0.0, q.zs - (h0 + h1) / 2 - 0.01)
            g.face([F.p(p0, h0, D), F.p(p1, h1, D), F.p(p1, h1, D - d), F.p(p0, h0, D - d)], T, tuple(m), None, 0.7)
        arch_ring(g, F, Op(q.a, q.w, q.zs, q.zs, q.rise, seg=q.seg), 0.26 if q is op else 0.16, D, D + 0.14, T, 0.98, legs=False)
    # tympanum wall with its window grid
    o = D - 0.95
    fill(g, F, op, o, T, 0.62)
    for z0, h, w, xs in ((ZC + 0.45, 1.45, 0.86, (-2.36, -1.18, 0.0, 1.18, 2.36)), (ZC + 2.25, 1.35, 0.86, (-1.18, 0.0, 1.18))):
        for a in xs:
            img(g, F, "win_kap", a, z0, w, h, o + 0.06, 1.12)
    # stone floor in front of the arch
    for s in (-1, 1):
        fill(g, F, fly[0 if s < 0 else 1], 5.0, "metal", 0.7)


def semidome(g, sy):
    """Semidome of the long axis on a low windowed half drum, leaning on the square base."""
    a0 = 0.0 if sy > 0 else math.pi
    cy, rx, ry, z = CY + sy * 3.95, 4.15, 2.15, ZC + 1.75
    n = 10
    P = lambda i, k=1.0: (CX + rx * k * math.cos(a0 + math.pi * i / n), cy + ry * k * math.sin(a0 + math.pi * i / n))
    for i in range(n):
        F, L = edges([P(i), P(i + 1)], False)[0]
        rect(g, F, 0, L, ZC + 0.2, z, 0, CLAD, 1.1)
        if 1 <= i <= n - 2:
            img(g, F, "win_kap", L / 2, ZC + 0.5, min(0.8, L * 0.62), 1.05, 0.06, 1.1)
    ring = [P(i) for i in range(n + 1)]
    mould(g, ring, [(0.0, z - 0.12), (0.18, z), (0.18, z + 0.12), (0.0, z + 0.2)], T, False, 0.9)
    lead_dome(g, CX, cy, z + 0.1, rx, 3.0, 14, 5, LEAD, a0, math.pi, ry)


def drum(g):
    n = 20
    for i in range(n):
        t0, t1 = TAU * (i - 0.5) / n, TAU * (i + 0.5) / n
        F, L = edges([(CX + DR * math.cos(t0), CY + DR * math.sin(t0)), (CX + DR * math.cos(t1), CY + DR * math.sin(t1))], False)[0]
        rect(g, F, 0, L, ZB, ZD, 0, "steel", (0.62, 0.68, 0.76))
        img(g, F, "win_kap", L / 2, ZB + 0.3, 0.84, 1.5, 0.06, 1.12)
        c, s = math.cos(t1), math.sin(t1)
        rbox(g, (CX + c * (DR + 0.12), CY + s * (DR + 0.12)), (-s, c), 0.24, 0.34, ZB, ZD - 0.1, "steel", (0.70, 0.76, 0.84))
    lathe(g, CX, CY, [(DR, ZD - 0.2), (DR + 0.5, ZD), (DR + 0.5, ZD + 0.14), (DR - 0.1, ZD + 0.24)], 26, T, True, 0.92)
    top = lead_dome(g, CX, CY, ZD + 0.18, DR + 0.05, 3.55, 30, 5, LEAD)
    lathe(g, CX, CY, [(0.6, top - 0.08), (0.4, top + 0.12)], 8, "steel", True, 0.7)
    alem(g, CX, CY, top, 1.05, (0.3, 1.0))


def portico(g):
    """Son cemaat yeri: inner five-domed portico, and in front of it the broad lead roof of the outer porch on its
    row of columns."""
    F = frame_of(0, PY, 0, 1)                       # a = -x
    bx(g, X0 - 2.0, X1 + 2.0, Y1, OY + 0.35, -0.6, 0.42, "stone_light", 0.92)
    rect(g, F, -X1, -X0, 0.42, 6.9, 0, STONE, 0.92)
    for x, ny in ((X0, -1), (X1, 1)):
        Fs = frame_of(x, 0, ny, 0)
        a0, a1 = (Y1, PY) if ny > 0 else (-PY, -Y1)
        rect(g, Fs, a0, a1, -0.6, 6.9, 0, STONE)
        window(g, Fs, (a0 + a1) / 2, 0.7, 5.0, 6.1, 0, "win_grille", t=0.12, p=0.08, sw=T, rise=0)
    ring = [(X0, Y1), (X1, Y1), (X1, PY), (X0, PY)]
    mould(g, ring, cornice(6.75, 0.4, 0.3), T, shade=0.96)
    flat(g, ring, 7.16, CLAD, 1.1)
    w = (X1 - X0) / 5
    for k in range(5):
        x, y = X0 + w * (k + 0.5), (Y1 + PY) / 2 + 0.12
        hi = 0.5 if k == 2 else 0.0
        lathe(g, x, y, [(1.36, 7.1), (1.36, 7.5 + hi), (1.46, 7.62 + hi), (1.2, 7.7 + hi)], 10, T, False, 0.94)
        top = lead_dome(g, x, y, 7.66 + hi, 1.28, 0.95, 10, 3, LEAD)
        finial(g, x, y, top - 0.05, 1.0)
        a = -x
        op = Op(a, 1.9 if k == 2 else 2.3, 0.42, 2.7 if k != 2 else 2.9, 1.2, "pointed", 8)
        fill(g, F, op, 0.03, "wood_dark" if k != 2 else "green_dark", 0.5 if k != 2 else 0.8)
        arch_ring(g, F, op, 0.2, 0.0, 0.1, "roof_dark" if k % 2 else T, 0.95)
    # porch roof: eave line, upper line on the portico wall
    ex0, ex1, ey, ze, zu = X0 - 2.9, X1 + 2.9, OY + 0.55, 3.75, 6.35
    up = [(X0 - 0.35, PY + 0.02), (X1 + 0.35, PY + 0.02)]
    lead_roof(g, [(ex1, ey, ze), (ex0, ey, ze), (up[0][0], up[0][1], zu), (up[1][0], up[1][1], zu)], LEAD, (0, 0, 1))
    yb = Y1 + 0.35
    for s in (-1, 1):
        ex, ux = (ex0, up[0][0]) if s < 0 else (ex1, up[1][0])
        lead_roof(g, [(ex, yb, ze), (ex, ey, ze), (ux, PY + 0.02, zu), (ux, yb, zu)], LEAD, (0, 0, 1))
        g.face([(ex, yb, ze - 0.2), (ux, yb, ze - 0.2), (ux, yb, zu), (ex, yb, ze)], T, (0, -1, 0), None, 0.8)
    g.face([(ex0, yb, ze - 0.2), (ex1, yb, ze - 0.2), (ex1, ey, ze - 0.2), (ex0, ey, ze - 0.2)], "wood_mid", (0, 0, -1), None, 0.6)
    for p, q in (((ex1, ey), (ex0, ey)), ((ex0, ey), (ex0, yb)), ((ex1, yb), (ex1, ey))):
        Fe, L = edges([p, q], False)[0]
        g.face([Fe.p(0, ze - 0.2), Fe.p(L, ze - 0.2), Fe.p(L, ze), Fe.p(0, ze)], "wood_dark", tuple(Fe.n), None, 1.0)
    # porch arcade
    xs = [X0 - 2.2 + (X1 - X0 + 4.4) * k / 9 for k in range(10)]
    for x in xs:
        column(g, x, OY, 0.42, 2.75, 0.15, "stone_light", base=True)
    for (xa, xb) in zip(xs, xs[1:]):
        Fa = frame_of((xa + xb) / 2, OY + 0.14, 0, 1)
        L = xb - xa
        op = Op(0, L - 0.34, 2.75, 2.75, 0.66, "pointed", 6)
        wall_open(g, Fa, -L / 2, L / 2, 2.75, ze - 0.2, 0, [op], T, 0.28, rev="roof_dark", rev_shade=0.9)
        wall_open(g, frame_of((xa + xb) / 2, OY - 0.14, 0, -1), -L / 2, L / 2, 2.75, ze - 0.2, 0, [op], T, None)


def minaret(g):
    x, y = MIN
    b = 1.3
    ring = [(x - b, y - b), (x + b, y - b), (x + b, y + b), (x - b, y + b)]
    for F, L in edges(ring):
        rect(g, F, 0, L, -0.6, 8.6, 0, STONE)
    mould(g, ring, cornice(8.3, 0.4, 0.2), T)
    sec16 = star(8, 0.04)
    lathe(g, x, y, [(1.36, 8.7), (1.02, 10.3), (1.08, 10.35), (1.08, 10.6), (0.98, 10.7)], 16, T, False, 0.95)
    lathe(g, x, y, [(0.97, 10.6), (0.92, 16.0), (0.88, 21.2)], 16, T, False, 1.0, sec16)
    z = 22.9
    pet = lambda t: 1.0 - 0.09 * (round(t * 16 / TAU) % 2)
    lathe(g, x, y, [(0.9, z - 1.7), (1.12, z - 1.4), (1.05, z - 1.15), (1.38, z - 0.8), (1.3, z - 0.55), (1.72, z), (1.72, z + 0.12)], 16, T, False, 1.0, pet,
          shades=[0.8, 0.62, 0.95, 0.66, 1.0, 1.02])
    lathe(g, x, y, [(1.64, z + 0.1), (1.64, z + 1.0), (1.72, z + 1.1), (1.5, z + 1.15), (1.5, z + 0.1)], 16, "stone_light", False, 0.94, shades=[0.94, 1.0, 1.0, 0.7])
    flat(g, octagon(x, y, 1.52, 0, 16), z + 0.14, T, 0.7)
    lathe(g, x, y, [(0.84, z), (0.82, z + 3.6), (0.98, z + 3.9), (0.98, z + 4.15), (0.9, z + 4.2)], 16, T, False, 1.0)
    rows = [(0.96, z + 4.16), (0.66, z + 5.6), (0.34, z + 7.1), (0.08, z + 8.3)]
    for (r0, z0), (r1, z1) in zip(rows, rows[1:]):
        for i in range(12):
            a, c = TAU * i / 12, TAU * (i + 1) / 12
            lead_cell(g, [(x + r0 * math.cos(a), y + r0 * math.sin(a), z0), (x + r0 * math.cos(c), y + r0 * math.sin(c), z0),
                          (x + r1 * math.cos(c), y + r1 * math.sin(c), z1), (x + r1 * math.cos(a), y + r1 * math.sin(a), z1)], i, (0.38, 0.42, 0.48), None, True)
    alem(g, x, y, z + 8.1, 0.7, (0.3, 1.0), 6, bell=False)


HAM = (-27.2, -17.8, -12.2, -2.8)
HAM2 = (-17.8, -8.6, -11.4, -4.4)


def hamam(g):
    """Kılıç Ali Paşa Hamamı: brick-and-stone banded walls, the great dome of the camekân with its lantern, the low hot
    rooms with their glass-eyed domelets, the brick flue."""
    x0, x1, y0, y1 = HAM
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    H = 6.0
    for i, (F, L) in enumerate(edges(ring)):
        rect(g, F, 0, L, -0.8, H, 0, BAND)
        for k in range(3):
            a = L * (k + 0.5) / 3
            if not (i == 2 and k == 1):
                window(g, F, a, 0.95, 3.7, 5.2, 0, "win_kap", t=0.17, p=0.09, sw=T, kind="round", lite=True)
    F = frame_of((x0 + x1) / 2, y1, 0, 1)
    op = Op(0, 1.6, 0.0, 2.3, 0.85, "pointed", 8)
    obox(g, F, -1.5, 1.5, -0.6, 4.2, 0, 0.3, "stone_light", skip=("back", "bottom"))
    fill(g, F, op, 0.33, "wood_dark", 0.9)
    arch_ring(g, F, op, 0.2, 0.3, 0.42, T, 1.0)
    # the small black plate beside the door carries white lettering no photo shows legibly
    obox(g, F, 1.02, 1.32, 1.35, 2.25, 0.3, 0.34, "black", skip=("back",))
    for k in range(6):
        z, b = 1.46 + 0.12 * k, 1.21 + 0.03 * (k % 2)
        g.face([F.p(1.13, z, 0.36), F.p(b, z, 0.36), F.p(b, z + 0.06, 0.36), F.p(1.13, z + 0.06, 0.36)], "white", tuple(F.n), None, 0.75)
    mould(g, ring, cornice(H - 0.35, 0.5, 0.35), T, shade=0.95)
    flat(g, ring, H + 0.14, CLAD, 1.1)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    oc = octagon(cx, cy, 4.55)
    for F, L in edges(oc):
        rect(g, F, 0, L, H, H + 1.2, 0, BAND)
        img(g, F, "win_kap", L / 2, H + 0.32, 0.55, 0.78, 0.05)
    mould(g, oc, [(0.0, H + 1.05), (0.2, H + 1.2), (0.2, H + 1.32), (0.0, H + 1.4)], T)
    top = lead_dome(g, cx, cy, H + 1.3, 4.15, 2.7, 20, 5, LEAD)
    lathe(g, cx, cy, [(0.95, top - 0.18), (0.95, top + 0.1)], 8, T, False)
    lathe(g, cx, cy, [(0.8, top + 0.1), (0.8, top + 0.85)], 8, "glass", False, 1.0)
    lathe(g, cx, cy, [(1.0, top + 0.82), (0.62, top + 1.12), (0.0, top + 1.42)], 8, "steel", False, 0.7)
    finial(g, cx, cy, top + 1.35, 0.8)
    x0, x1, y0, y1 = HAM2
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    H = 4.1
    for i, (F, L) in enumerate(edges(ring)):
        if i != 3:
            rect(g, F, 0, L, -0.8, H, 0, BAND)
            if i:
                for k in range(3):
                    window(g, F, L * (k + 0.5) / 3, 0.8, 1.7, 2.8, 0, "win_grille", t=0.13, p=0.08, sw=T, rise=0)
    mould(g, ring, cornice(H - 0.3, 0.4, 0.28), T, shade=0.95)
    flat(g, ring, H + 0.12, CLAD, 1.1)
    for x, y, r in ((x0 + 2.9, y0 + 3.5, 2.3), (x1 - 1.85, y0 + 1.75, 1.35), (x1 - 1.85, y0 + 5.1, 1.35)):
        lathe(g, x, y, [(r + 0.06, H + 0.1), (r + 0.06, H + 0.5), (r - 0.05, H + 0.55)], 12, T, False)
        top = lead_dome(g, x, y, H + 0.5, r, r * 0.62, 12, 3, LEAD)
        for q in range(6 if r > 2 else 0):
            t = TAU * q / 6
            lathe(g, x + r * 0.5 * math.cos(t), y + r * 0.5 * math.sin(t), [(0.13, H + 0.5 + r * 0.5), (0.13, H + 0.62 + r * 0.53), (0.0, H + 0.7 + r * 0.55)], 5, "glassLit", True)
    # flue: old pale brick, a stone collar, a hooded head with a smoke hole on every side
    cx, cy = x1 - 0.6, y0 + 6.42
    for h, z0, z1 in ((0.5, H - 0.4, 8.7), (0.42, 8.9, 9.7)):
        for F, L in edges([(cx - h, cy - h), (cx + h, cy - h), (cx + h, cy + h), (cx - h, cy + h)]):
            rect(g, F, 0, L, z0, z1, 0, ("brick", 1.2, (0.80, 0.80, 0.80)))
            if h < 0.5:
                g.face([F.p(L / 2 - 0.2, 9.05, 0.03), F.p(L / 2 + 0.2, 9.05, 0.03), F.p(L / 2 + 0.2, 9.4, 0.03), F.p(L / 2, 9.58, 0.03), F.p(L / 2 - 0.2, 9.4, 0.03)],
                       "black", tuple(F.n))
    bx(g, cx - 0.6, cx + 0.6, cy - 0.6, cy + 0.6, 8.7, 8.9, T, 0.95, skip=())
    lathe(g, cx, cy, [(0.80, 9.68), (0.0, 10.25)], 4, "roof_dark", False, 0.8, a0=math.pi / 4)
    flat(g, [(cx - 0.565, cy - 0.565), (cx + 0.565, cy - 0.565), (cx + 0.565, cy + 0.565), (cx - 0.565, cy + 0.565)], 9.68, T, 0.6, True)


# ---------------------------------------------------------------- the court (follows the ground)
def runs():
    """Wall runs of the precinct: (frame on the outer face, length, [free intervals])."""
    out = []
    for i, (F, L) in enumerate(edges(RING)):
        if i == 0:       # back: the hall itself closes it
            out.append((F, [(0.0, X0 + 29.58 - 0.1), (X1 + 29.58 + 0.2, L)]))
        elif i == 3:     # Tophane side: domed gate
            out.append((F, [(0.0, 9.7), (13.7, L)]))
        elif i == 4:     # Kemeraltı Cd: a runs from x = 30 to -31; sebil, street gate
            s, q = 30.0 - SEBIL[0], 30.0 - GATE_X
            out.append((F, [(0.0, s - 2.4), (s + 2.4, q - 1.75), (q + 1.75, L)]))
        else:
            out.append((F, [(0.0, L)]))
    return out


def court(g, P):
    pave(g, P, offset(RING, 1.12), SLABS, 0.05, holes=[[(X0, Y0), (X1, Y0), (X1, PY), (X0, PY)], [(HAM[0], HAM[2]), (HAM[1], HAM[2]), (HAM[1], HAM[3]), (HAM[0], HAM[3])],
                                                       [(HAM2[0], HAM2[2]), (HAM2[1], HAM2[2]), (HAM2[1], HAM2[3]), (HAM2[0], HAM2[3])]])
    R = runs()
    turn = []                                       # tan of half the turn at every corner: neighbouring runs meet in a mitre
    for i in range(len(R)):
        u, v = R[i - 1][0].u, R[i][0].u
        turn.append(math.tan(math.acos(max(-1.0, min(1.0, u.x * v.x + u.y * v.y))) / 2))
    for e, (F, segs) in enumerate(R):
        LE = math.dist(RING[e], RING[(e + 1) % len(RING)])
        for a0, a1 in segs:
            m0, m1 = a0 < 1e-6, a1 > LE - 1e-6
            at = lambda a, o: a - o * turn[e] if m0 and a < a0 + 1e-6 else a + o * turn[(e + 1) % len(R)] if m1 and a > a1 - 1e-6 else a
            n = max(1, round((a1 - a0) / 6.0))
            for k in range(n):
                b0, b1 = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
                rect(g, F, at(b0, 0.06), at(b1, 0.06), -0.6, WH, 0.06, WALL, au=F.o.x)
                c0, c1 = at(b0, -0.5), at(b1, -0.5)
                g.face([F.p(c0, -0.5, -0.5), F.p(c1, -0.5, -0.5), F.p(c1, WH, -0.5), F.p(c0, WH, -0.5)], T, tuple(-F.n), None, 0.82)
                pr = [(0.05, WH - 0.07), (0.18, WH - 0.05), (0.18, WH + 0.14), (-0.22, WH + 0.34), (-0.62, WH + 0.14), (-0.62, WH - 0.06)]
                for (o0, z0), (o1, z1) in zip(pr, pr[1:]):
                    g.face([F.p(at(b0, o0), z0, o0), F.p(at(b1, o0), z0, o0), F.p(at(b1, o1), z1, o1), F.p(at(b0, o1), z1, o1)], T, None, None, 0.98)
            for a, s in ((a0, -1), (a1, 1)):
                if (m0, m1)[s > 0]:
                    continue
                g.face([F.p(a, -0.5, 0.06), F.p(a, WH + 0.14, 0.06), F.p(a, WH + 0.34, -0.22), F.p(a, WH + 0.14, -0.5), F.p(a, -0.5, -0.5)], T, tuple(F.u * s), None, 0.9)
            m = int((a1 - a0 - 1.0) / 2.9)
            for k in range(m):
                a = (a0 + a1) / 2 + (k - (m - 1) / 2) * 2.9
                if F.n.y > 0.5 and abs(a - PLAQUE) < 2.3:
                    continue
                window(g, F, a, 1.05, 0.85, 1.72, 0.06, "win_grille", t=0.15, p=0.08, sw=T, rise=0, lite=F.n.y < 0.5)
    # domed gate towards Tophane
    F = runs()[3][0]
    level(g, P, lambda q, F=F: gate(q, F, 11.7, True), F.p(11.7, 0, -0.9)[:2])
    # street gate on Kemeraltı Cd with the brass plaque beside it
    F = runs()[4][0]
    level(g, P, lambda q, F=F: gate(q, F, 30.0 - GATE_X, False), F.p(30.0 - GATE_X, 0, -0.5)[:2])
    img(g, F, "plaque_kap", PLAQUE, 0.66, 3.0, 1.1, 0.12)
    level(g, P, sebil, SEBIL)
    level(g, P, sadirvan, SAD)
    # little graveyard beside the flank, trees kept clear of the views of the domes
    for i, (x, y) in enumerate(((20.0, -7.4), (21.2, -8.2), (22.6, -7.6), (21.9, -6.2), (23.6, -6.4), (20.4, -5.6), (24.6, -5.0), (23.0, -4.6))):
        rbox(g, (x, y), (0.6, 0.8), 0.26, 0.06, -0.2, 0.95 + 0.14 * (i % 3), "white", 0.9)
        lathe(g, x, y, [(0.1, 0.95 + 0.14 * (i % 3)), (0.2, 1.08 + 0.14 * (i % 3)), (0.0, 1.34 + 0.14 * (i % 3))], 4, "white", True, 0.92)
    for x, y, h, k in ((24.6, -6.6, 6.4, 0), (20.6, -8.7, 5.6, 2), (-28.7, 1.6, 7.4, 3)):
        cypress(g, x, y, h, k)
    for x, y in ((-9.6, 5.4), (-17.2, 5.2), (19.2, 3.4)):
        street_lamp(g, x, y, 3.2, False)
    for x, y, r in ((-20.4, 3.6, 0.0), (-25.6, 3.4, 0.0)):
        bench(g, x, y, r)


def sadirvan(g):
    x, y = SAD
    lathe(g, x, y, [(2.9, -0.6), (2.9, 0.25), (0.0, 0.31)], 12, "stone_light", False, 0.95)
    lathe(g, x, y, [(1.1, 0.3), (1.1, 1.5), (1.22, 1.55), (1.22, 1.68), (0.0, 1.8)], 8, "white", False, 0.95)
    for i in range(8):
        t = TAU * (i + 0.5) / 8
        column(g, x + 2.2 * math.cos(t), y + 2.2 * math.sin(t), 0.27, 2.95, 0.12, "stone_light")
    lathe(g, x, y, [(0.0, 3.0), (3.2, 2.95), (3.25, 3.15)], 16, "wood_mid", True, shades=[0.6, 0.9])
    ring = [[(x + r * math.cos(TAU * i / 16), y + r * math.sin(TAU * i / 16), z) for i in range(17)] for r, z in ((3.25, 3.13), (1.65, 3.95))]
    lead_strip(g, ring[0], ring[1], LEAD, (0, 0, 1), 2.0, 1.0, True)
    lathe(g, x, y, [(1.6, 3.9), (1.6, 4.2), (1.7, 4.28), (1.5, 4.36)], 14, T, False)
    top = lead_dome(g, x, y, 4.32, 1.55, 1.35, 14, 4, LEAD)
    finial(g, x, y, top - 0.05, 1.0)


def gate(g, F, a, domed):
    """Portal: stepped pointed arch, green-and-gold kitabe over red-and-white voussoirs, green door leaves."""
    w, d, H = 2.0, 1.5 if domed else 0.7, 4.7 if domed else 3.9
    ring = [F.p(a - w, 0, 0.3)[:2], F.p(a + w, 0, 0.3)[:2], F.p(a + w, 0, -d - 0.6)[:2], F.p(a - w, 0, -d - 0.6)[:2]]
    E = edges(ring)
    rect(g, E[1][0], 0, E[1][1], -0.6, H, 0, STONE)
    rect(g, E[3][0], 0, E[3][1], -0.6, H, 0, STONE)
    rect(g, E[2][0], 0, E[2][1], -0.6, H, 0, STONE, 0.9)

    def back(gg, f, op, o):
        fill(gg, f, op, o, T, 0.8)
        door = Op(op.a, 1.45, 0.0, 1.75, 0.38, "round", 6)
        fill(gg, f, door, o + 0.03, "green_dark", 0.75)
        obox(gg, f, op.a - 0.03, op.a + 0.03, 0.0, 2.1, o + 0.03, o + 0.08, "green_dark", shade=0.5)
        c, u = door.curve(0.02), door.curve(0.34)
        for k in range(len(c) - 1):
            gg.face([f.p(*c[k], o + 0.06), f.p(*u[k], o + 0.06), f.p(*u[k + 1], o + 0.06), f.p(*c[k + 1], o + 0.06)], "white" if k % 2 else "roof_dark", tuple(f.n))
        if domed:                                                         # no photo shows its panel up close: left blank
            for m, sw, e in ((0.0, "yellow", 0.03), (0.05, "green_dark", 0.05)):
                gg.face([f.p(op.a - 0.72 + m, 2.5 + m, o + e), f.p(op.a + 0.72 - m, 2.5 + m, o + e), f.p(op.a + 0.72 - m, 2.98 - m, o + e), f.p(op.a - 0.72 + m, 2.98 - m, o + e)], sw, tuple(f.n))
        else:
            img(gg, f, "kitabe_kap", op.a, 2.48, 1.38, 0.54, o + 0.05)
    op = Op(E[0][1] / 2, 2.2, 0.0, 2.15, 1.35, "pointed", 8, back)
    wall_open(g, E[0][0], 0, E[0][1], -0.6, H, 0, [op], STONE, 0.5, rev=T, rev_shade=0.75)
    arch_ring(g, E[0][0], op, 0.24, 0, 0.09, T, 1.0)
    mould(g, ring, cornice(H - 0.25, 0.45, 0.28), T)
    if domed:
        cx, cy = F.p(a, 0, -(d + 0.3) / 2)[:2]
        flat(g, ring, H + 0.17, CLAD, 1.1)
        lathe(g, cx, cy, [(1.35, H + 0.15), (1.35, H + 0.6), (1.45, H + 0.66), (1.3, H + 0.74)], 8, T, False)
        top = lead_dome(g, cx, cy, H + 0.7, 1.3, 1.05, 12, 3, LEAD)
        finial(g, cx, cy, top - 0.05, 0.75)
    else:
        lead_roof(g, [(*ring[0], H + 0.17), (*ring[1], H + 0.17), (*ring[2], H + 0.5), (*ring[3], H + 0.5)], LEAD, (0, 0, 1))
        for i, j, k in ((1, 2, 1), (3, 0, 3)):
            hh = [H + 0.17, H + 0.17, H + 0.5, H + 0.5]
            g.face([(*ring[i], H + 0.1), (*ring[j], H + 0.1), (*ring[i if hh[i] > hh[j] else j], H + 0.5)], T, tuple(E[k][0].n))
        g.face([(*ring[2], H + 0.1), (*ring[3], H + 0.1), (*ring[3], H + 0.5), (*ring[2], H + 0.5)], T, tuple(E[2][0].n))


def sebil(g):
    """Small türbe-sebil bulging out of the street wall: green grilled windows between columns, wavy eave, ribbed dome."""
    x, y = SEBIL
    r = 2.45
    oc = octagon(x, y, r)
    for F, L in edges(oc):
        if F.n.y < -0.5:
            rect(g, F, 0, L, -0.6, 3.7, 0, STONE)
            continue
        op = Op(L / 2, L - 0.5, 0.95, 2.45, None, seg=6)

        def back(gg, f, q, o):
            fill(gg, f, q, o - 0.03, "wood_dark", 0.45, 0.06)
            img(gg, f, "win_grille", q.a, q.z0, q.w, q.top - q.z0 - 0.32, o, (0.55, 1.15, 0.8))
            obox(gg, f, q.a - q.w / 2, q.a + q.w / 2, q.zs - 0.12, q.zs, o, o + 0.1, "green_dark", skip=("back", "left", "right"))
        op.back = back
        wall_open(g, F, 0, L, -0.6, 3.7, 0, [op], STONE, 0.22, rev=T, rev_shade=0.8)
        arch_ring(g, F, Op(op.a, op.w, op.zs, op.zs, op.rise, seg=6), 0.12, 0, 0.07, "white", 1.0, legs=False, inner=False)
    for px, py in oc:
        lathe(g, px, py, [(0.13, 0.0), (0.12, 3.0), (0.2, 3.3)], 5, "white", True, 0.95)
    mould(g, oc, [(0.0, 3.3), (0.12, 3.35), (0.62, 3.66), (0.66, 3.82)], T)
    lathe(g, x, y, [(r + 0.6, 3.8), (r * 0.72, 4.35)], 8, "steel", False, (0.66, 0.72, 0.8), a0=math.pi / 8)
    lathe(g, x, y, [(1.82, 4.3), (1.95, 4.6), (1.95, 4.68), (1.55, 4.70)], 14, T, False)
    top = lead_dome(g, x, y, 4.66, 1.75, 1.5, 14, 4, LEAD)
    finial(g, x, y, top - 0.05, 1.15)


def cols(cl):
    cl.box(CX, CY, (X1 - X0) / 2 + 0.1, (Y1 - Y0) / 2 + 0.1, 11.2)
    cl.box(CX, (Y1 + OY + 0.35) / 2, (X1 - X0) / 2 + 2.0, (OY + 0.35 - Y1) / 2, 3.7)
    cl.box(MIN[0], MIN[1], 1.3, 1.3, 9.0)
    for x0, x1, y0, y1, h in ((*HAM, 6.1), (*HAM2, 4.2)):
        cl.box((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, h)


def court_cols(cl):
    for F, segs in runs():
        rot = math.atan2(F.u.y, F.u.x)
        for a0, a1 in segs:
            c = F.p((a0 + a1) / 2, 0, -0.22)
            cl.box(c[0], c[1], (a1 - a0) / 2, 0.3, WH + 0.2, rot=rot, follow=True)
    for i, a, d, h in ((3, 11.7, 1.5, 4.8), (4, 30.0 - GATE_X, 0.7, 4.0)):
        F = runs()[i][0]
        c = F.p(a, 0, (0.3 - d - 0.6) / 2)
        cl.box(c[0], c[1], 2.0, (0.9 + d) / 2, h, rot=math.atan2(F.u.y, F.u.x), follow=True)
    cl.poly(octagon(*SEBIL, 2.45), 3.8, follow=True)
    cl.poly(octagon(*SAD, 2.8), 1.7, follow=True)


def far(g):
    i = 0.65
    bx(g, X0 + i, X1 - i, Y0 + i, Y1 - 0.1, -0.5, ZC - 0.1, T, 0.85)
    bx(g, CX - 4.85, CX + 4.85, CY - 4.85, CY + 4.85, ZC, ZB - 0.1, "steel", 0.7)
    lathe(g, CX, CY, [(DR - 0.15, ZB - 0.2), (DR - 0.15, ZD + 0.1)], 10, "steel", False, 0.75)
    lathe(g, CX, CY, [(DR - 0.2, ZD + 0.1), (DR * 0.8, ZD + 1.9), (DR * 0.45, ZD + 3.0), (0.0, ZD + 3.6)], 10, "steel", True, 0.7)
    bx(g, X0 + 0.4, X1 - 0.4, Y1, PY - 0.3, -0.5, 6.6, T, 0.85)
    x, y = MIN
    lathe(g, x, y, [(0.8, 8.0), (0.7, 26.9)], 4, T, False)
    lathe(g, x, y, [(0.7, 26.9), (0.0, 31.0)], 4, "steel", False, 0.6)
    x0, x1, y0, y1 = HAM
    bx(g, x0 + 0.1, x1 - 0.1, y0 + 0.1, y1 - 0.1, -0.5, 5.9, "stone", 0.85)
    lathe(g, (x0 + x1) / 2, (y0 + y1) / 2, [(3.9, 5.8), (3.9, 7.2), (2.6, 9.0), (0.0, 9.85)], 8, "steel", True, 0.7)
