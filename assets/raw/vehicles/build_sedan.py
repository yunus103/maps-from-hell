# Builds the starter sedan (90s Turkish family-sedan vibe, no brand marks) -> public/models/vehicles/sedan.glb.
# Run: blender -b --factory-startup --python assets/raw/vehicles/build_sedan.py [-- --render]
# Game coords (x = driver/left, y = up, z = forward); see vkit.py. Contract: scratchpad contracts.md "Vehicle GLB".
import bpy, bmesh, math, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib, vkit  # noqa: E402
importlib.reload(vkit)
from vkit import *  # noqa: E402,F403

OUT_GLB = ROOT + r"\public\models\vehicles\sedan.glb"
OUT_BLEND = HERE + r"\sedan.blend"
REVIEW = HERE + r"\review"
RENDER = "--render" in sys.argv
VER = "v4"

reset()
materials(["paint", "baked", "glass", "lens_front", "lens_rear", "passenger_clothes"])

# palette
TUB = 0x24212a
RUBBER = 0x3d3c42
TRIM = 0x45444b
CHROME = 0xc4c8cf
SEAM = 0x3a3846
INTERIOR = 0x5b4636
SEAT = 0x8a6a52
DASH = 0x3d3430
AMBER = 0xf2a13a
WHITE = 0xf1ece2
PLATE_BLUE = 0x2f62a0

WX, WY, WZ, WR = 0.785, 0.38, 1.452, 0.38  # wheel hub (matches src/carModel.ts WHEEL_LAYOUT minus the inset)
BELT = 0.975
ROOF = 1.495

# ------------------------------------------------------------------ body shell (lofted rounded sections)
BODY_KEYS = [  # z, half width, bottom, top, top radius, bottom radius, crown
    (2.168, 0.80, 0.42, 0.865, 0.03, 0.03, 0.0),
    (2.160, 0.865, 0.36, 0.89, 0.06, 0.05, 0.008),
    (2.135, 0.893, 0.322, 0.903, 0.08, 0.06, 0.014),
    (2.070, 0.905, 0.302, 0.913, 0.09, 0.065, 0.02),
    (1.600, 0.912, 0.295, 0.935, 0.095, 0.065, 0.026),
    (0.950, 0.916, 0.29, 0.962, 0.095, 0.065, 0.026),
    (0.780, 0.917, 0.29, BELT, 0.095, 0.065, 0.02),
    (-1.300, 0.917, 0.29, BELT, 0.095, 0.065, 0.02),
    (-1.460, 0.914, 0.29, 0.968, 0.095, 0.065, 0.02),
    (-2.000, 0.906, 0.30, 0.948, 0.09, 0.065, 0.02),
    (-2.080, 0.898, 0.312, 0.938, 0.085, 0.06, 0.018),
    (-2.135, 0.882, 0.335, 0.918, 0.07, 0.055, 0.012),
    (-2.160, 0.855, 0.37, 0.893, 0.05, 0.045, 0.006),
    (-2.168, 0.80, 0.42, 0.868, 0.03, 0.03, 0.0),
]
DOOR_Z = (0.865, -0.29, -0.985)


def body_ring(z):
    w, yb, yt, rt, rb, cr = lerp_keys(BODY_KEYS, z)
    return rrect_ring(w, yb, yt, rt, rb, crown=cr, bulge=0.010, n_corner=4, n_top=4, n_side=4, n_bot=2)


st = [2.168, 2.162, 2.148, 2.12, 2.075, 1.99]
z = 1.88
while z > -1.9:
    st.append(round(z, 3))
    z -= 0.21
st += list(DOOR_Z) + [-1.99, -2.075, -2.12, -2.148, -2.162, -2.168]
st = sorted(set(st), reverse=True)
body = part_from(loft(st, body_ring), "paint", 0xffffff, "body")

# Wheel arches: cut from the side, the cut faces become the dark wheel tubs.
cut = bmesh.new()
for sx in (1, -1):
    for zc in (WZ, -WZ):
        x0, x1 = (0.52, 1.3) if sx > 0 else (-1.3, -0.52)
        prof = [(x0, 0)] + [(x1, 0)]
        ring = []
        tmp = lathe([(0.44, x0), (0.44, x1)], (0, 0.395, zc), seg=56, axis="x", mat="baked", col=TUB, name="arch")
        drop_obj = tmp
        cut.from_mesh(tmp.data)
        drop(tmp)
cutter = part_from(cut, "baked", TUB, "arch_cut", sharp=60)
boolean(body, cutter)
weighted_normals(body)

# Interior "floor" seen through the windows: the body top inside the cabin goes dark.
recolor_faces(body, lambda c, n: INTERIOR if (c.y > BELT - 0.02 and -1.32 < c.z < 0.80 and abs(c.x) < 0.80 and n.y > 0.7) else None)
# Underside dark.
recolor_faces(body, lambda c, n: TUB if (n.y < -0.6) else None)

parts = [body]

# arch flares: one clean rounded lip per arch (shared helper)
for sx in (1, -1):
    for zc in (WZ, -WZ):
        parts.append(arch_flare(body, sx, zc, 0.395, 0.44, w=0.05, h=0.022, a0=-16, a1=196, ymin=0.31, step=8))

# ------------------------------------------------------------------ greenhouse (shell with cut windows)
WS0, WS1 = 0.90, 0.12  # windshield base / top z
RG0, RG1 = -1.34, -0.95  # rear glass base / top z


