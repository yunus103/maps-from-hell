# Bahçeşehir Üniversitesi (BAU), Beşiktaş South campus on Çırağan Caddesi: the seafront main block (glazed café
# storey, two floors of blue curtain wall between fluted white piers, the tall cream attic with the diamond logo,
# "BAU" and the name), the lower right wing (blue glass, white piers, brown attic band with small windows), a cream
# annex, the sea garden (lawns, flag row, wooden guard booth with the free-standing BAU letters, plane tree, granite
# planters, benches, parasols, students), the quay (railing, tyre fenders, kiosk, the big Turkish flag).
# Street side: the sea-side language plus the group's street signage (refs/bau/08): white entrance fascia over a navy
# band, iron railing, round-crowned trees, flags; two tall blade signs and pier banners stand across the driving
# direction, so the name reads from both lanes well before the building does.
#   blender -b --factory-startup --python-exit-code 1 -P assets/raw/map/landmarks/bau/build_bau.py
# Writes bau.blend (LM_VIS / LM_COL / LM_FAR) and patch.json. The atlas (slot 10) comes from make_atlas.py.
#
# Frame: a along Çırağan Cd toward Ortaköy (NE), d from the road centreline toward the sea, z up.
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
import lm_lib  # noqa: E402  (also puts the kit folder on the path)
import street_trees  # noqa: E402
import kit_lib  # noqa: E402
from kit_lib import Fr  # noqa: E402
import kit_modules as KM  # noqa: E402

GROUP, SLOT = "bau", 10
RECT = {"diamond": (4, 4, 200, 200), "full": (208, 4, 300, 108), "flag_tr": (208, 116, 150, 100),
        "flag_bau": (362, 116, 146, 100), "flag_eu": (208, 220, 150, 100), "plate": (4, 212, 200, 72),
        "flag_ibb": (362, 220, 146, 100), "ban_pink": (4, 288, 64, 220), "ban_navy": (72, 288, 64, 220),
        "ban_white": (140, 288, 64, 220), "books": (208, 324, 150, 90), "posters": (362, 324, 146, 90),
        "sg_lib": (208, 418, 148, 28), "sg_cafe": (208, 450, 148, 28), "sg_copy": (208, 482, 148, 26),
        "sg_kiosk": (362, 418, 146, 28), "menu": (362, 450, 66, 58), "flag_blue": (432, 450, 76, 50)}
SERIF = "C:/Windows/Fonts/timesbd.ttf"
SANS = "C:/Windows/Fonts/segoeuib.ttf"

# Building colours: (kit swatch, vertex tint). Saturated blue curtain wall, white piers, cream attic, brown band (refs 01, 02, 05).
PAINT = {
    "b_glass": ("blue", (0.50, 0.92, 0.84)),
    "b_glass_d": ("blue", (0.34, 0.70, 0.70)),
    "b_glass_l": ("blue", (0.86, 1.0, 0.94)),
    "b_sky": ("sky", (0.62, 0.86, 1.0)),
    "b_span": ("blue", (0.26, 0.42, 0.56)),
    "b_white": ("metal_light", (1.0, 1.0, 0.98)),
    "b_flute": ("metal_light", (0.80, 0.83, 0.88)),
    "b_cream": ("trim", (1.0, 0.93, 0.76)),
    "b_brown": ("wood_dark", (1.0, 0.80, 0.74)),
    "b_navy": ("screen", (0.34, 0.50, 1.0)),
    "b_blue": ("blue", (0.62, 0.72, 0.92)),
    "b_pink": ("coral", (0.86, 0.80, 0.84)),
    "b_paver": ("metal_light", (0.80, 0.78, 0.74)),
    "b_lobby": ("glassLit", (1.0, 0.94, 0.84)),
}
# vertex tints that turn the street tree's crown volumes (on the purple swatch) and leaf sprays into a purple-leaved plum
CROWN_PLUM, LEAF_PLUM = (0.92, 0.40, 0.30), (1.0, 0.20, 1.0)
NAVY = "b_navy"


class G(kit_lib.G):
    """kit_lib.G with the building colours above usable as swatch names."""

    def face(s, pts, sw, *a, **k):
        if sw in PAINT:
            sw, tint = PAINT[sw]
            old, s.tint = s.tint, tint
            super().face(pts, sw, *a, **k)
            s.tint = old
        else:
            super().face(pts, sw, *a, **k)


O = Vector((210.0, 65.93))
U = Vector((0.9652, 0.2612))             # along the road, NE
N = Vector((0.2612, -0.9652))            # toward the sea
D0, D1 = 13.0, 27.0                      # road face, sea face
A_W, A_M0, A_M1, A_E = -3.0, 5.0, 31.0, 68.5   # annex | main block | right wing
H_ANNEX, H_MAIN, H_WING = 11.2, 16.6, 10.9
Z_SLAB, Z_CW, Z_ATT = 4.4, 4.95, 11.4    # main block: soffit of the ground storey, curtain wall, attic


def P2(a, d):
    p = O + U * a + N * d
    return (p.x, p.y)


def P(a, d, z=0.0):
    p = O + U * a + N * d
    return (p.x, p.y, z)


# ---------------------------------------------------------------- ground (read from the render context, never written)
GROUND = []


def load_ground():
    with bpy.data.libraries.load(os.path.join(HERE, "context.blend"), link=False) as (src, dst):
        dst.meshes = [m for m in src.meshes if m.startswith(("city_land", "city_sidewalk", "city_road"))]
    for me in dst.meshes:
        if me is None:
            continue
        GROUND.append(BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons]))
        bpy.data.meshes.remove(me)


def ground(x, y):
    best = None
    for t in GROUND:
        hit = t.ray_cast(Vector((x, y, 60.0)), Vector((0, 0, -1)))
        if hit[0] is not None and (best is None or hit[0].z > best):
            best = hit[0].z
    return 0.15 if best is None else best


# ---------------------------------------------------------------- helpers
def obox(g, c, u, hx, hy, z0, z1, sw, shade=1.0, top=True, bottom=False):
    u = Vector((u[0], u[1])).normalized()
    n = Vector((-u.y, u.x))
    ring = lambda z: [(c[0] + u.x * a + n.x * b, c[1] + u.y * a + n.y * b, z) for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    r0, r1 = ring(z0), ring(z1)
    for i in range(4):
        j = (i + 1) % 4
        pts = [r0[i], r0[j], r1[j], r1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(2)]
        g.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], 0), None, shade)
    if top:
        g.face(r1, sw, (0, 0, 1), None, shade)
    if bottom:
        g.face(r0, sw, (0, 0, -1), None, shade * 0.7)


def quad(g, F, a0, a1, z0, z1, o, sw, shade=1.0):
    g.face([F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], sw, tuple(F.n), shade=shade)


def lmq(g, pts, rect, shade=1.0, two_sided=False, mirror=False):
    """lm_quad; the back of a two-sided quad is its own quad 4 mm behind, since to_mesh's remove_doubles would weld a
    reversed copy onto the front and drop it. The back maps the image unmirrored (signs read from both sides) unless
    mirror (cloth: a flag split into panels must stay whole from behind)."""
    lm_lib.lm_quad(g, pts, SLOT, rect, shade=shade)
    if not two_sided:
        return
    p = [Vector(q) for q in pts]
    n = (p[1] - p[0]).cross(p[3] - p[0]).normalized() * 0.004
    if not mirror:
        lm_lib.lm_quad(g, [tuple(p[1] - n), tuple(p[0] - n), tuple(p[3] - n), tuple(p[2] - n)], SLOT, rect, shade=shade)
        return
    x, y, w, h = rect
    uvs = [lm_lib.lm_uv(SLOT, x, y + h), lm_lib.lm_uv(SLOT, x + w, y + h), lm_lib.lm_uv(SLOT, x + w, y), lm_lib.lm_uv(SLOT, x, y)]
    back = [tuple(q - n) for q in p]
    g._push(back[::-1], uvs[::-1], [g._col(q, shade) for q in back[::-1]], lm_lib.SLOT_M_LM, False)


def fquad(g, F, a0, a1, z0, z1, o, key, two_sided=False):
    lmq(g, [F.p(a0, z0, o), F.p(a1, z0, o), F.p(a1, z1, o), F.p(a0, z1, o)], RECT[key], two_sided=two_sided)


# ---------------------------------------------------------------- lettering
def simplify(pts, eps):
    """Douglas-Peucker on a closed contour."""
    def dp(q):
        if len(q) < 3:
            return q
        a, b = q[0], q[-1]
        d = b - a
        ln = max(1e-9, d.length)
        dist = [abs(d.x * (r.y - a.y) - d.y * (r.x - a.x)) / ln if ln > 1e-6 else (r - a).length for r in q[1:-1]]
        k = max(range(len(dist)), key=dist.__getitem__)
        return [a, b] if dist[k] < eps else dp(q[:k + 2])[:-1] + dp(q[k + 1:])
    far = max(range(len(pts)), key=lambda i: (pts[i] - pts[0]).length)
    return dp(pts[:far + 1])[:-1] + dp(pts[far:] + pts[:1])[:-1]


GLYPHS = {}


