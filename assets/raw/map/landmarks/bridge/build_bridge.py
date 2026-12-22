# Galata Köprüsü + Karaköy İskelesi, signature landmarks (group "bridge"), built from scratch:
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" -b --factory-startup --python-exit-code 1 \
#       -P assets/raw/map/landmarks/bridge/build_bridge.py
# Writes bridge.blend (LM_VIS, LM_COL) + patch.json next to this file. Atlas slot 5 comes from make_atlas.py.
#
# The bridge runs from the Karaköy abutment BR0 along BR_D (layout_karakoy): drivable to the U-turn at s = 178, then
# scenery to s = 440 (closed for tram works). Everything is placed in the bridge frame (s along, l across with the
# east side positive, z up). The drivable deck's heights, kerbs, outer sidewalks and collision stay the base map's; this
# file adds:
#   road     the carriageways: the base map's cobbles (with their painted tracks) are dropped (face_clear) and laid
#            again as asphalt at the same height, with lane lines, gullies and manholes; the median likewise becomes the
#            tram's concrete track bed.
#   edge     the deck edge the base map leaves open (its land slopes down from the sidewalk edge and is back-face
#            culled from the deck, so the sea showed under the railing): a stone coping from inside the sidewalk
#            edge to past the railing, the deck fascia under it, the pale blue lattice balustrade with domed posts,
#            the tall swan-neck lamps.
#   lower    the lower level: the waterside promenade (pale blue pipe railing), the fish restaurants from near the
#            Karaköy quay on: name boards on the deck fascia, blade signs across the walk (they face the quay),
#            interiors, awnings, parasols, tables, guests and waiters; the solid substructure at the quay.
#   anglers  the row of anglers along both railings: rods leaning out over the water, lines to the sea, stools,
#            buckets, bait boxes, spare rods propped on the rail.
#   towers   the four control houses of the bascule span (big round arch towards the span, the open balcony storey, the
#            flag banner and the İBB strip as in ref 09, zig-zag stairs, the control cab, horns,
#            flagpoles) on their water-level platforms; the leaf girders.
#   tram     the T1 median: track beds, rails, gunmetal catenary portals and wires, the black ornamental fence.
#   deck     the scenery deck beyond the U-turn (carriageways, sidewalks, median), the closure (jersey barriers
#            round the tip, the "EMİNÖNÜ YOLU KAPALI" sign) and the tram works.
#   iskele   Karaköy İskelesi (Şehir Hatları): the pier, the terminal with its slatted roof soffit, the "KARAKÖY"
#            lettering, waiting passengers, a docked vapur (kabatas/vapur.py). People and small props: life.py.
import json
import math
import os
import random
import sys
from functools import lru_cache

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
sys.path[:0] = [HERE, os.path.join(HERE, "..", "kabatas")]
import life  # noqa: E402
import vapur as V12  # noqa: E402
import cull  # noqa: E402

