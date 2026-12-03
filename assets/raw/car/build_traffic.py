# Builds the traffic/parked car variants and exports public/models/traffic/<name>.glb.
# Run headless: blender --background --factory-startup --python build_traffic.py [-- --render]
# Material names are palette swatches (src/palette.ts) except "paint", which src/world/agentMesh.ts
# maps to the tinted white swatch; colours here only matter for the preview render.
import bpy, math, sys

ROOT = r"C:\PROJECTS\maps-from-hell"
HERE = ROOT + r"\assets\raw\car"
OUT_DIR = ROOT + r"\public\models\traffic"
RENDER = "--render" in sys.argv

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

sys.path.insert(0, HERE)
from carkit import *  # noqa: E402,F403

mat("paint", 0xb3302b, 0.5)
for name, hexc in {"glass": 0x4d606b, "metal": 0x3b3d40, "lamp": 0xf2ead2, "red": 0xb83a30, "white": 0xf3f0ea,
                   "yellow": 0xe2b231, "blue": 0x2f62a0, "orange": 0xd9702e, "concrete": 0xb9b5ad}.items():
    mat(name, hexc, 0.8)


def arch(zc, r, cy, sill):
    pts = [(zc - r, sill)]
    for i in range(7):
        a = math.pi - math.pi * i / 6
        pts.append((zc + r * math.cos(a), cy + r * math.sin(a)))
    return pts + [(zc + r, sill)]


def body(b, front, top, rear, sill, wz, r, cy, hw, m="paint"):
    # front/top/rear: profile points (z, y); bottom edge with two arches is added here.
    prof = front + top + rear + arch(-wz[1], r, cy, sill) + arch(wz[0], r, cy, sill)
    b.prism_x(prof, -hw, hw, m)
    for zc in (wz[0], -wz[1]):
        b.box(-hw + 0.25, hw - 0.25, sill, cy + r, zc - r, zc + r, "metal")  # wheel tub


def greenhouse(b, base_y, top_y, xb, xt, zb, zt, roof_m="paint"):
    # Opaque glass frustum (palette glass, as on the buildings) under a paint roof slab with dark pillars.
    bot = [(xb, base_y, zb[0]), (-xb, base_y, zb[0]), (-xb, base_y, zb[1]), (xb, base_y, zb[1])]
    top = [(xt, top_y, zt[0]), (-xt, top_y, zt[0]), (-xt, top_y, zt[1]), (xt, top_y, zt[1])]
    b.hexa(bot, top, "glass")
    b.box(-xt - 0.02, xt + 0.02, top_y - 0.02, top_y + 0.07, zt[1] - 0.04, zt[0] + 0.04, roof_m)
    for sx in (1, -1):
        for i in (0, 1):
            b.beam((sx * (xb + 0.005), base_y, zb[i]), (sx * (xt + 0.005), top_y, zt[i]), 0.07, 0.07, roof_m)


def wheels(b, hw, wz, r, w=0.24):
    for sx in (1, -1):
        for z in (wz[0], -wz[1]):
            x = sx * (hw - w / 2 + 0.02)
            b.cyl((x, r, z), r, -w / 2, w / 2, 10, "metal", "x")
            b.cyl((x, r, z), r * 0.55, -w / 2 - 0.01, w / 2 + 0.01, 8, "concrete", "x")


def ends(b, hw, zf, zr, y0, lamp_y, plate=True):
    for z, s in ((zf, 1), (zr, -1)):
        b.box(-hw - 0.02, hw + 0.02, y0, y0 + 0.14, *sorted((z - s * 0.04, z + s * 0.10)), "concrete")
        if plate:
            b.box(-0.24, 0.24, y0 + 0.02, y0 + 0.12, *sorted((z + s * 0.10, z + s * 0.11)), "white")
    for sx in (1, -1):
        x0, x1 = sorted((sx * (hw - 0.08), sx * (hw - 0.42)))
        b.box(x0, x1, lamp_y, lamp_y + 0.18, zf - 0.01, zf + 0.02, "lamp")
        b.box(x0, x1, lamp_y, lamp_y + 0.16, zr - 0.02, zr + 0.01, "red")
    b.box(-hw + 0.45, hw - 0.45, lamp_y, lamp_y + 0.18, zf - 0.01, zf + 0.015, "metal")  # grille


