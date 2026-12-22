"""Everything that dresses the pilot street: hanging signs, awnings, AC units, dishes, plants, laundry, cables, the simit
cart, cats, shop crates and doorway clutter. First the parametric props, then the hand placement per house (build())."""
from contextlib import contextmanager
import math
import random

import bpy

from core import Frame, G, add, cross, dot, mix, mul, norm, srgb, sub
import ground
import houses

TAU = 2 * math.pi


# ---- frames and primitives ---------------------------------------------------------------------------------------------
class Tilt:
    """Child frame with a free orientation (ex, ey: its axes in the parent) for wheels, dishes and leaning things."""
    def __init__(self, parent, o, ex, ey):
        ex, ez = norm(ex), norm(cross(ex, ey))
        self.p, self.o, self.ax = parent, o, (ex, cross(ez, ex), ez)

    def _r(self, d):
        x, y, z = self.ax
        return tuple(x[i] * d[0] + y[i] * d[1] + z[i] * d[2] for i in range(3))

    def __call__(self, p):
        return self.p(add(self.o, self._r(p)))

    def dir(self, d):
        return self.p.dir(self._r(d))

    def sub(self, x, y, z, yaw=0.0):
        c, s = math.cos(yaw), math.sin(yaw)
        return Tilt(self, (x, y, z), (c, s, 0), (-s, c, 0))


@contextmanager
def at(g, x, y, z, yaw=0.0, ex=None, ey=None):
    """Draw in a child frame of the current one."""
    old = g.f
    g.f = Tilt(old, (x, y, z), ex, ey) if ex else old.sub(x, y, z, yaw)
    try:
        yield g
    finally:
        g.f = old


def lerp(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def sheet(g, P, cell='plain', col='white', uv=None, k=1.0, back=.8, gap=.006):
    """Two-sided smooth cloth over a grid of points P[row][column], rows downwards, columns to the right for somebody
    looking at the front. uv: (columns, rows) per atlas cell. col, k: value or function (row, column). back: brightness
    of the reverse side."""
    nr, nc = len(P), len(P[0])

    def nv(i, j):
        a = sub(P[i][min(j + 1, nc - 1)], P[i][max(j - 1, 0)])
        b = sub(P[max(i - 1, 0)][j], P[min(i + 1, nr - 1)][j])
        return norm(cross(a, b))
    N = [[nv(i, j) for j in range(nc)] for i in range(nr)]
    for i in range(nr - 1):
        for j in range(nc - 1):
            ij = [(i + 1, j), (i + 1, j + 1), (i, j + 1), (i, j)]
            c = col(i, j) if callable(col) else col
            ks = [k(*q) if callable(k) else k for q in ij]
            q = None
            if uv:
                u0, v0 = (j % uv[0]) / uv[0], (i % uv[1]) / uv[1]
                u1, v1 = u0 + 1 / uv[0], v0 + 1 / uv[1]
                q = [(u0, 1 - v1), (u1, 1 - v1), (u1, 1 - v0), (u0, 1 - v0)]
            ns = [N[a][b] for a, b in ij]
            g.face([P[a][b] for a, b in ij], cell, c, uv=q, k=ks, normals=ns)
            if back:
                g.face([sub(P[a][b], mul(N[a][b], gap)) for a, b in reversed(ij)], cell, c, uv=q and q[::-1],
                       k=[v * back for v in reversed(ks)], normals=[mul(n, -1) for n in reversed(ns)])


def blob(g, c, r, col='white', n=8, m=5, k=None, cell='plain'):
    """Ellipsoid. r: radius or three. k: brightness function of the height -1..1 (default: a soft top light)."""
    r = r if isinstance(r, (tuple, list)) else (r, r, r)
    k = k or (lambda h: .86 + .2 * h)

    def pt(i, j):
        a, t = math.pi * i / m - math.pi / 2, TAU * j / n
        d = (math.cos(a) * math.cos(t), math.cos(a) * math.sin(t), math.sin(a))
        return add(c, (d[0] * r[0], d[1] * r[1], d[2] * r[2])), norm((d[0] / r[0], d[1] / r[1], d[2] / r[2])), k(d[2])
    for i in range(m):
        for j in range(n):
            q = [pt(i, j), pt(i, j + 1), pt(i + 1, j + 1), pt(i + 1, j)]
            q = q[1:] if i == 0 else q[:3] if i == m - 1 else q
            g.face([p[0] for p in q], cell, col, k=[p[2] for p in q], normals=[p[1] for p in q])


def torus(g, c, axis, R, r, n=14, m=6, col='white', cell='plain', k=None, a0=0.0, a1=TAU, squash=1.0):
    """Ring around `axis`. k: function (angle round the tube: 0 outside, pi / 2 along the axis)."""
    axis = norm(axis)
    a = norm(cross(axis, (0, 0, 1) if abs(axis[2]) < .9 else (1, 0, 0)))
    b = cross(axis, a)
    k = k or (lambda t: 1.0)

    def pt(i, j):
        t, s = a0 + (a1 - a0) * i / n, TAU * j / m
        d = add(mul(a, math.cos(t)), mul(b, math.sin(t)))
        nn = add(mul(d, math.cos(s)), mul(axis, math.sin(s)))
        return add(add(c, mul(d, R + r * math.cos(s))), mul(axis, r * squash * math.sin(s))), nn, k(s)
    for i in range(n):
        for j in range(m):
            q = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]
            g.face([p[0] for p in q], cell, col, k=[p[2] for p in q], normals=[p[1] for p in q], nrm=q[0][1])


def disc(g, c, axis, r, n=10, col='white', k=1.0, cell='plain'):
    axis = norm(axis)
    a = norm(cross(axis, (0, 0, 1) if abs(axis[2]) < .9 else (1, 0, 0)))
    b = cross(axis, a)
    g.face([add(c, add(mul(a, r * math.cos(TAU * i / n)), mul(b, r * math.sin(TAU * i / n)))) for i in range(n)],
           cell, col, k=k, nrm=axis)


def bar(g, a, b, w, h=None, col='wood_mid', cell='wood', k=1.0, up=(0, 0, 1), ch=0.0):
    """Square timber from a to b, w wide and h high."""
    d = sub(b, a)
    l = math.sqrt(dot(d, d))
    ex = norm(d)
    ey = cross(up, ex) if abs(dot(ex, norm(up))) < .98 else (0, 1, 0)
    h = h or w
    with at(g, *a, ex=ex, ey=ey):
        g.box(0, l, -w / 2, w / 2, -h / 2, h / 2, cell, col, ch=ch, k=k)


# ---- hanging signs -------------------------------------------------------------------------------------------------------
RIM = (0xD9A23C, 0x6A5CC0, 0x4E8A4C, 0xD39B38, 0xB8382F, 0xE2C079, 0x7FA85A, 0x3C57A8, 0xA8362E, 0x8C68B4, 0x5E9150, 0x8A5A3E, 0xA06A42, 0xD39B38,
       0x3C8C8C, 0xDE7C66)   # of the painted board frames


def sign(g, x, z, i, w=1.2, out=.1, swing=0.0, iron='iron', scroll=True, y0=0.0, arm=True):
    """Trade sign i (atlas cell blade<i>) at right angles to the wall at local x, bottom edge at height z; y0: wall.
    arm=False: only two short hooks, for a board under a balcony slab."""
    h = w * .75
    f, m, col = .04, .032, RIM[i]
    top = z + h
    with at(g, x, y0 - out - w / 2, z, yaw=swing):
        if not g.detail:
            for s in (-1, 1):
                ys = (w / 2, -w / 2) if s < 0 else (-w / 2, w / 2)
                g.face([(s * .02, ys[0], 0), (s * .02, ys[1], 0), (s * .02, ys[1], h), (s * .02, ys[0], h)], f'blade{i}',
                       uv=[(0, 0), (1, 0), (1, 1), (0, 1)], nrm=(s, 0, 0))
            return
        # rounded rim: outline (y, z) with three points per corner
        o = []
        for cy, cz, a in ((w / 2 - .06, h - .06, 0), (-w / 2 + .06, h - .06, 90), (-w / 2 + .06, .06, 180), (w / 2 - .06, .06, 270)):
            for d in (0, 45, 90):
                t = math.radians(a + d)
                o.append(((cy, cz), (math.cos(t), math.sin(t))))

        def ring(r, x):   # r: distance outwards from the corner centres
            return [(x, c[0] + q[0] * r, c[1] + q[1] * r) for c, q in o]
        for s in (-1, 1):
            rings = [ring(.06, 0), ring(.06, s * m * .55), ring(.045, s * m), ring(.06 - f, s * m), ring(.06 - f, s * .02)]
            kk = [(.92, .92), (1.0, 1.2), (1.1, 1.0), (.7, .55)]
            for q, r, (k0, k1) in zip(rings, rings[1:], kk):
                for a in range(12):
                    b = (a + 1) % 12
                    shade = 1 + .12 * o[a][1][1]
                    g.face([q[a], q[b], r[b], r[a]], 'plain', col, k=[k0 * shade, k0 * shade, k1 * shade, k1 * shade],
                           nrm=add((s * .6, 0, 0), (0, o[a][1][0] + o[b][1][0], o[a][1][1] + o[b][1][1])) if q is not rings[3]
                           else (0, -o[a][1][0] - o[b][1][0], -o[a][1][1] - o[b][1][1]))
            e = .06 - f
            p = [(s * .02, -w / 2 + f, f), (s * .02, w / 2 - f, f), (s * .02, w / 2 - f, h - f), (s * .02, -w / 2 + f, h - f)]
            uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
            if s < 0:
                uv = [(1 - u, v) for u, v in uv]
            g.face(p, f'blade{i}', uv=uv, nrm=(s, 0, 0), k=[.94, .94, 1.03, 1.03])
        for q in (-w * .3, w * .3):
            g.tube([(0, q, h - .01), (0, q, h + (.11 if arm else .05))], .012, 4, 'plain', iron)
            g.box(-.022, .022, q - .03, q + .03, h - .005, h + .03, 'plain', iron, ch=.006, skip='d')
    if not arm:
        return
    a = top + .12
    tip = y0 - out - w - .04
    g.tube([(x, y0, a), (x, tip, a)], .022, 5, 'plain', iron, k=1.15)
    blob(g, (x, tip - .02, a), .042, iron, 6, 4, k=lambda h: 1.3 + .5 * h)
    g.box(x - .045, x + .045, y0 - .025, y0, a - .16, a + .1, 'plain', iron, ch=.01, skip='b')
    if scroll:   # a snail of flat iron riding on the arm, or a plain curved strut under it
        if i % 3:
            r0 = .13
            c = (x, y0 - .19, a + .012 + r0)
            pts = [(x, y0 - .01, a + .3), (x, y0 - .05, a + .16)]
            for t in range(13):
                u = t / 12
                ang, r = math.pi * (1.12 - 2.9 * u) + math.pi, r0 * (1 - .66 * u)
                pts.append((x, c[1] - math.cos(ang) * -r, c[2] + math.sin(ang) * r))
            g.box(x - .03, x + .03, y0 - .02, y0, a + .08, a + .34, 'plain', iron, skip='b')
            g.tube(pts, .015, 4, 'plain', iron, k=1.15)
        else:
            g.tube([(x, y0, a - .3), (x, y0 - .05, a - .27), (x, y0 - .085, a - .17), (x, y0 - .11, a - .07), (x, y0 - .17, a - .01)], .015, 4, 'plain', iron, k=1.15)


# ---- awnings ---------------------------------------------------------------------------------------------------------------
def awning(g, x0, x1, z, d=1.3, drop=.55, cell='stripe0', col='white', second=None, scallop=.17, sides=False, frame='iron', y0=0.0,
           tilt=0.0):
    """Cloth awning over a shopfront from the wall at height z, d metres out and `drop` lower at the front. second: colour
    of every other stripe (then the cell should be 'plain'). tilt: one front corner hangs lower by this much."""
    w = x1 - x0
    n = max(3, round(w / (.22 if second else .25)))
    if not n % 2:
        n += 1
    rows = 5 if g.detail else 1
    if not g.detail:
        n = 1
    arms = 2 if w < 2.6 else 3

    def p(u, t):   # u along the wall 0..1, t from the wall to the front 0..1
        bay = u * (arms - 1) % 1
        sag = (.05 * math.sin(math.pi * t) + .035 * t * math.sin(math.pi * bay)) if g.detail else 0
        return (x0 + w * u, y0 - .05 - (d - .05) * t, z - (drop + tilt * u) * t - sag)
    P = [[p(j / n, i / rows) for j in range(n + 1)] for i in range(rows + 1)]
    c = (lambda i, j: second if j % 2 else col) if second else col
    k = (lambda i, j: (1.06 - .12 * i / rows) * (.97 + .05 * (j % 2)))
    u = cell != 'plain'

    def quad_uv(j):   # the painted cloth has four stripes per cell: one per column, so the tongues match them
        return (j % 4 / 4, (j % 4 + 1) / 4) if g.detail else (0, 1)
    _cloth(g, P, cell, c, k, quad_uv if u else None)
    if not g.detail:
        return
    # valance: one rounded tongue per column
    for j in range(n):
        a, b = P[-1][j], P[-1][j + 1]
        cc = c(0, j) if second else col
        zt, xa, xb = (a[2] + b[2]) / 2, a[0], b[0]
        y = a[1] - .004
        out = .02 * math.sin(j * 2.1)
        s = [(xa, y, a[2]), (xa, y - .01, zt - scallop * .55)]
        for q in range(1, 4):
            t = math.pi * q / 4
            s.append(((xa + xb) / 2 - math.cos(t) * (xb - xa) / 2, y - .014 - out, zt - scallop * (.55 + .45 * math.sin(t))))
        s += [(xb, y - .01, zt - scallop * .55), (xb, y, b[2])]
        kk = [1.08, .98, .9, .88, .9, .98, 1.08]
        uv = None
        if u:
            ua, ub = quad_uv(j)
            uv = [(ua + (ub - ua) * (q[0] - xa) / (xb - xa), max(0, 1 - (zt - q[2]))) for q in s]
            uv = [(min(max(e, 0), 1), min(max(f, 0), 1)) for e, f in uv]
        g.face(s, cell, cc, uv=uv, k=kk, nrm=(0, -1, 0))
        g.face([(q[0], q[1] + .008, q[2]) for q in s], cell, cc, uv=uv, k=[v * .66 for v in kk], nrm=(0, 1, 0))
    if sides:
        for e, sx in ((0, -1), (n, 1)):
            cc = c(0, 0) if second else col
            tri = [(P[0][e][0], y0 - .03, z - .02), P[2][e], P[-1][e], (P[-1][e][0], P[-1][e][1] + .03, P[-1][e][2] - .1),
                   (P[0][e][0], y0 - .03, z - drop * .55)]
            tri = [(q[0] + sx * .004, q[1], q[2]) for q in tri]
            g.face(tri, 'plain', cc, k=[1, .95, .92, .85, .85], nrm=(sx, 0, 0))
            g.face([(q[0] - sx * .01, q[1], q[2]) for q in tri], 'plain', cc, k=.62, nrm=(-sx, 0, 0))
    g.box(x0 - .03, x1 + .03, y0 - .09, y0, z - .05, z + .07, 'plain', frame, ch=.02, skip='b')
    fr = [p(0, 1), p(1, 1)]
    g.tube([(q[0] + s, q[1] + .035, q[2] - .07) for q, s in zip(fr, (-.03, .03))], .02, 5, 'plain', frame, caps=True, k=1.1)
    for a in range(arms):
        e = p(a / (arms - 1), 1)
        xx = min(max(e[0], x0 + .06), x1 - .06)
        g.tube([(xx, y0, z - drop - .42), (xx, e[1] + .04, e[2] - .07)], .014, 4, 'plain', frame)


def _cloth(g, P, cell, col, k, quad_uv):
    """sheet() for awnings: stripes keep their own horizontal texture range."""
    if quad_uv is None:
        return sheet(g, P, cell, col, k=k, back=.62)
    rows = len(P) - 1
    for j in range(len(P[0]) - 1):
        a, b = quad_uv(j)
        strip = [[r[j], r[j + 1]] for r in P]
        nn = norm(cross(sub(strip[0][1], strip[0][0]), sub(strip[0][0], strip[-1][0])))
        for i in range(rows):
            q = [strip[i + 1][0], strip[i + 1][1], strip[i][1], strip[i][0]]
            uv = [(a, 1 - (i + 1) / rows), (b, 1 - (i + 1) / rows), (b, 1 - i / rows), (a, 1 - i / rows)]
            uv = [(min(max(e, 0), 1), f) for e, f in uv]
            ks = [k(i + 1, j), k(i + 1, j), k(i, j), k(i, j)]
            g.face(q, cell, col, uv=uv, k=ks, nrm=nn)
            g.face([sub(e, mul(nn, .006)) for e in q], cell, col, uv=uv, k=[v * .62 for v in ks], nrm=mul(nn, -1))


# ---- wall machinery --------------------------------------------------------------------------------------------------------
def ac(g, x, y, z, col='offwhite', hose=1, w=.8, tint=1.0, yaw=0.0):
    """Outdoor AC unit, back to the wall at (x, y), underside at z. hose: side of the pipe (-1, 1, 0 = none)."""
    d, h = .3, w * .82
    with at(g, x, y, z, yaw):
        if not g.detail:
            return
        f = -.09 - d
        g.box(-w / 2, w / 2, f, -.09, 0, h, 'plain', col, ch=.028, k=.97 * tint)
        c = .04
        g.box(-w / 2 + c, w / 2 - c, f - .01, f, c, h - c, 'plain', col, skip='fb', k=.85 * tint)
        p = [(-w / 2 + c, f - .01, c), (w / 2 - c, f - .01, c), (w / 2 - c, f - .01, h - c), (-w / 2 + c, f - .01, h - c)]
        g.face(p, 'ac', col, uv=[(.03, .07), (.97, .07), (.97, .93), (.03, .93)], k=[.95, .95, 1.03, 1.03])
        g.box(-w / 2 - .012, w / 2 + .012, f - .012, -.078, h - .02, h + .016, 'plain', col, ch=.012, k=1.04 * tint)
        for q in range(4):   # side louvres
            zz = h * (.3 + .12 * q)
            g.box(w / 2, w / 2 + .008, -.32, -.17, zz, zz + .025, 'plain', 0x8E8C92, skip='lb')
            g.box(-w / 2 - .008, -w / 2, -.32, -.17, zz, zz + .025, 'plain', 0x8E8C92, skip='rb')
        for s in (-1, 1):
            q = s * w * .32
            g.box(q - .02, q + .02, f + .03, 0, -.035, 0, 'plain', 'pipe', k=.8, skip='b')
            g.box(q - .02, q + .02, -.03, 0, -.27, -.035, 'plain', 'pipe', k=.72, skip='bt')
        if hose:
            e = hose * w / 2
            g.box(min(e, e + hose * .05), max(e, e + hose * .05), -.27, -.15, h * .16, h * .42, 'plain', 'pipe', ch=.012, k=.9)
            g.tube([(e + hose * .05, -.21, h * .3), (e + hose * .11, -.2, h * .29), (e + hose * .145, -.15, h * .26), (e + hose * .15, 0, h * .2)], .027, 6, 'plain', 'offwhite', k=.9)
            g.box(e + hose * .15 - .05, e + hose * .15 + .05, -.014, 0, h * .2 - .05, h * .2 + .05, 'plain', 'offwhite', skip='b', k=.85)


