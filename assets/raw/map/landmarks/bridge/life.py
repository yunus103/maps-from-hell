# People and street props shared by the bridge and kabatas landmark builds (imported by both build scripts).
# Everything is built in a local frame: Fr(x, y, z, fx, fy) stands at (x, y, z) and looks along (fx, fy);
# local coordinates are (a = to its right, b = forward, h = up).
import math

HAIR = ["black", "wood_dark", "black", "wood_mid", "steel"]


class Fr:
    def __init__(s, x, y, z, fx, fy):
        n = math.hypot(fx, fy)
        s.o, s.f = (x, y, z), (fx / n, fy / n)
        s.r = (s.f[1], -s.f[0])

    def __call__(s, a, b, h=0.0):
        return (s.o[0] + s.r[0] * a + s.f[0] * b, s.o[1] + s.r[1] * a + s.f[1] * b, s.o[2] + h)

    def d(s, a, b, h=0.0):
        return (s.r[0] * a + s.f[0] * b, s.r[1] * a + s.f[1] * b, h)

    def sub(s, a, b, h=0.0, turn=0.0):
        """Child frame at (a, b, h), turned left by `turn` radians."""
        c, si = math.cos(turn), math.sin(turn)
        p = s(a, b, h)
        return Fr(p[0], p[1], p[2], s.f[0] * c - s.f[1] * si, s.f[0] * si + s.f[1] * c)


def box(g, F, a0, a1, b0, b1, h0, h1, sw, shade=1.0, skip="u", zr=None):
    """Faces: t top, u under, l / r the sides (-a / +a), f / k front (+b) / back (-b)."""
    p = [F(a0, b0, h0), F(a1, b0, h0), F(a1, b1, h0), F(a0, b1, h0)]
    q = [F(a0, b0, h1), F(a1, b0, h1), F(a1, b1, h1), F(a0, b1, h1)]
    for k, pts, n in (("t", q, (0, 0, 1)), ("u", p, (0, 0, -1)), ("k", [p[0], p[1], q[1], q[0]], F.d(0, -1)),
                      ("r", [p[1], p[2], q[2], q[1]], F.d(1, 0)), ("f", [p[2], p[3], q[3], q[2]], F.d(0, 1)),
                      ("l", [p[3], p[0], q[0], q[3]], F.d(-1, 0))):
        if k not in skip:
            g.face(pts, sw, n, zr or (p[0][2], q[0][2] + 0.01), shade)


def limb(g, F, a, b, w, sw, shade=1.0, zr=None):
    """Triangular bar between two local points (3 faces, no caps)."""
    from mathutils import Vector
    p, q = Vector(F(*a)), Vector(F(*b))
    ax = (q - p).normalized()
    ref = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((F.f[0], F.f[1], 0))
    u = ax.cross(ref).normalized()
    v = ax.cross(u)
    off = [u * math.cos(t) * w * 0.6 + v * math.sin(t) * w * 0.6 for t in (0.5, 0.5 + 2 * math.pi / 3, 0.5 + 4 * math.pi / 3)]
    for i in range(3):
        j = (i + 1) % 3
        g.face([tuple(p + off[i]), tuple(p + off[j]), tuple(q + off[j]), tuple(q + off[i])], sw, tuple(off[i] + off[j]),
               zr or (min(p.z, q.z) - 0.05, max(p.z, q.z) + 0.05), shade)


