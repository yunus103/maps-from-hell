"""Scrapped cars for the yard, inside Blender: the game's own script-built shapes (assets/raw/vehicles/<id>_v2_scripted.glb,
no brand has them), rusted, dented or pressed flat."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise as mnoise

import build_sets_kit as K

RAW = 'C:/PROJECTS/maps-from-hell/assets/raw/vehicles'
cache, mats = {}, {}


def materials():
    if mats:
        return mats
    mats['paint'] = K.worn_paint('wreck_paint', gloss=.42, dust=.5, scale=1.5, streaks=.7, edge=0, fade=.35)

    s = K.Mat('wreck_parts')  # bumpers, trim, wheels: their own colours, dulled
    c, _ = s.attr('Color')
    s.far = c
    n = s.noise(5, 7, .62)
    col = s.mix(s.mul(s.step(n, .4, .7), .6), c, 0x6b4a33, 'MULTIPLY')
    col = s.mix(s.step(n, .56, .66), col, K.rust_colour(s, 6))
    col = s.mix(s.mul(s.step(s.xyz(s.nor)[2], .2, .9), .5), col, 0x9a7c56)
    mats['baked'] = s.out(col, .8, spec=.2)

    s = K.Mat('wreck_glass')  # dull with dust, a star of cracks here and there
    s.far = 0x3a3a34
    dust = s.step(s.noise(2.3, 7, .65), .3, .75)
    w = s.shifted(s.scaled(s.pos, 1.0), s.scaled(s.noise(3, 3, colour=True), .25))
    crack = s.mul(s.step(s.voronoi(3.2, 'DISTANCE_TO_EDGE', w), .02, .004), s.step(s.noise(.9, 2), .5, .56))
    col = s.mix(s.mul(dust, .55), 0x10181b, 0x8c7a5e)
    col = s.mix(crack, col, 0xc8d2cc)
    mats['glass'] = s.out(col, s.mix(dust, (.12,) * 3, (.8,) * 3), spec=.6)

    s = K.Mat('wreck_lens')
    s.far = 0x77776f
    mats['lens_front'] = s.out(s.mix(s.step(s.noise(6, 6), .35, .7), 0x9aa09a, 0x4a4238), .35, spec=.5)
    s = K.Mat('wreck_tail')
    s.far = 0x4a1712
    mats['lens_rear'] = s.out(s.mix(s.step(s.noise(6, 6), .35, .7), 0x6e1712, 0x2e1410), .4, spec=.5)
    s = K.Mat('wreck_inside')
    s.far = 0x241b16
    mats['interior'] = s.out(s.mix(s.step(s.noise(4, 5), .4, .7), 0x17120f, 0x3a2a1f), .95, spec=.1)
    return mats


def source(kind):
    """The body and one wheel of a game car, meshes at the origin, z up, nose towards -y."""
    if kind not in cache:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=f'{RAW}/{kind}_v2_scripted.glb')
        new = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        got = {}
        for o in new:
            name = o.name.split('.')[0]
            if o.type == 'MESH' and (name == 'body' or name.startswith('wheel')):
                me = o.data.copy()
                me.transform(o.matrix_world)
                bm = bmesh.new()  # the file splits vertices at every crease: one body again
                bm.from_mesh(me)
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
                bm.normal_update()
                bm.to_mesh(me)
                bm.free()
                if (n := me.attributes.get('custom_normal')) or (n := me.attributes.get('sharp_edge')):
                    me.attributes.remove(n)
                me.set_sharp_from_angle(angle=math.radians(38))
                for i, m in enumerate(me.materials):
                    me.materials[i] = materials()[m.name.split('.')[0]]
                got[name] = me
        for o in new:
            bpy.data.objects.remove(o)
        cache[kind] = got
    return cache[kind]


def drop_bits(o, least):
    """Loose parts below an area (m2): on the light copy the bake paints them onto what is behind."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    todo, gone = set(bm.faces), []
    while todo:
        stack = [todo.pop()]
        got = list(stack)
        while stack:
            for e in stack.pop().edges:
                for g in e.link_faces:
                    if g in todo:
                        todo.discard(g)
                        stack.append(g)
                        got.append(g)
        if sum(f.calc_area() for f in got) < least:
            gone += got
    bmesh.ops.delete(bm, geom=gone, context='FACES')
    bm.to_mesh(o.data)
    bm.free()


