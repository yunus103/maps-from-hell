# Signature landmarks, group "square": Beşiktaş İskele Meydanı.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/square/build_square.py
# Builds from scratch (deterministic) and writes square.blend (LM_VIS / LM_COL / LM_FAR) + patch.json:
#   kartal    the Kara Kartal Anıtı (2023, Bülent Çınar): an eagle of stainless tubes, wings raised in a V, gripping a
#             granite boulder at the end of a long planting bed (gravel round the rock, red photinia, heather),
#             the red İBB "100" plaque; flags, lamps, benches and people round it on the square.
#   barbaros  the Barbaros Hayreddin Paşa Anıtı (1944): three bronze figures (the admiral in turban and kaftan, two
#             levents, one with the banner) on a ship-prow pedestal before the stone "sail" stele, bronze reliefs on
#             its flanks, the inscription on its back (the side the Bulvar sees), a wide stepped platform, two flags;
#             behind it the Barbaros türbe (octagon, lead dome, porch) in its railed garden with cypresses.
#   iskele    the Beşiktaş İskelesi (Şehir Hatları terminal, First National style): two pavilions round the portal
#             (keel arch with its lattice, the "BEŞİKTAŞ İSKELESİ" band, the çini calligraphy frieze), the square
#             tower with çini and the lattice window, the octagonal lantern with its crescent finial, deep timber
#             eaves and tile roofs; the pier head with iron railings, bollards, lamps, the flag; a white vapur with
#             a dark funnel band berthed on the east side with its gangway.
# Atlas: slot 11 (atlas/slot11.png from make_atlas.py, pixel rects in atlas/rects.json).
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))), "tools", "map"))
import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from lm_lib import G, Col  # noqa: E402

GROUP = "square"
SLOT = lm_lib.SLOTS[GROUP][0]
RECT = json.load(open(os.path.join(HERE, "atlas", "rects.json"), encoding="utf-8"))
Z0 = 0.15          # plaza / pier deck level
WZ = -1.2          # sea level
ZV = Vector((0.0, 0.0, 1.0))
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


