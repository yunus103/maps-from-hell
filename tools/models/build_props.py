"""The props of the scrap-to-supercar track: public/models/build/props.glb, one mesh a node, all on the material `kit`
(vertex colours, no texture; partsModel.ts KIT_MAT). Everything is built here in game space (+Z forward, +Y up, metres).
  blender -b --factory-startup --python-exit-code 1 -P tools/models/build_props.py -- [--only node,node] [--out file.glb]
No environment map in the road scene and metalness 0, so the reflections of the metals are painted into the colours from
the normal (CHROME, SATIN), with baked occlusion on top. The ram's head is a signed distance field, meshed, collapsed and pulled
back onto the field; its normals are the field's gradient, so a few hundred triangles still shade round."""
import math
import sys
import types
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/models'))
sys.modules.setdefault('PIL', types.SimpleNamespace(Image=None))  # Blender's Python has none, and no picture is touched here
from pack_lib import Writer  # noqa: E402

BITS = (13, 10, 12, 10, 8)
RAW = Path('C:/PROJECTS/maps-from-hell/assets/raw/build_sets/props')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
OUT = Path(opt('--out', ROOT / 'public/models/build/props.glb'))
ONLY = [s for s in opt('--only', '').split(',') if s]

rng = np.random.default_rng(7)
A = lambda *v: np.array(v, float)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# ---------- colours ----------
def lin(h):
    c = np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255]) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


# What a metal shows by how far its surface looks up (normal's y): the ground, the dark skyline, the bright low sky, the
# blue above. The skyline is wider than a real one: the meshes have no vertices to draw a thin line with.
CHROME = ([-1, -.65, -.34, -.15, 0, .13, .28, .44, .66, 1],
          [(.05, .045, .045), (.13, .115, .11), (.33, .30, .29), (.21, .20, .21), (.075, .08, .095), (.27, .30, .35), (.80, .86, .95), (.86, .93, 1), (.36, .45, .58), (.20, .28, .41)])
SATIN = ([-1, -.5, -.1, .25, .55, 1],
         [(.18, .17, .17), (.27, .26, .27), (.36, .38, .42), (.58, .62, .68), (.86, .92, 1), (.62, .70, .82)])
# name: (colour, ramp or None, how much a surface looking sideways darkens)
MATS = {
    'chrome': (A(.94, .95, .97), CHROME, .45),
    'horn': (A(.30, .30, .315), SATIN, .35),
    'steel': (A(.25, .255, .27), SATIN, .30),
    'alu': (A(.52, .53, .55), SATIN, .35),
    'dark': (A(.075, .075, .08), SATIN, .2),
    'black': (lin(0x232326), None, 0),
    'void': (lin(0x070708), None, 0),
    'brass': (A(.95, .62, .20), CHROME, .35),
    'brassdark': (A(.40, .24, .08), SATIN, .3),
    'red': (lin(0xb3231b), None, 0),
    'rust': (lin(0x6b3a22), None, 0),
    'rubber': (lin(0x19181a), None, 0),
    'concrete': (lin(0x999ea1), None, 0),
    'grit': (lin(0x55544f), None, 0),
    'knot': (lin(0x5e3d22), None, 0),
    'wood': (lin(0xa9865c), None, 0),
    'leather': (lin(0x7a4423), None, 0),
    'thread': (lin(0xd9b98a), None, 0),
    'navy': (lin(0x1b3fa6), None, 0),
    'white': (lin(0xf3f1ea), None, 0),
    'sky': (lin(0x58b4e6), None, 0),
    'pupil': (lin(0x0b0c12), None, 0),
    'stamp': (lin(0x2e1709), None, 0),
}
NAMES = list(MATS)


# ---------- pieces ----------
class Piece:
    """Triangles with a normal, a material and a shade per corner."""

    def __init__(s, P, F, mat, N=None, shade=None, smooth=35):
        s.P, s.F = np.asarray(P, float).reshape(-1, 3), np.asarray(F, int).reshape(-1, 3)
        s.M = np.full(len(s.F), NAMES.index(mat)) if isinstance(mat, str) else np.asarray(mat)
        s.N = corner_normals(s.P, s.F, smooth) if N is None else N
        s.S = np.ones((len(s.F), 3, 3)) if shade is None else shade

    def lit(s, k):
        """Times a shade (faces, corners) or a colour (faces, corners, rgb)."""
        s.S = s.S * (k if np.ndim(k) == 3 else np.asarray(k)[..., None])
        return s

    def at(s, m):
        """Moved by a 4x4 (Matrix) or an offset."""
        m = np.array(m) if len(m) == 4 else np.array(Matrix.Translation(m))
        r = m[:3, :3]
        P = s.P @ r.T + m[:3, 3]
        N = unit(s.N @ np.linalg.inv(r))
        F = s.F
        if np.linalg.det(r) < 0:
            F, N, S = F[:, ::-1], N[:, ::-1], s.S[:, ::-1]
        else:
            S = s.S
        return Piece(P, F, s.M, N, S)


def corner_normals(P, F, smooth):
    """Area-weighted over the faces round a vertex that lie within `smooth` degrees: flats stay flat between bevels."""
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    fn = np.cross(b - a, c - a)
    un = unit(fn)
    key = np.round(P * 2e5).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    round_v = {}
    for i, f in enumerate(F):
        for v in f:
            round_v.setdefault(inv[v], []).append(i)
    lim = math.cos(math.radians(smooth))
    N = np.zeros((len(F), 3, 3))
    for i, f in enumerate(F):
        for k, v in enumerate(f):
            near = np.array(round_v[inv[v]])
            near = near[un[near] @ un[i] > lim]
            N[i, k] = fn[near].sum(0) if len(near) else fn[i]
    return unit(N)


def merge(parts):
    parts = [q for p in parts for q in (merge(p) if isinstance(p, (list, tuple)) else p,)]
    n = np.cumsum([0] + [len(p.P) for p in parts])
    return Piece(np.concatenate([p.P for p in parts]), np.concatenate([p.F + o for p, o in zip(parts, n)]),
                 np.concatenate([p.M for p in parts]), np.concatenate([p.N for p in parts]), np.concatenate([p.S for p in parts]))


FLIP = Matrix.Diagonal((-1, 1, 1, 1))
both = lambda p: [p, p.at(FLIP)]
rot = lambda deg, axis: Matrix.Rotation(math.radians(deg), 4, axis)
tr = lambda *v: Matrix.Translation(v)


def from_bm(bm, mat, smooth=35):
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update()
    P = [v.co[:] for v in bm.verts]
    F = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return Piece(P, F, mat, smooth=smooth)


