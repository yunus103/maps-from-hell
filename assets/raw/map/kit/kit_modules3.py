# Round-8 modules: the neighbourhood mechanic (OTO TAMİR ground floor with an open bay), and street clutter
# (parked scooters, İETT bus stop + shelter, plastic chair sets, bread-crate stacks, LPG cylinder cart).
# Same conventions as kit_modules.py: lot modules have their origin ground-front-left, facade on y = 0 facing -y;
# props are centred on their footprint.
import math
from mathutils import Vector, Matrix
from kit_lib import G, Fr, F0, icon_rect, word_rect
from kit_modules import GF, D, SKIRT, hsh, tint_for, wall_holes, plain, reveal, glass, sash, make_grime, hang_sign
from kit_modules2 import car_body, tyre, p_tyre_stack, drum

MECH_FRONT = {6: "teal_dark", 8: "blue"}


def mechanic_shop(W):
    """Neighbourhood car repair: wide open bay with the shutter rolled up, a car nosing out with its bonnet up,
    painted workshop interior, tyres hung on the pier, oil cans on a rack, tyre stacks and jerrycans outside."""
    name = f"mech{W}"
    g = G(glob=True, ao=True, tint=tint_for(name))
    F = F0
    fr = MECH_FRONT[W]
    b0, b1, bz = 1.0, W - 1.55, 2.75           # bay (lintel low enough for a readable fascia board over it)
    d0, d1, dz = W - 1.25, W - 0.3, 2.45       # glazed office door
    g.grime = make_grime([], [F], [(bz + 0.1, 1.0, 0.35)])
    wall_holes(g, F, 0, W, SKIRT, GF, [(b0, b1, 0.0, bz), (d0, d1, 0.05, dz)], fr)
    g.grime = None
    k = dict(skip=("back",))
    g.fbox(F, 0, b0 - 0.1, SKIRT, 0.45, 0, 0.05, "concrete", shade=0.8, **k)
    g.fbox(F, b1 + 0.1, d0 - 0.08, SKIRT, 0.45, 0, 0.05, "concrete", shade=0.8, **k)
    # bay frame: steel posts, lintel, the rolled-up shutter in its coil box
    for a in (b0 - 0.1, b1):
        g.fbox(F, a, a + 0.1, 0, bz, 0, 0.07, "steel", **k)
    g.fbox(F, b0 - 0.12, b1 + 0.12, bz, bz + 0.12, 0, 0.09, "steel", **k)
    g.fbox(F, b0, b1, bz - 0.38, bz, -0.05, 0.2, "metal_light", shade=0.9)
    g.fbox(F, b0, b1, bz - 0.42, bz - 0.36, 0.0, 0.05, "metal", **k)
    # workshop interior: oily floor, dark side walls and ceiling, painted back wall card, tube light
    dp = 4.2
    g.face([F.p(b0, 0.01, 0), F.p(b1, 0.01, 0), F.p(b1, 0.01, -dp), F.p(b0, 0.01, -dp)], "metal", (0, 0, 1), glob=False, shade=0.85)
    g.face([F.p(b0, 0, 0), F.p(b0, 0, -dp), F.p(b0, bz, -dp), F.p(b0, bz, 0)], "concrete", tuple(F.u), glob=False, shade=0.5)
    g.face([F.p(b1, 0, 0), F.p(b1, 0, -dp), F.p(b1, bz, -dp), F.p(b1, bz, 0)], "concrete", tuple(-F.u), glob=False, shade=0.5)
    g.face([F.p(b0, bz, 0), F.p(b1, bz, 0), F.p(b1, bz, -dp), F.p(b0, bz, -dp)], "concrete", (0, 0, -1), glob=False, shade=0.32)
    g.k2([F.p(b0, 0, -dp), F.p(b1, 0, -dp), F.p(b1, 2.6, -dp), F.p(b0, 2.6, -dp)], "int_garage", tuple(F.n), shade=1.5)
    g.face([F.p(b0, 2.6, -dp), F.p(b1, 2.6, -dp), F.p(b1, bz, -dp), F.p(b0, bz, -dp)], "concrete", tuple(F.n), glob=False, shade=0.4)
    g.box(*sorted((F.p(b0 + 0.5, 0, -1.6)[0], F.p(b1 - 0.5, 0, -1.6)[0])), 1.5, 1.6, bz - 0.1, bz - 0.04, "lamp")
    # pegboard with tools on the left interior wall
    Lw = Fr((b0 + 0.01, 0, 0), (0, 1, 0))
    g.fbox(Lw, 0.6, 2.6, 1.1, 2.1, 0, 0.02, "wood_light", skip=("back",), glob=False)
    for i in range(7):
        a = 0.75 + i * 0.27
        g.fbox(Lw, a, a + 0.05, 1.35 + (i % 3) * 0.12, 1.95, 0.02, 0.05, ("red", "metal", "steel", "yellow")[i % 4], glob=False)
    # the customer's car nosing out of the bay, bonnet up
    cx = (b0 + b1) / 2
    start = len(g.v)
    car_body(g, ("red", "fabric_blue")[W % 4 == 0])
    R = Matrix.Rotation(-math.pi / 2, 3, "Z")   # nose (+x) -> -y, the street
    g.xform(start, lambda v: R @ v + Vector((cx, 1.25, 0.0)))
    nose_y = 1.25 - 2.0
    hinge = Vector((cx, nose_y + 1.25, 0.84))
    st = len(g.v)
    g.fbox(Fr((cx - 0.75, nose_y + 0.15, 0), (1, 0, 0)), 0, 1.5, 0.84, 0.88, -1.1, 0, ("red", "fabric_blue")[W % 4 == 0], glob=False)
    Rb = Matrix.Rotation(math.radians(-62), 3, "X")
    g.xform(st, lambda v: hinge + Rb @ (v - hinge))
    g.beam((cx + 0.6, nose_y + 0.55, 0.84), (cx + 0.6, nose_y + 0.62, 1.55), 0.025, 0.025, "metal")
    g.ground_shadow(cx, nose_y + 0.4, 0.95, 0.75, 0.0, 0.7)       # oil stain
    # left pier: tyres hung on hooks, fan belts
    for i, z in enumerate((1.25, 2.05)):
        x, y, _ = F.p(0.5, 0, 0.12)
        g.wheel((x, y, z), 0.3, 0.1, 12, "black", axis="y")
        g.cyl(x, y + 0.01, z - 0.12, z + 0.12, 0.13, 8, "steel", rot=0)
        g.box(x - 0.02, x + 0.02, -0.05, 0, z + 0.25, z + 0.36, "metal")
    for i in range(3):
        x, y, _ = F.p(0.18 + i * 0.12, 0, 0.03)
        g.torus((x, y - 0.02, 2.75), 0.09, 0.012, 8, 3, "black")
    # hanging exhaust / parts rail over the bay mouth
    for i in range(4):
        x = b0 + 0.4 + i * (b1 - b0 - 0.8) / 3
        p = F.p(x, 0, 0.35)
        g.beam((p[0], p[1], bz - 0.45), (p[0], p[1], bz - 0.75 - 0.1 * (i % 2)), 0.012, 0.012, "metal")
        if i % 2:
            g.beam((p[0] - 0.25, p[1], bz - 0.85), (p[0] + 0.25, p[1], bz - 0.75), 0.07, 0.07, "steel")
        else:
            g.wheel((p[0], p[1], bz - 0.95), 0.19, 0.03, 10, "steel", axis="y")
    # office door
    reveal(g, F, d0, d1, 0.05, dz, 0.18, fr)
    g.face([F.p(d0, 0.05, -0.18), F.p(d1, 0.05, -0.18), F.p(d1, 0.95, -0.18), F.p(d0, 0.95, -0.18)], "metal", tuple(F.n), glob=False)
    glass(g, F, d0 + 0.05, d1 - 0.05, 0.95, dz - 0.05, -0.17, "shopGlass")
    sash(g, F, d0, d1, 0.95, dz, -0.16, "steel", split=0, vbars=0)
    # oil can rack between bay and door
    rx = (b1 + d0) / 2
    for j, z in enumerate((0.05, 0.6, 1.15)):
        g.fbox(F, rx - 0.32, rx + 0.32, z, z + 0.03, 0.02, 0.32, "metal", glob=False)
        for i in range(3):
            c = ("red", "yellow", "green_dark", "blue")[(i + j) % 4]
            g.fbox(F, rx - 0.27 + i * 0.19, rx - 0.12 + i * 0.19, z + 0.03, z + 0.3, 0.06, 0.18, c, glob=False)
    g.fbox(F, rx - 0.34, rx - 0.31, 0, 1.5, 0.02, 0.32, "metal", glob=False)
    g.fbox(F, rx + 0.31, rx + 0.34, 0, 1.5, 0.02, 0.32, "metal", glob=False)
    # fascia: trade board on a steel band, trim cap (the game mounts the name board above it); the narrow unit is
    # a body shop so two mechanics never read identical
    g.fbox(F, 0.15, W - 0.15, bz + 0.12, 3.44, 0, 0.12, "metal", **k)
    sw_ = min(W - 0.8, 4.4)
    g.sign(F.p(W / 2, (bz + 0.12 + 3.44) / 2, 0.121), tuple(F.u), sw_, sw_ / 8.0,
           word_rect("OTO TAMİR" if W >= 8 else "KAPORTA"))
    g.fbox(F, -0.05, W + 0.05, 3.44, 3.6, 0, 0.2, "trim", **k)
    hang_sign(g, F, W - 0.14, 3.95, "wrench", arm=1.15)
    # side + back walls
    plain(g, Fr((0, D, 0), (0, -1, 0)), 0, D, SKIRT, GF, "cream", 0.92)
    plain(g, Fr((W, 0, 0), (0, 1, 0)), 0, D, SKIRT, GF, "cream", 0.92)
    plain(g, Fr((W, D, 0), (-1, 0, 0)), 0, W, SKIRT, GF, "cream", 0.85)
    # sidewalk spill: tyre stacks by the pier, jerrycans and a drum by the door
    g.glob = False
    for i, (x, n) in enumerate(((0.45, 5), (1.05, 3))):
        g.merge(p_tyre_stack(n, hsh(name, i)), lambda v, x=x: v + Vector(F.p(x, 0, 0.55)))
    x, y, _ = F.p(d1 - 0.1, 0, 0.45)
    drum(g, x, y, 0.0, "blue")
    for i, c in enumerate(("red", "green_dark")):
        x, y, _ = F.p(d0 - 0.2 + i * 0.36, 0, 0.25)
        g.box(x - 0.15, x + 0.15, y - 0.08, y + 0.08, 0, 0.42, c)
        g.box(x - 0.06, x + 0.06, y - 0.03, y + 0.03, 0.42, 0.5, c)
    return g


