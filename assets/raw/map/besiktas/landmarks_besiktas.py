# Beşiktaş bespoke pieces for dress_city.py (MAP_LAYOUT=besiktas): dress(ns) runs after the generic city geometry
# with dress_city's globals and adds, into CITY / COL / the vista check:
#   Tripo signature models (tripo_prepped.blend from tripo_prep.py: vertex colour on M_kit, no textures):
#     Kartal on a rock in a stone-ringed pool on the roundabout, Barbaros on a stepped plinth on the iskele square,
#     the iskele terminal on a widened pier head with the vapur docked alongside, the stadium on its levelled block
#     (+ a cheap far ring merged into city_ground, which is always loaded), the Dolmabahçe clock tower inside the
#     palace wall.
#   Dolmabahçe: the cream palace wall with gates along the coast road, a long palace silhouette by the sea, lawns
#     and card trees in the grounds. Yıldız Parkı: stone wall with a gate, a deep wall of card trees behind it.
#   The three road-works seams (stub, barriers, cones, a "YOL ÇALIŞMASI" sign), the balık pazarı fish counters,
#   lawns recoloured on the land mesh, and the designer anchors (anchors_besiktas.py -> collection ANCHORS).
# Collision: every solid piece adds a prism to dress_city's lmc (COL_landmarks); overhead parts to lmt.
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

import kit_lib
from kit_lib import G
import plan as PL
import bespoke as BS
import dress_besiktas as DB

HERE = os.path.dirname(os.path.abspath(__file__))
L, LG = PL.L, PL.G
CH, SW = PL.CH, PL.SW
FONT = "C:/Windows/Fonts/arialbd.ttf"

ns = None   # dress_city globals while dress() runs
rng = random.Random(1923)


# ---------------------------------------------------------------- small geometry helpers
def obox(g, c, u, hx, hy, z0, z1, sw, shade=1.0, zr=None, skip_bottom=True):
    """Box centred on c (x, y), local x along unit u, half sizes hx, hy, from z0 to z1."""
    n = (-u[1], u[0])
    ring = lambda z: [(c[0] + u[0] * a + n[0] * b, c[1] + u[1] * a + n[1] * b, z)
                      for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
    r0, r1 = ring(z0), ring(z1)
    zr = zr or (z0, z1)
    cc = (c[0], c[1], (z0 + z1) / 2)
    for i in range(4):
        j = (i + 1) % 4
        pts = [r0[i], r0[j], r1[j], r1[i]]
        fc = [sum(p[k] for p in pts) / 4 for k in range(3)]
        g.face(pts, sw, (fc[0] - cc[0], fc[1] - cc[1], 0), zr, shade)
    g.face(r1, sw, (0, 0, 1), zr, shade)
    if not skip_bottom:
        g.face(r0, sw, (0, 0, -1), zr, shade)


def rect(c, u, hx, hy):
    n = (-u[1], u[0])
    return [(c[0] + u[0] * a + n[0] * b, c[1] + u[1] * a + n[1] * b) for a, b in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]


def col_box(c, u, hx, hy, z0, z1, thin=False):
    (ns["lmt"] if thin else ns["lmc"]).append((rect(c, u, hx, hy), z0, z1))


def col_circle(c, r, z0, z1, n=20):
    ns["lmc"].append((ns["circle"](c[0], c[1], r, n), z0, z1))


def lumpy(g, c, rx, ry, rz, seg, rings, sw, amp, seed, shade_jit=0.12, z_floor=None):
    """Irregular rock: a squashed sphere with per-vertex radial noise, faces shaded unevenly (painted planes)."""
    r_ = random.Random(seed)
    rows = []
    for j in range(rings + 1):
        ph = math.pi * j / rings
        row = []
        for i in range(seg):
            th = 2 * math.pi * i / seg
            k = 1.0 + r_.uniform(-amp, amp) if 0 < j < rings else 1.0
            z = c[2] - rz * math.cos(ph) * k
            if z_floor is not None:
                z = max(z, z_floor)
            row.append((c[0] + rx * math.sin(ph) * math.cos(th) * k, c[1] + ry * math.sin(ph) * math.sin(th) * k, z))
        rows.append(row)
    zr = (c[2] - rz, c[2] + rz)
    for j in range(rings):
        for i in range(seg):
            k = (i + 1) % seg
            pts = [rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]]
            if j == 0:
                pts = [rows[0][0], rows[1][k], rows[1][i]]
            elif j == rings - 1:
                pts = [rows[j][i], rows[j][k], rows[rings][0]]
            fc = [sum(p[q] for p in pts) / len(pts) for q in range(3)]
            g.face(pts, sw, (fc[0] - c[0], fc[1] - c[1], fc[2] - c[2]), zr, 1.0 + r_.uniform(-shade_jit, shade_jit))


def card_tree(g, x, y, z, h, w, shade=1.0, trunk=True):
    """Cheap tree: a trunk and three crossed leaf cards from the kit atlas (the leaf class in cityMap)."""
    if trunk:
        obox(g, (x, y), (1, 0), 0.18 * w / 6, 0.18 * w / 6, z - 0.2, z + h * 0.45, "wood_dark", 0.9)
    a0 = rng.uniform(0, math.pi)
    for k in range(3):
        a = a0 + k * math.pi / 3
        d = (math.cos(a), math.sin(a))
        z0, z1 = z + h * 0.22, z + h
        pts = [(x - d[0] * w / 2, y - d[1] * w / 2, z0), (x + d[0] * w / 2, y + d[1] * w / 2, z0),
               (x + d[0] * w / 2, y + d[1] * w / 2, z1), (x - d[0] * w / 2, y - d[1] * w / 2, z1)]
        g.card(pts, "tree", (-d[1], d[0], 0), shade=shade)


def text_faces(g, text, o, right, up, height, sw, size_w=None):
    """Text as flat mesh faces (a font curve evaluated once), on the plane through o spanned by right / up."""
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = text
    if os.path.exists(FONT):
        cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = 1.0
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    k = height / max(1e-6, max(ys) - min(ys))
    if size_w:
        k = min(k, size_w / max(1e-6, max(xs) - min(xs)))
    o, r, u = Vector(o), Vector(right).normalized(), Vector(up).normalized()
    nrm = tuple(r.cross(u))
    for p in me.polygons:
        pts = [tuple(o + r * (me.vertices[i].co.x * k) + u * (me.vertices[i].co.y * k)) for i in p.vertices]
        g.face(pts, sw, nrm, None, 1.0)
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)


def ground(p):
    return ns["P"].land_h(p)


