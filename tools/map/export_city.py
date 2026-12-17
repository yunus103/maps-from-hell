# Exports the Blender city (assets/raw/map/city.blend) to the game:
#   public/map/city.json   (MapData, src/world/mapData.ts), validated; nothing is written if a rule fails
#   public/map/city.glb    (collection CITY)
#   public/map/city_col.glb (collection COL, no materials)
# Run headless (the exit code is 1 on a validation error):
#   blender --background assets/raw/map/city.blend --python-exit-code 1 --python tools/map/export_city.py [-- --no-glb]
#   (the dressed city: assets/raw/map/city/city_dressed.blend instead of city.blend)
# Blender Z-up -> game Y-up: x = bx, y = bz, z = -by. Heading 0 = game +Z.
#
# Dressed city (assets/raw/map/city/city_dressed.blend, made by assets/raw/map/city/dress_city.py) adds:
#   public/map/kit.glb          one node per kit module, named exactly as the module, at its origin (identity
#                               transform), from the kit collections linked out of assets/raw/map/kit/kit.blend.
#                               Materials: M_kit (kit_palette.png base colour, kit_palette_emit.png emission,
#                               vertex colour "Col" multiplies base colour, alphaTest 0.5 for the leaf cards),
#                               M_signs (kit_signs.png, also emissive), M_shadow (soft contact-shadow decals:
#                               three.js should use a transparent MeshBasicMaterial with depthWrite off, map =
#                               kit_palette, the vertex colour as opacity scale), M_kit2 (kit2.png 2048x1024
#                               RGBA base colour + kit2_emit.png emission, vertex colour multiplies, alphaTest
#                               0.5: sanayi/carsi words and icons, corrugated metal, graffiti, chain-link, LOD).
#   public/map/city_layout.json { version: 1, modules: string[], instances: { m: number /*module index*/,
#                               p: [x,y,z], r: [qx,qy,qz,qw], s?: [sx,sy,sz], tint?: number /*0..1 jitter seed,
#                               shared per building: three.js instanceColor +-8 %*/, d?: string /*district*/ }[] }
#                               Game coordinates (same conversion as city.json); r rotates the kit.glb node's
#                               local frame (glTF Y-up). s is omitted when it is (1,1,1). One InstancedMesh per
#                               module (chunk by d or by a grid).
#                               Per-building LOD (optional, backward compatible): instances that belong to a
#                               building (ground, facade, roof, cumba, balcony, dressing, its signs / awnings /
#                               door-side props) carry b: number, the building id. Top-level buildings: { lod: number
#                               /*instance index of its K_lod_w*_f*_<colour> stand-in, -1 = none (sanayi sheds)*/,
#                               c: [x, z] /*centre, game coords*/ }[]. The stand-in has the same footprint, floors and
#                               colour, sits exactly where the building is and carries the same b: draw either the
#                               full building (all instances with that b except the stand-in) or the stand-in, by
#                               distance from c (~100 m). Map-edge filler never near a street is a K_lod instance
#                               without b (always drawn).
#   public/map/city.glb         (collection CITY) only the bespoke geometry: land, roads (cobble / asphalt tiles),
#                               sidewalks + kerbs, courtyards, quay wall, piers, stairs, railway, bazaar canopy,
#                               landmarks, sanayi yards. It uses the kit materials by name (M_kit,
#                               M_signs, M_shadow, M_kit2) with TEXCOORD_0 + COLOR_0 but ships no images: bind the
#                               kit.glb materials by name.
#   kit.glb, city.glb and city_col.glb are Draco-compressed (GLTFLoader + DRACOLoader). kit.glb holds only the
#   modules city_layout.json references, and its textures are WebP (EXT_texture_webp, alpha kept).
#   public/map/city_col.glb     (collection COL) collision only: one simple box per building, block cores,
#                               land, road, sidewalks, quay, piers, stairs, railway, arcade posts, island.
#   public/map/tiles/           the same city as streamable 128 m tiles (contract: src/world/tiles/tileTypes.ts;
#                               writer: tools/map/export_tiles.py): manifest.json, far.json, <ix>_<iz>.json,
#                               <ix>_<iz>.glb (CITY), <ix>_<iz>_col.glb (COL), base.glb (CITY meshes too big to tile,
#                               export_tiles.BASE = city_ground: uncut, always loaded). Geometry is bisected on the tile borders
#                               and each triangle goes to the tile of its centroid; pieces keep their source object
#                               name and materials, same glb settings as city.glb / city_col.glb. Placements go to the
#                               tile of p, building parts (b) to the tile of their building's centre; each building's
#                               K_lod stand-in is only in far.json (buildings[b].lod) and the map-edge K_lod filler
#                               (no b) only in far.json fillers, neither in the tile placements. Graph nodes / edges keep their global ids. Validated against
#                               the monolithic files (every placement, node, edge, anchor once; triangle count and
#                               area); tiles/ is only replaced when that passes, else exit code 1.
#   Anchors (Tile.anchors, contract src/world/tiles/anchorTypes.ts; written by export_tiles.py, every anchor in the
#                               tile of its p, ids unique). Empty headings = the empty's +Y. Child parts are matched
#                               by name prefix (Blender's .001 suffixes are fine).
#     Places: kind shop -> 'pickup', kind home -> 'door' (other kinds none), id = P_<n>, p = the kerb point
#                               (roadGraph.ts places[i]), heading towards the storefront. door = the dressed storefront
#                               door (places[i].front), else kerb + heading * (2 m + sidewalk); floors = the dressed
#                               facade's storeys, else 3. Optional props on P_<n>: tucked (bool, shops), balcony (bool,
#                               homes: basket from the top floor to the sidewalk), kapici (bool, homes: kapıcı beside
#                               the door facing the street). cam: from the far sidewalk at the door, fov 50, unless P_<n>
#                               has a child empty CAM_* (prop fov, optional child LOOK_* = look point, else the door).
#     Traps: one 'fakeStreet' per city.json traps[i], id T_<i>, p on the centreline, heading along the edge.
#     Designer anchors: unparented empties in a collection ANCHORS, id = object name (e.g. A_galata_view), prop type:
#       cutscene  props radius (m), template (optional); child CAM_* (+ LOOK_*, default look = p + 1.6 m),
#                 children MARK_<role>_<n> (feet, heading; role without underscores), at least one.
#       crowd     props kind (CrowdKind), density (default 1); one child mesh POLY_* (its largest face = the walkable
#                 outline, p = its centre), children IDLE_<n> (standing spots), SEAT_<n> (heading = facing).
#       signature props name_en, name_tr, radius (m).
#       regular   props slot (unique, 'regular_1' ...), role (home | shop), target (P_<n> of a door / pickup anchor
#                 matching the role); p / heading copied from the target.
#     Unknown types / kinds, missing props or parts and bad targets fail the export.
# Without a DRESSING collection (B's plain city.blend) only the three original files are written, as before.
# Extra props beyond the mapData.ts conventions: scene["sidewalk"/"curbH"/"trapCount"],
# FTUE_SPAWN["pickup"/"dropoff"/"lieNode"/"lieExit"], D_<id>["name_en"/"name_tr"].
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector
from mathutils.geometry import interpolate_bezier

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
# MAP_OUT (env, relative to the repo root) picks the map folder, e.g. public/map/besiktas (src/world/mapSelect.ts).
# kit.glb is shared by every map and always written to public/map/kit.glb.
SHARED_DIR = os.path.join(ROOT, "public", "map")
OUT_DIR = os.path.normpath(os.path.join(ROOT, os.environ.get("MAP_OUT", os.path.join("public", "map"))))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