GROUP = "bridge"
SLOT = 5
RECTS = {   # make_atlas.py
    "lattice": (4, 4, 248, 80), "fence": (260, 4, 120, 80), "flag": (388, 4, 120, 80),
    **{f"board{k}": (4 + 256 * (k % 2), 92 + 48 * (k // 2), 248, 44) for k in range(6)},
    "banner": (4, 240, 248, 188), "ibb_strip": (260, 272, 248, 20),
    "fishhouse": (260, 300, 30, 128), "neon": (298, 300, 108, 72), "menu": (414, 300, 40, 60), "times": (462, 300, 46, 60),
    "cloth": (298, 380, 160, 48),
    "iskele": (4, 432, 248, 32), "sq_sh": (260, 432, 32, 32), "sq_ibb": (300, 432, 32, 32), "metro": (340, 432, 32, 32),
    "funnel": (380, 432, 32, 32), "gull": (420, 432, 48, 24), "t1stop": (4, 470, 240, 36),
    "bars": (252, 472, 96, 36), "louvre": (356, 472, 36, 36),
    "buoy": (400, 472, 32, 32), "vname": (436, 472, 72, 16),
}
NBOARD = 6
BOARD_AWN = ["red", "blue", "oxblood", "green_dark", "turquoise", "mustard"]     # awning colour per board
BOARD_CHAIR = ["oxblood", "fabric_blue", "red", "wood_light", "green", "red"]

BR0, BD, BP = K.BR0, K.BR_D, K.BR_P
LS = K.BR_LEN            # 178: the U-turn centre
WATER = -1.2
F = -1.05                # lower promenade floor
S0 = 20.0                # where the bridge edge leaves the Karaköy quay's fillet
S_END = 440.0            # the scenery deck's end (the old Eminönü works ran to here too)
L_COP0, L_COP1 = 15.95, 16.66      # coping across (inside the sidewalk edge 16.06 -> past the railing)
COP_IN = ((20.0, 15.38), (22.0, 15.46), (24.0, 15.5), (27.0, 15.62), (30.0, 15.7), (34.0, 15.8), (38.0, 15.86), (45.0, 15.92),
          (178.0, 15.92))    # ... its inner edge along s: 4-6 cm inside the base sidewalk's edge, which flares at the quay
L_FAS = 16.62            # deck fascia / restaurant facades
L_PROM = 19.6            # lower promenade outer edge
L_BAL = 16.30            # balustrade centre line (the base map's kit railing stands at 16.28)
TOWERS = ((149.0, 159.0, 1), (205.0, 215.0, -1))   # (s0, s1, +1 = the arch faces +s)
SPAN = (159.0, 205.0)    # bascule span between the tower pairs
REST_NEAR = (26.6, 149.0)
REST_FAR = (215.0, 431.0)
PROM_NEAR = (24.0, 149.0)
FULL = 58.0              # up to here the restaurants are in close view from the quay: guests, waiters, set tables
GUESTS = {1: 100.0, -1: 78.0}   # up to here a few guests, per side (the pier and the ferry route are east)
S_ROAD0, S_ROAD1 = 5.4, 192.6    # the base road replaced along s
ROAD_L = 14.2            # ... and across
S_CUT = 24.0             # the bridge mouth up to here keeps the base road's own triangles (its flared outline)
BASE_TILES = os.path.join(HERE, "..", "_baseline", "public", "map", "besiktas", "tiles")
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
    pts, mid = {}, {}
    for e in d["edges"]:
        if e.get("name") != "Galata Köprüsü":
            continue
        for p in e["pts"]:
            s, l = sl(p[0], -p[2])
            if l < -3.0 and 0 <= s <= LS + 1:
                pts[round(s, 2)] = p[1]
                mid[round(s, 2)] = -l
    return sorted(pts.items()), sorted(mid.items())


PROFILE, MIDDLE = load_profile()


def lane(s):
    """|l| of the carriageways' centre lines at s (they bow out a little); the road is 9.5 m wide."""
    if s >= LS:
        return 8.5
    s = max(s, 14.2)
    for (s0, l0), (s1, l1) in zip(MIDDLE, MIDDLE[1:]):
        if s <= s1:
            return l0 + (l1 - l0) * (s - s0) / max(1e-6, s1 - s0)
    return MIDDLE[-1][1]


def bed(s):
    """Half width of the tram's track bed: 14 cm onto the median kerbs' tops (kerb 0.33 m, face at lane - 4.75)."""
    return lane(s) - 4.75 - 0.33 + 0.14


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


def runs(a, b, step, longest, *fns, tol=0.003):
    """segs(a, b, step) joined into runs of up to `longest` wherever the functions of s stay straight within tol."""
    pts = [a] + [e for _, e in segs(a, b, step)]
    out, i = [], 0
    while i < len(pts) - 1:
        j = i + 1
        while j + 1 < len(pts) and pts[j + 1] - pts[i] <= longest + 1e-6:
            sa, sb = pts[i], pts[j + 1]
            if any(abs(fn(q) - fn(sa) - (fn(sb) - fn(sa)) * (q - sa) / (sb - sa)) > tol for fn in fns for q in pts[i + 1:j + 1]):
                break
            j += 1
        out.append((pts[i], pts[j]))
        i = j
    return out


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


WORLD = life.Fr(0.0, 0.0, 0.0, 0.0, 1.0)      # life.py's frame on the world axes


def bar(g, a, b, w, d, sw, shade=1.0, zr=None, sides=4):
    """Square-section bar a -> b without end caps (sides=2: just the two faces towards +/- the horizontal normal;
    sides=3: a triangular section, for thin pipes)."""
    if sides == 3:
        life.limb(g, WORLD, a, b, (w + d) * 0.52, sw, shade, zr)
        return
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


def cop_in(s):
    if s >= LS - 0.01:
        return L_COP0
    for (a, la), (b, lb) in zip(COP_IN, COP_IN[1:]):
        if s <= b:
            return la + (lb - la) * max(0.0, s - a) / (b - a)
    return COP_IN[-1][1]


def edge(col):
    g, gb = G(ao=True), pale()
    for sd in (-1, 1):
        L = lambda a: sd * a
        tail = TOWERS[1][1]
        for s0, s1 in (runs(S0, TOWERS[0][0], 4.0, 24.0, D, cop_in) + segs(*TOWERS[0][:2], 5.0) + segs(SPAN[0], SPAN[1], 4.6)
                       + segs(SPAN[1], tail, 5.0) + segs(tail, S_END, 25.0)):
            z0, z1 = D(s0), D(s1)
            up = 0.012 if s0 >= LS - 0.01 else 0.035       # a flush stone band, clear of the paving under its edge
            top = (z0 + up, z1 + up)
            c0, c1 = cop_in(s0), cop_in(s1 - 0.02)
            # coping: closes everything from inside the sidewalk edge to past the railing line
            g.face([P(s0, L(c0), top[0]), P(s1, L(c1), top[1]), P(s1, L(L_COP1), top[1]),
                    P(s0, L(L_COP1), top[0])], "stone_light", (0, 0, 1), (z0 - 0.3, z0 + 0.05), 1.0)
            wall_quad(g, s0, s1, L(L_COP1), (z0 - 0.26, z1 - 0.26), top, sd, "stone_light", 0.95,
                      (z0 - 0.4, z0 + 0.1))
            if s0 >= LS - 0.01:          # the scenery sidewalk is lower than the coping: close the step
                wall_quad(g, s0, s1, L(L_COP0), SCN_WALK, top, -sd, "stone_light", 0.9)
            else:
                g.face([P(s0, L(c0), z0 - 0.02), P(s1, L(c1), z1 - 0.02), P(s1, L(c1), top[1]), P(s0, L(c0), top[0])], "stone_light",
                       nv(0, -sd), None, 0.85)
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


def lamp_at(s, far, k):
    return k % 3 == 2 if s > 262 else k % (6 if far else 12) == 5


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
        s += (9.8 if s > 262 else 4.9) if far else 2.45
        k += 1
    posts.append((S_END - 0.3, True, k))
    # plinth and top rail in ~10 m runs (the posts hide the joints), lattice panels between every pair of posts
    joints = [p for i, p in enumerate(posts) if i % 4 == 0 or i == len(posts) - 1]
    for (sa, fa, _), (sb, _, _) in zip(joints, joints[1:]):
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
             skip="u" if far else "ut")
        if not far:
            sbox(gb, s - hw - 0.05, s + hw + 0.05, L(L_BAL - 0.24), L(L_BAL + 0.24), z + 1.22, z + 1.28, "white",
                 1.05, (z - 0.1, z + 1.3), skip="u")
            c = P(s, L(L_BAL), 0)
            cyl(gb, c[0], c[1], z + 1.28, z + 1.44, 0.215, 5, "white", r1=0.115, shade=1.09, zr=(z, z + 1.5))   # dome knob
        if lamp_at(s, far, k):
            lamp(g, s, sd, z, far)
    # collision: the whole railing line on the drivable deck (the kit railing there may be dropped)
    for s0, s1 in segs(S0, LS + 2.0, 6.0):
        c = P((s0 + s1) / 2, L(L_BAL), 0)
        col.box(c[:2], UX, (s1 - s0) / 2 + 0.05, 0.2, min(D(s0), D(s1)) - 0.6, max(D(s0), D(s1)) + 1.2)


def lamp(g, s, sd, z, far):
    """The bridge's tall swan-neck street lamp, standing in the balustrade line, its arm over the sidewalk."""
    L = lambda a: sd * a
    b = P(s, L(L_BAL), z)
    if far:                   # beyond the closed deck: shaft, one bent arm, head
        cyl(g, b[0], b[1], z + 1.0, z + 8.6, 0.12, 4, "steel", r1=0.08, top=False, shade=0.95, zr=(z, z + 9))
        q = [P(s, L(L_BAL), z + 8.5), P(s, L(L_BAL - 0.7), z + 9.4), P(s, L(L_BAL - 1.9), z + 9.35)]
        for a, b_ in zip(q, q[1:]):
            bar(g, a, b_, 0.11, 0.11, "steel", 0.95, (z, z + 9.6), sides=3)
        bar(g, q[-1], P(s, L(L_BAL - 2.6), z + 9.15), 0.42, 0.18, "steel", 0.9, (z, z + 9.6))
        return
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
        for lo, hi, far in ((PROM_NEAR[0], PROM_NEAR[1], False), (REST_FAR[0], REST_FAR[1], True)):
            promenade(g, gb, sd, lo, hi, far)
        # the head of the promenade by the quay: a plain wall, the gate board across the walk
        for s0, s1 in segs(PROM_NEAR[0], REST_NEAR[0], 6.0):
            wall_quad(g, s0, s1, L(L_FAS), F, (D(s0) - 0.86, D(s1) - 0.86), sd, "stone", 0.9, (F, 2.5))
        gate(g, sd)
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
        g.sphere((c[0], c[1], z - 1.08), 0.15, 5 if s < FULL else 4, 3 if s < FULL else 2, "lamp", smooth_=False)


def promenade(g, gb, sd, lo, hi, far):
    """The waterside walk of the lower level: slab, edge face, the white pipe railing."""
    L = lambda a: sd * a
    for s0, s1 in segs(lo, hi, 44.0):
        g.face([P(s0, L(L_FAS), F), P(s1, L(L_FAS), F), P(s1, L(L_PROM), F), P(s0, L(L_PROM), F)], "concrete",
               (0, 0, 1), (WATER, 1.0), 0.95)
        wall_quad(g, s0, s1, L(L_PROM), WATER - 0.3, F, sd, "stone", 0.8, (WATER - 1, F))
    for s_ in (lo, hi):
        g.face([P(s_, L(L_FAS), WATER - 0.3), P(s_, L(L_PROM), WATER - 0.3), P(s_, L(L_PROM), F),
                P(s_, L(L_FAS), F)], "stone", nv(-1 if s_ == lo else 1, 0), (WATER - 1, F), 0.8)
    # white pipe railing: posts + two rails
    step = 8.0 if far else 2.3
    n = max(1, int((hi - lo) / step))
    lr = L(L_PROM - 0.15)
    for i in range(n + 1):
        s = lo + (hi - lo) * i / n
        bar(gb, P(s, lr, F), P(s, lr, F + 1.05), 0.07, 0.07, "white", 1.05, (F, F + 1.1), 2 if far else 3)
    for zz in (F + 0.55, F + 1.02):
        for s0, s1 in segs(lo, hi, 54.0):
            bar(gb, P(s0, lr, zz), P(s1, lr, zz), 0.055, 0.055, "white", 1.05, (F, F + 1.1), sides=3 if not far else 2)


def outward(s0, s1, l, z0, z1, sd):
    """bl, br, tr, tl of an upright quad on the line l as read from the water (from the east +s runs to the left)."""
    a, b = (s1, s0) if sd > 0 else (s0, s1)
    return [P(a, l, z0), P(b, l, z0), P(b, l, z1), P(a, l, z1)]


def box_sign(g, c, n, w, h, name, depth=0.12, shade=1.12):
    """Light box: the atlas face on both sides of a dark case."""
    n = Vector((n[0], n[1], 0.0)).normalized()
    Fb = life.Fr(c[0], c[1], c[2], n.x, n.y)
    life.box(g, Fb, -w / 2 - 0.03, w / 2 + 0.03, -depth / 2, depth / 2, -h / 2 - 0.03, h / 2 + 0.03, "metal", 0.9, "")
    for k in (1, -1):
        q = Fb(0, k * (depth / 2 + 0.015))
        facing(g, (q[0], q[1], c[2]), (n.x * k, n.y * k), w, h, name, shade)


def gate(g, sd):
    """The head of the promenade: two posts, the canvas "BALIK EKMEK" banner and a name board under a striped canopy,
    facing the quay (refs 02, 07)."""
    L = lambda a: sd * a
    s = REST_NEAR[0] + 0.3
    a, b = L_FAS + 0.3, L_PROM - 0.12
    for l in (a, b):
        bar(g, P(s, L(l), F), P(s, L(l), F + 3.5), 0.12, 0.12, "white", 1.0, (F, F + 3.5))
    c = P(s, L((a + b) / 2), 0)
    w = b - a - 0.14
    box_sign(g, (c[0], c[1], F + 3.0), nv(-1, 0), w, w * 44 / 248, "board0" if sd > 0 else "board1")
    facing(g, (c[0], c[1], F + 2.32), nv(-1, 0), 2.2, 0.66, "cloth", 1.05, two_sided=True)
    m = 6
    for i in range(m):          # striped canopy over the gate
        la, lb = a - 0.15 + (b - a + 0.3) * i / m, a - 0.15 + (b - a + 0.3) * (i + 1) / m
        sw = "red" if i % 2 == 0 else "awn_white"
        for ds, up in ((-0.75, 1), (0.75, 1)):
            q = [P(s, L(la), F + 3.75), P(s, L(lb), F + 3.75), P(s + ds, L(lb), F + 3.42), P(s + ds, L(la), F + 3.42)]
            g.face(q, sw, (0, 0, 1), (F + 3, F + 4), 1.0)
            g.face([P(s + ds, L(la), F + 3.24), P(s + ds, L(lb), F + 3.24), P(s + ds, L(lb), F + 3.42), P(s + ds, L(la), F + 3.42)],
                   sw, nv(ds, 0), (F + 3, F + 4), 0.97)
    for ds in (-0.75, 0.75):
        g.face([P(s, L(a - 0.15), F + 3.72), P(s, L(b + 0.15), F + 3.72), P(s + ds, L(b + 0.15), F + 3.39),
                P(s + ds, L(a - 0.15), F + 3.39)], "red", (0, 0, -1), (F + 3, F + 4), 0.6)


def awning(g, s0, s1, sd, za, zb, out, colour, m, inner):
    """Striped awning from the coping out over the tables: top, underside, scalloped-colour valance."""
    L = lambda a: sd * a
    la, lb = L(L_FAS + 0.06), L(L_FAS + out)
    zz = (zb[0] - 0.25, za[0] + 0.05)
    for i in range(m):
        a, b = s0 + (s1 - s0) * i / m, s0 + (s1 - s0) * (i + 1) / m
        z = lambda q, s_: q[0] + (q[1] - q[0]) * (s_ - s0) / (s1 - s0)
        sw = colour if i % 2 == 0 or m == 1 else "awn_white"
        g.face([P(a, la, z(za, a)), P(b, la, z(za, b)), P(b, lb, z(zb, b)), P(a, lb, z(zb, a))], sw, (0, 0, 1), zz, 1.0)
        g.face([P(a, lb, z(zb, a) - 0.2), P(b, lb, z(zb, b) - 0.2), P(b, lb, z(zb, b)), P(a, lb, z(zb, a))], sw, nv(0, sd), zz, 0.98)
        if inner:
            g.face([P(a, L(L_FAS + out - 0.03), z(zb, a) - 0.2), P(b, L(L_FAS + out - 0.03), z(zb, b) - 0.2),
                    P(b, L(L_FAS + out - 0.03), z(zb, b)), P(a, L(L_FAS + out - 0.03), z(zb, a))], sw, nv(0, -sd), zz, 0.7)
    g.face([P(s0, la, za[0] - 0.03), P(s1, la, za[1] - 0.03), P(s1, lb, zb[1] - 0.03), P(s0, lb, zb[0] - 0.03)], colour, (0, 0, -1),
           zz, 0.6)


def dinner(g, s, sd, chair, r, guests):
    """A white-clothed table with two chairs along the walk (none if guests is None) and `guests` people at it."""
    c = P(s, sd * (L_FAS + 1.15), F)
    Ft = life.Fr(c[0], c[1], c[2], *nv(1, 0)[:2])
    life.table_set(g, Ft, "white", food=guests is not None)
    for k, turn in enumerate((0.0, math.pi) if guests is not None else ()):
        Fc = Ft.sub(0, -0.74 if k == 0 else 0.74, 0, turn)
        life.chair_lite(g, Fc, chair)
        if k < guests:
            life.person_lite(g, Fc.sub(0, -0.04), r, "sit")


def bays(g, gb, sd, lo, hi, w, far, b0):
    """Restaurant fronts. Near (drivable part): the open front with the lit room behind white frames, a striped awning
    from the coping out over the tables with the name board as a light box on its front edge, set tables, guests and a
    waiter close to the quay, box signs across the walk between the awnings. Far: board, glazing, awning only."""
    L = lambda a: sd * a
    n = max(1, round((hi - lo) / w))
    w = (hi - lo) / n
    r = random.Random(31 + sd + (5 if far else 0))
    for k in range(n):
        s0, s1 = lo + k * w, lo + (k + 1) * w
        sm = (s0 + s1) / 2
        bi = (b0 + k) % NBOARD          # one board per frontage, never the same as its neighbour
        z0, z1 = D(s0), D(s1)
        zt = (z0 - 0.86, z1 - 0.86)
        rx, ry, rw, rh = RECTS[f"board{bi}"]
        awn = BOARD_AWN[bi]
        column(g, s0, sd, far)
        if k == n - 1:
            column(g, s1, sd, far)
        if far:
            wall_quad(g, s0 + 0.24, s1 - 0.24, L(L_FAS), F, zt, sd, "glassLit" if (k + bi) % 3 else "glassLit2", 1.0, (F, zt[0]))
            bw = 5.4
            bh = bw * rh / rw
            zc = D(sm) - 0.62
            lmq(g, outward(sm - bw / 2, sm + bw / 2, L(L_FAS + 0.06), zc - bh / 2, zc + bh / 2, sd), f"board{bi}", 1.15)
            awning_far = [P(s0 + 0.3, L(L_FAS + 0.05), zt[0] - 0.22), P(s1 - 0.3, L(L_FAS + 0.05), zt[1] - 0.22),
                          P(s1 - 0.3, L(L_FAS + 1.4), zt[1] - 0.62), P(s0 + 0.3, L(L_FAS + 1.4), zt[0] - 0.62)]
            g.face(awning_far, awn, (0, 0, 1), (zt[0] - 0.8, zt[0]), 1.0)
            continue
        # the room: three wide openings between white frames, a low sill
        for i in range(3):
            a, b = s0 + 0.24 + (w - 0.48) * i / 3, s0 + 0.24 + (w - 0.48) * (i + 1) / 3
            za, zb = D(a) - 0.86, D(b) - 0.86
            q = outward(a, b, L(L_FAS), F, za, sd)
            q[2], q[3] = (*q[2][:2], za if sd > 0 else zb), (*q[3][:2], zb if sd > 0 else za)
            u0, u1 = ((0.0, 1.0), (1.0, 0.0), (0.12, 0.88))[(k + i) % 3]
            g.card(q, "int_cafe", nv(0, sd), ((u0, 0), (u1, 0), (u1, 0.92), (u0, 0.92)), 1.3, False)
            if i:
                wall_quad(gb, a - 0.06, a + 0.06, L(L_FAS + 0.02), F, za, sd, "white", 1.0, (F, za))
        wall_quad(gb, s0 + 0.24, s1 - 0.24, L(L_FAS + 0.02), F, F + 0.3, sd, "white", 0.85, (F, zt[0]))
        # awning with the light box on its front edge
        out = 2.25
        za, zb = (z0 - 0.1, z1 - 0.1), (z0 - 0.44, z1 - 0.44)
        awning(g, s0 + 0.36, s1 - 0.36, sd, za, zb, out, awn, 7 if s0 < GUESTS[sd] else 5, s0 < FULL)
        bw = 3.9
        bh = bw * rh / rw
        c = P(sm, L(L_FAS + out + 0.09), D(sm) - 0.56 + bh / 2)
        life.box(g, life.Fr(*c, *nv(0, sd)[:2]), -bw / 2 - 0.04, bw / 2 + 0.04, -0.07, 0.05, -bh / 2 - 0.04, bh / 2 + 0.04, "metal", 0.9, "")
        facing(g, P(sm, L(L_FAS + out + 0.16), c[2]), nv(0, sd), bw, bh, f"board{bi}", 1.18)
        # tables, guests, a waiter or a stroller
        close, mid = s0 < FULL, s0 < GUESTS[sd]
        for i, f in enumerate((0.2, 0.5, 0.8) if close else (0.3, 0.7)):
            guests = (2, 1, 2, 1, 0)[(k * 3 + i) % 5] if close else ((1 if i == k % 2 else 0) if mid else None)
            dinner(g, s0 + w * f, sd, BOARD_CHAIR[bi], r, guests)
        if close or (mid and k % 2):
            c = P(s0 + w * r.uniform(0.2, 0.8), L(L_FAS + 2.35 + 0.25 * (k % 2)), F)
            d = nv(1 if k % 2 else -1, 0)
            life.person_lite(g, life.Fr(*c, d[0], d[1]), r, "serve" if k % 3 != 1 else "walk", top="white" if k % 3 != 1 else None,
                             legs="black" if k % 3 != 1 else None)
        # signs across the walk, in the gaps between the awnings: they face the quay
        if k and s0 < 114.0 and k % 2 == (1 if sd > 0 else 0):
            if k % 4 < 2:
                c = P(s0, L(L_FAS + 1.35), D(s0) + 0.32)
                bar(g, P(s0, L(L_FAS + 0.05), D(s0) - 0.3), P(s0, L(L_FAS + 2.1), D(s0) - 0.3), 0.06, 0.06, "metal", 1.0)
                box_sign(g, c, nv(-1, 0), 1.65, 1.1, "neon")
            else:
                c = P(s0, L(L_PROM - 0.42), F + 2.35)
                bar(g, P(s0, L(L_PROM - 0.42), F), P(s0, L(L_PROM - 0.42), F + 1.2), 0.1, 0.1, "metal", 1.0)
                box_sign(g, c, nv(-1, 0), 0.52, 2.22, "fishhouse")
        if close:       # the menu on its easel by the rail
            c = P(s0 + 0.7, L(L_FAS + 2.3), F + 0.72)
            facing(g, c, nv(-1, 0), 0.6, 0.9, "menu", 1.05, two_sided=True)
            bar(g, P(s0 + 0.74, L(L_FAS + 2.3), F), P(s0 + 0.72, L(L_FAS + 2.3), F + 0.5), 0.05, 0.4, "wood_dark", 1.0, sides=2)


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
            if lamp_at(s, far, k):
                lamps.append(s)
            s += (9.8 if s > 262 else 4.9) if far else 2.45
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
                s += rng.uniform(2.9, 3.9) if s < 60 else rng.uniform(3.5, 4.7) if not far else rng.uniform(5.5, 8.5) if s < 262 else rng.uniform(12.0, 18.0)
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
    seg = 5 if not far else 4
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
        # a head tapering to the chin under a cap that sits down over the crown
        cyl(g, hc[0], hc[1], hc[2] - 0.17, hc[2] + 0.06, 0.075, 5, "skin_dark", r1=0.118, top=False, zr=zr)
        cyl(g, hc[0], hc[1], hc[2] + 0.03, hc[2] + 0.13, 0.126, 5, cap, r1=0.09, zr=zr)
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
        cyl(g, c[0], c[1], z, z + 0.3, 0.13, 5, r.choice(("white", "blue", "yellow")), r1=0.15, top=False, zr=zr)
        cyl(g, c[0], c[1], z + 0.24, z + 0.25, 0.14, 5, "sea", top=True, zr=zr)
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
    # masses: the lower block the full length, then the pylon and the main house: its panel base, the open balcony
    # storey (dark, set back behind a white panel parapet) and the big box the banner covers (ref 09)
    sbox(gt, s0, s1, L(l0), L(l1), zp, z + 0.3, "white", 0.84, zr, skip="ui")
    sbox(gt, *pyl, L(l0), L(l1), z + 0.3, zt, "white", 0.98, zr, skip="u")
    zb0, zb1 = z + 1.9, z + 3.7
    sbox(gt, *main, L(l0), L(l1), z + 0.3, zb0, "white", 0.98, zr, skip="u")
    sbox(gt, *main, L(l0), L(l1), zb1, zt, "white", 0.98, zr, skip="")
    ba, bb = (main[0] + 0.8, main[1]) if face > 0 else (main[0], main[1] - 0.8)     # set back at the far end
    sbox(g, ba, bb, L(l0), L(l1 - 1.0), zb0, zb1, "metal", 0.85, zr, skip="ut")
    for i in range(3):         # its lit doors and windows
        a_ = ba + 0.25 + (bb - ba - 0.4) * i / 3
        wall_quad(g, a_, a_ + 0.75, L(l1 - 0.97), zb0 + 0.1, zb1 - 0.35, sd, "glassLit" if i == 1 else "glass", 0.9, zr)
    ps = far_end + face * 0.05
    sbox(gt, main[0], main[1], L(l1 - 0.1), L(l1), zb0, zb0 + 0.85, "white", 1.06, zr, skip="u")
    sbox(gt, ps - 0.05, ps + 0.05, L(l0), L(l1), zb0, zb0 + 0.85, "white", 1.06, zr, skip="u")
    for s_, l_ in ((main[0] + 0.12, l1 - 0.12), (main[1] - 0.12, l1 - 0.12), (ps + face * 0.1, l0 + 0.14)):
        bar(gt, P(s_, L(l_), zb0), P(s_, L(l_), zb1), 0.2, 0.2, "white", 0.95, zr)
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
            up = (z + 5.65,) if (a_, b_) == main else (z + 2.55, z + 4.1, z + 5.65)
            for zz in up:
                wall_quad(g, a_, b_, L(lf), zz, zz + 0.05, nn, "steel", 0.62, zr)
            k = max(1, round((b_ - a_) / 1.3))
            for i in range(1, k):
                sj = a_ + (b_ - a_) * i / k
                for za_, zb_ in (((z + 0.3, zb0), (zb1, zt)) if (a_, b_) == main else ((z + 0.3, zt),)):
                    wall_quad(g, sj - 0.025, sj + 0.025, L(lf), za_, zb_, nn, "steel", 0.62, zr)
    fe = far_end - face * 0.02
    for lj in (l0 + 2.1, l0 + 4.2):
        g.face([P(fe, L(lj - 0.035), z + 0.3), P(fe, L(lj + 0.035), z + 0.3), P(fe, L(lj + 0.035), zb0),
                P(fe, L(lj - 0.035), zb0)], "steel", nv(-face, 0), zr, 0.62)
    # the pylon's end towards the span (the U-turn looks at it): window strips, the İBB emblem, the blue strip
    pe, pn = (s1, 1) if face > 0 else (s0, -1)
    for lj in (l0 + 1.0, l0 + 4.6):
        g.face([P(pe + pn * 0.03, L(lj), z + 1.2), P(pe + pn * 0.03, L(lj + 0.7), z + 1.2), P(pe + pn * 0.03, L(lj + 0.7), z + 5.9),
                P(pe + pn * 0.03, L(lj), z + 5.9)], "glass", nv(pn, 0), zr, 1.0)
        for zz in (z + 2.7, z + 4.2):
            g.face([P(pe + pn * 0.06, L(lj), zz), P(pe + pn * 0.06, L(lj + 0.7), zz), P(pe + pn * 0.06, L(lj + 0.7), zz + 0.12),
                    P(pe + pn * 0.06, L(lj), zz + 0.12)], "steel", nv(pn, 0), zr, 1.0)
    facing(g, P(pe + pn * 0.05, L((l0 + l1) / 2), z + 4.6), nv(pn, 0), 1.9, 1.9, "sq_ibb", 1.05)
    facing(g, P(pe + pn * 0.05, L((l0 + l1) / 2), zt - 0.55), nv(pn, 0), 6.0, 6.0 * 20 / 248, "ibb_strip", 1.05)
    # the flag banner over the whole box (ref 09), the blue İBB strip under it; the plain flag on the end that faces the traffic, the strip again towards the road
    fa_, fb_ = main[0] + 0.04, main[1] - 0.04
    bw = fb_ - fa_
    bh = bw * 188 / 248
    z1_ = zt - 0.12
    sh_ = bw * 20 / 248
    lmq(g, outward(fa_, fb_, L(l1 + 0.05), z1_ - bh, z1_, sd), "banner", 1.08)
    lmq(g, outward(fa_, fb_, L(l1 + 0.05), z1_ - bh - 0.05 - sh_, z1_ - bh - 0.05, sd), "ibb_strip", 1.05)
    lm_ = (l0 + l1) / 2
    fw = min(l1 - l0 - 0.3, (zt - zb1 - 0.2) * 1.5)
    facing(g, P(far_end - face * 0.05, L(lm_), (zb1 + zt) / 2), nv(-face, 0), fw, fw / 1.5, "flag", 1.08)
    wall_quad(g, main[0] + 0.5, main[1] - 0.5, L(l0 - 0.03), z + 0.75, z + 1.75, -sd, "glass", 1.0, zr)
    wall_quad(g, main[0] + 0.5, main[1] - 0.5, L(l0 - 0.03), zb1 + 1.2, zb1 + 2.6, -sd, "glass", 1.0, zr)
    lmq(g, outward(fa_, fb_, L(l0 - 0.05), zb1 + 0.35, zb1 + 0.35 + sh_, -sd), "ibb_strip", 1.05)
    c = P(far_end + face * 0.45, L(l1 - 0.45), 0)      # the yellow siren ball on the roof corner
    cyl(g, c[0], c[1], zt + 0.3, zt + 0.7, 0.07, 4, "steel", top=False, zr=zr)
    g.sphere((c[0], c[1], zt + 0.95), 0.3, 8, 4, "yellow", smooth_=True)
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
    g, gb = G(ao=True), G(ao=True, tint=(0.53, 0.63, 0.75))     # gb: the grey-blue cladding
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


# ---------------------------------------------------------------- the carriageways
def foot_road():
    """The base road's own triangles at the bridge mouth (flared outline, s < S_CUT), cobble cells remapped to the
    clean asphalt cell of the same size; markings, gullies and the painted tracks are left out."""
    from kit_lib import TILES
    cell = lambda name: (TILES[name][0] / 1024, TILES[name][1] / 2048, TILES[name][2] / 1024, TILES[name][2] / 2048)
    (cx, cy, cw, ch), (ax, ay, aw, ah) = cell("cobble"), cell("asphalt_clean")
    at = lambda uv, x, y, w, h: all(x <= u <= x + w and y <= v <= y + h for u, v in uv)
    out = []
    for key in ("-8_6", "-8_7", "-9_6", "-9_7"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=os.path.join(BASE_TILES, key + ".glb"))
        for ob in bpy.data.objects:
            if ob.type != "MESH" or ob.name.split(".")[0] != "city_road":
                continue
            me, mw = ob.data, ob.matrix_world
            me.calc_loop_triangles()
            uvl = me.uv_layers.active.data
            for t in me.loop_triangles:
                pts = [tuple(mw @ me.vertices[i].co) for i in t.vertices]
                c = [sum(q[k] for q in pts) / 3 for k in range(3)]
                s, l = sl(c[0], c[1])
                if not (S_ROAD0 < s < S_ROAD1 and abs(l) < ROAD_L) or min(sl(q[0], q[1])[0] for q in pts) >= S_CUT:
                    continue
                if me.materials[t.material_index].name.split(".")[0] != "M_kit":
                    continue
                uv = [tuple(uvl[i].uv) for i in t.loops]
                if at(uv, cx, cy, cw, ch):
                    uv = [(u - cx + ax, v - cy + ay) for u, v in uv]
                elif not at(uv, ax, ay, aw, ah):
                    continue
                poly = []            # cut at S_CUT, where the laid strips begin
                n = len(pts)
                for i in range(n):
                    a, b = (pts[i], uv[i]), (pts[(i + 1) % n], uv[(i + 1) % n])
                    da, db = S_CUT - sl(*a[0][:2])[0], S_CUT - sl(*b[0][:2])[0]
                    if da >= 0:
                        poly.append(a)
                    if (da > 0) != (db > 0) and abs(da - db) > 1e-9:
                        k = da / (da - db)
                        mix = lambda x, y: tuple(x_ + (y_ - x_) * k for x_, y_ in zip(x, y))
                        poly.append((mix(a[0], b[0]), mix(a[1], b[1])))
                if len(poly) > 2:
                    out.append(poly)
    return drop_covered(out)


def drop_covered(polys, dz=0.035):
    """The base mesh lays small cobble patches a few mm over the asphalt; both are asphalt here, so a piece that lies
    wholly on larger ones goes (it would only flicker)."""
    def height(poly, x, y):
        q = [p for p, _ in poly]
        side = [(b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) for a, b in zip(q, q[1:] + q[:1])]
        if min(side) < -1e-3 and max(side) > 1e-3:
            return None
        n = (Vector(q[1]) - Vector(q[0])).cross(Vector(q[2]) - Vector(q[0]))
        return q[0][2] - (n.x * (x - q[0][0]) + n.y * (y - q[0][1])) / n.z if abs(n.z) > 1e-9 else None

    area = lambda poly: sum((poly[i][0][0] - poly[0][0][0]) * (poly[i + 1][0][1] - poly[0][0][1])
                            - (poly[i][0][1] - poly[0][0][1]) * (poly[i + 1][0][0] - poly[0][0][0])
                            for i in range(1, len(poly) - 1)) / 2
    keep = sorted((p for p in polys if abs(area(p)) > 1e-5), key=lambda p: abs(area(p)))
    i = 0
    while i < len(keep):
        q = [p for p, _ in keep[i]]
        mid = [sum(p[k] for p in q) / len(q) for k in range(3)]
        ring = [[m + (p[k] - m) * f for k, m in enumerate(mid)] for f in (0.5, 0.9)
                for a, b in zip(q, q[1:] + q[:1]) for p in (a, [(u + v) / 2 for u, v in zip(a, b)])]
        on = lambda p: any((h := height(o, p[0], p[1])) is not None and abs(h - p[2]) < dz for o in keep[i + 1:])
        if all(on(p) for p in [mid] + ring):
            keep.pop(i)
        else:
            i += 1
    return keep


@lru_cache(None)
def turn_radius(deg):
    """Distance from the U-turn centre (LS, 0) to its outer kerb in the direction deg (0 = straight on)."""
    ring = [(172.1, -13.25), (185.8, -10.5), (188.9, -7.2), (190.4, -3.9), (191.0, 0.0), (190.4, 3.9), (188.9, 7.2),
            (185.8, 10.5), (172.1, 13.25)]
    dx, dy = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    for (x0, y0), (x1, y1) in zip(ring, ring[1:]):
        ex, ey = x1 - x0, y1 - y0
        den = dx * ey - dy * ex
        if abs(den) < 1e-9:
            continue
        t = ((x0 - LS) * ey - y0 * ex) / den
        k = ((x0 - LS) * dy - y0 * dx) / den
        if t > 0 and -1e-6 <= k <= 1 + 1e-6:
            return t
    raise ValueError(deg)


def road(foot):
    """Asphalt at exactly the base road's height (the collision stays the base map's), reaching a little under the
    kerbs and sidewalks; darker along the kerbs, polished in the wheel tracks. White edge lines and lane dashes,
    gullies along the outer kerb, manholes."""
    from kit_lib import tile_uv
    g = G(ao=False, tint=(0.93, 0.95, 0.98))        # neutral like the avenue's asphalt (no warm foot tint)
    for poly in foot:
        g._push([q for q, _ in poly], [u for _, u in poly], [g._col(q, 1.0) for q, _ in poly], 0, False)

    def cell(pts, sh):
        """pts bl, br, tr, tl in (s, l, z); one asphalt cell (4 m) or part of it."""
        w = min(1.0, math.dist(pts[0], pts[1]) / 4.0)
        h = min(1.0, math.dist(pts[1], pts[2]) / 4.0)
        uv = [tile_uv("asphalt_clean", 0, 0), tile_uv("asphalt_clean", w, 0), tile_uv("asphalt_clean", w, h),
              tile_uv("asphalt_clean", 0, h)]
        q = [P(*p) for p in pts]
        n = (Vector(q[1]) - Vector(q[0])).cross(Vector(q[3]) - Vector(q[0]))
        cols = [g._col(p, k) for p, k in zip(q, sh)]
        if n.z < 0:
            q, uv, cols = q[::-1], uv[::-1], cols[::-1]
        g._push(q, uv, cols, 0, False)

    across = ((-5.1, 0.80), (-3.9, 0.97), (-2.3, 1.05), (0.0, 0.94), (2.3, 1.05), (3.9, 0.97), (5.1, 0.80))
    fade = lambda s, k: 1.0 + (k - 1.0) * min(1.0, max(0.0, (s - S_CUT) / 8.0))   # starts at the mouth's plain tone
    for s0, s1 in segs(S_CUT, LS, 4.0):
        for sd in (-1, 1):
            for (d0, k0), (d1, k1) in zip(across, across[1:]):
                c0, c1 = lane(s0), lane(s1)
                cell([(s0, sd * (c0 + d0), road_z(s0)), (s1, sd * (c1 + d0), road_z(s1)),
                      (s1, sd * (c1 + d1), road_z(s1)), (s0, sd * (c0 + d1), road_z(s0))],
                     [fade(s0, k0), fade(s1, k0), fade(s1, k1), fade(s0, k1)])
    # the U-turn: a half ring from inside the island's kerb to under the outer sidewalk
    z = road_z(LS)
    n = 18
    pol = lambda deg, r: (LS + r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)), z)
    rr = lambda deg, k: 3.35 + (turn_radius(round(deg, 3)) + 0.4 - 3.35) * k
    rings = ((0, 0.84), (0.2, 1.0), (0.5, 0.95), (0.8, 1.0), (1, 0.82))
    for i in range(n):
        a0, a1 = -90 + 180 * i / n, -90 + 180 * (i + 1) / n
        for (k0, h0), (k1, h1) in zip(rings, rings[1:]):
            cell([pol(a0, rr(a0, k0)), pol(a0, rr(a0, k1)), pol(a1, rr(a1, k1)), pol(a1, rr(a1, k0))], [h0, h1, h1, h0])
    # markings, 2 cm over the asphalt
    up = lambda s: road_z(s) + 0.02

    def mark(s0, s1, l0, l1, sd, sw="white", sh=0.92):
        f = lambda s, d: P(s, sd * (lane(s) + d), up(s))
        g.face([f(s0, l0), f(s1, l0), f(s1, l1), f(s0, l1)], sw, (0, 0, 1), None, sh)

    for sd in (-1, 1):
        for s0, s1 in segs(22.0, LS - 2.0, 8.0):
            for d in (-4.2, 4.2):
                mark(s0, s1, d - 0.07, d + 0.07, sd)
        s = 26.0
        while s < LS - 6:
            mark(s, s + 3.0, -0.07, 0.07, sd)
            s += 7.5
        for s in (44.0, 122.0):      # arrows: out on the west side, back on the east
            for d in (-2.1, 2.1):
                dr = 1 if sd < 0 else -1
                mark(min(s, s + dr * 2.0), max(s, s + dr * 2.0), d - 0.08, d + 0.08, sd)
                tip, bk = s + dr * 3.1, s + dr * 1.9
                g.face([P(tip, sd * (lane(s) + d), up(tip)), P(bk, sd * (lane(s) + d - 0.33), up(bk)),
                        P(bk, sd * (lane(s) + d + 0.33), up(bk))], "white", (0, 0, 1), None, 0.92)
        for k, s in enumerate(range(33, 172, 23)):      # gullies at the outer kerb, manholes off the wheel tracks
            mark(s, s + 0.9, 4.32, 4.7, sd, "black", 1.0)
            for i in range(5):
                f = lambda s_, d: P(s_, sd * (lane(s_) + d), up(s_) + 0.015)
                a = s + 0.06 + i * 0.17
                g.face([f(a, 4.34), f(a + 0.09, 4.34), f(a + 0.09, 4.68), f(a, 4.68)], "steel", (0, 0, 1), None, 0.75)
            c = P(s + 9.0, sd * (lane(s) + (1.1 if k % 2 else -1.0)), up(s + 9.0))
            g.face([(c[0] + 0.36 * math.cos(i * math.pi / 5), c[1] + 0.36 * math.sin(i * math.pi / 5), c[2]) for i in range(10)],
                   "steel", (0, 0, 1), None, 0.5)
    # the tram's rails run on across the U-turn, level in the asphalt
    for r in (-2.32, -0.88, 0.88, 2.32):
        for w, dz, sw in ((0.1, 0.02, "black"), (0.04, 0.035, "metal_light")):
            a = LS + math.sqrt(3.75 ** 2 - r * r)
            g.face([P(a, r - w, z + dz), P(191.0, r - w, z + dz), P(191.0, r + w, z + dz), P(a, r + w, z + dz)], sw, (0, 0, 1), None, 0.95)
    return g


