# Signature landmarks, group "square": Beşiktaş İskele Meydanı.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/square/build_square.py
# Builds from scratch (deterministic) and writes square.blend (LM_VIS / LM_COL / LM_FAR) + patch.json:
#   kartal    the Kara Kartal Anıtı (2023, Bülent Çınar): an eagle of stainless tubes, wings raised in a V, gripping a
#             granite boulder at the end of a long planting bed (gravel round the rock, heather, grasses), the red
#             centenary plaque; flags, lamps, benches and people round it on the square (sq_kartal.py).
#   barbaros  the Barbaros Hayreddin Paşa Anıtı (1944): three bronzes and the banner on a ship's prow before the stone
#             stele, two bronze reliefs sunk into the pedestal, the inscription on its back (the side the Bulvar sees),
#             a wide stepped platform, two flags; behind it Mimar Sinan's türbe in its walled garden (sq_barbaros.py,
#             the bronzes in sq_sculpt.py).
#   iskele    the Beşiktaş İskelesi (Şehir Hatları terminal, First National style): the portal with its keel arch
#             between two square towers, two wings, an octagonal lantern on each sea corner, a loggia to the sea
#             (sq_iskele.py); the pier head with its railing; the vapur Beşiktaş-1 alongside (sq_vapur.py).
# The parts are built in local coordinates and set down by put().
# Atlas: slot 11 (atlas/slot11.png from make_atlas.py, pixel rects in atlas/rects.json).
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))), "tools", "map"))
import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from kit_modules2 import p_ticket_booth  # noqa: E402
from lm_lib import G, Col  # noqa: E402
sys.path.insert(0, HERE)
import sq_barbaros as A  # noqa: E402
import sq_iskele as I  # noqa: E402
import sq_kartal as K  # noqa: E402
import sq_parts as T  # noqa: E402
import sq_vapur as W  # noqa: E402

GROUP = "square"
SLOT = lm_lib.SLOTS[GROUP][0]
RECT = json.load(open(os.path.join(HERE, "atlas", "rects.json"), encoding="utf-8"))
Z0 = 0.15          # plaza / pier deck level
WZ = -1.2          # sea level
ZV = Vector((0.0, 0.0, 1.0))
KARTAL_YAW = -165.0
rng = random.Random(1903)


# ---------------------------------------------------------------- frames and primitives
class Frame:
    """Local frame: p(x, y, z) = o + X*x + Y*y + Z*z (X, Y horizontal unit vectors)."""

    def __init__(s, o, X, Y):
        s.o = Vector(o)
        s.X = Vector((X[0], X[1], 0.0)).normalized()
        s.Y = Vector((Y[0], Y[1], 0.0)).normalized()

    def p(s, x, y, z=0.0):
        return tuple(s.o + s.X * x + s.Y * y + ZV * z)

    def v(s, x, y, z=0.0):
        return s.X * x + s.Y * y + ZV * z

    def sub(s, x, y, z=0.0, rot=0.0):
        """Child frame at local (x, y, z) turned by rot (radians, from X towards Y)."""
        c, n = math.cos(rot), math.sin(rot)
        return Frame(s.p(x, y, z), s.X * c + s.Y * n, s.Y * c - s.X * n)


def facing(o, fwd):
    """Frame whose +Y is fwd (2D) and +X the right-hand side of someone facing fwd."""
    f = Vector((fwd[0], fwd[1])).normalized()
    return Frame(o, (f.y, -f.x), (f.x, f.y))


def yaw_fwd(yaw_deg):
    """Layout SPOTS yaw (Blender Z rotation, model front = local -Y) -> world front direction."""
    a = math.radians(yaw_deg)
    return (math.sin(a), -math.cos(a))


def obox(g, fr, x0, x1, y0, y1, z0, z1, sw, shade=1.0, zr=None, skip=("bot",), sh=None):
    """Box in frame fr; skip names: x0 x1 y0 y1 bot top. sh: per-face shade dict."""
    P = fr.p
    F = {"x0": ([P(x0, y0, z0), P(x0, y1, z0), P(x0, y1, z1), P(x0, y0, z1)], -fr.X),
         "x1": ([P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)], fr.X),
         "y0": ([P(x0, y0, z0), P(x1, y0, z0), P(x1, y0, z1), P(x0, y0, z1)], -fr.Y),
         "y1": ([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)], fr.Y),
         "bot": ([P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0)], -ZV),
         "top": ([P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)], ZV)}
    for k, (pts, n) in F.items():
        if k not in skip:
            g.face(pts, sw, tuple(n), zr, shade * (sh.get(k, 1.0) if sh else 1.0))


def ring_prism(g, fr, ring, z0, z1, sw, shade=1.0, zr=None, top=True, bot=False, smooth=False, scale_top=1.0, top_ring=None):
    """Vertical prism over a convex local ring (list of (x, y)); top ring optionally scaled about the centroid."""
    cx = sum(p[0] for p in ring) / len(ring)
    cy = sum(p[1] for p in ring) / len(ring)
    tr = top_ring or [(cx + (x - cx) * scale_top, cy + (y - cy) * scale_top) for x, y in ring]
    r0 = [fr.p(x, y, z0) for x, y in ring]
    r1 = [fr.p(x, y, z1) for x, y in tr]
    c = Vector(fr.p(cx, cy, (z0 + z1) / 2))
    n = len(ring)
    for i in range(n):
        j = (i + 1) % n
        pts = [r0[i], r0[j], r1[j], r1[i]]
        fc = sum((Vector(q) for q in pts), Vector()) / 4
        nn = fc - c
        nn.z = 0
        g.face(pts, sw, tuple(nn), zr, shade, smooth)
    if top:
        g.face(r1, sw, (0, 0, 1), zr, shade)
    if bot:
        g.face(r0, sw, (0, 0, -1), zr, shade)


def tube(g, a, b, r, sw="steel", seg=6, cap_b=True, cap_a=False, open_end=True, shade=1.0, zr=None, r_b=None):
    """Cylinder a -> b (world). Open ends show the bore: a bright rim ring and a dark centre."""
    a, b = Vector(a), Vector(b)
    ax = b - a
    L = ax.length
    if L < 1e-4:
        return
    ax /= L
    ref = ZV if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    u = ax.cross(ref).normalized()
    v = ax.cross(u).normalized()
    rb = r if r_b is None else r_b
    angs = [2 * math.pi * i / seg for i in range(seg)]
    dirs = [u * math.cos(t) + v * math.sin(t) for t in angs]
    ra = [a + d * r for d in dirs]
    rB = [b + d * rb for d in dirs]
    zr = zr or (min(a.z, b.z) - r, max(a.z, b.z) + r)
    for i in range(seg):
        j = (i + 1) % seg
        nn = dirs[i] + dirs[j]
        g.face([tuple(ra[i]), tuple(ra[j]), tuple(rB[j]), tuple(rB[i])], sw, tuple(nn), zr, shade * (0.9 + 0.2 * (i % 2)), True)
    for on, c, ring, rr, nrm in ((cap_b, b, rB, rb, ax), (cap_a, a, ra, r, -ax)):
        if not on:
            continue
        if open_end:
            inner = [c - nrm * 0.03 + d * rr * 0.62 for d in dirs]
            for i in range(seg):
                j = (i + 1) % seg
                g.face([tuple(ring[i]), tuple(ring[j]), tuple(inner[j]), tuple(inner[i])], "metal_light", tuple(nrm), zr, 1.1)
            g.face([tuple(q) for q in inner], "metal", tuple(nrm), zr, 0.8)
        else:
            g.face([tuple(q) for q in ring], sw, tuple(nrm), zr, shade)


