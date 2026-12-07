# Builds the pat-pat (single-axle walking tractor pulling a plank trailer, amca on the spring seat)
# -> public/models/vehicles/patpat.glb.
# Run: blender -b --factory-startup --python assets/raw/vehicles/build_patpat.py [-- --render]
# Game coords (x = driver/left, y = up, z = forward); see vkit.py. Contract: scratchpad contracts.md "Vehicle GLB".
# wheel_FL/FR = the tractor's lugged drive wheels, wheel_RL/RR = the trailer wheels.
import bpy, bmesh, math, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib, vkit  # noqa: E402
importlib.reload(vkit)
from vkit import *  # noqa: E402,F403

OUT_GLB = ROOT + r"\public\models\vehicles\patpat.glb"
OUT_BLEND = HERE + r"\patpat.blend"
REVIEW = HERE + r"\review"
RENDER = "--render" in sys.argv
VER = "v4"
PAINT = 0x7a8a2e  # olive / mustard green

reset()
materials(["paint", "baked", "lens_front", "lens_rear"])

DARK = 0x2f2e34
IRON = 0x55565c
STEEL = 0xa9adb4
CHROME = 0xc4c8cf
MUSTARD = 0xe2b231
RED = 0xb83a30
WOOD = 0x2a8f9a  # turquoise-painted planks
WOOD2 = 0x24808a
TRIM = 0xe8643c
FLOOR = 0x8a5f3c

FZ, RZ = 1.0, -1.0  # tractor axle / trailer axle
FR, FX = 0.40, 0.47  # tractor wheel radius / track half
TRR, TX = 0.30, 0.84  # trailer wheel radius / track half
parts = []

# ------------------------------------------------------------------ tractor: gearbox, engine, tanks, grille
parts.append(rbox(-0.22, 0.22, 0.22, 0.62, FZ - 0.22, FZ + 0.20, 0.05, 2, col=IRON, name="gearbox"))
parts.append(lathe([(0.0, -0.36), (0.07, -0.36), (0.07, 0.36), (0.0, 0.36)], (0, FR, FZ), seg=12, axis="x", col=DARK, name="axle"))
# engine block (paint) with a finned grey head
parts.append(rbox(-0.26, 0.26, 0.55, 0.98, FZ + 0.02, FZ + 0.62, 0.025, 2, mat="paint", col=0xffffff, name="engine"))
parts.append(rbox(-0.266, 0.266, 0.545, 0.986, FZ + 0.318, FZ + 0.328, 0.025, 2, col=0x2a292e, name="seam"))  # panel split
for i in range(6):
    y = 0.62 + i * 0.05
    parts.append(rbox(-0.29, -0.25, y, y + 0.025, FZ + 0.12, FZ + 0.50, 0.008, 1, col=STEEL if i % 2 == 0 else 0x8c9098, name="fin"))
# fuel tank on top (paint) with chrome cap, air filter can, injector pipe
parts.append(rbox(-0.22, 0.22, 0.98, 1.20, FZ - 0.05, FZ + 0.42, 0.035, 2, mat="paint", col=0xffffff, name="tank"))
parts.append(rbox(-0.226, 0.226, 1.081, 1.089, FZ - 0.056, FZ + 0.426, 0.03, 2, col=0x2a292e, name="seam"))  # tank weld seam
for sx in (1, -1):  # tank straps
    parts.append(rbox(sx * 0.12 - 0.02, sx * 0.12 + 0.02, 0.975, 1.205, FZ + 0.06, FZ + 0.09, 0.006, col=0x3a393f, name="tank_strap", rot=(0, 0, 0)))
parts.append(lathe([(0.0, 0.0), (0.05, 0.0), (0.05, 0.03), (0.0, 0.045)], (0.08, 1.20, FZ + 0.16), seg=12, axis="y", col=CHROME, name="cap"))
parts.append(lathe([(0.0, 0.0), (0.09, 0.0), (0.095, 0.02), (0.095, 0.20), (0.08, 0.22), (0.0, 0.22)], (-0.12, 1.0, FZ + 0.52), seg=14, axis="y", col=0x6d7078, name="air_filter"))
parts.append(sweep([(0.15, 0.92, FZ + 0.55), (0.18, 1.05, FZ + 0.45), (0.12, 1.10, FZ + 0.30)], circle(0.01, 5), "baked", CHROME, "injector"))
# radiator hopper + grille at the nose
parts.append(rbox(-0.25, 0.25, 0.58, 1.12, FZ + 0.60, FZ + 0.78, 0.02, 2, mat="paint", col=0xffffff, name="hopper"))
for sx in (1, -1):  # rivet rows down the hopper sides
    for zz in (FZ + 0.625, FZ + 0.755):
        for k in range(5):
            parts.append(lathe([(0.0, 0.0), (0.011, 0.0), (0.008, sx * 0.007), (0.0, sx * 0.009)], (sx * 0.25, 0.64 + k * 0.11, zz), seg=6, axis="x", col=0x5a5c3a, name="rivet"))
