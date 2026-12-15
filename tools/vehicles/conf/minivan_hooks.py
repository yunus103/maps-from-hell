# Minivan: drop the thin roof antenna. Its dark texels were read as glass, which pulled the interior hull up through
# the roof and put socket_roof / socket_mirror on the antenna tip.
import bmesh
import numpy as np


def drop_antenna(body, y_range, half_x=0.045, lift=0.006):
    bm = bmesh.new()
    bm.from_mesh(body.data)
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
    bm.to_mesh(body.data)
    bm.free()
    print("[finish] antenna faces dropped", len(doomed), flush=True)


def before_classify(body, **ctx):
    drop_antenna(body, (-0.4, 0.1))


def before_bake(body, mats, sockets, H, **ctx):
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    me = body.data
    gi = [i for i, m in enumerate(me.materials) if m.name == "glass"][0]
    bi = [i for i, m in enumerate(me.materials) if m.name == "baked"][0]
    # Dark roof-gutter faces read as glass; anything facing mostly up is roof, not window.
    flat = [p for p in me.polygons if p.material_index == gi and p.normal.z > 0.8]
    for p in flat:
        p.material_index = bi
    print("[finish] roof-gutter glass faces -> baked", len(flat), flush=True)
    # socket_roof: centre of the flat roof (the default sits on its highest, rear part).
    co = np.array([v.co[:] for v in me.vertices])
    roof = co[(np.abs(co[:, 0]) < 0.3) & (co[:, 2] > co[:, 2].max() - 0.06)]
    y = float((roof[:, 1].min() + roof[:, 1].max()) / 2)
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    hit = tree.ray_cast(Vector((0, y, H + 1)), Vector((0, 0, -1)))[0]
    e = next(e for e in sockets if e.name == "socket_roof")
    e.location = hit
    print(f"[finish] roof y {roof[:, 1].min():.3f}..{roof[:, 1].max():.3f}, socket_roof", tuple(round(v, 3) for v in hit), flush=True)
