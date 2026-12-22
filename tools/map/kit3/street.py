"""Street furniture and facade fittings: P_prop_* (on the pavement) and P_deco_* (fixed to a wall), drawn with the pilot's
props. Each stands in for the K_ modules listed in REPLACES, with the same origin and inside the same footprint, so the
placer only swaps names. Wall pieces: y 0 = wall plane, street = -y. None of them uses the wall paint."""
from contextlib import contextmanager
from functools import lru_cache
import math

import numpy as np
from PIL import Image

from core import G, add, mix, norm
from lib import HERE, module
import props
from props import TAU, at, blob, card, disc, torus

THIN = .017    # smallest tube radius: a three-sided one is then still 25 mm wide
GAP = .0155    # smallest distance between two faces lying over each other
REPLACES = {}


# ---- plumbing ----------------------------------------------------------------------------------------------------------
class Scaled:
    """The module's frame squeezed along its axes, to keep a pilot prop inside the old footprint."""
    def __init__(self, s):
        self.s = s

    def __call__(self, p):
        return tuple(a * b for a, b in zip(p, self.s))

    def dir(self, d):
        return norm(tuple(a / b for a, b in zip(d, self.s)))

    def sub(self, x, y, z, yaw=0.0):
        c, s = math.cos(yaw), math.sin(yaw)
        return props.Tilt(self, (x, y, z), (c, s, 0), (-s, c, 0))


@contextmanager
def sturdy(g, low):
    """Thickens wires and sticks of the pilot's parts; low: the frame's smallest squeeze."""
    tube, box, r0 = g.tube, g.box, THIN / low
    need = 2 * r0

    def thick_tube(pts, r, *a, **k):
        r = [max(v, r0) for v in r] if isinstance(r, (list, tuple)) else max(r, r0)
        tube(pts, r, *a, **k)

    def thick_box(x0, x1, y0, y1, z0, z1, *a, **k):
        q = [sorted(p) for p in ((x0, x1), (y0, y1), (z0, z1))]
        if sum(hi - lo < need for lo, hi in q) > 1:
            q = [(lo, hi) if hi - lo >= need else ((lo + hi - need) / 2, (lo + hi + need) / 2) for lo, hi in q]
        box(*q[0], *q[1], *q[2], *a, **k)
    g.tube, g.box = thick_tube, thick_box
    try:
        yield
    finally:
        g.tube, g.box = tube, box


@contextmanager
def lean(g, k=.6, sides=5, flat=False):
    """Fewer segments in the pilot's round parts, for the triangle budget. flat: no chamfers either."""
    keep = props.torus, props.blob, props.disc, g.tube, g.lathe, g.box
    T, B, D, tube, lathe, box = keep

    def n(v, low): return max(low, round(v * k))
    props.torus = lambda g, c, axis, R, r, nn=14, m=6, *a, **kw: T(g, c, axis, R, r, n(kw.pop('n', nn), 6), n(m, 3), *a, **kw)
    props.blob = lambda g, c, r, col='white', nn=8, m=5, *a, **kw: B(g, c, r, col, n(nn, 4), n(m, 2), *a, **kw)
    props.disc = lambda g, c, axis, r, nn=10, *a, **kw: D(g, c, axis, r, n(nn, 5), *a, **kw)
    g.tube = lambda pts, r, s=6, *a, **kw: tube(pts, r, max(3, min(s, sides)), *a, **kw)
    g.lathe = lambda x, y, z, prof, s=10, *a, **kw: lathe(x, y, z, prof, max(5, min(s, sides + 2)), *a, **kw)
    if flat:
        g.box = lambda *a, **kw: box(*a, **{**kw, 'ch': 0.0})
    try:
        yield
    finally:
        props.torus, props.blob, props.disc, g.tube, g.lathe, g.box = keep


@contextmanager
def coarse(n):
    """Fewer points round the pilot's lofted bodies (bin, scooter)."""
    oval = props.oval
    props.oval = lambda c, a, b, ra, rb, _=10, p=2.6: oval(c, a, b, ra, rb, n, p)
    try:
        yield
    finally:
        props.oval = oval


def separate(g):
    """The pilot lays paint, labels and trims millimetres over their ground, which flickers from a distance: where two faces
    look the same way and overlap, the smaller one moves away until they are GAP apart."""
    v = np.array(g.v)
    faces = {}
    for t, m in zip(g.t, g.m):
        if m != 'leaf':
            faces.setdefault(t[0], []).append(t)
    T = np.array([t for q in faces.values() for t in q])
    for _ in range(5):
        P = v[T]
        N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        area = np.linalg.norm(N, axis=1)
        N /= np.maximum(area, 1e-12)[:, None]
        move = {}
        for i in np.nonzero(area > 1e-7)[0]:
            off = (P[:, 0] - P[i, 0]) @ N[i]   # how far the others are in front of face i's plane
            near = (N @ N[i] > .999) & (np.abs(off) < GAP - .001) & ((area > area[i]) | ((area == area[i]) & (np.arange(len(T)) < i)))
            for j in np.nonzero(near)[0]:
                if overlap(P[i], P[j], N[i]):
                    d = -off[j]   # face i over face j
                    push = (GAP - abs(d)) * (-1 if d < -.0008 else 1)
                    face = T[i][0]
                    if abs(push) > abs(move.get(face, (0,))[0]):
                        move[face] = push, N[i]
        if not move:
            break
        for face, (push, n) in move.items():
            used = sorted({k for t in faces[face] for k in t})
            v[used] += n * push
    g.v = [tuple(float(c) for c in q) for q in v]


def overlap(a, b, n):
    """Do two triangles seen along n cover common ground (more than a shared edge)?"""
    e = a[1] - a[0]
    e /= np.linalg.norm(e)
    basis = np.array([e, np.cross(n, e)]).T
    P = [(t - a[0]) @ basis for t in (a, b)]
    for tri in P:
        for k in range(3):
            edge = tri[(k + 1) % 3] - tri[k]
            axis = np.array([-edge[1], edge[0]]) / (np.linalg.norm(edge) + 1e-12)
            p, q = P[0] @ axis, P[1] @ axis
            if min(p.max(), q.max()) - max(p.min(), q.min()) < .004:
                return False
    return True


# ---- far versions ------------------------------------------------------------------------------------------------------
# What is fixed to a building or stands at its door switches with it past 60 m: a handful of triangles with the near
# piece's bounds, each painted the mean colour of what the near piece shows in that place.
@lru_cache(None)
def atlas():
    a = np.array(Image.open(HERE.parents[2] / 'public/map/pilot/atlas.webp').convert('RGBA'), np.float32) / 255
    a[..., :3] = np.where(a[..., :3] <= .04045, a[..., :3] / 12.92, ((a[..., :3] + .055) / 1.055) ** 2.4)
    return a


BARY = np.array([(i + 1 / 3, j + 1 / 3, 4 - i - j - 2 / 3) for i in range(4) for j in range(4 - i)]) / 4


def painted(g, faces):
    """Per triangle: its colour with the texture, and the share of it that the leaf cut-out leaves."""
    a = atlas()
    size = a.shape[0]
    uv = BARY @ np.array(g.uv)[faces]
    t = a[np.clip(((1 - uv[..., 1]) * size).astype(int), 0, size - 1), np.clip((uv[..., 0] * size).astype(int), 0, size - 1)]
    col = BARY @ np.array(g.c)[faces]
    leaf = np.array([m == 'leaf' for m in g.m])[:, None]
    w = np.where(leaf, t[..., 3] > .5, True).astype(float)
    return (col * t[..., :3] * w[..., None]).sum(1) / np.maximum(w.sum(1), 1)[:, None], w.mean(1)


