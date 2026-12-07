# Builds the panel van (Istanbul tradesman: ladder + pipes on the rack, sliding door, dents) -> public/models/vehicles/van.glb.
# Run: blender -b --factory-startup --python assets/raw/vehicles/build_van.py [-- --render]
# Game coords (x = driver/left, y = up, z = forward); see vkit.py. Contract: scratchpad contracts.md "Vehicle GLB".
import bpy, bmesh, math, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib, vkit  # noqa: E402
importlib.reload(vkit)
from vkit import *  # noqa: E402,F403

OUT_GLB = ROOT + r"\public\models\vehicles\van.glb"
OUT_BLEND = HERE + r"\van.blend"
REVIEW = HERE + r"\review"
RENDER = "--render" in sys.argv
VER = "v4"
PAINT = 0xf0dcb0  # warm cream

reset()
materials(["paint", "baked", "glass", "lens_front", "lens_rear"])

TUB = 0x24212a
RUBBER = 0x3d3c42
CHAR = 0x4a4950
CHROME = 0xc4c8cf
SEAM = 0x55535c
INTERIOR = 0x4a423c
AMBER = 0xf2a13a

WX, WY, WZ, WR = 0.80, 0.36, 1.45, 0.36
HW = 0.955
BELT = 1.07
ROOF = 1.95
ZF, ZR = 2.25, -2.40

# ------------------------------------------------------------------ lower body
KEYS = [
    (ZF, 0.84, 0.44, 0.93, 0.04, 0.04, 0.0),
    (ZF - 0.006, 0.90, 0.38, 0.965, 0.07, 0.05, 0.01),
    (ZF - 0.03, 0.935, 0.345, 0.99, 0.09, 0.06, 0.015),
    (ZF - 0.10, 0.95, 0.33, 1.01, 0.10, 0.06, 0.02),
    (1.70, HW, 0.32, 1.045, 0.10, 0.06, 0.025),
    (1.25, HW, 0.32, BELT, 0.06, 0.06, 0.02),
    (1.05, HW, 0.32, BELT, 0.02, 0.06, 0.0),
    (ZR + 0.07, HW, 0.32, BELT, 0.02, 0.06, 0.0),
    (ZR + 0.02, HW - 0.01, 0.34, BELT, 0.02, 0.05, 0.0),
    (ZR, HW - 0.035, 0.38, BELT, 0.02, 0.03, 0.0),
]
DOORS = (1.0, 0.08, -1.0)


def body_ring(z):
    w, yb, yt, rt, rb, cr = lerp_keys(KEYS, z)
    return rrect_ring(w, yb, yt, rt, rb, crown=cr, n_corner=4, n_top=4, n_side=4, n_bot=3)


st = [ZF, ZF - 0.003, ZF - 0.01, ZF - 0.025, ZF - 0.05, ZF - 0.09, ZF - 0.15]
z = ZF - 0.28
while z > ZR + 0.12:
    st.append(round(z, 3))
    z -= 0.24
st += list(DOORS) + [ZR + 0.07, ZR + 0.04, ZR + 0.02, ZR + 0.008, ZR]
st = sorted(set(st), reverse=True)
body = part_from(loft(st, body_ring), "paint", 0xffffff, "body")

# dent in the rear left corner (driver side): pushed in and down a touch
for v in body.data.vertices:
    g = G(v.co)
    k = max(0.0, 1 - math.hypot((g.x - 0.95) / 0.35, (g.z + 2.25) / 0.3, (g.y - 0.72) / 0.25))
    if k > 0:
        k = k * k * (3 - 2 * k)
        v.co = P(g.x - 0.05 * k, g.y - 0.01 * k, g.z + 0.035 * k)

cut = bmesh.new()
for sx in (1, -1):
    for zc in (WZ, -WZ):
        x0, x1 = (0.55, 1.3) if sx > 0 else (-1.3, -0.55)
        tmp = lathe([(0.43, x0), (0.43, x1)], (0, 0.375, zc), seg=56, axis="x", col=TUB, name="arch")
        cut.from_mesh(tmp.data)
        drop(tmp)
