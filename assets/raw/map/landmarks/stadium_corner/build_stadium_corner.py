# The Kadırgalar / Bayıldım hairpin opposite the stadium: asphalt carriageway with markings through the bend, a kerbed
# planted island with a retaining wall between the two streets, and the lower tip of Maçka Demokrasi Parkı inside the
# loop. Builds from scratch (deterministic) and writes stadium_corner.blend (LM_VIS / LM_COL) + patch.json:
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/stadium_corner/build_stadium_corner.py
# Plan (centrelines, kerb lines, heights): corner_plan.py. Signs: make_atlas.py -> atlas/slot14.png.
# Everything replaced is taken out of the shipped tile meshes by triangle centre (patch.json face_clear); a triangle
# crossing the south-east end of the island (avenue station S0) is removed too and its outer part put back here.
import ast
import math
import os
import random
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path[:0] = [os.path.join(ROOT, "tools", "map"), HERE]
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from mathutils.geometry import delaunay_2d_cdt, tessellate_polygon  # noqa: E402

import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
import kit_modules as KM  # noqa: E402
import kit_modules2 as KM2  # noqa: E402
import kit_modules3 as KM3  # noqa: E402
import corner_plan as C  # noqa: E402
from corner_plan import CURB, E16, E17, E18, S0, SR, S_WALL, W, dist_poly, inside, island_z, lerp, smooth, z17  # noqa: E402

G, Fr = kit_lib.G, kit_lib.Fr
TILES_DIR = os.path.join(ROOT, "assets", "raw", "map", "landmarks", "_baseline", "public", "map", "besiktas", "tiles")
DRESSED = os.path.join(ROOT, "assets", "raw", "map", "besiktas", "besiktas_dressed.blend")
RNG = random.Random(1918)
SLOT = 14
RECT = next(ast.literal_eval(n.value) for n in ast.parse(open(os.path.join(HERE, "make_atlas.py"), encoding="utf-8").read()).body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "RECTS")
UP = Vector((0, 0, 1))


# ------------------------------------------------------------------ shipped geometry
def mesh_tris(ob):
    me = ob.data
    me.calc_loop_triangles()
    mw = ob.matrix_world
    uv = me.uv_layers.active.data if me.uv_layers else None
    ca = me.color_attributes[0] if len(me.color_attributes) else None
    co = [tuple(mw @ v.co) for v in me.vertices]
    out = []
    for t in me.loop_triangles:
        col = None
        if ca:
            col = [tuple(ca.data[l if ca.domain == "CORNER" else me.loops[l].vertex_index].color) for l in t.loops]
        out.append(([co[i] for i in t.vertices], [tuple(uv[l].uv) for l in t.loops] if uv else None, col))
    return out


def shipped(names, suffix=""):
    out = {n: [] for n in names}
    for key in ("-3_0", "-3_-1", "-4_0", "-4_-1"):
        path = os.path.join(TILES_DIR, f"{key}{suffix}.glb")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=path)
        for ob in bpy.data.objects:
            n = ob.name.split(".")[0]
            if ob.type == "MESH" and n in out:
                out[n] += mesh_tris(ob)
    return out


