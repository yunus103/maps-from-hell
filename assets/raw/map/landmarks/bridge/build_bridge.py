# Galata Köprüsü + Karaköy İskelesi, signature landmarks (group "bridge"), built from scratch:
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python-exit-code 1 \
#       -P assets/raw/map/landmarks/bridge/build_bridge.py
# Writes bridge.blend (LM_VIS, LM_COL) + patch.json next to this file. Atlas slot 5 comes from make_atlas.py.
#
# The bridge runs from the Karaköy abutment BR0 along BR_D (layout_karakoy): drivable to the U-turn at s = 178, then
# scenery to s = 440 (closed for tram works). Everything is placed in the bridge frame (s along, l across with the
# east side positive, z up). The drivable deck (road, sidewalks) stays the base map's; this file adds:
#   edge     the deck edge the base map leaves open (its land slopes down from the sidewalk edge and is back-face
#            culled from the deck, so the sea showed under the railing): a stone coping from inside the sidewalk
#            edge to past the railing, the deck fascia under it, the pale blue lattice balustrade with domed posts,
#            the tall swan-neck lamps.
#   lower    the lower level: the waterside promenade (white pipe railing), the fish restaurants with their name
#            boards on the deck fascia, glazing, columns, lanterns, awnings, tables; the closed level and the
#            substructure near Karaköy.
#   anglers  the row of anglers along both railings: rods leaning out over the water, lines to the sea, stools,
#            buckets, bait boxes, spare rods propped on the rail.
#   towers   the four control houses of the bascule span (big round arch towards the span, the Turkish flag panel,
#            zig-zag stairs, the control cab, horns, flagpoles) on their water-level platforms; the leaf girders.
#   tram     the T1 median: track beds, rails, gunmetal catenary portals and wires, the black ornamental fence.
#   deck     the scenery deck beyond the U-turn (carriageways, sidewalks, median), the closure (jersey barriers
#            round the tip, the "EMİNÖNÜ YOLU KAPALI" sign) and the tram works.
#   iskele   Karaköy İskelesi (Şehir Hatları): the pier, the terminal, the "KARAKÖY" lettering, a docked vapur.
import json
import math
import os
import random
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "map", "karakoy"))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import lm_lib  # noqa: E402
from lm_lib import G, Col  # noqa: E402
import layout_karakoy as K  # noqa: E402  (pure data)

GROUP = "bridge"
SLOT = 5
RECTS = {   # make_atlas.py
    "lattice": (4, 4, 248, 80), "fence": (260, 4, 120, 80), "flag": (388, 4, 120, 80),
    **{f"board{k}": (4, 92 + 48 * k, 504, 44) for k in range(6)},
    "iskele": (4, 432, 248, 32), "sq_sh": (260, 432, 32, 32), "sq_ibb": (300, 432, 32, 32), "metro": (340, 432, 32, 32),
    "funnel": (380, 432, 32, 32), "gull": (420, 432, 48, 24),
    "ibb_strip": (4, 472, 240, 24), "bars": (252, 472, 96, 36), "louvre": (356, 472, 36, 36),
    "buoy": (400, 472, 32, 32), "vname": (436, 472, 72, 16),
}
NBOARD = 6
BOARD_AWN = ["red", "blue", "oxblood", "green_dark", "red", "oxblood"]     # awning colour per board
BOARD_CHAIR = ["red", "fabric_blue", "red", "fabric_blue", "green", "red"]

BR0, BD, BP = K.BR0, K.BR_D, K.BR_P
LS = K.BR_LEN            # 178: the U-turn centre
WATER = -1.2
F = -1.05                # lower promenade floor
S0 = 20.0                # where the bridge edge leaves the Karaköy quay's fillet
S_END = 440.0            # the scenery deck's end (the old Eminönü works ran to here too)
L_COP0, L_COP1 = 15.95, 16.66      # coping across (inside the sidewalk edge 16.06 -> past the railing)
L_FAS = 16.62            # deck fascia / restaurant facades
L_PROM = 19.6            # lower promenade outer edge
L_BAL = 16.30            # balustrade centre line (the base map's kit railing stands at 16.28)
TOWERS = ((149.0, 159.0, 1), (205.0, 215.0, -1))   # (s0, s1, +1 = the arch faces +s)
SPAN = (159.0, 205.0)    # bascule span between the tower pairs
REST_NEAR = (54.0, 149.0)
REST_FAR = (215.0, 431.0)
PROM_NEAR = (54.0, 149.0)
STOP = (24.0, 58.0)      # the T1 Karaköy stop: east platform on the median at the bridge foot
UNIT = Vector((BD[0], BD[1])).normalized()
UX = (UNIT.x, UNIT.y)
NX = (-UX[1], UX[0])     # = BP (east)
SCN_ROAD, SCN_WALK = 2.95, 3.09    # the scenery deck (under the base map's U-turn tip, which is at 3.0 / 3.15)

rng = random.Random(1453)


# ---------------------------------------------------------------- frame
def P(s, l, z):
    return (BR0[0] + BD[0] * s + BP[0] * l, BR0[1] + BD[1] * s + BP[1] * l, z)


def nv(a, b, c=0.0):
    """Direction (along s, along l, z) -> world."""
    return (BD[0] * a + BP[0] * b, BD[1] * a + BP[1] * b, c)


def sl(x, y):
    x, y = x - BR0[0], y - BR0[1]
    return x * BD[0] + y * BD[1], x * BP[0] + y * BP[1]


def load_profile():
    d = json.load(open(lm_lib.CITY_JSON, encoding="utf-8"))
    pts = {}
    for e in d["edges"]:
        if e.get("name") != "Galata Köprüsü":
            continue
        for p in e["pts"]:
            s, l = sl(p[0], -p[2])
            if l < -3.0 and 0 <= s <= LS + 1:
                pts[round(s, 2)] = p[1]
    return sorted(pts.items())


PROFILE = load_profile()


def road_z(s):
    if s <= PROFILE[0][0]:
        return PROFILE[0][1]
    for (s0, z0), (s1, z1) in zip(PROFILE, PROFILE[1:]):
        if s <= s1:
            return z0 + (z1 - z0) * (s - s0) / max(1e-6, s1 - s0)
    return PROFILE[-1][1]


def D(s):
    """Top of the outer sidewalk (= the deck edge) at s; the scenery deck beyond the U-turn sits at the tip's 3.15."""
    return road_z(min(s, LS)) + 0.15


def segs(a, b, step):
    n = max(1, int(math.ceil((b - a) / step - 1e-6)))
    return [(a + (b - a) * i / n, a + (b - a) * (i + 1) / n) for i in range(n)]


# ---------------------------------------------------------------- geometry helpers (bridge frame)
def quad(g, a, b, c, d, sw, nrm, zr=None, shade=1.0):
    g.face([a, b, c, d], sw, nrm, zr, shade)


def sbox(g, s0, s1, l0, l1, z0, z1, sw, shade=1.0, zr=None, skip="u"):
    """Box in the bridge frame; z0 / z1 numbers or (at s0, at s1) pairs (follows the deck's grade).
    Faces: t top, u under, a (s0 end), z (s1 end), i (l0 side), o (l1 side)."""
    z00, z01 = z0 if isinstance(z0, tuple) else (z0, z0)
    z10, z11 = z1 if isinstance(z1, tuple) else (z1, z1)
    b = [P(s0, l0, z00), P(s1, l0, z01), P(s1, l1, z01), P(s0, l1, z00)]
    t = [P(s0, l0, z10), P(s1, l0, z11), P(s1, l1, z11), P(s0, l1, z10)]
    zr = zr or (min(z00, z01), max(z10, z11))
    sg = 1 if l1 > l0 else -1
    F_ = {"t": (t, nv(0, 0, 1)), "u": (b, nv(0, 0, -1)), "a": ([b[0], b[3], t[3], t[0]], nv(-1, 0)),
          "z": ([b[1], b[2], t[2], t[1]], nv(1, 0)), "i": ([b[0], b[1], t[1], t[0]], nv(0, -sg)),
          "o": ([b[3], b[2], t[2], t[3]], nv(0, sg))}
    for k, (pts, n) in F_.items():
        if k not in skip:
            g.face(pts, sw, n, zr, shade)


def bar(g, a, b, w, d, sw, shade=1.0, zr=None, sides=4):
    """Square-section bar a -> b without end caps (sides=2: just the two faces towards +/- the horizontal normal)."""
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    ref = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    u = ax.cross(ref).normalized()
    v = ax.cross(u).normalized()
    cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ra = [a + u * x * w / 2 + v * y * d / 2 for x, y in cs]
    rb = [b + u * x * w / 2 + v * y * d / 2 for x, y in cs]
    zr = zr or (min(a.z, b.z) - 0.01, max(a.z, b.z) + 0.01)
    c = (a + b) / 2
    for i in range(4):
        if sides == 2 and i % 2 == 0:
            continue
        j = (i + 1) % 4
        pts = [ra[i], ra[j], rb[j], rb[i]]
        fc = sum(pts, Vector()) / 4
        g.face([tuple(p) for p in pts], sw, tuple(fc - c), zr, shade)


def ribbon(g, a, b, w, sw, shade=1.0):
    """Two crossed thin quads along a -> b (wires, fishing lines): 4 triangles, readable from any side."""
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    for ref in (Vector((0, 0, 1)), Vector((1, 0, 0)) if abs(ax.x) < 0.9 else Vector((0, 1, 0))):
        u = ax.cross(ref)
        if u.length < 1e-6:
            continue
        u = u.normalized() * w / 2
        pts = [a - u, b - u, b + u, a + u]
        n = u.cross(ax)
        g.face([tuple(p) for p in pts], sw, tuple(n), (min(a.z, b.z), max(a.z, b.z) + 0.01), shade)


def cyl(g, x, y, z0, z1, r, seg, sw, r1=None, top=True, shade=1.0, zr=None):
    r1 = r if r1 is None else r1
    ring0 = [(x + r * math.cos(2 * math.pi * i / seg), y + r * math.sin(2 * math.pi * i / seg), z0) for i in range(seg)]
    ring1 = [(x + r1 * math.cos(2 * math.pi * i / seg), y + r1 * math.sin(2 * math.pi * i / seg), z1) for i in range(seg)]
    zr = zr or (z0, z1)
    for i in range(seg):
        j = (i + 1) % seg
        a = 2 * math.pi * (i + 0.5) / seg
        g.face([ring0[i], ring0[j], ring1[j], ring1[i]], sw, (math.cos(a), math.sin(a), (r - r1) / max(1e-3, z1 - z0)),
               zr, shade)
    if top and r1 > 1e-4:
        g.face(ring1, sw, (0, 0, 1), zr, shade)


def lm2(g, pts, rect, shade=1.0, two_sided=False):
    """Atlas quad (bl, br, tr, tl); two_sided adds a back face 1.2 cm behind it, readable from behind (to_mesh
    merges coincident vertices, so a reversed copy in place would be dropped as a duplicate face)."""
    pts = [Vector(p) for p in pts]
    lm_lib.lm_quad(g, [tuple(p) for p in pts], SLOT, rect, shade, False)
    if two_sided:
        n = (pts[1] - pts[0]).cross(pts[3] - pts[0]).normalized() * 0.012
        b = [tuple(p - n) for p in (pts[1], pts[0], pts[3], pts[2])]
        lm_lib.lm_quad(g, b, SLOT, rect, shade * 0.92, False)


def lmq(g, pts, name, shade=1.0, two_sided=False):
    lm2(g, pts, RECTS[name], shade, two_sided)


def facing(g, c, n, w, h, name, shade=1.0, two_sided=False):
    """Atlas quad centred on c, facing the horizontal direction n (upright, readable from the n side)."""
    n = Vector((n[0], n[1], 0.0)).normalized()
    r = Vector((-n.y, n.x, 0.0)) * (w / 2)
    c = Vector(c)
    up = Vector((0, 0, h / 2))
    lm2(g, [tuple(c - r - up), tuple(c + r - up), tuple(c + r + up), tuple(c - r + up)], RECTS[name], shade, two_sided)


def wall_quad(g, s0, s1, l, z0, z1, sd, sw, shade=1.0, zr=None):
    """Vertical face on the line l (z0 / z1 numbers or (at s0, at s1) pairs) facing sd (+1 = +l)."""
    z00, z01 = z0 if isinstance(z0, tuple) else (z0, z0)
    z10, z11 = z1 if isinstance(z1, tuple) else (z1, z1)
    g.face([P(s0, l, z00), P(s1, l, z01), P(s1, l, z11), P(s0, l, z10)], sw, nv(0, sd), zr, shade)


def tile_quad(g, pts, tile, fu=1.0, fv=1.0, shade=1.0):
    """Quad (bl, br, tr, tl, counter-clockwise from above) textured from one cell of a kit ground tile."""
    from kit_lib import tile_uv
    uvs = [tile_uv(tile, 0, 0), tile_uv(tile, fu, 0), tile_uv(tile, fu, fv), tile_uv(tile, 0, fv)]
    g._push([tuple(p) for p in pts], uvs, [g._col(p, shade) for p in pts], 0, False)


def pale(ao=True):
    """Builder tinted to the bridge's pale blue paint (on the 'white' / 'trim' swatches)."""
    return G(ao=ao, tint=(0.64, 0.78, 0.88))


# ---------------------------------------------------------------- edge: coping, fascia, balustrade, lamps
def leaf_bottom(s):
    """Underside of the bascule leaves: a shallow arch, ~3.4 m deep at the piers, 1.5 m at the joint (ref 08)."""
    m, h = (SPAN[0] + SPAN[1]) / 2, (SPAN[1] - SPAN[0]) / 2
    return D(s) - 0.25 - (1.5 + 1.9 * ((s - m) / h) ** 2)


def in_tower(s, pad=0.0):
    return any(a - pad <= s <= b + pad for a, b, _ in TOWERS)