def box(w, h, d, mat, bevel=.004, seg=1, taper=(1, 1), smooth=50):
    """Bevelled, centred; `taper` scales the +Y end in x and z."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        up = v.co.y > 0
        v.co = (v.co.x * w * (taper[0] if up else 1), v.co.y * h, v.co.z * d * (taper[1] if up else 1))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=seg, profile=.5, affect='EDGES', clamp_overlap=True)
    return from_bm(bm, mat, smooth)


def grid_faces(n, m, closed=True):
    """n rings of m points."""
    F = []
    for i in range(n - 1):
        for j in range(m if closed else m - 1):
            a, b, c, d = i * m + j, i * m + (j + 1) % m, (i + 1) * m + j, (i + 1) * m + (j + 1) % m
            F += [(a, b, c), (b, d, c)]
    return F


def lathe(points, mat, seg=20, axis='z', smooth=35, shade=None):
    """Surface of revolution of [radius, along] points."""
    n = len(points)
    a = np.arange(seg) / seg * 2 * math.pi
    P = np.array([[(r * math.cos(t), r * math.sin(t), h) for t in a] for r, h in points]).reshape(-1, 3)
    F = np.array(grid_faces(n, seg))
    ok = [len({tuple(np.round(P[v], 7)) for v in f}) == 3 for f in F]
    p = Piece(P, F[ok], mat, smooth=smooth)
    if shade is not None:
        p.lit(np.repeat(shade, seg)[p.F])
    return p if axis == 'z' else p.at(rot(90, 'Y') if axis == 'x' else rot(-90, 'X'))


def curve(points, n, tension=.5, bend=0):
    """Catmull-Rom through the points, `n` samples at even arc length, or closer together where it turns."""
    p = np.array(points, float)
    q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(q) - 2):
        for t in np.linspace(0, 1, 24, endpoint=False):
            m0, m1 = (q[i + 1] - q[i - 1]) * tension, (q[i + 2] - q[i]) * tension
            out.append((2 * t**3 - 3 * t**2 + 1) * q[i] + (t**3 - 2 * t**2 + t) * m0 + (3 * t**2 - 2 * t**3) * q[i + 1] + (t**3 - t**2) * m1)
    out = np.array(out + [p[-1]])
    d = np.diff(out, axis=0)
    step = np.linalg.norm(d, axis=1)
    turn = np.arccos(np.clip((unit(d)[1:] * unit(d)[:-1]).sum(1), -1, 1))
    s = np.concatenate([[0], np.cumsum(step / step.sum() + bend * np.concatenate([[0], turn]) / math.pi)])
    return np.stack([np.interp(np.linspace(0, s[-1], n), s, out[:, k]) for k in range(3)], 1)


def sweep(C, section, mat, up=(0, 1, 0), caps=True, smooth=62, shade=None):
    """A tube along the points C. `section(i, t)` gives the ring's (m, 2) points on the frame (side, up) at t 0..1."""
    n = len(C)
    T = unit(np.gradient(C, axis=0))
    u = np.array(up, float)
    rings = []
    for i in range(n):
        u = unit(u - T[i] * (u @ T[i]))
        side = np.cross(u, T[i])
        q = np.asarray(section(i, i / (n - 1)))
        rings.append(C[i] + q[:, :1] * side + q[:, 1:] * u)
    m = len(rings[0])
    P, F = np.concatenate(rings), grid_faces(n, m)
    if caps:
        P = np.concatenate([P, [rings[0].mean(0)], [rings[-1].mean(0)]])
        F += [(n * m, (j + 1) % m, j) for j in range(m)] + [(n * m + 1, (n - 1) * m + j, (n - 1) * m + (j + 1) % m) for j in range(m)]
    p = Piece(P, F, mat, smooth=smooth)
    if shade is not None:
        s = np.repeat(shade, m)
        p.lit(np.concatenate([s, [s[0], s[-1]]] if caps else [s])[p.F])
    return p


def circle(r, m=10, ry=None, power=2.0):
    a = np.arange(m) / m * 2 * math.pi
    c, s = np.cos(a), np.sin(a)
    k = 2 / power
    return np.stack([r * np.sign(c) * abs(c) ** k, (ry or r) * np.sign(s) * abs(s) ** k], 1)


def pipe(points, r, mat, n=16, sides=10, bend=.5, **kw):
    ring = circle(r, sides)
    return sweep(curve(points, n, bend=bend) if len(points) > 2 else np.linspace(*points, n), lambda i, t: ring, mat, **kw)


def bolt(at, r=.011, h=.007, axis='z', mat='steel', dome=False):
    if dome:
        p = lathe([(r, 0), (r * .94, h * .45), (r * .6, h * .85), (0, h)], mat, 8, smooth=80)
    else:
        p = lathe([(r, 0), (r, h * .75), (r * .8, h), (0, h)], mat, 6, smooth=20)
    turn = {'z': Matrix(), 'x': rot(90, 'Y'), '-x': rot(-90, 'Y'), 'y': rot(-90, 'X')}[axis]
    return p.at(tr(*at) @ turn)


