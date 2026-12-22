# Dolmabahçe group: Dolmabahçe Camii (Bezm-i Âlem Valide Sultan Camii, Garabet Balyan 1855) and the Dolmabahçe Saat
# Kulesi (Sarkis Balyan 1890-95) with their surroundings, rebuilt from the reference photos in refs/.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/dolmabahce/build_dolmabahce.py
# Writes dolmabahce.blend (LM_VIS / LM_COL / LM_FAR) + patch.json via lm_lib.save. Atlas slot 6 comes from
# make_atlas_dolmabahce.py (run it first with system Python).
#
# Mosque: built in real metres from the OSM footprint (way "Bezmialem Valide Sultan Camii": square domed hall 23.2 m,
# hünkâr wing 54.5 x 8.2 m + 2.9 m link, two front pavilions 11 x 7.3 m) and photo-measured heights (minarets ~44 m,
# dome ~29 m, wing ~11 m), then scaled by S = 0.85 so the whole compound fits between the sidewalk and the quay of
# the half-scale street map (40 m deep there). Frame: x along the road (toward the SW), y toward the sea, the front
# (wing + minarets) faces the road (-y). Clock tower: real size (12 m platform, 8.5 m ground storey, 27 m), door
# to the road (-y), the sea behind (+y).
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
import lm_lib  # noqa: E402
import kit_lib  # noqa: E402
from lm_lib import G, Col  # noqa: E402
from kit_lib import Fr  # noqa: E402
sys.path.insert(0, HERE)
from atlas_rects6 import RECT  # noqa: E402
import build_palace as pal  # noqa: E402  (its marble, carvings and frames dress the clock tower; its fence lines the plaza)

GROUP = "dolmabahce"
SLOT = 6
pal.RECTS.update({k: (SLOT, *r) for k, r in RECT.items()})      # the palace's picture helpers draw slot-6 pictures too
RECT["grille_sq"] = (RECT["grille"][0], RECT["grille"][1] + 40, RECT["grille"][2], RECT["grille"][3] - 40)   # the lattice without its arch
Z0 = 0.15                     # plaza level around both spots
M_O, M_YAW = (-354.0, -258.0), -118.0
C_O, C_YAW = (-313.5, -203.0), -131.0
S = 0.85                      # mosque scale
HC = 8.74                     # hall centre, true metres toward the sea from the anchor (sea face 1.6 m off the rail)
UP = Vector((0.0, 0.0, 1.0))
PI = math.pi


def frame_fn(origin, yaw_deg, scale=1.0, off=(0.0, 0.0), z0=Z0):
    ca, sa = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    ox, oy = origin

    def fn(v):
        x, y, z = v[0] * scale + off[0], v[1] * scale + off[1], v[2] * scale
        return Vector((ox + x * ca - y * sa, oy + x * sa + y * ca, z0 + z))
    return fn


MOSQUE_FN = frame_fn(M_O, M_YAW, S, (0.0, HC))   # mosque building, real metres, origin = hall centre
MSITE_FN = frame_fn(M_O, M_YAW)                    # mosque site, true metres, origin = anchor
CLOCK_FN = frame_fn(C_O, C_YAW)                    # clock tower + plaza, true metres, origin = anchor


def w2(fn, x, y):
    v = fn((x, y, 0.0))
    return (v.x, v.y)


def m2s(x, y):
    """Mosque building coords (real m, hall centre) -> mosque site coords (true m, anchor)."""
    return (x * S, HC + y * S)


# ---------------------------------------------------------------- generic geometry on a G (local coords)
def wall(n, d):
    """Frame on the face of an axis-aligned block: outward n (2D unit), face plane at distance d along n."""
    return Fr((n[0] * d, n[1] * d, 0.0), (-n[1], n[0], 0.0))


def fa(F, x, y):
    """Local (x, y) -> the wall's a coordinate."""
    return (x - F.o.x) * F.u.x + (y - F.o.y) * F.u.y


def quad(g, F, a0, a1, z0, z1, o, sw, shade=1.0):
    g.face([F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], sw, tuple(F.n), None, shade)


def fbox(g, F, a0, a1, z0, z1, o0, o1, sw, shade=1.0, skip=("back", "bottom")):
    g.fbox(F, a0, a1, z0, z1, o0, o1, sw, skip, shade)


def box(g, x0, x1, y0, y1, z0, z1, sw, shade=1.0, skip=("bottom",)):
    g.box(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), z0, z1, sw, skip, shade)


def obox(g, c, ang, hx, hy, z0, z1, sw, shade=1.0, top=True):
    """Box centred on c (x, y), turned by ang (rad), half sizes hx, hy."""
    u, n = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))
    ring = lambda z: [(c[0] + u[0] * a + n[0] * b, c[1] + u[1] * a + n[1] * b, z)
                      for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    r0, r1 = ring(z0), ring(z1)
    for i in range(4):
        j = (i + 1) % 4
        pts = [r0[i], r0[j], r1[j], r1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(3)]
        g.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], 0.0), None, shade)
    if top:
        g.face(r1, sw, (0, 0, 1), None, shade)


def arc(ca, cz, r, t0, t1, n):
    return [(ca + r * math.cos(t0 + (t1 - t0) * i / n), cz + r * math.sin(t0 + (t1 - t0) * i / n)) for i in range(n + 1)]


def outline(a0, a1, z0, zs, arch, n=8, grow=0.0, sill=0.0):
    """Opening outline CCW as seen from outside: rectangle, or rectangle + semicircle over the springing zs."""
    if not arch:
        return [(a0 - grow, z0 - grow - sill), (a1 + grow, z0 - grow - sill), (a1 + grow, zs + grow), (a0 - grow, zs + grow)]
    r = (a1 - a0) / 2 + grow
    return [(a0 - grow, z0 - grow - sill), (a1 + grow, z0 - grow - sill)] + arc((a0 + a1) / 2, zs, r, 0.0, PI, n)


def frame_band(g, F, I, O, o0, o1, sw, shade=1.0, outer=True):
    """Moulded frame between the inner outline I and outer outline O (same length, CCW): front at o1, reveal from
    o0 to o1 facing into the opening, outer sides from the wall (0) to o1."""
    n = len(I)
    for i in range(n):
        j = (i + 1) % n
        g.face([F.p(*I[i], o1), F.p(*I[j], o1), F.p(*O[j], o1), F.p(*O[i], o1)], sw, tuple(F.n), None, shade)
        dx, dz = I[j][0] - I[i][0], I[j][1] - I[i][1]
        if abs(dx) + abs(dz) > 1e-6:
            nin = F.u * (-dz) + UP * dx
            g.face([F.p(*I[i], o0), F.p(*I[j], o0), F.p(*I[j], o1), F.p(*I[i], o1)], sw, tuple(nin), None, shade * 0.84)
        if outer:
            dx, dz = O[j][0] - O[i][0], O[j][1] - O[i][1]
            if abs(dx) + abs(dz) > 1e-6:
                nout = F.u * dz + UP * (-dx)
                g.face([F.p(*O[i], 0.0), F.p(*O[j], 0.0), F.p(*O[j], o1), F.p(*O[i], o1)], sw, tuple(nout), None, shade * 0.9)


def opening(g, F, ac, w, z0, zs, arch=False, fw=0.2, depth=0.18, back=("sw", "glass", 1.0), frame="white", sill=0.1,
            n=8, shade=1.0):
    """Window / door: the back (glass, a swatch panel or an atlas image) on the wall plane, a protruding moulded frame."""
    a0, a1 = ac - w / 2, ac + w / 2
    I = outline(a0, a1, z0, zs, arch, n)
    O = outline(a0, a1, z0, zs, arch, n, fw, sill)
    top = zs + (w / 2 if arch else 0.0)
    if back[0] == "sw":
        g.face([F.p(a, z, 0.035) for a, z in I], back[1], tuple(F.n), None, back[2])
    elif back[0] == "atlas":
        lm_lib.lm_quad(g, [F.p(a0, z0, 0.035), F.p(a1, z0, 0.035), F.p(a1, top, 0.035), F.p(a0, top, 0.035)], SLOT,
                       RECT[back[1]], back[2] if len(back) > 2 else 1.0)
    if frame:
        frame_band(g, F, I, O, 0.03, depth, frame, shade)
    return top


def glaze(g, F, ac, w, z0, zs, arch=False, sash="white", transom=0.62, shade=1.1, n=8):
    """Glazing for an opening drawn without a back: glass with its own sky gradient (dark foot, bright head) instead of
    the building-wide one, a mullion, a transom and (square windows) an inner sash frame."""
    a0, a1 = ac - w / 2, ac + w / 2
    top = zs + (w / 2 if arch else 0.0)
    g.face([F.p(a, z, 0.035) for a, z in outline(a0, a1, z0, zs, arch, n)], "glass", tuple(F.n), (z0, top), shade)
    zt = zs if arch else z0 + (zs - z0) * transom
    bars = [(ac - 0.035, ac + 0.035, z0, top), (a0, a1, zt - 0.035, zt + 0.035)]
    if not arch:
        t = 0.06
        bars += [(a0, a0 + t, z0, zs), (a1 - t, a1, z0, zs), (a0, a1, z0, z0 + t), (a0, a1, zs - t, zs)]
    for b0, b1, c0, c1 in bars:
        quad(g, F, b0, b1, c0, c1, 0.05, sash)


def pediment(g, F, ac, w, zb, h=0.5, o=0.24, sw="white"):
    L, R, T = (ac - w / 2, zb), (ac + w / 2, zb), (ac, zb + h)
    g.face([F.p(*L, o), F.p(*R, o), F.p(*T, o)], sw, tuple(F.n), None, 1.0)
    for P0, P1 in ((T, L), (R, T)):
        dx, dz = P1[0] - P0[0], P1[1] - P0[1]
        nrm = F.u * dz + UP * (-dx)
        g.face([F.p(*P0, 0.0), F.p(*P1, 0.0), F.p(*P1, o), F.p(*P0, o)], sw, tuple(nrm), None, 1.05)
    g.face([F.p(*L, 0.0), F.p(*R, 0.0), F.p(*R, o), F.p(*L, o)], sw, (0, 0, -1), None, 0.8)


def ring(g, F, ca, cz, r0, r1, o0, o1, t0, t1, n, sw, shade=1.0, sides=True, inner=True):
    A, B = arc(ca, cz, r0, t0, t1, n), arc(ca, cz, r1, t0, t1, n)
    for i in range(n):
        tm = t0 + (t1 - t0) * (i + 0.5) / n
        rad = F.u * math.cos(tm) + UP * math.sin(tm)
        g.face([F.p(*A[i], o1), F.p(*A[i + 1], o1), F.p(*B[i + 1], o1), F.p(*B[i], o1)], sw, tuple(F.n), None, shade)
        if sides and inner:
            g.face([F.p(*A[i], o0), F.p(*A[i + 1], o0), F.p(*A[i + 1], o1), F.p(*A[i], o1)], sw, tuple(-rad), None, shade * 0.85)
        if sides:
            g.face([F.p(*B[i], o0), F.p(*B[i + 1], o0), F.p(*B[i + 1], o1), F.p(*B[i], o1)], sw, tuple(rad), None, shade * 0.92)


def disc(g, F, ca, cz, r, o, n, sw, shade=1.0, rot=0.0):
    g.face([F.p(ca + r * math.cos(rot + 2 * PI * i / n), cz + r * math.sin(rot + 2 * PI * i / n), o) for i in range(n)],
           sw, tuple(F.n), None, shade)


def boss(g, F, ca, cz, r, o0, o1, n, sw, shade=1.0):
    disc(g, F, ca, cz, r, o1, n, sw, shade)
    for i in range(n):
        t0, t1 = 2 * PI * i / n, 2 * PI * (i + 1) / n
        p0, p1 = (ca + r * math.cos(t0), cz + r * math.sin(t0)), (ca + r * math.cos(t1), cz + r * math.sin(t1))
        tm = (t0 + t1) / 2
        g.face([F.p(*p0, o0), F.p(*p1, o0), F.p(*p1, o1), F.p(*p0, o1)], sw,
               tuple(F.u * math.cos(tm) + UP * math.sin(tm)), None, shade * 0.9)


def lathe(g, cx, cy, prof, seg, sw, smooth=False, alt=1.0, rot=0.0, shade=1.0, caps=(False, False)):
    """Surface of revolution: prof [(r, z), ...] bottom to top. alt < 1 shades every other column (flutes, ribs)."""
    ang = [rot + 2 * PI * i / seg for i in range(seg)]
    for j in range(len(prof) - 1):
        (r0, z0), (r1, z1) = prof[j], prof[j + 1]
        nr, nz = (z1 - z0), -(r1 - r0)
        for i in range(seg):
            k = (i + 1) % seg
            a0, a1 = ang[i], ang[k]
            am = rot + 2 * PI * (i + 0.5) / seg
            P = lambda r, z, a: (cx + r * math.cos(a), cy + r * math.sin(a), z)
            nrm = (nr * math.cos(am), nr * math.sin(am), nz)
            sh = shade * (alt if i % 2 else 1.0)
            if r0 < 1e-6 and r1 < 1e-6:
                continue
            if r1 < 1e-6:
                pts = [P(r0, z0, a0), P(r0, z0, a1), P(0, z1, 0)]
            elif r0 < 1e-6:
                pts = [P(0, z0, 0), P(r1, z1, a1), P(r1, z1, a0)]
            else:
                pts = [P(r0, z0, a0), P(r0, z0, a1), P(r1, z1, a1), P(r1, z1, a0)]
            g.face(pts, sw, nrm, None, sh, smooth)
    if caps[0] and prof[0][0] > 1e-6:
        r, z = prof[0]
        g.face([(cx + r * math.cos(a), cy + r * math.sin(a), z) for a in ang], sw, (0, 0, -1), None, shade)
    if caps[1] and prof[-1][0] > 1e-6:
        r, z = prof[-1]
        g.face([(cx + r * math.cos(a), cy + r * math.sin(a), z) for a in ang], sw, (0, 0, 1), None, shade)


LEAD = "steel"      # sheet lead: a mid grey that stays grey in the warm sun (metal_light read as cream in the game)


def lead_ribs(g, cx, cy, prof, n, rot=0.0, w=0.07, lift=0.045, shade=0.74):
    """Standing seams of a lead dome: thin raised strips following the profile (r, z)."""
    for k in range(n):
        a = rot + 2 * PI * k / n
        d = Vector((math.cos(a), math.sin(a), 0.0))
        t = Vector((-d.y, d.x, 0.0))
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            nr = Vector((d.x * (z1 - z0), d.y * (z1 - z0), r0 - r1)).normalized()
            c0, c1 = Vector((cx, cy, z0)) + d * r0, Vector((cx, cy, z1)) + d * r1
            w0, w1 = min(w, r0 * 0.12), min(w, r1 * 0.12)
            top0, top1 = c0 + nr * lift, c1 + nr * lift
            for s in (-1, 1):
                g.face([tuple(c0 + t * s * w0 * 1.6), tuple(top0), tuple(top1), tuple(c1 + t * s * w1 * 1.6)], LEAD, tuple(nr + t * s * 0.6),
                       None, shade * (1.12 if s > 0 else 0.86))


def back_face(g, pts, sw, nrm, shade=1.0):
    """The reverse side of a thin face, 3 mm behind it (an exact reversed copy is welded onto the front by to_mesh's
    remove_doubles and dropped)."""
    off = Vector(nrm).normalized() * 0.003
    g.face([tuple(Vector(p) - off) for p in pts[::-1]], sw, tuple(-Vector(nrm)), None, shade)


