# A Şehir Hatları passenger ferry (vapur), shared by the kabatas and bridge landmark builds.
# References: kabatas/refs/kabatas_iskele/06 (ŞH Beykoz, 2023: big windows, curved open promenades at both ends, orange
# line, rows of life rings, buff funnel base with the white band and the red crossed anchors), 07 (Beşiktaş I) and
# bridge/refs/karakoy_iskele/07, 08, 10 (the classic boats: rows of small square windows, the raked buff mast).
# Ship frame: x along the ship (bow +), y across, z above the waterline.
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bridge"))
import life  # noqa: E402
import lm_lib  # noqa: E402

SLOT12 = 12
ANCHOR = (260, 4, 120, 120)      # the red funnel crest, make_atlas_kabatas.py
RING = (416, 72, 40, 40)         # life ring

BIG = dict(     # ŞH Beykoz type
    lower=[(-32.4, -26.6, 0, 0), (-25.6, -17.5, 1.7, 1.2), (-14.5, -2.0, 0.5, 0.5), (10.5, 21.5, 0.5, 1.4)],
    upper=[(-32.4, -26.6, 0, 0), (-25.6, -16.5, 2.2, 1.0), (16.8, 21.6, 0.9, 1.4)],
    windows=[(1, [(-15.2 + 3.1 * k, 2.6) for k in range(10)], 4.85, 6.1), (0, [(0.6, 0.9), (2.4, 0.9), (6.8, 1.1), (8.5, 1.1)], 2.2, 3.1)],
    mast=(4.6, 15.6, -0.13), fore=(25.0, 11.6), funnel=(-1.2, 3.0, 1.9), awning=(-30.5, -5.5), boat=4.6)
CLASSIC = dict(  # Beşiktaş I / Paşabahçe type (x given for half length 33, scaled)
    lower=[(-32.0, -26.5, 0, 0), (-7.5, -2.5, 0.4, 0.4), (4.5, 9.0, 0.4, 0.4), (10.5, 21.5, 0.4, 1.6)],
    upper=[(-32.2, -22.5, 0, 1.6), (12.0, 21.8, 1.4, 1.6)],
    windows=[(1, [(-21.4 + 1.95 * k, 1.15) for k in range(17)], 4.95, 5.95), (0, [(-25.0 + 1.95 * k, 1.15) for k in range(9)], 2.05, 2.95)],
    mast=(-8.5, 16.5, -0.1), fore=(23.5, 12.0), funnel=(1.8, 2.3, 1.45), awning=(-31.0, -23.0), boat=-13.0)


