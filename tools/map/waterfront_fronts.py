"""Architectural trim on the cruise terminal and the Fındıklı campus.

Build in the frame of each existing bay. All additions use the original
palette, so glass, daylight, dusk and night work without new materials.
"""
from math import cos, pi, sin

import bpy
from mathutils import Vector

import kit_lib as lib
from quayside import dress_mesh

UP = Vector((0, 0, 1))
FRONT = (0, -1, 0)
BACK = ('back',)
SIDES = ('back', 'top', 'bottom')


def bays(ob, height, start):
    for face in ob.data.polygons:
        if abs(face.normal.z) > .01 or len(face.vertices) != 4:
            continue
        pts = [ob.data.vertices[i].co for i in face.vertices]
        z = min(v.z for v in pts)
        if abs(max(v.z for v in pts)-z-height) > .001:
            continue
        p = face.center.copy()
        p.z = z-start
        out = face.normal.copy()
        along = UP.cross(out)
        half = max((v-p).dot(along) for v in pts)
        yield p, along, out, half


def pane(g, l, r, bottom, top, color, depth, light=1.):
    g.face([(l, -depth, bottom), (r, -depth, bottom), (r, -depth, top), (l, -depth, top)],
           color, FRONT, (bottom-.35, top+.15), light)


def arch(g, x, z, radius, thick, depth, color='trim', count=10):
    for i in range(count):
        a, b = i*pi/count, (i+1)*pi/count
        def point(angle, r):
            return (x+cos(angle)*r, -depth, z+sin(angle)*r)
        g.face([point(a, radius), point(b, radius), point(b, radius+thick), point(a, radius+thick)],
               color, FRONT, shade=1. if i % 3 else .9)


def glass_doors(g, w, z):
    for side in (-1, 1):
        mid = side*w*.5
        g.box(mid-w*.5, mid+w*.5, -.145, -.03, z, z+2.55, 'teal_dark', skip=BACK)
        pane(g, mid-w*.5+.105, mid+w*.5-.105, z+.29, z+2.41, 'shopGlass', .156)
        g.box(side*.17-.023, side*.17+.023, -.245, -.15, z+.895, z+1.515, 'cream', skip=BACK)


def clock_face(g):
    """Enamel clock above the end entrances, on the existing glazing."""
    def at(angle, radius, depth):
        return (cos(angle)*radius, -depth, 6.24+sin(angle)*radius)
    g.face([at(i*pi/12, .855, .245) for i in range(24)], 'awn_white', FRONT, (5., 7.5))
    for i in range(24):
        a, b = i*pi/12, (i+1)*pi/12
        g.face([at(a, .846, .246), at(b, .846, .246), at(b, 1., .211), at(a, 1., .211)],
               'cream', FRONT, shade=.97 if i % 4 else .89)
        if i % 2 == 0:
            g.face([at(a+u, r, .266) for u, r in ((-.05, .61), (.05, .61), (.04, .766), (-.04, .766))],
                   'teal_dark', FRONT)
    for angle, length in ((pi/6, .641), (pi*5/6, .467)):
        g.beam(at(angle, -.102, .313), at(angle, length, .313), .073, .043, 'metal')
    g.sphere((0, -.335, 6.24), .084, 7, 3, 'oxblood')


def planter(g, x):
    g.box(x-1.68, x+1.68, -.762, -.333, .066, .807, 'stone', skip=('bottom', 'back'))
    g.box(x-1.723, x+1.723, -.805, -.33, .797, .884, 'stone_light', skip=('bottom', 'back'))
    g.box(x-1.61, x+1.61, -.784, -.345, .879, .921, 'wood_dark', skip=('bottom',))
    for i in range(7):
        xx = x+(i-3)*.457
        g.sphere((xx, -.546, 1.028), .321, 6, 3, 'plant_dark' if i % 3 else 'plant', sz=.67+i%3*.22)
        if i % 2:
            for side in (-1, 1):
                g.sphere((xx+.075*side, -.791, 1.12+side*.045), .093, 5, 2, 'flower_pink' if i==3 else 'flower_red')