def dish(g, x, y, z, aim=0.0, r=.56, col=0xF4EBDA, mount='wall', up=.36):
    """Satellite dish at a mount point; aim: local yaw it looks to (0 = straight out at the street, -y)."""
    if not g.detail:
        return
    sx, sy = math.sin(aim), -math.cos(aim)
    if mount == 'wall':
        c = (x + sx * .1, y - .34, z + .16)
        g.box(x - .05, x + .05, y - .02, y, z - .1, z + .1, 'plain', 'iron', ch=.006, skip='b', k=1.4)
        g.tube([(x, y, z), (x, y - .22, z), (x, y - .27, z + .05), c], .02, 5, 'plain', 'pipe', k=.8)
    else:
        c = (x, y, z + .62)
        g.tube([(x, y, z), (x, y, z + .62)], .024, 5, 'plain', 'pipe', k=.8)
        for q in (0, 2.1, 4.2):
            g.tube([(x + .2 * math.cos(q), y + .2 * math.sin(q), z + .01), (x, y, z + .3)], .012, 3, 'plain', 'pipe', k=.7)
    # dish frame: z = where it looks
    look = norm((sx * math.cos(up), sy * math.cos(up), math.sin(up)))
    ex = norm(cross((0, 0, 1), look))
    c = add(c, mul(look, .1))
    with at(g, *c, ex=ex, ey=cross(look, ex)):
        n, prof = 14, [(0, 0), (.42, .028), (.78, .1), (1.0, .175)]
        kk = [.9, .94, 1.03, 1.12]
        for (r0, h0), (r1, h1), k0, k1 in zip(prof, prof[1:], kk, kk[1:]):
            for i in range(n):
                t0, t1 = TAU * i / n, TAU * (i + 1) / n
                sl = norm((h0 - h1, 0, r1 - r0))

                def q(rr, hh, t):   # a touch taller than wide, like the real offset dishes
                    return (rr * r * .95 * math.cos(t), rr * r * 1.05 * math.sin(t), hh * r)
                p = [q(r0, h0, t0), q(r1, h1, t0), q(r1, h1, t1), q(r0, h0, t1)]
                ns = [(sl[0] * math.cos(t), sl[0] * math.sin(t), sl[2]) for t in (t0, t0, t1, t1)]
                ks = [k0 * (1 - .12 * math.sin(t0)), k1 * (1 - .12 * math.sin(t0)), k1 * (1 - .12 * math.sin(t1)), k0 * (1 - .12 * math.sin(t1))]
                if r0 == 0:
                    p, ns, ks = p[:3], ns[:3], ks[:3]
                g.face(p, 'plain', col, normals=ns, nrm=(0, 0, 1), k=ks)
                back = [(a, b, e - .014) for a, b, e in p]
                g.face(back, 'plain', col, normals=[mul(v, -1) for v in ns], nrm=(0, 0, -1), k=[.72 + .1 * v for v in ks])
        for i in range(n):   # rolled rim
            t0, t1 = TAU * i / n, TAU * (i + 1) / n
            a, b = [[q(rr, hh, t) for rr, hh in ((1.0, .175), (1.045, .165), (1.03, .125), (.985, .135))] for t in (t0, t1)]
            for e, kk in ((0, 1.2), (1, 1.05), (2, .8)):
                g.face([a[e], a[e + 1], b[e + 1], b[e]], 'plain', col, k=kk, nrm=(math.cos(t0) * (e > 0), math.sin(t0) * (e > 0), 1.5 - e * 1.4))
        g.box(-.06, .06, -.06, .06, -.09, -.005, 'plain', 'pipe', ch=.01, k=.75)
        tip = (0, -r * .42, r * 1.12)   # feed arm from the lower rim
        g.tube([(0, -r * 1.0, r * .16), (0, -r * .86, r * .75), tip], .011, 4, 'plain', 'pipe', k=.8)
        g.tube([(-r * .82, -r * .45, r * .14), tip], .006, 3, 'plain', 'pipe', k=.8)
        g.tube([(r * .82, -r * .45, r * .14), tip], .006, 3, 'plain', 'pipe', k=.8)
        d = norm(sub((0, 0, r * .1), tip))
        g.tube([add(tip, mul(d, -.05)), add(tip, mul(d, .05))], [.034, .026], 6, 'plain', 'offwhite', caps=True)


def antenna(g, x, y, z, yaw=0.3, h=1.7):
    if not g.detail:
        return
    with at(g, x, y, z, yaw):
        g.tube([(0, 0, 0), (0, 0, h)], .018, 4, 'plain', 'pipe', k=.7)
        g.tube([(-.55, 0, h - .06), (.5, 0, h - .06)], .012, 4, 'plain', 'pipe', k=.8)
        for i in range(6):
            q, l = -.5 + i * .19, .34 - i * .035
            g.tube([(q, -l, h - .06), (q, l, h - .06)], .008, 3, 'plain', 'pipe', k=.8)


def solar(g, x, y, z, yaw=0.0):
    """Roof water heater: tilted panel, white barrel, stand."""
    if not g.detail:
        return
    with at(g, x, y, z, yaw):
        w = .95
        a, b = (0, -.75, .12), (0, .45, .95)
        d = norm(sub(b, a))
        n = norm(cross((1, 0, 0), d))
        with at(g, *a, ex=(1, 0, 0), ey=d):
            l = 1.45
            g.box(-w, w, 0, l, -.05, .03, 'plain', 'pipe', ch=.015, k=.95)
            for i in range(2):
                q = -w + .04 + i * w
                g.face([(q, .05, .034), (q + w - .06, .05, .034), (q + w - .06, l - .05, .034), (q, l - .05, .034)], 'plain', 0x31405F,
                       k=[.8, .9, 1.4, 1.2], nrm=(0, 0, 1))
        for s in (-1, 1):
            for q in ((0, .52, 0), (0, -.7, 0)):
                g.tube([(s * .8, q[1], 0), (s * .8, q[1], 1.0 if q[1] > 0 else .14)], .018, 4, 'plain', 'pipe', k=.7)
        with at(g, -1.02, .55, 1.14, ex=(0, 1, 0), ey=(0, 0, 1)):   # lying barrel: the lathe axis runs along x
            g.lathe(0, 0, 0, [(0, 0), (.16, .015), (.22, .07), (.22, 1.97), (.16, 2.03), (0, 2.04)], 12, 'plain', 'offwhite')
            for q in (.5, 1.5):
                g.lathe(0, 0, q, [(.226, 0), (.226, .05)], 12, 'plain', 'pipe')


def junction(g, x, z, y=0.0, col='offwhite', w=.2, k=.95):
    """Small wall box with a bent conduit stub (as below the ivy in the picture)."""
    if not g.detail:
        return
    g.box(x - w / 2, x + w / 2, y - .1, y, z, z + w * 1.15, 'plain', col, ch=.018, skip='b', k=k)
    g.box(x - w * .28, x + w * .2, y - .112, y - .1, z + w * .35, z + w * .85, 'plain', 'pipe', ch=.004, skip='b', k=.85)


def meter(g, x, z, y=0.0, col='pipe'):
    """Water / gas meter cupboard on the wall."""
    if not g.detail:
        return
    g.box(x - .22, x + .22, y - .17, y, z, z + .56, 'metal', col, ch=.02, skip='b', k=1.05)
    g.box(x - .185, x + .185, y - .182, y - .17, z + .04, z + .52, 'metal', col, ch=.008, skip='b', k=.95)
    g.box(x + .11, x + .14, y - .2, y - .182, z + .24, z + .32, 'plain', 'iron', ch=.004, skip='b')
    for q in range(3):
        g.box(x - .12, x + .04, y - .19, y - .182, z + .38 + q * .035, z + .395 + q * .035, 'plain', 'iron', skip='bdlr', k=1.3)


# ---- cables and laundry ------------------------------------------------------------------------------------------------------
def cable(g, a, b, sag=.6, r=.021, n=None, sides=4, col='cable'):
    l = math.dist(a, b)
    n = n or max(3, min(12, round(l / 1.1)))
    if not g.detail:
        n = 4
    g.tube([(*lerp(a, b, i / n)[:2], a[2] + (b[2] - a[2]) * i / n - sag * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)],
           r, sides, 'plain', col, k=1.0)


CLOTHES = {   # name: width, length
    'tee': (.5, .58), 'shirt': (.52, .7), 'trousers': (.44, .86), 'towel': (.5, .72), 'sheet': (1.15, .95), 'shorts': (.42, .45),
    'socks': (.2, .3), 'dress': (.5, .92), 'baby': (.3, .36), 'cloth': (.34, .4)}


def garment(g, kind, w, h, col, second=None, ph=0.0, wind=.05):
    """One piece of washing in the local frame: top edge on z = 0 from x = 0 to w, facing -y."""
    if not g.detail:
        g.face([(0, 0, -h), (w, 0, -h), (w, 0, 0), (0, 0, 0)], 'plain', col, nrm=(0, -1, 0))
        g.face([(0, .01, -h), (w, .01, -h), (w, .01, 0), (0, .01, 0)], 'plain', col, nrm=(0, 1, 0), k=.8)
        return

    def y(x, t):
        return -wind * t * (1.1 + math.sin(x * 9 + ph)) - .012 * math.sin(x * 26 + ph * 3) * min(1, t * 3 + .3)

    def patch(x0, x1, x2, x3, t0, t1, nc, nr, c, k0=1.04, k1=.9):   # trapezoid: top x0..x1, bottom x2..x3
        P = []
        for i in range(nr + 1):
            t = i / nr
            a, b, tt = x0 + (x2 - x0) * t, x1 + (x3 - x1) * t, t0 + (t1 - t0) * t
            P.append([(a + (b - a) * j / nc, y(a + (b - a) * j / nc, tt), -h * tt) for j in range(nc + 1)])
        sheet(g, P, 'plain', c, k=lambda i, j: (k0 + (k1 - k0) * i / nr) * (1.05 if j % 2 else .97), back=.82)
    if kind in ('tee', 'shirt', 'baby', 'dress'):
        s = w * .2
        flare = -w * .12 if kind == 'dress' else 0
        patch(s, w - s, s + flare * .4, w - s - flare * .4, 0, .45, 4, 2, col, 1.05, 1.0)
        patch(s + flare * .4, w - s - flare * .4, s + flare, w - s - flare, .45, 1, 4, 2, second if kind == 'dress' and second else col, 1.0, .88)
        ln = .3 if kind != 'shirt' else .62
        q = .3 if kind != 'dress' else .22
        patch(s * .1, s, -s * .35, s * .55, .03, ln, 1, 2, second if second and kind != 'dress' else col, 1.0, .86)
        patch(w - s, w - s * .1, w - s * .55, w + s * .35, .03, ln, 1, 2, second if second and kind != 'dress' else col, 1.0, .86)
    elif kind in ('trousers', 'shorts'):
        cut = .3 if kind == 'trousers' else .5
        patch(0, w, -.01, w + .01, 0, cut, 4, 1, col, 1.06, 1.0)
        patch(-.01, w * .49, -.015, w * .4, cut, 1, 2, 3 if kind == 'trousers' else 1, col, 1.0, .86)
        patch(w * .51, w + .01, w * .6, w + .015, cut, 1, 2, 3 if kind == 'trousers' else 1, col, 1.0, .86)
    elif kind == 'socks':
        for q, c in ((0, col), (.12, col)):
            patch(q, q + .075, q + .005, q + .075, 0, .72, 1, 2, c)
            patch(q + .005, q + .075, q - .04, q + .07, .72, 1, 1, 1, c, .95, .85)
    else:
        n = 6 if w > .8 else 4
        if second:   # border stripes
            patch(0, w, 0, w, 0, .7, n, 3, col, 1.05, .94)
            patch(0, w, 0, w, .7, .82, n, 1, second, .96, .95)
            patch(0, w, 0, w, .82, 1, n, 1, col, .93, .88)
        else:
            patch(0, w, 0, w, 0, 1, n, 4, col, 1.06, .87)
    for q in ((s, w - s) if kind in ('tee', 'shirt', 'baby', 'dress') else (.05, w - .05) if w > .25 else (.035, .155)):
        g.box(q - .008, q + .008, -.02, .012, -.035, .025, 'wood', 'wood_warm', k=1.3, skip='d')


def washing(g, a, b, items, sag=.1, rope=True, wind=.05, seed=0):
    """Clothes on a line from a to b (local). items: (kind, colour[, second colour])."""
    rng = random.Random(f'{seed}{a}')
    l = math.dist(a[:2], b[:2])
    yaw = math.atan2(b[1] - a[1], b[0] - a[0])
    if rope and g.detail:
        cable(g, a, b, sag, .008, 6, 3, 'offwhite')
    total = sum(CLOTHES[i[0]][0] for i in items)
    gap = max(.03, (l - total) / (len(items) + 1))
    x = gap
    for kind, col, *second in items:
        w, h = CLOTHES[kind]
        h *= rng.uniform(.92, 1.08)
        t = (x + w / 2) / l
        z = a[2] + (b[2] - a[2]) * t - sag * 4 * t * (1 - t)
        slope = ((b[2] - a[2]) - sag * 4 * (1 - 2 * t)) / l
        p = lerp(a, b, x / l)
        ex = (math.cos(yaw), math.sin(yaw), slope * .7)
        with at(g, p[0], p[1], z - slope * .7 * w / 2, ex=ex, ey=(-math.sin(yaw), math.cos(yaw), 0)):
            garment(g, kind, w, h, col, second[0] if second else None, rng.uniform(0, 6), wind)
        x += w + gap * rng.uniform(.7, 1.3)


# ---- pots and plants ---------------------------------------------------------------------------------------------------------
def pot(g, x, y, z, r=.17, h=None, col='terracotta', sides=None):
    """Terracotta pot with a thick rim; returns the soil centre."""
    h = h or r * 1.75
    if not g.detail:
        return (x, y, z + h)
    sides = sides or (8 if r < .16 else 10)
    b = r * .68
    prof = [(b * .94, 0), (b, h * .04), (r * .92, h * .74)]
    g.lathe(x, y, z, prof[:2], sides, 'plain', col, k=.62)
    g.lathe(x, y, z, prof[1:], sides, 'plain', col, k=.9)
    g.lathe(x, y, z, [(r * .92, h * .74), (r * 1.06, h * .745)], sides, 'plain', col, k=.6)
    g.lathe(x, y, z, [(r * 1.06, h * .745), (r * 1.1, h * .8), (r * 1.1, h * .97)], sides, 'plain', col, k=1.04)
    g.lathe(x, y, z, [(r * 1.1, h * .97), (r * 1.04, h), (r * .9, h)], sides, 'plain', col, k=1.28)
    g.lathe(x, y, z, [(r * .9, h), (r * .86, h * .9)], sides, 'plain', col, k=.55)
    disc(g, (x, y, z + h * .9), (0, 0, 1), r * .87, sides, 0x4A342C, k=.8)
    return (x, y, z + h * .9)


def tin(g, x, y, z, w=.24, h=.34, col='blue', label='cream', yaw=0.0):
    """Olive-oil tin turned plant pot, the Istanbul way."""
    if not g.detail:
        return (x, y, z + h)
    with at(g, x, y, z, yaw):
        q = w / 2
        g.box(-q, q, -q, q, 0, h, 'plain', col, ch=.014, skip='td')
        g.box(-q - .005, q + .005, -q - .005, q + .005, h * .28, h * .74, 'plain', label, skip='td')
        disc(g, (0, -q - .009, h * .51), (0, -1, 0), h * .14, 8, col, k=1.15)
        g.box(-q - .008, q + .008, -q - .008, q + .008, h - .02, h + .004, 'plain', 'pipe', skip='td', k=1.1)
        g.face([(-q, -q, h - .03), (q, -q, h - .03), (q, q, h - .03), (-q, q, h - .03)], 'plain', 0x4A342C, k=.8)
    return (x, y, z + h - .03)


def trough(g, x, y, z, w=.7, d=.2, h=.19, col='terracotta', yaw=0.0):
    """Window box, thick rimmed; (x, y) = its centre."""
    if not g.detail:
        return (x, y, z + h)
    with at(g, x, y, z, yaw):
        for s, k in ((1.0, 1.0),):
            a, b = w / 2, d / 2
            lo = [(-a * .93, -b * .82, 0), (a * .93, -b * .82, 0), (a * .93, b * .82, 0), (-a * .93, b * .82, 0)]
            hi = [(-a, -b, h * .72), (a, -b, h * .72), (a, b, h * .72), (-a, b, h * .72)]
            for i in range(4):
                j = (i + 1) % 4
                g.face([lo[i], lo[j], hi[j], hi[i]], 'plain', col, k=[.7, .7, .98, .98])
        g.box(-a - .018, a + .018, -b - .018, b + .018, h * .72, h, 'plain', col, ch=.014, skip='t', k=1.06)
        g.box(-a + .012, a - .012, -b + .012, b - .012, h * .72, h, 'plain', col, skip='lrfbtd')
        i0, i1 = (-a - .004, -b - .004), (a + .004, b + .004)
        rim, inn = [(i0[0], i0[1]), (i1[0], i0[1]), (i1[0], i1[1]), (i0[0], i1[1])], [(-a + .02, -b + .02), (a - .02, -b + .02), (a - .02, b - .02), (-a + .02, b - .02)]
        for i in range(4):
            j = (i + 1) % 4
            g.face([(*rim[i], h), (*rim[j], h), (*inn[j], h), (*inn[i], h)], 'plain', col, k=1.25)
            g.face([(*inn[i], h), (*inn[j], h), (*inn[j], h * .8), (*inn[i], h * .8)], 'plain', col, k=.6)
        g.face([(*q, h * .8) for q in inn], 'plain', 0x4A342C, k=.8)
    return (x, y, z + h * .8)


def card(g, p, n, up, s, cell, col, k=(.8, 1.0), centre=None, lift=.35, aspect=1.0, bend=0.0, turn=0.0, foot=.5):
    """One leaf card: p = its middle, n = where it faces, up = its growing direction. Normals fan out from `centre`.
    The front always faces outwards: the game flips the normals of a double-sided face seen from behind."""
    n = norm(n)
    up = norm(sub(up, mul(n, dot(up, n))))
    if turn:
        r = cross(up, n)
        up = add(mul(up, math.cos(turn)), mul(r, math.sin(turn)))
    r = cross(up, n)
    a, h = s * aspect / 2, s
    lo, hi = -h * foot, h * (1 - foot)
    q = [add(p, add(mul(r, -a), mul(up, lo))), add(p, add(mul(r, a), mul(up, lo))), add(p, add(mul(r, a), mul(up, hi))),
         add(p, add(mul(r, -a), mul(up, hi)))]
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)]

    def nn(v):
        return norm(add(sub(v, centre), (0, 0, lift * s * 2))) if centre else n
    if bend:   # tip curls away from the viewer: two quads
        m = [lerp(q[0], q[3], .5), lerp(q[1], q[2], .5)]
        q[2], q[3] = [sub(v, mul(n, bend * s)) for v in q[2:]]
        km = (k[0] + k[1]) / 2
        g.face([q[0], q[1], m[1], m[0]], cell, col, uv=[(0, 0), (1, 0), (1, .5), (0, .5)], k=[k[0], k[0], km, km],
               normals=[nn(v) for v in (q[0], q[1], m[1], m[0])], nrm=n)
        g.face([m[0], m[1], q[2], q[3]], cell, col, uv=[(0, .5), (1, .5), (1, 1), (0, 1)], k=[km, km, k[1], k[1]],
               normals=[nn(v) for v in (m[0], m[1], q[2], q[3])], nrm=n)
    else:
        g.face(q, cell, col, uv=uv, k=[k[0], k[0], k[1], k[1]], normals=[nn(v) for v in q], nrm=n)


GREENS = {'mid': (.72, .9, .96), 'light': (.84, .98, .9), 'dark': (.58, .8, .9), 'warm': (.9, .94, .82), 'blue': (.62, .86, 1.04)}   # over painted cards
LEAVES = {'mid': 0x5C9E42, 'light': 0x7DB650, 'dark': 0x41803F, 'warm': 0x96B04A, 'blue': 0x529572}   # modelled leaves
TIP = 0xAFD36C   # where the sun catches them


def tuft(g, c, r, n=10, cell='leaf0', tone='mid', s=None, seed=0, low=-.1, core=True, k=(.78, 1.12), jitter=.3, out=.6, bend=.16):
    """Round clump of leaf cards over a dark core. r: radius or three; low: how far down the shell goes (-1..1). The
    painted cards are already green: tone only shifts them."""
    r = r if isinstance(r, (tuple, list)) else (r, r, r * .9)
    rng = random.Random(f'{seed}{n}{r[0]:.3f}')
    s = s or max(r) * 1.45
    if core:
        blob(g, c, tuple(v * .55 for v in r), 0x55903C, 6, 3, k=lambda h: .62 + .25 * h)
    for i in range(n):
        h = low + (1 - low) * (1 - (i + .5) / n)
        t = i * 2.39996 + rng.uniform(-.25, .25)
        q = math.sqrt(max(0, 1 - h * h))
        d = (q * math.cos(t), q * math.sin(t), h)
        p = add(c, tuple(d[j] * r[j] * out * rng.uniform(.9, 1.12) for j in range(3)))
        nn = add(d, (rng.uniform(-jitter, jitter), rng.uniform(-jitter, jitter), .25))
        kk = (k[0] + (k[1] - k[0]) * (h - low) / (1 - low)) * rng.uniform(.9, 1.08)
        card(g, p, nn, add((0, 0, 1), mul(d, .4)), s * rng.uniform(.84, 1.14), cell, lerp(GREENS[tone], (.98, 1.08, .92), .5 * max(0, h)),
             (kk * .84, kk * 1.14), c, turn=rng.uniform(-.7, .7), bend=bend)


def petals(g, p, n, s, col, rng, k=1.0, eye=True):
    """One blossom: a five-petal flat star with a yellow eye, two-sided."""
    n = norm(n)
    a = norm(cross(n, (0, 0, 1) if abs(n[2]) < .9 else (1, 0, 0)))
    b = cross(n, a)
    t0 = rng.uniform(0, 6)
    for i in range(5):
        t = t0 + TAU * i / 5
        d, e = add(mul(a, math.cos(t)), mul(b, math.sin(t))), add(mul(a, -math.sin(t)), mul(b, math.cos(t)))
        q = [p, add(p, add(mul(d, s * .62), add(mul(e, -s * .36), mul(n, s * .16)))), add(p, add(mul(d, s), mul(n, s * .12))),
             add(p, add(mul(d, s * .62), add(mul(e, s * .36), mul(n, s * .16))))]
        g.face(q, 'plain', col, mat='leaf', k=[k * .8, k, k * 1.12, k], nrm=n, normals=[norm(add(n, mul(d, .4)))] * 4)
    if eye:
        disc(g, add(p, mul(n, s * .12)), n, s * .24, 5, 'yellow', k=1.1)