# ---------------------------------------------------------------- Tripo models
def load_tripo():
    path = os.path.join(HERE, "tripo_prepped.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith("TRIPO_")]
    out = {}
    for ob in dst.objects:
        ob.data.materials.clear()
        ob.data.materials.append(kit_lib.MAT["M_kit"])
        out[ob.name[6:]] = ob
    return out


def place(ob, name, loc, yaw, targets):
    ob.name = "lm_" + name
    # bake the turn into the mesh: a bare rotation_euler on these appended objects never reached the export
    ob.data.transform(Matrix.Rotation(yaw, 4, "Z"))
    ob.location = loc
    ob.rotation_euler = (0, 0, 0)
    ns["CITY"].objects.link(ob)
    ca, sa = math.cos(yaw), math.sin(yaw)
    W = lambda tx, ty, tz: (loc[0] + tx * ca - ty * sa, loc[1] + tx * sa + ty * ca, loc[2] + tz)
    ns["lm_world"][name] = (ob, [W(*t) for t in targets])


# ---------------------------------------------------------------- signature spots
# id: (name_en, name_tr, rough footprint radius m) -> LM_<id> empties, which export_city turns into city.json landmarks
LANDMARK_NAMES = {
    "stadium": ("Tüpraş Stadium", "Tüpraş Stadyumu", 58.0),
    "mosque": ("Dolmabahçe Mosque", "Dolmabahçe Camii", 18.0),
    "saat_kulesi": ("Dolmabahçe Clock Tower", "Dolmabahçe Saat Kulesi", 6.0),
    "kartal": ("Eagle Statue", "Kartal Heykeli", 7.0),
    "iskele": ("Beşiktaş Pier", "Beşiktaş İskelesi", 22.0),
    "barbaros": ("Barbaros Monument", "Barbaros Anıtı", 6.0),
}
AT = {}   # id -> (x, y, z) where each builder actually put its piece


def spot(sid, fallback):
    """((x, y), yaw rad) from layout SPOTS (yaw = Z rotation, model front = local -y), else fallback (x, y, yaw deg)."""
    x, y, yaw = getattr(L, "SPOTS", {}).get(sid, fallback)
    return (x, y), math.radians(yaw)


def landmark_empties():
    """LM_<id> empties with name_en / name_tr / r. The blockout already made bare LM_ anchors for some spots: reuse
    those (a new object would get a .001 name) and move them onto the built piece."""
    for sid, (en, tr, r) in LANDMARK_NAMES.items():
        if sid not in AT:
            print("landmark not built:", sid)
            continue
        name = "LM_" + sid
        o = bpy.data.objects.get(name)
        if o is None or o.type != "EMPTY":
            if o is not None:
                o.name = name + "_old"
            o = bpy.data.objects.new(name, None)
            o.empty_display_type = "ARROWS"
            o.empty_display_size = 6
            ns["CITY"].objects.link(o)
        o.parent = None
        o.location = AT[sid]
        o["name_en"], o["name_tr"], o["r"] = en, tr, float(r)


# ---------------------------------------------------------------- Kartal Meydanı
def fin_eagle(c, z, yaw):
    """The Kartal statue as a stylized fin eagle: a faceted body and head, wings raised in a V of layered steel fins,
    a fanned fin tail, talons on the rock. Every part is a closed volume with outward faces (the kit material is
    single-sided: open fins and inward-facing loft faces read as a hollow, see-through statue). ~1k tris, brushed
    blue-grey steel ('steel') with warm highlights ('metal_light') toward the fin tips."""
    g = G()
    ca, sa = math.cos(yaw), math.sin(yaw)
    K = 1.3
    W = lambda p: (c[0] + K * (p[0] * ca - p[1] * sa), c[1] + K * (p[0] * sa + p[1] * ca), z + K * p[2])
    zr = (z, z + 5.5)
    add = lambda a, b, s=1.0: tuple(a[k] + b[k] * s for k in range(3))
    sub = lambda a, b: tuple(a[k] - b[k] for k in range(3))
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    mean = lambda pts: tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))

    def unit(v):
        n = math.sqrt(sum(q * q for q in v)) or 1.0
        return tuple(q / n for q in v)

    def face(pts, sw, out, shade=1.0):
        """pts in eagle space; out = the outward direction (G.face winds the face to it)."""
        wn = (out[0] * ca - out[1] * sa, out[0] * sa + out[1] * ca, out[2])
        g.face([W(p) for p in pts], sw, wn, zr, shade)

    def tube(rings, sw, tip=None):
        """rings: (centre, ra, rb) hexagons across the local direction, capped at both ends (or a point tip)."""
        R = []
        for i, (cc, ra, rb) in enumerate(rings):
            d = unit(sub(rings[min(i + 1, len(rings) - 1)][0], rings[max(i - 1, 0)][0]))
            u = cross(d, (0, 0, 1))
            u = unit(u) if sum(q * q for q in u) > 1e-6 else (1.0, 0.0, 0.0)
            v = cross(u, d)
            R.append([add(add(cc, u, ra * math.cos(a)), v, rb * math.sin(a))
                      for a in [2 * math.pi * k / 6 + math.pi / 6 for k in range(6)]])
        for i in range(len(R) - 1):
            axis = mean([rings[i][0], rings[i + 1][0]])
            for k in range(6):
                j = (k + 1) % 6
                q = [R[i][k], R[i][j], R[i + 1][j], R[i + 1][k]]
                face(q, sw, sub(mean(q), axis), 0.92 + 0.12 * (k % 2))
        face(R[0], sw, sub(rings[0][0], rings[1][0]))
        if tip:
            for k in range(6):
                q = [R[-1][k], R[-1][(k + 1) % 6], tip]
                face(q, "metal_light", sub(mean(q), rings[-1][0]))
        else:
            face(R[-1], sw, sub(rings[-1][0], rings[-2][0]))

    def fin(root, d, ln, w, up, sw, th=0.14):
        """A kite-shaped steel blade from root along unit d, w wide, th thick along `up` (a closed prism)."""
        dot = sum(up[k] * d[k] for k in range(3))
        nrm = unit(tuple(up[k] - d[k] * dot for k in range(3)))
        side = unit(cross(nrm, d))
        p = lambda a, b: add(add(root, d, a), side, b)
        kite = [p(0, 0), p(ln * 0.35, w / 2), p(ln, 0), p(ln * 0.35, -w / 2)]
        top = [add(q, nrm, th / 2) for q in kite]
        bot = [add(q, nrm, -th / 2) for q in kite]
        mid = mean(kite)
        face(top, sw, nrm)
        face(bot, sw, tuple(-q for q in nrm), 0.9)
        for k in range(4):
            j = (k + 1) % 4
            face([bot[k], bot[j], top[j], top[k]], sw, sub(mean([kite[k], kite[j]]), mid), 0.8)

    # body (tail -> chest), neck, head with the hooked beak
    tube([((0, -1.5, 1.15), 0.22, 0.2), ((0, -0.7, 1.3), 0.5, 0.42), ((0, 0.2, 1.5), 0.58, 0.55),
          ((0, 0.8, 1.85), 0.42, 0.45)], "steel")
    tube([((0, 0.7, 1.8), 0.36, 0.38), ((0, 1.15, 2.25), 0.3, 0.3), ((0, 1.5, 2.4), 0.27, 0.26)], "steel",
         tip=(0.0, 2.05, 2.2))
    # wings: a raised V, seven layered fins each, from up-and-back near the body to out along the span
    for sx in (1, -1):
        sh = (0.45 * sx, 0.35, 1.85)
        arm = unit((sx * 1.0, -0.15, 0.75))
        for i in range(7):
            f = i / 6
            root = add(sh, arm, 1.5 * f)
            d = unit((sx * (0.25 + 0.95 * f), -0.35 + 0.1 * f, 1.0 - 0.45 * f))
            ln = 1.5 + 1.5 * math.sin(math.pi * (0.25 + 0.6 * f))
            fin(root, d, ln, 1.0 - 0.3 * f, (0, 1, 0), "metal_light" if i % 2 else "steel")
            if i % 2 == 0:   # a second, shorter layer in front: the layered feather look
                fin(add(root, (0, 0.16, -0.05)), d, ln * 0.6, 0.8, (0, 1, 0), "steel", 0.1)
    # tail: three fins fanned down and back
    for k in (-1, 0, 1):
        fin((0.0, -1.4, 1.15), unit((0.35 * k, -1.0, -0.45)), 1.3, 0.6, (0, 0, 1), "steel")
    # legs and talons on the rock
    tube([((0, 0.05, -0.1), 0.3, 0.14), ((0, 0.1, 0.6), 0.24, 0.14), ((0, 0.15, 1.2), 0.34, 0.18)], "steel")
    for sx in (1, -1):
        for t in (-0.5, 0.0, 0.5):
            fin((0.2 * sx, 0.1, 0.05), unit((0.3 * t + 0.1 * sx, 1.0, -0.15)), 0.45, 0.16, (0, 0, 1), "metal_light", 0.1)
    return g