def circle(cx, cy, r, n, a0=0.0):
    return [(cx + r * math.cos(a0 + 2 * math.pi * i / n), cy + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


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


def wall_lm(g, fr, a0, a1, z0, z1, off, name, out, shade=1.0, sub=None):
    """Atlas panel on a wall plane: local x from a0 to a1 along fr.X at y = off, facing out (local direction)."""
    o = fr.v(*out)
    lmq(g, [fr.p(a0, off, z0), fr.p(a1, off, z0), fr.p(a1, off, z1), fr.p(a0, off, z1)], name, tuple(o), shade, sub=sub)


def flag(g, top, along, w=2.4, h=1.6):
    """Turkish flag hanging from a pole top, stretched along `along` (2D), a gentle wave, two-sided."""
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
        lmq(g, [bl, br, tr, tl], "flag", tuple(n), 1.0, two_sided=True, sub=(f0, 0, f1, 1))


def flagpole(g, col, x, y, h=10.0, along=(1, 0), z=Z0, w=2.4, fh=1.6, base=True):
    if base:
        g.cyl(x, y, z, z + 0.45, 0.32, 8, "stone_light", smooth_=False)
    g.cyl(x, y, z, z + h, 0.07, 8, "white", r1=0.045)
    g.sphere((x, y, z + h + 0.08), 0.1, 6, 3, "yellow")
    flag(g, (x, y, z + h - 0.1), along, w, fh)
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


def cypress(g, x, y, z=Z0, h=7.0, r=0.8, seed=0):
    r_ = random.Random(seed)
    g.cyl(x, y, z, z + 0.8, 0.12, 5, "wood_dark", smooth_=False)
    rows = 5
    for j in range(rows):
        z0 = z + 0.5 + (h - 0.5) * j / rows
        z1 = z + 0.5 + (h - 0.5) * (j + 1) / rows
        f0 = math.sin(math.pi * (0.15 + 0.85 * j / rows)) ** 0.7
        f1 = math.sin(math.pi * (0.15 + 0.85 * (j + 1) / rows)) ** 0.7 if j < rows - 1 else 0.0
        g.cyl(x, y, z0, z1, r * f0 + 0.05, 6, "green_dark" if j % 2 else "plant_dark", r1=r * f1 + 0.02, smooth_=False,
              rot=r_.uniform(0, 1))


def card_tree(g, x, y, z, h, w, shade=1.0):
    g.cyl(x, y, z, z + h * 0.45, 0.16, 5, "wood_dark", smooth_=False)
    a0 = rng.uniform(0, math.pi)
    for k in range(3):
        a = a0 + k * math.pi / 3
        d = (math.cos(a), math.sin(a))
        z0, z1 = z + h * 0.25, z + h
        pts = [(x - d[0] * w / 2, y - d[1] * w / 2, z0), (x + d[0] * w / 2, y + d[1] * w / 2, z0),
               (x + d[0] * w / 2, y + d[1] * w / 2, z1), (x - d[0] * w / 2, y - d[1] * w / 2, z1)]
        g.card(pts, "tree", (-d[1], d[0], 0), shade=shade)


def stone_bands(g, fr, x0, x1, y, z0, z1, out, sw="stone_light", band=0.55, zr=None, shade=1.0, seed=0):
    """A wall face split into masonry courses (alternating shade): the cut-stone look without textures."""
    r_ = random.Random(seed)
    z = z0
    i = 0
    o = fr.v(*out)
    while z < z1 - 1e-6:
        ze = min(z1, z + band)
        g.face([fr.p(x0, y, z), fr.p(x1, y, z), fr.p(x1, y, ze), fr.p(x0, y, ze)], sw, tuple(o), zr,
               shade * (0.95 + 0.07 * (i % 2) + r_.uniform(-0.02, 0.02)))
        z, i = ze, i + 1


# ======================================================================== KARTAL
def kartal(vis, colc):
    g = G(ao=True)       # bed, rock, plantings
    e = G()              # the steel eagle
    sq = G(ao=True)      # square dressing
    col = Col()
    cx, cy = 36.0, 4.0
    F = yaw_fwd(-20.0)                                # looks SSW, out over the square to the sea
    ef = facing((cx, cy, 0.0), F)                      # eagle frame: x right wing, y forward (beak), z up
    A = Vector((ef.X.x, ef.X.y))                      # the bed runs from the rock towards the eagle's right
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

    outer = capsule(R_BED)
    inner = capsule(R_BED - 0.32)
    zr = (Z0, Z0 + KH)
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        a0, a1 = outer[i], outer[j]
        b0, b1 = inner[i], inner[j]
        mo = Vector(bed.p((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)) - Vector(bed.p((b0[0] + b1[0]) / 2, (b0[1] + b1[1]) / 2))
        g.face([bed.p(*a0, Z0), bed.p(*a1, Z0), bed.p(*a1, Z0 + KH), bed.p(*a0, Z0 + KH)], "stone_light", tuple(mo), zr, 0.92)
        g.face([bed.p(*a0, Z0 + KH), bed.p(*a1, Z0 + KH), bed.p(*b1, Z0 + KH), bed.p(*b0, Z0 + KH)], "stone_light", (0, 0, 1), zr, 1.08)
        g.face([bed.p(*b0, Z0 + KH - 0.1), bed.p(*b1, Z0 + KH - 0.1), bed.p(*b1, Z0 + KH), bed.p(*b0, Z0 + KH)], "concrete",
               tuple(-mo), zr, 0.8)
    # granite frame on the paving round the bed (flat decal)
    frame_o = capsule(R_BED + 1.1, 8)
    frame_i = capsule(R_BED, 8)
    for i in range(len(frame_o)):
        j = (i + 1) % len(frame_o)
        g.face([bed.p(*frame_o[i], Z0 + 0.012), bed.p(*frame_o[j], Z0 + 0.012), bed.p(*frame_i[j], Z0 + 0.012),
                bed.p(*frame_i[i], Z0 + 0.012)], "concrete", (0, 0, 1), None, 0.92 + 0.06 * (i % 2))
    # bed fill: grey gravel round the rock (u < 3.4), dark soil with plantings beyond
    fz = Z0 + KH - 0.1
    gravel = [p for p in inner if p[0] <= 3.4] + [(3.4, R_BED - 0.32), (3.4, -(R_BED - 0.32))]
    gc = (sum(p[0] for p in gravel) / len(gravel), 0.0)
    gravel.sort(key=lambda p: math.atan2(p[1] - gc[1], p[0] - gc[0]))
    g.face([bed.p(x, y, fz) for x, y in gravel], "steel", (0, 0, 1), None, 0.92)
    soil = [p for p in inner if p[0] >= 3.4] + [(3.4, R_BED - 0.32), (3.4, -(R_BED - 0.32))]
    sc_ = (sum(p[0] for p in soil) / len(soil), 0.0)
    soil.sort(key=lambda p: math.atan2(p[1] - sc_[1], p[0] - sc_[0]))
    g.face([bed.p(x, y, fz) for x, y in soil], "wood_dark", (0, 0, 1), None, 0.85)
    for k in range(40):  # gravel pebbles
        u, v = rng.uniform(-1.6, 3.2), rng.uniform(-1.9, 1.9)
        if (u - U0) ** 2 + v * v > (R_BED - 0.45) ** 2 and u < U0:
            continue
        p = bed.p(u, v, fz)
        g.sphere((p[0], p[1], fz + 0.02), rng.uniform(0.05, 0.1), 4, 2, rng.choice(("white", "concrete", "steel")), sz=0.5, smooth_=False)
    # plantings: red photinia, clipped green, heather and lavender in drifts along the bed
    kinds = (("plant_dark", 0.42, 0.3), ("rust", 0.38, 0.34), ("plant", 0.36, 0.26), ("oxblood", 0.34, 0.3),
             ("green_dark", 0.42, 0.3), ("rust", 0.36, 0.3), ("fabric_purple", 0.26, 0.18), ("plant_dark", 0.4, 0.28))
    u = 3.1
    i = 0
    while u < U1 + 1.9:
        for v in (-1.5, -0.75, 0.0, 0.75, 1.5):
            if (u - U1) ** 2 + v * v > (R_BED - 0.7) ** 2 and u > U1:
                continue
            kind, rr, hh = kinds[(i * 3 + int((v + 2) * 3)) % len(kinds)]
            p = bed.p(u + rng.uniform(-0.18, 0.18), v + rng.uniform(-0.12, 0.12), fz + hh * 0.55)
            blob(g, p, rr, rr * 0.9, hh, kind, seg=7, rings=3, amp=0.25, seed=100 + i, zfloor=fz)
            i += 1
        u += 0.62
    for k in range(5):  # a few low clumps by the rock
        p = bed.p(rng.uniform(1.8, 3.0), rng.choice((-1, 1)) * rng.uniform(1.0, 1.7), fz + 0.15)
        blob(g, p, 0.32, 0.3, 0.25, rng.choice(("plant", "flower_red", "fabric_purple")), seg=5, rings=3, amp=0.2, seed=200 + k, zfloor=fz)

    # the granite boulder: rounded, warm grey, the eagle's talons on its crown
    rock_c = Vector(bed.p(0.25, 0.0, fz + 0.5))
    blob(g, rock_c, 1.75, 1.3, 1.05, "stone", seg=12, rings=7, amp=0.09, seed=11, shade=1.0, zfloor=fz - 0.05, jit=0.06)
    blob(g, Vector(bed.p(-0.7, 0.55, fz + 0.25)), 0.75, 0.6, 0.45, "stone_light", seg=8, rings=4, amp=0.12, seed=12, zfloor=fz - 0.05)
    zt = rock_c.z + 0.98                                   # crown of the rock
    # the İBB "100" plaque on the rock's front, tilted back a little
    pc = Vector(ef.p(0.15, 1.4, fz + 0.66))
    pr, pu = -ef.X, (ef.Y * -0.35 + ZV).normalized()   # the viewer's right, facing the rock
    lmq(g, [pc - pr * 0.42 - pu * 0.14, pc + pr * 0.42 - pu * 0.14, pc + pr * 0.42 + pu * 0.14, pc - pr * 0.42 + pu * 0.14],
        "plaque", tuple(ef.Y * 0.95 + ZV * 0.3))

    # ---- the eagle (local: x right, y forward, z up from the rock crown); ~4 m tall, ~6 m span
    E = ef.sub(0.0, 0.05, zt)
    P = E.p
    # legs: two-tube bundles from the belly down to the rock, then talon clusters gripping forward
    for s in (-1, 1):
        for o in (-0.07, 0.07):
            tube(e, P(s * 0.24 + o, -0.02 + o * 0.5, 1.1), P(s * 0.27 + o, 0.12, -0.02), 0.075, cap_b=False)
        for k, (dx, dy, dz) in enumerate(((-0.14, 0.34, 0.02), (-0.04, 0.42, 0.0), (0.06, 0.40, 0.0), (0.16, 0.32, 0.02), (0.0, -0.22, 0.04))):
            tube(e, P(s * 0.27, 0.1, 0.06), P(s * 0.27 + s * dx, 0.1 + dy, 0.06 + dz), 0.07, cap_b=True)
    # tail: a fan of tubes low behind the legs, spreading sideways (seen as two tube-end clusters from the front)
    for k in range(11):
        f = (k - 5) / 5
        for layer, zz in enumerate((0.72, 0.9)):
            a = P(f * 0.22, -0.25, zz + 0.1)
            b = P(f * (0.75 - 0.1 * layer), -1.45 + 0.2 * abs(f) + 0.15 * layer, zz - 0.32 - 0.1 * abs(f))
            tube(e, a, b, 0.07, cap_b=True)
    # body: an inner core plus a sheath of tubes along the leaning axis (belly back-down, chest forward-up)
    belly, chest = Vector(P(0, -0.15, 0.9)), Vector(P(0, 0.55, 2.4))
    limb(e, belly, chest, 0.36, 0.3, "metal", seg=7, shade=1.0)
    axis = (chest - belly).normalized()
    side = E.X
    fwd = axis.cross(side).normalized()
    for k in range(14):
        a = 2 * math.pi * k / 14
        off = side * (math.cos(a) * 0.42) + fwd * (math.sin(a) * 0.36)
        t0 = 0.0 + 0.06 * (k % 3)
        t1 = 1.0 - 0.08 * ((k + 1) % 3) + (0.12 if math.sin(a) > 0.3 else 0.0)
        tube(e, belly + (chest - belly) * t0 + off, belly + (chest - belly) * t1 + off * 0.8, 0.085, cap_b=True, cap_a=True)
    # neck and head: tubes bent forward into the hooked beak, round a small core
    core = Vector(P(0, 0.85, 2.9))
    e.sphere(tuple(core), 0.34, 7, 4, "steel", sz=0.85, sx=0.8)
    for k, xo in enumerate((-0.2, -0.07, 0.07, 0.2)):
        path = [P(xo * 1.2, 0.3, 2.4), P(xo, 0.55, 2.98), P(xo * 0.9, 0.95, 3.2), P(xo * 0.7, 1.32, 3.06),
                P(xo * 0.4, 1.5, 2.78), P(xo * 0.2, 1.45, 2.5), P(xo * 0.1, 1.3, 2.36)]
        rr = 0.09 if abs(xo) > 0.1 else 0.1
        for i in range(len(path) - 1):
            tube(e, path[i], path[i + 1], rr, cap_b=(i == len(path) - 2), seg=6)
    for s in (-1, 1):  # the eyes: dark tube ends either side of the head
        tube(e, P(s * 0.2, 1.02, 3.0), P(s * 0.33, 1.02, 3.0), 0.07, cap_b=True)

    # wings: thick curved slabs faced with tube ends (atlas), tube flanks on the edges, finger tubes at the tips
    def wing(s):
        RL = Vector(P(s * 0.32, 0.3, 2.55))    # root, leading edge (the shoulder by the neck)
        RT = Vector(P(s * 0.4, -0.25, 1.15))   # root, trailing edge (low on the flank)
        TL = Vector(P(s * 2.9, -0.55, 4.4))    # tip, leading edge
        TT = Vector(P(s * 2.8, -1.1, 2.55))    # tip, trailing edge: a broad fan, not a plank
        nu, nv = 6, 4
        th = 0.34
        # outward face normal (towards the front of the bird)
        nrm = (TL - RL).cross(RT - RL).normalized() * s
        if nrm.dot(E.Y) < 0:
            nrm = -nrm

        def S(i, j, side):
            a, b = i / nu, j / nv
            lead = RL.lerp(TL, a)
            trail = RT.lerp(TT, a)
            p = trail.lerp(lead, b)
            bow = -0.28 * math.sin(math.pi * a) * math.sin(math.pi * (0.2 + 0.6 * b))   # concave front
            p = p + nrm * (bow + side * th / 2)
            if j == nv:  # leading edge raised a touch towards the tip: the scalloped top line
                p = p + ZV * (0.12 * math.sin(math.pi * a * 2.5) ** 2)
            return p

        for side, shade in ((1, 1.0), (-1, 0.82)):
            for i in range(nu):
                for j in range(nv):
                    q = [S(i, j, side), S(i + 1, j, side), S(i + 1, j + 1, side), S(i, j + 1, side)]
                    sub = (i / nu, 1 - (j + 1) / nv, (i + 1) / nu, 1 - j / nv)
                    lmq(e, q, "tubes", tuple(nrm * side), shade, sub=sub)
        # edges: leading, trailing, tip and root closed with the tube-flank stripes
        for i in range(nu):
            for j, nside in ((nv, 1), (0, -1)):
                q = [S(i, j, -1), S(i + 1, j, -1), S(i + 1, j, 1), S(i, j, 1)]
                out = (S(i, j, 1) - S(i, min(nv, max(0, j - nside)), 1))
                lmq(e, q, "tubes_side", tuple(out), 0.95)
        for j in range(nv):
            for i, sgn in ((nu, 1), (0, -1)):
                q = [S(i, j, -1), S(i, j + 1, -1), S(i, j + 1, 1), S(i, j, 1)]
                out = S(i, j, 1) - S(max(0, min(nu, i - sgn)), j, 1)
                lmq(e, q, "tubes_side", tuple(out), 0.9)
        # finger tubes: the primaries splay out of the tip and along the top edge
        span = (TL - RL).normalized()
        for k in range(11):   # the covert tubes standing proud along the top edge
            a = 0.25 + 0.75 * k / 10
            base = RL.lerp(TL, a).lerp(RT.lerp(TT, a), 0.08)
            d = span * (0.3 + 0.6 * a) + ZV * (0.75 - 0.35 * a) - E.Y * 0.2
            d.normalize()
            ln = 0.25 + 0.45 * a + rng.uniform(-0.06, 0.06)
            tube(e, base, base + d * ln, 0.08, cap_b=True)
        for k in range(8):    # the primaries splaying out of the tip
            a = k / 7
            base = TL.lerp(TT, a)
            d = span * 0.85 + ZV * (0.45 - 0.75 * a) - E.Y * 0.3
            d.normalize()
            tube(e, base, base + d * (0.5 + 0.35 * math.sin(math.pi * a) + rng.uniform(-0.05, 0.05)), 0.085, cap_b=True)
        for k in range(6):    # short tube ends along the trailing edge
            a = 0.3 + 0.6 * k / 5
            base = RT.lerp(TT, a)
            d = (ZV * -0.8 + span * 0.4 - E.Y * 0.2).normalized()
            tube(e, base, base + d * (0.22 + 0.12 * a), 0.08, cap_b=True)

    wing(-1)
    wing(1)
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

    # ---- the square round it: flags at the bed's far end, lamps, benches, people
    for u in (-1.0, 3.5):   # two flags on the seaward side, framing the eagle for the Beşiktaş Cd view
        p = bed.p(u, 5.5)
        flagpole(sq, col, p[0], p[1], 9.5, along=tuple(A), w=2.4, fh=1.6)
    for u, v in ((U0 + 2.0, -3.7), (U1 - 1.0, 3.7)):
        p = bed.p(u, v)
        lamp(sq, col, p[0], p[1])
    bench(sq, col, bed, 4.5, 3.6, 2.4)
    bench(sq, col, bed, 7.6, 3.6, 2.4)
    bench(sq, col, bed, 6.0, -3.6, 2.4)
    people = [  # (u, v, pose, facing target) round the statue; the cutscene marks east of the rock stay clear
        (-2.6, 4.6, "photo", "eagle"), (0.5, -4.2, "photo", "eagle"), (1.2, 4.3, "stand", "eagle"),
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
def statue_figure(g, fr, kind, s=1.0):
    """Bronze figure in frame fr (x right, y forward, z up from the deck), ~1.75 m * s. kind: admiral / sword / banner.
    The cast bronze reads dark with warm highlights."""
    B, H = "metal", "wood_dark"
    P = lambda x, y, z: fr.p(x * s, y * s, z * s)
    zr = (fr.o.z, fr.o.z + 2.0 * s)
    # stance: feet apart, ready
    for sd in (-1, 1):
        hip, knee, foot = P(sd * 0.11, 0, 0.92), P(sd * 0.19, 0.05 * sd, 0.5), P(sd * 0.24, 0.04 * sd + 0.02, 0.06)
        if kind == "admiral":   # kaftan hides the legs: boots below the hem
            limb(g, knee, foot, 0.08 * s, 0.065 * s, B, 5, zr=zr)
        else:                    # şalvar: baggy to the knee, bare calves
            limb(g, hip, knee, 0.13 * s, 0.11 * s, B, 6, zr=zr)
            limb(g, knee, foot, 0.065 * s, 0.05 * s, B, 5, 1.1, zr=zr)
        obox(g, fr.sub(sd * 0.24 * s, (0.04 * sd + 0.02) * s), -0.05 * s, 0.05 * s, -0.06 * s, 0.17 * s, 0, 0.08 * s, B, skip=("bot",))
    # torso and sash
    limb(g, P(0, 0, 0.9), P(0, 0.02, 1.45), 0.19 * s, 0.23 * s, B, 6, 1.12, zr=zr)
    limb(g, P(0, 0.0, 0.92), P(0, 0.0, 1.08), 0.21 * s, 0.21 * s, H, 6, 1.3, zr=zr)
    if kind == "admiral":  # the kaftan: a long flared robe from the shoulders to the shins, sleeves
        ring = circle(0, 0, 1.0, 8)
        k0 = [(x * 0.27 * s, y * 0.2 * s + 0.0) for x, y in ring]
        k1 = [(x * 0.42 * s, y * 0.33 * s - 0.04 * s) for x, y in ring]
        ring_prism(g, fr, k1, 0.28 * s, 1.0 * s, B, 0.95, zr, top=False, bot=True, top_ring=[(x * 0.27 * s, y * 0.21 * s) for x, y in ring])
        ring_prism(g, fr, k0, 1.0 * s, 1.42 * s, B, 1.0, zr, top=True, scale_top=1.05)
        limb(g, P(0.0, 0.2, 1.0), P(0.0, 0.33, 0.3), 0.05 * s, 0.08 * s, H, 4, 1.2, zr=zr)   # the open front edge
    # arms
    for sd in (-1, 1):
        sh = P(sd * 0.25, 0.0, 1.4)
        if kind == "banner" and sd == -1:
            el, hand = P(-0.42, 0.08, 1.62), P(-0.36, 0.05, 1.9)     # raised, gripping the banner pole
        elif kind == "sword" and sd == 1:
            el, hand = P(0.36, 0.12, 1.12), P(0.38, 0.3, 0.92)       # sword arm forward-down
        elif kind == "admiral" and sd == 1:
            el, hand = P(0.35, 0.08, 1.1), P(0.33, 0.25, 0.86)       # hand on the sword hilt
        elif kind == "admiral":
            el, hand = P(-0.4, 0.1, 1.12), P(-0.44, 0.3, 0.95)       # open hand out over the sea
        else:
            el, hand = P(sd * 0.36, -0.02, 1.12), P(sd * 0.34, 0.12, 0.88)
        rr = 0.085 if kind == "admiral" else 0.065
        limb(g, sh, el, rr * s, rr * 0.85 * s, B, 5, zr=zr)
        limb(g, el, hand, rr * 0.85 * s, 0.05 * s, B, 5, zr=zr)
        g.sphere(hand, 0.05 * s, 5, 3, B)
    # head
    g.sphere(P(0, 0.02, 1.6), 0.115 * s, 7, 4, B, sz=1.15)
    if kind == "admiral":
        g.sphere(P(0, 0.0, 1.76), 0.2 * s, 8, 4, B, sz=0.72, sx=1.05)              # the great turban
        g.sphere(P(0, 0.0, 1.86), 0.1 * s, 6, 3, H, sz=0.9)                          # its crown
        limb(g, P(0, 0.1, 1.55), P(0, 0.16, 1.4), 0.08 * s, 0.03 * s, B, 5, zr=zr)   # beard
        limb(g, P(0.28, 0.12, 0.95), P(0.3, 0.5, 0.35), 0.025 * s, 0.02 * s, "steel", 4, zr=zr)   # the sword
    if kind == "sword":
        limb(g, P(0.38, 0.3, 0.92), P(0.5, 0.95, 0.75), 0.03 * s, 0.015 * s, "steel", 4, zr=zr)
    g.ground_shadow(fr.o.x, fr.o.y, 0.5 * s, 0.5 * s, fr.o.z, 0.5)


def barbaros(vis, colc):
    g = G(ao=True)     # platform, pedestal, stele
    fgs = G()          # bronze figures and banner
    sq = G(ao=True)    # flags, lamps, benches, people
    col = Col()
    F = yaw_fwd(-5.0)  # the admiral looks out over the Bosphorus (south)
    fr = facing((148.0, 6.0, 0.0), F)
    zr = (Z0, Z0 + 12.0)
    # stepped platform, four steps all round, then the plaza ring of light granite
    steps = 4
    for k in range(steps):
        ins = k * 0.45
        obox(g, fr, -6.6 + ins, 6.6 - ins, -5.2 + ins, 6.6 - ins, Z0 + 0.17 * k, Z0 + 0.17 * (k + 1), "stone_light", 1.02 - 0.02 * k,
             zr, sh={"top": 1.08})
    zp = Z0 + 0.17 * steps
    for i, (a, b) in enumerate(((-9.0, -6.6), (6.6, 9.0))):
        g.face([fr.p(a, -7.6, Z0 + 0.01), fr.p(b, -7.6, Z0 + 0.01), fr.p(b, 9.0, Z0 + 0.01), fr.p(a, 9.0, Z0 + 0.01)], "concrete", (0, 0, 1), None, 0.95)
    for a, b in ((-7.6, -5.2), (6.6, 9.0)):
        g.face([fr.p(-6.6, a, Z0 + 0.01), fr.p(6.6, a, Z0 + 0.01), fr.p(6.6, b, Z0 + 0.01), fr.p(-6.6, b, Z0 + 0.01)], "concrete", (0, 0, 1), None, 0.97)
    # the stele: one tall tapered pylon of coursed limestone behind the group, its top cut on a slant
    base = {(-1, -1): (-1.65, -4.0), (1, -1): (1.65, -4.0), (1, 1): (1.65, -1.55), (-1, 1): (-1.65, -1.55)}
    topf = 0.7   # the top is 70 % of the base
    tops = {(-1, -1): Z0 + 12.0, (1, -1): Z0 + 11.2, (1, 1): Z0 + 10.0, (-1, 1): Z0 + 10.9}
    bc = (0.0, -2.775)

    def sp(c, z):
        """Point on the stele's corner edge c at height z (the taper runs to the cut top)."""
        bx, by = base[c]
        t = (z - zp) / (Z0 + 12.0 - zp)
        k = 1.0 - (1.0 - topf) * t
        return fr.p(bc[0] + (bx - bc[0]) * k, bc[1] + (by - bc[1]) * k, z)

    order = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    zcut = min(tops.values())
    for i in range(4):
        ca, cb = order[i], order[(i + 1) % 4]
        mid = Vector(fr.p((base[ca][0] + base[cb][0]) / 2, (base[ca][1] + base[cb][1]) / 2)) - Vector(fr.p(*bc))
        mid.z = 0.0
        z, k = zp, 0
        r_ = random.Random(40 + i)
        while z < zcut - 1e-6:   # ashlar courses, each split into staggered blocks of slightly different stone
            ze = min(zcut, z + 0.62)
            cuts = [0.0, 0.3 + 0.12 * (k % 2), 0.66 + 0.1 * (k % 3) / 2, 1.0]
            for f0, f1 in zip(cuts, cuts[1:]):
                A0, B0 = Vector(sp(ca, z)), Vector(sp(cb, z))
                A1, B1 = Vector(sp(ca, ze)), Vector(sp(cb, ze))
                g.face([tuple(A0.lerp(B0, f0)), tuple(A0.lerp(B0, f1)), tuple(A1.lerp(B1, f1)), tuple(A1.lerp(B1, f0))], "stone_light",
                       tuple(mid), zr, 0.9 + 0.08 * (k % 2) + r_.uniform(-0.05, 0.05))
            z, k = ze, k + 1
        g.face([sp(ca, zcut), sp(cb, zcut), sp(cb, tops[cb]), sp(ca, tops[ca])], "stone_light", tuple(mid), zr, 0.97)
    tp = [sp(c, tops[c]) for c in order]
    g.face([tp[0], tp[1], tp[2]], "stone_light", (0, 0, 1), zr, 1.12)
    g.face([tp[0], tp[2], tp[3]], "stone_light", (0, 0, 1), zr, 1.06)

    def stele_quad(ca, cb, f0, f1, z0, z1, out):
        """Panel on the stele face from corner ca to cb (fractions f0..f1 along it), z0..z1, 3 cm proud."""
        o = Vector(fr.v(*out)) * 0.03
        P_ = lambda f, z: tuple(Vector(sp(ca, z)).lerp(Vector(sp(cb, z)), f) + o)
        return [P_(f0, z0), P_(f1, z0), P_(f1, z1), P_(f0, z1)]

    # the inscription on the back (the Bulvar side): the name, verse lines, 1944; a laurel cut under it
    lmq(g, stele_quad((-1, -1), (1, -1), 0.12, 0.88, zp + 2.0, zp + 2.95, (0, -1, 0)), "inscription", tuple(fr.v(0, -1)))
    # the pedestal: a ship's prow in plan (straight flanks, rounded bow), the bow flaring out under the deck
    bow = [(-1.6, -1.55), (1.6, -1.55), (1.6, 0.6), (1.35, 1.6), (0.8, 2.2), (0.0, 2.45), (-0.8, 2.2), (-1.35, 1.6), (-1.6, 0.6)]
    flare = [(x * (1.08 if y > 0.6 else 1.0), y * 1.1 if y > 0.6 else y) for x, y in bow]
    ztop = zp + 2.5
    ring_prism(g, fr, bow, zp, ztop, "stone_light", 1.0, zr, top=False, top_ring=flare)
    for i in range(3):   # coursing lines round the hull
        zz = zp + 0.62 + i * 0.62
        f = (zz - zp) / (ztop - zp)
        rr = [(x * (1 + 0.08 * f if y > 0.6 else 1.0) * 1.006, (y * (1 + 0.1 * f) if y > 0.6 else y) * 1.006) for x, y in bow]
        ring_prism(g, fr, rr, zz, zz + 0.035, "concrete", 0.85, zr, top=False)
    deck = [(x * 1.1, (y * 1.15 if y > 0 else y)) for x, y in flare]
    ring_prism(g, fr, deck, ztop, ztop + 0.22, "stone_light", 1.08, zr)
    ring_prism(fgs, fr, [(x * 0.99, (y * 0.99 if y > 0 else y)) for x, y in deck], ztop + 0.22, ztop + 0.4, "metal", 1.25, zr, top=True)
    zd = ztop + 0.4
    # bronze reliefs on the pedestal's straight flanks (Preveza on the east, the audience on the west)
    for sx, name in ((1, "relief_b"), (-1, "relief_a")):
        xx = sx * 1.63
        ya, yb = (-1.35, 0.45) if sx < 0 else (0.45, -1.35)   # left to right as seen from that side
        lmq(g, [fr.p(xx, ya, zp + 0.55), fr.p(xx, yb, zp + 0.55), fr.p(xx, yb, zp + 1.75), fr.p(xx, ya, zp + 1.75)], name, tuple(fr.v(sx, 0)))
    # the three bronze figures (2.6 m admiral, 2.35 m levents) and the banner
    statue_figure(fgs, fr.sub(0.0, 0.75, zd), "admiral", 1.5)
    statue_figure(fgs, fr.sub(-1.15, 0.0, zd, rot=0.25), "sword", 1.36)
    bfr = fr.sub(1.15, -0.1, zd, rot=-0.3)
    statue_figure(fgs, bfr, "banner", 1.36)
    pole_a = Vector(bfr.p(-0.5, 0.05, 0.4))
    pole_b = Vector(bfr.p(-0.5, 0.02, 4.6))
    limb(fgs, pole_a, pole_b, 0.035, 0.03, "metal", 5)
    fgs.sphere(tuple(pole_b + ZV * 0.12), 0.09, 6, 3, "metal")
    # banner cloth: a heavy bronze flag flying out sideways and back from the pole, in deep folds
    d = Vector(fr.v(1.0, -0.55)).normalized()
    cols, rows = 6, 3
    Wf, Hf = 2.3, 1.8
    pts = {}
    for i in range(cols + 1):
        for j in range(rows + 1):
            f, h = i / cols, j / rows
            nb = Vector((-d.y, d.x, 0))
            pts[i, j] = pole_b - ZV * (0.12 + Hf * (1 - h) * (1 - 0.3 * f) + 0.35 * f * f) + d * (Wf * f) + nb * (0.45 * math.sin(f * 5.5 + h * 1.2) * f ** 0.5)
    for i in range(cols):
        for j in range(rows):
            q = [tuple(pts[i, j]), tuple(pts[i + 1, j]), tuple(pts[i + 1, j + 1]), tuple(pts[i, j + 1])]
            nn = Vector(kit_lib.newell(q))
            dface(fgs, q, "metal", tuple(nn), zr, 1.15, 0.85)
    # two flagpoles flanking the front, granite benches on the sides, lamps
    for xs in (-8.2, 8.2):
        p = fr.p(xs, 6.0)
        flagpole(sq, col, p[0], p[1], 12.0, along=(-fr.X.x, -fr.X.y) if xs > 0 else tuple(fr.X[:2]), w=3.0, fh=2.0)
    for y in (-2.0, 2.5):
        bench(sq, col, Frame(fr.p(-8.0, y), fr.Y, -fr.X), 0.0, 0.0, 2.6)
        bench(sq, col, Frame(fr.p(8.0, y), fr.Y, fr.X), 0.0, 0.0, 2.6)
    for xs, ys in ((-8.6, -5.5), (8.6, -5.5)):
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
    col.prism([C(-1.9, -4.2), C(1.9, -4.2), C(1.9, 2.9), C(-1.9, 2.9)], Z0 + 0.5, Z0 + 11.0)

    vis.objects.link(bpy.data.objects.new("lmx_barbaros", lm_lib.to_mesh(g, "lmx_barbaros")))
    vis.objects.link(bpy.data.objects.new("lmx_barbaros_figures", lm_lib.to_mesh(fgs, "lmx_barbaros_figures")))
    vis.objects.link(bpy.data.objects.new("lmx_barbaros_square", lm_lib.to_mesh(sq, "lmx_barbaros_square")))
    t = turbe(vis, col)
    colc.objects.link(bpy.data.objects.new("COL_landmarks_barbaros", col.mesh("COL_landmarks_barbaros")))
    return {"monument": g.tris(), "figures": fgs.tris(), "square": sq.tris(), "turbe": t}


def turbe(vis, col):
    """Barbaros Hayreddin Paşa Türbesi (Mimar Sinan, 1541): octagon of cut stone, two rows of windows, cornice,
    lead dome with its alem, an arched porch; a low wall with iron railing, cypresses and gravestones."""
    g = G(ao=True)
    c = (156.0, 24.5)   # east of the Bulvar axis so the monument stays in view from it
    fr = facing((c[0], c[1], 0.0), (0.0, 1.0))     # porch towards the Beşiktaş Cd side (north)
    zr = (Z0, Z0 + 11.0)
    # garden: grass, low stone wall + railing round 11 x 11 m, gate on the north
    XW, Y0g, Y1g = 4.8, -5.4, 6.4
    g.face([fr.p(-XW, Y0g, Z0 + 0.02), fr.p(XW, Y0g, Z0 + 0.02), fr.p(XW, Y1g, Z0 + 0.02), fr.p(-XW, Y1g, Z0 + 0.02)], "plant", (0, 0, 1), None, 0.9)
    corners = [fr.p(-XW, Y1g), fr.p(-XW, Y0g), fr.p(XW, Y0g), fr.p(XW, Y1g)]
    for i, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1])):
        A, B = Vector(a), Vector(b)
        d = (B - A).normalized()
        lo = Frame(a, d, (-d.y, d.x))
        L = (B - A).length
        spans = [(-0.2, L / 2 - 1.0), (L / 2 + 1.0, L + 0.2)] if i == 3 else [(-0.2, L + 0.2)]   # the gate (north)
        for s0, s1 in spans:
            obox(g, lo, s0, s1, -0.22, 0.22, Z0, Z0 + 0.6, "stone_light", 0.95, zr)
            m = Vector(lo.p((s0 + s1) / 2, 0))
            col.box((m.x, m.y), (d.x, d.y), (s1 - s0) / 2, 0.25, Z0 - 0.5, Z0 + 1.7)
    rails(g, Col(), [(p[0], p[1]) for p in corners] + [(corners[0][0], corners[0][1])], z=Z0 + 0.6, h=1.0, post=1.8, bar=0.3,
          gaps=[(3, XW - 1.0, XW + 1.0)])
    # the octagon
    Rr = 3.6                                   # circumradius
    oc = circle(0, -0.6, Rr, 8, math.pi / 8)
    ring_prism(g, fr, [(x * 1.06, y * 1.06 - 0.6 * 0.06) for x, y in oc], Z0, Z0 + 0.55, "stone_light", 0.92, zr)
    zw0, zw1 = Z0 + 0.55, Z0 + 6.4
    for i in range(8):
        a, b = oc[i], oc[(i + 1) % 8]
        A, B = Vector(fr.p(*a)), Vector(fr.p(*b))
        d = (B - A).normalized()
        out = Vector((d.y, -d.x, 0))
        if out.dot(Vector(fr.p((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)) - Vector(fr.p(0, -0.6))) < 0:
            out = -out
        L = (B - A).length
        z = zw0
        k = 0
        while z < zw1 - 1e-6:
            ze = min(zw1, z + 0.5)
            g.face([tuple(A + ZV * (z - A.z)), tuple(B + ZV * (z - B.z)), tuple(B + ZV * (ze - B.z)), tuple(A + ZV * (ze - A.z))],
                   "stone_light", tuple(out), zr, 0.94 + 0.07 * (k % 2) + (0.04 if i % 2 else 0.0))
            z, k = ze, k + 1
        mid = (A + B) / 2 + out * 0.03
        if i != 1:   # face 1 (north) holds the porch door
            # lower window: dark glass in a stone frame with an iron grille line
            w0, w1 = mid - d * 0.55, mid + d * 0.55
            g.face([tuple(w0 + ZV * (Z0 + 1.6 - w0.z)), tuple(w1 + ZV * (Z0 + 1.6 - w1.z)), tuple(w1 + ZV * (Z0 + 3.2 - w1.z)),
                    tuple(w0 + ZV * (Z0 + 3.2 - w0.z))], "glass", tuple(out), zr, 0.8)
            g.face([tuple(w0 + out * 0.01 + ZV * (Z0 + 3.2 - w0.z)), tuple(w1 + out * 0.01 + ZV * (Z0 + 3.2 - w1.z)),
                    tuple(w1 + out * 0.01 + ZV * (Z0 + 3.45 - w1.z)), tuple(w0 + out * 0.01 + ZV * (Z0 + 3.45 - w0.z))], "concrete", tuple(out), zr, 1.0)
        # upper arched lattice window
        u0, u1 = mid - d * 0.5 + out * 0.01, mid + d * 0.5 + out * 0.01
        lmq(g, [tuple(u0 + ZV * (Z0 + 4.1 - u0.z)), tuple(u1 + ZV * (Z0 + 4.1 - u1.z)), tuple(u1 + ZV * (Z0 + 5.9 - u1.z)),
                tuple(u0 + ZV * (Z0 + 5.9 - u0.z))], "lattice", tuple(out))
    # cornice, drum, lead dome, alem
    ring_prism(g, fr, [(x * 1.07, (y + 0.6) * 1.07 - 0.6) for x, y in oc], zw1, zw1 + 0.35, "stone_light", 1.08, zr)
    ring_prism(g, fr, [(x * 0.92, (y + 0.6) * 0.92 - 0.6) for x, y in oc], zw1 + 0.35, zw1 + 0.95, "stone_light", 1.0, zr)
    dc = fr.p(0, -0.6, zw1 + 0.95)
    rows = 5
    rd = Rr * 0.92
    prev = None
    for j in range(rows + 1):
        ph = (math.pi / 2) * j / rows
        rr, zz = rd * math.cos(ph), dc[2] + rd * 0.95 * math.sin(ph)
        ring = [(dc[0] + rr * math.cos(2 * math.pi * k / 16), dc[1] + rr * math.sin(2 * math.pi * k / 16), zz) for k in range(16)]
        if prev:
            for k in range(16):
                m = (k + 1) % 16
                q = [prev[k], prev[m], ring[m], ring[k]] if j < rows else [prev[k], prev[m], ring[0]]
                fc = Vector(q[0]) - Vector(dc)
                g.face(q, "steel", tuple(fc), (dc[2], dc[2] + rd), 1.05, True)
        prev = ring
    top = dc[2] + rd * 0.95
    g.cyl(dc[0], dc[1], top - 0.05, top + 0.5, 0.06, 6, "yellow")
    g.sphere((dc[0], dc[1], top + 0.62), 0.14, 6, 3, "yellow")
    g.sphere((dc[0], dc[1], top + 0.86), 0.1, 6, 3, "yellow")
    # porch on the north face: two columns, an arched front wall, a lead-covered slab
    py0, py1 = oc[2][1] - 0.15, oc[2][1] + 2.2
    px = 1.8
    for sx in (-1, 1):
        g.cyl(*fr.p(sx * (px - 0.25), py1 - 0.25)[:2], Z0 + 0.55, Z0 + 4.2, 0.2, 8, "white")
        g.cyl(*fr.p(sx * (px - 0.25), py1 - 0.25)[:2], Z0 + 4.2, Z0 + 4.45, 0.28, 8, "stone_light", smooth_=False)
    obox(g, fr, -px, px, py0, py1, Z0, Z0 + 0.55, "stone_light", 1.0, zr)
    # arched front: a band above the arch opening (a pointed arch polygon cut from the face)
    zA0, zA1 = Z0 + 4.45, Z0 + 5.6
    arch = [(-px + 0.5, zA0 - 1.4)]
    for k in range(9):
        t = k / 8
        ang = math.pi * t
        arch.append((-(px - 0.5) * math.cos(ang), zA0 - 1.4 + 1.6 * math.sin(ang) ** 0.8 + 0.25 * math.sin(ang) ** 6))
    for k in range(len(arch) - 1):
        (xa, za), (xb, zb) = arch[k], arch[k + 1]
        g.face([fr.p(xa, py1, za), fr.p(xb, py1, zb), fr.p(xb, py1, zA1), fr.p(xa, py1, zA1)], "stone_light", tuple(fr.Y), zr, 1.02)
    obox(g, fr, -px, px, py0, py1, zA1 - 0.01, zA1 + 0.25, "stone_light", 1.08, zr)
    obox(g, fr, -px + 0.1, px - 0.1, py0 + 0.1, py1 - 0.1, zA1 + 0.25, zA1 + 0.45, "steel", 1.0, zr)
    obox(g, fr, -0.6, 0.6, oc[2][1] - 0.05, oc[2][1] + 0.02, Z0 + 0.55, Z0 + 2.8, "wood_mid", 0.9)   # the door
    # cypresses and gravestones in the garden
    for k, (x, y) in enumerate(((-4.0, 5.6), (4.0, 5.6), (-4.0, -4.6), (4.0, -4.6), (-4.1, 1.2))):
        p = fr.p(x, y)
        cypress(g, p[0], p[1], Z0, rng.uniform(6.5, 8.5), 0.75, seed=k)
    for k, (x, y) in enumerate(((-2.6, -4.8), (-1.8, -4.9), (2.2, -4.8), (2.9, -4.7), (-4.1, -2.0))):
        sf = fr.sub(x, y, 0.0, rot=rng.uniform(-0.1, 0.1))
        obox(g, sf, -0.15, 0.15, -0.06, 0.06, Z0, Z0 + 1.0, "white", 1.0)
        g.sphere(sf.p(0, 0, Z0 + 1.12), 0.14, 6, 3, "white", sz=1.2)
    vis.objects.link(bpy.data.objects.new("lmx_barbaros_turbe", lm_lib.to_mesh(g, "lmx_barbaros_turbe")))
    return g.tris()


# ======================================================================== ISKELE
PIER0 = Vector((74.0, -74.0))
PIER_U = (Vector((82.0, -112.0)) - PIER0).normalized()    # seaward along the pier
PIER_N = Vector((-PIER_U.y, PIER_U.x))                   # east
T_FRONT = 36.5                                           # building front (portal side) along the pier


def iskele_frame(t0=T_FRONT):
    o = PIER0 + PIER_U * t0
    return Frame((o.x, o.y, 0.0), (-PIER_N.x, -PIER_N.y), (PIER_U.x, PIER_U.y))   # x west: right-handed


def hip_roof(g, fr, x0, x1, y0, y1, z, over=1.3, pitch=0.42, soffit="wood_dark", tile="roof", zr=None, brackets=None):
    """Hipped tile roof with a deep timber eave: soffit, fascia, four slopes to a ridge (or a point)."""
    X0, X1, Y0, Y1 = x0 - over, x1 + over, y0 - over, y1 + over
    w, d = X1 - X0, Y1 - Y0
    h = min(w, d) / 2 * pitch
    fz = z + 0.3
    g.face([fr.p(X0, Y0, z), fr.p(X1, Y0, z), fr.p(X1, Y1, z), fr.p(X0, Y1, z)], soffit, (0, 0, -1), zr, 0.75)
    obox(g, fr, X0, X1, Y0, Y1, z, fz, soffit, 0.9, zr, skip=("bot", "top"))
    inset = min(w, d) / 2
    if w >= d:
        ra, rb = fr.p(X0 + inset, (Y0 + Y1) / 2, fz + h), fr.p(X1 - inset, (Y0 + Y1) / 2, fz + h)
        c0, c1, c2, c3 = fr.p(X0, Y0, fz), fr.p(X1, Y0, fz), fr.p(X1, Y1, fz), fr.p(X0, Y1, fz)
        g.face([c0, c1, rb, ra], tile, tuple(-fr.Y + ZV), zr, 1.0)
        g.face([c2, c3, ra, rb], tile, tuple(fr.Y + ZV), zr, 0.92)
        g.face([c3, c0, ra], tile, tuple(-fr.X + ZV), zr, 0.86)
        g.face([c1, c2, rb], tile, tuple(fr.X + ZV), zr, 0.96)
    else:
        ra, rb = fr.p((X0 + X1) / 2, Y0 + inset, fz + h), fr.p((X0 + X1) / 2, Y1 - inset, fz + h)
        c0, c1, c2, c3 = fr.p(X0, Y0, fz), fr.p(X1, Y0, fz), fr.p(X1, Y1, fz), fr.p(X0, Y1, fz)
        g.face([c0, c1, ra], tile, tuple(-fr.Y + ZV), zr, 1.0)
        g.face([c2, c3, rb], tile, tuple(fr.Y + ZV), zr, 0.92)
        g.face([c3, c0, ra, rb], tile, tuple(-fr.X + ZV), zr, 0.86)
        g.face([c1, c2, rb, ra], tile, tuple(fr.X + ZV), zr, 0.96)
    # ridge capping
    g.beam(ra, rb, 0.22, 0.14, "roof_dark") if (Vector(ra) - Vector(rb)).length > 0.1 else None
    if brackets:   # timber brackets under the eave along the named sides
        for side in brackets:
            if side in ("y0", "y1"):
                yy = y0 if side == "y0" else y1
                sgn = -1 if side == "y0" else 1
                n = max(2, int((x1 - x0) / 1.6))
                for i in range(n + 1):
                    xx = x0 + (x1 - x0) * i / n
                    g.beam(fr.p(xx, yy, z - 0.9), fr.p(xx, yy + sgn * (over - 0.15), z - 0.02), 0.14, 0.14, soffit)


def window(g, fr, x0, x1, z0, z1, y, out, sw_frame="wood_dark", sw_glass="glass", cols=2, depth=0.12, sill=True, grille=False, zr=None):
    """Window on a wall plane at local y (the wall has no hole): glass, dark timber frame, mullions and transom laid
    over the wall in thin layers, a projecting stone sill, an optional iron grille."""
    o = Vector(fr.v(*out))
    P = lambda x, z, d=0.0: tuple(Vector(fr.p(x, y, z)) + o * d)
    g.face([P(x0, z0, 0.012), P(x1, z0, 0.012), P(x1, z1, 0.012), P(x0, z1, 0.012)], sw_glass, tuple(o), zr, 0.95)
    fw = 0.1
    for (a0, a1, b0, b1) in ((x0, x1, z1 - fw, z1), (x0, x1, z0, z0 + fw), (x0, x0 + fw, z0, z1), (x1 - fw, x1, z0, z1)):
        g.face([P(a0, b0, 0.024), P(a1, b0, 0.024), P(a1, b1, 0.024), P(a0, b1, 0.024)], sw_frame, tuple(o), zr, 1.0)
    for k in range(1, cols):
        xm = x0 + (x1 - x0) * k / cols
        g.face([P(xm - 0.04, z0, 0.03), P(xm + 0.04, z0, 0.03), P(xm + 0.04, z1, 0.03), P(xm - 0.04, z1, 0.03)], sw_frame, tuple(o), zr, 1.0)
    zt = z0 + (z1 - z0) * 0.72
    g.face([P(x0, zt - 0.04, 0.03), P(x1, zt - 0.04, 0.03), P(x1, zt + 0.04, 0.03), P(x0, zt + 0.04, 0.03)], sw_frame, tuple(o), zr, 1.0)
    if sill:
        g.face([P(x0 - 0.08, z0 - 0.08, 0.1), P(x1 + 0.08, z0 - 0.08, 0.1), P(x1 + 0.08, z0, 0.1), P(x0 - 0.08, z0, 0.1)], "stone_light", tuple(o), zr, 1.05)
        g.face([P(x0 - 0.08, z0, 0.1), P(x1 + 0.08, z0, 0.1), P(x1 + 0.08, z0, 0.0), P(x0 - 0.08, z0, 0.0)], "stone_light", (0, 0, 1), zr, 1.1)
    if grille:
        n = int((x1 - x0) / 0.16)
        for k in range(1, n):
            xm = x0 + (x1 - x0) * k / n
            g.face([P(xm - 0.015, z0, 0.045), P(xm + 0.015, z0, 0.045), P(xm + 0.015, z1, 0.045), P(xm - 0.015, z1, 0.045)], "black", tuple(o), zr, 1.0)


def cini_band(g, fr, x0, x1, z0, z1, y, out, tile=0.9):
    """Row of çini tiles (atlas) on a wall plane."""
    n = max(1, int(round((x1 - x0) / tile)))
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        wall_lm(g, fr, a, b, z0, z1, y, "cini", out)


def pavilion(g, fr, x0, x1, y0, y1, h, zr, seed, front_bay=True):
    """Two-storey stone pavilion: coursed walls, ground-floor windows with grilles, an upper timber window band
    (dark wood frames on corbels), çini band under a deep eave, hipped tile roof."""
    z0 = Z0
    zf = Z0 + 4.2   # first floor line
    faces = (("y0", x0, x1, y0, (0, -1, 0)), ("y1", x0, x1, y1, (0, 1, 0)))
    for name, a, b, yy, out in faces:
        stone_bands(g, fr, a, b, yy, z0, Z0 + h, out, "stone_light", 0.6, zr, 1.0, seed)
    for xx, sgn in ((x0, -1), (x1, 1)):   # side walls: local x along fr.Y, out = +-fr.X
        sf = Frame(fr.p(xx, 0), fr.Y, fr.X)
        stone_bands(g, sf, y0, y1, 0.0, z0, Z0 + h, (0, sgn, 0), "stone_light", 0.6, zr, 0.92, seed + 1)
    # plinth and string course
    obox(g, fr, x0 - 0.1, x1 + 0.1, y0 - 0.1, y1 + 0.1, Z0, Z0 + 0.55, "concrete", 0.95, zr, skip=("bot", "top"))
    obox(g, fr, x0 - 0.08, x1 + 0.08, y0 - 0.08, y1 + 0.08, zf - 0.1, zf + 0.12, "stone_light", 1.1, zr, skip=("bot",))
    return zf


def iskele(vis, colc):
    g = G(ao=True)       # the terminal
    hd = G(ao=True)      # pier head: deck, quay walls, railings, bollards, lamps, flag, people
    col = Col()
    fr = iskele_frame()   # x west, y seaward, front (portal) at y = 0; the berth (vapur) side is -x (east)
    zr = (Z0, Z0 + 15.0)
    # ---------------- the pier head: deck around the end of the pier walk (city_piers keeps its own deck)
    HX0, HX1, HY0, HY1 = -20.0, 20.0, -5.5, 15.5
    PY_END = (Vector((82.0, -112.0)) - PIER0).length - T_FRONT   # the pier walk ends here (local y)
    for (a0, a1, b0, b1) in ((HX0, -7.0, HY0, HY1), (7.0, HX1, HY0, HY1), (-7.0, 7.0, PY_END, HY1)):
        tile_quad(hd, fr, a0, a1, b0, b1, Z0, "paver")
    # quay walls round the head (stone, a dark wet band, timber fenders on the berth side)
    outline = [(HX0, HY0), (-7.0, HY0), (7.0, HY0), (HX1, HY0), (HX1, HY1), (HX0, HY1)]
    for (xa, ya), (xb, yb) in ((outline[0], outline[1]), (outline[2], outline[3]), (outline[3], outline[4]), (outline[4], outline[5]), (outline[5], outline[0])):
        A, B = Vector(fr.p(xa, ya)), Vector(fr.p(xb, yb))
        mid = (A + B) / 2 - Vector(fr.p(0, 5))
        out = tuple(Vector((mid.x, mid.y, 0)))
        for z0, z1, sw, sh in ((WZ - 1.0, WZ + 0.25, "metal", 0.6), (WZ + 0.25, Z0 - 0.12, "stone", 0.9), (Z0 - 0.12, Z0, "stone_light", 1.1)):
            hd.face([tuple(A + ZV * (z0 - A.z)), tuple(B + ZV * (z0 - B.z)), tuple(B + ZV * (z1 - B.z)), tuple(A + ZV * (z1 - A.z))], sw, out,
                    (WZ - 1, Z0), sh)
    for k in range(9):   # fenders along the east face
        y = HY0 + 1.5 + k * 2.3
        obox(hd, fr, HX0 - 0.3, HX0, y - 0.18, y + 0.18, WZ - 0.6, Z0 + 0.1, "wood_dark", 0.9, skip=())
    # iron railing round the head (open at the gangway on the east edge) and along its landward front
    rails(hd, col, [(fr.p(HX0 + 0.25, HY0 + 0.1)[0], fr.p(HX0 + 0.25, HY0 + 0.1)[1]),
                    (fr.p(HX0 + 0.25, HY1 - 0.25)[0], fr.p(HX0 + 0.25, HY1 - 0.25)[1]),
                    (fr.p(HX1 - 0.25, HY1 - 0.25)[0], fr.p(HX1 - 0.25, HY1 - 0.25)[1]),
                    (fr.p(HX1 - 0.25, HY0 + 0.1)[0], fr.p(HX1 - 0.25, HY0 + 0.1)[1])], gaps=[(0, 15.0, 17.8)])
    for xa, xb in ((HX0 + 0.25, -7.2), (7.2, HX1 - 0.25)):
        rails(hd, col, [tuple(fr.p(xa, HY0 + 0.25)[:2]), tuple(fr.p(xb, HY0 + 0.25)[:2])])
    # bollards on the berth side, lamps at the corners, the flag on the forecourt
    for k in range(5):
        y = HY0 + 1.2 + k * 4.6
        p = fr.p(HX0 + 0.9, y)
        hd.cyl(p[0], p[1], Z0, Z0 + 0.5, 0.2, 8, "black")
        hd.cyl(p[0], p[1], Z0 + 0.5, Z0 + 0.6, 0.27, 8, "black", smooth_=False)
        col.box((p[0], p[1]), (1, 0), 0.25, 0.25, Z0 - 0.5, Z0 + 0.6)
    for x, y in ((HX0 + 1.2, HY0 + 1.2), (HX1 - 1.6, HY0 + 1.2), (HX0 + 1.2, HY1 - 1.2), (HX1 - 1.6, HY1 - 1.2)):
        p = fr.p(x, y)
        lamp(hd, col, p[0], p[1], h=4.2)
    p = fr.p(-11.5, -3.6)
    flagpole(hd, col, p[0], p[1], 11.0, along=tuple(fr.X[:2]), w=2.7, fh=1.8)
    # gangway to the vapur (a steel bridge with side rails) at the railing gap
    gx0, gx1, gy = HX0, HX0 - 2.2, 11.0
    obox(hd, fr, gx1, gx0 + 0.4, gy - 1.2, gy + 1.2, Z0 + 0.02, Z0 + 0.12, "steel", 1.0, skip=())
    for yy in (gy - 1.2, gy + 1.2):
        hd.beam(fr.p(gx0 + 0.4, yy, Z0 + 1.0), fr.p(gx1, yy, Z0 + 1.1), 0.06, 0.06, "white")
        for xx in (gx0 + 0.4, gx1):
            hd.beam(fr.p(xx, yy, Z0), fr.p(xx, yy, Z0 + 1.05), 0.06, 0.06, "white")
    # waiting passengers on the head (the cutscene stage in front of the portal stays clear)
    for k, (x, y, pose, f) in enumerate(((17.0, 3.0, "stand", (1, 0)), (16.2, 4.0, "stand", (1, 0.2)), (-16.6, 6.0, "stand", (-1, 0)),
                                        (-16.8, 8.2, "walk", (0, 1)), (-16.9, 2.0, "stand", (1, 0)), (17.5, 12.5, "photo", (0, 1)),
                                        (12.5, -3.8, "walk", (-1, 0)), (-6.5, -4.6, "stand", (0, -1)))):
        q = fr.p(x, y)
        dd = fr.v(*f)
        person(hd, q[0], q[1], (dd.x, dd.y), None, pose, seed=500 + k)
    # deck collision (drivable top at deck level) where the pier walk does not reach
    def C(x, y):
        q = fr.p(x, y)
        return (q[0], q[1])
    for (a0, a1, b0, b1) in ((HX0, -7.0, HY0, HY1), (7.0, HX1, HY0, HY1), (-7.0, 7.0, PY_END, HY1)):
        col.prism([C(a0, b0), C(a1, b0), C(a1, b1), C(a0, b1)], -3.0, Z0)

    # ---------------- the terminal (x -15 .. 15, y 0 .. 13)
    # west pavilion (lower), east pavilion (taller), the portal block recessed between them
    pavilion(g, fr, -15.0, -6.0, 0.0, 13.0, 7.6, zr, 1)
    pavilion(g, fr, 6.0, 15.0, 0.0, 13.0, 8.4, zr, 2)
    # central block: front at y = 2 (the portal court), to 9.4 m
    cx0, cx1, cy0, cy1, ch = -6.0, 6.0, 2.0, 13.0, 9.4
    stone_bands(g, fr, cx0, cx1, cy0, Z0, Z0 + ch, (0, -1, 0), "stone_light", 0.6, zr, 1.03, 5)
    stone_bands(g, fr, cx0, cx1, cy1, Z0, Z0 + ch, (0, 1, 0), "stone_light", 0.6, zr, 1.0, 6)
    for xx, sgn, hp in ((cx0, -1, 7.6), (cx1, 1, 8.4)):   # the block's sides above the pavilion roofs
        stone_bands(g, Frame(fr.p(xx, 0), fr.Y, fr.X), cy0, cy1, 0.0, Z0 + hp, Z0 + ch, (0, sgn, 0), "stone_light", 0.6, zr, 0.9, 7)
    # the portal: dark timber doors, the sign band, the keel-arch lattice, turquoise frame lines, the frieze
    py = cy0 - 0.02
    out = (0, -1, 0)
    obox(g, fr, -2.9, 2.9, cy0 - 0.15, cy0, Z0, Z0 + 4.0, "wood_dark", 0.85, zr, skip=("bot", "y1"))
    for k in range(4):   # door leaves with glazed upper panels
        a = -2.7 + k * 1.35
        g.face([fr.p(a + 0.1, cy0 - 0.17, Z0 + 2.2), fr.p(a + 1.25, cy0 - 0.17, Z0 + 2.2), fr.p(a + 1.25, cy0 - 0.17, Z0 + 3.75),
                fr.p(a + 0.1, cy0 - 0.17, Z0 + 3.75)], "glass", tuple(-fr.Y), zr, 0.9)
        g.face([fr.p(a + 0.15, cy0 - 0.17, Z0 + 0.3), fr.p(a + 1.2, cy0 - 0.17, Z0 + 0.3), fr.p(a + 1.2, cy0 - 0.17, Z0 + 2.0),
                fr.p(a + 0.15, cy0 - 0.17, Z0 + 2.0)], "wood_mid", tuple(-fr.Y), zr, 0.8)
    wall_lm(g, fr, -3.0, 3.0, Z0 + 4.05, Z0 + 4.8, cy0 - 0.06, "sign", out)
    wall_lm(g, fr, -3.0, 3.0, Z0 + 4.8, Z0 + 7.7, cy0 - 0.04, "tympanum", out)
    for (a0, a1, b0, b1) in ((-4.0, -3.85, Z0 + 3.0, Z0 + 8.25), (3.85, 4.0, Z0 + 3.0, Z0 + 8.25), (-4.0, 4.0, Z0 + 8.1, Z0 + 8.25)):
        g.face([fr.p(a0, cy0 - 0.03, b0), fr.p(a1, cy0 - 0.03, b0), fr.p(a1, cy0 - 0.03, b1), fr.p(a0, cy0 - 0.03, b1)], "turquoise", tuple(-fr.Y), zr, 1.15)
    for sx in (-1, 1):   # the shell corbels at the arch springs
        obox(g, fr, sx * 3.15 - 0.22, sx * 3.15 + 0.22, cy0 - 0.3, cy0, Z0 + 3.7, Z0 + 4.1, "stone_light", 1.1, zr)
    wall_lm(g, fr, -5.6, 5.6, Z0 + 8.4, Z0 + 9.2, cy0 - 0.04, "frieze", out)
    hip_roof(g, fr, cx0, cx1, cy0, cy1, Z0 + ch, 1.4, 0.36, zr=zr, brackets=("y0",))
    # pavilion fronts (landward): ground windows with grilles, upper timber window bands on corbels, çini bands
    for x0, x1, h, sign in ((-15.0, -6.0, 7.6, None), (6.0, 15.0, 8.4, "sh")):
        zf = Z0 + 4.2
        for (a, b) in ((x0 + 0.9, x0 + 2.9), (x0 + 3.5, x1 - 3.5), (x1 - 2.9, x1 - 0.9)):
            if b - a < 0.6:
                continue
            window(g, fr, a, b, Z0 + 1.1, Z0 + 3.3, 0.0, (0, -1, 0), cols=2, grille=True, zr=zr)
        # the upper floor: a projecting timber window band (dark frames, glazing) on stone corbels
        obox(g, fr, x0 + 0.6, x1 - 0.6, -0.45, 0.0, zf + 0.2, Z0 + h - 1.1, "wood_dark", 0.9, zr, skip=("y1",))
        n = int((x1 - x0 - 1.2) / 1.25)
        for k in range(n):
            a = x0 + 0.6 + (x1 - x0 - 1.2) * k / n + 0.12
            b = x0 + 0.6 + (x1 - x0 - 1.2) * (k + 1) / n - 0.12
            g.face([fr.p(a, -0.47, zf + 0.75), fr.p(b, -0.47, zf + 0.75), fr.p(b, -0.47, Z0 + h - 1.45), fr.p(a, -0.47, Z0 + h - 1.45)],
                   "glass", tuple(-fr.Y), zr, 0.9)
            g.face([fr.p(a, -0.47, zf + 0.35), fr.p(b, -0.47, zf + 0.35), fr.p(b, -0.47, zf + 0.62), fr.p(a, -0.47, zf + 0.62)],
                   "wood_mid", tuple(-fr.Y), zr, 0.9)
        for k in range(n + 1):
            a = x0 + 0.6 + (x1 - x0 - 1.2) * k / n
            obox(g, fr, a - 0.12, a + 0.12, -0.5, 0.0, zf - 0.35, zf + 0.2, "stone_light", 1.05, zr)
        cini_band(g, fr, x0 + 0.3, x1 - 0.3, Z0 + h - 0.95, Z0 + h - 0.2, -0.02, (0, -1, 0), 0.85)
        hip_roof(g, fr, x0, x1, 0.0, 13.0, Z0 + h, 1.3, 0.4, zr=zr, brackets=("y0", "y1"))
        if sign == "sh":
            wall_lm(g, fr, x0 + 0.8, x1 - 0.8, Z0 + 3.4, Z0 + 4.4, -0.03, "sh_sign", (0, -1, 0))
    # side and sea faces of the pavilions: window rows, çini band
    def side_windows(xx, sgn, h):
        for k in range(4):
            y0 = 1.2 + k * 2.9
            A = Vector(fr.p(xx, y0))
            B = Vector(fr.p(xx, y0 + 1.6))
            wf = Frame(tuple(A), (B - A).normalized(), fr.X * sgn)
            window(g, wf, 0.0, 1.6, Z0 + 1.1, Z0 + 3.2, 0.0, (0, 1, 0), cols=2, grille=True, zr=zr)
            window(g, wf, 0.0, 1.6, Z0 + 4.8, Z0 + h - 1.3, 0.0, (0, 1, 0), cols=2, zr=zr)
        sf = Frame(fr.p(xx, 0), fr.Y, fr.X * sgn)
        for k in range(12):
            a = 0.3 + k * (12.4 / 12)
            lmq(g, [sf.p(a, 0.02, Z0 + h - 0.95), sf.p(a + 12.4 / 12, 0.02, Z0 + h - 0.95), sf.p(a + 12.4 / 12, 0.02, Z0 + h - 0.2),
                    sf.p(a, 0.02, Z0 + h - 0.2)], "cini", tuple(fr.X * sgn))
    side_windows(-15.0, -1, 7.6)
    side_windows(15.0, 1, 8.4)
    # sea face: big timber doors to the berths, windows above
    for x0, x1, h in ((-15.0, -6.0, 7.6), (-6.0, 6.0, 9.4), (6.0, 15.0, 8.4)):
        for k in range(2):
            a = x0 + 1.2 + k * (x1 - x0 - 2.4) / 2
            b = a + (x1 - x0 - 2.4) / 2 - 0.8
            window(g, fr, a, b, Z0 + 0.3, Z0 + 3.4, 13.0, (0, 1, 0), "wood_dark", "wood_mid", cols=2, sill=False, zr=zr)
            window(g, fr, a, b, Z0 + 4.8, Z0 + h - 1.3, 13.0, (0, 1, 0), cols=3, zr=zr)
        cini_band(g, fr, x0 + 0.3, x1 - 0.3, Z0 + h - 0.95, Z0 + h - 0.2, 13.02, (0, 1, 0), 0.85)
    # the white loggia on the sea side: pointed arches on slim piers, a flat roof with a low parapet
    lx = [-12.0 + 4.0 * k for k in range(7)]
    ly0, ly1, lz = 13.0, 15.0, Z0 + 3.6
    for x in lx:
        obox(g, fr, x - 0.25, x + 0.25, ly1 - 0.5, ly1, Z0, lz, "white", 1.0, zr)
    for xa, xb in zip(lx, lx[1:]):
        a, b = xa + 0.25, xb - 0.25
        m = (a + b) / 2
        for (p0, p1) in (((a, Z0 + 2.5), (m, Z0 + 3.35)), ((m, Z0 + 3.35), (b, Z0 + 2.5))):
            g.face([fr.p(p0[0], ly1 + 0.01, p0[1]), fr.p(p1[0], ly1 + 0.01, p1[1]), fr.p(p1[0], ly1 + 0.01, lz), fr.p(p0[0], ly1 + 0.01, lz)],
                   "white", tuple(fr.Y), zr, 1.0)
    obox(g, fr, lx[0] - 0.4, lx[-1] + 0.4, ly0, ly1 + 0.15, lz, lz + 0.3, "white", 1.06, zr, skip=())
    obox(g, fr, lx[0] - 0.4, lx[-1] + 0.4, ly1 - 0.05, ly1 + 0.15, lz + 0.3, lz + 0.8, "white", 1.0, zr)
    # the square tower behind the portal (west of centre): çini panels, the tall lattice window, pyramid roof
    tx0, tx1, ty0, ty1, th = -5.6, -1.4, 3.6, 7.8, 13.4
    for name, a, b, yy, o in (("y0", tx0, tx1, ty0, (0, -1, 0)), ("y1", tx0, tx1, ty1, (0, 1, 0))):
        stone_bands(g, fr, a, b, yy, Z0 + ch, Z0 + th, o, "stone_light", 0.6, zr, 1.0, 8)
    for xx, sgn in ((tx0, -1), (tx1, 1)):
        sf = Frame(fr.p(xx, 0), fr.Y, fr.X * sgn)
        z = Z0 + ch
        i = 0
        while z < Z0 + th - 1e-6:
            ze = min(Z0 + th, z + 0.6)
            g.face([sf.p(ty0, 0, z), sf.p(ty1, 0, z), sf.p(ty1, 0, ze), sf.p(ty0, 0, ze)], "stone_light", tuple(fr.X * sgn), zr, 0.92 + 0.06 * (i % 2))
            z, i = ze, i + 1
    for yy, o, xa, xb in ((ty0, (0, -1, 0), tx0, tx1), (ty1, (0, 1, 0), tx1, tx0)):
        dy = -0.03 if o[1] < 0 else 0.03
        for k in range(3):
            a = xa + (xb - xa) * (0.08 + 0.28 * k)
            b = a + (xb - xa) * 0.26
            lmq(g, [fr.p(a, yy + dy, Z0 + th - 1.25), fr.p(b, yy + dy, Z0 + th - 1.25), fr.p(b, yy + dy, Z0 + th - 0.2),
                    fr.p(a, yy + dy, Z0 + th - 0.2)], "cini", tuple(fr.v(*o)))
        m = (tx0 + tx1) / 2
        w = 0.65 if o[1] < 0 else -0.65
        lmq(g, [fr.p(m - w, yy + dy, Z0 + ch + 0.3), fr.p(m + w, yy + dy, Z0 + ch + 0.3), fr.p(m + w, yy + dy, Z0 + th - 1.45),
                fr.p(m - w, yy + dy, Z0 + th - 1.45)], "lattice", tuple(fr.v(*o)))
    for xx, sgn in ((tx0, -1), (tx1, 1)):
        sf = Frame(fr.p(xx, 0), fr.Y, fr.X * sgn)
        for k in range(3):
            a = ty0 + (ty1 - ty0) * (0.08 + 0.28 * k)
            b = a + (ty1 - ty0) * 0.26
            q = [sf.p(a, 0.03, Z0 + th - 1.25), sf.p(b, 0.03, Z0 + th - 1.25), sf.p(b, 0.03, Z0 + th - 0.2), sf.p(a, 0.03, Z0 + th - 0.2)]
            lmq(g, q, "cini", tuple(fr.X * sgn))
    hip_roof(g, fr, tx0, tx1, ty0, ty1, Z0 + th, 1.25, 0.55, zr=zr)
    # the octagonal lantern on the east pavilion's sea corner, crescent finial
    lc = (11.0, 9.6)
    lr = 2.0
    oct_ = circle(lc[0], lc[1], lr, 8, math.pi / 8)
    lz0, lz1 = Z0 + 8.4, Z0 + 11.6
    ring_prism(g, fr, oct_, lz0 - 0.3, lz1, "stone_light", 1.0, zr, top=False)
    for i in range(8):
        a, b = oct_[i], oct_[(i + 1) % 8]
        A, B = Vector(fr.p(*a)), Vector(fr.p(*b))
        d = (B - A).normalized()
        mid = (A + B) / 2
        out = mid - Vector(fr.p(*lc))
        out.z = 0
        out.normalize()
        u0, u1 = mid - d * 0.42 + out * 0.02, mid + d * 0.42 + out * 0.02
        lmq(g, [tuple(u0 + ZV * (lz0 + 0.6 - u0.z)), tuple(u1 + ZV * (lz0 + 0.6 - u1.z)), tuple(u1 + ZV * (lz1 - 0.5 - u1.z)),
                tuple(u0 + ZV * (lz1 - 0.5 - u0.z))], "lattice", tuple(out))
    eave = circle(lc[0], lc[1], lr + 0.75, 8, math.pi / 8)
    ring_prism(g, fr, eave, lz1, lz1 + 0.25, "wood_dark", 0.9, zr, top=False, bot=True)
    cone = [fr.p(x, y, lz1 + 0.25) for x, y in eave]
    apex = fr.p(lc[0], lc[1], lz1 + 2.1)
    for i in range(8):
        q = [cone[i], cone[(i + 1) % 8], apex]
        fc = (Vector(q[0]) + Vector(q[1])) / 2 - Vector(fr.p(*lc))
        g.face(q, "roof", (fc.x, fc.y, 1.2), zr, 0.9 + 0.1 * (i % 2))
    ap = Vector(apex)
    g.cyl(ap.x, ap.y, ap.z - 0.1, ap.z + 0.9, 0.05, 6, "yellow")
    for k, (zz, rr) in enumerate(((0.25, 0.12), (0.55, 0.09))):
        g.sphere(tuple(ap + ZV * zz), rr, 6, 3, "yellow")
    # crescent: an arc of small beams facing the forecourt
    cc = ap + ZV * 1.12
    pts = [cc + Vector(fr.v(0.22 * math.cos(t), 0, 0.22 * math.sin(t))) for t in [math.radians(a) for a in range(-60, 241, 30)]]
    for a, b in zip(pts, pts[1:]):
        g.beam(tuple(a), tuple(b), 0.05, 0.05, "yellow")
    # covered walkway (pointed arcade) along the east quay to the gangway
    ax0, ax1 = -18.2, -15.3   # outer (piers) and inner edge, east of the building
    for k in range(5):
        y = 0.8 + k * 2.9
        obox(g, fr, ax0, ax0 + 0.35, y - 0.2, y + 0.2, Z0, Z0 + 3.0, "stone_light", 1.02, zr)
    obox(g, fr, ax0 - 0.1, ax1 + 0.3, 0.4, 12.6, Z0 + 3.0, Z0 + 3.6, "stone_light", 1.06, zr)
    for k in range(4):   # pointed arch heads between the piers
        y0, y1 = 0.8 + k * 2.9 + 0.2, 0.8 + (k + 1) * 2.9 - 0.2
        ym = (y0 + y1) / 2
        sf = Frame(fr.p(ax0 - 0.01, 0), fr.Y, fr.X)
        g.face([sf.p(y0, 0, Z0 + 2.3), sf.p(ym, 0, Z0 + 2.95), sf.p(ym, 0, Z0 + 3.0), sf.p(y0, 0, Z0 + 3.0)], "stone_light", tuple(-fr.X), zr, 1.0)
        g.face([sf.p(ym, 0, Z0 + 2.95), sf.p(y1, 0, Z0 + 2.3), sf.p(y1, 0, Z0 + 3.0), sf.p(ym, 0, Z0 + 3.0)], "stone_light", tuple(-fr.X), zr, 1.0)
    hip_roof(g, fr, ax0 - 0.1, ax1 + 0.3, 0.4, 12.6, Z0 + 3.6, 0.5, 0.3, zr=zr)
    # building collision
    for (a0, a1, b0, b1, h) in ((-15.0, -6.0, 0.0, 13.0, 9.0), (6.0, 15.0, 0.0, 13.0, 9.0), (-6.0, 6.0, cy0 - 0.2, 13.0, 9.0),
                                (-12.4, 12.4, 13.0, 15.15, 4.4),
                                (ax0 - 0.1, ax1 + 0.3, 0.4, 12.6, 3.6)):
        col.prism([C(a0, b0), C(a1, b0), C(a1, b1), C(a0, b1)], Z0 - 0.5, Z0 + h)
    vis.objects.link(bpy.data.objects.new("lmx_iskele", lm_lib.to_mesh(g, "lmx_iskele")))
    vis.objects.link(bpy.data.objects.new("lmx_iskele_head", lm_lib.to_mesh(hd, "lmx_iskele_head")))
    v = vapur(vis, col, fr)
    colc.objects.link(bpy.data.objects.new("COL_landmarks_iskele", col.mesh("COL_landmarks_iskele")))
    return {"terminal": g.tris(), "head": hd.tris(), "vapur": v}


def vapur(vis, col, ifr):
    """A white Şehir Hatları vapur berthed along the head's east face, bow to the shore: black boot band, two
    decks of windows, the bridge forward, one funnel with a dark top band, the open stern deck under an awning,
    rails, lifebuoys, the name boards and the flag."""
    g = G()
    L2, Bm = 28.0, 5.5              # half length, half beam
    c = Vector(ifr.p(-(20.4 + Bm), 5.0, 0.0))
    ZK = WZ - 0.7                   # keel datum: the main deck sits just above the quay, the boot band at the waterline
    fr = Frame((c.x, c.y, ZK), tuple(ifr.X[:2]), (-ifr.Y.x, -ifr.Y.y))   # x across (+x towards the quay), y to the bow
    zr = (WZ - 1.0, WZ + 13.0)

    def half(y):   # half beam along the hull: rounded stern, parallel body, fine bow
        if y < -L2 + 6:
            t = (y + L2) / 6
            return Bm * (0.62 + 0.38 * math.sin(t * math.pi / 2))
        if y > 12:
            t = (y - 12) / (L2 - 12)
            return Bm * math.cos(t * math.pi / 2) ** 0.9
        return Bm

    ys = [-L2, -L2 + 1.5, -L2 + 3.5, -L2 + 6, -10, 0, 12, 16, 20, 23.5, 26, L2]
    sheer = lambda y: 2.4 + 0.9 * max(0.0, (y - 10) / (L2 - 10)) ** 2 + 0.25 * max(0.0, (-y - 18) / 10)
    # hull: black boot band, white topsides, blue rubbing strake at the deck edge
    for i in range(len(ys) - 1):
        ya, yb = ys[i], ys[i + 1]
        for s in (-1, 1):
            ha, hb = half(ya) * s, half(yb) * s
            for z0f, z1f, sw, sh in ((-1.3, 0.45, "black", 1.0), (0.45, None, "white", 1.0)):
                za1 = sheer(ya) - 0.25 if z1f is None else z1f
                zb1 = sheer(yb) - 0.25 if z1f is None else z1f
                q = [fr.p(ha * 0.94 if z0f < 0 else ha, ya, z0f), fr.p(hb * 0.94 if z0f < 0 else hb, yb, z0f), fr.p(hb, yb, zb1), fr.p(ha, ya, za1)]
                nrm = fr.v(s, 0.0, 0.0)
                g.face(q, sw, tuple(nrm), zr, sh)
            q = [fr.p(ha, ya, sheer(ya) - 0.25), fr.p(hb, yb, sheer(yb) - 0.25), fr.p(hb, yb, sheer(yb)), fr.p(ha, ya, sheer(ya))]
            g.face(q, "blue", tuple(fr.v(s, 0, 0)), zr, 0.9)
    # stern transom and deck
    g.face([fr.p(-half(-L2), -L2, -1.3), fr.p(half(-L2), -L2, -1.3), fr.p(half(-L2), -L2, sheer(-L2)), fr.p(-half(-L2), -L2, sheer(-L2))], "white",
           tuple(fr.v(0, -1)), zr, 0.9)
    deck = [(half(y), y) for y in ys] + [(-half(y), y) for y in reversed(ys)]
    for i in range(len(ys) - 1):
        ya, yb = ys[i], ys[i + 1]
        g.face([fr.p(-half(ya), ya, sheer(ya)), fr.p(half(ya), ya, sheer(ya)), fr.p(half(yb), yb, sheer(yb)), fr.p(-half(yb), yb, sheer(yb))],
               "wood_light", (0, 0, 1), zr, 0.9)
    # main deck saloon
    zm0, zm1 = 2.4, 5.0
    sx = 4.9
    obox(g, fr, -sx, sx, -20.0, 14.0, zm0, zm1, "white", 1.0, zr, skip=("bot",))
    for s in (-1, 1):
        for k in range(22):
            y = -19.2 + k * 1.5
            q = [fr.p(s * (sx + 0.02), y, 3.2), fr.p(s * (sx + 0.02), y + 1.15, 3.2), fr.p(s * (sx + 0.02), y + 1.15, 4.4), fr.p(s * (sx + 0.02), y, 4.4)]
            g.face(q, "glass", tuple(fr.v(s, 0)), zr, 0.85)
    # upper deck (overhangs the open stern under an awning), its saloon and the bridge
    zu = 5.0
    obox(g, fr, -5.2, 5.2, -25.5, 14.5, zm1, zm1 + 0.2, "white", 1.05, zr, skip=())
    for s in (-1, 1):   # stern awning posts
        for y in (-25.2, -22.6):
            g.beam(fr.p(s * 4.9, y, sheer(y)), fr.p(s * 4.9, y, zm1), 0.12, 0.12, "white")
    obox(g, fr, -4.0, 4.0, -15.0, 7.5, zu + 0.2, zu + 2.6, "white", 1.0, zr, skip=("bot",))
    for s in (-1, 1):
        for k in range(14):
            y = -14.4 + k * 1.55
            q = [fr.p(s * 4.02, y, zu + 1.0), fr.p(s * 4.02, y + 1.15, zu + 1.0), fr.p(s * 4.02, y + 1.15, zu + 2.1), fr.p(s * 4.02, y, zu + 2.1)]
            g.face(q, "glass", tuple(fr.v(s, 0)), zr, 0.85)
    obox(g, fr, -4.3, 4.3, -15.3, 7.8, zu + 2.6, zu + 2.8, "white", 1.08, zr, skip=())
    # bridge: wheelhouse forward with a wrap of windows and wings
    obox(g, fr, -3.2, 3.2, 7.5, 11.0, zu + 0.2, zu + 3.0, "white", 1.0, zr, skip=("bot",))
    for (a, b) in ((-3.0, -1.1), (-0.95, 0.95), (1.1, 3.0)):
        g.face([fr.p(a, 11.02, zu + 1.6), fr.p(b, 11.02, zu + 1.6), fr.p(b, 11.02, zu + 2.6), fr.p(a, 11.02, zu + 2.6)], "glass", tuple(fr.v(0, 1)), zr, 0.8)
    for s in (-1, 1):
        g.face([fr.p(s * 3.22, 8.0, zu + 1.6), fr.p(s * 3.22, 10.7, zu + 1.6), fr.p(s * 3.22, 10.7, zu + 2.6), fr.p(s * 3.22, 8.0, zu + 2.6)], "glass",
               tuple(fr.v(s, 0)), zr, 0.8)
    obox(g, fr, -5.0, 5.0, 9.0, 10.6, zu + 1.25, zu + 1.45, "white", 1.0, zr, skip=())      # bridge wings
    obox(g, fr, -3.5, 3.5, 7.3, 11.3, zu + 3.0, zu + 3.2, "white", 1.08, zr, skip=())
    # funnel: oval, white with the dark top band
    fc = (0.0, -3.0)
    ell = [(fc[0] + 1.1 * math.cos(2 * math.pi * k / 12), fc[1] + 1.7 * math.sin(2 * math.pi * k / 12)) for k in range(12)]
    ring_prism(g, fr, ell, zu + 2.8, zu + 6.4, "white", 1.0, zr, top=False, smooth=True, scale_top=0.92)
    ring_prism(g, fr, [(fc[0] + (x - fc[0]) * 0.92, fc[1] + (y - fc[1]) * 0.92) for x, y in ell], zu + 6.4, zu + 7.4, "black", 1.0, zr,
               top=True, smooth=True, scale_top=0.97)
    # mast and stern flagstaff with the flag
    mp = fr.p(0, 9.2, zu + 3.2)
    g.cyl(mp[0], mp[1], mp[2], mp[2] + 4.6, 0.08, 6, "white")
    g.beam(fr.p(-1.0, 9.2, zu + 6.6), fr.p(1.0, 9.2, zu + 6.6), 0.07, 0.07, "white")
    g.sphere((mp[0], mp[1], mp[2] + 4.0), 0.14, 6, 3, "lamp")
    st = fr.p(0, -L2 + 0.6, sheer(-L2))
    g.cyl(st[0], st[1], st[2], st[2] + 4.2, 0.05, 6, "white")
    flag(g, (st[0], st[1], st[2] + 4.1), (-fr.Y.x, -fr.Y.y), 1.8, 1.2)
    # rails: upper deck edge and the bow / stern main deck
    def rail_run(pts, z, h=1.0):
        for a, b in zip(pts, pts[1:]):
            A, B = Vector(fr.p(a[0], a[1], z)), Vector(fr.p(b[0], b[1], z))
            g.beam(tuple(A + ZV * h), tuple(B + ZV * h), 0.06, 0.06, "white")
            n = max(1, int((B - A).length / 1.4))
            for k in range(n + 1):
                P_ = A.lerp(B, k / n)
                g.beam(tuple(P_), tuple(P_ + ZV * h), 0.05, 0.05, "white")
    for s in (-1, 1):
        rail_run([(s * 5.1, -25.4), (s * 5.1, 14.4)], zm1 + 0.2)
        rail_run([(s * half(y) * 0.96, y) for y in (14.2, 18.0, 22.0, 25.5)], sheer(18))
    rail_run([(-5.1, -25.4), (5.1, -25.4)], zm1 + 0.2)
    # lifebuoys on the upper rail, life-raft canisters on the upper deck
    for s in (-1, 1):
        for y in (-18.0, -6.0, 6.0):
            p = Vector(fr.p(s * 5.16, y, zm1 + 0.85))
            n = fr.v(s, 0)
            for k in range(8):
                a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
                q = [p + Vector(fr.v(0, math.cos(a0) * 0.36, math.sin(a0) * 0.36)), p + Vector(fr.v(0, math.cos(a1) * 0.36, math.sin(a1) * 0.36)),
                     p + Vector(fr.v(0, math.cos(a1) * 0.2, math.sin(a1) * 0.2)), p + Vector(fr.v(0, math.cos(a0) * 0.2, math.sin(a0) * 0.2))]
                g.face([tuple(v + Vector(n) * 0.02) for v in q], "orange" if k % 2 else "white", tuple(n), zr, 1.0)
        for y in (-22.0, 10.5):
            a, b = fr.p(s * 3.0, y - 0.7, zu + 2.8 + 0.4), fr.p(s * 3.0, y + 0.7, zu + 2.8 + 0.4)
            tube(g, a, b, 0.38, "white", 8, cap_b=True, cap_a=True, open_end=False)
    # name boards: ŞEHİR HATLARI amidships, the ship's name at the bow, both sides
    for s in (-1, 1):
        o = fr.p(s * (4.0 + 0.03), -4.0, zu + 0.62)
        lm_lib.text_faces(g, "ŞEHİR HATLARI", o, tuple(fr.v(0, -s)), (0, 0, 1), 0.5, "blue", size_w=9.0)
        yb = 15.0
        o = fr.p(s * (half(yb) + 0.06), yb, 1.75)
        lm_lib.text_faces(g, "BEŞİKTAŞ", o, tuple(fr.v(0, -s)), (0, 0, 1), 0.45, "blue", size_w=5.0)
    # bow: anchor hawse and bitts
    for s in (-1, 1):
        q = fr.p(s * half(22.0) * 0.98 + s * 0.02, 22.0, 2.4)
        g.sphere(q, 0.22, 6, 3, "black", sx=0.4)
        bp = fr.p(s * 1.5, 22.5, sheer(22.5))
        g.cyl(bp[0], bp[1], bp[2], bp[2] + 0.5, 0.15, 6, "black")
    # a few passengers at the rails
    for k, (x, y) in enumerate(((-4.4, -24.0), (-3.6, -23.2), (4.3, -24.4), (-4.6, -2.0), (4.5, 3.5))):
        p = fr.p(x, y, 0)
        zz = sheer(y) if y < -20 else zm1 + 0.2
        dd = fr.v(-1 if x < 0 else 1, 0)
        person(g, p[0], p[1], (dd.x, dd.y), None, "stand", seed=600 + k, z=ZK + zz)
    # collision: the hull (the car stops at the quay railing anyway)
    def C(x, y):
        q = fr.p(x, y)
        return (q[0], q[1])
    col.prism([C(-Bm, -L2), C(Bm, -L2), C(Bm, 12.0), C(-Bm, 12.0)], WZ - 3.0, WZ + 9.0)
    col.prism([C(-Bm, 12.0), C(Bm, 12.0), C(0.0, L2)], WZ - 3.0, WZ + 9.0)
    vis.objects.link(bpy.data.objects.new("lmx_iskele_vapur", lm_lib.to_mesh(g, "lmx_iskele_vapur")))
    return g.tris()


# ======================================================================== main
def main():
    vis, colc, far = lm_lib.new_scene()
    stats = {"kartal": kartal(vis, colc), "barbaros": barbaros(vis, colc), "iskele": iskele(vis, colc)}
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
        # the two plane trees standing between Beşiktaş Cd. and the eagle (one at the bed's west end)
        "dress_clear": [{"poly": [[22.5, 5.8], [25.5, 5.8], [25.5, 8.8], [22.5, 8.8]], "kinds": ["K_tree"]},
                        {"poly": [[33.3, 11.8], [36.3, 11.8], [36.3, 14.8], [33.3, 14.8]], "kinds": ["K_tree"]}],
        "far_clear": [],
        "spots": {"kartal": [36.0, 4.0], "barbaros": [148.0, 6.0], "iskele": [82.2, -113.0]},
    }
    lm_lib.save(GROUP, patch)
    print("SAVED", os.path.join(lm_lib.LM_DIR, GROUP, GROUP + ".blend"))


main()
