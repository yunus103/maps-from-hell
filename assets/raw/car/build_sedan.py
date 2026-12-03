# Builds the hero courier sedan and exports public/models/car/sedan.glb.
# Run headless: blender --background --factory-startup --python build_sedan.py [-- --render]
# Geometry is written in game coordinates (x = driver side, y = up, z = forward) and converted
# to Blender's Z-up; the glTF exporter's +Y-up conversion then lands it back in game space.
import bpy, bmesh, math, sys

ROOT = r"C:\PROJECTS\maps-from-hell"
OUT_BLEND = ROOT + r"\assets\raw\car\sedan.blend"
OUT_GLB = ROOT + r"\public\models\car\sedan.glb"
RENDER_DIR = ROOT + r"\assets\raw\car"
RENDER = "--render" in sys.argv

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


sys.path.insert(0, RENDER_DIR)
from carkit import *  # noqa: E402,F403

# Names are the contract with src/carModel.ts (paint, door_alt, glass, head, tail, amber, taxi_sign, passenger_clothes).
mat("paint", 0x5a9be8, 0.45)
mat("door_alt", 0xe0d3b4, 0.7)  # primer-beige replacement door
mat("trim", 0x26242c, 0.8)
mat("tub", 0x141317, 0.95)
mat("chrome", 0xc9ccd1, 0.3, 0.7)
mat("glass", 0x8fb0c4, 0.1, 0.0, True, False, 0.55)  # sky-tinted so the panes read as surfaces from above
mat("roof", 0xefe9dc, 0.6)  # cream vinyl roof: reads as a closed cabin from the high chase camera
mat("head", 0xfff2c4, 0.3, 0.0, False, True)
mat("tail", 0xd8323f, 0.3, 0.0, False, True)
mat("amber", 0xe8902e, 0.3, 0.0, False, True)
mat("interior", 0x6b4a36, 0.9)
mat("skin", 0xd9a77e, 0.7)
mat("jacket", 0xd9702e, 0.8)
mat("cap", 0x2b3f6b, 0.8)
mat("pants", 0x2b2a33, 0.9)
mat("box", 0xd9702e, 0.75)
mat("white", 0xf3f0ea, 0.7)
mat("plate", 0xf3f0ea, 0.6)
mat("eu_blue", 0x2f62a0, 0.6)
mat("nazar_blue", 0x1f4fa8, 0.4)
mat("nazar_light", 0x7fc4ec, 0.4)
mat("sticker", 0xe2b231, 0.6, 0.0, True)
mat("sticker_red", 0xb83a30, 0.6, 0.0, True)
mat("taxi_sign", 0xf2d24a, 0.5, 0.0, False, True)
mat("passenger_clothes", 0xffffff, 0.8)


# ---- dimensions (must match CAR_DIMS / WHEEL_LAYOUT in src/carModel.ts) ----
HW = 0.90  # body half width (doors stand proud to 0.922; W = 1.85)
WZ = 1.452  # wheel z
AR, AY = 0.47, 0.39  # arch radius / centre height
BELT = 1.07
ROOF = 1.68
GB = dict(zf=0.85, zr=-1.32, x=0.86)  # greenhouse base
GT = dict(zf=0.25, zr=-0.92, x=0.72, y=1.65)  # greenhouse top (under the roof slab)


def arch(zc):
    pts = [(zc - AR, 0.30)]
    for i in range(9):
        a = math.pi - math.pi * i / 8
        pts.append((zc + AR * math.cos(a), AY + AR * math.sin(a)))
    pts.append((zc + AR, 0.30))
    return pts


# ---- body shell ----
b = B()
prof = [(2.13, 0.34), (2.13, 0.96), (0.86, 1.035), (0.84, BELT), (-1.32, BELT), (-1.40, 1.05), (-2.13, 1.00), (-2.13, 0.34), (-2.10, 0.30)]
prof += arch(-WZ) + arch(WZ) + [(2.10, 0.30)]
b.prism_x(prof, -HW, HW, "paint")
for zc in (-WZ, WZ):
    b.box(-0.69, 0.69, 0.30, 0.86, zc - AR, zc + AR, "tub")
