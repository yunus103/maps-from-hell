# Minimal-touch finish of a Tripo H3.5 HD vehicle (remake/<id>/<id>_h35_hd.glb) to the GLB contract (src/carModel.ts):
# no smoothing, no geometry rebuild, Tripo's own texture everywhere. Only: weld + scale + ground, wheels split by the
# tyre cylinder, gentle collapse decimation, and a paint/baked material split on the same UVs.
#   paint: greyscale copy of the texture (the game multiplies it by the paint colour)
#   baked: the original colour texture (glass, lights, trim, tyres, everything that is not body colour)
#   COLOR_0 white (the game's paint material reads vertex colours).
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P assets/raw/vehicles/remake/finish_min.py -- <id> [--raw] [--no-export]
#   --raw renders the untouched Tripo model (scaled) with the same cameras into review_min/ for comparison.
#
# Blender Z-up, nose at -Y; game (x, y, z) = Blender (x, z, -y). Per-vehicle overrides: <id>/min.json.
import bpy, bmesh, math, os, sys, json
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
VID = ARGS[0]
RAW = "--raw" in ARGS
EXPORT = "--no-export" not in ARGS and not RAW
VDIR = os.path.join(HERE, VID)
SRC = os.path.join(VDIR, f"{VID}_h35_hd.glb")
OUT = os.path.join(REPO, "public", "models", "vehicles", f"{VID}.glb")
REVIEW = os.path.join(VDIR, "review_min")

C = {
    "length": 4.5, "two_wheels": False, "body_tris": 70000, "wheel_tris": 2500, "tex": 2048,
    "wheel_r": 0.33,          # guess for the circle fit window
    "hubs": None,             # {"y": [front, rear], "r": r} or moto {"y": [...], "r": [rf, rr]} to skip the fit
    "wheel_xmax": None,       # moto: |x| limit of the wheel cylinder (engine case is fused to the rear tyre)
    "paint_hsv": [0.07, 0.19, 0.35, 0.30],  # hue lo, hue hi, sat min, val min of the (yellow) concept body colour
    "paint_share": 0.15,       # fraction of a face's samples that must be body colour
    "paint_gain_to": 0.93,    # median paint luminance after normalising the grey map
    "belt": 0.52, "glass_v": 0.30,  # dark texels above belt*H near the centre line: windscreen/rear glass (sockets only)
    "sticker": {"on": "glass", "at": 0.7}, "roof_y": None, "roof_lift": 0.004, "mirror": None, "rear": None,
    "horn_z": 0.45, "donor": None,
}
VEH = {
    "sedan":   {"length": 4.52, "donor": {"src": "../../sedan_v2_scripted.glb",
                                          "parts": {"courier_box": "roof", "roof_rack": "roof", "passenger": "mirror"}}},
    "taxi":    {"length": 4.54},
    "van":     {"length": 4.92, "wheel_r": 0.36, "sticker": {"on": "panel", "at": 0.62}},
    "minivan": {"length": 4.29, "wheel_r": 0.345, "sticker": {"on": "glass", "at": 0.6}},
    "hatch":   {"length": 3.81, "wheel_r": 0.31},
    "esuv":    {"length": 4.59, "wheel_r": 0.37, "sticker": {"on": "panel", "at": 0.62}},
    "muscle":  {"length": 4.79, "wheel_r": 0.35, "sticker": {"on": "glass", "at": 0.5}},
    "moto":    {"length": 1.91, "two_wheels": True, "body_tris": 35000, "wheel_tris": 2500, "wheel_r": 0.245,
                "wheel_xmax": 0.075, "sticker": {"on": "panel", "at": 0.5},
                "donor": {"src": "../../moto_v2_scripted.glb", "parts": {"rider": [0, 0.049, 0.058]}}},
}
STICKER_GAME = {"sedan": [1.1, 0.16], "moto": [0.44, 0.19], "van": [1.2, 0.18], "minivan": [1.0, 0.16], "taxi": [1.0, 0.15],
                "hatch": [0.9, 0.14], "esuv": [0.7, 0.12], "muscle": [0.8, 0.14]}
