# Round-5 module generators: sanayi (sheds, corrugated walls/roofs, signs, decals, props), residential
# ground-floor variants, roof variants, çarşı spill, sahil props and far-LOD blocks. Same conventions as
# kit_modules.py (origin ground-front-left for lots, facade on y = 0 facing -y, props centred at their footprint).
import math, random
from mathutils import Vector, Matrix
from kit_lib import G, Fr, F0, icon_rect, word_rect, srgb2lin, hex3, SW
from kit_modules import (GF, FH, D, SKIRT, COLORWAYS, GROUND_LAYOUT, hsh, tint_for, wall_holes, plain, reveal, glass,
                         sash, railing, lit_glass, make_grime, drainpipe, shop_window_cards, awning, hang_sign, crate,
                         laundry_line, garment, leaf_cards, pot, roof_flat, p_water_tank, p_dish, p_antenna, p_meter,
                         p_lamp_wall, FABRICS, grille)

Z = Vector((0, 0, 1))


def k2_grid(g, P, Lu, Lv, tile, nrm, step=2.0, col=(1, 1, 1), shade=1.0, two_sided=False):
    # Surface P(u, v) (metres) split into atlas-tile cells: corrugated roofs / slopes.
    u = 0.0
    while u < Lu - 1e-6:
        ue = min(Lu, u + step)
        v = 0.0
        while v < Lv - 1e-6:
            ve = min(Lv, v + step)
            g.k2([P(u, v), P(ue, v), P(ue, ve), P(u, ve)], tile, nrm,
                 ((0, 0), ((ue - u) / step, 0), ((ue - u) / step, (ve - v) / step), (0, (ve - v) / step)), col, shade, two_sided)
            v = ve
        u = ue


def wall_tint(sw):
    c = srgb2lin(hex3(SW[sw][1]))
    return (float(c[0]), float(c[1]), float(c[2]))


# ================================================================== SANAYI
CORR = {"blue": "corr_blue", "rust": "corr_rust", "galv": "corr_galv", "green": "corr_green"}
SHED_OPEN = {6: [(0.8, 5.2)], 8: [(0.6, 5.2)], 10: [(0.6, 4.6), (5.4, 9.4)], 12: [(0.6, 5.2), (6.8, 11.4)]}
SD, SH = 12.0, 5.0      # shed depth and eave height
SHUT_TINT = [(1.0, 1.0, 1.0), (0.62, 0.8, 1.0), (0.66, 0.9, 0.7), (1.0, 0.78, 0.62)]


def tyre(g, x, y, z, r=0.33, w=0.2):
    g.torus((x, y, z + w / 2), r - w / 2, w / 2, 12, 4, "black")


def p_tyre_stack(n=5, seed=0):
    g = G()
    rr = random.Random(seed)
    for i in range(n):
        tyre(g, rr.uniform(-0.03, 0.03), rr.uniform(-0.03, 0.03), i * 0.2)
    g.ground_shadow(0, 0, 0.45, 0.45)
    return g


def corr_side(g, F, L, z1, tile, plinth=1.2, shade=0.95):
    plain(g, F, 0, L, SKIRT, plinth, "concrete", shade)
    g.fbox(F, 0, L, plinth - 0.05, plinth + 0.02, 0, 0.06, "steel", skip=("back",), glob=False)
    g.k2_wall(F, 0, L, plinth, z1, 0.03, tile, shade=shade)


def corr_roof(g, W, depth, tile, y0=0.1, eave=SH, rise=None, e=0.3):
    rise = rise if rise is not None else max(0.6, W * 0.1)
    xl, xr, ye = -e, W + e, depth + e
    ridge = eave + rise
    for s in (1, -1):    # left (s = 1) and right slope; ribs run down the slope
        xa = xl if s == 1 else xr
        slope = math.hypot(W / 2 - xa, ridge - eave + 0.06)

        def P(u, v, xa=xa):
            t = v / slope
            return (xa + (W / 2 - xa) * t, y0 + u, eave - 0.06 + (ridge - eave + 0.06) * t)
        nrm = (-(ridge - eave) * s, 0, W / 2)
        k2_grid(g, P, ye - y0, slope, tile, nrm, two_sided=True)
        g.beam((xa, y0, eave - 0.1), (xa, ye, eave - 0.1), 0.1, 0.1, "steel")      # gutter
    g.beam((W / 2, y0, ridge + 0.02), (W / 2, ye, ridge + 0.02), 0.22, 0.06, "steel")
    return ridge


def shed(W, c, state, name):
    g = G(glob=True, ao=True, tint=tint_for(name))
    F = F0
    tile = CORR[c]
    r = random.Random(hsh(name))
    ops = SHED_OPEN[W]
    oz = 3.8
    states = [state] + [{"open": "closed", "half": "open", "closed": "closed"}[state]] * (len(ops) - 1)
    door = (6.0, 7.1) if W == 8 else None
    holes = [(a0, a1, 0.0, oz) for a0, a1 in ops] + ([(door[0], door[1], 0.0, 2.2)] if door else [])
    front = ("khaki", "concrete", "stone_light", "khaki")[hsh(name, "f") % 4]
    g.grime = make_grime([], [F], [(oz + 0.2, 1.2, 0.3)])
    wall_holes(g, F, 0, W, SKIRT, 4.0, holes, front)
    g.grime = None
    k = dict(skip=("back",))
    for a0, a1 in ((0, 0.3), (W - 0.3, W)):
        g.fbox(F, a0, a1, SKIRT, 4.0, 0, 0.08, "concrete", shade=0.92, **k)
    g.fbox(F, 0, W, SKIRT, 0.35, 0, 0.04, "concrete", shade=0.7, **k)
    # corrugated sign band + parapet cap (sanayi boards snap on at z 4.2)
    g.fbox(F, -0.02, W + 0.02, 3.96, 4.06, 0, 0.1, "steel", **k)
    g.k2_wall(F, 0, W, 4.06, 5.8, 0.04, tile)
    g.fbox(F, -0.06, W + 0.06, 5.8, 5.92, -0.12, 0.12, "steel")
    tint = SHUT_TINT[hsh(name, "s") % 4]
    for (a0, a1), st in zip(ops, states):
        g.fbox(F, a0 - 0.12, a1 + 0.12, oz, oz + 0.18, 0, 0.1, "steel", **k)
        for a in (a0 - 0.1, a1):
            g.fbox(F, a, a + 0.1, 0, oz, 0, 0.06, "steel", **k)
        zc = oz - 0.42
        g.fbox(F, a0, a1, zc, oz, -0.06, 0.22, "metal_light", shade=0.9)       # shutter coil box
        zb = {"open": zc, "half": 1.75, "closed": 0.0}[st]
        if st != "open":
            fv0 = 1 - (zc - zb) / zc * 0.95
            g.k2([F.p(a0, zb, -0.03), F.p(a1, zb, -0.03), F.p(a1, zc, -0.03), F.p(a0, zc, -0.03)], "kepenk", tuple(F.n),
                 ((0, fv0), (1, fv0), (1, 1), (0, 1)), tint)
            g.fbox(F, a0, a1, zb, zb + 0.07, -0.04, 0.02, "metal", **k)
        if st == "closed":
            g.fbox(F, (a0 + a1) / 2 - 0.06, (a0 + a1) / 2 + 0.06, 0.08, 0.2, 0.02, 0.05, "metal")
            if hsh(name, a0) % 2:
                gx = r.choice(["graffiti_a", "graffiti_b"])
                gm, gw = (a0 + a1) / 2 + r.uniform(-0.4, 0.4), min(2.8, a1 - a0 - 0.4)
                g.k2([F.p(gm - gw / 2, 0.25, -0.015), F.p(gm + gw / 2, 0.25, -0.015), F.p(gm + gw / 2, 0.25 + gw / 2, -0.015),
                      F.p(gm - gw / 2, 0.25 + gw / 2, -0.015)], gx, tuple(F.n))
        if st != "closed":   # workshop interior: oily floor, dark side walls, ceiling tube, painted back wall
            dp = 3.0
            g.face([F.p(a0, 0.01, 0), F.p(a1, 0.01, 0), F.p(a1, 0.01, -dp), F.p(a0, 0.01, -dp)], "metal", (0, 0, 1), glob=False, shade=0.9)
            g.face([F.p(a0, 0, 0), F.p(a0, 0, -dp), F.p(a0, oz, -dp), F.p(a0, oz, 0)], "concrete", tuple(F.u), glob=False, shade=0.5)
            g.face([F.p(a1, 0, 0), F.p(a1, 0, -dp), F.p(a1, oz, -dp), F.p(a1, oz, 0)], "concrete", tuple(-F.u), glob=False, shade=0.5)
            g.face([F.p(a0, oz, 0), F.p(a1, oz, 0), F.p(a1, oz, -dp), F.p(a0, oz, -dp)], "concrete", (0, 0, -1), glob=False, shade=0.35)
            g.k2([F.p(a0, 0, -dp), F.p(a1, 0, -dp), F.p(a1, 2.7, -dp), F.p(a0, 2.7, -dp)], "int_garage", tuple(F.n), shade=1.6)
            g.face([F.p(a0, 2.7, -dp), F.p(a1, 2.7, -dp), F.p(a1, oz, -dp), F.p(a0, oz, -dp)], "concrete", tuple(F.n), glob=False, shade=0.4)
            g.box(*sorted((F.p(a0 + 0.6, 0, -1.2)[0], F.p(a1 - 0.6, 0, -1.2)[0])), 1.1, 1.2, oz - 0.08, oz - 0.02, "lamp")
            g.merge(p_tyre_stack(4, hsh(name, a0)), lambda v, a=a0: v + Vector(F.p(a + 0.5, 0, -0.9)))
            g.ground_shadow((a0 + a1) / 2 + r.uniform(-0.5, 0.5), -0.7, (a1 - a0) * 0.28, 0.45, 0.0, 0.55)   # oil stain
    if door:
        a0, a1 = door
        reveal(g, F, a0, a1, 0, 2.2, 0.15, front)
        g.face([F.p(a0, 0, -0.15), F.p(a1, 0, -0.15), F.p(a1, 2.2, -0.15), F.p(a0, 2.2, -0.15)], "blue", tuple(F.n), glob=False, shade=0.85)
        glass(g, F, a0 + 0.2, a1 - 0.2, 1.4, 2.0, -0.14, "glass")
        g.fbox(F, a0 - 0.1, a1 + 0.1, 2.2, 2.32, 0, 0.08, "steel", **k)
        g.merge(p_lamp_wall(), lambda v: v + Vector(F.p((a0 + a1) / 2, 2.65, 0)))
    if W >= 10:   # posters on the pier between the two shutters
        pm = (ops[0][1] + ops[1][0]) / 2
        for i, pk in enumerate(r.sample(range(4), 2)):
            z0 = 1.1 + i * 0.5
            g.k2([F.p(pm - 0.27 + i * 0.05, z0, 0.012 + i * 0.002), F.p(pm + 0.27 + i * 0.05, z0, 0.012 + i * 0.002),
                  F.p(pm + 0.27 + i * 0.05, z0 + 0.72, 0.012 + i * 0.002), F.p(pm - 0.27 + i * 0.05, z0 + 0.72, 0.012 + i * 0.002)],
                 f"poster_{pk}", tuple(F.n))
    g.merge(p_meter(), lambda v: v + Vector(F.p(W - 0.7, 1.5, 0)))
    # side + back walls: block plinth, corrugated cladding, strip windows, gable infill
    L_, R_, B_ = Fr((0, SD, 0), (0, -1, 0)), Fr((W, 0, 0), (0, 1, 0)), Fr((W, SD, 0), (-1, 0, 0))
    for Fs, L in ((L_, SD), (R_, SD), (B_, W)):
        corr_side(g, Fs, L, SH, tile)
        for a in ([L * 0.3, L * 0.7] if L > 8 else [L * 0.5]):
            g.fbox(Fs, a - 0.8, a + 0.8, 3.2, 3.9, 0.03, 0.09, "steel", skip=("back",), glob=False)
            glass(g, Fs, a - 0.72, a + 0.72, 3.27, 3.83, 0.095, "glass")
    ridge = SH + max(0.6, W * 0.1)
    zl = lambda a: SH + (ridge - SH) * (1 - abs(a - W / 2) / (W / 2))
    for Fs in (B_, Fr((0, 0.1, 0), (1, 0, 0))):
        a = 0.0
        while a < W - 1e-6:
            ae = min(W, a + 2.0)
            top = [(ae, zl(ae))] + ([(W / 2, ridge)] if a < W / 2 < ae else []) + [(a, zl(a))]
            pts = [(a, SH), (ae, SH)] + top
            g.k2([Fs.p(x, z, 0.03) for x, z in pts], tile, tuple(Fs.n), [((x - a) / 2.0, (z - SH) / 2.0) for x, z in pts])
            a = ae
    corr_roof(g, W, SD, tile)
    drainpipe(g, W - 0.16, 0.0, SH - 0.1)
    return g


