# Galataport: Paket Postanesi, İstanbul Modern with its red cube plaza, the GALATAPORT gate, the two rose-stone
# pavilions and a moored cruise ship, in place of the old glass sheds.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/galataport/build_galataport.py
# Writes galataport.blend (LM_VIS, LM_COL, LM_FAR) + patch.json. Site frame, colours and helpers: gp_lib.py; the ship:
# gp_ship.py; atlas slot 13: make_atlas_galataport.py.
import math
import os
import random
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gp_lib import (COL, F0, FL, FQ, FR, FS, Fr, N, P, RECT, SLOT, U, WINDOW, XY, ZG, B, Vector, att, awning, bench, box, colbox,  # noqa: E402
                    crown, decal, display, edge, flag, flat, glaze, gquad, gz, hedge, lamp, letters, lm_lib, parasol, plain, planter_tree,
                    quad, recess, surround, table, wall, wordmark, zg, _ss)
import gp_ship  # noqa: E402
import gp_cull  # noqa: E402

GROUP = "galataport"
UP = Vector((0, 0, 1))


def ribbon(g, F, pts, tin, tout, o0, o1, sw, back=False, shade=1.0, closed=False):
    """Moulding following a polyline pts [(a, z)] on frame F: from tin inside to tout outside the line (left normal)."""
    n = len(pts)
    nn = []
    for i in range(n):
        a, b = pts[i - 1] if (i or closed) else pts[0], pts[(i + 1) % n] if (i < n - 1 or closed) else pts[-1]
        d = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        nn.append(Vector((-d.y, d.x)))
    I = [Vector(p) - m * tin for p, m in zip(pts, nn)]
    E = [Vector(p) + m * tout for p, m in zip(pts, nn)]
    zs = [q.y for q in I + E]
    zr = (min(zs) - 1, max(zs))
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        g.face([F.p(*I[i], o1), F.p(*I[j], o1), F.p(*E[j], o1), F.p(*E[i], o1)], sw, tuple(F.n), zr, shade)
        if back:
            g.face([F.p(*I[i], o0), F.p(*I[j], o0), F.p(*E[j], o0), F.p(*E[i], o0)], sw, tuple(-F.n), zr, shade * 0.9)
        for q, s in ((E, 1), (I, -1)):
            m = (nn[i] + nn[j]) * s
            g.face([F.p(*q[i], o0), F.p(*q[j], o0), F.p(*q[j], o1), F.p(*q[i], o1)], sw, tuple(F.u * m.x + UP * m.y), zr, shade * (1.0 if s > 0 else 0.7))
    if not closed:
        for i, k in ((0, 1), (n - 1, n - 2)):
            d = Vector(pts[i]) - Vector(pts[k])
            g.face([F.p(*I[i], o0), F.p(*E[i], o0), F.p(*E[i], o1), F.p(*I[i], o1)], sw, tuple(F.u * d.x + UP * d.y), zr, shade * 0.85)


# ================================================================ Paket Postanesi (ref 06)
PU0, PU1, PO0, PO1 = 46.0, 80.0, 10.5, 25.5
Z_STR, Z_CORN = 4.6, 9.2        # string course, underside of the cornice (two equal storeys)


def pp_window(g, F, a0, a1, z0, z1, o, nv=1, nh=(0.3,)):
    recess(g, F, a0, a1, z0, z1, o, 0.2, "pp")
    glaze(g, F, a0, a1, z0, z1, o - 0.2, "glassL", nv, nh, "dark", 0.08, 0.09)


def pp_walls(g, F, a0, a1, o, shops, wins):
    """Two-storey stucco strip: ground wall with shop openings, upper wall with windows, soft shade under the mouldings."""
    wall(g, F, a0, a1, 0.1, 3.9, o, "pp", [(s[0], s[1], 0.1, 3.9) for s in shops], 1.0, (0, 9))
    wall(g, F, a0, a1, 3.9, Z_STR, o, "pp", (), lambda p: 1.0 - 0.3 * _ss(3.9, 4.6, p[2]), (0, 9))
    wall(g, F, a0, a1, 5.05, 8.4, o, "pp", [w[:4] for w in wins], 1.0, (0, 9))
    wall(g, F, a0, a1, 8.4, Z_CORN, o, "pp", (), lambda p: 1.0 - 0.32 * _ss(8.5, 9.2, p[2]), (0, 9))


PP_MOULD = ((4.58, 4.74, 0.12, 0.92), (4.74, 5.06, 0.26, 1.0), (8.62, 8.72, 0.07, 1.0), (Z_CORN, 9.4, 0.22, 0.86), (9.4, 9.66, 0.46, 1.0),
            (9.66, 9.78, 0.56, 1.0))      # z0, z1, projection, shade


def pp_mould(g, F, a0, a1, o, ends=False):
    skip = ("back",) if ends else ("back", "left", "right")
    for z0, z1, p, k in PP_MOULD:
        e = ends and p
        dz = 0.025 if ends else 0.0        # keeps the returns off the neighbouring run's top faces
        att(g, F, a0 - e, a1 + e, z0 + dz, z1 + dz, o, o + p, "pp_trim", k, skip)


def pp_shop(g, F, a0, a1, o, word=None, cloth="dark"):
    recess(g, F, a0, a1, 0.1, 3.9, o, 0.45, "pp", sides="lrt")
    n = max(2, round((a1 - a0) / 1.15))
    quad(g, F, a0, a1, 0.1, 0.8, o - 0.45, "dark")
    display(g, F, a0, a1, 0.8, 3.15, o - 0.45, WINDOW.get(word, "boutique"), int(a0))
    glaze(g, F, a0, a1, 0.8, 3.15, o - 0.42, None, n - 1, (), "dark", 0.09, 0.1)
    quad(g, F, a0, a1, 3.15, 3.9, o - 0.4, "dark", 1.1)
    awning(g, F, a0 + 0.05, a1 - 0.05, 3.05, 3.62, o - 0.38, 1.75, cloth, None)
    if word:        # white word on the dark valance
        h = 0.3
        w = h * RECT["p_" + word][2] / RECT["p_" + word][3]
        c = (a0 + a1) / 2
        decal(g, F, c - w / 2, c + w / 2, 2.89 - h / 2, 2.89 + h / 2, o - 0.38 + 1.75 + 0.03, "p_" + word, (1.0, 1.0, 1.0), 0.94)


def pp_run(g, F, a0, a1, nshop, nwin, words, apron=False):
    w = (a1 - a0) / nshop
    shops = [(a0 + i * w + 0.42, a0 + (i + 1) * w - 0.42) for i in range(nshop)]
    v = (a1 - a0) / nwin
    wins = [(a0 + (i + 0.5) * v - 0.6, a0 + (i + 0.5) * v + 0.6, 5.8, 8.2) for i in range(nwin)]
    pp_walls(g, F, a0, a1, 0.0, shops, wins)
    for i, s in enumerate(shops):
        pp_shop(g, F, *s, 0.0, words[i % len(words)] if words else None)
    for x in wins:
        pp_window(g, F, *x, 0.0)
        surround(g, F, *x, 0.0, "pp_trim", 0.18, 0.08, 0.2, 0.14)
        if apron:
            att(g, F, x[0] - 0.02, x[1] + 0.02, 5.2, 5.62, 0.0, 0.05, "pp_trim", 0.96)
    pp_mould(g, F, a0, a1, 0.0)
    att(g, F, a0, a1, 9.78, 10.25, -0.35, 0.02, "pp", 0.96, ("bottom",))
    att(g, F, a0, a1, 10.25, 10.37 if words else 10.395, -0.4, 0.1, "pp_trim", 1.0, ("bottom",))


def gable_top(x):
    x = abs(x)
    if x > 3.0:
        return 0.65
    if x > 2.3:
        return 0.65 + 1.45 * ((3.0 - x) / 0.7) ** 2
    R = 2.875
    return 2.35 + math.sqrt(R * R - x * x) - (R - 1.15)