def scene_faces(name):
    """World-space faces of a dressed-scene object (COL_ rules are applied to these, not to the tiles)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(DRESSED, link=False) as (src, dst):
        dst.objects = [name]
    ob = dst.objects[0]
    mw = ob.matrix_world
    co = [tuple(mw @ v.co) for v in ob.data.vertices]
    return [[co[i] for i in p.vertices] for p in ob.data.polygons]


def centre(pts):
    return tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))


def clip_outer(pts, attrs):
    """Part of a polygon on the south-east side of S0 (kept pavement), attributes interpolated."""
    out = []
    n = len(pts)
    val = [S0 - SR(p)[0] for p in pts]
    for i in range(n):
        j = (i + 1) % n
        if val[i] >= 0:
            out.append((pts[i], attrs[i] if attrs else None))
        if (val[i] >= 0) != (val[j] >= 0):
            t = val[i] / (val[i] - val[j])
            mix = lambda a, b: tuple(lerp(x, y, t) for x, y in zip(a, b))
            out.append((mix(pts[i], pts[j]), tuple(mix(a, b) for a, b in zip(attrs[i], attrs[j])) if attrs else None))
    return out


FACE_CLEAR = []


def clear(name, poly):
    FACE_CLEAR.append({"object": name, "poly": [[round(x, 3), round(y, 3)] for x, y in poly]})


def clear_one(name, c):
    clear(name, [(c[0] - 0.02, c[1] - 0.02), (c[0] + 0.02, c[1] - 0.02), (c[0] + 0.02, c[1] + 0.02), (c[0] - 0.02, c[1] + 0.02)])


def carve(name, faces, region, g=None):
    """Clears the faces with their centre in region; faces crossing S0 go completely and their outer part is
    returned (and pushed to g with its own UV and colour)."""
    clear(name, region)
    rest = []
    zone = None
    n_in = 0
    for pts, uvs, cols in faces:
        c = centre(pts)
        s = [SR(p)[0] for p in pts]
        hit = inside(c, region)
        n_in += hit
        if not hit:
            if max(s) < S0 + 0.02 or min(s) > S0:
                continue
            q = SR(c)
            if not (1.5 < q[1] < 13.0 and abs(q[0] - S0) < 12):
                continue
            clear_one(name, c)
        if min(s) < S0 - 0.005:
            part = clip_outer(pts, list(zip(uvs, cols)) if uvs else None)
            if len(part) >= 3:
                rest.append([p for p, _ in part])
                if g is not None:
                    g._push([p for p, _ in part], [a[0] for _, a in part], [a[1] for _, a in part], 0, False)
    print(f"carve {name}: {n_in} faces in the region, {len(rest)} outer parts kept")
    assert n_in, name
    return rest


# ------------------------------------------------------------------ builders
def flat(g, pts, sw, shade=1.0):
    pts = [tuple(p) for p in pts]
    a = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    g.face(pts if a > 0 else pts[::-1], sw, None, (0.0, 1.0), shade)


def tile_uv(tile, fu, fv, inset=1.5):
    x, y, n, _ = kit_lib.TILES[tile]
    return ((x + inset + fu * (n - 2 * inset)) / kit_lib.AW, (y + inset + fv * (n - 2 * inset)) / kit_lib.AH)


def clip_axis(poly, axis, val, ge):
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        ia, ib = (a[axis] >= val, b[axis] >= val) if ge else (a[axis] <= val, b[axis] <= val)
        if ia:
            out.append(a)
        if ia != ib:
            t = (val - a[axis]) / (b[axis] - a[axis])
            out.append(tuple(lerp(x, y, t) for x, y in zip(a, b)))
    return out


def tiled(g, poly, uvw, tile, step, shade=1.0, nrm=None):
    """Planar polygon with a seamless atlas tile. uvw: (u, v) in metres per vertex; split on the tile grid."""
    pts = [tuple(p) + tuple(q) for p, q in zip(poly, uvw)]
    us, vs = [p[3] for p in pts], [p[4] for p in pts]
    for i in range(math.floor(min(us) / step + 1e-6), math.ceil(max(us) / step - 1e-6)):
        for j in range(math.floor(min(vs) / step + 1e-6), math.ceil(max(vs) / step - 1e-6)):
            q = pts
            for ax, v, ge in ((3, i * step, True), (3, (i + 1) * step, False), (4, j * step, True), (4, (j + 1) * step, False)):
                q = clip_axis(q, ax, v, ge)
                if len(q) < 3:
                    break
            if len(q) < 3:
                continue
            p3 = [p[:3] for p in q]
            nn = kit_lib.newell(p3)
            if math.sqrt(sum(x * x for x in nn)) < 1e-4:
                continue
            uv = [tile_uv(tile, min(max(p[3] / step - i, 0), 1), min(max(p[4] / step - j, 0), 1)) for p in q]
            if nrm is not None and sum(a * b for a, b in zip(nn, nrm)) < 0:
                p3, uv = p3[::-1], uv[::-1]
            sh = shade if callable(shade) else (lambda p: shade)
            g._push(p3, uv, [g._col(p, sh(p)) for p in p3], 0, False)


MASONRY = 2.6


def stone_wall(g, a, b, za0, za1, zb0, zb1, along, nrm, shade=0.97):
    """Vertical stretch of coursed stone from a to b (xy), bottom / top heights at both ends; `along` = metres so far."""
    ln = math.dist(a, b)
    if ln < 1e-3:
        return
    poly = [(a[0], a[1], za0), (b[0], b[1], zb0), (b[0], b[1], zb1), (a[0], a[1], za1)]
    # the setts tile has its courses along u: height -> u, length -> v
    uvw = [(za0, along), (zb0, along + ln), (zb1, along + ln), (za1, along)]
    lo = lambda p: lerp(za0, zb0, min(max(math.dist(a, p[:2]) / ln, 0), 1))
    tiled(g, poly, uvw, "cobble", MASONRY, lambda p: shade * (0.8 + 0.2 * smooth(0.0, 0.55, p[2] - lo(p))), nrm)


def area2(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))


def ccw(poly):
    return poly if area2(poly) > 0 else poly[::-1]


def inset(poly, d):
    """Mitred offset of a ccw ring towards its inside; d = one distance or one per vertex."""
    n = len(poly)
    out = []
    for i in range(n):
        p, q, r = Vector(poly[i - 1][:2]), Vector(poly[i][:2]), Vector(poly[(i + 1) % n][:2])
        e0, e1 = (q - p).normalized(), (r - q).normalized()
        n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))
        m = (n0 + n1).normalized()
        k = max(0.45, m.dot(n1))
        dd = d[i] if isinstance(d, (list, tuple)) else d
        out.append(tuple(q + m * dd / k))
    return out


def cdt(outer, holes=(), extra=(), lines=()):
    """Triangles (as xy points) of a polygon with holes; extra = interior points, lines = polylines kept as edges."""
    pts, edges = [], []
    for ring in (outer, *holes):
        b = len(pts)
        pts += [Vector(p[:2]) for p in ring]
        edges += [(b + i, b + (i + 1) % len(ring)) for i in range(len(ring))]
    for ln in lines:
        b = len(pts)
        pts += [Vector(p[:2]) for p in ln]
        edges += [(b + i, b + i + 1) for i in range(len(ln) - 1)]
    pts += [Vector(p[:2]) for p in extra]
    v, _, f, *_ = delaunay_2d_cdt(pts, edges, [], 0, 1e-4)
    out = []
    for t in f:
        for tri in ([t] if len(t) == 3 else [(t[0], t[k], t[k + 1]) for k in range(1, len(t) - 1)]):
            q = [tuple(v[i]) for i in tri]
            c = centre([(x, y, 0) for x, y in q])
            if abs(area2(q)) > 1e-5 and inside(c, outer) and not any(inside(c, h) for h in holes):
                out.append(ccw(q))
    return out


def noise(x, y):
    return 0.5 + 0.25 * (math.sin(x * 0.61 + 1.7 * math.sin(y * 0.33)) + math.sin(y * 0.53 - 1.3 * math.sin(x * 0.27)))


def leaf(g, c, d, size, roll, tint, k):
    """Kit leaf card (kit_modules.leaf_card_lit); its back sits 4 mm behind, an exact reversed copy gets welded away."""
    h = G()
    KM.leaf_card_lit(h, c, d, size, roll, lambda p: tuple(k(p) * t for t in tint) + (1.0,))
    off = Vector(d).normalized() * -0.004
    h.v[4:8] = [tuple(Vector(v) + off) for v in h.v[4:8]]
    g.merge(h, lambda v: Vector(v))


def clump(g, c, r, sz, n, tint, lo=0.72, hi=1.22):
    """Leafy ball: a small dark core hidden by n leaf cards round it, lit towards the top."""
    c = Vector(c)
    b = len(g.v)
    g.sphere(tuple(c), r * 0.5, 5, 3, "plant_dark", sz=sz, zr=(c.z - r, c.z + r))
    for i in range(b, len(g.col)):
        t = smooth(-r, r, g.v[i][2] - c.z)
        g.col[i] = tuple(x * lerp(0.45, 0.8, t) for x in tint) + (1.0,)
    k = lambda p: lerp(lo, hi, smooth(-r * sz, r * sz, p.z - c.z))
    for i in range(n):
        th = 2 * math.pi * (i * 0.618 + RNG.uniform(-0.08, 0.08))
        zz = lerp(-0.7, 0.95, (i + 0.5) / n)
        w = math.sqrt(max(0.0, 1 - zz * zz))
        d = Vector((math.cos(th) * w, math.sin(th) * w, zz))
        leaf(g, c + Vector((d.x, d.y, d.z * sz)) * r * 0.66, d + Vector((0, 0, 0.15)), r * RNG.uniform(1.2, 1.5), RNG.uniform(0, 3.1), tint, k)


GREENS = ((1.0, 1.0, 0.95), (0.9, 1.0, 0.9), (1.14, 1.08, 0.8), (0.82, 0.93, 0.88), (1.2, 1.06, 0.72))


def shrub(g, x, y, z, r, tint=None, n=5):
    clump(g, (x, y, z + r * 0.55), r, 0.8, n, tint or RNG.choice(GREENS))


def park_tree(g, x, y, z, h, r, cards=8):
    """Broad deciduous tree, ~400 triangles."""
    tint = RNG.choice(GREENS)
    lean = Vector((RNG.uniform(-0.25, 0.25), RNG.uniform(-0.25, 0.25), 0))
    fork = z + h * RNG.uniform(0.34, 0.4)
    top = Vector((x, y, fork)) + lean
    tr = 0.05 + h * 0.022
    a = [(x + tr * 1.35 * math.cos(q), y + tr * 1.35 * math.sin(q), z - 0.4) for q in (i * math.pi / 3 for i in range(6))]
    b = [(top.x + tr * 0.8 * math.cos(q), top.y + tr * 0.8 * math.sin(q), top.z) for q in (i * math.pi / 3 for i in range(6))]
    g.prism(a, b, "wood_mid", caps=False, smooth_=True)
    a0 = RNG.uniform(0, 6.28)
    lobes = RNG.choice((3, 4, 4))
    spread = RNG.uniform(0.5, 0.66)
    for i in range(lobes):
        t = a0 + i * 2 * math.pi / lobes + RNG.uniform(-0.35, 0.35)
        c = Vector((x + math.cos(t) * r * spread, y + math.sin(t) * r * spread, z + h * RNG.uniform(0.52, 0.72))) + lean
        g.beam(tuple(top - UP * 0.15), tuple(c), tr * 0.7, tr * 0.7, "wood_dark")
        clump(g, c, r * RNG.uniform(0.46, 0.7), RNG.uniform(0.72, 0.95), cards, tint, 0.68, 1.2)
    k = r * RNG.uniform(0.56, 0.74)
    clump(g, Vector((x + RNG.uniform(-0.2, 0.2) * r, y + RNG.uniform(-0.2, 0.2) * r, z + h - k * 0.8)) + lean, k, RNG.uniform(0.8, 1.0), cards, tint, 0.85, 1.3)


def stone_pine(g, x, y, z, h, r):
    """Umbrella pine: tall bare trunk, flat dark crown."""
    tint = (0.72, 0.86, 0.74)
    top = Vector((x + RNG.uniform(-0.6, 0.6), y + RNG.uniform(-0.6, 0.6), z + h * 0.76))
    g.prism([(x + 0.24 * math.cos(q), y + 0.24 * math.sin(q), z - 0.4) for q in (i * math.pi / 3 for i in range(6))],
            [(top.x + 0.13 * math.cos(q), top.y + 0.13 * math.sin(q), top.z) for q in (i * math.pi / 3 for i in range(6))],
            "wood_dark", caps=False, smooth_=True)
    a0 = RNG.uniform(0, 6.28)
    for i in range(5):
        t = a0 + i * 2 * math.pi / 5
        c = top + Vector((math.cos(t) * r * 0.62, math.sin(t) * r * 0.62, h * 0.12))
        g.beam(tuple(top - UP * 0.4), tuple(c - UP * 0.2), 0.1, 0.1, "wood_dark")
        clump(g, c, r * 0.5, 0.5, 7, tint, 0.72, 1.25)
    clump(g, top + UP * h * 0.17, r * 0.6, 0.5, 8, tint, 0.9, 1.35)


def cypress(g, x, y, z, h, r):
    tint = (0.62, 0.8, 0.66)
    g.cyl(x, y, z - 0.3, z + 0.7, 0.12, 5, "wood_dark", caps=False)
    n = 5
    for i in range(n):
        t = i / (n - 1)
        rr = r * (1.0 - 0.72 * t) * (0.82 if i == 0 else 1.0)
        clump(g, (x, y, z + 0.6 + rr * 1.2 + (h - 1.4) * t * 0.86), rr, 1.55, 6, tint, 0.62, 1.08)


def coping(g, ring_o, ring_i, z, closed=False, th=0.11, sw="stone_light"):
    """Coping stones over a wall: ring_o / ring_i = outer and inner edge (xy), z = wall top per station."""
    n = len(ring_o)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        a, b, c, d = ring_o[i], ring_o[j], ring_i[j], ring_i[i]
        za, zb = z[i], z[j]
        zr = (min(za, zb) - 0.5, max(za, zb) + th)
        up = [(a[0], a[1], za + th), (b[0], b[1], zb + th), (c[0], c[1], zb + th), (d[0], d[1], za + th)]
        g.face(up, sw, (0, 0, 1), zr, 1.0)
        m_o = (a[0] + b[0] - c[0] - d[0], a[1] + b[1] - c[1] - d[1], 0)
        g.face([(a[0], a[1], za), (b[0], b[1], zb), (b[0], b[1], zb + th), (a[0], a[1], za + th)], sw, m_o, zr, 0.9)
        g.face([(d[0], d[1], za), (c[0], c[1], zb), (c[0], c[1], zb + th), (d[0], d[1], za + th)], sw, tuple(-x for x in m_o), zr, 0.9)
        g.face([(a[0], a[1], za), (b[0], b[1], zb), (c[0], c[1], zb), (d[0], d[1], za)], sw, (0, 0, -1), zr, 0.6)


def pier(g, col, x, y, u, hx, z0, z1, lamp=False):
    n = (-u[1], u[0])
    q = [(x + u[0] * a * hx + n[0] * b * hx, y + u[1] * a * hx + n[1] * b * hx) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        nrm = ((a[0] + b[0]) / 2 - x, (a[1] + b[1]) / 2 - y, 0)
        stone_wall(g, a, b, z0, z1, z0, z1, i * 2 * hx, nrm, 1.0)
    o = [(x + (p[0] - x) * 1.16, y + (p[1] - y) * 1.16) for p in q]
    g.prism([(p[0], p[1], z1) for p in o], [(p[0], p[1], z1 + 0.13) for p in o], "stone_light")
    if lamp:
        g.cyl(x, y, z1 + 0.13, z1 + 0.35, 0.05, 6, "black")
        g.sphere((x, y, z1 + 0.53), 0.2, 8, 6, "lamp")
        g.cyl(x, y, z1 + 0.7, z1 + 0.76, 0.12, 6, "black")
    col.prism(q, z0, z1 + 0.13)


def bollard(g, col, x, y, z):
    g.cyl(x, y, z - 0.05, z + 0.78, 0.08, 7, "black")
    g.sphere((x, y, z + 0.8), 0.09, 7, 3, "black")
    g.cyl(x, y, z + 0.56, z + 0.64, 0.086, 7, "yellow")
    col.box((x, y), (1, 0), 0.08, 0.08, z - 0.1, z + 0.85)


def board(g, c, n, w, h, rect, flip=False, both=False, back="steel"):
    """Sign plate centred on c facing n (horizontal), 4 cm thick, art on the front (and the back if both)."""
    n = Vector((n[0], n[1], 0)).normalized()
    c = Vector(c)
    r = Vector((-n.y, n.x, 0))    # the reader's right
    x, y, rw, rh = rect
    art = (x + rw, y, -rw, rh) if flip else rect
    P = lambda a, b, d: tuple(c + r * a * w / 2 + UP * b * h / 2 + n * d)
    lm_lib.lm_quad(g, [P(-1, -1, 0.032), P(1, -1, 0.032), P(1, 1, 0.032), P(-1, 1, 0.032)], SLOT, art)
    if both:
        lm_lib.lm_quad(g, [P(1, -1, -0.032), P(-1, -1, -0.032), P(-1, 1, -0.032), P(1, 1, -0.032)], SLOT, art)
    ring = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    g.prism([P(a, b, -0.02) for a, b in ring], [P(a, b, 0.02) for a, b in ring], back)


def globe_lamp(g, col, x, y, z):
    g.cyl(x, y, z - 0.3, z + 3.2, 0.06, 6, "black")
    g.cyl(x, y, z - 0.3, z + 0.35, 0.12, 6, "black")
    g.sphere((x, y, z + 3.42), 0.24, 8, 6, "lamp")
    g.cyl(x, y, z + 3.62, z + 3.7, 0.15, 6, "black")
    col.box((x, y), (1, 0), 0.08, 0.08, z - 0.3, z + 3.2)


def mount(g, part, F, z, keep=None):
    """Put a kit piece (front on y = 0, facing -y) onto wall frame F at height z; keep(points) picks its faces."""
    if keep:
        sel = [i for i, f in enumerate(part.f) if keep([part.v[k] for k in f])]
        part.f, part.slot, part.sm = ([a[i] for i in sel] for a in (part.f, part.slot, part.sm))
    g.merge(part, lambda v: F.o + F.u * v.x - F.n * v.y + UP * (z + v.z))


def unstick(part):
    """The kit lays lettering, sign art and number plates 1 mm over their boards and lets a shop's sill share its plinth's
    top: pull them 2 cm apart."""
    for f, slot in zip(part.f, part.slot):
        q = [Vector(part.v[k]) for k in f]
        d = Vector()
        if slot in (1, 3) or all(abs(p.y + 0.031) < 1e-4 for p in q):
            d = (q[1] - q[0]).cross(q[2] - q[0]).normalized() * 0.02
        elif all(abs(p.z - 0.5) < 1e-4 and p.y > -0.051 for p in q):
            d = UP * -0.02
        for k, p in zip(f, q):
            part.v[k] = tuple(p + d)
    return part


def place(g, part, x, y, z, look):
    """Free-standing kit piece whose front (-y) looks along `look`."""
    u = Vector((-look[1], look[0], 0))
    mount(g, part, Fr((x, y, 0), u), z)


def flower_bed(g, c, r, z, k=1.0):
    """Round bed: stone rim, dark soil dome, flowers in rings."""
    n = 9
    ring = [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * k * math.sin(2 * math.pi * i / n)) for i in range(n)]
    rin = inset(ring, 0.16)
    zs = [z(p) for p in ring]
    for i in range(n):
        j = (i + 1) % n
        a, b, d, e = ring[i], ring[j], rin[j], rin[i]
        g.face([(*a, zs[i] - 0.15), (*b, zs[j] - 0.15), (*b, zs[j] + 0.2), (*a, zs[i] + 0.2)], "stone", (b[1] - a[1], a[0] - b[0], 0), None, 0.9)
        flat(g, [(*a, zs[i] + 0.2), (*b, zs[j] + 0.2), (*d, zs[j] + 0.2), (*e, zs[i] + 0.2)], "stone_light", 0.98)
        g.face([(*e, zs[i] + 0.12), (*d, zs[j] + 0.12), (*c, z(c) + 0.36)], "plant_dark", (0, 0, 1), None, 0.8, smooth_=True)
        g.face([(*d, zs[j] + 0.1), (*e, zs[i] + 0.1), (*e, zs[i] + 0.2), (*d, zs[j] + 0.2)], "stone", (a[1] - b[1], b[0] - a[0], 0), None, 0.7)
    for q, m, sw in ((0.72, 9, "flower_red"), (0.4, 5, "flower_yel"), (0.0, 1, "flower_pink")):
        for i in range(m):
            a = 2 * math.pi * (i + 0.3 * q) / m
            p = (c[0] + (r - 0.16) * q * math.cos(a), c[1] + (r - 0.16) * q * k * math.sin(a))
            g.sphere((*p, lerp(z(c) + 0.44, z(p) + 0.26, q)), 0.15, 5, 3, sw, sz=0.85)


def post(g, col, x, y, z0, z1, r=0.035):
    g.cyl(x, y, z0, z1, r, 6, "metal")
    col.box((x, y), (1, 0), r, r, z0, z1)


# ------------------------------------------------------------------ carriageway
def inner_edge(s, h):
    """Lateral of Bayıldım's asphalt edge on the island side: h, or just under the island's kerb where that is nearer."""
    def free(l):
        q = SR(E18.at(s, l))
        return not (S0 < q[0] < S_WALL and s > 30) or q[1] >= C.kerb_b(q[0]) - 0.15
    if free(-h):
        return -h
    lo, hi = -h, -2.0
    for _ in range(24):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if free(m) else (m, hi)
    return hi


BEND, BEND_L = (14.0, 35.0), 3.0     # inside of the bend: the half width is larger than the radius, rays would cross


def ribbon(g, e, s0, s1, tile, h, h_out):
    step = kit_lib.TILES[tile][3]
    st = sorted({s0, s1, *(s for s in e.s if s0 + 0.05 < s < s1 - 0.05), *BEND, *frange(30.0, 100.0, 1.0)})
    st = [s for i, s in enumerate(st) if i == 0 or s - st[i - 1] > 0.02]
    for a, b in zip(st, st[1:]):
        # split across so the quads stay planar enough; neighbours share their vertices
        ins = (-BEND_L, -BEND_L) if BEND[0] <= a and b <= BEND[1] else (inner_edge(a, h), inner_edge(b, h))
        A, B = ([lo, lo / 2, 0.0, h_out / 2, h_out] for lo in ins)
        for i in range(4):
            q = [e.at(a, A[i]), e.at(b, B[i]), e.at(b, B[i + 1]), e.at(a, A[i + 1])]
            uvw = [(A[i] + 8, a), (B[i] + 8, b), (B[i + 1] + 8, b), (A[i + 1] + 8, a)]
            if abs(area2(q)) > 1e-3:
                tiled(g, q, uvw, tile, step, 1.0, (0, 0, 1))


def road_z(p):
    return E18.project(p)[2]


def offset_line(pts, d):
    """Open polyline moved by d to its left (mitred)."""
    out = []
    for i, q in enumerate(pts):
        dirs = [Vector((b[0] - a[0], b[1] - a[1])).normalized() for a, b in ((pts[i - 1], q), (q, pts[(i + 1) % len(pts)]))]
        e0, e1 = (dirs[0] if i else dirs[1]), (dirs[1] if i < len(pts) - 1 else dirs[0])
        n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))
        m = (n0 + n1).normalized()
        out.append((q[0] + m.x * d / max(0.5, m.dot(n1)), q[1] + m.y * d / max(0.5, m.dot(n1))))
    return out


def paint_line(g, pts, w, zf, sw="awn_white", dz=0.02):
    """Painted line along a polyline (xy), draped with zf."""
    lf, rt = ([(p[0], p[1], zf(p) + dz) for p in offset_line(pts, k * w / 2)] for k in (1, -1))
    for i in range(len(pts) - 1):
        flat(g, [rt[i], rt[i + 1], lf[i + 1], lf[i]], sw, 0.92)


def soft(pts, n=1):
    for _ in range(n):
        pts = C._round([p[:2] for p in pts])
    return pts


def lip(g, e, edge, ds, dl):
    """Strip that leaves an edge [(s, l), ...] of the ribbon with the ribbon's own vertices and dips 2 cm under the
    surface it meets: the two edges are split at different places, which shows as a dotted dark hairline otherwise."""
    for (s0, l0), (s1, l1) in zip(edge, edge[1:]):
        c = [(s0, l0, 0.0), (s1, l1, 0.0), (s1 + ds, l1 + dl, -0.02), (s0 + ds, l0 + dl, -0.02)]
        tiled(g, [e.at(s, l, z) for s, l, z in c], [(l + 8, s) for s, l, _ in c], "asphalt_4m", 4.0, 1.0, (0, 0, 1))


def resample(pts, step):
    out = [pts[0][:2]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, math.ceil(math.dist(a[:2], b[:2]) / step))
        out += [(lerp(a[0], b[0], k / n), lerp(a[1], b[1], k / n)) for k in range(1, n + 1)]
    return out


def build_road(g, outline):
    a, b = 7.5, E18.L - 6.0
    ribbon(g, E18, a, b, "asphalt_4m", 5.12, 5.45)
    # inside of the bend: one surface between the ribbon and the island's tip, heights taken from its edge
    rim_s = [s for s in sorted({*BEND, *(s for s in E18.s if BEND[0] < s < BEND[1]), *frange(30.0, 100.0, 1.0)})
             if BEND[0] <= s <= BEND[1]]
    rim_s = [s for i, s in enumerate(rim_s) if i == 0 or s - rim_s[i - 1] > 0.02]
    rim = [E18.at(s, -BEND_L) for s in rim_s]
    ends = [E18.at(BEND[1], -5.12), E18.at(BEND[0], -5.12)]
    for t in cdt([p[:2] for p in rim + ends]):
        q = [min(rim + ends, key=lambda v: math.dist(p, v[:2])) for p in t]
        tiled(g, q, [(p[0] + 400, p[1] + 200) for p in q], "asphalt_4m", 4.0, 1.0, (0, 0, 1))
    lip(g, E18, [(s, -BEND_L) for s in rim_s], 0.0, -0.1)
    for s, ds, ls in ((BEND[1], -0.1, (0, 1)), (BEND[0], 0.1, (0, 1)), (a, -0.1, range(5)), (b, 0.1, range(5))):
        lo = inner_edge(s, 5.12)
        cross = (lo, lo / 2, 0.0, 5.45 / 2, 5.45)
        lip(g, E18, [(s, cross[k]) for k in ls], ds, 0.0)
    surf = BVHTree.FromPolygons([Vector(v) for v in g.v], g.f)

    def top_z(p):
        hit = surf.ray_cast(Vector((p[0], p[1], 9.0)), -UP)[0]
        return hit.z if hit else road_z(p)
    # 3 cm lower: asphalt under the seams with both junction discs and round the island's kerb, where the shipped
    # surfaces end short of the new edges
    for s in (a, b):
        q = [E18.at(s + d, l, -0.03) for d, l in ((-0.7, -4.9), (0.7, -4.9), (0.7, 5.4), (-0.7, 5.4))]
        tiled(g, q, [(p[0] + 400, p[1] + 200) for p in q], "asphalt_4m", 4.0, 1.0, (0, 0, 1))
    av, nose, tip, _ = outline
    run = [p for p in av if SR(p)[0] > S_WALL + 0.5] + nose + tip
    for i in range(len(run) - 1):
        p, q = run[i], run[i + 1]
        n0, n1 = (Vector((-(d[1] - c[1]), d[0] - c[0])).normalized() for c, d in ((run[max(k - 1, 0)], run[min(k + 1, len(run) - 1)]) for k in (i, i + 1)))
        z0, z1 = island_z(p) - CURB - 0.03, island_z(q) - CURB - 0.03     # n points to the carriageway
        f = [(p[0] - n0.x * 0.15, p[1] - n0.y * 0.15, z0), (q[0] - n1.x * 0.15, q[1] - n1.y * 0.15, z1),
             (q[0] + n1.x * 0.6, q[1] + n1.y * 0.6, z1), (p[0] + n0.x * 0.6, p[1] + n0.y * 0.6, z0)]
        tiled(g, f, [(v[0] + 400, v[1] + 200) for v in f], "asphalt_4m", 4.0, 1.0, (0, 0, 1))
    # centre line: solid through the bend, dashed on the leg
    paint_line(g, soft([E18.at(s, 0) for s in frange(11.0, 36.0, 1.0)], 2), 0.15, top_z)
    s = 40.0
    while s < b - 8:
        paint_line(g, [E18.at(q, 0)[:2] for q in frange(s, s + 3.0, 1.0)], 0.15, top_z)
        s += 7.5
    # edge lines: outer kerb, then the island side following the island's kerb
    paint_line(g, soft([E18.at(s, 4.55) for s in frange(10.0, b - 6.5, 1.0)]), 0.14, top_z)
    av, nose, tip, back = outline
    up0 = nose[-1]
    line = [(lerp(up0[0], tip[0][0], 0.3), lerp(up0[1], tip[0][1], 0.3))] + tip + back
    line = [p for i, p in enumerate(line) if i == 0 or math.dist(p, line[i - 1]) > 0.02]
    inner = soft(resample(offset_line(line, 0.45), 1.2))     # left of the run = the carriageway
    s_end = E18.project(line[-1])[0]
    inner += [E18.at(s, -4.55)[:2] for s in frange(s_end + 1.0, b - 6.5, 1.0)]
    paint_line(g, inner, 0.14, top_z)
    # give-way line where Bayıldım meets Kadırgalar (traffic leaving the bend keeps to the right = left of a -> b)
    l = 0.35
    while l < 4.4:
        flat(g, [E18.at(8.2, l, 0.02), E18.at(8.55, l, 0.02), E18.at(8.55, l + 0.45, 0.02), E18.at(8.2, l + 0.45, 0.02)], "awn_white", 0.92)
        l += 0.8
    # flush setts band where the asphalt starts / ends
    for e, s, h in ((E16, E16.L - 7.5, 4.95), (E18, b, 4.95)):
        for k in range(-11, 11):
            l0, l1 = k * h / 11, (k + 1) * h / 11
            flat(g, [e.at(s - 0.22, l0 + 0.02, 0.022), e.at(s + 0.22, l0 + 0.02, 0.022), e.at(s + 0.22, l1 - 0.02, 0.022), e.at(s - 0.22, l1 - 0.02, 0.022)],
                 "stone", 0.86 + 0.1 * ((k * 7) % 3) / 2)
    # manholes and kerb drains like the other streets
    for s, l in ((52.0, 1.9), (92.0, -1.7), (126.0, 1.8)):
        c = E18.at(s, l)
        ring = lambda r: [(p[0], p[1], top_z(p) + 0.014) for p in ((c[0] + r * math.cos(k * math.pi / 6), c[1] + r * math.sin(k * math.pi / 6)) for k in range(12))]
        a_, b_ = ring(0.36), ring(0.46)
        g.face(a_, "metal", (0, 0, 1), (0, 9))
        for k in range(12):
            flat(g, [a_[k], b_[k], b_[(k + 1) % 12], a_[(k + 1) % 12]], "steel", 0.9)
    for s in (12.0, 30.0, 47.0, 66.0, 86.0, 104.0, 122.0, 138.0):
        P = lambda ds, dl, dz: E18.at(s + ds, 4.7 + dl, dz)
        flat(g, [P(-0.45, -0.2, 0.01), P(0.45, -0.2, 0.01), P(0.45, 0.2, 0.01), P(-0.45, 0.2, 0.01)], "black", 0.8)
        for i in range(5):
            d = -0.36 + i * 0.18
            flat(g, [P(d - 0.03, -0.17, 0.022), P(d + 0.03, -0.17, 0.022), P(d + 0.03, 0.17, 0.022), P(d - 0.03, 0.17, 0.022)], "steel", 0.6)


def frange(a, b, step):
    n = max(1, round((b - a) / step))
    return [a + (b - a) * k / n for k in range(n + 1)]


def avenue_line(g, s0, s1, r_native):
    """The avenue's right-hand edge line again, pulled in where the island narrows the carriageway."""
    def r(s):
        edge = C.kerb_a(s) if s >= S0 else 5.99 + 0.36 * (S0 - s)
        bay = smooth(C.BAY[0] - 4.0, C.BAY[0], s) * (1 - smooth(C.BAY[1], C.BAY[1] + 4.0, s))
        return min(r_native, edge - 0.42) - 0.34 * bay
    zf = lambda p: z17(SR(p)[0])
    pts = [W(s0, r_native), W(60.0, r_native), W(100.0, r_native)] + [W(s, r(s)) for s in frange(103.0, C.BAY[0], 1.2)]
    paint_line(g, resample(pts, 6.0), 0.14, zf)
    paint_line(g, [W(s, r(s)) for s in frange(C.BAY[1], s1, 1.2)], 0.14, zf)
    s = C.BAY[0] + 0.5
    while s < C.BAY[1] - 0.5:            # broken line along the parking bay
        paint_line(g, [W(s, r(s)), W(s + 0.5, r(s + 0.5))], 0.14, zf)
        s += 1.0