def side_strip(b, hw, y, z0, z1, m="metal"):
    for sx in (1, -1):
        b.box(*sorted((sx * (hw - 0.005), sx * (hw + 0.012))), y, y + 0.05, z0, z1, m)


def sedan(name, m="paint"):
    b = B()
    hw, wz, r = 0.88, (1.35, 1.35), 0.32
    body(b, [(2.18, 0.30), (2.18, 0.80)], [(0.80, 0.90), (0.78, 0.92), (-1.25, 0.92), (-1.32, 0.90)],
         [(-2.18, 0.86), (-2.18, 0.30)], 0.28, wz, 0.40, 0.33, hw, m)
    greenhouse(b, 0.92, 1.38, 0.80, 0.68, (0.78, -1.25), (0.20, -0.85))
    wheels(b, hw, wz, r)
    ends(b, hw, 2.18, -2.18, 0.30, 0.56)
    side_strip(b, hw, 0.58, -1.0, 0.95)
    return b


def taxi():
    b = sedan("taxi", "yellow")
    b.box(-0.26, 0.26, 1.45, 1.60, -0.25, -0.05, "lamp")  # TAKSI roof light
    b.box(-0.28, 0.28, 1.43, 1.47, -0.27, -0.03, "metal")
    for sx in (1, -1):
        for i in range(9):
            z = 0.85 - i * 0.22
            b.box(*sorted((sx * 0.875, sx * 0.893)), 0.70, 0.78, z - 0.11, z, "metal")
    return b


def hatch():
    b = B()
    hw, wz, r = 0.85, (1.22, 1.22), 0.30
    body(b, [(1.95, 0.30), (1.95, 0.78)], [(0.75, 0.90), (0.73, 0.92), (-1.85, 0.92)],
         [(-1.95, 0.88), (-1.95, 0.30)], 0.28, wz, 0.38, 0.31, hw)
    greenhouse(b, 0.92, 1.42, 0.78, 0.66, (0.73, -1.84), (0.12, -1.66))
    wheels(b, hw, wz, r)
    ends(b, hw, 1.95, -1.95, 0.30, 0.56)
    side_strip(b, hw, 0.56, -0.85, 0.75)
    return b


def van():
    b = B()
    hw, wz, r = 0.89, (1.42, 1.38), 0.32
    body(b, [(2.15, 0.30), (2.15, 0.80)], [(1.30, 0.95), (1.10, 1.00), (0.42, 1.80), (-2.15, 1.85)],
         [(-2.15, 0.30)], 0.28, wz, 0.40, 0.33, hw)
    # Windscreen and cab side windows as thin glass slabs on the body.
    ws = lambda x, v, t: (x, 1.00 + 0.78 * v + t * 0.76, 1.10 - 0.66 * v + t * 0.65)
    b.hexa([ws(-0.80, 0.08, -0.01), ws(0.80, 0.08, -0.01), ws(0.80, 0.92, -0.01), ws(-0.80, 0.92, -0.01)],
           [ws(-0.80, 0.08, 0.015), ws(0.80, 0.08, 0.015), ws(0.80, 0.92, 0.015), ws(-0.80, 0.92, 0.015)], "glass")
    for sx in (1, -1):
        x0, x1 = sorted((sx * (hw - 0.01), sx * (hw + 0.012)))
        b.box(x0, x1, 1.08, 1.66, 0.25, 0.92, "glass")
        b.box(x0, x1, 0.40, 1.70, -0.10, -0.08, "metal")  # cab / cargo seam
        b.box(*sorted((sx * 0.70, sx * 0.80)), 1.85, 1.90, -1.9, 0.3, "metal")  # roof bars
    b.box(-0.02, 0.02, 0.40, 1.75, -2.17, -2.15, "metal")  # rear door split
    wheels(b, hw, wz, r)
    ends(b, hw, 2.15, -2.15, 0.30, 0.58)
    side_strip(b, hw, 0.62, -2.0, 1.0)
    return b


