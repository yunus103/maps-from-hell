# Builds the courier moto (125cc commuter bike, delivery box, handlebar muffs, rider) -> public/models/vehicles/moto.glb.
# Run: blender -b --factory-startup --python assets/raw/vehicles/build_moto.py [-- --render]
# Game coords (x = rider's left, y = up, z = forward); see vkit.py. Contract: scratchpad contracts.md "Vehicle GLB".
import bpy, bmesh, math, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib, vkit  # noqa: E402
importlib.reload(vkit)
from vkit import *  # noqa: E402,F403

OUT_GLB = ROOT + r"\public\models\vehicles\moto.glb"
OUT_BLEND = HERE + r"\moto.blend"
REVIEW = HERE + r"\review"
RENDER = "--render" in sys.argv
VER = "v6"

reset()
materials(["paint", "baked", "glass", "lens_front", "lens_rear"])

FRAME = 0x2b2a30
DARK = 0x222126
STEEL = 0xa9adb4
CHROME = 0xc8ccd2
ENGINE = 0x6d7078
SEAT = 0x2a2626
AMBER = 0xf2a13a
CREAM = 0xf3e8d0
BOX = 0x2a9d8f
JACKET = 0xe0a23a
PANTS = 0x2e3a55
HELMET = 0xf1ebe0
CORAL = 0xe8643c

FZ, RZ, HY, TR = 0.63, -0.63, 0.31, 0.315  # front/rear hub z, hub height, tyre radius
T = (0.0, 0.98, 0.31)  # top of the steering head (fork top)

parts = []


