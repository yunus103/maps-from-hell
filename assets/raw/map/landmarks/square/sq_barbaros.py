# The Barbaros Hayreddin Paşa Anıtı (1944, Ali Hadi Bara and Zühtü Müridoğlu) and the admiral's türbe (Mimar Sinan,
# 1541). Local frame: x to the statue's right, y the way it looks (over the Bosphorus), z up from the paving.
import math

from mathutils import Vector

import sq_parts as T
import sq_sculpt as S

TAU = T.TAU

STONE = (0.79, 0.785, 0.75)
ASH = ("ashlar", 3.3, STONE)
ASH_L = ("ashlar", 3.3, (0.88, 0.875, 0.84))
STEP = (0.84, 0.84, 0.81)
ZP = 0.68                       # top of the four steps
VERSE = (1.74, 5.58, 1.50)      # width, foot, height of the lettered field; make_atlas paints its ground to match
FIG = 1.92                      # the bronzes are twice life size


def tapered(g, plan, axis, k1, z0, z1, tops, mat, shades=None):
    """Pylon over a counter-clockwise plan: it shrinks towards `axis` (scale 1 at z0, k1 at z1); tops = the height of
    each corner's cut top. Texture runs along each face, courses level."""
    n = len(plan)

    def at(i, z):
        k = 1 - (1 - k1) * (z - z0) / (z1 - z0)
        return (axis[0] + (plan[i][0] - axis[0]) * k, axis[1] + (plan[i][1] - axis[1]) * k, z)
    for i in range(n):
        j = (i + 1) % n
        e = Vector((plan[j][0] - plan[i][0], plan[j][1] - plan[i][1], 0))
        L = e.length
        u = e / L
        pts = [at(i, z0), at(j, z0), at(j, tops[j]), at(i, tops[i])]
        uv = [((Vector(p) - Vector((plan[i][0], plan[i][1], 0))).dot(u) + 1.37 * i, p[2]) for p in pts]
        T.tex_poly(g, pts, uv, mat, (u.y, -u.x, 0), 1.0 if shades is None else shades[i], vcuts=[z0 + 1.0, z0 + 3.4, z1 - 3.0])
    top = [at(i, tops[i]) for i in range(n)]
    for a, b in zip(range(1, n - 1), range(2, n)):
        g.face([top[0], top[a], top[b]], "stone_light", (0, 0, 1), None, 0.98)


def hull_ring(k, n=12):
    """Plan of the pedestal's prow, scale k: straight stern line, a full round bow with a slight stem."""
    out = []
    for i in range(n + 1):
        a = -math.pi / 2 + math.pi * i / n
        x, y = math.sin(a), math.cos(a)
        y = y ** 0.82 * 0.955 + 0.045 * max(0.0, 1 - abs(x) / 0.35)
        out.append((2.05 * k * x, -0.7 + 3.35 * k * y))
    return out[::-1]             # counter-clockwise: from his right (+x) round the bow to his left