SPEEDS = {"alley": 8.0, "street": 10.0, "avenue": 12.0}
DISTRICTS = ("mahalle", "carsi", "sahil", "sanayi", "meydan")
BLOCKERS = {"wall", "stairs", "bollards", "mural", "quay", "mosque", "teagarden", "market", "pit", "parking", "wedding",
            "van"}
SIGN_KINDS = {"direction", "landmark", "district"}
ARROWS = {"up", "left", "right", "down", "none"}
SHOPS = {"kebab", "lahmacun", "bakery", "grocer", "icecream", "pharmacy", "florist", "electronics", "petshop",
         "stationery"}
KINDS = {"shop", "home", "mechanic", "garage", "dealer"}
SPACING = 2.5
MAX_GRADE = 0.125

errors = []
notes = []


def fail(msg):
    errors.append(msg)


def r3(v):
    return round(v, 3) + 0.0  # no -0.0


def game(p):
    return [r3(p[0]), r3(p[2]), r3(-p[1])]


def numbered(prefix):
    objs = {}
    for o in bpy.data.objects:
        m = re.fullmatch(prefix + r"_(\d+)", o.name)
        if m:
            objs[int(m.group(1))] = o
    ids = sorted(objs)
    if ids != list(range(len(ids))):
        fail(f"{prefix}_ ids are not contiguous from 0: {ids[:5]}...")
    return [objs[i] for i in ids]


def prop(o, key, default=None):
    if key not in o:
        if default is None:
            fail(f"{o.name}: missing custom prop '{key}'")
        return default
    return o[key]


# ---------- read ----------
sc = bpy.context.scene
sidewalk = float(sc.get("sidewalk", 2.5))
curb_h = float(sc.get("curbH", 0.15))
trap_count = int(sc.get("trapCount", 0))

N_objs = numbered("N")
nodes = [tuple(o.matrix_world.translation) for o in N_objs]
radius = [float(prop(o, "radius", 8.0)) for o in N_objs]


def spline_points(o):
    mw = o.matrix_world
    pts = []
    for sp in o.data.splines:
        if sp.type == "BEZIER":
            bp = sp.bezier_points
            for i in range(len(bp) - 1):
                seg = interpolate_bezier(bp[i].co, bp[i].handle_right, bp[i + 1].handle_left, bp[i + 1].co, 24)
                pts.extend(seg if not pts else seg[1:])
        else:
            pts.extend(Vector(p.co[:3]) for p in sp.points)
    return [tuple(mw @ Vector(p)) for p in pts]


def arclen(pts):
    cum = [0.0]
    for p, q in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    return cum


