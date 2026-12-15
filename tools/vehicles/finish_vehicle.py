# Finishes a Tripo AI vehicle GLB to the vehicle GLB contract (src/carModel.ts): game-space size and orientation,
# clean spinning wheels, contract materials, sockets, small texture, Draco GLB.
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/finish_vehicle.py -- <id> [--debug]
#
# Settings per vehicle live in conf/<id>.json next to this file. Box params are game-space metres after scaling
# (x = |x|, i.e. mirrored to both sides; y = up; z = forward). --debug also writes false-colour material renders and
# a plain preview next to the raw download.
#
# Blender works Z-up with the car nose at -Y; the glTF exporter's +Y-up conversion lands that in game space
# (+Z forward, +Y up): game (x, y, z) = Blender (x, z, -y).
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:]
VID = ARGS[0]
DEBUG = "--debug" in ARGS
CFG = json.load(open(os.path.join(HERE, "conf", f"{VID}.json"), encoding="utf-8"))
RAW_DIR = os.path.dirname(CFG["src"])
TEX = CFG.get("tex", 1024)
TWO = CFG.get("two_wheeler", False)  # scooter/moto: wheel_F + wheel_R on the centre line, no cabin


def log(*a):
    print("[finish]", *a, flush=True)


# ---------------------------------------------------------------- import, orient, scale
def import_body():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=CFG["src"])
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in bpy.context.scene.objects:
        o.select_set(o in meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.parent = None
    body.matrix_world = Matrix.Rotation(math.radians(CFG.get("yaw", 0)), 4, "Z") @ body.matrix_world
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.context.scene.objects):
        if o is not body:
            bpy.data.objects.remove(o)
    co = np.array([v.co[:] for v in body.data.vertices])
    mn, mx = co.min(0), co.max(0)
    s = CFG["length"] / (mx[1] - mn[1])
    off = Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]))
    body.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation(off))
    body.name = body.data.name = "body"
    return body


# ---------------------------------------------------------------- texture
def base_image(body):
    for m in body.data.materials:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and any(l.to_socket.name == "Base Color" for l in n.outputs[0].links):
                return n.image
    raise RuntimeError("no base colour texture")


def load_pixels(img):
    if img.size[0] != TEX:
        img.scale(TEX, TEX)
    return np.array(img.pixels[:], dtype=np.float32).reshape(TEX, TEX, 4)


def sample(px, uv):
    x = min(TEX - 1, max(0, int(uv[0] % 1.0 * TEX)))
    y = min(TEX - 1, max(0, int(uv[1] % 1.0 * TEX)))
    return px[y, x, :3]


def hsv(c):
    mx, mn = float(c.max()), float(c.min())
    return mx, (mx - mn) / mx if mx > 1e-4 else 0.0


# ---------------------------------------------------------------- wheels
def find_wheels(body, H):
    co = np.array([v.co[:] for v in body.data.vertices])
    ground = co[co[:, 2] < 0.012 * H]
    if TWO:
        return find_wheels_two(co, ground)
    wheels = []
    for name, sx, front in (("wheel_FL", 1, True), ("wheel_FR", -1, True), ("wheel_RL", 1, False), ("wheel_RR", -1, False)):
        q = ground[(np.sign(ground[:, 0]) == sx) & ((ground[:, 1] < 0) == front)]
        yc = float((q[:, 1].min() + q[:, 1].max()) / 2)
        ax = np.abs(q[:, 0])
        x_in, x_out = float(ax.min()), float(ax.max())
        r = CFG.get("wheel_r") or fit_radius(co, sx, yc, x_in, x_out)
        wheels.append({"name": name, "sx": sx, "yc": yc, "x_in": x_in, "x_out": x_out, "r": r})
        log(f"{name}: hub y={yc:.3f} |x|={x_in:.3f}..{x_out:.3f} r={r:.3f}")
    return wheels


