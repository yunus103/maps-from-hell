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


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'public/map/besiktas'
sys.path.insert(0, str(ROOT/'assets/raw/map/kit'))
sys.path.insert(0, str(Path(__file__).parent))
from kit_modules import GROUND_LAYOUT
from kit_modules2 import LAY2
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
        'K_pot_fig': .425, 'K_pot_box': .47, 'K_pot_snake': .20}
FIXED = {'K_trash': .45, 'K_lamp_street': .17, 'K_scooter': 1., 'K_planter': .87,
         'K_crate': .4, 'K_steps_3': .82, 'K_cat': .23, 'K_tree': .65,
         'K_stool': .19, 'K_simit_cart': .86, 'K_chairs': .74, 'K_aframe': .39}


def space_pots(layout, supports, meshes):
    """Separate overlapping clusters along their own frontage, on pavement only."""
    fronts, grid = defaultdict(list), defaultdict(list)
    pots, moves = [], {}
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
                door = next(item[1] for item in plan if item[0] == 'door')
                fronts[rec['b']].append((rec, width, door))
        radius = POTS.get(name)
        if radius and 'b' in rec:
            pots.append((rec, radius))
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
        owners = fronts[lot]
        if not owners:
            continue
        owner, width, door = min(owners, key=lambda t: abs(local(p, t[0])[1] - .45))
        x, out = local(p, owner)
        sx, _, sz = owner.get('s', (1, 1, 1))
        if not (.1 < x < width and .1 < out*sz < 1.05):
            continue
        h, _, kind = surface(meshes, p)
        if kind != 'city_sidewalk' or landing(p, supports.get(lot, ())) > h:
            continue
        ix, iz = math.floor(p[0]/5), math.floor(p[2]/5)
        near = []
        for i in range(ix-1, ix+2):
            for j in range(iz-1, iz+2):
                for other, r in grid[i, j]:
                    q = moves.get(key(other), other['p'])
                    if other is not rec and math.hypot(q[0]-p[0], q[2]-p[2]) < 3.2:
                        near.append((q[0], q[2], r+radius+.018))

        def clear(q, u, v):
            return (v >= radius+.095 and abs(u-door*sx) > .48+radius and
                    radius+.055 < u < width*sx-radius-.055 and
                    all(math.hypot(q[0]-a, q[2]-b) >= d for a, b, d in near))

        if clear(p, x*sx, out*sz):
            continue
        # Keep the initial position whenever the only alternative would
        # block a doorway, cross a curb, or move to a neighbouring lot.
        choices = []
        for j in range(-11, 12):
            for v in (radius+.145, radius+.305, min(.89, radius+.53), .89):
                u = x*sx + j*.12
                q = offset(owner, u, v)
                if clear(q, u, v):
                    choices.append(((j*.12)**2 + 1.6*(out*sz-v)**2, q))
        for _, q in sorted(choices):
            y, _, kind = surface(meshes, q)
            if kind == 'city_sidewalk' and abs(y-h) < .45 and landing(q, supports.get(lot, ())) <= y:
                moves[key(rec)] = q
                break
    return moves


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


def bench_grade(rec, meshes, center, normal):
    """Fit a plane to the four feet across triangulated changes of grade."""
    heights = [surface(meshes, offset(rec, u, v))[0]
               for u in (-.75, .75) for v in (-.28, .25)]
    if max(abs(h-center) for h in heights) > .32:
        return center, normal
    a, b, c, d = heights
    right = (c+d-a-b)/3
    front = (b+d-a-c)/1.06
    # Avoid tilting a whole seat over the edge of a step.
    if math.hypot(right, front) > .26:
        return center, normal
    r = rec['r']
    yaw = Quaternion((r[3], 0, r[1], 0)).normalized()
    y = sum(heights)/4 + .015*front
    return y, yaw @ Vector((-right, 1, -front)).normalized()


def corrections(layout):
    modules = layout['modules']
    meshes = list(ground_meshes())
    assert set(SURFACES[:4]) <= {a[0] for a in meshes}, 'Open the matching dressed Blender scene'
    supports = defaultdict(list)
    for rec in layout['instances']:
        name = modules[rec['m']]
        if 'b' in rec and name in ('K_steps_3', 'K_shop_w8_lokanta', 'K_shop_w6_cayocagi', 'K_shop_w4_tea'):
            supports[rec['b']].append((name, rec))
    moves = space_pots(layout, supports, meshes)
    moves.update(shore_moves(layout, meshes))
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
            y, up = bench_grade(dict(rec, p=p), meshes, y, up)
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
        long_piece = rail or name == 'K_bench'
        new_y = round(y, 3) if p != rec['p'] or abs(p[1]-y) > (.004 if long_piece else .018) else p[1]
        r = rec['r']
        # Align small pieces on continuous grades, never cant a tree or lamp.
        # Reconstruct from yaw so a second bake cannot accumulate rotations.
        if (not name.startswith(UPRIGHT) and .968 <= up.y < .9996) or (long_piece and .968 <= up.y < .999995):
            yaw = Quaternion((r[3], 0, r[1], 0)).normalized()
            q = Vector((0, 1, 0)).rotation_difference(up) @ yaw
            r = [round(v, 5) + 0.0 for v in (q.x, q.y, q.z, q.w)]
            assert abs(math.hypot(*r) - 1) < .00002, (name, p, r)
            if max(abs(a-b) for a, b in zip(r, rec['r'])) < .00002:
                r = rec['r']
        if new_y == p[1] and r == rec['r'] and p == rec['p']:
            continue
        changes[key(rec)] = ([p[0], new_y, p[2]], r)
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
    original = [key(p) for p in layout['instances']]
    for _ in range(5):
        changes = corrections(layout)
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