def limb(g, a, b, r0, r1, sw, seg=5, shade=1.0, zr=None, caps=True):
    """Tapered closed limb a -> b (statues, people)."""
    a, b = Vector(a), Vector(b)
    ax = (b - a)
    if ax.length < 1e-4:
        return
    ax.normalize()
    ref = ZV if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    u = ax.cross(ref).normalized()
    v = ax.cross(u).normalized()
    dirs = [u * math.cos(2 * math.pi * i / seg) + v * math.sin(2 * math.pi * i / seg) for i in range(seg)]
    ra = [tuple(a + d * r0) for d in dirs]
    rb = [tuple(b + d * r1) for d in dirs]
    for i in range(seg):
        j = (i + 1) % seg
        g.face([ra[i], ra[j], rb[j], rb[i]], sw, tuple(dirs[i] + dirs[j]), zr, shade)
    if caps:
        g.face(rb, sw, tuple(ax), zr, shade)
        g.face(ra, sw, tuple(-ax), zr, shade)


def blob(g, c, rx, ry, rz, sw, seg=7, rings=4, amp=0.15, seed=0, shade=1.0, zfloor=None, jit=0.1):
    """Irregular lump (rocks, shrubs): squashed sphere with radial noise, faces shaded unevenly."""
    r_ = random.Random(seed)
    rows = []
    for j in range(rings + 1):
        ph = math.pi * j / rings
        row = []
        for i in range(seg):
            th = 2 * math.pi * i / seg + (0.5 * j)
            k = 1.0 + r_.uniform(-amp, amp) if 0 < j < rings else 1.0
            z = c[2] - rz * math.cos(ph) * k
            if zfloor is not None:
                z = max(z, zfloor)
            row.append((c[0] + rx * math.sin(ph) * math.cos(th) * k, c[1] + ry * math.sin(ph) * math.sin(th) * k, z))
        rows.append(row)
    zr = (c[2] - rz, c[2] + rz)
    for j in range(rings):
        for i in range(seg):
            k = (i + 1) % seg
            if j == 0:
                pts = [rows[0][0], rows[1][k], rows[1][i]]
            elif j == rings - 1:
                pts = [rows[j][i], rows[j][k], rows[rings][0]]
            else:
                pts = [rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]]
            fc = [sum(p[q] for p in pts) / len(pts) for q in range(3)]
            g.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], fc[2] - c[2]), zr, shade * (1.0 + r_.uniform(-jit, jit)))


def lmq(g, pts, name, nrm, shade=1.0, two_sided=False, sub=None):
    """Quad (bl, br, tr, tl as seen from the front) textured from atlas rect `name` (inner rect), wound to nrm.
    sub = (u0, v0, u1, v1) fractions of the rect (v from the rect's top)."""
    x, y, w, h = RECT[name]
    if sub:
        u0, v0, u1, v1 = sub
        x, y, w, h = x + w * u0, y + h * v0, w * (u1 - u0), h * (v1 - v0)
    uv = [lm_lib.lm_uv(SLOT, x, y + h), lm_lib.lm_uv(SLOT, x + w, y + h), lm_lib.lm_uv(SLOT, x + w, y), lm_lib.lm_uv(SLOT, x, y)]
    pts = [tuple(p) for p in pts]
    if kit_lib.dot(kit_lib.newell(pts), nrm) < 0:
        pts, uv = pts[::-1], uv[::-1]
    cols = [g._col(p, shade) for p in pts]
    g._push(pts, uv, cols, lm_lib.SLOT_M_LM, False)
    if two_sided:   # 3 mm behind, else to_mesh's remove_doubles welds the copy onto the front and drops it
        n = Vector(kit_lib.newell(pts)).normalized() * 0.003
        back = [tuple(Vector(p) - n) for p in pts[::-1]]
        g._push(back, uv[::-1], [g._col(p, shade * 0.85) for p in back], lm_lib.SLOT_M_LM, False)


def dface(g, pts, sw, nrm, zr=None, shade=1.0, back_shade=0.85):
    """Two-sided thin face (railing bars, cloth): the back copy sits 3 mm behind so it survives the weld."""
    g.face(pts, sw, nrm, zr, shade)
    n = Vector(nrm).normalized() * 0.003
    g.face([tuple(Vector(p) - n) for p in pts], sw, tuple(-Vector(nrm)), zr, shade * back_shade)


def flag(g, top, along, w=2.4, h=1.6, tile="flag"):
    """Flag hanging from a pole top, stretched along `along` (2D), a gentle wave, two-sided."""
    d = Vector((along[0], along[1], 0)).normalized()
    n = Vector((-d.y, d.x, 0))
    top = Vector(top)
    cols = 4
    for i in range(cols):
        f0, f1 = i / cols, (i + 1) / cols
        o0 = n * 0.12 * math.sin(f0 * math.pi * 1.6)
        o1 = n * 0.12 * math.sin(f1 * math.pi * 1.6)
        sag0, sag1 = 0.12 * f0, 0.12 * f1
        bl = top + d * (w * f0) + o0 - ZV * (h + sag0)
        br = top + d * (w * f1) + o1 - ZV * (h + sag1)
        tr = top + d * (w * f1) + o1 - ZV * sag1
        tl = top + d * (w * f0) + o0 - ZV * sag0
        lmq(g, [bl, br, tr, tl], tile, tuple(n), 1.0, two_sided=True, sub=(f0, 0, f1, 1))


def flagpole(g, col, x, y, h=10.0, along=(1, 0), z=Z0, w=2.4, fh=1.6, base=True, tile="flag"):
    if base:
        g.cyl(x, y, z, z + 0.45, 0.32, 8, "stone_light", smooth_=False)
    g.cyl(x, y, z, z + h, 0.07, 8, "white", r1=0.045)
    g.sphere((x, y, z + h + 0.08), 0.1, 6, 3, "yellow")
    flag(g, (x, y, z + h - 0.1), along, w, fh, tile)
    col.box((x, y), (1, 0), 0.25, 0.25, z - 0.5, z + 3.5)


def lamp(g, col, x, y, z=Z0, h=4.6, sw="black"):
    """Square lamp post: slim pole, lantern with a glowing glass."""
    g.cyl(x, y, z, z + 0.5, 0.13, 8, sw, smooth_=False)
    g.cyl(x, y, z, z + h, 0.06, 6, sw)
    fr = Frame((x, y, z + h), (1, 0), (0, 1))
    obox(g, fr, -0.2, 0.2, -0.2, 0.2, 0.0, 0.5, "lamp", skip=())
    ring_prism(g, fr, [(-0.28, -0.28), (0.28, -0.28), (0.28, 0.28), (-0.28, 0.28)], 0.5, 0.7, sw, top_ring=[(0, 0)] * 4)
    col.box((x, y), (1, 0), 0.16, 0.16, z - 0.5, z + 3.5)


