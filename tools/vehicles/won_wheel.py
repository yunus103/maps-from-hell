"""New wheels, brakes and arch liners for a won car (build_won_car.py): plain geometry with the light painted into the
vertex colours, because the game's `wheel` material has no metalness and nothing to reflect.

Everything is built for the left side with x pointing out of the car and mirrored for the right one. Radii in the
profiles are fractions of the tyre's radius, x is in metres from the tyre's outer face."""
import math

import numpy as np

BLOCKS = 28  # tread blocks round the tyre, two steps each and one for the cut: 84 corners on the tyre's edge
STATIONS = 5  # along a spoke


class Parts:
    """Triangles with their own corners per colour and crease."""

    def __init__(s):
        s.P, s.N, s.C, s.I, s.n = [], [], [], [], 0

    def add(s, P, N, tone, I):
        P, N = np.asarray(P, float).reshape(-1, 3), np.asarray(N, float).reshape(-1, 3)
        s.P.append(P)
        s.N.append(N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9))
        s.C.append(np.broadcast_to(np.asarray(tone, float), (len(P), 3)))
        s.I.append(np.asarray(I).reshape(-1, 3) + s.n)
        s.n += len(P)

    def grid(s, P, N, tone, closed=False):
        """A sheet (rows, columns, 3); `closed`: the last column joins the first."""
        P = np.asarray(P, float)
        r, c = P.shape[:2]
        i, j = np.meshgrid(np.arange(r - 1), np.arange(c if closed else c - 1), indexing='ij')
        a, b = i * c + j, i * c + (j + 1) % c
        tone = np.broadcast_to(np.asarray(tone, float), (r, c, 3)).reshape(-1, 3)
        s.add(P, N, tone, np.concatenate([np.stack([a, b, a + c], -1).reshape(-1, 3), np.stack([b, b + c, a + c], -1).reshape(-1, 3)]))

    def arrays(s, side=1):
        """Turns every triangle to its normals and mirrors for the right side."""
        P, N, C, I = np.concatenate(s.P), np.concatenate(s.N), np.concatenate(s.C), np.concatenate(s.I)
        if side < 0:
            P, N = P * [-1, 1, 1], N * [-1, 1, 1]
        a, b, c = (P[I[:, k]] for k in range(3))
        area = np.cross(b - a, c - a)
        flip = np.einsum('ij,ij->i', area, N[I].sum(1)) < 0
        I[flip] = I[flip][:, ::-1]
        return P.astype(np.float32), N.astype(np.float32), C.astype(np.float32), I[np.linalg.norm(area, axis=1) > 1e-10]


def rgb(t):
    """A tone as slightly cool grey."""
    t = np.asarray(t, float)
    return np.stack([t * .985, t, t * 1.025], -1)


def around(x, r, angles):
    """Points on a circle round the axle."""
    return np.stack([np.broadcast_to(x, np.shape(angles)), r * np.sin(angles), r * np.cos(angles)], -1)