def crescent(g, c, right, r, sw="yellow", shade=0.86):
    """Gold crescent (horns up) in the vertical plane through c spanned by `right` and Z, two-sided."""
    c, rt = Vector(c), Vector(right).normalized()
    R1, d, R2 = r, 0.34 * r, 0.84 * r
    y = (R1 * R1 - R2 * R2 + d * d) / (2 * d)
    x = math.sqrt(max(R1 * R1 - y * y, 0.0))
    ao0, ao1 = math.atan2(y, -x), math.atan2(y, x) + 2 * PI
    ai0, ai1 = math.atan2(y - d, -x), math.atan2(y - d, x) + 2 * PI
    n = 8
    P = lambda a, b: tuple(c + rt * a + UP * b)
    outer = [P(R1 * math.cos(ao0 + (ao1 - ao0) * i / n), R1 * math.sin(ao0 + (ao1 - ao0) * i / n)) for i in range(n + 1)]
    inner = [P(R2 * math.cos(ai0 + (ai1 - ai0) * i / n), d + R2 * math.sin(ai0 + (ai1 - ai0) * i / n)) for i in range(n + 1)]
    nrm = tuple(rt.cross(UP))
    for i in range(n):
        if i == 0:
            pts = [outer[0], outer[1], inner[1]]
        elif i == n - 1:
            pts = [outer[i], outer[i + 1], inner[i]]
        else:
            pts = [outer[i], outer[i + 1], inner[i + 1], inner[i]]
        g.face(pts, sw, nrm, None, shade)
        back_face(g, pts, sw, nrm, shade * 0.9)


def alem(g, cx, cy, z, k=1.0, right=(1, 0, 0)):
    """Gold finial: stacked spheres on a spindle and a crescent."""
    lathe(g, cx, cy, [(0.32 * k, z), (0.36 * k, z + 0.1 * k), (0.12 * k, z + 0.22 * k)], 8, "yellow", True, shade=0.86)
    z1 = z + 0.22 * k
    for rr in (0.36, 0.27, 0.19):
        g.sphere((cx, cy, z1 + rr * k), rr * k, 8, 5, "yellow")
        z1 += 2 * rr * k * 0.92
    lathe(g, cx, cy, [(0.05 * k, z1), (0.05 * k, z1 + 0.35 * k)], 6, "yellow", False, shade=0.86)
    crescent(g, (cx, cy, z1 + 0.35 * k + 0.36 * k), right, 0.36 * k)