def at(pts, cum, s):
    for i in range(len(pts) - 1):
        if cum[i + 1] >= s or i == len(pts) - 2:
            seg = cum[i + 1] - cum[i]
            f = min(max((s - cum[i]) / seg, 0.0), 1.0) if seg > 0 else 0.0
            return tuple(pts[i][k] + (pts[i + 1][k] - pts[i][k]) * f for k in range(3))
    return pts[-1]


E_objs = numbered("E")
edges = []  # dicts in Blender coords + the game record
for i, o in enumerate(E_objs):
    a, b = int(prop(o, "a", -1)), int(prop(o, "b", -1))
    raw = spline_points(o) if o.type == "CURVE" else []
    if not (0 <= a < len(nodes) and 0 <= b < len(nodes)) or a == b or len(raw) < 2:
        fail(f"E_{i}: bad a/b ({a}, {b}) or no curve points")
        edges.append(None)
        continue
    A, B = nodes[a], nodes[b]

    def near(p, q, tol_xy=1.0, tol_z=0.3):
        return math.hypot(p[0] - q[0], p[1] - q[1]) <= tol_xy and abs(p[2] - q[2]) <= tol_z

    if not (near(raw[0], A) and near(raw[-1], B)):
        rev = near(raw[0], B) and near(raw[-1], A)
        fail(f"E_{i}: a/b ({a}->{b}) don't match its end points" + (" (curve is reversed)" if rev else ""))
    raw[0], raw[-1] = A, B
    cum = arclen(raw)
    L = cum[-1]
    chord = Vector(B[:2]) - Vector(A[:2])
    straight = all(abs((Vector(p[:2]) - Vector(A[:2])).cross(chord.normalized())) < 0.05 for p in raw)
    flat = all(abs(p[2] - A[2]) < 0.01 for p in raw) and abs(B[2] - A[2]) < 0.01
    if straight and flat:
        pts = [A, B]
    else:
        n = max(1, math.ceil(L / SPACING))
        pts = [A] + [at(raw, cum, L * k / n) for k in range(1, n)] + [B]
    speed = str(prop(o, "speed", "street"))
    district = str(prop(o, "district", "meydan"))
    width = float(prop(o, "width", SPEEDS.get(speed, 10.0)))
    lanes = int(prop(o, "lanes", 2))
    rec = {"a": a, "b": b, "pts": [game(p) for p in pts], "width": width, "lanes": lanes,
           "oneWay": bool(prop(o, "oneWay", 0)), "speed": speed, "district": district}
    if bool(o.get("ramp", 0)):
        rec["ramp"] = True
    if speed not in SPEEDS:
        fail(f"E_{i}: bad speed '{speed}'")
    elif abs(SPEEDS[speed] - width) > 0.01:
        notes.append(f"E_{i}: width {width} differs from its speed class {speed}")
    if district not in DISTRICTS:
        fail(f"E_{i}: bad district '{district}'")
    if lanes not in (1, 2):
        fail(f"E_{i}: lanes must be 1 or 2")
    if o.get("name"):
        rec["name"] = str(o["name"])
        if o.get("mahalle"):
            rec["mahalle"] = str(o["mahalle"])
    # width rule (S3b): one-way >= 8 m, two-way >= 10 m, avenue >= 13 m; the layout's per-street minimum on top
    # (shore road 16 m, Barbaros 2 x 9 m + median) comes in as minWidth
    need = 8.0 if rec["oneWay"] else 10.0
    if speed == "avenue":
        need = max(need, 13.0)
    need = max(need, float(o.get("minWidth", 0.0)))
    if width + 1e-6 < need:
        fail(f"E_{i} ({o.get('label', '')} {o.get('name', '')}): width {width} m below the rule ({need} m)")
    edges.append({"pts": pts, "L": arclen(pts)[-1], "rec": rec, "label": o.get("label", "")})

# per-street width audit (name, width, lanes, oneWay, edges)
audit = {}
for e in edges:
    if e:
        r = e["rec"]
        k = (r.get("name") or "(unnamed)", r["width"], r["lanes"], r["oneWay"])
        audit[k] = audit.get(k, 0) + 1
print(f"WIDTH AUDIT  {'street':34s} {'width':>6s} {'lanes':>5s} {'oneWay':>6s} {'edges':>5s}")
for (n_, w_, l_, ow_), k_ in sorted(audit.items()):
    print(f"WIDTH AUDIT  {n_[:34]:34s} {w_:6.1f} {l_:5d} {str(ow_):>6s} {k_:5d}")

P_objs = numbered("P")
T_objs = numbered("T")
places = []
for i, o in enumerate(P_objs):
    shop = str(prop(o, "shop", "")) or None
    places.append({"edge": int(prop(o, "edge", -1)), "t": round(float(prop(o, "t", 0.5)), 4),
                   "side": int(prop(o, "side", 1)), "kind": str(prop(o, "kind", "home")), "shop": shop,
                   "name": {"en": str(prop(o, "name_en", "")), "tr": str(prop(o, "name_tr", ""))}})
