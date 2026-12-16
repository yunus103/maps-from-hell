# Builds the sedan ("Emektar Sedan", a generic boxy 1990s Şahin/131-type 4-door RWD saloon, no badges) with carkit,
# straight to the vehicle GLB contract (src/carModel.ts): body + wheel_FL/FR/RL/RR at the hubs +
# socket_roof/mirror/rear/horn, plus the livery/passenger parts carried over from the Tripo sedan (courier_box,
# roof_rack, passenger with their textured materials).
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_sedan.py -- [--render DIR]
#
# Run from the worktree root; writes public/models/vehicles/sedan.glb (--render: studio renders + .blend to DIR).
# Proportions: a Şahin (4.26 m, wheelbase 2.49) scaled to the game length 4.50 m, a bit wider and taller (stylised).
import bpy, math, os, sys
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit as K  # noqa: E402
from carkit import MD, Frame, pchip, rounded, rrect, circle, side_frame, FRONT, REAR, TOP  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "sedan.glb")
# assets/raw lives only in the main checkout (worktrees point back to it).
DONOR = os.path.join(REPO.split(os.sep + ".claude" + os.sep)[0], "assets", "raw", "vehicles", "tripo", "sedan", "sedan_v1.glb")
DONOR_PARTS = ("courier_box", "roof_rack", "passenger")

# ---------------------------------------------------------------- key dimensions (game metres)
Z_NOSE, Z_TAIL = 2.195, -2.185  # body ends (bumpers reach +-2.25)
YB = 0.30
WHEEL_R, WHEEL_W, WHEEL_X = 0.333, 0.20, 0.785
WHEEL_Z = (1.433, -1.23)
ARCH_R = 0.395
W_MAX = 0.907
GLASS_Y0 = 1.024  # bottom edge of the side glass (just above the belt crease)

BLACK = 0x1e1e21  # unpainted plastic
BUMPER = 0x252528
RUBBER = 0x121214
DARK = 0x0f0f11
GLASS = 0x1a222b
CHROME = 0xc3c7cd


def lerp(a, b, t):
    return a + (b - a) * t


# Side profile: top of the section (nose edge -> hood -> cowl -> windscreen -> roof -> rear window -> boot -> tail).
WS_Z0, WS_Y0, WS_K = 1.0, 1.08, 0.85  # windscreen line: y = WS_Y0 + WS_K * (WS_Z0 - z)
RW_Z0, RW_Y0, RW_K = -1.47, 1.146, 1.17  # rear window line: y = RW_Y0 + RW_K * (z - RW_Z0)
_ws = lambda z: WS_Y0 + WS_K * (WS_Z0 - z)
_rw = lambda z: RW_Y0 + RW_K * (z - RW_Z0)
_mid = pchip([
    (-2.11, 1.086), (-2.04, 1.091), (-1.90, 1.099), (-1.72, 1.107), (-1.60, 1.113), (-1.545, 1.119), (-1.505, 1.13),
    (-1.48, _rw(-1.48) - 0.004), (-1.45, _rw(-1.45)), (-1.35, _rw(-1.35)), (-1.25, _rw(-1.25)), (-1.17, _rw(-1.17)),
    (-1.14, 1.536), (-1.11, 1.553), (-1.07, 1.567), (-1.00, 1.578), (-0.90, 1.585), (-0.60, 1.591), (-0.20, 1.593),
    (0.10, 1.592), (0.22, 1.589), (0.31, 1.583), (0.38, 1.572), (0.43, 1.558), (0.465, 1.542), (0.50, _ws(0.50)),
    (0.60, _ws(0.60)), (0.75, _ws(0.75)), (0.90, _ws(0.90)), (0.96, _ws(0.96)), (0.99, 1.0885), (1.015, 1.069),
    (1.04, 1.056), (1.08, 1.047), (1.14, 1.040), (1.30, 1.027), (1.60, 1.006), (1.90, 0.985), (2.115, 0.966),
])
NOSE_C, NOSE_R, NOSE_YC = 2.115, 0.08, 0.886  # top front edge: circle in the side profile
TAIL_C, TAIL_R, TAIL_YC = -2.11, 0.076, 1.010


def Y_TOP(z):
    if z > NOSE_C:
        return NOSE_YC + math.sqrt(max(0.0, NOSE_R ** 2 - (z - NOSE_C) ** 2))
    if z < TAIL_C:
        return TAIL_YC + math.sqrt(max(0.0, TAIL_R ** 2 - (z - TAIL_C) ** 2))
    return _mid(z)


# Plan: half width; the four corners are circles of radius 0.10.
def W(z):
    if z > Z_NOSE - 0.10:
        return W_MAX - 0.10 + math.sqrt(max(0.0, 0.01 - (z - (Z_NOSE - 0.10)) ** 2))
    if z < Z_TAIL + 0.10:
        return W_MAX - 0.10 + math.sqrt(max(0.0, 0.01 - (z - (Z_TAIL + 0.10)) ** 2))
    return W_MAX


