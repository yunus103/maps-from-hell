"""Write the ground the signature landmarks cover, for scripts that dress the city around them:

blender -b --factory-startup --python-exit-code 1 -P tools/map/lm_footprint.py

Reads LM_VIS of every assets/raw/map/landmarks/<group>/<group>.blend and writes landmarks/footprint/patch.json: dress_clear
rectangles without kinds (they remove nothing) in the format and axes of the groups' own patch.json, Blender [x, y] = game
[x, -z]. The groups' clearing polygons only cover what had to go; this covers all that was built. Run it after a group's
build, not part of patch_landmarks.py.
"""
import json
import math
from collections import defaultdict
from pathlib import Path

import bpy

LM = Path(__file__).resolve().parents[2] / 'assets/raw/map/landmarks'
CELL = 2.0
STEP = .9  # sample distance on a face


def cells(blend):
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    out = set()
    for ob in bpy.data.collections['LM_VIS'].all_objects:
        if ob.type != 'MESH':
            continue
        co = [ob.matrix_world @ v.co for v in ob.data.vertices]
        ob.data.calc_loop_triangles()
        for t in ob.data.loop_triangles:
            a, b, c = (co[i] for i in t.vertices)
            n = max(1, math.ceil(max((b - a).xy.length, (c - a).xy.length, (c - b).xy.length) / STEP))
            for i in range(n + 1):
                for j in range(n + 1 - i):
                    x, y = (a + (b - a) * (i / n) + (c - a) * (j / n)).xy
                    out.add((math.floor(x / CELL), math.floor(y / CELL)))
    return out


def rects(done):
    """Runs of cells per row, joined with the row below when they match."""
    rows = defaultdict(list)
    for x, y in sorted(done):
        rows[y].append(x)
    live, out = {}, []
    for y in range(min(rows), max(rows) + 2):
        runs, xs = [], rows.get(y, [])
        for x in xs:
            if runs and runs[-1][1] == x:
                runs[-1][1] = x + 1
            else:
                runs.append([x, x + 1])
        now = {tuple(r): live.pop(tuple(r), y) for r in runs}
        out += [(x0, y0, x1, y) for (x0, x1), y0 in live.items()]
        live = now
    return out


rules = []
for d in sorted(LM.iterdir()):
    blend = d / f'{d.name}.blend'
    if not blend.exists() or not (d / 'patch.json').exists():
        continue
    r = rects(cells(blend))
    print(f'FOOTPRINT {d.name}: {len(r)} rectangles, {sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in r) * CELL ** 2:.0f} m2')
    rules += [dict(group=d.name, kinds=[], poly=[[x * CELL, y * CELL] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
              for x0, y0, x1, y1 in r]
(LM / 'footprint').mkdir(exist_ok=True)
(LM / 'footprint/patch.json').write_text('{"dress_clear": [\n' + ',\n'.join(json.dumps(r) for r in rules) + '\n]}\n', encoding='utf-8')