def pp_gable(g, F, c, word, name=False):
    """Pavilion 7 m wide, 0.35 m proud, with a tall three-light window under a curved gable (volutes, blind arch, urns)."""
    o, a0, a1 = 0.35, c - 3.5, c + 3.5
    big, sl, sr = (c - 1.35, c + 1.35, 5.45, 8.3), (c - 2.75, c - 1.95, 5.75, 8.2), (c + 1.95, c + 2.75, 5.75, 8.2)
    shop = (c - 2.6, c + 2.6)
    pp_walls(g, F, a0, a1, o, [shop], [sl, big, sr])
    for a, s in ((a0, -1), (a1, 1)):
        g.face([F.p(a, 0.1, 0), F.p(a, 0.1, o), F.p(a, 9.2, o), F.p(a, 9.2, 0)], "pp", tuple(F.u * s), (0, 9), 0.9)
    pp_shop(g, F, *shop, o, word)
    pp_window(g, F, *big, o, 2, (0.36, 0.7))
    surround(g, F, *big, o, "pp_trim", 0.2, 0.1, 0.0, 0.16)
    for w in (sl, sr):
        pp_window(g, F, *w, o, 0, (0.3, 0.65))
        surround(g, F, *w, o, "pp_trim", 0.14, 0.07, 0.18, 0.12)
    for x0, x1 in ((a0 + 0.02, a0 + 0.52), (a1 - 0.52, a1 - 0.02)):       # quoins
        for k in range(6):
            att(g, F, x0, x1, 5.14 + k * 0.58, 5.62 + k * 0.58, o, o + 0.07, "pp_trim", 0.98, ("back", "top"))
        att(g, F, x0, x1, 0.1, 4.58, o, o + 0.07, "pp_trim", 0.96)
    pp_mould(g, F, a0, a1, o, True)
    # the gable: silhouette strips, front and back
    zb, of, ob = 9.78, o + 0.06, o - 0.5
    xs = [-3.5, -3.0, -2.78, -2.55, -2.3]
    arc = [-2.3 + 4.6 * i / 10 for i in range(11)]
    seg = [(x0, x1, gable_top(x0 if x0 > -3.0 else -3.2), gable_top(x1 - 1e-6 if x1 > -3.0 else -3.2)) for x0, x1 in zip(xs, xs[1:])]
    seg = [(s[0], s[1], s[2], 2.1 if abs(s[1] + 2.3) < 1e-6 else s[3]) for s in seg]
    seg += [(-s[1], -s[0], s[3], s[2]) for s in seg[::-1]]
    seg += [(x0, x1, gable_top(x0 * 0.9999), gable_top(x1 * 0.9999)) for x0, x1 in zip(arc, arc[1:])]
    sh = lambda p: 1.0 - 0.12 * _ss(9.6, 10.2, 19.8 - p[2])
    for x0, x1, z0, z1 in seg:
        for oo, n, k in ((of, F.n, sh), (ob, -F.n, 0.9)):
            g.face([F.p(c + x0, zb, oo), F.p(c + x1, zb, oo), F.p(c + x1, zb + z1, oo), F.p(c + x0, zb + z0, oo)], "pp", tuple(n), (8, 13.5), k)
    for s in (-1, 1):
        g.face([F.p(c + s * 3.5, zb, of), F.p(c + s * 3.5, zb, ob), F.p(c + s * 3.5, zb + 0.65, ob), F.p(c + s * 3.5, zb + 0.65, of)], "pp", tuple(F.u * s), None, 0.9)
        # pedestal cap, volute, impost
        att(g, F, c + min(s * 2.98, s * 3.6), c + max(s * 2.98, s * 3.6), zb + 0.65, zb + 0.78, ob - 0.09, of + 0.13, "pp_trim", 1.0, ())
        vol = [(c + s * x, zb + gable_top(x if x < 2.999 else 2.999)) for x in (2.999, 2.78, 2.55, 2.301)]
        ribbon(g, F, vol if s < 0 else vol[::-1], 0.2, 0.1, ob - 0.06, of + 0.1, "pp_trim", True)
        att(g, F, c + min(s * 2.0, s * 2.5), c + max(s * 2.0, s * 2.5), zb + 2.1, zb + 2.35, ob - 0.11, of + 0.19, "pp_trim", 1.0, ())
        ribbon(g, F, [(c + s * 2.62 + 0.3 * math.cos(t * math.pi / 3), zb + 0.62 + 0.3 * math.sin(t * math.pi / 3)) for t in range(6)][::-1], 0.1, 0.02, of - 0.02, of + 0.13, "pp_trim", False, 1.0, True)
        p = F.p(c + s * 3.27, 0, (of + ob) / 2)
        z = zb + 0.78
        g.cyl(p[0], p[1], z, z + 0.3, 0.12, 6, "pp_trim", r1=0.16)
        g.sphere((p[0], p[1], z + 0.55), 0.29, 7, 4, "pp_trim")
        g.sphere((p[0], p[1], z + 0.93), 0.11, 6, 3, "pp_trim")
    ribbon(g, F, [(c + x, zb + gable_top(x * 0.9999)) for x in arc[::-1]][::-1], 0.26, 0.13, ob - 0.08, of + 0.16, "pp_trim", True)
    r = 1.15                                         # blind arch with keystone
    ar = [(c - r * math.cos(t * math.pi / 6), zb + 0.62 + r * math.sin(t * math.pi / 6)) for t in range(7)]
    g.face([F.p(c - r, zb + 0.12, of + 0.03), F.p(c + r, zb + 0.12, of + 0.03)] + [F.p(*q, of + 0.03) for q in ar[::-1]], "pp", tuple(F.n), (9, 13.5), 0.8)
    ribbon(g, F, [(c - r, zb + 0.1)] + ar + [(c + r, zb + 0.1)], 0.02, 0.2, of - 0.01, of + 0.13, "pp_trim")
    att(g, F, c - 0.17, c + 0.17, zb + 0.62 + r - 0.14, zb + 0.62 + r + 0.48, of, of + 0.22, "pp_trim", 1.0)
    if name:
        att(g, F, c - 2.45, c + 2.45, 3.62, 4.42, o - 0.02, o + 0.3, "dark", 1.0)
        decal(g, F, c - 2.25, c + 2.25, 3.66, 4.38, o + 0.32, "paket")
    # roof behind the gable, running back into the main roof
    zr0, zr1, d = zb + 0.5, zb + 2.0, 4.6
    for s in (-1, 1):
        g.face([F.p(c + s * 2.2, zr0, ob), F.p(c, zr1, ob), F.p(c, zr1, ob - d), F.p(c + s * 2.2, zr0, ob - d)], "pp_roof", tuple(F.u * s + UP), (9, 13), 0.95)
        g.face([F.p(c + s * 2.2, zb, ob), F.p(c + s * 2.2, zr0, ob), F.p(c + s * 2.2, zr0, ob - d), F.p(c + s * 2.2, zb, ob - d)], "pp", tuple(F.u * s), None, 0.8)


def paket(g):
    L, W = PU1 - PU0, PO1 - PO0
    for front, F, words in ((True, FS(PU1, PO0), ("KAHVE", "KİTAP", "LOKANTA", "DONDURMA")), (False, FQ(PU0, PO1), ("BALIK", "DONDURMA", "KAHVE", "LOKANTA"))):
        pp_run(g, F, 0.0, 4.5, 1, 2, words[:1], front)
        pp_gable(g, F, 8.0, words[1])
        pp_run(g, F, 11.5, 22.5, 3, 5, words[1:], front)
        pp_gable(g, F, 26.0, words[3])
        pp_run(g, F, 29.5, L, 1, 2, words[2:3], front)
        att(g, F, 13.9, 20.1, 10.37, 11.45, -0.3, 0.08, "pp_trim", 1.0, ("bottom",))       # attic with the name
        att(g, F, 13.7, 20.3, 11.45, 11.6, -0.36, 0.16, "pp_trim", 1.0, ())
        decal(g, F, 14.15, 19.85, 10.45, 11.37, 0.1, "paket", (0.1, 0.09, 0.085))
    for F in (FL(PU0, PO0), FR(PU1, PO1)):
        pp_run(g, F, 0.0, 4.0, 1, 2, ())
        pp_gable(g, F, W / 2, None, True)
        pp_run(g, F, 11.0, W, 1, 2, ())
    for u, s in ((PU0, -1), (PU1, 1)):            # corner blocks close the mouldings where the four fronts meet
        for o, t in ((PO0, -1), (PO1, 1)):
            for z0, z1, p, k in PP_MOULD:
                box(g, *sorted((u, u + s * p)), *sorted((o, o + t * p)), z0, z1, "pp_trim", k, ("left" if s > 0 else "right", "back" if t > 0 else "front"))
    # dark mansard with skylights
    e, r, z0, z1 = 0.3, 3.6, 9.9, 12.1
    lo = [(PU0 + e, PO0 + e), (PU1 - e, PO0 + e), (PU1 - e, PO1 - e), (PU0 + e, PO1 - e)]
    hi = [(PU0 + r, PO0 + r), (PU1 - r, PO0 + r), (PU1 - r, PO1 - r), (PU0 + r, PO1 - r)]
    for i in range(4):
        j = (i + 1) % 4
        m = ((lo[i][0] + lo[j][0]) / 2 - (PU0 + PU1) / 2, (lo[i][1] + lo[j][1]) / 2 - (PO0 + PO1) / 2)
        n = (U * m[0] + N * m[1]).normalized() + UP * 1.2
        g.face([P(*lo[i], z0), P(*lo[j], z0), P(*hi[j], z1), P(*hi[i], z1)], "pp_roof", tuple(n), (9, 12.5))
    flat(g, PU0 + r, PU1 - r, PO0 + r, PO1 - r, z1, "pp_roof", 1.05)
    box(g, PU0 + 9, PU1 - 9, 16.2, 19.8, z1, z1 + 0.9, "glassB", 1.0)
    for k in range(9):
        x = PU0 + 9 + k * 2.0
        box(g, x - 0.06, x + 0.06, 16.12, 19.88, z1, z1 + 0.96, "dark", 1.0)
    colbox(PU0 - 0.2, PU1 + 0.2, PO0 - 0.25, PO1 + 0.25, -1.0, 11.0)


# ================================================================ İstanbul Modern (refs 07, 08, 09)
MU0, MU1, MO0, MO1 = 100.0, 156.0, 11.0, 25.5
Z_MID, Z_UP, Z_TOP = 4.75, 8.85, 13.25
CANT = 6.4                      # upper storey beyond the middle one, NE end


def flutes(g, F, a0, a1, z0, z1, o, slots=(), seed=0):
    """Folded silver panels with tall window slots; steel edge plates close the folds at the foot and the head."""
    rr = random.Random(seed)
    x = a0
    for s0, s1 in list(slots) + [(a1, a1)]:
        n = max(1, round((s0 - x) / 1.1))
        p = (s0 - x) / n
        for i in range(n):
            k = 0.94 + 0.1 * rr.random()
            xa, xm, xb = x + i * p, x + (i + 0.72) * p, x + (i + 1) * p
            for q0, q1, oa, ob, kk in ((xa, xm, o, o + 0.21, 1.0), (xm, xb, o + 0.21, o, 0.7)):     # the short fold reads as a shadow line
                d = F.u * (oa - ob) + F.n * (q1 - q0)
                g.face([F.p(q0, z0, oa), F.p(q1, z0, ob), F.p(q1, z1, ob), F.p(q0, z1, oa)], "silver", tuple(d), (z0 - 1.5, z1), k * kk)
        if s1 > s0:
            recess(g, F, s0, s1, z0, z1, o, 0.3, "silver_d")
            glaze(g, F, s0, s1, z0, z1, o - 0.3, "glassL", 0, (0.3, 0.72), "steel_d", 0.07, 0.07)
        x = s1


def rail(g, F, a0, a1, z, o, step=2.8, sw="steel_d"):
    """Gallery railing: posts, a top rail and two wires."""
    n = max(1, round((a1 - a0) / step))
    for i in range(n + 1):
        x = a0 + (a1 - a0) * i / n
        att(g, F, x - 0.025, x + 0.025, z, z + 1.05, o - 0.05, o, sw, 1.0, ("top", "bottom"))
    att(g, F, a0, a1, z + 1.05, z + 1.11, o - 0.07, o + 0.02, sw, 1.0, ())
    for h in (0.38, 0.72):
        quad(g, F, a0, a1, z + h, z + h + 0.03, o - 0.02, sw)
        g.face([F.p(a0, z + h, o - 0.03), F.p(a1, z + h, o - 0.03), F.p(a1, z + h + 0.03, o - 0.03), F.p(a0, z + h + 0.03, o - 0.03)], sw, tuple(-F.n))