def corr_wall(L, c, h=SH):
    g = G(glob=True, ao=True)
    corr_side(g, F0, L, h, CORR[c], shade=1.0)
    g.fbox(F0, -0.02, L + 0.02, h, h + 0.08, -0.04, 0.1, "steel")
    return g


def corr_roof_module(W, c):
    g = G(glob=False)
    corr_roof(g, W, SD, CORR[c], y0=0.0, eave=0.0)
    return g


def ssign(word):
    # Sanayi board: framed steel box sign with two goose-neck lamps; origin bottom-centre on the wall plane.
    g = G()
    w, h = 3.4, 0.5
    g.fbox(F0, -w / 2 - 0.05, w / 2 + 0.05, -0.05, h + 0.05, 0.0, 0.09, "metal")
    g.sign(F0.p(0, h / 2, 0.0905), (1, 0, 0), w, h * 0.92, word_rect(word))
    for a in (-w * 0.3, w * 0.3):
        g.box(a - 0.05, a + 0.05, -0.03, 0, h + 0.2, h + 0.32, "metal")
        g.polyline([(a, -0.02, h + 0.26), (a, -0.35, h + 0.36), (a, -0.55, h + 0.24)], 0.03, "metal")
        g.box(a - 0.12, a + 0.12, -0.62, -0.48, h + 0.16, h + 0.24, "metal")
        g.face([(a - 0.1, -0.6, h + 0.159), (a + 0.1, -0.6, h + 0.159), (a + 0.1, -0.5, h + 0.159), (a - 0.1, -0.5, h + 0.159)], "lamp", (0, 0, -1))
    g.wall_shadow(0, h / 2, w / 2 + 0.25, h / 2 + 0.2, 0.6)
    return g


def sicon(icon, hang=False):
    g = G()
    if hang:
        hang_sign(g, F0, 0, 0, icon, arm=1.3)
        return g
    w, h = 1.2, 0.75
    g.fbox(F0, -w / 2 - 0.04, w / 2 + 0.04, -0.04, h + 0.04, 0, 0.07, "metal")
    g.sign(F0.p(0, h / 2, 0.0705), (1, 0, 0), w, h, icon_rect(icon))
    g.wall_shadow(0, h / 2, w / 2 + 0.2, h / 2 + 0.15, 0.5)
    return g


def decal(name, w, h):
    g = G()
    g.k2([(-w / 2, -0.012, 0), (w / 2, -0.012, 0), (w / 2, -0.012, h), (-w / 2, -0.012, h)], name, (0, -1, 0))
    return g


def p_posters_wall():
    g = G()
    r = random.Random(5)
    for i in range(6):
        x, z, o = -0.9 + i * 0.34 + r.uniform(-0.08, 0.08), 0.1 + (i % 2) * 0.35 + r.uniform(0, 0.15), 0.012 + i * 0.002
        g.k2([(x - 0.27, -o, z), (x + 0.27, -o, z), (x + 0.27, -o, z + 0.72), (x - 0.27, -o, z + 0.72)], f"poster_{r.randrange(4)}", (0, -1, 0))
    return g


def p_pallet(g=None, x=0.0, y=0.0, z=0.0, rot=0.0):
    own = g is None
    g = g or G()
    start = len(g.v)
    for i in range(5):
        a = -0.6 + 0.05 + i * 0.275
        g.box(a - 0.05, a + 0.05, -0.4, 0.4, 0.122, 0.144, "wood_light", skip=("bottom",))
    for b in (-0.36, 0.0, 0.36):
        g.box(-0.6, 0.6, b - 0.04, b + 0.04, 0.022, 0.122, "wood_mid", skip=())
        g.box(-0.6, 0.6, b - 0.05, b + 0.05, 0.0, 0.022, "wood_light", skip=("bottom",))
    R = Matrix.Rotation(rot, 3, "Z")
    g.xform(start, lambda v: R @ v + Vector((x, y, z)))
    if own:
        g.ground_shadow(0, 0, 0.75, 0.55)
    return g


def p_pallet_stack():
    g = G()
    r = random.Random(3)
    for i in range(4):
        p_pallet(g, r.uniform(-0.04, 0.04), r.uniform(-0.04, 0.04), i * 0.145, r.uniform(-0.05, 0.05))
    start = len(g.v)
    p_pallet(g, 0, 0, 0, 0)
    R = Matrix.Rotation(math.radians(-72), 3, "X")
    g.xform(start, lambda v: R @ v + Vector((0.1, 0.55, 0.0)))
    g.ground_shadow(0, 0.1, 0.8, 0.7)
    return g


def drum(g, x, y, z, col, lying=False, rot=0.0):
    start = len(g.v)
    g.cyl(0, 0, 0, 0.88, 0.29, 10, col)
    for zz in (0.29, 0.59):
        g.cyl(0, 0, zz - 0.015, zz + 0.015, 0.3, 10, col, smooth_=True)
    g.cyl(0, 0, 0.88, 0.9, 0.27, 10, "steel")
    g.cyl(0.14, 0, 0.9, 0.93, 0.03, 6, "steel")
    if lying:
        R = Matrix.Rotation(math.pi / 2, 3, "Y")
        g.xform(start, lambda v: R @ v + Vector((0, 0, 0.3)))
    Rz = Matrix.Rotation(rot, 3, "Z")
    g.xform(start, lambda v: Rz @ v + Vector((x, y, z)))


def p_oil_drum():
    g = G()
    drum(g, 0, 0, 0, "blue")
    g.ground_shadow(0, 0, 0.4, 0.4)
    return g


def p_oil_drums():
    g = G()
    drum(g, -0.32, 0, 0, "blue")
    drum(g, 0.32, 0.05, 0, "red", rot=0.4)
    drum(g, 0.1, -0.75, 0, "rust", lying=True, rot=0.3)
    g.ground_shadow(0, -0.25, 0.85, 0.75)
    return g