def bench(g, col, fr, x, y, length=2.2, z=Z0):
    """Granite block bench with a timber top."""
    obox(g, fr, x - length / 2, x + length / 2, y - 0.25, y + 0.25, z, z + 0.38, "stone_light", shade=0.95)
    obox(g, fr, x - length / 2 + 0.05, x + length / 2 - 0.05, y - 0.22, y + 0.22, z + 0.38, z + 0.46, "wood_light")
    c = fr.p(x, y)
    col.box(c, tuple(fr.X[:2]), length / 2, 0.26, z - 0.5, z + 0.46)
    g.ground_shadow(c[0], c[1], length * 0.55, 0.45, z, 0.6)


SKIN = ("pink", "wood_light", "skin_dark", "pink", "bread")
TOPS = ("red", "blue", "yellow", "white", "black", "coral", "teal_dark", "fabric_purple", "green", "mustard", "fabric_blue", "oxblood")
LEGS = ("fabric_blue", "black", "screen", "khaki", "metal", "wood_dark")
HAIR = ("black", "wood_dark", "wood_mid", "metal", "wood_dark")


def person(g, x, y, fwd, h=None, pose="stand", seed=0, z=Z0):
    """Low-poly passer-by (~140 tris): legs, torso, arms, head, hair. pose: stand / walk / photo / sit (seat at
    z + 0.46, knees forward)."""
    r_ = random.Random(seed)
    h = h or r_.uniform(1.6, 1.85)
    k = h / 1.75
    fr = facing((x, y, z), fwd)
    top, leg, skin, hair = r_.choice(TOPS), r_.choice(LEGS), r_.choice(SKIN), r_.choice(HAIR)
    stride = 0.12 * k if pose == "walk" else 0.0
    dz = 0.46 - 0.84 * k if pose == "sit" else 0.0    # the upper body drops onto the seat
    for s in (-1, 1):
        a = fr.p(s * 0.1 * k, 0, 0.84 * k + dz)
        if pose == "sit":
            kn = fr.p(s * 0.12 * k, 0.45 * k, 0.5)
            limb(g, a, kn, 0.075 * k, 0.065 * k, leg, 4)
            b = fr.p(s * 0.12 * k, 0.5 * k, 0.06 * k)
            limb(g, kn, b, 0.065 * k, 0.06 * k, leg, 4)
            foot = fr.sub(s * 0.12 * k, 0.5 * k)
        else:
            b = fr.p(s * 0.11 * k, s * stride, 0.06 * k)
            limb(g, a, b, 0.075 * k, 0.06 * k, leg, 4)
            foot = fr.sub(s * 0.11 * k, s * stride)
        obox(g, foot, -0.06 * k, 0.06 * k, -0.06 * k, 0.15 * k, 0, 0.07 * k, "black", skip=("bot",))
    limb(g, fr.p(0, 0, 0.82 * k + dz), fr.p(0, 0.01, 1.42 * k + dz), 0.17 * k, 0.2 * k, top, 4)
    for s in (-1, 1):
        sh = fr.p(s * 0.22 * k, 0, 1.38 * k + dz)
        if pose == "photo":
            hand = fr.p(s * 0.06 * k, 0.38 * k, 1.42 * k)
        elif pose == "walk":
            hand = fr.p(s * 0.27 * k, -s * 0.15 * k, 0.86 * k)
        elif pose == "sit":
            hand = fr.p(s * 0.2 * k, 0.3 * k, 0.62)
        else:
            hand = fr.p(s * 0.27 * k, 0.03 * k, 0.84 * k)
        limb(g, sh, hand, 0.055 * k, 0.045 * k, top, 4)
    if pose == "photo":
        obox(g, fr, -0.05 * k, 0.05 * k, 0.4 * k, 0.42 * k, 1.38 * k, 1.52 * k, "black", skip=())
    g.sphere(fr.p(0, 0, 1.58 * k + dz), 0.11 * k, 6, 4, skin)
    g.sphere(fr.p(0, -0.015 * k, 1.63 * k + dz), 0.115 * k, 6, 3, hair, sz=0.7)
    g.ground_shadow(x, y, 0.35, 0.35, z, 0.55)


def rails(g, col, pts, z=Z0, h=1.1, post=2.0, bar=0.25, sw="black", gaps=(), col_h=1.15):
    """Iron railing along a polyline of world (x, y) points: posts, top and mid rails, vertical bars (two-sided
    quads). gaps: [(segment index, t0, t1)] metres along that segment left open."""
    for si, (a, b) in enumerate(zip(pts, pts[1:])):
        a, b = Vector((a[0], a[1], z)), Vector((b[0], b[1], z))
        L = (b - a).length
        d = (b - a) / L
        n = Vector((-d.y, d.x, 0))
        spans = [(0.0, L)]
        for gi, t0, t1 in gaps:
            if gi == si:
                spans = [(s0, min(s1, t0)) for s0, s1 in spans if s0 < t0] + [(max(s0, t1), s1) for s0, s1 in spans if s1 > t1]
        for s0, s1 in spans:
            if s1 - s0 < 0.3:
                continue
            A, B = a + d * s0, a + d * s1
            for zz, ww in ((h, 0.07), (h * 0.18, 0.05)):
                g.beam(tuple(A + ZV * zz), tuple(B + ZV * zz), ww, ww, sw)
            npost = max(1, int((s1 - s0) / post))
            for i in range(npost + 1):
                p = A + d * ((s1 - s0) * i / npost)
                g.beam(tuple(p), tuple(p + ZV * (h + 0.06)), 0.08, 0.08, sw)
            nb = int((s1 - s0) / bar)
            for i in range(1, nb):
                p = A + d * ((s1 - s0) * i / nb)
                q0, q1 = p - d * 0.015, p + d * 0.015
                dface(g, [tuple(q0 + ZV * h * 0.18), tuple(q1 + ZV * h * 0.18), tuple(q1 + ZV * h), tuple(q0 + ZV * h)], sw, tuple(n), back_shade=1.0)
            mid = (A + B) / 2
            col.box((mid.x, mid.y), (d.x, d.y), (s1 - s0) / 2, 0.12, z - 0.5, z + col_h)


def tile_quad(g, fr, x0, x1, y0, y1, z, tile="paver"):
    """Ground tiles (kit palette tile) over a local rectangle, cells of the tile's own size."""
    step = kit_lib.TILES[tile][3]
    x = x0
    while x < x1 - 1e-6:
        xe = min(x1, x + step)
        y = y0
        while y < y1 - 1e-6:
            ye = min(y1, y + step)
            pts = [fr.p(x, y, z), fr.p(xe, y, z), fr.p(xe, ye, z), fr.p(x, ye, z)]
            fu, fv = (xe - x) / step, (ye - y) / step
            uvs = [kit_lib.tile_uv(tile, 0, 0), kit_lib.tile_uv(tile, fu, 0), kit_lib.tile_uv(tile, fu, fv), kit_lib.tile_uv(tile, 0, fv)]
            if kit_lib.dot(kit_lib.newell(pts), (0, 0, 1)) < 0:
                pts, uvs = pts[::-1], uvs[::-1]
            g._push(pts, uvs, [g._col(p, 1.0) for p in pts], 0, False)
            y = ye
        x = xe