parts.append(rbox(-0.20, 0.20, 0.64, 1.04, FZ + 0.775, FZ + 0.79, 0.015, col=0x26252b, name="grille"))
for i in range(6):
    y = 0.67 + i * 0.06
    parts.append(rbox(-0.19, 0.19, y, y + 0.018, FZ + 0.785, FZ + 0.80, 0.005, 1, col=0x6d7078, name="slat"))
parts.append(decal_box(-0.075, 0.075, 0.90, 1.05, FZ + 0.802, "patbadge", facing=1, name="badge"))
parts.append(lathe([(0.0, 0.0), (0.06, 0.0), (0.065, 0.02), (0.06, 0.03), (0.0, 0.035)], (0, 1.18, FZ + 0.72), seg=12, axis="y", col=CHROME, name="hopper_cap"))
# headlamp on a bracket above the nose
parts.append(sweep([(0, 1.12, FZ + 0.70), (0, 1.25, FZ + 0.78)], circle(0.015, 6), "baked", DARK, "lamp_arm"))
parts.append(lathe([(0.0, -0.09), (0.04, -0.09), (0.075, -0.04), (0.08, 0.0), (0.08, 0.01)], (0, 1.28, FZ + 0.84), seg=16, axis="z", col=CHROME, name="lamp_bucket"))
parts.append(lathe([(0.07, 0.0), (0.07, 0.012), (0.05, 0.02), (0.0, 0.024)], (0, 1.28, FZ + 0.84), seg=16, axis="z", mat="lens_front", col=0xffffff, name="lamp"))
# thin tubular push bar
parts.append(sweep([(-0.30, 0.44, FZ + 0.66), (-0.30, 0.48, FZ + 0.88), (-0.25, 0.51, FZ + 0.95), (0.25, 0.51, FZ + 0.95), (0.30, 0.48, FZ + 0.88), (0.30, 0.44, FZ + 0.66)],
                   circle(0.022, 8), "baked", DARK, "push_bar"))
for sx in (1, -1):
    parts.append(sweep([(sx * 0.16, 0.51, FZ + 0.95), (sx * 0.16, 0.62, FZ + 0.93), (sx * 0.16, 0.70, FZ + 0.80)], circle(0.016, 8), "baked", DARK, "push_up"))
# flywheel + belt pulley + guard on the right side, crank handle on the left
FW = (-0.27, 0.80, FZ + 0.30)
parts.append(lathe([(0.195, 0.0), (0.245, 0.0), (0.252, -0.02), (0.252, -0.075), (0.245, -0.095), (0.195, -0.095), (0.185, -0.05), (0.195, 0.0)],
                   FW, seg=32, axis="x", col=0x7a7e86, name="flywheel"))
parts.append(lathe([(0.0, -0.11), (0.05, -0.11), (0.07, -0.085), (0.075, -0.03), (0.075, 0.0)], FW, seg=16, axis="x", col=0x8c9098, name="fw_hub"))
parts.append(lathe([(0.0, -0.012), (0.19, -0.012)], FW, seg=16, axis="x", col=0x1f1e23, name="fw_back"))
for i in range(6):
    a = 2 * math.pi * i / 6 + 0.26
    c, s_ = math.cos(a), math.sin(a)
    parts.append(sweep([(FW[0] - 0.05, FW[1] + 0.06 * c, FW[2] + 0.06 * s_), (FW[0] - 0.045, FW[1] + 0.20 * c, FW[2] + 0.20 * s_)],
                       rsect(0.03, 0.045, 0.01, 1), "baked", 0x7a7e86, "spoke", up=(1, 0, 0)))
# bolted belt guard over pulley + belt (right side), crank handle sticking out past it
guard = fillet([(FZ + 0.46, 0.95), (FZ + 0.46, 0.66), (FZ - 0.18, 0.43), (FZ - 0.18, 0.74)], 0.11, 3)
parts.append(prism_x(guard, 0.33, 0.37, bevel=0.012, seg=1, col=MUSTARD, name="belt_guard"))
for zz, yy in ((FZ + 0.40, 0.90), (FZ + 0.40, 0.70), (FZ - 0.12, 0.50), (FZ - 0.12, 0.69), (FZ + 0.14, 0.62)):
    parts.append(lathe([(0.0, 0.0), (0.016, 0.0), (0.016, 0.01), (0.0, 0.012)], (0.37, yy, zz), seg=6, axis="x", col=0x5a4a1a, name="bolt"))