# storefront anchors (dress_city.py): ground-front-left of the place's frontage, along / outward unit vectors,
# frontage length, kind (shop | shed | home) and the door centre along it -> signs.ts name boards
fronts = json.loads(sc.get("storefronts", "{}"))
for k, f in fronts.items():
    ux, uy = f["u"]
    places[int(k)]["front"] = {"o": game(f["o"]), "u": [r3(ux), 0.0, r3(-uy)], "n": [r3(uy), 0.0, r3(ux)],
                               "w": f["w"], "kind": f["kind"], "door": f["door"]}
    if f.get("side"):
        places[int(k)]["front"]["side"] = f["side"]
traps = []
for i, o in enumerate(T_objs):
    kinds = [k.strip() for k in str(prop(o, "kinds", "")).split(",")]
    rec = {"edge": int(prop(o, "edge", -1)), "t": round(float(prop(o, "t", 0.5)), 4), "kinds": kinds}
    if int(o.get("ftue", 0)):
        rec["ftue"] = True
    traps.append(rec)


# authored signs S_<n> (mapData.ts MapSign): location = foot / gantry centre, local +Y = the way the face looks
signs = []
for o in numbered("S"):
    p = o.matrix_world.translation
    d = o.matrix_world.to_3x3() @ Vector((0, 1, 0))
    kind = str(prop(o, "kind", "direction"))
    rec = {"kind": kind, "x": r3(p[0]), "y": r3(p[2]), "z": r3(-p[1]), "heading": round(math.atan2(d[0], -d[1]), 4),
           "lines": [q for q in str(prop(o, "lines", "")).split("|") if q], "mount": str(o.get("mount", "post"))}
    if kind not in SIGN_KINDS:
        fail(f"{o.name}: bad sign kind {kind}")
    if not rec["lines"]:
        fail(f"{o.name}: sign without lines")
    if o.get("arrows"):
        rec["arrows"] = str(o["arrows"]).split("|")
        if kind != "direction" or len(rec["arrows"]) != len(rec["lines"]) or not set(rec["arrows"]) <= ARROWS:
            fail(f"{o.name}: arrows must match the lines of a direction sign")
    if rec["mount"] == "gantry":
        rec["span"] = round(float(prop(o, "span", 12.0)), 2)
    elif rec["mount"] != "post":
        fail(f"{o.name}: bad mount {rec['mount']}")
    signs.append(rec)
# signature spots LM_<id> with name_en / name_tr / r (landmarks_<map>.py); blockout LM_ anchors carry no names
landmarks = []
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if o.name.startswith("LM_") and o.type == "EMPTY" and "name_en" in o:
        p = o.matrix_world.translation
        landmarks.append({"id": o.name[3:], "name": {"en": str(o["name_en"]), "tr": str(o.get("name_tr", o["name_en"]))},
                          "x": r3(p[0]), "z": r3(-p[1]), "r": round(float(o.get("r", 20.0)), 2)})


def spawn_of(name):
    o = bpy.data.objects.get(name)
    if not o:
        fail(f"missing empty {name}")
        return None, None
    p = o.matrix_world.translation
    d = o.matrix_world.to_3x3() @ Vector((0, 1, 0))
    return {"x": r3(p[0]), "z": r3(-p[1]), "heading": round(math.atan2(d[0], -d[1]), 4)}, o


spawn, _ = spawn_of("SPAWN")
ftue_spawn, fo = spawn_of("FTUE_SPAWN")
ftue = None
if fo:
    ftue = {"spawn": ftue_spawn, "pickup": int(prop(fo, "pickup", -1)), "dropoff": int(prop(fo, "dropoff", -1)),
            "lieNode": int(prop(fo, "lieNode", -1)), "lieExit": int(prop(fo, "lieExit", -1))}


def outline(o):
    me = o.data
    poly = max(me.polygons, key=lambda p: p.area) if me.polygons else None
    if not poly:
        fail(f"{o.name}: no polygon")
        return []
    return [tuple(o.matrix_world @ me.vertices[v].co) for v in poly.vertices]


districts, water = [], []
for d in DISTRICTS:
    o = bpy.data.objects.get(f"D_{d}")
    if not o:
        fail(f"missing district outline D_{d}")
        continue
    districts.append({"id": d, "name": {"en": str(prop(o, "name_en", d)), "tr": str(prop(o, "name_tr", d))},
                      "poly": [[r3(p[0]), r3(-p[1])] for p in outline(o)]})
areas = []
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    m = re.fullmatch(r"D_(\w+?)_(\d+)", o.name)   # extra outlines of a district id (a second İstanbul district)
    if m and m.group(1) in DISTRICTS:
        districts.append({"id": m.group(1), "name": {"en": str(prop(o, "name_en", m.group(1))),
                                                     "tr": str(prop(o, "name_tr", m.group(1)))},
                          "poly": [[r3(p[0]), r3(-p[1])] for p in outline(o)]})
    m = re.fullmatch(r"A_([a-z]+)", o.name)
    if m and o.type == "MESH":
        areas.append({"id": m.group(1), "name": {"en": str(prop(o, "name_en", m.group(1))),
                                                 "tr": str(prop(o, "name_tr", m.group(1)))},
                      "poly": [[r3(p[0]), r3(-p[1])] for p in outline(o)]})
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if re.fullmatch(r"W_\d+", o.name):
        pts = outline(o)
        water.append({"y": r3(sum(p[2] for p in pts) / len(pts)), "poly": [[r3(p[0]), r3(-p[1])] for p in pts]})