# Engine bay shows when the hood pops.
eb = lambda z: 0.96 + (2.13 - z) / (2.13 - 0.86) * 0.075 + 0.004
b.quad([(-0.80, eb(2.05), 2.05), (0.80, eb(2.05), 2.05), (0.80, eb(0.95), 0.95), (-0.80, eb(0.95), 0.95)][::-1], "tub")
# Door seams, chrome beltline, cowl, wipers.
for sx in (1, -1):
    for z in (0.85, -0.31, -1.03):
        b.box(*sorted((sx * 0.899, sx * 0.913)), 0.36, 1.06, z - 0.008, z + 0.008, "trim")
    b.box(*sorted((sx * 0.858, sx * 0.906)), BELT - 0.005, BELT + 0.018, -1.32, 0.84, "chrome")
b.box(-0.82, 0.82, 1.06, 1.09, 0.80, 0.90, "trim")
ws = lambda x, v, off=0.012: (x, 1.07 + 0.58 * v + off * 0.72, 0.85 - 0.60 * v + off * 0.69)
for x0 in (-0.62, 0.08):
    b.beam(ws(x0, 0.05), ws(x0 + 0.52, 0.17), 0.018, 0.012, "trim")
# Rear plate on the trunk panel.
b.box(-0.25, 0.25, 0.66, 0.80, -2.145, -2.13, "plate")
b.box(-0.25, -0.21, 0.66, 0.80, -2.15, -2.14, "eu_blue")
for i in range(5):
    x = -0.17 + i * 0.08
    b.box(x, x + 0.05, 0.69, 0.77, -2.149, -2.144, "trim")
b.cyl((-0.55, 0.33, 0), 0.035, -2.28, -2.10, 8, "chrome", "z")
b.beam((-0.80, 1.02, 1.80), (-0.86, 1.72, 1.66), 0.012, 0.012, "trim")  # antenna
obj("body", b)

# ---- greenhouse ----
b = B()


def side_pt(sx, z_base, z_top, v, t):
    # Point on the side window plane: v = 0 base, 1 top; t = outward offset.
    x = GB["x"] + (GT["x"] - GB["x"]) * v + t
    return (sx * x, BELT + (GT["y"] - BELT) * v, z_base + (z_top - z_base) * v)


def side_patch(sx, zb0, zb1, zt0, zt1, m="trim", t0=-0.015, t1=0.012):
    bottom = [side_pt(sx, zb0, zt0, 0, t0), side_pt(sx, zb1, zt1, 0, t0), side_pt(sx, zb1, zt1, 1, t0), side_pt(sx, zb0, zt0, 1, t0)]
    top = [side_pt(sx, zb0, zt0, 0, t1), side_pt(sx, zb1, zt1, 0, t1), side_pt(sx, zb1, zt1, 1, t1), side_pt(sx, zb0, zt0, 1, t1)]
    b.hexa(bottom, top, m)


for sx in (1, -1):
    side_patch(sx, 0.75, 0.86, 0.14, 0.26)  # A pillar
    side_patch(sx, -0.36, -0.26, -0.38, -0.29)  # B pillar
    side_patch(sx, -1.33, -1.00, -0.93, -0.70)  # thick C pillar
b.box(-0.765, 0.765, 1.60, 1.625, -0.97, 0.30, "trim")  # drip rail outlines the roof
b.box(-0.745, 0.745, 1.60, ROOF, -0.95, 0.28, "roof")
# Front/rear pillar fronts so the windscreen and rear glass get framed edges.
for sx in (1, -1):
    b.beam((sx * 0.84, BELT, 0.86), (sx * 0.71, 1.645, 0.255), 0.08, 0.05, "trim")
    b.beam((sx * 0.84, BELT, -1.33), (sx * 0.71, 1.645, -0.93), 0.10, 0.05, "trim")
# Rubber frames along the windscreen and rear-window edges.
for z0, z1 in ((0.86, 0.255), (-1.33, -0.93)):
    b.beam((-0.84, BELT + 0.01, z0), (0.84, BELT + 0.01, z0), 0.05, 0.04, "trim")
    b.beam((-0.71, 1.635, z1), (0.71, 1.635, z1), 0.05, 0.04, "trim")
