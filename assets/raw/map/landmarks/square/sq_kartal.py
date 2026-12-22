# The Kara Kartal Anıtı (2023, Bülent Çınar): an eagle made of some 500 parallel stainless tubes (the real one has 923),
# wings raised, gripping a granite boulder at the rounded end of a long planting bed.
# Every tube of the real bird runs the same way: from its back down to its front, 55 degrees below the horizon. So the
# model is a bundle on a hexagonal lattice across that axis: a shape function gives each cell where its tube starts
# (t0, on the back) and ends (t1, on the front, cut along the bird's surface). Only the stretch of a flank that its
# neighbour leaves uncovered is built, which keeps the solid watertight and cheap.
import math
import random

from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

import lm_lib
import sq_parts as T
from lm_lib import kit_lib

A55 = math.radians(55.0)
SN, CS = math.sin(A55), math.cos(A55)
PITCH = 0.142                    # tube spacing on the real statue's scale (m)
SCALE = 1.10                     # the statue against the real one: reads from the road, whole in the frame of A_cut_kartal
RP = PITCH * math.sqrt(3) / 2    # row spacing
STEEL = "metal_light"


def lerp_table(x, pts):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


# ---------------------------------------------------------------- shape: x right, w across the tubes (up-forward),
# t along them (down-forward); y = SN w + CS t, z = CS w - SN t above the boulder's crown. Measured off the side and
# front photos of the statue.
W_LO = ((0.42, 0.32), (1.07, 0.33), (1.33, 0.40), (1.6, 0.46), (1.85, 0.45), (2.4, 0.36), (3.05, 0.26))
W_HI = ((0.42, 1.33), (0.8, 1.56), (1.1, 1.63), (1.5, 1.59), (2.0, 1.45), (2.6, 1.33), (3.05, 1.25))
Z_LOW = ((0.42, 1.90), (0.76, 2.08), (1.07, 2.28), (1.33, 2.56), (1.6, 2.90), (1.85, 3.10), (2.4, 3.22), (3.05, 3.30))
Z_TOP = ((0.42, 3.10), (0.6, 3.46), (0.81, 3.84), (0.95, 4.03), (1.1, 4.14), (1.35, 4.24), (1.65, 4.30), (2.1, 4.34), (2.6, 4.36), (3.05, 4.40))
BODY_T1 = ((-0.3, -1.30), (0.2, -1.24), (0.29, -1.18), (0.68, -1.37), (0.95, -1.58), (1.14, -1.80), (1.30, -1.93))
BODY_T0 = ((-0.3, -2.00), (0.3, -2.45), (0.9, -2.90), (1.2, -3.14), (1.35, -3.25))
BODY_HW = ((-0.3, 0.38), (0.3, 0.44), (0.9, 0.44), (1.2, 0.41), (1.35, 0.37))
BEAK = ((1.28, -1.93), (1.40, -1.98), (1.51, -1.98), (1.60, -1.94), (1.69, -1.80), (1.76, -1.50), (1.82, -1.62))
CROWN = ((1.30, -3.22), (1.45, -3.33), (1.60, -3.25), (1.72, -3.08), (1.81, -2.92), (1.90, -2.80))
HEAD_HW = ((1.30, 0.37), (1.45, 0.34), (1.60, 0.29), (1.72, 0.22), (1.85, 0.10))
LEGS = ((1, 1), (2, 0), (1, -1))        # the three lattice cells of a shank


def wing_v(ax, w):
    lo, hi = lerp_table(ax, W_LO), lerp_table(ax, W_HI)
    return (w - lo) / (hi - lo)


def wing_t1(ax, w):
    lo, hi = lerp_table(ax, W_LO), lerp_table(ax, W_HI)
    v = (w - lo) / (hi - lo)
    lead = (CS * hi - lerp_table(ax, Z_TOP)) / SN
    trail = (CS * lo - lerp_table(ax, Z_LOW)) / SN
    return trail + (lead - trail) * v - 0.16 * math.sin(math.pi * max(0.0, min(1.0, v))) * min(1.0, (ax - 0.36) / 0.8)