boolean(body, part_from(cut, "baked", TUB, "arch_cut", sharp=60))
sharpen_faces(body, lambda c, n: n.z < -0.97)
weighted_normals(body)
recolor_faces(body, lambda c, n: INTERIOR if (c.y > BELT - 0.02 and ZR + 0.03 < c.z < 1.2 and abs(c.x) < 0.9 and n.y > 0.7) else None)
recolor_faces(body, lambda c, n: TUB if n.y < -0.6 else None)
parts = [body]
for sx in (1, -1):
    for zc in (WZ, -WZ):
        parts.append(arch_flare(body, sx, zc, 0.375, 0.43, w=0.06, h=0.022, col=0x56555c, mat="baked", a0=-14, a1=194, ymin=0.33, step=11))

# ------------------------------------------------------------------ upper shell: cab + cargo box
WS0, WS1 = 1.28, 0.50


def top(z):
    if z > WS1:
        t = max(0.0, (WS0 - z) / (WS0 - WS1))
        return BELT + (ROOF - 0.07 - BELT) * (t ** 0.85) + 0.07 * max(0.0, (t - 0.8) / 0.2) ** 2
    return ROOF


UB = 1.0
TUCK = 0.04


def up_ring(z):
    yt = max(top(z), UB + 0.035)
    end = max(0.0, 1 - (z - ZR) / 0.04) if z < ZR + 0.04 else 0.0
    w = HW - 0.03 * end * end
    yt -= 0.03 * end * end
    return rrect_ring(w, UB, yt, 0.16, 0.01, crown=0.03, tuck=TUCK * (yt - UB) / (ROOF - UB), n_corner=4, n_top=4, n_side=3, n_bot=1)


ust = []
z = WS0 + 0.012
while z > ZR + 0.06:
    ust.append(round(z, 4))
    z -= 0.14 if z > WS1 - 0.1 else 0.3
ust += [ZR + 0.06, ZR + 0.03, ZR + 0.012, ZR + 0.004, ZR]
up = part_from(loft(ust, up_ring), "paint", 0xffffff, "upper")
glass = part_from(loft(ust, up_ring), "glass", 0xffffff, "glass_tmp")
mod(up, "SOLIDIFY", thickness=0.035, offset=-1, use_even_offset=True)
apply_mods(up)
bm = bmesh.new()
bm.from_mesh(glass.data)
bm.normal_update()
for v in bm.verts:
    v.co -= v.normal * 0.015
keep = []
for f in bm.faces:
    c = G(f.calc_center_median())
    n = G(f.normal)
    cab = c.z > 0.02 and n.y < 0.85 and c.y > BELT + 0.03
    rear = c.z < ZR + 0.05 and n.z < -0.8
    if not (cab or rear):
        keep.append(f)
bmesh.ops.delete(bm, geom=keep, context="FACES")
bm.to_mesh(glass.data)
bm.free()


def ux(y):
    t = (y - UB) / (ROOF - UB)
    return HW * (1 - TUCK * t)


def trap(y0, y1, m):
    return fillet([(ux(y0) - m, y0), (ux(y1) - m, y1), (-ux(y1) + m, y1), (-ux(y0) + m, y0)], 0.07, 4)


boolean(up, prism_z(trap(1.13, 1.80, 0.09), 0.40, 1.45, mat="baked", col=RUBBER, name="cut_ws"))
front_win = [(1.116, 1.14), (0.12, 1.14), (0.12, 1.74), (0.54, 1.74)]
boolean(up, prism_x(fillet(front_win, 0.06, 4), -1.4, 1.4, mat="baked", col=RUBBER, name="cut_fw"))
for sx in (1, -1):
    rw = [(sx * 0.10, 1.36), (sx * 0.78, 1.36), (sx * 0.78, 1.78), (sx * 0.10, 1.78)]
    boolean(up, prism_z(fillet(rw, 0.06, 3), ZR - 0.2, ZR + 0.1, mat="baked", col=RUBBER, name="cut_rw"))
