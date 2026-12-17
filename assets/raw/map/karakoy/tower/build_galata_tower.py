# Galata Tower, modelled from scratch (no Tripo/AI) -> assets/raw/map/karakoy/tower/galata_tower.blend (untracked).
# Run: blender --background --factory-startup --python-exit-code 1 --python assets/raw/map/karakoy/tower/build_galata_tower.py
#      [-- render]   (also writes review PNGs to assets/raw/map/review/karakoy/; the render scene is never saved)
#
# Output collections (Blender metres, Z up, origin = base centre on the ground (z = 0), +Y = entrance side):
#   GALATA_NEAR  galata_near  52 m to the finial tip, 13.2 m body, ~24.6k tris; the detailed piece for the streets.
#   GALATA_FAR   galata_far   < 1000 tris, same silhouette and colours, for the always-loaded far layer.
#   COL_galata   COL_galata   closed convex prisms: a 16-gon for the body (z -2..28.6) + the entrance step. Its custom
#                property "prisms" holds the same as JSON [[poly2d, z0, z1], ...] in tower space, ready to rotate,
#                translate and append to dress_city's lmc (COL_landmarks).
# Look = the street kit's (kit/kit_lib.py): one material M_kit (kit_palette.png gradient cells, UVs into the named
# swatch cells via pal_uv) x a per-corner colour attribute "Col". No new textures. Stone courses, the running-bond
# patchwork, brick string courses, voussoirs and the lead roof's blue tint are all vertex colour; the palette
# gradient (zr ranges below) gives the sun-bleached top / darker foot. Glass uses glassLit (arcade, top drum: they
# glow with the kit's night emission) and glass (body slits). The pipeline should swap the material for its own
# kit_lib.MAT["M_kit"] after appending, like landmarks_besiktas.load_tripo does.
# Geometry rules: every part is a closed shell (windows are real recesses closed by glass at the back, railing bars
# and corbels are closed boxes), the walls are the 48-gon facets (openings are mapped onto the facets, so nothing
# floats off the chords), T-junctions are welded at the end, smooth shading with sharp edges above 30 degrees.
import json
import math
import os
import random
import sys
from collections import defaultdict

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.normpath(os.path.join(HERE, "..", "..", "kit"))
sys.path.insert(0, KIT)
sys.dont_write_bytecode = True   # no __pycache__ in kit/
import kit_lib  # noqa: E402
from kit_lib import G, pal_uv, newell, dot  # noqa: E402

OUT = os.path.join(HERE, "galata_tower.blend")
REVIEW = os.path.normpath(os.path.join(HERE, "..", "..", "review", "karakoy"))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

NSEG = 48
DPH = 2 * math.pi / NSEG
TAU = 2 * math.pi

# heights (m)
Z_FOOT = -1.5        # the shaft runs on below ground for sloped plots
# proportions measured off refs/01 (drum r ~0.8 x body, cone base ~0.47 x body, gallery ~0.73 of the height)
Z_BODY = 28.6        # top of the masonry shaft
Z_SOFFIT = 30.0      # underside of the corbelled band
Z_ARC0, Z_ARC1 = 31.6, 37.0   # arcade storey
Z_DECK = 37.6        # gallery floor
Z_DRUM1 = 41.0       # top of the upper drum
Z_CONE, Z_TIP = 41.95, 49.0   # lead cone base and tip; the finial runs on to 52
R_ARC, R_DRUM, R_DECK, R_CONE = 6.55, 5.3, 7.02, 3.12
COURSE = 0.75       # stone course height on the shaft

# Col tints (linear multipliers on the palette)
WARM, COOL, PINK = (1.04, 1.0, 0.93), (0.95, 0.98, 1.04), (1.03, 0.96, 0.95)
LEAD = (0.5, 0.57, 0.72)     # 'steel' x this = the dark blue-grey lead roof
GOLD = (1.0, 0.86, 0.55)


def r_body(z):
    if z < 1.2:
        return 6.85 + (z - Z_FOOT) * (r_body(1.2) - 6.85) / (1.2 - Z_FOOT)
    return 6.6 - 0.35 * z / Z_BODY


def cyl(phi, z, r):
    return (r * math.sin(phi), r * math.cos(phi), z)


def radial(phi):
    return (math.sin(phi), math.cos(phi), 0.0)


def chord(phi, z, r):
    """Point on the 48-gon facet at angle phi (straight between segment vertices), so cells match lathes exactly."""
    q = phi / DPH
    k = math.floor(q + 1e-9)
    f = q - k
    if f < 1e-9:
        return cyl(k * DPH, z, r)
    a, b = cyl(k * DPH, z, r), cyl((k + 1) * DPH, z, r)
    return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


def h01(*k):
    return random.Random(hash(k) & 0xffffffff).random()


def mul(c, s):
    return tuple(x * s for x in c)


# ---------------------------------------------------------------- builder: kit_lib.G + per-corner colours
class B:
    def __init__(s):
        s.g = G()

    def face(s, pts, sw, nrm, zr, col, smooth=True):
        """col: rgb triple, or a list of rgb per corner. nrm: outward direction (winding follows it)."""
        pts = [tuple(p) for p in pts]
        cols = list(col) if isinstance(col[0], (tuple, list)) else [col] * len(pts)
        if nrm is not None and dot(newell(pts), nrm) < 0:
            pts, cols = pts[::-1], cols[::-1]
        s.g._push(pts, [pal_uv(sw, p, zr) for p in pts], [(c[0], c[1], c[2], 1.0) for c in cols], 0, smooth)

    def tris(s):
        return s.g.tris()


def lathe(b, prof, n, sw_fn, zr, col_fn, phi0=0.0):
    """Surface of revolution. prof: [(r, z)] traced bottom -> top with the solid on the inside; sw_fn(j) / col_fn(i, j)
    pick the swatch and colour of segment j (profile) x column i."""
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
            b.face(pts, sw_fn(j), (nr * math.sin(am), nr * math.cos(am), nz), zr, col_fn(i, j))