# ------------------------------------------------------------------ island
def wall_hull(col, end0, end1):
    """Convex piece between two wall sections, a few mm short of its neighbours (the game welds touching pieces)."""
    col.hull([tuple(lerp(a[k], b[k], t) for k in range(3)) for a, b in zip(end0, end1) for t in (0.003, 0.997)])


def build_bed(g, col, pl):
    """Walled planting bed: stone wall with coping, soil mounded inside. Returns (outer ring, soil ring, soil height)."""
    if area2([p for p, _ in pl]) < 0:
        pl = pl[::-1]
    P0 = [p for p, _ in pl]
    keep = [r for _, r in pl]
    m = len(P0)
    zi = [island_z(p) for p in P0]
    # height over the pavement: parapet on the retaining side, low towards the return leg, seat height round the trees
    top = [z + (0.62 if r else lerp(0.40, 0.48, smooth(134, 142, SR(p)[0]))) for p, r, z in zip(P0, keep, zi)]
    low = [z17(SR(p)[0]) - 0.1 if r else z - 0.08 for p, r, z in zip(P0, keep, zi)]
    thick = [0.36 if r else 0.26 for r in keep]
    P1 = inset(P0, thick)
    along = 0.0
    for i in range(m):
        j = (i + 1) % m
        a, b = P0[i], P0[j]
        nrm = (b[1] - a[1], a[0] - b[0], 0)
        stone_wall(g, a, b, low[i], top[i], low[j], top[j], along, nrm)
        along += math.dist(a, b)
        c, d = P1[j], P1[i]                                  # inner face down to the soil
        g.face([(d[0], d[1], top[i] - 0.3), (c[0], c[1], top[j] - 0.3), (c[0], c[1], top[j]), (d[0], d[1], top[i])], "stone",
               (-nrm[0], -nrm[1], 0), None, 0.7)
    coping(g, inset(P0, -0.05), inset(P0, [t + 0.04 for t in thick]), top, closed=True, th=0.09)
    bed = inset(P0, [t - 0.02 for t in thick])

    def bz(p):
        d = dist_poly(p, P0 + P0[:1])
        w = [(1.0 / (0.05 + math.dist(p, q)) ** 2, z) for q, z in zip(P0, top)]
        return sum(a * z for a, z in w) / sum(a for a, _ in w) - 0.10 + 0.55 * smooth(0.25, 3.4, d)
    ss = [SR(p)[0] for p in P0]
    grid = []
    s = min(ss) + 0.6
    while s < max(ss):
        r = 5.2
        while r < 18:
            p = W(s + RNG.uniform(-0.2, 0.2), r + RNG.uniform(-0.2, 0.2))
            if inside(p, bed) and dist_poly(p, bed + bed[:1]) > 0.35:
                grid.append(p)
            r += 1.1
        s += 1.1
    for t in cdt(bed, extra=grid):
        q = [(p[0], p[1], bz(p)) for p in t]
        g.face(q, "plant", (0, 0, 1), (4.6, 7.0), 0.86 + 0.26 * noise(*centre(q)[:2]), smooth_=True)
    for t in cdt(P0):                                        # convex prisms, a few mm apart
        c = centre([(x, y, 0) for x, y in t])
        near = [top[min(range(m), key=lambda k: math.dist(p, P0[k]))] for p in t]
        zl = min(z17(min(SR(p)[0], E17.L)) for p in t) - 0.4
        q = [(lerp(c[0], x, 0.996), lerp(c[1], y, 0.996)) for x, y in t]
        col.hull([(*p, zl) for p in q] + [(*p, z + 0.09) for p, z in zip(q, near)])
    return P0, bed, bz


