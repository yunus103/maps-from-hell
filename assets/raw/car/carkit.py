# Shared helpers for the car build scripts (game coords: x = driver side, y = up, z = forward).
import bpy, bmesh, math

def P(x, y, z):
    return (x, -z, y)


def srgb(h):
    c = [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]


MATS = {}


def mat(name, hexc, rough=0.8, metal=0.0, double=False, emit=False, alpha=1.0):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = srgb(hexc)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = srgb(hexc)
        b.inputs["Emission Strength"].default_value = 1.5
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    m.use_backface_culling = not double
    m.diffuse_color = srgb(hexc)
    MATS[name] = m


class B:
    def __init__(s):
        s.v, s.f, s.m, s.mats = [], [], [], []

    def mi(s, name):
        if name not in s.mats:
            s.mats.append(name)
        return s.mats.index(name)

    def prism(s, r0, r1, m, caps=True):
        n = len(r0)
        base = len(s.v)
        s.v += [P(*p) for p in r0] + [P(*p) for p in r1]
        k = s.mi(m)
        if caps:
            s.f.append([base + i for i in range(n)][::-1])
            s.f.append([base + n + i for i in range(n)])
            s.m += [k, k]
        for i in range(n):
            j = (i + 1) % n
            s.f.append([base + i, base + j, base + n + j, base + n + i])
            s.m.append(k)

    def quad(s, pts, m):
        base = len(s.v)
        s.v += [P(*p) for p in pts]
        s.f.append(list(range(base, base + len(pts))))
        s.m.append(s.mi(m))

    def box(s, x0, x1, y0, y1, z0, z1, m):
        s.prism([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
                [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], m)

    def boxm(s, x0, x1, y0, y1, z0, z1, m):
        # Box plus its mirror across x = 0.
        s.box(x0, x1, y0, y1, z0, z1, m)
        s.box(-x1, -x0, y0, y1, z0, z1, m)

    def hexa(s, bottom, top, m):
        s.prism(bottom, top, m)

    def prism_x(s, prof, x0, x1, m):
        s.prism([(x0, y, z) for z, y in prof], [(x1, y, z) for z, y in prof], m)

    def cyl(s, c, r, h0, h1, seg, m, axis="x", rot=0.0):
        cx, cy, cz = c
        r0, r1 = [], []
        for i in range(seg):
            a = rot + 2 * math.pi * i / seg
            u, w = r * math.cos(a), r * math.sin(a)
            if axis == "x":
                r0.append((cx + h0, cy + u, cz + w)); r1.append((cx + h1, cy + u, cz + w))
            elif axis == "y":
                r0.append((cx + u, cy + h0, cz + w)); r1.append((cx + u, cy + h1, cz + w))
            else:
                r0.append((cx + u, cy + w, cz + h0)); r1.append((cx + u, cy + w, cz + h1))
        s.prism(r0, r1, m)

    def beam(s, a, b, w, d, m):
        ax = [b[i] - a[i] for i in range(3)]
        L = math.sqrt(sum(t * t for t in ax))
        ax = [t / L for t in ax]
        ref = (0, 1, 0) if abs(ax[1]) < 0.9 else (1, 0, 0)
        u = [ax[1] * ref[2] - ax[2] * ref[1], ax[2] * ref[0] - ax[0] * ref[2], ax[0] * ref[1] - ax[1] * ref[0]]
        ul = math.sqrt(sum(t * t for t in u)); u = [t / ul for t in u]
        v = [ax[1] * u[2] - ax[2] * u[1], ax[2] * u[0] - ax[0] * u[2], ax[0] * u[1] - ax[1] * u[0]]
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ring = lambda p: [tuple(p[i] + cu * u[i] * w / 2 + cv * v[i] * d / 2 for i in range(3)) for cu, cv in corners]
        s.prism(ring(a), ring(b), m)

    def sphere(s, c, r, seg, rings, m, sy=1.0):
        base = len(s.v)
        k = s.mi(m)
        s.v.append(P(c[0], c[1] - r * sy, c[2]))
        for j in range(1, rings):
            phi = math.pi * j / rings
            for i in range(seg):
                a = 2 * math.pi * i / seg
                s.v.append(P(c[0] + r * math.sin(phi) * math.cos(a), c[1] - r * sy * math.cos(phi), c[2] + r * math.sin(phi) * math.sin(a)))
        top = len(s.v)
        s.v.append(P(c[0], c[1] + r * sy, c[2]))
        ring = lambda j, i: base + 1 + (j - 1) * seg + (i % seg)
        for i in range(seg):
            s.f.append([base, ring(1, i + 1), ring(1, i)]); s.m.append(k)
            s.f.append([top, ring(rings - 1, i), ring(rings - 1, i + 1)]); s.m.append(k)
        for j in range(1, rings - 1):
            for i in range(seg):
                s.f.append([ring(j, i), ring(j, i + 1), ring(j + 1, i + 1), ring(j + 1, i)]); s.m.append(k)

    def torus(s, c, R, r, seg, tseg, m, tilt):
        # Ring in the x/y plane tilted back about x by `tilt`, centred at c.
        base = len(s.v)
        k = s.mi(m)
        ct, st = math.cos(tilt), math.sin(tilt)
        for i in range(seg):
            a = 2 * math.pi * i / seg
            for j in range(tseg):
                b = 2 * math.pi * j / tseg
                rr = R + r * math.cos(b)
                x, y, z = rr * math.cos(a), rr * math.sin(a), r * math.sin(b)
                s.v.append(P(c[0] + x, c[1] + y * ct - z * st, c[2] + y * st + z * ct))
        idx = lambda i, j: base + (i % seg) * tseg + (j % tseg)
        for i in range(seg):
            for j in range(tseg):
                s.f.append([idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)]); s.m.append(k)


EXPORT = []


def obj(name, b, origin=(0, 0, 0), closed=True, export=True):
    me = bpy.data.meshes.new(name)
    o = P(*origin)
    me.from_pydata([(v[0] - o[0], v[1] - o[1], v[2] - o[2]) for v in b.v], [], b.f)
    for n in b.mats:
        me.materials.append(MATS[n])
    for i, p in enumerate(me.polygons):
        p.material_index = b.m[i]
    if closed:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = o
    bpy.context.scene.collection.objects.link(ob)
    if export:
        EXPORT.append(ob)
    return ob