def kartal(T):
    (kx, ky), yaw = spot("kartal", (*L.NODES["KM"][:2], 0.0))
    kz = ground((kx, ky))
    R = getattr(L, "ISLAND_R", 6.5)
    g = G(ao=True)
    zr = (kz - 0.5, kz + 8)
    # stone ring wall (pool edge), a flower band inside it, a shallow pool round the rock
    seg = 40
    for i in range(seg):
        a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        ring = lambda r, a, z: (kx + r * math.cos(a), ky + r * math.sin(a), z)
        for (r0, r1, z0, z1, sw) in ((R, R - 0.55, kz - 0.2, kz + 0.62, "stone_light"),):
            g.face([ring(r0, a0, z0), ring(r0, a1, z0), ring(r0, a1, z1), ring(r0, a0, z1)], sw,
                   (math.cos(a0), math.sin(a0), 0), zr, 0.95 + 0.1 * (i % 2))
            g.face([ring(r1, a1, z0 + 0.4), ring(r1, a0, z0 + 0.4), ring(r1, a0, z1), ring(r1, a1, z1)], sw,
                   (-math.cos(a0), -math.sin(a0), 0), zr, 0.85)
            g.face([ring(r0, a0, z1), ring(r0, a1, z1), ring(r1, a1, z1), ring(r1, a0, z1)], "stone_light", (0, 0, 1), zr,
                   1.05)
        # flower band: soil + clumps of red / yellow / pink
        g.face([ring(R - 0.55, a0, kz + 0.48), ring(R - 0.55, a1, kz + 0.48), ring(R - 1.6, a1, kz + 0.48),
                ring(R - 1.6, a0, kz + 0.48)], "plant_dark", (0, 0, 1), zr)
        if i % 2 == 0:
            am = (a0 + a1) / 2
            c = ring(R - 1.05, am, kz + 0.62)
            g.sphere(c, 0.42, 6, 3, ("flower_red", "flower_yel", "flower_pink", "plant")[(i // 2) % 4], sz=0.55)
        g.face([ring(R - 1.6, a0, kz + 0.48), ring(R - 1.6, a1, kz + 0.48), ring(R - 1.6, a1, kz + 0.3),
                ring(R - 1.6, a0, kz + 0.3)], "stone", (-math.cos(a0), -math.sin(a0), 0), zr)
        g.face([ring(R - 1.6, a0, kz + 0.3), ring(R - 1.6, a1, kz + 0.3), ring(0.0, a1, kz + 0.3),
                ring(0.0, a0, kz + 0.3)], "sea", (0, 0, 1), zr, 1.1)
    # the rock: three lumps, the eagle on the tallest
    lumpy(g, (kx, ky, kz + 0.9), 2.9, 2.6, 2.6, 12, 7, "stone", 0.16, 11, z_floor=kz + 0.2)
    lumpy(g, (kx + 1.6, ky - 1.2, kz + 0.6), 1.7, 1.5, 1.3, 9, 5, "stone_light", 0.2, 12, z_floor=kz + 0.2)
    lumpy(g, (kx - 1.7, ky + 0.9, kz + 0.5), 1.5, 1.6, 1.1, 9, 5, "concrete", 0.2, 13, z_floor=kz + 0.2)
    # spray jets round the rock: thin white-blue cones (the pool reads as water)
    for i in range(8):
        a = 2 * math.pi * i / 8 + 0.2
        c = (kx + 3.4 * math.cos(a), ky + 3.4 * math.sin(a))
        g.cyl(c[0], c[1], kz + 0.3, kz + 1.4, 0.12, 6, "white", r1=0.03)
    ns["add_obj"]("lm_kartal_base", g)
    ez = kz + 3.2
    ob = ns["add_obj"]("lm_kartal", fin_eagle((kx, ky), ez, yaw + math.pi))   # the eagle's head is its local +y
    ns["lm_world"]["kartal"] = (ob, [(kx, ky, ez + 2.5), (kx, ky, ez + 4.0), (kx + 2.5, ky, ez + 3.0)])
    col_circle((kx, ky), R, kz - 0.5, kz + 7.5, 24)
    AT["kartal"] = (kx, ky, kz)


# ---------------------------------------------------------------- iskele square: Barbaros
def barbaros(T):
    (sx, sy), _ = DB.CLEAR["statue"]
    z0 = ground((sx, sy))
    g = G(ao=True)
    zr = (z0, z0 + 3)
    g.cyl(sx, sy, z0 - 0.3, z0 + 0.28, 5.0, 28, "stone", smooth_=False, zr=zr)
    g.cyl(sx, sy, z0 + 0.28, z0 + 0.56, 4.1, 28, "stone_light", smooth_=False, zr=zr)
    for i in range(14):   # flowers round the lower step
        a = 2 * math.pi * i / 14
        g.sphere((sx + 4.55 * math.cos(a), sy + 4.55 * math.sin(a), z0 + 0.36), 0.32, 6, 3,
                 ("flower_red", "flower_yel", "plant", "flower_pink")[i % 4], sz=0.6)
    for a in (0.4, 2.0, 3.6, 5.2):   # four bronze anchor bollards round the plinth
        c = (sx + 4.6 * math.cos(a + 0.2), sy + 4.6 * math.sin(a + 0.2))
        g.cyl(c[0], c[1], z0 + 0.28, z0 + 1.0, 0.22, 8, "wood_dark")
    ns["add_obj"]("lm_barbaros_plinth", g)
    yaw = math.radians(DB.BARBAROS_YAW)
    place(T["barbaros"], "barbaros", (sx, sy, z0 + 0.56), yaw, [(0, 0, 7.5), (0, 0, 5), (0, 0, 2.5)])
    col_circle((sx, sy), 5.0, z0 - 0.5, z0 + 0.56, 24)
    AT["barbaros"] = (sx, sy, z0)
    col_box((sx, sy), (math.cos(yaw), math.sin(yaw)), 1.8, 2.1, z0 - 0.5, z0 + 9.5)


# ---------------------------------------------------------------- iskele: pier head, terminal, vapur
def iskele(T):
    (x0, y0), (x1, y1) = L.FERRY_PIER
    Lp = math.hypot(x1 - x0, y1 - y0)
    u = ((x1 - x0) / Lp, (y1 - y0) / Lp)
    n = (-u[1], u[0])
    at = lambda t, l: (x0 + u[0] * t + n[0] * l, y0 + u[1] * t + n[1] * l)
    HW, T0, T1 = 19.0, Lp - 8.0, Lp + 10.0      # the head: 38 m across, 18 m deep
    g = G(ao=True)
    zr = (-3, 6)
    head = [at(T0, -HW), at(T1, -HW), at(T1, HW), at(T0, HW)]
    BS.tile_poly(g, [(p[0], p[1], CH) for p in head], "paver")
    for a, b in zip(head, head[1:] + head[:1]):
        g.face([(a[0], a[1], L.WATER_Z - 0.6), (b[0], b[1], L.WATER_Z - 0.6), (b[0], b[1], CH), (a[0], a[1], CH)], "stone",
               (b[1] - a[1], a[0] - b[0], 0), zr, 0.9)
        # timber fender and the wet line
        g.face([(a[0], a[1], L.WATER_Z - 0.2), (b[0], b[1], L.WATER_Z - 0.2), (b[0], b[1], L.WATER_Z + 0.25),
                (a[0], a[1], L.WATER_Z + 0.25)], "plant_dark", None, zr, 0.6)
    # railing on the two sides and the sea edge (the ferry side keeps a gap at the gangway), bollards
    rails = [(at(T0, -HW), at(T1, -HW)), (at(T1, -HW), at(T1, HW)), (at(T1, HW), at(T0, HW))]
    for k, (a, b) in enumerate(rails):
        Lr = math.dist(a, b)
        d = ((b[0] - a[0]) / Lr, (b[1] - a[1]) / Lr)
        inn = (-d[1], d[0])
        npost = int(Lr / 2.0)
        for i in range(npost + 1):
            t = i / npost * Lr
            if k == 1 and abs(t - Lr / 2 - 8.0) < 4.0:   # gangway opening opposite the vapur's door
                continue
            p = (a[0] + d[0] * t + inn[0] * 0.3, a[1] + d[1] * t + inn[1] * 0.3)
            g.cyl(p[0], p[1], CH, CH + 1.05, 0.05, 6, "teal_dark")
        for zz in (CH + 0.55, CH + 1.05):
            pa = (a[0] + inn[0] * 0.3, a[1] + inn[1] * 0.3, zz)
            pb = (b[0] + inn[0] * 0.3, b[1] + inn[1] * 0.3, zz)
            if k == 1:
                m1 = Lr / 2 + 8.0 - 4.0
                m2 = Lr / 2 + 8.0 + 4.0
                g.beam(pa, (pa[0] + d[0] * m1, pa[1] + d[1] * m1, zz), 0.07, 0.07, "teal_dark")
                g.beam((pa[0] + d[0] * m2, pa[1] + d[1] * m2, zz), pb, 0.07, 0.07, "teal_dark")
            else:
                g.beam(pa, pb, 0.07, 0.07, "teal_dark")
            col_box(((a[0] + b[0]) / 2 + inn[0] * 0.3, (a[1] + b[1]) / 2 + inn[1] * 0.3), d, Lr / 2, 0.15, CH - 0.2,
                    CH + 1.1) if zz > CH + 1 and k != 1 else None
        for i in range(1, 6):
            p = (a[0] + d[0] * Lr * i / 6 + inn[0] * 0.9, a[1] + d[1] * Lr * i / 6 + inn[1] * 0.9)
            g.cyl(p[0], p[1], CH, CH + 0.55, 0.22, 8, "black")
    # lamp posts on the head
    for l in (-HW + 1.5, HW - 1.5):
        p = at(T0 + 1.5, l)
        g.cyl(p[0], p[1], CH, CH + 4.5, 0.09, 6, "black")
        g.sphere((p[0], p[1], CH + 4.7), 0.32, 8, 4, "lamp")
    ns["add_obj"]("lm_iskele_head", g)
    ns["lmc"].append((head, -3.0, CH))   # drivable deck (the blockout pier collides already)
    # sea-edge rail (k = 1) collision with the gangway gap
    a, b = rails[1]
    d = ((b[0] - a[0]) / (2 * HW), (b[1] - a[1]) / (2 * HW))
    for c0, c1 in ((-HW, 4.0), (12.0, HW)):
        mid = (c0 + c1) / 2
        col_box(at(T1 - 0.3, mid), n, (c1 - c0) / 2, 0.15, CH - 0.2, CH + 1.1)
    # terminal: long axis across the pier, door to the shore (DB.ISKELE_FLIP turns it if the model's door is on +x)
    yaw = math.atan2(-n[0], n[1]) + (math.pi if DB.ISKELE_FLIP else 0.0)
    c = at(Lp + 1.0, 0.0)
    th = T["iskele"].dimensions.z
    place(T["iskele"], "iskele", (c[0], c[1], CH - 0.05), yaw, [(0, 0, th * 0.8), (0, 9, th * 0.9), (0, -9, th * 0.9)])
    AT["iskele"] = (c[0], c[1], CH)
    col_box(c, (-math.sin(yaw), math.cos(yaw)), 15.0, 4.9, CH - 1.0, CH + th)
    # the vapur moored along the head's sea face, bow east
    fy = math.atan2(n[1], n[0])
    fc = at(T1 + 9.6, 8.0)
    ferry = ferry_model(70.0)
    place(ferry, "vapur", (fc[0], fc[1], L.WATER_Z), fy, [(0, 0, 9), (20, 0, 7), (-20, 0, 7)])
    col_box(fc, n, 35.0, 7.5, L.WATER_Z - 3, L.WATER_Z + 9)


def ferry_model(length):
    """The game's own backdrop ferry (public/models/props/ferry.glb, already in the art style) scaled to a real
    vapur: its material colours baked into the kit's vertex colour on the palette's white cell (M_kit)."""
    path = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "public", "models", "props", "ferry.glb"))
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    bm = bmesh.new()
    cols = []
    for o in meshes:
        me = o.data.copy()
        me.transform(o.matrix_world)
        mc = []
        for m in me.materials:
            bc = (1.0, 1.0, 1.0)
            if m and m.use_nodes and "Principled BSDF" in m.node_tree.nodes:
                bc = tuple(m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3])
            mc.append(bc)
        cols += [mc[p.material_index] if mc else (1, 1, 1) for p in me.polygons]
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    me = bpy.data.meshes.new("vapur")
    bm.to_mesh(me)
    bm.free()
    xs = [v.co for v in me.vertices]
    ext = [max(v[k] for v in xs) - min(v[k] for v in xs) for k in range(3)]
    ax = 0 if ext[0] >= ext[1] else 1
    k = length / ext[ax]
    rot = 0.0 if ax == 0 else -math.pi / 2   # long axis along local x, like the Tripo vapur it replaces
    cr, sr = math.cos(rot), math.sin(rot)
    for v in me.vertices:
        x, y, z = v.co
        v.co = ((x * cr - y * sr) * k, (x * sr + y * cr) * k, z * k)
    uv = me.uv_layers.new(name="UVMap")
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    zmin = min(v.co.z for v in me.vertices)
    zmax = max(v.co.z for v in me.vertices)
    for p, c in zip(me.polygons, cols):
        for li in p.loop_indices:
            z = me.vertices[me.loops[li].vertex_index].co.z
            t = (z - zmin) / max(zmax - zmin, 1e-3)
            uv.data[li].uv = ((10 * 32 + 16) / 1024, (3 + t * 122) / 2048)
            ca.data[li].color = (*c, 1.0)
        p.use_smooth = False
    me.materials.clear()
    me.materials.append(kit_lib.MAT["M_kit"])
    return bpy.data.objects.new("lm_vapur", me)