def monument():
    """-> (stone builder, bronze builder), local coordinates."""
    g = T.B(foot=1.6, under=(ZP + 3.0, ZP + 3.15), top=12.0)
    b = T.B(foot=0, top=1.0)
    # four broad steps, worn lighter at the nosing
    for k in range(4):
        q = k * 0.45
        x, y0, y1 = 6.6 - q, -5.2 + q, 6.6 - q
        z0, z1 = 0.17 * k, 0.17 * (k + 1)
        ring = [(-x, y0), (x, y0), (x, y1), (-x, y1)]
        for F, L in T.edges(ring):
            m = max(1, round(L / 2.6))
            for i in range(m):
                g.face([F.p(L * i / m, z0), F.p(L * (i + 1) / m, z0), F.p(L * (i + 1) / m, z1), F.p(L * i / m, z1)], "stone_light", tuple(F.n), None,
                       tuple(1.02 * c * (0.95 + 0.05 * ((i + k) % 2)) for c in STEP))
        inner = T.offset(ring, -0.45) if k < 3 else None
        if inner:
            for i in range(4):
                j = (i + 1) % 4
                g.face([(*ring[i], z1), (*ring[j], z1), (*inner[j], z1), (*inner[i], z1)], "stone_light", (0, 0, 1), None, tuple(1.28 * c for c in STEP))
        else:
            T.tex_poly(g, [(*p, z1) for p in ring], ring, ("ashlar", 5.2, tuple(1.25 * c for c in STEP)), (0, 0, 1))
    # the base block with its wings: battered walls, the reliefs sunk into its flanks
    X, Y0, Y1, H = 2.62, -3.75, -0.62, 3.0
    kt = 0.955
    ax = (0.0, (Y0 + Y1) / 2)
    block(g, b, X, Y0, Y1, H, kt)
    c = lambda x, y: (x * kt, ax[1] + (y - ax[1]) * kt)
    top = [c(-X, Y0), c(X, Y0), c(X, Y1), c(-X, Y1)]
    T.mould(g, top, [(0.0, ZP + H - 0.02), (0.16, ZP + H + 0.06), (0.18, ZP + H + 0.30), (0.0, ZP + H + 0.36)], "stone_light", shade=tuple(1.05 * q for q in STONE))
    T.flat(g, top, ZP + H + 0.34, "stone_light", STONE)
    # the ship's prow the bronzes stand on
    levels = [(0.0, 0.86), (0.9, 0.875), (1.9, 0.915), (2.7, 0.97), (3.10, 1.0)]
    arc = [0.0]
    r1 = hull_ring(1.0)
    for p, q in zip(r1, r1[1:]):
        arc.append(arc[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    for (za, ka), (zb, kb) in zip(levels, levels[1:]):
        A, B = hull_ring(ka), hull_ring(kb)
        for i in range(len(A) - 1):
            pts = [(*A[i], ZP + za), (*A[i + 1], ZP + za), (*B[i + 1], ZP + zb), (*B[i], ZP + zb)]
            uv = [(arc[i], za), (arc[i + 1], za), (arc[i + 1], zb), (arc[i], zb)]
            m = ((A[i][0] + A[i + 1][0]) / 2, (A[i][1] + A[i + 1][1]) / 2 + 0.7, -0.1)
            T.tex_poly(g, pts, uv, ASH, m, 1.0, smooth=True)
    R = hull_ring(1.0)
    T.mould(g, R, [(0.0, ZP + 3.08), (0.15, ZP + 3.18), (0.17, ZP + 3.46), (0.05, ZP + 3.54)], "stone_light", closed=False, shade=tuple(1.06 * q for q in STONE))
    lid = [(x, y, ZP + 3.54) for x, y in T.offset(R, 0.05, False)]
    g.face(lid, "stone_light", (0, 0, 1), None, tuple(1.1 * q for q in STONE))
    # the stele: a wedge with a sharp stem towards the figures between two lower slabs, everything battered
    zb0, axis = ZP + 3.3, (0.0, -2.75)
    tapered(g, [(0.0, -1.02), (-1.02, -1.85), (-1.02, -3.3), (1.02, -3.3), (1.02, -1.85)], axis, 0.66, zb0, ZP + 12.1,
            [ZP + 12.1, ZP + 11.75, ZP + 11.05, ZP + 11.05, ZP + 11.75], ASH, (0.96, 1.0, 1.0, 1.0, 0.92))
    for s in (-1, 1):
        plan = [(s * 1.00, -3.55), (s * 2.10, -3.55), (s * 2.10, -1.70), (s * 1.00, -1.70)]
        tp = [ZP + 10.35, ZP + 10.1, ZP + 10.65, ZP + 10.9]
        if s < 0:
            plan, tp = plan[::-1], tp[::-1]
        tapered(g, plan, axis, 0.66, zb0, ZP + 12.1, tp, ASH_L)
    # 1944, the sprig and the verses on the back of the stele, in the plane of its masonry
    w, zv, hv = VERSE
    back = lambda x, z: (x, axis[1] - 0.55 * (1 - 0.34 * (z - zb0) / (ZP + 12.1 - zb0)) - 0.025, z)
    T.pic(g, [back(-w / 2, zv), back(w / 2, zv), back(w / 2, zv + hv), back(-w / 2, zv + hv)], "inscription", STONE)
    # bronze plate under the figures, faceted like the prow
    plate = [(x * 0.80, -0.35 + (y + 0.35) * 0.80) for x, y in hull_ring(1.0, 6)]
    for z0, z1, o, k in ((ZP + 3.52, ZP + 3.58, 0.05, 0.9), (ZP + 3.58, ZP + 3.74, 0.0, 0.62), (ZP + 3.74, ZP + 3.82, 0.05, 1.0)):
        r = T.offset(plate, o)
        for F, L in T.edges(r):
            b.face([F.p(0, z0), F.p(L, z0), F.p(L, z1), F.p(0, z1)], "white", tuple(F.n), None, tuple(k * q for q in S.MAIN))
        b.face([(*p, z1) for p in r], "white", (0, 0, 1), None, tuple(1.05 * q for q in S.MAIN))
    zd = ZP + 3.815
    bronzes(b, zd)
    return g, b


def block(g, b, X, Y0, Y1, H, kt):
    """The pedestal's base block. Each battered wall is a frame strip round a sunk panel (0.12 m deep)."""
    ay = (Y0 + Y1) / 2
    at = lambda x, y, z: (x * (1 - (1 - kt) * z / H), ay + (y - ay) * (1 - (1 - kt) * z / H), ZP + z)
    walls = (((X, Y0), (X, Y1), "court"), ((-X, Y1), (-X, Y0), "fleet"), ((-X, Y0), (X, Y0), None), ((X, Y1), (-X, Y1), None))
    for (p, q, kind) in walls:
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        u = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        n = Vector((u[1], -u[0], 0))
        P = lambda a, z, o=0.0: tuple(Vector(at(p[0] + u[0] * a, p[1] + u[1] * a, z)) + n * o)

        def strip(a0, a1, z0, z1):
            T.tex_poly(g, [P(a0, z0), P(a1, z0), P(a1, z1), P(a0, z1)], [(a0 + 0.7, z0), (a1 + 0.7, z0), (a1 + 0.7, z1), (a0 + 0.7, z1)], ASH, tuple(n), 1.0,
                       vcuts=[z for z in (0.5, 2.0) if z0 < z < z1])
        if not kind:
            strip(0, L, 0, H)
            continue
        w, h = 2.30, 1.40
        a0, z0 = (L - w) / 2, 0.92
        a1, z1 = a0 + w, z0 + h
        strip(0, L, 0, z0)
        strip(0, L, z1, H)
        strip(0, a0, z0, z1)
        strip(a1, L, z0, z1)
        D = 0.12
        for (A, Z), (A2, Z2), m in (((a0, z0), (a1, z0), T.UP), ((a1, z0), (a1, z1), Vector((-u[0], -u[1], 0))), ((a1, z1), (a0, z1), -T.UP), ((a0, z1), (a0, z0), Vector((u[0], u[1], 0)))):
            g.face([P(A, Z), P(A2, Z2), P(A2, Z2, -D - 0.06), P(A, Z, -D - 0.06)], "stone_light", tuple(m), None, tuple(0.62 * c for c in STONE))
        cast = S.relief_court().cast(0.0115, 1700, 1) if kind == "court" else S.relief_fleet().cast(0.0125, 1320, 1)
        am = (a0 + a1) / 2
        S.pour(b, cast, lambda v: P(am + v.x, z0 + v.z, -D + v.y), lambda d: Vector((u[0] * d.x, u[1] * d.x, d.z)) + n * d.y, 0.25, keep=lambda c: c.y > -0.03, flip=True)


def bronzes(b, zd):
    """The admiral between two levents, the banner sweeping back from its pole to the stele."""
    def stand(parts, x, y, rot, k):
        c, s = math.cos(rot), math.sin(rot)
        for clay, voxel, tris in parts:
            S.pour(b, clay.cast(voxel, tris), lambda v: (x + k * (v.x * c - v.y * s), y + k * (v.x * s + v.y * c), zd + k * v.z),
                   lambda d: Vector((d.x * c - d.y * s, d.x * s + d.y * c, d.z)), 0.45, dark=clay.dark)
    stand(S.barbaros_figure(), 0.0, 1.05, 0.0, FIG)
    stand(S.levent_sword(), 1.18, 0.22, -0.12, FIG)
    stand(S.levent_knife(), -1.28, 0.50, 0.06, FIG)
    # banner: the pole leans out over the admiral, one wide cloth falls from it in slanting folds to the stele
    a, t = Vector((0.50, -0.18, 0.0)), Vector((0.32, 0.50, 5.05))
    c = S.Clay()
    c.limb(a, t, 0.045, 0.035)
    c.ball(t + Vector((0, 0.01, 0.08)), 0.085)
    c.limb(t + Vector((0, 0.01, 0.12)), t + Vector((0, 0.03, 0.34)), 0.035, 0.012)
    top, foot = t.lerp(a, 0.05), t.lerp(a, 0.70)
    end_t, end_b = Vector((0.05, -1.06, 2.95)), Vector((0.24, -1.02, 1.42))
    rings = []
    na, nb = 18, 22
    for i in range(na + 1):
        f = i / na
        hi, lo = top.lerp(end_t, f), foot.lerp(end_b, f)
        row = []
        for j in range(nb + 1):
            h = j / nb
            p = hi.lerp(lo, h)
            p.z -= (0.34 * (1 - h) + 0.20 * h) * math.sin(math.pi * f) * (0.8 + 0.2 * math.cos(4 * math.pi * h))
            p.x += (0.04 + 0.15 * f ** 0.6) * min(1.0, 5 * h) * math.sin(4.5 * TAU * h ** 0.85 + 0.9 * f) + 0.10 * math.sin(math.pi * f)
            row.append(p)
        rings.append([p + Vector((0.05, 0, 0)) for p in row] + [p - Vector((0.05, 0, 0)) for p in reversed(row)])
    c.loft(rings)
    S.pour(b, c.cast(0.026, 760, 2), lambda v: (v.x, v.y, zd + v.z), lambda d: d, 0.5)


# ---------------------------------------------------------------- the türbe
TW = ("ashlar", 3.0, (0.86, 0.80, 0.70))
MARBLE = (0.92, 0.91, 0.87)
LEAD = (0.80, 0.86, 0.92)


def turbe():
    """Octagon of cut stone, two rows of windows, two leaded cornices, the low lead dome, the arched porch (+y)."""
    g = T.B(foot=1.5, under=(6.45, 5.2), top=9.0, tints={"white": MARBLE, "stone_light": (0.88, 0.83, 0.74), "wood_mid": (0.85, 0.8, 0.8)})
    cy = -0.6
    ring = T.octagon(0, cy, 3.62)
    T.mould(g, ring, [(0.24, -0.1), (0.24, 0.42), (0.12, 0.56), (0.0, 0.62)], "stone_light")
    img = lambda name: lambda g_, F, op, o: T.img(g_, F, name, op.a, op.z0, op.w, op.top - op.z0, o)
    for i, (F, L) in enumerate(T.edges(ring)):
        m = L / 2
        front = F.n.y > 0.9
        up = T.Op(m, 0.86, 4.30, 5.32, 0.72, "pointed", 6, img("grille"))
        lo = T.Op(m, 1.12, 0.62, 2.75, 0.62, "pointed", 6, T.dark("wood_mid", 0.0)) if front else T.Op(m, 0.92, 1.35, 2.80, 0, back=img("iron_win"))
        if front:
            lo.back = lambda g_, F_, op, o: door(g_, F_, op, o)
        T.wall_open(g, F, 0, L, 0.6, 4.12, 0.0, [lo], TW, 0.30, "white", 0.72)
        T.wall_open(g, F, 0, L, 4.12, 6.45, 0.0, [up], TW, 0.26, "white", 0.7)
        fr = lambda a0, a1, z0, z1, o1, sw="white", k=1.0: T.obox(g, F, a0, a1, z0, z1, 0.0, o1, sw, skip=("back",), shade=k)
        if not front:      # marble jambs, the blind pointed arch with its white tympanum, the stepped frame round both
            fr(m - 0.60, m - 0.46, 1.22, 2.94, 0.07)
            fr(m + 0.46, m + 0.60, 1.22, 2.94, 0.07)
            fr(m - 0.46, m + 0.46, 2.80, 2.94, 0.07)
            fr(m - 0.66, m + 0.66, 1.21, 1.35, 0.13)
            ty = T.Op(m, 1.06, 2.98, 3.0, 0.72, "pointed", 6)
            T.fill(g, F, ty, 0.035, "white", 0.92)
            T.arch_ring(g, F, ty, 0.12, 0.0, 0.08, "stone_light", 1.05, legs=False, inner=False)
        for a in (m - 0.86, m + 0.76):
            fr(a, a + 0.10, 0.95, 3.92, 0.06, "stone_light")
        fr(m - 0.86, m + 0.86, 3.92, 4.02, 0.06, "stone_light")
        for a in (m - 0.66, m + 0.57):
            fr(a, a + 0.09, 4.16, 6.13, 0.05, "stone_light")
        fr(m - 0.66, m + 0.66, 6.13, 6.22, 0.05, "stone_light")
    # cornice, set-back drum, second cornice: cut stone with a dark lead edge
    T.mould(g, ring, [(0.0, 6.40), (0.16, 6.55), (0.34, 6.66), (0.34, 6.76)], "stone_light")
    T.mould(g, ring, [(0.34, 6.76), (0.42, 6.77), (0.42, 6.88), (-0.50, 7.02)], "metal", shades=(1.0, 1.05, 1.9))
    drum = T.offset(ring, -0.42)
    for F, L in T.edges(drum):
        T.rect(g, F, 0, L, 6.98, 7.52, 0.0, TW)
    T.mould(g, drum, [(0.0, 7.48), (0.20, 7.60), (0.20, 7.68)], "stone_light")
    T.mould(g, drum, [(0.20, 7.68), (0.27, 7.69), (0.27, 7.78), (-0.45, 7.90)], "metal", shades=(1.0, 1.05, 1.9))
    top = T.lead_dome(g, 0, cy, 7.84, 2.86, 1.75, 20, 5, LEAD, a0=math.pi / 20, p=1.12)
    T.alem(g, 0, cy, top - 0.06, 0.42, seg=6)
    porch(g, max(y for x, y in ring))
    return g


def door(g, F, op, o):
    """Carved two-leaf timber door under the inscription."""
    T.fill(g, F, op, o - 0.02, "white", 0.55, 0.08)
    T.obox(g, F, op.a - 0.50, op.a + 0.50, 0.62, 2.62, o, o + 0.06, "wood_mid", skip=("back", "bottom"))
    for s in (-1, 1):
        for z0, z1 in ((0.76, 1.30), (1.42, 1.96), (2.08, 2.50)):
            T.obox(g, F, op.a + s * 0.25 - 0.19, op.a + s * 0.25 + 0.19, z0, z1, o + 0.06, o + 0.085, "wood_dark", skip=("back",), shade=1.25)
    T.obox(g, F, op.a - 0.02, op.a + 0.02, 0.62, 2.62, o + 0.06, o + 0.10, "wood_dark", skip=("back",))


def porch(g, yw):
    """Porch: a great pointed arch in front, one on each side, carried by two marble columns with bronze rings."""
    x, y1 = 1.95, yw + 2.35
    zs, z1 = 2.95, 5.05
    T.slab(g, [(-x - 0.1, yw - 0.05), (x + 0.1, yw - 0.05), (x + 0.1, y1 + 0.1), (-x - 0.1, y1 + 0.1)], -0.05, 0.60, "stone_light", shade=1.0)
    for k in range(3):      # steps up to it
        T.bx(g, -0.95, 0.95, y1 + 0.1, y1 + 0.1 + 0.32 * (3 - k), 0.15 * k, 0.15 * (k + 1), "stone_light", 1.05)
    t = 0.42
    front = T.Fr((x, y1, 0), (-1, 0, 0))
    sides = [T.Fr((x, yw, 0), (0, 1, 0)), T.Fr((-x, y1, 0), (0, -1, 0))]
    for F, L in ((front, 2 * x), (sides[0], y1 - yw), (sides[1], y1 - yw)):
        w = L - 2 * t * (0.95 if F is front else 0.75)
        a = L / 2 + (0.0 if F is front else (-0.07 if F is sides[0] else 0.07))
        op = T.Op(a, w, zs, zs, min(1.55, w * 0.62), "pointed", 8)
        T.wall_open(g, F, 0, L, zs, z1, 0.0, [op], TW, t, "stone_light", 0.72)
        G2 = T.Fr(F.p(L, 0, -t), tuple(-F.u))         # the inner face of the wall
        T.wall_open(g, G2, 0, L, zs, z1, 0.0, [T.Op(L - a, w, zs, zs, op.rise, "pointed", 8)], ("ashlar", 3.0, (0.52, 0.49, 0.45)), 0.01, "stone_light", 0.6)
        T.arch_ring(g, F, op, 0.24, 0.0, 0.035, "white", 0.98, legs=False, inner=False)
        for a0, a1 in ((0.0, a - w / 2), (a + w / 2, L)):      # undersides of the piers
            g.face([F.p(a0, zs, 0), F.p(a1, zs, 0), F.p(a1, zs, -t), F.p(a0, zs, -t)], "stone_light", (0, 0, -1), None, 0.6)
    g.face([(-x, yw, z1 - 0.02), (x, yw, z1 - 0.02), (x, y1, z1 - 0.02), (-x, y1, z1 - 0.02)], "white", (0, 0, -1), None, (0.13, 0.17, 0.30))
    for s in (-1, 1):
        cx, cy = s * (x - 0.22), y1 - 0.22
        T.lathe(g, cx, cy, [(0.27, 0.60), (0.27, 0.72), (0.19, 0.84)], 8, "white")
        T.lathe(g, cx, cy, [(0.20, 0.84), (0.20, 0.94)], 8, "rust")
        T.lathe(g, cx, cy, [(0.18, 0.94), (0.16, 2.40)], 8, "white")
        T.lathe(g, cx, cy, [(0.19, 2.40), (0.19, 2.50)], 8, "rust")
        T.lathe(g, cx, cy, [(0.17, 2.50), (0.30, 2.86)], 8, "white", False)
        T.bx(g, cx - 0.31, cx + 0.31, cy - 0.31, cy + 0.31, 2.86, zs + 0.01, "white", skip=())
        T.bx(g, s * (x - 0.22) - 0.2, s * (x - 0.22) + 0.2, yw - 0.1, yw + 0.18, 0.60, zs, "white", 0.95, skip=("bottom",))
    ring = [(-x, yw - 0.1), (x, yw - 0.1), (x, y1), (-x, y1)]
    T.mould(g, ring, [(0.0, z1 - 0.04), (0.20, z1 + 0.10), (0.20, z1 + 0.18)], "stone_light")
    T.mould(g, ring, [(0.20, z1 + 0.18), (0.27, z1 + 0.19), (0.27, z1 + 0.28)], "metal")
    r = T.offset(ring, 0.27)
    ym = (r[0][1] + r[2][1]) / 2
    apex = [(-0.35, ym, z1 + 0.62), (0.35, ym, z1 + 0.62)]
    P = [(*p, z1 + 0.28) for p in r]
    for q in ([P[0], P[1], apex[1], apex[0]], [P[1], P[2], apex[1]], [P[2], P[3], apex[0], apex[1]], [P[3], P[0], apex[0]]):
        T.lead_roof(g, q, LEAD, (0, 0, 1))
    F = T.Fr((0.8, yw + 0.02, 0), (-1, 0, 0))
    T.img(g, F, "kitabe", 0.8, 3.52, 1.30, 0.40, 0.03)