def cells():
    """{(i, j): (t0, t1 function of (x, w), kind)} for every tube."""
    rnd = random.Random(1903)
    out = {}
    pos = lambda i, j: ((i + 0.5 * (j & 1)) * PITCH, j * RP)
    flip = lambda i, j: (-i - (j & 1), j)
    half = {}
    for j in range(-11, 17):
        tip = None
        for i in range(0, 25):
            x, w = pos(i, j)
            rag = rnd.uniform(-0.05, 0.05)
            if (i, j) in LEGS:        # shanks: the only tubes that reach the boulder
                half[i, j] = (lerp_table(w, BODY_T0) + rag, lambda px, pw: (CS * pw - 0.03) / SN, "leg")
                continue
            if -1.38 < w < -0.30 and x < 0.34 + (-0.30 - w) * 0.42:       # the tail: a fan sloping down behind the knees
                k = (-0.30 - w) / 1.05
                f = lambda px, pw: -1.33 - 0.16 * abs(px)
                half[i, j] = (f(x, w) - 0.50 + 0.18 * k - 0.13 * ((i + j) % 2) + rag, f, "tail")
                continue
            if -0.30 <= w < 1.30 and x <= lerp_table(w, BODY_HW):
                if w < 0.34 and x > 0.10:       # thighs, tapering towards the shank
                    f = lambda px, pw: -0.62 - 1.55 * max(0.0, math.hypot(abs(px) - 0.24, pw - 0.04) - 0.06)
                else:
                    f = lambda px, pw: lerp_table(pw, BODY_T1) - 0.62 * (abs(px) / 0.44) ** 2
                half[i, j] = (lerp_table(w, BODY_T0) + rag * 1.5 - 0.10 * ((i + j) % 2), f, "body")
                continue
            if 1.30 <= w < 1.90 and x <= lerp_table(w, HEAD_HW):
                t0 = lerp_table(w, CROWN) + rag * 2.0 - 0.10 * ((i + j) % 2)
                if x < 0.10 and w < 1.80:       # the hooked beak; its top tube starts below the brow
                    half[i, j] = (-2.50 if w > 1.66 else t0, lambda px, pw: lerp_table(pw, BEAK), "head")
                elif w > 1.52:                  # brow and eye
                    half[i, j] = (t0, (lambda px, pw: -2.66) if w < 1.66 else (lambda px, pw: -2.44 - 0.3 * abs(px)), "eye" if w < 1.66 else "head")
                else:
                    half[i, j] = (t0, lambda px, pw: lerp_table(pw, BEAK) - 2.3 * max(0.0, abs(px) - 0.07), "head")
                continue
            if x > 0.36 and j >= 0 and x < 3.05 - 0.28 * (1 - max(0.0, min(1.0, wing_v(min(x, 3.05), w)))):
                v = wing_v(x, w)
                if -0.02 <= v <= 1.04:
                    s = min(1.0, (x - 0.42) / 2.6)
                    ln = 0.32 + 0.12 * s + 0.24 * (1 - v) + 0.12 * ((2 * i + j) % 3) / 2
                    f = lambda px, pw: wing_t1(max(0.42, abs(px)), pw)
                    half[i, j] = (f(x, w) - ln + rag, f, "wing")
                    tip = i
        if tip is not None and tip > 12:      # the splayed primaries: tubes stepping out of the wing tip, in fingers
            x, w = pos(tip, j)
            n = {3: 1, 4: 3, 5: 1, 6: 0, 7: 3, 8: 1, 9: 4, 10: 1, 11: 4, 12: 1}.get(j, 0)
            for s in range(1, n + 1):
                sh = 0.17 * s + 0.03 * s * s
                f = lambda px, pw, sh=sh, x=x, w=w: wing_t1(3.0, w) + (pw - w) * -1.2 - sh
                half[tip + s, j] = (f(0, w) - 0.44 + 0.05 * s + rnd.uniform(-0.03, 0.03), f, "finger")
    # a crest of coverts standing proud along the leading edge
    for i in range(6, 21):
        rows = [j for (ii, j) in half if ii == i and half[ii, j][2] == "wing"]
        if rows and i % 2 == 0:
            j = max(rows)
            t0, f, _ = half[i, j]
            half[i, j] = (t0 - 0.12 - 0.08 * (i % 4 == 0), f, "wing")
    for (i, j), c in half.items():
        out[i, j] = c
        out[flip(i, j)] = c
    return joined(out)