# ---------------------------------------------------------------- tram median
def tram(col):
    g = G(ao=True)
    gf = G(ao=False)
    near = (18.2, LS - 0.5)
    scen = (195.0, S_END - 2)
    rails = [-2.32, -0.88, 0.88, 2.32]
    for lo, hi in (near, scen):
        close = hi <= LS
        for i, (s0, s1) in enumerate(segs(lo, hi, 6.0 if close else 24.0)):
            za, zb = (D(s0) + 0.02, D(s1) + 0.02) if close else (SCN_WALK + 0.02, SCN_WALK + 0.02)
            w0, w1 = (bed(s0), bed(s1)) if close else (3.5, 3.5)
            sh = 0.66 + 0.05 * (i % 2)          # slab by slab
            cuts = [None] + [r + k for r in rails for k in (-0.1, 0.1)] + [None]
            for k in range(0, len(cuts), 2):    # slab strips between the dark rail grooves, all level
                a, b = cuts[k], cuts[k + 1]
                g.face([P(s0, -w0 if a is None else a, za), P(s1, -w1 if a is None else a, zb),
                        P(s1, w1 if b is None else b, zb), P(s0, w0 if b is None else b, za)], "steel", (0, 0, 1),
                       (za - 1, za + 1), sh)
            if close:
                for sd in (-1, 1):
                    g.face([P(s0, sd * w0, za - 0.03), P(s1, sd * w1, zb - 0.03), P(s1, sd * w1, zb), P(s0, sd * w0, za)],
                           "steel", nv(0, sd), None, 0.6)
        for s0, s1 in runs(lo, hi, 6.0, 60.0, D) if close else segs(lo, hi, 60.0):
            za, zb = (D(s0) + 0.02, D(s1) + 0.02) if close else (SCN_WALK + 0.02, SCN_WALK + 0.02)
            for r in rails:
                g.face([P(s0, r - 0.1, za), P(s1, r - 0.1, zb), P(s1, r + 0.1, zb), P(s0, r + 0.1, za)], "black", (0, 0, 1),
                       None, 1.0)
                g.face([P(s0, r - 0.04, za + 0.03), P(s1, r - 0.04, zb + 0.03), P(s1, r + 0.04, zb + 0.03),
                        P(s0, r + 0.04, za + 0.03)], "metal_light", (0, 0, 1), (za - 1, za + 0.1), 0.95)
                if close:
                    for side in (-1, 1):
                        wall_quad(g, s0, s1, r + side * 0.04, (za, zb), (za + 0.03, zb + 0.03), side, "metal", 1.0)
        if close:
            za = D(lo) + 0.02
            g.face([P(lo, -bed(lo), za - 0.03), P(lo, bed(lo), za - 0.03), P(lo, bed(lo), za), P(lo, -bed(lo), za)], "steel",
                   nv(-1, 0), None, 0.6)
    # the bed's round nose on the U-turn island, the rails running over it
    zn, m = D(LS) + 0.02, 10
    rim = [(LS + 3.42 * math.sin(math.pi * i / m), -3.42 * math.cos(math.pi * i / m)) for i in range(m + 1)]
    g.face([P(near[1], -3.42, zn)] + [P(a, b, zn) for a, b in rim] + [P(near[1], 3.42, zn)], "steel", (0, 0, 1), (zn - 1, zn + 1), 0.68)
    for (a, b), (c, d) in zip(rim, rim[1:]):
        g.face([P(a, b, zn - 0.03), P(c, d, zn - 0.03), P(c, d, zn), P(a, b, zn)], "steel", nv((a + c) / 2 - LS, (b + d) / 2), None, 0.6)
    for r in rails:
        e = LS + math.sqrt(3.4 ** 2 - r * r)
        for w, dz, sw in ((0.1, 0.02, "black"), (0.04, 0.04, "metal_light")):
            g.face([P(near[1] - 0.1, r - w, zn + dz), P(e, r - w, zn + dz), P(e, r + w, zn + dz), P(near[1] - 0.1, r + w, zn + dz)], sw,
                   (0, 0, 1), None, 0.95)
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
    for lo, hi, step in ((24.0, 170.0, 3.0), (196.0, 262.0, 3.0), (262.0, S_END - 2, 6.0)):     # the pattern stretches in the haze
        for s0, s1 in segs(lo, hi, step):
            za, zb = (D(s0), D(s1)) if hi < LS else (SCN_WALK, SCN_WALK)
            for fl in (-3.35, 3.35):
                if fl > 0 and s0 < STOP[1] + 1.0 and hi < LS:
                    continue
                pts = [P(s0, fl, za), P(s1, fl, zb), P(s1, fl, zb + 1.0), P(s0, fl, za + 1.0)]
                lmq(gf, pts, "fence", 1.0, two_sided=True)
                if int(round((s0 - lo) / step)) % 2 == 0:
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
        g.face([P(s0, pl0 + 0.02, za + 0.322), P(s1, pl0 + 0.02, zb + 0.322), P(s1, pl0 + 0.34, zb + 0.322),
                P(s0, pl0 + 0.34, za + 0.322)], "yellow", (0, 0, 1), None, 0.95)
        c = P((s0 + s1) / 2, (pl0 + pl1) / 2 + 0.15, 0)
        col.box(c[:2], UX, (s1 - s0) / 2, (pl1 - pl0) / 2 + 0.15, min(za, zb) - 0.5, max(za, zb) + 1.1)
    c0, c1 = a + 9.0, a + 21.0
    z0, z1 = D(c0) + 0.3, D(c1) + 0.3
    for sp in (c0 + 0.5, (c0 + c1) / 2, c1 - 0.5):
        zz = D(sp) + 0.3
        bar(g, P(sp, 3.52, zz), P(sp, 3.52, zz + 2.6), 0.1, 0.1, "metal", 1.2, (zz, zz + 2.7))
    sbox(g, c0, c1, pl0 - 0.05, pl1 + 0.05, (z0 + 2.6, z1 + 2.6), (z0 + 2.72, z1 + 2.72), "metal", 1.25, None, skip="")
    # the station boards on the canopy's edges, the stop's totem with the line sign and the timetable
    sm = (c0 + c1) / 2
    zz = D(sm) + 0.3 + 2.76
    for l_, n_ in ((pl0 - 0.02, -1), (pl1 + 0.02, 1)):
        facing(g, P(sm, l_, zz + 0.3), nv(0, n_), 4.0, 0.6, "t1stop", 1.1)
    g.face([P(sm - 2.0, pl0 - 0.02, zz + 0.6), P(sm + 2.0, pl0 - 0.02, zz + 0.6), P(sm + 2.0, pl1 + 0.02, zz + 0.6),
            P(sm - 2.0, pl1 + 0.02, zz + 0.6)], "white", (0, 0, 1), None, 0.95)
    for e in (-2.0, 2.0):
        g.face([P(sm + e, pl0 - 0.02, zz), P(sm + e, pl1 + 0.02, zz), P(sm + e, pl1 + 0.02, zz + 0.6), P(sm + e, pl0 - 0.02, zz + 0.6)],
               "white", nv(e, 0), None, 0.9)
    ts = a + 1.2
    zt = D(ts) + 0.3
    sbox(g, ts - 0.09, ts + 0.09, 2.98, 3.68, zt, zt + 3.0, "metal", 1.1, None, skip="u")
    for n_ in (-1, 1):
        facing(g, P(ts + n_ * 0.105, 3.33, zt + 2.6), nv(n_, 0), 0.6, 0.6, "metro", 1.1)
        facing(g, P(ts + n_ * 0.105, 3.33, zt + 1.6), nv(n_, 0), 0.6, 0.78, "times", 1.05)
    for sd_ in (-1, 1):
        wall_quad(g, c0 + 0.6, c1 - 0.6, 3.6 + 0.01 * sd_, (z0 + 0.25, z1 + 0.25), (z0 + 2.2, z1 + 2.2), sd_, "glass",
                  1.2, (z0 - 5.0, z1 + 6.0))
        for i in range(9):
            s_ = c0 + 0.6 + (c1 - c0 - 1.2) * i / 8
            wall_quad(g, s_ - 0.04, s_ + 0.04, 3.6 + 0.03 * sd_, D(s_) + 0.25, D(s_) + 2.2, sd_, "white", 0.95)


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
    for (sa, wa), (sb, wb) in zip(secs[2:], secs[3:]):     # the base road stops short of the nose here: asphalt just under it
        for sd_ in (-1, 1):
            za, zb = road_z(sa) - 0.025, road_z(sb) - 0.025
            pts = [P(sa, sd_ * (wa - 0.15), za), P(sb, sd_ * (wb - 0.15), zb), P(sb, sd_ * (wb + 0.9), zb), P(sa, sd_ * (wa + 0.9), za)]
            tile_quad(g, pts if sd_ > 0 else [pts[k] for k in (1, 0, 3, 2)], "asphalt_clean", (sb - sa) / 4.0, 0.26, 0.97)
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
    for sd in (-1, 1):       # kerbs and edge lines, straight and level: long runs
        L = lambda q: sd * q
        for s0, s1 in segs(a, b, 44.0):
            wall_quad(g, s0, s1, L(13.25), SCN_ROAD, SCN_WALK, -sd, "stone_light", 0.9)
            wall_quad(g, max(s0, 191.3), s1, L(3.75), SCN_ROAD, SCN_WALK, sd, "stone_light", 0.9)
            for q in (4.3, 12.7):
                g.face([P(max(s0, LS + 17), L(q - 0.07), SCN_ROAD + 0.02), P(s1, L(q - 0.07), SCN_ROAD + 0.02),
                        P(s1, L(q + 0.07), SCN_ROAD + 0.02), P(max(s0, LS + 17), L(q + 0.07), SCN_ROAD + 0.02)], "white", (0, 0, 1), None, 0.95)
    for s0, s1 in segs(a, 249.0, 4.0) + segs(249.0, b, 8.0):      # coarser in the haze (the tiles stretch)
        for sd in (-1, 1):
            L = lambda q: sd * q
            # carriageway: 4 m asphalt tiles, two quads across
            for q0, q1 in ((3.75, 8.5), (8.5, 13.25)):
                pts = [P(s0, L(q0), SCN_ROAD), P(s1, L(q0), SCN_ROAD), P(s1, L(q1), SCN_ROAD), P(s0, L(q1), SCN_ROAD)]
                if sd < 0:
                    pts = [pts[1], pts[0], pts[3], pts[2]]
                tile_quad(g, pts, "asphalt_clean", 1.0, 1.0, 0.97)
            # sidewalk (pavers, stretched) and kerb
            pts = [P(s0, L(13.25), SCN_WALK), P(s1, L(13.25), SCN_WALK), P(s1, L(L_COP0), SCN_WALK),
                   P(s0, L(L_COP0), SCN_WALK)]
            if sd < 0:
                pts = [pts[1], pts[0], pts[3], pts[2]]
            tile_quad(g, pts, "paver", 1.0, 1.0, 1.0)
            if s0 > LS + 17:      # lane dashes
                g.face([P(s0, L(8.43), SCN_ROAD + 0.02), P(s0 + 3.0, L(8.43), SCN_ROAD + 0.02), P(s0 + 3.0, L(8.57), SCN_ROAD + 0.02),
                        P(s0, L(8.57), SCN_ROAD + 0.02)], "white", (0, 0, 1), None, 0.95)
        # median (it starts past the U-turn: it stood 9 cm out of the road there)
        if s1 < 191.4:
            continue
        s0 = max(s0, 191.3)
        pts = [P(s0, -3.75, SCN_WALK), P(s1, -3.75, SCN_WALK), P(s1, 3.75, SCN_WALK), P(s0, 3.75, SCN_WALK)]
        tile_quad(g, pts, "paver", min(1.0, (s1 - s0) / 4.0), 1.0, 0.9)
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
    sbox(g, sign_s - 0.03, sign_s + 0.05, -2.75, 2.75, zt + 1.55, zt + 3.7, "black", 1.0, None, skip="u")
    sbox(g, sign_s - 0.06, sign_s - 0.03, -2.67, 2.67, zt + 1.63, zt + 3.62, "yellow", 1.1, None, skip="u")
    c = P(sign_s, 0, 0)
    col.box(c[:2], UX, 0.2, 2.75, zt - 0.5, zt + 3.7)
    right = nv(0, -1)                       # the reader looks along +s: his right is -l
    for txt, dl, dz, h, sw, w in (("EMİNÖNÜ YOLU", -0.65, 3.24, 0.4, "black", 3.58), ("KAPALI", -0.65, 2.68, 0.5, "red", 2.6),
                                  ("TRAMVAY ÇALIŞMASI", -0.65, 2.18, 0.26, "black", 3.58), ("KARAKÖY'E DÖNÜNÜZ", -0.65, 1.8, 0.2, "black", 3.2)):
        lm_lib.text_faces(g, txt, P(sign_s - 0.08, dl, zt + dz), right, (0, 0, 1), h, sw, size_w=w)
    # the U-turn arrow in a blue disc on the board's left
    cz, cl, sx = zt + 2.62, 1.95, sign_s - 0.075
    disc = lambda r, dx, sw: g.face([P(sx - dx, cl + r * math.cos(2 * math.pi * i / 14), cz + r * math.sin(2 * math.pi * i / 14)) for i in range(14)],
                                    sw, nv(-1, 0), None, 1.0)
    disc(0.62, 0.0, "white")
    disc(0.55, 0.012, "blue")
    ax = sx - 0.026
    arc = [(0.2 * math.cos(math.pi * i / 6), 0.12 + 0.2 * math.sin(math.pi * i / 6)) for i in range(7)]
    path = [(0.2, -0.32)] + arc + [(-0.2, -0.08)]
    for (a0, b0), (a1, b1) in zip(path, path[1:]):
        m = math.hypot(a1 - a0, b1 - b0)
        ox, oz = -(b1 - b0) / m * 0.055, (a1 - a0) / m * 0.055
        g.face([P(ax, cl + a0 + ox, cz + b0 + oz), P(ax, cl + a1 + ox, cz + b1 + oz), P(ax, cl + a1 - ox, cz + b1 - oz),
                P(ax, cl + a0 - ox, cz + b0 - oz)], "white", nv(-1, 0), None, 1.1)
    g.face([P(ax, cl - 0.37, cz - 0.08), P(ax, cl - 0.03, cz - 0.08), P(ax, cl - 0.2, cz - 0.34)], "white", nv(-1, 0), None, 1.1)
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
    sbox(g, 201.8, 206.2, 9.4, 12.2, SCN_ROAD + 2.5, SCN_ROAD + 2.65, "white", 1.0, skip="u")
    for l0_, l1_, z0_, z1_, sw in ((9.85, 10.65, 0.1, 2.05, "metal"), (10.95, 11.8, 1.0, 1.75, "glassLit")):     # door, window
        g.face([P(201.97, l0_, SCN_ROAD + z0_), P(201.97, l1_, SCN_ROAD + z0_), P(201.97, l1_, SCN_ROAD + z1_), P(201.97, l0_, SCN_ROAD + z1_)],
               sw, nv(-1, 0), None, 1.0)
    lm_lib.text_faces(g, "ŞANTİYE", P(201.96, 10.8, SCN_ROAD + 2.27), right, (0, 0, 1), 0.26, "black", size_w=1.5)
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
    lm_lib.text_faces(g, "KARAKÖY", oo, right, (0, 0, 1), 0.44, "black", depth=0.04 if side == "n" else 0.0,
                      size_w=w - 2 * sq - 0.5)      # solid letters only on the land side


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
            Q(t0, 1.6, Z_G - 0.02)], "stone_light", (0, 0, -1), zr, 0.9)
    qwall(g, "n", t0 + 1.8, -6.4, 1.6, CH, Z_G, "cream", 1.1, off=0.01)
    for a0_, a1_ in ((-5.9, -3.3), (-1.5, 1.1)):
        qwall(g, "n", t0 + 1.8, a0_, a1_, CH + 0.05, 2.95, "steel", 0.8, off=0.02)
        for b0_, b1_ in ((a0_ + 0.1, (a0_ + a1_) / 2 - 0.05), ((a0_ + a1_) / 2 + 0.05, a1_ - 0.1)):
            qwall(g, "n", t0 + 1.8, b0_, b1_, CH + 0.15, 1.9, "turquoise", 1.1, off=0.03)
            qwall(g, "n", t0 + 1.8, b0_, b1_, 1.9, 2.85, "sky", 1.2, off=0.03)
    qlm(g, "n", t0 + 1.8, -3.0, -1.8, 1.35, 1.35 + 1.2 * 1.3, "times", off=0.03, shade=1.1)
    for a in (-5.0, -2.4, 0.2):
        g.face([Q(t0 + 0.55, a - 0.6, Z_G - 0.05), Q(t0 + 0.85, a - 0.6, Z_G - 0.05), Q(t0 + 0.85, a + 0.6, Z_G - 0.05), Q(t0 + 0.55, a + 0.6, Z_G - 0.05)],
               "lamp", (0, 0, -1), zr, 1.3)
    for a in (-5.6, -4.4, -3.2, -2.0, -0.8, 0.4):     # turnstiles
        qbox(g, t0 + 0.7, t0 + 1.5, a - 0.13, a + 0.13, CH, CH + 1.0, "metal_light", 1.0, zr, skip="u")
        qwall(g, "n", t0 + 0.7, a - 0.09, a + 0.09, CH + 0.72, CH + 0.9, "green", 1.2, off=0.012)
    for a, sd_l in ((-6.4, 1), (1.6, -1)):
        g.face([Q(t0, a, CH), Q(t0 + 1.8, a, CH), Q(t0 + 1.8, a, Z_G), Q(t0, a, Z_G)], "rust", qv(0, sd_l), zr, 1.0)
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
    # roof (refs 02-05): a thick dark slab with a rounded edge and rounded corners over a warm slatted soffit
    rt0, rt1, rl0, rl1 = t0 - 4.4, t1 + 2.2, -20.5, 20.5

    def outline(ins):
        rad = max(0.2, 1.3 - ins)
        out = []
        for ct, cl, a0 in ((rt1 - 1.3, rl1 - 1.3, 0), (rt0 + 1.3, rl1 - 1.3, 90), (rt0 + 1.3, rl0 + 1.3, 180), (rt1 - 1.3, rl0 + 1.3, 270)):
            out += [(ct + rad * math.cos(math.radians(a0 + q)), cl + rad * math.sin(math.radians(a0 + q))) for q in (0, 30, 60, 90)]
        return out
    prof = [(0.3, Z_R - 0.1), (0.0, Z_R + 0.06), (0.0, Z_R + 0.36), (0.32, Z_R + 0.52)]
    for (i0, za), (i1, zb) in zip(prof, prof[1:]):
        oa, ob = outline(i0), outline(i1)
        for i in range(len(oa)):
            j = (i + 1) % len(oa)
            mt, ml = (oa[i][0] + oa[j][0]) / 2 - (rt0 + rt1) / 2, (oa[i][1] + oa[j][1]) / 2
            ed = (oa[j][1] - oa[i][1], -(oa[j][0] - oa[i][0]))
            sg = 1 if ed[0] * mt + ed[1] * ml > 0 else -1
            m = math.hypot(*ed) or 1.0
            g.face([Q(*oa[i], za), Q(*oa[j], za), Q(*ob[j], zb), Q(*ob[i], zb)], "metal",
                   qv(sg * ed[0] / m, sg * ed[1] / m, (i1 - i0) * 3), zr, 1.0)
    g.face([Q(t, l, Z_R + 0.52) for t, l in outline(0.32)], "metal", (0, 0, 1), zr, 1.0)
    for a, b in segs(rl0 + 0.3, rl1 - 0.3, 10.0):        # soffit board, then the slats running across
        g.face([Q(rt0 + 0.3, a, Z_R - 0.1), Q(rt1 - 0.3, a, Z_R - 0.1), Q(rt1 - 0.3, b, Z_R - 0.1), Q(rt0 + 0.3, b, Z_R - 0.1)], "wood_dark",
               (0, 0, -1), zr, 0.7)
    n = 44
    for i in range(n):
        a = rl0 + 1.0 + (rl1 - rl0 - 2.0) * i / (n - 1)
        if l0 - 0.2 < a < 9.0 + 0.2:      # over the upper floor only the overhangs show
            runs = ((rt0 + 0.5, t0 + 0.2), (t1 - 0.2, rt1 - 0.5))
        else:
            runs = ((rt0 + 0.5, rt1 - 0.5),)
        for ta, tb in runs:
            qbox(g, ta, tb, a - 0.16, a + 0.16, Z_R - 0.2, Z_R - 0.1, "wood_light", 1.1, zr, skip="taz")
    for t, l in ((t0 - 2.0, -3.6), (t0 - 2.0, -0.9), (t0 - 2.0, -9.0), (t0 - 2.0, 7.5), (t0 - 2.0, 13.0), (t0 - 2.0, -15.5)):   # downlights
        g.face([Q(t - 0.2, l - 0.2, Z_R - 0.23), Q(t + 0.2, l - 0.2, Z_R - 0.23), Q(t + 0.2, l + 0.2, Z_R - 0.23), Q(t - 0.2, l + 0.2, Z_R - 0.23)],
               "lamp", (0, 0, -1), None, 1.0)
    for t in (t0 - 0.8, t1 + 0.8):                 # west end: two columns, clear of the KARAKÖY band between them
        tree_column(g, col, t, -18.2, -1)
    for t in (t0 + 0.6, (t0 + t1) / 2, t1 - 0.6):
        tree_column(g, col, t, 16.6, 1)
    for l in (-13.0, -10.5, 5.6, 9.6):             # the entrance canopy's row (ref 02), clear of the İSKELESİ signs
        tree_column(g, col, t0 - 3.1, l, 0, fork_t=-1)
    # the national and the Şehir Hatları flag on the roof, clear of the front
    for l, name in ((-19.0, "sq_sh"), (19.0, "flag")):
        c, z_ = Q(t0 - 2.6, l, 0), Z_R + 0.5
        cyl(g, c[0], c[1], z_, z_ + 4.4, 0.08, 5, "metal", r1=0.055, zr=(z_, z_ + 4.5))
        w_ = 1.95 if name == "flag" else 1.3
        facing(g, Q(t0 - 2.6, l - math.copysign(0.06 + w_ / 2, l), z_ + 3.6), qv(-1, 0), w_, 1.3, name, 1.05, two_sided=True)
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