# Roof rack: rails on feet plus two crossbars (the heavy crate sits just above them).
for sx in (1, -1):
    b.box(sx * 0.64 - 0.025, sx * 0.64 + 0.025, 1.70, 1.725, -0.88, 0.20, "trim")
    for z in (-0.82, 0.14):
        b.box(sx * 0.64 - 0.02, sx * 0.64 + 0.02, ROOF, 1.70, z - 0.03, z + 0.03, "trim")
for z in (-0.62, 0.02):
    b.box(-0.68, 0.68, 1.712, 1.735, z - 0.025, z + 0.025, "trim")
obj("cabin", b)

# Glass: windscreen, rear and side panes (double-sided, transparent in game).
b = B()
gb = [(GB["x"], BELT, GB["zf"]), (-GB["x"], BELT, GB["zf"]), (-GB["x"], BELT, GB["zr"]), (GB["x"], BELT, GB["zr"])]
gt = [(GT["x"], GT["y"], GT["zf"]), (-GT["x"], GT["y"], GT["zf"]), (-GT["x"], GT["y"], GT["zr"]), (GT["x"], GT["y"], GT["zr"])]
for i in range(4):
    j = (i + 1) % 4
    b.quad([gb[i], gb[j], gt[j], gt[i]], "glass")
obj("glass", b, closed=False)

# Rear-window sticker (outside the glass): yellow tag with a red chevron.
b = B()
rw = lambda u, v, off: (u * (0.86 - 0.14 * v), 1.07 + 0.58 * v + off * 0.568, -1.32 + 0.40 * v - off * 0.823)
b.quad([rw(-0.78, 0.08, 0.006), rw(-0.30, 0.08, 0.006), rw(-0.30, 0.26, 0.006), rw(-0.78, 0.26, 0.006)], "sticker")
b.quad([rw(-0.70, 0.11, 0.008), rw(-0.62, 0.11, 0.008), rw(-0.50, 0.17, 0.008), rw(-0.58, 0.17, 0.008)], "sticker_red")
b.quad([rw(-0.58, 0.17, 0.008), rw(-0.50, 0.17, 0.008), rw(-0.62, 0.23, 0.008), rw(-0.70, 0.23, 0.008)], "sticker_red")
b.quad([rw(-0.45, 0.14, 0.008), rw(-0.37, 0.14, 0.008), rw(-0.37, 0.20, 0.008), rw(-0.45, 0.20, 0.008)], "sticker_red")
obj("sticker", b, closed=False)

# ---- hood (origin on the windscreen hinge; damage.ts lifts it) ----
b = B()
HZ0, HZ1 = 0.86, 2.15
hy = lambda z: 1.08 - (z - HZ0) / (HZ1 - HZ0) * 0.08
b.hexa([(-0.885, hy(HZ0) - 0.035, HZ0), (0.885, hy(HZ0) - 0.035, HZ0), (0.885, hy(HZ1) - 0.035, HZ1), (-0.885, hy(HZ1) - 0.035, HZ1)],
       [(-0.885, hy(HZ0), HZ0), (0.885, hy(HZ0), HZ0), (0.885, hy(HZ1), HZ1), (-0.885, hy(HZ1), HZ1)], "paint")
for x in (-0.30, 0.30):
    b.beam((x, hy(HZ0 + 0.1) + 0.004, HZ0 + 0.1), (x, hy(HZ1 - 0.12) + 0.004, HZ1 - 0.12), 0.05, 0.014, "paint")
obj("hood", b, origin=(0, BELT, HZ0))

# ---- doors (origin on the front hinge line) ----
DOORS = {"door_FL": (1, 0.84, -0.30), "door_FR": (-1, 0.84, -0.30), "door_RL": (1, -0.32, -1.02), "door_RR": (-1, -0.32, -1.02)}
for name, (sx, z0, z1) in DOORS.items():
    b = B()
    x0, x1 = sorted((sx * HW, sx * 0.922))
    b.box(x0, x1, 0.36, 1.06, z1, z0, "door_alt" if name == "door_FR" else "paint")
    r0, r1 = sorted((sx * 0.92, sx * 0.94))
    b.box(r0, r1, 0.60, 0.66, z1 + 0.01, z0 - 0.01, "trim")
    h0, h1 = sorted((sx * 0.92, sx * 0.936))
    b.box(h0, h1, 0.90, 0.93, z1 + 0.08, z1 + 0.20, "chrome")
    obj(name, b, origin=(sx * HW, 0.7, z0))