def gh_top(z):
    if z > WS1:
        t = max(0.0, (WS0 - z) / (WS0 - WS1))
        return BELT + (ROOF - BELT) * (t ** 0.92)
    if z < RG1:
        t = max(0.0, (z - RG0) / (RG1 - RG0))
        return BELT + (ROOF - BELT) * (t ** 0.9)
    return ROOF + 0.008 * math.sin(math.pi * (WS1 - z) / (WS1 - RG1))


GH_W, GH_TUCK = 0.862, 0.19


def gh_ring(z, inset=0.0):
    yt = max(gh_top(z), 0.94 + 0.03)
    r = rrect_ring(GH_W - inset, 0.94, yt - inset, 0.105, 0.01, crown=0.03, tuck=GH_TUCK * (yt - 0.94) / (ROOF - 0.94),
                   n_corner=3, n_top=4, n_side=3, n_bot=1)
    return r


gst = []
z = WS0 + 0.012
while z > RG0 - 0.02:
    gst.append(round(z, 4))
    z -= 0.12 if (z > WS1 + 0.05 or z < RG1 - 0.05) else 0.27
gst.append(RG0 - 0.012)
gh = part_from(loft(gst, gh_ring), "paint", 0xffffff, "greenhouse")
glass = part_from(loft(gst, gh_ring), "glass", 0xffffff, "glass_tmp")
mod(gh, "SOLIDIFY", thickness=0.032, offset=-1, use_even_offset=True)
apply_mods(gh)
# glass sits inside the shell wall: visible only through the openings
bm = bmesh.new()
bm.from_mesh(glass.data)
bm.normal_update()
for v in bm.verts:
    v.co -= v.normal * 0.013
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.5 or G(f.calc_center_median()).y < BELT + 0.02
                           or (G(f.calc_center_median()).y > ROOF - 0.03 and f.normal.z > 0.9)], context="FACES")
bm.to_mesh(glass.data)
bm.free()


def gh_x(y):
    # half width of the greenhouse outer wall at height y
    t = (y - 0.94) / (ROOF - 0.94)
    return GH_W * (1 - GH_TUCK * t)


# windshield + rear glass cutters (trapezoids following the tumblehome)
def trap(y0, y1, m):
    return fillet([(gh_x(y0) - m, y0), (gh_x(y1) - m * 1.25, y1), (-gh_x(y1) + m * 1.25, y1), (-gh_x(y0) + m, y0)], 0.06, 4)


boolean(gh, prism_z(trap(1.025, 1.43, 0.075), 0.16, 0.95, mat="baked", col=RUBBER, name="cut_ws"))
boolean(gh, prism_z(trap(1.03, 1.415, 0.08), -1.40, -0.98, mat="baked", col=RUBBER, name="cut_rg"))


def ws_y(z):
    return gh_top(z)


front_win = [(0.672, 1.03), (-0.245, 1.03), (-0.245, 1.37), (0.16, 1.37)]
rear_win = [(-0.335, 1.03), (-1.005, 1.03), (-0.85, 1.37), (-0.335, 1.37)]
for i, win in enumerate((front_win, rear_win)):
    boolean(gh, prism_x(fillet(win, 0.05, 4), -1.3, 1.3, mat="baked", col=RUBBER, name=f"cut_side{i}"))
weighted_normals(gh)
parts += [gh, glass]

# chrome belt trim under the side windows
for sx in (1, -1):
    pts = [(sx * 1.0, BELT + 0.012, z) for z in [0.74 - i * 0.174 for i in range(11)]]
    parts.append(surface_strip(gh, pts, (-sx, 0, 0), 0.022, 0.012, CHROME, "belt_trim"))

# black rubber window surrounds
for sx in (1, -1):
    for win in (front_win, rear_win):
        loop = fillet(win, 0.05, 2)
        loop = loop + loop[:1]
        parts.append(surface_strip(gh, [(sx * 1.3, y, z) for z, y in loop], (-sx, 0, 0), 0.03, 0.01, RUBBER, "win_frame", r=0))
for zc, cast, (y0, y1, m) in ((2.5, (0, 0, -1), (1.025, 1.43, 0.075)), (-2.6, (0, 0, 1), (1.03, 1.415, 0.08))):
    loop = trap(y0, y1, m)
    loop = loop + loop[:1]
    parts.append(surface_strip(gh, [(x, y, zc) for x, y in loop], cast, 0.034, 0.01, RUBBER, "win_frame", r=0))

# ------------------------------------------------------------------ panel seams, handles, strips
seam_parts = []
for sx in (1, -1):
    for zz in DOOR_Z:
        pts = [(sx * 1.2, y, zz) for y in (0.37, 0.5, 0.62, 0.74, 0.86, 0.95)]
        seam_parts.append(surface_strip(body, pts, (-sx, 0, 0), 0.010, 0.006, SEAM, "seam"))
    # door bottom
    pts = [(sx * 1.2, 0.375, zz) for zz in (0.86, 0.4, 0.0, -0.4, -0.8, -0.98)]
    seam_parts.append(surface_strip(body, pts, (-sx, 0, 0), 0.010, 0.006, SEAM, "seam"))
    # handles
    for hz in (-0.20, -0.90):
        parts.append(rbox(sx * 0.905, sx * 0.935, 0.835, 0.865, hz - 0.075, hz + 0.075, 0.012, 2, col=CHROME, name="handle"))
    # amber side repeater on the front fender
    parts.append(rbox(sx * 0.905, sx * 0.925, 0.80, 0.835, 1.76, 1.84, 0.008, col=AMBER, name="repeater"))
    # shoulder crease catching the light
    pts = [(sx * 1.2, 0.80, zz) for zz in [2.06 - i * 0.208 for i in range(21)]]
    parts.append(surface_strip(body, [p for p in pts if abs(abs(p[2]) - WZ) > 0.47], (-sx, 0, 0), 0.03, 0.007, 0xffffff, "crease", mat="paint", r=0))
    # rubbing strip
    pts = [(sx * 1.2, 0.60, zz) for zz in [0.94 - i * 0.188 for i in range(11)]]
    parts.append(surface_strip(body, pts, (-sx, 0, 0), 0.055, 0.022, RUBBER, "rub"))
