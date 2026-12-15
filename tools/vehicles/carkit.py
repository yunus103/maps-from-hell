# Shared kit for the script-built vehicles (tools/vehicles/build_<id>.py), headless Blender.
#
# Everything is modelled in game coordinates (x = left, y = up, z = forward, metres) with Blender objects at the
# origin; finish() rotates the meshes to Blender's Z-up just before the glTF export, which turns them back.
#
# Workflow: smooth lofted surfaces (filleted cross-sections whose parameters vary smoothly along the car) for the
# body, swept profiles for bumpers, lathes for wheels, bevelled boxes for small parts. Openings and panel lines are
# cut by projection: an outline drawn in a 2D frame (side view, front view, ...) is ray-cast onto the surface and
# thickened into a cutter that follows the surface at a fixed depth, so windows sit in real recesses with a reveal,
# lamps sit in pockets, and door gaps are real grooves. Each face carries a material name and an sRGB colour
# (int attribute "fcol"); finish() bakes colour x AO into COLOR_0.
import bpy, bmesh, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

MAT_NAMES = ["paint", "baked", "glass", "lens_front", "lens_rear", "interior"]
MI = {n: i for i, n in enumerate(MAT_NAMES)}
GAME_TO_BL = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
PAINT = 0xffffff


def srgb(h):
    c = [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def pchip(keys):
    # Monotone cubic through (x, y) keys (any order): smooth, no overshoot. Clamped outside the key range.
    k = sorted(keys)
    xs, ys = [p[0] for p in k], [p[1] for p in k]
    n = len(k)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = max(j for j in range(n - 1) if xs[j] <= x)
        t = (x - xs[i]) / h[i]
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * ys[i + 1]
                + (t3 - t2) * h[i] * m[i + 1])
    return f


# ---------------------------------------------------------------- 2D curves
def rounded(pts, radii, nseg, narc, closed=False):
    # Polyline through pts with each corner replaced by a quadratic Bezier fillet of (about) radius radii[i]; the
    # point count is fixed by nseg (points per straight run) and narc (points per fillet), so lofts keep topology.
    n = len(pts)
    P = [Vector((p[0], p[1])) for p in pts]
    rad = radii if isinstance(radii, (list, tuple)) else [radii] * n
    ns = nseg if isinstance(nseg, (list, tuple)) else [nseg] * n
    na = narc if isinstance(narc, (list, tuple)) else [narc] * n
    corners = range(n) if closed else range(1, n - 1)
    fil = {}
    for i in corners:
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        la, lc = (b - a).length, (c - b).length
        if la < 1e-9 or lc < 1e-9:
            fil[i] = (b, b)
            continue
        u, v = (b - a) / la, (c - b) / lc
        turn = math.acos(max(-1.0, min(1.0, u.dot(v))))
        t = min(rad[i] * math.tan(turn / 2), 0.45 * la, 0.45 * lc)
        t = max(t, 1e-4)
        fil[i] = (b - u * t, b + v * t)
    out = []

    def run(p0, p1, k):
        for j in range(1, k):
            out.append(p0.lerp(p1, j / k))

    def arc(i):
        p0, p2 = fil[i]
        p1 = P[i]
        out.append(p0)
        k = na[i]
        for j in range(1, k + 1):
            t = j / (k + 1)
            out.append(p0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + p2 * t * t)
        out.append(p2)

    if closed:
        for i in range(n):
            arc(i)
            run(fil[i][1], fil[(i + 1) % n][0], ns[i])
    else:
        out.append(P[0])
        for i in range(1, n - 1):
            run(out[-1], fil[i][0], ns[i - 1])
            arc(i)
        run(out[-1], P[-1], ns[n - 2])
        out.append(P[-1])
    return [(p.x, p.y) for p in out]


def rrect(u0, u1, v0, v1, r, narc=3):
    return rounded([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], r, 1, narc, closed=True)