def p_engine_block():
    g = G()
    p_pallet(g, 0, 0, 0)
    z = 0.144
    g.box(-0.4, 0.35, -0.22, 0.22, z, z + 0.42, "metal")
    for s in (-1, 1):  # V heads
        g.prism([(-0.4, s * 0.2, z + 0.42), (0.35, s * 0.2, z + 0.42), (0.35, s * 0.05, z + 0.42), (-0.4, s * 0.05, z + 0.42)],
                [(-0.4, s * 0.3, z + 0.62), (0.35, s * 0.3, z + 0.62), (0.35, s * 0.12, z + 0.64), (-0.4, s * 0.12, z + 0.64)], "steel")
        for i in range(4):
            g.cyl(-0.3 + i * 0.18, s * 0.33, z + 0.3, z + 0.36, 0.035, 6, "rust")
    g.cyl(0.0, 0.0, z + 0.42, z + 0.6, 0.06, 6, "metal")
    start = len(g.v)
    g.cyl(0, 0, 0, 0.06, 0.13, 10, "black")
    g.cyl(0, 0, 0.06, 0.1, 0.07, 8, "steel")
    R = Matrix.Rotation(math.pi / 2, 3, "Y")
    g.xform(start, lambda v: R @ v + Vector((0.36, 0.05, z + 0.2)))
    g.box(-0.42, 0.38, -0.2, 0.2, z - 0.0, z + 0.06, "rust")
    g.ground_shadow(0, 0, 0.8, 0.55)
    return g


def car_body(g, col, z=0.0, x=0.0, y=0.0):
    # Low-poly hatchback: tapered body, glasshouse, wheels; length along x.
    L, W2 = 4.0, 0.85
    b0 = [(-L / 2, -W2, z + 0.3), (L / 2, -W2, z + 0.3), (L / 2, W2, z + 0.3), (-L / 2, W2, z + 0.3)]
    b1 = [(-L / 2, -W2, z + 0.85), (L / 2 - 0.15, -W2, z + 0.8), (L / 2 - 0.15, W2, z + 0.8), (-L / 2, W2, z + 0.85)]
    g.prism(b0, b1, col)
    c0 = [(-L / 2 + 0.15, -W2 + 0.05, z + 0.85), (L / 2 - 1.25, -W2 + 0.05, z + 0.83), (L / 2 - 1.25, W2 - 0.05, z + 0.83), (-L / 2 + 0.15, W2 - 0.05, z + 0.85)]
    c1 = [(-L / 2 + 0.35, -W2 + 0.18, z + 1.4), (L / 2 - 1.85, -W2 + 0.18, z + 1.4), (L / 2 - 1.85, W2 - 0.18, z + 1.4), (-L / 2 + 0.35, W2 - 0.18, z + 1.4)]
    g.prism(c0, c1, "glass")
    g.face(c1, col, (0, 0, 1))
    for s in (-1, 1):
        g.face([(-L / 2 + 0.7, s * (W2 - 0.1), z + 0.86), (-L / 2 + 0.78, s * (W2 - 0.1), z + 0.86),
                (-L / 2 + 0.83, s * (W2 - 0.16), z + 1.38), (-L / 2 + 0.75, s * (W2 - 0.16), z + 1.38)], col, (0, s, 0.2))
        for xx in (-L / 2 + 0.75, L / 2 - 0.8):
            g.wheel((xx, s * (W2 - 0.05), z + 0.32), 0.24, 0.1, 10, "black", axis="y")
            g.cyl(xx, s * (W2 + 0.04), z + 0.25, z + 0.4, 0.02, 4, "steel")
    for s in (-1, 1):
        g.box(L / 2 - 0.02, L / 2 + 0.01, s * 0.62 - 0.12, s * 0.62 + 0.12, z + 0.6, z + 0.7, "lamp")
        g.box(-L / 2 - 0.01, -L / 2 + 0.02, s * 0.66 - 0.1, s * 0.66 + 0.1, z + 0.62, z + 0.72, "red")
    g.box(L / 2 - 0.05, L / 2 + 0.05, -W2, W2, z + 0.28, z + 0.42, "metal")
    g.box(-L / 2 - 0.05, -L / 2 + 0.05, -W2, W2, z + 0.28, z + 0.42, "metal")


def p_car_lift():
    g = G()
    for y in (-1.35, 1.35):
        g.box(-0.18, 0.18, y - 0.18, y + 0.18, 0, 3.2, "blue")
        g.box(-0.22, 0.22, y - 0.22, y + 0.22, 0, 0.05, "metal")
        for s in (-1, 1):
            g.beam((0, y, 1.55), (s * 1.0, y * 0.45, 1.55), 0.1, 0.08, "yellow")
        g.cyl(0, y, 3.2, 3.3, 0.12, 6, "metal")
    g.box(-0.12, 0.12, -1.35, 1.35, 3.1, 3.25, "blue")
    car_body(g, "orange", z=1.4)
    R = Matrix.Rotation(math.pi / 2, 3, "Z")
    g.xform(0, lambda v: R @ v)
    g.ground_shadow(0, 0, 1.4, 2.3)
    return g


def p_jerrycans():
    g = G()
    for i, c in enumerate(("red", "green_dark", "red", "yellow")):
        x = -0.6 + i * 0.4
        g.box(x - 0.17, x + 0.17, -0.09, 0.09, 0, 0.47, c)
        g.box(x - 0.17, x + 0.17, -0.095, 0.095, 0.2, 0.24, c, skip=("top", "bottom"), shade=0.8)
        for s in (-1, 1):
            g.box(x + s * 0.06 - 0.02, x + s * 0.06 + 0.02, -0.03, 0.03, 0.47, 0.55, c)
        g.box(x - 0.1, x + 0.1, -0.03, 0.03, 0.53, 0.56, c)
        g.cyl(x + 0.12, 0, 0.47, 0.53, 0.035, 6, "black")
    g.ground_shadow(0, 0, 0.95, 0.25)
    return g


def p_kamyonet(col="white"):
    # Small flatbed truck (kamyonet): cab, slanted windscreen, flatbed with drop sides, length along x.
    g = G()
    z = 0.45
    g.box(-2.45, 2.4, -0.25, 0.25, 0.35, 0.5, "metal")                      # chassis
    cab0 = [(1.0, -0.92, z), (2.4, -0.92, z), (2.4, 0.92, z), (1.0, 0.92, z)]
    cab1 = [(1.0, -0.92, z + 0.75), (2.45, -0.92, z + 0.7), (2.45, 0.92, z + 0.7), (1.0, 0.92, z + 0.75)]
    g.prism(cab0, cab1, col)
    gl0 = [(1.0, -0.9, z + 0.75), (2.3, -0.9, z + 0.72), (2.3, 0.9, z + 0.72), (1.0, 0.9, z + 0.75)]
    gl1 = [(1.05, -0.84, z + 1.45), (1.75, -0.84, z + 1.45), (1.75, 0.84, z + 1.45), (1.05, 0.84, z + 1.45)]
    g.prism(gl0, gl1, "glass")
    g.box(1.0, 1.8, -0.86, 0.86, z + 1.45, z + 1.52, col)
    for s in (-1, 1):
        g.face([(1.22, s * 0.91, z + 0.76), (1.3, s * 0.91, z + 0.76), (1.3, s * 0.85, z + 1.44), (1.22, s * 0.85, z + 1.44)], col, (0, s, 0))
        g.box(2.38, 2.46, s * 0.68 - 0.13, s * 0.68 + 0.13, z + 0.45, z + 0.58, "lamp")
        g.box(1.9, 1.98, s * 0.97, s * 0.97 + s * 0.04, z + 0.9, z + 1.0, "metal")             # mirror
    g.box(2.44, 2.52, -0.95, 0.95, z - 0.05, z + 0.15, "metal")                          # bumper
    g.box(2.46, 2.5, -0.2, 0.2, z + 0.18, z + 0.4, "steel")                               # grille
    # flatbed
    g.box(-2.45, 0.95, -0.95, 0.95, z + 0.1, z + 0.2, "wood_mid")
    for s in (-1, 1):
        g.box(-2.45, 0.95, s * 0.95 - 0.04, s * 0.95 + 0.04, z + 0.2, z + 0.62, col, shade=0.95)
        g.box(-2.45, 0.95, s * 0.95 - 0.05, s * 0.95 + 0.05, z + 0.58, z + 0.62, "metal")
    g.box(-2.49, -2.41, -0.95, 0.95, z + 0.2, z + 0.62, col, shade=0.95)
    g.box(0.9, 0.98, -0.95, 0.95, z + 0.2, z + 1.15, "metal")                            # headboard
    for s in (-1, 1):
        g.box(-2.5, -2.45, s * 0.7 - 0.12, s * 0.7 + 0.12, z + 0.15, z + 0.3, "red")
        for xx in (-1.65, 1.6):
            g.wheel((xx, s * 0.82, 0.36), 0.27, 0.12, 10, "black", axis="y")
            g.cyl(xx, s * 0.93, 0.3, 0.42, 0.04, 6, "steel")
    g.box(-2.52, -2.47, -0.25, 0.25, z + 0.0, z + 0.12, "yellow")                          # plate
    # load: a few crates / sacks so it reads as working
    for i in range(3):
        g.box(-2.2 + i * 0.75, -1.6 + i * 0.75, -0.6, 0.1, z + 0.2, z + 0.65, ("wood_light", "khaki", "blue")[i])
    g.ground_shadow(0, 0, 2.7, 1.15)
    return g


