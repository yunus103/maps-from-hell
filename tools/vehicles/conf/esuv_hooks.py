# Kıvılcım (esuv): the panoramic roof is glass too, so the stock mirror/rear sockets land on the roof; the interior
# hull pokes out at the A-pillars; lamps are clean lens patches traced from the texture (per-face lens classification
# gave jagged outlines on Tripo's big triangles), with a full-width rear light bar like the front one.
import bpy, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc


def _glass(body, pred):
    me = body.data
    gi = [i for i, m in enumerate(me.materials) if m.name == "glass"][0]
    return [p for p in me.polygons if p.material_index == gi and pred(p)]


def _fix_sockets(body, sockets, rear_z):
    # Blender space: nose at -Y. Mirror: under the windscreen header (forward-facing glass ahead of the roof centre;
    # the panoramic roof is glass too). Rear: the rear window is nearly flat here (~72 deg from vertical), so the
    # sticker goes on the upright tailgate just under the light bar, where the chase camera sees it square on.
    sock = {e.name: e for e in sockets}
    roof_y = sock["socket_roof"].location.y
    ws = _glass(body, lambda p: abs(p.center.x) < 0.3 and p.normal.y < -0.3 and p.center.y < roof_y - 0.3)
    hdr = max(ws, key=lambda p: p.center.z).center
    sock["socket_mirror"].location = Vector((0, hdr.y + 0.10, hdr.z - 0.09))
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    hit, n, _, _ = tree.ray_cast(Vector((0, 10, rear_z)), Vector((0, -1, 0)))
    sock["socket_rear"].location = hit + n * 0.012
    sock["socket_rear"].rotation_euler = (math.atan2(n.z, n.y), 0, 0)
    for e in sockets:
        print("[esuv hook]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)


def _narrow_interior():
    # The stock hull reaches the A-pillar bases and pokes through beside the windscreen; pull its sides in.
    me = bpy.data.objects["interior"].data
    for v in me.vertices:
        v.co.x *= 0.92


def _texel(px, me, uv, fi, hit):
    p = me.polygons[fi]
    w = poly_3d_calc([me.vertices[v].co for v in p.vertices], hit)
    u = sum((uv[li].uv * wi for li, wi in zip(p.loop_indices, w)), Vector((0, 0)))
    n = px.shape[0]
    return px[min(n - 1, max(0, int(u.y % 1 * n))), min(n - 1, max(0, int(u.x % 1 * n))), :3]


def _shift(m, dj, di):
    out = np.zeros_like(m)
    h, w = m.shape
    out[max(dj, 0):h + min(dj, 0), max(di, 0):w + min(di, 0)] = m[max(-dj, 0):h - max(dj, 0), max(-di, 0):w - max(di, 0)]
    return out


def _close(m, k):
    for op in (np.logical_or, np.logical_and):
        for _ in range(k):
            m = op.reduce([_shift(m, dj, di) for dj in (-1, 0, 1) for di in (-1, 0, 1)])
    return m


def _lamp_patch(body, px, mat, name, xr, zr, front, test, force=None, step=0.012, close=1):
    # Grid of rays onto the body from straight ahead/behind; grid points whose texel passes `test` (or whose position
    # passes `force`) become a lens sheet 4 mm proud of the surface. x range is |x| (both sides).
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    me = body.data
    uv = me.uv_layers.active.data
    d = Vector((0, 1 if front else -1, 0))
    xs = np.arange(-xr[1], xr[1] + 1e-6, step)
    zs = np.arange(zr[0], zr[1] + 1e-6, step)
    pts = {}
    ok = np.zeros((len(zs), len(xs)), bool)
    for j, z in enumerate(zs):
        for i, x in enumerate(xs):
            hit, n, fi, _ = tree.ray_cast(Vector((x, -10 if front else 10, z)), d)
            if hit is None or n.dot(-d) < 0.25:
                continue
            pts[(j, i)] = hit + n * 0.004
            ok[j, i] = abs(x) >= xr[0] and (test(_texel(px, me, uv, fi, hit)) or (force is not None and force(abs(x), z)))
    ok = _close(ok, close)
    verts, index, faces = [], {}, []
    for j in range(len(zs) - 1):
        for i in range(len(xs) - 1):
            quad = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
            if all(q in pts and ok[q] for q in quad):
                for q in quad:
                    if q not in index:
                        index[q] = len(verts)
                        verts.append(pts[q][:])
                faces.append([index[q] for q in quad])
    pm = bpy.data.meshes.new(name)
    pm.from_pydata(verts, [], faces)
    pm.update()
    for p in pm.polygons:
        if p.normal.dot(-d) < 0:  # must face the viewer (exported single-sided)
            p.flip()
    pm.materials.append(mat)
    pm.uv_layers.new()
    ob = bpy.data.objects.new(name, pm)
    bpy.context.scene.collection.objects.link(ob)
    print(f"[esuv hook] {name}: {len(faces)} quads", flush=True)
    return ob


def _face_mask(me, n, pred):
    # Texels under the UV triangles of faces passing `pred` (same rasteriser as the stock paint mask).
    uv = me.uv_layers.active.data
    mask = np.zeros((n, n), dtype=bool)
    for p in me.polygons:
        if not pred(p):
            continue
        pts = np.array([uv[li].uv[:] for li in p.loop_indices]) * n
        for i in range(1, len(pts) - 1):
            a, b, c = pts[[0, i, i + 1]]
            x0, y0 = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int) - 1, 0)
            x1, y1 = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1, n - 1)
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-9:
                continue
            l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
            l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
            mask[y0:y1 + 1, x0:x1 + 1] |= (l1 >= 0) & (l2 >= 0) & (1 - l1 - l2 >= 0)
    return mask