def circle(cu, cv, r, n=24):
    return [(cu + r * math.cos(2 * math.pi * i / n), cv + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def resample(pts, step, closed=False):
    # Polyline -> points no farther apart than step (keeps the original vertices).
    out = []
    seq = list(pts) + ([pts[0]] if closed else [])
    for a, b in zip(seq, seq[1:]):
        a, b = Vector(a), Vector(b)
        k = max(1, int(math.ceil((b - a).length / step)))
        for j in range(k):
            out.append(tuple(a.lerp(b, j / k)))
    if not closed:
        out.append(tuple(seq[-1]))
    return out


# ---------------------------------------------------------------- mesh data
class MD:
    """Mesh data in game coordinates: verts, faces, per-face material name and sRGB colour."""

    def __init__(self):
        self.v, self.f, self.m, self.c = [], [], [], []

    def add(self, verts, faces, mat="paint", col=PAINT):
        o = len(self.v)
        self.v += [Vector(v) for v in verts]
        for i, f in enumerate(faces):
            self.f.append(tuple(o + j for j in f))
            self.m.append(mat[i] if isinstance(mat, list) else mat)
            self.c.append(col[i] if isinstance(col, list) else col)
        return self

    def extend(self, other):
        o = len(self.v)
        self.v += other.v
        self.f += [tuple(o + j for j in f) for f in other.f]
        self.m += other.m
        self.c += other.c
        return self


def obj(md, name, closed=True, flip=False, smooth=True, sharp=35):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in md.v]
    col = bm.faces.layers.int.new("fcol")
    fs = []
    for f, m, c in zip(md.f, md.m, md.c):
        try:
            face = bm.faces.new([vs[i] for i in f])
        except ValueError:
            continue
        face.material_index = MI[m]
        face[col] = c
        fs.append(face)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.faces.ensure_lookup_table()
    if closed:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if flip:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for n in MAT_NAMES:
        me.materials.append(bpy.data.materials[n])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o["smooth"] = smooth
    o["sharp"] = sharp
    return o


def join(objs, name):
    md = MD()
    for o in objs:
        me = o.data
        att = me.attributes["fcol"]
        m = MD()
        m.v = [o.matrix_world @ v.co for v in me.vertices]
        m.f = [tuple(p.vertices) for p in me.polygons]
        m.m = [MAT_NAMES[p.material_index] for p in me.polygons]
        m.c = [att.data[p.index].value for p in me.polygons]
        md.extend(m)
    return md


def loft(rings, cap0=True, cap1=True, bow0=0.0, bow1=0.0, mat="paint", col=PAINT, cap_steps=3):
    # rings: list of closed point lists (same count). Caps are concentric shrinking rings (quads) bulged by bow
    # along the loft direction, so booleans land on clean geometry.
    md = MD()
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j)
             for i in range(len(rings) - 1) for j in range(n)]
    md.add(verts, faces, mat, col)
    for ring, nb, bow, on in ((rings[0], rings[1], bow0, cap0), (rings[-1], rings[-2], bow1, cap1)):
        if not on:
            continue
        r = [Vector(p) for p in ring]
        c = sum(r, Vector()) / n
        axis = (c - sum((Vector(p) for p in nb), Vector()) / n).normalized()
        layers = [r]
        for k in range(1, cap_steps + 1):
            s = 1 - k / (cap_steps + 1)
            layers.append([c + (p - c) * s + axis * bow * (1 - s * s) for p in r])
        tip = c + axis * bow
        vv, ff = [], []
        for li, L in enumerate(layers):
            vv += L
        for li in range(len(layers) - 1):
            ff += [(li * n + j, li * n + (j + 1) % n, (li + 1) * n + (j + 1) % n, (li + 1) * n + j) for j in range(n)]
        vv.append(tip)
        t = len(vv) - 1
        last = (len(layers) - 1) * n
        ff += [(last + j, last + (j + 1) % n, t) for j in range(n)]
        md.add(vv, ff, mat, col)
    return md


def sweep(path, profile, mat="baked", col=0x2b2b2e, caps=True):
    # path: [(x, y, z)] centreline with an outward direction per point [(p, out)], profile: closed [(o, up)] in
    # (outward, world-up) coordinates.
    rings = []
    for p, out in path:
        p, out = Vector(p), Vector(out).normalized()
        rings.append([p + out * a + Vector((0, b, 0)) for a, b in profile])
    return loft(rings, caps, caps, mat=mat, col=col, cap_steps=1)