def slab(g, F, a0, a1, z0, z1, o0, o1):
    """Walkway plate: grey metal all round, the underside in the soffit colour that stays grey in the warm ground light."""
    att(g, F, a0, a1, z0, z1, o0, o1, "silver_d", 1.0, ("back", "bottom"))
    g.face([F.p(a0, z0, o0), F.p(a1, z0, o0), F.p(a1, z0, o1), F.p(a0, z0, o1)], "soffit", (0, 0, -1), None, 0.9)


def gallery(g, F, a0, a1, z):
    slab(g, F, a0, a1, z - 0.02, z + 0.2, 0.0, 1.15)
    rail(g, F, a0 + 0.04, a1 - 0.04, z + 0.2, 1.12)
    n = max(1, round((a1 - a0) / 4.4))
    for i in range(n + 1):
        x = min(max(a0 + (a1 - a0) * i / n, a0 + 0.1), a1 - 0.1)
        g.beam(F.p(x, z, 1.05), F.p(x, z - 0.55, 0.05), 0.09, 0.09, "steel_d")


def stair(g, F, a0, a1):
    """Zigzag steel stair in a recess over the full height."""
    d, w = 2.9, 1.2
    zs = [ZG, 2.7, Z_MID + 0.16, 6.9, Z_UP + 0.16, 11.1, Z_TOP]
    quad(g, F, a0, a1, 0.2, Z_TOP + 1.2, -d, "silver_d", lambda p: 0.8 + 0.2 * _ss(0.5, 12, p[2]))
    recess(g, F, a0, a1, Z_MID, Z_TOP, 0.0, d, "silver_d", 0.8, "lr")
    att(g, F, a0, a1, 0.2, Z_MID, -d - 0.3, -d, "silver_d", 0.8, ("back", "front", "top", "bottom"))      # open below: only the thickness of the back panel
    for i in range(6):
        z0, z1 = zs[i], zs[i + 1]
        o = -0.2 - (0 if i % 2 == 0 else w + 0.1)
        xa, xb = (a0 + 1.05, a1 - 1.05) if i % 2 == 0 else (a1 - 1.05, a0 + 1.05)
        s = 1 if xb > xa else -1
        for (oo, th, ww) in ((o - w / 2, 0.12, w),):
            g.beam(F.p(xa, z0 - 0.02, oo), F.p(xb, z1 - 0.02, oo), ww, th, "s_white")
        n = 6
        for k in range(n):         # treads as raised ridges
            t = (k + 0.5) / n
            x, z = xa + (xb - xa) * t, z0 + (z1 - z0) * t
            att(g, F, x - 0.17, x + 0.17, z - 0.02, z + 0.16, o - w + 0.05, o - 0.05, "s_white", 0.95, ("back", "bottom"))
        for h, r in ((1.0, 0.06), (0.55, 0.035)):
            g.beam(F.p(xa, z0 + h, o - 0.03), F.p(xb, z1 + h, o - 0.03), r, r, "steel_d")
        g.beam(F.p(xa, z0, o - 0.03), F.p(xa, z0 + 1.0, o - 0.03), 0.06, 0.06, "steel_d")
        g.beam(F.p(xb, z1, o - 0.03), F.p(xb, z1 + 1.0, o - 0.03), 0.06, 0.06, "steel_d")
        e0, e1 = (xb, a1) if s > 0 else (a0, xb)
        slab(g, F, e0, e1, z1 - 0.14, z1, -2.75, -0.15)
        if i < 5:
            att(g, F, e0, e1, z1 + 1.0, z1 + 1.06, -0.22, -0.15, "steel_d", 1.0, ())


def modern_front(g, F, up, mid, seed):
    dz = 0.025 if seed >= 70 else 0.0      # the end walls' copings cross those of the long fronts
    for i, (kind, a0, a1, slots) in enumerate(up):
        z0, z1 = Z_UP + 0.16, Z_TOP
        if kind == "fl":
            flutes(g, F, a0, a1, z0, z1, 0.0, slots, seed + i)
        elif kind == "gl":
            recess(g, F, a0, a1, z0, z1, 0.0, 0.35, "silver_d")
            glaze(g, F, a0, a1, z0, z1, -0.35, "glassB", round((a1 - a0) / 1.15) - 1, (0.3, 0.75), "steel_d", 0.08, 0.1)
        if kind != "st":
            att(g, F, a0, a1, z1, z1 + 0.18 + dz, -0.25, 0.27, "silver_d", 1.0, ("bottom",))
            att(g, F, a0, a1, Z_UP - 0.06, Z_UP + 0.16, 0.0, 0.27, "steel_d", 1.0)
    for i, (kind, a0, a1, slots) in enumerate(mid):
        z0, z1 = Z_MID + 0.16, Z_UP - 0.06
        if kind == "fl":
            flutes(g, F, a0, a1, z0, z1, 0.0, slots, seed + 20 + i)
        elif kind == "gl":
            recess(g, F, a0, a1, z0, z1, 0.0, 0.35, "silver_d")
            glaze(g, F, a0, a1, z0, z1, -0.35, "glassL", round((a1 - a0) / 1.25) - 1, (0.28,), "steel_d", 0.08, 0.1)
        if kind != "st":
            att(g, F, a0, a1, Z_MID - 0.12, Z_MID + 0.16, 0.0, 0.27, "steel_d", 1.0)


def soffit(g, u0, u1, o0, o1, z, nu, no=(), m=1.7):
    """Light metal ceiling seen from below: joints between the panels, brighter towards the open edge."""
    def k(p):
        q = Vector(p) - Vector(P(0, 0))
        u, o = q.dot(U), q.dot(N)
        return 0.78 + 0.22 * (1 - min(1.0, min(u - u0, u1 - u, o - o0, o1 - o) / m))
    I, E = [(u0 + m, o0 + m), (u1 - m, o0 + m), (u1 - m, o1 - m), (u0 + m, o1 - m)], [(u0, o0), (u1, o0), (u1, o1), (u0, o1)]
    g.face([P(*q, z) for q in I], "soffit", (0, 0, -1), None, k)
    for i in range(4):
        j = (i + 1) % 4
        g.face([P(*E[i], z), P(*E[j], z), P(*I[j], z), P(*I[i], z)], "soffit", (0, 0, -1), None, k)
    for i in range(1, nu):
        u = u0 + (u1 - u0) * i / nu
        flat(g, u - 0.03, u + 0.03, o0 + 0.02, o1 - 0.02, z - 0.02, "soffit_j", 1.0, -1)
    for o in no:
        flat(g, u0 + 0.02, u1 - 0.02, o - 0.03, o + 0.03, z - 0.035, "soffit_j", 1.0, -1)


def lobby(g, F, L, c=None):
    """The see-through ground floor (ref 07) painted on the glass plane: dark floor, warm lit hall, pictures on the back
    wall, light lines on the ceiling; c = middle of the red portal."""
    z1 = Z_MID - 0.12
    for za, zb, ca, cb in ((0.3, 1.0, 0x465e5b, 0x64807a), (1.0, 2.3, 0x64807a, 0xb9bd9f), (2.3, 3.75, 0xb9bd9f, 0xe6dab4), (3.75, z1, 0xc9cbb2, 0x8fb0ab)):
        gquad(g, F, 0, L, za, zb, 0.0, ca, cb)
    n = round(L / 2.3)
    w = L / n
    art = ("mred", "s_white", "s_navy", "yellow_l", "dark")
    for i in range(n):
        x = i * w
        quad(g, F, x + 0.3, x + w - 0.3, 4.02, 4.09, 0.03, "lamp")
        quad(g, F, x + 0.6, x + w - 0.6, 3.79, 3.84, 0.03, "lamp")
        if c is not None and x + w > c - 2.6 and x < c + 2.6:
            continue
        if i % 3 != 2:
            h, e = (1.25, 0.95, 1.5)[(i * 2) % 3], (0.55, 0.75, 0.5)[i % 3]
            quad(g, F, x + e - 0.07, x + w - e + 0.07, 1.63, 1.77 + h, 0.025, "s_white", 0.95)
            quad(g, F, x + e, x + w - e, 1.7, 1.7 + h, 0.05, art[(i * 2) % 5], 0.9)
            if i % 2:
                quad(g, F, x + e + 0.2, x + w / 2, 1.9, 1.5 + h, 0.075, art[(i * 2 + 3) % 5], 0.95)
        else:
            quad(g, F, x + 0.2, x + w - 0.2, 0.3, 1.2, 0.03, "timber", 0.8)
    glaze(g, F, 0, L, 0.3, z1, 0.055, None, n - 1, (0.7,), "steel_d", 0.09, 0.12)


