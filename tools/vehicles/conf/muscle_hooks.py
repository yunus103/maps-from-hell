# Kaslı (muscle): Tripo modelled an open cabin (windows down, seats, dash), and the dark hood scoop and ducktail
# spoiler sit above the belt line, so the stock glass pick swallows all of them and the interior hull spans scoop to
# spoiler. Here glass is cut back to the windscreen and rear window, the cabin goes baked, the hull is rebuilt, the
# light inner wheel faces are darkened, and the lamps are clean lens patches traced from the texture.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc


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
    print(f"[muscle hook] {name}: {len(faces)} quads", flush=True)
    return ob


def _mat_index(me, name):
    return [i for i, m in enumerate(me.materials) if m.name == name][0]


def _dark_uv(px):
    lum = px[..., :3].max(axis=2) + (px[..., 3] < 0.5)
    y, x = np.unravel_index(np.argmin(lum), lum.shape)
    return ((x + 0.5) / px.shape[1], (y + 0.5) / px.shape[0])


def _fix_glass_and_cabin(body, px):
    # Blender space: forward = -Y, up = Z. A face stays glass only if it is
    # on the outside (a ray straight up is clear), not side-facing (side windows are open), not a mirror, and not on
    # the scoop (ahead of the windscreen) or the spoiler (behind the rear window). Cabin faces (ray up blocked, inside
    # the cabin box) go baked so seats keep their texture instead of taking the paint colour. Dropped glass faces
    # with a light neutral corner go paint (the stock rule), else the scoop edge shows white spikes.
    me = body.data
    uv = me.uv_layers.active.data
    n = px.shape[0]
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    gi, bi, pi = _mat_index(me, "glass"), _mat_index(me, "baked"), _mat_index(me, "paint")
    up = Vector((0, 0, 1))
    n_glass = n_cabin = 0
    for p in me.polygons:
        c, fwd = p.center, -p.center.y
        covered = tree.ray_cast(c + p.normal * 0.01 + up * 0.005, up)[0] is not None
        if p.material_index == gi:
            if covered or abs(p.normal.x) > 0.6 or abs(c.x) > 0.72 or fwd > 0.85 or fwd < -1.8:
                cs = [px[min(n - 1, int(uv[li].uv.y % 1 * n)), min(n - 1, int(uv[li].uv.x % 1 * n)), :3] for li in p.loop_indices]
                light = any(c.max() > 0.55 and (c.max() - c.min()) / c.max() < 0.18 for c in cs)
                p.material_index = pi if light else bi
                n_glass += 1
        elif p.material_index == pi and covered and abs(c.x) < 0.72 and 0.45 < c.z < 1.25 and -0.95 < fwd < 0.65:
            p.material_index = bi
            n_cabin += 1
    print(f"[muscle hook] glass -> baked {n_glass}, cabin paint -> baked {n_cabin}", flush=True)


def _rebuild_interior(body, H, floor):
    # Same hull as the stock interior(), from the corrected glass; written into the existing object in place.
    me = body.data
    gi = _mat_index(me, "glass")
    pts = [me.vertices[v].co.copy() for p in me.polygons if p.material_index == gi for v in p.vertices]
    c = sum(pts, Vector()) / len(pts)
    bm = bmesh.new()
    vs = []
    for v in pts:
        q = Vector((c.x + (v.x - c.x) * 0.9, c.y + (v.y - c.y) * 0.93, v.z - 0.04))
        vs.append(bm.verts.new(q))
        vs.append(bm.verts.new((q.x, q.y, floor * H)))
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(bpy.data.objects["interior"].data)
    bm.free()


