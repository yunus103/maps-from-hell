# Tophane square: the 1732 fountain, the 1848 clock tower and the meydan between them.
# cesme(): local to the fountain. saat(): local to the tower. meydan(): in Nusretiye's frame (all the square's lines run
# parallel to Meclis-i Mebusan), heights above the ground.
import math

from mathutils import Vector

from tp_parts import (GOLD, TAU, UP, Op, arch_ring, bench, bx, cornice, crescent, edges, fill, flat, frame_of, img, lathe, lead_dome,
                      lead_strip, mould, obox, octagon, offset, pave, pic, rbox, rect, street_lamp, wall_open)

MARBLE = ("ashlar", 7.0, (0.80, 0.83, 0.90))
MARBLE_TINTS = {"white": (0.88, 0.92, 1.0), "stone_light": (0.88, 0.93, 1.0)}
CREAM = ("ashlar", 3.4, (1.0, 0.94, 0.83))
LEAD = (0.86, 0.94, 1.0)
TEAL = (0.62, 0.74, 0.86)                          # tint that turns the teal swatch into the eave's dark blue-green
SQ4 = [(1, 0), (0, 1), (-1, 0), (0, -1)]

# ================================================================ Tophane Çeşmesi
CB, CC = 3.55, 0.95                                # body half width, chamfer of the lower corners
CE, CZ = 6.35, 5.62                                # eave half width, eave underside


def eave_outline():
    """Plan of the eave: a bulging block in the middle of each side, a stepped notch, a big round lobe on the corner."""
    q = [(CE + 0.42, -1.45), (CE + 0.42, 1.45), (CE + 0.20, 1.62), (CE + 0.16, 1.98), (CE, 2.14), (CE, 3.92), (CE - 0.06, 4.16)]
    c = CE - 0.72
    q += [(c + 1.28 * math.cos(t), c + 1.28 * math.sin(t)) for t in [math.radians(-58 + 206 * i / 8) for i in range(9)]]
    q += [(4.16, CE - 0.06), (3.92, CE), (2.14, CE), (1.98, CE + 0.16), (1.62, CE + 0.20)]
    out = []
    for cs, sn in SQ4:
        out += [(x * cs - y * sn, x * sn + y * cs) for x, y in q]
    return out


def lift(x, y):
    """The eave curls up towards its corners."""
    t = max(0.0, min(abs(x), abs(y)) - 2.6) / (CE - 2.6)
    return 0.62 * t * t