def find_wheels_two(co, ground):
    # Two tyre contact patches at the ends of the ground points (a centre stand touching down sits between them).
    # sx = 0 marks a centre-line wheel: x_in..x_out is then -half..+half tyre width.
    # `hubs` {"F"|"R": [forward m, r, half width]} overrides it when the tyres don't touch down (stand out).
    wheels = []
    for name, front in (("wheel_F", True), ("wheel_R", False)):
        if "hubs" in CFG:
            z, r, hw = CFG["hubs"][name[-1]]
            wheels.append({"name": name, "sx": 0, "yc": -z, "x_in": -hw, "x_out": hw, "r": r})
            log(f"{name}: hub y={-z:.3f} |x|<{hw:.3f} r={r:.3f} (conf)")
            continue
        y_end = ground[:, 1].min() if front else ground[:, 1].max()
        q = ground[np.abs(ground[:, 1] - y_end) < 0.15]
        yc = float((q[:, 1].min() + q[:, 1].max()) / 2)
        hw = float(np.abs(q[:, 0]).max()) + CFG.get("wheel_x_margin", 0.0)
        r = CFG.get("wheel_r") or fit_radius(co, 0, yc, -hw, hw)
        wheels.append({"name": name, "sx": 0, "yc": yc, "x_in": -hw, "x_out": hw, "r": r})
        log(f"{name}: hub y={yc:.3f} |x|<{hw:.3f} r={r:.3f}")
    return wheels


def fit_radius(co, sx, yc, x_in, x_out):
    # Tread vertices lie on a circle of radius r around (yc, r); pick the r most vertices agree with.
    w = x_out - x_in
    if sx:
        m = (np.sign(co[:, 0]) == sx) & (np.abs(co[:, 0]) > x_in + 0.2 * w) & (np.abs(co[:, 0]) < x_out - 0.2 * w) & (np.abs(co[:, 1] - yc) < 0.6)
    else:
        m = (np.abs(co[:, 0]) < 0.3 * w) & (np.abs(co[:, 1] - yc) < 0.6)
    pts = co[m]
    best, best_r = -1, 0.3
    for r in np.arange(0.15 if TWO else 0.2, 0.5, 0.0025):
        d = np.hypot(pts[:, 1] - yc, pts[:, 2] - r)
        n = int((np.abs(d - r) < 0.006).sum())
        if n > best:
            best, best_r = n, float(r)
    return best_r


def in_wheel(co, w, margin):
    side = co.x * w["sx"] > w["x_in"] - 0.03 if w["sx"] else abs(co.x) < w["x_out"] + 0.03
    return side and math.hypot(co.y - w["yc"], co.z - w["r"]) < w["r"] + margin


def cut_wheels(body, wheels, dark_uv):
    # Moves each Tripo wheel into its own object (the UV source for the clean wheel) and patches the body.
    pieces = []
    bm = bmesh.new()
    bm.from_mesh(body.data)
    uvl = bm.loops.layers.uv.active
    margin = CFG.get("wheel_cut_margin", 0.02)
    for w in wheels:
        faces = [f for f in bm.faces if all(in_wheel(v.co, w, margin) for v in f.verts)]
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
        me = bpy.data.meshes.new(w["name"] + "_src")
        piece.to_mesh(me)
        piece.free()
        ob = bpy.data.objects.new(w["name"] + "_src", me)
        bpy.context.scene.collection.objects.link(ob)
        pieces.append(ob)
        edges = {e for f in faces for e in f.edges}
        bmesh.ops.delete(bm, geom=faces, context="FACES_ONLY")
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        border = [e for e in edges if e.is_valid and e.is_boundary]
        filled = bmesh.ops.holes_fill(bm, edges=border, sides=0)["faces"]
        filled = bmesh.ops.triangulate(bm, faces=filled)["faces"]
        for f in filled:
            for l in f.loops:
                l[uvl].uv = dark_uv
        log(f"{w['name']}: cut {len(faces)} faces, patched {len(filled)}")
    bm.to_mesh(body.data)
    bm.free()
    return pieces


def make_wheel(w, piece, mat):
    # The Tripo wheel island itself, re-origined to its hub: unrotated, spins about X.
    hub = Vector((w["sx"] * (w["x_in"] + w["x_out"]) / 2, w["yc"], w["r"]))
    me = piece.data
    me.transform(Matrix.Translation(-hub))
    me.materials.clear()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    piece.name = me.name = w["name"]
    piece.location = hub
    bpy.context.view_layer.objects.active = piece
    for o in bpy.context.scene.objects:
        o.select_set(o is piece)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    return piece