sharpen_faces(up, lambda c, n: abs(n.z) > 0.97 and c.z < ZR + 0.05)
weighted_normals(up)
# inside of the shell (seen through the glass) is dark trim, not paint
_ctr = Vector((0.0, 1.45, -0.6))
recolor_faces(up, lambda c, n: 0x4f4b47 if n.dot(_ctr - c) > 0 and not (c.z < ZR + 0.06 and n.z < 0) else None)
parts += [up, glass]
# window surrounds
for sx in (1, -1):
    loop = fillet(front_win, 0.06, 2)
    parts.append(surface_strip(up, [(sx * 1.4, y, z) for z, y in loop + loop[:1]], (-sx, 0, 0), 0.018, 0.008, RUBBER, "win_frame", r=0))
loop = trap(1.13, 1.80, 0.09)
parts.append(surface_strip(up, [(x, y, 2.6) for x, y in loop + loop[:1]], (0, 0, -1), 0.022, 0.008, RUBBER, "win_frame", r=0))
for sx in (1, -1):
    rw = fillet([(sx * 0.10, 1.36), (sx * 0.78, 1.36), (sx * 0.78, 1.78), (sx * 0.10, 1.78)], 0.06, 2)
    parts.append(surface_strip(up, [(x, y, -3.0) for x, y in rw + rw[:1]], (0, 0, 1), 0.018, 0.008, RUBBER, "win_frame", r=0))
# bulkhead behind the seats hides the empty cargo bay
parts.append(rbox(-0.92, 0.92, BELT - 0.05, ROOF - 0.04, -0.06, -0.02, 0.01, col=0x5a5650, name="bulkhead"))

# ------------------------------------------------------------------ panel seams, sliding door, handles, sign
def seam(target, pts, cast):
    parts.append(surface_strip(target, pts, cast, 0.010, 0.006, SEAM, "seam"))


for sx in (1, -1):
    seam(body, [(sx * 1.3, y, DOORS[0]) for y in (0.36, 0.6, 0.85, 1.05)], (-sx, 0, 0))
    seam(body, [(sx * 1.3, y, DOORS[1]) for y in (0.36, 0.6, 0.85, 1.05)], (-sx, 0, 0))
    seam(up, [(sx * 1.4, y, DOORS[1]) for y in (1.09, 1.4, 1.84)], (-sx, 0, 0))
    seam(body, [(sx * 1.3, 0.37, z) for z in (DOORS[0], 0.5, DOORS[1])], (-sx, 0, 0))
    parts.append(rbox(sx * 0.95, sx * 0.975, 0.98, 1.01, 0.16, 0.30, 0.01, col=CHAR, name="handle"))
    # crease along the belt
    parts.append(surface_strip(body, [(sx * 1.3, BELT - 0.03, z) for z in (1.0, 0.0, -1.0, -2.0, -2.33)], (-sx, 0, 0), 0.03, 0.008, 0xffffff, "crease", mat="paint"))
    # turquoise belt stripe and a thin coral pinstripe under it
    parts.append(surface_strip(body, [(sx * 1.3, 0.955, 2.0 - i * 0.2) for i in range(22)], (-sx, 0, 0), 0.075, 0.004, 0x2a9d93, "stripe", r=0))
    parts.append(surface_strip(body, [(sx * 1.3, 0.895, 1.95 - i * 0.2) for i in range(22)], (-sx, 0, 0), 0.016, 0.004, 0xe0674a, "stripe", r=0))
    # pressed ribs on the cargo side above and below the sign
    for ry in (1.105, 1.74, 1.80):
        parts.append(surface_strip(up, [(sx * 1.4, ry, z) for z in (-0.08, -0.8, -1.6, -2.28)], (-sx, 0, 0), 0.026, 0.008, 0xffffff, "rib", mat="paint"))
    # rubbing strip low on the flanks
    for z0, z1 in ((0.98, -1.0), (-1.02, -1.9)):
        parts.append(surface_strip(body, [(sx * 1.3, 0.55, z0 + (z1 - z0) * t / 4) for t in range(5)], (-sx, 0, 0), 0.07, 0.02, RUBBER, "rub"))