def modern(g):
    L, W = MU1 - MU0, MO1 - MO0
    Fs, Fq = FS(MU1, MO0), FQ(MU0, MO1)
    st, sq = (21.7, 27.2), (37.5, 43.0)
    modern_front(g, Fs, [("fl", 0, 21.7, [(4.9, 5.9), (7.1, 8.1), (13.8, 14.8), (16.1, 17.1)]), ("st", *st, None), ("gl", 27.2, 34, None), ("fl", 34, L, [])],
                 [("fl", CANT, 21.7, [(11.7, 12.8), (14.3, 15.4), (18.1, 19.3)]), ("st", *st, None), ("gl", 27.2, 34, None),
                  ("fl", 34, 41, [(36.1, 37.2), (38.7, 39.8)]), ("gl", 41, 55.4, None), ("fl", 55.4, L, [])], 3)
    modern_front(g, Fq, [("fl", 0, 17, [(6.6, 7.6), (8.9, 9.9)]), ("fl", 17, 33, []), ("gl", 33, 37.5, None), ("st", *sq, None), ("fl", 43, L, [(46.6, 47.6), (49, 50)])],
                 [("fl", 0, 17, [(3, 4.1), (10.4, 11.5), (13, 14.1)]), ("gl", 17, 37.5, None), ("st", *sq, None), ("fl", 43, L - CANT, [(45.2, 46.3)])], 40)
    for F, a in ((FL(MU0, MO0), 0.0), (FR(MU1, MO1), 0.0)):
        side = F.u.dot(N) > 0
        up = [("fl", 0, W, [(9.6, 10.6), (11.8, 12.8)] if side else [(3.0, 4.0), (5.2, 6.2)])]
        modern_front(g, F, [(k, a0, a1, s) for k, a0, a1, s in up], [("fl", 0, W, [(9.6, 10.6), (11.8, 12.8)])] if side else [], 70 + side)
    modern_front(g, FR(MU1 - CANT, MO1), [], [("fl", 0, W, [(3.0, 4.0), (5.2, 6.2)])], 90)
    # undersides
    soffit(g, MU0, MU1 - CANT, MO0, MO1, Z_MID - 0.12, 14, (MO0 + 1.6, MO1 - 1.6))
    soffit(g, MU1 - CANT, MU1, MO0, MO1, Z_UP - 0.06, 3, (14.6, 18.25, 21.9))
    for k in range(9):             # light lines in the soffit
        flat(g, 103 + k * 5.2, 103.12 + k * 5.2, MO0 + 0.5, MO0 + 2.6, Z_MID - 0.17, "lamp", 1.0, -1)
        flat(g, 103 + k * 5.2, 103.12 + k * 5.2, MO1 - 2.6, MO1 - 0.5, Z_MID - 0.17, "lamp", 1.0, -1)
    # recessed glass ground floor and its columns; the red portals sit midway between two columns (u 120)
    gu0, gu1, go0, go1 = 102.6, 146.5, 14.15, 22.4
    for F, L1, c in ((FS(gu1, go0), gu1 - gu0, gu1 - 120.0), (FQ(gu0, go1), gu1 - gu0, 120.0 - gu0), (FL(gu0, go0), go1 - go0, None), (FR(gu1, go1), go1 - go0, None)):
        lobby(g, F, L1, c)
        if c is not None:         # red entrance portal with the white name on it
            zb, zt = 2.62, 4.2
            for x0, x1 in ((c - 2.75, c - 2.15), (c + 2.15, c + 2.75)):
                att(g, F, x0, x1, 0.3, zb, 0.05, 0.7, "mred", 1.0, ("back", "bottom", "top"))
            att(g, F, c - 2.75, c + 2.75, zb, zt, 0.05, 0.75, "mred", 1.0, ("back", "front"))
            plain(g, [F.p(c - 2.75, zb, 0.75), F.p(c + 2.75, zb, 0.75), F.p(c + 2.75, zt, 0.75), F.p(c - 2.75, zt, 0.75)], "cube", F.n)
            decal(g, F, c - 1.5, c + 1.5, zb + 0.05, zt - 0.05, 0.78, "cube")
            for t in (-1.44, -0.72, 0.0, 0.72, 1.44):      # glass doors
                quad(g, F, c + t - 0.04, c + t + 0.04, 0.3, zb, 0.09, "steel_d")
            quad(g, F, c - 2.15, c + 2.15, 1.2, 1.28, 0.1, "s_white")
    us = [101.0, 108.6, 116.2, 123.8, 137.4, 145.0]
    for i, u in enumerate(us):
        for o in (MO0 + 0.75, MO1 - 0.75):
            p = P(u, o)
            g.cyl(p[0], p[1], 0.2, Z_MID - 0.12, 0.33, 10, "conc", caps=False, zr=(-1, 6))
            colbox(u - 0.3, u + 0.3, o - 0.3, o + 0.3, -1, 4.6)
    for o in (MO0 + 0.9, MO1 - 0.9):
        p = P(MU1 - 2.6, o)
        g.cyl(p[0], p[1], 0.2, Z_UP - 0.06, 0.36, 10, "conc", caps=False, zr=(-1, 10))
        colbox(MU1 - 2.95, MU1 - 2.25, o - 0.35, o + 0.35, -1, 8.8)
    for F, a in ((Fs, 8.4), (Fs, 14.0), (Fq, 47.0)):                   # raking steel props (ref 07)
        for s in (-1, 1):
            g.beam(F.p(a + s * 0.25, 0.3, -1.0), F.p(a + s * 2.1, Z_MID - 0.12, -1.0), 0.26, 0.26, "conc")
        u, o = (MU1 - a, MO0 + 1.0) if F is Fs else (MU0 + a, MO1 - 1.0)
        colbox(u - 0.7, u + 0.7, o - 0.2, o + 0.2, -1, 2.0)
    colbox(gu0, gu1, go0, go1, -1, Z_MID)
    colbox(MU0, MU1 - CANT, MO0, MO1, Z_MID, Z_UP)
    colbox(MU0, MU1, MO0, MO1, Z_UP, Z_TOP + 0.2)
    # stairs, galleries, letters
    stair(g, Fs, *st)
    stair(g, Fq, *sq)
    colbox(MU1 - st[1], MU1 - st[0] - 0.9, MO0 + 0.1, MO0 + 2.9, -1, Z_MID)
    colbox(MU0 + sq[0] + 0.9, MU0 + sq[1], MO1 - 2.9, MO1 - 0.1, -1, Z_MID)
    gallery(g, Fs, 2.6, L - 0.3, Z_UP)
    gallery(g, Fs, CANT - 1.2, L - 0.3, Z_MID)
    gallery(g, Fq, 0.3, L - 2.6, Z_UP)
    gallery(g, Fq, 0.3, L - CANT + 1.2, Z_MID)
    letters(g, Fs, "İSTANBUL MODERN", 45.0, 11.95, 0.25, 15.4, 0.045)
    letters(g, Fq, "İSTANBUL MODERN", 25.0, 11.95, 0.25, 14.6, 0.045)
    # exhibition banners: the mosaic of ref 09 on the plaza end, a red one on the street front (ref 07)
    Fp = FL(MU0, MO0)
    att(g, Fp, 2.5, 6.0, 4.0, 9.9, 0.32, 0.4, "mred", 1.0, ())
    decal(g, Fp, 2.55, 5.95, 4.1, 9.8, 0.43, "poster")
    att(g, Fs, 8.0, 10.8, 4.1, 8.6, 1.24, 1.32, "mred", 1.0, ())
    decal(g, Fs, 8.05, 10.75, 4.13, 8.57, 1.35, "poster")
    # roof: terrace, shallow pool, lantern and the thin projecting plate
    d = 2.9                                            # the stair wells stay open to the sky
    flat(g, MU0, MU1, MO0 + d, MO1 - d, Z_TOP, "silver_d", 1.02)
    for u0, u1, o0, o1 in ((MU0, MU1 - st[1], MO0, MO0 + d), (MU1 - st[0], MU1, MO0, MO0 + d), (MU0, MU0 + sq[0], MO1 - d, MO1), (MU0 + sq[1], MU1, MO1 - d, MO1)):
        flat(g, u0, u1, o0, o1, Z_TOP, "silver_d", 1.02)
    ru0, ru1 = MU1 - 36.0, MU1 - 17.5                 # the plate over the stair and the blue glass
    box(g, 103.0, 117.0, 13.0, 23.4, Z_TOP, Z_TOP + 0.28, "silver", 1.0)
    flat(g, 103.3, 116.7, 13.3, 23.1, Z_TOP + 0.33, "sea", 1.0)
    for F, a0, a1 in ((FS(ru1 - 2.4, 14.4), 0, ru1 - ru0 - 5.0), (FQ(ru0 + 2.6, 22.2), 0, ru1 - ru0 - 5.0), (FL(ru0 + 2.6, 14.4), 0, 7.8), (FR(ru1 - 2.4, 22.2), 0, 7.8)):
        glaze(g, F, a0, a1, Z_TOP, 15.0, 0, "glassN", round((a1 - a0) / 1.6) - 1, (), "steel_d", 0.1, 0.12)
    e, zt = 1.7, 15.45
    A = [(ru0, MO0 - e), (ru1, MO0 - e), (ru1, MO1 + e), (ru0, MO1 + e)]
    Bt = [(ru0 + 2.0, MO0 + 1.6), (ru1 - 2.0, MO0 + 1.6), (ru1 - 2.0, MO1 - 1.6), (ru0 + 2.0, MO1 - 1.6)]
    g.face([P(*q, zt) for q in A], "silver", (0, 0, 1))
    g.face([P(*q, 14.98) for q in Bt], "soffit", (0, 0, -1), None, 0.82)
    for k in range(1, 9):               # joints of the underside, running over the slopes and the flat middle
        t = k / 9
        row = [(A[0][0] + (A[1][0] - A[0][0]) * t, A[0][1], zt - 0.16), (Bt[0][0] + (Bt[1][0] - Bt[0][0]) * t, Bt[0][1], 14.98)]
        row += [(row[1][0], Bt[2][1], 14.98), (row[0][0], A[2][1], zt - 0.16)]
        for q0, q1 in zip(row, row[1:]):
            g.face([P(q0[0] - 0.03, q0[1], q0[2] - 0.025), P(q0[0] + 0.03, q0[1], q0[2] - 0.025), P(q1[0] + 0.03, q1[1], q1[2] - 0.025), P(q1[0] - 0.03, q1[1], q1[2] - 0.025)],
                   "soffit_j", (0, 0, -1))
    for i in range(4):
        j = (i + 1) % 4
        m = U * ((A[i][0] + A[j][0]) / 2 - (ru0 + ru1) / 2) + N * ((A[i][1] + A[j][1]) / 2 - (MO0 + MO1) / 2)
        g.face([P(*A[i], zt), P(*A[j], zt), P(*A[j], zt - 0.16), P(*A[i], zt - 0.16)], "silver", tuple(m), None, 1.0)
        g.face([P(*A[i], zt - 0.16), P(*A[j], zt - 0.16), P(*Bt[j], 14.98), P(*Bt[i], 14.98)], "soffit", tuple(m * 0.1 - UP * 5), None, lambda p: 0.84 + 0.18 * _ss(15.0, zt - 0.18, p[2]))
    for u in (ru0 + 1.2, ru1 - 1.2):
        for o in (MO0 + 0.6, MO1 - 0.6):
            p = P(u, o)
            g.cyl(p[0], p[1], Z_TOP, 15.3, 0.11, 6, "steel_d", caps=False)
    rail(g, Fs, 0.2, 21.0, Z_TOP + 0.18, 0.0, 4.0)
    rail(g, Fs, 34.5, L - 0.2, Z_TOP + 0.18, 0.0, 4.0)
    # grey planter walls between the columns, street side (ref 07)
    for a0, a1 in ((102.0, 107.6), (138.6, 144.0)):
        box(g, a0, a1, MO0 - 0.35, MO0 + 0.25, 0.3, 1.75, "conc_d", 1.0)
        hedge(g, a0 + 0.12, a1 - 0.12, MO0 - 0.05, 1.75, 0.34, 0.17, int(a0))
        colbox(a0, a1, MO0 - 0.35, MO0 + 0.25, -1, 2.2)


