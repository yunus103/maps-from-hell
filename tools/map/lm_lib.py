# Shared helpers for the signature-landmark builders: assets/raw/map/landmarks/<group>/build_<group>.py runs as
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/<group>/build_<group>.py
# and writes <group>.blend (collections LM_VIS, LM_COL, LM_FAR) + patch.json, which tools/map/patch_landmarks.py
# splices into the game files. Blender coordinates throughout (X east, Y north, Z up, metres), the same frame as
# assets/raw/map/besiktas/besiktas_dressed.blend; game = (x, z, -y).
# Materials are bound by NAME in the game (src/world/cityMap.ts): M_kit (kit_palette.png swatch gradients, vertex
# colour "Col" multiplies), M_signs (kit_signs.png), M_kit2 (kit2.png, alpha-tested), M_shadow (contact blobs) and
# M_lm, the landmark atlas: public/map/lm_atlas.webp, 2048 x 2048, sixteen 512 px slots (SLOTS below). M_lm is
# alpha-tested at 0.5, vertex colour multiplies too. Slot 0 is the Beşiktaş crest and comes from its own file at
# runtime (public/map/lm_crest.png drawn over slot 0), so the crest can be swapped without touching geometry.
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KIT_DIR = os.path.join(ROOT, "assets", "raw", "map", "kit")
LM_DIR = os.path.join(ROOT, "assets", "raw", "map", "landmarks")
CITY_JSON = os.path.join(ROOT, "public", "map", "besiktas", "city.json")
FONT_BOLD = "C:/Windows/Fonts/arialbd.ttf"
sys.path.insert(0, KIT_DIR)
import kit_lib  # noqa: E402
from kit_lib import G  # noqa: E402,F401  (re-exported for the builders)

ATLAS = 2048
SLOT = 512
# slot index -> owner group; slot (col, row) = (i % 4, i // 4), rows from the image top
SLOTS = {"stadium": [0, 1, 2, 3], "galata": [4], "bridge": [5], "dolmabahce": [6], "palace": [7], "tophane": [8],
         "msgsu": [9], "bau": [10], "square": [11], "kabatas": [12], "galataport": [13], "stadium_corner": [14],
         "shared": [15]}
CREST_SLOT = 0
SLOT_M_LM = 4  # material slot index of M_lm on meshes made by to_mesh() below