# sliding door (curb side, -x): outline, rail slot, handle, step
SD = (0.05, -1.0)
seam(body, [(-1.3, y, SD[1]) for y in (0.36, 0.6, 0.85, 1.05)], (1, 0, 0))
seam(up, [(-1.4, y, SD[1]) for y in (1.09, 1.4, 1.84)], (1, 0, 0))
seam(up, [(-1.4, 1.86, z) for z in (SD[0], -0.5, SD[1])], (1, 0, 0))
parts.append(surface_strip(up, [(-1.4, 1.62, z) for z in (SD[1], -1.6, -2.2)], (1, 0, 0), 0.03, 0.012, 0x2f2e34, "rail"))
parts.append(rbox(-0.975, -0.95, 0.98, 1.01, -0.18, -0.04, 0.01, col=CHAR, name="handle"))
parts.append(rbox(-0.99, -0.80, 0.27, 0.32, -0.95, 0.0, 0.015, col=CHAR, name="step"))
# fuel flap (driver side rear)
parts.append(rbox(0.952, 0.962, 0.80, 0.92, -1.80, -1.66, 0.008, mat="paint", col=0xffffff, name="fuel"))
# tradesman sign on both cargo flanks (follows the slight tumblehome)
for sx in (1, -1):
    y0, y1 = 1.16, 1.66
    x0, x1 = sx * (ux(y0) + 0.004), sx * (ux(y1) + 0.004)
    za, zb = -0.40, -1.65
    c = [(x0, y0, za), (x0, y0, zb), (x1, y1, zb), (x1, y1, za)] if sx > 0 else [(x0, y0, zb), (x0, y0, za), (x1, y1, za), (x1, y1, zb)]
    parts.append(decal(c, "sign", "sign"))

# ------------------------------------------------------------------ front
FZ = ZF
for sx in (1, -1):
    parts.append(rbox(sx * 0.53, sx * 0.90, 0.70, 0.93, FZ - 0.05, FZ - 0.005, 0.015, 2, col=0x2f2e34, name="hl_bezel"))
    parts.append(rbox(sx * 0.56, sx * 0.87, 0.72, 0.91, FZ - 0.03, FZ + 0.004, 0.025, 2, mat="lens_front", col=0xffffff, name="hl"))
    parts.append(rbox(sx * 0.60, sx * 0.88, 0.61, 0.67, FZ - 0.03, FZ + 0.004, 0.012, col=AMBER, name="ind"))
parts.append(rbox(-0.52, 0.52, 0.62, 0.92, FZ - 0.03, FZ - 0.004, 0.02, 2, col=0x2f2e34, name="grille"))
for i in range(4):
    y = 0.66 + i * 0.065
    parts.append(rbox(-0.49, 0.49, y, y + 0.022, FZ - 0.02, FZ + 0.002, 0.008, 1, col=0x4a4950, name="slat"))
# grille surround (chrome-edged frame) and a central badge plate
gl = fillet([(-0.55, 0.60), (0.55, 0.60), (0.55, 0.94), (-0.55, 0.94)], 0.04, 2)
parts.append(sweep([(x, y, FZ + 0.004) for x, y in gl + gl[:1]], rsect(0.035, 0.03, 0.012, 1), "baked", 0x8d9097, "grille_frame", caps=False))
parts.append(lathe([(0.0, 0.0), (0.11, 0.0), (0.11, 0.014), (0.0, 0.02)], (0, 0.775, FZ + 0.004), seg=24, axis="z", col=CHROME, name="badge_plate"))
for o in [parts[-1]]:
    o.data.transform(Matrix.Scale(0.62, 4, P(0, 1, 0)))  # oval: squash vertically about the axis
    o.data.transform(Matrix.Translation(P(0, 0.775 * (1 - 0.62), 0)))
parts.append(text_mesh("HÜSNÜ", 0.05, (0, 0.775, FZ + 0.026), 1, 0x23324f, "badge_txt", extrude=0.003))
for sx in (1, -1):
    hl = fillet([(sx * 0.545, 0.705), (sx * 0.885, 0.705), (sx * 0.885, 0.925), (sx * 0.545, 0.925)], 0.04, 2)
    parts.append(sweep([(x, y, FZ + 0.006) for x, y in hl + hl[:1]], circle(0.012, 6), "baked", CHROME, "hl_rim", caps=False))