def cypress(g, x, y, z=Z0, h=5.5, r=0.42, seed=0):
    """Slim cypress: a spindle of clipped foliage with a ragged skin and upright sprays breaking its outline."""
    rnd = random.Random(seed)
    g.cyl(x, y, z, z + 0.6, 0.09, 5, "wood_dark", smooth_=False)
    prof = [(0.50, 0.05), (0.92, 0.13), (1.0, 0.27), (0.95, 0.42), (0.82, 0.57), (0.62, 0.71), (0.40, 0.84), (0.17, 0.94), (0.02, 1.0)]
    n = 8
    ring = []
    for k, (q, t) in enumerate(prof):
        row = []
        for i in range(n):
            a = math.tau * (i + 0.5 * (k % 2)) / n
            rr = r * q * (1.0 + (0.15 if (i + k) % 2 else -0.11) + rnd.uniform(-0.07, 0.07))
            row.append((x + rr * math.cos(a), y + rr * math.sin(a), z + h * t + (rnd.uniform(-0.12, 0.12) if 0 < k < 8 else 0.0)))
        ring.append(row)
    tint = (0.21, 0.30, 0.17)
    X, Y, w, d = T.RECTS["leaves"]
    for k in range(8):
        for i in range(n):
            j, o = (i + 1) % n, k % 2
            a, b, c, e = ring[k][i], ring[k][j], ring[k + 1][(i + o) % n], ring[k + 1][(j + o) % n]
            for p, uv in (((a, b, c), ((0, 1), (1, 1), (0.5, 0))), ((b, e, c), ((1, 1), (1, 0), (0.5, 0)))):
                if kit_lib.dot(kit_lib.newell(p), (p[0][0] + p[1][0] + p[2][0] - 3 * x, p[0][1] + p[1][1] + p[2][1] - 3 * y, 0.3)) < 0:
                    p, uv = p[::-1], uv[::-1]
                fu, fv = 0.5 * (i % 2), 0.5 * (k % 2)
                sh = [(0.62 + 0.62 * min(1.0, (q[2] - z) / h * 1.3)) * rnd.uniform(0.9, 1.1) for q in p]
                g._push(list(p), [lm_lib.lm_uv(T.SLOT, X + w * (fu + 0.5 * u), Y + d * (fv + 0.5 * v)) for u, v in uv],
                        [tuple(min(1.0, m * q) for q in tint) + (1.0,) for m in sh], lm_lib.SLOT_M_LM, True)
    for k in range(13):
        t = 0.10 + 0.80 * k / 12
        q = next(a + (b - a) * (t - ta) / (tb - ta) for (a, ta), (b, tb) in zip(prof, prof[1:]) if t <= tb) * r
        a = 2.4 * k + rnd.uniform(-0.3, 0.3)
        z0, hh = z + h * t - 0.10, rnd.uniform(0.55, 0.80)
        at = lambda e, zz: (x + e * math.cos(a), y + e * math.sin(a), zz)
        T.pic(g, [at(q * 0.45, z0), at(q + 0.13, z0 + 0.05), at(q * 0.80 + 0.12, z0 + hh), at(q * 0.25, z0 + hh)], "spray", tuple(1.05 * v for v in tint), True)


