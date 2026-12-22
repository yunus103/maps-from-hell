# Drops the faces of the near model that no camera can ever see (backs of trims, tops inside cornices, shop floors behind
# walls): every face is probed from a dense set of viewpoints on the street, the square, the quay, the water and the air.
import random

import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from gp_lib import P


def viewpoints():
    v = []
    for i, u in enumerate(range(-30, 340, 8)):
        for o in (-5.0, 1.0, 5.0, 8.0, 10.2):                       # carriageway, pavement, close to the street fronts
            v.append(P(u, o, 1.3 + 0.9 * ((i + int(o)) % 4)))
        for o in (25.8, 27.6, 31.0, 35.0, 38.8):                    # the promenade
            v.append(P(u, o, 1.3 + 0.9 * ((i * 3 + int(o)) % 4)))
        for o, z in ((41.5, 0.3), (68.0, 0.5), (68.0, 9.0), (95.0, 3.0), (150.0, 12.0)):       # boats
            v.append(P(u, o, z))
    for u in (26, 34, 42, 82, 87, 92, 97, 101, 105, 150, 158, 160, 162, 164, 166, 233, 236, 239, 268, 274):
        for o in (6, 9, 12, 15, 18, 21, 24, 27):                    # the square, the gate, the two passages
            v += [P(u, o, 1.5), P(u, o, 3.4)]
    for u in range(-120, 440, 28):
        for o, z in ((-90, 26), (-40, 17), (-30, 40), (8, 34), (18, 24), (18, 60), (34, 30), (54, 48), (90, 24), (90, 60), (200, 40)):
            v.append(P(u, o, z))
    random.Random(1).shuffle(v)
    return [Vector(q) for q in v]


W = ((1 / 3, 1 / 3, 1 / 3), (0.9, 0.05, 0.05), (0.05, 0.9, 0.05), (0.05, 0.05, 0.9), (0.48, 0.48, 0.04), (0.04, 0.48, 0.48), (0.48, 0.04, 0.48))


def cull(objects):
    views, vs, tris, solid = viewpoints(), [], [], []
    for k, ob in enumerate(objects):
        me, b = ob.data, len(vs)
        me.calc_loop_triangles()
        vs += [v.co.copy() for v in me.vertices]
        shadow = {i for i, m in enumerate(me.materials) if m.name.startswith("M_shadow")}
        for t in me.loop_triangles:
            if t.material_index not in shadow:
                tris.append((k, t.polygon_index, tuple(b + i for i in t.vertices), t.normal.copy()))
    tree = BVHTree.FromPolygons(vs, [t[2] for t in tris])
    seen, every, last = set(), set(), 0
    for k, poly, t, n in tris:
        every.add((k, poly))
        if (k, poly) in seen:
            continue
        a, b, c = (vs[i] for i in t)
        for w in W:
            p = a * w[0] + b * w[1] + c * w[2] + n * 0.006
            hit = False
            for j in range(len(views)):                # start with the view that saw the previous face
                q = views[(last + j) % len(views)]
                d = q - p
                L = d.length
                if d.dot(n) > 0.02 * L and tree.ray_cast(p, d / L, L)[0] is None:
                    last, hit = (last + j) % len(views), True
                    break
            if hit:
                seen.add((k, poly))
                break
    hidden = every - seen
    for k, ob in enumerate(objects):
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for j, i in hidden if j == k], context="FACES")
        bm.to_mesh(ob.data)
        bm.free()
    return len(hidden)