def lathe(profile, seg, mat="baked", col=0x333333, ref=None):
    # profile [(r, x)] around the x axis; ref = (segment index, (nx, radial)) picks the winding by an expected normal.
    md = MD()
    n = len(profile)
    verts = []
    for s in range(seg):
        a = 2 * math.pi * (s + 0.5) / seg
        verts += [(x, r * math.cos(a), r * math.sin(a)) for r, x in profile]
    faces = [(s * n + i, ((s + 1) % seg) * n + i, ((s + 1) % seg) * n + i + 1, s * n + i + 1) for s in range(seg) for i in range(n - 1)]
    if ref:
        i0 = ref[0]
        a, b, c = Vector(verts[faces[i0][0]]), Vector(verts[faces[i0][1]]), Vector(verts[faces[i0][2]])
        nrm = (b - a).cross(c - a)
        mid = (a + c) / 2
        want = Vector((ref[1][0], 0, 0)) + Vector((0, mid.y, mid.z)).normalized() * ref[1][1]
        if nrm.dot(want) < 0:
            faces = [tuple(reversed(f)) for f in faces]
    return md.add(verts, faces, mat, col)


def rbox(x0, x1, y0, y1, z0, z1, r=0.01, seg=3, mat="baked", col=0x222222):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=bm.verts)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=bm.verts)
    r = min(r, (x1 - x0) / 2.05, (y1 - y0) / 2.05, (z1 - z0) / 2.05)
    if r > 1e-4:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=r, segments=seg, affect="EDGES", profile=0.5, clamp_overlap=True)
    md = MD()
    md.add([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], mat, col)
    bm.free()
    return md


def disc(center, normal, r, n=20, mat="lens_front", col=0xffffff, thick=0.004):
    # Thin cylinder facing `normal`.
    c, nn = Vector(center), Vector(normal).normalized()
    t = nn.orthogonal().normalized()
    b = nn.cross(t)
    ring = [c + (t * math.cos(2 * math.pi * i / n) + b * math.sin(2 * math.pi * i / n)) * r for i in range(n)]
    return loft([[p - nn * thick for p in ring], ring], mat=mat, col=col, cap_steps=1)


def transform(md, mat):
    md.v = [mat @ v for v in md.v]
    return md


def mirror_x(md):
    m = MD()
    m.v = [Vector((-v.x, v.y, v.z)) for v in md.v]
    m.f = [tuple(reversed(f)) for f in md.f]
    m.m, m.c = list(md.m), list(md.c)
    return m


# ---------------------------------------------------------------- projection onto surfaces
class Surf:
    """Ray-cast target with smooth (vertex-interpolated) normals."""

    def __init__(self, ob):
        me = ob.data
        me.calc_loop_triangles()
        self.v = [ob.matrix_world @ v.co for v in me.vertices]
        rot = ob.matrix_world.to_3x3()
        self.n = [(rot @ v.normal).normalized() for v in me.vertices]
        self.t = [tuple(lt.vertices) for lt in me.loop_triangles]
        self.bvh = BVHTree.FromPolygons(self.v, self.t)

    def hit(self, origin, d):
        loc, fn, idx, _ = self.bvh.ray_cast(Vector(origin), Vector(d), 20.0)
        if loc is None:
            return None
        return loc, self.normal_at(loc, idx, fn)

    def normal_at(self, loc, idx, fn):
        a, b, c = (self.v[i] for i in self.t[idx])
        v0, v1, v2 = b - a, c - a, loc - a
        d00, d01, d11 = v0.dot(v0), v0.dot(v1), v1.dot(v1)
        d20, d21 = v2.dot(v0), v2.dot(v1)
        den = d00 * d11 - d01 * d01 or 1e-12
        w1 = (d11 * d20 - d01 * d21) / den
        w2 = (d00 * d21 - d01 * d20) / den
        w0 = 1 - w1 - w2
        na, nb, nc = (self.n[i] for i in self.t[idx])
        n = (na * w0 + nb * w1 + nc * w2).normalized()
        if n.dot(fn) < 0:
            n = -n
        return n


class Frame:
    """2D drawing frame: (u, v) -> world point origin + U*u + V*v, projected along D onto a surface."""

    def __init__(self, U, V, D, origin=(0, 0, 0)):
        self.U, self.V, self.D = Vector(U).normalized(), Vector(V).normalized(), Vector(D).normalized()
        self.O = Vector(origin)

    def ray(self, u, v):
        return self.O + self.U * u + self.V * v - self.D * 6, self.D

    def on(self, surf, u, v):
        h = surf.hit(*self.ray(u, v))
        if h is None:
            raise RuntimeError(f"projection missed the surface at u={u:.3f} v={v:.3f}")
        return h