def head_life(g, col):
    """Life on the pier head (the stem stays free for the walking crowd): benches along the glazed waiting room, people
    waiting and at the ticket machines, a simit cart, tables on the café terrace, gulls on the railings, the timetable."""
    r = random.Random(1851)
    t0, t1, l0, l1 = TERM
    at = lambda t, l, dt, dl, z=CH: life.Fr(*Q(t, l, z), *qv(dt, dl)[:2])
    for l in (5.9, 8.4, 10.9):                     # benches, backs to the glass, looking up the pier
        Fb = at(t0 - 0.55, l, -1, 0)
        life.bench(g, Fb, 1.9)
        c = Q(t0 - 0.55, l, 0)
        col.box(c[:2], PU, 0.25, 0.95, CH - 0.3, CH + 0.5)
        for a in ((-0.5, 0.45) if l != 8.4 else (0.1,)):
            life.person(g, Fb.sub(a, 0.0), r, "sit", hat="scarf" if a > 0.2 and l < 7 else None)
    # standing groups: at the machines, by the west and east rails, on the way to the entrance
    for t, l, dt, dl, kw in ((t0 - 1.45, -10.2, 1, 0, {}), (t0 - 2.6, -9.2, 0.6, -0.8, dict(carry="bag")),
                             (31.3, -14.6, 0.2, 1, {}), (31.5, -13.4, -0.2, -1, dict(hat="scarf", skirt=True, legs="fabric_purple")),
                             (32.6, -16.9, -1, -0.5, dict(pose="wave")), (31.4, 15.2, -0.3, -1, dict(carry="bag")),
                             (32.2, 14.3, 0.5, 1, dict(skirt=True, legs="oxblood")), (36.5, -19.6, 0, -1, {}),
                             (38.0, -19.5, 0.2, -1, dict(hat="red")), (37.0, 19.4, 0, 1, dict(hat="scarf")),
                             (32.0, 3.1, 0.4, -1, dict(pose="walk", carry="bag")), (31.5, -7.4, 0.5, 1, dict(pose="walk"))):
        kw = dict(kw)
        if t < 34 and -11 < l < 4:            # by the entrance
            life.person(g, at(t, l, dt, dl), r, kw.pop("pose", "stand"), seg=5, **kw)
        else:
            life.person_lite(g, at(t, l, dt, dl), r, "walk" if kw.get("pose") == "walk" else "stand")
    Fc = at(31.55, 18.2, -1, -0.35)
    life.simit_cart(g, Fc, r)
    c = Q(31.55, 18.2, 0)
    col.box(c[:2], PU, 0.6, 1.0, CH - 0.3, CH + 1.4)
    # the café terrace on the first floor
    for t, l, sw in ((35.4, 10.9, "red"), (38.0, 11.2, "blue"), (40.6, 10.8, "red")):
        Ft = at(t, l, 0, 1, Z_B)
        life.table_set(g, Ft, "awn_white")
        for k, turn in enumerate((0.0, math.pi)):
            Fs = Ft.sub(0, -0.74 if k == 0 else 0.74, 0, turn)
            life.chair_lite(g, Fs, sw)
            if (k, t) != (1, 38.0):
                life.person_lite(g, Fs.sub(0, -0.04), r, "sit")
    # gulls on the rails
    for t, l, dt, dl in ((6.0, -5.75, 0, -1), (14.5, 5.75, 0.3, 1), (30.3, -12.5, -1, 0)):
        life.gull(g, at(t, l, dt, dl, CH + 1.16), r)
    # the timetable board on the west pylon, a second one on the east pylon
    for a in (-7.3, 2.6):
        facing(g, Q(t0 - 0.06, a, 1.95), qv(-1, 0), 0.92, 1.2, "times", 1.05)