# ======================================================================== KARTAL
def kartal(vis, colc):
    g = T.B(foot=0)      # bed, rock, plantings
    e = G()              # the steel eagle
    sq = G(ao=True)      # square dressing
    col = Col()
    cx, cy = 36.0, 4.0
    F = yaw_fwd(KARTAL_YAW)                           # looks NNW: the drivers coming along Beşiktaş Cd meet it three-quarter on
    ef = facing((cx, cy, 0.0), F)                      # eagle frame: x right wing, y forward (beak), z up
    BX = facing((0, 0, 0), yaw_fwd(-20.0)).X
    A = Vector((BX.x, BX.y))                          # the bed runs from the rock along the pavement, WNW
    bed = Frame((cx, cy, 0.0), (A.x, A.y), (-A.y, A.x))  # u along the bed, v across
    R_BED, U0, U1 = 2.45, 0.6, 7.5                    # capsule: end circles at u = U0 and U1
    KH = 0.45                                         # kerb height

    def capsule(r, n_end=10):
        pts = []
        for i in range(n_end + 1):   # far end (u = U1), from v = -r round to +r
            a = -math.pi / 2 + math.pi * i / n_end
            pts.append((U1 + r * math.cos(a), r * math.sin(a)))
        for i in range(n_end + 1):   # near end (u = U0)
            a = math.pi / 2 + math.pi * i / n_end
            pts.append((U0 + r * math.cos(a), r * math.sin(a)))
        return pts

    R_IN = R_BED - 0.62
    outer = capsule(R_BED)
    inner = capsule(R_IN)
    n = len(outer)
    dark = (0.50, 0.50, 0.53)
    for i in range(n):
        j = (i + 1) % n
        a0, a1 = outer[i], outer[j]
        b0, b1 = inner[i], inner[j]
        L = math.hypot(a1[0] - a0[0], a1[1] - a0[1])
        parts = max(1, round(L / 1.15))
        for q in range(parts):
            f0, f1 = q / parts, (q + 1) / parts
            m = lambda p, r, f: (p[0] + (r[0] - p[0]) * f, p[1] + (r[1] - p[1]) * f)
            o0, o1, i0, i1 = m(a0, a1, f0), m(a0, a1, f1), m(b0, b1, f0), m(b0, b1, f1)
            mo = Vector(bed.p((o0[0] + o1[0]) / 2, (o0[1] + o1[1]) / 2)) - Vector(bed.p((i0[0] + i1[0]) / 2, (i0[1] + i1[1]) / 2))
            t = tuple(c * (0.92 + 0.13 * ((i * 2 + q) % 3) / 2) for c in dark)
            lo = tuple(c * 0.72 for c in t)
            g.face([bed.p(*o0, Z0), bed.p(*o1, Z0), bed.p(*o1, Z0 + KH), bed.p(*o0, Z0 + KH)], "white", tuple(mo), None, lo)
            g.face([bed.p(*o0, Z0 + KH), bed.p(*o1, Z0 + KH), bed.p(*i1, Z0 + KH), bed.p(*i0, Z0 + KH)], "white", (0, 0, 1), None, t)
            g.face([bed.p(*i0, Z0 + KH - 0.14), bed.p(*i1, Z0 + KH - 0.14), bed.p(*i1, Z0 + KH), bed.p(*i0, Z0 + KH)], "white", tuple(-mo), None, lo)
    # granite frame on the paving round the bed (flat decal)
    frame_o = capsule(R_BED + 1.1, 8)
    frame_i = capsule(R_BED, 8)
    for i in range(len(frame_o)):
        j = (i + 1) % len(frame_o)
        g.face([bed.p(*frame_o[i], Z0 + 0.012), bed.p(*frame_o[j], Z0 + 0.012), bed.p(*frame_i[j], Z0 + 0.012),
                bed.p(*frame_i[i], Z0 + 0.012)], "concrete", (0, 0, 1), None, 0.92 + 0.06 * (i % 2))
    # bed fill: dark gravel with white pebbles round the rock, planting in drifts beyond
    fz = Z0 + KH - 0.1
    gravel = [p for p in inner if p[0] <= 3.4] + [(3.4, R_IN), (3.4, -R_IN)]
    gravel.sort(key=lambda p: math.atan2(p[1], p[0] - 1.2))
    T.tex_poly(g, [bed.p(x, y, fz) for x, y in gravel], gravel, ("granite", 1.1, (0.50, 0.51, 0.55)), (0, 0, 1))
    rock = (0.35, 0.0)
    for k in range(64):
        a, rr = rng.uniform(0, 2 * math.pi), R_IN * math.sqrt(rng.uniform(0.0, 0.94))
        u, v = U0 + rr * math.cos(a), rr * math.sin(a)
        if ((u - rock[0]) / 1.62) ** 2 + (v / 1.30) ** 2 < 1.0:
            continue
        p = bed.p(u, v, fz)
        white = k % 3 != 0
        T.lathe(g, p[0], p[1], [(0.0, fz - 0.01), (rng.uniform(0.05, 0.10), fz + 0.025), (0.0, fz + rng.uniform(0.05, 0.08))], 5,
                "white" if white else "steel", True, rng.uniform(0.8, 1.0) if white else 0.8, a0=a)

    def inside(u, v):
        """Distance to the edge of the planted area (negative outside)."""
        e = R_IN - abs(v) if u <= U1 else R_IN - math.hypot(u - U1, v)
        d = math.hypot((u - rock[0]) / 1.85, v / 1.55) - 1.0
        return min(e, (u - 1.55 - 0.35 * math.sin(v * 1.7)), d * 1.6)

    def kind_at(u, v):
        n = noise.noise(Vector((u * 0.55, v * 0.75, 3.1)))
        if u < 3.0 - 0.5 * abs(v):
            return "heather" if n > -0.05 else "lavender"
        if abs(v) > 1.25 + 0.3 * n:
            return "lavender" if n > -0.15 else "purple"
        if u > 7.2:
            return "green"
        return "nandina" if n > -0.12 else "green"

    K.planting(g, bed, inside, 1.5, U1 + R_IN, -R_IN, R_IN, fz, kind_at)

    # the granite boulder, the talons on its crown; the red "100" plaque on its front
    rc = Vector(bed.p(*rock, 0.0))
    zt = fz + 1.42
    n0 = len(g.f)
    K.boulder(g, (rc.x, rc.y, fz + 0.42), (A.x, A.y), 1.78, 1.42, 1.0, 3, (0.94, 0.80, 0.62), fz - 0.05)
    K.plaque(g, n0, Frame((rc.x, rc.y, 0.0), ef.X, ef.Y), 0.0, fz + 0.62, 1.0, 0.42)

    K.eagle(e, Frame((rc.x, rc.y, zt), ef.X, ef.Y).sub(0.0, -0.12))
    e.ground_shadow(cx, cy, 2.6, 2.0, Z0 + KH, 0.5)

    # collision: the bed (kerb, rock, plantings, the statue above them) as convex pieces
    def cpt(u, v):
        p = bed.p(u, v)
        return (p[0], p[1])
    col.prism([cpt(U0, -R_BED), cpt(U1, -R_BED), cpt(U1, R_BED), cpt(U0, R_BED)], Z0 - 0.5, Z0 + 1.7)
    for uc, sgn in ((U1, 1), (U0, -1)):
        for half in ((0, 1), (-1, 0)):
            angs = [math.pi / 2 * (half[0] + t / 2) for t in range(3)]
            ring = [cpt(uc, 0)] + [cpt(uc + sgn * R_BED * math.cos(a), R_BED * math.sin(a) * (1 if sgn > 0 else -1)) for a in angs]
            ring = sorted(ring, key=lambda p: math.atan2(p[1] - sum(q[1] for q in ring) / 4, p[0] - sum(q[0] for q in ring) / 4))
            col.hull([(x, y, Z0 - 0.5) for x, y in ring] + [(x, y, Z0 + 1.7) for x, y in ring])

    # ---- the square round it: two flags on the seaward side, lamps, benches, people; all of them off the lines from
    # Beşiktaş Cd (WNW), the meydan (SSW) and the cutscene camera (E) to the bird
    for x, y in ((38.4, -4.0), (41.6, -6.6)):
        flagpole(sq, col, x, y, 9.5, along=(BX.x, BX.y), w=2.4, fh=1.6)
    for x, y in ((21.5, -2.2), (48.6, 9.2)):
        lamp(sq, col, x, y)
    bench(sq, col, bed, 4.5, 3.6, 2.4)
    bench(sq, col, bed, 7.6, 3.6, 2.4)
    bench(sq, col, bed, 6.0, -3.6, 2.4)
    people = [  # (u, v, pose, facing target) round the statue; the cutscene marks east of the rock stay clear
        (-2.2, 5.4, "stand", "eagle"), (0.5, -4.2, "photo", "eagle"), (3.0, 6.2, "stand", "eagle"),
        (-1.2, -4.2, "stand", "eagle"), (4.5, 3.6, "sit", None), (7.6, 3.6, "sit", None), (6.0, -3.6, "sit", None),
        (5.5, 6.5, "walk", (1, 0)), (9.8, 4.6, "walk", (-1, 0.2)), (13.0, 3.0, "stand", (-0.2, 1)), (12.6, 3.9, "stand", (0.2, -1)),
    ]
    for k, (u, v, pose, tgt) in enumerate(people):
        p = bed.p(u, v)
        if tgt == "eagle":
            fw = (cx - p[0], cy - p[1])
        elif tgt is None:   # on a bench, facing the bed
            fw = (-bed.Y.x, -bed.Y.y) if v > 0 else (bed.Y.x, bed.Y.y)
        else:
            dd = bed.v(*tgt)
            fw = (dd.x, dd.y)
        person(sq, p[0], p[1], fw, None, pose, seed=300 + k)
    vis.objects.link(bpy.data.objects.new("lmx_kartal", lm_lib.to_mesh(e, "lmx_kartal")))
    vis.objects.link(bpy.data.objects.new("lmx_kartal_bed", lm_lib.to_mesh(g, "lmx_kartal_bed")))
    vis.objects.link(bpy.data.objects.new("lmx_kartal_square", lm_lib.to_mesh(sq, "lmx_kartal_square")))
    colc.objects.link(bpy.data.objects.new("COL_landmarks_kartal", col.mesh("COL_landmarks_kartal")))
    return {"eagle": e.tris(), "bed": g.tris(), "square": sq.tris()}


# ======================================================================== BARBAROS
def put(g, fr, z=0.0):
    """Moves a builder's faces from local coordinates into the frame."""
    g.v = [fr.p(v[0], v[1], v[2] + z) for v in g.v]