def bumper_path(zf, sgn, y):
    pts = [(x, y, zf - sgn * (0.28 * max(0.0, (abs(x) / 0.99 - 0.8) / 0.2) ** 2)) for x in [-0.99 + 1.98 * i / 12 for i in range(13)]]
    pts = [(-1.0, y, zf - sgn * 0.42)] + pts + [(1.0, y, zf - sgn * 0.42)]
    return pts if sgn > 0 else pts[::-1]


parts += bumper(bumper_path(FZ + 0.04, 1, 0.46), 0.19, 0.13, col=0x5e5d66, insert=0x2c2b31, cap=0x6e6d76, ins_h=0.06)
parts.append(rbox(-0.28, 0.28, 0.40, 0.535, FZ + 0.103, FZ + 0.118, 0.006, col=0x2a292e, name="plate_frame"))
parts.append(decal_box(-0.26, 0.26, 0.415, 0.52, FZ + 0.1195, "plate", facing=1, name="plate"))
parts.append(rbox(-0.90, 0.90, BELT - 0.01, BELT + 0.012, 1.22, 1.32, 0.008, col=0x3d3c42, name="cowl"))
for x0 in (-0.70, 0.08):
    parts.append(sweep([(x0, BELT + 0.04, 1.27), (x0 + 0.62, BELT + 0.07, 1.20)], rsect(0.022, 0.012, 0.005, 1), "baked", 0x1f1e23, "wiper"))
seam(body, [(x, 1.4, 1.27) for x in [0.88 - i * 0.22 for i in range(9)]], (0, -1, 0))
# big van mirrors
for sx in (1, -1):
    parts.append(sweep([(sx * 0.93, 1.25, 1.06), (sx * 1.06, 1.33, 1.02)], rsect(0.04, 0.03, 0.01, 1), "baked", 0x2f2e34, "mir_arm"))
    parts.append(rbox(sx * 1.02, sx * 1.14, 1.24, 1.52, 0.96, 1.06, 0.03, 2, col=0x2f2e34, name="mirror"))
    parts.append(rbox(sx * 1.03, sx * 1.13, 1.26, 1.50, 0.955, 0.962, 0.006, col=0xa9c6d8, name="mirror_glass"))

# ------------------------------------------------------------------ rear: barn doors, tall lamps, step bumper
RZ = ZR
seam(up, [(0.0, y, -3.0) for y in (1.06, 1.4, 1.9)], (0, 0, 1))
seam(body, [(0.0, y, -3.0) for y in (0.42, 0.7, 1.06)], (0, 0, 1))
for sx in (1, -1):
    seam(up, [(sx * 0.84, y, -3.0) for y in (1.06, 1.5, 1.9)], (0, 0, 1))
    seam(body, [(sx * 0.84, y, -3.0) for y in (0.42, 0.7, 1.06)], (0, 0, 1))
    # tall corner lamps: red / amber / white
    parts.append(rbox(sx * 0.845, sx * 0.945, 0.52, 1.10, RZ - 0.02, RZ + 0.02, 0.02, 2, col=0x2f2e34, name="tl_bezel"))
    parts.append(rbox(sx * 0.855, sx * 0.935, 0.82, 1.085, RZ - 0.03, RZ, 0.018, 2, mat="lens_rear", col=0xffffff, name="tl"))
    parts.append(rbox(sx * 0.855, sx * 0.935, 0.68, 0.81, RZ - 0.028, RZ, 0.014, col=AMBER, name="tl_amber"))
    parts.append(rbox(sx * 0.855, sx * 0.935, 0.535, 0.67, RZ - 0.026, RZ, 0.014, col=0xeae6dc, name="tl_rev"))
    parts.append(rbox(sx * 0.04, sx * 0.16, 0.99, 1.03, RZ - 0.03, RZ, 0.012, col=CHAR, name="rear_handle"))
    # hinges
    for y in (0.65, 1.55):
        parts.append(rbox(sx * 0.86, sx * 0.93, y, y + 0.07, RZ - 0.02, RZ + 0.01, 0.01, col=CHAR, name="hinge"))