def closed_prism(b, ring0, ring1, sw, zr, col, shade_side=1.0):
    """Closed prism between two matching rings of 3D points (caps included)."""
    n = len(ring0)
    allp = ring0 + ring1
    c = [sum(p[k] for p in allp) / len(allp) for k in range(3)]
    for i in range(n):
        j = (i + 1) % n
        pts = [ring0[i], ring0[j], ring1[j], ring1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(3)]
        b.face(pts, sw, tuple(fc[k] - c[k] for k in range(3)), zr, mul(col, shade_side))
    for ring in (ring0, ring1):
        fc = [sum(p[k] for p in ring) / n for k in range(3)]
        b.face(ring, sw, tuple(fc[k] - c[k] for k in range(3)), zr, col)


def box3(b, c, u, hu, hv, z0, z1, sw, zr, col):
    """Closed box centred on c (x, y), local axis u (horizontal unit), half sizes hu (along u) and hv."""
    v = (-u[1], u[0])
    ring = [(c[0] + u[0] * a + v[0] * bb, c[1] + u[1] * a + v[1] * bb) for a, bb in ((-hu, -hv), (hu, -hv), (hu, hv), (-hu, hv))]
    closed_prism(b, [(x, y, z0) for x, y in ring], [(x, y, z1) for x, y in ring], sw, zr, col)


def sphere(b, c, r, seg, rings, sw, zr, col):
    prof = [(r * math.sin(math.pi * k / rings), -r * math.cos(math.pi * k / rings)) for k in range(rings + 1)]
    g0 = B()
    lathe(g0, prof, seg, lambda j: sw, zr, lambda i, j: col)
    for f in g0.g.f:
        pts = [tuple(g0.g.v[i][k] + c[k] for k in range(3)) for i in f]
        cc = [sum(p[k] for p in pts) / len(pts) - c[k] for k in range(3)]
        b.face(pts, sw, cc, zr, col)


