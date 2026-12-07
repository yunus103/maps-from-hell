# Far view for the Bosphorus side of the map: layered silhouette ribbons, one ferry, two tiny boats.
# Run headless: blender --background --factory-startup --python build_skyline.py [-- --render]
# Outputs: skyline.blend, public/map/skyline.glb, public/models/props/{ferry,boat_sail,boat_fishing}.glb,
#          review renders in assets/raw/map/review/skyline/ (with --render).
#
# Skyline coordinates: the arc centre is the world origin; +X (east) is the middle of the arc, Blender Y = -game Z.
# Water level is z = 0 in this file: in the game set group.position.y = water y, and the arc centre may be moved by
# group.position.x/z (or scaled uniformly about it) to fit the real coastline. Faces point at the arc centre.
# Ferry/boats: game coords (x right, y up, z forward = bow), origin at the waterline, hull bottom at y < 0.
# Path follow: group.position = path point; group.rotation.y = Math.atan2(dirX, dirZ) (bow = +Z).
import bpy, bmesh, math, random, sys, json, struct

ROOT = r"C:\PROJECTS\maps-from-hell"
HERE = ROOT + r"\assets\raw\map\skyline"
REVIEW = ROOT + r"\assets\raw\map\review\skyline"
PROPS = ROOT + r"\public\models\props"
RENDER = "--render" in sys.argv

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
sys.path.insert(0, ROOT + r"\assets\raw\car")
sys.path.insert(0, HERE)
from carkit import B, obj, mat, P, MATS, EXPORT, srgb  # noqa: E402


import skyline_kit as K  # noqa: E402
from skyline_kit import (Layer, M3, make_hill, hill_strip, hexrgb, mix, lin, WARM, HAZE, LIGHT, smooth, clamp01,  # noqa: E402
                         cypress3d, pine3d, window3d, boat3d, hull_palette, rgb)
import skyline3d as S3  # noqa: E402
K.MATS = MATS
ANG = math.radians


def arc(r, deg):
    return r * ANG(deg)


for name, hexc, rough in (("skyline", 0xffffff, 1.0), ("skyline_lights", 0xffd27a, 1.0), ("mid", 0xffffff, 0.9),
                          ("mid_lights", 0xffd27a, 1.0)):
    mat(name, hexc, rough)
    nt = MATS[name].node_tree
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])


def hazefn(d):  # aerial perspective baked into the 3D layers: clear near the quay, pale blue at the far hills
    return 0.05 + 0.62 * smooth(250, 1400, d)


def satfn(d):  # near shore pushed more saturated
    return 1.0 + 0.45 * (1 - smooth(350, 1000, d))


# ---- far ribbons: low rolling hills topped with city massing, a few small distant mosques
far = []
lights = Layer("skyline_lights", 1000, 0.0)
# four haze bands, near to far: each a dense irregular roofline along its ridge with domes and minarets, the colour
# stepping from dusty violet toward the warm horizon haze (aerial perspective baked in; the game adds a little more)
BANDS = (("sky_L0e_hills", 1480, 0.66, 104, 36, 3, 0xcdbfc2, 5, (-64, -30, 4, 38, 70)),
         ("sky_L0c_hills", 1320, 0.54, 92, 34, 5, 0xbcaebb, 4, (-58, -12, 21, 47, 66)),
         ("sky_L0b_hills", 1160, 0.42, 78, 32, 7, 0xa59bb2, 3, (-44, -3, 30, 58)),
         ("sky_L0_hills", 1000, 0.30, 62, 30, 11, 0x8c88a6, 2, (-31, 9, 36, 52)))