def pier(g, col):
    """Stem and head: concrete deck at the old pier top, dark faces to the water, black tyre fenders, bollards,
    dark grey railings round the head (a closed gate at the gangway)."""
    h0, h1, hl0, hl1 = HEAD
    zr = (WATER - 1, CH)
    # stem
    gp = G(ao=True, tint=(0.80, 0.82, 0.86))      # grey paving
    # a short ramp over the quay's edge (its coping is dropped across the mouth, face_clear), then level
    ch = lambda t: CH + 0.1 * min(1.0, max(0.0, (2.2 - t) / 3.0))
    for ta, tb in [(-0.8, 0.7), (0.7, 2.2)] + segs(2.2, h0, 2.0):
        for la, lb in segs(-5.4, 5.4, 2.2):
            tile_quad(gp, [Q(ta, la, ch(ta)), Q(tb, la, ch(tb)), Q(tb, lb, ch(tb)), Q(ta, lb, ch(ta))], "paver", 1.0, 1.0, 0.96)
    for ta, tb in segs(h0, h1, 2.0):
        for la, lb in segs(hl0, hl1, 2.1):
            if not (TERM[0] + 1.9 < ta and tb < TERM[1] - 0.1 and TERM[2] < la and lb < TERM[3]):
                tile_quad(gp, [Q(ta, la, CH), Q(tb, la, CH), Q(tb, lb, CH), Q(ta, lb, CH)], "paver", 1.0, 1.0, 0.96)
    g.merge(gp, lambda v: v)
    for ta, tb in [(-0.8, 2.2)] + segs(2.2, h0, 10.0):
        for sg in (-1, 1):                        # granite edge strips along the rails
            g.face([Q(ta, sg * 5.4, ch(ta)), Q(tb, sg * 5.4, ch(tb)), Q(tb, sg * 6.0, ch(tb)), Q(ta, sg * 6.0, ch(ta))], "stone", (0, 0, 1), zr, 0.9)
        for l, d in ((-6.0, -1), (6.0, 1)):
            g.face([Q(ta, l, WATER - 0.4), Q(tb, l, WATER - 0.4), Q(tb, l, ch(tb)), Q(ta, l, ch(ta))], "stone" if tb < 2.3 else "metal", qv(0, d), zr,
                   1.0)
    g.face([Q(-0.8, -6.0, CH - 0.05), Q(-0.8, 6.0, CH - 0.05), Q(-0.8, 6.0, ch(-0.8)), Q(-0.8, -6.0, ch(-0.8))], "stone", qv(-1, 0), zr, 0.9)
    # globe lights on the rail posts along the stem: low, the terminal's front stays free from the quay
    for t in (3.9, 12.7, 21.5):
        for sg in (-1, 1):
            c = Q(t, sg * 5.75, 0)
            cyl(g, c[0], c[1], CH, CH + 1.36, 0.075, 5, "metal", r1=0.055, top=False, zr=(CH, CH + 1.4))
            g.sphere((c[0], c[1], CH + 1.5), 0.17, 6, 3, "lamp", smooth_=True)
    # head: its faces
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
    for i in range(12):
        tyre("s", h1, hl0 + 1.5 + i * (hl1 - hl0 - 3.0) / 11)
    for i in range(5):
        tyre("w", hl0, h0 + 1.5 + i * (h1 - h0 - 3.0) / 4)
        tyre("e", hl1, h0 + 1.5 + i * (h1 - h0 - 3.0) / 4)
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
            bar(g, (q0[0], q0[1], CH), (q0[0], q0[1], CH + 1.2), 0.08, 0.08, "metal", 1.0, (CH, CH + 1.2), sides=3)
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
    """A classic Şehir Hatları ferry moored along the head's sea face (refs 07, 08; kabatas/vapur.py), the ensign at the
    stern, a gangway to the pier."""
    tc, lc = HEAD[1] + 0.95 + 4.8, 1.0            # centre (t, l); the length runs along l, the bow to the east
    o = Q(tc, lc, WATER)
    ship = V12.build(g, o, PN, 25.0, 4.8, SLOT, RECTS["vname"], "classic", people=9, seed=8, detail=0.6)
    V = ship["V"]
    a, b = V(-24.3, 0, 7.0), V(-25.6, 0, 10.6)     # ensign staff, raked aft
    bar(g, a, b, 0.07, 0.07, "white", 1.0)
    f0, f1 = V(-25.5, 0, 0), V(-27.7, 0, 0)
    lm2(g, [(*f0[:2], b[2] - 1.5), (*f1[:2], b[2] - 1.6), (*f1[:2], b[2] - 0.13), (*f0[:2], b[2] - 0.05)], RECTS["flag"], 1.05, True)
    # the gangway from the pier edge into the lower promenade
    ga, gb_ = Q(HEAD[1] - 0.6, lc + 0.25, CH + 0.03), Q(HEAD[1] + 1.35, lc + 0.25, CH + 0.12)
    bar(g, ga, gb_, 1.4, 0.1, "steel", 1.0)
    for dx in (-0.7, 0.7):
        for zz in (0.5, 1.0):
            bar(g, Q(HEAD[1] - 0.6, lc + 0.25 + dx, CH + zz), Q(HEAD[1] + 1.35, lc + 0.25 + dx, CH + zz + 0.09), 0.045, 0.045, "white", 1.0)
    # collision: the hull (in the water, out of the car's reach; kept for the camera)
    col.box(o[:2], PN, 24.0, 4.6, WATER - 1.0, 5.2)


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
    head_life(g, col)
    gulls(g)
    gv = G(ao=True)
    vapur(gv, col)
    return g, gv