def terminal():
    ob = bpy.data.objects['lm_galataport']
    building = lib.G()
    count = 0
    for p, along, out, w in bays(ob, 3.95, .25):
        count += 1
        short = w < 8
        g = lib.G(ao=True)
        # Dark recesses between existing stone fins. A few bays retain a
        # warm interior; a lit palette cell over the full wall read as yellow plaster.
        bays_n = 5 if short else round(w/2)
        span = 2*w/bays_n
        for i in range(bays_n):
            x = -w + span*(i+.5)
            l, r = x-span/2, x+span/2
            pane(g, l, r, .253, 4.199, 'glass', .022, .76 if i%3 else .99)
            if i%4 == 1:
                pane(g, l+.085, x-.057, 1., 2.955, 'glassLit', .034, .72)
            pane(g, l, r, 3.16, 4.162, 'shopGlass', .035)
            pane(g, l, r, 6.93, 7.99, 'glass', .031, .78)
            if short:
                g.box(l-.104, l+.104, -.341, .03, .245, 8., 'stone_light', skip=SIDES)
            for z0, z1 in ((.76, 4.2), (4.7, 8.)):
                if not (short and i == 2 and z0 < 1):
                    g.box(x-.043, x+.043, -.12, -.019, z0, z1, 'metal', skip=SIDES)
        if short:
            g.box(w-.104, w+.104, -.341, .03, .245, 8., 'stone_light', skip=SIDES)
        for lo, hi, depth, sw in ((3., 3.11, .15, 'wood_mid'), (4.14, 4.28, .49, 'teal_dark'),
                                  (4.28, 4.37, .51, 'trim'), (6.801, 6.882, .15, 'metal'),
                                  (7.83, 8.015, .41, 'wood_mid'), (8.21, 8.34, .936, 'teal_dark')):
            g.box(-w, w, -depth, 0, lo, hi, sw, skip=BACK)
        # Close the underside of the existing overhang, including corners.
        g.face([(-w, 0, 8.), (w, 0, 8.), (w+.901, -.901, 8.), (-w-.901, -.901, 8.)],
               'stone_light', -UP, shade=.72)
        # Protect the roof garden without adding an extra object or texture.
        for z in (8.76, 9.22):
            g.box(-w, w, -.04, .038, z, z+.061, 'teal_dark', skip=('bottom',))
        for i in range(bays_n+1):
            x = -w+span*i
            g.box(x-.039, x+.039, -.041, .039, 8.51, 9.222, 'teal_dark', skip=('bottom', 'top'))
        entries = [0.] if short else [-w*.5, w*.5]
        for x in entries:
            door = lib.G()
            glass_doors(door, 1.045, .25)
            door.box(-1.27, 1.27, -.741, .02, -.4, .255, 'stone_light', skip=('back', 'bottom'))
            door.box(-1.39, 1.39, -1., -.738, -.4, .11, 'stone', skip=('back', 'bottom'))
            door.box(-1.71, 1.71, -1.17, 0, 2.88, 3.032, 'teal_dark', skip=BACK)
            door.box(-1.73, 1.73, -1.199, -.021, 3.032, 3.119, 'cream', skip=('back', 'bottom'))
            for side in (-1, 1):
                door.beam((side*1.21, -1.02, 3.09), (side*1.21, -.035, 3.86), .045, .042, 'metal')
            g.merge(door, lambda v: v+Vector((x, 0, 0)))
        for a, b in zip([-w]+[x+1.23 for x in entries], [x-1.23 for x in entries]+[w]):
            g.box(a, b, -.226, .02, .23, .78, 'stone', skip=BACK)
            g.box(a, b, -.315, .019, .76, .849, 'stone_light', skip=BACK)
        if short:
            clock_face(g)
            for side in (-1, 1):
                planter(g, side*4.729)
        building.merge(g, lambda v: p+along*v.x-out*v.y+UP*v.z)
    assert count == 12
    return dress_mesh(ob, building)


def campus_window(g, x, z, lit, arched):
    # The upper wall sits 20 cm back from the plinth.
    sw = 'glassLit' if lit else 'glass'
    pane(g, x-.672, x+.672, z, z+2., sw, -.144, .9)
    for dx in (-.702, .702):
        g.box(x+dx-.07, x+dx+.07, .061, .21, z, z+2.06, 'trim', skip=SIDES)
    g.box(x-.82, x+.82, -.036, .211, z-.112, z+.03, 'stone_light', skip=BACK)
    pane(g, x-.036, x+.036, z+.031, z+2., 'wood_dark', -.1)
    pane(g, x-.65, x+.65, z+1.346, z+1.423, 'wood_dark', -.099)
    if arched:
        # Fanlight and a contrasting key stone.
        arc = [(x+.654*cos(i*pi/8), .129, z+2.+.654*sin(i*pi/8)) for i in range(9)]
        g.face(arc, sw, FRONT, (z, z+2.62))
        arch(g, x, z+2., .65, .132, -.06, count=8)
        pane(g, x-.702, x+.702, z+1.978, z+2.061, 'wood_dark', -.088)
        g.box(x-.091, x+.091, -.025, .119, z+2.574, z+2.839, 'white', skip=BACK)
    else:
        g.box(x-.797, x+.797, .022, .21, z+1.977, z+2.14, 'trim', skip=BACK)


