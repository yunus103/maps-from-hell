"""Shared by the two cutscene sets (build_sets_yard.py, build_sets_shop.py), inside Blender: small mesh builders, a node
material shorthand, visibility culling, atlas unwrap and the light bake. Everything is modelled in Blender space (z up,
the car's nose towards -y), metres; build_sets.py turns it into game space when it writes the GLB.

A set is a list of objects, each with the custom properties
  node     the GLB node it ends up in (all objects of a node are joined)
  density  texels per metre against the others
  hi       optional: name of a detailed twin that is baked onto it (the twin stands in the light, the object does not)
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise as mnoise
from mathutils.bvhtree import BVHTree

from build_sets_tone import fbm, lin, tone  # noqa: F401

UV = 'atlas'


# ---------------------------------------------------------------- colour
def rgba(c):
    return lin(c) if isinstance(c, int) else (tuple(c) + (1.0,))[:4]


# ---------------------------------------------------------------- meshes
def obj(name, bm, mats, smooth=35, tint=None):
    """An object of a bmesh. smooth: edges below this angle are shaded round (None: flat)."""
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for m in mats if isinstance(mats, (list, tuple)) else [mats]:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if smooth is not None:
        me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
        me.set_sharp_from_angle(angle=math.radians(smooth))
    if tint is not None:
        paint(o, tint)
    return o


def paint(o, colour, rust=None):
    """Colour attribute `tint`: rgb the paint, alpha how far the material's wear goes."""
    me = o.data
    a = me.color_attributes.get('tint') or me.color_attributes.new('tint', 'FLOAT_COLOR', 'CORNER')
    c = list(rgba(colour))
    c[3] = 0.4 if rust is None else rust
    a.data.foreach_set('color', np.tile(np.array(c, np.float32), len(me.loops)))
    return o


def at(o, loc=(0, 0, 0), rot=(0, 0, 0), scale=1):
    """Places the mesh itself: objects stay at the origin, so joining keeps everything."""
    s = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    m = Matrix.Translation(loc) @ Matrix.Rotation(math.radians(rot[2]), 4, 'Z') @ Matrix.Rotation(math.radians(rot[1]), 4, 'Y') \
        @ Matrix.Rotation(math.radians(rot[0]), 4, 'X') @ Matrix.Diagonal((*s, 1))
    o.data.transform(m)
    if m.determinant() < 0:
        o.data.flip_normals()
    return o


def copy(o, name=None):
    c = o.copy()
    c.data = o.data.copy()
    c.name = name or o.name
    bpy.context.scene.collection.objects.link(c)
    return c


def join(objs, name=None):
    objs = [o for o in objs if o]
    first = objs[0]
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=first, object=first, selected_objects=objs, selected_editable_objects=objs):
            bpy.ops.object.join()
    if name:
        first.name = name
    return first


def bevel_all(bm, width, seg=1, angle=30):
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(angle)]
    if width and edges:
        bmesh.ops.bevel(bm, geom=edges, offset=width, segments=seg, profile=0.7, affect='EDGES', clamp_overlap=True)


