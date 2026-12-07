# Round-8 review renders (storefronts, painted-street trap, sahil terrace, skyline) from the game's chase camera
# (cameras.CHASE_VIEWS) plus the standard street views, into review/city/*_v8.png. Adds a preview of the
# painted-street trap (world/traps.ts buildMural, public/map/mural.webp) on its FTUE edge, since trap pieces are
# built in game code, not in the Blender city.
#   blender --background assets/raw/map/city/city_dressed.blend --python assets/raw/map/review/render_v8.py [-- names]
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "city"))
import cameras  # noqa: E402
import render_city  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SUFFIX = "_v11"
OUT = os.path.join(HERE, "city")
MURAL_EDGE, MURAL_T = 57, 0.5
ROAD_P, SW_P, H, D = 8.0, 2.5, 12.0, 0.3   # = MURAL in src/world/traps.ts


def mural_preview():
    import json
    city = json.load(open(cameras.CITY_JSON, encoding="utf8"))
    e = city["edges"][MURAL_EDGE]
    half = e["width"] / 2 + city["sidewalk"]
    L = sum(math.dist(e["pts"][k], e["pts"][k + 1]) for k in range(len(e["pts"]) - 1))
    p, d = cameras._edge_at(e, L * MURAL_T)
    o = Vector((p[0], -p[2], p[1]))
    al = Vector((d[0], -d[1], 0)).normalized()          # along the street (Blender)
    ac = Vector((-al.y, al.x, 0))                        # across
    ph = ROAD_P / 2 + SW_P
    xs = [-half, -e["width"] / 2, e["width"] / 2, half]
    us = [0, (ph - ROAD_P / 2) / (2 * ph), (ph + ROAD_P / 2) / (2 * ph), 1]
    me = bpy.data.meshes.new("mural_prev")
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()
    # wall body
    body = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    for v in body:
        lx, lz, ly = v.co.x * 2 * half, v.co.z * 0.46 - 0.17, v.co.y * 2 * D   # footing only (sky is cut out)
        v.co = o + ac * lx + al * ly + Vector((0, 0, lz))
    paint_faces = []
    for s in (-1, 1):
        vs = []
        for k, x in enumerate(xs):
            u = us[k] if s > 0 else 1 - us[k]
            base = o + ac * x + al * (s * D)
            vs.append((bm.verts.new(base), bm.verts.new(base + Vector((0, 0, H))), u))
        for k in range(3):
            (a, at, ua), (b, bt, ub) = vs[k], vs[k + 1]
            f = bm.faces.new((a, b, bt, at))
            for lp, uv in zip(f.loops, ((ua, 0), (ub, 0), (ub, 1), (ua, 1))):
                lp[uvl].uv = uv
            paint_faces.append(f)
    bm.normal_update()
    for f in paint_faces:
        f.material_index = 1
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("mural_prev", me)
    bpy.context.scene.collection.objects.link(ob)
    wall = bpy.data.materials.new("mural_wall")
    wall.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.75, 0.72, 0.66, 1)
    paint = bpy.data.materials.new("mural_paint")
    nt = paint.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(ROOT, "public", "map", "mural.webp"))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    try:
        paint.surface_render_method = "DITHERED"
    except Exception:
        paint.blend_method = "CLIP"
    bsdf.inputs["Emission Strength"].default_value = 0.0   # lit by the scene, as in traps.ts
    bsdf.inputs["Roughness"].default_value = 0.95
    me.materials.append(wall)
    me.materials.append(paint)
    # brick piers at the building lines with a trim cap (traps.ts PIER)
    brick = bpy.data.materials.new("mural_brick")
    brick.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.58, 0.19, 0.10, 1)
    for sgn in (-1, 1):
        for (w_, h0, h1, dd, mat_) in ((0.45, 0.06, 4.6, D + 0.06, brick), (0.55, 4.6, 4.74, D + 0.1, wall)):
            cx = (-half if sgn < 0 else half - 0.45) + 0.225
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            pr = bpy.context.active_object
            pr.scale = (w_, 2 * dd, h1 - h0)
            pr.location = o + ac * cx + Vector((0, 0, (h0 + h1) / 2))
            pr.rotation_euler = (0, 0, math.atan2(ac.y, ac.x))
            pr.data.materials.append(mat_)