for name, r, t, base, amp, seed, col, nm, mdeg in BANDS:
    L = Layer(name, r, t)
    L.base = col
    s1 = arc(r, 76)
    f = make_hill(base, amp, seed, -s1, s1, freq=(0.0016, 0.006))
    hill_strip(L, f, -s1, s1, (col, col), seed=seed, flat=True)
    S3.massing(L, lights, f, -s1, s1, random.Random(nm), hmax=22, sc=1.15)
    rg_ = random.Random(nm + 10)
    for deg in mdeg:
        sm = arc(r, deg) + rg_.uniform(-60, 60)
        k_ = (r / 1000.0) * rg_.uniform(0.7, 1.0)
        mins = rg_.choice(([(-24, 38)], [(-22, 36), (22, 46)], [(-26, 40), (26, 40)], [(24, 34)]))
        S3.mini_mosque(L, sm, f(sm) - 2, k_, mins)
    far.append(L)
sky_objs = [Lx.build() for Lx in far]
lights_obj = lights.build(lights=True)
lights_obj.name = "skyline_lights"
sky_objs.append(lights_obj)

# ---------------------------------------------------------------- 3D layers
mp = M3("skyline_peninsula"); ms = M3("skyline_shore"); ml = M3("mid_lights", haze=0.0)
for m_ in (mp, ms):
    m_.hazefn, m_.satfn = hazefn, satfn
S3.LT[0] = ml
rg = random.Random(77)
MK = 1.7  # mosque scale: bigger than life so they read from the quay

# -- historic peninsula: coast runs from the near-left tip diagonally away to the right
pc = S3.Curve([(30, 390), (120, 414), (225, 459), (338, 529), (458, 611), (578, 698)])
Lp = pc.L
tp = lambda u: smooth(0, 240, u) * smooth(0, 180, Lp - u)
pvmax = lambda u: 264 * tp(u)


def pbase(u, v):
    t = clamp01(v / max(pvmax(u), 1.0))
    ridge = math.sin(math.pi * min(1.0, t * 0.92)) ** 0.8
    amp = (60 + 28 * math.sin(u * 0.015 + 0.8) + 14 * math.sin(u * 0.04 + 2.0)) * tp(u) ** 0.6
    return 1.2 + amp * ridge + 2.0 * math.sin(u * 0.05 + v * 0.04) * ridge


land = S3.Land(pc, pvmax, pbase)
SITES = [  # (u, v, pad/keep radius, builder, extra yaw)
    (112, 16, 54, S3.yeni, 0.0),
    (248, 118, 62, S3.ayasofya, 0.05),
    (352, 100, 58, S3.blue, -0.05),
    (480, 160, 84, S3.suleymaniye, 0.0),
    (40, 56, 22, lambda m, z: S3.small(m, z, 0), 0.1),
    (420, 42, 22, lambda m, z: S3.small(m, z, 1), -0.1),
    (555, 92, 22, lambda m, z: S3.small(m, z, 0), 0.0),
]
for u_, v_, rad, _, _ in SITES:
    land.add_pad(u_, v_, rad)
land.build(mp, S3.terrain_color)
keep = [(u_, v_ - 8 if rad > 30 else v_, rad + 16) for u_, v_, rad, _, _ in SITES]
for u_, v_, rad, builder, yo in SITES:
    x, y, yaw = pc.world(u_, v_)
    mp.frame(0, 0, x, y, yaw + yo)
    mp.sc, mp.zo = MK, land.h(u_, v_)
    builder(mp, 0.0)
S3.terraces(mp, land, random.Random(62), 20, Lp - 20, cover=0.4)
placed = S3.city(mp, ml, land, random.Random(31), 8, Lp - 8, 5, 264, keep, dens=1.0, per=(2, 4),
                 dens_v=lambda v: 1.0 if v < 200 else 0.5)
S3.trees(mp, land, rg, placed, 16, Lp - 16, 26, keep)
S3.ridge_trees(mp, land, rg, 30, Lp - 30, 14)