parts.append(sweep([(0.37, 0.80, FZ + 0.30), (0.45, 0.80, FZ + 0.30), (0.47, 0.70, FZ + 0.27), (0.52, 0.70, FZ + 0.27)], circle(0.013, 6), "baked", DARK, "crank"))
parts.append(sweep([(0.52, 0.70, FZ + 0.27), (0.60, 0.70, FZ + 0.27)], circle(0.02, 8), "baked", 0x6b4a2a, "crank_grip"))
# the pat-pat stack: tall exhaust with a hinged rain flapper and soot
EX = (-0.16, 1.80, FZ + 0.62)  # outlet: bent forward, flap cap on top (the puff comes out here)
parts.append(sweep([(-0.20, 0.82, FZ + 0.42), (-0.20, 1.0, FZ + 0.42), (-0.16, 1.12, FZ + 0.40), (-0.16, 1.60, FZ + 0.40),
                    (-0.16, 1.71, FZ + 0.43), (-0.16, 1.77, FZ + 0.50), (-0.16, 1.80, FZ + 0.60), (-0.16, 1.80, FZ + 0.62)],
                   circle(0.035, 10), "baked", 0x4a4a4f, "stack"))
parts.append(lathe([(0.0, 0.0), (0.042, 0.0), (0.042, 0.004), (0.0, 0.004)], (EX[0], EX[1], EX[2] - 0.003), seg=12, axis="z", col=0x141317, name="soot"))
flap = lathe([(0.0, 0.0), (0.048, 0.0), (0.048, 0.008), (0.0, 0.01)], (EX[0], EX[1], EX[2] + 0.004), seg=12, axis="z", col=0x8c9098, name="flapper")
rotate(flap, (-0.55, 0, 0), (EX[0], EX[1] + 0.045, EX[2]))
parts.append(flap)
parts.append(lathe([(0.008, -0.02), (0.008, 0.02)], (EX[0], EX[1] + 0.045, EX[2]), seg=6, axis="x", col=0x2a2a2e, name="hinge"))
for y in (1.25, 1.50):
    parts.append(lathe([(0.042, -0.012), (0.042, 0.012)], (-0.16, y, FZ + 0.40), seg=10, axis="y", col=0x2a2a2e, name="stack_band"))
parts.append(sweep([(-0.16, 1.25, FZ + 0.40), (-0.12, 1.20, FZ + 0.30), (-0.08, 1.20, FZ + 0.25)], rsect(0.04, 0.012, 0.004, 1), "baked", 0x2a2a2e, "stack_stay"))
# fenders over the drive wheels (paint)
for sx in (1, -1):
    pts = [(sx * FX, FR + 0.47 * math.sin(math.radians(a)), FZ + 0.47 * math.cos(math.radians(a))) for a in range(15, 166, 10)]
    parts.append(sweep(pts, rsect(0.012, 0.26, 0.005, 1), "paint", 0xffffff, "fender", up=(1, 0, 0)))
    parts.append(sweep([(sx * 0.24, 0.70, FZ), (sx * (FX - 0.12), 0.84, FZ)], rsect(0.04, 0.03, 0.01, 1), "baked", DARK, "fender_stay"))

# ------------------------------------------------------------------ handlebars back to the driver
GZ, GY, GX = 0.42, 1.10, 0.36  # grips
for sx in (1, -1):
    path = [(sx * 0.14, 0.70, FZ - 0.18), (sx * 0.20, 0.85, FZ - 0.35), (sx * 0.30, 1.02, 0.62), (sx * GX, GY, GZ + 0.06)]
    parts.append(sweep(path, circle(0.021, 8), "paint", 0xffffff, "bar_tube"))
    parts.append(sweep([(sx * GX, GY, GZ + 0.07), (sx * (GX + 0.01), GY, GZ - 0.08)], circle(0.026, 8), "baked", 0x2f2a28, "grip"))
    parts.append(sweep([(sx * (GX - 0.04), GY + 0.02, GZ + 0.04), (sx * (GX + 0.06), GY - 0.04, GZ - 0.03)], rsect(0.012, 0.01, 0.003, 1), "baked", STEEL, "lever"))