def roof_sign(word="OTO TAMİR", w=7.2):
    """Free-standing rooftop board on two steel legs, origin at its foot centre on the roof, facing -y."""
    g = G(glob=False, ao=True)
    h = w / 8.0
    for x in (-w * 0.3, w * 0.3):
        g.box(x - 0.06, x + 0.06, -0.06, 0.06, 0.0, 0.95, "steel")
        g.beam((x, 0.0, 0.1), (x, 0.7, 0.0), 0.05, 0.05, "steel")   # back strut
    g.box(-w / 2 - 0.08, w / 2 + 0.08, -0.04, 0.06, 0.85, 0.95 + h + 0.08, "metal")
    g.sign((0.0, -0.045, 0.95 + h / 2 + 0.04), (1, 0, 0), w, h, word_rect(word))
    return g


# ------------------------------------------------------------------ street clutter
SCOOTER_COLS = ["red", "blue", "white", "mustard", "green_dark", "black"]


def p_scooter(col="red", box=True):
    """Parked step-through moped on its side stand (length along x, front +x), courier top box optional."""
    g = G()
    for x in (-0.62, 0.62):
        g.wheel((x, 0, 0.24), 0.2, 0.07, 12, "black", axis="y")
        g.cyl(x, 0, 0.17, 0.31, 0.07, 6, "steel")
    # rear body shell over the rear wheel, floorboard, leg shield, front fork, headset
    g.prism([(-0.85, -0.17, 0.32), (-0.2, -0.15, 0.3), (-0.2, 0.15, 0.3), (-0.85, 0.17, 0.32)],
            [(-0.92, -0.14, 0.62), (-0.15, -0.13, 0.66), (-0.15, 0.13, 0.66), (-0.92, 0.14, 0.62)], col)
    g.box(-0.25, 0.32, -0.15, 0.15, 0.24, 0.3, "metal")
    g.prism([(0.3, -0.2, 0.28), (0.42, -0.2, 0.28), (0.42, 0.2, 0.28), (0.3, 0.2, 0.28)],
            [(0.4, -0.2, 0.95), (0.5, -0.2, 0.95), (0.5, 0.2, 0.95), (0.4, 0.2, 0.95)], col)
    g.beam((0.62, 0, 0.24), (0.5, 0, 1.0), 0.05, 0.05, "metal")
    g.box(0.44, 0.6, -0.11, 0.11, 0.98, 1.1, col)
    g.beam((0.52, -0.36, 1.1), (0.52, 0.36, 1.1), 0.03, 0.03, "metal")
    g.box(0.6, 0.64, -0.07, 0.07, 0.98, 1.06, "lamp")
    g.prism([(-0.7, -0.15, 0.66), (-0.18, -0.15, 0.68), (-0.18, 0.15, 0.68), (-0.7, 0.15, 0.66)],
            [(-0.72, -0.14, 0.76), (-0.2, -0.14, 0.75), (-0.2, 0.14, 0.75), (-0.72, 0.14, 0.76)], "black")
    g.cyl(0.62, 0, 0.42, 0.45, 0.22, 10, col, r1=0.18)   # front mudguard
    if box:
        g.box(-1.02, -0.6, -0.21, 0.21, 0.7, 1.08, "red")
        g.box(-1.03, -0.59, -0.22, 0.22, 1.06, 1.1, "white")
    g.box(-0.95, -0.82, -0.08, 0.08, 0.5, 0.56, "red")   # tail light
    R = Matrix.Rotation(math.radians(5), 3, "X")
    g.xform(0, lambda v: R @ v)
    g.ground_shadow(0, 0.02, 1.0, 0.32)
    return g