# ---------------------------------------------------------------- materials
def make_materials(img):
    mats = {}
    for name, rough, tex, col in (
        ("paint", 0.4, True, (1, 1, 1)),
        ("baked", 0.65, True, (1, 1, 1)),
        ("glass", 0.1, True, (1, 1, 1)),
        ("lens_front", 0.3, False, (0.95, 0.9, 0.75)),
        ("lens_rear", 0.3, False, (0.8, 0.05, 0.06)),
        ("interior", 0.9, False, (0.03, 0.03, 0.035)),
    ):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = True  # exported single-sided: the interior shell must not hide the cabin
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["Base Color"].default_value = (*col, 1)
        if tex:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = img
            nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        mats[name] = m
    return mats


def in_box(c, b):
    # c: Blender point; box in game metres, x mirrored.
    return all(b[k][0] <= v <= b[k][1] for k, v in (("x", abs(c.x)), ("y", c.z), ("z", -c.y)) if k in b)


def flatten_badges(body, px):
    # Badges: collapse each box's faces onto one texel they cover (the darkest or the lightest, per box).
    me = body.data
    uv = me.uv_layers.active.data
    for b in CFG.get("flatten", []):
        faces = [p for p in me.polygons if in_box(p.center, b)]
        texels = [(float(sample(px, uv[li].uv).max()), uv[li].uv.copy()) for p in faces for li in p.loop_indices]
        if not texels:
            continue
        pick = min(texels, key=lambda t: t[0]) if b.get("to", "dark") == "dark" else max(texels, key=lambda t: t[0])
        for p in faces:
            for li in p.loop_indices:
                uv[li].uv = pick[1]
        log(f"flattened {len(faces)} badge faces to {b.get('to', 'dark')}")


def classify(body, px, mats, H, half_w):
    # Per face, from position and the texture under it: lenses (boxes + red hue), glass (dark above the belt
    # line), paint (light and neutral anywhere on the face: tinting dark texels is harmless), the rest baked.
    me = body.data
    me.materials.clear()
    order = ["paint", "baked", "glass", "lens_front", "lens_rear"]
    for n in order:
        me.materials.append(mats[n])
    idx = {n: i for i, n in enumerate(order)}
    uv = me.uv_layers.active.data
    belt = CFG.get("belt", 0.6) * H
    glass_v = CFG.get("glass_v", 0.52)
    counts = {n: 0 for n in order}
    for p in me.polygons:
        c, n = p.center, p.normal
        samples = [sample(px, uv[li].uv) for li in p.loop_indices]
        col = np.mean(samples, axis=0)
        vs = [hsv(s) for s in samples + [col]]
        vc = hsv(col)[0]
        red = col[0] > 0.25 and col[0] > 1.6 * col[1] and col[0] > 1.6 * col[2]
        if n.y > 0.3 and (any(in_box(c, b) for b in CFG.get("lens_rear", [])) or (red and c.y > 0)):
            kind = "lens_rear"
        elif n.y < -0.3 and any(in_box(c, b) for b in CFG.get("lens_front", [])):
            kind = "lens_front"
        elif c.z > belt and vc < glass_v and abs(c.x) < half_w:
            kind = "glass"
        elif any(v > 0.55 and s < 0.18 for v, s in vs):
            kind = "paint"
        else:
            kind = "baked"
        p.material_index = idx[kind]
        counts[kind] += 1
    log("faces per material", counts)


