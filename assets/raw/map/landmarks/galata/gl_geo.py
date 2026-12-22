# Geometry helpers for the galata landmark group (build_galata.py): a kit_lib.G wrapper with explicit per-corner
# colours, lathes, closed prisms and the round-arched wall cells of the old tower script
# (assets/raw/map/karakoy/tower/build_galata_tower.py), generalised to flat-arched openings.
import math
import random

from kit_lib import G, pal_uv, newell, dot

TAU = 2 * math.pi


def h01(*k):
    return random.Random(hash(k) & 0xffffffff).random()


def mul(c, s):
    return tuple(x * s for x in c)


def tint(c, t):
    return tuple(a * b for a, b in zip(c, t))


class B:
    """kit_lib.G with explicit colours: col is an rgb triple or a list of rgb per corner. nrm = outward direction."""

    def __init__(s):
        s.g = G()

    def face(s, pts, sw, nrm, zr, col, smooth=False):
        pts = [tuple(p) for p in pts]
        cols = list(col) if isinstance(col[0], (tuple, list)) else [col] * len(pts)
        if nrm is not None and dot(newell(pts), nrm) < 0:
            pts, cols = pts[::-1], cols[::-1]
        s.g._push(pts, [pal_uv(sw, p, zr) for p in pts], [(c[0], c[1], c[2], 1.0) for c in cols], 0, smooth)

    def quad_lm(s, pts, uvs, col=(1.0, 1.0, 1.0), two_sided=False, slot=4):
        """Atlas quad (M_lm) with explicit UVs (bl, br, tr, tl)."""
        pts = [tuple(p) for p in pts]
        cols = [(col[0], col[1], col[2], 1.0)] * 4
        s.g._push(pts, list(uvs), cols, slot, False)
        if two_sided:   # the back copy sits 1.5 cm behind: to_mesh's remove_doubles would drop a coincident one
            n = newell(pts)
            L = max(1e-9, sum(x * x for x in n) ** 0.5)
            back = [tuple(p[k] - n[k] / L * 0.015 for k in range(3)) for p in pts]
            s.g._push(back[::-1], list(uvs)[::-1], [(c[0] * 0.85, c[1] * 0.85, c[2] * 0.85, 1.0) for c in cols], slot, False)

    def tris(s):
        return s.g.tris()


def cyl(phi, z, r):
    """Tower frame: phi from +Y (the entrance) towards +X."""
    return (r * math.sin(phi), r * math.cos(phi), z)


def radial(phi):
    return (math.sin(phi), math.cos(phi), 0.0)


def lathe(b, prof, n, sw_fn, zr, col_fn, phi0=0.0, smooth=True):
    """Surface of revolution, prof [(r, z)] bottom -> top with the solid inside."""
    for j in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[j], prof[j + 1]
        nr, nz = (z1 - z0), -(r1 - r0)
        for i in range(n):
            a0, a1 = phi0 + TAU * i / n, phi0 + TAU * (i + 1) / n
            pts = []
            for p in (cyl(a0, z0, r0), cyl(a1, z0, r0), cyl(a1, z1, r1), cyl(a0, z1, r1)):
                if not pts or max(abs(p[k] - pts[-1][k]) for k in range(3)) > 1e-7:
                    pts.append(p)
            if max(abs(pts[0][k] - pts[-1][k]) for k in range(3)) < 1e-7:
                pts.pop()
            if len(pts) < 3:
                continue
            am = (a0 + a1) / 2
            b.face(pts, sw_fn(j), (nr * math.sin(am), nr * math.cos(am), nz), zr, col_fn(i, j), smooth)