def cesme(g):
    bx(g, -4.35, 4.35, -4.35, 4.35, -0.6, 0.16, "stone_light", 0.96)
    bx(g, -4.0, 4.0, -4.0, 4.0, 0.16, 0.36, "white", 0.96)
    z0, zc, zt = 0.36, 3.55, CZ - 0.02
    ring = []
    for cs, sn in SQ4:
        ring += [(CB * cs - (-CB + CC) * sn, CB * sn + (-CB + CC) * cs), (CB * cs - (CB - CC) * sn, CB * sn + (CB - CC) * cs)]
    mould(g, ring, [(0.12, z0), (0.12, z0 + 0.3), (0.0, z0 + 0.4)], "white")

    def niche(gg, F, op, o):
        fill(gg, F, op, o, "stone_light", 0.9)
        img(gg, F, "relief_vase", op.a, 1.62, 0.5, 1.3, o + 0.03, 1.0)
        img(gg, F, "relief_scroll", op.a - 0.48, 1.35, 0.4, 0.4, o + 0.03, 0.95)
        img(gg, F, "relief_scroll", op.a + 0.48, 1.35, 0.4, 0.4, o + 0.03, 0.95)
        gg.beam(F.p(op.a, 1.28, o), F.p(op.a, 1.28, o + 0.3), 0.09, 0.09, GOLD)

    def side(gg, F, op, o):
        fill(gg, F, op, o, "stone_light", 0.8)
        for k in range(3):       # muqarnas hood
            w = op.w / 2 * (1.0 - 0.26 * k)
            obox(gg, F, op.a - w, op.a + w, op.zs - 0.12 + 0.17 * k, op.zs + 0.05 + 0.17 * k, o, o + 0.05 + 0.05 * k, "white", skip=("back",), shade=0.95 - 0.12 * (k % 2))
    for i, (F, L) in enumerate(edges(ring)):
        if i % 2 == 0:
            m = L / 2
            ops = [Op(m - 2.0, 0.5, 0.95, 2.25, 0.5, "pointed", 5, side), Op(m, 1.7, 0.72, 2.1, 0.98, "pointed", 8, niche), Op(m + 2.0, 0.5, 0.95, 2.25, 0.5, "pointed", 5, side)]
            wall_open(g, F, 0, L, z0, zc, 0, ops, MARBLE, 0.3, rev="white", rev_shade=0.8)
            arch_ring(g, F, ops[1], 0.17, 0, 0.07, "white", 1.0)
            for s in (-1, 1):
                img(g, F, "relief_vase", m + s * 1.36, 0.85, 0.52, 1.72, 0.035)
                img(g, F, "relief_scroll", m + s * 1.36, 2.72, 0.52, 0.52, 0.035)
                img(g, F, "relief_scroll", m + s * 2.0, 2.98, 0.44, 0.44, 0.035, 0.97)
                obox(g, F, m + s * 2.0 - 0.27, m + s * 2.0 + 0.27, 2.82, 2.92, 0, 0.05, "teal_dark", shade=TEAL)
                for a in (1.03, 1.69, 2.34):
                    obox(g, F, m + s * a - 0.03, m + s * a + 0.03, 0.8, 3.36, 0, 0.055, "white", skip=("back", "bottom", "top"))
            obox(g, F, m - 2.42, m + 2.42, 3.36, 3.44, 0, 0.07, "white", skip=("back",))
            # trough
            obox(g, F, m - 0.8, m + 0.8, 0.1, 0.74, 0.0, 0.62, "white")
            obox(g, F, m - 0.66, m + 0.66, 0.70, 0.752, 0.1, 0.5, "glass", shade=0.8)
        else:
            rect(g, F, 0, L, z0, zc, 0, MARBLE)
            img(g, F, "relief_tree", L / 2, 0.78, 0.78, 1.72, 0.035)
            obox(g, F, L / 2 - 0.34, L / 2 + 0.34, 2.56, 2.84, 0, 0.05, "teal_dark", shade=TEAL)
            for s in (-1, 1):
                obox(g, F, L / 2 + s * 0.55 - 0.03, L / 2 + s * 0.55 + 0.03, 0.8, 3.42, 0, 0.055, "white", skip=("back", "bottom", "top"))
    # square upper body on hanging corners
    sq = [(-CB, -CB), (CB, -CB), (CB, CB), (-CB, CB)]
    for F, L in edges(sq):
        rect(g, F, 0, L, zc, zt, 0, MARBLE)
        img(g, F, "ces_inscription", L / 2, 3.92, 7.0, 0.82, 0.045, 1.05)
        img(g, F, "ces_arcade", L / 2, 4.84, 7.0, 0.58, 0.045)
    for z in (3.80, 4.74):
        mould(g, sq, [(0.0, z), (0.075, z), (0.075, z + 0.07), (0.0, z + 0.07)], "white")
    mould(g, sq, [(0.0, zc - 0.02), (0.07, zc + 0.05), (0.07, zc + 0.12), (0.0, zc + 0.17)], "white")
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        tri = [(sx * CB, sy * (CB - CC), zc), (sx * CB, sy * CB, zc), (sx * (CB - CC), sy * CB, zc)]
        g.face(tri, "stone_light", (0, 0, -1), None, 0.7)
        for k, (r, h) in enumerate(((0.36, 0.24), (0.25, 0.46), (0.13, 0.68))):    # muqarnas drops
            c = (sx * (CB - 0.32 - 0.04 * k), sy * (CB - 0.32 - 0.04 * k))
            rbox(g, c, (0.7071, 0.7071), r, r, zc - h, zc - h + 0.24, "white" if k % 2 else "stone_light", 0.92, True)
    # green bands under the soffit
    mould(g, sq, [(0.02, 5.44), (0.16, 5.5), (0.16, zt)], "white")
    for F, L in edges(offset(sq, 0.17)):
        obox(g, F, 0, L, 5.5, 5.55, 0, 0.02, "teal_dark", skip=("back", "left", "right"), shade=TEAL)
    # --- eave
    out = eave_outline()
    n = len(out)
    zb = [CZ + lift(*p) for p in out]
    out2, inn = offset(out, 0.09), []
    for x, y in out:
        k = max(abs(x), abs(y))
        s = min(1.0, (CE - 0.55) / k)
        inn.append((x * s, y * s))
    H = 0.46
    for i in range(n):
        j = (i + 1) % n
        a, b, a2, b2, za, zb_ = out[i], out[j], out2[i], out2[j], zb[i], zb[j]
        nr = (b[1] - a[1], a[0] - b[0], 0)
        g.face([(*a, za), (*b, zb_), (*b, zb_ + 0.10), (*a, za + 0.10)], "oxblood", nr, None, 0.95)
        g.face([(*a2, za + 0.10), (*b2, zb_ + 0.10), (*b2, zb_ + H - 0.1), (*a2, za + H - 0.1)], "teal_dark", nr, None, (0.52, 0.60, 0.70))
        g.face([(*a, za + 0.10), (*b, zb_ + 0.10), (*b2, zb_ + 0.10), (*a2, za + 0.10)], "teal_dark", (0, 0, -1), None, (0.4, 0.48, 0.56))
        a3, b3 = [(p[0] * 1.012, p[1] * 1.012) for p in (a2, b2)]
        g.face([(*a3, za + H - 0.1), (*b3, zb_ + H - 0.1), (*b3, zb_ + H), (*a3, za + H)], "teal_dark", nr, None, (0.72, 0.82, 0.92))
        # underside of the lip: without it the sky shows between fascia and roof
        g.face([(*a2, za + H - 0.1), (*b2, zb_ + H - 0.1), (*b3, zb_ + H - 0.1), (*a3, za + H - 0.1)], "teal_dark", (0, 0, -1), None, (0.4, 0.48, 0.56))
        # carved outer strip of the soffit
        p, q = inn[i], inn[j]
        if math.hypot(a[0] - p[0], a[1] - p[1]) + math.hypot(b[0] - q[0], b[1] - q[1]) > 0.02:
            pts = [(*a, za), (*p, CZ + lift(*p)), (*q, CZ + lift(*q)), (*b, zb_)]
            if math.hypot(p[0] - q[0], p[1] - q[1]) < 1e-3:
                pts.pop(2)
            g.face(pts, "teal_dark", (0, 0, -1), None, (0.66, 0.78, 0.84))
    # painted lattice soffit
    S, m = CE - 0.55, 8
    st = 2 * S / m
    for i in range(m):
        for j in range(m):
            x0, y0 = -S + i * st, -S + j * st
            if max(abs(x0), abs(x0 + st)) <= CB and max(abs(y0), abs(y0 + st)) <= CB:
                continue
            pic(g, [(x, y, CZ + lift(x, y)) for x, y in ((x0, y0), (x0, y0 + st), (x0 + st, y0 + st), (x0 + st, y0))], "soffit", 0.92)
    # red rafters, carved green bosses
    for nx, ny in SQ4:
        F = frame_of(0, 0, nx, ny)
        for a in (-CB, -1.35, 1.35, CB):
            p, q = F.p(a, CZ - 0.05, CB), F.p(a, CZ - 0.05, S)
            g.beam(p, q, 0.13, 0.11, "oxblood")
        for a, o, ra, ro, rz in ((0.0, S + 0.42, 1.12, 0.36, 0.17), (0.0, 4.75, 0.42, 0.3, 0.16), (-2.45, 4.75, 0.24, 0.24, 0.14), (2.45, 4.75, 0.24, 0.24, 0.14)):
            c = F.p(a, CZ, o)
            boss(g, c, F.u, ra, ro, rz)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        p, q = (sx * CB, sy * CB, CZ - 0.05), (sx * S * 0.93, sy * S * 0.93, CZ + lift(S * 0.93, S * 0.93) - 0.05)
        g.beam(p, q, 0.15, 0.12, "oxblood")
        d = CE - 0.62
        boss(g, (sx * d, sy * d, CZ + lift(d, d) - 0.02), (0.7071 * -sy, 0.7071 * sx, 0), 0.92, 0.72, 0.24)
    # lead roof up to the drum
    r0, zr = 2.62, 6.95
    top = [(p[0] * 1.012, p[1] * 1.012, z + H) for p, z in zip(out2, zb)]
    cen = [(r0 * x / math.hypot(x, y), r0 * y / math.hypot(x, y), zr) for x, y in out]
    mid = [((a[0] * 0.5 + b[0] * 0.5), (a[1] * 0.5 + b[1] * 0.5), a[2] * 0.5 + b[2] * 0.5 - 0.12) for a, b in zip(top, cen)]
    for A, C in ((top, mid), (mid, cen)):
        lead_strip(g, A + [A[0]], C + [C[0]], (0.70, 0.78, 0.86), (0, 0, 1), 4.0, 1.0, True)
    lathe(g, 0, 0, [(r0 + 0.02, zr - 0.05), (r0 + 0.02, zr + 0.3), (r0 + 0.16, zr + 0.38), (r0 + 0.16, zr + 0.5), (r0 - 0.15, zr + 0.55)], 20, "white", True, 0.95)
    zt = lead_dome(g, 0, 0, zr + 0.52, r0 - 0.08, 2.15, 20, 6, LEAD)
    # tall alem: a string of diminishing gilded balls
    lathe(g, 0, 0, [(0.34, zt - 0.05), (0.12, zt + 0.22), (0.24, zt + 0.42), (0.07, zt + 0.62), (0.21, zt + 0.84), (0.06, zt + 1.04), (0.17, zt + 1.24), (0.05, zt + 1.42),
                    (0.13, zt + 1.6), (0.04, zt + 1.76), (0.03, zt + 2.0)], 7, GOLD, True)
    crescent(g, 0, 0, zt + 2.25, 0.3, (1.0, 0.35))
    for k in range(8):
        t = TAU * k / 8
        r = 4.1 if k % 2 else 3.75
        zz = 6.45 if k % 2 else 6.38
        x, y = r * math.cos(t), r * math.sin(t)
        lathe(g, x, y, [(0.3, zz - 0.25), (0.16, zz + 0.1), (0.05, zz + 0.22)], 6, "steel", True)
        lathe(g, x, y, [(0.06, zz + 0.18), (0.13, zz + 0.4), (0.04, zz + 0.58), (0.09, zz + 0.74), (0.0, zz + 1.15)], 5, GOLD, True)