def barbaros(vis, colc):
    sq = G(ao=True)    # flags, lamps, benches, people
    col = Col()
    F = yaw_fwd(-5.0)  # the admiral looks out over the Bosphorus (south)
    fr = facing((148.0, 6.0, 0.0), F)
    g, fgs = A.monument()
    # the square round the steps: a wide band of light granite
    ring = [((-9.0, -7.6), (-6.6, 9.0)), ((6.6, -7.6), (9.0, 9.0)), ((-6.6, -7.6), (6.6, -5.2)), ((-6.6, 6.6), (6.6, 9.0))]
    for (x0, y0), (x1, y1) in ring:
        T.tex_poly(g, [(x0, y0, 0.012), (x1, y0, 0.012), (x1, y1, 0.012), (x0, y1, 0.012)], [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                   ("ashlar", 6.0, (0.84, 0.82, 0.78)), (0, 0, 1))
    put(g, fr, Z0)
    put(fgs, fr, Z0)
    # two flagpoles flanking the front, granite benches on the sides, lamps
    for xs, ys in ((-10.6, 4.4), (8.2, 8.4)):      # clear of the bronzes and the türbe in the drivers' views
        p = fr.p(xs, ys)
        flagpole(sq, col, p[0], p[1], 12.0, along=(-fr.X.x, -fr.X.y) if xs > 0 else tuple(fr.X[:2]), w=3.0, fh=2.0)
    for y in (-2.0, 2.5):
        bench(sq, col, Frame(fr.p(-8.0, y), fr.Y, -fr.X), 0.0, 0.0, 2.6)
        bench(sq, col, Frame(fr.p(8.0, y), fr.Y, fr.X), 0.0, 0.0, 2.6)
    for xs, ys in ((-12.0, -5.0), (8.6, -5.5)):
        p = fr.p(xs, ys)
        lamp(sq, col, p[0], p[1])
    for k, (x, y, pose, f) in enumerate(((-3.0, 8.6, "photo", (0, -1)), (2.4, 8.2, "stand", (0, -1)), (4.0, 9.0, "walk", (1, 0)),
                                        (-7.6, 0.2, "stand", (1, 0)), (7.4, -6.6, "walk", (-1, 0)))):
        p = fr.p(x, y)
        dd = fr.v(*f)
        person(sq, p[0], p[1], (dd.x, dd.y), None, pose, seed=400 + k)

    # collision: the stepped platform (solid, the car cannot climb it) and the pedestal + stele above it
    def C(x, y):
        p = fr.p(x, y)
        return (p[0], p[1])
    col.prism([C(-6.6, -5.2), C(6.6, -5.2), C(6.6, 6.6), C(-6.6, 6.6)], Z0 - 0.5, Z0 + 1.0)
    col.prism([C(-2.7, -3.9), C(2.7, -3.9), C(2.2, 2.7), C(-2.2, 2.7)], Z0 + 0.5, Z0 + 12.0)

    for name, b in (("lmx_barbaros", g), ("lmx_barbaros_figures", fgs), ("lmx_barbaros_square", sq)):
        vis.objects.link(bpy.data.objects.new(name, lm_lib.to_mesh(b, name)))
    t = turbe(vis, col)
    colc.objects.link(bpy.data.objects.new("COL_landmarks_barbaros", col.mesh("COL_landmarks_barbaros")))
    return {"monument": g.tris(), "figures": fgs.tris(), "square": sq.tris(), "turbe": t}


def turbe(vis, col):
    """The türbe in its walled garden with cypresses and old gravestones."""
    c = (156.0, 24.5)   # east of the Bulvar axis so the monument stays in view from it
    fr = facing((c[0], c[1], 0.0), (0.0, 1.0))     # porch towards the Beşiktaş Cd side (north)
    zr = (Z0, Z0 + 11.0)
    b = A.turbe()
    put(b, fr, Z0)
    g = G(ao=True)
    # garden: grass, low stone wall + iron grid fence round 9.6 x 11.8 m, gate on the north
    XW, Y0g, Y1g = 4.8, -5.4, 6.4
    g.face([fr.p(-XW, Y0g, Z0 + 0.03), fr.p(XW, Y0g, Z0 + 0.03), fr.p(XW, Y1g, Z0 + 0.03), fr.p(-XW, Y1g, Z0 + 0.03)], "plant", (0, 0, 1), None, 0.82)
    obox(g, fr, -1.0, 1.0, 5.3, Y1g + 0.2, Z0, Z0 + 0.06, "stone_light", 0.92, zr)
    corners = [fr.p(-XW, Y1g), fr.p(-XW, Y0g), fr.p(XW, Y0g), fr.p(XW, Y1g)]
    for i, (a, e) in enumerate(zip(corners, corners[1:] + corners[:1])):
        P, Q = Vector(a), Vector(e)
        d = (Q - P).normalized()
        lo = Frame(a, d, (-d.y, d.x))
        L = (Q - P).length
        spans = [(-0.2, L / 2 - 1.0), (L / 2 + 1.0, L + 0.2)] if i == 3 else [(-0.2, L + 0.2)]   # the gate (north)
        for s0, s1 in spans:
            obox(g, lo, s0, s1, -0.22, 0.22, Z0, Z0 + 0.52, "stone_light", 0.92, zr)
            obox(g, lo, s0 - 0.05, s1 + 0.05, -0.29, 0.29, Z0 + 0.52, Z0 + 0.64, "stone_light", 1.02, zr)
            m = Vector(lo.p((s0 + s1) / 2, 0))
            col.box((m.x, m.y), (d.x, d.y), (s1 - s0) / 2, 0.25, Z0 - 0.5, Z0 + 1.7)
    rails(g, Col(), [(p[0], p[1]) for p in corners] + [(corners[0][0], corners[0][1])], z=Z0 + 0.64, h=0.95, post=1.8, bar=0.3,
          gaps=[(3, XW - 1.0, XW + 1.0)])
    oc = [fr.p(x, y) for x, y in T.octagon(0, -0.6, 3.75)]
    col.prism([(oc[i][0], oc[i][1]) for i in (0, 1, 2, 3)], Z0 - 0.5, Z0 + 8.0)
    col.prism([(oc[i][0], oc[i][1]) for i in (3, 4, 5, 0)], Z0 - 0.5, Z0 + 8.0)
    ya = max(y for x, y in T.octagon(0, -0.6, 3.62))
    col.prism([fr.p(-2.1, ya - 0.2)[:2], fr.p(2.1, ya - 0.2)[:2], fr.p(2.1, ya + 2.5)[:2], fr.p(-2.1, ya + 2.5)[:2]], Z0 - 0.5, Z0 + 5.0)
    cy = T.B(foot=0)
    for k, (x, y, h) in enumerate(((-4.15, -4.7, 5.9), (4.15, -4.7, 5.3), (4.2, -2.9, 4.7))):      # all behind the türbe
        p = fr.p(x, y)
        cypress(cy, p[0], p[1], Z0, h, 0.42, seed=k)
    for k, (x, y) in enumerate(((-2.6, -4.8), (-1.8, -4.9), (2.2, -4.8), (2.9, -4.7), (-4.3, 2.2))):
        sf = fr.sub(x, y, 0.0, rot=rng.uniform(-0.1, 0.1))
        obox(g, sf, -0.15, 0.15, -0.06, 0.06, Z0, Z0 + 1.0, "white", 0.9)
        g.sphere(sf.p(0, 0, Z0 + 1.12), 0.14, 6, 3, "white", sz=1.2)
    for name, o in (("lmx_barbaros_turbe", b), ("lmx_barbaros_garden", g), ("lmx_barbaros_cypresses", cy)):
        vis.objects.link(bpy.data.objects.new(name, lm_lib.to_mesh(o, name)))
    return b.tris() + g.tris() + cy.tris()


# ======================================================================== ISKELE
PIER0 = Vector((74.0, -74.0))
PIER_U = (Vector((82.0, -112.0)) - PIER0).normalized()    # seaward along the pier
PIER_N = Vector((-PIER_U.y, PIER_U.x))                   # east
T_FRONT = 36.5                                           # building front (portal side) along the pier


def iskele_frame(t0=T_FRONT):
    o = PIER0 + PIER_U * t0
    return Frame((o.x, o.y, 0.0), (-PIER_N.x, -PIER_N.y), (PIER_U.x, PIER_U.y))   # x west: right-handed


def iskele(vis, colc):
    """The terminal at the end of its pier: x west, y seaward, front (portal) at y = 0; the berth is on the east side."""
    hd = G(ao=True)      # pier head in world coordinates: lamps, flags, people
    hl = T.B(foot=0, top=0.5)      # pier head in local coordinates: deck, quay walls, railings, bollards, gangway
    col = Col()
    fr = iskele_frame()

    def C(x, y):
        q = fr.p(x, y)
        return (q[0], q[1])
    HX0, HX1, HY0, HY1 = -20.0, 20.0, -5.5, 15.5
    PY_END = (Vector((82.0, -112.0)) - PIER0).length - T_FRONT   # the pier walk (city_piers keeps its own deck) ends here
    for (a0, a1, b0, b1) in ((HX0, -7.0, HY0, HY1), (7.0, HX1, HY0, HY1), (-7.0, 7.0, PY_END, HY1)):
        tile_quad(hd, fr, a0, a1, b0, b1, Z0, "paver")
        col.prism([C(a0, b0), C(a1, b0), C(a1, b1), C(a0, b1)], -3.0, Z0)
    # quay walls: dark wet foot, stone, a light coping; timber fenders on the berth side
    for (xa, ya), (xb, yb) in (((HX0, HY0), (-7.0, HY0)), ((7.0, HY0), (HX1, HY0)), ((HX1, HY0), (HX1, HY1)), ((HX1, HY1), (HX0, HY1)), ((HX0, HY1), (HX0, HY0))):
        Q = T.Fr((xa, ya, 0), (xb - xa, yb - ya, 0))
        L = math.hypot(xb - xa, yb - ya)
        for z0, z1, mat in ((WZ - 1.15, WZ + 0.15, ("ashlar", 4.2, (0.30, 0.33, 0.32))), (WZ + 0.15, -0.14, ("ashlar", 4.2, (0.66, 0.63, 0.57)))):
            T.rect(hl, Q, 0, L, z0, z1, 0.0, mat)
        T.obox(hl, Q, 0, L, -0.14, 0.03, -0.38, 0.07, "stone_light", shade=0.95)
    # the causeway's flanks (city_piers) get the same stone, 3 cm in front of them and below the deck's edge
    for s in (-1, 1):
        ya, yb = (1.0 - T_FRONT, HY0) if s > 0 else (HY0, 1.0 - T_FRONT)
        Q = T.Fr((7.0 * s, ya, 0), (0, yb - ya, 0))
        L = abs(yb - ya)
        for z0, z1, mat in ((WZ - 1.15, WZ + 0.15, ("ashlar", 4.2, (0.30, 0.33, 0.32))), (WZ + 0.15, -0.17, ("ashlar", 4.2, (0.66, 0.63, 0.57)))):
            T.rect(hl, Q, 0, L, z0, z1, 0.03, mat)
        T.obox(hl, Q, 0, L, -0.17, -0.025, -0.02, 0.10, "stone_light", skip=("back",), shade=0.95)
    for k in range(9):
        y = HY0 + 1.5 + k * 2.3
        T.bx(hl, HX0 - 0.32, HX0 - 0.05, y - 0.17, y + 0.17, WZ - 0.7, 0.02, "wood_dark", 0.9, skip=("bottom",))
    e = 0.3
    I.railing(hl, [(HX0 + e, 12.6), (HX0 + e, HY1 - e), (HX1 - e, HY1 - e), (HX1 - e, HY0 + e), (7.2, HY0 + e)])
    I.railing(hl, [(-7.2, HY0 + e), (HX0 + e, HY0 + e), (HX0 + e, 9.4)])
    for (xa, ya), (xb, yb) in (((HX0 + e, HY0), (HX0 + e, HY1)), ((HX0, HY1 - e), (HX1, HY1 - e)), ((HX1 - e, HY1), (HX1 - e, HY0)), ((HX0, HY0 + e), (-7.2, HY0 + e)),
                               ((7.2, HY0 + e), (HX1, HY0 + e))):
        m = fr.p((xa + xb) / 2, (ya + yb) / 2)
        d = fr.v(xb - xa, yb - ya)
        col.box((m[0], m[1]), (d.x / d.length, d.y / d.length), d.length / 2, 0.08, Z0 - 0.5, Z0 + 1.15)
    for k in range(4):
        y = (-3.6, 1.4, 6.4, 14.2)[k]
        T.lathe(hl, HX0 + 1.0, y, [(0.24, 0.0), (0.17, 0.12), (0.17, 0.42), (0.28, 0.50), (0.24, 0.62), (0.0, 0.66)], 8, "black", False, 1.3)
        p = fr.p(HX0 + 1.0, y)
        col.box((p[0], p[1]), (1, 0), 0.25, 0.25, Z0 - 0.5, Z0 + 0.6)
    # gangway through the gap in the railing
    T.bx(hl, HX0 - 1.0, HX0 + 0.6, 10.1, 11.9, 0.05, 0.15, "steel", 1.0, skip=())
    for y in (10.1, 11.9):
        G2 = T.Fr((HX0 - 1.0, y, 0), (1, 0, 0))
        T.pic(hl, [G2.p(0, 0.15), G2.p(1.5, 0.15), G2.p(1.5, 1.15), G2.p(0, 1.15)], "ship_rail", 1.0, True)
    # benches and tubs along the front of the wings, clear of the portal's stage
    for x in (10.9, -10.9):
        bench(hd, col, fr, x, -0.75, 2.4)
    put(hl, fr, Z0)
    for x, y in ((HX0 + 1.3, HY0 + 1.3), (HX0 + 1.3, HY1 - 1.3), (HX1 - 1.4, HY1 - 1.3), (HX1 - 1.4, 2.2)):
        p = fr.p(x, y)
        lamp(hd, col, p[0], p[1], h=4.2)
    p = fr.p(15.6, -4.3)
    flagpole(hd, col, p[0], p[1], 11.0, along=tuple(fr.X[:2]), w=2.7, fh=1.8)
    p = fr.p(18.9, -4.3)
    flagpole(hd, col, p[0], p[1], 9.4, along=tuple(fr.X[:2]), w=1.9, fh=1.27, tile="ibb_flag")
    for k, (x, y, pose, f) in enumerate(((17.4, 3.0, "stand", (1, 0)), (17.0, 4.2, "stand", (1, 0.2)), (-17.6, 6.0, "stand", (-1, 0)),
                                        (-17.8, 8.6, "walk", (0, 1)), (17.7, 12.5, "photo", (0, 1)), (12.5, -3.4, "walk", (-1, 0)))):
        q = fr.p(x, y)
        dd = fr.v(*f)
        person(hd, q[0], q[1], (dd.x, dd.y), None, pose, seed=500 + k)
    # the terminal
    g = I.terminal()
    put(g, fr, Z0)
    for (a0, a1, b0, b1, h) in ((-15.0, -6.8, 0.0, 13.0, 9.0), (6.8, 15.0, 0.0, 13.0, 9.0), (-6.8, 6.8, 1.9, 13.0, 9.0), (-11.0, 11.0, 13.0, 15.1, 4.5)):
        col.prism([C(a0, b0), C(a1, b0), C(a1, b1), C(a0, b1)], Z0 - 0.5, Z0 + h)
    for s in (-1, 1):
        ring = T.octagon(s * 13.6, 11.8, 2.65)
        col.prism([C(*ring[i]) for i in range(4)], Z0 - 0.5, Z0 + 9.0)
        col.prism([C(*ring[i]) for i in (3, 4, 5, 6)], Z0 - 0.5, Z0 + 9.0)
        col.prism([C(*ring[i]) for i in (6, 7, 0, 3)], Z0 - 0.5, Z0 + 9.0)
    # the kit's ticket booth, on the other side of the causeway: it stood in the way of the view of the portal
    b = p_ticket_booth()
    # its two signs lie 1 and 11 mm off their boards: 2.5 cm more keeps them from flickering
    b.v = [(v[0] + 0.025 * (abs(v[0] - 1.111) < 4e-4), v[1] - 0.025 * (abs(v[1] + 1.181) < 4e-4), v[2]) for v in b.v]
    q = fr.p(-5.2, 11.5 - T_FRONT)
    bf = facing((q[0], q[1], 0.0), (fr.Y.x, fr.Y.y))      # its window looks at the shore
    put(b, bf, Z0)
    vis.objects.link(bpy.data.objects.new("lmx_iskele_booth", lm_lib.to_mesh(b, "lmx_iskele_booth")))
    col.box((q[0], q[1]), tuple(bf.X[:2]), 1.12, 0.85, Z0 - 0.5, Z0 + 2.6)
    # the vapur alongside, bow to the shore
    c = fr.p(-26.0, 5.0)
    vf = Frame((c[0], c[1], WZ), -fr.X, -fr.Y)
    v = W.build()
    put(v, vf)
    vg = G()
    flag(vg, vf.p(0, -29.0, 7.9), (-vf.Y.x, -vf.Y.y), 2.0, 1.33)
    flag(vg, vf.p(0.2, -13.75, 15.1), tuple(vf.X[:2]), 1.35, 0.9, "ibb_flag")
    for k, (x, y, z) in enumerate(((4.6, -24.0, 1.7), (-4.4, -22.6, 4.35), (4.9, 8.6, 4.38), (4.7, 10.4, 4.38))):
        q = vf.p(x, y)
        dd = vf.v(1 if x > 0 else -1, 0)
        person(vg, q[0], q[1], (dd.x, dd.y), None, "stand", seed=600 + k, z=WZ + z)
    V = lambda x, y: tuple(vf.p(x, y)[:2])
    col.prism([V(-5.6, -28.0), V(5.6, -28.0), V(5.6, 15.5), V(-5.6, 15.5)], WZ - 3.0, WZ + 9.0)
    col.prism([V(-5.6, 15.5), V(5.6, 15.5), V(3.4, 23.5), V(-3.4, 23.5)], WZ - 3.0, WZ + 7.0)
    col.prism([V(-3.4, 23.5), V(3.4, 23.5), V(0.0, 28.5)], WZ - 3.0, WZ + 6.0)
    for name, b in (("lmx_iskele", g), ("lmx_iskele_head", hl), ("lmx_iskele_dressing", hd), ("lmx_iskele_vapur", v), ("lmx_iskele_vapur_crew", vg)):
        vis.objects.link(bpy.data.objects.new(name, lm_lib.to_mesh(b, name)))
    colc.objects.link(bpy.data.objects.new("COL_landmarks_iskele", col.mesh("COL_landmarks_iskele")))
    return {"terminal": g.tris(), "head": hl.tris() + hd.tris(), "vapur": v.tris() + vg.tris()}


# ======================================================================== main
def near(x, y, kinds, r=1.2):
    """dress_clear rule for the kit placements standing at (x, y)."""
    return {"poly": [[x - r, y - r], [x + r, y - r], [x + r, y + r], [x - r, y + r]], "kinds": kinds}


def main():
    vis, colc, far = lm_lib.new_scene()
    stats = {n: f(vis, colc) for n, f in (("kartal", kartal), ("barbaros", barbaros), ("iskele", iskele))}
    total = lm_lib.stats(vis)
    print("SQUARE tris", total, json.dumps(stats))
    patch = {
        "replace": ["lm_kartal", "lm_kartal_base", "lm_barbaros", "lm_barbaros_plinth", "lm_iskele", "lm_iskele_head", "lm_vapur"],
        "col_clear": [
            [[27.0, -5.0], [45.0, -5.0], [45.0, 13.0], [27.0, 13.0]],
            [[139.0, -3.0], [157.0, -3.0], [157.0, 15.0], [139.0, 15.0]],
            [[56.0, -100.0], [110.0, -100.0], [110.0, -150.0], [56.0, -150.0]],
        ],
        "bld_clear": [],
        "dress_clear": [
            # Kartal: the plane trees between Beşiktaş Cd. and the eagle, the street lamp on the approach line
            *(near(x, y, ["K_tree", "K_tree_park"]) for x, y in ((24.0, 7.3), (34.8, 13.3), (44.4, 12.4))),
            near(22.1, 10.6, ["K_lamp_street"]),
            # Barbaros: trees, a lamp and a cart in the two views of the monument
            *(near(x, y, ["K_tree", "K_tree_park"]) for x, y in ((134.2, 5.3), (134.5, -0.5), (140.1, -7.1), (128.5, -1.3), (129.6, -5.3), (130.7, -9.2),
                                                                (156.6, -3.0), (160.1, -4.4), (152.7, -11.1), (159.3, 11.4), (161.5, -0.5), (161.6, 25.4), (169.1, 2.7))),
            near(156.7, -7.8, ["K_lamp_street"]),
            near(155.7, -10.3, ["K_simit_cart"]),
            # cut by the türbe's garden wall and by the seaward flagpole
            near(158.3, 18.5, ["K_tea_table"]),
            near(157.6, -0.3, ["K_planter"]),
            # İskele: rebuilt on the other side of the causeway
            near(70.7, -83.9, ["K_ticket_booth"]),
        ],
        "far_clear": [],
        "spots": {"kartal": [36.0, 4.0], "barbaros": [148.0, 6.0], "iskele": [82.2, -113.0]},
    }
    lm_lib.save(GROUP, patch)
    print("SAVED", os.path.join(lm_lib.LM_DIR, GROUP, GROUP + ".blend"))


main()