def normalise_paint(body, px):
    # Paint texels become a neutral brightness map peaking near 1, so the game's paint colour shows true.
    me = body.data
    uv = me.uv_layers.active.data
    mask = np.zeros((TEX, TEX), dtype=bool)
    for p in me.polygons:
        if me.materials[p.material_index].name != "paint":
            continue
        pts = np.array([uv[li].uv[:] for li in p.loop_indices]) * TEX
        for i in range(1, len(pts) - 1):
            tri = pts[[0, i, i + 1]]
            x0, y0 = np.floor(tri.min(0)).astype(int) - 1
            x1, y1 = np.ceil(tri.max(0)).astype(int) + 1
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, TEX - 1), min(y1, TEX - 1)
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            a, b, c = tri
            d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(d) < 1e-9:
                continue
            l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
            l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
            inside = (l1 >= -0.15) & (l2 >= -0.15) & (1 - l1 - l2 >= -0.15)
            mask[y0:y1 + 1, x0:x1 + 1] |= inside
    lum = px[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    ref = float(np.percentile(lum[mask], 85))
    gain = CFG.get("paint_white", 0.97) / max(ref, 1e-3)
    g = np.clip(lum * gain, 0, 1)
    for ch in range(3):
        px[..., ch] = np.where(mask, g, px[..., ch])
    log(f"paint texels {mask.mean() * 100:.1f}% of atlas, 85th pct {ref:.3f} -> gain {gain:.2f}")


# ---------------------------------------------------------------- interior, AO, sockets
def interior(body, mats, H):
    me = body.data
    gi = [i for i, m in enumerate(me.materials) if m.name == "glass"][0]
    pts = []
    for p in me.polygons:
        if p.material_index == gi:
            pts += [me.vertices[v].co.copy() for v in p.vertices]
    if not pts:
        return None
    c = sum(pts, Vector()) / len(pts)
    floor = CFG.get("floor", 0.32) * H
    bm = bmesh.new()
    vs = []
    for v in pts:
        q = Vector((c.x + (v.x - c.x) * 0.9, c.y + (v.y - c.y) * 0.93, v.z - 0.04))
        vs.append(bm.verts.new(q))
        vs.append(bm.verts.new((q.x, q.y, floor)))
    bmesh.ops.convex_hull(bm, input=vs)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)  # seen from inside only: the near wall never hides the far side
    ime = bpy.data.meshes.new("interior")
    bm.to_mesh(ime)
    bm.free()
    ime.materials.append(mats["interior"])
    ob = bpy.data.objects.new("interior", ime)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def bake_ao(objs, strength=0.55, rays=24, dist=0.8):
    # Per-vertex ambient occlusion into COLOR_0 (paint shades by it halfway, see carModel.ts); ground included.
    bms, trees = [], []
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.transform(o.matrix_world)
        bms.append(bm)
    verts, polys, off = [], [], 0
    for bm in bms:
        verts += [v.co.copy() for v in bm.verts]
        polys += [[v.index + off for v in f.verts] for f in bm.faces]
        off += len(bm.verts)
    g = 20.0
    gi = len(verts)
    verts += [Vector((-g, -g, -0.001)), Vector((g, -g, -0.001)), Vector((g, g, -0.001)), Vector((-g, g, -0.001))]
    polys.append([gi, gi + 1, gi + 2, gi + 3])
    tree = BVHTree.FromPolygons(verts, polys)
    dirs = []
    for i in range(rays):
        z = (i + 0.5) / rays
        a = i * 2.399963
        rr = math.sqrt(1 - z * z)
        dirs.append(Vector((math.cos(a) * rr, math.sin(a) * rr, z)))
    for o, bm in zip(objs, bms):
        bm.normal_update()
        occ = []
        for v in bm.verts:
            n = v.normal
            t, b = n.orthogonal().normalized(), None
            b = n.cross(t)
            hit = 0
            for d in dirs:
                w = t * d.x + b * d.y + n * d.z
                if tree.ray_cast(v.co + n * 0.004, w, dist)[0] is not None:
                    hit += 1
            occ.append(1 - strength * hit / rays)
        me = o.data
        att = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for i, a in enumerate(occ):
            att.data[i].color = (a, a, a, 1)
        me.color_attributes.active_color = att
        me.color_attributes.render_color_index = me.color_attributes.find("Col")
        bm.free()


def white_colors(o):
    me = o.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    att = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for d in att.data:
        d.color = (1, 1, 1, 1)
    me.color_attributes.active_color = att


def empty(name, loc, rot_x=0.0):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.15
    e.location = loc
    e.rotation_euler = (rot_x, 0, 0)
    bpy.context.scene.collection.objects.link(e)
    return e