def _darken_glass(body, px, cap=0.3):
    # Glass triangles on the window edge also cover white body texels, which showed as a light sawtooth around the
    # windows; cap the brightness of every glass texel (edge texels shared with paint read as a dark seal).
    me = body.data
    gi = [i for i, m in enumerate(me.materials) if m.name == "glass"][0]
    mask = _face_mask(me, px.shape[0], lambda p: p.material_index == gi)
    v = px[..., :3].max(axis=2, keepdims=True)
    scale = np.where(v > cap, cap / np.maximum(v, 1e-4), 1.0)
    px[..., :3] = np.where(mask[..., None], px[..., :3] * scale, px[..., :3])
    print(f"[hook] glass texels capped: {int(mask.sum())}", flush=True)


def _repaint_light(body, px, src="baked", keep=lambda c: False):
    # Big Tripo triangles on panel edges (window frames, arches) have dark corners but mostly white insides: the stock
    # rule (light corner -> paint) leaves them baked, a light sawtooth on any non-white paint. Sample inside the
    # triangle instead; mostly light and neutral -> paint. `keep(center)` protects baked parts (e.g. chrome).
    # With src="glass" (needs >= 2 of 4 samples): window-edge glass triangles reaching onto the body; being
    # see-through with no interior hull behind them, they showed the far side as a light sawtooth.
    me = body.data
    uv = me.uv_layers.active.data
    n = px.shape[0]
    bi, pi = [[i for i, m in enumerate(me.materials) if m.name == k][0] for k in (src, "paint")]
    need = 2 if src == "glass" else 3
    bary = ((1 / 3, 1 / 3, 1 / 3), (0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6))
    moved = 0
    for p in me.polygons:
        if p.material_index != bi or len(p.loop_indices) != 3 or keep(p.center):
            continue
        u = [uv[li].uv for li in p.loop_indices]
        hits = 0
        for w in bary:
            q = u[0] * w[0] + u[1] * w[1] + u[2] * w[2]
            c = px[min(n - 1, int(q.y % 1 * n)), min(n - 1, int(q.x % 1 * n)), :3]
            hits += c.max() > 0.6 and (c.max() - c.min()) / c.max() < 0.18
        if hits >= need:
            p.material_index = pi
            moved += 1
    print(f"[hook] light {src} faces -> paint: {moved}", flush=True)


def _glass_backing(body, mats):
    # Glass faces with no interior hull behind them (window-edge triangles; the hull is a shrunk convex shell) are
    # see-through to the far side in game. Give each a near-black copy 12 mm inside: the window reads as tint there.
    me = body.data
    gi = [i for i, m in enumerate(me.materials) if m.name == "glass"][0]
    hull = BVHTree.FromObject(bpy.data.objects["interior"], bpy.context.evaluated_depsgraph_get())
    verts, faces = [], []
    for p in me.polygons:
        if p.material_index != gi:
            continue
        hit = hull.ray_cast(p.center - p.normal * 0.005, -p.normal, 0.6)[0]
        if hit is not None:
            continue
        faces.append([len(verts) + k for k in range(len(p.vertices))])
        verts += [(me.vertices[v].co - p.normal * 0.012)[:] for v in p.vertices]
    bm = bpy.data.meshes.new("glass_backing")
    bm.from_pydata(verts, [], faces)
    bm.update()
    bm.materials.append(mats["interior"])
    bm.uv_layers.new()
    ob = bpy.data.objects.new("glass_backing", bm)
    bpy.context.scene.collection.objects.link(ob)
    print(f"[hook] glass backing faces: {len(faces)}", flush=True)
    return ob


def _unlens(body, mats):
    # Body faces auto-classed as lens (red hue) go back to baked: the patches are the lenses now.
    me = body.data
    bi = [i for i, m in enumerate(me.materials) if m.name == "baked"][0]
    for p in me.polygons:
        if me.materials[p.material_index].name.startswith("lens_"):
            p.material_index = bi


def before_bake(body, mats, px, sockets, extra, **_):
    _fix_sockets(body, sockets, 0.9)
    _narrow_interior()
    _unlens(body, mats)
    _repaint_light(body, px, "glass")
    _darken_glass(body, px)
    extra.append(_glass_backing(body, mats))
    _repaint_light(body, px)
    not_paint = lambda c: float(c.max()) < 0.6 or (c[0] > 0.25 and c[0] > 1.6 * c[1])
    extra.append(_lamp_patch(body, px, mats["lens_rear"], "lamps_rear", (0.0, 0.9), (0.99, 1.13), False, not_paint,
                             force=lambda x, z: x < 0.46 and 1.04 <= z <= 1.066))
    extra.append(_lamp_patch(body, px, mats["lens_front"], "lamps_front", (0.0, 0.9), (0.76, 0.89), True, not_paint,
                             close=3))
