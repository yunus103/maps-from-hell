# Builds the grey city blockout + road graph and saves assets/raw/map/city.blend.
# Run headless: blender --background --factory-startup --python build_blockout.py
# Layout data: layout.py (edit there); geometry: citygen.py. Export: tools/map/export_city.py.
# Conventions (see src/world/mapData.ts): GRAPH (N_/E_/P_/T_, SPAWN, FTUE_SPAWN), REGIONS (D_<district>, W_<n>),
# CITY (rendered, -> public/map/city.glb), COL (collision only, -> public/map/city_col.glb).
# Extra props the exporter reads: scene["sidewalk"], scene["curbH"], scene["trapCount"];
# FTUE_SPAWN["pickup"/"dropoff"/"lieNode"/"lieExit"]; N_ also carries "label" (layout name), D_ "name_en"/"name_tr".
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import citygen as G  # noqa: E402

L = G.L  # layout.py, or layout_<MAP_LAYOUT>.py (env MAP_LAYOUT, see citygen.py) -> <MAP_LAYOUT>/<MAP_LAYOUT>.blend
OUT = os.path.normpath(os.path.join(HERE, "..", *((G.MAP, G.MAP + ".blend") if G.MAP else ("city.blend",))))

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)

sc = bpy.context.scene
COLL = {}
for name in ("GRAPH", "REGIONS", "CITY", "COL"):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    COLL[name] = c
COLL["COL"].hide_render = True  # collision copies overlap the CITY meshes

MATS = {}


def mat(name, hexc, rough=0.9):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    rgb = [((hexc >> s) & 255) / 255 for s in (16, 8, 0)]
    m.diffuse_color = (*[c ** 2.2 for c in rgb], 1)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = m.diffuse_color
    bsdf.inputs["Roughness"].default_value = rough
    MATS[name] = m
    return m


# Palette swatch names (src/palette.ts) so a later art pass can keep them.
mat("asphalt", 0x504D4B)
mat("sidewalk", 0xBCB3A3)
mat("curb", 0xD9D3C7)
mat("concrete", 0xB9B5AD)
mat("plinth", 0x8E867A)
mat("dirt", 0x6E5641)
mat("water", 0x2F6F86, 0.15)
for _n, _h in {"metal": 0x3B3D40, "red": 0xB83A30, "white": 0xF3F0EA, "roof": 0x9A948B, "kiremit": 0xC8785A,
               "kiremitCati": 0xB5583A, "ahsap": 0x8A5F3C, "hedge": 0x557D3B}.items():
    mat(_n, _h)


class MB:
    def __init__(self):
        self.v, self.f, self.m = [], [], []
        self.mats = []

    def mi(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def poly(self, pts, m):
        base = len(self.v)
        self.v.extend(pts)
        self.f.append(list(range(base, base + len(pts))))
        self.m.append(self.mi(m))

    def prism(self, base, zb, zt, m, top=True, bottom=True, relative=False):
        # relative: zb / zt are offsets from each base point's own z.
        n = len(base)
        i0 = len(self.v)
        self.v.extend((p[0], p[1], p[2] + zb if relative else zb) for p in base)
        self.v.extend((p[0], p[1], p[2] + zt if relative else zt) for p in base)
        k = self.mi(m)
        if top:
            self.f.append([i0 + n + i for i in range(n)])
            self.m.append(k)
        if bottom:
            self.f.append([i0 + i for i in reversed(range(n))])
            self.m.append(k)
        for i in range(n):
            j = (i + 1) % n
            self.f.append([i0 + i, i0 + j, i0 + n + j, i0 + n + i])
            self.m.append(k)

    def obj(self, name, coll):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(MATS[m])
        me.polygons.foreach_set("material_index", self.m)
        me.validate()
        me.update()
        ob = bpy.data.objects.new(name, me)
        COLL[coll].objects.link(ob)
        return ob


def col_copy(ob, name):
    c = bpy.data.objects.new(name, ob.data.copy())
    c.data.materials.clear()
    COLL["COL"].objects.link(c)
    return c


city, blocks, ex = G.build()
for w in city.warnings:
    print("WARN", w)
ch = L.CURB_H


def xyz(p):
    return (p[0], p[1], p[2])


def cyl(mb, cx, cy, r, z0, z1, m, seg=16, top=True):
    mb.prism([(cx + r * math.cos(2 * math.pi * k / seg), cy + r * math.sin(2 * math.pi * k / seg)) for k in range(seg)],
             z0, z1, m, top=top, bottom=False)


def box(mb, x0, y0, x1, y1, z0, z1, m):
    mb.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, m, bottom=False)