SWORD, OVAL = (.62, .83, .64, 0), (.14, 1.0, .8, 0)


def blade(g, p, d, l, w, droop, col, k=(.6, 1.12), shape=SWORD, fold=.25):
    """One modelled leaf: rises along d, bends over by droop. Folded along the midrib, seen from both sides. shape: width
    from the foot to the tip."""
    seg = len(shape) - 1
    d = norm(d)
    side = norm(cross(d, (0, 0, 1))) if abs(d[2]) < .99 else (1, 0, 0)
    pts, q, v = [], p, d
    for i in range(seg + 1):
        t = i / seg
        ww = w * shape[i]
        nn = norm(cross(side, v))
        nn = nn if nn[2] > 0 or abs(nn[2]) < .05 else mul(nn, -1)
        pts.append((q, ww, nn, k[0] + (k[1] - k[0]) * t))
        v = norm(add(v, (d[0] * .25 * droop, d[1] * .25 * droop, -droop * (.35 + t))))
        q = add(q, mul(v, l / seg))
    for i, ((a, wa, na, ka), (b, wb, nb, kb)) in enumerate(zip(pts, pts[1:])):
        c = mix(col, TIP, .5 * (i / (seg - 1)) ** 1.5)
        for s in (-1, 1):
            e = [a, add(add(a, mul(side, s * wa / 2)), mul(na, wa * fold)), add(add(b, mul(side, s * wb / 2)), mul(nb, wb * fold)), b]
            ns = [norm(add(na, mul(side, -s * .35)))] * 2 + [norm(add(nb, mul(side, -s * .35)))] * 2
            ks = [ka * .9, ka * 1.05, kb * 1.05, kb * .9]
            if wb == 0:
                e, ns, ks = e[:3], ns[:3], ks[:3]
            g.face(e, 'plain', c, mat='leaf', normals=ns, k=ks, nrm=na)


def swords(g, c, n=11, l=.42, w=.062, col=0x6FA84A, seed=0, spread=1.0, droop=.35):
    """Agave / aloe rosette, the bold plant on the stairs in the picture."""
    rng = random.Random(f's{seed}{n}')
    for i in range(n):
        t = i * 2.39996 + rng.uniform(-.2, .2)
        u = (i + .5) / n
        q = (.25 + .75 * u) * spread
        ll = l * (1.0 - .32 * u * u) * rng.uniform(.85, 1.12)
        blade(g, add(c, (math.cos(t) * .02, math.sin(t) * .02, 0)), (math.cos(t) * q, math.sin(t) * q, 1.0), ll, w * rng.uniform(.85, 1.15),
              droop * (.35 + u), mix(col, 'leaf_light', .3 * (1 - u)))


def broad(g, c, R, tone='mid', seed=0, n=13, tall=1.0):
    """Big oval leaves around a stem (rubber plant, basil). tall: 2 makes a slim shrub of it."""
    rng = random.Random(f'b{seed}{n}')
    top = R * .75 * tall
    g.tube([c, add(c, (R * .06, 0, top * .5)), add(c, (0, R * .05, top))], [.013, .011, .007], 3, 'plain', 0x7A8A48, k=.8)
    for i in range(n):
        u = (i + .5) / n
        t = i * 2.39996 + rng.uniform(-.35, .35)
        q = 1 - .6 * u * u
        l = R * (1.12 - .42 * u) * rng.uniform(.82, 1.15)
        blade(g, add(c, (0, 0, top * (.12 + .88 * u))), (math.cos(t) * q, math.sin(t) * q, .3 + 1.1 * u + rng.uniform(-.1, .2)), l, l * rng.uniform(.52, .64),
              .5 - .3 * u, mix(LEAVES[tone], LEAVES['dark'], .55 * (1 - u) * rng.random()), k=(.72, 1.14), shape=OVAL, fold=.18)


def fern(g, c, R, tone='light', seed=0, n=11):
    """Arching feathered fronds."""
    rng = random.Random(f'n{seed}{n}')
    for i in range(n):
        t = TAU * i / n + rng.uniform(-.2, .2)
        inner = i % 3 == 0
        d, e = (math.cos(t), math.sin(t), 0), (-math.sin(t), math.cos(t), 0)
        reach, rise = R * (.75 if inner else 1.3) * rng.uniform(.85, 1.12), R * (2.7 if inner else 1.9) * rng.uniform(.9, 1.1)

        def at_(q):
            return add(c, add(mul(d, reach * q), (0, 0, rise * q * (1 - .62 * q))))
        for j in range(6):
            a, b = at_(.06 + j * .155), at_(.06 + (j + 1) * .155)
            q = (j + .7) / 6
            w = R * .42 * math.sin(math.pi * min(.97, .2 + q * .78))
            for s in (-1, 1):
                tip = add(lerp(a, b, .9), add(mul(e, s * w), add(mul(d, w * .35), (0, 0, -w * .25))))
                nn = norm(add((0, 0, 1), add(mul(d, .35), mul(e, s * .3))))
                g.face([a, b, tip], 'plain', mix(LEAVES[tone], TIP, .45 * q), mat='leaf', nrm=nn, normals=[nn] * 3, k=[.72 + .3 * q, .78 + .3 * q, 1.0 + .16 * q])


def shrub(g, c, R, cell='leaf0', tone='mid', seed=0, n=6):
    """Loose leafy bush: a dark heart and a few large leaf cards around it, so the painted leaves keep their outline."""
    tuft(g, add(c, (0, 0, R * .5)), R * .5, 4, 'leaf0', 'dark', R * 1.5, seed + 9, low=0, core=False, k=(.5, .66))
    tuft(g, add(c, (0, 0, R * .55)), (R * .86, R * .86, R * .8), n, cell, tone, R * 1.5, seed, low=.05, core=False, k=(.82, 1.14), out=.72, bend=.2)


def umbels(g, c, r, n, col, s, seed=0):
    """Geranium heads on stalks above the leaves. r: spread, three radii; s: size of a head."""
    rng = random.Random(f'u{seed}{n}')
    for i in range(n):
        t, q = i * 2.39996 + seed, math.sqrt((i + .4) / n)
        p = add(c, (math.cos(t) * q * r[0], math.sin(t) * q * r[1], r[2] * (1.12 - .6 * q * q) * rng.uniform(.85, 1.15)))
        g.tube([add(c, (math.cos(t) * q * r[0] * .5, math.sin(t) * q * r[1] * .5, r[2] * .3)), p], .006, 3, 'plain', LEAVES['light'])
        z = s * rng.uniform(.8, 1.15)
        blob(g, p, (z, z, z * .8), col, 5, 3, k=lambda h: 1.0 + .22 * h)
        blob(g, add(p, (math.cos(t + 4) * z * .65, math.sin(t + 4) * z * .65, z * .3)), z * .6, col, 4, 2, k=lambda h: 1.12 + .2 * h)


def flowers(g, c, r, n, col, s=.05, seed=0, low=.2, front=None):
    """Blossoms standing on a clump. front: only towards this direction."""
    rng = random.Random(f'f{seed}{n}')
    r = r if isinstance(r, (tuple, list)) else (r, r, r)
    for i in range(n):
        h = low + (1 - low) * ((i * .618 + .2) % 1)
        t = i * 2.39996 + rng.uniform(-.4, .4)
        q = math.sqrt(1 - h * h)
        d = (q * math.cos(t), q * math.sin(t), h)
        if front and dot(d, front) < -.25:
            d = sub(d, mul(front, 2 * dot(d, front)))
        petals(g, add(c, (d[0] * r[0], d[1] * r[1], d[2] * r[2])), add(d, (0, 0, .3)), s * rng.uniform(.85, 1.2), col, rng)


def ivy(g, x, y, z, trails, tone='mid', s=.4, seed=0):
    """Ivy out of a window box: a bushy top over the front rim and separate trails = [(dx along the wall, length)] with
    wall showing between them. (x, y, z): middle of the rim's front edge."""
    rng = random.Random(f'i{seed}{x:.2f}')
    x0, x1 = min(q[0] for q in trails) - .04, max(q[0] for q in trails) + .04
    n = max(2, round((x1 - x0) / (s * .62)))
    for dark in (1, 0):
        for i in range(n + 1 - dark):
            px = x + x0 + (x1 - x0) * (i + .5 * dark) / n
            card(g, (px, y - .02 - .07 * (1 - dark), z + (.06 if dark else .0) + rng.uniform(-.03, .03)), (rng.uniform(-.3, .3), -1, .55), (0, 0, 1),
                 s * (1.1 if dark else 1), 'leaf0', GREENS['dark' if dark else tone], (.5, .68) if dark else (.88, 1.14), (px, y + .3, z - .2), turn=rng.uniform(-.5, .5), bend=.16)
    for dx, l in trails:
        ph = rng.uniform(0, 6)

        def run(q):   # q metres down
            return x + dx + .05 * math.sin(ph + q * 4) * min(1, q * 2), y - .07 + .03 * min(1, q * 1.5), z - q
        m = max(3, round(l / .25))
        g.tube([run(l * i / m) for i in range(m + 1)], [.013 - .008 * i / m for i in range(m + 1)], 3, 'plain', 0x7A6E48, k=.9)
        m = max(1, round(l / (s * .52)))
        for i in range(m):
            t = (i + .6) / m
            px, py, pz = run(l * t - s * .1)
            ww = s * (.92 - .3 * t) * rng.uniform(.92, 1.08)
            side = (-1) ** i * .1 * ww
            if i % 2 == 0:
                card(g, (px - side, py + .012, pz + .05), (-.2, -1, .1), (0, 0, 1), ww * 1.05, 'leaf1', GREENS['dark'], (.5, .66), (px, y + .3, pz), turn=-.2, foot=.5)
            card(g, (px + side, py - .05, pz), (side * 3, -1, .25), (0, 0, 1), ww, 'leaf1', GREENS[tone], (.84, 1.1), (px, y + .3, pz - .1), turn=rng.uniform(-.22, .22), bend=.1)


def climber(g, pts, w, tone='mid', s=.5, bloom=None, seed=0, y=None, stem=.034):
    """Vine up a wall along a polyline of (x, z): two twisted trunks and one unbroken band of leaves. w: half width of the
    green there, one per point (0 = bare trunk). bloom: blossom colour. y: wall line, a function of the height."""
    y = y or (lambda z: 0)
    if not g.detail:
        for a, b, wa, wb in zip(pts, pts[1:], w, w[1:]):
            if wa + wb > .5:
                g.face([(a[0] - wa, y(a[1]) - .16, a[1]), (a[0] + wa, y(a[1]) - .16, a[1]), (b[0] + wb, y(b[1]) - .16, b[1]), (b[0] - wb, y(b[1]) - .16, b[1])],
                       'leaf0', GREENS[tone], uv=[(.1, .1), (.9, .1), (.9, .9), (.1, .9)], nrm=(0, -1, 0))
        return
    rng = random.Random(f'c{seed}')
    path = []   # (x, z, half width) every s * .42 metres
    for a, b, wa, wb in zip(pts, pts[1:], w, w[1:]):
        m = max(1, round(math.dist(a, b) / (s * .42)))
        path += [(*lerp(a, b, i / m), wa + (wb - wa) * i / m) for i in range(m)]
    path.append((*pts[-1], w[-1]))

    def out(z):   # in front of the wall, also just below a jutting storey
        return min(y(z - .15), y(z), y(z + .15))
    rows = path[::3] + ([path[-1]] if (len(path) - 1) % 3 else [])
    for ph, r in ((0, stem), (2.6, stem * .72)):
        g.tube([(px + .05 * math.sin(i * 1.3 + ph), out(pz) - .05 - .025 * math.cos(i * 1.3 + ph), pz) for i, (px, pz, _) in enumerate(rows)],
               [r * (1 - .65 * i / len(rows)) for i in range(len(rows))], 5, 'plain', 0x8A6A4C, k=1.0)
    for j, (px, pz, ww) in enumerate(path):
        if ww < .08:
            continue
        ww *= rng.uniform(.82, 1.2)
        if j % 2 == 0:
            card(g, (px, out(pz) - .08, pz), (0, -1, .1), (0, 0, 1), min(1.0, 2 * ww + s * .5), 'leaf0', GREENS['dark'], (.5, .68), (px, out(pz) + .4, pz), turn=rng.uniform(-3, 3))
        m = max(1, round(2 * ww / (s * .62)))
        for i in range(m):
            u = (2 * (i + .5) / m - 1) * rng.uniform(.8, 1.1) if m > 1 else rng.uniform(-.3, .3)
            q = (px + ww * u, out(pz) - .15 - .16 * (1 - abs(u) * .7) * min(1, ww / .3) * rng.uniform(.5, 1), pz + rng.uniform(-.07, .07))
            kk = rng.uniform(.9, 1.1)
            card(g, q, (u * .7, -1, .35 + rng.uniform(-.2, .3)), (0, 0, 1), s * rng.uniform(.85, 1.15), 'leaf0', GREENS[tone], (kk * .82, kk * 1.12), (px, out(pz) + .3, pz - .15),
                 turn=rng.uniform(-.7, .7), bend=.14)
            if bloom is not None and rng.random() < .75:
                for _ in range(rng.choice((2, 3, 4))):
                    petals(g, add(q, (rng.uniform(-.17, .17), -.04 - rng.uniform(0, .04), rng.uniform(-.15, .15))), (rng.uniform(-.5, .5) + u * .4, -1, .5),
                           .078 * rng.uniform(.8, 1.25), bloom, rng, rng.uniform(.85, 1.15), eye=False)


def bush(g, x, y, z, r=.16, kind='herb', tone='mid', potcol='terracotta', seed=0, big=1.0, h=None, tincol=None, bloom=None):
    """A potted plant standing at (x, y, z). r: pot radius; big: size of the green against the pot."""
    if tincol:
        c = tin(g, x, y, z, r * 1.75, r * 2.4, tincol, yaw=seed * 1.3 % .8 - .4)
    else:
        c = pot(g, x, y, z, r, h, potcol)
    plant(g, c, r, kind, tone, seed, big, bloom=bloom)


def plant(g, c, r, kind='herb', tone='mid', seed=0, big=1.0, w=None, bloom=None):
    """The green part alone, rooted at c (soil). w: half length for a window box, filled with a row of the same plant.
    Kinds: herb (round shrub), bloom (flowering shrub), gera (geranium heads on stalks), broad, tall (big oval leaves, low or
    slim), fern, swords, snake (upright swords), palm (painted rosettes), ball (clipped in three balls)."""
    if not g.detail:
        return
    R = r * 1.5 * big
    if w:
        m = max(2, round(w / R * 1.9))
        for i in range(m):
            plant(g, add(c, (w * .82 * (2 * i / (m - 1) - 1), 0, 0)), r * (.92 + .16 * ((i * 7 + seed) % 3) / 2), kind, tone if (i + seed) % 3 else 'light', seed * 5 + i, big * 1.15,
                  bloom=bloom if not isinstance(bloom, (list, tuple)) else bloom[i % len(bloom)])
        return
    box = r < .13   # small ones get by with fewer leaves
    if kind == 'swords':
        swords(g, c, 9 if box else 14, R * 1.75, R * .3, 0x7DB052 if tone == 'light' else 0x6FA84A, seed)
    elif kind == 'snake':
        swords(g, c, 9, R * 2.1, R * .27, 0x5E9A52, seed, spread=.32, droop=.1)
    elif kind == 'palm':
        for i in range(5):
            t = TAU * i / 5 + seed
            d = (math.cos(t), math.sin(t), 0)
            card(g, add(c, add(mul(d, R * .1), (0, 0, R * .84))), add(d, (0, 0, .2)), (0, 0, 1), R * 1.75, 'leaf2', GREENS[tone], (.8, 1.2),
                 add(c, (0, 0, -.1)), bend=-.1)
    elif kind == 'broad':
        broad(g, c, R * 1.25, tone, seed, 9 if box else 18)
    elif kind == 'tall':
        broad(g, c, R * 1.1, tone, seed, 22, 2.5)
    elif kind == 'fern':
        fern(g, c, R, tone, seed, 8 if box else 12)
    elif kind == 'ball':
        g.tube([c, add(c, (.02, 0, R * 1.3)), add(c, (-.01, .01, R * 2.2))], [.018, .014, .01], 4, 'plain', 'wood_mid', k=.8)
        for i, (h, q) in enumerate(((.62, .8), (1.45, .72), (2.2, .5))):
            tuft(g, add(c, (.05 * R * math.sin(i * 2 + seed), .04 * R, R * h)), (R * q, R * q, R * q * .72), 6, 'leaf0', tone, R * q * 1.9, seed + i)
    elif kind == 'gera':
        shrub(g, c, R * .8, 'leaf0', tone, seed, 4 if box else 6)
        umbels(g, add(c, (0, 0, R * .55)), (R * .85, R * .85, R * .95), 3 if box else 7, bloom or 'red', R * .2, seed)
    else:
        shrub(g, c, R * .92, 'leaf3' if kind == 'bloom' else 'leaf0', tone, seed, 4 if box else 6)
        if bloom is not None:
            flowers(g, add(c, (0, 0, R * .6)), (R * .8, R * .8, R * .82), 4 if box else 8, bloom, R * .23, seed, front=(0, -1, .3))


def tree(g, x, y, z, r=.26, h=1.25, fruit=None, tone='dark', seed=0, potcol='terracotta', crown=.46):
    """Small lemon or fig tree in a big pot."""
    c = pot(g, x, y, z, r, r * 1.55, potcol, 12)
    top = (x + .05, y - .02, z + r * 1.4 + h * .62)
    if not g.detail:
        blob(g, top, (crown, crown, crown * .85), 0x5C9A48, 5, 3)
        g.box(x - r, x + r, y - r, y + r, z, z + r * 1.5, 'plain', potcol, skip='bd')
        return
    g.tube([c, (x + .03, y + .01, c[2] + h * .25), (x - .015, y, c[2] + h * .45), top], [.036, .029, .025, .02], 6, 'plain', 'wood_mid')
    for a in (.5, 2.6, 4.4):
        g.tube([(x - .005, y, c[2] + h * .47), add(top, (.2 * math.cos(a), .2 * math.sin(a), .1))], [.016, .009], 4, 'plain', 'wood_mid', k=.8)
    for i, (dx, dy, dz, q) in enumerate(((0, 0, .2, .74), (.24, -.08, .02, .62), (-.25, -.04, .05, .6), (.03, .17, -.03, .54))):
        p = add(top, (dx * crown / .46, dy * crown / .46, dz * crown / .46))
        tuft(g, p, crown * q, 9, 'leaf0', tone, crown * q * 1.35, seed + i, low=-.6, k=(.72, 1.15))
        if fruit:
            rng = random.Random(f'{seed}{i}')
            for _ in range(3):
                t, e = rng.uniform(3.4, 6.2), rng.uniform(-.6, .2)
                blob(g, add(p, (math.cos(t) * crown * q * .84, math.sin(t) * crown * q * .84, e * crown * q)), (.045, .045, .054), fruit, 6, 4)


# ---- the simit cart -----------------------------------------------------------------------------------------------------------
def wheel(g, c, r, tyre='iron', rim=0xC9C2BA, spokes=8, tube=.026, axle=(0, 1, 0), n=16, hub='pipe'):
    torus(g, c, axle, r - tube, tube, n, 5, tyre, k=lambda t: 1.15 + .25 * math.cos(t))
    torus(g, c, axle, r - tube * 2.1, tube * .42, n, 3, rim, k=lambda t: 1.0)
    axle = norm(axle)
    a = norm(cross(axle, (0, 0, 1) if abs(axle[2]) < .9 else (1, 0, 0)))
    b = cross(axle, a)
    for i in range(spokes):
        t = TAU * i / spokes + .2
        d = add(mul(a, math.cos(t)), mul(b, math.sin(t)))
        g.tube([add(c, mul(d, .02)), add(c, mul(d, r - tube * 2.2))], tube * .28, 3, 'plain', rim)
    g.tube([add(c, mul(axle, -tube * 1.5)), add(c, mul(axle, tube * 1.5))], tube * 1.4, 7, 'plain', hub, caps=True, k=.9)


def simit(g, c, axis=(0, 0, 1), R=.1, r=.034, n=12, m=5, seed=0):
    rng = random.Random(f'{c}{seed}')
    i0 = len(g.c)
    torus(g, c, axis, R, r, n, m, 0xC27C36, k=lambda t: .86 + .32 * max(0, abs(math.sin(t))) + .1 * math.cos(t))
    for i in range(i0, len(g.c)):   # sesame: a warm speckle
        q = rng.uniform(.86, 1.16)
        g.c[i] = tuple(v * q for v in g.c[i])