def p_bus_stop():
    """İETT stop pole: steel pole, the blue DURAK plate (kit2 'durak') on both faces, timetable box."""
    g = G()
    g.cyl(0, 0, 0, 2.95, 0.045, 8, "steel")
    g.cyl(0, 0, 0, 0.06, 0.1, 8, "metal")
    w, h, z = 0.5, 0.75, 2.2
    g.box(-w / 2 - 0.03, w / 2 + 0.03, -0.025, 0.025, z - 0.03, z + h + 0.03, "metal_light")
    for s in (1, -1):
        g.k2([(-s * w / 2, -0.026 * s, z), (s * w / 2, -0.026 * s, z), (s * w / 2, -0.026 * s, z + h), (-s * w / 2, -0.026 * s, z + h)],
             "durak", (0, -s, 0))
    g.box(-0.18, 0.18, -0.06, 0.06, 1.2, 1.75, "white")
    g.face([(-0.15, -0.061, 1.25), (0.15, -0.061, 1.25), (0.15, -0.061, 1.7), (-0.15, -0.061, 1.7)], "screen", (0, -1, 0))
    g.ground_shadow(0, 0, 0.25, 0.25)
    return g


def p_bus_shelter():
    """Glass bus shelter (open to -y, the curb): steel frame, curved roof, back glass with an ad, bench,
    the DURAK pole at the +x end. 3.2 m long, 1.4 m deep."""
    g = G()
    L, Dp, H = 3.2, 1.4, 2.45
    for x in (-L / 2, L / 2):
        for y in (0.05, Dp - 0.05):
            g.box(x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0, H, "metal")
    # roof: slightly arched slab, overhanging to the front
    n = 6
    for i in range(n):
        y0, y1 = -0.25 + (Dp + 0.35) * i / n, -0.25 + (Dp + 0.35) * (i + 1) / n
        z0 = H + 0.12 * math.sin(math.pi * (i / n))
        z1 = H + 0.12 * math.sin(math.pi * ((i + 1) / n))
        g.prism([(-L / 2 - 0.15, y0, z0), (L / 2 + 0.15, y0, z0), (L / 2 + 0.15, y1, z1), (-L / 2 - 0.15, y1, z1)],
                [(-L / 2 - 0.15, y0, z0 + 0.08), (L / 2 + 0.15, y0, z0 + 0.08), (L / 2 + 0.15, y1, z1 + 0.08), (-L / 2 - 0.15, y1, z1 + 0.08)],
                "metal_light")
    g.box(-L / 2 - 0.15, L / 2 + 0.15, -0.27, -0.23, H - 0.18, H + 0.05, "red")   # İETT red fascia stripe
    # back glazing and side panel
    g.face([(-L / 2, Dp - 0.04, 0.25), (L / 2, Dp - 0.04, 0.25), (L / 2, Dp - 0.04, H - 0.1), (-L / 2, Dp - 0.04, H - 0.1)], "glass", (0, -1, 0))
    g.face([(-L / 2, Dp - 0.03, 0.25), (-L / 2, Dp - 0.03, H - 0.1), (L / 2, Dp - 0.03, H - 0.1), (L / 2, Dp - 0.03, 0.25)], "glass", (0, 1, 0))
    g.face([(L / 2, 0.1, 0.25), (L / 2, Dp - 0.1, 0.25), (L / 2, Dp - 0.1, H - 0.1), (L / 2, 0.1, H - 0.1)], "glass", (1, 0, 0))
    g.face([(L / 2, Dp - 0.1, 0.25), (L / 2, 0.1, 0.25), (L / 2, 0.1, H - 0.1), (L / 2, Dp - 0.1, H - 0.1)], "glass", (-1, 0, 0))
    # ad panel (lit poster) at the -x end of the back wall
    g.box(-L / 2 + 0.05, -L / 2 + 1.25, Dp - 0.16, Dp - 0.05, 0.3, 2.1, "metal_light")
    g.k2([(-L / 2 + 0.12, Dp - 0.161, 0.4), (-L / 2 + 1.18, Dp - 0.161, 0.4), (-L / 2 + 1.18, Dp - 0.161, 2.0), (-L / 2 + 0.12, Dp - 0.161, 2.0)],
         "poster_1", (0, -1, 0))
    # bench
    g.box(-0.2, L / 2 - 0.2, Dp - 0.55, Dp - 0.15, 0.44, 0.5, "wood_light")
    for x in (0.0, L / 2 - 0.45):
        g.box(x - 0.04, x + 0.04, Dp - 0.45, Dp - 0.25, 0, 0.44, "metal")
    g.shadow((0, Dp / 2, 0), (L / 2 + 0.2, 0, 0), (0, Dp / 2 + 0.15, 0), 0.012, 0.8)
    g.merge(p_bus_stop(), lambda v: v + Vector((L / 2 + 0.45, -0.05, 0)))
    return g