class Far:
    def __init__(self, g, near):
        self.g = g
        faces = np.array(near.t)
        v = np.array(near.v)[faces]
        n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
        col, cover = painted(near, faces)
        leaf = np.array([m == 'leaf' for m in near.m])
        seen = np.where(leaf, np.abs(n[:, 1]), np.maximum(-n[:, 1], 0)) + .35 * np.maximum(n[:, 2], 0)
        self.at, self.col, self.w = v.mean(1), col, seen * cover + 1e-9

    def face(self, pts, cell='plain', uv=None, nrm=None, mat=None):
        lo, hi = np.min(pts, 0) - .04, np.max(pts, 0) + .04
        inside = ((self.at >= lo) & (self.at <= hi))[:, [0, 2]].all(1)
        w = self.w * inside if inside.any() else self.w
        mean = (self.col * w[:, None]).sum(0) / w.sum()
        g, i = self.g, len(self.g.c)
        g.face(pts, cell, (1, 1, 1), uv=uv, nrm=nrm, mat=mat)
        new = [t for t in g.t if t[0] >= i]
        tex = painted(g, np.array(g.t))[0][-len(new):].mean(0)
        col = tuple(float(c) for c in np.minimum(mean / np.maximum(tex, .02), 1.6))
        g.c[i:] = [col] * (len(g.c) - i)

    def box(self, x0, x1, y0, y1, z0, z1, skip='d', front=None, top=None, uv=None):
        F = dict(f=([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0)),
                 b=([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], (0, 1, 0)),
                 l=([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], (-1, 0, 0)),
                 r=([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0)),
                 t=([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1)),
                 d=([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], (0, 0, -1)))
        for key, (pts, n) in F.items():
            if key in skip:
                continue
            cell = front if key == 'f' and front else top if key == 't' and top else 'plain'
            self.face(pts, cell, uv if cell != 'plain' else None, n)

    def quad(self, pts):
        """One face seen from both sides."""
        self.face(pts, nrm=None, mat='leaf')

    def wall(self, x0, x1, y, z0, z1):
        self.quad([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)])

    def side(self, x, y0, y1, z0, z1):
        self.quad([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)])

    def leaves(self, x, y, z, w, h, cross=False):
        """A leaf card (or two crossed) of width w and height h standing on (x, y, z)."""
        uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
        self.face([(x - w / 2, y, z), (x + w / 2, y, z), (x + w / 2, y, z + h), (x - w / 2, y, z + h)], 'leaf0', uv, (0, -1, .01))
        if cross:
            self.face([(x, y - w / 2, z), (x, y + w / 2, z), (x, y + w / 2, z + h), (x, y - w / 2, z + h)], 'leaf0', uv, (1, 0, .01))


def _far_ac(hose):
    def low(f):
        f.box(-.42, .42, -.4, -.09, 0, .7, skip='bd', front='ac', uv=[(.03, .07), (.97, .07), (.97, .93), (.03, .93)])
        x0, x1 = sorted((hose * .42, hose * .62))
        f.wall(x0, x1, -.04, -.55, .3)
    return low


def _far_laundry(clothes, rope, y, brackets=True):
    """clothes: (x0, x1, top, bottom); rope: its points (x, z)."""
    def low(f):
        for x0, x1, top, bottom in clothes:
            f.wall(x0, x1, y, bottom, top)
        for (x0, z0), (x1, z1) in zip(rope, rope[1:]):
            f.quad([(x0, y + .06, z0 - .017), (x1, y + .06, z1 - .017), (x1, y + .06, z1 + .017), (x0, y + .06, z0 + .017)])
        for x in (0, 3) if brackets else ():
            f.quad([(x - .02, -.68, .02), (x + .02, -.68, .02), (x + .02, 0, .02), (x - .02, 0, .02)])
    return low


def _far_dish(f):
    ring = [(.1 + .5 * math.cos(TAU * i / 6), -.42 - .18 * math.cos(TAU * i / 6), .25 + .5 * math.sin(TAU * i / 6)) for i in range(6)]
    f.quad(ring)
    f.quad([(-.05, 0, 0), (.05, 0, 0), (.05, -.45, .2), (-.05, -.45, .2)])
    f.quad([(.1, -.45, -.2), (.16, -.45, -.2), (.4, -1.0, .7), (.34, -1.0, .7)])


def _far_antenna(f):
    g = f.g
    g.tube([(0, 0, 0), (0, 0, 2.14)], .035, 3, 'plain', tuple(float(c) for c in f.col.mean(0)))
    f.quad([(-.5, -.3, 2.01), (.43, .3, 2.01), (.43, .3, 2.07), (-.5, -.3, 2.07)])


def _far_pipe(f):
    f.g.tube([(0, -.1, .05), (0, -.1, 10.2)], .06, 3, 'plain', 0x8F949E)
    f.wall(-.125, .125, -.1, 9.9, 10.2)
    f.side(0, -.317, -.012, .05, .12)


def _far_flowerbox(f):
    f.box(-.47, .47, -.22, 0, -.04, .21, skip='bd')
    for x in (-.24, .24):
        f.leaves(x, -.23, .13, .48, .3)


def _far_ivy(trails):
    def low(f):
        f.box(-.4, .4, -.22, 0, 0, .2, skip='bd')
        f.leaves(0, -.24, .02, .95, .42)
        for x, length in trails:
            f.leaves(x, -.2, .17 - length, .34, length)
    return low


def _far_meter(f):
    f.box(-.22, .22, -.18, 0, 0, .56, skip='bd')
    f.wall(.1, .16, -.06, -.6, 0)


def _far_lampwall(f):
    y = -.45
    f.box(-.1, .1, y - .1, y + .1, -.3, -.05, skip='td', front='glass3', uv=[(.45, .36), (.55, .36), (.55, .53), (.45, .53)])
    f.box(-.14, .14, y - .14, y + .14, -.05, .06, skip='d')
    f.side(0, -.45, 0, .06, .13)
    f.wall(-.07, .07, -.02, -.3, .1)


def _far_pot(r, h, top, w, cross=True):
    def low(f):
        f.box(-r, r, -r, r, 0, h)
        f.leaves(0, 0, h - .05, w, top - h + .05, cross)
    return low


def _far_tree_pot(r, h, top, w):
    def low(f):
        f.box(-r, r, -r, r, 0, h)
        f.wall(-.05, .05, 0, h, top - w * .8)
        f.leaves(0, 0, top - w * 1.02, w * 1.1, w * 1.02, True)
    return low


def _far_hanging(f):
    f.side(0, -.47, 0, -.03, .03)
    f.box(-.17, .17, -.6, -.26, -.56, -.36, skip='')
    f.leaves(0, -.43, -.42, .4, .3, True)
    f.leaves(0, -.6, -.98, .46, .66)


def _far_planter(f):
    f.box(-.85, .85, -.3, .3, 0, .48)
    for x in (-.42, .42):
        f.leaves(x, -.2, .38, .94, .53)
    f.leaves(0, .12, .38, 1.5, .5)


def _far_bucket(f):
    f.box(-.17, .17, -.17, .17, 0, .36)
    f.leaves(0, 0, .28, .44, .5, True)


def _far_crate(fill, top):
    def low(f):
        u0, u1 = (.35, .65) if fill == 'orange' else (.015, .48)
        cell = 'produce0' if fill == 'orange' else 'produce1'
        f.box(-.35, .35, -.24, .24, 0, top, top=cell, uv=[(u0, .02), (u1, .02), (u1, .98), (u0, .98)])
    return low


def _far_bottles(f):
    f.box(-.26, .26, -.2, .2, 0, .63, skip='d')
    f.box(.36, .88, -.2, .2, 0, .3, skip='d')
    for x, z in ((0, .63), (.62, .3)):
        f.wall(x - .2, x + .2, 0, z, z + .2)