def tube(g, F, a, b, rings, seg, sw, zr=None, shade=1.0, cap=True, sq=1.0):
    """Stacked rings [(r, h, forward offset)] round (a, b); sq squeezes the depth."""
    R = [[F(a + r * math.cos(2 * math.pi * i / seg), b + fo + sq * r * math.sin(2 * math.pi * i / seg), h)
          for i in range(seg)] for r, h, fo in rings]
    for ra, rb in zip(R, R[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            t = 2 * math.pi * (i + 0.5) / seg
            g.face([ra[i], ra[j], rb[j], rb[i]], sw, F.d(math.cos(t), math.sin(t), 0.15), zr, shade)
    if cap:
        g.face(R[-1], sw, (0, 0, 1), zr, shade)


def person(g, F, r, pose="stand", top=None, legs=None, hat=None, carry=None, skirt=False, seg=6):
    """A low-poly figure (~70 tris) in the anglers' style. pose: stand, walk, sit (hip at 0.46 m), wave, serve.
    r = random.Random; carry: bag / tray / None."""
    top = top or r.choice(["red", "fabric_blue", "mustard", "white", "teal_dark", "fabric_purple", "coral", "green_dark",
                           "turquoise", "orange", "pink", "oxblood"])
    legs = legs or r.choice(["metal", "fabric_blue", "wood_dark", "black", "khaki"])
    k = r.uniform(0.94, 1.05)
    sit = pose == "sit"
    hip = 0.5 if sit else 0.86 * k
    z0 = F.o[2]
    zr = (z0, z0 + 1.85)
    if skirt and not sit:
        tube(g, F, 0, 0, [(0.24, 0.32, 0), (0.15, hip, 0)], seg, legs, zr, 0.95, False, 0.8)
        for sa in (-0.08, 0.08):
            limb(g, F, (sa, 0, 0), (sa, 0, 0.34), 0.09, "skin_dark", 0.95, zr)
    elif sit:
        for sa in (-0.1, 0.1):
            box(g, F, sa - 0.075, sa + 0.075, -0.05, 0.42, hip - 0.1, hip + 0.05, legs, 0.95, "uk", zr)
            box(g, F, sa - 0.065, sa + 0.065, 0.28, 0.42, 0.0, hip - 0.1, legs, 0.85, "ut", zr)
    else:
        st = 0.2 if pose == "walk" else 0.0
        for sa, sb in ((-0.1, st), (0.1, -st)):
            limb(g, F, (sa, sb, 0.0), (sa * 0.9, 0, hip), 0.14, legs, 0.95, zr)
            box(g, F, sa - 0.06, sa + 0.06, sb - 0.08, sb + 0.17, 0.0, 0.08, "black", 1.0, "u", zr)
    sh = hip + 0.56 * k
    tube(g, F, 0, 0, [(0.17, hip - 0.04, 0), (0.22, sh - 0.08, 0.02), (0.12, sh + 0.02, 0.02)], seg, top, zr, 1.0, True, 0.72)
    # arms
    hand = {"stand": ((-0.3, 0.04, hip + 0.02), (0.3, 0.04, hip + 0.02)), "walk": ((-0.28, -0.2, hip + 0.06), (0.28, 0.2, hip + 0.08)),
            "sit": ((-0.18, 0.36, hip + 0.22), (0.18, 0.36, hip + 0.22)), "wave": ((-0.3, 0.04, hip + 0.02), (0.42, 0.12, sh + 0.45)),
            "serve": ((-0.24, 0.3, hip + 0.3), (0.24, 0.3, hip + 0.3))}[pose]
    for h, sx in zip(hand, (-1, 1)):
        limb(g, F, (sx * 0.2, 0.02, sh - 0.06), h, 0.095, top, 0.92, zr)
    # head, hair or hat
    hz = sh + 0.05
    tube(g, F, 0, 0.03, [(0.055, hz - 0.04, 0), (0.105, hz + 0.07, 0), (0.1, hz + 0.16, 0)], 5, "skin_dark", zr, 1.12, False)
    if hat == "scarf":
        tube(g, F, 0, 0.0, [(0.15, hz - 0.03, 0), (0.135, hz + 0.12, 0), (0.07, hz + 0.24, 0.01)], 5,
             r.choice(["pink", "turquoise", "lilac", "white"]), zr, 1.0)
    else:
        tube(g, F, 0, 0.005, [(0.122, hz + 0.1, 0), (0.115, hz + 0.18, 0), (0.05, hz + 0.24, 0)], 5, hat or r.choice(HAIR), zr, 1.1)
    if carry == "bag":
        box(g, F, 0.26, 0.38, -0.12, 0.16, hip - 0.4, hip - 0.05, r.choice(["red", "yellow", "white", "blue"]), 1.0, "", zr)
    elif carry == "tray":
        box(g, F, -0.24, 0.24, 0.22, 0.52, hip + 0.32, hip + 0.35, "metal_light", 1.1, "", zr)
        for a in (-0.12, 0.1):
            tube(g, F, a, 0.37, [(0.05, hip + 0.35, 0), (0.05, hip + 0.45, 0)], 4, "orange", zr, 1.1)


def person_lite(g, F, r, pose="sit", top=None, legs=None):
    """The cheap figure (~55 tris) for guests and passers-by seen from 20 m and more. pose: sit, stand, walk, serve."""
    top = top or r.choice(["red", "fabric_blue", "mustard", "white", "teal_dark", "coral", "turquoise", "orange", "pink"])
    legs = legs or r.choice(["metal", "fabric_blue", "wood_dark", "black"])
    zr = (F.o[2], F.o[2] + 1.8)
    sit = pose == "sit"
    hip = 0.5 if sit else 0.86
    if sit:
        box(g, F, -0.17, 0.17, -0.05, 0.42, hip - 0.08, hip + 0.06, legs, 0.95, "uk", zr)
        box(g, F, -0.15, 0.15, 0.3, 0.42, 0.0, hip - 0.08, legs, 0.85, "utlr", zr)
    else:
        st = 0.2 if pose == "walk" else 0.05
        for sa, sb in ((-0.1, st), (0.1, -st)):
            limb(g, F, (sa, sb, 0.0), (sa * 0.9, 0, hip), 0.16, legs, 0.95, zr)
    sh = hip + 0.56
    tube(g, F, 0, 0, [(0.2, hip - 0.04, 0), (0.18, sh, 0.02)], 5, top, zr, 1.0, True, 0.75)
    y = {"sit": (0.38, hip + 0.24), "serve": (0.34, hip + 0.3)}.get(pose, (0.06, hip))
    for sx in (-1, 1):
        limb(g, F, (sx * 0.2, 0.02, sh - 0.05), (sx * (0.2 if pose in ("sit", "serve") else 0.3), y[0], y[1]), 0.1, top, 0.9, zr)
    tube(g, F, 0, 0.03, [(0.1, sh + 0.02, 0), (0.105, sh + 0.18, 0)], 4, "skin_dark", zr, 1.12, False)
    tube(g, F, 0, 0.0, [(0.125, sh + 0.14, 0), (0.07, sh + 0.28, 0)], 4, r.choice(HAIR + ["wood_light", "white"]), zr, 1.1)
    if pose == "serve":
        box(g, F, -0.24, 0.24, 0.24, 0.54, hip + 0.32, hip + 0.36, "metal_light", 1.1, "u", zr)
        tube(g, F, 0.05, 0.38, [(0.09, hip + 0.36, 0), (0.05, hip + 0.44, 0)], 4, "red", zr, 1.1)


def chair_lite(g, F, sw):
    zr = (F.o[2], F.o[2] + 0.95)
    box(g, F, -0.22, 0.22, -0.2, 0.2, 0.4, 0.47, sw, 1.0, "uk", zr)
    box(g, F, -0.22, 0.22, -0.25, -0.2, 0.05, 0.94, sw, 0.95, "ulr", zr)
    limb(g, F, (0, 0.14, 0), (0, 0.12, 0.42), 0.06, "metal", 1.0, zr)


def table_set(g, F, cloth, half=0.42, food=True):
    """White-clothed table with two plates, bread and a bottle, cheap (~30 tris)."""
    zr = (F.o[2], F.o[2] + 0.85)
    box(g, F, -half, half, -half, half, 0.3, 0.76, cloth, 1.05, "u", zr)
    if not food:
        return
    for a, b, sw, w in ((-0.05, -0.24, "metal_light", 0.13), (0.05, 0.24, "metal_light", 0.13), (-0.26, 0.05, "bread", 0.08)):
        g.face([F(a - w, b, 0.785), F(a, b - w, 0.785), F(a + w, b, 0.785), F(a, b + w, 0.785)], sw, (0, 0, 1), zr, 1.05)
    tube(g, F, 0.24, -0.04, [(0.05, 0.76, 0), (0.03, 1.0, 0)], 4, "green_dark", zr, 1.2)


def chair(g, F, sw):
    zr = (F.o[2], F.o[2] + 0.95)
    box(g, F, -0.22, 0.22, -0.2, 0.2, 0.42, 0.47, sw, 1.0, "", zr)
    box(g, F, -0.22, 0.22, -0.24, -0.2, 0.47, 0.92, sw, 0.95, "u", zr)
    for a in (-0.18, 0.18):
        limb(g, F, (a, -0.2, 0), (a, -0.18, 0.43), 0.045, "metal", 1.0, zr)
        limb(g, F, (a, 0.18, 0), (a, 0.16, 0.43), 0.045, "metal", 1.0, zr)


def cafe_table(g, F, cloth, half=0.42, food=True, r=None):
    """Square table under a cloth falling 34 cm; plates, a bread basket and glasses on it."""
    zr = (F.o[2], F.o[2] + 0.85)
    box(g, F, -half, half, -half, half, 0.42, 0.76, cloth, 1.05, "u", zr)
    limb(g, F, (0, 0, 0), (0, 0, 0.45), 0.09, "metal", 1.0, zr)
    if food:
        for a, b, sw, rr in ((-0.18, 0.16, "metal_light", 0.13), (0.17, -0.16, "metal_light", 0.13), (0.16, 0.18, "bread", 0.09)):
            tube(g, F, a, b, [(rr, 0.762, 0), (rr * 0.9, 0.79, 0)], 5, sw, zr, 1.05)
        tube(g, F, -0.16, -0.18, [(0.035, 0.76, 0), (0.04, 0.9, 0)], 4, "red", zr, 1.0)


def parasol(g, F, sw, sw2, h=2.5, rad=1.35, n=6):
    """Café umbrella: pole, gored canopy with its underside, a hanging valance."""
    zr = (F.o[2] + h - 0.7, F.o[2] + h + 0.05)
    limb(g, F, (0, 0, 0), (0, 0, h), 0.06, "metal_light", 1.0)
    pt = lambda i, q, z: F(q * math.cos(2 * math.pi * i / n), q * math.sin(2 * math.pi * i / n), z)
    for i in range(n):
        t = 2 * math.pi * (i + 0.5) / n
        s = sw if i % 2 == 0 else sw2
        g.face([pt(i, rad, h - 0.48), pt(i + 1, rad, h - 0.48), F(0, 0, h)], s, F.d(math.cos(t), math.sin(t), 1.5), zr, 1.0)
        g.face([pt(i + 1, rad * 0.98, h - 0.52), pt(i, rad * 0.98, h - 0.52), F(0, 0, h - 0.05)], s, (0, 0, -1), zr, 0.6)
        g.face([pt(i, rad, h - 0.68), pt(i + 1, rad, h - 0.68), pt(i + 1, rad, h - 0.48), pt(i, rad, h - 0.48)], s,
               F.d(math.cos(t), math.sin(t)), zr, 0.95)


def simit_cart(g, F, r):
    """The red simit cart: glazed box with stacked simits, striped roof, two spoked wheels, the seller behind it."""
    z = F.o[2]
    zr = (z, z + 2.3)
    box(g, F, -0.8, 0.8, -0.42, 0.42, 0.5, 0.95, "red", 1.0, "", zr)
    box(g, F, -0.82, 0.82, -0.44, 0.44, 0.95, 1.0, "yellow", 1.0, "", zr)
    box(g, F, -0.72, 0.72, -0.36, 0.36, 1.0, 1.45, "glassLit", 1.05, "ut", zr)
    for i in range(4):
        for j in range(2):
            tube(g, F, -0.5 + i * 0.33, -0.16 + j * 0.32, [(0.14, 1.44, 0), (0.14, 1.52, 0), (0.1, 1.55, 0)], 6, "simit", zr, 1.05)
    for a in (-0.76, 0.76):
        for b in (-0.38, 0.38):
            limb(g, F, (a, b, 1.0), (a, b, 2.1), 0.045, "metal_light", 1.0, zr)
    n = 6
    for i in range(n):   # striped barrel roof with its valance
        a0, a1 = -0.95 + 1.9 * i / n, -0.95 + 1.9 * (i + 1) / n
        s = "red" if i % 2 == 0 else "awn_white"
        for b0, h0, b1, h1 in ((-0.6, 2.08, 0.0, 2.34), (0.0, 2.34, 0.6, 2.08)):
            g.face([F(a0, b0, h0), F(a1, b0, h0), F(a1, b1, h1), F(a0, b1, h1)], s, F.d(0, 0.4 if b1 > 0 else -0.4, 1), zr, 1.0)
        for b, d in ((-0.6, -1), (0.6, 1)):
            g.face([F(a0, b, 1.9), F(a1, b, 1.9), F(a1, b, 2.08), F(a0, b, 2.08)], s, F.d(0, d), zr, 0.95)
    g.face([F(-0.95, -0.6, 2.06), F(0.95, -0.6, 2.06), F(0.95, 0.6, 2.06), F(-0.95, 0.6, 2.06)], "red", (0, 0, -1), zr, 0.6)
    for b, d in ((-0.47, -1), (0.47, 1)):   # wheels
        for a in (-0.5, 0.5):
            ring = [F(a + 0.33 * math.cos(2 * math.pi * i / 8), b, 0.33 + 0.33 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
            hub = [F(a + 0.24 * math.cos(2 * math.pi * i / 8), b + d * 0.012, 0.33 + 0.24 * math.sin(2 * math.pi * i / 8)) for i in range(8)]
            g.face(ring, "black", F.d(0, d), zr, 1.0)
            g.face(hub, "yellow", F.d(0, d), zr, 1.0)
    person(g, F.sub(0.2, -0.85), r, "serve", top="white", legs="metal", hat="red")


def bench(g, F, w=1.8, wood="wood_light"):
    """Slatted bench without back on two dark legs, sitting height 0.45 m."""
    zr = (F.o[2], F.o[2] + 0.5)
    for b in (-0.17, 0.0, 0.17):
        box(g, F, -w / 2, w / 2, b - 0.07, b + 0.07, 0.4, 0.45, wood, 1.0, "u" if b else "u", zr)
    for a in (-w / 2 + 0.2, w / 2 - 0.2):
        box(g, F, a - 0.04, a + 0.04, -0.2, 0.2, 0.0, 0.4, "metal", 1.0, "ut", zr)


def gull(g, F, r):
    """A gull standing (or on the rail): body, head, beak, dark wing tips; ~26 tris."""
    zr = (F.o[2], F.o[2] + 0.4)
    tube(g, F, 0, 0, [(0.03, 0.12, -0.05), (0.09, 0.19, 0), (0.07, 0.27, 0.04), (0.05, 0.34, 0.1), (0.045, 0.4, 0.11)], 5, "white", zr, 1.08)
    for a in (-0.09, 0.09):
        g.face([F(a, 0.08, 0.26), F(a * 0.6, -0.26, 0.2), F(a, 0.05, 0.16)], "steel", F.d(1 if a > 0 else -1, 0, 0.3), zr, 1.05)
    box(g, F, -0.015, 0.015, 0.15, 0.24, 0.35, 0.38, "yellow", 1.0, "k", zr)
    for a in (-0.03, 0.03):
        limb(g, F, (a, 0, 0), (a, 0, 0.14), 0.02, "orange", 1.0, zr)