def box(size, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, tint=None, seg=1, base=False, name='box', skip=''):
    """size (x, y, z), centred; base: standing on loc instead. skip: faces to leave out, e.g. '-z' or '-z+y'."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    if skip:
        bm.normal_update()
        gone = [skip[i:i + 2] for i in range(0, len(skip), 2)]
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if any((1 if g[0] == '+' else -1) * f.normal['xyz'.index(g[1])] > .5 for g in gone)],
                         context='FACES')
    bmesh.ops.transform(bm, matrix=Matrix.Translation((0, 0, size[2] / 2 if base else 0)) @ Matrix.Diagonal((*size, 1)), verts=bm.verts)
    bevel_all(bm, bevel, seg)
    return at(obj(name, bm, mat, tint=tint), loc, rot)


def lathe(profile, seg, mat, loc=(0, 0, 0), rot=(0, 0, 0), tint=None, smooth=35, name='lathe', arc=1.0, wobble=None):
    """profile [(r, z), ...] from bottom to top around z; r = 0 closes an end. wobble(angle, r, z) -> (r, z)."""
    bm = bmesh.new()
    rings = []
    n = seg if arc >= 1 else seg + 1
    for r, z in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
            continue
        ring = []
        for i in range(n):
            a = 2 * math.pi * arc * i / seg
            rr, zz = wobble(a, r, z) if wobble else (r, z)
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), zz)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % n
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1:
                bm.faces.new((a[i], a[j], b[0]))
            else:
                bm.faces.new((a[i], a[j], b[j], b[i]))
    return at(obj(name, bm, mat, smooth, tint), loc, rot)


def cyl(r, h, seg, mat, loc=(0, 0, 0), rot=(0, 0, 0), r2=None, tint=None, name='cyl', bevel=0.0, open_ends=''):
    """Standing on loc. open_ends: 'b' and/or 't' leave the end out."""
    r2 = r if r2 is None else r2
    p = [(r, 0), (r2, h)] if not bevel else [(r - bevel, 0), (r, bevel), (r2, h - bevel), (r2 - bevel, h)]
    if 'b' not in open_ends:
        p = [(0, 0)] + p
    if 't' not in open_ends:
        p = p + [(0, h)]
    return lathe(p, seg, mat, loc, rot, tint, name=name)


def tube(pts, r, seg, mat, tint=None, name='tube', caps=True, closed=False):
    """A round bar along a polyline."""
    pts = [Vector(p) for p in pts]
    bm = bmesh.new()
    rings, n = [], len(pts)
    up = None
    for i, p in enumerate(pts):
        a, b = pts[(i - 1) % n] if closed or i else pts[0], pts[(i + 1) % n] if closed or i < n - 1 else pts[-1]
        d = (b - a).normalized()
        if up is None:
            up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        side = d.cross(up).normalized()
        up = side.cross(d).normalized()
        rr = r[i] if isinstance(r, (list, tuple)) else r
        rings.append([bm.verts.new(p + rr * (math.cos(t) * side + math.sin(t) * up)) for t in (2 * math.pi * k / seg for k in range(seg))])
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(seg):
            bm.faces.new((a[k], b[k], b[(k + 1) % seg], a[(k + 1) % seg]))
    if caps and not closed:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj(name, bm, mat, 50, tint)


def strip(o, seg, along, across):
    """Gives a thin tube an atlas strip of its own: true scale would leave it narrower than a texel. Metres of texture per
    metre of length, and in all around."""
    me = o.data
    lay = me.uv_layers.new(name='strip')
    n = len(me.polygons) // seg
    run = 0.0
    for i in range(n):
        for k in range(seg):
            f = me.polygons[i * seg + k]
            v = [me.vertices[me.loops[l].vertex_index].co for l in f.loop_indices]
            if k == 0:
                ln = (v[1] - v[0]).length * along
            for l, (a, b) in zip(f.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lay.data[l].uv = (run + a * ln, (k + b) / seg * across)
        run += ln
    o['uv'] = 'strip'
    return o


def catenary(a, b, sag, n=10):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]


def grid(w, h, nx, ny, mat, fn=None, loc=(0, 0, 0), rot=(0, 0, 0), tint=None, name='grid', smooth=35):
    """A sheet in xy, centred; fn(x, y) -> z or (x, y, z)."""
    bm = bmesh.new()
    vs = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = w * (i / nx - .5), h * (j / ny - .5)
            p = fn(x, y) if fn else 0
            vs.append(bm.verts.new(p if isinstance(p, (tuple, Vector)) else (x, y, p)))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            bm.faces.new((vs[a], vs[a + 1], vs[a + nx + 2], vs[a + nx + 1]))
    return at(obj(name, bm, mat, smooth, tint), loc, rot)


def prism(outline, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), tint=None, bevel=0.0, name='prism'):
    """An outline in xy pulled up along z by depth."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0)) for x, y in outline]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, depth), verts=[v for v in ext['geom'] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bevel_all(bm, bevel)
    return at(obj(name, bm, mat, tint=tint), loc, rot)