# -- Galata hill beyond the Golden Horn, with the tower
gpts = [pc.world(u, 264 * tp(u) + 100)[:2] for u in range(0, 470, 80)]
gc = S3.Curve(gpts)
gL = gc.L
gtp = lambda u: smooth(0, 120, u) * smooth(0, 160, gL - u)
gvmax = lambda u: 200 * gtp(u)
gland = S3.Land(gc, gvmax, lambda u, v: 1.5 + 60 * math.sin(math.pi * min(1.0, v / (gvmax(u) + 1.0) * 0.92)) ** 0.8 * gtp(u) ** 0.6 * (0.75 + 0.25 * math.sin(u * 0.025)))
gland.add_pad(140, 100, 12)
gland.build(mp, S3.terrain_color)
x, y, yaw = gc.world(140, 100)
mp.frame(0, 0, x, y, yaw, 1.3, gland.h(140, 100))
S3.galata3d(mp, 0.0)
gplaced = S3.city(mp, ml, gland, random.Random(41), 8, gL - 8, 4, 200, [(140, 100, 15)], dens=1.1, per=(2, 4),
                  step_u=(34, 50), step_v=(28, 40))
S3.trees(mp, gland, rg, gplaced, 16, gL - 16, 22, [(140, 100, 15)])

# -- near Asian shore on the left: yali row on the quay, terraces and clusters behind
lpts = [(-390 * math.sin(ANG(a)), 390 * math.cos(ANG(a))) for a in range(66, 2, -3)]
lc = S3.Curve(lpts)
lL = lc.L
ltp = lambda u: smooth(0, 100, u) * smooth(0, 120, lL - u)
lvmax = lambda u: 260 * ltp(u)
lland = S3.Land(lc, lvmax, lambda u, v: 1.5 + (38 + 12 * math.sin(u * 0.017)) * math.sin(math.pi * min(1.0, v / (lvmax(u) + 1.0) * 0.92)) ** 0.8 * ltp(u) ** 0.6)
lland.build(ms, S3.terrain_color)
u = 16.0
while u < lL - 30:
    w, d = rg.uniform(14, 23), rg.uniform(9, 12)
    x, y, yaw = lc.world(u + w / 2, d / 2 + 6)
    S3.yali(ms, ml, x, y, yaw, w, d, rg.choice([2, 2, 3]), rg.choice(S3.FAC), rg.choice(S3.ROOF), rg)
    u += w + rg.uniform(3, 7)
lplaced = S3.city(ms, ml, lland, random.Random(51), 8, lL - 8, 26, 250, [], dens=1.0, per=(2, 4),
                  step_u=(34, 48), step_v=(26, 36), dens_v=lambda v: 1.0 if v < 200 else 0.7)
S3.terraces(ms, lland, random.Random(61), 12, lL - 12)
S3.trees(ms, lland, rg, lplaced, 16, lL - 16, 26, [], vmin=24)
S3.ridge_trees(ms, lland, rg, 30, lL - 30, 14)
x, y, yaw = lc.world(lL * 0.55, 150)
lland.add_pad(lL * 0.55, 150, 24)

# -- bridge: from the left shore receding to the far hills, diagonal to the shore
S3.bridge3d(ms, ml, (-230, 470), (-1150, 830), lambda x_, y_: 12.0, deck=60.0, tower=125.0)

# -- pier + moored boats in front of the peninsula's Yeni-Cami-like mosque
x, y, yaw = pc.world(70, 0)
ms.frame(0, 0, x, y, yaw)
ms.box(0, -19, 3.8, 38, -0.2, 0.5, 0x8a6a48, 0xa07b52)
for yy in range(-36, 0, 5):
    for sx in (-1.8, 1.8):
        ms.cyl(sx, yy, 0.2, 0.2, -1.6, 0.5, 5, 0x5e4630, cap=False)