def build_island(g, col_g, col, outline):
    av, nose, tip, back = outline
    ring = av + nose + tip + back
    ring = [p for i, p in enumerate(ring) if math.dist(p, ring[i - 1]) > 0.02]
    assert area2(ring) < 0
    painted = {tuple(p) for p in nose + tip}
    retained = {tuple(p) for p in av if SR(p)[0] <= S_WALL}      # wall instead of a kerb
    ring = ring[::-1]                    # ccw
    n = len(ring)
    zt = [island_z(p) for p in ring]
    open_edge = lambda i: SR(ring[i])[0] < S0 + 0.05 and SR(ring[(i + 1) % n])[0] < S0 + 0.05
    strip = lambda p: tuple(p) in retained
    # kerb: face + top band; painted yellow / black round both noses
    band = inset(ring, 0.325)
    end = ring.index(tuple(back[-1]))
    band[end] = W(S0, C.kerb_b(S0) - 0.325)
    for i in range(n):
        j = (i + 1) % n
        a, b, c, d = ring[i], ring[j], band[j], band[i]
        if open_edge(i) or (strip(a) and strip(b)):
            continue
        e_o = (a[0] - d[0] + b[0] - c[0], a[1] - d[1] + b[1] - c[1], 0)
        onnose = tuple(a) in painted and tuple(b) in painted
        ln = max(1, round(math.dist(a, b) / 0.6)) if onnose else 1
        for k in range(ln):
            t0, t1 = k / ln, (k + 1) / ln
            A, B, D_, C_ = (tuple(lerp(p[m], q[m], t) for m in (0, 1)) for p, q, t in ((a, b, t0), (a, b, t1), (d, c, t0), (d, c, t1)))
            za, zb = lerp(zt[i], zt[j], t0), lerp(zt[i], zt[j], t1)
            sw_f, sw_t = ("yellow", "yellow") if onnose and (i + k) % 2 else ("metal", "metal") if onnose else ("stone", "stone_light")
            g.face([(A[0], A[1], za - CURB - 0.12), (B[0], B[1], zb - CURB - 0.12), (B[0], B[1], zb), (A[0], A[1], za)], sw_f, e_o,
                   (za - 0.35, za + 0.25), 0.9)
            flat(g, [(A[0], A[1], za), (B[0], B[1], zb), (C_[0], C_[1], zb), (D_[0], D_[1], za)], sw_t, 0.97)
            g.face([(D_[0], D_[1], za - 0.04), (C_[0], C_[1], zb - 0.04), (C_[0], C_[1], zb), (D_[0], D_[1], za)], sw_t, tuple(-x for x in e_o),
                   (za - 0.35, za + 0.25), 0.85)
    # paving between kerb and beds
    beds = [build_bed(g, col, pl) for pl in C.planter_outlines()]
    ang = math.atan2(C.UY, C.UX)
    uvw = lambda p: (p[0] * math.cos(ang) + p[1] * math.sin(ang) + 400, -p[0] * math.sin(ang) + p[1] * math.cos(ang) + 400)
    pave = inset(ring, [0.0 if strip(p) else 0.30 for p in ring])
    pave[end] = W(S0, C.kerb_b(S0) - 0.30)
    for t in cdt(pave, [inset(b[0], 0.12) for b in beds]):
        tiled(g, [(p[0], p[1], island_z(p) - 0.02) for p in t], [uvw(p) for p in t], "paver", 2.0, 1.0, (0, 0, 1))
    # the thin wall behind the parking bay, let into the end walls of both beds
    st = frange(C.BAY[0] - 0.1, C.BAY[1] + 0.1, 1.6)
    wo, wi = [W(s, C.BAY_R) for s in st], [W(s, C.BAY_R + 0.4) for s in st]
    wt = [island_z(p) + 0.62 for p in wo]
    rx, ry = C.UY, -C.UX                                     # unit vector to the right of the avenue's run
    for i in range(len(st) - 1):
        stone_wall(g, wo[i], wo[i + 1], z17(st[i]) - 0.1, wt[i], z17(st[i + 1]) - 0.1, wt[i + 1], st[i], (-rx, -ry, 0))
        stone_wall(g, wi[i], wi[i + 1], island_z(wi[i]) - 0.08, wt[i], island_z(wi[i + 1]) - 0.08, wt[i + 1], st[i], (rx, ry, 0))
        wall_hull(col, *[[(*wo[k], z17(st[k]) - 0.4), (*wi[k], z17(st[k]) - 0.4), (*wo[k], wt[k] + 0.07), (*wi[k], wt[k] + 0.07)] for k in (i, i + 1)])
    for i, sg in ((0, -1), (-1, 1)):
        stone_wall(g, wo[i], wi[i], wt[i] - 0.75, wt[i], wt[i] - 0.75, wt[i], 0.0, (C.UX * sg, C.UY * sg, 0))
    coping(g, [W(s, C.BAY_R - 0.04) for s in st], [W(s, C.BAY_R + 0.44) for s in st], wt, th=0.07)
    # Bayıldım's shipped road collision reaches into the bay 0.3 m above the avenue, behind the car the game parks
    # there: a solid block up to the wall, so nothing climbs that hidden step
    for i in range(len(st) - 1):
        r0, r1 = (min(C.e18_r(s, -5.15), C.BAY_R - 0.02) for s in st[i:i + 2])
        wall_hull(col, *[[(*W(s, q), z) for q in (r, C.BAY_R) for z in (z17(s) - 0.3, wt[k])] for s, r, k in ((st[i], r0, i), (st[i + 1], r1, i + 1))])
    (_, bed_se, bz_se), (_, bed, bz) = beds
    # planting: hedge along the strip, flowers and shrubs round the trees
    for s in frange(S0 + 0.95, C.BAY[0] - 0.75, 0.82) + [C.BAY[1] + 0.75]:
        r = (C.kerb_a(s) + 0.36 + C.kerb_b(s) - 0.68) / 2
        p = W(s, r + RNG.uniform(-0.06, 0.06))
        shrub(g, p[0], p[1], (bz_se if s < C.BAY[0] else bz)(p) - 0.08, RNG.uniform(0.46, 0.56), n=5)
    def middle(s):
        rs = [6 + 0.1 * k for k in range(140) if inside(W(s, 6 + 0.1 * k), bed)]
        return W(s, (rs[0] + rs[-1]) / 2)
    trees = [(middle(s), h, r) for s, h, r in ((136.8, 4.6, 1.3), (140.0, 6.4, 1.9), (143.0, 7.4, 2.3))]
    for p, h, r in trees:
        assert inside(p, bed), p
        park_tree(g, p[0], p[1], bz(p), h, r, cards=10)
    sign = W(148.6, 10.6)
    spots = []
    for k in range(400):
        p = W(RNG.uniform(135, 153), RNG.uniform(6.5, 16))
        if not inside(p, bed) or dist_poly(p, bed + bed[:1]) < 0.4:
            continue
        if any(math.dist(p, q) < 0.95 for q in spots) or any(math.dist(p, t[0]) < 0.7 for t in trees) or math.dist(p, sign) < 0.8:
            continue
        spots.append(p)
    for i, p in enumerate(spots[:36]):
        edge = dist_poly(p, bed + bed[:1]) < 1.0
        if i % 3 == 0 or edge:
            sw = RNG.choice(("flower_red", "flower_pink", "flower_yel", "flower_red"))
            z = bz(p)
            for k in range(5):
                r, th = RNG.uniform(0.08, 0.28), 1.26 * k + RNG.uniform(-0.3, 0.3)      # blooms sit on the bush's dome
                g.sphere((p[0] + r * math.cos(th), p[1] + r * math.sin(th), z + 0.07 + 0.3 * math.sqrt(1 - (r / 0.36) ** 2)), 0.085, 5, 3, sw, sz=0.8)
            shrub(g, p[0], p[1], z - 0.12, 0.34, n=5)
        else:
            shrub(g, p[0], p[1], bz(p) - 0.05, RNG.uniform(0.3, 0.42) if math.dist(p, sign) < 3 else RNG.uniform(0.34, 0.52), n=5)
    # park board: turned so that no trunk stands before it for a driver leaving the bend, and square to Kadırgalar
    nb = Vector((math.cos(math.radians(125)), math.sin(math.radians(125)), 0))
    rb = Vector((-nb.y, nb.x, 0))
    z0 = bz(sign)
    for k in (-1, 1):
        q = Vector((sign[0], sign[1], 0)) + rb * k * 1.35
        post(g, col, q.x, q.y, z0 - 0.4, z0 + 1.95, 0.05)
    board(g, (sign[0], sign[1], z0 + 1.45), nb, 3.0, 3.0 * 152 / 504, RECT["park"], both=True, back="green_dark")
    # bollards on the noses
    for i in (0, 2, 4, 6, 8):
        q = inset(ring, 0.62)[ring.index(nose[i])]
        bollard(g, col, q[0], q[1], island_z(q))
    for i in (1, 4, 7):
        q = inset(ring, 0.55)[ring.index(tip[i])]
        bollard(g, col, q[0], q[1], island_z(q))
    # collision: the kerbed platform (the beds' walls add their own prisms)
    platform = cdt(ring)
    solid(col_g, platform, island_z, lambda p: min(z17(min(SR(p)[0], E17.L)), road_z(p)) - 0.4, ring)
    for p, h, r in trees:
        col.box(p, (1, 0), 0.15, 0.15, bz(p), bz(p) + 2.5)
    # the parapet goes on along the shipped strip's outer edge until the levels part
    run = []
    s = E18.project(W(S0, 6.0))[0]
    while SR(E18.at(s, -7.28))[0] > 101.5:
        run.append(E18.at(s, -7.28))
        s += 1.5
    zs = [road_z(p) + CURB for p in run]
    dirs = [Vector((run[min(i + 1, len(run) - 1)][0] - run[max(i - 1, 0)][0], run[min(i + 1, len(run) - 1)][1] - run[max(i - 1, 0)][1])).normalized() for i in range(len(run))]
    side = lambda i, k: (run[i][0] - dirs[i].y * k, run[i][1] + dirs[i].x * k)
    foot = [z17(SR(p)[0]) - 0.05 for p in run]
    for k, lo in ((-0.22, foot), (0.16, [z - 0.05 for z in zs])):
        al = 0.0
        for i in range(len(run) - 1):
            a, b = side(i, k), side(i + 1, k)
            stone_wall(g, a, b, lo[i], zs[i] + 0.62, lo[i + 1], zs[i + 1] + 0.62, al, (-dirs[i].y * k, dirs[i].x * k, 0))
            al += math.dist(a, b)
    coping(g, [side(i, 0.21) for i in range(len(run))], [side(i, -0.27) for i in range(len(run))], [z + 0.62 for z in zs], th=0.09)
    for i in range(len(run) - 1):
        wall_hull(col, *[[(*side(i + d, k), z) for k in (-0.22, 0.16) for z in (foot[i + d] - 0.2, zs[i + d] + 0.71)] for d in (0, 1)])
    e = run[-1]
    pier(g, col, e[0], e[1], tuple(dirs[-1]), 0.3, foot[-1], zs[-1] + 0.95)
    b = W(S0 + 0.2, C.kerb_a(S0) + 0.3)
    pier(g, col, b[0], b[1], (C.UX, C.UY), 0.3, z17(S0) - 0.1, island_z(b) + 0.95)
    q = W(S0 + 0.2, C.kerb_b(S0) - 0.62)
    pier(g, col, q[0], q[1], (C.UX, C.UY), 0.2, island_z(q) - 0.05, island_z(q) + 0.62)