# ================================================================ the plaza: red cube, sculptures, flags
def obox(g, u, o, ang, h, z0, z1, sw, shade=1.0):
    F = [Vector((math.cos(ang + k * math.pi / 2), math.sin(ang + k * math.pi / 2))) for k in range(4)]
    out = []
    c = Vector(P(u, o))
    for f in F:
        n = U * f.x + N * f.y
        t = Vector((-n.y, n.x, 0))          # u x Z = n  ->  u = Z x n
        fr = Fr(c + n * h - t * h, t)
        if sw:
            quad(g, fr, 0, 2 * h, z0, z1, 0, sw, shade)
        out.append(fr)
    ring = [tuple(c + (U * f.x + N * f.y) * h * math.sqrt(2)) for f in [Vector((math.cos(ang + math.pi / 4 + k * math.pi / 2), math.sin(ang + math.pi / 4 + k * math.pi / 2))) for k in range(4)]]
    g.face([(q[0], q[1], z1) for q in ring], sw or "mred", (0, 0, 1), None, shade * 1.05)
    COL.prism([(q[0], q[1]) for q in ring], -1.0, z1)
    return out


def plaza(g):
    # the red cube, one corner to the road so that a lettered face looks at the traffic from either side (ref 09)
    cu, co, hh, zb = 92.6, 8.7, 1.85, ZG + 0.06
    obox(g, cu, co, math.radians(-52), hh - 0.15, ZG - 0.3, zb + 0.05, "dark", 0.7)
    for fr in obox(g, cu, co, math.radians(-52), hh, zb, zb + 3.2, None):
        plain(g, [fr.p(0, zb, 0), fr.p(2 * hh, zb, 0), fr.p(2 * hh, zb + 3.2, 0), fr.p(0, zb + 3.2, 0)], "cube", fr.n)
        decal(g, fr, hh - 1.72, hh + 1.72, zb + 0.75, zb + 2.45, 0.03, "cube")
    p = P(cu, co)
    g.ground_shadow(p[0], p[1], 3.1, 3.1, ZG + 0.012, 0.9)
    # red bundled beams (ref 07)
    su, so = 90.4, 18.6
    c = Vector(P(su, so, 0.62))
    for k, (a, b, w, h) in enumerate(((-0.8, 0.5, 0.42, 6.6), (0.7, -0.5, 0.42, 7.0), (0.2, 0.9, 0.36, 6.2), (-0.4, -0.9, 0.36, 6.7), (1.0, 0.5, 0.3, 5.8), (-1.1, -0.3, 0.3, 5.4))):
        g.beam(tuple(c + U * a + N * b), tuple(c - U * a * 0.55 - N * b * 0.35 + UP * h), w, w, "mred")
    colbox(su - 1.2, su + 1.2, so - 1.1, so + 1.1, -1, 5)
    g.ground_shadow(c.x, c.y, 2.0, 2.0, 0.655, 0.8)
    # white stacked sculpture (ref 09)
    wu, wo = 83.6, 15.6
    box(g, wu - 1.0, wu + 1.0, wo - 1.0, wo + 1.0, 0.3, 0.95, "conc_d")
    for s in (0, 1):                 # two twisted strands of melted lobes that part in the middle and meet again at the top
        rings = []
        for k in range(15):
            t = k / 14
            c = Vector(P(wu, wo, 0.93 + 4.7 * t))
            a, r = s * math.pi + 0.4 + 2.3 * t, 0.2 + 0.42 * math.sin(math.pi * t) ** 0.7
            c += U * (r * math.cos(a)) + N * (r * math.sin(a))
            m = 0.27 + 0.2 * abs(math.sin(math.pi * (3.5 * t + 0.13 + 0.5 * s))) ** 0.8
            e, tilt = a * 1.7 + s, 0.22 * math.sin(9 * t + 2 * s)
            rings.append([tuple(c + U * (m * 1.25 * math.cos(q + e)) + N * (m * 0.85 * math.sin(q + e)) + UP * (tilt * math.cos(q))) for q in [2 * math.pi * i / 7 for i in range(7)]])
        for r0, r1 in zip(rings, rings[1:]):
            c = [sum(p[i] for p in r0 + r1) / 14 for i in range(3)]
            for i in range(7):
                q = [r0[i], r0[(i + 1) % 7], r1[(i + 1) % 7], r1[i]]
                v = [sum(p[j] for p in q) / 4 - c[j] for j in range(3)]
                g.face(q, "s_white", tuple(v), (0, 6), 1.0, True)
        g.face(rings[-1], "s_white", (0, 0, 1), None, 1.0, True)
    colbox(wu - 1.0, wu + 1.0, wo - 1.0, wo + 1.0, -1, 5)
    # flags on the sea side of the square
    for k, kind in enumerate(("gp", "tr", "gp")):
        u, o = 84.6 + k * 2.6, 24.6
        flag(g, P(u, o, 0.55), 9.5 if kind == "tr" else 8.6, tuple(-U * 0.93 - N * 0.36), 3.0, kind)
        colbox(u - 0.12, u + 0.12, o - 0.12, o + 0.12, -1, 4)
    for u, o in ((97.6, 9.0), (97.9, 21.6), (82.6, 21.6)):
        planter_tree(g, u, o, int(u * 7), 4.8)
    totem(g, 82.4, 8.6)


def totem(g, u, o, h=2.7):
    """Directory pylon GALATAPORT İSTANBUL (ref 03), its printed faces across the road axis."""
    z = zg(u, o)
    box(g, u - 0.17, u + 0.17, o - 0.68, o + 0.68, z - 0.2, z + h, "conc_d", 1.0)
    for F in (FL(u - 0.17, o - 0.68), FR(u + 0.17, o + 0.68)):
        x, y, w, t = RECT["pylon"]
        # on the side read towards Karaköy the two arrow rows are mirrored, so both faces point the same way
        cuts = [(0, t, 1)] if F.n.dot(U) < 0 else [(0, 56, 1), (56, 72, -1), (72, 150, 1), (150, 166, -1), (166, t, 1)]
        hz = (h - 0.08) / t
        for y0, y1, d in cuts:
            zb, zt = z + h - 0.03 - y1 * hz, z + h - 0.03 - y0 * hz
            lm_lib.lm_quad(g, [F.p(0.05, zb, 0.02), F.p(1.31, zb, 0.02), F.p(1.31, zt, 0.02), F.p(0.05, zt, 0.02)], SLOT, (x if d > 0 else x + w, y + y0, w * d, y1 - y0))
    colbox(u - 0.17, u + 0.17, o - 0.68, o + 0.68, -1, z + h)


# ================================================================ the GALATAPORT gate (axis of Galata Şarap İskelesi Sk, u 162)
def gate(g):
    c, o0, o1 = 162.0, 12.0, 14.4
    for s in (-1, 1):
        a, b = sorted((c + s * 4.75, c + s * 5.65))
        box(g, a, b, o0, o1, 0.1, 9.75, "navy", lambda p: 0.8 + 0.2 * _ss(1, 7, p[2]))
        box(g, a - 0.12, b + 0.12, o0 - 0.12, o1 + 0.12, 0.1, 1.35, "rose", 1.0)
        for F in (FS(b, o0), FQ(a, o1)):
            quad(g, F, 0.38, 0.52, 1.7, 6.2, 0.03, "lamp")
        colbox(a - 0.12, b + 0.12, o0 - 0.12, o1 + 0.12, -1, 9)
    box(g, c - 4.75, c + 4.75, o0, o1, 6.6, 9.75, "navy", 1.0, ("left", "right"))
    box(g, c - 5.8, c + 5.8, o0 - 0.15, o1 + 0.15, 9.75, 9.9, "s_white", 1.0, ())
    for F in (FS(c + 5.0, o0), FQ(c - 5.0, o1)):
        wordmark(g, F, 5.0, 8.53, 9.4, 0.0, 0.16)
        decal(g, F, 5.0 - 2.1, 5.0 + 2.1, 6.9, 6.9 + 4.2 * 32 / 240, 0.03, "istanbul")
        att(g, F, 0.25, 9.75, 6.45, 6.6, -0.02, 0.1, "s_white", 1.0, ())
    for u in (c - 4.7, c + 4.7):
        planter_tree(g, u, 8.6, int(u), 4.4, 0.85)


# ================================================================ rose-stone pavilions (refs 01-04)
VO0, VO1 = 11.8, 24.7
Z_SP0, Z_SP1, Z_BX0, Z_BX1 = 3.95, 5.95, 7.35, 13.45
GROW = 1.0
WORDS = ["KAHVE", "MODA", "ÇİKOLATA", "TASARIM", "LOKANTA", "KİTAP", "DONDURMA", "MODA"]


def cafe(g, u, o, half=1.42):
    z = gz(u, o)
    parasol(g, u, o, z, half)
    table(g, u, o - 0.2, z, ((1, 0), (-1, 0), (0, 1)))
    colbox(u - 1.05, u + 1.05, o - 1.25, o + 0.2, -1, z + 1.8)