def edge(col):
    g, gb = G(ao=True), pale()
    for sd in (-1, 1):
        L = lambda a: sd * a
        for s0, s1 in (segs(S0, SPAN[0], 4.0) + segs(SPAN[0], SPAN[1], 2.3) + segs(SPAN[1], S_END, 4.0)):
            z0, z1 = D(s0), D(s1)
            top = (z0 + 0.012, z1 + 0.012)
            # coping: closes everything from inside the sidewalk edge to past the railing line
            a, b = (L(L_COP0), L(L_COP1)) if sd > 0 else (L(L_COP1), L(L_COP0))
            g.face([P(s0, L(L_COP0), top[0]), P(s1, L(L_COP0), top[1]), P(s1, L(L_COP1), top[1]),
                    P(s0, L(L_COP1), top[0])], "stone_light", (0, 0, 1), (z0 - 0.3, z0 + 0.05), 1.0)
            wall_quad(g, s0, s1, L(L_COP1), (z0 - 0.26, z1 - 0.26), top, sd, "stone_light", 0.95,
                      (z0 - 0.4, z0 + 0.1))
            if s0 >= LS - 0.01:          # the scenery sidewalk is lower than the coping: close the step
                wall_quad(g, s0, s1, L(L_COP0), SCN_WALK, top, -sd, "stone_light", 0.9)
            # deck fascia (pale blue steel) down to the lower level / the girder bottom
            if in_tower((s0 + s1) / 2):
                continue
            span = SPAN[0] <= (s0 + s1) / 2 <= SPAN[1]
            zb = (leaf_bottom(s0), leaf_bottom(s1)) if span else (z0 - 0.86, z1 - 0.86)
            wall_quad(gb, s0, s1, L(L_FAS), zb, (z0 - 0.25, z1 - 0.25), sd, "white", 0.93 if span else 1.0,
                      (z0 - 2.0, z0))
            if span and sd > 0:   # the leaves' soffit, across the deck (the base map's land there is cleared)
                g.face([P(s0, -L_FAS, zb[0]), P(s1, -L_FAS, zb[1]), P(s1, L_FAS, zb[1]), P(s0, L_FAS, zb[0])], "metal",
                       (0, 0, -1), (WATER, z0), 0.55)
        balustrade(g, gb, sd, col)
    return g, gb


def balustrade(g, gb, sd, col):
    """Posts (wide pilasters, cap slab, dome knob) every 2.45 m near / 4.9 m far, a flat top rail, a low plinth and
    the honeycomb lattice between; every 12th / 6th post carries a swan-neck lamp."""
    L = lambda a: sd * a
    li, lo = L(L_BAL - 0.17), L(L_BAL + 0.17)
    posts = []
    s = S0
    k = 0
    while s < S_END - 0.5:
        far = s >= REST_FAR[0] - 1
        posts.append((s, far, k))
        s += 4.9 if far else 2.45
        k += 1
    posts.append((S_END - 0.3, True, k))
    # plinth and top rail in ~10 m runs (the posts hide the joints), lattice panels between every pair of posts
    runs = [p for i, p in enumerate(posts) if i % (2 if p[1] else 4) == 0 or i == len(posts) - 1]
    for (sa, fa, _), (sb, _, _) in zip(runs, runs[1:]):
        za, zb = D(sa), D(sb)
        sbox(gb, sa, sb, L(L_BAL - 0.2), L(L_BAL + 0.2), (za, zb), (za + 0.16, zb + 0.16), "white", 0.9,
             (za - 0.1, za + 1.3), skip="uaz" + ("" if not fa else "t"))
        sbox(gb, sa, sb, L(L_BAL - 0.16), L(L_BAL + 0.16), (za + 1.0, zb + 1.0), (za + 1.19, zb + 1.19), "white",
             1.0, (za - 0.1, za + 1.3), skip="uaz")
    for (sa, fa, ka), (sb, fb, kb) in zip(posts, posts[1:]):
        n = max(1, round((sb - sa) / 2.45))
        for i in range(n):
            p0, p1 = sa + (sb - sa) * i / n, sa + (sb - sa) * (i + 1) / n
            q0, q1 = D(p0), D(p1)
            if sd > 0:   # front = outward, (bl, br, tr, tl) seen from outside
                pts = [P(p0, L(L_BAL), q0 + 0.16), P(p1, L(L_BAL), q1 + 0.16), P(p1, L(L_BAL), q1 + 1.0),
                       P(p0, L(L_BAL), q0 + 1.0)]
            else:
                pts = [P(p1, L(L_BAL), q1 + 0.16), P(p0, L(L_BAL), q0 + 0.16), P(p0, L(L_BAL), q0 + 1.0),
                       P(p1, L(L_BAL), q1 + 1.0)]
            lmq(gb, pts, "lattice", 1.0, two_sided=True)
    for s, far, k in posts:
        z = D(s)
        hw = 0.24 if not far else 0.2
        sbox(gb, s - hw, s + hw, L(L_BAL - 0.19), L(L_BAL + 0.19), z, z + 1.22, "white", 1.0, (z - 0.1, z + 1.3),
             skip="u")
        if not far:
            sbox(gb, s - hw - 0.05, s + hw + 0.05, L(L_BAL - 0.24), L(L_BAL + 0.24), z + 1.22, z + 1.28, "white",
                 1.05, (z - 0.1, z + 1.3), skip="u")
            # dome cap: a 6-sided dome on the cap slab
            c = P(s, L(L_BAL), 0)
            rings = [(0.21, z + 1.28), (0.12, z + 1.44)]
            for (ra, za), (rb, zb_) in zip(rings, rings[1:]):
                for i in range(6):
                    j = (i + 1) % 6
                    ca, sa_ = math.cos(2 * math.pi * i / 6), math.sin(2 * math.pi * i / 6)
                    cb, sb_ = math.cos(2 * math.pi * j / 6), math.sin(2 * math.pi * j / 6)
                    gb.face([(c[0] + ra * ca, c[1] + ra * sa_, za), (c[0] + ra * cb, c[1] + ra * sb_, za),
                             (c[0] + rb * cb, c[1] + rb * sb_, zb_), (c[0] + rb * ca, c[1] + rb * sa_, zb_)], "white",
                            (math.cos(2 * math.pi * (i + .5) / 6), math.sin(2 * math.pi * (i + .5) / 6), 0.8),
                            (z, z + 1.5), 1.08)
            gb.face([(c[0] + 0.12 * math.cos(2 * math.pi * i / 6), c[1] + 0.12 * math.sin(2 * math.pi * i / 6), z + 1.44)
                     for i in range(6)], "white", (0, 0, 1), (z, z + 1.5), 1.12)
        if k % (6 if far else 12) == 5:
            lamp(g, s, sd, z)
    # collision: the whole railing line on the drivable deck (the kit railing there may be dropped)
    for s0, s1 in segs(S0, LS + 2.0, 6.0):
        c = P((s0 + s1) / 2, L(L_BAL), 0)
        col.box(c[:2], UX, (s1 - s0) / 2 + 0.05, 0.2, min(D(s0), D(s1)) - 0.6, max(D(s0), D(s1)) + 1.2)


def lamp(g, s, sd, z):
    """The bridge's tall swan-neck street lamp, standing in the balustrade line, its arm over the sidewalk."""
    L = lambda a: sd * a
    b = P(s, L(L_BAL), z)
    cyl(g, b[0], b[1], z + 1.0, z + 1.6, 0.17, 6, "steel", r1=0.12, top=False, shade=0.8)
    cyl(g, b[0], b[1], z + 1.6, z + 8.6, 0.11, 6, "steel", r1=0.075, top=False, shade=0.95, zr=(z, z + 9))
    pts = [P(s, L(L_BAL), z + 8.6), P(s, L(L_BAL - 0.35), z + 9.25), P(s, L(L_BAL - 1.0), z + 9.5),
           P(s, L(L_BAL - 1.9), z + 9.35)]
    for a, b_ in zip(pts, pts[1:]):
        bar(g, a, b_, 0.11, 0.11, "steel", 0.95, (z, z + 9.6))
    h = pts[-1]
    hd = P(s, L(L_BAL - 2.6), z + 9.15)
    bar(g, h, hd, 0.42, 0.18, "steel", 0.9, (z, z + 9.6))
    m = ((h[0] + hd[0]) / 2, (h[1] + hd[1]) / 2, (h[2] + hd[2]) / 2 - 0.1)
    u = Vector(hd) - Vector(h)
    u.z = 0
    u.normalize()
    w = Vector((-u.y, u.x, 0)) * 0.17
    u3 = u * 0.32
    c = Vector(m)
    g.face([tuple(c - u3 - w), tuple(c + u3 - w), tuple(c + u3 + w), tuple(c - u3 + w)], "lamp", (0, 0, -1), None,
           1.0)


# ---------------------------------------------------------------- lower level
def lower(col):
    g, gb = G(ao=True), pale()
    for sd in (-1, 1):
        L = lambda a: sd * a
        # Karaköy end: the solid substructure (no room for the lower level under the low deck): pier pilasters
        for s0, s1 in segs(S0, PROM_NEAR[0], 4.0):
            wall_quad(g, s0, s1, L(L_FAS), WATER - 0.15, (D(s0) - 0.86, D(s1) - 0.86), sd, "concrete", 0.85,
                      (WATER, 2.5))
        for s in range(int(S0) + 8, int(PROM_NEAR[0]) - 2, 10):
            z = D(s)
            sbox(g, s - 0.7, s + 0.7, L(L_FAS - 0.02), L(L_FAS + 0.4), WATER - 0.2, z - 0.3, "stone", 0.9,
                 (WATER, z), skip="u" + ("i" if sd > 0 else "o"))
        for lo, hi, far in ((PROM_NEAR[0], PROM_NEAR[1], False), (REST_FAR[0], REST_FAR[1], True)):
            promenade(g, gb, sd, lo, hi, far)
        # the closed part of the lower level near Karaköy: dark void behind columns, lanterns
        for s0, s1 in segs(PROM_NEAR[0], REST_NEAR[0], 6.0):
            wall_quad(g, s0, s1, L(L_FAS), F, (D(s0) - 0.86, D(s1) - 0.86), sd, "metal", 0.55, (F, 2.5))
            column(g, s0, sd, far=False)
        bays(g, gb, sd, REST_NEAR[0], REST_NEAR[1], 7.2, False, (0 if sd > 0 else 3))
        bays(g, gb, sd, REST_FAR[0], REST_FAR[1], 8.0, True, (2 if sd > 0 else 5))
        # the far end of the scenery deck: substructure again
        for s0, s1 in segs(REST_FAR[1], S_END, 5.0):
            wall_quad(g, s0, s1, L(L_FAS), WATER - 0.15, D(s0) - 0.86, sd, "concrete", 0.85, (WATER, 2.5))
    # the scenery deck's end face
    z = D(S_END)
    g.face([P(S_END, -L_COP1, WATER - 0.2), P(S_END, L_COP1, WATER - 0.2), P(S_END, L_COP1, z),
            P(S_END, -L_COP1, z)], "concrete", nv(1, 0), (WATER, z), 0.85)
    return g, gb


def column(g, s, sd, far):
    L = lambda a: sd * a
    z = D(s)
    sbox(g, s - 0.24, s + 0.24, L(L_FAS - 0.02), L(L_FAS + 0.3), F, z - 0.25, "stone_light", 0.95, (F, z),
         skip="u" + ("i" if sd > 0 else "o") + ("az" if far else ""))
    if not far:   # the globe lantern hanging under the fascia at each pilaster (ref 02)
        c = P(s, L(L_FAS + 0.42), 0)
        bar(g, P(s, L(L_FAS + 0.05), z - 0.88), P(s, L(L_FAS + 0.42), z - 0.88), 0.04, 0.04, "black", 1.0, sides=2)
        g.sphere((c[0], c[1], z - 1.08), 0.15, 6, 3, "lamp", smooth_=False)


def promenade(g, gb, sd, lo, hi, far):
    """The waterside walk of the lower level: slab, edge face, the white pipe railing."""
    L = lambda a: sd * a
    for s0, s1 in segs(lo, hi, 8.0):
        g.face([P(s0, L(L_FAS), F), P(s1, L(L_FAS), F), P(s1, L(L_PROM), F), P(s0, L(L_PROM), F)], "concrete",
               (0, 0, 1), (WATER, 1.0), 0.95)
        wall_quad(g, s0, s1, L(L_PROM), WATER - 0.3, F, sd, "stone", 0.8, (WATER - 1, F))
    for s_ in (lo, hi):
        g.face([P(s_, L(L_FAS), WATER - 0.3), P(s_, L(L_PROM), WATER - 0.3), P(s_, L(L_PROM), F),
                P(s_, L(L_FAS), F)], "stone", nv(-1 if s_ == lo else 1, 0), (WATER - 1, F), 0.8)
    # white pipe railing: posts + two rails
    step = 4.0 if far else 2.3
    n = max(1, int((hi - lo) / step))
    lr = L(L_PROM - 0.15)
    for i in range(n + 1):
        s = lo + (hi - lo) * i / n
        bar(gb, P(s, lr, F), P(s, lr, F + 1.05), 0.07, 0.07, "white", 1.05, (F, F + 1.1))
    for zz in (F + 0.55, F + 1.02):
        for s0, s1 in segs(lo, hi, 12.0):
            bar(gb, P(s0, lr, zz), P(s1, lr, zz), 0.055, 0.055, "white", 1.05, (F, F + 1.1), sides=4 if not far else 2)