# hood + trunk seams
hood = [(x, 1.2, 0.84) for x in [0.80 - i * 0.2 for i in range(9)]]
seam_parts.append(surface_strip(body, hood, (0, -1, 0), 0.010, 0.006, SEAM, "seam"))
for sx in (1, -1):
    seam_parts.append(surface_strip(body, [(sx * 0.80, 1.2, z) for z in (0.84, 1.3, 1.8, 2.12)], (0, -1, 0), 0.010, 0.006, SEAM, "seam"))
    seam_parts.append(surface_strip(body, [(sx * 0.80, 1.2, z) for z in (-1.43, -1.8, -2.12)], (0, -1, 0), 0.010, 0.006, SEAM, "seam"))
seam_parts.append(surface_strip(body, [(x, 1.2, -1.43) for x in [0.80 - i * 0.2 for i in range(9)]], (0, -1, 0), 0.010, 0.006, SEAM, "seam"))
# trunk lid rear edge: across the rear face just above the tail lights
seam_parts.append(surface_strip(body, [(x, 0.865, -2.6) for x in [0.80 - i * 0.2 for i in range(9)]], (0, 0, 1), 0.010, 0.006, SEAM, "seam"))
parts += seam_parts

# fuel cap (passenger side rear fender)
parts.append(lathe([(0.0, 0.0), (0.055, 0.0), (0.055, 0.008), (0.0, 0.012)], (-0.915, 0.80, -1.78), seg=16, axis="x", col=0x9aa0a8, name="fuel"))
rotate(parts[-1], (0, math.pi, 0), (-0.915, 0.80, -1.78))

# ------------------------------------------------------------------ front end
FZ = 2.166
for sx in (1, -1):
    # headlamp: chrome bezel, two lenses
    parts.append(rbox(sx * 0.40, sx * 0.815, 0.655, 0.845, FZ - 0.03, FZ + 0.018, 0.012, 2, col=CHROME, name="hl_bezel"))
    parts.append(rbox(sx * 0.425, sx * 0.62, 0.675, 0.825, FZ, FZ + 0.026, 0.014, 2, mat="lens_front", col=WHITE, name="hl"))
    parts.append(rbox(sx * 0.635, sx * 0.79, 0.675, 0.825, FZ, FZ + 0.026, 0.014, 2, mat="lens_front", col=WHITE, name="hl"))
    # amber corner indicator wrapping onto the side
    parts.append(rbox(sx * 0.60, sx * 0.84, 0.575, 0.64, FZ - 0.02, FZ + 0.016, 0.012, 2, col=AMBER, name="ind"))
# grille: dark recess with chrome slats
parts.append(rbox(-0.385, 0.385, 0.655, 0.845, FZ - 0.02, FZ + 0.004, 0.012, 2, col=0x1f1e23, name="grille"))
for i in range(5):
    y = 0.675 + i * 0.037
    parts.append(rbox(-0.37, 0.37, y, y + 0.014, FZ - 0.01, FZ + 0.012, 0.005, 1, col=0x9da2aa, name="slat"))
parts.append(rbox(-0.012, 0.012, 0.66, 0.84, FZ - 0.01, FZ + 0.014, 0.004, 1, col=0x9da2aa, name="slat_v"))
# lower intake
parts.append(rbox(-0.55, 0.55, 0.43, 0.50, FZ - 0.03, FZ + 0.002, 0.015, 2, col=0x1f1e23, name="intake"))


def bumper_path(zf, sgn):
    pts = []
    for i in range(15):
        x = -0.95 + 1.9 * i / 14
        u = abs(x) / 0.95
        pts.append((x, 0.49, zf - sgn * (0.30 * max(0.0, (u - 0.80) / 0.20) ** 2)))
    pts = [(-0.965, 0.49, zf - sgn * 0.42)] + pts + [(0.965, 0.49, zf - sgn * 0.42)]
    return pts if sgn > 0 else pts[::-1]  # sweep normal (+u) must point outward


for zf, sgn in ((2.255, 1), (-2.255, -1)):
    bp = bumper(bumper_path(zf, sgn), 0.20, 0.15, col=0x5e5d66, insert=0x2c2b31, cap=0x6e6d76, ins_h=0.05)
    if sgn < 0:  # parking dent in the rear bumper, right corner
        for ob in bp:
            for v in ob.data.vertices:
                g = G(v.co)
                k = min(1.0, max(0.0, (g.x - 0.45) / 0.5)) ** 1.5
                v.co = P(g.x, g.y - 0.025 * k, g.z + 0.045 * k)
    parts += bp
    # rubber top strip
    pts = [(x, 0.588, zf + sgn * 0.02 - sgn * (0.30 * max(0.0, (abs(x) / 0.95 - 0.8) / 0.2) ** 2)) for x in [-0.9 + 1.8 * i / 10 for i in range(11)]]
    parts.append(sweep(pts, rsect(0.10, 0.012, 0.005, 1), "baked", 0x3a3940, "bstrip", up=(0, 1, 0)))
