# Shared kit for the vehicle build scripts (assets/raw/vehicles/build_*.py).
# Geometry is authored in game coordinates (x = driver/left side, y = up, z = forward) and converted to
# Blender's Z-up with P(); the glTF exporter's +Y-up conversion lands it back in game space.
# Look: smooth lofted/bevelled shapes, colours baked per face corner as base colour x AO x height gradient x
# edge highlight (painterly, no textures). Material names follow the vehicle GLB contract.
import bpy, bmesh, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ROOT = r"C:\PROJECTS\maps-from-hell"


def P(x, y, z):
    return Vector((x, -z, y))


def srgb(h):
    c = [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def reset():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.metaballs, bpy.data.curves):
        for d in list(coll):
            coll.remove(d)


# ---------------------------------------------------------------- materials
MATS = {}
MAT_SPEC = {
    # name: (hex, roughness, kind)
    "paint": (0x5a9be8, 0.36, "paint"),
    "baked": (0xffffff, 0.62, "baked"),
    "glass": (0x7fa0b6, 0.06, "glass"),
    "lens_front": (0xfff2c4, 0.25, "lens"),
    "lens_rear": (0xd8323f, 0.25, "lens"),
    "passenger_clothes": (0xffffff, 0.8, "baked"),
    # traffic set: names are src/palette.ts swatches (agentMesh maps material name -> swatch); colour lives in COLOR_0
    "metal": (0x3b3d40, 0.6, "flat"),
    "lamp": (0xf2ead2, 0.3, "flat"),
    "red": (0xb83a30, 0.4, "flat"),
    "white": (0xf3f0ea, 0.5, "flat"),
    "yellow": (0xe2b231, 0.4, "flat"),
    "blue": (0x2f62a0, 0.5, "flat"),
    "orange": (0xd9702e, 0.5, "flat"),
    "concrete": (0xb9b5ad, 0.5, "flat"),
    "green": (0x2f7d4f, 0.5, "flat"),
}


def materials(names):
    for n in names:
        hexc, rough, kind = MAT_SPEC[n]
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = srgb(hexc) + [1]
        b.inputs["Roughness"].default_value = rough
        if kind == "glass":
            b.inputs["Alpha"].default_value = 0.5
            m.surface_render_method = "BLENDED"
            m.use_backface_culling = False
        if kind == "lens":
            b.inputs["Emission Color"].default_value = srgb(hexc) + [1]
            b.inputs["Emission Strength"].default_value = 1.0
        if kind == "glass":
            b.inputs["Alpha"].default_value = 0.4
        if kind == "baked":
            # glTF: baseColorTexture = decal atlas (white texel for plain faces), three multiplies COLOR_0 on top
            tex = m.node_tree.nodes.new("ShaderNodeTexImage")
            tex.image = atlas_image()
            m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
            m["tex"] = tex.name
        m["kind"] = kind
        MATS[n] = m


ATLAS_SIZE = 1024
ATLAS = {  # px rects (x0, y0, x1, y1), top-left origin; painted by make_atlas.py
    "white": (0, 0, 64, 64),
    "plate": (64, 0, 576, 112),
    "sticker": (576, 0, 1024, 112),
    "logo": (0, 256, 512, 512),
    "yoldas": (512, 256, 768, 512),
    "hubcap": (768, 256, 1024, 512),
    "badge": (0, 512, 512, 640),
    "chevron": (512, 512, 1024, 576),
    "sign": (0, 640, 640, 896),
    "slow": (640, 640, 896, 896),
    "banner": (512, 576, 1024, 640),
    "patbadge": (896, 640, 1024, 768),
}
_ATLAS_IMG = []


def atlas_image():
    if not _ATLAS_IMG:
        im = bpy.data.images.load(ROOT + "/assets/raw/vehicles/atlas.png")
        im.name = "vehicle_atlas"
        _ATLAS_IMG.append(im)
    return _ATLAS_IMG[0]


def atlas_uv(name, u, v):
    # u, v in 0..1 across the rect (v = 0 at the rect's bottom edge) -> Blender UV
    x0, y0, x1, y1 = ATLAS[name]
    inset = 2
    x = x0 + inset + (x1 - x0 - 2 * inset) * u
    y = y1 - inset - (y1 - y0 - 2 * inset) * v
    return (x / ATLAS_SIZE, 1 - y / ATLAS_SIZE)


WHITE_UV = atlas_uv("white", 0.5, 0.5)


def decal(corners, region, name="decal", mat="baked", lift=0.0):
    # Flat quad textured with an atlas region. corners: game points bottom-left, bottom-right, top-right, top-left
    # as seen from the front of the decal.
    bm = bmesh.new()
    vs = [bm.verts.new(P(*c)) for c in corners]
    f = bm.faces.new(vs)
    uvl = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uvl].uv = atlas_uv(region, *uv)
    ob = part_from(bm, mat, 0xffffff, name, sharp=0)
    ob.data.shade_flat()
    return ob


def decal_box(x0, x1, y0, y1, z, region, facing=1, name="decal"):
    # Upright decal in an x/y rectangle at depth z, facing +Z (facing=1) or -Z (-1).
    if facing > 0:
        c = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
    else:
        c = [(x1, y0, z), (x0, y0, z), (x0, y1, z), (x1, y1, z)]
    return decal(c, region, name)


def decal_side(x, z0, z1, y0, y1, region, name="decal"):
    # Upright decal on a side plane x = const, facing outward (sign of x); reads front-to-back left to right.
    s = 1 if x > 0 else -1
    if s > 0:
        c = [(x, y0, z1), (x, y0, z0), (x, y1, z0), (x, y1, z1)]
    else:
        c = [(x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0)]
    return decal(c, region, name)


def planar_uv(ob, region, origin, uax, vax, size):
    # Projects every loop of `ob` onto the plane (uax, vax) through origin (game coords), size = full rect width.
    me = ob.data
    uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    o, ua, va = Vector(origin), Vector(uax), Vector(vax)
    for loop in me.loops:
        p = G(me.vertices[loop.vertex_index].co) - o
        u = max(0.0, min(1.0, p.dot(ua) / size + 0.5))
        v = max(0.0, min(1.0, p.dot(va) / size + 0.5))
        uvl.data[loop.index].uv = atlas_uv(region, u, v)