def closed_prism(b, ring0, ring1, sw, zr, col, shade_side=1.0, smooth=False):
    n = len(ring0)
    allp = ring0 + ring1
    c = [sum(p[k] for p in allp) / len(allp) for k in range(3)]
    for i in range(n):
        j = (i + 1) % n
        pts = [ring0[i], ring0[j], ring1[j], ring1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(3)]
        b.face(pts, sw, tuple(fc[k] - c[k] for k in range(3)), zr, mul(col, shade_side), smooth)
    for ring in (ring0, ring1):
        fc = [sum(p[k] for p in ring) / n for k in range(3)]
        b.face(ring, sw, tuple(fc[k] - c[k] for k in range(3)), zr, col)


def open_prism(b, ring0, ring1, sw, zr, col, top=True, bottom=False, shade_side=1.0):
    """Prism without the hidden cap(s): walls (+ top cap)."""
    n = len(ring0)
    allp = ring0 + ring1
    c = [sum(p[k] for p in allp) / len(allp) for k in range(3)]
    for i in range(n):
        j = (i + 1) % n
        pts = [ring0[i], ring0[j], ring1[j], ring1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(3)]
        b.face(pts, sw, tuple(fc[k] - c[k] for k in range(3)), zr, mul(col, shade_side))
    for ring, on in ((ring0, bottom), (ring1, top)):
        if on:
            fc = [sum(p[k] for p in ring) / n for k in range(3)]
            b.face(ring, sw, tuple(fc[k] - c[k] for k in range(3)), zr, col)


def box3(b, c, u, hu, hv, z0, z1, sw, zr, col, shade_side=1.0, skip_bottom=True):
    """Box centred on c (x, y), local axis u, half sizes hu (along u) and hv."""
    v = (-u[1], u[0])
    ring = [(c[0] + u[0] * a + v[0] * bb, c[1] + u[1] * a + v[1] * bb) for a, bb in ((-hu, -hv), (hu, -hv), (hu, hv), (-hu, hv))]
    if skip_bottom:
        open_prism(b, [(x, y, z0) for x, y in ring], [(x, y, z1) for x, y in ring], sw, zr, col, True, False, shade_side)
    else:
        closed_prism(b, [(x, y, z0) for x, y in ring], [(x, y, z1) for x, y in ring], sw, zr, col, shade_side)


def sphere(b, c, r, seg, rings, sw, zr, col, smooth=True):
    prof = [(r * math.sin(math.pi * k / rings), -r * math.cos(math.pi * k / rings)) for k in range(rings + 1)]
    g0 = B()
    lathe(g0, prof, seg, lambda j: sw, zr, lambda i, j: col)
    for f in g0.g.f:
        pts = [tuple(g0.g.v[i][k] + c[k] for k in range(3)) for i in f]
        cc = [sum(p[k] for p in pts) / len(pts) - c[k] for k in range(3)]
        b.face(pts, sw, cc, zr, col, smooth)


# ---------------------------------------------------------------- star-shaped openings mapped onto curved walls
def arch(w, sill, spring, n, extra=(), rise=None):
    """Arched outline (CCW in the wall's (a, z) plane); rise < w / 2 gives a flat (segmental-looking) arch."""
    rise = w / 2 if rise is None else rise
    pts = [(-w / 2, sill)] + [(x, sill) for x in sorted(extra)] + [(w / 2, sill)]
    pts += [(w / 2 * math.cos(math.pi * i / n), spring + rise * math.sin(math.pi * i / n)) for i in range(n + 1)]
    return pts


def circle2(c, r, n):
    return [(c[0] + r * math.cos(TAU * i / n - math.pi / 2), c[1] + r * math.sin(TAU * i / n - math.pi / 2)) for i in range(n)]


def hit(poly, c, t):
    d = (math.cos(t), math.sin(t))
    best = None
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        e = (q[0] - p[0], q[1] - p[1])
        den = d[0] * e[1] - d[1] * e[0]
        if abs(den) < 1e-12:
            continue
        w = (p[0] - c[0], p[1] - c[1])
        s = (w[0] * e[1] - w[1] * e[0]) / den
        u = (w[0] * d[1] - w[1] * d[0]) / den
        if s > 1e-9 and -1e-9 <= u <= 1 + 1e-9 and (best is None or s < best):
            best = s
    return (c[0] + d[0] * best, c[1] + d[1] * best)