def lerp3(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ------------------------------------------------------------------ fork, headlamp, bars
for sx in (1, -1):
    lo = (sx * 0.075, HY, FZ)
    hi = (sx * 0.075, T[1], T[2])
    mid = lerp3(lo, hi, 0.55)
    parts.append(sweep([lo, mid], circle(0.03, 10), "baked", CHROME, "fork_lo"))
    parts.append(sweep([lerp3(lo, hi, 0.5), hi], circle(0.022, 8), "baked", DARK, "fork_hi"))
    parts.append(lathe([(0.0, -0.03), (0.035, -0.03), (0.035, 0.03), (0.0, 0.03)], (sx * 0.075, HY, FZ), seg=10, axis="x", col=DARK, name="fork_foot"))
# brake caliper (left)
parts.append(rbox(0.10, 0.13, HY + 0.06, HY + 0.15, FZ - 0.13, FZ - 0.05, 0.012, col=0xb83a30, name="caliper"))
# triple clamp + headlamp bucket + lens
parts.append(rbox(-0.11, 0.11, T[1] - 0.03, T[1] + 0.02, T[2] - 0.06, T[2] + 0.07, 0.015, col=DARK, name="clamp"))
HL = (0.0, 0.89, 0.45)
parts.append(lathe([(0.0, -0.10), (0.05, -0.10), (0.085, -0.05), (0.095, 0.0), (0.095, 0.012)], HL, seg=18, axis="z", col=CHROME, name="hl_bucket"))
parts.append(lathe([(0.082, 0.0), (0.082, 0.014), (0.06, 0.024), (0.0, 0.028)], HL, seg=18, axis="z", mat="lens_front", col=0xffffff, name="hl_lens"))
for sx in (1, -1):
    parts.append(sweep([(sx * 0.05, 0.93, 0.40), (sx * 0.12, 0.92, 0.42), (sx * 0.17, 0.92, 0.42)], circle(0.007, 5), "baked", DARK, "ind_stalk"))
    parts.append(lathe([(0.0, 0.0), (0.022, 0.0), (0.026, 0.03), (0.0, 0.05)], (sx * 0.17, 0.92, 0.42), seg=10, axis="z", col=AMBER, name="ind_f"))
# small paint visor over the headlamp, then the screen
parts.append(sweep([(0.0, 0.955, 0.535), (0.0, 1.0, 0.52), (0.0, 1.035, 0.47)], rsect(0.018, 0.24, 0.008, 2), "paint", 0xffffff, "visor", up=(1, 0, 0)))
ws = [(0.12, 1.02), (0.13, 1.17), (0.07, 1.23), (-0.07, 1.23), (-0.13, 1.17), (-0.12, 1.02)]
w = prism_z(fillet(ws, 0.03, 3), -0.006, 0.006, mat="glass", col=0xffffff, name="screen")
rotate(w, (-0.35, 0, 0), (0, 1.02, 0))
translate(w, (0, 0, 0.45))
parts.append(w)
# handlebar with grips, mirrors, levers, the courier's rain mitts and a phone
BAR_Y, BAR_Z = 1.06, 0.26
bar = [(-0.36, BAR_Y, BAR_Z - 0.06), (-0.22, BAR_Y, BAR_Z - 0.01), (-0.08, BAR_Y - 0.02, BAR_Z), (0.08, BAR_Y - 0.02, BAR_Z), (0.22, BAR_Y, BAR_Z - 0.01), (0.36, BAR_Y, BAR_Z - 0.06)]
parts.append(sweep(bar, circle(0.012, 8), "baked", DARK, "bar"))
for sx in (1, -1):
    parts.append(sweep([(sx * 0.06, T[1] + 0.01, T[2]), (sx * 0.07, BAR_Y - 0.02, BAR_Z)], circle(0.016, 6), "baked", DARK, "riser"))
    parts.append(sweep([(sx * 0.20, BAR_Y + 0.01, BAR_Z - 0.01), (sx * 0.28, BAR_Y + 0.20, BAR_Z - 0.03), (sx * 0.37, BAR_Y + 0.33, BAR_Z - 0.02)], circle(0.008, 6), "baked", DARK, "mir_stalk"))
    m = lathe([(0.0, -0.014), (0.058, -0.014), (0.064, 0.0), (0.058, 0.014), (0.0, 0.014)], (sx * 0.38, BAR_Y + 0.36, BAR_Z - 0.02), seg=16, axis="z", col=DARK, name="mirror")
    parts.append(m)
    parts.append(lathe([(0.0, 0.0), (0.05, 0.0), (0.0, 0.0015)], (sx * 0.38, BAR_Y + 0.36, BAR_Z - 0.036), seg=16, axis="z", col=0xa9c6d8, name="mirror_glass", flip=True))
    # rubber grips
    parts.append(sweep([(sx * 0.25, BAR_Y, BAR_Z - 0.02), (sx * 0.37, BAR_Y, BAR_Z - 0.065)], circle(0.019, 8), "baked", 0x2f2e33, "grip"))
    parts.append(sweep([(sx * 0.17, BAR_Y + 0.01, BAR_Z + 0.01), (sx * 0.26, BAR_Y + 0.0, BAR_Z + 0.06), (sx * 0.31, BAR_Y - 0.01, BAR_Z + 0.04)], rsect(0.012, 0.008, 0.003, 1), "baked", STEEL, "lever"))
# phone in a clamp, screen facing the rider
parts.append(rbox(-0.045, 0.045, BAR_Y + 0.02, BAR_Y + 0.17, BAR_Z - 0.01, BAR_Z + 0.012, 0.01, col=0x1c1b20, name="phone", rot=(0.35, 0, 0)))
parts.append(rbox(-0.036, 0.036, BAR_Y + 0.03, BAR_Y + 0.16, BAR_Z - 0.014, BAR_Z - 0.008, 0.002, col=0x7fc4ec, name="screen_glow", rot=(0.35, 0, 0), pivot=(0, BAR_Y + 0.095, BAR_Z)))
parts.append(sweep([(0, BAR_Y - 0.02, BAR_Z), (0, BAR_Y + 0.04, BAR_Z + 0.0)], circle(0.01, 6), "baked", DARK, "phone_arm"))

# front fender (paint) + mudflap
ff = [(0.0, HY + 0.37 * math.sin(math.radians(a)), FZ + 0.37 * math.cos(math.radians(a))) for a in range(15, 150, 9)]
parts.append(sweep(ff, crescent(0.13, 0.008, 0.03), "paint", 0xffffff, "fender_f", up=(1, 0, 0)))
fl = [(0.0, 0.30 - k * 0.045, FZ + 0.345 + 0.025 * (k / 3) ** 2) for k in range(4)]
parts.append(sweep(fl, [(v, u) for u, v in crescent(0.11, 0.01, 0.018)], "baked", DARK, "flap_f", up=(0, 0, 1), scale=lambda t: 1.0 + 0.25 * t))

# ------------------------------------------------------------------ frame, tank, seat, tail
parts.append(sweep([T, (0, 0.80, 0.30), (0, 0.55, 0.22), (0, 0.38, 0.10)], circle(0.025, 8), "baked", FRAME, "downtube"))
parts.append(sweep([T, (0, 0.92, 0.05), (0, 0.82, -0.30), (0, 0.82, -0.62)], circle(0.022, 8), "baked", FRAME, "backbone"))
for sx in (1, -1):
    parts.append(sweep([(sx * 0.08, 0.42, -0.08), (sx * 0.10, 0.72, -0.36), (sx * 0.09, 0.80, -0.62)], circle(0.016, 6), "baked", FRAME, "subframe"))

TANK = [  # z, half width, bottom, top, top radius, bottom radius, crown
    (0.40, 0.085, 0.83, 0.97, 0.07, 0.03, 0.0),
    (0.36, 0.13, 0.78, 1.00, 0.10, 0.05, 0.01),
    (0.26, 0.165, 0.74, 1.015, 0.12, 0.06, 0.012),
    (0.12, 0.165, 0.73, 1.00, 0.12, 0.06, 0.012),
    (0.02, 0.135, 0.76, 0.95, 0.09, 0.05, 0.01),
    (-0.03, 0.08, 0.80, 0.92, 0.05, 0.03, 0.0),
]


def tank_ring(z):
    w, yb, yt, rt, rb, cr = lerp_keys(TANK, z)
    return rrect_ring(w, yb, yt, rt, rb, crown=cr, n_corner=5, n_top=4, n_side=3, n_bot=2)


tank = part_from(loft([0.40, 0.39, 0.37, 0.33, 0.28, 0.22, 0.16, 0.10, 0.05, 0.01, -0.02, -0.03], tank_ring), "paint", 0xffffff, "tank")
parts.append(tank)
for sx in (1, -1):
    # cream stripe + rubber knee pad
    pts = [(sx * 0.4, 0.93, z) for z in (0.34, 0.26, 0.18, 0.10, 0.03)]
    parts.append(surface_strip(tank, pts, (-sx, 0, 0), 0.022, 0.006, CREAM, "tank_stripe"))
    pts = [(sx * 0.4, 0.86, z) for z in (0.14, 0.09, 0.04)]
    parts.append(surface_strip(tank, pts, (-sx, 0, 0), 0.07, 0.012, 0x2e2d33, "knee_pad"))
parts.append(lathe([(0.0, 0.0), (0.038, 0.0), (0.038, 0.012), (0.0, 0.018)], (0, 1.005, 0.22), seg=12, axis="y", col=CHROME, name="fuel_cap"))

SEATK = [(0.04, 0.11, 0.86, 0.94, 0.05, 0.02, 0.0), (-0.10, 0.15, 0.84, 0.925, 0.06, 0.02, 0.01), (-0.40, 0.14, 0.84, 0.935, 0.06, 0.02, 0.01),
         (-0.60, 0.11, 0.85, 0.95, 0.05, 0.02, 0.0), (-0.64, 0.08, 0.86, 0.94, 0.04, 0.02, 0.0)]
seat = part_from(loft([0.04, 0.03, 0.0, -0.08, -0.18, -0.30, -0.42, -0.52, -0.60, -0.63, -0.64],
                      lambda z: rrect_ring(*lerp_keys(SEATK, z)[:5], crown=lerp_keys(SEATK, z)[5], n_corner=4, n_top=3, n_side=2, n_bot=1)),
                 "baked", SEAT, "seat")
parts.append(seat)
parts.append(surface_strip(seat, [(x, 1.2, -0.36) for x in (-0.13, -0.06, 0.0, 0.06, 0.13)], (0, -1, 0), 0.008, 0.006, 0x48413c, "seat_seam"))
# side covers (paint) and tail cowl with the rear lamp
for sx in (1, -1):
    parts.append(rbox(sx * 0.09, sx * 0.145, 0.60, 0.82, -0.38, -0.06, 0.03, 2, mat="paint", col=0xffffff, name="side_cover", rot=(0.15, 0, 0)))
    bd = decal_side(sx * 0.148, -0.33, -0.09, 0.67, 0.73, "badge", name="cover_badge")
    rotate(bd, (0.15, 0, 0), (0, 0.71, -0.22))
    parts.append(bd)
tail = [(-0.62, 0.80), (-0.62, 0.86), (-0.82, 0.90), (-0.86, 0.86), (-0.84, 0.80)]
parts.append(prism_x(fillet(tail, 0.03, 2), -0.10, 0.10, bevel=0.02, mat="paint", col=0xffffff, name="tail"))
# rear light bar on a bracket under the box's back edge: lamp + wide-set indicators read from the chase camera
parts.append(sweep([(0, 0.84, -0.84), (0, 0.84, -1.0), (0, 0.80, -1.07)], rsect(0.05, 0.02, 0.006, 1), "baked", DARK, "lamp_bracket", up=(0, 1, 0)))
parts.append(rbox(-0.13, 0.13, 0.765, 0.875, -1.10, -1.07, 0.02, 2, mat="lens_rear", col=0xffffff, name="tail_lamp"))
parts.append(rbox(-0.14, 0.14, 0.755, 0.885, -1.085, -1.06, 0.014, 2, col=CHROME, name="tail_bezel"))
for sx in (1, -1):
    parts.append(sweep([(sx * 0.12, 0.82, -1.075), (sx * 0.30, 0.83, -1.075)], circle(0.009, 6), "baked", DARK, "ind_stalk"))
    parts.append(lathe([(0.0, 0.0), (0.026, 0.0), (0.03, -0.035), (0.0, -0.052)], (sx * 0.31, 0.83, -1.075), seg=12, axis="z", col=AMBER, name="ind_r"))
# rear fender hugger + plate holder with a blank plate
rf = [(0.0, HY + 0.36 * math.sin(math.radians(a)), RZ + 0.36 * math.cos(math.radians(a))) for a in range(60, 170, 11)]
parts.append(sweep(rf, crescent(0.12, 0.008, 0.028), "baked", DARK, "fender_r", up=(1, 0, 0)))
# plate hangs right under the tail on a short hugger bracket
parts.append(rbox(-0.12, 0.12, 0.625, 0.75, -1.07, -1.04, 0.012, col=DARK, name="plate_bracket", rot=(0.2, 0, 0)))
_t = 0.2
_pz = lambda y: -1.072 + (y - 0.69) * math.tan(_t)
parts.append(decal([(0.11, 0.635, _pz(0.635)), (-0.11, 0.635, _pz(0.635)), (-0.11, 0.74, _pz(0.74)), (0.11, 0.74, _pz(0.74))], "plate", "plate"))
# curved rear flap off the hugger
fl = [(0.0, 0.42 - k * 0.05, -0.92 - 0.03 * (k / 3) ** 2) for k in range(4)]
parts.append(sweep(fl, [(v, u) for u, v in crescent(0.12, 0.012, -0.02)], "baked", DARK, "flap_r", up=(0, 0, 1), scale=lambda t: 1.0 + 0.25 * t))

# ------------------------------------------------------------------ engine, exhaust, swingarm, shocks
parts.append(rbox(-0.12, 0.12, 0.30, 0.58, -0.12, 0.20, 0.04, 2, col=ENGINE, name="crankcase"))
for i in range(5):  # finned cylinder leaning forward
    y = 0.52 + i * 0.045
    f = rbox(-0.105 + i * 0.004, 0.105 - i * 0.004, y, y + 0.026, 0.12, 0.30, 0.008, col=STEEL if i % 2 == 0 else 0x8c9098, name="fin")
    rotate(f, (0.35, 0, 0), (0, 0.52, 0.18))
    parts.append(f)
parts.append(lathe([(0.0, 0.0), (0.085, 0.0), (0.09, 0.02), (0.075, 0.035), (0.0, 0.04)], (0.12, 0.43, 0.03), seg=16, axis="x", col=CHROME, name="cover_l"))
parts.append(lathe([(0.0, 0.0), (0.07, 0.0), (0.075, 0.02), (0.06, 0.03), (0.0, 0.034)], (-0.12, 0.43, 0.06), seg=16, axis="x", col=CHROME, name="cover_r"))
rotate(parts[-1], (0, math.pi, 0), (-0.12, 0.43, 0.06))
# exhaust: header down from the head, along the right, chrome muffler with a sooty tip
hdr = [(-0.03, 0.56, 0.30), (-0.05, 0.40, 0.33), (-0.09, 0.27, 0.22), (-0.13, 0.25, 0.0), (-0.16, 0.31, -0.22)]
parts.append(sweep(hdr, circle(0.022, 8), "baked", 0x8a8f97, "header"))
parts.append(lathe([(0.0, 0.0), (0.03, 0.0), (0.05, 0.03), (0.052, 0.38), (0.044, 0.42), (0.03, 0.43), (0.0, 0.43)], (-0.17, 0.34, -0.20), seg=14, axis="z", col=CHROME, name="muffler"))
rotate(parts[-1], (0, math.pi, 0), (-0.17, 0.34, -0.20))
parts.append(lathe([(0.0, 0.0), (0.026, 0.0), (0.026, 0.01), (0.0, 0.01)], (-0.17, 0.34, -0.638), seg=10, axis="z", col=0x121115, name="soot"))
parts.append(rbox(-0.225, -0.205, 0.32, 0.42, -0.50, -0.28, 0.01, col=0x2e2d33, name="heat_shield"))
for sx in (1, -1):
    parts.append(sweep([(sx * 0.10, 0.42, -0.06), (sx * 0.11, HY, RZ)], rsect(0.03, 0.05, 0.012, 1), "baked", FRAME, "swingarm"))
    # shocks: chrome damper body, slim coral coil spring, rubber eyes
    a, b = Vector((sx * 0.12, 0.36, -0.52)), Vector((sx * 0.115, 0.80, -0.42))
    ax = (b - a).normalized()
    parts.append(sweep([tuple(a), tuple(a + (b - a) * 0.55)], circle(0.016, 8), "baked", CHROME, "damper"))
    parts.append(sweep([tuple(a + (b - a) * 0.45), tuple(b)], circle(0.022, 8), "baked", 0x2f2e33, "damper_top"))
    u = ax.cross(Vector((1, 0, 0))).normalized()
    v = ax.cross(u)
    coil = []
    for k in range(73):
        t = k / 72
        ang = t * 2 * math.pi * 7
        p = a + (b - a) * (0.12 + 0.72 * t) + (u * math.cos(ang) + v * math.sin(ang)) * 0.03
        coil.append(tuple(p))
    parts.append(sweep(coil, circle(0.0065, 4), "baked", CORAL, "coil"))
# chain guard (left) + sprocket cover
parts.append(sweep([(0.12, 0.40, -0.02), (0.125, 0.36, -0.35), (0.125, 0.34, -0.58)], rsect(0.012, 0.07, 0.005, 1), "baked", DARK, "chain_guard", up=(1, 0, 0)))
# crash bars
for sx in (1, -1):
    parts.append(sweep([(sx * 0.02, 0.72, 0.30), (sx * 0.17, 0.68, 0.32), (sx * 0.23, 0.52, 0.30), (sx * 0.21, 0.36, 0.18), (sx * 0.10, 0.33, 0.06)], circle(0.016, 6), "baked", CHROME, "crash_bar"))
# pegs
for sx in (1, -1):
    parts.append(sweep([(sx * 0.09, 0.40, 0.04), (sx * 0.20, 0.40, 0.05)], circle(0.014, 6), "baked", DARK, "peg"))
    parts.append(sweep([(sx * 0.10, 0.52, -0.38), (sx * 0.19, 0.52, -0.40)], circle(0.012, 6), "baked", DARK, "peg_r"))

# ------------------------------------------------------------------ rear rack + delivery box
for sx in (1, -1):
    parts.append(sweep([(sx * 0.10, 0.88, -0.40), (sx * 0.17, 0.915, -0.50), (sx * 0.17, 0.918, -1.0)], circle(0.012, 6), "baked", FRAME, "rack"))
for zc in (-0.55, -0.78, -0.98):
    parts.append(sweep([(-0.17, 0.918, zc), (0.17, 0.918, zc)], circle(0.01, 6), "baked", FRAME, "rack_x"))
BX0, BX1, BY0, BY1, BZ0, BZ1 = -0.30, 0.30, 0.935, 1.52, -1.04, -0.46
box = [rbox(BX0, BX1, BY0, BY1 - 0.07, BZ0, BZ1, 0.06, 3, col=BOX, name="box")]
box.append(rbox(BX0 - 0.012, BX1 + 0.012, BY1 - 0.095, BY1, BZ0 - 0.012, BZ1 + 0.012, 0.05, 3, col=0x23857a, name="box_lid"))
# back panel, bottom to top: chevron strip + reflectors, free sticker area (socket_rear), logo, lid
STK = (BY0 + 0.075, BY0 + 0.265)  # 0.44 x 0.19 m free area
box.append(decal_box(-0.19, 0.19, BY0 + 0.018, BY0 + 0.062, BZ0 - 0.003, "chevron", facing=-1, name="box_chev"))
box.append(decal_box(-0.18, 0.18, BY0 + 0.28, BY0 + 0.46, BZ0 - 0.003, "logo", facing=-1, name="box_logo"))
# moulded label frame marks the sticker area as intentional when no sticker is equipped
lf = fillet([(-0.22, STK[0]), (0.22, STK[0]), (0.22, STK[1]), (-0.22, STK[1])], 0.03, 2)
box.append(sweep([(x, y, BZ0 - 0.002) for x, y in lf + lf[:1]], rsect(0.014, 0.008, 0.003, 1), "baked", 0x1f7a70, "label_frame", caps=False))
for sx in (1, -1):
    box.append(lathe([(0.0, 0.0), (0.032, 0.0), (0.032, -0.008), (0.0, -0.012)], (sx * 0.235, BY0 + 0.04, BZ0), seg=12, axis="z", col=0xd8323f, name="reflector"))
for sx in (1, -1):
    box.append(decal_side(sx * (BX1 + 0.003), -0.95, -0.55, BY0 + 0.12, BY0 + 0.32, "logo", name="box_logo"))
    box.append(decal_side(sx * (BX1 + 0.003), -1.0, -0.50, BY0 + 0.04, BY0 + 0.08, "chevron", name="box_chev"))
for sx in (1, -1):  # latches on the sides of the back, clear of the sticker area
    box.append(rbox(sx * 0.21 - 0.035, sx * 0.21 + 0.035, BY1 - 0.13, BY1 - 0.075, BZ0 - 0.018, BZ0 + 0.005, 0.008, col=0x45444b, name="latch"))
    box.append(rbox(sx * 0.21 - 0.012, sx * 0.21 + 0.012, BY1 - 0.118, BY1 - 0.09, BZ0 - 0.026, BZ0 - 0.016, 0.004, col=CHROME, name="lock"))
for sx in (1, -1):  # rubber feet on the rack
    for zz in (BZ0 + 0.08, BZ1 - 0.08):
        box.append(rbox(sx * 0.13, sx * 0.21, BY0 - 0.012, BY0 + 0.004, zz - 0.04, zz + 0.04, 0.006, col=0x2f2e33, name="box_foot"))
parts += box

# ------------------------------------------------------------------ rider: shaped torso leaning in (pelvis, waist, chest,
# shoulder caps), high collar + bunched hood instead of a neck, tapered limbs with knees/calves, gloves gripping the bars
SH = (0.0, 1.35, -0.04)
# straight, slightly hunched torso in a bulky jacket; normal hips; a short collar tucked under the helmet
J = [capsule((0.0, 1.07, -0.15), (0.0, 1.30, -0.07), 0.18),  # spine line: hip to upper back, leaning in
     ("ellipsoid", (0.0, 1.17, -0.13), 0.2, (1.18, 1.05, 0.92), 2.0),  # padded jacket bulk
     ("ellipsoid", (0.0, 1.01, -0.20), 0.16, (1.18, 0.7, 0.85), 2.0),  # hips / hem over the seat
     ("ellipsoid", (0.0, 1.30, -0.10), 0.17, (1.25, 0.75, 0.9), 2.0),  # shoulders + upper back hunch
     ("ellipsoid", (0.0, 1.395, -0.05), 0.12, (1.2, 0.45, 1.0), 2.0)]  # flat collar on the shoulders
for sx in (1, -1):
    SHo, EL, WR = (sx * 0.19, 1.335, -0.035), (sx * 0.275, 1.18, 0.10), (sx * 0.30, BAR_Y + 0.03, BAR_Z - 0.11)
    J.append(("ball", SHo, 0.085, None, 2.0))  # shoulder cap
    J.append(capsule(SHo, EL, 0.072))
    J.append(("ellipsoid", tuple((a + b) / 2 for a, b in zip(SHo, EL)), 0.08, (1.0, 1.1, 1.0), 2.0))  # sleeve bulk
    J.append(("ball", EL, 0.07, None, 2.0))
    J.append(capsule(EL, WR, 0.058))
jacket = figure("rider_jacket", J, JACKET, res=0.026)
decimate(jacket, 0.7)  # before the bisects: clean colour borders survive
bisect(jacket, [((0, 1.16, 0), (0, 1, 0)), ((0, 1.205, 0), (0, 1, 0)), ((0.2, 0, 0), (1, 0, 0)), ((-0.2, 0, 0), (1, 0, 0)),
                ((0, 0, BAR_Z - 0.16), (0, 0, 1))])
recolor_faces(jacket, lambda c, n: CREAM if (1.16 < c.y < 1.205 and (n.z < 0.3 or abs(c.x) > 0.2)) else None)  # reflective bands
recolor_faces(jacket, lambda c, n: 0xc98a2e if (c.y < 1.07 and n.y < 0.2) or c.z > BAR_Z - 0.16 else None)  # hem fold + sleeve cuffs
parts.append(jacket)
L = []
for sx in (1, -1):
    HJ, KN, AN = (sx * 0.10, 1.0, -0.17), (sx * 0.235, 0.92, 0.17), (sx * 0.20, 0.52, 0.04)
    L += [capsule(HJ, KN, 0.082),
          ("ellipsoid", (sx * 0.17, 0.965, 0.0), 0.1, (0.85, 0.8, 1.45), 2.0),  # thigh
          ("ball", KN, 0.072, None, 2.0),
          capsule(KN, AN, 0.056),
          ("ellipsoid", (sx * 0.218, 0.74, 0.085), 0.072, (0.9, 1.35, 0.9), 2.0)]  # calf
pants = figure("rider_pants", L, PANTS, res=0.026)
decimate(pants, 0.7)
bisect(pants, [((0, 0.585, 0), (0, 1, 0))])
recolor_faces(pants, lambda c, n: 0x243049 if c.y < 0.585 else None)  # turned-up hems
parts.append(pants)
B = []
for sx in (1, -1):
    B.append(capsule((sx * 0.20, 0.46, 0.035), (sx * 0.20, 0.585, 0.035), 0.068))  # shaft
    B.append(("ellipsoid", (sx * 0.20, 0.445, 0.10), 0.095, (0.72, 0.58, 1.45), 2.0))  # foot on the peg
boots = figure("rider_boots", B, 0x3a2e28, res=0.02)
decimate(boots, 0.7)
bisect(boots, [((0, 0.41, 0), (0, 1, 0))])
recolor_faces(boots, lambda c, n: 0xb9a98e if c.y < 0.41 else None)  # pale soles
parts.append(boots)
Gl = []
for sx in (1, -1):
    gx, gy, gz = sx * 0.31, BAR_Y + 0.02, BAR_Z - 0.045
    Gl += [("ellipsoid", (gx, gy + 0.008, gz - 0.01), 0.048, (1.0, 0.85, 1.15), 2.0),  # back of the hand
           capsule((gx - sx * 0.025, gy + 0.025, gz + 0.012), (gx - sx * 0.025, gy - 0.02, gz + 0.03), 0.02),  # fingers curled
           capsule((gx + sx * 0.018, gy + 0.025, gz + 0.005), (gx + sx * 0.018, gy - 0.02, gz + 0.022), 0.019),  # round the grip
           capsule((gx - sx * 0.03, gy + 0.01, gz - 0.03), (gx - sx * 0.04, gy - 0.005, gz + 0.02), 0.017),  # thumb
           capsule((sx * 0.30, BAR_Y + 0.03, BAR_Z - 0.095), (sx * 0.30, BAR_Y + 0.035, BAR_Z - 0.145), 0.06)]  # gauntlet cuff
gloves = figure("rider_gloves", Gl, 0x2f2a28, res=0.012)
decimate(gloves, 0.4)
parts.append(gloves)
parts.append(figure("rider_gaiter", [("ellipsoid", (0.0, 1.43, 0.0), 0.09, (1.0, 0.8, 1.0), 2.0)], 0x2b3f6b, res=0.02))  # neck gaiter fills under the helmet
HC = (0.0, 1.55, 0.02)  # helmet centre: sits down into the collar, no neck
helmet = figure("rider_helmet", [("ellipsoid", HC, 0.18, (0.92, 1.0, 1.1), 2.0),
                                 ("ellipsoid", (0.0, 1.46, 0.10), 0.1, (1.05, 0.7, 0.9), 2.0)], HELMET, res=0.022)  # chin bar
decimate(helmet, 0.75)
bisect(helmet, [((0, HC[1] - 0.075, 0), (0, 1, 0)), ((0, HC[1] + 0.045, 0), (0, 1, 0)), ((0, HC[1] - 0.12, 0), (0, 1, 0)),
                ((0.11, 0, 0), (1, 0, 0)), ((-0.11, 0, 0), (1, 0, 0)), ((0.028, 0, 0), (1, 0, 0)), ((-0.028, 0, 0), (1, 0, 0))])


def helmet_paint(c, n):
    d = Vector(c) - Vector(HC)
    if n.z > 0.45 and -0.075 < d.y < 0.045 and abs(d.x) < 0.11:
        return 0x2b3444  # visor
    if abs(d.x) < 0.028 and d.y > -0.02 and n.z < 0.6:
        return CORAL  # crown stripe
    if d.y < -0.12 and n.z < 0.5:
        return 0x45444b  # chin rim
    return None


recolor_faces(helmet, helmet_paint)
parts.append(helmet)

# ------------------------------------------------------------------ wheels
def make_wheel(front):
    t = tyre(TR, 0.104, 60, r_in=0.745)
    rim = lathe([(0.234, 0.034), (0.222, 0.03), (0.222, -0.03), (0.234, -0.034)], (0, 0, 0), seg=48, axis="x", col=0x3a3b40, name="rim", caps=False)
    lip = lathe([(0.2335, 0.0345), (0.237, 0.031), (0.237, -0.031), (0.2335, -0.0345)], (0, 0, 0), seg=48, axis="x", col=CHROME, name="rim_lip", caps=False)
    hub = lathe([(0.0, -0.07), (0.045, -0.07), (0.06, -0.045), (0.06, 0.045), (0.045, 0.07), (0.0, 0.07)], (0, 0, 0), seg=12, axis="x", col=STEEL, name="hub")
    ps = [t, rim, lip, hub]
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        p0 = (0.0, 0.05 * math.cos(a), 0.05 * math.sin(a))  # spokes
        p1 = (0.0, 0.226 * math.cos(a + 0.12), 0.226 * math.sin(a + 0.12))
        ps.append(sweep([p0, p1], rsect(0.034, 0.024, 0.008, 1), "baked", 0x3a3b40, "spoke", up=(1, 0, 0)))
    if front:
        ps.append(lathe([(0.06, 0.055), (0.125, 0.055), (0.125, 0.061), (0.06, 0.061)], (0, 0, 0), seg=18, axis="x", col=0xb9bdc4, name="disc"))
    else:
        ps.append(lathe([(0.04, 0.055), (0.11, 0.055), (0.11, 0.062), (0.04, 0.062)], (0, 0, 0), seg=14, axis="x", col=DARK, name="sprocket"))
        ps.append(lathe([(0.0, -0.075), (0.10, -0.075), (0.10, -0.045), (0.0, -0.045)], (0, 0, 0), seg=14, axis="x", col=0x8c9098, name="drum"))
    return ps


wheels = []
for name, z, front in (("wheel_F", FZ, True), ("wheel_R", RZ, False)):
    w = assemble(name, make_wheel(front))
    w.location = P(0, HY, z)
    wheels.append(w)

# ------------------------------------------------------------------ assemble + bake + export
body = assemble("body", parts)
meshes = [body] + wheels
bake_colors(meshes, height=1.75)
sockets = [
    empty("socket_mirror", (0.0, BAR_Y + 0.0, BAR_Z + 0.02)),  # handlebar centre: hang point for nazar charms
    empty("socket_rear", (0.0, (STK[0] + STK[1]) / 2, BZ0 - 0.005)),  # free 0.44 x 0.19 m area between chevrons and logo, faces -Z
    empty("socket_roof", (0.0, BY1, -0.75)),  # box lid
    empty("socket_horn", (0.0, 0.88, 0.56)),
]
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
export_glb(OUT_GLB, meshes + sockets)
print("MOTO_TRIS", tri_count(meshes), {o.name: tri_count([o]) for o in meshes})
print("PARTS", sorted(vkit.TRI_LOG.items(), key=lambda kv: -kv[1])[:25])

if RENDER:
    preview_materials(0x3f7fd0)
    co = stage()
    views = {
        "chase": ((0.0, 2.9, -6.2), (0.0, 0.7, 2.0), 34),
        "rear34": ((2.5, 1.8, -3.5), (0.0, 0.85, -0.1), 40),
        "front34": ((-2.8, 1.45, 3.2), (0.0, 0.85, 0.1), 40),
        "side": ((5.4, 1.0, 0.0), (0.0, 0.88, 0.0), 45),
    }
    only = [a for a in sys.argv if a.startswith("--only=")]
    for v, (eye, tgt, lens) in views.items():
        if only and v not in only[0][7:].split(","):
            continue
        shoot(co, f"{REVIEW}\\moto_{v}_{VER}.png", eye, tgt, lens)

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