# Glasshouse tuck from W (tumblehome), top corner radius, crown, belt crease height.
TUCK = pchip([(2.3, 0.045), (1.15, 0.05), (0.98, 0.075), (0.72, 0.11), (0.47, 0.138), (-1.12, 0.138), (-1.30, 0.118),
              (-1.48, 0.068), (-1.62, 0.05), (-2.3, 0.05)])
R_TOP = pchip([(2.3, 0.045), (1.05, 0.05), (0.47, 0.06), (-1.12, 0.06), (-1.50, 0.045), (-2.3, 0.045)])
CROWN = pchip([(2.3, 0.022), (1.0, 0.026), (0.47, 0.026), (-1.12, 0.026), (-1.5, 0.02), (-2.3, 0.02)])
BELT = pchip([(2.3, 1.005), (-1.15, 1.005), (-1.55, 1.033), (-2.3, 1.04)])
DROP = 0.055  # shoulder crease below the top on the hood and boot


def half_ring(z):
    # Section, left half, bottom centre -> top centre (fixed point count).
    yt, w = Y_TOP(z), W(z)
    ysh = min(BELT(z), yt - DROP)
    ybu = (YB + ysh) / 2 + 0.03
    wt = w - TUCK(z)
    cr = CROWN(z)
    pts = [(0, YB), (w - 0.05, YB), (w, ybu), (w - 0.012, ysh), (wt, yt - cr), (wt * 0.5, yt - cr * 0.27), (0, yt)]
    radii = [0, 0.06, 0.5, 0.028, R_TOP(z), 1.5, 0]
    return rounded(pts, radii, [2, 2, 1, 2, 1, 1], [0, 2, 3, 2, 3, 1, 0])


def stations():
    arc = (0, 15, 30, 45, 60, 72, 82, 90)
    nose = [Z_NOSE - 0.10 + 0.10 * math.sin(math.radians(a)) for a in arc]
    tail = [Z_TAIL + 0.10 - 0.10 * math.sin(math.radians(a)) for a in arc]
    zs = nose + tail + [
        2.05, 1.96, 1.84, 1.66, 1.46, 1.28, 1.15, 1.08, 1.045, 1.015, 0.99, 0.965, 0.92, 0.84, 0.72, 0.60, 0.52, 0.485,
        0.455, 0.425, 0.39, 0.345, 0.29, 0.21, 0.10, -0.15, -0.45, -0.75, -0.98, -1.06, -1.10, -1.135, -1.165, -1.21,
        -1.28, -1.36, -1.43, -1.465, -1.49, -1.515, -1.55, -1.61, -1.72, -1.86, -1.98,
    ]
    out = []
    for z in sorted(set(round(z, 5) for z in zs), reverse=True):
        if not out or out[-1] - z > 1e-4:
            out.append(z)
    return out