def _far_stand(f):
    f.box(-.93, .93, -.35, .39, 0, .45)
    for tier, fill in enumerate((.35, .69)):
        for side, u0 in ((-1, fill), (1, .015)):
            x0, x1 = sorted((0, side * .93))
            y, z = -.3 + .34 * tier, .5 + .2 * tier
            f.face([(x0, y, z), (x1, y, z), (x1, y + .34, z + .18), (x0, y + .34, z + .18)], 'produce0',
                   [(u0, .02), (u0 + .29, .02), (u0 + .29, .98), (u0, .98)], (0, -.5, 1))


def _far_board(f):
    for s in (-1, 1):
        f.quad([(-.24, s * .2, 0), (.24, s * .2, 0), (.24, s * .02, .57), (-.24, s * .02, .57)])


def _far_table(f, x=0, r=.3, h=.54):
    f.box(x - r, x + r, -r, r, h - .05, h, skip='bd')
    for y in (-r + .05, r - .05):
        f.wall(x - .045, x + .045, y, 0, h - .05)


def _far_chairs(f):
    f.box(-.27, .27, -.27, .27, .47, .5, skip='bdlrf')
    f.wall(-.27, .27, -.25, .44, .5)
    f.wall(-.045, .045, 0, 0, .47)
    for x in (-.62, .6):
        f.box(x - .18, x + .18, -.17, .17, .28, .39, skip='bdlr')
        f.wall(x - .13, x + .13, 0, 0, .28)
    f.wall(-.03, .03, 0, .5, .65)


def _far_stool(f):
    f.box(-.19, .19, -.19, .19, .3, .39, skip='d')
    f.wall(-.08, .08, 0, 0, .3)


def _far_bench(f):
    f.box(-.96, .96, -.27, .19, .39, .49)
    f.wall(-.96, .96, .25, .55, .86)
    for x in (-.82, .82):
        f.side(x, -.28, .28, 0, .42)


def _far_scooter(courier):
    def low(f):
        for x in (-.62, .62):
            f.quad([(x - .23, 0, .23), (x, 0, 0), (x + .23, 0, .23), (x, 0, .46)])
            f.g.c[-4:] = [tuple(c * .6 for c in col) for col in f.g.c[-4:]]   # tyres
        f.box(-.97, -.14, -.19, .19, .34, .74, skip='dlr')
        f.wall(-.2, .5, -.14, .22, .3)
        f.quad([(.3, 0, .25), (.55, 0, .25), (.66, 0, 1.05), (.48, 0, 1.05)])
        f.side(.45, -.28, .3, 1.05, 1.16)
        if courier:
            f.box(-1.05, -.64, -.23, .23, .8, 1.19, skip='dlr')
    return low


LOW = {
    'P_deco_ac_a': _far_ac(1), 'P_deco_ac_b': _far_ac(-1),
    'P_deco_laundry_a': _far_laundry([(.2, .75, -.07, -.72), (.95, 1.5, -.08, -.84), (1.72, 2.2, -.06, -.85), (2.45, 2.7, -.04, -.35)],
                                     [(0, 0), (1.5, -.08), (3, 0)], -.63),
    'P_deco_laundry_b': _far_laundry([(.2, .7, -.07, -.65), (.95, 1.45, -.08, -.84), (1.75, 2.18, -.07, -.52), (2.45, 2.78, -.03, -.42)],
                                     [(0, 0), (1.5, -.08), (3, 0)], -.63),
    'P_deco_laundry_c': _far_laundry([(.7, 1.2, -.18, -.75), (1.85, 3.0, -.42, -1.52), (3.7, 4.14, -.58, -1.45), (4.9, 5.4, -.62, -1.36),
                                      (6.1, 6.6, -.57, -1.55), (7.3, 7.8, -.42, -1.1), (8.5, 8.95, -.2, -.66)],
                                     [(0, 0), (2.5, -.46), (5, -.62), (7.5, -.46), (10, 0)], 0, False),
    'P_deco_dish': _far_dish, 'P_deco_antenna': _far_antenna, 'P_deco_pipe_h10': _far_pipe,
    **{f'P_deco_flowerbox_{n}': _far_flowerbox for n in 'abc'},
    'P_deco_ivy_a': _far_ivy([(-.3, 1.4), (-.02, 1.96), (.25, 1.1)]), 'P_deco_ivy_b': _far_ivy([(-.24, .95), (.06, 1.35), (.27, 1.82)]),
    'P_deco_meter': _far_meter, 'P_deco_lampwall': _far_lampwall,
    'P_prop_pot_a': _far_pot(.18, .3, .62, .46), 'P_prop_pot_b': _far_pot(.22, .46, .85, .66), 'P_prop_pot_c': _far_pot(.15, .34, .62, .3),
    'P_prop_pot_d': _far_pot(.21, .52, 1.24, .34), 'P_prop_pot_e': _far_tree_pot(.27, .42, 1.99, .86),
    'P_prop_pot_f': _far_tree_pot(.37, .54, 2.07, 1.04), 'P_prop_pot_g': _far_hanging,
    'P_prop_planter_a': _far_planter, 'P_prop_planter_b': _far_planter, 'P_prop_bucket': _far_bucket,
    'P_prop_crate_a': _far_crate('orange', .25), 'P_prop_crate_b': _far_crate('bread', .28), 'P_prop_crate_c': _far_bottles,
    'P_prop_crate_d': _far_stand, 'P_prop_board': _far_board, 'P_prop_teatable': _far_table, 'P_prop_chairs': _far_chairs,
    'P_prop_stool': _far_stool, 'P_prop_bench': _far_bench,
    'P_prop_scooter_a': _far_scooter(True), 'P_prop_scooter_b': _far_scooter(False),
}


# A far face takes its colour from all the near faces in its place, hidden ones too: what that gets wrong from the
# street is corrected here (near / far, rendered from the front).
TINT = {
    'ac_a': (.89, .86, .87), 'ac_b': (.88, .85, .85), 'antenna': (1.05, 1.07, 1.08), 'flowerbox_a': (1.52, .76, 1.02),
    'flowerbox_b': (1.38, .98, 1.75), 'flowerbox_c': (1.58, 1.08, 1.19), 'ivy_a': (.82, 1.14, 1), 'ivy_b': (.96, 1.15, 1.06),
    'lampwall': (2.02, 1.98, 1.66), 'pot_a': (1.24, .95, 1.01), 'pot_b': (1.25, .93, 1.13), 'pot_c': (1.56, 1.35, 1.54),
    'pot_d': (.99, 1.1, 1.22), 'pot_e': (1.09, .96, 1), 'pot_g': (.99, 1.08, 1.19), 'planter_a': (1.32, .93, 1.09),
    'planter_b': (1.33, 1.05, 1.11), 'bucket': (1.12, 1.03, 1.21), 'crate_a': (.83, .83, .91), 'crate_b': (.89, .82, .76),
    'crate_c': (1.24, 1.29, 1.55), 'board': (.79, 1.01, 1.19), 'teatable': (.71, .53, .61), 'chairs': (.89, .76, .64),
    'stool': (.89, .84, .88),
}


def prop(name, old=(), box=None, far=False, **o):
    """box: the old module's (x0, x1, y0, y1, z1) in this frame; the piece is squeezed to fit it (+5 cm)."""
    def add_(draw):
        REPLACES[name] = list(old)

        def f(g, wall):
            low = LOW.get(name)
            s = (1, 1, 1)
            if box or low and not g.detail:
                probe = G(name, None, 1)
                with sturdy(probe, 1):
                    draw(probe)
                lo, hi = [[fn(v[i] for v in probe.v) for i in range(3)] for fn in (min, max)]
                if box:
                    lim = ((box[0] - .05, box[1] + .05), (box[2] - .05, box[3] + .05), (-9, box[4] + .05))
                    s = tuple(min(1, a / l if l < a else 1, b / h if h > b else 1) for (a, b), l, h in zip(lim, lo, hi))
            if low and not g.detail:   # then stretched onto the near piece's bounds, exactly
                low(Far(g, probe))
                tint = TINT.get(name[7:], (1, 1, 1))   # past 'P_deco_' / 'P_prop_'
                g.c = [tuple(c * t for c, t in zip(col, tint)) for col in g.c]
                v = np.array(g.v)
                a, b = v.min(0), v.max(0)
                lo, hi = np.multiply(lo, s), np.multiply(hi, s)
                v = lo + (v - a) * (hi - lo) / np.maximum(b - a, 1e-6)
                g.v = [tuple(float(c) for c in q) for q in v]
                return
            if box:
                g.f = Scaled(s)
            with sturdy(g, min(s)):
                draw(g)
            if g.detail:
                separate(g)
        module(name, 'prop', far or name in LOW, **o)(f)
        return draw
    return add_