def cart(g, x, y, z, yaw=0.0):
    """The red-and-white simit cart, long side to local -y."""
    with at(g, x, y, z, yaw):
        X, Y, zb, zt = .52, .31, .36, .84
        red, cream = 'red', 0xF3E4C4
        far = not g.detail
        g.box(-X, X, -Y, Y, zb, zt, 'plain', red, ch=0 if far else .022, skip='d', k=1.0)
        ex, ey, rx, ry, ze, zr = .68, .47, .33, .035, 1.72, 2.02
        if far:
            for s in (-1, 1):
                g.face([(-ex, s * ey, ze), (ex, s * ey, ze), (rx, s * ry, zr), (-rx, s * ry, zr)], 'plain', 0xE58F86, nrm=(0, s, 1))
                g.face([(s * ex, -ey, ze), (s * ex, ey, ze), (s * rx, ry, zr), (s * rx, -ry, zr)], 'plain', 0xE58F86, nrm=(s, 0, 1))
            g.box(-.47, .47, -.25, .25, zt, ze, 'plain', 'sand', skip='td')
            return
        for s in (-1, 1):   # painted battens, a simit emblem on each panel
            for q in (-X + .035, 0, X - .035):
                g.box(q - .024, q + .024, s * Y, s * (Y + .014), zb + .015, zt, 'plain', cream, ch=.005, skip='f' if s > 0 else 'b')
            g.box(-X + .02, X - .02, s * Y, s * (Y + .012), zb + .01, zb + .05, 'plain', cream, skip='f' if s > 0 else 'b', k=.95)
            for q in (-.255, .255):
                torus(g, (q, s * (Y + .004), (zb + zt) / 2 + .02), (0, s, 0), .085, .024, 12, 4, 'mustard', squash=.45)
            for q in (-Y + .03, Y - .03):
                g.box(s * X, s * (X + .014), q - .024, q + .024, zb + .015, zt, 'plain', cream, ch=.005, skip='l' if s > 0 else 'r')
        g.box(-X - .05, X + .05, -Y - .05, Y + .05, zt, zt + .045, 'plain', cream, ch=.014, edge=1.12)
        t = zt + .045
        for sx in (-1, 1):
            for sy in (-1, 1):
                g.box(sx * (X - .02) - .02, sx * (X - .02) + .02, sy * (Y - .01) - .02, sy * (Y - .01) + .02, t, ze + .03, 'plain', 0xD9B27A, ch=.006, skip='td', k=1.05)
        # glass case: only its cream frame, so the simits stay readable from the car
        cx0, cx1, ch = -X + .06, .06, .36
        for sy in (-1, 1):
            yy = sy * (Y - .05)
            for q in (cx0, cx1):
                g.box(q - .01, q + .01, yy - .01, yy + .01, t, t + ch, 'plain', cream, skip='td')
            g.box(cx0, cx1, yy - .01, yy + .01, t + ch - .02, t + ch, 'plain', cream)
        for q in (cx0, cx1):
            g.box(q - .01, q + .01, -Y + .06, Y - .06, t + ch - .02, t + ch, 'plain', cream)
        for i in range(5):
            simit(g, (-.32 + .008 * (i % 2), -.12 + .006 * (i % 3), t + .036 + i * .056), R=.092, r=.034, n=11, seed=i)
        for i in range(3):
            simit(g, (-.09, -.1 + .01 * (i % 2), t + .036 + i * .056), R=.092, r=.034, n=11, seed=i + 5)
        for i in range(4):
            simit(g, (-.31 + .2 * (i % 2), .12, t + .036 + i // 2 * .056), R=.09, r=.034, n=9, m=4, seed=i + 9)
        simit(g, (.27, -.1, t + .125), (.12, -1, .32), .096, .036, 14, 6)   # the big one leaning at the front, as in the picture
        simit(g, (.36, .05, t + .115), (-.3, -1, .4), .088, .033, 10, 5)
        g.box(.2, .42, .12, .24, t, t + .07, 'plain', 0xE8D9B8, ch=.008, skip='d')   # paper bags
        # canopy: striped hip roof with tongues
        stripes = []
        nl, ns = 8, 5
        E = [(-ex, -ey), (ex, -ey), (ex, ey), (-ex, ey)]
        R = [(-rx, -ry), (rx, -ry), (rx, ry), (-rx, ry)]
        for side in range(4):
            a, b, c, d = E[side], E[(side + 1) % 4], R[(side + 1) % 4], R[side]
            m = ns if side % 2 else nl
            for i in range(m):
                stripes.append((lerp(a, b, i / m), lerp(a, b, (i + 1) / m), lerp(d, c, (i + 1) / m), lerp(d, c, i / m), side))
        for i, (a, b, c, d, side) in enumerate(stripes):
            col = red if i % 2 == 0 else 0xF7EFE0
            n = ((0, -1), (1, 0), (0, 1), (-1, 0))[side]
            m0, m1 = lerp(a, d, .5), lerp(b, c, .5)
            zm = (ze + zr) / 2 + .035
            lo, hi = [(*a, ze), (*b, ze), (*m1, zm), (*m0, zm)], [(*m0, zm), (*m1, zm), (*c, zr), (*d, zr)]
            nl0, nl1, nl2 = norm((n[0], n[1], .75)), norm((n[0], n[1], 1.2)), norm((n[0] * .5, n[1] * .5, 1.4))
            g.face(lo, 'plain', col, k=[.98, .98, 1.06, 1.06], normals=[nl0, nl0, nl1, nl1], nrm=nl0)
            g.face(hi, 'plain', col, k=[1.06, 1.06, 1.12, 1.12], normals=[nl1, nl1, nl2, nl2], nrm=nl0)
            g.face([(*q[:2], q[2] - .012) for q in lo], 'plain', col, k=.6, nrm=mul(nl0, -1))
            g.face([(*q[:2], q[2] - .012) for q in hi], 'plain', col, k=.5, nrm=mul(nl0, -1))
            o = (n[0] * .012, n[1] * .012)
            s = [(*a, ze), (a[0] + o[0], a[1] + o[1], ze - .075)]
            for q in range(1, 4):
                t2 = math.pi * q / 4
                e = lerp(a, b, .5 - math.cos(t2) / 2)
                s.append((e[0] + o[0] * 1.6, e[1] + o[1] * 1.6, ze - .075 - .055 * math.sin(t2)))
            s += [(b[0] + o[0], b[1] + o[1], ze - .075), (*b, ze)]
            kk = [1.04, .97, .9, .88, .9, .97, 1.04]
            g.face(s, 'plain', col, k=kk, nrm=(*n, 0))
            g.face([(q[0] - n[0] * .008, q[1] - n[1] * .008, q[2]) for q in s], 'plain', col, k=.62, nrm=(-n[0], -n[1], 0))
        g.box(-rx - .01, rx + .01, -ry - .01, ry + .01, zr - .015, zr + .012, 'plain', cream, ch=.008, skip='d')
        blob(g, (0, 0, zr + .035), .034, 'mustard', 7, 4)
        for sx in (-1, 1):
            for sy in (-1, 1):
                wheel(g, (sx * .335, sy * (Y + .055), .25), .25, rim=0xD8D0C4)
            g.tube([(sx * .335, -Y - .05, .25), (sx * .335, Y + .05, .25)], .016, 4, 'plain', 'iron', k=1.3)
            g.box(sx * .335 - .03, sx * .335 + .03, -Y + .06, Y - .06, .26, zb, 'plain', 'iron', skip='td', k=1.2)
        for sy in (-1, 1):   # push bar with dark grips
            yy = sy * .2
            g.tube([(X, yy, .74), (X + .12, yy, .78), (X + .26, yy, .9), (X + .34, yy, .93)], .017, 5, 'plain', red)
            g.tube([(X + .33, yy, .925), (X + .45, yy, .955)], .024, 5, 'plain', 'iron', caps=True, k=1.3)
        g.tube([(X + .25, -.2, .892), (X + .25, .2, .892)], .013, 4, 'plain', red)


# ---- cats ----------------------------------------------------------------------------------------------------------------------
_SCULPT = {}


def sculpt(key, parts, tris, voxel=.0085):
    """Union of balls and tapered limbs melted together (voxel remesh), thinned to `tris`: (vertices, normals, faces).
    parts: ('e', centre, radii) or ('c', [points], [radii])."""
    if key in _SCULPT:
        return _SCULPT[key]
    V, F = [], []

    def ball(c, r, n=14, m=9):
        b = len(V)
        V.append((c[0], c[1], c[2] - r[2]))
        for i in range(1, m):
            a = math.pi * i / m - math.pi / 2
            V.extend((c[0] + r[0] * math.cos(a) * math.cos(TAU * j / n), c[1] + r[1] * math.cos(a) * math.sin(TAU * j / n), c[2] + r[2] * math.sin(a)) for j in range(n))
        V.append((c[0], c[1], c[2] + r[2]))
        for j in range(n):
            q = (j + 1) % n
            F.append((b, b + 1 + q, b + 1 + j))
            F.extend((b + 1 + i * n + j, b + 1 + i * n + q, b + 1 + (i + 1) * n + q, b + 1 + (i + 1) * n + j) for i in range(m - 2))
            F.append((b + 1 + (m - 2) * n + j, b + 1 + (m - 2) * n + q, len(V) - 1))
    for p in parts:
        if p[0] == 'e':
            ball(p[1], p[2])
            continue
        for (a, ra), (b, rb) in zip(zip(p[1], p[2]), zip(p[1][1:], p[2][1:])):
            n = max(1, math.ceil(math.dist(a, b) / (min(ra, rb) * .45)))
            for i in range(n + 1):
                r = ra + (rb - ra) * i / n
                ball(lerp(a, b, i / n), (r, r, r))
    me = bpy.data.meshes.new('sculpt')
    me.from_pydata(V, [], F)
    o = bpy.data.objects.new('sculpt', me)
    bpy.context.scene.collection.objects.link(o)
    r = o.modifiers.new('r', 'REMESH')
    r.mode, r.voxel_size = 'VOXEL', voxel
    s = o.modifiers.new('s', 'SMOOTH')
    s.factor, s.iterations = .5, 5
    dg = bpy.context.evaluated_depsgraph_get()
    full = sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).data.polygons)
    d = o.modifiers.new('d', 'DECIMATE')
    d.ratio, d.use_collapse_triangulate = min(1, tris / full), True
    dg.update()
    m = o.evaluated_get(dg).data
    out = ([tuple(v.co) for v in m.vertices], [tuple(v.normal) for v in m.vertices], [tuple(p.vertices) for p in m.polygons])
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    _SCULPT[key] = out
    return out


def put(g, mesh, colour):
    """Sculpted mesh into the current frame. colour: function (point, normal) -> linear rgb."""
    v, n, f = mesh
    cols = [colour(p, q) for p, q in zip(v, n)]
    for t in f:
        for i in range(1, len(t) - 1):
            tri = (t[0], t[i], t[i + 1])
            g.face([v[j] for j in tri], 'plain', normals=[n[j] for j in tri])
            g.c[-3:] = [cols[j] for j in tri]


COATS = {   # base, patch, stripe, belly
    'calico': (0xF4EADB, 0xC9803F, 0x6B4A3C, 0xFBF5EA), 'ginger': (0xDD9147, 0xC87430, 0xA85A24, 0xF7E8CF),
    'grey': (0x9C958F, 0x857D7A, 0x565057, 0xE9E3DB), 'black': (0x3A353B, 0x2F2B31, 0x26232A, 0xF1ECE4)}


def cat(g, x, y, z, yaw=0.0, coat='calico', pose='sit', scale=1.1, look=0.35, tris=640):
    """Street cat facing local -y. look: head turn."""
    if not g.detail:
        return
    cl, sl = math.cos(look), math.sin(look)
    if pose == 'sit':
        H = (0, -.07, .335)   # head
        parts = [('e', (0, .085, .105), (.098, .115, .105)), ('c', [(0, .06, .15), (0, -.01, .225), (0, -.045, .29)], [.088, .07, .05]),
                 ('e', (.075, .035, .075), (.04, .085, .07)), ('e', (-.075, .035, .075), (.04, .085, .07)),
                 ('c', [(.084, .0, .022), (.082, -.065, .02)], [.024, .021]), ('c', [(-.084, .0, .022), (-.082, -.065, .02)], [.024, .021]),
                 ('c', [(.034, -.05, .19), (.034, -.078, .1), (.034, -.085, .025)], [.032, .022, .02]),
                 ('c', [(-.034, -.05, .19), (-.034, -.078, .1), (-.034, -.085, .025)], [.032, .022, .02]),
                 ('e', (.034, -.1, .017), (.022, .032, .018)), ('e', (-.034, -.1, .017), (.022, .032, .018)),
                 ('c', [(.0, .185, .03), (.085, .185, .026), (.15, .12, .024), (.165, .03, .026), (.145, -.03, .03)], [.028, .026, .024, .022, .02])]
    else:   # loaf: lying with the paws tucked in
        H = (0, -.15, .19)
        parts = [('e', (0, .04, .085), (.1, .17, .09)), ('e', (0, .13, .08), (.095, .1, .082)), ('c', [(0, -.06, .11), (0, -.125, .15)], [.075, .05]),
                 ('c', [(.05, -.09, .025), (.03, -.17, .022)], [.028, .024]), ('c', [(-.05, -.09, .025), (-.03, -.17, .022)], [.028, .024]),
                 ('c', [(.03, .22, .035), (.12, .19, .03), (.145, .08, .028), (.13, -.02, .028)], [.03, .027, .024, .02])]

    def hd(p):   # head-local to body
        return (H[0] + p[0] * cl - p[1] * sl, H[1] + p[0] * sl + p[1] * cl, H[2] + p[2])
    parts += [('e', hd((0, 0, 0)), (.066, .06, .057)), ('e', hd((.03, -.03, -.018)), (.03, .03, .026)), ('e', hd((-.03, -.03, -.018)), (.03, .03, .026)),
              ('e', hd((0, -.052, -.02)), (.024, .02, .017))]
    mesh = sculpt((pose, look), parts, tris)
    base, patch, stripe, belly = (srgb(c) for c in COATS[coat])

    def colour(p, n):
        q = (p[0] - H[0], p[1] - H[1], p[2] - H[2])
        hl = (q[0] * cl + q[1] * sl, -q[0] * sl + q[1] * cl, q[2])
        head = math.sqrt(dot(q, q)) < .09
        ao = .74 + .26 * min(1, p[2] / .12) if n[2] < .5 else 1
        if head:
            white = hl[1] < -.03 and hl[2] < .012 or abs(hl[0]) < .011 and hl[1] < -.01 and coat != 'black'
            c = belly if white else (patch if coat != 'calico' or hl[0] > 0 else stripe)
            if not white and hl[2] > .03 and math.sin(hl[0] * 190) > .35 and coat != 'black':
                c = stripe
        elif p[1] < -.02 and n[1] < -.25 and abs(p[0]) < .06 or p[2] < .04 and p[1] < -.04:
            c = belly   # bib and socks
        elif coat == 'calico':
            f = math.sin(p[0] * 31 + 1.2) + math.sin(p[1] * 27 + p[2] * 19) + math.sin(p[2] * 33 - p[0] * 12)
            c = patch if f > .55 else stripe if f < -.75 else base
        else:
            c = stripe if math.sin(p[1] * 74 + p[2] * 58) > .3 else patch if n[2] > .4 else base
        return mul(c, ao * (.94 + .1 * n[2]))
    with at(g, x, y, z, yaw):
        with at(g, 0, 0, 0):
            g.f = Tilt(g.f, (0, 0, 0), (1, 0, 0), (0, 1, 0))
            g.f.ax = tuple(mul(a, scale) for a in g.f.ax)   # scaled frame: normals are renormalised on export
            put(g, mesh, colour)
            ear = {'calico': (patch, stripe), 'ginger': (patch, patch), 'grey': (stripe, stripe), 'black': (base, base)}[coat]
            for s in (-1, 1):
                a, b, c = hd((s * .01, -.012, .046)), hd((s * .064, -.002, .018)), hd((s * .036, .028, .036))
                tip = hd((s * .05, -.006, .094))
                col = ear[0] if s > 0 else ear[1]
                mid = hd((s * .038, -.012, .046))
                g.face([a, b, tip], 'plain', col, nrm=hdir((s * .3, -1, .2), cl, sl), k=1.05)
                g.face([lerp(a, tip, .12), lerp(b, tip, .12), lerp(mid, tip, .8)], 'plain', 0xE9A79A, nrm=hdir((s * .3, -1, .2), cl, sl), k=.95)
                g.face([b, c, tip], 'plain', col, nrm=hdir((s, .6, .2), cl, sl), k=.9)
                g.face([c, a, tip], 'plain', col, nrm=hdir((-s, .5, .2), cl, sl), k=.8)
                e = hd((s * .025, -.0535, .006))
                blob(g, e, (.0112, .0085, .0115), 0x2A2620 if coat != 'black' else 0xE0B93C, 6, 4, k=lambda h: 1.0)
                blob(g, add(e, mul(hdir((-.25, -1, .5), cl, sl), .0085)), .0034, 'white', 4, 2, k=lambda h: 1.4)
            blob(g, hd((0, -.0715, -.012)), (.0075, .005, .005), 0xD98578, 5, 3)


def hdir(d, c, s):
    return (d[0] * c - d[1] * s, d[0] * s + d[1] * c, d[2])


# ---- shop fronts and doorways -------------------------------------------------------------------------------------------------------
def crate(g, x, y, z, w=.56, d=.4, h=.26, col='wood_warm', fill=None, yaw=0.0, tip=0.0, seed=0, k=1.0):
    """Slatted wooden crate; (x, y) = middle of its footprint. tip: leans forward by this angle (radians). fill: 'tomato',
    'orange', 'lemon', 'apple', 'aubergine', 'bread', 'simit', 'melon' or None."""
    rng = random.Random(f'k{seed}{x:.2f}')
    if not g.detail:
        return
    f = g.f.sub(x, y, z, yaw)
    old, g.f = g.f, Tilt(f, (0, 0, 0), (1, 0, 0), (0, math.cos(tip), math.sin(tip)))
    a, b, t = w / 2, d / 2, .016
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.box(sx * a - sx * .036, sx * a, sy * b - sy * .036, sy * b, 0, h + .008, 'plain', col, k=.86 * k, skip='d')
    n = max(2, round(h / .1))
    sh = h / n
    for i in range(n):
        z0, z1 = i * sh + sh * .1, (i + 1) * sh - sh * .08
        kk = (.82 + .2 * i / n) * k * rng.uniform(.94, 1.06)
        for sy in (-1, 1):
            g.box(-a - .004, a + .004, sy * (b + t), sy * b, z0, z1, 'plain', col, k=kk, ch=.005 if sy < 0 and h > .2 else 0, skip='d')
        for sx in (-1, 1):
            g.box(sx * (a + t), sx * a, -b, b, z0, z1, 'plain', col, k=kk * .95, skip='d')
    top = h - .07 if fill else .02
    if fill in PAINTED:   # a low heap of painted goods with a few real ones on top
        cell, u0, u1 = PAINTED[fill]
        m = (0, 0, top + .05)
        c = [(-a, -b), (a, -b), (a, b), (-a, b)]
        uv = [(u0, .02), (u0, .98), (u1, .98), (u1, .02)] if cell == 'produce0' else [(u0, .02), (u1, .02), (u1, .98), (u0, .98)]
        for i in range(4):
            j = (i + 1) % 4
            g.face([(*c[i], top), (*c[j], top), m], cell, uv=[uv[i], uv[j], ((u0 + u1) / 2, .5)], k=[.8, .8, 1.05], normals=[(0, 0, 1)] * 3)
    else:
        g.face([(-a, -b, top), (a, -b, top), (a, b, top), (-a, b, top)], 'plain', FRUIT[fill][0] if fill else col, nrm=(0, 0, 1), k=.35 if fill else .45)
    if fill:
        goods(g, fill, w - .04, d - .04, top, rng)
    g.f = old


FRUIT = {'tomato': (0xD2402F, .042), 'orange': (0xF08A2A, .046), 'lemon': (0xF3CD3E, .042), 'apple': (0x8DB23C, .044), 'aubergine': (0x4B2F52, .05),
         'melon': (0x3F7A3E, .12), 'peach': (0xEE9A62, .044)}


PAINTED = {'tomato': ('produce0', .015, .315), 'orange': ('produce0', .35, .65), 'lemon': ('produce0', .69, .985), 'bread': ('produce1', .015, .48),
           'simit': ('produce1', .53, .985)}


def loaf(g, c, l, yaw, rng):
    with at(g, *c, yaw):
        i0 = len(g.c)
        blob(g, (0, 0, 0), (.055, l / 2, .05), 0xD08C45, 5, 4, k=lambda h: .72 + .45 * max(0, h))
        for j in range(i0, len(g.c)):
            g.c[j] = mul(g.c[j], rng.uniform(.93, 1.06))
        for q in (-.2, .12):   # scores
            bar(g, (-.026, q * l - .018, .043 - abs(q) * .02), (.026, q * l + .022, .043 - abs(q) * .02), .014, .012, 0xF0D19A, 'plain')


