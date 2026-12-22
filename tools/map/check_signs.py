"""Repeated shop texts and trades per street: every road edge, 60 m windows, both sides, before and after touch_signs.py.

python tools/map/check_signs.py [--all] [map folder]     (prints the worst edges, or every edge with a repeat)
"""
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import sign_art as art  # noqa: E402
import touch_signs as ts  # noqa: E402
from touch_city import base_kit  # noqa: E402
from touch_lib import ROOT, City  # noqa: E402

WINDOW, STEP, REACH = 60, 10, 25


def boards(city, known, after):
    """(x, z, normal x, normal z, text) of every fascia; shops whose sign is a module of its own from that module."""
    own = {f'K_sign_f_{art.slug(t)}': t for t in art.TEXTS}
    out = []
    for r in city.layout['instances']:
        name = city.name(r)
        name = ts.SWAPS.get((r.get('b'), name), name)
        text = None
        if 'touch' in r:
            text = own.get(re.sub(r'_\d$', '', name)) if after else None
            p, n = r['p'], ts.turn(r['r'], (0, 0, 1))
        elif name in known and known[name].fascia and not (after and ts.bare(name)):
            s = ts.Spot(r, known[name])
            text, p, n = s.old, s.at(known[name].fascia[0]), s.n
        if text:
            out.append((p[0], p[2], n[0], n[2], text))
    return out


def repeats(city, signs):
    """{edge: (most signs, most texts seen twice, most trades seen twice, those texts)} over the edge's windows."""
    P, N = np.array([s[:2] for s in signs]), np.array([s[2:4] for s in signs])
    out, total = {}, Counter()
    for i, e in enumerate(city.city['edges']):
        pts = np.array(e['pts'], float)[:, [0, 2]]
        seg = np.hypot(*np.diff(pts, axis=0).T)
        run = np.r_[0, np.cumsum(seg)]
        along, seen = np.full(len(P), -1.), np.full(len(P), float(REACH))
        for a, v, l, d in zip(pts, np.diff(pts, axis=0), seg, run):
            t = np.clip((P - a) @ v / l ** 2, 0, 1)
            q = a + t[:, None] * v - P
            dist = np.hypot(*q.T)
            ok = (dist < seen) & ((q * N).sum(1) > .5 * dist)
            along[ok], seen[ok] = d + t[ok] * l, dist[ok]
        worst = (0, 0, 0, '')
        for d in np.arange(0, max(run[-1] - WINDOW, 0) + STEP, STEP):
            here = [signs[k][4] for k in np.nonzero((along >= d) & (along <= d + WINDOW))[0]]
            texts, trades = Counter(here), Counter(art.TEXTS[t][0] for t in here)
            twice = sum(v - 1 for v in texts.values())
            total.update(windows=1, signs=len(here), texts=twice, trades=sum(v - 1 for v in trades.values()), clean=not twice)
            worst = max(worst, (twice, sum(v - 1 for v in trades.values()), len(here), ', '.join(f'{t} x{v}' for t, v in texts.most_common() if v > 1)))
        out[i] = worst
    return out, total


def main():
    folder = [a for a in sys.argv[1:] if a != '--all'] or [ROOT / 'public/map/besiktas']
    city, known = City(folder[0]), ts.fronts(base_kit())
    (old, a), (new, b) = (repeats(city, boards(city, known, after)) for after in (False, True))
    rows = sorted(old, key=lambda i: (-new[i][0], -old[i][0]))
    for i in rows if '--all' in sys.argv else rows[:25]:
        if old[i][0] or new[i][0]:
            print(f"{i:4} {(city.city['edges'][i].get('name') or '-')[:26]:26} signs {old[i][2]:2}  before {old[i][0]:2} ({old[i][3][:60]})  after {new[i][0]:2} trades {new[i][1]:2} ({new[i][3]})")
    for label, t in (('before', a), ('after', b)):
        print(label, dict(t), 'repeated texts per window', round(t['texts'] / t['windows'], 2), 'windows without one', f"{t['clean'] / t['windows']:.0%}")
    print('edges with a repeat', sum(v[0] > 0 for v in old.values()), '->', sum(v[0] > 0 for v in new.values()))


main()
