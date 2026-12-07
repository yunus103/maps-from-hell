# Builds the modular Istanbul street kit -> kit.blend (+ textures/ + kit_manifest.json) and the review renders.
# Run headless:
#   "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --factory-startup \
#       --python assets/raw/map/kit/build_kit.py [-- --render] [--only street|lineup]
# Scenes in kit.blend: "Kit" (KIT collection tree: one collection per module, object at the origin),
# "Lineup_buildings", "Lineup_shops", "Lineup_props", "Street" (all built from collection instances).
import bpy, math, sys, os, json, random
import numpy as np

ROOT = r"C:\PROJECTS\maps-from-hell"
KIT = ROOT + r"\assets\raw\map\kit"
TEX = KIT + r"\textures"
REV = ROOT + r"\assets\raw\map\review\kit"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER = "--render" in ARGS
ONLY = ARGS[ARGS.index("--only") + 1] if "--only" in ARGS else None
sys.path.insert(0, KIT)

import kit_lib  # noqa: E402
from kit_lib import G, make_materials, set_glow, to_mesh, WORDS, ICONS  # noqa: E402
import sign_atlas  # noqa: E402
from kit_modules import *  # noqa: E402,F403
from kit_modules2 import *  # noqa: E402,F403
from kit_modules3 import *  # noqa: E402,F403
import kit2_atlas  # noqa: E402

os.makedirs(TEX, exist_ok=True)
os.makedirs(REV, exist_ok=True)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)

kit_lib.build_palette(TEX + r"\kit_palette.png", TEX + r"\kit_palette_emit.png")
sign_atlas.build_signs(TEX + r"\kit_signs.png")
kit2_atlas.build_kit2(TEX + r"\kit2.png", TEX + r"\kit2_emit.png", TEX + r"\_kit2_signs_tmp.png")
os.remove(TEX + r"\_kit2_signs_tmp.png")
make_materials(TEX)

KITSC = bpy.context.scene
KITSC.name = "Kit"
ROOTC = bpy.data.collections.new("KIT")
KITSC.collection.children.link(ROOTC)
CATS = {}
MODULES = {}


def emit(name, g, cat):
    if cat not in CATS:
        c = bpy.data.collections.new("KIT_" + cat)
        ROOTC.children.link(c)
        CATS[cat] = c
    me = to_mesh(g, name)
    ob = bpy.data.objects.new(name, me)
    col = bpy.data.collections.new(name)
    CATS[cat].children.link(col)
    col.objects.link(ob)
    xs, ys, zs = zip(*[v.co[:] for v in me.vertices])
    MODULES[name] = dict(coll=col, cat=cat, tris=g.tris(),
                         bbox=[round(min(xs), 2), round(min(ys), 2), round(min(zs), 2), round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)])


ASCII = str.maketrans({"Ç": "C", "Ğ": "G", "İ": "I", "Ö": "O", "Ş": "S", "Ü": "U", " ": "_"})


def wname(w):
    return w.translate(ASCII).lower()


# ------------------------------------------------------------------ modules
for cname in COLORWAYS:
    for W in (4, 6, 8):
        emit(f"K_ground_w{W}_{cname}", ground(W, cname, name=f"g{W}{cname}"), "ground")
        emit(f"K_ground_w{W}_{cname}_b", ground(W, cname, name=f"g{W}{cname}b", var="b"), "ground")
        for n in (2, 3, 4):
            for var in "abcd":
                nm = f"K_facade_w{W}_f{n}_{cname}_{var}"
                emit(nm, facade(W, n, cname, name=nm, var=var), "facade")
    for W, n in ((6, 3), (8, 4)):
        nm = f"K_corner_w{W}_f{n}_{cname}"
        emit(nm, facade(W, n, cname, corner=True, name=nm), "corner")
        emit(f"K_ground_corner_w{W}_{cname}", ground(W, cname, corner=True, name=f"gc{W}{cname}"), "corner")
for tag, S in SHOPS.items():
    emit(f"K_shop_w{S['w']}_{tag}", shop(tag, name=tag), "shop")
# named storefronts (game places): no stacked second board / generic blade, the game mounts the name signs
for tag in ("kebab", "lahmacun", "bakery", "grocer", "icecream", "pharmacy", "florist", "electronics", "petshop", "stationery"):
    emit(f"K_shop_w{SHOPS[tag]['w']}_{tag}_n", shop(tag, name=tag, named=True), "shop")
for W in (6, 8):
    emit(f"K_shop_w{W}_mechanic", mechanic_shop(W), "shop")
emit("K_roofsign_oto_tamir", roof_sign(), "sanayi_sign")
for W in (4, 6, 8):
    emit(f"K_roof_hip_w{W}", roof_hip(W), "roof")
    emit(f"K_roof_flat_w{W}", roof_flat(W), "roof")
emit("K_cumba_a", cumba(2.8, 0.85, 0.0, 1, 3), "cumba")
emit("K_cumba_b", cumba(3.0, 0.9, 0.38, 1, 3), "cumba")
emit("K_cumba_c", cumba(3.0, 0.9, 0.38, 2, 3), "cumba")
emit("K_cumba_d", cumba(1.9, 0.75, 0.0, 1, 2), "cumba")
emit("K_balcony_w3_a", balcony(3.0, 1.0, 0), "balcony")
emit("K_balcony_w3_b", balcony(3.0, 1.0, 1), "balcony")
emit("K_balcony_w4_c", balcony(4.0, 1.1, 2), "balcony")
for ic in ICONS:
    emit(f"K_sign_{ic}", p_sign(ic), "sign")
for w in WORDS:
    emit(f"K_fascia_{wname(w)}", p_fascia(w), "sign")
    emit(f"K_blade_{wname(w)}", p_blade(w), "sign")
for c in ("red", "green", "blue", "yellow", "orange", "turquoise"):
    emit(f"K_awning_w3_{c}", p_awning(3.0, c), "awning")
    emit(f"K_awning_w5_{c}", p_awning(5.0, c), "awning")
PROPS = {
    "K_ac": p_ac(), "K_dish": p_dish(), "K_meter": p_meter(), "K_elecbox": p_elecbox(), "K_drainpipe_h10": p_drainpipe(10.0),
    "K_pot_a": p_pot("a"), "K_pot_b": p_pot("b"), "K_pot_box": p_pot("box"), "K_ivy": p_ivy(),
    "K_cat_sit": p_cat("sit", "cat"), "K_cat_sit_white": p_cat("sit", "fur_white"), "K_cat_loaf": p_cat("loaf", "black"),
    "K_steps_3": p_steps(), "K_steps_rail": p_steps_rail(), "K_trash": p_trash(), "K_bollard": p_bollard(),
    "K_lamp_street": p_lamp_street(), "K_lamp_wall": p_lamp_wall(), "K_antenna": p_antenna(), "K_water_tank": p_water_tank(),
    "K_tree": p_tree(), "K_tree_park": p_tree("park"), "K_tree_plane": p_tree("plane"), "K_crate_orange": p_crate("orange"), "K_crate_red": p_crate("red"), "K_crate_green": p_crate("green"),
    "K_crate_stand": p_crate_stand(), "K_bucket_flowers": p_bucket(), "K_stool": p_stool(), "K_tea_table": p_tea_table(),
    "K_barber_pole": p_barber_pole(), "K_aframe_tea": p_aframe("tea"), "K_aframe_simit": p_aframe("simit"),
    "K_simit_cart": p_simit_cart(), "K_freezer": p_freezer(), "K_pot_hanging": p_pot_hanging(),
}
g = G()
grille(g, F0, -0.55, 0.55, 0, 1.45, 0.0)
PROPS["K_grille"] = g
for k, v in PROPS.items():
    emit(k, v, "prop")
SPANS = {"K_wire_span_10": p_wire_span(10.0, 3, 0.0, 0), "K_wire_span_10_b": p_wire_span(10.0, 4, 1.2, 1),
         "K_wire_span_14": p_wire_span(14.0, 3, 0.0, 2), "K_wire_wall_8": p_wire_wall(8.0),
         "K_laundry_w3": p_laundry_wall(3.0), "K_laundry_span_10": p_laundry_span(10.0), "K_bunting_10": p_bunting(10.0)}
for k, v in SPANS.items():
    emit(k, v, "span")