parts.append(rbox(-0.12, 0.12, ROOF - 0.07, ROOF - 0.03, RZ - 0.02, RZ + 0.01, 0.012, mat="lens_rear", col=0xffffff, name="brake3"))
parts.append(decal_box(-0.62, 0.62, 1.15, 1.305, RZ - 0.006, "banner", facing=-1, name="banner"))
parts += bumper(bumper_path(RZ - 0.05, -1, 0.44), 0.18, 0.14, col=0x5e5d66, insert=0x2c2b31, cap=0x6e6d76, ins_h=0.05)
parts.append(rbox(-0.32, 0.32, 0.528, 0.545, RZ - 0.19, RZ - 0.02, 0.008, col=0x6d6e74, name="step_plate"))
parts.append(rbox(-0.28, 0.28, 0.375, 0.51, RZ - 0.131, RZ - 0.118, 0.006, col=0x2a292e, name="plate_frame"))
parts.append(decal_box(-0.26, 0.26, 0.39, 0.495, RZ - 0.1325, "plate", facing=-1, name="plate"))
parts.append(decal_box(0.36, 0.72, 0.47, 0.53, RZ - 0.122, "sticker", facing=-1, name="sticker"))
parts.append(lathe([(0.0, 0.0), (0.042, 0.0), (0.042, 0.30), (0.0, 0.30)], (-0.60, 0.27, RZ - 0.12), seg=14, axis="z", col=0x4a4a4f, name="exhaust"))
parts.append(lathe([(0.0, 0.0), (0.033, 0.0), (0.033, 0.004), (0.0, 0.004)], (-0.60, 0.27, RZ - 0.1245), seg=14, axis="z", col=0x121115, name="soot"))
# curved mud flaps
for sx in (1, -1):
    for zc in (WZ, -WZ):
        parts += mud_flap(sx * 0.80, 0.56, zc - 0.43, 0.26, 0.40, back=1, col=RUBBER, bracket=CHAR)

# ------------------------------------------------------------------ roof rack with ladder and pipes
RT = ROOF + 0.07
for sx in (1, -1):
    for zf in (0.3, -0.9, -2.1):
        parts.append(rbox(sx * 0.76, sx * 0.84, ROOF - 0.01, RT, zf - 0.05, zf + 0.05, 0.015, col=0x3a393f, name="rack_foot"))
    parts.append(sweep([(sx * 0.80, RT, z) for z in (0.72, 0.6, 0.3, -2.1, -2.45, -2.56)], circle(0.018, 8), "baked", 0x3a393f, "rail"))
for zc in (0.62, 0.3, -0.5, -1.3, -2.1, -2.48):
    parts.append(sweep([(x, RT + 0.015, zc) for x in (-0.86, 0.86)], rsect(0.05, 0.022, 0.008, 2), "baked", 0x45444b, "bar", up=(0, 1, 0)))
LT = RT + 0.04
for x in (0.18, 0.58):  # aluminium ladder
    parts.append(rbox(x - 0.02, x + 0.02, LT, LT + 0.06, -2.35, 0.55, 0.008, col=0xb9bec6, name="ladder_rail"))
for i in range(11):
    z = 0.45 - i * 0.27
    parts.append(sweep([(0.2, LT + 0.03, z), (0.56, LT + 0.03, z)], circle(0.013, 6), "baked", 0xa3a8b0, "rung"))
for i, (x, y, col) in enumerate(((-0.30, LT + 0.05, 0xd9702e), (-0.42, LT + 0.05, 0x8a8f97), (-0.36, LT + 0.14, 0xd9702e))):
    parts.append(lathe([(0.0, 0.0), (0.05, 0.0), (0.05, 2.75), (0.0, 2.75)], (x, y, -2.30), seg=12, axis="z", col=col, name="pipe"))
    parts.append(lathe([(0.0, 0.0), (0.036, 0.0), (0.036, 0.004), (0.0, 0.004)], (x, y, -2.304), seg=12, axis="z", col=0x2a2522, name="pipe_end"))