def chair(g, x, y, yaw, col):
    """Monobloc plastic chair facing -y rotated by yaw."""
    st = len(g.v)
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.beam((sx * 0.2, sy * 0.19, 0), (sx * 0.18, sy * 0.17, 0.42), 0.04, 0.04, col)
    g.box(-0.22, 0.22, -0.21, 0.21, 0.4, 0.45, col)
    g.prism([(-0.22, 0.17, 0.45), (0.22, 0.17, 0.45), (0.22, 0.22, 0.45), (-0.22, 0.22, 0.45)],
            [(-0.21, 0.24, 0.85), (0.21, 0.24, 0.85), (0.21, 0.29, 0.85), (-0.21, 0.29, 0.85)], col)
    R = Matrix.Rotation(yaw, 3, "Z")
    g.xform(st, lambda v: R @ v + Vector((x, y, 0)))
    g.ground_shadow(x, y, 0.3, 0.3, 0.0, 0.7)


def p_chairs_plastic(kind="a"):
    """Sidewalk sit-out: a low table with tea glasses and two or three plastic chairs (white / red)."""
    g = G()
    g.cyl(0, 0, 0, 0.5, 0.03, 5, "metal")
    g.box(-0.3, 0.3, -0.3, 0.3, 0.5, 0.54, "white" if kind == "a" else "red")
    for dx in (-0.1, 0.12):
        g.cyl(dx, 0.05, 0.54, 0.64, 0.03, 6, "red", r1=0.035)
    if kind == "a":
        chair(g, -0.62, 0.05, -1.4, "white")
        chair(g, 0.62, 0.0, 1.5, "white")
    else:
        chair(g, -0.6, 0.1, -1.2, "red")
        chair(g, 0.55, -0.1, 1.9, "white")
        chair(g, 0.05, 0.62, math.pi + 0.2, "red")
    g.ground_shadow(0, 0, 0.45, 0.45)
    return g