def sockets(body, H):
    if TWO:
        return sockets_two(body, H)
    me = body.data
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    co = np.array([v.co[:] for v in me.vertices])
    gi = [i for i, m in enumerate(me.materials) if m.name == "glass"][0]
    gpts = np.array([me.vertices[v].co[:] for p in me.polygons if p.material_index == gi for v in p.vertices])
    top = co[co[:, 2] > co[:, 2].max() - 0.03]
    roof_y = float(top[:, 1].mean())
    roof = tree.ray_cast(Vector((0, roof_y, H + 1)), Vector((0, 0, -1)))[0]
    out = [empty("socket_roof", roof + Vector((0, 0, CFG.get("roof_lift", 0.0))))]
    # Mirror: just under the windscreen header.
    front_glass = gpts[(gpts[:, 1] < roof_y) & (np.abs(gpts[:, 0]) < 0.25)]
    hdr = front_glass[front_glass[:, 2].argmax()]
    out.append(empty("socket_mirror", Vector((0, hdr[1] + 0.08, hdr[2] - 0.08))))
    # Rear sticker: on the rear window (or the rear panel) at `at` of its height, tilted with the glass.
    rear_glass = gpts[(gpts[:, 1] > roof_y) & (np.abs(gpts[:, 0]) < 0.25)]
    st = CFG.get("sticker", {"at": 0.7})
    if len(rear_glass):
        z = rear_glass[:, 2].min() + st["at"] * (rear_glass[:, 2].max() - rear_glass[:, 2].min())
    else:
        z = st["at"] * H
    hit, n, _, _ = tree.ray_cast(Vector((0, 10, z)), Vector((0, -1, 0)))
    out.append(empty("socket_rear", hit + n * 0.012, math.atan2(n.z, n.y)))
    # Horn: behind the front bumper.
    nose = tree.ray_cast(Vector((0, -10, 0.25 * H)), Vector((0, 1, 0)))[0]
    out.append(empty("socket_horn", nose + Vector((0, 0.15, 0))))
    for e in out:
        log(e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3))
    return out


def sockets_two(body, H):
    # No cabin: roof = top of whatever is highest in the rear half (the delivery box lid), rear = the box's back panel
    # at `sticker.at` of the height, mirror = `mirror` [up, forward] m (the handlebar centre), horn = behind the nose.
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    co = np.array([v.co[:] for v in body.data.vertices])
    rear = co[co[:, 1] > 0]
    top = rear[rear[:, 2] > rear[:, 2].max() - 0.03]
    roof = tree.ray_cast(Vector((0, float(top[:, 1].mean()), H + 1)), Vector((0, 0, -1)))[0]
    out = [empty("socket_roof", roof + Vector((0, 0, CFG.get("roof_lift", 0.0))))]
    up, fwd = CFG["mirror"]
    out.append(empty("socket_mirror", Vector((0, -fwd, up))))
    hit, n, _, _ = tree.ray_cast(Vector((0, 10, CFG["sticker"]["at"] * H)), Vector((0, -1, 0)))
    out.append(empty("socket_rear", hit + n * 0.012, math.atan2(n.z, n.y)))
    nose = tree.ray_cast(Vector((0, -10, CFG.get("horn_at", 0.5) * H)), Vector((0, 1, 0)))[0]
    out.append(empty("socket_horn", nose + Vector((0, 0.1, 0))))
    for e in out:
        log(e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3))
    return out


# ---------------------------------------------------------------- donor parts (livery, passenger)
def donor_parts(sock):
    d = CFG.get("donor")
    if not d:
        return []
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=d["src"])
    new = [o for o in bpy.context.scene.objects if o not in before]
    old = {o.name.split(".")[0]: o for o in new}  # donor sockets come in as socket_*.001
    keep = []
    roof_new = next(e for e in sock if e.name == "socket_roof").location
    mir_new = next(e for e in sock if e.name == "socket_mirror").location
    roof_old = old["socket_roof"].matrix_world.translation.copy()
    mir_old = old["socket_mirror"].matrix_world.translation.copy()
    for o in new:
        if o.name.split(".")[0] not in d["parts"]:
            bpy.data.objects.remove(o)
            continue
        o.name = o.name.split(".")[0]
        if o.name == "passenger":
            shift = Vector((0, mir_new.y - mir_old.y, mir_new.z - mir_old.z))
        else:
            shift = roof_new - roof_old
        o.location = o.matrix_world.translation + shift
        for m in o.data.materials:
            if m.name.startswith("baked"):
                m.name = "baked_livery"
        keep.append(o)
    log("donor parts", [o.name for o in keep])
    return keep


# ---------------------------------------------------------------- export, previews
def write_image(img, px):
    img.pixels[:] = px.ravel()
    img.update()


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
        export_texcoords=True, export_normals=True, export_image_format="WEBP", export_image_quality=CFG.get("webp_quality", 82),
        export_vertex_color="ACTIVE", export_cameras=False, export_lights=False, export_extras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_texcoord_quantization=12,
        export_draco_color_quantization=8,
    )