def dolmus():
    b = B()
    hw, wz, r = 0.99, (1.80, 1.75), 0.36
    body(b, [(2.70, 0.35), (2.70, 0.95)], [(2.05, 1.15), (1.95, 1.20), (1.50, 2.15), (-2.70, 2.20)],
         [(-2.70, 0.35)], 0.32, wz, 0.44, 0.37, hw, "white")
    ws = lambda x, v, t: (x, 1.20 + 0.95 * v + t * 0.90, 1.95 - 0.45 * v + t * 0.43)
    b.hexa([ws(-0.90, 0.06, -0.01), ws(0.90, 0.06, -0.01), ws(0.90, 0.94, -0.01), ws(-0.90, 0.94, -0.01)],
           [ws(-0.90, 0.06, 0.015), ws(0.90, 0.06, 0.015), ws(0.90, 0.94, 0.015), ws(-0.90, 0.94, 0.015)], "glass")
    for sx in (1, -1):
        x0, x1 = sorted((sx * (hw - 0.01), sx * (hw + 0.012)))
        b.box(x0, x1, 1.30, 1.95, -2.50, 1.45, "glass")
        for z in (-1.55, -0.6, 0.35):
            b.box(*sorted((sx * (hw + 0.012), sx * (hw + 0.02))), 1.30, 1.95, z - 0.04, z + 0.04, "white")  # window posts
        b.box(*sorted((sx * (hw - 0.005), sx * (hw + 0.015))), 1.02, 1.14, -2.70, 2.0, "blue")
    b.box(-hw - 0.012, -hw + 0.01, 0.42, 1.98, 0.45, 0.50, "metal")  # sliding door seam (kerb side)
    b.box(-0.55, 0.55, 2.20, 2.44, 1.00, 1.18, "yellow")  # DOLMUS roof board
    b.box(-0.45, 0.45, 2.26, 2.38, 1.18, 1.185, "metal")
    wheels(b, hw, wz, r, 0.26)
    ends(b, hw, 2.70, -2.70, 0.35, 0.72)
    return b


VARIANTS = {"sedan": sedan("sedan"), "taxi": taxi(), "hatch": hatch(), "van": van(), "dolmus": dolmus()}
stats = {}
for i, (name, b) in enumerate(VARIANTS.items()):
    ob = obj(name, b)
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    stats[name] = len(me.loop_triangles)
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    kw = dict(filepath=f"{OUT_DIR}\\{name}.glb", export_format="GLB", use_selection=True, export_yup=True, export_apply=True)
    try:
        bpy.ops.export_scene.gltf(**kw, export_texcoords=False, export_cameras=False, export_lights=False)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)
print("TRAFFIC_TRIS", stats)

if RENDER:
    from mathutils import Vector
    sc = bpy.context.scene
    for i, name in enumerate(VARIANTS):
        bpy.data.objects[name].location = P(-6 + i * 3.0, 0, 0)
    g = B()
    g.box(-20, 20, -0.02, 0.0, -20, 20, "concrete")
    obj("ground", g, export=False)
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 4.0
    sun.color = (1.0, 0.92, 0.8)
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(35))
    sc.collection.objects.link(so)
    world = bpy.data.worlds.new("w")
    sc.world = world
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.75, 0.68, 0.58, 1)
    cam = bpy.data.cameras.new("cam")
    cam.lens = 35
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        try:
            sc.render.engine = engine
            break
        except Exception:
            pass
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.view_settings.view_transform = "Standard"
    co.location = P(10, 6, 10)
    co.rotation_euler = (Vector(P(0, 0.8, 0)) - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = HERE + "\\preview_traffic.png"
    bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=HERE + "\\traffic.blend")
