# Drops the faces no camera can see. `build_tophane.py -- cull` casts rays from every face to every place a camera can
# stand (roads, pavements, the square, the quay, the shot and anchor cameras, tophane_aerial), checks the result with
# independent rays and writes the hidden faces' keys to cull.json; a plain build leaves those faces out. A changed face
# has a new key and simply stays until the next cull run. Only this group's own opaque faces count as cover: city houses
# and trees may be moved later.
import hashlib
import json
import math
import os
import random

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import lm_lib

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "cull.json")
FAR = 170.0                                        # further away a face this small is a pixel or two


def key(name, pts):
    q = sorted((round(p[0] * 50), round(p[1] * 50), round(p[2] * 50)) for p in pts)
    return hashlib.md5(f"{name}{q}".encode()).hexdigest()[:10]


def digest(worlds):
    h = hashlib.md5()
    for name in sorted(worlds):
        for k in sorted(key(name, [w.v[i] for i in f]) for w in (worlds[name],) for f in w.f):
            h.update(k.encode())
    return h.hexdigest()[:12]


def drop(g, name, keys):
    """Removes the culled faces from a world builder."""
    keep = [i for i, f in enumerate(g.f) if key(name, [g.v[k] for k in f]) not in keys]
    v, uv, col, f2 = [], [], [], []
    for i in keep:
        b = len(v)
        v += [g.v[k] for k in g.f[i]]
        uv += [g.uv[k] for k in g.f[i]]
        col += [g.col[k] for k in g.f[i]]
        f2.append(list(range(b, len(v))))
    g.slot, g.sm = [g.slot[i] for i in keep], [g.sm[i] for i in keep]
    g.v, g.uv, g.col, g.f = v, uv, col, f2


def load():
    return json.load(open(PATH)) if os.path.exists(PATH) else {"digest": "", "keys": {}}


# ---------------------------------------------------------------- where cameras stand
def eyes(group, blocked, cams, rnd, step=7.0):
    """Points above the drivable ground, thinning out with the distance, plus the fixed cameras."""
    with bpy.data.libraries.load(os.path.join(HERE, "context.blend"), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in ("city_land", "city_road", "city_sidewalk", "city_courtyards")]
    trees = {}
    for ob in dst.objects:
        mw = ob.matrix_world
        trees[ob.name.split(".")[0]] = BVHTree.FromPolygons([mw @ v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])
    out = [Vector(c) for c in cams]
    x0, x1, y0, y1 = -905, -575, -745, -490
    n = 0
    for i in range(int((x1 - x0) / step)):
        for j in range(int((y1 - y0) / step)):
            x, y = x0 + (i + rnd.random()) * step, y0 + (j + rnd.random()) * step
            d = min(math.hypot(x - cx, y - cy) for cx, cy in group)
            if d > FAR - 20 or rnd.random() > min(1.0, 45.0 / max(d, 1.0)) or blocked(x, y):
                continue
            z = max(((h[0].z, k) for k, h in ((k, t.ray_cast(Vector((x, y, 200)), Vector((0, 0, -1)))) for k, t in trees.items()) if h[0]), default=None)
            if z is None or z[1] == "city_courtyards":
                continue
            n += 1
            for h in ((1.3, 4.2) if n % 3 else (2.4, 7.0)):
                out.append(Vector((x, y, z[0] + h)))
    rnd.shuffle(out)
    return out