parts.append(sweep([(-0.24, 0.97, 0.70), (0.24, 0.97, 0.70)], circle(0.016, 6), "baked", DARK, "bar_brace"))
# tiller pivot: cross tube at the gearbox with a clamp + bolts on each arm
parts.append(lathe([(0.0, -0.22), (0.045, -0.22), (0.045, 0.22), (0.0, 0.22)], (0, 0.70, FZ - 0.18), seg=12, axis="x", col=IRON, name="pivot"))
for sx in (1, -1):
    parts.append(lathe([(0.0, 0.0), (0.06, 0.0), (0.06, sx * 0.03), (0.0, sx * 0.03)], (sx * 0.22, 0.70, FZ - 0.18), seg=10, axis="x", col=DARK, name="pivot_cap"))
    parts.append(rbox(sx * 0.14 - 0.045, sx * 0.14 + 0.045 + sx * 0.04, 0.745, 0.815, FZ - 0.31, FZ - 0.22, 0.01, col=DARK, name="clamp", rot=(-0.7, 0, 0)))
    for yy in (0.765, 0.795):
        parts.append(lathe([(0.0, 0.0), (0.012, 0.0), (0.012, sx * 0.012), (0.0, sx * 0.014)], (sx * 0.225, yy, FZ - 0.265), seg=6, axis="x", col=STEEL, name="bolt"))
# little round mirror on a stalk from the left grip, a nazar hanging off the brace, a rag on the right bar
parts.append(sweep([(GX, GY + 0.02, GZ + 0.04), (GX + 0.05, GY + 0.18, GZ + 0.08), (GX + 0.08, GY + 0.32, GZ + 0.10)], circle(0.007, 5), "baked", DARK, "mir_stalk"))
parts.append(lathe([(0.0, -0.012), (0.06, -0.012), (0.065, 0.0), (0.06, 0.008), (0.0, 0.008)], (GX + 0.08, GY + 0.37, GZ + 0.10), seg=14, axis="z", col=DARK, name="mirror"))
parts.append(lathe([(0.0, -0.0135), (0.052, -0.0135)], (GX + 0.08, GY + 0.37, GZ + 0.10), seg=14, axis="z", col=0xa9c6d8, name="mirror_glass"))
parts.append(sweep([(0.0, 0.955, 0.70), (0.0, 0.90, 0.705), (0.0, 0.86, 0.70)], circle(0.003, 3), "baked", 0xc0453a, "nazar_string"))
nz = lathe([(0.0, -0.006), (0.008, -0.006), (0.016, -0.006), (0.026, -0.006), (0.042, -0.006), (0.045, 0.0), (0.042, 0.006),
            (0.026, 0.006), (0.016, 0.006), (0.008, 0.006), (0.0, 0.006)], (0.0, 0.815, 0.70), seg=16, axis="z", col=0x1f4fa8, name="nazar")
recolor_faces(nz, lambda c, n: (0x111014 if math.hypot(c.x, c.y - 0.815) < 0.008 else 0x7ec8e8 if math.hypot(c.x, c.y - 0.815) < 0.016
                                else 0xf3efe6 if math.hypot(c.x, c.y - 0.815) < 0.026 else None) if abs(n.z) > 0.5 else None)
parts.append(nz)
parts.append(figure("rag", [capsule((-0.30, 1.03, 0.64), (-0.31, 0.93, 0.66), 0.035), capsule((-0.31, 0.93, 0.66), (-0.28, 0.86, 0.63), 0.028)], 0xc8463c, res=0.018))
decimate(parts[-1], 0.5)
parts.append(sweep([(0.30, GY - 0.02, GZ + 0.1), (0.25, 0.95, 0.75), (0.15, 0.95, FZ + 0.10)], circle(0.005, 4), "baked", 0x1a191d, "cable"))
# hitch: tractor tongue into the trailer drawbar
parts.append(sweep([(0, 0.40, FZ - 0.20), (0, 0.42, 0.50)], rsect(0.09, 0.07, 0.02, 1), "baked", DARK, "tongue"))
parts.append(lathe([(0.0, -0.06), (0.045, -0.06), (0.045, 0.06), (0.0, 0.06)], (0, 0.42, 0.52), seg=10, axis="y", col=IRON, name="pin"))

# ------------------------------------------------------------------ trailer: frame, planked bed, tailgate
BZ0, BZ1 = -1.78, 0.42  # bed z
BX = 0.72
FLR = 0.66
for sx in (1, -1):
    parts.append(rbox(sx * 0.50, sx * 0.58, 0.50, FLR - 0.02, BZ0, BZ1, 0.012, col=DARK, name="frame"))
parts.append(sweep([(0, 0.42, 0.52), (0, 0.50, BZ1 - 0.05), (0, 0.55, BZ1 - 0.35)], rsect(0.08, 0.07, 0.02, 1), "baked", DARK, "drawbar"))
for sx in (1, -1):
    parts.append(sweep([(0, 0.44, 0.55), (sx * 0.54, 0.54, BZ1 - 0.10)], rsect(0.05, 0.05, 0.012, 1), "baked", DARK, "a_frame"))