def side_frame(sx):
    return Frame((0, 0, 1), (0, 1, 0), (-sx, 0, 0))


FRONT = Frame((1, 0, 0), (0, 1, 0), (0, 0, -1))
REAR = Frame((1, 0, 0), (0, 1, 0), (0, 0, 1))
TOP = Frame((1, 0, 0), (0, 0, 1), (0, -1, 0))


def _scan(poly, rows, cols, e=0.004):
    vs = [p[1] for p in poly]
    v0, v1 = min(vs) + e, max(vs) - e
    grid = []
    for k in range(rows):
        v = (v0 + v1) / 2 - (v1 - v0) / 2 * math.cos(math.pi * k / (rows - 1))
        us = []
        for (ua, va), (ub, vb) in zip(poly, poly[1:] + poly[:1]):
            if (va - v) * (vb - v) < 0 or va == v:
                if vb != va:
                    us.append(ua + (ub - ua) * (v - va) / (vb - va))
        if len(us) < 2:
            continue
        a, b = min(us), max(us)
        grid.append([(lerp(a, b, j / (cols - 1)), v) for j in range(cols)])
    return grid


def pocket(surf, fr, poly, depth, floor=("baked", 0x111111), wall=("baked", 0x111111), rows=10, cols=8, out=0.04,
           floor_offset=None):
    # Closed cutter: the outline's area ray-cast onto the surface, floor at `depth` under the surface (following it),
    # lid `out` above it. Subtracting it leaves a recess whose floor and walls take the cutter's colours.
    grid = _scan(poly, rows, cols)
    R, C = len(grid), cols
    hits = [[fr.on(surf, u, v) for u, v in row] for row in grid]
    md = MD()
    F = [p - n * depth for row in hits for p, n in row]
    T = [p + n * out for row in hits for p, n in row]
    verts = F + T
    off = R * C
    faces, mats = [], []
    for k in range(R - 1):
        for j in range(C - 1):
            a = k * C + j
            faces.append((a, a + 1, a + C + 1, a + C))
            mats.append(floor)
            faces.append((off + a, off + a + C, off + a + C + 1, off + a + 1))
            mats.append(wall)
    loop = [(0, j) for j in range(C)] + [(k, C - 1) for k in range(1, R)] + [(R - 1, j) for j in range(C - 2, -1, -1)] + [(k, 0) for k in range(R - 2, 0, -1)]
    idx = [k * C + j for k, j in loop]
    for i in range(len(idx)):
        a, b = idx[i], idx[(i + 1) % len(idx)]
        faces.append((a, b, off + b, off + a))
        mats.append(wall)
    md.add(verts, faces, [m for m, _ in mats], [c for _, c in mats])
    return md


def tube(surf, fr, pts, section, closed=False, step=0.03, base=0.0, mat="baked", col=0x111111, taper_ends=0):
    # Generic swept tube along a projected polyline; section [(side, normal)] closed, normal measured from the
    # surface (+ base). Used for grooves (section below the surface) and raised strips (above).
    pts = resample(pts, step, closed)
    hits = [fr.on(surf, u, v) for u, v in pts]
    rings = []
    N = len(hits)
    for i, (p, n) in enumerate(hits):
        a = hits[(i - 1) % N][0] if (closed or i > 0) else p
        b = hits[(i + 1) % N][0] if (closed or i < N - 1) else p
        t = (b - a).normalized()
        s = n.cross(t).normalized()
        k = 1.0
        if taper_ends and not closed:
            e = min(i, N - 1 - i)
            k = 0.55 + 0.45 * min(1.0, e / taper_ends)
        rings.append([p + s * (a_ * k) + n * (base + b_ * (k if b_ > 0 else 1)) for a_, b_ in section])
    if closed:
        rings.append(rings[0])
        md = loft(rings, False, False, mat=mat, col=col)
    else:
        md = loft(rings, True, True, mat=mat, col=col, cap_steps=1)
    return md


def groove(surf, fr, pts, width=0.006, depth=0.007, closed=False, step=0.03, col=0x101012):
    w = width / 2
    return tube(surf, fr, pts, [(-w, -depth), (w, -depth), (w, 0.03), (-w, 0.03)], closed, step, col=col)