def around(i, j):
    """The six neighbours of a cell."""
    k = j & 1
    return [(i + 1, j), (i + k, j + 1), (i - 1 + k, j + 1), (i - 1, j), (i - 1 + k, j - 1), (i + k, j - 1)]


def joined(C, grip=0.16):
    """Every tube has to touch the bird along `grip` metres: a loose one is lengthened backwards to its nearest
    neighbour, one that stays loose is dropped."""
    end = lambda c: C[c][1]((c[0] + 0.5 * (c[1] & 1)) * PITCH, c[1] * RP)
    held = {c for c in C if C[c][2] == "body"}
    front = list(held)
    while True:
        while front:
            c = front.pop()
            for n in around(*c):
                if n in C and n not in held and min(end(c), end(n)) - max(C[c][0], C[n][0]) >= grip:
                    held.add(n)
                    front.append(n)
        loose = []
        for c in C:
            if c not in held:
                loose += [(end(n) - C[c][0], c, n) for n in around(*c) if n in held and C[n][0] + grip <= end(c)]
        if not loose:
            return {c: v for c, v in C.items() if c in held}
        _, c, n = max(loose)
        C[c] = (min(C[c][0], end(n) - grip - 0.02), *C[c][1:])
        held.add(c)
        front = [c]


def steel(n, k=1.0, seed=0.0):
    """Painted reflection of a polished tube: sky above, a dark band at the horizon, warm paving below."""
    up = n.z
    a = math.atan2(n.y, n.x)
    v = 0.60 + 0.30 * max(0.0, up) - 0.16 * max(0.0, -up) + 0.10 * math.cos(2 * a + seed) - 0.16 * math.exp(-((up + 0.12) / 0.16) ** 2)
    t = 0.5 + 0.5 * up
    c = (0.72 + 0.12 * t, 0.83 + 0.13 * t, 0.98 + 0.14 * t)      # cooler than life: the game's sun is warm
    return tuple(min(1.0, k * v * q * 1.12) for q in c) + (1.0,)