def kit_g(name):
    """A kit piece (assets/raw/map/kit/kit.blend) as G faces: same palette UVs, vertex colours and material slots."""
    path = os.path.join(lm_lib.KIT_DIR, "kit.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [name]
    ob = dst.objects[0]
    me = ob.data
    slot_of = {"M_kit": 0, "M_signs": 1, "M_shadow": 2, "M_kit2": 3}
    g = G()
    uvl = me.uv_layers[0].data
    ca = me.color_attributes["Col"]
    for p in me.polygons:
        pts = [tuple(me.vertices[me.loops[li].vertex_index].co) for li in p.loop_indices]
        uvs = [tuple(uvl[li].uv) for li in p.loop_indices]
        if ca.domain == "CORNER":
            cols = [tuple(ca.data[li].color) for li in p.loop_indices]
        else:
            cols = [tuple(ca.data[me.loops[li].vertex_index].color) for li in p.loop_indices]
        mat = me.materials[p.material_index].name.split(".")[0]
        g._push(pts, uvs, cols, slot_of[mat], p.use_smooth)
    mats = list(me.materials)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    for m in mats:
        if m is not None and m.users == 0:
            bpy.data.materials.remove(m)
    return g


def lift_panes(g):
    """The kit's panes lie 1 mm off their wall, which flickers here: any small upright face so close to a larger one comes
    2 cm forward."""
    info = []
    for f in g.f:
        pts = [Vector(g.v[i]) for i in f]
        n = Vector(kit_lib.newell([tuple(p) for p in pts]))
        info.append((pts, n.normalized(), n.length, [min(p[k] for p in pts) for k in range(3)], [max(p[k] for p in pts) for k in range(3)]))
    for f, (pts, n, ar, lo, hi) in zip(g.f, info):
        if abs(n.z) < 0.5 and any(ar < 0.7 * a2 and n.dot(n2) > 0.9998 and abs((pts[0] - q[0]).dot(n)) < 0.008
                                  and all(lo[k] < h2[k] + 0.01 and l2[k] < hi[k] + 0.01 for k in range(3)) for q, n2, a2, l2, h2 in info):
            for i in f:
                g.v[i] = tuple(Vector(g.v[i]) + n * 0.02)
    return g


KIT = {}


def place_kit(g, name, x, y, yaw, z=0.0, scale=1.0):
    if name not in KIT:
        KIT[name] = lift_panes(kit_g(name))
    ca, sa = math.cos(yaw), math.sin(yaw)
    g.merge(KIT[name], lambda v: Vector((x + (v.x * ca - v.y * sa) * scale, y + (v.x * sa + v.y * ca) * scale, z + v.z * scale)))


def person(g, x, y, yaw, shirt, legs, skin="pink", hair="wood_dark", h=1.0, bag=None):
    """Stylised standing figure (faces +y before the turn), ~100 triangles."""
    p = G(ao=False)
    box(p, -0.17, -0.03, -0.08, 0.08, 0.0, 0.84, legs)
    box(p, 0.03, 0.17, -0.08, 0.08, 0.0, 0.84, legs)
    box(p, -0.18, -0.02, -0.06, 0.16, 0.0, 0.09, "black")
    box(p, 0.02, 0.18, -0.06, 0.16, 0.0, 0.09, "black")
    p.prism([(-0.2, -0.11, 0.82), (0.2, -0.11, 0.82), (0.2, 0.11, 0.82), (-0.2, 0.11, 0.82)],
            [(-0.23, -0.12, 1.42), (0.23, -0.12, 1.42), (0.23, 0.12, 1.42), (-0.23, 0.12, 1.42)], shirt)
    for s in (-1, 1):
        obox(p, (s * 0.29, 0.0), 0.0, 0.055, 0.07, 0.86, 1.4, shirt, 0.95)
        obox(p, (s * 0.29, 0.0), 0.0, 0.05, 0.06, 0.74, 0.86, skin, 1.0)
    lathe(p, 0, 0, [(0.06, 1.42), (0.06, 1.49)], 6, skin)
    p.sphere((0.0, 0.0, 1.6), 0.115, 6, 4, skin)
    lathe(p, 0, -0.012, [(0.122, 1.6), (0.118, 1.67), (0.07, 1.73), (0.0, 1.745)], 6, hair, True)
    if bag:
        obox(p, (0.33, 0.05), 0.0, 0.05, 0.16, 0.7, 1.0, bag, 0.95)
    ca, sa = math.cos(yaw), math.sin(yaw)
    g.merge(p, lambda v: Vector((x + (v.x * ca - v.y * sa) * h, y + (v.x * sa + v.y * ca) * h, v.z * h)))


def bench(g, x, y, yaw):
    """Park bench: wooden slats on black cast-iron frames (faces +y before the turn)."""
    b = G(ao=True)
    for sx in (-0.78, 0.78):
        box(b, sx - 0.04, sx + 0.04, -0.28, 0.2, 0.0, 0.44, "black")
        box(b, sx - 0.04, sx + 0.04, 0.16, 0.24, 0.44, 0.9, "black")
    for k in range(3):
        y0 = -0.26 + k * 0.15
        box(b, -0.92, 0.92, y0, y0 + 0.12, 0.42, 0.47, "wood_mid", 1.0 - 0.05 * k, skip=())
    for k in range(2):
        z0 = 0.58 + k * 0.17
        box(b, -0.92, 0.92, 0.18, 0.22, z0, z0 + 0.12, "wood_mid", 0.95, skip=())
    ca, sa = math.cos(yaw), math.sin(yaw)
    g.merge(b, lambda v: Vector((x + v.x * ca - v.y * sa, y + v.x * sa + v.y * ca, v.z)))


def lamp_post(g, x, y, h=4.2, arms=1, yaw=0.0):
    """Ornate black cast-iron lamp post with lantern(s) (as along the Dolmabahçe front)."""
    obox(g, (x, y), yaw, 0.22, 0.22, 0.0, 0.55, "black", 0.9)
    lathe(g, x, y, [(0.16, 0.55), (0.11, 0.8), (0.08, 1.2), (0.065, h - 0.5), (0.09, h - 0.42), (0.06, h - 0.3)], 8, "black",
          False, shade=0.85)
    heads = [(x, y, h - 0.3)]
    if arms > 1:
        heads = []
        for k in range(arms):
            a = yaw + 2 * PI * k / arms
            hx, hy = x + math.cos(a) * 0.55, y + math.sin(a) * 0.55
            g.beam((x, y, h - 0.55), (hx, hy, h - 0.35), 0.05, 0.05, "black")
            heads.append((hx, hy, h - 0.35))
    for hx, hy, hz in heads:
        lathe(g, hx, hy, [(0.07, hz), (0.15, hz + 0.08)], 6, "black", shade=0.85)
        lathe(g, hx, hy, [(0.15, hz + 0.08), (0.2, hz + 0.45)], 6, "lamp", rot=PI / 6)
        lathe(g, hx, hy, [(0.24, hz + 0.45), (0.12, hz + 0.62), (0.0, hz + 0.7)], 6, "black", shade=0.8, rot=PI / 6)


def card_tree(g, x, y, h, w, a0=0.0, tr=0.16):
    """Cheap broadleaf tree: a trunk and three crossed leaf cards from the kit atlas (the leaf class in cityMap)."""
    lathe(g, x, y, [(tr, -0.1), (tr * 0.75, h * 0.45)], 5, "wood_dark" if tr < 0.25 else "hill", shade=0.9)
    for k in range(3):
        a = a0 + k * 2 * PI / 3
        d = (math.cos(a), math.sin(a))
        z0, z1 = h * 0.25, h
        cx, cy = x - d[1] * w * 0.11, y + d[0] * w * 0.11         # a triangle of cards: no shared line to show as a stripe
        pts = [(cx - d[0] * w / 2, cy - d[1] * w / 2, z0), (cx + d[0] * w / 2, cy + d[1] * w / 2, z0),
               (cx + d[0] * w / 2, cy + d[1] * w / 2, z1), (cx - d[0] * w / 2, cy - d[1] * w / 2, z1)]
        nrm = Vector((-d[1], d[0], 0.0))
        g.card(pts, "tree", tuple(nrm), two_sided=False)
        g.card([tuple(Vector(p) - nrm * 0.003) for p in pts], "tree", tuple(-nrm), shade=0.8, two_sided=False)


def cypress(g, x, y, h, r):
    lathe(g, x, y, [(0.12, -0.1), (0.12, 0.4)], 6, "wood_dark")
    lathe(g, x, y, [(r * 0.75, 0.4), (r, h * 0.25), (r * 0.8, h * 0.6), (0.0, h)], 8, "plant_dark", False, 0.9)


def shrub(g, x, y, rx, ry, h, ang=0.0):
    obox(g, (x, y), ang, rx, ry, 0.0, h * 0.8, "plant_dark", 0.9)
    obox(g, (x, y), ang, rx * 0.8, ry * 0.8, h * 0.8, h, "plant", 1.0)


def flat(g, pts, z, sw, shade=1.0):
    g.face([(p[0], p[1], z) for p in pts], sw, (0, 0, 1), None, shade)


def strip(g, p0, p1, w, z, sw, shade=1.0):
    p0, p1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    d = (p1 - p0).normalized()
    n = Vector((-d.y, d.x, 0)) * (w / 2)
    flat(g, [p0 - n, p1 - n, p1 + n, p0 + n], z, sw, shade)


# ---------------------------------------------------------------- the mosque (real metres, then scaled by S)
H = 11.6          # hall half width
PIER, PO = 8.0, 0.4
ZP = 14.5         # pier tops
ZS, R_IN, R_OUT = 14.4, 5.4, 6.9      # great arch: springing on the pier-top line (photo 06)
WX, WY0, WY1 = 27.25, -22.7, -11.6     # wing half length, front, back
PX0, PX1, PY0 = 8.2, 19.2, -30.0       # front pavilions: |x| range, front face
WZ1, WZ2, WZC, WZA = 5.3, 10.3, 11.05, 11.8   # string course, cornice, cornice top, attic top
MIN_X, MIN_Y = 20.0, -17.15


def hall_face_windows(g, F, sea=False, front=False):
    """One facade of the domed hall between the corner piers (photo 06): tall grilled arched windows below, a band,
    three upper windows, then the great arch springing from the pier-top line with its moulded archivolts and the
    fan (sunburst) window in the tympanum."""
    if not front:
        for k, ac in enumerate((-4.6, 0.0, 4.6)):
            if sea and k == 1:
                opening(g, F, ac, 2.3, 1.0, 6.0, True, back=("sw", "trim", 0.92), fw=0.24, depth=0.2)
            else:
                opening(g, F, ac, 2.3, 1.0, 6.0, True, back=("atlas", "grille"), fw=0.24, depth=0.2)
        for ac in (-4.6, 4.6):   # glazed in red-brown sashes (photo 06)
            opening(g, F, ac, 1.8, 9.8, 12.5, False, fw=0.22, depth=0.16, back=("none",))
            glaze(g, F, ac, 1.8, 9.8, 12.5, sash="wood_mid", transom=0.66)
            fbox(g, F, ac - 1.3, ac + 1.3, 12.75, 13.0, 0.0, 0.3, "white")
        opening(g, F, 0.0, 1.9, 9.8, 12.2, True, fw=0.22, depth=0.16, back=("none",))
        glaze(g, F, 0.0, 1.9, 9.8, 12.2, True, sash="wood_mid")
        fbox(g, F, -PIER, PIER, 8.4, 9.0, 0.0, 0.26, "white")
        for ac in (-2.3, 2.3):   # panels between the lower windows
            fbox(g, F, ac - 0.55, ac + 0.55, 1.6, 7.4, 0.0, 0.05, "stone_light", 1.04)
    # springing band on the pier-top line, archivolts, keystone
    fbox(g, F, -PIER, PIER, ZS - 0.15, ZS + 0.15, 0.0, 0.33, "white")
    ring(g, F, 0.0, ZS, R_IN, 5.8, 0.0, 0.3, 0.0, PI, 12, "white")
    ring(g, F, 0.0, ZS, 5.8, 6.45, 0.0, 0.14, 0.0, PI, 12, "trim", 0.97, inner=False)
    ring(g, F, 0.0, ZS, 6.45, R_OUT, 0.0, 0.4, 0.0, PI, 12, "white")
    for t in (0.55, PI - 0.55):   # dentil-like rosettes on the archivolt
        boss(g, F, 6.12 * math.cos(t), ZS + 6.12 * math.sin(t), 0.22, 0.14, 0.24, 6, "white")
    fbox(g, F, -0.42, 0.42, ZS + R_IN - 0.1, ZS + R_OUT + 0.15, 0.0, 0.46, "white")
    # fan window: three glazed sectors with mullions and a moulded transom ring, the solid hub
    for t0, t1 in ((14, 54), (66, 114), (126, 166)):
        t0, t1 = math.radians(t0), math.radians(t1)
        A, B = arc(0.0, ZS, 2.3, t0, t1, 4), arc(0.0, ZS, 5.2, t0, t1, 4)
        for i in range(4):
            g.face([F.p(*A[i], 0.04), F.p(*A[i + 1], 0.04), F.p(*B[i + 1], 0.04), F.p(*B[i], 0.04)], "glass",
                   tuple(F.n), None, 0.95)
        ring(g, F, 0.0, ZS, 3.7, 3.85, 0.04, 0.1, t0, t1, 4, "wood_dark", 1.0, sides=False)
        for tt in ((t0 + t1) / 2, t0 + (t1 - t0) / 4, t1 - (t1 - t0) / 4):
            d = (math.cos(tt), math.sin(tt))
            pnr = (-d[1] * 0.05, d[0] * 0.05)
            pts = [(2.3 * d[0] - pnr[0], ZS + 2.3 * d[1] - pnr[1]), (5.2 * d[0] - pnr[0], ZS + 5.2 * d[1] - pnr[1]),
                   (5.2 * d[0] + pnr[0], ZS + 5.2 * d[1] + pnr[1]), (2.3 * d[0] + pnr[0], ZS + 2.3 * d[1] + pnr[1])]
            g.face([F.p(a, z, 0.1) for a, z in pts], "wood_dark", tuple(F.n), None, 1.0)
    ring(g, F, 0.0, ZS, 5.2, R_IN, 0.0, 0.16, 0.0, PI, 12, "white", 1.02)
    ring(g, F, 0.0, ZS, 1.8, 2.3, 0.0, 0.2, 0.0, PI, 8, "white")
    g.face([F.p(a, z, 0.08) for a, z in arc(0.0, ZS, 1.8, 0.0, PI, 8)], "trim", tuple(F.n), None, 0.95)
    boss(g, F, 0.0, ZS + 0.75, 0.5, 0.08, 0.2, 8, "white")


def hall_pier_details(g, F, front=False):
    """Corner piers: tall recessed panels, a rosette medallion high up (photo 06), pilaster strips at the edges."""
    for ac in (-(PIER + H + PO) / 2, (PIER + H + PO) / 2):
        if not front:
            fbox(g, F, ac - 1.1, ac + 1.1, 1.6, 7.9, PO, PO + 0.08, "stone_light", 1.04)
            fbox(g, F, ac - 1.6, ac + 1.6, 8.4, 9.0, PO, PO + 0.26, "white")
            fbox(g, F, ac - 1.0, ac + 1.0, 9.5, 10.9, PO, PO + 0.07, "stone_light", 1.04)
        fbox(g, F, ac - 1.0, ac + 1.0, 13.0, 13.6, PO, PO + 0.07, "stone_light", 1.04)
        boss(g, F, ac, 12.0, 0.72, PO, PO + 0.16, 12, "white")
        boss(g, F, ac, 12.0, 0.4, PO + 0.16, PO + 0.26, 8, "trim")
        for e in (-1.75, 1.75):
            fbox(g, F, ac + e - 0.14, ac + e + 0.14, 0.9, ZP - 0.6, PO, PO + 0.1, "white", 1.03,
                 skip=("back", "bottom", "top"))


def fpic(g, F, a0, a1, z0, z1, o, key, u1=1.0):
    """Atlas picture (or its left part up to u1) on a wall frame."""
    pal.picture(g, [F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], [(0, 0), (u1, 0), (u1, 1), (0, 1)], key, tuple(F.n))


def turret(g, cx, cy, sx, sy):
    """Corner pinnacle (photos 09 / 10): a square tier with corner colonnettes and an oculus, pinnacles on its
    cornice, an open tier of four colonnettes round a shadowed core, then a pointed stone cap and the gilt alem."""
    z, h1, h2 = ZP + 0.1, 3.5, 2.4
    box(g, cx - 1.25, cx + 1.25, cy - 1.25, cy + 1.25, z, z + h1, "white")
    for n, d in (((sx, 0), cx * sx + 1.25), ((0, sy), cy * sy + 1.25)):
        F = wall(n, d)
        ac = fa(F, cx, cy)
        for s in (-0.9, 0.9):
            fbox(g, F, ac + s - 0.15, ac + s + 0.15, z, z + h1, 0.0, 0.14, "trim")
        disc(g, F, ac, z + 1.55, 0.42, 0.03, 10, "glass", 0.9)
        ring(g, F, ac, z + 1.55, 0.42, 0.58, 0.0, 0.14, 0.0, 2 * PI, 10, "white")
        fpic(g, F, ac - 0.62, ac + 0.62, z + 2.32, z + 3.16, 0.03, "shell")
    z2 = z + h1 + 0.3
    box(g, cx - 1.5, cx + 1.5, cy - 1.5, cy + 1.5, z + h1, z2, "white", skip=())
    for px, py in ((1.28, 1.28), (-1.28, 1.28), (1.28, -1.28), (-1.28, -1.28)):
        lathe(g, cx + px, cy + py, [(0.2, z2), (0.15, z2 + 0.35), (0.0, z2 + 1.15)], 6, "white", shade=0.97)
        lathe(g, cx + px, cy + py, [(0.0, z2 + 1.05), (0.1, z2 + 1.18), (0.0, z2 + 1.38)], 4, "yellow", shade=0.86)
    # solid octagon with carved panels (photo 09), its foot swelling out over the square tier
    lathe(g, cx, cy, [(1.38, z2), (1.30, z2 + 0.42), (1.06, z2 + 0.62), (1.06, z2 + h2)], 8, "white", rot=PI / 8)
    ap, hw = 1.06 * math.cos(PI / 8), 1.06 * math.sin(PI / 8)
    for i in range(8):
        a = PI / 4 * i
        n = Vector((math.cos(a), math.sin(a), 0.0))
        F = Fr((cx + n.x * ap, cy + n.y * ap, 0.0), (-n.y, n.x, 0.0))
        fpic(g, F, -hw * 0.86, hw * 0.86, z2 + 0.78, z2 + h2 - 0.12, 0.02, "kpan", 0.5)
    z3 = z2 + h2
    lathe(g, cx, cy, [(1.32, z3), (1.32, z3 + 0.3), (1.12, z3 + 0.34)], 8, "white", rot=PI / 8, caps=(True, False))
    z4 = z3 + 0.34
    lathe(g, cx, cy, [(1.12, z4), (1.06, z4 + 0.45), (0.82, z4 + 1.05), (0.48, z4 + 1.7), (0.2, z4 + 2.3), (0.0, z4 + 2.6)],
          8, "stone_light", True, rot=PI / 8)
    alem(g, cx, cy, z4 + 2.55, 0.55, (sy, -sx, 0))


def minaret(g, cx, cy):
    z = 11.0
    box(g, cx - 1.6, cx + 1.6, cy - 1.6, cy + 1.6, z, 15.2, "white")
    for n in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        F = wall(n, (cx * n[0] + cy * n[1]) + 1.6)
        ac = fa(F, cx, cy)
        fbox(g, F, ac - 1.05, ac + 1.05, 12.2, 14.6, 0.0, 0.07, "stone_light")
    box(g, cx - 1.85, cx + 1.85, cy - 1.85, cy + 1.85, 15.2, 15.55, "white", skip=())
    # slender fluted shaft (photo 08: shaft about 1:33 of its height), the şerefe flaring out well beyond it
    lathe(g, cx, cy, [(1.25, 15.55), (0.9, 15.8), (0.8, 16.1)], 16, "white")
    lathe(g, cx, cy, [(0.78, 16.1), (0.7, 29.0)], 20, "stone_light", alt=0.7, shade=1.08)
    lathe(g, cx, cy, [(0.7, 29.0), (0.76, 29.12), (0.73, 29.28), (0.86, 29.9), (1.2, 30.5), (1.6, 30.95), (1.72, 31.0)],
          16, "white", True)
    for row, (r0, z0, r1, z1, rot) in enumerate(((0.8, 29.25, 1.3, 30.2, 0.0), (0.95, 29.75, 1.62, 30.85, PI / 8))):
        for k in range(8):   # acanthus leaves: tilted tongues standing off the bell, tips curling out
            a = rot + 2 * PI * k / 8
            d = Vector((math.cos(a), math.sin(a), 0.0))
            t = Vector((-d.y, d.x, 0.0))
            base, tip = Vector((cx, cy, z0)) + d * r0, Vector((cx, cy, z1)) + d * r1
            curl = tip + d * 0.18 - UP * 0.16
            w0, w1 = 0.2, 0.26
            for pts, sh in (([base - t * w0, base + t * w0, tip + t * w1, tip - t * w1], 0.95 if row else 0.9),
                            ([tip - t * w1, tip + t * w1, curl + t * 0.12, curl - t * 0.12], 1.05)):
                nrm = (pts[1] - pts[0]).cross(pts[3] - pts[0])
                if nrm.dot(d) < 0:
                    nrm = -nrm
                g.face([tuple(p) for p in pts], "stone_light", tuple(nrm), None, sh)
                back_face(g, pts, "stone_light", nrm, sh * 0.8)
    for k in range(4):   # volute eyes under the corners of the abacus
        a = PI / 4 + PI / 2 * k
        n = (math.cos(a), math.sin(a))
        F = Fr((cx + n[0] * 1.55, cy + n[1] * 1.55, 0.0), (-n[1], n[0], 0.0))
        boss(g, F, 0.0, 30.72, 0.26, -0.1, 0.12, 8, "white")
        boss(g, F, 0.0, 30.72, 0.12, 0.12, 0.18, 6, "trim")
    lathe(g, cx, cy, [(1.85, 31.0), (1.88, 31.42)], 8, "white", rot=PI / 8, caps=(True, False))
    lathe(g, cx, cy, [(1.88, 31.42), (0.56, 31.46)], 8, "white", rot=PI / 8)
    # balustrade parapet round the şerefe, with its hand rail
    ring8 = [(cx + 1.78 * math.cos(PI / 8 + PI / 4 * k), cy + 1.78 * math.sin(PI / 8 + PI / 4 * k)) for k in range(9)]
    for k in range(8):
        (x0, y0), (x1, y1) = ring8[k], ring8[k + 1]
        lm_lib.lm_quad(g, [(x0, y0, 31.42), (x1, y1, 31.42), (x1, y1, 32.22), (x0, y0, 32.22)], SLOT, RECT["balust"],
                       two_sided=True)
    lathe(g, cx, cy, [(1.7, 32.22), (1.86, 32.22), (1.86, 32.32), (1.7, 32.32)], 8, "white", rot=PI / 8)
    lathe(g, cx, cy, [(0.56, 31.46), (0.53, 35.9)], 16, "stone_light", alt=0.7, shade=1.08)
    lathe(g, cx, cy, [(0.53, 35.9), (0.68, 36.0), (0.68, 36.35), (0.62, 36.45)], 12, "white")
    lathe(g, cx, cy, [(0.62, 36.45), (0.66, 36.5), (0.66, 36.75), (0.6, 36.8)], 12, "trim", shade=0.95)  # band
    lathe(g, cx, cy, [(0.6, 36.8), (0.56, 37.4), (0.38, 40.0), (0.0, 43.6)], 12, LEAD, True, shade=0.95)
    alem(g, cx, cy, 43.55, 0.6, (0, 1, 0))


def build_mosque():
    g = G(ao=True)
    g.zr = (-1.0, 33.0)
    # ---- domed hall
    box(g, -H - 0.35, H + 0.35, -H - 0.35, H + 0.35, -0.4, 0.9, "stone", skip=("bottom", "front"))
    box(g, -H, H, -H, H, 0.9, ZP, "stone_light", 1.06, skip=("bottom",))
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(g, sx * PIER, sx * (H + PO), sy * PIER, sy * (H + PO), 0.9, ZP - 0.6, "white", skip=("bottom",))
            box(g, sx * (PIER - 0.3), sx * (H + PO + 0.45), sy * (PIER - 0.3), sy * (H + PO + 0.45), ZP - 0.6, ZP + 0.1,
                "white", skip=())
    faces = {"sea": ((0, 1), H), "px": ((1, 0), H), "nx": ((-1, 0), H), "front": ((0, -1), H)}
    for k, (n, d) in faces.items():
        F = wall(n, d)
        hall_face_windows(g, F, sea=(k == "sea"), front=(k == "front"))
        hall_pier_details(g, wall(n, d), front=(k == "front"))
        fbox(g, F, -H - PO - 0.1, H + PO + 0.1, 0.9, 1.25, PO, PO + 0.2, "white") if k != "front" else None
        # arched gable over the facade (the wall rises along the great arch), lead coping on its crown
        RG = R_OUT + 0.15
        t0 = math.asin((ZP - ZS) / RG)
        pts = arc(0.0, ZS, RG, t0, PI - t0, 16)
        dep = 2.75
        g.face([F.p(a, z, 0.0) for a, z in pts], "stone_light", tuple(F.n), None, 1.0)
        g.face([F.p(a, z, -dep) for a, z in pts], "stone_light", tuple(-F.n), None, 0.85)
        for i in range(16):
            tm = t0 + (PI - 2 * t0) * (i + 0.5) / 16
            rad = F.u * math.cos(tm) + UP * math.sin(tm)
            g.face([F.p(*pts[i], 0.0), F.p(*pts[i + 1], 0.0), F.p(*pts[i + 1], -dep), F.p(*pts[i], -dep)], LEAD,
                   tuple(rad), None, 0.92)
    # lead roof between the gables, the drum with its medallion band, the cornice, the dome and its alem
    sq, oc = [], []
    for i in range(8):
        a = PI / 8 + 2 * PI * i / 8
        d = (math.cos(a), math.sin(a))
        k = 10.6 / max(abs(d[0]), abs(d[1]))
        sq.append((d[0] * k, d[1] * k, ZP + 0.1))
        oc.append((d[0] * 9.6, d[1] * 9.6, 19.6))
    g.prism(sq, oc, LEAD, caps=False, shade=0.92)
    lathe(g, 0, 0, [(9.2, 19.3), (9.2, 19.8), (9.0, 19.85)], 24, "stone_light", True)
    # photo 10: a plain foot, then the frieze of consoles and carved panels right under the dome's cornice
    lathe(g, 0, 0, [(9.0, 19.85), (9.0, 20.72), (9.12, 20.78), (9.12, 20.95), (9.0, 21.0)], 24, "white", True)
    for i in range(24):
        a0, a1 = 2 * PI * i / 24, 2 * PI * (i + 1) / 24
        P = lambda a, z: (9.02 * math.cos(a), 9.02 * math.sin(a), z)
        am = (a0 + a1) / 2
        pal.picture(g, [P(a0, 20.98), P(a1, 20.98), P(a1, 22.3), P(a0, 22.3)], [(i % 3 / 3, 0), ((i % 3 + 1) / 3, 0), ((i % 3 + 1) / 3, 1), (i % 3 / 3, 1)],
                    "entab", (math.cos(am), math.sin(am), 0), 1.0, True)
    lathe(g, 0, 0, [(9.0, 22.25), (9.3, 22.35), (9.55, 22.7)], 24, "white", True)
    lathe(g, 0, 0, [(9.55, 22.7), (8.9, 22.72)], 24, "white", False)
    prof = [(8.9 * math.cos(math.radians(p)), 22.72 + 6.3 * math.sin(math.radians(p))) for p in (0, 15, 30, 45, 60, 72, 84)]
    prof += [(0.65, 28.98), (0.0, 29.02)]
    lathe(g, 0, 0, prof, 24, LEAD, True, alt=0.96, shade=1.0)
    lead_ribs(g, 0, 0, prof[:-1], 24, shade=0.95)
    lathe(g, 0, 0, [(0.75, 28.9), (0.75, 29.2), (0.3, 29.3)], 8, LEAD, True, shade=0.9)
    alem(g, 0, 0, 29.3, 1.45, (1, 0, 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            turret(g, sx * 10.0, sy * 10.0, sx, sy)
    # ---- hünkâr wing: one long block along the road, two pavilions toward it; mouldings as layered boxes that
    # never overlap coplanar (the pavilion layers stop where the wing's layer of the same offset begins)
    def layer(dl, z0, z1, sw, skip_w, skip_p, shade=1.0):
        box(g, -WX - dl, WX + dl, WY0 - dl, WY1 + dl, z0, z1, sw, shade, skip=skip_w)
        for sx in (-1, 1):
            box(g, sx * (PX0 - dl), sx * (PX1 + dl), PY0 - dl, WY0 - dl, z0, z1, sw, shade, skip=("back",) + skip_p)
    layer(0.25, -0.4, 0.8, "stone", ("bottom",), ("bottom",))
    layer(0.0, 0.8, WZ2, "stone_light", ("bottom", "top"), ("bottom", "top"), 1.06)
    layer(0.2, WZ1 - 0.3, WZ1 + 0.1, "white", (), ())
    layer(0.35, WZ2, WZ2 + 0.45, "white", (), ())
    layer(0.65, WZ2 + 0.45, WZC, "white", (), ())
    layer(0.1, WZC, WZA, "stone_light", ("bottom",), ("bottom",))
    # low lead roofs behind the attic (photos 05 / 06): a long hip over the wing, a short one over each pavilion
    def hip(x0, x1, y0, y1, z, rise, along_x):
        r0 = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
        cx, cy, k = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2
        if along_x:
            r1 = [(x0 + k, cy - 0.05, z + rise), (x1 - k, cy - 0.05, z + rise), (x1 - k, cy + 0.05, z + rise),
                  (x0 + k, cy + 0.05, z + rise)]
        else:
            r1 = [(cx - 0.05, y0 + k, z + rise), (cx + 0.05, y0 + k, z + rise), (cx + 0.05, y1 - k, z + rise),
                  (cx - 0.05, y1 - k, z + rise)]
        g.prism(r0, r1, LEAD, caps=False, shade=0.95)
        g.face(r1, LEAD, (0, 0, 1), None, 1.0)
    hip(-WX + 0.15, WX - 0.15, WY0 + 0.15, WY1, WZA - 0.05, 1.5, True)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (PX0 + 0.15), sx * (PX1 - 0.15)))
        hip(x0, x1, PY0 + 0.15, WY0 + 1.2, WZA - 0.05, 1.3, True)
    # wing facades: (outward n, plane d, a-range, windows (centre x or y along the face), recess flag)
    fronts = []
    for s in (-1, 1):
        fronts.append(((0, -1), -WY0, [s * 21.6, s * 24.9], "end"))
        fronts.append(((0, -1), -PY0, [s * (13.7 + k) for k in (-3.9, -1.3, 1.3, 3.9)], "pav"))
        fronts.append(((s, 0), WX, [-20.0, -17.15, -14.3], "side"))
        fronts.append(((0, 1), WY1, [s * x for x in (14.6, 17.7, 20.8, 23.9)], "back"))
        fronts.append(((s, 0), PX1, [-27.6, -25.1], "pavside"))
        fronts.append(((-s, 0), -PX0, [-27.6, -25.1], "pavside"))
    for n, d, pos, kind in fronts:
        F = wall(n, d)
        for p in pos:
            if n[0] == 0:
                ac = fa(F, p, d * n[1])
            else:
                ac = fa(F, d * n[0], p)
            # ground floor behind iron lattice grilles, upper floor in white sashes with a cross (photos 03 / 11)
            opening(g, F, ac, 1.45, 1.6, 4.2, False, fw=0.2, depth=0.15, back=("atlas", "grille_sq"))
            fbox(g, F, ac - 0.25, ac + 0.25, 4.15, 4.6, 0.0, 0.2, "white")
            opening(g, F, ac, 1.45, 6.2, 9.0, False, fw=0.2, depth=0.15, back=("none",))
            glaze(g, F, ac, 1.45, 6.2, 9.0)
            pediment(g, F, ac, 2.25, 9.25, 0.55)
    # rusticated ground storey: shadow grooves on every wing face
    runs = [((0, -1), -WY0, -WX, -PX1), ((0, -1), -WY0, PX1, WX), ((0, -1), -WY0, -PX0, PX0), ((0, -1), -PY0, -PX1, -PX0),
            ((0, -1), -PY0, PX0, PX1), ((1, 0), WX, WY0, WY1), ((-1, 0), WX, WY0, WY1), ((0, 1), WY1, -WX, -H),
            ((0, 1), WY1, H, WX), ((1, 0), PX1, PY0, WY0), ((-1, 0), PX1, PY0, WY0), ((-1, 0), -PX0, PY0, WY0),
            ((1, 0), -PX0, PY0, WY0)]
    for n, d, c0, c1 in runs:
        F = wall(n, d)
        if n[0] == 0:
            a0, a1 = sorted((fa(F, c0, d * n[1]), fa(F, c1, d * n[1])))
        else:
            a0, a1 = sorted((fa(F, d * n[0], c0), fa(F, d * n[0], c1)))
        for k in range(7):
            z = 1.25 + k * 0.58
            quad(g, F, a0, a1, z, z + 0.07, 0.012, "stone_light", 0.7)
        for a in (a0, a1):  # corner pilasters
            aa = a + 0.35 if a == a0 else a - 0.35
            fbox(g, F, aa - 0.32, aa + 0.32, 0.8, WZ2, 0.0, 0.14, "white", skip=("back", "bottom", "top"))
    # recessed centre: the door under steps, arched windows below, five tall arched windows above
    F = wall((0, -1), -WY0)
    opening(g, F, 0.0, 2.4, 0.84, 3.9, True, fw=0.3, sill=0.0, depth=0.28, back=("sw", "wood_dark", 0.9))
    for s in (-1, 1):
        quad(g, F, s * 0.05 - 0.02, s * 0.05 + 0.02, 0.84, 3.9, 0.05, "black", 1.0)
        for ac in (s * 3.2, s * 6.4):
            opening(g, F, ac, 1.7, 1.4, 3.9, True, fw=0.2, depth=0.16, back=("atlas", "grille"))
    for ac in (-6.4, -3.2, 0.0, 3.2, 6.4):
        opening(g, F, ac, 1.8, 6.2, 8.75, True, fw=0.22, depth=0.18, back=("none",))
        glaze(g, F, ac, 1.8, 6.2, 8.75, True)
    for ac in (-4.8, -1.6, 1.6, 4.8):
        fbox(g, F, ac - 0.24, ac + 0.24, WZ1 + 0.1, WZ2, 0.0, 0.16, "white", skip=("back", "bottom", "top"))
    for k, (yy, y1, zz) in enumerate(((-23.5, WY0, 0.82), (-24.3, -23.5, 0.53), (-25.1, -24.3, 0.27))):
        box(g, -4.6, 4.6, yy, y1, -0.4, zz, "stone_light", 1.0 - 0.04 * k, skip=("bottom", "back"))
    for sx in (-1, 1):
        minaret(g, sx * MIN_X, MIN_Y)
    return g


def build_mosque_far():
    g = G()
    i = 0.08 / S
    box(g, -H + i, H - i, -H + i, H - i, 0.0, ZP - i, "white", skip=("bottom",))
    box(g, -WX + i, WX - i, WY0 + i, WY1 - i, 0.0, WZ2 - i, "stone_light", skip=("bottom",))
    for s in (-1, 1):   # pavilions reach 1 m into the wing so no far face lies on a visual one
        box(g, s * (PX0 + i), s * (PX1 - i), PY0 + i, WY0 + 1.0, 0.0, WZ2 - i, "stone_light", skip=("bottom",))
    lathe(g, 0, 0, [(8.6, ZP - i), (8.6, 22.2), (8.7, 22.72)], 8, "white", rot=PI / 8)
    prof = [(8.7 * math.cos(math.radians(p)), 22.72 + 6.0 * math.sin(math.radians(p))) for p in (0, 35, 65)] + [(0.0, 28.7)]
    lathe(g, 0, 0, prof, 8, LEAD, rot=PI / 8)
    for sx in (-1, 1):
        cx = sx * MIN_X
        box(g, cx - 1.45, cx + 1.45, MIN_Y - 1.45, MIN_Y + 1.45, WZ2 - 0.5, 15.1, "white", skip=("bottom",))
        lathe(g, cx, MIN_Y, [(0.62, 15.1), (0.58, 29.0), (0.58, 31.2), (0.44, 31.4), (0.42, 36.4)], 6, "white")
        lathe(g, cx, MIN_Y, [(0.5, 36.4), (0.0, 42.6)], 6, LEAD)
    return g


# ---------------------------------------------------------------- mosque site (true metres, anchor frame)
SIDEWALK_Y = -18.6
FENCE_X = 30.0
SEA_Y = 20.3


def fence_run(g, col, p0, p1, h=1.45, piers=True):
    """Low stone wall with a black cast-iron railing (atlas, two-sided) and stone piers at the ends / every ~6 m."""
    p0, p1 = Vector((p0[0], p0[1], 0)), Vector((p1[0], p1[1], 0))
    L = (p1 - p0).length
    d = (p1 - p0) / L
    ang = math.atan2(d.y, d.x)
    c = (p0 + p1) / 2
    obox(g, c, ang, L / 2, 0.24, 0.0, 0.55, "stone_light", 0.95)
    obox(g, c, ang, L / 2 + 0.02, 0.27, 0.55, 0.62, "white", 1.0)
    col.box((c.x, c.y), (d.x, d.y), L / 2, 0.3, -0.5, 0.62 + h)
    nseg = max(1, round(L / (h * 248 / 120)))
    seg = L / nseg
    for k in range(nseg):
        a = p0 + d * (k * seg)
        b = p0 + d * ((k + 1) * seg)
        lm_lib.lm_quad(g, [(a.x, a.y, 0.62), (b.x, b.y, 0.62), (b.x, b.y, 0.62 + h), (a.x, a.y, 0.62 + h)], SLOT,
                       RECT["railing"], 1.0, two_sided=True)
    if piers:
        npier = max(1, round(L / 6.0))
        for k in range(npier + 1):
            q = p0 + d * (L * k / npier)
            obox(g, (q.x, q.y), ang, 0.32, 0.32, 0.0, 2.15, "white", 1.0)
            obox(g, (q.x, q.y), ang, 0.4, 0.4, 2.15, 2.32, "white", 1.05)
            lathe(g, q.x, q.y, [(0.2, 2.32), (0.25, 2.5), (0.12, 2.68), (0.0, 2.75)], 6, "white", True)
            col.box((q.x, q.y), (d.x, d.y), 0.4, 0.4, -0.5, 2.3)


def kiosk(g, col, cx, cy):
    """The small octagonal domed kiosk at the sea corner: grilled arched windows, pilasters, lead dome."""
    R = 2.7
    lathe(g, cx, cy, [(R + 0.2, -0.1), (R + 0.2, 0.5), (R, 0.55)], 8, "stone", rot=PI / 8)
    lathe(g, cx, cy, [(R, 0.55), (R, 4.6)], 8, "white", rot=PI / 8)
    for i in range(8):
        a = 2 * PI * i / 8
        n = (math.cos(a), math.sin(a))
        apo = R * math.cos(PI / 8)
        F = Fr((cx + n[0] * apo, cy + n[1] * apo, 0.0), (-n[1], n[0], 0.0))
        opening(g, F, 0.0, 1.3, 0.9, 3.05, True, fw=0.16, depth=0.14, back=("atlas", "grille"), n=5)
        side = R * math.sin(PI / 8)
        fbox(g, F, side - 0.22, side + 0.02, 0.55, 4.6, 0.0, 0.12, "trim", skip=("back", "bottom", "top"))
        fbox(g, F, -side * 0.9, side * 0.9, 3.95, 4.45, 0.0, 0.06, "stone_light")
    lathe(g, cx, cy, [(R, 4.6), (R + 0.3, 4.75), (R + 0.3, 5.0), (R - 0.05, 5.1)], 8, "white", rot=PI / 8)
    prof = [(R - 0.05, 5.1), (R - 0.25, 5.75), (R - 0.85, 6.55), (R - 1.75, 7.05), (0.0, 7.2)]
    lathe(g, cx, cy, prof, 16, LEAD, True, shade=1.0)
    lead_ribs(g, cx, cy, prof[:-1], 16, w=0.05, lift=0.035, shade=0.95)
    alem(g, cx, cy, 7.15, 0.45)
    col.box((cx, cy), (1, 0), R, R, -0.5, 4.0)


def build_mosque_site(col):
    g = G(ao=True)
    # forecourt and the sea terrace in white marble, garden lawns, the hall's plinth path
    wy0 = HC + WY0 * S
    px0, px1, py0 = PX0 * S, PX1 * S, HC + PY0 * S
    hx, hy0, hy1 = (H + 0.35) * S, HC - H * S, HC + (H + 0.35) * S
    flat(g, [(-px0, SIDEWALK_Y), (px0, SIDEWALK_Y), (px0, wy0), (-px0, wy0)], 0.03, "stone_light", 1.02)
    flat(g, [(-hx - 0.6, hy1), (hx + 0.6, hy1), (hx + 0.6, SEA_Y), (-hx - 0.6, SEA_Y)], 0.03, "stone_light", 1.0)
    for s in (-1, 1):
        x0, x1 = sorted((s * (hx + 0.6), s * (FENCE_X - 0.5)))
        flat(g, [(x0, HC + WY1 * S + 0.4), (x1, HC + WY1 * S + 0.4), (x1, SEA_Y - 0.5), (x0, SEA_Y - 0.5)], 0.04, "plant", 0.95)
        x0, x1 = sorted((s * (WX * S + 0.6), s * (FENCE_X - 0.5)))
        flat(g, [(x0, SIDEWALK_Y + 0.6), (x1, SIDEWALK_Y + 0.6), (x1, HC + WY1 * S + 0.4), (x0, HC + WY1 * S + 0.4)], 0.04,
             "plant", 0.95)
        x0, x1 = sorted((s * (px1 + 0.5), s * (WX * S + 0.6)))
        flat(g, [(x0, SIDEWALK_Y + 0.6), (x1, SIDEWALK_Y + 0.6), (x1, wy0 - 0.4), (x0, wy0 - 0.4)], 0.04, "plant", 0.95)
        x0, x1 = sorted((s * (px0 + 0.4), s * (px1 + 0.5)))
        flat(g, [(x0, SIDEWALK_Y + 0.6), (x1, SIDEWALK_Y + 0.6), (x1, py0 - 0.3), (x0, py0 - 0.3)], 0.04, "plant", 0.95)
        # garden paths from the terrace along the hall sides
        x0, x1 = sorted((s * (hx + 0.6), s * (hx + 2.2)))
        flat(g, [(x0, HC + WY1 * S + 0.4), (x1, HC + WY1 * S + 0.4), (x1, SEA_Y - 0.5), (x0, SEA_Y - 0.5)], 0.055,
             "stone_light", 0.97)
    # fence: along the sidewalk with the main gate, and down both sides to the quay
    GX = 2.4
    for s in (-1, 1):
        fence_run(g, col, (s * (GX + 0.75), SIDEWALK_Y), (s * FENCE_X, SIDEWALK_Y))
        fence_run(g, col, (s * FENCE_X, SIDEWALK_Y), (s * FENCE_X, SEA_Y))
    # gate piers with lanterns; the marble plaque and the door-number plate on the road face of the right pier
    for s in (-1, 1):
        x = s * (GX + 0.0)
        box(g, x - 0.75, x + 0.75, SIDEWALK_Y - 0.45, SIDEWALK_Y + 0.45, 0.0, 3.0, "white")
        box(g, x - 0.85, x + 0.85, SIDEWALK_Y - 0.55, SIDEWALK_Y + 0.55, 0.0, 0.45, "stone", skip=())
        box(g, x - 0.9, x + 0.9, SIDEWALK_Y - 0.6, SIDEWALK_Y + 0.6, 3.0, 3.25, "white", skip=())
        if s < 0:
            fpic(g, Fr((x, SIDEWALK_Y - 0.45, 0.0), (1, 0, 0)), -0.6, 0.6, 0.65, 2.8, 0.03, "kpan", 0.5)
        col.box((x, SIDEWALK_Y), (1, 0), 0.9, 0.6, -0.5, 3.25)
        lamp_post(g, x, SIDEWALK_Y, 5.2, 1)
    Fp = Fr((GX, SIDEWALK_Y - 0.45, 0.0), (1, 0, 0))
    pw, ph = 1.28, 1.28 * 168 / 248
    lm_lib.lm_quad(g, [Fp.p(-pw / 2, 1.2, 0.04), Fp.p(pw / 2, 1.2, 0.04), Fp.p(pw / 2, 1.2 + ph, 0.04),
                       Fp.p(-pw / 2, 1.2 + ph, 0.04)], SLOT, RECT["plaque"])
    lm_lib.lm_quad(g, [Fp.p(-0.17, 2.12, 0.04), Fp.p(0.17, 2.12, 0.04), Fp.p(0.17, 2.46, 0.04), Fp.p(-0.17, 2.46, 0.04)],
                   SLOT, RECT["doorno"])
    for x in (-1.2, 0.0, 1.2):  # bollards across the gate
        lathe(g, x, SIDEWALK_Y - 0.1, [(0.11, 0.0), (0.1, 0.8), (0.12, 0.85), (0.0, 0.95)], 6, "black", shade=0.85)
        col.box((x, SIDEWALK_Y - 0.1), (1, 0), 0.14, 0.14, -0.5, 0.95)
    # Turkish flags on slanted wall brackets either side of the door (as on the wing and the hall in the photos)
    for sx in (-1, 1):
        x = sx * 2.0
        d = Vector((0.0, -math.cos(math.radians(30)), math.sin(math.radians(30))))
        p0 = Vector((x, wy0, 3.7))
        g.beam(tuple(p0), tuple(p0 + d * 2.25), 0.05, 0.05, "metal_light")
        g.sphere(tuple(p0 + d * 2.3), 0.07, 6, 4, "yellow")
        a, b = p0 + d * 0.5, p0 + d * 2.25
        h = (b - a).length * math.cos(math.radians(30)) * 100 / 152
        lm_lib.lm_quad(g, [tuple(a - UP * h), tuple(b - UP * h), tuple(b), tuple(a)], SLOT, RECT["flag"], two_sided=True)
    # gardens: broadleaf trees and cypresses at the sea corners (photos 05 / 16), shrubs along the fence
    for s in (-1, 1):
        card_tree(g, s * 13.8, 16.8, 6.8, 5.0, 0.4 * s)
        card_tree(g, s * 26.3, 4.2, 6.2, 4.6, 1.1 * s)
        if s > 0:
            cypress(g, s * 27.4, 14.0, 7.5, 0.85)
        cypress(g, s * 27.4, 9.0, 6.8, 0.8)
        cypress(g, s * 24.6, -13.8, 6.2, 0.75)
        cypress(g, s * 19.0, 4.5, 6.4, 0.8)
        for k in range(5):
            shrub(g, s * (17.2 + k * 2.5), SIDEWALK_Y + 1.05, 1.05, 0.55, 0.9 + 0.12 * (k % 2))
        for k in range(6):
            shrub(g, s * (FENCE_X - 1.0), -14.0 + k * 5.6, 0.55, 1.4, 0.95)
    kiosk(g, col, -24.6, 14.6)
    # the small-boat harbour beside the mosque (photo 05): moored fishing boats along the quay, a second row rafted outside
    for x, y, dy in ((-46.0, 24.1, 0.05), (-37.5, 24.0, -0.06), (34.5, 24.2, 0.04), (42.5, 24.1, -0.05), (38.0, 27.2, 0.08), (-41.0, 27.1, -0.04)):
        place_kit(g, "K_boat_moored", x, y, PI + dy, -1.35)
    # people: worshippers at the gate and the door, one on the sea terrace
    person(g, 1.0, -16.0, PI / 2, "fabric_blue", "black", bag="wood_mid")
    person(g, -0.7, -12.2, -PI / 2, "white", "metal")
    person(g, 5.2, SEA_Y - 0.6, PI, "green_dark", "khaki", skin="bread")
    for x, y in ((1.0, -16.0), (-0.7, -12.2), (5.2, SEA_Y - 0.6)):
        col.box((x, y), (1, 0), 0.3, 0.3, -0.5, 1.8)
    return g


# ---------------------------------------------------------------- clock tower
# Storeys from photos 03 / 04 / 06-10: a square platform with stairs and two-bowl marble fountains on its corners; the
# ground storey with fluted column pairs either side of the arched door (barometer dial in the arch); an ornament band
# of scroll-topped pedestals with rosettes, a marble crest between them (the Ottoman arms over the door, an empty medallion on the
# other faces); a first storey with column pairs round an arched window; a tall second storey with pilaster pairs; the
# balcony with rounded corners on a deep row of brackets; the clock storey with its carved middle bay; cornice, attic
# with hoods, the bell-shaped cupola and the weather vane. Stone is the palace atlas marble and the slot-6 carvings,
# tinted sand grey.
# The body is modelled on a 9.3 m ground storey (cornice) and scaled by TS round the platform top, so the storey
# proportions of photo 12 / 11 meet the real 8.5 m base and ~27 m height; the platform stays at real size.
ZPL = 1.02    # platform top
TS = 0.92
KW, KC, KD = "kule", "kulec", "kuled"                # tones: wall, carving, shade
WALL, CARVE, HI = "m:" + KW, "m:" + KC, "m:" + KC
Z_G1, Z_T1, Z_F0, Z_F1 = 7.0, 8.1, 9.8, 13.0
Z_S0, Z_S1, Z_B0, Z_C0, Z_C1 = 14.3, 18.35, 19.05, 19.3, 24.75
Z_AT = Z_C1 + 1.3      # attic top: the cupola drum starts here
SIDES = ((0, -1), (0, 1), (1, 0), (-1, 0))
LOC = pal.Fm((0.0, 0.0), (1.0, 0.0), -pal.Z0)       # palace helpers in the tower's local coordinates


def TOWER_FN(v):
    return CLOCK_FN((v[0] * TS, v[1] * TS, ZPL + (v[2] - ZPL) * TS))


def face_frame(n, d):
    """Palace frame on the face plane at distance d along n: +O out of the wall."""
    return pal.Fm((n[0] * d, n[1] * d), (n[1], -n[0]), -pal.Z0)


def kpic(g, F, A0, A1, z0, z1, O, key, tone=KC, shade=1.0, **kw):
    pal.pic(g, F, A0, A1, z0, z1, O, key, 1, tone=tone, shade=shade, **kw)


def ashlar(g, F, A0, A1, z0, z1, O=0.0, shade=1.0, u0=0.0):
    """Wall of mottled blocks, 4.4 m per picture, courses in step on every wall of a storey."""
    s = 4.4
    na, nz = max(1, math.ceil((A1 - A0) / s - 1e-6)), max(1, math.ceil((z1 - z0) / s - 1e-6))
    for i in range(na):
        for k in range(nz):
            a0, a1 = A0 + (A1 - A0) * i / na, A0 + (A1 - A0) * (i + 1) / na
            c0, c1 = z0 + (z1 - z0) * k / nz, z0 + (z1 - z0) * (k + 1) / nz
            w, h = (a1 - a0) / s, (c1 - c0) / s
            u = min(u0 if i % 2 == 0 else 1.0 - w - u0, 1.0 - w)
            pal.pic(g, F, a0, a1, c0, c1, O, "ashlar", 1, (max(0.0, u), 0.0, max(0.0, u) + w, h), shade=shade, tone=KW)


def ashlar_box(g, h, z0, z1, shade=1.0):
    for k, n in enumerate(SIDES):
        ashlar(g, face_frame(n, h), -h, h, z0, z1, 0.0, shade, 0.11 * k)


def fluted(g, F, A, O, r, z0, z1, cap):
    """Three-quarter column standing before a wall: fluted shaft, painted capital on its three visible faces."""
    n = 4
    ang = [PI * i / n for i in range(n + 1)]
    P = lambda rr, z, a: F.p(A + rr * math.cos(a), O + rr * math.sin(a), z)
    zt = z1 - cap
    for i in range(n):
        a0, a1 = ang[i], ang[i + 1]
        nr = F.v(math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2))
        u = (i % 2) * 0.5
        g.face([P(r * 1.35, z0, a0), P(r * 1.35, z0, a1), P(r, z0 + 0.3, a1), P(r, z0 + 0.3, a0)], CARVE, (nr[0], nr[1], 0.5), None, 1.0, True)
        pal.picture(g, [P(r, z0 + 0.3, a0), P(r, z0 + 0.3, a1), P(r * 0.88, zt + 0.1, a1), P(r * 0.88, zt + 0.1, a0)],
                    [(u, 0), (u + 0.5, 0), (u + 0.5, 1), (u, 1)], "flutes", nr, 1.0, True, tone=KC)
    q = r * 1.22
    for Fx in (F.sub(A, O + q), F.sub(A + q, O, -PI / 2), F.sub(A - q, O, PI / 2)):
        kpic(g, Fx, -q * 1.1, q * 1.1, zt, z1, 0.0, "capital")


