# Tripo signature models -> game-ready meshes in our look, saved to assets/raw/map/besiktas/tripo_prepped.blend
# (untracked; dress_besiktas.py appends the TRIPO_<spot> objects from it).
# Run: blender --background --factory-startup --python-exit-code 1 --python assets/raw/map/besiktas/tripo_prep.py
# Per model (tripo_manifest.json, status "use"): import the decoded GLB, scale to the in-game size (FIT below), origin
# at the bottom centre, decimate to the triangle budget, then bake the single PBR colour texture into the corner
# colour "Col" the city meshes use (M_kit: palette x vertex colour): the texture is box-filtered down first so the
# colours read as broad painted patches, graded per spot (more saturation, lifted values, a tint), and the UVs all
# point at the palette's white cell (height gradient = soft grounding). No texture ships with the map.
import json
import math
import os

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("TRIPO_DIR", r"C:/PROJECTS/maps-from-hell/assets/raw/map/besiktas/tripo")
OUT = os.path.join(HERE, "tripo_prepped.blend")
MAN = json.load(open(os.path.join(HERE, "tripo_manifest.json"), encoding="utf-8"))

# spot: (target tris, fit = (axis, metres) | ("box", x, y, z), grade). The stadium: the 115 x 95 m oval of the layout
# contract plus the roof overhang, 30 m tall (the scan comes out ~0.13 tall: z is stretched).
# Kartal: the eagle alone, 4.2 m tall (~6.5 m wingspan); the rock under it is built in Blender (dress_besiktas).
FIT = {
    "kartal": (8000, ("z", 4.2)),     # wings shatter below ~8k; barbaros gives up tris instead (shared tile)
    "barbaros": (4500, ("z", 9.0)),
    "iskele": (12000, ("xy", 30.0)),   # uniform: squashing z to 17 m flattened the towers and the portal
    "saat_kulesi": (10000, ("z", 27.0)),
    "vapur": (10000, ("xy", 70.0)),
    "stadium": (20000, ("box", 118.0, 98.0, 30.0)),   # S3b owner-photo model: long axis = local x (SPOTS yaw)
    "mosque": (12000, ("z", 40.0)),    # Dolmabahçe Camii: the minarets set the height (~40 m)
}
# grade: saturation, value gain, gamma (<1 lifts the darks), tint (linear rgb), tint mix
GRADE = {
    "kartal": (0.2, 1.1, 0.95, (0.36, 0.3, 0.24), 0.8),         # one dark bronze: the scan's colour noise reads as foil
    "barbaros": (1.45, 1.3, 0.8, (0.62, 0.36, 0.16), 0.15),     # warm bronze on a cream stone pedestal
    "iskele": (1.5, 1.35, 0.78, (1.0, 0.86, 0.62), 0.08),
    "saat_kulesi": (1.35, 1.25, 0.85, (1.0, 0.86, 0.62), 0.12),  # warm cream stone
    "vapur": (1.4, 1.3, 0.8, (1.0, 0.95, 0.88), 0.05),
    "stadium": (1.3, 1.25, 0.85, (0.95, 0.92, 0.86), 0.06),
    "mosque": (0.8, 1.35, 0.8, (1.0, 0.95, 0.86), 0.05),        # pale cream marble, grey lead domes
}
LOWRES = 192  # texture box-filtered to this before sampling: painted patches, no photo noise


def srgb2lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def white_uv(t):
    # kit_lib.pal_uv("white", ..): cell 10 of the 16 x 4 gradient cells (32 x 128 px) of the 1024 x 2048 atlas
    i = 10
    col, row = i % 16, i // 16
    return ((col * 32 + 16) / 1024, (row * 128 + 3 + t * 122) / 2048)


