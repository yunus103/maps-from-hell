# One-off patch for Beşiktaş tile -3_0 (in front of the stadium's north end): where Bayıldım Cd's loop meets
# Kadırgalar Cd, the exported sidewalk / road slabs of the upper street overhang Kadırgalar's lanes up to ~1 m above
# them with nothing underneath (see-through, and the car snags on the slab edge). This fills the overhang with a
# solid: per 0.5 m slice along Kadırgalar a convex box into the collision tile (COL_landmarks_* -> convex hulls in
# cityMap.ts), plus a visible retaining wall facing the road in the visual tile. Appended as plain (non-Draco)
# primitives; everything already in the glbs stays byte-identical. Idempotent. A re-export from the blends drops it:
# the real fix there is to stop the two streets' slabs from overlapping.
#   blender --background --factory-startup --python tools/map/patch_besiktas_gore.py
import json
import math
import os
import struct

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAP = os.path.join(ROOT, "public", "map", "besiktas")
TILE = os.path.join(MAP, "tiles", "-3_0")
WALL, COL = "city_gore_wall", "COL_landmarks_gore"
SOLID = ("COL_bld", "COL_block", "COL_landmarks")
DS, DOFF = 0.5, 0.1     # slice length along the street, offset scan step
GAP = 0.25              # stacked floors further apart than this = overhang
CURB_UV = (0.199, 0.8764)   # the curb faces' texel in the kit atlas (glTF v), as city_sidewalk uses it
CURB_RGB = 0.9


def read_glb(path):
    b = open(path, "rb").read()
    n = struct.unpack_from("<I", b, 12)[0]
    gl = json.loads(b[20:20 + n])
    m = struct.unpack_from("<I", b, 20 + n)[0]
    return gl, bytearray(b[28 + n:28 + n + m])


def write_glb(path, gl, bin_):
    bin_ += b"\0" * (-len(bin_) % 4)
    gl["buffers"][0]["byteLength"] = len(bin_)
    js = json.dumps(gl, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(bin_))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bin_), 0x004E4942) + bytes(bin_)
    open(path, "wb").write(out)


def append(path, name, prim_data, material=None):
    gl, bin_ = read_glb(path)
    if any(nd.get("name") == name for nd in gl["nodes"]):
        print("PATCH already in", path)
        return
    attrs = {}
    for key, (fmt, ctype, typ, rows, norm) in prim_data.items():
        bin_ += b"\0" * (-len(bin_) % 4)
        off = len(bin_)
        for r in rows:
            bin_ += struct.pack("<" + fmt * len(r), *r) if isinstance(r, (tuple, list)) else struct.pack("<" + fmt, r)
        gl["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(bin_) - off})
        acc = {"bufferView": len(gl["bufferViews"]) - 1, "componentType": ctype, "count": len(rows), "type": typ}
        if norm:
            acc["normalized"] = True
        if key == "POSITION":
            acc["min"] = [min(r[i] for r in rows) for i in range(3)]
            acc["max"] = [max(r[i] for r in rows) for i in range(3)]
        gl["accessors"].append(acc)
        attrs[key] = len(gl["accessors"]) - 1
    prim = {"attributes": {k: v for k, v in attrs.items() if k != "indices"}, "indices": attrs["indices"], "mode": 4}
    if material is not None:
        prim["material"] = material
    gl["meshes"].append({"name": name, "primitives": [prim]})
    gl["nodes"].append({"mesh": len(gl["meshes"]) - 1, "name": name})
    gl["scenes"][0]["nodes"].append(len(gl["nodes"]) - 1)
    write_glb(path, gl, bin_)
    print("PATCHED", path, name)


def col_bvh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=TILE + "_col.glb")
    verts, polys, owner = [], [], []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.name.startswith(COL):
            continue
        b = len(verts)
        verts += [o.matrix_world @ v.co for v in o.data.vertices]
        for f in o.data.polygons:
            polys.append([b + i for i in f.vertices])
            owner.append(o.name.split(".")[0])
    return BVHTree.FromPolygons(verts, polys), owner


BVH, OWNER = col_bvh()


def floors(x, y):
    # walkable surfaces under (x, y), top first, in Blender z; None if a building/block solid is on top
    o, out = Vector((x, y, 80)), []
    while len(out) < 3:
        loc, nrm, idx, _ = BVH.ray_cast(o, Vector((0, 0, -1)), 200)
        if loc is None:
            break
        if not out and OWNER[idx].startswith(SOLID):
            return None
        if nrm.z > 0.5:
            out.append(loc.z)
        o = loc - Vector((0, 0, 0.002))
    return out


city = json.load(open(os.path.join(MAP, "city.json"), encoding="utf8"))
# the Kadırgalar segment along the gore (the street has more edges)
edge = next(e for e in city["edges"] if e["name"] == "Kadırgalar Caddesi"
            and any(math.dist((p[0], p[2]), (-359.6, 42.5)) < 2 for p in e["pts"]))