# ---------------------------------------------------------------- stadium
def stadium_outline(me, n=48):
    """Outer wall of the Tripo stadium (local frame, long axis x): per angle bin, the farthest vertex below the roof
    edge, smoothed. The scan is a rounded rectangle, not an ellipse, so the colonnade follows the scan itself."""
    import numpy as np
    co = np.array([v.co[:] for v in me.vertices])
    co = co[(co[:, 2] > 1.0) & (co[:, 2] < 16.0)]
    ang = np.arctan2(co[:, 1], co[:, 0])
    rad = np.hypot(co[:, 0], co[:, 1])
    b = ((ang + math.pi) / (2 * math.pi) * n).astype(int) % n
    r = np.array([rad[b == i].max() if (b == i).any() else 0.0 for i in range(n)])
    r = np.where(r > 0, r, np.median(r))
    r = (np.roll(r, 1) + 2 * r + np.roll(r, -1)) / 4
    return [(2 * math.pi * (i + 0.5) / n - math.pi, float(r[i])) for i in range(n)]


def calm_roof(me):
    """The scan's roof membrane shades lumpy (noisy facets). Bend the corner normals of its upward faces toward +Z;
    geometry and the BEŞİKTAŞ lettering (palette UVs) stay as they are."""
    zs = [v.co.z for v in me.vertices]
    top = min(zs) + 0.55 * (max(zs) - min(zs))
    nrm = [Vector(n.vector) for n in me.corner_normals]
    up = Vector((0, 0, 1))
    for f in me.polygons:
        if f.normal.z > 0.2 and f.center.z > top:
            f.use_smooth = True   # custom normals are ignored on flat (sharp) faces
            for li in f.loop_indices:
                nrm[li] = (nrm[li] * 0.15 + up * 0.85).normalized()
    me.normals_split_custom_set(nrm)


def whiten(me, yaw, k=0.45, lum_min=0.35):
    """The membrane read dark grey-brown from the road (owner photos: bright white). Lift the light texels toward
    white, c' = 1 - (1 - c) * k; the dark BEŞİKTAŞ letters and the red crest stay below lum_min and keep contrast.
    The roof's outward flank (what the road sees; no lettering there) is mostly dark texels in the scan: lift those
    too, except the red ones: the outer band of the upper faces (by position: the scan's normals are unreliable),
    not the stands inside the bowl. Mesh origin = stadium centre, mesh already turned by yaw."""
    col = me.color_attributes["Col"].data
    zs = [v.co.z for v in me.vertices]
    top = min(zs) + 0.55 * (max(zs) - min(zs))
    flank = set()
    for f in me.polygons:
        c, n = f.center, f.normal
        lx, ly = c.x * math.cos(yaw) + c.y * math.sin(yaw), -c.x * math.sin(yaw) + c.y * math.cos(yaw)
        if c.z > top and n.z <= 0.2 and math.hypot(lx / 57.5, ly / 47.5) > 0.72:
            flank.update(f.loop_indices)
    for i, c in enumerate(col):
        r, g_, b, a = c.color
        red = r > 1.6 * g_ and r > 0.25
        if 0.2126 * r + 0.7152 * g_ + 0.0722 * b > lum_min or (i in flank and not red):
            c.color = (1 - (1 - r) * k, 1 - (1 - g_) * k, 1 - (1 - b) * k, a)


def stadium(T):
    (cx, cy), z0 = DB.STADIUM_C, DB.STADIUM_Z
    yaw = math.radians(getattr(DB, "STADIUM_YAW", 0.0))
    st = T["stadium"]
    outline = stadium_outline(st.data)   # before place(): local frame
    place(st, "stadium", (cx, cy, z0 - 0.4), yaw, [(0, 0, 25), (50, 0, 18), (0, 42, 18)])
    calm_roof(st.data)
    whiten(st.data, yaw)
    AT["stadium"] = (cx, cy, z0)
    ca, sa = math.cos(yaw), math.sin(yaw)
    Wd = lambda lx, ly: (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)
    px, py = getattr(DB, "STADIUM_R", (66.0, 56.0))
    # paved apron on the levelled pad, lamps and trees round its edge. Only the ring outside the stadium wall gets
    # atlas paving (tiling the whole pad cost ~10k tris, mostly hidden under the stadium).
    g = G()
    pad_r = lambda t: (px - 1) * (py - 1) / math.hypot((py - 1) * math.cos(t), (px - 1) * math.sin(t))
    ring = [(t, min(r - 1.0, pad_r(t) - 2.0), pad_r(t)) for t, r in outline]
    for (t0, i0, o0), (t1, i1, o1) in zip(ring, ring[1:] + ring[:1]):
        BS.tile_poly(g, [(*Wd(o * math.cos(t), o * math.sin(t)), z0 + 0.03) for t, o in ((t0, i0), (t1, i1), (t1, o1), (t0, o0))],
                     "paver")
    # the bowl is open: a pitch just over the scan's own lumpy beige floor (up to ~2.9 m above the pad)
    co = [v.co for v in st.data.vertices]
    floor = [c.z for c in co if ((c.x * ca + c.y * sa) / 28) ** 2 + ((-c.x * sa + c.y * ca) / 18) ** 2 < 1]
    zp = min(max(floor, default=0.0), 4.5) + st.location.z + 0.05
    g.face([(*Wd(lx, ly), zp) for lx, ly in ((-31, -21), (31, -21), (31, 21), (-31, 21))], "plant", (0, 0, 1))
    for i in range(16):
        a = 2 * math.pi * i / 16 + 0.1
        p = Wd((px - 3) * math.cos(a), (py - 3) * math.sin(a))
        g.cyl(p[0], p[1], z0, z0 + 7, 0.1, 6, "black")
        g.box(p[0] - 0.4, p[0] + 0.4, p[1] - 0.15, p[1] + 0.15, z0 + 7, z0 + 7.4, "lamp")
        q = Wd((px + 3) * math.cos(a + 0.2), (py + 3) * math.sin(a + 0.2))
        card_tree(g, q[0], q[1], ground(q), rng.uniform(7, 10), rng.uniform(6, 8), rng.uniform(0.85, 1.1))
    ns["add_obj"]("lm_stadium_apron", g)
    stadium_shell(Wd, yaw, z0, outline)
    ns["lmc"].append(([Wd((r + 2.0) * math.cos(a), (r + 2.0) * math.sin(a)) for a, r in outline[::2]], z0 - 1.0, z0 + 30.0))
    # far stand-in (always loaded with city_ground): a plain wall just inside the colonnade
    far = G()
    for (a0, r0), (a1, r1) in zip(outline, outline[1:] + outline[:1]):
        P = lambda a, r, z: (*Wd(r * 0.97 * math.cos(a), r * 0.97 * math.sin(a)), z)
        am = (a0 + a1) / 2
        far.face([P(a0, r0, z0), P(a1, r1, z0), P(a1, r1, z0 + 17), P(a0, r0, z0 + 17)], "stone_light",
                 (math.cos(am + yaw), math.sin(am + yaw), 0), (z0, z0 + 20), 0.95)
    gr = bpy.data.objects["city_ground"]
    tmp = kit_lib.to_mesh(far, "stadium_far")
    bm = bmesh.new()
    bm.from_mesh(gr.data)
    bm.from_mesh(tmp)
    bm.to_mesh(gr.data)
    bm.free()
    bpy.data.meshes.remove(tmp)