def boss(g, c, u, ra, ro, rz):
    """Carved wooden boss hanging under the soffit."""
    v = (-u[1], u[0])
    P = lambda k, j: (c[0] + u[0] * ra * k[0] * j + v[0] * ro * k[1] * j, c[1] + u[1] * ra * k[0] * j + v[1] * ro * k[1] * j)
    n = 8
    ks = [(math.cos(TAU * i / n) * (1.0 if i % 2 else 0.88), math.sin(TAU * i / n) * (1.0 if i % 2 else 0.88)) for i in range(n)]
    for i in range(n):
        a, b = ks[i], ks[(i + 1) % n]
        g.face([(*P(a, 1.0), c[2] - 0.03), (*P(a, 0.55), c[2] - rz * 0.8), (*P(b, 0.55), c[2] - rz * 0.8), (*P(b, 1.0), c[2] - 0.03)], "teal_dark", None, None,
               (0.45, 0.56, 0.60) if i % 2 else (0.62, 0.74, 0.76))
        g.face([(*P(a, 0.55), c[2] - rz * 0.8), (c[0], c[1], c[2] - rz), (*P(b, 0.55), c[2] - rz * 0.8)], "teal_dark", None, None, (0.75, 0.88, 0.88))


def cesme_cols(cl):
    cl.box(0, 0, 4.25, 4.25, 1.2)
    cl.box(0, 0, CB, CB, 7.4)


# ================================================================ Tophane Saat Kulesi
EDGE = "metal"                                     # the lead-dressed dark lips of every cornice


def corner_ring(core, i0, i1, d):
    """Square of half width core with two projecting blocks (i0 .. i1 along the side, out to d) at every corner."""
    q = [(core, i0), (d, i0), (d, i1), (i1, i1), (i1, d), (i0, d), (i0, core)]
    out = []
    for cs, sn in SQ4:
        out += [(x * cs - y * sn, x * sn + y * cs) for x, y in q]
    return out


def dark_cornice(g, ring, z, h, o, sw="trim"):
    mould(g, ring, cornice(z, h, o), sw)
    mould(g, ring, [(o - 0.01, z + h * 0.9), (o + 0.05, z + h * 0.93), (o + 0.05, z + h * 1.06), (0.0, z + h * 1.14)], EDGE)


def urn(g, x, y, z, s=1.0, seg=5):
    """Pedestal, ball and flame."""
    bx(g, x - 0.26 * s, x + 0.26 * s, y - 0.26 * s, y + 0.26 * s, z, z + 0.26 * s, "white")
    lathe(g, x, y, [(r * s, z + h * s) for r, h in ((0.12, 0.24), (0.31, 0.53), (0.09, 0.88), (0.14, 1.04), (0.0, 1.38))], seg, "white", True)