# ---- bumpers and lights ----
b = B()
b.box(-0.95, 0.95, 0.36, 0.52, 2.12, 2.27, "chrome")
for sx in (1, -1):
    b.box(*sorted((sx * 0.27, sx * 0.95)), 0.42, 0.47, 2.27, 2.282, "trim")
b.box(-0.26, 0.26, 0.38, 0.50, 2.27, 2.285, "plate")
b.box(-0.26, -0.21, 0.38, 0.50, 2.285, 2.29, "eu_blue")
for i in range(5):
    x = -0.17 + i * 0.08
    b.box(x, x + 0.05, 0.405, 0.475, 2.285, 2.29, "trim")
obj("bumper_F", b, origin=(0, 0.44, 2.2))

b = B()
b.box(-0.95, 0.95, 0.36, 0.52, -2.27, -2.12, "chrome")
b.box(-0.95, 0.95, 0.42, 0.47, -2.282, -2.27, "trim")
obj("bumper_R", b, origin=(0, 0.44, -2.2))

b = B()
b.box(-0.44, 0.44, 0.64, 0.92, 2.12, 2.14, "trim")  # grille
for y in (0.68, 0.74, 0.80, 0.86):
    b.box(-0.43, 0.43, y, y + 0.016, 2.14, 2.15, "chrome")
for sx in (1, -1):
    b.box(*sorted((sx * 0.46, sx * 0.88)), 0.64, 0.92, 2.12, 2.145, "chrome")
    b.box(*sorted((sx * 0.49, sx * 0.665)), 0.67, 0.89, 2.145, 2.155, "head")
    b.box(*sorted((sx * 0.685, sx * 0.86)), 0.67, 0.89, 2.145, 2.155, "head")
    b.box(*sorted((sx * 0.70, sx * 0.88)), 0.545, 0.615, 2.12, 2.15, "amber")
obj("lights_F", b)

b = B()
for sx in (1, -1):
    b.box(*sorted((sx * 0.36, sx * 0.90)), 0.64, 0.90, -2.145, -2.12, "trim")
    b.box(*sorted((sx * 0.38, sx * 0.70)), 0.66, 0.88, -2.155, -2.145, "tail")
    b.box(*sorted((sx * 0.71, sx * 0.88)), 0.66, 0.88, -2.155, -2.145, "amber")
obj("lights_R", b)

# ---- door mirrors ----
for name, sx in (("mirror_L", 1), ("mirror_R", -1)):
    b = B()
    b.beam((sx * 0.90, 1.08, 0.74), (sx * 1.0, 1.14, 0.71), 0.04, 0.03, "trim")
    b.box(*sorted((sx * 0.96, sx * 1.09)), 1.10, 1.21, 0.66, 0.75, "trim")
    b.box(*sorted((sx * 0.97, sx * 1.08)), 1.11, 1.20, 0.655, 0.66, "chrome")
    obj(name, b, origin=(sx * 0.90, 1.08, 0.74))

# ---- interior ----
b = B()
b.box(-0.82, 0.82, BELT - 0.01, 1.15, 0.50, 0.76, "trim")  # dashboard
b.beam((0.40, 1.14, 0.62), (0.40, 1.22, 0.45), 0.05, 0.05, "trim")
b.torus((0.40, 1.24, 0.43), 0.15, 0.018, 12, 4, "trim", 0.55)
for sx in (1, -1):
    b.box(sx * 0.40 - 0.24, sx * 0.40 + 0.24, BELT - 0.01, 1.42, -0.44, -0.33, "interior")
    b.box(sx * 0.40 - 0.13, sx * 0.40 + 0.13, 1.45, 1.58, -0.44, -0.35, "interior")
    b.box(sx * 0.40 - 0.02, sx * 0.40 + 0.02, 1.41, 1.46, -0.42, -0.37, "chrome")