C.update(VEH.get(VID, {}))
_cfg = os.path.join(VDIR, "min.json")
if os.path.exists(_cfg):
    C.update(json.load(open(_cfg)))
if os.environ.get("BODY_TRIS"):  # A/B tests: BODY_TRIS=60000 TAG=60k ... --no-export
    C["body_tris"] = int(os.environ["BODY_TRIS"])


def log(*a):
    print(f"[{VID}]", *a, flush=True)


def select_only(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def vcoords(me):
    a = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def tri_arrays(me):
    n = len(me.polygons)
    ls = np.empty(n, dtype=np.int64)
    me.polygons.foreach_get("loop_start", ls)
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    return ls, lv, uv.reshape(-1, 2)


# ---------------------------------------------------------------- import
def import_body():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    select_only(meshes[0])
    for m in meshes:
        m.select_set(True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    mw = body.matrix_world.copy()
    body.parent = None
    body.matrix_world = Matrix()
    body.data.transform(mw)
    for o in list(bpy.context.scene.objects):
        if o is not body:
            bpy.data.objects.remove(o)
    me = body.data
    if not RAW:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bm.to_mesh(me)
        bm.free()
        log(f"removed {len(loose)} loose verts")
    co = vcoords(me)
    mn, mx = co.min(0), co.max(0)
    s = C["length"] / (mx[1] - mn[1])
    me.transform(Matrix.Scale(s, 4) @ Matrix.Translation(Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]))))
    body.name = me.name = "body"
    co = vcoords(me)
    log(f"scale x{s:.3f}, tris {len(me.polygons)}, size {np.round(co.max(0) - co.min(0), 3)}")
    return body


def base_image(ob):
    for m in ob.data.materials:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                return n.image
    raise RuntimeError("no texture")


def pixels(img):
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)[:, :, :3]


# ---------------------------------------------------------------- wheels
def fit_wheel(co, yc, x_lo, x_hi, r0):
    # Lower half of the tyre is free of arches: chord half-width h at height z gives r = (h^2 + z^2) / 2z.
    m = (co[:, 0] > x_lo) & (co[:, 0] < x_hi) & (np.abs(co[:, 1] - yc) < 1.15 * r0)
    p = co[m]
    rs, cs = [], []
    for z in np.linspace(0.05, 0.6, 12) * r0:
        b = p[np.abs(p[:, 2] - z) < 0.006]
        if len(b) < 6:
            continue
        lo, hi = np.percentile(b[:, 1], 1), np.percentile(b[:, 1], 99)
        h = (hi - lo) / 2
        rs.append((h * h + z * z) / (2 * z))
        cs.append((hi + lo) / 2)
    if not rs:
        return yc, r0
    return float(np.median(cs)), float(np.median(rs))


def find_wheels(body):
    co = vcoords(body.data)
    ground = co[co[:, 2] < 0.012 + co[:, 2].min()]
    if C["two_wheels"]:
        specs = (("wheel_F", 0, True), ("wheel_R", 0, False))
    else:
        specs = (("wheel_FL", 1, True), ("wheel_FR", -1, True), ("wheel_RL", 1, False), ("wheel_RR", -1, False))
    wheels = []
    for i, (name, sx, front) in enumerate(specs):
        m = (ground[:, 1] < 0) if front else (ground[:, 1] > 0)
        if sx:
            m &= ground[:, 0] * sx > 0.1
        g = ground[m]
        yc = float(np.median(g[:, 1]))
        if sx:
            xo, xi = float(np.abs(g[:, 0]).max()), float(np.abs(g[:, 0]).min())
            x_lo, x_hi = (xi, xo) if sx > 0 else (-xo, -xi)
        else:
            xo = C["wheel_xmax"] or float(np.abs(g[:, 0]).max())
            xi = -xo
            x_lo, x_hi = -xo, xo
        if C["hubs"]:
            yc = C["hubs"]["y"][0 if front else 1]
            r = C["hubs"]["r"]
            r = r[0 if front else 1] if isinstance(r, list) else r
        else:
            yc, r = fit_wheel(co, yc, x_lo, x_hi, C["wheel_r"])
        hub = Vector((0.0 if not sx else sx * (xi + xo) / 2, yc, r))
        wheels.append({"name": name, "sx": sx, "hub": hub, "r": r, "xi": xi, "xo": xo})
        log(f"{name}: hub y {yc:.3f} r {r:.3f} tread |x| {xi:.3f}..{xo:.3f}")
    return wheels