def _fix_sockets(body, sockets, at):
    sock = {e.name: e for e in sockets}
    me = body.data
    gi = _mat_index(me, "glass")
    glass = [p for p in me.polygons if p.material_index == gi and abs(p.center.x) < 0.3]
    hdr = max((p for p in glass if p.normal.y < -0.3), key=lambda p: p.center.z).center
    sock["socket_mirror"].location = Vector((0, hdr.y + 0.10, hdr.z - 0.09))
    zs = [p.center.z for p in glass if p.normal.y > 0.3]
    z = min(zs) + at * (max(zs) - min(zs))
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    hit, n, _, _ = tree.ray_cast(Vector((0, 10, z)), Vector((0, -1, 0)))
    sock["socket_rear"].location = hit + n * 0.012
    sock["socket_rear"].rotation_euler = (math.atan2(n.z, n.y), 0, 0)
    for e in sockets:
        print("[muscle hook]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)


def _dark_wheel_insides(wheels, px):
    # The inner half of each Tripo wheel is light grey and shows under the car: move its light faces to a dark texel.
    duv = _dark_uv(px)
    n = px.shape[0]
    for w in wheels:
        sx = 1 if w.location.x > 0 else -1
        uv = w.data.uv_layers.active.data
        for p in w.data.polygons:
            if p.center.x * sx >= 0:
                continue
            u = np.mean([uv[li].uv[:] for li in p.loop_indices], axis=0)
            if px[min(n - 1, int(u[1] % 1 * n)), min(n - 1, int(u[0] % 1 * n)), :3].max() > 0.3:
                for li in p.loop_indices:
                    uv[li].uv = duv


def _flatten_to_surroundings(body, px, inner, outer):
    # Badge faces (inside `inner`) take the median-bright texel of the faces around them (in `outer`, not `inner`):
    # the stock flatten picks the darkest/lightest texel, which left a visible star-shaped patch on the rear panel.
    # Boxes in Blender space: (|x|, -y forward, z up) ranges.
    me = body.data
    uv = me.uv_layers.active.data
    n = px.shape[0]
    inside = lambda c, b: b[0][0] <= abs(c.x) <= b[0][1] and b[1][0] <= -c.y <= b[1][1] and b[2][0] <= c.z <= b[2][1]
    ring = [(li, p.material_index) for p in me.polygons if inside(p.center, outer) and not inside(p.center, inner)
            for li in p.loop_indices]
    lum = [px[min(n - 1, int(uv[li].uv.y % 1 * n)), min(n - 1, int(uv[li].uv.x % 1 * n)), :3].mean() for li, _ in ring]
    li0, mi = ring[int(np.argsort(lum)[len(lum) // 2])]
    pick = uv[li0].uv.copy()
    faces = [p for p in me.polygons if inside(p.center, inner)]
    for p in faces:
        p.material_index = mi
        for li in p.loop_indices:
            uv[li].uv = pick
    print(f"[muscle hook] rear badge: {len(faces)} faces flattened to the panel texel", flush=True)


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


def _unlens(body):
    me = body.data
    bi = _mat_index(me, "baked")
    for p in me.polygons:
        if me.materials[p.material_index].name.startswith("lens_"):
            p.material_index = bi


def before_bake(body, wheels, mats, px, H, sockets, extra, **_):
    _flatten_to_surroundings(body, px, ((0, 0.1), (-2.45, -2.0), (0.74, 0.93)), ((0, 0.22), (-2.45, -2.0), (0.74, 0.93)))
    _fix_glass_and_cabin(body, px)
    _rebuild_interior(body, H, 0.5)
    _fix_sockets(body, sockets, 0.5)
    _dark_wheel_insides(wheels, px)
    _unlens(body)
    _repaint_light(body, px, "glass")
    _darken_glass(body, px)
    extra.append(_glass_backing(body, mats))
    # Chrome bumpers (nose/tail) and the cabin stay baked.
    _repaint_light(body, px, keep=lambda c: abs(c.y) > 2.0 or (abs(c.x) < 0.72 and 0.45 < c.z < 1.25 and -0.95 < -c.y < 0.65))
    not_paint = lambda c: float(c.max()) < 0.6 or (c[0] > 0.25 and c[0] > 1.6 * c[1])
    extra.append(_lamp_patch(body, px, mats["lens_rear"], "lamps_rear", (0.2, 0.74), (0.68, 0.84), False, not_paint))
    # Round headlights and the two grille lamps, as discs (centres read off debug_look_front).
    lamps = ((0.762, 0.656, 0.078), (0.44, 0.656, 0.06))
    disc = lambda x, z: any((x - cx) ** 2 + (z - cz) ** 2 < r * r for cx, cz, r in lamps)
    extra.append(_lamp_patch(body, px, mats["lens_front"], "lamps_front", (0.36, 0.86), (0.56, 0.75), True,
                             lambda c: False, force=disc, step=0.01, close=0))