def p_fence_chain(L=4.0):
    g = G()
    h = 2.0
    for x in (0.0, L):
        g.cyl(x, 0, 0, h + 0.35, 0.045, 6, "steel")
    g.beam((0, 0, h), (L, 0, h), 0.04, 0.04, "steel")
    g.beam((0, 0, 0.1), (L, 0, 0.1), 0.03, 0.03, "steel")
    g.k2_wall(F0, 0, L, 0.08, h, 0.0, "chainlink", two_sided=True)
    for x in (0.0, L):
        g.beam((x, 0, h + 0.05), (x, -0.3, h + 0.35), 0.03, 0.03, "steel")
    for k in range(3):   # barbed wire strands
        g.polyline([(0, -0.1 * k, h + 0.15 + 0.1 * k), (L / 2, -0.1 * k, h + 0.1 + 0.1 * k), (L, -0.1 * k, h + 0.15 + 0.1 * k)], 0.012, "wire")
    return g


def p_container(c):
    g = G()
    L, Wd, H = 6.06, 2.44, 2.59
    x0, x1, y0, y1 = -L / 2, L / 2, -Wd / 2, Wd / 2
    tile = CORR[c]
    for F, Ln in ((Fr((x0, y0, 0), (1, 0, 0)), L), (Fr((x1, y1, 0), (-1, 0, 0)), L), (Fr((x0, y1, 0), (0, -1, 0)), Wd)):
        g.k2_wall(F, 0, Ln, 0.1, H - 0.1, 0.0, tile, step=1.2)
    Fd = Fr((x1, y0, 0), (0, 1, 0))     # door end
    g.k2_wall(Fd, 0, Wd, 0.1, H - 0.1, 0.0, tile, step=1.2, shade=0.95)
    for a in (Wd * 0.25, Wd * 0.75):
        for zz in (0.3, H - 0.3):
            g.fbox(Fd, a - 0.05, a + 0.05, zz - 0.04, zz + 0.04, 0, 0.05, "steel")
        g.beam(Fd.p(a, 0.25, 0.06), Fd.p(a, H - 0.25, 0.06), 0.035, 0.035, "steel")
    g.fbox(Fd, Wd / 2 - 0.02, Wd / 2 + 0.02, 0.1, H - 0.1, 0, 0.03, "metal")
    g.box(x0, x1, y0, y1, H - 0.1, H, "steel" if c == "galv" else "metal", shade=0.9)
    g.box(x0, x1, y0, y1, 0.0, 0.1, "metal")
    for x in (x0, x1 - 0.18):
        for y in (y0, y1 - 0.18):
            g.box(x, x + 0.18, y, y + 0.18, 0, H, "metal")
    g.ground_shadow(0, 0, L / 2 + 0.3, Wd / 2 + 0.3)
    return g


# ================================================================== residential ground floors c..f
LAY2 = {
    "c": {4: [("garage", 0.3, 2.6), ("door", 3.35)], 6: [("win", 1.0), ("garage", 1.9, 4.5), ("door", 5.35)],
          8: [("win", 1.1), ("door", 2.6), ("garage", 3.9, 7.4)]},
    "d": {W: [(k, a) for k, a in GROUND_LAYOUT[W]] for W in (4, 6, 8)},
    "e": {4: [("shop", 0.3, 2.55), ("door", 3.35)], 6: [("shop", 0.3, 3.9), ("door", 5.0)], 8: [("shop", 0.3, 5.3), ("door", 6.6)]},
}
LAY2["f"] = LAY2["e"]


def g_door(g, F, a, cw, name, step=True):
    a0, a1, z0, z1 = a - 0.55, a + 0.55, 0.15 if step else 0.0, 2.65
    trim = cw["trim"]
    k = dict(skip=("back",))
    reveal(g, F, a0, a1, z0, z1, 0.25, cw["wall"])
    ds = cw["door"]
    g.face([F.p(a0, z0, -0.25), F.p(a1, z0, -0.25), F.p(a1, 2.15, -0.25), F.p(a0, 2.15, -0.25)], ds, tuple(F.n), zr=(z0, 2.15), glob=False)
    glass(g, F, a0, a1, 2.2, z1, -0.25, lit_glass(name, a, "door"))
    g.fbox(F, a0, a1, 2.15, 2.22, -0.25, -0.2, ds, skip=("back",), glob=False)
    for p0, p1 in ((0.35, 1.05), (1.25, 2.0)):
        g.fbox(F, a0 + 0.12, a1 - 0.12, p0, p1, -0.25, -0.22, ds, skip=("back",), shade=1.12, glob=False)
    g.fbox(F, a0 - 0.14, a0, z0, z1 + 0.14, 0, 0.06, trim, **k)
    g.fbox(F, a1, a1 + 0.14, z0, z1 + 0.14, 0, 0.06, trim, **k)
    g.fbox(F, a0, a1, z1, z1 + 0.14, 0, 0.06, trim, **k)
    if step:
        g.fbox(F, a0 - 0.2, a1 + 0.2, -0.3, 0.15, 0, 0.42, "stone_light", skip=("back",), glob=False)
    g.fbox(F, a1 + 0.3, a1 + 0.52, 2.1, 2.26, 0, 0.03, "blue", skip=("back",), glob=False)
    return (a0, a1, z0, z1)


def g_window(g, F, a, cw, name, sill_pot=False):
    a0, a1, z0, z1 = a - 0.55, a + 0.55, 1.05, 2.5
    trim = cw["trim"]
    k = dict(skip=("back",))
    reveal(g, F, a0, a1, z0, z1, 0.18, cw["wall"])
    glass(g, F, a0, a1, z0, z1, -0.18, lit_glass(name, a))
    sash(g, F, a0 + 0.02, a1 - 0.02, z0 + 0.02, z1 - 0.02, -0.16, "white", split=0.7)
    g.fbox(F, a0 - 0.1, a0, z0, z1 + 0.1, 0, 0.05, trim, **k)
    g.fbox(F, a1, a1 + 0.1, z0, z1 + 0.1, 0, 0.05, trim, **k)
    g.fbox(F, a0, a1, z1, z1 + 0.1, 0, 0.05, trim, **k)
    g.fbox(F, a0 - 0.15, a1 + 0.15, z0 - 0.08, z0, 0, 0.16, trim, **k)
    if sill_pot:
        pot(g, F.p(a - 0.25, 0, 0.08), z0)
        pot(g, F.p(a + 0.25, 0, 0.08), z0, "flower_pink")
    return (a0, a1, z0, z1)


