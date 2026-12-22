# Drops the faces of a landmark group that nobody gets to see: build time only, on the kit_lib.G builders.
#   - faces hidden from every viewpoint in `views` (where the player and the cutscenes get to), or under about one
#     pixel (min_sr) if small, unless they show from the sea or the air (`extra`) at min_sr_extra or more
# Large faces always stay: they cast shadows (three.js draws back faces into the shadow map) and close the shapes.
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OPAQUE = (0, 3)          # M_kit, M_kit2; the M_lm cards have holes
MAX_HIDDEN = 0.6         # m2, larger hidden faces stay (a sliver of them may show between the samples)
MAX_SMALL = 0.05         # m2


def _samples(p, n):
    """Points on a face, a little inside its outline: a grid with ~1 m pitch on quads, else corners and centre."""
    if len(p) != 4:
        c = sum(p, Vector()) / len(p)
        return [c + n * 0.004] + [q + (c - q) * 0.15 + n * 0.004 for q in p]
    a, b, c, d = p
    nu = min(14, max(3, int(max((b - a).length, (c - d).length)) + 2))
    nv = min(5, max(3, int(max((d - a).length, (c - b).length)) + 2))
    out = []
    for i in range(nu):
        u = 0.04 + 0.92 * i / (nu - 1)
        e, f = a.lerp(b, u), d.lerp(c, u)
        out += [e.lerp(f, 0.04 + 0.92 * j / (nv - 1)) + n * 0.004 for j in range(nv)]
    return out


def cull(builders, views, extra, blockers=(), min_sr=7e-7, min_sr_extra=8e-6):
    """builders: [(name, G)], filtered in place. Returns {name: dropped triangles}."""
    verts, polys = [], []
    for _, g in builders:
        k = len(verts)
        verts += [Vector(v) for v in g.v]
        polys += [[k + i for i in f] for f, sl in zip(g.f, g.slot) if sl in OPAQUE]
    for p in blockers:                   # up-facing quads of the base map
        k = len(verts)
        verts += [Vector(v) for v in p]
        polys.append([k, k + 1, k + 2, k + 3] if (verts[k + 1] - verts[k]).cross(verts[k + 2] - verts[k]).z > 0 else [k + 3, k + 2, k + 1, k])
    tree = BVHTree.FromPolygons(verts, polys)

    def clear(p, v):
        d = v - p
        left = d.length - 0.01
        d.normalize()
        o = p + d * 0.01
        for _ in range(16):
            hit, n, _, dist = tree.ray_cast(o, d, left)
            if hit is None:
                return True
            if n.dot(d) > 0:             # the viewer sees this face's front; back faces are not drawn
                return False
            o = hit + d * 0.003
            left -= dist + 0.003
            if left <= 0:
                return True
        return True

    views, extra = [Vector(v) for v in views], [Vector(v) for v in extra]
    dropped = {}
    for name, g in builders:
        keep, gone = [], 0
        for k, f in enumerate(g.f):
            p = [Vector(g.v[i]) for i in f]
            n = Vector()
            for i in range(1, len(p) - 1):
                n += (p[i] - p[0]).cross(p[i + 1] - p[0])
            area = n.length / 2
            if area < 1e-8:
                gone += len(f) - 2
                continue
            if area > MAX_HIDDEN:
                keep.append(k)
                continue
            n.normalize()
            c = sum(p, Vector()) / len(p)
            pts = _samples(p, n)
            r = max((q - c).length for q in p)

            def seen(vs, least):
                cand = []
                for v in vs:
                    w = v - c
                    d = w.length
                    if n.dot(w) <= -r * 0.02:
                        continue
                    sr = area * max(n.dot(w) / d, 0.05) / max(d - r, 0.3) ** 2
                    if sr > least:
                        cand.append((sr, v))
                cand.sort(key=lambda t: -t[0])
                return any(clear(q, v) for _, v in cand for q in pts if n.dot(v - q) > 0)

            small = area < MAX_SMALL
            if seen(views, min_sr if small else 0.0) or seen(extra, min_sr_extra):
                keep.append(k)
            else:
                gone += len(f) - 2
        v, fs, uv, col = [], [], [], []
        for k in keep:
            b = len(v)
            f = g.f[k]
            v += [g.v[i] for i in f]
            uv += [g.uv[i] for i in f]
            col += [g.col[i] for i in f]
            fs.append(list(range(b, b + len(f))))
        g.slot, g.sm = [g.slot[k] for k in keep], [g.sm[k] for k in keep]
        g.v, g.f, g.uv, g.col = v, fs, uv, col
        dropped[name] = gone
    return dropped
