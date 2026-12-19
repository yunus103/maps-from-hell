"""Street-facing masonry and planting for the Istanbul block cores."""
from collections import defaultdict
import json
from math import ceil, floor
from pathlib import Path
from random import Random
import re

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import kit_lib as lib
from kit_modules import GROUND_LAYOUT
from kit_modules2 import LAY2
from quayside import dress_mesh

UP = Vector((0, 0, 1))


def ihlamurdere_bend():
    """Replace the folded inner ribbon at the junction with two paved levels.

    The five curb segments are shared with the road. Keep their exact rim
    vertices, and close the abrupt change in level against the corner house.
    """
    ob = bpy.data.objects['city_sidewalk']
    me = ob.data

    def point(face, corner):
        p = me.vertices[me.polygons[face].vertices[corner]].co.copy()
        assert -37 < p.x < -34 and 244 < p.y < 249 and 7 < p.z < 8.2, p
        return p

    edge = [point(33478, 3)] + [point(i, 2) for i in range(33478, 33483)]
    top, toe = point(33203, 0), point(33215, 1)
    g = lib.G()

    def pave(a, b, c):
        pts = [a, b, c]
        if (b-a).cross(c-a).z < 0:
            pts.reverse()
        uvs = [lib.tile_uv('paver', (p.x+37)/3, (p.y-244.8)/3.5) for p in pts]
        g._push([tuple(p) for p in pts], uvs, [g._col(p, 1.) for p in pts], 0, False)

    for j in range(3):
        pave(edge[j], edge[j+1], top)
    a, b = edge[3], top
    low_a, low_b = a.copy(), b.copy()
    low_a.z, low_b.z = edge[4].z, toe.z
    pave(low_a, edge[4], low_b)
    pave(edge[4], edge[5], toe)
    pave(edge[4], toe, low_b)
    g.face([edge[4], low_a, a], 'stone', (-1, 0, 0))
    g.face([low_a, low_b, b-.074*UP, a-.074*UP], 'stone', (0, -1, 0), shade=.86)
    g.face([a-.074*UP, b-.074*UP, b, a], 'stone_light', (0, -1, 0))
    return dress_mesh(ob, g, lambda f: 33202 <= f.index <= 33215)


def entrances(layout, sills):
    doors = []
    for rec in layout['instances']:
        name = layout['modules'][rec['m']]
        match = re.match(r'K_(ground|shop)_(?:corner_)?w([468])_', name)
        if not match:
            continue
        width = int(match[2])
        if match[1] == 'shop':
            openings = [width-.95]
        else:
            plan = LAY2.get(name.split('_')[-1], GROUND_LAYOUT)[width]
            openings = [item[1] for item in plan if item[0] == 'door']
            openings.extend(item[2]-.51 for item in plan if item[0] == 'shop')
        x, z, y = rec['p']
        _, s, _, c = rec['r']
        across = Vector((1-2*s*s, 2*c*s, 0)).normalized()
        out = across.cross(UP)
        for u in openings:
            pos = Vector((x, -y, z)) + across * (u*rec.get('s', (1, 1, 1))[0])
            if (match[1] == 'ground' and 'b' in rec and u == openings[0]
                    and not name.endswith('_d') and rec.get('s', (1, 1, 1))[2] >= .15):
                sills[len(doors)] = rec
            doors.append((pos, across, out))
    tree = KDTree(len(doors))
    for i, d in enumerate(doors):
        tree.insert(d[0], i)
    tree.balance()
    return tree, doors


def passage(a, b, door):
    """Clip an edge to the corridor from the door sill to the pavement."""
    p, right, out = door
    lo, hi = 0., 1.
    for axis, lower, upper in ((right, -.77, .77), (out, -.12, 2.2), (UP, -.62, .62)):
        u = (a-p).dot(axis)
        span = (b-a).dot(axis)
        if abs(span) < .00001:
            if not lower < u < upper:
                return None
            continue
        s, t = (lower-u)/span, (upper-u)/span
        lo, hi = max(lo, min(s, t)), min(hi, max(s, t))
        if lo >= hi:
            return None
    depth = max((a.lerp(b, k)-p).dot(out) for k in (lo, hi))
    return lo, hi, depth