# blank plates (no characters)
for z, sgn in ((2.335, 1), (-2.335, -1)):
    parts.append(rbox(-0.27, 0.27, 0.435, 0.555, z - 0.012, z + 0.012, 0.006, 1, col=0x2a292e, name="plate_frame"))
    parts.append(decal_box(-0.26, 0.26, 0.443, 0.547, z + sgn * 0.0135, "plate", facing=sgn, name="plate"))
# cowl + wipers
parts.append(rbox(-0.80, 0.80, BELT - 0.01, BELT + 0.02, 0.80, 0.93, 0.012, 2, col=0x2c2b31, name="cowl"))
for x0 in (-0.62, 0.06):
    a = (x0, BELT + 0.03, 0.88)
    b = (x0 + 0.55, BELT + 0.045, 0.80)
    parts.append(sweep([a, b], rsect(0.022, 0.012, 0.005, 1), "baked", 0x1f1e23, "wiper"))
# tow hook
parts.append(lathe([(0.0, 0), (0.025, 0), (0.025, 0.10), (0.0, 0.10)], (0.5, 0.36, 2.24), seg=10, axis="z", col=0x2a2a2e, name="hook"))

# antenna (passenger side front fender)
parts.append(lathe([(0.018, 0.0), (0.018, 0.03), (0.0, 0.04)], (-0.80, 0.93, 1.85), seg=10, axis="y", col=0x2a2a2e, name="ant_base"))
parts.append(sweep([(-0.80, 0.95, 1.85), (-0.81, 1.35, 1.80), (-0.83, 1.72, 1.70)], circle(0.0055, 5), "baked", 0x26252a, "antenna"))

# door mirrors
for sx in (1, -1):
    parts.append(sweep([(sx * 0.86, 1.0, 0.70), (sx * 0.95, 1.06, 0.66)], rsect(0.04, 0.03, 0.01, 1), "baked", 0x2b2a30, "mir_stalk"))
    parts.append(rbox(sx * 0.93, sx * 1.04, 1.03, 1.12, 0.60, 0.68, 0.03, 3, col=0x2b2a30, name="mirror"))
    parts.append(rbox(sx * 0.94, sx * 1.03, 1.04, 1.11, 0.595, 0.60, 0.006, 1, col=0xa9c6d8, name="mirror_glass"))

# ------------------------------------------------------------------ rear end
RZ = -2.166
for sx in (1, -1):
    parts.append(rbox(sx * 0.33, sx * 0.865, 0.635, 0.86, RZ - 0.018, RZ + 0.03, 0.012, 2, col=0x2a292e, name="tl_bezel"))
    parts.append(rbox(sx * 0.585, sx * 0.85, 0.65, 0.845, RZ - 0.026, RZ, 0.014, 2, mat="lens_rear", col=WHITE, name="tl_red"))
    parts.append(rbox(sx * 0.46, sx * 0.575, 0.65, 0.845, RZ - 0.024, RZ, 0.012, 2, col=AMBER, name="tl_amber"))
    parts.append(rbox(sx * 0.345, sx * 0.45, 0.65, 0.845, RZ - 0.022, RZ, 0.012, 2, col=0xeae6dc, name="tl_rev"))
    for k in range(4):
        y = 0.688 + k * 0.042
        parts.append(rbox(sx * 0.35, sx * 0.845, y, y + 0.006, RZ - 0.03, RZ - 0.01, 0.0, 1, col=0x5a2228, name="rib"))
