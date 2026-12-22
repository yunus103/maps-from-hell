# The base map's square around Nusretiye is paved only in places: between the pink brick patches lie bare beige
# triangles. This finds the 2 m cells of the pattern's own world grid that are still bare next to the landmarks and
# stores them with their corner heights in ground_cells.json, so build_tophane.py can finish the pattern without a seam.
#   python <bl.py> -b --factory-startup --python-exit-code 1 -P tp_ground.py      (again only if the base map changes)
import json
import math
import os

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "..", "besiktas", "besiktas_dressed.blend")
PARK = os.path.join(HERE, "..", "msgsu", "msgsu.blend")                   # the neighbour's new park paves its own ground
O, YAW = (-668.0, -594.0), math.atan2(0.305, 0.952)                       # Nusretiye's frame
C, S = math.cos(YAW), math.sin(YAW)
# where to look (Nusretiye's frame): seaward of the square, the corner by the avenue east of the fence, and in front of the gate
AREAS = [[(-86.5, -17.4), (-82.0, -46.0), (-66.0, -46.0), (-27.4, -24.0), (-27.4, -17.4)], [(27.6, -21.0), (92.0, -21.0), (92.0, 27.0), (27.6, 27.0)],
         [(-27.0, 23.2), (27.0, 23.2), (27.0, 28.0), (-27.0, 28.0)]]
AREAS = [[(O[0] + x * C - y * S, O[1] + x * S + y * C) for x, y in a] for a in AREAS]
CELL = 2.0

with bpy.data.libraries.load(SRC, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("city_land", "city_sidewalk", "city_road", "city_courtyards")]
layers = []
for ob in dst.objects:
    me = ob.data
    layers.append((ob.name, me, me.uv_layers.active.data,
                   BVHTree.FromPolygons([ob.matrix_world @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])))
with bpy.data.libraries.load(PARK, link=False) as (src, dst):
    dst.objects = [n for n in src.objects if n.startswith("lmx_msgsu")]
park = [BVHTree.FromPolygons([ob.matrix_world @ v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons]) for ob in dst.objects]


def top(x, y):
    """(height, is it bare land) of the uppermost ground surface."""
    best = None
    for name, me, uv, t in layers:
        h = t.ray_cast(Vector((x, y, 200.0)), Vector((0, 0, -1)))
        if h[0] is not None and (best is None or h[0].z > best[0] + 1e-4):
            us = [uv[k].uv for k in me.polygons[h[2]].loop_indices]
            flat = max(max(u[0] for u in us) - min(u[0] for u in us), max(u[1] for u in us) - min(u[1] for u in us)) < 0.03
            best = (h[0].z, name == "city_land" and flat, name)
    return best


def inside(p, ring):
    odd = False
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            odd = not odd
    return odd


cells, seen = [], set()
for area in AREAS:
    for i in range(math.floor(min(p[0] for p in area) / CELL), math.ceil(max(p[0] for p in area) / CELL)):
        for j in range(math.floor(min(p[1] for p in area) / CELL), math.ceil(max(p[1] for p in area) / CELL)):
            x, y = i * CELL, j * CELL
            pts = [(x + CELL * a, y + CELL * b) for a in (0.02, 0.25, 0.5, 0.75, 0.98) for b in (0.02, 0.25, 0.5, 0.75, 0.98)]
            hits = [top(*p) for p in pts]
            if (i, j) in seen or any(h is None for h in hits) or not any(inside(p, area) and h[1] for p, h in zip(pts, hits)):
                continue
            if any(h[2] != "city_land" for h in hits):          # the kerb and the pavement stay as they are
                continue
            if all(any(t.ray_cast(Vector((*p, 200.0)), Vector((0, 0, -1)))[0] is not None for t in park) for p in pts):
                continue
            z = [top(x + CELL * a, y + CELL * b)[0] for a, b in ((0.001, 0.001), (0.999, 0.001), (0.999, 0.999), (0.001, 0.999))]
            plane = lambda a, b: z[0] + (z[1] - z[0]) * a + (z[2] - z[1]) * b if a >= b else z[0] + (z[2] - z[3]) * a + (z[3] - z[0]) * b
            up = max(h[0] - plane((p[0] - x) / CELL, (p[1] - y) / CELL) for h, p in zip(hits, pts))
            seen.add((i, j))
            cells.append([i, j] + [round(v + max(0.0, up), 3) for v in z])
json.dump(cells, open(os.path.join(HERE, "ground_cells.json"), "w"), separators=(",", ":"))
print("GROUND", len(cells), "bare cells")
rows = {}
for i, j, *_ in cells:
    rows.setdefault(j, set()).add(i)
lo, hi = min(c[0] for c in cells), max(c[0] for c in cells)
for j in sorted(rows, reverse=True):
    print("GR %5d " % (j * 2) + "".join("#" if i in rows[j] else "." for i in range(lo, hi + 1)))