def text_mesh(text, font, eps=0.012):
    """Lettering as a light flat mesh (em units, centred): font outlines with their curves thinned out.
    Returns verts, triangles, contour edges (outward side on the right of a -> b)."""
    key = (text, font, eps)
    if key in GLYPHS:
        return GLYPHS[key]
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = text
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    src = ob.evaluated_get(dg).to_curve(dg)
    flat = bpy.data.curves.new("txt_flat", "CURVE")
    flat.dimensions, flat.fill_mode = "2D", "BOTH"
    for sp in src.splines:
        pts = []
        bz = sp.bezier_points
        for i, p in enumerate(bz):
            q = bz[(i + 1) % len(bz)]
            for k in range(4):
                t = k / 4
                c = p.co * (1 - t) ** 3 + p.handle_right * 3 * t * (1 - t) ** 2 + q.handle_left * 3 * t * t * (1 - t) + q.co * t ** 3
                pts.append(Vector((c.x, c.y)))
        clean = [p for i, p in enumerate(pts) if (p - pts[i - 1]).length > 1e-5]
        pts = simplify(clean, eps)
        if len(pts) < 3:
            continue
        ns = flat.splines.new("POLY")
        ns.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            ns.points[i].co = (p.x, p.y, 0, 1)
        ns.use_cyclic_u = True
    ob.evaluated_get(dg).to_curve_clear()
    of = bpy.data.objects.new("txt_flat", flat)
    bpy.context.scene.collection.objects.link(of)
    dg = bpy.context.evaluated_depsgraph_get()
    me = of.evaluated_get(dg).to_mesh()
    vs = [Vector((v.co.x, v.co.y)) for v in me.vertices]
    tris, count = [], {}
    for p in me.polygons:
        q = list(p.vertices)
        if sum(vs[q[i]].cross(vs[q[(i + 1) % len(q)]]) for i in range(len(q))) < 0:
            q.reverse()
        tris.append(q)
        for i in range(len(q)):
            e = (q[i], q[(i + 1) % len(q)])
            count[e] = 1
    edges = [e for e in count if (e[1], e[0]) not in count]
    of.evaluated_get(dg).to_mesh_clear()
    for o, d in ((ob, cu), (of, flat)):
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(d)
    GLYPHS[key] = (vs, tris, edges)
    return GLYPHS[key]


def letters(g, text, F, a_left, z, o, height, w_max, font, depth=0.05, sw="b_navy", shade=1.0):
    """Left-aligned lettering on frame F, height = glyph box height, depth > 0: raised letters with sides, depth 0:
    painted on, 2.5 cm off the wall."""
    vs, tris, edges = text_mesh(text, font)
    x0, x1 = min(v.x for v in vs), max(v.x for v in vs)
    y0, y1 = min(v.y for v in vs), max(v.y for v in vs)
    k = min(height / (y1 - y0), w_max / (x1 - x0))
    P = lambda i, d: F.p(a_left + (vs[i].x - x0) * k, z + (vs[i].y - (y0 + y1) / 2) * k, o + d)
    top = depth if depth > 0 else 0.025
    for q in tris:
        g.face([P(i, top) for i in q], sw, tuple(F.n), shade=shade)
    if depth > 0:
        for i, j in edges:
            e = vs[j] - vs[i]
            g.face([P(i, 0.0), P(j, 0.0), P(j, depth), P(i, depth)], sw, tuple(F.u * e.y + Vector((0, 0, -e.x))), shade=shade * 0.8)
    return k * (x1 - x0)


# ---------------------------------------------------------------- kit pieces, garden parts
KIT = {}


def kit_piece(name):
    """A kit piece (assets/raw/map/kit/kit.blend, read-only) as G faces: same UVs, vertex colours, material slots."""
    if name in KIT:
        return KIT[name]
    with bpy.data.libraries.load(os.path.join(lm_lib.KIT_DIR, "kit.blend"), link=False) as (src, dst):
        dst.objects = [name]
    ob = dst.objects[0]
    street_trees.dress_tree(ob, name)      # the crowns the game's own street trees are exported with
    me = ob.data
    slot_of = {"M_kit": 0, "M_signs": 1, "M_shadow": 2, "M_kit2": 3}
    g = G()
    uvl, ca = me.uv_layers[0].data, me.color_attributes["Col"]
    for p in me.polygons:
        pts = [tuple(me.vertices[me.loops[li].vertex_index].co) for li in p.loop_indices]
        cols = [tuple(ca.data[li if ca.domain == "CORNER" else me.loops[li].vertex_index].color) for li in p.loop_indices]
        g._push(pts, [tuple(uvl[li].uv) for li in p.loop_indices], cols,
                slot_of[me.materials[p.material_index].name.split(".")[0]], p.use_smooth)
    mats = list(me.materials)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    for m in mats:
        if m is not None and m.users == 0:
            bpy.data.materials.remove(m)
    KIT[name] = g
    return g