def ground2(W, cname, var, name):
    # c: garage door (roll-up shutter) + entrance; d: plain door, no grille, sill pots; e: small shopfront;
    # f: the same shopfront closed behind a graffitied roll-up shutter.
    cw = COLORWAYS[cname]
    g = G(glob=True, ao=True, tint=tint_for(name))
    r = random.Random(hsh(name))
    F = F0
    wall, trim = cw["wall"], cw["trim"]
    lay = LAY2[var][W]
    holes = []
    for it in lay:
        if it[0] == "door":
            holes.append((it[1] - 0.55, it[1] + 0.55, 0.15 if var != "d" else 0.0, 2.65))
        elif it[0] == "win":
            holes.append((it[1] - 0.55, it[1] + 0.55, 1.05, 2.5))
        elif it[0] == "garage":
            holes.append((it[1], it[2], 0.0, 2.5))
        else:
            holes.append((it[1], it[2], 0.05, 2.6))
    g.grime = make_grime([(F, h[0] - 0.15, h[1] + 0.15, h[2] - 0.08) for it, h in zip(lay, holes) if it[0] == "win"], [F], [(GF - 0.12, 0.9, 0.3)])
    wall_holes(g, F, 0, W, SKIRT, GF, holes, wall)
    g.grime = None
    k = dict(skip=("back",))
    x = 0.0
    for c0, c1 in sorted((h[0] - 0.12, h[1] + 0.12) for h in holes if h[2] < 0.5) + [(W, W)]:
        if min(c0, W) > x + 0.05:
            g.fbox(F, x, min(c0, W), SKIRT, 0.45 if var == "d" else 0.6, 0, 0.05, "stone", **k)
        x = max(x, c1)
    tint = SHUT_TINT[hsh(name, "t") % 4]
    for it, h in zip(lay, holes):
        a0, a1, z0, z1 = h
        if it[0] == "door":
            g_door(g, F, it[1], cw, name, step=var != "d")
        elif it[0] == "win":
            g_window(g, F, it[1], cw, name, sill_pot=(var == "d"))
            if var != "d":
                grille(g, F, a0 + 0.02, a1 - 0.02, z0 + 0.02, z1 - 0.02, 0.06)
        elif it[0] == "garage":
            reveal(g, F, a0, a1, z0, z1, 0.2, wall)
            zc = z1 - 0.32
            g.fbox(F, a0, a1, zc, z1, -0.2, -0.02, "metal_light", shade=0.85)
            g.k2([F.p(a0, 0, -0.17), F.p(a1, 0, -0.17), F.p(a1, zc, -0.17), F.p(a0, zc, -0.17)], "kepenk", tuple(F.n),
                 ((0, 0.25), (1, 0.25), (1, 1), (0, 1)), tint)
            g.fbox(F, a0 - 0.14, a1 + 0.14, z1, z1 + 0.16, 0, 0.07, trim, **k)
            for a in (a0 - 0.14, a1):
                g.fbox(F, a, a + 0.14, 0, z1, 0, 0.07, trim, **k)
            g.fbox(F, a0, a1, -0.3, 0.02, 0, 0.5, "concrete", skip=("back",), glob=False)   # kerb ramp
            if r.random() < 0.5:
                gw = min(2.0, a1 - a0 - 0.3)
                gm = (a0 + a1) / 2
                g.k2([F.p(gm - gw / 2, 0.3, -0.16), F.p(gm + gw / 2, 0.3, -0.16), F.p(gm + gw / 2, 0.3 + gw / 2, -0.16),
                      F.p(gm - gw / 2, 0.3 + gw / 2, -0.16)], r.choice(["graffiti_a", "graffiti_b"]), tuple(F.n))
        else:   # shopfront
            reveal(g, F, a0, a1, z0, z1, 0.25, wall)
            board = ("wood_dark", "green_dark", "oxblood", "blue", "teal_dark")[hsh(name, "b") % 5]
            g.fbox(F, a0 - 0.1, a1 + 0.1, z1 + 0.05, z1 + 0.62, 0, 0.1, board, **k)
            g.fbox(F, a0 - 0.14, a1 + 0.14, z1 + 0.62, z1 + 0.7, 0, 0.14, trim, **k)
            if var == "e":
                dw = 0.95
                wa1 = a1 - dw - 0.08
                shop_window_cards(g, F, a0 + 0.04, wa1, 0.5, z1 - 0.05, -0.25, ("int_shop", "int_cafe", "int_tech")[hsh(name) % 3], 2, name)
                sash(g, F, a0 + 0.02, wa1, 0.5, z1 - 0.03, -0.23, "wood_dark", split=0.8, vbars=1)
                g.face([F.p(a0, z0, -0.24), F.p(wa1, z0, -0.24), F.p(wa1, 0.5, -0.24), F.p(a0, 0.5, -0.24)], board, tuple(F.n), glob=False)
                glass(g, F, wa1 + 0.08, a1 - 0.04, 0.9, z1 - 0.05, -0.25, lit_glass(name, "sd"))
                g.face([F.p(wa1 + 0.08, z0, -0.24), F.p(a1 - 0.04, z0, -0.24), F.p(a1 - 0.04, 0.9, -0.24), F.p(wa1 + 0.08, 0.9, -0.24)], board, tuple(F.n), glob=False)
                sash(g, F, wa1 + 0.06, a1 - 0.02, z0, z1 - 0.03, -0.23, "metal", split=0, vbars=0)
                if hsh(name, "aw") % 2:
                    c1 = ("red", "green", "blue", "orange", "yellow")[hsh(name, "c") % 5]
                    awning(g, F, a0 - 0.05, a1 + 0.05, z1 + 0.02, 0.9, c1, "awn_white", drop=0.45)
                g.fbox(F, a0 - 0.1, a1 + 0.1, -0.3, 0.05, 0, 0.3, "stone_light", skip=("back",), glob=False)
            else:
                zc = z1 - 0.3
                g.fbox(F, a0, a1, zc, z1, -0.2, -0.02, "metal_light", shade=0.85)
                g.k2([F.p(a0, z0, -0.15), F.p(a1, z0, -0.15), F.p(a1, zc, -0.15), F.p(a0, zc, -0.15)], "kepenk", tuple(F.n),
                     ((0, 0.25), (1, 0.25), (1, 1), (0, 1)), tint)
                gw = min(2.4, a1 - a0 - 0.2)
                gm = a0 + (a1 - a0) * r.uniform(0.4, 0.6)
                g.k2([F.p(gm - gw / 2, 0.2, -0.14), F.p(gm + gw / 2, 0.2, -0.14), F.p(gm + gw / 2, 0.2 + gw / 2, -0.14),
                      F.p(gm - gw / 2, 0.2 + gw / 2, -0.14)], r.choice(["graffiti_a", "graffiti_b"]), tuple(F.n))
                pk = r.randrange(4)
                for i in range(2):
                    px = a0 + 0.35 + i * 0.5
                    g.k2([F.p(px - 0.22, 1.2, -0.13 + i * 0.002), F.p(px + 0.22, 1.2, -0.13 + i * 0.002),
                          F.p(px + 0.22, 1.79, -0.13 + i * 0.002), F.p(px - 0.22, 1.79, -0.13 + i * 0.002)], f"poster_{(pk + i) % 4}", tuple(F.n))
    plain(g, Fr((0, D, 0), (0, -1, 0)), 0, D, SKIRT, GF, wall, 0.93)
    plain(g, Fr((W, 0, 0), (0, 1, 0)), 0, D, SKIRT, GF, wall, 0.93)
    plain(g, Fr((W, D, 0), (-1, 0, 0)), 0, W, SKIRT, GF, wall, 0.85)
    if cw["pipe"]:
        drainpipe(g, W - 0.18, 0.0, GF - 0.2)
    return g