def preview_materials(paint_hex):
    # After export: paint = vertex colour (AO/gradient brightness) x paint colour, as three renders it; the baked
    # material multiplies its atlas by the vertex colour the same way.
    mb = MATS["baked"]
    for bm_ in [mb] + ([MATS["passenger_clothes"]] if "passenger_clothes" in MATS else []):
        nt = bm_.node_tree
        b = nt.nodes["Principled BSDF"]
        a = nt.nodes.new("ShaderNodeVertexColor")
        a.layer_name = "Col"
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1
        if "tex" in bm_:
            nt.links.new(nt.nodes[bm_["tex"]].outputs["Color"], mix.inputs[7])
        else:
            mix.inputs[7].default_value = (1, 1, 1, 1)
        nt.links.new(a.outputs["Color"], mix.inputs[6])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    MATS["paint"].node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 0.15
    m = MATS["paint"]
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    a = nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1
    mix.inputs[7].default_value = srgb(paint_hex) + [1]
    nt.links.new(a.outputs["Color"], mix.inputs[6])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    MATS["_paint_mix"] = mix


def set_preview_paint(hexc):
    MATS["_paint_mix"].inputs[7].default_value = srgb(hexc) + [1]


# ---------------------------------------------------------------- parts
# A part is a temporary mesh object (modifiers allowed) tagged with a material and a base colour.
PARTS = []


def _obj(name, me):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def part_from(bm, mat="baked", col=0xffffff, name="part", smooth=True, sharp=40):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS[mat])  # before the object exists, so the object gets the slot (join relies on it)
    ob = _obj(name, me)
    tag(ob, mat, col, smooth, sharp)
    return ob


def tag(ob, mat, col, smooth=True, sharp=40):
    me = ob.data
    if not me.materials:
        me.materials.append(MATS[mat])
    att = me.attributes.get("base") or me.attributes.new("base", "FLOAT_COLOR", "FACE")
    c = srgb(col) + [1]
    for d in att.data:
        d.color = c
    if smooth:
        me.shade_smooth()
        if sharp:
            me.set_sharp_from_angle(angle=math.radians(sharp))
    else:
        me.shade_flat()
    PARTS.append(ob)
    return ob


def remat_faces(ob, fn):
    # fn(face_center_game, normal_game) -> (material, hex) or None: moves matching faces to another material.
    me = ob.data
    att = me.attributes["base"]
    for p in me.polygons:
        r = fn(G(p.center), G(p.normal))
        if r is None:
            continue
        mat, h = r
        if MATS[mat].name not in [m.name for m in me.materials]:
            me.materials.append(MATS[mat])
        p.material_index = [m.name for m in me.materials].index(MATS[mat].name)
        att.data[p.index].color = srgb(h) + [1]


def recolor_faces(ob, fn):
    # fn(face_center_game, normal_game) -> hex or None; rewrites the base colour of matching faces.
    me = ob.data
    att = me.attributes["base"]
    for p in me.polygons:
        c = p.center
        n = p.normal
        h = fn(G(c), G(n))
        if h is not None:
            att.data[p.index].color = srgb(h) + [1]


def bisect(ob, cuts):
    # Adds edge loops along game-space planes [(point, normal)], so face recolours get clean straight borders.
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for co, no in cuts:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=P(*co), plane_no=P(*no), dist=1e-5)
    bm.to_mesh(ob.data)
    bm.free()


def sharpen_faces(ob, pred):
    # Marks every edge of faces matching pred(center, normal) (game coords) sharp: flat panels shade flat.
    me = ob.data
    sh = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    ek = {tuple(sorted(e.vertices)): e.index for e in me.edges}
    for p in me.polygons:
        if pred(G(p.center), G(p.normal)):
            for k in p.edge_keys:
                sh.data[ek[tuple(sorted(k))]].value = True


def mod(ob, kind, **kw):
    m = ob.modifiers.new(kind.lower(), kind)
    for k, v in kw.items():
        setattr(m, k, v)
    return m


def weighted_normals(ob):
    # Area-weighted custom normals: cleans the shading of boolean n-gons on curved shells.
    m = mod(ob, "WEIGHTED_NORMAL", keep_sharp=True, weight=50)
    apply_mods(ob)


def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return ob


def boolean(ob, cutter, op="DIFFERENCE"):
    m = mod(ob, "BOOLEAN", operation=op, solver="EXACT", object=cutter)
    m.material_mode = "TRANSFER"
    apply_mods(ob)
    if cutter in PARTS:
        PARTS.remove(cutter)
    bpy.data.objects.remove(cutter)


def drop(ob):
    if ob in PARTS:
        PARTS.remove(ob)
    bpy.data.objects.remove(ob)


# ---------------------------------------------------------------- shape builders (game coords)
def rrect_ring(w, yb, yt, rt, rb, crown=0.0, bulge=0.0, n_corner=6, n_top=8, n_side=4, n_bot=4, tuck=0.0):
    # Closed ring (x, y) around a rounded rectangle; top corners radius rt, bottom rb. Starts at bottom centre,
    # runs +x first. crown lifts the top centre, bulge pushes the side midline out, tuck narrows the top.
    h = yt - yb
    rt = min(rt, h * 0.48, w * 0.9)
    rb = min(rb, h * 0.48, w * 0.9)
    pts = []
    for i in range(n_bot):  # bottom, centre -> right
        pts.append((w - rb) * i / n_bot)
    pts = [(x, yb) for x in pts]
    for i in range(n_corner):  # bottom right corner
        a = -math.pi / 2 + math.pi / 2 * i / n_corner
        pts.append((w - rb + rb * math.cos(a), yb + rb + rb * math.sin(a)))
    for i in range(n_side):  # right side
        pts.append((w, yb + rb + (h - rb - rt) * i / n_side))
    for i in range(n_corner):  # top right corner
        a = math.pi / 2 * i / n_corner
        pts.append((w - rt + rt * math.cos(a), yt - rt + rt * math.sin(a)))
    for i in range(n_top):  # top, right -> centre
        pts.append(((w - rt) * (1 - i / n_top), yt))
    # mirror: top centre point, then the left half back down (bottom centre is the first point)
    full = pts + [(0.0, yt)] + [(-x, y) for x, y in reversed(pts)][:-1]
    out = []
    for x, y in full:
        t = (y - yb) / h
        y += crown * (1 - (x / w) ** 2) * max(0.0, 2 * t - 1) ** 2
        s = 1 + bulge * (1 - (2 * t - 1) ** 2) / max(w, 1e-3) - tuck * t
        out.append((x * s, y))
    return out