def bays(g, gb, sd, lo, hi, w, far, b0):
    """Restaurant fronts: name boards on the deck fascia, glazing, columns, awnings, tables (near), lanterns."""
    L = lambda a: sd * a
    n = max(1, round((hi - lo) / w))
    w = (hi - lo) / n
    for k in range(n):
        s0, s1 = lo + k * w, lo + (k + 1) * w
        bi = (b0 + k) % NBOARD          # one board per frontage, never the same as its neighbour
        z0, z1 = D(s0), D(s1)
        zt = (z0 - 0.86, z1 - 0.86)
        column(g, s0, sd, far)
        if k == n - 1:
            column(g, s1, sd, far)
        # glazing (lit interior) with two mullions
        wall_quad(g, s0 + 0.24, s1 - 0.24, L(L_FAS), F, zt, sd, "glassLit" if (k + bi) % 3 else "glassLit2", 1.0,
                  (F, zt[0]))
        if not far:
            for f in (1 / 3, 2 / 3):
                sm = s0 + (s1 - s0) * f
                zm = D(sm) - 0.86
                wall_quad(gb, sm - 0.05, sm + 0.05, L(L_FAS + 0.02), F, zm, sd, "white", 1.0, (F, zm))
            wall_quad(gb, s0 + 0.24, s1 - 0.24, L(L_FAS + 0.02), F, F + 0.35, sd, "white", 0.85, (F, zt[0]))
        # name board on the fascia, centred on the bay (the rect's aspect sets its height)
        sm = (s0 + s1) / 2
        bw = min(w - 0.8, 6.4)
        rx, ry, rw, rh = RECTS[f"board{bi}"]
        bh = bw * rh / rw
        zb = D(sm)
        zc = zb - 0.55
        a_, b_ = sm - bw / 2, sm + bw / 2
        lb = L(L_FAS + 0.06)
        if sd > 0:   # seen from the east the s axis runs to the viewer's left
            pts = [P(b_, lb, zc - bh / 2), P(a_, lb, zc - bh / 2), P(a_, lb, zc + bh / 2), P(b_, lb, zc + bh / 2)]
        else:
            pts = [P(a_, lb, zc - bh / 2), P(b_, lb, zc - bh / 2), P(b_, lb, zc + bh / 2), P(a_, lb, zc + bh / 2)]
        lmq(g, pts, f"board{bi}", 1.15)
        if not far:   # the board's box edges
            sbox(g, a_, b_, L(L_FAS), L(L_FAS + 0.055), zc - bh / 2 - 0.01, zc + bh / 2 + 0.01, "metal", 0.8, None,
                 skip="u" + ("i" if sd > 0 else "o"))
        # awning
        awn = BOARD_AWN[bi]
        la, lb2 = L(L_FAS + 0.05), L(L_FAS + (1.5 if not far else 1.3))
        ha, hb = (zt[0] - 0.02, zt[1] - 0.02), (zt[0] - 0.42, zt[1] - 0.42)
        top = [P(s0 + 0.3, la, ha[0]), P(s1 - 0.3, la, ha[1]), P(s1 - 0.3, lb2, hb[1]), P(s0 + 0.3, lb2, hb[0])]
        g.face(top, awn, (0, 0, 1), (hb[0] - 0.2, ha[0]), 1.0)
        if not far:
            g.face(top[::-1], awn, (0, 0, -1), (hb[0] - 0.2, ha[0]), 0.62)
            g.face([P(s0 + 0.3, lb2, hb[0] - 0.2), P(s1 - 0.3, lb2, hb[1] - 0.2), P(s1 - 0.3, lb2, hb[1]),
                    P(s0 + 0.3, lb2, hb[0])], "white" if awn != "yellow" else "red", nv(0, sd), None, 0.95)
            # tables with white cloths and two chairs each
            for f in (0.28, 0.72):
                s = s0 + (s1 - s0) * f
                table(g, s, sd, BOARD_CHAIR[bi])


def table(g, s, sd, chair):
    L = lambda a: sd * a
    lc = L_FAS + 1.75
    sbox(g, s - 0.42, s + 0.42, L(lc - 0.42), L(lc + 0.42), F + 0.32, F + 0.76, "white", 1.05, (F, F + 0.8), skip="u")
    for dl in (-0.72, 0.72):
        l = lc + dl
        sbox(g, s - 0.22, s + 0.22, L(l - 0.2), L(l + 0.2), F + 0.42, F + 0.48, chair, 1.0, (F, F + 1), skip="u")
        lb = l + (0.2 if dl > 0 else -0.2)
        g.face([P(s - 0.22, L(lb), F + 0.42), P(s + 0.22, L(lb), F + 0.42), P(s + 0.22, L(lb), F + 0.95),
                P(s - 0.22, L(lb), F + 0.95)], chair, nv(0, -sd * (1 if dl > 0 else -1)), (F, F + 1), 0.95)
        g.face([P(s + 0.22, L(lb), F + 0.42), P(s - 0.22, L(lb), F + 0.42), P(s - 0.22, L(lb), F + 0.95),
                P(s + 0.22, L(lb), F + 0.95)], chair, nv(0, sd * (1 if dl > 0 else -1)), (F, F + 1), 0.7)
        for ds in (-0.18, 0.18):
            bar(g, P(s + ds, L(l), F), P(s + ds, L(l), F + 0.42), 0.04, 0.04, "metal", 1.0, (F, F + 1), sides=2)


# ---------------------------------------------------------------- anglers
JACKETS = ["green_dark", "fabric_blue", "wood_mid", "black", "khaki", "red", "steel", "oxblood", "teal_dark",
           "fabric_purple", "mustard"]
CAPS = ["red", "black", "white", "blue", "black", "green_dark"]
PANTS = ["metal", "fabric_blue", "wood_dark", "black", "steel"]


def angler_spots():
    """s positions per side: dense along the rail, clear of the NPC idle spots (crowd anchors at the rail), the
    cutscene, the lamps, the simit carts and the towers (the base map's kit anglers there are dropped, dress_clear)."""
    idle = {-1: [22.0 + 12.0 * i for i in range(13)], 1: [28.0 + 12.0 * i for i in range(13)]}
    carts = {-1: [], 1: [131.6, 153.6]}
    out = {}
    for sd in (-1, 1):
        lamps = []
        s, k = S0, 0
        while s < S_END:
            far = s >= REST_FAR[0] - 1
            if k % (6 if far else 12) == 5:
                lamps.append(s)
            s += 4.9 if far else 2.45
            k += 1
        spots = []
        s = 23.0
        while s < 428:
            far = s > LS + 4
            ok = not any(abs(s - q) < 1.7 for q in idle[sd]) and \
                not any(abs(s - q) < 1.6 for q in carts[sd]) and not any(abs(s - q) < 0.9 for q in lamps)
            if sd < 0 and 17 < s < 37:
                ok = False          # the A_cut_kopru cutscene (necmi + a fisher mark) stands here
            if LS - 6 < s < 216:
                ok = False          # the U-turn tip, the works and the towers
            if ok:
                spots.append((s + rng.uniform(-0.3, 0.3), far))
                s += rng.uniform(2.9, 3.9) if not far else rng.uniform(5.5, 8.5)
            else:
                s += 0.5
        out[sd] = spots
    return out


def angler(g, s, sd, far, r):
    """A low-poly angler at the rail, facing the water: legs, jacket, head + cap, arms to the rod, the rod leaning
    out over the rail, the line down to the sea; a bucket / stool / bait box / spare rod by some."""
    L = lambda a: sd * a
    z = D(s)
    lb = L_BAL - 0.62                      # body line (the rail's inner face is at ~16.1)
    seated = r.random() < 0.28 and not far
    jacket, cap, pants = r.choice(JACKETS), r.choice(CAPS), r.choice(PANTS)
    zr = (z, z + 1.9)
    hip = z + (0.48 if seated else 0.86)
    lean = 0.10 if not seated else 0.0
    # legs
    for dsx in ((-0.1, 0.1) if not far else (0.0,)):
        wl = 0.13 if not far else 0.3
        if seated:
            sbox(g, s + dsx - wl / 2, s + dsx + wl / 2, L(lb - 0.05), L(lb + 0.35), z + 0.40, z + 0.52, pants, 0.9, zr,
                 skip="ua")
            sbox(g, s + dsx - wl / 2, s + dsx + wl / 2, L(lb + 0.25), L(lb + 0.39), z, z + 0.42, pants, 0.9, zr,
                 skip="ut")
        else:
            sbox(g, s + dsx - wl / 2, s + dsx + wl / 2, L(lb - 0.07), L(lb + 0.07), z, hip, pants, 0.9, zr, skip="ut")
    if seated:   # the folding stool under him
        sbox(g, s - 0.18, s + 0.18, L(lb - 0.2), L(lb + 0.12), z + 0.36, z + 0.42, "fabric_blue", 1.0, zr, skip="u")
        for ds in (-0.15, 0.15):
            bar(g, P(s + ds, L(lb - 0.18), z), P(s + ds, L(lb + 0.1), z + 0.37), 0.03, 0.03, "steel", 1.0, zr, 2)
    # torso: 6-sided, leaning a little towards the rail
    tb = P(s, L(lb + lean * 0.3), hip)
    tt = P(s, L(lb + lean), hip + 0.62)
    seg = 6 if not far else 4
    r0, r1 = (0.2, 0.17) if not far else (0.19, 0.16)
    ring0 = [(tb[0] + r0 * math.cos(2 * math.pi * i / seg + 0.4), tb[1] + r0 * math.sin(2 * math.pi * i / seg + 0.4),
              hip) for i in range(seg)]
    ring1 = [(tt[0] + r1 * math.cos(2 * math.pi * i / seg + 0.4), tt[1] + r1 * math.sin(2 * math.pi * i / seg + 0.4),
              hip + 0.62) for i in range(seg)]
    for i in range(seg):
        j = (i + 1) % seg
        a = 2 * math.pi * (i + 0.5) / seg + 0.4
        g.face([ring0[i], ring0[j], ring1[j], ring1[i]], jacket, (math.cos(a), math.sin(a), 0), zr, 1.0)
    g.face(ring1, jacket, (0, 0, 1), zr, 1.0)
    # head + cap
    hc = (tt[0], tt[1], hip + 0.62 + 0.17)
    if not far:
        # a rounded head (chin, cheeks, crown) under a cap that sits down over the crown
        cyl(g, hc[0], hc[1], hc[2] - 0.19, hc[2] - 0.03, 0.06, 6, "skin_dark", r1=0.115, top=False, zr=zr)
        cyl(g, hc[0], hc[1], hc[2] - 0.03, hc[2] + 0.07, 0.115, 6, "skin_dark", r1=0.1, top=False, zr=zr)
        cyl(g, hc[0], hc[1], hc[2] + 0.04, hc[2] + 0.13, 0.122, 6, cap, r1=0.095, zr=zr)
        if cap in ("red", "white", "blue"):   # peaked cap: a brim towards the water
            br = P(s, L(lb + lean + 0.12), 0)
            g.face([(br[0] - UX[0] * 0.1 - NX[0] * sd * 0.06, br[1] - UX[1] * 0.1 - NX[1] * sd * 0.06, hc[2] + 0.06),
                    (br[0] + UX[0] * 0.1 - NX[0] * sd * 0.06, br[1] + UX[1] * 0.1 - NX[1] * sd * 0.06, hc[2] + 0.06),
                    (br[0] + UX[0] * 0.1 + NX[0] * sd * 0.08, br[1] + UX[1] * 0.1 + NX[1] * sd * 0.08, hc[2] + 0.05),
                    (br[0] - UX[0] * 0.1 + NX[0] * sd * 0.08, br[1] - UX[1] * 0.1 + NX[1] * sd * 0.08, hc[2] + 0.05)],
                   cap, (0, 0, 1), zr, 0.9)
    else:
        sbox(g, s - 0.09, s + 0.09, L(lb + lean - 0.09), L(lb + lean + 0.09), hip + 0.66, hip + 0.86, "skin_dark", 1.0,
             zr, skip="u")
        sbox(g, s - 0.1, s + 0.1, L(lb + lean - 0.1), L(lb + lean + 0.1), hip + 0.86, hip + 0.92, cap, 1.0, zr,
             skip="u")
    # rod: from the hands over the top rail, out over the water; the line down to the sea
    hand = P(s + 0.05, L(lb + 0.38), hip + 0.32)
    tilt = r.uniform(0.55, 0.95)
    reach = r.uniform(3.8, 4.8)
    tip = P(s + r.uniform(-0.6, 0.6), L(lb + 0.38 + reach), hip + 0.32 + reach * tilt)
    if not far:
        for dsx in (-0.13, 0.13):   # arms
            bar(g, P(s + dsx, L(lb + lean), hip + 0.52), hand, 0.09, 0.09, jacket, 0.95, zr, sides=2)
        bar(g, P(s + 0.05, L(lb + 0.1), hip + 0.1), tip, 0.03, 0.03, "black", 1.0, (z, z + 4), sides=2)
    else:
        bar(g, P(s, L(lb + lean), hip + 0.5), hand, 0.12, 0.12, jacket, 0.95, zr, sides=2)
        bar(g, hand, tip, 0.035, 0.035, "black", 1.0, (z, z + 4), sides=2)
    ribbon(g, tip, (tip[0], tip[1], WATER + 0.02), 0.012, "white", 0.9)
    if far:
        return
    # kit by the angler
    roll = r.random()
    if roll < 0.45:   # bait bucket
        c = P(s + r.choice((-0.45, 0.45)), L(lb - 0.25), z)
        cyl(g, c[0], c[1], z, z + 0.3, 0.13, 6, r.choice(("white", "blue", "yellow")), r1=0.15, top=False, zr=zr)
        cyl(g, c[0], c[1], z + 0.24, z + 0.25, 0.14, 6, "sea", top=True, zr=zr)
    elif roll < 0.7:  # tackle / bait box
        s2 = s + r.choice((-0.5, 0.5))
        sbox(g, s2 - 0.2, s2 + 0.2, L(lb - 0.35), L(lb - 0.1), z, z + 0.18, r.choice(("fabric_blue", "green", "red")),
             1.0, zr, skip="u")
        sbox(g, s2 - 0.21, s2 + 0.21, L(lb - 0.36), L(lb - 0.09), z + 0.18, z + 0.22, "white", 1.0, zr, skip="u")
    if r.random() < 0.4:  # a spare rod leaning on the top rail
        sp = s + r.choice((-0.8, 0.8))
        a = P(sp, L(L_BAL - 0.25), z)
        b = P(sp + r.uniform(-0.3, 0.3), L(L_BAL + 2.8), z + 3.3)
        bar(g, a, b, 0.03, 0.03, "black", 1.0, (z, z + 4), sides=2)
        ribbon(g, b, (b[0], b[1], WATER + 0.02), 0.012, "white", 0.9)


def anglers():
    g = G(ao=False)
    spots = angler_spots()
    n = 0
    for sd in (-1, 1):
        r = random.Random(77 + sd)
        for s, far in spots[sd]:
            angler(g, s, sd, far, r)
            n += 1
    return g, n