def pav_low(g, u0, u1, seed, cafes=(), logo=False):
    """Ground floor of recessed shops with grey awnings, the rose spandrel band, the set-back dark terrace."""
    L, W = u1 - u0, VO1 - VO0
    for k, (F, ln) in enumerate(((FS(u1, VO0), L), (FQ(u0, VO1), L), (FL(u0, VO0), W), (FR(u1, VO1), W))):
        n = max(2, round((ln - 2.4) / 3.7))
        m = (ln - 2.4) / n
        xs = [1.2 + i * m for i in range(n + 1)]
        for i, x in enumerate(xs):
            if 0 < i < n:
                att(g, F, x - 0.32, x + 0.32, 0.1, Z_SP0, -1.25, 0.0, "rose", 0.98, ("back", "top", "bottom"), (-1, 6))
            if i < n:
                xa, xb = x + (0.32 if i else 0), x + m - (0.32 if i < n - 1 else 0)
                quad(g, F, xa, xb, 0.1, 0.75, -1.18, "dark")
                word = WORDS[(i * 3 + k + seed) % len(WORDS)]
                display(g, F, xa, xb, 0.7, 3.15, -1.24, WINDOW[word], i + seed)
                quad(g, F, xa, xb, 3.1, Z_SP0, -1.18, "brown_d")
                for t in (1 / 3, 2 / 3):
                    xx = xa + (xb - xa) * t
                    quad(g, F, xx - 0.05, xx + 0.05, 0.75, 3.1, -1.18, "dark")
                if k == 1 and i in cafes:       # terrace seating under parasols takes the awning's place
                    cafe(g, u0 + x + m / 2, 26.2)
                elif k < 2 or i == n // 2:
                    grey = (i + seed) % 4
                    awning(g, F, xa + 0.04, xb - 0.04, 2.9, 3.62, -1.16, 2.3, "fabric" if grey else "mred", word if grey and i % 2 == k % 2 else None)
            if 0 < i < n and i % 2 == 0:       # cylindrical wall lamps (ref 03)
                p = F.p(x, 0, 0.3)
                g.cyl(p[0], p[1], 2.35, 2.95, 0.11, 6, "lamp")
                g.cyl(p[0], p[1], 2.95, 3.08, 0.13, 6, "dark")
                att(g, F, x - 0.04, x + 0.04, 3.0, 3.06, 0.0, 0.3, "dark", 1.0)
        quad(g, F, 0, ln, Z_SP0, Z_SP1, 0.0, "rose", lambda p: 0.9 + 0.1 * _ss(4.0, 5.2, p[2]), (0, 7))
        c = ln / 2 if logo and k == 3 else -99.0
        for x in xs[1:-1]:          # stone joints, none behind the logo
            if abs(x - c) > 2.8:
                quad(g, F, x - 0.02, x + 0.02, Z_SP0, Z_SP1, 0.025, "rose_d", 0.95)
        if c > 0:                   # the only logo on the stone: the end towards Tophane
            decal(g, F, c - 2.6, c + 2.6, 4.13, 5.78, 0.045, "logo")
        g.face([F.p(0.3, 5.0, -0.32), F.p(ln - 0.3, 5.0, -0.32), F.p(ln - 0.3, Z_SP1, -0.32), F.p(0.3, Z_SP1, -0.32)], "rose_d", tuple(-F.n), None, 0.8)
        att(g, F, 0.0, ln, Z_SP1, Z_SP1 + (0.1 if k < 2 else 0.125), -0.36, 0.06, "frame", 1.0, ("bottom",))
        # terrace: glass back wall, slim posts, the rail and some green over the edge
        glaze(g, F, 2.2, ln - 2.2, 5.0, Z_BX0, -2.2, "glassS", 2 * round((ln - 4.4) / 3.7) - 1, (), "dark", 0.09, 0.0, 0.85)
        att(g, F, 0.2, ln - 0.2, 6.42, 6.48, -0.2, -0.12, "dark", 1.0, ())
        for i, x in enumerate(xs[1:-1]):
            att(g, F, x - 0.2, x + 0.2, 5.0, Z_BX0, -0.95, -0.55, "rose", 0.8, ("top", "bottom"))
        rr = random.Random(seed * 10 + k)
        for i in range(n):
            if rr.random() < 0.45:
                x = xs[i] + m / 2
                shrubs_on(g, F, x - 1.0, x + 1.0, 6.08, -0.18, seed + i, 0.3)
    for u in (u0, u1 - 1.2):         # corner blocks
        for o in (VO0, VO1 - 1.2):
            box(g, u, u + 1.2, o, o + 1.2, 0.1, Z_SP0, "rose", 1.0, ("bottom", "top"), (-1, 6))
            box(g, u + 0.35, u + 0.85, o + 0.35, o + 0.85, 5.0, Z_BX0, "rose", 0.8, ("bottom", "top"))
    flat(g, u0, u1, VO0, VO1, Z_SP0, "rose_d", 0.62, -1)
    flat(g, u0 + 0.3, u1 - 0.3, VO0 + 0.3, VO1 - 0.3, 5.0, "conc_d", 0.8)
    colbox(u0, u1, VO0, VO1, -1, Z_SP1)


def shrubs_on(g, F, a0, a1, z, o, seed, r):
    """Trailing green on a parapet of a facade frame."""
    rr = random.Random(seed)
    for i in range(3):
        a = a0 + (i + 0.5) * (a1 - a0) / 3
        g.sphere(F.p(a, z + r * 0.4, o), r * rr.uniform(1.0, 1.4), 5, 3, "plant" if i % 2 else "plant_dark", sz=0.8)


def fins(g, F, L, z0, z1, n, plain_end=False, o_in=0.3, o_out=GROW, lit=2):
    """Two storeys of brown panelling with tall windows behind a deep mauve frame; L is the inner facade length."""
    m = L / n
    zm = (z0 + z1) / 2
    ops = []
    for i in range(n):
        for c in (0.31, 0.69):
            for zz in (z0 + 0.32, zm + 0.28):
                x = (i + c) * m
                ops.append((x - 0.5, x + 0.5, zz, zz + 2.05))
    wall(g, F, 0, L, z0, z1, o_in, "brown", () if plain_end else ops, lambda p: 1.0 - 0.28 * _ss(z1 - 0.9, z1, p[2]), (z0 - 1, z1 + 1))
    for k, w in enumerate(ops):
        if not plain_end:
            recess(g, F, *w, o_in, 0.16, "brown_d", 1.0, "lrt")
        quad(g, F, *w, o_in + 0.03 if plain_end else o_in - 0.16, "glassPL" if (k * 5 + 1) % 7 < lit else "glassP")
        quad(g, F, w[0], w[1], w[2] + 0.62, w[2] + 0.7, o_in + 0.06 if plain_end else o_in - 0.1, "frame")
    att(g, F, 0, L, zm - 0.12, zm + 0.12, o_in, o_in + 0.14, "frame", 0.9)
    for i in range(n):
        x = (i + 0.5) * m                  # vertical batten
        for h0, h1 in ((z0, zm - 0.12), (zm + 0.12, z1)):
            att(g, F, x - 0.05, x + 0.05, h0, h1, o_in, o_in + 0.09, "brown_d", 1.15, ("back", "top", "bottom"))
        if i:
            att(g, F, i * m - 0.17, i * m + 0.17, z0, z1, o_in, o_out, "frame", 1.0, ("back", "top", "bottom"), (z0 - 2, z1))


def pav_box(g, u0, u1, seed, blind=None):
    """The cantilevered two-storey box with its roof garden; blind = the end (2 or 3) in the narrow gap to the next box."""
    e, i_ = GROW, 0.3
    zb, zt = Z_BX0 + 0.42, Z_BX1 - 0.48
    box(g, u0 - e, u1 + e, VO0 - e, VO1 + e, Z_BX0, zb, "frame", 0.97, ("top",))
    flat(g, u0 - e + 0.02, u1 + e - 0.02, VO0 - e + 0.02, VO1 + e - 0.02, zb, "frame", 0.8)
    flat(g, u0 - e, u1 + e, VO0 - e, VO1 + e, zt, "frame", 0.6, -1)
    box(g, u0 - e, u1 + e, VO0 - e, VO1 + e, zt, Z_BX1, "frame", 1.0, ("bottom", "top"))
    flat(g, u0 - e, u1 + e, VO0 - e, VO1 + e, Z_BX1, "conc", 0.98)
    for ua, ub in ((u0 - e, u0 - i_), (u1 + i_, u1 + e)):
        for oa, ob in ((VO0 - e, VO0 - i_), (VO1 + i_, VO1 + e)):
            box(g, ua, ub, oa, ob, zb, zt, "frame", 1.0, ("bottom", "top"), (6, 13))
    L, W = u1 - u0 + 2 * i_, VO1 - VO0 + 2 * i_
    nl, nw = round(L / 3.65), 4
    for k, (F, ln, n) in enumerate(((FS(u1 + i_, VO0), L, nl), (FQ(u0 - i_, VO1), L, nl), (FL(u0, VO0 - i_), W, nw), (FR(u1, VO1 + i_), W, nw))):
        fins(g, F, ln, zb, zt, n, k == blind)
        rail(g, F, -0.55, ln + 0.55, Z_BX1, 0.85, 3.65, "dark")
    # set-back roof house, planters, slim trees
    cu = (u0 + u1) / 2
    hw = (u1 - u0) * 0.22
    box(g, cu - hw, cu + hw, 16.4, 20.4, Z_BX1, Z_BX1 + 2.3, "brown", 1.0)
    box(g, cu - hw - 0.4, cu + hw + 0.4, 16.0, 20.8, Z_BX1 + 2.3, Z_BX1 + 2.5, "frame", 1.0, ())
    rr = random.Random(seed)
    for o in (VO0 - 0.05, VO1 + 0.05):
        n = max(2, round((u1 - u0) / 9.0))
        for k in range(n):
            u = u0 + (k + 0.5) * (u1 - u0) / n + rr.uniform(-1.2, 1.2)
            box(g, u - 0.55, u + 0.55, o - 0.4, o + 0.4, Z_BX1, Z_BX1 + 0.7, "conc_d")
            q = P(u, o)
            h = rr.uniform(2.4, 3.4)
            g.cyl(q[0], q[1], Z_BX1 + 0.7, Z_BX1 + h - 0.6, 0.06, 5, "wood_mid", caps=False)
            crown(g, u, o, Z_BX1 + h - 1.1, Z_BX1 + h + 0.4, 0.62, seed * 31 + k, 9, 5, 4, False)
    colbox(u0 - e, u1 + e, VO0 - e, VO1 + e, Z_BX0, Z_BX1)