b.box(-0.74, 0.74, BELT - 0.01, 1.33, -1.08, -0.98, "interior")  # rear bench back
# Interior mirror with a nazar boncugu hanging off it.
b.beam((0, 1.635, 0.24), (0, 1.57, 0.27), 0.02, 0.02, "trim")
b.box(-0.11, 0.11, 1.53, 1.58, 0.255, 0.285, "trim")
b.beam((0, 1.53, 0.27), (0, 1.43, 0.27), 0.004, 0.004, "white")
b.cyl((0, 1.40, 0.27), 0.034, -0.006, 0.006, 10, "nazar_blue", "z")
b.cyl((0, 1.40, 0.27), 0.022, -0.008, 0.008, 10, "white", "z")
b.cyl((0, 1.40, 0.27), 0.014, -0.010, 0.010, 8, "nazar_light", "z")
b.cyl((0, 1.40, 0.27), 0.007, -0.012, 0.012, 6, "trim", "z")
obj("interior", b)

# Courier thermal box on the rear seat.
b = B()
b.box(-0.64, -0.16, BELT - 0.01, 1.42, -0.95, -0.56, "box")
b.box(-0.65, -0.15, 1.29, 1.33, -0.96, -0.55, "white")
b.box(-0.62, -0.18, 1.42, 1.435, -0.93, -0.58, "trim")
obj("courier_box", b)


def figure(b, x, clothes, cap):
    b.hexa([(x - 0.19, BELT - 0.01, -0.33), (x + 0.19, BELT - 0.01, -0.33), (x + 0.19, BELT - 0.01, -0.10), (x - 0.19, BELT - 0.01, -0.10)],
           [(x - 0.17, 1.37, -0.32), (x + 0.17, 1.37, -0.32), (x + 0.17, 1.37, -0.13), (x - 0.17, 1.37, -0.13)], clothes)
    b.cyl((x, 1.36, -0.22), 0.05, 0, 0.06, 6, "skin", "y")
    b.sphere((x, 1.47, -0.21), 0.11, 10, 6, "skin", 1.1)
    if cap:
        b.cyl((x, 1.525, -0.21), 0.118, 0, 0.075, 10, "cap", "y")
        b.box(x - 0.09, x + 0.09, 1.525, 1.54, -0.13, 0.0, "cap")
    else:
        b.box(x - 0.1, x + 0.1, 1.53, 1.58, -0.30, -0.14, "pants")  # hair
    for s in (1, -1):
        sh = (x + s * 0.18, 1.33, -0.22)
        if cap:  # hands on the wheel
            el, ha = (x + s * 0.21, 1.17, 0.04), (x + s * 0.14, 1.24, 0.40)
        else:  # hands in the lap
            el, ha = (x + s * 0.21, 1.14, -0.10), (x + s * 0.12, 1.12, 0.12)
        b.beam(sh, el, 0.08, 0.08, clothes)
        b.beam(el, ha, 0.07, 0.07, clothes)
        b.box(ha[0] - 0.035, ha[0] + 0.035, ha[1] - 0.035, ha[1] + 0.035, ha[2] - 0.02, ha[2] + 0.04, "skin")


b = B()
figure(b, 0.40, "jacket", True)
obj("driver", b)
b = B()
figure(b, -0.40, "passenger_clothes", False)
obj("passenger", b)

# ---- livery extras (hidden in game unless the livery asks) ----
b = B()
b.box(-0.28, 0.28, ROOF, 1.83, -0.08, 0.12, "taxi_sign")
b.box(-0.30, 0.30, ROOF, 1.70, -0.10, 0.14, "trim")
obj("taxi_sign", b)
b = B()
for sx in (1, -1):
    for row, y in enumerate((0.72, 0.78)):
        z = 0.80 - row * 0.06
        while z > -1.0:
            if not -0.34 < z < -0.24:
                b.box(*sorted((sx * 0.921, sx * 0.926)), y, y + 0.06, z - 0.06, z, "trim")
            z -= 0.12