def rings(polys, c, folds=()):
    pts = [p for poly in polys for p in poly]
    for poly in polys:
        for i in range(len(poly)):
            p, q = poly[i], poly[(i + 1) % len(poly)]
            for f in folds:
                if (p[0] - f) * (q[0] - f) < 0:
                    t = (f - p[0]) / (q[0] - p[0])
                    pts.append((f, p[1] + (q[1] - p[1]) * t))
    angs = sorted({round(math.atan2(p[1] - c[1], p[0] - c[0]) % TAU, 10) for p in pts})
    return [[hit(poly, c, t) for t in angs] for poly in polys]


def clean(pts, eps=1e-7):
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) > eps:
            out.append(p)
    while len(out) > 1 and abs(out[0][0] - out[-1][0]) + abs(out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def area2(pts):
    return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))) / 2


class Wall:
    """A faceted cylinder wall (nseg facets, radius rfun(z)) on which wall cells are mapped."""

    def __init__(s, nseg, rfun):
        s.n, s.d, s.r = nseg, TAU / nseg, rfun

    def chord(s, phi, z, r):
        q = phi / s.d
        k = math.floor(q + 1e-9)
        f = q - k
        if f < 1e-9:
            return cyl(k * s.d, z, r)
        a, b = cyl(k * s.d, z, r), cyl((k + 1) * s.d, z, r)
        return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