for W in (4, 6, 8):
    for var in "abc":
        emit(f"K_dress_floor_w{W}_{var}", p_dress_floor(W, var), "dress")
    for var in "ab":
        emit(f"K_dress_ground_w{W}_{var}", p_dress_ground(W, var), "dress")
        emit(f"K_dress_floor_alt_w{W}_{var}", p_dress_floor(W, var, WXC[W]), "dress")
for k, v in {"K_road_cobble_8x8": p_road("cobble"), "K_road_cobble_warm_8x8": p_road("cobble_warm"),
             "K_road_asphalt_8x8": p_road("asphalt"), "K_sidewalk_4": p_sidewalk(4.0), "K_sidewalk_6": p_sidewalk(6.0),
             "K_sidewalk_8": p_sidewalk(8.0), "K_parapet_6": p_parapet(6.0)}.items():
    emit(k, v, "ground_surface")

# ------------------------------------------------------------------ round 5: sanayi, ground/roof variety, çarşı, sahil, LOD
for W in (6, 8, 10, 12):
    for c in CORR:
        for st in ("open", "half", "closed"):
            nm = f"K_shed_w{W}_{c}_{st}"
            emit(nm, shed(W, c, st, nm), "sanayi")
for c in CORR:
    for L in (4, 8):
        emit(f"K_corr_wall_{c}_l{L}", corr_wall(float(L), c), "sanayi")
    for W in (6, 8, 10, 12):
        emit(f"K_corr_roof_{c}_w{W}", corr_roof_module(W, c), "sanayi")
SSIGN_WORDS = ["OTO TAMİR", "GARAJ", "GALERİ", "LASTİKÇİ", "KAPORTA", "BOYA", "YEDEK PARÇA", "İSKELE", "KAYNAK", "SANAYİ"]
for w in SSIGN_WORDS:
    emit(f"K_ssign_{wname(w)}", ssign(w), "sanayi_sign")
for ic in ("tyre", "wrench", "car"):
    emit(f"K_sicon_{ic}", sicon(ic), "sanayi_sign")
    emit(f"K_sicon_{ic}_hang", sicon(ic, hang=True), "sanayi_sign")
for k, v in {"K_graffiti_a": decal("graffiti_a", 2.6, 1.3), "K_graffiti_b": decal("graffiti_b", 2.6, 1.3),
             "K_poster_0": decal("poster_0", 0.54, 0.72), "K_poster_1": decal("poster_1", 0.54, 0.72),
             "K_poster_2": decal("poster_2", 0.54, 0.72), "K_poster_3": decal("poster_3", 0.54, 0.72),
             "K_posters_wall": p_posters_wall()}.items():
    emit(k, v, "decal")
SANAYI_PROPS = {"K_tyre_stack": p_tyre_stack(5, 1), "K_tyre_stack_low": p_tyre_stack(3, 2), "K_pallet": p_pallet(),
                "K_pallet_stack": p_pallet_stack(), "K_oil_drum": p_oil_drum(), "K_oil_drums": p_oil_drums(),
                "K_engine_block": p_engine_block(), "K_jerrycans": p_jerrycans(), "K_car_lift": p_car_lift(),
                "K_kamyonet_white": p_kamyonet("white"), "K_kamyonet_blue": p_kamyonet("fabric_blue"),
                "K_fence_chain_4": p_fence_chain(4.0), "K_container_blue": p_container("blue"), "K_container_rust": p_container("rust")}
for k, v in SANAYI_PROPS.items():
    emit(k, v, "sanayi_prop")
for cname in COLORWAYS:
    for W in (4, 6, 8):
        for var in "cdef":
            nm = f"K_ground_w{W}_{cname}_{var}"
            emit(nm, ground2(W, cname, var, nm), "ground")
for W in (4, 6, 8):
    emit(f"K_roof_gable_w{W}", roof_gable(W), "roof")
    emit(f"K_roof_gable_front_w{W}", roof_gable(W, front=True, sw="roof_pale", strip="roof"), "roof")
    emit(f"K_roof_hip_w{W}_b", roof_hip(W, "roof_pale", "roof"), "roof")
    emit(f"K_roof_hip_w{W}_c", roof_hip(W, "roof_dark", "wood_dark"), "roof")
    for kind in ("tanks", "dishes", "terrace"):
        emit(f"K_roof_flat_w{W}_{kind}", roof_flat_x(W, kind), "roof")
CARSI = {"K_stall_fruit": p_stall("fruit"), "K_stall_spice": p_stall("spice"), "K_stall_textile": p_stall("textile"),
         "K_sacks": p_sacks(), "K_rail_carpets_4": p_rail("carpets", 4.0), "K_rail_bags_3": p_rail("bags", 3.0),
         "K_rail_lamps_3": p_rail("lamps", 3.0), "K_canopy_fabric_6": p_canopy(6.0, ("red", "awn_white")),
         "K_canopy_fabric_6_b": p_canopy(6.0, ("fabric_blue", "awn_white"))}
for k, v in CARSI.items():
    emit(k, v, "carsi")
SAHIL = {"K_quay_rail_4": p_quay_rail(4.0), "K_quay_rail_end": p_quay_rail(end=True), "K_bench": p_bench(),
         "K_fisherman": p_fisherman(), "K_bait_bucket": p_bait_bucket(), "K_boat_moored": p_boat(),
         "K_sign_iskele": p_sign_iskele(), "K_ticket_booth": p_ticket_booth()}
for k, v in SAHIL.items():
    emit(k, v, "sahil")
CLUTTER = {"K_scooter_box": p_scooter("red", True), "K_bus_stop": p_bus_stop(), "K_bus_shelter": p_bus_shelter(),
           "K_chairs_plastic_a": p_chairs_plastic("a"), "K_chairs_plastic_b": p_chairs_plastic("b"),
           "K_crate_stack": p_crate_stack(), "K_tup_cart": p_tup_cart(), "K_planter": p_planter(),
           "K_parasol_red": p_parasol("red"), "K_parasol_blue": p_parasol("blue"), "K_parasol_green": p_parasol("green_dark"),
           "K_tea_counter": p_tea_counter(), "K_festoon_10": p_festoon(), "K_festoon_pole": p_festoon_pole(),
           "K_pot_teneke_a": p_teneke(0), "K_pot_teneke_b": p_teneke(1), "K_pot_fig": p_fig_barrel(),
           "K_pot_snake": p_snake_plant(), "K_pot_lemon": p_lemon_tree(), "K_playground": p_playground()}
for i, c in enumerate(("blue", "white", "mustard", "green_dark")):
    CLUTTER[f"K_scooter_{c}"] = p_scooter(c, i % 2 == 1)
for k, v in CLUTTER.items():
    emit(k, v, "clutter")
for cname in COLORWAYS:
    for W in (4, 6, 8):
        for n in (2, 3, 4):
            nm = f"K_lod_w{W}_f{n}_{cname}"
            emit(nm, lod_block(W, n, cname, nm), "lod")
            for kind in ("lodu",):   # mid LOD walls over the kept ground floor / shopfront
                nm2 = f"K_{kind}_w{W}_f{n}_{cname}"
                emit(nm2, lod_mid(W, n, cname, nm2, shop=kind == "lodu"), "lod")

# Kit scene stays tidy: modules live in the KIT tree but are excluded from its view layer.
KITSC.view_layers[0].layer_collection.children["KIT"].exclude = True

with open(KIT + r"\kit_manifest.json", "w", encoding="utf8") as f:
    json.dump({"units": "metres, Blender Z-up (glTF: +Y up, facade normal -Y -> +Z)",
               "grid": {"ground_floor": GF, "floor": FH, "depth": D, "widths": [4, 6, 8], "skirt_below_ground": SKIRT},
               "materials": ["M_kit (kit_palette.png + kit_palette_emit.png)", "M_signs (kit_signs.png, also emissive)",
                             "M_shadow (kit_palette.png blob, alpha-blended)", "M_kit2 (kit2.png + kit2_emit.png, alphaTest 0.5)"],
               "vertex_color": "Col (multiply into base colour)",
               "modules": {k: {kk: vv for kk, vv in v.items() if kk != "coll"} for k, v in MODULES.items()}}, f, indent=1)

# ------------------------------------------------------------------ scene helpers
LBL = bpy.data.materials.new("SHOW_label")
LBL.diffuse_color = (0.02, 0.02, 0.02, 1)
try:
    LBL.use_nodes = True
    LBL.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.015, 0.012, 0.01, 1)
    LBL.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
except Exception:
    pass
LFONT = bpy.data.fonts.load(r"C:\Windows\Fonts\arialbd.ttf") if os.path.exists(r"C:\Windows\Fonts\arialbd.ttf") else None