# ---------------------------------------------------------------- bascule towers
def tower(g, gt, s0, s1, sd, face):
    """One control house (refs 08, 09, 15): grey-blue panel-clad block and a narrow pylon joined at the top over a big
    round-headed arch that runs right through the house, white zig-zag stairs with solid parapets down to the
    water-level platform, the Turkish flag banner with the İBB strip on the sea face, a window band to the deck, the
    glazed control cab on the roof, horns, antennas, a flagpole."""
    L = lambda a: sd * a
    sm = (s0 + s1) / 2
    z = D(sm)
    l0, l1 = L_COP1 + 0.04, 23.0       # across: from the coping out over the water
    zp = F + 0.25                      # platform top
    zt = z + 7.4                       # roof of the house
    zr = (WATER, zt + 2.0)
    if face > 0:                       # the pylon stands on the span side
        main, gap, pyl = (s0, s0 + 4.0), (s0 + 4.0, s0 + 8.0), (s0 + 8.0, s1)
    else:
        pyl, gap, main = (s0, s0 + 2.0), (s0 + 2.0, s0 + 6.0), (s0 + 6.0, s1)
    far_end = main[0] if face > 0 else main[1]          # the main block's end away from the span
    # platform: concrete pontoon with yellow-black fenders and a white pipe railing
    pa, pb, pl = s0 - 3.0, s1 + 3.0, 26.6
    sbox(g, pa, pb, L(L_FAS), L(pl), WATER - 0.3, zp, "concrete", 0.95, (WATER - 0.5, zp), skip="u")
    for i in range(9):
        s = pa + (pb - pa) * i / 8
        sbox(g, s - 0.18, s + 0.18, L(pl), L(pl + 0.12), WATER - 0.3, zp + 0.05, "yellow" if i % 2 else "black", 1.0,
             None, skip="u")
    lr = pl - 0.2
    for a_, b_ in (((pa + 0.2, lr), (pb - 0.2, lr)), ((pa + 0.2, l1 + 0.3), (pa + 0.2, lr)),
                   ((pb - 0.2, l1 + 0.3), (pb - 0.2, lr))):
        for zz in (zp + 0.55, zp + 1.0):
            bar(g, P(a_[0], L(a_[1]), zz), P(b_[0], L(b_[1]), zz), 0.05, 0.05, "white", 1.05, (zp, zp + 1.1))
        n = max(1, int(math.dist(a_, b_) / 2.4))
        for i in range(n + 1):
            q = (a_[0] + (b_[0] - a_[0]) * i / n, a_[1] + (b_[1] - a_[1]) * i / n)
            bar(g, P(q[0], L(q[1]), zp), P(q[0], L(q[1]), zp + 1.0), 0.06, 0.06, "white", 1.05, (zp, zp + 1.1), 2)
    # masses: the lower block the full length, then the main box and the pylon
    sbox(gt, s0, s1, L(l0), L(l1), zp, z + 0.3, "white", 0.84, zr, skip="ui")
    for a_, b_ in (main, pyl):
        sbox(gt, a_, b_, L(l0), L(l1), z + 0.3, zt, "white", 0.98, zr, skip="u")
    # the arch through the house (4 m wide, crown 5.2 m over the deck): spandrels on both faces, the intrados, the
    # lintel's roof
    ga, gb_ = gap
    sc, r, zs = (ga + gb_) / 2, (gb_ - ga) / 2, z + 3.2
    arc = [(sc - r * math.cos(math.pi * i / 10), zs + r * math.sin(math.pi * i / 10)) for i in range(11)]
    for lf, nn in ((l1, sd), (l0, -sd)):
        for i in range(10):
            (sa_, za_), (sb_, zb_) = arc[i], arc[i + 1]
            cs_ = ga if (sa_ + sb_) / 2 < sc else gb_
            gt.face([P(sa_, L(lf), za_), P(sb_, L(lf), zb_), P(cs_, L(lf), zt)], "white", nv(0, nn), zr, 0.98)
        gt.face([P(arc[5][0], L(lf), arc[5][1]), P(gb_, L(lf), zt), P(ga, L(lf), zt)], "white", nv(0, nn), zr, 0.98)
    for i in range(10):
        (sa_, za_), (sb_, zb_) = arc[i], arc[i + 1]
        gt.face([P(sa_, L(l0), za_), P(sb_, L(l0), zb_), P(sb_, L(l1), zb_), P(sa_, L(l1), za_)], "white",
                nv(sc - (sa_ + sb_) / 2, 0, zs - (za_ + zb_) / 2), zr, 0.62)
    gt.face([P(ga, L(l0), zt), P(gb_, L(l0), zt), P(gb_, L(l1), zt), P(ga, L(l1), zt)], "white", (0, 0, 1), zr, 1.0)
    # panel-grid cladding: dark joints on both long faces and the far end
    for a_, b_ in (main, pyl):
        for lf, nn in ((l1 + 0.02, sd), (l0 - 0.02, -sd)):
            for zz in (z + 2.55, z + 4.1, z + 5.65):
                wall_quad(g, a_, b_, L(lf), zz, zz + 0.07, nn, "metal", 0.8, zr)
            k = max(1, round((b_ - a_) / 1.3))
            for i in range(1, k):
                sj = a_ + (b_ - a_) * i / k
                wall_quad(g, sj - 0.035, sj + 0.035, L(lf), z + 0.3, zt, nn, "metal", 0.8, zr)
    fe = far_end - face * 0.02
    for zz in (z + 2.55, z + 4.1, z + 5.65):
        g.face([P(fe, L(l0), zz), P(fe, L(l1), zz), P(fe, L(l1), zz + 0.07), P(fe, L(l0), zz + 0.07)], "metal",
               nv(-face, 0), zr, 0.8)
    for lj in (l0 + 2.1, l0 + 4.2):
        g.face([P(fe, L(lj - 0.035), z + 0.3), P(fe, L(lj + 0.035), z + 0.3), P(fe, L(lj + 0.035), zt),
                P(fe, L(lj - 0.035), zt)], "metal", nv(-face, 0), zr, 0.8)
    # the Turkish flag banner on the sea face of the main box (ref 09), the red İBB strip under it
    fa_, fb_ = main[0] + 0.3, main[1] - 0.3
    fh = (fb_ - fa_) / 1.5
    lo_ = L(l1 + 0.05)
    for z0_, z1_, name in ((zt - 0.3 - fh, zt - 0.3, "flag"),
                           (zt - 0.38 - fh - (fb_ - fa_) * 0.1, zt - 0.38 - fh, "ibb_strip")):
        q = [P(fa_, lo_, z0_), P(fb_, lo_, z0_), P(fb_, lo_, z1_), P(fa_, lo_, z1_)]
        lmq(g, [q[1], q[0], q[3], q[2]] if sd > 0 else q, name, 1.05)
    wall_quad(g, main[0] + 0.5, main[1] - 0.5, L(l0 - 0.03), z + 1.2, z + 2.3, -sd, "glass", 1.0, zr)
    g.face([P(fe - face * 0.01, L(l0 + 0.8), z + 1.3), P(fe - face * 0.01, L(l1 - 0.8), z + 1.3),
            P(fe - face * 0.01, L(l1 - 0.8), z + 2.4), P(fe - face * 0.01, L(l0 + 0.8), z + 2.4)], "glass",
           nv(-face, 0), zr, 1.0)
    # white zig-zag stairs in front of the arch: deck level -> landing at the far end -> platform; solid parapets
    zm = (zp + z + 0.3) / 2
    sB = far_end + face * 0.9
    sC = sc + face * 1.5
    for (sa_, za_, sb_, zb_, ls_) in ((sc, z + 0.3, sB, zm, l1 + 0.65), (sB, zm, sC, zp, l1 + 1.75)):
        bar(g, P(sa_, L(ls_), za_ - 0.08), P(sb_, L(ls_), zb_ - 0.08), 1.0, 0.16, "white", 0.95, zr)
        bar(g, P(sa_, L(ls_ + 0.52), za_ + 0.38), P(sb_, L(ls_ + 0.52), zb_ + 0.38), 0.08, 0.92, "white", 1.08, zr)
    sbox(g, sB - 0.7, sB + 0.7, L(l1), L(l1 + 2.3), zm - 0.16, zm, "white", 0.9, zr, skip="")
    sbox(g, sB - 0.7, sB + 0.7, L(l1 + 2.22), L(l1 + 2.3), zm, zm + 0.92, "white", 1.05, zr, skip="u")
    sbox(g, sc - 0.8, sc + 0.8, L(l1), L(l1 + 1.2), z + 0.1, z + 0.3, "white", 0.9, zr, skip="")
    # the glazed control cab on the main box: solid base, a glass band all round, an overhanging roof slab
    ca, cb = main[0] + 0.45, main[1] - 0.45
    cl0, cl1 = l0 + 0.9, l1 - 0.9
    sbox(gt, main[0], main[1], L(l0), L(l1), zt, zt + 0.3, "white", 1.03, zr, skip="u")   # parapet
    sbox(gt, ca, cb, L(cl0), L(cl1), zt + 0.3, zt + 0.75, "white", 0.95, zr, skip="ut")
    sbox(g, ca, cb, L(cl0), L(cl1), zt + 0.75, zt + 1.9, "glass", 1.1, zr, skip="ut")
    sbox(gt, ca - 0.3, cb + 0.3, L(cl0 - 0.3), L(cl1 + 0.3), zt + 1.9, zt + 2.15, "white", 1.0, zr, skip="")
    for dl in (-0.9, 0.9):   # siren horns facing along the bridge
        c = P(pyl[0] + 1.0, L((l0 + l1) / 2 + dl), 0)
        cyl(g, c[0], c[1], zt, zt + 0.35, 0.06, 4, "steel", top=False, zr=zr)
        g.sphere((c[0], c[1], zt + 0.55), 0.24, 6, 3, "white", smooth_=False, zr=zr)
    for ds, dl, h in ((-0.8, 0.8, 2.2), (0.8, -0.6, 3.0)):
        c = P((ca + cb) / 2 + ds, L((cl0 + cl1) / 2 + dl), 0)
        cyl(g, c[0], c[1], zt + 2.15, zt + 2.15 + h, 0.035, 4, "steel", top=False, zr=zr)
    c = P((pyl[0] + pyl[1]) / 2, L(l1 - 0.5), 0)
    cyl(g, c[0], c[1], zt, zt + 5.0, 0.06, 6, "white", r1=0.04, zr=zr)
    fl0 = P((pyl[0] + pyl[1]) / 2, L(l1 - 0.5), 0)
    fl1 = P((pyl[0] + pyl[1]) / 2 - face * 2.1, L(l1 - 0.5), 0)
    lmq(g, [(fl0[0], fl0[1], zt + 3.5), (fl1[0], fl1[1], zt + 3.5), (fl1[0], fl1[1], zt + 4.9),
            (fl0[0], fl0[1], zt + 4.9)], "flag", 1.0, two_sided=True)


def towers():
    g, gb = G(ao=True), G(ao=True, tint=(0.62, 0.71, 0.82))     # gb: the grey-blue cladding
    for s0, s1, face in TOWERS:
        for sd in (-1, 1):
            tower(g, gb, s0, s1, sd, face)
    # the leaf girders between the tower pairs: darker steel fascia with the leaf joint
    for sd in (-1, 1):
        L = lambda a: sd * a
        for sj in (SPAN[0] + 0.1, (SPAN[0] + SPAN[1]) / 2, SPAN[1] - 0.1):
            z = D(sj)
            wall_quad(g, sj - 0.06, sj + 0.06, L(L_FAS + 0.02), leaf_bottom(sj), z - 0.25, sd, "metal", 0.6)
    return g, gb


# ---------------------------------------------------------------- tram median
def tram(col):
    g = G(ao=True)
    gf = G(ao=False)
    near = (18.0, 172.0)
    scen = (195.0, S_END - 2)
    for lo, hi in (near, scen):
        for s0, s1 in segs(lo, hi, 10.0):
            za, zb = (D(s0), D(s1)) if hi < LS else (SCN_WALK, SCN_WALK)
            for tc in (-1.6, 1.6):
                g.face([P(s0, tc - 1.05, za + 0.012), P(s1, tc - 1.05, zb + 0.012), P(s1, tc + 1.05, zb + 0.012),
                        P(s0, tc + 1.05, za + 0.012)], "concrete", (0, 0, 1), (za - 1, za + 0.1), 0.72)
                for rl in (tc - 0.72, tc + 0.72):
                    g.face([P(s0, rl - 0.04, za + 0.04), P(s1, rl - 0.04, zb + 0.04), P(s1, rl + 0.04, zb + 0.04),
                            P(s0, rl + 0.04, za + 0.04)], "steel", (0, 0, 1), (za - 1, za + 0.1), 1.25)
                    for side in (-1, 1):
                        wall_quad(g, s0, s1, rl + side * 0.04, (za + 0.012, zb + 0.012), (za + 0.04, zb + 0.04), side,
                                  "metal", 0.8)
    # catenary portals every 30 m (gunmetal), contact + messenger wires over each track
    portals = [21] + [s for s in range(60, 172, 30)] + [s for s in range(210, int(S_END) - 5, 30)]
    tops = []
    for s in portals:
        z = D(s) if s < LS else SCN_WALK
        for pl in (-2.95, 2.95):
            c = P(s, pl, 0)
            cyl(g, c[0], c[1], z, z + 7.3, 0.14, 6, "metal", r1=0.11, top=True, shade=1.45, zr=(z, z + 7.3))
            if s < LS:
                col.box(c[:2], UX, 0.18, 0.18, z - 1.0, z + 7.3)
        for zz in (z + 6.35, z + 7.05):
            bar(g, P(s, -3.05, zz), P(s, 3.05, zz), 0.16, 0.16, "metal", 1.45, (z, z + 7.3))
        for tc in (-1.6, 1.6):   # droppers / registration arms
            bar(g, P(s, tc, z + 6.35), P(s, tc, z + 5.65), 0.05, 0.05, "metal", 1.3, (z, z + 7.3), sides=2)
        tops.append((s, z))
    for (sa, za), (sb, zb) in zip(tops, tops[1:]):
        if sb - sa > 45:
            continue
        for tc in (-1.6, 1.6):
            ribbon(g, P(sa, tc, za + 5.65), P(sb, tc, zb + 5.65), 0.025, "black", 1.0)
            ribbon(g, P(sa, tc, za + 6.3), P(sb, tc, zb + 6.3), 0.02, "black", 1.0)
    # the ornamental black fence on both median edges
    for lo, hi in ((24.0, 170.0), (196.0, S_END - 2)):
        for s0, s1 in segs(lo, hi, 3.0):
            za, zb = (D(s0), D(s1)) if hi < LS else (SCN_WALK, SCN_WALK)
            for fl in (-3.35, 3.35):
                if fl > 0 and s0 < STOP[1] + 1.0 and hi < LS:
                    continue
                pts = [P(s0, fl, za), P(s1, fl, zb), P(s1, fl, zb + 1.0), P(s0, fl, za + 1.0)]
                lmq(gf, pts, "fence", 1.0, two_sided=True)
                if int(round((s0 - lo) / 3.0)) % 2 == 0:
                    sbox(gf, s0 - 0.05, s0 + 0.05, fl - 0.05, fl + 0.05, za, za + 1.12, "black", 1.0, None, skip="uaz")
        for fl in (-3.35, 3.35):   # the last post
            s_ = hi
            z_ = D(s_) if hi < LS else SCN_WALK
            sbox(gf, s_ - 0.05, s_ + 0.05, fl - 0.05, fl + 0.05, z_, z_ + 1.12, "black", 1.0, None, skip="u")
    for s0, s1 in segs(24.0, 170.0, 6.0):
        for fl in (-3.35, 3.35):
            if fl > 0 and s0 < STOP[1] + 1.0:
                continue
            c = P((s0 + s1) / 2, fl, 0)
            col.box(c[:2], UX, (s1 - s0) / 2, 0.15, min(D(s0), D(s1)) - 0.5, max(D(s0), D(s1)) + 1.1)
    stop(g, col)
    citadis(g, col, STOP[0] + 1.0, STOP[1] - 0.4, 1.6)
    median_nose(g)
    g.merge(gf, lambda v: v)
    return g