def stadium_shell(Wd, yaw, z0, outline):
    """Street face round the Tripo stadium (its own facade is mush up close): the real one's tall white colonnade in
    front of a dark tribune / concourse band, a white ring beam under the roof edge, a stone podium, and a gate canopy
    on the long side. Wd: local (long axis x) -> world; outline: (angle, radius) of the scan's outer wall."""
    g = G()
    P = lambda a, r, z: (*Wd(r * math.cos(a), r * math.sin(a)), z)
    zc, zb = z0 + 15.5, z0 + 17.5      # column tops, ring beam top (the scan's roof edge starts ~16 m)
    seg = list(zip(outline, outline[1:] + outline[:1]))
    for (a0, r0), (a1, r1) in seg:
        if a1 < a0:
            a1 += 2 * math.pi
        am = (a0 + a1) / 2
        n = (math.cos(am + yaw), math.sin(am + yaw), 0)
        zr = (z0, zb)
        # dark band right on the scan's wall: the shaded tribune / concourse behind the columns
        g.face([P(a0, r0 + 0.3, z0 + 1.2), P(a1, r1 + 0.3, z0 + 1.2), P(a1, r1 + 0.3, zc), P(a0, r0 + 0.3, zc)], "black",
               n, zr, 0.8)
        g.face([P(a0, r0 + 0.3, z0 + 6.0), P(a1, r1 + 0.3, z0 + 6.0), P(a1, r1 + 0.3, z0 + 6.8), P(a0, r0 + 0.3, z0 + 6.8)],
               "glassLit", n, zr, 0.9)
        # podium: stone plinth proud of the wall, top step
        for k_, za, zb_, sw in ((3.0, z0 - 0.5, z0 + 0.6, "stone"), (2.4, z0 + 0.6, z0 + 1.2, "stone_light")):
            g.face([P(a0, r0 + k_, za), P(a1, r1 + k_, za), P(a1, r1 + k_, zb_), P(a0, r0 + k_, zb_)], sw, n, zr)
            g.face([P(a0, r0 + k_, zb_), P(a1, r1 + k_, zb_), P(a1, r1 + 0.3, zb_), P(a0, r0 + 0.3, zb_)], sw, (0, 0, 1),
                   zr, 1.05)
        # ring beam: a white band on brackets, its underside dark
        g.face([P(a0, r0 + 1.6, zc), P(a1, r1 + 1.6, zc), P(a1, r1 + 1.6, zb), P(a0, r0 + 1.6, zb)], "white", n, zr, 1.05)
        g.face([P(a0, r0 + 1.6, zb), P(a1, r1 + 1.6, zb), P(a1, r1 + 0.3, zb + 0.4), P(a0, r0 + 0.3, zb + 0.4)], "white",
               (0, 0, 1), zr)
        g.face([P(a0, r0 + 0.3, zc), P(a1, r1 + 0.3, zc), P(a1, r1 + 1.6, zc), P(a0, r0 + 1.6, zc)], "steel", (0, 0, -1),
               zr, 0.8)
        # columns: tall white piers, ~3.3 m apart, square so they read from any angle
        span = math.dist(P(a0, r0, 0)[:2], P(a1, r1, 0)[:2])
        m = max(1, round(span / 3.3))
        for j in range(m):
            t = (j + 0.5) / m
            a, r = a0 + (a1 - a0) * t, r0 + (r1 - r0) * t
            c = P(a, r + 1.25, 0)
            u = (-math.sin(a + yaw), math.cos(a + yaw))
            obox(g, c[:2], u, 0.45, 0.45, z0 + 1.2, zc, "white", 1.0, zr)
    # main gate on the +y long side: a black canopy on posts over a turnstile row
    gc = P(math.pi / 2, dict(outline)[min(dict(outline), key=lambda a: abs(a - math.pi / 2))] + 6.0, 0)
    gu = (math.cos(yaw), math.sin(yaw))
    obox(g, gc[:2], gu, 9.0, 2.6, z0 + 4.0, z0 + 4.5, "black")
    obox(g, gc[:2], gu, 9.2, 2.8, z0 + 4.5, z0 + 4.7, "white")
    gn = (-gu[1], gu[0])
    for sx_ in (-8.0, 8.0):
        for sy_ in (-2.2, 2.2):
            p_ = (gc[0] + gu[0] * sx_ + gn[0] * sy_, gc[1] + gu[1] * sx_ + gn[1] * sy_)
            obox(g, p_, gu, 0.15, 0.15, z0, z0 + 4.0, "black")
            col_box(p_, gu, 0.2, 0.2, z0 - 0.5, z0 + 4.0)
    for t in range(-6, 7):
        p_ = (gc[0] + gu[0] * t * 1.2 - gn[0] * 1.6, gc[1] + gu[1] * t * 1.2 - gn[1] * 1.6)
        obox(g, p_, gu, 0.12, 0.35, z0, z0 + 1.0, "metal_light")
    ns["add_obj"]("lm_stadium_shell", g)


# ---------------------------------------------------------------- Dolmabahçe: wall, gates, clock tower, palace
COAST_EDGES = (("C0", "C1"), ("C1", "C2"), ("C2", "C3"), ("C3", "C4"))


def palace(T):
    P = ns["P"]
    # wall line: the sea side of Dolmabahçe Cd, just behind the sidewalk, then down to the shore east of the grounds
    line = []
    for a, b in COAST_EDGES:
        e = P.city.edge(a, b)
        fwd = P.city.nid[a] == e.a
        for s in e.samples(0, e.L, 3.0):
            s_ = s if fwd else e.L - s
            p, tn = e.pos(s_), e.tan(s_)
            if not fwd:
                tn = (-tn[0], -tn[1])
            nl = PL.left(tn)
            lat = -(e.h + SW + 0.7)
            q = (p[0] + nl[0] * lat, p[1] + nl[1] * lat)
            if not line or math.dist(q, line[-1]) > 1.0:
                line.append(q)
    end = [(-20.0, -150.0), (-19.0, -186.0)]
    for q in LG.densify([line[-1]] + end, 3.0)[1:]:
        line.append(q)
    # gates: the clock tower's (C1-C2), one at C2-C3, one at C0-C1
    gates = []
    for a, b, t in (("C1", "C2", 0.55), ("C2", "C3", 0.45), ("C0", "C1", 0.45)):
        p, tn, nl, e = DB.edge_pt(P, a, b, t, -(P.city.edge(a, b).h + SW + 0.7))
        gates.append(p[:2])
    g = G(ao=True)
    zr = (-0.5, 6)
    acc = 0.0
    for i, (a, b) in enumerate(zip(line, line[1:])):
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if any(math.dist(m, gp) < 3.6 for gp in gates):
            continue
        Ls = math.dist(a, b)
        u = ((b[0] - a[0]) / Ls, (b[1] - a[1]) / Ls)
        za, zb = ground(a), ground(b)
        z0 = min(za, zb) - 0.3
        top = (za + zb) / 2 + 3.3
        obox(g, m, u, Ls / 2 + 0.02, 0.32, z0, top, "cream", 1.0, zr)
        obox(g, m, u, Ls / 2 + 0.05, 0.42, z0, z0 + 0.8, "stone", 0.95, zr)                # plinth
        obox(g, m, u, Ls / 2 + 0.06, 0.45, top, top + 0.22, "stone_light", 1.05, zr)        # coping
        acc += Ls
        if acc > 6.0:   # pilaster with a finial
            acc = 0.0
            obox(g, a, u, 0.45, 0.5, z0, top + 0.45, "white", 1.0, zr)
            g.cyl(a[0], a[1], top + 0.45, top + 1.0, 0.22, 8, "stone_light", r1=0.08)
        ns["lmc"].append((rect(m, u, Ls / 2 + 0.02, 0.45), z0 - 0.5, top + 0.3))
    for gp in gates:   # ornate gate: two tall piers, an arched lintel with a crest, dark green iron leaves
        k = min(range(len(line) - 1), key=lambda i: math.dist(line[i], gp))
        a, b = line[k], line[k + 1]
        u = PL.norm((b[0] - a[0], b[1] - a[1]))
        z0 = ground(gp) - 0.3
        for s in (-1, 1):
            c = (gp[0] + u[0] * s * 3.9, gp[1] + u[1] * s * 3.9)
            obox(g, c, u, 0.8, 0.8, z0, z0 + 6.6, "white", 1.0, zr)
            obox(g, c, u, 0.95, 0.95, z0 + 6.6, z0 + 7.0, "stone_light", 1.0, zr)
            g.sphere((c[0], c[1], z0 + 7.45), 0.45, 8, 4, "yellow")
            ns["lmc"].append((rect(c, u, 0.95, 0.95), z0 - 0.5, z0 + 7.0))
        obox(g, gp, u, 3.2, 0.5, z0 + 5.4, z0 + 6.4, "cream", 1.0, zr)
        obox(g, gp, u, 1.2, 0.35, z0 + 6.4, z0 + 7.3, "stone_light", 1.0, zr)
        g.sphere((gp[0], gp[1], z0 + 7.5), 0.5, 8, 4, "yellow", sz=0.7)
        for s in (-1, 1):   # gate leaves: bars + a gilded band
            for j in range(9):
                x = s * (0.2 + j * 0.34)
                c = (gp[0] + u[0] * x, gp[1] + u[1] * x)
                g.cyl(c[0], c[1], z0, z0 + 4.6, 0.04, 4, "green_dark", smooth_=False)
            c = (gp[0] + u[0] * s * 1.6, gp[1] + u[1] * s * 1.6)
            obox(g, c, u, 1.5, 0.05, z0 + 3.2, z0 + 3.5, "yellow", 1.0, zr)
            obox(g, c, u, 1.5, 0.05, z0 + 0.3, z0 + 0.5, "green_dark", 1.0, zr)
        ns["lmc"].append((rect(gp, u, 3.1, 0.2), z0 - 0.5, z0 + 4.6))
    ns["add_obj"]("lm_palace_wall", g)
    # clock tower at its spot, face to the shore road (fallback: inside the first gate)
    if "saat_kulesi" in getattr(L, "SPOTS", {}):
        p, yaw = spot("saat_kulesi", None)
    else:
        p, tn, nl, e = DB.edge_pt(P, "C1", "C2", 0.55, -(P.city.edge("C1", "C2").h + SW + 15.0))
        p, yaw = p[:2], math.atan2(tn[1], tn[0])
    tn = (math.cos(yaw), math.sin(yaw))
    zt = ground(p)
    place(T["saat_kulesi"], "saat_kulesi", (p[0], p[1], zt - 0.1), yaw, [(0, 0, 22), (0, 0, 15), (0, 0, 8)])
    col_box(p, tn, 5.4, 5.4, zt - 1.0, zt + 3.0)
    col_box(p, tn, 3.2, 3.2, zt - 1.0, zt + 27.0)
    clock_c = p
    AT["saat_kulesi"] = (p[0], p[1], zt)
    # palace silhouette by the sea
    pal = G(ao=True)
    A, B = DB.PALACE_LINE
    Lpal = math.dist(A, B)
    u = ((B[0] - A[0]) / Lpal, (B[1] - A[1]) / Lpal)
    nin = (-u[1], u[0])   # inland
    DEP = 18.0
    zb = min(ground(A), ground(B)) - 0.3
    palace_poly = [A, B, (B[0] + nin[0] * DEP, B[1] + nin[1] * DEP), (A[0] + nin[0] * DEP, A[1] + nin[1] * DEP)]
    zr = (zb, zb + 28)
    mid = Lpal / 2

    def block(t0, t1, h, sw="white"):
        c = (A[0] + u[0] * (t0 + t1) / 2 + nin[0] * DEP / 2, A[1] + u[1] * (t0 + t1) / 2 + nin[1] * DEP / 2)
        obox(pal, c, u, (t1 - t0) / 2, DEP / 2, zb, zb + h, sw, 1.0, zr)
        obox(pal, c, u, (t1 - t0) / 2 + 0.4, DEP / 2 + 0.4, zb + h, zb + h + 0.6, "stone_light", 1.05, zr)   # cornice
        obox(pal, c, u, (t1 - t0) / 2 - 1.2, DEP / 2 - 1.2, zb + h + 0.6, zb + h + 2.4, "steel", 0.9, zr)       # lead roof
        # windows + pilasters on both long faces, two rows
        for side in (-1, 1):
            off = DEP / 2 + 0.06
            nrm = (nin[0] * side, nin[1] * side)
            x = t0 + 2.0
            while x < t1 - 1.5:
                for zz0, zz1 in ((zb + 2.0, zb + 5.6), (zb + h * 0.55, zb + h * 0.55 + 3.6)):
                    q0 = (A[0] + u[0] * (x - 0.75) + nin[0] * (DEP / 2 + side * off), A[1] + u[1] * (x - 0.75) + nin[1] * (DEP / 2 + side * off))
                    q1 = (A[0] + u[0] * (x + 0.75) + nin[0] * (DEP / 2 + side * off), A[1] + u[1] * (x + 0.75) + nin[1] * (DEP / 2 + side * off))
                    pal.face([(q0[0], q0[1], zz0), (q1[0], q1[1], zz0), (q1[0], q1[1], zz1), (q0[0], q0[1], zz1)],
                             "glass", (nrm[0], nrm[1], 0), zr, 0.9)
                    pal.face([(q0[0], q0[1], zz1 + 0.1), (q1[0], q1[1], zz1 + 0.1), (q1[0], q1[1], zz1 + 0.45),
                              (q0[0], q0[1], zz1 + 0.45)], "stone_light", (nrm[0], nrm[1], 0), zr, 1.1)
                pc = (A[0] + u[0] * (x + 1.5) + nin[0] * (DEP / 2 + side * (DEP / 2 + 0.15)),
                      A[1] + u[1] * (x + 1.5) + nin[1] * (DEP / 2 + side * (DEP / 2 + 0.15)))
                obox(pal, pc, u, 0.3, 0.2, zb, zb + h, "trim", 1.05, zr)
                x += 3.0

    block(0, mid - 24, 13.0)
    block(mid + 24, Lpal, 13.0)
    block(mid - 24, mid + 24, 20.0, "cream")
    for t in (8.0, Lpal - 8.0):
        block(t - 8, t + 8, 15.5, "cream")
    dc = (A[0] + u[0] * mid + nin[0] * DEP / 2, A[1] + u[1] * mid + nin[1] * DEP / 2)
    pal.sphere((dc[0], dc[1], zb + 22.4), 9.5, 16, 8, "metal_light", sz=0.45)
    pal.cyl(dc[0], dc[1], zb + 26.5, zb + 28.5, 0.6, 8, "yellow", r1=0.1)
    ns["add_obj"]("lm_palace", pal)
    ns["lmc"].append((palace_poly, zb - 0.5, zb + 15))
    # grounds: card trees, a few full kit trees are the planner's front row; skip the palace, the wall band, the
    # clock tower, the quay terrace
    trees = G()
    poly = L.KEEP_OUT[1]
    for q in DB.grid_pts(poly, 9.0, rng, 3.0):
        if LG.in_water(q) or LG.dist_to_polyline(q, LG.COAST) < 14 or LG.dist_to_polyline(q, line) < 7:
            continue
        if DB.in_sightline(q):
            continue
        if LG.point_in_poly(q, palace_poly) or LG.dist_to_polyline(q, palace_poly + palace_poly[:1]) < 6:
            continue
        if math.dist(q, clock_c) < 12 or any(math.dist(q, gp) < 10 for gp in gates):
            continue
        if not LG.point_in_poly(q, [(p[0], p[1]) for p in poly]):
            continue
        card_tree(trees, q[0], q[1], ground(q), rng.uniform(8, 14), rng.uniform(7, 11), rng.uniform(0.8, 1.15))
    ns["add_obj"]("lm_palace_trees", trees)
    return line, palace_poly


