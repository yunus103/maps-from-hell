# Module generators for the street kit. Each function returns a kit_lib.G; build_kit.py turns it into a
# collection. Convention (all building modules): origin = ground-front-left of the lot, facade on the y = 0
# plane facing -y (the street), x = 0..W left to right as seen from the street, depth into +y, Z up.
import math, hashlib, random
from mathutils import Vector
from mathutils import Matrix
from kit_lib import G, Fr, F0, icon_rect, word_rect, smooth, card_uv

GF, FH, D = 3.6, 3.2, 10.0          # ground-floor height, upper-floor height, building depth
SKIRT = -1.5                         # walls run below z = 0 so lots can sit on a slope

COLORWAYS = {
    "coral": dict(wall="coral", trim="trim", style="surround", door="teal_dark", pipe=True, edge="pilaster"),
    "mustard": dict(wall="mustard", trim="white", style="pediment", door="wood_mid", pipe=False, edge="quoin", shutter="shutter_wood"),
    "turquoise": dict(wall="turquoise", trim="trim", style="hood", door="oxblood", pipe=False, edge="pilaster"),
    "mint": dict(wall="mint", trim="white", style="pair", door="wood_dark", pipe=True, edge=None),
    "pink": dict(wall="pink", trim="trim", style="french", door="green_dark", pipe=True, edge=None),
    "cream": dict(wall="cream", trim="white", style="shutters", door="blue", pipe=False, edge="quoin", shutter="shutter_green"),
    "lilac": dict(wall="lilac", trim="white", style="pair", door="teal_dark", pipe=True, edge="pilaster"),
    "sky": dict(wall="sky", trim="white", style="pediment", door="oxblood", pipe=False, edge="quoin", shutter="shutter_blue"),
}


WX = {4: [2.0], 6: [1.55, 4.45], 8: [1.45, 4.0, 6.55]}
WXC = {4: [1.15, 2.85], 6: [1.0, 3.0, 5.0], 8: [1.1, 3.0, 5.0, 6.9]}   # rhythm of variant "c" facades
STYLE_SWAP = {"surround": "hood", "pediment": "surround", "hood": "pediment", "pair": "shutters", "french": "pair", "shutters": "french"}


def hsh(*a):
    return int(hashlib.md5(repr(a).encode()).hexdigest()[:8], 16)


def tint_for(name):
    r = random.Random(hsh(name))
    v = 1 + r.uniform(-0.05, 0.05)
    return (v * (1 + r.uniform(-0.03, 0.03)), v, v * (1 + r.uniform(-0.03, 0.03)))


# ------------------------------------------------------------------ wall helpers
def wall_holes(g, F, a0, a1, z0, z1, holes, sw, shade=1.0, xcuts=()):
    zs = sorted(set([z0, z1] + [h[2] for h in holes] + [h[3] for h in holes]))
    zs = [z for z in zs if z0 - 1e-6 <= z <= z1 + 1e-6]
    for zb0, zb1 in zip(zs[:-1], zs[1:]):
        cut = sorted((h[0], h[1]) for h in holes if h[2] <= zb0 + 1e-6 and h[3] >= zb1 - 1e-6)
        x = a0
        segs = []
        for c0, c1 in cut + [(a1, a1)]:
            if c0 > x + 1e-6:
                segs.append((x, c0))
            x = max(x, c1)
        for s0, s1 in segs:
            xs = [s0] + sorted(c for c in set(xcuts) if s0 + 1e-6 < c < s1 - 1e-6) + [s1]
            for xa, xb in zip(xs[:-1], xs[1:]):
                g.face([F.p(xa, zb0), F.p(xb, zb0), F.p(xb, zb1), F.p(xa, zb1)], sw, tuple(F.n), shade=shade)


def plain(g, F, a0, a1, z0, z1, sw, shade=1.0):
    g.face([F.p(a0, z0), F.p(a1, z0), F.p(a1, z1), F.p(a0, z1)], sw, tuple(F.n), shade=shade)


def reveal(g, F, a0, a1, z0, z1, depth, sw, sides=(1, 1, 1, 1)):
    P = F.p
    if sides[0]:
        g.face([P(a0, z0, 0), P(a0, z0, -depth), P(a0, z1, -depth), P(a0, z1, 0)], sw, tuple(F.u), shade=0.78)
    if sides[1]:
        g.face([P(a1, z0, 0), P(a1, z0, -depth), P(a1, z1, -depth), P(a1, z1, 0)], sw, tuple(-F.u), shade=0.78)
    if sides[2]:
        g.face([P(a0, z0, 0), P(a1, z0, 0), P(a1, z0, -depth), P(a0, z0, -depth)], sw, (0, 0, 1), shade=0.9)
    if sides[3]:
        g.face([P(a0, z1, 0), P(a1, z1, 0), P(a1, z1, -depth), P(a0, z1, -depth)], sw, (0, 0, -1), shade=0.62)


def glass(g, F, a0, a1, z0, z1, o, sw):
    zr = (F.o.z + z0, F.o.z + z1)
    g.face([F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], sw, tuple(F.n), zr=zr, glob=False)


def sash(g, F, a0, a1, z0, z1, o, sw, split=0.66, vbars=1):
    t = 0.045
    k = dict(skip=("back",), glob=False)
    for a, b in ((a0, a0 + t), (a1 - t, a1)):
        g.fbox(F, a, b, z0, z1, o, o + 0.05, sw, **k)
    g.fbox(F, a0 + t, a1 - t, z0, z0 + t, o, o + 0.05, sw, **k)
    g.fbox(F, a0 + t, a1 - t, z1 - t, z1, o, o + 0.05, sw, **k)
    for i in range(1, vbars + 1):
        a = a0 + (a1 - a0) * i / (vbars + 1)
        g.fbox(F, a - t / 2, a + t / 2, z0 + t, z1 - t, o, o + 0.04, sw, **k)
    if split:
        z = z0 + (z1 - z0) * split
        g.fbox(F, a0 + t, a1 - t, z - t / 2, z + t / 2, o, o + 0.04, sw, **k)


def railing(g, F, a0, a1, z0, o0, o1, sw="metal", h=0.95, step=0.14, sides=True):
    # Balcony railing in frame coords: front rail at o1, side rails from o0 to o1.
    k = dict(glob=False)
    g.fbox(F, a0, a1, z0 + h - 0.05, z0 + h, o1 - 0.05, o1, sw, **k)
    g.fbox(F, a0, a1, z0 + 0.08, z0 + 0.12, o1 - 0.04, o1 - 0.01, sw, skip=("top", "bottom"), **k)
    n = max(2, int((a1 - a0) / step))
    zt = z0 + h - 0.05
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        q = [F.p(a - 0.013, z0, o1 - 0.025), F.p(a + 0.013, z0, o1 - 0.025), F.p(a + 0.013, zt, o1 - 0.025), F.p(a - 0.013, zt, o1 - 0.025)]
        g.face(q, sw, tuple(F.n), glob=False)
        g.face(q, sw, tuple(-F.n), glob=False)
    if sides:
        for a in (a0, a1 - 0.05):
            g.fbox(F, a, a + 0.05, z0 + h - 0.05, z0 + h, o0, o1, sw, **k)
            m = max(2, int((o1 - o0) / step))
            for i in range(1, m):
                o = o0 + (o1 - o0) * i / m
                q = [F.p(a + 0.025, z0, o - 0.013), F.p(a + 0.025, z0, o + 0.013), F.p(a + 0.025, zt, o + 0.013), F.p(a + 0.025, zt, o - 0.013)]
                g.face(q, sw, tuple(F.u), glob=False)
                g.face(q, sw, tuple(-F.u), glob=False)


# ------------------------------------------------------------------ windows by style
LIT = ("glassLit", "glassLit2", "glassLit3")


def lit_glass(*key):
    h = hsh(*key) % 20
    return "glass" if h < 9 else LIT[h % 3]   # ~55 % of windows lit, three warm tints


def make_grime(sills, frames=(), under=()):
    # Dirt streaks under sills + fake AO bands under cornices / string courses on the listed wall frames.
    def fn(p, fc):
        k = 1.0
        for F, a0, a1, zs in sills:
            rel = Vector(fc) - F.o
            if abs(rel.dot(F.n)) > 0.02:
                continue
            a = rel.dot(F.u)
            if a0 - 0.01 < a < a1 + 0.01 and zs - 1.7 < fc[2] < zs:
                k *= 1 - 0.32 * float(smooth(zs - 1.5, zs - 0.02, p[2]))
        for F in frames:
            rel = Vector(fc) - F.o
            if abs(rel.dot(F.n)) <= 0.02:
                for z, d, s in under:
                    if z - d - 1.5 < fc[2] < z and p[2] <= z + 0.01:
                        k *= 1 - s * float(smooth(z - d, z, p[2]))
                break
        return k
    return fn


def grooves(g, F, a0, a1, zs, holes, sw):
    # Rusticated plaster lines on ground floors, interrupted by openings.
    for z in zs:
        x = a0
        for c0, c1 in sorted((h[0] - 0.12, h[1] + 0.12) for h in holes if h[2] - 0.1 < z < h[3] + 0.15) + [(a1, a1)]:
            if c0 > x + 0.05:
                g.face([F.p(x, z - 0.025, 0.006), F.p(c0, z - 0.025, 0.006), F.p(c0, z + 0.015, 0.006), F.p(x, z + 0.015, 0.006)],
                       sw, tuple(F.n), shade=0.8)
            x = max(x, c1)


def win_specs(style, a, fz, ww=1.1, dz=0.0, small=False):
    """Glazed openings for one window slot: list of (a0, a1, z0, z1). Slots stay centred on WX."""
    if small:
        return [(a - 0.3, a + 0.3, fz + 1.4, fz + 2.1)]
    if style == "french":
        return [(a - 0.5, a + 0.5, fz + 0.2, fz + 2.5)]
    if style == "pair":
        h = 0.55 * ww / 1.1
        return [(a - 0.07 - h, a - 0.07, fz + 0.85 + dz, fz + 2.45), (a + 0.07, a + 0.07 + h, fz + 0.85 + dz, fz + 2.45)]
    return [(a - ww / 2, a + ww / 2, fz + 0.85 + dz, fz + 2.45)]


def win_dress(g, F, cw, a, fz, holes, lit_seed, state="open", shutter=None):
    style, wall, trim = cw["style"], cw["wall"], cw["trim"]
    k = dict(skip=("back",))
    for i, (a0, a1, z0, z1) in enumerate(holes):
        if state == "bricked":   # filled-in window: shallow plaster patch keeps the old frame
            reveal(g, F, a0, a1, z0, z1, 0.06, wall)
            g.face([F.p(a0, z0, -0.06), F.p(a1, z0, -0.06), F.p(a1, z1, -0.06), F.p(a0, z1, -0.06)], wall, tuple(F.n), shade=0.86)
            continue
        reveal(g, F, a0, a1, z0, z1, 0.2, wall)
        glass(g, F, a0, a1, z0, z1, -0.2, lit_glass(lit_seed, i))
        sash(g, F, a0 + 0.02, a1 - 0.02, z0 + 0.02, z1 - 0.02, -0.18, "white" if style != "shutters" else "trim",
             split=0.7, vbars=0 if style == "pair" else 1)
    a0, a1 = holes[0][0], holes[-1][1]
    z0, z1 = holes[0][2], holes[0][3]
    t = 0.12
    if style != "french":
        g.fbox(F, a0 - t, a0, z0, z1 + t, 0, 0.05, trim, **k)
        g.fbox(F, a1, a1 + t, z0, z1 + t, 0, 0.05, trim, **k)
        g.fbox(F, a0, a1, z1, z1 + t, 0, 0.05, trim, **k)
        if style == "pair" and len(holes) > 1:
            g.fbox(F, holes[0][1], holes[1][0], z0, z1, 0, 0.05, trim, **k)
        g.fbox(F, a0 - 0.18, a1 + 0.18, z0 - 0.1, z0, 0, 0.15, trim, **k)
    if style == "pediment":
        g.fbox(F, a0 - 0.26, a1 + 0.26, z1 + t, z1 + t + 0.09, 0, 0.14, trim, **k)
        zb = z1 + t + 0.09
        tri0 = [F.p(a0 - 0.22, zb, 0), F.p(a1 + 0.22, zb, 0), F.p((a0 + a1) / 2, zb + 0.34, 0)]
        tri1 = [F.p(a0 - 0.22, zb, 0.11), F.p(a1 + 0.22, zb, 0.11), F.p((a0 + a1) / 2, zb + 0.34, 0.11)]
        g.prism(tri0, tri1, trim)
    elif style == "hood":
        c, r = (a0 + a1) / 2, (a1 - a0) / 2 + 0.2
        pts = [(c + r * math.cos(math.pi * i / 5), z1 + 0.12 + 0.45 * math.sin(math.pi * i / 5)) for i in range(6)]
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            g.beam(F.p(x0, y0, 0.05), F.p(x1, y1, 0.05), 0.1, 0.14, trim)
        g.fbox(F, c - 0.09, c + 0.09, z1 + 0.42, z1 + 0.66, 0, 0.12, trim, **k)
    elif style == "french":
        g.fbox(F, a0 - 0.1, a0, z0, z1 + 0.1, 0, 0.05, trim, **k)
        g.fbox(F, a1, a1 + 0.1, z0, z1 + 0.1, 0, 0.05, trim, **k)
        g.fbox(F, a0 - 0.1, a1 + 0.1, z1 + 0.1, z1 + 0.3, 0, 0.1, trim, **k)
        g.fbox(F, a0 - 0.2, a1 + 0.2, z0 - 0.1, z0, 0, 0.42, "stone_light", skip=("back",), glob=False)
        railing(g, F, a0 - 0.18, a1 + 0.18, z0, 0.0, 0.4, "metal", h=0.85, step=0.17)
    if shutter and state != "bricked":
        kk = dict(skip=("back",), glob=False)
        if state == "closed":
            m = (a0 + a1) / 2
            g.fbox(F, a0 - 0.02, m - 0.01, z0, z1, 0.03, 0.08, shutter, **kk)
            g.fbox(F, m + 0.01, a1 + 0.02, z0, z1, 0.03, 0.08, shutter, **kk)
        else:
            w = (a1 - a0) / 2
            for b0, b1 in ((a0 - t - w - 0.02, a0 - t - 0.02), (a1 + t + 0.02, a1 + t + w + 0.02)):
                g.fbox(F, b0, b1, z0, z1, 0, 0.05, shutter, **kk)


def edges(g, F, L, z0, z1, cw, left=True, right=True):
    k = dict(skip=("back",))
    if cw["edge"] == "pilaster":
        for a0, a1, on in ((0, 0.28, left), (L - 0.28, L, right)):
            if on:
                g.fbox(F, a0, a1, z0, z1, 0, 0.05, cw["trim"], **k)
    elif cw["edge"] == "quoin":
        z, i = z0, 0
        while z < z1 - 0.05:
            ze = min(z + 0.42, z1)
            w = 0.5 if i % 2 else 0.32
            for a0, a1, on in ((0, w, left), (L - w, L, right)):
                if on:
                    g.fbox(F, a0, a1, z + 0.03, ze - 0.03, 0, 0.05, cw["trim"], **k)
            z, i = ze, i + 1