def solid(cg, tris, ztop, zlow, ring):
    """Closed collision solid over a triangulated polygon: top, bottom and the vertical sides, vertices shared."""
    idx = {}

    def vid(p, z):
        k = (round(p[0], 3), round(p[1], 3), round(z, 3))
        if k not in idx:
            idx[k] = len(cg.v)
            cg.v.append(k)
        return idx[k]
    count = {}
    for t in tris:
        a = [vid(p, ztop(p)) for p in t]
        b = [vid(p, zlow(p)) for p in t]
        cg.f.append(a)
        cg.f.append(b[::-1])
        for i in range(3):
            j = (i + 1) % 3
            count.setdefault(frozenset((a[i], a[j])), []).append((a[i], a[j], b[i], b[j]))
    for uses in count.values():
        if len(uses) == 1:
            a, c, b, d = uses[0]
            cg.f.append([b, d, c, a])


# ------------------------------------------------------------------ chevrons, warning sign
def build_signs(g, col):
    spots = [(17.5, -1), (20.2, -1), (22.8, -1), (25.4, 1), (28.0, 1), (30.6, 1)]
    for s, way in spots:
        p = E18.at(s, 5.42)
        z = p[2] + CURB
        t = E18.tan(s + 7 * way)
        nrm = (t[0] * way, t[1] * way)
        post(g, col, p[0], p[1], z - 0.05, z + 1.72, 0.04)
        # climbing traffic bends right, descending-side traffic bends left
        board(g, (p[0] + nrm[0] * 0.075, p[1] + nrm[1] * 0.075, z + 1.32), nrm, 0.78, 0.78, RECT["chevron"], flip=way > 0)
    p = E18.at(57.0, 5.4)
    z = p[2] + CURB
    t = E18.tan(57.0)
    post(g, col, p[0], p[1], z - 0.05, z + 2.75, 0.04)
    n = (t[0], t[1])
    lm_board_tri(g, (p[0] + n[0] * 0.06, p[1] + n[1] * 0.06, z + 2.35), n)


def lm_board_tri(g, c, n):
    n = Vector((n[0], n[1], 0)).normalized()
    r = Vector((-n.y, n.x, 0))
    c = Vector(c)
    w, h = 1.05, 1.05 * 160 / 176
    P = lambda a, b, d: tuple(c + r * a * w / 2 + UP * b * h / 2 + n * d)
    lm_lib.lm_quad(g, [P(-1, -1, 0.012), P(1, -1, 0.012), P(1, 1, 0.012), P(-1, 1, 0.012)], SLOT, RECT["bend"])
    k = 0.93
    g.face([P(-k, -0.9, 0), P(k, -0.9, 0), P(0, 0.93, 0)], "steel", tuple(-n), None, 0.8)


# ------------------------------------------------------------------ corner house and steps where the streets part
ZL, ZA = 4.97, 3.50              # ground floor on Bayıldım, shop floor on Kadırgalar
NOSE = 4.0                       # the house front stands this far behind the point where the building lines meet
TIP_K = C.tip_df(C.AV0)[1] / C.tip_df(C.AV0)[0]
A1, B1 = C.TIP(NOSE, NOSE * TIP_K), C.TIP(NOSE, -NOSE * TIP_K)
HOUSE = [A1, C.AV0, (-335.576, -57.831), C.LG0, B1]      # third point: the neighbours' party walls meet
HOUSE_TOP = ZL + KM.GF + 3 * KM.FH
# parapet cornice, single band, smooth plaster on all three fronts
HOUSE_NAME = next(n for n in (f"macka_kose_{i}" for i in range(999))
                  if KM.hsh(n, "cornice") % 3 == 2 and KM.hsh(n, "band") % 2 and not KM.hsh(n, "rust") % 2)