def corrugated(w, h, pitch, depth, mat, loc=(0, 0, 0), rot=(0, 0, 0), tint=None, bend=0.0, seed=0, name='sheet', rows=1):
    """A corrugated sheet standing in xz (waves along x), its middle bottom on loc, front towards -y."""
    n = max(4, round(w / pitch * 4))
    bm = bmesh.new()
    g = []
    for j in range(rows + 1):
        z = h * j / rows
        row = []
        for i in range(n + 1):
            x = w * (i / n - .5)
            y = depth * (0, 1, 0, -1)[i % 4] * .5
            y += bend * mnoise.noise(Vector((x * .9 + seed * 7.3, z * .8, seed)))
            row.append(bm.verts.new((x, y, z)))
        g.append(row)
    for a, b in zip(g, g[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    return at(obj(name, bm, mat, 60, tint), loc, rot)


def panel(w, h, mat, loc, rot=(0, 0, 0), name='panel', uv=(0, 0, 1, 1)):
    """A flat picture in xz facing -y, its middle on loc, with its own 0..1 picture coordinates (layer `pic`)."""
    bm = bmesh.new()
    vs = [bm.verts.new((x * w / 2, 0, z * h / 2)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    lay = bm.loops.layers.uv.new('pic')
    f = bm.faces.new(vs)
    for loop, (u, v) in zip(f.loops, ((uv[0], uv[1]), (uv[2], uv[1]), (uv[2], uv[3]), (uv[0], uv[3]))):
        loop[lay].uv = (u, v)
    own = bm.loops.layers.uv.new('strip')
    for loop, (u, v) in zip(f.loops, ((0, 0), (w, 0), (w, h), (0, h))):
        loop[own].uv = (u, v)
    o = obj(name, bm, mat, None)
    o['uv'] = 'strip'
    return at(o, loc, rot)


def decimate(o, target):
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if n > target:
        m = o.modifiers.new('d', 'DECIMATE')
        m.ratio = target / n
        m.use_collapse_triangulate = True
        apply_modifiers(o)
    return o


def apply_modifiers(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.clear()
    o.data = me


def blob(balls, res, target, mat, name='blob'):
    """A smooth body of metaballs [(x, y, z, r) or (x, y, z, rx, ry, rz, yaw)], turned into a mesh."""
    mb = bpy.data.metaballs.new(name)
    mb.resolution = mb.render_resolution = res
    mb.threshold = 0.6
    for b in balls:
        e = mb.elements.new()
        e.co = b[:3]
        if len(b) == 4:
            e.radius = b[3]
        else:
            e.type = 'ELLIPSOID'
            r = max(b[3:6])
            e.radius = r * 1.35
            e.size_x, e.size_y, e.size_z = (v / r for v in b[3:6])
            e.rotation = Matrix.Rotation(math.radians(b[6] if len(b) > 6 else 0), 4, 'Z').to_quaternion()
    tmp = bpy.data.objects.new(name, mb)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    me.materials.clear()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    return decimate(o, target)


# ---------------------------------------------------------------- materials
class Mat:
    """Node material shorthand: every method takes sockets or constants and returns a socket."""

    def __init__(s, name):
        s.m = bpy.data.materials.new(name)
        s.m.use_nodes = True
        s.t = s.m.node_tree
        s.t.nodes.clear()
        s.pos = s.node('ShaderNodeNewGeometry').outputs['Position']
        s.nor = s.pos.node.outputs['Normal']
        s.far = None  # the one colour that light bouncing off it gets: spares the noise on every bounce

    def node(s, kind, ins=None, **props):
        n = s.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (ins or {}).items():
            s.put(n.inputs[k], v)
        return n

    def put(s, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            s.t.links.new(v, sock)
        elif sock.type == 'RGBA':
            sock.default_value = rgba(v)
        else:
            sock.default_value = v

    def math(s, op, a, b=None, c=None, clamp=False):
        n = s.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            s.put(n.inputs[i], v)
        return n.outputs[0]

    def add(s, a, b): return s.math('ADD', a, b)
    def sub(s, a, b): return s.math('SUBTRACT', a, b)
    def mul(s, a, b): return s.math('MULTIPLY', a, b)
    def inv(s, a): return s.math('SUBTRACT', 1.0, a)
    def max(s, a, b): return s.math('MAXIMUM', a, b)
    def min(s, a, b): return s.math('MINIMUM', a, b)

    def step(s, x, a, b, lo=0.0, hi=1.0):
        """Smooth step of x from a to b, onto lo..hi."""
        n = s.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP', clamp=True)
        for k, v in zip((0, 1, 2, 3, 4), (x, a, b, lo, hi)):
            s.put(n.inputs[k], v)
        return n.outputs[0]

    def xyz(s, v=None):
        return s.node('ShaderNodeSeparateXYZ', {0: v or s.pos}).outputs

    def vec(s, x=0.0, y=0.0, z=0.0):
        return s.node('ShaderNodeCombineXYZ', {0: x, 1: y, 2: z}).outputs[0]

    def scaled(s, v, k):
        n = s.node('ShaderNodeVectorMath', operation='MULTIPLY')
        s.put(n.inputs[0], v or s.pos)
        n.inputs[1].default_value = (k,) * 3 if isinstance(k, (int, float)) else k
        return n.outputs[0]

    def shifted(s, v, d):
        n = s.node('ShaderNodeVectorMath', operation='ADD')
        s.put(n.inputs[0], v or s.pos)
        s.put(n.inputs[1], d)
        return n.outputs[0]

    def noise(s, scale, detail=4, rough=.55, vec=None, stretch=None, warp=0.0, colour=False):
        v = vec or s.pos
        if stretch:
            v = s.scaled(v, stretch)
        n = s.node('ShaderNodeTexNoise', {'Vector': v, 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': warp})
        return n.outputs['Color' if colour else 0]

    def voronoi(s, scale, feature='F1', vec=None, out='Distance', rand=1.0):
        n = s.node('ShaderNodeTexVoronoi', {'Vector': vec or s.pos}, feature=feature)
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = rand
        return n.outputs[out]

    def mix(s, f, a, b, mode='MIX'):
        n = s.node('ShaderNodeMix', data_type='RGBA', blend_type=mode)
        s.put(n.inputs['Factor'] if not n.inputs[0].is_unavailable else n.inputs[0], f)
        socks = [i for i in n.inputs if i.type == 'RGBA']
        s.put(socks[0], a)
        s.put(socks[1], b)
        return next(o for o in n.outputs if o.type == 'RGBA')

    def ramp(s, x, *stops):
        n = s.node('ShaderNodeValToRGB', {0: x})
        e = n.color_ramp.elements
        while len(e) < len(stops):
            e.new(0.5)
        for el, (p, c) in zip(e, stops):
            el.position, el.color = p, rgba(c)
        return n.outputs[0]

    def attr(s, name='tint'):
        n = s.node('ShaderNodeAttribute', attribute_name=name)
        return n.outputs['Color'], n.outputs['Alpha']

    def rand(s, scale_xyz, shift=0.0):
        """A random value per cell of a grid."""
        v = s.node('ShaderNodeVectorMath', operation='FLOOR')
        s.put(v.inputs[0], s.scaled(s.pos, scale_xyz))
        return s.node('ShaderNodeTexWhiteNoise', {0: s.shifted(v.outputs[0], (shift,) * 3)}).outputs['Value']

    def ao(s, dist, inside=False):
        return s.node('ShaderNodeAmbientOcclusion', {'Distance': dist}, samples=4, inside=inside).outputs['AO']

    def image(s, img, uv='pic', extend='EXTEND'):
        n = s.node('ShaderNodeTexImage', {'Vector': s.node('ShaderNodeUVMap', uv_map=uv).outputs[0]}, extension=extend)
        n.image = img
        return n.outputs['Color'], n.outputs['Alpha']

    def bump(s, height, dist=0.01, strength=1.0, normal=None, bevel=0.0):
        if bevel:
            normal = s.node('ShaderNodeBevel', {'Radius': bevel}, samples=2).outputs[0]
        n = s.node('ShaderNodeBump', {'Height': height, 'Distance': dist, 'Strength': strength})
        s.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def round_edges(s, radius):
        return s.node('ShaderNodeBevel', {'Radius': radius}, samples=2).outputs[0]

    def out(s, colour, rough=.8, metal=0.0, normal=None, emit=None, power=0.0, spec=.35, coat=0.0):
        b = s.node('ShaderNodeBsdfPrincipled', {'Base Color': colour, 'Roughness': rough, 'Metallic': metal, 'Normal': normal,
                                                'Specular IOR Level': spec, 'Coat Weight': coat})
        if emit is not None:
            s.put(b.inputs['Emission Color'], emit)
            s.put(b.inputs['Emission Strength'], power)
        s.end(b.outputs[0])
        return s.m

    def end(s, shader):
        if s.far is not None:
            d = s.node('ShaderNodeBsdfDiffuse', {0: s.far})
            shader = s.node('ShaderNodeMixShader', {0: s.node('ShaderNodeLightPath').outputs['Is Camera Ray'], 1: d.outputs[0], 2: shader}).outputs[0]
        s.t.links.new(shader, s.node('ShaderNodeOutputMaterial').inputs[0])

    def glow(s, colour, power=1.0):
        e = s.node('ShaderNodeEmission', {0: colour, 1: power})
        s.t.links.new(e.outputs[0], s.node('ShaderNodeOutputMaterial').inputs[0])
        return s.m


RUST = ((0.0, 0x24140c), (0.35, 0x4d2412), (0.6, 0x83431c), (0.82, 0xb0652a), (1.0, 0xc98a4a))


def rust_colour(s, scale=5.0):
    n = s.add(s.mul(s.noise(scale, 8, .65), .75), s.mul(s.noise(scale * 7, 3), .25))
    return s.ramp(s.step(n, .3, .7), *RUST)


def worn_paint(name, colour=None, rust=None, gloss=.45, dust=.35, dust_colour=0xa8875f, scale=1.6, streaks=.5, edge=.004, fade=.25,
               metal=0.0, coat=0.0):
    """Painted metal with rust where it chips and gathers, streaks down the sides and dust on what looks up. Colour and
    rust (0..1) come from the attribute `tint` unless given."""
    s = Mat(name)
    c, a = s.attr()
    c, a = (c if colour is None else rgba(colour)), (a if rust is None else rust)
    s.far = s.mix(.3, c, 0x7a5238)
    big, small = s.noise(scale, 9, .62), s.noise(scale * 9, 5, .6)
    streak = s.noise(1.0, 4, .6, stretch=(9, 9, .5))
    hollow = s.inv(s.ao(.12))
    m = s.add(s.add(s.mul(big, .62), s.mul(small, .26)), s.add(s.mul(streak, .12 * streaks), s.mul(hollow, .3)))
    limit = s.step(a, 0.0, 1.0, .86, .34)
    mask = s.step(m, s.sub(limit, .02), s.add(limit, .05))
    halo = s.mul(s.step(m, s.sub(limit, .14), s.add(limit, .02)), .55)
    faded = s.mix(s.mul(s.noise(2.7, 5), fade), c, 0xcdbfae)
    faded = s.mix(s.mul(s.step(streak, .5, .8), s.mul(.5, streaks)), faded, 0x3a2a1e, 'MULTIPLY')
    col = s.mix(halo, faded, 0x9a5a30, 'MULTIPLY')
    col = s.mix(mask, col, rust_colour(s))
    up = s.step(s.xyz(s.nor)[2], .35, .95)
    lie = s.mul(s.mul(up, s.step(s.noise(3.1, 6, .6), .32, .68)), dust)
    col = s.mix(lie, col, dust_colour)
    col = s.mix(s.mul(hollow, .55), col, 0x1a120c)
    h = s.add(s.mul(mask, -.5), s.mul(s.mul(s.noise(60, 3), mask), .9))
    r = s.mix(s.max(mask, lie), (gloss,) * 3, (.92,) * 3)
    return s.out(col, r, normal=s.bump(h, .004, .8, bevel=edge), metal=metal, coat=coat)


def plain(name, colour, rough=.8, var=.25, scale=6.0, dirt=.4, bump=.002, edge=.003, metal=0.0, spec=.3, attr=False):
    """One colour with a little life in it: noise, dirt in the hollows, soft edges."""
    s = Mat(name)
    c = s.attr()[0] if attr else rgba(colour)
    s.far = c
    n = s.noise(scale, 6, .6)
    col = s.mix(s.mul(s.step(n, .35, .7), var), c, 0x2a1d14, 'MULTIPLY')
    col = s.mix(s.mul(s.step(n, .65, .3), var * .5), col, 0xe8d8bd, 'SCREEN')
    col = s.mix(s.mul(s.inv(s.ao(.15)), dirt), col, 0x140d08)
    return s.out(col, rough, metal, s.bump(s.noise(scale * 12, 4), bump, .6, bevel=edge), spec=spec)


def wood(name, light=0xa87d4f, dark=0x5a3b22, along=0, plank=0.0, rough=.75, worn=.5):
    """Grain along an axis (0 x, 1 y, 2 z); plank: board width for a tone per board (over the next axis)."""
    s = Mat(name)
    s.far = s.mix(.6, light, dark)
    k = [14, 14, 14]
    k[along] = .8
    g = s.noise(3.0, 7, .6, stretch=tuple(k), warp=.6)
    col = s.mix(s.step(g, .3, .72), light, dark)
    if plank:
        cell = [0.0, 0.0, 0.0]
        cell[(along + 1) % 3] = 1 / plank
        col = s.mix(s.mul(s.rand(tuple(cell)), .45), col, 0x6b4a30, 'MULTIPLY')
    col = s.mix(s.mul(s.step(s.noise(2.2, 5), .45, .75), worn), col, 0x2b1d12, 'MULTIPLY')
    col = s.mix(s.mul(s.inv(s.ao(.1)), .6), col, 0x120a05)
    return s.out(col, rough, normal=s.bump(g, .003, .6, bevel=.004))


def rubber(name='rubber', dust=.35):
    s = Mat(name)
    s.far = 0x2a2624
    n = s.noise(7, 6)
    col = s.mix(s.mul(s.step(n, .4, .75), .5), 0x1c1a1a, 0x3a332c)
    up = s.step(s.xyz(s.nor)[2], .2, .95)
    col = s.mix(s.mul(s.mul(up, s.step(s.noise(4, 5), .3, .7)), dust), col, 0x8a7152)
    col = s.mix(s.mul(s.inv(s.ao(.1)), .7), col, 0x060505)
    return s.out(col, .85, normal=s.bump(s.noise(80, 2), .001, .5), spec=.2)


def picture(name, img, wear=.4, rough=.75, tone=0xb9a383, bump=0.0, emit=0.0):
    """A painted or printed panel; img covers its layer `pic`."""
    s = Mat(name)
    c, _ = s.image(img)
    n = s.noise(5, 7, .62)
    col = s.mix(s.mul(s.step(n, .5, .72), wear), c, tone, 'MULTIPLY')
    if emit:
        return s.out(col, rough, emit=col, power=emit)
    return s.out(col, rough, normal=s.bump(s.noise(40, 3), .001, .4))


# ---------------------------------------------------------------- pictures
def save_png(px, path):
    """px (h, w, 3) display values, top row first."""
    h, w = px.shape[:2]
    im = bpy.data.images.new('out', w, h, alpha=False, float_buffer=False)
    a = np.ones((h, w, 4), np.float32)
    a[..., :3] = px[::-1]
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw = path
    im.file_format = 'JPEG' if path.endswith('.jpg') else 'PNG'
    im.save()
    bpy.data.images.remove(im)


def pixels(im):
    """An image as (h, w, 3) float32, top row first."""
    a = np.empty(im.size[0] * im.size[1] * im.channels, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], im.channels)[::-1, :, :3]


# ---------------------------------------------------------------- Cycles
def cycles(samples, gpu=True, bounces=4):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = bounces
    sc.cycles.diffuse_bounces = bounces
    sc.cycles.glossy_bounces = 3
    sc.cycles.sample_clamp_indirect = 8
    sc.cycles.blur_glossy = 1.0
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    if gpu:
        p = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA'):
            try:
                p.compute_device_type = kind
                p.get_devices()
                break
            except TypeError:
                continue
        for d in p.devices:
            d.use = d.type != 'CPU'
        sc.cycles.device = 'GPU'
    else:
        sc.cycles.device = 'CPU'


def camera(eye, target, vfov, size):
    sc = bpy.context.scene
    cam = sc.camera
    if not cam:
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(cam)
        sc.camera = cam
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.angle = math.radians(vfov)
    cam.data.clip_start, cam.data.clip_end = .05, 500
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    return cam


def shoot(path, eye, target, vfov=40, size=(960, 540), grade=None):
    """A Cycles picture of the scene through the grade of the bake."""
    sc = bpy.context.scene
    camera(eye, target, vfov, size)
    sc.cycles.use_denoising = True
    sc.render.image_settings.file_format = 'OPEN_EXR'
    sc.render.image_settings.color_depth = '16'
    sc.render.filepath = path + '.exr'
    sc.view_settings.view_transform = 'Raw'
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path + '.exr')
    im.colorspace_settings.name = 'Non-Color'
    save_png((grade or tone)(pixels(im)), path)
    bpy.data.images.remove(im)
    import os
    os.remove(path + '.exr')


# ---------------------------------------------------------------- what the cameras can see
def soup(objs):
    """World triangles of the objects: points (n, 3, 3), object index, polygon index."""
    P, O, F = [], [], []
    for k, o in enumerate(objs):
        me = o.data
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', v)
        t = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', t)
        p = np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get('polygon_index', p)
        P.append(v.reshape(-1, 3)[t.reshape(-1, 3)])
        O.append(np.full(len(p), k))
        F.append(p)
    return np.concatenate(P), np.concatenate(O), np.concatenate(F)


def mark_visible(objs, eyes, two_sided=(), others=(), gap=.06):
    """Face attribute `seen`: whether any eye sees the face past the others. Unseen faces cost no texture and leave the file.
    others: what only stands in the way."""
    tri, owner, face = soup(objs)
    n = len(tri)
    every = np.concatenate([tri, soup(others)[0]]) if others else tri
    bvh = BVHTree.FromPolygons([Vector(p) for p in every.reshape(-1, 3)], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(every))], all_triangles=True)
    eyes = np.asarray(eyes, np.float64)
    nor = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]).astype(np.float64)
    front = nor @ eyes.T - (nor * tri[:, 0]).sum(1)[:, None] > 0
    both = np.array([objs[o].name.startswith(tuple(two_sided)) if two_sided else False for o in range(len(objs))])
    front |= both[owner][:, None]
    eye = [Vector(e) for e in eyes]
    w = np.array([(1 / 3, 1 / 3, 1 / 3), (.9, .05, .05), (.05, .9, .05), (.05, .05, .9), (.48, .48, .04), (.04, .48, .48), (.48, .04, .48),
                  (.6, .2, .2), (.2, .6, .2), (.2, .2, .6)])
    keep, recent = np.zeros(n, bool), []
    for i in range(n):
        spots = [Vector(p) for p in w @ tri[i]]
        order = [e for e in recent if front[i, e]] + [e for e in np.flatnonzero(front[i]) if e not in recent]
        for e in order:
            for p in spots:
                d = p - eye[e]
                ln = d.length
                if bvh.ray_cast(eye[e], d / ln, ln - min(gap, ln * .02))[0] is None:
                    keep[i] = True
                    break
            if keep[i]:
                recent = [e] + [r for r in recent if r != e][:5]
                break
    wrong = {}  # seen from behind only: such a face is wound the wrong way and would leave a hole
    for i in np.flatnonzero(~keep):
        c = Vector(tri[i].mean(0))
        for e in np.flatnonzero(~front[i])[::3]:
            d = c - eye[e]
            if d.length > 1e-6 and bvh.ray_cast(eye[e], d.normalized(), d.length - .003)[0] is None:
                k = objs[owner[i]].name.split('.')[0]
                wrong[k] = wrong.get(k, 0) + float(np.linalg.norm(nor[i])) / 2
                break
    print('## from behind, m2:', {k: round(v, 3) for k, v in sorted(wrong.items(), key=lambda q: -q[1])[:14] if v > .002})
    total = 0
    for k, o in enumerate(objs):
        seen = np.zeros(len(o.data.polygons), bool)
        mine = owner == k
        np.logical_or.at(seen, face[mine], keep[mine])
        a = o.data.attributes.get('seen') or o.data.attributes.new('seen', 'BOOLEAN', 'FACE')
        a.data.foreach_set('value', seen)
        total += int(seen.sum())
    print('## seen', keep.sum(), 'of', n, 'triangles')


# ---------------------------------------------------------------- atlas
def unwrap(objs, angle=66):
    """Islands in true scale times the object's density, seen faces only."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        me = o.data
        lay = me.uv_layers.get(UV) or me.uv_layers.new(name=UV)
        me.uv_layers.active = lay
        lay.active_render = False
        seen = np.empty(len(me.polygons), bool)
        me.attributes['seen'].data.foreach_get('value', seen)
        lay.data.foreach_set('uv', np.full(len(me.loops) * 2, -1, np.float32))  # a new layer covers the whole square
        if not seen.any():
            continue
        if o.get('uv') == 'strip':
            uv = np.empty(len(me.loops) * 2, np.float32)
            me.uv_layers['strip'].data.foreach_get('uv', uv)
            uv = uv.reshape(-1, 2) * o['density']
            uv[~np.repeat(seen, [p.loop_total for p in me.polygons])] = -1
            lay.data.foreach_set('uv', uv.ravel())
            continue
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        me.polygons.foreach_set('select', seen)
        me.polygons.foreach_set('hide', ~seen)
        me.update()
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        bpy.ops.mesh.select_all(action='SELECT')
        if not o.get('uv'):
            bpy.ops.uv.smart_project(angle_limit=math.radians(o.get('angle', angle)), island_margin=0, area_weight=.4, correct_aspect=False,
                                     scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        o.select_set(False)
        if o.get('uv') == 'sides':
            sides(o, seen)
        rescale(o, seen)


def sides(o, seen):
    """Unwraps a crumpled body from its five sides (in its own frame, custom property `turn`): far fewer islands than an angle
    limit gives. Faces follow their neighbours where they can."""
    me = o.data
    c, s = math.cos(math.radians(o['turn'])), math.sin(math.radians(o['turn']))
    dirs = np.array([(c, s, 0), (-c, -s, 0), (-s, c, 0), (s, -c, 0), (0, 0, 1), (0, 0, -1)])
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    nor = np.array([f.normal for f in bm.faces])
    fit = nor @ dirs.T
    side = fit.argmax(1)
    near = [[g.index for e in f.edges for g in e.link_faces if g is not f and seen[g.index]] for f in bm.faces]
    for _ in range(6):
        new = side.copy()
        for i, ns in enumerate(near):
            if len(ns) > 1 and seen[i]:
                votes = np.bincount(side[ns], minlength=6)
                k = votes.argmax()
                if votes[k] * 2 > len(ns) and fit[i, k] > .3:
                    new[i] = k
        if (new == side).all():
            break
        side = new
    area = np.array([f.calc_area() for f in bm.faces])

    def flood():
        island, groups = np.full(len(near), -1), []
        for i in np.flatnonzero(seen):
            if island[i] >= 0:
                continue
            stack, got = [i], [i]
            island[i] = len(groups)
            while stack:
                for j in near[stack.pop()]:
                    if island[j] < 0 and side[j] == side[i]:
                        island[j] = len(groups)
                        stack.append(j)
                        got.append(j)
            groups.append(got)
        return island, groups
    for limit in (.01, .03, .06, .10, .10):  # crumbs go to the neighbour they lie flattest against
        island, groups = flood()
        for g in groups:
            if area[g].sum() > limit:
                continue
            border = [side[j] for i in g for j in near[i] if island[j] != island[i]]
            for k in sorted(set(border), key=lambda k: -border.count(k)):
                if fit[g, k].min() > .04:
                    side[g] = k
                    break
    island, _ = flood()
    lay = bm.loops.layers.uv[UV]
    ax = {0: (dirs[2], dirs[4]), 1: (dirs[3], dirs[4]), 2: (dirs[1], dirs[4]), 3: (dirs[0], dirs[4]), 4: (dirs[0], dirs[2]), 5: (dirs[1], dirs[2])}
    for f in bm.faces:
        if seen[f.index]:
            a, b = ax[side[f.index]]
            for l in f.loops:
                p = np.array(l.vert.co) * (.4 if side[f.index] == 5 else 1)  # undersides are dark and hardly seen
                l[lay].uv = (p @ a + island[f.index] * 40, p @ b)
    bm.to_mesh(me)
    bm.free()


def rescale(o, seen):
    """Undoes the projection's scaling: 1 uv = 1 m / density."""
    me = o.data
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[UV].data.foreach_get('uv', uv)
    uv = uv.reshape(-1, 2)
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    v = v.reshape(-1, 3)
    if o.get('uv') in ('top', 'front'):  # flat from above, or from the front of a sheet that stands at angle `turn`
        li = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get('vertex_index', li)
        p = v[li]
        if o['uv'] == 'front':
            t = math.radians(o['turn'])
            p = np.stack([p[:, 0] * math.cos(t) + p[:, 1] * math.sin(t), p[:, 2]], 1)
        uv[:] = p[:, :2] * o['density']
    else:
        me.calc_loop_triangles()
        tl = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get('loops', tl)
        tv = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', tv)
        tp = np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get('polygon_index', tp)
        ok = seen[tp]
        a, b = uv[tl.reshape(-1, 3)[ok]], v[tv.reshape(-1, 3)[ok]]
        e1, e2 = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]
        au = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum()
        ap = np.linalg.norm(np.cross(b[:, 1] - b[:, 0], b[:, 2] - b[:, 0]), axis=1).sum()
        uv *= math.sqrt(ap / max(au, 1e-12)) * o['density']
    loops_seen = np.repeat(seen, [p.loop_total for p in me.polygons])
    uv[~loops_seen] = -1
    me.uv_layers[UV].data.foreach_set('uv', uv.ravel())


def pack(objs, size, margin=4):
    """All islands of all objects into one square."""
    bpy.ops.object.select_all(action='DESELECT')
    objs = [o for o in objs if any(d.value for d in o.data.attributes['seen'].data)]
    for o in objs:
        o.select_set(True)
        o.data.uv_layers.active = o.data.uv_layers[UV]
    # The packer corrects for the shape of a material's active picture, and wrongly once it turns an island: give all a square one.
    square = bpy.data.images.new('square', 8, 8)
    stand_ins = []
    for m in {slot.material for o in objs for slot in o.material_slots}:
        n = m.node_tree.nodes.new('ShaderNodeTexImage')
        n.image = square
        m.node_tree.nodes.active = n
        stand_ins.append((m.node_tree.nodes, n))
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, rotate_method='AXIS_ALIGNED', scale=True, margin_method='FRACTION', margin=margin / size,
                            shape_method='CONCAVE', merge_overlap=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    for nodes, n in stand_ins:
        nodes.remove(n)
    bpy.data.images.remove(square)
    area = ground = 0
    for o in objs:
        me = o.data
        me.polygons.foreach_set('hide', np.zeros(len(me.polygons), bool))
        me.vertices.foreach_set('hide', np.zeros(len(me.vertices), bool))
        me.edges.foreach_set('hide', np.zeros(len(me.edges), bool))
        a, b = uv_area(o)
        area += a
        if a:
            o['texels'] = math.sqrt(a / b) * size
    kinds = {}
    for o in objs:
        kinds.setdefault(o.name.split('.')[0].rstrip('0123456789'), []).append((o.get('texels', 0), uv_area(o)[0] * 100, islands(o), sum((len(p.vertices) - 2) * d.value for p, d in zip(o.data.polygons, o.data.attributes['seen'].data))))
    print(f'## atlas {area:.0%} used; kind: texels per metre, % of the atlas, islands, triangles')
    for k, v in sorted(kinds.items(), key=lambda kv: -sum(x[1] for x in kv[1]))[:40]:
        print(f'##   {k:14} {np.mean([x[0] for x in v]):5.0f} {sum(x[1] for x in v):6.2f} {sum(x[2] for x in v):6d} {sum(x[3] for x in v):6d}')


def islands(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    lay, seen = bm.loops.layers.uv[UV], bm.faces.layers.bool.get('seen')
    todo = {f for f in bm.faces if f[seen]}
    n = 0
    while todo:
        n += 1
        stack = [todo.pop()]
        while stack:
            f = stack.pop()
            for l in f.loops:
                m = l.link_loop_radial_next
                if m.face in todo and (l[lay].uv - m.link_loop_next[lay].uv).length < 1e-5 and (l.link_loop_next[lay].uv - m[lay].uv).length < 1e-5:
                    todo.discard(m.face)
                    stack.append(m.face)
    bm.free()
    return n


def uv_area(o):
    me = o.data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[UV].data.foreach_get('uv', uv)
    tl = np.empty(n * 3, np.int32)
    me.loop_triangles.foreach_get('loops', tl)
    tv = np.empty(n * 3, np.int32)
    me.loop_triangles.foreach_get('vertices', tv)
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    a, b = uv.reshape(-1, 2)[tl.reshape(-1, 3)], v.reshape(-1, 3)[tv.reshape(-1, 3)]
    e1, e2 = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]
    au = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2
    ap = np.linalg.norm(np.cross(b[:, 1] - b[:, 0], b[:, 2] - b[:, 0]), axis=1) / 2
    ok = au > 1e-12
    return float(au[ok].sum()), float(ap[ok].sum())


# ---------------------------------------------------------------- bake
def target_image(name, size):
    im = bpy.data.images.new(name, size, size, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    return im


def aim(objs, im):
    """Makes im the image every material of objs bakes into."""
    for m in {m for o in objs for m in o.data.materials if m}:
        n = m.node_tree.nodes.get('bake') or m.node_tree.nodes.new('ShaderNodeTexImage')
        n.name = 'bake'
        n.image = im
        uv = m.node_tree.nodes.get('bakeuv') or m.node_tree.nodes.new('ShaderNodeUVMap')
        uv.name, uv.uv_map = 'bakeuv', UV
        m.node_tree.links.new(uv.outputs[0], n.inputs[0])
        for x in m.node_tree.nodes:
            x.select = False
        n.select = True
        m.node_tree.nodes.active = n


def bake(o, im, kind='COMBINED', hi=(), margin=6, cage=.045, clear=False):
    """Bakes o (or its detailed twins hi onto it) into im."""
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    for h in hi or ():
        h.select_set(True)
    bpy.context.view_layer.objects.active = o
    o.data.uv_layers.active = o.data.uv_layers[UV]
    aim([o], im)
    b = bpy.context.scene.render.bake
    b.use_selected_to_active = bool(hi)
    b.cage_extrusion = cage
    b.max_ray_distance = cage * 2.5
    b.margin, b.margin_type = margin, 'EXTEND'
    b.use_clear = clear
    b.target = 'IMAGE_TEXTURES'
    kw = {'COMBINED': {'pass_filter': {'EMIT', 'DIRECT', 'INDIRECT', 'DIFFUSE', 'GLOSSY', 'TRANSMISSION'}}, 'DIFFUSE': {'pass_filter': {'COLOR'}}}
    bpy.ops.object.bake(type=kind, **kw.get(kind, {}))


def denoise(px, albedo, tmp):
    """Open Image Denoise over a whole atlas (its gaps already filled); the noise-free albedo keeps the detail."""
    h, w = px.shape[:2]
    sc = bpy.context.scene
    t = bpy.data.node_groups.new('clean', 'CompositorNodeTree')
    t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    node, ims = t.nodes.new('CompositorNodeDenoise'), []
    for key, a in (('Image', px), ('Albedo', albedo)):
        im = target_image(key, w)
        im.pixels.foreach_set(np.dstack([a, np.ones((h, w), np.float32)])[::-1].astype(np.float32).ravel())
        im.update()
        n = t.nodes.new('CompositorNodeImage')
        n.image = im
        t.links.new(n.outputs[0], node.inputs[key])
        ims.append(im)
    t.links.new(node.outputs[0], t.nodes.new('NodeGroupOutput').inputs[0])
    sc.compositing_node_group = t
    sc.render.use_compositing = True
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    if not sc.camera:
        sc.camera = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(sc.camera)
    sc.view_settings.view_transform = 'Raw'
    f = sc.render.image_settings
    f.file_format, f.color_mode, f.color_depth = 'OPEN_EXR', 'RGB', '32'
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(tmp)
    im.colorspace_settings.name = 'Non-Color'
    out = take(im)[..., :3].copy()
    for x in (im, *ims):
        bpy.data.images.remove(x)
    return out


def take(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)[::-1]


# ---------------------------------------------------------------- out
def export(objs, origin=(0, 0, 0), unit=1.0):
    """Seen triangles of the objects in game space: positions (height divided by unit), uv (v down)."""
    P, T = [], []
    for o in objs:
        me = o.data
        me.calc_loop_triangles()
        seen = np.empty(len(me.polygons), bool)
        me.attributes['seen'].data.foreach_get('value', seen)
        n = len(me.loop_triangles)
        tl = np.empty(n * 3, np.int32)
        me.loop_triangles.foreach_get('loops', tl)
        tv = np.empty(n * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', tv)
        tp = np.empty(n, np.int32)
        me.loop_triangles.foreach_get('polygon_index', tp)
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', v)
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[UV].data.foreach_get('uv', uv)
        ok = seen[tp]
        P.append(v.reshape(-1, 3)[tv.reshape(-1, 3)[ok]].reshape(-1, 3))
        T.append(uv.reshape(-1, 2)[tl.reshape(-1, 3)[ok]].reshape(-1, 2))
    p, t = np.concatenate(P) - np.array(origin, np.float32), np.concatenate(T)
    return np.stack([p[:, 0], p[:, 2] / unit, -p[:, 1]], 1), np.stack([t[:, 0], 1 - t[:, 1]], 1)


def rng(seed):
    return random.Random(seed)