def column_pairs(g, F, a_in, a_out, O, r, z0, z1, cap, ped, ped_o):
    """Column pairs either side of an opening on common pedestals (z0..ped) with sunk panels."""
    for s in (-1, 1):
        b0, b1 = sorted((s * (a_in - r * 1.75), s * (a_out + r * 1.75)))
        pal.box(g, F, b0, b1, 0.0, ped_o, z0, ped - 0.16, CARVE, 0.97, skip=("bot", "top", "-O"))
        pal.box(g, F, b0 - 0.06, b1 + 0.06, 0.0, ped_o + 0.07, ped - 0.16, ped, CARVE, 1.04, skip=("-O",))
        kpic(g, F, b0 + 0.05, b1 - 0.05, z0 + 0.12, ped - 0.2, ped_o + 0.02, "kpan")
        for a in (a_in, a_out):
            fluted(g, F, s * a, O, r, ped, z1, cap)


def stepped(hb, hp, a0, a1):
    """Entablature line of a storey: a square +-hb breaking forward to hp over the column pairs (|a| in a0..a1)."""
    one = [(-hb, hb), (-a1, hb), (-a1, hp), (-a0, hp), (-a0, hb), (a0, hb), (a0, hp), (a1, hp), (a1, hb)]
    out = []
    for k in range(4):
        out += one
        one = [(y, -x) for x, y in one]
    return out