# ---------------------------------------------------------------- the test
class Scene:
    def __init__(s, worlds):
        s.F, s.V = [], []                          # (object, face index, points, normal, opaque)
        alpha = s.alpha()
        polys, s.map = [], []
        for name, g in worlds.items():
            for i, f in enumerate(g.f):
                P = [Vector(g.v[k]) for k in f]
                n = Vector((0, 0, 0))
                for a, b in zip(P, P[1:] + P[:1]):
                    n += (a - P[0]).cross(b - P[0])
                opaque = g.slot[i] in (0, 1)
                if g.slot[i] == lm_lib.SLOT_M_LM:
                    us, vs = [g.uv[k][0] for k in f], [g.uv[k][1] for k in f]
                    a = alpha[int(min(vs) * lm_lib.ATLAS) + 1:max(int(min(vs) * lm_lib.ATLAS) + 2, int(max(vs) * lm_lib.ATLAS) - 1),
                              int(min(us) * lm_lib.ATLAS) + 1:max(int(min(us) * lm_lib.ATLAS) + 2, int(max(us) * lm_lib.ATLAS) - 1)]
                    opaque = a.size > 0 and a.min() > 0.6
                s.F.append((name, i, P, n.normalized() if n.length > 1e-10 else None, n.length / 2, opaque))
                if opaque and n.length > 1e-10:
                    b = len(s.V)
                    s.V += P
                    polys.append(list(range(b, b + len(P))))
                    s.map.append(len(s.F) - 1)
        s.polys = polys
        s.tree = BVHTree.FromPolygons(s.V, polys)

    @staticmethod
    def alpha():
        im = next(i for i in bpy.data.images if i.name.startswith("lm_atlas_preview"))
        return np.array(im.pixels[:], dtype=np.float32).reshape(lm_lib.ATLAS, lm_lib.ATLAS, 4)[:, :, 3]

    def free(s, p, q, tree=None):
        """Is q visible from p past every opaque FRONT face (backs are not drawn)?"""
        tree = tree or s.tree
        d = q - p
        L = d.length
        d /= L
        t = 0.0
        while True:
            loc, n, _, dist = tree.ray_cast(p + d * t, d, L - t - 0.03)
            if loc is None:
                return True
            if n.dot(d) > 1e-4:
                return False
            t += dist + 0.002

    @staticmethod
    def samples(P, n):
        c = sum(P, Vector()) / len(P)
        k = len(P)
        out = [c] + [c + (v - c) * 0.93 for v in P] + [c + ((P[i] + P[(i + 1) % k]) / 2 - c) * 0.93 for i in range(k)]
        if max((v - c).length for v in P) > 0.5:
            for i in range(1, k - 1):
                a, b, e = P[0], P[i], P[i + 1]
                m = min(9, max(1, math.ceil(max((b - a).length, (e - a).length, (e - b).length) / 0.4)))
                for x in range(m):
                    for y in range(m - x):
                        u, w = (x + 0.33) / m, (y + 0.33) / m
                        out.append(a + (b - a) * u + (e - a) * w)
        return [p + n * 0.006 for p in out]


def compute(worlds, group, blocked, cams):
    rnd = random.Random(5)
    S = Scene(worlds)
    E = eyes(group, blocked, cams, rnd)
    fixed = [Vector(c) for c in cams]
    print("CULL eyes", len(E), "faces", len(S.F), flush=True)
    hidden, recent = set(), []
    for fi, (name, i, P, n, area, opaque) in enumerate(S.F):
        if n is None:
            hidden.add(fi)
            continue
        pts = S.samples(P, n)
        rnd.shuffle(pts)
        c = pts[0]
        seen = False
        for q in recent + fixed + E:
            d = q - P[0]
            if d.dot(n) < 0.004 * d.length or (d.length > FAR and q not in fixed):
                continue
            if any(S.free(p, q) for p in pts):
                seen = True
                if q in recent:
                    recent.remove(q)
                recent.insert(0, q)
                del recent[10:]
                break
        if not seen:
            hidden.add(fi)
    tri = lambda s_: sum(len(S.F[f][2]) - 2 for f in s_)
    print("CULL hidden", len(hidden), "tris", tri(hidden), flush=True)
    # independent check: dense rays from new eyes through the full and the culled model must meet the same front face
    idx = [k for k, f in enumerate(S.map) if f not in hidden]
    small = BVHTree.FromPolygons(S.V, [S.polys[k] for k in idx])
    rnd = random.Random(77)
    E2 = eyes(group, blocked, cams, rnd, 14.0) + fixed * 3
    back = set()
    rays = 0

    def first(tree, e, d, mp):
        t = 0.0
        while True:
            loc, n, ix, dist = tree.ray_cast(e + d * t, d, 260 - t)
            if loc is None:
                return None
            if n.dot(d) < -1e-5:
                return mp[ix]
            t += dist + 0.002
    m2 = [S.map[k] for k in idx]
    tops = [(Vector((x, y, 0)), r, h) for x, y, r, h in ((-668, -594, 28, 34), (-798, -630, 34, 24), (-748, -600, 8, 11), (-700, -612, 7, 16), (-725, -600, 45, 3))]
    for e in E2:
        for c, r, h in tops:
            if (c - e).length > 150:
                continue
            for _ in range(260):
                a, b = rnd.random() * math.tau, math.sqrt(rnd.random()) * r
                tgt = c + Vector((b * math.cos(a), b * math.sin(a), rnd.random() ** 1.3 * h + 0.6))
                d = (tgt - e).normalized()
                rays += 1
                f1 = first(S.tree, e, d, S.map)
                if f1 is not None and f1 in hidden:
                    back.add(f1)
    print("CULL check rays", rays, "restored", len(back), "tris", tri(back), flush=True)
    hidden -= back
    keys = {}
    for f in hidden:
        name, i, P, *_ = S.F[f]
        keys.setdefault(name, set()).add(key(name, P))
    for name in worlds:
        print("CULL", name, "of", worlds[name].tris(), "hidden", sum(len(S.F[f][2]) - 2 for f in hidden if S.F[f][0] == name), flush=True)
    json.dump({"digest": digest(worlds), "keys": {k: sorted(v) for k, v in sorted(keys.items())}}, open(PATH, "w"), separators=(",", ":"))
