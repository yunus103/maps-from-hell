"""Touch pass: house walls.
- Side window sills that came out through the wall covering of that side, or through the front of a neighbour standing at
  an angle (planks in mid-air): that house's upper floors are narrowed by a few centimetres.
- Plain back walls that a road looks at: dressed with a flat copy of the house's own front, as the map already does for
  side walls.
- Washing lines in front of a shop's name go.
"""
import math
import re
from collections import defaultdict, namedtuple

import numpy as np
from scipy.spatial import cKDTree

DEEP = 10.  # m, every house module at z scale 1; on the map 3-22 m
FLAT = .04  # z scale of a front used as a wall covering
SILL = .15
PROUD = .17  # m a covering stands off its wall, as the map's own do: hides that wall's plain windows and their sills
SEEN = .45  # how much of a view a bare back has to fill, summed over road points 8 m apart
House = namedtuple('House', 'rec o x z w deep y top name')


def axes(rec):
    a = 2 * math.atan2(rec['r'][1], rec['r'][3])
    return np.array([math.cos(a), -math.sin(a)]), np.array([math.sin(a), math.cos(a)])


def houses(city):
    """Upper floors in the layout: [House], full ones and flat wall coverings apart."""
    full, flat = [], []
    for rec in city.layout['instances']:
        m = re.match(r'K_(?:facade|corner)_w(\d+)_f(\d)', city.name(rec))
        if m:
            s = rec.get('s', [1, 1, 1])
            h = House(rec, np.array([rec['p'][0], rec['p'][2]]), *axes(rec), int(m[1]) * s[0], DEEP * s[2], rec['p'][1],
                      rec['p'][1] + 3.6 + 3.2 * int(m[2]), city.name(rec))
            (flat if s[2] < .1 else full).append(h)
    return full, flat


def sills(city, full, flat):
    fronts = full + flat
    mid = np.array([h.o + h.x * h.w / 2 - h.z * h.deep / 2 for h in fronts])
    tree, change = cKDTree(mid), {}
    for i, h in enumerate(full):
        cut = [0., 0.]
        for j in tree.query_ball_point(mid[i], 24):
            n = fronts[j]
            if j == i or not n.y < h.y + 4.6 < n.top:
                continue
            for side in (0, 1):
                wall = h.o + h.x * h.w * side - h.z * np.arange(.6, h.deep - .4, .4)[:, None]
                tip = wall + h.x * (SILL if side else -SILL)
                out, along = (tip - n.o) @ n.z, (tip - n.o) @ n.x
                hit = ((wall - n.o) @ n.z <= .02) & (out > .005) & (along > 0) & (along < n.w)
                if hit.any():
                    cut[side] = max(cut[side], out[hit].max() + .02)
        if any(cut) and not city.landmark(mid[i]):
            rec, s = dict(h.rec), h.rec.get('s', [1, 1, 1])
            o = h.o + h.x * cut[0]
            rec['p'] = [round(float(o[0]), 3), rec['p'][1], round(float(o[1]), 3)]
            rec['s'] = [round(s[0] * (1 - sum(cut) / h.w), 4), *s[1:]]
            change[city.ident(h.rec)] = rec
    return city.edit(lambda rec, _: change.get(city.ident(rec)))


def roads(city):
    out = []
    for e in city.city['edges']:
        p = np.array(e['pts'], float)[:, [0, 2]]
        for a, b in zip(p[:-1], p[1:]):
            n = max(1, int(np.hypot(*(b - a)) // 8))
            out += [a + (b - a) * k / n for k in range(n)]
    return np.array(out)


def backs(city, full, flat, stats):
    o, x, z, w, deep = (np.array([getattr(h, k) for h in full]) for k in ('o', 'x', 'z', 'w', 'deep'))
    mid = o + x * w[:, None] / 2 - z * deep[:, None] / 2
    tree, road = cKDTree(mid), roads(city)
    road_tree = cKDTree(road)
    covered = cKDTree(np.array([h.o + h.x * h.w / 2 for h in flat]))

    def clear(p, q, own):
        near = np.array([i for i in tree.query_ball_point((p + q) / 2, np.hypot(*(q - p)) / 2 + 13) if i != own])
        if not len(near):
            return True
        a = np.stack([((p - o[near]) * x[near]).sum(1), ((p - o[near]) * z[near]).sum(1)], 1)
        d = np.stack([((q - p) * x[near]).sum(1), ((q - p) * z[near]).sum(1)], 1)
        d[np.abs(d) < 1e-9] = 1e-9
        t1, t2 = (np.stack([np.full(len(near), .1), .1 - deep[near]], 1) - a) / d, (np.stack([w[near] - .1, np.full(len(near), -.1)], 1) - a) / d
        return not (np.maximum(np.minimum(t1, t2).max(1), 0) < np.minimum(np.maximum(t1, t2).min(1), .985)).any()

    for i, h in enumerate(full):
        a, b = h.o - h.z * h.deep, h.o - h.z * h.deep + h.x * h.w
        m = (a + b) / 2
        if city.landmark(a, b, PROUD) or any(np.abs((flat[k].o - m) @ h.z) < .8 and flat[k].z @ h.z < -.95 for k in covered.query_ball_point(m, 5)):
            continue
        score = 0
        for k in road_tree.query_ball_point(m, 45):
            q = road[k] - m
            d = np.hypot(*q)
            cos = -(q @ h.z) / max(d, 1e-6)
            if cos > .3 and score < SEEN:
                score += sum(clear(road[k], a + (b - a) * f - h.z * .05, i) for f in (.15, .5, .85)) / 3 * cos * h.w / d
        if score < SEEN:
            continue
        size, floors, colour = re.match(r'K_(?:facade|corner)_w(\d+)_f(\d)_([a-z]+)', h.name).groups()
        yaw = math.atan2(-h.z[0], -h.z[1])
        s = [h.rec.get('s', [1])[0], 1, FLAT]
        more = {k: h.rec[k] for k in ('tint', 'd', 'b') if k in h.rec}
        for name in (f'K_ground_w{size}_{colour}', f'K_facade_w{size}_f{floors}_{colour}_a'):
            if name in city.modules:
                city.place(name, [b[0] - h.z[0] * PROUD, h.y, b[1] - h.z[1] * PROUD], yaw, s, **more)
        stats['backs dressed'] += 1


def washing(city, stats):
    names = [(np.array(r['p']), axes(r)[1]) for r in city.layout['instances'] if city.name(r).startswith(('K_ssign_f', 'K_sign_f'))]
    if not names:
        return
    tree = cKDTree([p for p, _ in names])

    def change(rec, name):
        if name != 'K_laundry_w3':
            return None
        x, z = axes(rec)
        p = np.array(rec['p']) + np.array([x[0], 0, x[1]]) * 1.5
        near = [k for k in tree.query_ball_point(p, 3.2) if -.4 < p[1] - names[k][0][1] < 1.6 and names[k][1] @ z > .8]
        return False if near and not city.landmark(p[[0, 2]]) else None
    stats['washing off shop names'] = city.edit(change)


def run(city, stats):
    for _ in range(8):  # a wall set back can bring out the next sill
        stats['sills pulled in'] += sills(city, *houses(city))
    backs(city, *houses(city), stats)
    washing(city, stats)