# ------------------------------------------------------------------ building modules
def p_pot_hanging():
    # Hanging flower basket on a wall bracket, trailing ivy cards. Origin = bracket on the wall.
    g = G()
    g.box(-0.05, 0.05, -0.03, 0, -0.25, 0.05, "metal", skip=("back",))
    g.beam((0, -0.02, 0), (0, -0.45, 0), 0.03, 0.03, "metal")
    g.beam((0, -0.02, -0.22), (0, -0.3, -0.01), 0.025, 0.025, "metal")
    for a in (0.0, 2.1, 4.2):
        g.beam((0, -0.43, -0.01), (0.12 * math.cos(a), -0.43 + 0.12 * math.sin(a), -0.32), 0.012, 0.012, "metal")
    g.cyl(0, -0.43, -0.48, -0.3, 0.1, 8, "pot", r1=0.16)
    leaf_cards(g, (0, -0.43, -0.38), 0.45, 0.4, "bush", 2, yaw=0.4)
    for k in range(3):
        a = k * 2.1
        x, y = 0.1 * math.cos(a), -0.43 + 0.1 * math.sin(a)
        g.card([(x - 0.15, y, -1.15), (x + 0.15, y, -1.15), (x + 0.15, y, -0.32), (x - 0.15, y, -0.32)], "ivy", (math.cos(a), math.sin(a), 0))
    for k in range(5):
        a = k * 1.3
        g.sphere((0.12 * math.cos(a), -0.43 + 0.12 * math.sin(a), -0.12), 0.045, 5, 3, ("flower_red", "flower_pink", "flower_yel")[k % 3])
    return g


def p_freezer():
    # Ice-cream chest freezer: white body with a branded panel, sloped sliding glass lid, rim, feet.
    g = G()
    g.box(-0.55, 0.55, -0.32, 0.32, 0.06, 0.82, "white")
    g.box(-0.57, 0.57, -0.34, 0.34, 0.82, 0.86, "metal_light")
    g.prism([(-0.52, -0.3, 0.86), (0.52, -0.3, 0.86), (0.52, 0.3, 0.86), (-0.52, 0.3, 0.86)],
            [(-0.52, -0.3, 0.9), (0.52, -0.3, 0.9), (0.52, 0.3, 0.98), (-0.52, 0.3, 0.98)], "sky")
    g.beam((0.0, -0.3, 0.9), (0.0, 0.3, 0.98), 0.03, 0.02, "metal_light")
    g.box(-0.5, 0.5, -0.335, -0.32, 0.25, 0.62, "turquoise", skip=("back",))
    g.sign((0, -0.337, 0.44), (1, 0, 0), 0.9, 0.9 / 10.67, word_rect("DONDURMA"))
    g.sign((0.34, -0.337, 0.3), (1, 0, 0), 0.16, 0.1, icon_rect("icecream"))
    for x in (-0.48, 0.48):
        for y in (-0.26, 0.26):
            g.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0, 0.06, "metal")
    g.ground_shadow(0, 0, 0.75, 0.48)
    return g


def side_wall(g, F, L, z0, z1, n, wall, at):
    # Cheap side/back treatment: a small window per floor with sill, plus a downpipe near the back corner.
    holes = [(at - 0.3, at + 0.3, z0 + k * FH + 1.35, z0 + k * FH + 2.05) for k in range(n)]
    wall_holes(g, F, 0, L, z0, z1, holes, wall, 0.93, xcuts=[c for h in holes for c in (h[0] - 0.1, h[1] + 0.1)])
    for i, (a0, a1, b0, b1) in enumerate(holes):
        reveal(g, F, a0, a1, b0, b1, 0.12, wall)
        glass(g, F, a0, a1, b0, b1, -0.12, lit_glass(F.o.x, F.o.y, i))
        g.fbox(F, a0 - 0.1, a1 + 0.1, b0 - 0.07, b0, 0, 0.08, "trim", skip=("back",))
    save, g.glob = g.glob, False
    p = F.p(L - 0.25, 0, -0.1)
    g.cyl(p[0], p[1], z0, z1 - 0.2, 0.05, 6, "steel")
    g.glob = save
    return [(F, h[0] - 0.1, h[1] + 0.1, h[2] - 0.07) for h in holes]


def facade(W, n, cname, corner=False, name="", var="a"):
    # var a/b: WX rhythm (b toggles shutters); c: denser asymmetric WXC rhythm, narrow windows; d: borrowed style.
    cw = dict(COLORWAYS[cname])
    r = random.Random(hsh(name))
    g = G(glob=True, ao=True, tint=tint_for(name))
    shutter = cw.get("shutter")
    if var == "b":
        shutter = None if shutter else ("shutter_green" if cname in ("coral", "pink", "lilac") else "shutter_wood")
    if var == "d":
        cw["style"] = STYLE_SWAP[cw["style"]]
        if cw["style"] == "shutters" and not shutter:
            shutter = "shutter_green" if cname in ("coral", "pink", "mustard") else "shutter_wood"
    corn = hsh(name, "cornice") % 3
    z0, z1 = GF, GF + n * FH
    fronts = [(F0, W, WXC[W] if var == "c" else WX[W])]
    side = Fr((0, D, 0), (0, -1, 0))
    rside = Fr((W, 0, 0), (0, 1, 0))
    if corner:
        fronts.append((side, D, [D - 1.5, D - 4.2, D - 6.9]))
    plans, sills = [], []
    for F_, at in ([] if corner else [(side, D * 0.4)]) + [(rside, D * 0.6)]:
        sills += [(F_, at - 0.4, at + 0.4, z0 + k * FH + 1.28) for k in range(n)]
    for fi, (F, L, xs) in enumerate(fronts):
        slots = []
        for kf in range(n):
            fz = z0 + kf * FH
            ww = r.choice([0.75, 0.85]) if var == "c" else r.choice([0.85, 1.0, 1.1, 1.1])   # per-floor window width
            dz = r.choice([0.0, 0.0, 0.15, -0.1])         # per-floor sill height
            for a in xs:
                x = r.random()
                st = "blank" if (x < 0.08 and len(xs) > 1) else ("bricked" if x < 0.14 else ("small" if x < 0.22 and cw["style"] != "french" else "open"))
                if st == "open" and shutter and r.random() < 0.35:
                    st = "closed"
                hs = win_specs(cw["style"], a, fz, ww, dz, small=(st == "small"))
                if st == "small":
                    st = "open"
                slots.append((a, fz, hs, st))
                if st != "blank":
                    sills.append((F, hs[0][0] - 0.1, hs[-1][1] + 0.1, hs[0][2] - 0.1))
        plans.append(slots)
    under = [(z1 - 0.45, 1.1, 0.38)] + [(z0 + kf * FH - 0.07, 0.6, 0.14) for kf in range(1, n)]
    g.grime = make_grime(sills, [F for F, _, _ in fronts] + [side, rside], under)
    for fi, (F, L, xs) in enumerate(fronts):
        slots = plans[fi]
        holes = [h for a, fz, hs, st in slots if st != "blank" for h in hs]
        xc = [c for a, fz, hs, st in slots if st != "blank" for c in (hs[0][0] - 0.1, hs[-1][1] + 0.1)]
        wall_holes(g, F, 0, L, z0, z1, holes, cw["wall"], xcuts=xc)
        for a, fz, hs, st in slots:
            if st != "blank":
                win_dress(g, F, cw, a, fz, hs, (name, fi, a, fz), st, shutter)
        ext = 0.3 if corner else 0.0
        a0, a1 = (-ext, L) if fi == 0 else (0, L + ext)
        k = dict(skip=("back",))
        if hsh(name, "band") % 2:
            g.fbox(F, a0, a1, z0 - 0.15, z0 + 0.15, 0, 0.14, cw["trim"], **k)
        else:
            g.fbox(F, a0, a1, z0 - 0.12, z0 - 0.02, 0, 0.1, cw["trim"], **k)
            g.fbox(F, a0, a1, z0 + 0.06, z0 + 0.14, 0, 0.06, cw["trim"], **k)
        for kf in range(1, n):
            g.fbox(F, a0, a1, z0 + kf * FH - 0.07, z0 + kf * FH + 0.07, 0, 0.07, cw["trim"], **k)
        e0, e1 = a0 - (0.3 if fi == 0 and corner else 0), a1 + (0.3 if fi == 1 else 0)
        if corn == 0:
            g.fbox(F, a0, a1, z1 - 0.5, z1 - 0.32, 0, 0.12, cw["trim"], **k)
            g.fbox(F, e0, e1, z1 - 0.32, z1, 0, 0.3, cw["trim"], **k)
            if cw["style"] in ("pediment", "surround"):
                m = int(L / 0.6)
                for i in range(m):
                    a = (i + 0.5) * L / m
                    g.fbox(F, a - 0.07, a + 0.07, z1 - 0.46, z1 - 0.32, 0.12, 0.24, cw["trim"], skip=("back", "top"))
        elif corn == 1:   # deep eave on wooden brackets
            g.fbox(F, e0, e1, z1 - 0.2, z1, 0, 0.6, "wood_mid", **k)
            m = max(2, int(L / 0.9))
            for i in range(m):
                a = (i + 0.5) * L / m
                g.beam(F.p(a, z1 - 0.8, 0.03), F.p(a, z1 - 0.2, 0.5), 0.09, 0.09, "wood_dark")
            g.fbox(F, a0, a1, z1 - 0.95, z1 - 0.85, 0, 0.06, cw["trim"], **k)
        else:             # parapet band + coping
            g.fbox(F, a0, a1, z1 - 0.62, z1 - 0.48, 0, 0.09, cw["trim"], **k)
            g.fbox(F, e0, e1, z1 - 0.1, z1, 0, 0.14, "stone_light", **k)
        edges(g, F, L, z0 + 0.15, z1 - 0.5, cw, left=True, right=not (corner and fi == 1))
    if not corner:
        side_wall(g, side, D, z0, z1, n, cw["wall"], D * 0.4)
    side_wall(g, rside, D, z0, z1, n, cw["wall"], D * 0.6)
    plain(g, Fr((W, D, 0), (-1, 0, 0)), 0, W, z0, z1, cw["wall"], 0.85)
    g.face([(0, 0, z1), (W, 0, z1), (W, D, z1), (0, D, z1)], "concrete", (0, 0, 1))
    if cw["pipe"] or var == "b":
        drainpipe(g, W - 0.18 if hsh(name) % 2 else 0.18, z0 - 0.2, z1 - 0.3)
    return g


def drainpipe(g, x, z0, z1, y=-0.1):
    save, g.glob = g.glob, False
    g.cyl(x, y, z0, z1, 0.055, 6, "steel")
    z = z0 + 0.6
    while z < z1:
        g.box(x - 0.07, x + 0.07, y - 0.02, 0, z, z + 0.05, "metal", skip=("back",))
        z += 1.8
    g.cyl(x, y, z1, z1 + 0.25, 0.09, 6, "steel", r1=0.12)
    g.glob = save


GROUND_LAYOUT = {4: [("door", 1.1), ("win", 2.85)], 6: [("win", 1.2), ("door", 3.0), ("win", 4.8)],
                 8: [("win", 1.3), ("door", 3.2), ("win", 5.1), ("win", 6.85)]}


def ground(W, cname, corner=False, name="", var="a"):
    # var b: tall stone plinth, rusticated plaster, dark timber door.
    cw = dict(COLORWAYS[cname])
    if var == "b":
        cw["door"] = "wood_dark"
    g = G(glob=True, ao=True, tint=tint_for(name))
    wall, trim = cw["wall"], cw["trim"]
    F = F0
    lay = GROUND_LAYOUT[W]
    holes = []
    for kind, a in lay:
        holes.append((a - 0.55, a + 0.55, 0.15, 2.65) if kind == "door" else (a - 0.55, a + 0.55, 1.05, 2.5))
    wins = [h for (kind, _), h in zip(lay, holes) if kind == "win"]
    g.grime = make_grime([(F, h[0] - 0.15, h[1] + 0.15, h[2] - 0.08) for h in wins], [F], [(GF - 0.12, 0.9, 0.3)])
    wall_holes(g, F, 0, W, SKIRT, GF, holes, wall, xcuts=[c for h in wins for c in (h[0] - 0.15, h[1] + 0.15)])
    if hsh(name, "rust") % 2 or var == "b":
        grooves(g, F, 0, W, [0.95 + 0.42 * i for i in range(6)], holes, wall)
    k = dict(skip=("back",))
    # plinth, interrupted at doors
    x = 0.0
    for kind, a in lay + [("end", W + 0.67)]:
        if kind in ("door", "end"):
            if a - 0.67 > x:
                g.fbox(F, x, a - 0.67, SKIRT, 1.0 if var == "b" else 0.6, 0, 0.05, "stone", **k)
            x = a + 0.67
    for (kind, a), h in zip(lay, holes):
        a0, a1, z0, z1 = h
        if kind == "door":
            reveal(g, F, a0, a1, z0, z1, 0.25, wall)
            ds = cw["door"]
            g.face([F.p(a0, z0, -0.25), F.p(a1, z0, -0.25), F.p(a1, 2.15, -0.25), F.p(a0, 2.15, -0.25)], ds, tuple(F.n), zr=(z0, 2.15), glob=False)
            glass(g, F, a0, a1, 2.2, z1, -0.25, lit_glass(name, a, "door"))
            g.fbox(F, a0, a1, 2.15, 2.22, -0.25, -0.2, ds, skip=("back",), glob=False)
            for p0, p1 in ((0.35, 1.05), (1.25, 2.0)):
                for b0, b1 in ((a0 + 0.1, a + -0.04), (a + 0.04, a1 - 0.1)):
                    g.fbox(F, b0, b1, p0, p1, -0.25, -0.22, ds, skip=("back",), shade=1.12, glob=False)
            g.fbox(F, a0 - 0.14, a0, z0, z1 + 0.14, 0, 0.06, trim, **k)
            g.fbox(F, a1, a1 + 0.14, z0, z1 + 0.14, 0, 0.06, trim, **k)
            g.fbox(F, a0, a1, z1, z1 + 0.14, 0, 0.06, trim, **k)
            g.fbox(F, a0 - 0.2, a1 + 0.2, -0.3, 0.15, 0, 0.42, "stone_light", skip=("back",), glob=False)
            g.fbox(F, a1 + 0.3, a1 + 0.52, 2.1, 2.26, 0, 0.03, "blue", skip=("back",), glob=False)  # number plate
            g.face([F.p(a1 + 0.33, 2.13, 0.031), F.p(a1 + 0.49, 2.13, 0.031), F.p(a1 + 0.49, 2.23, 0.031), F.p(a1 + 0.33, 2.23, 0.031)],
                   "white", tuple(F.n), glob=False)
        else:
            reveal(g, F, a0, a1, z0, z1, 0.18, wall)
            glass(g, F, a0, a1, z0, z1, -0.18, lit_glass(name, a))
            sash(g, F, a0 + 0.02, a1 - 0.02, z0 + 0.02, z1 - 0.02, -0.16, "white", split=0.7)
            g.fbox(F, a0 - 0.1, a0, z0, z1 + 0.1, 0, 0.05, trim, **k)
            g.fbox(F, a1, a1 + 0.1, z0, z1 + 0.1, 0, 0.05, trim, **k)
            g.fbox(F, a0, a1, z1, z1 + 0.1, 0, 0.05, trim, **k)
            g.fbox(F, a0 - 0.15, a1 + 0.15, z0 - 0.08, z0, 0, 0.12, trim, **k)
            grille(g, F, a0 + 0.02, a1 - 0.02, z0 + 0.02, z1 - 0.02, 0.06)
    if corner:
        S = Fr((0, D, 0), (0, -1, 0))
        sh = [(D - 1.6 - 0.55, D - 1.6 + 0.55, 1.05, 2.5), (D - 4.6 - 0.55, D - 4.6 + 0.55, 1.05, 2.5)]
        wall_holes(g, S, 0, D, SKIRT, GF, sh, wall)
        g.fbox(S, 0, D, SKIRT, 0.6, 0, 0.05, "stone", **k)
        for a0, a1, z0, z1 in sh:
            reveal(g, S, a0, a1, z0, z1, 0.18, wall)
            glass(g, S, a0, a1, z0, z1, -0.18, "glass")
            sash(g, S, a0 + 0.02, a1 - 0.02, z0 + 0.02, z1 - 0.02, -0.16, "white")
            g.fbox(S, a0 - 0.15, a1 + 0.15, z0 - 0.08, z0, 0, 0.12, trim, **k)
            grille(g, S, a0 + 0.02, a1 - 0.02, z0 + 0.02, z1 - 0.02, 0.06)
    else:
        plain(g, Fr((0, D, 0), (0, -1, 0)), 0, D, SKIRT, GF, wall, 0.93)
    plain(g, Fr((W, 0, 0), (0, 1, 0)), 0, D, SKIRT, GF, wall, 0.93)
    plain(g, Fr((W, D, 0), (-1, 0, 0)), 0, W, SKIRT, GF, wall, 0.85)
    if cw["pipe"]:
        drainpipe(g, W - 0.18, 0.0, GF - 0.2)
    return g