def stop(g, col):
    """The T1 Karaköy stop: a 30 cm platform on the median's east edge (the east fence stops here), a yellow tactile
    edge, a canopy on three posts with a glass back screen to the carriageway."""
    a, b = STOP
    pl0, pl1 = 2.95, 3.72
    for s0, s1 in segs(a, b, 8.5):
        za, zb = D(s0), D(s1)
        sbox(g, s0, s1, pl0, pl1, (za - 0.1, zb - 0.1), (za + 0.3, zb + 0.3), "concrete", 0.92, (za, za + 0.3),
             skip="u" + ("" if s0 == a else "a") + ("" if s1 == b else "z"))
        g.face([P(s0, pl0 + 0.02, za + 0.302), P(s1, pl0 + 0.02, zb + 0.302), P(s1, pl0 + 0.34, zb + 0.302),
                P(s0, pl0 + 0.34, za + 0.302)], "yellow", (0, 0, 1), None, 0.95)
        c = P((s0 + s1) / 2, (pl0 + pl1) / 2 + 0.15, 0)
        col.box(c[:2], UX, (s1 - s0) / 2, (pl1 - pl0) / 2 + 0.15, min(za, zb) - 0.5, max(za, zb) + 1.1)
    c0, c1 = a + 9.0, a + 21.0
    z0, z1 = D(c0) + 0.3, D(c1) + 0.3
    for sp in (c0 + 0.5, (c0 + c1) / 2, c1 - 0.5):
        zz = D(sp) + 0.3
        bar(g, P(sp, 3.52, zz), P(sp, 3.52, zz + 2.6), 0.1, 0.1, "metal", 1.2, (zz, zz + 2.7))
    sbox(g, c0, c1, pl0 - 0.05, pl1 + 0.05, (z0 + 2.6, z1 + 2.6), (z0 + 2.72, z1 + 2.72), "metal", 1.25, None, skip="")
    for sd_ in (-1, 1):
        wall_quad(g, c0 + 0.6, c1 - 0.6, 3.6 + 0.01 * sd_, (z0 + 0.25, z1 + 0.25), (z0 + 2.2, z1 + 2.2), sd_, "glass",
                  1.2)


def citadis(g, col, a, b, tc):
    """A stopped T1 Alstom Citadis (ref 14) heading for Karaköy: five modules, silver body, dark window band, red
    skirt, darker doors, gangway bellows, roof gear, the red cab ends with the black windscreen, headlamps and the
    Metro İstanbul badge, the pantograph up on the contact wire."""
    hw = 1.32
    l0, l1 = tc - hw, tc + hw
    zf = lambda s: D(s) + 0.04            # rail head
    n, gw, cab = 5, 0.45, 1.4
    ml = (b - a - (n - 1) * gw) / n
    zr = (D(a), D(a) + 3.6)
    for k in range(n):
        s0 = a + k * (ml + gw)
        s1 = s0 + ml
        sa, sb = s0 + (cab if k == 0 else 0.0), s1 - (cab if k == n - 1 else 0.0)
        zb, zt = (zf(sa) + 0.32, zf(sb) + 0.32), (zf(sa) + 3.2, zf(sb) + 3.2)
        sbox(g, sa, sb, l0, l1, zb, zt, "metal_light", 1.0, zr, skip="u")
        for lx, sd_ in ((l0 - 0.015, -1), (l1 + 0.015, 1)):
            wall_quad(g, sa, sb, lx, zb, (zb[0] + 0.36, zb[1] + 0.36), sd_, "red", 1.0, zr)
            wall_quad(g, sa, sb, lx, (zb[0] + 1.0, zb[1] + 1.0), (zb[0] + 2.3, zb[1] + 2.3), sd_, "glass", 0.62, zr)
            for f in (0.27, 0.73):
                sm = sa + (sb - sa) * f
                zz = zf(sm) + 0.32
                wall_quad(g, sm - 0.65, sm + 0.65, lx + 0.015 * sd_, zz + 0.05, zz + 2.35, sd_, "steel", 0.72, zr)
        if k in (1, 3):   # roof gear
            sbox(g, sa + 2.0, sb - 2.0, tc - 0.8, tc + 0.8, (zt[0], zt[1]), (zt[0] + 0.38, zt[1] + 0.38), "steel", 1.0, zr,
                 skip="u")
        if k < n - 1:     # gangway bellows
            zz = zf(s1) + 0.32
            sbox(g, s1, s1 + gw, tc - 1.1, tc + 1.1, zz + 0.15, zz + 2.7, "metal", 0.8, zr, skip="uaz")
    # the cab ends: red mask, sloped black windscreen, headlamps, the Metro İstanbul badge
    for end, dirn in ((a, -1), (b, 1)):
        s_in = end - dirn * cab
        zb_e, zb_i = zf(end) + 0.32, zf(s_in) + 0.32
        zw, zt_i = zb_e + 1.1, zb_i + 2.88
        e0, e1 = l0 + 0.12, l1 - 0.12
        g.face([P(end, e0, zb_e), P(end, e1, zb_e), P(end, e1, zw), P(end, e0, zw)], "red", nv(dirn, 0), zr, 1.0)
        g.face([P(end, e0, zw), P(end, e1, zw), P(s_in, l1, zt_i), P(s_in, l0, zt_i)], "metal", nv(dirn, 0, 0.8), zr,
               0.9)
        for lx, e_, sd_ in ((l0, e0, -1), (l1, e1, 1)):
            g.face([P(end, e_, zb_e), P(s_in, lx, zb_i), P(s_in, lx, zt_i), P(end, e_, zw)], "red", nv(0, sd_), zr, 0.95)
        for lh in (tc - 0.92, tc + 0.92):
            g.face([P(end + dirn * 0.01, lh - 0.13, zb_e + 0.28), P(end + dirn * 0.01, lh + 0.13, zb_e + 0.28),
                    P(end + dirn * 0.01, lh + 0.13, zb_e + 0.42), P(end + dirn * 0.01, lh - 0.13, zb_e + 0.42)], "lamp",
                   nv(dirn, 0), zr, 1.2)
        facing(g, P(end + dirn * 0.012, tc, zb_e + 0.72), nv(dirn, 0), 0.4, 0.4, "metro", 1.1)
    # pantograph on the middle module, raised to the contact wire
    sm = a + 2 * (ml + gw) + ml / 2
    zr_ = zf(sm) + 3.2
    zw = D(sm) + 5.65
    sbox(g, sm - 0.7, sm + 0.7, tc - 0.5, tc + 0.5, zr_, zr_ + 0.18, "metal", 1.0, zr, skip="u")
    bar(g, P(sm - 0.6, tc, zr_ + 0.18), P(sm + 0.15, tc, (zr_ + zw) / 2), 0.06, 0.06, "metal", 1.0, zr, 2)
    bar(g, P(sm + 0.15, tc, (zr_ + zw) / 2), P(sm - 0.3, tc, zw - 0.05), 0.06, 0.06, "metal", 1.0, zr, 2)
    bar(g, P(sm - 0.3, tc - 0.75, zw - 0.05), P(sm - 0.3, tc + 0.75, zw - 0.05), 0.06, 0.06, "metal", 1.0, zr, 2)
    c = P((a + b) / 2, tc, 0)
    col.box(c[:2], UX, (b - a) / 2, hw, D(a) - 0.3, D(b) + 3.3)


def median_nose(g):
    """The tram median's nose at the bridge foot. The base map's flared sidewalk islands that spilled over both
    carriageway mouths (s 8..18.7) are cleared (patch face_clear) and the road under them shows again; this closes
    the median with a clean nose: a paver top at the sidewalk level, kerbs down to the road. It meets the base
    median at s 18.3; a lower strip runs under its first metre where the cleared nose left no road beneath."""
    secs = [(12.9, 0.25), (13.3, 0.8), (14.0, 1.5), (15.0, 2.3), (16.4, 3.0), (18.32, 3.4)]
    for (sa, wa), (sb, wb) in zip(secs, secs[1:]):
        za, zb = D(sa), D(sb)
        m = max(1, math.ceil(max(wa, wb) - 1e-6))      # strips across, each under 2 m
        for i in range(m):
            fa, fb = -1 + 2 * i / m, -1 + 2 * (i + 1) / m
            pts = [P(sa, wa * fa, za), P(sb, wb * fa, zb), P(sb, wb * fb, zb), P(sa, wa * fb, za)]
            tile_quad(g, pts, "paver", (sb - sa) / 2.0, max(wa, wb) / m, 0.98)
        for sd_ in (-1, 1):
            q = [P(sa, sd_ * wa, za - 0.18), P(sb, sd_ * wb, zb - 0.18), P(sb, sd_ * wb, zb), P(sa, sd_ * wa, za)]
            g.face(q, "stone_light", nv(-(wb - wa), sd_ * (sb - sa)), (za - 0.2, za), 1.0)
    sa, wa = secs[0]
    g.face([P(sa, -wa, D(sa) - 0.18), P(sa, wa, D(sa) - 0.18), P(sa, wa, D(sa)), P(sa, -wa, D(sa))], "stone_light",
           nv(-1, 0), None, 1.0)
    zl = D(18.32) - 0.035
    g.face([P(18.3, -1.5, zl), P(19.3, -1.5, zl), P(19.3, 1.5, zl), P(18.3, 1.5, zl)], "concrete", (0, 0, 1), None,
           0.9)


# ---------------------------------------------------------------- scenery deck, closure, works
def deck(col):
    g = G(ao=True)
    a, b = LS - 1.0, S_END
    for s0, s1 in segs(a, b, 4.0):
        for sd in (-1, 1):
            L = lambda q: sd * q
            # carriageway: 4 m asphalt tiles, two quads across
            for q0, q1 in ((3.75, 8.5), (8.5, 13.25)):
                pts = [P(s0, L(q0), SCN_ROAD), P(s1, L(q0), SCN_ROAD), P(s1, L(q1), SCN_ROAD), P(s0, L(q1), SCN_ROAD)]
                if sd < 0:
                    pts = [pts[1], pts[0], pts[3], pts[2]]
                tile_quad(g, pts, "asphalt_4m", 1.0, (q1 - q0) / 4.0 * 0.84, 0.95)
            # sidewalk (pavers, stretched) and kerb
            pts = [P(s0, L(13.25), SCN_WALK), P(s1, L(13.25), SCN_WALK), P(s1, L(L_COP0), SCN_WALK),
                   P(s0, L(L_COP0), SCN_WALK)]
            if sd < 0:
                pts = [pts[1], pts[0], pts[3], pts[2]]
            tile_quad(g, pts, "paver", 1.0, 1.0, 1.0)
            wall_quad(g, s0, s1, L(13.25), SCN_ROAD, SCN_WALK, -sd, "stone_light", 0.9)
            wall_quad(g, s0, s1, L(3.75), SCN_ROAD, SCN_WALK, sd, "stone_light", 0.9)
            # lane dashes
            if int(s0 / 4.0) % 3 == 0:
                for q in (6.9, 10.1):
                    g.face([P(s0, L(q - 0.06), SCN_ROAD + 0.01), P(s0 + 3.0, L(q - 0.06), SCN_ROAD + 0.01),
                            P(s0 + 3.0, L(q + 0.06), SCN_ROAD + 0.01), P(s0, L(q + 0.06), SCN_ROAD + 0.01)], "white",
                           (0, 0, 1), None, 0.95)
        # median
        pts = [P(s0, -3.75, SCN_WALK), P(s1, -3.75, SCN_WALK), P(s1, 3.75, SCN_WALK), P(s0, 3.75, SCN_WALK)]
        tile_quad(g, pts, "paver", 1.0, 1.0, 0.9)
    # closure round the tip: jersey barriers on the sidewalk ring, the sign facing the cars
    M = (LS, 0.0)
    zt = D(LS)
    k = 0
    for deg in range(18, 166, 9):
        a_ = math.radians(deg)
        ps, pl = LS + 14.8 * math.sin(a_), 14.8 * math.cos(a_)
        t = (math.cos(a_), -math.sin(a_))  # tangent (s, l)
        jersey(g, col, ps, pl, t, zt, "red" if k % 2 == 0 else "white")
        k += 1
    sign_s = LS + 15.75
    for dl in (-1.6, 1.6):
        c = P(sign_s, dl, 0)
        cyl(g, c[0], c[1], zt, zt + 3.6, 0.06, 6, "metal_light", top=False)
    sbox(g, sign_s - 0.05, sign_s + 0.05, -2.0, 2.0, zt + 1.9, zt + 3.6, "yellow", 1.1, None, skip="u")
    c = P(sign_s, 0, 0)
    col.box(c[:2], UX, 0.2, 2.0, zt - 0.5, zt + 3.6)
    right = nv(0, 1)
    o = P(sign_s - 0.07, 0, zt + 3.15)
    lm_lib.text_faces(g, "EMİNÖNÜ YOLU KAPALI", o, right, (0, 0, 1), 0.36, "black", size_w=3.6)
    o = P(sign_s - 0.07, 0, zt + 2.45)
    lm_lib.text_faces(g, "TRAMVAY ÇALIŞMASI", o, right, (0, 0, 1), 0.32, "red", size_w=3.3)
    # works on the closed deck: a barrier line, cones, sand heaps, stacked rails, a site cabin
    for i in range(10):
        l = -12.0 + i * 2.65
        jersey(g, None, 198.0, l, (0.0, 1.0), SCN_ROAD if abs(l) > 3.75 else SCN_WALK, "red" if i % 2 else "white")
    for i, (s, l) in enumerate(((201, -9.5), (203, 6.0), (206, -1.0), (209, 10.5))):
        c = P(s, l, SCN_ROAD)
        g.sphere((c[0], c[1], SCN_ROAD + 0.1), 1.6 - 0.2 * (i % 2), 7, 3, "hill", sz=0.5, smooth_=False)
    for i in range(14):
        s = 197.0 + (i % 7) * 2.0
        l = (-5.0 if i < 7 else 5.2) + rng.uniform(-0.4, 0.4)
        c = P(s, l, 0)
        z = SCN_ROAD
        cyl(g, c[0], c[1], z, z + 0.7, 0.18, 4, "orange", r1=0.03, top=False, zr=(z, z + 0.7))
    for j in range(4):
        sbox(g, 200.0, 211.0, -2.4 + j * 0.25, -2.3 + j * 0.25, SCN_WALK, SCN_WALK + 0.15 + (j % 2) * 0.12, "rust", 0.9)
    sbox(g, 202.0, 206.0, 9.6, 12.0, SCN_ROAD, SCN_ROAD + 2.5, "yellow", 1.0, skip="u")
    sbox(g, 202.2, 205.8, 9.5, 12.1, SCN_ROAD + 2.5, SCN_ROAD + 2.65, "white", 1.0, skip="u")
    return g