def tree_piece(name, bed=True, plum=False):
    """A kit tree, without its planting bed and shadow (for planters and lawns) or with the leaves of a purple plum."""
    src, out = kit_piece(name), G()
    aw, ah, cw, ch = kit_lib.AW, kit_lib.AH, kit_lib.CW, kit_lib.CH
    u0, v0 = kit_lib.card_uv("tree", 0, 0)
    u1, v1 = kit_lib.card_uv("tree", 1, 1)
    cell = lambda sw: (kit_lib.SW[sw][0] % 16, kit_lib.SW[sw][0] // 16)
    green, purple = cell("plant"), cell("fabric_purple")
    for f, slot, sm in zip(src.f, src.slot, src.sm):
        pts, uv, col = ([a[i] for i in f] for a in (src.v, src.uv, src.col))
        if not bed and max(p[2] for p in pts) < 0.45 and min(p[2] for p in pts) < 0.4:
            continue
        t = (1.0, 1.0, 1.0)
        if plum and slot == 0:
            if all(u0 <= u <= u1 and v0 <= v <= v1 for u, v in uv):
                t = LEAF_PLUM
            elif all((int(u * aw // cw), int(v * ah // ch)) == green for u, v in uv):
                t = CROWN_PLUM
                uv = [(u + (purple[0] - green[0]) * cw / aw, v + (purple[1] - green[1]) * ch / ah) for u, v in uv]
        out._push(pts, uv, [tuple(c * k for c, k in zip(q, t)) + (1.0,) for q in col], slot, sm)
    return out


def place(g, sub, x, y, z, yaw=0.0, s=1.0, sz=None):
    c, si = math.cos(yaw), math.sin(yaw)
    sz = s if sz is None else sz
    g.merge(sub, lambda v: Vector((x + (v.x * c - v.y * si) * s, y + (v.x * si + v.y * c) * s, z + v.z * sz)))


# ---------------------------------------------------------------- facade pieces
def shifted(F, o):
    return Fr(F.p(0, 0, o), F.u)


def facing(p, q, out, z):
    """Wall frame over the plan segment p-q whose front looks along out (the origin is the viewer's left end)."""
    o = Vector((out[0], out[1])).normalized()
    u = Vector((-o.y, o.x))
    p, q = Vector(p), Vector(q)
    left = p if p.dot(u) < q.dot(u) else q
    return Fr((left.x, left.y, z), (u.x, u.y, 0))


def curtain(g, F, a0, a1, z0, z1, o, cols, rows, seed):
    """Blue curtain wall set back between the piers: panes with a little tone play, a pale sky reflection sweeping
    across them, white mullions and transoms proud of the glass."""
    r = random.Random(seed)
    w, h = (a1 - a0) / cols, (z1 - z0) / rows
    for i in range(cols):
        for j in range(rows):
            sw = r.choice(("b_glass", "b_glass", "b_glass", "b_glass_d", "b_glass_l"))
            quad(g, F, a0 + w * i, a0 + w * (i + 1), z0 + h * j, z0 + h * (j + 1), o, sw, 0.86 + 0.24 * (j + 0.5) / rows)
    H, W_ = z1 - z0, a1 - a0
    lean = min(H * 0.55, W_ * 0.5)
    x = a0 + (W_ - lean) * r.uniform(0.1, 0.55)
    for x0, bw in ((x, W_ * 0.15), (x + W_ * 0.22, W_ * 0.05)):
        if x0 + bw + lean <= a1:
            g.face([F.p(x0, z0, o + 0.03), F.p(x0 + bw, z0, o + 0.03), F.p(x0 + bw + lean, z1, o + 0.03), F.p(x0 + lean, z1, o + 0.03)],
                   "b_sky", tuple(F.n), shade=0.88)
    for i in range(cols + 1):
        am = min(a1 - 0.05, max(a0 + 0.05, a0 + w * i))
        g.fbox(F, am - 0.05, am + 0.05, z0, z1, o, o + 0.11, "b_white", skip=("back", "bottom", "top"))
    for j in range(rows + 1):
        zz = min(z1 - 0.04, max(z0 + 0.04, z0 + h * j))
        g.fbox(F, a0, a1, zz - 0.04, zz + 0.04, o, o + 0.09, "b_white", skip=("back", "left", "right"))


def pier(g, F, a0, a1, z0, z1, back, ribs=3, front=0.42):
    """White fluted pier: body, raised ribs, base block and capital."""
    w = a1 - a0
    g.fbox(F, a0 - 0.03, a1 + 0.03, z0, z1 - 0.25, back, front, "b_flute", skip=("back", "bottom", "top"))
    rw = w / (ribs * 1.5 + 0.5)
    for k in range(ribs):
        c = a0 + rw * (0.5 + 1.5 * k)
        g.fbox(F, c, c + rw, z0 + 0.6, z1 - 0.5, 0.42, 0.54, "b_white", skip=("back", "bottom", "top"))
    g.fbox(F, a0 - 0.07, a1 + 0.07, z0, z0 + 0.6, back, 0.62, "b_white", skip=("back", "bottom"), shade=0.88)
    g.fbox(F, a0 - 0.07, a1 + 0.07, z1 - 0.5, z1, back, 0.62, "b_white", skip=("back",))


def lobby(g, F, a0, a1, z1, o, cols, sw="b_glass_d"):
    """Ground-storey glazing at depth o with white frames."""
    if sw == "b_glass_d":       # blue like the curtain wall above, one pale reflection across the panes
        r = random.Random(int(a0 * 10) + cols)
        w = a1 - a0
        for i in range(cols):
            quad(g, F, a0 + w * i / cols, a0 + w * (i + 1) / cols, 0.0, z1, o, r.choice((sw, "b_glass", "b_glass")), r.uniform(0.84, 0.98))
        x, bw, lean = a0 + w * r.uniform(0.08, 0.3), w * 0.11, min(w * 0.4, z1 * 0.5)
        g.face([F.p(x, 0.18, o + 0.03), F.p(x + bw, 0.18, o + 0.03), F.p(x + bw + lean, z1, o + 0.03), F.p(x + lean, z1, o + 0.03)],
               "b_sky", tuple(F.n), shade=0.8)
    else:
        KM.glass(g, F, a0, a1, 0.0, z1, o, sw)
    for i in range(cols + 1):
        am = min(a1 - 0.05, max(a0 + 0.05, a0 + (a1 - a0) * i / cols))
        g.fbox(F, am - 0.05, am + 0.05, 0.0, z1, o, o + 0.1, "b_white", skip=("back", "bottom", "top"))
    g.fbox(F, a0, a1, 2.85, 2.95, o, o + 0.075, "b_white", skip=("back", "left", "right"))
    g.fbox(F, a0, a1, 0.0, 0.18, o, o + 0.12, "b_flute", skip=("back", "left", "right", "bottom"))


def main_front(g, F, a0, a1, sea):
    """Main block face: open ground storey, two curtain-wall floors in three bays between fluted piers, attic."""
    w = a1 - a0
    pw = 1.3
    piers = [a0 + (w - pw) * k / 3 for k in range(4)]
    for k in range(3):
        lobby(g, F, piers[k] + pw, piers[k + 1], Z_SLAB, -1.1, 5, "b_lobby" if (k == 1 and not sea) else "b_glass_d")
    g.face([F.p(a0, Z_SLAB, -1.1), F.p(a1, Z_SLAB, -1.1), F.p(a1, Z_SLAB, 0.2), F.p(a0, Z_SLAB, 0.2)], "b_white", (0, 0, -1), shade=0.7)
    g.face([F.p(a0, 0.02, -1.1), F.p(a0, 0.02, 0.0), F.p(a1, 0.02, 0.0), F.p(a1, 0.02, -1.1)], "b_paver", (0, 0, 1), shade=0.9)
    g.fbox(F, a0, a1, Z_SLAB, Z_CW, -0.4, 0.2, "b_white", skip=("back", "bottom"))
    for k in range(3):
        b0, b1 = piers[k] + pw, piers[k + 1]
        curtain(g, F, b0, b1, Z_CW, Z_ATT, -0.4, 6, 5, 17 + k + (0 if sea else 40))
    for pa in piers:
        pier(g, F, pa, pa + pw, 0.0, Z_ATT, -1.1, front=0.45)      # 3 cm in front of the wing pier it meets at the joint
    # attic: base moulding, tall cream field for the sign, coping, roof-terrace railing
    g.fbox(F, a0 - 0.1, a1 + 0.1, Z_ATT, H_MAIN - 0.3, -0.4, 0.42, "b_cream", skip=("back",))
    g.fbox(F, a0 - 0.18, a1 + 0.18, Z_ATT + 0.02, Z_ATT + 0.3, 0.3, 0.68, "b_white", skip=("back",))
    g.fbox(F, a0 - 0.18, a1 + 0.18, H_MAIN - 0.3, H_MAIN, -0.2, 0.62, "b_white", skip=("back",))
    KM.railing(g, shifted(F, -0.4), a0 + 0.3, a1 - 0.3, H_MAIN, 0.0, 0.04, "metal_light", h=1.0, step=0.9)
    if sea:
        for k in range(3):
            awning(g, F, piers[k] + pw + 0.15, piers[k + 1] - 0.15, 3.75, 2.2)
    return piers


def bau_lettering(g, F, am, z_mid, o, scale, english=False, lines=True):
    """Diamond (atlas) + 'BAU' as raised letters + the name in two lines, dark navy on the cream attic, as on the
    real fascia (refs/bau/05_sign_closeup.jpg). lines=False: diamond + BAU only."""
    total = (2.9 + 5.0 + (7.9 if lines else 0.0)) * scale
    x = am - total / 2
    fquad(g, F, x, x + 2.6 * scale, z_mid - 1.3 * scale, z_mid + 1.3 * scale, o + 0.03, "diamond")
    x += 2.9 * scale
    letters(g, "BAU", F, x, z_mid, o, 2.25 * scale, 5.0 * scale, SERIF, 0.16 * scale, NAVY)
    if not lines:
        return
    x += 5.4 * scale
    for txt, dz in (("BAHÇEŞEHİR", 0.6), ("UNIVERSITY" if english else "ÜNİVERSİTESİ", -0.62)):
        letters(g, txt, F, x, z_mid + dz * scale, o, 1.3 * scale, 7.4 * scale, SERIF, 0.0, NAVY)


SHOPS = ("books", "books", "posters", "door", "cafe", "cafe", "copy")      # wing, street side, from the Ortaköy end


def wing_front(g, F, a0, a1, sea, seed):
    """Right wing face: glazed ground storey, one curtain-wall floor between white piers, brown attic band with a row
    of small windows (refs/bau/02_front_bau_sign.jpg, right). Street side: library, posters, café, copy shop."""
    w = a1 - a0
    n = 7
    pw = 0.75
    bay = (w - pw) / n
    g.face([F.p(a0, 4.1, -0.6), F.p(a1, 4.1, -0.6), F.p(a1, 4.1, 0.16), F.p(a0, 4.1, 0.16)], "b_white", (0, 0, -1), shade=0.7)
    g.face([F.p(a0, 0.02, -0.6), F.p(a0, 0.02, 0.0), F.p(a1, 0.02, 0.0), F.p(a1, 0.02, -0.6)], "b_paver", (0, 0, 1), shade=0.9)
    g.fbox(F, a0 - 0.055, a1 + 0.055, 4.1, 4.5, -0.35, 0.16, "b_white", skip=("back", "bottom"))
    for k in range(n):
        b0 = a0 + pw + bay * k
        b1 = b0 + bay - pw
        what = None if sea else SHOPS[k]
        lobby(g, F, b0, b1, 4.1, -0.6, 3, "b_lobby" if what in ("cafe", "door") else "b_glass_d")
        curtain(g, F, b0, b1, 4.5, 7.7, -0.35, 4, 3, seed + k)
        bm = (b0 + b1) / 2
        if sea and k % 2 == 0:
            awning(g, F, b0 + 0.2, b1 - 0.2, 3.6, 1.9)
        if what == "books":
            fquad(g, F, b0 + 0.15, b1 - 0.15, 0.3, 2.8, -0.47, "books")
        elif what == "posters":
            fquad(g, F, bm - 1.95, bm + 1.95, 0.4, 2.75, -0.47, "posters")
        elif what == "copy":
            fquad(g, F, bm + 0.1, b1 - 0.2, 0.5, 1.75, -0.47, "posters")
            fquad(g, F, b0 + 0.2, bm - 0.1, 0.5, 1.75, -0.47, "books")
        elif what == "door":
            for x0 in (bm - 1.25, bm + 0.05):
                g.fbox(F, x0, x0 + 1.2, 0.05, 2.7, -0.5, -0.42, "b_blue", skip=("back",))
                quad(g, F, x0 + 0.14, x0 + 1.06, 0.3, 2.5, -0.39, "b_lobby")
                fquad(g, F, x0 + 0.3, x0 + 0.9, 1.25, 1.85, -0.36, "diamond")
        elif what == "cafe":
            awning(g, F, b0 + 0.1, b1 - 0.1, 3.15, 1.5, "b_blue")
        sign = {0: "sg_lib", 4: "sg_cafe", 6: "sg_copy"}.get(k) if not sea else None
        if sign:
            g.fbox(F, bm - 2.05, bm + 2.05, 3.22, 4.04, -0.6, 0.1, "b_white", skip=("back",))
            fquad(g, F, bm - 2.0, bm + 2.0, 3.25, 4.01, 0.13, sign)
    for k in range(n + 1):
        pier(g, F, a0 + bay * k, a0 + bay * k + pw, 0.0, 7.7, -0.6, 2)
    holes = []
    for k in range(n):
        b0 = a0 + pw + bay * k
        for j in range(3):
            am = b0 + (bay - pw) * (j + 0.5) / 3
            holes.append((am - 0.5, am + 0.5, 8.45, 9.5))
    Fb = shifted(F, 0.32)
    KM.wall_holes(g, Fb, a0, a1, 7.7, 10.6, holes, "b_brown")
    g.fbox(F, a0, a1, 7.7, 10.6, 0.0, 0.32, "b_brown", skip=("back", "front", "top", "bottom"), shade=0.9)      # its closed ends
    for i, (h0, h1, z0, z1) in enumerate(holes):
        KM.reveal(g, Fb, h0, h1, z0, z1, 0.18, "b_white")
        KM.glass(g, Fb, h0, h1, z0, z1, -0.18, ("b_glass", "b_glass_d", "b_glass", "b_glass_l")[i % 4])
        g.fbox(Fb, h0 - 0.1, h1 + 0.1, z0 - 0.12, z0, 0.0, 0.1, "b_white", skip=("back",))
    g.fbox(F, a0 - 0.03, a1 + 0.03, 7.7, 7.95, -0.35, 0.68, "b_white", skip=("back",))
    g.fbox(F, a0 - 0.1, a1 + 0.1, 10.6, H_WING, -0.2, 0.52, "b_white", skip=("back",))
    KM.railing(g, shifted(F, -0.4), a0 + 0.3, a1 - 0.3, H_WING, 0.0, 0.04, "metal_light", h=1.0, step=0.9)


def annex_front(g, F, a0, a1, sea):
    """Cream annex: shopfront storey, two storeys of ribbon windows, flat roof with a parapet."""
    x0, x1 = a0 + 0.6, a1 - 0.6
    rows = ((0.3, 3.9, "b_glass_d"), (4.9, 6.7, "b_glass"), (8.0, 9.8, "b_glass"))
    KM.wall_holes(g, F, a0, a1, 0.0, H_ANNEX - 0.6, [(x0, x1, z0, z1) for z0, z1, _ in rows], "b_cream", shade=0.97)
    for i, (z0, z1, sw) in enumerate(rows):
        KM.reveal(g, F, x0, x1, z0, z1, 0.3, "b_white")
        if i:
            curtain(g, F, x0, x1, z0, z1, -0.3, 5, 1, 70 + i + (0 if sea else 9))
            g.fbox(F, x0 - 0.1, x1 + 0.1, z0 - 0.14, z0, 0.0, 0.14, "b_white", skip=("back",))
        else:
            KM.glass(g, F, x0, x1, z0, z1, -0.3, sw)
            for k in range(1, 5):
                am = x0 + (x1 - x0) * k / 5
                g.fbox(F, am - 0.05, am + 0.05, z0, z1, -0.3, -0.2, "b_white", skip=("back", "bottom", "top"))
    if not sea:
        fquad(g, F, (x0 + x1) / 2 - 2.6, (x0 + x1) / 2 + 2.6, 0.5, 2.9, -0.17, "posters")
    g.fbox(F, a0, a1, 4.2, 4.55, 0.0, 0.2, "b_white", skip=("back",))
    g.fbox(F, a0 - 0.05, a1 + 0.05, H_ANNEX - 0.6, H_ANNEX, 0.0, 0.25, "b_white", skip=("back",))
    if sea:
        awning(g, F, a0 + 0.7, a1 - 0.7, 3.7, 1.8, "red")


def end_wall(g, F, a0, a1, h, glass_band=None):
    g0, g1 = glass_band
    KM.wall_holes(g, F, a0, a1, 0.0, h, [(g0, g1, 0.3, h - 1.2)], "b_cream", shade=0.96)
    KM.reveal(g, F, g0, g1, 0.3, h - 1.2, 0.25, "b_white")
    curtain(g, F, g0, g1, 0.3, h - 1.2, -0.25, 4, 7, 91)
    g.fbox(F, a0, a1, h - 0.3, h, 0.0, 0.2, "b_white", skip=("back",))


class FrUp:
    """Frame for lettering that climbs a sign: text runs up, its top faces left."""

    def __init__(s, F, a_mid, z_low):
        s.F, s.a, s.z, s.u, s.n = F, a_mid, z_low, F.u, F.n

    def p(s, a, z, o=0.0):
        return s.F.p(s.a - z, s.z + a, o)


def blade(g, a, d_wall, w, z0, z1, k):
    """Tall double-sided sign standing out from the front across the driving direction: white head with the diamond,
    BAU, and the university's name climbing the navy shaft. k = scale of the lettering."""
    d1, d0 = d_wall - 0.55, d_wall - 0.55 - w          # wall side, street side
    c = P2(a, (d0 + d1) / 2)
    head = z1 - w * 1.02
    obox(g, c, U, 0.2, w / 2, z0, head, "b_navy")
    obox(g, c, U, 0.24, w / 2 + 0.04, head, z1, "b_white")
    lo = [P(a - 0.2, d0, z0), P(a + 0.2, d0, z0), P(a + 0.2, d1, z0), P(a - 0.2, d1, z0)]
    g.face(lo, "b_navy", (0, 0, -1), shade=0.6)
    for zz in (z0 + (z1 - z0) * f for f in (0.08, 0.42, 0.72)):
        g.beam(P(a, d1 - 0.02, zz), P(a, d_wall + 0.1, zz), 0.14, 0.14, "b_flute")
    for s in (1, -1):
        # s = 1 faces Ortaköy (seen by the lane toward Karaköy), -1 faces Karaköy
        F = facing(P2(a + 0.2 * s, d0), P2(a + 0.2 * s, d1), U * s, 0.0)
        m = w * 0.03
        fquad(g, F, m, w - m, head + (z1 - head) / 2 - (w / 2 - m), head + (z1 - head) / 2 + (w / 2 - m), 0.075, "diamond")
        bw = w * 0.86
        letters(g, "BAU", F, w * 0.07, head - 0.72 * k, 0.0, 1.15 * k, bw, SERIF, 0.0, "b_white")
        g.fbox(F, w * 0.08, w * 0.92, head - 1.52 * k, head - 1.46 * k, 0.0, 0.03, "b_sky", skip=("back",))
        run = head - 1.75 * k - z0 - 0.25
        for txt, off in (("BAHÇEŞEHİR", w * 0.29), ("ÜNİVERSİTESİ", w * 0.70)):
            letters(g, txt, FrUp(F, off, z0 + 0.25), 0.0, 0.0, 0.0, w * 0.36, run, SANS, 0.0, "b_white")


def pier_banner(g, F, a, z_top, o, key, w=1.15):
    """Cloth banner standing out from a pier on two arms, read from both lanes."""
    h = w * 220 / 64
    for zz in (z_top + 0.05, z_top - h - 0.05):
        g.beam(F.p(a, zz, o - 0.12), F.p(a, zz, o + w + 0.2), 0.05, 0.05, "metal")
    lmq(g, [F.p(a, z_top - h, o + 0.08), F.p(a, z_top - h, o + 0.08 + w), F.p(a, z_top, o + 0.08 + w), F.p(a, z_top, o + 0.08)],
        RECT[key], two_sided=True)


def entrance(g, F, am):
    """Street entrance (signage of refs/bau/08): a deep canopy with the white name fascia over a navy band, sliding
    doors in front of the lit lobby, diamonds on the glass."""
    hw, dep = 7.9, 2.35
    zb0, zb1, zt = 3.35, 3.95, 5.45
    x0, x1 = am - hw, am + hw
    g.fbox(F, x0 + 0.03, x1 - 0.03, zb0, zb1, 0.0, dep - 0.03, "b_navy", skip=("back",))
    g.fbox(F, x0, x1, zb1, zt, 0.0, dep, "b_white", skip=("back",))
    g.fbox(F, x0 - 0.08, x1 + 0.08, zt, zt + 0.12, 0.0, dep + 0.08, "b_flute", skip=("back",))
    g.face([F.p(x0 + 0.2, zb0 - 0.03, 0.62), F.p(x1 - 0.2, zb0 - 0.03, 0.62), F.p(x1 - 0.2, zb0 - 0.03, dep - 0.2), F.p(x0 + 0.2, zb0 - 0.03, dep - 0.2)],
           "white", (0, 0, -1), shade=0.95)
    zm = (zb1 + zt) / 2
    x = am - 6.9
    fquad(g, F, x, x + 1.36, zm - 0.68, zm + 0.68, dep + 0.03, "diamond")
    letters(g, "BAU", F, x + 1.6, zm, dep, 1.0, 2.4, SERIF, 0.06, NAVY)
    g.fbox(F, x + 4.2, x + 4.26, zm - 0.5, zm + 0.5, dep, dep + 0.03, NAVY, skip=("back",))
    letters(g, "Bahçeşehir Üniversitesi", F, x + 4.55, zm - 0.03, dep, 0.92, 9.2, SANS, 0.0, NAVY)
    letters(g, "BEŞİKTAŞ GÜNEY KAMPÜSÜ", F, am - 2.9, (zb0 + zb1) / 2, dep - 0.03, 0.40, 5.8, SANS, 0.0, "b_white")
    # the canopy's ends face the traffic
    for xe, s in ((x0, -1), (x1, 1)):
        E = facing(F.p(xe, 0, 0.0)[:2], F.p(xe, 0, dep)[:2], (F.u * s)[:2], F.o.z)
        off = dep - 1.75 if s < 0 else 0.1          # keep clear of the pier side
        fquad(g, E, off, off + 0.72, zm - 0.36, zm + 0.36, 0.03, "diamond")
        letters(g, "BAU", E, off + 0.78, zm, 0.0, 0.42, 0.85, SERIF, 0.0, NAVY)
    # doors
    for k in range(4):
        d0 = am - 2.6 + 1.3 * k
        g.fbox(F, d0 + 0.03, d0 + 1.27, 0.05, 2.75, -1.0, -0.9, "b_white", skip=("back",))
        quad(g, F, d0 + 0.13, d0 + 1.17, 0.2, 2.62, -0.87, "b_lobby", 0.96)
        fquad(g, F, d0 + 0.34, d0 + 0.96, 1.2, 1.82, -0.84, "diamond")
    for bx in (am - 10.6, am - 7.8, am + 6.4, am + 9.2):      # large diamonds on the side bays' glass
        fquad(g, F, bx, bx + 1.4, 1.0, 2.4, -0.96, "diamond")
    g.face([F.p(am - 2.4, 0.05, 0.3), F.p(am + 2.4, 0.05, 0.3), F.p(am + 2.4, 0.05, dep - 0.2), F.p(am - 2.4, 0.05, dep - 0.2)], "b_navy", (0, 0, 1))
    return x0, x1, dep


# ---------------------------------------------------------------- street furniture, garden, quay
def pom_tree(g, x, y, z, h=3.3, seed=0):
    """Small clipped street tree (refs 01, 08) in a square white planter, total height h."""
    obox(g, (x, y), U, 0.5, 0.5, z - 0.05, z + 0.55, "b_white", 0.92)
    obox(g, (x, y), U, 0.42, 0.42, z + 0.4, z + 0.6, "wood_dark")
    k = (h - 0.5) / 5.43
    place(g, tree_piece("K_tree", bed=False), x, y, z + 0.5, seed * 1.3, k * 1.08, k)


def plum_tree(g, x, y, z, seed):
    """Purple-leaved plum (refs 01, 02): the street tree with dark red-purple leaves."""
    place(g, tree_piece("K_tree", bed=False, plum=True), x, y, z, seed * 1.3, 0.92, 0.88)


def flower_clump(g, x, y, z, r, sw, rr):
    """Low leaf dome with a few blossoms."""
    g.sphere((x, y, z), r, 6, 4, "plant_dark", sz=0.7)
    for k in range(4):
        t = rr.uniform(0, 0.8) + k * math.pi / 2
        g.sphere((x + math.cos(t) * r * 0.62, y + math.sin(t) * r * 0.62, z + r * 0.52), r * 0.30, 4, 3, sw)


def bike(g, x, y, z, yaw, sw):
    u = Vector((math.cos(yaw), math.sin(yaw), 0))
    n = Vector((-u.y, u.x, 0))
    c = Vector((x, y, z))
    for k in (-0.52, 0.52):
        w = c + u * k + Vector((0, 0, 0.33))
        pts = [w + (u * math.cos(2 * math.pi * i / 10) + Vector((0, 0, 1)) * math.sin(2 * math.pi * i / 10)) * 0.32 for i in range(10)]
        for i in range(10):
            g.beam(tuple(pts[i]), tuple(pts[(i + 1) % 10]), 0.045, 0.045, "black")
    A = lambda a, h_: tuple(c + u * a + Vector((0, 0, h_)))
    for p, q in ((A(-0.52, 0.33), A(-0.15, 0.80)), (A(-0.52, 0.33), A(-0.05, 0.33)), (A(-0.05, 0.33), A(-0.15, 0.86)),
                 (A(-0.05, 0.33), A(0.38, 0.80)), (A(-0.15, 0.78), A(0.38, 0.80)), (A(0.52, 0.33), A(0.36, 0.95))):
        g.beam(p, q, 0.05, 0.05, sw)
    g.beam(tuple(c + u * 0.36 + n * 0.25 + Vector((0, 0, 0.97))), tuple(c + u * 0.36 - n * 0.25 + Vector((0, 0, 0.97))), 0.04, 0.04, "metal")
    g.beam(A(-0.3, 0.9), A(-0.04, 0.9), 0.1, 0.06, "black")


def bike_rack(g, a0, a1, d, z):
    for k in range(5):
        a = a0 + (a1 - a0) * k / 4
        for s in (-0.3, 0.3):
            g.beam(P(a, d + s, z), P(a, d + s, z + 0.75), 0.05, 0.05, "metal_light")
        g.beam(P(a, d - 0.3, z + 0.75), P(a, d + 0.3, z + 0.75), 0.05, 0.05, "metal_light")


def iron_rail(g, col, a0, a1, d, z):
    """White iron railing with posts (ref 08)."""
    n = max(1, round((a1 - a0) / 2.6))
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        obox(g, P2(a, d), U, 0.1, 0.1, z - 0.1, z + 1.25, "b_white")
        g.sphere(P(a, d, z + 1.34), 0.12, 6, 4, "b_white")
        if k == n:
            break
        b = a + (a1 - a0) / n
        for zz in (0.16, 0.92):
            g.beam(P(a, d, z + zz), P(b, d, z + zz), 0.06, 0.06, "b_white")
        m = max(2, int((b - a) / 0.27))
        for i in range(1, m):
            x = a + (b - a) * i / m
            g.beam(P(x, d, z + 0.16), P(x, d, z + 1.08), 0.045, 0.045, "b_white")
    col.box(P2((a0 + a1) / 2, d), (U.x, U.y), (a1 - a0) / 2, 0.12, z - 0.5, z + 1.2)


def granite_tub(g, x, y, z, seed):
    """Round pink granite planter with a shrub (refs/bau/02)."""
    prof = ((0.0, 0.55), (0.12, 0.72), (0.34, 0.76), (0.40, 0.68), (0.46, 0.76), (0.66, 0.72), (0.74, 0.58))
    for (h0, r0), (h1, r1) in zip(prof, prof[1:]):
        g.cyl(x, y, z + h0, z + h1, r0, 11, "b_pink", r1=r1, caps=False)
    g.cyl(x, y, z + 0.60, z + 0.66, 0.58, 11, "wood_dark")
    g.sphere((x, y, z + 0.86), 0.46, 7, 4, "plant" if seed % 2 else "plant_dark", sz=0.7)


def plank_bench(g, col, p, q, z):
    """Timber plank between two granite tubs (ref 02)."""
    p, q = Vector(p), Vector(q)
    u = (q - p).normalized()
    c = (p + q) / 2
    L = (q - p).length / 2
    for s in (-0.15, 0.15):
        obox(g, c + Vector((-u.y, u.x)) * s, u, L, 0.135, z + 0.42, z + 0.5, "wood_light" if s > 0 else "wood_mid")
    for s in (-0.6, 0.6):
        obox(g, c + u * L * s, u, 0.08, 0.2, z, z + 0.42, "b_pink")
    col.box(tuple(c), tuple(u), L, 0.3, z - 0.5, z + 0.45)


def booth(g, col, x, y, z, yaw):
    """Wooden guard booth with the free-standing blue diamond and BAU letters on its wide flat roof (refs/bau/02)."""
    u = Vector((math.cos(yaw), math.sin(yaw)))
    n = Vector((-u.y, u.x))
    c = Vector((x, y))
    obox(g, c, u, 1.5, 1.05, z - 0.1, z + 1.05, "wood_mid")
    for k in range(4):
        obox(g, c, u, 1.53, 1.08, z + 0.12 + 0.25 * k, z + 0.16 + 0.25 * k, "wood_dark")
    obox(g, c, u, 1.4, 0.95, z + 1.05, z + 2.1, "b_lobby", top=False)
    for su in (-1, -0.33, 0.33, 1):
        for sn in (-1, 1):
            obox(g, c + u * 1.44 * su + n * 0.99 * sn, u, 0.06, 0.06, z + 1.05, z + 2.1, "wood_dark", top=False)
    obox(g, c, u, 1.5, 1.05, z + 2.1, z + 2.35, "wood_mid")
    obox(g, c, u, 2.5, 1.45, z + 2.35, z + 2.55, "wood_light", bottom=True)
    zl = z + 2.55
    for s in (-1, 1):
        obox(g, c + u * 1.9 * s, u, 0.05, 0.05, zl, zl + 0.3, "metal")
    obox(g, c, u, 2.1, 0.06, zl + 0.22, zl + 0.3, "metal", bottom=True)
    for sgn in (-1, 1):
        uu = u * sgn
        F = Fr((c.x - uu.x * 2.0, c.y - uu.y * 2.0, zl + 0.3), (uu.x, uu.y, 0))
        fquad(g, F, 0.0, 1.35, 0.0, 1.35, 0.04, "diamond")
        g.fbox(F, 1.42, 4.02, 0.02, 1.34, 0.0, 0.025, "b_white")
        letters(g, "BAU", F, 1.5, 0.68, 0.025, 1.05, 2.44, SERIF, 0.05, "b_blue")
    col.box((x, y), (u.x, u.y), 1.5, 1.05, z - 0.5, z + 2.5)


def kiosk(g, col, a, d, z):
    """Quay kiosk: white panels, blue base, counter to the sea, hipped sheet-metal roof, simit sign (refs 03, 10)."""
    c = Vector(P2(a, d))
    hx, hy = 1.9, 1.25
    obox(g, c, U, hx, hy, z - 0.1, z + 0.95, "b_blue")
    obox(g, c, U, hx, hy, z + 2.3, z + 2.65, "b_white")
    obox(g, c, U, hx - 0.12, hy - 0.12, z + 0.95, z + 2.3, "b_lobby", top=False)
    for su in (-1, 1):
        for sn in (-1, 1):
            obox(g, c + U * (hx - 0.07) * su + N * (hy - 0.07) * sn, U, 0.07, 0.07, z + 0.95, z + 2.3, "b_white", top=False)
    obox(g, c + N * (hy + 0.2), U, hx - 0.2, 0.25, z + 0.9, z + 1.0, "wood_light", bottom=True)
    for k in range(5):      # simit on the counter
        p = c + N * (hy + 0.2) + U * (-1.2 + 0.32 * k)
        g.cyl(p.x, p.y, z + 1.0, z + 1.07, 0.13, 7, "bread")
    e = 0.55
    r0 = [P(a + sa * (hx + e), d + sd * (hy + e), z + 2.65) for sa, sd in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    r1 = [P(a + sa * 0.75, d + sd * 0.06, z + 3.7) for sa, sd in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    g.prism(r0, r1, "steel", True)
    g.face(r0, "b_white", (0, 0, -1), shade=0.7)
    for i in range(4):
        g.beam(r0[i], r1[i], 0.09, 0.09, "metal")
    for s in (1, -1):
        F = facing(c + U * hx + N * hy * s, c - U * hx + N * hy * s, N * s, z)
        fquad(g, F, 0.35, 2 * hx - 0.35, 2.02, 2.62, 0.05, "sg_kiosk")
    col.box(tuple(c), (U.x, U.y), hx, hy + 0.2, z - 0.5, z + 2.7)


def aframe(g, x, y, z, yaw):
    u = Vector((math.cos(yaw), math.sin(yaw), 0))
    n = Vector((-u.y, u.x, 0))
    c = Vector((x, y, z))
    for s in (-1, 1):
        b, t = c + n * 0.28 * s, c + n * 0.04 * s + Vector((0, 0, 0.95))
        q = [b - u * 0.35 * s, b + u * 0.35 * s, t + u * 0.35 * s, t - u * 0.35 * s]
        if (q[1] - q[0]).cross(q[3] - q[0]).dot(n * s) < 0:
            q = [q[1], q[0], q[3], q[2]]
        lmq(g, [tuple(p) for p in q], RECT["menu"], two_sided=True)


def tyre(g, x, y, z, nrm):
    """Black tyre hung on the quay wall as a fender (ref 10)."""
    n = Vector((nrm[0], nrm[1], 0)).normalized()
    u = Vector((-n.y, n.x, 0))
    c = Vector((x, y, z))
    seg, R, r = 10, 0.58, 0.30
    P_ = lambda i, rad, o: tuple(c + (u * math.cos(2 * math.pi * i / seg) + Vector((0, 0, 1)) * math.sin(2 * math.pi * i / seg)) * rad + n * o)
    for i in range(seg):
        m = 2 * math.pi * (i + 0.5) / seg
        dr = u * math.cos(m) + Vector((0, 0, 1)) * math.sin(m)
        g.face([P_(i, R, 0.0), P_(i + 1, R, 0.0), P_(i + 1, R, 0.24), P_(i, R, 0.24)], "black", tuple(dr))
        g.face([P_(i, R, 0.24), P_(i + 1, R, 0.24), P_(i + 1, r, 0.30), P_(i, r, 0.30)], "black", tuple(n), shade=1.6)
        g.face([P_(i, r, 0.30), P_(i + 1, r, 0.30), P_(i + 1, r, 0.0), P_(i, r, 0.0)], "black", tuple(-dr), shade=0.7)
    for s in (-0.3, 0.3):
        g.beam(tuple(c + u * s + Vector((0, 0, 0.42)) + n * 0.1), tuple(c + u * s * 0.8 + Vector((0, 0, 0.9)) - n * 0.02), 0.05, 0.05, "metal")


def cafe_set(g, x, y, z, seed):
    r = random.Random(seed)
    g.cyl(x, y, z, z + 0.72, 0.04, 5, "metal")
    g.cyl(x, y, z + 0.72, z + 0.76, 0.40, 8, "white")
    for k in range(3):
        ang = r.uniform(0, 0.8) + k * 2 * math.pi / 3
        uu = Vector((math.cos(ang), math.sin(ang)))
        cc = Vector((x, y)) + uu * 0.68
        obox(g, cc, uu, 0.2, 0.2, z + 0.42, z + 0.47, "wood_mid", bottom=True)
        obox(g, cc + uu * 0.19, uu, 0.02, 0.2, z + 0.47, z + 0.86, "wood_mid")
        for q in (-0.15, 0.15):
            g.beam((cc.x + q, cc.y + q, z), (cc.x + q, cc.y + q, z + 0.42), 0.04, 0.04, "metal")


def white_parasol(g, x, y, z, s=1.5, h=3.0, sw="awn_white"):
    """Big square café parasol (ref 02)."""
    g.cyl(x, y, z, z + h + 0.75, 0.05, 6, "wood_mid")
    obox(g, (x, y), U, 0.32, 0.32, z, z + 0.12, "concrete")
    c = Vector((x, y))
    cr = [c + U * s * a + N * s * b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    top = (x, y, z + h + 0.7)
    for i in range(4):
        a, b = cr[i], cr[(i + 1) % 4]
        m = (a + b) / 2 - c
        pa, pb = (a.x, a.y, z + h), (b.x, b.y, z + h)
        g.face([pa, pb, top], sw, (m.x, m.y, 1.5), shade=1.0 - 0.04 * (i % 2))
        lo = [(a.x, a.y, z + h - 0.22), (b.x, b.y, z + h - 0.22), pb, pa]
        g.face(lo, sw, (m.x, m.y, 0), shade=0.94)
        inn = 0.02
        g.face([(p[0] - m.x * inn, p[1] - m.y * inn, p[2]) for p in lo], sw, (-m.x, -m.y, 0), shade=0.62)
        g.face([(pa[0], pa[1], pa[2] - 0.03), (pb[0], pb[1], pb[2] - 0.03), (top[0], top[1], top[2] - 0.03)], sw, (-m.x, -m.y, -1.5), shade=0.62)


def awning(g, F, a0, a1, z, depth, sw="awn_white"):
    """Flat café awning: fabric slope out from the wall plus a short valance."""
    p = [F.p(a0, z, 0.0), F.p(a1, z, 0.0), F.p(a1, z - 0.45, depth), F.p(a0, z - 0.45, depth)]
    g.face(p, sw, tuple(Vector(F.n) * 0.4 + Vector((0, 0, 1))))
    g.face(p[::-1], sw, tuple(-Vector(F.n) * 0.4 - Vector((0, 0, 1))), shade=0.62)
    v = [F.p(a0, z - 0.45, depth), F.p(a1, z - 0.45, depth), F.p(a1, z - 0.75, depth), F.p(a0, z - 0.75, depth)]
    g.face(v, sw, tuple(F.n), shade=0.95)
    g.face(v[::-1], sw, tuple(-Vector(F.n)), shade=0.6)
    for aa in (a0 + 0.1, a1 - 0.1):
        g.beam(F.p(aa, z - 0.05, 0.0), F.p(aa, z - 0.47, depth), 0.04, 0.04, "metal")


def roof(g, a0, a1, h, z0, sw="concrete"):
    g.face([P(a0, D0, z0 + h - 0.02), P(a0, D1, z0 + h - 0.02), P(a1, D1, z0 + h - 0.02), P(a1, D0, z0 + h - 0.02)],
           sw, (0, 0, 1), shade=0.95)


# ---------------------------------------------------------------- props, people
SKIN = ("skin_dark", "wood_light", "bread", "cat")
TOPS = ("red", "mustard", "green_dark", "white", "fabric_purple", "teal_dark", "coral", "sky", "oxblood", "fabric_blue")
LEGS = ("fabric_blue", "black", "khaki", "wood_dark", "fabric_blue")


def person(g, x, y, z, yaw, seed, pose="stand", carry=None):
    r = random.Random(seed)
    top, leg, skin = r.choice(TOPS), r.choice(LEGS), r.choice(SKIN)
    hair = r.choice(("black", "wood_dark", "wood_mid", "black"))
    h = r.uniform(0.92, 1.05)
    fw = Vector((math.cos(yaw), math.sin(yaw), 0))
    rt = Vector((math.sin(yaw), -math.cos(yaw), 0))
    Q = lambda f, s, zz: (x + fw.x * f + rt.x * s, y + fw.y * f + rt.y * s, z + zz * h)
    hip = 0.82
    if pose == "sit":
        hip = 0.48
        for s in (-0.1, 0.1):
            g.beam(Q(0.0, s, hip), Q(0.42, s, hip), 0.13, 0.14, leg)
            g.beam(Q(0.42, s, hip), Q(0.45, s, 0.05), 0.11, 0.12, leg)
            g.beam(Q(0.42, s, 0.0), Q(0.58, s, 0.0), 0.1, 0.1, "black")
    else:
        stride = 0.18 if pose == "walk" else 0.0
        for s, k in ((-0.1, 1), (0.1, -1)):
            g.beam(Q(stride * k, s, 0.04), Q(0.0, s, hip), 0.13, 0.14, leg)
            g.beam(Q(stride * k - 0.02, s, 0.0), Q(stride * k + 0.18, s, 0.0), 0.1, 0.1, "black")
    g.beam(Q(0, 0, hip - 0.04), Q(0, 0, hip + 0.6), 0.36, 0.22, top)
    g.beam(Q(0, 0, hip + 0.56), Q(0, 0, hip + 0.64), 0.42, 0.24, top)
    for s, k in ((-0.23, 1), (0.23, -1)):
        sw = 0.12 if pose == "walk" else 0.04
        g.beam(Q(0, s, hip + 0.6), Q(sw * k, s * 1.08, hip + 0.1), 0.09, 0.09, top)
        g.beam(Q(sw * k, s * 1.08, hip + 0.1), Q(sw * k + 0.02, s * 1.08, hip + 0.0), 0.07, 0.07, skin)
    g.beam(Q(0, 0, hip + 0.64), Q(0, 0, hip + 0.72), 0.09, 0.09, skin)
    g.sphere(Q(0.0, 0, hip + 0.84), 0.115, 7, 4, skin)
    g.sphere(Q(-0.03, 0, hip + 0.88), 0.122, 7, 3, hair, sz=0.85)
    if carry == "bag":
        g.beam(Q(-0.18, 0, hip + 0.18), Q(-0.18, 0, hip + 0.55), 0.3, 0.14, r.choice(("black", "red", "teal_dark", "mustard")))
    g.ground_shadow(x, y, 0.32, 0.32, z, 0.8)


def flagpole(g, x, y, z, h, yaw, key, fw=2.4, r=0.07):
    g.cyl(x, y, z, z + h, r, 8, "metal_light", r1=r * 0.65)
    g.sphere((x, y, z + h + 0.06), r * 1.3, 6, 3, "metal_light")
    u = Vector((math.cos(yaw), math.sin(yaw), 0))
    fh = fw / 1.5
    zt = z + h - 0.1
    p0 = Vector((x, y, zt - fh))
    mid = p0 + u * fw * 0.5 + Vector((u.y, -u.x, 0)) * fw * 0.07
    end = p0 + u * fw
    up = Vector((0, 0, fh))
    xr, yr, wr, hr = RECT[key]
    lmq(g, [tuple(p0), tuple(mid), tuple(mid + up), tuple(p0 + up)], (xr, yr, wr / 2, hr), two_sided=True, mirror=True)
    lmq(g, [tuple(mid), tuple(end), tuple(end + up), tuple(mid + up)], (xr + wr / 2, yr, wr / 2, hr), two_sided=True,
        mirror=True)


def quay_edge(a):
    """d of the quay edge (where the land mesh ends) at a."""
    d = 34.0
    while d < 50.0:
        x, y = P2(a, d)
        if not any(t.ray_cast(Vector((x, y, 60.0)), Vector((0, 0, -1)))[0] for t in GROUND):
            return d
        d += 0.05
    return 40.0


def build():
    vis, colc, far = lm_lib.new_scene()
    load_ground()
    z0 = max(ground(*P2(a, d)) for a in (A_W, A_M1, A_E) for d in (D0, D1)) + 0.02
    print("floor datum", round(z0, 3))
    g = G(glob=True, ao=True)
    col = lm_lib.Col()
    sea_F = lambda a0: Fr(P(a0, D1, z0), (U.x, U.y, 0))
    road_F = lambda a1: Fr(P(a1, D0, z0), (-U.x, -U.y, 0))
    yaw_u = math.atan2(U.y, U.x)
    # ---------------- buildings
    piers = main_front(g, sea_F(A_M0), 0.0, A_M1 - A_M0, True)
    main_front(g, road_F(A_M1), 0.0, A_M1 - A_M0, False)
    wing_front(g, sea_F(A_M1), 0.0, A_E - A_M1, True, 300)
    wing_front(g, road_F(A_E), 0.0, A_E - A_M1, False, 400)
    annex_front(g, sea_F(A_W), 0.0, A_M0 - A_W, True)
    annex_front(g, road_F(A_M0), 0.0, A_M0 - A_W, False)
    end_wall(g, Fr(P(A_W, D0, z0), (N.x, N.y, 0)), 0.0, D1 - D0, H_ANNEX, (4.0, 10.0))
    end_wall(g, Fr(P(A_E, D1, z0), (-N.x, -N.y, 0)), 0.0, D1 - D0, H_WING, (4.0, 10.0))
    # the main block's sides above its neighbours carry the sign up and down the street
    for a, u, org, h0 in ((A_M0, N, P(A_M0, D0, z0 + H_ANNEX), H_ANNEX), (A_M1, -N, P(A_M1, D1, z0 + H_WING), H_WING)):
        F = Fr(org, (u.x, u.y, 0))
        W_, H_ = D1 - D0, H_MAIN - h0
        quad(g, F, 0, W_, -0.3, H_ - 0.3, 0.0, "b_cream", 0.97)
        g.fbox(F, -0.4, W_ + 0.4, H_ - 0.3, H_, -0.2, 0.3, "b_white", skip=("back",))
        g.fbox(F, 0.0, W_, 0.0, 0.25, 0.0, 0.16, "b_white", skip=("back",))
        am_e = 6.0 if a == A_M0 else W_ - 6.0        # toward the road, high enough to clear the lower roof in front
        bau_lettering(g, F, am_e, H_ - 2.15, 0.0, 1.32, lines=False)
    roof(g, A_W, A_M0, H_ANNEX, z0)
    roof(g, A_M0, A_M1, H_MAIN, z0)
    roof(g, A_M1, A_E, H_WING, z0)
    for a, d, hx, hy, hh in ((10.0, 18.0, 1.6, 1.0, 1.4), (24.0, 21.0, 2.2, 1.2, 1.1), (45.0, 18.0, 1.5, 1.0, 1.0), (60.0, 21.0, 1.2, 1.2, 1.2)):
        zt = z0 + (H_MAIN if a < A_M1 else H_WING)
        obox(g, P2(a, d), U, hx, hy, zt - 0.05, zt + hh, "metal_light", 0.9)
        for k in range(3):
            obox(g, P2(a, d), U, hx + 0.03, hy + 0.03, zt + hh * (0.25 + 0.22 * k), zt + hh * (0.25 + 0.22 * k) + 0.07, "steel")
    # ---------------- signs
    Fs, Ft = sea_F(A_M0), road_F(A_M1)
    am = (A_M1 - A_M0) / 2
    z_sign = (Z_ATT + 0.3 + H_MAIN - 0.3) / 2
    bau_lettering(g, Fs, am, z_sign, 0.42, 1.45, english=True)
    bau_lettering(g, Ft, am, z_sign, 0.42, 1.45)
    cx0, cx1, cdep = entrance(g, Ft, am)
    s_ = G(glob=True, ao=True)
    blade(s_, 5.7, D0, 3.35, z0 + 5.7, z0 + 20.6, 1.2)
    blade(s_, 68.1, D0, 3.1, z0 + 5.2, z0 + 16.6, 1.0)
    for x, key in ((piers[0] + 0.65, "ban_pink"), (piers[1] + 0.65, "ban_navy"), (piers[2] + 0.65, "ban_white")):
        pier_banner(s_, Ft, x, 10.9, 0.62, key)
    Fg = road_F(A_E)
    bay = (A_E - A_M1 - 0.75) / 7
    for k, key in ((1, "ban_white"), (3, "ban_pink"), (5, "ban_navy")):
        pier_banner(s_, Fg, bay * k + 0.375, 9.3, 0.68, key)
    # ---------------- building collision
    for a0, a1, h in ((A_W, A_M0, H_ANNEX), (A_M0, A_M1, H_MAIN), (A_M1, A_E, H_WING)):
        col.prism([P2(a0, D0), P2(a1, D0), P2(a1, D1), P2(a0, D1)], z0 - 1.0, z0 + h)
    for F in (Fs, Ft):
        for pa in piers:
            col.box(F.p(pa + 0.65, 0, 0.31)[:2], (U.x, U.y), 0.72, 0.31, z0 - 1.0, z0 + 4.4)
    for px in (cx0 + 0.3, cx1 - 0.3):
        c = Ft.p(px, 0, cdep - 0.25)
        g.cyl(c[0], c[1], z0 - 0.1, z0 + 3.36, 0.11, 8, "b_white")
        col.box(c[:2], (U.x, U.y), 0.14, 0.14, z0 - 1.0, z0 + 3.3)
    # ---------------- sea garden
    q = G(ao=True)

    def pave(gx, a0, a1, d0, d1, sw, zoff, shade=1.0, nx=1):
        for i in range(nx):
            aa0, aa1 = a0 + (a1 - a0) * i / nx, a0 + (a1 - a0) * (i + 1) / nx
            gx.face([(*P2(aa0, d0), z0 + zoff), (*P2(aa1, d0), z0 + zoff), (*P2(aa1, d1), z0 + zoff), (*P2(aa0, d1), z0 + zoff)],
                    sw, (0, 0, 1), shade=shade * (0.96 + 0.08 * (i % 2)))
    def slabs(gx, a0, a1, d0, d1, zoff):
        """Paving with joints: the kit's 2 m paver tile, cut on its own grid."""
        for i in range(math.floor(a0 / 2), math.ceil(a1 / 2)):
            for j in range(math.floor(d0 / 2), math.ceil(d1 / 2)):
                a, b = max(a0, 2.0 * i), min(a1, 2.0 * i + 2)
                c, d = max(d0, 2.0 * j), min(d1, 2.0 * j + 2)
                if b - a > 1e-4 and d - c > 1e-4:
                    ring = ((a, d), (b, d), (b, c), (a, c))
                    gx._push([(*P2(*p), z0 + zoff) for p in ring], [kit_lib.tile_uv("paver", p / 2 - i, e / 2 - j) for p, e in ring],
                             [(0.80, 0.84, 0.90, 1.0)] * 4, 0, False)
    slabs(q, A_W - 1.0, A_E + 1.0, D1, 31.0, 0.02)
    slabs(q, 15.5, 22.5, 31.0, 35.2, 0.02)
    slabs(q, 44.0, 47.0, 31.0, 35.2, 0.02)
    slabs(q, 61.0, A_E, 31.0, 35.2, 0.02)
    for a0, a1 in ((A_W, 15.5), (22.5, 44.0), (47.0, 61.0)):
        pave(q, a0, a1, 31.5, 34.6, "plant", 0.05, 1.0, 5)
        for d0, d1 in ((31.5, 31.85), (34.25, 34.6)):
            obox(q, P2((a0 + a1) / 2, (d0 + d1) / 2), U, (a1 - a0) / 2, (d1 - d0) / 2, z0, z0 + 0.45, "plant_dark", 0.95)
        for ae in (a0 + 0.06, a1 - 0.06):
            obox(q, P2(ae, 33.05), U, 0.08, 1.2, z0 - 0.02, z0 + 0.13, "b_white", 0.9)
        n = int((a1 - a0) / 1.1)
        for i in range(n):          # red bedding flowers along the hedge (ref 01)
            x, y = P2(a0 + (a1 - a0) * (i + 0.5) / n, 32.05)
            flower_clump(q, x, y, z0 + 0.06, 0.24, ("flower_red", "flower_red", "flower_yel")[i % 3], random.Random(i))
    for a0, a1 in ((23.5, 43.5), (47.5, 60.5)):       # red-brown planter wall round the terrace (ref 02)
        c = P2((a0 + a1) / 2, 31.2)
        obox(q, c, U, (a1 - a0) / 2, 0.28, z0, z0 + 0.65, "rust", 0.95)
        obox(q, c, U, (a1 - a0) / 2 - 0.05, 0.2, z0 + 0.65, z0 + 0.92, "plant", 1.0)
        col.box(c, (U.x, U.y), (a1 - a0) / 2, 0.28, z0 - 0.5, z0 + 0.65)
    # flag row in front of the main block (refs/bau/01): İstanbul Büyükşehir Belediyesi, BAU, EU, Turkish
    for i, key in enumerate(("flag_ibb", "flag_bau", "flag_eu", "flag_tr")):
        x, y = P2(4.0 + i * 2.7, 33.0)
        flagpole(q, x, y, z0 + 0.05, 10.5, yaw_u + 0.35, key, 2.3)
        obox(q, (x, y), U, 0.25, 0.25, z0, z0 + 0.3, "concrete")
        col.box((x, y), (U.x, U.y), 0.25, 0.25, z0 - 0.5, z0 + 0.3)
    bx, by = P2(25.8, 33.1)
    booth(q, col, bx, by, z0 + 0.03, yaw_u)
    for i, a in enumerate((9.0, 29.0, 34.0, 39.0, 50.5, 56.0)):
        x, y = P2(a, 29.4)
        white_parasol(q, x, y, z0 + 0.02)
        cafe_set(q, x + 0.7, y + 0.2, z0 + 0.02, i)
    tubs = (-1.0, 5.5, 12.0, 26.0, 32.5, 39.0, 49.5, 56.0)
    for i, a in enumerate(tubs):
        x, y = P2(a, 35.7)
        granite_tub(q, x, y, z0 + 0.0, i)
        col.box((x, y), (U.x, U.y), 0.7, 0.7, z0 - 0.5, z0 + 0.7)
        if i in (0, 1, 3, 4, 6):
            plank_bench(q, col, P2(a + 0.72, 35.7), P2(tubs[i + 1] - 0.72, 35.7), z0)
    for i, a in enumerate((14.4, 30.3, 42.9, 48.2)):
        x, y = P2(a, 33.0)
        pom_tree(q, x, y, z0 + 0.04, 3.4, 20 + i)
        col.box((x, y), (U.x, U.y), 0.5, 0.5, z0 - 0.5, z0 + 1.5)
    # the huge plane tree right of the entrance, purple-leaved plums left of it (refs 01, 02)
    x, y = P2(35.5, 33.0)
    place(q, kit_piece("K_tree_plane"), x, y, z0 + 0.04, 0.6, 1.1, 1.3)
    col.box((x, y), (U.x, U.y), 0.5, 0.5, z0 - 0.5, z0 + 3.0)
    for i, (a, d) in enumerate(((-1.6, 33.0), (57.5, 33.0))):
        x, y = P2(a, d)
        plum_tree(q, x, y, z0 + 0.04, 60 + i)
        col.box((x, y), (U.x, U.y), 0.35, 0.35, z0 - 0.5, z0 + 3.0)
    x, y = P2(45.5, 35.2)
    q.cyl(x, y, z0, z0 + 9.0, 0.11, 8, "metal", r1=0.07)
    for s in (-1, 1):
        e = Vector((x, y, z0 + 8.9)) + Vector((U.x, U.y, 0)) * 0.9 * s
        q.beam((x, y, z0 + 8.7), tuple(e), 0.06, 0.06, "metal")
        KM.lantern(q, tuple(e - Vector((0, 0, 0.35))), 1.3)
    kiosk(q, col, 65.0, 33.4, z0)
    aframe(q, *P2(62.2, 34.8), z0, yaw_u + 0.2)
    # ---------------- quay: big flag, tyre fenders (the railing is the city's own)
    fx, fy = P2(60.0, 37.3)
    fz = ground(fx, fy)
    q.cyl(fx, fy, fz, fz + 0.5, 0.75, 10, "stone_light")
    flagpole(q, fx, fy, fz + 0.5, 25.0, yaw_u - 0.3, "flag_tr", 7.2, r=0.2)
    col.box((fx, fy), (U.x, U.y), 0.75, 0.75, fz - 0.5, fz + 0.5)
    edges = {a: quay_edge(a) for a in range(-24, 80, 2)}
    print("quay edge", {a: round(d, 2) for a, d in edges.items() if a % 10 == 0})
    ed = lambda a: edges[2 * math.floor(a / 2)] + (edges[2 * math.floor(a / 2) + 2] - edges[2 * math.floor(a / 2)]) * ((a / 2) % 1.0)
    for i in range(20):
        a = -21.0 + 4.9 * i
        if a > 76.5:
            break
        d = ed(a)
        t = Vector(P2(a + 0.5, ed(a + 0.5))) - Vector(P2(a - 0.5, ed(a - 0.5)))
        nn = Vector((t.y, -t.x)).normalized()
        if nn.dot(N) < 0:
            nn = -nn
        x, y = P2(a, d)
        tyre(q, x + nn.x * 0.28, y + nn.y * 0.28, z0 - 0.62, nn)
    # students: terrace, path, lawn, by the booth, on the quay
    people = ((28.4, 28.9, 0.4, "sit", None), (34.9, 30.0, 3.5, "sit", "bag"), (50.0, 30.0, 2.0, "sit", None), (9.9, 29.0, 1.2, "sit", "bag"),
              (19.0, 33.0, 1.85, "walk", "bag"), (20.2, 31.8, -1.7, "walk", None), (18.2, 29.0, 0.2, "stand", "bag"), (18.9, 28.8, 3.3, "stand", None),
              (45.5, 33.5, 1.6, "walk", "bag"), (64.4, 35.6, 1.57, "stand", None), (65.6, 35.7, 1.4, "stand", "bag"), (1.8, 35.7, -1.57, "sit", None),
              (29.4, 35.7, -1.2, "sit", "bag"))
    for k, (a, d, yaw, pose, carry) in enumerate(people):
        x, y = P2(a, d)
        person(q, x, y, z0 + 0.03, yaw_u + yaw, 500 + k, pose, carry)
    # ---------------- street side
    r = G(ao=True)
    slabs(r, A_W - 1.0, A_E + 1.0, 10.6, D0, 0.0)
    # library bays: iron railing, bedding strip, clipped trees (ref 08)
    iron_rail(r, col, 53.4, 66.6, 10.75, z0)
    pave(r, 53.5, 66.5, 10.95, 11.9, "plant", 0.05, 1.0, 4)
    obox(r, P2(60.0, 11.97), U, 6.5, 0.07, z0, z0 + 0.14, "b_white")
    for i in range(12):
        x, y = P2(54.0 + 1.1 * i, 11.15)
        flower_clump(r, x, y, z0 + 0.06, 0.27, ("flower_red", "flower_yel", "flower_pink")[i % 3], random.Random(40 + i))
    iron_rail(r, col, 36.6, 41.8, 10.75, z0)
    iron_rail(r, col, 43.6, 47.6, 10.75, z0)
    for i, (a, d) in enumerate(((57.6, 11.45), (48.6, 11.3), (35.6, 11.3), (9.3, 11.2), (27.4, 11.2))):
        x, y = P2(a, d)
        pom_tree(r, x, y, z0, 3.1, i)
        col.box((x, y), (U.x, U.y), 0.5, 0.5, z0 - 0.5, z0 + 1.5)
    # campus café tables behind the railing
    for i, a in enumerate((38.2, 40.6, 44.6, 46.4)):
        x, y = P2(a, 11.75)
        cafe_set(r, x, y, z0, 30 + i)
    # entrance flags (ref 08), bicycles, scooters, benches, menu board
    for a, key in ((28.9, "flag_tr"), (34.4, "flag_blue")):
        x, y = P2(a, 10.35)
        flagpole(r, x, y, z0, 8.6, yaw_u + 0.12, key, 1.9)
        obox(r, (x, y), U, 0.22, 0.22, z0, z0 + 0.3, "concrete")
        col.box((x, y), (U.x, U.y), 0.22, 0.22, z0 - 0.5, z0 + 2.0)
    bike_rack(r, 30.4, 33.6, 11.6, z0)
    for i, (a, sw) in enumerate(((30.75, "red"), (31.55, "teal_dark"), (32.35, "mustard"), (33.15, "blue"))):
        bike(r, *P2(a, 11.6), z0, math.atan2(N.y, N.x) + 0.12 * (i % 2), sw)
    col.box(P2(32.0, 11.6), (U.x, U.y), 1.8, 0.75, z0 - 0.5, z0 + 0.9)
    for i, (a, key) in enumerate(((1.6, "K_scooter_white"), (2.9, "K_scooter_mustard"))):
        x, y = P2(a, 11.4)
        place(r, kit_piece(key), x, y, z0, math.atan2(N.y, N.x) + 0.15 * i)
        col.box((x, y), (N.x, N.y), 0.95, 0.35, z0 - 0.5, z0 + 1.0)
    # the city's lamp and bin stood in front of the entrance sign: moved along the kerb
    x, y = P2(36.9, 8.5)
    place(r, kit_piece("K_lamp_street"), x, y, z0 - 0.02, math.radians(-164.9))
    col.box((x, y), (U.x, U.y), 0.14, 0.14, z0 - 0.5, z0 + 3.0)
    x, y = P2(52.8, 8.8)
    place(r, kit_piece("K_trash"), x, y, z0 - 0.02, math.radians(-164.9))
    col.box((x, y), (U.x, U.y), 0.65, 0.4, z0 - 0.5, z0 + 1.1)
    aframe(r, *P2(42.7, 10.9), z0, yaw_u)
    for a in (50.0, 12.0):
        x, y = P2(a, 11.7)
        place(r, kit_piece("K_bench"), x, y, z0, yaw_u + math.pi)
        col.box((x, y), (U.x, U.y), 1.0, 0.35, z0 - 0.5, z0 + 0.45)
    students = ((16.6, 10.4, 1.6, "walk", "bag"), (19.9, 10.5, -1.5, "stand", None), (20.6, 10.2, 1.9, "stand", "bag"), (21.0, 10.8, 3.0, "stand", "bag"),
                (38.9, 11.6, 2.8, "sit", None), (44.0, 11.5, 0.1, "sit", "bag"), (50.3, 11.55, -4.71, "sit", None), (51.7, 11.0, 2.9, "stand", "bag"),
                (30.0, 10.4, 0.0, "walk", "bag"), (57.5, 10.1, 3.14, "walk", None), (3.9, 10.9, 2.6, "stand", "bag"))
    for k, (a, d, yaw, pose, carry) in enumerate(students):
        x, y = P2(a, d)
        person(r, x, y, z0, yaw_u + yaw, 700 + k, pose, carry)
    # ---------------- meshes
    parts = (("lmx_bau", g), ("lmx_bau_signs", s_), ("lmx_bau_garden", q), ("lmx_bau_front", r))
    tris = 0
    for name, gx in parts:
        lm_lib.add_mesh(vis, name, lm_lib.to_mesh(gx, name))
        tris += gx.tris()
        print("mesh", name, gx.tris())
    lm_lib.add_mesh(colc, "COL_landmarks_bau", col.mesh("COL_landmarks_bau"))
    # far stand-in: plain bodies well inside the walls
    fr = G(glob=True)
    for a0, a1, z1, sw in ((A_W + 0.6, A_M0 + 1.5, H_ANNEX - 0.4, "b_cream"), (A_M1 - 1.5, A_E - 0.6, H_WING - 0.4, "b_glass_d")):
        fr.prism([P(a, d, z0) for a, d in ((a0, D0 + 1.5), (a1, D0 + 1.5), (a1, D1 - 1.5), (a0, D1 - 1.5))],
                 [P(a, d, z0 + z1) for a, d in ((a0, D0 + 1.5), (a1, D0 + 1.5), (a1, D1 - 1.5), (a0, D1 - 1.5))], sw, True)
    for i0, z_a, z_b, sw in ((1.5, 0.0, Z_ATT + 0.1, "b_glass_d"), (0.35, Z_ATT + 0.1, H_MAIN - 0.4, "b_cream")):
        ring = [(A_M0 + 0.35, D0 + i0), (A_M1 - 0.35, D0 + i0), (A_M1 - 0.35, D1 - i0), (A_M0 + 0.35, D1 - i0)]
        fr.prism([P(*p, z0 + z_a) for p in ring], [P(*p, z0 + z_b) for p in ring], sw, True)
    lm_lib.add_mesh(far, "lmf_bau", lm_lib.to_mesh(fr, "lmf_bau"))
    print("LM_VIS triangles", lm_lib.stats(vis), "LM_FAR", lm_lib.stats(far))
    # ---------------- patch
    sq = lambda a0, a1, d0, d1: [list(P2(a0, d0)), list(P2(a1, d0)), list(P2(a1, d1)), list(P2(a0, d1))]
    patch = {
        "bld_clear": [sq(-5.5, 70.6, 10.6, 35.5)],
        "spots": {"bau": list(P2((A_M0 + A_M1) / 2, (D0 + D1) / 2))},
        "dress_clear": [
            # the old shop row's leftovers on the sidewalk, and the street trees between the lanes and the signs
            {"poly": sq(A_W - 0.5, A_E + 1.0, 9.0, 13.0), "kinds": ["K_"]},
            {"poly": sq(A_W, A_E, 8.05, 9.6), "kinds": ["K_tree", "K_tea", "K_stool", "K_pot", "K_bucket", "K_crate", "K_scooter"]},
            {"poly": sq(22.0, 30.0, 8.05, 9.6), "kinds": ["K_lamp", "K_trash"]},
        ],
    }
    lm_lib.save(GROUP, patch)
    print("SAVED", GROUP, "tris", tris)


build()