def grille(g, F, a0, a1, z0, z1, o):
    save, g.glob = g.glob, False
    n = 5
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        g.polyline([F.p(a, z0, o), F.p(a, (z0 + z1) / 2, o + 0.1), F.p(a, z1, o)], 0.025, "metal")
    for z, b in ((z0 + 0.1, 0.03), ((z0 + z1) / 2, 0.1), (z1 - 0.1, 0.03)):
        g.fbox(F, a0, a1, z - 0.015, z + 0.015, o + b - 0.01, o + b + 0.015, "metal", skip=("back",))
    g.glob = save


# ------------------------------------------------------------------ shop fronts
SHOPS = {  # w, front paint, fascia board colour, word, icon, awning (c1, c2) or None
    "kebab": dict(w=6, front="oxblood", board="wood_dark", word="KEBAP", icon="doner", awning=("red", "awn_white"), disp="doner", out="stools"),
    "lahmacun": dict(w=6, front="wood_dark", board="wood_dark", word="LAHMACUN", icon="lahmacun", awning=None, disp="oven", out="stools"),
    "bakery": dict(w=6, front="mustard", board="wood_dark", word="FIRIN", icon="bread", awning=("orange", "awn_white"), disp="bread", out="basket"),
    "grocer": dict(w=6, front="blue", board="wood_dark", word="BAKKAL", icon="apple", awning=("green", "awn_white"), disp="shelves", out="crates"),
    "icecream": dict(w=4, front="pink", board="wood_dark", word="DONDURMA", icon="icecream", awning=("turquoise", "awn_white"), disp="shelves", out="freezer"),
    "pharmacy": dict(w=6, front="white", board="wood_dark", word="ECZANE", icon="pharmacy", awning=None, disp="boxes", out=None),
    "florist": dict(w=4, front="green_dark", board="wood_dark", word="ÇİÇEKÇİ", icon="flower", awning=("green", "awn_white"), disp="plants", out="buckets"),
    "electronics": dict(w=6, front="teal_dark", board="wood_dark", word="ELEKTRONİK", icon="tv", awning=None, disp="tvs", out=None),
    "petshop": dict(w=4, front="lilac", board="wood_dark", word="PETSHOP", icon="paw", awning=("yellow", "awn_white"), disp="aquarium", out=None),
    "stationery": dict(w=4, front="yellow", board="wood_dark", word="KIRTASİYE", icon="pencil", awning=("blue", "awn_white"), disp="boxes", out="rack"),
    "tea": dict(w=4, front="wood_mid", board="wood_dark", word="ÇAY OCAĞI", icon="tea", awning=("red", "awn_white"), disp="tea", out="tables"),
    "kuafor": dict(w=4, front="white", board="wood_dark", word="KUAFÖR", icon="scissors", awning=None, disp="mirror", out="pole"),
    "terzi": dict(w=4, front="cream", board="wood_dark", word="TERZİ", icon="spool", awning=None, disp="mannequin", out=None),
    "bufe": dict(w=4, front="orange", board="wood_dark", word="BÜFE", icon="simit", awning=("red", "awn_white"), disp="boxes", out="rack"),
    "lokanta": dict(w=8, front="green_dark", board="wood_dark", word="LOKANTA", icon="fish", awning=("blue", "awn_white"), disp="tea", out="tables"),
    # çarşı decoration shops (words / icons from the kit2 atlas)
    "baharat": dict(w=6, front="rust", board="wood_dark", word="BAHARAT", icon="spice", awning=("orange", "awn_white"), disp="shelves", out="sacks"),
    "hali": dict(w=6, front="oxblood", board="wood_dark", word="HALI", icon="carpet", awning=None, disp="boxes", out="carpets"),
    "cayocagi": dict(w=6, front="green_dark", board="wood_dark", word="ÇAY OCAĞI", icon="tea", awning=("red", "awn_white"), disp="tea", out="tables"),
    "berber": dict(w=4, front="sky", board="wood_dark", word="BERBER", icon="scissors", awning=None, disp="mirror", out="pole"),
    "kuyumcu": dict(w=4, front="wood_dark", board="black", word="KUYUMCU", icon="ring", awning=None, disp="boxes", out=None),
    "kunduraci": dict(w=4, front="wood_mid", board="wood_dark", word="KUNDURACI", icon="boot", awning=("yellow", "awn_white"), disp="shelves", out="rack"),
}


def awning(g, F, a0, a1, zt, dep, c1, c2, drop=0.55, val=0.24):
    # Canvas awning: the cloth sags between wall and front bar and across its width, scalloped hem.
    save, g.glob = g.glob, False
    n = max(3, round((a1 - a0) / 0.42))
    sw = (a1 - a0) / n
    zf = zt - drop
    zr = (F.o.z + zf - val - 0.1, F.o.z + zt)
    P = F.p

    def cloth(x, t):  # t: 0 at the wall, 1 at the front bar
        sag = 0.07 * math.sin(math.pi * t) + 0.04 * math.sin(math.pi * (x - a0) / (a1 - a0)) * t
        return P(x, zt - drop * t - sag, dep * t)
    for i in range(n):
        x0, x1 = a0 + i * sw, a0 + (i + 1) * sw
        c = c1 if i % 2 == 0 else c2
        for t0, t1, sh in ((0.0, 0.5, 0.86), (0.5, 1.0, 1.0)):
            q = [cloth(x0, t0), cloth(x1, t0), cloth(x1, t1), cloth(x0, t1)]
            nrm = tuple(F.n * drop + Vector((0, 0, dep)))
            g.face(q, c, nrm, zr, shade=sh)
            g.face(q, c, tuple(-Vector(nrm)), zr, shade=0.66 * sh)
        b0, b1 = cloth(x0, 1.0), cloth(x1, 1.0)
        arc = []
        for j in range(5):
            u = j / 4
            x = x0 + (x1 - x0) * (1 - u)
            p = Vector(P(x, 0, dep)) + Vector((0, 0, (b0[2] + (b1[2] - b0[2]) * (1 - u)) - val - 0.09 * math.sin(math.pi * u)))
            arc.append(tuple(p))
        hem = [b0, b1] + arc
        g.face(hem, c, tuple(F.n), zr, shade=0.95)
        g.face(hem, c, tuple(-F.n), zr, shade=0.62)
    for a in (a0, a1):
        g.beam(P(a, zt - 0.85, 0.02), cloth(a, 0.98), 0.03, 0.03, "metal")
    g.shadow(P((a0 + a1) / 2, zt - 0.55, 0), F.u * ((a1 - a0) / 2 + 0.2), Vector((0, 0, 0.65)), 0.015, 0.9)
    g.glob = save


def hang_sign(g, F, a, z, icon, arm=1.2, tilt=0.0):
    save, g.glob = g.glob, False
    P = F.p
    g.fbox(F, a - 0.07, a + 0.07, z - 0.62, z + 0.06, 0, 0.03, "metal", skip=("back",))
    g.beam(P(a, z, 0.02), P(a, z, arm), 0.05, 0.05, "metal")
    g.beam(P(a, z - 0.55, 0.02), P(a, z - 0.02, arm * 0.62), 0.035, 0.035, "metal")
    g.sphere(P(a, z, arm + 0.03), 0.045, 6, 3, "yellow")
    bw = arm - 0.17
    bh = bw / 1.6
    zt = z - 0.12
    start = len(g.v)
    for o in (0.2, arm - 0.08):
        g.beam(P(a, z - 0.01, o), P(a, zt, o), 0.02, 0.02, "metal")
    g.fbox(F, a - 0.035, a + 0.035, zt - bh, zt, 0.12, 0.12 + bw, "wood_dark", skip=())
    for s in (1, -1):
        c = Vector(P(a + s * 0.036, zt - bh / 2, 0.12 + bw / 2))
        g.sign(tuple(c), tuple(-F.n * s), bw * 0.97, bh * 0.95, icon_rect(icon))
    if tilt:
        piv = Vector(P(a, z, (0.2 + arm - 0.08) / 2))
        R = Matrix.Rotation(math.radians(tilt), 3, F.u)
        g.xform(start, lambda v: piv + R @ (v - piv))
    g.glob = save


def shop(tag, name="", named=False, *, canvas=True, furnish=True):
    # named: a game place's storefront; the game mounts its own name board over the fascia cap and a name blade at
    # the left edge, so the stacked second board, the upper hanging icons and the generic blade stay off.
    S = SHOPS[tag]
    extras, word2, blade, card = SHOP_SIGNS[tag]
    if named:
        extras, word2, blade = [], None, None
    W = S["w"]
    g = G(glob=True, ao=True, tint=tint_for(name))
    F = F0
    fr = S["front"]
    wa0, wa1, wz0, wz1 = 0.4, W - 1.7, 0.5, 2.6
    da0, da1, dz1 = W - 1.5, W - 0.4, 2.6
    g.grime = make_grime([(F, wa0 - 0.1, wa1 + 0.1, wz0 - 0.06)])
    wall_holes(g, F, 0, W, SKIRT, GF, [(wa0, wa1, wz0, wz1), (da0, da1, 0.05, dz1)], fr)
    k = dict(skip=("back",))
    g.fbox(F, 0, da0 - 0.12, SKIRT, wz0, 0, 0.05, "stone", **k)
    g.fbox(F, da1 + 0.12, W, SKIRT, 0.4, 0, 0.05, "stone", **k)
    # display window: painted interior card (glows warm at night) behind the sash bars
    reveal(g, F, wa0, wa1, wz0, wz1, 0.32, fr)
    nb = max(1, round((wa1 - wa0) / 1.3) - 1)
    shop_window_cards(g, F, wa0, wa1, wz0, wz1, -0.32, card, nb + 1, tag)
    sash(g, F, wa0, wa1, wz0, wz1, -0.3, "wood_dark" if fr not in ("wood_dark", "oxblood") else "trim", split=0.78, vbars=nb)
    g.fbox(F, wa0 - 0.12, wa1 + 0.12, wz0 - 0.06, wz0, 0, 0.1, "stone_light", **k)
    # door
    reveal(g, F, da0, da1, 0.05, dz1, 0.32, fr)
    shop_window_cards(g, F, da0 + 0.06, da1 - 0.06, 1.0, dz1 - 0.06, -0.32, card, 1, tag + "d")
    g.face([F.p(da0, 0.05, -0.31), F.p(da1, 0.05, -0.31), F.p(da1, 1.0, -0.31), F.p(da0, 1.0, -0.31)], "wood_mid", tuple(F.n), glob=False)
    sash(g, F, da0, da1, 0.95, dz1, -0.3, "metal", split=0, vbars=0)
    g.fbox(F, da0 - 0.1, da1 + 0.1, -0.3, 0.05, 0, 0.3, "stone_light", skip=("back",), glob=False)
    for a0, a1 in ((0, 0.28), (W - 0.28, W), (da0 - 0.2, da0 - 0.04)):
        g.fbox(F, a0, a1, 0.4, 2.72, 0, 0.08, fr, shade=0.88, **k)
    g.fbox(F, 0.2, W - 0.2, 2.62, 2.74, 0, 0.2, "metal_light", **k)
    g.fbox(F, 0.05, W - 0.05, 2.74, 3.42, 0, 0.14, S["board"], **k)
    sw_ = min(W - 0.6, 4.6)
    wr = word_rect(S["word"])
    asp = 8.0 if wr.slot == 3 else 10.67      # kit2 word cells are 512 x 64
    sw_ = min(sw_, 0.6 * asp)
    g.sign(F.p(W / 2, 3.08, 0.141), tuple(F.u), sw_, sw_ / asp, wr)
    g.fbox(F, -0.05, W + 0.05, 3.42, 3.6, 0, 0.22, "trim", **k)
    if word2:  # second board stacked above the fascia, slightly narrower and offset
        b = min(W - 1.4, 3.4)
        x0 = 0.5 + (hsh(tag) % 3) * 0.2
        g.fbox(F, x0, x0 + b + 0.2, 3.66, 3.66 + b / 10.67 + 0.14, 0, 0.1, "wood_dark", **k)
        g.sign(F.p(x0 + 0.1 + b / 2, 3.66 + (b / 10.67 + 0.14) / 2, 0.101), tuple(F.u), b, b / 10.67, word_rect(word2))
    side = ("coral", "mustard", "cream", "turquoise", "pink", "mint")[hsh(tag) % 6]
    plain(g, Fr((0, D, 0), (0, -1, 0)), 0, D, SKIRT, GF, side, 0.92)
    plain(g, Fr((W, 0, 0), (0, 1, 0)), 0, D, SKIRT, GF, side, 0.92)
    plain(g, Fr((W, D, 0), (-1, 0, 0)), 0, W, SKIRT, GF, side, 0.85)
    if canvas and S["awning"]:
        awning(g, F, wa0 - 0.1, wa1 + 0.1, 2.6, 1.15, *S["awning"])
        g.shadow(F.p((wa0 + wa1) / 2, 0, 0.75), F.u * ((wa1 - wa0) / 2 + 0.4), -F.n * 0.75, 0.012, 0.7)
    # sign cluster: staggered heights / arm lengths, a couple of them hanging crooked
    hang_sign(g, F, W - 0.14, 3.95, S["icon"], arm=1.15)
    for i, ic in enumerate(extras):
        if i == 0:
            hang_sign(g, F, W - 0.14, 5.05, ic, arm=0.95, tilt=(5 if hsh(tag) % 2 else -4))
        else:
            hang_sign(g, F, 0.3, 4.35, ic, arm=1.35, tilt=(-6 if hsh(tag, 1) % 2 else 3))
    if blade:
        blade_sign(g, F, 0.12 if len(extras) < 2 else W * 0.5, 3.75, blade, h=2.5)
    g.glob = False
    display(g, F, S["disp"], wa0, wa1, wz0)
    if furnish:
        outside(g, F, S["out"], wa0, wa1, W)
    return g