def strip(line, d0, d1):
    a, b = G.offset_line(line, d0), G.offset_line(line, d1)
    return a + b[::-1]


# ---------- streets ----------
road = MB()
for n in range(len(city.nodes)):
    road.poly(city.junction_poly(n), "asphalt")
for e in city.edges:
    rows = city.ribbon(e)
    for (r0, l0), (r1, l1) in zip(rows, rows[1:]):
        road.poly([r0, r1, l1, l0], "asphalt")

walk = MB()
for b in blocks:
    C, F = b["curb"], b["ring"]
    n = len(C)
    for i in range(n):
        j = (i + 1) % n
        c0, c1, f0, f1 = C[i], C[j], F[i], F[j]
        walk.poly([(c0[0], c0[1], c0[2] + ch), (c1[0], c1[1], c1[2] + ch), (f1[0], f1[1], f1[2] + ch),
                   (f0[0], f0[1], f0[2] + ch)], "sidewalk")
        walk.poly([xyz(c0), xyz(c1), (c1[0], c1[1], c1[2] + ch), (c0[0], c0[1], c0[2] + ch)], "curb")
    if not b["outer"]:
        walk.poly([(p[0], p[1], p[2] + ch) for p in b["foot"]], "sidewalk")
# Land beyond the streets (one ngon with a slit around the network), its skirt and the quay wall.
land = MB()
land.poly(ex["plate"], "sidewalk")
coast = set(G.COAST)
outline = ex["land"]
for p, q in zip(outline, outline[1:] + outline[:1]):
    if (p[0], p[1]) in coast and (q[0], q[1]) in coast:
        continue
    land.poly([(q[0], q[1], -0.3), (p[0], p[1], -0.3), xyz(p), xyz(q)], "plinth")
quay = MB()
for p, q in zip(G.COAST, G.COAST[1:]):
    quay.poly([(p[0], p[1], -4.0), (q[0], q[1], -4.0), (q[0], q[1], ch), (p[0], p[1], ch)], "plinth")
piers = MB()
piers.prism(strip(G.densify(L.FERRY_PIER, 5), 7, -7), -3, ch, "sidewalk")
piers.prism(strip(G.densify(L.FISH_PIER, 5), 2, -2), -3, ch, "sidewalk")
(fx0, fy0), (fx1, fy1) = L.FISH_PIER
u = G.norm((fx1 - fx0, fy1 - fy0))
n_ = G.left(u)
head = [G.add((fx1, fy1), G.add(G.mul(n_, s * 9), G.mul(u, t))) for s, t in ((-1, -2), (1, -2), (1, 2), (-1, 2))]
piers.prism(head, -3, ch, "sidewalk")

# ---------- buildings ----------
bld = {d: MB() for d in L.DISTRICTS}
for base, zb, zt, d in ex["lots"] + ex["rail_lots"]:
    bld[d].prism(base, zb, zt, "concrete", bottom=False)
for b in blocks:
    if b["core"]:
        bld[b["district"]].prism(b["core"], -2.0, 6.0, "concrete", bottom=False, relative=True)
steps = MB()
for base, zb, zt, _ in ex["steps"]:
    steps.prism(base, zb, zt, "curb", bottom=False)

# ---------- set pieces: railway, bazaar arcade, landmarks, roundabout island ----------
rail = MB()
line = G.densify(L.RAIL, 4) if L.RAIL else []
if line:
    rail.prism(strip(line, L.RAIL_W / 2, -L.RAIL_W / 2), -1.0, L.RAIL_H, "plinth", bottom=False)
    for c in (-2.2, 2.2):
        for r in (-0.75, 0.75):
            rail.prism(strip(line, c + r + 0.05, c + r - 0.05), L.RAIL_H, L.RAIL_H + 0.18, "metal", bottom=False)
    ex_end = line[-1]
    box(rail, ex_end[0] - 3, ex_end[1] - 5, ex_end[0] + 1, ex_end[1] + 5, L.RAIL_H, L.RAIL_H + 1.6, "red")  # buffer stop