def louvre(g, F, op, o):
    fill(g, F, op, o, "wood_dark", 0.6)
    zt = op.zs if op.rise > 0 else op.top
    for s in (-1, 1):
        a = op.a + s * op.w / 4
        obox(g, F, a - op.w / 4 + 0.03, a + op.w / 4 - 0.03, op.z0 + 0.03, zt - 0.04, o, o + 0.06, "shutter_wood", skip=("back", "bottom"), shade=0.75)


def saat(g):
    ring1 = corner_ring(1.78, 0.86, 1.94, 2.42)
    bx(g, -3.05, 3.05, -3.05, 3.05, -0.6, 0.14, "stone_light", 0.95)
    # pedestal storey
    for F, L in edges(ring1):
        rect(g, F, 0, L, 0.1, 1.3, 0, CREAM)
    mould(g, ring1, [(0.16, 0.1), (0.16, 0.34), (0.0, 0.46)], "trim")
    mould(g, ring1, [(0.0, 1.12), (0.14, 1.2), (0.14, 1.32), (0.0, 1.38)], "trim")
    flats(g, 1.78, 0.86, 1.94, 2.42, 1.36, "trim")
    # storey 1: arched louvred openings, paired columns on every corner block
    c1 = 1.55
    for k, (nx, ny) in enumerate(SQ4):
        F = frame_of(0, 0, nx, ny, c1)
        op = Op(0, 1.12, 1.4, 3.5, seg=6, back=louvre)
        wall_open(g, F, -c1, c1, 1.36, 4.75, 0, [op], CREAM, 0.26, rev="trim", rev_shade=0.8)
        arch_ring(g, F, op, 0.17, 0, 0.09, "white")
        for s in (-1, 1):
            obox(g, F, s * 1.4 - 0.24, s * 1.4 + 0.24, 1.36, 4.7, 0, 0.16, "trim", skip=("back", "top", "bottom"))
            for a in (1.13, 1.67):
                p = F.p(s * a, 0, 2.14 - c1)
                shaft(g, p[0], p[1], 1.36, 4.62, 0.185)
        if k % 2 == 0:
            lathe_disc(g, F, 0, 4.62, 0.36, 0.0, 0.1, "wood_dark")
            img(g, F, "tugra", 0, 4.35, 0.54, 0.54, 0.13)
    for F, L in edges(offset(ring1, -0.03)):
        rect(g, F, 0, L, 4.62, 5.0, 0, CREAM)
    under(g, 1.75, 0.89, 1.91, 2.39, 4.62)
    dark_cornice(g, offset(ring1, -0.03), 4.98, 0.42, 0.26)
    flats(g, 1.78, 0.86, 1.94, 2.42, 5.41, EDGE)
    for sx in (-1, 1):
        for sy in (-1, 1):
            urn(g, sx * 2.08, sy * 1.4, 5.42, 0.95)
            urn(g, sx * 1.4, sy * 2.08, 5.42, 0.95)
    # storey 2: fluted pilasters, louvred windows under segmental pediments
    c2 = 1.42
    body(g, c2, 5.41, 8.3, 1.0, 5.75, 7.45, rise=0)
    sq2 = square(c2)
    dark_cornice(g, sq2, 8.2, 0.46, 0.42)
    flat(g, square(c2 + 0.3), 8.72, EDGE)
    # storey 3: arched windows between garlanded pilasters
    c3 = 1.27
    body(g, c3, 8.7, 11.1, 0.78, 9.1, 10.75, rise=None, garland=True)
    sq3 = square(c3)
    for F, L in edges(sq3):
        for k in range(7):
            a = L * (k + 0.5) / 7
            obox(g, F, a - 0.09, a + 0.09, 10.98, 11.14, 0, 0.26, "white", skip=("back", "top", "left", "right"))
    dark_cornice(g, sq3, 11.0, 0.5, 0.48)
    bx(g, -1.45, 1.45, -1.45, 1.45, 11.5, 11.78, "trim")
    mould(g, square(1.45), [(0.0, 11.66), (0.07, 11.7), (0.07, 11.8), (0.0, 11.83)], EDGE)
    # clock storey
    cz, r = 12.72, 0.70
    for k, (nx, ny) in enumerate(SQ4):
        F = frame_of(0, 0, nx, ny, 0.92)
        rect(g, F, -0.92, 0.92, 11.78, 13.25, 0, CREAM)
        lathe_disc(g, F, 0, cz, r + 0.17, 0.0, 0.17, "white", 16)
        ringface(g, F, 0, cz, r - 0.08, r + 0.07, 0.20, "wood_dark", 20)
        img(g, F, "clock", 0, cz - r, 2 * r, 2 * r, 0.23, 1.1)
        # volutes on both sides, dying into the plinth
        for s in (-1, 1):
            pr = [(0.86, 11.8), (1.42, 11.8), (1.42, 12.0), (1.16, 12.3), (1.06, 12.7), (1.14, 13.05), (1.12, 13.3), (0.86, 13.3)]
            pts = [(s * a, z) for a, z in pr]
            for o, q in ((0.0, 1), (-0.34, -1)):
                g.face([F.p(a, z, o) for a, z in pts], "white", tuple(F.n * q), None, 0.98)
            for (a0, h0), (a1, h1) in zip(pr[1:], pr[2:]):
                g.face([F.p(s * a0, h0, -0.34), F.p(s * a0, h0, 0.0), F.p(s * a1, h1, 0.0), F.p(s * a1, h1, -0.34)], "white",
                       tuple(F.u * s * max(0.1, h1 - h0) + UP * (a0 - a1)), None, 0.92)
        # segmental hood over the dial
        op = Op(0, 2 * (r + 0.17), cz, cz, r + 0.17, seg=8)
        arch_ring(g, F, op, 0.13, -0.1, 0.27, "trim", 1.0, legs=False)
    dark_cornice(g, square(0.95), 13.25, 0.3, 0.26)
    for sx in (-1, 1):
        for sy in (-1, 1):
            urn(g, sx * 1.02, sy * 1.02, 13.55, 0.62, 5)
            urn(g, sx * 1.28, sy * 1.28, 11.8, 0.55, 5)
    lathe(g, 0, 0, [(0.98, 13.5), (0.98, 13.75), (0.92, 14.1), (0.70, 14.45), (0.42, 14.66), (0.5, 14.84), (0.5, 14.94), (0.2, 15.0)], 12, "white", True, 0.97)
    # black flagpole with its gilded spearhead, the flag flying from the top
    P = 27.4
    lathe(g, 0, 0, [(0.13, 14.9), (0.11, 19.0), (0.07, P)], 6, "black", True)
    lathe(g, 0, 0, [(0.10, P - 0.05), (0.15, P + 0.12), (0.06, P + 0.28), (0.13, P + 0.6), (0.0, P + 1.25)], 6, GOLD, True)
    fw, fh, m = 5.4, 3.6, 6
    for i in range(m):
        q = []
        for f, top in ((i / m, 0), ((i + 1) / m, 0), ((i + 1) / m, 1), (i / m, 1)):
            q.append((0.1 + fw * f * 0.94, 0.42 * math.sin(f * 6.0) * f ** 0.5, P - 0.35 - fh * (1 - top) - 0.55 * f))
        pic(g, q, "flag", 0.92 + 0.10 * (i % 2), True, crop=(i / m, 0, (i + 1) / m, 1))
    # the big stone cannonball on its own block, small ones at the foot
    bx(g, 2.35, 3.75, -3.4, -2.0, -0.5, 0.95, "stone_light", 0.98)
    bx(g, 2.27, 3.83, -3.48, -1.92, 0.95, 1.1, "trim")
    ball(g, 3.05, -2.7, 1.09, 0.6, 12, 7, "stone_light")
    for x, y, r in ((-3.35, -1.6, 0.24), (-3.4, 1.2, 0.27), (-1.2, -3.4, 0.24), (1.4, 3.35, 0.26), (3.35, 0.8, 0.25)):
        ball(g, x, y, 0.0, r, 6, 4, "concrete")
    # brass posts and black rope
    R = 4.5
    pts = [(R * a, R * b) for a, b in ((-1, -1), (-0.33, -1), (0.33, -1), (1, -1), (1, -0.33), (1, 0.33), (1, 1), (0.33, 1), (-0.33, 1), (-1, 1), (-1, 0.33), (-1, -0.33))]
    for i, (x, y) in enumerate(pts):
        lathe(g, x, y, [(0.16, 0.0), (0.05, 0.1), (0.05, 0.98), (0.0, 1.08)], 5, GOLD, True, (0.86, 0.80, 0.72))
        x2, y2 = pts[(i + 1) % len(pts)]
        c = [Vector((x + (x2 - x) * f, y + (y2 - y) * f, 0.92 - 0.34 * 4 * f * (1 - f))) for f in (0, 0.25, 0.5, 0.75, 1)]
        n = Vector((y2 - y, x - x2, 0)).normalized() * 0.02
        for p, q in zip(c, c[1:]):
            for k in (-1, 1):
                g.face([tuple(p + n * k - UP * 0.035), tuple(q + n * k - UP * 0.035), tuple(q + n * k + UP * 0.035), tuple(p + n * k + UP * 0.035)], "black", tuple(n * k))