def jersey(g, col, s, l, t, z, sw):
    """A 2.3 m jersey barrier centred on (s, l) along the (s, l) direction t."""
    u = nv(t[0], t[1])
    n = nv(-t[1], t[0])
    c = P(s, l, 0)
    ring = lambda hx, hy, zz: [(c[0] + u[0] * a + n[0] * b, c[1] + u[1] * a + n[1] * b, zz)
                               for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    r0, r1, r2 = ring(1.15, 0.33, z), ring(1.15, 0.3, z + 0.28), ring(1.15, 0.12, z + 0.95)
    for ra, rb, sh in ((r0, r1, 0.85), (r1, r2, 1.0)):
        for i in range(4):
            j = (i + 1) % 4
            pts = [ra[i], ra[j], rb[j], rb[i]]
            fc = [sum(p[k] for p in pts) / 4 - (c[0], c[1], z + 0.4)[k] for k in range(3)]
            g.face(pts, sw if rb is r2 else "concrete", fc, (z, z + 1), sh)
    g.face(r2, sw, (0, 0, 1), (z, z + 1), 1.0)
    if col is not None:
        col.box(c[:2], (u[0] / math.hypot(u[0], u[1]), u[1] / math.hypot(u[0], u[1])), 1.2, 0.4, z - 1.0, z + 1.1)


# ---------------------------------------------------------------- Karaköy İskelesi
# Pier frame: t along the stem from the quay out to sea, l across (east positive), z up. The stem runs from the
# quay at KARAKOY_PIER[0] to the head centre KARAKOY_PIER[1] (A_sig_karakoy_iskele); the NPC idle spots stand on the
# stem, the cutscene camera looks down it from the quay.
PR = K.KARAKOY_PIER[0]
_pu = Vector((K.KARAKOY_PIER[1][0] - PR[0], K.KARAKOY_PIER[1][1] - PR[1])).normalized()
PU, PN = (_pu.x, _pu.y), (-_pu.y, _pu.x)
CH = 0.15                       # pier top (the old pier's, the crowd anchors stand on it)
HEAD = (30.0, 46.0, -21.0, 21.0)
TERM = (33.6, 42.4, -15.0, 13.0)
Z_G, Z_B, Z_U, Z_R = 4.2, 4.9, 7.7, 7.85     # ground top, band top, upper top, roof underside


def Q(t, l, z):
    return (PR[0] + PU[0] * t + PN[0] * l, PR[1] + PU[1] * t + PN[1] * l, z)


def qv(a, b, c=0.0):
    return (PU[0] * a + PN[0] * b, PU[1] * a + PN[1] * b, c)


def qbox(g, t0, t1, l0, l1, z0, z1, sw, shade=1.0, zr=None, skip="u"):
    """Box in the pier frame. Faces: t top, u under, a (t0 end), z (t1 end), i (l0 side), o (l1 side)."""
    b = [Q(t0, l0, z0), Q(t1, l0, z0), Q(t1, l1, z0), Q(t0, l1, z0)]
    tp = [Q(t0, l0, z1), Q(t1, l0, z1), Q(t1, l1, z1), Q(t0, l1, z1)]
    zr = zr or (z0, z1)
    F_ = {"t": (tp, (0, 0, 1)), "u": (b, (0, 0, -1)), "a": ([b[0], b[3], tp[3], tp[0]], qv(-1, 0)),
          "z": ([b[1], b[2], tp[2], tp[1]], qv(1, 0)), "i": ([b[0], b[1], tp[1], tp[0]], qv(0, -1)),
          "o": ([b[3], b[2], tp[2], tp[3]], qv(0, 1))}
    for k, (pts, n) in F_.items():
        if k not in skip:
            g.face(pts, sw, n, zr, shade)


def qwall(g, side, c, a0, a1, z0, z1, sw, shade=1.0, off=0.0, zr=None):
    """Quad on a building face. side: 'n' (t = c, facing -t), 's' (t = c, +t), 'w' (l = c, -l), 'e' (l = c, +l);
    a0..a1 runs along the face (l for n / s, t for w / e); off pushes it out of the wall."""
    if side in "ns":
        d = -1 if side == "n" else 1
        t = c + d * off
        pts = [Q(t, a0, z0), Q(t, a1, z0), Q(t, a1, z1), Q(t, a0, z1)]
        n = qv(d, 0)
    else:
        d = -1 if side == "w" else 1
        l = c + d * off
        pts = [Q(a0, l, z0), Q(a1, l, z0), Q(a1, l, z1), Q(a0, l, z1)]
        n = qv(0, d)
    g.face(pts, sw, n, zr or (CH, Z_R), shade)


def qlm(g, side, c, a0, a1, z0, z1, rect, off=0.03, shade=1.0, two_sided=False):
    """Atlas quad on a building face, readable from outside (bl, br, tr, tl seen from the front)."""
    if side in "ns":
        d = -1 if side == "n" else 1
        t = c + d * off
        L0, L1 = (a1, a0) if side == "n" else (a0, a1)
        pts = [Q(t, L0, z0), Q(t, L1, z0), Q(t, L1, z1), Q(t, L0, z1)]
    else:
        d = -1 if side == "w" else 1
        l = c + d * off
        T0, T1 = (a0, a1) if side == "w" else (a1, a0)
        pts = [Q(T0, l, z0), Q(T1, l, z0), Q(T1, l, z1), Q(T0, l, z1)]
    lm2(g, pts, RECTS[rect], shade, two_sided)


def face_frame(side, c):
    """(origin fn, right vector, outward normal) of a building face for lettering."""
    if side == "n":
        return (lambda a, z: Q(c, a, z)), qv(0, -1), qv(-1, 0)
    if side == "s":
        return (lambda a, z: Q(c, a, z)), qv(0, 1), qv(1, 0)
    if side == "w":
        return (lambda a, z: Q(a, c, z)), qv(1, 0), qv(0, -1)
    return (lambda a, z: Q(a, c, z)), qv(-1, 0), qv(0, 1)


def karakoy_sign(g, side, c, a_mid):
    """The yellow KARAKÖY band: a yellow box on the dark floor band, black channel letters, the white ferry square
    at the left end and the navy square at the right end."""
    w, h, zc = 5.4, 0.62, (Z_G + Z_B) / 2
    o, right, out = face_frame(side, c)
    sgn = -1 if side in "ne" else 1        # +a runs to the viewer's right on s / w faces
    a0, a1 = a_mid - w / 2, a_mid + w / 2
    d = 0.1
    if side in "ns":
        tt = c + (-d if side == "n" else d)
        qbox(g, min(c, tt), max(c, tt), a0, a1, zc - h / 2, zc + h / 2, "yellow", 1.1, None, skip="u")
    else:
        ll = c + (-d if side == "w" else d)
        qbox(g, a0, a1, min(c, ll), max(c, ll), zc - h / 2, zc + h / 2, "yellow", 1.1, None, skip="u")
    # squares: the viewer's left / right ends
    left_a = a1 if sgn < 0 else a0
    right_a = a0 if sgn < 0 else a1
    sq = h - 0.06
    for a_edge, rect, inward in ((left_a, "sq_sh", -sgn), (right_a, "sq_ibb", sgn)):
        lo, hi = sorted((a_edge, a_edge - inward * sq))
        qlm(g, side, c, lo, hi, zc - sq / 2, zc + sq / 2, rect, off=d + 0.012)
    oo = o(a_mid, zc)
    oo = (oo[0] + out[0] * (d + 0.01), oo[1] + out[1] * (d + 0.01), zc)
    lm_lib.text_faces(g, "KARAKÖY", oo, right, (0, 0, 1), 0.44, "black", depth=0.04, size_w=w - 2 * sq - 0.5)


def porthole(g, side, c, a, zc, r=0.62):
    """Round window with a dark rim (the terminal's upper floor, refs 01, 04)."""
    o, right, out = face_frame(side, c)
    ctr = o(a, zc)
    for rr, off, sw, sh in ((r + 0.14, 0.025, "metal", 0.9), (r, 0.045, "glass", 1.15)):
        ring = [(ctr[0] + right[0] * rr * math.cos(2 * math.pi * i / 24) + out[0] * off,
                 ctr[1] + right[1] * rr * math.cos(2 * math.pi * i / 24) + out[1] * off,
                 zc + rr * math.sin(2 * math.pi * i / 24)) for i in range(24)]
        g.face(ring, sw, out, (CH, Z_R), sh)


def louvres(g, side, c, a0, a1, z0, z1):
    """The silver square-grid louvre band (refs 01, 03, 05): grid panels about 1.5 m wide in a steel frame."""
    qwall(g, side, c, a0 - 0.1, a1 + 0.1, z0 - 0.1, z1 + 0.1, "steel", 0.85, off=0.015)
    n = max(1, round((a1 - a0) / 1.5))
    for i in range(n):
        p0 = a0 + (a1 - a0) * i / n + 0.04
        p1 = a0 + (a1 - a0) * (i + 1) / n - 0.04
        qlm(g, side, c, p0, p1, z0, z1, "louvre", off=0.03, shade=1.05)


def tree_column(g, col, t, l, sd_l, fork_t=0):
    """The terminal's steel 'tree' column: a trunk forking into three branches under the roof."""
    zf = 3.7
    bar(g, Q(t, l, CH), Q(t, l, zf), 0.3, 0.3, "steel", 1.0, (CH, Z_R))
    forks = ((-1.6, 0.0), (1.6, 0.0), (0.0, sd_l * 1.9)) if not fork_t else ((0.0, -1.7), (0.0, 1.7), (fork_t * 1.2, 0.0))
    for dt, dl in forks:
        bar(g, Q(t, l, zf - 0.1), Q(t + dt, l + dl, Z_R), 0.17, 0.17, "steel", 1.0, (CH, Z_R))
    c = Q(t, l, 0)
    col.box(c[:2], PU, 0.15, 0.15, CH - 0.5, zf)


def terminal(g, col):
    t0, t1, l0, l1 = TERM
    zr = (CH, Z_R + 0.4)
    # ground floor shell, the dark floor band, the upper floor (closed west part), the café box on the terrace
    qbox(g, t0 + 1.8, t1, l0, l1, CH, Z_G, "rust", 0.95, zr, skip="ut")
    qbox(g, t0, t0 + 1.8, l0, -6.4, CH, Z_G, "rust", 0.95, zr, skip="utz")
    qbox(g, t0, t0 + 1.8, 1.6, l1, CH, Z_G, "rust", 0.95, zr, skip="utz")
    qbox(g, t0, t1, l0, l1, Z_G, Z_B, "metal", 0.95, zr, skip="u")
    qbox(g, t0 + 0.2, t1 - 0.2, l0, 3.0, Z_B, Z_U, "rust", 0.97, zr, skip="u")
    qbox(g, t0 + 2.4, t1 - 2.4, 3.0, 9.0, Z_B, Z_U - 0.3, "glassLit", 1.0, zr, skip="u")
    # entrance (north face, towards the stem): an open dark portal between the two brick pylons (ref 02)
    g.face([Q(t0, -6.4, Z_G - 0.02), Q(t0 + 1.8, -6.4, Z_G - 0.02), Q(t0 + 1.8, 1.6, Z_G - 0.02),
            Q(t0, 1.6, Z_G - 0.02)], "metal", (0, 0, -1), zr, 0.6)
    qwall(g, "n", t0 + 1.8, -6.4, 1.6, CH, Z_G, "metal", 0.32, off=0.01)
    for a, sd_l in ((-6.4, 1), (1.6, -1)):
        g.face([Q(t0, a, CH), Q(t0 + 1.8, a, CH), Q(t0 + 1.8, a, Z_G), Q(t0, a, Z_G)], "rust", qv(0, sd_l), zr, 0.7)
    # north face, ground: grey door, the two pylons with the orange İSKELESİ signs, the glazed waiting room
    qwall(g, "n", t0, -12.8, -11.2, CH, 2.7, "steel", 0.95, off=0.02)
    qwall(g, "n", t0, 4.2, 12.6, CH + 0.4, Z_G - 0.5, "glassLit", 1.0, off=0.02)
    for a in (6.3, 8.4, 10.5):
        qwall(g, "n", t0, a - 0.06, a + 0.06, CH + 0.4, Z_G - 0.5, "steel", 0.9, off=0.04)
    for am in (-7.8, 3.0):   # the orange signs, wider than the pylons as in ref 02
        qlm(g, "n", t0, am - 1.95, am + 1.95, 3.0, 3.0 + 3.9 * 32 / 248, "iskele", off=0.04, shade=1.1)
    # south face (ferry side): boarding gate, grey panels
    qwall(g, "s", t1, 2.5, 8.5, CH, 3.2, "glass", 0.6, off=0.02)
    for a0_, a1_ in ((-13.0, -10.6), (-6.0, -3.6), (10.0, 12.4)):
        qwall(g, "s", t1, a0_, a1_, CH, 3.6, "steel", 1.0, off=0.02)
    # west end (to the bridge): a grey door band, east end: the glazed waiting room
    qwall(g, "w", l0, t0 + 2.8, t0 + 4.6, CH, 2.7, "steel", 0.95, off=0.02)
    qwall(g, "w", l0, t1 - 4.6, t1 - 2.8, CH, 2.7, "steel", 0.95, off=0.02)
    qwall(g, "e", l1, t0 + 0.8, t1 - 0.8, CH + 0.4, Z_G - 0.5, "glassLit", 1.0, off=0.02)
    # upper floor: louvres and portholes (refs 01, 04, 05)
    louvres(g, "n", t0 + 0.2, -14.6, -7.1, Z_B + 0.3, Z_U - 0.25)
    for a in (-5.6, -2.6):
        porthole(g, "n", t0 + 0.2, a, (Z_B + Z_U) / 2)
    louvres(g, "s", t1 - 0.2, -7.6, 2.6, Z_B + 0.3, Z_U - 0.25)
    for a in (-12.2, -9.2):
        porthole(g, "s", t1 - 0.2, a, (Z_B + Z_U) / 2)
    for a in (t0 + 3.2, t1 - 3.2):
        porthole(g, "w", l0, a, (Z_B + Z_U) / 2)
    # the open terrace: glass balustrade round its edge
    for a, b in (((t0 + 0.1, 3.0), (t0 + 0.1, l1 - 0.1)), ((t0 + 0.1, l1 - 0.1), (t1 - 0.1, l1 - 0.1)),
                 ((t1 - 0.1, l1 - 0.1), (t1 - 0.1, 3.0))):
        pa_, pb_ = Q(a[0], a[1], Z_B), Q(b[0], b[1], Z_B)
        g.face([pa_, pb_, (pb_[0], pb_[1], Z_B + 1.1), (pa_[0], pa_[1], Z_B + 1.1)], "glass", qv(-1, 0), zr, 1.25)
        g.face([pb_, pa_, (pa_[0], pa_[1], Z_B + 1.1), (pb_[0], pb_[1], Z_B + 1.1)], "glass", qv(1, 0), zr, 1.1)
        bar(g, (pa_[0], pa_[1], Z_B + 1.12), (pb_[0], pb_[1], Z_B + 1.12), 0.06, 0.06, "steel", 1.0, zr, 2)
    # roof: thin dark slab with a lighter soffit, far overhangs at both ends
    rt0, rt1, rl0, rl1 = t0 - 4.4, t1 + 2.2, -20.5, 20.5
    qbox(g, rt0, rt1, rl0, rl1, Z_R - 0.1, Z_R + 0.5, "metal", 1.0, zr, skip="u")      # thick dark edge (ref 03)
    g.face([Q(rt0, rl0, Z_R - 0.1), Q(rt1, rl0, Z_R - 0.1), Q(rt1, rl1, Z_R - 0.1), Q(rt0, rl1, Z_R - 0.1)], "steel",
           (0, 0, -1), zr, 0.85)
    for t in (t0 - 0.8, t1 + 0.8):                 # west end: two columns, clear of the KARAKÖY band between them
        tree_column(g, col, t, -18.2, -1)
    for t in (t0 + 0.6, (t0 + t1) / 2, t1 - 0.6):
        tree_column(g, col, t, 16.6, 1)
    for l in (-13.0, -10.5, 5.6, 9.6):             # the entrance canopy's row (ref 02), clear of the İSKELESİ signs
        tree_column(g, col, t0 - 3.1, l, 0, fork_t=-1)
    # the signs: KARAKÖY on the north band (above the entrance), the south band and the west end
    karakoy_sign(g, "n", t0, -2.4)
    karakoy_sign(g, "s", t1, -5.0)
    karakoy_sign(g, "w", l0, (t0 + t1) / 2)
    # Istanbulkart machines by the entrance (blue cabinets with a screen)
    for a in (-10.2, 5.4):
        qbox(g, t0 - 0.75, t0 - 0.25, a - 0.4, a + 0.4, CH, CH + 1.75, "blue", 1.0, zr, skip="u")
        qwall(g, "n", t0 - 0.75, a - 0.25, a + 0.25, CH + 1.0, CH + 1.45, "screen", 1.2, off=0.01)
        c = Q(t0 - 0.5, a, 0)
        col.box(c[:2], PU, 0.25, 0.4, CH - 0.5, CH + 1.75)
    # collision: the building (its entrance recess left open), the café / terrace are out of reach
    for (ta, tb, la, lb) in ((t0 + 1.8, t1, l0, l1), (t0, t0 + 1.8, l0, -6.4), (t0, t0 + 1.8, 1.6, l1)):
        c = Q((ta + tb) / 2, (la + lb) / 2, 0)
        col.box(c[:2], PU, (tb - ta) / 2 - 0.05, (lb - la) / 2 - 0.05, CH - 0.5, Z_G)


def pier(g, col):
    """Stem and head: concrete deck at the old pier top, dark faces to the water, black tyre fenders, bollards,
    dark grey railings round the head (a closed gate at the gangway)."""
    h0, h1, hl0, hl1 = HEAD
    zr = (WATER - 1, CH)
    # stem
    for ta, tb in segs(-0.8, h0 + 0.5, 10.0):
        g.face([Q(ta, -6.0, CH), Q(tb, -6.0, CH), Q(tb, 6.0, CH), Q(ta, 6.0, CH)], "concrete", (0, 0, 1), zr, 0.97)
        for l, d in ((-6.0, -1), (6.0, 1)):
            g.face([Q(ta, l, WATER - 0.4), Q(tb, l, WATER - 0.4), Q(tb, l, CH), Q(ta, l, CH)], "metal", qv(0, d), zr,
                   1.0)
    # head deck + its faces
    for la, lb in segs(hl0, hl1, 10.5):
        g.face([Q(h0, la, CH), Q(h1, la, CH), Q(h1, lb, CH), Q(h0, lb, CH)], "concrete", (0, 0, 1), zr, 0.97)
    qbox(g, h0, h1, hl0, hl1, WATER - 0.4, CH, "metal", 1.0, zr, skip="ut")
    # a darker waterline band round the head
    for side, c, a0, a1 in (("s", h1, hl0, hl1), ("w", hl0, h0, h1), ("e", hl1, h0, h1)):
        qwall(g, side, c, a0, a1, WATER - 0.4, WATER + 0.35, "metal", 0.8, off=0.01, zr=zr)
    for side, c, a0, a1 in (("n", h0, hl0, -6.0), ("n", h0, 6.0, hl1)):
        qwall(g, side, c, a0, a1, WATER - 0.4, WATER + 0.35, "metal", 0.8, off=0.01, zr=zr)
    # tyre fenders (6-sided rings seen from the sea, hung on the deck edge)
    def tyre(side, c, a):
        o, right, out = face_frame(side, c)
        ctr = o(a, -0.25)
        r0, r1 = 0.42, 0.2
        pts = lambda r, off: [(ctr[0] + right[0] * r * math.cos(2 * math.pi * i / 6) + out[0] * off,
                               ctr[1] + right[1] * r * math.cos(2 * math.pi * i / 6) + out[1] * off,
                               -0.25 + r * math.sin(2 * math.pi * i / 6)) for i in range(6)]
        ro, ri, rb = pts(r0, 0.34), pts(r1, 0.34), pts(r0, 0.02)
        for i in range(6):
            j = (i + 1) % 6
            g.face([ri[i], ri[j], ro[j], ro[i]], "black", out, (-1, 0.3), 1.0)
            a_ = 2 * math.pi * (i + 0.5) / 6
            n = (right[0] * math.cos(a_), right[1] * math.cos(a_), math.sin(a_))
            g.face([rb[i], rb[j], ro[j], ro[i]], "black", n, (-1, 0.3), 0.85)
    for i in range(18):
        tyre("s", h1, hl0 + 1.5 + i * (hl1 - hl0 - 3.0) / 17)
    for i in range(6):
        tyre("w", hl0, h0 + 1.5 + i * (h1 - h0 - 3.0) / 5)
        tyre("e", hl1, h0 + 1.5 + i * (h1 - h0 - 3.0) / 5)
    # bollards on the edge outside the railing
    for l in (-17.0, -9.0, 0.0, 10.0, 17.0):
        c = Q(h1 - 0.35, l, 0)
        cyl(g, c[0], c[1], CH, CH + 0.5, 0.17, 6, "black", r1=0.14, top=False, zr=(CH, CH + 0.6))
        cyl(g, c[0], c[1], CH + 0.5, CH + 0.6, 0.24, 6, "black", zr=(CH, CH + 0.6))
    # railings: dark grey fence panels (two-sided) on posts, round the head; a closed gate at the gangway
    lines = [((h0 + 0.3, hl0 + 0.5), (h1 - 0.7, hl0 + 0.5)), ((h1 - 0.7, hl0 + 0.5), (h1 - 0.7, hl1 - 0.5)),
             ((h1 - 0.7, hl1 - 0.5), (h0 + 0.3, hl1 - 0.5)), ((h0 + 0.3, hl0 + 0.5), (h0 + 0.3, -5.75)),
             ((h0 + 0.3, 5.75), (h0 + 0.3, hl1 - 0.5)),
             ((0.9, -5.75), (h0 + 0.3, -5.75)), ((0.9, 5.75), (h0 + 0.3, 5.75))]     # the stem (kit rails dropped)
    for (ta, la), (tb, lb) in lines:
        n = max(1, round(math.dist((ta, la), (tb, lb)) / 3.0))
        for i in range(n):
            p0 = (ta + (tb - ta) * i / n, la + (lb - la) * i / n)
            p1 = (ta + (tb - ta) * (i + 1) / n, la + (lb - la) * (i + 1) / n)
            a_, b_ = Q(p0[0], p0[1], CH), Q(p1[0], p1[1], CH)
            lm2(g, [a_, b_, (b_[0], b_[1], CH + 1.1), (a_[0], a_[1], CH + 1.1)], RECTS["bars"], 0.95, True)
            q0 = Q(p0[0], p0[1], 0)
            cyl(g, q0[0], q0[1], CH, CH + 1.2, 0.05, 4, "metal", top=True, zr=(CH, CH + 1.2))
        c = Q((ta + tb) / 2, (la + lb) / 2, 0)
        u = (Vector(Q(tb, lb, 0)[:2]) - Vector(Q(ta, la, 0)[:2]))
        col.box(c[:2], tuple(u.normalized()), u.length / 2, 0.12, CH - 0.6, CH + 1.15)
    # the pier root on Rıhtım Cd: the base road has a gap to the sea there (the old pier covered it); a cobble patch
    # 1.5 cm under the road closes it (the road wins where they overlap), with a collision slab level with the road
    zp_ = 0.235
    for ta, tb in segs(-26.9, -21.9, 3.0):
        for la, lb in segs(-4.5, 1.3, 3.0):
            tile_quad(g, [Q(ta, la, zp_), Q(tb, la, zp_), Q(tb, lb, zp_), Q(ta, lb, zp_)], "cobble", (tb - ta) / 4.0,
                      (lb - la) / 4.0, 0.95)
    c = Q(-24.4, -1.6, 0)
    col.box(c[:2], PU, 2.5, 2.9, -1.0, 0.25)
    # deck collision: the stem and the head (the old pier top was solid from -3 up to the deck)
    c = Q((h0 + 0.5 - 0.8) / 2, 0, 0)
    col.box(c[:2], PU, (h0 + 0.5 + 0.8) / 2, 6.0, -3.0, CH)
    c = Q((h0 + h1) / 2, (hl0 + hl1) / 2, 0)
    col.box(c[:2], PU, (h1 - h0) / 2, (hl1 - hl0) / 2, -3.0, CH)


def vapur(g, col):
    """A classic Şehir Hatları ferry moored along the head's sea face (refs 07, 08): black hull with an orange line,
    white two-deck superstructure with rows of square windows, open promenades at the ends with lifebuoys, the
    wheelhouse, the cream funnel with its black top and red emblem, the awning over the aft sun deck, two buff masts,
    the Turkish flag; a gangway to the pier."""
    tc, lc = HEAD[1] + 0.9 + 4.8, 2.0            # centre (t, l); the length runs along l, the bow to the east
    V = lambda x, y, z: Q(tc + y, lc + x, z)     # x along the ship, y across (+ = out to sea)
    vx = lambda a, b, c=0.0: qv(b, a, c)
    zr = (WATER - 0.2, 15.0)
    xs = [-25.0, -22.0, -17.0, 17.0, 22.0, 25.0]
    hb = [1.2, 3.8, 4.8, 4.8, 3.8, 1.2]
    sheer = {-25.0: 1.7, -22.0: 1.25, -17.0: 1.0, 17.0: 1.0, 22.0: 1.25, 25.0: 1.7}
    zb, zl = WATER - 0.15, 0.55                  # hull bottom at the water, top of the black hull
    for side in (-1, 1):
        for (xa, ha), (xb, hb_) in zip(zip(xs, hb), zip(xs[1:], hb[1:])):
            pa_, pb_ = V(xa, side * ha, 0), V(xb, side * hb_, 0)
            d = Vector(pb_[:2]) - Vector(pa_[:2])
            n2 = Vector((d.y, -d.x)).normalized()
            if n2.dot(Vector(qv(side, 0)[:2])) < 0:
                n2 = -n2
            nrm = (n2.x, n2.y, 0.0)
            g.face([(*pa_[:2], zb), (*pb_[:2], zb), (*pb_[:2], zl), (*pa_[:2], zl)], "black", nrm, zr, 1.0)
            g.face([(*pa_[:2], zl), (*pb_[:2], zl), (*pb_[:2], zl + 0.22), (*pa_[:2], zl + 0.22)], "orange", nrm, zr, 1.0)
            g.face([(*pa_[:2], zl + 0.22), (*pb_[:2], zl + 0.22), (*pb_[:2], sheer[xb]), (*pa_[:2], sheer[xa])], "white",
                   nrm, zr, 1.0)
    for x, h in ((-25.0, 1.2), (25.0, 1.2)):     # the blunt ends
        g.face([V(x, -h, zb), V(x, h, zb), V(x, h, 1.7), V(x, -h, 1.7)], "black", vx(1 if x > 0 else -1, 0), zr, 0.9)
    # main deck
    deck = [V(x, -h, 0.75) for x, h in zip(xs, hb)] + [V(x, h, 0.75) for x, h in zip(xs[::-1], hb[::-1])]
    g.face(deck, "wood_mid", (0, 0, 1), zr, 0.9)
    # superstructure: main saloon (deck 1) and upper saloon (deck 2)
    for x0, x1, y, z0, z1 in ((-18.0, 18.0, 4.4, 0.75, 3.0), (-15.5, 15.5, 4.2, 3.0, 5.2)):
        for side in (-1, 1):
            g.face([V(x0, side * y, z0), V(x1, side * y, z0), V(x1, side * y, z1), V(x0, side * y, z1)], "white",
                   vx(0, side), zr, 1.0)
            n = int((x1 - x0 - 2.0) / 1.25)
            for i in range(n):
                xa = x0 + 1.0 + i * 1.25 + 0.25
                if z0 < 1 and -1.0 < xa < 1.5:
                    continue                         # the gangway door amidships
                g.face([V(xa, side * (y + 0.02), z0 + 0.95), V(xa + 0.75, side * (y + 0.02), z0 + 0.95),
                        V(xa + 0.75, side * (y + 0.02), z0 + 1.65), V(xa, side * (y + 0.02), z0 + 1.65)], "glass",
                       vx(0, side), zr, 0.75)
        for x in (x0, x1):
            g.face([V(x, -y, z0), V(x, y, z0), V(x, y, z1), V(x, -y, z1)], "white", vx(1 if x > 0 else -1, 0), zr, 0.95)
            for yy in (-2.6, -0.6, 1.4):
                g.face([V(x + (0.02 if x > 0 else -0.02), yy, z0 + 0.95), V(x + (0.02 if x > 0 else -0.02), yy + 1.2,
                        z0 + 0.95), V(x + (0.02 if x > 0 else -0.02), yy + 1.2, z0 + 1.65),
                        V(x + (0.02 if x > 0 else -0.02), yy, z0 + 1.65)], "glass", vx(1 if x > 0 else -1, 0), zr, 0.75)
        g.face([V(x0, -y, z1), V(x1, -y, z1), V(x1, y, z1), V(x0, y, z1)], "white", (0, 0, 1), zr, 1.0)
    # the gangway door amidships (pier side) and the gangway
    g.face([V(-1.0, -4.42, 0.75), V(1.5, -4.42, 0.75), V(1.5, -4.42, 2.6), V(-1.0, -4.42, 2.6)], "metal", vx(0, -1), zr,
           0.8)
    ga, gbx = V(0.25, -4.4, 0.8), Q(HEAD[1] - 0.6, lc + 0.25, CH + 0.02)
    bar(g, gbx, ga, 1.4, 0.12, "steel", 1.0, zr)
    for dx in (-0.7, 0.7):
        a_, b_ = Q(HEAD[1] - 0.6, lc + 0.25 + dx, CH + 1.0), V(0.25 + dx, -4.4, 1.8)
        bar(g, a_, b_, 0.05, 0.05, "white", 1.0, zr)
    # open promenade railings at the ends of both decks, lifebuoys on them
    for z, xa, xb, ya in ((3.0, -18.0, 18.0, 4.3), (5.2, -15.5, 15.5, 4.1)):
        for side in (-1, 1):
            pa_, pb_ = V(xa, side * ya, z + 1.0), V(xb, side * ya, z + 1.0)
            bar(g, pa_, pb_, 0.07, 0.07, "white", 1.05, zr, 2)
    for side in (-1, 1):                         # the row of red / white lifebuoys on the upper-deck rail
        for k in range(7):                       # clear of the wheelhouse
            x = -13.6 + k * 3.9
            facing(g, V(x, side * 4.14, 5.72), vx(0, side), 0.62, 0.62, "buoy", 1.05)
    # sun deck: wheelhouse forward, the funnel on its buff casing amidships, the awning aft
    g.face([V(9.5, -3.4, 5.2), V(15.0, -3.4, 5.2), V(15.0, 3.4, 5.2), V(9.5, 3.4, 5.2)], "wood_mid", (0, 0, 1), zr, 0.9)
    for (x0, x1, y, z0, z1, sw) in ((10.5, 14.5, 3.0, 5.2, 7.2, "white"), (-4.0, 2.0, 2.4, 5.2, 6.5, "mustard")):
        for side in (-1, 1):
            g.face([V(x0, side * y, z0), V(x1, side * y, z0), V(x1, side * y, z1), V(x0, side * y, z1)], sw, vx(0, side),
                   zr, 1.0)
        for x in (x0, x1):
            g.face([V(x, -y, z0), V(x, y, z0), V(x, y, z1), V(x, -y, z1)], sw, vx(1 if x == x1 else -1, 0), zr, 0.95)
        g.face([V(x0, -y, z1), V(x1, -y, z1), V(x1, y, z1), V(x0, y, z1)], sw, (0, 0, 1), zr, 1.0)
    for side in (-1, 1):                          # wheelhouse windows all round
        g.face([V(10.8, side * 3.02, 6.2), V(14.2, side * 3.02, 6.2), V(14.2, side * 3.02, 6.95),
                V(10.8, side * 3.02, 6.95)], "glass", vx(0, side), zr, 0.7)
    g.face([V(14.52, -2.7, 6.2), V(14.52, 2.7, 6.2), V(14.52, 2.7, 6.95), V(14.52, -2.7, 6.95)], "glass", vx(1, 0), zr,
           0.7)
    fc = V(-1.0, 0.0, 0)
    ring = lambda rx, ry, z: [(fc[0] + vx(1, 0)[0] * rx * math.cos(2 * math.pi * i / 8) + vx(0, 1)[0] * ry *
                               math.sin(2 * math.pi * i / 8),
                               fc[1] + vx(1, 0)[1] * rx * math.cos(2 * math.pi * i / 8) + vx(0, 1)[1] * ry *
                               math.sin(2 * math.pi * i / 8), z) for i in range(8)]
    for (za, zb_, sw) in ((6.5, 9.2, "cream"), (9.2, 9.9, "black")):
        ra, rb = ring(1.5, 1.05, za), ring(1.45, 1.0, zb_)
        for i in range(8):
            j = (i + 1) % 8
            a_ = 2 * math.pi * (i + 0.5) / 8
            n = (vx(1, 0)[0] * math.cos(a_) + vx(0, 1)[0] * math.sin(a_),
                 vx(1, 0)[1] * math.cos(a_) + vx(0, 1)[1] * math.sin(a_), 0)
            g.face([ra[i], ra[j], rb[j], rb[i]], sw, n, zr, 1.0)
    g.face(ring(1.45, 1.0, 9.9), "black", (0, 0, 1), zr, 0.6)
    for side in (-1, 1):                          # the funnel roundel (stand-in mark) and the name on the bridge
        facing(g, V(-1.0, side * 1.09, 8.0), vx(0, side), 1.0, 1.0, "funnel", 1.05)
        facing(g, V(12.5, side * 3.04, 5.78), vx(0, side), 2.3, 0.51, "vname", 1.05)
    # aft sun deck awning on posts
    g.face([V(-15.0, -4.0, 7.4), V(-6.5, -4.0, 7.4), V(-6.5, 4.0, 7.4), V(-15.0, 4.0, 7.4)], "metal", (0, 0, 1), zr, 1.0)
    g.face([V(-15.0, -4.0, 7.38), V(-6.5, -4.0, 7.38), V(-6.5, 4.0, 7.38), V(-15.0, 4.0, 7.38)], "metal", (0, 0, -1),
           zr, 0.7)
    for x in (-14.6, -10.8, -6.9):
        for y in (-3.7, 3.7):
            a_ = V(x, y, 5.2)
            cyl(g, a_[0], a_[1], 5.2, 7.38, 0.05, 4, "white", top=False, zr=zr)
    # masts (buff), the Turkish flag on the aft one
    for x, h in ((12.6, 15.5), (-10.5, 14.0)):
        a_ = V(x, 0.0, 7.2 if x > 0 else 7.4)
        cyl(g, a_[0], a_[1], a_[2], h, 0.17, 6, "mustard", r1=0.08, zr=zr)
    fl0, fl1 = V(-10.5, 0.0, 0), V(-12.6, 0.0, 0)
    lm2(g, [(fl0[0], fl0[1], 12.5), (fl1[0], fl1[1], 12.5), (fl1[0], fl1[1], 13.9), (fl0[0], fl0[1], 13.9)],
        RECTS["flag"], 1.0, True)
    # collision: the hull (in the water, out of the car's reach; kept for the camera)
    c = V(0, 0, 0)
    col.box(c[:2], tuple(Vector(vx(1, 0)[:2]).normalized()), 24.0, 4.6, WATER - 1.0, 5.2)


def gulls(g):
    """A few seagulls wheeling over the pier and the terminal (ref 09): two-sided alpha cards."""
    r = random.Random(7)
    for _ in range(7):
        t, l, z = r.uniform(4.0, 62.0), r.uniform(-22.0, 26.0), r.uniform(9.0, 16.0)
        a = r.uniform(0.0, 2 * math.pi)
        facing(g, Q(t, l, z), (math.cos(a), math.sin(a)), 1.15, 0.58, "gull", 1.1, two_sided=True)


def iskele(col):
    g = G(ao=True)
    pier(g, col)
    terminal(g, col)
    gulls(g)
    gv = G(ao=True)
    vapur(gv, col)
    return g, gv


# ---------------------------------------------------------------- main
def objects():
    vis, colc, far = lm_lib.new_scene()
    col = Col()
    out = []
    eg, egb = edge(col)
    egb.merge(eg, lambda v: v)
    out.append(("lmx_galata_koprusu_edge", egb))
    lg, lgb = lower(col)
    lgb.merge(lg, lambda v: v)
    out.append(("lmx_galata_koprusu_lower", lgb))
    ag, n_ang = anglers()
    out.append(("lmx_galata_koprusu_anglers", ag))
    tg, tgb = towers()
    tgb.merge(tg, lambda v: v)
    out.append(("lmx_galata_koprusu_towers", tgb))
    out.append(("lmx_galata_koprusu_tram", tram(col)))
    out.append(("lmx_galata_koprusu_deck", deck(col)))
    coli = Col()
    ig, iv = iskele(coli)
    out.append(("lmx_karakoy_iskele", ig))
    out.append(("lmx_karakoy_iskele_vapur", iv))
    tot = 0
    for name, g in out:
        me = lm_lib.to_mesh(g, name)
        lm_lib.add_mesh(vis, name, me)
        t = sum(len(p.vertices) - 2 for p in me.polygons)
        tot += t
        print(f"VIS {name}: {t} tris")
    lm_lib.add_mesh(colc, "COL_landmarks_galata_koprusu", col.mesh("COL_landmarks_galata_koprusu"))
    lm_lib.add_mesh(colc, "COL_landmarks_karakoy_iskele", coli.mesh("COL_landmarks_karakoy_iskele"))
    print(f"VIS total {tot} tris, anglers {n_ang}, collision pieces {len(col.f) // 6} + {len(coli.f) // 6}")
    return vis, colc, far


def main():
    objects()
    m = P(LS * 0.5, 0, 0)
    bridge_poly = [P(-2, -17.2, 0)[:2], P(LS + 22, -17.2, 0)[:2], P(LS + 22, 17.2, 0)[:2], P(-2, 17.2, 0)[:2]]
    # the old pier, head, terminal and vapur (its pieces start on the stem; the quay edge east and west of the root
    # keeps its own collision)
    pier_poly = [Q(t, l, 0)[:2] for t, l in ((0.3, -6.5), (0.3, 6.5), (3.5, 6.5), (3.5, 46.0), (68.0, 46.0),
                                               (68.0, -32.0), (3.5, -32.0), (3.5, -6.5))]
    r2 = lambda poly: [[round(v, 2) for v in p] for p in poly]
    bq = lambda s0, s1, l0, l1: r2([P(s0, l0, 0)[:2], P(s1, l0, 0)[:2], P(s1, l1, 0)[:2], P(s0, l1, 0)[:2]])
    pq = lambda t0, t1, l0, l1: r2([Q(t0, l0, 0)[:2], Q(t1, l0, 0)[:2], Q(t1, l1, 0)[:2], Q(t0, l1, 0)[:2]])
    rail_kit = ["K_quay_rail", "K_lamp_street", "K_fisherman", "K_bait_bucket", "K_bench"]
    dress_clear = [
        # the bridge railings: kit rails / lamps / anglers / buckets / benches stood in the rebuilt balustrade line
        {"poly": bq(21.0, 181.0, -16.95, -13.4), "kinds": rail_kit},
        {"poly": bq(21.0, 181.0, 13.4, 16.95), "kinds": rail_kit},
        # the pier stem's teal rails (own grey bar fences now) and the angler / benches blocking the stem's mouth
        {"poly": pq(0.8, 31.0, -6.4, -5.2), "kinds": ["K_quay_rail"]},
        {"poly": pq(0.8, 31.0, 5.2, 6.4), "kinds": ["K_quay_rail"]},
        {"poly": pq(-3.0, 2.8, -6.9, 6.9), "kinds": ["K_fisherman", "K_bait_bucket", "K_bench"]},
        # the view corridor from Rıhtım Cd. to the terminal: plaza trees and a lamp on the sightlines
        {"poly": pq(-22.0, -1.0, -8.0, 7.0), "kinds": ["K_tree", "K_lamp_street"]},
        {"poly": pq(-18.5, -13.5, -18.0, -13.5), "kinds": ["K_tree"]},
    ]
    face_clear = [
        # the bridge foot: the flared sidewalk islands over both carriageway mouths (the road runs on under them);
        # median_nose() closes the median instead
        {"object": "city_sidewalk", "poly": bq(8.0, 18.75, -10.8, 10.8), "vertical": False},
        # and their kerb collision, or the car bumps over islands that are no longer drawn
        {"object": "COL_sidewalk", "poly": bq(8.0, 18.75, -10.8, 10.8), "vertical": False},
    ]
    # under the bascule span: the land's sloped edges and the quay wall, including the U-turn tip's end wall across the
    # deck at s 188..194, so the sea shows under the leaves (their soffit closes the underside, the deck tops stay)
    span_poly = bq(SPAN[0] + 0.3, SPAN[1] - 0.3, -17.6, 17.6)
    face_clear += [{"object": "city_land", "poly": span_poly, "vertical": False},
                   {"object": "city_quay_wall", "poly": span_poly, "vertical": False}]
    patch = {
        "replace": ["lm_galata_koprusu", "lm_eminonu_works", "lm_karakoy_iskele", "lm_karakoy_iskele_head",
                    "lm_karakoy_iskele_pier", "lm_karakoy_iskele_vapur"],
        "col_clear": [r2(bridge_poly), r2(pier_poly)],
        "bld_clear": [],
        "far_clear": [],
        "dress_clear": dress_clear,
        "face_clear": face_clear,
        "spots": {"galata_koprusu": [round(m[0], 2), round(m[1], 2)],
                  "karakoy_iskele": [round(v, 2) for v in Q(37.85, 0.0, 0)[:2]]},
    }
    lm_lib.save(GROUP, patch)
    print("SAVED", GROUP)


main()
