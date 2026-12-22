"""Shared core of the ?pilot street (Yanıkkapı Sokağı): mesh builder, atlas cells, palette, site frame.

Units are metres. World space here is Blender's: X = game x, Y = -game z, Z = game y.
Local (facade) frame: x runs left to right for a viewer standing in the street looking at the facade, y goes INTO the
building (so anything projecting over the pavement has negative y), z is up. Right-handed.

Every surface = painted atlas cell (near-neutral, light) x vertex colour (the hue, given in sRGB hex) x the light
bake that build.py multiplies into the vertex colours afterwards. So any hue costs no texture space.
"""
import math
import random

ATLAS = 2048
U = ATLAS / 16
# name: (x, y, w, h) in 128 px units from the TOP-left, metres the cell's width covers
CELLS = {
    'plaster': (0, 0, 4, 4, 4.0), 'wood': (4, 0, 4, 4, 2.0), 'roof': (8, 0, 4, 4, 2.4),
    'stone': (12, 0, 2, 2, 2.0), 'plain': (14, 0, 2, 2, 2.0), 'shutter': (12, 2, 2, 2, 2.0), 'metal': (14, 2, 2, 2, 2.0),
    **{f'glass{i}': (i * 2, 4, 2, 2, 1.0) for i in range(8)},   # one window pane light / shop window each
    **{f'door{i}': (i * 2, 6, 2, 4, 1.0) for i in range(4)},    # one whole door leaf each, 1:2
    'ac': (8, 6, 2, 2, .8), 'leaf0': (10, 6, 2, 2, .5), 'leaf1': (12, 6, 2, 2, .5), 'leaf2': (14, 6, 2, 2, .5),
    'leaf3': (8, 8, 2, 2, .5),                                   # leaf cells: alpha cut-out cards
    **{f'stripe{i}': (10 + i, 8, 1, 2, 1.0) for i in range(4)},  # awning cloth, stripes run along v
    'produce0': (14, 8, 2, 1, .8), 'produce1': (14, 9, 2, 1, .8),
    **{f'blade{i}': (i % 8 * 2, 10 + i // 8 * 1.5, 2, 1.5, .9) for i in range(16)},      # hanging signs, 4:3
    **{f'fascia{i}': (i % 4 * 4, 13 + i // 4 * .75, 4, .75, 3.0) for i in range(16)},    # shop name boards, 16:3
}
# The reference image's palette (assets/raw/lookdev/style_bible.webp), sRGB
COL = dict(
    coral=0xE8745C, mustard=0xE9B949, turquoise=0x55B5A6, cream=0xF1DDB2, peach=0xF0A77F, olive=0xA9B45C,
    sand=0xE6C48D, rose=0xD98A86, sky=0x86B9CC, ochre=0xD99A3E,
    trim=0xF3E2C0, trim_shade=0xD9BF98, wood=0x74503C, wood_mid=0x8C6042, wood_warm=0xA8744A, iron=0x2E2A33,
    stone=0xB9AFA8, step=0xA9A3A6, roof=0xD9764A, terracotta=0xC8653F, white=0xFFFFFF, offwhite=0xF2EFE8,
    pipe=0x9FA3AC, dish=0xD8D2CC, leaf=0x6FAE4E, leaf_dark=0x3F7F48, leaf_light=0xA5CC5B, red=0xC93A34, blue=0x4E6FC4,
    teal=0x2F7F86, orange=0xEE8E3C, green=0x3E9A72, pink=0xE99BA6, yellow=0xF5CF55, cable=0x23212B,
)


def srgb(c, k=1.0):
    """Hex or COL name to linear rgb, times k."""
    if isinstance(c, str):
        c = COL[c]
    if isinstance(c, (tuple, list)):
        return tuple(v * k for v in c[:3])
    out = []
    for sh in (16, 8, 0):
        v = (c >> sh & 255) / 255
        out.append((v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) * k)
    return tuple(out)


def mix(a, b, t):
    a, b = srgb(a), srgb(b)
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def mul(a, k): return (a[0] * k, a[1] * k, a[2] * k)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    l = math.sqrt(dot(a, a)) or 1
    return (a[0] / l, a[1] / l, a[2] / l)


class Frame:
    """Local facade frame in the world: origin o, u = unit direction of local x in the XY plane."""
    def __init__(self, o=(0, 0, 0), u=(1, 0)):
        l = math.hypot(*u)
        self.o, self.u = o, (u[0] / l, u[1] / l)

    def __call__(self, p):
        ux, uy = self.u
        return (self.o[0] + ux * p[0] - uy * p[1], self.o[1] + uy * p[0] + ux * p[1], self.o[2] + p[2])

    def dir(self, d):
        ux, uy = self.u
        return (ux * d[0] - uy * d[1], uy * d[0] + ux * d[1], d[2])

    def sub(self, x, y, z, yaw=0.0):
        """Child frame at local (x, y, z), turned yaw radians (counter-clockwise from above)."""
        c, s = math.cos(yaw), math.sin(yaw)
        return Frame(self((x, y, z)), (self.u[0] * c - self.u[1] * s, self.u[1] * c + self.u[0] * s))


class G:
    """Collects faces of one object. All calls take LOCAL points of the current frame `self.f`.

    mat: 'a' atlas, 'leaf' the same atlas with alpha cut-out and two sides (leaf0..3 only), 'glass' the same atlas
    with night glow and a little gloss (glass0..7, fascia*, blade*).
    detail: 1 = near version, 0 = far version (past ~70 m): keep silhouette, colour blocks, windows, cumbas, signs,
    big awnings; skip everything smaller than ~25 cm, chamfers, undersides. Aim for under 8 % of the near triangles.
    """
    def __init__(self, name, frame=None, detail=1, seed=0):
        self.name, self.f, self.detail = name, frame or Frame(), detail
        self.rng = random.Random(seed or name)
        self.v, self.n, self.uv, self.c, self.t, self.m = [], [], [], [], [], []

    # ---- raw face -------------------------------------------------------------------------------------------------
    def face(self, pts, cell='plain', col='white', uv=None, k=None, mat=None, nrm=None, normals=None):
        """Convex polygon, counter-clockwise seen from its visible side. uv: 0..1 inside the cell, v up (default: a
        planar projection in metres). k: brightness per corner (hand-painted gradients) or one number.
        nrm: local direction the face must look to; the winding is flipped if it does not. normals: per corner."""
        pts = [tuple(p) for p in pts]
        nn = (0, 0, 0)
        for a, b in zip(pts, pts[1:] + pts[:1]):
            nn = add(nn, cross(a, b))
        nn = norm(nn)
        if nrm is not None and dot(nn, nrm) < 0:
            pts.reverse()
            nn = mul(nn, -1)
            uv = uv[::-1] if uv else None
            k = k[::-1] if isinstance(k, (list, tuple)) else k
            normals = normals[::-1] if normals else None
        x, y, w, h, metres = CELLS[cell]
        if uv is None:
            # u along the most horizontal axis of the face, v up it; mirrored repeat so neighbours meet
            a = norm(cross((0, 0, 1), nn)) if abs(nn[2]) < .95 else (1, 0, 0)
            b = cross(nn, a)
            mh = metres * h / w
            raw = [(dot(p, a) / metres, dot(p, b) / mh) for p in pts]
            su, sv = math.floor(min(r[0] for r in raw) + 1e-4), math.floor(min(r[1] for r in raw) + 1e-4)
            uv = []
            for r in raw:
                p, q = min(max(r[0] - su, 0), 1), min(max(r[1] - sv, 0), 1)
                uv.append((1 - p if su % 2 else p, 1 - q if sv % 2 else q))
        pad = 3 / ATLAS
        x0, y0, cw, ch = x / 16 + pad, y / 16 + pad, w / 16 - 2 * pad, h / 16 - 2 * pad
        base = srgb(col)
        i0 = len(self.v)
        ks = k if isinstance(k, (list, tuple)) else [1 if k is None else k] * len(pts)
        for j, p in enumerate(pts):
            self.v.append(self.f(p))
            self.n.append(self.f.dir(normals[j] if normals else nn))
            self.uv.append((x0 + uv[j][0] * cw, 1 - (y0 + (1 - uv[j][1]) * ch)))
            self.c.append((base[0] * ks[j], base[1] * ks[j], base[2] * ks[j]))
        if mat is None:
            mat = 'leaf' if cell.startswith('leaf') else 'glass' if cell.startswith(('glass', 'fascia', 'blade')) else 'a'
        for j in range(1, len(pts) - 1):
            self.t.append((i0, i0 + j, i0 + j + 1))
            self.m.append(mat)

    # ---- helpers --------------------------------------------------------------------------------------------------
    def box(self, x0, x1, y0, y1, z0, z1, cell='plain', col='white', ch=0.0, skip='', k=1.0, edge=1.22):
        """Axis-aligned box. ch: chamfer; the chamfer faces are painted `edge` times lighter, which is what gives the
        painted look of worn, sun-caught edges: use it on every trim, sill, cornice, kerb and beam the camera gets
        near. skip: faces to leave out, letters of 'l r f b t d' (left, right, front = -y, back, top, down)."""
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        z0, z1 = min(z0, z1), max(z0, z1)
        if not self.detail:
            ch = 0
        ch = min(ch, (x1 - x0) * .4, (y1 - y0) * .4, (z1 - z0) * .4)
        c = ch
        F = dict(
            f=[(x0 + c, y0, z0 + c), (x1 - c, y0, z0 + c), (x1 - c, y0, z1 - c), (x0 + c, y0, z1 - c)],
            b=[(x1 - c, y1, z0 + c), (x0 + c, y1, z0 + c), (x0 + c, y1, z1 - c), (x1 - c, y1, z1 - c)],
            l=[(x0, y1 - c, z0 + c), (x0, y0 + c, z0 + c), (x0, y0 + c, z1 - c), (x0, y1 - c, z1 - c)],
            r=[(x1, y0 + c, z0 + c), (x1, y1 - c, z0 + c), (x1, y1 - c, z1 - c), (x1, y0 + c, z1 - c)],
            t=[(x0 + c, y0 + c, z1), (x1 - c, y0 + c, z1), (x1 - c, y1 - c, z1), (x0 + c, y1 - c, z1)],
            d=[(x0 + c, y1 - c, z0), (x1 - c, y1 - c, z0), (x1 - c, y0 + c, z0), (x0 + c, y0 + c, z0)])
        for key, pts in F.items():
            if key not in skip:
                self.face(pts, cell, col, k=k)
        if not c:
            return
        N = dict(f=(0, -1, 0), b=(0, 1, 0), l=(-1, 0, 0), r=(1, 0, 0), t=(0, 0, 1), d=(0, 0, -1))
        keys = [q for q in F if q not in skip]
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                if dot(N[a], N[b]):
                    continue
                n = add(N[a], N[b])
                ea = sorted(F[a], key=lambda p: -dot(p, N[b]))[:2]
                eb = sorted(F[b], key=lambda p: -dot(p, N[a]))[:2]
                if math.dist(ea[0], eb[0]) > math.dist(ea[0], eb[1]):
                    eb.reverse()
                self.face([ea[0], ea[1], eb[1], eb[0]], cell, col, nrm=n, k=k * (edge if n[2] >= 0 else 1 / edge))

    def grid(self, x0, x1, z0, z1, y=0.0, cell='plaster', col='white', holes=(), step=1.0, k=None):
        """Upright wall facing the street (-y) at depth y, cut into cells of at most `step` m so the light bake has
        vertices to land on, with rectangular holes [(x0, x1, z0, z1)]. k: function (x, z) -> brightness."""
        def cuts(a, b, extra):
            s = {round(a, 4), round(b, 4)} | {round(e, 4) for e in extra if a < e < b}
            if self.detail:
                i = math.ceil(a / step + 1e-6)
                while i * step < b - 1e-6:
                    if all(abs(i * step - e) > .22 for e in s):
                        s.add(round(i * step, 4))
                    i += 1
            m = CELLS[cell][4]
            i = math.ceil(a / m + 1e-6)
            while i * m < b - 1e-6:   # never across a mirrored texture seam
                s.add(round(i * m, 4))
                i += 1
            return sorted(s)
        xs = cuts(x0, x1, [e for h in holes for e in h[:2]])
        zs = cuts(z0, z1, [e for h in holes for e in h[2:4]])
        for a, b in zip(xs, xs[1:]):
            for c, d in zip(zs, zs[1:]):
                mx, mz = (a + b) / 2, (c + d) / 2
                if any(h[0] < mx < h[1] and h[2] < mz < h[3] for h in holes):
                    continue
                p = [(a, y, c), (b, y, c), (b, y, d), (a, y, d)]
                self.face(p, cell, col, k=[k(q[0], q[2]) for q in p] if k else None)

    def tube(self, pts, r, sides=6, cell='metal', col='pipe', caps=False, k=1.0):
        """Round bar along a polyline (pipes, rails, cables, branches). r: radius or one per point. Smooth."""
        if not self.detail:
            sides = 3
        rings = []
        ref = None
        for i, p in enumerate(pts):
            d = norm(sub(pts[min(i + 1, len(pts) - 1)], pts[max(i - 1, 0)]))
            if ref is None:
                ref = norm(cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)))
            a = norm(sub(ref, mul(d, dot(ref, d))))
            ref = a
            b = cross(d, a)
            rad = r[i] if isinstance(r, (list, tuple)) else r
            ring = []
            for s in range(sides):
                t = 2 * math.pi * s / sides
                n = add(mul(a, math.cos(t)), mul(b, math.sin(t)))
                ring.append((add(p, mul(n, rad)), n))
            rings.append(ring)
        for q, w in zip(rings, rings[1:]):
            for s in range(sides):
                e = (s + 1) % sides
                ns = [q[s][1], q[e][1], w[e][1], w[s][1]]
                self.face([q[s][0], q[e][0], w[e][0], w[s][0]], cell, col, normals=ns, nrm=add(ns[0], ns[1]), k=k,
                          uv=[(s / sides, .1), ((s + 1) / sides, .1), ((s + 1) / sides, .9), (s / sides, .9)])
        if caps:
            for ring, sgn in ((rings[0], -1), (rings[-1], 1)):
                d = norm(sub(pts[-1], pts[-2])) if sgn > 0 else norm(sub(pts[0], pts[1]))
                self.face([q[0] for q in ring], cell, col, nrm=d, k=k)

    def lathe(self, x, y, z, prof, sides=10, cell='plain', col='white', k=1.0, a0=0.0, a1=2 * math.pi):
        """Turned shape around the vertical axis at (x, y): prof = [(radius, height above z)], bottom to top. Smooth
        across the sides (pots, bollards, dishes, domes, wheels via a frame are fine too)."""
        if not self.detail:
            sides = max(5, sides // 2)
        full = abs(a1 - a0 - 2 * math.pi) < 1e-6
        for (r0, h0), (r1, h1) in zip(prof, prof[1:]):
            sl = norm((h1 - h0, 0, r0 - r1))
            for s in range(sides):
                t0, t1 = a0 + (a1 - a0) * s / sides, a0 + (a1 - a0) * (s + 1) / sides
                c0, s0, c1, s1 = math.cos(t0), math.sin(t0), math.cos(t1), math.sin(t1)
                p = [(x + r0 * c0, y + r0 * s0, z + h0), (x + r0 * c1, y + r0 * s1, z + h0),
                     (x + r1 * c1, y + r1 * s1, z + h1), (x + r1 * c0, y + r1 * s0, z + h1)]
                nn = [(c0 * sl[0], s0 * sl[0], sl[2]), (c1 * sl[0], s1 * sl[0], sl[2])]
                ns = [nn[0], nn[1], nn[1], nn[0]]
                if r0 < 1e-5:
                    p, ns = p[1:], ns[1:]
                elif r1 < 1e-5:
                    p, ns = p[:3], ns[:3]
                self.face(p, cell, col, normals=ns, nrm=add(nn[0], nn[1]), k=k)
        return full


class Lot:
    """One pilot house plot. x runs 0..w along the frontage in self.frame; z = 0 is the floor datum: the pavement at the
    plot's HIGHER end plus 6 cm. gz(x, y): height of today's ground (pavement or road) in the same frame, so stairs,
    plinths, pots and carts can stand on the slope. depth: how far back the plot goes (the walls behind are unseen)."""
    def __init__(self, id, frame, w, depth, gz, side, s0, s1):
        self.id, self.frame, self.w, self.depth, self.gz = id, frame, w, depth, gz
        self.open, self.other = '', None   # see street_site.py OPEN and lots()
        self.side, self.s0, self.s1 = side, s0, s1   # side 'L' / 'R' going downhill; s = metres down the street