def square(c):
    return [(-c, -c), (c, -c), (c, c), (-c, c)]


def flats(g, core, i0, i1, d, z, sw):
    """Horizontal top of corner_ring, slightly inside it."""
    flat(g, square(core), z, sw)
    for cs, sn in SQ4:
        for q in ([(core, i0), (d, i0), (d, i1), (core, i1)], [(core, -i1), (d, -i1), (d, -i0), (core, -i0)]):
            flat(g, [(x * cs - y * sn, x * sn + y * cs) for x, y in q], z, sw)


def under(g, core, i0, i1, d, z):
    for cs, sn in SQ4:
        for q in ([(1.5, i0), (d, i0), (d, i1), (1.5, i1)], [(1.5, -i1), (d, -i1), (d, -i0), (1.5, -i0)], [(1.5, -i0), (core, -i0), (core, i0), (1.5, i0)]):
            flat(g, [(x * cs - y * sn, x * sn + y * cs) for x, y in q], z, "trim", 0.7, True)


def shaft(g, x, y, z0, z1, r):
    lathe(g, x, y, [(r * 1.5, z0), (r * 1.4, z0 + 0.13), (r, z0 + 0.3), (r * 0.86, z1 - 0.28), (r * 1.45, z1 - 0.1)], 5, "white", True)