def split_wheels(body, wheels, replace_rims=False):
    objs = []
    for w in wheels:
        me = body.data
        co = vcoords(me)
        d = np.hypot(co[:, 1] - w["hub"].y, co[:, 2] - w["hub"].z)
        if w["sx"]:
            x = co[:, 0] * w["sx"]
            # A generated hub can protrude beyond the footprint. Remove it all
            # when fitting replacement wheels or it stays fixed as the car rolls.
            outside = True if replace_rims else x < w["xo"] + 0.03
            inside = (x > w["xi"] - 0.09) & outside & (d < w["r"] + 0.01)
        else:
            inside = (np.abs(co[:, 0]) < w["xo"] + (0 if C["wheel_xmax"] else 0.03)) & (d < w["r"] + 0.01)
        n = len(me.polygons)
        ls = np.empty(n, dtype=np.int64)
        me.polygons.foreach_get("loop_start", ls)
        lt = np.empty(n, dtype=np.int64)
        me.polygons.foreach_get("loop_total", lt)
        lv = np.empty(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", lv)
        sel = np.ones(n, dtype=bool)
        for k in range(3):
            sel &= inside[lv[ls + np.minimum(k, lt - 1)]]
        select_only(body)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        me.polygons.foreach_set("select", sel)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        new = [o for o in bpy.context.selected_objects if o is not body][0]
        new.name = new.data.name = w["name"]
        new.data.transform(Matrix.Translation(-w["hub"]))
        new.location = w["hub"]
        log(f"{w['name']}: {sel.sum()} faces")
        objs.append(new)
    return objs


def decimate(ob, target):
    n = len(ob.data.polygons)
    if n <= target:
        return
    select_only(ob)
    mod = ob.modifiers.new("dec", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = target / n
    bpy.ops.object.modifier_apply(modifier=mod.name)
    log(f"{ob.name}: {n} -> {len(ob.data.polygons)} tris")


# ---------------------------------------------------------------- materials
def face_samples(me, px):
    # 7 texel samples per triangle (centroid + 6 interior points), nearest texel
    ls, lv, uv = tri_arrays(me)
    h, w, _ = px.shape
    a, b, c = uv[ls], uv[ls + 1], uv[ls + 2]
    bary = [(1 / 3, 1 / 3, 1 / 3), (0.6, 0.2, 0.2), (0.2, 0.6, 0.2), (0.2, 0.2, 0.6), (0.1, 0.45, 0.45),
            (0.45, 0.1, 0.45), (0.45, 0.45, 0.1)]
    out = []
    for u, v, t in bary:
        p = a * u + b * v + c * t
        x = np.clip((p[:, 0] % 1.0) * w, 0, w - 1).astype(np.int64)
        y = np.clip((p[:, 1] % 1.0) * h, 0, h - 1).astype(np.int64)
        out.append(px[y, x])
    return np.stack(out, 1)  # (faces, 7, 3)


def hsv(c):
    mx, mn = c.max(-1), c.min(-1)
    d = mx - mn
    hue = np.zeros_like(mx)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    nz = d > 1e-6
    i = nz & (mx == r)
    hue[i] = ((g[i] - b[i]) / d[i]) % 6
    i = nz & (mx == g) & (mx != r)
    hue[i] = (b[i] - r[i]) / d[i] + 2
    i = nz & (mx == b) & (mx != r) & (mx != g)
    hue[i] = (r[i] - g[i]) / d[i] + 4
    return hue / 6, np.where(mx > 0, d / np.maximum(mx, 1e-6), 0), mx


def paint_faces(me, px):
    s = face_samples(me, px)
    hu, sa, va = hsv(s)
    lo, hi, smin, vmin = C["paint_hsv"]
    body = (hu >= lo) & (hu <= hi) & (sa >= smin) & (va >= vmin)
    return body.mean(1) >= C["paint_share"], s


def make_materials(img, px_small, paint_lum):
    # paint map: luminance, normalised so the median body texel lands at paint_gain_to
    lum = px_small @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    gain = C["paint_gain_to"] / max(float(np.median(paint_lum)), 1e-3)
    g = np.clip(lum * gain, 0, 1)
    h, w = g.shape
    grey = bpy.data.images.new(f"{VID}_paint", w, h)
    grey.pixels.foreach_set(np.dstack([g, g, g, np.ones_like(g)]).astype(np.float32).ravel())
    grey.file_format = "PNG"
    log(f"paint map gain {gain:.2f}")
    mats = {}
    for name, im in (("paint", grey), ("baked", img)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = im
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Metallic"].default_value = 0
        b.inputs["Roughness"].default_value = 0.45 if name == "paint" else 0.6
        mats[name] = m
    return mats


def hide_body_colour(img, px, paint_samples):
    # Body colour may only show through `paint`; body-coloured texels a `baked` face catches at a border would stay
    # yellow under any paint, so they go dark (they sit next to trim/glass). Narrow window around the measured body hue.
    hu, sa, va = hsv(paint_samples)
    lo, hi, smin, vmin = C["paint_hsv"]
    ok = (hu >= lo) & (hu <= hi) & (sa >= smin) & (va >= vmin)
    h0 = float(np.median(hu[ok]))
    H, S, V = hsv(px)
    m = (np.abs(H - h0) < 0.025) & (S >= smin) & (V >= vmin)
    out = np.dstack([px.copy(), np.ones(px.shape[:2], dtype=np.float32)])
    out[m, :3] = 0.08
    img.pixels.foreach_set(out.astype(np.float32).ravel())
    log(f"body hue {h0:.3f}: {m.mean():.1%} texels darkened in the colour map")


def assign(ob, mats, is_paint):
    me = ob.data
    me.materials.clear()
    me.materials.append(mats["paint"])
    me.materials.append(mats["baked"])
    me.polygons.foreach_set("material_index", np.where(is_paint, 0, 1).astype(np.int32))


def keep_normals(o, ref):
    # decimation loses Tripo's shading: copy the full-resolution normals back (nearest face, interpolated)
    select_only(o)
    bpy.ops.object.shade_smooth()
    m = o.modifiers.new("dt", "DATA_TRANSFER")
    m.object = ref
    m.use_loop_data = True
    m.data_types_loops = {"CUSTOM_NORMAL"}
    m.loop_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(ref)


def white_colors(o):
    me = o.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    att = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    att.data.foreach_set("color", np.ones(len(me.vertices) * 4, dtype=np.float32))
    me.color_attributes.active_color = att


# ---------------------------------------------------------------- sockets
def empty(name, loc, rot_x=0.0):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.15
    e.location = loc
    e.rotation_euler = (rot_x, 0, 0)
    bpy.context.scene.collection.objects.link(e)
    return e


def sockets(body, samples):
    me = body.data
    tree = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    co = vcoords(me)
    H = co[:, 2].max()
    n = len(me.polygons)
    cen = np.empty(n * 3)
    me.polygons.foreach_get("center", cen)
    cen = cen.reshape(-1, 3)
    dark = samples.max(-1).mean(1) < C["glass_v"]
    gpts = cen[dark & (cen[:, 2] > C["belt"] * H) & (np.abs(cen[:, 0]) < 0.3)]
    out = []
    ry = C["roof_y"] if C["roof_y"] is not None else float(np.median(co[co[:, 2] > H - 0.06][:, 1]))
    hit = tree.ray_cast(Vector((0, ry, H + 2)), Vector((0, 0, -1)))[0]
    out.append(empty("socket_roof", hit + Vector((0, 0, C["roof_lift"]))))
    if C["mirror"]:
        out.append(empty("socket_mirror", Vector(C["mirror"])))
    else:
        front = gpts[gpts[:, 1] < ry]
        hdr = front[front[:, 2].argmax()]
        out.append(empty("socket_mirror", Vector((0, hdr[1] + 0.10, hdr[2] - 0.08))))
    st = C["sticker"]
    if C["rear"]:
        z = C["rear"][1]
    elif st["on"] == "glass":
        rear = gpts[gpts[:, 1] > ry]
        z = rear[:, 2].min() + st["at"] * (rear[:, 2].max() - rear[:, 2].min())
    else:
        z = st["at"] * H
    hit, nrm, _, _ = tree.ray_cast(Vector((0, 10, z)), Vector((0, -1, 0)))
    out.append(empty("socket_rear", hit + nrm * 0.012, math.atan2(nrm.z, nrm.y)))
    nose = tree.ray_cast(Vector((0, -10, C["horn_z"])), Vector((0, 1, 0)))[0]
    out.append(empty("socket_horn", nose + Vector((0, 0.15, 0))))
    for e in out:
        g = e.location
        log(e.name, "game", (round(g.x, 3), round(g.z, 3), round(-g.y, 3)), "rx", round(e.rotation_euler.x, 3))
    return out


def donors(sock):
    d = C["donor"]
    if not d:
        return []
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.normpath(os.path.join(VDIR, d["src"])))
    new = [o for o in bpy.data.objects if o not in before]
    old = {o.name.split(".")[0]: o for o in new}
    smap = {s.name: s for s in sock}
    keep = []
    for part, anchor in d["parts"].items():
        o = old.get(part)
        if not o:
            log("donor part missing", part)
            continue
        if isinstance(anchor, list):
            delta = Vector(anchor)
        else:
            delta = smap[f"socket_{anchor}"].location - old[f"socket_{anchor}"].matrix_world.translation
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = Matrix.Translation(delta) @ mw
        o.name = part
        keep.append(o)
        log(f"donor {part} moved by {np.round(delta, 3)}")
    for o in new:
        if o not in keep:
            bpy.data.objects.remove(o)
    return keep


# ---------------------------------------------------------------- export, renders
def export(objs, path, *, quality=80, position_bits=14, uv_bits=12):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
        export_texcoords=True, export_normals=True, export_image_format="WEBP", export_image_quality=quality,
        export_vertex_color="ACTIVE", export_cameras=False, export_lights=False, export_extras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=position_bits, export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=uv_bits,
        export_draco_color_quantization=8,
    )


STOCK = {"sedan": 0x5a9be8, "moto": 0xd9452e, "van": 0xf0dcb0, "minivan": 0xc9c4b8, "taxi": 0xe2b231, "hatch": 0xd23b3b,
         "esuv": 0x2f6e8f, "muscle": 0xc8471f}


def review(paint_mat):
    if paint_mat:  # preview the game: grey map x stock paint colour
        ph = int(os.environ.get("PAINT", "0"), 16) or STOCK.get(VID, 0x5a9be8)
        pc = [((ph >> s) & 255) / 255 for s in (16, 8, 0)]
        pc = [c ** 2.2 for c in pc]
        nt = paint_mat.node_tree
        b = nt.nodes["Principled BSDF"]
        t = [n for n in nt.nodes if n.type == "TEX_IMAGE"][0]
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        nt.links.new(t.outputs["Color"], mul.inputs["A"])
        mul.inputs["B"].default_value = (*pc, 1)
        nt.links.new(mul.outputs["Result"], b.inputs["Base Color"])
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1100, 760
    sc.view_settings.view_transform = "Standard"
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.2
    sun.rotation_euler = (math.radians(40), math.radians(10), math.radians(150))
    sc.collection.objects.link(sun)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.72, 0.74, 0.78, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    ground = bpy.data.objects.new("ground", bpy.data.meshes.new("ground"))
    ground.data.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    sc.collection.objects.link(ground)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    k = C["length"] / 4.5
    ctr = Vector((0, 0, 0.7 * k if not C["two_wheels"] else 0.6))
    os.makedirs(REVIEW, exist_ok=True)
    tag = "raw" if RAW else os.environ.get("TAG", "min")

    def shoot(views, suffix=""):
        for name, d, dist in views:
            d = Vector(d).normalized()
            cam.location = ctr + d * dist * max(k, 0.55)
            cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(REVIEW, f"{VID}_{tag}_{name}{suffix}.png")
            bpy.ops.render.render(write_still=True)

    shoot([("front", (0, -1, 0.18), 6.5), ("rear", (0, 1, 0.18), 6.5), ("side", (1, 0, 0.08), 8.5),
           ("q_front", (1, -0.9, 0.45), 7.5), ("q_rear", (-1, 0.9, 0.45), 7.5), ("close", (1, -0.55, 0.25), 3.6),
           ("chase", (0.25, 1, 0.42), 7.0)])
    if RAW:
        return

    def mat(c):
        m = bpy.data.materials.new("mk")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = 1.0
        return m
    st = STICKER_GAME.get(VID, [1.0, 0.15])
    roof = [0.25, 0.175, 0.06] if VID == "moto" else [0.5, 0.35, 0.12]
    for sname, shape, size, col in (("socket_rear", "plane", st, (1, 0, 1)), ("socket_roof", "box", roof, (0, 1, 1)),
                                    ("socket_mirror", "ball", [0.04], (0, 1, 0)), ("socket_horn", "ball", [0.05], (1, 0.5, 0))):
        so = bpy.data.objects.get(sname)
        bm = bmesh.new()
        if shape == "plane":
            w_, h_ = size
            bm.faces.new([bm.verts.new(v) for v in ((-w_ / 2, 0, -h_ / 2), (w_ / 2, 0, -h_ / 2), (w_ / 2, 0, h_ / 2), (-w_ / 2, 0, h_ / 2))])
        elif shape == "box":
            bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(size[1], size[0], size[2]), verts=bm.verts)
            bmesh.ops.translate(bm, vec=(0, 0, size[2] / 2), verts=bm.verts)
        else:
            bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=size[0])
        me = bpy.data.meshes.new("mk")
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new("mk_" + sname, me)
        o.data.materials.append(mat(col))
        sc.collection.objects.link(o)
        o.matrix_world = so.matrix_world.copy()
    shoot([("q_rear", (-1, 0.9, 0.45), 7.5), ("side", (1, 0, 0.08), 8.5)], "_sockets")


