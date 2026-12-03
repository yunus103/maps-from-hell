# Helpers for build_skyline.py: painterly 2D silhouette layers (Layer), real low-poly 3D pieces (M3), and the
# stylized elements (mosques, Galata-like tower, bridge, houses, trees) built on them.
# Layer coordinates: (s, h) = metres along the arc (growing to the viewer's right) and metres above water.
# Layers are polygons drawn back to front by a small radial offset `dr` (negative = nearer the viewer).
import bpy, math, random

HS = 1.12  # vertical exaggeration of the silhouette layers


def hexrgb(h):
    return (((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255)


def rgb(c):
    return hexrgb(c) if isinstance(c, int) else c


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def lin(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def clamp01(x):
    return max(0.0, min(1.0, x))


def smooth(a, b, x):
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


HAZE = hexrgb(0xbcd6ee)
WARM = (1.0, 0.90, 0.74)
COOL = (0.34, 0.42, 0.66)
FACADES = [0xe8dcc2, 0xdaa962, 0xc8785a, 0xe4b9a9, 0xb7c49f, 0xaebcc6, 0xe2dccf, 0xe6c977, 0xe9b88f, 0xc9ab8c,
           0xd9694f, 0xe8c4a0, 0xf0e2c8, 0xcf8a62]
ROOFS = [0xb5583a, 0xc4663f, 0xa04a34, 0xb5583a, 0xc9714a, 0x8c5a4a, 0x9a948b]
GREENS = [0x3f7a4a, 0x2f6a46, 0x5b8a3c, 0x4a7d4a]
LIGHT = hexrgb(0xffd27a)
MATS = {}


class Layer:
    def __init__(s, name, r, t):
        s.name, s.r, s.t = name, r, t
        s.base = 0x7a90b2
        s.v, s.f, s.c = [], [], []

    def P(s, sm, h, dr=0.0, r=None):
        rr = r if r is not None else s.r
        th = -sm / rr
        return (rr + dr) * math.cos(th), (rr + dr) * math.sin(th), h * HS

    def hz(s, c, extra=0.0):
        return mix(mix(rgb(c), HAZE, s.t), HAZE, extra)

    def poly(s, pts, col, dr=0.0, r=None):
        area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
        if area < 0:
            pts = pts[::-1]
        b = len(s.v)
        for sm, h in pts:
            s.v.append(s.P(sm, h, dr, r))
            s.c.append(lin(col(sm, h) if callable(col) else col))
        for i in range(1, len(pts) - 1):
            s.f.append((b, b + i, b + i + 1))

    def shape(s, pts, hexc, dr=0.0, warm=0.3, cool=0.3, rim=0.16, flat=False):
        """Convex polygon with a painterly gradient: cool and dim at the bottom, warm and light at the top,
        a soft warm rim on the sun (right) side, then the layer's aerial haze."""
        if flat:
            s.poly(pts, s.hz(hexc), dr)
            return
        c = rgb(hexc)
        lo, hi = mix(c, COOL, cool), mix(c, WARM, warm)
        ys = [p[1] for p in pts]; xs = [p[0] for p in pts]
        y0, y1, x0, x1 = min(ys), max(ys), min(xs), max(xs)

        def f(sm, h):
            t = clamp01((h - y0) / max(y1 - y0, 1e-3))
            col = mix(lo, hi, t)
            u = clamp01((sm - x0) / max(x1 - x0, 1e-3))
            col = mix(col, WARM, rim * u)
            return mix(mix(col, HAZE, s.t), HAZE, 0.12 * (1 - t))
        s.poly(pts, f, dr)

    def rect(s, x0, x1, y0, y1, hexc, dr=0.0, **kw):
        s.shape([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], hexc, dr, **kw)

    def quad(s, x0, x1, y0, y1, col, dr, r):
        s.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], col, dr, r)

    def strip(s, prof, bottom, ctop_fn, cbot, dr=0.0):
        b = len(s.v)
        for sm, h in prof:
            s.v.append(s.P(sm, bottom, dr)); s.c.append(lin(cbot))
            s.v.append(s.P(sm, h, dr)); s.c.append(lin(ctop_fn(sm, h)))
        for i in range(len(prof) - 1):
            a = b + 2 * i
            s.f.append((a, a + 2, a + 3))
            s.f.append((a, a + 3, a + 1))

    def line(s, pts, w, hexc, dr=0.0):
        col = s.hz(hexc)
        for i in range(len(pts) - 1):
            (a, ha), (c, hc) = pts[i], pts[i + 1]
            s.poly([(a, ha - w / 2), (c, hc - w / 2), (c, hc + w / 2), (a, ha + w / 2)], col, dr)

    def build(s, lights=False):
        me = bpy.data.meshes.new(s.name)
        me.from_pydata(s.v, [], s.f)
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        flat = []
        for c in s.c:
            flat += [c[0], c[1], c[2], 1.0]
        ca.data.foreach_set("color", flat)
        me.materials.append(MATS["skyline_lights" if lights else "skyline"])
        me.update()
        ob = bpy.data.objects.new(s.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def make_hill(base, amp, seed, s0, s1, fade=0.0, plateaus=(), dips=(), freq=(0.0035, 0.02)):
    rng = random.Random(seed)
    comps = [(rng.uniform(*freq) * (1 + i * 0.7), rng.uniform(0, 6.28), 1 / (1 + i * 0.8)) for i in range(4)]
    norm = sum(c[2] for c in comps)

    def f0(x):
        return base + amp * sum(c[2] * math.sin(c[0] * x + c[1]) for c in comps) / norm

    pl = [(p[0], f0(p[0]) + 5, p[1]) for p in plateaus]

    def f(x):
        h = f0(x)
        for ds, depth, hw in dips:
            h -= depth * math.exp(-((x - ds) / hw) ** 2)
        if fade:
            t = smooth(0, fade, min(x - s0, s1 - x))
            h = -15 + (h + 15) * t
        for ps, ph, hw in pl:
            t = smooth(hw * 2.0, hw, abs(x - ps))
            h = h + (ph - h) * t
        return h
    return f


def hill_strip(L, f, s0, s1, greens, step=20.0, seed=1, flat=False):
    rng = random.Random(seed)
    patches = [(rng.uniform(0, 1), rng.uniform(40, 160)) for _ in range(40)]
    n = int((s1 - s0) / step)
    prof = [(s0 + (s1 - s0) * i / n, f(s0 + (s1 - s0) * i / n)) for i in range(n + 1)]
    ga, gb = rgb(greens[0]), rgb(greens[1])

    def top(sm, h):
        k = 0.5 + 0.5 * math.sin(sm * 0.011) * math.sin(sm * 0.0037 + 1.3)
        c = mix(ga, gb, k)
        c = mix(c, WARM, 0.16 * clamp01(h / 90))  # sun-lit crest
        return mix(c, HAZE, L.t)
    if flat:
        c = mix(rgb(greens[0]), HAZE, L.t)
        L.strip(prof, -22, lambda sm, h: c, mix(c, HAZE, 0.6), 0)
        return
    L.strip(prof, -22, top, mix(mix(rgb(greens[0]), COOL, 0.45), HAZE, L.t + (1 - L.t) * 0.4), 0)


# ---------------------------------------------------------------- trees
def cypress(L, sm, base, h, dr):
    w = h * 0.17
    L.shape([(sm - w, base), (sm - w * 0.92, base + h * 0.42), (sm - w * 0.55, base + h * 0.8), (sm, base + h),
             (sm + w * 0.55, base + h * 0.8), (sm + w * 0.92, base + h * 0.42), (sm + w, base)], 0x2f5a3c, dr, warm=0.3, rim=0.2)


def pine(L, sm, base, h, dr):
    L.rect(sm - h * 0.03, sm + h * 0.03, base, base + h * 0.78, 0x6e5641, dr, warm=0.05, cool=0.1)
    rx, ry, cy = h * 0.4, h * 0.15, base + h * 0.82
    L.shape([(sm + rx * math.cos(math.pi * i / 9), cy + ry * math.sin(math.pi * i / 9) * 1.1) for i in range(10)],
            0x4a7d4a, dr, warm=0.3, rim=0.2)


# ---------------------------------------------------------------- houses
def arch_pts(cx, base, w, h, n=6):
    r = w / 2
    pts = [(cx - r, base), (cx + r, base)]
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((cx + r * math.cos(a), base + h - r + r * math.sin(a)))
    return pts


def house(L, lights, sm, base, w, h, rng, dr, detail, plight):
    top = base + h
    facade = rng.choice(FACADES)
    L.rect(sm, sm + w, base, top, facade, dr)
    floors = max(1, int(h // 3.4))
    if detail and floors >= 2 and rng.random() < 0.45:  # cumba: bay jutting out at the upper floor
        side = rng.choice((-1, 1))
        bw = max(2.4, w * 0.3)
        bx = sm - bw * 0.55 if side < 0 else sm + w - bw * 0.45
        by0 = base + h * 0.42
        L.rect(bx, bx + bw, by0, by0 + h * 0.46, mix(rgb(facade), WARM, 0.3), dr - 0.8)
        L.poly([(bx - 0.4, by0 + h * 0.46), (bx + bw + 0.4, by0 + h * 0.46), (bx + bw * 0.5, by0 + h * 0.46 + bw * 0.4)],
               L.hz(rng.choice(ROOFS)), dr - 0.8)
    kind = rng.random()
    ov = 0.9
    rc = rng.choice(ROOFS)
    if kind < 0.42:
        L.shape([(sm - ov, top), (sm + w + ov, top), (sm + w / 2, top + w * rng.uniform(0.2, 0.34))], rc, dr)
        ch_top = top + w * 0.2
    elif kind < 0.72:
        L.shape([(sm - ov, top), (sm + w + ov, top), (sm + w * 0.82, top + w * 0.2), (sm + w * 0.18, top + w * 0.2)], rc, dr)
        ch_top = top + w * 0.15
    elif kind < 0.9:
        L.shape([(sm - ov, top), (sm + w + ov, top), (sm + w + ov, top + w * 0.24), (sm - ov, top + w * 0.06)], rc, dr)
        ch_top = top + w * 0.14
    else:
        L.rect(sm - 0.3, sm + w + 0.3, top, top + 1.1, 0xd8d0c0, dr)
        ch_top = top + 1.0
    if rng.random() < 0.4:
        cx = sm + w * rng.uniform(0.2, 0.75)
        L.rect(cx, cx + 0.9, top, ch_top + 1.8, 0x9b8272, dr + 0.7, warm=0.1)
    if detail:
        n = max(1, int((w - 1.2) / 2.6))
        shown = 0
        for fl in range(floors):
            wy = base + 1.0 + fl * 3.4
            if wy + 1.7 > top - 0.4:
                break
            for i in range(n):
                cx = sm + w * (i + 0.5) / n
                if detail == 1 and shown >= 4:
                    break
                L.rect(cx - 0.55, cx + 0.55, wy, wy + 1.7, 0x3f5f7c, dr - 0.8, flat=True)
                shown += 1
                if lights is not None and rng.random() < plight:
                    q = L.r / 900.0
                    lights.quad(cx - 0.55 * max(q, 0.7), cx + 0.55 * max(q, 0.7), wy, wy + 1.7 * max(q, 0.7), LIGHT, -30.0, L.r)


def village(L, lights, f, s0, s1, rows, rng, row_step, wr, hr, detail, plight, dr0=-3.0, tree_p=0.75, skip=0.05, keepout=()):
    def blocked(x0, x1, ytop):
        return any(x1 > a and x0 < b and ytop > yt for a, b, yt in keepout)

    for k in range(rows):
        sm = s0 + rng.random() * 12
        dr = dr0 - 2.0 * k
        while sm < s1:
            n = rng.randint(3, 7)
            hb = rng.uniform(*hr)
            for i in range(n):
                w = rng.uniform(*wr)
                h = max(6.0, min(24.0, hb + rng.uniform(-3, 5)))
                if sm + w > s1:
                    break
                ridge = f(sm + w / 2)
                base = ridge - h - 1.5 - k * row_step + rng.uniform(-2.5, 2)
                if base > -10 and f(sm) > 6 and rng.random() > skip + 0.06 * k and not blocked(sm - 1, sm + w + 1, base + h + w * 0.34):
                    house(L, lights, sm, base, w, h, rng, dr, detail, plight)
                sm += w + rng.uniform(-0.8, 1.6)
            gap = rng.uniform(5, 15)
            if rng.random() < tree_p and sm + gap < s1:
                for j in range(rng.randint(2, 4)):
                    tx = sm + rng.uniform(0, gap)
                    tb = f(tx) - 2 - k * row_step - rng.uniform(0, 4)
                    th_ = rng.uniform(11, 20)
                    if tb > -10 and not blocked(tx - 3, tx + 3, tb + th_):
                        if rng.random() < 0.65:
                            cypress(L, tx, tb, th_, dr + 0.8)
                        else:
                            pine(L, tx, tb, th_ * 0.8, dr + 0.8)
            sm += gap


# ---------------------------------------------------------------- landmarks (silhouette layers)
def dome(L, cx, base, rx, ry, hexc, dr, n=16):
    pts = [(cx + rx * math.cos(math.pi * i / n), base + ry * math.sin(math.pi * i / n) ** 0.9) for i in range(n + 1)]
    L.shape(pts, hexc, dr, warm=0.35, rim=0.22)


def finial(L, cx, y, k, dr):
    L.rect(cx - 0.22 * k, cx + 0.22 * k, y, y + 4.5 * k, 0xd9b24a, dr, flat=True)
    L.shape([(cx + 0.9 * k * math.cos(a), y + 4.8 * k + 0.9 * k * math.sin(a)) for a in [i * math.pi / 4 for i in range(8)]],
            0xd9b24a, dr, flat=True)


def minaret(L, mx, y0, ht, k, dr, balconies=2):
    cream = 0xf0e8d8
    L.rect(mx - 2.4 * k, mx + 2.4 * k, y0 - 2, y0 + 7 * k, 0xe2d6bc, dr)  # pedestal
    top = y0 + ht
    b1 = y0 + ht * 0.60
    b2 = y0 + ht * 0.83
    L.shape([(mx - 1.55 * k, y0 + 7 * k), (mx + 1.55 * k, y0 + 7 * k), (mx + 1.25 * k, b1), (mx - 1.25 * k, b1)], cream, dr)
    L.shape([(mx - 1.2 * k, b1), (mx + 1.2 * k, b1), (mx + 1.0 * k, b2), (mx - 1.0 * k, b2)], cream, dr)
    if balconies > 1:
        L.shape([(mx - 0.95 * k, b2), (mx + 0.95 * k, b2), (mx + 0.8 * k, top), (mx - 0.8 * k, top)], cream, dr)
    for by, bw in ((b1, 2.9 * k), (b2, 2.3 * k)) if balconies > 1 else ((b1, 2.9 * k),):
        L.shape([(mx - bw * 0.45, by - 1.4 * k), (mx + bw * 0.45, by - 1.4 * k), (mx + bw, by), (mx - bw, by)], 0xd8cbae, dr - 0.5)
        L.rect(mx - bw, mx + bw, by, by + 0.6 * k, 0xe8dcc2, dr - 0.5)
        L.rect(mx - bw * 0.96, mx + bw * 0.96, by + 0.6 * k, by + 1.5 * k, 0xf6efe0, dr - 0.5, warm=0.1)
    capy = top
    L.shape([(mx - 1.45 * k, capy), (mx + 1.45 * k, capy), (mx + 0.8 * k, capy + 6 * k), (mx, capy + 11.5 * k),
             (mx - 0.8 * k, capy + 6 * k)], 0x7f93b8, dr, warm=0.35, rim=0.25)
    finial(L, mx, capy + 11 * k, k * 0.8, dr)


def mosque(L, s0, y0, k, minaret_offsets, tall=1.0, arcade=1.7, lights=None, rng=None, dr0=-12.0):
    R = 14 * k
    HW = 2.0 * R
    hb = 10 * k
    stone, lead, bay = 0xeadcc0, 0x7f93b8, 0xd9cdb0
    yg = y0 + hb  # hall roof level
    yd = yg + 5 * k  # dome springing (above the drum)
    # retaining wall under the whole complex (terraced hill), rows of dark niches
    wall = HW + arcade * R
    L.rect(s0 - wall, s0 + wall, y0 - 9, y0, 0xb3a58a, dr0 + 0.4, warm=0.12)
    rowy = y0 - 7.5
    while rowy > y0 - 9:
        n = int(2 * wall / 7.0)
        for i in range(n):
            cx = s0 - wall + 2 * wall * (i + 0.5) / n
            L.shape(arch_pts(cx, rowy, 3.0, 5.0, 4), 0x7d725f, dr0 - 0.2, flat=True)
        rowy -= 11.0
    # courtyard arcades on both sides: wall, row of arches, row of small domes
    for sx in (-1, 1):
        a0, a1 = HW * 0.94, HW + arcade * R
        xa, xb = sorted((s0 + sx * a0, s0 + sx * a1))
        L.rect(xa, xb, y0, y0 + 6 * k, bay, dr0 + 0.6)
        n = max(2, int((a1 - a0) / (4.2 * k)))
        for i in range(n):
            cx = xa + (xb - xa) * (i + 0.5) / n
            L.shape(arch_pts(cx, y0 + 0.2 * k, 2.4 * k, 4.4 * k), 0x4a5568, dr0 - 0.6, flat=True)
            dome(L, cx, y0 + 6 * k, 2.1 * k, 2.0 * k, lead, dr0 - 0.2, 8)
        L.rect(xa, xb, y0 + 5.7 * k, y0 + 6.2 * k, 0xf2ead8, dr0 - 0.4, flat=True)
    # prayer hall
    L.rect(s0 - HW, s0 + HW, y0, yg, stone, dr0)
    nw = int(2 * HW / (4.8 * k))
    for i in range(nw):
        cx = s0 - HW + 2 * HW * (i + 0.5) / nw
        L.shape(arch_pts(cx, y0 + 4.2 * k, 1.9 * k, 4.2 * k), 0x4a5568, dr0 - 0.6, flat=True)
        L.rect(cx - 0.8 * k, cx + 0.8 * k, y0 + 0.4 * k, y0 + 2.8 * k, 0x4a5568, dr0 - 0.6, flat=True)
        if lights is not None and rng.random() < 0.55:
            lights.quad(cx - 0.8 * k, cx + 0.8 * k, y0 + 4.4 * k, y0 + 7.5 * k, LIGHT, -31.0, L.r)
    L.rect(s0 - HW, s0 + HW, yg - 0.7 * k, yg, 0xf6efe0, dr0 - 0.4, flat=True)  # cornice
    # drum + main dome
    L.rect(s0 - R * 0.97, s0 + R * 0.97, yg, yd, stone, dr0 - 1.0)
    for i in range(7):
        cx = s0 - R * 0.8 + R * 1.6 * i / 6
        L.shape(arch_pts(cx, yg + 0.8 * k, 1.3 * k, 3.4 * k, 5), 0x4a5568, dr0 - 1.6, flat=True)
    dome(L, s0, yd, R, R * 1.08, lead, dr0 - 1.5)
    finial(L, s0, yd + R * 1.05, k * 1.2, dr0 - 2.0)
    # cascading half domes + corner domes
    for sx in (-1, 1):
        dome(L, s0 + sx * R * 1.12, yg + 1.0 * k, R * 0.62, R * 0.62, lead, dr0 - 3.0)
        dome(L, s0 + sx * R * 1.62, yg, R * 0.46, R * 0.44, lead, dr0 - 3.5)
        cxx = s0 + sx * (HW - 2.4 * k)
        L.rect(cxx - 1.8 * k, cxx + 1.8 * k, yg, yg + 2.4 * k, stone, dr0 - 3.0)
        dome(L, cxx, yg + 2.4 * k, 2.1 * k, 2.2 * k, lead, dr0 - 3.2, 10)
        finial(L, cxx, yg + 4.5 * k, k * 0.6, dr0 - 3.4)
    for off, h in minaret_offsets:
        minaret(L, s0 + off * k, y0, 52 * k * tall * h, k, dr0 - 5.0)


def galata(L, s0, y0, k, dr0=-12.0):
    w = 7.2 * k
    top = y0 + 44 * k
    L.shape([(s0 - w * 1.15, y0 - 8), (s0 + w * 1.15, y0 - 8), (s0 + w, top), (s0 - w, top)], 0xd2c2a2, dr0)
    for i in range(5):
        L.rect(s0 - w * 0.9, s0 + w * 0.9, y0 + (8 + i * 7) * k, y0 + (8.5 + i * 7) * k, 0xe8dcc2, dr0 - 0.6, flat=True)
        L.rect(s0 - 0.35 * k, s0 + 0.35 * k, y0 + (11 + i * 7) * k, y0 + (14.5 + i * 7) * k, 0x4a5568, dr0 - 0.7, flat=True)
    L.rect(s0 - w * 1.45, s0 + w * 1.45, top, top + 1.6 * k, 0xe8dcc2, dr0 - 1.0)  # balcony slab
    L.rect(s0 - w * 1.4, s0 + w * 1.4, top + 1.6 * k, top + 2.6 * k, 0xf3ead6, dr0 - 1.0, warm=0.1)
    L.rect(s0 - w * 0.95, s0 + w * 0.95, top + 1.6 * k, top + 9 * k, 0xd2c2a2, dr0 - 0.5)
    for i in range(3):
        cx = s0 - w * 0.6 + w * 0.6 * i
        L.shape(arch_pts(cx, top + 3.5 * k, 1.3 * k, 3.6 * k, 5), 0x4a5568, dr0 - 1.2, flat=True)
    L.shape([(s0 - w * 1.35, top + 9 * k), (s0 + w * 1.35, top + 9 * k), (s0 + w * 0.95, top + 11.5 * k), (s0 - w * 0.95, top + 11.5 * k)],
            0x8f9fb5, dr0 - 1.5)
    L.shape([(s0 - w * 0.95, top + 11.5 * k), (s0 + w * 0.95, top + 11.5 * k), (s0 + w * 0.22, top + 24 * k), (s0, top + 29 * k),
             (s0 - w * 0.22, top + 24 * k)], 0x7f93b8, dr0 - 1.5, warm=0.35, rim=0.25)
    finial(L, s0, top + 28.5 * k, k * 1.1, dr0 - 2.0)


def bridge(L, c0, lights, dr0=0.0):
    BR = 0xe6e9ef
    span, tower_h, end = 250.0, 125.0, 470.0
    deck = 48.0
    sag = 0.0
    # catenary a: hmin + a(cosh(span/a)-1) = tower_h
    hmin = deck + 9
    lo, hi = 20.0, 5000.0
    for _ in range(60):
        a = (lo + hi) / 2
        v = hmin + a * (math.cosh(span / a) - 1)
        lo, hi = (a, hi) if v > tower_h else (lo, a)
    cat = lambda x: hmin + a * (math.cosh(x / a) - 1)
    deck_h = lambda x: deck if abs(x) <= span else deck + (30 - deck) * (abs(x) - span) / (end - span)
    xs = [-end + i * 2 * end / 52 for i in range(53)]
    for i in range(len(xs) - 1):  # box girder (darker, cooler underside) + road slab
        x0, x1 = xs[i], xs[i + 1]
        L.shape([(c0 + x0, deck_h(x0) - 4.5), (c0 + x1, deck_h(x1) - 4.5), (c0 + x1, deck_h(x1) + 0.2), (c0 + x0, deck_h(x0) + 0.2)],
                0xc3cad6, dr0 - 0.6, flat=True)
        L.shape([(c0 + x0, deck_h(x0)), (c0 + x1, deck_h(x1)), (c0 + x1, deck_h(x1) + 2.4), (c0 + x0, deck_h(x0) + 2.4)],
                BR, dr0 - 0.6, flat=True)
    for sx in (-1, 1):  # towers: tapered pylon, cross struts, saddle, red beacon
        ts = c0 + sx * span
        L.shape([(ts - 5.5, -22), (ts + 5.5, -22), (ts + 3.0, tower_h), (ts - 3.0, tower_h)], BR, dr0 - 1.5, warm=0.3, rim=0.25)
        for sh in (deck + 28, deck + 60, deck + 88):
            L.rect(ts - 4.2, ts + 4.2, sh, sh + 3.2, 0xd5dae4, dr0 - 2.4, flat=True)
        L.rect(ts - 4.6, ts + 4.6, tower_h - 2, tower_h + 3, 0xcfd5e0, dr0 - 2.4, flat=True)
        lights.quad(ts - 2.4, ts + 2.4, tower_h + 3, tower_h + 9, hexrgb(0xff4a3a), -31.0, L.r)
    # main cables: catenary between towers, parabolic droop to the anchorages; double cable for depth
    main = [(c0 + x, cat(x)) for x in [-span + i * 2 * span / 36 for i in range(37)]]
    L.line(main, 2.6, 0xdde2ea, dr0 - 3)
    for sx in (-1, 1):
        side = []
        for i in range(17):
            u = i / 16
            x = span + (end - span) * u
            hh = tower_h + (deck_h(end) + 14 - tower_h) * u - 18 * 4 * u * (1 - u)
            side.append((c0 + sx * x, hh))
        L.line(side, 2.6, 0xdde2ea, dr0 - 3)
        for i in range(1, 16):  # hangers on the side span
            x, hh = side[i]
            xx = (abs(x - c0) )
            L.rect(x - 0.45, x + 0.45, deck_h(xx) + 2.4, hh, 0xdde2ea, dr0 - 3.2, flat=True)
    for x in range(-int(span) + 12, int(span) - 11, 18):  # hangers on the main span
        L.rect(c0 + x - 0.45, c0 + x + 0.45, deck + 2.4, cat(x), 0xdde2ea, dr0 - 3.2, flat=True)
    for x in range(-int(end), int(end) + 1, 50):  # approach viaduct piers
        if abs(x) > span + 20:
            L.rect(c0 + x - 2.2, c0 + x + 2.2, -22, deck_h(x) - 4.5, 0xd2d8e2, dr0 - 0.3, flat=True)
    for x in range(-int(end), int(end) + 1, 32):
        lights.quad(c0 + x - 1.2, c0 + x + 1.2, deck_h(x) + 3, deck_h(x) + 6, hexrgb(0xffe6a8), -31.0, L.r)


# ---------------------------------------------------------------- real 3D low-poly pieces (mid layer)
class M3:
    """Low-poly 3D mesh with baked vertex colours. Local frame at an arc point (theta, r):
    x = tangent (viewer's right), y = radially outward (away from the viewer), z = up."""

    def __init__(s, name, haze=0.07):
        s.name, s.haze = name, haze
        s.hazefn = s.satfn = None
        s.v, s.f, s.c = [], [], []
        s.frame(0, 1000)

    def frame(s, th, r, dx=0.0, dy=0.0, yaw=0.0, sc=1.0, zo=0.0):
        s.th, s.r, s.dx, s.dy, s.yaw, s.sc, s.zo = th, r, dx, dy, yaw, sc, zo

    def W(s, x, y, z):
        x, y, z = x * s.sc, y * s.sc, z * s.sc + s.zo
        cy, sy = math.cos(s.yaw), math.sin(s.yaw)
        x, y = x * cy - y * sy + s.dx, x * sy + y * cy + s.dy
        th = s.th
        return (s.r * math.cos(th) + x * math.sin(th) + y * math.cos(th),
                s.r * math.sin(th) - x * math.cos(th) + y * math.sin(th), z)

    def face(s, pts, cols, fac=1.0):
        wp = [s.W(*p) for p in pts]
        d = math.hypot(sum(w[0] for w in wp) / len(wp), sum(w[1] for w in wp) / len(wp))
        hz = s.hazefn(d) if s.hazefn else s.haze
        sat = s.satfn(d) if s.satfn else 1.0
        b = len(s.v)
        for w, c in zip(wp, cols):
            cc = rgb(c)
            if sat != 1.0:
                g = sum(cc) / 3
                cc = tuple(clamp01(g + (q - g) * sat) for q in cc)
            cc = mix(cc, HAZE, hz)
            s.v.append(w)
            s.c.append(lin(tuple(min(1.0, q * fac) for q in cc)))
        s.f.append(tuple(range(b, b + len(pts))))

    def face_out(s, pts, cols, interior, fac=1.0):
        """Like face(), but flips the winding so the normal points away from `interior`."""
        p = [s.W(*q) for q in pts]
        ci = s.W(*interior)
        a = [p[1][i] - p[0][i] for i in range(3)]
        b = [p[2][i] - p[0][i] for i in range(3)]
        n = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
        c = [sum(q[i] for q in p) / len(p) for i in range(3)]
        if sum(n[i] * (c[i] - ci[i]) for i in range(3)) < 0:
            pts, cols = pts[::-1], cols[::-1]
        s.face(pts, cols, fac)

    def beam(s, a, b, w, h, cb, ct=None):
        cb = rgb(cb); ct = rgb(ct) if ct is not None else mix(cb, WARM, 0.2)
        d = [b[i] - a[i] for i in range(3)]
        ln = math.sqrt(sum(q * q for q in d)) or 1.0
        d = [q / ln for q in d]
        ref = (0, 0, 1) if abs(d[2]) < 0.95 else (1, 0, 0)
        u = [d[1] * ref[2] - d[2] * ref[1], d[2] * ref[0] - d[0] * ref[2], d[0] * ref[1] - d[1] * ref[0]]
        ul = math.sqrt(sum(q * q for q in u)) or 1.0
        u = [q / ul for q in u]
        v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
        ring = lambda p: [tuple(p[i] + cu * u[i] * w / 2 + cv * v[i] * h / 2 for i in range(3))
                          for cu, cv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        ra, rb = ring(a), ring(b)
        mid = tuple((a[i] + b[i]) / 2 for i in range(3))
        for i in range(4):
            j = (i + 1) % 4
            s.face_out([ra[i], ra[j], rb[j], rb[i]], [cb, cb, ct, ct], mid)

    def dome(s, cx, cy, z, rx, ry, rz, seg, rings, cb, ct=None, a0=0.0, a1=2 * math.pi):
        cb = rgb(cb); ct = rgb(ct) if ct is not None else mix(cb, WARM, 0.3)

        def Pt(i, j):
            ph = (math.pi / 2) * j / rings
            a = a0 + (a1 - a0) * i / seg
            rr = math.cos(ph)
            return (cx + rx * rr * math.cos(a), cy + ry * rr * math.sin(a), z + rz * math.sin(ph) ** 0.95)

        for j in range(rings):
            c0, c1 = mix(cb, ct, j / rings), mix(cb, ct, (j + 1) / rings)
            for i in range(seg):
                fac = 0.86 + 0.24 * (0.5 + 0.5 * math.cos(a0 + (a1 - a0) * (i + 0.5) / seg + 0.9))
                if j == rings - 1:
                    s.face_out([Pt(i, j), Pt(i + 1, j), Pt(i, j + 1)], [c0, c0, c1], (cx, cy, z + rz * 0.2), fac)
                else:
                    s.face_out([Pt(i, j), Pt(i + 1, j), Pt(i + 1, j + 1), Pt(i, j + 1)], [c0, c0, c1, c1], (cx, cy, z + rz * 0.2), fac)

    def box(s, cx, cy, w, d, z0, z1, cb, ct=None, top=True):
        cb = rgb(cb); ct = rgb(ct) if ct is not None else mix(cb, WARM, 0.18)
        x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2
        B, T = cb, ct
        s.face([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], [B, B, T, T], 1.0)
        s.face([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], [B, B, T, T], 0.80)
        s.face([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], [B, B, T, T], 0.88)
        s.face([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], [B, B, T, T], 1.0)
        if top:
            s.face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], [T] * 4, 1.08)

    def frustum(s, cx, cy, w0, d0, w1, d1, z0, z1, cb, ct=None):
        cb = rgb(cb); ct = rgb(ct) if ct is not None else mix(cb, WARM, 0.22)
        b = [(cx - w0 / 2, cy - d0 / 2), (cx + w0 / 2, cy - d0 / 2), (cx + w0 / 2, cy + d0 / 2), (cx - w0 / 2, cy + d0 / 2)]
        t = [(cx - w1 / 2, cy - d1 / 2), (cx + w1 / 2, cy - d1 / 2), (cx + w1 / 2, cy + d1 / 2), (cx - w1 / 2, cy + d1 / 2)]
        B3 = lambda i: (b[i][0], b[i][1], z0)
        T3 = lambda i: (t[i][0], t[i][1], z1)
        s.face([B3(0), B3(1), T3(1), T3(0)], [cb, cb, ct, ct], 1.0)
        s.face([B3(2), B3(3), T3(3), T3(2)], [cb, cb, ct, ct], 0.8)
        s.face([B3(3), B3(0), T3(0), T3(3)], [cb, cb, ct, ct], 0.88)
        s.face([B3(1), B3(2), T3(2), T3(1)], [cb, cb, ct, ct], 1.0)
        s.face([T3(0), T3(1), T3(2), T3(3)], [ct] * 4, 1.08)

    def gable(s, cx, cy, w, d, z, rh, cb, ct=None, along_y=False):
        cb = rgb(cb); ct = rgb(ct) if ct is not None else mix(cb, WARM, 0.25)

        def m(u, v, h):  # (u along ridge, v across, height) -> local
            return (cx + u, cy + v, z + h) if not along_y else (cx + v, cy + u, z + h)

        U, V = (w, d) if not along_y else (d, w)
        faces = [([m(-U / 2, -V / 2, 0), m(U / 2, -V / 2, 0), m(U / 2, 0, rh), m(-U / 2, 0, rh)], [cb, cb, ct, ct], 1.0),
                 ([m(U / 2, V / 2, 0), m(-U / 2, V / 2, 0), m(-U / 2, 0, rh), m(U / 2, 0, rh)], [cb, cb, ct, ct], 0.82),
                 ([m(-U / 2, V / 2, 0), m(-U / 2, -V / 2, 0), m(-U / 2, 0, rh)], [cb, cb, ct], 0.9),
                 ([m(U / 2, -V / 2, 0), m(U / 2, V / 2, 0), m(U / 2, 0, rh)], [cb, cb, ct], 0.95)]
        for pts, cols, fac in faces:
            if along_y:
                pts, cols = pts[::-1], cols[::-1]
            s.face(pts, cols, fac)

    def cyl(s, cx, cy, r0, r1, z0, z1, seg, cb, ct=None, cap=True, alt=None):
        cb = rgb(cb); ct = rgb(ct) if ct is not None else mix(cb, WARM, 0.2)
        cb0, ct0 = cb, ct
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            fac = 0.82 + 0.2 * (0.5 + 0.5 * math.cos((a0 + a1) / 2 - 0.6))
            if alt is not None and i % 2:
                cb, ct = rgb(alt), rgb(alt)
            else:
                cb, ct = cb0, ct0
            p0 = (cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), z0)
            p1 = (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), z0)
            if r1 > 0:
                q1 = (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z1)
                q0 = (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z1)
                s.face([p0, p1, q1, q0], [cb, cb, ct, ct], fac)
            else:
                s.face([p0, p1, (cx, cy, z1)], [cb, cb, ct], fac)
        if cap and r1 > 0:
            s.face([(cx + r1 * math.cos(2 * math.pi * i / seg), cy + r1 * math.sin(2 * math.pi * i / seg), z1) for i in range(seg)],
                   [ct] * seg, 1.08)

    def loft(s, outline, z0, sc0, z1, sc1, cb, ct=None, deck=True):
        cb = rgb(cb); ct = rgb(ct) if ct is not None else mix(cb, WARM, 0.2)
        n = len(outline)
        for i in range(n):
            a, b = outline[i], outline[(i + 1) % n]
            s.face([(a[0] * sc0, a[1] * sc0, z0), (b[0] * sc0, b[1] * sc0, z0), (b[0] * sc1, b[1] * sc1, z1),
                    (a[0] * sc1, a[1] * sc1, z1)], [cb, cb, ct, ct], 0.85 + 0.15 * (i % 2))
        if deck:
            s.face([(p[0] * sc1, p[1] * sc1, z1) for p in outline], [ct] * n, 1.0)

    def fq(s, cx, y, w, z0, z1, c0, c1=None):
        """Front-facing (toward the viewer) quad on the plane y: windows, doors, arches."""
        c0 = rgb(c0); c1 = rgb(c1) if c1 is not None else c0
        s.face([(cx - w / 2, y, z0), (cx + w / 2, y, z0), (cx + w / 2, y, z1), (cx - w / 2, y, z1)], [c0, c0, c1, c1])

    def ribbon(s, th0, th1, r0, z0, r1, z1, ca, cb_, steps=None, vertical=False, rng=None, jit=0.0):
        steps = steps or max(2, int(abs(th1 - th0) / math.radians(1.2)))
        pts = []
        for i in range(steps + 1):
            th = th0 + (th1 - th0) * i / steps
            j = (rng.uniform(-jit, jit) if rng and jit else 0.0)
            pts.append((th, j))
        ca, cb_ = rgb(ca), rgb(cb_)
        for i in range(steps):
            (ta, ja), (tb, jb) = pts[i], pts[i + 1]
            P = lambda th, rr, z: (rr * math.cos(th), rr * math.sin(th), z)
            A, Bp, C, D = P(ta, r0, z0), P(tb, r0, z0), P(tb, r1, z1 + jb), P(ta, r1, z1 + ja)
            for p in (A, D, C, Bp):
                s.v.append(p)
            base = len(s.v) - 4
            vv = rng.random() * 0.4 if (rng and jit) else 0.0
            for col in (ca, cb_, cb_, ca):
                s.c.append(lin(mix(mix(col, (0.28, 0.5, 0.26), vv), HAZE, s.haze)))
            s.f.append((base, base + 1, base + 2, base + 3))

    def build(s, mat_name):
        me = bpy.data.meshes.new(s.name)
        me.from_pydata(s.v, [], s.f)
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        flat = []
        for c in s.c:
            flat += [c[0], c[1], c[2], 1.0]
        ca.data.foreach_set("color", flat)
        me.materials.append(MATS[mat_name])
        me.update()
        ob = bpy.data.objects.new(s.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def cypress3d(m, cx, cy, h, z0=0.0):
    """Tall narrow dark flame (three stacked bulging cones, no foliage skirt)."""
    r = h * 0.11
    m.cyl(cx, cy, r * 0.6, r * 1.15, z0, z0 + h * 0.3, 6, 0x1d4a2c, 0x2a5e38)
    m.cyl(cx, cy, r * 1.15, r * 0.95, z0 + h * 0.3, z0 + h * 0.65, 6, 0x24562f, 0x33693f)
    m.cyl(cx, cy, r * 0.95, 0.0, z0 + h * 0.65, z0 + h, 6, 0x2a5e38, 0x3c7446)


def pine3d(m, cx, cy, h, z0=0.0):
    """Stone pine: short thin trunk, wide flat dark umbrella (low contrast against the hill)."""
    m.cyl(cx, cy, h * 0.03, h * 0.025, z0, z0 + h * 0.5, 4, 0x4a3a2c, 0x5a4636, cap=False)
    m.cyl(cx, cy, h * 0.5, h * 0.42, z0 + h * 0.46, z0 + h * 0.62, 7, 0x2b5530, 0x34683a)
    m.cyl(cx, cy, h * 0.42, h * 0.16, z0 + h * 0.62, z0 + h * 0.78, 7, 0x2f5f35, 0x3e7541)


def broadleaf3d(m, cx, cy, h, z0=0.0, rng=None):
    """Rounded broadleaf clump: 2-3 overlapping blobs in varied greens."""
    greens = [(0x2f6a38, 0x4a8a45), (0x3d7a3a, 0x5b9a48), (0x275c34, 0x3f7a40), (0x4a7f3a, 0x6a9a4a)]
    n = 2
    m.cyl(cx, cy, h * 0.03, h * 0.025, z0, z0 + h * 0.3, 4, 0x4a3a2c, 0x5a4636, cap=False)
    for i in range(n):
        ox = (i - (n - 1) / 2) * h * 0.28
        cb, ct = greens[(int(abs(cx * 7 + cy * 3)) + i) % 4]
        r = h * (0.3 + 0.05 * (i % 2))
        m.dome(cx + ox, cy, z0 + h * 0.2, r, r, r * 1.05, 6, 2, cb, ct)


def window3d(m, cx, y, z, w=1.1, h=1.7, frame=True):
    if frame:
        m.fq(cx, y - 0.02, w + 0.55, z - 0.25, z + h + 0.25, 0xf2ecdf)
    m.fq(cx, y - 0.06, w, z, z + h, 0x353a42, 0x6a726f)


def boat3d(m, th, r, dx, dy, yaw, L, W, hull, trim, kind, rng):
    half = lambda x, y: (x, y)
    ol = [(W * 0.38, -L / 2), (W / 2, -L * 0.2), (W / 2, L * 0.12), (W * 0.3, L * 0.38), (0, L / 2),
          (-W * 0.3, L * 0.38), (-W / 2, L * 0.12), (-W / 2, -L * 0.2), (-W * 0.38, -L / 2)]
    m.frame(th, r, dx, dy, yaw)
    m.loft(ol, -0.35, 0.6, 0.55, 1.0, hull, mix(rgb(hull), WARM, 0.3))
    m.loft(ol, 0.55, 1.0, 0.62, 1.0, trim, trim, deck=True)
    if kind == "cabin":
        m.box(0, -L * 0.1, W * 0.62, L * 0.32, 0.6, 2.1, 0xece6d8, 0xf6f0e2)
        m.box(0, -L * 0.1, W * 0.7, L * 0.36, 2.1, 2.3, 0xc8452e, 0xd9694f)
        m.fq(0, -L * 0.1 - L * 0.16 - 0.03, W * 0.46, 1.05, 1.7, 0x35566f, 0x6d8fae)
    else:
        m.box(0, L * 0.05, W * 0.8, 0.25, 0.6, 0.75, 0x8c6a48, 0xa07b52)  # thwart


def hull_palette(rng):
    return rng.choice([0xe8e4d8, 0x3c76b8, 0xc8452e, 0xe0a030, 0x2f8f6a, 0xf0efe8, 0x2d5e8c])
