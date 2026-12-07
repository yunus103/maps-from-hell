# 3D pieces of the far view (peninsula, Galata hill, near Asian shore, mosques, bridge) built on skyline_kit.M3.
# All coordinates here are "view coordinates": x = right, y = depth away from the viewer (world +X), z = up,
# which is M3.frame(0, 0, x, y, yaw) with local x/y as given. Local frames for buildings: x along the coast, y inland.
import math, random
from skyline_kit import (M3, Layer, rgb, mix, clamp01, smooth, HAZE, WARM, COOL, LIGHT, hexrgb, window3d, cypress3d, pine3d, broadleaf3d,
                         boat3d, hull_palette, hill_strip, make_hill)

FAC = [0xf2c14e, 0xe8887a, 0xf0e0b8, 0x8fd0a6, 0xe99a5b, 0x86c2ea, 0xf4eee0, 0xd96f5a, 0xf3a65a, 0xe8b4c8, 0xf0e8d6]
ROOF = [0xc4552f, 0xd2683a, 0xb04a2c, 0xa8432a, 0x8a5a44, 0xd2683a, 0x7d8a94]
LEAD = 0x6683ad
STONE = 0xe8dcc0
GOLD = 0xe3b845


class Curve:
    def __init__(s, pts):
        s.p = pts
        s.cum = [0.0]
        for i in range(len(pts) - 1):
            s.cum.append(s.cum[-1] + math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
        s.L = s.cum[-1]

    def at(s, u):
        u = max(0.0, min(s.L, u))
        i = 0
        while i < len(s.p) - 2 and s.cum[i + 1] < u:
            i += 1
        seg = s.cum[i + 1] - s.cum[i] or 1.0
        t = (u - s.cum[i]) / seg
        a, b = s.p[i], s.p[i + 1]
        tx, ty = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), (tx, ty)

    def world(s, u, v):
        (x, y), (tx, ty) = s.at(u)
        return x - ty * v, y + tx * v, math.atan2(ty, tx)


class Land:
    """Coast-following terrain: u along the coast, v inland. `pads` flatten ground under landmarks."""

    def __init__(s, curve, vmax, base):
        s.c, s.vmax, s.base, s.pads = curve, vmax, base, []

    def add_pad(s, u, v, rad):
        s.pads.append((u, v, rad, min(s.base(u, v), s.base(u, v - rad * 0.7), s.base(u - rad * 0.5, v), s.base(u + rad * 0.5, v)) + 0.6))

    def h(s, u, v):
        z = s.base(u, v)
        for pu, pv, rad, pz in s.pads:
            t = smooth(rad * 1.7, rad, math.hypot(u - pu, v - pv))
            z += (pz - z) * t
        return z

    def build(s, m, color, du=26.0, vstep=26.0):
        nu = max(2, int(s.c.L / du))
        rows = []
        for i in range(nu + 1):
            u = s.c.L * i / nu
            vm = max(s.vmax(u), 4.0)
            nv = max(3, int(vm / vstep))
            row = []
            for j in range(nv + 1):
                v = -6 + (vm + 6) * j / nv
                x, y, _ = s.c.world(u, v)
                z = s.h(u, v) if v >= 0 else -0.8 + 1.8 * (v + 6) / 6
                row.append((x, y, z, color(u, v, z)))
            rows.append(row)
        m.frame(0, 0)
        for i in range(nu):
            a, b = rows[i], rows[i + 1]
            n = min(len(a), len(b)) - 1
            for j in range(n):
                # map j by fraction so rows of different length still connect
                ja0, ja1 = j * (len(a) - 1) // n, (j + 1) * (len(a) - 1) // n
                jb0, jb1 = j * (len(b) - 1) // n, (j + 1) * (len(b) - 1) // n
                p = [a[ja0], b[jb0], b[jb1], a[ja1]]
                e1 = [p[1][i] - p[0][i] for i in range(3)]
                e2 = [p[3][i] - p[0][i] for i in range(3)]
                nx, ny, nz = e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]
                ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                lam = max(0.0, (nx * 0.47 + ny * -0.68 + nz * 0.56) / ln)
                m.face([(q[0], q[1], q[2]) for q in p], [q[3] for q in p], 0.8 + 0.3 * lam)


def terrain_color(u, v, z):
    if v < 2.5:
        return 0xc9b98c
    k = 0.5 + 0.5 * math.sin(u * 0.021) * math.sin(v * 0.033 + 1.1)
    orchard = 0.5 + 0.5 * math.sin(u * 0.045 + 2.0) * math.sin(v * 0.05)
    garden = 0.5 + 0.5 * math.sin(u * 0.09 + v * 0.07)
    lowc = mix(hexrgb(0x2c6a36), hexrgb(0x467f3e), k)
    midc = mix(hexrgb(0x5a8a42), hexrgb(0x7a9a4a), k)
    topc = mix(hexrgb(0x8c9a56), hexrgb(0xa89a62), k)
    c = mix(lowc, midc, smooth(4, 26, z))
    c = mix(c, topc, smooth(34, 66, z))
    c = mix(c, hexrgb(0x244f2c), 0.4 * clamp01(orchard * 1.4 - 0.4))
    return mix(c, hexrgb(0x8e8a52), 0.25 * clamp01(garden * 1.6 - 0.9))