def eagle(g, E, s=SCALE):
    """E: frame at the boulder's crown (x right, y forward, z up)."""
    X, Y = E.X, E.Y
    D = Y * CS - T.UP * SN                       # along the tubes, down-forward
    W = Y * SN + T.UP * CS
    O = Vector(E.p(0, 0, 0))
    P = lambda x, w, t: O + (X * x + W * w + D * t) * s
    r = PITCH / math.sqrt(3) - 0.0004            # the hair's breadth keeps to_mesh from welding two tubes together
    ang = [math.radians(30 + 60 * k) for k in range(6)]
    tx, ty, tw, th = T.RECTS["tube"]
    C = cells()
    corner = lambda i, j, k: ((i + 0.5 * (j & 1)) * PITCH + PITCH / math.sqrt(3) * math.cos(ang[k]), j * RP + PITCH / math.sqrt(3) * math.sin(ang[k]))
    tiles = [lm_lib.lm_uv(T.SLOT, tx + tw * (0.5 + 0.49 * math.cos(a)), ty + th * (0.5 - 0.49 * math.sin(a))) for a in ang]
    mid_uv = lm_lib.lm_uv(T.SLOT, tx + tw * 0.5, ty + th * 0.5)
    pal = kit_lib.pal_uv(STEEL, (0, 0, 0.5), (0, 1))
    for (i, j), (t0, f, kind) in C.items():
        cx, cw = (i + 0.5 * (j & 1)) * PITCH, j * RP
        q = [(cx + r * math.cos(a), cw + r * math.sin(a)) for a in ang]
        t1 = [max(t0 + 0.05, f(*corner(i, j, k))) for k in range(6)]
        dirs = [(X * math.cos(a) + W * math.sin(a)) for a in ang]
        seed = (i * 0.7 + j * 1.3)
        dim = 0.93 + 0.10 * math.sin(i * 2.1 + j * 3.7)
        for k in range(6):
            m = (k + 1) % 6
            # neighbour across the side between corners k and k + 1 (its direction is at 60 (k + 1) degrees)
            n = C.get(around(i, j)[m])
            spans = []
            if n is None:
                spans.append(((t0, t0), (t1[k], t1[m]), 1.0, 1.0))
            else:
                b0 = n[0]
                bk, bm = max(b0 + 0.05, n[1](*corner(i, j, k))), max(b0 + 0.05, n[1](*corner(i, j, m)))
                lo = (min(max(bk, t0), t1[k]), min(max(bm, t0), t1[m]))
                if t1[k] - lo[0] > 0.004 or t1[m] - lo[1] > 0.004:
                    spans.append((lo, (t1[k], t1[m]), 0.55 if bk > t0 else 1.0, 1.0))
                hi = (min(b0, t1[k]), min(b0, t1[m]))
                if hi[0] - t0 > 0.004:
                    spans.append(((t0, t0), hi, 1.0, 0.50 if b0 < t1[k] else 1.0))
            for (a0, a1), (c0, c1), kb, kf in spans:
                pts = [P(*q[k], a0), P(*q[k], c0), P(*q[m], c1), P(*q[m], a1)]
                sh = [(k, kb), (k, kf), (m, kf), (m, kb)]
                keep = [0, 1, 2, 3]
                if abs(c0 - a0) < 0.004:
                    keep = [0, 2, 3]
                elif abs(c1 - a1) < 0.004:
                    keep = [0, 1, 2]
                pts, sh = [pts[z] for z in keep], [sh[z] for z in keep]
                if kit_lib.dot(kit_lib.newell([tuple(p) for p in pts]), tuple(dirs[k] + dirs[m])) < 0:
                    pts, sh = pts[::-1], sh[::-1]
                g._push([tuple(p) for p in pts], [pal] * len(pts), [steel(dirs[z], y * dim, seed) for z, y in sh], 0, False)
        # the front end: a cut rim and a real bore
        rim = [tuple(P(*q[k], t1[k])) for k in range(6)]
        deep = 0.30 if kind == "eye" else 0.62
        ctr = tuple(P(cx, cw, sum(t1) / 6 - deep * PITCH))
        kr = 0.55 if kind == "eye" else 0.97 * dim
        for k in range(6):
            m = (k + 1) % 6
            pts, uv = [rim[k], rim[m], ctr], [tiles[k], tiles[m], mid_uv]
            if kit_lib.dot(kit_lib.newell(pts), tuple(D)) < 0:
                pts, uv = pts[::-1], uv[::-1]
            g._push(pts, uv, [(kr, kr, kr, 1.0)] * 3, lm_lib.SLOT_M_LM, False)
        back = [tuple(P(*q[k], t0)) for k in range(6)]
        uv = [lm_lib.lm_uv(T.SLOT, tx + tw * (0.5 + 0.49 * math.cos(a)), ty + th * (0.5 + 0.49 * math.sin(a))) for a in ang]
        if kit_lib.dot(kit_lib.newell(back), tuple(-D)) < 0:
            back, uv = back[::-1], uv[::-1]
        g._push(back, uv, [(0.95, 0.97, 1.0, 1.0)] * 6, lm_lib.SLOT_M_LM, False)
    # talons: short tubes of the same steel spread over the crown of the rock
    for sd in (-1, 1):
        for dx, y0, y1, z0, z1 in ((-0.20, 0.14, 0.52, 0.18, -0.07), (-0.07, 0.18, 0.66, 0.22, -0.09), (0.07, 0.18, 0.68, 0.22, -0.10), (0.20, 0.12, 0.54, 0.18, -0.08),
                                   (0.0, 0.02, -0.30, 0.16, -0.05)):
            a = Vector(E.p(sd * (0.235 + dx * 0.55) * s, y0 * s, z0 * s))
            b = Vector(E.p(sd * (0.235 + dx * 1.15) * s, y1 * s, z1 * s))
            pipe(g, a, b, 0.071 * s, 6)