PRESETS = {
    "morning": dict(sun_dir=(-0.45, 0.55, 0.85), sun=2.6, sun_col=0xfff0d6, top=0x5f9cd4, hor=0xe6dcc8,
                    hemi_sky=0xcddff0, hemi_gnd=0x9c8466, hemi=0.55, glow=0.0, lamps=0.0),
    "lineup": dict(sun_dir=(-0.55, -0.75, 0.9), sun=2.6, sun_col=0xfff0d6, top=0x5f9cd4, hor=0xe6dcc8,
                   hemi_sky=0xcddff0, hemi_gnd=0x9c8466, hemi=0.55, glow=0.0, lamps=0.0),
    "evening": dict(sun_dir=(-0.3, 1.0, 0.09), sun=2.2, sun_col=0xffa058, top=0x2a4a86, hor=0xf0a070,
                    hemi_sky=0x8296cc, hemi_gnd=0x4a3a34, hemi=0.42, glow=2.0, lamps=320.0),
}


def lin(h):
    c = kit_lib.srgb2lin(kit_lib.hex3(h))
    return (float(c[0]), float(c[1]), float(c[2]), 1.0)


def make_world(name, P):
    w = bpy.data.worlds.new(name)
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])

    def ramp(a, b, ca, cb):
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs["From Min"].default_value = a
        mr.inputs["From Max"].default_value = b
        nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.inputs[6].default_value = lin(ca)
        mx.inputs[7].default_value = lin(cb)
        nt.links.new(mr.outputs["Result"], mx.inputs[0])
        return mx.outputs[2]
    sky = ramp(0.0, 0.45, P["hor"], P["top"])
    hemi = ramp(-0.4, 0.4, P["hemi_gnd"], P["hemi_sky"])
    b_cam = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(sky, b_cam.inputs["Color"])
    b_light = nt.nodes.new("ShaderNodeBackground")
    b_light.inputs["Strength"].default_value = P["hemi"]
    nt.links.new(hemi, b_light.inputs["Color"])
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(b_light.outputs[0], mix.inputs[1])
    nt.links.new(b_cam.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return w


def new_scene(name, preset, res=(1600, 900)):
    sc = bpy.data.scenes.new(name)
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except Exception:
            pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "None"
    ee = sc.eevee
    for attr, val in (("taa_render_samples", 48), ("use_raytracing", False), ("use_shadows", True),
                      ("shadow_resolution_scale", 1.0), ("use_gtao", True)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    P = PRESETS[preset]
    sc.world = make_world(name + "_world", P)
    ld = bpy.data.lights.new(name + "_sun", "SUN")
    ld.energy = P["sun"]
    ld.color = lin(P["sun_col"])[:3]
    ld.angle = math.radians(1.0)
    sun = bpy.data.objects.new(name + "_sun", ld)
    d = Vector(P["sun_dir"]).normalized()
    sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun)
    sc["preset"] = preset
    return sc


def place(sc, name, loc, rz=0.0, parent=None, scale=(1, 1, 1), rot=None):
    e = bpy.data.objects.new(name + "_i", None)
    e.instance_type = "COLLECTION"
    e.instance_collection = MODULES[name]["coll"]
    e.location = loc
    e.rotation_euler = rot if rot else (0, 0, rz)
    e.scale = scale
    sc.collection.objects.link(e)
    if parent:
        e.parent = parent
    return e


def show_obj(sc, name, g):
    ob = bpy.data.objects.new(name, to_mesh(g, name))
    sc.collection.objects.link(ob)
    return ob


def label(sc, s, loc, size=0.5, rot=(math.radians(90), 0, 0)):
    cu = bpy.data.curves.new("lbl", "FONT")
    cu.body = s
    cu.size = size
    cu.align_x = "CENTER"
    if LFONT:
        cu.font = LFONT
    cu.materials.append(LBL)
    ob = bpy.data.objects.new("lbl_" + s, cu)
    ob.location = loc
    ob.rotation_euler = rot
    sc.collection.objects.link(ob)


def camera(sc, loc, rot, ortho=None, fov_v=None):
    cd = bpy.data.cameras.new(sc.name + "_cam")
    cd.clip_end = 3000
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho
    else:
        cd.sensor_fit = "VERTICAL"
        cd.angle_y = math.radians(fov_v)
    cam = bpy.data.objects.new(sc.name + "_cam", cd)
    cam.location = loc
    cam.rotation_euler = rot
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def fit_ortho(sc, rot, pts, margin=1.06):
    from mathutils import Euler
    m = Euler(rot).to_matrix()
    right, up, fwd = m.col[0], m.col[1], -m.col[2]
    xs = [Vector(p).dot(right) for p in pts]
    ys = [Vector(p).dot(up) for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    rx, ry = sc.render.resolution_x, sc.render.resolution_y
    scale = (max(w, h * rx / ry) if rx >= ry else max(h, w * ry / rx)) * margin  # ortho_scale spans the larger side
    center = right * cx + up * cy
    camera(sc, tuple(center - fwd * 400), rot, ortho=scale)


def slab(sc, name, x0, x1, y0, y1, z0, z1):
    g = G()
    g.box(x0, x1, y0, y1, z0, z1, "concrete")
    show_obj(sc, name, g)


def wall_panel(sc, name, x0, x1, z0, z1, sw="cream"):
    g = G(glob=False)
    g.box(x0, x1, 0, 0.3, z0, z1, sw)
    show_obj(sc, name, g)


# ------------------------------------------------------------------ lineups
def lineup_buildings(var="a"):
    sc = new_scene("Lineup_buildings_" + var, "lineup", (2000, 2900))
    pts = []
    for r, cname in enumerate(COLORWAYS):
        z = r * 22.0
        x = 0.0
        items = [(W, n, False) for W in (4, 6, 8) for n in (2, 3, 4)] + [(6, 3, True), (8, 4, True)]
        for W, n, corner in items:
            if corner:
                x += 1.5
                place(sc, f"K_ground_corner_w{W}_{cname}", (x, 0, z))
                place(sc, f"K_corner_w{W}_f{n}_{cname}", (x, 0, z))
                label(sc, f"corner w{W} f{n}", (x + W / 2, -2.2, z - 1.3), 0.7)
            else:
                fv = "acd"[hsh(cname, W, n) % 3] if var == "a" else var
                gv = "_b" if hsh("g", cname, W, n) % 2 else ""
                place(sc, f"K_ground_w{W}_{cname}{gv}", (x, 0, z))
                place(sc, f"K_facade_w{W}_f{n}_{cname}_{fv}", (x, 0, z))
                if var == "b":   # lineup b also shows the snap-on dressing modules
                    place(sc, f"K_dress_ground_w{W}_{'ab'[n % 2]}", (x, 0, z))
                    for f in range(n):
                        place(sc, f"K_dress_floor_w{W}_{'abc'[(f + n + W) % 3]}", (x, 0, z + GF + f * FH))
                label(sc, f"w{W} f{n} {fv}{gv}", (x + W / 2, -2.2, z - 1.3), 0.7)
            place(sc, f"K_roof_{'flat' if n == 3 else 'hip'}_w{W}", (x, 0, z + GF + n * FH))
            place(sc, f"K_sidewalk_{W}", (x, 0, z))
            x += W + 2.2
        label(sc, cname, (-4.5, -2.2, z + 5), 1.2)
        slab(sc, f"slab{r}", -9, x, -2.0, D + 1, z - 1.7, z - 0.15)
        pts += [(-9, -2, z - 1.7), (x, -2, z - 1.7), (x, D, z + 19), (-9, D, z + 19)]
    fit_ortho(sc, (math.radians(80), 0, math.radians(-24)), pts, 1.03)
    return sc


def lineup_shops():
    sc = new_scene("Lineup_shops", "lineup", (2400, 1800))
    pts = []
    tags = list(SHOPS)
    for row, chunk in enumerate((tags[:8], tags[8:15])):
        z, x = -row * 9.0, 0.0
        for tag in chunk:
            W = SHOPS[tag]["w"]
            place(sc, f"K_shop_w{W}_{tag}", (x, 0, z))
            place(sc, f"K_sidewalk_{W}", (x, 0, z))
            label(sc, tag, (x + W / 2, -2.4, z - 1.2), 0.6)
            x += W + 1.6
        slab(sc, f"slab_s{row}", -1, x, -2.2, D, z - 1.7, z - 0.15)
        pts += [(-1, -2, z - 1.7), (x, -2, z - 1.7), (x, 0, z + 5), (-1, 0, z + 5)]
    # cumbas + balconies on a test wall, roofs on blocks
    z = 9.5
    wall_panel(sc, "cw", -1, 34, z - 1.2, z + 7.0, "pink")
    x = 1.5
    for nm in ("K_cumba_a", "K_cumba_b", "K_cumba_c", "K_cumba_d", "K_balcony_w3_a", "K_balcony_w3_b", "K_balcony_w4_c"):
        bw = MODULES[nm]["bbox"][3] - MODULES[nm]["bbox"][0]
        x += bw / 2
        place(sc, nm, (x, 0, z + 0.3))
        label(sc, nm[2:], (x, -1.6, z - 1.3), 0.5)
        x += bw / 2 + 1.6
    pts += [(-1, 0, z + 7.2), (34, 0, z + 7.2)]
    zr = 19.5
    x = 0.0
    for nm in ("K_roof_hip_w4", "K_roof_hip_w6", "K_roof_hip_w8", "K_roof_flat_w4", "K_roof_flat_w6", "K_roof_flat_w8"):
        W = int(nm[-1])
        slab(sc, "rb" + nm, x, x + W, 0, D, zr - 1.0, zr)
        place(sc, nm, (x, 0, zr))
        label(sc, nm[2:], (x + W / 2, -1.6, zr - 1.8), 0.5)
        x += W + 2.0
    pts += [(0, 0, zr + 4), (x, 0, zr + 4)]
    fit_ortho(sc, (math.radians(76), 0, math.radians(-22)), pts, 1.04)
    return sc


def lineup_signs():
    sc = new_scene("Lineup_signs", "lineup", (2400, 1350))
    pts = []
    wall_panel(sc, "sw", -0.5, 8 * 2.4, 0, 8.0, "cream")
    for i, ic in enumerate(ICONS):  # boards rotated to face the camera for review
        x, z = 1.0 + (i % 8) * 2.4, 7.4 - (i // 8) * 1.8
        place(sc, f"K_sign_{ic}", (x - 0.6, -0.05, z), rz=math.radians(90))
        label(sc, ic, (x, -1.25, z - 1.2), 0.22)
    for i, w in enumerate(WORDS):
        place(sc, f"K_fascia_{wname(w)}", (2.3 + (i % 4) * 4.6, 0, 0.3 + (i // 4) * 0.75))
    wall_panel(sc, "aw", 19.6, 19.6 + 3 * 3.6, 0, 8.0, "mint")
    for i, c in enumerate(("red", "green", "blue", "yellow", "orange", "turquoise")):
        place(sc, f"K_awning_w3_{c}", (19.9 + (i % 3) * 3.6, 0, 7.2 - (i // 3) * 3.6))
    wall_panel(sc, "bw", 31.0, 31.0 + 8 * 1.0, 0, 8.0, "coral")
    for i, w in enumerate(WORDS):
        place(sc, f"K_blade_{wname(w)}", (31.5 + (i % 8) * 1.0, 0, 4.6 - (i // 8) * 3.9), rz=math.radians(90))
    pts += [(-0.5, 0, 0), (39.4, 0, 0), (39.4, 0, 8.0), (-0.5, 0, 8.0), (-0.5, -1.4, 0)]
    fit_ortho(sc, (math.radians(84), 0, math.radians(-8)), pts, 1.03)
    return sc


def lineup_props():
    sc = new_scene("Lineup_props", "lineup", (2400, 1500))
    pts = []
    wall_items = [("K_ac", 1.3, 1.6), ("K_dish", 1.3, 1.6), ("K_meter", 0.9, 1.6), ("K_lamp_wall", 1.1, 2.4),
                  ("K_pot_box", 1.3, 1.4), ("K_ivy", 1.3, 3.2), ("K_pot_hanging", 0.8, 3.0), ("K_grille", 1.4, 1.0), ("K_barber_pole", 0.9, 1.2),
                  ("K_laundry_w3", 3.4, 3.4), ("K_wire_wall_8", 8.3, 3.8), ("K_drainpipe_h10", 0.9, 0.0)]
    W = sum(w + 0.5 for _, w, _ in wall_items)
    wall_panel(sc, "pw", -0.5, W, 0, 4.4, "turquoise")
    x = 0.0
    for nm, w, z in wall_items:
        px = x if nm in ("K_laundry_w3", "K_wire_wall_8") else x + w / 2
        place(sc, nm, (px, 0, z), scale=(1, 1, 0.42) if nm == "K_drainpipe_h10" else (1, 1, 1))
        label(sc, nm[2:], (x + w / 2, -0.3, 0.02), 0.2, rot=(0, 0, 0))
        x += w + 0.5
    rows = [["K_simit_cart", "K_lamp_street", "K_tree", "K_tree_park", "K_tree_plane", "K_tea_table", "K_stool", "K_crate_stand", "K_crate_orange",
             "K_crate_red", "K_crate_green", "K_bucket_flowers", "K_aframe_tea", "K_aframe_simit"],
            ["K_elecbox", "K_trash", "K_bollard", "K_pot_a", "K_pot_b", "K_cat_sit", "K_cat_sit_white", "K_cat_loaf",
             "K_steps_3", "K_steps_rail", "K_antenna", "K_water_tank", "K_freezer"]]
    for r, items in enumerate(rows):
        gy = -2.6 - r * 3.2
        x = 0.0
        for nm in items:
            bb = MODULES[nm]["bbox"]
            w = max(bb[3] - bb[0], 0.7)
            place(sc, nm, (x - bb[0], gy - bb[4], 0))
            label(sc, nm[2:], (x + w / 2, gy - (bb[4] - bb[1]) - 0.55, 0.02), 0.22, rot=(0, 0, 0))
            x += w + 0.9
        W = max(W, x)
    slab(sc, "gslab", -0.5, W, -9.2, 0, -0.3, 0)
    pts += [(-0.5, -9.2, 0), (W, -9.2, 0), (W, 0, 4.4), (-0.5, 0, 4.4)]
    fit_ortho(sc, (math.radians(62), 0, math.radians(-12)), pts, 1.03)
    return sc


def lineup_spans_ground():
    sc = new_scene("Lineup_spans_ground", "lineup", (2400, 1350))
    pts = []
    x = 0.0
    for nm, L in (("K_wire_span_10", 10), ("K_wire_span_10_b", 10), ("K_wire_span_14", 14), ("K_laundry_span_10", 10), ("K_bunting_10", 10)):
        for px in (x, x + L):
            g = G()
            g.cyl(px, 0, 0, 7.6, 0.09, 6, "wood_mid")
            show_obj(sc, "pole", g)
        place(sc, nm, (x, 0, 6.8))
        label(sc, nm[2:], (x + L / 2, -0.5, 0.02), 0.45, rot=(0, 0, 0))
        x += L + 1.5
    pts += [(-0.5, 0, 0), (x, 0, 8.6)]
    ry = -10.0
    xs = 0.0
    for nm in ("K_road_cobble_8x8", "K_road_cobble_warm_8x8", "K_road_asphalt_8x8"):
        place(sc, nm, (xs, ry, 0.02))
        label(sc, nm[2:], (xs + 4, ry - 0.8, 0.03), 0.45, rot=(0, 0, 0))
        xs += 9
    place(sc, "K_sidewalk_8", (xs, ry + 4, 0.17))
    place(sc, "K_parapet_6", (xs + 10, ry + 4, 0.17))
    label(sc, "parapet_6", (xs + 13, ry + 1.5, 0.03), 0.45, rot=(0, 0, 0))
    xs += 8
    label(sc, "sidewalk_8 (+ curb)", (xs + 4, ry + 1.5, 0.03), 0.45, rot=(0, 0, 0))
    slab(sc, "rslab", -1, max(x, xs + 9), ry - 1.5, 1.0, -0.3, 0.0)
    pts += [(-1, ry - 1.5, 0), (max(x, xs + 9), ry - 1.5, 0)]
    fit_ortho(sc, (math.radians(60), 0, math.radians(-10)), pts, 1.03)
    return sc


# ------------------------------------------------------------------ street (style-bible composition)
# A hill street dropping ~8-10 % toward the sea with a right-hand bend. Lots are level terraces along the
# path (sidewalk segments + steps between them); building heights step down the hill; past the bend the left
# side opens onto a parapet lookout over a cascade of low pastel houses and the water.
S1, S2, PSI = 26.0, 58.0, math.radians(35)


def _path():
    ss = np.arange(0.0, 160.0, 0.5)
    psi = PSI * np.clip((ss - S1) / (S2 - S1), 0, 1) ** 2 * (3 - 2 * np.clip((ss - S1) / (S2 - S1), 0, 1))
    xs = np.concatenate([[0.0], np.cumsum(np.sin(psi[:-1]) * 0.5)])
    ys = np.concatenate([[0.0], np.cumsum(np.cos(psi[:-1]) * 0.5)])
    return ss, xs, ys, psi


_SS, _PX, _PY, _PSI = _path()


def psi_at(s):
    return float(np.interp(s, _SS, _PSI)) if s > 0 else 0.0


def C(s):
    if s <= 0:
        return Vector((0.0, s, 0.0))
    return Vector((float(np.interp(s, _SS, _PX)), float(np.interp(s, _SS, _PY)), 0.0))


def R(s):  # right-hand normal of the path
    p = psi_at(s)
    return Vector((math.cos(p), -math.sin(p), 0.0))


def zs_(s):  # road height: flat crest behind the camera, easing into an 11.5 % descent
    if s <= 0:
        return 0.0
    if s < 10:
        return -0.115 * s * s / 20
    return -0.575 - 0.115 * (s - 10)


def P3(s, t, dz=0.0):
    v = C(s) + R(s) * t
    v.z = zs_(s) + dz
    return v


def road_mesh(s0=-16.0, s1=126.0):
    g = G()
    from kit_lib import tile_uv
    ts = [-4.0 + 0.5 * i for i in range(17)]
    s = s0
    while s < s1 - 1e-6:
        for j in range(len(ts) - 1):
            ta, tb = ts[j], ts[j + 1]
            bs, bt = int((s - s0) // 4), int((ta + 4) // 4)
            fl_u, fl_v = hsh(bs, bt) % 2, hsh(bs, bt, 1) % 2
            corners = [(s, ta), (s, tb), (s + 1, tb), (s + 1, ta)]
            pts, uvs, cols = [], [], []
            for cs, ct in corners:
                fu = ((ct + 4) - 4 * bt) / 4
                fv = ((cs - s0) - 4 * bs) / 4
                uvs.append(tile_uv("cobble", 1 - fu if fl_u else fu, 1 - fv if fl_v else fv))
                p = P3(cs, ct)
                pts.append(tuple(p))
                track = 0.17 * math.exp(-((abs(ct) - 1.0) / 0.45) ** 2)
                gutter = 0.82 if abs(ct) > 3.2 else 1.0
                mott = 1 + 0.06 * math.sin(cs * 0.31 + ct * 0.7) * math.cos(cs * 0.13 - ct * 0.4)
                k = (1 + track) * gutter * mott
                cols.append((k * 1.02, k, k * 0.96, 1.0))
            g._push(pts, uvs, cols, 0, False)
        s += 1.0
    return g


def street(preset):
    sc = new_scene("Street_" + preset, preset, (1600, 900))
    rnd = random.Random(7)
    show_obj(sc, "road", road_mesh())
    lamps = []
    levels = {"L": [], "R": []}

    def frame(side, s0, W):
        """Lot frame: origin at the lot's ground-front-left, rotated so the facade faces the street."""
        lvl = zs_(s0) + 0.15                       # level terrace at the uphill end
        if side == "L":
            o = C(s0) - R(s0) * 5.3
            rz = math.pi / 2 - psi_at(s0 + W / 2)
        else:
            o = C(s0 + W) + R(s0 + W) * 5.3
            rz = -math.pi / 2 - psi_at(s0 + W / 2)
        e = bpy.data.objects.new("lot", None)
        e.location = (o.x, o.y, lvl)
        e.rotation_euler = (0, 0, rz)
        sc.collection.objects.link(e)
        levels[side].append((s0, s0 + W, lvl))
        return e, lvl

    def lot(side, s0, W, kind, cname, n, idx, var):
        par, lvl = frame(side, s0, W)
        Pl = lambda nm, loc, rz=0.0, s=(1, 1, 1): place(sc, nm, loc, rz, par, s)
        Pl(f"K_sidewalk_{W}", (0, 0, 0))
        if kind.startswith("shop:"):
            tag = kind[5:]
            Pl(f"K_shop_w{W}_{tag}", (0, 0, 0))
        else:
            Pl(f"K_ground_w{W}_{cname}{'_b' if hsh('gb', side, idx) % 3 == 0 else ''}", (0, 0, 0))
        Pl(f"K_facade_w{W}_f{n}_{cname}_{var}", (0, 0, 0))
        top = GF + n * FH
        flat = rnd.random() < 0.35
        Pl(f"K_roof_{'flat' if flat else 'hip'}_w{W}", (0, 0, top))
        if flat:
            Pl("K_water_tank", (W * 0.35, 3.0, top), rz=0.3)
            Pl("K_antenna", (W * 0.6, 6.0, top))
        else:
            Pl("K_dish", (W * 0.3, 1.2, top + 0.9), rz=rnd.uniform(-0.6, 0.6))
        busy = set()
        slots = [(a, f) for f in range(n) for a in WX[W]]
        near = idx < 4
        if W >= 6 and rnd.random() < 0.55:
            a = rnd.choice(WX[W])
            if n >= 3 and rnd.random() < 0.45:
                Pl("K_cumba_c", (a, 0, GF)); busy |= {(a, 0), (a, 1)}
            else:
                f = rnd.choice([0, 1] if n > 2 else [0])
                Pl(rnd.choice(["K_cumba_a", "K_cumba_b"]), (a, 0, GF + f * FH)); busy.add((a, f))
        elif W == 4 and n >= 3 and rnd.random() < 0.5:
            Pl("K_cumba_d", (2.0, 0, GF + FH)); busy.add((2.0, 1))
        if rnd.random() < 0.45:
            a, f = rnd.choice(slots)
            if (a, f) not in busy:
                Pl(rnd.choice(["K_balcony_w3_a", "K_balcony_w3_b"]), (a, 0, GF + f * FH)); busy.add((a, f))
                Pl("K_dish", (a + 1.1, -0.55, GF + f * FH + 0.9), rz=rnd.uniform(-0.5, 0.5))
        for f in range(n):   # snap-on dressing on every floor not taken by a cumba / balcony
            if not any((a, f) in busy for a in WX[W]) or W == 8:
                Pl(f"K_dress_floor_w{W}_{rnd.choice('abc')}", (0, 0, GF + f * FH))
        if near or rnd.random() < 0.35:
            Pl("K_laundry_w3", (max(0.3, WX[W][0] - 1.4), 0, GF + FH * min(2, n - 1) + 0.25), s=(min(1.0, (W - 0.6) / 3), 1, 1))
        if rnd.random() < 0.6:
            Pl("K_wire_wall_8", (0, 0, GF - 0.15 + rnd.uniform(0, 0.5)), s=(W / 8, 1, 1))
        if rnd.random() < 0.5:
            Pl("K_drainpipe_h10", (0.12, 0, 0), s=(1, 1, top / 10))
        if not kind.startswith("shop:"):
            door = [a for k_, a in GROUND_LAYOUT[W] if k_ == "door"][0]
            Pl(f"K_dress_ground_w{W}_{rnd.choice('ab')}", (0, 0, 0))
            if rnd.random() < 0.55:
                Pl(rnd.choice(["K_cat_sit", "K_cat_sit_white", "K_cat_loaf"]), (door - 0.25, -0.3, 0.15), rz=rnd.uniform(-0.8, 0.8))
            if rnd.random() < 0.15 and not near:
                Pl("K_elecbox", (W - 0.6, -0.35, 0))
        # extra signs on neighbours so clusters overlap across lot lines
        if rnd.random() < 0.55:
            ic = rnd.choice(["tea", "coffee", "fish", "simit", "bread", "doner", "icecream", "apple"])
            Pl(f"K_sign_{ic}", (rnd.choice([0.25, W - 0.25]), 0, rnd.uniform(4.0, 5.4)), rz=0.0)
        if rnd.random() < 0.3:
            Pl(f"K_blade_{wname(rnd.choice(WORDS))}", (rnd.choice([0.2, W - 0.2]), 0, 3.8))
        if rnd.random() < 0.45:
            Pl("K_lamp_wall", (0.4, 0, 3.15))
            lamps.append(("wall", par, (0.4, -0.45, 2.6)))
        return par, lvl

    LEFT = [(8, "shop:lokanta", "coral", 4), (4, "res", "mustard", 4), (6, "shop:bakery", "turquoise", 4),
            (4, "shop:tea", "pink", 3), (6, "res", "cream", 3), (6, "shop:kebab", "mustard", 3), (4, "res", "coral", 2),
            (6, "res", "mint", 2)]
    RIGHT = [(6, "shop:grocer", "mint", 3), (4, "shop:icecream", "coral", 4), (6, "res", "turquoise", 4),
             (4, "shop:stationery", "mustard", 3), (8, "res", "pink", 4), (6, "shop:pharmacy", "cream", 3),
             (4, "shop:bufe", "coral", 3), (6, "res", "mustard", 3), (6, "shop:electronics", "sky", 3),
             (4, "res", "coral", 3), (6, "res", "mint", 2), (4, "shop:petshop", "cream", 2), (6, "res", "turquoise", 2),
             (6, "res", "mustard", 2), (6, "res", "pink", 2), (4, "res", "cream", 2), (6, "res", "coral", 2)]
    for side, lots in (("L", LEFT), ("R", RIGHT)):
        s = -14.0
        prev = None
        for i, (W, kind, c, n) in enumerate(lots):
            par, lvl = lot(side, s, W, kind, c, n, i, "abd"[hsh(side, i) % 3])
            if prev is not None:
                drop = prev - lvl
                if 0.3 < drop < 0.75:   # terrace step between level sidewalk segments
                    if side == "L":
                        place(sc, "K_steps_3", (0.0, -0.95, -0.48 + (drop - 0.48)), math.pi / 2, par)
                    else:
                        place(sc, "K_steps_3", (W, -0.95, -0.48 + (drop - 0.48)), -math.pi / 2, par)
            prev = lvl
            s += W
    # lookout: left side opens after the last lot - level sidewalk terraces + parapet
    s = sum(w for w, *_ in LEFT) - 14.0
    while s < 112:
        par, lvl = frame("L", s, 6)
        place(sc, "K_sidewalk_6", (0, 0, 0), parent=par)
        place(sc, "K_parapet_6", (0, 0, 0), parent=par)
        s += 6
    def level(side, s):
        for a, b, l in levels[side]:
            if a - 1e-6 <= s < b:
                return l
        return zs_(s) + 0.15
    def free(nm, s, t, rz=0.0, dz=0.0, side="R"):
        p = C(s) + R(s) * t
        return place(sc, nm, (p.x, p.y, level(side, s) + dz), rz - psi_at(s))
    free("K_simit_cart", 7.5, 4.25, rz=math.radians(90))
    free("K_cat_sit", 5.6, 4.7, rz=2.4)
    free("K_aframe_tea", 13.0, 4.4, rz=-1.2)
    free("K_tea_table", 17.5, -4.25, side="L")
    free("K_crate_stand", 28.0, 4.35, rz=-math.pi / 2)
    free("K_tree", 49.0, -4.3, side="L")
    free("K_tree", 66.0, -4.4, side="L")
    free("K_bollard", 54.0, -3.9, side="L")
    free("K_bollard", 58.0, -3.9, side="L")
    for s in (2.0, 18.0, 34.0, 50.0, 66.0, 82.0, 98.0):
        free("K_lamp_street", s, 3.85, rz=-math.pi / 2)
        p = C(s) + R(s) * 2.9
        lamps.append(("street", None, (p.x, p.y, level("R", s) + 4.15)))
    # overhead clutter across the street (wires, laundry, bunting) while both sides have walls
    s, k = 1.0, 0
    while s < 46:
        nm = ["K_wire_span_10", "K_wire_span_10_b", "K_laundry_span_10", "K_wire_span_10", "K_wire_span_10_b", "K_bunting_10"][k % 6]
        p = C(s) - R(s) * 5.3
        place(sc, nm, (p.x, p.y, zs_(s) + rnd.uniform(6.5, 9.8)), -psi_at(s), scale=(1.06, 1, 1))
        s += rnd.uniform(3.5, 6.0)
        k += 1
    # hillside below the lookout: terrain, a cascade of small pastel houses, the sea and the far shore
    g = G()
    sea = -16.0
    terr = lambda y: float(np.interp(y, [36, 52, 92], [zs_(30) - 1.4, sea + 3.0, sea + 0.3]))
    for y0, y1 in ((36, 52), (52, 92)):
        g.face([(-140, y0, terr(y0)), (60, y0, terr(y0)), (60, y1, terr(y1)), (-140, y1, terr(y1))], "plant_dark", (0, 0, 1), zr=(sea, 0))
    g.face([(-900, 88, sea), (900, 88, sea), (900, 1600, sea), (-900, 1600, sea)], "sea", (0, 0, 1), zr=(-1, 1))
    s = sum(w for w, *_ in LEFT) - 14.0     # retaining wall under the lookout terrace
    while s < 110:
        a_, b_ = C(s) - R(s) * 5.5, C(s + 2) - R(s + 2) * 5.5
        g.face([(a_.x, a_.y, sea), (b_.x, b_.y, sea), (b_.x, b_.y, zs_(s + 2) - 1.0), (a_.x, a_.y, zs_(s) - 1.0)], "stone",
               tuple(-R(s)), zr=(sea, 0))
        s += 2
    shore = [(-900, 1000, sea)] + [(x, 1000, sea + 22 + 16 * math.sin(x / 140) + 7 * math.sin(x / 47)) for x in range(-900, 901, 50)] + [(900, 1000, sea)]
    g.face(shore, "hill", (0, -1, 0), zr=(sea, sea + 50))
    for x, r_ in ((-90, 18), (30, 12)):
        h = sea + 22 + 16 * math.sin(x / 140) + 7 * math.sin(x / 47)
        g.sphere((x, 980, h + 8), r_, 10, 5, "trim", sz=0.8)
        g.box(x - r_, x + r_, 974, 986, h - 2, h + 8, "trim")
        for dx in (-r_ - 10, r_ + 10):
            g.cyl(x + dx, 980, h - 2, h + 40, 1.6, 6, "trim", r1=1.0)
    show_obj(sc, "backdrop", g)
    cr = random.Random(3)
    for i in range(15):
        y = 52 + (i // 5) * 12 + cr.uniform(-2, 2)
        x = -66 + (i % 5) * 12 + cr.uniform(-3, 3) + (i // 5) * 4
        zb = terr(y) - 0.6
        W = cr.choice([6, 6, 8])
        c = cr.choice(["lilac", "sky", "cream", "mint", "pink", "coral"])
        rz = cr.uniform(-0.25, 0.25)
        place(sc, f"K_ground_w{W}_{c}", (x, y, zb), rz)
        place(sc, f"K_facade_w{W}_f2_{c}_{'ab'[i % 2]}", (x, y, zb), rz)
        place(sc, f"K_roof_hip_w{W}", (x, y, zb + GF + 2 * FH), rz)
    if PRESETS[preset]["lamps"] > 0:
        for kind, par, p in lamps:
            ld = bpy.data.lights.new("lamp", "POINT")
            ld.energy = PRESETS[preset]["lamps"] * (0.45 if kind == "wall" else 1.0)
            ld.color = lin(0xffc27a)[:3]
            ld.shadow_soft_size = 0.15
            ld.use_shadow = False  # game lamp lights are unshadowed point lights
            ob = bpy.data.objects.new("lamp", ld)
            sc.collection.objects.link(ob)
            if par:
                ob.parent = par
            ob.location = p
    cam = C(-10.0)   # crest of the hill, left of centre, looking down into the bend
    camera(sc, (cam.x - 1.3, cam.y, zs_(-10.0) + 2.5), (math.radians(81), 0, math.radians(-7)), fov_v=70)
    return sc



# ------------------------------------------------------------------ round-5 lineups
def flat_row(sc, names, x, y, z=0.0, gap=1.0, lab=0.3, align_front=True):
    for nm in names:
        bb = MODULES[nm]["bbox"]
        place(sc, nm, (x - bb[0], y - (bb[1] if align_front else 0), z))
        label(sc, nm[2:], (x + (bb[3] - bb[0]) / 2, y - 0.6, z + 0.03), lab, rot=(0, 0, 0))
        x += bb[3] - bb[0] + gap
    return x


def lineup_sanayi():
    sc = new_scene("Lineup_sanayi", "lineup", (2400, 1500))
    pts = []
    cols = list(CORR)
    words = SSIGN_WORDS
    i = 0
    for row, widths in enumerate(((6, 8), (10, 12))):
        y, x = row * 22.0, 0.0
        for W in widths:
            for st in ("open", "half", "closed"):
                c = cols[i % 4]
                place(sc, f"K_shed_w{W}_{c}_{st}", (x, y, 0))
                place(sc, f"K_ssign_{wname(words[i % len(words)])}", (x + W / 2, y, 4.25))
                if i % 3 == 1:
                    place(sc, f"K_sicon_{('tyre', 'wrench', 'car')[i % 3]}_hang", (x + 0.15, y, 3.7), rz=math.radians(90))
                label(sc, f"w{W} {c} {st}", (x + W / 2, y - 2.2, 0.03), 0.6, rot=(0, 0, 0))
                i += 1
                x += W + 2.0
        slab(sc, f"ss{row}", -1, x, y - 3.5, y + SD + 1, -0.3, 0)
        pts += [(-1, y - 3.5, 0), (x, y - 3.5, 0), (x, y + SD, 7), (-1, y + SD, 7)]
    fit_ortho(sc, (math.radians(62), 0, math.radians(-16)), pts, 1.03)
    return sc


def lineup_sanayi_props():
    sc = new_scene("Lineup_sanayi_props", "lineup", (2400, 1500))
    pts = []
    x = 0.0
    for c in CORR:
        place(sc, f"K_corr_wall_{c}_l8", (x, 0, 0))
        x += 8.4
    for j, w in enumerate(SSIGN_WORDS):
        place(sc, f"K_ssign_{wname(w)}", (2.0 + (j % 5) * 6.7, 0, 3.1 + (j // 5) * 1.0))
    for j, nm in enumerate(["K_graffiti_a", "K_posters_wall", "K_graffiti_b", "K_poster_0", "K_poster_1", "K_poster_2", "K_poster_3"]):
        place(sc, nm, ([1.6, 6.0, 10.2, 13.8, 14.6, 15.4, 16.2][j], 0, 0.6))
    for j, ic in enumerate(("tyre", "wrench", "car")):
        place(sc, f"K_sicon_{ic}", (19.0 + j * 1.6, 0, 1.4))
        place(sc, f"K_sicon_{ic}_hang", (25.5 + j * 2.2, 0, 2.6), rz=math.radians(90))
    pts += [(0, 0, 5.2), (x, 0, 5.2)]
    xe = flat_row(sc, ["K_tyre_stack", "K_tyre_stack_low", "K_pallet", "K_pallet_stack", "K_oil_drum", "K_oil_drums",
                       "K_engine_block", "K_jerrycans", "K_fence_chain_4"], 0.0, -2.0, gap=1.2)
    xe2 = flat_row(sc, ["K_car_lift", "K_kamyonet_white", "K_kamyonet_blue", "K_container_blue", "K_container_rust"], 0.0, -7.0, gap=1.5)
    W = max(x, xe, xe2)
    slab(sc, "gs", -1, W, -13.5, 0, -0.3, 0)
    pts += [(-1, -13.5, 0), (W, -13.5, 0)]
    fit_ortho(sc, (math.radians(60), 0, math.radians(-12)), pts, 1.03)
    return sc


def lineup_grounds():
    sc = new_scene("Lineup_grounds", "lineup", (2400, 1700))
    pts = []
    cn = list(COLORWAYS)
    for r, var in enumerate("cdef"):
        z, x = r * 6.5, 0.0
        for j, W in enumerate((4, 6, 8, 4, 6, 8)):
            c = cn[(j + r * 3) % 8]
            place(sc, f"K_ground_w{W}_{c}_{var}", (x, 0, z))
            place(sc, f"K_sidewalk_{W}", (x, 0, z))
            label(sc, f"w{W} {c} {var}", (x + W / 2, -2.2, z - 1.2), 0.45)
            x += W + 1.6
        slab(sc, f"sg{r}", -1, x, -2.2, D, z - 1.6, z - 0.15)
        pts += [(-1, -2, z - 1.6), (x, -2, z - 1.6), (x, 0, z + 4.2), (-1, 0, z + 4.2)]
    fit_ortho(sc, (math.radians(84), 0, math.radians(-8)), pts, 1.03)
    return sc


def lineup_roofs():
    sc = new_scene("Lineup_roofs", "lineup", (2400, 1500))
    pts = []
    rows = [[f"K_roof_gable_w{W}" for W in (4, 6, 8)] + [f"K_roof_gable_front_w{W}" for W in (4, 6, 8)],
            [f"K_roof_hip_w{W}" for W in (4, 6, 8)] + [f"K_roof_hip_w{W}_b" for W in (4, 6, 8)] + [f"K_roof_hip_w{W}_c" for W in (4, 6, 8)],
            [f"K_roof_flat_w{W}_{k}" for k in ("tanks", "dishes", "terrace") for W in (4, 6, 8)]]
    for r, names in enumerate(rows):
        y, x = r * 15.0, 0.0
        for nm in names:
            W = int(nm.split("_w")[1][0])
            slab(sc, "rb" + nm, x, x + W, y, y + D, 0, 3.0)
            place(sc, nm, (x, y, 3.0))
            label(sc, nm[7:], (x + W / 2, y - 1.4, 0.03), 0.45, rot=(0, 0, 0))
            x += W + 1.8
        pts += [(-1, y - 2, 0), (x, y - 2, 0), (x, y + D, 7), (-1, y + D, 7)]
    fit_ortho(sc, (math.radians(52), 0, math.radians(-18)), pts, 1.03)
    return sc


def lineup_carsi():
    sc = new_scene("Lineup_carsi", "lineup", (2400, 1500))
    pts = []
    x = 0.0
    for tag in ("baharat", "hali", "cayocagi", "berber", "kuyumcu", "kunduraci"):
        W = SHOPS[tag]["w"]
        place(sc, f"K_shop_w{W}_{tag}", (x, 0, 0))
        place(sc, f"K_sidewalk_{W}", (x, 0, 0))
        label(sc, tag, (x + W / 2, -2.4, 0.03), 0.55, rot=(0, 0, 0))
        x += W + 1.2
    xs = x
    x, y = 0.0, 16.0
    for k, nm in enumerate(("K_canopy_fabric_6", "K_canopy_fabric_6_b")):
        place(sc, nm, (x + 6 * k, y, 0))
    for k, nm in enumerate(("K_stall_fruit", "K_stall_spice", "K_stall_textile")):
        place(sc, nm, (x + 2.0 + k * 3.6, y, 0))
    place(sc, "K_sacks", (x + 6.0, y - 2.6, 0))
    label(sc, "canopy_fabric_6 / _b, stalls, sacks", (x + 6, y - 5.2, 0.03), 0.55, rot=(0, 0, 0))
    x = 15.0
    g = G(glob=False)
    g.box(x, x + 12.5, y, y + 0.3, 0, 5.0, "cream")
    show_obj(sc, "rw", g)
    for nm, dx in (("K_rail_carpets_4", 0.3), ("K_rail_bags_3", 4.8), ("K_rail_lamps_3", 8.6)):
        place(sc, nm, (x + dx, y, 3.4))
        label(sc, nm[2:], (x + dx + 1.8, y - 1.4, 0.03), 0.4, rot=(0, 0, 0))
    x = max(xs, x + 13.0)
    slab(sc, "cs", -1, x, -3.0, y + 4, -0.3, 0)
    pts += [(-1, -3.0, 0), (x, -3.0, 0), (x, y, 6), (-1, y, 6)]
    fit_ortho(sc, (math.radians(66), 0, math.radians(-14)), pts, 1.03)
    return sc


def lineup_sahil():
    sc = new_scene("Lineup_sahil", "lineup", (2400, 1350))
    g = G()
    g.box(-2, 26, 0, 10, -1.6, 0, "stone")
    g.tile_plane(-2, 26, 0, 10, 0.001, "paver")
    show_obj(sc, "quay", g)
    g = G()
    g.box(-2, 26, -12, 0, -2.0, -1.2, "sea")
    show_obj(sc, "sea", g)
    place(sc, "K_quay_rail_end", (0, 0.3, 0))
    for k in range(4):
        place(sc, "K_quay_rail_4", (k * 4.0, 0.3, 0))
    place(sc, "K_quay_rail_end", (16, 0.3, 0))
    place(sc, "K_fisherman", (5.0, 0.3, 0))
    place(sc, "K_fisherman", (11.0, 0.3, 0), rz=0.25)
    place(sc, "K_bench", (8.0, 3.0, 0), rz=math.pi)
    place(sc, "K_bench", (2.5, 3.0, 0), rz=math.pi)
    place(sc, "K_bait_bucket", (14.0, 1.2, 0))
    place(sc, "K_sign_iskele", (20.0, 1.0, 0))
    place(sc, "K_ticket_booth", (20.0, 5.0, 0))
    place(sc, "K_boat_moored", (6.0, -3.6, -1.6), rz=0.05)
    place(sc, "K_boat_moored", (15.0, -4.2, -1.6), rz=math.pi - 0.1)
    for nm, xx in (("quay_rail_4 / _end, fisherman, bench, bait_bucket", 8), ("sign_iskele, ticket_booth", 20), ("boat_moored", 10.5)):
        label(sc, nm, (xx, 8.5 if xx != 10.5 else -9.5, 0.03 if xx != 10.5 else -1.15), 0.5, rot=(0, 0, 0))
    pts = [(-2, -10, -1.6), (26, -10, -1.6), (26, 10, 4.5), (-2, 10, 4.5)]
    fit_ortho(sc, (math.radians(58), 0, math.radians(-12)), pts, 1.03)
    return sc


def lineup_round8():
    # mechanic storefronts + a named shop on a sidewalk strip, street clutter in front; perspective at street level
    sc = new_scene("Lineup_round8", "lineup", (2400, 1350))
    x = 0.0
    for nm in ("K_shop_w6_mechanic", "K_shop_w4_stationery_n", "K_shop_w8_mechanic", "K_shop_w6_kebab_n"):
        W = int(nm.split("_w")[1][0])
        place(sc, nm, (x, 0, 0))
        place(sc, f"K_sidewalk_{W}", (x, 0, 0))
        x += W
    g = G()
    g.box(-2, x + 2, -9, -2.0, -0.4, -0.15, "concrete")
    g.tile_plane(-2, x + 2, -9, -2.0, -0.149, "asphalt")
    show_obj(sc, "road", g)
    for nm, px, py, rz in (("K_scooter_box", 3.0, -2.6, 0.2), ("K_scooter_blue", 9.0, -2.5, -0.3), ("K_bus_shelter", 21.5, -1.85, 0.0),
                           ("K_chairs_plastic_a", 7.2, -1.2, 0.0), ("K_chairs_plastic_b", 13.0, -1.2, 0.4), ("K_crate_stack", 25.0, -0.6, 0.0),
                           ("K_tup_cart", 16.0, -1.4, 0.3), ("K_planter", 11.0, -1.7, 0.0), ("K_scooter_mustard", 18.3, -2.6, 0.1),
                           ("K_parasol_red", 5.0, -6.5, 0.0), ("K_tea_counter", 12.0, -6.0, 0.0), ("K_festoon_pole", 1.0, -8.0, 0.0),
                           ("K_festoon_pole", 21.0, -8.0, 0.0)):
        place(sc, nm, (px, py, 0), rz=rz)
    place(sc, "K_festoon_10", (1.0, -8.0, 3.25))
    place(sc, "K_roofsign_oto_tamir", (14.0, 0.8, 3.75))
    cam = bpy.data.objects.new("r8cam", bpy.data.cameras.new("r8cam"))
    sc.collection.objects.link(cam)
    cam.data.lens = 24
    cam.location = (x * 0.5 - 3, -16.0, 3.4)
    cam.rotation_euler = (math.radians(84), 0, math.radians(-6))
    sc.camera = cam
    return sc


def lineup_lodmid():
    # mid-LOD check: the same street row twice, full kit (left) and the mid tier (right) (lodm/lodu walls + the
    # kept roof, cumbas, shopfront, signs), seen at street level from ~50 m
    sc = new_scene("Lineup_lodmid", "lineup", (2400, 1100))
    row = [(6, 3, "coral", None, "K_cumba_a"), (4, 2, "mustard", "K_shop_w4_florist_n", None), (8, 4, "turquoise", None, None),
           (6, 3, "pink", "K_shop_w6_kebab_n", None), (8, 3, "lilac", None, "K_cumba_b"), (6, 2, "mint", None, None)]
    y = 0.0
    for x0, mid in ((0.0, False), (44.0, True)):   # full row left, mid tier right
        x = x0
        for W, n, c, shop, cumba in row:
            top = GF + n * FH
            if mid:
                place(sc, f"K_lodu_w{W}_f{n}_{c}", (x, y, 0))
                if not shop:
                    place(sc, f"K_ground_w{W}_{c}", (x, y, 0))
            else:
                place(sc, f"K_facade_w{W}_f{n}_{c}_a", (x, y, 0))
                if not shop:
                    place(sc, f"K_ground_w{W}_{c}", (x, y, 0))
                place(sc, f"K_dress_floor_w{W}_a", (x, y, GF)) if f"K_dress_floor_w{W}_a" in MODULES else None
            if shop:
                place(sc, shop, (x, y, 0))
            if cumba:
                place(sc, cumba, (x + W / 2, y, GF + FH))
            place(sc, f"K_roof_hip_w{W}", (x, y, top))
            x += W
    cam = bpy.data.objects.new("lmcam", bpy.data.cameras.new("lmcam"))
    sc.collection.objects.link(cam)
    cam.data.lens = 32
    cam.location = (41.0, -75.0, 3.0)
    cam.rotation_euler = (math.radians(88), 0, 0)
    sc.camera = cam
    return sc


def lineup_lod():
    sc = new_scene("Lineup_lod", "lineup", (2400, 1400))
    pts = []
    cn = list(COLORWAYS)
    k = 0
    for r in range(3):
        y, x = r * 14.0, 0.0
        for W in (4, 6, 8):
            for n in (2, 3, 4):
                c = cn[k % 8]
                place(sc, f"K_lod_w{W}_f{n}_{c}", (x, y, 0))
                if r == 0:
                    label(sc, f"w{W} f{n} ({MODULES[f'K_lod_w{W}_f{n}_{c}']['tris']} tris)", (x + W / 2, y - 1.4, 0.03), 0.45, rot=(0, 0, 0))
                x += W + 0.6
                k += 1
        pts += [(-1, y - 2, 0), (x, y - 2, 0), (x, y + D, 17), (-1, y + D, 17)]
    slab(sc, "ls", -1, x, -2.5, 2 * 14 + D + 1, -0.3, 0)
    fit_ortho(sc, (math.radians(62), 0, math.radians(-20)), pts, 1.03)
    return sc

# ------------------------------------------------------------------ build scenes, save, render
SCENES = []
if ONLY in (None, "lineup"):
    SCENES += [("lineup_buildings", lineup_buildings("a"), "morning"), ("lineup_buildings_b", lineup_buildings("b"), "morning"), ("lineup_shops", lineup_shops(), "morning"),
               ("lineup_signs", lineup_signs(), "morning"), ("lineup_props", lineup_props(), "morning"),
               ("lineup_spans_ground", lineup_spans_ground(), "morning")]
if ONLY in (None, "new"):
    SCENES += [("lineup_sanayi", lineup_sanayi(), "morning"), ("lineup_sanayi_props", lineup_sanayi_props(), "morning"),
               ("lineup_grounds", lineup_grounds(), "morning"), ("lineup_roofs", lineup_roofs(), "morning"),
               ("lineup_carsi", lineup_carsi(), "morning"), ("lineup_sahil", lineup_sahil(), "morning"),
               ("lineup_lod", lineup_lod(), "morning")]
if ONLY in (None, "lodmid"):
    SCENES += [("lineup_lodmid", lineup_lodmid(), "morning")]
if ONLY in (None, "r8"):
    SCENES += [("lineup_round8", lineup_round8(), "morning")]
if ONLY in (None, "street"):
    SCENES += [("street_morning", street("morning"), "morning"), ("street_evening", street("evening"), "evening")]

if ONLY is None:
    bpy.ops.wm.save_as_mainfile(filepath=KIT + r"\kit.blend", compress=True)

tot = {}
for k, v in MODULES.items():
    tot.setdefault(v["cat"], []).append(v["tris"])
print("KIT modules:", len(MODULES))
for c, t in tot.items():
    print(f"  {c:15s} n={len(t):3d} tris min={min(t)} max={max(t)} avg={sum(t) // len(t)}")

if RENDER:
    for fname, sc, preset in SCENES:
        set_glow(PRESETS[preset]["glow"])
        sc.render.filepath = REV + "\\" + fname + ".png"
        bpy.ops.render.render(write_still=True, scene=sc.name)
        print("rendered", fname)