def goods(g, fill, w, d, z, rng):
    """Heaped goods in the box -w/2..w/2, -d/2..d/2 from height z."""
    if fill == 'bread':
        for i in range(4):
            loaf(g, ((i - 1.5) * w / 4.4, rng.uniform(-.03, .03), z + .055 + .025 * (i % 2)), d * .82, rng.uniform(.1, .5), rng)
        loaf(g, (.02, 0, z + .13), d * .8, -.5, rng)
        return
    if fill == 'simit':
        for i in range(5):
            simit(g, ((i % 3 - 1) * w / 3.4 + (.09 if i > 2 else 0), (-.22 if i < 3 else .2) * d, z + .06 + .02 * (i % 2)), (rng.uniform(-.4, .4), -.6, 1), .07, .026, 9, 4, i)
        return
    col, r = FRUIT[fill]
    rr = (r, r, r * .94) if fill != 'aubergine' else (r * .8, r * 1.45, r * .75)
    if fill == 'melon':
        spots = [(-.25, -.2, 0), (.25, -.22, 0), (-.02, .24, 0), (0, -.02, 1)]
        spots = [(a * w, b * d, z + r * .8 + e * r * 1.35) for a, b, e in spots]
    elif fill in PAINTED:
        spots = [(rng.uniform(-.42, .42) * w, ((i % 3 - 1) * .3 + rng.uniform(-.07, .07)) * d, z + .05) for i in range(7)]
    else:
        nx, ny = max(1, int(w / (r * 2.15))), max(1, int(d / (rr[1] * 2.1)))
        spots = [((i - (nx - 1) / 2) * w / nx, (j - (ny - 1) / 2) * d / ny, z + r * .6 + .05 * (1 - abs(i - (nx - 1) / 2) / nx * 2)) for i in range(nx) for j in range(ny)]
    for x, y, zz in spots:
        q = rng.uniform(.88, 1.12)
        i0 = len(g.c)
        blob(g, (x, y, zz), rr, col, 5 if fill != 'melon' else 10, 3 if fill != 'melon' else 6, k=lambda h: q * (.78 + .36 * h))
        if fill == 'melon':
            for t in range(i0, len(g.c)):
                if (t - i0) // 4 % 2:
                    g.c[t] = mul(g.c[t], 1.7)


def stand(g, x, w, goodslist, y=-.02, col='teal', legs=.42, crates='wood_warm', gz=None, seed=0, rise=.3, back=True):
    """Greengrocer's sloping display against the wall: a slatted base and two tiers of tipped crates. gz: ground height
    function (x, y) of the lot, so the base reaches down on the slope."""
    if not g.detail:
        return
    n = len(goodslist[0])
    cw = w / n
    z0 = min(gz(x - w / 2, -.3), gz(x + w / 2, -.3), gz(x - w / 2, -.8), gz(x + w / 2, -.8)) if gz else 0
    zt = (gz(x, -.4) if gz else 0) + legs
    for sx in (-1, 1):   # base cabinet of upright boards
        q = x + sx * (w / 2 - .03)
        g.box(q - .03, q + .03, y - .74, y - .68, z0, zt, 'plain', col, ch=.006, skip='d')
        g.box(q - .018, q + .018, y - .68, y - .02, zt - .3, zt - .05, 'plain', col, k=.85)
        g.box(q - .018, q + .018, y - .68, y - .02, z0 + .04, zt - .34, 'plain', col, k=.72)
    m = max(3, round(w / .16))
    for i in range(m):
        q = x - w / 2 + w * (i + .5) / m
        g.box(q - w / m * .45, q + w / m * .45, y - .715, y - .69, z0 + .02, zt - .012 * (i % 2), 'plain', col, k=(.94, 1.04, .98)[i % 3], skip='bd')
    g.box(x - w / 2, x + w / 2, y - .75, y - .02, zt - .03, zt, 'plain', col, k=1.05, ch=.01)
    for tier, row in enumerate(goodslist):
        for i, f in enumerate(row):
            crate(g, x - w / 2 + cw * (i + .5), y - .55 + tier * .36, zt + .012 + tier * rise, cw - .035, .34, .15, crates, f, tip=.3, seed=seed + tier * 7 + i,
                  k=(1, .92, 1.08)[(i + tier) % 3])
    if len(goodslist) > 1 and back:
        g.box(x - w / 2 + .02, x + w / 2 - .02, y - .36, y - .02, zt, zt + rise, 'plain', col, k=.6, skip='bd')


def teaglass(g, x, y, z, s=1.25, saucer='offwhite'):
    if not g.detail:
        return
    g.lathe(x, y, z, [(0, .002), (.03 * s, .004), (.042 * s, .012 * s)], 8, 'plain', saucer)
    g.lathe(x, y, z + .008 * s, [(.019 * s, 0), (.024 * s, .016 * s), (.016 * s, .042 * s), (.022 * s, .066 * s)], 7, 'plain', 0xA5371A, k=1.1)
    g.lathe(x, y, z + .008 * s, [(.022 * s, .066 * s), (.0245 * s, .08 * s)], 7, 'plain', 0xF4E3D2)
    disc(g, (x, y, z + .074 * s), (0, 0, 1), .021 * s, 7, 0x7E2413)


def stool(g, x, y, z, yaw=0.0, h=.36, col='wood_warm', seat=0xC9A25E):
    """Low tea-house stool with a woven seat."""
    if not g.detail:
        return
    with at(g, x, y, z, yaw):
        q = .15
        for sx in (-1, 1):
            for sy in (-1, 1):
                bar(g, (sx * (q + .025), sy * (q + .025), 0), (sx * (q - .015), sy * (q - .015), h), .032, .032, col, 'plain', up=(1, 0, 0), k=.85)
            bar(g, (sx * q, -q, h * .45), (sx * q, q, h * .45), .022, .022, col, 'plain', k=.8)
        for s in (-1, 1):
            bar(g, (-q, s * q, h * .3), (q, s * q, h * .3), .022, .022, col, 'plain', k=.8)
        for i, (a, b) in enumerate(((.165, 0), (.11, .008), (.055, .014))):   # weave: squares inside squares
            g.box(-a, a, -a, a, h - (.04 if not i else 0) + b - .001, h + b + .006, 'plain', seat, ch=.012 if not i else .004, k=1.0 + .1 * (i % 2), skip='d')


def teatable(g, x, y, z, yaw=0.0, h=.5, r=.29, cloth='red', glasses=2):
    """Small square tea table with a checked cloth, tulip glasses and a sugar bowl."""
    if not g.detail:
        return
    with at(g, x, y, z, yaw):
        for sx in (-1, 1):
            for sy in (-1, 1):
                bar(g, (sx * (r - .02), sy * (r - .02), 0), (sx * (r - .07), sy * (r - .07), h - .03), .036, .036, 'wood_mid', 'plain', up=(1, 0, 0), k=.9)
        g.box(-r, r, -r, r, h - .035, h, 'plain', 'wood_mid', ch=.01)
        n = 5 if cloth else 0   # without a cloth: the bare wooden top
        for i in range(n):
            for j in range(n):
                a, b = -r - .012 + (2 * r + .024) * i / n, -r - .012 + (2 * r + .024) * j / n
                s = (2 * r + .024) / n
                g.face([(a, b, h + .005), (a + s, b, h + .005), (a + s, b + s, h + .005), (a, b + s, h + .005)], 'plain', cloth if (i + j) % 2 else 'cream', nrm=(0, 0, 1))
        q = r + .013
        for i in range(4):
            t = math.pi / 2 * i
            c, e = round(math.cos(t)), round(math.sin(t))
            for j in range(n):
                a, b = -q + 2 * q * j / n, -q + 2 * q * (j + 1) / n

                def pt(u, zz):
                    return (c * u - e * -q, e * u + c * -q, zz)
                dz = .1 + .03 * math.sin(j * 2 + i)
                g.face([pt(a, h - dz), pt(b, h - .1 - .03 * math.sin((j + 1) * 2 + i)), pt(b, h + .005), pt(a, h + .005)], 'plain', cloth if (j + i) % 2 else 'cream', k=[.85, .85, 1, 1],
                       nrm=(e, -c, 0))
        for i in range(glasses):
            teaglass(g, (-.12, .11, .02)[i], (-.08, .09, .16)[i], h + .006, saucer=('offwhite', 'red')[i % 2])
        blob(g, (.03, -.13, h + .03), (.035, .035, .028), 'offwhite', 7, 4)


def mat(g, x, y, z, w=.62, d=.38, col='red', border='wood', yaw=0.0):
    if not g.detail:
        return
    with at(g, x, y, z, yaw):
        g.box(-w / 2, w / 2, -d / 2, d / 2, 0, .018, 'plain', border, ch=.006, skip='d')
        g.box(-w / 2 + .05, w / 2 - .05, -d / 2 + .05, d / 2 - .05, .018, .023, 'plain', col, skip='d')


def bucket(g, x, y, z, r=.13, h=.25, col='blue', inside=.5, yaw=0.0):
    if not g.detail:
        return
    g.lathe(x, y, z, [(r * .74, 0), (r * .98, h * .94)], 11, 'plain', col, k=.92)
    g.lathe(x, y, z, [(r * .98, h * .94), (r * 1.07, h * .95), (r * 1.07, h), (r * .95, h)], 11, 'plain', col, k=1.15)
    g.lathe(x, y, z, [(r * .95, h), (r * .85, h * .6)], 11, 'plain', col, k=.55)
    disc(g, (x, y, z + h * .6), (0, 0, 1), r * .86, 11, col, k=inside)
    with at(g, x, y, z + h * .96, yaw):
        torus(g, (0, 0, 0), (0, .55, .9), r * 1.04, .007, 14, 3, 'pipe', a0=0, a1=math.pi)


def broom(g, x, y, z, h=1.25, col='yellow', lean=.22):
    """Leaning on the wall at y with its bristles on the ground at y - lean."""
    if not g.detail:
        return
    a, b = (x, y - lean, z + .3), (x + .07, y - .02, z + h)
    g.tube([a, b], .013, 5, 'plain', 'wood_warm', caps=True, k=1.1)
    with at(g, x, y - lean - .012, z, .15):
        g.box(-.05, .05, -.03, .03, .25, .33, 'plain', 'red', ch=.012)
        for s in (-1, 1):
            g.face([(-.13, s * .035, .0), (.13, s * .035, .0), (.055, s * .028, .26), (-.055, s * .028, .26)], 'plain', col, k=[.7, .7, 1.05, 1.05], nrm=(0, s, 0))
            g.face([(s * .13, -.035, 0), (s * .13, .035, 0), (s * .055, .028, .26), (s * .055, -.028, .26)], 'plain', col, k=[.62, .62, .95, .95], nrm=(s, 0, .2))


def gas(g, x, y, z, col=0x7D93A8, r=.15, s=1.0):
    """Kitchen gas bottle."""
    if not g.detail:
        return
    r *= s
    g.lathe(x, y, z, [(r * .8, 0), (r * .8, .04 * s)], 12, 'plain', col, k=.6)
    g.lathe(x, y, z, [(r * .84, .035 * s), (r, .1 * s), (r, .36 * s), (r * .82, .45 * s), (r * .3, .49 * s)], 12, 'plain', col)
    g.lathe(x, y, z, [(r * 1.012, .2 * s), (r * 1.012, .27 * s)], 12, 'plain', 'offwhite')
    g.lathe(x, y, z, [(.028, .49 * s), (.028, .55 * s), (0, .56 * s)], 7, 'plain', 'mustard')
    for t in (.3, 2.4, 4.5):
        g.tube([(x + r * .5 * math.cos(t), y + r * .5 * math.sin(t), z + .46 * s), (x + r * .55 * math.cos(t), y + r * .55 * math.sin(t), z + .57 * s)], .011, 4, 'plain', col, k=.9)
    torus(g, (x, y, z + .575 * s), (0, 0, 1), r * .55, .013, 12, 4, col, k=lambda t: 1.1)


def bicycle(g, x, y, z, col='turquoise', yaw=0.0, slope=0.0, lean=.2, basket=True):
    """Leaning back on the wall behind it: (x, y) = ground point between the wheels, forks to local +x."""
    if not g.detail:
        return
    r, L = .31, .5
    old, g.f = g.f, Tilt(g.f.sub(x, y, z, yaw), (0, 0, 0), (1, 0, slope), (0, math.cos(lean), -math.sin(lean)))
    A, B = (-L, 0, r), (L, 0, r)
    for q in (A, B):
        wheel(g, q, r, spokes=10, tube=.017, n=18, rim=0xD8D4CC)
    bb, seat, head, fork = (-.08, 0, .27), (-.2, 0, .72), (.33, 0, .72), (.36, 0, .62)
    for a, b, w in ((A, bb, .012), (A, (-.18, 0, .64), .011), (bb, seat, .016), (bb, fork, .018), ((-.18, 0, .64), head, .017), (B, fork, .013), (fork, (.31, 0, .82), .016)):
        g.tube([a, b], w, 5, 'plain', col, k=1.05)
    g.tube([seat, (-.215, 0, .79)], .01, 4, 'plain', 'pipe')
    blob(g, (-.22, 0, .81), (.125, .065, .032), 'wood', 8, 4, k=lambda h: 1.0 + .3 * h)
    g.tube([(.31, 0, .82), (.3, 0, .87)], .012, 4, 'plain', 'pipe')
    g.tube([(.18, -.25, .88), (.27, -.18, .9), (.31, 0, .87), (.27, .18, .9), (.18, .25, .88)], .012, 4, 'plain', 'pipe', k=1.1)
    for s in (-1, 1):
        g.tube([(.21, s * .235, .884), (.12, s * .28, .87)], .018, 5, 'plain', 'wood', caps=True)
    for q in (A, B):   # mudguards
        torus(g, q, (0, 1, 0), r + .022, .02, 9, 4, col, a0=-2.8 if q is A else -2.4, a1=-.7 if q is A else -.5, squash=1.3)
    torus(g, bb, (0, 1, 0), .075, .009, 12, 3, 'iron', k=lambda t: 1.3)
    g.tube([add(bb, (0, -.05, 0)), add(bb, (.12, -.05, -.1))], .009, 3, 'plain', 'pipe')
    g.box(.085 - .04, .085 + .04, -.1, -.05, .165, .185, 'plain', 'iron')
    if basket:
        zb, c = .72, 0xC79A5C
        for i in range(4):
            u = .1 + .03 * i / 3
            zz = zb + .19 * i / 3
            pts = [(.5 - u * .85, -u * 1.25, zz), (.5 + u * .85, -u * 1.25, zz), (.5 + u * .85, u * 1.25, zz), (.5 - u * .85, u * 1.25, zz)]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                bar(g, a, b, .012, .046, c, 'plain', k=.85 + .1 * (i % 2) + .05 * i)
        tuft(g, (.5, 0, zb + .17), (.13, .15, .13), 7, 'leaf3', 'light', .3, 4)
    g.f = old


def cage(g, x, z, y=0.0, col='mustard', bird='yellow'):
    """Birdcage on a bracket beside a window or door."""
    if not g.detail:
        return
    c = (x, y - .27, z)
    g.tube([(x, y, z + .62), (x, y - .2, z + .66), (x, y - .27, z + .62), (x, y - .27, z + .5)], .011, 4, 'plain', 'iron', k=1.3)
    g.lathe(*c, [(0, 0), (.15, 0), (.16, .015), (.16, .055), (.15, .06), (0, .05)], 10, 'plain', col, k=.95)
    for i in range(10):
        t = TAU * i / 10
        d = (math.cos(t), math.sin(t))
        g.tube([(c[0] + d[0] * .148, c[1] + d[1] * .148, z + .05), (c[0] + d[0] * .148, c[1] + d[1] * .148, z + .3), (c[0] + d[0] * .1, c[1] + d[1] * .1, z + .42), (c[0], c[1], z + .48)],
               .005, 3, 'plain', col, k=1.1)
    torus(g, add(c, (0, 0, .3)), (0, 0, 1), .149, .007, 12, 3, col)
    blob(g, add(c, (0, 0, .49)), .022, col, 6, 4)
    g.tube([add(c, (-.14, 0, .17)), add(c, (.14, 0, .17))], .006, 3, 'plain', 'wood_mid')
    blob(g, add(c, (.02, 0, .215)), (.05, .032, .036), bird, 7, 5)
    blob(g, add(c, (.062, 0, .247)), .024, bird, 6, 4)
    blob(g, add(c, (.09, 0, .245)), (.012, .006, .007), 'orange', 4, 3)
    g.face([add(c, q) for q in ((-.02, -.012, .22), (-.1, -.008, .185), (-.1, .008, .185), (-.02, .012, .22))], 'plain', bird, mat='leaf', k=.85, nrm=(0, 0, 1))


def peppers(g, x, z, l=.7, y=0.0, col='red', seed=0):
    """String of drying peppers."""
    if not g.detail:
        return
    rng = random.Random(f'p{seed}')
    g.tube([(x, y - .05, z), (x, y - .05, z - l)], .006, 3, 'plain', 'sand')
    n = round(l / .042)
    for i in range(n):
        zz = z - .06 - (l - .06) * i / n
        t = i * 2.4
        d = (math.cos(t) * .075, -abs(math.sin(t)) * .055 - .012, -.075 - .03 * rng.random())
        a = (x, y - .055, zz)
        g.tube([a, add(a, mul(d, .55)), add(a, d)], [.017, .021, .003], 5, 'plain', mix(col, 'orange', rng.uniform(0, .35)), k=rng.uniform(.8, 1.15))


def board(g, x, y, z, yaw=0.0, cream='cream'):
    """Chalk A-board with a few painted lines."""
    if not g.detail:
        return
    with at(g, x, y, z, yaw):
        for s in (-1, 1):
            t = .24
            old, g.f = g.f, Tilt(g.f, (0, s * .2, 0), (-s, 0, 0), (0, -s * math.cos(t), -math.sin(t)))
            g.box(-.24, .24, -.014, .014, 0, .82, 'plain', 'wood_warm', ch=.008)
            g.box(-.2, .2, -.018, -.014, .1, .78, 'plain', 0x2F4A48, skip='b')
            for i, (w, zz) in enumerate(((.26, .66), (.3, .54), (.22, .45), (.28, .36), (.16, .25))):
                g.face([(-w / 2, -.0195, zz), (w / 2, -.0195, zz), (w / 2 - .01, -.0195, zz + (.05 if not i else .022)), (-w / 2 + .01, -.0195, zz + (.05 if not i else .022))],
                       'plain', ('mustard', cream, 'pink', cream, cream)[i], nrm=(0, -1, 0))
            g.f = old


def kilim(g, x0, x1, z, l, cols, y=-.02, n=9):
    """Rug aired over a sill or rail, banded in `cols`."""
    if not g.detail:
        g.face([(x0, y - .04, z - l), (x1, y - .04, z - l), (x1, y - .04, z), (x0, y - .04, z)], 'plain', cols[0], nrm=(0, -1, 0))
        return
    P = [[(x0 + (x1 - x0) * j / 4, y - .05 - .012 * math.sin(j * 1.7 + i * .5) - .02 * min(1, i / 2), z + .012 - l * i / n) for j in range(5)] for i in range(n + 1)]
    sheet(g, P, 'plain', lambda i, j: cols[i % len(cols)], k=lambda i, j: 1.05 - .12 * i / n)
    for j in range(9):   # fringe
        q = x0 + (x1 - x0) * (j + .5) / 9
        g.face([(q - .02, y - .072, z - l - .06), (q + .02, y - .072, z - l - .06), (q + .025, y - .072, z - l + .015), (q - .025, y - .072, z - l + .015)], 'plain', 'cream', nrm=(0, -1, 0))


def barrow(g, x, y, z, yaw=0.0):
    """Two-step flower stall full of buckets."""
    if not g.detail:
        g.box(x - .6, x + .6, y - .3, y + .3, z, z + .75, 'plain', 'pink', skip='bd')
        return
    with at(g, x, y, z, yaw):
        col = 0x5B8F7B
        for zz, y0, y1 in ((.36, -.34, .02), (.66, .0, .33)):
            g.box(-.62, .62, y0, y1, zz - .035, zz, 'plain', col, ch=.01, k=1.08)
            for q in (-.58, 0, .58):
                g.box(q - .025, q + .025, y0 + .03, y0 + .08, 0, zz - .035, 'plain', col, k=.8, skip='td')
                g.box(q - .025, q + .025, y1 - .07, y1 - .02, 0, zz - .035, 'plain', col, k=.65, skip='td')
            g.box(-.6, .6, y0 + .035, y0 + .055, zz - .16, zz - .06, 'plain', col, k=.92)
        rng = random.Random(7)
        rows = (((-.45, 'red'), (-.15, 'offwhite'), (.15, 0xC85AA0), (.45, 'yellow')), ((-.42, 0xF29BB4), (-.1, 'orange'), (.2, 0x8C6CC9), (.48, 'red')))
        for (zz, yy), row in zip(((.36, -.16), (.66, .16)), rows):
            for q, c in row:
                r = rng.uniform(.095, .115)
                h = rng.uniform(.17, .23)
                bc = rng.choice(('pipe', 'pipe', 'teal', 'offwhite'))
                g.lathe(q, yy, zz, [(r * .75, 0), (r, h), (r * .88, h), (r * .8, h * .8)], 7, 'plain', bc, k=.95)
                up = (q, yy - .01, zz + h + .08)
                tuft(g, up, (.12, .11, .11), 5, 'leaf0', rng.choice(('mid', 'light')), .24, round(q * 100), core=False)
                umbels(g, add(up, (0, 0, .0)), (.13, .12, .17), 6, c, .04, round(q * 50))