def pipe(g, a, b, r, seg=6, shade=1.0):
    """Free steel tube a -> b with an open end at b."""
    ax = (b - a).normalized()
    u = ax.cross(T.UP if abs(ax.z) < 0.9 else Vector((1, 0, 0))).normalized()
    v = u.cross(ax).normalized()
    ds = [u * math.cos(T.TAU * k / seg) + v * math.sin(T.TAU * k / seg) for k in range(seg)]
    pal = kit_lib.pal_uv(STEEL, (0, 0, 0.5), (0, 1))
    tx, ty, tw, th = T.RECTS["tube"]
    for k in range(seg):
        m = (k + 1) % seg
        pts = [tuple(a + ds[k] * r), tuple(b + ds[k] * r), tuple(b + ds[m] * r), tuple(a + ds[m] * r)]
        cols = [steel(ds[k], 0.7 * shade), steel(ds[k], shade), steel(ds[m], shade), steel(ds[m], 0.7 * shade)]
        if kit_lib.dot(kit_lib.newell(pts), tuple(ds[k] + ds[m])) < 0:
            pts, cols = pts[::-1], cols[::-1]
        g._push(pts, [pal] * 4, cols, 0, False)
    for c, n, k0 in ((b, ax, 0.98), (a, -ax, 0.9)):
        pts = [tuple(c + d * r) for d in ds]
        uv = [lm_lib.lm_uv(T.SLOT, tx + tw * (0.5 + 0.49 * math.cos(T.TAU * k / seg)), ty + th * (0.5 - 0.49 * math.sin(T.TAU * k / seg))) for k in range(seg)]
        if kit_lib.dot(kit_lib.newell(pts), tuple(n)) < 0:
            pts, uv = pts[::-1], uv[::-1]
        g._push(pts, uv, [(k0, k0, k0, 1.0)] * seg, lm_lib.SLOT_M_LM, False)