def loft(stations, ring_fn, caps=True):
    # stations: list of z; ring_fn(z) -> ring [(x, y)] (same length for all). Returns bmesh.
    bm = bmesh.new()
    rings = []
    for z in stations:
        rings.append([bm.verts.new(P(x, y, z)) for x, y in ring_fn(z)])
    n = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if caps:
        # concentric inner rings before the fan: even vertex density, so baked AO shades the cap smoothly
        for ring, z in ((rings[0], stations[0]), (rings[-1], stations[-1])):
            cx = sum(v.co.x for v in ring) / n
            cz = sum(v.co.z for v in ring) / n
            outer = ring
            for s in (0.7, 0.4):
                inner = [bm.verts.new((cx + (v.co.x - cx) * s, ring[0].co.y, cz + (v.co.z - cz) * s)) for v in ring]
                for i in range(n):
                    j = (i + 1) % n
                    bm.faces.new((outer[i], outer[j], inner[j], inner[i]))
                outer = inner
            c = bm.verts.new((cx, ring[0].co.y, cz))
            for i in range(n):
                bm.faces.new((c, outer[(i + 1) % n], outer[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def lerp_keys(keys, z):
    # keys: [(z, *vals)] sorted by z descending or ascending; linear interpolation of vals at z.
    ks = sorted(keys, key=lambda k: k[0])
    if z <= ks[0][0]:
        return ks[0][1:]
    for a, b in zip(ks, ks[1:]):
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            t = t * t * (3 - 2 * t) * 0.5 + t * 0.5  # eased so keys blend softly
            return tuple(x + (y - x) * t for x, y in zip(a[1:], b[1:]))
    return ks[-1][1:]


def prism_x(profile, x0, x1, bevel=0.0, seg=2, mat="baked", col=0xffffff, name="prism", sharp=40):
    # Side profile [(z, y)] extruded across x, optional bevel.
    bm = bmesh.new()
    a = [bm.verts.new(P(x0, y, z)) for z, y in profile]
    b = [bm.verts.new(P(x1, y, z)) for z, y in profile]
    n = len(profile)
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = part_from(bm, mat, col, name, sharp=sharp)
    if bevel:
        mod(ob, "BEVEL", width=bevel, segments=seg, limit_method="ANGLE", angle_limit=math.radians(30))
        apply_mods(ob)
    return ob


def prism_z(profile, z0, z1, bevel=0.0, seg=2, mat="baked", col=0xffffff, name="prism", sharp=40):
    # Front profile [(x, y)] extruded along z.
    bm = bmesh.new()
    a = [bm.verts.new(P(x, y, z0)) for x, y in profile]
    b = [bm.verts.new(P(x, y, z1)) for x, y in profile]
    n = len(profile)
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = part_from(bm, mat, col, name, sharp=sharp)
    if bevel:
        mod(ob, "BEVEL", width=bevel, segments=seg, limit_method="ANGLE", angle_limit=math.radians(30))
        apply_mods(ob)
    return ob


def rbox(x0, x1, y0, y1, z0, z1, bevel=0.01, seg=2, mat="baked", col=0xffffff, name="box", sharp=40, rot=None, pivot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        gx = x0 + (v.co.x + 0.5) * (x1 - x0)
        gy = y0 + (v.co.z + 0.5) * (y1 - y0)
        gz = z0 + (-v.co.y + 0.5) * (z1 - z0)
        v.co = P(gx, gy, gz)
    ob = part_from(bm, mat, col, name, sharp=sharp)
    if max(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)) < 0.3:
        seg = 1  # small parts: one bevel segment is enough to catch the light
    if bevel:
        mod(ob, "BEVEL", width=min(bevel, 0.49 * min(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))), segments=seg)
        apply_mods(ob)
    if rot is not None:
        rotate(ob, rot, pivot or ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return ob


def rotate(ob, rot, pivot):
    # rot: (rx, ry, rz) radians about game axes, applied X then Y then Z, around game-space pivot.
    rx, ry, rz = rot
    R = Matrix.Rotation(rz, 4, Vector((0, -1, 0))) @ Matrix.Rotation(ry, 4, Vector((0, 0, 1))) @ Matrix.Rotation(rx, 4, Vector((1, 0, 0)))
    pv = P(*pivot)
    M = Matrix.Translation(pv) @ R @ Matrix.Translation(-pv)
    ob.data.transform(M)
    ob.data.update()


def translate(ob, d):
    ob.data.transform(Matrix.Translation(P(*d)))


def lathe(profile, center, seg=24, axis="x", mat="baked", col=0xffffff, name="lathe", caps=True, sharp=40, flip=False):
    # profile [(r, a)] with a = offset along axis; revolved around the axis through `center` (game coords).
    bm = bmesh.new()
    cx, cy, cz = center
    rings = []
    for r, a in profile:
        ring = []
        for i in range(seg):
            t = 2 * math.pi * i / seg
            u, w = r * math.cos(t), r * math.sin(t)
            if axis == "x":
                p = (cx + a, cy + u, cz + w)
            elif axis == "y":
                p = (cx + u, cy + a, cz + w)
            else:
                p = (cx + u, cy + w, cz + a)
            ring.append(bm.verts.new(P(*p)))
        rings.append(ring)
    for ra, rb in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    if caps:
        for ring, (r, a) in ((rings[0], profile[0]), (rings[-1], profile[-1])):
            if r > 1e-4:
                bm.faces.new(ring)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if flip:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return part_from(bm, mat, col, name, sharp=sharp)


def _frames(path):
    pts = [Vector(p) for p in path]
    tans = []
    for i in range(len(pts)):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        tans.append((b - a).normalized())
    up = Vector((0, 1, 0)) if abs(tans[0].y) < 0.9 else Vector((1, 0, 0))
    n = tans[0].cross(up).normalized()
    frames = []
    for i, t in enumerate(tans):
        if i:
            # parallel transport
            prev = tans[i - 1]
            ax = prev.cross(t)
            if ax.length > 1e-6:
                ang = prev.angle(t)
                n = (Matrix.Rotation(ang, 3, ax.normalized()) @ n).normalized()
        b = t.cross(n).normalized()
        frames.append((pts[i], t, n, b))
    return frames


def sweep(path, section, mat="baked", col=0xffffff, name="sweep", caps=True, sharp=40, up=None, scale=None):
    # path [(x, y, z)] game coords; section [(u, v)] closed, u along the frame normal, v along the binormal.
    # up: optional fixed game-space vector the section's v axis follows (for flat strips on a surface).
    bm = bmesh.new()
    rings = []
    fr = _frames(path)
    for k, (p, t, n, b) in enumerate(fr):
        if up is not None:
            upv = Vector(up[k] if isinstance(up, list) else up).normalized()
            n = t.cross(upv).normalized()
            b = n.cross(t).normalized()
        s = scale(k / max(len(fr) - 1, 1)) if scale else 1.0
        rings.append([bm.verts.new(P(*(p + n * u * s + b * v * s))) for u, v in section])
    m = len(section)
    for ra, rb in zip(rings, rings[1:]):
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    if caps:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return part_from(bm, mat, col, name, sharp=sharp)


def G(v):
    # Blender -> game coords
    return Vector((v.x, v.z, -v.y))


def surface_hits(target, pts, cast):
    # Casts from game points `pts` along game direction `cast` onto `target`; returns [(point, normal)] in game coords.
    me = target.data
    mw = target.matrix_world
    bvh = BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [p.vertices[:] for p in me.polygons])
    out = []
    for p in pts:
        loc, n, _, _ = bvh.ray_cast(P(*p), P(*cast).normalized(), 5.0)
        if loc is None:
            raise RuntimeError(f"surface miss at {p}")
        out.append((G(loc), G(n).normalized()))
    return out


def surface_strip(target, pts, cast, w, h, col, name="strip", mat="baked", lift=0.0, r=None, caps=True):
    # A raised strip following `target`'s surface: w wide (in the surface), h tall (along the normal).
    hits = surface_hits(target, pts, cast)
    path = [tuple(p + n * (lift + h * 0.25)) for p, n in hits]
    ups = [n for _, n in hits]
    if w < 0.02 or r == 0:  # thin seam / flat band: plain 4-point section keeps it cheap
        sect = [(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2), (w / 2, -h / 2)]
    else:
        sect = rsect(w, h, r if r is not None else min(w, h) * 0.45, 1)
    return sweep(path, sect, mat, col, name, caps=caps, up=ups)


def circle(r, n=8):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def rsect(w, h, r, n=3):
    # Rounded rectangle section (w along u, h along v), corner radius r.
    r = min(r, w / 2 * 0.99, h / 2 * 0.99)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def fillet(poly, r, n=3):
    # Round the corners of a closed 2D polygon.
    out = []
    m = len(poly)
    for i in range(m):
        p0, p1, p2 = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % m])
        a = (p0 - p1).normalized()
        b = (p2 - p1).normalized()
        rr = min(r, (p0 - p1).length * 0.45, (p2 - p1).length * 0.45)
        s = p1 + a * rr
        e = p1 + b * rr
        for k in range(n + 1):
            t = k / n
            q = s * (1 - t) ** 2 + p1 * 2 * (1 - t) * t + e * t * t
            out.append((q.x, q.y))
    return out