def entablature(g, path, z, frieze, over=0.34, fascia=0.2):
    """Rosette frieze, bracketed soffit, cornice; returns the top."""
    z1 = z + frieze
    z2 = z1 + over * 0.55
    pal.sweep(g, LOC, path, [(0.0, z, 0.0, z1, "entab"), (0.0, z1, over, z2, "modil"), (over + 0.04, z2 - 0.02, over + 0.04, z2 + fascia, CARVE)], tone=KC)
    n = len(path)
    off = pal_offset(path, over + 0.04)
    pal.cap_poly(g, LOC, off, z2 + fascia, CARVE, True, 1.03)
    pal.cap_poly(g, LOC, path, z, CARVE, False, 0.6)
    return z2 + fascia


def pal_offset(path, d):
    """The path moved out by d with mitred corners (as pal.sweep draws it)."""
    n = len(path)
    P = [Vector(p) for p in path]
    nor = []
    for i in range(n):
        e = (P[(i + 1) % n] - P[i]).normalized()
        nor.append(Vector((-e.y, e.x)))
    return [tuple(P[i] + (nor[i - 1] + nor[i]) / (1 + nor[i - 1].dot(nor[i])) * d) for i in range(n)]


def pilaster_pairs(g, F, spans, z0, z1, o=0.15, cap=0.62):
    for s in (-1, 1):
        for a0, a1 in spans:
            b0, b1 = sorted((s * a0, s * a1))
            pal.box(g, F, b0, b1, 0.0, o, z0, z1, CARVE, 0.98, skip=("bot", "top", "-O"))
            kpic(g, F, b0 - 0.05, b1 + 0.05, z1 - cap, z1, o + 0.03, "capital")


def sash_window(g, F, w, z0, z1, wood="wood_dark"):
    """Square window: glass with its own sky gradient, brown sashes, a moulded frame."""
    h = w / 2
    zr = (z0, z1)
    pal.quadO(g, F, -h, h, z0, z1, 0.03, "glass", 1, 1.1, zr)
    zt = z0 + (z1 - z0) * 0.68
    for a0, a1, c0, c1 in ((-0.04, 0.04, z0, z1), (-h, h, zt - 0.05, zt + 0.05), (-h, -h + 0.09, z0, z1), (h - 0.09, h, z0, z1),
                           (-h, h, z1 - 0.09, z1), (-h, h, z0 + (zt - z0) / 2 - 0.02, z0 + (zt - z0) / 2 + 0.02)):
        pal.quadO(g, F, a0, a1, c0, c1, 0.05, wood, 1, 1.15)
    for a0, a1 in ((-h - 0.24, -h), (h, h + 0.24)):
        pal.box(g, F, a0, a1, 0.0, 0.2, z0 - 0.1, z1, CARVE, 1.0, skip=("bot", "top", "-O"))
    pal.box(g, F, -h - 0.24, h + 0.24, 0.0, 0.2, z1, z1 + 0.24, CARVE, 1.0, skip=("-O",))
    pal.box(g, F, -h - 0.34, h + 0.34, 0.0, 0.3, z0 - 0.24, z0, CARVE, 1.03, skip=("-O",))