def planter(g, x, y, z, w=.95, d=.42, h=.42, col='wood_warm', yaw=0.0, bloom=None):
    """Wooden street planter, boarded, with a lush row in it."""
    if not g.detail:
        return
    with at(g, x, y, z, yaw):
        a, b = w / 2, d / 2
        for i in range(3):
            z0, z1 = .05 + (h - .05) * i / 3, .05 + (h - .05) * (i + 1) / 3 - .012
            g.box(-a, a, -b, b, z0, z1, 'plain', col, ch=.01, k=(.88, 1.0, 1.06)[i], skip='td')
        for s in (-1, 1):
            for t in (-1, 1):
                g.box(s * a - s * .05, s * a + s * .015, t * b - t * .05, t * b + t * .015, 0, h + .02, 'plain', col, ch=.008, k=.84, skip='d')
        g.face([(-a, -b, h - .05), (a, -b, h - .05), (a, b, h - .05), (-a, b, h - .05)], 'plain', 0x4A342C, nrm=(0, 0, 1))
        for i, q in enumerate((-.3, .02, .32)):
            tuft(g, (q * w / .95, 0, h + .1), (.2, .17, .18), 6, 'leaf0' if i != 1 else 'leaf3', ('mid', 'light', 'dark')[i], .5, i + 3)
        if bloom is not None:
            flowers(g, (0, 0, h + .13), (w * .45, .2, .2), 9, bloom, .055, 2)


def oval(c, a, b, ra, rb, n=10, p=2.6):
    """Closed ring of points around c in the plane of a and b; p = 2 ellipse, more = boxier."""
    out = []
    for i in range(n):
        t = TAU * i / n
        u, v = math.cos(t), math.sin(t)
        out.append(add(c, add(mul(a, ra * math.copysign(abs(u) ** (2 / p), u)), mul(b, rb * math.copysign(abs(v) ** (2 / p), v)))))
    return out


def loft(g, rings, col, k=(.86, .26), caps=True):
    """Smooth skin over closed rings of points, for bodywork. k: brightness = k0 + k1 * upward part of the normal."""
    m, n = len(rings), len(rings[0])
    mid = [mul(tuple(map(sum, zip(*r))), 1 / n) for r in rings]

    def nn(i, j):
        v = norm(cross(sub(rings[i][(j + 1) % n], rings[i][j - 1]), sub(rings[min(i + 1, m - 1)][j], rings[max(i - 1, 0)][j])))
        return v if dot(v, sub(rings[i][j], mid[i])) > 0 else mul(v, -1)
    N = [[nn(i, j) for j in range(n)] for i in range(m)]
    for i in range(m - 1):
        for j in range(n):
            q = [(i, j), (i, (j + 1) % n), (i + 1, (j + 1) % n), (i + 1, j)]
            ns = [N[a][b] for a, b in q]
            g.face([rings[a][b] for a, b in q], 'plain', col, normals=ns, nrm=add(ns[0], ns[2]), k=[k[0] + k[1] * v[2] for v in ns])
    if caps:
        for r, d in ((rings[0], sub(mid[0], mid[1])), (rings[-1], sub(mid[-1], mid[-2]))):
            g.face(r, 'plain', col, nrm=d, k=k[0] + k[1] * norm(d)[2])


def chestnuts(g, x, y, z, yaw=0.0):
    """Chestnut and corn seller's cart: green box on two big wheels, a round griddle, a yellow parasol."""
    green, cream, gold = 0x3E7F68, 0xF3E4C4, 0xE2AE3C
    with at(g, x, y, z, yaw):
        px, py, ze, za, R = .08, .1, 1.98, 2.34, .86
        rim = [(px + R * math.cos(TAU * (i + .5) / 8), py + R * math.sin(TAU * (i + .5) / 8), ze) for i in range(8)]
        if not g.detail:
            for i in range(0, 8, 2):
                g.face([rim[i], rim[(i + 2) % 8], (px, py, za)], 'plain', gold, nrm=(0, 0, 1))
            g.box(-.5, .5, -.28, .28, .3, .86, 'plain', green, skip='bd')
            return
        g.box(-.52, .52, -.28, .28, .38, .82, 'plain', green, ch=.02)
        for s in (-1, 1):
            for q in (-.49, 0, .49):
                g.box(q - .022, q + .022, s * .28, s * .294, .4, .81, 'plain', cream, skip='f' if s > 0 else 'b')
            for q in (-.245, .245):
                disc(g, (q, s * .286, .6), (0, s, 0), .13, 12, gold)
                blob(g, (q, s * .285, .59), (.062, .02, .058), 0x6E3A20, 7, 4)
        g.box(-.57, .57, -.33, .33, .82, .865, 'plain', cream, ch=.012)
        g.lathe(-.24, -.03, .865, [(.25, 0), (.275, .075), (.255, .08), (.235, .045)], 14, 'plain', 'iron', k=1.5)
        disc(g, (-.24, -.03, .908), (0, 0, 1), .24, 14, 0x8A3A20, k=.9)
        rng = random.Random(4)
        for i in range(12):
            t, q = i * 2.4, .2 * math.sqrt((i + .3) / 12)
            blob(g, (-.24 + q * math.cos(t), -.03 + q * math.sin(t), .932 + .02 * (i < 5)), (.042, .036, .03), (0x7A4224, 0x8E5230, 0x693519)[i % 3], 5, 3, k=lambda h: .9 + .4 * h)
        for i in range(5):   # corn on the cob
            c = (.2 + .085 * (i % 4), -.17 + .02 * (i % 2), .9 + .055 * (i // 4))
            blob(g, c, (.034, .12, .034), 0xF2C33F, 6, 5)
            blob(g, add(c, (0, .12, 0)), (.03, .06, .026), 0x86B156, 5, 3)
        for i in range(3):   # paper cones
            g.lathe(.22 + .12 * i, .17, .865, [(.012, 0), (.05, .13)], 7, 'plain', cream, k=1.05)
            blob(g, (.22 + .12 * i, .17, .99), (.045, .045, .025), 0x7A4224, 6, 3)
        for s in (-1, 1):
            wheel(g, (-.2, s * .34, .3), .3, tyre='iron', rim=gold, spokes=8, tube=.022, n=14)
            g.tube([(.5, s * .22, .62), (.7, s * .22, .7), (.88, s * .22, .74)], .017, 5, 'plain', 'wood_warm')
            g.box(.4, .45, s * .22 - .025, s * .22 + .025, 0, .4, 'plain', green, k=.75, skip='td')
        g.tube([(.88, -.22, .74), (.88, .22, .74)], .017, 5, 'plain', 'wood_warm')
        g.tube([(-.2, -.34, .3), (-.2, .34, .3)], .02, 5, 'plain', 'iron', k=1.3)
        g.tube([(px, py, .86), (px, py, za + .05)], .022, 6, 'plain', cream)
        blob(g, (px, py, za + .06), .04, gold, 6, 4)
        for i in range(8):
            a, b = rim[i], rim[(i + 1) % 8]
            top = (px, py, za)
            c = gold if i % 2 else cream
            ma, mb = [add(lerp(v, top, .5), (0, 0, .05)) for v in (a, b)]
            n0 = norm(add(sub(lerp(a, b, .5), (px, py, ze)), (0, 0, .9)))
            for f, kk in (([a, b, mb, ma], [.98, .98, 1.08, 1.08]), ([ma, mb, top], [1.08, 1.08, 1.14])):
                g.face(f, 'plain', c, nrm=n0, k=kk)
                g.face([add(v, (0, 0, -.012)) for v in f], 'plain', c, nrm=mul(n0, -1), k=.6)
            v = [a, add(a, (0, 0, -.07)), add(lerp(a, b, .5), (0, 0, -.13)), add(b, (0, 0, -.07)), b]
            o = norm((n0[0], n0[1], 0))
            g.face(v, 'plain', c, nrm=o, k=[1, .92, .88, .92, 1])
            g.face([sub(q, mul(o, .008)) for q in v], 'plain', c, nrm=mul(o, -1), k=.62)


def potsteps(g, x, y, z, w=.72):
    """Three stone steps against the wall, crowded with pots."""
    if not g.detail:
        return
    for i in range(3):
        g.box(x - w / 2, x + w / 2, y - .32 * (3 - i), y - .32 * (2 - i) if i < 2 else y, z, z + .2 * (i + 1), 'stone', 'step', ch=.014, skip='bd', k=.94 + .04 * i)
    for i, q, r, kind, o in ((0, -.2, .13, 'gera', dict(bloom='red')), (0, .17, .12, 'swords', {}), (1, .2, .13, 'gera', dict(bloom='yellow')), (1, -.17, .12, 'fern', dict(tincol='mustard')),
                             (2, -.14, .15, 'tall', {}), (2, .2, .13, 'herb', dict(tone='light', bloom='pink'))):
        bush(g, x + q, y - .32 * (2.5 - i), z + .2 * (i + 1), r, kind, seed=i * 3 + round(q * 10), big=1.2, **o)


# ---- street furniture: stands exactly where the city's own pieces stand, which the game hides inside the zone -------------------------------
LAMP = 0x5A514C


def lamp(g, *_):
    """Cast-iron lamp post, arm to local -y; the lantern hangs where the game puts its light."""
    c = (0, -.95, 4.75)
    if not g.detail:
        g.tube([(0, 0, 0), (0, 0, 4.7)], .06, 3, 'plain', LAMP)
        g.tube([(0, 0, 4.6), c], .04, 3, 'plain', LAMP)
        g.box(-.15, .15, -1.1, -.8, 4.33, 4.72, 'plain', 'cream', skip='d')
        return
    for r0, h0, r1, h1, k in ((.17, 0, .17, .07, .95), (.17, .07, .135, .1, 1.5), (.125, .1, .1, .5, 1.0), (.13, .5, .13, .55, 1.15), (.13, .55, .062, .66, 1.45), (.058, .66, .05, 2.5, 1.05),
                              (.075, 2.5, .075, 2.55, 1.3), (.075, 2.55, .048, 2.6, 1.5), (.048, 2.6, .04, 4.45, 1.1), (.06, 4.45, .06, 4.5, 1.3), (.06, 4.5, .02, 4.62, 1.5), (.035, 4.62, 0, 4.72, 1.4)):
        g.lathe(0, 0, 0, [(r0, h0), (r1, h1)], 8, 'plain', LAMP, k=k)
    for i in range(8):   # fluted foot
        t = TAU * i / 8
        e = (math.cos(t), math.sin(t), 0)
        g.tube([add(mul(e, .128), (0, 0, .11)), add(mul(e, .102), (0, 0, .49))], .014, 3, 'plain', LAMP, k=1.45)
    g.tube([(0, 0, 4.28), (0, -.1, 4.6), (0, -.32, 4.86), (0, -.62, 4.94), (0, -.88, 4.93), (0, -.95, 4.86)], .026, 6, 'plain', LAMP, k=1.25)
    g.tube([(0, -.03, 3.9), (0, -.12, 4.18), (0, -.33, 4.38), (0, -.5, 4.55), (0, -.5, 4.7), (0, -.4, 4.74), (0, -.34, 4.66), (0, -.39, 4.6)], .016, 5, 'plain', LAMP, k=1.35)
    x, y, z = c
    lo, hi, a, b = z - .42, z - .06, .12, .17
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        tx, ty = ((1, -1), (1, 1), (-1, 1), (-1, -1))[i]
        g.face([(x + sx * a, y + sy * a, lo), (x + tx * a, y + ty * a, lo), (x + tx * b, y + ty * b, hi), (x + sx * b, y + sy * b, hi)], 'glass3', 0xFFF3D2,
               uv=[(.45, .36), (.55, .36), (.55, .53), (.45, .53)], nrm=(sx + tx, sy + ty, -.2), k=1.15)
        bar(g, (x + sx * a, y + sy * a, lo), (x + sx * b, y + sy * b, hi), .024, .024, LAMP, 'plain', k=1.35)
        g.face([(x + sx * .22, y + sy * .22, hi + .03), (x + tx * .22, y + ty * .22, hi + .03), (x + tx * .07, y + ty * .07, hi + .17), (x + sx * .07, y + sy * .07, hi + .17)], 'plain', LAMP,
               nrm=(sx + tx, sy + ty, 1.5), k=[1.55, 1.55, 1.1, 1.1])
    g.box(x - .22, x + .22, y - .22, y + .22, hi - .01, hi + .03, 'plain', LAMP, k=1.25, skip='t')
    g.box(x - .135, x + .135, y - .135, y + .135, lo - .03, lo, 'plain', LAMP, k=1.2)
    g.lathe(x, y, lo - .1, [(.0, 0), (.045, .02), (.03, .07)], 6, 'plain', LAMP, k=1.2)
    g.lathe(x, y, hi + .17, [(.075, 0), (.05, .03), (.02, .05), (.035, .075), (0, .12)], 7, 'plain', LAMP, k=1.4)


def scooter(g, col, box):
    """Rounded step-through scooter leaning on its stand, front to local +x. box: colour of the courier's box or None."""
    if not g.detail:
        return
    X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    dark = 0x3A3138
    a = math.radians(5)
    with at(g, 0, 0, 0, ex=X, ey=(0, math.cos(a), math.sin(a))):
        for x in (-.62, .62):
            torus(g, (x, 0, .22), Y, .175, .05, 12, 5, dark, k=lambda t: 1.1 + .25 * math.cos(t))
            for s in (-1, 1):
                disc(g, (x, s * .035, .22), (0, s, 0), .14, 12, 'offwhite', k=.95)
                disc(g, (x, s * .042, .22), (0, s, 0), .055, 8, 'pipe', k=.8)
        loft(g, [oval((x, 0, z), Y, Z, w, h) for x, z, w, h in ((-.95, .55, .05, .06), (-.9, .54, .13, .13), (-.74, .52, .195, .2), (-.55, .5, .205, .215), (-.36, .47, .175, .2), (-.22, .42, .13, .16), (-.16, .37, .1, .1))], col)
        for s in (-1, 1):   # cowl line and vents
            g.tube([(-.86, s * .165, .5), (-.6, s * .21, .47), (-.32, s * .172, .44)], .011, 4, 'plain', 'offwhite')
            for i in range(3):
                g.box(-.72 + i * .06, -.69 + i * .06, s * .195 - .012, s * .195 + .012, .56, .63, 'plain', dark, k=1.2)
        g.box(-.24, .4, -.17, .17, .22, .285, 'plain', col, ch=.02, k=.9)
        for q in (-.09, 0, .09):
            g.box(-.18, .34, q - .025, q + .025, .285, .295, 'plain', dark, skip='d', k=1.2)
        shield = []
        for t in range(6):   # leg shield, its edges swept back
            u = t / 5
            w = .2 * (1 - .25 * abs(2 * u - .9) ** 2.5)
            shield.append([(q[0] - .9 * q[1] ** 2, q[1], q[2]) for q in oval((.37 + .1 * u + .03 * math.sin(math.pi * u), 0, .25 + .72 * u), Y, X, w, .035, 10, 3)])
        loft(g, shield, col)
        torus(g, (.62, 0, .22), Y, .2, .05, 9, 7, col, a0=-2.7, a1=-.25, squash=1.7, k=lambda t: 1.0 + .08 * math.cos(t))
        g.tube([(.62, .075, .22), (.56, .06, .5), (.49, .03, .8)], .02, 5, 'plain', 'pipe')
        g.tube([(.62, -.075, .22), (.56, -.06, .5), (.49, -.03, .8)], .02, 5, 'plain', 'pipe')
        loft(g, [oval((x, 0, z), Y, Z, w, h) for x, z, w, h in ((.38, 1.03, .05, .04), (.42, 1.04, .1, .07), (.52, 1.05, .105, .085), (.59, 1.05, .085, .08))], col)
        torus(g, (.592, 0, 1.05), X, .072, .014, 12, 5, 'offwhite')
        disc(g, (.596, 0, 1.05), X, .068, 12, 0xFFF1C4, k=1.1)
        for s in (-1, 1):
            g.tube([(.47, s * .08, 1.08), (.43, s * .22, 1.12), (.4, s * .27, 1.12)], .014, 5, 'plain', 'pipe')
            g.tube([(.4, s * .26, 1.12), (.36, s * .37, 1.11)], .022, 6, 'plain', dark, caps=True, k=1.2)
            g.tube([(.42, s * .2, 1.12), (.43, s * .27, 1.28)], .008, 3, 'plain', 'pipe')
            blob(g, (.43, s * .29, 1.32), (.018, .055, .04), 'pipe', 6, 3)
        loft(g, [oval((x, 0, z), Y, Z, w, h) for x, z, w, h in ((-.8, .755, .06, .02), (-.72, .765, .14, .048), (-.4, .757, .135, .046), (-.24, .735, .07, .025))], 0x6B4433)
        blob(g, (-.95, 0, .6), (.03, .06, .04), 'red', 6, 4)
        g.box(-.985, -.97, -.09, .09, .38, .49, 'plain', 'offwhite', skip='')
        g.tube([(-.25, -.13, .2), (-.5, -.16, .19), (-.84, -.17, .24)], [.02, .035, .032], 6, 'plain', 'pipe', caps=True, k=.85)
        g.tube([(-.1, .12, .24), (-.14, .22, .0)], .012, 4, 'plain', 'iron', k=1.3)
        if box:
            for s in (-1, 1):
                g.tube([(-.6, s * .1, .74), (-.8, s * .12, .8), (-1.02, s * .12, .8)], .012, 4, 'plain', 'pipe')
            g.box(-1.06, -.64, -.22, .22, .81, 1.16, 'plain', box, ch=.035)
            g.box(-1.075, -.625, -.235, .235, 1.12, 1.2, 'plain', 'offwhite', ch=.03)
            for s in (-1, 1):
                torus(g, (-.85, s * .222, .97), (0, s, 0), .075, .02, 10, 4, 'mustard', squash=.4)


def elecbox(g, *_):
    if not g.detail:
        return
    col = 0xA3AD9E
    g.box(-.46, .46, -.24, .24, 0, .09, 'stone', 'stone', ch=.015, skip='d')
    g.box(-.42, .42, -.2, .2, .09, 1.14, 'plain', col, ch=.035)
    g.box(-.46, .46, -.245, .235, 1.13, 1.2, 'plain', col, ch=.025, k=1.12)
    for s in (-1, 1):
        x0, x1 = (-.38, -.015) if s < 0 else (.015, .38)
        g.box(x0, x1, -.216, -.2, .15, 1.08, 'plain', col, ch=.008, skip='b', k=1.06)
        for q in range(4):
            g.box(x0 + .07, x1 - .07, -.224, -.216, .24 + q * .045, .26 + q * .045, 'plain', col, skip='b', k=.55)
    g.box(-.06, -.035, -.235, -.216, .6, .72, 'plain', 'iron', skip='b', k=1.4)
    g.face([(.11, -.2185, .74), (.29, -.2185, .74), (.2, -.2185, .9)], 'plain', 'yellow', nrm=(0, -1, 0))
    g.box(-.3, -.12, -.2185, -.216, .78, .93, 'plain', 'offwhite', skip='b', k=.95)
    g.box(-.28, -.16, -.22, -.2185, .87, .9, 'plain', 'coral', skip='b')


def bin(g, *_):
    """Green wheelie bin."""
    if not g.detail:
        return
    col, X, Y = 0x4E8B62, (1, 0, 0), (0, 1, 0)
    loft(g, [oval((0, 0, z), X, Y, w, d, 12, 5) for z, w, d in ((.07, .25, .27), (.5, .275, .3), (.52, .29, .315), (.56, .29, .315), (.58, .28, .305), (.92, .305, .335))], col, (.9, .1))
    loft(g, [oval((0, y, z), X, Y, w, d, 12, 5) for y, z, w, d in ((0, .91, .335, .37), (0, .965, .335, .37), (.01, 1.01, .27, .3), (.02, 1.025, .12, .14))], col, (.98, .2))
    g.tube([(-.2, .36, .95), (-.2, .42, .96), (.2, .42, .96), (.2, .36, .95)], .018, 5, 'plain', col, k=.8)
    for s in (-1, 1):
        torus(g, (s * .27, .22, .1), X, .07, .03, 10, 5, 0x3A3138, k=lambda t: 1.2)
    g.box(-.11, .11, -.318, -.306, .68, .82, 'plain', 'offwhite', skip='b')
    g.box(-.02, .02, -.322, -.318, .7, .8, 'plain', col, skip='b')
    g.box(-.05, .05, -.3225, -.318, .735, .765, 'plain', col, skip='b')


SCOOTERS = ((0xA5D6BC, 'coral'), (0xF0DDB4, None), (0xC9473C, 0x3F6FB0), (0x5B86C4, None))   # paint, courier's box
FURNITURE = {'K_lamp_street': lamp, 'K_scooter': scooter, 'K_elecbox': elecbox, 'K_trash': bin}


def furniture(g, site):
    """Everything of FURNITURE the game hides (same zone, no building), at the same spot, heading and tilt."""
    parked = 0
    found = [(site.locate(p['p'][0], -p['p'][2])[0], n, p) for n, p, b in site.placements if b is None and ground.inside(p['p'][0], p['p'][2])]
    for _, n, p in sorted(found, key=lambda q: q[0]):
        draw = next((f for k, f in FURNITURE.items() if n.startswith(k)), None)
        if not draw:
            continue
        x, y, z, w = p['r'][0], -p['r'][2], p['r'][1], p['r'][3]
        ex = (1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w))
        ey = (2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w))
        paint = (None, None)
        if draw is scooter:
            paint = SCOOTERS[parked % 4][0], SCOOTERS[parked][1] if parked < 4 else None
            parked += 1
        with at(g, p['p'][0], -p['p'][2], p['p'][1], ex=ex, ey=ey):
            draw(g, *paint)