def corner_house(g, gf, col):
    """One wedge-shaped house instead of the two slabs that crossed each other: a front on either street, bay window on
    the narrow end."""
    pipe, KM.COLORWAYS["coral"]["pipe"] = KM.COLORWAYS["coral"]["pipe"], False
    front = lambda q: max(p[1] for p in q) <= 0.35
    fr = lambda a, b: (Fr((*a, 0), (b[0] - a[0], b[1] - a[1], 0)), math.dist(a, b))
    (Fa, wa), (Fn, wn), (Fl, wl) = fr(A1, C.AV0), fr(B1, A1), fr(C.LG0, B1)
    for w, xs, lay in ((wa, [1.1, 3.0, 4.9], None), (wn, [wn / 2], [("win", wn / 2)]), (wl, [1.05, 2.8], [("door", 1.05), ("win", 2.75)])):
        KM.WX[w], KM.GROUND_LAYOUT[w] = xs, lay
    for F, w in ((Fa, wa), (Fn, wn), (Fl, wl)):
        mount(g, KM.facade(w, 3, "coral", name=HOUSE_NAME), F, ZL, front)
        if F is not Fa:
            mount(g, unstick(KM.ground(w, "coral", name=HOUSE_NAME)), F, ZL, front)
    KM.COLORWAYS["coral"]["pipe"] = pipe
    # Kadırgalar side: a büfe one flight lower, plain wall round it
    dz = ZA - ZL
    w = G(glob=True, ao=True, tint=KM.tint_for(HOUSE_NAME))
    for a, b in ((0.0, 1.0), (5.0, wa)):
        KM.plain(w, KM.F0, a, b, dz - 0.4, dz + KM.GF, "coral")
        w.fbox(KM.F0, a, b, dz - 0.4, dz + 0.5, 0, 0.05, "stone", skip=("back",))
    KM.plain(w, KM.F0, 0.0, wa, dz + KM.GF, KM.GF, "coral")
    mount(g, w, Fa, ZL)
    mount(g, unstick(KM.shop("bufe", name=HOUSE_NAME)), Fr(Fa.o + Fa.u, Fa.u), ZA, front)
    for p in (A1, B1):
        g.cyl(p[0], p[1], ZA - 0.3, ZL + KM.GF, 0.25, 8, "stone_light")
        g.cyl(p[0], p[1], ZL + KM.GF, HOUSE_TOP + 0.03, 0.23, 8, "trim")
    mount(g, KM.cumba(2.0, 0.8, 0.35, 2, 2), Fr(Fn.o + Fn.u * wn / 2, Fn.u), ZL + KM.GF)
    mount(g, KM.balcony(1.9, 0.85, 0), Fr(Fa.o + Fa.u * 3.0, Fa.u), ZL + KM.GF + KM.FH)
    # party walls above the neighbours, parapet, roof
    w = G(glob=True, ao=True, tint=KM.tint_for(HOUSE_NAME))
    top = KM.GF + 3 * KM.FH
    inn = inset(HOUSE, 0.22)
    for i in range(5):
        a, b = HOUSE[i], HOUSE[(i + 1) % 5]
        n = (b[1] - a[1], a[0] - b[0], 0)
        w.face([(*a, top if i not in (1, 2) else 9.0), (*b, top if i not in (1, 2) else 9.0), (*b, top + 0.5), (*a, top + 0.5)], "coral", n)
        c, d = inn[i], inn[(i + 1) % 5]
        w.face([(*c, top - 0.06), (*d, top - 0.06), (*d, top + 0.5), (*c, top + 0.5)], "coral", tuple(-x for x in n), shade=0.85)
    for t in cdt(inn):
        w.face([(*p, top - 0.06) for p in t], "concrete", (0, 0, 1))
    g.merge(w, lambda v: v + UP * ZL)
    coping(g, inset(HOUSE, -0.05), inset(HOUSE, 0.27), [HOUSE_TOP + 0.5] * 5, closed=True, th=0.09)
    c = C.TIP(7.6, 1.0)
    q = lambda r: [(c[0] + a * r, c[1] + b * r) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    g.prism([(*p, HOUSE_TOP - 0.1) for p in q(0.3)], [(*p, HOUSE_TOP + 1.25) for p in q(0.3)], "coral")
    g.prism([(*p, HOUSE_TOP + 1.25) for p in q(0.38)], [(*p, HOUSE_TOP + 1.37) for p in q(0.38)], "stone_light")
    a = C.TIP(6.0, -0.4)
    place(g, KM.p_antenna(), a[0], a[1], HOUSE_TOP - 0.1, (0.0, -1.0))
    gf.prism([(*p, ZA) for p in inset(HOUSE, 0.6)], [(*p, HOUSE_TOP - 0.2) for p in inset(HOUSE, 0.6)], "coral")
    col.prism([A1, C.AV0, C.LG0, B1], ZA - 0.4, HOUSE_TOP + 0.55)
    m = HOUSE[2]
    col.prism([(lerp(p[0], m[0], 0.01), lerp(p[1], m[1], 0.01)) for p in (C.AV0, m, C.LG0)], ZA - 0.4, HOUSE_TOP + 0.55)


def tip_steps(g, col):
    """Steps from Bayıldım's pavement down to Kadırgalar's beside the house, planted stone block at the point."""
    T = lambda d, f, z: (*C.TIP(d, f), z)
    d0, d1, f0, n, tr = 1.8, NOSE, -0.611, 8, 0.28
    zl = 4.985
    zb = 3.63
    r = (zl - zb) / n
    nf, nd = (*C.TF, 0.0), (*C.TE, 0.0)
    ang = math.atan2(C.TF[1], C.TF[0])
    uvw = lambda p: (p[0] * math.cos(ang) + p[1] * math.sin(ang) + 400, -p[0] * math.sin(ang) + p[1] * math.cos(ang) + 400)
    land = [T(d0, -0.655, zl), T(2.159, -0.733, zl - 0.004), T(d1, -d1 * TIP_K, zl - 0.02), T(d1, f0, zl - 0.02), T(d0, f0, zl)]
    tiled(g, land, [uvw(p) for p in land], "paver", 2.0, 1.0, (0, 0, 1))
    seam_pts = [T(d0 - 0.1, -0.63, zl - 0.013), T(d1, -d1 * TIP_K, zl - 0.033)]
    lf, rt = offset_line(seam_pts, 0.09), offset_line(seam_pts, -0.09)
    flat(g, [(*p, z) for p, z in zip(rt + lf[::-1], (seam_pts[0][2], seam_pts[1][2], seam_pts[1][2], seam_pts[0][2]))], "stone", 0.8)
    for k in range(n):
        f, z = f0 + k * tr, zl - k * r
        lo = z - r - (0.15 if k == n - 1 else 0.0)
        g.face([T(d0, f, lo), T(d1, f, lo), T(d1, f, z - (0.02 if k == 0 else 0)), T(d0, f, z)], "stone", nf, (3.2, 5.4), 0.86)
        if k < n - 1:
            zt = z - r
            flat(g, [T(d0, f, zt), T(d1, f, zt), T(d1, f + tr, zt), T(d0, f + tr, zt)], "stone_light", 0.97)
            g.face([T(d0, f, 3.4), T(d0, f + tr, 3.4), T(d0, f + tr, zt), T(d0, f, zt)], "stone", nd, (3.2, 5.4), 0.8)
    fe = f0 + (n - 1) * tr
    col.hull([(*C.TIP(d, f), z) for d in (d0 + 0.01, d1 - 0.01) for f, zz in ((f0, zl - 0.01), (fe, zb + r)) for z in (3.2, zz)])
    col.prism([C.TIP(d0 + 0.01, f0 - 0.01), C.TIP(d0 + 0.01, -0.655), C.TIP(d1 - 0.01, -d1 * TIP_K + 0.01), C.TIP(d1 - 0.01, f0 - 0.01)], 3.2, zl - 0.015)
    # handrail down the middle (it also keeps cars off the steps)
    dm = 2.95
    a, b = T(dm, f0 - 0.1, zl), T(dm, fe - 0.1, zb + r)
    for p in (a, b):
        g.beam((p[0], p[1], p[2] - 0.1), (p[0], p[1], p[2] + 0.9), 0.05, 0.05, "metal")
    for h in (0.45, 0.9):
        g.beam((a[0], a[1], a[2] + h), (b[0], b[1], b[2] + h), 0.045, 0.045, "metal")
    col.hull([(*C.TIP(dm + e, f), z) for e in (-0.03, 0.03) for f, zz in ((f0 - 0.1, zl), (fe - 0.1, zb + r)) for z in (zz - 0.1, zz + 0.95)])
    # planted block at the point
    ring = ccw([C.TIP(d, f) for d, f in ((-0.6, -0.34), (d0, -0.70), (d0, 0.64), (-0.6, -0.04))])
    zt = 5.42
    al = 0.0
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        stone_wall(g, a, b, 3.45, zt, 3.45, zt, al, (b[1] - a[1], a[0] - b[0], 0))
        al += math.dist(a, b)
    coping(g, inset(ring, -0.05), inset(ring, 0.13), [zt] * 4, closed=True, th=0.09)
    g.face([(*p, zt + 0.05) for p in inset(ring, 0.1)], "plant_dark", (0, 0, 1), (4.5, 6.5), 0.85)
    for d, f in ((1.3, -0.25), (1.3, 0.3), (0.65, -0.05)):
        p = C.TIP(d, f)
        shrub(g, p[0], p[1], zt + 0.02, 0.36, n=5)
    for d, f, sw in ((1.55, 0.02, "flower_red"), (0.95, 0.12, "flower_yel"), (0.95, -0.35, "flower_red"), (0.25, -0.12, "flower_pink"), (0.0, -0.17, "flower_red")):
        p = C.TIP(d, f)
        g.sphere((p[0], p[1], zt + 0.2), 0.12, 5, 3, sw, sz=0.85)
    col.prism([(lerp(sum(q[0] for q in ring) / 4, p[0], 0.995), lerp(sum(q[1] for q in ring) / 4, p[1], 0.995)) for p in ring], 3.2, zt + 0.09)


# ------------------------------------------------------------------ the park inside the loop
SA, SB = Vector((-355.3, -2.7)), Vector((-317.7, 7.8))      # shipped stair street: south edge, west -> east
NA, NB = Vector((-356.9, 3.3)), Vector((-319.4, 13.9))      # north edge
STAIR_L = (SB - SA).length
GATE = (10.05, 11.95)                                       # way from the stair into the park (one tread)
T_END = 33.0                                                # the houses at the top stand over the rest
WALL_L = 7.62
S_W0, S_W1 = 31.2, 147.9                                    # park wall along Bayıldım (station on edge 18)


def stair_z(t):
    return 5.71 + 0.2305 * min(max(t, 0.0), STAIR_L) / 3.0


def stair_st(p):
    """(t along the stair, signed distance south of its south edge)."""
    d = (SB - SA).normalized()
    v = Vector(p[:2]) - SA
    return v.dot(d), v.x * d.y - v.y * d.x


def park_wall():
    st = [S_W0] + [s for s in frange(S_W0 + 2.0, S_W1 - 2.0, 2.0)] + [S_W1]
    # the last stretch runs on to the corner of the first house: no way in under the lawn
    return [(E18.at(s, WALL_L)[:2], E18.pos(s)[2] + CURB, s) for s in st] + [((-311.66, 0.98), 4.40, S_W1 + 3.4)]


def wall_rise(s):
    return 1.15 + 0.35 * smooth(52, 74, s) * (1 - smooth(118, 140, s))


HILL_POLY = []


TERRACE, VIEW = ((-346.4, -12.4), 2.35), ((-324.9, -29.6), 1.75)      # paved rounds: tea garden, lookout
PLAY = ((-339.9, -17.9), 3.05)                                        # sand round with swing and slide


def hill_z(p):
    """Park ground with the rounds levelled."""
    for c, r in (TERRACE, VIEW, PLAY):
        d = math.dist(p[:2], c)
        if d < r + 1.9:
            return lerp(slope_z(c), slope_z(p), smooth(r + 0.15, r + 1.9, d))
    return slope_z(p)


def slope_z(p):
    """From the top of the street wall up to the stair street's level."""
    best = min(((math.dist(p[:2], q), z, s) for q, z, s in WALL), key=lambda t: t[0])
    base = best[1] + wall_rise(best[2]) - 0.12
    d = dist_poly(p[:2], [q for q, _, _ in WALL])
    zw = base + 4.6 * smooth(-1.0, 15.0, d) - 4.6 * smooth(-1.0, 15.0, 0.0)
    zw += 0.22 * (noise(p[0] * 1.7, p[1] * 1.7) - 0.5) * smooth(0.5, 3.0, d)
    t, ds = stair_st(p)
    zs = stair_z(t) - 0.04
    return lerp(zs, zw, smooth(0.0, 9.0, ds))


WALL = park_wall()


def lawn(g, q):
    """Grass triangle, coloured per corner so that no facet shows: dry and fresh patches, a little darker low down."""
    g.face(q, "plant", (0, 0, 1), (4.0, 11.5), smooth_=True)
    for i in range(-3, 0):
        p = g.v[i]
        a, b = noise(p[0] * 0.7, p[1] * 0.7), noise(p[0] * 0.33 + 7, p[1] * 0.33 + 3)
        k = 0.66 + 0.26 * a
        g.col[i] = (k * (0.84 + 0.36 * b), k, k * (0.98 - 0.2 * b), 1.0)


def path_line():
    ctrl = [SA + (SB - SA).normalized() * 11.0 + Vector((0.27, -0.96)) * -0.4, Vector((-343.0, -5.5)), Vector((-341.5, -12.0)), Vector((-344.5, -18.0)),
            Vector((-341.0, -24.5)), Vector((-333.5, -29.0)), Vector((-326.2, -29.6))]
    out = []
    for i in range(len(ctrl) - 1):
        p0, p1, p2, p3 = ctrl[max(i - 1, 0)], ctrl[i], ctrl[i + 1], ctrl[min(i + 2, len(ctrl) - 1)]
        for k in range(5):
            t = k / 5
            out.append(tuple(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)))
    return out + [tuple(ctrl[-1])]