# ---------------------------------------------------------------- main
def viewpoints():
    """Where the group is looked at from, for cull.py: (the places the player and the cutscenes get to and the shots the
    group is judged by; the sea and the air around, where only faces that are hidden altogether may go)."""
    near = []
    for i in range(43):
        s = -24.0 + 5.0 * i
        z = road_z(min(max(s, 0.0), LS))
        near += [P(s, l, z + h) for l in (-9.3, 9.3) for h in (1.6, 3.2)] + [P(s, l, z + 1.8) for l in (-15.4, 15.4)]
        if i % 4 == 0:
            near += [P(s, l, z + 6.5) for l in (-9.3, 9.3)]
    near += [P(s, l, h) for s in (-12.0, 4.0) for l in range(-160, 260, 12) for h in (2.0, 4.2)]
    near += [Q(t, l, h) for t in range(-30, 38, 5) for l in (-4.0, 0.0, 4.0) for h in (1.9, 3.6)]
    near += [Q(-18.0, l, 3.0) for l in range(-60, 61, 12)]
    near += [Q(t, l, 1.9) for t in (31.5, 32.8, 44.6) for l in range(-19, 20, 6)]
    far = [(m[0] + r * math.cos(a), m[1] + r * math.sin(a), z) for m in (P(60, 0, 0), P(190, 0, 0), Q(30, 0, 0))
           for r, z in ((45.0, 2.0), (90.0, 3.0), (90.0, 40.0), (300.0, 20.0)) for a in [math.pi * k / 6 for k in range(12)]]
    judged = ("br_quay_east", "br_quay_west", "br_water_near", "br_iskele_side", "ki_mouth", "ki_close", "ki_head")
    for e in json.load(open(os.path.join(HERE, "shots.json"), encoding="utf-8")):
        if "cam" in e:
            (near if e["id"] in judged else far).append((e["cam"][0], -e["cam"][2], e["cam"][1]))
    near += [(-1035.95, -896.8, 10.06), (-957.0, -895.0, 5.0)]     # tools/map/lm_shots.json: galata_koprusu, karakoy_iskele
    # the base map's deck, drawn by the city: it hides the lower level from the road
    road = [[P(a, -15.9, road_z(a)), P(b, -15.9, road_z(b)), P(b, 15.9, road_z(b)), P(a, 15.9, road_z(a))]
            for a, b in segs(14.0, LS + 14.0, 8.0)]
    return near, far, road


