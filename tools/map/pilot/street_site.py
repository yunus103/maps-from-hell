"""Site data of the pilot street, read from the shipped city files (Blender Python): plots, slope, kept props.
Street = graph edge 170, node 113 (top, s = 0) to node 110 (bottom, s = 108). Off = metres right of the centreline
going downhill; the road is |off| < 5, pavements out to 7.5, facades at 7.5."""
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
from core import Frame, Lot

ROOT = Path(__file__).resolve().parents[3]
CITY = ROOT / 'public/map/besiktas'
TILES = ['-10_4', '-10_5', '-9_4', '-9_5']

# Today's building ids the pilot replaces: the two fronts, the corner returns and the quay blocks that hide the water.
FRONT = [*range(2178, 2191), *range(63, 78)]
QUAY = [57, 58, 59, 60, 61, 62, *range(2337, 2349), 2876, 2877, 3067]
# Plot borders in metres down the street.
LEFT = [21.0, 27.2, 31.3, 35.6, 44.4, 50.8, 57.2, 62.0, 71.0, 75.8, 83.8, 91.0, 95.6, 100.4]
RIGHT = [3.4, 9.6, 17.5, 21.8, 29.3, 34.4, 42.6, 48.2, 52.6, 59.6, 65.5]
RIGHT2 = [75.4, 81.0, 87.7, 91.5]

# Plot ends with no neighbour: 'l' = the wall at local x = 0 is seen from the street, 'r' = the one at x = w.
OPEN = {'L0': 'l', 'L12': 'r', 'R0': 'r', 'R9': 'l', 'S0': 'r', 'S2': 'l'}