def build_park(g, gt, col, col_g):
    pts = [q for q, _, _ in WALL]
    n = len(pts)
    base = [z for _, z, _ in WALL]
    top = [z + wall_rise(s) for _, z, s in WALL]
    dirs = [Vector((pts[min(i + 1, n - 1)][0] - pts[max(i - 1, 0)][0], pts[min(i + 1, n - 1)][1] - pts[max(i - 1, 0)][1])).normalized() for i in range(n)]
    side = lambda i, k: (pts[i][0] - dirs[i].y * k, pts[i][1] + dirs[i].x * k)   # k > 0: into the park
    al = 0.0
    for i in range(n - 1):
        a, b = pts[i], pts[i + 1]
        stone_wall(g, a, b, base[i] - 0.12, top[i], base[i + 1] - 0.12, top[i + 1], al, (dirs[i].y, -dirs[i].x, 0))
        al += math.dist(a, b)
    coping(g, [side(i, -0.07) for i in range(n)], [side(i, 0.46) for i in range(n)], top, th=0.12)
    for i in range(n - 1):
        wall_hull(col, *[[(*side(i + d, k), z[i + d] + h) for k in (0.0, 0.42) for z, h in ((base, -0.4), (top, 0.12))] for d in (0, 1)])
    for i in list(range(10, n - 6, 9)):
        pier(g, col, *side(i, 0.18), tuple(dirs[i]), 0.27, base[i] - 0.12, top[i] + 0.3)
    # ground
    path = path_line()
    m = len(path)
    pd = [Vector((path[min(i + 1, m - 1)][0] - path[max(i - 1, 0)][0], path[min(i + 1, m - 1)][1] - path[max(i - 1, 0)][1])).normalized() for i in range(m)]
    pl = [(p[0] - d.y * 0.85, p[1] + d.x * 0.85) for p, d in zip(path, pd)]
    pr = [(p[0] + d.y * 0.85, p[1] - d.x * 0.85) for p, d in zip(path, pd)]
    path_poly = pl + pr[::-1]
    dS = (SB - SA).normalized()
    dN = Vector((dS.y, -dS.x))            # south
    # up to the walls of the houses at the top (5 cm into them)
    hill = ccw([side(i, 0.3) for i in range(n - 1)] + [(-311.9, 0.88), (-321.02, -2.23), (-322.98, 3.47), (-323.88, 6.0)]
               + [tuple(SA + dS * t + dN * 0.1) for t in frange(32.3, 0.35, 3.0)])
    rounds = [[(c[0] + r * math.cos(a * math.pi / 9), c[1] + r * math.sin(a * math.pi / 9)) for a in range(18)] for c, r in (TERRACE, VIEW, PLAY)]
    paved = lambda p: any(inside(p, q) for q in rounds)
    grid = []
    y = -40.0
    while y < 12:
        x = -358.0
        while x < -309:
            p = (x + RNG.uniform(-0.5, 0.5), y + RNG.uniform(-0.5, 0.5))
            if inside(p, hill) and dist_poly(p, hill + hill[:1]) > 0.9 and dist_poly(p, path_poly + path_poly[:1]) > 0.5 and not inside(p, path_poly) \
                    and all(dist_poly(p, q + q[:1]) > 0.5 for q in rounds) and not paved(p):
                grid.append(p)
            x += 2.1
        y += 2.1
    tris = cdt(hill, extra=grid + [c for c, _ in (TERRACE, VIEW, PLAY)], lines=[pl + pr[::-1] + pl[:1]] + [q + q[:1] for q in rounds])
    ang = 0.3
    uvw = lambda p: (p[0] * math.cos(ang) + p[1] * math.sin(ang) + 400, -p[0] * math.sin(ang) + p[1] * math.cos(ang) + 400)
    for t in tris:
        q = [(p[0], p[1], hill_z(p)) for p in t]
        c = centre(q)
        if paved(c) and not inside(c, rounds[2]):
            tiled(g, q, [uvw(p) for p in q], "cobble_warm", 2.0, 1.0, (0, 0, 1))
        elif inside(c, path_poly) or inside(c, rounds[2]):
            g.face(q, "hill", (0, 0, 1), (4, 10), 0.92 + 0.1 * noise(c[0] * 3, c[1] * 3))
        else:
            lawn(g, q)
    # stone edging along path and rounds, left open where they meet
    for ln in (pl, pr, *[q + q[:1] for q in rounds]):
        o_, i_ = offset_line(ln, 0.07), offset_line(ln, -0.07)
        for i in range(len(ln) - 1):
            mid = ((ln[i][0] + ln[i + 1][0]) / 2, (ln[i][1] + ln[i + 1][1]) / 2)
            if (paved(mid) if ln in (pl, pr) else inside(mid, path_poly)) or not inside(mid, hill):
                continue
            z0, z1 = hill_z(ln[i]) + 0.07, hill_z(ln[i + 1]) + 0.07
            flat(g, [(*o_[i], z0), (*o_[i + 1], z1), (*i_[i + 1], z1), (*i_[i], z0)], "stone_light", 0.95)
            for e, sg in ((o_, 1), (i_, -1)):
                a, b = e[i], e[i + 1]
                g.face([(*a, z0 - 0.17), (*b, z1 - 0.17), (*b, z1), (*a, z0)], "stone", ((a[1] - b[1]) * sg, (b[0] - a[0]) * sg, 0), None, 0.85)
    solid(col_g, cdt(hill, extra=[p for i, p in enumerate(grid) if i % 3 == 0]), lambda p: hill_z(p) - 0.03, lambda p: 3.5, hill)
    # north of the stair: a planted shelf up to the house walls
    nz = lambda p: stair_z(stair_st(p)[0]) - 0.04 + 0.1 * max(0.0, -stair_st(p)[1] - 6.2)
    houses = [(-355.9, 3.82), (-348.44, 8.44), (-348.82, 9.0), (-341.9, 11.82), (-342.1, 12.37), (-329.15, 16.53), (-326.4, 14.4)]
    shelf = ccw([tuple(NA + dS * t - dN * 0.1) for t in frange(1.0, T_END + 0.4, 3.0)] + houses[::-1])
    for t in cdt(shelf, extra=[(-346, 8.4), (-340, 10.6), (-334, 12.6), (-329, 14.0)]):
        lawn(g, [(p[0], p[1], nz(p)) for p in t])
    # low stone cheeks along both sides of the stair, 3 cm over its treads; the south one opens for the park path, the
    # north one begins where the first house leaves room for it
    for A, k, runs in ((SA, 1, ((0.3, GATE[0]), (GATE[1], 32.4))), (NA, -1, ((3.1, T_END),))):
        o = lambda t, w: tuple(A + dS * t + dN * k * w)
        for r0, r1 in runs:
            m = max(1, round((r1 - r0) / 3.0))
            ts = [lerp(r0, r1, j / m) for j in range(m + 1)]
            for t0, t1 in zip(ts, ts[1:]):
                for w, nn in ((-0.03, -dN * k), (0.34, dN * k)):
                    stone_wall(g, o(t0, w), o(t1, w), stair_z(t0) - 0.5, stair_z(t0) + 0.42, stair_z(t1) - 0.5, stair_z(t1) + 0.42, t0, (nn.x, nn.y, 0))
                wall_hull(col, *[[(*o(t, w), stair_z(t) + h) for w in (-0.03, 0.34) for h in (-0.8, 0.5)] for t in (t0, t1)])
            coping(g, [o(t, -0.08) for t in ts], [o(t, 0.39) for t in ts], [stair_z(t) + 0.42 for t in ts], th=0.09)
    for A, k, tt, w, hx, zt, lamp in ((SA, 1, 0.15, 0.22, 0.34, 7.75, True), (NA, -1, 3.25, 0.17, 0.25, 7.75, True),
                                      (SA, 1, GATE[0], 0.16, 0.24, 7.9, True), (SA, 1, GATE[1], 0.16, 0.24, 7.9, True)):
        c = SA + dS * tt + dN * w if k > 0 else NA + dS * tt - dN * w
        pier(g, col, c.x, c.y, tuple(dS), hx, stair_z(tt) - 0.5, zt, lamp=lamp)
    # threshold stone into the park
    q = [SA + dS * t + dN * w for t, w in ((GATE[0], -0.12), (GATE[1], -0.12), (GATE[1], 0.5), (GATE[0], 0.5))]
    zt = stair_z(sum(GATE) / 2) - 0.02
    g.prism([(p.x, p.y, zt - 0.4) for p in ccw(q)], [(p.x, p.y, zt) for p in ccw(q)], "stone_light")
    for k in range(7):
        q = SA.lerp(NA, (k + 0.75) / 7.5) + dS * 0.45
        bollard(g, col, q.x, q.y, 5.71)
    # tea house against the back walls at the top of the visible flight
    w = 4.0
    J, u = Vector((-325.0, 9.1, 0)), Vector((0.326, -0.945, 0)).normalized()
    nrm = u.cross(UP)
    dep = 0.95
    F = Fr(J + nrm * dep - u * (w / 2), u)
    zt = stair_z(33.0) - 0.23
    depth, KM.D = KM.D, dep + 0.05
    shop = unstick(KM.shop("tea", name="macka_cay", named=True, furnish=False))
    KM.D = depth
    # its hanging sign belongs on an upper floor this lean-to does not have
    mount(g, shop, F, zt, lambda q: not (min(p[1] for p in q) < -0.02 and max(p[2] for p in q) > 3.62) and max(p[2] for p in q) < 3.75)
    q = [(-0.25, -0.35, 3.62), (w + 0.25, -0.35, 3.62), (w + 0.25, dep + 0.03, 4.25), (-0.25, dep + 0.03, 4.25)]
    roof = [F.o + F.u * a - F.n * b + UP * (zt + c) for a, b, c in q]
    g.prism([tuple(p) for p in roof], [tuple(p + UP * 0.1) for p in roof], "roof")
    for a, e in ((0.0, -1), (w, 1)):
        g.face([tuple(F.o + F.u * a - F.n * b + UP * (zt + c)) for b, c in ((0.0, 3.6), (dep, 3.6), (dep, 4.25), (0.0, 3.68))], "wood_mid", tuple(F.u * e))
    col.box(tuple((F.o + F.u * w / 2 - F.n * dep / 2)[:2]), tuple(u[:2]), w / 2, dep / 2, zt - 0.3, zt + 4.2)
    zt = stair_z(30.0)
    for a, o, kind in ((0.9, 2.0, "a"), (3.3, 2.3, "b")):
        p = F.o + F.u * a + F.n * o
        place(g, KM3.p_chairs_plastic(kind), p.x, p.y, zt, (nrm.x, nrm.y))
    # simit cart at the foot of the stair
    p = SA + dS * 1.9 - dN * 1.05
    place(g, KM.p_simit_cart(), p.x, p.y, 5.71, (-dS.x, -dS.y))
    col.box((p.x, p.y), (dN.x, dN.y), 0.65, 0.4, 5.7, 7.6)
    # name board on the wall, facing the hairpin
    i = min(range(1, n - 1), key=lambda k: abs(WALL[k][2] - 35.2))
    c = side(i, -0.06)
    zc = base[i] + 0.68
    board(g, (c[0], c[1], zc), (dirs[i].y, -dirs[i].x), 2.9, 2.9 * 152 / 504, RECT["park"], back="green_dark")
    return hill, path_poly, side, top, dirs, nz, shelf


BEDS = [((-349.9, -8.7), 1.0), ((-343.9, -8.1), 0.8), ((-347.6, -16.4), 0.95), ((-328.2, -27.2), 0.8)]


def plant_park(gt, g, col, hill, path_poly, side, top, dirs, nz):
    ringd = lambda p: dist_poly(p, [q for q, _, _ in WALL])
    placed = []

    def free(p, r):
        return (inside(p, hill) and ringd(p) > 1.5 and dist_poly(p, path_poly + path_poly[:1]) > 1.0 and not inside(p, path_poly)
                and stair_st(p)[1] > 1.4 and stair_st(p)[0] < 38.5 and not (p[0] > -323.5 and p[1] > -3.6)
                and all(math.dist(p, c) > q + 0.7 for c, q in (TERRACE, VIEW, PLAY)) and all(math.dist(p, c) > q + 0.6 for c, q in BEDS)
                and all(math.dist(p, q) > (r + s) * 0.78 for q, s in placed))
    # a few set trees where the driver looks first, the rest scattered
    kinds = []
    for x, y, kind in ((-351.2, -6.4, "tree"), (-350.2, -14.2, "pine"), (-347.6, -20.0, "tree"), (-340.6, -29.0, "pine"), (-332.0, -33.4, "tree"),
                       (-322.6, -31.4, "tree"), (-316.2, -25.2, "pine"), (-314.4, -16.4, "tree"), (-314.6, -7.8, "tree")):
        r = 2.3 if kind == "tree" else 2.9
        kinds.append((x, y, kind, r))
        placed.append(((x, y), r))
    for k in range(900):
        if len(kinds) >= 24:
            break
        p = (RNG.uniform(-353, -312), RNG.uniform(-36, 7))
        kind = "pine" if RNG.random() < 0.28 else "tree"
        r = RNG.uniform(2.0, 2.5) if kind == "tree" else RNG.uniform(2.6, 3.0)
        if free(p, r):
            kinds.append((*p, kind, r))
            placed.append((p, r))
    for x, y, kind, r in kinds:
        z = hill_z((x, y))
        if kind == "tree":
            s = RNG.uniform(0.82, 1.14)
            park_tree(gt, x, y, z, r * s * RNG.uniform(2.6, 3.5), r * s, cards=9)
        else:
            stone_pine(gt, x, y, z, RNG.uniform(8.6, 10.2), r)
    # cypresses in front of the house walls north of the stair
    for x, y, h in ((-346.6, 8.0, 7.6), (-343.2, 9.2, 8.6), (-339.6, 10.6, 8.0), (-336.0, 11.7, 8.8), (-332.4, 12.8, 8.2)):
        cypress(gt, x, y, nz((x, y)), h, 1.0)
    for x, y in ((-351.6, 5.5), (-350.2, 6.2), (-348.9, 6.9)):
        shrub(gt, x, y, nz((x, y)) - 0.05, RNG.uniform(0.42, 0.55), n=5)
    # hedge behind the wall's coping, with gaps, and ivy hanging over it
    n = len(WALL)
    for i in range(1, n - 2):
        for f in (0.0, 0.5):
            if RNG.random() < 0.2:
                continue
            a, b = side(i, 0.95), side(i + 1 if i + 1 < n else i, 0.95)
            p = (lerp(a[0], b[0], f), lerp(a[1], b[1], f))
            if inside(p, hill):
                shrub(gt, p[0], p[1], hill_z(p) - 0.05, RNG.uniform(0.5, 0.68), n=5)
        if i % 2 == 0 and abs(WALL[i][2] - 35.2) > 3.2:
            a = side(i, -0.045)
            d = dirs[i]
            w, h = RNG.uniform(0.7, 1.1), RNG.uniform(0.8, 1.15)
            if i % 9 == 1:      # a pier stands here
                continue
            z = top[i] + 0.1
            q = [(a[0] - d.x * w / 2, a[1] - d.y * w / 2, z - h), (a[0] + d.x * w / 2, a[1] + d.y * w / 2, z - h),
                 (a[0] + d.x * w / 2, a[1] + d.y * w / 2, z), (a[0] - d.x * w / 2, a[1] - d.y * w / 2, z)]
            q = [(x + d.y * 0.05, y - d.x * 0.05, zz) for x, y, zz in q]
            gt.card(q, "ivy", (d.y, -d.x, 0), two_sided=False)
    # loose shrubs on the slope
    k = 0
    while k < 26:
        p = (RNG.uniform(-354, -312), RNG.uniform(-37, 8))
        if inside(p, hill) and ringd(p) > 1.6 and dist_poly(p, path_poly + path_poly[:1]) > 0.7 and not inside(p, path_poly) and stair_st(p)[1] > 0.9 \
                and all(math.dist(p, c) > q + 0.7 for c, q in (TERRACE, VIEW, PLAY, *BEDS)):
            shrub(gt, p[0], p[1], hill_z(p) - 0.05, RNG.uniform(0.4, 0.75), n=5)
            k += 1
    # tea garden on the levelled round over the hairpin, lookout at the path's end, benches, lamps, flower beds
    at = lambda x, y: (x, y, hill_z((x, y)) + 0.015)
    (tx, ty), _ = TERRACE
    place(g, KM3.p_parasol("red"), *at(tx - 0.75, ty + 0.55), (-1.0, 0.0))
    place(g, KM3.p_chairs_plastic("a"), *at(tx - 0.75, ty + 0.05), (-0.8, -0.6))
    place(g, KM3.p_chairs_plastic("b"), *at(tx + 0.55, ty - 1.2), (0.3, -1.0))
    place(g, KM3.p_tea_counter(), *at(tx + 0.5, ty + 1.45), (-0.35, -0.94))
    place(g, KM.p_cat("sit", "cat"), *at(tx - 1.7, ty - 0.9), (-0.8, 0.6))
    for x, y, look in ((-342.35, -16.6, (0.8, -0.6)), (-337.0, -28.9, (-0.45, -0.9)), (-324.3, -30.6, (0.3, -0.95)), (-323.6, -29.0, (0.95, -0.3))):
        d = Vector(look).normalized()
        place(g, KM2.p_bench(), *at(x, y), d)
    place(g, KM3.p_playground(), *at(*PLAY[0]), (-0.8, 0.6))
    place(g, KM.p_trash(), *at(-326.0, -28.2), (0.5, 0.85))
    for x, y in ((-344.2, -9.9), (-344.05, -22.7), (-331.0, -30.9)):
        globe_lamp(g, col, x, y, hill_z((x, y)))
    for c, r in BEDS:
        flower_bed(g, c, r, hill_z)
    # a cat asleep on the wall by the name board
    i = min(range(1, n - 1), key=lambda k: abs(WALL[k][2] - 39.0))
    c = side(i, 0.2)
    place(g, KM.p_cat("loaf", "black"), c[0], c[1], top[i] + 0.12, (dirs[i].y, -dirs[i].x))
    return len(kinds)