# ---------------------------------------------------------------- Dolmabahçe Camii
def mosque(T):
    """The Tripo mosque (front = local -y) at its spot, front to the shore road, the sea behind it, on a low stone
    platform; collides as its hall (the minarets stand inside that box or close to it)."""
    if "mosque" not in T:
        print("no TRIPO_mosque in tripo_prepped.blend")
        return
    (mx, my), yaw = spot("mosque", (-354.0, -258.0, -118.0))
    z = ground((mx, my))
    ob = T["mosque"]
    lo = [v.co for v in ob.data.vertices if 1.5 < v.co.z < 16.0]   # the hall, not the minaret tips
    x0, x1 = min(v.x for v in lo), max(v.x for v in lo)
    y0, y1 = min(v.y for v in lo), max(v.y for v in lo)
    ca, sa = math.cos(yaw), math.sin(yaw)
    lc = ((x0 + x1) / 2, (y0 + y1) / 2)
    c = (mx + lc[0] * ca - lc[1] * sa, my + lc[0] * sa + lc[1] * ca)
    u = (ca, sa)
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    zt = max(v.co.z for v in ob.data.vertices)
    # sunk 1.5 m into its platform: the scan's foot is photo clutter (railings, a bare tree, umbrellas)
    place(ob, "mosque", (mx, my, z - 0.9), yaw, [(0, 0, zt * 0.45), (0, 0, zt * 0.7), (0, 0, zt * 0.25)])
    g = G(ao=True)
    obox(g, c, u, hx + 3.0, hy + 3.0, z - 0.6, z + 0.3, "stone", 0.95)            # platform + one step
    obox(g, c, u, hx + 2.0, hy + 2.0, z + 0.3, z + 0.62, "stone_light", 1.05)
    ns["add_obj"]("lm_mosque_platform", g)
    col_box(c, u, hx + 3.0, hy + 3.0, z - 1.0, z + 0.6)
    col_box(c, u, hx, hy, z - 1.0, z + 20.0)
    AT["mosque"] = (mx, my, z)


