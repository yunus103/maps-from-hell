# Kurye Motoru: Tripo scooter with its centre stand down (tyres float 1 cm) and a smoked windscreen baked opaque. The rider comes from the old scripted moto (it was part of that body) and is bent
# onto this scooter's seat, grips and floorboard.
import bpy, bmesh
import numpy as np
from mathutils import Vector

OLD = "C:/PROJECTS/maps-from-hell/assets/raw/vehicles/tripo/moto/old_scripted_moto.glb"


def log(*a):
    print("[finish] moto:", *a, flush=True)


def before_classify(body, wheels, px, **_):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    # Centre stand: the low parts between the wheels (game z -0.5..-0.05, Blender y = -z).
    stand = [f for f in bm.faces if max(v.co.z for v in f.verts) < 0.2 and 0.05 < f.calc_center_median().y < 0.5]
    bmesh.ops.delete(bm, geom=stand, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Tyres touch y = 0 once the stand is gone.
    lift = min((w.matrix_world @ v.co).z for w in wheels for v in w.data.vertices)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, -lift))
    bm.to_mesh(body.data)
    bm.free()
    for w in wheels:
        w.location.z -= lift
    log(f"stand {len(stand)} faces removed, lowered {lift:.3f}")
    find_windscreen(body, px)


SCREEN = {}


def texel(px, u):
    n = px.shape[0]
    return min(n - 1, int(u[1] % 1 * n)), min(n - 1, int(u[0] % 1 * n))


def find_windscreen(body, px):
    # Smoked grey faces up front above the bars; their texels are kept from before the paint normalisation.
    me = body.data
    uv = me.uv_layers.active.data
    faces, keep = [], {}
    for p in me.polygons:
        c = p.center
        if c.z > 1.0 and -0.85 < c.y < -0.45 and abs(c.x) < 0.2:
            col = np.mean([px[texel(px, uv[li].uv)][:3] for li in p.loop_indices], 0)
            if 0.2 < col.max() < 0.88 and col.max() - col.min() < 0.12:
                faces.append(p.index)
    for i in faces:
        us = np.array([uv[li].uv[:] for li in me.polygons[i].loop_indices]) % 1 * px.shape[0]
        x0, y0 = np.floor(us.min(0)).astype(int)
        x1, y1 = np.ceil(us.max(0)).astype(int)
        keep[(y0, y1, x0, x1)] = px[y0:y1 + 1, x0:x1 + 1].copy()
    SCREEN.update(faces=faces, keep=keep)


def windscreen(body, px):
    me = body.data
    gi = [m.name for m in me.materials].index("glass")
    for i in SCREEN["faces"]:
        me.polygons[i].material_index = gi
    for (y0, y1, x0, x1), t in SCREEN["keep"].items():
        px[y0:y1 + 1, x0:x1 + 1] = t
    log(f"windscreen {len(SCREEN['faces'])} faces -> glass")


def islands(bm):
    seen, out = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        seen.add(f.index)
        stack, comp = [f], []
        while stack:
            g = stack.pop()
            comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        out.append(comp)
    return out


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def rider():
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=OLD, merge_vertices=True)
    new = [o for o in bpy.context.scene.objects if o not in before]
    old = next(o for o in new if o.name.startswith("body"))
    bm = bmesh.new()
    bm.from_mesh(old.data)
    bm.transform(old.matrix_world)
    keep = set()
    for comp in islands(bm):
        co = np.array([v.co[:] for f in comp for v in f.verts])
        mn, mx = co.min(0), co.max(0)  # Blender: x, -forward, up
        if len(comp) >= 100 and mn[2] >= 0.40 and -mx[1] >= -0.30 and -mn[1] <= 0.27 and np.abs(co[:, 0]).max() <= 0.35:
            keep.update(comp)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f not in keep], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    # Old -> new, game metres: seat 0.95 -> 0.80 (whole figure down 0.15, forward 0.05); the arms and gloves bend up
    # and forward onto the higher, further grips; the lower legs rise onto the floorboard (0.34 up).
    for v in bm.verts:
        x, z, y = v.co.x, -v.co.y, v.co.z  # game x, forward, up (old)
        arm = smooth((z + 0.04) / 0.16) if abs(x) > 0.12 and y > 1.0 else 0.0
        leg = smooth((0.95 - y) / 0.35)
        ny = y - 0.15 + 0.07 * arm + 0.08 * leg
        nz = z + 0.05 + 0.07 * arm
        v.co = Vector((x, -nz, ny))
    # The old figure's colours live in its vertex colours (its atlas is white there), and the AO pass below replaces
    # vertex colours: move each face's colour into a small palette texture instead.
    col = bm.loops.layers.float_color.active or bm.loops.layers.color.active
    uvl = bm.loops.layers.uv.active
    old_paint = [i for i, m in enumerate(old.data.materials) if m.name.startswith("paint")]
    pal, N = {}, 64
    for f in bm.faces:
        c = np.mean([l[col][:3] for l in f.loops], 0)
        key = tuple(np.round(np.clip(c, 0, 1) ** (1 / 2.2) * 24).astype(int))  # quantised in display space
        i = pal.setdefault(key, len(pal))
        uv = ((i % N + 0.5) / N, (i // N + 0.5) / N)
        for l in f.loops:
            l[uvl].uv = uv
    painted = sum(1 for f in bm.faces if f.material_index in old_paint)
    img = bpy.data.images.new("rider_palette", N, N)
    px = np.ones((N, N, 4), dtype=np.float32)
    for key, i in pal.items():
        px[i // N, i % N, :3] = (np.array(key) / 24) ** 2.2
    img.pixels[:] = px.ravel()
    img.pack()
    me = bpy.data.meshes.new("rider")
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("rider")
    mat.use_backface_culling = True
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.7
    t = mat.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = img
    t.interpolation = "Closest"
    mat.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
    me.materials.append(mat)
    for p in me.polygons:
        p.material_index = 0
    ob = bpy.data.objects.new("rider", me)
    bpy.context.scene.collection.objects.link(ob)
    for o in new:
        bpy.data.objects.remove(o)
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    log(f"rider palette {len(pal)} colours, {painted} faces were old paint")
    log(f"rider {len(me.polygons)} faces")
    return ob


def before_bake(body, px, extra, **_):
    windscreen(body, px)
    extra.append(rider())