def strip(surf, fr, pts, width, height, closed=False, step=0.03, base=-0.003, col=0x1d1d20, mat="baked", taper_ends=3):
    w = width / 2
    sec = [(-w, 0), (w, 0), (w, height * 0.55), (w * 0.55, height), (-w * 0.55, height), (-w, height * 0.55)]
    return tube(surf, fr, pts, sec, closed, step, base, mat, col, taper_ends)


# ---------------------------------------------------------------- booleans
def cut(target, mds, use_self=True):
    if not mds:
        return
    md = MD()
    for m in mds:
        md.extend(m)
    c = obj(md, "cutter", closed=True)  # consistent outward winding: the exact solver needs it
    mod = target.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", c
    mod.material_mode = "TRANSFER"
    mod.use_self = use_self
    mod.use_hole_tolerant = True
    ev = target.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = bpy.data.meshes.new_from_object(ev)
    target.modifiers.remove(mod)
    old = target.data
    target.data = me
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(c)


# ---------------------------------------------------------------- materials, AO, export
def make_materials(glass_col=0x1a222b):
    for name in MAT_NAMES:
        m = bpy.data.materials.new(name)
        m.use_backface_culling = name != "glass"
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["Roughness"].default_value = {"paint": 0.35, "glass": 0.05}.get(name, 0.55)
        col = {"glass": srgb(glass_col), "lens_front": srgb(0xf2e6c0), "lens_rear": srgb(0xd8323f), "interior": srgb(0x0b0b0d)}.get(name, [1, 1, 1])
        b.inputs["Base Color"].default_value = col + [1]
        if name.startswith("lens"):
            b.inputs["Emission Color"].default_value = col + [1]
            b.inputs["Emission Strength"].default_value = 1.0


def shade(o):
    me = o.data
    me.shade_smooth()
    if o.get("smooth", True):
        me.set_sharp_from_angle(angle=math.radians(o.get("sharp", 35)))
    else:
        me.set_sharp_from_angle(angle=0.0)


def keep_normals(o, surfs, tol=0.0012):
    # Booleans leave long thin triangles that smooth shading turns into smudges. Every corner whose face still lies on
    # one of the original smooth surfaces gets that surface's interpolated normal; the rest keep their own.
    me = o.data
    cn = [c.vector.copy() for c in me.corner_normals]
    out = []
    for p in me.polygons:
        for li, vi in zip(p.loop_indices, p.vertices):
            co = me.vertices[vi].co
            best = None
            for S in surfs:
                loc, fn, idx, dist = S.bvh.find_nearest(co, tol)
                if loc is not None and (best is None or dist < best[0]):
                    best = (dist, S, loc, idx, fn)
            n = cn[li]
            if best:
                _, S, loc, idx, fn = best
                sn = S.normal_at(loc, idx, fn)
                if sn.dot(p.normal) > 0.75:
                    n = sn
            out.append(n)
    me.normals_split_custom_set(out)