SHOP_SIGNS = {  # extra hanging icons, stacked second board, vertical blade word, interior card
    "kebab": (["lahmacun", "tea"], "LAHMACUN", "KEBAP", "int_cafe"),
    "lahmacun": (["doner"], "KEBAP", "LAHMACUN", "int_cafe"),
    "bakery": (["simit", "coffee"], None, "FIRIN", "int_shop"),
    "grocer": (["bread"], "MANAV", "BAKKAL", "int_shop"),
    "icecream": (["coffee"], None, "DONDURMA", "int_shop"),
    "pharmacy": ([], None, "ECZANE", "int_shop"),
    "florist": (["flower"], None, None, "int_shop"),
    "electronics": (["tv"], None, "ELEKTRONİK", "int_tech"),
    "petshop": (["fish"], None, "PETSHOP", "int_tech"),
    "stationery": (["spool"], None, "KIRTASİYE", "int_shop"),
    "tea": (["coffee", "simit"], None, "ÇAY OCAĞI", "int_cafe"),
    "kuafor": ([], None, "KUAFÖR", "int_tech"),
    "terzi": (["scissors"], None, "TERZİ", "int_shop"),
    "bufe": (["tea", "bread"], None, "BÜFE", "int_shop"),
    "lokanta": (["coffee", "doner"], "KEBAP", "LOKANTA", "int_cafe"),
    "baharat": (["spice"], None, "BAHARAT", "int_shop"),
    "hali": (["carpet"], None, "HALI", "int_shop"),
    "cayocagi": (["tea", "simit"], None, "ÇAY OCAĞI", "int_cafe"),
    "berber": (["scissors"], None, "BERBER", "int_tech"),
    "kuyumcu": (["ring"], None, "KUYUMCU", "int_tech"),
    "kunduraci": (["boot"], None, "KUNDURACI", "int_shop"),
}


def blade_sign(g, F, a, z0, word, h=2.6, w=0.36, sw="wood_dark"):
    # Vertical board standing off the wall, text running bottom-to-top on both faces.
    save, g.glob = g.glob, False
    P = F.p
    g.fbox(F, a - 0.03, a + 0.03, z0, z0 + h, 0.14, 0.14 + w, sw)
    for z in (z0 + 0.25, z0 + h - 0.25):
        g.beam(P(a, z, 0.0), P(a, z, 0.15), 0.04, 0.04, "metal")
    for s in (1, -1):
        c = Vector(P(a + s * 0.031, z0 + h / 2, 0.14 + w / 2))
        g.sign(tuple(c), (0, 0, 1), h * 0.95, w * 0.82, word_rect(word), up=tuple(F.n * s))
    g.glob = save


def shop_window_cards(g, F, a0, a1, z0, z1, o, card, panes, seed):
    for i in range(panes):
        b0 = a0 + (a1 - a0) * i / panes
        b1 = a0 + (a1 - a0) * (i + 1) / panes
        fl = (hsh(seed, i) % 2) == 1
        uvs = ((1, 0), (0, 0), (0, 1), (1, 1)) if fl else ((0, 0), (1, 0), (1, 1), (0, 1))
        g.card([F.p(b0, z0, o), F.p(b1, z0, o), F.p(b1, z1, o), F.p(b0, z1, o)], card, tuple(F.n), uvs, two_sided=False)