# ---- fixed to facades --------------------------------------------------------------------------------------------------
def _ac(col, hose, k):
    def draw(g):
        with lean(g, sides=4):
            props.ac(g, 0, 0, 0, col, hose, .84, k)
        x = hose * .5   # the condensate hose running down the wall
        g.tube([(x, -.04, .14), (x, -.04, -.55)], .018, 4, 'plain', 'offwhite', k=.85)
        g.box(x - .03, x + .03, -.06, 0, -.3, -.27, 'plain', 'pipe', skip='b', k=.8)
    return draw


for _n, _c, _h, _k in (('a', 'offwhite', 1, 1.0), ('b', 0xD9D4C8, -1, .95)):
    prop(f'P_deco_ac_{_n}', ['K_ac'], (-.62, .62, -.36, .01, .65))(_ac(_c, _h, _k))


def _washing(g, a, b, items, sag, seed):
    props.cable(g, add(a, (0, .04, 0)), add(b, (0, .04, 0)), sag, THIN, 6, 3, 'offwhite')
    box = g.box   # only the pegs are boxes: deep enough to stand clear of the cloth on both sides
    g.box = lambda x0, x1, y0, y1, *q, **kw: box(x0, x1, -.032, .032, *q, **kw)
    props.washing(g, a, b, items, sag, rope=False, seed=seed)
    g.box = box


def _wall_laundry(items):
    def draw(g):
        for x in (0, 3):
            g.box(x - .02, x + .02, -.68, 0, -.02, .02, 'plain', 'iron', skip='b', k=1.3)
        _washing(g, (0, -.65, 0), (3, -.65, 0), items, .08, items[0][0])
    return draw


prop('P_deco_laundry_a', ['K_laundry_w3'], (-.03, 3.03, -.7, .03, .03))(
    _wall_laundry([('shirt', 'offwhite'), ('towel', 'coral', 'cream'), ('trousers', 'blue'), ('socks', 'red')]))
prop('P_deco_laundry_b', ['K_laundry_w3'], (-.03, 3.03, -.7, .03, .03))(
    _wall_laundry([('tee', 'mustard'), ('towel', 'rose', 'cream'), ('shorts', 'teal'), ('cloth', 'offwhite')]))


@prop('P_deco_laundry_c', ['K_laundry_span_10'], (0, 10, -.1, .1, .03))
def _(g):   # across the street
    _washing(g, (0, 0, 0), (10, 0, 0), [('tee', 'coral'), ('sheet', 'offwhite', 'sky'), ('trousers', 'blue'), ('towel', 'mustard'),
                                              ('dress', 'turquoise', 'cream'), ('shirt', 'offwhite'), ('shorts', 'olive')], .62, 3)


@prop('P_deco_dish')
def _(g):
    with lean(g, sides=4):
        props.dish(g, 0, 0, 0, aim=.35, r=.46)


@prop('P_deco_antenna', ['K_antenna'], (-.46, .46, -.25, .25, 2.2))
def _(g):
    with lean(g, sides=3):
        props.antenna(g, 0, 0, 0, yaw=.3, h=2.14)


@prop('P_deco_pipe_h10', ['K_drainpipe_h10'], (-.13, .13, -.35, .01, 10.25))
def _(g):
    col = 0x8F949E
    g.tube([(0, -.3, .06), (0, -.19, .1), (0, -.1, .24), (0, -.1, 5), (0, -.1, 9.95)], .052, 6, 'plain', col, caps=True)
    g.lathe(0, -.1, 9.9, [(.055, 0), (.11, .2), (.125, .22), (.125, .3), (.09, .3)], 8, 'plain', col, k=1.15)
    for z in (.7, 3.2, 5.7, 8.2):
        g.lathe(0, -.1, z, [(.052, 0), (.068, .01), (.068, .07), (.052, .08)], 7, 'plain', 'iron', k=1.3)
        g.box(-.02, .02, -.06, 0, z + .02, z + .06, 'plain', 'iron', skip='bf', k=1.3)


def _flowerbox(potcol, kind, bloom):
    def draw(g):
        g.box(-.47, .47, -.24, 0, -.04, .012, 'plain', 'iron', skip='bd', k=1.3)
        c = props.trough(g, 0, -.13, .012, .9, .2, .2, potcol)
        with lean(g, .55, 3):
            for i, x in enumerate((-.29, 0, .29)):
                if kind == 'herb' and i == 1:
                    props.shrub(g, add(c, (x, 0, -.02)), .17, 'leaf0', 'light', i, 4)
                else:
                    props.shrub(g, add(c, (x, 0, -.04)), .15, 'leaf0', ('mid', 'light', 'dark')[i], i + len(kind), 3)
                for j in range(2 if bloom else 0):
                    props.petals(g, add(c, (x - .08 + .15 * j, -.13 - .02 * j, .13 + .06 * ((i + j) % 2))), (0, -1, .6), .075,
                                 bloom, props.random.Random(i * 3 + j), eye=False)
    return draw


for _n, _p, _k, _b in (('a', 'terracotta', 'gera', 'red'), ('b', 'teal', 'bloom', 'pink'), ('c', 'wood_warm', 'herb', 'yellow')):
    prop(f'P_deco_flowerbox_{_n}', ['K_pot_box'], (-.5, .5, -.26, .01, .52))(_flowerbox(_p, _k, _b))


def _ivy(tone, trails, bloom=None):
    def draw(g):
        c = props.trough(g, 0, -.12, 0, .8, .2, .18, 'terracotta')
        for i, x in enumerate((-.17, .17)):
            props.tuft(g, add(c, (x, 0, .03)), .12, 5, 'leaf0', (tone, 'light')[i], .24, i, core=False, bend=0)
        props.ivy(g, 0, -.15, .17, trails, tone, .3, len(trails))
        for x in (-.2, .05, .24) if bloom else ():
            props.petals(g, (x, -.235, .24), (0, -1, .4), .06, bloom, props.random.Random(int(x * 100) + 40), eye=False)
    return draw


prop('P_deco_ivy_a', ['K_ivy'], (-.55, .47, -.25, 0, .45))(_ivy('mid', [(-.3, 1.3), (-.02, 1.95), (.25, .9)]))
prop('P_deco_ivy_b', ['K_ivy'], (-.55, .47, -.25, 0, .45))(_ivy('warm', [(-.24, .8), (.06, 1.2), (.27, 1.8)], 'pink'))


@prop('P_deco_meter')
def _(g):
    props.meter(g, 0, 0)
    g.tube([(.13, -.07, .01), (.13, -.07, -.5), (.13, -.02, -.6)], .022, 5, 'plain', 'pipe', k=.8)


