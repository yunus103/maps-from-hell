# Galata's town houses for build_galata.py: plastered 2-5 storey houses with windows on every open wall, tiled hip or
# flat parapet roofs and timber bay windows. Used by the hillside (gl_hill) and the shop houses of Yüksek Kaldırım
# (gl_stairs), which bring their own street fronts.
import math

import gl_atlas as GA
from gl_geo import h01, mul
from gl_kit import GLASS, Face, masonry, plaster, stamp, wall, window

BODY = [("coral", (1.0, 0.95, 0.9)), ("cream", (1.0, 0.97, 0.92)), ("mustard", (1.0, 0.95, 0.88)), ("khaki", (1.16, 1.1, 1.06)),
        ("pink", (1.0, 0.95, 0.92)), ("mint", (0.98, 0.97, 0.94)), ("trim", (0.94, 0.9, 0.86)), ("orange", (0.95, 0.88, 0.86)),
        ("sky", (0.98, 0.96, 0.95)), ("stone", (1.12, 1.06, 0.98)), ("lilac", (1.0, 0.95, 0.94)), ("turquoise", (0.95, 0.96, 0.98))]
SHUTTERS = [None, "shutter_green", None, "shutter_wood", None, None, "shutter_blue", None]
FH = 3.05                   # upper storey height
RUBBLE = ("cobble", 4.0, (0.84, 0.79, 0.72))      # every plinth and retaining wall of the hillside


def tower_cap(pts):
    """Highest roof a house on pts may have so the tower stays in view from Kamondo's foot (the ray to 20 m up the shaft)."""
    cx, cy, cz = -1088.0, -760.0, 5.0
    tx, ty, tz = -1043.0 - cx, -667.0 - cy, 41.0 - cz
    D = math.hypot(tx, ty)
    along = [((x - cx) * tx + (y - cy) * ty) / D for x, y in pts]
    off = [((x - cx) * ty - (y - cy) * tx) / D * D / max(1.0, a) for (x, y), a in zip(pts, along)]
    if min(off) > 8.0 or max(off) < -8.0 or min(along) < 0:
        return 99.0
    return cz + min(along) / D * tz


def flat_window(b, F, l, z, w, h, shut=None, tcol=(1, 1, 1)):
    """Painted-on window for walls seen from afar: surround and dark glass on two planes."""
    F.quad(b, l - w / 2 - 0.12, l + w / 2 + 0.12, z - 0.12, z + h + 0.14, 0.04, "trim", None, tcol)
    F.quad(b, l - w / 2, l + w / 2, z, z + h, 0.08, "glass", (z - 0.1, z + 2.2 * h), GLASS)
    if shut:
        for sg in (-1, 1):
            c = l + sg * (w / 2 + 0.12 + 0.24)
            F.quad(b, c - 0.23, c + 0.23, z - 0.05, z + h + 0.05, 0.07, shut, (z, z + h), (1, 1, 1))


def window_grid(b, F, L, rows, k, shut=None, pitch=2.25):
    """One flat window per ~pitch metres on every row (sill heights)."""
    n = max(1, round((L - 0.5) / pitch))
    for z in rows:
        for i in range(n):
            flat_window(b, F, L * (i + 0.5) / n, z, 0.92, 1.5, shut if L / n > 2.15 else None)


class House:
    """Footprint frame: o = front left corner seen from the front, u along the front, w wide, d deep."""

    def __init__(s, o, u, w, d):
        s.o, s.u, s.w, s.d = o, u, w, d
        s.n = (u[1], -u[0])
        A, u_, n = o, u, s.n
        B = (A[0] + u[0] * w, A[1] + u[1] * w)
        D = (A[0] - n[0] * d, A[1] - n[1] * d)
        C = (B[0] - n[0] * d, B[1] - n[1] * d)
        s.corners = [A, B, C, D]
        s.front, s.right = Face(A, u, n), Face(B, (-n[0], -n[1]), u)
        s.back, s.left = Face(C, (-u[0], -u[1]), (-n[0], -n[1])), Face(D, n, (-u[0], -u[1]))

    def p(s, l, m, z):
        return (s.o[0] + s.u[0] * l - s.n[0] * m, s.o[1] + s.u[1] * l - s.n[1] * m, z)