arcade = MB()
for e in city.edges:
    if not e.covered:
        continue
    ss = e.samples(e.ra, e.L - e.rb)
    for s0, s1 in zip(ss, ss[1:]):
        p0, p1 = e.pos(s0), e.pos(s1)
        n0, n1 = G.left(e.tan(s0)), G.left(e.tan(s1))
        w = e.h + L.SIDEWALK
        z0, z1 = e.z(s0) + 6.5, e.z(s1) + 6.5
        quad = [G.add(p0, G.mul(n0, -w)), G.add(p1, G.mul(n1, -w)), G.add(p1, G.mul(n1, w)), G.add(p0, G.mul(n0, w))]
        arcade.poly([(*quad[0], z0), (*quad[1], z1), (*quad[2], z1), (*quad[3], z0)], "roof")
    for s in e.samples(e.ra + 2, e.L - e.rb - 2, 6.0):
        p, nl = e.pos(s), G.left(e.tan(s))
        for side in (-1, 1):
            c = G.add(p, G.mul(nl, side * (e.h + 0.6)))
            box(arcade, c[0] - 0.3, c[1] - 0.3, c[0] + 0.3, c[1] + 0.3, e.z(s), e.z(s) + 6.5, "plinth")

marks = MB()
LM = {}
for kind, x, y in L.LANDMARKS:
    LM[kind] = (x, y)
# Set pieces only for the landmark kinds the layout has; MOSQUE_Z / PLANETREE_Z override the original city's heights.
zm = getattr(L, "MOSQUE_Z", None)
if zm is None and "mosque" in LM:
    zm = sum(L.NODES[k][2] for k in ("b4", "c4", "c5")) / 3
if "mosque" in LM:
    x, y = LM["mosque"]
    box(marks, x - 11, y - 11, x + 11, y + 11, zm - 2.5, zm + 11, "white")
    for k, r in enumerate((9.5, 9.0, 8.0, 6.5, 4.5, 2.0)):
        cyl(marks, x, y, r, zm + 11 + 1.8 * k, zm + 12.8 + 1.8 * k, "white", 20)
    for sx, sy in ((-12.5, 12.5), (12.5, 12.5)):
        cyl(marks, x + sx, y + sy, 1.3, zm - 2, zm + 38, "white", 10)
        cyl(marks, x + sx, y + sy, 0.7, zm + 38, zm + 43, "plinth", 6)
if "clocktower" in LM:
    x, y = LM["clocktower"]
    box(marks, x - 3.5, y - 3.5, x + 3.5, y + 3.5, -1, 26, "kiremit")
    box(marks, x - 4.2, y - 4.2, x + 4.2, y + 4.2, 26, 31, "white")
    cyl(marks, x, y, 4.5, 31, 36, "kiremitCati", 4)
zt = getattr(L, "PLANETREE_Z", 2.0)
if "planetree" in LM:
    x, y = LM["planetree"]
    cyl(marks, x, y, 1.5, zt - 1, zt + 9, "ahsap", 10)
    cyl(marks, x, y, 13, zt + 7, zt + 17, "hedge", 12)
    cyl(marks, x, y, 9, zt + 17, zt + 21, "hedge", 12)
if "ferry_terminal" in LM:
    x, y = LM["ferry_terminal"]
    box(marks, x - 8, y - 6, x + 8, y + 6, 0, 6, "white")
island = MB()
if L.NODE_RADIUS:  # layouts without a roundabout have no island
    ix, iy, iz = L.NODES[next(iter(L.NODE_RADIUS))]  # the roundabout node (H at the origin in the original city)
    cyl(island, ix, iy, L.ISLAND_R, iz - 0.2, iz + 0.3, "curb", 32)
    cyl(island, ix, iy, L.ISLAND_R - 0.6, iz + 0.3, iz + 0.45, "hedge", 32)
    box(island, ix - 1.6, iy - 1.6, ix + 1.6, iy + 1.6, iz + 0.45, iz + 3.0, "plinth")
    cyl(island, ix, iy, 0.9, iz + 3.0, iz + 14.0, "white", 12)

ground = MB()
gpoly = [(-1500, 1500)] + [(G.COAST[0][0], 1500)] + G.COAST + [(G.COAST[-1][0], -1500), (-1500, -1500)]
ground.poly([(p[0], p[1], -0.3) for p in reversed(gpoly)], "dirt")