ROOF = [0xc4552f, 0xd2683a, 0xb04a2c, 0xa8432a, 0x8a5a44, 0xd2683a, 0x7d8a94]
LEAD = 0x6683ad
STONE = 0xe8dcc0
GOLD = 0xe3b845


class Curve:
    def __init__(s, pts):
        s.p = pts
        s.cum = [0.0]
        for i in range(len(pts) - 1):
            s.cum.append(s.cum[-1] + math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]))
        s.L = s.cum[-1]

    def at(s, u):
        u = max(0.0, min(s.L, u))
        i = 0
        while i < len(s.p) - 2 and s.cum[i + 1] < u:
            i += 1
        seg = s.cum[i + 1] - s.cum[i] or 1.0
        t = (u - s.cum[i]) / seg
        a, b = s.p[i], s.p[i + 1]
        tx, ty = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), (tx, ty)

    def world(s, u, v):
        (x, y), (tx, ty) = s.at(u)
        return x - ty * v, y + tx * v, math.atan2(ty, tx)


class Land:
    """Coast-following terrain: u along the coast, v inland. `pads` flatten ground under landmarks."""

    def __init__(s, curve, vmax, base):
        s.c, s.vmax, s.base, s.pads = curve, vmax, base, []

    def add_pad(s, u, v, rad):
        s.pads.append((u, v, rad, min(s.base(u, v), s.base(u, v - rad * 0.7), s.base(u - rad * 0.5, v), s.base(u + rad * 0.5, v)) + 0.6))

    def h(s, u, v):
        z = s.base(u, v)
        for pu, pv, rad, pz in s.pads:
            t = smooth(rad * 1.7, rad, math.hypot(u - pu, v - pv))
            z += (pz - z) * t
        return z

    def build(s, m, color, du=26.0, vstep=26.0):
        nu = max(2, int(s.c.L / du))
        rows = []
        for i in range(nu + 1):
            u = s.c.L * i / nu
            vm = max(s.vmax(u), 4.0)
            nv = max(3, int(vm / vstep))
            row = []
            for j in range(nv + 1):
                v = -6 + (vm + 6) * j / nv
                x, y, _ = s.c.world(u, v)
                z = s.h(u, v) if v >= 0 else -0.8 + 1.8 * (v + 6) / 6
                row.append((x, y, z, color(u, v, z)))
            rows.append(row)
        m.frame(0, 0)
        for i in range(nu):
            a, b = rows[i], rows[i + 1]
            n = min(len(a), len(b)) - 1
            for j in range(n):
                # map j by fraction so rows of different length still connect
                ja0, ja1 = j * (len(a) - 1) // n, (j + 1) * (len(a) - 1) // n
                jb0, jb1 = j * (len(b) - 1) // n, (j + 1) * (len(b) - 1) // n
                p = [a[ja0], b[jb0], b[jb1], a[ja1]]
                e1 = [p[1][i] - p[0][i] for i in range(3)]
                e2 = [p[3][i] - p[0][i] for i in range(3)]
                nx, ny, nz = e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]
                ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                lam = max(0.0, (nx * 0.47 + ny * -0.68 + nz * 0.56) / ln)
                m.face([(q[0], q[1], q[2]) for q in p], [q[3] for q in p], 0.8 + 0.3 * lam)


def terrain_color(u, v, z):
    if v < 2.5:
        return 0xc9b98c
    k = 0.5 + 0.5 * math.sin(u * 0.021) * math.sin(v * 0.033 + 1.1)
    orchard = 0.5 + 0.5 * math.sin(u * 0.045 + 2.0) * math.sin(v * 0.05)
    lowc = mix(hexrgb(0x3d8a42), hexrgb(0x5fae4c), k)
    midc = mix(hexrgb(0x8cc055), hexrgb(0xb2c85c), k)
    topc = mix(hexrgb(0xcfd070), hexrgb(0xe0bd72), k)
    c = mix(lowc, midc, smooth(4, 26, z))
    c = mix(c, topc, smooth(30, 62, z))
    return mix(c, hexrgb(0x2f7a40), 0.35 * clamp01(orchard * 1.4 - 0.5))


ROOF = [0xb85a38, 0xa04a34, 0x8a3f30, 0x8a5a44, 0x6b5a50, 0x7d8a94, 0x5f6b78, 0xb8895a, 0x9a7a58, 0xa8543a, 0x7a4a3a, 0xc07448]