def cell(b, W_, k0, k1, z0, z1, levels, op, zr, wall_col):
    """Wall cell (facets k0..k1, z0..z1) with an opening op recessed op['depth'] and closed at the back.
    op: w, sill, spring, [rise], [h hood], n, depth, hood_sw/hood_col, rev_sw/rev_col, [rev_top_*], back_sw/back_col,
    [win: a second, narrower opening in the recess back], [shape: 'circle' with c, r for an oculus]."""
    ph0, ph1 = k0 * W_.d, k1 * W_.d
    rref = W_.r(0.5 * (z0 + z1))
    W = (ph1 - ph0) * rref
    phc = 0.5 * (ph0 + ph1)
    M = lambda p, d=0.0: W_.chord(phc + p[0] / rref, p[1], W_.r(p[1]) - d)
    rad = lambda p: radial(phc + p[0] / rref)

    def tang(p):
        ph = phc + p[0] / rref
        return (math.cos(ph), -math.sin(ph), 0.0)

    nsub = k1 - k0
    xs = [-W / 2 + W * i / nsub for i in range(nsub + 1)]
    lv = [z for z in levels if z0 + 1e-6 < z < z1 - 1e-6]
    rect = [(x, z0) for x in xs] + [(W / 2, z) for z in lv] + [(x, z1) for x in reversed(xs)] + [(-W / 2, z) for z in reversed(lv)]
    d = op["depth"]
    if op.get("shape") == "circle":
        c = op["c"]
        opening = circle2(c, op["r"], op.get("n", 10))
        polys = [rect, circle2(c, op["r"] + op["h"], op.get("n", 10)), opening] if op.get("h", 0) > 0 else [rect, opening]
        spring = c[1] - 1e9   # every ring face counts as hood
    else:
        w, sill, spring, h, n = op["w"], op["sill"], op["spring"], op.get("h", 0.0), op.get("n", 8)
        rise = op.get("rise")
        assert w / 2 + h < W / 2 - 0.01 and spring + (rise if rise is not None else w / 2) + h < z1 - 0.01 and sill >= z0, \
            ("cell too small", op, W, z0, z1)
        opening = arch(w, sill, spring, n, rise=rise)
        hood = arch(w + 2 * h, sill, spring, n, (-w / 2, w / 2), rise=None if rise is None else rise + h)
        polys = [rect, hood, opening] if h > 0 else [rect, opening]
        c = (0.0, spring)
    H = rings(polys, c, xs[1:-1])
    for pi in range(len(H) - 1):
        O, I = H[pi], H[pi + 1]
        for k in range(len(O)):
            k2 = (k + 1) % len(O)
            q = clean([I[k], I[k2], O[k2], O[k]])
            if len(q) < 3 or area2(q) < 1e-7:
                continue
            ca = (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))
            if pi == 0 or ca[1] < spring - 1e-6:
                sw, col = wall_col(*ca)
            else:   # voussoirs: alternate stones round the arch
                sw = op["hood_sw"]
                col = op["hood_cols"][k % len(op["hood_cols"])] if "hood_cols" in op else mul(op["hood_col"], 1.0 if k % 2 else 0.88)
            b.face([M(p) for p in q], sw, rad(ca), zr, col, True)
    op_pts = clean(H[-1])
    m = len(op_pts)
    for i in range(m):
        P, Q = op_pts[i], op_pts[(i + 1) % m]
        mid = ((P[0] + Q[0]) / 2, (P[1] + Q[1]) / 2)
        n2 = (-(Q[1] - P[1]), Q[0] - P[0])     # left normal of a CCW outline edge: into the opening
        t = tang(mid)
        nrm = (t[0] * n2[0], t[1] * n2[0], n2[1])
        top = mid[1] > c[1] + 1e-6
        sw = op.get("rev_top_sw", op["rev_sw"]) if top else op["rev_sw"]
        col = op.get("rev_top_col", op["rev_col"]) if top else op["rev_col"]
        if top and i % 2:   # brick vaults: alternate courses
            col = mul(col, 0.86)
        b.face([M(P), M(Q), M(Q, d), M(P, d)], sw, nrm, zr, col)
    win = op.get("win")
    if not win:
        b.face([M(p, d) for p in op_pts], op["back_sw"], rad(c), zr, op["back_col"])
        return
    wa = arch(win["w"], win["sill"], win["spring"], win.get("n", 8))
    c2 = (0.0, win["spring"])
    H2 = rings([op_pts, wa], c2, xs[1:-1])
    O, I = H2
    for k in range(len(O)):
        k2 = (k + 1) % len(O)
        q = clean([I[k], I[k2], O[k2], O[k]])
        if len(q) < 3 or area2(q) < 1e-7:
            continue
        ca = (sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q))
        top = ca[1] > win["spring"]
        if top and "conch" in win:   # radiating brick courses in the half-dome over the window
            colr = win["conch"][k % len(win["conch"])]
            b.face([M(p, d) for p in q], win["back_top_sw"], rad(ca), zr, colr)
        else:
            b.face([M(p, d) for p in q], win["back_top_sw"] if top else win["back_sw"], rad(ca), zr,
                   win["back_top_col"] if top else win["back_col"])
    w_pts = clean(I)
    d2 = d + win["depth"]
    for i in range(len(w_pts)):
        P, Q = w_pts[i], w_pts[(i + 1) % len(w_pts)]
        mid = ((P[0] + Q[0]) / 2, (P[1] + Q[1]) / 2)
        n2 = (-(Q[1] - P[1]), Q[0] - P[0])
        t = tang(mid)
        b.face([M(P, d), M(Q, d), M(Q, d2), M(P, d2)], win["back_sw"], (t[0] * n2[0], t[1] * n2[0], n2[1]), zr,
               mul(win["back_col"], 0.8))
    b.face([M(p, d2) for p in w_pts], win["glass_sw"], rad(c2), win.get("glass_zr", zr), win.get("glass_col", (1.0, 1.0, 1.0)))


# ---------------------------------------------------------------- 2D helpers
def norm2(v):
    L = math.hypot(v[0], v[1])
    return (v[0] / L, v[1] / L)


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def point_in_poly(p, poly):
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xi > x:
                inside = not inside
    return inside


def dist_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t)


def dist_poly(p, pts):
    return min(dist_seg(p, a, b) for a, b in zip(pts, pts[1:]))
