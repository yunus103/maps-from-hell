# Rough on-screen triangle / draw-call budget of the map at chase-camera spots, mirroring cityMap.ts culling:
# 64 m chunks; per chunk shown if within NEAR_ALWAYS or in a padded view cone; buildings to fog far + 30 m with
# K_lod stand-ins past lodDistance; details to 160 m, props to 80 m (x detailRange). Main pass only (shadow pass
# re-draws the kit/leaf/kit2 batches over the shadow extent).
#   blender --background assets/raw/map/city/city_dressed.blend --python tools/map/perf_estimate.py
import json
import math
import os
import sys

import bpy

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "map", "review"))
import cameras  # noqa: E402

CHUNK, NEAR, PAD = 64.0, 40.0, 20.0
FOG_FAR = 300.0
# before = round 9 settings; after = perf round (cityMap PROP/DETAIL_RANGE, quality lodDistance / shadowExtent, only
# buildings + tree leaves cast). Shadow pass: casters inside the sun's ortho box (+-extent around the focus 8 m ahead,
# +12 m for tall casters outside it), per-instance culled like BatchedMesh against the shadow camera.
PROFILES = {
    "desktop_before": dict(detail=1.0, lod=100.0, dr=160, pr=80, ext=50, cast_all=True),
    "desktop_after": dict(detail=1.0, lod=75.0, dr=120, pr=60, ext=42, cast_all=False),
    "desktop_mid": dict(detail=1.0, lod=45.0, mid=140.0, dr=120, pr=60, ext=42, cast_all=False),
    "mobile_before": dict(detail=0.55, lod=65.0, dr=160, pr=80, ext=40, cast_all=True),
    "mobile_after": dict(detail=0.55, lod=50.0, dr=120, pr=60, ext=34, cast_all=False),
    "mobile_mid": dict(detail=0.55, lod=35.0, mid=100.0, dr=120, pr=60, ext=34, cast_all=False),
}
HFOV = math.atan(math.tan(math.radians(33)) * 16 / 9)

lay = json.load(open(os.path.join(ROOT, "public", "map", "city_layout.json"), encoding="utf8"))
man = json.load(open(os.path.join(ROOT, "assets", "raw", "map", "kit", "kit_manifest.json"), encoding="utf8"))["modules"]
mods = lay["modules"]
bld = lay.get("buildings", [])
has_lod = [b["lod"] >= 0 for b in bld]
stand = {b["lod"] for b in bld}
BUILD = ("K_facade", "K_ground", "K_corner", "K_roof", "K_shop", "K_cumba", "K_lod", "K_shed", "K_corr")
PROP = ("K_lamp_wall", "K_cat", "K_crate", "K_simit", "K_tea", "K_stool", "K_trash", "K_bucket", "K_bollard", "K_elecbox",
        "K_dish", "K_antenna", "K_drainpipe", "K_pot", "K_freezer", "K_rail", "K_quay_rail", "K_bench", "K_fisherman", "K_tyre",
        "K_pallet", "K_oil", "K_jerrycans", "K_engine", "K_sacks", "K_bait", "K_scooter", "K_chairs", "K_tup", "K_planter",
        "K_bus_stop")


def cat(name, b):
    if b >= 0:
        return "building"
    if name.startswith("K_lamp_wall"):
        return "prop"
    if name.startswith("K_lamp"):
        return "detail"
    if name.startswith(BUILD):
        return "building"
    if name.startswith(PROP):
        return "prop"
    return "detail"


items = []  # (x, z, tris, cat, building index, is stand-in)
for i, it in enumerate(lay["instances"]):
    nm = mods[it["m"]]
    b = it.get("b", -1)
    b = b if b >= 0 and has_lod[b] else -1
    items.append((it["p"][0], it["p"][2], man.get(nm, {}).get("tris", 0), cat(nm, b), b, i in stand, nm.startswith("K_tree"), nm))
MID_KEEP = ("K_roof", "K_cumba", "K_shop", "K_ground", "K_sign", "K_blade", "K_awning", "K_ssign", "K_fascia", "K_lodm", "K_lodu")
has_mid = [False] * len(bld)
for it in items:
    if it[4] >= 0 and it[7].startswith(("K_lodm", "K_lodu")):
        has_mid[it[4]] = True


