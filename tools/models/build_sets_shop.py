"""Rıza Usta's workshop from the inside (cutscenes). Runs inside Blender, see build_sets.py."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import build_sets_kit as K
import build_sets_wreck as W
from build_sets_props import drum, engine, pallet, tea_glass, tyre
from build_sets_tone import grade_shop as grade  # noqa: F401

NAME = 'shop'
STORE = 'C:/PROJECTS/maps-from-hell/assets/raw/build_sets'
TEX = STORE + '/tex/'
X, Y, H = 4.5, 6.0, 4.3  # half width, half length, height
DOOR_W, DOOR_H = 4.4, 3.3
WIN = (1.55, 2.05, 1.7, 1.15)  # window in the left wall: middle y, sill z, width, height
SUN_FROM = Vector((-.74, -.67, math.tan(math.radians(18)))).normalized()
L, P = (1920, 1080), (1080, 1920)
CAMS = {
    'front': ((3.0, -4.1, 1.25), (0, 0, .75), 45, L), 'front_r': ((-3.0, -4.1, 1.25), (0, 0, .75), 45, L), 'low': ((3.15, -1.6, .42), (0, .6, .7), 48, L),
    'low_r': ((-3.15, -1.6, .42), (0, .6, .7), 48, L), 'rear': ((-3.0, 4.0, 1.4), (0, 0, .75), 45, L), 'rear_r': ((3.0, 4.0, 1.4), (0, 0, .75), 45, L),
    'nose': ((.9, -4.0, .8), (-.1, -1.6, .55), 38, L), 'door': ((.0, 4.6, 1.7), (0, -6, 1.5), 50, L), 'front_p': ((3.0, -4.1, 1.25), (0, 0, .9), 66, P),
    'front_day': ((3.0, -4.1, 1.25), (0, 0, .75), 45, L), 'rear_day': ((-3.0, 4.0, 1.4), (0, 0, .75), 45, L), 'rear_p': ((-3.0, 4.0, 1.4), (0, 0, .9), 66, P), 'door_p': ((0, 4.6, 1.7), (0, -6, 1.6), 66, P), 'top': ((0, 0, 30), (0, 0.01, 0), 26, L),
}
EYES = [(x, y, z) for x in (-3.1, -1.5, 0, 1.5, 3.1) for y in (-5.0, -3.6, -2.0, 0, 2.0, 3.6, 4.7) for z in (.3, 1.2, 2.5)]
EYES += [(x, y, z) for x, y in ((3.95, 2.4), (3.95, .4), (3.95, -.4), (3.7, -2.8), (3.6, -3.8), (-2.2, 5.0), (-1.2, 5.25), (0, -5.5), (2.9, -5.3), (-2.9, -5.0)) for z in (.45, 1.2)]


# ---------------------------------------------------------------- surfaces
def floor_material():
    s = K.Mat('floor')
    s.far = 0x857c70
    x, y, _ = s.xyz()
    fine, mid, big = s.noise(16, 8, .66), s.noise(2.3, 7, .6), s.noise(.5, 5, .55)
    col = s.ramp(s.step(s.add(s.mul(mid, .55), s.mul(fine, .45)), .3, .7), (0, 0x77716a), (.5, 0x969087), (1, 0xb4ada1))
    col = s.mix(s.mul(s.step(big, .42, .66), .55), col, 0x8d7d6b, 'MULTIPLY')
    # saw cuts and hair cracks
    cut = s.max(s.step(s.math('ABSOLUTE', s.sub(s.math('ABSOLUTE', x), 2.25)), .010, .005), s.step(s.math('ABSOLUTE', s.sub(s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(s.add(y, 6), .25)), .5)), .5)), .0024, .0012))
    v = s.shifted(s.pos, s.scaled(s.noise(1.6, 5, .6, colour=True), .5))
    crack = s.mul(s.step(s.voronoi(.5, 'DISTANCE_TO_EDGE', v), .007, .002), s.step(s.noise(.5, 2), .5, .56))
    dark = s.max(cut, s.mul(crack, .8))
    col = s.mix(dark, col, 0x241d17)

    # yellow lines of the bay, a hatched strip before the door, both worn through
    ax = s.math('ABSOLUTE', x)
    side = s.mul(s.step(s.math('ABSOLUTE', s.sub(ax, 1.62)), .052, .046), s.mul(s.step(y, -3.12, -3.10), s.step(y, 3.02, 3.00)))
    end = s.mul(s.step(s.math('ABSOLUTE', s.sub(y, 2.96)), .052, .046), s.step(ax, 1.67, 1.66))
    strip = s.mul(s.mul(s.step(y, -5.86, -5.85), s.step(y, -5.44, -5.45)), s.step(ax, 2.16, 2.15))
    hatch = s.step(s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(s.add(x, y), 2.2)), .5)), .255, .235)
    wear = s.step(s.add(s.mul(s.noise(3.6, 8, .68), .8), s.mul(fine, .25)), .62, .50)
    col = s.mix(s.mul(s.max(side, end), s.mul(wear, .92)), col, 0xd9a21f)
    col = s.mix(s.mul(strip, s.mul(wear, .92)), col, s.mix(hatch, 0x262422, 0xd9a21f))
    # oil: old stains, a fresh puddle, drips; tyres in and out of the door
    oil = s.step(s.add(s.noise(.95, 7, .6, vec=s.shifted(None, (5, 2, 1))), s.mul(s.step(s.node('ShaderNodeVectorMath', {0: s.scaled(None, (1, .55, 1))}, operation='LENGTH').outputs['Value'], 2.2, .2), .13)), .585, .68)
    col = s.mix(s.mul(oil, .72), col, 0x2b2420, 'MULTIPLY')
    drip = s.mul(s.step(s.voronoi(3.1), .10, .06), s.step(s.noise(.7, 2, vec=s.shifted(None, (1, 9, 4))), .52, .56))
    col = s.mix(s.mul(drip, .7), col, 0x29221d, 'MULTIPLY')
    tr = None
    for off, bow in ((-.80, .0), (.80, .0), (-.55, .5), (1.05, .5)):
        cx = s.add(off, s.mul(s.math('MULTIPLY', s.add(y, 1.5), s.add(y, 1.5)), bow * .035))
        d = s.math('ABSOLUTE', s.sub(s.add(x, s.mul(s.noise(.9, 3), .10)), cx))
        t = s.mul(s.step(d, .125, .10), s.add(.6, s.mul(s.step(s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(d, 24)), .5)), .1, .2), .4)))
        tr = t if tr is None else s.max(tr, t)
    tr = s.mul(tr, s.mul(s.step(y, 1.8, -2.5), s.step(s.noise(.8, 5), .32, .62)))
    col = s.mix(s.mul(tr, .62), col, 0x2c2826, 'MULTIPLY')
    dust = s.mul(s.step(s.noise(1.3, 6, .6, vec=s.shifted(None, (8, 8, 2))), .5, .72), .35)
    col = s.mix(dust, col, 0xb39c7c)
    col = s.mix(s.mul(s.inv(s.ao(.45)), .75), col, 0x1a1411)
    n = s.bump(s.add(s.mul(fine, .35), s.mul(dark, -1)), .004, .6)
    return s.out(col, .6, normal=n, spec=.12)  # dull, oil too: the bake looks straight down and would freeze the lamps' reflections


def wall_material(name, top, low, line, split=1.45):
    """Oil paint up to the shoulder, limewash above, both past their best."""
    s = K.Mat(name)
    x, y, z = s.xyz()
    s.far = s.mix(s.math('GREATER_THAN', z, split), low, top)
    n, fine, big = s.noise(1.5, 8, .62), s.noise(14, 6, .6), s.noise(.45, 5)
    run = s.noise(1.0, 5, .6, stretch=(5, 5, .35))
    up = s.mix(s.mul(s.step(big, .42, .66), .5), top, 0xcbb48f, 'MULTIPLY')
    up = s.mix(s.mul(s.step(run, .52, .74), .55), up, 0x9a8264, 'MULTIPLY')
    dn = s.mix(s.mul(s.step(n, .45, .7), .45), low, 0x9fb3ad, 'MULTIPLY')
    dn = s.mix(s.mul(s.step(run, .5, .75), .5), dn, 0x4a4038, 'MULTIPLY')
    edge = s.add(z, s.mul(s.sub(fine, .5), .012))
    col = s.mix(s.step(edge, split - .004, split + .004), dn, up)
    col = s.mix(s.mul(s.step(s.math('ABSOLUTE', s.sub(edge, split + .02)), .028, .022), .9), col, line)
    peel = s.step(s.add(s.mul(n, .75), s.mul(fine, .25)), .625, .645)
    peel = s.mul(peel, s.step(s.noise(.6, 3, vec=s.shifted(None, (3, 5, 7))), .46, .56))
    col = s.mix(peel, col, s.mix(s.step(fine, .4, .6), 0xa99a86, 0x8d7d69))
    grime = s.mul(s.step(z, .5, .0), s.step(n, .25, .6))
    col = s.mix(s.mul(grime, .7), col, 0x3b3029, 'MULTIPLY')
    col = s.mix(s.mul(s.inv(s.ao(.4)), .6), col, 0x1f1713)
    return s.out(col, s.mix(s.step(z, split - .01, split + .01), (.42,) * 3, (.95,) * 3), normal=s.bump(s.add(s.mul(fine, .3), s.mul(peel, -1)), .005, .7), spec=.3)


def ceiling_material():
    s = K.Mat('ceiling')
    s.far = 0x7a7268
    x, y, z = s.xyz()
    f = s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(x, 4.0)), .5))
    rib = s.step(f, .30, .22)
    col = s.mix(s.step(s.noise(1.1, 7, .6), .35, .7), 0x9a968c, 0x6f6a62)
    col = s.mix(s.mul(s.step(s.noise(1.7, 7, .62, vec=s.shifted(None, (4, 1, 0))), .56, .66), .8), col, 0x7a4a2c)
    col = s.mix(s.mul(rib, .35), col, 0x2a2420)
    return s.out(col, .8, normal=s.bump(rib, .03, .9), spec=.2)


# ---------------------------------------------------------------- pieces
def pic(name):
    return bpy.data.images.load(TEX + name + '.png')


def wall(points, mat, name='wall', inside=(0, 0, 2)):
    """Flat polygons in world space that face the point `inside`."""
    bm = bmesh.new()
    for quad in points:
        f = bm.faces.new([bm.verts.new(p) for p in quad])
        f.normal_update()
        if f.normal.dot(Vector(inside) - f.verts[0].co) < 0:
            f.normal_flip()
    return K.obj(name, bm, mat, None)


def spanner(r, m, ln, ring=False):
    w = ln * .045
    head = ln * .085
    pts = [(-w, ln * .1), (-w, ln * .9), (-head, ln * .93), (-head * .95, ln * 1.02), (-head * .35, ln * 1.05), (-head * .3, ln * .97), (head * .3, ln * .97), (head * .35, ln * 1.05), (head * .95, ln * 1.02),
           (head, ln * .93), (w, ln * .9), (w, ln * .1), (head, ln * .07), (head * .7, -.02 * ln), (-head * .7, -.02 * ln), (-head, ln * .07)]
    return K.prism(pts, .010, m['chrome'], name='tool')


def tools(m, r, x0, x1, z0, z1, y):
    """The board over the bench: spanners by size, hammers, drivers, pliers, saws."""
    out = [K.box((x1 - x0, .03, z1 - z0), m['peg'], ((x0 + x1) / 2, y - .015, (z0 + z1) / 2), bevel=.004, name='pegboard')]
    f = y - .035

    def hang(o, x, z, tilt=0):
        out.append(K.at(o, (x, f, z), (90, 0, 0)) if not tilt else K.at(K.at(o, rot=(0, 0, tilt)), (x, f, z), (90, 0, 0)))
    for i in range(11):
        hang(spanner(r, m, .40 - i * .022), x0 + .13 + i * .085, z1 - .52 + i * .018, r.uniform(-1.5, 1.5))
    for i in range(5):  # screwdrivers
        x, c = x0 + 1.18 + i * .075, (0xd5402a, 0xe2a11e, 0x2f6a9a, 0xd5402a, 0x3d7a58)[i]
        out.append(K.lathe([(0, 0), (.015, .004), (.019, .05), (.014, .11), (0, .115)], 8, m['paint'], (x, f - .02, z1 - .22), tint=c, smooth=70, name='tool'))
        out.append(K.cyl(.0045, .17, 5, m['chrome'], (x, f - .02, z1 - .39), name='tool', open_ends='t'))
    for i, ln in enumerate((.36, .30, .26)):  # hammers
        x = x0 + 1.72 + i * .19
        out.append(K.cyl(.014, ln, 7, m['handle'], (x, f - .03, z1 - .16 - ln), r2=.011, name='tool'))
        out.append(K.box((.12 - i * .012, .036, .036), m['dark'], (x, f - .03, z1 - .145), bevel=.006, name='tool'))
    for i in range(4):  # pliers
        x, c = x0 + 1.25 + i * .15, (0xd5402a, 0x2f6a9a, 0xe2a11e, 0xd5402a)[i]
        for sx in (-1, 1):
            out.append(K.tube([(x + sx * .008, f - .012, z0 + .42), (x + sx * .030, f - .012, z0 + .34), (x + sx * .022, f - .012, z0 + .22)], .009, 5, m['paint'], c, name='tool'))
        out.append(K.prism([(-.018, 0), (.018, 0), (.011, .075), (0, .085), (-.011, .075)], .014, m['dark'], (x, f, z0 + .41), (90, 0, 0), name='tool'))
    saw = K.join([K.tube([(-.2, 0, 0), (-.2, 0, .11), (.17, 0, .11), (.19, 0, .0)], .008, 5, m['paint'], 0xd5402a), K.box((.39, .004, .018), m['chrome'], (0, 0, 0)), K.box((.03, .03, .12), m['handle'], (.22, 0, .04), (0, -14, 0), bevel=.008)], 'tool')
    out.append(K.at(saw, (x0 + 2.05, f - .015, z0 + .28), (0, -4, 0)))
    pipe = K.join([K.box((.034, .022, .34), m['paint'], (0, 0, .17), bevel=.006, tint=0xc23b2a), K.box((.085, .03, .05), m['chrome'], (.02, 0, .36), bevel=.006), K.box((.07, .03, .035), m['chrome'], (.025, 0, .42), bevel=.006),
                   K.box((.018, .02, .12), m['chrome'], (-.012, 0, .38))], 'tool')
    out.append(K.at(pipe, (x1 - .50, f - .018, z0 + .10), (0, 6, 0)))
    for i in range(7):  # sockets on a rail
        out.append(K.cyl(.013 + i * .0022, .045, 8, m['chrome'], (x0 + .13 + i * .062, f - .025, z0 + .10), name='tool', open_ends='b'))
    out.append(K.box((.50, .02, .012), m['dark'], (x0 + .32, f - .02, z0 + .095), name='tool'))
    for i in range(4):  # rolls of tape and a hose clamp ring
        o = K.lathe([(.032, 0), (.055 - i * .004, 0), (.055 - i * .004, .03), (.032, .03), (.032, 0)], 14, m['paint'], (x0 + .75 + i * .12, f, z0 + .16), (90, 0, 0), tint=(0x2a2a2c, 0x2f6a9a, 0xd9d2c0, 0xe2a11e)[i], name='tool')
        out.append(o)
    for o in out:
        o['density'] = 1.9
    out[0]['density'] = 1.6
    return out


def bench(m, r, x0, x1, y):
    w = x1 - x0
    cx = (x0 + x1) / 2
    out = [K.box((w, .74, .075), m['benchtop'], (cx, y - .37, .885), bevel=.008, name='benchtop'), K.box((w - .1, .60, .03), m['wood'], (cx, y - .36, .25), name='shelf')]
    out[0]['density'] = 2.0
    for x in (x0 + .06, cx - .1, x1 - .06):
        for dy in (.07, .67):
            out.append(K.box((.06, .06, .85), m['paint'], (x, y - dy, .425), bevel=.006, tint=0x39626b, name='leg'))
    out.append(K.box((w - .08, .03, .09), m['paint'], (cx, y - .70, .80), bevel=.004, tint=0x39626b, name='leg'))
    d = K.join([K.box((.62, .52, .30), m['paint'], (0, 0, 0), bevel=.01, tint=0x39626b), K.box((.56, .02, .115), m['paint'], (0, -.268, .065), bevel=.006, tint=0x4d7f88), K.box((.56, .02, .115), m['paint'], (0, -.268, -.065), bevel=.006, tint=0x4d7f88),
                K.tube([(-.07, -.28, .065), (-.06, -.305, .065), (.06, -.305, .065), (.07, -.28, .065)], .006, 4, m['chrome']), K.tube([(-.07, -.28, -.065), (-.06, -.305, -.065), (.06, -.305, -.065), (.07, -.28, -.065)], .006, 4, m['chrome'])], 'drawers')
    out.append(K.at(d, (x1 - .48, y - .42, .68)))
    # vice
    v = K.join([K.cyl(.085, .035, 12, m['paint'], tint=0x2f6a9a, bevel=.006), K.box((.12, .16, .09), m['paint'], (0, 0, .08), bevel=.015, tint=0x2f6a9a), K.box((.15, .055, .07), m['paint'], (0, -.045, .15), bevel=.008, tint=0x2f6a9a),
                K.box((.15, .05, .11), m['paint'], (0, -.16, .13), bevel=.01, tint=0x2f6a9a), K.box((.05, .28, .045), m['chrome'], (0, -.08, .09)), K.cyl(.012, .12, 6, m['chrome'], (0, -.18, .10), (90, 0, 0)),
                K.tube([(-.09, -.295, .10), (.09, -.295, .10)], .007, 5, m['chrome']), K.box((.14, .012, .03), m['chrome'], (0, -.075, .165)), K.box((.14, .012, .03), m['chrome'], (0, -.133, .165))], 'vice')
    v['density'] = 2.2
    out.append(K.at(v, (x0 + .28, y - .52, .922), (0, 0, 0)))
    # what lies about on it
    top = .9225
    box = K.join([K.box((.44, .20, .13), m['paint'], (0, 0, .065), bevel=.008, tint=0xc22f22), K.prism([(-.10, 0), (.10, 0), (.10, .02), (.05, .07), (-.05, .07), (-.10, .02)], .44, m['paint'], (-.22, 0, .13), (90, 0, 90), 0xc22f22),
                  K.tube([(-.10, 0, .2), (-.09, 0, .24), (.09, 0, .24), (.10, 0, .2)], .008, 5, m['chrome']), K.box((.03, .012, .04), m['chrome'], (-.12, -.105, .12)), K.box((.03, .012, .04), m['chrome'], (.12, -.105, .12))], 'toolbox')
    box['density'] = 2.0
    out.append(K.at(box, (x0 + 1.02, y - .30, top), (0, 0, 8)))
    for i, (x, dy, c, h) in enumerate(((1.42, .16, 0xd63c22, .24), (1.56, .20, 0x2f6a9a, .24), (1.72, .15, 0xe2b11e, .19), (2.72, .18, 0x3d7a58, .22))):
        o = K.join([K.box((.105, .065, h), m['paint'], (0, 0, h / 2), bevel=.014, tint=c), K.cyl(.017, .03, 8, m['paint'], (.02, 0, h), tint=0x24242a)], 'bottle')
        o['density'] = 2.0
        out.append(K.at(o, (x0 + x, y - dy, top), (0, 0, r.uniform(-14, 14))))
    out.append(K.join([K.cyl(.045, .10, 12, m['paint'], (x0 + 1.95, y - .22, top), tint=0xc9c2b4), *[K.tube([(x0 + 1.95 + dx, y - .22, top + .05), (x0 + 1.95 + dx * 3, y - .22 + dx, top + .19 + dx)], .006, 4, m['handle']) for dx in (-.015, 0, .018)]], 'pot'))
    rag = K.grid(.26, .22, 7, 6, m['rag'], lambda x, y: .012 + .02 * math.sin(x * 31 + 1) * math.cos(y * 27) + .012 * math.sin(y * 50), loc=(x0 + 2.25, y - .45, top), rot=(0, 0, 24), name='rag')
    out.append(rag)
    gear = K.join([K.cyl(.075, .03, 16, m['chrome'], (0, 0, 0)), K.cyl(.03, .11, 10, m['chrome'], (0, 0, .03)), K.cyl(.05, .02, 14, m['dark'], (.18, .06, 0)), K.cyl(.02, .20, 8, m['chrome'], (.05, -.12, .02), (90, 0, 60))], 'gears')
    out.append(K.at(gear, (x0 + .68, y - .50, top)))
    # radio
    q = [K.box((.34, .11, .20), m['radio'], (0, 0, .10), bevel=.012), K.box((.16, .01, .13), m['dark'], (-.075, -.055, .10)), K.box((.12, .01, .05), m['dial'], (.09, -.056, .14)), K.cyl(.016, .015, 10, m['chrome'], (.06, -.05, .055), (90, 0, 0)),
         K.cyl(.016, .015, 10, m['chrome'], (.12, -.05, .055), (90, 0, 0)), K.tube([(-.13, .02, .2), (.18, .03, .52)], .003, 3, m['chrome']), K.tube([(-.14, 0, .2), (-.13, 0, .245), (.13, 0, .245), (.14, 0, .2)], .007, 4, m['dark'])]
    o = K.join(q, 'radio')
    o['density'] = 2.4
    out.append(K.at(o, (x0 + 2.45, y - .17, top), (0, 0, -8)))
    # below: canisters and a crate
    out += [K.box((.42, .34, .26), m['wood'], (x0 + .5, y - .36, .40), (0, 0, 5), bevel=.006, name='crate'), K.cyl(.13, .30, 14, m['paint'], (x0 + 1.05, y - .38, .265), tint=0xe2a11e, bevel=.01, name='can'),
            K.cyl(.11, .24, 14, m['paint'], (x0 + 1.38, y - .33, .265), tint=0x8b9296, bevel=.01, name='can')]
    return out


def shelves(m, r, x0, x1, y):
    out, w = [], x1 - x0
    cx = (x0 + x1) / 2
    for x in (x0 + .02, x1 - .02):
        for dy in (.03, .42):
            out.append(K.box((.04, .04, 2.25), m['paint'], (x, y - dy, 1.125), tint=0x5c6a70, name='rack'))
    levels = (.14, .68, 1.22, 1.76, 2.23)
    for z in levels:
        out.append(K.box((w, .44, .03), m['paint'], (cx, y - .225, z), bevel=.004, tint=0x6c7a80, name='rack'))
    colours = (0xc8402c, 0x2f6a9a, 0xe2a11e, 0xd9d2c0, 0x3d7a58, 0x8a4a6a, 0xd98a3c, 0x33343a)
    for i, z in enumerate(levels[:-1]):
        x = x0 + .12
        while x < x1 - .16:
            k = r.random()
            if k < .42:
                h, w2 = r.uniform(.14, .30), r.uniform(.16, .30)
                if x + w2 > x1 - .05:
                    break
                o = K.box((w2, r.uniform(.22, .34), h), m['card'] if r.random() < .55 else m['paint'], (x + w2 / 2, y - .22, z + .015 + h / 2), (0, 0, r.uniform(-5, 5)), bevel=.004, tint=r.choice(colours), name='goods')
                x += w2 + .04
            elif k < .8:
                q = r.uniform(.065, .10)
                if x + 2 * q > x1 - .05:
                    break
                h = q * r.uniform(1.8, 2.5)
                o = K.cyl(q, h, 13, m['paint'], (x + q, y - r.uniform(.17, .26), z + .015), tint=r.choice(colours), bevel=.006, name='goods')
                x += 2 * q + .035
            else:
                h = r.uniform(.2, .27)
                o = K.join([K.box((.10, .07, h), m['paint'], (0, 0, h / 2), bevel=.012, tint=r.choice(colours)), K.cyl(.016, .03, 7, m['dark'], (0, 0, h))], 'goods')
                K.at(o, (x + .06, y - .2, z + .015), (0, 0, r.uniform(-15, 15)))
                x += .15
            o['density'] = 1.5
            out.append(o)
    out += [K.at(tyre(r, m['rubber']), (x0 + .40, y - .30, 2.34)), K.at(tyre(r, m['rubber']), (x0 + .42, y - .28, 2.53)), K.box((.5, .34, .26), m['card'], (x1 - .36, y - .25, 2.375), (0, 0, 6), bevel=.004, name='goods')]
    return out


def cabinet(m, x, y):
    q = [K.box((.74, .46, .82), m['paint'], (0, 0, .52), bevel=.012, tint=0xc02a1f), K.box((.78, .50, .03), m['rubber'], (0, 0, .945), bevel=.006)]
    for i, (z, h) in enumerate(((.865, .09), (.765, .09), (.665, .09), (.53, .16), (.30, .28))):
        q += [K.box((.68, .02, h - .012), m['paint'], (0, -.235, z), bevel=.005, tint=0xd8392b), K.box((.60, .022, .014), m['chrome'], (0, -.25, z + h * .32), bevel=.003)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            q.append(K.cyl(.05, .035, 10, m['rubber'], (sx * .30 - .0175, sy * .17, .055), (0, 90, 0)))
    q.append(K.tube([(.37, -.16, .86), (.44, -.16, .86), (.44, .16, .86), (.37, .16, .86)], .013, 6, m['chrome']))
    o = K.join(q, 'cabinet')
    o['density'] = 1.7
    return K.at(o, (x, y, 0))


def compressor(m, loc, turn):
    q = [K.lathe([(0, 0), (.14, .015), (.21, .06), (.225, .12), (.225, 1.0), (.21, 1.06), (.14, 1.105), (0, 1.12)], 18, m['paint'], (0, -.56, .40), (-90, 0, 0), 0x2f63a0, smooth=60)]
    q += [K.cyl(.10, .05, 14, m['rubber'], (sx * .22 - .025, .38, .10), (0, 90, 0)) for sx in (-1, 1)] + [K.box((.05, .05, .2), m['dark'], (sx * .1, -.4, .1)) for sx in (-1, 1)] + [K.box((.06, .07, .16), m['dark'], (sx * .2, .38, .18)) for sx in (-1, 1)]
    q += [K.box((.36, .72, .03), m['dark'], (0, 0, .64)), K.cyl(.10, .27, 14, m['paint'], (-.04, .08, .76), (-90, 0, 0), tint=0x8b9296, bevel=.012), K.box((.16, .16, .16), m['dark'], (0, -.20, .73), bevel=.015),
          K.lathe([(0, 0), (.20, 0), (.21, .03), (.21, .06), (0, .06)], 20, m['paint'], (.17, -.06, .82), (0, 90, 0), 0xc8402c, smooth=50), K.cyl(.025, .06, 8, m['chrome'], (0, .45, .62), bevel=.004)]
    for i in range(6):
        q.append(K.box((.15, .15, .012), m['dark'], (0, -.20, .83 + i * .024)))
    q += [K.cyl(.035, .018, 12, m['china'], (.06, .3, .70), (90, 0, 0)), K.tube([(0, -.2, .97), (.12, -.1, 1.0), (.14, .2, .9), (.05, .33, .66)], .011, 5, m['copper'])]
    return K.at(K.join(q, 'compressor'), loc, (0, 0, turn))


def welder(m, loc, turn):
    q = []
    for sx, c, h in ((-.14, 0x2a5f9c, 1.25), (.14, 0xb03a22, 1.08)):
        q.append(K.lathe([(0, 0), (.095, 0), (.11, .02), (.11, h * .86), (.085, h * .94), (.03, h), (.03, h + .05), (0, h + .05)], 14, m['paint'], (sx, 0, .10), tint=c, smooth=50))
        q += [K.box((.05, .09, .05), m['brass'], (sx, -.02, .19 + h)), K.cyl(.032, .018, 10, m['china'], (sx - .03, -.06, .22 + h), (90, 0, 0)), K.cyl(.032, .018, 10, m['china'], (sx + .045, -.06, .19 + h), (90, 0, 0))]
    q += [K.box((.58, .30, .03), m['dark'], (0, 0, .085)), K.box((.56, .03, .05), m['dark'], (0, -.13, .75), bevel=.004)]
    q += [K.cyl(.11, .05, 14, m['rubber'], (sx * .31 - .025, .12, .11), (0, 90, 0)) for sx in (-1, 1)]
    q += [K.tube([(sx * .25, .14, .1), (sx * .25, .16, 1.1), (sx * .2, .24, 1.25)], .015, 5, m['dark']) for sx in (-1, 1)] + [K.tube([(-.2, .24, 1.25), (.2, .24, 1.25)], .015, 5, m['dark'])]
    for sx, c in ((-.14, 0x2a5f9c), (.14, 0xb03a22)):
        q.append(K.tube([(sx, -.06, 1.35 if sx < 0 else 1.18), (sx * 1.5, -.22, 1.1), (sx * 2.2, -.24, .7), (sx * .8, -.30, .42), (-sx * .6, -.27, .62), (.02, -.24, .86)], .010, 5, m['paint'], c))
    q.append(K.tube([(.02, -.24, .86), (.02, -.26, .60), (.02, -.31, .55)], .009, 5, m['brass']))
    return K.at(K.join(q, 'welder'), loc, (0, 0, turn))


def hoist(m, loc, turn):
    """A folding engine crane with a prize on the chain; the jib points to -y."""
    c = 0xd98a18
    q = [K.box((.09, 1.45, .08), m['paint'], (sx * .36, -.62, .12), (0, 0, sx * -4), bevel=.008, tint=c) for sx in (-1, 1)]
    q += [K.box((.85, .10, .10), m['paint'], (0, .08, .13), bevel=.008, tint=c), K.box((.10, .12, 1.55), m['paint'], (0, .08, .92), bevel=.008, tint=c)]
    q += [K.tube([(sx * .38, .08, .18), (0, .10, 1.1)], .022, 5, m['paint'], c) for sx in (-1, 1)]
    a, b = Vector((0, .10, 1.62)), Vector((0, -1.22, 1.98))
    mid = (a + b) / 2
    ang = math.degrees(math.atan2((b - a).z, -(b - a).y))
    q += [K.box((.075, (b - a).length, .09), m['paint'], mid, (-ang, 0, 0), bevel=.008, tint=c), K.tube([(0, -.02, .85), (0, -.36, 1.35)], .035, 9, m['paint'], 0x33343a), K.tube([(0, -.36, 1.35), (0, -.50, 1.72)], .018, 8, m['chrome'])]
    for sx in (-1, 1):
        for y in (.12, -1.33):
            q.append(K.cyl(.045, .03, 9, m['dark'], (sx * (.36 if y > 0 else .41) - .015, y, .045), (0, 90, 0)))
    q += [K.tube([(0, -1.20, 1.95), (0, -1.20, 1.32)], .012, 5, m['dark']), K.tube([(-.16, -1.2, 1.12), (0, -1.2, 1.33), (.16, -1.2, 1.12)], .010, 4, m['dark'])]
    e = engine(m['paint'], m['alu'], (0, -1.20, .42), (4, 0, 8), .95)
    o = K.join([*q, e], 'hoist')
    o['density'] = 1.4
    return K.at(o, loc, (0, 0, turn))


def tyre_rack(m, r, x, y0, y1):
    out = []
    for z in (.45, 1.22):
        for dx in (.12, .46):
            out.append(K.tube([(x + dx, y0, z), (x + dx, y1, z)], .02, 6, m['paint'], 0xc8402c, name='rack'))
    for y in (y0, y1):
        out += [K.tube([(x + .05, y, 0), (x + .05, y, 1.75)], .022, 6, m['paint'], 0xc8402c, name='rack'), K.tube([(x + .52, y, 0), (x + .52, y, 1.4)], .022, 6, m['paint'], 0xc8402c, name='rack')]
        out += [K.tube([(x + .05, y, z), (x + .52, y, z)], .018, 5, m['paint'], 0xc8402c, name='rack') for z in (.45, 1.22)]
    for z in (.45, 1.22):
        y = y0 + .16
        while y < y1 - .1:
            wide, rad = r.uniform(.18, .22), r.uniform(.29, .325)
            t = tyre(r, m['rubber'], rad, wide, 20)
            t['density'] = 1.4
            K.at(t, (x + .29, y, z + math.sqrt(max(0, (rad + .02) ** 2 - .17 ** 2))), (90 + r.uniform(-2, 2), 0, 0))
            out.append(t)
            y += wide + .018
    return out


def rim(m, loc, rot, rad=.20):
    """A bare alloy wheel, five spokes."""
    q = [K.lathe([(rad * .86, .0), (rad, .0), (rad, .02), (rad * .92, .035), (rad * .92, .15), (rad, .165), (rad, .18), (rad * .86, .18)], 22, m['alu'], smooth=50), K.cyl(rad * .22, .04, 12, m['alu'], (0, 0, .12), bevel=.008)]
    for i in range(5):
        q.append(K.box((rad * .74, rad * .16, .03), m['alu'], (math.cos(i * 1.2566) * rad * .52, math.sin(i * 1.2566) * rad * .52, .14), (0, 0, i * 72), bevel=.006))
    o = K.join(q, 'rim')
    o['density'] = 1.6
    return K.at(o, loc, rot)


def car_seat(m, loc, turn):
    q = [K.box((.50, .50, .16), m['cloth'], (0, 0, .30), (4, 0, 0), bevel=.05, seg=2), K.box((.48, .15, .62), m['cloth'], (0, .27, .64), (-14, 0, 0), bevel=.05, seg=2), K.box((.26, .10, .17), m['cloth'], (0, .40, 1.05), (-12, 0, 0), bevel=.04, seg=2)]
    q += [K.box((.09, .50, .20), m['leather'], (sx * .25, 0, .32), (4, 0, 0), bevel=.035, seg=2) for sx in (-1, 1)] + [K.box((.085, .15, .56), m['leather'], (sx * .235, .26, .62), (-14, 0, 0), bevel=.035, seg=2) for sx in (-1, 1)]
    q += [K.box((.04, .50, .20), m['wood'], (sx * .2, 0, .10)) for sx in (-1, 1)]
    o = K.join(q, 'seat')
    o['density'] = 1.6
    return K.at(o, loc, (0, 0, turn))


def tea_place(m, x, y):
    """A cable drum for a table; the tray with its ring, two glasses, the pot on top of the pot."""
    out = [K.cyl(.36, .035, 24, m['drumtop'], (x, y, .50), bevel=.005, name='table'), K.cyl(.34, .03, 20, m['wood'], (x, y, 0), bevel=.005, name='table'), K.cyl(.15, .48, 14, m['wood'], (x, y, .02), name='table')]
    out[0]['density'] = 2.2
    top = .535
    tx, ty = x - .10, y - .10
    q = [K.lathe([(0, .004), (.150, .004), (.162, .018), (.168, .018), (.155, 0), (0, 0)], 24, m['chrome'], (tx, ty, top), smooth=50)]
    for i in range(3):
        a = math.radians(90 + 120 * i)
        q.append(K.tube([(tx + .160 * math.cos(a), ty + .160 * math.sin(a), top + .016), (tx + .11 * math.cos(a), ty + .11 * math.sin(a), top + .17), (tx + .012 * math.cos(a), ty + .012 * math.sin(a), top + .27)], .004, 4, m['chrome']))
    q.append(K.tube([(tx + .025 * math.cos(t), ty, top + .295 + .025 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 9)[:-1]], .004, 4, m['chrome'], closed=True))
    tray = K.join(q, 'tray')
    tray['density'] = 2.6
    out.append(tray)
    for dx, dy in ((-.055, .02), (.06, -.03)):
        out += tea_glass(m, (tx + dx, ty + dy, top + .005))
    q = [K.lathe([(0, 0), (.085, 0), (.095, .02), (.09, .10), (.07, .13), (0, .13)], 16, m['chrome'], (0, 0, 0), smooth=50), K.lathe([(0, .13), (.055, .13), (.066, .15), (.06, .21), (.04, .235), (.01, .245), (.012, .265), (0, .27)], 14, m['chrome'], (0, 0, 0), smooth=50),
         K.tube([(.085, 0, .04), (.13, 0, .08), (.145, 0, .125)], .010, 5, m['chrome']), K.tube([(.06, 0, .165), (.09, 0, .19), (.10, 0, .215)], .007, 5, m['chrome']),
         K.tube([(-.085, 0, .10), (-.135, 0, .09), (-.13, 0, .03), (-.09, 0, .025)], .008, 5, m['dark']), K.tube([(-.06, 0, .21), (-.10, 0, .20), (-.095, 0, .155), (-.063, 0, .15)], .007, 5, m['dark'])]
    pot = K.join(q, 'teapot')
    pot['density'] = 2.6
    out.append(K.at(pot, (x + .17, y + .12, top), (0, 0, 200)))
    s = K.lathe([(0, 0), (.032, 0), (.042, .04), (.036, .04), (.03, .012), (0, .012)], 12, m['china'], (x + .02, y + .24, top), smooth=50, name='sugar')
    out.append(s)
    return out


def wardrobe(m, r):
    """What hangs and leans by the door: overalls, a clock, an exhaust, cones, a bonnet."""
    out = [K.join([K.lathe([(0, 0), (.17, 0), (.175, .015), (.17, .035), (.155, .035), (.15, .022), (0, .022)], 24, m['clock'], smooth=40), *[K.box((.008, .022, .004), m['dark'], (.128 * math.cos(a), .128 * math.sin(a), .024), (0, 0, math.degrees(a) - 90)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]],
                   K.box((.012, .10, .004), m['dark'], (.028, .036, .028), (0, 0, -38)), K.box((.009, .135, .004), m['dark'], (-.055, .02, .031), (0, 0, 70)), K.cyl(.012, .034, 8, m['paint'], tint=0xc8402c)], 'clock')]
    out[0]['density'] = 2.4
    K.at(K.at(out[0], rot=(90, 0, 0)), (X - .005, -4.0, 2.75), (0, 0, -90))
    # overalls on a peg: a folded sheet with sleeves
    def cloth(w, h, waves, depth, c, seed):
        o = K.grid(w, h, 10, 7, m['cloth_c'], lambda x, y: (x * (1 - .25 * max(0, y / h)), y, depth * (.5 + .5 * math.sin(x / w * waves * 6.28 + seed)) * (1 - .5 * (y / h + .5)) + .02), name='overalls', tint=c)
        return o
    q = [K.at(cloth(.52, 1.15, 2.6, .10, 0x2f5f95, 1), (0, 0, -.62)), K.at(cloth(.15, .62, 1, .07, 0x2f5f95, 2), (-.27, -.42, 0), (0, 0, -9)), K.at(cloth(.15, .62, 1, .07, 0x2f5f95, 4), (.27, -.42, 0), (0, 0, 9))]
    K.at(q[0], (0, 0, .62)), K.at(q[0], (0, -.66, 0))
    o = K.join(q, 'overalls')
    o['density'], o['angle'] = 1.4, 85
    K.at(K.at(o, rot=(90, 0, 0)), (3.35, -Y + .03, 2.12), (0, 0, 180))
    out += [o, K.tube([(3.35, -Y, 2.14), (3.35, -Y + .13, 2.14), (3.35, -Y + .15, 2.19)], .012, 5, m['dark'], name='peg_hook')]
    ex = [K.tube([(0, 0, 0), (0, 0, .45), (.06, 0, .75), (.06, 0, .95)], .028, 8, m['rusty']), K.lathe([(.03, 0), (.085, .04), (.09, .08), (.09, .48), (.085, .52), (.03, .56)], 14, m['alu'], (.06, 0, .92), smooth=50), K.tube([(.06, 0, 1.45), (.06, 0, 1.62), (.10, .02, 1.72)], .026, 8, m['rusty'])]
    out.append(K.at(K.join(ex, 'exhaust'), (-3.45, -Y + .14, .62), (0, -7, 0)))
    out += [K.box((.10, .16, .02), m['dark'], (-3.42, -Y + .08, 1.45), name='hook'), K.box((.10, .16, .02), m['dark'], (-3.33, -Y + .08, 2.12), name='hook')]
    for x, y in ((-2.75, -5.55), (2.95, -5.45)):
        o = K.join([K.box((.30, .30, .025), m['cone'], (0, 0, .0125), bevel=.008), K.lathe([(.115, .025), (.075, .25), (.055, .36), (.025, .52), (0, .52)], 14, m['cone'], smooth=60)], 'cone')
        o['density'] = 1.6
        out.append(K.at(o, (x, y, 0), (0, 0, r.uniform(0, 60))))
    hood = K.prism([(-.66, 0), (.66, 0), (.68, .5), (.60, .95), (.4, 1.08), (-.4, 1.08), (-.60, .95), (-.68, .5)], .035, m['paint'], tint=0xe2a11e, bevel=.012, name='hood')
    out.append(K.at(hood, (-X + .36, -3.72 + .15, .02), (76, 0, 90)))
    return out


def neon(m, x, y, z, turn=0, dim=False):
    q = [K.box((.17, 1.34, .05), m['white'], (0, 0, .045), bevel=.008), K.box((.10, 1.30, .02), m['white'], (0, 0, .015))]
    q += [K.box((.17, .03, .06), m['white'], (0, sy * .66, .0), bevel=.004) for sy in (-1, 1)]
    q += [K.tube([(sx * .045, -.645, -.012), (sx * .045, .645, -.012)], .014, 7, m['tube_dim'] if dim else m['tube'], caps=False) for sx in (-1, 1)]
    q += [K.tube([(0, sy * .5, .07), (0, sy * .5, H - z - .05)], .004, 3, m['dark'], caps=False) for sy in (-1, 1)]
    o = K.join(q, 'neon')
    o['density'] = 1.4
    return K.at(o, (x, y, z), (0, 0, turn))


def pendant(m, x, y, z, colour=0x2f6a4f):
    q = [K.lathe([(.195, -.005), (.19, .0), (.075, .10), (.04, .14), (.035, .19)], 20, m['paint'], tint=colour, smooth=50), K.lathe([(0, .12), (.03, .12), (.07, .092), (.188, -.004)], 20, m['shade'], smooth=60),
         K.cyl(.036, .06, 10, m['dark'], (0, 0, .18)), K.lathe([(0, -.012), (.022, -.004), (.034, .022), (.026, .055), (.014, .08)], 10, m['bulb'], smooth=80), K.tube([(0, 0, .23), (0, 0, H - z)], .006, 4, m['dark'], caps=False)]
    o = K.join(q, 'pendant')
    o['density'] = 1.6
    lamp = bpy.data.lights.new('pendant', 'SPOT')
    lamp.energy, lamp.color, lamp.shadow_soft_size, lamp.spot_size, lamp.spot_blend = 95, (1, .56, .24), .05, math.radians(135), .55
    lo = bpy.data.objects.new('lamp_pendant', lamp)
    lo.location = (x, y, z - .02)
    bpy.context.scene.collection.objects.link(lo)
    return K.at(o, (x, y, z))


def roll_door(m):
    n = 34
    bm = bmesh.new()
    prev = None
    for i in range(n * 2 + 1):
        z = DOOR_H * i / (n * 2) + .05
        y = .016 if i % 2 else -.016
        row = [bm.verts.new((x, y, z)) for x in (-DOOR_W / 2 - .05, -DOOR_W / 6, DOOR_W / 6, DOOR_W / 2 + .05)]
        if prev:
            for k in range(3):
                bm.faces.new((prev[k], prev[k + 1], row[k + 1], row[k]))
        prev = row
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    slats = K.obj('door', bm, m['doorpaint'], 80, 0x8fa9b0)
    slats['uv'], slats['turn'] = 'front', 180.0
    q = [K.box((DOOR_W + .08, .07, .11), m['paint'], (0, 0, .055), bevel=.01, tint=0xe2a11e, name='door_bar'), K.tube([(.18, .035, .12), (.17, .08, .13), (-.17, .08, .13), (-.18, .035, .12)], .012, 6, m['chrome'], name='door_bar'),
         K.box((.10, .03, .14), m['dark'], (0, .025, .9), bevel=.006, name='door_bar')]
    out = [slats, *q]
    for o in out:
        K.at(o, (0, -Y - .07, 0))
        o['node'], o['density'] = 'door', 1.3
    slats['density'] = 1.15
    return out


def street(m, r):
    """What the open door shows: a workshop street at noon, painted a stop too bright."""
    out = [K.box((44, 12, .1), m['asphalt'], (0, -14.5, -.13), skip='-z+y-y', name='road'), K.box((44, 2.4, .12), m['paving'], (0, -7.35, -.07), skip='-z', name='road'), K.box((44, 2.6, .16), m['paving'], (0, -17.6, -.04), skip='-z', name='road')]
    front = K.plain('shopfront', 0x33474a, var=.06, dirt=0, edge=0)
    x = -17.5
    k = 0
    for w, h, c in ((7.0, 7.2, 0xe7b46a), (6.4, 9.0, 0xd98468), (7.4, 6.6, 0xe4c890), (6.6, 8.6, 0x8fb0a6), (7.6, 7.4, 0xe0a07a)):
        cx = x + w / 2
        out.append(K.box((w - .05, 3, h), m['house'], (cx, -20.4, h / 2), skip='-z-y', tint=c, name='house'))
        out.append(K.box((w - .8, .10, 2.7), front, (cx, -18.92, 1.35), name='shopfront'))
        up = (.0, 1.5, .0, 1.9, .0)[k]
        for i in range(2):
            ww = (w - 1.2) / 2
            z = up if i == k % 2 else 0
            if k == 2 and i == 1:
                out.append(K.panel(ww + .1, 2.7, K.picture('vitrin', pic('vitrin'), wear=0, emit=.25), (cx + (ww + .15) / 2, -18.80, 1.36), (0, 0, 180), 'vitrine'))
            elif z < 1.8:
                out.append(K.corrugated(ww, 2.6 - z, .2, .03, m['paint'], (cx + (i - .5) * (ww + .15), -18.82, z + .05), (0, 0, 180), tint=(0x5f8a9a, 0xc8402c, 0x3d7a58, 0x8b9296, 0x4b6fa0)[k], name='shutter'))
        out.append(K.box((w - .8, .06, .62), m['paint'], (cx, -18.84, 3.05 + .42 * (k == 2)), bevel=.01, tint=(0xc8402c, 0x2f5f8a, 0xe2a11e, 0x2f7d6a, 0xc8402c)[k], name='fascia'))
        for row in range(int((h - 3.6) // 2.6)):
            for i in range(int(w // 2.1)):
                wx, wz = x + (i + .5) * w / int(w // 2.1), 4.9 + row * 2.6
                out += [K.box((1.15, .06, 1.35), m['frame'], (wx, -18.88, wz), name='window'), K.box((.98, .03, 1.18), m['pane'], (wx, -18.84, wz), name='window')]
        out.append(K.box((w + .1, .4, .18), m['paving'], (cx, -18.75, h + .02), name='house'))
        x += w
        k += 1
    for name, x in (('bakkal', 1.2), ('terzi', -2.05)):
        out.append(K.panel(3.0, .56, K.picture(name, pic(name), wear=0), (x, -18.79, 3.47), (0, 0, 180), 'board'))
    aw = [K.grid(3.4, 1.5, 6, 2, m['awning'], loc=(1.0, -18.1, 2.92), rot=(16, 0, 0), name='awning')]
    out += aw
    # a tree and a parked car give it depth
    out += [K.cyl(.14, 2.6, 8, m['bark'], (-3.6, -8.0, 0), r2=.10, name='trunk')]
    crown = []
    for i in range(7):
        a = i * 2.4
        b = K.blob([(0, 0, 0, .85)], .34, 90, m['leaf'], 'leaf')
        crown.append(K.at(b, (-3.6 + .75 * math.cos(a) * (i > 0), -8.0 + .75 * math.sin(a) * (i > 0), 3.3 + .35 * (i % 3)), scale=(1.0, 1.0, .8)))
    out += crown
    spot, turn, src = (3.3, -10.6, -.08), (0, 0, 90), W.source('hatch')
    wheels = [np.array([v.co for v in src[f'wheel_{w}'].vertices]) for w in ('FL', 'FR', 'RL', 'RR')]
    ground = min(w[:, 2].min() for w in wheels)
    for w in wheels:  # turned ones: thinning out the car's own would tear them
        mid, (wide, _, high) = (w.min(0) + w.max(0)) / 2, np.ptp(w, 0)
        q = K.join([K.at(tyre(r, m['rubber'], high / 2, wide, 22)), K.cyl(high * .32, wide * .5, 18, m['white'], (0, 0, -wide * .25), bevel=.02)], 'parkwheel')
        out.append(K.at(K.at(q, (mid[0], mid[1], high / 2), (0, 90, 0)), spot, turn))
    car = W.wreck('hatch', 3, 0xc7d2cf, 0, 1.0, 0, '', target=2600, name='parked')
    for slot in bpy.data.objects[car['hi']].material_slots:
        if slot.material.name.startswith('wreck_parts'):  # this one still runs: no rust, no cracks
            slot.material = K.plain('parked_parts', 0x24272a, var=.1, edge=0, attr=True)
        elif slot.material.name.startswith('wreck_glass'):
            slot.material = K.plain('parked_glass', 0x1c2a30, .15, var=.1, edge=0, spec=.6)
    W.place(car, (spot[0], spot[1], spot[2] + min(v.co.z for v in src['body'].vertices) - ground), turn)
    out.append(car)
    out += [K.at(tyre(r, m['rubber']), (-6.3, -18.2, .14 + i * .18)) for i in range(4)]
    bm = bmesh.new()
    n = 10
    ring = [(26 * math.sin(a), -9 - 24 * math.cos(a)) for a in np.linspace(-1.35, 1.35, n)]
    for (ax, ay), (bx, by) in zip(ring, ring[1:]):
        bm.faces.new([bm.verts.new(p) for p in ((bx, by, -1), (ax, ay, -1), (ax, ay, 20), (bx, by, 20))])
    out.append(K.obj('sky', bm, m['sky'], None))
    for o in out:
        o['node'], o['bake'] = 'street', 'street'
        if o.name.startswith('sky'):
            o['bake'] = 'backdrop'  # lights the street, but the sun shines through it
        o['density'] = {'sky': .05, 'road': .2, 'house': .3, 'shutter': .35, 'leaf': .3, 'vitrine': .7, 'board': .7, 'awning': .6, 'parked': .7}.get(o.name.split('.')[0], .4)
    return out


def shaft(p0, du, dv, way, n_u, n_v, alpha, colour, fade=1.4):
    """Planes of light from an opening (corner p0, sides du and dv) along way: vertex colours, alpha towards nothing at the end."""
    P, C = [], []
    p0, du, dv, way = (np.array(v, np.float64) for v in (p0, du, dv, way))

    def sheet(a, d):
        S, T = 6, 5
        for i in range(S):
            for j in range(T):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                pts = []
                for u, t in q:  # down to the floor at most, or its line would show where the sheet goes through it
                    foot = a + d * (u / S)
                    pts.append(foot + way * (t / T) * min(1, (foot[2] - .01) / -way[2]))
                al = [alpha * math.sin(math.pi * u / S) ** .8 * (1 - t / T) ** fade for u, t in q]
                for k in (0, 1, 2, 0, 2, 3):
                    P.append(pts[k])
                    C.append((*colour, al[k]))
    for i in range(n_u):
        sheet(p0 + du * (i + .5) / n_u, dv)
    for i in range(n_v):
        sheet(p0 + dv * (i + .5) / n_v, du)
    return np.array(P, np.float32), np.array(C, np.float32)


# ---------------------------------------------------------------- the shop
def build():
    r = K.rng(7)
    m = {
        'paint': K.worn_paint('paint', rust=None, scale=3.2, dust=.18, streaks=.25, fade=.12, dust_colour=0x8d7a63), 'doorpaint': K.worn_paint('doorpaint', gloss=.4, scale=1.3, streaks=.6, dust=.1, edge=0),
        'white': K.worn_paint('white', 0xe6e2d6, .18, scale=2, dust=.05, edge=0), 'rubber': K.rubber(dust=.12), 'dark': K.plain('dark', 0x302c2b, .6, var=.4, scale=9),
        'chrome': K.plain('chrome', 0xb9bcbd, .32, var=.35, scale=14, metal=.35, spec=.8, dirt=.5), 'alu': K.plain('alu', 0xaeaba4, .4, var=.5, scale=11, metal=.25), 'brass': K.plain('brass', 0xc2933e, .4, var=.4, metal=.3),
        'copper': K.plain('copper', 0xb8683a, .35, metal=.3), 'wood': K.wood('wood', 0xa57c52, 0x5f4128, along=0), 'handle': K.plain('handle', 0xb98850, .6, scale=20), 'benchtop': K.wood('benchtop', 0xb58a5a, 0x6b4a2d, along=0, plank=.19, worn=.85),
        'drumtop': K.wood('drumtop', 0xb98d5e, 0x6e4c2e, along=1, plank=.12, worn=.6), 'card': K.plain('card', 0xb58a5c, .95, var=.25, scale=5), 'china': K.plain('china', 0xf0ece2, .25, var=0, edge=0),
        'rag': K.plain('rag', 0xb8432f, .95, var=.6, scale=16, edge=0), 'radio': K.plain('radio', 0x8c4a2a, .45, var=.3, scale=12), 'cloth': K.plain('cloth', 0x6d3f35, .95, var=.35, scale=14, edge=0), 'leather': K.plain('leather', 0x2c2624, .6, var=.3, edge=0),
        'concrete': K.plain('concrete', 0xb3a998, .9, var=.4, scale=2.5, edge=.012), 'steel': K.worn_paint('steel', 0x7a4634, .30, scale=1.8, dust=.1),
        'tube': K.Mat('tube').glow(0xfff4e0, 62), 'tube_dim': K.Mat('tube_dim').glow(0xffe9cc, 22), 'bulb': K.Mat('bulb').glow(0xffc680, 30), 'shade': K.plain('shade', 0xf4ecd8, .5, var=.1, edge=0, dirt=0),
        'dial': K.Mat('dial').glow(0xffb35a, .75), 'asphalt': K.plain('asphalt', 0x8d8880, .95, var=.4, scale=1.5, edge=0), 'paving': K.plain('paving', 0xc4b8a4, .95, var=.35, scale=2, edge=0),
        'house': K.plain('house', 0xffffff, .9, var=.25, scale=.8, attr=True, edge=0), 'pane': K.plain('pane', 0x3a4a5c, .3, var=.3, scale=.7, edge=0), 'frame': K.plain('frame', 0xf0e8d8, .7, var=.1, edge=0), 'bark': K.plain('bark', 0x6f573f, .95, scale=10),
        'leaf': K.plain('leaf', 0x6f9a3c, .9, var=.55, scale=5, edge=0),
    }
    m['clock'], m['cloth_c'], m['rusty'] = K.plain('clock', 0xf1ead8, .4, var=.1, edge=0), K.plain('cloth_c', 0xffffff, .95, var=.15, scale=5, attr=True, edge=0), K.worn_paint('rusty', 0x8a7a6a, .75, scale=5, dust=.05)
    s = K.Mat('cone')
    z = s.xyz()[2]
    m['cone'] = s.out(s.mix(s.mul(s.step(z, .20, .21), s.step(z, .345, .335)), s.mix(s.mul(s.step(s.noise(7, 6), .45, .7), .5), 0xe8581c, 0x8a4a2a), 0xe9e2d2), .7)
    s = K.Mat('tea')
    m['tea'] = s.out(0x8a2a0c, .15, emit=0xb03c10, power=.12, spec=.8)
    m['glass'] = K.plain('glass', 0xc9d3d0, .1, var=0, edge=0, spec=.9)
    s = K.Mat('peg')
    x, _, z = s.xyz()
    hole = s.step(s.math('SQRT', s.add(s.math('POWER', s.sub(s.math('FRACT', s.mul(x, 25)), .5), 2), s.math('POWER', s.sub(s.math('FRACT', s.mul(z, 25)), .5), 2))), .17, .12)
    c = s.mix(s.mul(s.step(s.noise(3, 6), .4, .7), .5), 0xc79a63, 0x8a6238, 'MULTIPLY')
    c = s.mix(s.mul(s.inv(s.ao(.05)), .6), c, 0x2a1b10)
    m['peg'] = s.out(s.mix(hole, c, 0x2a1b10), .85)
    s = K.Mat('awning')
    x, _, _ = s.xyz()
    m['awning'] = s.out(s.mix(s.step(s.math('ABSOLUTE', s.sub(s.math('FRACT', s.mul(x, 2.4)), .5)), .24, .26), 0xd8432e, 0xf2e6cc), .9)
    s = K.Mat('street_sky')
    _, _, z = s.xyz()
    m['sky'] = s.glow(s.ramp(s.step(z, 0, 18), (0, 0xfff2dc), (.4, 0xd6e6ee), (1, 0x8fc0e6)), 1.35)
    s = K.Mat('dusty_pane')
    n = s.add(s.mul(s.noise(2.2, 6, .6), .6), s.mul(s.noise(12, 4), .4))
    m['dusty'] = s.glow(s.ramp(s.step(n, .3, .7), (0, 0xffe0a8), (1, 0xfff6e0)), s.add(1.6, s.mul(n, 1.6)))

    # ---- the room
    wy, wz, ww, wh = WIN
    M_WALL = wall_material('wall', 0xeadcbd, 0x2f7478, 0xc8442c)
    fl = K.grid(2 * X, 2 * Y, 9, 12, floor_material(), name='floor')
    fl['uv'], fl['density'] = 'top', 2.7
    room = [fl]
    a, b, c, d = wy - ww / 2, wy + ww / 2, wz, wz + wh
    left = wall([[(-X, y1, z0), (-X, y0, z0), (-X, y0, z1), (-X, y1, z1)] for y0, y1, z0, z1 in ((-Y, a, 0, H), (b, Y, 0, H), (a, b, 0, c), (a, b, d, H))], M_WALL)
    right = wall([[(X, -Y, 0), (X, Y, 0), (X, Y, H), (X, -Y, H)]], M_WALL)
    back = wall([[(-X, Y, H), (X, Y, H), (X, Y, 0), (-X, Y, 0)]], M_WALL)
    w2 = DOOR_W / 2
    front = wall([[(x1, -Y, z0), (x0, -Y, z0), (x0, -Y, z1), (x1, -Y, z1)] for x0, x1, z0, z1 in ((-X, -w2, 0, H), (w2, X, 0, H), (-w2, w2, DOOR_H, H))], M_WALL)
    jamb = wall([[(-w2, -Y, 0), (-w2, -Y - .3, 0), (-w2, -Y - .3, DOOR_H), (-w2, -Y, DOOR_H)], [(w2, -Y - .3, 0), (w2, -Y, 0), (w2, -Y, DOOR_H), (w2, -Y - .3, DOOR_H)], [(-w2, -Y - .3, DOOR_H), (w2, -Y - .3, DOOR_H), (w2, -Y, DOOR_H), (-w2, -Y, DOOR_H)],
                 [(w2, -Y - .35, 0), (w2, -Y, 0), (-w2, -Y, 0), (-w2, -Y - .35, 0)]], m['concrete'], 'jamb')
    sill = wall([[(-X, a, c), (-X, b, c), (-X - .22, b, c), (-X - .22, a, c)], [(-X, b, d), (-X, a, d), (-X - .22, a, d), (-X - .22, b, d)], [(-X, b, c), (-X, b, d), (-X - .22, b, d), (-X - .22, b, c)], [(-X, a, d), (-X, a, c), (-X - .22, a, c), (-X - .22, a, d)]], m['concrete'], 'jamb', (-X - .1, wy, wz + wh / 2))
    ceil = K.grid(2 * X, 2 * Y, 1, 1, ceiling_material(), loc=(0, 0, H), rot=(180, 0, 0), name='ceiling')
    for o in (left, right, front):
        o['density'] = 1.45
    back['density'], ceil['density'] = 1.6, .65
    room += [left, right, back, front, jamb, sill, ceil]
    # nothing may shine in from above
    roof = K.box((2 * X + 2, 2 * Y + 1, .1), m['dark'], (0, .5, H + .12), name='roof')
    # columns, beams, pipes
    for y in (-3.2, 3.16):
        room += [K.box((.30, .34, H), M_WALL, (sx * (X - .13), y, H / 2), bevel=.012, skip='-z+z', name='column') for sx in (-1, 1)]
    for y in (-3.2, -.2, 3.16, 5.2):
        for z, w, t in ((H - .40, .16, .02), (H - .02, .16, .02)):
            room.append(K.box((2 * X, w, t), m['steel'], (0, y, z), skip='+x-x', name='beam'))
        room.append(K.box((2 * X, .014, .37), m['steel'], (0, y, H - .21), skip='+x-x+z-z', name='beam'))
    for x in (-3, -1, 1, 3):
        room.append(K.box((.06, 2 * Y, .08), m['steel'], (x, 0, H - .05), skip='+y-y+z', name='beam'))
    room += [K.tube([(X - .08, -5.8, 3.62), (X - .08, 5.8, 3.62)], .022, 6, m['white'], name='pipe'), K.tube([(X - .08, -2.0, 3.62), (X - .08, -2.0, 1.5)], .016, 6, m['white'], name='pipe'),
             K.tube([(-X + .07, -5.8, 3.55), (-X + .07, 5.9, 3.55), (-2.0, 5.93, 3.55)], .028, 6, m['copper'], name='pipe'), K.tube([(-X + .07, 2.35, 3.55), (-X + .07, 2.35, .9)], .02, 6, m['copper'], name='pipe')]
    # door gear
    room += [K.box((.10, .13, DOOR_H + .05), m['steel'], (sx * (w2 + .04), -Y + .01, DOOR_H / 2), bevel=.006, name='rail') for sx in (-1, 1)]
    room += [K.box((DOOR_W + .5, .34, .40), m['paint'], (0, -Y + .18, DOOR_H + .28), bevel=.02, tint=0x4d7f88, name='drumbox'), K.cyl(.07, .02, 14, m['dark'], (w2 + .26, -Y + .18, DOOR_H + .28), (0, 90, 0), name='drumbox'),
             K.tube([(w2 + .30, -Y + .12, DOOR_H + .28), (w2 + .30, -Y + .10, .9), (w2 + .30, -Y + .2, .86), (w2 + .30, -Y + .24, DOOR_H + .28)], .007, 4, m['chrome'], name='chain')]
    # window: bars before a bright, dirty pane
    pane = K.panel(ww, wh, m['dusty'], (-X - .19, wy, wz + wh / 2), (0, 0, 90), 'pane')
    pane['bake'] = 'pane'
    pane['density'] = .7
    bars = [K.box((.05, ww, .05), m['white'], (-X - .15, wy, z), name='bar') for z in (c + .025, d - .025, (c + d) / 2)] + [K.box((.05, .045, wh), m['white'], (-X - .15, y, (c + d) / 2), name='bar') for y in (a + .02, b - .02, wy - ww / 6, wy + ww / 6)]
    room += [pane, *bars, K.box((.26, ww + .12, .04), m['concrete'], (-X - .02, wy, c - .02), bevel=.006, name='bar')]
    room += [K.lathe([(0, 0), (.05, 0), (.065, .09), (.055, .09), (.05, .07), (0, .07)], 12, m['paint'], (-X - .02, wy - .5, c), tint=0xb5573a, name='pot'), K.cyl(.045, .11, 10, m['china'], (-X, wy + .45, c), name='pot')]
    leafs = []
    for i in range(9):
        q = i * 2.4
        leafs.append(K.at(K.prism([(0, 0), (.022, .05), (0, .13), (-.022, .05)], .002, m['leaf'], name='plant'), (-X - .02, wy - .5, c + .08), (62 - 5 * i % 40, 0, math.degrees(q))))
    room.append(K.join(leafs, 'plant'))

    # ---- back wall: bench, tools, sign, cabinet, shelves
    room += bench(m, r, -3.75, -.45, Y - .02)
    room += tools(m, r, -3.65, -.75, 1.22, 2.36, Y - .005)
    sign = K.panel(3.75, .80, K.picture('sign', pic('riza'), wear=.25), (-1.95, Y - .075, 3.02), name='sign')
    sign['density'] = 2.1
    room += [sign, K.box((3.81, .05, .86), m['wood'], (-1.95, Y - .045, 3.02), bevel=.004, skip='+y', name='signboard'), cabinet(m, .22, Y - .32)]
    room += shelves(m, r, 1.0, 2.95, Y - .03)
    room += [drum(m['paint'], (3.95, 5.45, 0), 0x2f6a9a, .2), drum(m['paint'], (3.32, 5.6, 0), 0xc8402c, .2)]
    room += [K.cyl(.10, .05, 10, m['chrome'], (3.95, 5.45, .88), name='pump'), K.tube([(3.95, 5.45, .9), (3.95, 5.45, 1.35), (3.95, 5.25, 1.38), (3.95, 5.15, 1.2)], .02, 7, m['chrome'], name='pump')]
    # ---- left wall: window, compressor, hose, tyres, posters
    room += [compressor(m, (-3.98, 1.15, 0), 4), *tyre_rack(m, r, -X + .02, -2.75, -.55)]
    coil = [K.tube([(-X + .06 + .012 * k, 2.02 - .02 * k + (.17 + .012 * k) * math.cos(t), 1.42 + (.17 + .012 * k) * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 19)[:-1]], .012, 5, m['paint'], 0xe2a11e, closed=True) for k in range(4)]
    coil += [K.tube([(-X + .08, 1.85, 1.40), (-X + .12, 1.8, .9), (-X + .35, 1.6, .62)], .012, 5, m['paint'], 0xe2a11e)]
    room.append(K.join(coil, 'hose'))
    for name, w, h, y, z, tilt in (('racing', .72, 1.0, -1.15, 2.55, 1.0), ('anatomy', .66, .92, -2.12, 2.52, -1.2)):
        q = K.panel(w, h, K.picture(name, pic(name), wear=.25), (-X + .012, y, z), (0, tilt, 90), name)
        q['density'] = 1.8
        room.append(q)
    room += [rim(m, (-X + .02, -4.15, 2.45), (0, 90, 0)), rim(m, (-X + .02, -4.7, 2.02), (0, 90, 20), .19), rim(m, (-X + .02, -4.12, 1.72), (0, 90, 40), .185)]
    room += [pallet(m, -3.85, -4.5, 88), K.box((.60, .42, .36), m['card'], (-3.95, -4.72, .33), (0, 0, 8), bevel=.005, name='goods'), K.box((.5, .4, .32), m['card'], (-3.9, -4.2, .31), (0, 0, -6), bevel=.005, name='goods'), K.box((.42, .36, .28), m['card'], (-3.95, -4.65, .65), (0, 0, 20), bevel=.005, name='goods')]
    room += [K.tube([(-4.28, -5.55, 0), (-4.40, -5.72, 1.45)], .014, 6, m['handle'], name='broom'), K.box((.32, .07, .12), m['paint'], (-4.27, -5.54, .06), (0, 0, 40), bevel=.01, tint=0x2f6a9a, name='broom')]
    room += [drum(m['paint'], (-4.05, 4.35, 0), 0xe2a11e, .22), K.box((.34, .20, .40), m['paint'], (-4.12, 3.62, .20), (0, 0, 82), bevel=.03, tint=0x3d7a58, name='jerry'), rim(m, (-3.98, 3.15, .0), (0, 0, 10), .21), rim(m, (-3.98, 3.14, .19), (0, 0, 40), .21)]
    # ---- right wall: tea, papers, welding, hoist
    room += tea_place(m, 4.02, -2.05) + [car_seat(m, (4.0, -3.85, 0), -62)]
    st = K.join([K.box((.30, .30, .035), m['paint'], (0, 0, .42), bevel=.01, tint=0xc8402c), *[K.tube([(sx * .11, sy * .11, .41), (sx * .15, sy * .15, 0)], .014, 5, m['paint'], 0xc8402c) for sx in (-1, 1) for sy in (-1, 1)]], 'stool')
    room.append(K.at(st, (4.08, -1.25, 0), (0, 0, 12)))
    for name, w, h, y, z, tilt in (('calendar', .42, .61, -1.55, 1.95, 1), ('credit', .46, .57, -2.35, 2.0, -1.5), ('price', .50, .67, -.72, 1.98, .8), ('flag', 1.05, .70, 1.1, 2.95, 0)):
        q = K.panel(w, h, K.picture(name, pic(name), wear=.15), (X - .012, y, z), (0, tilt, -90), name)
        q['density'] = 2.0
        room.append(q)
    room += [welder(m, (4.02, -5.48, 0), -135),
             K.join([K.at(K.box((.03, .07, 2.45), m['wood'], (0, sy * .21, 1.225), bevel=.004), rot=(sy * 1.5, 0, 0)) for sy in (-1, 1)]
                    + [K.box((.022, .40, .05), m['wood'], (0, 0, .22 + i * .29), bevel=.003) for i in range(8)], 'ladder'), hoist(m, (3.92, 4.35, 0), 0)]
    K.at(room[-2], (4.14, .62, .01), (4, 7.5, 0))
    room += [K.lathe([(0, 0), (.075, 0), (.08, .02), (.08, .40), (.06, .46), (.02, .48), (.02, .52), (0, .52)], 14, m['paint'], (X - .10, -4.45, .95), tint=0xc8281e, name='extinguisher'), K.tube([(X - .10, -4.45, 1.45), (X - .16, -4.52, 1.42), (X - .19, -4.54, 1.15)], .012, 5, m['dark'], name='extinguisher')]
    q = K.join([K.box((.12, .42, .56), m['paint'], (0, 0, 0), bevel=.01, tint=0x9aa3a0), *[K.box((.012, .05, .09), m['dark'], (-.064, -.13 + i * .065, .12)) for i in range(5)], K.box((.012, .10, .10), m['paint'], (-.064, 0, -.12), tint=0xe2b11e)], 'fusebox')
    room.append(K.at(q, (X - .06, -5.35, 1.65)))
    room.append(K.tube([(X - .06, -5.35, 1.93), (X - .06, -5.35, 3.62)], .016, 5, m['dark'], name='pipe'))
    room += wardrobe(m, r)
    # an eye against the evil one over the door
    eye = [K.cyl(rad, .012 + i * .004, 22, K.plain(f'nazar{i}', c, .25, var=0, edge=0, spec=.7), (.0, -Y + .37, DOOR_H + .28), (-90, 0, 0), name='nazar') for i, (rad, c) in enumerate(((.13, 0x14389a), (.085, 0xf4f2ea), (.058, 0x5fb4e0), (.028, 0x0c0c12)))]
    o = K.join(eye, 'nazar')
    o['density'] = 1.8
    room.append(o)
    # ---- lamps
    room += [neon(m, x, y, 3.42, dim=(x < 0 and y < -2)) for x in (-1.75, 1.75) for y in (-3.6, 0.2, 3.6)]
    room += [pendant(m, -2.9, 5.35, 2.42), pendant(m, -1.45, 5.35, 2.42), pendant(m, 3.6, -2.1, 2.45, 0xc8402c)]

    door = roll_door(m)
    out_there = street(m, r)
    # the daylight that comes in with the open door: thin skins over floor and walls, added on top
    over = []
    e = .006
    f2 = K.grid(2 * X, 9, 9, 9, fl.data.materials[0], loc=(0, -1.5, e), name='day_floor')
    f2['uv'] = 'top'
    over.append(f2)
    over.append(wall([[(-X + e, 1, 0), (-X + e, -Y, 0), (-X + e, -Y, H), (-X + e, 1, H)], [(X - e, -Y, 0), (X - e, 1, 0), (X - e, 1, H), (X - e, -Y, H)]], M_WALL, 'day_wall'))
    for o in over:
        o['node'] = o['bake'] = 'daylight'
        o['density'] = .5
    # ---- outdoor light
    w = bpy.data.worlds.new('w')
    bpy.context.scene.world = w
    bg = next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND')
    bg.inputs[0].default_value = K.lin(0xbfd8ee)
    sun = bpy.data.lights.new('sun', 'SUN')
    sun.angle, sun.color = math.radians(.8), (1, .86, .66)
    so = bpy.data.objects.new('sun', sun)
    bpy.context.scene.collection.objects.link(so)
    for o in room:
        if o.name.startswith('beam'):
            o['density'] = .8
        o['node'] = 'shop'
        o['density'] = o.get('density', 1.2)
    lamps = [o for o in bpy.data.objects if o.name.startswith('lamp_pendant')]

    def setting(sun_dir, sun_power, sky, door_open, inside):
        so.rotation_euler = Vector(sun_dir).to_track_quat('Z', 'Y').to_euler()
        sun.energy, bg.inputs[1].default_value = sun_power, sky
        for o in bpy.data.objects:
            if o.name.startswith('door') or o.name == 'bake_door':
                o.hide_render = door_open
            if o.name in ('bake_daylight', 'day_floor', 'day_wall'):
                o.hide_render = not door_open or inside
        for o in lamps:
            o.hide_render = not inside
        for k, p in (('tube', 62), ('tube_dim', 22), ('bulb', 30)):
            next(n for n in m[k].node_tree.nodes if n.type == 'EMISSION').inputs[1].default_value = p if inside else 0
        for o in bpy.data.objects:
            if o.name.startswith(('pane', 'bake_pane')):
                o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
            if o.name in ('sky', 'bake_backdrop'):
                o.visible_shadow, o.visible_diffuse = False, not inside
    groups = {'all': lambda: setting(SUN_FROM, 15, .5, False, True), 'pane': lambda: setting(SUN_FROM, 15, .5, False, True),
              'street': lambda: setting((-.45, .55, .8), 6.5, 1.6, False, False), 'daylight': lambda: setting(SUN_FROM, 15, 2.6, True, False)}
    groups['all']()
    way = -np.array(SUN_FROM)
    long = 3.0
    rays = {'rays': shaft((-X + .02, a + .06, c + .06), (0, ww - .12, 0), (0, 0, wh - .12), way * long, 5, 3, .045, (1.0, .86, .62)),
            'door_rays': shaft((-w2 + .1, -Y - .02, .1), (DOOR_W - .2, 0, 0), (0, 0, DOOR_H - .2), way * 4.4, 5, 3, .035, (1.0, .93, .80), 1.2)}
    objs = room + door + out_there + over
    for o in door:
        o['bake'] = 'door'
    groups['door'], groups['backdrop'] = groups['all'], groups['street']
    roof['node'] = 'none'
    return {'objs': objs, 'groups': groups, 'overlay': 'daylight', 'rays': rays, 'origins': {'door': ((0, -Y - .07, 0),)}, 'two_sided': ('rag', 'awning', 'plant'),
            'passes': [([o for o in objs if o['node'] != 'door'], []), (door, room)], 'gap': 3}


def stage():
    """Real-time lights for the review pictures' car: neon from above, lamps from the back, the window's glow."""
    w = bpy.data.worlds.new('w')
    bpy.context.scene.world = w
    bg = next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND')
    bg.inputs[0].default_value, bg.inputs[1].default_value = K.lin(0xd8c4a0), .55
    for x in (-1.75, 1.75):
        a = bpy.data.lights.new('neon', 'AREA')
        a.shape, a.size, a.size_y, a.energy, a.color = 'RECTANGLE', .2, 8, 260, (1, .93, .82)
        o = bpy.data.objects.new('neon', a)
        o.location = (x, 0, 3.4)
        bpy.context.scene.collection.objects.link(o)
    a = bpy.data.lights.new('day', 'SUN')
    a.energy, a.color = 0, (1, .92, .78)
    o = bpy.data.objects.new('day', a)
    o.rotation_euler = SUN_FROM.to_track_quat('Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(o)


def pose(parts, name):
    open_door = name.startswith('door') or name.endswith('_day')
    parts['door'].location.z = DOOR_H if open_door else 0
    parts['door_rays'].hide_render = not open_door
    bpy.data.lights['day'].energy = 6 if open_door else 0
    parts['daylight'].hide_render = True
    return [parts['daylight']] if open_door else []