def main():
    body = import_body()
    if RAW:
        review(None)
        return
    img = base_image(body)
    px = pixels(img)
    log(f"texture {img.size[0]}x{img.size[1]}")
    wheels = find_wheels(body)
    wobs = split_wheels(body, wheels)
    refs = []
    for o in [body] + wobs:
        r = o.copy()
        r.data = o.data.copy()
        bpy.context.scene.collection.objects.link(r)
        refs.append(r)
    decimate(body, C["body_tris"])
    for w in wobs:
        decimate(w, C["wheel_tris"])
    bp, samples = paint_faces(body.data, px)
    wp = [np.zeros(len(w.data.polygons), dtype=bool) for w in wobs]  # wheels: all baked
    paint_lum = (samples[bp] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)).ravel()
    log(f"paint faces {bp.mean():.2%}")
    img.scale(C["tex"], C["tex"])
    small = pixels(img)
    hide_body_colour(img, small, samples[bp])
    mats = make_materials(img, small, paint_lum)
    assign(body, mats, bp)
    for w, p in zip(wobs, wp):
        assign(w, mats, p)
    objs = [body] + wobs
    for o, r in zip(objs, refs):
        keep_normals(o, r)
        white_colors(o)
    zmin = min(min((o.matrix_world @ v.co).z for v in o.data.vertices) for o in wobs)
    for o in objs:
        o.location.z -= zmin
    bpy.context.view_layer.update()
    sock = sockets(body, samples)
    extra = donors(sock)
    for o in extra:
        if o.type == "MESH" and not o.data.color_attributes:
            white_colors(o)
    out = objs + sock + extra
    tris = sum(len(p.vertices) - 2 for o in out if o.type == "MESH" for p in o.data.polygons)
    log(f"total tris {tris}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(VDIR, f"{VID}_min.blend"))
    if EXPORT:
        export(out, OUT)
        log(f"wrote {OUT} {os.path.getsize(OUT) / 1e6:.2f} MB")
    review(mats["paint"])


if __name__ == "__main__":
    main()
