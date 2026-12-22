"""Measures what place.py made of the map: faults by kind, shop statistics, triangles.

python tools/map/kit3/check_place.py [--source DIR] [--before DIR] [--homes=12,34] [--list]

--before: the K_ map it was made from; then footprints and heights are compared with it as well (a house may be less deep). --homes: buildings that
must not be shops. --list prints every fault with its building and position. Exits 1 on any fault.
Fronts that stand behind another house are counted, not judged: the map had them before.
"""
import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place
from lib import DEPTH, FH, GF
from place import APART, CAY, CELL, CROWN, SAME_NAME, STREET, UNIT, Boxes, Front, Kit, Streets, size
from touch_lib import ROOT, City, Glb

import street_rules

LODS = re.compile(r'P_lod_w(\d)_f(\d)_(tile|flat)(?:_([abdefk]))?(?:_([st]))?')
WALL_PIECE = re.compile(r'P_(deco_(ac|pipe|laundry|flowerbox|lampwall|meter|ivy)|prop_pot_g)')
VIEW, HALF = 240, math.radians(50)          # m, half the angle a frame covers (the camera's 47 and a margin)


class Check:
    def __init__(s, o):
        s.kit, s.o = Kit(), o
        place.KIT = s.kit
        s.city = City(o.source)
        s.name = s.city.name
        s.faults, s.notes = defaultdict(list), Counter()
        s.by, s.loose = defaultdict(list), []
        stand = {id(r) for r in s.city.lods if r is not None}
        for r in s.city.layout['instances']:
            if id(r) in stand:
                continue
            if 'b' in r:
                s.by[r['b']].append((s.name(r), r))
            else:
                s.loose.append((s.name(r), r))
        s.under = place.surfaces(s.city)
        s.roads = street_rules.Roads(s.city.city)
        s.streets = Streets(s.city.city)

    def fault(s, kind, r, text=''):
        s.faults[kind].append(f"b {r.get('b', '-')} at {[round(v, 1) for v in r['p']]} {text}")

    # ---- the files agree
    def files(s):
        old = Glb(ROOT / 'public/map/kit.glb')
        kinds = {n for n, _ in old.nodes()}
        s.old = {n: sum(old.doc['accessors'][p.get('indices', p['attributes']['POSITION'])]['count'] // 3 for p in old.prims(node)) for n, node in old.nodes()}
        for n in s.city.modules:
            if n not in s.kit.tris and n not in kinds:
                s.faults['unknown module'].append(n)
        if s.city.modules != s.city.manifest['modules']:
            s.faults['module lists differ'].append('')
        ident = City.ident
        in_tiles = Counter(ident(r) for t in s.city.tiles.values() for r in t['placements'])
        far = Counter(ident(r) for r in s.city.far['fillers']) + Counter(ident(b['lod']) for b in s.city.far['buildings'] if b['lod'])
        both = in_tiles + far
        layout = Counter(ident(r) for r in s.city.layout['instances'])
        for q in (layout - both, both - layout):
            for k in q:
                s.faults['tiles, far cells and layout differ'].append(str(k)[:120])
        for k, t in s.city.tiles.items():
            for r in t['placements']:
                home = s.city.far['buildings'][r['b']]['tile'] if 'b' in r else s.city.key(r['p'][0], r['p'][2])
                if home != k:
                    s.fault('record in the wrong tile', r, k)

    # ---- the shell of every house
    def shells(s):
        s.fronts, s.solid = [], Boxes()
        before = None
        if s.o.before:
            q = City(s.o.before)
            before = [r and (q.name(r), r) for r in q.lods]
        for b, lod in enumerate(s.city.lods):
            parts = s.by.get(b, [])
            left = [n for n, _ in parts if re.match(r'K_(facade|ground|shop|roof|corner|lod|awning|cumba|balcony|sign_[f2bi]_)', n)]
            if left:
                s.fault('old house part left', parts[0][1], left[0])
            if lod is None:
                roof = next(((n, r) for n, r in parts if n.startswith('P_roof')), None)
                if not roof:
                    continue
                w, f, flat = size(roof[0]), 0, True
                r = dict(roof[1], p=[roof[1]['p'][0], round(roof[1]['p'][1] - GF, 3), roof[1]['p'][2]])
            else:
                m = LODS.fullmatch(s.name(lod))
                if not m:
                    s.fault('wrong stand-in', lod, s.name(lod))
                    continue
                w, f, flat, r = int(m[1]), int(m[2]), m[3] == 'flat', lod
                if before and before[b]:
                    n0, r0 = before[b]
                    if (int(re.search(r'_f(\d)', n0)[1]) != f or abs(size(n0) * r0.get('s', UNIT)[0] - w * lod.get('s', UNIT)[0]) > .01
                            or lod.get('s', UNIT)[2] - r0.get('s', UNIT)[2] > 1e-3 or math.dist(r0['p'], lod['p']) > .01):
                        s.fault('height or footprint changed', lod, n0)
            sx, _, sz = r.get('s', UNIT)
            front = Front(r['p'], r['r'], w * sx, f, b, r.get('d'))
            front.rec, front.parts, front.depth, front.lod = r, parts, sz, lod
            s.solid.add(front.quad(0, front.w, -.02, -sz * DEPTH), front.y - 1.5, front.y + GF + f * FH, b, front)
            s.shell(front, parts, flat)
        for r in s.city.far['fillers']:
            m = LODS.fullmatch(s.name(r))
            if not m:
                s.fault('wrong stand-in', r, s.name(r))
                continue
            sx, _, sz = r.get('s', UNIT)
            front = Front(r['p'], r['r'], int(m[1]) * sx, int(m[2]), None, r.get('d'))
            s.solid.add(front.quad(0, front.w, -.02, -sz * DEPTH), front.y - 1.5, front.y + GF + int(m[2]) * FH, None, front)

    def shell(s, f, parts, flat):
        """Front, flanks, back and roof are there, meet and share one paint."""
        near = lambda r, d=.5: math.hypot(r['p'][0] - f.p[0], r['p'][2] - f.p[2]) < d
        roof = [(n, r) for n, r in parts if n.startswith('P_roof') and near(r)]
        corner = [(n, r) for n, r in parts if n.startswith('P_corner')]
        body = [(n, r) for n, r in parts if n.startswith('P_body') and near(r)]
        if len(roof) != 1 or abs(roof[0][1]['p'][1] - (f.y + GF + f.f * FH)) > .03 or size(roof[0][0]) != f.W:
            s.fault('no roof, or at the wrong height', f.rec)
        elif ('tile' not in roof[0][0] and 'gable' not in roof[0][0]) != flat:
            s.fault('wrong stand-in', f.rec, roof[0][0])
        if len(corner) + len(body) != 1:
            s.fault('no walls behind the front', f.rec)
        elif body and f.f and f'_f{f.f}' not in body[0][0]:
            s.fault('walls of another height', f.rec, body[0][0])
        paint = {r.get('c') for n, r in parts if n.startswith(('P_gr', 'P_sh', 'P_up', 'P_body', 'P_side', 'P_roof', 'P_corner'))} | ({f.lod.get('c')} if f.lod else set())
        if len(paint) != 1:
            s.fault('more than one paint', f.rec, str(paint))
        # the fronts: ground floors that go from end to end, storeys on top
        mine = []
        for n, r in parts:
            if n.startswith('P_up') or n.startswith(('P_gr', 'P_sh')):
                q = Front(r['p'], r['r'], size(n) * r.get('s', UNIT)[0], f.f, f.b, f.d, 'main')
                q.name, q.rec = n, r
                mine.append(q)
        groups = []
        for q in sorted(mine, key=lambda q: q.p[0]):
            g = next((g for g in groups if abs(math.sin(q.a - g[0].a)) < .01 and math.cos(q.a - g[0].a) > 0 and abs(g[0].local(q.o)[1]) < .05 and abs(g[0].local(q.o)[0]) < 16
                      and g[0].name[:4] == q.name[:4] == 'P_sh' and s.adjoin(g, q)), None)
            groups.append([q]) if g is None else g.append(q)
        ups = [g[0] for g in groups if g[0].name.startswith('P_up')]
        grounds = [g for g in groups if not g[0].name.startswith('P_up')]
        if not corner and not any(near(q.rec) for g in grounds for q in g):
            s.fault('no ground floor', f.rec)
        if f.lod:
            m = LODS.fullmatch(s.name(f.lod))
            own = [q.name for q in mine if near(q.rec) and math.cos(q.a - f.a) > .99]
            if (m[4] or 'c') != next((n[-1] for n in own if n.startswith('P_up')), 'k') or bool(m[5]) != any(n.startswith('P_sh') for n in own):
                s.fault('stand-in of another front', f.rec, ' '.join(own))
        for g in grounds:
            q = min(g, key=lambda q: g[0].local(q.o)[0])
            w = sum(k.w for k in g)
            up = next((u for u in ups if math.dist(u.o, q.o) < .05 and abs(u.w - w) < .03), None)
            if f.f and not up:
                s.fault('ground floor without the storeys above', f.rec, g[0].name)
            front = Front(q.p, q.r, w, f.f, f.b, f.d)
            front.up, front.ground, front.rec, front.house = up and up.name, [(k.name, float(q.local(k.o)[0]), k.sx) for k in g], q.rec, f
            front.ground.sort(key=lambda t: t[1])
            s.fronts.append(front)
        if len(ups) > len(grounds):
            s.fault('storeys without a ground floor', f.rec)
        f.is_shop = any(q.name.startswith('P_sh') for q in mine)
        if f.is_shop and f.b in s.o.homes:
            s.fault('shop in a house that must be a home', f.rec)

    @staticmethod
    def adjoin(g, q):
        lo, hi = min(g[0].local(k.o)[0] for k in g), max(g[0].local(k.o)[0] + k.w for k in g)
        x = g[0].local(q.o)[0]
        return abs(x - hi) < .06 or abs(x + q.w - lo) < .06

    # ---- what hangs out over the street
    def hidden(s, f, x0=0, x1=None):
        """Part of the front that has another house right before it."""
        xs = np.arange(x0 + .25, x1 or f.w, .5)
        return sum(any(t[3] != f.b for t in s.solid.hits(f.quad(x - .05, x + .05, .05, .6), f.y + .5, f.y + 3, .02)) for x in xs) / len(xs)

    def projections(s):
        out, trees = Boxes(), Boxes()
        things = [*s.loose, *(q for p in s.by.values() for q in p)]
        for n, r in things:
            x, y, z = r['p']
            k = {'P_prop_tree_a': 'K_tree', 'P_prop_tree_b': 'K_tree_park', 'P_prop_tree_c': 'K_tree_plane'}.get(n)
            if k:
                e, a, b = CROWN[k]
                a, b = a * r.get('s', UNIT)[1], b * r.get('s', UNIT)[1]
                trees.add([(x - e, z - e), (x + e, z - e), (x + e, z + e), (x - e, z + e)], y + a, y + b, n)
                trees.add([(x - .2, z - .2), (x + .2, z - .2), (x + .2, z + .2), (x - .2, z + .2)], y, y + a, n)
            elif n == 'P_prop_lamp':
                trees.add(place.prop_quad(r, (-.2, .2, -.2, .2)), y, y + 4.9, n)
        boxes = []
        for i, f in enumerate(s.fronts):
            f.hidden = s.hidden(f)
            s.notes['fronts behind another house'] += f.hidden > .6
            s.notes['fronts that another house cuts into'] += 0 < f.hidden <= .6
            parts = [(m, x, sx) for m, x, sx in f.ground] + ([(f.up, 0, f.sx)] if f.up else [])
            for m, x, sx in parts:
                for q in f.stands_out(s.kit, m, x, sx):
                    boxes.append((f, m, *q, i))
        s.pieces = defaultdict(list)
        for b, parts in s.by.items():
            for n, r in parts:
                if WALL_PIECE.match(n) or n.startswith('P_bl_'):
                    f = next((f for f in s.of(b) if abs(math.sin(f.a - street_rules.yaw(r))) < .02 and math.cos(f.a - street_rules.yaw(r)) > 0
                              and -.35 < f.local((r['p'][0], r['p'][2]))[0] < f.w + .35 and abs(f.local((r['p'][0], r['p'][2]))[1]) < .5), None)
                    if not f:
                        s.fault('wall piece without a wall', r, n)
                        continue
                    s.pieces[id(f)].append((n, r))
                    lo, hi = s.kit.box[n]
                    k = r.get('s', UNIT)
                    x, o = f.local((r['p'][0], r['p'][2]))
                    boxes.append((f, n, f.quad(x + lo[0] * k[0], x + hi[0] * k[0], .03, o - lo[1]), r['p'][1] + lo[2] * k[1], r['p'][1] + hi[2] * k[1], -1 - len(boxes)))
        for j, (f, m, q, y0, y1, i) in enumerate(boxes):
            out.add(q, y0, y1, j)
        for j, (f, m, q, y0, y1, i) in enumerate(boxes):
            if f.hidden > .15:
                continue
            for t in s.solid.hits(q, y0, y1, .05):
                if t[3] != f.b and street_rules.depth(q, t[0]) < .35:
                    s.notes['cumbas and balconies that meet the wall of an inner corner (less than .35 m in)'] += 1
                elif t[3] != f.b:
                    s.fault('projection in another house', f.rec, f'{m} b {t[3]} {street_rules.depth(q, t[0]):.2f} m')
            for t in trees.hits(q, y0, y1, .05):
                s.fault('projection in a tree or lamp', f.rec, f'{m} {t[3]} {street_rules.depth(q, t[0]):.2f} m')
            for t in out.hits(q, y0, y1, .05):
                k = boxes[t[3]]
                if t[3] > j and k[5] != i and k[0].hidden <= .15:
                    s.fault('projections in each other', f.rec, f'{m} {k[1]} {street_rules.depth(q, t[0]):.2f} m')
            if f.y + 8 > y0 and min(s.roads.gap(*p, f.y) for p in q[2:]) < -.05:
                g = s.under.at(*np.mean(q[2:], 0), f.y, 2.5)
                if y0 - (f.y if g is None else g) < 4.5:
                    s.fault('low projection over the carriageway', f.rec, m)

    def of(s, b):
        if not hasattr(s, 'by_b'):
            s.by_b = defaultdict(list)
            for f in s.fronts:
                s.by_b[f.b].append(f)
        return s.by_b[b]

    def openings(s):
        """Loose pieces on the walls hang on wall."""
        for f in s.fronts:
            for n, r in s.pieces[id(f)]:
                if n.startswith('P_bl'):
                    continue
                lo, hi = s.kit.box[n]
                k, x, z = r.get('s', UNIT), f.local((r['p'][0], r['p'][2]))[0], r['p'][1] - f.y
                a, b, c, d = x + lo[0] * k[0], x + hi[0] * k[0], z + lo[2] * k[1], z + hi[2] * k[1]
                if 'flowerbox' in n:           # stands on a sill: only its own window behind it
                    d = c + .02
                open_, far = 0, 0
                for m, x0, sx in [*f.ground, *([(f.up, 0, f.sx)] if f.up else [])]:
                    h = s.kit.shape[m]
                    i0, i1 = (int(round(((q - x0) / sx - h.x0) / CELL)) for q in (a, b))
                    j0, j1 = (int(round((q - h.z0) / CELL)) for q in (max(c, 0), d))
                    part = slice(max(i0, 0), max(i1, 0)), slice(max(j0, 0), max(j1, 0))
                    inside = np.nan_to_num(h.out[part], nan=0)
                    if m.startswith('P_up') and j0 < 0 or not inside.size:
                        inside_hole = 0
                    else:
                        inside_hole = (h.hole[part] & ~np.isnan(h.out[part])).sum()
                    open_ += inside_hole
                    far = max(far, float((inside > .28).sum()) if inside.size else 0)
                if open_ > 6:
                    s.fault('wall piece over a window or door', r, f'{n} {open_} cells')
                if far > 6:
                    s.fault('wall piece on a cumba, balcony or awning', r, n)

    # ---- the pavement
    def props(s):
        zones, taken = Boxes(), Boxes()
        for f in s.fronts:
            if f.hidden > .15:
                continue
            for m, x, sx in f.ground:
                if m.startswith('P_sh'):
                    zones.add(f.quad(x + .1, x + size(m) * sx - .1, 0, .8), f.y - 1, f.y + 2, m)
                else:
                    for a, _ in s.kit.doors[m]:
                        zones.add(f.quad(x + (a - .5) * sx, x + (a + .5) * sx, 0, 1), f.y - 1, f.y + 2, m)
        small = re.compile(r'P_prop_(pot_[a-f]|planter|bucket|bin|crate|stool|teatable|chairs|board|tup|bench|scooter|bollard)|K_(cat|pot|crate|stool|trash)')
        for n, r in [*s.loose, *(q for p in s.by.values() for q in p)]:
            if not small.match(n):
                continue
            box = s.prop_box(n)
            q = place.prop_quad(r, box)
            y0, y1 = r['p'][1] + .05, r['p'][1] + box[4]
            if next(zones.hits(q, y0, y1, .05), None):
                s.fault('prop before a door or shop', r, n)
            if any(True for _ in s.solid.hits(q, y0, y1, .1)):
                s.fault('prop in a wall', r, n)
            for t in taken.hits(q, y0, y1, .1):
                if not n.startswith('K_cat') and not t[3].startswith('K_cat'):
                    s.fault('props in each other', r, f'{n} {t[3]}')
            taken.add(q, y0, y1, n)

    def prop_box(s, n):
        return s.kit.prop_box(n) if n in s.kit.box else place.box_of(n)

    # ---- fronts on the ground
    def ground(s):
        for f in s.fronts:
            if f.hidden > .15:
                continue
            for m, x, sx in f.ground:
                if m.startswith('P_gr'):
                    for a, z in s.kit.doors[m]:
                        g = place.level(f, s.under, x + a * sx)
                        if g - z > .35:
                            best = min(max(place.level(f, s.under, a * f.sx) - z for a, z in s.kit.doors[k]) for k in s.kit.of(f'P_gr_w{f.W}_'))
                            if best > .35:
                                s.notes['fronts the ground buries: no variant has a door high enough'] += 1
                            else:
                                s.fault('door below the pavement', f.rec, f'{m} {g - z:.2f}')
                        elif z - g > 1.05:
                            if min(max(z - q if q - z < .35 else 9 for a, z in s.kit.doors[k] for q in [place.level(f, s.under, a * f.sx)]) for k in s.kit.of(f'P_gr_w{f.W}_')) > 1.0:
                                s.notes['fronts high above a slope: no variant has a door low enough'] += 1
                                continue
                            s.fault('door hangs above the pavement', f.rec, f'{m} {z - g:.2f}')
                else:
                    g = [place.level(f, s.under, x + size(m) * sx * k) for k in (.2, .5, .8)]
                    if max(g) > .5 or min(g) < -.9:
                        s.fault('shop off the pavement', f.rec, f'{m} {min(g):.2f}..{max(g):.2f}')

    # ---- trades
    def trades(s):
        places, units = {}, []
        for p in s.city.city['places']:
            if p.get('front') and p['front']['kind'] != 'shed':
                f = next((f for f in s.fronts if math.dist(f.p, p['front']['o']) < .5), None)
                if f:
                    places[id(f)] = p
                elif p['kind'] == 'shop':
                    s.notes['shop places without a kit front (kiosks of their own)'] += 1
        for f in s.fronts:
            p = places.get(id(f))
            boards = [(n[5:], f.local((r['p'][0], r['p'][2]))[0]) for n, r in s.by[f.b] if n.startswith('P_fa_') and abs(f.local((r['p'][0], r['p'][2]))[1]) < .4]
            shops = [(m, x, sx) for m, x, sx in f.ground if m.startswith('P_sh')]
            if p and (p['kind'] == 'shop') != bool(shops):
                s.fault('place on the wrong kind of front', f.rec, p['name']['tr'])
            if p and shops and any(re.fullmatch(r'P_sh_w\d_(\w+)_[ab]', m)[1] != place.place_trade(p) for m, _, _ in shops):
                s.fault('place in a shop of another trade', f.rec, f"{p['name']['tr']} {shops[0][0]}")
            if p and not shops:
                d = p['front']['door']
                if min(abs(x + a * sx - d) for m, x, sx in f.ground for a, _ in s.kit.doors[m]) > .15:
                    s.fault('home place without a door at its door', f.rec, p['name']['tr'])
            for m, x, sx in shops:
                t, w = re.fullmatch(r'P_sh_w\d_(\w+)_[ab]', m)[1], size(m) * sx
                name = [n for n, q in boards if x < q < x + w]
                at = f.at(x + w / 2)
                units.append((f, t, name[0] if name else None, at, s.streets.of(at, f.n, f.y)[1], bool(p)))
                if any(s.kit.trade_of[n] != t for n in name) or len(name) > 1:
                    s.fault('board of another trade', f.rec, f'{t} {name}')
                bl = [n for n, r in s.pieces[id(f)] if n.startswith('P_bl') and x - .1 < f.local((r['p'][0], r['p'][2]))[0] < x + w]
                s.notes['blades'] += len(bl)
                if any(n != f'P_bl_{t}' for n in bl) or len(bl) > 1:
                    s.fault('blade of another trade', f.rec, f'{t} {bl}')
                if not p and not name:
                    s.notes['shops without a name board'] += 1
                    s.notes['shops without any sign'] += not bl
        from scipy.spatial import cKDTree
        P = np.array([u[3] for u in units])
        for i, j in sorted(cKDTree(P).query_pairs(SAME_NAME)):
            a, b, d = units[i], units[j], math.dist(P[i], P[j])
            if a[5] and b[5]:
                continue
            if a[1] == b[1] and d < (STREET if a[4] == b[4] else APART):
                s.fault('same trade too close', a[0].rec, f'{a[1]} {d:.0f} m')
            if a[2] and a[2] == b[2]:
                s.fault('same name too close', a[0].rec, f'{a[2]} {d:.0f} m')
        s.units, s.count = units, Counter(u[1] for u in units)
        if s.count['cay'] > CAY * len(units):
            s.faults['too many tea houses'].append(f"{s.count['cay']} of {len(units)}")

    # ---- looks
    def variety(s):
        spots = Boxes()
        for i, f in enumerate(s.fronts):
            spots.add(f.quad(-.6, f.w + .6, .3, -.3), f.y - 8, f.y + 8, i)
        for i, f in enumerate(s.fronts):
            for t in spots.hits(f.quad(-.6, f.w + .6, .3, -.3), f.y - 8, f.y + 8, .02):
                q = s.fronts[t[3]]
                if t[3] > i and f.n @ q.n > .3 and max(f.hidden, q.hidden) <= .15:
                    s.notes['neighbours with the same storeys'] += f.up == q.up and f.up is not None
                    s.notes['neighbours with the same paint'] += f.rec.get('c') == q.rec.get('c') and f.b != q.b

    # ---- triangles
    def triangles(s):
        cls = lambda n: re.match(r'P_[a-z]+|K_', n)[0] if re.match(r'P_[a-z]+|K_', n) else 'other'
        total, places_ = Counter(), Counter()
        rows = []
        stand = [b['lod'] for b in s.city.far['buildings']]
        of = {n: s.kit.tris.get(n, s.old.get(n, 0)) for n in s.city.modules}
        far = {n: s.kit.tris.get(n + '~', of[n]) for n in s.city.modules}
        for n, r in [*s.loose, *(q for p in s.by.values() for q in p)]:
            total[cls(n)] += of[n]
            places_[cls(n)] += 1
            if LODS.fullmatch(n):
                continue
            if 'b' in r and stand[r['b']]:
                x, z = s.city.far['buildings'][r['b']]['c']
                near, mid = 60, VIEW
            else:
                (x, _, z), near, mid = r['p'], 80, VIEW if n + '~' in s.kit.tris else 80
            rows.append((x, z, of[n], far[n], near, mid))
        lods = np.array([(r['p'][0], r['p'][2], of[s.name(r)]) for r in [*s.city.far['fillers'], *filter(None, stand)]], float)
        T = np.array(rows, float)
        print('\ntriangles placed, by class:', ', '.join(f'{k} {v / 1e6:.2f} M ({places_[k]})' for k, v in total.most_common()))
        print('view             frame: near    mid    far    sum     all round (M)')
        worst = 0
        for v in json.loads((Path(place.__file__).parent / 'views.json').read_text()):
            x, z, h = v['car']
            out = []
            for cone in (True, False):
                def seen(q):
                    d = q[:, :2] - [x, z]
                    dist = np.hypot(*d.T)
                    # heading: forward is (sin h, cos h); a house beside the camera still reaches into the frame
                    side = np.abs((np.arctan2(d[:, 0], d[:, 1]) - h + math.pi) % (2 * math.pi) - math.pi)
                    return dist, (side < HALF) | (dist < 12) if cone else np.ones(len(q), bool)
                dist, ok = seen(T)
                near, mid = ok & (dist < T[:, 4]), ok & (dist >= T[:, 4]) & (dist < T[:, 5])
                dl, okl = seen(lods)
                out.append((T[near, 2].sum(), T[mid, 3].sum(), lods[okl & (dl > VIEW), 2].sum()))
            a, b = out
            worst = max(worst, sum(a))
            print(f"{v['name']:20} {a[0] / 1e6:6.2f} {a[1] / 1e6:6.2f} {a[2] / 1e6:6.2f} {sum(a) / 1e6:6.2f}   {sum(b) / 1e6:6.2f}")
        if worst > 3e6:
            s.faults['more than 3 M triangles in a frame'].append(f'{worst / 1e6:.2f} M')

    def run(s):
        s.files()
        s.shells()
        s.projections()
        s.openings()
        s.props()
        s.ground()
        s.trades()
        s.variety()
        s.triangles()
        by = defaultdict(Counter)
        for u in s.units:
            by[u[0].d][u[1]] += 1
        print(f'\n{len(s.fronts)} fronts, {len(s.units)} shops')
        for d, c in by.items():
            print(f'  {d:8} {sum(c.values()):4}:', ' '.join(f'{k} {v}' for k, v in c.most_common()))
        print('\nnotes')
        for k, v in s.notes.most_common():
            print(f'{v:6} {k}')
        print('\nfaults' if s.faults else '\nno faults')
        for k, v in sorted(s.faults.items(), key=lambda q: -len(q[1])):
            print(f'{len(v):6} {k}')
            for t in v if s.o.list else v[:3]:
                print('         ', t)
        return not s.faults


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--source', type=Path, default=ROOT / 'public/map/besiktas')
    ap.add_argument('--before', type=Path)
    ap.add_argument('--homes', type=lambda t: {int(b) for b in t.split(',') if b}, default=set())
    ap.add_argument('--list', action='store_true')
    sys.exit(0 if Check(ap.parse_args()).run() else 1)


if __name__ == '__main__':
    main()
