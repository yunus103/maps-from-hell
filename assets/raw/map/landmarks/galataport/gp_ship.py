# The cruise ship moored at the Galataport quay (ref 11: 6.2 lengths per waterline-to-top-deck height, balcony decks in
# two blocks, raked triangular funnel aft, domes, stepped stern). Ship frame: s from the bow (u = 84) to the stern,
# b across (negative = quay side), z world; water at -1.2.
import math

from mathutils import Vector

import lm_lib
from gp_lib import P, RECT, SLOT, U, B, flag

U0, OC, LEN, HB = 84.0, 54.6, 156.0, 10.8
Z0, DH, ND = 9.4, 2.8, 5
ZTOP = Z0 + DH * ND
WALL, EDGE = 9.0, 10.5          # cabin fronts and balcony edge, half beams


def S(s, b, z):
    return P(U0 + s, OC + b, z)


def _ss(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def stem(t):
    return 12.0 * (1.0 - t) ** 0.85


def sheer(s):
    return Z0 + 1.5 * max(0.0, 1 - s / 34.0) ** 2


def half(s, t):
    """Half beam at length s and height fraction t (0 keel line, 1 deck)."""
    x = min(1.0, max(0.0, (s - stem(t)) / (46.0 - 10.0 * t)))
    b = HB * math.sin(math.pi / 2 * x) ** (1.05 - 0.4 * t)
    if s > 138:
        b *= 1.0 - (0.34 - 0.24 * t) * ((s - 138) / 18.0) ** 2
    return b


LV = [(-1.9, "s_red"), (-0.62, "s_navy"), (2.0, "s_navy"), (4.4, "s_white"), (7.0, "s_white"), (None, None)]
VS = [0.0, 0.012, 0.035, 0.065, 0.10, 0.145, 0.20, 0.27, 0.36, 0.6, 0.87, 0.94, 1.0]


def hull_pt(v, j, side, inset=0.0):
    z = LV[j][0]
    t = 1.0 if z is None else (z + 1.9) / (Z0 + 1.9)
    s0, s1 = stem(t), LEN - 6.0 * (1 - t) ** 1.5 - 4 * inset      # the far stand-in's transom stays inside the near one
    s = s0 + v * (s1 - s0)
    return S(s, side * max(0.0, half(s, t) - inset), sheer(s) if z is None else z)


def hull(g, inset=0.0, vs=VS):
    lv = range(len(LV))
    for side in (-1, 1):
        for a, b in zip(vs, vs[1:]):
            for j in lv[:-1]:
                q = [hull_pt(a, j, side, inset), hull_pt(b, j, side, inset), hull_pt(b, j + 1, side, inset), hull_pt(a, j + 1, side, inset)]
                m = P(0, side)
                n = Vector(m) - Vector(P(0, 0)) - U * (0.6 if a < 0.2 else 0.0)
                if (Vector(q[0]) - Vector(q[3])).length < 1e-6:
                    q = q[:3]
                k = {0: 0.8, 1: 0.86, 2: 1.0, 3: 0.95, 4: 1.0}[j]
                g.face(q, LV[j][1], tuple(n), (-1.9, Z0 + 2), k, True)
    for j in lv[:-1]:      # transom
        q = [hull_pt(1.0, j, -1, inset), hull_pt(1.0, j, 1, inset), hull_pt(1.0, j + 1, 1, inset), hull_pt(1.0, j + 1, -1, inset)]
        g.face(q, LV[j][1], tuple(U), (-1.9, Z0 + 2), 0.9)


def section(j, f, side, vs=VS):
    """Points of the drawn hull skin along the ship, a fraction f of the way from level j to j + 1."""
    return [Vector(hull_pt(v, j, side)).lerp(Vector(hull_pt(v, j + 1, side)), f) for v in vs]


def proud_line(pts, d, side):
    """The same line lifted d off the skin (offset in plan, mitred by averaging the neighbours)."""
    out = []
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        n = Vector((t.y, -t.x, 0.0)).normalized()
        out.append(p + n * (d if n.dot(Vector(P(0, side)) - Vector(P(0, 0))) > 0 else -d))
    return out


def skin(s, z, side, d=0.0):
    """Point on the drawn hull at length s and height z, d off the skin, with the outward normal in plan."""
    j = max(k for k in range(len(LV) - 1) if LV[k][0] <= z)
    z1 = LV[j + 1][0] if LV[j + 1][0] is not None else Z0
    pts = section(j, min(1.0, (z - LV[j][0]) / (z1 - LV[j][0])), side)
    o = Vector(P(U0, OC))
    at = [(p - o).dot(U) for p in pts]
    i = max(k for k in range(len(at) - 1) if at[k] <= s)
    p = pts[i].lerp(pts[i + 1], (s - at[i]) / (at[i + 1] - at[i]))
    t = pts[i + 1] - pts[i]
    n = Vector((t.y, -t.x, 0.0)).normalized()
    if n.dot(Vector(P(0, side)) - Vector(P(0, 0))) < 0:
        n = -n
    return Vector((p.x, p.y, z)) + n * d, n


def band(g, side, j, f0, f1, d, sw, solid=False):
    """Painted line (or, solid, a rubbing strake) that follows the skin from the stem to the transom."""
    lo, hi = proud_line(section(j, f0, side), d, side), proud_line(section(j, f1, side), d, side)
    lo[0], hi[0] = [Vector(p) - U * d for p in (section(j, f0, side)[0], section(j, f1, side)[0])]      # the two sides meet on the stem
    li, hi_in = section(j, f0, side), section(j, f1, side)
    for i in range(len(lo) - 1):
        n = Vector(P(0, side)) - Vector(P(0, 0)) - U * (0.6 if i < 5 else 0.0)
        g.face([lo[i], lo[i + 1], hi[i + 1], hi[i]], sw, tuple(n))
        if solid:
            g.face([hi[i], hi[i + 1], hi_in[i + 1], hi_in[i]], sw, (0, 0, 1))
            g.face([lo[i], lo[i + 1], li[i + 1], li[i]], sw, (0, 0, -1), None, 0.6)


def stern_line(g, j, f0, f1, d, sw):
    """The same line across the transom."""
    g.face([section(j, f, side, [1.0])[0] + U * d for f, side in ((f0, -1), (f0, 1), (f1, 1), (f1, -1))], sw, tuple(U))


def transom(z):
    """Length s of the stern plate at height z."""
    j = max(k for k in range(len(LV) - 1) if LV[k][0] <= z)
    z1 = LV[j + 1][0] if LV[j + 1][0] is not None else Z0
    a, b = [(Vector(hull_pt(1.0, k, 1)) - Vector(P(U0, OC))).dot(U) for k in (j, j + 1)]
    return a + (b - a) * min(1.0, (z - LV[j][0]) / (z1 - LV[j][0]))


def side_quad(g, side, s0, s1, z0, z1, b, sw, shade=1.0, zr=None, inward=False):
    n = Vector(P(0, side)) - Vector(P(0, 0))
    g.face([S(s0, side * b, z0), S(s1, side * b, z0), S(s1, side * b, z1), S(s0, side * b, z1)], sw, tuple(-n if inward else n), zr, shade)


def cross_quad(g, s, b0, b1, z0, z1, sw, face, shade=1.0):
    g.face([S(s, b0, z0), S(s, b1, z0), S(s, b1, z1), S(s, b0, z1)], sw, tuple(U * face), None, shade)


def deck_quad(g, s0, s1, b0, b1, z, sw, shade=1.0, up=1):
    g.face([S(s0, b0, z), S(s1, b0, z), S(s1, b1, z), S(s0, b1, z)], sw, (0, 0, up), None, shade)


def sbox(g, s0, s1, b0, b1, z0, z1, sw, shade=1.0, top=None, skip=()):
    g.fbox(FS_, s0, s1, z0, z1, b0, b1, sw, ("bottom",) + tuple(skip) + (("top",) if top else ()), shade)
    if top:
        deck_quad(g, s0, s1, b0, b1, z1, top)


FS_ = None      # facade frame of the ship (a = s, o = b), set in ship()


def front(i):
    return 25.0 + 2.3 * i


def aft(i):
    return 149.0 - 3.4 * i


def nose(i, b, hb):
    return front(i) + 4.0 * (abs(b) / hb) ** 2.2


def proud(b, d=0.07):
    """Offset (ds, db) that lifts a point of the curved front d out of the wall."""
    k = math.copysign(8.8 / EDGE * (abs(b) / EDGE) ** 1.2, b)
    m = math.hypot(1.0, k)
    return (-d / m, d * k / m)


def balconies(g, side, i, s0, s1, pitch=3.45):
    z = Z0 + DH * i
    n = round((s1 - s0) / pitch)
    p = (s1 - s0) / n
    for k in range(n):         # cabin fronts, a few lit after dark
        side_quad(g, side, s0 + k * p, s0 + (k + 1) * p, z + 0.3, z + DH, WALL, "glassL" if (k * 7 + i * 3) % 5 < 2 else "glassN", 0.9)
    for k in range(n + 1):
        s = s0 + k * p
        w = 0.09
        o = Vector(P(0, side)) - Vector(P(0, 0))
        side_quad(g, side, s - w, s + w, z + 0.3, z + DH, EDGE - 0.12, "s_white", 1.0)
        for e in (-1, 1) if side < 0 else ():         # the water side is only ever seen from far off
            g.face([S(s + e * w, side * WALL, z + 0.3), S(s + e * w, side * (EDGE - 0.12), z + 0.3), S(s + e * w, side * (EDGE - 0.12), z + DH),
                    S(s + e * w, side * WALL, z + DH)], "s_white", tuple(U * e), None, 0.86)
    side_quad(g, side, s0, s1, z + 0.36, z + 1.42, EDGE, "s_rail", 1.0)
    side_quad(g, side, s0, s1, z + 0.36, z + 1.42, EDGE - 0.05, "s_rail", 0.8, inward=True)
    # deck edge: outside, top, underside of the deck above
    side_quad(g, side, s0, s1, z - 0.06, z + 0.36, EDGE + 0.12, "s_white", 1.0)
    for zz, up, sh in ((z + 0.36, 1, 0.9), (z - 0.06, -1, 0.66)):
        a, b = sorted((side * WALL, side * (EDGE + 0.12)))
        deck_quad(g, s0, s1, a, b, zz, "s_white" if up < 0 else "s_deck", sh, up)


def solid(g, side, i, s0, s1, win=None, pitch=2.6):
    z = Z0 + DH * i
    side_quad(g, side, s0, s1, z, z + DH, EDGE, "s_white", 1.0, (z - 2, z + DH))
    if win == "band":
        side_quad(g, side, s0 + 0.5, s1 - 0.5, z + 1.05, z + 2.2, EDGE + 0.05, "glassN")
    elif win == "ports":
        n = max(1, int((s1 - s0 - 1.0) / pitch))
        for k in range(n):
            c = s0 + (k + 0.5) * (s1 - s0) / n
            side_quad(g, side, c - 0.55, c + 0.55, z + 1.0, z + 1.95, EDGE + 0.05, "glassL" if k % 3 == 0 else "glassN")


def lifeboat(g, side, s):
    b, z, L = side * 11.52, 10.55, 4.3
    prof = lambda k: [(-1.15 * k, 1.05), (-0.8 * k, 0.1), (0.8 * k, 0.1), (1.15 * k, 1.05)]
    top = lambda k: [(1.15 * k, 1.05), (0.85 * k, 2.0), (-0.85 * k, 2.0), (-1.15 * k, 1.05)]
    st = [(-L, 0.35), (-L * 0.62, 0.95), (L * 0.62, 0.95), (L, 0.4)]
    for pr, sw in ((prof, "s_white"), (top, "orange")):
        rings = [[S(s + ds, b + x * 0.92, z + (zz if k > 0.5 else 0.35 + zz * 0.68)) for x, zz in pr(k)] for ds, k in st]
        for r0, r1 in zip(rings, rings[1:]):
            c = [sum(p[i] for r in rings for p in r) / 16 for i in range(3)]
            for i in range(3):
                q = [r0[i], r0[i + 1], r1[i + 1], r1[i]]
                m = [sum(p[j] for p in q) / 4 for j in range(3)]
                g.face(q, sw, (m[0] - c[0], m[1] - c[1], m[2] - c[2]), None, 1.0)
        g.face(rings[0], sw, tuple(-U), None, 0.9)
        g.face(rings[-1], sw, tuple(U), None, 0.9)
    for e in (-3.0, 3.0) if side < 0 else ():      # davits
        g.beam(S(s + e, side * EDGE, z + 2.45), S(s + e, side * 11.7, z + 2.45), 0.2, 0.24, "s_white")
        g.beam(S(s + e, side * 11.52, z + 2.4), S(s + e, side * 11.52, z + 1.9), 0.07, 0.07, "dark")


def funnel(g):
    prof = [(100.5, 23.4), (133.0, 23.4), (127.0, 28.2), (122.2, 34.2), (116.2, 34.2), (112.6, 31.4)]
    hw = lambda z: 4.6 - 2.0 * (z - 23.4) / 10.8
    zc = 31.4                                    # navy cap above
    def cut(lo, hi):
        out = []
        for k, (s, z) in enumerate(prof):
            s2, z2 = prof[(k + 1) % len(prof)]
            if lo <= z <= hi:
                out.append((s, z))
            for c in (lo, hi):
                if (z - c) * (z2 - c) < 0:
                    out.append((s + (s2 - s) * (c - z) / (z2 - z), c))
        return out
    for lo, hi, sw in ((23.4, zc, "s_white"), (zc, 34.2, "s_navy")):
        pts = cut(lo, hi)
        cs, cz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        pts = sorted(set(pts), key=lambda p: math.atan2(p[1] - cz, p[0] - cs))
        for side in (-1, 1):
            g.face([S(s, side * hw(z), z) for s, z in pts], sw, tuple(Vector(P(0, side)) - Vector(P(0, 0))), (22, 35))
        for a, b in zip(pts, pts[1:] + pts[:1]):
            if abs(a[1] - b[1]) < 1e-6 and a[1] < 34:
                continue
            n = U * (b[1] - a[1]) + Vector((0, 0, a[0] - b[0]))
            g.face([S(a[0], -hw(a[1]), a[1]), S(b[0], -hw(b[1]), b[1]), S(b[0], hw(b[1]), b[1]), S(a[0], hw(a[1]), a[1])], sw,
                   (n.x, n.y, n.z), (22, 35), 0.92)
    for side in (-1, 1):
        r = side       # viewer's right: -s from the quay, +s from the water
        q = [(118.2 - r * 2.3, 24.7), (118.2 + r * 2.3, 24.7), (118.2 + r * 2.3, 29.3), (118.2 - r * 2.3, 29.3)]
        g.tint, old = (0.011, 0.049, 0.147), g.tint
        lm_lib.lm_quad(g, [S(s, side * (hw(z) + 0.06), z) for s, z in q], SLOT, RECT["emblem"])
        g.tint = old
    for b in (-1.1, 1.1):
        p = S(119.2, b, 34.2)
        g.cyl(p[0], p[1], 34.1, 35.3, 0.5, 8, "dark")


def ship(g):
    global FS_
    from gp_lib import Fr
    FS_ = Fr(P(U0, OC), U)
    hull(g)
    # bulwark inside and foredeck (the hull shell is one-sided)
    vv = VS[:9]
    zf = Z0 + 0.12
    ring = []
    for a in vv:
        s = a * LEN
        ring.append((s, max(0.0, half(s, 1.0) - 0.16)))
    for side in (-1, 1):
        for (s0, b0), (s1, b1) in zip(ring, ring[1:]):
            m = Vector(P(0, -side)) - Vector(P(0, 0))
            g.face([S(s0, side * b0, zf), S(s1, side * b1, zf), S(s1, side * b1, sheer(s1)), S(s0, side * b0, sheer(s0))], "s_white", tuple(m + U * 0.3), None, 0.8)
            o0, o1 = b0 + 0.16 if b0 > 0 else 0.0, b1 + 0.16
            g.face([S(s0, side * b0, sheer(s0)), S(s1, side * b1, sheer(s1)), S(s1, side * o1, sheer(s1)), S(s0, side * o0, sheer(s0))], "s_white", (0, 0, 1))
    for (s0, b0), (s1, b1) in zip(ring, ring[1:]):
        g.face([S(s0, -b0, zf), S(s1, -b1, zf), S(s1, b1, zf), S(s0, b0, zf)] if b0 > 0 else [S(s0, 0, zf), S(s1, -b1, zf), S(s1, b1, zf)], "s_deck", (0, 0, 1))
    aft_v = VS[8:]
    dl, dr = [[Vector(hull_pt(v, 5, side)) for v in aft_v] for side in (-1, 1)]       # the main deck shares its edge with the hull
    for i in range(len(aft_v) - 1):
        g.face([dl[i], dl[i + 1], dr[i + 1], dr[i]], "s_deck", (0, 0, 1))
    sbox(g, 9, 13, -1.6, 1.6, zf, zf + 1.2, "s_white")
    for b in (-2.6, 2.6):
        p = S(16, b, zf)
        g.cyl(p[0], p[1], zf, zf + 0.9, 0.55, 8, "s_navy")
    # hull windows
    for side in (-1, 1):
        for z, sw in ((6.0, "glassN"), (2.7, "glassN")):
            for k in range(26):
                s = 48 + k * 3.45
                if side < 0 and z < 3 and abs(s - 75.0) < 2.0:       # the gangway door
                    continue
                side_quad(g, side, s - 0.42, s + 0.42, z, z + 0.72, HB + 0.05, "glassL" if (k + int(z)) % 4 == 0 else sw)
        band(g, side, 3, 0.01, 0.125, 0.05, "mred")                 # the red ribbon over the navy
        band(g, side, 4, 0.9, 1.0, 0.12, "s_navy", True)            # rubbing strake under the deck edge
        r = side                    # the name again amidships, large
        g.tint, old = (0.011, 0.049, 0.147), g.tint
        lm_lib.lm_quad(g, [S(100 + r * a, side * (HB + 0.05), z) for a, z in ((-6.6, 7.08), (6.6, 7.08), (6.6, 8.98), (-6.6, 8.98))], SLOT, RECT["ship"])
        g.tint = old
        # name on the bow, lying on the flare
        t0, t1 = (6.9 + 1.9) / (Z0 + 1.9), (8.4 + 1.9) / (Z0 + 1.9)
        s0, s1 = 13.5, 25.5
        q = [(s0, t0, 6.9), (s1, t0, 6.9), (s1, t1, 8.4), (s0, t1, 8.4)]
        if side < 0:           # seen from the quay the bow is on the viewer's right
            q = [q[1], q[0], q[3], q[2]]
        g.tint, old = (0.011, 0.049, 0.147), g.tint
        lm_lib.lm_quad(g, [S(s - 0.1, side * (half(s, t) + 0.34), z) for s, t, z in q], SLOT, RECT["ship"])
        g.tint = old
    stern_line(g, 3, 0.01, 0.125, 0.05, "mred")
    stern_line(g, 4, 0.9, 1.0, 0.05, "s_navy")
    old, g.tint = g.tint, (0.011, 0.049, 0.147)                     # name and home port across the transom
    for key, w, zc in (("ship", 10.4, 7.95), ("istanbul", 4.6, 6.2)):
        h = w * RECT[key][3] / RECT[key][2]
        lm_lib.lm_quad(g, [S(transom(z) + 0.06, b, z) for b, z in ((w / 2, zc - h / 2), (-w / 2, zc - h / 2), (-w / 2, zc + h / 2), (w / 2, zc + h / 2))], SLOT, RECT[key])
    g.tint = old
    for b in (-6.0, -4.0, 4.0, 6.0):                                # mooring ports in the navy
        g.face([S(transom(z) + 0.05, x, z) for x, z in ((b + 0.6, 2.75), (b - 0.6, 2.75), (b - 0.6, 3.65), (b + 0.6, 3.65))], "dark", tuple(U), None, 0.6)
    # railing round the open aft deck
    ring = [Vector(hull_pt(v, 5, -1)).lerp(Vector(S(LEN - 1, 0, Z0)), 0.03) for v in (0.955, 1.0)]
    ring += [Vector(hull_pt(v, 5, 1)).lerp(Vector(S(LEN - 1, 0, Z0)), 0.03) for v in (1.0, 0.955)]
    up = Vector((0, 0, 1))
    for a, b in zip(ring, ring[1:]):
        t = (b - a).normalized()
        n = Vector((-t.y, t.x, 0))
        n = n if n.dot(a + b - Vector(S(140, 0, 0)) * 2) > 0 else -n
        for e in (1, -1):
            g.face([a + n * (0.02 * e), b + n * (0.02 * e), b + n * (0.02 * e) + up * 1.05, a + n * (0.02 * e) + up * 1.05], "s_rail", tuple(n * e), None, 0.9 + 0.1 * e)
        g.beam(tuple(a + up * 1.08), tuple(b + up * 1.08), 0.09, 0.09, "s_white")
        m = max(1, round((b - a).length / 2.4))
        for k in range(m + 1):
            q = a.lerp(b, k / m) + n * 0.05
            g.face([q - t * 0.04, q + t * 0.04, q + t * 0.04 + up * 1.05, q - t * 0.04 + up * 1.05], "s_white", tuple(n))
    # superstructure
    for i in range(ND):
        z = Z0 + DH * i
        f, e = front(i), aft(i)
        nb = 8
        bs = [-EDGE + 2 * EDGE * k / nb for k in range(nb + 1)]
        for b0, b1 in zip(bs, bs[1:]):
            s0, s1 = nose(i, b0, EDGE), nose(i, b1, EDGE)
            nn = -U + (Vector(P(0, 1)) - Vector(P(0, 0))) * ((b0 + b1) / 2 / EDGE * 0.7)
            g.face([S(s0, b0, z), S(s1, b1, z), S(s1, b1, z + DH), S(s0, b0, z + DH)], "s_white", tuple(nn), (z - 2, z + DH), 1.0, True)
            zz = (z + 0.95, z + 2.35) if i == 3 else (z + 1.05, z + 2.1)
            q0, q1 = proud(b0), proud(b1)
            g.face([S(s0 + q0[0], b0 + q0[1], zz[0]), S(s1 + q1[0], b1 + q1[1], zz[0]), S(s1 + q1[0], b1 + q1[1], zz[1]), S(s0 + q0[0], b0 + q0[1], zz[1])], "glassN", tuple(nn), None, 1.0, True)
            # the terrace left in front of the deck above
            if i < ND - 1:
                t0, t1 = nose(i + 1, b0, EDGE), nose(i + 1, b1, EDGE)
                g.face([S(s0, b0, z + DH), S(s1, b1, z + DH), S(t1, b1, z + DH), S(t0, b0, z + DH)], "s_deck", (0, 0, 1))
        sb = f + 4.0
        for side in (-1, 1):
            if i == 0:
                solid(g, side, 0, sb, e, "ports", 3.4)
            else:
                b0 = sb + 4.6
                solid(g, side, i, sb, b0, "band")
                balconies(g, side, i, b0, 65)
                solid(g, side, i, 65, 70, "ports")
                balconies(g, side, i, 70, 106 if i < 4 else 98)
                solid(g, side, i, 106 if i < 4 else 98, e - (8 if i < 4 else 0), "ports")
                if i < 4:      # open aft lounges
                    side_quad(g, side, e - 8, e, z, z + 1.0, EDGE, "s_white")
                    side_quad(g, side, e - 8, e, z + 1.0, z + DH, EDGE - 0.9, "glassL", 0.95)
                    side_quad(g, side, e - 8, e, z + DH - 0.32, z + DH, EDGE, "s_white")
                    deck_quad(g, e - 8, e, *sorted((side * (EDGE - 0.9), side * EDGE)), z + 1.0, "s_white", 0.9)
                    deck_quad(g, e - 8, e, *sorted((side * (EDGE - 0.9), side * EDGE)), z + DH - 0.32, "s_white", 0.6, -1)
        cross_quad(g, e, -EDGE, EDGE, z, z + DH, "s_white", 1)
        cross_quad(g, e + 0.05, -EDGE + 1.0, EDGE - 1.0, z + 0.45, z + 2.3, "glassL", 1)
        for k in range(1, 8):       # mullions of the terrace doors
            b = -EDGE + 1.0 + (EDGE - 1.0) / 4 * k
            cross_quad(g, e + 0.08, b - 0.07, b + 0.07, z + 0.45, z + 2.3, "s_white", 1)
        if i:                      # stern terrace of the deck below, with its glass rail
            e0 = aft(i - 1)
            deck_quad(g, e, e0, -EDGE, EDGE, z, "s_deck")
            cross_quad(g, e0 - 0.05, -EDGE, EDGE, z, z + 1.05, "s_rail", 1)
            cross_quad(g, e0 - 0.1, -EDGE, EDGE, z, z + 1.05, "s_rail", -1, 0.8)
            for k in range(8):      # white posts and cap
                b = (EDGE - 0.1) * (k / 3.5 - 1)
                cross_quad(g, e0 - 0.02, b - 0.05, b + 0.05, z, z + 1.05, "s_white", 1)
            sbox(g, e0 - 0.14, e0 + 0.02, -EDGE, EDGE, z + 1.05, z + 1.14, "s_white")
            for side in (-1, 1):
                sbox(g, e, e0 - 0.14, *sorted((side * (EDGE - 0.12), side * (EDGE + 0.02))), z + 1.05, z + 1.14, "s_white", skip=("left", "right"))
                side_quad(g, side, e, e0, z, z + 1.05, EDGE - 0.02, "s_rail")
                side_quad(g, side, e, e0, z, z + 1.05, EDGE - 0.07, "s_rail", 0.8, inward=True)
    for side in (-1, 1):           # bridge wings
        sbox(g, front(3) + 4.2, front(3) + 7.4, *sorted((side * EDGE, side * 12.4)), Z0 + 3 * DH + 0.5, Z0 + 4 * DH - 0.1, "s_white")
        a, b = sorted((side * (EDGE + 0.1), side * 12.3))
        cross_quad(g, front(3) + 4.15, a, b, Z0 + 3 * DH + 1.3, Z0 + 4 * DH - 0.4, "glassN", -1)
        side_quad(g, side, front(3) + 4.4, front(3) + 7.2, Z0 + 3 * DH + 1.3, Z0 + 4 * DH - 0.4, 12.45, "glassN")
        for s in (76, 87.5, 99, 110.5, 122):
            lifeboat(g, side, s)
    # top deck
    f, e = front(ND - 1), aft(ND - 1)
    nb = 8
    bs = [-EDGE + 2 * EDGE * k / nb for k in range(nb + 1)]
    g.face([S(nose(ND - 1, b, EDGE), b, ZTOP) for b in bs] + [S(e, EDGE, ZTOP), S(e, -EDGE, ZTOP)], "s_deck", (0, 0, 1))
    for side in (-1, 1):
        for b, inw, sh in ((EDGE - 0.02, False, 1.0), (EDGE - 0.08, True, 0.8)):
            side_quad(g, side, f + 4.2, e, ZTOP, ZTOP + 1.15, b, "s_rail", sh, inward=inw)
        side_quad(g, side, f + 4.2, e, ZTOP + 1.15, ZTOP + 1.28, EDGE + 0.02, "s_white")
        deck_quad(g, f + 4.2, e, *sorted((side * (EDGE - 0.1), side * (EDGE + 0.02))), ZTOP + 1.28, "s_white")
    sbox(g, 42, 64, -8.0, 8.0, ZTOP, ZTOP + 2.7, "s_white", 1.0, "s_shade")
    for side in (-1, 1):
        side_quad(g, side, 43, 63, ZTOP + 0.9, ZTOP + 2.1, 8.05, "glassL")
    cross_quad(g, 41.95, -7.2, 7.2, ZTOP + 0.9, ZTOP + 2.1, "glassN", -1)
    sbox(g, 72, 92, -5.0, 5.0, ZTOP, ZTOP + 0.5, "s_white", 1.0, "s_white")
    deck_quad(g, 73.2, 90.8, -3.8, 3.8, ZTOP + 0.55, "sea")
    for k in range(5):             # umbrellas by the pool
        p = S(73 + k * 4.2, -7.2 if k % 2 else 7.2, ZTOP)
        g.cyl(p[0], p[1], ZTOP, ZTOP + 2.2, 0.05, 4, "s_white", caps=False)
        ring = [(p[0] + 1.1 * math.cos(q * math.pi / 3), p[1] + 1.1 * math.sin(q * math.pi / 3), ZTOP + 2.0) for q in range(6)]
        for q in range(6):
            a, b = ring[q], ring[(q + 1) % 6]
            g.face([a, b, (p[0], p[1], ZTOP + 2.5)], "orange" if k % 3 == 0 else "s_white", (a[0] + b[0] - 2 * p[0], a[1] + b[1] - 2 * p[1], 2.0))
    funnel(g)
    for s, b, r in ((60, -3.4, 1.7), (60, 3.4, 1.7), (68, 0, 1.3), (131, -5.6, 1.5)):
        z = ZTOP + (2.7 if s <= 64 else 0.0)
        p = S(s, b, z)
        g.cyl(p[0], p[1], z, z + 0.7, 0.55, 6, "s_white", caps=False)
        g.sphere((p[0], p[1], z + 0.6 + r), r, 10, 6, "s_white")
    # radar mast
    zm = ZTOP + 2.7
    g.beam(S(47.5, 0, zm), S(50.5, 0, zm + 7.4), 0.55, 0.9, "s_white")
    g.beam(S(52.5, 0, zm), S(50.7, 0, zm + 5.0), 0.3, 0.5, "s_white")
    sbox(g, 48.4, 50.6, -2.4, 2.4, zm + 4.4, zm + 4.62, "s_white", 1.0, None)
    deck_quad(g, 48.4, 50.6, -2.4, 2.4, zm + 4.4, "s_white", 0.6, -1)
    sbox(g, 49.6, 50.0, -1.7, 1.7, zm + 5.7, zm + 6.0, "s_white")
    g.beam(S(50.5, 0, zm + 7.3), S(50.5, 0, zm + 9.0), 0.08, 0.08, "s_white")
    # dressed overall: signal flags bow - mast - funnel - stern
    cols = ("mred", "s_white", "yellow", "s_navy", "s_white", "mred", "s_navy", "yellow")
    top = (50.5, zm + 8.8)
    k = 0
    for (s0, z0), (s1, z1), sag in (((1.0, sheer(0) + 0.6), top, 1.6), (top, (118.0, 35.6), 5.0), ((121.0, 35.4), (154.0, Z0 + 4.0), 1.2)):
        L = math.hypot(s1 - s0, z1 - z0)
        n = int(L / 1.9)
        at = lambda x: (s0 + (s1 - s0) * x, z0 + (z1 - z0) * x - sag * 4 * x * (1 - x))
        m = max(4, n // 4)
        for j in range(m):
            a, b = at(j / m), at((j + 1) / m)
            g.beam(S(a[0], 0, a[1]), S(b[0], 0, b[1]), 0.04, 0.04, "dark")
        for j in range(n):
            a, b = at((j + 0.2) / n), at((j + 0.8) / n)
            for e in (-1, 1):
                nn = tuple((Vector(P(0, e)) - Vector(P(0, 0))))
                g.face([S(a[0], 0.02 * e, a[1]), S(b[0], 0.02 * e, b[1]), S(b[0], 0.02 * e, b[1] - 1.1), S(a[0], 0.02 * e, a[1] - 1.1)], cols[k % len(cols)], nn)
            k += 1
    flag(g, S(154.6, 0, Z0 + 0.1), 4.2, tuple(U), 3.3)


def far(g):
    """Skyline stand-in, everywhere inside the near ship."""
    hull(g, 0.12, [0.0, 0.035, 0.10, 0.20, 0.36, 1.0])
    for i in range(ND):
        z, f, e = Z0 + DH * i, front(i) + 4.6, aft(i) - 0.4
        for z0, z1, b, sw in ((z, z + 0.9, WALL - 0.3, "s_white"), (z + 0.9, z + 2.4, WALL - 0.3, "glassN" if i else "s_white"), (z + 2.4, z + DH, WALL - 0.3, "s_white")):
            for side in (-1, 1):
                side_quad(g, side, f, e, z0, z1, b, sw)
            cross_quad(g, f, -b, b, z0, z1, sw, -1)
            cross_quad(g, e, -b, b, z0, z1, "s_white", 1)
        deck_quad(g, f, e, -WALL + 0.3, WALL - 0.3, z + DH - 0.1, "s_white")
    for side in (-1, 1):
        n = tuple(Vector(P(0, side)) - Vector(P(0, 0)))
        g.face([S(103, side * 2.4, ZTOP), S(131, side * 2.4, ZTOP), S(121.5, side * 2.4, 34.0), S(116.6, side * 2.4, 34.0)], "s_white", n)
    g.face([S(103, -2.4, ZTOP), S(103, 2.4, ZTOP), S(116.6, 2.4, 34.0), S(116.6, -2.4, 34.0)], "s_white", tuple(-U))
    g.face([S(131, -2.4, ZTOP), S(131, 2.4, ZTOP), S(121.5, 2.4, 34.0), S(121.5, -2.4, 34.0)], "s_white", tuple(U))