def body(g, c, z0, z1, w, wz0, wz1, rise, garland=False):
    """Upper storey: walls with a recessed louvred window, pilasters at the corners, moulded hood."""
    for nx, ny in SQ4:
        F = frame_of(0, 0, nx, ny, c)
        op = Op(0, w, wz0, wz1 if rise == 0 else wz1 - w / 2, rise, seg=6 if rise is None else 1, back=louvre)
        wall_open(g, F, -c, c, z0, z1, 0, [op], CREAM, 0.2, rev="trim", rev_shade=0.8)
        arch_ring(g, F, op, 0.14, 0, 0.1, "white")
        obox(g, F, -w / 2 - 0.24, w / 2 + 0.24, wz0 - 0.16, wz0, 0, 0.2, "white", skip=("back",))
        if garland:
            for s in (-1, 1):
                obox(g, F, s * (c - 0.24) - 0.22, s * (c - 0.24) + 0.22, z0, z1, 0, 0.07, "white", skip=("back", "top", "bottom"))
                img(g, F, "relief_vase", s * (c - 0.24), z0 + 0.42, 0.38, 1.75, 0.09)
                obox(g, F, s * (w / 2 + 0.07) - 0.12, s * (w / 2 + 0.07) + 0.12, op.zs - 0.18, op.zs, 0, 0.17, "white", skip=("back",))
        else:
            for s in (-1, 1):
                for a in (c - 0.17, c - 0.52):
                    obox(g, F, s * a - 0.13, s * a + 0.13, z0 + 0.1, z1 - 0.32, 0, 0.09, "white", skip=("back", "top", "bottom"))
                    obox(g, F, s * a - 0.17, s * a + 0.17, z1 - 0.38, z1 - 0.14, 0, 0.14, "white", skip=("back", "top"))
                obox(g, F, s * (w / 2 + 0.22) - 0.09, s * (w / 2 + 0.22) + 0.09, wz1 - 0.42, wz1 + 0.1, 0, 0.2, "white", skip=("back",))
            obox(g, F, -w / 2 - 0.36, w / 2 + 0.36, wz1 + 0.1, wz1 + 0.22, 0, 0.27, "white", skip=("back",))
            q = Op(0, w + 0.62, wz1 + 0.2, wz1 + 0.2, 0.36, seg=6)
            arch_ring(g, F, q, 0.1, 0, 0.27, "white", legs=False)


def lathe_disc(g, F, a, z, r, o0, o1, sw, seg=14):
    """Round plate on a wall."""
    P = lambda i, o: F.p(a + r * math.cos(TAU * i / seg), z + r * math.sin(TAU * i / seg), o)
    g.face([P(i, o1) for i in range(seg)], sw, tuple(F.n))
    for i in range(seg):
        t = TAU * (i + 0.5) / seg
        g.face([P(i, o0), P(i + 1, o0), P(i + 1, o1), P(i, o1)], sw, tuple(F.u * math.cos(t) + UP * math.sin(t)), None, 0.85)


def ringface(g, F, a, z, r0, r1, o, sw, seg):
    P = lambda i, r: F.p(a + r * math.cos(TAU * i / seg), z + r * math.sin(TAU * i / seg), o)
    for i in range(seg):
        g.face([P(i, r0), P(i, r1), P(i + 1, r1), P(i + 1, r0)], sw, tuple(F.n))


def ball(g, x, y, z, r, seg, rings, sw, shade=1.0):
    pr = [(r * math.sin(math.pi * j / rings), z + r - r * math.cos(math.pi * j / rings)) for j in range(rings + 1)]
    lathe(g, x, y, [(0.0 if j in (0, rings) else a, b) for j, (a, b) in enumerate(pr)], seg, sw, True, shade)


def saat_cols(cl):
    cl.box(0, 0, 2.6, 2.6, 11.5)
    cl.box(3.05, -2.7, 0.8, 0.8, 2.3)
    cl.box(0, 0, 4.55, 4.55, 1.05)


# ================================================================ the meydan (Nusretiye's frame)
F_AT, S_AT = (-78.0, 18.7), (-36.0, -7.4)          # fountain, clock tower
PLAZA = [(-85.2, -18.0), (-27.7, -18.0), (-27.7, 25.7), (-90.0, 25.7), (-89.2, 7.7), (-87.7, -5.4)]
APRONS = [(F_AT, 6.9), (S_AT, 6.4)]
# raised lawns: x0, x1, y0, y1
LAWNS = [(-84.6, -80.2, -17.0, 2.2), (-75.8, -57.6, -17.0, 1.6), (-66.0, -49.0, 11.0, 22.6), (-41.2, -31.0, 9.4, 22.6)]
CANNON = [(-63.6, 6.2), (-57.2, 6.2), (-50.8, 6.2)]
CROT = math.radians(52)


def sq_at(c, h):
    return [(c[0] - h, c[1] - h), (c[0] + h, c[1] - h), (c[0] + h, c[1] + h), (c[0] - h, c[1] + h)]


def lawn(g, x0, x1, y0, y1, seed):
    """Lawn in mowing stripes behind a low white wall with a broad seat, clipped hedge and a flower border inside."""
    w, H = 0.42, 0.46
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    inner = offset(ring, -w)
    E, I = edges(ring), edges(inner)
    for (F, L), (Fi, Li) in zip(E, I):
        n = max(1, round(L / 6))
        for k in range(n):
            a0, a1, b0, b1 = L * k / n, L * (k + 1) / n, Li * k / n, Li * (k + 1) / n
            g.face([F.p(a0, -0.4), F.p(a1, -0.4), F.p(a1, H - 0.1), F.p(a0, H - 0.1)], "white", tuple(F.n), None, 0.9)
            c0, c1 = F.p(a0, H - 0.1, 0.05), F.p(a1, H - 0.1, 0.05)
            d0, d1 = F.p(a0, H, 0.05), F.p(a1, H, 0.05)
            g.face([c0, c1, d1, d0], "white", tuple(F.n), None, 1.0)
            g.face([d0, d1, Fi.p(b1, H), Fi.p(b0, H)], "white", (0, 0, 1), None, 1.0)
            g.face([Fi.p(b0, 0.2), Fi.p(b1, 0.2), Fi.p(b1, H), Fi.p(b0, H)], "white", tuple(-Fi.n), None, 0.75)
    X0, X1, Y0, Y1 = x0 + w, x1 - w, y0 + w, y1 - w
    z = 0.27
    n = max(2, round((X1 - X0) / 1.7))
    m = max(1, round((Y1 - Y0) / 7))
    for i in range(n):
        a, b = X0 + (X1 - X0) * i / n, X0 + (X1 - X0) * (i + 1) / n
        for j in range(m):
            c, d = Y0 + (Y1 - Y0) * j / m, Y0 + (Y1 - Y0) * (j + 1) / m
            g.face([(a, c, z), (b, c, z), (b, d, z), (a, d, z)], "plant", (0, 0, 1), None, (0.90, 0.98, 0.80) if i % 2 else (0.74, 0.88, 0.70))
    for F, L in edges(offset(inner, -0.5)):
        hedge(g, F.p(0.0, 0)[:2], F.p(L, 0)[:2], 0.32, 0.62, 0.2, seed)