# ---------------------------------------------------------------- Yıldız Parkı
def yildiz():
    P = ns["P"]
    poly = L.KEEP_OUT[2]
    cl = P._cl_grid()

    def street_dist(q):
        best = 1e9
        for _, eid in cl.near(q, 40.0):
            e = P.city.edges[eid]
            for s in e.samples(0, e.L, 2.0):
                p = e.pos(s)
                best = min(best, math.hypot(p[0] - q[0], p[1] - q[1]) - e.h)
        return best
    # wall: the park boundary inset 1 m, only where a street runs along it, never on a sidewalk
    loop = poly + poly[:1]
    pts = LG.densify(loop, 3.0)
    c = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
    gate_ref = DB.edge_pt(P, "AS2", "AS4", 0.5)[0][:2]
    # the gate: the wall point nearest Asariye Cd (AS2-AS4) (FTUE "Yıldız Parkı gate" trap)
    near_gate = min(pts, key=lambda q: math.dist(q, gate_ref))
    g = G(ao=True)
    zr = (-0.5, 8)
    run = []
    for a, b in zip(pts, pts[1:]):
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        sd = street_dist(m)
        if sd > 30 or sd < SW + 0.6 or math.dist(m, near_gate) < 3.5:
            continue
        Ls = math.dist(a, b)
        if Ls < 0.3:
            continue
        u = ((b[0] - a[0]) / Ls, (b[1] - a[1]) / Ls)
        inn = PL.left(u)
        if not LG.point_in_poly((m[0] + inn[0] * 2, m[1] + inn[1] * 2), poly):
            inn = (-inn[0], -inn[1])
        m2 = (m[0] + inn[0] * 1.0, m[1] + inn[1] * 1.0)
        za, zb = ground(a), ground(b)
        z0 = min(za, zb) - 0.4
        top = max(za, zb) + 2.7
        obox(g, m2, u, Ls / 2 + 0.03, 0.35, z0, top, "stone", 1.0 + rng.uniform(-0.06, 0.06), zr)
        obox(g, m2, u, Ls / 2 + 0.06, 0.45, top, top + 0.2, "stone_light", 1.0, zr)
        if rng.random() < 0.3:
            g.card([(m2[0] - u[0] * 1.4 - inn[0] * 0.37, m2[1] - u[1] * 1.4 - inn[1] * 0.37, top - 1.6),
                    (m2[0] + u[0] * 1.4 - inn[0] * 0.37, m2[1] + u[1] * 1.4 - inn[1] * 0.37, top - 1.6),
                    (m2[0] + u[0] * 1.4 - inn[0] * 0.37, m2[1] + u[1] * 1.4 - inn[1] * 0.37, top + 0.3),
                    (m2[0] - u[0] * 1.4 - inn[0] * 0.37, m2[1] - u[1] * 1.4 - inn[1] * 0.37, top + 0.3)],
                   "ivy", (-inn[0], -inn[1], 0))
        if len(run) % 3 == 0:
            obox(g, (m2[0] - u[0] * Ls / 2, m2[1] - u[1] * Ls / 2), u, 0.5, 0.55, z0, top + 0.5, "stone_light", 0.95, zr)
        run.append(m2)
        ns["lmc"].append((rect(m2, u, Ls / 2 + 0.03, 0.45), z0 - 0.5, top + 0.2))
    # gate: two stone piers with lanterns, an iron arch with the park's name board left blank (no fake signage)
    k = pts.index(near_gate)
    a, b = pts[max(0, k - 1)], pts[min(len(pts) - 1, k + 1)]
    u = PL.norm((b[0] - a[0], b[1] - a[1]))
    z0 = ground(near_gate) - 0.3
    for s in (-1, 1):
        cc = (near_gate[0] + u[0] * s * 3.4, near_gate[1] + u[1] * s * 3.4)
        obox(g, cc, u, 0.7, 0.7, z0, z0 + 4.4, "stone_light", 1.0, zr)
        obox(g, cc, u, 0.85, 0.85, z0 + 4.4, z0 + 4.7, "stone", 1.0, zr)
        g.box(cc[0] - 0.25, cc[0] + 0.25, cc[1] - 0.25, cc[1] + 0.25, z0 + 4.7, z0 + 5.4, "lamp")
        ns["lmc"].append((rect(cc, u, 0.85, 0.85), z0 - 0.5, z0 + 4.7))
    for j in range(13):
        a_ = math.pi * j / 12
        x = -2.7 * math.cos(a_)
        cc = (near_gate[0] + u[0] * x, near_gate[1] + u[1] * x)
        g.cyl(cc[0], cc[1], z0 + 4.0, z0 + 4.2 + 1.0 * math.sin(a_), 0.06, 4, "black", smooth_=False)
    ns["add_obj"]("lm_yildiz_wall", g)
    # the tree wall: card trees on a jittered grid, dense near the streets, thinning out up the hill
    trees = G()
    for q in DB.grid_pts(poly, 7.0, rng, 2.5):
        sd = street_dist(q) if cl.near(q, 40.0) else 99
        if sd < SW + 4.0:
            continue
        far_ = sd > 35
        if far_ and (rng.random() < 0.55 or not cl.near(q, 120.0)):
            continue
        card_tree(trees, q[0], q[1], ground(q), rng.uniform(9, 15), rng.uniform(7, 11), rng.uniform(0.78, 1.12),
                  trunk=not far_)
    ns["add_obj"]("lm_yildiz_trees", trees)
    return near_gate


# ---------------------------------------------------------------- road works at the three seams
def road_works():
    P = ns["P"]
    g = G(ao=True)
    zr = (-0.5, 4)
    out = {}
    for name, (node, d) in L.SEAMS.items():
        nx, ny, nz = L.NODES[node]
        ni = P.city.nid[node]
        e = P.city.inc[ni][0]
        w = max(x.h for x in P.city.inc[ni]) if any(x.speed == "avenue" for x in P.city.inc[ni]) else e.h
        n = (-d[1], d[0])
        r0, r1 = w + 2.0, w + 30.0
        at = lambda t, l, z=None: (nx + d[0] * t + n[0] * l, ny + d[1] * t + n[1] * l)
        # stub carriageway + kerbed sidewalks, at the land surface
        road = [at(r0 - 3, -w), at(r1, -w), at(r1, w), at(r0 - 3, w)]
        BS.tile_poly(g, [(p[0], p[1], ground(p) + 0.03) for p in road], "asphalt_4m")
        for s in (-1, 1):
            sw_ = [at(r0 - 3, s * w), at(r1, s * w), at(r1, s * (w + SW)), at(r0 - 3, s * (w + SW))]
            BS.tile_poly(g, [(p[0], p[1], ground(p) + 0.03 + CH) for p in sw_], "paver")
            a_, b_ = at(r0 - 3, s * w), at(r1, s * w)
            g.face([(a_[0], a_[1], ground(a_) + 0.03), (b_[0], b_[1], ground(b_) + 0.03),
                    (b_[0], b_[1], ground(b_) + 0.03 + CH), (a_[0], a_[1], ground(a_) + 0.03 + CH)], "stone_light",
                   (n[0] * -s, n[1] * -s, 0), zr)
        # barrier line: concrete jersey blocks, red / white, boards with lamps above, across road + sidewalks
        tb = r0 + 14.0
        span = w + SW + 0.5
        k = 0
        l = -span
        while l < span - 0.1:
            c = at(tb, l + 0.9)
            zz = ground(c) + 0.03
            obox(g, c, n, 0.95, 0.35, zz, zz + 0.95, "red" if k % 2 == 0 else "white", 1.0, zr)
            obox(g, c, n, 0.95, 0.2, zz + 0.95, zz + 1.05, "concrete", 1.0, zr)
            # board on two legs above, striped
            cb = at(tb + 0.6, l + 0.9)
            for s in (-1, 1):
                lc = (cb[0] + n[0] * s * 0.8, cb[1] + n[1] * s * 0.8)
                g.cyl(lc[0], lc[1], zz, zz + 1.8, 0.04, 4, "metal", smooth_=False)
            for j in range(4):
                cs = (cb[0] + n[0] * (-0.7 + j * 0.47), cb[1] + n[1] * (-0.7 + j * 0.47))
                obox(g, cs, n, 0.235, 0.03, zz + 1.25, zz + 1.75, "red" if (j + k) % 2 == 0 else "white", 1.05, zr)
            if k % 2 == 0:
                g.box(cb[0] - 0.12, cb[0] + 0.12, cb[1] - 0.12, cb[1] + 0.12, zz + 1.8, zz + 2.05, "orange")
            l += 1.9
            k += 1
        cbar = at(tb + 0.3, 0.0)
        ns["lmc"].append((rect(cbar, n, span + 0.2, 0.7), ground(cbar) - 1.0, ground(cbar) + 1.9))
        # cones tapering the lane in
        for i in range(7):
            c = at(r0 + 2 + i * 1.8, -w + 1.0 + i * 0.9)
            zz = ground(c) + 0.03
            g.cyl(c[0], c[1], zz, zz + 0.05, 0.3, 8, "black", smooth_=False)
            g.cyl(c[0], c[1], zz + 0.05, zz + 0.75, 0.2, 8, "orange", r1=0.04)
            g.cyl(c[0], c[1], zz + 0.35, zz + 0.5, 0.13, 8, "white", r1=0.1)
        # the sign: yellow board on two posts, black text, facing the traffic coming out of the junction
        cs = at(r0 + 9.0, w - 1.6)
        zz = ground(cs) + 0.03
        right = (n[0] * -1, n[1] * -1, 0)   # reads left -> right for a driver looking along +d
        right = (-n[0], -n[1], 0)
        face = (-d[0], -d[1])
        for s in (-1, 1):
            pc = (cs[0] + n[0] * s * 1.1, cs[1] + n[1] * s * 1.1)
            g.cyl(pc[0], pc[1], zz, zz + 2.9, 0.05, 6, "metal_light", smooth_=False)
        obox(g, cs, n, 1.4, 0.04, zz + 1.6, zz + 2.9, "yellow", 1.1, zr)
        o = (cs[0] + face[0] * 0.06, cs[1] + face[1] * 0.06, zz + 2.4)
        text_faces(g, "YOL ÇALIŞMASI", o, (n[0], n[1], 0) if False else (-n[0], -n[1], 0), (0, 0, 1), 0.38, "black",
                   size_w=2.5)
        o2 = (cs[0] + face[0] * 0.06, cs[1] + face[1] * 0.06, zz + 1.95)
        text_faces(g, "DİKKAT", o2, (-n[0], -n[1], 0), (0, 0, 1), 0.3, "red", size_w=1.6)
        ns["lmc"].append((rect(cs, n, 1.4, 0.15), zz - 0.5, zz + 2.9))
        # beyond the barrier: a sand heap and pallets of kerbstones
        hc = at(tb + 6.0, -2.0)
        lumpy(g, (hc[0], hc[1], ground(hc)), 3.0, 2.4, 1.4, 10, 5, "hill", 0.18, sum(map(ord, name)) % 97, z_floor=ground(hc))
        for j in range(2):
            pc = at(tb + 5.0, 3.0 + j * 1.6)
            zz = ground(pc)
            obox(g, pc, d, 0.6, 0.5, zz, zz + 0.15, "wood_mid", 1.0, zr)
            obox(g, pc, d, 0.55, 0.45, zz + 0.15, zz + 0.75, "concrete", 1.0, zr)
        out[name] = at(tb, 0.0)
    ns["add_obj"]("lm_road_works", g)
    return out


# ---------------------------------------------------------------- balık pazarı fish counters
FISH = ("steel", "metal_light", "pink", "coral", "sky", "stone_light")