# ---------- the ram's head ----------
def smin(a, b, k):
    h = np.maximum(k - abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def smax(a, b, k):
    return -smin(-a, -b, k)


def ell(p, c, r, m=None):
    q = p - c
    if m is not None:
        q = q @ m  # columns of m: the ellipsoid's axes
    k0, k1 = np.linalg.norm(q / r, axis=1), np.linalg.norm(q / np.square(r), axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def cone(p, a, b, ra, rb):
    """Capsule with a radius for each end."""
    a, b = np.array(a, float), np.array(b, float)
    h = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - a - h[:, None] * (b - a), axis=1) - (ra + (rb - ra) * h)


def head_field(p):
    p = np.stack([abs(p[:, 0]), p[:, 1], p[:, 2]], 1)
    d = ell(p, A(0, .115, .098), A(.066, .070, .066))                                   # skull
    d = smin(d, cone(p, (0, .100, .128), (0, .020, .176), .044, .039), .03)               # forehead to nose bridge: convex
    d = smin(d, cone(p, (0, .020, .176), (0, -.085, .203), .039, .031), .02)
    d = smin(d, ell(p, A(0, -.122, .206), A(.045, .036, .036)), .03)                      # muzzle
    d = smin(d, cone(p, (.012, .040, .092), (.006, -.125, .178), .046, .024), .03)        # jaw
    d = smin(d, ell(p, A(.040, .028, .118), A(.030, .050, .040)), .02)                    # cheek
    d = smin(d, cone(p, (.026, .058, .186), (.066, .078, .134), .0085, .0125), .012)      # brow, frowning
    d = smin(d, cone(p, (.054, .030, .142), (.030, -.045, .190), .010, .006), .014)       # cheekbone, running down
    d = smax(d, -ell(p, A(.060, .046, .160), A(.020, .012, .020)), .008)                  # eye socket
    d = smax(d, -cone(p, (.036, .012, .178), (.028, -.070, .216), .005, .007), .012)      # hollow beside the nose bone
    d = smax(d, -cone(p, (.010, -.128, .244), (.030, -.106, .226), .0050, .0075), .006)   # nostril
    d = smax(d, -cone(p, (0, -.146, .248), (.050, -.132, .182), .0036, .0046), .005)      # mouth
    d = smax(d, -cone(p, (0, -.112, .246), (0, -.142, .246), .0022, .0022), .005)         # the split of the lip
    return d


def field_mesh(field, lo, hi, step, tris):
    """Marched on a grid, collapsed to `tris` triangles, put back on the surface, with the field's own normals."""
    import openvdb
    ax = [np.arange(l, h, step) for l, h in zip(lo, hi)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    D = field(G).reshape([len(a) for a in ax]).astype(np.float32)
    g = openvdb.FloatGrid(background=1.0)
    g.copyFromArray(np.clip(D, -1, 1))
    P, Q = g.convertToQuads(isovalue=0.0)
    P = P * step + np.array(lo)
    me = bpy.data.meshes.new('f')
    me.from_pydata(P.tolist(), [], Q.tolist())
    ob = bpy.data.objects.new('f', me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new('t', 'TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=m.name)
    m = ob.modifiers.new('d', 'DECIMATE')
    m.ratio, m.use_symmetry, m.symmetry_axis = tris / len(ob.data.polygons), True, 'X'
    bpy.ops.object.modifier_apply(modifier=m.name)
    me = ob.data
    P = np.array([v.co[:] for v in me.vertices])
    F = np.array([p.vertices[:] for p in me.polygons])
    bpy.data.objects.remove(ob)

    def grad(p, e=6e-4):
        return np.stack([field(p + e * A(*k)) - field(p - e * A(*k)) for k in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], 1) / (2 * e)
    for _ in range(3):
        n = grad(P)
        P = P - np.clip(field(P), -step, step)[:, None] * unit(n) * .8
    n = unit(grad(P))
    a, b, c = (P[F[:, k]] for k in range(3))
    fn = np.cross(b - a, c - a)
    if (fn * n[F].mean(1)).sum() < 0:
        F, fn = F[:, ::-1], -fn
    N = n[F]
    # A corner whose field normal turns away from its triangle would shade black: take the triangle's there.
    bad = (N * unit(fn)[:, None]).sum(2) < .15
    N[bad] = np.broadcast_to(unit(fn)[:, None], N.shape)[bad]
    return P, F, N


def ram_head(tris):
    P, F, N = field_mesh(head_field, (-.09, -.18, .0), (.09, .20, .27), .0024, tris)
    keep = P[F].mean(1)[:, 2] > .034  # the flat back sits in the mount
    F, N = F[keep], N[keep]
    eye = lathe([(0, .012), (.0085, .0085), (.012, 0)], 'void', 10 if tris > 1000 else 6, smooth=80)
    return merge([Piece(P, F, 'chrome', N), both(eye.at(tr(.0500, .0475, .1445) @ rot(42, 'Y')))])


def ear(rings, sides):
    """A leaf rolled into a scoop, its hollow to the front, hanging out from under the horn."""
    C = curve([(.044, .014, .116), (.074, .008, .135), (.107, -.010, .146), (.142, -.040, .142)], rings)
    a = np.linspace(-1, 1, sides)

    def leaf(i, t):
        w = .0245 * math.sin(math.pi * (.16 + .80 * t) ** .9) + .001
        front = np.stack([w * a, .010 * a * a * (1 - t * .5) - .002], 1)
        back = np.stack([w * 1.12 * a, .010 * a * a - .0085 * (1 - a * a) - .004], 1)
        return np.concatenate([front, back[::-1]])[::-1]
    p = sweep(C, leaf, 'chrome', up=(0, 0, 1), smooth=70)
    hollow = (p.F % (2 * sides) >= sides).all(1) & (p.F < rings * 2 * sides).all(1)
    p.S[hollow] = .5
    return p


def horn(ridges, sides, turns=1.19, rough=.17):
    """The left horn (+x): from the top of the skull out, down, in to the cheek and up again, towards the viewer.
    Growth ridges, closer together towards the tip: each swells slowly and drops at once, so two rings a ridge."""
    k = np.arange(ridges + 1) / ridges
    k = 1 - (1 - k) ** 1.05
    t = np.sort(np.concatenate([k, k[1:-1] - .17 * np.diff(k)[:-1]]))
    n = len(t)
    high = np.arange(n) % 2 == 1  # the lip of a ridge
    high[-1] = False
    th = np.radians(154 - 360 * turns * t)
    R = .101 * np.exp(-1.22 * t)
    a = math.radians(24)
    u, v = A(math.cos(a), 0, -math.sin(a)), A(math.sin(a), 0, math.cos(a))
    C = A(.120, .092, .104) + (R * np.cos(th))[:, None] * u + (R * np.sin(th))[:, None] * A(0, 1, 0) + (-.014 + .062 * t**1.2)[:, None] * v
    r = (.0415 * (1 - t) ** .72 + .003) * np.where(high, 1 + rough * .5, 1 - rough * .5)
    ring = circle(1, sides)
    p = sweep(C, lambda i, _: ring * r[i], 'horn', up=tuple(v))
    # Round about, but every ridge in its own light.
    m, T = sides, unit(np.gradient(C, axis=0))
    out = unit(p.P[:n * m].reshape(n, m, 3) - C[:, None])
    step = np.linalg.norm(np.diff(C, axis=0), axis=1)
    slope = np.clip(np.diff(r) / step, -1.4, 1.4)
    for i in range(n - 1):
        f = slice(i * m * 2, (i + 1) * m * 2)
        idx = p.F[f]
        p.N[f] = unit(out.reshape(-1, 3)[idx] - T[idx // m] * slope[i])
        lip, foot = (1.35, .62) if i % 2 == 0 else (1.0, .42)
        p.S[f] = np.where(idx // m == (i + 1 if i % 2 == 0 else i), lip, foot)[..., None]
    return p


# ---------- Koçbaşı ----------
def ram(level):
    """The bar. level 0: the full one, 1: for the road on a phone."""
    lite = level > 0
    q = lambda a, b: b if lite else a
    parts = [ram_head(q(1420, 300)), both(horn(q(21, 9), q(9, 6))), both(ear(q(7, 3), q(5, 3)))]
    # main bar: follows the bumper and turns back into it at the ends
    bow = lambda x: .092 - .07 * (abs(x) / .6) ** 2.4
    # rings close to the bands and straps on both sides, or their contact shadow would smear along the bar
    straight = np.array([(x, -.026, bow(x)) for x in q((.10, .152, .198, .262, .318, .42, .525, .575), (.10, .150, .200, .38, .56))])
    turned = np.radians(np.linspace(16.3, 90, q(6, 4)))
    corner = np.stack([.603 + .065 * np.sin(turned), 0 * turned - .026, bow(.6212) - .0624 + .065 * np.cos(turned)], 1)
    corner = np.concatenate([corner, [(.668, -.026, -.27)]])
    half = np.concatenate([straight, corner])
    ring = circle(.029, q(10, 7), .040, 2.6)
    parts.append(sweep(np.concatenate([half[::-1] * A(-1, 1, 1), half]), lambda i, t: ring, 'steel'))
    turn = lambda x: math.degrees(math.atan2(.07 * 2.4 * (x / .6) ** 1.4 / .6, 1))
    for x in q((.175, .55), (.175,)):
        band = lathe([(.0385, -.017), (.0425, -.013), (.0425, .013), (.0385, .017)], 'chrome', q(12, 8), 'x', smooth=50).at(Matrix.Diagonal((1, 1.10, .84, 1)))
        parts += both(band.at(tr(x, -.026, bow(x)) @ rot(turn(x), 'Y')))
    # lower bar, bent up into the main one
    low = [(.09, -.142, bow(0)), (.42, -.139, bow(.42) + .003), (.50, -.118, bow(.5) + .003), (.53, -.03, bow(.53))]
    parts.append(pipe([(-x, y, z) for x, y, z in low[::-1]] + low, .0165, 'steel', q(19, 11), q(7, 5), up=(0, 0, 1)))
    # straps over both bars, and arms from them back into the bumper
    if not lite:
        strap = curve([(0, .020, -.030), (0, .021, .0), (0, .004, .034), (0, -.026, .037), (0, -.075, .028), (0, -.116, .024), (0, -.136, .008), (0, -.137, -.02)], 13)
        parts += both(sweep(strap, lambda i, t: np.array([(-.021, -.0045), (.021, -.0045), (.021, .0025), (.0185, .0045), (-.0185, .0045), (-.021, .0025)]), 'dark', up=(0, 0, 1), smooth=30).at((.29, 0, bow(.29))))
        parts += [both(bolt((.29, y, bow(.29) + z), .0105, .008)) for y, z in ((-.070, .034), (-.098, .031))]
    parts += both(box(.036, .085, .19, 'dark', q(.005, 0)).at(tr(.29, -.075, bow(.29) - .115)))
    parts.append(box(.115, .15, .07, 'dark', q(.012, 0)).at(tr(0, .010, .070)))  # what the head is bolted to
    return merge(parts)


def ram_moto():
    s = Matrix.Scale(.56, 4)
    head = merge([ram_head(560), both(horn(11, 6)), both(ear(5, 3))]).at(tr(0, .012, -.004) @ s)
    xs = np.linspace(-.17, .17, 9)
    bow = lambda x: .036 - .030 * (abs(x) / .18) ** 2.2
    parts = [head, sweep(np.stack([xs, 0 * xs - .014, bow(xs)], 1), lambda i, t: circle(.0135, 8), 'steel')]
    cap = lathe([(.0135, -.008), (.0185, -.006), (.0185, .004), (.012, .010), (0, .012)], 'chrome', 8, 'x', smooth=50)
    parts += both(cap.at((.17, -.014, bow(.17))))
    parts.append(pipe([(-.135, -.016, bow(.135)), (-.12, -.062, bow(.12)), (-.05, -.074, .034), (.05, -.074, .034), (.12, -.062, bow(.12)), (.135, -.016, bow(.135))], .0085, 'steel', 13, 6, up=(0, 0, 1)))
    parts += both(box(.009, .075, .085, 'dark', 0).at(tr(.075, -.042, -.004)))
    return merge(parts)


# ---------- the yard's and the workshop's props ----------
def slab(xs, ys, zs, solid, mat):
    """The skin of the solid cells of a grid: `solid(x, y, z)` is asked at each cell's middle."""
    axes = [np.asarray(a, float) for a in (xs, ys, zs)]
    n = [len(a) - 1 for a in axes]
    mids = [(a[1:] + a[:-1]) / 2 for a in axes]
    cell = np.zeros([k + 2 for k in n], bool)
    for i in np.ndindex(*n):
        cell[i[0] + 1, i[1] + 1, i[2] + 1] = solid(*(m[k] for m, k in zip(mids, i)))
    bm, verts = bmesh.new(), {}
    for i in np.ndindex(*n):
        for ax in range(3):
            for d in (0, 1):
                c = [k + 1 for k in i]
                if not cell[tuple(c)]:
                    continue
                c[ax] += 1 if d else -1
                if cell[tuple(c)]:
                    continue
                u, v = (ax + 1) % 3, (ax + 2) % 3
                loop = []
                for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))[::1 if d else -1]:
                    k = list(i)
                    k[ax] += d
                    k[u] += a
                    k[v] += b
                    k = tuple(k)
                    if k not in verts:
                        verts[k] = bm.verts.new([axes[j][k[j]] for j in range(3)])
                    loop.append(verts[k])
                bm.faces.new(loop)
    return bm


def clip(bm, co, no):
    """Cuts away what lies past a plane and closes the cut."""
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, clear_outer=True, dist=1e-6)
    edges = [g for g in r['geom_cut'] if isinstance(g, bmesh.types.BMEdge) and g.is_valid and g.is_boundary]
    if edges:
        bmesh.ops.holes_fill(bm, edges=edges, sides=0)


def mottle(p, amount, scale, squeeze=(1, 1, 1), seed=0.):
    """Uneven shade: soft noise over the surface."""
    q = p.P * scale * np.array(squeeze) + seed
    s = np.array([noise.noise(Vector(v)) + .5 * noise.noise(Vector(v * 2.3 + 7)) for v in q])
    return p.lit((1 + amount * s)[p.F])


def block():
    """A briket: 39 x 19 x 19 cm, its two chambers along z; origin under its middle."""
    W, H, D = .195, .19, .095
    xs = [-W, -.162, -.115, -.066, -.018, .018, .066, .115, .162, W]
    ys = [0, .034, .075, .115, .156, H]
    bm = slab(xs, ys, [-D, -.045, .005, .05, D], lambda x, y, z: not (.018 < abs(x) < .162 and .034 < y < .156), 'concrete')
    c = lambda: rng.uniform(-1, 1)
    for a, b in ((0, 1), (0, 2), (1, 2)):  # the long edges, each worn off at its own slant
        for i in (-1, 1):
            for j in (-1, 1):
                no, co = np.zeros(3), A(0, H / 2, 0)
                no[a], no[b] = i, j
                no[3 - a - b] = .05 * c()
                half = (W, H / 2, D)
                co[a] += i * (half[a] - rng.uniform(.0022, .0060))
                co[b] += j * half[b]
                clip(bm, co, no)
    for x, y, z, d in ((1, 1, 1, .021), (-1, 1, -1, .024), (-1, 0, 1, .018), (1, 0, -1, .015), (1, 1, -1, .010), (-1, 1, 1, .009)):  # broken corners, two breaks each
        for k in (1, .8):
            no = unit(A(x * (1 + .75 * c()), (y * 2 - 1) * (1 + .75 * c()), z * (1 + .75 * c())))
            clip(bm, A(x * W, y * H, z * D) - no * d * k, no)
    p = mottle(mottle(from_bm(bm, 'concrete', 25), .26, 9), .30, 45, seed=3)
    return merge([p, pits(p, 220, .0016, .0055)])


def pits(p, n, small, big, dark='grit', pale='concrete', on=None):
    """Little dark holes and a few pale stones on the skin of a piece, what makes concrete read as concrete; on the faces
    of material `on` only, chipped paint."""
    a, b, c = (p.P[p.F[:, k]] for k in range(3))
    fn = np.cross(b - a, c - a)
    area = np.linalg.norm(fn, axis=1) + 1e-12
    share = area if on is None else area * (p.M == NAMES.index(on))
    out, tree = [], BVHTree.FromPolygons(p.P.tolist(), p.F.tolist())
    for f in rng.choice(len(p.F), n, p=share / share.sum()):
        u, v = sorted(rng.random(2))
        n0 = fn[f] / area[f]
        s = unit(np.cross(n0, A(.3, 1, .2)))
        r = rng.uniform(small, big) * (.6 + .4 * rng.random(4))
        turn = rng.uniform(0, 1.5) + np.arange(4) * math.pi / 2
        at = a[f] * u + b[f] * (v - u) + c[f] * (1 - v) + n0 * .0004
        q = at + (r * np.cos(turn))[:, None] * s + (r * np.sin(turn))[:, None] * np.cross(n0, s) * .8
        if max(tree.find_nearest(Vector(v))[3] for v in q) > .0008:
            continue  # hangs over an edge
        light = rng.random() < .22
        out.append(Piece(q, [(0, 1, 2), (0, 2, 3)], pale if light else dark, np.broadcast_to(n0, (2, 3, 3)).copy(), np.full((2, 3, 3), 1.35 if light else 1)))
    return merge(out)


def plank():
    """A worn board, 48 x 4.5 x 20 cm, along x; origin under its middle."""
    L, H, D = .24, .045, .10
    zs = np.array([-1, -.84, -.77, -.625, -.595, -.47, -.42, -.20, -.13, .02, .06, .215, .24, .41, .49, .67, .71, .86, 1]) * D
    split = lambda x, y, z: not ((-.0625 < z < -.0595 and x > .10) or (.0215 < z < .024 and x < -.05 and y > .02))
    bm = slab(np.linspace(-L, L, 8), [0, .022, H], zs, split, 'wood')
    for i in (-1, 1):
        for j in (0, 1):
            clip(bm, A(0, j * H, i * (D - .004)), (.012 * i, j * 2 - 1, i))
            clip(bm, A(i * (L - .003), j * H, 0), (i, (j * 2 - 1) * 1.1, .02))
    clip(bm, A(L, H, D) - .012, unit(A(1, .8, 1.2)))
    p = from_bm(bm, 'wood', 25)
    p.P[:, 1] += .0035 * (p.P[:, 0] / L) ** 2 + .0012 * np.sin(p.P[:, 2] * 40)  # warped
    p.P[:, 1] -= p.P[:, 1].min()
    p.N = corner_normals(p.P, p.F, 25)
    p = mottle(mottle(p, .45, 1, (2.5, 30, 62)), .25, 14, seed=5)
    mid = p.P[p.F].mean(1)
    end = np.searchsorted([-L + .004, L - .004], mid[:, 0]) != 1
    lane = np.searchsorted(zs, mid[:, 2]) + 40 * ((mid[:, 1] < H / 2) & ~end)
    p.S *= rng.uniform(.70, 1.12, 80)[lane][:, None, None]  # the grain: every lane of the board its own shade, hard edged
    p.S[end] *= .66
    knots = [lathe([(.016, 0), (.010, .0008), (0, .0008)], 'knot', 9, 'y', shade=np.array([1.5, .9, .7])).at(tr(x, H + .0008, z) @ Matrix.Diagonal((1.7, 1, 1, 1))) for x, z in ((.06, .042), (-.12, -.058))]
    nails = [bolt((x, H + .006, z), .005, .002, 'y', 'rust', True) for x, z in ((-.19, .05), (-.185, -.045), (.18, .02))]
    return merge([p, nails, knots])


def jack():
    """A trolley jack, half raised: the saddle's top 27 cm above the origin, the rest behind it (-z), the handle's end up."""
    parts = []
    # side plates: outline in (z, y)
    line = [(.035, .022), (.050, .045), (.035, .070), (-.10, .082), (-.30, .128), (-.44, .132), (-.475, .110), (-.475, .050), (-.44, .030), (-.10, .022)]

    def plate(t, mat='red'):
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new((0, y, z)) for z, y in line])
        r = bmesh.ops.extrude_face_region(bm, geom=[f])
        for v in r['geom']:
            if isinstance(v, bmesh.types.BMVert):
                v.co.x += t
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.0022, segments=1, affect='EDGES', clamp_overlap=True)
        return from_bm(bm, mat, 40)
    parts += both(plate(.011).at((.075, 0, 0)))
    for x, y, z in ((.086, .050, -.40), (.086, .092, -.40), (.086, .060, -.17)):
        parts += both(bolt((x, y, z), .012, .007, 'x'))
    parts.append(pipe([(-.076, .105, -.32), (.076, .105, -.32)], .011, 'steel', 2, 8))
    parts.append(pipe([(-.076, .042, -.455), (.076, .042, -.455)], .012, 'steel', 2, 8))
    # wheels: iron rollers in front, castors behind
    roller = lathe([(.010, -.021), (.034, -.021), (.038, -.017), (.038, .017), (.034, .021), (.010, .021)], 'dark', 12, 'x')
    parts += both(roller.at((.108, .038, .012)))
    parts.append(pipe([(-.135, .038, .012), (.135, .038, .012)], .010, 'steel', 2, 8))
    castor = lathe([(0, -.012), (.021, -.012), (.026, -.007), (.026, .007), (.021, .012), (0, .012)], 'rubber', 10, 'x')
    parts += both(castor.at((.108, .026, -.47)))
    parts += both(box(.044, .008, .060, 'steel', .002).at((.108, .056, -.462)))
    # lifting arm: two cheeks and a back, from the rear pivot up to the saddle
    lift = math.degrees(math.atan2(.125, .32))
    arm = lambda x, w, h, d, z, y=0: box(w, h, d, 'red', .003).at(tr(0, .105, -.32) @ rot(-lift, 'X') @ tr(x, y, z))
    parts += both(arm(.040, .010, .058, .33, .155))
    parts.append(arm(0, .078, .009, .27, .165, .026))
    parts.append(pipe([(-.052, .225, -.008), (.052, .225, -.008)], .012, 'steel', 2, 8))
    parts.append(lathe([(.0, .0), (.020, .0), (.020, .018), (.043, .026), (.047, .032), (.047, .046), (.040, .046), (.037, .037)], 'steel', 12, 'y').at((0, .222, 0)))
    parts.append(lathe([(.038, .040), (0, .041)], 'rubber', 12, 'y').at((0, .222, 0)))
    # hydraulics
    parts.append(pipe([(0, .078, -.40), (0, .080, -.22)], .027, 'steel', 2, 12, smooth=40))
    parts.append(pipe([(0, .080, -.22), (0, .120, -.12)], .011, 'chrome', 2, 8))
    parts.append(box(.10, .070, .075, 'red', .006).at((0, .078, -.425)))
    parts.append(bolt((.028, .113, -.425), .010, .012, 'y'))
    # handle in its socket
    tilt = tr(0, .115, -.445) @ rot(52, 'X')
    parts.append(box(.052, .050, .050, 'red', .005).at(tr(0, .118, -.440)))
    out = lambda p: p.at(tilt @ rot(180, 'Y'))
    parts.append(out(lathe([(.0, -.02), (.0195, -.02), (.0195, .085), (.0165, .090), (0, .090)], 'dark', 10)))
    parts.append(out(lathe([(.0135, .08), (.0135, .42)], 'steel', 10)))
    parts.append(out(lathe([(.0135, .42), (.0180, .423), (.0180, .555), (.0145, .565), (0, .566)], 'rubber', 10)))
    p = merge(parts)
    red = p.M == NAMES.index('red')
    worn = np.array([noise.noise(Vector(v * 26)) + .5 * noise.noise(Vector(v * 70)) for v in p.P])
    p.S[red] *= (1 + .35 * worn)[p.F[red]][..., None]
    p.M[red & (worn[p.F].mean(1) > .33)] = NAMES.index('rust')
    return merge([p, pits(p, 230, .004, .014, 'rust', 'steel', 'red')])


def ferry_horn():
    """Three brass trumpets blowing forwards from one air chest; origin under the middle of the foot."""
    parts = []

    def trumpet(length, bell):
        t = np.array([0, .42, .66, .84, .985])
        r = .0135 + .008 * t + (bell - .0215) * np.clip((t - .42) / .58, 0, 1) ** 2.4
        lip = [(bell + .0035, length), (bell - .002, length + .003)]
        horn = lathe([(a, b * length) for a, b in zip(r, t)] + lip, 'brass', 18, smooth=50)
        throat = lathe([lip[-1], (bell * .52, length * .86), (0, length * .62)], 'brassdark', 18, smooth=70, shade=np.array([1.6, .6, .05]))
        return merge([horn, throat])
    z0 = -.19
    for x, y, length, bell in ((0, .175, .46, .074), (-.105, .105, .385, .062), (.105, .105, .32, .054)):
        parts.append(trumpet(length, bell).at((x, y, z0)))
        parts.append(lathe([(0, -.030), (.025, -.026), (.029, -.010), (.029, .004), (.017, .012)], 'brass', 10, smooth=50).at((x, y, z0)))  # the diaphragm's cap
    # air pipes into one chest
    parts.append(lathe([(0, -.075), (.024, -.073), (.029, -.062), (.029, .062), (.024, .073), (0, .075)], 'red', 12, 'x', smooth=50).at((0, .055, z0 - .012)))
    parts.append(pipe([(0, .06, z0 - .012), (0, .15, z0 - .012)], .009, 'brassdark', 2, 8))
    parts += both(pipe([(.05, .055, z0 - .012), (.095, .062, z0 - .012), (.105, .095, z0 - .010)], .008, 'brassdark', 6, 7))
    # foot, posts and the saddles that carry the trumpets
    parts.append(box(.27, .012, .24, 'dark', .004).at((0, .006, -.095)))
    parts += [bolt((x, .012, z), .011, .007, 'y') for x in (-.115, .115) for z in (-.195, .005)]
    parts.append(box(.03, .045, .03, 'dark', .003).at((0, .030, z0 - .012)))
    parts.append(box(.250, .012, .018, 'dark', .003).at((0, .075, -.045)))
    for x, y in ((-.105, .105), (.105, .105), (0, .175)):
        parts.append(box(.016, y - .025, .018, 'dark', .003).at((x, (y - .025) / 2 + .006, -.045)))
        parts.append(lathe([(.022, -.010), (.0265, -.010), (.0265, .010), (.022, .010)], 'dark', 10).at((x, y, -.045)))
    return merge(parts)


def letters(text, height, mat, depth=0.):
    """Flat letters facing +z, centred."""
    cu = bpy.data.curves.new('t', 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u, cu.offset, cu.space_character = text, 1, 'CENTER', 'CENTER', 2, .022, 1.08
    ob = bpy.data.objects.new('t', cu)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bpy.data.objects.remove(ob)
    p = from_bm(bm, mat, 20)
    lo, hi = p.P.min(0), p.P.max(0)
    p.P = (p.P - (lo + hi) / 2) * (height / (hi[1] - lo[1]))
    return p


def rounded(w, h, r, n=4):
    a = [(math.pi / 2 * (k + i / n)) for k in range(4) for i in range(n + 1)]
    return np.array([(math.copysign(w / 2 - r, math.cos(t) if abs(math.cos(t)) > 1e-6 else math.cos(t + s)) + r * math.cos(t),
                      math.copysign(h / 2 - r, math.sin(t) if abs(math.sin(t)) > 1e-6 else math.sin(t + s)) + r * math.sin(t))
                     for j, t in enumerate(a) for s in [.01 if j % (n + 1) == 0 else -.01]])


def slice_of(outline, thick, mat, edge=.0006, mat_edge=None):
    """A flat thing of an outline in x, y: two faces with a bevelled rim, its middle at z = 0."""
    o = np.asarray(outline)
    c = (o.min(0) + o.max(0)) / 2
    inner = c + (o - c) * (1 - edge * 2 / (o.max(0) - o.min(0)))
    t = thick / 2
    rings = [np.c_[inner, np.full(len(o), -t)], np.c_[o, np.full(len(o), -t + edge)], np.c_[o, np.full(len(o), t - edge)], np.c_[inner, np.full(len(o), t)]]
    m = len(o)
    F = grid_faces(4, m) + [(4 * m, (j + 1) % m, j) for j in range(m)] + [(4 * m + 1, 3 * m + j, 3 * m + (j + 1) % m) for j in range(m)]
    p = Piece(np.concatenate(rings + [[[*c, -t]], [[*c, t]]]), F, mat, smooth=50)
    if mat_edge:
        p.M[2 * m:4 * m] = NAMES.index(mat_edge)
    return p


def hoop(r, tube, mat, n=24, sides=6):
    a = np.linspace(0, 2 * math.pi, n + 1)
    return sweep(np.stack([r * np.sin(a), r * np.cos(a), 0 * a], 1), lambda i, t: circle(tube, sides), mat, up=(0, 0, 1), caps=False, smooth=80)


def key():
    """Hangs from y = 0 down, facing +z: the ring, the key, a leather tag and an evil-eye bead."""
    R = .0150
    foot = -2 * R  # where things hang
    parts = [hoop(R, .00095, 'chrome', 26, 5).at((0, -R, 0)), hoop(R - .0002, .00095, 'chrome', 26, 4).at((0, -R, .0017))]
    # the key: a black grip with a steel rim and a red field, a milled blade
    grip = [slice_of(rounded(.031, .036, .009), .0078, 'black', .0012), slice_of(rounded(.0335, .0385, .0100), .0040, 'chrome', .0008),
            slice_of(rounded(.019, .019, .0045), .0092, 'red', .0008).at((0, -.003, 0)), slice_of(rounded(.012, .0035, .0015), .0094, 'chrome', .0004).at((0, .0115, 0))]
    teeth = [(.0046, 0), (.0046, -.034), (.0025, -.0385), (-.0005, -.0405), (-.0030, -.0375), (-.0030, -.0345), (-.0014, -.0325), (-.0036, -.0300), (-.0036, -.0275),
             (-.0010, -.0245), (-.0032, -.0215), (-.0032, -.0190), (-.0018, -.0170), (-.0046, -.0130), (-.0046, 0)]
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, y, -.0011)) for x, y in teeth[::-1]])
    for v in bmesh.ops.extrude_face_region(bm, geom=[f])['geom']:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z += .0022
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    blade = [from_bm(bm, 'chrome', 25).at((0, -.021, 0)), box(.0115, .006, .0052, 'chrome', .0008).at((0, -.0205, 0))]
    grooves = [box(.0014, .029, .0026, 'dark', 0).at((.0018, -.0385, 0))]
    loop = hoop(.0042, .0009, 'chrome', 12)
    k = merge([grip, blade, grooves]).at((0, -.0235, 0))
    parts.append(merge([k, loop.at((0, -.0020, 0))]).at(tr(-.0050, foot + .0012, -.0015) @ rot(-24, 'Z') @ rot(14, 'Y')))
    # the tag
    tag = slice_of(rounded(.047, .025, .0055, 5), .0030, 'leather', .0007)
    tag = mottle(tag, .25, 260)
    word = letters('AYGIR', .0092, 'stamp')
    st = []
    line = rounded(.0415, .0195, .0034, 3)
    walk = curve(np.c_[np.concatenate([line, line[:1]]), np.zeros(len(line) + 1)], 49)
    for a, b in zip(walk[:-1:2], walk[1::2]):
        d, m = b - a, (a + b) / 2
        w, h = np.linalg.norm(d) / 2, .0004
        st.append(Piece([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [(0, 1, 2), (0, 2, 3)], 'thread').at(tr(m[0], m[1], .0017) @ rot(math.degrees(math.atan2(d[1], d[0])), 'Z')))
    eye = lathe([(.0021, -.0017), (.0034, -.0017), (.0034, .0017), (.0021, .0017)], 'brass', 10, smooth=20)
    tag = merge([tag, word.at((0, -.0010, .00154)), word.at(tr(0, -.0010, -.00154) @ rot(180, 'Y')), st, [s.at(rot(180, 'Y')) for s in st]])
    tag = merge([tag, eye.at((-.0175, .0066, 0))]).at(tr(.0175, -.0066, 0))  # hung by its eyelet
    tag = merge([tag, hoop(.0047, .0007, 'chrome', 14, 5).at(tr(-.0004, .0040, .0006) @ rot(24, 'Z') @ rot(62, 'Y'))])
    parts.append(tag.at(tr(.0078, foot - .0072, .0055) @ rot(-33, 'Z') @ rot(-6, 'Y')))
    # the bead, on a short cord
    bead = lathe([(0, -.0034), (.0080, -.0030), (.0112, -.0012), (.0112, .0012), (.0080, .0030), (0, .0034)], 'navy', 18, smooth=60)
    for r, h, m in ((.0076, .0036, 'white'), (.0052, .0039, 'sky'), (.0025, .0042, 'pupil')):
        for s in (1, -1):
            bead = merge([bead, lathe([(r, h - .0003), (0, h)], m, 16).at(Matrix() if s > 0 else rot(180, 'Y'))])
    cord = pipe([(.0040, .0450, -.0110), (.0022, .0330, -.0030), (0, .0105, 0)], .0009, 'navy', 6, 5)
    small = [lathe([(.0008, -.0022), (.0026, -.0010), (.0026, .0010), (.0008, .0022)], m, 8, 'y', smooth=80).at((0, y, z)) for m, y, z in (('white', .0168, -.0008), ('sky', .0212, -.0012))]
    parts.append(merge([bead, cord, small, lathe([(.0010, -.0022), (.0026, -.0016), (.0026, .0016), (.0010, .0022)], 'brass', 8, 'y').at((0, .0126, 0))]).at((-.0040, foot - .0420, .0125)))
    return merge(parts)


def spray():
    """A gravity-fed paint gun; the nozzle's mouth is the origin, blowing to +z."""
    parts = [
        lathe([(0, -.004), (.0032, -.004), (.0040, 0), (.0085, -.0015), (.0165, -.006), (.0185, -.009), (.0185, -.019), (.0200, -.021), (.0200, -.034), (.0165, -.037), (.0150, -.040)][::-1], 'chrome', 16, smooth=40),
        lathe([(0, -.0025), (.0022, -.0025)][::-1], 'void', 8),
        lathe([(.0150, -.040), (.0150, -.098), (.0170, -.101), (.0170, -.118), (.0140, -.122), (0, -.122)][::-1], 'alu', 14, smooth=40),
        lathe([(.0105, -.120), (.0125, -.123), (.0125, -.140), (.0100, -.143), (0, -.143)][::-1], 'brass', 12, smooth=30),
        lathe([(.0070, 0), (.0088, .003), (.0088, .016), (.0066, .019), (0, .019)], 'brass', 10, smooth=30).at(tr(0, .012, -.108) @ rot(150, 'X')),
    ]
    parts += both(box(.0075, .0085, .017, 'chrome', .002).at((.0135, 0, -.004)))  # the air cap's ears
    # grip, flowing out of the body
    g = curve([(0, .004, -.094), (0, -.020, -.099), (0, -.060, -.109), (0, -.100, -.119), (0, -.135, -.126)], 9)
    w = np.interp(np.linspace(0, 1, 9), [0, .15, .4, .7, .93, 1], [.0125, .0125, .0135, .0130, .0125, .0110])
    parts.append(sweep(g, lambda i, t: circle(w[i], 10, w[i] * 1.32, 2.5), 'alu', up=(0, 0, 1), smooth=50))
    parts.append(lathe([(.0085, 0), (.0085, -.012), (.0105, -.013), (.0105, -.024), (.0070, -.026), (.0070, -.036), (0, -.036)][::-1], 'brass', 6, 'y', smooth=20).at(tr(0, -.133, -.1255) @ rot(-11, 'X')))
    # trigger: a bent strap with a cheek each side of the body
    t = curve([(0, .010, -.052), (0, -.012, -.058), (0, -.040, -.071), (0, -.066, -.076), (0, -.084, -.070)], 8)
    parts.append(sweep(t, lambda i, u: circle(.0095 - .002 * u, 8, .0026, 3), 'chrome', up=(0, 0, 1)))
    parts += both(box(.003, .024, .014, 'chrome', .001).at(tr(.0165, .002, -.056)))
    parts += both(bolt((.018, .006, -.056), .0045, .003, 'x', 'brass'))
    # hook, cup and lid
    parts.append(pipe([(0, .012, -.092), (0, .034, -.096), (0, .040, -.084), (0, .034, -.074)], .0032, 'steel', 7, 5))
    cup = [lathe([(.0095, .008), (.0095, .026), (.0125, .028), (.0125, .036), (.0100, .037)], 'brass', 12, 'y', smooth=30),
           lathe([(.0100, .036), (.0160, .041), (.0360, .064), (.0425, .076), (.0425, .134)], 'white', 18, 'y', smooth=40),
           lathe([(.0425, .131), (.0450, .132), (.0450, .143), (.0425, .146), (.0140, .150), (.0110, .157), (0, .157)], 'black', 18, 'y', smooth=30)]
    parts.append(merge(cup).at(tr(0, 0, -.048) @ rot(8, 'X')))
    return merge(parts)


NODES = {
    'kocbasi': (lambda: ram(0), {}),
    'kocbasi_lite': (lambda: ram(1), {}),
    'kocbasi_moto': (ram_moto, {'dist': .1}),
    'block': (block, {'dist': .12, 'light': .16}),
    'plank': (plank, {'dist': .05, 'light': .18}),
    'jack': (jack, {'dist': .10}),
    'ferry_horn': (ferry_horn, {'dist': .10}),
    'key': (key, {'dist': .012, 'floor': .35}),
    'spray': (spray, {'dist': .045}),
}


# ---------- colours and output ----------
def paint(p, dist=.18, rays=48, floor=.22, light=.10):
    """Corner colours: the material's own, its painted reflection, occlusion by the prop itself, a little light from above."""
    key = np.concatenate([p.P[p.F].reshape(-1, 3), p.N.reshape(-1, 3) * .01], 1)
    _, first, inv = np.unique(np.round(key * 2e4).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    pos, nor = p.P[p.F].reshape(-1, 3)[first], p.N.reshape(-1, 3)[first]
    tree = BVHTree.FromPolygons(p.P.tolist(), p.F.tolist())
    i = np.arange(rays) + .5
    z, a = np.sqrt(1 - i / rays), i * math.pi * (3 - math.sqrt(5))
    local = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
    ao = np.zeros(len(pos))
    for k in range(len(pos)):
        n = nor[k]
        s = unit(np.cross(n, A(1, 0, 0) if abs(n[0]) < .8 else A(0, 1, 0)))
        o = Vector(pos[k] + n * .0012)
        for d in local @ np.stack([s, np.cross(n, s), n]):
            hit = tree.ray_cast(o, Vector(d), dist)
            ao[k] += 1 if hit[3] is None else (hit[3] / dist) ** .8
    ao = (floor + (1 - floor) * (ao / rays) ** 1.15)[inv.reshape(-1)].reshape(-1, 3)
    out = np.zeros((len(p.F), 3, 3))
    for m in np.unique(p.M):
        col, ramp, side = MATS[NAMES[m]]
        f = p.M == m
        n = p.N[f]
        if ramp:
            k = np.stack([np.interp(n[..., 1], ramp[0], c) for c in zip(*ramp[1])], -1) * (1 - side * np.clip(1 - np.maximum(n[..., 2], abs(n[..., 0]) * .25), 0, 1) ** 1.5 * (1 - np.clip(n[..., 1], 0, 1)))[..., None]
            if ramp is CHROME:  # what stands left and right of the car: a dark streak down each flank
                k = k * np.interp(abs(n[..., 0]), [0, .16, .42, .62, .82, 1], [1, 1, .55, .42, .80, .55])[..., None]
        else:
            k = (1 - light + light * n[..., 1])[..., None]
        out[f] = k * col
    return np.clip(out * ao[..., None] * p.S, 0.002, 1)


def primitive(w, p, col):
    """The colours go in as three numbers, not Blender's four: with an alpha three.js would compile a program of its own."""
    corners = np.concatenate([p.P[p.F], p.N, col], 2).reshape(-1, 9).astype(np.float32)
    key = np.round(corners * np.repeat([1e5, 500, 4000], 3)).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v = corners[first]
    return {**w.draco({'POSITION': v[:, :3].copy(), 'NORMAL': v[:, 3:6].copy(), 'COLOR_0': (v[:, 6:] * 65535 + .5).astype(np.uint16)}, inv.reshape(-1, 3), BITS), 'material': 0}


def to_blender(name, p, col, material):
    """For the .blend, to look at."""
    G2B = lambda v: np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(G2B(p.P).tolist(), [], p.F.tolist())
    me.shade_smooth()
    me.materials.append(material)
    c = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
    c.data.foreach_set('color', np.concatenate([col, np.ones((*col.shape[:2], 1))], 2).reshape(-1).astype(np.float32))
    me.normals_split_custom_set(G2B(p.N).reshape(-1, 3).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def tidy(p):
    """Without triangles that fell flat and vertices nobody uses."""
    a, b, c = (p.P[p.F[:, k]] for k in range(3))
    ok = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-10
    used, inv = np.unique(p.F[ok], return_inverse=True)
    return Piece(p.P[used], inv.reshape(-1, 3), p.M[ok], p.N[ok], p.S[ok])


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    kit = bpy.data.materials.new('kit')
    kit.use_nodes = True
    bsdf = next(n for n in kit.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = .42
    vc = kit.node_tree.nodes.new('ShaderNodeVertexColor')
    vc.layer_name = 'Col'
    kit.node_tree.links.new(vc.outputs['Color'], bsdf.inputs['Base Color'])
    w = Writer(materials=[{'name': 'kit', 'doubleSided': True, 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': .42}}])
    for name, (build, how) in NODES.items():
        if ONLY and name not in ONLY:
            continue
        p = tidy(build())
        col = paint(p, **how)
        w.add(name, [primitive(w, p, col)])
        to_blender(name, p, col, kit)
        print(f'{name}: {len(p.F)} triangles, {np.round(p.P.min(0), 3).tolist()} .. {np.round(p.P.max(0), 3).tolist()}')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    w.save(OUT)
    if not ONLY:
        bpy.ops.wm.save_as_mainfile(filepath=str(RAW / 'props.blend'), compress=True)


if __name__ == '__main__':
    main()