def objects():
    foot = foot_road()             # reads the base tiles, so before the scene is set up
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
    out.append(("lmx_galata_koprusu_road", road(foot)))
    out.append(("lmx_galata_koprusu_tram", tram(col)))
    out.append(("lmx_galata_koprusu_deck", deck(col)))
    coli = Col()
    ig, iv = iskele(coli)
    out.append(("lmx_karakoy_iskele", ig))
    out.append(("lmx_karakoy_iskele_vapur", iv))
    print("CULLED", cull.cull(out, *viewpoints()))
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
    # the cobbled carriageways and the paved median: laid again as asphalt and track bed (road, tram)
    face_clear += [{"object": "city_road", "poly": bq(S_ROAD0, S_ROAD1, -ROAD_L, ROAD_L), "vertical": False},
                   {"object": "city_courtyards", "poly": bq(18.6, LS + 1.5, -1.9, 1.9), "vertical": False}]
    for sa, sb in segs(18.4, LS - 0.6, 8.0):       # the median's paving inside its kerbs (they bow out a little)
        w = min(lane(sa), lane(sb)) - 4.75 - 0.36
        face_clear.append({"object": "city_sidewalk", "poly": bq(sa, sb, -w, w), "vertical": False})
    # the old deck-edge pieces behind and in front of the restaurants: the fascia of the base bridge and the quay wall's
    # coping, which stuck 12 cm out of the fronts
    face_clear += [{"object": "lm_karakoy_fascia", "poly": bq(24.0, LS + 22.0, -17.4, 17.4), "vertical": False},
                   {"object": "city_quay_wall", "poly": bq(27.0, SPAN[0] + 0.3, -17.6, 17.6), "vertical": False}]
    mouth = r2([Q(-1.0, -6.02, 0)[:2], Q(2.2, -6.02, 0)[:2], Q(2.2, 6.02, 0)[:2], Q(-1.0, 6.02, 0)[:2]])
    face_clear += [{"object": o, "poly": mouth, "vertical": False} for o in ("lm_karakoy_fascia", "city_quay_wall")]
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