a, b = edge["pts"][-1], edge["pts"][0]   # KN (top) -> C0 (shore), game coords
A, B = (a[0], -a[2]), (b[0], -b[2])      # Blender xy
L = math.dist(A, B)
U = ((B[0] - A[0]) / L, (B[1] - A[1]) / L)
N = (-U[1], U[0])                        # the gore side (Bayıldım's loop)


def at(s, off):
    return A[0] + U[0] * s + N[0] * off, A[1] + U[1] * s + N[1] * off


slices = []   # (s, off_a, off_b, z_low, z_top)
s = 14.0
while s < 70.0:
    hits = []
    for k in range(int(16 / DOFF)):
        f = floors(*at(s + DS / 2, k * DOFF))
        stacked = f is not None and len(f) >= 2 and f[0] - f[1] > GAP
        if stacked:
            hits.append((k * DOFF, f[0], f[1]))
        elif hits:
            break
    if hits:
        slices.append((s, hits[0][0], hits[-1][0] + DOFF, min(h[2] for h in hits), min(h[1] for h in hits)))
    s += DS
print("SLICES", [(sl[0], round(sl[1], 1), round(sl[2], 1), round(sl[4] - sl[3], 2)) for sl in slices])


def game(x, y, z):
    return (round(x, 4), round(z, 4), round(-y, 4))


# collision: one closed box per slice, its own 8 vertices (ends pulled in 5 mm so cityMap's millimetre weld keeps
# neighbouring boxes apart: each stays a convex hull)
cpos, cidx = [], []
BOX = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
for s0, oa, ob, zl, zt in slices:
    base = len(cpos)
    for z in (zl - 0.2, zt - 0.03):
        for s_ in (s0 + 0.005, s0 + DS - 0.005):
            for off in (oa, ob):
                cpos.append(game(*at(s_, off), z))
    cidx += [base + i for t in BOX for i in t]

# visual: one continuous retaining wall strip along the overhang's road-side edge (a point per slice centre, just
# behind the jagged slab lip so the slab covers its top), smooth per-vertex normals facing the road (-N)
def span_at(x, y):
    # (top, bottom) of the wall at a point just inside the overhang; zero height where it isn't stacked
    f = floors(x, y)
    if not f:
        return None
    if len(f) >= 2 and f[0] - f[1] > GAP:
        return f[0] - 0.01, f[1] - 0.1
    return f[0] - 0.01, f[0] - 0.01


line = [(slices[0][0], slices[0][1])] + [(s0 + DS / 2, oa) for s0, oa, *_ in slices] + [(slices[-1][0] + DS, slices[-1][1])]
pts = []
for s_, oa in line:
    off = oa + 0.03
    span = span_at(*at(s_, off + 0.05))
    if span:
        pts.append((at(s_, off), span))
nrm = []
for i, (p, _) in enumerate(pts):
    q0, q1 = pts[max(i - 1, 0)][0], pts[min(i + 1, len(pts) - 1)][0]
    dx, dy = q1[0] - q0[0], q1[1] - q0[1]
    nx, ny = dy, -dx
    if nx * N[0] + ny * N[1] > 0:
        nx, ny = -nx, -ny
    ln = math.hypot(nx, ny)
    nrm.append((nx / ln, 0.0, -ny / ln))
wpos, wnrm, widx = [], [], []
for (p, (t, b_)), n in zip(pts, nrm):
    wpos += [game(*p, b_), game(*p, t)]
    wnrm += [n, n]
for i in range(len(pts) - 1):
    b0, t0, b1, t1 = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
    tri = [(b0, b1, t1), (b0, t1, t0)]
    # counter-clockwise seen from the road: (along the wall) x (up) must point along the normal
    if (Vector(wpos[b1]) - Vector(wpos[b0])).cross(Vector((0, 1, 0))).dot(Vector(nrm[i])) < 0:
        tri = [(b0, t1, b1), (b0, t0, t1)]
    widx += [k for t in tri for k in t]

c16 = round(CURB_RGB * 65535)
append(TILE + "_col.glb", COL, {
    "POSITION": ("f", 5126, "VEC3", cpos, False),
    "indices": ("I", 5125, "SCALAR", cidx, False),
})
append(TILE + ".glb", WALL, {
    "POSITION": ("f", 5126, "VEC3", wpos, False),
    "NORMAL": ("f", 5126, "VEC3", wnrm, False),
    "TEXCOORD_0": ("f", 5126, "VEC2", [CURB_UV] * len(wpos), False),
    "COLOR_0": ("H", 5123, "VEC4", [(c16, c16, c16, 65535)] * len(wpos), True),
    "indices": ("I", 5125, "SCALAR", widx, False),
}, material=0)
print("BOXES", len(slices), "WALL_SEGMENTS", len(pts) - 1)
