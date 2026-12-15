# Taxi: the roof sign (red TAKSI text) and the side checker strips must stay out of `paint` so they keep their
# colours when the game tints the body yellow; they ship as a separate `baked` mesh. The Tripo sign is small, so it
# is scaled up to a believable Istanbul taxi-sign size. The rear roof antenna is dropped (its tip was taken as the
# roof top, which put socket_roof on the rear window).
import bmesh, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import bpy

SIGN_SCALE = (1.6, 1.6, 1.5)  # x (width), y (length), z (height) about the sign's base centre
ROOF_SOCKET_Y = 0.55  # Blender y (+ = rearward): just behind the scaled sign
LIVERY = []


def tex_value(px, uv):
    n = px.shape[0]
    x = min(n - 1, max(0, int(uv[0] % 1.0 * n)))
    y = min(n - 1, max(0, int(uv[1] % 1.0 * n)))
    return float(px[y, x, :3].max())


def drop_antenna(bm, y_range, half_x=0.045, lift=0.006):
    co = np.array([v.co[:] for v in bm.verts])
    beside = co[(np.abs(co[:, 0]) > 0.07) & (np.abs(co[:, 0]) < 0.14)]
    doomed = []
    for f in bm.faces:
        vs = [v.co for v in f.verts]
        if not all(abs(v.x) < half_x and y_range[0] < v.y < y_range[1] for v in vs):
            continue
        yc = f.calc_center_median().y
        near = beside[np.abs(beside[:, 1] - yc) < 0.04]
        if len(near) and min(v.z for v in vs) > near[:, 2].max() + lift:
            doomed.append(f)
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    print("[finish] antenna faces dropped", len(doomed), flush=True)


def split_off(bm, faces, name):
    uvl = bm.loops.layers.uv.active
    piece = bmesh.new()
    puv = piece.loops.layers.uv.new()
    vmap = {}
    for f in faces:
        vs = []
        for v in f.verts:
            if v not in vmap:
                vmap[v] = piece.verts.new(v.co)
            vs.append(vmap[v])
        nf = piece.faces.new(vs)
        for l, ol in zip(nf.loops, f.loops):
            l[puv].uv = ol[uvl].uv
    me = bpy.data.meshes.new(name)
    piece.to_mesh(me)
    piece.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bmesh.ops.delete(bm, geom=list(faces), context="FACES_ONLY")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    return ob


def sign_faces(bm):
    return [f for f in bm.faces
            if all(abs(v.co.x) < 0.2 and 0.09 < v.co.y < 0.3 and v.co.z > 1.515 for v in f.verts)
            and f.calc_center_median().z > 1.528]


def strip_faces(bm, px):
    uvl = bm.loops.layers.uv.active
    cand = [f for f in bm.faces
            if abs(f.calc_center_median().x) > 0.6 and 0.22 < f.calc_center_median().z < 0.52
            and -1.1 < f.calc_center_median().y < 1.05 and abs(f.normal.x) > 0.5]
    dark = [f for f in cand if min(tex_value(px, l[uvl].uv) for l in f.loops) < 0.3]
    zs = np.array([f.calc_center_median().z for f in dark])
    ys = np.array([f.calc_center_median().y for f in dark])
    lo, hi = np.percentile(zs, 2) - 0.004, np.percentile(zs, 98) + 0.004
    y0, y1 = np.percentile(ys, 1) - 0.01, np.percentile(ys, 99) + 0.01
    print(f"[finish] checker band z {lo:.3f}..{hi:.3f}, y {y0:.3f}..{y1:.3f}", flush=True)
    return [f for f in cand if lo <= f.calc_center_median().z <= hi and y0 <= f.calc_center_median().y <= y1]


def before_classify(body, px, **ctx):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    drop_antenna(bm, (0.6, 1.3))
    sign = split_off(bm, sign_faces(bm), "roof_sign")  # not "taxi_sign": carModel treats that name as a livery part and hides it
    strip = split_off(bm, strip_faces(bm, px), "taxi_strip")
    bm.to_mesh(body.data)
    bm.free()
    co = np.array([v.co[:] for v in sign.data.vertices])
    base = Vector(((co[:, 0].min() + co[:, 0].max()) / 2, (co[:, 1].min() + co[:, 1].max()) / 2, co[:, 2].min()))
    sign.data.transform(Matrix.Translation(base) @ Matrix.Diagonal((*SIGN_SCALE, 1)) @ Matrix.Translation(-base))
    co = np.array([v.co[:] for v in sign.data.vertices])
    print(f"[finish] sign {len(sign.data.polygons)} faces, now {co.min(0).round(3)}..{co.max(0).round(3)}; "
          f"strip {len(strip.data.polygons)} faces", flush=True)
    LIVERY[:] = [sign, strip]


def before_bake(body, mats, sockets, extra, H, **ctx):
    for o in LIVERY:
        o.data.materials.clear()
        o.data.materials.append(mats["baked"])
        for p in o.data.polygons:
            p.use_smooth = True
        extra.append(o)
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    clip_interior(tree)
    hit = tree.ray_cast(Vector((0, ROOF_SOCKET_Y, H + 1)), Vector((0, 0, -1)))[0]
    roof = next(e for e in sockets if e.name == "socket_roof")
    roof.location = hit
    print("[finish] socket_roof moved behind the sign", tuple(round(v, 3) for v in hit), flush=True)


def clip_interior(tree, inset=0.04):
    # The hull spans the rear window corners down to the floor, which pokes out of the tapering C-pillars:
    # pull every hull vertex back inside the body side.
    me = bpy.data.objects["interior"].data
    moved = 0
    for v in me.vertices:
        s = 1 if v.co.x >= 0 else -1
        hit = tree.ray_cast(Vector((0, v.co.y, v.co.z)), Vector((s, 0, 0)))[0]
        if hit is not None and abs(v.co.x) > abs(hit.x) - inset:
            v.co.x = s * max(0.0, abs(hit.x) - inset)
            moved += 1
    print("[finish] interior verts pulled in", moved, "of", len(me.vertices), flush=True)