def ground_opening(g, F, kind):
    """The arched door (land and sea sides) or window with the barometer dial in its head."""
    zs, r = 4.75, 1.0
    wood = {"door": "wood_red", "sea": "wood_red"}.get(kind, "wood_red")
    pts = [(-r, ZPL), (r, ZPL)] + pal.arch_pts(0.0, r, zs, 10, 0.0, PI)
    pal.polyO(g, F, pts, 0.03, "oxblood", 1, 1.1)
    if kind in ("door", "sea"):
        for a in (-0.49, 0.49):
            for z0, z1 in ((ZPL + 0.22, 2.0), (2.12, 3.1), (3.22, 4.12)):
                pal.box(g, F, a - 0.38, a + 0.38, 0.03, 0.09, z0, z1, "oxblood", 1.45, skip=("-O",))
                pal.box(g, F, a - 0.24, a + 0.24, 0.09, 0.12, z0 + 0.14, z1 - 0.14, "oxblood", 1.15, skip=("-O",))
        pal.quadO(g, F, -0.02, 0.02, ZPL, 4.2, 0.1, "black")
        pal.box(g, F, 0.08, 0.14, 0.09, 0.2, 2.02, 2.1, "yellow", 1.0, skip=())
    else:
        pal.box(g, F, -0.92, 0.92, 0.03, 0.09, ZPL, ZPL + 0.75, "oxblood", 1.3, skip=("-O",))
        for a0, a1 in ((-0.86, -0.32), (-0.24, 0.24), (0.32, 0.86)):
            for z0, z1 in ((ZPL + 0.9, 2.95), (3.07, 4.15)):
                pal.quadO(g, F, a0, a1, z0, z1, 0.06, "glass", 1, 1.0, (z0, z1))
    pal.box(g, F, -r, r, 0.03, 0.16, 4.2, 4.42, CARVE, 1.0, skip=("-O",))
    kpic(g, F, -0.5, 0.5, 4.5, 5.5, 0.07, "baro", "white")
    # stone frame: jambs and an archivolt, then the carved surround behind the columns
    for s in (-1, 1):
        a0, a1 = sorted((s * r, s * (r + 0.26)))
        pal.box(g, F, a0, a1, 0.0, 0.24, ZPL, zs, CARVE, 1.0, skip=("bot", "top", "-O"))
        a0, a1 = sorted((s * (r - 0.02), s * (r + 0.36)))
        pal.box(g, F, a0, a1, 0.0, 0.3, zs - 0.14, zs + 0.02, CARVE, 1.04, skip=("-O",))
    archivolt(g, F, 0.0, zs, r, r + 0.26, 0.24, 10)
    k = r / 30.0
    kpic(g, F, -58 * k, 58 * k, zs, zs + 66 * k, 0.08, "karch")
    pal.box(g, F, -0.2, 0.2, 0.0, 0.36, zs + r - 0.02, zs + r + 0.5, CARVE, 1.05, skip=("-O",))


def archivolt(g, F, c, zs, r0, r1, o, n):
    A, B = pal.arch_pts(c, r0, zs, n), pal.arch_pts(c, r1, zs, n)
    for i in range(n):
        m = PI - PI * (i + 0.5) / n
        rad = F.v(math.cos(m), 0.0, math.sin(m))
        pal.polyO(g, F, [A[i], A[i + 1], B[i + 1], B[i]], o, CARVE, 1, 1.02)
        for p, q, s, sh in ((A[i], A[i + 1], -1, 0.8), (B[i], B[i + 1], 1, 0.95)):
            g.face([F.p(p[0], 0.03, p[1]), F.p(q[0], 0.03, q[1]), F.p(q[0], o, q[1]), F.p(p[0], o, p[1])], CARVE,
                   tuple(s * v for v in rad), None, sh)


def tower_face(g, n, kind):
    """One face of the clock tower, n outward (2D). kind: 'door' (road, land side), 'sea', 'win'."""
    # ground storey
    F = face_frame(n, 3.6)
    column_pairs(g, F, 1.75, 2.45, 0.40, 0.25, ZPL, Z_G1, 0.68, ZPL + 1.45, 0.80)
    ground_opening(g, F, kind)
    for s in (-1, 1):       # the narrow corner walls carry a tall relief
        kpic(g, F, s * 3.24 - 0.19, s * 3.24 + 0.19, 4.7, 6.45, 0.03, "relief")
        pal.box(g, F, *sorted((s * 2.95, s * 3.6)), 0.0, 0.07, 4.4, 4.58, CARVE, 1.03, skip=("-O",))
    # ornament band: pedestals under the first-storey columns, the marble crest between them
    F = face_frame(n, 3.3)
    for s in (-1, 1):
        a = s * 2.1
        zb, w = Z_T1 - 0.1, 1.3
        pal.box(g, F, a - 0.5, a + 0.5, 0.0, 0.86, zb, zb + 1.18, CARVE, 0.96, skip=("bot", "-O"))
        pal.box(g, F, a - 0.32, a + 0.32, 0.0, 0.80, zb + 1.18, zb + 1.62, CARVE, 0.94, skip=("bot", "-O"))
        kpic(g, F, a - w / 2, a + w / 2, zb, zb + w * 84 / 56, 0.90, "kconsole", two=True)
        pal.vase(g, F, a, 0.56, zb + w * 84 / 56 - 0.05, 0.62, 6, sw=CARVE)
        for sd in (-1, 1):      # carved flanks
            Fs = F.sub(a + sd * 0.51, 0.43, -sd * PI / 2)
            kpic(g, Fs, -0.40, 0.40, zb + 0.1, zb + 1.1, 0.0, "kpan", crop=(0.0, 0.0, 0.5, 1.0))
    pal.box(g, F, -1.35, 1.35, 0.0, 0.62, Z_T1 - 0.1, Z_T1 + 0.45, CARVE, 0.94, skip=("bot", "-O"))
    pal.box(g, F, -1.42, 1.42, 0.0, 0.70, Z_T1 + 0.45, Z_T1 + 0.56, CARVE, 1.04, skip=("-O",))
    kpic(g, F, -1.18, 1.18, Z_T1 + 0.56, Z_T1 + 0.56 + 2.36 * 60 / 96, 0.52, "karma" if kind == "door" else "kcrest", "white", two=True)
    # first storey: column pairs, the arched window between small columns
    F = face_frame(n, 3.2)
    column_pairs(g, F, 1.8, 2.4, 0.30, 0.19, Z_F0, Z_F1, 0.55, Z_F0 + 0.75, 0.62)
    zs, r = 11.55, 0.675
    pts = [(-r, Z_F0), (r, Z_F0)] + pal.arch_pts(0.0, r, zs, 8, 0.0, PI)
    pal.polyO(g, F, pts, 0.03, "glass", 1, 1.1, (Z_F0, zs + r))
    for a0, a1, c0, c1 in ((-0.04, 0.04, Z_F0, zs), (-r, r, zs - 0.07, zs + 0.07), (-r, r, 10.55, 10.63), (-r, -r + 0.08, Z_F0, zs), (r - 0.08, r, Z_F0, zs)):
        pal.quadO(g, F, a0, a1, c0, c1, 0.05, "wood_dark", 1, 1.15)
    archivolt(g, F, 0.0, zs, r, r + 0.2, 0.18, 8)
    k = r / 30.0
    kpic(g, F, -58 * k, 58 * k, zs, zs + 66 * k, 0.08, "karch")
    for s in (-1, 1):
        pal.shaft3(g, F, s * 0.86, Z_F0, zs - 0.5, 0.11, KC)
        kpic(g, F, s * 0.86 - 0.17, s * 0.86 + 0.17, zs - 0.52, zs - 0.16, 0.15, "capital")
        pal.box(g, F, *sorted((s * (r - 0.01), s * 1.55)), 0.0, 0.2, zs - 0.16, zs, CARVE, 1.03, skip=("-O",))
    # pediment zone: a carved hood over the window axis, stepped blocks with finials over the column pairs
    F = face_frame(n, 3.1)
    zc = Z_F1 + 0.79
    pal.hood(g, F, 0.0, 1.38, zc, 1.12, 0.0, 0.24, 0.62, 6, tone=KC)
    kpic(g, F, -0.52, 0.52, zc + 0.02, zc + 0.98, 0.42, "cartouche", two=True)
    for s in (-1, 1):
        a = s * 2.1
        pal.box(g, F, a - 0.62, a + 0.62, 0.0, 0.62, zc, zc + 0.62, CARVE, 0.98, skip=("bot", "-O"))
        kpic(g, F, a - 0.55, a + 0.55, zc + 0.06, zc + 0.56, 0.64, "kpan")
        pal.box(g, F, a - 0.70, a + 0.70, 0.0, 0.70, zc + 0.62, zc + 0.74, CARVE, 1.04, skip=("-O",))
        pal.vase(g, F, a, 0.36, zc + 0.74, 0.55, 6, sw=CARVE)
    # second storey: pilaster pairs, the tall window under a bracketed cornice with a crest
    pilaster_pairs(g, F, ((1.72, 2.2), (2.42, 2.9)), Z_S0, Z_S1)
    sash_window(g, F, 1.35, 15.2, 17.0)
    pal.box(g, F, -1.12, 1.12, 0.0, 0.42, 17.42, 17.6, CARVE, 1.04, skip=("-O",))
    for s in (-1, 1):
        pal.box(g, F, s * 0.98 - 0.1, s * 0.98 + 0.1, 0.0, 0.34, 16.7, 17.42, CARVE, 0.98, skip=("-O", "top"))
    kpic(g, F, -0.8, 0.8, 17.6, 17.6 + 1.6 * 36 / 84, 0.2, "tymp", two=True)
    # clock storey
    F = face_frame(n, 2.95)
    pilaster_pairs(g, F, ((1.5, 1.95), (2.2, 2.7)), Z_C0, Z_C1 - 0.7)
    zt = Z_C1 - 0.7
    kpic(g, F, -1.3, 1.3, zt - 4.8, zt, 0.05, "kpanel")
    zd = zt - 101 / 50
    kpic(g, F, -1.07, 1.07, zd - 1.07, zd + 1.07, 0.09, "dial", "white")
    m = 20
    for i in range(m):          # the moulded ring stands proud of the dial
        a0, a1 = 2 * PI * i / m, 2 * PI * (i + 1) / m
        am = (a0 + a1) / 2
        P = lambda rr, o, a: F.p(rr * math.cos(a), o, zd + rr * math.sin(a))
        g.face([P(1.07, 0.06, a0), P(1.07, 0.06, a1), P(1.13, 0.24, a1), P(1.13, 0.24, a0)], CARVE, F.v(-math.cos(am), 0.4, -math.sin(am)), None, 0.86, True)
        g.face([P(1.13, 0.24, a0), P(1.13, 0.24, a1), P(1.27, 0.05, a1), P(1.27, 0.05, a0)], CARVE, F.v(math.cos(am), 0.8, math.sin(am)), None, 1.03, True)
    ko = 0.34                   # the keystone again as a real block in front of its picture
    kz0, kz1 = zt - 47 / 50, zt - 5 / 50
    kpic(g, F, -0.27, 0.27, kz0, kz1, ko, "kpanel", crop=(51.5 / 130, 1 - 47 / 240, 78.5 / 130, 1 - 5 / 240))
    for s in (-1, 1):
        g.face([F.p(s * 0.27, 0.05, kz0), F.p(s * 0.27, ko, kz0), F.p(s * 0.27, ko, kz1), F.p(s * 0.27, 0.05, kz1)], CARVE, F.v(s, 0), None, 0.92)
    g.face([F.p(-0.27, 0.05, kz0), F.p(0.27, 0.05, kz0), F.p(0.27, ko, kz0), F.p(-0.27, ko, kz0)], CARVE, F.v(0, 0, -1), None, 0.7)
    # frieze: small dark openings between brackets under the cornice
    pal.box(g, F, -2.99, 2.99, 0.0, 0.04, zt, Z_C1 + 0.02, CARVE, 0.98, skip=("-O",))
    for a in (-1.05, -0.35, 0.35, 1.05):
        pal.quadO(g, F, a - 0.17, a + 0.17, zt + 0.16, zt + 0.5, 0.07, "black", 1, 0.9)
    for a in (-2.72, -2.2, -1.72, -1.4, -0.7, 0.0, 0.7, 1.4, 1.72, 2.2, 2.72):
        pal.box(g, F, a - 0.1, a + 0.1, 0.0, 0.26, zt + 0.04, Z_C1, CARVE, 1.0, skip=("-O", "top"))
    # the hood that breaks the attic in front of the cupola, with its cartouche (photo 07)
    F = face_frame(n, 2.9)
    zh = Z_C1 + 0.62
    pal.hood(g, F, 0.0, 1.75, zh, 1.35, -0.1, 0.30, 0.62, 8, tone=KC)
    kpic(g, F, -0.62, 0.62, zh + 0.12, zh + 1.62, 0.56, "cartouche", two=True)
    pal.polyO(g, F, [(-1.7, zh), (1.7, zh)] + pal.arch_pts(0.0, 1.6, zh - 0.45, 8, 0.32, PI - 0.32), -0.45, CARVE, -1, 0.85)