# ---------- validate ----------
E = [e for e in edges if e]
nN = len(nodes)
inc = [[] for _ in range(nN)]
pair_seen = {}
for i, e in enumerate(edges):
    if not e:
        continue
    a, b = e["rec"]["a"], e["rec"]["b"]
    key = (min(a, b), max(a, b))
    if key in pair_seen:
        fail(f"E_{i} and E_{pair_seen[key]} join the same node pair {key}")
    pair_seen[key] = i
    inc[a].append(i)
    inc[b].append(i)


def other(i, n):
    r = edges[i]["rec"]
    return r["b"] if r["a"] == n else r["a"]


def layout_ok(fake):
    # Same rule as world/traps.ts: every node keeps >= 2 true streets and all nodes stay connected.
    for n in range(nN):
        if sum(1 for i in inc[n] if i not in fake) < 2:
            return False
    seen, stack = {0}, [0]
    while stack:
        n = stack.pop()
        for i in inc[n]:
            if i in fake:
                continue
            o = other(i, n)
            if o not in seen:
                seen.add(o)
                stack.append(o)
    return len(seen) == nN


def strongly_connected(fake):
    def reach(rev):
        seen, stack = {0}, [0]
        while stack:
            n = stack.pop()
            for i in inc[n]:
                if i in fake:
                    continue
                r = edges[i]["rec"]
                if r["oneWay"]:
                    src, dst = (r["b"], r["a"]) if rev else (r["a"], r["b"])
                    if n != src:
                        continue
                    o = dst
                else:
                    o = other(i, n)
                if o not in seen:
                    seen.add(o)
                    stack.append(o)
        return len(seen) == nN
    return reach(False) and reach(True)


