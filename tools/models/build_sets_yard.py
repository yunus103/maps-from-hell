"""The scrapyard at golden hour (cutscenes). Runs inside Blender, see build_sets.py."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise as mnoise

import build_sets_kit as K
import build_sets_wreck as W
from build_sets_props import drum, engine, pallet, tea_glass, tyre, tyre_pile
from build_sets_tone import SUN_YARD, grade_yard as grade  # noqa: F401

TEX = 'C:/PROJECTS/maps-from-hell/assets/raw/build_sets/tex/'
SUN_FROM = Vector(SUN_YARD).normalized()
SUN_COLOUR, SUN_POWER = (1.0, .56, .25), 11.0
BOOM_TIP = (0.0, 0.0, 8.6)
MAGNET_REST = 5.0  # height of its contact face
MAGNET_TOP = 0.98  # from the contact face to the hook
FLOOR_R = 34

L, P = (1920, 1080), (1080, 1920)
CAMS = {  # eye, target, vertical field of view, size
    'start': ((-4.6, -7.8, .6), (0, 0, 1.3), 42, L), 'hero': ((-3.1, -4.1, 1.2), (0, 0, .95), 42, L), 'other': ((3.1, -4.1, 1.2), (0, 0, .95), 42, L),
    'start_p': ((-4.6, -7.8, .6), (0, 0, 1.5), 62, P), 'hero_p': ((-3.1, -4.1, 1.2), (0, 0, .8), 62, P), 'low': ((-2.2, -4.2, .4), (.4, 0, 1.3), 50, L),
    'magnet': ((-3.6, -5.2, .7), (0, 0, 3.2), 58, L), 'back': ((2.9, 4.0, 1.5), (-.3, 0, .7), 45, L), 'ground': ((0, -5, 1.6), (0, -1.5, 0), 45, L), 'top': ((0, -3, 28), (0, 0, 0), 52, L),
    'dog': ((-1.0, 3.9, .75), (0, 6.35, .12), 24, L), 'cat': ((2.7, 2.0, 1.35), (3.98, 4.1, .95), 24, L), 'stack': ((3.0, -1.5, 1.4), (8.4, 1, 1.2), 40, L), 'left': ((3.2, 0, 1.4), (-8, 1, 1.2), 50, L),
}
NAME = 'yard'
STORE = 'C:/PROJECTS/maps-from-hell/assets/raw/build_sets'

# Where the scene may put its camera (Blender space). The unseen side of everything is left out of the file.
EYES = [(x, y, z) for z in (.35, 1.2, 2.6) for x, y in
        ((-4.7, -7.8), (-4.2, -6.4), (-3.4, -4.6), (-3.2, -3.2), (4.7, -7.8), (4.2, -6.4), (3.4, -4.6), (3.2, -3.2), (0, -4.4), (-4.6, 0), (4.4, 0),
         (-3.2, 3.6), (3.2, 3.6), (0, 4.6), (-4.6, -9.6), (4.6, -9.6), (-1.6, -4.4), (1.6, -4.4))]
EYES += [(x, y, z) for z in (4.2,) for x, y in ((-4, -5), (4, -5), (0, 4.5), (-3.5, 2))]


# ---------------------------------------------------------------- sky
def sky(w=2048, h=1024):
    """Full sphere of scene light, (h, w, 3), top row up; column 0 looks to -x and turns through -y."""
    v, u = np.mgrid[0:h, 0:w].astype(np.float32)
    el = (0.5 - (v + .5) / h) * math.pi
    az = ((u + .5) / w - .5) * 2 * math.pi
    x, y, z = np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)
    s = np.array(SUN_FROM)
    flat = np.hypot(s[0], s[1])
    side = np.clip((x * s[0] + y * s[1]) / flat / np.maximum(np.cos(el), 1e-3) * .5 + .5, 0, 1)[..., None]  # 1 towards the sun
    e = np.clip(z, 0, 1)[..., None]

    def grad(stops):
        t = e[..., 0] ** .6
        return np.stack([np.interp(t, [p for p, _ in stops], [K.lin(c)[k] for _, c in stops]) for k in range(3)], -1)
    towards = grad(((0, 0xffc07a), (.22, 0xffb27c), (.42, 0xf0ae88), (.60, 0xbca2ac), (.80, 0x7690ba), (1, 0x4a6ea6)))
    away = grad(((0, 0xf4bd8e), (.22, 0xecab8c), (.40, 0xd0a199), (.56, 0x9a9cb4), (.76, 0x6288b8), (1, 0x44699f)))
    c = away * (1 - side) + towards * side
    # clouds: a warped sheet above, lit from the sun's side
    zz = np.maximum(z, .015) + .10
    px, py = x / zz, y / zz

    def density(px, py):
        qx = K.fbm(px * .35 + 9, py * .35 + 3, 4, 4) - .5
        qy = K.fbm(px * .35 + 31, py * .35 + 17, 5, 4) - .5
        return K.fbm(px * .55 + qx * 2.2 + 40, py * 1.0 + qy * 2.2 + 60, 6, 7, .56)
    d = density(px, py)
    toward = density(px + s[0] * .16, py + s[1] * .16)
    cover = np.clip((d - .505) / .15, 0, 1)
    cover = cover * cover * (3 - 2 * cover) * np.clip((z - .01) / .10, 0, 1) * .92
    lit = np.clip(.58 + (d - toward) * 6.5, 0, 1)[..., None]
    dark = np.array(K.lin(0xb8929a)[:3]) * (1 - side) + np.array(K.lin(0xc08a86)[:3]) * side
    bright = np.array(K.lin(0xffd0a0)[:3]) * (1 - side) + np.array(K.lin(0xffd59a)[:3]) * side * 1.35
    cloud = dark * (1 - lit) + bright * lit
    c = c * (1 - cover[..., None]) + cloud * cover[..., None]
    # the sun's glow
    cosang = np.clip(x * s[0] + y * s[1] + z * s[2], -1, 1)
    ang = np.degrees(np.arccos(cosang))[..., None]
    glow = np.exp(-(ang / 7) ** 1.2) * 2.2 + np.exp(-ang / 26) * .62
    c = c + glow * np.array(K.lin(0xffa655)[:3])
    c = np.where(z[..., None] < 0, c * .35 + np.array(K.lin(0x6b4a34)[:3]) * .3, c)
    return c.astype(np.float32)


def sky_image(c, name='sky'):
    h, w = c.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    a = np.ones((h, w, 4), np.float32)
    a[..., :3] = c[::-1]
    im.pixels.foreach_set(a.ravel())
    im.pack()
    return im


def light(env):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('sky')
    sc.world = w
    t = w.node_tree
    n = t.nodes.new('ShaderNodeTexEnvironment')
    n.image = env
    bg = next(x for x in t.nodes if x.type == 'BACKGROUND')
    t.links.new(n.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 1.0
    s = bpy.data.lights.new('sun', 'SUN')
    s.energy, s.color, s.angle = SUN_POWER, SUN_COLOUR, math.radians(1.1)
    o = bpy.data.objects.new('sun', s)
    o.rotation_euler = SUN_FROM.to_track_quat('Z', 'Y').to_euler()
    sc.collection.objects.link(o)


# ---------------------------------------------------------------- ground
PUDDLES = ((-4.0, -4.1, 1.15, .5, .5), (3.9, -1.0, .62, 1.25, 0), (1.9, -5.0, 1.0, .42, -.2), (-3.0, 5.9, 1.2, .45, .1), (-3.9, 2.6, .5, .85, .3))


def ground_material():
    s = K.Mat('ground')
    s.far = 0x8a7458
    x, y, _ = s.xyz()
    fine, mid, big = s.noise(11, 8, .68), s.noise(1.7, 7, .6), s.noise(.35, 5, .55)
    # packed dirt with gravel
    dirt = s.ramp(s.step(s.add(s.mul(mid, .6), s.mul(fine, .4)), .3, .7), (0, 0x5a4230), (.45, 0x86664a), (.75, 0xa3835f), (1, 0xb89a74))
    dirt = s.mix(s.step(big, .42, .68), dirt, 0x6f5540, 'MULTIPLY')
    lump = s.shifted(s.pos, s.scaled(s.noise(24, 2, colour=True), .05))
    stones = s.voronoi(17, vec=lump)
    which = s.voronoi(17, out='Color', vec=lump)
    size = s.xyz(which)[2]
    pebble = s.mul(s.step(stones, s.mul(size, .34), s.mul(size, .24)), s.step(s.xyz(which)[0], .55, .60))
    slab_edge = s.step(s.max(s.sub(s.math('ABSOLUTE', x), 3.9), s.sub(s.math('ABSOLUTE', s.add(y, .2)), 5.1)), -.2, .5)
    pebble = s.mul(pebble, slab_edge)
    dirt = s.mix(pebble, dirt, s.ramp(s.xyz(which)[1], (0, 0x5d4a38), (.5, 0x84694c), (1, 0xa98a66)))
    # the old slab in the middle: broken edge, joints, cracks
    wx = s.add(x, s.mul(s.sub(s.noise(1.1, 6, .6), .5), 1.5))
    wy = s.add(y, s.mul(s.sub(s.noise(1.1, 6, .6, vec=s.shifted(None, (7, 3, 0))), .5), 1.5))
    slab = s.mul(s.step(s.math('ABSOLUTE', wx), 3.95, 3.80), s.step(s.math('ABSOLUTE', s.add(wy, .2)), 5.15, 5.0))
    conc = s.ramp(s.step(s.add(s.mul(mid, .55), s.mul(fine, .45)), .28, .72), (0, 0x7d7264), (.5, 0xa29683), (1, 0xc2b59c))
    conc = s.mix(s.mul(s.step(big, .4, .7), .6), conc, 0x9c8468, 'MULTIPLY')
    tile = s.min(s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(s.add(x, 2.05), 1 / 2.05)), .5)), s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(s.add(y, .7), 1 / 2.6)), .5)))
    joint = s.step(s.mul(s.sub(.5, s.max(s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(s.add(x, 2.05), 1 / 2.05)), .5)),
                                             s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(s.add(y, .7), 1 / 2.6)), .5)))), 2.3), .022, .010)
    v = s.shifted(s.pos, s.scaled(s.noise(1.6, 5, .6, colour=True), .55))
    crack = s.mul(s.step(s.voronoi(.62, 'DISTANCE_TO_EDGE', v), .011, .003), s.step(s.noise(.55, 2), .43, .5))
    hair = s.mul(s.step(s.voronoi(2.1, 'DISTANCE_TO_EDGE', v), .010, .002), s.step(s.noise(.8, 2, vec=s.shifted(None, (4, 9, 2))), .52, .58))
    broken = s.max(s.max(joint, crack), s.mul(hair, .7))
    conc = s.mix(broken, conc, 0x33261b)
    blown = s.mul(s.step(s.noise(.9, 7, .66, vec=s.shifted(None, (11, 2, 5))), .5, .62), .8)  # dirt carried onto it
    slab_bare = s.mul(slab, s.inv(blown))
    col = s.mix(slab_bare, dirt, conc)
    # oil, tyre tracks, rust runs
    oil = s.step(s.add(s.noise(.75, 6, .6, vec=s.shifted(None, (3, 8, 1))), s.mul(s.step(s.node('ShaderNodeVectorMath', {0: s.scaled(None, (1, .6, 1))}, operation='LENGTH').outputs['Value'], 2.4, .2), .16)), .60, .70)
    col = s.mix(s.mul(oil, .72), col, 0x2a211b, 'MULTIPLY')
    track = None
    for off, bow in ((-.78, .0), (.78, .0), (2.6, .35), (3.9, .35)):
        cx = s.add(off, s.mul(s.math('SINE', s.mul(y, .23)), bow * 2.2))
        d = s.math('ABSOLUTE', s.sub(s.add(x, s.mul(s.noise(1.2, 3), .14)), cx))
        band = s.step(d, .13, .09)
        tread = s.step(s.math('ABSOLUTE', s.sub(s.math('FRACT', s.add(s.mul(y, 9), s.mul(d, 14))), .5)), .16, .24)
        t = s.mul(band, s.add(.45, s.mul(tread, .55)))
        track = t if track is None else s.max(track, t)
    track = s.mul(track, s.step(s.noise(.6, 4), .36, .6))
    col = s.mix(s.mul(track, .5), col, 0x4a382a, 'MULTIPLY')
    rusty = s.mul(s.step(s.noise(.8, 6, .6, vec=s.shifted(None, (21, 5, 9))), .57, .68), .45)
    col = s.mix(rusty, col, 0xa35f33, 'MULTIPLY')
    grit = s.noise(52, 3, .7)
    col = s.mix(s.mul(s.step(grit, .56, .68), .5), col, 0x3f2d20, 'MULTIPLY')
    col = s.mix(s.mul(s.step(grit, .44, .34), .32), col, 0xe6cfa8)
    col = s.mix(s.mul(s.inv(s.ao(.5)), .5), col, 0x2a1b10)
    # puddles: a dark wet rim round a piece of the evening sky
    wet = None
    for px, py, rx, ry, rot in PUDDLES:
        c, n = math.cos(rot), math.sin(rot)
        dx, dy = s.sub(x, px), s.sub(y, py)
        a = s.mul(s.add(s.mul(dx, c), s.mul(dy, n)), 1 / rx)
        b = s.mul(s.sub(s.mul(dy, c), s.mul(dx, n)), 1 / ry)
        r = s.math('SQRT', s.add(s.mul(a, a), s.mul(b, b)))
        wet = r if wet is None else s.min(wet, r)
    edge = s.add(wet, s.mul(s.sub(s.noise(1.9, 5, .55), .5), 1.1))
    water, damp = s.step(edge, .86, .80), s.step(edge, 1.5, .84)
    col = s.mix(s.mul(damp, .62), col, 0x3b2c20, 'MULTIPLY')
    ripple = s.noise(1.1, 3, .5, stretch=(1, .35, 1))
    mirror = s.ramp(s.step(s.add(s.mul(s.sub(y, -7), 1 / 16), s.mul(s.sub(ripple, .5), .55)), .0, 1.0),
                    (0, 0x8496bd), (.35, 0xa09bb4), (.65, 0xb899a0), (1, 0xc79a86))
    h = s.add(s.add(s.mul(fine, .5), s.mul(pebble, .7)), s.add(s.mul(broken, -1.2), s.mul(track, -.5)))
    h = s.mul(h, s.inv(water))
    nor = s.bump(h, .014, .9)
    b = s.node('ShaderNodeBsdfPrincipled', {'Base Color': s.mix(water, col, 0x1b1611), 'Roughness': .9, 'Normal': nor, 'Specular IOR Level': .15,
                                            'Emission Color': mirror, 'Emission Strength': s.mul(water, .5)})
    s.end(b.outputs[0])
    return s.m


def flat_zone(x, y):
    """0 where the ground must be level (the car, the cameras), 1 where it may roll."""
    d = max(abs(x) - 5.2, abs(y + 1.5) - 7.2, 0)
    return min(1, d / 2.5)


def ground():
    m = ground_material()

    def h(x, y):
        k = flat_zone(x, y)
        return k * (.10 * mnoise.noise(Vector((x * .35, y * .35, 3))) + .05 * mnoise.noise(Vector((x * 1.1, y * 1.1, 8))) - .01)
    near = K.grid(12, 14, 12, 14, m, lambda x, y: h(x, y - 1.5), loc=(0, -1.5, 0), name='ground_near')
    near['uv'], near['density'] = 'top', 2.9
    # a ring round it, sharing its border
    bm = bmesh.new()
    xs = [-14, -12, -10, -8, -6 - 0, *range(-5, 6), 6, 8, 10, 12, 14]
    ys = [-15, -13, -11, -8.5, *[-8.5 + i for i in range(1, 14)], 5.5, 7.5, 9.5, 11.5, 13.5]
    vs = {(i, j): bm.verts.new((x, y, h(x, y) if not (-6 <= x <= 6 and -8.5 <= y <= 5.5) else h(x, y))) for i, x in enumerate(xs) for j, y in enumerate(ys)}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if -6 <= (xs[i] + xs[i + 1]) / 2 <= 6 and -8.5 <= (ys[j] + ys[j + 1]) / 2 <= 5.5:
                continue
            bm.faces.new((vs[i, j], vs[i + 1, j], vs[i + 1, j + 1], vs[i, j + 1]))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    far = K.obj('ground_far', bm, m)
    far['uv'], far['density'] = 'top', .8
    # outside the fence, to the houses
    bm = bmesh.new()
    n = 24
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z)) for i in range(n)] for r, z in ((12, -.35), (FLOOR_R, -.6), (90, -2.5))]
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    out = K.obj('ground_out', bm, K.plain('outside', 0x7f6a55, var=.4, scale=.3, edge=0))
    out['density'] = .025
    return [near, far, out]


# ---------------------------------------------------------------- the city behind the fence
FACADES = (0xe8c48c, 0xd98f62, 0xe3a9a0, 0xb9b98a, 0xecd9ae, 0xc9744f, 0xcfa7b0, 0xdfb06a, 0xb7c0b4, 0xe6b79a)


def house_materials():
    s = K.Mat('facade')
    c, _ = s.attr()
    s.far = c
    col = s.mix(s.mul(s.step(s.noise(.25, 5), .4, .7), .45), c, 0xa98d76, 'MULTIPLY')
    wall = s.out(s.mix(s.mul(s.step(s.noise(1.0, 4, stretch=(2, 2, .15)), .55, .75), .25), col, 0x7a5f4c, 'MULTIPLY'), .9, spec=.1)
    s = K.Mat('pane')  # one tone per window: the pane's place decides
    r = s.xyz(s.attr()[0])[0]
    s.far = 0x5a5560
    col = s.ramp(r, (0, 0x2e3850), (.3, 0x4a4a5c), (.5, 0x8a7468), (.7, 0x55607a), (.86, 0x9a8470))
    pane = s.out(col, .4, emit=K.rgba(0xffa94a), power=s.mul(s.step(r, .86, .87), .8), spec=.3)
    return [wall, K.plain('tiles', 0xb5573a, var=.45, scale=1.2, edge=0, dirt=0), K.plain('rail', 0xcdb295, var=.4, scale=.6, edge=0), pane,
            K.plain('frame', 0xe9dcc6, var=.2, scale=1, edge=0, dirt=0)]


def house(cx, cy, w, d, h, turn, colour, mats, roof='flat', z0=0, balconies=0):
    bm = bmesh.new()
    c = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    lo, hi = [bm.verts.new((x, y, z0)) for x, y in c], [bm.verts.new((x, y, h)) for x, y in c]
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
        if i == 2:
            continue
        # windows stand off the wall as quads of their own: sharp at any distance
        a, b = Vector((*c[i], 0)), Vector((*c[j], 0))
        n = max(1, round((b - a).length / 2.9))
        out = (b - a).normalized().cross(Vector((0, 0, 1)))
        for col in range(n):
            if i != 0 and (col + i) % 2:
                continue
            for row in range(1, 7):
                z = h - .75 - 3.0 * (row - 1) - 1.55
                if z < 2.6:
                    break
                m = a.lerp(b, (col + .5) / n)
                e = (b - a).normalized()
                for off, ww, wh, dz, mi in ((.05, .74, .86, 0, 4), (.10, .62, .74, 0, 3)):
                    halves = ((-ww, ww),) if mi == 4 else ((-ww, -.035), (.035, ww))
                    for p, q in halves:
                        vs = [bm.verts.new(m + out * off + e * x + Vector((0, 0, z + .78 + y * wh))) for x, y in ((p, -1), (q, -1), (q, 1), (p, 1))]
                        bm.faces.new(vs).material_index = mi
    if roof == 'flat':
        bm.faces.new(hi)
        f = [bm.verts.new((x * .92, y * .92, h + .8)) for x, y in ((-w / 5, -d / 4), (w / 5, -d / 4), (w / 5, d / 4), (-w / 5, d / 4))]
        g = [bm.verts.new((v.co.x, v.co.y, h)) for v in f]
        for i in range(4):
            bm.faces.new((g[i], g[(i + 1) % 4], f[(i + 1) % 4], f[i]))
        bm.faces.new(f)
    else:
        over = [bm.verts.new((x * 1.06, y * 1.06, h)) for x, y in c]
        top = [bm.verts.new((-w * .28, 0, h + d * .24)), bm.verts.new((w * .28, 0, h + d * .24))]
        for vs in ((over[0], over[1], top[1], top[0]), (over[2], over[3], top[0], top[1]), (over[1], over[2], top[1]), (over[3], over[0], top[0])):
            bm.faces.new(vs).material_index = 1
    if balconies:
        n = max(1, round(w / 2.9))
        for i in range(n):
            if (i + balconies) % 3 == 0:
                continue
            for z in range(1, 6):
                top = h - .55 - 3.0 * z + 1.05
                if top < 2.2:
                    break
                x = -w / 2 + (i + .5) * w / n
                q = [bm.verts.new((x + sx * w / n * .46, -d / 2 - sy, top - sz)) for sz in (0, 1.05) for sx, sy in ((-1, 0), (-1, 1.0), (1, 1.0), (1, 0))]
                for vs in ((0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (4, 7, 6, 5)):
                    bm.faces.new([q[k] for k in vs]).material_index = 2
    o = K.obj('city', bm, mats, None, colour)
    at, k = o.data.color_attributes['tint'].data, 0
    for f in o.data.polygons:
        if f.material_index == 3:
            r = (math.sin((k // 2) * 12.9898 + cx * 7.1 + cy) * 43758.5453) % 1  # both panes of a window the same
            k += 1
            for l in f.loop_indices:
                at[l].color = (r, r, r, 1)
    return K.at(o, (cx, cy, 0), (0, 0, turn))


def mosque(cx, cy, k, mats):
    stone, lead = mats
    out = []

    def dome(x, y, z, r, seg=20):
        out.append(K.lathe([(r * math.cos(a), r * math.sin(a) * .92) for a in np.linspace(0, math.pi / 2 - .02, 7)] + [(0, r * .925)], seg, lead, (x, y, z), name='city'))
    out.append(K.box((20, 20, 9), stone, (0, 0, 4.5), name='city'))
    for sx, sy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        dome(sx * 6.6, sy * 6.6, 9, 5.2, 14)
    for sx in (-1, 1):
        for sy in (-1, 1):
            dome(sx * 7.6, sy * 7.6, 9, 2.4, 10)
    out.append(K.cyl(7.6, 3.6, 20, stone, (0, 0, 10.8), name='city'))
    dome(0, 0, 14.4, 7.4, 24)
    out.append(K.cyl(.13, 2.2, 5, lead, (0, 0, 21), r2=.03, name='city'))
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        p = [(1.25, 0), (1.25, 10), (.95, 11), (.95, 19), (1.55, 20), (1.55, 20.9), (.85, 21), (.85, 26.5), (1.35, 27.4), (1.35, 28.2), (.75, 28.3), (.75, 32), (.95, 32.2), (0, 39)]
        out.append(K.lathe(p, 10, stone, (sx * 11.5, sy * 11.5, 0), name='city'))
    return [K.at(o, (cx, cy, -2), (0, 0, 24), k) for o in out]


def city():
    r = K.rng(5)
    mats = house_materials()
    out = []
    for ring, (rad, lo, hi, step) in enumerate(((36, 5.0, 8.5, 9.5), (50, 9, 14, 11), (68, 13, 20, 14))):
        a = r.random()
        while a < 2 * math.pi + .2:
            w = r.uniform(8, 13)
            x, y = rad * math.cos(a) + r.uniform(-2, 2), rad * math.sin(a) + r.uniform(-2, 2)
            gap = abs(math.atan2(y, x) - math.radians(66)) < math.radians(17 - ring * 2)  # the mosque's window in the row
            if not (gap and ring < 3):
                out.append(house(x, y, w, r.uniform(8, 11), r.uniform(lo, hi), math.degrees(a) - 90 + r.uniform(-9, 9), r.choice(FACADES), mats,
                                 'hip' if r.random() < .42 else 'flat', balconies=(1 + r.randrange(3)) * (ring < 2 and r.random() < .7)))
            a += (w + r.uniform(.2, 2.2)) / rad * (step / 11)
    lead = K.plain('lead', 0x8f98a6, var=.2, scale=.6, edge=0, dirt=.2)
    stone = K.plain('stone', 0xdcc6a4, var=.25, scale=.5, edge=0, dirt=.3)
    out += mosque(24, 53, .78, (stone, lead))
    for o in out:
        o['density'], o['angle'] = .13, 75
    return out


# ---------------------------------------------------------------- props
def weed(r, mat, x, y, n=11, h=.3):
    bm = bmesh.new()
    lay, blades = bm.loops.layers.uv.new('strip'), 0
    for _ in range(n):
        a, ln, lean = r.uniform(0, 6.28), h * r.uniform(.5, 1.15), r.uniform(.1, .55)
        w = .0065 * r.uniform(.8, 1.6)
        dx, dy = math.cos(a), math.sin(a)
        bx, by = r.uniform(-.09, .09), r.uniform(-.09, .09)
        side = Vector((-dy, dx, 0)) * w
        base, mid, tip = Vector((bx, by, -.01)), Vector((bx + dx * lean * ln * .35, by + dy * lean * ln * .35, ln * .6)), Vector((bx + dx * lean * ln, by + dy * lean * ln, ln))
        v = [bm.verts.new(p) for p in (base - side, base + side, mid + side * .8, mid - side * .8, tip)]
        for f, uvs in ((bm.faces.new(v[:4]), ((0, 0), (1, 0), (1, .6), (0, .6))), (bm.faces.new((v[3], v[2], v[4])), ((0, .6), (1, .6), (.5, 1)))):
            for l, (a, b) in zip(f.loops, uvs):  # wider than it is: a blade is thinner than a texel
                l[lay].uv = (blades * .2 + a * .05, b * ln * .5)
        blades += 1
    o = K.obj('weed', bm, mat, None)
    o['uv'], o['density'] = 'strip', 1.0
    return K.at(o, (x, y, 0))


def chain(pts, radii, step=.45):
    """Balls along a line, for blob()."""
    out = []
    for (p, q), (r0, r1) in zip(zip(pts, pts[1:]), zip(radii, radii[1:])):
        p, q = Vector(p), Vector(q)
        n = max(1, math.ceil((q - p).length / (step * min(r0, r1))))
        out += [(*p.lerp(q, i / n), 1.42 * (r0 + (r1 - r0) * i / n)) for i in range(n)]
    return out + [(*pts[-1], 1.42 * radii[-1])]


def dog(mat_fur, mat_ear, mat_dark, mat_tag, loc, rot, scale=1.0):
    """A street dog asleep, its chin on its paws and its nose to the camera."""
    b = chain([(-.28, .05, .15), (-.10, .11, .16), (.10, .11, .155), (.27, .03, .15), (.35, -.08, .135), (.35, -.18, .11)], [.125, .13, .13, .125, .085, .075])
    b += chain([(.35, -.18, .11), (.29, -.28, .085), (.245, -.345, .072)], [.072, .05, .036])
    b += chain([(.22, -.06, .07), (.13, -.24, .045), (.06, -.33, .034)], [.055, .034, .036]) + chain([(.32, -.05, .06), (.40, -.24, .034), (.36, -.36, .032)], [.05, .032, .034])
    b += chain([(-.25, -.05, .12), (-.17, -.17, .05), (-.03, -.24, .034)], [.10, .042, .036]) + chain([(-.38, .02, .10), (-.44, -.10, .045), (-.37, -.22, .032), (-.25, -.29, .028)], [.05, .035, .03, .02])
    body = K.blob(b, .02, 1100, mat_fur, 'dog')
    lat = Vector((.80, -.60, 0))
    head = Vector((.355, -.185, 0))
    ears = [K.blob(chain([head + lat * k * .052 + Vector((0, 0, .168)), head + lat * k * .088 + Vector((0, 0, .135)), head + lat * k * .098 + Vector((-.012, -.016, .078))], [.022, .026, .017]), .013, 110, mat_ear, 'ear') for k in (-1, 1)]
    front = Vector((-.60, -.80, 0))
    eyes = []
    for k in (-1, 1):
        c = head + front * .072 + lat * k * .038
        eyes.append(K.tube([c + front * -.018 + lat * k * .010 + Vector((0, 0, .135)), c + Vector((0, 0, .128)), c + front * .016 + Vector((0, 0, .130))], .005, 4, mat_dark))
    nose = K.blob([(.226, -.374, .083, .030)], .012, 40, mat_dark, 'nose')
    tag = K.box((.020, .006, .026), mat_tag, head + lat * .117 + Vector((0, 0, .112)), (0, 0, 53))
    o = K.join([body, *ears, *eyes, nose, tag], 'dog')
    o['density'], o['angle'] = 5, 80
    return K.at(o, loc, rot, scale)


def cat(mat, mat_dark, loc, rot):
    """A loaf on warm sheet metal."""
    b = [(0, .02, .10, .13, .20, .115, 0), (0, .12, .11, .125, .13, .115, 0), (0, -.13, .15, .085, .09, .10, 0), (0, -.20, .225, .078, .075, .068, 0), (0, -.265, .207, .036, .032, .028, 0),
         (.05, -.17, .03, .035, .07, .03, 0), (-.05, -.17, .03, .035, .07, .03, 0), (.12, .20, .035, .05, .09, .03, 40), (.155, .06, .03, .03, .11, .027, 5), (.13, -.08, .03, .03, .08, .025, -20)]
    body = K.blob(b, .014, 700, mat, 'cat')
    ears = [K.lathe([(.034, -.012), (.024, .018), (.010, .042), (0, .050)], 7, mat, (sx * .041, -.195, .258), (6, sx * 20, 0), smooth=70) for sx in (-1, 1)]
    eyes = [K.tube([(sx * .046, -.262, .236), (sx * .032, -.272, .232), (sx * .02, -.272, .235)], .004, 4, mat_dark) for sx in (-1, 1)]
    o = K.join([body, *ears, *eyes], 'cat')
    o['density'], o['angle'] = 6, 80
    return K.at(o, loc, rot)


def gull(mat, dark, loc, rot):
    b = [(0, 0, .10, .06, .15, .065, 0), (0, -.13, .17, .045, .05, .06, 0), (0, -.155, .235, .042, .05, .04, 0), (0, .17, .10, .035, .11, .025, 0)]
    q = [K.blob(b, .014, 260, mat, 'gull'), K.lathe([(.013, 0), (.009, .04), (0, .055)], 5, dark, (0, -.195, .23), (98, 0, 0))]
    q += [K.box((.02, .24, .05), dark, (sx * .055, .07, .125), (6, 0, sx * -6), bevel=.008) for sx in (-1, 1)]
    q += [K.cyl(.006, .06, 4, dark, (sx * .02, 0, 0)) for sx in (-1, 1)]
    o = K.join(q, 'gull')
    o['density'] = 1.2
    return K.at(o, loc, rot)


def fur(name, base, patch, belly):
    s = K.Mat(name)
    s.far = base
    n = s.noise(5.5, 3, .5)
    hair = s.noise(60, 3, .6, stretch=(1, 1, .3))
    col = s.mix(s.step(n, .5, .56), base, patch)
    col = s.mix(s.step(s.xyz(s.nor)[2], -.1, -.6), col, belly)
    col = s.mix(s.mul(s.step(hair, .3, .7), .35), col, 0x6b4c33, 'MULTIPLY')
    col = s.mix(s.mul(s.inv(s.ao(.08)), .6), col, 0x1d120b)
    return s.out(col, .95, normal=s.bump(hair, .004, .5), spec=.1)


def lattice(a, b, wide, tall, bays, mat, tint):
    """A crane boom from a to b, narrowing at the ends."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    side = d.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(d).normalized()
    out, ln = [], (b - a).length

    def corner(t, sx, sz):
        k = min(1, .35 + 3.4 * t, .30 + 2.4 * (1 - t))
        return a + d * ln * t + side * sx * wide * .5 * k + up * sz * tall * .5 * k
    ts = [i / bays for i in range(bays + 1)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            out.append(K.tube([corner(t, sx, sz) for t in (0, .19, .29, .7, .75, 1)], .045, 5, mat, tint, caps=False))
    for i in range(bays):
        t, u = ts[i], ts[i + 1]
        f = i % 2
        for s1, s2 in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            p, q = (s1, s2) if f else (s2, s1)
            out.append(K.tube([corner(t, *p), corner(u, *q)], .022, 3, mat, tint, caps=False))
    return out


def crane(paint, dark, glass, steel):
    """An old lattice crane in the back corner; its boom ends over the car's place."""
    Y = 0xd0901a
    out = []
    base, yaw = Vector((7.3, 8.0, 0)), 42.4
    q = [K.box((.62, 4.2, .72), dark, (sx * 1.15, 0, .42), bevel=.16, seg=2) for sx in (-1, 1)]  # tracks
    for sx in (-1, 1):
        for i in range(5):
            q.append(K.cyl(.25, .06, 12, dark, (sx * 1.47 if sx > 0 else sx * 1.41, -1.5 + i * .75, .42), (0, 90, 0), open_ends='b' if sx > 0 else 't'))
    q.append(K.box((1.9, 2.4, .4), dark, (0, 0, .72), bevel=.04))
    q.append(K.cyl(.75, .25, 18, dark, (0, 0, .9)))
    q.append(K.box((2.3, 3.5, .22), paint, (0, .35, 1.22), bevel=.03, tint=Y))
    q.append(K.box((2.2, 1.9, 1.35), paint, (0, 1.1, 2.0), bevel=.07, tint=Y))
    q.append(K.box((2.25, .5, 1.15), paint, (0, 2.2, 1.9), bevel=.1, tint=0x3a3a3c))
    q.append(K.box((1.0, 1.35, 1.65), paint, (-.68, -.62, 2.15), bevel=.06, tint=Y))
    q.append(K.box((.78, .05, .95), glass, (-.68, -1.30, 2.35)))
    q.append(K.box((.05, .95, .85), glass, (-1.185, -.62, 2.4)))
    q.append(K.box((1.12, 1.5, .06), paint, (-.68, -.66, 3.0), bevel=.02, tint=Y))
    for i in range(6):
        q.append(K.box((.03, 1.2, .05), dark, (1.11, 1.1, 1.62 + i * .13)))
    q.append(K.cyl(.05, .7, 8, dark, (.7, 1.5, 2.68)))
    q += [K.tube([(sx * .55, .5, 2.6), (sx * .28, 1.5, 4.3)], .06, 5, paint, Y) for sx in (-1, 1)]
    q += [K.tube([(sx * .75, 1.9, 2.6), (sx * .28, 1.5, 4.3)], .045, 5, paint, Y) for sx in (-1, 1)]
    q.append(K.box((.7, .16, .2), paint, (0, 1.5, 4.3), bevel=.03, tint=Y))
    body = K.join(q, 'crane')
    K.at(body, base, (0, 0, -yaw))
    out.append(body)
    c, s = math.cos(math.radians(-yaw)), math.sin(math.radians(-yaw))

    def world(x, y, z):
        return Vector((base.x + c * x - s * y, base.y + s * x + c * y, z))
    foot, tip = world(.42, -1.25, 1.4), Vector(BOOM_TIP)
    boom = K.join(lattice(foot, tip + Vector((0, 0, .22)), .85, .85, 13, paint, Y), 'boom')
    out.append(boom)
    head = [K.cyl(.26, .1, 14, dark, tip + Vector((0, .05, .1)), (90, 0, 0)), K.box((.5, .24, .3), paint, tip + Vector((.1, .06, .28)), (0, 25, 42), bevel=.03, tint=Y)]
    top = world(0, 1.5, 4.36)
    d = (tip - top)
    side = d.cross(Vector((0, 0, 1))).normalized() * .2
    head += [K.tube([top + side * k, tip + side * k * .6 + Vector((0, 0, .5))], .018, 3, steel, caps=False) for k in (-1, 1)]
    out.append(K.join(head, 'boom_head'))
    out[1]['density'] = .55
    out[2]['density'] = .6
    return out


def magnet(paint, steel):
    """Contact face at z = 0 here; placed at its rest height by the caller."""
    p = [(0, 0), (.30, 0), (.31, .012), (.36, .012), (.37, 0), (.60, 0), (.66, .03), (.68, .10), (.68, .22), (.63, .27), (.40, .30), (.36, .37), (.16, .38), (.15, .46), (0, .46)]
    q = [K.lathe(p, 28, paint, tint=0xc7431f, smooth=40, name='magnet')]
    q[0].data.color_attributes['tint']
    for i in range(3):
        a = math.radians(90 + i * 120)
        x, y = math.cos(a), math.sin(a)
        q.append(K.box((.05, .16, .14), paint, (x * .5, y * .5, .33), (0, 0, 90 + math.degrees(a) + 90), bevel=.01, tint=0xe2a11e))
        q.append(K.tube([(x * .5, y * .5, .37), (x * .04, y * .04, .86)], .021, 5, steel))
    q.append(K.lathe([(.0, 0), (.07, 0), (.08, .03), (.05, .08), (.03, .12), (0, .12)], 10, steel, (0, 0, .84)))
    q.append(K.tube([(.1, 0, .44), (.17, .05, .6), (.12, .06, .75), (.03, .02, .9)], .014, 5, steel))
    return K.join(q, 'magnet')


def shack(m, r):
    out = []
    x0, x1, y0, y1, h = -2.5, 1.9, 8.15, 10.2, 2.45
    boards = K.box((x1 - x0, y1 - y0, h), m['boards'], ((x0 + x1) / 2, (y0 + y1) / 2, h / 2), skip='-z')
    out.append(boards)
    # door ajar, lit window
    out.append(K.box((.95, .06, 2.0), m['paint'], (-1.75, y0 - .03, 1.0), bevel=.01, tint=0x3f7d86))
    out.append(K.box((.05, .05, .12), m['steel'], (-1.4, y0 - .08, 1.0), bevel=.01))
    out.append(K.box((1.15, .05, .85), m['window'], (.55, y0 - .012, 1.45)))
    for a in ((1.27, .09, .08, .55, 1.0), (1.27, .09, .08, .55, 1.9), (.08, .09, .9, -.03, 1.45), (.08, .09, .9, 1.13, 1.45), (.05, .08, .85, .55, 1.45)):
        out.append(K.box((a[0], a[1], a[2]), m['wood'], (a[3], y0 - .05, a[4]), bevel=.008))
    # roof of loose sheets, held down by tyres
    for i in range(5):
        out.append(K.corrugated(1.02, 2.75, .13, .035, m['sheet'], (x0 + .42 + i * .9, y0 - .5, h + .10 + .02 * (i % 2)), (-81.5 + r.uniform(-1, 1), 0, r.uniform(-2, 2)), r.choice((0x8b9296, 0x6d8a8c, 0xa05a38, 0x9aa0a0)), name='roof'))
        out[-1].name = 'roof'
        K.paint(out[-1], r.choice((0x8b9296, 0x6d8a8c, 0xa07a58, 0x9aa0a0)), r.uniform(.35, .7))
    out += [K.at(tyre(r, m['rubber']), (px, 9.1, h + .36), (9, 0, 0)) for px in (-1.7, 1.2)]
    # the sign on its posts
    for px in (-1.95, 1.35):
        out.append(K.tube([(px, y0 - .12, h - .3), (px, y0 - .12, 3.55)], .035, 5, m['steel']))
    s = K.panel(3.75, 1.03, m['sign'], (-.3, y0 - .19, 3.12), (-5, 0, 0))
    out.append(s)
    s['density'] = 3.0
    out.append(K.box((3.8, .05, 1.08), m['wood'], (-.3, y0 - .155, 3.12), (-5, 0, 0), skip='-y'))
    # bulbs on a wire along it
    pts = K.catenary((-2.3, y0 - .32, 3.72), (1.75, y0 - .32, 3.72), .16, 12)
    out.append(K.strip(K.tube(pts, .008, 3, m['cable'], caps=False, name='line'), 3, .3, .07))
    for p in pts[1:-1:2]:
        out.append(K.lathe([(0, -.05), (.028, -.035), (.036, -.01), (.022, .02), (.012, .035)], 7, m['bulb'], p - Vector((0, 0, .03)), smooth=70))
        out[-1]['density'] = .6
    # dish
    out.append(K.lathe([(0, 0), (.16, .015), (.28, .05), (.36, .1)], 14, m['paint'], (1.75, y0 - .1, 2.95), (58, 0, 35), tint=0xd8d4c8, smooth=80))
    out.append(K.tube([(1.7, y0 + .1, 2.5), (1.75, y0 - .06, 2.92)], .02, 4, m['steel']))
    d = K.panel(.62, .44, m['dog_sign'], (-1.75, y0 - .075, 1.45), (0, 3, 0))
    d['density'] = 3.4
    out.append(d)
    return out


def tea_corner(m, loc):
    x, y = loc
    out = [K.cyl(.30, .03, 14, m['paint'], (x, y, .46), tint=0xc23b2a, bevel=.008), K.cyl(.03, .46, 6, m['steel'], (x, y, 0)), K.cyl(.17, .02, 10, m['steel'], (x, y, 0))]
    for sx, c in ((-.62, 0x2f7d6a), (.60, 0x2f6a9a)):
        out.append(K.box((.30, .30, .035), m['paint'], (x + sx, y + .1, .40), (0, 0, sx * 20), bevel=.01, tint=c))
        for i in range(4):
            a = (i + .5) * math.pi / 2
            out.append(K.tube([(x + sx + .10 * math.cos(a), y + .1 + .10 * math.sin(a), .39), (x + sx + .15 * math.cos(a), y + .1 + .15 * math.sin(a), 0)], .014, 4, m['steel']))
    for dx, dy in ((-.1, -.05), (.11, .03)):
        out += tea_glass(m, (x + dx, y + dy, .49))
    return out


def build():
    r = K.rng(42)
    air = sky()
    env = sky_image(air)
    light(env)
    m = {
        'paint': K.worn_paint('paint', scale=2.4), 'sheet': K.worn_paint('sheet', gloss=.55, scale=.9, streaks=1.3, dust=.15, edge=0, fade=.3),
        'steel': K.plain('steel', 0x4b4744, .6, var=.5, scale=9), 'rubber': K.rubber(), 'cable': K.plain('cable', 0x171514, var=0, edge=0),
        'boards': K.wood('boards', 0x9c7650, 0x5b3d26, along=2, plank=.17), 'wood': K.wood('wood', 0x8e6a45, 0x4e3420, along=0),
        'alu': K.plain('alu', 0xa19c92, .45, var=.55, scale=11, metal=.2), 'dark': K.plain('dark', 0x2f2b28, .75, var=.4, scale=5),
        'concrete': K.plain('concrete', 0xa3988a, .9, var=.45, scale=3), 'white': K.worn_paint('white', 0xd9d6cc, .28, scale=2.2, dust=.3),
        'china': K.plain('china', 0xe8e4da, .3, var=0, edge=0), 'bulb': K.Mat('bulb').glow(0xffd08a, 1.9),
        'sign': K.picture('sign', bpy.data.images.load(TEX + 'hurdaci.png'), wear=.35),
        'dog_sign': K.picture('dog_sign', bpy.data.images.load(TEX + 'dog.png'), wear=.35),
    }
    s = K.Mat('window')  # lamp light behind a curtain
    n = s.noise(2.5, 3, .5, stretch=(9, 1, .5))
    m['window'] = s.out(0x5a3b20, .3, emit=s.ramp(s.step(n, .3, .7), (0, 0xb8601e), (1, 0xf2ae58)), power=.8)
    s = K.Mat('tea')
    m['tea'] = s.out(0x8a2a0c, .15, emit=0xb03c10, power=.25, spec=.8)
    s = K.Mat('dark_glass')
    m['glass'] = s.out(s.mix(s.step(s.noise(2.5, 6), .35, .75), 0x2b383d, 0x8c8068), .2, spec=.8)

    # ---- the floor and what surrounds the yard
    G = ground()
    C = city()
    fence, tints = [], (0x6f8f98, 0x8b9296, 0x9aa0a0, 0x5f8a78, 0xa98b62, 0x7d8f9e, 0xb5a888, 0x9c5a3c, 0x7a9a9e)

    def run(a, b, seed):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        n = round((b - a).length / 1.0)
        turn = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
        for i in range(n):
            p = a.lerp(b, (i + .5) / n)
            h = r.uniform(2.0, 2.35)
            o = K.corrugated(1.07, h, .15, .045, m['sheet'], (p.x, p.y, -.08), (r.uniform(-2.5, 1.5), r.uniform(-1.6, 1.6), turn + r.uniform(-1.5, 1.5)), bend=.05, seed=i + seed, name='fence')
            K.paint(o, r.choice(tints), min(.8, max(.12, r.gauss(.38, .17))))
            K.at(o, (-math.sin(math.radians(turn)) * .02 * (i % 2), math.cos(math.radians(turn)) * .02 * (i % 2), 0))
            o['uv'], o['turn'] = 'front', turn
            fence.append(o)
        for i in range(0, n + 1, 3):
            p = a.lerp(b, i / n) + (b - a).normalized().cross(Vector((0, 0, -1))) * .10
            fence.append(K.tube([(p.x, p.y, 0), (p.x + r.uniform(-.05, .05), p.y, 2.5)], .04, 5, m['steel']))
            fence[-1].name = 'post'
    run((-10, 10.4), (10.4, 10.4), 0)
    run((-10.2, -12.4), (-10.2, 10.4), 40)
    run((10.4, 10.4), (10.4, -12.4), 80)
    run((10.4, -12.4), (-10.2, -12.4), 120)
    for o in fence:
        o['density'] = .62 if o.name.startswith('fence') else .4

    # ---- wrecks
    red, blue, cream, taxi, green, plum = 0xb23327, 0x2f6c92, 0xd9cfb6, 0xe6a417, 0x4f7f55, 0x74365c
    white, teal, orange, navy = 0xd8d6cf, 0x2f8a86, 0xd06a24, 0x2c4270
    stacks = []

    def stack(x, y, turn, density, target, *cars):
        """cars: (kind, colour, rust, press, dents, wheels), bottom first; each settles into the one below."""
        below = []
        for i, (kind, col, rust, press, dents, wheels) in enumerate(cars):
            seed = len(stacks) + 1
            lo = W.wreck(kind, seed, col, rust, press, dents, wheels, target, name=f'wreck{seed}')
            turned = (r.uniform(-1.5, 1.5) * (i > 0), r.uniform(-2, 2) * (i > 0), turn + r.uniform(-7, 7) + 180 * (i % 2))
            W.place(lo, (x + r.uniform(-.12, .12), y + r.uniform(-.12, .12), 0), turned)
            if below:
                W.drop(lo, below, .10)
            below.append(bpy.data.objects[lo['hi']])
            lo['density'] = density
            stacks.append(lo)
        return stacks[-1]
    stack(-7.6, -5.5, 98, 1.6, 1500, ('sedan', red, .5, .55, .06, ''), ('hatch', cream, .6, .4, .08, ''), ('minivan', green, .5, .34, .09, ''))
    stack(.05, -7.55, 72, 2.9, 2400, ('minivan', blue, .62, .5, .07, ''), ('sedan', teal, .5, .42, .08, ''))
    stack(7.9, -5.6, 84, 1.6, 1500, ('van', orange, .5, .62, .06, 'FL FR RL RR'), ('hatch', cream, .6, .35, .09, ''))
    stack(8.4, .9, 4, 1.35, 1550, ('sedan', navy, .5, .5, .07, ''), ('minivan', red, .5, .33, .09, ''), ('hatch', taxi, .5, .4, .08, ''))
    stack(-7.7, 6.3, 12, 1.1, 1200, ('minivan', green, .55, .45, .08, ''), ('sedan', cream, .55, .4, .09, ''), ('muscle', orange, .5, .35, .08, ''), ('hatch', plum, .5, .4, .08, ''))
    whole = W.wreck('taxi', 20, taxi, .42, 1.0, .02, 'FR RL', target=2800, name='wreck_taxi')
    W.place(whole, (4.75, 5.35, -.03), (0, 2.5, -27))
    old = W.wreck('sedan', 21, 0x9db5b8, .62, 1.0, .025, 'FL FR', target=2400, name='wreck_old')
    W.place(old, (-5.0, 8.2, -.02), (0, 0, 62))
    for o in (whole, old):
        o['density'] = 1.4
        stacks.append(o)
    for o in stacks:
        o['angle'] = 80
    tag = K.join([K.box((.62, .20, .17), m['paint'], (0, 0, .09), bevel=.03, tint=0xf2b51d)], 'taxi_lamp')
    K.at(tag, (4.62, 5.1, 1.42), (0, 2, -27))

    c, n = math.cos(math.radians(-27)), math.sin(math.radians(-27))
    lettering = K.picture('taksi', bpy.data.images.load(TEX + 'taksi.png'), wear=.3)
    plates = [K.panel(.56, .135, lettering, (4.62 + k * n * .103, 5.1 - k * c * .103, 1.51), (0, 2, -27 + (k < 0) * 180), 'taksi') for k in (1, -1)]
    for o in plates:
        o['density'] = 3.0

    # ---- small stuff
    P = [tag, *plates]
    P += tyre_pile(r, m['rubber'], -6.7, -1.6, 5) + tyre_pile(r, m['rubber'], -7.5, -1.2, 6) + tyre_pile(r, m['rubber'], -7.0, -.7, 3)
    P += tyre_pile(r, m['rubber'], 3.0, 7.7, 6) + tyre_pile(r, m['rubber'], 2.75, 7.0, 4) + tyre_pile(r, m['rubber'], 5.9, 1.9, 3)
    P += [K.at(tyre(r, m['rubber']), (-6.05, -1.35, .30), (74, 0, 70)), K.at(tyre(r, m['rubber']), (3.55, 7.0, .29), (72, 0, 25)), K.at(tyre(r, m['rubber']), (5.6, 2.55, .10), (0, 0, 0)),
          K.at(tyre(r, m['rubber']), (-3.3, -9.6, .10), (0, 0, 0)), K.at(tyre(r, m['rubber'], .42, .26), (6.0, -2.3, .13), (0, 0, 0)), K.at(tyre(r, m['rubber'], .42, .26), (6.05, -2.25, .38), (3, 2, 0))]
    P += [drum(m['paint'], (-5.0, 5.0, 0), 0x2f6a9a, .45), drum(m['paint'], (-5.7, 4.7, 0), 0xb23327, .5, dent=.1), drum(m['paint'], (-5.35, 4.25, 0), 0xe2a11e, .4),
          drum(m['paint'], (-6.3, 1.3, .28), 0x3d7a58, .55, (90, 0, 65), dent=.12), drum(m['paint'], (6.6, -1.4, 0), 0x2f6a9a, .55, dent=.08), drum(m['paint'], (7.0, -2.4, 0), 0x8b9296, .6),
          drum(m['paint'], (2.6, 9.3, 0), 0xb23327, .5)]
    # engines on a pallet
    P += [pallet(m, -6.6, 2.7, 12), engine(m['paint'], m['alu'], (-6.85, 2.65, .13), (0, 0, 35)), engine(m['paint'], m['alu'], (-6.2, 2.85, .13), (0, 0, -40), .85),
          engine(m['paint'], m['alu'], (5.1, -3.2, .16), (0, 78, 25))]
    # white goods, radiators, gas bottles, scrap
    P += [K.box((.60, .58, .85), m['white'], (6.3, 3.2, .42), (0, 0, -20), bevel=.025, name='washer')]
    w = K.at(K.join([K.lathe([(.0, .02), (.15, .02), (.17, .035), (.21, .02), (.21, 0)], 18, m['dark'], (0, 0, 0), (90, 0, 0)), K.box((.5, .015, .1), m['steel'], (0, 0, .33))], 'washer_face'),
             (6.3 - .30 * math.sin(math.radians(20)), 3.2 - .30 * math.cos(math.radians(20)), .45), (0, 0, -20))
    f = K.join([K.box((.62, .60, 1.55), m['white'], (0, .02, 0), bevel=.03), K.box((.60, .02, .015), m['dark'], (0, -.285, .32)), K.box((.03, .04, .30), m['steel'], (-.24, -.31, .08), bevel=.008),
                K.box((.03, .04, .18), m['steel'], (-.24, -.31, .48), bevel=.008), K.box((.14, .008, .035), m['steel'], (.18, -.283, .66))], 'fridge')
    f['density'] = 1.6
    P += [w, K.at(f, (-9.1, 2.2, .77), (4, 0, 80))]
    for i, (x, y, c) in enumerate(((2.45, 8.55, 0x4b87b4), (-8.6, .9, 0xb9b4a8))):
        P.append(K.lathe([(0, 0), (.13, 0), (.15, .03), (.15, .95), (.11, 1.08), (.04, 1.13), (.04, 1.2), (0, 1.2)], 14, m['paint'], (x, y, 0), tint=c))
    for i in range(3):
        P.append(K.box((.62, .05, .42), m['dark'], (5.75 + i * .09, -.35 + i * .02, .22 + .01 * i), (-16, 0, -80 + i * 4), bevel=.01, name='radiator'))
    heap = []
    for i in range(26):
        x, y = -8.6 + r.gauss(0, .55), 3.9 + r.gauss(0, .5)
        z = max(.03, .62 - .55 * math.hypot(x + 8.6, y - 3.9)) * r.uniform(.4, 1)
        c = r.choice((0x8b9296, 0xa05a38, 0x6b5a4c, 0xb23327, 0x2f6a9a, 0x5d5a55))
        rot = (r.uniform(-50, 50), r.uniform(-50, 50), r.uniform(0, 360))
        k = r.random()
        if k < .45:
            a = K.box((r.uniform(.3, .9), r.uniform(.2, .5), .015), m['paint'], tint=c)
        elif k < .8:
            a = K.tube([(-.5, 0, 0), (0, r.uniform(-.1, .1), r.uniform(0, .1)), (.55, 0, 0)], r.uniform(.015, .04), 5, m['paint'], c)
        else:
            a = K.cyl(r.uniform(.08, .16), r.uniform(.05, .25), 10, m['paint'], tint=c)
        heap.append(K.at(a, (x, y, z), rot))
    P.append(K.join(heap, 'heap'))
    # doors and a bonnet leaning on things
    P += [K.prism([(-.55, 0), (.55, 0), (.6, .55), (.42, .62), (.2, 1.05), (-.5, 1.05), (-.6, .6)], .05, m['paint'], (-3.6, 9.95, .02), (78, 0, 8), 0xc84a2a, .015, 'door')]
    P += [K.prism([(-.55, 0), (.55, 0), (.6, .55), (.42, .62), (.2, 1.05), (-.5, 1.05), (-.6, .6)], .05, m['paint'], (6.9, 3.55, .02), (74, 0, -70), 0x3f7d86, .015, 'door')]
    # concrete ring and blocks at the slab's edge
    P += [K.box((.9, .42, .42), m['concrete'], (4.9, .55, .2), (0, 0, 74), bevel=.03, name='block'), K.box((.9, .42, .42), m['concrete'], (-4.95, -2.3, .2), (0, 0, 96), bevel=.03, name='block')]
    S = shack(m, r)
    T = tea_corner(m, (1.0, 7.0))
    X = crane(m['paint'], m['dark'], m['glass'], m['steel'])
    # lamp post that has seen a lorry
    post = [K.tube([(3.35, 9.75, 0), (3.3, 9.7, 2.6), (3.05, 9.62, 5.2), (2.88, 9.55, 6.3)], [.10, .09, .075, .065], 9, m['paint'], 0x6f7f78),
            K.tube([(2.88, 9.55, 6.28), (2.75, 9.3, 6.55), (2.6, 8.85, 6.62)], .035, 6, m['paint'], 0x6f7f78),
            K.lathe([(.0, .10), (.06, .09), (.10, .03), (.23, -.03), (.23, -.05), (0, -.03)], 14, m['paint'], (2.58, 8.72, 6.58), (12, 0, 0), 0x4d6a5e),
            K.lathe([(0, -.10), (.06, -.075), (.08, -.03)], 10, m['bulb'], (2.58, 8.72, 6.57), (12, 0, 0), smooth=70)]
    lines = [((2.88, 9.55, 6.2), (-2.3, 9.4, 2.9), .7), ((2.88, 9.55, 6.2), (-16, 15, 7.2), 1.3), ((2.88, 9.55, 6.1), (17, 14, 7.4), 1.1), ((2.88, 9.55, 6.25), (17, 14, 7.8), 1.0)]
    L = [K.join(post, 'lamp'), *[K.tube([(x, y, 0), (x, y, 8.2)], [.12, .08], 6, m['wood'], name='pole') for x, y in ((-16, 15), (17, 14))]]
    L[0]['density'] = .6
    L[1]['density'] = L[2]['density'] = .3
    L += [K.strip(K.tube(K.catenary(a, b, g, 10), .014, 3, m['cable'], caps=False, name='line'), 3, .15, .07) for a, b, g in lines]
    # who lives here
    dogs = fur('dog_fur', 0xc99257, 0xa96a34, 0xe9d5b4)
    cats = fur('cat_fur', 0xd98236, 0xf0c48e, 0xf2e2c8)
    dark = K.plain('nose', 0x17110f, .5, var=0, edge=0)
    A = [dog(dogs, K.plain('dog_ear', 0x7d4a25, .95, var=.3, scale=30, edge=0), dark, K.plain('ear_tag', 0xf0b41c, var=0, edge=0), (.0, 6.25, 0), (0, 0, 14), 1.15)]
    A += [gull(K.plain('gull', 0xe9e4d8, var=.1, edge=0), K.plain('gull_wing', 0x8b8f98, var=.1, edge=0), (2.72, 9.22, 6.6), (0, 0, 30))]
    hood = whole
    A.append(cat(cats, dark, (3.95, 3.95, 0), (0, 0, -40)))
    settle(A[-1], [bpy.data.objects[whole['hi']]])
    # weeds along the slab, the fence and the wrecks
    green1 = K.Mat('weed')
    v = green1.step(green1.xyz()[2], 0, .35)
    green1 = green1.out(green1.mix(v, 0x4d5a24, 0xa7a045), .9, spec=.1)
    spots = [(-4.2, -5.3), (-4.3, .3), (4.35, 3.3), (4.2, -4.3), (-3.6, 5.2), (2.4, 5.0), (.2, 5.15), (-9.6, -3.1), (-9.5, -.2), (9.7, 3.9), (9.6, -2.9), (-2.9, 8.0), (2.15, 8.0), (3.6, 9.5), (-6.4, -7.6),
             (-5.4, -4.1), (2.8, -6.2), (-2.6, -6.6), (5.6, -4.3), (5.9, .3), (-5.6, 3.4), (-8.7, 9.4), (.9, -5.4), (-1.2, -5.35), (3.95, 1.7), (-3.95, -1.2), (6.0, 6.7), (3.2, 4.4), (-6.3, 8.9), (8.9, 9.6)]
    V = [weed(r, green1, x + r.uniform(-.2, .2), y + r.uniform(-.2, .2), r.randint(17, 28), r.uniform(.16, .38)) for x, y in spots]

    mag = magnet(m['paint'], m['steel'])
    K.at(mag, (0, 0, MAGNET_REST))
    mag['node'] = 'magnet'
    cab = K.cyl(.028, 1, 6, m['steel'], open_ends='bt')
    cab.name = 'cable'
    K.at(cab, (0, 0, MAGNET_REST + MAGNET_TOP), scale=(1, 1, BOOM_TIP[2] - MAGNET_REST - MAGNET_TOP))
    cab['node'], cab['density'] = 'cable', .25
    static = G + C + fence + stacks + P + S + T + X + L + A + V
    out = []
    for o in static + [mag, cab]:
        o['node'] = o.get('node', 'yard')
        o['density'] = o.get('density', 1.2)
        out.append(o)
    return {'objs': out, 'sky': air, 'two_sided': ('weed', 'roof', 'fence', 'heap'),
            'origins': {'magnet': ((0, 0, MAGNET_REST),), 'cable': ((0, 0, MAGNET_REST + MAGNET_TOP), BOOM_TIP[2] - MAGNET_REST - MAGNET_TOP)}}


def settle(o, onto):
    """Lowers o until it lies on the meshes below it."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    lift = None
    trees = [BVHTree.FromPolygons([v.co for v in h.data.vertices], [p.vertices for p in h.data.polygons]) for h in onto]
    for v in o.data.vertices:
        if v.co.z > .08:
            continue
        for t in trees:
            hit = t.ray_cast(Vector((v.co.x, v.co.y, 6)), Vector((0, 0, -1)))
            if hit[0]:
                d = hit[0].z - v.co.z
                lift = d if lift is None else max(lift, d)
    o.data.transform(__import__('mathutils').Matrix.Translation((0, 0, (lift or 0) - .03)))


def stage():
    """Real-time lights for the review pictures' car: the bake's sun and sky."""
    light(sky_image(sky(512, 256)))
    bpy.data.lights['sun'].energy = 5


def pose(parts, name):
    """Moving parts for a review picture."""
    return []