def tier_mask(b, si, nm):
    """= cityMap.ts: bit 1 near, 2 mid, 4 far."""
    if b < 0:
        return 7
    if si:
        return 4 if has_mid[b] else 6
    if not has_mid[b]:
        return 3
    if nm.startswith(("K_lodm", "K_lodu")):
        return 2
    return 3 if nm.startswith(MID_KEEP) else 1
# bespoke city.glb, per triangle centre (game x, z = -Blender y)
bes = []
dg = bpy.context.evaluated_depsgraph_get()
for o in bpy.data.collections["CITY"].objects:
    if o.type != "MESH":
        continue
    me = o.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    mw = o.matrix_world
    for t in me.loop_triangles:
        c = mw @ t.center
        bes.append((c.x, -c.y))
    o.evaluated_get(dg).to_mesh_clear()


def visible(x, z, cx, cz, dx, dz, rng):
    d = math.hypot(x - cx, z - cz)
    if d > rng:
        return False
    if d < NEAR:
        return True
    a = math.atan2(x - cx, z - cz) - math.atan2(dx, dz)
    a = (a + math.pi) % (2 * math.pi) - math.pi
    return abs(a) < HFOV + math.atan(PAD / max(d, 1))


SPOTS = [("meydan_hub", 1, 30.0, True), ("mahalle", 19, 30.0, True), ("carsi", 57, 14.0, True), ("sahil", 97, 6.0, True),
         ("sanayi", 70, 10.0, True)]
for prof, P in PROFILES.items():
    for name, edge, s, fwd in SPOTS:
        (bx, by, bz), (tx, ty, tz) = cameras.chase(edge, s, fwd)
        cx, cz, dx, dz = bx, -by, tx - bx, -(ty - by)
        n = math.hypot(dx, dz)
        dx, dz = dx / n, dz / n
        fx, fz = cx + dx * 8, cz + dz * 8
        tot = {"building": 0, "detail": 0, "prop": 0, "lod_standins": 0}
        shadow = 0
        for x, z, tr, c, b, si, tree, nm in items:
            ccx, ccz = (math.floor(x / CHUNK) + 0.5) * CHUNK, (math.floor(z / CHUNK) + 0.5) * CHUNK
            rng = {"building": FOG_FAR + 30, "detail": P["dr"] * P["detail"], "prop": P["pr"] * P["detail"]}[c]
            if not visible(ccx, ccz, cx, cz, dx, dz, rng + CHUNK * 0.7):
                continue
            if b >= 0:
                db = math.hypot(bld[b]["c"][0] - cx, bld[b]["c"][1] - cz)
                mid = P.get("mid")
                if mid is None:   # two tiers: full / K_lod stand-in, no mid walls
                    if nm.startswith(("K_lodm", "K_lodu")) or (db > P["lod"]) != si:
                        continue
                else:
                    t = 0 if db <= P["lod"] else (1 if db <= mid else 2)
                    if not tier_mask(b, si, nm) & (1 << t):
                        continue
            if si:
                tot["lod_standins"] += tr
            else:
                tot[c] += tr
            caster = P["cast_all"] or c == "building" or tree
            if caster and abs(x - fx) < P["ext"] + 12 and abs(z - fz) < P["ext"] + 12:
                shadow += tr
        tb = sum(1 for x, z in bes if visible((math.floor(x / CHUNK) + 0.5) * CHUNK, (math.floor(z / CHUNK) + 0.5) * CHUNK,
                                              cx, cz, dx, dz, FOG_FAR + 30 + CHUNK * 0.7))
        tbs = sum(1 for x, z in bes if abs(x - fx) < P["ext"] + 12 and abs(z - fz) < P["ext"] + 12)
        main = sum(tot.values()) + tb
        print(f"PERF {prof:14s} {name:10s} bldg {tot['building']:>8,} lod {tot['lod_standins']:>6,} det {tot['detail']:>7,} "
              f"prop {tot['prop']:>6,} besp {tb:>6,} | main {main:>9,} shadow {shadow + tbs:>9,} both {main + shadow + tbs:>9,}")