if not errors:
    if not layout_ok(set()):
        fail("graph: some node has < 2 streets or the graph is not connected")
    if not strongly_connected(set()):
        fail("graph: not strongly connected with one-way streets")

    # Planarity: polylines may only meet at their shared nodes.
    def segs(i):
        p = edges[i]["pts"]
        return [(p[k], p[k + 1]) for k in range(len(p) - 1)]

    def bbox(i):
        p = edges[i]["pts"]
        return (min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p))

    def inter(p, q, r, s):
        d1 = (q[0] - p[0], q[1] - p[1])
        d2 = (s[0] - r[0], s[1] - r[1])
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            return False
        w = (r[0] - p[0], r[1] - p[1])
        t = (w[0] * d2[1] - w[1] * d2[0]) / den
        u = (w[0] * d1[1] - w[1] * d1[0]) / den
        return 0 < t < 1 and 0 < u < 1

    boxes = [bbox(i) for i in range(len(edges))]
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            bi, bj = boxes[i], boxes[j]
            if bi[2] < bj[0] or bj[2] < bi[0] or bi[3] < bj[1] or bj[3] < bi[1]:
                continue
            ri, rj = edges[i]["rec"], edges[j]["rec"]
            shared = {ri["a"], ri["b"]} & {rj["a"], rj["b"]}
            hit = False
            for p, q in segs(i):
                for r, s in segs(j):
                    if shared and any(math.dist(x[:2], nodes[n][:2]) < 0.01 for x in (p, q, r, s) for n in shared):
                        continue
                    if inter(p, q, r, s):
                        hit = True
                        break
                if hit:
                    break
            if hit:
                fail(f"E_{i} ({edges[i]['label']}) crosses E_{j} ({edges[j]['label']})")

    # Grades and flat junctions.
    for i, e in enumerate(edges):
        p = e["pts"]
        g = max(abs(q[2] - s[2]) / max(math.hypot(q[0] - s[0], q[1] - s[1]), 1e-6) for s, q in zip(p, p[1:]))
        if g > MAX_GRADE:
            fail(f"E_{i} ({e['label']}): grade {g * 100:.1f}% > {MAX_GRADE * 100:.1f}%")
        for n in (e["rec"]["a"], e["rec"]["b"]):
            for q in p:
                if math.dist(q[:2], nodes[n][:2]) < radius[n] * 0.9 and abs(q[2] - nodes[n][2]) > 0.05:
                    fail(f"E_{i} ({e['label']}): not flat inside junction N_{n}")
                    break

    def edge_of_point(x, z):
        bx, by = x, -z
        best, bd = None, 1e9
        for i, e in enumerate(edges):
            for s, q in zip(e["pts"], e["pts"][1:]):
                d = Vector((q[0] - s[0], q[1] - s[1]))
                L2 = d.length_squared
                t = 0 if L2 == 0 else max(0, min(1, ((bx - s[0]) * d.x + (by - s[1]) * d.y) / L2))
                dd = math.hypot(bx - (s[0] + d.x * t), by - (s[1] + d.y * t))
                if dd < bd:
                    best, bd = i, dd
        return best, bd

    spawn_edge = ftue_edge = None
    if spawn:
        spawn_edge, d = edge_of_point(spawn["x"], spawn["z"])
        if d > edges[spawn_edge]["rec"]["width"] / 2:
            fail("SPAWN is not on a street")
    if ftue_spawn:
        ftue_edge, d = edge_of_point(ftue_spawn["x"], ftue_spawn["z"])
        if d > edges[ftue_edge]["rec"]["width"] / 2:
            fail("FTUE_SPAWN is not on a street")

    cand = {}
    for k, t in enumerate(traps):
        i = t["edge"]
        if not 0 <= i < len(edges):
            fail(f"T_{k}: bad edge {i}")
            continue
        if i in cand:
            fail(f"T_{k}: edge E_{i} already has trap T_{cand[i]}")
        cand[i] = k
        if len(t["kinds"]) != 2 or not set(t["kinds"]) <= BLOCKERS or t["kinds"][0] == t["kinds"][1]:
            fail(f"T_{k}: kinds must be two different BlockerKinds, got {t['kinds']}")
        if not 0.15 <= t["t"] <= 0.85:
            fail(f"T_{k}: t {t['t']} too close to a junction")
        if edges[i]["rec"].get("ramp"):
            fail(f"T_{k}: on the ramp street E_{i}")
        if i == ftue_edge:
            fail(f"T_{k}: on the FTUE spawn street E_{i}")
        if i == spawn_edge:
            fail(f"T_{k}: on the shift spawn street E_{i}")
        if not layout_ok({i}):
            fail(f"T_{k} ({edges[i]['label']}): can never be fake (it would cut a node off or make a dead end)")
    ftue_fake = {t["edge"] for t in traps if t.get("ftue")}
    if not layout_ok(ftue_fake):
        fail("FTUE layout: the ftue candidates together cut the graph or leave a dead end")
    if not strongly_connected(ftue_fake):
        notes.append("FTUE layout is not strongly connected over one-way streets")

    # The shift picker (world/traps.ts pick()) over many seeds: how many fakes does a layout get?
    def mulberry32(seed):
        st = [seed & 0xFFFFFFFF]

        def imul(a, b):
            return (a * b) & 0xFFFFFFFF

        def rnd():
            st[0] = (st[0] + 0x6D2B79F5) & 0xFFFFFFFF
            s = st[0]
            t = imul(s ^ (s >> 15), 1 | s)
            t = ((t + imul(t ^ (t >> 7), 61 | t)) & 0xFFFFFFFF) ^ t
            return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296
        return rnd

    counts = []
    for seed in range(1, 401):
        rnd = mulberry32(seed)
        order = list(range(len(traps)))
        for i in range(len(order) - 1, 0, -1):
            j = int(rnd() * (i + 1))
            order[i], order[j] = order[j], order[i]
        fake = set()
        for k in order:
            if len(fake) >= trap_count:
                break
            fake.add(traps[k]["edge"])
            if layout_ok(fake):
                rnd()
            else:
                fake.discard(traps[k]["edge"])
        counts.append(len(fake))
    avg = sum(counts) / len(counts)
    notes.append(f"picker over 400 seeds: fakes min {min(counts)} avg {avg:.1f} max {max(counts)} (trapCount "
                 f"{trap_count}, {len(traps)} candidates, ftue layout {len(ftue_fake)})")
    if avg < trap_count - 0.5:
        fail(f"trapCount {trap_count} is rarely reachable (avg {avg:.1f} fakes per layout)")

    by_side = {}
    for k, p in enumerate(places):
        i = p["edge"]
        if not 0 <= i < len(edges):
            fail(f"P_{k}: bad edge {i}")
            continue
        e = edges[i]
        a, b = e["rec"]["a"], e["rec"]["b"]
        if i in cand:
            fail(f"P_{k} ({p['name']['en']}): on trap candidate E_{i}")
        if e["rec"].get("ramp"):
            fail(f"P_{k}: on the ramp street")
        if i == ftue_edge:
            fail(f"P_{k}: on the FTUE spawn street")
        if 0.40 <= p["t"] <= 0.46:
            fail(f"P_{k}: t {p['t']} in 0.40..0.46 (mid-segment pole)")
        if p["t"] * e["L"] < radius[a] + 4 or (1 - p["t"]) * e["L"] < radius[b] + 4:
            fail(f"P_{k}: too close to a junction")
        if p["side"] not in (1, -1):
            fail(f"P_{k}: side must be 1 or -1")
        if p["kind"] not in KINDS:
            fail(f"P_{k}: bad kind {p['kind']}")
        if (p["kind"] == "shop") != (p["shop"] is not None) or (p["shop"] and p["shop"] not in SHOPS):
            fail(f"P_{k}: shop tag {p['shop']} does not fit kind {p['kind']}")
        if not p["name"]["en"] or not p["name"]["tr"]:
            fail(f"P_{k}: missing name")
        for q in by_side.get((i, p["side"]), []):
            if abs(places[q]["t"] - p["t"]) * e["L"] < 20:
                fail(f"P_{k} and P_{q}: < 20 m apart on the same side of E_{i}")
        by_side.setdefault((i, p["side"]), []).append(k)
    for kind in ("garage", "dealer", "mechanic"):
        if not any(p["kind"] == kind and edges[p["edge"]]["rec"]["district"] == "sanayi" for p in places):
            fail(f"no '{kind}' place in sanayi")

    if ftue:
        if not (0 <= ftue["pickup"] < len(places)) or places[ftue["pickup"]]["kind"] != "shop":
            fail("ftue.pickup must be a shop place")
        if not (0 <= ftue["dropoff"] < len(places)) or places[ftue["dropoff"]]["kind"] != "home":
            fail("ftue.dropoff must be a home place")
        le, ln = ftue["lieExit"], ftue["lieNode"]
        if not (0 <= le < len(edges)) or not (0 <= ln < nN):
            fail("ftue lieNode / lieExit out of range")
        else:
            if ln not in (edges[le]["rec"]["a"], edges[le]["rec"]["b"]):
                fail("ftue.lieExit is not incident to lieNode")
            if le not in cand or not traps[cand[le]].get("ftue"):
                fail("ftue.lieExit is not an ftue trap candidate")
            if ftue_edge is not None and ln in (edges[ftue_edge]["rec"]["a"], edges[ftue_edge]["rec"]["b"]):
                notes.append("FTUE spawn street touches lieNode")
    if spawn_edge is not None and ftue and spawn_edge == ftue_edge:
        notes.append("SPAWN and FTUE_SPAWN share a street")
    if not water:
        fail("no water surface W_<n>")