def stoop(g, door, depth):
    p, right, out = door
    d = max(.28, depth+.052)
    step = lib.G()
    step.box(-.777, .777, -d, .02, -1.1, .061, 'stone', skip=('back', 'bottom', 'top'))
    step.box(-.791, .791, -d-.012, .02, .061, .136, 'stone_light', skip=('back', 'bottom'))
    g.merge(step, lambda v: p+right*v.x-out*v.y+UP*v.z)


def hillside_steps(g, layout, doors, sills, crossings):
    """Taper each flight to the available pavement between sill and curb."""
    existing = defaultdict(list)
    fixed = []
    radii = {'K_chairs': .83, 'K_scooter': .91, 'K_lamp_street': .16, 'K_trash': .45,
             'K_tea_table': .52, 'K_tree': .52, 'K_elecbox': .53, 'K_tup_cart': .62}
    for rec in layout['instances']:
        name = layout['modules'][rec['m']]
        x, y, z = rec['p']
        if name == 'K_steps_3':
            existing[rec.get('b')].append(Vector((x, -z, y)))
        if name.startswith(tuple(radii)):
            radius = next(r for prefix, r in radii.items() if name.startswith(prefix))
            fixed.append((Vector((x, -z, y)), radius))
    walk = bpy.data.objects['city_sidewalk']
    court = bpy.data.objects['city_courtyards']
    built = 0
    for i, rec in sills.items():
        p, right, out = doors[i]
        if i in crossings or any((p-q).xy.length < 1. for q in existing[rec['b']]):
            continue
        sx, _, sz = rec.get('s', (1, 1, 1))
        half = min(.692, .73*sx)
        start = .42*sz

        def drop(x, depth):
            origin = p + x*right + depth*out + UP*1.6
            hit, pt, n, _ = walk.ray_cast(origin, -UP, distance=3.1)
            if not hit or n.z < .75:
                return None
            found, deck, _, _ = court.ray_cast(origin, -UP, distance=3.1)
            return p.z - max(pt.z, deck.z if found else pt.z)

        h = drop(0, start+.08)
        if h is None and start < .48:
            h = drop(0, .56)  # recessed frontage behind a short courtyard lip
        if h is None or h < .2 or h > 1.3:
            continue
        count = max(1, round((h+.15)/.191)-1)
        nearby = [(abs((q-p).dot(right)), (q-p).dot(out), r) for q, r in fixed
                  if (q-p).xy.length_squared < 12]
        for run in (.284, .256, .22, .19, .163):
            depth = start + count*run
            if any(x < half+r and -r < d < depth+r for x, d, r in nearby):
                continue
            ends = [drop(u, depth+.05) for u in (-half, 0, half)]
            if None not in ends and max(abs(v-h) for v in ends) < .34:
                break
        else:
            continue
        # Each nosing is a separate pale stone band. Side cheeks extend
        # below the lower end of the crossfall, without buried back faces.
        flight = lib.G()
        rise = (ends[1]+.15)/(count+1)
        bottom = -max(h, *ends)-.26
        for j in range(count):
            top = .15 - rise*(j+1)
            front = start + run*(j+1)
            back = start + run*j if j else -.018
            flight.box(-half, half, -front, -back, bottom, top-.052, 'stone',
                       skip=('top', 'back', 'bottom'), shade=.91)
            flight.box(-half-.009, half+.009, -front-.012, -back, top-.052, top,
                       'stone_light', skip=('bottom', 'back'))
        g.merge(flight, lambda v: p+right*v.x-out*v.y+UP*v.z)
        built += 1
    print('Hillside stairs', built, flush=True)


def runs(parts):
    """Drop isolated slivers between two adjacent entrances, never a curved join."""
    links = defaultdict(set)
    for j, (a, b, *_) in enumerate(parts):
        for v in (a, b):
            if v is not None:
                links[v].add(j)
    seen = set()
    for j in range(len(parts)):
        if j in seen:
            continue
        stack, run = [j], []
        while stack:
            ix = stack.pop()
            if ix in seen:
                continue
            seen.add(ix)
            run.append(ix)
            for v in parts[ix][:2]:
                if v is not None:
                    stack.extend(links[v] - seen)
        if sum((parts[k][2][0]-parts[k][3][0]).length for k in run) < .61:
            continue
        for k in sorted(run):
            a, b, *args = parts[k]
            yield (*args, a is None or len(links[a]) == 1, b is None or len(links[b]) == 1)


