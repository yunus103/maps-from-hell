"""Seat street props on the actual pavement in the exported Istanbul layout.

Run after the city export, with the matching dressed scene. Writes only
changed JSON files, under the destination specified after --. No blend save.

blender -b assets/raw/map/besiktas/besiktas_dressed.blend --python-exit-code 1 \
    -P tools/map/ground_contacts.py -- C:/staging/besiktas
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import sys

import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'public/map/besiktas'
sys.path.insert(0, str(ROOT/'assets/raw/map/kit'))
sys.path.insert(0, str(Path(__file__).parent))
from kit_modules import GROUND_LAYOUT
from kit_modules2 import LAY2
from courtyard_gardens import garden_geometry, ihlamurdere_bend
from quayside import rebuild_quay
SURFACES = ('city_road', 'city_sidewalk', 'city_land', 'city_courtyards', 'city_stairs',
            'city_piers', 'lm_iskele_head', 'lm_kabatas_iskele_head', 'lm_karakoy_iskele_head',
            'lm_kabatas_iskele_pier', 'lm_karakoy_iskele_pier', 'lm_karakoy_fascia',
            'lm_stadium_apron', 'lm_mosque_avlu', 'lm_barbaros_plinth')
# Roof planters, bridge furniture and the pier deck take precedence over
# terrain only for pieces already on the elevated structure.
DECKS = ('lm_galata_koprusu', 'lm_galataport', 'lm_msgsu')
RESTING = ('K_stool', 'K_tea_table', 'K_cat_', 'K_crate_', 'K_bucket_flowers',
           'K_trash', 'K_bench', 'K_aframe_', 'K_pot_', 'K_chairs_plastic',
           'K_freezer', 'K_elecbox', 'K_simit_cart', 'K_tup_cart', 'K_planter',
           'K_sacks', 'K_tea_counter', 'K_lamp_street', 'K_tree',
           'K_scooter_', 'K_kamyonet_', 'K_engine_block', 'K_tyre_stack', 'K_jerrycans',
           'K_oil_drum', 'K_pallet', 'K_container_', 'K_fence_chain_',
           'K_fisherman', 'K_bait_bucket', 'K_quay_rail')
UPRIGHT = ('K_tree', 'K_lamp_street', 'K_tea_counter', 'K_simit_cart', 'K_tup_cart',
           'K_elecbox', 'K_freezer', 'K_pot_lemon', 'K_pot_fig', 'K_fisherman', 'K_quay_rail')


def local(p, owner):
    """Placement-relative horizontal point (right, out from the facade)."""
    dx = p[0] - owner['p'][0]
    dz = p[2] - owner['p'][2]
    _, y, _, w = owner['r']
    c, s = 1 - 2*y*y, 2*y*w
    sx, _, sz = owner.get('s', (1, 1, 1))
    return (dx*c-dz*s)/sx, (dx*s+dz*c)/sz


def offset(owner, dx, dz):
    x, y, z = owner['p']
    _, b, _, w = owner['r']
    norm = math.hypot(b, w)
    b, w = b/norm, w/norm
    c, s = 1 - 2*b*b, 2*b*w
    return [round(x+dx*c+dz*s, 3), y, round(z-dx*s+dz*c, 3)]


def landing(p, supports):
    # The kit is instanced, so the city's baked pavement doesn't contain
    # these support surfaces. Mirrors p_steps and city_ground._named_shop.
    top = -math.inf
    for kind, owner in supports:
        x, out = local(p, owner)
        y = owner['p'][1]
        if kind == 'K_steps_3':
            if abs(x) <= .65 and 0 <= out < .96:
                rise = .16 * owner.get('s', (1, 1, 1))[1]
                top = max(top, y + (3 - int(out / .32)) * rise)
        else:
            w = int(kind.split('_')[2][1:])
            end = w - (1.33 if w == 8 else 1.62)
            if .13 <= x <= end+.035 and 0 <= out <= 1.63:
                top = max(top, y+.006)
            elif end+.06 <= x <= w-.22 and 0 <= out <= 1.13:
                top = max(top, y - (.01 if out <= .65 else .22))
    return top


def ground_meshes():
    for name in SURFACES + DECKS + ('city_quay_wall',):
        ob = bpy.data.objects.get(name)
        if not ob:
            continue
        # These city meshes are authored in world space.
        assert ob.matrix_world.is_identity, name
        lo, hi = ob.bound_box[0], ob.bound_box[6]
        yield name, ob, lo[0], lo[1], hi[0], hi[1]


def surface(meshes, p):
    x, y, z = p
    origin = Vector((x, -z, 300))
    down = Vector((0, 0, -1))
    height, normal, kind = -math.inf, None, None
    for name, ob, x0, y0, x1, y1 in meshes:
        if not (x0 <= x <= x1 and y0 <= -z <= y1):
            continue
        hit, point, n, _ = ob.ray_cast(origin, down)
        if not hit or n.z < .7 or point.z <= height:
            continue
        if name in DECKS and point.z > y + .15:
            continue
        height, normal, kind = point.z, Vector((n.x, n.z, -n.y)), name
    return height, normal, kind


def key(rec):
    return rec['m'], *rec['p'], *rec['r'], rec.get('b')


# Horizontal clearance for the vessel itself, excluding leaves and shadows.
POTS = {'K_bucket_flowers': .2, 'K_pot_a': .17, 'K_pot_b': .16,
        'K_pot_teneke_a': .185, 'K_pot_teneke_b': .185, 'K_pot_lemon': .35,
        'K_pot_fig': .475, 'K_pot_box': .47, 'K_pot_snake': .20}
FIXED = {'K_trash': .45, 'K_lamp_street': .17, 'K_scooter': 1., 'K_planter': .87,
         'K_crate': .4, 'K_steps_3': .82, 'K_cat': .23, 'K_tree': .65,
         'K_stool': .19, 'K_simit_cart': .86, 'K_chairs': .74, 'K_aframe': .39}


def garden_clear(garden, rec, p, radius, name):
    """The added planters and thresholds are absent from the source pavement.
    Test the foot and rim, including both ends of a long metal flower box.
    """
    x, y, z = p
    def clear(x, z):
        return garden.ray_cast((x, -z, y+1.6), (0, 0, -1), 1.55)[0] is None
    if not clear(x, z):
        return False
    if name == 'K_pot_box':
        at = dict(rec, p=p)
        for i in range(-5, 6):
            for dz in (-.02, .105, .25):
                a, _, b = offset(at, i*.102, dz)
                if not clear(a, b):
                    return False
        return True
    for i in range(24):
        angle = i*math.pi/12
        for r in (radius+.032, radius*.86, radius*.56):
            if not clear(x+r*math.cos(angle), z+r*math.sin(angle)):
                return False
    return True


def space_pots(layout, supports, meshes, garden):
    """Separate overlapping clusters along their own frontage, on pavement only."""
    fronts, grid, vessels = defaultdict(list), defaultdict(list), defaultdict(list)
    pots, moves, alignments = [], {}, {}
    cart = None
    for rec in layout['instances']:
        name = layout['modules'][rec['m']]
        if rec.get('b') == 1781 and name == 'K_shop_w8_lokanta':
            cart = rec
        if name.startswith('K_ground_') and 'b' in rec:
            match = re.search(r'_w(\d+)_', name)
            if match and rec.get('s', (1, 1, 1))[2] >= .15:
                width = int(match[1])
                plan = LAY2.get(name.split('_')[-1], GROUND_LAYOUT)[width]
                doors = [(item[1], .48) for item in plan if item[0] == 'door']
                doors += [(item[2]-.51, .41) for item in plan if item[0] == 'shop']
                fronts[rec['b']].append((rec, width, doors))
        elif name.startswith('K_shop_w') and name.endswith('_n') and 'b' in rec:
            # Named destinations use the display and door in kit_modules.shop.
            width = int(name.split('_')[2][1:])
            fronts[rec['b']].append((rec, width, [(width-.95, .58)]))
        radius = POTS.get(name)
        if name.startswith('K_cat_') and 'b' in rec:
            radius = .28 if name == 'K_cat_loaf' else .19
        if radius and 'b' in rec:
            pots.append((rec, radius))
            if name in POTS:
                vessels[rec['b']].append((rec, radius))
        elif not radius:
            radius = next((r for k, r in FIXED.items() if name.startswith(k)), None)
        if radius:
            x, _, z = rec['p']
            grid[math.floor(x/5), math.floor(z/5)].append((rec, radius))
    # Keep the promenade planter on the same curb, clear of the cart wheel.
    if cart:
        for p in layout['instances']:
            if layout['modules'][p['m']] != 'K_planter':
                continue
            x, out = local(p['p'], cart)
            if 5 < x < 6.3 and 1.5 < out < 2.8:
                target = offset(cart, -1.85, out * cart.get('s', (1, 1, 1))[2])
                if surface(meshes, target)[2] == 'city_sidewalk':
                    moves[key(p)] = target
    for rec, radius in sorted(pots, key=lambda item: -item[1]):
        p, lot = rec['p'], rec['b']
        name = layout['modules'][rec['m']]
        owners = fronts[lot]
        if not owners:
            continue
        owner, width, doors = min(owners, key=lambda t: abs(local(p, t[0])[1] - .45))
        x, out = local(p, owner)
        sx, _, sz = owner.get('s', (1, 1, 1))
        blocked = not garden_clear(garden, rec, p, radius, name)
        if name.startswith('K_cat_') and not blocked:
            continue
        # Several sloping lots have their entire plant cluster on the
        # same step. Permit a move onto the adjacent pavement in that case.
        for other, size in vessels[lot]:
            if other is rec:
                continue
            q = moves.get(key(other), other['p'])
            if abs(p[1]-q[1]) < .3 and math.hypot(p[0]-q[0], p[2]-q[2]) < size+radius-.025:
                blocked = True
                break
        if not blocked and not (.1 < x < width and .1 < out*sz < 1.05):
            continue
        if len(doors) > 1 and abs(x-doors[1][0])*sx < radius+doors[1][1]:
            blocked = True
        h, _, kind = surface(meshes, p)
        if blocked:
            h = p[1]
        elif kind != 'city_sidewalk' or landing(p, supports.get(lot, ())) > h:
            continue
        ix, iz = math.floor(p[0]/5), math.floor(p[2]/5)
        near = []
        def obstacle(q, size):
            a, b = local(q, owner)
            near.append((a*sx, b*sz, size+.025))

        for i in range(ix-1, ix+2):
            for j in range(iz-1, iz+2):
                for other, r in grid[i, j]:
                    q = moves.get(key(other), other['p'])
                    if other is rec or math.hypot(q[0]-p[0], q[2]-p[2]) >= 5:
                        continue
                    if layout['modules'][other['m']] == 'K_pot_box':
                        other_box = dict(other, p=q, r=alignments.get(key(other), other['r']))
                        for dx in (-.43, -.26, -.087, .087, .26, .43):
                            obstacle(offset(other_box, dx, .12), .15)
                    else:
                        obstacle(q, r)

        def clear(u, v, aligned=False):
            box = aligned and name == 'K_pot_box'
            if not (radius+.055 < u < width*sx-radius-.055 and
                    all(abs(u-d*sx) > half+radius for d, half in doors)):
                return False
            if box:
                # Against a wall the footprint is a rectangle. A circle
                # both wastes space by the wall and misses the corners.
                return v >= .1 and all(math.hypot(max(abs(a-u)-.5, 0), max(abs(b-v-.12)-.12, 0)) >= d
                                        for a, b, d in near)
            return v >= radius+.095 and all(math.hypot(u-a, v-b) >= d+radius for a, b, d in near)

        parallel = abs(sum(a*b for a, b in zip(rec['r'], owner['r']))) > .994
        if not blocked and clear(x*sx, out*sz, aligned=parallel):
            continue
        # Keep the initial position whenever the only alternative would
        # block a doorway, cross a curb, or move to a neighbouring lot.
        choices = []
        reach = 52 if blocked else 13
        depths = (radius+.145, radius+.305, min(.89, radius+.53), .89, 1.07, 1.25)
        if blocked:
            depths += (1.39, 1.56, 1.73, 1.91, 2.08)
        if name == 'K_pot_box':
            # Origin is at the back of the box, 24 cm deep by 1 m long.
            depths += (.115, .23, .36)
        # Keep relocated long boxes parallel to the wall rather than
        # leaving a random short end poking out into the walkway.
        placed = dict(rec, r=owner['r']) if name == 'K_pot_box' else rec
        positions = [x*sx + j*.12 for j in range(-reach, reach+1)]
        # On narrow shop fronts the strip between the two passages may
        # be only a few centimetres wider than a flower bucket.
        if len(doors) == 2:
            (a, left), (b, right) = sorted(doors)
            positions.append(((a+b)*sx+left-right)/2)
        for u in positions:
            for v in depths:
                if clear(u, v, aligned=True):
                    choices.append(((u-x*sx)**2 + 1.6*(out*sz-v)**2, offset(owner, u, v)))
        for _, q in sorted(choices):
            y, _, kind = surface(meshes, q)
            if kind != 'city_sidewalk' and not (blocked and kind in ('city_land', 'city_courtyards')):
                continue
            if abs(y-h) >= .45 or landing(q, supports.get(lot, ())) > y:
                continue
            if not garden_clear(garden, placed, (q[0], y, q[2]), radius, name):
                continue
            # Do not solve a crowded entrance by hanging a pot over the curb.
            base = dict(owner, p=q)
            if any(surface(meshes, offset(base, dx, radius+.14))[2] == 'city_road'
                   for dx in (-radius*.5, 0, radius*.5)):
                continue
            if name == 'K_pot_fig' and any(abs(surface(meshes, offset(base, dx, dz))[0]-y) > .07
                                           for dx, dz in ((-.42, 0), (.42, 0), (0, .42), (0, -.42))):
                continue
            if placed is not rec:
                alignments[key(rec)] = placed['r']
            moves[key(rec)] = q
            break
    # Three short shop fronts have no room left in the normal grid. Set
    # the long boxes by the adjoining windows, clear of the parked scooters,
    # tree grate and shop doors. Offsets are metres from the front-left.
    exceptions = {
        202: ('K_ground_w4_pink_e', {'K_pot_box': [(.535, 1.1)], 'K_pot_fig': [(1.17, .54)]}),
        1491: ('K_ground_w4_lilac_e', {'K_pot_lemon': [(.07, .485)], 'K_pot_fig': [(1.02, .618)],
                                      'K_pot_box': [(-1.007, .275), (5.085, .275)]}),
        1791: ('K_ground_w4_mint_c', {'K_pot_box': [(2.392, .279)],
                                      'K_pot_fig': [(.74, 1.265), (1.365, .49)]}),
    }
    for lot, (facade, plan) in exceptions.items():
        owner, = [p for p, _, _ in fronts[lot] if layout['modules'][p['m']] == facade]
        for name, points in plan.items():
            pieces = [p for p, _ in vessels[lot] if layout['modules'][p['m']] == name]
            for rec, (x, out) in zip(pieces, points, strict=True):
                target = offset(owner, x, out)
                assert surface(meshes, target)[2] != 'city_road', (lot, name)
                moves[key(rec)] = target
                if name == 'K_pot_box':
                    alignments[key(rec)] = owner['r']
    return moves, alignments


def shore_moves(layout, meshes):
    """Keep the university plaza clear and put the fishing pair on the timber deck."""
    moves = {}
    plaza = []
    hidden = []
    building = bpy.data.objects['lm_msgsu']
    for rec in layout['instances']:
        name = layout['modules'][rec['m']]
        x, y, z = rec['p']
        # The Beşiktaş fishing pier is 32.3 m long. Two sockets from the
        # longer prototype are at 40 m. Slide them together to metre 26.
        if name == 'K_fisherman' and 313 < x < 314 and -11 < z < -10:
            k = 14 / math.hypot(12, 30)
            target = [round(x-12*k, 3), y, round(z-30*k, 3)]
            assert surface(meshes, target)[2] == 'city_piers'
            moves[key(rec)] = target
        if name == 'K_bait_bucket' and 306 < x < 315 and -26 < z < -9:
            # Leave room for boots. The old sockets were 25 cm from
            # their centres and the gear was also part of the body mesh.
            t, side = (27, 1.13) if x > 310 and z < -19 else (25, -1.13)
            target = pier_position(t, side, y)
            assert surface(meshes, target)[2] == 'city_piers'
            if target != rec['p']:
                moves[key(rec)] = target
        # This pair stands on the very edge of the bridge embankment.
        if name in ('K_fisherman', 'K_bait_bucket') and -1110 < x < -1107 and 1041 < z < 1044:
            target = [round(x-.61, 3), y, round(z-.34, 3)]
            probe = offset(dict(rec, p=target), 0, -.55) if name == 'K_fisherman' else target
            if surface(meshes, probe)[2] == 'city_sidewalk' and surface(meshes, (
                    offset(rec, 0, -.55) if name == 'K_fisherman' else rec['p']))[2] != 'city_sidewalk':
                moves[key(rec)] = target
        if -602 < x < -499 and 506 < z < 573:
            hit, pt, _, _ = building.ray_cast((x, -z, 300), (0, 0, -1))
            if name in ('K_tree', 'K_bench', 'K_lamp_street') and hit and pt.z > y+2:
                hidden.append((name, rec))
            else:
                plaza.append((x, z))
    # Continue the two rows of shade trees and keep a clear approach to
    # the portico. Test the entire crown against the roof projection.
    for name, rec in sorted(hidden, key=lambda pair: pair[0] != 'K_tree'):
        x, y, z = rec['p']
        radius = 3.75 if name == 'K_tree' else 1.5
        choices = []
        for a in range(-586, -514, 2):
            for b in range(528, 562, 2):
                if min(math.hypot(a-u, b-v) for u, v in plaza) < radius+1.45:
                    continue
                if (a+552)*.507 + (b-541.5)*.862 < radius+.75:
                    continue
                choices.append((math.hypot(a-x, b-z), a, b))
        for _, a, b in sorted(choices):
            target = [a, y, b]
            if surface(meshes, target)[2] not in ('city_land', 'city_courtyards'):
                continue
            if any(building.ray_cast((a+u*radius, -b+v*radius, 300), (0, 0, -1))[0]
                   for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                continue
            moves[key(rec)] = target
            plaza.append((a, b))
            break
        else:
            raise ValueError(('No room on the university plaza', name, rec))
    return moves


def pier_position(t, side, y):
    scale = 1/math.hypot(12, 30)
    return [round(300 + (12*t+30*side)*scale, 3), y, round(-48 + (30*t-12*side)*scale, 3)]


def berth(rec):
    # Two berths on each side of the stem, clear of the T-head. The
    # original sockets at metres 34 and 44 cut the deck and missed it.
    x, y, z = rec['p']
    if not (295 < x < 325 and -44 < z < -8):
        return None
    t = ((x-300)*12 + (z+48)*30)/math.hypot(12, 30)
    side = 1 if (x-300)*30 > (z+48)*12 else -1
    t = 12 if t < 16 or t > 40 else 21.8
    angle = -math.atan2(30, 12) + (math.pi if side == 1 else 0)
    r = [0., round(math.sin(angle/2), 5), 0., round(math.cos(angle/2), 5)]
    return pier_position(t, side*4.55, y), r


def rail_grade(rec, meshes, end):
    """Sample both posts and the joint to the next rail. Span tiny masonry seams."""
    length = 4*rec.get('s', (1, 1, 1))[0]
    heights = []
    for dx in ([0] if end else [0, .5*length, length]):
        h = max(surface(meshes, offset(rec, dx+u, v))[0] for u, v in (
            (0, 0), (0, -.055), (0, .055), (-.058, 0), (.058, 0)))
        heights.append(h)
    if not all(map(math.isfinite, heights)):
        return None
    if end:
        return heights[0], Vector((0, 1, 0))
    start, mid, finish = heights
    slope = max(-.18, min(.18, (finish-start)/length))
    r = rec['r']
    yaw = Quaternion((r[3], 0, r[1], 0)).normalized()
    up = yaw @ Vector((-slope, 1, 0)).normalized()
    return (start+mid-.5*length*slope)*.5, up


def support_grade(rec, meshes, center, normal, left, right, rear=0., front=0.):
    """Fit the grade at the actual feet, wheels or posts, in local metres."""
    heights = [surface(meshes, offset(rec, u, v))[0]
               for u in (left, right) for v in (rear, front)]
    if max(abs(h-center) for h in heights) > max(.32, .135*(right-left)):
        return center, normal
    a, b, c, d = heights
    du = (c+d-a-b)/(2*(right-left))
    dv = (b+d-a-c)/(2*(front-rear)) if front != rear else 0.
    if math.hypot(du, dv) > .26:
        return center, normal
    r = rec['r']
    yaw = Quaternion((r[3], 0, r[1], 0)).normalized()
    y = sum(heights)/4 - .5*((right+left)*du+(front+rear)*dv)
    return y, yaw @ Vector((-du, 1, -dv)).normalized()


def corrections(layout, garden):
    modules = layout['modules']
    meshes = list(ground_meshes())
    assert set(SURFACES[:4]) <= {a[0] for a in meshes}, 'Open the matching dressed Blender scene'
    supports = defaultdict(list)
    for rec in layout['instances']:
        name = modules[rec['m']]
        if 'b' in rec and name in ('K_steps_3', 'K_shop_w8_lokanta', 'K_shop_w6_cayocagi', 'K_shop_w4_tea'):
            supports[rec['b']].append((name, rec))
    moves, alignments = space_pots(layout, supports, meshes, garden)
    moves.update(shore_moves(layout, meshes))
    # Park on the flat return of the corner house, clear of the grade break.
    for rec in layout['instances']:
        if modules[rec['m']] == 'K_scooter_blue' and rec['p'][::2] == [-36.795, -246.697]:
            front, = [p for p in layout['instances'] if p.get('b') == 1313
                      and modules[p['m']] == 'K_ground_corner_w6_lilac']
            moves[key(rec)] = offset(front, -1.3, -2.2)
            yaw = Quaternion((0, 1, 0), 2*math.atan2(front['r'][1], front['r'][3])+math.pi/2)
            alignments[key(rec)] = [0., round(yaw.y, 5), 0., round(yaw.w, 5)]
    changes, stats = {}, Counter()
    for rec in layout['instances']:
        name = modules[rec['m']]
        if name == 'K_boat_moored':
            target = berth(rec)
            if target and target != (rec['p'], rec['r']):
                changes[key(rec)] = target
                stats['berth'] += 1
            continue
        if not name.startswith(RESTING) or name in ('K_pot_hanging', 'K_tree_plane'):
            continue
        p = moves.get(key(rec), rec['p'])
        # The angler's origin is at the rail, feet are 55 cm inland.
        probe = offset(dict(rec, p=p), 0, -.55) if name == 'K_fisherman' else p
        rail = name.startswith('K_quay_rail')
        if rail:
            result = rail_grade(rec, meshes, name.endswith('_end'))
            if result is None:
                continue
            y, up = result
            kind = 'rail'
        else:
            y, up, kind = surface(meshes, probe)
        if up is None:
            stats['missing floor'] += 1
            continue
        if name == 'K_bench' and kind == 'city_land':
            y, up = support_grade(dict(rec, p=p), meshes, y, up, -.75, .75, -.28, .25)
        elif name.startswith('K_scooter_'):
            parked = dict(rec, p=p, r=alignments.get(key(rec), rec['r']))
            y, up = support_grade(parked, meshes, y, up, -.62, .62)
            y += .022  # the parked model's tyre extends 3 cm below its origin
        elif name.startswith('K_kamyonet_'):
            y, up = support_grade(rec, meshes, y, up, -1.65, 1.6, -.82, .82)
        elif name.startswith('K_container_'):
            y, up = support_grade(rec, meshes, y, up, -3.03, 3.03, -1.22, 1.22)
        elif name.startswith('K_fence_chain_'):
            y, up = support_grade(rec, meshes, y, up, 0, 4*rec.get('s', (1, 1, 1))[0])
        step = landing(p, supports.get(rec.get('b'), ()))
        if step > y:
            y, up, kind = step, Vector((0, 1, 0)), 'landing'
        # Preserve the intentional skyline of trees enclosed inside blocks.
        # The inner infill is sometimes many floors below the street above.
        if kind == 'city_courtyards' and abs(y-p[1]) > 1.25:
            stats['deep courtyard'] += 1
            continue
        if abs(y-p[1]) > 2.5 or (name == 'K_pot_box' and p[1]-y > .8):
            stats['outside ground band'] += 1
            print('Preserved outside ground band', name, p, kind, round(y, 3))
            continue
        # A flower box has a 5 cm metal shoe below its origin.
        if name == 'K_pot_box':
            y += .045
        long_piece = rail or name.startswith(('K_bench', 'K_scooter_', 'K_kamyonet_', 'K_container_', 'K_fence_chain_'))
        new_y = round(y, 3) if p != rec['p'] or abs(p[1]-y) > (.004 if long_piece else .018) else p[1]
        r = alignments.get(key(rec), rec['r'])
        # Align small pieces on continuous grades, never cant a tree or lamp.
        # Reconstruct from yaw so a second bake cannot accumulate rotations.
        if (not name.startswith(UPRIGHT) and .968 <= up.y < .9996) or (long_piece and .968 <= up.y < .999995):
            yaw = Quaternion((r[3], 0, r[1], 0)).normalized()
            q = Vector((0, 1, 0)).rotation_difference(up) @ yaw
            r = [round(v, 5) + 0.0 for v in (q.x, q.y, q.z, q.w)]
            assert abs(math.hypot(*r) - 1) < .00002, (name, p, r)
            if max(abs(a-b) for a, b in zip(r, rec['r'])) < .00002:
                r = rec['r']
        final = [p[0], new_y, p[2]]
        if final == rec['p'] and r == rec['r']:
            continue
        changes[key(rec)] = (final, r)
        stats['spacing'] += int(p != rec['p'])
        stats[kind] += 1
        stats['height'] += int(new_y != p[1])
        stats['tilt'] += int(r != rec['r'])
    print('Contacts', dict(stats), flush=True)
    return changes


def apply(records, changes):
    updated = Counter()
    for rec in records:
        k = key(rec)
        if k in changes:
            rec['p'], rec['r'] = changes[k]
            updated[k] += 1
    return updated


def main(source, dest):
    layout = json.loads((source/'city_layout.json').read_bytes())
    tiles = source/'tiles'
    manifest = json.loads((tiles/'manifest.json').read_bytes())
    assert manifest['modules'] == layout['modules']
    rebuild_quay()
    ihlamurdere_bend()
    detail, _ = garden_geometry(layout)
    garden = BVHTree.FromPolygons(detail.v, detail.f)
    original = [key(p) for p in layout['instances']]
    for _ in range(5):
        changes = corrections(layout, garden)
        if not changes:
            break
        apply(layout['instances'], changes)
    else:
        raise ValueError('Ground contacts failed to converge')
    changes = {k: (p['p'], p['r']) for k, p in zip(original, layout['instances']) if k != key(p)}
    expected = Counter(k for k in original if k in changes)
    actual = Counter()
    output = {}
    if expected:
        output['city_layout.json'] = layout
    for tile in manifest['tiles']:
        path = 'tiles/' + tile['key'] + '.json'
        data = json.loads((source/path).read_bytes())
        count = apply(data['placements'], changes)
        if count:
            for p in data['placements']:
                if 'b' not in p:
                    cell = tuple(math.floor(p['p'][i]/manifest['size']) for i in (0, 2))
                    assert cell == (tile['ix'], tile['iz']), (p, tile['key'])
            output[path] = data
            actual.update(count)
    assert actual == expected, 'Streamed and monolithic placements disagree'
    for path, data in output.items():
        target = dest/path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(json.dumps(data, separators=(',', ':'), ensure_ascii=False).encode('utf-8'))
    print('Adjusted', sum(actual.values()), 'placements in', len(output), 'files')


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('dest', type=Path)
    args.add_argument('--source', default=SOURCE, type=Path)
    opts = args.parse_args(sys.argv[sys.argv.index('--')+1:])
    main(opts.source, opts.dest)