def p_crate_stack():
    """Stacked plastic bakery / grocer crates by a shop door."""
    g = G()
    cols = ("red", "blue", "green", "yellow", "blue", "red")
    for i in range(4):
        z = i * 0.27
        dx = 0.02 * (i % 2)
        c = cols[i]
        g.box(-0.3 + dx, 0.3 + dx, -0.2, 0.2, z, z + 0.04, c, shade=0.8)
        for s in (-1, 1):
            g.box(-0.3 + dx, 0.3 + dx, s * 0.2 - 0.015, s * 0.2 + 0.015, z, z + 0.26, c)
            g.box(s * 0.3 + dx - 0.015, s * 0.3 + dx + 0.015, -0.2, 0.2, z, z + 0.26, c)
        g.box(-0.08 + dx, 0.08 + dx, -0.216, -0.2, z + 0.16, z + 0.22, "black")   # hand hole
    g.box(0.36, 0.96, -0.2, 0.2, 0, 0.04, "red", shade=0.8)
    for s in (-1, 1):
        g.box(0.36, 0.96, s * 0.2 - 0.015, s * 0.2 + 0.015, 0, 0.26, "red")
        g.box(0.66 + s * 0.3 - 0.015, 0.66 + s * 0.3 + 0.015, -0.2, 0.2, 0, 0.26, "red")
    for i in range(3):
        g.sphere((0.48 + i * 0.18, 0, 0.2), 0.09, 6, 3, "bread", sz=0.6)
    g.ground_shadow(0.3, 0, 0.75, 0.3)
    return g