def bridge(g, u0, u1, o0, o1):
    """Glazed link over the passage on the axis of Kılıç Ali Paşa Mescidi Sk (ref 03)."""
    z0, z1 = 8.5, 12.4
    box(g, u0, u1, o0, o1, z0, z0 + 0.45, "frame", 0.95, ("left", "right", "top"))
    flat(g, u0, u1, o0, o1, z0, "frame", 0.7, -1)
    box(g, u0, u1, o0, o1, z1 - 0.45, z1, "frame", 1.0, ("left", "right"))
    L = u1 - u0
    for F in (FS(u1, o0), FQ(u0, o1)):
        glaze(g, F, 0, L, z0 + 0.45, z1 - 0.45, -0.35, "glassL", 5, (0.3,), "brown", 0.24, 0.0)
        rail(g, F, 0, L, z1, -0.05, 2.0, "dark")
    for u in (u0 + 2.2, u1 - 2.2):
        box(g, u - 0.5, u + 0.5, (o0 + o1) / 2 - 0.4, (o0 + o1) / 2 + 0.4, z1, z1 + 0.7, "conc_d")
        crown(g, u, (o0 + o1) / 2, z1 + 0.7, z1 + 2.4, 0.6, int(u), 10, 5, 4, False)


def pavilions(g):
    pav_low(g, 168.0, 231.0, 1, (4, 5, 6, 11, 12, 13))
    pav_box(g, 169.0, 197.6, 1, 3)
    pav_box(g, 203.4, 230.0, 2, 2)
    flat(g, 170.2, 228.8, VO0 + 2.2, VO1 - 2.2, Z_BX0 - 0.02, "conc_d", 0.95)        # link terrace between the two boxes
    for o in (15.5, 21.0):          # roof terrace between the boxes (the parasol of ref 02)
        parasol(g, 200.5, o, Z_BX0, 1.45, 2.4)
    pav_low(g, 241.0, 266.0, 5, (2, 3, 4), True)
    pav_box(g, 242.0, 265.0, 3)
    bridge(g, 231.0, 241.0, 15.4, 20.8)


# ================================================================ street, promenade and quay furniture
def rows_at(u):
    """Bands of the promenade (refs 02, 04) at u: rose-beige stone, pale concrete, tactile strip with the yellow line, edge."""
    e = edge(u)
    r = min(32.5, e - 4.6)
    return (27.6, (27.6 + r) / 2, r, (r + e - 2.6) / 2, e - 2.6, e - 1.4, e - 0.5)


BANDS = ("rose", "rose", "slab", "slab", "edge", "slab")
PQ0, PQ1, PQN = 41.2, 267.2, 70
DECK = {}


def deck():
    """Heights of the paving lattice: laid on the sampled ground, then lifted until every sample is at least 2 cm below."""
    us = [PQ0 + (PQ1 - PQ0) * i / PQN for i in range(PQN + 1)]
    os_ = [rows_at(u) for u in us]
    z = [[gz(u, o) + 0.03 for o in row] for u, row in zip(us, os_)]
    for _ in range(12):
        for i in range(PQN):
            for j in range(len(BANDS)):
                for p in (0.0, 0.25, 0.5, 0.75, 1.0):
                    for q in (0.0, 0.25, 0.5, 0.75, 1.0):
                        w = ((i, j, (1 - p) * (1 - q)), (i + 1, j, p * (1 - q)), (i, j + 1, (1 - p) * q), (i + 1, j + 1, p * q))
                        o = sum(os_[a][b] * k for a, b, k in w)
                        gap = gz(us[i] + p * (us[i + 1] - us[i]), o) + 0.024 - sum(z[a][b] * k for a, b, k in w)
                        if gap > 0:
                            n = sum(k * k for _, _, k in w)
                            for a, b, k in w:
                                z[a][b] += gap * k / n
    DECK.update(us=us, os=os_, z=z)


def deck_z(u, o):
    us, z = DECK["us"], DECK["z"]
    i = min(PQN - 1, max(0, int((u - PQ0) / (PQ1 - PQ0) * PQN)))
    p = min(1.0, max(0.0, (u - us[i]) / (us[i + 1] - us[i])))
    os_ = [a * (1 - p) + b * p for a, b in zip(DECK["os"][i], DECK["os"][i + 1])]
    h = [a * (1 - p) + b * p for a, b in zip(z[i], z[i + 1])]
    if o < os_[0] or o > os_[-1]:
        return gz(u, o)
    j = max(k for k in range(len(BANDS)) if o >= os_[k] - 1e-6)
    q = (o - os_[j]) / (os_[j + 1] - os_[j])
    return h[j] * (1 - q) + h[j + 1] * q


def paved(g, u0, u1, oa, ob, z, key, shade=1.0, flip=False):
    """Paving tile, its picture upright for someone looking out to sea; oa, ob, z = pairs / quadruple for u0 and u1."""
    x, y, w, h = RECT[key]
    lm_lib.lm_quad(g, [P(u1, oa[1], z[1]), P(u0, oa[0], z[0]), P(u0, ob[0], z[2]), P(u1, ob[1], z[3])], SLOT, (x + w, y, -w, h) if flip else (x, y, w, h), shade)


def promenade(g):
    deck()
    us, os_, z = DECK["us"], DECK["os"], DECK["z"]
    rr = random.Random(3)
    for i in range(PQN):
        for j, key in enumerate(BANDS):
            k = rr.uniform(0.93, 1.0) if key != "edge" else 1.0
            paved(g, us[i], us[i + 1], (os_[i][j], os_[i + 1][j]), (os_[i][j + 1], os_[i + 1][j + 1]), (z[i][j], z[i + 1][j], z[i][j + 1], z[i + 1][j + 1]), key,
                  k, key != "edge" and rr.random() < 0.5)
        a, b = edge(us[i]) - 3.1, edge(us[i + 1]) - 3.1          # the long drain slot in the concrete
        q = [(us[i], a), (us[i + 1], b), (us[i + 1], b + 0.14), (us[i], a + 0.14)]
        g.face([P(u, o, deck_z(u, o) + 0.02) for u, o in q], "silver_d", (0, 0, 1), None, 0.75)
    for i in (9, 24, 33, 47, 56, 65):                            # service covers in hazard frames (ref 04)
        u0, u1 = us[i] + 0.35, us[i + 1] - 0.35
        o0 = os_[i][2] + 0.45
        zz = [deck_z(u, o) + 0.03 for o in (o0, o0 + 1.6) for u in (u0, u1)]
        paved(g, u0, u1, (o0, o0), (o0 + 1.6, o0 + 1.6), zz, "hatch")
    # low kerb on the open edge; the wall that keeps cars out of the water stands where the railing's was
    ks = [PQ0] + [51.9, 56.2, 69.2, 86.5, 99.5, 103.9, 145.0, 186.0, 227.0] + [PQ1]
    for u0, u1 in zip(ks, ks[1:]):
        a, b = P(u0, edge(u0)), P(u1, edge(u1))
        d = (Vector(b) - Vector(a)).normalized()
        L = (Vector(b) - Vector(a)).length
        F = Fr(Vector(a), d)
        att(g, F, 0, L, 0.1, 0.5, -0.14, 0.14, "conc", 1.0, ("bottom", "left", "right"))
        COL.box(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (d.x, d.y), L / 2, 0.16, -1.0, 3.2)
    for u in (PQ0, PQ1):
        box(g, u - 0.02, u + 0.02, edge(u) - 0.14, edge(u) + 0.14, 0.1, 0.5, "conc", 0.95, ("bottom", "top", "front", "back"))


def long_planter(g, u, o, z, tree=True, half=1.75):
    """Pale planter box with a clipped hedge, on the promenade with a slim evergreen in the middle (refs 02, 04)."""
    box(g, u - half, u + half, o - 0.42, o + 0.42, z - 0.2, z + 0.62, "conc")
    hedge(g, u - half + 0.14, u + half - 0.14, o, z + 0.62, 0.42, 0.26, int(u))
    if tree:
        p = P(u, o)
        g.cyl(p[0], p[1], z + 1.0, z + 2.6, 0.075, 5, "wood_mid", caps=False)
        crown(g, u, o, z + 2.2, z + 5.5, 0.62, int(u * 3), 15, 6, 4)
    colbox(u - half, u + half, o - 0.42, o + 0.42, -1, z + 2.4)


def furniture(g):
    for i, u in enumerate((104.5, 114.0, 141.0, 149.5, 175.0, 184.5, 196.0, 206.0, 215.5, 225.5, 246.5, 256.5)):
        planter_tree(g, u, 8.4, i, 4.7 + 0.5 * ((i * 7) % 3) / 2)
    for u in (54.0, 66.0):
        planter_tree(g, u, 8.3, int(u), 4.6)
    for u in (180.0, 210.6, 251.5):
        lamp(g, u, 6.6, ZG)
    for u in (190.2, 220.5):
        long_planter(g, u, 8.4, ZG, False)
    # promenade side: everything that stands stays at o < 27, the strip beyond belongs to the crowd
    o = 26.45
    for u in (171.5, 177.7, 198.5, 204.7, 208.5, 225.0, 245.5, 264.0):
        long_planter(g, u, o, gz(u, o))
    for u in (174.6, 201.6, 228.0):
        bench(g, u - 1.0, u + 1.0, o, gz(u, o))
    for u in (53.2, 63.0, 72.8, 105.0, 111.0, 129.0, 134.0):       # no trees under Paket's awnings and the museum's gallery
        long_planter(g, u, o, gz(u, o), False)
    for u in (108.0, 126.0):
        bench(g, u - 0.95, u + 0.95, o, gz(u, o))
    for u in (48.6, 58.2, 67.8, 77.2):                              # small tables under Paket's awnings
        table(g, u, 26.3, gz(u, 26.3), ((1, 0), (-1, 0)))
        colbox(u - 1.05, u + 1.05, 25.9, 26.65, -1, 2.3)
    for oo, z in ((12.4, 0.42), (23.6, 0.39)):                      # and two parasols before the end towards Karaköy
        parasol(g, 42.4, oo, z, 1.5)
        table(g, 42.4, oo, z, ((1, 0), (-1, 0), (0, 1), (0, -1)))
        colbox(41.4, 43.4, oo - 1.0, oo + 1.0, -1, 2.2)
    for u in (50.0, 77.0, 104.0, 131.0, 153.0, 181.0, 208.0, 235.0, 262.0):       # the posts stand seaward of the strip, by the drain slot
        lamp(g, u, edge(u) - 2.75, deck_z(u, edge(u) - 2.75))
    totem(g, 154.0, 8.0)
    totem(g, 170.2, 8.0)
    totem(g, 232.4, 9.6)
    totem(g, 166.6, 26.2)