parts.append(lathe([(0.0, -TX), (0.05, -TX), (0.05, TX), (0.0, TX)], (0, TRR, RZ), seg=12, axis="x", col=DARK, name="t_axle"))
for sx in (1, -1):  # leaf springs
    parts.append(rbox(sx * 0.50, sx * 0.60, TRR + 0.02, 0.50, RZ - 0.35, RZ + 0.35, 0.02, col=0x3a393f, name="leaf"))
# floor planks
for i in range(8):
    x0 = -BX + i * (2 * BX / 8)
    parts.append(rbox(x0 + 0.006, x0 + 2 * BX / 8 - 0.006, FLR - 0.03, FLR, BZ0 + 0.01, BZ1 - 0.01, 0.006, 1, col=FLOOR if i % 2 else 0x7d5536, name="floor"))
# side boards (two planks + coral top rail), stake pockets
for sx in (1, -1):
    for k, (y0, y1) in enumerate(((FLR, FLR + 0.15), (FLR + 0.16, FLR + 0.31))):
        parts.append(rbox(sx * BX, sx * (BX + 0.03), y0, y1, BZ0, BZ1, 0.012, col=WOOD if k == 0 else WOOD2, name="board"))
    parts.append(rbox(sx * (BX - 0.005), sx * (BX + 0.04), FLR + 0.31, FLR + 0.36, BZ0, BZ1, 0.015, col=TRIM, name="rail"))
    for zz in (BZ1 - 0.05, -0.55, BZ0 + 0.05):
        parts.append(rbox(sx * (BX + 0.03), sx * (BX + 0.055), FLR - 0.05, FLR + 0.36, zz - 0.035, zz + 0.035, 0.008, 1, col=DARK, name="stake"))
# front board (behind the seat) and the drop tailgate with chains
for zz, nm in ((BZ1, "front_board"), (BZ0, "tailgate")):
    sg = 1 if zz > 0 else -1
    for k, (y0, y1) in enumerate(((FLR, FLR + 0.15), (FLR + 0.16, FLR + 0.31))):
        parts.append(rbox(-BX - 0.03, BX + 0.03, y0, y1, zz - 0.015 + sg * 0.0, zz + 0.015, 0.012, col=WOOD if k == 0 else WOOD2, name=nm))
    parts.append(rbox(-BX - 0.04, BX + 0.04, FLR + 0.31, FLR + 0.36, zz - 0.02, zz + 0.02, 0.015, col=TRIM, name="rail"))
for sx in (1, -1):
    parts.append(sweep([(sx * (BX + 0.04), FLR + 0.34, BZ0 + 0.08), (sx * (BX + 0.05), FLR + 0.22, BZ0 - 0.01), (sx * (BX + 0.04), FLR + 0.30, BZ0 - 0.03)], circle(0.008, 4), "baked", IRON, "chain"))
    # small round tail lamps + amber + reflector
    parts.append(lathe([(0.0, 0.0), (0.045, 0.0), (0.045, 0.02), (0.0, 0.025)], (sx * 0.55, 0.56, BZ0 - 0.02), seg=12, axis="z", mat="lens_rear", col=0xffffff, name="tl"))
    rotate(parts[-1], (0, math.pi, 0), (sx * 0.55, 0.56, BZ0 - 0.02))
    parts.append(lathe([(0.0, 0.0), (0.03, 0.0), (0.03, 0.02), (0.0, 0.024)], (sx * 0.42, 0.56, BZ0 - 0.02), seg=10, axis="z", col=0xf2a13a, name="ind"))
    rotate(parts[-1], (0, math.pi, 0), (sx * 0.42, 0.56, BZ0 - 0.02))
    parts.append(rbox(sx * 0.36, sx * 0.62, 0.52, 0.60, BZ0 - 0.015, BZ0 + 0.02, 0.01, col=DARK, name="lamp_bar"))
parts.append(decal_box(-0.17, 0.17, FLR + 0.02, FLR + 0.30, BZ0 - 0.016, "slow", facing=-1, name="slow_sign"))
parts.append(rbox(-0.62, -0.30, FLR + 0.03, FLR + 0.105, BZ0 - 0.022, BZ0 - 0.016, 0.004, col=0x2a292e, name="plate_frame"))
parts.append(decal_box(-0.615, -0.305, FLR + 0.035, FLR + 0.10, BZ0 - 0.023, "plate", facing=-1, name="plate"))
parts.append(decal_box(0.30, 0.62, FLR + 0.035, FLR + 0.105, BZ0 - 0.017, "sticker", facing=-1, name="sticker"))
# trailer mudguards
for sx in (1, -1):
    pts = [(sx * TX, TRR + 0.36 * math.sin(math.radians(a)), RZ + 0.36 * math.cos(math.radians(a))) for a in range(20, 161, 14)]
    parts.append(sweep(pts, rsect(0.01, 0.20, 0.004, 1), "baked", DARK, "guard", up=(1, 0, 0)))