# ---- placement ---------------------------------------------------------------------------------------------------------------------------
class House:
    """One lot with short cuts to its sills, grilles, steps and pavement. Everything is looked up by position, so small
    changes of the houses' data do not need a change here."""
    def __init__(self, lot, detail):
        self.lot, self.f = lot, houses.front_items(lot)
        self.g = G(f'P_{lot.id}' + ('' if detail else '_far'), lot.frame, detail)
        self.gz = lot.gz

    def pick(self, key, x, z=None, far=.9):
        best = min(self.f[key], key=lambda q: abs((q[0] + q[1]) / 2 - x) + (abs(q[2] - z) if z is not None else 0), default=None)
        if best is None or abs((best[0] + best[1]) / 2 - x) + (abs(best[2] - z) if z is not None else 0) > far:
            print('props: nothing near', self.lot.id, key, x, z)
            return None
        return best

    def wall_y(self, z):
        return next((y for a, b, y in self.f['planes'] if a <= z < b), self.f['planes'][-1][2])

    def pot(self, x, y, r=.17, kind='herb', z=None, **o):
        bush(self.g, x, y, self.gz(x, y) - .012 if z is None else z, r, kind, **o)

    def step(self, x, y):
        """Top of the tread at (x, y), or the pavement."""
        return max([t[4] for t in self.f['treads'] if t[0] <= x <= t[1] and t[2] <= y <= t[3] + .01], default=self.gz(x, y))

    def mat(self, x, y, col):
        rise = (self.gz(x + .25, y) - self.gz(x - .25, y)) / .5
        with at(self.g, x, y, self.gz(x, y) + .015, ex=(1, 0, rise), ey=(0, 1, 0)):
            mat(self.g, 0, 0, 0, col=col)

    def windowbox(self, x, z, kind='herb', col='terracotta', fill=.82, **o):
        q = self.pick('sills', x, z)
        if q and self.g.detail:
            w = (q[1] - q[0]) * fill
            c = trough(self.g, (q[0] + q[1]) / 2, q[3] + .12, q[2], w, .19, .18, col)
            plant(self.g, c, .115, kind, w=w / 2 - .05, **o)

    def sillpot(self, x, z, kind='herb', r=.12, at_=.5, **o):
        q = self.pick('sills', x, z)
        if q:
            bush(self.g, q[0] + (q[1] - q[0]) * at_, q[3] + .14, q[2], r, kind, **o)

    def grillebox(self, x, kind='herb', **o):
        q = self.pick('grilles', x)
        if q and self.g.detail:
            deep = -q[3] > .2
            w = (q[1] - q[0]) * .8
            d = .17 if deep else .15
            c = trough(self.g, (q[0] + q[1]) / 2, q[3] + (.13 if deep else .115), q[2] + .02, w, d, .17)
            plant(self.g, c, .1, kind, w=w / 2 - .05, **o)

    def roof(self):
        return self.f['top'] + .06

    # Things on the wall find the plane of their storey themselves: many houses step back or jut out.
    def sign(self, x, z, i, w=1.2, **o):
        sign(self.g, x, z, i, w, y0=self.wall_y(z + .6), **o)

    def ac(self, x, z, **o):
        ac(self.g, x, self.wall_y(z), z, **o)

    def dish(self, x, z, aim, **o):
        dish(self.g, x, self.wall_y(z), z, aim, **o)

    def under(self, x0, x1, z, items, **o):
        """Washing line below the sills nearest to height z."""
        q = self.pick('sills', (x0 + x1) / 2, z, 2)
        if q:
            self.line(x0, x1, q[2] - .07, items, out=.36, **o)

    def line(self, x0, x1, z, items, sag=.1, out=.3, **o):
        """Washing line on two short irons in front of the wall."""
        y = self.wall_y(z)
        washing(self.g, (x0, y - out, z), (x1, y - out, z), items, sag, **o)
        if self.g.detail:
            for x in (x0, x1):
                self.g.tube([(x, y, z - .03), (x, y - out, z)], .012, 4, 'plain', 'iron')


def L0(h):
    g = h.g
    h.pot(.44, -.3, .17, 'gera', seed=1, big=1.15, bloom='offwhite', tone='light')
    h.pot(2.4, -.2, .15, 'swords', seed=2, big=1.1)
    h.grillebox(3.6, 'broad', tone='light', seed=3)
    h.grillebox(5.05, 'gera', bloom=['red', 'pink'], seed=4)
    h.sillpot(.8, 4.1, 'broad', .12, tone='light', seed=5)
    h.sillpot(.8, 7.2, 'swords', .12, .35, seed=6)
    h.windowbox(5.0, 7.2, 'gera', bloom=['orange', 'red'], seed=7)
    h.ac(3.64, 6.42, hose=0, w=.78)
    h.under(2.0, 5.2, 10.1, [('sheet', 'offwhite'), ('trousers', 0x5F87C4), ('tee', 'coral'), ('towel', 'mustard')], seed=21)
    h.mat(1.3, -.6, 'teal')
    dish(g, 4.9, .55, h.roof(), -.55, mount='roof')
    # the corner towards the top of the street: ivy spilling from the first-floor sill, meter box and its hose below
    if h.lot.other:
        fr, w = h.lot.other
        ux, uy = h.lot.frame.u
        q = fr((w, 0, 0))
        x, y = q[0] - h.lot.frame.o[0], q[1] - h.lot.frame.o[1]
        b = (x * ux + y * uy, -x * uy + y * ux)
        L = math.hypot(*b)
        with at(g, *b, 0, math.atan2(-b[1], -b[0])):   # the cut tip, w = L
            m = L / 2
            if g.detail:
                zs = 4.1
                c = trough(g, m, -.05, zs, .66, .2, .18)
                plant(g, c, .13, 'broad', 'light', 9, 1.2, w=.32)
                ivy(g, m, -.17, zs + .16, [(-.34, 1.0), (.03, .5), (.4, 1.8)], seed=2)
                c = trough(g, m, -.05, 7.15, .7, .2, .18)
                plant(g, c, .13, 'swords', seed=8)
                plant(g, add(c, (-.2, 0, 0)), .1, 'swords', seed=9)
                plant(g, add(c, (.2, 0, 0)), .1, 'swords', seed=10)
                e = min(L - .12, m + .74)
                junction(g, e, 2.62, w=.3)
                g.tube([(e + .04, -.06, 2.63), (e + .05, -.07, 2.3), (e - .02, -.08, 2.12), (e - .14, -.07, 2.12), (e - .19, -.05, 2.3), (e - .19, -.02, 2.5)], .024, 5, 'plain', 'cable', k=1.3)
                c = trough(g, m, .03, .97, .74, .15, .17)
                plant(g, c, .11, 'fern', 'light', 12, 1.2, w=.33)


def L1(h):
    g = h.g
    h.sillpot(.72, .9, 'broad', .125, .5, tone='light', seed=1, big=1.2)
    h.sillpot(1.72, .9, 'gera', .13, .55, tone='light', seed=2, big=1.2, bloom='pink')
    h.pot(.36, -.36, .23, 'broad', seed=3, big=1.4)
    h.pot(.86, -.32, .19, 'tall', tone='light', seed=4, big=1.2)
    h.pot(.68, -.8, .14, 'gera', seed=5, big=1.15, bloom='yellow')
    h.line(1.12, 2.14, .84, [('dress', 0x5C9BC9, 0x4C86BC), ('towel', 0xE79AB0)], .02, out=.6, wind=.03, seed=9)
    bucket(g, 1.98, -.32, h.gz(1.98, -.32), .14, .27, 'blue', yaw=.4)
    h.line(.3, 3.66, 8.35, [('trousers', 0x6F93C9), ('tee', 'coral'), ('towel', 0x9CC25A), ('shirt', 'offwhite'), ('socks', 'mustard'), ('baby', 'pink')], .12, seed=1)
    antenna(g, 2.9, .7, h.roof(), .5)


def L2(h):
    g = h.g
    b = h.pick('balconies', 2.7)
    h.grillebox(2.75, 'gera', bloom=['red', 'red', 'offwhite'], seed=1)
    h.mat(.85, -.3, 'coral')
    if b:
        x0, x1, z, y = b
        washing(g, (x0 + .62, y - .07, z + .99), (x1 - .02, y - .07, z + .99), [('trousers', 0x5F87C4), ('cloth', 0xE07A9A), ('shorts', 0x86A9D6), ('cloth', 'yellow'), ('socks', 0xA77CC4)], .02, rope=False, wind=.03, seed=2)
        bush(g, x0 + .36, y + .32, z, .17, 'tall', 'mid', seed=3, big=1.35)
        bush(g, x0 + .8, y + .24, z, .13, 'fern', seed=4)
        h.dish(x1 - .08, z + 2.02, -.6)


def L3(h):
    g = h.g
    h.sign(3.5, 2.13, 12, 1.2, swing=.05)
    h.sign(7.84, 2.35, 7, .98, scroll=False)
    awning(g, 5.02, 7.62, 2.42, 1.25, .46, 'stripe1', sides=True)
    teatable(g, 1.27, -.82, h.gz(1.27, -.82), .15, cloth=None)
    stool(g, 1.86, -.66, h.gz(1.86, -.66), .3)
    stool(g, 2.45, -.36, h.gz(2.45, -.36), -.2, seat=0xB5533E)
    h.pot(3.12, -.24, .15, 'snake', seed=1, potcol='teal')
    h.pot(5.35, -.24, .17, 'gera', seed=2, bloom=0xC85AA0)
    h.line(5.0, 7.7, 5.02, [('baby', 'pink'), ('socks', 'offwhite'), ('tee', 'cream'), ('dress', 'coral', 'mustard'), ('baby', 'sky')], .1, seed=3)
    h.windowbox(3.95, 4.1, 'gera', bloom=['yellow', 'orange'], seed=5)
    b = h.pick('balconies', 4.0)
    if b:   # roof terrace
        z, y = b[2], b[3]
        for i, (x, r, kind, o) in enumerate(((.55, .2, 'tall', {}), (1.0, .15, 'gera', dict(bloom='red')), (3.3, .17, 'fern', dict(tincol='mustard')), (7.35, .2, 'swords', {}))):
            bush(g, x, y + .34, z + .02, r, kind, seed=i + 20, big=1.25, **o)
        dish(g, 5.0, y + .75, z + .02, -.55, mount='roof')
        kilim(g, 1.75, 2.75, z + .97, .78, ['red', 'mustard', 'red', 'cream', 'teal', 'cream'], y - .045)


def L4(h):
    g = h.g
    h.pot(1.88, -.28, .18, 'fern', seed=1, big=1.15)
    climber(g, [(4.13, h.gz(4.13, -.1)), (4.2, 1.25), (4.1, 2.3), (4.12, 3.2), (4.16, 3.5), (4.22, 4.2), (4.2, 5.2), (4.25, 6.0), (4.6, 6.6), (5.45, 6.8)],
            [0, .07, .22, .3, .3, .3, .32, .46, .52, .3], y=lambda z: h.wall_y(min(z, 6.4)), bloom=0xD2387F, seed=4, s=.56)
    b = h.pick('balconies', 3.0, 3.4)
    if b:
        bush(g, b[0] + .3, b[3] + .26, b[2], .14, 'gera', seed=2, bloom='offwhite')
        washing(g, (.55, h.wall_y(5) - .1, 5.62), (b[0] + .02, b[3] + .06, 5.3), [('tee', 'sky'), ('towel', 'mustard'), ('socks', 'coral')], .1, seed=8)
        bush(g, b[1] - .28, b[3] + .26, b[2], .13, 'broad', 'light', seed=3)
    b = h.pick('balconies', 3.0, 6.45)
    if b:
        washing(g, (1.7, b[3] + .75, b[2] + 1.75), (3.9, b[3] + .75, b[2] + 1.75), [('sheet', 'offwhite'), ('towel', 'turquoise', 'cream')], .1, seed=5)


def L5(h):
    g = h.g   # the delivery address: green and cared for, the door itself free
    tree(g, 1.46, -.87, h.gz(1.46, -.87) - .012, .25, 1.2, 'yellow', seed=1, crown=.42)
    h.pot(.93, -.36, .18, 'swords', seed=2, big=1.15)
    h.pot(2.1, -.56, .17, 'gera', seed=3, big=1.1, bloom='pink')
    h.pot(3.92, -.28, .2, 'broad', seed=4, big=1.15)
    h.pot(4.36, -.26, .14, 'fern', seed=5, tincol='blue')
    h.windowbox(.97, 3.95, 'gera', bloom='red', seed=6)
    h.windowbox(5.03, 3.95, 'gera', bloom='red', seed=7)
    h.grillebox(4.92, 'herb', bloom='yellow', seed=8)
    cage(g, 3.98, 1.66)
    mat(g, 3.0, -.16, .08 - .012 if not h.f['treads'] else h.step(3.0, -.14), .7, .24, 'coral')
    h.dish(.6, 8.7, -.6)
    cat(g, 2.5, -.72, h.step(2.5, -.72), -.5, 'ginger', 'sit', look=.5)


def L6(h):
    g = h.g
    h.pot(4.42, -.52, .18, 'tall', seed=1)
    h.pot(2.24, -.24, .14, 'gera', bloom=0x8C6CC9, z=h.step(2.24, -.24), seed=2)
    h.pot(1.95, -.26, .12, 'snake', z=h.step(1.95, -.26), seed=3)
    q = h.pick('sills', 3.72, 4.25)
    if q and g.detail:
        c = trough(g, 3.72, q[3] + .12, q[2], .6, .19, .18)
        plant(g, c, .115, 'fern', 'light', w=.26, seed=4)
        ivy(g, 3.72, q[3], q[2] + .15, [(-.2, .4), (.2, 1.0)], s=.34, seed=6)
    meter(g, .3, .3, h.wall_y(1))


def L7(h):
    g = h.g
    h.sign(8.45, 2.85, 6, swing=.04)
    awning(g, 3.98, 8.28, 2.72, 1.4, .55, 'plain', 'green', scallop=.15)
    stand(g, 4.86, 1.36, [['tomato', 'lemon', 'apple'], ['aubergine', 'orange', 'tomato']], gz=h.gz, seed=1)
    stand(g, 7.42, 1.3, [['orange', 'apple'], ['peach', 'lemon']], gz=h.gz, seed=2, col=0x4F8F5B)
    crate(g, 7.0, -.95 + .12, h.gz(7.0, -.83), .5, .36, .24, 'sand', None, .2)
    peppers(g, 3.95, 2.3, .8, y=-.05, seed=1)
    peppers(g, 8.3, 2.2, .7, y=-.05, col='orange', seed=2)
    h.pot(2.21, -.38, .16, 'snake', seed=3)
    h.pot(2.94, -.5, .2, 'gera', seed=4, big=1.15, bloom='orange')
    h.windowbox(1.0, 7.0, 'gera', bloom=['pink', 'offwhite'], seed=12)
    h.ac(4.25, 3.87, hose=0, w=.74)
    b = h.pick('balconies', 4.25)
    if b:
        bush(g, b[0] + .3, b[3] + .25, b[2], .14, 'tall', seed=5)
        kilim(g, b[0] + .62, b[1] - .1, b[2] + .97, .72, ['teal', 'cream', 'coral', 'cream', 'teal'], b[3] - .045)
    b = h.pick('balconies', 4.4, 9.65)
    if b:   # roof terrace
        y = b[3] + .7
        washing(g, (1.2, y, b[2] + 1.8), (4.4, y, b[2] + 1.75), [('shirt', 'sky'), ('towel', 'coral'), ('shirt', 'offwhite'), ('trousers', 'teal'), ('tee', 'mustard')], .1, seed=11)
        bush(g, 5.4, b[3] + .32, b[2], .19, 'tall', 'light', seed=13, big=1.2)
        bush(g, 7.9, b[3] + .3, b[2], .16, 'gera', bloom='pink', seed=14, big=1.2)
    solar(g, 5.8, 2.2, h.roof(), .25)


def L8(h):
    h.pot(1.21, -.5, .19, 'gera', seed=1, big=1.15, bloom=0xC85AA0)
    h.pot(3.2, -.76, .16, 'snake', seed=3, big=1.1, potcol=0x5A8C8A)
    h.sillpot(.85, 4.05, 'swords', .11, .6, seed=2)


def L9(h):
    g = h.g
    h.sign(3.5, 2.2, 9, 1.12, swing=-.04)
    h.sign(7.76, 2.7, 10, 1.15, swing=.05)
    awning(g, 4.7, 7.55, 2.55, 1.2, .48, 'plain', 'mustard', scallop=.16)
    teatable(g, 2.4, -1.33, h.gz(2.4, -1.33), .1, cloth='teal')
    stool(g, 2.06, -.78, h.gz(2.06, -.78), .4)
    stool(g, 2.86, -.84, h.gz(2.86, -.84), -.3, seat=0xB5533E)
    z = h.gz(5.62, -1.33)
    crate(g, 5.42, -1.33, z, .5, .42, .27, 'wood_warm', 'orange', .08, seed=1)
    crate(g, 5.95, -1.33, h.gz(5.95, -1.33), .46, .42, .27, 'sand', 'melon', -.1, seed=2)
    stand(g, 6.72, 1.4, [['lemon', 'tomato', 'apple']], gz=h.gz, seed=3, col=0x4E6FA8, legs=.5)
    h.windowbox(1.05, 4.15, 'gera', bloom=['red', 'orange'], seed=7)
    h.under(5.4, 7.6, 7.34, [('sheet', 'offwhite'), ('tee', 'mustard'), ('trousers', 0x5F87C4)], seed=12)
    b = h.pick('balconies', 4.0)
    if b:
        x0, x1, z, y = b
        washing(g, (x0 + .15, y - .07, z + .99), (x0 + 2.5, y - .07, z + .99), [('sheet', 'cream'), ('towel', 'turquoise'), ('tee', 'red')], .02, rope=False, wind=.03, seed=4)
        bush(g, x1 - .32, y + .28, z, .17, 'tall', seed=5, big=1.2)
        bush(g, x1 - .75, y + .24, z, .12, 'gera', seed=6, bloom='pink')


def L10(h):
    h.windowbox(4.4, 4.1, 'gera', bloom='offwhite', seed=1)
    bicycle(h.g, 3.6, -.3, (h.gz(3.1, -.3) + h.gz(4.1, -.3)) / 2, 'turquoise', slope=h.gz(4.1, -.3) - h.gz(3.1, -.3))
    h.sillpot(6.15, 1.0, 'broad', .13, .4, tone='light', seed=2)
    h.sign(5.38, 2.2, 11, 1.1)


def L11(h):   # somebody's little garden on the pavement
    h.pot(.16, -.72, .19, 'swords', seed=1, big=1.15)
    h.pot(.4, -.35, .17, 'tall', seed=2, big=1.2)
    h.pot(.69, -1.22, .2, 'gera', seed=3, big=1.1, bloom='red', potcol=0xB9785A)
    h.pot(.8, -.55, .17, 'fern', seed=4, big=1.15)
    h.pot(1.3, -.4, .14, 'broad', seed=5, tone='light', tincol='mustard')
    h.sillpot(1.2, .95, 'gera', .12, .3, seed=6, bloom='yellow')


def L12(h):
    g = h.g
    tree(g, 1.83, -.87, h.gz(1.83, -.87) - .012, .24, 1.15, None, 'mid', 3, crown=.44)
    h.pot(1.33, -.6, .17, 'broad', seed=1, tone='light')
    h.grillebox(1.05, 'gera', bloom='pink', seed=2)
    b = h.pick('balconies', 2.9)
    if b:
        washing(g, (b[0] + .2, b[3] - .07, b[2] + .99), (b[1] - .5, b[3] - .07, b[2] + .99), [('tee', 'mustard'), ('towel', 'coral'), ('trousers', 'teal')], .02, rope=False, wind=.03, seed=6)