# ---------------------------------------------------------------- the boulder
def boulder(g, c, u, rx, ry, rz, seed, tint, floor, seg=18, rings=9, crown=0.0):
    """Weathered granite: a squashed sphere pushed about by two octaves of noise, its crown levelled for the talons."""
    n_ = (-u[1], u[0])
    rows = []
    for j in range(rings + 1):
        ph = math.pi * (0.10 + 0.90 * j / rings) if j else 0.0
        row = []
        for i in range(seg if j else 1):
            th = T.TAU * (i + 0.5 * (j % 2)) / seg
            rr = math.sin(ph) ** 0.72                          # a broad shoulder and a nearly level crown
            d = Vector((rr * math.cos(th), rr * math.sin(th), math.copysign(abs(math.cos(ph)) ** 0.8, math.cos(ph))))
            q = d * 1.3 + Vector((seed, seed * 0.7, 0))
            k = 1.0 + 0.20 * noise.noise(q) + 0.09 * noise.noise(q * 2.7)
            z = d.z * rz * (1.0 + 0.4 * (k - 1.0)) if d.z > crown else d.z * rz * k
            sq = (abs(d.x) ** 2.6 + abs(d.y) ** 2.6) ** (1 / 2.6) / max(1e-6, math.hypot(d.x, d.y)) if j else 1.0
            a, b = d.x * rx * k / sq, d.y * ry * k / sq
            row.append(Vector((c[0] + u[0] * a + n_[0] * b, c[1] + u[1] * a + n_[1] * b, max(floor, c[2] + z))))
        rows.append(row)
    tx, ty, tw, th_ = T.RECTS["granite"]
    rnd = random.Random(seed)

    def put(pts):
        if min((p - q).length for p, q in zip(pts, pts[1:] + pts[:1])) < 1e-3:
            return
        P = [tuple(p) for p in pts]
        nn = Vector(kit_lib.newell(P)).normalized()
        if nn.dot(sum(pts, Vector()) / len(pts) - Vector((c[0], c[1], c[2] - rz * 0.4))) < 0:
            P, pts, nn = P[::-1], pts[::-1], -nn
        a = nn.cross(T.UP if abs(nn.z) < 0.95 else Vector((1, 0, 0))).normalized()
        b = nn.cross(a)
        qa, qb = [p.dot(a) / 1.5 for p in pts], [p.dot(b) / 1.5 for p in pts]
        oa = rnd.uniform(0, max(0.0, 1 - (max(qa) - min(qa)))) - min(qa)
        ob = rnd.uniform(0, max(0.0, 1 - (max(qb) - min(qb)))) - min(qb)
        uv = [lm_lib.lm_uv(T.SLOT, tx + tw * min(1.0, qq + oa), ty + th_ * min(1.0, ww + ob)) for qq, ww in zip(qa, qb)]
        cols = []
        for p in pts:
            f = min(1.0, max(0.0, (p.z - floor) / (rz * 1.6)))
            m = 0.52 + 0.46 * f ** 0.7 + 0.10 * noise.noise(p * 1.9)
            cols.append(tuple(min(1.0, m * t) for t in tint) + (1.0,))
        g._push(P, uv, cols, lm_lib.SLOT_M_LM, True)

    for i in range(seg):
        put([rows[0][0], rows[1][i], rows[1][(i + 1) % seg]])
    for j in range(1, rings):
        A, B = rows[j], rows[j + 1]
        for i in range(seg):
            m = (i + 1) % seg
            if j % 2:
                put([A[i], B[i], A[m]])
                put([A[m], B[i], B[m]])
            else:
                put([A[i], B[i], B[m]])
                put([A[i], B[m], A[m]])


def plaque(g, n0, E, x, z, w, h, lean=0.42):
    """Enamel plate bedded on the front of the boulder (the builder's faces from n0 on). E: the eagle's frame."""
    rock = BVHTree.FromPolygons([Vector(v) for v in g.v], [tuple(f) for f in g.f[n0:]])
    r, u = -E.X, (E.Y * -lean + T.UP).normalized()
    n = r.cross(u).normalized()
    c = Vector(E.p(x, 0.0, z))
    P = lambda a, b, o: c + r * a + u * b + n * o
    grid = [(w * i / 8, h * j / 4) for i in range(-4, 5) for j in range(-2, 3)]
    for _ in range(6):       # out along the plate's normal to the rock, then back down to its height
        o = max(5.0 - rock.ray_cast(P(a, b, 5.0), -n)[3] for a, b in grid) + 0.03
        c.z = z - n.z * o
    q = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    T.pic(g, [tuple(P(a, b, o)) for a, b in q], "plaque")
    for i in range(4):
        (a0, b0), (a1, b1) = q[i], q[(i + 1) % 4]
        g.face([tuple(P(a0, b0, o - 0.35)), tuple(P(a1, b1, o - 0.35)), tuple(P(a1, b1, o)), tuple(P(a0, b0, o))], "stone_light", tuple(r * (a0 + a1) + u * (b0 + b1)), None, 0.7)


