"""Things both cutscene sets have lying around, inside Blender."""
import math

from mathutils import Vector, noise as mnoise

import build_sets_kit as K


def tyre(r, mat, rad=.31, wide=.19, seg=16):
    h = wide / 2
    p = [(rad * .60, -h * .72), (rad * .78, -h), (rad * .97, -h * .74), (rad, 0), (rad * .97, h * .74), (rad * .78, h), (rad * .60, h * .72)]
    o = K.lathe(p, seg, mat, name='tyre', smooth=70)
    return K.at(o, rot=(0, 0, r.uniform(0, 360)))


def tyre_pile(r, mat, x, y, n, spread=.05, rad=.31):
    out = []
    for i in range(n):
        out.append(K.at(tyre(r, mat, rad), (x + r.uniform(-spread, spread), y + r.uniform(-spread, spread), .095 + i * .183), (r.uniform(-3, 3), r.uniform(-3, 3), 0)))
    return out


def drum(mat, loc, colour, rust, rot=(0, 0, 0), dent=0):
    p = [(0, .02), (.265, .02), (.285, 0), (.285, .05), (.278, .28), (.292, .30), (.278, .32), (.278, .57), (.292, .59), (.278, .61), (.285, .84), (.285, .88), (.265, .86), (0, .86)]
    o = K.lathe(p, 16, mat, name='drum', smooth=60, wobble=(lambda a, q, z: (q * (1 + dent * mnoise.noise(Vector((math.cos(a) * 1.4, math.sin(a) * 1.4, z * 2 + dent * 30)))), z)) if dent else None)
    K.paint(o, colour, rust)
    return K.at(o, loc, rot)


def engine(iron, alu, loc, rot, scale=1.0):
    q = [K.box((.42, .62, .34), iron, (0, 0, .34), bevel=.03, tint=0x5b5a58), K.box((.30, .56, .16), alu, (0, 0, .60), bevel=.03),
         K.box((.22, .5, .07), iron, (0, 0, .71), bevel=.02, tint=0x8e2b22), K.box((.34, .5, .17), iron, (0, .02, .09), bevel=.04, tint=0x4a4745),
         K.cyl(.11, .05, 14, alu, (-.05, -.33, .28), (90, 0, 0)), K.cyl(.07, .05, 12, alu, (.13, -.33, .5), (90, 0, 0)), K.cyl(.06, .16, 10, alu, (.24, -.12, .30), (0, 90, 0)),
         K.lathe([(.0, 0), (.17, 0), (.2, .1), (.12, .2), (.09, .42), (0, .42)], 12, alu, (0, .31, .33), (-90, 0, 0))]
    for i in range(4):
        y = -.2 + i * .135
        q.append(K.tube([(-.15, y, .6), (-.27, y, .58), (-.31, y + .02, .45), (-.31, 0, .34)], .026, 6, iron, 0x7a4a30))
        q.append(K.tube([(.14, y, .62), (.26, y, .64), (.3, y, .56)], .024, 6, alu))
    return K.at(K.join(q, 'engine'), loc, rot, scale)


def pallet(m, x, y, turn, z=0):
    q = [K.box((1.2, .11, .022), m['wood'], (0, -.45 + i * .18, .13), bevel=.004) for i in range(6)] + [K.box((.09, 1.0, .09), m['wood'], (dx, 0, .07)) for dx in (-.54, 0, .54)]
    return K.at(K.join(q, 'pallet'), (x, y, z), (0, 0, turn))


def tea_glass(m, loc):
    x, y, z = loc
    g = [K.lathe([(0, 0), (.045, 0), (.052, .008), (.0, .008)], 10, m['china'], (x, y, z), smooth=60),
         K.lathe([(0, .008), (.017, .01), (.022, .025), (.017, .05), (.021, .072), (0, .072)], 10, m['tea'], (x, y, z), smooth=70),
         K.lathe([(.021, .072), (.024, .088), (.022, .088), (.019, .072)], 10, m['glass'], (x, y, z), smooth=70)]
    o = K.join(g, 'tea')
    o['density'] = 3.0
    return [o]