def arc(c, r, a0, a1, n):
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def capsule(a, b, r):
    # Metaball capsule element spanning game points a..b.
    a, b = Vector(a), Vector(b)
    q = Vector((1, 0, 0)).rotation_difference(P(*(b - a)).normalized())
    return ("capsule", tuple((a + b) / 2), r, (b - a).length / 2, q)


def figure(name, elems, col, mat="baked", res=0.022, thresh=0.6):
    # Smooth blobby shape from metaball elements: capsule(a, b, r) or ("ball"|"ellipsoid", pos, r, size, stiffness).
    mb = bpy.data.metaballs.new(name)
    mb.resolution = res
    mb.render_resolution = res
    mb.threshold = thresh
    ob = bpy.data.objects.new(name, mb)
    bpy.context.scene.collection.objects.link(ob)
    for el in elems:
        e = mb.elements.new()
        if el[0] == "capsule":
            _, mid, r, half, q = el
            e.type = "CAPSULE"
            e.co = P(*mid)
            e.radius = r
            e.size_x = half
            e.rotation = q
        else:
            kind, pos, rad, size = el[:4]
            e.type = {"ball": "BALL", "ellipsoid": "ELLIPSOID"}[kind]
            e.co = P(*pos)
            e.radius = rad
            if size:
                e.size_x, e.size_y, e.size_z = size[0], size[2], size[1]
            e.stiffness = el[4] if len(el) > 4 else 2.0
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(ob)
    me.materials.append(MATS[mat])
    out = _obj(name + "_m", me)
    return tag(out, mat, col, sharp=0)


def decimate(ob, ratio):
    mod(ob, "DECIMATE", ratio=ratio)
    apply_mods(ob)


# ---------------------------------------------------------------- assembly
TRI_LOG = {}