def build(g, origin, u, L2, B2, name_slot, name_rect, kind="big", people=10, seed=5, detail=1.0):
    """origin = (x, y, z of the waterline) amidships, u = unit vector towards the bow."""
    cfg = BIG if kind == "big" else CLASSIC
    kx, kz = L2 / 33.0, (1.0 if L2 > 30 else 0.86)
    n = (-u[1], u[0])
    r = random.Random(seed)
    ox, oy, oz = origin
    V = lambda x, y, z: (ox + u[0] * x + n[0] * y, oy + u[1] * x + n[1] * y, oz + z * kz)
    D = lambda a, b, c=0.0: (u[0] * a + n[0] * b, u[1] * a + n[1] * b, c)
    zr = (oz - 0.5, oz + 11.0)

    def hw(x):       # half beam in plan at deck height, x in real metres
        t = x / L2
        if t > 0.5:
            return B2 * max(0.02, 1.0 - ((t - 0.5) / 0.5) ** 2.1) ** 0.62
        if t < -0.82:
            return B2 * math.sqrt(max(0.0, 1.0 - 0.82 * ((-0.82 - t) / 0.18) ** 2.4))
        return B2

    def shell_y(x):  # the plating's half beam: straight between its stations
        for p, q in zip(xs, xs[1:]):
            if p <= x <= q:
                return hw(p) + (hw(q) - hw(p)) * (x - p) / (q - p)
        return hw(x)

    def shell(xs, z0, z1, sw, ops=(), shade=1.0, inner=False, f0=1.0, f1=1.0, inset=0.0):
        """Side plating between the heights z0 and z1 (numbers or functions of x) along xs on both sides, with the
        openings ops [(x0, x1, za, zb, r0, r1)] (r = length of the rounded ends) left out."""
        zf0 = z0 if callable(z0) else (lambda x: z0)
        zf1 = z1 if callable(z1) else (lambda x: z1)

        def gap(o, x):
            xa, xb, za, zb, ra, rb = o
            m, h = (za + zb) / 2, (zb - za) / 2
            t = max((xa + ra - x) / ra if ra else 0.0, (x - xb + rb) / rb if rb else 0.0, 0.0)
            k = math.sqrt(max(0.0, 1.0 - min(1.0, t) ** 2))
            return m - h * k, m + h * k

        cuts = set(xs)
        for o in ops:
            cuts |= {o[0], o[1]}
            for x0, d, rr in ((o[0], 1, o[4]), (o[1], -1, o[5])):
                if rr:
                    cuts |= {round(x0 + d * rr * q, 3) for q in ((0.03, 0.13, 0.35, 0.65, 1.0) if detail >= 1 else (0.05, 0.4, 1.0))}
        cuts = sorted(c for c in cuts if xs[0] - 1e-6 <= c <= xs[-1] + 1e-6)
        for sd in (-1, 1):
            for xa, xb in zip(cuts, cuts[1:]):
                if xb - xa < 1e-3:
                    continue
                ya0, yb0 = sd * max(0.03, hw(xa) * f0 - inset), sd * max(0.03, hw(xb) * f0 - inset)
                ya1, yb1 = sd * max(0.03, hw(xa) * f1 - inset), sd * max(0.03, hw(xb) * f1 - inset)
                ym = lambda x, z, a, b: a + (b - a) * (z - zf0(x)) / max(1e-6, zf1(x) - zf0(x))
                nr = (yb0 - ya0, xb - xa) if sd > 0 else (yb0 - ya0, xb - xa)
                nrm = D(-(abs(yb0) - abs(ya0)), sd * (xb - xa), 0.0)
                mid = (xa + xb) / 2
                o = next((o for o in ops if o[0] - 1e-6 <= mid <= o[1] + 1e-6), None)
                strips = [((zf0(xa), zf0(xb)), (zf1(xa), zf1(xb)))]
                if o:
                    (la, ha), (lb, hb) = gap(o, xa), gap(o, xb)
                    strips = [((zf0(xa), zf0(xb)), (la, lb)), ((ha, hb), (zf1(xa), zf1(xb)))]
                for (za0, zb0), (za1, zb1) in strips:
                    if za1 - za0 < 1e-3 and zb1 - zb0 < 1e-3:
                        continue
                    pts = [V(xa, ym(xa, za0, ya0, ya1), za0), V(xb, ym(xb, zb0, yb0, yb1), zb0),
                           V(xb, ym(xb, zb1, yb0, yb1), zb1), V(xa, ym(xa, za1, ya0, ya1), za1)]
                    g.face(pts, sw, nrm, zr, shade)
                    if inner and o:      # seen through the opposite opening: the plating's back, 4 cm inside
                        q = [(p[0] - n[0] * sd * 0.04, p[1] - n[1] * sd * 0.04, p[2]) for p in pts]
                        g.face(q, sw, tuple(-c for c in nrm), zr, 0.7)

    def slab(xs, z, sw, up=True, shade=1.0, inset=0.0):
        pts = [V(x, max(0.03, hw(x) - inset), z) for x in xs] + [V(x, -max(0.03, hw(x) - inset), z) for x in xs[::-1]]
        g.face(pts, sw, (0, 0, 1 if up else -1), zr, shade)

    step = 3.0 if detail >= 1 else 4.5
    k_ = int(L2 / step)
    aft = [-L2 + 0.02] + [-L2 + L2 * q for q in (0.012, 0.04, 0.09, 0.18)]
    mids = [aft[-1] + (0.5 * L2 - aft[-1]) * i / 4 for i in range(1, 5)]
    fwd = [L2 * q for q in ((0.6, 0.7, 0.8, 0.88, 0.95, 0.999) if detail >= 1 else (0.65, 0.8, 0.92, 0.999))]
    xs = aft + mids + fwd
    house = [x for x in xs if x <= 0.6 * L2] + [22.5 * kx]     # the decked house ends before the forecastle
    house = sorted(set(house))
    Z = dict(boot=0.55, sill=1.45, lo_hi=3.55, d2=4.05, up_lo=4.75, up_hi=6.15, top=6.95)
    lower = [(a * kx, b * kx, Z["sill"], Z["lo_hi"], ra * kx, rb * kx) for a, b, ra, rb in cfg["lower"]]
    upper = [(a * kx, b * kx, Z["up_lo"], Z["up_hi"] + 0.1, ra * kx, rb * kx) for a, b, ra, rb in cfg["upper"]]
    # hull: near-black boot top with a green waterline, white plating, black rubbing strake, the bow's sheer and flare
    sheer = lambda x: Z["d2"] + (0.0 if x < 22.5 * kx else 0.55 * ((x - 22.5 * kx) / (L2 - 22.5 * kx)) ** 1.5)
    shell(xs, -0.6, 0.12, "green_dark", shade=0.9, f0=0.9, f1=0.93)
    shell(xs, 0.12, Z["boot"], "black", shade=1.25, f0=0.93, f1=0.96)
    shell(xs, Z["boot"], 1.0, "white", shade=0.97, f0=0.96, f1=0.99)
    main = [x for x in xs if x < 22.5 * kx] + [22.5 * kx]
    shell(main, 1.0, Z["d2"], "white", lower, 1.0, True, 0.99, 1.0)
    bow = [22.5 * kx] + [x for x in xs if x > 22.5 * kx + 0.05]
    shell(bow, 1.0, sheer, "white", (), 1.0, False, 0.99, 1.0)
    for sd in (-1, 1):   # black rubbing strake amidships
        for z0_, z1_, o_ in ((0.62, 0.86, 0.14),):
            a, b = -0.8 * L2, 0.5 * L2
            y0, y1 = sd * (B2 * 0.965), sd * (B2 + o_)
            g.face([V(a, y1, z0_), V(b, y1, z0_), V(b, y1, z1_), V(a, y1, z1_)], "black", D(0, sd), zr, 1.3)
            g.face([V(a, y0, z1_), V(b, y0, z1_), V(b, y1, z1_), V(a, y1, z1_)], "black", (0, 0, 1), zr, 1.5)
    class _W:
        f, r, o = (0, 1), (1, 0), (0, 0, 0)

        def __call__(s, a, b, h=0.0):
            return (a, b, h)

    WORLD = _W()
    # the blunt stern: the bands carried across, open between the corner posts on both decks
    x0 = xs[0]
    for z0_, z1_, sw, f in ((-0.6, 0.12, "green_dark", 0.92), (0.12, Z["boot"], "black", 0.945), (Z["boot"], Z["sill"], "white", 0.98),
                            (Z["lo_hi"], Z["up_lo"], "white", 1.0), (Z["up_hi"] + 0.1, Z["top"], "white", 1.0)):
        y = hw(x0) * f
        g.face([V(x0, -y, z0_), V(x0, y, z0_), V(x0, y, z1_), V(x0, -y, z1_)], sw, D(-1, 0), zr, 0.97)
        if sw == "white":
            g.face([V(x0 + 0.05, -y, z0_), V(x0 + 0.05, y, z0_), V(x0 + 0.05, y, z1_), V(x0 + 0.05, -y, z1_)], sw, D(1, 0), zr, 0.7)
    y = hw(x0) + 0.02
    g.face([V(x0 - 0.03, -y, 4.12), V(x0 - 0.03, y, 4.12), V(x0 - 0.03, y, 4.27), V(x0 - 0.03, -y, 4.27)], "orange", D(-1, 0), zr, 1.05)
    for sd in (-1, 1):                       # corner posts over the joint with the side plating
        for za, zb, sw in ((-0.5, Z["boot"], "black"), (Z["boot"], Z["top"], "white")):
            life.limb(g, WORLD, V(x0 + 0.05, sd * (y * 0.965 - 0.05), za), V(x0 + 0.05, sd * (y - 0.07), zb), 0.2, sw, 0.98, zr)
    w_ = min(2.2, y * 1.5)
    lm_lib.lm_quad(g, [V(x0 - 0.05, w_ / 2, 3.58), V(x0 - 0.05, -w_ / 2, 3.58), V(x0 - 0.05, -w_ / 2, 3.58 + w_ * name_rect[3] / name_rect[2]),
                       V(x0 - 0.05, w_ / 2, 3.58 + w_ * name_rect[3] / name_rect[2])], name_slot, name_rect, 1.0)
    # upper deck: band with the orange line, plating with windows and the curved open ends, the sun-deck bulwark
    shell(house, Z["d2"], Z["top"], "white", upper, 1.0, True)
    for sd in (-1, 1):   # orange line, 1.5 cm proud
        run = [x for x in xs if x < L2 * 0.99]
        for xa, xb in zip(run, run[1:]):
            q0, q1 = sd * (hw(xa) + 0.025), sd * (hw(xb) + 0.025)
            g.face([V(xa, q0, 4.12), V(xb, q1, 4.12), V(xb, q1, 4.27), V(xa, q0, 4.27)] if xb <= 22.6 * kx else
                   [V(xa, q0, sheer(xa) - 0.32), V(xb, q1, sheer(xb) - 0.32), V(xb, q1, sheer(xb) - 0.17), V(xa, q0, sheer(xa) - 0.17)],
                   "orange", D(-(abs(q1) - abs(q0)), sd * (xb - xa)), zr, 1.05)
    ho = house
    slab([x for x in xs if x <= 0.8 * L2], 1.15, "wood_mid", True, 0.8, 0.35)     # main deck, inside the flaring plating
    slab(ho, Z["d2"] - 0.42, "white", False, 0.6, 0.06)        # its ceiling
    slab(ho, Z["d2"] + 0.1, "wood_mid", True, 0.8, 0.06)       # upper deck
    slab(ho, Z["top"] - 0.62, "white", False, 0.6, 0.06)
    slab(ho, Z["top"] - 0.35, "wood_light", True, 0.8, 0.02)   # sun deck
    slab([x for x in bow if hw(x) > 1.2], 3.0, "wood_mid", True, 0.95, 0.35)  # forecastle deck behind the bulwark
    # the house's rounded front over the forecastle
    fx = 22.5 * kx
    g.face([V(fx, -hw(fx), 3.0), V(fx, hw(fx), 3.0), V(fx, hw(fx), Z["top"]), V(fx, -hw(fx), Z["top"])], "white", D(1, 0), zr, 0.97)
    for y in (-0.62, -0.2, 0.22):
        w = hw(fx)
        g.face([V(fx + 0.03, y * w, 5.0), V(fx + 0.03, (y + 0.34) * w, 5.0), V(fx + 0.03, (y + 0.34) * w, 6.0), V(fx + 0.03, y * w, 6.0)], "glass", D(1, 0), zr, 0.8)
    # inner cabins behind the promenades: walls 1.5 m inside with lit windows, benches
    for lv, z0, z1, ops in ((0, 1.15, Z["d2"] - 0.42, lower), (1, Z["d2"] + 0.1, Z["top"] - 0.62, upper)):
        ca, cb = -0.74 * L2, 21.0 * kx
        yi = B2 - 1.5 * kx
        for sd in (-1, 1):
            g.face([V(ca, sd * yi, z0), V(cb, sd * yi, z0), V(cb, sd * yi, z1), V(ca, sd * yi, z1)], "white", D(0, sd), zr, 0.8)
            for o in ops:
                a, b = max(o[0], ca) + 0.5, min(o[1], cb) - 0.5
                m = max(1, int((b - a) / 1.9))
                for i in range(m):
                    p0, p1 = a + (b - a) * i / m + 0.15, a + (b - a) * (i + 1) / m - 0.15
                    if p1 - p0 > 0.4:
                        g.face([V(p0, sd * (yi + 0.02), z0 + 0.75), V(p1, sd * (yi + 0.02), z0 + 0.75),
                                V(p1, sd * (yi + 0.02), z1 - 0.35), V(p0, sd * (yi + 0.02), z1 - 0.35)], "glass", D(0, sd), zr, 0.9)
        g.face([V(ca, -yi, z0), V(ca, yi, z0), V(ca, yi, z1), V(ca, -yi, z1)], "white", D(-1, 0), zr, 0.75)
        for y in (-0.6, 0.1):
            g.face([V(ca - 0.02, y * yi, z0 + 0.1), V(ca - 0.02, (y + 0.5) * yi, z0 + 0.1), V(ca - 0.02, (y + 0.5) * yi, z1 - 0.3),
                    V(ca - 0.02, y * yi, z1 - 0.3)], "glass", D(-1, 0), zr, 0.9)
    # windows on the plating
    for lv, wins, z0, z1 in cfg["windows"]:
        for x, w in wins:
            x, w = x * kx, w * kx
            for sd in (-1, 1):
                y = sd * (B2 + 0.02)
                g.face([V(x, y, z0), V(x + w, y, z0), V(x + w, y, z1), V(x, y, z1)], "glass", D(0, sd), zr, 0.85)
                if detail >= 1 and kind == "big" and lv == 1:       # light frame bar under each big window
                    g.face([V(x, y * 1.002, z0 - 0.06), V(x + w, y * 1.002, z0 - 0.06), V(x + w, y * 1.002, z0), V(x, y * 1.002, z0)], "metal_light", D(0, sd), zr, 0.8)
    # rails and life rings: inside every open promenade and all round the sun deck
    F0 = life.Fr(ox, oy, oz, u[0], u[1])         # a = to starboard (-y), b = towards the bow

    def rail(xa, xb, z, h, ins, sw, m, rings):
        pts = [xa + (xb - xa) * i / m for i in range(m + 1)]
        for sd in (-1, 1):
            P_ = [V(x, sd * (hw(x) - ins), z) for x in pts]
            for zz in ((h, h * 0.55) if detail >= 1 else (h,)):
                for p, q in zip(P_, P_[1:]):
                    life.limb(g, WORLD, (p[0], p[1], p[2] + zz * kz), (q[0], q[1], q[2] + zz * kz), 0.05, sw, 1.0, zr)
            for p in P_:
                life.limb(g, WORLD, p, (p[0], p[1], p[2] + h * kz), 0.045, sw, 1.0, zr)
            if rings:
                k = max(1, int((xb - xa) / rings))
                for i in range(k):
                    x = xa + (xb - xa) * (i + 0.5) / k
                    y = hw(x) - ins + 0.07
                    dx = 0.2
                    sl = Vec(V(x + dx, sd * (hw(x + dx) - ins + 0.07), 0), V(x - dx, sd * (hw(x - dx) - ins + 0.07), 0))
                    c = V(x, sd * y, z + h * 0.62)
                    card(c, sl, sd, 0.72 * kz)

    def Vec(p, q):
        d = (p[0] - q[0], p[1] - q[1])
        m = math.hypot(*d)
        return (d[0] / m, d[1] / m)

    def card(c, t, sd, s):
        """Life ring on a rail: a card tangent t, facing outwards on side sd (and its back)."""
        out = (n[0] * sd, n[1] * sd)
        rt = (-out[1], out[0])
        if rt[0] * t[0] + rt[1] * t[1] < 0:
            t = (-t[0], -t[1])
        h = s / 2
        pts = [(c[0] - t[0] * h, c[1] - t[1] * h, c[2] - h), (c[0] + t[0] * h, c[1] + t[1] * h, c[2] - h),
               (c[0] + t[0] * h, c[1] + t[1] * h, c[2] + h), (c[0] - t[0] * h, c[1] - t[1] * h, c[2] + h)]
        lm_lib.lm_quad(g, pts, SLOT12, RING, 1.05, True)

    top = Z["top"]
    rail(-0.985 * L2, 21.5 * kx, top, 0.95, 0.12, "white", 18 if detail >= 1 else 10, 1.9 if detail >= 1 else 2.6)
    for o in lower + upper:
        z = 1.15 if o in lower else Z["d2"] + 0.1
        a, b = max(o[0], -0.985 * L2) + 0.25, o[1] - 0.25
        rail(a, b, z, 1.05, 0.22, "metal_light", max(2, int((b - a) / 2.2)), 2.1 if o in upper or o[0] < -0.5 * L2 else 0)
    for z, h in ((1.15, 1.05), (Z["d2"] + 0.1, 1.05), (top, 0.95)):       # rails across the stern
        y = hw(xs[0]) - 0.1
        for zz in (h, h * 0.55):
            life.limb(g, WORLD, V(xs[0] + 0.1, -y, z + zz), V(xs[0] + 0.1, y, z + zz), 0.05, "white", 1.0, zr)
    # sun deck: awning aft on posts, benches, the wheelhouse forward with its bridge wing, lifeboats, the funnel
    a0, a1 = cfg["awning"][0] * kx, cfg["awning"][1] * kx
    za = top + 2.15
    aw = [a0 + (a1 - a0) * i / 4 for i in range(5)]
    ya = lambda x: max(0.6, hw(x) - 0.7)
    for xa, xb in zip(aw, aw[1:]):
        for sg_, sh in ((1, 1.1), (-1, 0.65)):
            g.face([V(xa, -ya(xa), za + 0.01 * sg_), V(xb, -ya(xb), za + 0.01 * sg_), V(xb, ya(xb), za + 0.01 * sg_), V(xa, ya(xa), za + 0.01 * sg_)],
                   "metal_light", (0, 0, sg_), zr, sh)
        for sd in (-1, 1):
            g.face([V(xa, sd * (ya(xa) + 0.01), za - 0.22), V(xb, sd * (ya(xb) + 0.01), za - 0.22), V(xb, sd * (ya(xb) + 0.01), za + 0.02),
                    V(xa, sd * (ya(xa) + 0.01), za + 0.02)], "white", D(0, sd), zr, 1.0)
            life.limb(g, WORLD, V(xa, sd * ya(xa), top - 0.3), V(xa, sd * ya(xa), za), 0.07, "white", 1.0, zr)
    wx0, wx1, wy = 14.5 * kx, 20.5 * kx, B2 * 0.62
    wz = top + 2.35
    B = lambda x0, x1, y, z0, z1, sw, sh=1.0, skip="u": life.box(g, F0, -y, y, x0, x1, z0 * kz, z1 * kz, sw, sh, skip, zr)
    B(wx0, wx1, wy, top - 0.35, wz, "white")
    B(wx1 - 2.4 * kx, wx1 + 0.5, wy + 0.06, top + 1.0, top + 1.85, "glass", 0.8, "utk")
    B(wx0 - 0.3, wx1 + 0.8, wy + 0.45, wz, wz + 0.14, "white", 1.05, "")
    fxc, fa, fb = cfg["funnel"][0] * kx, cfg["funnel"][1] * kx, cfg["funnel"][2] * kx
    B(fxc - fa * 1.7, fxc + fa * 1.25, fb * 1.5, top - 0.35, top + 0.85, "white", 0.97)      # casing
    seg = 14 if detail >= 1 else 10

    def oval(x, z, a, b):
        return [V(x + a * math.cos(2 * math.pi * i / seg), b * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
    lv = [(0.85, 1.0, 0.0), (2.0, 0.985, -0.06), (4.25, 0.95, -0.17), (4.75, 0.94, -0.2)]     # height, size, rake
    for (h0, s0, r0), (h1, s1, r1), sw in zip(lv, lv[1:], ("orange", "white", "black")):
        p0, p1 = oval(fxc + r0 * fa, top + h0, fa * s0, fb * s0), oval(fxc + r1 * fa, top + h1, fa * s1, fb * s1)
        for i in range(seg):
            j = (i + 1) % seg
            t = 2 * math.pi * (i + 0.5) / seg
            g.face([p0[i], p0[j], p1[j], p1[i]], "mustard" if sw == "orange" else sw, D(math.cos(t) / fa, math.sin(t) / fb), zr, 1.0)
    g.face(oval(fxc - 0.2 * fa, top + 4.75, fa * 0.94, fb * 0.94), "metal", (0, 0, 1), zr, 0.7)
    for i in range(3):   # exhaust pipes
        c = V(fxc - 0.2 * fa + (i - 1) * fa * 0.45, 0, top + 4.75)
        life.limb(g, WORLD, c, (c[0] - u[0] * 0.3, c[1] - u[1] * 0.3, c[2] + 0.55 * kz), 0.26, "black", 1.3, zr)
    for sd in (-1, 1):   # the red crossed anchors on the white band
        s = 1.95 * kz
        rt = (-n[1] * sd, n[0] * sd)
        c = V(fxc - 0.11 * fa, sd * (fb * 0.97 + 0.05), top + 3.12)
        h = s / 2
        pts = [(c[0] - rt[0] * h, c[1] - rt[1] * h, c[2] - h), (c[0] + rt[0] * h, c[1] + rt[1] * h, c[2] - h),
               (c[0] + rt[0] * h, c[1] + rt[1] * h, c[2] + h), (c[0] - rt[0] * h, c[1] - rt[1] * h, c[2] + h)]
        lm_lib.lm_quad(g, pts, SLOT12, ANCHOR, 1.0)
        # the ship's name on the bow
        nx = 26.8 * kx
        w = 4.6 * kx
        q0, q1 = nx - w / 2, nx + w / 2
        a, b = (q0, q1) if (rt[0] * u[0] + rt[1] * u[1]) > 0 else (q1, q0)
        hh = w * name_rect[3] / name_rect[2]
        off = 0.06
        n_ = 6                                   # wrapped round the hull's curve
        for i in range(n_):
            c0, c1 = a + (b - a) * i / n_, a + (b - a) * (i + 1) / n_
            sub_ = (name_rect[0] + name_rect[2] * i / n_, name_rect[1], name_rect[2] / n_, name_rect[3])
            yy = lambda x: sd * (shell_y(x) + off)
            lm_lib.lm_quad(g, [V(c0, yy(c0), 2.55), V(c1, yy(c1), 2.55), V(c1, yy(c1), 2.55 + hh / kz), V(c0, yy(c0), 2.55 + hh / kz)],
                           name_slot, sub_, 1.0)
        # a lifeboat in its davits
        bx = cfg["boat"] * kx
        by = sd * (B2 * 0.62)
        if kind == "big":
            by = sd * (B2 * 0.72)
        prof = [(-1.9, 0.12, 0.35), (-1.3, 0.62, 0.0), (1.3, 0.62, 0.0), (1.9, 0.12, 0.35)]
        zt = top + 0.75
        for (x0, w0, l0), (x1, w1, l1) in zip(prof, prof[1:]):
            for s2 in (-1, 1):
                g.face([V(bx + x0, by, zt - 0.62 + l0), V(bx + x1, by, zt - 0.62 + l1), V(bx + x1, by + s2 * w1, zt), V(bx + x0, by + s2 * w0, zt)],
                       "orange", D(0, s2, -0.4), zr, 1.0)
                g.face([V(bx + x0, by + s2 * w0, zt), V(bx + x1, by + s2 * w1, zt), V(bx + x1, by, zt + 0.42 - l1 * 0.6), V(bx + x0, by, zt + 0.42 - l0 * 0.6)],
                       "orange", D(0, s2 * 0.5, 1), zr, 1.12)
        for x0 in (-1.2, 1.2):
            life.limb(g, WORLD, V(bx + x0, by - sd * 0.75, top - 0.3), V(bx + x0, by - sd * 0.6, zt + 1.0), 0.12, "white", 1.0, zr)
            life.limb(g, WORLD, V(bx + x0, by - sd * 0.6, zt + 1.0), V(bx + x0, by + sd * 0.1, zt + 0.95), 0.1, "white", 1.0, zr)
    # buff masts with yards; the signal mast is raked aft
    mx, mh, rk = cfg["mast"][0] * kx, cfg["mast"][1], cfg["mast"][2]
    base, tip = V(mx, 0, top + 0.6), V(mx + rk * mh, 0, mh)
    pt = lambda t, y: (base[0] + (tip[0] - base[0]) * t + n[0] * y, base[1] + (tip[1] - base[1]) * t + n[1] * y, base[2] + (tip[2] - base[2]) * t)
    life.limb(g, WORLD, pt(0, 0), pt(0.62, 0), 0.5 * kz, "mustard", 1.0, zr)
    life.limb(g, WORLD, pt(0.6, 0), pt(1, 0), 0.24 * kz, "mustard", 1.0, zr)
    for t, w in ((0.45, 1.3), (0.62, 1.7), (0.8, 1.2)):
        life.limb(g, WORLD, pt(t, -w), pt(t, w), 0.13, "mustard", 1.0, zr)
    x, h = cfg["fore"][0] * kx, cfg["fore"][1]
    life.limb(g, WORLD, V(x, 0, 3.0), V(x - 0.25, 0, h), 0.2, "mustard", 1.0, zr)
    life.limb(g, WORLD, V(x - 0.2, -0.8, h * 0.82), V(x - 0.2, 0.8, h * 0.82), 0.1, "mustard", 1.0, zr)
    for a, b in ((V(x - 0.25, 0, h), tip), (tip, V(-0.96 * L2, 0, top + 2.6))):     # the dressing line's stays
        life.limb(g, WORLD, a, b, 0.03, "metal", 1.0, zr)
    # passengers
    spots = []
    for o in lower + upper:
        z = 1.15 if o in lower else Z["d2"] + 0.1
        a, b = max(o[0], -0.9 * L2) + 0.9, o[1] - 0.9
        m = max(1, int((b - a) / 1.7))
        for i in range(m):
            spots.append((a + (b - a) * (i + 0.5) / m + r.uniform(-0.2, 0.2), z, "stand" if o in upper or r.random() < 0.3 else "sit", 0.75))
    m = 9
    for i in range(m):
        spots.append(((-0.86 + 1.0 * i / m) * L2, top - 0.35, "stand", 0.6))
    r.shuffle(spots)
    for i, (x, z, pose, ins) in enumerate(spots[:people]):
        sd = 1 if i % 2 else -1
        p = V(x, sd * (hw(x) - ins), z)
        F = life.Fr(p[0], p[1], p[2], n[0] * sd + u[0] * r.uniform(-0.4, 0.4), n[1] * sd + u[1] * r.uniform(-0.4, 0.4))
        if detail >= 1:
            life.person(g, F, r, pose, hat="scarf" if r.random() < 0.2 else None, seg=5)
        else:
            life.person_lite(g, F, r, pose)
    return dict(V=V, D=D, hw=hw, stern=V(-0.985 * L2, 0, top), top=top)