# plate recess panel between the tail lamps + trunk lock
parts.append(rbox(-0.31, 0.31, 0.64, 0.85, RZ - 0.012, RZ + 0.01, 0.012, 2, col=0x2a292e, name="rear_panel"))
parts.append(lathe([(0.0, 0.0), (0.022, 0.0), (0.022, 0.012), (0.0, 0.016)], (0, 0.80, RZ - 0.01), seg=12, axis="z", col=CHROME, name="lock"))
rotate(parts[-1], (0, math.pi, 0), (0, 0.80, RZ - 0.01))
def text_mesh(body_txt, size, pos, facing, col, name, rot_x=0.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body_txt
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = 0.002
    cu.resolution_u = 1
    tob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(tob)
    dg = bpy.context.evaluated_depsgraph_get()
    tme = bpy.data.meshes.new_from_object(tob.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(tob)
    tme.transform(Matrix.Rotation(math.pi / 2 + rot_x, 4, "X"))
    tme.transform(Matrix.Rotation(0.0 if facing > 0 else math.pi, 4, "Z"))
    tme.transform(Matrix.Translation(P(*pos)))
    tme.materials.append(MATS["baked"])
    tob = bpy.data.objects.new(name + "_m", tme)
    bpy.context.scene.collection.objects.link(tob)
    return tag(tob, "baked", col, sharp=30)


parts.append(text_mesh("1.6 SL", 0.05, (-0.62, 0.885, RZ - 0.004), -1, CHROME, "badge"))
# YOLDAŞ sticker in the lower corner of the rear glass (inside, facing back)
_t = math.atan2(0.6, 0.8)
_c = lambda x, s: (x, 1.07 + s * math.cos(_t), -1.296 + s * math.sin(_t))
parts.append(decal([_c(-0.42, 0.0), _c(-0.56, 0.0), _c(-0.56, 0.14), _c(-0.42, 0.14)], "yoldas", "yoldas_sticker"))
# rear plate lives on the bumper (blank, see above); exhaust + tow ball
parts.append(lathe([(0.0, 0.0), (0.038, 0.0), (0.038, 0.33), (0.03, 0.335), (0.0, 0.335)], (-0.55, 0.27, -2.32), seg=12, axis="z", col=0x4a4a4f, name="exhaust"))
parts.append(lathe([(0.0, 0.0), (0.046, 0.0), (0.046, 0.11), (0.0, 0.11)], (-0.55, 0.27, -2.40), seg=14, axis="z", col=CHROME, name="tip"))
parts.append(lathe([(0.0, 0.0), (0.036, 0.0), (0.036, 0.004), (0.0, 0.004)], (-0.55, 0.27, -2.4045), seg=14, axis="z", col=0x121115, name="soot"))
parts.append(rbox(-0.035, 0.035, 0.30, 0.36, -2.42, -2.15, 0.012, 2, col=0x2a2a2e, name="hitch"))
parts.append(lathe([(0.0, -0.05), (0.03, -0.045), (0.045, 0.0), (0.03, 0.045), (0.0, 0.05)], (0, 0.40, -2.43), seg=12, axis="y", col=0x55565c, name="ball"))
parts.append(lathe([(0.016, -0.04), (0.016, 0.02)], (0, 0.34, -2.43), seg=8, axis="y", col=0x2a2a2e, name="ball_stem"))

# mud flaps behind each wheel
for sx in (1, -1):
    for zc in (WZ, -WZ):
        parts += mud_flap(sx * 0.79, 0.56, zc - 0.43, 0.24, 0.42, back=1, col=RUBBER, bracket=CHROME)

# ------------------------------------------------------------------ roof rack (own node: hidden on the taxi)
rack = []
for sx in (1, -1):
    for zf in (0.0, -0.84):
        rack.append(rbox(sx * 0.53, sx * 0.60, ROOF - 0.01, ROOF + 0.045, zf - 0.05, zf + 0.05, 0.015, 2, col=0x3a393f, name="rack_foot"))
    rack.append(sweep([(sx * 0.565, ROOF + 0.05, z) for z in (0.1, 0.0, -0.84, -0.94)], circle(0.016, 8), "baked", 0x3a393f, "rail"))
for zc in (0.0, -0.42, -0.84):
    rack.append(sweep([(x, ROOF + 0.066, zc) for x in (-0.63, 0.63)], rsect(0.05, 0.02, 0.008, 2), "baked", 0x45444b, "bar", up=(0, 1, 0)))
RACK_TOP = ROOF + 0.076

# ------------------------------------------------------------------ interior (seen through the glass)
parts.append(rbox(-0.83, 0.83, BELT - 0.02, 1.10, 0.42, 0.78, 0.04, 2, col=DASH, name="dash"))
parts.append(rbox(0.22, 0.54, 1.06, 1.12, 0.40, 0.52, 0.02, 2, col=0x2a2522, name="binnacle"))
sw = [(0.38 + 0.17 * math.cos(math.radians(a)), 1.12 + 0.17 * math.sin(math.radians(a)) * 0.82, 0.37 + 0.17 * math.sin(math.radians(a)) * 0.57) for a in range(0, 361, 20)]
parts.append(sweep(sw, circle(0.018, 6), "baked", 0x1e1c1f, "wheel_ring", caps=False))
parts.append(sweep([(0.38, 1.0, 0.50), (0.38, 1.12, 0.37)], circle(0.025, 6), "baked", 0x1e1c1f, "column"))
SZ = -0.20  # front seat back z
for sx in (1, -1):
    parts.append(rbox(sx * 0.17, sx * 0.62, BELT - 0.05, 1.33, SZ - 0.07, SZ + 0.07, 0.05, 2, col=SEAT, name="seat_back", rot=(-0.18, 0, 0)))
    parts.append(rbox(sx * 0.27, sx * 0.52, 1.34, 1.43, SZ - 0.1, SZ - 0.01, 0.035, 2, col=SEAT, name="headrest", rot=(-0.18, 0, 0)))
parts.append(rbox(-0.80, 0.80, BELT - 0.05, 1.25, -0.96, -0.82, 0.06, 2, col=SEAT, name="bench", rot=(-0.2, 0, 0)))
parts.append(rbox(-0.80, 0.80, BELT + 0.005, 1.025, -1.24, -0.95, 0.01, 1, col=0x3a2f29, name="shelf"))
# crocheted doily + tissue box on the parcel shelf
parts.append(lathe([(0.0, 0.0), (0.13, 0.0), (0.14, 0.004), (0.0, 0.006)], (-0.35, 1.028, -1.08), seg=18, axis="y", col=0xf4efe4, name="doily"))
parts.append(rbox(-0.46, -0.24, 1.032, 1.10, -1.13, -1.02, 0.012, 2, col=0xe86f8e, name="tissue"))
parts.append(rbox(-0.37, -0.33, 1.10, 1.13, -1.09, -1.06, 0.01, 1, col=0xffffff, name="tissue_top"))

# driver: courier in an orange work jacket over a cream collar, dark hair, moustache, eyebrows
DX, TZ = 0.38, -0.08  # driver x, torso z
skin = 0xd9a07a
HD = (DX, 1.34, TZ + 0.01)  # head centre
parts.append(figure("drv_jacket", [
    ("ellipsoid", (DX, 1.08, TZ), 0.23, (0.95, 1.05, 0.62), 2.0),
    capsule((DX - 0.16, 1.20, TZ), (DX + 0.16, 1.20, TZ), 0.1),
    capsule((DX + 0.19, 1.19, TZ), (DX + 0.24, 1.03, TZ + 0.22), 0.075),
    capsule((DX + 0.24, 1.03, TZ + 0.22), (DX + 0.16, 1.11, 0.31), 0.064),
    capsule((DX - 0.19, 1.19, TZ), (DX - 0.24, 1.03, TZ + 0.22), 0.075),
    capsule((DX - 0.24, 1.03, TZ + 0.22), (DX - 0.16, 1.11, 0.31), 0.064),
], 0xe0703a, res=0.03))
decimate(parts[-1], 0.3)
parts.append(figure("drv_collar", [capsule((DX - 0.07, 1.255, TZ + 0.02), (DX + 0.07, 1.255, TZ + 0.02), 0.06)], 0xf3e8d0, res=0.02))
decimate(parts[-1], 0.4)
parts.append(figure("drv_skin", [
    ("ellipsoid", HD, 0.14, (0.9, 1.05, 0.98), 2.0),
    capsule((DX, 1.22, TZ), (DX, 1.27, TZ + 0.005), 0.065),
    ("ball", (DX + 0.115, HD[1] - 0.005, HD[2] - 0.005), 0.035, None, 2.0),  # ears
    ("ball", (DX - 0.115, HD[1] - 0.005, HD[2] - 0.005), 0.035, None, 2.0),
    ("ball", (DX, HD[1] - 0.01, HD[2] + 0.115), 0.03, None, 2.0),  # nose
    ("ball", (DX + 0.155, 1.12, 0.32), 0.045, None, 2.0),
    ("ball", (DX - 0.155, 1.12, 0.32), 0.045, None, 2.0),
], skin, res=0.014))
decimate(parts[-1], 0.28)
parts.append(figure("drv_hair", [
    ("ellipsoid", (DX, HD[1] + 0.04, HD[2] - 0.02), 0.14, (0.95, 0.75, 1.0), 2.0),
    ("ellipsoid", (DX, HD[1] - 0.01, HD[2] - 0.06), 0.13, (0.92, 0.9, 0.7), 2.0),
], 0x2e2420, res=0.018))
decimate(parts[-1], 0.3)
parts.append(figure("drv_face", [
    capsule((DX - 0.05, HD[1] - 0.045, HD[2] + 0.105), (DX + 0.05, HD[1] - 0.045, HD[2] + 0.105), 0.02),  # moustache
    capsule((DX - 0.07, HD[1] + 0.035, HD[2] + 0.1), (DX - 0.025, HD[1] + 0.04, HD[2] + 0.108), 0.011),  # brows
    capsule((DX + 0.025, HD[1] + 0.04, HD[2] + 0.108), (DX + 0.07, HD[1] + 0.035, HD[2] + 0.1), 0.011),
], 0x2a1c16, res=0.008))
decimate(parts[-1], 0.35)

body_parts = parts

# ------------------------------------------------------------------ passenger (hidden by default; shirt tinted in game)
PX = -0.38
pass_shirt = figure("pas_shirt", [
    ("ellipsoid", (PX, 1.09, TZ), 0.19, (0.95, 1.0, 0.6), 2.0),
    capsule((PX + 0.17, 1.16, TZ), (PX + 0.2, 0.98, TZ + 0.22), 0.065),
    capsule((PX - 0.17, 1.16, TZ), (PX - 0.2, 0.98, TZ + 0.22), 0.065),
], 0xffffff, mat="passenger_clothes")
pass_skin = figure("pas_skin", [
    ("ball", (PX, 1.33, TZ), 0.11, None, 2.0),
    capsule((PX, 1.20, TZ - 0.01), (PX, 1.27, TZ), 0.05),
], 0xc98d68, res=0.016)
pass_hair = figure("pas_hair", [
    ("ellipsoid", (PX, 1.385, TZ - 0.025), 0.12, (1.0, 0.75, 1.0), 2.0),
], 0x3a2a22, res=0.016)
for o in (pass_shirt, pass_skin, pass_hair):
    decimate(o, 0.2)

# ------------------------------------------------------------------ livery parts
# courier top-box strapped to the rack: tapered rounded shell, overhanging lid, latches, straps, printed wordmark
CB_Y0, CB_Y1, CB_Z0, CB_Z1 = RACK_TOP + 0.004, RACK_TOP + 0.40, -0.86, -0.08
CB_W0, CB_W1 = 0.41, 0.37  # half width at the bottom / top
def taper(ob):
    for v in ob.data.vertices:
        g = G(v.co)
        t = (g.y - CB_Y0) / (CB_Y1 - CB_Y0)
        v.co = P(g.x * (1 - (1 - CB_W1 / CB_W0) * t), g.y, g.z)
shell = rbox(-CB_W0, CB_W0, CB_Y0, CB_Y1 - 0.02, CB_Z0, CB_Z1, 0.07, 3, col=0xe8643c, name="cb")
lid = rbox(-CB_W0 - 0.012, CB_W0 + 0.012, CB_Y1 - 0.085, CB_Y1 + 0.012, CB_Z0 - 0.012, CB_Z1 + 0.012, 0.05, 3, col=0xc9502e, name="cb_lid")
taper(shell)
taper(lid)
box = [shell, lid]
# printed wordmark on both flanks + the back, following the taper
ym0, ym1 = CB_Y0 + 0.07, CB_Y0 + 0.27
def wx(y):
    t = (y - CB_Y0) / (CB_Y1 - CB_Y0)
    return CB_W0 * (1 - (1 - CB_W1 / CB_W0) * t) + 0.004
for sx in (1, -1):
    zl0, zl1 = -0.74, -0.20
    if sx > 0:
        c = [(wx(ym0), ym0, zl1), (wx(ym0), ym0, zl0), (wx(ym1), ym1, zl0), (wx(ym1), ym1, zl1)]
    else:
        c = [(-wx(ym0), ym0, zl0), (-wx(ym0), ym0, zl1), (-wx(ym1), ym1, zl1), (-wx(ym1), ym1, zl0)]
    box.append(decal(c, "logo", "cb_logo"))
box.append(decal_box(-0.22, 0.22, CB_Y0 + 0.08, CB_Y0 + 0.30, CB_Z0 - 0.004, "logo", facing=-1, name="cb_logo"))
box.append(decal_box(-0.33, 0.33, CB_Y0 + 0.025, CB_Y0 + 0.055, CB_Z0 - 0.004, "chevron", facing=-1, name="cb_chev"))
for zz, sg in ((CB_Z0 - 0.004, -1), (CB_Z1 + 0.004, 1)):
    box.append(rbox(-0.045, 0.045, CB_Y1 - 0.12, CB_Y1 - 0.06, zz - 0.012, zz + 0.012, 0.008, col=0x45444b, name="cb_latch"))
    box.append(rbox(-0.02, 0.02, CB_Y1 - 0.105, CB_Y1 - 0.075, zz + sg * 0.012, zz + sg * 0.02, 0.004, col=CHROME, name="cb_lock"))
# ratchet straps over the box to the rack bars
for zc in (-0.25, -0.70):
    pts = [(-0.60, RACK_TOP - 0.01, zc), (-0.43, CB_Y0 + 0.08, zc), (-0.39, CB_Y1 + 0.004, zc), (0.0, CB_Y1 + 0.02, zc),
           (0.39, CB_Y1 + 0.004, zc), (0.43, CB_Y0 + 0.08, zc), (0.60, RACK_TOP - 0.01, zc)]
    box.append(sweep(pts, rsect(0.006, 0.045, 0.002, 1), "baked", 0x2b3a55, "strap", up=(0, 0, 1)))
    box.append(rbox(0.405, 0.43, CB_Y0 + 0.10, CB_Y0 + 0.16, zc - 0.03, zc + 0.03, 0.006, col=0x55565c, name="ratchet"))
courier_box = box

sticker = [decal_box(-0.66, -0.38, 0.505, 0.565, -2.3315, "sticker", facing=-1, name="sticker")]
# dent sits there too: follow the dented bumper
for o in sticker:
    for v in o.data.vertices:
        g = G(v.co)
        k = min(1.0, max(0.0, (g.x - 0.45) / 0.5)) ** 1.5
        v.co = P(g.x, g.y - 0.025 * k, g.z + 0.045 * k)

TS = ROOF - 0.07  # the sign sits straight on the roof (no rack on the taxi)
taxi_sign = [rbox(-0.34, 0.34, TS + 0.10, TS + 0.27, -0.36, -0.10, 0.04, 3, col=0xf2d24a, name="ts"),
             rbox(-0.36, 0.36, TS + 0.075, TS + 0.115, -0.38, -0.08, 0.015, 2, col=0x45444b, name="ts_base")]
for sx in (1, -1):
    for i in range(4):
        z0 = -0.355 + i * 0.065
        taxi_sign.append(rbox(sx * 0.338, sx * 0.346, TS + 0.13 + (i % 2) * 0.05, TS + 0.18 + (i % 2) * 0.05, z0, z0 + 0.06, 0.0, 1, col=0x1e1d22, name="ts_chk"))

for zf, flip in ((-0.096, 0.0), (-0.364, math.pi)):
    cu = bpy.data.curves.new("taksi", "FONT")
    cu.body = "TAKSİ"
    cu.size = 0.085
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 2
    tob = bpy.data.objects.new("taksi", cu)
    bpy.context.scene.collection.objects.link(tob)
    dg = bpy.context.evaluated_depsgraph_get()
    tme = bpy.data.meshes.new_from_object(tob.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(tob)
    # font is laid out in Blender XY; stand it up facing +Z (game) or -Z
    tme.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
    tme.transform(Matrix.Rotation(flip, 4, "Z"))
    tme.transform(Matrix.Translation(P(0, TS + 0.185, zf)))
    tme.materials.append(MATS["baked"])
    tob = bpy.data.objects.new("taksi_m", tme)
    bpy.context.scene.collection.objects.link(tob)
    taxi_sign.append(tag(tob, "baked", 0x1e1d22, sharp=30))

checker = []
for sx in (1, -1):
    n = 30
    for i in range(n):
        zc = 0.90 - i * (1.86 / n)
        for row in (0, 1):
            if (i + row) % 2:
                continue
            y0 = 0.68 + row * 0.055
            hit = surface_hits(body, [(sx * 1.2, y0 + 0.027, zc)], (-sx, 0, 0))[0][0]
            x = hit.x
            checker.append(rbox(x - sx * 0.004, x + sx * 0.004, y0, y0 + 0.055, zc - 0.031, zc + 0.031, 0.0, 1, col=0x1e1d22, name="chk"))

yoldas = []
for sx in (1, -1):
    pts = [(sx * 1.2, 0.735, zz) for zz in [1.98 - i * 0.28 for i in range(15)]]
    pts = [p for p in pts if abs(abs(p[2]) - WZ) > 0.5]
    for seg in ([p for p in pts if p[2] > WZ], [p for p in pts if -WZ < p[2] < WZ], [p for p in pts if p[2] < -WZ]):
        if len(seg) >= 2:
            yoldas.append(surface_strip(body, seg, (-sx, 0, 0), 0.10, 0.006, 0xf3e8d0, "yb", r=0))
            yoldas.append(surface_strip(body, [(p[0], 0.735, p[2]) for p in seg], (-sx, 0, 0), 0.035, 0.009, 0xe8643c, "yb2", r=0))

# odd primer door: rear door, driver side, copied from the body skin
bm = bmesh.new()
bm.from_mesh(body.data)
bm.normal_update()
gone = []
for f in bm.faces:
    c = G(f.calc_center_median())
    if not (c.x > 0.6 and DOOR_Z[2] + 0.008 < c.z < DOOR_Z[1] - 0.008 and 0.385 < c.y < BELT - 0.03):
        gone.append(f)
bmesh.ops.delete(bm, geom=gone, context="FACES")
for v in bm.verts:
    v.co += v.normal * 0.0035
door = part_from(bm, "baked", 0xd9c9a4, "door_alt")

# ------------------------------------------------------------------ wheels
def make_wheel():
    tire = [(0.262, -0.098), (0.33, -0.111), (0.364, -0.101), (0.379, -0.075), (0.383, -0.03),
            (0.383, 0.03), (0.379, 0.075), (0.364, 0.101), (0.33, 0.111), (0.262, 0.098)]
    t = tyre(0.383, 0.222, 52, r_in=0.684)
    # dished hubcap: rim lip, dish, raised centre; the vents/shading come from the atlas
    rim = lathe([(0.262, 0.098), (0.252, 0.088), (0.238, 0.084), (0.215, 0.082), (0.17, 0.090), (0.11, 0.100),
                 (0.06, 0.113), (0.0, 0.117)], (0, 0, 0), seg=24, axis="x", col=0xffffff, name="rim", sharp=60, caps=False)
    planar_uv(rim, "hubcap", (0, 0, 0), (0, 0, 1), (0, 1, 0), 0.524)
    back = lathe([(0.0, -0.09), (0.262, -0.09)], (0, 0, 0), seg=20, axis="x", col=0x1a191d, name="rim_back")
    return [t, rim, back]


wheels = []
for name, sx, sz in (("wheel_FL", 1, 1), ("wheel_FR", -1, 1), ("wheel_RL", 1, -1), ("wheel_RR", -1, -1)):
    ps = make_wheel()
    w = assemble(name, ps)
    if sx < 0:
        w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
        w.data.flip_normals()
    w.location = P(sx * WX, WY, sz * WZ)
    wheels.append(w)

# ------------------------------------------------------------------ assemble + bake + export
body_ob = assemble("body", body_parts)
cb = assemble("courier_box", courier_box)
st_ob = assemble("sticker", sticker)
rk = assemble("roof_rack", rack)
ts = assemble("taxi_sign", taxi_sign)
tc = assemble("taxi_checker", checker)
yb = assemble("yoldas_band", yoldas)
door_ob = assemble("door_alt", [door])
pas = assemble("passenger", [pass_shirt, pass_skin, pass_hair])

meshes = [body_ob, rk, cb, st_ob, ts, tc, yb, door_ob, pas] + wheels
bake_colors(meshes, height=1.6, splash=[(sx * 0.92, WY, sz * WZ, 0.8) for sx in (1, -1) for sz in (1, -1)])

sockets = [
    empty("socket_mirror", (0.0, 1.405, 0.10)),
    empty("socket_rear", (0.0, 1.386, -1.044), rot_x=math.atan2(0.6, 0.8)),
    empty("socket_roof", (0.0, RACK_TOP, -0.42)),
    empty("socket_horn", (0.0, 0.55, 2.27)),
]
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
export_glb(OUT_GLB, meshes + sockets)
counts = {o.name: tri_count([o]) for o in meshes}
print("SEDAN_TRIS", tri_count(meshes), counts)
print("PARTS", sorted(vkit.TRI_LOG.items(), key=lambda kv: -kv[1])[:60])

if RENDER:
    preview_materials(0x5a9be8)
    pas.hide_render = True
    co = stage()
    show = {"courier": ["courier_box", "sticker", "door_alt", "roof_rack"], "taxi": ["taxi_sign", "taxi_checker"]}
    def livery(name, paint):
        for o in (rk, cb, st_ob, ts, tc, yb, door_ob):
            o.hide_render = o.name not in show[name]
        set_preview_paint(paint)
    livery("courier", 0x5a9be8)
    views = {
        "chase": ((0.0, 2.9, -6.2), (0.0, 0.7, 2.0), 30),
        "rear34": ((3.9, 2.3, -5.4), (0.0, 0.72, -0.2), 42),
        "front34": ((-4.6, 1.8, 5.2), (0.0, 0.72, 0.2), 42),
        "side": ((8.2, 1.1, 0.0), (0.0, 0.75, 0.0), 45),
    }
    only = [a for a in sys.argv if a.startswith("--only=")]
    for v, (eye, tgt, lens) in views.items():
        if only and v not in only[0][7:].split(","):
            continue
        shoot(co, f"{REVIEW}\\sedan_{v}_{VER}.png", eye, tgt, lens)
    if not only:
        livery("taxi", 0xe2b231)
        shoot(co, f"{REVIEW}\\sedan_taxi_rear34_{VER}.png", (3.9, 2.3, -5.4), (0.0, 0.72, -0.2), 42)

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