def prep(spot, path):
    tris_max, fit = FIT[spot]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    for o in [o for o in bpy.data.objects if o not in before and o.type != "MESH"]:
        bpy.data.objects.remove(o)
    ob = objs[0]
    ob.parent = None
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = ob.data
    co = np.array([v.co[:] for v in me.vertices])
    lo, hi = co.min(0), co.max(0)
    ext = hi - lo
    if fit[0] == "z":
        s = np.array([fit[1] / ext[2]] * 3)
    elif fit[0] == "xy":
        s = np.array([fit[1] / max(ext[0], ext[1])] * 3)
    elif fit[0] == "xyz":
        k = fit[1] / max(ext[0], ext[1])
        s = np.array([k, k, fit[2] / ext[2]])
    else:
        k = min(fit[1] / ext[0], fit[2] / ext[1])
        s = np.array([k, k, fit[3] / ext[2]])
    c = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    co = (co - c) * s
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    # texture -> low-res linear colour
    img = None
    for m in me.materials:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and n.image.name.startswith("Color"):
                img = n.image
    W, H = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)[..., :3]
    f = W // LOWRES
    small = px[:H // f * f, :W // f * f].reshape(H // f, f, W // f, f, 3).mean((1, 3))
    # decimate
    n_tris = sum(len(p.vertices) - 2 for p in me.polygons)
    if n_tris > tris_max:
        md = ob.modifiers.new("dec", "DECIMATE")
        md.ratio = tris_max / n_tris * 0.97
        md.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=md.name)
    me = ob.data
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")
    uvl = me.uv_layers.active
    nl = len(me.loops)
    uv = np.zeros(nl * 2, dtype=np.float32)
    uvl.data.foreach_get("uv", uv)
    uv = uv.reshape(nl, 2)
    sh, sw_ = small.shape[:2]
    xi = np.clip((uv[:, 0] % 1.0) * sw_, 0, sw_ - 1).astype(int)
    yi = np.clip((uv[:, 1] % 1.0) * sh, 0, sh - 1).astype(int)
    col = srgb2lin(small[yi, xi])
    sat, gain, gam, tint, mix = GRADE[spot]
    lum = (col * np.array([0.2126, 0.7152, 0.0722])).sum(1, keepdims=True)
    col = lum + (col - lum) * sat
    col = np.clip(col, 0, None) ** gam * gain
    col = col * (1 - mix) + np.array(tint) * lum * 2.2 * mix
    # soft grounding: a touch darker at the foot (matches the kit's height AO)
    vz = np.array([me.vertices[l.vertex_index].co.z for l in me.loops])
    zt = max(1e-3, vz.max())
    t = np.clip(vz / min(zt, 6.0), 0, 1)
    col *= (0.78 + 0.22 * t)[:, None]
    col = np.clip(col, 0.0, 1.0)
    if spot == "vapur":
        # the scan's paint is mush: repaint it as a Şehir Hatları vapur from height + texture darkness:
        # dark red hull with a white boot band, cream-white decks, dark glass where the texture is dark
        raw = srgb2lin(small[yi, xi])
        dark = (raw * np.array([0.2126, 0.7152, 0.0722])).sum(1) < 0.09
        h = vz / zt
        white = np.array([0.86, 0.84, 0.78])
        paint = np.where(dark[:, None], np.array([0.05, 0.12, 0.2]), white * (0.9 + 0.1 * np.clip(raw * 3, 0, 1)))
        paint = np.where((h < 0.2)[:, None], np.array([0.5, 0.04, 0.03]), paint)
        paint = np.where(((h >= 0.2) & (h < 0.235))[:, None], white, paint)
        paint = np.where((h < 0.06)[:, None], np.array([0.04, 0.04, 0.05]), paint)
        col = np.where((h > 0.72)[:, None], col, paint)   # the funnel keeps its own colours
    # one UV layer at the white cell, one colour attribute
    for layer in list(me.uv_layers):
        me.uv_layers.remove(layer)
    nuv = me.uv_layers.new(name="UVMap")
    tz = np.clip(vz / zt, 0, 1)
    nuv.data.foreach_set("uv", np.array([white_uv(0.15 + 0.7 * q) for q in tz], dtype=np.float32).ravel())
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    ca.data.foreach_set("color", np.concatenate([col, np.ones((nl, 1))], 1).astype(np.float32).ravel())
    me.color_attributes.active_color = ca
    me.materials.clear()
    # decimation leaves crumpled facets that flat shading turns into noise: smooth normals read clean
    smooth = True
    for p in me.polygons:
        p.use_smooth = smooth
    ob.name = me.name = "TRIPO_" + spot
    final = sum(len(p.vertices) - 2 for p in me.polygons)
    dims = co.max(0) - co.min(0)
    print(f"TRIPO {spot:12s} {n_tris} -> {final} tris, size {dims[0]:.1f} x {dims[1]:.1f} x {dims[2]:.1f} m")
    return ob


bpy.ops.wm.read_factory_settings(use_empty=True)
keep = []
for m in MAN["models"]:
    if m["status"] != "use":
        continue
    keep.append(prep(m["spot"], os.path.join(SRC, m["file"])).name)
for o in list(bpy.data.objects):
    if o.name not in keep:
        bpy.data.objects.remove(o)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.textures):
    for d in list(coll):
        if d.users == 0:
            coll.remove(d)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("TRIPO_OK", OUT, keep)