@prop('P_deco_lampwall', ['K_lamp_wall'], (-.16, .16, -.61, .15, .15))
def _(g):
    col = props.LAMP
    g.box(-.07, .07, -.03, 0, -.3, .1, 'plain', col, ch=.008, skip='b', k=1.2)
    g.tube([(0, -.02, .02), (0, -.2, .11), (0, -.36, .12), (0, -.45, .06)], .018, 5, 'plain', col, k=1.25)
    g.tube([(0, -.02, -.24), (0, -.16, -.16), (0, -.24, .02), (0, -.27, .1)], .014, 4, 'plain', col, k=1.35)
    y, lo, hi, a, b = -.45, -.3, -.05, .07, .105
    corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for (sx, sy), (tx, ty) in zip(corners, corners[1:] + corners[:1]):
        g.face([(sx * a, y + sy * a, lo), (tx * a, y + ty * a, lo), (tx * b, y + ty * b, hi), (sx * b, y + sy * b, hi)], 'glass3', 0xFFF3D2,
               uv=[(.45, .36), (.55, .36), (.55, .53), (.45, .53)], nrm=(sx + tx, sy + ty, -.2), k=1.15)
        g.tube([(sx * a, y + sy * a, lo), (sx * b, y + sy * b, hi)], THIN, 3, 'plain', col, k=1.35)
        g.face([(sx * .14, y + sy * .14, hi), (tx * .14, y + ty * .14, hi), (tx * .045, y + ty * .045, hi + .1), (sx * .045, y + sy * .045, hi + .1)],
               'plain', col, nrm=(sx + tx, sy + ty, 1.5), k=[1.55, 1.55, 1.1, 1.1])
    g.face([(sx * .14, y + sy * .14, hi) for sx, sy in corners], 'plain', col, nrm=(0, 0, -1), k=.8)
    g.box(-.08, .08, y - .08, y + .08, lo - .03, lo, 'plain', col, k=1.2)
    g.lathe(0, y, hi + .09, [(.05, 0), (.028, .03), (.034, .055), (0, .085)], 6, 'plain', col, k=1.4)


# ---- pots and plants ---------------------------------------------------------------------------------------------------
@prop('P_prop_pot_a', ['K_pot_a'], (-.25, .25, -.25, .25, .75))
def _(g):
    with lean(g, .6, 5):
        c = props.pot(g, 0, 0, 0, .18, .3)
        props.shrub(g, c, .2, 'leaf0', 'mid', 2, 4)
        props.umbels(g, add(c, (0, 0, .12)), (.18, .18, .2), 4, 'red', .055, 2)


@prop('P_prop_pot_b', ['K_pot_b'], (-.33, .33, -.3, .3, .96))
def _(g):
    with lean(g, .6, 5):
        c = props.pot(g, 0, 0, 0, .21, .46, 'terracotta')
        props.shrub(g, c, .27, 'leaf3', 'mid', 5, 5)
        props.flowers(g, add(c, (0, 0, .18)), (.24, .22, .24), 7, 'pink', .065, 5)


@prop('P_prop_pot_c', ['K_pot_teneke_a', 'K_pot_teneke_b'], (-.22, .22, -.22, .22, .64))
def _(g):   # olive-oil tin with geraniums
    with lean(g, .55, 5):
        c = props.tin(g, 0, 0, 0, .28, .34, 'blue', yaw=.15)
        props.shrub(g, c, .15, 'leaf0', 'light', 7, 3)
        props.umbels(g, add(c, (0, 0, .09)), (.14, .14, .15), 4, 'red', .048, 7)


@prop('P_prop_pot_d', ['K_pot_snake'], (-.25, .25, -.25, .25, 1.3))
def _(g):
    with lean(g, .6, 6):
        c = props.pot(g, 0, 0, 0, .2, .52, 'teal')
        props.swords(g, c, 11, .8, .08, 0x5E9A52, 3, spread=.3, droop=.07)


def _fruit_tree(g, h, crown, fruit, potcol, r, tone, seed):
    """Small tree in a tub, the pilot's tree() on a budget."""
    with lean(g, .55, 6):
        c = props.pot(g, 0, 0, 0, r, r * 1.6, potcol)
        top = (.04, -.02, h - crown * 1.05)
        g.tube([c, (.03, .01, (c[2] + top[2]) / 2), top], [.05, .042, .032], 5, 'plain', 'wood_mid')
        for i, (dx, dy, dz, q) in enumerate(((0, 0, .34, .78), (.45, -.15, -.02, .66), (-.46, -.08, .04, .64), (.05, .4, -.06, .58))):
            p = add(top, (dx * crown, dy * crown, dz * crown))
            props.tuft(g, p, crown * q, 9, 'leaf0', tone, crown * q * 1.4, seed + i, low=-.6, core=i < 2, k=(.72, 1.15), bend=0)
            rng = props.random.Random(seed * 7 + i)
            for _ in range(2 if fruit else 0):
                t, e = rng.uniform(3.5, 5.9), rng.uniform(-.5, .2)
                props.blob(g, add(p, (math.cos(t) * crown * q * .9, math.sin(t) * crown * q * .9, e * crown * q)), (.055, .055, .066), fruit, 8, 4)


@prop('P_prop_pot_e', ['K_pot_lemon'], (-.49, .49, -.48, .48, 1.98))
def _(g):
    _fruit_tree(g, 1.95, .45, 'yellow', 'terracotta', .26, 'mid', 4)


@prop('P_prop_pot_f', ['K_pot_fig'], (-.59, .59, -.59, .59, 2.09))
def _(g):
    _fruit_tree(g, 2.05, .55, None, 'wood_mid', .34, 'dark', 9)
    for z in (.1, .36):
        g.lathe(0, 0, z, [(.34, 0), (.385, .012), (.385, .05), (.35, .062)], 8, 'plain', 'iron', k=1.4)


@prop('P_prop_pot_g', ['K_pot_hanging'], (-.21, .25, -.64, 0, .05))
def _(g):   # hanging basket: origin = bracket on the wall
    g.box(-.04, .04, -.025, 0, -.25, .04, 'plain', 'iron', skip='b', k=1.3)
    g.tube([(0, 0, 0), (0, -.47, 0)], .016, 4, 'plain', 'iron', k=1.3)
    g.tube([(0, -.02, -.22), (0, -.28, -.01)], .014, 3, 'plain', 'iron', k=1.3)
    y = -.43
    for t in (.5, 2.6, 4.7):
        g.tube([(0, y, -.01), (.15 * math.cos(t), y + .15 * math.sin(t), -.38)], THIN, 3, 'plain', 'iron', k=1.3)
    g.lathe(0, y, -.55, [(0, 0), (.1, .03), (.16, .17), (.175, .18), (.175, .2)], 7, 'plain', 'terracotta', k=1.0)
    with lean(g, .55, 3):
        props.shrub(g, (0, y, -.4), .13, 'leaf0', 'mid', 6, 3)
        for i, (x, l) in enumerate(((-.12, .42), (.07, .58), (.15, .28))):
            g.tube([(x, y - .12, -.37), (x * 1.15, y - .15, -.37 - l)], THIN, 3, 'plain', 0x7A6E48)
            for j in range(2 + i % 2):
                z = -.45 - l * j / 2.6
                card(g, (x * 1.1, y - .16, z), (x, -1, .2), (0, 0, 1), .17, 'leaf1', props.GREENS['mid'], (.85, 1.1), (x, y, z))
        for i in range(4):
            props.petals(g, (-.14 + .09 * i, y - .15, -.33 + .05 * (i % 2)), (0, -1, .7), .06, ('red', 'pink')[i % 2], props.random.Random(i), eye=False)