if errors:
    print("EXPORT_FAILED")
    for m in errors:
        print("  ERROR", m)
    raise SystemExit(1)

data = {
    "version": 1,
    "sidewalk": sidewalk,
    "curbH": curb_h,
    "nodes": [{"x": r3(p[0]), "y": r3(p[2]), "z": r3(-p[1]), "radius": round(r, 2)} for p, r in zip(nodes, radius)],
    "edges": [e["rec"] for e in edges],
    "places": places,
    "traps": traps,
    "trapCount": trap_count,
    "spawn": spawn,
    "ftue": ftue,
    "districts": districts,
    "water": water,
}
if areas:
    data["areas"] = areas
if signs:
    data["signs"] = signs
if landmarks:
    data["landmarks"] = landmarks
os.makedirs(OUT_DIR, exist_ok=True)
with open(os.path.join(OUT_DIR, "city.json"), "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


DRESSED = "DRESSING" in bpy.data.collections


def export_glb(coll, path, materials, objs=None, **extra):
    bpy.ops.object.select_all(action="DESELECT")
    objs = objs or [o for o in bpy.data.collections[coll].all_objects if o.type == "MESH"]
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
              export_materials="EXPORT" if materials else "NONE", export_cameras=False, export_lights=False,
              export_texcoords=False, export_normals=materials)
    kw.update(extra)
    bpy.ops.export_scene.gltf(**kw)
    return len(objs)


def export_layout(path):
    # DRESSING: collection-instance empties of the linked kit -> instances in game coordinates.
    from mathutils import Matrix
    C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))  # (x, y, z) -> (x, z, -y)
    Ci = C.inverted()
    from mathutils import Vector
    mods, index, inst, by_name, lod_chk = [], {}, [], {}, {}
    objs = list(bpy.data.collections["DRESSING"].objects)
    for extra in ("DRESSING_MID", "DRESSING_LOD"):   # excluded from renders, still in the game layout
        if extra in bpy.data.collections:
            objs += list(bpy.data.collections[extra].objects)
    for o in sorted(objs, key=lambda o: o.name):
        if o.instance_type != "COLLECTION" or not o.instance_collection:
            continue
        name = o.instance_collection.name
        if name not in index:
            index[name] = len(mods)
            mods.append(name)
        # from the object's own channels: matrix_world is stale for empties in an excluded collection
        # (DRESSING_LOD); the dressing empties have no parents
        mw = Matrix.LocRotScale(o.location, o.rotation_euler, o.scale)
        if name.startswith("K_lod_"):
            W = int(re.match(r"K_lod_w(\d+)_", name).group(1))
            lod_chk[o.name] = (mw.translation.copy(), mw @ Vector((W / 2, 5.0, 0.0)))
        loc, rot, scl = (C @ mw @ Ci).decompose()
        rec = {"m": index[name], "p": [r3(v) for v in loc], "r": [round(rot.x, 5) + 0.0, round(rot.y, 5) + 0.0,
                                                                 round(rot.z, 5) + 0.0, round(rot.w, 5) + 0.0]}
        if any(abs(v - 1) > 1e-3 for v in scl):
            rec["s"] = [round(v, 4) for v in scl]
        if "tint" in o:
            rec["tint"] = round(float(o["tint"]), 3)
        if "d" in o:
            rec["d"] = str(o["d"])
        if "b" in o:
            rec["b"] = int(o["b"])
        if "k" in o:   # stays in the mid LOD tier (cityMap.ts)
            rec["k"] = 1
        by_name[o.name] = len(inst)
        inst.append(rec)
    out = {"version": 1, "modules": mods, "instances": inst}
    bad = [n for n, (o, _) in lod_chk.items() if o.xy.length < 1.0]
    if "buildings" in bpy.context.scene:
        for b in json.loads(bpy.context.scene["buildings"]):
            if b["lod"] and (lod_chk[b["lod"]][1].xy - Vector(b["c"])).length > 6.0:
                bad.append(b["lod"])
    if bad:
        # the main validation has already run: fail here, before city_layout.json / kit.glb are written
        print("EXPORT_FAILED")
        print(f"  ERROR {len(bad)} K_lod stand-ins at the origin or > 6 m from their building centre, e.g. {bad[:3]}")
        raise SystemExit(1)
    if "buildings" in bpy.context.scene:
        out["buildings"] = [{"lod": by_name[b["lod"]] if b["lod"] else -1, "c": [r3(b["c"][0]), r3(-b["c"][1])]}
                            for b in json.loads(bpy.context.scene["buildings"])]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    return mods, inst