def slot_rect(slot):
    """(x, y, w, h) in atlas pixels from the image's top-left."""
    return ((slot % 4) * SLOT, (slot // 4) * SLOT, SLOT, SLOT)


def lm_uv(slot, x, y):
    """Blender UV of pixel (x, y) inside a slot, measured from the slot's top-left (as in an image editor)."""
    x0, y0, _, _ = slot_rect(slot)
    return ((x0 + x) / ATLAS, 1.0 - (y0 + y) / ATLAS)


def slot_png(group, slot):
    """Where a group keeps the 512 x 512 RGBA image of one of its slots (tools/map/lm_atlas.py packs them)."""
    return os.path.join(LM_DIR, group, "atlas", f"slot{slot}.png")


# ---------------------------------------------------------------- materials
MAT = {}


def materials():
    """Kit materials (M_kit, M_signs, M_kit2, M_shadow) + M_lm on a preview of the full atlas (all slots found)."""
    if MAT:
        return MAT
    MAT.update(kit_lib.make_materials(os.path.join(KIT_DIR, "textures")))
    im = bpy.data.images.new("lm_atlas_preview", ATLAS, ATLAS, alpha=True)
    import numpy as np
    px = np.zeros((ATLAS, ATLAS, 4), dtype=np.float32)
    for group, slots in SLOTS.items():
        for s in slots:
            p = slot_png(group, s) if s != CREST_SLOT else os.path.join(LM_DIR, "stadium", "atlas", "crest.png")
            if not os.path.exists(p):
                continue
            src = bpy.data.images.load(p, check_existing=False)
            if tuple(src.size) != (SLOT, SLOT):
                src.scale(SLOT, SLOT)
            a = np.array(src.pixels[:], dtype=np.float32).reshape(SLOT, SLOT, 4)  # bottom row first
            x0, y0, _, _ = slot_rect(s)
            px[ATLAS - y0 - SLOT:ATLAS - y0, x0:x0 + SLOT] = a
            bpy.data.images.remove(src)
    im.colorspace_settings.name = "sRGB"  # before the pixels: setting it regenerates a generated image (black)
    im.pixels[:] = px.ravel()
    im.pack()  # a generated image is not saved with the .blend otherwise: renders that append the build need it
    m = bpy.data.materials.new("M_lm")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = im
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(tx.outputs["Color"], mix.inputs[6])
    nt.links.new(ca.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    nt.links.new(tx.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.75
    for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "CLIP")):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    m.use_backface_culling = True
    MAT["M_lm"] = m
    return MAT


def to_mesh(g, name):
    """kit_lib.to_mesh with M_lm as material slot 4 (G faces pushed with slot=SLOT_M_LM)."""
    materials()
    return kit_lib.to_mesh(g, name, extra_material=MAT["M_lm"])


def lm_quad(g, pts, slot, px_rect, shade=1.0, two_sided=False):
    """Quad (bl, br, tr, tl) textured from a pixel rect (x, y, w, h) of one atlas slot, rect y from the slot's top."""
    x, y, w, h = px_rect
    uvs = [lm_uv(slot, x, y + h), lm_uv(slot, x + w, y + h), lm_uv(slot, x + w, y), lm_uv(slot, x, y)]
    pts = [tuple(p) for p in pts]
    cols = [g._col(p, shade) for p in pts]
    g._push(pts, uvs, cols, SLOT_M_LM, False)
    if two_sided:
        # 3 mm behind: an exact reversed copy gets welded onto the front by to_mesh's remove_doubles and dropped
        p0, p1, p3 = (Vector(p) for p in (pts[0], pts[1], pts[3]))
        n = (p1 - p0).cross(p3 - p0).normalized() * 0.003
        back = [tuple(Vector(p) - n) for p in pts[::-1]]
        g._push(back, uvs[::-1], cols[::-1], SLOT_M_LM, False)


def text_faces(g, text, o, right, up, height, sw, depth=0.0, size_w=None, font=FONT_BOLD, shade=1.0):
    """Lettering from a font as kit faces (swatch sw) on the plane through o spanned by right / up. depth > 0 extrudes
    the letters towards right x up (out of the wall) with side faces: channel letters that read at grazing angles."""
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = text
    if os.path.exists(font):
        cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = 1.0
    cu.extrude = 0.0
    cu.resolution_u = 3
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    k = height / max(1e-6, max(ys) - min(ys))
    if size_w:
        k = min(k, size_w / max(1e-6, max(xs) - min(xs)))
    o, r, u = Vector(o), Vector(right).normalized(), Vector(up).normalized()
    n = r.cross(u)
    P = lambda co, d=0.0: tuple(o + r * (co.x * k) + u * (co.y * k) + n * d)
    zr = None
    for p in me.polygons:
        g.face([P(me.vertices[i].co, depth) for i in p.vertices], sw, tuple(n), zr, shade)
    if depth > 0:
        bm = bmesh.new()
        bm.from_mesh(me)
        for e in bm.edges:
            if len(e.link_faces) == 1:
                f = e.link_faces[0]
                a, b = e.verts
                # keep the winding of the face the edge borders so the side faces point outward
                loop = next(l for l in f.loops if l.edge == e)
                if loop.vert != a:
                    a, b = b, a
                pts = [P(a.co, 0.0), P(b.co, 0.0), P(b.co, depth), P(a.co, depth)]
                g._push(pts, [kit_lib.pal_uv(sw, q, None) for q in pts], [g._col(q, shade * 0.82) for q in pts], 0, False)
        bm.free()
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    return k


# ---------------------------------------------------------------- output scene
def new_scene():
    """Empty scene with the three output collections; returns (vis, col, far)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MAT.clear()
    sc = bpy.context.scene
    out = []
    for name in ("LM_VIS", "LM_COL", "LM_FAR"):
        c = bpy.data.collections.new(name)
        sc.collection.children.link(c)
        out.append(c)
    materials()
    return tuple(out)


def add_mesh(coll, name, me):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


class Col:
    """Collision prisms: each piece its own convex component (<= 8 vertices: boxes, wedges, n-gons up to 4 sides),
    never sharing vertices with another (cityMap.ts makes one convex hull per connected component)."""

    def __init__(s):
        s.v, s.f = [], []

    def prism(s, ring, z0, z1):
        """Vertical prism over a convex ring of 3 or 4 (x, y) points."""
        assert 3 <= len(ring) <= 4
        b = len(s.v)
        n = len(ring)
        s.v += [(x, y, z0) for x, y in ring] + [(x, y, z1) for x, y in ring]
        s.f.append(list(range(b, b + n))[::-1])
        s.f.append(list(range(b + n, b + 2 * n)))
        for i in range(n):
            j = (i + 1) % n
            s.f.append([b + i, b + j, b + n + j, b + n + i])

    def box(s, c, u, hx, hy, z0, z1):
        """Box centred on c (x, y), local x along unit vector u, half sizes hx, hy, from z0 to z1."""
        nx, ny = -u[1], u[0]
        s.prism([(c[0] + u[0] * a + nx * b, c[1] + u[1] * a + ny * b) for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))], z0, z1)

    def hull(s, pts8):
        """Any convex piece given as its <= 8 corner points (faces rebuilt as a convex hull)."""
        assert len(pts8) <= 8
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in pts8]
        bmesh.ops.convex_hull(bm, input=vs)
        b = len(s.v)
        idx = {v: i for i, v in enumerate(bm.verts)}
        s.v += [tuple(v.co) for v in bm.verts]
        s.f += [[b + idx[v] for v in f.verts] for f in bm.faces]
        bm.free()

    def mesh(s, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata(s.v, [], s.f)
        me.update()
        return me


def save(group, patch):
    """Writes <group>.blend and patch.json. patch keys (all optional, polygons are [[x, y], ...] in Blender XY):
      replace    old CITY object names this group replaces (removed from every tile / city.glb by name)
      col_clear  polygons: old landmark collision (COL_landmarks*, COL_arcade_landmarks) with centroid inside goes
      bld_clear  polygons: kit buildings with their centre inside go (placements, far stand-in, COL_bld box)
      far_clear  polygons: old far-piece faces in city_ground (above the ground) inside go
      spots      {spot_id: [x, y]} the landmark centres this group covers (for the report)"""
    d = os.path.join(LM_DIR, group)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "patch.json"), "w", encoding="utf-8") as f:
        json.dump(patch, f, indent=1, ensure_ascii=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(d, f"{group}.blend"), compress=True)


def stats(coll):
    tris = 0
    for o in coll.objects:
        if o.type == "MESH":
            tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
    return tris


# ---------------------------------------------------------------- renders in context
def link_context(group, context_group=None):
    """Append the group's context.blend (tools/map/lm_context.py) into the current scene for renders: its CITY,
    DRESSING, ANCHORS collections plus Sun / world; OLD (the landmark being replaced) stays excluded."""
    path = os.path.join(LM_DIR, context_group or group, "context.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("CITY", "DRESSING", "ANCHORS", "OLD")]
        dst.objects = [o for o in src.objects if o in ("Sun",)]
        dst.worlds = list(src.worlds)
    sc = bpy.context.scene
    for c in dst.collections:
        if c is None:
            continue
        sc.collection.children.link(c)
        if c.name.startswith("OLD"):
            c.hide_render = True
            c.hide_viewport = True
    for o in dst.objects:
        if o is not None:
            sc.collection.objects.link(o)
    if dst.worlds:
        sc.world = dst.worlds[0]
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    try:
        sc.eevee.taa_render_samples = 16
    except AttributeError:
        pass


def camera(name="Cam"):
    sc = bpy.context.scene
    ob = sc.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        sc.collection.objects.link(ob)
    sc.camera = ob
    return ob


def render(path, cam_pos, target, fov_y=None, lens=None):
    """Perspective render from cam_pos looking at target. fov_y (degrees, vertical) like three.js, else lens mm."""
    ob = camera()
    cam = ob.data
    cam.type = "PERSP"
    cam.clip_end = 3000
    if fov_y:
        cam.sensor_fit = "VERTICAL"
        cam.angle_y = math.radians(fov_y)
    elif lens:
        cam.sensor_fit = "AUTO"
        cam.lens = lens
    ob.location = cam_pos
    ob.rotation_euler = (Vector(target) - Vector(cam_pos)).to_track_quat("-Z", "Y").to_euler()
    sc = bpy.context.scene
    sc.render.filepath = path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.render.render(write_still=True)


def chase_view(car_xy, car_z, heading_to):
    """The game's default chase camera (src/chaseCamera.ts): 6.2 m behind and 2.9 m above the car, looking 8 m ahead
    of it at 1.3 m; vertical FOV 66. car_xy / car_z: the car on the road (Blender), heading_to: a point it faces."""
    cx, cy = car_xy
    d = Vector((heading_to[0] - cx, heading_to[1] - cy, 0.0)).normalized()
    cam = (cx - d.x * 6.2, cy - d.y * 6.2, car_z + 2.9)
    look = (cx + d.x * 8.0, cy + d.y * 8.0, car_z + 1.3)
    return cam, look


def road_points(cx, cy, r, step=6.0):
    """Points on road centrelines within r of (cx, cy): [(x, y, z, edge name)] in Blender coords, from city.json."""
    data = json.load(open(CITY_JSON, encoding="utf-8"))
    out = []
    for e in data["edges"]:
        pts = e["pts"]
        for a, b in zip(pts, pts[1:]):
            A = Vector((a[0], -a[2], a[1]))
            B = Vector((b[0], -b[2], b[1]))
            n = max(1, int((B - A).length / step))
            for i in range(n + 1):
                p = A.lerp(B, i / n)
                if math.hypot(p.x - cx, p.y - cy) <= r:
                    out.append((p.x, p.y, p.z, e.get("name", "")))
    return out