# ---------------------------------------------------------------- 2D star-shaped polygon rings (wall openings)
def arch(w, sill, spring, n, extra=()):
    """Round-arched outline (CCW in the wall's (a, z) plane): sill, jambs up to the spring line, semicircle."""
    pts = [(-w / 2, sill)] + [(x, sill) for x in sorted(extra)] + [(w / 2, sill)]
    pts += [(w / 2 * math.cos(math.pi * i / n), spring + w / 2 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    return pts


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
    """All polygons (outer -> inner, star-shaped round c) sampled on one shared ray set: every vertex is on a ray, and
    every polygon also gets a vertex where it crosses a facet fold (a = f), so no mapped edge cuts across a fold."""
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


def cell(b, ph0, ph1, z0, z1, levels, rfun, op, zr, wall_col):
    """A wall cell (segments ph0..ph1, z0..z1, lying on the facets of radius rfun(z)) with a round-arched opening
    recessed op['depth'] and closed at the back. wall_col(a, z) -> (swatch, rgb) for the wall face."""
    rref = rfun(0.5 * (z0 + z1))
    W = (ph1 - ph0) * rref
    phc = 0.5 * (ph0 + ph1)
    M = lambda p, d=0.0: chord(phc + p[0] / rref, p[1], rfun(p[1]) - d)
    rad = lambda p: radial(phc + p[0] / rref)

    def tang(p):
        ph = phc + p[0] / rref
        return (math.cos(ph), -math.sin(ph), 0.0)

    nsub = round((ph1 - ph0) / DPH)
    xs = [-W / 2 + W * i / nsub for i in range(nsub + 1)]
    lv = [z for z in levels if z0 + 1e-6 < z < z1 - 1e-6]
    rect = [(x, z0) for x in xs] + [(W / 2, z) for z in lv] + [(x, z1) for x in reversed(xs)] + [(-W / 2, z) for z in reversed(lv)]
    w, sill, spring, h, n, d = op["w"], op["sill"], op["spring"], op.get("h", 0.0), op.get("n", 8), op["depth"]
    assert w / 2 + h < W / 2 - 0.01 and spring + w / 2 + h < z1 - 0.01 and sill >= z0, ("cell too small", op, W, z0, z1)
    opening = arch(w, sill, spring, n)
    polys = [rect, arch(w + 2 * h, sill, spring, n, (-w / 2, w / 2)), opening] if h > 0 else [rect, opening]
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
                col = mul(op["hood_col"], 1.0 if k % 2 else 0.9)
            b.face([M(p) for p in q], sw, rad(ca), zr, col)
    op_pts = clean(H[-1])
    m = len(op_pts)
    for i in range(m):
        P, Q = op_pts[i], op_pts[(i + 1) % m]
        mid = ((P[0] + Q[0]) / 2, (P[1] + Q[1]) / 2)
        n2 = (c[0] - mid[0], c[1] - mid[1] + 0.3)
        t = tang(mid)
        nrm = (t[0] * n2[0], t[1] * n2[0], n2[1])
        top = mid[1] > spring + 1e-6
        sw = op.get("rev_top_sw", op["rev_sw"]) if top else op["rev_sw"]
        col = op.get("rev_top_col", op["rev_col"]) if top else op["rev_col"]
        b.face([M(P), M(Q), M(Q, d), M(P, d)], sw, nrm, zr, col)
    win = op.get("win")
    if not win:
        b.face([M(p, d) for p in op_pts], op["back_sw"], rad(c), zr, op["back_col"])
        return
    # a second, narrower window set in the back wall of the recess (the arcade)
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
        b.face([M(p, d) for p in q], win["back_top_sw"] if top else win["back_sw"], rad(ca), zr,
               win["back_top_col"] if top else win["back_col"])
    w_pts = clean(I)
    d2 = d + win["depth"]
    for i in range(len(w_pts)):
        P, Q = w_pts[i], w_pts[(i + 1) % len(w_pts)]
        mid = ((P[0] + Q[0]) / 2, (P[1] + Q[1]) / 2)
        n2 = (c2[0] - mid[0], c2[1] - mid[1] + 0.3)
        t = tang(mid)
        b.face([M(P, d), M(Q, d), M(Q, d2), M(P, d2)], win["back_sw"], (t[0] * n2[0], t[1] * n2[0], n2[1]), zr,
               mul(win["back_col"], 0.8))
    b.face([M(p, d2) for p in w_pts], win["glass_sw"], rad(c2), zr, (1.0, 1.0, 1.0))


# ---------------------------------------------------------------- NEAR
def body_levels():
    lv = [Z_FOOT, -0.6, 0.0, 0.6, 1.2]
    brick = []
    z = 1.2
    for target in (7.4, 15.4, 27.9):
        n = max(1, round((target - z) / COURSE))
        step = (target - z) / n
        for _ in range(n):
            z += step
            lv.append(round(z, 4))
        brick.append((z, z + 0.24))
        z = round(z + 0.24, 4)
        lv.append(z)
    n = max(1, round((Z_BODY - z) / COURSE))
    for i in range(n):
        lv.append(round(z + (Z_BODY - z) * (i + 1) / n, 4))
    return lv, brick


def stone_col(k, j, z):
    """Running-bond patchwork: stones two segments wide, offset by one every other course; grey/warm/pink mix."""
    sid = (k + (j % 2)) // 2
    v = 0.86 + 0.2 * h01(sid, j, 1)
    t = h01(sid, j, 2)
    tint = COOL if t < 0.4 else (PINK if t < 0.55 else WARM)
    if z < 1.2:
        v *= 0.82
    return mul(tint, v)


def build_near():
    b = B()
    ZR_BODY = (Z_FOOT, 32.0)
    ZR_UP = (26.0, 43.0)
    levels, brick = body_levels()
    nb = len(levels) - 1

    def snap(z0, z1):
        j0 = max(j for j in range(nb + 1) if levels[j] <= z0 + 1e-6)
        j1 = min(j for j in range(nb + 1) if levels[j] >= z1 - 1e-6)
        return j0, j1

    def body_wall(a_ignored=None, z=None):
        return "stone", mul(WARM, 0.95)

    STONE_REV = ("stone", mul(WARM, 0.72))
    cells = []   # (k0, k1, j0, j1, op)

    def win(phc_deg, z0, z1, w, h, depth=0.45, n=4, back="glass"):
        k = math.floor(math.radians(phc_deg) / DPH)
        j0, j1 = snap(z0, z1)
        zz0, zz1 = levels[j0], levels[j1]
        rho = w / 2
        spring = zz1 - 0.22 - rho - h
        cells.append((k, k + 1, j0, j1, dict(w=w, sill=zz0 + 0.28, spring=spring, h=h, n=n, depth=depth,
                                              hood_sw="rust", hood_col=(0.95, 0.86, 0.8), rev_sw=STONE_REV[0],
                                              rev_col=STONE_REV[1], back_sw=back, back_col=(1.0, 1.0, 1.0))))

    for i in range(16):                                    # row A: 16 arched windows under the corbels
        win(11.25 + 22.5 * i, 24.0, 26.8, 0.46, 0.14)
    for a in (18.75, 71.25, 108.75, 161.25):               # row B: 8, brick-hooded
        win(a, 18.2, 20.8, 0.46, 0.14)
        win(-a, 18.2, 20.8, 0.46, 0.14)
    for a in (41.25, 93.75, 146.25):                       # row C: small slits
        win(a, 11.2, 12.8, 0.3, 0.0, 0.35, 4)
        win(-a, 11.2, 12.8, 0.3, 0.0, 0.35, 4)
    for a in (63.75, 123.75, 176.25):                      # row D: low slits
        win(a, 3.4, 4.6, 0.26, 0.0, 0.35, 4)
        win(-a, 3.4, 4.6, 0.26, 0.0, 0.35, 4)
    # the entrance: a marble-framed arched door at the foot, +Y
    j0, j1 = snap(0.0, 3.4)
    cells.append((-1, 1, j0, j1, dict(w=1.15, sill=0.16, spring=2.25, h=0.22, n=10, depth=0.55,
                                      hood_sw="stone_light", hood_col=(1.06, 1.04, 1.0), rev_sw="stone_light",
                                      rev_col=(0.82, 0.8, 0.78), back_sw="wood_dark", back_col=(1.0, 0.95, 0.9))))

    occ = {}
    for ci, (k0, k1, j0, j1, op) in enumerate(cells):
        for k in range(k0, k1):
            for j in range(j0, j1):
                assert (k % NSEG, j) not in occ, ("overlapping cells", k, j)
                occ[(k % NSEG, j)] = ci
    for ci, (k0, k1, j0, j1, op) in enumerate(cells):
        z0, z1 = levels[j0], levels[j1]
        cell(b, k0 * DPH, k1 * DPH, z0, z1, levels, r_body, op, ZR_BODY,
             lambda a, z, k0=k0: ("stone", stone_col(k0, int(z / COURSE), z)))
    for j in range(nb):
        z0, z1 = levels[j], levels[j + 1]
        is_brick = any(abs(z0 - bz) < 1e-3 for bz, _ in brick)
        for k in range(NSEG):
            if (k, j) in occ:
                continue
            pts = [cyl(k * DPH, z0, r_body(z0)), cyl((k + 1) * DPH, z0, r_body(z0)),
                   cyl((k + 1) * DPH, z1, r_body(z1)), cyl(k * DPH, z1, r_body(z1))]
            if is_brick:
                c = mul((1.0, 0.9, 0.84), 0.85 + 0.15 * h01(k, j, 3))
                b.face(pts, "rust", radial((k + 0.5) * DPH), ZR_BODY, c)
            else:
                c = stone_col(k, j, z0)
                b.face(pts, "stone", radial((k + 0.5) * DPH), ZR_BODY, [mul(c, 0.8), mul(c, 0.8), c, c])
    # bottom cap (underground)
    b.face([cyl(k * DPH, Z_FOOT, r_body(Z_FOOT)) for k in range(NSEG)], "stone", (0, 0, -1), ZR_BODY, (0.6, 0.6, 0.6))

    # inscription panel over the door: marble slab with a scrolled crest and a shell
    rz = r_body(3.8)
    pan = [(-1.05, 3.55), (1.05, 3.55), (1.05, 4.55), (0.8, 4.62), (0.55, 4.85), (0.28, 4.92), (0.0, 5.18),
           (-0.28, 4.92), (-0.55, 4.85), (-0.8, 4.62), (-1.05, 4.55)]
    closed_prism(b, [(x, rz - 0.2, z) for x, z in pan], [(x, rz + 0.13, z) for x, z in pan], "white", ZR_UP,
                 (0.92, 0.9, 0.86), 0.85)
    shell = [(math.cos(math.pi * i / 6) * 0.26, 5.08 + math.sin(math.pi * i / 6) * 0.26) for i in range(7)]
    closed_prism(b, [(x, rz + 0.05, z) for x, z in shell], [(x, rz + 0.2, z) for x, z in shell], "white", ZR_UP,
                 (0.95, 0.93, 0.88), 0.85)
    box3(b, (0.0, rz + 0.12), (1, 0), 1.0, 0.1, 3.3, 3.55, "white", ZR_UP, (0.85, 0.83, 0.8))   # lintel ledge
    # the entrance step
    r0 = r_body(0.0)
    box3(b, (0.0, r0 + 0.3), (1, 0), 1.3, 0.75, -0.5, 0.16, "stone_light", ZR_BODY, (0.85, 0.84, 0.82))

    # corbelled band: 48 stepped corbels under a soffit, then a big bullnose
    for k in range(NSEG):
        ph = (k + 0.5) * DPH
        u = (math.cos(ph), -math.sin(ph))
        nrm = radial(ph)
        for (ra, rb, za, zb, hw) in ((6.1, 6.45, Z_BODY, 29.35, 0.15), (6.05, 6.72, 29.28, Z_SOFFIT + 0.04, 0.18)):
            rc = (ra + rb) / 2
            box3(b, (nrm[0] * rc, nrm[1] * rc), (nrm[0], nrm[1]), (rb - ra) / 2, hw, za, zb, "stone_light",
                 ZR_UP, (0.9, 0.88, 0.84))
    rb26 = r_body(Z_BODY)
    band = [(rb26, Z_BODY), (rb26 - 0.02, Z_SOFFIT), (6.72, Z_SOFFIT), (6.72, 30.2), (6.84, 30.32), (6.92, 30.55),
            (6.95, 30.85), (6.92, 31.12), (6.84, 31.32), (6.72, 31.46), (6.66, 31.55), (6.66, Z_ARC0), (R_ARC, Z_ARC0)]
    band_sw = lambda j: "stone" if j == 0 else "stone_light"
    band_col = lambda i, j: (mul(WARM, 0.62) if j == 0 else (0.62, 0.6, 0.58) if j == 1 else
                             mul((1.0, 0.98, 0.94), 0.9 + 0.07 * math.sin(j * 1.3) + 0.04 * h01(i, j)))
    lathe(b, band, NSEG, band_sw, ZR_UP, band_col)

    # arcade storey: 16 deep round arches (brick soffits and tympana), a tall window in each
    for i in range(16):
        op = dict(w=1.6, sill=31.95, spring=35.2, h=0.2, n=6, depth=0.7, hood_sw="stone_light", hood_col=(1.05, 1.03, 0.98),
                  rev_sw="stone_light", rev_col=(0.8, 0.78, 0.75), rev_top_sw="rust", rev_top_col=(0.92, 0.82, 0.77),
                  win=dict(w=0.8, sill=32.35, spring=34.95, depth=0.12, n=4, back_sw="stone_light",
                           back_col=(0.78, 0.76, 0.73), back_top_sw="rust", back_top_col=(0.88, 0.78, 0.74), glass_sw="glassLit"))
        cell(b, 3 * i * DPH, 3 * (i + 1) * DPH, Z_ARC0, Z_ARC1, [], lambda z: R_ARC, op, ZR_UP,
             lambda a, z, i=i: ("stone_light", mul((1.0, 0.98, 0.95), 0.93 + 0.05 * h01(i, 1))))

    # gallery deck with its cornice
    deck = [(R_ARC, Z_ARC1), (6.68, 37.03), (6.82, 37.16), (6.95, 37.32), (R_DECK, 37.4), (R_DECK, Z_DECK), (R_DRUM, Z_DECK)]
    lathe(b, deck, NSEG, lambda j: "stone_light", ZR_UP,
          lambda i, j: (0.7, 0.69, 0.67) if j < 2 else (0.95, 0.93, 0.9) if j < 5 else (0.85, 0.83, 0.8))

    # railing: 16 stone piers with ball finials, iron rails and bars between them
    RR = 6.84
    D = Z_DECK
    for i in range(16):
        ph = i * 22.5 * math.pi / 180
        nn = radial(ph)
        box3(b, (nn[0] * RR, nn[1] * RR), (nn[0], nn[1]), 0.16, 0.16, D - 0.05, D + 1.1, "stone_light", ZR_UP, (0.95, 0.93, 0.88))
        box3(b, (nn[0] * RR, nn[1] * RR), (nn[0], nn[1]), 0.2, 0.2, D + 1.1, D + 1.2, "stone_light", ZR_UP, (1.0, 0.98, 0.93))
        sphere(b, (nn[0] * RR, nn[1] * RR, D + 1.37), 0.17, 6, 4, "stone_light", ZR_UP, (1.0, 0.98, 0.93))
        a0, a1 = ph + 0.16 / RR, ph + (22.5 * math.pi / 180) - 0.16 / RR
        p0, p1 = cyl(a0, 0, RR), cyl(a1, 0, RR)
        L = math.dist(p0, p1)
        u = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        for (za, zb, hv, sw, col) in ((D + 0.97, D + 1.07, 0.06, "wood_dark", (0.9, 0.85, 0.8)),
                                      (D + 0.4, D + 0.45, 0.025, "metal", (1, 1, 1)), (D + 0.07, D + 0.12, 0.025, "metal", (1, 1, 1))):
            box3(b, mid, u, L / 2 + 0.02, hv, za, zb, sw, ZR_UP, col)
        nb_ = 6
        for k in range(nb_):
            t = (k + 0.5) / nb_
            q = (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t)
            box3(b, q, u, 0.022, 0.022, D - 0.02, D + 0.99, "metal", ZR_UP, (1, 1, 1))
            if k == 2:   # the scrolls, as small diamonds between the lower rails
                ring0 = [(q[0] + u[0] * dx, q[1] + u[1] * dx, z) for dx, z in ((-0.11, D + 0.26), (0.0, D + 0.14), (0.11, D + 0.26), (0.0, D + 0.38))]
                v = (-u[1] * 0.018, u[0] * 0.018)
                closed_prism(b, [(x - v[0], y - v[1], z) for x, y, z in ring0], [(x + v[0], y + v[1], z) for x, y, z in ring0],
                             "metal", ZR_UP, (1, 1, 1))

    # top drum: 16 arched windows/doors onto the gallery
    for i in range(16):
        op = dict(w=0.9, sill=37.85, spring=39.75, h=0.12, n=6, depth=0.28, hood_sw="stone_light", hood_col=(1.05, 1.03, 0.98),
                  rev_sw="stone_light", rev_col=(0.8, 0.78, 0.75), back_sw="glassLit", back_col=(1.0, 1.0, 1.0))
        cell(b, 3 * i * DPH, 3 * (i + 1) * DPH, Z_DECK, Z_DRUM1, [], lambda z: R_DRUM, op, ZR_UP,
             lambda a, z, i=i: ("stone_light", mul((1.0, 0.98, 0.95), 0.95 + 0.04 * h01(i, 7))))

    # eave, lead skirt and the steep cone (slightly concave)
    roof = [(R_DRUM, Z_DRUM1), (5.42, 41.05), (5.58, 41.1), (5.8, 41.14), (5.82, 41.38), (5.66, 41.44), (3.45, 41.74),
            (R_CONE, Z_CONE)]
    CT = [0.0, 0.12, 0.26, 0.42, 0.58, 0.73, 0.86, 0.95, 1.0]
    roof += [(R_CONE * (1 - t) ** 1.12, Z_CONE + t * (Z_TIP - Z_CONE)) for t in CT[1:]]
    ZR_ROOF = (40.5, 50.0)
    roof_sw = lambda j: "stone_light" if j < 2 else "steel"
    roof_col = lambda i, j: ((0.92, 0.9, 0.86) if j < 2 else mul(LEAD, 0.55) if j < 4 else
                             mul(LEAD, 0.95 if j == 5 else 0.88 + 0.06 * (i % 2)))
    lathe(b, roof, NSEG, roof_sw, ZR_ROOF, roof_col)
    # standing seams: 16 ribs up the cone
    for k in range(16):
        ph = k * TAU / 16
        nn, tt = radial(ph), (math.cos(ph), -math.sin(ph), 0.0)
        secs = []
        for t in CT[:-2]:
            r = R_CONE * (1 - t) ** 1.12
            z = Z_CONE + t * (Z_TIP - Z_CONE)
            s = 0.045 * (1 - 0.6 * t)
            P = lambda rr, ss: (nn[0] * rr + tt[0] * ss, nn[1] * rr + tt[1] * ss, z)
            secs.append([P(r - 0.03, -s), P(r - 0.03, s), P(r + 0.055, 0.0)])
        for a, c in zip(secs, secs[1:]):
            for i in range(3):
                j = (i + 1) % 3
                pts = [a[i], a[j], c[j], c[i]]
                mid = [sum(p[q] for p in pts) / 4 for q in range(3)]
                ax = [sum(p[q] for p in a + c) / 6 for q in range(3)]
                b.face(pts, "steel", tuple(mid[q] - ax[q] for q in range(3)), ZR_ROOF, mul(LEAD, 1.15))
        b.face(secs[0], "steel", (0, 0, -1), ZR_ROOF, mul(LEAD, 1.0))
        b.face(secs[-1], "steel", (0, 0, 1), ZR_ROOF, mul(LEAD, 1.0))
    # four small dormers low on the cone
    for k in range(4):
        ph = math.radians(45 + 90 * k)
        nn, tt = radial(ph), (math.cos(ph), -math.sin(ph))
        P = lambda r, s, z: (nn[0] * r + tt[0] * s, nn[1] * r + tt[1] * s, z)
        rf = 3.38
        closed_prism(b, [P(2.0, -0.34, 41.6), P(rf, -0.34, 41.6), P(rf, 0.34, 41.6), P(2.0, 0.34, 41.6)],
                     [P(2.0, -0.34, 42.4), P(rf, -0.34, 42.4), P(rf, 0.34, 42.4), P(2.0, 0.34, 42.4)],
                     "stone_light", ZR_ROOF, (0.9, 0.88, 0.85))
        gab = lambda r: [P(r, -0.42, 42.35), P(r, 0.42, 42.35), P(r, 0.0, 42.78)]
        closed_prism(b, gab(2.0), gab(rf + 0.08), "steel", ZR_ROOF, mul(LEAD, 0.9))
        gl = lambda r: [P(r, -0.19, 41.78), P(r, 0.19, 41.78), P(r, 0.19, 42.18), P(r, 0.0, 42.27), P(r, -0.19, 42.18)]
        closed_prism(b, gl(rf - 0.05), gl(rf + 0.02), "glassLit", ZR_ROOF, (1.0, 1.0, 1.0))
    # gilded finial
    fin = [(0.0, 47.15), (0.34, 47.2), (0.34, 47.45), (0.19, 47.55), (0.19, 47.86)]
    fin += [(0.5 * math.sin(math.pi * k / 8), 48.36 - 0.5 * math.cos(math.pi * k / 8)) for k in range(1, 8)]
    fin += [(0.13, 48.86), (0.13, 49.02), (0.27, 49.35), (0.31, 49.7), (0.24, 50.1), (0.1, 50.5), (0.05, 50.62),
            (0.05, 51.55), (0.12, 51.66), (0.12, 51.8), (0.0, 52.0)]
    fin = [(r * 0.85, 48.55 + (z - 47.15) * (52.0 - 48.55) / (52.0 - 47.15)) for r, z in fin]
    lathe(b, fin, 12, lambda j: "yellow", (46.0, 52.0), lambda i, j: mul(GOLD, 0.85 + 0.15 * (i % 2)))
    return b


# ---------------------------------------------------------------- FAR (< 1000 tris)
def build_far():
    b = B()
    n = 24
    cone = lambda t: (R_CONE * (1 - t) ** 1.12, Z_CONE + t * (Z_TIP - Z_CONE))
    prof = [(0.0, Z_FOOT), (6.62, Z_FOOT), (r_body(27.9), 27.9), (r_body(28.14), 28.14), (r_body(Z_BODY), Z_BODY),
            (6.22, Z_SOFFIT), (6.72, Z_SOFFIT), (6.95, 30.85), (R_ARC, Z_ARC0), (R_ARC, 35.2),
            (R_ARC, Z_ARC1), (R_DECK, 37.4), (R_DECK - 0.05, Z_DECK + 0.5), (R_DRUM, Z_DECK + 0.5), (R_DRUM, Z_DRUM1),
            (5.82, 41.3), (R_CONE, Z_CONE), cone(0.35), cone(0.7), (0.0, Z_TIP)]
    st = mul((1.02, 0.97, 0.92), 0.83)   # the average of the near shaft's stone patchwork
    LT = (0.98, 0.96, 0.92)
    spec = {0: ("stone", (0.6, 0.6, 0.6)), 1: ("stone", st), 2: ("rust", (0.9, 0.82, 0.78)), 3: ("stone", st),
            4: ("stone_light", (0.7, 0.68, 0.65)), 5: ("stone_light", (0.62, 0.6, 0.58)), 6: ("stone_light", LT),
            7: ("stone_light", mul(LT, 0.9)), 10: ("stone_light", mul(LT, 0.85)),
            11: ("steel", (0.62, 0.62, 0.64)), 12: ("steel", (0.62, 0.62, 0.64)), 13: ("stone_light", LT), 14: ("metal", (1, 1, 1))}
    ZR = {"stone": (Z_FOOT, 32.0), "stone_light": (26.0, 43.0), "rust": (Z_FOOT, 32.0), "metal": (26.0, 43.0),
          "steel": (40.5, 50.0)}

    def sw_col(i, j):
        if j == 8:   # arcade: shadowed arch openings between the piers, brick arch heads above them
            return ("stone", (0.54, 0.52, 0.52)) if i % 2 == 0 else ("stone_light", LT)
        if j == 4:   # corbels: light teeth on a shadowed band
            return ("stone_light", (0.88, 0.86, 0.82)) if i % 2 == 0 else ("stone_light", (0.55, 0.53, 0.5))
        if j == 9:
            return ("stone_light", (0.95, 0.8, 0.72)) if i % 2 == 0 else ("stone_light", LT)
        if j == 13:   # the top drum's windows, as a faint rhythm
            return ("stone_light", (0.74, 0.74, 0.76)) if i % 2 == 0 else ("stone_light", LT)
        return spec.get(j, ("steel", mul(LEAD, 0.9) if j > 15 else mul(LEAD, 0.55)))

    for j in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[j], prof[j + 1]
        nr, nz = (z1 - z0), -(r1 - r0)
        for i in range(n):
            a0, a1 = TAU * i / n, TAU * (i + 1) / n
            pts = [cyl(a0, z0, r0), cyl(a1, z0, r0), cyl(a1, z1, r1), cyl(a0, z1, r1)]
            if r0 < 1e-6:
                pts = pts[1:]
            elif r1 < 1e-6:
                pts = pts[:3]
            sw, col = sw_col(i, j)
            am = (a0 + a1) / 2
            b.face(pts, sw, (nr * math.sin(am), nr * math.cos(am), nz), ZR.get(sw, (24.0, 40.0)), col)
    fin = [(0.0, 48.5), (0.28, 48.75), (0.38, 49.6), (0.13, 50.0), (0.24, 50.6), (0.05, 51.2), (0.05, 51.8), (0.0, 52.0)]
    lathe(b, fin, 6, lambda j: "yellow", (46.0, 52.0), lambda i, j: GOLD)
    return b


# ---------------------------------------------------------------- mesh finishing
def fix_t_junctions(me, tol=2e-4):
    """Weld boundary vertices that sit on another boundary edge (where an opening fan meets the course grid)."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for _ in range(16):
        bnd = [e for e in bm.edges if len(e.link_faces) == 1]
        grid = defaultdict(list)
        cs = 0.5
        key = lambda co: (math.floor(co.x / cs), math.floor(co.y / cs), math.floor(co.z / cs))
        for v in {v for e in bnd for v in e.verts}:
            grid[key(v.co)].append(v)
        todo = []
        for e in bnd:
            a, c = e.verts[0].co.copy(), e.verts[1].co.copy()
            d = c - a
            L2 = d.length_squared
            if L2 < 1e-12:
                continue
            lo = [math.floor((min(a[i], c[i]) - tol) / cs) for i in range(3)]
            hi = [math.floor((max(a[i], c[i]) + tol) / cs) for i in range(3)]
            best = None
            for x in range(lo[0], hi[0] + 1):
                for y in range(lo[1], hi[1] + 1):
                    for z in range(lo[2], hi[2] + 1):
                        for v in grid.get((x, y, z), ()):
                            if v in e.verts:
                                continue
                            t = (v.co - a).dot(d) / L2
                            if 1e-4 < t < 1 - 1e-4 and (a + d * t - v.co).length < tol and (best is None or t < best[0]):
                                best = (t, v)
            if best:
                todo.append((e, best[1]))
        if not todo:
            break
        for e, v in todo:
            if not e.is_valid:
                continue
            a = e.verts[0]
            _, nv = bmesh.utils.edge_split(e, a, 0.5)
            nv.co = v.co.copy()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=tol * 0.5)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    bm.to_mesh(me)
    bm.free()
    return open_edges


def finish(b, name, coll, weld=True):
    me = kit_lib.to_mesh(b.g, name)
    open_edges = fix_t_junctions(me) if weld else -1
    me.materials.clear()
    me.materials.append(kit_lib.MAT["M_kit"])
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(30))
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"GALATA {name}: {tris} tris, {len(me.vertices)} verts, non-manifold edges {open_edges}")
    return ob, tris


def build_col(coll):
    poly = [(6.92 * math.cos(TAU * i / 16), 6.92 * math.sin(TAU * i / 16)) for i in range(16)]
    r0 = r_body(0.0)
    step = [(-1.32, r0 - 0.5), (1.32, r0 - 0.5), (1.32, r0 + 1.07), (-1.32, r0 + 1.07)]
    prisms = [(poly, -2.0, Z_BODY), (step, -2.0, 0.16)]
    v, f = [], []
    for pl, zb, zt in prisms:
        n, base = len(pl), len(v)
        v += [(p[0], p[1], zb) for p in pl] + [(p[0], p[1], zt) for p in pl]
        f.append([base + n + i for i in range(n)])
        f.append([base + i for i in reversed(range(n))])
        f += [[base + i, base + (i + 1) % n, base + n + (i + 1) % n, base + n + i] for i in range(n)]
    me = bpy.data.meshes.new("COL_galata")
    me.from_pydata(v, [], f)
    me.validate()
    me.update()
    ob = bpy.data.objects.new("COL_galata", me)
    ob["prisms"] = json.dumps([[[[round(x, 4), round(y, 4)] for x, y in pl], zb, zt] for pl, zb, zt in prisms])
    ob.display_type = "WIRE"
    ob.hide_render = True
    coll.objects.link(ob)
    return ob


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit_lib.make_materials(os.path.join(KIT, "textures"))
    sc = bpy.context.scene
    cols = {}
    for n in ("GALATA_NEAR", "GALATA_FAR", "COL_galata"):
        cols[n] = bpy.data.collections.new(n)
        sc.collection.children.link(cols[n])
    near, tn = finish(build_near(), "galata_near", cols["GALATA_NEAR"])
    far, tf = finish(build_far(), "galata_far", cols["GALATA_FAR"])
    build_col(cols["COL_galata"])
    for o in (near, far):
        o["origin"] = "base centre on the ground, +Y = entrance"
    # the unused kit materials (M_signs, M_shadow, M_kit2) have no users: Blender does not write them
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=OUT)
    print("GALATA_OK", OUT, "near", tn, "far", tf)
    return near, far


# ---------------------------------------------------------------- review renders (not saved)
def srgb(hx):
    c = [((hx >> s) & 255) / 255 for s in (16, 8, 0)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def render_setup():
    """Game-like light, as city/render_city.py: warm sun, sky gradient + hemisphere fill, EEVEE AO, mist fog."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            pass
    sc.view_settings.exposure = 0.15
    ee = sc.eevee
    for attr, val in (("taa_render_samples", 32), ("use_raytracing", False), ("use_shadows", True),
                      ("use_gtao", True), ("gtao_distance", 1.2)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    w = bpy.data.worlds.new("galata_review")
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])

    def ramp(a, b_, ca, cb):
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs["From Min"].default_value = a
        mr.inputs["From Max"].default_value = b_
        nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.inputs[6].default_value = (*srgb(ca), 1)
        mx.inputs[7].default_value = (*srgb(cb), 1)
        nt.links.new(mr.outputs["Result"], mx.inputs[0])
        return mx.outputs[2]
    sky = ramp(0.0, 0.45, 0xe6dcc8, 0x5f9cd4)
    hemi = ramp(-0.4, 0.4, 0x9c8466, 0xcddff0)
    b_cam = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(sky, b_cam.inputs["Color"])
    b_light = nt.nodes.new("ShaderNodeBackground")
    b_light.inputs["Strength"].default_value = 0.55
    nt.links.new(hemi, b_light.inputs["Color"])
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(b_light.outputs[0], mix.inputs[1])
    nt.links.new(b_cam.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    w.mist_settings.start = 70
    w.mist_settings.depth = 900
    w.mist_settings.falloff = "QUADRATIC"
    sc.world = w
    ld = bpy.data.lights.new("review_sun", "SUN")
    ld.energy = 3.4
    ld.color = (1.0, 0.82, 0.62)
    ld.angle = math.radians(1.0)
    sun = bpy.data.objects.new("review_sun", ld)
    d = Vector((-0.5, 0.6, 0.62)).normalized()
    sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun)
    vl = sc.view_layers[0]
    vl.use_pass_mist = True
    try:
        ng = bpy.data.node_groups.new("review_fog", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        mx = ng.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mm = ng.nodes.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        mm.inputs[1].default_value = 0.55
        ng.links.new(rl.outputs["Mist"], mm.inputs[0])
        ng.links.new(mm.outputs[0], mx.inputs[0])
        ng.links.new(rl.outputs["Image"], mx.inputs[6])
        mx.inputs[7].default_value = (0.80, 0.86, 0.92, 1)
        go = ng.nodes.new("NodeGroupOutput")
        ng.links.new(mx.outputs[2], go.inputs[0])
        sc.compositing_node_group = ng
        sc.render.use_compositing = True
    except Exception as ex:
        print("fog disabled:", ex)


def context_city():
    """Stand-in Karaköy/Galata: a paved plaza round the tower, kit-coloured 15-20 m blocks, a sea plane to the
    north-ish (+Y far side) and a field of blocks out to 700 m for the skyline read."""
    rng = random.Random(5)
    g = G(ao=True)
    walls = ["coral", "mustard", "cream", "pink", "lilac", "sky", "mint", "orange", "khaki", "stone_light", "trim"]
    g.box(-60, 60, -60, 60, -0.3, 0.0, "concrete", zr=(-1, 1))
    for i in range(10):   # the inner ring, round the plaza
        a0 = TAU * i / 10 + 0.12
        a1 = a0 + TAU / 10 - 0.24
        r0, r1 = 15.5, 27.0
        if math.sin(a0 + TAU / 20) > 0.25:
            continue    # leave the +Y side open: the review cameras stand there
        hgt = rng.uniform(15, 20)
        sw = rng.choice(walls)
        pts = [(r0 * math.cos(a0), r0 * math.sin(a0)), (r0 * math.cos(a1), r0 * math.sin(a1)),
               (r1 * math.cos(a1), r1 * math.sin(a1)), (r1 * math.cos(a0), r1 * math.sin(a0))]
        g.prism([(x, y, 0.0) for x, y in pts], [(x, y, hgt) for x, y in pts], sw, zr=(0, 17))
        g.prism([(x, y, hgt) for x, y in pts], [(x, y, hgt + 0.4) for x, y in pts], "roof_dark", zr=(0, 17))
    far = G(ao=True)
    far.box(-2500, 2500, -2500, 300, -0.4, -0.1, "hill", glob=True)
    far.box(-2500, 2500, 300, 2500, -1.5, -1.2, "sea", glob=True)
    for _ in range(900):
        x, y = rng.uniform(-700, 700), rng.uniform(-700, 260)
        if math.hypot(x, y) < 32:
            continue
        hgt = rng.uniform(12, 21) + max(0.0, -y) * 0.02
        s = rng.uniform(9, 16)
        far.box(x - s / 2, x + s / 2, y - s / 2, y + s / 2, 0.0, hgt, rng.choice(walls), zr=(0, 17))
        far.box(x - s / 2, x + s / 2, y - s / 2, y + s / 2, hgt, hgt + 0.3, "roof_dark", zr=(0, 17))
    out = []
    for gg, n in ((g, "ctx_near"), (far, "ctx_far")):
        me = kit_lib.to_mesh(gg, n)
        ob = bpy.data.objects.new(n, me)
        bpy.context.scene.collection.objects.link(ob)
        out.append(ob)
    return out


def shoot(name, loc, tgt, fov, res, show, every):
    sc = bpy.context.scene
    cam = bpy.data.objects.get("review_cam")
    if cam is None:
        cam = bpy.data.objects.new("review_cam", bpy.data.cameras.new("review_cam"))
        sc.collection.objects.link(cam)
    cam.data.clip_end = 6000
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle_y = math.radians(fov)
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    for o in every:
        o.hide_render = o not in show
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.filepath = os.path.join(REVIEW, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", sc.render.filepath)


def render(near, far):
    os.makedirs(REVIEW, exist_ok=True)
    render_setup()
    ctx_near, ctx_far = context_city()
    far2 = far.copy()
    bpy.context.scene.collection.objects.link(far2)
    sel = [a for a in ARGS if a != "render"]
    every = [near, far, far2, ctx_near, ctx_far]
    V = [
        ("front_30m", (0.0, 30.0, 1.7), (0.0, 0.0, 23.0), 72, (1200, 1500), [near, ctx_near, ctx_far]),
        ("threequarter_low", (-27.0, 33.0, 2.2), (0.0, 0.0, 25.0), 70, (1200, 1500), [near, ctx_near, ctx_far]),
        ("top_detail", (15.0, 19.0, 41.0), (0.0, 0.0, 37.5), 40, (1600, 1200), [near, ctx_near, ctx_far]),
        ("far_800m", (60.0, 800.0, 14.0), (0.0, 0.0, 30.0), 50, (1600, 900), [far, ctx_far]),
        ("far_800m_tele", (60.0, 800.0, 14.0), (0.0, 0.0, 26.0), 9, (1600, 900), [far, ctx_far]),
    ]
    for name, loc, tgt, fov, res, show in V:
        if sel and name not in sel:
            continue
        shoot(name, loc, tgt, fov, res, show, every)
    if not sel or "lod_compare" in sel:   # near (left) and far (right) side by side from 250 m
        near.location.x, far2.location.x = -16.0, 16.0
        shoot("lod_compare_250m", (0.0, 250.0, 20.0), (0.0, 0.0, 26.0), 16, (1600, 900), [near, far2, ctx_far], every)
        near.location.x = 0.0

if __name__ == "__main__":
    n, f = build()
    if "render" in ARGS:
        render(n, f)