def quay(g):
    """Fenders on the quay wall, bollards, mooring lines and the gangway of the ship's berth."""
    for u in (98, 119, 140, 161, 182, 203, 224, 245):
        e = edge(u)
        a, b = P(u - 1.6, e + 1.28, -0.35), P(u + 1.6, e + 1.28, -0.35)
        ring = lambda c: [tuple(Vector(c) + N * (0.75 * math.cos(t * math.pi / 4)) + UP * (0.75 * math.sin(t * math.pi / 4))) for t in range(8)]
        g.prism(ring(a), ring(b), "cream_f", True, False, (-1.6, 0.8), 0.95)
        for x in (u - 1.2, u + 1.2):
            g.beam(P(x, e + 1.1, 0.3), P(x + (0.8 if x > u else -0.8), e + 0.48, 0.55), 0.07, 0.07, "dark")
    lines = [(88.0, 6.0, 8.3), (91.0, 11.0, 8.1), (112.0, 9.5, 8.3), (222.0, 146.0, 7.6), (246.0, 153.2, 7.4), (250.0, 154.0, 7.4)]
    for u in sorted({l[0] for l in lines} | {60.0, 130.0, 148.0, 185.0, 204.0}):
        o = edge(u) - 0.98
        p, z = P(u, o), deck_z(u, o)
        g.cyl(p[0], p[1], z - 0.05, z + 0.4, 0.24, 8, "dark", caps=False)
        g.cyl(p[0], p[1], z + 0.4, z + 0.66, 0.38, 8, "dark", r1=0.34)
        colbox(u - 0.3, u + 0.3, o - 0.3, o + 0.3, -1, 2.0)
    for u, s, z in lines:
        o = edge(u) - 0.98
        a = Vector(P(u, o, deck_z(u, o) + 0.36))
        b, n = gp_ship.skin(s, z, -1, 0.02)
        t = Vector((-n.y, n.x, 0)).normalized()
        q = [tuple(b + t * (0.42 * math.cos(k * math.pi / 4)) + UP * (0.26 * math.sin(k * math.pi / 4)) + n * 0.05) for k in range(8)]
        g.face(q, "dark", tuple(n), None, 0.5)              # hawse hole
        pt = lambda t: a.lerp(b, t) - UP * (1.0 * 4 * t * (1 - t))
        for k in range(3):
            g.beam(tuple(pt(k / 3)), tuple(pt((k + 1) / 3)), 0.07, 0.07, "cream_f")
    # gangway to a side door, on the axis of the gate
    u, s = 159.0, 159.0 - gp_ship.U0
    b, n = gp_ship.skin(s, 3.0, -1, 0.0)
    ob = (b - Vector(P(0, 0, 0))).dot(N)
    oa, za, zb = 37.95, deck_z(u, 37.95) + 0.12, 2.35
    F = FL(u, 0.0)                                           # a = o, o = -u
    gp_ship.side_quad(g, -1, s - 0.95, s + 0.95, zb - 0.1, zb + 2.0, gp_ship.OC - ob + 0.06, "s_white", 0.9)
    gp_ship.side_quad(g, -1, s - 0.75, s + 0.75, zb, zb + 1.9, gp_ship.OC - ob + 0.09, "dark", 0.7)
    for h, nz in ((0.0, 1), (-0.14, -1)):
        g.face([F.p(oa, za + h, -0.7), F.p(ob - 0.1, zb + h, -0.7), F.p(ob - 0.1, zb + h, 0.7), F.p(oa, za + h, 0.7)], "steel_d", (0, 0, nz), None, 0.85 + 0.15 * nz)
    for w in (-0.7, 0.7):
        for e in (-1, 1):
            x = w + 0.03 * e
            g.face([F.p(oa, za - 0.16, x), F.p(ob - 0.1, zb - 0.16, x), F.p(ob - 0.1, zb + 1.0, x), F.p(oa, za + 1.0, x)], "s_white", tuple(F.n * e))
        g.beam(F.p(oa, za + 1.04, w), F.p(ob - 0.1, zb + 1.04, w), 0.09, 0.09, "s_navy")
        g.beam(F.p(oa + 0.4, 0.1, w), F.p(oa + 0.4, za + 0.1, w), 0.14, 0.2, "dark")
    colbox(u - 0.8, u + 0.8, oa, 40.0, -1, 3.0)


# ================================================================ far stand-in, patch, output
def far(g):
    e = 0.12
    for u0, u1, o0, o1, z0, z1, sw in (
            (PU0 + 0.6, PU1 - 0.6, PO0 + 0.6, PO1 - 0.6, 0.0, 9.2, "pp"), (PU0 + 1.2, PU1 - 1.2, PO0 + 1.2, PO1 - 1.2, 9.2, 10.3, "pp_roof"),
            (MU0 + 2.8, MU1 - 9.8, 14.2, 22.4, 0.0, Z_MID, "dark"), (MU0 + 0.5, MU1 - CANT - 0.5, MO0 + 3.0, MO1 - 3.0, Z_MID + 0.2, Z_TOP - 0.1, "silver"),
            (MU0 + 0.5, 128.5, MO0 + 0.5, MO1 - 0.5, Z_MID + 0.2, Z_TOP - 0.1, "silver"),             # either side of the open stair wells
            (143.3, MU1 - 0.5, MO0 + 0.5, MO1 - 0.5, Z_UP + 0.2, Z_TOP - 0.1, "silver"),
            (169.4, 229.6, VO0 + 1.4, VO1 - 1.4, 0.0, Z_SP0, "dark"), (168.1, 230.9, VO0 + 0.1, VO1 - 0.1, Z_SP0 + 0.1, Z_SP1 - 0.1, "rose"),
            (242.4, 264.6, VO0 + 1.4, VO1 - 1.4, 0.0, Z_SP0, "dark"), (241.1, 265.9, VO0 + 0.1, VO1 - 0.1, Z_SP0 + 0.1, Z_SP1 - 0.1, "rose"),
            (169, 197.6, VO0 + 0.1, VO1 - 0.1, Z_BX0 + 0.1, Z_BX1 - 0.1, "rose_d"), (203.4, 230, VO0 + 0.1, VO1 - 0.1, Z_BX0 + 0.1, Z_BX1 - 0.1, "rose_d"),
            (242, 265, VO0 + 0.1, VO1 - 0.1, Z_BX0 + 0.1, Z_BX1 - 0.1, "rose_d")):
        box(g, u0 + e, u1 - e, o0 + e, o1 - e, z0, z1, sw, 0.95)
    gp_ship.far(g)


def poly(u0, u1, o0, o1):
    return [list(XY(u0, o0)), list(XY(u1, o0)), list(XY(u1, o1)), list(XY(u0, o1))]


def main():
    vis, col, fr = lm_lib.new_scene()
    parts = {"paket": paket, "modern": modern, "plaza": plaza, "gate": gate, "pavilions": pavilions, "promenade": promenade, "furniture": furniture, "quay": quay}
    groups = {"lmx_galataport_west": ("paket", "modern", "plaza", "gate"), "lmx_galataport_east": ("pavilions",), "lmx_galataport_dress": ("promenade", "furniture", "quay")}
    for name, keys in groups.items():
        g = B()
        for k in keys:
            t = g.tris()
            parts[k](g)
            print("PART", k, g.tris() - t)
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(g, name))
    g = B(foot=False)
    gp_ship.ship(g)
    print("PART ship", g.tris())
    lm_lib.add_mesh(vis, "lmx_galataport_ship", lm_lib.to_mesh(g, "lmx_galataport_ship"))
    if not os.environ.get("GP_NOCULL"):
        print("CULL hidden faces", gp_cull.cull(list(vis.objects)))
    COL.box(XY(162, gp_ship.OC), (U.x, U.y), 74, 10.4, -3, 9)
    lm_lib.add_mesh(col, "COL_landmarks_galataport", COL.mesh("COL_landmarks_galataport"))
    g = B(foot=False)
    far(g)
    lm_lib.add_mesh(fr, "lmx_galataport_far", lm_lib.to_mesh(g, "lmx_galataport_far"))
    strip = poly(40, 270, 9, 27)
    patch = {
        "replace": ["lm_galataport"],
        "col_clear": [strip],
        "bld_clear": [],
        "far_clear": [strip],
        "dress_clear": [
            {"poly": poly(40, 270, 10.2, 26.6), "kinds": ["K_"]},             # roof trees, everything inside the new footprints
            {"poly": poly(44, 270, 5.6, 10.2), "kinds": ["K_"]},              # big plane trees and loose street props before the fronts
            {"poly": poly(29, 44, 9.5, 17.5), "kinds": ["K_tree"]},           # the two planes that hide Paket's end gable from Karaköy
            {"poly": poly(77, 80, 2.8, 4.4), "kinds": ["K_lamp_street"]},     # the lantern whose post crosses the red cube's lettering
            {"poly": poly(33, 40, 14, 24), "kinds": ["K_bench"]},             # benches at odd angles before the same end
            {"poly": poly(100, 150, 2.6, 5.6), "kinds": ["K_trash"]},         # green bins beside the cube and the gate pylon
            {"poly": poly(41.2, 267.2, 26.6, 41.2),                           # the old promenade: railing, lanterns, planes, stray benches, anglers
             "kinds": ["K_quay_rail", "K_lamp_street", "K_tree", "K_bench", "K_fisherman", "K_bait"]},
        ],
        "spots": {"galataport": list(XY(155, 17.9))},
    }
    lm_lib.save(GROUP, patch)
    print("GALATAPORT_OK vis", lm_lib.stats(vis), "far", lm_lib.stats(fr), "col pieces", lm_lib.stats(col) // 12)


main()