def portico(g):
    # Support the existing 4 columns at their actual feet. End the run
    # of steps before the original 4 m setback reaches the through pavement.
    g.box(-7.46, 7.46, -2.185, .035, -.65, 1.201, 'stone', skip=('bottom', 'back'))
    g.box(-7.55, 7.55, -2.236, -.04, 1.069, 1.209, 'stone_light', skip=BACK)
    for x in (-6., -2., 2., 6.):
        g.box(x-.567, x+.567, -2.167, -1.033, 1.2, 1.504, 'stone_light', skip=('bottom',))
        for z, r, h in ((1.5, .53, .15), (1.65, .468, .089), (10.09, .46, .11), (10.2, .54, .179)):
            g.cyl(x, -1.6, z, z+h, r, 10, 'trim', smooth_=False)
        g.box(x-.61, x+.61, -2.21, -.99, 10.375, 10.51, 'white', skip=('top',))
    for j in range(6):
        y = -3.826+j*.264
        w = 3.76-j*.087
        g.box(-w, w, y, -2.179, -.444 if j == 0 else j*.17+.018, .18+j*.17, 'stone',
              skip=('back', 'bottom', 'top'))
        g.box(-w-.019, w+.019, y-.024, y+.327, .175+j*.17, .228+j*.17, 'stone_light',
              skip=('back', 'bottom'))
    glass_doors(g, 1.08, 1.211)
    g.box(-1.323, 1.323, -.239, .23, 3.752, 3.908, 'trim', skip=BACK)
    g.face([(cos(i*pi/14)*1.064, -.064, 3.91+sin(i*pi/14)*1.064) for i in range(15)],
           'glass', FRONT)
    arch(g, 0., 3.89, 1.06, .162, .187, count=14)
    for j in range(1, 6):
        a = j*pi/6
        g.beam((0, -.1, 3.89), (1.063*cos(a), -.1, 3.89+1.063*sin(a)), .04, .04, 'wood_dark')
    # Recessed frieze between the cornices, a shallow pediment and roof return.
    pane(g, -7.4, 7.4, 10.741, 11.367, 'stone_light', 3.114)
    for i in range(-8, 9):
        g.box(i*.863-.137, i*.863+.137, -3.187, -3.093, 10.79, 11.316, 'trim', skip=BACK)
    for z in (10.5, 11.5):
        g.box(-7.77, 7.77, -3.226, -.21, z, z+.18, 'trim', skip=BACK)
    g.face([(-7.54, -3.095, 11.66), (7.54, -3.095, 11.66), (0, -3.095, 13.313)], 'stone_light', FRONT)
    for side in (-1, 1):
        g.beam((0, -3.126, 13.303), (side*7.711, -3.126, 11.634), .229, .26, 'white')
        g.face([(0, -3.16, 13.368), (0, .46, 13.368), (side*7.662, .46, 11.7),
                (side*7.662, -3.16, 11.7)], 'roof_dark', UP)


def campus():
    ob = bpy.data.objects['lm_msgsu']
    building = lib.G()
    count = 0
    for p, along, out, w in bays(ob, 1.8, -.6):
        count += 1
        g = lib.G(ao=True)
        street = out.y > .7
        g.face([(-w+.2, .2, 12.), (w-.2, .2, 12.), (w+.3, -.3, 12.), (-w-.3, -.3, 12.)],
               'stone_light', -UP, shade=.69)
        for z, hz, sw, depth in ((.19, .075, 'stone_light', .03),
                                 (1.137, .165, 'trim', .113), (5.07, .169, 'stone_light', .048),
                                 (8.426, .143, 'stone_light', .048), (11.68, .19, 'trim', .09),
                                 (12.642, .157, 'trim', .364)):
            g.box(-w, w, -depth, .233, z, z+hz, sw, skip=BACK)
        # Originally both window loops landed on the sea side. Give all
        # exposed walls the same rhythm, with an entrance on the street.
        limit = 4 if w > 10 else 1
        for i in range(-limit, limit+1):
            for level, z in enumerate((2.2, 5.6, 9.0)):
                if street and i == 0 and level == 0:
                    continue
                campus_window(g, i*3.2, z, (i*3+level+count) % 7 == 0, level == 0)
        for s in (-1, 1):
            edge = w-.47
            g.box(s*edge-.218, s*edge+.218, -.02, .222, 1.288, 11.91, 'stone_light', skip=SIDES)
        if street:
            portico(g)
        building.merge(g, lambda v: p+along*v.x-out*v.y+UP*v.z)
    assert count == 8
    return dress_mesh(ob, building)