def building_hulls():
    points, faces = [], []
    for ob in bpy.data.collections['COL'].all_objects:
        if not ob.name.startswith('COL_bld_'):
            continue
        assert ob.matrix_world.is_identity
        start = len(points)
        points.extend(v.co.copy() for v in ob.data.vertices)
        faces.extend([start+k for k in p.vertices] for p in ob.data.polygons)
    return BVHTree.FromPolygons(points, faces)


def sidewalk_views():
    points = {}
    for v in bpy.data.objects['city_sidewalk'].data.vertices:
        points[tuple(round(a) for a in v.co)] = v.co + 1.72*UP
    tree = KDTree(len(points))
    for i, p in enumerate(points.values()):
        tree.insert(p, i)
    tree.balance()
    return tree


def exposed_edges(me):
    """Find green panels seen from the street. Keep terraces and plazas intact."""
    blocks, views = building_hulls(), sidewalk_views()
    enclosed = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [p.vertices[:] for p in me.polygons])
    uv = me.uv_layers.active.data

    def covered(p):
        return blocks.ray_cast(p+40*UP, -UP, 40)[0] is not None

    def visible(p, n):
        if covered(p):
            return False
        for eye, _, distance in views.find_n(p, 38):
            if distance > 18:
                break
            d = eye-p
            if d.dot(n) <= .025 or blocks.ray_cast(p, d, distance)[0] is not None:
                continue
            if enclosed.ray_cast(p, d, distance)[0] is None:
                return True
        return False

    edges, visible_ends, hidden = {}, set(), set()
    for f in me.polygons:
        if len(f.vertices) != 4 or abs(f.normal.z) > .001:
            continue
        u, v = uv[f.loop_start].uv
        if floor(u*lib.AW/lib.CW) + 16*floor(v*lib.AH/lib.CH) != lib.SW['plant_dark'][0]:
            continue
        a, b, c, d = (me.vertices[i].co for i in f.vertices)
        if abs(d.z-a.z-.9) > .001 or abs(c.z-b.z-.9) > .001:
            continue
        assert me.polygons[f.index-1].vertices[-1] == f.vertices[0]
        n = f.normal.copy()
        count = max(1, ceil((b-a).length/.82))
        ends = f.vertices[:2]
        seen = any(visible(a.lerp(b, (i+.5)/count)+.075*n, n) for i in range(count))
        edges[f.index] = (ends, n, seen)
        if seen:
            visible_ends.update(ends)
        elif (b-a).length < 4 and all(covered(a.lerp(b, j/count)+1.1*UP+r*n)
                                      for j in range(count+1) for r in (-.26, 0, .26)):
            # Solid buildings surround both faces above the full hedge.
            hidden.update((f.index-1, f.index))
    active = {i: (ends, n) for i, (ends, n, seen) in edges.items()
              if seen or (i not in hidden and visible_ends.intersection(ends))}
    return active, hidden


def flower_spray(g, rng, root, n, tangent):
    """Small coloured florets and broad leaves growing over the limestone lip."""
    sw = rng.choice(('flower_red', 'flower_pink', 'flower_yel', 'white'))
    for k in (-1, 1):
        tip = root + tangent*(k*.23) + n*.17 - UP*rng.uniform(.13, .28)
        g.face([root-.12*UP, tip, root+.05*UP], 'plant', n, shade=.92)
    for j in (-1, 0, 1):
        p = root + tangent*(j*.108) + n*(.14-.04*abs(j)) + UP*rng.uniform(.015, .115)
        left, right = p-.083*tangent, p+.083*tangent
        middle = p+.064*n
        g.face([left, p+.084*UP, right, middle], sw, n+.6*UP, shade=1.08)
        g.face([left, middle, right, p-.077*UP], sw, n, shade=.76)