def p_tup_cart():
    """Gas-seller's hand cart with blue LPG cylinders (tüp), a staple of every mahalle."""
    g = G()
    g.box(-0.55, 0.55, -0.32, 0.32, 0.32, 0.36, "metal")
    for s in (-1, 1):
        g.wheel((-0.35, s * 0.36, 0.24), 0.22, 0.05, 10, "black", axis="y")
    g.beam((0.55, -0.28, 0.34), (1.0, -0.28, 0.9), 0.03, 0.03, "metal")
    g.beam((0.55, 0.28, 0.34), (1.0, 0.28, 0.9), 0.03, 0.03, "metal")
    g.beam((1.0, -0.3, 0.9), (1.0, 0.3, 0.9), 0.03, 0.03, "metal")
    for i, (x, y) in enumerate(((-0.28, -0.15), (-0.28, 0.16), (0.12, -0.15), (0.12, 0.16))):
        g.cyl(x, y, 0.36, 0.86, 0.15, 10, "blue")
        g.sphere((x, y, 0.86), 0.15, 10, 3, "blue", sz=0.45)
        g.cyl(x, y, 0.9, 1.0, 0.04, 6, "steel")
        g.torus((x, y, 1.0), 0.07, 0.015, 8, 3, "steel")
    g.ground_shadow(0, 0, 0.75, 0.45)
    return g


def p_planter():
    """Municipal concrete planter, 1.6 m long, with a clipped shrub and flowers."""
    g = G()
    g.box(-0.8, 0.8, -0.3, 0.3, 0, 0.5, "concrete")
    g.box(-0.84, 0.84, -0.34, 0.34, 0.5, 0.56, "stone_light")
    g.box(-0.76, 0.76, -0.26, 0.26, 0.5, 0.58, "wood_dark", shade=0.6)
    for yaw in (0.0, math.pi / 2):
        r = Vector((math.cos(yaw), math.sin(yaw), 0))
        w = 1.4 if yaw == 0 else 0.5
        c = Vector((0, 0, 0.5))
        pts = [c - r * w / 2, c + r * w / 2, c + r * w / 2 + Vector((0, 0, 0.6)), c - r * w / 2 + Vector((0, 0, 0.6))]
        g.card([tuple(p) for p in pts], "bush", tuple(r.cross(Vector((0, 0, 1)))))
    for i in range(9):
        g.sphere((-0.65 + i * 0.16, -0.24 + 0.05 * (i % 2), 0.62 + 0.05 * (i % 3)), 0.05, 5, 3,
                 ("flower_red", "flower_pink", "flower_yel")[i % 3])
    g.ground_shadow(0, 0, 0.95, 0.45)
    return g


# ------------------------------------------------------------------ sahil café terrace
def p_parasol(col="red"):
    """Café parasol: striped octagonal canopy with a scalloped valance on a pole in a weighted base."""
    g = G()
    R, zt, ze = 1.45, 2.75, 2.25
    g.cyl(0, 0, 0, 0.08, 0.22, 8, "concrete")
    g.cyl(0, 0, 0.08, zt + 0.1, 0.03, 6, "wood_light")
    n = 8
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        c = col if i % 2 == 0 else "awn_white"
        p0 = (R * math.cos(a0), R * math.sin(a0), ze)
        p1 = (R * math.cos(a1), R * math.sin(a1), ze)
        g.face([p0, p1, (0, 0, zt)], c, (0, 0, 1))
        g.face([p1, p0, (0, 0, zt - 0.02)], c, (0, 0, -1), shade=0.6)
        q0 = (p0[0], p0[1], ze - 0.2)
        q1 = (p1[0], p1[1], ze - 0.2)
        g.face([q0, q1, p1, p0], c, (math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0))
        g.face([p0, p1, q1, q0], c, (-math.cos((a0 + a1) / 2), -math.sin((a0 + a1) / 2), 0), shade=0.6)
    g.cyl(0, 0, zt, zt + 0.16, 0.06, 6, "wood_light", r1=0.0)
    g.ground_shadow(0, 0, R * 0.9, R * 0.9, 0.0, 0.55)
    return g