def R0(h):
    g = h.g
    h.ac(1.02, 1.66, hose=1)
    h.ac(1.1, 2.72, hose=1)
    h.ac(1.22, 4.22, hose=0, w=.74)
    h.grillebox(2.72, 'broad', tone='light', seed=1)
    for i, (x, y, r, kind, o) in enumerate(((3.68, -.3, .2, 'swords', dict(big=1.25)), (3.1, -.27, .17, 'broad', dict(tone='light', big=1.15)), (2.52, -.3, .14, 'gera', dict(bloom='pink')))):
        h.pot(x, y, r, kind, z=h.step(x, y), seed=i + 2, **o)
    h.pot(2.12, -.3, .17, 'snake', seed=6, big=1.2)
    cat(g, 2.84, -.74, h.step(2.84, -.74), .45, 'calico', 'sit', look=.35)
    mat(g, 4.6, -.28, h.step(4.6, -.28), col='red')
    h.windowbox(2.95, 4.95, 'broad', seed=7, tone='light')
    h.windowbox(4.75, 4.95, 'fern', seed=8)
    h.under(2.45, 5.3, 8, [('towel', 'red'), ('shirt', 'cream'), ('shorts', 'sky'), ('towel', 0x9CC25A), ('tee', 'offwhite')], seed=13)
    h.sillpot(1.2, 8.1, 'swords', .12, .6, seed=9)
    if h.lot.other:
        with side(h):
            for x in (1.35, 3.3):
                if g.detail:
                    c = trough(g, x, .035, 1.74, .72, .15, .17)
                    plant(g, c, .1, 'gera' if x < 2 else 'fern', w=.3, seed=round(x), bloom='red')
            if g.detail:
                c = trough(g, 3.0, -.53, 4.95, .7, .19, .18)
                plant(g, c, .115, 'gera', w=.3, seed=11, bloom=['pink', 'offwhite'])


@contextmanager
def side(h):
    """Draw on the second facade of a corner house."""
    old, h.g.f = h.g.f, h.lot.other[0]
    try:
        yield
    finally:
        h.g.f = old


def R1(h):
    g = h.g
    cart(g, .43, -.83, h.gz(.43, -.83) - .005, .42)
    h.sign(5.2, 3.35, 1, 1.25, swing=.04)
    h.sign(.2, 3.3, 2, 1.25, swing=-.03)
    awning(g, .95, 3.1, 3.0, 1.15, .34, 'plain', 'blue', scallop=.15, tilt=.1)
    stand(g, 1.84, .82, [['bread', 'simit']], gz=h.gz, seed=1, legs=.44)
    h.ac(4.12, 2.74, hose=1, w=.78)
    board(g, 4.62, -.42, h.gz(4.62, -.42), .5)
    teatable(g, 6.62, -.46, h.gz(6.62, -.46), .12, glasses=2)
    stool(g, 6.12, -.42, h.gz(6.12, -.42), .2)
    stool(g, 7.14, -.44, h.gz(7.14, -.44), -.3)
    h.pot(7.62, -.27, .19, 'ball', seed=1, big=1.15)
    h.windowbox(5.7, 4.5, 'gera', bloom=['red', 'pink'], seed=2)
    h.sillpot(2.05, 4.5, 'broad', .12, tone='light', seed=3)
    h.ac(2.82, 4.72, hose=1, w=.62)
    dish(g, 6.6, .42, h.roof(), .55, mount='roof')


def R2(h):
    g = h.g
    b = h.pick('balconies', 2.2, 3.2)
    if b:
        x0, x1, z, y = b
        washing(g, (x0 + .15, y - .07, z + .99), (x0 + 2.3, y - .07, z + .99), [('towel', 'red'), ('towel', 'mustard'), ('towel', 0x6FA85A), ('towel', 0x4E6FC4)], .02, rope=False, wind=.025, seed=1)
        bush(g, x1 - .4, y + .3, z, .18, 'ball', seed=2, big=1.35)
        h.dish(x1 - .22, z + 1.9, .6)
    b = h.pick('balconies', 2.2, 6.2)
    if b:
        bush(g, b[0] + .3, b[3] + .26, b[2], .14, 'gera', seed=3, bloom='red')
    h.sign(.17, 5.1, 3, 1.15, swing=.04)
    h.sign(.15, 2.2, 0, 1.2, out=.2, swing=-.03)
    h.pot(.5, .02, .17, 'tall', tone='light', seed=6, big=1.1)
    h.pot(.42, -.42, .14, 'gera', seed=7, big=1.15, bloom=0xF29BB4)
    stand(g, 1.62, 1.42, [['orange', 'tomato', 'lemon'], ['apple', 'peach', 'aubergine']], gz=h.gz, seed=5, y=.16, col=0xC9713C)
    washing(g, (3.02, -.58, 7.1), (4.2, h.wall_y(7.4) - .12, 7.5), [('tee', 'coral'), ('cloth', 'cream')], .06, seed=15)
    h.pot(2.5, -.1, .15, 'gera', seed=4, bloom='yellow')


def R3(h):
    g = h.g
    h.sign(5.98, 3.55, 4, 1.25, swing=-.04)
    h.sign(4.55, 4.6, 5, 1.2, swing=.04)
    h.sign(3.32, 2.13, 8, 1.05, out=.2, swing=.05)
    gas(g, .75, -.16, h.gz(.75, -.16))
    gas(g, .4, -.1, h.gz(.4, -.1), 0xC9713C)
    chestnuts(g, 2.75, -.9, h.gz(2.75, -.9), .12)
    stand(g, 4.2, 1.36, [['bread', 'orange', 'simit'], ['apple', 'bread', 'lemon']], gz=h.gz, seed=9, y=.2, col='teal')
    crate(g, 5.2, -.62, h.gz(5.2, -.62), .5, .4, .26, 'sand', 'melon', .25, seed=3)
    crate(g, 5.24, -.1, h.gz(5.22, -.1), .48, .36, .24, 'wood_warm', 'tomato', .08, seed=5)
    potsteps(g, 7.27, .22, h.gz(7.27, -.3) - .02)
    h.pot(5.78, -.62, .15, 'broad', tone='light', seed=5, big=1.15)
    cat(g, 6.62, -.72, h.gz(6.62, -.72), .5, 'grey', 'sit', look=.4)
    h.ac(5.3, 3.44, hose=-1, w=.74)
    h.windowbox(6.65, 4.04, 'gera', bloom=['orange', 'yellow'], seed=1)
    h.grillebox(4.2, 'fern', seed=3)
    h.line(4.55, 7.35, 7.02, [('trousers', 'teal'), ('shirt', 'offwhite'), ('tee', 'mustard'), ('towel', 'coral', 'cream')], .1, seed=7)
    antenna(g, 2.0, .8, h.roof(), -.4)
    dish(g, 6.7, .5, h.roof(), .55, mount='roof')


def R4(h):
    g = h.g
    awning(g, .42, 3.45, 2.78, 1.3, .4, 'stripe0', scallop=.16)
    teatable(g, 2.5, -.48, h.gz(2.5, -.48), -.1, cloth='cream')
    stool(g, 1.98, -.42, h.gz(1.98, -.42), .3)
    stool(g, 3.03, -.4, h.gz(3.03, -.4), -.2)
    h.pot(3.68, -.24, .15, 'snake', seed=1)
    h.ac(2.68, 3.75, hose=1, w=.78)
    cat(g, 3.42, -.66, h.gz(3.42, -.66), -.9, 'black', 'sit', look=-.4)
    h.windowbox(3.95, 4.15, 'gera', bloom='red', seed=2)
    h.sillpot(1.4, 4.15, 'fern', .12, seed=3)


def R5(h):
    g = h.g
    h.sign(.17, 1.88, 14, 1.12, swing=.05)
    h.sign(5.17, 2.85, 15, 1.05, swing=-.04)
    h.pot(1.19, -.36, .19, 'swords', seed=1, big=1.1, potcol=0x5A8C8A)
    barrow(g, 6.3, -.62, h.gz(6.3, -.62), 0)
    h.pot(5.5, -.3, .17, 'tall', tone='light', seed=2)
    h.pot(8.42, -.28, .18, 'gera', seed=3, big=1.2, bloom=0xF29BB4)
    h.pot(8.12, -.62, .13, 'gera', seed=8, big=1.1, bloom='yellow')
    bucket(g, 7.08, -.3, h.gz(7.08, -.3), .13, .27, 'pipe')
    if g.detail:
        z = h.gz(7.08, -.3)
        tuft(g, (7.08, -.3, z + .36), (.14, .13, .13), 6, 'leaf0', 'light', .27, 5)
        flowers(g, (7.08, -.3, z + .38), (.15, .14, .15), 9, 'orange', .055, 6)
    awning(g, 5.42, 8.3, 2.96, 1.2, .4, 'stripe3', scallop=.16, sides=True)
    h.windowbox(2.75, 4.15, 'broad', tone='light', seed=4)
    h.windowbox(7.7, 4.15, 'gera', bloom=['pink', 'red', 'offwhite'], seed=5)
    h.under(.7, 3.15, 7.6, [('towel', 'turquoise'), ('sheet', 'cream'), ('tee', 'red')], seed=16)
    b = h.pick('balconies', 4.4)
    if b:
        kilim(g, b[0] + .15, b[0] + .95, b[2] + .97, .75, ['coral', 'cream', 'mustard', 'cream'], b[3] - .045)
        bush(g, b[1] - .3, b[3] + .28, b[2], .17, 'tall', seed=6, big=1.3)
        bush(g, b[1] - .72, b[3] + .25, b[2], .12, 'gera', bloom='red', seed=7)
    solar(g, 6.2, 2.0, h.roof(), -.2)


def R6(h):
    g = h.g
    planter(g, 1.5, -1.68, h.gz(1.5, -1.68) - .02, bloom='offwhite')
    h.pot(4.3, -.26, .15, 'herb', z=h.step(4.3, -.26), seed=1, tone='light', bloom='pink')
    h.windowbox(2.1, 4.22, 'gera', bloom='offwhite', seed=2)
    q = h.pick('sills', 4.0, 4.35)
    if q:
        cat(g, (q[0] + q[1]) / 2, q[3] + .12, q[2], .9, 'grey', 'loaf', .95, look=.3)


def R7(h):
    b = h.pick('balconies', 2.3)
    if b:
        bush(h.g, b[1] - .4, b[3] + .3, b[2], .18, 'tall', seed=1, big=1.2)
        h.dish(b[0] + .3, b[2] + 1.7, .6)


def R8(h):
    g = h.g
    z = h.gz(1.59, -.45)
    if g.detail:
        c = trough(g, 1.62, -.45, z - .01, .8, .26, .26, 'teal')
        plant(g, c, .15, 'gera', w=.34, seed=1, bloom=['red', 'yellow', 'pink'])
    h.pot(.6, -.47, .18, 'swords', seed=2, big=1.15)
    h.pot(3.62, -.28, .16, 'broad', seed=3, tone='light', tincol='blue')
    h.under(1.7, 4.05, 4.24, [('trousers', 0x5F87C4), ('tee', 'red'), ('towel', 'offwhite', 'turquoise')], seed=17)
    h.grillebox(2.8, 'fern', seed=4)
    h.grillebox(6.3, 'gera', bloom='orange', seed=5)
    mat(g, 4.65, -.15, h.step(4.65, -.15), .7, .24, 'teal')


def R9(h):
    g = h.g
    b = h.pick('balconies', 3.0)
    if b:
        washing(g, (b[0] + .3, b[3] - .07, b[2] + .99), (b[1] - .3, b[3] - .07, b[2] + .99), [('sheet', 'offwhite'), ('towel', 'sky', 'offwhite')], .02, rope=False, wind=.03, seed=8)
    h.under(1.9, 4.15, 7, [('tee', 'mustard'), ('towel', 'coral'), ('trousers', 'teal')], seed=19)
    dish(g, 1.6, .5, h.roof(), .55, mount='roof')


def S0(h):
    h.windowbox(2.8, 4.14, 'gera', bloom='red', seed=1)


def S1(h):
    g = h.g
    if g.detail:
        x, y = 2.12, -.76
        c = trough(g, x, y, h.gz(x, y) - .02, .72, .28, .3, 0xB9785A)
        plant(g, c, .15, 'gera', w=.3, seed=1, bloom=['yellow', 'orange'])
    h.pot(.66, -.48, .18, 'swords', seed=2)
    h.sign(6.2, 2.54, 13, 1.1, swing=.04)
    climber(g, [(4.72, h.gz(4.72, -.1)), (4.68, 1.4), (4.74, 2.8), (4.7, 4.4), (4.76, 5.9), (4.4, 6.5), (3.2, 6.62)], [0, .07, .2, .28, .36, .46, .22], seed=6, s=.58)


def S2(h):
    h.pot(1.77, -.87, .19, 'gera', seed=1, bloom='red')
    h.pot(2.14, -.38, .15, 'snake', seed=2)
    h.pot(.4, -1.22, .2, 'broad', seed=3, tone='light', big=1.1)
    h.under(.75, 3.2, 4.05, [('tee', 'offwhite'), ('trousers', 'mustard'), ('towel', 'teal')], seed=18)
    h.grillebox(1.15, 'herb', seed=4, bloom='pink')


PLACE = dict(L0=L0, L1=L1, L2=L2, L3=L3, L4=L4, L5=L5, L6=L6, L7=L7, L8=L8, L9=L9, L10=L10, L11=L11, L12=L12, R0=R0, R1=R1, R2=R2, R3=R3, R4=R4,
             R5=R5, R6=R6, R7=R7, R8=R8, R9=R9, S0=S0, S1=S1, S2=S2)

# Cables across the street: (house, x, highest anchor) twice, then the sag. An anchor sits on the wall just under the eaves
# or at the given height, whichever is lower.
CROSS = [('L1', .22, 8.75, 'R0', .3, 9.3, .75), ('L0', 5.72, 8.95, 'R2', 4.12, 8.75, .6), ('L1', 3.72, 8.7, 'R1', 7.72, 9, .4),
         ('L3', 7.72, 8.6, 'R4', .22, 9, .4), ('L2', 3.86, 9, 'R5', 8.52, 8.75, .55), ('L7', 8.52, 8.7, 'R9', 5.8, 8.7, .6)]
# Loose loops along the fronts at the top of the street, as beside the AC units in the picture: (house, x, height), (house, x, height), sag.
ALONG = [('R0', .25, 3.82, 'R0', 6.0, 3.72, .24), ('R0', .25, 3.7, 'R1', 7.86, 3.44, .05), ('R1', 7.86, 3.44, 'R1', 4.4, 3.42, .16), ('R1', 7.86, 3.38, 'R1', 3.2, 3.44, .26)]


def anchor(by, a, x, z):
    f = houses.front_items(by[a])
    z = min(z, f['top'] - .4)
    return x, wall_plane(by[a], z), z


def span(by, c):
    a, xa, za, b, xb, zb, sag = c
    (x, y, z), (u, v, w) = anchor(by, a, xa, za), anchor(by, b, xb, zb)
    return by[a].frame((x, y - .24, z + .05)), by[b].frame((u, v - .24, w + .05)), sag


def hook(g, x, y, z):
    """Iron bracket with a porcelain insulator; the cable ends at (x, y - .24, z + .05)."""
    g.box(x - .05, x + .05, y - .02, y, z - .14, z + .1, 'plain', 'iron', ch=.006, skip='b', k=1.3)
    g.tube([(x, y - .01, z - .05), (x, y - .15, z - .05), (x, y - .24, z - .03)], .017, 4, 'plain', 'iron', k=1.3)
    g.lathe(x, y - .24, z - .04, [(.02, 0), (.045, .012), (.045, .035), (.026, .045), (.026, .06), (.04, .07), (.036, .095), (.012, .115)], 7, 'plain', 'offwhite')


def cables(site, by, detail):
    g = G('P_cables' + ('' if detail else '_far'), None, detail)
    for i, c in enumerate(CROSS):
        a, b, sag = span(by, c)
        cable(g, a, b, sag, (.034, .028, .031)[i % 3] if detail else .04)
        for lot, x, z in (c[:3], c[3:6]) if detail else ():
            g.f = by[lot].frame
            hook(g, *anchor(by, lot, x, z))
        g.f = Frame()
    if detail:
        for a, xa, za, b, xb, zb, sag in ALONG:
            ends = []
            for lot, x, z in ((a, xa, za), (b, xb, zb)):
                y = wall_plane(by[lot], z)
                g.f = by[lot].frame
                g.box(x - .035, x + .035, y - .09, y, z - .035, z + .035, 'plain', 'iron', ch=.008, skip='b', k=1.4)
                ends.append(g.f((x, y - .08, z)))
            g.f = Frame()
            cable(g, *ends, sag, .02, sides=3)
        for a, x, z in (('R0', .25, 3.55), ('R1', 7.86, 3.16)):
            g.f = by[a].frame
            junction(g, x, z, wall_plane(by[a], z), 'pipe', .19)
        g.f = Frame()
    return g


def wall_plane(lot, z):
    return next((y for a, b, y in houses.front_items(lot)['planes'] if a <= z < b), 0)


def bird(g, p, yaw, kind='pigeon', peck=0.0):
    """Pigeon or herring gull standing at world point p, looking along yaw. peck: 1 = head down at the crumbs."""
    s, body, wing, head, beak, leg = dict(pigeon=(.88, 0xA6A9B8, 0x7F869C, 0x6D7F93, 'iron', 'coral'),
                                          gull=(1.75, 0xF4F1EA, 0x9AA4B4, 0xFAF8F2, 0xE8A02E, 0xE0907A))[kind]
    with at(g, *p, yaw):
        q = lambda x, z, y=0.0: (x * s, y * s, z * s)
        tilt = -.25 if kind == 'pigeon' else -.1
        with at(g, *q(0, .13), ex=(math.cos(tilt), 0, -math.sin(tilt) * (1 - 2 * peck)), ey=(0, 1, 0)):
            blob(g, (0, 0, 0), (.13 * s, .068 * s, .07 * s), body, 8, 5, k=lambda h: .82 + .25 * h)
            for t in (-1, 1):
                blob(g, (-.05 * s, t * .042 * s, .018 * s), (.13 * s, .036 * s, .052 * s), wing, 7, 4, k=lambda h: .9 + .15 * h)
            g.box(-.24 * s, -.08 * s, -.03 * s, .03 * s, -.012 * s, .012 * s, 'plain', wing if kind == 'pigeon' else body, k=.85, skip='r')
        n = q(.1 + .06 * peck, .235 - .16 * peck)
        g.tube([q(.075, .16), n], [.044 * s, .034 * s], 6, 'plain', head, k=.95)
        blob(g, n, (.044 * s, .036 * s, .038 * s), head, 7, 4, k=lambda h: .95 + .1 * h)
        g.tube([add(n, q(.035, -.004)), add(n, q(.1, -.022 - .03 * peck))], [.013 * s, .004 * s], 4, 'plain', beak)
        for t in (-1, 1):
            blob(g, add(n, q(.02, .008, t * .032)), (.008 * s,) * 3, 'iron', 4, 3)
            g.tube([q(.0, .08, t * .025), q(.005, 0, t * .028)], .006 * s, 3, 'plain', leg)


def street(site, by, detail):
    """What belongs to no house: lamps, parked scooters, bins, birds."""
    g = G('P_street' + ('' if detail else '_far'), None, detail)
    furniture(g, site)
    if not detail:
        return g
    for lot, x, y, yaw, peck in (('R1', 1.45, -1.5, .5, 1), ('R1', 2.25, -1.2, 2.7, 0), ('R1', 2.8, -1.75, -.6, .9), ('L3', .45, -1.3, 1.2, 1)):
        l = by[lot]
        bird(g, l.frame((x, y, l.gz(x, y))), yaw, 'pigeon', peck)
    for lot, x, dz, yaw in (('L0', 5.3, .55, -1.9), ('R5', 1.0, .55, 2.4)):
        l = by[lot]
        bird(g, l.frame((x, wall_plane(l, 8) - .02, houses.front_items(l)['top'] + dz)), yaw, 'gull')
    a, b, sag = span(by, CROSS[1])
    yaw = math.atan2(b[1] - a[1], b[0] - a[0]) + math.pi / 2
    for i, t in enumerate((.3, .327, .372)):
        q = lerp(a, b, t)
        bird(g, (q[0], q[1], q[2] - sag * 4 * t * (1 - t) + .015), yaw + (0, .3, math.pi, .1)[i], 'pigeon')
    return g


def build(site, lots, detail):
    out = []
    by = {l.id: l for l in lots}
    for l in lots:
        h = House(l, detail)
        PLACE.get(l.id, lambda h: None)(h)
        out.append(h.g)
    return [g for g in out + [cables(site, by, detail), street(site, by, detail)] if g.t]