def house3d(m, lt, hx, hy, yaw, zg, w, d, h, rng, dist):
    """Readable mass: steep hip/gable roof with overhang, floor ledges, painted window strips, chimney/dormer."""
    facade, roofc = rng.choice(FAC), rng.choice(ROOF)
    roofc = mix(rgb(roofc), (1, 1, 1), rng.uniform(-0.05, 0.12))
    SC = 1.55
    m.frame(0, 0, hx, hy, yaw, SC, zg)
    lt.frame(0, 0, hx, hy, yaw, SC, zg)
    floors = max(1, int(h // 3.6))
    fh = h / floors
    m.box(0, 0, w, d, -4.0, h, facade, top=False)
    ledge = mix(rgb(facade), (1, 1, 1), 0.45)
    for fl in range(floors):
        zb = fl * fh
        if fl > 0:
            m.box(0, 0, w + 0.7, d + 0.7, zb - 0.15, zb + 0.15, ledge)  # relief band between floors
        n = 2 if w < 13 else 3
        for i in range(n):
            cx = -w / 2 + w * (i + 0.5) / n
            m.fq(cx, -d / 2 - 0.04, 1.5, zb + fh * 0.26, zb + fh * 0.86, 0xf2ead8)
            m.fq(cx, -d / 2 - 0.09, 1.0, zb + fh * 0.32, zb + fh * 0.8, 0x353a42, 0x6a726f)
            m.fq(cx, -d / 2 - 0.12, 0.12, zb + fh * 0.32, zb + fh * 0.8, 0xf2ead8)
            if rng.random() < 0.22:
                lt.fq(cx, -d / 2 - 0.18, 0.95, zb + fh * 0.34, zb + fh * 0.78, LIGHT)
    kind = rng.random()
    zt = h
    if kind < 0.5:
        ry = rng.random() < 0.3
        rh = (w if ry else d) * rng.uniform(0.4, 0.6)
        m.gable(0, 0, w + 1.1, d + 1.1, zt, rh, roofc, along_y=ry)
        if not ry and rng.random() < 0.35:
            dxo = rng.uniform(-w * 0.25, w * 0.25)
            yd = -d * 0.2
            cz = zt + rh * (1 - abs(yd) / ((d + 1.8) / 2))
            m.box(dxo, yd - 0.4, 2.2, 1.6, cz - 0.6, cz + 1.8, facade, top=False)
            m.gable(dxo, yd - 0.4, 2.8, 2.2, cz + 1.8, 1.2, roofc)
            m.fq(dxo, yd - 1.25, 1.0, cz + 0.2, cz + 1.5, 0x353a42, 0x6a726f)
        ch = zt + rh * 0.6
    else:
        rh = (d + 1.2) * rng.uniform(0.34, 0.5)
        m.frustum(0, 0, w + 1.2, d + 1.2, max(1.0, w - d), 1.0, zt, zt + rh, roofc)
        ch = zt + rh * 0.55
    if rng.random() < 0.4:
        m.box(w * rng.uniform(-0.3, 0.3), d * 0.12, 1.2, 1.2, ch, ch + 2.8, 0x9b8272)


def city(m, lt, land, rng, u0, u1, v0, v1, keep, dens=1.0, per=(3, 6), step_u=(40, 58), step_v=(30, 44), dens_v=None):
    placed = []
    u = u0
    while u < u1:
        v = v0 + rng.uniform(0, 12)
        while v < min(v1, land.vmax(u) - 8):
            p = dens * (dens_v(v) if dens_v else 1.0)
            if rng.random() < p:
                for _ in range(rng.randint(*per)):
                    uu, vv = u + rng.uniform(-18, 18), v + rng.uniform(-13, 13)
                    if vv < 3.5 or vv > land.vmax(uu) - 6 or uu < 0 or uu > land.c.L:
                        continue
                    if any(math.hypot(uu - ku, vv - kv) < kr for ku, kv, kr in keep):
                        continue
                    x, y, yaw = land.c.world(uu, vv)
                    w, d = rng.uniform(10, 17), rng.uniform(8, 12)
                    h = rng.choice([7, 8, 9.5, 11, 12.5, 14.5])
                    house3d(m, lt, x, y, yaw + rng.uniform(-0.28, 0.28), land.h(uu, vv), w, d, h, rng, math.hypot(x, y))
                    placed.append((uu, vv))
            v += rng.uniform(*step_v)
        u += rng.uniform(*step_u)
    return placed


def tree3d(m, rng, x, y, h):
    r = rng.random()
    if r < 0.42:
        broadleaf3d(m, x, y, h, 0.0)
    elif r < 0.78:
        cypress3d(m, x, y, h * 1.1, 0.0)
    else:
        pine3d(m, x, y, h * 0.9, 0.0)


def trees(m, land, rng, placed, u0, u1, n, keep, vmin=6):
    m.frame(0, 0)
    for _ in range(n):
        u, v = rng.uniform(u0, u1), rng.uniform(vmin, max(vmin + 1, land.vmax(rng.uniform(u0, u1)) - 8))
        if v > land.vmax(u) - 6 or any(math.hypot(u - a, v - b) < 9 for a, b in placed):
            continue
        if any(math.hypot(u - ku, v - kv) < kr for ku, kv, kr in keep):
            continue
        x, y, yaw = land.c.world(u, v)
        m.frame(0, 0, x, y, yaw, 1.6, land.h(u, v) - 0.8)
        for _ in range(rng.randint(1, 2)):
            ox, oy = rng.uniform(-4, 4), rng.uniform(-4, 4)
            h = rng.uniform(9, 17)
            tree3d(m, rng, ox, oy, h)


# ------------------------------------------------------------------ mosques (frame set by the caller; z = ground)
def minaret3d(m, x, y, z, h, r, nb, stone=0xfaf3e2, cap=LEAD):
    r = r * 0.7  # slim but still readable at gameplay distance
    m.box(x, y, r * 3.0, r * 3.0, z - 10, z + h * 0.1, 0xeadfc6, top=False)
    fr = {1: [0.74], 2: [0.66, 0.85], 3: [0.6, 0.78, 0.9]}[nb]
    zc, rc = z + h * 0.1, r * 1.15
    rs = r * 2.7
    for i, f in enumerate(fr):
        zb = z + h * f
        rt = r * (1.0 - 0.28 * (i + 1) / nb)
        m.cyl(x, y, rc, rt, zc, zb, 12, stone)
        m.cyl(x, y, rt * 1.1, rs * 0.9, zb, zb + 0.8, 12, 0xd8ccb0)
        m.cyl(x, y, rs, rs, zb + 0.8, zb + 1.0, 12, 0xf0e6d0)
        m.cyl(x, y, rs * 0.96, rs * 0.96, zb + 1.0, zb + 1.9, 12, 0xfdf8ec, alt=0xd5c9ab, cap=False)
        zc, rc = zb + 1.9, rt * 0.85
    ztop = max(z + h * (0.86 if nb > 1 else 0.84), zc + 1.0)
    m.cyl(x, y, rc, rc * 0.85, zc, ztop, 12, stone)
    m.cyl(x, y, rc * 1.25, 0.0, ztop, ztop + h * 0.16, 12, cap, mix(rgb(cap), WARM, 0.35))
    zf = ztop + h * 0.16
    m.cyl(x, y, 0.2, 0.1, zf, zf + 3.6, 6, 0xf0c040, 0xffe080, cap=False)
    m.dome(x, y, zf + 3.0, 0.75, 0.75, 0.9, 8, 3, 0xf0c040, 0xffe080)
    m.cyl(x, y, 0.1, 0.0, zf + 3.8, zf + 5.4, 4, 0xf0c040, cap=False)


def domed(m, x, y, z, R, rz, drum, color=LEAD, seg=12, windows=True, stone=STONE, finial=True):
    seg = max(seg, 16) if R > 6 else 10
    m.cyl(x, y, R * 0.98, R * 0.98, z, z + drum, seg + 8, stone, alt=0x46566b if windows else None)
    m.dome(x, y, z + drum, R, R, rz, seg, 5 if R > 6 else 3, color)
    if finial:
        m.cyl(x, y, 0.35, 0.1, z + drum + rz * 0.97, z + drum + rz * 0.97 + R * 0.34, 4, GOLD, cap=False)


def semi(m, x, y, z, R, rz, face, color=LEAD):
    a0 = {"+x": -math.pi / 2, "-x": math.pi / 2, "+y": 0.0, "-y": math.pi}[face]
    m.dome(x, y, z, R, R, rz, 12, 4, color, a0=a0, a1=a0 + math.pi)


LT = [None]  # night-light mesh; arches glow warm on a random subset
RNG = random.Random(99)


def arches(m, y, x0, x1, z, step, w=2.2, h=4.2, c=0x2c3a4e):
    n = max(1, int((x1 - x0) / step))
    lt = LT[0]
    if lt is not None:
        lt.frame(m.th, m.r, m.dx, m.dy, m.yaw, m.sc, m.zo)
    for i in range(n):
        cx = x0 + (x1 - x0) * (i + 0.5) / n
        m.fq(cx, y, w, z, z + h, c, mix(rgb(c), (0.5, 0.55, 0.65), 0.4))
        if lt is not None and RNG.random() < 0.35:
            lt.fq(cx, y - 0.1, w * 0.8, z + 0.3, z + h - 0.3, LIGHT)


def side_arches(m, x, sgn, y0, y1, z, step, w=2.2, h=4.2, c=0x2c3a4e):
    """arches() for a wall on the plane x facing sgn * x: the blank side walls read as slabs from an angle."""
    n = max(1, int((y1 - y0) / step))
    c0, c1 = rgb(c), mix(rgb(c), (0.5, 0.55, 0.65), 0.4)
    for i in range(n):
        cy = y0 + (y1 - y0) * (i + 0.5) / n
        a, b = (cy - w / 2, cy + w / 2) if sgn > 0 else (cy + w / 2, cy - w / 2)
        m.face([(x, a, z), (x, b, z), (x, b, z + h), (x, a, z + h)], [c0, c0, c1, c1])


def sides(m, hw, hd, z, rows, step=6.5):
    """Arch rows on both side walls (x = +-hw) of a hall reaching y = -hd .. hd."""
    for sgn in (-1, 1):
        for zz, h in rows:
            side_arches(m, sgn * (hw + 0.05), sgn, -hd + 4, hd - 4, z + zz, step, 2.0, h)


def court(m, cx, cy, z, w, d, wh=7.0, spacing=8.0, stone=0xe0d4b6, lead=LEAD):
    t = 2.6
    m.box(cx, cy - d / 2, w, t, z - 40, z + wh, stone)
    m.box(cx, cy + d / 2, w, t, z - 40, z + wh, stone)
    for sx in (-1, 1):
        m.box(cx + sx * w / 2, cy, t, d, z - 40, z + wh, stone)
    arches(m, cy - d / 2 - t / 2 - 0.05, cx - w / 2 + 3, cx + w / 2 - 3, z + 0.6, 6.0)
    for sgn in (-1, 1):   # side walls of the forecourt arcade too
        side_arches(m, cx + sgn * (w / 2 + t / 2 + 0.05), sgn, cy - d / 2 + 3, cy + d / 2 - 3, z + 0.6, 6.0)
    for yy in (cy - d / 2, cy + d / 2):
        for i in range(int(w / spacing)):
            m.dome(cx - w / 2 + spacing * (i + 0.5) + (w - int(w / spacing) * spacing) / 2, yy, z + wh, 2.5, 2.5, 2.2, 8, 3, lead)
    for sx in (-1, 1):
        for i in range(int(d / spacing) - 1):
            m.dome(cx + sx * w / 2, cy - d / 2 + spacing * (i + 1), z + wh, 2.5, 2.5, 2.2, 6, 2, lead)


def suleymaniye(m, z):
    H, hw, hd = 20, 31, 25
    m.box(0, 0, 62, 50, z - 18, z + H, STONE)
    arches(m, -hd - 0.05, -hw + 4, hw - 4, z + 3.5, 6.5, 2.0, 5.0)
    arches(m, -hd - 0.05, -hw + 4, hw - 4, z + 11.5, 6.5, 2.0, 4.2)
    sides(m, hw, hd, z, ((3.5, 5.0), (11.5, 4.2)))
    m.box(0, 0, 63, 51, z + H, z + H + 1.0, 0xf3ead4)
    domed(m, 0, 0, z + H + 1, 13.5, 16, 8, seg=14)
    for sx, f in ((1, "+x"), (-1, "-x")):
        semi(m, sx * 10.5, 0, z + H + 1, 11, 10.5, f)
        semi(m, sx * 20.5, 0, z + H + 1, 6.8, 6.3, f)
        for sy in (-1, 1):
            m.cyl(sx * 24.5, sy * 19, 3.4, 3.4, z + H + 1, z + H + 3.2, 8, STONE, alt=0x46566b)
            m.dome(sx * 24.5, sy * 19, z + H + 3.2, 3.6, 3.6, 3.8, 8, 2, LEAD)
    semi(m, 0, -14, z + H + 1, 9, 8, "-y")
    court(m, 0, -hd - 19, z, 62, 34)
    for sx in (-1, 1):
        minaret3d(m, sx * 31, -hd - 36, z, 86 if sx > 0 else 70, 2.3, 3)


def blue(m, z):
    H = 17
    m.box(0, 0, 48, 48, z - 18, z + H, 0xe6e3da)
    arches(m, -24.05, -20, 20, z + 3.2, 6.0, 2.0, 5.0)
    arches(m, -24.05, -20, 20, z + 10.5, 6.0, 2.0, 4.0)
    sides(m, 24, 24, z, ((3.2, 5.0), (10.5, 4.0)), 6.0)
    m.box(0, 0, 49, 49, z + H, z + H + 0.9, 0xf3ead4)
    domed(m, 0, 0, z + H + 0.9, 12.5, 14, 6.5, seg=14, stone=0xe6e3da)
    for sx, f in ((1, "+x"), (-1, "-x")):
        semi(m, sx * 7.5, 0, z + H + 0.9, 9.2, 8.8, f)
        semi(m, sx * 15.5, 0, z + H + 0.9, 5.4, 5.0, f)
    semi(m, 0, -7.5, z + H + 0.9, 9.2, 8.8, "-y")
    semi(m, 0, -15.5, z + H + 0.9, 5.4, 5.0, "-y")
    for sx in (-1, 1):
        for sy in (-1, 1):
            domed(m, sx * 18, sy * 18, z + H + 0.9, 6.0, 6.5, 2.5, seg=8, windows=False, stone=0xe6e3da, finial=False)
    court(m, 0, -24 - 17, z, 44, 34, 6.5)
    for sx in (-1, 1):
        minaret3d(m, sx * 25.6, -25.6, z, 74 if sx > 0 else 60, 1.7, 3)
    minaret3d(m, -22, -24 - 34, z, 46, 1.8, 2)


def yeni(m, z):
    H = 14
    m.box(0, 0, 40, 36, z - 18, z + H, 0xe9dcc2)
    arches(m, -18.05, -15, 15, z + 3.0, 5.5, 2.0, 4.6)
    sides(m, 20, 18, z, ((3.0, 4.6), (9.0, 3.2)), 5.5)
    m.box(0, 0, 41, 37, z + H, z + H + 0.8, 0xf3ead4)
    domed(m, 0, 0, z + H + 0.8, 9.5, 11, 4.5, seg=12)
    for sx, f in ((1, "+x"), (-1, "-x")):
        semi(m, sx * 6.2, 0, z + H + 0.8, 7.5, 7.0, f)
        semi(m, sx * 12.5, 0, z + H + 0.8, 4.6, 4.2, f)
    semi(m, 0, -6.2, z + H + 0.8, 7.5, 7.0, "-y")
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.dome(sx * 13.5, sy * 12, z + H + 0.8, 4.2, 4.2, 4.4, 8, 3, LEAD)
    court(m, 0, -18 - 15, z, 40, 30, 6.0)
    minaret3d(m, -20, -18 - 30, z, 60, 1.9, 3)
    minaret3d(m, 20, -18 - 30, z, 48, 1.9, 2)
    # bazaar: long low hall with a row of small domes
    m.box(52, -6, 74, 14, z - 18, z + 8.5, 0xe6c9a8)
    arches(m, -13.05, 18, 86, z + 1.0, 5.0, 2.2, 4.0)
    for sgn in (-1, 1):
        side_arches(m, 52 + sgn * 37.05, sgn, -12, 0, z + 1.0, 5.0, 2.2, 4.0)
    for i in range(9):
        m.dome(52 - 32 + i * 8, -6, z + 8.5, 3.6, 3.6, 3.4, 6, 2, LEAD)


def ayasofya(m, z):
    H = 22
    m.box(0, 0, 64, 54, z - 18, z + H, 0xdc9f78)
    for i in range(-2, 3):
        m.frustum(i * 13, -27 - 2.2, 7.0, 5.0, 5.6, 3.0, z - 18, z + H - 5, 0xd2926c)
    arches(m, -27.05, -29, 29, z + 4, 6.5, 2.2, 5.0)
    sides(m, 32, 27, z, ((4.0, 5.0), (12.5, 4.0)))
    m.box(0, 0, 65, 55, z + H, z + H + 1.0, 0xe9d2b4)
    domed(m, 0, 0, z + H + 1, 15, 10.5, 4.5, color=0x8791a0, seg=16, stone=0xdc9f78)
    for sx, f in ((1, "+x"), (-1, "-x")):
        semi(m, sx * 12, 0, z + H + 1, 13.5, 11.5, f, 0x8791a0)
        semi(m, sx * 23, 0, z + H + 1, 8.2, 7.2, f, 0x8791a0)
    minaret3d(m, 38, -29, z, 56, 2.6, 2, stone=0xf4e4cc, cap=0x8791a0)


def small(m, z, kind):
    m.box(0, 0, 17, 15, z - 18, z + 8.5, 0xefe3c8)
    arches(m, -7.55, -6, 6, z + 2.6, 4.0, 1.6, 3.4)
    sides(m, 8.5, 7.5, z, ((2.6, 3.4),), 4.0)
    domed(m, 0, 0, z + 8.5, 5.2, 6.0, 2.5, seg=10, stone=0xefe3c8)
    if kind == 0:
        minaret3d(m, 10.5, -6, z, 30, 1.2, 1)
    else:
        semi(m, 0, -5, z + 8.5, 4.2, 3.6, "-y")
        minaret3d(m, -10.5, -7, z, 26, 1.2, 1)


def galata3d(m, z):
    m.cyl(0, 0, 9.0, 8.0, z - 18, z + 38, 14, 0xd9c8a6)
    for zz in (z + 10, z + 22, z + 33):
        m.cyl(0, 0, 8.4, 8.4, zz, zz + 0.9, 14, 0xefe3c8, cap=False)
    for i in range(6):
        m.fq(0, -8.1, 0.9, z + 4 + i * 6, z + 7.2 + i * 6, 0x3d4a5c)
    m.cyl(0, 0, 10.6, 10.0, z + 38, z + 39.6, 14, 0xefe3c8)
    m.cyl(0, 0, 10.2, 10.2, z + 39.6, z + 41, 14, 0xf6efe0, alt=0xc9bd9d, cap=False)
    m.cyl(0, 0, 7.6, 7.6, z + 39.6, z + 48, 14, 0xd9c8a6, alt=0x46566b)
    m.cyl(0, 0, 9.4, 7.2, z + 48, z + 50, 14, 0x8f9fb5)
    m.cyl(0, 0, 7.2, 0.0, z + 50, z + 68, 14, LEAD, mix(hexrgb(LEAD), WARM, 0.35))
    m.cyl(0, 0, 0.35, 0.12, z + 68, z + 73, 4, GOLD, cap=False)


# ------------------------------------------------------------------ bridge receding diagonally
def bridge3d(m, lt, S, E, land_h, deck=44.0, tower=118.0, f1=0.26, f2=0.55, ap=190.0):
    """Deck runs from S (shore landing, ramping down to the quay over `ap` metres) to E (off-frame / hidden by far hills)."""
    dx, dy = E[0] - S[0], E[1] - S[1]
    Lb = math.hypot(dx, dy)
    T, N = (dx / Lb, dy / Lb), (-dy / Lb, dx / Lb)
    P = lambda s, off=0.0, z=0.0: (S[0] + T[0] * s + N[0] * off, S[1] + T[1] * s + N[1] * off, z)
    s1, s2 = Lb * f1, Lb * f2
    dz = lambda s: deck if s >= 0 else deck + (7.0 - deck) * min(1.0, -s / ap)
    m.frame(0, 0)
    col, cab = 0xf1ede6, 0xe4e0d8
    n = 40
    for i in range(n):
        a, b = -ap + (Lb + ap) * i / n, -ap + (Lb + ap) * (i + 1) / n
        m.beam(P(a, 0, dz(a) - 3.6), P(b, 0, dz(b) - 3.6), 22, 6.5, 0x9fa8b8, 0xd6dce6)  # box girder
        m.beam(P(a, 0, dz(a) + 0.2), P(b, 0, dz(b) + 0.2), 28, 1.6, 0x8b93a0, 0xc9ced6)  # road slab
        for sd in (-1, 1):
            m.beam(P(a, sd * 13.4, dz(a) + 1.6), P(b, sd * 13.4, dz(b) + 1.6), 0.9, 1.6, col)  # railing
    for s in range(int(-ap) + 24, 0, 38):  # approach piers down to the landing
        x, y, _ = P(s)
        m.beam((x, y, 0.0), (x, y, dz(s) - 6), 7, 11, 0xc3cad6, col)
    x, y, _ = P(0)
    m.beam((x, y, 0.0), (x, y, deck + 9), 20, 16, 0xd2d8e2, col)  # anchorage block
    lo, hi = 20.0, 6000.0
    hs = (s2 - s1) / 2
    zmin = deck + 9
    for _ in range(60):
        a_ = (lo + hi) / 2
        lo, hi = ((a_, hi) if zmin + a_ * (math.cosh(hs / a_) - 1) > tower else (lo, a_))

    def cz(s):
        if s1 <= s <= s2:
            return zmin + a_ * (math.cosh((s - (s1 + s2) / 2) / a_) - 1)
        if s < s1:
            u = s / s1
            return deck + 9 + (tower - deck - 9) * u - 22 * 4 * u * (1 - u)
        u = (s - s2) / (Lb - s2)
        return tower + (deck + 24 - tower) * u - 22 * 4 * u * (1 - u)

    for sd in (-1, 1):
        off = sd * 11.5
        pts = [P(s, off, cz(s)) for s in [Lb * i / 44 for i in range(45)]]
        for i in range(44):
            m.beam(pts[i], pts[i + 1], 3.0, 3.0, cab, 0xf2f4f8)
        for s in range(14, int(Lb) - 8, 22):
            z = cz(s)
            if z > deck + 3:
                m.beam(P(s, off, deck + 1.6), P(s, off, z), 1.1, 1.1, cab)
    for s in (s1, s2):
        for sd in (-1, 1):
            m.beam(P(s, sd * 12, -4), P(s, sd * 7, tower), 8.0, 8.0, 0xc3cad6, col)
        for z in (deck + 16, deck + 46, tower - 6):
            m.beam(P(s, -12, z), P(s, 12, z), 5.0, 6.0, 0xc3cad6, 0xe8ecf2)
        m.beam(P(s, -8, tower + 1), P(s, 8, tower + 1), 6.0, 5.0, 0xb7bfcd, 0xe8ecf2)
        x, y, _ = P(s, 0, tower + 2)
        lt.frame(0, 0)
        lt.box(x, y, 3.2, 3.2, tower + 1, tower + 6, hexrgb(0xff4a3a), hexrgb(0xff7a60))
    lt.frame(0, 0)
    for s in range(int(-ap) + 10, int(Lb) - 10, 34):
        for sd in (-1, 1):
            x, y, _ = P(s, sd * 12.2, dz(s) + 3.4)
            lt.box(x, y, 1.6, 1.6, dz(s) + 2.6, dz(s) + 4.4, hexrgb(0xffe6a8))


# ------------------------------------------------------------------ yali (waterside mansion), frame in view coords
def yali(m, lt, x, y, yaw, w, d, floors, facade, roofc, rng):
    m.frame(0, 0, x, y, yaw)
    lt.frame(0, 0, x, y, yaw)
    fh = 3.3
    m.box(0, 0, w, d, -0.9, 1.1, 0x9a8f7c, 0xbfb398)
    for i in range(max(2, int(w / 5))):
        cx = -w / 2 + w * (i + 0.5) / max(2, int(w / 5))
        m.fq(cx, -d / 2 - 0.05, 2.4, -0.4, 0.9, 0x232a38, 0x344052)
    z = 1.1
    for fl in range(floors):
        ww, dd = (w, d) if fl == 0 else (w + 0.9, d + 0.9)
        m.box(0, 0, ww, dd, z, z + fh, facade)
        nw = max(2, int((ww - 1.0) / 3.0))
        for i in range(nw):
            cx = -ww / 2 + ww * (i + 0.5) / nw
            window3d(m, cx, -dd / 2, z + 0.9)
            if rng.random() < 0.3:
                lt.fq(cx, -dd / 2 - 0.11, 1.0, z + 0.9, z + 2.5, LIGHT)
        z += fh
    if floors >= 2:
        cx = rng.uniform(-w * 0.2, w * 0.2)
        yb = -(d + 0.9) / 2 - 0.65
        m.box(cx, yb, 3.4, 1.3, 1.1 + fh + 0.2, 1.1 + 2 * fh - 0.3, mix(rgb(facade), WARM, 0.25))
        for dx in (-1.0, 0, 1.0):
            window3d(m, cx + dx, yb - 0.65, 1.1 + fh + 0.8, 0.7, 1.4, frame=False)
        m.gable(cx, yb, 3.9, 1.6, 1.1 + 2 * fh - 0.3, 0.8, roofc)
    m.frustum(0, 0, w + 2.6, d + 2.6, max(1.2, w - d), 1.2, z, z + 4.6, roofc)
    m.box(w * 0.22, 0.5, 1.2, 1.2, z + 2.0, z + 6.6, 0x9b8272)
    m.box(-w * 0.25, 0.5, 1.2, 1.2, z + 2.0, z + 6.2, 0x9b8272)
    m.box(0, -d / 2 - 3.6, 5.0, 5.0, -0.35, 0.05, 0x8a6a48, 0xa07b52)
    for sx in (-2.3, 2.3):
        m.cyl(sx, -d / 2 - 5.9, 0.18, 0.18, -1.4, 0.7, 5, 0x5e4630, cap=False)


# ------------------------------------------------------------------ far silhouette ribbons: rolling hills + city massing
def massing(L, lights, f, s0, s1, rng, rows=1, hmax=24, plight=0.15, sc=1.0):
    """One continuous row of opaque, fog-tinted blocks along the ridge (no overlapping pastel cards)."""
    pal = [None]
    sm = s0 + rng.random() * 10
    while sm < s1:
        w = rng.uniform(10, 24) * sc
        h = rng.uniform(5, hmax) * sc
        ridge = f(sm + w / 2)
        base = ridge - 6
        if ridge > 10:
            k_ = rng.uniform(0.94, 1.06)
            col = tuple(min(1.0, q * k_) for q in L.hz(L.base))
            L.poly([(sm, base), (sm + w + 1.5, base), (sm + w + 1.5, base + h), (sm, base + h)], col, -2.0)
            r = rng.random()
            dark = tuple(q * 0.9 for q in L.hz(L.base))
            if r < 0.45:
                L.poly([(sm - 0.6, base + h), (sm + w + 2.1, base + h), (sm + w / 2, base + h + w * rng.uniform(0.18, 0.3))], dark, -2.0)
            elif r < 0.7:
                L.poly([(sm - 0.6, base + h), (sm + w + 2.1, base + h), (sm + w * 0.8, base + h + 3), (sm + w * 0.2, base + h + 3)], dark, -2.0)
            if rng.random() < plight:
                q = max(L.r / 1000.0, 0.8)
                cx = sm + w * rng.uniform(0.2, 0.8)
                lights.quad(cx - 1.2 * q, cx + 1.2 * q, base + h * 0.4, base + h * 0.4 + 2.6 * q, (1.0, 0.82, 0.48), -30.0, L.r)
        sm += w * rng.uniform(0.85, 1.05)


def mini_mosque(L, s0, y0, k, minarets, dr=-12.0):
    body, lead, shaft = L.base, L.base, L.base
    L.poly([(s0 - 16 * k, y0 - 6), (s0 + 16 * k, y0 - 6), (s0 + 16 * k, y0 + 8 * k), (s0 - 16 * k, y0 + 8 * k)], tuple(q * 0.93 for q in L.hz(body)), dr)
    for sx in (-1, 1):
        pts = [(s0 + sx * 11 * k + 8 * k * math.cos(math.pi * i / 10), y0 + 8 * k + 7 * k * math.sin(math.pi * i / 10)) for i in range(11)]
        L.poly(pts, tuple(q * 0.88 for q in L.hz(lead)), dr - 1)
    pts = [(s0 + 11 * k * math.cos(math.pi * i / 12), y0 + 8 * k + 12 * k * math.sin(math.pi * i / 12) ** 0.9) for i in range(13)]
    L.poly(pts, tuple(q * 0.88 for q in L.hz(lead)), dr - 2)
    for off, h in minarets:
        mx = s0 + off * k
        L.poly([(mx - 1.0 * k, y0), (mx + 1.0 * k, y0), (mx + 0.75 * k, y0 + h * k), (mx - 0.75 * k, y0 + h * k)], tuple(q * 0.93 for q in L.hz(shaft)), dr - 3)
        L.poly([(mx - 1.4 * k, y0 + h * k), (mx + 1.4 * k, y0 + h * k), (mx, y0 + h * k + 9 * k)], tuple(q * 0.88 for q in L.hz(lead)), dr - 3)


def ridge_trees(m, land, rng, u0, u1, n, ridge_t=0.54, spread=12.0):
    """Tree clumps along the crest line of a land strip."""
    m.frame(0, 0)
    for _ in range(n):
        u = rng.uniform(u0, u1)
        v = land.vmax(u) * ridge_t + rng.uniform(-spread, spread)
        if v < 20 or v > land.vmax(u) - 6:
            continue
        for _ in range(rng.randint(3, 4)):
            uu, vv = u + rng.uniform(-14, 14), v + rng.uniform(-9, 9)
            x, y, yaw = land.c.world(uu, vv)
            m.frame(0, 0, x, y, yaw, 1.6, land.h(uu, vv) - 0.8)
            h = rng.uniform(9, 17)
            tree3d(m, rng, 0, 0, h)


def terraces(m, land, rng, u0, u1, v0=16.0, step=26.0, cover=0.55):
    """Stone retaining walls following the contours, plus a few zig-zag paths up the hill."""
    v = v0
    while v < land.vmax((u0 + u1) / 2) - 14:
        u = u0 + rng.uniform(0, 20)
        while u < u1:
            ln = rng.uniform(26, 50)
            ua, ub = u, min(u + ln, u1)
            if rng.random() < cover and v < land.vmax(ua) - 10 and v < land.vmax(ub) - 10:
                xa, ya, _ = land.c.world(ua, v)
                xb, yb, _ = land.c.world(ub, v)
                za, zb = land.h(ua, v), land.h(ub, v)
                m.frame(0, 0)
                m.beam((xa, ya, za + 0.4), (xb, yb, zb + 0.4), 1.5, 4.2, 0xa89c84, 0xd2c8b0)
            u = ub + rng.uniform(4, 22)
        v += step * rng.uniform(0.85, 1.2)
    for _ in range(5):
        u = rng.uniform(u0 + 20, u1 - 20)
        v = 6.0
        m.frame(0, 0)
        while v < land.vmax(u) - 24:
            u2, v2 = u + rng.uniform(-22, 22), v + rng.uniform(14, 20)
            xa, ya, _ = land.c.world(u, v)
            xb, yb, _ = land.c.world(u2, v2)
            m.beam((xa, ya, land.h(u, v) + 0.25), (xb, yb, land.h(u2, v2) + 0.25), 2.6, 0.3, 0xd2c29a, 0xe2d4ae)
            u, v = u2, v2
