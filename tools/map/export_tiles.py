# Streamed city tiles (src/world/tiles/tileTypes.ts is the contract). Called by export_city.py after city.json,
# city_layout.json, city.glb and city_col.glb are written; reads the two json files back so the tiles hold exactly
# the monolithic data. Writes public/map/tiles/ via a scratch folder that replaces it only if validation passes.
import glob
import json
import math
import os
import re
import shutil
import struct
import statistics

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

SIZE = 128.0
BASE = ("city_ground",)  # CITY meshes too big to tile (3 km ground quad): base.glb, uncut, always loaded
VERSION = 1


def tkey(ix, iz):
    return f"{ix}_{iz}"


def tile_of(x, z):
    return int(math.floor(x / SIZE)), int(math.floor(z / SIZE))


def r3(v):
    return round(v, 3) + 0.0


class Bounds:
    def __init__(self):
        self.lo = [math.inf] * 3
        self.hi = [-math.inf] * 3

    def add(self, p):
        for k in range(3):
            self.lo[k] = min(self.lo[k], p[k])
            self.hi[k] = max(self.hi[k], p[k])

    def out(self):
        return [r3(v) for v in self.lo + self.hi]


def glb_tris(path):
    with open(path, "rb") as f:
        data = f.read()
    n = struct.unpack_from("<I", data, 12)[0]
    gl = json.loads(data[20:20 + n])
    tris = 0
    for m in gl.get("meshes", []):
        for p in m["primitives"]:
            acc = p.get("indices", p["attributes"]["POSITION"])
            tris += gl["accessors"][acc]["count"] // 3
    return tris