def _planter(bloom, tones, seed):
    def draw(g):
        col, w, d, h = 'wood_warm', 1.66, .56, .46
        a, b = w / 2, d / 2
        for i in range(3):
            z0, z1 = .05 + (h - .05) * i / 3, .05 + (h - .05) * (i + 1) / 3 - .016
            g.box(-a, a, -b, b, z0, z1, 'plain', col, ch=.012, k=(.88, 1.0, 1.06)[i], skip='td')
        for s in (-1, 1):
            for t in (-1, 1):
                g.box(s * a - s * .06, s * a + s * .025, t * b - t * .06, t * b + t * .025, 0, h + .025, 'plain', col, ch=.01, k=.84, skip='d')
        g.face([(-a, -b, h - .05), (a, -b, h - .05), (a, b, h - .05), (-a, b, h - .05)], 'plain', 0x4A342C, nrm=(0, 0, 1))
        with lean(g, .6, 4):
            for i, x in enumerate((-.54, -.18, .18, .54)):
                c = (x, .02 * (-1) ** i, h + .1)
                props.tuft(g, c, (.23, .2, .24 + .05 * (i % 2)), 7, 'leaf3' if i % 2 else 'leaf0', tones[i % len(tones)], .42, seed + i, bend=0)
                for j in range(2):
                    props.petals(g, add(c, (-.1 + .2 * j, -.2, .12 + .07 * ((i + j) % 2))), (0, -1, .7), .075, bloom,
                                 props.random.Random(seed + i * 2 + j), eye=False)
    return draw


prop('P_prop_planter_a', ['K_planter'], (-.95, .95, -.45, .45, 1.1))(_planter('red', ('mid', 'light'), 3))
prop('P_prop_planter_b', ['K_planter'], (-.95, .95, -.45, .45, 1.1))(_planter('yellow', ('dark', 'mid', 'light'), 11))


@prop('P_prop_bucket', ['K_bucket_flowers'], (-.28, .28, -.28, .28, .85))
def _(g):
    with lean(g, .55, 5):
        props.bucket(g, 0, 0, 0, .19, .36, 'pipe')
        props.shrub(g, (0, 0, .34), .17, 'leaf0', 'mid', 3, 4)
        for i, col in enumerate(('red', 'offwhite', 'yellow', 0xC85AA0, 'pink', 'orange')):
            t, q = i * 2.39996, .06 + .025 * (i % 3)
            p = (math.cos(t) * q * 1.6, math.sin(t) * q * 1.6, .74 - .1 * q * (i % 2) * 8 / 3)
            g.tube([(0, 0, .3), p], THIN, 3, 'plain', props.LEAVES['light'])
            props.blob(g, p, (.065, .065, .05), col, 7, 4)


# ---- street furniture --------------------------------------------------------------------------------------------------
@prop('P_prop_bin', ['K_trash'], (-.45, .45, -.48, .48, 1.03))
def _(g):
    with coarse(8), lean(g, .6, 3):
        props.bin(g)


@prop('P_prop_elecbox', ['K_elecbox'], (-.65, .65, -.4, .4, 1.22))
def _(g):
    props.elecbox(g)


def _scooter(col, box):
    def draw(g):
        with coarse(6), lean(g, .36, 3, flat=True):
            props.scooter(g, col, box)
    return draw


prop('P_prop_scooter_a', ['K_scooter_blue', 'K_scooter_green_dark', 'K_scooter_box'], (-1.0, 1.0, -.46, .34, 1.14))(_scooter(0xA5D6BC, 0xC9473C))
prop('P_prop_scooter_b', ['K_scooter_mustard', 'K_scooter_white'], (-1.0, 1.0, -.46, .34, 1.14))(_scooter(0xF0DDB4, None))


@prop('P_prop_lamp', ['K_lamp_street'], far=True)
def _(g):   # the pilot's post: its lantern hangs where the city's did, at (0, -.95, 4.75)
    props.lamp(g)
    if g.detail:   # a finial on the post; it also keeps the game's averaged lens point where the old lamp had it
        g.lathe(0, 0, 4.66, [(.045, 0), (.072, .06), (0, .18)], 8, 'plain', props.LAMP, k=1.4)


@prop('P_prop_bench', ['K_bench'], (-1.05, 1.05, -.45, .45, .89))
def _(g):
    iron = 0x3E4A48
    for x in (-.82, .82):
        g.box(x - .03, x + .03, -.27, -.19, 0, .42, 'plain', iron, skip='d', k=1.3)
        g.box(x - .03, x + .03, .17, .25, 0, .42, 'plain', iron, skip='d', k=1.2)
        g.box(x - .032, x + .032, -.29, .27, .39, .435, 'plain', iron, k=1.35)
        g.tube([(x, .22, .4), (x, .27, .66), (x, .33, .86)], .028, 4, 'plain', iron, caps=True, k=1.25)
        g.tube([(x, -.24, .43), (x, -.24, .63), (x, .27, .66)], .022, 4, 'plain', iron, k=1.4)
    for i, y in enumerate((-.26, -.1, .06)):
        g.box(-.96, .96, y, y + .13, .435, .485, 'wood', 'wood_warm', ch=.012, k=(1.08, .98, 1.03)[i])
    for i, (z, y) in enumerate(((.55, .225), (.72, .26))):
        g.box(-.96, .96, y, y + .05, z, z + .13, 'wood', 'wood_warm', k=(1.0, 1.08)[i])


def _crate(g, fill, col='wood_warm'):
    bar = props.bar
    props.bar = lambda *a, **kw: None   # the loaves' scores: thickened to 25 mm they read as sugar cubes
    try:
        with lean(g, 1.0, 4):
            props.crate(g, 0, 0, 0, .7, .48, .27, col, fill, seed=2)
    finally:
        props.bar = bar


for _n, _fill, _old in (('a', 'orange', ['K_crate_orange', 'K_crate_red']), ('b', 'bread', ['K_crate_green'])):
    prop(f'P_prop_crate_{_n}', _old, (-.45, .45, -.32, .32, .34))(lambda g, fill=_fill: _crate(g, fill))


@prop('P_prop_crate_c', ['K_crate_stack'], (-.45, 1.05, -.3, .3, 1.07))
def _(g):   # crates of bottles, two high and one beside them
    for x, z, col, full in ((0, 0, 'red', False), (.02, .33, 'teal', True), (.62, 0, 'blue', True)):
        g.box(x - .26, x + .26, -.2, .2, z, z + .3, 'plain', col, ch=.02, skip='t' + 'd' * (z == 0))
        for dx in (-.11, .11):
            g.box(x + dx - .065, x + dx + .065, -.218, -.2, z + .17, z + .23, 'plain', 'iron', skip='b')
        g.face([(x - .24, -.18, z + .27), (x + .24, -.18, z + .27), (x + .24, .18, z + .27), (x - .24, .18, z + .27)], 'plain', 'iron', nrm=(0, 0, 1))
        for i in range(3 if full else 0):
            for j in range(2):
                p = (x - .15 + .15 * i, -.08 + .16 * j, z + .27)
                g.lathe(*p, [(.05, 0), (.048, .11), (.021, .18), (0, .23)], 4, 'plain', (0x3F7F48, 0x9A5A28)[(i + j) % 2], k=1.15)


@prop('P_prop_crate_d', ['K_crate_stand'], (-1.15, 1.15, -.5, .5, 1.0))
def _(g):   # greengrocer's sloping stand
    g.box(-.93, .93, -.33, .39, 0, .44, 'plain', 'teal', skip='d', k=1.0)
    for x in (-.62, -.31, 0, .31, .62):
        g.box(x - .014, x + .014, -.35, -.33, .02, .42, 'plain', 'teal', skip='bd', k=.75)
    with lean(g, .5, 3, flat=True):
        for tier, row in enumerate((('orange', 'tomato'), ('lemon', 'orange'))):
            for i, fill in enumerate(row):
                props.crate(g, -.465 + .93 * i, -.13 + .34 * tier, .45 + .22 * tier, .9, .34, .15, 'wood_warm', fill, tip=.3, seed=tier * 7 + i)


@prop('P_prop_bollard', ['K_bollard'], (-.18, .18, -.18, .18, .87))
def _(g):
    col = props.LAMP
    g.lathe(0, 0, 0, [(.13, 0), (.13, .06), (.085, .1), (.068, .62), (.09, .64), (.09, .68), (.06, .7), (.062, .73), (.095, .78), (.07, .85), (0, .88)],
            8, 'plain', col, k=1.15)
    g.lathe(0, 0, .5, [(.076, 0), (.088, .012), (.086, .055), (.072, .067)], 8, 'plain', 'mustard')