for zc in (-0.1, -1.7):
    pts = [(-0.86, RT + 0.02, zc), (-0.50, LT + 0.12, zc), (-0.36, LT + 0.20, zc), (-0.22, LT + 0.12, zc), (0.1, LT + 0.07, zc), (0.62, LT + 0.07, zc), (0.86, RT + 0.02, zc)]
    parts.append(sweep(pts, rsect(0.006, 0.045, 0.002, 1), "baked", 0xd9b13a, "strap", up=(0, 0, 1)))

# ------------------------------------------------------------------ cab interior + driver
parts.append(rbox(-0.90, 0.90, BELT - 0.02, 1.22, 0.92, 1.22, 0.04, 2, col=0x5a4d44, name="dash"))
sw = [(0.42 + 0.19 * math.cos(math.radians(a)), 1.25 + 0.19 * math.sin(math.radians(a)) * 0.6, 0.80 + 0.19 * math.sin(math.radians(a)) * 0.8) for a in range(0, 361, 20)]
parts.append(sweep(sw, circle(0.02, 6), "baked", 0x1e1c1f, "wheel_ring", caps=False))
parts.append(sweep([(0.42, 1.10, 1.0), (0.42, 1.25, 0.80)], circle(0.028, 6), "baked", 0x1e1c1f, "column"))
for sx in (1, -1):
    parts.append(rbox(sx * 0.18, sx * 0.66, BELT - 0.04, 1.56, 0.10, 0.24, 0.05, 2, col=0x6b5a4c, name="seat_back", rot=(-0.12, 0, 0)))
parts.append(lathe([(0.0, 0.0), (0.02, 0.0), (0.02, 0.012), (0.0, 0.016)], (0.0, 1.80, 0.62), seg=10, axis="y", col=0x2a2a2e, name="mirror_mount"))
parts += driver(0.42, 0.28, yo=0.13, hz=0.74, jacket=0x3a6ea5, hair=0x8a8580)

# ------------------------------------------------------------------ wheels + export
wheels = place_wheels([("wheel_FL", (WX, WY, WZ)), ("wheel_FR", (-WX, WY, WZ)), ("wheel_RL", (WX, WY, -WZ)), ("wheel_RR", (-WX, WY, -WZ))],
                      lambda: steel_wheel(WR, 0.21, 40, 0x7d8087))
body_ob = assemble("body", parts)
meshes = [body_ob] + wheels
bake_colors(meshes, height=2.0, dust=(0.6, 0xc8b593, 0.30), splash=[(sx * 0.95, WY, sz * WZ, 0.85) for sx in (1, -1) for sz in (1, -1)])
sockets = [
    empty("socket_mirror", (0.0, 1.78, 0.62)),
    empty("socket_rear", (0.0, 1.62, RZ - 0.006)),
    empty("socket_roof", (0.0, RT + 0.03, -0.9)),
    empty("socket_horn", (0.0, 0.62, FZ + 0.14)),
]
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
export_glb(OUT_GLB, meshes + sockets)
print("VAN_TRIS", tri_count(meshes), {o.name: tri_count([o]) for o in meshes})
print("PARTS", sorted(vkit.TRI_LOG.items(), key=lambda kv: -kv[1])[:45])

if RENDER:
    preview_materials(PAINT)
    co = stage()
    views = {
        "chase": ((0.0, 2.9, -6.2), (0.0, 0.9, 2.0), 30),
        "rear34": ((4.2, 2.5, -5.8), (0.0, 1.0, -0.2), 42),
        "front34": ((-4.8, 2.0, 5.6), (0.0, 1.0, 0.2), 42),
        "side": ((8.8, 1.3, 0.0), (0.0, 1.0, 0.0), 45),
    }
    only = [a for a in sys.argv if a.startswith("--only=")]
    for v, (eye, tgt, lens) in views.items():
        if only and v not in only[0][7:].split(","):
            continue
        shoot(co, f"{REVIEW}\\van_{v}_{VER}.png", eye, tgt, lens)

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