# ------------------------------------------------------------------ main
if __name__ == "__main__":
    vis_src = shipped(["city_road", "city_sidewalk", "city_gore_wall", "city_courtyards"])
    gore_src = shipped(["COL_landmarks_gore"], "_col")["COL_landmarks_gore"]
    walk_src = scene_faces("COL_sidewalk")
    vis, colc, far = lm_lib.new_scene()
    outline = C.island_outline()

    # ---- what goes out of the shipped meshes
    walk = G()
    # pavement between the streets, the folded star in the bend included
    s18 = [s for s in frange(4.0, 80.0, 1.0) if SR(E18.at(s, 2.5))[0] > S0]
    zone = [W(S0, 1.5), W(157.0, 1.5)] + [E18.at(s, 2.5)[:2] for s in s18] + [W(S0, SR(E18.at(s18[-1], 2.5))[1])]
    carve("city_sidewalk", vis_src["city_sidewalk"], zone, walk)
    rest = carve("COL_sidewalk", [(f, None, None) for f in walk_src], zone)
    wall_zone = [W(S0, 0.5), W(150.0, 0.5), W(150.0, 13.0), W(S0, 13.0)]
    carve("city_gore_wall", vis_src["city_gore_wall"], wall_zone, walk)
    # Bayıldım's cobbles from junction to junction, with their manholes and drains
    a, b = 7.5, E18.L - 6.0
    st = frange(a, b, 0.5)
    street = [E18.at(s, 5.3)[:2] for s in st] + [E18.at(s, -5.3)[:2] for s in st[::-1]]
    clear("city_road", street)
    clear("city_road", [E18.at(s, -1.0)[:2] for s in frange(BEND[0] - 1.0, BEND[1] + 1.0, 1.0)])      # what the crossing rays leave open
    # shipped slope and plaster between the two pavements where the streets part, now stone, steps and the corner house
    clear("city_courtyards", [C.TIP(0.0, -1.2), C.TIP(5.4, -1.8), C.TIP(5.4, 1.8), C.TIP(0.0, 1.2)])
    clear("city_courtyards", HOUSE)
    for pts, uvs, cols in vis_src["city_courtyards"]:      # the yard corner behind the house stays closed
        k0 = min(range(len(pts)), key=lambda k: math.dist(pts[k][:2], C.LG0))
        if inside(centre(pts), HOUSE) and math.dist(pts[k0][:2], C.LG0) < 0.8 and max(p[2] for p in pts) < 5.0:
            to = lambda vals: [tuple(lerp(a, b, 0.3) for a, b in zip(vals[k0], v)) for v in vals]
            walk._push(to(pts), to(uvs), to(cols), 0, False)
    clear("city_gore_wall", [C.TIP(0.5, -1.0), C.TIP(0.5, 1.0), C.TIP(-12.4, 1.2), C.TIP(-12.4, -0.6)])
    # side faces of the stair block: buried in the new cheeks
    dS = (SB - SA).normalized()
    for A, k, t0 in ((SA, 1, 0.3), (NA, -1, 3.1)):
        w = Vector((dS.y, -dS.x)) * k
        clear("city_stairs", [tuple(A + dS * t + w * q) for t, q in ((t0, -0.12), (T_END - 0.6, -0.12), (T_END - 0.6, 0.12), (t0, 0.12))])
    for pts, uvs, cols in vis_src["city_road"]:      # the avenue's own asphalt reaching under the return leg stays
        if inside(centre(pts), street) and max(SR(p)[1] for p in pts) < 6.7 and max(abs(p[2] - z17(SR(p)[0])) for p in pts) < 0.03:
            walk._push(pts, uvs, cols, 0, False)
    # the avenue's right-hand edge line: one long quad, redrawn round the narrow part
    line = [t for t in vis_src["city_road"] if all(5.9 < SR(p)[1] < 6.2 for p in t[0]) and max(SR(p)[0] for p in t[0]) - min(SR(p)[0] for p in t[0]) > 50]
    assert len(line) == 2, len(line)
    for pts, _, _ in line:
        clear_one("city_road", centre(pts))
    ls = [SR(p)[0] for t in line for p in t[0]]
    # the dead-end road works slab under the houses at the junction: it hides the real pavement in front of them
    works = [(-415.0, -12.0), (-372.0, -12.0), (-372.0, 34.0), (-415.0, 34.0)]
    clear("lm_road_works", works)

    # ---- new geometry
    road = G()
    build_road(road, outline)
    avenue_line(road, min(ls), max(ls), 6.05)
    ground, col = G(), lm_lib.Col()
    gore = lm_lib.Col()
    build_island(ground, gore, col, outline)
    build_signs(ground, col)
    house, house_far = G(), G()
    corner_house(house, house_far, col)
    tip_steps(ground, col)
    lm_lib.add_mesh(far, "far_macka_kose_evi", lm_lib.to_mesh(house_far, "far_macka_kose_evi"))
    park, trees = G(), G()
    park_info = build_park(park, trees, col, gore)
    nt = plant_park(trees, park, col, *park_info[:6])
    for name, g in (("lmx_hairpin_road", road), ("lmx_hairpin_walk", walk), ("lmx_hairpin_island", ground), ("lmx_macka_kose_evi", house),
                    ("lmx_macka_park", park), ("lmx_macka_trees", trees)):
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(g, name))
        print(name, g.tris(), "tris")

    # collision: new solids + what stays of the old gore block and pavement at the south-east end
    n0 = len(gore.f)
    for pts, _, _ in gore_src:
        part = pts if max(SR(p)[0] for p in pts) <= S0 else [p for p, _ in clip_outer(pts, None)]
        if len(part) >= 3 and min(SR(p)[0] for p in part) < S0 - 1e-3:
            k = len(gore.v)
            gore.v += [tuple(p) for p in part]
            gore.f.append(list(range(k, k + len(part))))
    print("old gore faces kept", len(gore.f) - n0)
    for part in rest:
        k, m = len(gore.v), len(part)
        gore.v += [tuple(p) for p in part] + [(p[0], p[1], p[2] - 0.3) for p in part]
        gore.f += [list(range(k, k + m)), list(range(k + m, k + 2 * m))[::-1]]
        gore.f += [[k + i, k + m + i, k + m + (i + 1) % m, k + (i + 1) % m] for i in range(m)]
    me = gore.mesh("COL_landmarks_gore")
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    bm.to_mesh(me)
    bm.free()
    lm_lib.add_mesh(colc, "COL_landmarks_gore", me)
    lm_lib.add_mesh(colc, "COL_landmarks_stadium_corner", col.mesh("COL_landmarks_stadium_corner"))

    spans = [(-341.4, -50.9), (-345.9, -49.0), (-331.1, -53.5), (-335.1, -53.2), (-317.4, -50.2), (-313.1, -48.1), (-306.1, -42.2),
             (-303.4, -39.5), (-297.9, -30.0), (-296.4, -25.6), (-296.1, -19.5), (-296.1, -8.8), (-296.0, -12.0)]
    box = lambda x, y, r: [[x - r, y - r], [x + r, y - r], [x + r, y + r], [x - r, y + r]]
    isl = [p for part in outline for p in part]
    patch = {
        "col_clear": [[list(p) for p in works]],
        # the houses inside the loop, up to the stair street (252-269 and the fillers behind them)
        "bld_clear": [[[-356.0, -3.0], [-351.5, 6.5], [-347.0, 8.6], [-338.0, 12.8], [-331.0, 13.5], [-327.0, 6.0], [-322.5, 0.0],
                       [-313.0, -0.8], [-310.0, -20.0], [-318.0, -33.0], [-332.0, -37.5], [-346.0, -30.0], [-354.0, -20.0]],
                      # the two slabs that crossed each other where the streets part (551, 552)
                      box(-338.53, -53.94, 0.3), box(-337.67, -54.42, 0.3)],
        "dress_clear": [{"poly": box(x, y, 0.6), "kinds": ["K_wire_span", "K_bunting", "K_laundry"]} for x, y in spans]
        + [{"poly": [[round(x, 3), round(y, 3)] for x, y in isl], "kinds": ["K_crate", "K_planter"]},
           {"poly": box(-358.1, 0.2, 1.0), "kinds": ["K_scooter"]},
           # street lamps standing in the new walls
           {"poly": box(-366.6, -20.5, 0.6), "kinds": ["K_lamp_street"]},
           {"poly": box(-365.9, -17.8, 0.6), "kinds": ["K_lamp_street"]},
           {"poly": box(-310.3, -22.7, 1.3), "kinds": ["K_crate", "K_chairs"]}],
        "face_clear": FACE_CLEAR,
        "spots": {"stadium_corner": [-384.0, -8.0]},
    }
    lm_lib.save("stadium_corner", patch)
    print("LM_VIS tris", lm_lib.stats(vis), "LM_COL tris", lm_lib.stats(colc), "trees", nt, "face_clear rules", len(FACE_CLEAR))
    print("BUILD_OK")