def display(g, F, kind, a0, a1, z):
    o = -0.17
    n = int((a1 - a0) / 0.5)
    if kind == "bread":
        for i in range(n):
            a = a0 + 0.3 + i * 0.5
            g.sphere(F.p(a, z + 0.08, o), 0.16, 6, 3, "bread", sz=0.45, sx=1.0)
            g.torus(F.p(a + 0.2, z + 0.35, o), 0.09, 0.035, 8, 4, "simit")
    elif kind == "doner":
        a = a0 + 0.5
        g.cyl(*F.p(a, 0, o)[:2], z, z + 1.1, 0.16, 8, "simit", r1=0.24)
        g.cyl(*F.p(a, 0, o)[:2], z + 1.1, z + 1.3, 0.02, 4, "steel")
        g.fbox(F, a0 + 1.0, a1 - 0.1, z, z + 0.4, o - 0.1, o + 0.1, "steel", skip=("back",))
    elif kind == "oven":
        g.sphere(F.p((a0 + a1) / 2, z, o - 0.05), 0.75, 8, 4, "roof", sz=1.0)
        g.face([F.p((a0 + a1) / 2 - 0.22, z + 0.05, 0.02), F.p((a0 + a1) / 2 + 0.22, z + 0.05, 0.02),
                F.p((a0 + a1) / 2 + 0.22, z + 0.45, 0.02), F.p((a0 + a1) / 2 - 0.22, z + 0.45, 0.02)], "lamp", tuple(F.n))
    elif kind in ("shelves", "boxes"):
        cols = ["red", "yellow", "blue", "green", "flower_pink", "orange", "white"]
        for j, zz in enumerate((z, z + 0.55, z + 1.1)):
            g.fbox(F, a0 + 0.05, a1 - 0.05, zz, zz + 0.04, o - 0.1, o + 0.1, "wood_light", skip=("back",))
            for i in range(int((a1 - a0) / 0.22)):
                c = cols[hsh(kind, i, j) % len(cols)]
                hh = 0.18 + (hsh(i, j) % 4) * 0.05
                b0, b1, z0 = a0 + 0.1 + i * 0.22, a0 + 0.28 + i * 0.22, zz + 0.04
                q = hsh(kind, "shape", i, j) % 4
                if q == 0:     # glass jar with a coloured lid
                    x, y, _ = F.p((b0 + b1) / 2, 0, o)
                    g.cyl(x, y, z0, z0 + hh * 0.8, 0.075, 6, c)
                    g.cyl(x, y, z0 + hh * 0.8, z0 + hh * 0.8 + 0.04, 0.08, 6, "metal_light" if c != "white" else "red")
                elif q == 1:   # rolled fabric / rug lying along the shelf
                    x, y, _ = F.p((b0 + b1) / 2, 0, o)
                    g.prism([F.p(b0 - 0.02, z0 + 0.07 + 0.07 * math.sin(t * math.pi / 3), o + 0.07 * math.cos(t * math.pi / 3)) for t in range(6)],
                            [F.p(b1 + 0.02, z0 + 0.07 + 0.07 * math.sin(t * math.pi / 3), o + 0.07 * math.cos(t * math.pi / 3)) for t in range(6)], c)
                else:          # carton with a white label
                    g.fbox(F, b0, b1, z0, z0 + hh, o - 0.06, o + 0.06, c, skip=("back", "bottom"))
                    g.face([F.p(b0 + 0.03, z0 + hh * 0.35, o + 0.061), F.p(b1 - 0.03, z0 + hh * 0.35, o + 0.061),
                            F.p(b1 - 0.03, z0 + hh * 0.7, o + 0.061), F.p(b0 + 0.03, z0 + hh * 0.7, o + 0.061)],
                           "white" if c != "white" else "yellow", tuple(F.n), glob=False)
    elif kind == "tvs":
        for i in range(n // 2 + 1):
            a = a0 + 0.2 + i * 1.0
            for zz in (z, z + 0.75):
                g.fbox(F, a, a + 0.8, zz, zz + 0.6, o - 0.1, o + 0.08, "black", skip=("back",))
                g.face([F.p(a + 0.06, zz + 0.06, o + 0.081), F.p(a + 0.74, zz + 0.06, o + 0.081),
                        F.p(a + 0.74, zz + 0.54, o + 0.081), F.p(a + 0.06, zz + 0.54, o + 0.081)], "screen", tuple(F.n))
    elif kind == "aquarium":
        g.fbox(F, a0 + 0.2, a1 - 0.2, z, z + 0.8, o - 0.1, o + 0.1, "black", skip=("back",))
        g.face([F.p(a0 + 0.25, z + 0.05, o + 0.101), F.p(a1 - 0.25, z + 0.05, o + 0.101),
                F.p(a1 - 0.25, z + 0.75, o + 0.101), F.p(a0 + 0.25, z + 0.75, o + 0.101)], "sea", tuple(F.n))
    elif kind == "plants":
        for i in range(n):
            pot(g, F.p(a0 + 0.3 + i * 0.5, 0, o), z, ("flower_pink", "flower_red", "flower_yel")[i % 3])
    elif kind == "tea":
        g.fbox(F, a0 + 0.1, a1 - 0.1, z, z + 0.08, o - 0.1, o + 0.1, "wood_light", skip=("back",))
        for i in range(int((a1 - a0) / 0.3)):
            x, y, _ = F.p(a0 + 0.25 + i * 0.3, 0, o)
            g.cyl(x, y, z + 0.08, z + 0.22, 0.04, 6, "red", r1=0.05)
    elif kind == "mirror":
        g.fbox(F, a0 + 0.3, a1 - 0.3, z + 0.3, z + 1.6, o - 0.12, o - 0.08, "sky", skip=("back",))
        g.cyl(*F.p((a0 + a1) / 2, 0, o + 0.05)[:2], z, z + 0.5, 0.25, 8, "red")
    elif kind == "mannequin":
        x, y, _ = F.p((a0 + a1) / 2, 0, o)
        g.cyl(x, y, z, z + 0.9, 0.03, 4, "steel")
        g.cyl(x, y, z + 0.9, z + 1.5, 0.16, 8, "fabric_purple", r1=0.2)
        g.sphere((x, y, z + 1.6), 0.1, 6, 3, "trim")


def outside(g, F, kind, a0, a1, W):
    if kind == "crates":
        for i in range(int((a1 - a0) / 0.7)):
            crate(g, F.p(a0 + 0.35 + i * 0.7, 0, 0.45), 0.0, ("orange", "red", "green", "yellow")[i % 4], z=0.3)
            g.fbox(F, a0 + 0.02 + i * 0.7, a0 + 0.68 + i * 0.7, 0, 0.3, 0.12, 0.8, "wood_light", skip=("back",))
    elif kind == "buckets":
        for i in range(3):
            bucket(g, F.p(a0 + 0.35 + i * 0.6, 0, 0.4))
    elif kind == "freezer":
        x, y, _ = F.p((a0 + a1) / 2, 0, 0.5)
        g.merge(p_freezer(), lambda v: v + Vector((x, y, 0)))
    elif kind == "stools":
        for i in range(2):
            stool(g, F.p(a0 + 0.6 + i * 1.4, 0, 0.6))
    elif kind == "tables":
        tea_table(g, F.p((a0 + a1) / 2, 0, 0.9))
    elif kind == "rack":
        x, y, _ = F.p(a0 + 0.5, 0, 0.35)
        for i, c in enumerate(("red", "blue", "yellow", "white")):
            g.box(x - 0.3, x + 0.3, y - 0.12 + i * 0.0, y + 0.12, 0.3 + i * 0.25, 0.33 + i * 0.25, c)
        g.box(x - 0.32, x - 0.28, y - 0.15, y + 0.15, 0, 1.3, "metal")
        g.box(x + 0.28, x + 0.32, y - 0.15, y + 0.15, 0, 1.3, "metal")
    elif kind == "basket":
        x, y, _ = F.p(a0 + 0.5, 0, 0.4)
        g.cyl(x, y, 0, 0.55, 0.06, 4, "wood_light")
        g.cyl(x, y, 0.55, 0.7, 0.35, 8, "wood_light", r1=0.4)
        for i in range(5):
            g.torus((x + 0.2 * math.cos(i * 1.25), y + 0.2 * math.sin(i * 1.25), 0.72), 0.09, 0.035, 8, 4, "simit")
    elif kind == "pole":
        barber_pole(g, F, W - 0.3, 1.5)
    elif kind == "sacks":
        for i, c in enumerate(("red", "mustard", "wood_mid", "plant")):
            x, y, _ = F.p(a0 + 0.3 + i * 0.5, 0, 0.4)
            g.cyl(x, y, 0, 0.5, 0.21, 8, "khaki", r1=0.19)
            g.torus((x, y, 0.5), 0.19, 0.04, 8, 4, "khaki")
            g.cyl(x, y, 0.45, 0.6, 0.18, 8, c, r1=0.02)
            g.ground_shadow(x, y, 0.3, 0.3)
    elif kind == "carpets":
        cols = ("oxblood", "fabric_blue", "rust", "red", "teal_dark")
        for i in range(4):   # rolled rugs leaning on the wall + a folded pile
            x, y, _ = F.p(a0 + 0.25 + i * 0.32, 0, 0.32)
            g.beam((x, y, 0.0), (x + 0.12, y + 0.26, 1.7 - 0.1 * i), 0.22, 0.22, cols[i])
        x, y, _ = F.p(a1 - 0.6, 0, 0.6)
        for k in range(5):
            g.box(x - 0.55, x + 0.55, y - 0.4, y + 0.4, k * 0.07, k * 0.07 + 0.07, cols[k % 5])
        g.ground_shadow(x, y, 0.75, 0.6)


# ------------------------------------------------------------------ roofs
def roof_hip(W, sw="roof", strip="roof_dark"):
    g = G()
    e = 0.45
    x0, x1, y0, y1 = -e, W + e, -e, D + e
    h = (W / 2 + e) * 0.55
    r0, r1 = (W / 2, y0 + W / 2 + e, h), (W / 2, y1 - W / 2 - e, h)
    c = (W / 2, D / 2, -1.0)
    zr = (0, h)
    faces = [[(x0, y0, 0), (x1, y0, 0), r0], [(x1, y1, 0), (x0, y1, 0), r1],
             [(x0, y1, 0), (x0, y0, 0), r0, r1], [(x1, y0, 0), (x1, y1, 0), r1, r0]]
    g.poly_out(faces, sw, c, zr)
    g.face([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], "wood_light", (0, 0, -1), shade=0.7)
    g.box(x0, x1, y0, y1, -0.14, 0.0, "trim", skip=("top", "bottom"))
    # tile courses: thin darker strips on the front hip and long slopes
    for i in range(1, 5):
        t = i / 5
        g.beam((x0 + (r0[0] - x0) * t, y0 + (r0[1] - y0) * t, h * t + 0.02), (x1 - (x1 - r0[0]) * t, y0 + (r0[1] - y0) * t, h * t + 0.02),
               0.06, 0.04, strip)
    g.beam(r0, r1, 0.14, 0.12, strip) if r1[1] > r0[1] else None
    for a, b in (((x0, y0, 0), r0), ((x1, y0, 0), r0), ((x0, y1, 0), r1), ((x1, y1, 0), r1)):
        g.beam(a, b, 0.12, 0.1, strip)
    cx, cy = W * 0.72, D * 0.62
    g.box(cx - 0.3, cx + 0.3, cy - 0.3, cy + 0.3, 0, h + 0.9, "coral", skip=("bottom",))
    g.box(cx - 0.38, cx + 0.38, cy - 0.38, cy + 0.38, h + 0.9, h + 1.0, "stone_light")
    return g


def roof_flat(W):
    g = G()
    t = 0.22
    for x0, x1, y0, y1 in ((0, W, 0, t), (0, W, D - t, D), (0, t, t, D - t), (W - t, W, t, D - t)):
        g.box(x0, x1, y0, y1, 0, 0.75, "concrete", skip=("bottom",))
    g.box(-0.05, W + 0.05, -0.05, t + 0.05, 0.75, 0.85, "stone_light", skip=("bottom",))
    if W >= 6:
        g.box(W - 2.6, W - 0.6, D - 3.2, D - 0.8, 0, 2.3, "concrete", skip=("bottom",))
        g.box(W - 2.7, W - 0.5, D - 3.3, D - 0.7, 2.3, 2.42, "stone_light")
        g.face([(W - 2.0, D - 3.201, 0.05), (W - 1.2, D - 3.201, 0.05), (W - 1.2, D - 3.201, 2.0), (W - 2.0, D - 3.201, 2.0)], "wood_mid", (0, -1, 0))
    g.cyl(1.0, D - 1.0, 0, 0.9, 0.08, 6, "steel")
    return g


# ------------------------------------------------------------------ cumba / balcony
def geraniums(g, x, y, z, flower):
    # The back of the planter sits flush against the timber / railing. Keep the flowers
    # in the opaque batch, even at grazing angles on mobile.
    g.box(x - .48, x + .48, y - .22, y, z - .18, z, "pot", skip=("back", "top"))
    g.box(x - .51, x + .51, y - .24, y, z - .05, z + .02, "roof_pale", skip=("back", "bottom"))
    for dx in (-.33, .33):
        g.box(x + dx - .02, x + dx + .02, y - .23, y + .01, z - .2, z - .05, "metal")
    for i, height in enumerate((.10, .15, .09, .13, .08)):
        cx = x + (i - 2) * .19
        cy = y - (.19 if i % 2 else .13)
        g.sphere((cx, cy, z + .04), .137, 5, 2, "plant" if i % 2 else "plant_dark", sx=1.18)
        g.sphere((cx + .03, cy - .06, z + height), .077, 5, 2, flower if i != 2 else "flower_pink")
    for dx in (-.29, .22):
        g.sphere((x + dx, y - .26, z - .06), .073, 4, 2, "plant", sz=2.1)


def cumba(w=2.8, dp=0.85, c=0.0, floors=1, nwin=3):
    g = G()
    h = floors * FH - 0.3
    g.zr = (-1.0, h + 0.4)
    fw = w - 2 * c
    L = math.hypot(c, dp)
    fronts = [(Fr((-w / 2 + c, -dp, 0), (1, 0, 0)), fw, nwin)]
    if c > 0:
        fronts += [(Fr((-w / 2, 0, 0), (c, -dp, 0)), L, 1), (Fr((w / 2 - c, -dp, 0), (c, dp, 0)), L, 1)]
    else:
        fronts += [(Fr((-w / 2, 0, 0), (0, -1, 0)), dp, 1), (Fr((w / 2, -dp, 0), (0, 1, 0)), dp, 1)]
    for fi, (F, Lf, nw) in enumerate(fronts):
        holes = []
        for f in range(floors):
            fz = f * FH
            if nw == 1:
                if Lf > 0.6:
                    holes.append((0.15, Lf - 0.15, fz + 0.95, fz + 2.35))
            else:
                ww = (Lf - 0.2 * (nw + 1)) / nw
                for i in range(nw):
                    a0 = 0.2 + i * (ww + 0.2)
                    holes.append((a0, a0 + ww, fz + 0.95, fz + 2.35))
        wall_holes(g, F, 0, Lf, 0, h, holes, "wood_dark")
        for j, (a0, a1, z0, z1) in enumerate(holes):
            reveal(g, F, a0, a1, z0, z1, 0.08, "wood_dark")
            glass(g, F, a0, a1, z0, z1, -0.08, lit_glass(w, c, fi, j, floors))
            sash(g, F, a0, a1, z0, z1, -0.07, "wood_light", split=0.72, vbars=0)
            g.fbox(F, a0 + 0.05, a1 - 0.05, z0 - 0.7, z0 - 0.15, 0, 0.03, "wood_mid", skip=("back",))
        for f in range(floors):
            fz = f * FH
            g.fbox(F, -0.02, Lf + 0.02, fz + 0.82, fz + 0.92, 0, 0.05, "wood_mid", skip=("back",))
            g.fbox(F, -0.02, Lf + 0.02, fz + 2.4, fz + 2.5, 0, 0.04, "wood_mid", skip=("back",))
    if c > 0:
        geraniums(g, -.43 if floors == 1 else .42, -dp - .05, .91, "flower_red")
    plan = [(-w / 2, 0), (-w / 2 + c, -dp), (w / 2 - c, -dp), (w / 2, 0)]
    g.face([(x, y, 0) for x, y in plan], "wood_dark", (0, 0, -1), shade=0.6)

    def grow(pts, d):
        return [(x + (-d if x < 0 else d), y - (d if y < 0 else 0), 0) for x, y in pts]
    cap = grow(plan, 0.14)
    g.prism([(x, y, h) for x, y, _ in cap], [(x, y, h + 0.16) for x, y, _ in cap], "wood_mid")
    top = [(x * 0.92, y * 0.35, h + 0.42) for x, y, _ in cap]
    g.prism([(x, y, h + 0.16) for x, y, _ in cap], top, "roof", caps=True)
    base = grow(plan, 0.06)
    g.prism([(x, y, -0.18) for x, y, _ in base], [(x, y, 0) for x, y, _ in base], "wood_mid")
    for x in ([-w / 2 + 0.3, w / 2 - 0.3] + ([0.0] if w > 2.2 else [])):
        g.beam((x, -0.02, -0.95), (x, -dp + 0.2, -0.17), 0.12, 0.12, "wood_dark")
    g.wall_shadow(0, -0.55, w / 2 + 0.35, 0.75)
    return g


def balcony(w=3.0, dp=1.0, extras=0):
    g = G()
    g.box(-w / 2, w / 2, -dp, 0, -0.16, 0, "trim", skip=("back",))
    for x in (-w / 2 + 0.25, w / 2 - 0.25):
        g.beam((x, -0.02, -0.7), (x, -dp + 0.15, -0.16), 0.1, 0.12, "trim")
    railing(g, F0, -w / 2, w / 2, 0, 0.0, dp, "metal", h=1.0, step=0.13)
    if extras != 1:
        geraniums(g, -.68 if extras == 0 else 1.12, -dp - .015, .98, "flower_pink" if extras else "flower_red")
    if extras >= 1:
        pot(g, (-w / 2 + 0.3, -dp + 0.25, 0), 0, "flower_red")
        pot(g, (w / 2 - 0.3, -dp + 0.25, 0), 0, "flower_pink", tall=True)
        g.box(-0.4, 0.4, -dp + 0.1, -dp + 0.3, 0.96, 1.12, "pot", skip=("bottom",))
        for i in range(4):
            g.sphere((-0.3 + i * 0.2, -dp + 0.2, 1.17), 0.08, 5, 3, ("flower_red", "flower_yel")[i % 2])
    if extras >= 2:
        for x in (-w / 2 + 0.6, w / 2 - 0.6):
            g.beam((x, -0.25, 0), (x, -0.25, 1.6), 0.03, 0.03, "steel")
        laundry_line(g, (-w / 2 + 0.6, -0.25, 1.6), (w / 2 - 0.6, -0.25, 1.6), 0.08, 7, seed=w)
    g.wall_shadow(0, -0.45, w / 2 + 0.25, 0.6, 0.8)
    return g


# ------------------------------------------------------------------ props
FABRICS = ["red", "yellow", "fabric_blue", "white", "flower_pink", "turquoise", "fabric_purple", "orange", "mint"]


def garment(g, p, kind, col, rot=0.0):
    x, y, z = p
    shapes = {
        "shirt": [(-0.22, 0), (0.22, 0), (0.3, -0.12), (0.2, -0.18), (0.2, -0.62), (-0.2, -0.62), (-0.2, -0.18), (-0.3, -0.12)],
        "towel": [(-0.25, 0), (0.25, 0), (0.25, -0.7), (-0.25, -0.7)],
        "pants": [(-0.2, 0), (0.2, 0), (0.22, -0.8), (0.06, -0.8), (0.0, -0.25), (-0.06, -0.8), (-0.22, -0.8)],
        "sock": [(-0.05, 0), (0.05, 0), (0.05, -0.22), (0.12, -0.3), (-0.05, -0.3)],
        "dress": [(-0.15, 0), (0.15, 0), (0.3, -0.75), (-0.3, -0.75)],
    }
    ca, sa = math.cos(rot), math.sin(rot)
    pts = [(x + u * ca, y + u * sa, z + v) for u, v in shapes[kind]]
    n = (sa, -ca, 0)
    g.face(pts, col, n, zr=(z - 0.8, z))
    g.face(pts, col, (-n[0], -n[1], 0), zr=(z - 0.8, z), shade=0.8)
    for u in (shapes[kind][0][0] + 0.04, shapes[kind][1][0] - 0.04):
        g.box(x + u * ca - 0.012, x + u * ca + 0.012, y + u * sa - 0.02, y + u * sa + 0.02, z - 0.03, z + 0.03, "wood_light")


def laundry_line(g, a, b, sag, n, seed=0, kinds=("shirt", "towel", "pants", "sock", "dress", "shirt")):
    r = random.Random(hsh("laundry", seed))
    pts = []
    for i in range(11):
        t = i / 10
        pts.append(tuple(Vector(a).lerp(Vector(b), t) + Vector((0, 0, -sag * 4 * t * (1 - t)))))
    g.polyline(pts, 0.018, "white")
    d = Vector(b) - Vector(a)
    rot = math.atan2(d.y, d.x)
    for i in range(n):
        t = (i + 0.5) / n + r.uniform(-0.02, 0.02)
        p = Vector(a).lerp(Vector(b), t) + Vector((0, 0, -sag * 4 * t * (1 - t)))
        garment(g, tuple(p), r.choice(kinds), r.choice(FABRICS), rot)


def leaf_cards(g, c, w, h, card, n=2, yaw=0.0, tilt=0.0):
    # n crossed vertical cards centred on c (bottom at c.z).
    for i in range(n):
        th = yaw + math.pi * i / n
        r = Vector((math.cos(th), math.sin(th), 0))
        up = Vector((0, 0, 1))
        if tilt:
            up = Matrix.Rotation(tilt, 3, r) @ up
        b = Vector(c)
        pts = [b - r * w / 2, b + r * w / 2, b + r * w / 2 + up * h, b - r * w / 2 + up * h]
        g.card([tuple(p) for p in pts], card, tuple(r.cross(up)))


def p_blade(word):
    g = G()
    blade_sign(g, F0, 0, 0, word)
    return g


def pot(g, p, z, flower="flower_red", tall=False):
    x, y = p[0], p[1]
    z = z + (p[2] if len(p) > 2 else 0)
    h = 0.4 if tall else 0.26
    g.cyl(x, y, z, z + h, 0.12 if not tall else 0.13, 7, "pot", r1=0.17 if not tall else 0.15)
    g.ground_shadow(x, y, 0.25, 0.25, z)
    if tall:
        for i in range(6):
            a = i * 1.05
            g.beam((x, y, z + h), (x + 0.32 * math.cos(a), y + 0.32 * math.sin(a), z + h + 0.55), 0.05, 0.02, "plant")
    else:
        leaf_cards(g, (x, y, z + h - 0.06), 0.5, 0.55, "bush", 2, yaw=x * 3.1)
        for i in range(4):
            a = i * 1.6
            g.sphere((x + 0.12 * math.cos(a), y + 0.12 * math.sin(a), z + h + 0.3), 0.05, 5, 3, flower)


def crate(g, p, rot, fruit, z=0.0):
    # Slatted wooden crate: corner posts, three slats per side with gaps, fruit heaped on top.
    x, y, _ = p
    w, d, h = 0.3, 0.2, 0.24
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.box(x + sx * w - 0.025, x + sx * w + 0.025, y + sy * d - 0.025, y + sy * d + 0.025, z, z + h, "wood_mid")
    for k in range(3):
        z0 = z + 0.02 + k * 0.08
        for sy in (-1, 1):
            g.box(x - w, x + w, y + sy * d - 0.012, y + sy * d + 0.012, z0, z0 + 0.055, "wood_light", skip=("bottom",))
        for sx in (-1, 1):
            g.box(x + sx * w - 0.012, x + sx * w + 0.012, y - d, y + d, z0, z0 + 0.055, "wood_light", skip=("bottom",))
    g.face([(x - w, y - d, z + 0.17), (x + w, y - d, z + 0.17), (x + w, y + d, z + 0.17), (x - w, y + d, z + 0.17)], fruit, (0, 0, 1), shade=0.6)
    for i in range(3):
        for j in range(2):
            g.sphere((x - 0.19 + i * 0.19, y - 0.09 + j * 0.18, z + 0.22), 0.085, 7, 4, fruit)
    g.ground_shadow(x, y, 0.45, 0.32, z)


def bucket(g, p):
    x, y, _ = p
    g.ground_shadow(x, y, 0.28, 0.28)
    g.cyl(x, y, 0, 0.35, 0.15, 7, "steel", r1=0.19)
    cols = ["flower_red", "flower_pink", "flower_yel", "white", "fabric_purple"]
    for i in range(6):
        a = i * 1.05
        tx, ty = x + 0.1 * math.cos(a), y + 0.1 * math.sin(a)
        g.beam((x, y, 0.3), (tx, ty, 0.75), 0.02, 0.02, "plant")
        g.sphere((tx, ty, 0.78), 0.07, 5, 3, cols[(i + int(x * 3)) % len(cols)])


def stool(g, p):
    x, y, _ = p
    g.ground_shadow(x, y, 0.26, 0.26)
    g.cyl(x, y, 0.38, 0.43, 0.17, 8, "red")
    for i in range(3):
        a = i * 2.09
        g.beam((x + 0.12 * math.cos(a), y + 0.12 * math.sin(a), 0), (x + 0.08 * math.cos(a), y + 0.08 * math.sin(a), 0.38), 0.03, 0.03, "wood_mid")


def tea_table(g, p):
    x, y, _ = p
    g.ground_shadow(x, y, 0.5, 0.45)
    g.cyl(x, y, 0.55, 0.6, 0.32, 10, "white")
    g.cyl(x, y, 0, 0.55, 0.04, 5, "metal")
    g.cyl(x, y, 0, 0.03, 0.2, 6, "metal")
    for dx in (-0.1, 0.1):
        g.cyl(x + dx, y, 0.6, 0.62, 0.06, 6, "red")
        g.cyl(x + dx, y, 0.62, 0.72, 0.03, 6, "red", r1=0.035)
    stool(g, (x - 0.55, y, 0))
    stool(g, (x + 0.55, y, 0))


def barber_pole(g, F, a, z):
    x, y, _ = F.p(a, 0, 0.18)
    g.fbox(F, a - 0.05, a + 0.05, z, z + 0.9, 0, 0.1, "metal", skip=("back",))
    cols = ["red", "white", "blue", "white"]
    seg, rings = 6, 6
    for j in range(rings):
        z0, z1 = z + 0.1 + j * 0.12, z + 0.1 + (j + 1) * 0.12
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            c = cols[(i + j) % 4]
            pts = [(x + 0.08 * math.cos(a0), y + 0.08 * math.sin(a0), z0), (x + 0.08 * math.cos(a1), y + 0.08 * math.sin(a1), z0),
                   (x + 0.08 * math.cos(a1), y + 0.08 * math.sin(a1), z1), (x + 0.08 * math.cos(a0), y + 0.08 * math.sin(a0), z1)]
            m = (a0 + a1) / 2
            g.face(pts, c, (math.cos(m), math.sin(m), 0), smooth_=False)
    g.sphere((x, y, z + 0.1), 0.09, 6, 3, "steel")
    g.sphere((x, y, z + 0.82), 0.09, 6, 3, "steel")


def p_ac():
    # Split-AC outdoor unit: rounded-edge casing, recessed fan grille with blades, vents, brackets, pipe run.
    g = G()
    g.box(-0.42, 0.42, -0.34, -0.04, 0.02, 0.58, "metal_light")
    for z0, z1 in ((0.0, 0.02), (0.58, 0.6)):
        g.box(-0.4, 0.4, -0.32, -0.06, z0, z1, "metal_light")
    c = [(0.12 + 0.21 * math.cos(2 * math.pi * i / 14), -0.341, 0.3 + 0.21 * math.sin(2 * math.pi * i / 14)) for i in range(14)]
    g.face(c, "metal", (0, -1, 0))
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        g.face([(0.12, -0.344, 0.3), (0.12 + 0.18 * math.cos(a), -0.344, 0.3 + 0.18 * math.sin(a)),
                (0.12 + 0.18 * math.cos(a + 0.6), -0.344, 0.3 + 0.18 * math.sin(a + 0.6))], "steel", (0, -1, 0))
    for z in (0.12, 0.2, 0.28, 0.36, 0.44):
        g.box(-0.37, -0.13, -0.35, -0.34, z, z + 0.03, "steel", skip=("back",))
    for x in (-0.3, 0.3):
        g.beam((x, 0, -0.25), (x, -0.32, -0.01), 0.04, 0.04, "metal")
        g.box(x - 0.02, x + 0.02, -0.36, 0, -0.03, 0, "metal")
    g.polyline([(0.42, -0.2, 0.15), (0.52, -0.2, 0.15), (0.52, -0.03, 0.15), (0.52, -0.03, -0.6)], 0.035, "white")
    g.wall_shadow(0.0, 0.1, 0.62, 0.55, 0.8)
    return g


def p_dish():
    # Concave dish (rim, mid ring, deep centre), feed arm with LNB, wall bracket.
    g = G()
    c = Vector((0, -0.55, 0.15))
    ax = Vector((0, -0.85, 0.5)).normalized()
    u = Vector((1, 0, 0))
    v = ax.cross(u).normalized()
    R, seg = 0.36, 14
    ring = lambda rad, back: [c - ax * back + (u * math.cos(2 * math.pi * i / seg) + v * math.sin(2 * math.pi * i / seg)) * rad for i in range(seg)]
    rim, mid, ctr = ring(R, 0.0), ring(R * 0.6, 0.07), c - ax * 0.1
    zr = (-0.3, 0.6)
    for i in range(seg):
        j = (i + 1) % seg
        g.face([tuple(rim[i]), tuple(rim[j]), tuple(mid[j]), tuple(mid[i])], "metal_light", tuple(ax), zr, smooth_=True)
        g.face([tuple(mid[i]), tuple(mid[j]), tuple(ctr)], "metal_light", tuple(ax), zr, 0.92, smooth_=True)
        g.face([tuple(rim[j]), tuple(rim[i]), tuple(ctr - ax * 0.03)], "metal_light", tuple(-ax), zr, 0.8)
    lnb = c + ax * 0.3
    g.beam(tuple(c - v * R * 0.95), tuple(lnb), 0.025, 0.025, "steel")
    g.box(lnb.x - 0.04, lnb.x + 0.04, lnb.y - 0.06, lnb.y + 0.02, lnb.z - 0.04, lnb.z + 0.04, "metal")
    g.beam(tuple(ctr - ax * 0.03), (0, -0.02, 0.0), 0.04, 0.04, "steel")
    g.box(-0.08, 0.08, -0.03, 0, -0.12, 0.12, "steel")
    return g


def p_pot(kind):
    g = G()
    if kind == "a":
        pot(g, (0, 0, 0), 0, "flower_red")
    elif kind == "b":
        pot(g, (0, 0, 0), 0, "flower_pink", tall=True)
    elif kind == "box":
        g.box(-0.45, 0.45, -0.22, 0, 0, 0.18, "pot", skip=("back",))
        g.box(-0.5, 0.5, -0.24, 0, -0.05, 0.0, "metal", skip=("back",))
        g.card([(-0.48, -0.13, 0.1), (0.48, -0.13, 0.1), (0.48, -0.13, 0.55), (-0.48, -0.13, 0.55)], "bush", (0, -1, 0),
               ((0, 0.35), (1, 0.35), (1, 1), (0, 1)))
        for i in range(7):
            g.sphere((-0.38 + i * 0.125, -0.16, 0.36 + 0.06 * (i % 2)), 0.045, 5, 3, ("flower_red", "flower_pink", "flower_yel")[i % 3])
    return g


def p_ivy():
    # Planter on a sill with alpha-card ivy cascading down the wall (cards fanned slightly for parallax).
    g = G()
    r = random.Random(4)
    g.box(-0.42, 0.42, -0.22, 0, 0, 0.18, "pot", skip=("back",))
    g.card([(-0.45, -0.12, 0.08), (0.45, -0.12, 0.08), (0.45, -0.12, 0.45), (-0.45, -0.12, 0.45)], "bush", (0, -1, 0),
           ((0, 0.5), (1, 0.5), (1, 1), (0, 1)))
    for i, (x, w, h) in enumerate(((-0.25, 0.6, 1.9), (0.2, 0.55, 1.4), (0.0, 0.7, 1.1), (-0.05, 0.5, 2.3))):
        yaw = r.uniform(-0.25, 0.25)
        o = -0.06 - 0.05 * i
        rr = Vector((math.cos(yaw), math.sin(yaw), 0))
        c = Vector((x, o, 0.2))
        pts = [c - rr * w / 2 - Vector((0, 0, h)), c + rr * w / 2 - Vector((0, 0, h)), c + rr * w / 2, c - rr * w / 2]
        g.card([tuple(p) for p in pts], "ivy", (0, -1, 0))
    return g


def p_drainpipe(h=10.0):
    g = G()
    g.cyl(0, -0.1, 0.18, h, 0.055, 6, "steel")
    g.beam((0, -0.1, 0.2), (0, -0.32, 0.05), 0.11, 0.11, "steel")
    z = 0.8
    while z < h:
        g.box(-0.07, 0.07, -0.12, 0, z, z + 0.05, "metal", skip=("back",))
        z += 1.8
    g.cyl(0, -0.1, h, h + 0.25, 0.09, 6, "steel", r1=0.13)
    return g


def p_elecbox():
    # Chamfered street cabinet with doors, vents, a lipped cap and a concrete plinth.
    g = G()
    w, d, h, ch = 0.42, 0.2, 1.15, 0.05
    oct_ = [(-w + ch, -d), (w - ch, -d), (w, -d + ch), (w, d - ch), (w - ch, d), (-w + ch, d), (-w, d - ch), (-w, -d + ch)]
    g.prism([(x, y, 0.08) for x, y in oct_], [(x, y, h) for x, y in oct_], "steel")
    cap = [(x * 1.08, y * 1.15, 0) for x, y in oct_]
    g.prism([(x, y, h) for x, y, _ in cap], [(x * 0.96, y * 0.9, h + 0.07) for x, y, _ in cap], "metal")
    for x0, x1 in ((-w + 0.06, -0.015), (0.015, w - 0.06)):
        g.box(x0, x1, -d - 0.012, -d, 0.15, h - 0.08, "steel", skip=("back",), shade=1.08)
        g.box(x0 + 0.05, x1 - 0.05, -d - 0.016, -d - 0.012, h - 0.3, h - 0.18, "metal", skip=("back",))
        g.box(x0 + 0.05, x1 - 0.05, -d - 0.016, -d - 0.012, 0.25, 0.37, "metal", skip=("back",))
    g.face([(-0.1, -d - 0.017, 0.75), (0.1, -d - 0.017, 0.75), (0.1, -d - 0.017, 0.9), (-0.1, -d - 0.017, 0.9)], "yellow", (0, -1, 0))
    g.box(-w - 0.04, w + 0.04, -d - 0.04, d + 0.04, 0, 0.08, "concrete", skip=("bottom",))
    g.ground_shadow(0, 0, 0.65, 0.4)
    return g


def p_meter():
    g = G()
    g.box(-0.22, 0.22, -0.16, 0, 0, 0.5, "white", skip=("back",))
    g.face([(-0.12, -0.161, 0.2), (0.12, -0.161, 0.2), (0.12, -0.161, 0.38), (-0.12, -0.161, 0.38)], "glass", (0, -1, 0))
    g.polyline([(0.1, -0.08, 0), (0.1, -0.08, -0.8), (0.1, -0.03, -0.9)], 0.03, "metal")
    return g


def p_cat(pose, col):
    # Low-poly cat with a readable silhouette: pear body, haunches, front legs, round head with muzzle,
    # wide triangular ears and a thick tail curling round the paws. ~0.4 m tall sitting (1.3x life size).
    g = G()
    belly = "fur_white" if col != "fur_white" else "trim"
    ear_in = "flower_pink"
    if pose == "sit":
        g.sphere((0, 0.02, 0.13), 0.13, 10, 6, col, sz=1.0, sx=0.95)        # haunches
        g.sphere((0, -0.02, 0.24), 0.095, 10, 6, col, sz=1.25, sx=0.85)     # chest
        g.sphere((0, -0.075, 0.22), 0.06, 8, 4, belly, sz=1.3)
        for sx in (-0.045, 0.045):
            g.beam((sx, -0.07, 0.2), (sx, -0.09, 0.015), 0.04, 0.045, col)
            g.sphere((sx, -0.1, 0.015), 0.026, 6, 3, belly, sz=0.6)
        hz = 0.38
        g.sphere((0, -0.04, hz), 0.085, 10, 6, col, sz=0.88, sx=1.08)
        g.sphere((0, -0.11, hz - 0.025), 0.035, 7, 4, belly, sz=0.75, sx=1.3)
        g.sphere((0, -0.143, hz - 0.012), 0.011, 4, 2, "flower_pink")
        for s in (-1, 1):
            base = [(s * 0.025, -0.045, hz + 0.06), (s * 0.085, -0.03, hz + 0.045), (s * 0.06, -0.075, hz + 0.05)]
            tip = [(s * 0.07, -0.04, hz + 0.13)] * 3
            g.prism(base, tip, col, caps=False)
            g.face([(s * 0.04, -0.079, hz + 0.065), (s * 0.072, -0.068, hz + 0.058), (s * 0.067, -0.06, hz + 0.11)], ear_in, (0, -1, 0.2))
            g.sphere((s * 0.032, -0.118, hz + 0.012), 0.014, 5, 3, "black")
        g.polyline([(0.08, 0.1, 0.04), (0.16, 0.04, 0.03), (0.15, -0.07, 0.03), (0.07, -0.13, 0.035), (0.0, -0.14, 0.05)], 0.045, col)
        g.ground_shadow(0, -0.01, 0.2, 0.2)
    else:
        g.sphere((0, 0, 0.1), 0.1, 10, 6, col, sz=0.9, sx=1.9)
        g.sphere((-0.17, 0, 0.16), 0.08, 10, 6, col, sz=0.9, sx=1.05)
        g.sphere((-0.235, 0, 0.145), 0.032, 6, 3, belly, sx=1.2)
        for s in (-1, 1):
            g.prism([(-0.2, s * 0.025, 0.21), (-0.15, s * 0.075, 0.2), (-0.21, s * 0.07, 0.19)], [(-0.19, s * 0.06, 0.28)] * 3, col, caps=False)
            g.sphere((-0.24, s * 0.03, 0.18), 0.012, 4, 2, "flower_yel")
        g.polyline([(0.17, 0.0, 0.07), (0.24, 0.07, 0.03), (0.12, 0.13, 0.025), (-0.02, 0.12, 0.025)], 0.04, col)
        g.ground_shadow(0, 0, 0.3, 0.16)
    g.xform(0, lambda v: v * 1.05)
    return g


def p_steps(n=3, w=1.3):
    g = G()
    for i in range(n):
        g.box(-w / 2, w / 2, -0.32 * (n - i), 0, i * 0.16, (i + 1) * 0.16, "stone_light", skip=("back", "bottom"))
    return g


def p_steps_rail():
    g = G()
    n = 6
    for i in range(n):
        g.box(i * 0.3, n * 0.3 + 0.8, -1.0, 0, 0, (i + 1) * 0.17 if i < n - 1 else n * 0.17, "stone_light", skip=("back", "bottom"))
    top = n * 0.17
    pts = [(0.05, -0.95, 0.9 + 0.17), (n * 0.3, -0.95, top + 0.9), (n * 0.3 + 0.75, -0.95, top + 0.9)]
    g.polyline(pts, 0.04, "metal")
    for x in (0.05, n * 0.3 * 0.5, n * 0.3, n * 0.3 + 0.75):
        zb = min(int(x / 0.3) + 1, n) * 0.17
        g.beam((x, -0.95, zb), (x, -0.95, zb + 0.95 if x < n * 0.3 else top + 0.9), 0.03, 0.03, "metal")
    for i in range(1, 2 * n):
        x = i * 0.15
        zb = min(int(x / 0.3) + 1, n) * 0.17
        zt = 0.9 + 0.17 + (top - 0.17) * x / (n * 0.3)
        g.beam((x, -0.95, zb), (x, -0.95, zt), 0.015, 0.015, "metal")
    return g


def p_trash():
    # Municipal wheelie bin: tapered ribbed body, overhanging lid with handle, axle and wheels.
    g = G()
    w0, w1, d0, d1, h = 0.27, 0.31, 0.3, 0.34, 0.95
    g.prism([(-w0, -d0, 0.06), (w0, -d0, 0.06), (w0, d0, 0.06), (-w0, d0, 0.06)],
            [(-w1, -d1, h), (w1, -d1, h), (w1, d1, h), (-w1, d1, h)], "green_dark")
    for z in (0.3, 0.6):
        k = z / h
        w, d = w0 + (w1 - w0) * k, d0 + (d1 - d0) * k
        g.box(-w - 0.015, w + 0.015, -d - 0.015, d + 0.015, z, z + 0.04, "green_dark", shade=0.85)
    g.prism([(-w1 - 0.03, -d1 - 0.04, h), (w1 + 0.03, -d1 - 0.04, h), (w1 + 0.03, d1 + 0.03, h), (-w1 - 0.03, d1 + 0.03, h)],
            [(-w1 - 0.02, -d1 - 0.02, h + 0.06), (w1 + 0.02, -d1 - 0.02, h + 0.06), (w1 + 0.02, d1 + 0.01, h + 0.08), (-w1 - 0.02, d1 + 0.01, h + 0.08)],
            "green_dark", shade=1.1)
    g.beam((-0.2, d1 + 0.06, h - 0.02), (0.2, d1 + 0.06, h - 0.02), 0.04, 0.04, "metal")
    for x in (-w0 - 0.03, w0 + 0.03):
        g.wheel((x, d0 - 0.06, 0.09), 0.09, 0.03, 10, "black", axis="x")
    g.face([(-0.12, -d1 - 0.006, 0.55), (0.12, -d1 - 0.006, 0.55), (0.12, -d1 - 0.006, 0.72), (-0.12, -d1 - 0.006, 0.72)], "white", (0, -1, 0))
    g.ground_shadow(0, 0, 0.45, 0.48)
    return g


def p_bollard():
    g = G()
    g.cyl(0, 0, 0, 0.75, 0.08, 7, "black")
    g.sphere((0, 0, 0.78), 0.09, 7, 3, "black")
    g.cyl(0, 0, 0.55, 0.6, 0.085, 7, "yellow")
    g.ground_shadow(0, 0, 0.18, 0.18)
    return g


def lantern(g, c, s=1.0):
    x, y, z = c
    g.cyl(x, y, z - 0.06 * s, z, 0.04 * s, 6, "metal")
    g.prism([(x - 0.12 * s, y - 0.12 * s, z - 0.42 * s), (x + 0.12 * s, y - 0.12 * s, z - 0.42 * s),
             (x + 0.12 * s, y + 0.12 * s, z - 0.42 * s), (x - 0.12 * s, y + 0.12 * s, z - 0.42 * s)],
            [(x - 0.17 * s, y - 0.17 * s, z - 0.06 * s), (x + 0.17 * s, y - 0.17 * s, z - 0.06 * s),
             (x + 0.17 * s, y + 0.17 * s, z - 0.06 * s), (x - 0.17 * s, y + 0.17 * s, z - 0.06 * s)], "lamp", zr=(0, 1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.beam((x + sx * 0.12 * s, y + sy * 0.12 * s, z - 0.42 * s), (x + sx * 0.17 * s, y + sy * 0.17 * s, z - 0.06 * s), 0.025 * s, 0.025 * s, "metal")
    g.prism([(x - 0.21 * s, y - 0.21 * s, z), (x + 0.21 * s, y - 0.21 * s, z), (x + 0.21 * s, y + 0.21 * s, z), (x - 0.21 * s, y + 0.21 * s, z)],
            [(x, y, z + 0.2 * s)] * 4, "metal", caps=False)
    g.face([(x - 0.21 * s, y - 0.21 * s, z), (x + 0.21 * s, y - 0.21 * s, z), (x + 0.21 * s, y + 0.21 * s, z), (x - 0.21 * s, y + 0.21 * s, z)], "metal", (0, 0, -1))
    g.cyl(x, y, z - 0.5 * s, z - 0.42 * s, 0.03 * s, 5, "metal", r1=0.08 * s)


def p_lamp_street():
    g = G()
    g.cyl(0, 0, 0, 0.5, 0.16, 8, "black", r1=0.11)
    g.cyl(0, 0, 0.5, 4.8, 0.07, 8, "black", r1=0.055)
    g.sphere((0, 0, 4.85), 0.08, 6, 3, "black")
    pts = [(0, 0, 4.6), (0, -0.3, 4.85), (0, -0.7, 4.9), (0, -0.95, 4.8)]
    g.polyline(pts, 0.05, "black")
    g.beam((0, 0, 4.2), (0, -0.45, 4.8), 0.03, 0.03, "black")
    lantern(g, (0, -0.95, 4.75), 1.0)
    g.ground_shadow(0, 0, 0.35, 0.35)
    return g


def p_lamp_wall():
    g = G()
    g.box(-0.08, 0.08, -0.04, 0, -0.3, 0.1, "black", skip=("back",))
    g.polyline([(0, -0.02, 0), (0, -0.25, 0.08), (0, -0.45, 0.05)], 0.035, "black")
    lantern(g, (0, -0.45, 0.0), 0.75)
    return g


def _cable(g, points, width):
    """Square cable in one vertical plane. Adjacent lengths share a mitred ring."""
    path = list(map(Vector, points))
    directions = [(q-p).normalized() for p, q in zip(path, path[1:])]
    side = directions[0].cross(Vector((0, 0, 1))).normalized() * (width/2)
    previous = None
    for i, p in enumerate(path):
        a, b = directions[max(0, i-1)], directions[min(i, len(directions)-1)]
        tangent = (a+b).normalized()
        # Keep the same thickness through each bend and close the two
        # ends only. The original per-segment boxes met at an open seam.
        normal = tangent.cross(side)/tangent.dot(a)
        ring = [tuple(p+side*x+normal*y) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if previous is None:
            g.face(ring, "wire", -a)
        else:
            g.prism(previous, ring, "wire", caps=False)
        previous = ring
    g.face(previous, "wire", directions[-1])


def p_wire_span(L, n=3, dz=0.0, seed=0):
    g = G()
    r = random.Random(hsh("wire", L, seed))
    for i in range(n):
        y0, y1 = r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4)
        z0 = r.uniform(-0.3, 0.3)
        z1 = z0 + dz + r.uniform(-0.3, 0.3)
        sag = r.uniform(0.35, 1.1)
        pts = []
        for k in range(13):
            t = k / 12
            pts.append((L * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t - sag * 4 * t * (1 - t)))
        _cable(g, pts, 0.03)
    if seed % 2 == 0:
        g.box(L * 0.38 - 0.1, L * 0.38 + 0.1, -0.08, 0.08, -0.9, -0.6, "metal")
    return g


def p_wire_wall(L=8.0):
    # Cable bundle along a facade: three cables sagging between clips (catenaries), a junction box and a drop.
    g = G()
    r = random.Random(7)
    clips = [0.3, L * 0.28, L * 0.55, L * 0.8, L - 0.3]
    for i in range(3):
        y, z0 = -0.07 - 0.03 * i, -0.06 * i
        pts = []
        for a, b in zip(clips[:-1], clips[1:]):
            sag = r.uniform(0.08, 0.22) + 0.05 * i
            for k in range(6):
                t = k / 6
                pts.append((a + (b - a) * t, y, z0 - sag * 4 * t * (1 - t)))
        pts.append((clips[-1], y, z0))
        _cable(g, pts, 0.024)
    for x in clips:
        g.box(x - 0.03, x + 0.03, -0.14, 0, -0.17, 0.04, "metal", skip=("back",))
    jx = L * 0.68
    g.box(jx - 0.16, jx + 0.16, -0.13, 0, -0.62, -0.24, "metal_light", skip=("back",))
    g.polyline([(jx, -0.09, -0.62), (jx + 0.05, -0.09, -1.3), (jx + 0.05, -0.05, -2.4)], 0.022, "wire")
    return g


def p_bunting(L=10.0):
    g = G()
    pts = [(L * k / 12, 0, -0.6 * 4 * (k / 12) * (1 - k / 12)) for k in range(13)]
    g.polyline(pts, 0.015, "white")
    cols = ["red", "yellow", "turquoise", "flower_pink", "green", "orange", "blue"]
    n = int(L / 0.45)
    for i in range(n):
        t = (i + 0.5) / n
        x, z = L * t, -0.6 * 4 * t * (1 - t)
        tri = [(x - 0.15, 0, z), (x + 0.15, 0, z), (x, 0, z - 0.32)]
        g.face(tri, cols[i % len(cols)], (0, -1, 0), zr=(z - 0.32, z))
        g.face(tri, cols[i % len(cols)], (0, 1, 0), zr=(z - 0.32, z), shade=0.85)
    return g


def p_laundry_wall(L=3.0):
    g = G()
    for x in (0, L):
        g.box(x - 0.03, x + 0.03, -0.7, 0, -0.03, 0.03, "metal")
    laundry_line(g, (0, -0.65, 0), (L, -0.65, 0), 0.12, int(L * 2.3), seed=L)
    return g


def p_laundry_span(L):
    g = G()
    laundry_line(g, (0, 0, 0), (L, 0, 0), 0.9, int(L * 1.4), seed=L + 100)
    return g


def p_antenna():
    g = G()
    g.cyl(0, 0, 0, 2.2, 0.03, 5, "steel")
    for z, w in ((1.6, 0.9), (1.85, 0.7), (2.1, 0.5)):
        g.beam((-w / 2, 0, z), (w / 2, 0, z), 0.025, 0.025, "steel")
        for i in range(5):
            x = -w / 2 + w * i / 4
            g.beam((x, -0.25, z), (x, 0.25, z), 0.015, 0.015, "steel")
    return g


def p_water_tank():
    g = G()
    for x in (-0.45, 0.45):
        for y in (-0.3, 0.3):
            g.beam((x * 1.1, y * 1.2, 0), (x, y, 0.62), 0.05, 0.05, "metal")
    g.box(-0.55, 0.55, -0.4, 0.4, 0.58, 0.64, "metal")
    seg = 12
    ring = lambda x, r: [(x, -0.0 + r * math.cos(2 * math.pi * i / seg), 1.12 + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    g.prism(ring(-0.68, 0.46), ring(0.68, 0.46), "metal_light", caps=False, smooth_=True)
    for x, s in ((-0.68, -1), (0.68, 1)):
        g.prism(ring(x, 0.46), ring(x + s * 0.12, 0.3), "metal_light", caps=True, smooth_=True)
    for x in (-0.4, 0.0, 0.4):
        g.prism(ring(x - 0.03, 0.475), ring(x + 0.03, 0.475), "steel", caps=False, smooth_=True)
    g.cyl(0.2, 0, 1.55, 1.7, 0.1, 8, "steel")
    g.prism([(-0.75, 0.55, 0.6), (0.75, 0.55, 0.6), (0.75, 1.45, 1.25), (-0.75, 1.45, 1.25)],
            [(-0.75, 0.58, 0.56), (0.75, 0.58, 0.56), (0.75, 1.48, 1.21), (-0.75, 1.48, 1.21)], "screen")
    g.polyline([(0.68, 0.2, 0.95), (0.9, 0.2, 0.95), (0.9, 0.2, 0.0)], 0.04, "steel")
    g.ground_shadow(0, 0, 0.9, 0.6)
    return g


def leaf_card_lit(g, c, d, size, roll, k):
    # One canopy leaf card centred on c facing direction d; vertex colour k(p) gives the canopy gradient.
    d = Vector(d).normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    u = d.cross(up).normalized()
    v = u.cross(d).normalized()
    R = Matrix.Rotation(roll, 3, d)
    u, v = R @ u * size / 2, R @ v * size / 2
    c = Vector(c)
    pts = [tuple(c - u - v), tuple(c + u - v), tuple(c + u + v), tuple(c - u + v)]
    uv = [card_uv("tree", *f) for f in ((0, 0), (1, 0), (1, 1), (0, 1))]
    cols = [k(Vector(p)) for p in pts]
    g._push(pts, uv, cols, 0, False)
    g._push(pts[::-1], uv[::-1], [(a * 0.8, b * 0.8, e * 0.8, 1.0) for a, b, e, _ in cols[::-1]], 0, False)


def tree(g, seed, H=5.0, R=1.8, n=6, trunk=2.3, tr=0.14, cards=16, plane=False):
    # Painterly tree: tapered (twisted for the plane tree) trunk forking into limbs and twigs; each limb ends in
    # a leaf cluster = a dark soft volume (fills the gaps) wrapped in outward-facing leaf cards. Card vertex
    # colours: dark and cool inside / underneath, warm sun-lit on top. No faceted shells.
    rr = random.Random(seed)
    zc = trunk + (H - trunk) * 0.5
    ctr = Vector((0, 0, zc))
    lean = Vector((rr.uniform(-0.25, 0.25), rr.uniform(-0.25, 0.25), 0))
    base = Vector((0, 0, 0))
    top = Vector((0, 0, trunk)) + lean
    segs = 4 if plane else 2
    pts = [base.lerp(top, t / segs) + (Vector((rr.uniform(-0.15, 0.15), rr.uniform(-0.15, 0.15), 0)) if 0 < t < segs and plane else Vector()) for t in range(segs + 1)]
    for t in range(segs):
        r0, r1 = tr * (1 - 0.3 * t / segs) * (1.25 if t == 0 and plane else 1), tr * (1 - 0.3 * (t + 1) / segs)
        g.cyl(pts[t].x, pts[t].y, pts[t].z, pts[t + 1].z, r0, 7, "wood_mid", r1=r1, caps=False)
        g.xform(len(g.v) - 7 * 4, lambda v, a=pts[t], b=pts[t + 1], z0=pts[t].z, z1=pts[t + 1].z:
                v + (b - a) * ((v.z - z0) / max(z1 - z0, 1e-6)) - Vector((0, 0, (b - a).z * ((v.z - z0) / max(z1 - z0, 1e-6)))))
    clusters = []
    for i in range(n):
        a = i * 2 * math.pi / n + rr.uniform(-0.35, 0.35)
        rad = R * rr.uniform(0.45, 0.62)
        z = zc + rr.uniform(-0.25, 0.35) * (H - trunk) * 0.5
        clusters.append((Vector((rad * math.cos(a), rad * math.sin(a), z)) + lean, R * rr.uniform(0.5, 0.62)))
    clusters.append((Vector((0, 0, H - R * 0.55)) + lean, R * 0.6))
    if plane:
        clusters.append((Vector((rr.uniform(-0.3, 0.3), rr.uniform(-0.3, 0.3), zc)) + lean, R * 0.55))
    for c, rc in clusters:   # limbs + a twig fork into each cluster
        mid = top.lerp(c, 0.55) + Vector((0, 0, 0.25))
        w = tr * 0.55
        g.polyline([tuple(top), tuple(mid)], w, "wood_mid")
        g.beam(tuple(mid), tuple(c - (c - mid).normalized() * rc * 0.3), w * 0.6, w * 0.6, "wood_dark")
        side = (c - mid).cross(Vector((0, 0, 1))).normalized() * rc * 0.5
        g.beam(tuple(mid), tuple(c + side + Vector((0, 0, -0.1))), w * 0.4, w * 0.4, "wood_dark")
    zlo, zhi = min(c.z - rc for c, rc in clusters), max(c.z + rc for c, rc in clusters)

    def k(p):
        t = max(0.0, min(1.0, (p.z - zlo) / (zhi - zlo)))
        out = max(0.0, min(1.0, ((p - ctr) * Vector((1, 1, 0.6))).length / (R * 1.1)))
        v = 0.52 + 0.55 * t + 0.2 * out
        return (v * (1.0 + 0.12 * t), v * (1.0 + 0.04 * t), v * (0.95 - 0.12 * t), 1.0)
    for c, rc in clusters:
        for j in range(cards):
            th = rr.uniform(0, 2 * math.pi)
            zz = rr.uniform(-0.85, 1.0)
            d = Vector((math.cos(th) * math.sqrt(1 - zz * zz), math.sin(th) * math.sqrt(1 - zz * zz), zz))
            p = c + Vector((d.x, d.y, d.z * 0.8)) * rc * rr.uniform(0.3, 0.9)
            # normal roughly radial from the crown centre (so cards face the viewer from any side), small jitter
            rad = ((p - ctr) * Vector((1, 1, 2.2))).normalized()
            dd = (rad * 0.65 + d * 0.5 + Vector((rr.uniform(-0.2, 0.2), rr.uniform(-0.2, 0.2), rr.uniform(-0.15, 0.15)))).normalized()
            size = rc * rr.uniform(0.8, 1.2)
            roll = rr.uniform(0, math.pi)
            leaf_card_lit(g, p, dd, size, roll, k)
            if j % 2 == 0:   # crossed twin, tilted 40 degrees about the card's horizontal tangent
                t = dd.cross(Vector((0, 0, 1)))
                t = t.normalized() if t.length > 1e-4 else Vector((1, 0, 0))
                leaf_card_lit(g, p + dd * 0.05, Matrix.Rotation(math.radians(40 if j % 4 == 0 else -40), 3, t) @ dd, size * 0.85, roll + 0.7, k)
    g.ground_shadow(lean.x, lean.y, R * 1.05, R * 0.95, 0.03, 0.9)


def p_tree(kind="street"):
    g = G()
    if kind == "street":
        g.box(-0.6, 0.6, -0.6, 0.6, -0.1, 0.02, "stone_light", skip=("bottom",))
        g.face([(-0.5, -0.5, 0.025), (0.5, -0.5, 0.025), (0.5, 0.5, 0.025), (-0.5, 0.5, 0.025)], "wood_mid", (0, 0, 1))
        tree(g, 21, H=5.2, R=1.7, n=5, trunk=2.4, tr=0.13, cards=64)
    elif kind == "park":
        tree(g, 7, H=7.5, R=2.6, n=6, trunk=2.8, tr=0.2, cards=56)
    else:   # plane tree (çınar): thick twisted trunk, broad low dome
        tree(g, 3, H=10.0, R=4.2, n=7, trunk=3.2, tr=0.42, cards=44, plane=True)
    return g


def p_aframe(icon):
    g = G()
    h, w = 0.95, 0.6
    for s in (1, -1):
        a = (0, s * 0.02, h)
        b = (0, s * 0.32, 0)
        g.prism([(-w / 2, a[1], a[2]), (w / 2, a[1], a[2]), (w / 2, a[1] + s * 0.03, a[2]), (-w / 2, a[1] + s * 0.03, a[2])],
                [(-w / 2, b[1], b[2]), (w / 2, b[1], b[2]), (w / 2, b[1] + s * 0.03, b[2]), (-w / 2, b[1] + s * 0.03, b[2])], "wood_dark")
        c = Vector((0, s * 0.19, h * 0.55))
        up = Vector((0, s * 0.3, -h)).normalized() * -1
        g.sign(tuple(c), (-s, 0, 0), w * 0.86, w * 0.86 / 1.6, icon_rect(icon), up=tuple(up))
    g.xform(0, lambda v: v * 0.62)  # sidewalk scale: ~0.6 m tall
    g.ground_shadow(0, 0, 0.3, 0.35)
    return g


def p_simit_cart():
    g = G()
    L, W = 1.3, 0.7
    g.box(-L / 2, L / 2, -W / 2, W / 2, 0.55, 1.0, "red")
    g.box(-L / 2 - 0.02, L / 2 + 0.02, -W / 2 - 0.02, W / 2 + 0.02, 0.78, 0.84, "awn_white")
    g.box(-L / 2 + 0.05, L / 2 - 0.05, -W / 2 + 0.05, W / 2 - 0.05, 1.0, 1.32, "glass")
    g.box(-L / 2, L / 2, -W / 2, W / 2, 1.32, 1.36, "red")
    for i in range(3):
        for j in range(4):
            g.torus((-0.42 + i * 0.42, -0.1 + 0.05 * (j % 2), 1.4 + j * 0.06), 0.13, 0.04, 9, 4, "simit")
    for x in (-L / 2 + 0.05, L / 2 - 0.05):
        for y in (-W / 2 + 0.05, W / 2 - 0.05):
            g.beam((x, y, 1.36), (x, y, 2.05), 0.03, 0.03, "awn_white")
    n = 6
    for i in range(n):
        x0, x1 = -L / 2 - 0.12 + (L + 0.24) * i / n, -L / 2 - 0.12 + (L + 0.24) * (i + 1) / n
        c = "red" if i % 2 == 0 else "awn_white"
        for s in (1, -1):
            q = [(x0, 0, 2.3), (x1, 0, 2.3), (x1, s * (W / 2 + 0.15), 2.05), (x0, s * (W / 2 + 0.15), 2.05)]
            g.face(q, c, (0, s * 0.25, 0.35), zr=(1.8, 2.3))
            g.face(q, c, (0, -s * 0.25, -0.35), zr=(1.8, 2.3), shade=0.75)
            v = [(x0, s * (W / 2 + 0.15), 2.05), (x1, s * (W / 2 + 0.15), 2.05), ((x0 + x1) / 2, s * (W / 2 + 0.15), 1.9)]
            g.face(v, c, (0, s, 0), zr=(1.8, 2.3))
            g.face(v, c, (0, -s, 0), zr=(1.8, 2.3), shade=0.75)
    for s in (1, -1):
        g.wheel((0.15, s * (W / 2 + 0.06), 0.36), 0.33, 0.035, 12, "red", axis="y")
        for k in range(4):
            a = k * math.pi / 4
            g.beam((0.15 - 0.33 * math.cos(a), s * (W / 2 + 0.06), 0.36 - 0.33 * math.sin(a)),
                   (0.15 + 0.33 * math.cos(a), s * (W / 2 + 0.06), 0.36 + 0.33 * math.sin(a)), 0.02, 0.02, "awn_white")
    g.beam((0.15, -W / 2 - 0.06, 0.36), (0.15, W / 2 + 0.06, 0.36), 0.04, 0.04, "metal")
    g.beam((-L / 2 + 0.1, 0, 0.55), (-L / 2 + 0.1, 0, 0.0), 0.05, 0.05, "metal")
    for s in (1, -1):
        g.beam((L / 2, s * 0.25, 0.85), (L / 2 + 0.45, s * 0.25, 0.95), 0.04, 0.04, "wood_mid")
    g.ground_shadow(0, 0, 0.95, 0.6)
    return g


def p_crate(fruit):
    g = G()
    crate(g, (0, 0, 0), 0, fruit)
    return g


def p_crate_stand():
    g = G()
    g.box(-0.95, 0.95, -0.35, 0.35, 0, 0.35, "wood_light")
    for i, f in enumerate(("orange", "red", "green")):
        crate(g, (-0.62 + i * 0.62, 0, 0), 0, f, z=0.35)
    g.prism([(-0.95, 0.15, 0.6), (0.95, 0.15, 0.6), (0.95, 0.4, 0.6), (-0.95, 0.4, 0.6)],
            [(-0.95, 0.15, 1.0), (0.95, 0.15, 1.0), (0.95, 0.4, 0.75), (-0.95, 0.4, 0.75)], "wood_light")
    for i, f in enumerate(("yellow", "flower_red", "plant")):
        for j in range(3):
            g.sphere((-0.6 + i * 0.6 + (j - 1) * 0.17, 0.27, 0.92 - 0.0 * j), 0.08, 6, 3, f)
    g.ground_shadow(0, 0, 1.15, 0.5)
    return g


def p_bucket():
    g = G()
    bucket(g, (0, 0, 0))
    return g


def p_stool():
    g = G()
    stool(g, (0, 0, 0))
    return g


def p_tea_table():
    g = G()
    tea_table(g, (0, 0, 0))
    return g


def p_barber_pole():
    g = G()
    barber_pole(g, F0, 0, 0)
    return g


def p_sign(icon):
    g = G()
    hang_sign(g, F0, 0, 0, icon)
    return g


def p_fascia(word):
    g = G()
    g.box(-2.15, 2.15, -0.09, 0, 0, 0.56, "wood_dark", skip=("back",))
    g.sign((0, -0.091, 0.28), (1, 0, 0), 4.0, 4.0 / 10.67, word_rect(word))
    return g


def p_awning(w, c1):
    g = G()
    g.box(0, w, -0.12, 0, 0.02, 0.18, "metal_light", skip=("back",))
    awning(g, F0, 0, w, 0.0, 1.1, c1, "awn_white")
    return g


def p_road(tile, size=8.0):
    g = G()
    g.tile_plane(0, size, 0, size, 0, tile)
    return g


def p_sidewalk(L=6.0, d=1.8):
    # Pavers at z = 0 (= building ground); bevelled warm-stone kerb blocks (~1 m) whose faces run to -1.2 so
    # level segments can terrace down a slope.
    g = G()
    start = len(g.v)
    g.tile_plane(0, L, -d + 0.24, 0, 0, "paver")
    for i in range(start, len(g.col)):
        if g.v[i][1] > -0.01:           # contact darkening along the building base
            g.col[i] = (0.74, 0.72, 0.7, 1.0)
    nb = max(1, round(L / 1.0))
    prof = [(-d, -1.2), (-d, -0.06), (-d + 0.025, -0.014), (-d + 0.07, 0.008), (-d + 0.24, 0.008), (-d + 0.24, -1.2)]
    for i in range(nb):
        x0, x1 = L * i / nb + 0.006, L * (i + 1) / nb - 0.006
        sh = (1.0, 0.94, 1.04, 0.97)[i % 4]
        g.prism([(x0, y, z) for y, z in prof], [(x1, y, z) for y, z in prof], "stone", zr=(-0.7, 0.05), shade=sh)
    for x, n in ((0, (-1, 0, 0)), (L, (1, 0, 0))):
        g.face([(x, -d + 0.24, -1.2), (x, 0, -1.2), (x, 0, 0), (x, -d + 0.24, 0)], "stone", n, zr=(-1.2, 0.05))
    return g


def p_parapet(L=6.0):
    # Lookout wall on the building line (y = 0 .. 0.35), stone with a light coping; runs down to -1.2 for terraces.
    g = G()
    g.box(0, L, 0, 0.35, -1.2, 0.95, "stone", skip=("bottom",))
    g.box(-0.02, L + 0.02, -0.05, 0.4, 0.95, 1.07, "stone_light", skip=("bottom",))
    for x in (0.0, L):
        g.box(x - 0.18, x + 0.18, -0.08, 0.43, 0.0, 1.25, "stone_light", skip=("bottom",))
    return g


def p_dress_floor(W, var, xs=None):
    # Snap-on dressing for one upper floor (origin = lot origin, z = floor level). Window slots = xs (WX by
    # default, WXC for the *_alt_* modules). Big AC units / dishes go on the piers between windows; sills get
    # planters, pots, ivy or closed shutters; hanging baskets, wall cables and a downpipe run add clutter.
    g = G()
    r = random.Random(hsh("dress", W, var, tuple(xs or ())))
    xs = xs or WX[W]
    ac, ivy, box, pa, dish, hang = p_ac(), p_ivy(), p_pot("box"), p_pot("a"), p_dish(), p_pot_hanging()
    T = lambda x, y, z, k=1.0: (lambda v: v * k + Vector((x, y, z)))
    piers = [(xs[i] + xs[i + 1]) / 2 for i in range(len(xs) - 1)]
    gap = min([xs[i + 1] - xs[i] for i in range(len(xs) - 1)] or [9])
    k_ac = 1.3 if gap > 2.4 else 0.95
    for p in piers:
        q = r.random()
        if q < 0.7:
            g.merge(ac, T(p, 0, r.choice([0.25, 1.15]), k_ac))
        elif q < 0.9:
            g.merge(dish, T(p, 0, 2.0, 1.5 if gap > 2.4 else 1.1))
    if not piers:
        g.merge(ac, T(xs[0] + 0.25, 0, 0.08, 1.05))
    for i, a in enumerate(xs):
        k = r.random()
        if k < 0.25:
            g.merge(box, T(a, 0, 0.85))
        elif k < 0.4:
            g.merge(pa, T(a + 0.3, -0.08, 0.85))
        elif k < 0.58:
            g.merge(ivy, T(a, 0, 0.75))
        elif k < 0.75:
            sw = r.choice(["shutter_green", "shutter_wood", "shutter_blue"])
            hw = 0.6 if xs is WX[W] else 0.46
            for b0, b1 in ((a - hw, a - 0.01), (a + 0.01, a + hw)):
                g.box(b0, b1, -0.09, -0.04, 0.83, 2.47, sw)
        if r.random() < 0.3:
            g.merge(hang, T(a + (0.85 if a < W / 2 else -0.85), 0, 2.35))
    if r.random() < 0.6:
        g.merge(p_wire_wall(8.0), lambda v: Vector((v.x * W / 8, v.y, v.z - 0.1)))
    if r.random() < 0.4:
        x = 0.14 if r.random() < 0.5 else W - 0.14
        g.cyl(x, -0.1, 0, FH, 0.055, 6, "steel")
        g.box(x - 0.07, x + 0.07, -0.12, 0, 1.6, 1.65, "metal", skip=("back",))
    return g


def p_dress_ground(W, var):
    # Residential ground-floor dressing (matches GROUND_LAYOUT): meter, pots by the door, crate, wall lamp,
    # an AC over a window, a downpipe shoe and a wire run under the first band.
    g = G()
    r = random.Random(hsh("dressg", W, var))
    T = lambda x, y, z: (lambda v: v + Vector((x, y, z)))
    door = [a for k, a in GROUND_LAYOUT[W] if k == "door"][0]
    wins = [a for k, a in GROUND_LAYOUT[W] if k == "win"]
    g.merge(p_pot("b"), T(door + 0.95, -0.35, 0))
    if r.random() < 0.7:
        g.merge(p_pot("a"), T(door - 0.9, -0.3, 0))
    if r.random() < 0.5:
        g.merge(p_crate(r.choice(["orange", "green", "red"])), T(door + 1.55, -0.45, 0))
    if r.random() < 0.6:
        g.merge(p_meter(), T((door - 0.9) if door > 1.2 else door + 0.9, 0, 1.05))
    g.merge(p_lamp_wall(), T(door + 0.75, 0, 2.95))
    if wins and r.random() < 0.6:
        g.merge(p_ac(), T(wins[-1], 0, 2.75))
    g.merge(p_wire_wall(8.0), lambda v: Vector((v.x * W / 8, v.y, v.z + 3.35)))
    x = W - 0.14
    g.cyl(x, -0.1, 0.2, GF, 0.055, 6, "steel")
    g.beam((x, -0.1, 0.22), (x, -0.32, 0.05), 0.11, 0.11, "steel")
    return g