def crumple(P, seed, amount, scale):
    """Folds: ridged noise pushes the sheet in and out."""
    out = np.empty_like(P)
    d = Vector((seed * 3.7, seed * 1.9, -seed * 2.3))
    for i, p in enumerate(P):
        v = Vector(p) * scale + d
        a = mnoise.noise_vector(v)
        b = mnoise.noise_vector(v * 2.7)
        r = 1 - 2 * abs(mnoise.noise(v * 1.6))
        out[i] = (a.x + .45 * b.x + .3 * r, a.y + .45 * b.y, a.z + .45 * b.z - .35 * r)
    return P + out * amount


def wreck(kind, seed, colour, rust=.5, press=1.0, dents=.03, wheels='', target=2200, flat='', name=None):
    """press: height left of the roof part (1: whole). wheels: which it still has, e.g. 'FL RR'; flat: which sit on the rim.
    Returns the light copy the game gets, with its detailed twin in `hi`."""
    src = source(kind)
    parts = [bpy.data.objects.new('p', src['body'].copy())]
    drop = 0.0
    for w in wheels.split():
        parts.append(bpy.data.objects.new('p', src[f'wheel_{w}'].copy()))
    for o in parts:
        bpy.context.scene.collection.objects.link(o)
    hi = K.join(parts, (name or f'{kind}_{seed}') + '_hi')
    me = hi.data
    K.paint(hi, colour, rust)
    P = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', P)
    P = P.reshape(-1, 3).astype(np.float64)
    top, belt = P[:, 2].max(), P[:, 2].min() + (P[:, 2].max() - P[:, 2].min()) * .5
    if press < 1:
        z = P[:, 2]
        k = np.array([mnoise.noise(Vector((x * .8 + seed, y * .7, seed * .3))) for x, y in P[:, :2]])
        roof = belt + (z - belt) * np.clip(press + k * .35, .05, 1)
        P[:, 2] = np.where(z > belt, roof, z)
        low = min(1.0, .55 + press * .6)
        P[:, 2] = P[:, 2].min() + (P[:, 2] - P[:, 2].min()) * low
        # what the press drives down bulges out
        bulge = np.clip((P[:, 2] - .2) / .5, 0, 1) * np.clip((1.1 - P[:, 2]) / .4, 0, 1)
        P[:, 0] *= 1 + .06 * (1 - press) * bulge
    P = crumple(P, seed, dents, 1.3)
    P[:, 2] -= P[:, 2].min()
    me.vertices.foreach_set('co', P.astype(np.float32).ravel())
    me.update()
    lo = K.copy(hi, name or f'{kind}_{seed}')
    drop_bits(lo, .05)
    K.decimate(lo, target)
    drop_bits(lo, .02)
    lo['hi'], lo['uv'], lo['turn'] = hi.name, 'sides', 0.0
    return lo


def place(lo, loc, rot):
    K.at(lo, loc, rot)
    K.at(bpy.data.objects[lo['hi']], loc, rot)
    lo['turn'] = float(rot[2])
    return lo


def drop(lo, below, sink):
    """Lowers a car (twin included) from above onto the ones below it, a little into them: they were pressed together."""
    from mathutils import Matrix
    from mathutils.bvhtree import BVHTree
    hi = bpy.data.objects[lo['hi']]
    trees = [BVHTree.FromPolygons([v.co for v in b.data.vertices], [p.vertices for p in b.data.polygons]) for b in below]
    need = []
    for v in list(hi.data.vertices)[::3]:
        for t in trees:
            hit = t.ray_cast(Vector((v.co.x, v.co.y, 20)), Vector((0, 0, -1)))[0]
            if hit:
                need.append(hit.z - v.co.z)
    lift = float(np.quantile(need, .998)) - sink
    for o in (lo, hi):
        o.data.transform(Matrix.Translation((0, 0, lift)))