def render_debug(objs, tag, false_colour):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1000, 640
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.57, 0.62, 1)
    sc.world = w
    saved = {}
    if false_colour:
        pal = {"paint": (0.1, 0.35, 1), "baked": (0.5, 0.5, 0.5), "glass": (0, 1, 0.3), "lens_front": (1, 1, 0), "lens_rear": (1, 0, 0), "interior": (0.6, 0, 0.6)}
        for m in bpy.data.materials:
            if m.name in pal:
                b = m.node_tree.nodes["Principled BSDF"]
                saved[m.name] = [(l.from_socket, l.to_socket) for l in m.node_tree.links if l.to_socket == b.inputs["Base Color"]]
                for l in list(m.node_tree.links):
                    if l.to_socket == b.inputs["Base Color"]:
                        m.node_tree.links.remove(l)
                saved[m.name + "#c"] = tuple(b.inputs["Base Color"].default_value)
                b.inputs["Base Color"].default_value = (*pal[m.name], 1)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = CFG["length"] * 1.15
    ctr = Vector((0, 0, 0.7))
    for name, d in (("side", (1, 0, 0)), ("front", (0, -1, 0.0)), ("back", (0, 1, 0.0)), ("q", (1, -1, 0.6)), ("q2", (-1, 1, 0.6))):
        d = Vector(d).normalized()
        cam.location = ctr + d * 10
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(RAW_DIR, f"debug_{tag}_{name}.png")
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    if false_colour:
        for m in bpy.data.materials:
            if m.name in pal:
                nt = m.node_tree
                for fs, ts in saved[m.name]:
                    nt.links.new(fs, ts)
                nt.nodes["Principled BSDF"].inputs["Base Color"].default_value = saved[m.name + "#c"]


# Optional per-vehicle tweaks: conf/<id>_hooks.py may define functions named after the stages below; each gets the
# script's working state as keyword arguments (so per-vehicle fixes never need edits to this shared script).
HOOKS = {}
_hook_file = os.path.join(HERE, "conf", f"{VID}_hooks.py")
if os.path.exists(_hook_file):
    exec(open(_hook_file, encoding="utf-8").read(), HOOKS)


def hook(stage, **ctx):
    if stage in HOOKS:
        log(f"hook {stage}")
        HOOKS[stage](**ctx)


def main():
    body = import_body()
    co = np.array([v.co[:] for v in body.data.vertices])
    H = float(co[:, 2].max())
    side = co[(co[:, 2] > 0.3 * H) & (co[:, 2] < 0.5 * H)]
    half_w = float(np.abs(side[:, 0]).max())
    log(f"size L={CFG['length']} W={co[:, 0].max() - co[:, 0].min():.3f} (body {2 * half_w:.3f}) H={H:.3f}, tris {len(body.data.polygons)}")
    img = base_image(body)
    px = load_pixels(img)
    lum = px[..., :3].max(axis=2)
    dy, dx = np.unravel_index(np.argmin(lum + (px[..., 3] < 0.5)), lum.shape)
    dark_uv = ((dx + 0.5) / TEX, (dy + 0.5) / TEX)

    wheels = find_wheels(body, H)
    pieces = cut_wheels(body, wheels, dark_uv)
    mats = make_materials(img)
    wheel_obs = [make_wheel(w, s, mats["baked"]) for w, s in zip(wheels, pieces)]
    hook("before_classify", body=body, wheels=wheel_obs, mats=mats, px=px, H=H, half_w=half_w)
    flatten_badges(body, px)
    classify(body, px, mats, H, half_w)
    normalise_paint(body, px)
    write_image(img, px)
    inside = interior(body, mats, H)
    sock = sockets(body, H)
    donors = donor_parts(sock)
    extra = []
    hook("before_bake", body=body, wheels=wheel_obs, mats=mats, px=px, img=img, H=H, half_w=half_w, sockets=sock, extra=extra)
    write_image(img, px)
    shaded = [body] + wheel_obs + extra
    bake_ao(shaded)
    for o in [inside] + donors:
        if o is not None and not o.data.color_attributes:
            white_colors(o)
    objs = shaded + ([inside] if inside else []) + donors + sock
    tris = sum(len(p.vertices) - 2 for o in objs if o.type == "MESH" for p in o.data.polygons)
    log(f"total tris {tris}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RAW_DIR, f"{VID}_finished.blend"))
    out = os.path.join(REPO, CFG["out"])
    export(objs, out)
    log(f"wrote {out} {os.path.getsize(out) / 1e6:.2f} MB")
    if DEBUG:
        render_debug(objs, "mat", True)
        render_debug(objs, "look", False)


main()