def fish_counters():
    P = ns["P"]
    g = G(ao=True)
    for (x, y, z), yaw in getattr(P, "fish_stalls", []):
        u = (math.cos(yaw), math.sin(yaw))
        n = (-u[1], u[0])            # local +y: away from the road
        at = lambda a, b: (x + u[0] * a + n[0] * b, y + u[1] * a + n[1] * b)
        zr = (z, z + 3)
        obox(g, at(0, 0), u, 1.2, 0.5, z, z + 0.8, "wood_mid", 1.0, zr)
        obox(g, at(0, -0.52), u, 1.22, 0.02, z + 0.1, z + 0.7, "blue", 1.0, zr)   # painted front board
        # sloping ice bed facing the street, rows of fish on it
        p0, p1 = at(-1.15, 0.45), at(1.15, 0.45)
        q0, q1 = at(-1.15, -0.5), at(1.15, -0.5)
        g.face([(q0[0], q0[1], z + 0.82), (q1[0], q1[1], z + 0.82), (p1[0], p1[1], z + 1.12), (p0[0], p0[1], z + 1.12)],
               "white", (n[0] * -0.3, n[1] * -0.3, 1), zr, 1.1)
        for r in range(3):
            b = -0.35 + r * 0.3
            for k in range(6):
                a = -0.95 + k * 0.38
                c = at(a, b)
                zz = z + 0.86 + (b + 0.5) * 0.3
                obox(g, c, (n[0] * 0.3 + u[0], n[1] * 0.3 + u[1]) if k % 2 else (u[0], u[1]), 0.15, 0.05, zz, zz + 0.06,
                     FISH[(r * 2 + k + int(x)) % len(FISH)], 1.0 + 0.1 * ((k + r) % 2), zr)
        # striped awning on four posts, the fish icon on its front valance, a bare bulb
        for a in (-1.2, 1.2):
            for b in (-0.55, 0.5):
                c = at(a, b)
                g.cyl(c[0], c[1], z, z + 2.35 + (b + 0.55) * 0.2, 0.03, 4, "metal", smooth_=False)
        for j in range(6):
            a0, a1 = -1.35 + j * 0.45, -1.35 + (j + 1) * 0.45
            pts = [at(a0, -0.75), at(a1, -0.75), at(a1, 0.6), at(a0, 0.6)]
            g.face([(pts[0][0], pts[0][1], z + 2.3), (pts[1][0], pts[1][1], z + 2.3), (pts[2][0], pts[2][1], z + 2.6),
                    (pts[3][0], pts[3][1], z + 2.6)], ("red", "awn_white")[j % 2], (0, 0, 1), zr, 1.0)
            g.face([(pts[0][0], pts[0][1], z + 2.05), (pts[1][0], pts[1][1], z + 2.05), (pts[1][0], pts[1][1], z + 2.3),
                    (pts[0][0], pts[0][1], z + 2.3)], ("red", "awn_white")[j % 2], (-n[0], -n[1], 0), zr, 0.95)
        c = at(0, -0.78)
        g.sign((c[0], c[1], z + 2.75), (u[0], u[1], 0), 0.75, 0.48, kit_lib.icon_rect("fish"))
        g.sphere((at(0, 0)[0], at(0, 0)[1], z + 2.1), 0.08, 6, 3, "lamp")
        ns["lmc"].append((rect(at(0, 0), u, 1.2, 0.5), z - 0.5, z + 1.1))
    ns["add_obj"]("lm_balik_pazari", g)


# ---------------------------------------------------------------- lawns on the land mesh
def lawns(palace_poly):
    """Grass where the land is a park: the palace grounds (not its sea terrace), Yıldız Parkı, the stadium block
    outside the apron, Abbasağa's square stays paved (the trees carry it)."""
    land = bpy.data.objects["city_land"]
    me = land.data
    uvl = me.uv_layers.active.data
    col = me.color_attributes["Col"].data
    parks = [L.KEEP_OUT[1], L.KEEP_OUT[2], L.KEEP_OUT[0]]
    (cx, cy), (rx, ry) = DB.STADIUM_C, getattr(DB, "STADIUM_R", (66.0, 56.0))
    rx, ry = rx + 3.0, ry + 3.0
    yaw = math.radians(getattr(DB, "STADIUM_YAW", 0.0))
    ca, sa = math.cos(yaw), math.sin(yaw)
    n = 0
    for p in me.polygons:
        c = p.center
        if not any(LG.point_in_poly((c.x, c.y), poly) for poly in parks):
            continue
        if len(L.KEEP_OUT) > 3 and LG.point_in_poly((c.x, c.y), L.KEEP_OUT[3]):   # the mosque waterfront stays stone
            continue
        if math.hypot(((c.x - cx) * ca + (c.y - cy) * sa) / rx, (-(c.x - cx) * sa + (c.y - cy) * ca) / ry) < 1.0:
            continue
        if LG.point_in_poly((c.x, c.y), L.KEEP_OUT[1]) and LG.dist_to_polyline((c.x, c.y), LG.COAST) < 12:
            continue
        sh = 0.9 + 0.12 * math.sin(c.x * 0.13 + c.y * 0.07) * math.cos(c.y * 0.11)
        sw = "stone_light" if LG.point_in_poly((c.x, c.y), L.KEEP_OUT[0]) else "plant"   # stadium forecourt is paved
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            uvl[li].uv = kit_lib.pal_uv(sw, (v.x, v.y, v.z), (-2, 18))
            col[li].color = (sh, sh, sh * 0.95, 1.0)
        n += 1
    print("lawns: faces", n)


def park_lawn():
    """Abbasağa Parkı reads as a park: grass cells over its paving (snapped to the paving below), leaving the edge
    path ring, two cross paths and the tea garden paved."""
    pl = getattr(ns["P"], "park_lawn", None)
    if not pl:
        return
    poly, (gx, gy, ghx, ghy) = pl["poly"], pl["garden"]
    ring = poly + poly[:1]
    dg = bpy.context.evaluated_depsgraph_get()
    sc = bpy.context.scene

    def zat(x, y):
        hit, loc, *_ = sc.ray_cast(dg, Vector((x, y, 200.0)), Vector((0, 0, -1)))
        return loc.z if hit else ground((x, y))

    def paved(x, y):
        dd = LG.dist_to_polyline((x, y), ring)
        return (3.0 < dd < 5.0 or abs(x - gx) < ghx and abs(y - gy) < ghy
                or abs(x - gx) < 1.4 or abs(y - gy) < 1.4)
    g = G()
    xs, ys = [q[0] for q in poly], [q[1] for q in poly]
    st = 1.5
    x = min(xs)
    n = 0
    while x < max(xs):
        y = min(ys)
        while y < max(ys):
            c = (x + st / 2, y + st / 2)
            if LG.point_in_poly(c, poly) and LG.dist_to_polyline(c, ring) > 0.8 and not paved(*c):
                pts = [(x, y), (x + st, y), (x + st, y + st), (x, y + st)]
                g.face([(px, py, zat(px, py) + 0.05) for px, py in pts], "plant", (0, 0, 1), (-2, 18),
                       0.9 + 0.1 * math.sin(x * 0.7 + y * 0.4))
                n += 1
            y += st
        x += st
    ns["add_obj"]("lm_park_lawn", g)
    print("park lawn cells", n)


# corners where cars cutting a roundabout exit hit a courtyard wall at the back of the sidewalk (drive QA, edge KM-B1):
# the wall and its collider are cut back there, leaving the courtyard paving open
CORNER_CUTS = [((18.6, -50.3), 5.0)]


def corner_cuts():
    # the core collider (built after dress()) is pulled back from the corner with the wall
    for b in ns["blocks"]:
        core = b.get("core")
        if not core:
            continue
        cx = sum(p[0] for p in core) / len(core)
        cy = sum(p[1] for p in core) / len(core)
        for i, p in enumerate(core):
            for c, r in CORNER_CUTS:
                d = math.hypot(p[0] - c[0], p[1] - c[1])
                if d < r:
                    k = min(0.9, (r - d + 1.0) / max(math.hypot(p[0] - cx, p[1] - cy), 1e-3))
                    core[i] = (p[0] + (cx - p[0]) * k, p[1] + (cy - p[1]) * k) + tuple(p[2:])
    for name in ("city_courtyards",):
        o = bpy.data.objects.get(name)
        if not o:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        dead = [f for f in bm.faces if any(math.hypot(f.calc_center_median().x - c[0], f.calc_center_median().y - c[1]) < r
                                           and abs(f.normal.z) < 0.5 for c, r in CORNER_CUTS)]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
        print("corner cut", name, len(dead))


# ---------------------------------------------------------------- entry
def dress(globs):
    global ns
    ns = globs
    o = bpy.data.objects.get("COL_roundabout_island")   # Kartal's ring + rock collide instead (below)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)
    # the quay wall faces the sea (bespoke.build_quay assumes the original coast direction)
    q = bpy.data.objects.get("city_quay_wall")
    if q:
        bpy.data.objects.remove(q, do_unlink=True)
    ns["add_obj"]("city_quay_wall", DB.coast_reversed(BS.build_quay))
    T = load_tripo()
    kartal(T)
    barbaros(T)
    iskele(T)
    stadium(T)
    _, palace_poly = palace(T)
    mosque(T)
    gate = yildiz()
    works = road_works()
    fish_counters()
    lawns(palace_poly)
    park_lawn()
    corner_cuts()
    import landmarks_karakoy as LK   # Karaköy–Galata on the same map (karakoy/, on sys.path from layout_besiktas)
    LK.dress(ns)
    landmark_empties()
    import anchors_besiktas as AB
    AB.apply(ns, dict(yildiz_gate=gate, works=works))
    import anchors_karakoy as AK
    AK.apply(ns)
    print("BESIKTAS_LANDMARKS_OK", sorted(ns["lm_world"]))