def garden_geometry(layout):
    ob = bpy.data.objects['city_courtyards']
    me = ob.data
    active, remove = exposed_edges(me)
    print('Buried courtyard faces', len(remove), 'planted panels', len(active), flush=True)
    joints = defaultdict(list)
    for ends, normal in active.values():
        for v in ends:
            joints[v].append(normal)
    # Shared bevels turn around the lot, including tiny curved corner lots.
    profiles = {}
    for k, ns in joints.items():
        p = me.vertices[k].co - UP
        n = sum(ns, Vector()).normalized()
        n /= max(.76, n.dot(ns[0]))
        def edge(out, height):
            return p + n*out + UP*height
        profiles[k] = (edge(0, -1.35), edge(0, .107), edge(0, .461),
                       edge(.048, .483), edge(.048, .552), edge(-.005, .592),
                       edge(-.49, .592), edge(-.49, -1.35))
    sills = {}
    positions, doors = entrances(layout, sills)
    steps = defaultdict(float)
    parts = []
    g = lib.G()
    for i, ((a, b), n) in active.items():
        remove.update((i-1, i))
        p, q = me.vertices[a].co-UP, me.vertices[b].co-UP
        length = (q-p).length
        sections = [(0., 1.)]
        for _, k, _ in positions.find_range((p+q)*.5, length*.5+2.6):
            # At acute corners the back of a bed can protrude into a
            # doorway even when the front lip is outside its threshold.
            clips = [hit for r in (0, .5, 1)
                     if (hit := passage(p.lerp(profiles[a][6]-.592*UP, r),
                                        q.lerp(profiles[b][6]-.592*UP, r), doors[k]))]
            if not clips:
                continue
            start, end, depth = min(c[0] for c in clips), max(c[1] for c in clips), max(c[2] for c in clips)
            steps[k] = max(steps[k], depth)
            keep = []
            for left, right in sections:
                if start >= right or end <= left:
                    keep.append((left, right))
                    continue
                if (start-left)*length > .1:
                    keep.append((left, start))
                if (right-end)*length > .1:
                    keep.append((end, right))
            sections = keep
        for left, right in sections:
            pa, pb = ([u.lerp(v, t) for u, v in zip(profiles[a], profiles[b])] for t in (left, right))
            parts.append((a if left == 0 else None, b if right == 1 else None, pa, pb, n, i, a, b))
    for args in runs(parts):
        planting(g, *args)
    for k, depth in sorted(steps.items()):
        stoop(g, doors[k], depth)
    hillside_steps(g, layout, doors, sills, steps)
    print('Garden thresholds', len(steps), flush=True)
    return g, remove


def courtyard_gardens():
    layout = json.loads((Path(__file__).resolve().parents[2]/'public/map/besiktas/city_layout.json').read_bytes())
    g, remove = garden_geometry(layout)
    return dress_mesh(bpy.data.objects['city_courtyards'], g, lambda face: face.index in remove)


def planting(g, pa, pb, n, i, a, b, left, right):
    rng = Random(i)
    for j, (sw, shade, normal) in enumerate((
            ('stone', .73, n), ('stone_light', .95, n), ('stone', .67, n),
            ('stone_light', 1., n), ('trim', .98, n+UP), ('stone_light', .87, UP),
            ('stone', .82, -n))):
        g.face([pa[j], pb[j], pb[j+1], pa[j+1]], sw, normal, (-.3, .9), shade)
    for cap, profile, direction in ((left, pa, -1), (right, pb, 1)):
        if cap:
            g.face(profile, 'stone_light', (pb[0]-pa[0])*direction)
    # The stone follows the old collision boundary. Recess the plants
    # into the bed, keeping windows and shop signs above it clear.
    tangent = (pb[5]-pa[5]).normalized()
    length = (pb[5]-pa[5]).length
    count = max(1, ceil(length/.67))
    last = None
    for t in range(count+1):
        lip = pa[5].lerp(pb[5], t/count)
        back = pa[6].lerp(pb[6], t/count)
        r = Random(a if t == 0 else b) if t in (0, count) else rng
        height = r.uniform(.287, .506)
        row = (lip.lerp(back, .19),
               lip.lerp(back, .025)+UP*(height*.58),
               lip.lerp(back, .428)+UP*height,
               lip.lerp(back, .9)+UP*(height*.73), back)
        if (t == 0 and left) or (t == count and right):
            g.face(row, 'plant_dark', tangent*(-1 if t == 0 else 1))
        if last:
            for j, (sw, normal, shade) in enumerate((
                    ('plant_dark', n, .75), ('plant_dark', n+UP, rng.uniform(.99, 1.16)),
                    ('plant', UP, rng.uniform(.79, 1.)), ('plant_dark', -n, .77))):
                g.face([last[j], row[j], row[j+1], last[j+1]], sw, normal, (-1, 3), shade)
            if length/count > .4 and rng.random() < .32:
                flower_spray(g, rng, last[1].lerp(row[1], .5), n, tangent)
        last = row