o_road = road.obj("city_road", "CITY")
o_walk = walk.obj("city_sidewalk", "CITY")
o_land = land.obj("city_land", "CITY")
o_quay = quay.obj("city_quay_wall", "CITY")
o_piers = piers.obj("city_piers", "CITY")
o_steps = steps.obj("city_stairs", "CITY")
o_rail = rail.obj("city_railway", "CITY") if rail.f else None  # no railway in some layouts
o_arc = arcade.obj("city_arcade", "CITY")
o_marks = marks.obj("city_landmarks", "CITY")
o_isl = island.obj("city_roundabout_island", "CITY") if island.f else None
ground.obj("city_ground", "CITY")
for d, mb in bld.items():
    if mb.f:
        mb.obj(f"BLD_{d}", "CITY")
for o in (o_road, o_walk, o_land, o_quay, o_piers, o_steps, o_rail, o_arc, o_marks, o_isl):
    if o:
        col_copy(o, "COL_" + o.name[5:])
blds = [o for o in COLL["CITY"].objects if o.name.startswith("BLD_")]
for o in blds:
    col_copy(o, "COL_" + o.name.lower())

# Landmark anchors for the art pass (E): LM_<kind> at the ground point.
lmc = bpy.data.collections.new("LANDMARKS")
sc.collection.children.link(lmc)
for kind, x, y in L.LANDMARKS:
    o = bpy.data.objects.new(f"LM_{kind}", None)
    o.empty_display_type = "ARROWS"
    o.empty_display_size = 6
    o.location = (x, y, zm if kind == "mosque" else zt if kind == "planetree" else 0.0)
    lmc.objects.link(o)

# ---------- REGIONS ----------
for d, (en, tr, poly) in L.DISTRICTS.items():
    mb = MB()
    mb.poly([(x, y, 0.0) for x, y in poly], "concrete")
    o = mb.obj(f"D_{d}", "REGIONS")
    o["name_en"], o["name_tr"] = en, tr
    o.hide_render = True
    o.display_type = "WIRE"
for k, (d, en, tr, poly) in enumerate(getattr(L, "DISTRICT_POLYS", ())):   # extra outlines of the same ids
    mb = MB()
    mb.poly([(x, y, 0.0) for x, y in poly], "concrete")
    o = mb.obj(f"D_{d}_{k}", "REGIONS")
    o["name_en"], o["name_tr"] = en, tr
    o.hide_render = True
    o.display_type = "WIRE"
for a_id, (en, tr, poly) in getattr(L, "AREAS", {}).items():   # Istanbul districts (city.json areas[])
    mb = MB()
    mb.poly([(x, y, 0.0) for x, y in poly], "concrete")
    o = mb.obj(f"A_{a_id}", "REGIONS")
    o["name_en"], o["name_tr"] = en, tr
    o.hide_render = True
    o.display_type = "WIRE"
sea = MB()
sea.poly([(p[0], p[1], L.WATER_Z) for p in G.WATER], "water")
sea.obj("W_0", "REGIONS")

# ---------- GRAPH ----------
def empty(name, loc, kind="PLAIN_AXES", size=1.0):
    o = bpy.data.objects.new(name, None)
    o.empty_display_type = kind
    o.empty_display_size = size
    o.location = loc
    COLL["GRAPH"].objects.link(o)
    return o


for i, (x, y, z) in enumerate(city.nodes):
    o = empty(f"N_{i}", (x, y, z), "CIRCLE", city.radius[i])
    o["radius"] = round(city.radius[i], 2)
    o["label"] = city.names[i]

for e in city.edges:
    cu = bpy.data.curves.new(f"E_{e.id}", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    pts = [(*e.pos(s), e.z(s)) for s in e.samples(0.0, e.L)]
    sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts):
        p.co = (c[0], c[1], c[2], 1.0)
    o = bpy.data.objects.new(f"E_{e.id}", cu)
    COLL["GRAPH"].objects.link(o)
    o["a"], o["b"] = e.a, e.b
    o["width"], o["lanes"], o["oneWay"] = e.width, e.lanes, int(e.one_way)
    o["speed"], o["district"], o["ramp"] = e.speed, e.district, int(e.ramp)
    o["label"] = f"{city.names[e.a]}-{city.names[e.b]}"
    if e.name:
        o["name"], o["mahalle"] = e.name, e.mahalle
    if e.median:
        o["median"] = e.median
    if hasattr(L, "width_min"):  # the layout's width rule, checked again by the exporter
        o["minWidth"] = L.width_min(e.one_way, e.speed, e.name)