# ================================================================== roofs
def roof_gable(W, front=False, sw="roof", strip="roof_dark"):
    # front=False: ridge parallel to the street; front=True: gable end (pediment) faces the street.
    g = G()
    e = 0.45
    if not front:
        h = (D / 2 + e) * 0.48
        x0, x1, y0, y1 = -e, W + e, -e, D + e
        ridge = [(x0, D / 2, h), (x1, D / 2, h)]
        slopes = [[(x0, y0, 0), (x1, y0, 0), ridge[1], ridge[0]], [(x1, y1, 0), (x0, y1, 0), ridge[0], ridge[1]]]
        gables = [(Fr((0, D, 0), (0, -1, 0)), D), (Fr((W, 0, 0), (0, 1, 0)), D)]
    else:
        h = (W / 2 + e) * 0.62
        x0, x1, y0, y1 = -e, W + e, -e, D + e
        ridge = [(W / 2, y0, h), (W / 2, y1, h)]
        slopes = [[(x0, y1, 0), (x0, y0, 0), ridge[0], ridge[1]], [(x1, y0, 0), (x1, y1, 0), ridge[1], ridge[0]]]
        gables = [(F0, W), (Fr((W, D, 0), (-1, 0, 0)), W)]
    c = (W / 2, D / 2, -1.0)
    g.poly_out(slopes, sw, c, (0, h))
    for q in slopes:
        g.face(q[::-1], "wood_light", (0, 0, -1), shade=0.6)
    for F, L in gables:   # gable infill + timber bargeboards
        z0 = h * e / (L / 2 + e)
        g.face([F.p(0, 0), F.p(L, 0), F.p(L, z0), F.p(L / 2, h), F.p(0, z0)], "trim", tuple(F.n))
        if front:
            ow = Vector(F.p(L / 2, h * 0.45, 0.02))
            seg = 10
            ring = [tuple(ow + F.u * 0.32 * math.cos(2 * math.pi * i / seg) + Z * 0.32 * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
            g.face(ring, "wood_dark", tuple(F.n), glob=False)
        for s in (0, 1):
            a = Vector(F.p(-e if s == 0 else L + e, -0.05, e))
            b = Vector(F.p(L / 2, h + 0.05, e))
            g.beam(tuple(a), tuple(b), 0.22, 0.06, "wood_dark")
    for i in range(1, 6):   # tile courses
        t = i / 6
        for q in slopes:
            a = Vector(q[0]).lerp(Vector(q[3]), t) + Vector((0, 0, 0.02))
            b = Vector(q[1]).lerp(Vector(q[2]), t) + Vector((0, 0, 0.02))
            g.beam(tuple(a), tuple(b), 0.06, 0.04, strip)
    g.beam(ridge[0], ridge[1], 0.16, 0.12, strip)
    for q in slopes:
        g.beam(q[0], q[1], 0.1, 0.12, "trim")
    cx, cy = W * 0.7, D * 0.66
    hz = h * 0.6
    g.box(cx - 0.3, cx + 0.3, cy - 0.3, cy + 0.3, 0, hz + 0.9, "coral", skip=("bottom",))
    g.box(cx - 0.38, cx + 0.38, cy - 0.38, cy + 0.38, hz + 0.9, hz + 1.0, "stone_light")
    return g


def roof_flat_x(W, kind):
    g = roof_flat(W)
    r = random.Random(hsh("rf", W, kind))
    if kind == "tanks":
        g.merge(p_water_tank(), lambda v: Matrix.Rotation(0.2, 3, "Z") @ v + Vector((W * 0.32, 3.2, 0)))
        for i, (x, y, c) in enumerate(((W * 0.72, 5.6, "white"), (W * 0.42, 7.3, "black"), (W * 0.8, 3.0, "blue"))[:2 if W == 4 else 3]):
            g.cyl(x, y, 0, 0.12, 0.62, 8, "concrete")
            g.cyl(x, y, 0.12, 1.45, 0.55, 12, c, r1=0.5)
            g.cyl(x, y, 1.45, 1.55, 0.2, 8, c)
            g.polyline([(x, y - 0.55, 0.4), (x, y - 1.2, 0.15), (x - 0.8, y - 1.2, 0.15)], 0.04, "steel")
            g.ground_shadow(x, y, 0.75, 0.75, 0.01)
    elif kind == "dishes":
        mx, my = W * 0.45, 4.5
        g.cyl(mx, my, 0, 3.0, 0.05, 6, "steel")
        g.box(mx - 0.3, mx + 0.3, my - 0.3, my + 0.3, 0, 0.12, "concrete")
        for i, (z, yaw) in enumerate(((1.0, 0.3), (1.7, -0.5), (2.4, 1.1))):
            R = Matrix.Rotation(yaw, 3, "Z")
            g.merge(p_dish(), lambda v, R=R, z=z: R @ v + Vector((mx, my, z)))
        for x in (W * 0.15, W * 0.85):
            R = Matrix.Rotation(r.uniform(-0.6, 0.6), 3, "Z")
            g.merge(p_dish(), lambda v, R=R, x=x: R @ (v * 1.3) + Vector((x, 0.22, 0.75)))
        g.merge(p_antenna(), lambda v: v + Vector((W * 0.75, 6.5, 0)))
        g.merge(p_antenna(), lambda v: Matrix.Rotation(0.9, 3, "Z") @ v + Vector((W * 0.25, 7.6, 0)))
    elif kind == "terrace":
        g.tile_plane(0.22, W - 0.22, 0.22, D - 3.4 if W >= 6 else D - 0.22, 0.02, "paver")
        railing(g, Fr((0, 0.22, 0.85), (1, 0, 0)), 0.0, W, 0, -0.04, 0.0, "metal", h=0.7, step=0.16, sides=False)
        for x in (0.6, W - 0.6):
            g.cyl(x, 1.4, 0, 2.0, 0.035, 5, "steel")
            g.cyl(x, 6.0, 0, 2.0, 0.035, 5, "steel")
        laundry_line(g, (0.6, 1.4, 1.95), (W - 0.6, 1.4, 1.95), 0.18, max(3, int(W)), seed=W)
        if W >= 6:
            laundry_line(g, (0.6, 6.0, 1.95), (W - 0.6, 6.0, 1.95), 0.15, max(3, int(W) - 1), seed=W + 7)
        for i, x in enumerate((W * 0.3, W * 0.55)):   # plastic chairs + table
            g.box(x - 0.22, x + 0.22, 3.4 - 0.22, 3.4 + 0.22, 0.42, 0.46, "white")
            g.box(x - 0.22, x + 0.22, 3.6, 3.64, 0.46, 0.85, "white")
            for sx in (-1, 1):
                for sy in (-1, 1):
                    g.box(x + sx * 0.19 - 0.02, x + sx * 0.19 + 0.02, 3.4 + sy * 0.19 - 0.02, 3.4 + sy * 0.19 + 0.02, 0, 0.42, "white")
        g.cyl(W * 0.42, 2.7, 0, 0.7, 0.04, 5, "steel")
        g.cyl(W * 0.42, 2.7, 0.7, 0.74, 0.38, 10, "white")
        for x in (0.5, W - 0.5):
            pot(g, (x, 0.55, 0), 0.0, "flower_red", tall=(x > 1))
        g.ground_shadow(W * 0.42, 3.0, 1.0, 0.8, 0.03)
    return g


# ================================================================== çarşı
def stall_frame(g, w=2.2, d=1.1, top=("red", "awn_white")):
    for x in (-w / 2, w / 2):
        for y in (-d / 2, d / 2):
            g.cyl(x, y, 0, 2.25 if y < 0 else 2.45, 0.03, 5, "steel")
    g.box(-w / 2, w / 2, -d / 2, d / 2, 0.78, 0.84, "wood_mid")
    for x in (-w / 2 + 0.06, w / 2 - 0.06):
        g.box(x - 0.04, x + 0.04, -d / 2 + 0.05, d / 2 - 0.05, 0, 0.78, "wood_mid")
    n = 6
    for i in range(n):   # striped canvas roof, front valance
        xa, xb = -w / 2 - 0.1 + (w + 0.2) * i / n, -w / 2 - 0.1 + (w + 0.2) * (i + 1) / n
        c = top[i % 2]
        q = [(xa, -d / 2 - 0.25, 2.25), (xb, -d / 2 - 0.25, 2.25), (xb, d / 2 + 0.1, 2.47), (xa, d / 2 + 0.1, 2.47)]
        g.face(q, c, (0, -0.2, 1), (2.0, 2.5))
        g.face(q[::-1], c, (0, 0.2, -1), (2.0, 2.5), shade=0.65)
        v = [(xa, -d / 2 - 0.25, 2.25), (xb, -d / 2 - 0.25, 2.25), (xb, -d / 2 - 0.25, 2.03), ((xa + xb) / 2, -d / 2 - 0.25, 1.98), (xa, -d / 2 - 0.25, 2.03)]
        g.face(v, c, (0, -1, 0), (1.9, 2.3))
        g.face(v[::-1], c, (0, 1, 0), (1.9, 2.3), shade=0.7)
    g.ground_shadow(0, 0, w / 2 + 0.4, d / 2 + 0.5, 0, 0.8)


def sack(g, x, y, fill, h=0.5):
    g.cyl(x, y, 0, h, 0.22, 8, "khaki", r1=0.2)
    g.torus((x, y, h), 0.2, 0.045, 8, 4, "khaki")
    g.cyl(x, y, h - 0.05, h + 0.1, 0.19, 8, fill, r1=0.02)


def p_stall(kind):
    g = G()
    r = random.Random(hsh("stall", kind))
    if kind == "fruit":
        stall_frame(g, top=("green", "awn_white"))
        for i in range(3):
            for j in range(2):
                crate(g, (-0.7 + i * 0.7, -0.22 + j * 0.45, 0), 0.0, ("orange", "red", "green", "yellow", "flower_red", "orange")[i * 2 + j], z=0.84)
        crate(g, (-0.5, -0.9, 0), 0.0, "red")
        crate(g, (0.4, -0.95, 0), 0.0, "green")
    elif kind == "spice":
        stall_frame(g, top=("orange", "awn_white"))
        cols = ["red", "orange", "mustard", "wood_mid", "plant", "yellow", "flower_red", "rust"]
        for i in range(4):
            for j in range(2):
                x, y = -0.78 + i * 0.52, -0.25 + j * 0.48
                g.box(x - 0.24, x + 0.24, y - 0.21, y + 0.21, 0.84, 0.92, "wood_light")
                g.cyl(x, y, 0.92, 1.18 + 0.05 * j, 0.2, 8, cols[(i * 2 + j) % 8], r1=0.015)
        for i, c in enumerate(("red", "mustard", "plant", "wood_mid")):
            sack(g, -0.75 + i * 0.5, -0.85, c)
    else:   # textile
        stall_frame(g, top=("fabric_purple", "awn_white"))
        g.beam((-1.1, 0.5, 2.0), (1.1, 0.5, 2.0), 0.03, 0.03, "steel")
        for i in range(6):
            garment(g, (-0.9 + i * 0.36, 0.5, 1.98), r.choice(["shirt", "dress", "towel", "pants"]), FABRICS[i % len(FABRICS)], 0.0)
        for i in range(4):
            x = -0.75 + i * 0.5
            for k in range(4):
                g.box(x - 0.2, x + 0.2, -0.4, -0.05, 0.84 + k * 0.07, 0.9 + k * 0.07, FABRICS[(i + k * 3) % len(FABRICS)])
    return g


def p_sacks():
    g = G()
    for i, (x, y, c) in enumerate(((-0.45, 0, "red"), (0.0, 0.05, "mustard"), (0.45, 0, "wood_mid"), (-0.22, 0.45, "plant"), (0.25, 0.45, "orange"))):
        sack(g, x, y, c, 0.5 + 0.06 * (i % 2))
    g.ground_shadow(0, 0.2, 0.85, 0.6)
    return g


def p_rail(kind, L):
    # Wall rail with hanging goods; origin = left end on the wall plane at rail height, goods hang below.
    g = G()
    o = 0.25 if kind != "lamps" else 0.7
    g.beam((0, -o, 0), (L, -o, 0), 0.04, 0.04, "steel")
    for x in (0.05, L - 0.05):
        g.beam((x, 0, 0.0), (x, -o, 0), 0.04, 0.04, "steel")
        g.box(x - 0.06, x + 0.06, -0.03, 0, -0.08, 0.08, "metal")
    if kind == "carpets":
        n = int(L / 1.25)
        for i in range(n):
            x0 = 0.15 + i * 1.25
            k = (i * 2 + 1) % 5
            uv = ((k / 5, 0), ((k + 1) / 5, 0), ((k + 1) / 5, 1), (k / 5, 1))
            y = -o - 0.04 - 0.02 * (i % 2)
            g.k2([(x0, y, -1.95), (x0 + 1.05, y, -1.95), (x0 + 1.05, y, 0.0), (x0, y, 0.0)], "carpets", (0, -1, 0), uv, two_sided=True)
        g.wall_shadow(L / 2, -1.0, L / 2, 1.1, 0.7)
    elif kind == "bags":
        g.k2([(0.1, -o - 0.03, -1.4), (L - 0.1, -o - 0.03, -1.4), (L - 0.1, -o - 0.03, 0.05), (0.1, -o - 0.03, 0.05)], "bags", (0, -1, 0), two_sided=True)
        g.wall_shadow(L / 2, -0.7, L / 2, 0.8, 0.6)
    else:
        for i in range(5):
            x = 0.3 + i * (L - 0.6) / 4
            uv = ((i / 5, 0), ((i + 1) / 5, 0), ((i + 1) / 5, 1), (i / 5, 1))
            hh = 0.9
            for ax in ((1, 0, 0), (0, 1, 0)):
                a = Vector(ax) * 0.25
                c = Vector((x, -o, -hh))
                g.k2([tuple(c - a), tuple(c + a), tuple(c + a + Z * hh), tuple(c - a + Z * hh)], "lamps", tuple(Vector(ax).cross(Z)), uv, two_sided=True)
    return g


def p_canopy(L=6.0, cols=("red", "awn_white"), posts=True):
    # Covered-bazaar fabric canopy over the street: arched steel ribs at x = 0 and L, striped double-skin cloth
    # (0.05 m thick) sagging between them, scalloped valances along both edges. Spans y = -4..4, eave z 4.2.
    g = G()
    hw, ze, zc, t = 4.0, 4.2, 5.4, 0.05
    ny, nx = 10, 6
    arch = lambda y: ze + (zc - ze) * (1 - (y / hw) ** 2)
    sag = lambda x: 0.35 * math.sin(math.pi * x / L)
    P = lambda x, y, dz=0.0: (x, y, arch(y) - sag(x) * (0.4 + 0.6 * (1 - (y / hw) ** 2)) + dz)
    zr = (ze - 0.5, zc + 0.1)
    for i in range(nx):
        x0, x1 = L * i / nx, L * (i + 1) / nx
        c = cols[i % 2]
        for j in range(ny):
            y0, y1 = -hw + 2 * hw * j / ny, -hw + 2 * hw * (j + 1) / ny
            top = [P(x0, y0, t), P(x1, y0, t), P(x1, y1, t), P(x0, y1, t)]
            bot = [P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1)]
            g.face(top, c, (0, -y0 * 0.2, 1), zr)
            g.face(bot[::-1], c, (0, y0 * 0.2, -1), zr, shade=0.72)
        for y, s in ((-hw, -1), (hw, 1)):   # edge thickness + scalloped valance
            g.face([P(x0, y), P(x1, y), P(x1, y, t), P(x0, y, t)], c, (0, s, 0), zr, shade=0.85)
            a, b = Vector(P(x0, y)), Vector(P(x1, y))
            v = [tuple(a), tuple(b), tuple(b - Z * 0.3), tuple((a + b) / 2 - Z * 0.42), tuple(a - Z * 0.3)]
            g.face(v, c, (0, s, 0), zr, shade=0.95)
            g.face(v[::-1], c, (0, -s, 0), zr, shade=0.6)
    g.polyline([(0.0, -hw + 2 * hw * j / 12, arch(-hw + 2 * hw * j / 12) + t + 0.04) for j in range(13)], 0.07, "metal")
    if posts:
        for y in (-hw, hw):
            g.cyl(0.0, y, 0, ze, 0.06, 6, "metal")
    g.polyline([(L / 2, -hw, ze - 0.02), (L / 2, hw, ze - 0.02)], 0.012, "wire")
    for x in (L * 0.25, L * 0.75):
        g.polyline([(x, 0, arch(0) - sag(x) - 0.02), (x, 0, arch(0) - sag(x) - 0.6)], 0.01, "wire")
        g.sphere((x, 0, arch(0) - sag(x) - 0.7), 0.12, 6, 4, "lamp")
    return g


# ================================================================== sahil
def p_quay_rail(L=4.0, end=False):
    g = G()
    if end:
        g.cyl(0, 0, 0, 1.05, 0.09, 8, "teal_dark")
        g.sphere((0, 0, 1.12), 0.11, 8, 4, "teal_dark")
        g.cyl(0, 0, 0, 0.08, 0.15, 8, "metal")
        return g
    for x in (0.0, L / 2):
        g.cyl(x, 0, 0, 1.0, 0.045, 6, "teal_dark")
        g.cyl(x, 0, 0, 0.05, 0.09, 6, "metal")
    g.beam((0, 0, 1.0), (L, 0, 1.0), 0.07, 0.05, "teal_dark")
    for z in (0.55, 0.3):
        g.beam((0, 0, z), (L, 0, z), 0.03, 0.03, "teal_dark")
    return g


def p_bench():
    g = G()
    L = 1.8
    for x in (-0.75, 0.75):
        g.polyline([(x, -0.25, 0), (x, -0.2, 0.42), (x, 0.22, 0.44), (x, 0.28, 0)], 0.06, "metal")
        g.polyline([(x, 0.2, 0.44), (x, 0.3, 0.88)], 0.05, "metal")
    for i in range(4):
        y = -0.22 + i * 0.12
        g.box(-L / 2, L / 2, y, y + 0.09, 0.44, 0.48, "wood_light")
    for i in range(3):
        z = 0.56 + i * 0.12
        y = 0.22 + (z - 0.44) * 0.22
        g.box(-L / 2, L / 2, y, y + 0.03, z, z + 0.09, "wood_light")
    g.ground_shadow(0, 0, 1.05, 0.45)
    return g


def p_fisherman(bucket=True):
    # Standing angler behind the railing (rail at y = 0, sea toward -y); rod and line out over the water.
    g = G()
    y = 0.55
    for s in (-1, 1):
        g.cyl(s * 0.1, y, 0, 0.82, 0.075, 6, "fabric_blue", r1=0.085)
        g.box(s * 0.1 - 0.06, s * 0.1 + 0.06, y - 0.12, y + 0.06, 0, 0.08, "black")
    g.cyl(0, y, 0.82, 1.42, 0.2, 8, "green_dark", r1=0.17)
    g.cyl(0, y, 1.42, 1.5, 0.08, 6, "skin_dark")
    g.sphere((0, y, 1.62), 0.12, 8, 4, "skin_dark")
    g.cyl(0, y + 0.01, 1.68, 1.76, 0.13, 8, "red", r1=0.12)
    g.box(-0.1, 0.1, y - 0.22, y - 0.1, 1.68, 1.71, "red")
    hand = (0.08, y - 0.38, 1.08)
    for s in (-1, 1):
        g.polyline([(s * 0.2, y, 1.38), (s * 0.18, y - 0.2, 1.1), hand], 0.07, "green_dark")
    tip = (0.3, y - 3.6, 3.2)
    g.beam((0.04, y - 0.25, 0.9), tip, 0.03, 0.03, "black")
    g.cyl(0.05, y - 0.32, 0.95, 1.0, 0.05, 6, "steel")
    g.polyline([tip, (0.32, y - 3.8, 1.0), (0.33, y - 3.9, -1.5)], 0.006, "white")
    g.ground_shadow(0, y, 0.35, 0.3)
    if bucket:
        g.merge(p_bait_bucket(), lambda v: v + Vector((0.55, y + 0.05, 0)))
    return g


def p_bait_bucket():
    g = G()
    g.cyl(0, 0, 0, 0.3, 0.13, 8, "white", r1=0.15)
    g.cyl(0, 0, 0.24, 0.25, 0.145, 8, "sea", caps=True)
    g.polyline([(-0.15, 0, 0.3), (0, 0, 0.42), (0.15, 0, 0.3)], 0.012, "steel")
    g.box(0.15, 0.45, -0.12, 0.12, 0, 0.14, "fabric_blue")
    g.box(0.14, 0.46, -0.13, 0.13, 0.14, 0.17, "white")
    g.ground_shadow(0.12, 0, 0.4, 0.25)
    return g


def p_boat():
    # Moored wooden kayık: lofted hull (antifouling, white topsides, coloured sheer strake), deck, small
    # wheelhouse, mast, tyre fenders and a mooring line toward the quay (+y). Origin = waterline centre.
    g = G()
    L = 6.0
    st = []
    for i in range(9):
        t = i / 8
        x = -L / 2 + L * t
        w = 0.95 * math.sin(math.pi * (0.06 + 0.88 * t)) ** 0.7
        sheer = 0.75 + 0.35 * (2 * t - 1) ** 2 + (0.2 if t > 0.9 else 0)
        keel = -0.55 * math.sin(math.pi * (0.04 + 0.92 * t)) ** 0.5
        st.append([(x, -w, sheer), (x, -w * 0.85, 0.25), (x, -w * 0.45, keel * 0.7), (x, 0, keel),
                   (x, w * 0.45, keel * 0.7), (x, w * 0.85, 0.25), (x, w, sheer)])
    cols = ["fabric_blue", "white", "oxblood", "oxblood", "oxblood", "oxblood", "white", "fabric_blue"]
    for i in range(8):
        a, b = st[i], st[i + 1]
        for j in range(6):
            q = [a[j], a[j + 1], b[j + 1], b[j]]
            nrm = (0, -1 if j < 3 else 1, -0.4 if j in (2, 3) else 0.2)
            c = cols[j] if j < 3 else cols[j + 1]
            g.face(q, c, nrm, (-0.6, 1.2))
        g.face([a[0], b[0], b[6], a[6]], "wood_light", (0, 0, 1), (-0.6, 1.2), shade=0.9)
        g.face([a[0], a[6], b[6], b[0]], "wood_mid", (0, 0, -1), (-0.6, 1.2), shade=0.6)
    for i in (0, 8):
        g.face(st[i], "white", (-1 if i == 0 else 1, 0, 0), (-0.6, 1.2))
    for i in (2, 4, 6):   # thwarts
        g.box(st[i][0][0] - 0.03, st[i][0][0] + 0.03, -0.98, 0.98, st[i][0][2] - 0.04, st[i][0][2] + 0.02, "wood_mid")
    g.box(-1.6, -0.4, -0.6, 0.6, 0.8, 1.9, "white")
    g.box(-1.7, -0.3, -0.7, 0.7, 1.9, 1.98, "fabric_blue")
    for s in (-1, 1):
        glass(g, Fr((-1.5 if s < 0 else -0.5, s * 0.601, 0), (s, 0, 0)), 0, 0.9, 1.35, 1.75, 0.0, "glass")
    glass(g, Fr((-0.399, -0.5, 0), (0, 1, 0)), 0, 1.0, 1.3, 1.75, 0.0, "glass")
    g.cyl(0.9, 0, 0.8, 3.8, 0.05, 6, "wood_light")
    g.beam((0.9, 0, 3.2), (-2.6, 0, 1.3), 0.02, 0.02, "wire")
    for x in (-1.0, 0.8):
        g.wheel((x, 0.98, 0.45), 0.18, 0.07, 10, "black", axis="y")
    g.polyline([(2.9, 0.4, 1.0), (3.2, 1.6, 0.4), (3.4, 3.0, 1.2)], 0.025, "wood_light")
    g.ground_shadow(0, 0, 3.2, 1.1, 0.02, 0.5)
    return g


def p_sign_iskele():
    g = G()
    w, h, z = 3.4, 0.62, 3.2
    for x in (-w / 2 + 0.2, w / 2 - 0.2):
        g.cyl(x, 0, 0, z + h + 0.1, 0.07, 8, "teal_dark")
    g.box(-w / 2 - 0.06, w / 2 + 0.06, -0.06, 0.06, z - 0.06, z + h + 0.06, "teal_dark")
    for s in (1, -1):
        g.sign((0, -0.0605 * s, z + h / 2), (s, 0, 0), w, h, word_rect("İSKELE"))
    g.box(-0.62, 0.62, -0.05, 0.05, z - 0.95, z - 0.15, "teal_dark")
    for s in (1, -1):
        g.sign((0, -0.0505 * s, z - 0.55), (s, 0, 0), 1.12, 0.7, icon_rect("ferry"))
    g.ground_shadow(0, 0, 2.0, 0.4)
    return g


def p_ticket_booth():
    g = G(ao=True)
    w, d, h = 2.2, 1.6, 2.5
    x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2
    F = Fr((x0, y0, 0), (1, 0, 0))
    wall_holes(g, F, 0, w, 0, h, [(0.25, w - 0.25, 1.0, 2.05)], "white")
    for Fs, L in ((Fr((x1, y0, 0), (0, 1, 0)), d), (Fr((x1, y1, 0), (-1, 0, 0)), w), (Fr((x0, y1, 0), (0, -1, 0)), d)):
        plain(g, Fs, 0, L, 0, h, "white", 0.95)
        g.fbox(Fs, 0, L, 0, 0.7, 0, 0.03, "blue", skip=("back",))
    g.fbox(F, 0, w, 0, 0.7, 0, 0.03, "blue", skip=("back",))
    reveal(g, F, 0.25, w - 0.25, 1.0, 2.05, 0.1, "white")
    glass(g, F, 0.25, w - 0.25, 1.0, 2.05, -0.1, "glassLit")
    sash(g, F, 0.25, w - 0.25, 1.0, 2.05, -0.08, "blue", split=0, vbars=1)
    g.fbox(F, 0.2, w - 0.2, 0.95, 1.0, 0, 0.3, "steel")
    g.box(x0 - 0.3, x1 + 0.3, y0 - 0.35, y1 + 0.2, h, h + 0.16, "blue")
    g.fbox(F, 0.05, w - 0.05, h + 0.16, h + 0.56, 0.3, 0.38, "blue")
    g.sign(F.p(w / 2, h + 0.36, 0.381), (1, 0, 0), w - 0.2, 0.34, word_rect("BİLET"))
    Fs = Fr((x1, y0, 0), (0, 1, 0))
    g.sign(Fs.p(d / 2, 1.6, 0.011), tuple(Fs.u), 0.96, 0.6, icon_rect("ferry"))
    g.ground_shadow(0, 0, w / 2 + 0.5, d / 2 + 0.5)
    return g


# ================================================================== far-LOD blocks
def lod_mid(W, n, cname, name, shop=False):
    """Mid-distance stand-in (cityMap shows it 45..140 m, with the building's own roof, cumbas, shopfront and signs
    kept): the four walls only, painted from the LOD atlas with the bays stretched to the real window rhythm (one
    atlas bay per kit window: w4 1, w6 2, w8 3), a cornice band. shop: walls start over the ground floor, the real
    shopfront module stays. The game always uses the shop form (K_lodu): the real ground floor stays too."""
    g = G()
    r = random.Random(hsh(name.replace("lodu", "lodm")))
    col = wall_tint(COLORWAYS[cname]["wall"])
    up = r.choice(["lod_up_a", "lod_up_b"])
    gf = r.choice(["lod_gf_a", "lod_gf_b"])
    top = GF + n * FH
    bays = {4: 1, 6: 2, 8: 3}[W]
    for F, L, front in ((F0, W, True), (Fr((W, 0, 0), (0, 1, 0)), D, False), (Fr((W, D, 0), (-1, 0, 0)), W, False),
                        (Fr((0, D, 0), (0, -1, 0)), D, False)):
        shade = 1.0 if front else 0.92
        fu = bays / 4.0 if front else L / 8.0
        if not shop:
            g.face([F.p(0, SKIRT, 0), F.p(L, SKIRT, 0), F.p(L, 0, 0), F.p(0, 0, 0)], "stone", tuple(F.n), shade=0.8)
            g.k2([F.p(0, 0, 0), F.p(L, 0, 0), F.p(L, GF, 0), F.p(0, GF, 0)], gf, tuple(F.n),
                 ((0, 0), (fu, 0), (fu, 1), (0, 1)), col, shade)
        f = 0
        while f < n:
            k = min(2, n - f)
            z0, z1 = GF + f * FH, GF + (f + k) * FH
            g.k2([F.p(0, z0, 0), F.p(L, z0, 0), F.p(L, z1, 0), F.p(0, z1, 0)], up, tuple(F.n),
                 ((0, 0), (fu, 0), (fu, k / 2), (0, k / 2)), col, shade)
            f += k
    g.box(-0.08, W + 0.08, -0.12, D + 0.08, top - 0.3, top, "trim")   # cornice
    from kit_modules import edges
    edges(g, F0, W, GF, top - 0.3, dict(COLORWAYS[cname]))   # the colourway's quoins / pilasters, as on the facade
    return g


def lod_block(W, n, cname, name):
    # 1 box + roof, painted facade tiles from kit2 (4 bays x 2 floors per tile), tinted by the wall colour.
    g = G()
    r = random.Random(hsh(name))
    col = wall_tint(COLORWAYS[cname]["wall"])
    up = r.choice(["lod_up_a", "lod_up_b"])
    gf = r.choice(["lod_gf_a", "lod_gf_b"])
    top = GF + n * FH
    for F, L in ((F0, W), (Fr((W, 0, 0), (0, 1, 0)), D), (Fr((W, D, 0), (-1, 0, 0)), W), (Fr((0, D, 0), (0, -1, 0)), D)):
        shade = 1.0 if L == W else 0.92
        a = 0.0
        while a < L - 1e-6:
            ae = min(L, a + 8.0)
            fu = (ae - a) / 8.0
            g.face([F.p(a, SKIRT, 0), F.p(ae, SKIRT, 0), F.p(ae, 0, 0), F.p(a, 0, 0)], "stone", tuple(F.n), shade=0.8)
            g.k2([F.p(a, 0, 0), F.p(ae, 0, 0), F.p(ae, GF, 0), F.p(a, GF, 0)], gf, tuple(F.n),
                 ((0, 0), (fu, 0), (fu, 1), (0, 1)), col, shade)
            f = 0
            while f < n:
                k = min(2, n - f)
                z0, z1 = GF + f * FH, GF + (f + k) * FH
                g.k2([F.p(a, z0, 0), F.p(ae, z0, 0), F.p(ae, z1, 0), F.p(a, z1, 0)], up, tuple(F.n),
                     ((0, 0), (fu, 0), (fu, k / 2), (0, k / 2)), col, shade)
                f += k
            a = ae
    if r.random() < 0.5:
        e = 0.35
        h = (W / 2 + e) * 0.55
        r0, r1 = (W / 2, -e + W / 2 + e, top + h), (W / 2, D + e - W / 2 - e, top + h)
        x0, x1, y0, y1 = -e, W + e, -e, D + e
        hue = r.choice(["roof", "roof_pale", "roof_dark"])
        g.poly_out([[(x0, y0, top), (x1, y0, top), r0], [(x1, y1, top), (x0, y1, top), r1],
                    [(x0, y1, top), (x0, y0, top), r0, r1], [(x1, y0, top), (x1, y1, top), r1, r0]], hue, (W / 2, D / 2, top - 1), (top, top + h))
    else:
        g.box(0, W, 0, D, top, top + 0.6, "concrete", skip=("bottom",))
        g.box(W * 0.55, W * 0.85, D * 0.5, D * 0.8, top + 0.6, top + 2.0, "concrete", skip=("bottom",))
    return g