def hedge(g, p0, p1, w=0.5, h=0.85, z=0.0, seed=0):
    """Clipped hedge with a slightly uneven crown."""
    a, b = Vector((*p0, 0)), Vector((*p1, 0))
    L = (b - a).length
    u = (b - a) / L
    n = Vector((u.y, -u.x, 0))
    m = max(1, round(L / 4.0))
    row = []
    for i in range(m + 1):
        c = a + u * (L * i / m)
        k = 0.06 * math.sin(i * 2.1 + seed)
        row.append([c + n * (w + k) + UP * z, c + n * (w - 0.06 - k) + UP * (z + h - 0.12 + k), c + UP * (z + h + k), c - n * (w - 0.06 + k) + UP * (z + h - 0.12 + k), c - n * (w - k) + UP * z])
    for i in range(m):
        for j in range(4):
            g.face([tuple(row[i][j]), tuple(row[i + 1][j]), tuple(row[i + 1][j + 1]), tuple(row[i][j + 1])], "plant_dark", tuple(n * (1.5 - j) + UP * 1.0), None,
                   (0.72, 1.0, 1.08, 0.72)[j])
    for r, s in ((row[0], -1), (row[-1], 1)):
        g.face([tuple(p) for p in r], "plant_dark", tuple(u * s), None, 0.8)


def cannon(g, x, y, rot):
    """Bronze Ottoman gun on a wooden field carriage (Tophane = the cannon foundry)."""
    u = (math.cos(rot), math.sin(rot))
    n = (-u[1], u[0])
    el = math.radians(9)
    ax = Vector((u[0] * math.cos(el), u[1] * math.cos(el), math.sin(el)))
    side = Vector((n[0], n[1], 0))
    up = ax.cross(side)
    C = Vector((x, y, 1.02))
    seg = 7
    prof = [(-1.32, 0.0), (-1.22, 0.12), (-1.1, 0.09), (-1.04, 0.26), (-0.22, 0.22), (-0.2, 0.25), (-0.1, 0.19),
            (1.0, 0.145), (1.2, 0.205), (1.28, 0.205), (1.28, 0.1), (1.1, 0.09)]
    P = lambda t, r, i: tuple(C + ax * t + side * (r * math.cos(TAU * i / seg)) + up * (r * math.sin(TAU * i / seg)))
    bronze = (1.02, 0.92, 0.62)
    for (t0, r0), (t1, r1) in zip(prof, prof[1:]):
        for i in range(seg):
            m = side * math.cos(TAU * (i + 0.5) / seg) + up * math.sin(TAU * (i + 0.5) / seg)
            if t1 <= t0:
                m = ax if t1 == t0 else -m
            pts = [P(t0, r0, i), P(t0, r0, i + 1), P(t1, r1, i + 1), P(t1, r1, i)]
            if r0 == 0:
                pts = pts[1:]
            g.face(pts, "wood_light", tuple(m), None, bronze if t1 >= t0 else (0.3, 0.25, 0.2), True)
    g.face([P(1.1, 0.09, i) for i in range(seg)], "black", tuple(ax))
    # carriage: cheeks, trail, axle, spoked wheels
    q = lambda a, b, z: (x + u[0] * a + n[0] * b, y + u[1] * a + n[1] * b, z)
    for s in (-1, 1):
        g.beam(q(0.35, s * 0.3, 0.86), q(-1.75, s * 0.17, 0.14), 0.11, 0.3, "oxblood")
        wheel(g, q(0.05, s * 0.52, 0.62), side * s, Vector((*u, 0)), 0.62)
    g.beam(q(0.05, -0.6, 0.62), q(0.05, 0.6, 0.62), 0.13, 0.13, "wood_dark")


def wheel(g, c, n, u, r):
    c = Vector(c)
    k = 10
    P = lambda i, rr, o: tuple(c + u * (rr * math.cos(TAU * i / k)) + UP * (rr * math.sin(TAU * i / k)) + n * o)
    for i in range(k):
        m = u * math.cos(TAU * (i + 0.5) / k) + UP * math.sin(TAU * (i + 0.5) / k)
        g.face([P(i, r, -0.05), P(i + 1, r, -0.05), P(i + 1, r, 0.05), P(i, r, 0.05)], "metal", tuple(m))
        for o, s in ((0.05, 1), (-0.05, -1)):
            g.face([P(i, r - 0.11, o), P(i, r, o), P(i + 1, r, o), P(i + 1, r - 0.11, o)], "oxblood", tuple(n * s))
    for i in range(0, k, 2):
        t = TAU * i / k
        e, f = u * math.cos(t) + UP * math.sin(t), (UP * math.cos(t) - u * math.sin(t)) * 0.035
        for o in (0.03, -0.03):
            q = [c + e * 0.08 - f, c + e * (r - 0.09) - f, c + e * (r - 0.09) + f, c + e * 0.08 + f]
            g.face([tuple(p + n * o) for p in q], "oxblood", tuple(n * o), None, 0.92)
    g.beam(tuple(c - n * 0.1), tuple(c + n * 0.12), 0.2, 0.2, "wood_dark")