def export_kit(path, names):
    # One node per module at its origin: the linked kit objects are put in a scratch collection and exported.
    tmp = bpy.data.collections.new("_KIT_EXPORT")
    bpy.context.scene.collection.children.link(tmp)
    objs = []
    for n in names:
        src = bpy.data.collections[n].objects[0]
        tmp.objects.link(src)
        objs.append(src)
    bpy.context.view_layer.update()
    export_glb(None, path, True, objs, export_texcoords=True, export_vertex_color="ACTIVE",
               export_image_format="WEBP", export_image_quality=KIT_WEBP_Q, **DRACO)
    bpy.context.scene.collection.children.unlink(tmp)
    bpy.data.collections.remove(tmp)


# Draco keeps the dressed glbs web-sized (per-corner UV + colour otherwise makes them tens of MB); three.js:
# GLTFLoader.setDRACOLoader (decoder in three/examples/jsm/libs/draco). city.glb gets finer position bits
# because one mesh spans the whole map (16 bits over ~3 km of ground = ~5 cm; roads/sidewalks ~1 cm).
KIT_WEBP_Q = 90  # textures as WebP (EXT_texture_webp); see the contract header
DRACO = dict(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
             export_draco_position_quantization=14, export_draco_normal_quantization=10,
             export_draco_texcoord_quantization=12, export_draco_color_quantization=8)

# the tiles use the same settings as the monolithic files
CITY_GLB = dict(export_texcoords=True, export_vertex_color="ACTIVE", export_image_format="NONE",
                **dict(DRACO, export_draco_position_quantization=16))
# collision: same DRACOLoader path as the other two; 18 position bits over the map = ~1 cm
COL_GLB = dict(DRACO, export_draco_position_quantization=18)

if "--no-glb" not in ARGS:
    if DRESSED:
        export_glb("CITY", os.path.join(OUT_DIR, "city.glb"), True, **CITY_GLB)
    else:
        export_glb("CITY", os.path.join(OUT_DIR, "city.glb"), True)
    if DRESSED:
        export_glb("COL", os.path.join(OUT_DIR, "city_col.glb"), False, **COL_GLB)
    else:
        export_glb("COL", os.path.join(OUT_DIR, "city_col.glb"), False)
    if DRESSED:
        mods, inst = export_layout(os.path.join(OUT_DIR, "city_layout.json"))
        # only the modules the layouts reference (incl. the K_lod stand-ins): this map's, plus every other map's
        # city_layout.json under public/map, since they all share one kit.glb
        shared = set(mods)
        for root, _dirs, files in os.walk(SHARED_DIR):
            if "city_layout.json" in files and os.path.normpath(root) != OUT_DIR:
                with open(os.path.join(root, "city_layout.json"), encoding="utf-8") as f:
                    shared |= set(json.load(f)["modules"])  # a module missing from this scene fails loudly below
        export_kit(os.path.join(SHARED_DIR, "kit.glb"), sorted(shared))
        notes.append(f"dressing: {len(inst)} instances of {len(mods)} modules -> city_layout.json, kit.glb")
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from export_tiles import export_tiles
        notes += export_tiles(OUT_DIR, [o.name for o in P_objs],
                              lambda path, objs: export_glb(None, path, True, objs, **CITY_GLB),
                              lambda path, objs: export_glb(None, path, False, objs, **COL_GLB))

# ---------- summary ----------
per = {d: {"edges": 0, "places": 0, "traps": 0, "ftue": 0, "nodes": 0} for d in DISTRICTS}
for e in edges:
    per[e["rec"]["district"]]["edges"] += 1
for p in places:
    per[edges[p["edge"]]["rec"]["district"]]["places"] += 1
for t in traps:
    per[edges[t["edge"]]["rec"]["district"]]["traps"] += 1
    per[edges[t["edge"]]["rec"]["district"]]["ftue"] += 1 if t.get("ftue") else 0
for n in range(nN):
    ds = [edges[i]["rec"]["district"] for i in inc[n]]
    per[max(set(ds), key=ds.count)]["nodes"] += 1
xs = [p[0] for p in nodes]
ys = [p[1] for p in nodes]
print("EXPORT_OK", os.path.join(OUT_DIR, "city.json"))
print(f"  extent {max(xs) - min(xs):.0f} x {max(ys) - min(ys):.0f} m (road centrelines), {nN} nodes, {len(edges)} edges, "
      f"{len(places)} places, {len(traps)} traps, total length {sum(e['L'] for e in edges):.0f} m")
for d, c in per.items():
    print(f"  {d:8s} {c}")
for m in notes:
    print("  NOTE", m)