def p_tea_counter():
    """Terrace çay counter: timber counter with a brass samovar and a tray of tulip glasses under a striped
    awning on two posts, a menu board, a crate of lemons."""
    g = G()
    L, Dp = 2.4, 0.7
    g.box(-L / 2, L / 2, -Dp / 2, Dp / 2, 0, 1.0, "wood_mid")
    g.box(-L / 2 - 0.05, L / 2 + 0.05, -Dp / 2 - 0.05, Dp / 2 + 0.05, 1.0, 1.05, "wood_light")
    for i in range(5):   # plank lines on the front
        x = -L / 2 + 0.2 + i * (L - 0.4) / 4
        g.box(x - 0.015, x + 0.015, -Dp / 2 - 0.01, -Dp / 2, 0.08, 0.95, "wood_dark")
    # samovar: stacked cylinders, brass (yellow) with a dark spout
    sx = 0.65
    g.cyl(sx, 0.05, 1.05, 1.12, 0.16, 10, "yellow")
    g.cyl(sx, 0.05, 1.12, 1.48, 0.13, 10, "yellow", r1=0.15)
    g.cyl(sx, 0.05, 1.48, 1.62, 0.1, 10, "yellow", r1=0.06)
    g.cyl(sx, 0.05, 1.62, 1.72, 0.07, 8, "red", r1=0.03)
    g.beam((sx - 0.1, -0.02, 1.25), (sx - 0.24, -0.12, 1.22), 0.03, 0.03, "metal")
    # tea glasses on a tray
    g.box(-0.55, -0.05, -0.18, 0.12, 1.05, 1.07, "steel")
    for i in range(5):
        x = -0.48 + i * 0.1
        g.cyl(x, -0.03, 1.07, 1.16, 0.025, 6, "flower_red", r1=0.03)
    # posts + striped awning
    for x in (-L / 2 + 0.05, L / 2 - 0.05):
        g.box(x - 0.05, x + 0.05, Dp / 2 - 0.05, Dp / 2 + 0.05, 0, 2.5, "wood_dark")
    k = 6
    for i in range(k):
        x0 = -L / 2 - 0.2 + i * (L + 0.4) / k
        x1 = x0 + (L + 0.4) / k
        c = "red" if i % 2 == 0 else "awn_white"
        pts = [(x0, Dp / 2 + 0.1, 2.5), (x1, Dp / 2 + 0.1, 2.5), (x1, -Dp / 2 - 0.6, 2.15), (x0, -Dp / 2 - 0.6, 2.15)]
        g.face(pts, c, (0, -0.4, 1))
        g.face(list(reversed(pts)), c, (0, 0.4, -1), shade=0.6)
        g.face([(x0, -Dp / 2 - 0.6, 2.15), (x1, -Dp / 2 - 0.6, 2.15), (x1, -Dp / 2 - 0.6, 1.95), (x0, -Dp / 2 - 0.6, 1.95)],
               c, (0, -1, 0))
    # menu board on an easel by the end
    g.beam((-L / 2 - 0.5, -0.3, 0), (-L / 2 - 0.5, -0.15, 1.1), 0.04, 0.04, "wood_dark")
    g.box(-L / 2 - 0.82, -L / 2 - 0.18, -0.24, -0.2, 0.45, 1.15, "green_dark")
    for j in range(4):
        z = 0.6 + j * 0.13
        g.box(-L / 2 - 0.74, -L / 2 - 0.3 - 0.08 * (j % 2), -0.245, -0.24, z, z + 0.03, "white")
    g.box(L / 2 + 0.15, L / 2 + 0.6, -0.3, 0.05, 0, 0.3, "wood_light")
    for i in range(4):
        g.box(L / 2 + 0.2 + i * 0.1, L / 2 + 0.28 + i * 0.1, -0.22, -0.02, 0.3, 0.36, "yellow")
    g.ground_shadow(0, 0, L / 2 + 0.3, 0.8, 0.0, 0.7)
    return g


def p_festoon(L=10.0, sag=0.55):
    """String of café bulbs, origin at its start, running along +x to x = L at the same height, sagging."""
    g = G()
    n = 14
    pts = [(L * i / n, 0.0, -sag * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)]
    for a, b in zip(pts, pts[1:]):
        g.beam(a, b, 0.02, 0.02, "wire")
    for i in range(1, n):   # big warm bulbs: they have to read by day from the street too
        x, y, z = pts[i]
        g.box(x - 0.012, x + 0.012, -0.012, 0.012, z - 0.08, z, "wire")
        g.sphere((x, 0.0, z - 0.17), 0.09, 6, 4, "flower_yel" if i % 3 else "lamp")
    return g


def p_festoon_pole():
    """Timber pole for the bulb strings: 3.4 m with a cross cleat at the top."""
    g = G()
    g.box(-0.06, 0.06, -0.06, 0.06, 0, 3.4, "wood_dark")
    g.box(-0.2, 0.2, -0.03, 0.03, 3.2, 3.26, "wood_dark")
    g.cyl(0, 0, 0, 0.12, 0.14, 6, "concrete")
    return g


