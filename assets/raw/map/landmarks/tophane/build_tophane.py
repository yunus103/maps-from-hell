# Tophane group: Nusretiye Camii, Kılıç Ali Paşa Camii, Tophane Çeşmesi, the Tophane clock tower and their grounds.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/tophane/build_tophane.py
# Writes tophane.blend (LM_VIS / LM_COL / LM_FAR) + patch.json next to this file (lm_lib.save). Atlas slot 8 comes
# from make_atlas.py (atlas/slot8.png + atlas/rects.json). Deterministic: no randomness without a fixed seed.
# Each landmark is modelled in a local frame (x right, y = its front, z up from its ground) and merged into world
# coordinates. Buildings sit on one ground height (bases run 0.6 m below it); walls, fences and loose dressing follow
# the real ground (ray cast against the context's city ground).
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
import lm_lib  # noqa: E402
from lm_lib import G, kit_lib  # noqa: E402

Fr = kit_lib.Fr
GROUP = "tophane"
SLOT = lm_lib.SLOTS[GROUP][0]
RECTS = json.load(open(os.path.join(HERE, "atlas", "rects.json"), encoding="utf-8"))
TAU = 2 * math.pi
rng = random.Random(1826)

NUS = (-668.0, -594.0)          # Nusretiye hall centre
NUS_YAW = math.atan2(0.305, 0.952)   # local +y faces the Meclis-i Mebusan link road, the sea behind
SAAT = (-700.0, -612.0)
CES = (-748.0, -600.0)
CES_YAW = math.radians(19.0)
KAP = (-796.8, -626.7)
KAP_YAW = math.atan2(0.599, 0.801)   # local +x toward Tophane, +y toward Kemeraltı Cd (the mosque's front)

GOLD = "yellow"
NWS = 0.86          # Nusretiye wall shade: grey marble walls under brighter white mouldings
LEAD = "steel"