# ------------------------------------------------------------------ spring seat, toolbox, load
SZ = 0.12
parts.append(sweep([(0, FLR, SZ - 0.05), (0, 0.80, SZ - 0.02), (0, 0.90, SZ)], rsect(0.05, 0.03, 0.01, 1), "baked", DARK, "seat_post"))
parts.append(lathe([(0.0, 0.0), (0.035, 0.0)] + [(0.035 if k % 2 else 0.028, 0.012 * k) for k in range(1, 9)] + [(0.0, 0.10)], (0, 0.80, SZ - 0.02), seg=8, axis="y", col=STEEL, name="spring"))
pan = lathe([(0.0, 0.0), (0.20, 0.0), (0.23, 0.04), (0.24, 0.07), (0.0, 0.03)], (0, 0.90, SZ - 0.04), seg=18, axis="y", col=0x5f6066, name="pan_seat")
parts.append(pan)
parts.append(rbox(-0.20, 0.20, 0.97, 1.16, SZ - 0.24, SZ - 0.18, 0.04, 2, col=0x5f6066, name="seat_back", rot=(-0.2, 0, 0)))
parts.append(rbox(0.36, 0.68, FLR, FLR + 0.20, BZ1 - 0.30, BZ1 - 0.04, 0.02, col=RED, name="toolbox"))
parts.append(rbox(0.35, 0.69, FLR + 0.20, FLR + 0.23, BZ1 - 0.31, BZ1 - 0.03, 0.01, col=0x8a2a24, name="toolbox_lid"))
# load: packed and messy. The middle crate's lid is the socket_roof spot (a courier box sits on top of the mess).
CR = (-0.32, 0.30, -0.78, -0.12)  # crate x0, x1, z0, z1
CT = FLR + 0.40
parts.append(rbox(CR[0], CR[1], FLR, CT, CR[2], CR[3], 0.012, col=0xb98a52, name="crate"))
for yy in (FLR + 0.13, FLR + 0.27):  # slat gaps
    parts.append(rbox(CR[0] - 0.004, CR[1] + 0.004, yy, yy + 0.012, CR[2] - 0.004, CR[3] + 0.004, 0.0, col=0x6b4a2a, name="crate_gap"))
for k in range(4):
    z = CR[2] + 0.02 + k * (CR[3] - CR[2] - 0.04) / 3
    parts.append(rbox(CR[0] - 0.006, CR[1] + 0.006, CT - 0.02, CT + 0.004, z - 0.03, z + 0.03, 0.004, col=0xa27646, name="crate_slat"))
# gas canister (tüp) leaning on the front-right, chained to the stake
tup = lathe([(0.0, 0.0), (0.125, 0.0), (0.135, 0.03), (0.135, 0.38), (0.10, 0.46), (0.03, 0.48), (0.03, 0.54), (0.0, 0.54)], (0.48, FLR, 0.10), seg=16, axis="y", col=0x2f6fb5, name="tup")
recolor_faces(tup, lambda c, n: 0xe0674a if c.y > FLR + 0.44 else None)
rotate(tup, (0.12, 0, -0.16), (0.48, FLR, 0.10))
parts.append(tup)
parts.append(lathe([(0.055, -0.02), (0.06, 0.0), (0.06, 0.05), (0.055, 0.07)], (0.48 + 0.09, FLR + 0.53, 0.10 + 0.06), seg=10, axis="y", col=0xc0453a, name="tup_guard"))
# cartons stacked at the back left, the top one slid over and tipping off the side
parts.append(rbox(-0.68, -0.30, FLR, FLR + 0.34, BZ0 + 0.04, BZ0 + 0.46, 0.02, col=0xc9a06a, name="carton"))
parts.append(decal_side(-0.30 + 0.002, BZ0 + 0.09, BZ0 + 0.41, FLR + 0.09, FLR + 0.26, "logo", name="carton_logo"))
parts.append(rbox(-0.80, -0.40, FLR + 0.34, FLR + 0.62, BZ0 + 0.08, BZ0 + 0.42, 0.02, col=0xd2b07a, name="carton2", rot=(0.05, 0.25, -0.32)))
parts.append(rbox(-0.62, -0.36, FLR + 0.34, FLR + 0.52, BZ0 + 0.48, BZ0 + 0.80, 0.015, col=0xbf9460, name="carton3", rot=(0, -0.3, 0.06)))
# rolled kilim lying across the back, propped on the cartons at a slant
rug = lathe([(0.0, -0.72), (0.10, -0.72), (0.11, -0.70), (0.11, 0.70), (0.10, 0.72), (0.0, 0.72)], (0.02, FLR + 0.50, BZ0 + 0.62), seg=12, axis="x", col=0x8e3a3a, name="rug")
bisect(rug, [((x, 0, 0), (1, 0, 0)) for x in (-0.5, -0.42, -0.2, -0.1, 0.12, 0.2, 0.42, 0.5)])
recolor_faces(rug, lambda c, n: 0xd9a23a if 0.42 < abs(c.x - 0.02) < 0.5 else 0x2c3a5c if 0.1 < abs(c.x - 0.02) < 0.2 else (0xe8d8b4 if abs(c.x - 0.02) > 0.69 else None))
rotate(rug, (0.0, 0.35, -0.22), (0.02, FLR + 0.50, BZ0 + 0.62))
parts.append(rug)
# upturned wooden chair on the sacks: legs sticking up above the boards
CHX, CHZ, CHY = 0.40, BZ0 + 0.50, FLR + 0.42
parts.append(rbox(CHX - 0.20, CHX + 0.20, CHY, CHY + 0.035, CHZ - 0.20, CHZ + 0.20, 0.008, col=0x9a6a3c, name="chair_seat", rot=(0.18, 0.0, 0.12)))
for lx, lz in ((-0.17, -0.17), (0.17, -0.17), (-0.17, 0.17), (0.17, 0.17)):
    parts.append(sweep([(CHX + lx, CHY + 0.03, CHZ + lz), (CHX + lx * 1.12 + 0.03, CHY + 0.46, CHZ + lz * 1.12 - 0.06)], circle(0.018, 6), "baked", 0x8a5c32, "chair_leg"))