# ---------- geometry: cut on the grid, assign triangles by centroid ----------
def cut(o):
    """World-space bmesh of o, bisected on every tile border it crosses and triangulated."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    # game x = bx, game z = -by: both grids sit on multiples of SIZE in Blender coords too
    for axis, lo, hi in ((0, min(xs), max(xs)), (1, min(ys), max(ys))):
        for k in range(math.floor(lo / SIZE) + 1, math.ceil(hi / SIZE)):
            co = Vector((0, 0, 0))
            co[axis] = k * SIZE
            no = Vector((0, 0, 0))
            no[axis] = 1
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.faces.ensure_lookup_table()
    return bm


def tri_area(f):
    a, b, c = (l.vert.co for l in f.loops)
    return (b - a).cross(c - a).length / 2


def cut_collection(coll):
    """{key: [(src object, bmesh piece face indices)]} plus per-object cut data and accounting."""
    per_tile, cuts, stats = {}, {}, {"src_tris": 0, "cut_tris": 0}
    for o in sorted((o for o in bpy.data.collections[coll].all_objects if o.type == "MESH"), key=lambda o: o.name):
        if o.name in BASE or not o.data.vertices:   # e.g. city_islands on a map without roundabouts
            continue
        me = o.data
        me.calc_loop_triangles()
        stats["src_tris"] += len(me.loop_triangles)
        bm = cut(o)
        groups = {}
        for f in bm.faces:
            c = f.calc_center_median()
            groups.setdefault(tkey(*tile_of(c.x, -c.y)), []).append(f.index)
        stats["cut_tris"] += len(bm.faces)
        cuts[o.name] = (o, bm)
        for k, fi in groups.items():
            per_tile.setdefault(k, []).append((o.name, fi))
    return per_tile, cuts, stats


def corner_normals(bm, src):
    tmp = src.data.copy()
    bm.to_mesh(tmp)
    n = [tuple(c.vector) for c in tmp.corner_normals]
    bpy.data.meshes.remove(tmp)
    return n


def piece(name, src_obj, src_mesh_name, bm, faces, whole, cnormals, scratch):
    """New object named exactly like the source (sources are renamed meanwhile), identity transform."""
    if whole:
        sub = bm
    else:
        sub = bm.copy()
        keep = set(faces)
        sub.faces.ensure_lookup_table()
        bmesh.ops.delete(sub, geom=[f for f in sub.faces if f.index not in keep], context="FACES")
    me = src_obj.data.copy()
    sub.to_mesh(me)
    if sub is not bm:
        sub.free()
    me.name = src_mesh_name
    if src_obj.data.color_attributes.active_color_name:
        me.color_attributes.active_color_name = src_obj.data.color_attributes.active_color_name
    if cnormals is not None:
        # smooth faces cut on a border keep the normals of the whole mesh (no shading seam at tile edges)
        me.normals_split_custom_set([cnormals[3 * fi + j] for fi in faces for j in range(3)])
    ob = bpy.data.objects.new(name, me)
    scratch.objects.link(ob)
    return ob


def export_geometry(coll, tmp_dir, suffix, export_fn, scratch, tile_bounds, results):
    per_tile, cuts, stats = cut_collection(coll)
    # the exporter walks the whole view layer even with use_selection: hide everything but the scratch pieces
    # (~19k dressing empties) while the tiles are written; restored below
    hidden = [lc for lc in bpy.context.view_layer.layer_collection.children
              if lc.collection != scratch and not lc.exclude]
    for lc in hidden:
        lc.exclude = True
    orig = {}
    for name, (o, bm) in cuts.items():
        orig[name] = (o.name, o.data.name)
        o.name = "__src_" + name
        o.data.name = "__src_" + orig[name][1]
    cn = {}
    for name, (o, bm) in cuts.items():
        multi = sum(1 for lst in per_tile.values() for n, _ in lst if n == name) > 1
        if multi and any(p.use_smooth for p in o.data.polygons):
            cn[name] = corner_normals(bm, o)
    area = 0.0
    for key in sorted(per_tile):
        objs = []
        b = tile_bounds.setdefault(key, Bounds())
        tris = 0
        for name, faces in per_tile[key]:
            o, bm = cuts[name]
            whole = len(faces) == len(bm.faces)
            for fi in faces:
                f = bm.faces[fi]
                area += tri_area(f)
                for l in f.loops:
                    v = l.vert.co
                    b.add((v.x, v.z, -v.y))
            tris += len(faces)
            objs.append(piece(name, o, orig[name][1], bm, faces, whole, cn.get(name), scratch))
        path = os.path.join(tmp_dir, f"{key}{suffix}.glb")
        export_fn(path, objs)
        for ob in objs:
            me = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.meshes.remove(me)
        results.setdefault(key, {})[suffix] = tris
    for lc in hidden:
        lc.exclude = False
    for name, (o, bm) in cuts.items():
        o.name, o.data.name = orig[name]
        bm.free()
    stats["tile_area"] = area
    return stats


def cut_area_check(coll, skip=()):
    # world-space area of the triangulated source (ngon calc_area differs for non-planar faces); bisecting
    # non-planar faces moves it by ~2e-5, a dropped or doubled face shows above the 1e-4 tolerance
    total = 0.0
    for o in bpy.data.collections[coll].all_objects:
        if o.type != "MESH" or o.name in skip:
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.transform(o.matrix_world)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        total += sum(tri_area(f) for f in bm.faces)
        bm.free()
    return total


# ---------- graph / places ----------
def sample(e, t, lateral=0.0):
    # same as roadGraph.ts sample(): arc length in 3D, lateral offset to the left of travel
    pts = e["pts"]
    cum = [0.0]
    for p, q in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.dist(p, q))
    s = min(max(t, 0), 1) * cum[-1]
    i = 1
    while i < len(pts) - 1 and cum[i] < s:
        i += 1
    p, q = pts[i - 1], pts[i]
    seg = cum[i] - cum[i - 1]
    k = (s - cum[i - 1]) / seg if seg > 0 else 0
    l = math.hypot(q[0] - p[0], q[2] - p[2]) or 1
    dx, dz = (q[0] - p[0]) / l, (q[2] - p[2]) / l
    return (p[0] + (q[0] - p[0]) * k + dz * lateral, p[1] + (q[1] - p[1]) * k, p[2] + (q[2] - p[2]) * k - dx * lateral,
            dx, dz)


# ---------- anchors (contract: src/world/tiles/anchorTypes.ts) ----------
GF, FH = 3.6, 3.2  # dress_city plan.py: ground floor / upper floor heights
CROWD_KINDS = {"carsi", "iskele", "durak", "meydan", "caybahcesi", "stadium", "park"}
DESIGNER_TYPES = {"cutscene", "regular", "crowd", "signature"}
FACADE = re.compile(r"K_facade_w\d+_f(\d+)_")


def gpos(o):
    p = o.matrix_world.translation
    return [r3(p[0]), r3(p[2]), r3(-p[1])]


def gheading(o):
    d = o.matrix_world.to_3x3() @ Vector((0, 1, 0))  # the empty's +Y
    return round(math.atan2(d[0], -d[1]), 4)


def kids(o, prefix):
    return sorted((c for c in o.children if c.name.startswith(prefix)), key=lambda c: c.name)


def up(p, h):
    return [p[0], r3(p[1] + h), p[2]]


def cam_override(o, look_default, errors):
    """CameraMark from a child empty CAM_* of o (optional child LOOK_*, optional prop fov), else None."""
    cams = kids(o, "CAM")
    if not cams:
        return None
    if len(cams) > 1:
        errors.append(f"{o.name}: more than one CAM child")
    c = cams[0]
    looks = kids(c, "LOOK")
    return {"p": gpos(c), "look": gpos(looks[0]) if looks else look_default, "fov": round(float(c.get("fov", 50)), 2)}


def facade_floors(layout):
    """[(game p, storeys)] of every dressed facade: its origin is the storefront origin of a dressed place."""
    mods = layout["modules"]
    out = []
    for r in layout["instances"]:
        m = FACADE.match(mods[r["m"]])
        if m:
            out.append((r["p"], int(m.group(1)) + 1))  # f<n> counts the upper floors
    return out


def place_anchors(city, layout, place_names, errors):
    sidewalk, curb_h = city.get("sidewalk", 2.5), city.get("curbH", 0.15)
    facades = facade_floors(layout)
    out = []
    for i, p in enumerate(city["places"]):
        if p["kind"] not in ("shop", "home"):
            continue
        o = bpy.data.objects[place_names[i]]
        e = city["edges"][p["edge"]]
        x, y, z, dx, dz = sample(e, p["t"], p["side"] * (e["width"] / 2 - 2))  # roadGraph.ts places[i].x/y/z
        hx, hz = p["side"] * dz, -p["side"] * dx  # towards the storefront side (left of travel is (dz, -dx))
        kerb = [r3(x), r3(y), r3(z)]
        f = p.get("front")
        floors = 3
        if f:
            ox, oy, oz = f["o"]
            ux, _, uz = f["u"]
            along = f["door"] if f["door"] > 0 else f["w"] / 2  # dressed shops without a door offset: mid frontage
            door = [r3(ox + ux * along), r3(oy), r3(oz + uz * along)]
            nx, _, nz = f["n"]
            near = [s for q, s in facades if math.dist(q, f["o"]) < 0.05]
            if near:
                floors = near[0]
        else:
            # kerb point is 2 m inside the road: + 2 m to the kerb + the sidewalk = the facade line
            door = [r3(x + hx * (2 + sidewalk)), r3(y + curb_h), r3(z + hz * (2 + sidewalk))]
            ux, uz = hz, -hx
            nx, nz = -hx, -hz
        if nx * hx + nz * hz > 0:  # n must face the street
            nx, nz = -nx, -nz
        heading = round(math.atan2(hx, hz), 4)
        # default shot: from the far sidewalk across the street, eye height, looking at the door
        back = e["width"] - 2 + sidewalk / 2
        default_cam = {"p": [r3(x - hx * back), r3(y + curb_h + 1.7), r3(z - hz * back)], "look": up(door, 1.6),
                       "fov": 50}
        cam = cam_override(o, up(door, 1.6), errors) or default_cam
        a = {"id": place_names[i], "type": "pickup" if p["kind"] == "shop" else "door", "p": kerb, "heading": heading, "place": i, "door": door}
        if p["kind"] == "shop":
            if not p.get("shop"):
                errors.append(f"{place_names[i]}: shop place without a shop tag")
            a.update(shop=p.get("shop"), tucked=bool(o.get("tucked", False)), cam=cam)
            for k in ("balcony", "kapici"):
                if k in o:
                    errors.append(f"{place_names[i]}: '{k}' is only for homes")
        else:
            a["floors"] = floors
            if bool(o.get("balcony", False)):
                # top floor's level; the basket lands on the sidewalk 1 m out from the facade under it
                a["balcony"] = {"height": r3(GF + max(0, floors - 2) * FH),
                                "basket": [r3(door[0] + nx), door[1], r3(door[2] + nz)]}
            if bool(o.get("kapici", False)):
                # beside the door (1 m along the facade, 0.6 m out), facing the street
                a["kapici"] = {"p": [r3(door[0] + ux + nx * 0.6), door[1], r3(door[2] + uz + nz * 0.6)],
                               "heading": round(math.atan2(nx, nz), 4)}
            if "tucked" in o:
                errors.append(f"{place_names[i]}: 'tucked' is only for shops")
            a["cam"] = cam
        out.append(a)
    return out


def trap_anchors(city):
    out = []
    for i, t in enumerate(city["traps"]):
        x, y, z, dx, dz = sample(city["edges"][t["edge"]], t["t"])
        out.append({"id": f"T_{i}", "type": "fakeStreet", "p": [r3(x), r3(y), r3(z)],
                    "heading": round(math.atan2(dx, dz), 4), "trap": i, "edge": t["edge"], "t": t["t"],
                    "kinds": t["kinds"]})
    return out


def num(o, key, errors, default=None):
    if key not in o:
        if default is None:
            errors.append(f"anchor {o.name}: missing prop '{key}'")
            return 0.0
        return default
    try:
        return float(o[key])
    except (TypeError, ValueError):
        errors.append(f"anchor {o.name}: prop '{key}' is not a number")
        return 0.0


def designer_anchor(o, errors):
    typ = str(o.get("type", ""))
    a = {"id": o.name, "type": typ, "p": gpos(o), "heading": gheading(o)}
    if typ == "cutscene":
        a["radius"] = r3(num(o, "radius", errors))
        cam = cam_override(o, up(a["p"], 1.6), errors)
        if not cam:
            errors.append(f"anchor {o.name}: cutscene without a CAM child")
        a["cam"] = cam
        a["marks"] = [{"p": gpos(m), "heading": gheading(m), "role": m.name.split("_")[1].split(".")[0]}
                      for m in kids(o, "MARK_")]
        if not a["marks"] or not all(m["role"] for m in a["marks"]):
            errors.append(f"anchor {o.name}: cutscene needs MARK_<role>_<n> children")
        if "template" in o:
            a["template"] = str(o["template"])
    elif typ == "crowd":
        kind = str(o.get("kind", ""))
        if kind not in CROWD_KINDS:
            errors.append(f"anchor {o.name}: crowd kind '{kind}' is not one of {sorted(CROWD_KINDS)}")
        polys = [c for c in kids(o, "POLY") if c.type == "MESH" and c.data.polygons]
        if len(polys) != 1:
            errors.append(f"anchor {o.name}: crowd needs exactly one POLY_* child mesh with a face")
            return None
        mo = polys[0]
        face = max(mo.data.polygons, key=lambda f: f.area)
        pts = [mo.matrix_world @ mo.data.vertices[v].co for v in face.vertices]
        a["p"] = [r3(sum(v.x for v in pts) / len(pts)), r3(sum(v.z for v in pts) / len(pts)),
                  r3(-sum(v.y for v in pts) / len(pts))]
        a.update(kind=kind, poly=[[r3(v.x), r3(-v.y)] for v in pts], density=round(num(o, "density", errors, 1.0), 3),
                 idle=[gpos(c) for c in kids(o, "IDLE_")],
                 seats=[{"p": gpos(c), "heading": gheading(c)} for c in kids(o, "SEAT_")])
    elif typ == "signature":
        a["name"] = {"en": str(o.get("name_en", "")), "tr": str(o.get("name_tr", ""))}
        if not (a["name"]["en"] and a["name"]["tr"]):
            errors.append(f"anchor {o.name}: signature needs name_en and name_tr")
        a["radius"] = r3(num(o, "radius", errors))
    elif typ == "regular":
        a.update(slot=str(o.get("slot", "")), role=str(o.get("role", "")), target=str(o.get("target", "")))
        if not a["slot"]:
            errors.append(f"anchor {o.name}: regular needs a slot")
        if a["role"] not in ("home", "shop"):
            errors.append(f"anchor {o.name}: regular role '{a['role']}' is not home | shop")
    else:
        errors.append(f"anchor {o.name}: type '{typ}' is not one of {sorted(DESIGNER_TYPES)}")
        return None
    return a


def empty_anchors(by_id, errors):
    """Designer anchors: the unparented empties of the ANCHORS collection (children are their parts)."""
    if "ANCHORS" not in bpy.data.collections:
        return []
    out = []
    for o in sorted(bpy.data.collections["ANCHORS"].all_objects, key=lambda o: o.name):
        if o.type != "EMPTY" or o.parent is not None:
            continue
        a = designer_anchor(o, errors)
        if a:
            out.append(a)
    slots = [a["slot"] for a in out if a["type"] == "regular"]
    if len(set(slots)) != len(slots):
        errors.append("regular anchors: slots are not unique")
    for a in out:
        if a["type"] != "regular":
            continue
        t = by_id.get(a["target"])
        want = "door" if a["role"] == "home" else "pickup"
        if not t or t["type"] != want:
            errors.append(f"anchor {a['id']}: target '{a['target']}' is not a {want} anchor (role {a['role']})")
            continue
        a["p"], a["heading"] = t["p"], t["heading"]
    return out


# ---------- placements ----------
def module_corners(mods):
    C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))  # Blender local -> glTF Y-up local
    out = []
    for n in mods:
        o = bpy.data.collections[n].objects[0]
        out.append([C @ (o.matrix_world @ Vector(c)) for c in o.bound_box])
    return out


def inst_box(rec, corners):
    q = Quaternion((rec["r"][3], rec["r"][0], rec["r"][1], rec["r"][2]))
    s = rec.get("s", (1, 1, 1))
    p = Vector(rec["p"])
    return [p + q @ Vector((c.x * s[0], c.y * s[1], c.z * s[2])) for c in corners[rec["m"]]]


# ---------- main ----------
def export_tiles(out_dir, place_names, export_city_fn, export_col_fn):
    errors, notes = [], []
    city = json.load(open(os.path.join(out_dir, "city.json"), encoding="utf-8"))
    layout = json.load(open(os.path.join(out_dir, "city_layout.json"), encoding="utf-8"))
    inst, mods, blds = layout["instances"], layout["modules"], layout.get("buildings", [])

    final = os.path.join(out_dir, "tiles")
    tmp = os.path.join(out_dir, "tiles.tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)

    tiles = {}  # key -> Tile dict

    def tile(key):
        if key not in tiles:
            tiles[key] = {"version": VERSION, "key": key, "placements": [], "graph": {"nodes": [], "edges": []},
                          "anchors": []}
        return tiles[key]

    bounds = {}

    def bnd(key):
        return bounds.setdefault(key, Bounds())

    # far layer: every building's stand-in; the stand-in is not repeated in the tile placements
    lod_of = {b["lod"] for b in blds if b["lod"] >= 0}
    far = {"version": VERSION, "buildings": [], "fillers": []}
    for b in blds:
        cx, cz = b["c"]
        far["buildings"].append({"c": b["c"], "tile": tkey(*tile_of(cx, cz)),
                                 "lod": inst[b["lod"]] if b["lod"] >= 0 else None})

    corners = module_corners(mods)

    def expected_tile(rec):
        # building parts load with their building: the tile of its centre
        return far["buildings"][rec["b"]]["tile"] if "b" in rec else tkey(*tile_of(rec["p"][0], rec["p"][2]))

    moved = 0
    for i, rec in enumerate(inst):
        if i in lod_of:
            continue
        if "b" not in rec and mods[rec["m"]].startswith("K_lod_"):
            far["fillers"].append(rec)  # map-edge filler: always drawn
            continue
        key = expected_tile(rec)
        moved += key != tkey(*tile_of(rec["p"][0], rec["p"][2]))
        tile(key)["placements"].append(rec)
        for c in inst_box(rec, corners):
            bnd(key).add(c)

    for i, n in enumerate(city["nodes"]):
        key = tkey(*tile_of(n["x"], n["z"]))
        tile(key)["graph"]["nodes"].append({"id": i, "node": n})
        bnd(key).add((n["x"], n["y"], n["z"]))
    for i, e in enumerate(city["edges"]):
        x, y, z, _, _ = sample(e, 0.5)
        key = tkey(*tile_of(x, z))
        tile(key)["graph"]["edges"].append({"id": i, "edge": e})
        for p in e["pts"]:
            bnd(key).add(p)

    anchors = place_anchors(city, layout, place_names, errors) + trap_anchors(city)
    anchors += empty_anchors({a["id"]: a for a in anchors}, errors)
    ids = [a["id"] for a in anchors]
    if len(set(ids)) != len(ids):
        errors.append("anchor ids are not unique")
    for a in anchors:
        key = tkey(*tile_of(a["p"][0], a["p"][2]))
        tile(key)["anchors"].append(a)
        bnd(key).add(a["p"])

    # geometry
    scratch = bpy.data.collections.new("_TILE_EXPORT")
    bpy.context.scene.collection.children.link(scratch)
    geo = {}
    base = [bpy.data.objects[n] for n in BASE if n in bpy.data.objects]
    base_tris = 0
    if base:
        export_city_fn(os.path.join(tmp, "base.glb"), base)
        base_tris = glb_tris(os.path.join(tmp, "base.glb"))
    city_stats = export_geometry("CITY", tmp, "", export_city_fn, scratch, bounds, geo)
    col_stats = export_geometry("COL", tmp, "_col", export_col_fn, scratch, bounds, geo)
    bpy.context.scene.collection.children.unlink(scratch)
    bpy.data.collections.remove(scratch)
    for key in geo:
        tile(key)

    # write
    manifest = {"version": VERSION, "size": int(SIZE), "base": "base.glb" if base else None, "modules": mods, "tiles": []}
    for key in sorted(tiles, key=lambda k: tuple(int(v) for v in k.split("_"))):
        ix, iz = (int(v) for v in key.split("_"))
        g = geo.get(key, {})
        manifest["tiles"].append({"key": key, "ix": ix, "iz": iz, "bounds": bounds[key].out(),
                                  "instances": len(tiles[key]["placements"]), "tris": g.get("", 0),
                                  "hasGlb": "" in g, "hasCol": "_col" in g})
        with open(os.path.join(tmp, f"{key}.json"), "w", encoding="utf-8") as f:
            json.dump(tiles[key], f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(tmp, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, separators=(",", ":"))
    with open(os.path.join(tmp, "far.json"), "w", encoding="utf-8") as f:
        json.dump(far, f, separators=(",", ":"))

    # ---------- validate (re-read from disk) ----------
    def canon(r):
        return json.dumps(r, sort_keys=True)

    man = json.load(open(os.path.join(tmp, "manifest.json")))
    farr = json.load(open(os.path.join(tmp, "far.json")))
    got_inst, got_nodes, got_edges, got_anchor = [], {}, {}, []
    city_tris = col_tris = 0
    for t in man["tiles"]:
        k = t["key"]
        td = json.load(open(os.path.join(tmp, f"{k}.json"), encoding="utf-8"))
        if len(td["placements"]) != t["instances"]:
            errors.append(f"{k}: manifest instances != placements")
        for r in td["placements"]:
            got_inst.append(canon(r))
            if "b" in r and not 0 <= r["b"] < len(farr["buildings"]):
                errors.append(f"{k}: building id {r['b']} out of range")
                break
            if expected_tile(r) != k:
                errors.append(f"{k}: placement in the wrong tile")
                break
        for n in td["graph"]["nodes"]:
            got_nodes[n["id"]] = got_nodes.get(n["id"], 0) + 1
            if canon(n["node"]) != canon(city["nodes"][n["id"]]):
                errors.append(f"{k}: node {n['id']} differs from city.json")
        for e in td["graph"]["edges"]:
            got_edges[e["id"]] = got_edges.get(e["id"], 0) + 1
            if canon(e["edge"]) != canon(city["edges"][e["id"]]):
                errors.append(f"{k}: edge {e['id']} differs from city.json")
        got_anchor += [a["id"] for a in td["anchors"]]
        if not (td["placements"] or td["graph"]["nodes"] or td["graph"]["edges"] or td["anchors"] or t["hasGlb"]
                or t["hasCol"]):
            errors.append(f"{k}: empty tile")
        for suffix, has in (("", t["hasGlb"]), ("_col", t["hasCol"])):
            path = os.path.join(tmp, f"{k}{suffix}.glb")
            if has != os.path.exists(path):
                errors.append(f"{k}{suffix}.glb: has flag does not match the file")
            elif has:
                n = glb_tris(path)
                if n != geo[k][suffix]:
                    errors.append(f"{k}{suffix}.glb: {n} tris in the file, {geo[k][suffix]} cut")
                if suffix == "":
                    city_tris += n
                    if n != t["tris"]:
                        errors.append(f"{k}: manifest tris {t['tris']} != glb {n}")
                else:
                    col_tris += n
    got_inst += [canon(b["lod"]) for b in farr["buildings"] if b["lod"] is not None]
    got_inst += [canon(r) for r in farr["fillers"]]
    if sorted(got_inst) != sorted(canon(r) for r in inst):
        errors.append(f"placements: {len(got_inst)} in tiles + far, {len(inst)} in city_layout.json (or records differ)")
    if len(farr["buildings"]) != len(blds):
        errors.append("far.json building count != city_layout.json")
    for name, got, n in (("nodes", got_nodes, len(city["nodes"])), ("edges", got_edges, len(city["edges"]))):
        if sorted(got) != list(range(n)) or any(v != 1 for v in got.values()):
            errors.append(f"graph {name}: not every id exactly once across tiles ({len(got)} of {n})")
    if sorted(got_anchor) != sorted(ids):
        errors.append("anchors: tiles do not hold every anchor exactly once")
    stray = set(os.listdir(tmp)) - {f"{t['key']}{s}" for t in man["tiles"] for s in (".json", ".glb", "_col.glb")} \
        - {"manifest.json", "far.json"} - ({"base.glb"} if man["base"] else set())
    if stray:
        errors.append(f"stray files in tiles/: {sorted(stray)[:3]}")
    for coll, st, mono, got in (("CITY", city_stats, "city.glb", city_tris), ("COL", col_stats, "city_col.glb", col_tris)):
        mono_tris = glb_tris(os.path.join(out_dir, mono))
        bt = base_tris if coll == "CITY" else 0
        if mono_tris != st["src_tris"] + bt:
            errors.append(f"{mono}: {mono_tris} tris, the {coll} collection has {st['src_tris']} + {bt} in base.glb")
        if got != st["cut_tris"]:
            errors.append(f"{coll}: {got} tris across tiles, {st['cut_tris']} after cutting")
        src_area = cut_area_check(coll, BASE)
        if abs(st["tile_area"] - src_area) > 1e-4 * src_area:
            errors.append(f"{coll}: tile area {st['tile_area']:.3f} m2 != source {src_area:.3f} m2")
        notes.append(f"tiles {coll}: {mono_tris} tris in {mono} -> {got} in tiles + {bt} in base.glb "
                     f"(+{got + bt - mono_tris} from cutting), cut area {src_area:.0f} m2 conserved")

    if errors:
        shutil.rmtree(tmp, ignore_errors=True)
        print("EXPORT_FAILED (tiles)")
        for m in errors[:30]:
            print("  ERROR", m)
        raise SystemExit(1)

    shutil.rmtree(final, ignore_errors=True)
    os.replace(tmp, final)

    def stats(vals):
        return f"min {min(vals)} median {statistics.median(vals):g} max {max(vals)}"

    ts = man["tiles"]
    size = sum(os.path.getsize(p) for p in glob.glob(os.path.join(final, "*")))
    mono = sum(os.path.getsize(os.path.join(out_dir, f)) for f in ("city.glb", "city_col.glb", "city_layout.json"))
    notes.append(f"tiles: {len(ts)} tiles of {int(SIZE)} m ({sum(t['hasGlb'] for t in ts)} with glb, "
                 f"{sum(t['hasCol'] for t in ts)} with col, {sum(1 for t in ts if t['instances'])} with placements)")
    with_inst = [t["instances"] for t in ts if t["instances"]]
    with_tris = [t["tris"] for t in ts if t["hasGlb"]]
    notes.append(f"tiles: instances per tile (tiles with any) {stats(with_inst)}; tris per tile glb {stats(with_tris)}")
    notes.append(f"tiles: {size / 1e6:.2f} MB in tiles/ vs {mono / 1e6:.2f} MB city.glb + city_col.glb + "
                 f"city_layout.json; far.json {os.path.getsize(os.path.join(final, 'far.json')) / 1e3:.0f} kB")
    notes.append(f"tiles: {len(anchors)} anchors, {len(far['fillers'])} K_lod fillers in far.json, {moved} building "
                 f"parts placed in their building's tile instead of the tile of p; base.glb "
                 f"{[o.name for o in base]} {base_tris} tris "
                 f"{os.path.getsize(os.path.join(final, 'base.glb')) / 1e3 if base else 0:.0f} kB")
    return notes