obj("taxi_checker", b)
b = B()
for sx in (1, -1):
    b.box(*sorted((sx * 0.899, sx * 0.927)), 0.90, 0.97, -2.10, 2.10, "white")
obj("yoldas_band", b)

# ---- wheel: axle along x, hubcap facing +x (carModel.ts mirrors it for the left side) ----
b = B()
b.cyl((0, 0, 0), 0.38, -0.13, 0.13, 14, "trim", "x")
b.cyl((0, 0, 0), 0.25, 0.12, 0.145, 12, "chrome", "x")
b.cyl((0, 0, 0), 0.07, 0.14, 0.165, 8, "trim", "x")
b.box(0.14, 0.152, -0.20, 0.20, -0.03, 0.03, "trim")
b.box(0.14, 0.152, -0.03, 0.03, -0.20, 0.20, "trim")
wheel = obj("wheel", b, origin=(0, 0, 0))
wheel.location = P(0.785, 0.38, WZ)
for i, (x, z) in enumerate(((-0.785, WZ), (0.785, -WZ), (-0.785, -WZ))):
    w = bpy.data.objects.new(f"wheel_preview_{i}", wheel.data)
    w.location = P(x, 0.38, z)
    if x < 0:
        w.rotation_euler = (0, 0, math.pi)
    bpy.context.scene.collection.objects.link(w)

# ---- stats + export ----
dg = bpy.context.evaluated_depsgraph_get()
tris = 0
for ob in EXPORT:
    me = ob.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    tris += len(me.loop_triangles)
    ob.evaluated_get(dg).to_mesh_clear()

bpy.ops.object.select_all(action="DESELECT")
for ob in EXPORT:
    ob.select_set(True)
kw = dict(filepath=OUT_GLB, export_format="GLB", use_selection=True, export_yup=True, export_apply=True)
try:
    bpy.ops.export_scene.gltf(**kw, export_texcoords=False, export_cameras=False, export_lights=False)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
print("SEDAN_TRIS", tris)

# ---- preview scene (not exported) ----
if RENDER:
    sc = bpy.context.scene
    g = B()
    g.box(-12, 12, -0.02, 0.0, -12, 12, "trim")
    ground = obj("ground", g, export=False)
    mat("asphalt", 0x8e867a, 0.95)
    ground.data.materials[0] = MATS["asphalt"]
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 4.0
    sun.color = (1.0, 0.92, 0.8)
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(35))
    sc.collection.objects.link(so)
    world = bpy.data.worlds.new("w")
    sc.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.75, 0.68, 0.58, 1)
    bg.inputs["Strength"].default_value = 0.9
    cam = bpy.data.cameras.new("cam")
    cam.lens = 50
    co = bpy.data.objects.new("cam", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        try:
            sc.render.engine = engine
            break
        except Exception:
            pass
    if sc.render.engine == "CYCLES":
        sc.cycles.samples = 32
    sc.render.resolution_x, sc.render.resolution_y = 1280, 800
    sc.view_settings.view_transform = "Standard"
    from mathutils import Vector
    shots = {"preview_front34": (6.5, 2.6, 6.0), "preview_rear34": (-6.0, 3.2, -6.5), "preview_taxi_side": (-8.5, 1.4, 0.2), "preview_chase": (0.0, 3.4, -7.8)}
    show = lambda names, on: [setattr(bpy.data.objects[n], "hide_render", not on) for n in names]
    taxi = ["taxi_sign", "taxi_checker"]
    for name, (x, y, z) in shots.items():
        is_taxi = "taxi" in name
        show(["passenger", "yoldas_band"], False)
        show(taxi, is_taxi)
        show(["courier_box", "sticker"], not is_taxi)
        col = srgb(0xe2b231 if is_taxi else 0x5a9be8)
        MATS["paint"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = col
        MATS["door_alt"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = col if is_taxi else srgb(0xe0d3b4)
        co.location = P(x, y, z)
        d = Vector(P(0, 0.85, 0)) - co.location
        co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = RENDER_DIR + "\\" + name + ".png"
        bpy.ops.render.render(write_still=True)

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
