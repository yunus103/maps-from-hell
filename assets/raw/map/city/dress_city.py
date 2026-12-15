# Dresses B's blockout with C's modular kit and saves assets/raw/map/city/city_dressed.blend.
# Run headless (B's base file stays untouched; build_blockout.py still reproduces it):
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background assets/raw/map/city.blend \
#       --python-exit-code 1 --python assets/raw/map/city/dress_city.py
# then export (city.json, city.glb, city_col.glb, city_layout.json, kit.glb):
#   blender --background assets/raw/map/city/city_dressed.blend --python-exit-code 1 --python tools/map/export_city.py
# and the review renders:  blender --background assets/raw/map/city/city_dressed.blend --python \
#       assets/raw/map/city/render_city.py
#
# Other layouts: MAP_LAYOUT=<name> (citygen) dresses assets/raw/map/<name>/<name>.blend into <name>/<name>_dressed.blend;
# the map's own pieces come from <name>/dress_<name>.py (planner tables, via plan.py) and <name>/landmarks_<name>.py
# (bespoke meshes, called below). KIT_BLEND (env) points at kit.blend when this checkout has none (git worktrees).
# What is where in city_dressed.blend:
#   DRESSING   one collection-instance empty per kit instance (props "tint" 0..1, "d" district). The kit
#              collections are LINKED from kit/kit.blend (relative path), never copied, so C's later kit
#              changes flow into renders and kit.glb on the next export without re-dressing.
#   CITY       only the bespoke geometry (roads, sidewalks, land, quay, piers, stairs, railway, arcade,
#              landmarks, courtyards; sanayi is all kit sheds now). Built with kit_lib.G on the kit materials.
#   COL        collision: B's road/sidewalk/quay/pier/stairs/railway/arcade/island meshes, plus one simple box
#              per dressed building, the block-core garden walls, the new land mesh and landmark boxes.
#   GRAPH, REGIONS, LANDMARKS: unchanged from city.blend (the exporter validates them as before).
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
KIT_DIR = os.path.normpath(os.path.join(HERE, "..", "kit"))
KIT_BLEND = os.environ.get("KIT_BLEND", os.path.join(KIT_DIR, "kit.blend"))
sys.path.insert(0, HERE)
sys.path.insert(0, KIT_DIR)

import kit_lib  # noqa: E402
import plan as PL  # noqa: E402
import bespoke as BS  # noqa: E402

MAP = PL.G.MAP
OUT = os.path.join(HERE, "city_dressed.blend") if not MAP else \
    os.path.normpath(os.path.join(HERE, "..", MAP, f"{MAP}_dressed.blend"))

sc = bpy.context.scene

# ---------------- kit: link every module collection ----------------
with bpy.data.libraries.load(KIT_BLEND, link=True, relative=True) as (src, dst):
    dst.collections = [n for n in src.collections if n.startswith("K_")]
MODS = {c.name: c for c in dst.collections if c is not None}
for c in MODS.values():
    ob = c.objects[0]
    for m in ob.data.materials:
        if m and m.name in ("M_kit", "M_signs", "M_shadow", "M_kit2"):
            kit_lib.MAT[m.name] = m
assert {"M_kit", "M_signs", "M_shadow", "M_kit2"} <= set(kit_lib.MAT), kit_lib.MAT.keys()
print("kit modules linked:", len(MODS))
if MAP:   # unused linked modules are dropped on save, but the shared kit.glb export needs every map's modules
    keep = bpy.data.collections.new("KIT_KEEP")
    sc.collection.children.link(keep)
    for c in MODS.values():
        keep.children.link(c)
    bpy.context.view_layer.layer_collection.children["KIT_KEEP"].exclude = True

# ---------------- plan ----------------
TRIS = {n: sum(len(p.vertices) - 2 for p in c.objects[0].data.polygons) for n, c in MODS.items()}
P = PL.Planner(MODS.keys(), TRIS).run_all()
print("planned", len(P.inst), "instances; notes", sorted(set(P.notes))[:20])

# trap kinds follow layout.TRAPS (edited after the blockout was built; the T_ empties carry them to the export)
for i, (_a, _b, _t, kinds, _f) in enumerate(PL.L.TRAPS):
    bpy.data.objects[f"T_{i}"]["kinds"] = ",".join(kinds)