def lathe(out, prof, R, corners, sharp=()):
    """Revolves (x, r, tone) points, the surface to the left of the way they run; `sharp`: strips (by their first point)
    that share no normal with their neighbours."""
    prof, angles = np.array(prof, float), np.arange(corners) * math.tau / corners
    prof[:, 1] *= R
    d = np.diff(prof[:, :2], axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    for k in range(len(d)):
        ends = []
        for p, q in ((k, k - 1), (k + 1, k + 1)):
            soft = 0 <= q < len(d) and k not in sharp and q not in sharp
            ends.append(n[k] + n[q] if soft else n[k])
        P = np.stack([around(prof[p, 0], prof[p, 1], angles) for p in (k, k + 1)])
        N = np.stack([around(e[0], e[1], angles) for e in ends])
        out.grid(P, N, rgb(prof[[k, k + 1], 2])[:, None], closed=True)


def tyre(out, R, width):
    """Round shoulder, three ribs and two grooves; the outer ribs are cut into blocks, which also shows the spin."""
    step, B = math.tau / BLOCKS, np.arange(BLOCKS)
    fine = (B[:, None] * step + [0, .4 * step, .8 * step]).ravel()
    coarse = (B[:, None] * step + [.2 * step, .6 * step]).ravel()
    # the wall from the rim to the shoulder, the last four points round the shoulder: x, radius, tone
    wall = [(-.011, .784, .010), (0, .848, .023), (-.0025, .900, .019), (-.0095, .948, .017),
            (-.0205, .980, .020), (-.034, .9955, .024), (-.047, 1, .027)]
    top = len(wall) - 4  # the first of them
    d = np.gradient(np.array([(x, r * R) for x, r, _ in wall]), axis=0)
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    n[-1] = (0, 1)
    rib = wall[-1][0] - .235 * (width - .094)
    groove = rib - .012
    lean = .55 * step  # of the cuts, across the rib
    for sx in (1, -1):
        mx = (lambda x: x) if sx > 0 else (lambda x: -width - x)

        def row(k, angles):
            return around(mx(wall[k][0]), wall[k][1] * R, angles), around(sx * n[k][0], n[k][1], angles)

        low = range(top) if sx > 0 else [1]  # nobody sees the inner wall
        rows = [row(k, coarse) for k in low]
        out.grid([p for p, _ in rows], [q for _, q in rows], rgb([wall[k][2] for k in low])[:, None], closed=True)
        # fewer corners on the wall than on the shoulder
        (pa, na), (pb, nb) = rows[-1], row(top, fine)
        c0, c1, c2 = 2 * B, 2 * B + 1, (2 * B + 2) % (2 * BLOCKS)
        f0, f1, f2, f3 = (2 * BLOCKS + i for i in (3 * B, 3 * B + 1, 3 * B + 2, (3 * B + 3) % (3 * BLOCKS)))
        out.add(np.concatenate([pa, pb]), np.concatenate([na, nb]), rgb(np.repeat([wall[low[-1]][2], wall[top][2]], [2 * BLOCKS, 3 * BLOCKS])),
                np.concatenate([np.stack(t, 1) for t in ((c0, f0, f1), (c0, f1, c1), (c1, f1, f2), (c1, f2, c2), (c2, f2, f3))]))
        ends = [(*wall[k], *n[k], 0) for k in (range(top, top + 4) if sx > 0 else (top, top + 3))] + [(rib, 1, wall[-1][2], 0, 1, lean)]
        for (x0, r0, t0, u0, v0, s0), (x1, r1, t1, u1, v1, s1) in zip(ends, ends[1:]):
            for k in range(3):
                e = np.stack([fine[k::3], fine[k::3] + (.4 if k < 2 else .2) * step], 1)
                P = np.stack([around(mx(x0), r0 * R, e + s0), around(mx(x1), r1 * R, e + s1)], 1)
                N = np.stack([around(sx * u0, v0, e + s0), around(sx * u1, v1, e + s1)], 1)
                t = np.array([t0, t1]) * (.16 if k == 2 and r1 == 1 else 1)
                b = B[:, None] * 4
                out.add(P, N, np.tile(np.repeat(rgb(t), 2, 0), (BLOCKS, 1)), np.concatenate([b + [0, 1, 2], b + [1, 3, 2]]))
        for x0, x1, t in ((rib, groove, .004), *(((groove, -width - groove, .030),) if sx > 0 else ())):
            out.grid([around(mx(x), R, fine + lean) for x in (x0, x1)], [around(0, 1, fine + lean)] * 2, rgb(t), closed=True)


def spoke(out, R, angle, sign, face, depth):
    """One half of a twin spoke: a ridged, bevelled bar that leaves the hub beside its twin and leans away from it."""
    f = np.linspace(0, 1, STATIONS)
    r = (.165 + (.752 - .165) * f) * R
    off = sign * (.060 + .062 * f) * R
    half = (.045 - .034 * f + .038 * f * f) * R
    x = face[1] + (face[0] - face[1]) * (1 - f) ** 1.9  # dished: it dives towards the hub
    edge, crest, wall = .24 * half, np.interp(f, [0, .2, 1], [.001, .0065, .004]), np.interp(f, [0, 1], depth)
    ur, ut = np.array([0, math.sin(angle), math.cos(angle)]), np.array([0, math.cos(angle), -math.sin(angle)])

    def at(s, dx):
        return r[:, None] * ur + (off + s)[:, None] * ut + np.stack([x + dx, 0 * x, 0 * x], 1)

    up = np.array([1., 0, 0]) - np.gradient(x, r)[:, None] * ur
    glow = np.interp(f, [0, .25, .7, 1], [.45, .75, 1, 1.12])
    ridge = at(0 * half, crest)
    for s in (-1, 1):
        # the half towards the twin lies in its shade: that is what makes the bar read as metal
        lit = s != sign
        a, b, c = at(s * (half - edge), 0 * x), at(s * half, -.005 + 0 * x), at(s * half * .80, -wall)
        n = up + s * (.34 if lit else .5) * ut
        out.grid(np.stack([ridge, a]), np.stack([n, n]), rgb(np.stack([glow * (.46 if lit else .20), glow * (.34 if lit else .10)])))
        out.grid(np.stack([a, b]), np.stack([up + .5 * s * ut, up * .3 + s * ut]), rgb(np.stack([glow * (.78 if lit else .42), glow * (.5 if lit else .2)])))
        out.grid(np.stack([b, c]), np.stack([up * .1 + s * ut] * 2), rgb(np.stack([.060 * glow, .010 * glow])))


def rim(out, R, width):
    """Polished lip, deep barrel, five twin spokes, plain cap and lug nuts."""
    lathe(out, [(-.008, .792, .06), (.0005, .789, .30), (.0025, .778, .74), (0, .760, .40), (-.012, .749, .07),
                (-.062, .728, .016), (-width + .02, .700, .004)], R, 56)
    lathe(out, [(-width + .02, .710, .004), (-width + .02, .0005, .002)], R, 28)  # dark behind the spokes, not the road
    for k in range(5):
        for sign in (-1, 1):
            spoke(out, R, math.pi / 2 + k * math.tau / 5, sign, (-.044, -.008), (.040, .024))
    lathe(out, [(-.075, .232, .01), (-.0465, .222, .10), (-.0440, .210, .20), (-.0430, .114, .06),
                (-.034, .108, .22), (-.0295, .095, .56), (-.0285, .082, .30), (-.0285, .0005, .25)], R, 20, sharp=(6,))
    h = np.arange(6) * math.tau / 6
    ring = np.stack([0 * h, np.sin(h), np.cos(h)], 1)
    for k in range(5):
        c = math.pi / 2 + (k + .5) * math.tau / 5
        centre = np.array([0, .166 * R * math.sin(c), .166 * R * math.cos(c)])
        lo, hi = centre + ring * .0125 + [-.046, 0, 0], centre + ring * .0105 + [-.031, 0, 0]
        out.grid(np.stack([lo, hi]), np.stack([ring, ring + [.5, 0, 0]]), rgb(np.array([.03, .22]))[:, None], closed=True)
        out.add(hi, np.tile([1., 0, 0], (6, 1)), rgb(.42), [(0, i, i + 1) for i in range(1, 5)])


def wheel(R, width):
    """The whole wheel, its outer face at x = 0."""
    out = Parts()
    tyre(out, R, width)
    rim(out, R, width)
    return out


def brake(out, at, R, disc, caliper, colour):
    """Drilled disc, hat and caliper round `at` (the hub, left side). They hang on the body: a caliper must not spin.
    `disc`: radius; `caliper`: its middle in degrees above the way to the nose."""
    here = Parts()
    k = disc / R
    lathe(here, [(-.012, k, .03), (.011, k, .09), (.011, k * .985, .16), (.011, k * .54, .11), (.030, k * .51, .03), (.034, k * .46, .06),
                 (.034, .0005, .035)], R, 32, sharp=(0, 1, 2, 5))
    h = np.arange(6) * math.tau / 6
    ring = np.stack([0 * h, np.sin(h), np.cos(h)], 1)
    fan = [(0, i, i + 1) for i in range(1, 5)]
    for i in range(10):
        for r, turn in ((.68, 0), (.87, .5)):
            a = (i + turn) * math.tau / 10
            here.add(ring * .0055 + [.0118, disc * r * math.sin(a), disc * r * math.cos(a)], np.tile([1., 0, 0], (6, 1)), rgb(.012), fan)
    for i in range(5):  # studs, seen on the shell that has no wheels yet
        a = i * math.tau / 5
        here.add(ring * .009 + [.0375, .30 * disc * math.sin(a), .30 * disc * math.cos(a)], np.tile([1., 0, 0], (6, 1)), rgb(.30), fan)
    a = math.radians(caliper) + np.linspace(-1, 1, 7) * .46
    lo, hi, c = disc * .66, disc * 1.13, np.asarray(colour, float)
    section = [(.006, lo, .35), (.040, lo * 1.02, .8), (.047, lo * 1.09, 1.25), (.047, hi * .93, 1.1), (.040, hi * .985, 1.5), (.004, hi, .6), (-.03, hi, .3)]
    for (x0, r0, t0), (x1, r1, t1) in zip(section, section[1:]):
        n = np.array([-(r1 - r0), x1 - x0])
        n = -n if n[0] < 0 and r1 < hi * .9 else n
        n = np.abs(n) if r0 > lo * 1.05 else n * [1, -1] if n[1] > 0 else n
        here.grid(np.stack([around(x0, r0, a), around(x1, r1, a)]), np.stack([around(n[0], n[1], a)] * 2),
                  np.stack([c * t0, c * t1])[:, None])
    for e, s in ((0, -1), (-1, 1)):
        P = np.stack([around(x, r, a[e]) for x, r, _ in section])
        here.add(P, np.tile(s * around(0, 1, a[e] + math.pi / 2), (len(P), 1)), c * .55, [(0, i, i + 1) for i in range(1, len(P) - 1)])
    for P, N, C, I, n in zip(here.P, here.N, here.C, here.I, np.cumsum([0] + [len(p) for p in here.P])):
        out.add(P + at, N, C, I - n)


def arch(out, edge, lip, back, hub):
    """The well behind a wheel: `edge` is the body's own arch line as (z, y) seen from the side, `lip` the x where the
    body's strip of it ends, `back` the x of the wall behind the wheel, `hub` its (z, y)."""
    edge = np.asarray(edge, float)
    inward = np.asarray(hub) - edge
    inward /= np.linalg.norm(inward, axis=1, keepdims=True)
    rows = [np.stack([x * np.ones(len(edge)), *(edge - inward * .002).T[::-1]], 1) for x in (lip, back)]
    n = np.stack([0 * lip, inward[:, 1], inward[:, 0]], 1)
    tone = rgb([.012, .006])[:, None]
    out.grid(np.stack(rows), np.stack([n] * 2), tone)
    wall = np.vstack([[back, hub[1], hub[0]], rows[1]])
    out.add(wall, np.tile([1., 0, 0], (len(wall), 1)), rgb(np.r_[.012, np.full(len(edge), .007)]),
            [(0, i, i + 1) for i in range(1, len(edge))] + [(0, len(edge), 1)])