def signs_preview():
    """The game's place signs (src/world/signs.ts geometry, tools/map/sign_preview.py atlas) as Blender meshes."""
    import json
    city = json.load(open(cameras.CITY_JSON, encoding="utf8"))
    places = city["places"]
    rows = (len(places) + 1) // 2
    ASPECT = 512 / 96
    BOARD_Y, BOARD_MAX, MARGIN, BOARD_OFF = 3.8, 4.0, 0.45, 0.17
    BL_X, BL_Y, BL_LEN, BL_OFF = 0.24, 3.8, 2.0, 0.2
    SHED_Y, SHED_W, SHED_OFF = 4.25, 3.4, 0.12
    PL_Y, PL_W, PL_OFF = 2.86, 1.5, 0.07
    g2b = lambda v: Vector((v[0], -v[2], v[1]))
    up = Vector((0, 0, 1))
    me = bpy.data.meshes.new("signs_prev")
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new()

    def quad(k, c, right, top, w, h, mat=1):
        u0 = (k % 2) / 2
        u1 = u0 + 0.5
        v1 = 1 - (k // 2) / rows
        v0 = v1 - 1 / rows
        vs = [bm.verts.new(c + right * (a * w / 2) + top * (b_ * h / 2)) for a, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f = bm.faces.new(vs)
        f.material_index = mat
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uvl].uv = uv

    def box(c, a, b_, sa, sb, sc_):
        cc = a.cross(b_)
        r = bmesh.ops.create_cube(bm, size=1.0)
        for v in r["verts"]:
            x, y, z = v.co
            v.co = c + a * (x * sa) + b_ * (y * sb) + cc * (z * sc_)

    def wall_board(k, o, u, n, x, y, w, off):
        h = w / ASPECT
        c = o + u * x + n * off + up * (y + h / 2)
        box(c - n * (off / 2 + 0.005), u, up, w + 0.06, h + 0.06, off - 0.01)
        quad(k, c + n * 0.002, u, up, w, h)

    for k, p in enumerate(places):
        f = p.get("front")
        if not f:
            continue
        o, u, n = g2b(f["o"]), g2b(f["u"]), g2b(f["n"])
        if f["kind"] == "shop":
            wall_board(k, o, u, n, f["w"] / 2, BOARD_Y, min(f["w"] - 2 * MARGIN, BOARD_MAX), BOARD_OFF)
            wid = BL_LEN / ASPECT
            c = o + u * BL_X + n * (BL_OFF + wid / 2) + up * (BL_Y + BL_LEN / 2)
            box(c, u, up, 0.04, BL_LEN + 0.06, wid + 0.06)
            for s_ in (-1, 1):
                face = u * s_
                top = face.cross(up)         # = signs.ts (the game -> Blender axis map is a rotation)
                quad(k, c + face * 0.025, up, top, BL_LEN, wid)
            if f.get("side"):   # signs.ts sideBoards: the name on both side walls of a free-standing storefront
                dep = f["side"]
                w = min(dep - 0.8, 4.6)
                h = w / ASPECT
                for s_ in (-1, 1):
                    face = u * s_
                    right = up.cross(face)
                    c = o + u * (0 if s_ < 0 else f["w"]) - n * (dep / 2) + face * 0.06 + up * (1.5 + h / 2)
                    box(c - face * 0.035, right, up, w + 0.06, h + 0.06, 0.05)
                    quad(k, c + face * 0.002, right, up, w, h)
        elif f["kind"] == "shed":
            wall_board(k, o, u, n, f["w"] / 2, SHED_Y, SHED_W, SHED_OFF)
        else:
            wall_board(k, o, u, n, f["door"], PL_Y, PL_W, PL_OFF)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("signs_prev", me)
    bpy.context.scene.collection.objects.link(ob)
    wood = bpy.data.materials.new("signs_wood")
    wood.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.1, 0.045, 0.02, 1)
    sm = bpy.data.materials.new("signs_atlas")
    nt = sm.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(HERE, "city", "_sign_atlas.png"))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.3
    bsdf.inputs["Roughness"].default_value = 0.7
    me.materials.append(wood)
    me.materials.append(sm)


def warm_grade(sc):
    """Late-afternoon grade close to the game's warm daylight: a lower, warmer sun, punchier contrast (the round-8
    renders were flat overcast)."""
    sun = bpy.data.objects.get("city_sun")
    if sun:
        sun.data.energy = 3.4
        sun.data.color = (1.0, 0.82, 0.62)
        d = Vector((-0.5, 0.6, 0.62)).normalized()
        sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            pass
    sc.view_settings.exposure = 0.15


def main():
    render_city.setup()
    warm_grade(bpy.context.scene)
    mural_preview()
    signs_preview()
    sc = bpy.context.scene
    os.makedirs(OUT, exist_ok=True)
    views = [(n, f()) for n, f in cameras.CHASE_VIEWS]
    views += [(n, (loc, tgt)) for n, loc, tgt, ortho in cameras.CAMERAS if not ortho and n in ("sea_corridor", "sahil_quay", "mahalle_stairs")]
    for name, (loc, tgt) in views:
        if ARGS and name not in ARGS:
            continue
        cameras._camera(sc, name, loc, tgt, None)
        sc.camera.data.angle_y = math.radians(cameras.CHASE_FOV if name.startswith("chase") else cameras.FOV_DEG)
        sc.render.use_compositing = True
        sc.render.resolution_x, sc.render.resolution_y = 1600, 900
        sc.render.resolution_percentage = 100
        sc.render.filepath = os.path.join(OUT, name + SUFFIX + ".png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", sc.render.filepath)


if __name__ == "__main__":   # probes import mural_preview / signs_preview only
    main()