parts.append(rbox(CHX - 0.19, CHX + 0.19, CHY - 0.40, CHY + 0.02, CHZ - 0.21, CHZ - 0.18, 0.008, col=0x9a6a3c, name="chair_back", rot=(0.25, 0.0, 0.12)))
parts.append(figure("sacks", [
    ("ellipsoid", (0.40, FLR + 0.17, BZ0 + 0.32), 0.30, (0.95, 0.65, 1.25), 2.0),
    ("ellipsoid", (0.30, FLR + 0.15, BZ0 + 0.80), 0.24, (0.95, 0.65, 1.2), 2.0),
], 0xd8c9a2, res=0.04))
decimate(parts[-1], 0.6)
for k, (x, z) in enumerate(((0.45, -0.55), (0.52, -0.95), (-0.52, -0.40))):  # watermelons tucked in the gaps
    parts.append(figure(f"melon{k}", [("ellipsoid", (x, FLR + 0.13, z), 0.17, (1.0, 0.85, 1.2), 2.0)], 0x3f7a35, res=0.03))
    bisect(parts[-1], [((x + d, 0, 0), (1, 0, 0)) for d in (-0.06, -0.02, 0.02, 0.06)])
    recolor_faces(parts[-1], lambda c, n, x=x: 0x9cc47a if int((c.x - x + 0.1) / 0.04) % 2 == 0 else None)
    decimate(parts[-1], 0.6)
# ratchet strap over the rug and cartons
parts.append(sweep([(-BX, FLR + 0.36, BZ0 + 0.55), (-0.45, FLR + 0.70, BZ0 + 0.58), (0.1, FLR + 0.66, BZ0 + 0.62), (0.5, FLR + 0.58, BZ0 + 0.62), (BX, FLR + 0.36, BZ0 + 0.6)],
                   rsect(0.006, 0.04, 0.002, 1), "baked", 0xd9b13a, "strap", up=(0, 0, 1)))

# ------------------------------------------------------------------ the amca: flat cap, vest over a shirt, legs on the footrest
D = driver(0.0, SZ - 0.06, yo=0.03, hz=GZ, jacket=0x7a5a3a, hair=0x9a958e, collar=0xe8e2d2, hx=GX - 0.02)
parts += D
parts.append(figure("drv_kasket", [
    ("ellipsoid", (0.0, 1.47, SZ - 0.04), 0.15, (1.0, 0.45, 1.05), 2.0),
    ("ellipsoid", (0.0, 1.45, SZ + 0.07), 0.09, (1.0, 0.22, 0.9), 2.0),
], 0x5e564d, res=0.016))
decimate(parts[-1], 0.5)
Lg = []
for sx in (1, -1):
    Lg.append(capsule((sx * 0.10, 0.98, SZ - 0.06), (sx * 0.17, 0.98, SZ + 0.30), 0.085))
    Lg.append(capsule((sx * 0.17, 0.98, SZ + 0.30), (sx * 0.18, 0.62, SZ + 0.38), 0.07))