def _stool(g, x, y, yaw, h=.36, seat=0xC9A25E):
    """props.stool with a plain woven top (its stacked weave is too thin a relief to hold at distance)."""
    with at(g, x, y, 0, yaw):
        q = .15
        for sx in (-1, 1):
            for sy in (-1, 1):
                props.bar(g, (sx * (q + .025), sy * (q + .025), 0), (sx * (q - .015), sy * (q - .015), h), .036, .036, 'wood_warm', 'plain', up=(1, 0, 0), k=.85)
            props.bar(g, (sx * q, -q, h * .45), (sx * q, q, h * .45), .028, .028, 'wood_warm', 'plain', k=.8)
        g.box(-.17, .17, -.17, .17, h - .04, h + .01, 'plain', seat, ch=.014)
        g.box(-.095, .095, -.095, .095, h + .01, h + .028, 'plain', seat, skip='d', k=1.14)


@prop('P_prop_stool', ['K_stool'], (-.26, .26, -.26, .26, .43))
def _(g):
    _stool(g, 0, 0, .25)


def _table(g, h=.54, r=.3, cloth='red'):
    for sx in (-1, 1):
        for sy in (-1, 1):
            props.bar(g, (sx * (r - .03), sy * (r - .03), 0), (sx * (r - .08), sy * (r - .08), h - .04), .04, .04, 'wood_mid', 'plain', up=(1, 0, 0), k=.9)
    g.box(-r, r, -r, r, h - .05, h, 'plain', cloth, ch=.012, skip='t')
    s = 2 * r / 4
    for i in range(4):
        for j in range(4):
            a, b = -r + s * i, -r + s * j
            g.face([(a, b, h), (a + s, b, h), (a + s, b + s, h), (a, b + s, h)], 'plain', cloth if (i + j) % 2 else 'cream', nrm=(0, 0, 1))
    with lean(g, .5, 3):
        for x, y in ((-.13, -.08), (.12, .1)):
            props.teaglass(g, x, y, h + .016, 1.5)
        props.blob(g, (.08, -.15, h + .03), (.04, .04, .032), 'offwhite', 8, 4)


@prop('P_prop_teatable', ['K_tea_table'], (-.47, .47, -.43, .43, .73))
def _(g):
    _table(g)


@prop('P_prop_chairs', ['K_chairs_plastic_a', 'K_chairs_plastic_b'], (-.9, .85, -.45, .45, .85))
def _(g):   # a tea-house sit-out: low table and two stools
    _table(g, .5, .27, 'blue')
    _stool(g, -.62, .04, .3)
    _stool(g, .6, -.08, -.5, seat=0xD9B678)


@prop('P_prop_board', ['K_aframe_tea', 'K_aframe_simit'], (-.3, .3, -.35, .35, .59))
def _(g):   # chalk A-board; the painted lines stand well clear of the panel
    for s in (-1, 1):
        t = .3
        with at(g, 0, s * .19, 0, ex=(-s, 0, 0), ey=(0, -s * math.cos(t), -math.sin(t))):
            g.box(-.24, .24, -.012, .016, 0, .6, 'plain', 'wood_warm', ch=.008)
            g.box(-.2, .2, -.03, -.012, .09, .55, 'plain', 0x2F4A48, skip='b')
            for w, z, h, col in ((.26, .45, .06, 'mustard'), (.3, .34, .028, 'cream'), (.2, .26, .028, 'pink'), (.26, .18, .028, 'cream')):
                g.face([(-w / 2, -.046, z), (w / 2, -.046, z), (w / 2 - .01, -.046, z + h), (-w / 2 + .01, -.046, z + h)], 'plain', col, nrm=(0, -1, 0))


@prop('P_prop_tup', ['K_tup_cart'], (-.75, 1.01, -.45, .45, 1.01))
def _(g):   # the gas man's hand cart
    col = 0x4E6FC4
    box = g.box
    g.box = lambda *a, **kw: box(*a, **{**kw, 'ch': 0.0})
    g.box(-.56, .56, -.31, .31, .31, .37, 'plain', col, ch=.012)
    for s in (-1, 1):
        g.box(-.56, .56, s * .31 - .015, s * .31 + .015, .5, .54, 'plain', col, ch=.008, k=1.15)
        for x in (-.54, .54):
            g.box(x - .015, x + .015, s * .31 - .015, s * .31 + .015, .37, .5, 'plain', col, skip='td', k=.9)
        g.tube([(.54, s * .27, .34), (.78, s * .27, .6), (.98, s * .27, .9)], .022, 4, 'plain', col, caps=True, k=1.1)
    g.tube([(.5, 0, .32), (.56, 0, 0)], .025, 4, 'plain', col, k=.8)
    with lean(g, .45, 3):
        for s in (-1, 1):
            props.wheel(g, (-.32, s * .38, .23), .23, spokes=5, tube=.045, axle=(0, 1, 0), n=20)
        for i, x in enumerate((-.34, .02, .37)):
            props.gas(g, x, (.04, -.05, .03)[i], .37, (0x5B86C4, 0x7D93A8, 0xC9473C)[i], .15, 1.05)
    g.box = box


@prop('P_prop_simit', ['K_simit_cart'], (-.95, 1.09, -.6, .6, 2.32))
def _(g):   # the red glass-sided cart, on the pilot's cart proportions
    red, cream, z = 'red', 0xF3E4C4, .93
    box = g.box
    g.box = lambda *a, **kw: box(*a, **{**kw, 'ch': 0.0})
    g.box(-.62, .62, -.34, .34, .46, .89, 'plain', red, ch=.022, skip='d')
    g.box(-.68, .68, -.4, .4, .89, z, 'plain', cream, ch=.012)
    for s in (-1, 1):
        for x in (-.59, 0, .59):
            g.box(x - .026, x + .026, s * .34, s * .358, .48, .89, 'plain', cream, skip='f' if s > 0 else 'b')
        for x in (-.295, .295):
            disc(g, (x, s * .356, .68), (0, s, 0), .11, 8, 'mustard')
        for t in (-1, 1):   # posts of the glass case and of the roof
            g.box(s * .6 - .022, s * .6 + .022, t * .32 - .022, t * .32 + .022, z, 1.9, 'plain', red, skip='d', k=1.1)
        g.tube([(.6, s * .24, .8), (1.04, s * .24, .93)], .024, 4, 'plain', 'wood_warm', caps=True)
    g.box(-.62, .62, .304, .336, 1.3, 1.335, 'plain', cream, skip='lr')
    for i, (x, y, h) in enumerate(((-.3, -.12, 0), (.04, -.16, .02), (.36, -.08, 0), (-.04, .13, .06))):
        torus(g, (x, y, z + .05 + h), (.12 * (-1) ** i, -.3, 1), .14, .044, 8, 3, 0xC27C36 if i % 2 else 0xD59545)
    for s in (-1, 1):
        with lean(g, .35, 3):
            props.wheel(g, (-.05, s * .46, .33), .33, 'iron', spokes=4, tube=.04, n=24)
    g.tube([(-.05, -.47, .33), (-.05, .47, .33)], .028, 4, 'plain', 'iron')
    g.tube([(-.55, 0, .47), (-.58, 0, 0)], .032, 4, 'plain', 'iron')
    n, ex, ey = 7, .8, .52
    for i in range(n):   # striped pitched roof with a scalloped hem
        x0, x1 = -ex + 2 * ex * i / n, -ex + 2 * ex * (i + 1) / n
        col = red if i % 2 == 0 else cream
        for s in (-1, 1):
            roof = [(x0, 0, 2.28), (x1, 0, 2.28), (x1, s * ey, 1.92), (x0, s * ey, 1.92)]
            hem = [(x0, s * ey, 1.92), (x1, s * ey, 1.92), (x1, s * ey, 1.85), ((x0 + x1) / 2, s * ey, 1.79), (x0, s * ey, 1.85)]
            for pts, nn in ((roof, (0, s * .36, .52)), (hem, (0, s, 0))):
                g.face(pts, 'plain', col, nrm=nn)
                g.face([(a, b - .016 * s, c - .016) for a, b, c in pts], 'plain', col, nrm=tuple(-v for v in nn), k=.62)
    for s in (-1, 1):
        g.face([(s * .78, -.5, 1.92), (s * .78, .5, 1.92), (s * .78, 0, 2.26)], 'plain', red, nrm=(s, 0, 0))
    g.box = box