def bake_colors(objs, rays=64, dist=0.9, strength=0.62, grad=(0.88, 1.0, 0.3, 1.6)):
    # COLOR_0 per face corner = face colour (sRGB -> linear) x AO x a soft bottom-to-top gradient on paint.
    verts, polys = [], []
    for o in objs:
        me = o.data
        off = len(verts)
        verts += [o.matrix_world @ v.co for v in me.vertices]
        polys += [[off + i for i in p.vertices] for p in me.polygons if MAT_NAMES[p.material_index] != "glass"]
    g = len(verts)
    verts += [Vector((-20, -0.001, -20)), Vector((20, -0.001, -20)), Vector((20, -0.001, 20)), Vector((-20, -0.001, 20))]
    polys.append([g, g + 1, g + 2, g + 3])
    tree = BVHTree.FromPolygons(verts, polys)
    dirs = []
    for i in range(rays):
        zz = (i + 0.5) / rays
        a = i * 2.399963
        rr = math.sqrt(1 - zz * zz)
        dirs.append(Vector((math.cos(a) * rr, math.sin(a) * rr, zz)))
    for o in objs:
        me = o.data
        fcol = me.attributes["fcol"]
        rot = o.matrix_world.to_3x3()
        # Per-vertex AO (vertex normal, ray start lifted off the surface so neighbouring facets don't self-shadow),
        # then smoothed along edges: booleans leave uneven triangles that per-corner AO turns into speckle.
        ao = []
        for v in me.vertices:
            n = (rot @ v.normal).normalized()
            co = o.matrix_world @ v.co
            t = n.orthogonal().normalized()
            b = n.cross(t)
            hit = 0
            for d in dirs:
                w = t * d.x + b * d.y + n * d.z
                if tree.ray_cast(co + n * 0.008, w, dist)[0] is not None:
                    hit += 1
            ao.append(hit / rays)
        nb = [[] for _ in me.vertices]
        for e in me.edges:
            a, b_ = e.vertices
            nb[a].append(b_)
            nb[b_].append(a)
        for _ in range(3):
            ao = [0.5 * ao[i] + 0.5 * (sum(ao[j] for j in nb[i]) / len(nb[i]) if nb[i] else ao[i]) for i in range(len(ao))]
        att = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        for p in me.polygons:
            base = srgb(fcol.data[p.index].value)
            paint = MAT_NAMES[p.material_index] == "paint"
            for li, vi in zip(p.loop_indices, p.vertices):
                a = 1 - strength * ao[vi]
                if paint:
                    a *= lerp(grad[0], grad[1], smoothstep(grad[2], grad[3], (o.matrix_world @ me.vertices[vi].co).y))
                att.data[li].color = (base[0] * a, base[1] * a, base[2] * a, 1)
        me.color_attributes.active_color = att
        me.attributes.remove(fcol)


def empty(name, pos, rot_x=0.0):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.15
    e.location = Vector(pos)
    e.rotation_euler = (rot_x, 0, 0)
    bpy.context.scene.collection.objects.link(e)
    return e


def to_blender(objs):
    for o in objs:
        if o.type == "MESH":
            loc = o.location.copy()
            o.data.transform(GAME_TO_BL)
            o.location = GAME_TO_BL @ loc
        else:
            # empties: location converted; rot_x stored in game convention (tilt about x) is the same in Blender
            o.location = GAME_TO_BL @ o.location


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
        export_texcoords=False, export_normals=True, export_vertex_color="ACTIVE", export_cameras=False,
        export_lights=False, export_extras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_color_quantization=8,
    )


def tri_count(objs):
    return sum(len(p.vertices) - 2 for o in objs if o.type == "MESH" for p in o.data.polygons)


# ---------------------------------------------------------------- studio renders (review only)
def studio(views, out_dir, prefix, paint_hex=0xf2f1ec, size=(1184, 864), lens=70, target=(0, 0.85, 0.1)):
    import os
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = 0.0
    w = bpy.data.worlds.new("w")
    sc.world = w
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.74, 0.75, 0.77, 1)
    bg.inputs[1].default_value = 0.75
    for m in bpy.data.materials:
        if m.name not in MAT_NAMES:
            continue
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        if m.name in ("paint", "baked", "glass"):
            vc = nt.nodes.new("ShaderNodeVertexColor")
            vc.layer_name = "Col"
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs["Factor"].default_value = 1
            mix.inputs[7].default_value = (srgb(paint_hex) if m.name == "paint" else list(b.inputs["Base Color"].default_value)[:3]) + [1]
            nt.links.new(vc.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        if m.name == "paint":
            b.inputs["Coat Weight"].default_value = 0.4
        if m.name == "glass":
            b.inputs["Alpha"].default_value = 0.7
            m.surface_render_method = "BLENDED"
    gm = bpy.data.materials.new("groundm")
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.43, 0.45, 1)
    ground = bpy.data.objects.new("ground", bpy.data.meshes.new("ground"))
    ground.data.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
    ground.data.materials.append(gm)
    sc.collection.objects.link(ground)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.6
    sun.data.angle = math.radians(25)
    sun.rotation_euler = (math.radians(35), 0, math.radians(160))
    sc.collection.objects.link(sun)
    fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "AREA"))
    fill.data.energy = 900
    fill.data.size = 6
    fill.location = GAME_TO_BL @ Vector((6, 5, 6))
    fill.rotation_euler = (fill.location * -1).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(fill)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = lens
    tgt = GAME_TO_BL @ Vector(target)
    for tag, eye in views:
        cam.location = GAME_TO_BL @ Vector(eye)
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out_dir, f"{prefix}_{tag}.png")
        bpy.ops.render.render(write_still=True)