# ------------------------------------------------------------------ more pots (the doorstep clusters repeated)
def p_teneke(seed=0):
    """Olive-oil tin with geraniums: the Istanbul doorstep pot."""
    g = G()
    g.box(-0.14, 0.14, -0.14, 0.14, 0, 0.34, "metal_light")
    g.box(-0.145, 0.145, -0.145, 0.145, 0.22, 0.27, ("blue", "red", "yellow")[seed % 3])
    g.sphere((0, 0, 0.44), 0.2, 8, 5, "plant")
    for i in range(6):
        a = i * 1.05 + seed
        g.sphere((0.13 * math.cos(a), 0.13 * math.sin(a), 0.52 + 0.05 * (i % 2)), 0.05, 6, 3,
                 ("flower_red", "flower_pink")[(i + seed) % 2])
    g.ground_shadow(0, 0, 0.22, 0.22, 0.0, 0.6)
    return g


def p_fig_barrel():
    """Half-barrel with a young fig tree."""
    g = G()
    g.cyl(0, 0, 0, 0.48, 0.42, 10, "wood_mid", r1=0.46)
    for z in (0.1, 0.38):
        g.cyl(0, 0, z, z + 0.04, 0.435 + z * 0.1, 10, "metal")
    g.beam((0, 0, 0.45), (0.08, 0.05, 1.5), 0.07, 0.07, "wood_dark")
    for (x, y, z, r) in ((0.05, 0.0, 1.65, 0.42), (-0.25, 0.1, 1.45, 0.3), (0.3, -0.12, 1.5, 0.3)):
        g.sphere((x, y, z), r, 8, 5, "plant_dark")
    g.ground_shadow(0, 0, 0.6, 0.6, 0.0, 0.6)
    return g


def p_snake_plant():
    """Tall glazed pot with upright blade leaves."""
    g = G()
    g.cyl(0, 0, 0, 0.55, 0.16, 8, "teal_dark", r1=0.2)
    for i in range(7):
        a = i * 0.9
        g.beam((0.07 * math.cos(a), 0.07 * math.sin(a), 0.5),
               (0.16 * math.cos(a), 0.16 * math.sin(a), 1.05 + 0.12 * (i % 3)), 0.06, 0.02, "plant_dark")
    g.ground_shadow(0, 0, 0.25, 0.25, 0.0, 0.6)
    return g


def p_lemon_tree():
    """Lemon tree in a big terracotta urn."""
    g = G()
    g.cyl(0, 0, 0, 0.12, 0.26, 10, "pot", r1=0.34)
    g.cyl(0, 0, 0.12, 0.62, 0.34, 10, "pot", r1=0.3)
    g.cyl(0, 0, 0.62, 0.68, 0.33, 10, "pot")
    g.beam((0, 0, 0.6), (0, 0, 1.25), 0.06, 0.06, "wood_dark")
    g.sphere((0, 0, 1.55), 0.48, 10, 6, "plant")
    for i in range(7):
        a = i * 0.9
        g.sphere((0.42 * math.cos(a), 0.42 * math.sin(a), 1.4 + 0.12 * (i % 3)), 0.06, 6, 3, "yellow")
    g.ground_shadow(0, 0, 0.45, 0.45, 0.0, 0.6)
    return g


def p_playground():
    """Kids' corner: a red A-frame swing with two seats and a little yellow slide, on rubber matting."""
    g = G()
    g.box(-2.6, 2.6, -1.6, 1.6, 0.0, 0.03, "green_dark")
    for x in (-1.9, 1.1):   # A-frames
        for sy in (-1, 1):
            g.beam((x, sy * 0.9, 0.03), (x, 0.0, 2.3), 0.07, 0.07, "red")
    g.beam((-1.9, 0.0, 2.3), (1.1, 0.0, 2.3), 0.07, 0.07, "red")
    for x in (-1.15, 0.35):
        for dx in (-0.22, 0.22):
            g.beam((x + dx, 0.0, 2.28), (x + dx, 0.0, 0.48), 0.015, 0.015, "steel")
        g.box(x - 0.26, x + 0.26, -0.12, 0.12, 0.42, 0.48, "blue")
    # slide: ladder + chute
    g.box(1.75, 2.35, -1.4, -0.9, 0.0, 1.3, "yellow", skip=("bottom",))
    g.prism([(1.75, -0.9, 1.3), (2.35, -0.9, 1.3), (2.35, -0.85, 1.3), (1.75, -0.85, 1.3)],
            [(1.75, 1.4, 0.15), (2.35, 1.4, 0.15), (2.35, 1.45, 0.15), (1.75, 1.45, 0.15)], "yellow")
    g.ground_shadow(0, 0, 2.4, 1.5, 0.0, 0.5)
    return g