def build_body():
    rings = []
    for z in stations():
        h = half_ring(z)
        full = h + [(-x, y) for x, y in reversed(h[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    return K.obj(K.loft(rings, bow0=0.008, bow1=0.012, cap_steps=4), "body", sharp=40)


# ---------------------------------------------------------------- bumpers (swept profiles)
def plan_path(zs, end):
    # Plan outline of the body through zs, round the end (z = end) and back, with outward directions.
    xe = W(end)
    left = [(W(z), z) for z in zs] + [(xe, end), (xe * 0.5, end), (0.0, end)]
    pts = left + [(-x, z) for x, z in reversed(left[:-1])]
    path = []
    front = end > 0
    for i, (x, z) in enumerate(pts):
        a = Vector(pts[max(0, i - 1)])
        b = Vector(pts[min(len(pts) - 1, i + 1)])
        t = (b - a).normalized()
        n = Vector((t.y, -t.x))
        if n.dot(Vector((x, z - (1.0 if front else -1.0)))) < 0:
            n = -n
        path.append(((x, 0.0, z), (n.x, 0, n.y)))
    return path


def build_bumpers():
    # Black wraparound bumpers with a shallow rib round the face; the arch cutter trims their ends.
    fp = [(-0.07, 0.412), (0.022, 0.412), (0.05, 0.44), (0.055, 0.495), (0.044, 0.50), (0.044, 0.522), (0.055, 0.527),
          (0.052, 0.59), (0.03, 0.612), (-0.07, 0.612)]
    front = rounded(fp, [0.01, 0.02, 0.04, 0.004, 0.004, 0.004, 0.004, 0.04, 0.02, 0.01], 1, [1, 2, 2, 0, 0, 0, 0, 2, 2, 1], closed=True)
    rp = [(-0.07, 0.312), (0.03, 0.312), (0.065, 0.355), (0.068, 0.47), (0.057, 0.475), (0.057, 0.497), (0.068, 0.502),
          (0.066, 0.60), (0.045, 0.625), (-0.07, 0.625)]
    rear = rounded(rp, [0.01, 0.025, 0.05, 0.004, 0.004, 0.004, 0.004, 0.04, 0.02, 0.01], 1, [1, 2, 2, 0, 0, 0, 0, 2, 2, 1], closed=True)
    zf = [1.68, 1.84, 1.96, 2.05] + [Z_NOSE - 0.10 + 0.10 * math.sin(math.radians(a)) for a in (0, 30, 55, 72, 84)]
    zr = [-1.46, -1.61, -1.80, -1.98] + [Z_TAIL + 0.10 - 0.10 * math.sin(math.radians(a)) for a in (0, 30, 55, 72, 84)]
    fb = K.obj(K.sweep(plan_path(zf, Z_NOSE), front, col=BUMPER), "bumper_f", sharp=50)
    rb = K.obj(K.sweep(plan_path(zr, Z_TAIL), rear, col=BUMPER), "bumper_r", sharp=50)
    return fb, rb


# ---------------------------------------------------------------- body details
def slope_frame(z0, y0, k, up_forward):
    # Frame on a glass plane through (z0, y0) with side-view slope k (dy/dz magnitude); V runs up the glass.
    a = math.atan(k)
    if up_forward:  # rear window: rises toward +z
        V = Vector((0, math.sin(a), math.cos(a)))
        n = Vector((0, math.cos(a), -math.sin(a)))
    else:  # windscreen: rises toward -z
        V = Vector((0, math.sin(a), -math.cos(a)))
        n = Vector((0, math.cos(a), math.sin(a)))
    return Frame((1, 0, 0), V, -n, origin=(0, y0, z0)), n


def diag(dx, dz):
    d = Vector((dx, 0, dz)).normalized()
    return Frame((-d.z, 0, d.x), (0, 1, 0), d)


def u_of(fr, x, z):
    return fr.U.dot(Vector((x, 0, z)))


# Looks at the boot from above-behind, so one outline can run over the deck and down the tail panel.
BOOT = Frame((1, 0, 0), (0, 1, 1), (0, -1, 1))


def boot_uv(x, y, z):
    return (x, (y + z) / math.sqrt(2))


def _orient(p, n):
    # Matrix taking local +x to the surface normal n (local y stays up-ish), placed at p.
    x = Vector(n).normalized()
    z = x.cross(Vector((0, 1, 0))).normalized()
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = p
    return m


def plate(center, normal):
    # Plain plate, blue strip on the viewer's left (local -z after _orient = viewer's left seen along -normal).
    md = MD()
    md.extend(K.rbox(-0.004, 0.004, -0.056, 0.056, -0.26, 0.26, r=0.006, seg=1, col=0xe6e6e1))
    md.extend(K.rbox(-0.0045, 0.0045, -0.052, 0.052, 0.222, 0.254, r=0.002, seg=1, col=0x2b4c9a))
    return K.transform(md, _orient(Vector(center), normal))


def body_cuts(S):
    glass = ("glass", GLASS)
    rub = ("baked", RUBBER)
    blk = ("baked", 0x18181b)
    paint = ("paint", K.PAINT)
    cuts, cuts2, adds = [], [], MD()
    g0 = GLASS_Y0
    for sx in (1, -1):
        sf = side_frame(sx)
        # Side glass in recesses with a rubber reveal: front door, rear door + fixed quarter light (one opening with a
        # divider), the rear edge raked along the C-pillar.
        fg = rounded([(0.872, g0), (0.385, 1.488), (-0.135, 1.488), (-0.135, g0)], [0.02, 0.07, 0.03, 0.015], 1, [3, 5, 3, 3], closed=True)
        cuts2.append(K.pocket(S, sf, fg, 0.012, glass, rub, rows=10, cols=8))
        rg = rounded([(-0.222, g0), (-0.222, 1.488), (-0.875, 1.488), (-1.125, g0)], [0.015, 0.03, 0.05, 0.02], 1, [3, 3, 4, 3], closed=True)
        cuts2.append(K.pocket(S, sf, rg, 0.012, glass, rub, rows=10, cols=8))
        adds.extend(K.strip(S, sf, [(-0.852, g0 - 0.01), (-0.852, 1.50)], 0.022, 0.006, col=RUBBER, base=-0.012, step=0.08, taper_ends=0))
        # Door shut lines: round the door frames above the belt, down to the sill / arch below it.
        for pts in ([(0.905, 0.385), (0.905, 1.0), (0.40, 1.515), (-0.178, 1.515), (-0.178, 0.385)],
                    [(-0.178, 1.515), (-0.90, 1.515), (-1.16, 1.0), (-1.16, 0.62)]):
            cuts.append(K.groove(S, sf, pts, step=0.11))
        # Black sill band between the arches, rub strip along the doors.
        cuts.append(K.pocket(S, sf, rrect(-0.90, 1.10, 0.312, 0.392, 0.01), 0.003, blk, blk, rows=4, cols=14))
        adds.extend(K.strip(S, sf, [(1.085, 0.565), (-0.88, 0.565)], 0.034, 0.009, col=BLACK, step=0.1))
        # Flush pull handles in shallow finger recesses.
        for z in (-0.07, -0.99):
            cuts.append(K.pocket(S, sf, rrect(z - 0.075, z + 0.075, 0.918, 0.982, 0.025), 0.006, paint, paint, rows=5, cols=6))
            p, n = sf.on(S, z, 0.952)
            hd = K.rbox(-0.008, 0.008, -0.014, 0.014, -0.062, 0.062, r=0.007, seg=1, col=BLACK)
            adds.extend(K.transform(hd, _orient(p + n * 0.001, n)))
        # Side repeater on the front wing.
        cuts2.append(K.pocket(S, sf, rrect(1.955, 2.015, 0.735, 0.765, 0.012), 0.006, ("baked", 0xe8962e), blk, rows=4, cols=4))

        # Tail lamp: wraps the rear corner; red with reversing white and amber at the inner end, ribbed.
        df = diag(-0.55 * sx, 0.835)
        ui, uo = sorted((u_of(df, 0.335 * sx, Z_TAIL), u_of(df, W_MAX * sx, -2.085)))
        inner_lo = sx < 0  # which end of the u range is the inner (plate) end
        cuts.append(K.pocket(S, df, rrect(ui, uo, 0.688, 0.905, 0.025), 0.012, ("lens_rear", 0xffffff), blk, rows=12, cols=10))
        a0, a1 = (ui + 0.012, ui + 0.135) if inner_lo else (uo - 0.135, uo - 0.012)
        cuts2.append(K.pocket(S, df, rrect(a0, a1, 0.80, 0.892, 0.01), 0.016, ("baked", 0xe0902e), blk, rows=5, cols=5))
        cuts2.append(K.pocket(S, df, rrect(a0, a1, 0.70, 0.79, 0.01), 0.016, ("baked", 0xe8e6e1), blk, rows=5, cols=5))
        r0, r1 = (a1 + 0.012, uo - 0.012) if inner_lo else (ui + 0.012, a0 - 0.012)
        for y in (0.762, 0.832):
            cuts2.append(K.groove(S, df, [(r0, y), (r1, y)], width=0.006, depth=0.017, step=0.06))

        # Headlamp: rectangular, chrome reflector housing round a big lens; amber indicator wraps the corner.
        cuts2.append(K.pocket(S, FRONT, rrect(*sorted((0.44 * sx, 0.795 * sx)), 0.648, 0.814, 0.016), 0.018,
                              ("baked", 0xb4b9c0), ("baked", 0x3a3d43), rows=8, cols=10))
        cuts2.append(K.pocket(S, FRONT, rrect(*sorted((0.458 * sx, 0.70 * sx)), 0.662, 0.800, 0.012), 0.026,
                              ("lens_front", 0xffffff), ("baked", 0x8d939b), rows=6, cols=8))
        cuts2.append(K.pocket(S, FRONT, rrect(*sorted((0.712 * sx, 0.78 * sx)), 0.662, 0.800, 0.012), 0.024,
                              ("lens_front", 0xffffff), ("baked", 0x8d939b), rows=6, cols=5))
        hf = diag(-0.6 * sx, -0.8)
        ua, ub = sorted((u_of(hf, 0.82 * sx, Z_NOSE), u_of(hf, (W_MAX - 0.01) * sx, Z_NOSE - 0.085)))
        cuts.append(K.pocket(S, hf, rrect(ua, ub, 0.665, 0.80, 0.014), 0.012, ("baked", 0xdf8a2a), blk, rows=6, cols=5))
    cuts.append(K.groove(S, side_frame(-1), circle(-1.62, 0.875, 0.062, 28), closed=True, step=0.02))  # fuel flap

    # Black band across the nose behind the lamps and grille; the grille is a deeper slatted recess.
    cuts.append(K.pocket(S, FRONT, rrect(-0.80, 0.80, 0.632, 0.83, 0.02), 0.006, ("baked", 0x161618), ("baked", 0x161618), rows=6, cols=20))
    cuts2.append(K.pocket(S, FRONT, rrect(-0.41, 0.41, 0.648, 0.814, 0.012), 0.024, ("baked", 0x0c0c0d), ("baked", 0x161618), rows=6, cols=12))
    for y in (0.676, 0.707, 0.738, 0.769):
        adds.extend(K.strip(S, FRONT, [(-0.395, y), (0.395, y)], 0.013, 0.014, col=0x2e2f33, base=-0.024, step=0.2, taper_ends=0))
    # Two slim intakes in the valance under the bumper.
    for sx in (1, -1):
        cuts.append(K.pocket(S, FRONT, rrect(*sorted((0.06 * sx, 0.40 * sx)), 0.338, 0.378, 0.016), 0.016, ("baked", DARK), ("baked", BLACK), rows=4, cols=8))

    # Windscreen with a black cowl under it, parked wipers.
    wf, _ = slope_frame(WS_Z0, WS_Y0, WS_K, False)
    ws = rounded([(-0.77, 0.035), (0.77, 0.035), (0.69, 0.635), (-0.69, 0.635)], [0.05, 0.05, 0.08, 0.08], 1, 5, closed=True)
    cuts2.append(K.pocket(S, wf, ws, 0.012, glass, rub, rows=11, cols=10))
    cuts.append(K.pocket(S, wf, rrect(-0.80, 0.80, -0.072, 0.028, 0.02), 0.006, ("baked", BLACK), ("baked", BLACK), rows=6, cols=16))
    for x0, x1, v in ((-0.66, -0.04, 0.06), (0.06, 0.68, 0.052)):
        adds.extend(K.strip(S, wf, [(x0, v), (x1, v + 0.028)], 0.016, 0.012, col=0x111113, base=0.0, step=0.11))
    # Rear window (sticker area kept clear: no wiper on this car).
    rf, _ = slope_frame(RW_Z0, RW_Y0, RW_K, True)
    rw = rounded([(-0.745, 0.038), (0.745, 0.038), (0.675, 0.47), (-0.675, 0.47)], [0.05, 0.05, 0.07, 0.07], 1, 5, closed=True)
    cuts2.append(K.pocket(S, rf, rw, 0.012, glass, rub, rows=10, cols=10))

    # Hood shut line, from the cowl round the nose and back.
    hood = [(0.80, 1.075), (0.838, 1.12), (0.84, 1.80), (0.835, 2.08), (0.80, 2.155), (0.6, 2.166), (0.0, 2.168)]
    hood = hood + [(-x, z) for x, z in reversed(hood[:-1])]
    cuts.append(K.groove(S, TOP, hood, step=0.1))

    # Boot lid: over the deck, down the tail panel and between the lamps to the bumper.
    zt = Z_TAIL - 0.004
    lid3 = [(0.0, Y_TOP(-1.535) - 0.01, -1.535), (0.74, Y_TOP(-1.535) - 0.02, -1.535), (0.78, Y_TOP(-1.58) - 0.02, -1.58),
            (0.78, Y_TOP(-2.06) - 0.02, -2.06), (0.78, Y_TOP(-2.14) - 0.015, -2.14), (0.78, Y_TOP(-2.172) - 0.01, -2.172),
            (0.78, 0.985, zt), (0.78, 0.93, zt), (0.315, 0.925, zt), (0.315, 0.655, zt), (0.0, 0.655, zt)]
    lid = [boot_uv(*p) for p in lid3]
    lid = lid + [(-u, v) for u, v in reversed(lid[1:-1])]
    lid = rounded(lid, [0.0, 0.04, 0.03, 0.0, 0.0, 0.0, 0.0, 0.03, 0.02, 0.02, 0.0, 0.02, 0.02, 0.03, 0.0, 0.0, 0.0, 0.0, 0.03, 0.04],
                  1, 1, closed=True)
    cuts.append(K.groove(S, BOOT, lid, closed=True, step=0.09))
    # Plate recess on the lid, plate inside.
    cuts.append(K.pocket(S, REAR, rrect(-0.285, 0.285, 0.69, 0.875, 0.02), 0.012, paint, paint, rows=6, cols=8))
    p, n = REAR.on(S, 0.0, 0.78)
    adds.extend(plate(p - n * 0.008, n))
    # Small lid handle / lock bar above the plate.
    cuts.append(K.pocket(S, REAR, rrect(-0.11, 0.11, 0.888, 0.906, 0.008), 0.005, ("baked", BLACK), ("baked", BLACK), rows=4, cols=6))
    return cuts, cuts2, adds


def bumper_cuts(fb, rb):
    F, R = K.Surf(fb), K.Surf(rb)
    adds = MD()
    p, _ = FRONT.on(F, 0.0, 0.54)
    adds.extend(plate(Vector((0.0, 0.51, p.z + 0.003)), Vector((0, 0, 1))))
    for sx in (1, -1):
        # Rear bumper reflectors near the corners.
        p, n = REAR.on(R, 0.70 * sx, 0.56)
        adds.extend(K.transform(K.rbox(-0.003, 0.003, -0.011, 0.011, -0.07, 0.07, r=0.004, seg=1, col=0x8c1d22), _orient(p, n)))
    return [], adds


def arch_cutter():
    md = MD()
    for sx in (1, -1):
        for zc in WHEEL_Z:
            ring0, ring1 = [], []
            for i in range(48):
                a = 2 * math.pi * i / 48
                y, z = WHEEL_R + ARCH_R * math.sin(a), zc + ARCH_R * math.cos(a)
                ring0.append((0.52 * sx, y, z))
                ring1.append((1.3 * sx, y, z))
            md.extend(K.loft([ring0, ring1], mat="baked", col=0x101012, cap_steps=1))
    return md


def build_wheel(sx):
    # Painted steel wheel (silver) with vent holes, four nuts and a small chrome hubcap; 13-inch-ish proportions.
    md = MD()
    tyre = [(0.200, -0.088), (0.226, -0.098), (0.284, -0.101), (0.315, -0.093), (0.328, -0.072), (WHEEL_R, -0.04),
            (0.331, 0.0), (WHEEL_R, 0.04), (0.328, 0.072), (0.315, 0.093), (0.284, 0.101), (0.226, 0.098), (0.200, 0.088)]
    t = K.lathe(tyre, 20, col=0x262528, ref=(5, (0, 1)))
    for i, f in enumerate(t.f):
        c = sum((t.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) > 0.323:
            t.c[i] = 0x1c1c1e
    md.extend(t)
    rim = [(0.200, 0.088), (0.193, 0.084), (0.188, 0.067), (0.172, 0.058), (0.150, 0.060), (0.108, 0.062),
           (0.100, 0.069), (0.082, 0.073), (0.0, 0.074)]
    r = K.lathe(rim, 20, col=0xb9bdc4, ref=(5, (1, 0)))
    for i, f in enumerate(r.f):
        c = sum((r.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) < 0.098:
            r.c[i] = 0x3a3c41
    md.extend(r)
    md.extend(K.lathe([(0.200, -0.088), (0.0, -0.088)], 12, col=DARK, ref=(0, (-1, 0))))
    for k in range(4):  # wheel nuts round the hubcap
        a = 2 * math.pi * (k + 0.5) / 4
        nut = K.lathe([(0.010, 0.070), (0.010, 0.085), (0.0, 0.088)], 6, col=0xc8ccd2, ref=(0, (0, 1)))
        md.extend(K.transform(nut, Matrix.Translation((0, 0.068 * math.cos(a), 0.068 * math.sin(a)))))
    md.extend(K.lathe([(0.0, 0.094), (0.024, 0.092), (0.040, 0.084), (0.046, 0.072)], 14, col=0xd5d8dd, ref=(0, (1, 0))))
    w = K.obj(md, "wheel", closed=False, sharp=40)
    S = K.Surf(w)
    fr = Frame((0, 0, 1), (0, 1, 0), (-1, 0, 0))
    holes = []
    for k in range(8):  # vent holes in the dish
        a = 2 * math.pi * (k + 0.5) / 8
        cz, cy = 0.129 * math.cos(a), 0.129 * math.sin(a)
        hole = []
        for i in range(10):
            b = 2 * math.pi * i / 10
            r1, r2 = 0.019 * math.cos(b), 0.016 * math.sin(b)  # radial x tangential half-axes
            hole.append((cz + r1 * math.cos(a) - r2 * math.sin(a), cy + r1 * math.sin(a) + r2 * math.cos(a)))
        holes.append(K.pocket(S, fr, hole, 0.012, ("baked", 0x0b0b0c), ("baked", 0x55585e), rows=5, cols=3, out=0.02))
    K.cut(w, holes, use_self=False)
    if sx < 0:
        w.data.transform(Matrix.Scale(-1, 4, Vector((1, 0, 0))))
        w.data.flip_normals()
    return w


def build_interior():
    rings = []
    for z in (0.985, 0.85, 0.65, 0.50, 0.40, 0.22, -0.95, -1.09, -1.20, -1.32, -1.43):
        yt, w = Y_TOP(z), W(z)
        half = [(0, 0.76), (w - 0.07, 0.76), (w - 0.06, min(BELT(z), yt - 0.1)), (w - TUCK(z) - 0.05, yt - 0.068), (0, yt - 0.05)]
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    shell = K.obj(K.loft(rings, mat="interior", col=0xffffff, cap_steps=1), "interior")
    shell.data.flip_normals()  # seen from the inside only
    md = MD()
    seat, seat2 = 0x4a443e, 0x3d3833
    tilt = lambda z0, y0, deg: Matrix.Translation((0, y0, z0)) @ Matrix.Rotation(math.radians(deg), 4, "X")
    for sx in (1, -1):
        x0, x1 = sorted((0.16 * sx, 0.64 * sx))
        md.extend(K.rbox(x0, x1, 0.78, 0.965, 0.03, 0.50, r=0.05, seg=1, col=seat))
        back = K.rbox(x0 + 0.02, x1 - 0.02, 0.0, 0.50, -0.085, 0.06, r=0.05, seg=1, col=seat)
        md.extend(K.transform(back, tilt(-0.03, 0.94, -12)))
        hr = K.rbox(x0 + 0.11, x1 - 0.11, 0.0, 0.14, -0.06, 0.04, r=0.035, seg=1, col=seat2)
        md.extend(K.transform(hr, tilt(-0.13, 1.39, -12)))
    md.extend(K.rbox(-0.74, 0.74, 0.78, 0.95, -0.98, -0.52, r=0.05, seg=1, col=seat))
    rb = K.rbox(-0.72, 0.72, 0.0, 0.46, -0.075, 0.075, r=0.05, seg=1, col=seat)
    md.extend(K.transform(rb, tilt(-1.04, 0.93, -18)))
    md.extend(K.rbox(-0.80, 0.80, 1.08, 1.11, -1.45, -1.16, r=0.01, seg=1, col=0x232326))  # parcel shelf
    md.extend(K.rbox(-0.84, 0.84, 0.86, 1.035, 0.72, 0.99, r=0.05, seg=1, col=0x232428))  # dash
    md.extend(K.rbox(0.18, 0.62, 0.98, 1.06, 0.70, 0.80, r=0.03, seg=1, col=0x1c1c1f))  # instrument hood
    md.extend(K.rbox(-0.085, 0.085, 0.76, 0.90, 0.12, 0.74, r=0.03, seg=1, col=0x232428))  # console
    sw = K.lathe([(0.18, -0.013), (0.195, 0.0), (0.18, 0.013), (0.165, 0.0)], 20, col=0x1a1a1d)
    md.extend(K.transform(sw, Matrix.Translation((0.40, 1.10, 0.62)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(25), 4, "Z")))
    hub = K.lathe([(0.0, -0.03), (0.05, -0.03), (0.05, 0.0), (0.0, 0.0)], 10, col=0x1a1a1d)
    md.extend(K.transform(hub, Matrix.Translation((0.40, 1.10, 0.62)) @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Rotation(math.radians(25), 4, "Z")))
    return shell, K.obj(md, "cabin", closed=False)


def build_mirrors():
    mm = MD()
    # Door mirrors: small stalk out of the window's front corner, then a rounded 80s-style rectangular housing; the
    # last ring sets the body's width (x = 1.065).
    for sx in (1, -1):
        rings = []
        for x, zc, yc, hz, hy, r in ((0.885, 0.79, 1.075, 0.04, 0.03, 0.015), (0.94, 0.775, 1.085, 0.028, 0.022, 0.01),
                                     (0.962, 0.762, 1.10, 0.042, 0.052, 0.025), (0.975, 0.755, 1.105, 0.052, 0.064, 0.032),
                                     (1.045, 0.752, 1.105, 0.052, 0.064, 0.032), (1.065, 0.758, 1.10, 0.04, 0.05, 0.024)):
            sec = rrect(zc - hz, zc + hz, yc - hy, yc + hy, r, 2)
            rings.append([(x * sx, y, z) for z, y in sec])
        mm.extend(K.loft(rings, mat="baked", col=BLACK, cap_steps=2))
        gx0, gx1 = sorted((0.985 * sx, 1.052 * sx))
        mm.extend(K.rbox(gx0, gx1, 1.05, 1.16, 0.697, 0.705, r=0.004, seg=1, col=0x39414a))
    return K.obj(mm, "mirrors", sharp=50)


def build_exhaust():
    pipe = K.lathe([(0.0, -0.20), (0.026, -0.20), (0.026, 0.0), (0.020, 0.0), (0.020, -0.03), (0.0, -0.03)], 14, col=0x3b3c40, ref=(1, (0, 1)))
    return K.transform(pipe, Matrix.Translation((-0.50, 0.30, -2.07)) @ Matrix.Rotation(math.radians(90), 4, "Y"))


# ---------------------------------------------------------------- donor parts (livery + passenger)
def import_donor():
    # Imported before make_materials, so the donor body's own materials (paint, glass...) can be purged and our names
    # stay exact.
    bpy.ops.import_scene.gltf(filepath=DONOR)
    for o in list(bpy.data.objects):
        if o.name not in DONOR_PARTS:
            bpy.data.objects.remove(o)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)
    return [bpy.data.objects[n] for n in DONOR_PARTS]


def game_verts(o):
    return [Vector((v.x, v.z, -v.y)) for v in (o.matrix_world @ p.co for p in o.data.vertices)]


def seat_rack(S, donors):
    # Lower (or raise) box + rack so the rack's feet sit 3 mm into the new roof; returns the rack top y.
    rack = bpy.data.objects["roof_rack"]
    gv = game_verts(rack)
    ymin = min(v.y for v in gv)
    feet = [v for v in gv if v.y < ymin + 0.004]
    gap = min(v.y - TOP.on(S, v.x, v.z)[0].y for v in feet)
    dy = -gap - 0.003
    for o in donors[:2]:
        o.location.z += dy
    print(f"[sedan] rack shifted {dy:+.4f}", flush=True)
    return max(v.y for v in gv) + dy


def export(objs, path):
    # carkit's export with texcoords and images on, for the donor parts' atlas.
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
        export_texcoords=True, export_normals=True, export_vertex_color="ACTIVE", export_cameras=False,
        export_lights=False, export_extras=False, export_image_format="AUTO",
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_color_quantization=8,
    )


def shot(tag, eye, target=(0, 0.85, 0.0), lens=70):
    sc = bpy.context.scene
    cam = sc.camera
    cam.data.lens = lens
    tgt = K.GAME_TO_BL @ Vector(target)
    cam.location = K.GAME_TO_BL @ Vector(eye)
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(RENDER_DIR, f"sedan_{tag}.png")
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    donors = import_donor()
    K.make_materials(GLASS)
    assert all(n in bpy.data.materials for n in K.MAT_NAMES)
    body = build_body()
    S = K.Surf(body)
    fb, rb = build_bumpers()
    cuts, cuts2, adds = body_cuts(S)
    cf, badds = bumper_cuts(fb, rb)
    surfs = [S, K.Surf(fb), K.Surf(rb)]
    adds.extend(badds)
    adds.extend(build_exhaust())
    rf, rn = slope_frame(RW_Z0, RW_Y0, RW_K, True)
    rear_p, rear_n = rf.on(S, 0.0, 0.34)
    rack_top = seat_rack(S, donors)
    print("[sedan] body before cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts)
    print("[sedan] after cuts", K.tri_count([body]), flush=True)
    K.cut(body, cuts2)
    print("[sedan] after cuts2", K.tri_count([body]), flush=True)
    K.cut(body, [arch_cutter()])
    K.cut(fb, [arch_cutter()])
    K.cut(rb, [arch_cutter()])
    under = K.obj(K.rbox(-0.62, 0.62, 0.22, 0.70, -1.95, 1.95, r=0.02, seg=1, col=0x0e0e10), "under")
    details = K.obj(adds, "details", closed=False, sharp=40)
    shell, cabin = build_interior()
    parts = [body, fb, rb, under, details, shell, cabin, build_mirrors()]
    print("[sedan] tris per part", {o.name: K.tri_count([o]) for o in parts}, flush=True)
    md = K.join(parts, "body")
    for o in parts:
        bpy.data.objects.remove(o)
    body = K.obj(md, "body", closed=False, sharp=40)
    wheels = []
    for name, sx, z in (("wheel_FL", 1, WHEEL_Z[0]), ("wheel_FR", -1, WHEEL_Z[0]), ("wheel_RL", 1, WHEEL_Z[1]), ("wheel_RR", -1, WHEEL_Z[1])):
        w = build_wheel(sx)
        w.name = w.data.name = name
        w.location = Vector((sx * WHEEL_X, WHEEL_R, z))
        wheels.append(w)
    for o in [body] + wheels:
        K.shade(o)
    K.keep_normals(body, surfs)
    K.bake_colors([body] + wheels)
    socks = [
        K.empty("socket_roof", (0, rack_top, -0.322)),
        K.empty("socket_mirror", (0, 1.484, 0.363)),
        K.empty("socket_rear", rear_p + rear_n * 0.014, math.atan2(rear_n.y, -rear_n.z)),
        K.empty("socket_horn", (0, 0.398, 2.011)),
    ]
    objs = [body] + wheels + socks
    print(f"[sedan] tris body {K.tri_count([body])} wheels {K.tri_count(wheels)} donors {K.tri_count(donors)} total {K.tri_count(objs + donors)}", flush=True)
    for e in socks:
        print("[sedan]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)
    K.to_blender(objs)
    export(objs + donors, OUT)
    print(f"[sedan] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "sedan_v2.blend"))
        K.studio([], RENDER_DIR, "sedan", paint_hex=0x5a9be8)
        pas = bpy.data.objects["passenger"]
        pas.hide_render = True
        shot("q_front", (7.4, 4.3, 6.6), lens=70)
        shot("side", (13.0, 0.95, 0.0), target=(0, 0.85, 0.0), lens=85)
        shot("q_rear", (-7.4, 4.3, -6.8), lens=70)
        shot("chase", (0.0, 3.0, -7.5), target=(0, 0.9, 0.3), lens=50)
        for o in donors[:2]:
            o.hide_render = True
        shot("detail", (3.2, 1.45, 4.6), target=(0.35, 0.85, 1.1), lens=50)
        shot("detail_rear", (-2.9, 1.6, -4.4), target=(-0.3, 0.85, -1.3), lens=50)
        pas.hide_render = False
        shot("passenger", (-3.6, 1.6, 2.6), target=(-0.3, 1.1, 0.4), lens=50)


main()