# ---------------------------------------------------------------- ground (the context's city ground meshes)
def load_ground():
    path = os.path.join(HERE, "context.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n in ("city_land", "city_sidewalk", "city_courtyards", "city_road")]
    trees = []
    for ob in dst.objects:
        mw = ob.matrix_world
        vs = [mw @ v.co for v in ob.data.vertices]
        trees.append(BVHTree.FromPolygons(vs, [tuple(p.vertices) for p in ob.data.polygons]))
    return trees


TREES = load_ground()
_gz_cache = {}


def gz(x, y):
    key = (round(x, 2), round(y, 2))
    if key not in _gz_cache:
        best = None
        for t in TREES:
            h = t.ray_cast(Vector((x, y, 200.0)), Vector((0, 0, -1)))
            if h[0] is not None and (best is None or h[0].z > best):
                best = h[0].z
        _gz_cache[key] = best if best is not None else 0.0
    return _gz_cache[key]


class Place:
    """Local frame: origin (x, y), yaw of local +x."""

    def __init__(s, origin, yaw):
        s.o = origin
        s.ex = (math.cos(yaw), math.sin(yaw))
        s.ey = (-math.sin(yaw), math.cos(yaw))
        s.z = gz(*origin)

    def w(s, lx, ly):
        return (s.o[0] + s.ex[0] * lx + s.ey[0] * ly, s.o[1] + s.ex[1] * lx + s.ey[1] * ly)

    def wz(s, lx, ly):
        return gz(*s.w(lx, ly))


def put(world, local, P, follow=False, dz=None, at=None):
    """Merge a local builder into a world builder. follow: every vertex rides the ground; else one height: the ground
    at `at` (local point, default the origin) + dz."""
    if follow:
        def fn(v):
            X, Y = P.w(v.x, v.y)
            return Vector((X, Y, v.z + gz(X, Y)))
    else:
        z0 = (P.wz(*at) if at else P.z) + (dz or 0.0)

        def fn(v):
            X, Y = P.w(v.x, v.y)
            return Vector((X, Y, v.z + z0))
    world.merge(local, fn)


# ---------------------------------------------------------------- primitives (local)
def frame_of(cx, cy, nx, ny, d=0.0):
    """Wall frame on the face with outward normal (nx, ny) through (cx + nx d, cy + ny d)."""
    return Fr((cx + nx * d, cy + ny * d, 0.0), (-ny, nx, 0.0))


def rbox(g, c, u, hx, hy, z0, z1, sw, shade=1.0, bottom=False):
    n = (-u[1], u[0])
    ring = lambda z: [(c[0] + u[0] * a + n[0] * b, c[1] + u[1] * a + n[1] * b, z)
                      for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    r0, r1 = ring(z0), ring(z1)
    cc = (c[0], c[1], (z0 + z1) / 2)
    for i in range(4):
        j = (i + 1) % 4
        pts = [r0[i], r0[j], r1[j], r1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(3)]
        g.face(pts, sw, (fc[0] - cc[0], fc[1] - cc[1], 0), None, shade)
    g.face(r1, sw, (0, 0, 1), None, shade)
    if bottom:
        g.face(r0, sw, (0, 0, -1), None, shade)


def bx(g, x0, x1, y0, y1, z0, z1, sw, shade=1.0, skip=("bottom",)):
    g.box(x0, x1, y0, y1, z0, z1, sw, skip=skip, shade=shade)


def band(g, hx, hy, z0, z1, t, sw, cx=0.0, cy=0.0, shade=1.0):
    """Moulding ring around a rectangle (half sizes hx, hy): four boxes protruding t."""
    bx(g, cx - hx - t, cx + hx + t, cy - hy - t, cy - hy, z0, z1, sw, shade)
    bx(g, cx - hx - t, cx + hx + t, cy + hy, cy + hy + t, z0, z1, sw, shade)
    bx(g, cx - hx - t, cx - hx, cy - hy, cy + hy, z0, z1, sw, shade)
    bx(g, cx + hx, cx + hx + t, cy - hy, cy + hy, z0, z1, sw, shade)


def aprism(g, F, poly_az, o0, o1, sw, shade=1.0):
    """Prism of a polygon drawn in the (a, z) plane of frame F, from o0 to o1 off the wall."""
    g.prism([F.p(a, z, o0) for a, z in poly_az], [F.p(a, z, o1) for a, z in poly_az], sw, True, False, None, shade)


def arch_poly(F, a0, a1, z0, z1, o, seg=5, pointed=False):
    w = a1 - a0
    ac = (a0 + a1) / 2
    r = w / 2
    pts = [F.p(a0, z0, o), F.p(a1, z0, o)]
    if pointed:
        R = 0.8 * w
        h = math.sqrt(R * R - (R - r) ** 2)
        zs = z1 - h
        th = math.acos((ac - (a1 - R)) / R)
        pts.append(F.p(a1, zs, o))
        for i in range(1, seg + 1):
            t = th * i / seg
            pts.append(F.p(a1 - R + R * math.cos(t), zs + R * math.sin(t), o))
        for i in range(1, seg + 1):
            t = math.pi - th + th * i / seg
            pts.append(F.p(a0 + R + R * math.cos(t), zs + R * math.sin(t), o))
    else:
        zs = z1 - r
        for i in range(seg + 1):
            t = math.pi * i / seg
            pts.append(F.p(ac + r * math.cos(t), zs + r * math.sin(t), o))
    return pts


def window(g, F, a, w, z0, z1, frame=0.14, glass="glass", fsw="trim", pointed=False, seg=5, gshade=0.78,
           o=0.0, rect=False):
    a0, a1 = a - w / 2, a + w / 2
    if rect:
        if frame:
            g.face([F.p(a0 - frame, z0 - frame, o + 0.03), F.p(a1 + frame, z0 - frame, o + 0.03),
                    F.p(a1 + frame, z1 + frame, o + 0.03), F.p(a0 - frame, z1 + frame, o + 0.03)], fsw, tuple(F.n))
        g.face([F.p(a0, z0, o + 0.06), F.p(a1, z0, o + 0.06), F.p(a1, z1, o + 0.06), F.p(a0, z1, o + 0.06)],
               glass, tuple(F.n), shade=gshade)
        return
    if frame:
        g.face(arch_poly(F, a0 - frame, a1 + frame, z0 - frame, z1 + frame, o + 0.03, seg, pointed), fsw, tuple(F.n))
    g.face(arch_poly(F, a0, a1, z0, z1, o + 0.06, seg, pointed), glass, tuple(F.n), shade=gshade)


def atlas(g, F, name, a, z0, w, h, o=0.05, shade=1.0, two_sided=False):
    lm_lib.lm_quad(g, [F.p(a - w / 2, z0, o), F.p(a + w / 2, z0, o), F.p(a + w / 2, z0 + h, o), F.p(a - w / 2, z0 + h, o)],
                   SLOT, RECTS[name], shade, two_sided)


def dome(g, cx, cy, z, r, sw, squash=0.9, seg=16, rings=5, smooth=True, a0=0.0, a1=None, shade=1.0):
    """Lathe dome from the springing ring at z to the apex; a0..a1 (radians) for a semidome."""
    full = a1 is None
    n = seg if full else seg + 1
    span = TAU if full else a1 - a0
    prev = None
    for j in range(rings + 1):
        ph = (math.pi / 2) * j / rings
        rr, zz = r * math.cos(ph), z + r * squash * math.sin(ph)
        ring = [(cx + rr * math.cos(a0 + span * i / seg), cy + rr * math.sin(a0 + span * i / seg), zz) for i in range(n)]
        if prev:
            for i in range(seg):
                k = (i + 1) % n
                pts = [prev[i], prev[k], ring[0]] if j == rings else [prev[i], prev[k], ring[k], ring[i]]
                fc = [sum(p[q] for p in pts) / len(pts) for q in range(3)]
                g.face(pts, sw, (fc[0] - cx, fc[1] - cy, fc[2] - z + 0.01), None, shade, smooth)
        prev = ring
    return z + r * squash


def cone(g, cx, cy, z0, z1, r, seg, sw, smooth=False):
    g.cyl(cx, cy, z0, z1, r, seg, sw, r1=0.0, caps=False, smooth_=smooth)


def finial(g, x, y, z, s=1.0, sw=GOLD):
    g.cyl(x, y, z, z + 0.25 * s, 0.07 * s, 5, sw, r1=0.07 * s, caps=False, smooth_=False)
    g.sphere((x, y, z + 0.42 * s), 0.18 * s, 6, 4, sw)
    cone(g, x, y, z + 0.55 * s, z + 1.0 * s, 0.1 * s, 5, sw)


def alem(g, x, y, z, s=1.0, u=(1.0, 0.0)):
    """Gilded mosque finial: rod, three balls, crescent (in the plane of u)."""
    g.cyl(x, y, z, z + 1.6 * s, 0.07 * s, 5, GOLD, r1=0.05 * s, caps=False, smooth_=False)
    for zz, r in ((0.35, 0.26), (0.8, 0.2), (1.2, 0.14)):
        g.sphere((x, y, z + zz * s), r * s, 7, 4, GOLD)
    c = Vector((x, y, z + 2.0 * s))
    uu = Vector((u[0], u[1], 0.0))
    n = uu.cross(Vector((0, 0, 1)))
    outer = [c + uu * math.cos(t) * 0.45 * s + Vector((0, 0, math.sin(t) * 0.45 * s))
             for t in [math.radians(a) for a in range(-50, 231, 28)]]
    inner = [c + uu * 0.14 * s + uu * math.cos(t) * 0.36 * s + Vector((0, 0, math.sin(t) * 0.36 * s))
             for t in [math.radians(a) for a in range(-50, 231, 28)]]
    for i in range(len(outer) - 1):
        q = [tuple(outer[i]), tuple(outer[i + 1]), tuple(inner[i + 1]), tuple(inner[i])]
        g.face(q, GOLD, tuple(n))
        g.face(q[::-1], GOLD, tuple(-n))


def tympanum(g, F, r, zs, depth, seg=12, wall="stone_light", band_sw="white", roof=LEAD, bw=0.9, ob=0.55,
             crest=True, wshade=NWS):
    """Big round arch on a facade: tympanum wall, barrel vault behind it (lead), moulded archivolt + cresting."""
    arc = [(r * math.cos(math.pi * i / seg), zs + r * math.sin(math.pi * i / seg)) for i in range(seg + 1)]
    g.face([F.p(a, z, 0.0) for a, z in arc], wall, tuple(F.n), shade=wshade)
    up = Vector((0, 0, 1))
    for i in range(seg):
        (a0, z0), (a1, z1) = arc[i], arc[i + 1]
        q = [F.p(a0, z0, 0.0), F.p(a1, z1, 0.0), F.p(a1, z1, -depth), F.p(a0, z0, -depth)]
        am, zm = (a0 + a1) / 2, (z0 + z1) / 2 - zs
        g.face(q, roof, tuple(F.u * am + up * zm))
    R = r + bw
    for i in range(seg):
        t0, t1 = math.pi * i / seg, math.pi * (i + 1) / seg
        P = lambda rad, t, o: F.p(rad * math.cos(t), zs + rad * math.sin(t), o)
        g.face([P(r, t0, ob), P(R, t0, ob), P(R, t1, ob), P(r, t1, ob)], band_sw, tuple(F.n))
        tm = (t0 + t1) / 2
        g.face([P(R, t0, 0.0), P(R, t1, 0.0), P(R, t1, ob), P(R, t0, ob)], band_sw,
               tuple(F.u * math.cos(tm) + up * math.sin(tm)))
        g.face([P(r, t0, 0.0), P(r, t0, ob), P(r, t1, ob), P(r, t1, 0.0)], band_sw,
               tuple(-(F.u * math.cos(tm) + up * math.sin(tm))), shade=0.8)
        if crest:
            Rc = R + 0.75
            tc = (t0 + t1) / 2
            g.face([P(R, t0, ob * 0.5), P(R, t1, ob * 0.5), P(Rc, tc, ob * 0.5)], band_sw, tuple(F.n))
            g.face([P(R, t1, ob * 0.5), P(R, t0, ob * 0.5), P(Rc, tc, ob * 0.5)], band_sw, tuple(-F.n), shade=0.85)


def hip_roof(g, x0, x1, y0, y1, z, h, over, sw=LEAD, soffit="wood_dark", cx=None):
    X0, X1, Y0, Y1 = x0 - over, x1 + over, y0 - over, y1 + over
    w, d = X1 - X0, Y1 - Y0
    if w >= d:
        r0, r1 = (X0 + d / 2, (Y0 + Y1) / 2, z + h), (X1 - d / 2, (Y0 + Y1) / 2, z + h)
        faces = [[(X0, Y0, z), (X1, Y0, z), r1, r0], [(X1, Y1, z), (X0, Y1, z), r0, r1],
                 [(X0, Y1, z), (X0, Y0, z), r0], [(X1, Y0, z), (X1, Y1, z), r1]]
    else:
        r0, r1 = ((X0 + X1) / 2, Y0 + w / 2, z + h), ((X0 + X1) / 2, Y1 - w / 2, z + h)
        faces = [[(X1, Y0, z), (X1, Y1, z), r1, r0], [(X0, Y1, z), (X0, Y0, z), r0, r1],
                 [(X0, Y0, z), (X1, Y0, z), r0], [(X1, Y1, z), (X0, Y1, z), r1]]
    g.poly_out(faces, sw, ((X0 + X1) / 2, (Y0 + Y1) / 2, z), None)
    if soffit:
        g.face([(X0, Y0, z), (X1, Y0, z), (X1, Y1, z), (X0, Y1, z)], soffit, (0, 0, -1), shade=0.7)
    return ((r0[0] + r1[0]) / 2, (r0[1] + r1[1]) / 2, z + h)


def octagon(cx, cy, r, z, rot=math.pi / 8):
    return [(cx + r * math.cos(rot + TAU * i / 8), cy + r * math.sin(rot + TAU * i / 8), z) for i in range(8)]


def minaret(g, x, y, zp, h, r, balconies, cap, ped=1.45, sw="stone_light", seg=12):
    """Pedestal (square, to zp), fluted shaft tapering from r, corbelled şerefe balconies with railings, lead cone
    cap and alem. Returns the top of the alem."""
    bx(g, x - ped, x + ped, y - ped, y + ped, -0.6, zp, sw)
    band(g, ped - 0.01, ped - 0.01, zp - 0.5, zp, 0.18, "trim", x, y)
    g.cyl(x, y, zp, zp + 1.3, ped * 1.02, 8, sw, r1=r * 1.08, caps=False, smooth_=False, rot=math.pi / 8)
    z, rc = zp + 1.3, r
    for zb in balconies:
        r1 = rc * 0.95
        g.cyl(x, y, z, zb - 1.0, rc, seg, sw, r1=r1, caps=False, smooth_=False)
        g.cyl(x, y, zb - 1.0, zb - 0.1, r1, seg, "trim", r1=r1 + 0.62, caps=False, smooth_=False)
        g.cyl(x, y, zb - 0.1, zb + 0.08, r1 + 0.66, seg, "stone_light", caps=True, smooth_=False)
        g.cyl(x, y, zb + 0.08, zb + 1.0, r1 + 0.62, seg, "white", caps=False, smooth_=False)
        g.cyl(x, y, zb + 1.0, zb + 1.08, r1 + 0.66, seg, "trim", caps=True, smooth_=False)
        z, rc = zb + 0.08, r1 * 0.97
    g.cyl(x, y, z, h, rc, seg, sw, r1=rc * 0.95, caps=False, smooth_=False)
    g.cyl(x, y, h, h + 0.25, rc * 0.95 + 0.12, seg, "trim", caps=True, smooth_=False)
    cone(g, x, y, h + 0.25, h + cap, rc * 0.95 + 0.1, seg, LEAD)
    alem(g, x, y, h + cap - 0.15, 0.8)
    return h + cap + 2.2


def person(g, x, y, rot, shirt, pants="metal", skin="skin_dark", h=1.72, sit=False):
    u = (math.cos(rot), math.sin(rot))
    k = h / 1.72
    if not sit:
        rbox(g, (x, y), u, 0.17 * k, 0.11 * k, 0.0, 0.86 * k, pants)
        z0 = 0.86 * k
    else:
        rbox(g, (x, y), u, 0.17 * k, 0.11 * k, 0.0, 0.45, pants)
        rbox(g, (x + u[1] * 0.2, y - u[0] * 0.2), u, 0.17 * k, 0.24 * k, 0.42, 0.56, pants)
        z0 = 0.56
    g.cyl(x, y, z0, z0 + 0.6 * k, 0.21 * k, 6, shirt, r1=0.17 * k, caps=True, smooth_=False, rot=rot)
    g.cyl(x, y, z0 + 0.6 * k, z0 + 0.86 * k, 0.11 * k, 6, skin, r1=0.1 * k, caps=True, smooth_=False, rot=rot)


SHIRTS = ["fabric_blue", "red", "green_dark", "cream", "fabric_purple", "khaki", "oxblood", "teal_dark", "white",
          "mustard", "black"]


def crowd(g, pts):
    for i, (x, y, rot) in enumerate(pts):
        person(g, x, y, rot, SHIRTS[i % len(SHIRTS)], ["metal", "wood_dark", "fabric_blue", "black"][i % 4],
               ["skin_dark", "bread", "pot"][i % 3], 1.62 + 0.14 * ((i * 7) % 5) / 4)


def card2(g, pts, kind, nrm):
    """Two-sided card: kit_lib's own back copy is welded away by to_mesh, so the back sits 4 mm behind."""
    g.card(pts, kind, nrm, two_sided=False)
    n = Vector(nrm).normalized() * 0.004
    g.card([tuple(Vector(p) - n) for p in pts], kind, tuple(-Vector(nrm)), two_sided=False, shade=0.8)


def tree(g, x, y, h, r, trunk="wood_dark"):
    g.cyl(x, y, -0.3, h * 0.5, 0.17 + h * 0.012, 6, trunk, r1=0.11, caps=False, smooth_=False)
    zc = h * 0.62
    for k in range(3):
        a = math.pi * k / 3 + 0.3
        u = Vector((math.cos(a), math.sin(a), 0.0))
        n = Vector((-u.y, u.x, 0.0))
        c = Vector((x, y, zc))
        pts = [c - u * r - Vector((0, 0, h * 0.4)), c + u * r - Vector((0, 0, h * 0.4)),
               c + u * r + Vector((0, 0, h * 0.4)), c - u * r + Vector((0, 0, h * 0.4))]
        card2(g, [tuple(p) for p in pts], "tree", tuple(n))
    c = Vector((x, y, zc + h * 0.05))
    card2(g, [tuple(c + Vector(v)) for v in ((-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0))], "tree", (0, 0, 1))


def cypress(g, x, y, h, r=0.75):
    g.cyl(x, y, -0.2, 0.9, 0.12, 5, "wood_dark", caps=False, smooth_=False)
    g.cyl(x, y, 0.7, h * 0.35, r * 0.8, 8, "green_dark", r1=r, caps=True, smooth_=False, zr=(0, h))
    g.cyl(x, y, h * 0.35, h * 0.75, r, 8, "green_dark", r1=r * 0.6, caps=False, smooth_=False, zr=(0, h))
    g.cyl(x, y, h * 0.75, h, r * 0.6, 8, "green_dark", r1=0.04, caps=False, smooth_=False, zr=(0, h))


def lamp(g, x, y, h=3.8):
    g.cyl(x, y, -0.2, 0.55, 0.17, 6, "metal", r1=0.12, caps=True, smooth_=False)
    g.cyl(x, y, 0.55, h, 0.065, 5, "metal", caps=False, smooth_=False)
    g.cyl(x, y, h, h + 0.12, 0.2, 6, "metal", caps=True, smooth_=False)
    g.cyl(x, y, h + 0.12, h + 0.55, 0.17, 6, "lamp", r1=0.22, caps=False, smooth_=False)
    g.cyl(x, y, h + 0.55, h + 0.82, 0.25, 6, "metal", r1=0.02, caps=True, smooth_=False)
    finial(g, x, y, h + 0.78, 0.35, "metal")


def bench(g, x, y, rot):
    u = (math.cos(rot), math.sin(rot))
    n = (-u[1], u[0])
    rbox(g, (x, y), u, 0.85, 0.22, 0.4, 0.47, "wood_mid")
    rbox(g, (x - n[0] * 0.24, y - n[1] * 0.24), u, 0.85, 0.03, 0.5, 0.88, "wood_mid")
    for s in (-0.7, 0.7):
        rbox(g, (x + u[0] * s, y + u[1] * s), u, 0.04, 0.22, -0.1, 0.4, "metal")


def planter(g, x, y, rot, L=2.4):
    u = (math.cos(rot), math.sin(rot))
    rbox(g, (x, y), u, L / 2, 0.45, -0.2, 0.75, "white")
    rbox(g, (x, y), u, L / 2 - 0.08, 0.37, 0.75, 0.8, "plant_dark")
    for s in (-L / 4, L / 4):
        c = (x + u[0] * s, y + u[1] * s)
        card2(g, [(c[0] - u[0] * 0.6, c[1] - u[1] * 0.6, 0.7), (c[0] + u[0] * 0.6, c[1] + u[1] * 0.6, 0.7),
                  (c[0] + u[0] * 0.6, c[1] + u[1] * 0.6, 1.6), (c[0] - u[0] * 0.6, c[1] - u[1] * 0.6, 1.6)],
              "bush", (-u[1], u[0], 0))


def railing_run(g, p0, p1, z0, h, tile=2.0, shade=1.0, two_sided=True):
    """Iron railing (atlas cut-out) between two local points."""
    p0, p1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    L = (p1 - p0).length
    n = max(1, round(L / tile))
    for i in range(n):
        a, b = p0.lerp(p1, i / n), p0.lerp(p1, (i + 1) / n)
        lm_lib.lm_quad(g, [(a.x, a.y, z0), (b.x, b.y, z0), (b.x, b.y, z0 + h), (a.x, a.y, z0 + h)], SLOT,
                       RECTS["railing"], shade, two_sided)


# ---------------------------------------------------------------- collision (world)
class Cols:
    def __init__(s):
        s.c = lm_lib.Col()

    def box(s, P, cx, cy, hx, hy, z1, rot=0.0, z0=-1.0, follow=False):
        """Local box (centre, half sizes, local rotation) from ground+z0 to ground+z1 (one height: the max ground
        under its corners; follow: z1 above the highest corner)."""
        u = (math.cos(rot), math.sin(rot))
        n = (-u[1], u[0])
        loc = [(cx + u[0] * a + n[0] * b, cy + u[1] * a + n[1] * b) for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        ring = [P.w(*p) for p in loc]
        zs = [gz(*p) for p in ring] + [P.z]
        base = max(zs) if follow else P.z
        s.c.prism(ring, min(zs) + z0, base + z1)

    def poly(s, P, pts, z1, z0=-1.0, inset=0.015):
        """Convex local polygon split into <= 4-point pieces (fan of quads), each shrunk a little so no two pieces
        share a vertex."""
        ring = [P.w(*p) for p in pts]
        zs = [gz(*p) for p in ring] + [P.z]
        i = 1
        while i < len(ring) - 1:
            j = min(i + 2, len(ring) - 1)
            piece = [ring[0]] + ring[i:j + 1]
            cxp = sum(p[0] for p in piece) / len(piece)
            cyp = sum(p[1] for p in piece) / len(piece)
            piece = [(p[0] + (cxp - p[0]) * inset, p[1] + (cyp - p[1]) * inset) for p in piece]
            s.c.prism(piece, min(zs) + z0, max(zs) + z1)
            i = j
        return s

    def mesh(s, name):
        return s.c.mesh(name)


# ================================================================ NUSRETİYE
NH = 9.0          # hall half width
NUS_DOME_Z = 24.3


def nus_hall(g):
    H = NH
    bx(g, -H - 0.35, H + 0.35, -H - 0.35, H + 0.35, -0.6, 0.55, "stone")
    bx(g, -H, H, -H, H, 0.55, 13.5, "stone_light", NWS, skip=("bottom", "top"))
    band(g, H, H, 5.9, 6.25, 0.12, "trim")
    band(g, H, H, 13.0, 13.55, 0.35, "trim")
    g.face([(-H, -H, 13.5), (H, -H, 13.5), (H, H, 13.5), (-H, H, 13.5)], LEAD, (0, 0, 1))
    # windows: three rows on the sides and the back (the front's lower part is the kasr)
    for nx, ny in ((1, 0), (-1, 0), (0, -1), (0, 1)):
        F = frame_of(0, 0, nx, ny, H)
        for a in (-5.0, 0.0, 5.0):
            if ny != 1:
                window(g, F, a, 1.5, 2.3, 5.2, fsw="white")
                window(g, F, a, 1.45, 7.3, 10.6, fsw="white")
                g.face([F.p(a - 0.95, 6.9, 0.05), F.p(a + 0.95, 6.9, 0.05), F.p(a + 0.95, 7.05, 0.05),
                        F.p(a - 0.95, 7.05, 0.05)], "white", tuple(F.n))
        # tympanum with three arched windows and an oculus
        tympanum(g, F, 7.3, 13.5, H)
        for a in (-3.0, 0.0, 3.0):
            window(g, F, a, 1.25, 14.4 + (0.6 if a == 0 else 0.0), 17.4 + (0.6 if a == 0 else 0.0), fsw="white",
                   o=0.0)
        c = Vector(F.p(0, 19.4, 0.05))
        ring = [tuple(c + F.u * math.cos(t) * 0.55 + Vector((0, 0, math.sin(t) * 0.55))) for t in
                [TAU * i / 10 for i in range(10)]]
        g.face(ring, "glass", tuple(F.n), shade=0.75)
    # corner turrets: octagonal, domelet, gilded finial
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * H, sy * H
            g.prism(octagon(cx, cy, 2.0, -0.6), octagon(cx, cy, 2.0, 18.2), "stone_light", caps=False, shade=NWS)
            g.prism(octagon(cx, cy, 2.25, 13.0), octagon(cx, cy, 2.25, 13.6), "trim", caps=False)
            g.prism(octagon(cx, cy, 2.3, 18.2), octagon(cx, cy, 2.3, 18.7), "trim", caps=True)
            for k in range(8):
                t = math.pi / 8 + TAU * (k + 0.5) / 8
                nx, ny = math.cos(t), math.sin(t)
                if nx * sx + ny * sy > 0.3:
                    F = Fr((cx + nx * 2.0 * math.cos(math.pi / 8), cy + ny * 2.0 * math.cos(math.pi / 8), 0),
                           (-ny, nx, 0.0))
                    window(g, F, 0.0, 0.55, 15.0, 16.9, frame=0.08, fsw="white")
            top = dome(g, cx, cy, 18.7, 1.95, LEAD, 1.0, 10, 4)
            finial(g, cx, cy, top - 0.05, 1.4)
    # drum: 16 windows between buttresses, gilded finials on the buttresses
    R = 7.7
    g.prism([(R * math.cos(TAU * i / 16), R * math.sin(TAU * i / 16), 13.5) for i in range(16)],
            [(R * math.cos(TAU * i / 16), R * math.sin(TAU * i / 16), 24.0) for i in range(16)], "stone_light",
            caps=False, smooth_=True, shade=NWS)
    for i in range(16):
        t = TAU * (i + 0.5) / 16
        nx, ny = math.cos(t), math.sin(t)
        F = Fr((nx * R * math.cos(math.pi / 16), ny * R * math.cos(math.pi / 16), 0), (-ny, nx, 0.0))
        window(g, F, 0.0, 1.15, 21.0, 23.2, frame=0.1, fsw="white")
        tb = TAU * i / 16
        u = (math.cos(tb), math.sin(tb))
        rbox(g, (u[0] * (R + 0.25), u[1] * (R + 0.25)), u, 0.45, 0.3, 19.5, 24.0, "white")
        finial(g, u[0] * (R + 0.35), u[1] * (R + 0.35), 24.5, 1.25)
    g.cyl(0, 0, 23.9, 24.35, R + 0.55, 16, "trim", caps=True, smooth_=False)
    top = dome(g, 0, 0, NUS_DOME_Z, R, LEAD, 0.8, 20, 6)
    g.cyl(0, 0, top - 0.25, top + 0.25, 0.75, 8, LEAD, r1=0.45, caps=True, smooth_=True)
    alem(g, 0, 0, top + 0.2, 1.6, (0.0, 1.0))
    # qibla apse with its semidome
    bx(g, -5.0, 5.0, -12.6, -H, -0.6, 11.2, "stone_light", NWS, skip=("bottom", "top", "back"))
    band(g, 5.0, 1.8, 10.7, 11.25, 0.25, "trim", 0, -10.8)
    F = frame_of(0, -12.6, 0, -1)
    for a in (-2.4, 2.4):
        window(g, F, a, 1.3, 2.4, 5.0, fsw="white")
        window(g, F, a, 1.2, 7.0, 9.7, fsw="white")
    for sx in (-1, 1):
        F = frame_of(sx * 5.0, -10.8, sx, 0)
        window(g, F, 0.0, 1.1, 7.0, 9.6, fsw="white")
    g.face([(-5.0, -12.6, 11.2), (5.0, -12.6, 11.2), (5.0, -H, 11.2), (-5.0, -H, 11.2)], LEAD, (0, 0, 1))
    top = dome(g, 0, -H, 11.2, 4.9, LEAD, 0.95, 12, 4, a0=math.pi, a1=TAU)
    finial(g, 0, -H - 3.2, 11.2 + 3.6, 1.2)


def nus_annexes(g):
    """One-storey side galleries with tall round-arched windows (brown frames, sunburst fanlights) and lead domelets."""
    for sx in (-1, 1):
        x0, x1 = (NH, NH + 3.6) if sx > 0 else (-NH - 3.6, -NH)
        bx(g, x0, x1, -6.8, 8.6, -0.6, 7.6, "stone_light", NWS, skip=("bottom", "top"))
        xo = x1 if sx > 0 else x0
        band(g, (x1 - x0) / 2, 7.7, 7.2, 7.75, 0.22, "trim", (x0 + x1) / 2, 0.9)
        g.face([(x0, -6.8, 7.6), (x1, -6.8, 7.6), (x1, 8.6, 7.6), (x0, 8.6, 7.6)], LEAD, (0, 0, 1))
        F = frame_of(xo, 0.9, sx, 0)
        for a in (-6.0, -3.0, 0.0, 3.0, 6.0):
            a2 = a * sx
            window(g, F, a2, 2.1, 1.2, 6.2, frame=0.2, fsw="oxblood", glass="glass", gshade=0.72)
            atlas(g, F, "fanlight", a2, 5.15, 2.1, 1.05, o=0.09)
            g.face([F.p(a2 - 1.05, 5.1, 0.08), F.p(a2 + 1.05, 5.1, 0.08), F.p(a2 + 1.05, 5.22, 0.08),
                    F.p(a2 - 1.05, 5.22, 0.08)], "wood_mid", tuple(F.n))
            g.face([F.p(a2 - 0.05, 1.2, 0.08), F.p(a2 + 0.05, 1.2, 0.08), F.p(a2 + 0.05, 5.1, 0.08),
                    F.p(a2 - 0.05, 5.1, 0.08)], "wood_mid", tuple(F.n))
        for yy in (-3.5, 1.0, 5.5):
            cx = (x0 + x1) / 2
            g.cyl(cx, yy, 7.6, 8.1, 1.35, 10, "trim", caps=False, smooth_=False)
            top = dome(g, cx, yy, 8.1, 1.35, LEAD, 0.95, 10, 3)
            finial(g, cx, yy, top - 0.05, 0.9)


def nus_kasr(g):
    """Hünkâr kasrı: two-storey front block with a columned entrance portico, side pavilions with hipped roofs and
    the sultan's door under its swooping baroque hood."""
    y0, y1 = NH, 16.0
    bx(g, -12.6, 12.6, y0 - 0.2, y1, -0.6, 10.8, "stone_light", NWS, skip=("bottom", "top"))
    band(g, 12.6, (y1 - y0 + 0.2) / 2, 5.6, 5.95, 0.12, "trim", 0, (y0 - 0.2 + y1) / 2)
    hip_roof(g, -12.6, 12.6, y0 - 0.2, y1, 10.8, 2.0, 0.75)
    F = frame_of(0, y1, 0, 1)
    for a in (-10.2, -7.4, 7.4, 10.2):
        window(g, F, a, 1.7, 1.0, 4.7, frame=0.18, fsw="white", glass="glass")
        atlas(g, F, "fanlight", a, 3.85, 1.7, 0.85, o=0.09)
    for a in (-10.4, -8.2, -6.0, 6.0, 8.2, 10.4):
        window(g, F, a, 1.2, 6.7, 9.5, frame=0.14, fsw="oxblood", rect=True)
    # entrance portico (two storeys): columns, entablature, white pierced balustrade, the door and its kitabe
    bx(g, -4.8, 4.8, y1, y1 + 2.9, -0.6, 0.55, "stone")
    for a in (-4.2, -1.4, 1.4, 4.2):
        g.cyl(a, y1 + 2.5, 0.55, 5.0, 0.3, 8, "white", caps=False, smooth_=True)
        g.cyl(a, y1 + 2.5, 5.0, 5.35, 0.42, 4, "trim", caps=True, smooth_=False, rot=math.pi / 4)
    bx(g, -4.8, 4.8, y1, y1 + 2.9, 5.35, 6.05, "trim")
    railing_run(g, (-4.7, y1 + 2.8), (4.7, y1 + 2.8), 6.05, 0.95, tile=1.0, shade=1.15)
    window(g, F, 0.0, 2.0, 0.55, 4.0, frame=0.25, glass="wood_dark", fsw="white", gshade=1.0)
    atlas(g, F, "kitabe", 0.0, 4.25, 3.0, 0.55, o=0.08)
    for a in (-3.0, 3.0):
        window(g, F, a, 1.0, 1.4, 3.6, frame=0.1, fsw="white", rect=True)
    for a in (-3.2, 0.0, 3.2):
        window(g, F, a, 1.25, 6.7, 9.6, frame=0.14, fsw="white", pointed=False)
    # side pavilions (wings)
    for sx in (-1, 1):
        xa, xb = (12.6, 18.6) if sx > 0 else (-18.6, -12.6)
        bx(g, xa, xb, 8.2, 15.2, -0.6, 10.0, "stone_light", NWS, skip=("bottom", "top"))
        band(g, 3.0, 3.5, 5.3, 5.6, 0.12, "trim", (xa + xb) / 2, 11.7)
        top = hip_roof(g, xa, xb, 8.2, 15.2, 10.0, 2.3, 0.8)
        finial(g, top[0], top[1], top[2] - 0.05, 1.5)
        for nx, ny, c0, span in ((0, 1, ((xa + xb) / 2, 15.2), 3.0), (sx, 0, (xb if sx > 0 else xa, 11.7), 3.5)):
            F = frame_of(c0[0], c0[1], nx, ny)
            for a in (-span * 0.5, span * 0.5):
                window(g, F, a, 1.1, 1.3, 4.3, frame=0.14, fsw="white")
                window(g, F, a, 1.1, 6.6, 9.1, frame=0.14, fsw="oxblood", rect=True)
        # sultan's door with the swooping hood on the outer side
        F = frame_of(xb if sx > 0 else xa, 11.7, sx, 0)
        window(g, F, 0.0, 1.5, -0.2, 3.1, frame=0.22, glass="wood_dark", fsw="white", gshade=1.0)
        hood(g, F, 0.0, 3.5, 2.6, 1.5)


def hood(g, F, a, z, w, d, seg=8):
    """Baroque door hood: a swooping half-dish canopy (lead above, oxblood soffit) over a door on frame F."""
    up = Vector((0, 0, 1))
    pts_o, pts_i = [], []
    for i in range(seg + 1):
        t = math.pi * i / seg
        r_a = w / 2 * math.cos(t)
        r_o = d * math.sin(t)
        lift = 0.55 * (1 - math.sin(t)) ** 2
        pts_o.append(Vector(F.p(a + r_a * 1.08, z + lift, r_o * 1.05)))
        pts_i.append(Vector(F.p(a + r_a * 0.5, z + 0.9, r_o * 0.25)))
    for i in range(seg):
        q = [tuple(pts_o[i]), tuple(pts_o[i + 1]), tuple(pts_i[i + 1]), tuple(pts_i[i])]
        g.face(q, LEAD, tuple(up + F.n * 0.6))
        g.face(q[::-1], "oxblood", tuple(-up), shade=0.8)
    for i in range(seg):
        a0, a1 = pts_o[i], pts_o[i + 1]
        q = [tuple(a0 - up * 0.22), tuple(a1 - up * 0.22), tuple(a1), tuple(a0)]
        g.face(q, "trim", tuple((a0 + a1) / 2 - Vector(F.p(a, z, 0))))


NUS_MIN = [(-14.4, 6.2), (14.4, 6.2)]
NUS_SAD = (-22.6, 17.4)
NUS_KIOSK = (22.0, 18.6)


def nus_minarets(g):
    tops = []
    for x, y in NUS_MIN:
        tops.append(minaret(g, x, y, 11.6, 37.6, 1.02, (25.6, 33.2), 5.2, ped=1.55, sw="white"))
    return tops


def nus_court(g):
    """Precinct: stone-and-railing fence with gate piers and the closed cream iron gate, name plaques, şadırvan,
    trees, lamps, benches, planters and people (local, follows the ground)."""
    X0, X1, Y0, Y1 = -27.0, 27.0, -21.0, 22.6
    G0 = 3.2   # half width of the front gate
    runs = [((X0, Y0), (X1, Y0)), ((X1, Y0), (X1, Y1)), ((X0, Y1), (X0, Y0)), ((X1, Y1), (G0 + 0.5, Y1)),
            ((-G0 - 0.5, Y1), (X0, Y1))]
    for p0, p1 in runs:
        u = Vector((p1[0] - p0[0], p1[1] - p0[1], 0))
        L = u.length
        u.normalize()
        c = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        rbox(g, c, (u.x, u.y), L / 2 + 0.25, 0.28, -0.5, 0.62, "stone_light")
        railing_run(g, p0, p1, 0.62, 1.55)
        n = max(1, round(L / 6.0))
        for i in range(n + 1):
            p = (p0[0] + (p1[0] - p0[0]) * i / n, p0[1] + (p1[1] - p0[1]) * i / n)
            rbox(g, p, (u.x, u.y), 0.32, 0.32, -0.5, 2.35, "stone_light")
            rbox(g, p, (u.x, u.y), 0.4, 0.4, 2.35, 2.55, "trim")
    # gate: piers with gilded tips, closed cream gate, pylons with the name plaque and the kitabe
    for sx in (-1, 1):
        x = sx * (G0 + 0.5)
        bx(g, x - 0.5, x + 0.5, Y1 - 0.5, Y1 + 0.5, -0.5, 3.6, "stone_light")
        bx(g, x - 0.62, x + 0.62, Y1 - 0.62, Y1 + 0.62, 3.6, 3.85, "trim")
        finial(g, x, Y1, 3.85, 1.6)
        xp = sx * (G0 + 2.9)
        bx(g, xp - 1.9, xp + 1.9, Y1 - 0.35, Y1 + 0.35, -0.5, 2.3, "stone_light")
        bx(g, xp - 2.0, xp + 2.0, Y1 - 0.45, Y1 + 0.45, 2.3, 2.5, "trim")
        F = frame_of(xp, Y1, 0, 1, 0.35)
        if sx < 0:
            atlas(g, F, "plaque_nus", 0.0, 0.8, 3.4, 0.85, o=0.03)
        else:
            atlas(g, F, "kitabe", 0.0, 0.85, 3.4, 0.62, o=0.03)
    railing_run(g, (-G0, Y1), (G0, Y1), 0.0, 2.75, tile=1.1, shade=1.05)
    # şadırvan: tent-like curved lead roof on ten columns, the round marble basin
    sx_, sy_ = NUS_SAD
    g.cyl(sx_, sy_, -0.4, 0.25, 3.4, 14, "stone_light", caps=True, smooth_=False)
    g.cyl(sx_, sy_, 0.25, 1.35, 1.45, 12, "white", caps=True, smooth_=True)
    g.cyl(sx_, sy_, 1.35, 1.55, 1.7, 12, "trim", caps=True, smooth_=False)
    for i in range(10):
        t = TAU * i / 10
        g.cyl(sx_ + 2.7 * math.cos(t), sy_ + 2.7 * math.sin(t), 0.25, 3.6, 0.15, 6, "white", caps=False, smooth_=False)
    g.cyl(sx_, sy_, 3.6, 3.95, 2.95, 14, "oxblood", caps=False, smooth_=False)
    g.face([(sx_ + 2.95 * math.cos(TAU * i / 14), sy_ + 2.95 * math.sin(TAU * i / 14), 3.6) for i in range(14)],
           "wood_dark", (0, 0, -1), shade=0.7)
    prof = [(3.75, 3.95), (2.75, 4.5), (1.7, 5.45), (0.85, 6.7), (0.1, 7.9)]
    for (ra, za), (rb, zb) in zip(prof, prof[1:]):
        g.cyl(sx_, sy_, za, zb, ra, 14, LEAD, r1=rb, caps=False, smooth_=True)
    g.face([(sx_ + 3.75 * math.cos(TAU * i / 14), sy_ + 3.75 * math.sin(TAU * i / 14), 3.95) for i in range(14)],
           "oxblood", (0, 0, -1), shade=0.6)
    finial(g, sx_, sy_, 7.8, 1.5)
    # muvakkithane-sized sebil kiosk at the front right corner (grilled window, little lead dome)
    kx, ky = NUS_KIOSK
    bx(g, kx - 2.2, kx + 2.2, ky - 2.2, ky + 2.2, -0.5, 4.2, "stone_light", skip=("bottom", "top"))
    band(g, 2.2, 2.2, 3.9, 4.35, 0.3, "trim", kx, ky)
    g.face([(kx - 2.2, ky - 2.2, 4.2), (kx + 2.2, ky - 2.2, 4.2), (kx + 2.2, ky + 2.2, 4.2), (kx - 2.2, ky + 2.2, 4.2)],
           LEAD, (0, 0, 1))
    top = dome(g, kx, ky, 4.35, 1.9, LEAD, 0.95, 10, 3)
    finial(g, kx, ky, top - 0.05, 1.1)
    for nx, ny in ((0, 1), (1, 0), (-1, 0)):
        F = frame_of(kx, ky, nx, ny, 2.2)
        window(g, F, 0.0, 1.7, 1.0, 3.4, frame=0.18, glass="metal", fsw="white", gshade=1.0)
        lm_lib.lm_quad(g, [F.p(-0.85, 1.0, 0.1), F.p(0.85, 1.0, 0.1), F.p(0.85, 2.9, 0.1), F.p(-0.85, 2.9, 0.1)],
                       SLOT, RECTS["railing"], 1.2)
    # trees, poplars, lamps, benches, planters, people
    for x, y, h, r in ((-24.0, -2.0, 9.5, 3.4), (-23.0, -15.0, 10.0, 3.6), (23.5, -14.0, 9.0, 3.3),
                       (24.0, 2.0, 9.5, 3.4), (-6.0, -18.0, 8.5, 3.2), (7.0, -18.0, 8.8, 3.3)):
        tree(g, x, y, h, r)
    for x, y, h in ((-24.5, 7.0, 8.5), (24.5, 8.0, 8.0), (-15.5, -17.5, 9.0), (15.5, -17.5, 8.5)):
        cypress(g, x, y, h, 0.68)
    for x, y in ((-5.0, 20.5), (5.0, 20.5), (-16.5, 19.5), (16.5, 19.5), (-24.0, -9.0), (24.0, -8.0)):
        lamp(g, x, y)
    for x, y, rot in ((-16.0, 17.2, 0.0), (-9.0, 17.2, 0.0), (9.0, 17.2, math.pi), (16.0, 17.2, math.pi),
                      (-21.0, 2.0, math.pi / 2), (21.0, -3.0, -math.pi / 2)):
        bench(g, x, y, rot)
    for x in (-14.0, -9.0, 9.0, 14.0):
        planter(g, x, 21.4, 0.0, 3.0)
    crowd(g, [(-1.2, 19.6, 1.2), (0.6, 20.3, 3.6), (-24.6, 15.8, 0.4), (-20.6, 18.9, 3.9), (8.0, 19.0, 4.4),
              (-9.6, 17.6, 1.57), (16.6, 17.5, -1.57), (22.0, 0.5, 2.7)])


def nus_cols(cl, P):
    cl.box(P, 0, 0, NH + 0.35, NH + 0.35, 14.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cl.poly(P, [p[:2] for p in octagon(sx * NH, sy * NH, 2.0, 0)], 18.0)
        cl.box(P, sx * (NH + 1.8), 0.9, 1.8, 7.7, 7.6)
        cl.box(P, sx * 15.6, 11.7, 3.0, 3.5, 10.0)
        x, y = NUS_MIN[0 if sx < 0 else 1]
        cl.box(P, x, y, 1.55, 1.55, 12.0)
    cl.box(P, 0, -10.8, 5.0, 1.8, 11.0)
    cl.box(P, 0, 12.5, 12.6, 3.6, 10.8)
    cl.box(P, 0, 17.45, 4.8, 1.45, 6.0)
    # precinct fence (local), gate piers, gate, pylons, şadırvan, kiosk, trees, lamps
    X0, X1, Y0, Y1 = -27.0, 27.0, -21.0, 22.6
    cl.box(P, 0, Y0, 27.25, 0.3, 2.6, follow=True)
    cl.box(P, X1, (Y0 + Y1) / 2, 0.3, (Y1 - Y0) / 2 + 0.25, 2.6, follow=True)
    cl.box(P, X0, (Y0 + Y1) / 2, 0.3, (Y1 - Y0) / 2 + 0.25, 2.6, follow=True)
    for sx in (-1, 1):
        cl.box(P, sx * (3.2 + 0.5 + (27.0 - 3.7) / 2), Y1, (27.0 - 3.7) / 2 + 0.6, 0.47, 2.6, follow=True)
    cl.box(P, 0, Y1, 3.7, 0.5, 3.9, follow=True)
    cl.poly(P, [p[:2] for p in octagon(*NUS_SAD, 3.4, 0, 0.0)], 1.5)
    cl.box(P, *NUS_KIOSK, 2.3, 2.3, 4.3)


def nus_far(g, P):
    H = NH - 0.08
    g.box(-H, H, -H, H, -0.5, 13.42, "stone_light", skip=("bottom",))
    R = 7.55
    ring = lambda r, z: [(r * math.cos(TAU * i / 8), r * math.sin(TAU * i / 8), z) for i in range(8)]
    g.prism(ring(R, 13.4), ring(R, 23.85), "stone_light", caps=False)
    prev = ring(R, NUS_DOME_Z)
    for j in (1, 2, 3):
        ph = (math.pi / 2) * j / 3
        cur = ring(max(0.01, (R - 0.05) * math.cos(ph)), NUS_DOME_Z + (7.7 * 0.8 - 0.1) * math.sin(ph))
        for i in range(8):
            k = (i + 1) % 8
            pts = [prev[i], prev[k], cur[0]] if j == 3 else [prev[i], prev[k], cur[k], cur[i]]
            fc = [sum(p[q] for p in pts) / len(pts) for q in range(3)]
            g.face(pts, LEAD, (fc[0], fc[1], fc[2] - NUS_DOME_Z + 0.01))
        prev = cur
    g.prism(ring(R, 23.85), ring(R, NUS_DOME_Z), "stone_light", caps=False)
    g.box(-12.52, 12.52, NH, 15.92, -0.5, 10.72, "stone_light", skip=("bottom",))
    for sx in (-1, 1):
        xa, xb = (12.68, 18.52) if sx > 0 else (-18.52, -12.68)
        g.box(xa, xb, 8.28, 15.12, -0.5, 9.92, "stone_light", skip=("bottom",))
        g.box(sx * NH, sx * (NH + 3.52), -6.72, 8.52, -0.5, 7.52, "stone_light", skip=("bottom",))
    g.box(-4.92, 4.92, -12.52, -NH, -0.5, 11.12, "stone_light", skip=("bottom",))
    for x, y in NUS_MIN:
        r0, r1 = 0.9, 0.62
        sq = lambda r, z: [(x + r * math.cos(TAU * i / 4), y + r * math.sin(TAU * i / 4), z) for i in range(4)]
        g.prism(sq(r0, 11.0), sq(r1, 37.5), "stone_light", caps=False)
        g.prism(sq(r1, 37.5), [(x, y, 42.2)] * 4, LEAD, caps=False)


# ================================================================ TOPHANE SAAT KULESİ
def saat(g):
    """1848 clock tower: stepped plinth, four tapering storeys (clustered corner columns, arched openings, scroll
    volutes), clock faces framed by scrolls and urns, a small lead dome, the tall flagpole with the Turkish flag;
    stone cannonballs at the foot."""
    bx(g, -2.9, 2.9, -2.9, 2.9, -0.6, 0.2, "stone")
    bx(g, -2.55, 2.55, -2.55, 2.55, 0.2, 0.55, "stone_light")
    # storey 1
    bx(g, -1.7, 1.7, -1.7, 1.7, 0.55, 5.0, "stone_light", 0.92, skip=("bottom", "top"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for x, y in ((sx * 1.95, sy * 1.95), (sx * 1.4, sy * 1.95), (sx * 1.95, sy * 1.4)):
                g.cyl(x, y, 0.55, 4.6, 0.19, 8, "white", caps=False, smooth_=True)
                g.cyl(x, y, 4.6, 4.95, 0.27, 4, "trim", caps=True, smooth_=False, rot=math.pi / 4)
    bx(g, -2.35, 2.35, -2.35, 2.35, 4.95, 5.6, "trim")
    bx(g, -2.5, 2.5, -2.5, 2.5, 5.6, 5.85, "stone_light")
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.cyl(sx * 2.25, sy * 2.25, 5.85, 6.1, 0.2, 6, "stone_light", caps=True, smooth_=False)
            g.sphere((sx * 2.25, sy * 2.25, 6.4), 0.27, 7, 4, "white")
            cone(g, sx * 2.25, sy * 2.25, 6.6, 7.0, 0.12, 5, "white")
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        F = frame_of(0, 0, nx, ny, 1.7)
        if nx == -1:
            window(g, F, 0.0, 1.3, 0.55, 3.9, frame=0.2, glass="wood_mid", fsw="white", gshade=0.9)
            atlas(g, F, "tugra", 0.0, 4.05, 0.75, 0.75, o=0.06)
        else:
            window(g, F, 0.0, 1.1, 1.3, 3.9, frame=0.18, glass="shutter_wood", fsw="white", gshade=0.9)
    # storey 2
    bx(g, -1.5, 1.5, -1.5, 1.5, 5.85, 9.0, "stone_light", 0.92, skip=("bottom", "top"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            bx(g, sx * 1.5 - 0.22, sx * 1.5 + 0.22, sy * 1.5 - 0.22, sy * 1.5 + 0.22, 5.85, 9.0, "white")
    bx(g, -1.85, 1.85, -1.85, 1.85, 9.0, 9.45, "trim")
    # storey 3 with scroll volutes
    bx(g, -1.3, 1.3, -1.3, 1.3, 9.45, 12.0, "stone_light", 0.92, skip=("bottom", "top"))
    bx(g, -1.6, 1.6, -1.6, 1.6, 12.0, 12.35, "trim")
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        F = frame_of(0, 0, nx, ny, 1.5)
        window(g, F, 0.0, 0.9, 6.5, 8.4, frame=0.14, glass="shutter_wood", fsw="white")
        F3 = frame_of(0, 0, nx, ny, 1.3)
        window(g, F3, 0.0, 0.8, 9.9, 11.5, frame=0.13, glass="glass", fsw="white")
        for s in (-1, 1):
            a = s * 1.0
            Fv = Fr(F3.p(a, 0, 0), tuple(F3.n))
            aprism(g, Fv, [(0.0, 9.45), (0.6, 9.45), (0.6, 9.95), (0.22, 10.6), (0.12, 11.7), (0.0, 11.7)],
                   -0.11, 0.11, "white")
    # clock storey: faces, scroll ears, urns, segmental pediments
    bx(g, -1.15, 1.15, -1.15, 1.15, 12.35, 14.5, "stone_light", 0.92, skip=("bottom", "top"))
    bx(g, -1.35, 1.35, -1.35, 1.35, 14.5, 14.8, "trim")
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        F = frame_of(0, 0, nx, ny, 1.15)
        atlas(g, F, "clock", 0.0, 12.65, 1.55, 1.55, o=0.05)
        for s in (-1, 1):
            aprism(g, F, [(s * 0.92, 12.35), (s * 1.42, 12.35), (s * 1.42, 12.75), (s * 0.92, 14.3)], 0.0, 0.32,
                   "white")
        aprism(g, F, [(1.1 * math.cos(t), 14.8 + 0.48 * math.sin(t)) for t in [math.pi * i / 6 for i in range(7)]],
               0.0, 0.22, "trim")
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.sphere((sx * 1.2, sy * 1.2, 15.05), 0.2, 6, 4, "white")
            cone(g, sx * 1.2, sy * 1.2, 15.2, 15.55, 0.09, 5, "white")
    g.cyl(0, 0, 14.8, 15.3, 0.95, 8, "stone_light", caps=False, smooth_=False, rot=math.pi / 8)
    top = dome(g, 0, 0, 15.3, 0.95, LEAD, 1.0, 10, 3)
    # flagpole and flag (waving in two panels)
    pole = 27.5
    g.cyl(0, 0, top - 0.1, pole, 0.08, 6, "metal_light", r1=0.05, caps=False, smooth_=False)
    g.sphere((0, 0, pole + 0.12), 0.13, 6, 4, GOLD)
    cone(g, 0, 0, pole + 0.2, pole + 0.75, 0.08, 4, GOLD)
    fw, fh = 4.8, 3.2
    x, y, w, h = RECTS["flag"]
    zt = pole - 0.15
    pts = [(0.0, 0.0), (fw * 0.5, 0.35), (fw, 0.1)]
    for i in range(2):
        (a0, d0), (a1, d1) = pts[i], pts[i + 1]
        rect = (x + w * i / 2, y, w / 2, h)
        lm_lib.lm_quad(g, [(0.08 + a0, d0, zt - fh), (0.08 + a1, d1, zt - fh), (0.08 + a1, d1, zt), (0.08 + a0, d0, zt)],
                       SLOT, rect, 1.0, True)
    # cannonballs and a low chain rail on bollards
    for cx, cy, r in ((-3.3, -1.2, 0.42), (-3.4, 1.1, 0.36), (-3.0, 2.6, 0.3), (2.2, -3.3, 0.4), (3.3, 2.4, 0.34)):
        g.sphere((cx, cy, r - 0.05), r, 8, 5, "concrete")
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.cyl(sx * 3.9, sy * 3.9, -0.2, 0.7, 0.12, 6, "metal", caps=True, smooth_=False)
    for (ax, ay), (bx_, by) in (((-3.9, -3.9), (3.9, -3.9)), ((3.9, -3.9), (3.9, 3.9)), ((3.9, 3.9), (-3.9, 3.9)),
                                ((-3.9, 3.9), (-3.9, -3.9))):
        g.beam((ax, ay, 0.55), (bx_, by, 0.55), 0.05, 0.05, "metal")


def saat_cols(cl, P):
    cl.box(P, 0, 0, 2.9, 2.9, 0.55)
    cl.box(P, 0, 0, 2.2, 2.2, 12.0)


# ================================================================ TOPHANE ÇEŞMESİ
def cesme(g):
    """1732 square marble fountain: chamfered lower corners with hanging muqarnas, central niche with trough and
    tap on every face, relief panels (vases, fruit trees), the green-and-gold inscription band, the arcaded fruit-bowl
    frieze, the very wide cantilevered eave with painted lattice soffit and upturned corners, the lead dome."""
    B, C = 3.5, 0.95
    bx(g, -4.2, 4.2, -4.2, 4.2, -0.6, 0.22, "stone_light")
    bx(g, -3.85, 3.85, -3.85, 3.85, 0.22, 0.45, "white")
    ring = [(B - C, -B), (B, -B + C), (B, B - C), (B - C, B), (-B + C, B), (-B, B - C), (-B, -B + C), (-B + C, -B)]
    g.prism([(x, y, 0.45) for x, y in ring], [(x, y, 3.55) for x, y in ring], "white", caps=False)
    bx(g, -B, B, -B, B, 3.55, 5.45, "white", skip=())
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * (B - C / 3), sy * (B - C / 3)
            g.cyl(cx, cy, 2.8, 3.56, 0.02, 4, "stone_light", r1=0.5, caps=True, smooth_=False, rot=math.pi / 4)
            # chamfer face relief (fruit tree in a pot)
            t = math.atan2(sy, sx)
            nx, ny = math.cos(t), math.sin(t)
            F = Fr((sx * (B - C / 2), sy * (B - C / 2), 0), (-ny, nx, 0.0))
            atlas(g, F, "relief_tree", 0.0, 0.85, 1.05, 2.42, o=0.02)
    for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        F = frame_of(0, 0, nx, ny, B)
        # central niche with trough and tap
        window(g, F, 0.0, 1.55, 0.45, 3.0, frame=0.2, glass="stone", fsw="stone_light", pointed=True, gshade=0.82)
        window(g, F, 0.0, 1.05, 1.5, 2.75, frame=0.0, glass="stone_light", pointed=True, gshade=0.95, o=0.02)
        g.box(*_fb(F, -0.85, 0.85, 0.0, 0.55), 0.45, 0.95, "white")
        g.beam(F.p(0.0, 1.35, 0.0), F.p(0.0, 1.35, 0.28), 0.07, 0.07, "metal_light")
        # side relief panels (flower vases) and small niches
        for s in (-1, 1):
            atlas(g, F, "relief_vase", s * 1.42, 1.0, 0.8, 1.84, o=0.03)
            window(g, F, s * 2.25, 0.42, 1.3, 2.6, frame=0.08, glass="stone", fsw="stone_light", pointed=True,
                   gshade=0.85, o=0.0)
        # inscription band + arcaded frieze
        atlas(g, F, "ces_inscription", 0.0, 3.68, 7.0, 0.78, o=0.03)
        atlas(g, F, "ces_arcade", 0.0, 4.5, 7.0, 0.78, o=0.03)
    band(g, B, B, 5.3, 5.45, 0.08, "trim")
    # eave: lead top rising to the drum, teal fascia with upturned corners, painted lattice soffit
    E, ze, zt = 6.4, 5.78, 6.3
    lift = 0.32
    edge = []
    inner = []
    for (sx, sy) in ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)):
        corner = sx != 0 and sy != 0
        edge.append((sx * E, sy * E, ze + (lift if corner else 0.0)))
        inner.append((sx * 2.3, sy * 2.3, zt))
    for i in range(8):
        k = (i + 1) % 8
        q = [edge[i], edge[k], inner[k], inner[i]]
        g.face(q, LEAD, (0, 0, 1))
        a, b = Vector(edge[i]), Vector(edge[k])
        out = Vector(((a.x + b.x) / 2, (a.y + b.y) / 2, 0)).normalized()
        g.face([tuple(a - Vector((0, 0, 0.34))), tuple(b - Vector((0, 0, 0.34))), tuple(b), tuple(a)], "teal_dark",
               tuple(out))
        g.face([tuple(a - Vector((0, 0, 0.36))), tuple(b - Vector((0, 0, 0.36))), tuple(b - Vector((0, 0, 0.31))),
                tuple(a - Vector((0, 0, 0.31)))], GOLD, tuple(out), shade=0.9)
    g.face(inner, LEAD, (0, 0, 1))
    n = 8
    step = 2 * E / n

    def sz(x, y):
        wx = max(0.0, abs(x) - B) / (E - B)
        wy = max(0.0, abs(y) - B) / (E - B)
        return ze - 0.34 + lift * wx * wy
    for i in range(n):
        for j in range(n):
            x0, y0 = -E + i * step, -E + j * step
            x1, y1 = x0 + step, y0 + step
            if max(abs(x0), abs(x1)) <= B + 1e-6 and max(abs(y0), abs(y1)) <= B + 1e-6:
                continue
            pts = [(x0, y0, sz(x0, y0)), (x0, y1, sz(x0, y1)), (x1, y1, sz(x1, y1)), (x1, y0, sz(x1, y0))]
            lm_lib.lm_quad(g, pts, SLOT, RECTS["soffit"], 0.62)
    # drum, dome, alem
    g.prism(octagon(0, 0, 2.15, 6.0), octagon(0, 0, 2.15, 6.85), "white", caps=False)
    g.prism(octagon(0, 0, 2.3, 6.85), octagon(0, 0, 2.3, 7.0), "trim", caps=False)
    top = dome(g, 0, 0, 7.0, 2.1, LEAD, 0.95, 14, 4)
    alem(g, 0, 0, top - 0.1, 0.9, (1.0, 0.0))


def _fb(F, a0, a1, o0, o1):
    """World-axis box bounds for an F-aligned box (frames here are axis-aligned)."""
    p = [F.p(a, 0, o) for a in (a0, a1) for o in (o0, o1)]
    xs, ys = [q[0] for q in p], [q[1] for q in p]
    return (min(xs), max(xs), min(ys), max(ys))


def cesme_cols(cl, P):
    cl.box(P, 0, 0, 4.2, 4.2, 0.45)
    B, C = 3.5, 0.95
    ring = [(B - C, -B), (B, -B + C), (B, B - C), (B - C, B), (-B + C, B), (-B, B - C), (-B, -B + C), (-B + C, -B)]
    cl.poly(P, ring, 5.4)


def meydan(g):
    """Tophane square dressing around the fountain (local to the fountain frame): lamps, benches, people, a few
    bollards; keeps the crowd anchor's idle points free."""
    for x, y in ((-8.5, -8.5), (8.5, -8.5), (-8.5, 7.0), (9.0, 6.5)):
        lamp(g, x, y, 4.2)
    for x, y, rot in ((-9.5, -1.0, math.pi / 2), (10.0, -1.5, -math.pi / 2), (0.0, -11.5, 0.0)):
        bench(g, x, y, rot)
    crowd(g, [(-5.0, 2.0, 0.2), (-5.6, 2.8, 3.5), (5.4, -2.6, 2.4), (-4.5, -7.2, 1.3), (6.5, -6.4, 3.9)])


# ================================================================ KILIÇ ALİ PAŞA
KX0, KX1, KY0, KY1 = -12.5, 3.5, -10.4, 2.1      # hall
KCX, KCY = (KX0 + KX1) / 2, (KY0 + KY1) / 2
KAP_MIN = (KX0 - 1.3, 0.6)
KAP_APSE = -11.6
KW = 11.0            # hall wall top
KR = 5.4             # dome radius
KAP_DOME_Z = 15.6    # dome springing
KPY1 = 4.2           # inner portico front
KOY1 = 6.0           # outer porch column line


def kap_mosque(g):
    """Sinan's small Hagia Sophia: central dome on a windowed drum, semidomes on the qibla axis, side tympana with
    window grids, weight turrets with cupolas, the five-domed inner portico, the big hipped lead roof of the outer
    porch on slender columns, one minaret with one şerefe; grey stone and lead."""
    W, T = "concrete", "stone_light"
    bx(g, KX0 - 0.3, KX1 + 0.3, KY0 - 0.3, KY1 + 0.3, -0.6, 0.45, "stone")
    bx(g, KX0, KX1, KY0, KY1, 0.45, KW, W, skip=("bottom", "top"))
    band(g, (KX1 - KX0) / 2, (KY1 - KY0) / 2, KW - 0.4, KW + 0.05, 0.25, T, KCX, KCY)
    g.face([(KX0, KY0, KW), (KX1, KY0, KW), (KX1, KY1, KW), (KX0, KY1, KW)], LEAD, (0, 0, 1))
    hw, hd = (KX1 - KX0) / 2, (KY1 - KY0) / 2
    for nx, ny in ((1, 0), (-1, 0), (0, -1)):
        F = frame_of(KCX, KCY, nx, ny, hw if nx else hd)
        span = hd if nx else hw
        n = int((2 * span - 2.2) / 2.6) + 1
        for i in range(n):
            a = (i - (n - 1) / 2) * 2.6
            window(g, F, a, 1.1, 1.6, 3.6, frame=0.16, fsw=T, rect=True, gshade=0.7)
            window(g, F, a, 1.0, 5.0, 7.8, frame=0.14, fsw=T, pointed=True, gshade=0.7)
    # side tympana (±x) with a grid of windows
    for sx in (-1, 1):
        F = frame_of(KCX, KCY, sx, 0, hw)
        tympanum(g, F, 5.3, KW, 2.4, seg=10, wall=W, band_sw=T, crest=False, bw=0.55, ob=0.3, wshade=1.0)
        for z0, z1, xs in ((KW + 0.6, KW + 2.1, (-3.4, -1.7, 0.0, 1.7, 3.4)), (KW + 2.7, KW + 4.1, (-1.7, 0.0, 1.7))):
            for a in xs:
                window(g, F, a, 0.9, z0, z1, frame=0.1, fsw=T, gshade=0.65)
    # weight turrets with cupolas at the dome's four corners
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = KCX + sx * 6.4, KCY + sy * 5.15
            bx(g, cx - 1.05, cx + 1.05, cy - 1.05, cy + 1.05, KW, KW + 3.6, W)
            band(g, 1.05, 1.05, KW + 3.3, KW + 3.6, 0.15, T, cx, cy)
            top = dome(g, cx, cy, KW + 3.6, 1.05, LEAD, 1.0, 8, 3)
            finial(g, cx, cy, top - 0.05, 0.7)
    # semidomes on the qibla axis, leaning on the drum
    for sy in (1, -1):
        a0 = 0.0 if sy > 0 else math.pi
        yc = KCY + sy * (hd - 3.9)
        dome(g, KCX, yc, KW, 3.85, LEAD, 0.95, 12, 4, a0=a0, a1=a0 + math.pi)
    # drum (square base, round drum with 20 windows) + dome + alem
    g.prism(octagon(KCX, KCY, KR * 1.06, KW, 0.0), octagon(KCX, KCY, KR * 1.06, KW + 2.2, 0.0), W, caps=False)
    g.prism(octagon(KCX, KCY, KR * 1.09, KW + 2.2, 0.0), octagon(KCX, KCY, KR * 1.09, KW + 2.5, 0.0), T, caps=True)
    g.cyl(KCX, KCY, KW + 2.4, KAP_DOME_Z, KR, 20, W, caps=False, smooth_=True)
    for i in range(20):
        tb = TAU * i / 20
        u = (math.cos(tb), math.sin(tb))
        rbox(g, (KCX + u[0] * (KR + 0.18), KCY + u[1] * (KR + 0.18)), u, 0.3, 0.22, KW + 2.5, KAP_DOME_Z, T)
    for i in range(20):
        t = TAU * (i + 0.5) / 20
        nx, ny = math.cos(t), math.sin(t)
        F = Fr((KCX + nx * KR * math.cos(math.pi / 20), KCY + ny * KR * math.cos(math.pi / 20), 0), (-ny, nx, 0.0))
        window(g, F, 0.0, 0.75, KW + 2.9, KAP_DOME_Z - 0.35, frame=0.0, gshade=0.6)
    g.cyl(KCX, KCY, KAP_DOME_Z - 0.2, KAP_DOME_Z + 0.1, KR + 0.25, 20, T, caps=True, smooth_=False)
    top = dome(g, KCX, KCY, KAP_DOME_Z + 0.1, KR, LEAD, 0.85, 20, 6)
    alem(g, KCX, KCY, top - 0.1, 1.3, (0.0, 1.0))
    # projecting mihrab apse
    bx(g, KCX - 3.5, KCX + 3.5, KAP_APSE, KY0, -0.6, 8.0, W, skip=("bottom", "top", "back"))
    band(g, 3.5, (KY0 - KAP_APSE) / 2, 7.6, 8.0, 0.2, T, KCX, (KY0 + KAP_APSE) / 2)
    hip_roof(g, KCX - 3.5, KCX + 3.5, KAP_APSE, KY0, 8.0, 1.1, 0.25, soffit=None)
    F = frame_of(KCX, KAP_APSE, 0, -1)
    for a in (-1.6, 1.6):
        window(g, F, a, 0.95, 4.6, 6.8, frame=0.12, fsw=T, pointed=True, gshade=0.7)
    # inner portico: five domes on pointed arches, the door with its kitabe
    py0, py1 = KY1, KPY1
    bx(g, KX0, KX1, py0, py1, -0.6, 0.45, "stone")
    bx(g, KX0, KX1, py0, py1, 5.6, 7.0, W, skip=("bottom",))
    for i in range(6):
        x = KX0 + 0.3 + i * (KX1 - KX0 - 0.6) / 5
        g.cyl(x, py1 - 0.35, 0.45, 5.6, 0.3, 8, "white", caps=False, smooth_=True)
    F = frame_of(KCX, py1, 0, 1)
    for i in range(5):
        a = -(KX1 - KX0) / 2 + 0.3 + (i + 0.5) * (KX1 - KX0 - 0.6) / 5
        g.face(arch_poly(F, a - 1.3, a + 1.3, 4.0, 5.6, 0.02, 4, True), "stone_light", tuple(F.n), shade=0.95)
        xc = KCX - a
        g.cyl(xc, (py0 + py1) / 2, 7.0, 7.45, 1.1, 10, T, caps=False, smooth_=False)
        top = dome(g, xc, (py0 + py1) / 2, 7.45, 1.1, LEAD, 0.95, 10, 3)
        finial(g, xc, (py0 + py1) / 2, top - 0.05, 0.6)
    Fd = frame_of(KCX, KY1, 0, 1)
    window(g, Fd, 0.0, 1.8, 0.45, 3.9, frame=0.3, glass="wood_dark", fsw="white", pointed=True, gshade=1.0)
    atlas(g, Fd, "kitabe", 0.0, 4.2, 2.6, 0.48, o=0.05)
    for a in (-4.5, 4.5):
        window(g, Fd, a, 1.1, 1.4, 3.4, frame=0.16, fsw=T, rect=True, gshade=0.7)
    # outer porch: hipped lead roof on slender columns (son cemaat yeri)
    oy0, oy1 = py1, KOY1
    bx(g, KX0 - 1.0, KX1 + 1.0, oy0, oy1 + 0.3, -0.6, 0.38, "stone")
    for i in range(8):
        x = KX0 - 0.6 + i * (KX1 - KX0 + 1.2) / 7
        g.cyl(x, oy1, 0.38, 4.35, 0.17, 8, "white", caps=False, smooth_=True)
    for x in (KX0 - 0.6, KX1 + 0.6):
        g.cyl(x, oy0 + 1.1, 0.38, 4.35, 0.17, 8, "white", caps=False, smooth_=True)
    X0, X1, Y0, Y1, over = KX0 - 1.0, KX1 + 1.0, oy0 - 2.0, oy1 + 0.15, 0.3
    zb, zr = 4.35, 6.9
    Yr = Y0 + 1.0
    ridge0, ridge1 = (X0 + 3.4, Yr, zr), (X1 - 3.4, Yr, zr)
    eave = [(X0 - over, Y1 + over, zb), (X1 + over, Y1 + over, zb), (X1 + over, Y0, zb + 1.5), (X0 - over, Y0, zb + 1.5)]
    g.face([eave[0], eave[1], ridge1, ridge0], LEAD, (0, 1, 1))
    g.face([eave[1], eave[2], ridge1], LEAD, (1, 0, 1))
    g.face([eave[3], eave[0], ridge0], LEAD, (-1, 0, 1))
    g.face([eave[2], eave[3], ridge0, ridge1], LEAD, (0, -1, 1))
    g.face([eave[0], eave[1], (X1 + over, Y0 + 2.0, zb + 0.95), (X0 - over, Y0 + 2.0, zb + 0.95)], "wood_dark",
           (0, 0, -1), shade=0.7)
    for a, b in ((eave[0], eave[1]), (eave[1], eave[2]), (eave[3], eave[0])):
        A, Bv = Vector(a), Vector(b)
        out = Vector(((A.x + Bv.x) / 2 - KCX, (A.y + Bv.y) / 2 - 3.0, 0)).normalized()
        g.face([tuple(A - Vector((0, 0, 0.28))), tuple(Bv - Vector((0, 0, 0.28))), tuple(Bv), tuple(A)], T, tuple(out))
    # minaret (one şerefe) at the front corner
    return minaret(g, KAP_MIN[0], KAP_MIN[1], 11.0, 30.5, 1.0, (25.5,), 4.9, ped=1.5, sw=T)


# The block's city ground carries a generic courtyard wall (outward faces only, ~1.9 m) on this polyline (local,
# measured from city_courtyards): the precinct wall stands on it, its street face 6 cm outside, so it hides it.
KAP_BAND = [(-29.58, -13.73), (-31.15, 7.11), (30.0, 7.11), (25.56, -7.72), (24.9, -9.5), (20.44, -10.04),
            (-29.58, -13.73)]
KAP_GATE_X = 7.2
KAP_GATE_RUN = 1
KAP_TURBE = (21.0, 1.4)
KAP_SADIRVAN = (12.4, 0.2)
KWALL_T = 0.32


def kap_runs():
    """Wall runs: (start, end, along, outward normal), centre lines 0.26 m inside the band."""
    out = []
    for i in range(len(KAP_BAND) - 1):
        p0, p1 = Vector((*KAP_BAND[i], 0)), Vector((*KAP_BAND[i + 1], 0))
        u = (p1 - p0).normalized()
        nrm = Vector((-u.y, u.x, 0))
        out.append((p0 - nrm * 0.26, p1 - nrm * 0.26, u, nrm))
    return out


def kap_segments():
    """(centre, along, half length, run index) of every wall piece; the front run leaves the gate open."""
    out = []
    for i, (a, b, u, nrm) in enumerate(kap_runs()):
        L = (b - a).length
        segs = [(-0.3, L + 0.3)]
        if i == KAP_GATE_RUN:
            ga = KAP_GATE_X - a.x
            segs = [(-0.3, ga - 2.1), (ga + 2.1, L + 0.3)]
        for s0, s1 in segs:
            out.append((a + u * ((s0 + s1) / 2), u, (s1 - s0) / 2, i))
    return out


def kap_court(g):
    """Precinct wall with grilled windows on its street faces, the domed gate with its kitabe and the brass name
    plaque, the şadırvan, the octagonal türbe with its hazire, plane trees, cypresses, lamps, benches, people."""
    gate_half = 2.1
    runs = kap_runs()
    for c, u, hl, i in kap_segments():
        nrm = runs[i][3]
        rbox(g, (c.x, c.y), (u.x, u.y), hl, KWALL_T, -0.6, 2.4, "concrete")
        rbox(g, (c.x, c.y), (u.x, u.y), hl + 0.05, 0.42, 2.4, 2.62, "stone_light")
        F = Fr(tuple(c + nrm * KWALL_T), tuple(-u))
        k = int((2 * hl - 1.6) / 3.4)
        for j in range(k):
            aa = -(k - 1) * 1.7 + j * 3.4
            window(g, F, aa, 0.9, 0.9, 1.95, frame=0.14, glass="metal", fsw="stone_light", rect=True, gshade=1.0)
            lm_lib.lm_quad(g, [F.p(aa - 0.45, 0.9, 0.09), F.p(aa + 0.45, 0.9, 0.09), F.p(aa + 0.45, 1.95, 0.09),
                               F.p(aa - 0.45, 1.95, 0.09)], SLOT, RECTS["railing"], 0.32)
    # domed gate (projecting inward), pointed arch, kitabe, brass plaque on the street face
    gx, gy = KAP_GATE_X, runs[KAP_GATE_RUN][0].y
    bx(g, gx - gate_half, gx + gate_half, gy - 2.0, gy + 0.42, -0.6, 5.0, "concrete", skip=("bottom", "top"))
    band(g, gate_half, 1.21, 4.7, 5.05, 0.18, "stone_light", gx, gy - 0.79)
    g.face([(gx - gate_half, gy - 2.0, 5.0), (gx + gate_half, gy - 2.0, 5.0), (gx + gate_half, gy + 0.42, 5.0),
            (gx - gate_half, gy + 0.42, 5.0)], LEAD, (0, 0, 1))
    g.prism(octagon(gx, gy - 0.79, 1.35, 5.0), octagon(gx, gy - 0.79, 1.35, 5.6), "concrete", caps=False)
    top = dome(g, gx, gy - 0.79, 5.6, 1.35, LEAD, 1.0, 10, 3)
    finial(g, gx, gy - 0.79, top - 0.05, 0.8)
    for sy, o in ((1, 0.42), (-1, 2.0)):
        F = frame_of(gx, gy, 0, sy, o)
        window(g, F, 0.0, 1.9, 0.0, 3.6, frame=0.35, glass="metal", fsw="stone_light", pointed=True, gshade=1.0)
        g.face(arch_poly(F, -1.6, 1.6, 0.0, 4.15, 0.015, 5, True), "stone", tuple(F.n), shade=0.9)
        if sy > 0:
            atlas(g, F, "kitabe", 0.0, 4.0, 2.4, 0.44, o=0.06)
            atlas(g, frame_of(gx, gy, 0, 1, KWALL_T), "plaque_kap", 3.3, 1.7, 1.6, 0.58, o=0.03)
    # şadırvan: eight columns, wide lead eave, small dome
    sx_, sy_ = KAP_SADIRVAN
    g.cyl(sx_, sy_, -0.4, 0.2, 3.3, 12, "stone_light", caps=True, smooth_=False)
    g.prism(octagon(sx_, sy_, 1.2, 0.2), octagon(sx_, sy_, 1.2, 1.3), "white", caps=True)
    for i in range(8):
        t = TAU * i / 8 + math.pi / 8
        g.cyl(sx_ + 2.5 * math.cos(t), sy_ + 2.5 * math.sin(t), 0.2, 3.1, 0.15, 6, "white", caps=False, smooth_=False)
    g.cyl(sx_, sy_, 3.1, 3.3, 3.5, 12, "stone_light", caps=False, smooth_=False)
    g.face([(sx_ + 3.5 * math.cos(TAU * i / 12), sy_ + 3.5 * math.sin(TAU * i / 12), 3.1) for i in range(12)],
           "wood_dark", (0, 0, -1), shade=0.7)
    g.cyl(sx_, sy_, 3.3, 4.0, 3.5, 12, LEAD, r1=1.7, caps=False, smooth_=True)
    g.cyl(sx_, sy_, 4.0, 4.4, 1.7, 12, "stone_light", caps=False, smooth_=False)
    top = dome(g, sx_, sy_, 4.4, 1.7, LEAD, 1.05, 12, 4)
    finial(g, sx_, sy_, top - 0.05, 0.9)
    # türbe: octagonal, two window rows, drum and dome
    tx, ty = KAP_TURBE
    r = 3.5
    g.prism(octagon(tx, ty, r + 0.25, -0.6), octagon(tx, ty, r + 0.25, 0.4), "stone", caps=True)
    g.prism(octagon(tx, ty, r, 0.4), octagon(tx, ty, r, 6.3), "concrete", caps=False)
    g.prism(octagon(tx, ty, r + 0.2, 6.0), octagon(tx, ty, r + 0.2, 6.45), "stone_light", caps=True)
    for k in range(8):
        t = math.pi / 8 + TAU * (k + 0.5) / 8
        nx, ny = math.cos(t), math.sin(t)
        F = Fr((tx + nx * r * math.cos(math.pi / 8), ty + ny * r * math.cos(math.pi / 8), 0), (-ny, nx, 0.0))
        if k == 4:
            window(g, F, 0.0, 1.2, 0.4, 2.9, frame=0.2, glass="wood_dark", fsw="stone_light", pointed=True,
                   gshade=1.0)
        else:
            window(g, F, 0.0, 1.0, 1.2, 2.9, frame=0.16, glass="shutter_green", fsw="stone_light", rect=True,
                   gshade=0.95)
        window(g, F, 0.0, 0.8, 3.8, 5.4, frame=0.13, fsw="stone_light", pointed=True, gshade=0.7)
    g.prism(octagon(tx, ty, r * 0.86, 6.45), octagon(tx, ty, r * 0.86, 7.2), "concrete", caps=False)
    top = dome(g, tx, ty, 7.2, r * 0.86, LEAD, 0.95, 14, 4)
    finial(g, tx, ty, top - 0.05, 1.0)
    # hazire: turbaned gravestones, cypresses
    for i, (x, y) in enumerate(((24.0, -3.4), (24.9, -4.6), (23.0, -5.2), (25.6, -2.6), (21.6, -4.4), (22.6, -6.6))):
        u = (0.0, 1.0)
        rbox(g, (x, y), u, 0.07, 0.24, -0.2, 1.0 + 0.15 * (i % 3), "white")
        g.sphere((x, y, 1.18 + 0.15 * (i % 3)), 0.2, 6, 4, "white", sz=0.8)
    for x, y, h in ((24.4, -6.6, 8.0), (18.6, -6.8, 7.0), (25.6, 6.0, 7.5)):
        cypress(g, x, y, h, 0.62)
    # plane trees and the west strip
    for x, y, h, rr in ((7.8, -6.6, 11.0, 3.8), (14.8, -6.0, 10.5, 3.8), (-21.0, -4.0, 10.0, 3.8),
                        (-24.5, 4.0, 9.0, 3.4), (-20.0, -11.0, 9.0, 3.3)):
        tree(g, x, y, h, rr)
    for x, y in ((-16.5, 5.0), (16.4, 5.4), (5.6, 2.6)):
        lamp(g, x, y, 3.6)
    for x, y, rot in ((9.5, -3.4, 0.0), (15.5, 3.6, math.pi), (-25.0, -4.0, math.pi / 2)):
        bench(g, x, y, rot)
    crowd(g, [(10.2, 2.6, 4.0), (14.6, -1.8, 1.2), (10.4, 4.7, 4.7), (-3.0, 5.0, 1.6), (16.6, -2.6, 3.3),
              (-24.0, 0.5, 0.8)])


def kap_cols(cl, P):
    cl.box(P, KCX, KCY, (KX1 - KX0) / 2 + 0.3, (KY1 - KY0) / 2 + 0.3, KW)
    cl.box(P, KCX, (KY0 + KAP_APSE) / 2, 3.5, (KY0 - KAP_APSE) / 2, 8.0)
    cl.box(P, KCX, (KY1 + KPY1) / 2, (KX1 - KX0) / 2, (KPY1 - KY1) / 2, 7.0)
    cl.box(P, KCX, (KPY1 + KOY1 + 0.3) / 2, (KX1 - KX0) / 2 + 1.0, (KOY1 + 0.3 - KPY1) / 2, 4.4)
    cl.box(P, KAP_MIN[0], KAP_MIN[1], 1.5, 1.5, 10.0)
    for c, u, hl, i in kap_segments():
        cl.box(P, c.x, c.y, hl, 0.42, 2.7, rot=math.atan2(u.y, u.x), follow=True)
    gx, gy = KAP_GATE_X, kap_runs()[KAP_GATE_RUN][0].y
    cl.box(P, gx, gy - 0.79, 2.1, 1.21, 5.0, follow=True)
    cl.poly(P, [p[:2] for p in octagon(*KAP_SADIRVAN, 3.3, 0, 0.0)], 1.3)
    cl.poly(P, [p[:2] for p in octagon(*KAP_TURBE, 3.75, 0)], 6.4)


def kap_far(g):
    g.box(KX0 + 0.08, KX1 - 0.08, KY0 + 0.08, KY1 - 0.08, -0.5, KW - 0.08, "concrete", skip=("bottom",))
    R = KR - 0.12
    ring = lambda r, z: [(KCX + r * math.cos(TAU * i / 10), KCY + r * math.sin(TAU * i / 10), z) for i in range(10)]
    g.prism(ring(R, KW - 0.1), ring(R, KAP_DOME_Z + 0.05), "concrete", caps=False)
    prev = ring(R, KAP_DOME_Z + 0.1)
    for j in (1, 2, 3):
        ph = (math.pi / 2) * j / 3
        cur = ring(max(0.01, R * math.cos(ph)), KAP_DOME_Z + 0.1 + (KR * 0.85 - 0.1) * math.sin(ph))
        for i in range(10):
            k = (i + 1) % 10
            pts = [prev[i], prev[k], cur[0]] if j == 3 else [prev[i], prev[k], cur[k], cur[i]]
            fc = [sum(p[q] for p in pts) / len(pts) for q in range(3)]
            g.face(pts, LEAD, (fc[0] - KCX, fc[1] - KCY, fc[2] - KAP_DOME_Z))
        prev = cur
    x, y = KAP_MIN
    sq = lambda r, z: [(x + r * math.cos(TAU * i / 4), y + r * math.sin(TAU * i / 4), z) for i in range(4)]
    g.prism(sq(0.85, 10.6), sq(0.62, 30.4), "stone_light", caps=False)
    g.prism(sq(0.62, 30.4), [(x, y, 34.9)] * 4, LEAD, caps=False)


# ================================================================ assemble
def main():
    vis, col, far = lm_lib.new_scene()
    Pn = Place(NUS, NUS_YAW)
    Ps = Place(SAAT, NUS_YAW)
    Pc = Place(CES, CES_YAW)
    Pk = Place(KAP, KAP_YAW)

    out = {}

    def emit(name, build, P, follow=False, at=None, coll=vis, ao=True):
        loc = G(ao=ao)
        build(loc)
        w = G()
        put(w, loc, P, follow=follow, at=at)
        out[name] = w.tris()
        lm_lib.add_mesh(coll, name, lm_lib.to_mesh(w, name))

    def nus_body(g):
        g.zr = (-1.0, 36.0)
        nus_hall(g)
        nus_annexes(g)
        nus_kasr(g)
        nus_minarets(g)
    emit("lmx_nusretiye", nus_body, Pn)
    emit("lmx_nusretiye_court", nus_court, Pn, follow=True)

    def saat_b(g):
        g.zr = (-0.6, 16.0)
        saat(g)
    emit("lmx_tophane_saat", saat_b, Ps)

    def ces_b(g):
        g.zr = (-0.6, 9.0)
        cesme(g)
    emit("lmx_tophane_cesmesi", ces_b, Pc)
    emit("lmx_tophane_meydan", meydan, Pc, follow=True)

    def kap_b(g):
        g.zr = (-1.0, 24.0)
        kap_mosque(g)
    emit("lmx_kilic_ali_pasa", kap_b, Pk, at=(KCX, KCY))
    emit("lmx_kilic_ali_pasa_court", kap_court, Pk, follow=True)

    # collision
    for name, fn, P in (("nusretiye", nus_cols, Pn), ("tophane_saat", saat_cols, Ps),
                        ("tophane_cesmesi", cesme_cols, Pc), ("kilic_ali_pasa", kap_cols, Pk)):
        cl = Cols()
        fn(cl, P)
        lm_lib.add_mesh(col, f"COL_landmarks_{name}", cl.mesh(f"COL_landmarks_{name}"))

    # far silhouettes
    def far_n(g):
        nus_far(g, Pn)
    emit("far_nusretiye", far_n, Pn, coll=far, ao=False)
    emit("far_kilic_ali_pasa", kap_far, Pk, coll=far, ao=False, at=(KCX, KCY))

    # patch
    def poly_local(P, pts):
        return [list(map(lambda v: round(v, 2), P.w(*p))) for p in pts]

    def bbox_poly(x0, y0, x1, y1):
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    # old footprints (+1 m): Nusretiye + platform, Kılıç Ali Paşa + platform, the old fountain, the old clock tower
    OLD_POLYS = [bbox_poly(-689.7, -614.5, -646.5, -572.5), bbox_poly(-812.3, -641.9, -781.6, -611.0),
                 bbox_poly(-756.5, -608.5, -739.5, -591.5), bbox_poly(-705.5, -617.0, -695.0, -606.5)]
    patch = {
        "replace": ["lm_nusretiye", "lm_nusretiye_platform", "lm_kilic_ali_pasa", "lm_kilic_ali_pasa_platform",
                    "lm_tophane"],
        "col_clear": OLD_POLYS,
        "bld_clear": [bbox_poly(-763.4, -596.6, -761.8, -595.0)],
        # stray park dressing inside the new Nusretiye precinct; the park trees crowding the clock tower
        "dress_clear": [{"poly": poly_local(Pn, [(-28.3, -22.0), (28.3, -22.0), (28.3, 23.6), (-28.3, 23.6)]),
                         "kinds": ["K_tree", "K_bench"]},
                        {"poly": poly_local(Ps, [(-15.5, -12.0), (12.0, -12.0), (12.0, 12.0), (-15.5, 12.0)]),
                         "kinds": ["K_tree"]}],
        # the generic courtyard wall band of the Kılıç Ali Paşa block (the precinct wall now stands on it)
        "face_clear": [{"object": "city_courtyards", "vertical": True,
                        "poly": poly_local(Pk, [(-32.6, -15.0), (22.0, -11.2), (27.5, -8.8), (31.8, 8.4),
                                                (-32.6, 8.4)])}],
        "far_clear": OLD_POLYS,
        "spots": {"nusretiye": list(NUS), "kilic_ali_pasa": list(KAP), "tophane_cesmesi": list(CES),
                  "tophane_saat": list(SAAT)},
    }
    total = sum(v for k, v in out.items() if not k.startswith("far_"))
    print("TRIS", json.dumps(out), "LM_VIS total", total, "LM_VIS stats", lm_lib.stats(vis), "LM_FAR",
          lm_lib.stats(far), "LM_COL objects", len(col.objects))
    for o in col.objects:
        print("COL", o.name, len(o.data.vertices), "verts", len(o.data.polygons), "faces")
    lm_lib.save(GROUP, patch)


main()