# ---------------------------------------------------------------- the planting bed
KINDS = {   # (height, spread of heights, tint, tuft tile, tuft size)
    "lavender": (0.26, 0.10, (0.70, 0.76, 0.26), "grass", (0.80, 0.46)),
    "heather": (0.16, 0.05, (0.46, 0.13, 0.17), "heather", (0.70, 0.34)),
    "nandina": (0.46, 0.14, (0.84, 0.30, 0.13), "spray", (0.86, 0.56)),
    "green": (0.36, 0.12, (0.36, 0.52, 0.22), "spray", (0.80, 0.50)),
    "purple": (0.22, 0.07, (0.52, 0.34, 0.60), "heather", (0.66, 0.40)),
}


def planting(g, bed, inside, u0, u1, v0, v1, floor, kind_at, seed=5, step=0.42):
    """Low planting in drifts: an undulating foliage surface (atlas "leaves", tinted per kind) with cut-out tufts
    breaking its outline. inside(u, v) limits it; kind_at(u, v) names the drift."""
    rnd = random.Random(seed)
    nu, nv = int(math.ceil((u1 - u0) / step)), int(math.ceil((v1 - v0) / step))
    H, K = {}, {}
    for i in range(nu + 1):
        for j in range(nv + 1):
            u, v = u0 + i * step, v0 + j * step
            k = kind_at(u, v)
            h, sp, _, _, _ = KINDS[k]
            ins = inside(u, v)
            H[i, j] = floor + (max(0.03, h + sp * 1.7 * noise.noise(Vector((u * 1.9, v * 1.9, seed)))) * min(1.0, ins / 0.32) if ins > 0 else -0.06)
            K[i, j] = k
    tx, ty, tw, th = T.RECTS["leaves"]
    for i in range(nu):
        for j in range(nv):
            cs = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            uv2 = [(u0 + a * step, v0 + b * step) for a, b in cs]
            if max(inside(*p) for p in uv2) <= 0:
                continue
            pts = [bed.p(p[0], p[1], H[c]) for p, c in zip(uv2, cs)]
            fu, fv = (i % 2) * 0.5, (j % 2) * 0.5
            uv = [lm_lib.lm_uv(T.SLOT, tx + tw * (fu + 0.5 * a), ty + th * (fv + 0.5 * b)) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            cols = []
            for c in cs:
                tint = KINDS[K[c]][2]
                m = min(1.0, 0.55 + 1.15 * max(0.0, H[c] - floor)) * rnd.uniform(0.92, 1.06)
                cols.append(tuple(min(1.0, 1.18 * m * t) for t in tint) + (1.0,))
            if kit_lib.dot(kit_lib.newell(pts), (0, 0, 1)) < 0:
                pts, uv, cols = pts[::-1], uv[::-1], cols[::-1]
            g._push([tuple(p) for p in pts], uv, cols, lm_lib.SLOT_M_LM, True)
            u, v = uv2[0][0] + step * rnd.random(), uv2[0][1] + step * rnd.random()
            if inside(u, v) < 0.12 or rnd.random() > 0.72:
                continue
            k = kind_at(u, v)
            _, _, tint, tile, (w, h) = KINDS[k]
            w, h = w * rnd.uniform(0.85, 1.2), h * rnd.uniform(0.85, 1.25)
            z = sum(H[c] for c in cs) / 4 - 0.10
            a0 = rnd.uniform(0, math.pi)
            sh = tuple(min(1.0, 1.25 * t * rnd.uniform(0.9, 1.1)) for t in tint)
            for q in range(2):
                a = a0 + q * math.pi / 2 + rnd.uniform(-0.2, 0.2)
                du, dv = math.cos(a) * w / 2, math.sin(a) * w / 2
                lean = rnd.uniform(-0.08, 0.08)
                b0, b1 = bed.p(u - du, v - dv, z), bed.p(u + du, v + dv, z)
                c1, c0 = bed.p(u + du + lean, v + dv + lean, z + h), bed.p(u - du + lean, v - dv + lean, z + h)
                T.pic(g, [b0, b1, c1, c0], tile, sh, True)
