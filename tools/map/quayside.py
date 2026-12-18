"""Make the Karaköy seawall a solid coping, shared by export and prop placement."""
from collections import defaultdict
from math import ceil, hypot

import bmesh
import bpy
from mathutils import Vector

import kit_lib as lib


def dress_mesh(ob, detail, remove=None):
    """Preserve the source's UVs, shading, slots and corner colour data."""
    assert ob.matrix_world.is_identity
    lib.MAT.update({m.name: m for m in ob.data.materials})
    me = lib.to_mesh(detail, ob.name + '_detail')
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if remove:
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if remove(f)], context='FACES')
    bm.from_mesh(me)
    bm.to_mesh(ob.data)
    bm.free()
    bpy.data.meshes.remove(me)
    ob.data.update()
    return ob


def fishing_pier():
    """Rebuild only the timber T pier on Çırağan. The ferry deck stays intact."""
    ob = bpy.data.objects['city_piers']
    length = hypot(12, 30)
    deck = lib.G()
    for start, end, half, count in ((0, length-2, 2., ceil((length-2)/.31)),
                                    (length-2, length+2, 9., 14)):
        deck.box(start, end, -half, half, -.22, .137, 'wood_dark', skip=('bottom',))
        for i in range(count):
            a = start+(end-start)*i/count+.006
            b = start+(end-start)*(i+1)/count-.006
            runs = 1 if half == 2 else 5
            for j in range(runs):
                y0 = -half+2*half*j/runs+.007
                y1 = -half+2*half*(j+1)/runs-.007
                light = (.77, .93, .81, .87, .76, .91, .84)[(i*3+j*5) % 7]
                deck.face([(a, y0, .15), (b, y0, .15), (b, y1, .15), (a, y1, .15)],
                          'wood_light', (0, 0, 1), (-.4, .32), light)
        for sign in (-1, 1):
            y = sign*half
            deck.box(start, end, y-.053, y+.053, -.105, .182, 'wood_mid', skip=('bottom',))
            deck.box(start, end, y-.06, y+.06, .119, .157, 'cream', skip=('bottom', 'top'))
    # A timber apron along the seaward end, and cross-braced piles under the deck.
    deck.box(length+1.95, length+2.055, -9, 9, -.18, .186, 'wood_mid')
    for y in (-8.35, -4.3, 0., 4.3, 8.35):
        deck.box(length-1.96, length+1.96, y-.155, y+.155, -.49, -.213,
                 'wood_dark', skip=('top',))
        for x in (length-1.61, length+1.61):
            deck.cyl(x, y, -2.4, -.47, .197, 7, 'wood_dark', caps=False)
    for x in (1., 5., 9., 13., 17., 21., 25., 29.):
        deck.box(x-.14, x+.14, -2.06, 2.06, -.48, -.214, 'wood_mid', skip=('top',))
        for side in (-1, 1):
            deck.cyl(x, 1.72*side, -2.4, -.47, .198, 7, 'wood_dark', caps=False)
    for x, y in ([(length+1.68, side*8.56) for side in (-1, 1)] +
                 [(x, side*1.72) for side in (-1, 1) for x in (8.6, 15.4, 18.4, 25.2)]):
        deck.cyl(x, y, .14, .22, .187, 8, 'metal')
        deck.cyl(x, y, .219, .44, .10, 8, 'metal', r1=.118, caps=False)
        deck.cyl(x, y, .44, .507, .154, 8, 'oxblood')
    world = lib.G()
    world.merge(deck, lambda v: Vector((300+(12*v.x+30*v.y)/length, 48+(12*v.y-30*v.x)/length, v.z)))
    return dress_mesh(ob, world, lambda f: f.calc_center_median().x > 285)


def rebuild_quay():
    ob = bpy.data.objects['lm_karakoy_fascia']
    src = ob.data
    assert ob.matrix_world.is_identity
    # The old fascia is a single vertical face. Its top uses a smoothed
    # terrain estimate, sometimes a metre above the paving on the land side.
    # Follow the existing low quay. Rise with the two bridge approaches only.
    spans, normals = [], defaultdict(list)
    for face in src.polygons:
        assert len(face.vertices) == 4 and abs(face.normal.z) < .01
        a, b = sorted(face.vertices, key=lambda i: -src.vertices[i].co.z)[:2]
        spans.append((a, b, face.normal.copy()))
        for k in (a, b):
            normals[k].append(face.normal.copy())
    profile = {}
    for k, ns in normals.items():
        p = src.vertices[k].co
        n = sum(ns, Vector()).normalized()
        n /= max(.70, n.dot(ns[0]))
        # The western foot curves into the deck earlier than the eastern one.
        entry = 882 if p.x < -1048 else 898
        t = max(0, min(1, (-p.y-entry)/12)) if p.x < -1025 else 0
        h = .29 + (p.z + .105 - .29)*t
        def point(inset, z):
            return (p.x - n.x*inset, p.y - n.y*inset, z)
        profile[k] = (point(-.022, .095), point(-.022, h-.08),
                      point(-.082, h-.08), point(-.082, h-.032),
                      point(-.045, h), point(.58+.57*t, h),
                      point(.58+.57*t, .095))
    g = lib.G()
    for i, j, n in spans:
        a, b = profile[i], profile[j]
        for r, (color, shade, normal) in enumerate((
                ('stone', .84, n), ('stone', .63, (0, 0, -1)),
                ('stone_light', .9, n), ('stone_light', 1., n),
                ('stone_light', .94, (0, 0, 1)), ('stone', .85, -n))):
            g.face([a[r], b[r], b[r+1], a[r+1]], color, normal, (-1, 4), shade)
    lib.MAT.update({m.name: m for m in src.materials})
    ob.data = lib.to_mesh(g, 'quay_coping')
    bpy.context.view_layer.update()
    return ob