class Site:
    def __init__(self):
        city = json.loads((CITY / 'city.json').read_text(encoding='utf8'))
        self.path = [(p[0], -p[2], p[1]) for p in city['edges'][170]['pts']]
        if math.dist(self.path[0], [city['nodes'][113]['x'], -city['nodes'][113]['z'], city['nodes'][113]['y']]) > 1:
            self.path.reverse()
        self.stations = [0.0]
        for a, b in zip(self.path, self.path[1:]):
            self.stations.append(self.stations[-1] + math.dist(a[:2], b[:2]))
        self.length = self.stations[-1]
        self.meshes = self._load()
        polys = [f for n in ('COL_road', 'COL_sidewalk', 'COL_stairs', 'COL_land') for f in self.meshes.get(n, [])]
        self.tree = self._tree(polys)
        self.placements = self._placements()
        # frontage corner points of today's plots, by side: (s, x, y)
        self.front = {'L': [], 'R': []}
        for n, p, b in self.placements:
            if b not in FRONT or not n.startswith(('K_ground_w', 'K_shop_w')):
                continue
            yaw = 2 * math.atan2(p['r'][1], p['r'][3])
            w = int(n.split('_w')[1][0]) * (p.get('s') or [1])[0]
            a = (p['p'][0], -p['p'][2])
            e = (a[0] + math.cos(yaw) * w, a[1] + math.sin(yaw) * w)
            for q in (a, e):
                s, off = self.locate(*q)
                if 7.2 < abs(off) < 7.8 and 1 < s < self.length - 1:
                    self.front['R' if off > 0 else 'L'].append((s, *q))
        for k in self.front:
            self.front[k].sort()

    def _load(self):
        out = {}
        for key in TILES:
            for suffix in ('', '_col'):
                before = set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=str(CITY / f'tiles/{key}{suffix}.glb'))
                for o in set(bpy.data.objects) - before:
                    if o.type == 'MESH':
                        m = o.matrix_world
                        v = [tuple(m @ q.co) for q in o.data.vertices]
                        out.setdefault(o.name.split('.')[0], []).extend([v[i] for i in p.vertices] for p in o.data.polygons)
                    bpy.data.objects.remove(o)
        return out

    @staticmethod
    def _tree(polys):
        v, f = [], []
        for p in polys:
            f.append(range(len(v), len(v) + len(p)))
            v += p
        return BVHTree.FromPolygons([Vector(q) for q in v], [tuple(q) for q in f])

    def _placements(self):
        mods = json.loads((CITY / 'tiles/manifest.json').read_text())['modules']
        out = []
        for key in TILES:
            for p in json.loads((CITY / f'tiles/{key}.json').read_text(encoding='utf8'))['placements']:
                out.append((mods[p['m']], p, p.get('b')))
        return out

    # ---- street coordinates ----
    def at(self, s, off=0.0):
        """World x, y of a point `s` metres down the street, `off` metres right of the centreline (downhill)."""
        i = 0
        while i < len(self.path) - 2 and self.stations[i + 1] < s:
            i += 1
        a, b = self.path[i], self.path[i + 1]
        t = (s - self.stations[i]) / (self.stations[i + 1] - self.stations[i])
        d = self.heading(s)
        return a[0] + (b[0] - a[0]) * t + d[1] * off, a[1] + (b[1] - a[1]) * t - d[0] * off

    def heading(self, s):
        """Unit direction downhill at s (smoothed over 4 m)."""
        def pt(q):
            q = min(max(q, 0), self.length)
            i = 0
            while i < len(self.path) - 2 and self.stations[i + 1] < q:
                i += 1
            a, b = self.path[i], self.path[i + 1]
            t = (q - self.stations[i]) / (self.stations[i + 1] - self.stations[i])
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        s = min(max(s, 0), self.length)
        a, b = pt(s - 2), pt(s + 2)
        l = math.dist(a, b)
        return (b[0] - a[0]) / l, (b[1] - a[1]) / l

    def locate(self, x, y):
        """(s, off) of a world point; s runs on past both ends."""
        best = None
        n = len(self.path) - 1
        for i, (a, b) in enumerate(zip(self.path, self.path[1:])):
            l = math.dist(a[:2], b[:2])
            dx, dy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
            t = (x - a[0]) * dx + (y - a[1]) * dy
            t = min(max(t, 0 if i else -1e9), l if i < n - 1 else 1e9)
            px, py = a[0] + dx * t, a[1] + dy * t
            d = math.hypot(x - px, y - py)
            if best is None or d < best[0]:
                side = (x - px) * dy - (y - py) * dx
                best = d, self.stations[i] + t, math.copysign(d, side)
        return best[1], best[2]

    def ground(self, x, y, near=None):
        """Height of today's walkable surface at a world point (highest hit within 3 m of `near`, default the road)."""
        if near is None:
            s, _ = self.locate(x, y)
            i = min(max(s, 0), self.length)
            j = max(k for k, q in enumerate(self.stations) if q <= i)
            near = self.path[j][2]
        hit = self.tree.ray_cast(Vector((x, y, near + 3)), Vector((0, 0, -1)), 9)
        return hit[0].z if hit[0] else near

    # ---- plots ----
    def frontage(self, side, s):
        """Point on today's facade line (the collision face) at s."""
        f = self.front[side]
        a, b = max([q for q in f if q[0] <= s + 1e-3], default=f[0]), min([q for q in f if q[0] > s + 1e-3], default=f[-1])
        t = (s - a[0]) / ((b[0] - a[0]) or 1)
        return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t

    def lots(self):
        out = []
        for side, borders, tag in (('L', LEFT, 'L'), ('R', RIGHT, 'R'), ('R', RIGHT2, 'S')):
            for i, (s0, s1) in enumerate(zip(borders, borders[1:])):
                p, q = self.frontage(side, s0), self.frontage(side, s1)
                a, b = (p, q) if side == 'L' else (q, p)   # left end seen from the street
                out.append(self.lot(f'{tag}{i}', a, b, side, s0, s1))
        by = {l.id: l for l in out}
        for id, edge in OPEN.items():
            by[id].open = edge
        # The two corner houses turn into the next street: (frame, width) of their second facade, same z = 0.
        for id, b in (('L0', 2178), ('R0', 77)):
            n, p = next((n, p) for n, p, q in self.placements if q == b and n.startswith(('K_ground_w', 'K_shop_w')) and (p.get('s') or [1, 1, 1])[2] > .1)
            yaw, w = 2 * math.atan2(p['r'][1], p['r'][3]), int(n.split('_w')[1][0]) * (p.get('s') or [1])[0]
            by[id].other = Frame((p['p'][0], -p['p'][2], by[id].frame.o[2]), (math.cos(yaw), math.sin(yaw))), w
        return out

    def lot(self, id, a, b, side='Q', s0=0.0, s1=0.0, depth=8.0):
        """A plot whose facade runs from world point a to b, left to right for somebody looking at it."""
        w = math.dist(a, b)
        u = ((b[0] - a[0]) / w, (b[1] - a[1]) / w)
        flat = Frame((a[0], a[1], 0), u)
        near = self.ground(*flat((w / 2, -1.2, 0))[:2])
        z = [self.ground(*flat((x, -.12, 0))[:2], near) for x in (.1, w / 2, w - .1)]
        z0 = max(z) + .06
        frame = Frame((a[0], a[1], z0), u)
        return Lot(id, frame, w, depth, lambda x, y: self.ground(*frame((x, y, 0))[:2], near) - z0, side, s0, s1)

    def props(self):
        """Today's street props on this stretch: (module, world x, y, z, yaw, has building id). Those listed in
        cityMap.ts POSTS keep an invisible collider in the pilot, so something solid must stand there."""
        out = []
        for n, p, b in self.placements:
            s, off = self.locate(p['p'][0], -p['p'][2])
            if -14 < s < self.length + 14 and abs(off) < 7.6 and (b is None or b in FRONT):
                out.append((n, p['p'][0], -p['p'][2], p['p'][1], 2 * math.atan2(p['r'][1], p['r'][3]), b is not None, s, off))
        return sorted(out, key=lambda q: q[6])