def assemble(name, parts, origin=(0, 0, 0), mat_order=None):
    # Joins parts (applying modifiers) into one mesh object; origin in game coords becomes the object pivot.
    for p in parts:
        if p.modifiers:
            apply_mods(p)
        k = p.name.split(".")[0]
        TRI_LOG[k] = TRI_LOG.get(k, 0) + tri_count([p])
    # Manual merge: bpy.ops.object.join drops per-part material indices here (all faces end up in slot 0).
    mats, verts, faces, fmat, fcol, fsmooth, sharp, lnor, luv = [], [], [], [], [], [], set(), [], []
    for p in parts:
        me = p.data
        mw = p.matrix_world
        nmw = mw.to_3x3().inverted().transposed()
        cn = me.corner_normals
        uvl = me.uv_layers.get("UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                lnor.append(tuple((nmw @ cn[li].vector).normalized()))
                luv.append(tuple(uvl.data[li].uv) if uvl else WHITE_UV)
        off = len(verts)
        verts += [tuple(mw @ v.co) for v in me.vertices]
        att = me.attributes.get("base")
        sh = me.attributes.get("sharp_edge")
        for poly in me.polygons:
            faces.append([off + i for i in poly.vertices])
            mname = me.materials[poly.material_index].name if me.materials else "baked"
            if mname not in mats:
                mats.append(mname)
            fmat.append(mats.index(mname))
            fcol.append(tuple(att.data[poly.index].color) if att else (1, 1, 1, 1))
            fsmooth.append(poly.use_smooth)
        if sh:
            for e in me.edges:
                if sh.data[e.index].value:
                    sharp.add(frozenset((off + e.vertices[0], off + e.vertices[1])))
    for p in parts:
        if p in PARTS:
            PARTS.remove(p)
        bpy.data.objects.remove(p)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(MATS[m])
    me.polygons.foreach_set("material_index", fmat)
    me.polygons.foreach_set("use_smooth", fsmooth)
    att = me.attributes.new("base", "FLOAT_COLOR", "FACE")
    for i, c in enumerate(fcol):
        att.data[i].color = c
    if sharp:
        sh = me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        for e in me.edges:
            if frozenset(e.vertices) in sharp:
                sh.data[e.index].value = True
    uvl = me.uv_layers.new(name="UVMap")
    for i, uv in enumerate(luv):
        uvl.data[i].uv = uv
    me.update()
    me.normals_split_custom_set(lnor)
    keep = _obj(name, me)
    keep.name = name
    keep.data.name = name
    o = P(*origin)
    keep.data.transform(Matrix.Translation(-o))
    keep.location = o
    return keep


def tri_count(objs):
    n = 0
    for ob in objs:
        if ob.type != "MESH":
            continue
        ob.data.calc_loop_triangles()
        n += len(ob.data.loop_triangles)
    return n


def _hemi_dirs(n):
    # Cosine-weighted directions around +Z (Fibonacci spiral).
    out = []
    ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        r = math.sqrt((i + 0.5) / n)
        a = i * ga
        x, y = r * math.cos(a), r * math.sin(a)
        out.append(Vector((x, y, math.sqrt(max(0.0, 1 - r * r)))))
    return out


def _hash(i, j, k):
    h = (i * 374761393 + j * 668265263 + k * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return (h & 0xFFFF) / 65535.0


def noise3(p, s):
    # Smooth value noise in [0, 1] at scale s (metres per cell).
    x, y, z = p[0] / s, p[1] / s, p[2] / s
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - i, y - j, z - k
    fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    out = 0.0
    for di in (0, 1):
        for dj in (0, 1):
            for dk in (0, 1):
                w = (fx if di else 1 - fx) * (fy if dj else 1 - fy) * (fz if dk else 1 - fz)
                out += w * _hash(i + di, j + dj, k + dk)
    return out


def bake_colors(objs, height, rays=48, dist=0.9, ao_strength=0.85, ground=True, grad=(0.84, 1.0), edge=0.16,
                dust=(0.55, 0xc8b593, 0.28), scuff=0.10, near=0.03, smooth=2, splash=None,
                exclude=("glass",), paint_mats=("paint",), stripe_x=0.24):
    # Writes the "Col" corner colour attribute: base x AO x gradient x edge highlight.
    verts, tris = [], []
    for ob in objs:
        if ob.type != "MESH":
            continue
        mw = ob.matrix_world
        me = ob.data
        me.calc_loop_triangles()
        base = len(verts)
        verts += [mw @ v.co for v in me.vertices]
        for t in me.loop_triangles:
            if me.materials and me.materials[t.material_index].name in exclude:
                continue
            tris.append(tuple(base + i for i in t.vertices))
    if ground:
        b = len(verts)
        verts += [Vector((-30, -30, 0)), Vector((30, -30, 0)), Vector((30, 30, 0)), Vector((-30, 30, 0))]
        tris += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    bvh = BVHTree.FromPolygons(verts, tris, epsilon=0.0)
    dirs = _hemi_dirs(rays)
    for ob in objs:
        if ob.type != "MESH":
            continue
        me = ob.data
        mw = ob.matrix_world
        nm = mw.to_3x3().inverted().transposed()
        base_att = me.attributes.get("base")
        # per-vertex AO
        ao = []
        for v in me.vertices:
            p = mw @ v.co
            n = (nm @ v.normal).normalized()
            t = n.orthogonal().normalized()
            bt = n.cross(t)
            org = p + n * 0.004
            hit = 0.0
            for d in dirs:
                w = t * d.x + bt * d.y + n * d.z
                o, left, tot = org, dist, 0.0
                for _ in range(3):
                    loc, _, _, dd = bvh.ray_cast(o, w, left)
                    if loc is None:
                        break
                    tot += dd
                    if tot > near:
                        hit += 1.0 - (tot / dist) ** 0.5 * 0.6
                        break
                    # thin trim/decal lying on this surface (seams, strips, stickers): look through it, otherwise
                    # every vertex under a trim goes black and smears into dark streaks across long triangles
                    o, left = loc + w * 0.002, left - dd - 0.002
            ao.append(1.0 - ao_strength * hit / len(dirs))
        # relax AO over the mesh so sparse boolean n-gons don't show per-vertex blotches
        nb = [[] for _ in me.vertices]
        for e in me.edges:
            a, b = e.vertices
            nb[a].append(b)
            nb[b].append(a)
        for _ in range(smooth):
            ao = [0.5 * ao[i] + 0.5 * (sum(ao[j] for j in nb[i]) / len(nb[i]) if nb[i] else ao[i]) for i in range(len(ao))]
        # edge highlight: convex vertices lighten
        conv = [0.0] * len(me.vertices)
        cnt = [0] * len(me.vertices)
        for e in me.edges:
            a, b = e.vertices
            va, vb = me.vertices[a], me.vertices[b]
            d = (vb.co - va.co)
            if d.length < 1e-6:
                continue
            d.normalize()
            conv[a] += -va.normal.dot(d)
            conv[b] += vb.normal.dot(d)
            cnt[a] += 1
            cnt[b] += 1
        conv = [max(-1.0, min(1.0, c / max(k, 1) * 3)) for c, k in zip(conv, cnt)]
        # painterly wear: dust rising from the sills (noisy), worn lighter paint on convex edges
        dcol = srgb(dust[1]) if dust else None
        wear = []
        for vi, v in enumerate(me.vertices):
            gp = G(mw @ v.co)
            k = 0.0
            if dust:
                hgt = max(0.0, 1.0 - gp.y / dust[0])
                k = dust[2] * hgt * hgt * (0.55 + 0.9 * noise3(gp, 0.18))
                # road spray: a soft fan of dust around and behind each wheel (x, y, z, radius)
                for sx_, sy_, sz_, sr_ in (() if ob.name.startswith("wheel") else (splash or ())):
                    if abs(gp.x - sx_) > 0.6 or gp.y > sy_ + sr_ * 0.8:
                        continue
                    dz = (gp.z - sz_) * (0.7 if gp.z < sz_ else 1.4)  # reaches further rearward
                    dd = math.sqrt(dz * dz + (gp.y - sy_) ** 2) / sr_
                    if dd < 1.0:
                        f = (1.0 - dd) ** 2 * (3 - 2 * (1.0 - dd)) * (1.0 - dd) / 1.0
                        k += dust[2] * 0.9 * f * (0.5 + noise3(gp + Vector((3, 9, 4)), 0.12))
            sc = scuff * max(0.0, conv[vi]) * (1.0 if noise3(gp + Vector((7, 3, 1)), 0.09) > 0.62 else 0.0)
            wear.append((min(0.85, k), sc))
        col = me.color_attributes.get("Col") or me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        cnl = me.corner_normals
        sm = lambda x, a, b: max(0.0, min(1.0, (x - a) / (b - a)))
        for poly in me.polygons:
            bc = base_att.data[poly.index].color if base_att else (1, 1, 1, 1)
            is_paint = bool(me.materials) and me.materials[poly.material_index].name in paint_mats
            for li in poly.loop_indices:
                if is_paint:
                    # Painted body: the game halves vertex-colour shading on paint, so the gradient is a temperature
                    # shift (warm-lit roof -> cooler, deeper sill) plus a fake sheen: a soft highlight along the
                    # shoulder where the side turns up, and a reflection stripe running down hood, roof and boot.
                    vi = me.loops[li].vertex_index
                    gp = G(mw @ me.vertices[vi].co)
                    ng = G((nm @ cnl[li].vector).normalized())
                    t = max(0.0, min(1.0, gp.y / height))
                    t = t * t * (3 - 2 * t)
                    temp = [c0 + (c1 - c0) * t for c0, c1 in zip((0.80, 0.86, 0.98), (1.0, 0.965, 0.88))]
                    sh = sm(ng.y, 0.2, 0.5) * (1 - sm(ng.y, 0.8, 0.97))
                    stp = sm(ng.y, 0.72, 0.9) * math.exp(-((gp.x - stripe_x) / 0.2) ** 2)
                    lvl = 0.86 + 0.13 * sh + 0.15 * stp
                    e = 1.0 + edge * 0.5 * max(0.0, conv[vi])
                    k, sc = wear[vi]
                    rgb = []
                    for ch in range(3):
                        c = bc[ch] * (1 - k) + (dcol[ch] * min(1.0, bc[ch] * 1.6 + 0.2) if dcol else 0) * k
                        rgb.append(min(1.0, c * ao[vi] * lvl * e * temp[ch] * (1 + sc)))
                    col.data[li].color = (rgb[0], rgb[1], rgb[2], 1.0)
                    continue
                vi = me.loops[li].vertex_index
                y = (mw @ me.vertices[vi].co).z
                t = max(0.0, min(1.0, y / height))
                t = t * t * (3 - 2 * t)
                g = grad[0] + (grad[1] - grad[0]) * t
                warm = (1.0 + 0.06 * t, 1.0 + 0.015 * t, 1.0 - 0.06 * t)
                cool = (1.0 - 0.07 * (1 - t), 1.0 - 0.025 * (1 - t), 1.0 + 0.05 * (1 - t))
                e = 1.0 + edge * max(0.0, conv[vi]) - 0.05 * max(0.0, -conv[vi])
                f = ao[vi] * g * e
                k, sc = wear[vi]
                rgb = []
                for ch in range(3):
                    c = bc[ch] * (1 - k) + (dcol[ch] * min(1.0, bc[ch] * 1.6 + 0.2) if dcol else 0) * k
                    c = c * f * warm[ch] * cool[ch] * (1 + sc)
                    rgb.append(min(1.0, c))
                col.data[li].color = (rgb[0], rgb[1], rgb[2], 1.0)
        me.color_attributes.active_color = col
        me.color_attributes.render_color_index = me.color_attributes.find("Col")
        if base_att:
            me.attributes.remove(base_att)


def empty(name, pos, rot_x=0.0, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = 0.15
    e.location = P(*pos)
    e.rotation_euler = (rot_x, 0, 0)
    bpy.context.scene.collection.objects.link(e)
    if parent:
        e.parent = parent
    return e


def export_glb(path, objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
        export_texcoords=True, export_normals=True, export_image_format="WEBP", export_image_quality=90, export_vertex_color="ACTIVE", export_cameras=False,
        export_lights=False, export_extras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10,
        export_draco_color_quantization=8,
    )


# ---------------------------------------------------------------- preview renders
def stage(sun_elev=50, sun_az=235):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.use_shadows = True
        sc.eevee.taa_render_samples = 64
        sc.eevee.use_raytracing = True
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    sc.render.film_transparent = False
    try:
        sc.view_settings.view_transform = "ACES 1.3"  # the game tone-maps with ACES filmic
    except Exception:
        pass
    # Painterly neutral backdrop: a warm cream cyclorama.
    mbg = bpy.data.materials.new("backdrop")
    mbg.use_nodes = True
    nt = mbg.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.95
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    mapn = nt.nodes.new("ShaderNodeMapping")
    mapn.inputs["Scale"].default_value = (0.06, 0.06, 0.06)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = srgb(0xc9b59a) + [1]
    ramp.color_ramp.elements[1].color = srgb(0xeadcc4) + [1]
    nt.links.new(tc.outputs["Object"], mapn.inputs["Vector"])
    nt.links.new(mapn.outputs["Vector"], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.35
    bm = bmesh.new()
    # floor + curved back wall, wraps around the scene (cyclorama), radius 14
    R, N = 14.0, 48
    prof = [(R * 3, 0.0)] + [(R, 0.0)]
    rows = []
    for k in range(9):
        a = math.radians(90 * k / 8)
        rows.append((R + 3 * math.sin(a), 3 - 3 * math.cos(a)))
    rows = [(0.0, 0.0), (R * 0.5, 0.0), (R, 0.0)] + rows[1:] + [(R + 3, 12.0)]
    grid = []
    for rr, zz in rows:
        ring = []
        for i in range(N):
            t = 2 * math.pi * i / N
            ring.append(bm.verts.new((rr * math.cos(t), rr * math.sin(t), zz)) if rr > 0 else None)
        grid.append(ring)
    c = bm.verts.new((0, 0, 0))
    for i in range(N):
        bm.faces.new((c, grid[1][i], grid[1][(i + 1) % N]))
    for a, b in zip(grid[1:], grid[2:]):
        for i in range(N):
            j = (i + 1) % N
            bm.faces.new((a[i], b[i], b[j], a[j]))
    me = bpy.data.meshes.new("backdrop")
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    ob = bpy.data.objects.new("backdrop", me)
    me.materials.append(mbg)
    sc.collection.objects.link(ob)
    # warm sun + cool sky fill (game morning: sun ffd9a6, hemi sky b9c7de / ground a88158)
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 7.0
    sun.color = srgb(0xffd9a6)
    sun.angle = math.radians(4)
    so = bpy.data.objects.new("sun", sun)
    # sun azimuth measured from +Z(game) toward +X; elevation above horizon
    az, el = math.radians(sun_az), math.radians(sun_elev)
    d = P(math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el))
    so.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(so)
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    wn = world.node_tree
    bg = wn.nodes["Background"]
    tcw = wn.nodes.new("ShaderNodeTexCoord")
    sep = wn.nodes.new("ShaderNodeSeparateXYZ")
    mr = wn.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = -0.3
    mr.inputs["From Max"].default_value = 0.5
    mx = wn.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.inputs[6].default_value = srgb(0xa88158) + [1]
    mx.inputs[7].default_value = srgb(0xb9c7de) + [1]
    wn.links.new(tcw.outputs["Generated"], sep.inputs[0])
    wn.links.new(sep.outputs["Z"], mr.inputs["Value"])
    wn.links.new(mr.outputs["Result"], mx.inputs["Factor"])
    wn.links.new(mx.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.6
    cam = bpy.data.cameras.new("cam")
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    return co


def shoot(co, path, eye, target, lens=50):
    co.data.lens = lens
    co.location = P(*eye)
    d = P(*target) - co.location
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def driver(DX, TZ, yo=0.0, hz=0.32, jacket=0xe0703a, hair=0x2e2420, skin=0xd9a07a, collar=0xf3e8d0, hx=0.155):
    # Seated driver, hands on a wheel at z = hz. Sedan reference: shoulders ~1.2 m, yo lifts everything.
    HD = (DX, 1.34 + yo, TZ + 0.01)
    y = lambda v: v + yo
    ps = [figure("drv_jacket", [
        ("ellipsoid", (DX, y(1.08), TZ), 0.23, (0.95, 1.05, 0.62), 2.0),
        capsule((DX - 0.16, y(1.20), TZ), (DX + 0.16, y(1.20), TZ), 0.1),
        capsule((DX + 0.19, y(1.19), TZ), (DX + 0.24, y(1.03), TZ + 0.22), 0.075),
        capsule((DX + 0.24, y(1.03), TZ + 0.22), (DX + hx, y(1.11), hz - 0.01), 0.064),
        capsule((DX - 0.19, y(1.19), TZ), (DX - 0.24, y(1.03), TZ + 0.22), 0.075),
        capsule((DX - 0.24, y(1.03), TZ + 0.22), (DX - hx, y(1.11), hz - 0.01), 0.064),
    ], jacket, res=0.03)]
    decimate(ps[-1], 0.3)
    ps.append(figure("drv_collar", [capsule((DX - 0.07, y(1.255), TZ + 0.02), (DX + 0.07, y(1.255), TZ + 0.02), 0.06)], collar, res=0.02))
    decimate(ps[-1], 0.4)
    ps.append(figure("drv_skin", [
        ("ellipsoid", HD, 0.14, (0.9, 1.05, 0.98), 2.0),
        capsule((DX, y(1.22), TZ), (DX, y(1.27), TZ + 0.005), 0.065),
        ("ball", (DX + 0.115, HD[1] - 0.005, HD[2] - 0.005), 0.035, None, 2.0),
        ("ball", (DX - 0.115, HD[1] - 0.005, HD[2] - 0.005), 0.035, None, 2.0),
        ("ball", (DX, HD[1] - 0.01, HD[2] + 0.1), 0.03, None, 2.0),
        ("ball", (DX + hx, y(1.12), hz), 0.045, None, 2.0),
        ("ball", (DX - hx, y(1.12), hz), 0.045, None, 2.0),
    ], skin, res=0.014))
    decimate(ps[-1], 0.26)
    ps.append(figure("drv_hair", [
        ("ellipsoid", (DX, HD[1] + 0.04, HD[2] - 0.02), 0.14, (0.95, 0.75, 1.0), 2.0),
        ("ellipsoid", (DX, HD[1] - 0.01, HD[2] - 0.06), 0.13, (0.92, 0.9, 0.7), 2.0),
    ], hair, res=0.018))
    decimate(ps[-1], 0.3)
    ps.append(figure("drv_face", [
        capsule((DX - 0.05, HD[1] - 0.045, HD[2] + 0.082), (DX + 0.05, HD[1] - 0.045, HD[2] + 0.082), 0.02),
        capsule((DX - 0.065, HD[1] + 0.035, HD[2] + 0.075), (DX - 0.025, HD[1] + 0.04, HD[2] + 0.082), 0.011),
        capsule((DX + 0.025, HD[1] + 0.04, HD[2] + 0.082), (DX + 0.065, HD[1] + 0.035, HD[2] + 0.075), 0.011),
    ], 0x2a1c16, res=0.008))
    decimate(ps[-1], 0.35)
    return ps


def text_mesh(body_txt, size, pos, facing, col, name, font_path=None, extrude=0.002):
    # Upright text in an x/y plane at pos (game), facing +Z (1) or -Z (-1).
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body_txt
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.resolution_u = 1
    if font_path:
        cu.font = bpy.data.fonts.load(font_path)
    tob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(tob)
    dg = bpy.context.evaluated_depsgraph_get()
    tme = bpy.data.meshes.new_from_object(tob.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(tob)
    tme.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
    tme.transform(Matrix.Rotation(0.0 if facing > 0 else math.pi, 4, "Z"))
    tme.transform(Matrix.Translation(P(*pos)))
    tme.materials.append(MATS["baked"])
    tob = bpy.data.objects.new(name + "_m", tme)
    bpy.context.scene.collection.objects.link(tob)
    return tag(tob, "baked", col, sharp=30)


def steel_wheel(R=0.36, W=0.21, seg=48, rim_col=0x8a8d93, hub_r=None):
    # Tyre + dished wheel (atlas hubcap) around the x axis at the origin, outer face +x.
    h = W / 2
    t = tyre(R, W, seg)
    r0 = R * 0.69
    rim = lathe([(r0, h * 0.93), (r0 * 0.96, h * 0.84), (r0 * 0.82, h * 0.78), (r0 * 0.65, h * 0.86), (r0 * 0.42, h * 0.95),
                 (r0 * 0.23, h * 1.07), (0.0, h * 1.11)], (0, 0, 0), seg=max(24, seg * 2 // 3), axis="x", col=rim_col, name="rim", sharp=60, caps=False)
    planar_uv(rim, "hubcap", (0, 0, 0), (0, 0, 1), (0, 1, 0), 2 * r0)
    back = lathe([(0.0, -h * 0.85), (r0, -h * 0.85)], (0, 0, 0), seg=max(12, seg // 2), axis="x", col=0x1a191d, name="rim_back")
    return [t, rim, back]


def place_wheels(names_pos, make):
    # names_pos: [(name, (x, y, z))]; geometry from make() is mirrored for x < 0 so the hub faces outward.
    out = []
    for name, (x, y, z) in names_pos:
        w = assemble(name, make())
        if x < 0:
            w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
            w.data.flip_normals()
        w.location = P(x, y, z)
        out.append(w)
    return out


# ---------------------------------------------------------------- shared car parts (one look across the set)
def tyre(R, W, seg=48, r_in=0.69, col=0x34333a, tread=0x27262b):
    # Round-shouldered tyre around the x axis: a 12-point profile with a real shoulder radius, and enough
    # segments (48) that the silhouette reads round from the chase camera. Tread band slightly darker.
    h = W / 2
    prof = [(R * r_in, -h * 0.93), (R * 0.84, -h * 1.05), (R * 0.93, -h * 1.02)]
    for a in (55, 18):  # shoulder arc
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        prof.append((R - 0.06 * R * (1 - ca), -(h * 0.62 + h * 0.38 * sa)))
    prof = prof + [(r, -y) for r, y in reversed(prof)]
    t = lathe(prof, (0, 0, 0), seg=seg, axis="x", col=col, name="tire", sharp=70, caps=False)
    recolor_faces(t, lambda c, n: tread if abs(n.x) < 0.4 else None)
    return t


def arch_flare(body, sx, zc, yc, R, w=0.05, h=0.018, col=0xffffff, mat="paint", a0=-14, a1=194, ymin=0.30, step=7):
    # One clean flare around a wheel arch: the body surface is ray-cast for x only, x is smoothed along the arc,
    # and a rounded section is swept with a fixed outward up vector, so the lip can't crumple on boolean faces.
    me = body.data
    mw = body.matrix_world
    bvh = BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [p.vertices[:] for p in me.polygons])
    pts = []
    for a in range(a0, a1 + 1, step):
        y = yc + (R + w * 0.35) * math.sin(math.radians(a))
        z = zc + (R + w * 0.35) * math.cos(math.radians(a))
        if y < ymin:
            continue
        loc, _, _, _ = bvh.ray_cast(P(sx * 1.6, y, z), P(-sx, 0, 0), 3.0)
        x = G(loc).x if loc is not None else None
        pts.append([x, y, z])
    xs = [p[0] for p in pts if p[0] is not None]
    for p in pts:
        if p[0] is None:
            p[0] = sx * max(abs(v) for v in xs)
    for _ in range(3):  # smooth x along the arc
        xs = [p[0] for p in pts]
        for i in range(1, len(pts) - 1):
            pts[i][0] = sx * max(abs(xs[i]), (abs(xs[i - 1]) + abs(xs[i]) * 2 + abs(xs[i + 1])) / 4)
    path = [(x + sx * h * 0.3, y, z) for x, y, z in pts]
    # open half-dome section: the back half would sit inside the body anyway
    sect = [(w / 2, -h * 0.3), (w * 0.46, h * 0.35), (w * 0.22, h * 0.7), (-w * 0.22, h * 0.7), (-w * 0.46, h * 0.35), (-w / 2, -h * 0.3)]
    return sweep(path, sect, mat, col, "flare", up=(sx, 0, 0), sharp=60)


def bumper(path, h, d, col=0x5c5b63, insert=0x2f2e34, cap=0x6b6a72, ins_h=0.045, name="bumper", taper=True):
    # Plan-view swept bumper: bevelled body, a recessed rubber insert band on the face and
    # rounded end caps in a lighter tone, so it reads as a moulded part rather than a slab.
    n = len(path)
    sc = (lambda t: 0.80 + 0.20 * min(1.0, min(t, 1 - t) * n / 1.5)) if taper else None
    out = [sweep(path, rsect(d, h, min(d, h) * 0.46, 2), "baked", col, name, up=(0, 1, 0), scale=sc, sharp=50)]
    # insert band: proud of the face by a few mm on the outer side (+u of the frame = outward along the path normal)
    ins = [(d * 0.5 + 0.004, ins_h / 2), (d * 0.5 - 0.01, ins_h / 2), (d * 0.5 - 0.01, -ins_h / 2), (d * 0.5 + 0.004, -ins_h / 2)]
    out.append(sweep(path[1:-1], ins, "baked", insert, name + "_insert", up=(0, 1, 0), scale=sc, sharp=50))
    for end, nxt in ((path[0], path[1]), (path[-1], path[-2])):
        e, q = Vector(end), Vector(nxt)
        t = (e - q).normalized()
        out.append(sweep([tuple(e - t * 0.004), tuple(e + t * 0.02)], rsect(d * 0.86, h * 0.86, min(d, h) * 0.4, 2),
                         "baked", cap, name + "_cap", up=(0, 1, 0), sharp=50))
    return out


def mud_flap(x, y_top, z, w, hgt, back=1, col=0x3d3c42, bracket=0xc4c8cf, ribs=True):
    # Rubber flap bolted up inside the wheel arch: hangs straight with a slight rearward kick at the foot,
    # 2 cm thick with a gently bowed section, two raised ribs and a pair of bolt heads at the mount.
    path = [(x, y_top, z), (x, y_top - hgt * 0.6, z - back * 0.006), (x, y_top - hgt, z - back * 0.03)]
    out = [sweep(path, [(v, u) for u, v in crescent(w, 0.02, -back * 0.012, n=6)], "baked", col, "flap", up=(0, 0, 1), sharp=50)]
    if ribs:
        for i in (-1, 1):
            rp = [(x + i * w * 0.22, y_top - hgt * 0.25, z - back * 0.008), (x + i * w * 0.22, y_top - hgt * 0.85, z - back * 0.026)]
            out.append(sweep(rp, [(0.007, 0.004), (-0.007, 0.004), (-0.007, -0.004), (0.007, -0.004)], "baked", 0x4a4950, "flap_rib", up=(0, 0, 1), caps=False))
    for i in (-1, 1):
        out.append(lathe([(0.0, 0.0), (0.012, 0.0), (0.012, -back * 0.008), (0.0, -back * 0.01)], (x + i * w * 0.3, y_top - 0.04, z - back * 0.005), seg=6, axis="z", col=bracket, name="flap_bolt"))
    return out


def crescent(w, t, depth, n=7):
    # Curved sheet section (fenders, flaps): w across (v), t thick, edges bowed by `depth` along +u.
    h = w / 2
    outer = [(depth * (v / h) ** 2, v) for v in [-h + w * i / (n - 1) for i in range(n)]]
    inner = [(u + t, v * 0.97) for u, v in reversed(outer)]
    return outer + inner