parts.append(figure("drv_trousers", Lg, 0x4a4a52, res=0.032))
decimate(parts[-1], 0.5)
Sh = []
for sx in (1, -1):
    Sh.append(("ellipsoid", (sx * 0.18, 0.56, SZ + 0.43), 0.08, (0.8, 0.7, 1.4), 2.0))
parts.append(figure("drv_shoes", Sh, 0x2a2422, res=0.02))
parts.append(rbox(-0.30, 0.30, 0.48, 0.52, SZ + 0.30, SZ + 0.52, 0.01, col=IRON, name="footrest"))

# ------------------------------------------------------------------ wheels
def tractor_wheel():
    W = 0.22
    h = W / 2
    R = FR - 0.03
    ps = [tyre(R, W, 36, r_in=0.62)]
    for i in range(24):  # chevron lugs: small, rounded, many
        a = 2 * math.pi * i / 24
        for sgn in (1, -1):
            lug = rbox(sgn * 0.004, sgn * (h * 0.9), R - 0.012, R + 0.015, -0.013, 0.013, 0.007, col=0x2e2d33, name="lug")
            rotate(lug, (0, sgn * 0.55, 0), (sgn * h / 2, R, 0))
            rotate(lug, (a + (0.16 if sgn > 0 else 0.0), 0, 0), (0, 0, 0))
            ps.append(lug)
    r0 = R * 0.62
    rim = lathe([(r0, h), (r0 * 0.95, h * 0.8), (r0 * 0.5, h * 0.7), (r0 * 0.3, h * 0.95), (0.0, h * 1.05)], (0, 0, 0), seg=24, axis="x", col=MUSTARD, name="rim", caps=False)
    recolor_faces(rim, lambda c, n: 0x8a6a1c if math.hypot(c.y, c.z) < r0 * 0.32 else None)
    ps.append(rim)
    for i in range(6):
        a = 2 * math.pi * i / 6
        ps.append(lathe([(0.0, 0.0), (0.014, 0.0), (0.014, 0.018), (0.0, 0.022)], (h * 0.95, r0 * 0.4 * math.cos(a), r0 * 0.4 * math.sin(a)), seg=6, axis="x", col=0x5a4a1a, name="nut"))
    ps.append(lathe([(0.0, -h * 0.9), (r0, -h * 0.9)], (0, 0, 0), seg=16, axis="x", col=0x1a191d, name="rim_back"))
    return ps


wheels = place_wheels([("wheel_FL", (FX, FR, FZ)), ("wheel_FR", (-FX, FR, FZ))], tractor_wheel)
wheels += place_wheels([("wheel_RL", (TX, TRR, RZ)), ("wheel_RR", (-TX, TRR, RZ))], lambda: steel_wheel(TRR, 0.16, 28, 0xc0453a))

body_ob = assemble("body", parts)
meshes = [body_ob] + wheels
bake_colors(meshes, height=1.9, dust=(0.7, 0xb89f7c, 0.36), splash=[(sx * FX, FR, FZ, 0.8) for sx in (1, -1)] + [(sx * TX, TRR, RZ, 0.6) for sx in (1, -1)])
sockets = [
    empty("socket_mirror", (0.0, GY + 0.02, 0.62)),  # handlebar brace: charms hang here
    empty("socket_rear", (0.0, FLR + 0.20, BZ0 - 0.03)),  # tailgate, faces -Z
    empty("socket_roof", (0.0, CT + 0.005, -0.45)),  # crate lid in the middle of the load (courier box sits on it)
    empty("fx_exhaust", EX),  # stack outlet, for the pat-pat smoke puffs
    empty("socket_horn", (0.0, 0.62, FZ + 1.0)),
]
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
export_glb(OUT_GLB, meshes + sockets)
print("PATPAT_TRIS", tri_count(meshes), {o.name: tri_count([o]) for o in meshes})
print("PARTS", sorted(vkit.TRI_LOG.items(), key=lambda kv: -kv[1])[:40])

if RENDER:
    preview_materials(PAINT)
    co = stage()
    views = {
        "chase": ((0.0, 2.9, -6.2), (0.0, 0.7, 2.0), 30),
        "rear34": ((3.6, 2.3, -5.0), (0.0, 0.8, -0.2), 42),
        "front34": ((-4.0, 1.9, 4.6), (0.0, 0.8, 0.2), 42),
        "side": ((7.6, 1.2, 0.0), (0.0, 0.85, 0.0), 45),
    }
    only = [a for a in sys.argv if a.startswith("--only=")]
    for v, (eye, tgt, lens) in views.items():
        if only and v not in only[0][7:].split(","):
            continue
        shoot(co, f"{REVIEW}\\patpat_{v}_{VER}.png", eye, tgt, lens)

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