def tulips(g, x, y, r):
    """Round mounded bed: red tulips with a white crescent and star, readable from the road (north side)."""
    lathe(g, x, y, [(r + 0.2, 0.22), (r + 0.2, 0.36), (r, 0.42), (r - 0.06, 0.3)], 18, "white", False)
    z = lambda px, py: 0.52 + 0.62 * (0.5 - (py - y) / (2 * r))              # tilted up away from the street
    n = 20
    rim = [(x + (r - 0.1) * math.cos(TAU * i / n), y + (r - 0.1) * math.sin(TAU * i / n)) for i in range(n)]
    for i in range(n):
        a, b = rim[i], rim[(i + 1) % n]
        k = 0.92 + 0.08 * (i % 2)
        g.face([(*a, 0.2), (*b, 0.2), (*b, z(*b)), (*a, z(*a))], "plant_dark", (a[0] - x, a[1] - y, 0), None, 0.9)
        m = lambda p, f: (x + (p[0] - x) * f, y + (p[1] - y) * f)
        for f0, f1, q in ((1.0, 0.66, 1), (0.66, 0.33, 0), (0.33, 0.0, 1)):
            c = [m(a, f0), m(b, f0), m(b, f1), m(a, f1)][:4 if f1 else 3]
            g.face([(*p, z(*p)) for p in c], "flower_red", (0, 0, 1), None, k if q else 1.92 - k)
    U = lambda a, h: (x - a * r, y - h * r)                                   # seen from the street: right = -x, up = -y
    W = lambda p: (*p, z(*p) + 0.05)
    T = [math.radians(48 + 264 * i / 12) for i in range(13)]
    o = [U(-0.18 + 0.52 * math.cos(t), 0.52 * math.sin(t)) for t in T]
    e = [U(-0.05 + 0.41 * math.cos(math.radians(62 + 236 * i / 12)), 0.41 * math.sin(math.radians(62 + 236 * i / 12))) for i in range(13)]
    for i in range(12):
        g.face([W(o[i]), W(o[i + 1]), W(e[i + 1]), W(e[i])], "white", (0, 0, 1))
    c = (0.42, 0.0)
    st = [U(c[0] + (0.24 if k % 2 == 0 else 0.095) * math.cos(math.pi + TAU * k / 10), c[1] + (0.24 if k % 2 == 0 else 0.095) * math.sin(math.pi + TAU * k / 10)) for k in range(10)]
    for k in range(10):
        g.face([W(U(*c)), W(st[k]), W(st[(k + 1) % 10])], "white", (0, 0, 1))


def meydan(g, P):
    holes = [sq_at(*a) for a in APRONS] + [[(a + 0.1, c + 0.1), (b - 0.1, c + 0.1), (b - 0.1, d - 0.1), (a + 0.1, d - 0.1)] for a, b, c, d in LAWNS]
    pave(g, P, PLAZA, ("setts", 4.0, (1.0, 0.955, 0.88)), 0.06, holes=holes)
    for (c, h), tint in zip(APRONS, ((1.0, 0.86, 0.74), (1.0, 0.95, 0.86))):
        pave(g, P, sq_at(c, h), ("ashlar", 2.4, tint), 0.10, holes=[sq_at(c, 2.4)])
        for F, L in edges(sq_at(c, h + 0.28)):
            for k in range(2):
                a, b = L * k / 2, L * (k + 1) / 2
                g.face([F.p(a, 0.13, 0), F.p(b, 0.13, 0), F.p(b, 0.13, -0.5), F.p(a, 0.13, -0.5)], "white", (0, 0, 1), None, 0.95)
                g.face([F.p(a, 0.0, 0), F.p(b, 0.0, 0), F.p(b, 0.13, 0), F.p(a, 0.13, 0)], "white", tuple(F.n), None, 0.85)
    for i, l in enumerate(LAWNS):
        lawn(g, *l, i)
    # beds of red tulips planted as the crescent and star, tilted towards the street
    for x, y, r in ((-57.5, 16.8, 3.6), (-36.1, 16.0, 2.9)):
        tulips(g, x, y, r)
    # hedge and low wall along Nusretiye's fence
    for y0, y1 in ((-17.4, 2.4), (3.6, 22.0)):
        rbox(g, (-28.45, (y0 + y1) / 2), (0, 1), (y1 - y0) / 2, 0.55, -0.4, 0.42, "white", 0.96)
        hedge(g, (-28.45, y0 + 0.25), (-28.45, y1 - 0.25), 0.36, 0.55, 0.40, y0)
    # guns on their pale strip, pyramids of shot between them
    x0, x1, y0, y1 = -67.4, -46.9, 4.4, 8.0
    pave(g, P, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], ("ashlar", 2.4, (1.0, 0.95, 0.86)), 0.10)
    for x, y in CANNON:
        cannon(g, x, y, CROT)
    for x, y in ((-60.4, 5.6), (-54.0, 5.6)):
        r = 0.2
        for dx, dy, z in ((-r, -r * 0.6, 0.1), (r, -r * 0.6, 0.1), (0, r * 1.15, 0.1), (0, 0, 0.1 + r * 1.62)):
            ball(g, x + dx, y + dy, z, r, 7, 4, "metal", 1.0)
    for x, y in ((-68.3, 9.6), (-87.0, 9.9), (-68.6, 24.6), (-78.0, -2.0), (-46.9, 8.8), (-46.0, 23.4), (-43.4, -14.6), (-30.4, 0.8)):
        street_lamp(g, x, y, 4.1)
    for x, y, r in ((-70.6, 3.2, 0.0), (-73.4, 3.2, 0.0), (-43.6, -1.6, -math.pi / 2), (-43.6, -10.6, -math.pi / 2), (-36.0, 7.8, 0.0), (-79.0, -8.0, -math.pi / 2), (-76.9, -8.0, math.pi / 2),
                    (-52.6, -14.5, 0.0)):
        bench(g, x, y, r)


def meydan_cols(cl):
    for x0, x1, y0, y1 in LAWNS:
        cl.box((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, 1.1, follow=True)
    for y0, y1 in ((-17.4, 2.4), (3.6, 22.0)):
        cl.box(-28.45, (y0 + y1) / 2, 0.55, (y1 - y0) / 2, 1.1, follow=True)
    for x, y in CANNON:
        cl.box(x - 0.25 * math.cos(CROT), y - 0.25 * math.sin(CROT), 1.45, 0.62, 1.3, rot=CROT, follow=True)
