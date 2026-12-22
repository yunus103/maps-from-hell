# Plan of the Kadırgalar / Bayıldım hairpin (pure Python, no bpy): centrelines from city.json, the island between the
# two streets and the park wall line. Blender XY; (s, l) = arclength along an edge and lateral, left of a->b positive.
# Used by build_stadium_corner.py.
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
CITY = json.load(open(os.path.join(ROOT, "public", "map", "besiktas", "city.json"), encoding="utf-8"))
CURB = 0.15


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Edge:
    def __init__(self, i):
        e = CITY["edges"][i]
        self.p = [(q[0], -q[2], q[1]) for q in e["pts"]]
        self.h = e["width"] / 2
        self.s = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.s.append(self.s[-1] + math.dist(a[:2], b[:2]))
        self.L = self.s[-1]

    def _seg(self, s):
        s = min(max(s, 0.0), self.L)
        for i in range(len(self.s) - 1):
            if s <= self.s[i + 1] or i == len(self.s) - 2:
                return i, (s - self.s[i]) / max(1e-9, self.s[i + 1] - self.s[i])

    def pos(self, s):
        i, t = self._seg(s)
        return tuple(lerp(self.p[i][k], self.p[i + 1][k], t) for k in range(3))

    def tan(self, s):
        """Direction at s: vertex tangents (mean of both segments) interpolated along the segment."""
        i, t = self._seg(s)
        vt = lambda k: self._dir(max(k - 1, 0), min(k + 1, len(self.p) - 1))
        a, b = vt(i), vt(i + 1)
        x, y = lerp(a[0], b[0], t), lerp(a[1], b[1], t)
        n = math.hypot(x, y)
        return x / n, y / n

    def _dir(self, i, j):
        x, y = self.p[j][0] - self.p[i][0], self.p[j][1] - self.p[i][1]
        n = math.hypot(x, y)
        return x / n, y / n

    def at(self, s, l, dz=0.0):
        p, t = self.pos(s), self.tan(s)
        return (p[0] - t[1] * l, p[1] + t[0] * l, p[2] + dz)

    def project(self, q):
        """(s, lateral, z) of the nearest centreline point."""
        best = None
        for i in range(len(self.p) - 1):
            a, b = self.p[i], self.p[i + 1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            n2 = dx * dx + dy * dy
            t = min(max(((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / n2, 0.0), 1.0)
            c = (a[0] + dx * t, a[1] + dy * t)
            d = math.dist(c, q[:2])
            if best is None or d < best[0]:
                side = dx * (q[1] - a[1]) - dy * (q[0] - a[0])
                best = (d, lerp(self.s[i], self.s[i + 1], t), math.copysign(d, side), lerp(a[2], b[2], t))
        return best[1:]


E16, E17, E18 = Edge(16), Edge(17), Edge(18)

# Kadırgalar is straight: frame (s along node 2 -> node 16, r = lateral to the right, towards the hairpin)
_o, _e = E17.p[0], E17.p[-1]
UX, UY = (_e[0] - _o[0]) / E17.L, (_e[1] - _o[1]) / E17.L


def W(s, r):
    return (_o[0] + UX * s + UY * r, _o[1] + UY * s - UX * r)


def SR(p):
    d = (p[0] - _o[0], p[1] - _o[1])
    return d[0] * UX + d[1] * UY, d[0] * UY - d[1] * UX


def z17(s):
    return E17.pos(s)[2]


# ---------------------------------------------------------------- the island between the streets
S0 = 108.0          # south-east end: from here on the old pavement stays as shipped
S_WALL = 137.0      # up to here the island's avenue side is a retaining wall, beyond it a kerb
E18_S = [20.0 + 0.5 * k for k in range(160)]


def e18_r(s, l):
    """r (avenue frame) of the return leg's line at lateral l where it crosses avenue station s."""
    best = None
    prev = None
    for q in E18_S:
        a = SR(E18.at(q, l))
        if prev and (prev[0] - s) * (a[0] - s) <= 0 and prev[0] != a[0]:
            t = (s - prev[0]) / (a[0] - prev[0])
            r = lerp(prev[1], a[1], t)
            best = r if best is None else min(best, r)
        prev = a
    return best


def kerb_a(s):
    """Avenue-side edge of the island (r): the avenue's own 6.5 m, pinched to 5.0 where the streets are closest.
    It starts on the outer edge of the shipped pavement strip (r 5.99 at S0)."""
    if s < 120:
        return max(5.0, 5.99 - 0.37 * (s - S0))
    return 5.0 + 1.5 * smooth(131.0, 142.5, s)


# Parking bay: the game parks a car on the avenue here (lane slot at s 130, r 4.5-6.3), so the strip steps back behind it.
BAY = (126.2, 134.2)
BAY_R, BAY_B = 6.42, 7.0


def in_bay(s):
    return BAY[0] <= s <= BAY[1]


def wall_a(s):
    """Outer face of the strip's retaining wall."""
    return BAY_R if in_bay(s) else kerb_a(s)


def kerb_b(s):
    """Edge towards the return leg (r): 5 m off its centreline, at least 1.75 m of strip."""
    bay = smooth(BAY[0] - 2.5, BAY[0], s) * (1 - smooth(BAY[1], BAY[1] + 2.5, s))
    return max(e18_r(s, -5.0), kerb_a(s) + 1.75, BAY_B * bay)


def arc(c, r, a0, a1, n):
    return [(c[0] + r * math.cos(lerp(a0, a1, k / n)), c[1] + r * math.sin(lerp(a0, a1, k / n))) for k in range(n + 1)]


def _isect(p, d, q, e):
    k = d[0] * e[1] - d[1] * e[0]
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / k
    return (p[0] + d[0] * t, p[1] + d[1] * t)


def fillet(a, c, b, r, n):
    """Arc of radius r in the corner a-c-b."""
    u = (a[0] - c[0], a[1] - c[1])
    v = (b[0] - c[0], b[1] - c[1])
    lu, lv = math.hypot(*u), math.hypot(*v)
    u, v = (u[0] / lu, u[1] / lu), (v[0] / lv, v[1] / lv)
    ang = math.acos(max(-1, min(1, u[0] * v[0] + u[1] * v[1])))
    d = r / math.tan(ang / 2)
    m = (u[0] + v[0], u[1] + v[1])
    lm = math.hypot(*m)
    o = (c[0] + m[0] / lm * r / math.sin(ang / 2), c[1] + m[1] / lm * r / math.sin(ang / 2))
    t0 = (c[0] + u[0] * d, c[1] + u[1] * d)
    t1 = (c[0] + v[0] * d, c[1] + v[1] * d)
    a0 = math.atan2(t0[1] - o[1], t0[0] - o[0])
    a1 = math.atan2(t1[1] - o[1], t1[0] - o[0])
    while a1 - a0 > math.pi:
        a1 -= 2 * math.pi
    while a1 - a0 < -math.pi:
        a1 += 2 * math.pi
    return arc(o, r, a0, a1, n)


def island_outline():
    """Kerb line, clockwise seen from above from the SE end on the avenue side: avenue kerb, junction nose, climbing
    leg, hairpin tip, return leg (each a list of points)."""
    av = [W(s, kerb_a(s)) for s in (S0, 109.0, 110.0, 110.7, 112.5, *_steps(114.0, BAY[0], 1.7))]
    av += [W(s, BAY_R) for s in _steps(*BAY, 1.6)]
    av += [W(s, kerb_a(s)) for s in _steps(BAY[1], 142.6, 1.5)] + [W(144.5, 6.5)]
    up0, up1 = E18.at(8.0, -5.0)[:2], E18.at(13.0, -4.75)[:2]     # climbing leg, tapering to the tip
    du = (up1[0] - up0[0], up1[1] - up0[1])
    ca = _isect(W(100, 6.5), (UX, UY), up0, du)
    nose = fillet(W(146.0, 6.5), ca, up1, 2.3, 9)
    r0, r1 = E18.at(35.0, -4.75)[:2], E18.at(41.0, -5.0)[:2]       # return leg
    cb = _isect(up0, du, r0, (r1[0] - r0[0], r1[1] - r0[1]))
    tip = fillet(up0, cb, r1, 1.1, 9)
    back = [r1]
    s = SR(r1)[0] - 1.5
    while s > S0 + 0.6:
        back.append(W(s, kerb_b(s)))
        s -= 1.6
    back.append(W(S0, kerb_b(S0)))
    return av, nose, tip, back


def z18(p):
    """Bayıldım's height at p, blended over the whole bend: beside the island's tip the nearest station jumps from the
    climbing to the returning leg."""
    if not (p[0] < -362 and p[1] > -8):
        return E18.project(p)[2]
    w = [(1.0 / (0.05 + math.dist(p, E18.pos(s)[:2])) ** 6, E18.pos(s)[2]) for s in range(4, 49)]
    return sum(a * z for a, z in w) / sum(a for a, _ in w)


def island_z(p):
    """Height of the island's pavement: kerb height over the return leg along the strip, blended to the avenue's kerb
    where both edges are kerbs."""
    s, r = SR(p)
    zb = z18(p) + CURB
    if s < S_WALL:
        return zb
    za = z17(min(s, E17.L)) + CURB
    q = E18.project(p)
    da, db = max(r - 6.5, 0.0), max(abs(q[1]) - 5.0, 0.0)
    z = (za * db + zb * da) / (da + db) if da + db > 1e-6 else zb
    return lerp(zb, z, smooth(S_WALL, S_WALL + 5.0, s))


def dist_poly(p, pts):
    best = 1e9
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n2 = dx * dx + dy * dy or 1e-12
        t = min(max(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2, 0), 1)
        best = min(best, math.dist(p, (a[0] + dx * t, a[1] + dy * t)))
    return best


def inside(p, poly):
    x, y = p[0], p[1]
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def _steps(a, b, step):
    n = max(1, round(abs(b - a) / step))
    return [a + (b - a) * k / n for k in range(n + 1)]


def _round(pts):
    """One pass of corner cutting on an open run of points."""
    out = [pts[0]]
    for p, q in zip(pts, pts[1:]):
        out += [(lerp(p[0], q[0], t), lerp(p[1], q[1], t)) for t in (0.25, 0.75)]
    return out + [pts[-1]]


# ---------------------------------------------------------------- the corner where the two streets part (south tip)
# Building lines of both streets, taken from the neighbours that stay (553 on Kadırgalar, 550 on Bayıldım); T0 is where
# they meet, d runs from T0 back between the houses, f across from Bayıldım to Kadırgalar.
AV0, LG0 = (-337.0, -58.84), (-335.14, -52.9)
_av, _lg = (-0.5775, 0.8164), (-0.9551, 0.2962)
T0 = _isect(AV0, _av, LG0, _lg)
_m = math.hypot(_av[0] + _lg[0], _av[1] + _lg[1])
TE = ((_av[0] + _lg[0]) / _m, (_av[1] + _lg[1]) / _m)
TF = (-TE[1], TE[0])


def TIP(d, f):
    return (T0[0] - TE[0] * d + TF[0] * f, T0[1] - TE[1] * d + TF[1] * f)


def tip_df(p):
    v = (p[0] - T0[0], p[1] - T0[1])
    return -(v[0] * TE[0] + v[1] * TE[1]), v[0] * TF[0] + v[1] * TF[1]


def planter_outlines():
    """Outer faces of the two walled beds, south-east strip and nose: [(point, wall goes down to the avenue)]."""
    end = lambda s: W(s, kerb_b(s) - 0.42)
    se = [(W(s, kerb_a(s)), True) for s in (S0 + 0.35, 109.2, 110.7, 112.5, *_steps(114.0, BAY[0], 1.7))]
    se += [(end(BAY[0]), True)] + [(end(s), False) for s in _steps(BAY[0] - 1.7, S0 + 0.35, 1.75)]
    nw = [(W(s, kerb_a(s)), True) for s in _steps(BAY[1], S_WALL, 1.27)]
    nose = [W(s, kerb_a(s) + d) for s, d in ((138.6, 0.25), (140.2, 0.5), (142.0, 1.05), (144.0, 1.4), (146.6, 1.6))]
    nose += [W(148.2, 8.6), W(149.2, 9.5)]     # paved landing at the zebra
    nose += [E18.at(s, l)[:2] for s, l in ((10.4, -6.5), (12.4, -6.2), (14.6, -6.1), (16.2, -6.2))]
    nose += [W(s, kerb_b(s) - d) for s, d in ((151.6, 1.5), (149.5, 1.1), (147.0, 1.05), (144.5, 1.05), (142.0, 1.05), (140.0, 1.0),
                                              (138.0, 0.85), (136.0, 0.55))]
    nw += [(p, False) for p in _round(nose)] + [(end(BAY[1]), True)]
    return [se, nw]