# storefront anchors for the game's place signs (export_city.py -> city.json places[i].front)
sc["storefronts"] = __import__("json").dumps({str(k): dict(o=[round(v, 3) for v in r["o"]], u=[round(v, 5) for v in r["u"]],
                                                          w=round(r["w"], 3), kind=r["kind"], door=round(r["door"], 3),
                                                          side=round(r.get("side", 0.0), 2))
                                             for k, r in P.storefronts.items()})

# ---------------- clear B's rendered city + building collision ----------------
CITY, COL = bpy.data.collections["CITY"], bpy.data.collections["COL"]
for o in list(CITY.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for o in list(COL.objects):
    if o.name.startswith("COL_bld_") or o.name in ("COL_land", "COL_landmarks"):
        bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.users == 0:
        bpy.data.meshes.remove(m)


def add_obj(name, g, coll=CITY, loc=(0, 0, 0), rot=0.0):
    me = kit_lib.to_mesh(g, name)
    # drop unused material slots so the glb carries only what is drawn
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = (0, 0, rot)
    coll.objects.link(ob)
    return ob


def prism_mesh(name, polys, coll):
    """polys: [(poly2d, zb, zt)] -> one mesh of closed vertical prisms (collision)."""
    v, f = [], []
    for poly, zb, zt in polys:
        n = len(poly)
        b = len(v)
        v += [(p[0], p[1], zb) for p in poly] + [(p[0], p[1], zt) for p in poly]
        f.append([b + n + i for i in range(n)])
        f.append([b + i for i in reversed(range(n))])
        for i in range(n):
            j = (i + 1) % n
            f.append([b + i, b + j, b + n + j, b + n + i])
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


city, blocks, ex = P.city, P.blocks, P.ex
rng = __import__("random").Random(77)

# ---------------- bespoke CITY geometry ----------------
add_obj("city_road", BS.build_roads(city, P.in_trap_zone))
add_obj("city_sidewalk", BS.build_sidewalks(blocks))
add_obj("city_courtyards", BS.build_courtyards(blocks, lambda pts: P.in_corridor(pts, 12.0)))
land = add_obj("city_land", BS.build_land(ex, P.land_h, P.platform_loops()))
# the mosque's raised avlu: retaining walls, steps, şadırvan, cypresses (plan.mosque_platform)
_rect, _top = P.mosque_platform()
_road = _top - PL.AVLU_RAISE
add_obj("lm_mosque_avlu", BS.build_mosque_avlu(_rect, _top, P.land_natural, _road))
# small sebil fountain on the precinct meydan (the roundabout's sebil at 0.42: drum = the basin rim)
_extra_col = []
# Collision of round things follows their visible rim: a square round a drum sticks its corners out past the kerb
# (the roundabout's crossed squares reached 8.3 m over a 6.5 m drum: an invisible wall in the ring lane).
circle = lambda cx, cy, r, n: [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
for kind, (ex_, ey_), ez_ in P.extras:
    if kind == "sebil":
        so = add_obj("sq_sebil", BS.build_monument(), loc=(ex_, ey_, ez_))
        so.scale = (0.42, 0.42, 0.42)
        _extra_col.append((circle(ex_, ey_, PL.L.ISLAND_R * 0.42, 16), ez_ - 0.5, ez_ + 5.0))
add_obj("city_ground", BS.build_ground())
add_obj("city_quay_wall", BS.build_quay())
add_obj("city_piers", BS.build_piers())
add_obj("city_stairs", BS.build_stairs(ex["steps"]))
if PL.L.RAIL:
    add_obj("city_railway", BS.build_railway())
add_obj("city_arcade", BS.build_arcade(city))
add_obj("city_islands", BS.build_islands(P.islands))

# Hero landmarks (plan.LANDMARKS: position, yaw, scale). Local footprints for collision + vista targets.
sq = {i: b for b in blocks if b["square"] for i, s in enumerate(PL.L.SQUARES) if PL.G.point_in_poly(s, b["curb"])}
LMS = {
    # name: (builder, ground z fn, collision boxes [(x0, y0, x1, y1, z1)], vista targets [(x, y, z)])
    "mosque": (BS.build_mosque, P.land_h,   # on its own terrace (plan.mosque_terrace), across E_37 from the precinct
               [(-11, -11.3, 11, 11, 30), (-14.5, -14.5, -11.3, -11.3, 46), (11.3, -14.5, 14.5, -11.3, 46)],
               [(0, 0, 21), (-12.9, -12.9, 45), (12.9, -12.9, 45), (0, 0, 15)]),
    "clocktower": (BS.build_clocktower, lambda p: PL.Planner.ground_z(sq[0], p), [(-4.2, -4.2, 4.2, 4.2, 31)],
                   [(0, 0, 18.5), (0, 0, 26), (0, 0, 12)]),
    "planetree": (BS.build_planetree, lambda p: PL.Planner.ground_z(sq[1], p),
                  [(-1.0, -1.0, 1.0, 1.0, 10)], [(0, 0, 12), (0, 0, 15), (3, 3, 9)]),
    "ferry_terminal": (BS.build_ferry_terminal, P.land_h, [(-8, -10, 8, 10, 12), (-8, -2.6, -3.8, 2.6, 26)],
                       [(-6, 0, 22), (-6, 0, 14.6), (-6, 8.2, 12)]),
    # the planted island drum (ROUND below) and the sebil are solid: no driving over the flowers
    "monument": (BS.build_monument, lambda p: 0.0,
                 [(-4.4, -4.4, 4.4, 4.4, 12)],
                 [(0, 0, 11), (0, 0, 8), (0, 0, 5)]),
}
# Overhead / see-through parts (porticos, canopies and their columns): COL_arcade_landmarks, solid for the car but
# in THIN_GROUPS, which the chase camera's clearance cast ignores (cityMap.ts: COL_arcade*), so driving under the
# mosque portico no longer pulls the camera into the car. (x0, y0, x1, y1, z0, z1), landmark-local.
THIN = {
    "mosque": [(x - 0.35, -17.15, x + 0.35, -16.45, 0.0, 5.4) for x in (-9.6, -3.25, 3.25, 9.6)]
              + [(-9.9, -17.2, 9.9, -11.0, 5.4, 8.4)],
    "ferry_terminal": [(x - 0.2, y - 0.2, x + 0.2, y + 0.2, 0.15, 5.2) for x in (11.0, 16.5) for y in (-5.6, 5.6)]
                      + [(6.9, -6.2, 17.2, 6.2, 5.2, 5.7)],
}
# Round platforms, landmark-local (radius, segments, top): the drum's kerb / the plane tree ring's lip, as built.
ROUND = {"monument": (PL.L.ISLAND_R, 32, 1.2), "planetree": (5.4, 24, 0.65)}
if MAP:   # other layouts: only the hero pieces their plan tables place (the rest is landmarks_<MAP>.py)
    LMS = {k: v for k, v in LMS.items() if k in PL.LANDMARKS}
lm_world = {}
lmc = []
lmt = []
for name, (build, zfn, boxes, targets) in LMS.items():
    x, y, yaw_d, scl = PL.LANDMARKS[name]
    z = zfn((x, y))
    ob = add_obj("lm_" + name, build(), loc=(x, y, z), rot=math.radians(yaw_d))
    ob.scale = (scl, scl, scl)
    ca, sa = math.cos(math.radians(yaw_d)), math.sin(math.radians(yaw_d))
    W = lambda lx, ly: (x + (lx * ca - ly * sa) * scl, y + (lx * sa + ly * ca) * scl)
    for x0, y0, x1, y1, z1 in boxes:
        lmc.append(([W(x0, y0), W(x1, y0), W(x1, y1), W(x0, y1)], z - 1.0, z + z1 * scl))
    if name in ROUND:
        r_, n_, z1 = ROUND[name]
        lmc.append((circle(x, y, r_ * scl, n_), z - 1.0, z + z1 * scl))
    for x0, y0, x1, y1, z0_, z1 in THIN.get(name, []):
        lmt.append(([W(x0, y0), W(x1, y0), W(x1, y1), W(x0, y1)], z + z0_ * scl, z + z1 * scl))
    lm_world[name] = (ob, [(*W(tx, ty), z + tz * scl) for tx, ty, tz in targets])

# splitter islands: planted, solid to 1 m, the kerb's pointed hexagon (bespoke.build_islands)
for (cx, cy), u, ln, w, z in P.islands:
    n_ = PL.left(u)
    pts = [(-ln / 2, 0), (-ln / 2 + 1.2, -w / 2), (ln / 2 - 1.2, -w / 2), (ln / 2, 0), (ln / 2 - 1.2, w / 2),
           (-ln / 2 + 1.2, w / 2)]
    lmc.append(([(cx + u[0] * a + n_[0] * b, cy + u[1] * a + n_[1] * b) for a, b in pts], z - 0.5, z + 1.0))

for e_ in city.edges:   # divided roads: the central strip is solid (bespoke.median)
    if getattr(e_, "median", 0):
        lmc.extend(BS.median_col(e_))

for i, (x, y, z, kind) in enumerate(P.towers):
    add_obj(f"sanayi_{kind}_{i}", BS.build_chimney() if kind == "chimney" else BS.build_water_tower(), loc=(x, y, z - 0.5),
            rot=rng.uniform(0, 6.28))

if MAP:   # the map's bespoke pieces: landmarks, walls, set dressing, designer anchors
    __import__(f"landmarks_{MAP}").dress(globals())

# ---------------- DRESSING: collection instances of the linked kit ----------------
# DRESSING_LOD holds the K_lod stand-ins of the dressed buildings (same footprint, floors, colour); excluded from
# the view layer so renders show the full buildings, exported into city_layout.json with the building ids.
def instance_coll(cname, recs, prefix, exclude=False, keep=()):
    co = bpy.data.collections.get(cname) or bpy.data.collections.new(cname)
    if co.name not in sc.collection.children:
        sc.collection.children.link(co)
    for k, rec in enumerate(recs):
        name, loc, yaw, scale, tint, d, b = rec[1]
        k = rec[0]
        e = bpy.data.objects.new(f"{prefix}{k:05d}_{name}", None)
        e.instance_type = "COLLECTION"
        e.instance_collection = MODS[name]
        e.location = loc
        e.rotation_euler = (0, 0, yaw)
        e.scale = scale
        e.empty_display_size = 0.5
        e["tint"] = tint
        e["d"] = d
        if b is not None:
            e["b"] = b
        if k in keep:
            e["k"] = 1
        co.objects.link(e)
    sc.view_layers[0].layer_collection.children[co.name].exclude = exclude


MID = ("K_lodm", "K_lodu")   # mid-LOD walls (game only, cityMap tiers): excluded like the stand-ins
# (index, record): the index is the planner's, so P.mid_keep (skins kept in the mid LOD tier) still matches
instance_coll("DRESSING", [(i, r) for i, r in enumerate(P.inst) if not r[0].startswith(MID)], "I", keep=P.mid_keep)
instance_coll("DRESSING_MID", [(i, r) for i, r in enumerate(P.inst) if r[0].startswith(MID)], "M", exclude=True)
instance_coll("DRESSING_LOD", list(enumerate(P.lods)), "L", exclude=True)
# buildings[b] = {lod: name of the stand-in empty or "", c: [x, y] Blender}; the exporter maps names to indices
sc["buildings"] = __import__("json").dumps([{"lod": (f"L{r['lod']:05d}_{P.lods[r['lod']][0]}" if r["lod"] >= 0 else ""),
                                             "c": [round(r["c"][0], 2), round(r["c"][1], 2)]} for r in P.buildings])

# ---------------- COL ----------------
by_d = {}
for poly, zb, zt, d in P.col:
    by_d.setdefault(d, []).append((poly, zb, zt))
for d, polys in by_d.items():
    prism_mesh(f"COL_bld_{d}", polys, COL)
cores = []
for b in blocks:
    if b["core"]:
        z = min(p[2] for p in b["core"])
        zt = max(p[2] for p in b["core"]) + PL.CH + 1.9
        cores.append(([p[:2] for p in b["core"]], z - 0.5, zt))
prism_mesh("COL_block_cores", cores, COL)
# avlu: solid platform to the front wall's face, plus the steps block (stairs + cheek walls) in the middle: one box
# out to the steps' foot along the whole front stood 2.7 m proud of the wall. Two prisms (no shared vertex), so each
# stays its own convex hull (cityMap.ts solids()). Sizes as bespoke.build_mosque_avlu (BAND 0.7, STEP_W 6, STEP_D 3.2).
_x0, _x1, _y0, _y1 = _rect
_cx = (_x0 + _x1) / 2
lmc.append(([(_x0, _y0 - 0.7), (_x1, _y0 - 0.7), (_x1, _y1), (_x0, _y1)], _road - 1.0, _top + 0.45))
lmc.append(([(_cx - 3.6, _y0 - 3.2), (_cx + 3.6, _y0 - 3.2), (_cx + 3.6, _y0 - 0.7), (_cx - 3.6, _y0 - 0.7)], _road - 1.0, _top + 0.45))
prism_mesh("COL_landmarks", lmc + _extra_col, COL)
prism_mesh("COL_arcade_landmarks", lmt, COL)
cl = bpy.data.objects.new("COL_land", land.data.copy())
cl.data.materials.clear()
COL.objects.link(cl)

# ---------------- vista check: every landmark must be seen from >= 2 street-level viewpoints ----------------
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

verts, polys, owner = [], [], []


def bvh_add(poly, zb, zt, tag):
    n = len(poly)
    b = len(verts)
    verts.extend([(p[0], p[1], zb) for p in poly] + [(p[0], p[1], zt) for p in poly])
    for i in range(n):
        j = (i + 1) % n
        polys.append((b + i, b + j, b + n + j, b + n + i))
        owner.append(tag)
    polys.append(tuple(b + n + i for i in range(n)))
    owner.append(tag)


for poly, zb, zt, d in P.col:
    bvh_add(poly, zb, zt + 2.0, "bld")  # + roof allowance: boxes stop at the eaves
dg = bpy.context.evaluated_depsgraph_get()
for name, (ob, _) in lm_world.items():
    me = ob.evaluated_get(dg).to_mesh()
    mw = ob.matrix_world
    b = len(verts)
    verts.extend([tuple(mw @ v.co) for v in me.vertices])
    for p in me.polygons:
        polys.append(tuple(b + v for v in p.vertices))
        owner.append(name)
    ob.evaluated_get(dg).to_mesh_clear()
lme = land.data
b = len(verts)
verts.extend([tuple(v.co) for v in lme.vertices])
for p in lme.polygons:
    polys.append(tuple(b + v for v in p.vertices))
    owner.append("land")
tree = BVHTree.FromPolygons(verts, polys, all_triangles=False)
views = []
for e in city.edges:
    for s in e.samples(e.ra, e.L - e.rb, 10.0):
        p, nl = e.pos(s), PL.left(e.tan(s))
        for side in (-1, 1):
            views.append((Vector((p[0] + nl[0] * side * e.h / 2, p[1] + nl[1] * side * e.h / 2, e.z(s) + 1.6)),
                          f"{city.names[e.a]}-{city.names[e.b]}"))
VISTA = {}
for name, (ob, targets) in lm_world.items():
    seen, streets, dmin = 0, set(), 1e9
    for v, label in views:
        for t in targets:
            t = Vector(t)
            dv = t - v
            dist = dv.length
            if dist > 420 or dist < 5:
                continue
            hit = tree.ray_cast(v, dv.normalized(), dist + 0.5)
            if hit[0] is None or owner[hit[2]] == name or (hit[0] - t).length < 1.5:
                seen += 1
                streets.add(label)
                dmin = min(dmin, dist)
                break
    VISTA[name] = (seen, len(streets), dmin)
    print(f"VISTA {name:15s} seen from {seen:4d} street viewpoints on {len(streets):3d} streets "
          f"(nearest {dmin:.0f} m) -> {'OK' if seen >= 2 else 'FAIL'}")
print(f"VISTA street-end blank walls re-dressed: {P.vista_fixes}, exposed walls skinned: {P.skins}")
sc["vista"] = str(VISTA)

sc["dressed"] = 1
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=OUT, relative_remap=True)
full = sum(TRIS[i[0]] for i in P.inst if i[6] is not None)
print("DRESS_OK", OUT, "instances", len(P.inst), "modules", len(P.used_modules), "buildings", len(P.buildings),
      "with lod", sum(r["lod"] >= 0 for r in P.buildings), "lod-only", P.lod_only,
      "| tris full-detail buildings", full, "lod stand-ins", sum(TRIS[i[0]] for i in P.lods),
      "props/other", sum(TRIS[i[0]] for i in P.inst if i[6] is None))