def hip_roof(b, H, zt, k, over=0.38, pitch=0.62, soffit=True):
    w, d, e = H.w, H.d, over
    sw = ("roof", "roof", "roof_pale", "roof_dark")[k % 4]
    half = min(w, d) / 2 + e
    rise = half * pitch
    if w >= d:
        r0, r1 = (half - e, d / 2), (w - half + e, d / 2)
    else:
        r0, r1 = (w / 2, half - e), (w / 2, d - half + e)
    c = [(-e, -e), (w + e, -e), (w + e, d + e), (-e, d + e)]
    zt += 0.025 * (k % 5)      # neighbours of one height overlap at the eaves: keep their slopes apart
    z0, z1, zr = zt + 0.05, zt + 0.05 + rise, (zt - 0.6 * rise, zt + 1.1 * rise)
    E = [H.p(*q, z0) for q in c]
    R0, R1 = H.p(*r0, z1), H.p(*r1, z1)
    faces = ([E[0], E[1], R1, R0], [E[1], E[2], R1], [E[2], E[3], R0, R1], [E[3], E[0], R0]) if w >= d else \
        ([E[0], E[1], R0], [E[1], E[2], R1, R0], [E[2], E[3], R1], [E[3], E[0], R0, R1])
    cen = H.p(w / 2, d / 2, z0 - 3)
    v = 0.9 + 0.14 * h01(k, 71)
    for i, f in enumerate(faces):
        m = [sum(q[j] for q in f) / len(f) - cen[j] for j in range(3)]
        b.face(f, sw, m, zr, [(v * 0.86,) * 3 if q[2] < z1 - 0.01 else (v * 1.08,) * 3 for q in f])
    for i in range(4):          # eave board and soffit
        p, q = c[i], c[(i + 1) % 4]
        nn = H.p((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0)
        out = (nn[0] - cen[0], nn[1] - cen[1], 0.0)
        b.face([H.p(*p, z0 - 0.17), H.p(*q, z0 - 0.17), H.p(*q, z0), H.p(*p, z0)], "trim", out, None, (0.95, 0.92, 0.88))
        if not soffit:
            continue
        ins = lambda t: (min(max(t[0], 0.0), w), min(max(t[1], 0.0), d))
        b.face([H.p(*p, z0 - 0.17), H.p(*q, z0 - 0.17), H.p(*ins(q), z0 - 0.17), H.p(*ins(p), z0 - 0.17)], "trim", (0, 0, -1), None,
               (0.55, 0.52, 0.5))
    cl, cm = w * (0.3 + 0.4 * h01(k, 72)), d * 0.72
    zc = z1 + 0.35
    box(b, H, cl - 0.3, cl + 0.3, cm - 0.24, cm + 0.24, z0 + 0.1, zc, "coral", (0.82, 0.72, 0.68))
    box(b, H, cl - 0.38, cl + 0.38, cm - 0.32, cm + 0.32, zc, zc + 0.12, "trim", (0.85, 0.82, 0.78))


def box(b, H, l0, l1, m0, m1, z0, z1, sw, col):
    c = [(l0, m0), (l1, m0), (l1, m1), (l0, m1)]
    mid = H.p((l0 + l1) / 2, (m0 + m1) / 2, 0)
    for i in range(4):
        p, q = H.p(*c[i], 0), H.p(*c[(i + 1) % 4], 0)
        out = ((p[0] + q[0]) / 2 - mid[0], (p[1] + q[1]) / 2 - mid[1], 0.0)
        b.face([(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1), (p[0], p[1], z1)], sw, out, None, col)
    b.face([H.p(*q, z1) for q in c], sw, (0, 0, 1), None, mul(col, 1.08))


def flat_roof(b, H, zt, k):
    """Terrace roof inside a coped parapet, with the stair hut on it."""
    w, d, t = H.w, H.d, 0.22
    zp = zt + 0.55
    o, i_ = [(0, 0), (w, 0), (w, d), (0, d)], [(t, t), (w - t, t), (w - t, d - t), (t, d - t)]
    cen = H.p(w / 2, d / 2, 0)
    b.face([H.p(*q, zt + 0.05) for q in i_], "concrete", (0, 0, 1), None, (1.0, 0.94, 0.86))
    for j in range(4):
        a, c, e, f = o[j], o[(j + 1) % 4], i_[(j + 1) % 4], i_[j]
        b.face([H.p(*a, zp), H.p(*c, zp), H.p(*e, zp), H.p(*f, zp)], "trim", (0, 0, 1), None, (0.98, 0.95, 0.9))
        m = H.p((f[0] + e[0]) / 2, (f[1] + e[1]) / 2, 0)
        b.face([H.p(*f, zt + 0.05), H.p(*e, zt + 0.05), H.p(*e, zp), H.p(*f, zp)], "trim", (cen[0] - m[0], cen[1] - m[1], 0.0), None,
               (0.78, 0.74, 0.7))
    l0 = 0.5 if h01(k, 73) < 0.5 else w - 2.7
    box(b, H, l0, l0 + 2.2, d - 3.0, d - 0.5, zt + 0.05, zt + 2.25, "trim", (0.9, 0.86, 0.8))
    F = Face(H.p(l0, d - 3.0, 0)[:2], H.u, H.n)
    F.quad(b, 0.6, 1.4, zt + 0.06, zt + 1.95, 0.03, "wood_dark", None, (1.1, 1.0, 0.95))
    return zp


def body(b, H, zb, zf, zt, k, flat, skip=(), dirt=2.6, tile=True):
    """Plinth (rubble tile, or plain stone where nobody looks closely) from zb to zf and plaster above, on every wall not in skip."""
    sw, col = BODY[k % len(BODY)]
    top = zt + (0.55 if flat else 0.0)
    for name in ("front", "right", "back", "left"):
        if name in skip:
            continue
        F = getattr(H, name)
        L = H.w if name in ("front", "back") else H.d
        if zf > zb + 0.05:
            if tile:
                masonry(b, F, *RUBBLE, off=(0.0, zf))(0, L, zb, zf)
            else:
                F.quad(b, 0, L, zb, zf, 0.0, "stone", (zb, zf + 3), mul(RUBBLE[2], 0.95))
        plaster(b, F, sw, None, col, (zf - 0.4, zf + dirt))(0, L, zf, top)


def bay(b, F, l, w, z0, z1, floors, depth=0.85, sw="wood_dark", col=(1.25, 1.1, 1.0)):
    """Cumba: a timber bay over the street, one window row per floor on its three sides."""
    F.box(b, l - w / 2, l + w / 2, z0, z1, 0.0, depth, sw, (z0 - 2, z1 + 1), col, under=0.45)
    F.box(b, l - w / 2 - 0.12, l + w / 2 + 0.12, z1, z1 + 0.16, 0.0, depth + 0.14, "trim", None, (1, 1, 1))
    for sg in (-1, 1):          # brackets
        F.box(b, l + sg * (w / 2 - 0.2) - 0.08, l + sg * (w / 2 - 0.2) + 0.08, z0 - 0.45, z0, 0.0, depth * 0.62, sw, None, mul(col, 0.8), top=False)
    ends = (Face(F.p(l - w / 2, 0, 0)[:2], F.n, (-F.u[0], -F.u[1])), Face(F.p(l + w / 2, 0, 0)[:2], F.n, F.u))
    O = Face(F.p(l - w / 2, depth, 0)[:2], F.u, F.n)
    fh = (z1 - z0) / floors
    n = 2 if w < 2.6 else 3
    for f in range(floors):
        z = z0 + fh * f + 0.75
        for i in range(n):
            pane(b, O, w * (i + 0.5) / n, z, w / n - 0.26, fh - 1.05)
        for E_ in ends:
            pane(b, E_, depth / 2, z, depth - 0.34, fh - 1.05)


def pane(b, F, l, z, w, h):
    F.quad(b, l - w / 2 - 0.05, l + w / 2 + 0.05, z - 0.05, z + h + 0.05, 0.03, "wood_light", None, (0.9, 0.85, 0.8))
    F.quad(b, l - w / 2, l + w / 2, z, z + h, 0.06, "glass", (z - 0.1, z + 2.2 * h), GLASS)


def hill_top(zf, floors):
    return zf + floors * FH + 0.3


def hill_house(b, H, zb, zf, floors, k, near=False, left=0.0, right=0.0, hidden=False):
    """A house of the hillside. near = its front is looked at from close by: real window recesses and a panelled door.
    left / right = the roof heights of the houses built against it; hidden = the next row stands close in front."""
    zt = hill_top(zf, floors)
    flat = h01(k, 5) < 0.28
    body(b, H, zb, zf, zt, k, flat, skip=("front",) if near else (), tile=near)
    shut = SHUTTERS[int(h01(k, 6) * len(SHUTTERS))]
    rows = [zf + FH * f + 0.95 for f in range(floors)]
    if near:
        sw, col = BODY[k % len(BODY)]
        n = max(2, round(H.w / 2.3))
        holes, door = [], int(h01(k, 7) * n)
        for f, z in enumerate(rows):
            for i in range(n):
                c = H.w * (i + 0.5) / n
                holes.append((c - 0.5, c + 0.5, zf if f == 0 and i == door else z, z + (1.35 if f == 0 and i == door else 1.55)))
        masonry(b, H.front, *RUBBLE, off=(0.0, zf))(0, H.w, zb, zf)
        wall(b, H.front, 0, H.w, zf, zt + (0.55 if flat else 0.0), holes, plaster(b, H.front, sw, None, col, (zf - 0.4, zf + 2.6)))
        for i, (l0, l1, z0, z1) in enumerate(holes):
            is_door = i == door
            window(b, H.front, l0, l1, z0, z1, lit="wood_mid" if is_door else None, bars=not is_door, hood=i < n or i % 2 == 0,
                   grille=i < n and not is_door)
    else:
        window_grid(b, H.front, H.w, rows[-2:] if hidden else rows, k, shut)
        F = H.front
        l = H.w * (0.25 if h01(k, 7) < 0.5 else 0.75)
        F.quad(b, l - 0.48, l + 0.48, zf, zf + 2.2, 0.1, "wood_mid", None, (0.8, 0.8, 0.8))
    window_grid(b, H.back, H.w, rows[-1:], k)          # the terrace above takes the lower floors
    for F, nb in ((H.right, right), (H.left, left)):
        window_grid(b, F, H.d, [z for z in rows if z > nb + 0.3], k, pitch=3.4)
    if flat:
        flat_roof(b, H, zt, k)
    else:
        hip_roof(b, H, zt, k, soffit=near)
    return zt


# ---------------------------------------------------------------- shops
def recess(b, F, l0, l1, z0, z1, depth, sw, col):
    """Reveals of a hole (the caller draws its back)."""
    for l, sg in ((l0, 1), (l1, -1)):
        b.face([F.p(l, 0, z0), F.p(l, -depth, z0), F.p(l, -depth, z1), F.p(l, 0, z1)], sw, (F.u[0] * sg, F.u[1] * sg, 0.0), None, mul(col, 0.7))
    b.face([F.p(l0, 0, z1), F.p(l1, 0, z1), F.p(l1, -depth, z1), F.p(l0, -depth, z1)], sw, (0, 0, -1), None, mul(col, 0.45))
    b.face([F.p(l0, 0, z0), F.p(l1, 0, z0), F.p(l1, -depth, z0), F.p(l0, -depth, z0)], sw, (0, 0, 1), None, col)


def lm_quad(b, F, l0, l1, z0, z1, d, uv):
    b.quad_lm([F.p(l0, d, z0), F.p(l1, d, z0), F.p(l1, d, z1), F.p(l0, d, z1)], uv)


def awning(b, F, l0, l1, z, depth, cols, drop=0.5):
    n = max(4, round((l1 - l0) / 0.55))
    up = (F.n[0], F.n[1], 1.2)
    for i in range(n):
        a, c = l0 + (l1 - l0) * i / n, l0 + (l1 - l0) * (i + 1) / n
        b.face([F.p(a, 0.02, z), F.p(c, 0.02, z), F.p(c, depth, z - drop), F.p(a, depth, z - drop)], "awn_white", up, None, cols[i % 2])
        b.face([F.p(a, depth, z - drop - 0.24), F.p(c, depth, z - drop - 0.24), F.p(c, depth, z - drop), F.p(a, depth, z - drop)], "awn_white",
               F.n3, None, mul(cols[i % 2], 0.95))
    b.face([F.p(l0, 0.02, z - 0.03), F.p(l1, 0.02, z - 0.03), F.p(l1, depth, z - drop - 0.03), F.p(l0, depth, z - drop - 0.03)], "awn_white",
           (-F.n[0], -F.n[1], -1.2), None, mul(cols[0], 0.6))
    for l, sg in ((l0, -1), (l1, 1)):
        for s2 in (sg, -sg):
            b.face([F.p(l, 0.02, z), F.p(l, depth, z - drop), F.p(l, depth, z - drop - 0.24)], "awn_white",
                   (F.u[0] * s2, F.u[1] * s2, 0.0), None, mul(cols[0], 0.8))


AWN = [[(0.86, 0.16, 0.14), (1, 0.98, 0.94)], [(0.14, 0.34, 0.62), (1, 0.98, 0.94)], [(0.12, 0.42, 0.28), (1, 0.96, 0.86)], [(0.95, 0.6, 0.12), (1, 0.98, 0.94)]]
SHOP_WOOD = [("wood_mid", (1.0, 0.95, 0.9)), ("teal_dark", (1, 1, 1)), ("oxblood", (1, 1, 1)), ("green_dark", (1, 1, 1)), ("wood_dark", (1.3, 1.15, 1.0))]


def shopfront(b, F, l0, l1, zf, door, sign, disp, k, h=3.05, awn=True):
    """Timber shop front between l0 and l1 on floor zf: deep display with goods, glazed door (door = its l range or None),
    fascia with the shop's name, striped awning. Returns its top."""
    sw, col = SHOP_WOOD[k % len(SHOP_WOOD)]
    ztop = zf + h
    zd0, zd1 = zf + 0.6, zf + 2.3
    if door and door[0] > (l0 + l1) / 2:
        w0, w1 = l0 + 0.22, door[0] - 0.22
    elif door:
        w0, w1 = door[1] + 0.22, l1 - 0.22
    else:
        w0, w1 = l0 + 0.22, l1 - 0.22
    holes = [(w0, w1, zd0, zd1)] + ([(door[0], door[1], zf, zd1)] if door else [])
    zr = (zf - 1.0, zf + 5.0)
    wall(b, F, l0, l1, zf, ztop, holes, lambda a, c, y0, y1: F.quad(b, a, c, y0, y1, 0.0, sw, zr, col))
    recess(b, F, w0, w1, zd0, zd1, 0.4, sw, col)
    # goods: the picture is cut to the window's shape
    ar, W_ = (w1 - w0) / (zd1 - zd0), 164 / 94
    sub = (0.0, 0.0, 1.0, W_ / ar) if ar > W_ else (0.5 - ar / W_ / 2, 0.0, 0.5 + ar / W_ / 2, 1.0)
    if ar > W_ * 1.15:          # wide windows show two pictures side by side
        m = (w0 + w1) / 2
        a2 = (m - w0) / (zd1 - zd0) / W_
        s2 = (0.5 - a2 / 2, 0.0, 0.5 + a2 / 2, 1.0) if a2 < 1 else (0, 0, 1, 1)
        lm_quad(b, F, w0, m, zd0, zd1, -0.4, GA.uv(disp, sub=s2))
        lm_quad(b, F, m, w1, zd0, zd1, -0.4, GA.uv("disp0" if disp == "disp1" else "disp1" if disp == "disp0" else "disp2", sub=s2))
    else:
        lm_quad(b, F, w0, w1, zd0, zd1, -0.4, GA.uv(disp, sub=sub))
    nb = max(1, round((w1 - w0) / 1.25))
    for i in range(1, nb):
        l = w0 + (w1 - w0) * i / nb
        F.quad(b, l - 0.04, l + 0.04, zd0, zd1, -0.06, sw, zr, mul(col, 0.9))
    F.quad(b, w0, w1, zd1 - 0.42, zd1 - 0.35, -0.07, sw, zr, mul(col, 0.9))
    F.box(b, w0 - 0.1, w1 + 0.1, zd0 - 0.1, zd0, 0.0, 0.16, sw, zr, mul(col, 1.1))
    F.box(b, w0 + 0.05, w1 - 0.05, zf + 0.12, zd0 - 0.2, 0.0, 0.05, sw, zr, mul(col, 0.85), bottom=False)
    if door:
        recess(b, F, door[0], door[1], zf, zd1, 0.4, sw, col)
        F.quad(b, door[0], door[1], zf, zd1, -0.4, "wood_dark", zr, (1.2, 1.1, 1.0))
        F.quad(b, door[0] + 0.14, door[1] - 0.14, zf + 0.75, zd1 - 0.16, -0.36, "shopGlass", (zf, zf + 4.5), (0.8, 0.85, 0.95))
        F.quad(b, door[1] - 0.12, door[1] - 0.08, zf + 0.95, zf + 1.3, -0.34, "yellow", None, (0.9, 0.8, 0.6))
    zs0, zs1 = zf + 2.36, ztop - 0.04
    F.box(b, l0 + 0.02, l1 - 0.02, zs0, zs1, 0.0, 0.16, sw, zr, mul(col, 1.05))
    F.box(b, l0 - 0.04, l1 + 0.04, zs1, zs1 + 0.1, 0.0, 0.26, "trim", None, (1, 1, 1))
    hs = min(zs1 - zs0 - 0.04, (l1 - l0 - 0.3) * 38 / 248)
    ws, lm, zm = hs * 248 / 38, (l0 + l1) / 2, (zs0 + zs1) / 2
    lm_quad(b, F, lm - ws / 2, lm + ws / 2, zm - hs / 2, zm + hs / 2, 0.19, GA.sign_uv(sign))
    if awn:
        awning(b, F, w0 - 0.1, w1 + 0.1, zs0 + 0.02, 1.0, AWN[k % len(AWN)])
    return ztop


def blade(b, F, l, z, key, h=2.1):
    """Sign standing out from the wall on two brackets, the shop's trade on both sides."""
    r = GA.RECTS[key]
    w = h * r[2] / r[3]
    d0 = 0.14
    zr = (z - 1, z + h + 1)
    n0, n1 = (F.u[0], F.u[1], 0.0), (-F.u[0], -F.u[1], 0.0)
    q = lambda off, a, c: [F.p(l + off, a, z), F.p(l + off, c, z), F.p(l + off, c, z + h), F.p(l + off, a, z + h)]
    b.quad_lm(q(0.05, d0, d0 + w), GA.uv(key))
    b.quad_lm(q(-0.05, d0 + w, d0), GA.uv(key))
    for d in (d0 - 0.005, d0 + w + 0.005):
        sg = 1 if d > d0 + 0.1 else -1
        b.face([F.p(l - 0.05, d, z), F.p(l + 0.05, d, z), F.p(l + 0.05, d, z + h), F.p(l - 0.05, d, z + h)], "metal",
               (F.n[0] * sg, F.n[1] * sg, 0.0), zr, (1, 1, 1))
    for zz in (z + 0.2, z + h - 0.25):
        F.box(b, l - 0.025, l + 0.025, zz, zz + 0.05, 0.0, d0, "metal", zr, (1, 1, 1), ends=True)


def kit_on(b, F, name, l, z, d=0.0, scale=1.0, tint=(1, 1, 1)):
    """Kit module hung on (or stood before) a wall: its x runs along the wall, -y out of it."""
    stamp(b, name, F.p(l, d, z), math.atan2(F.u[1], F.u[0]), scale, tint, skip=(2,))
