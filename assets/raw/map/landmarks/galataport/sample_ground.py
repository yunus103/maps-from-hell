# Heights of the shipped quay paving under the promenade (site frame of gp_lib.py), so that build_galataport.py can lay
# its paving on it without opening the city file. Writes ground.json: z[u][o] every 1 m along and 0.5 m across.
#   blender -b assets/raw/map/besiktas/besiktas_dressed.blend -P assets/raw/map/landmarks/galataport/sample_ground.py
import json
import os

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

O = Vector((-948.0, -872.0, 0.0))
U = Vector((0.75503, 0.65569, 0.0)).normalized()
N = Vector((U.y, -U.x, 0.0))
U0, U1, O0, O1 = 38, 274, 26.0, 40.5

trees = []
for name in ("city_land", "city_ground", "city_quay_wall", "lm_karakoy_fascia"):
    ob = bpy.data.objects[name]
    me = ob.data
    me.calc_loop_triangles()
    trees.append(BVHTree.FromPolygons([ob.matrix_world @ v.co for v in me.vertices], [tuple(t.vertices) for t in me.loop_triangles]))
rows = []
for u in range(U0, U1 + 1):
    row = []
    for k in range(int((O1 - O0) * 2) + 1):
        hits = [t.ray_cast(O + U * u + N * (O0 + k / 2) + Vector((0, 0, 3.2)), Vector((0, 0, -1)), 6.0)[0] for t in trees]
        z = [h.z for h in hits if h is not None]
        row.append(round(max(z), 3) if z else None)
    rows.append(row)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ground.json"), "w") as f:
    json.dump({"u0": U0, "o0": O0, "du": 1.0, "do": 0.5, "z": rows}, f, separators=(",", ":"))
print("GROUND_OK", len(rows), len(rows[0]))