def on_edge(a, b, t, side=0):
    # (edge, t, side) re-expressed in the edge's own a->b direction.
    e = city.edge(a, b)
    if city.nid[a] != e.a:
        t, side = 1 - t, -side
    return e, t, side


def edge_point(e, t, lat=0.0):
    s = t * e.L
    p = e.pos(s)
    nl = G.left(e.tan(s))
    return (p[0] + nl[0] * lat, p[1] + nl[1] * lat, e.z(s))


for i, (a, b, t, side, kind, shop, en, tr, *extra) in enumerate(L.PLACES):
    e, t, side = on_edge(a, b, t, side)
    o = empty(f"P_{i}", edge_point(e, t, side * (e.h - 2)), "SINGLE_ARROW", 4)
    o["edge"], o["t"], o["side"], o["kind"] = e.id, round(t, 4), side, kind
    o["shop"] = shop or ""
    o["name_en"], o["name_tr"] = en, tr
    for k, v in (extra[0] if extra else {}).items():  # optional anchor props (tucked / balcony / kapici)
        o[k] = v

for i, (a, b, t, kinds, ftue) in enumerate(L.TRAPS):
    e, t, _ = on_edge(a, b, t)
    o = empty(f"T_{i}", edge_point(e, t), "CONE", 3)
    o["edge"], o["t"], o["kinds"], o["ftue"] = e.id, round(t, 4), ",".join(kinds), int(ftue)


def spawn(name, sp):
    e, t, _ = on_edge(sp["from"], sp["to"], sp["t"])
    d = e.tan(t * e.L)
    if city.nid[sp["from"]] != e.a:
        d = (-d[0], -d[1])
    p = edge_point(e, t)
    r = (d[1], -d[0])  # right of travel
    o = empty(name, (p[0] + r[0] * sp["lane"], p[1] + r[1] * sp["lane"], p[2]), "SINGLE_ARROW", 5)
    o.rotation_euler = (0, 0, math.atan2(-d[0], d[1]))
    return o


spawn("SPAWN", L.SPAWN)
f = spawn("FTUE_SPAWN", L.FTUE["spawn"])
f["pickup"], f["dropoff"] = L.FTUE["pickup"], L.FTUE["dropoff"]
f["lieNode"] = city.nid[L.FTUE["lieNode"]]
f["lieExit"] = city.edge(*L.FTUE["lieExit"]).id

# Authored signs (S_<n>): the sign serves traffic going a -> b, faces it (local +Y = face direction).
for i, sg in enumerate(getattr(L, "SIGNS", [])):
    a, b, t = sg["at"]
    e, t, _ = on_edge(a, b, t)
    s_ = t * e.L
    d = e.tan(s_)
    if city.nid[a] != e.a:
        d = (-d[0], -d[1])
    r = (d[1], -d[0])  # right of travel
    p = e.pos(s_)
    gantry = sg.get("mount") == "gantry"
    if gantry:  # the right-hand carriageway (between the median and the kerb on a divided road)
        inner = e.median / 2 if e.median else -e.h
        off, span = (inner + e.h) / 2, (e.h - inner) + 1.5
        z = e.z(s_)
    else:
        off, z = e.h + sg.get("kerb", L.SIGN_KERB), e.z(s_) + L.CURB_H   # kerb: per-sign override (awnings)
    o = empty(f"S_{i}", (p[0] + r[0] * off, p[1] + r[1] * off, z), "SINGLE_ARROW", 3)
    o.rotation_euler = (0, 0, math.atan2(d[0], -d[1]))  # local +Y -> -d (toward the oncoming drivers)
    o["kind"], o["lines"], o["mount"] = sg["kind"], "|".join(sg["lines"]), sg.get("mount", "post")
    if sg.get("arrows"):
        o["arrows"] = "|".join(sg["arrows"])
    if gantry:
        o["span"] = round(span, 2)

sc["sidewalk"], sc["curbH"], sc["trapCount"] = L.SIDEWALK, L.CURB_H, L.TRAP_COUNT
sc.unit_settings.system = "METRIC"

bpy.context.preferences.filepaths.save_version = 0  # no city.blend1
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("BLOCKOUT_OK", OUT, "nodes", len(city.nodes), "edges", len(city.edges), "blocks", len(blocks),
      "lots", len(ex["lots"]))