for i in range(10):
    side = 1 if i % 2 == 0 else -1
    L_, W_ = rg.uniform(5.5, 9.0), rg.uniform(2.0, 2.9)
    boat3d(ms, 0, 0, 0, 0, 0, 1, 1, 0xffffff, 0xffffff, "open", rg) if False else None
    ms.frame(0, 0, x, y, yaw)
    bx, by = side * (1.9 + W_ / 2 + 0.5), -4 - (i // 2) * 7.0
    ox = x + bx * math.cos(yaw) - by * math.sin(yaw)
    oy = y + bx * math.sin(yaw) + by * math.cos(yaw)
    boat3d(ms, 0, 0, ox, oy, yaw + math.pi / 2 + rg.uniform(-0.12, 0.12) + (0 if rg.random() < 0.5 else math.pi),
           L_, W_, hull_palette(rg), 0xf0eadc, "cabin" if i % 3 == 0 else "open", rg)
for bx_, by_ in ((-45, 250), (225, 320), (390, 400), (-150, 320), (140, 230), (310, 350)):
    boat3d(ms, 0, 0, bx_, by_, rg.uniform(0, 6.28), rg.uniform(6, 10), rg.uniform(2.2, 3.0), hull_palette(rg), 0xf0eadc, "cabin", rg)

# -- Maiden's-Tower-like islet
ms.frame(0, 0, 100, 290)
ol = [(math.cos(a) * rg.uniform(9, 12.5), math.sin(a) * rg.uniform(9, 12.5)) for a in [2 * math.pi * i / 11 for i in range(11)]]
ms.loft(ol, -1.4, 1.0, 1.6, 0.8, 0x6b655c, 0x9a9384)
ms.cyl(0, 0, 8.0, 7.6, -1.0, 2.2, 14, 0xd9d2c0, 0xece6d4)
ms.cyl(0, 0, 3.4, 3.2, 2.2, 10.0, 12, 0xf0ebe0, 0xfbf6ea)
for zz in (4.0, 6.6, 8.8):
    ms.fq(0, -3.38, 0.9, zz, zz + 1.4, 0x35566f, 0x6d8fae)
ms.cyl(0, 0, 4.3, 4.3, 9.6, 10.1, 12, 0xe8dcc2, 0xf4ecd8)
ms.cyl(0, 0, 4.0, 4.0, 10.1, 10.9, 12, 0xf6efe0, 0xf6efe0, cap=False)
ms.cyl(0, 0, 2.7, 2.6, 10.1, 13.4, 12, 0xf0ebe0, 0xfbf6ea)
for r0_, r1_, z0_, z1_ in ((2.9, 2.5, 13.4, 14.1), (2.5, 1.6, 14.1, 14.9), (1.6, 0.6, 14.9, 15.5)):
    ms.cyl(0, 0, r0_, r1_, z0_, z1_, 12, 0xd9482e, 0xf0694f)
ms.cyl(0, 0, 0.6, 0.0, 15.5, 16.6, 8, 0xd9b24a, 0xe8c860)
ms.box(5.3, 1.0, 4.2, 5.6, 2.2, 5.2, 0xf0e2c8)
ms.gable(5.3, 1.0, 5.2, 6.4, 5.2, 1.8, 0xc4552f, along_y=True)

mp_obj, ms_obj, ml_obj = mp.build("mid"), ms.build("mid"), ml.build("mid_lights")
mid_objs = [mp_obj, ms_obj, ml_obj]
all_lights = [lights_obj, ml_obj]


# ---------------------------------------------------------------- ferry (game coords)
for name, hexc in {"white": 0xf3f0ea, "red": 0xb83a30, "glass": 0x4d606b, "metal": 0x3b3d40, "yellow": 0xe2b231,
                   "blue": 0x2f62a0, "concrete": 0xb9b5ad}.items():
    mat(name, hexc, 0.8)


def mirrored(half):  # right-side outline (x>=0) from stern to bow -> closed outline
    return half + [(-x, z) for x, z in half[::-1] if x != 0]


def ring(outline, y, sx=1.0, sz=1.0):
    return [(x * sx, y, z * sz) for x, z in outline]


def ferry():
    b = B()
    hull = mirrored([(2.4, -13.0), (3.0, -11.0), (3.25, -6.0), (3.25, 4.0), (2.9, 8.0), (2.2, 10.6), (1.2, 12.3), (0, 13.4)])
    b.prism(ring(hull, -1.2, 0.7, 0.93), ring(hull, 0.2, 0.97, 0.99), "red")
    b.prism(ring(hull, 0.2, 0.97, 0.99), ring(hull, 1.6), "white")
    d1 = mirrored([(2.85, -10.5), (2.85, 5.0), (1.9, 7.6), (0.6, 8.8), (0, 9.0)])
    b.prism(ring(d1, 1.6), ring(d1, 3.9), "white")
    d2 = mirrored([(2.45, -9.0), (2.45, 3.0), (1.5, 5.3), (0, 6.0)])
    b.prism(ring(d2, 3.9), ring(d2, 6.0), "white")
    roof = mirrored([(2.6, -9.2), (2.6, 3.2), (1.6, 5.6), (0, 6.3)])
    b.prism(ring(roof, 6.0), ring(roof, 6.25), "white")
    for sx in (1, -1):
        for (x0, y0, y1, z0, z1) in ((2.85, 2.25, 3.4, -9.8, 4.4), (2.45, 4.6, 5.5, -8.4, 2.4)):
            xa, xb = sorted((sx * x0 - 0.02 * sx, sx * (x0 + 0.07)))
            b.box(xa, xb, y0, y1, z0, z1, "glass")
    b.box(-1.7, 1.7, 6.25, 8.0, 0.8, 4.2, "white")
    b.box(-1.78, 1.78, 6.25, 8.2, 0.7, 4.3, "white") if False else None
    b.box(-1.5, 1.5, 6.8, 7.6, 4.2, 4.27, "glass")
    b.box(-1.78, 1.78, 8.0, 8.25, 0.6, 4.4, "white")
    for sx in (1, -1):
        xa, xb = sorted((sx * 1.68, sx * 1.76))
        b.box(xa, xb, 6.8, 7.6, 1.0, 4.0, "glass")
    b.cyl((0, 0, -3.4), 1.05, 6.25, 9.7, 10, "red", "y")
    b.cyl((0, 0, -3.4), 1.12, 8.9, 9.25, 10, "white", "y")
    b.cyl((0, 0, -3.4), 1.08, 9.7, 10.6, 10, "metal", "y")
    b.box(-0.08, 0.08, 8.25, 11.5, 2.7, 2.86, "metal")
    for sx in (1, -1):
        xa, xb = sorted((sx * 1.9, sx * 2.5))
        b.box(xa, xb, 6.25, 7.05, -7.5, -5.0, "white")
        b.box(xa, xb, 6.95, 7.05, -7.5, -5.0, "yellow")
    return b


def boat_sail():
    b = B()
    hull = mirrored([(0.55, -2.0), (0.8, -0.5), (0.7, 1.4), (0.3, 2.6), (0, 3.2)])
    b.prism(ring(hull, 0.0, 0.8, 0.95), ring(hull, 0.7), "white")
    b.box(-0.03, 0.03, 0.7, 7.5, 0.0, 0.07, "metal")
    b.prism_x([(0.2, 1.0), (0.2, 7.2), (-1.8, 1.3)], -0.02, 0.02, "white")
    b.prism_x([(0.35, 1.2), (0.35, 5.2), (2.2, 1.3)], -0.02, 0.02, "yellow")
    return b


def boat_fishing():
    b = B()
    hull = mirrored([(0.9, -3.0), (1.3, -1.5), (1.3, 1.5), (0.8, 3.0), (0, 4.0)])
    b.prism(ring(hull, 0.0, 0.7, 0.95), ring(hull, 1.0), "blue")
    b.box(-0.8, 0.8, 1.0, 2.6, -2.4, 0.2, "white")
    b.box(-0.85, 0.85, 1.9, 2.1, -2.5, 0.3, "red")
    b.box(-0.05, 0.05, 2.6, 4.2, -1.4, -1.3, "metal")
    return b


prop_objs = {}
for name, bld in (("ferry", ferry()), ("boat_sail", boat_sail()), ("boat_fishing", boat_fishing())):
    prop_objs[name] = obj(name, bld)
for o in prop_objs.values():
    o.location = (0, 0, 0)


def tri_count(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    ob.evaluated_get(dg).to_mesh_clear()
    return n


def export(objs, path, vcol=False, normals=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
              export_cameras=False, export_lights=False)
    extra = dict(export_texcoords=False, export_normals=normals)
    if vcol:
        extra["export_vertex_color"] = "ACTIVE"
    for attempt in (dict(kw, **extra), dict(kw, export_vertex_color="ACTIVE") if vcol else kw, kw):
        try:
            bpy.ops.export_scene.gltf(**attempt)
            return
        except TypeError:
            continue


export(sky_objs, ROOT + r"\public\map\skyline.glb", vcol=True)
export(mid_objs, ROOT + r"\public\map\skyline_mid.glb", vcol=True, normals=True)
for n, o in prop_objs.items():
    export([o], f"{PROPS}\\{n}.glb")

# verify COLOR_0 made it into the skyline glb
with open(ROOT + r"\public\map\skyline.glb", "rb") as fh:
    fh.read(12)
    ln, _ = struct.unpack("<II", fh.read(8))
    js = json.loads(fh.read(ln))
ncol = sum(1 for m in js["meshes"] for p in m["primitives"] if "COLOR_0" in p["attributes"])
print("SKYLINE_COLOR0_PRIMS", ncol, "of", sum(len(m["primitives"]) for m in js["meshes"]),
      "materials", [m["name"] for m in js["materials"]])
print("SKYLINE_TRIS", {o.name: tri_count(o) for o in sky_objs + mid_objs})
print("PROP_TRIS", {n: tri_count(o) for n, o in prop_objs.items()})
bpy.ops.wm.save_as_mainfile(filepath=HERE + r"\skyline.blend")

if not RENDER:
    sys.exit(0)

# ---------------------------------------------------------------- review renders
sc = bpy.context.scene
WATER_Z, QUAY_Z, CAM_H = 0.0, 1.4, 2.2


def emit_material(name, tint_default=(1, 1, 1), lights=False):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 1.0
    mx.inputs[7].default_value = (*tint_default, 1)
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(vc.outputs["Color"], mx.inputs[6])
    nt.links.new(mx.outputs[2], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    m.use_backface_culling = False
    return m, mx, em


sky_mat, sky_mx, _ = emit_material("rv_sky")
water_mat, _, _ = emit_material("rv_water")
dome_mat, _, _ = emit_material("rv_dome")
shore_mat, shore_mx, _ = emit_material("rv_skyline")
lit_mat, lit_mx, lit_em = emit_material("rv_lights")
for o in sky_objs:
    o.data.materials.clear()
    o.data.materials.append(lit_mat if o.name == "skyline_lights" else shore_mat)
rv_mid = bpy.data.materials.new("rv_mid")
try:
    rv_mid.use_nodes = True
except Exception:
    pass
_vc = rv_mid.node_tree.nodes.new("ShaderNodeVertexColor"); _vc.layer_name = "Col"
rv_mid.node_tree.links.new(_vc.outputs["Color"], rv_mid.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
rv_mid.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
for o in mid_objs[:2]:
    o.data.materials.clear(); o.data.materials.append(rv_mid)
mid_objs[2].data.materials.clear(); mid_objs[2].data.materials.append(lit_mat)

# sky dome
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=64, radius=3900)
dome_me = bpy.data.meshes.new("dome")
bm.to_mesh(dome_me); bm.free()
dome_me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
dome_me.materials.append(dome_mat)
dome = bpy.data.objects.new("dome", dome_me); sc.collection.objects.link(dome)

# water grid
xs = [0, 5, 15, 30, 60, 100, 160, 240, 340, 480, 680, 900, 1200, 1600, 2200, 3200, 4600]
yl = [0, 3, 8, 16, 30, 55, 90, 140, 210, 320, 480, 700, 1000, 1500, 2200, 3200, 4600]
ys = [-y for y in yl[:0:-1]] + yl
wv = [(x, y, WATER_Z) for x in xs for y in ys]
wf = []
for i in range(len(xs) - 1):
    for j in range(len(ys) - 1):
        a = i * len(ys) + j
        wf.append((a, a + len(ys), a + len(ys) + 1, a + 1))
water_me = bpy.data.meshes.new("water"); water_me.from_pydata(wv, [], wf)
water_me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
water_me.materials.append(water_mat)
water = bpy.data.objects.new("water", water_me); sc.collection.objects.link(water)


def paint(me, fn):
    ca = me.color_attributes["Col"]
    flat = []
    for v in me.vertices:
        c = lin(fn(v.co.x, v.co.y, v.co.z))
        flat += [c[0], c[1], c[2], 1.0]
    ca.data.foreach_set("color", flat)
    me.update()


LOOKS = {
    "morning": dict(top=0x5c9bd6, mid=0xbcdcf0, hor=0xf4e2c0, wnear=0x2fb8b0, wmid=0x1f86bf, wdeep=0x1a5fa6, whor=0xd8e6ee,
                    glitter=(1.0, 0.93, 0.75), gl_amt=0.6, sun_az=215.0, sun_el=34, sun_col=(1.0, 0.93, 0.8), sun_e=4.6, rim_e=0.0, glow_amt=0.5,
                    sky_tint=(1.0, 0.98, 0.94), glow=0.0, amb=0.7, amb_col=(0.82, 0.9, 1.0)),
    "evening": dict(top=0x2c3d86, mid=0x8a6eb0, hor=0xf6a27c, wnear=0x2d8ea0, wmid=0x2a5a96, wdeep=0x1d3a78, whor=0xe39a8a,
                    glitter=(1.0, 0.6, 0.45), gl_amt=0.3, sun_az=215.0, sun_el=9, sun_col=(1.0, 0.6, 0.34), sun_e=7.0, rim_e=1.5, glow_amt=0.0,
                    sky_tint=(0.84, 0.7, 0.9), glow=1.0, amb=0.55, amb_col=(0.72, 0.58, 0.95)),
}


def sky_fn(L):
    top, mid, hor = hexrgb(L["top"]), hexrgb(L["mid"]), hexrgb(L["hor"])
    sdir = (math.cos(ANG(14)), 0, math.sin(ANG(14)))

    def f(x, y, z):
        n = math.sqrt(x * x + y * y + z * z)
        e = z / n
        c = mix(hor, mid, smooth(0.0, 0.22, e))
        c = mix(c, top, smooth(0.15, 0.85, e))
        if e < 0:
            c = hor
        d = max(0.0, (x * sdir[0] + y * sdir[1] + z * sdir[2]) / n)
        return mix(c, mix(hor, (1, 0.95, 0.85), 0.6), min(1.0, d ** 20 * 0.7 * L["glow_amt"] * 2))
    return f


def water_fn(L):
    near, mid, deep, hor = (hexrgb(L[k]) for k in ("wnear", "wmid", "wdeep", "whor"))

    def f(x, y, z):
        c = mix(near, mid, smooth(0, 90, x))
        c = mix(c, deep, smooth(60, 380, x))
        c = mix(c, hor, smooth(500, 3200, math.hypot(x, y)) ** 0.7)
        g = math.exp(-(y / (0.10 * x + 10)) ** 2) * smooth(40, 380, x) * (1 - smooth(1200, 3200, x))
        return mix(c, L["glitter"], g * L["gl_amt"])
    return f


# quay + bollards (lit), plain placeholder
q = B()
q.box(-90, 0, -120, 120, WATER_Z - 3, QUAY_Z, "concrete")  # P() maps game z -> -y; symmetric so fine
q.box(-0.8, 0, -120, 120, QUAY_Z, QUAY_Z + 0.12, "white")
for yy in (-42, -26, -12, 12, 26, 42):
    q.cyl((-1.6, 0, yy), 0.22, QUAY_Z, QUAY_Z + 0.55, 8, "metal", "y")
quay = obj("quay", q, export=False)
# game coords inside B are (x, y=up, z) -> blender (x, -z, y): box() above used (y0,y1) as up already.

# fix quay: carkit box args are (x0,x1,y0,y1,z0,z1) = x, up, depth -> rebuild with correct order
bpy.data.objects.remove(quay, do_unlink=True)
q = B()
q.box(-90, 0, WATER_Z - 3, QUAY_Z, -120, 120, "concrete")
q.box(-0.8, 0, QUAY_Z, QUAY_Z + 0.12, -120, 120, "white")
for zz in (-42, -26, -12, 12, 26, 42):
    q.cyl((-1.6, QUAY_Z, zz), 0.22, 0, 0.55, 8, "metal", "y")
quay = obj("quay", q, export=False)

# ferry + boats in the water
def place(ob, x, y, rot=0.0, scale=1.0):
    ob.location = (x, y, WATER_Z)
    ob.rotation_euler = (0, 0, rot)
    ob.scale = (scale,) * 3


place(prop_objs["ferry"], 330, 55, math.pi)           # bow +Z game = -Y blender; rot 180 -> heading north (left)
place(prop_objs["boat_sail"], 190, -70, math.radians(200), 1.0)
place(prop_objs["boat_fishing"], 520, 120, math.radians(30), 1.0)

sun_d = bpy.data.lights.new("sun", "SUN")
sun_o = bpy.data.objects.new("sun", sun_d); sc.collection.objects.link(sun_o)
rim_d = bpy.data.lights.new("rim", "SUN"); rim_d.color = (0.75, 0.45, 1.0); rim_d.energy = 0
rim_o = bpy.data.objects.new("rim", rim_d); sc.collection.objects.link(rim_o)
world = bpy.data.worlds.new("w"); sc.world = world
bg = world.node_tree.nodes.get("Background")

cam = bpy.data.cameras.new("cam")
cam.sensor_fit = "VERTICAL"; cam.angle = ANG(62); cam.clip_end = 20000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
co.location = (-6, 0, QUAY_Z + CAM_H)
from mathutils import Vector
co.rotation_euler = (Vector((500, 0, QUAY_Z + CAM_H + 18)) - co.location).to_track_quat("-Z", "Y").to_euler()
for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
    try:
        sc.render.engine = engine
        break
    except Exception:
        pass
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.view_settings.view_transform = "Standard"
try:
    sc.eevee.taa_render_samples = 16
except Exception:
    pass

for name, L in LOOKS.items():
    paint(dome_me, sky_fn(L))
    paint(water_me, water_fn(L))
    shore_mx.inputs[7].default_value = (*L["sky_tint"], 1)
    lit_em.inputs["Strength"].default_value = 3.0 * L["glow"]
    for lo in all_lights:
        lo.hide_render = L["glow"] == 0
    sun_d.energy = L["sun_e"]; sun_d.color = L["sun_col"]
    tv = Vector((-math.cos(ANG(L["sun_az"])) * math.cos(ANG(L["sun_el"])), -math.sin(ANG(L["sun_az"])) * math.cos(ANG(L["sun_el"])),
                 -math.sin(ANG(L["sun_el"]))))
    sun_o.rotation_euler = Vector((0, 0, -1)).rotation_difference(tv).to_euler()
    rim_d.energy = L["rim_e"]
    rtv = Vector((-math.cos(ANG(12)) * 0.9, math.sin(ANG(12)) * 0.9 + 0.3, -0.25)).normalized()  # from the east, low: rim on far shores
    rim_o.rotation_euler = Vector((0, 0, -1)).rotation_difference(rtv).to_euler()
    bg.inputs["Color"].default_value = (*lin(L["amb_col"]), 1)
    bg.inputs["Strength"].default_value = L["amb"]
    sc.render.filepath = f"{REVIEW}\\skyline_{name}.png"
    bpy.ops.render.render(write_still=True)
    if name == "morning":
        cam.angle = ANG(26)
        tgt = Vector((560, -300, 34))
        co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = f"{REVIEW}\\skyline_peninsula_closeup.png"
        bpy.ops.render.render(write_still=True)
        cam.angle = ANG(62)
        co.rotation_euler = (Vector((500, 0, QUAY_Z + CAM_H + 18)) - co.location).to_track_quat("-Z", "Y").to_euler()
print("DONE")