# ---- trees -------------------------------------------------------------------------------------------------------------
FAR_CARDS, FAR_CORE, FAR_PULL, OUT = 35, 1.7, 1.0, 1


def _outline(cards, c, rx, rz, n):
    """n cards spread over the outside of the crown: each the farthest from those taken, weighted by how far out it is."""
    q = np.array([[(a - b) / r for a, b, r in zip(card_[0], c, (rx, rx, rz))] for card_ in cards])
    out = np.linalg.norm(q, axis=1)
    taken, gap = [int(out.argmax())], np.full(len(q), 9.0)
    while len(taken) < n:
        gap = np.minimum(gap, np.linalg.norm(q - q[taken[-1]], axis=1))
        taken.append(int((gap * out ** OUT).argmax()))
    return [cards[i] for i in taken]


def _leaf_core(g, p, s, tone):
    """A far clump's filling: an eight-sided solid painted with cut-out leaves, so no smooth facets show between the cards."""
    ring = [add(p, (x * s * .5, y * s * .5, 0)) for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1))]
    for z, light in ((.42, .9), (-.42, .68)):
        tip = add(p, (0, 0, z * s))
        for i in range(4):
            a, b = ring[i], ring[(i + 1) % 4]
            out = tuple((u + v + w) / 3 - o for u, v, w, o in zip(a, b, tip, p))
            g.face([a, b, tip], 'leaf0', tone, uv=[(.08, .15), (.92, .15), (.5, .92)], k=light, nrm=out, normals=[norm(out)] * 3)


def _tree(g, height, rx, trunk, r, seed, tone, limbs):
    """Street tree: bare trunk to `trunk`, crown of leaf-card clumps up to `height`, rx wide."""
    rng = props.random.Random(seed)
    bark = 0x8A6A4C
    rz = (height - trunk * .86) / 2
    c = (0, 0, height - rz)
    clumps = [(0, 0, .42, .55)]
    for ring, (n, q, z, size) in enumerate(((limbs, .6, -.34, .48), (limbs, .56, .12, .46))):
        for i in range(n):
            t = TAU * (i + .5 * ring) / n + rng.uniform(-.2, .2)
            clumps.append((math.cos(t) * q, math.sin(t) * q, z + rng.uniform(-.07, .07), size * rng.uniform(.9, 1.08)))
    where = [(c[0] + x * rx, c[1] + y * rx, c[2] + z * rz) for x, y, z, _ in clumps]
    path = [(0, 0, -.02), (0, 0, .16), (.02, 0, trunk * .55), (-.015, .01, trunk), (0, 0, c[2])]
    radii = [r * 1.4, r, r * .88, r * .76, r * .35]
    leaves = []   # per clump: the arguments of every card, so that the far tree takes its cards out of the same crown
    for i, (p, q) in enumerate(zip(where, clumps)):
        s = rx * q[3]
        leaves.append([])
        n = 24 if i else 30
        for j in range(n):
            h = 1 - 2 * (j + .5) / n
            t = j * 2.39996 + rng.uniform(-.3, .3)
            w = math.sqrt(1 - h * h)
            d = (w * math.cos(t), w * math.sin(t), h)
            at_ = add(p, (d[0] * s * .72, d[1] * s * .72, d[2] * s * .6))
            high = max(0, min(1, (at_[2] - (c[2] - rz)) / (2 * rz)))
            kk = (.66 + .5 * high) * rng.uniform(.9, 1.08)
            leaves[i].append((at_, add(d, (rng.uniform(-.3, .3), rng.uniform(-.3, .3), .3)), add((0, 0, 1), d), s * rng.uniform(.66, .9),
                              props.lerp(props.GREENS[tone], (.98, 1.08, .92), high * .6), (kk * .86, kk * 1.14), rng.uniform(-.8, .8)))

    def leaf(at_, nrm, up, size, col, k, turn):
        card(g, at_, nrm, up, size, 'leaf0', col, k, c, turn=turn)

    if not g.detail:   # the same trunk, clumps and outline: the cards that make the outline, larger, over fuller cores
        g.tube(path, [v * 1.15 for v in radii], 3, 'plain', mix(bark, 'wood', .25))
        for p, q in zip(where, clumps):
            _leaf_core(g, p, rx * q[3] * FAR_CORE, props.GREENS[tone])
        for at_, nrm, up, size, col, k, turn in _outline([v for q in leaves for v in q], c, rx, rz, FAR_CARDS):
            leaf(tuple(a + (b - a) * FAR_PULL for a, b in zip(c, at_)), nrm, up, size * 1.3, col, (k[0] * 1.1, k[1] * 1.1), turn)
        return
    g.tube(path, radii, 7, 'wood', bark)
    for i, p in enumerate(where[1:limbs + 1] + where[limbs + 1:][::2]):
        g.tube([(0, 0, trunk * (.9 + .05 * (i % 3))), tuple(a * .5 + b * .5 for a, b in zip(p, (0, 0, trunk + .25))), p], [r * .48, r * .34, r * .14], 4, 'wood', bark, k=.85)
    for i, (p, q) in enumerate(zip(where, clumps)):
        s = rx * q[3]
        props.blob(g, p, (s * .5, s * .5, s * .42), 0x55903C, 6, 3, k=lambda h: .62 + .25 * h)
        for args in leaves[i]:
            leaf(*args)


def _pit(g, a):
    b = a - .09
    if g.detail:
        for s in (-1, 1):
            g.box(-a, a, s * a - s * .09, s * a, 0, .04, 'stone', 'stone', ch=.01, skip='d')
            g.box(s * a - s * .09, s * a, -b, b, 0, .04, 'stone', 'stone', skip='dfb')
    else:   # flat: the kerb as one ring of the same outline
        out, inn = [(-a, -a), (a, -a), (a, a), (-a, a)], [(-b, -b), (b, -b), (b, b), (-b, b)]
        for i in range(4):
            j = (i + 1) % 4
            g.face([(*out[i], .04), (*out[j], .04), (*inn[j], .04), (*inn[i], .04)], 'stone', 'stone', nrm=(0, 0, 1))
    g.face([(-b, -b, .018), (b, -b, .018), (b, b, .018), (-b, b, .018)], 'plain', 0x6A4C38, nrm=(0, 0, 1))


@prop('P_prop_tree_a', ['K_tree'], (-1.95, 1.81, -1.78, 1.96, 5.32), far=True)
def _(g):
    _pit(g, .55)
    _tree(g, 5.1, 1.7, 2.35, .13, 21, 'mid', 3)


@prop('P_prop_tree_b', ['K_tree_park'], (-3.24, 2.8, -2.85, 2.91, 7.55), far=True)
def _(g):
    _tree(g, 7.2, 2.6, 2.9, .2, 33, 'dark', 3)


@prop('P_prop_tree_c', ['K_tree_plane'], (-4.93, 4.7, -5.83, 5.42, 10.15), far=True)
def _(g):
    _tree(g, 9.7, 4.4, 3.6, .33, 45, 'warm', 3)