def balcony(g):
    """Rounded corners on a deep row of brackets, a carved parapet with small finials (photos 06, 07)."""
    path = pal.rounded_path(3.22, 0.36)
    pal.sweep(g, LOC, path, [(0.0, Z_S1, 0.0, Z_S1 + 0.3, CARVE), (0.0, Z_S1 + 0.3, 0.20, Z_S1 + 0.42, CARVE)])
    zb = Z_S1 + 0.42
    slab = pal_offset(path, 0.62)
    pal.sweep(g, LOC, path, [(0.62, Z_B0 - 0.04, 0.62, Z_C0 - 0.10, CARVE), (0.70, Z_C0 - 0.10, 0.70, Z_C0, CARVE)])
    pal.cap_poly(g, LOC, slab, Z_B0 - 0.04, CARVE, False, 0.62)
    pal.cap_poly(g, LOC, pal_offset(path, 0.70), Z_C0, CARVE, True, 0.95)
    pal.sweep(g, LOC, path, [(0.20, zb, 0.20, Z_B0 - 0.04, CARVE)], shade=0.8)
    # brackets: eleven a side, two round each corner
    P = [Vector(p) for p in path]
    spots = []
    for k, n in enumerate(SIDES):
        F = face_frame(n, 3.22)
        spots += [(F, -2.75 + 5.5 * i / 10) for i in range(11)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            for t in (PI / 8, 3 * PI / 8):
                d = Vector((sx * math.cos(t), sy * math.sin(t)))
                c = Vector((sx * 2.86, sy * 2.86)) + d * 0.36
                spots.append((pal.Fm(c, (d.y, -d.x), -pal.Z0), 0.0))
    for F, a in spots:
        w = 0.105
        z1 = Z_B0 - 0.04
        prof = [(0.0, zb - 0.32), (0.26, zb - 0.22), (0.55, z1 - 0.12), (0.55, z1)]
        for (o0, z0), (o1, zz) in zip(prof, prof[1:]):
            g.face([F.p(a - w, o0, z0), F.p(a + w, o0, z0), F.p(a + w, o1, zz), F.p(a - w, o1, zz)], CARVE, F.v(0, zz - z0, -(o1 - o0)), None, 1.0)
        for s in (-1, 1):
            g.face([F.p(a + s * w, o, z) for o, z in prof] + [F.p(a + s * w, 0.0, z1)], CARVE, F.v(s, 0), None, 0.88)
    # parapet
    zt = Z_C0 + 0.92
    rail = pal_offset(path, 0.52)
    n = len(rail)
    for i in range(n):
        a, b = Vector(rail[i]), Vector(rail[(i + 1) % n])
        L = (b - a).length
        F = pal.Fm(a, b - a, -pal.Z0)
        if L > 2.0:
            for k in range(2):
                a0, a1 = L * k / 2, L * (k + 1) / 2
                kpic(g, F, a0, a1, Z_C0, zt, 0.0, "kbalc", two=True)
        else:
            kpic(g, F, 0.0, L, Z_C0, zt, 0.0, "kbalc", crop=(0.02 + 0.09 * (i % 4 % 3), 0, 0.11 + 0.09 * (i % 4 % 3), 1), two=True)
    pal.sweep(g, LOC, rail, [(0.10, zt, 0.10, zt + 0.12, CARVE), (-0.10, zt + 0.12, -0.10, zt, CARVE)])
    pal.sweep(g, LOC, rail, [(0.10, zt + 0.12, -0.10, zt + 0.12, CARVE)], shade=1.04)
    for n_ in SIDES:
        F = face_frame(n_, 3.22 + 0.52)
        for a in (-2.86, -0.95, 0.95, 2.86):
            pal.box(g, F, a - 0.14, a + 0.14, -0.14, 0.13, Z_C0, zt + 0.18, CARVE, 1.0, skip=("bot",))
            pal.vase(g, F, a, 0.0, zt + 0.18, 0.36, 5, sw=CARVE)


def build_clock():
    """The tower body above the platform, modelled on the 9.3 m base (TOWER_FN scales it by TS)."""
    g = pal.MG(ao=True)
    g.zr = (-1.0, 31.0)
    ashlar_box(g, 3.6, ZPL, Z_G1)
    zt = entablature(g, stepped(3.72, 4.42, 1.28, 2.92), Z_G1, 0.55)
    ashlar_box(g, 3.3, zt - 0.02, Z_F0)
    pal.sweep(g, LOC, pal.rect_path(-3.3, 3.3, -3.3, 3.3), [(0.08, Z_F0 - 0.14, 0.08, Z_F0, CARVE)])
    pal.cap_poly(g, LOC, pal.rect_path(-3.38, 3.38, -3.38, 3.38), Z_F0, CARVE)
    for sx in (-1, 1):
        for sy in (-1, 1):
            pal.box(g, LOC, *sorted((sx * 2.95, sx * 3.72)), *sorted((sy * 2.95, sy * 3.72)), zt - 0.02, Z_F0 - 0.3, CARVE, 0.96)
            pal.vase(g, LOC, sx * 3.34, sy * 3.34, Z_F0 - 0.3, 0.7, 6, sw=CARVE)
    ashlar_box(g, 3.2, Z_F0, Z_F1)
    entablature(g, stepped(3.34, 3.86, 1.44, 2.76), Z_F1, 0.42, 0.26, 0.17)
    ashlar_box(g, 3.1, Z_F1 + 0.72, Z_S1)
    for n in SIDES:                 # moulded foot of the second storey
        F = face_frame(n, 3.1)
        for s in (-1, 1):
            pal.box(g, F, *sorted((s * 1.4, s * (3.22 if n[0] else 3.1))), 0.0, 0.12, Z_S0 + 0.3, Z_S0 + 0.62, CARVE, 1.0, skip=("-O",))
    balcony(g)
    ashlar_box(g, 2.95, Z_C0, Z_C1 + 0.02)
    for n in SIDES:
        tower_face(g, n, {(0, -1): "door", (0, 1): "sea"}.get(n, "win"))
    # cornice, attic with corner dies
    sq = pal.rect_path(-2.98, 2.98, -2.98, 2.98)
    pal.sweep(g, LOC, sq, [(0.0, Z_C1, 0.52, Z_C1 + 0.3, "modil"), (0.56, Z_C1 + 0.28, 0.56, Z_C1 + 0.5, CARVE), (0.64, Z_C1 + 0.5, 0.64, Z_C1 + 0.62, CARVE)], tone=KC)
    pal.cap_poly(g, LOC, pal_offset(sq, 0.64), Z_C1 + 0.62, CARVE, True, 0.98)
    pal.cap_poly(g, LOC, pal_offset(sq, 0.64), Z_C1 + 0.5, CARVE, False, 0.7)
    ashlar_box(g, 2.75, Z_C1 + 0.62, Z_AT)
    pal.cap_poly(g, LOC, pal.rect_path(-2.9, 2.9, -2.9, 2.9), Z_AT, CARVE)
    pal.sweep(g, LOC, pal.rect_path(-2.75, 2.75, -2.75, 2.75), [(0.15, Z_AT - 0.16, 0.15, Z_AT, CARVE)])
    for sx in (-1, 1):
        for sy in (-1, 1):
            pal.box(g, LOC, *sorted((sx * 2.36, sx * 3.12)), *sorted((sy * 2.36, sy * 3.12)), Z_C1 + 0.62, Z_AT + 0.16, CARVE)
            pal.box(g, LOC, *sorted((sx * 2.28, sx * 3.20)), *sorted((sy * 2.28, sy * 3.20)), Z_AT + 0.16, Z_AT + 0.3, CARVE, 1.04, skip=())
            pal.vase(g, LOC, sx * 2.74, sy * 2.74, Z_AT + 0.3, 0.72, 6, sw=CARVE)
            for x, y in ((sx * 1.98, sy * 2.72), (sx * 2.72, sy * 1.98)):
                pal.vase(g, LOC, x, y, Z_AT, 0.46, 5, sw=CARVE)
    cupola(g)
    return g


def cupola(g):
    """Photos 07 / 11: a swelling octagonal cushion, a waisted neck flaring to a cornice with shells, the ribbed bell
    roof, a small lantern and the weather vane."""
    q = PI / 8
    lathe(g, 0, 0, [(2.05, Z_AT), (2.05, Z_AT + 0.35)], 8, WALL, rot=q, shade=0.90)
    lathe(g, 0, 0, [(2.05, Z_AT + 0.35), (2.38, Z_AT + 0.48), (2.48, Z_AT + 0.72), (2.36, Z_AT + 0.98), (2.0, Z_AT + 1.10), (1.55, Z_AT + 1.12)], 16, CARVE, True,
          rot=q, shade=1.0)
    z = Z_AT + 1.10
    lathe(g, 0, 0, [(1.90, z - 0.04), (1.58, z + 0.30), (1.48, z + 0.62), (1.60, z + 0.95), (1.98, z + 1.18)], 8, WALL, False, rot=q, shade=0.96)
    lathe(g, 0, 0, [(1.98, z + 1.18), (2.14, z + 1.22), (2.14, z + 1.42), (1.90, z + 1.46)], 8, CARVE, rot=q, shade=1.05)
    for k in range(8):
        a = PI / 4 * k
        n = (math.cos(a), math.sin(a))
        kpic(g, face_frame(n, 2.02), -0.55, 0.55, z + 1.40, z + 1.95, 0.0, "shell", two=True)
        kpic(g, face_frame(n, 1.62), -0.34, 0.34, z + 0.30, z + 0.98, 0.0, "rosette")
    zr = z + 1.46
    bell = [(1.80, zr), (1.72, zr + 0.30), (1.46, zr + 0.66), (1.06, zr + 0.98), (0.66, zr + 1.22), (0.52, zr + 1.46)]
    lathe(g, 0, 0, bell, 16, CARVE, True, rot=q, shade=0.92)
    for k in range(8):      # carved ribs on the bell
        a = q + PI / 4 * k
        d = Vector((math.cos(a), math.sin(a), 0.0))
        t = Vector((-d.y, d.x, 0.0))
        for (r0, z0), (r1, z1) in zip(bell, bell[1:]):
            nr = Vector((d.x * (z1 - z0), d.y * (z1 - z0), r0 - r1)).normalized()
            c0, c1 = d * r0 + UP * z0, d * r1 + UP * z1
            w0, w1 = 0.05 + r0 * 0.05, 0.05 + r1 * 0.05
            for s in (-1, 1):
                g.face([tuple(c0 + t * s * w0 * 1.7), tuple(c0 + nr * 0.10), tuple(c1 + nr * 0.10), tuple(c1 + t * s * w1 * 1.7)], HI,
                       tuple(nr + t * s * 0.7), None, 1.02)
    zl = zr + 1.46
    lathe(g, 0, 0, [(0.52, zl), (0.60, zl + 0.05), (0.60, zl + 0.16), (0.40, zl + 0.18)], 8, CARVE, rot=q)
    lathe(g, 0, 0, [(0.40, zl + 0.18), (0.38, zl + 0.72)], 8, CARVE, rot=q, shade=0.98)
    for k in range(4):
        a = PI / 2 * k
        n = (math.cos(a), math.sin(a))
        F = Fr((n[0] * 0.38, n[1] * 0.38, 0.0), (-n[1], n[0], 0.0))
        quad(g, F, -0.09, 0.09, zl + 0.26, zl + 0.62, 0.02, "metal", 0.9)
    lathe(g, 0, 0, [(0.38, zl + 0.72), (0.56, zl + 0.78), (0.56, zl + 0.88), (0.40, zl + 0.96), (0.20, zl + 1.16), (0.0, zl + 1.34)], 8, CARVE,
          True, rot=q)
    zt = zl + 1.30
    # weather vane: mast, compass arms with N / S / E / W set to the real compass, the pointer, a gilt ball
    lathe(g, 0, 0, [(0.04, zt - 0.1), (0.04, zt + 1.9)], 4, "black")
    za = zt + 0.7
    for letter, world in (("N", 90.0), ("S", 270.0), ("E", 0.0), ("W", 180.0)):
        a = math.radians(world - C_YAW)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        g.beam((0.0, 0.0, za), tuple(d * 0.62 + UP * za), 0.03, 0.03, "black")
        nf = Vector((d.y, -d.x, 0.0)) * 0.003      # the back copy sits 3 mm behind the front (see back_face)
        lm_lib.text_faces(g, letter, tuple(d * 0.82 + UP * za), tuple(d), (0, 0, 1), 0.3, "black")
        lm_lib.text_faces(g, letter, tuple(d * 0.82 + UP * za - nf), tuple(-d), (0, 0, 1), 0.3, "black")
    g.beam((-0.75, 0.0, zt + 1.3), (0.6, 0.0, zt + 1.3), 0.04, 0.04, "black")
    for pts in ([(0.6, 0.0, zt + 1.15), (0.98, 0.0, zt + 1.3), (0.6, 0.0, zt + 1.45)],    # arrow head, tail fin
                [(-0.82, 0.0, zt + 1.3), (-0.5, 0.0, zt + 1.3), (-0.6, 0.0, zt + 1.6), (-0.92, 0.0, zt + 1.6)]):
        g.face(pts, "black", (0, 1, 0), None, 1.0)
        back_face(g, pts, "black", (0, 1, 0), 1.0)
    g.sphere((0.0, 0.0, zt + 1.95), 0.08, 6, 4, "yellow")


def fountain(g, x, y, z):
    """Marble fountain on a corner of the platform (photo 03): carved drum, two shell-edged bowls, a cone finial."""
    M = "m:white"
    lathe(g, x, y, [(0.50, z), (0.50, z + 0.10), (0.36, z + 0.20), (0.30, z + 0.42), (0.36, z + 0.60), (0.24, z + 0.70)], 8, M, False, 0.93, rot=PI / 8)
    for k in range(4):
        a = PI / 2 * k
        n = (math.cos(a), math.sin(a))
        kpic(g, pal.Fm((x + n[0] * 0.345, y + n[1] * 0.345), (n[1], -n[0]), -pal.Z0), -0.17, 0.17, z + 0.16, z + 0.60, 0.0, "shell", "white", two=True)
    pal.scalloped(g, x, y, [(0.24, z + 0.70), (0.72, z + 0.82), (1.02, z + 1.04), (1.02, z + 1.12), (0.86, z + 1.10)], 8, M)
    g.face([(x + 0.88 * math.cos(2 * PI * i / 12), y + 0.88 * math.sin(2 * PI * i / 12), z + 1.05) for i in range(12)], "sea", (0, 0, 1), None, 1.05)
    lathe(g, x, y, [(0.20, z + 1.04), (0.12, z + 1.20), (0.10, z + 1.48), (0.15, z + 1.60)], 6, M, True)
    pal.scalloped(g, x, y, [(0.13, z + 1.58), (0.36, z + 1.66), (0.54, z + 1.82), (0.54, z + 1.88), (0.42, z + 1.86)], 6, M)
    g.face([(x + 0.45 * math.cos(2 * PI * i / 8), y + 0.45 * math.sin(2 * PI * i / 8), z + 1.83) for i in range(8)], "sea", (0, 0, 1), None, 1.05)
    lathe(g, x, y, [(0.10, z + 1.82), (0.08, z + 2.02), (0.17, z + 2.10), (0.21, z + 2.26), (0.15, z + 2.48), (0.0, z + 2.68)], 8, M, True, 0.86)


STAIR = 2.6      # half width of the platform stairs


def build_clock_platform(col):
    """Platform (real size): a panelled square with a two-bowl fountain on each corner and six steps on every side."""
    g = pal.MG(ao=True)
    g.zr = (-1.0, 31.0)
    a = 4.4
    # floor: the square less the four stair notches
    for x0, x1, y0, y1 in ((-a, a, -a, a), (-6.0, -a, STAIR, 6.0), (-6.0, -a, -6.0, -STAIR), (a, 6.0, STAIR, 6.0), (a, 6.0, -6.0, -STAIR),
                           (-a, -STAIR, a, 6.0), (STAIR, a, a, 6.0), (-a, -STAIR, -6.0, -a), (STAIR, a, -6.0, -a)):
        g.face([(x0, y0, ZPL), (x1, y0, ZPL), (x1, y1, ZPL), (x0, y1, ZPL)], CARVE, (0, 0, 1), None, 0.94)
    for n in SIDES:
        F = face_frame(n, 6.0)
        for s in (-1, 1):
            a0, a1 = sorted((s * STAIR, s * 6.0))
            pal.quadO(g, F, a0, a1, -0.3, ZPL - 0.12, 0.0, WALL, 1, 0.95)
            kpic(g, F, a0 + 0.10, (a0 + a1) / 2 - 0.05, 0.14, ZPL - 0.2, 0.03, "kpan", KW)
            kpic(g, F, (a0 + a1) / 2 + 0.05, a1 - 0.10, 0.14, ZPL - 0.2, 0.03, "kpan", KW)
            # copings: two opposite sides own the corners, both reach 3 cm over the cheek of the stair
            c0, c1 = sorted((s * (STAIR - 0.03), s * (6.07 if n[0] else 5.7)))
            pal.box(g, F, c0, c1, -0.3, 0.07, ZPL - 0.12, ZPL + 0.04, CARVE, 1.04, skip=("-O",))
            pal.box(g, F, *sorted((s * STAIR, s * (6.10 if n[0] else 6.0))), 0.0, 0.10, -0.3, 0.12, CARVE, 0.96, skip=("-O", "bot"))
            # cheek wall beside the steps
            g.face([F.p(s * STAIR, 0.0, -0.3), F.p(s * STAIR, -1.6, -0.3), F.p(s * STAIR, -1.6, ZPL), F.p(s * STAIR, 0.0, ZPL)], WALL, F.v(-s, 0), None, 0.9)
        for k in range(6):
            o0, o1 = -k * 0.267, -(k + 1) * 0.267
            z0, z1 = k * ZPL / 6, (k + 1) * ZPL / 6
            pal.quadO(g, F, -STAIR, STAIR, z0 - (0.3 if k == 0 else 0.0), z1, o0, CARVE, 1, 0.84)
            g.face([F.p(-STAIR, o0, z1), F.p(STAIR, o0, z1), F.p(STAIR, o1, z1), F.p(-STAIR, o1, z1)], CARVE, (0, 0, 1), None, 1.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            fountain(g, sx * 4.92, sy * 4.92, ZPL)
    col.box((0.0, 0.0), (1, 0), 6.0, 6.0, -0.5, ZPL)
    col.box((0.0, 0.0), (1, 0), 4.0, 4.0, ZPL - 0.2, 9.0)
    return g


def build_clock_far():
    """Stacked boxes ~8 cm inside each storey (before TS); every far top sits between visual horizontal faces."""
    g = pal.MG()
    for h, z0, z1 in ((3.52, ZPL + 0.05, Z_G1 + 0.5), (3.22, Z_G1 + 0.5, Z_F0 - 0.1), (3.12, Z_F0 - 0.1, Z_F1 + 0.35), (3.02, Z_F1 + 0.35, Z_S1 + 0.2),
                      (2.87, Z_S1 + 0.2, Z_C1 + 0.45), (2.67, Z_C1 + 0.45, Z_AT - 0.1)):
        box(g, -h, h, -h, h, z0, z1, WALL, 0.97, skip=("bottom",))
    lathe(g, 0, 0, [(1.95, Z_AT - 0.1), (1.95, Z_AT + 1.0), (1.40, Z_AT + 1.5), (1.86, Z_AT + 2.5), (1.30, Z_AT + 3.25), (0.35, Z_AT + 3.95),
                    (0.0, Z_AT + 5.1)], 8, WALL, rot=PI / 8)
    return g


def build_clock_plaza(col):
    g = pal.MG(ao=True)
    # paving pattern: an octagonal "carpet" of light stone bands round the tower, radial bands to the stairs
    for r0, r1 in ((9.0, 9.45), (10.6, 11.2)):
        for i in range(8):
            a0, a1 = PI / 8 + 2 * PI * i / 8, PI / 8 + 2 * PI * (i + 1) / 8
            k0, k1 = 1.0 / math.cos(PI / 8), 1.0 / math.cos(PI / 8)
            pts = [(r0 * k0 * math.cos(a0), r0 * k0 * math.sin(a0)), (r0 * k1 * math.cos(a1), r0 * k1 * math.sin(a1)),
                   (r1 * k1 * math.cos(a1), r1 * k1 * math.sin(a1)), (r1 * k0 * math.cos(a0), r1 * k0 * math.sin(a0))]
            flat(g, pts, 0.035, "white", 0.96)
    for i in range(8):
        a = 2 * PI * i / 8
        d = (math.cos(a), math.sin(a))
        r0 = 6.2 if i % 2 == 0 else 8.7
        strip(g, (d[0] * r0, d[1] * r0), (d[0] * 10.6, d[1] * 10.6), 0.5 if i % 2 == 0 else 0.35, 0.035, "white", 0.96)
    flat(g, [(-6.2, -6.2), (6.2, -6.2), (6.2, 6.2), (-6.2, 6.2)], 0.025, "stone_light", 0.98)
    # benches facing the tower, lamp posts, trees in round grates, the info board, people
    for i in range(8):
        a = PI / 8 + 2 * PI * i / 8
        if i in (3,):
            continue
        r = 12.3
        bx, by = r * math.cos(a), r * math.sin(a)
        bench(g, bx, by, a - PI / 2)
        col.box((bx, by), (math.cos(a + PI / 2), math.sin(a + PI / 2)), 0.95, 0.35, -0.5, 0.9)
    for i in range(4):
        a = 2 * PI * i / 4 + PI / 4
        lx, ly = 10.3 * math.cos(a), 10.3 * math.sin(a)
        if i == 1:
            lx, ly = 9.0 * math.cos(a), 9.0 * math.sin(a)
        lamp_post(g, lx, ly, 4.6, 3, a)
        col.box((lx, ly), (1, 0), 0.25, 0.25, -0.5, 3.0)
    bx, by = -6.6, -8.4
    box(g, bx - 0.05, bx + 0.05, by - 0.05, by + 0.05, 0.0, 1.0, "black")
    box(g, bx + 1.25, bx + 1.35, by - 0.05, by + 0.05, 0.0, 1.0, "black")
    box(g, bx - 0.06, bx + 1.36, by - 0.08, by + 0.06, 1.0, 2.25, "black")
    Fb = Fr((bx + 0.65, by - 0.08, 0.0), (1, 0, 0))
    lm_lib.lm_quad(g, [Fb.p(-0.64, 1.04, 0.01), Fb.p(0.64, 1.04, 0.01), Fb.p(0.64, 2.2, 0.01), Fb.p(-0.64, 2.2, 0.01)],
                   SLOT, RECT["board"])
    col.box((bx + 0.65, by), (1, 0), 0.75, 0.15, -0.5, 2.25)
    person(g, 2.4, -7.3, PI * 0.45, "red", "fabric_blue", skin="bread")
    person(g, 3.1, -7.5, PI * 0.55, "white", "metal", hair="black", bag="black")
    person(g, -1.4, -5.22, -PI / 2, "yellow", "fabric_blue", h=0.97)
    person(g, 8.4, 2.2, PI * 0.9, "fabric_purple", "black", hair="black")
    # flower beds either side of the approach from the road and, instead of the trees that hid the tower from the
    # avenue, on the Kabataş side (photos 01 / 12); trees only toward the quay
    for sx in (-1, 1):
        pal.parterre(g, col, (sx * 6.8, -15.2), 0.0, 3.2, 1.6, seed=3 + sx)
    for y in (-11.0, -3.4):
        pal.parterre(g, col, (16.0, y), PI / 2, 2.6, 1.25, seed=int(9 + y))
    for x, y, h, w, tr in ((15.5, 4.0, 7.0, 5.0, 0.16), (15.2, 12.0, 7.5, 5.0, 0.16), (-1.5, 15.0, 11.5, 8.0, 0.34), (8.5, 12.0, 10.5, 7.5, 0.34)):
        card_tree(g, x, y, h, w, x * 0.13 + y * 0.05, tr=tr)
        col.box((x, y), (1, 0), tr + 0.09, tr + 0.09, -0.5, 3.0)
    # on the palace side the palace's own fence of white marble piers and iron railings (build_palace.pier_fence)
    p0, p1 = FENCE_P
    u = (p1 - p0).normalized()
    out = Vector((-u.y, u.x, 0.0))        # toward the palace
    a, b = p0 + out * 0.35, p1 + out * 0.35
    flat(g, [a, b, b + out * 1.1, a + out * 1.1], 0.04, "plant", 0.95)
    L, ang = (p1 - p0).length, math.atan2(u.y, u.x)
    c = (p0 + p1) / 2 + out * 0.72
    obox(g, (c.x, c.y), ang, L / 2 - 0.4, 0.28, 0.0, 1.25, "plant_dark", 0.95)
    for k in range(18):
        f = p0 + u * (0.7 + (L - 1.4) * k / 17) + out * 1.2
        g.face([tuple(f + u * dx + out * dy + UP * h) for dx, dy, h in ((-0.3, -0.18, 0.10), (0.3, -0.18, 0.10), (0.3, 0.18, 0.22),
                                                                       (-0.3, 0.18, 0.22))],
               ("flower_red", "flower_yel", "flower_pink")[k % 3], (0, 0, 1), None, 1.0)
    m = (p0 + p1) / 2
    col.box((m.x, m.y), (u.x, u.y), L / 2 + 0.4, 0.4, -0.5, 3.0)
    for x, y in ((2.4, -7.3), (3.1, -7.5), (8.4, 2.2)):
        col.box((x, y), (1, 0), 0.3, 0.3, -0.5, 1.8)
    return g


FENCE_P = (Vector((-19.01, -10.74, 0.0)), Vector((-10.18, 6.26, 0.0)))     # clock frame: the plaza's palace side


def palace_fence():
    """The palace's pier-and-railing fence along the plaza, in world space, with the palace group's own atlas pictures."""
    a, b = (Vector(CLOCK_FN(p)) for p in FENCE_P)
    g = pal.MG(ao=True)
    pal.pier_fence(g, pal.Fm(a, b - a), 0.0, (b - a).length, step=4.8, col=False)
    return g


def build_lawn(col):
    """The lawn between the plaza's fence and the palace wall, world space. It is what the driver looks across to the tower,
    so the road side stays low: flower beds, benches, a white palace lamp; the trees stand toward the quay."""
    g = pal.MG(ao=True)
    ang = -math.atan2(-1.0, 1.0)             # along the avenue: game (1, -1) is Blender (1, 1)
    t = Vector((math.cos(ang), math.sin(ang)))
    n = Vector((t.y, -t.x))                  # toward the sea
    o = Vector((-300.0, -163.7))
    at = lambda s_, d: tuple(o + t * s_ + n * d)
    for s_, seed in ((-3.6, 1), (5.2, 2), (14.0, 3)):
        pal.parterre(g, col, at(s_, 0.4), ang, 3.7, 1.3, seed=seed, z=pal.Z0)
    for s_ in (0.8, 9.6):
        b = at(s_, 0.6)
        v = G(ao=True)
        bench(v, *b, ang)
        g.merge(v, lambda q: q + UP * pal.Z0)
        col.box(b, (t.x, t.y), 0.95, 0.35, -0.5, 1.05)
    lamp_at = at(0.8, 3.2)
    pal.lamp(g, pal.Fm(lamp_at, t), 0.0, 0.0, double=True)
    col.box(lamp_at, (1, 0), 0.25, 0.25, -0.5, 3.0)
    for x, z, h, w in ((-297.0, 187.0, 8.0, 6.0), (-294.0, 197.0, 9.0, 6.5)):
        v = G(ao=True)
        card_tree(v, 0.0, 0.0, h, w, x * 0.3, tr=0.24)
        g.merge(v, lambda q, x=x, z=z: Vector((x + q.x, -z + q.y, q.z + pal.Z0)))
        col.box((x, -z), (1, 0), 0.32, 0.32, -0.5, 3.0)
    return g


def build_meydan(col):
    """The open plaza between the mosque garden and the clock tower (mosque site frame, true metres): a light-stone
    paving grid, a row of trees in grates and lamp posts along the road side, benches and strollers."""
    g = G(ao=True)
    x0, x1 = -FENCE_X - 3.0, -50.0
    for k in range(5):
        x = x0 - k * (x0 - x1) / 4
        strip(g, (x, -16.0), (x, 17.5), 0.4, 0.035, "white", 0.95)
    for y in (-16.0, -4.0, 8.0, 17.5):
        strip(g, (x0, y), (x1, y), 0.4, 0.035, "white", 0.95)
    for k, x in enumerate((-36.0, -44.0)):
        card_tree(g, x, -15.0, 7.0, 5.0, 0.9 * k)
        lathe(g, x, -15.0, [(0.75, 0.0), (0.75, 0.06)], 8, "metal", caps=(False, True))
        col.box((x, -15.0), (1, 0), 0.3, 0.3, -0.5, 3.0)
    for x in (-40.0, -48.0):
        lamp_post(g, x, -15.4, 4.6, 1)
        col.box((x, -15.4), (1, 0), 0.25, 0.25, -0.5, 3.0)
    for x in (-38.0, -50.0):
        bench(g, x, 12.0, 0.0)
        col.box((x, 12.0), (1, 0), 0.95, 0.35, -0.5, 0.9)
    person(g, -41.0, 3.0, 0.3, "coral", "fabric_blue", skin="bread")
    person(g, -41.8, 3.4, 0.2, "sky", "black", h=0.62)
    person(g, -47.0, -6.0, PI * 0.8, "green", "khaki")
    for x, y in ((-41.0, 3.0), (-47.0, -6.0)):
        col.box((x, y), (1, 0), 0.3, 0.3, -0.5, 1.8)
    return g


def build_mosque_col(col):
    def mbox(x0, x1, y0, y1, z1):
        (a, b), (c, d) = m2s(x0, y0), m2s(x1, y1)
        col.box(((a + c) / 2, (b + d) / 2), (1, 0), abs(c - a) / 2, abs(d - b) / 2, -0.5, z1)
    mbox(-H - PO - 0.45, H + PO + 0.45, -H, H + PO + 0.45, 16.0)
    mbox(-WX - 0.65, WX + 0.65, WY0 - 0.25, WY1, 10.0)
    for s in (-1, 1):
        mbox(s * PX0 - 0.65 * s, s * PX1 + 0.65 * s, PY0 - 0.65, WY0, 10.0)
    mbox(-4.6, 4.6, -25.1, WY0, 0.8)


def poly_world(fn, pts):
    return [list(map(lambda v: round(v, 2), w2(fn, x, y))) for x, y in pts]


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def main():
    vis, colc, far = lm_lib.new_scene()
    col_m, col_c = Col(), Col()
    # mosque
    gm = G(ao=True)
    gm.merge(build_mosque(), MOSQUE_FN)
    site = G()
    site.merge(build_mosque_site(col_m), MSITE_FN)
    site.merge(build_meydan(col_m), MSITE_FN)
    build_mosque_col(col_m)
    gc, plaza = G(), G()
    gc.merge(build_clock(), TOWER_FN)
    gc.merge(build_clock_platform(col_c), CLOCK_FN)
    plaza.merge(build_clock_plaza(col_c), CLOCK_FN)
    plaza.merge(palace_fence(), lambda v: v)
    col_w = Col()
    plaza.merge(build_lawn(col_w), lambda v: v)
    for g, name in ((gm, "lmx_dolmabahce_camii"), (site, "lmx_dolmabahce_camii_site"), (gc, "lmx_saat_kulesi"),
                    (plaza, "lmx_saat_kulesi_plaza")):
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(g, name))
    # collision: the Col pieces were built in local frames; move them into the world
    for c, fn, name in ((col_m, MSITE_FN, "COL_landmarks_dolmabahce_camii"), (col_c, CLOCK_FN, "COL_landmarks_saat_kulesi")):
        c.v = [tuple(fn(v)) for v in c.v]
        lm_lib.add_mesh(colc, name, c.mesh(name))
    lm_lib.add_mesh(colc, "COL_landmarks_saat_kulesi_lawn", col_w.mesh("COL_landmarks_saat_kulesi_lawn"))
    fm, fc = G(), G()
    fm.merge(build_mosque_far(), MOSQUE_FN)
    fc.merge(build_clock_far(), TOWER_FN)
    lm_lib.add_mesh(far, "far_dolmabahce_camii", lm_lib.to_mesh(fm, "far_dolmabahce_camii"))
    lm_lib.add_mesh(far, "far_saat_kulesi", lm_lib.to_mesh(fc, "far_saat_kulesi"))
    tri = lm_lib.stats(vis)
    print("LM_VIS triangles", tri, {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in vis.objects})
    print("LM_FAR triangles", lm_lib.stats(far))
    patch = {
        "replace": ["lm_mosque.001", "lm_mosque_platform", "lm_saat_kulesi"],
        "col_clear": [poly_world(MSITE_FN, rect(-21.5, 21.5, -19.0, 19.9)), poly_world(CLOCK_FN, rect(-6.5, 6.5, -6.5, 6.5))],
        "bld_clear": [poly_world(MSITE_FN, rect(-30.5, 30.5, -18.0, 19.6)), poly_world(CLOCK_FN, rect(-6.5, 6.5, -6.5, 6.5))],
        "far_clear": [poly_world(MSITE_FN, rect(-25.0, 25.0, -18.0, 20.0)), poly_world(CLOCK_FN, rect(-6.5, 6.5, -6.5, 6.5))],
        "spots": {"dolmabahce_camii": list(M_O), "saat_kulesi": list(C_O)},
        # the sidewalk tree (and its pots) standing in the gate axis, in front of the door and the plaque pier
        "dress_clear": [{"poly": poly_world(MSITE_FN, rect(-1.6, 1.6, -22.2, -20.4)), "kinds": ["K_tree", "K_pot"]},
                        # the park trees between the avenue and the clock tower (game x, z -> Blender x, -z)
                        {"poly": [[-311.5, -163.0], [-296.0, -156.0], [-277.0, -146.0], [-277.0, -182.0], [-311.5, -182.0]], "kinds": ["K_tree"]}],
    }
    lm_lib.save(GROUP, patch)


main()
