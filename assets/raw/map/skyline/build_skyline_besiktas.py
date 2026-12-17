# Beşiktaş backdrop in the original skyline style (skyline_kit / skyline3d): far haze ribbons and a 3D mid layer.
# Run headless: blender --background --factory-startup --python-exit-code 1 --python \
#                   assets/raw/map/skyline/build_skyline_besiktas.py
# Outputs: assets/raw/map/skyline/skyline_besiktas.blend (untracked), public/map/besiktas/skyline.glb (far ribbons),
#          public/map/besiktas/skyline_mid.glb (3D shores). The original city's skyline.blend / glbs are not touched.
#
# Coordinates: Beşiktaş map coordinates (Blender X east, Y north; backdrop.ts adds the skyline at the water level and
# no other offset), water level z = 0 here. The sea is south-east of the map: across it the Asian shore (Üsküdar
# with its mosques, Kız Kulesi off Salacak, Kuzguncuk, Beylerbeyi), the Bosphorus bridge far to the north-east from
# an Ortaköy shore beyond the map, the historic peninsula across the Golden Horn past the end of the Galata Bridge
# (Yeni Cami at the water, Süleymaniye on its hill, Ayasofya / Sultanahmet towards Sarayburnu; Karaköy–Galata itself
# is map geometry now), and haze ribbons all round: Çamlıca behind Üsküdar (the big mosque and the TV tower), the
# Levent towers north, Şişli / Fatih west, that sector centred on the two districts and pushed out past the peninsula.
# skyline3d's builders work in "view coordinates" (x right, y depth when facing world +X): V() converts.
import math
import os
import random
import sys

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
OUT = os.path.join(ROOT, "public", "map", "besiktas")
sys.path.insert(0, os.path.join(ROOT, "assets", "raw", "car"))
sys.path.insert(0, HERE)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
from carkit import mat, MATS  # noqa: E402
import skyline_kit as K  # noqa: E402
from skyline_kit import Layer, M3, make_hill, hill_strip, smooth, clamp01, boat3d, hull_palette  # noqa: E402
import skyline3d as S3  # noqa: E402

K.MATS = MATS
ANG = math.radians
for name, hexc, rough in (("skyline", 0xffffff, 1.0), ("skyline_lights", 0xffd27a, 1.0), ("mid", 0xffffff, 0.9),
                          ("mid_lights", 0xffd27a, 1.0)):
    mat(name, hexc, rough)
    nt = MATS[name].node_tree
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    nt.links.new(vc.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])


def V(X, Y):
    """Map (Blender) X, Y -> skyline3d view coordinates."""
    return (-Y, X)


def arc(r, deg):
    return r * ANG(deg)


# ---------------------------------------------------------------- far ribbons, three sectors
def sector(tag, centre_deg, half_deg, bands, extras, origin=(0.0, 0.0)):
    """bands: (r, haze t, base, amp, seed, colour, hmax); extras(L, f, s1, k) adds landmarks to band k; the arcs are
    centred on origin (map X, Y)."""
    objs = []
    lights = Layer(f"skyline_lights_{tag}", 1000, 0.0)
    for k, (r, t, base, amp, seed, col, hmax) in enumerate(bands):
        L = Layer(f"sky_{tag}_{k}", r, t)
        L.base = col
        s1 = arc(r, half_deg)
        f = make_hill(base, amp, seed, -s1, s1, freq=(0.0016, 0.006))
        hill_strip(L, f, -s1, s1, (col, col), seed=seed, flat=True)
        S3.massing(L, lights, f, -s1, s1, random.Random(seed * 7), hmax=hmax, sc=1.15)
        extras(L, f, s1, k)
        objs.append(L.build())
    lo = lights.build(lights=True)
    objs.append(lo)
    for o in objs:
        o.rotation_euler = (0, 0, ANG(centre_deg))
        o.location = (origin[0], origin[1], 0.0)
    return objs


def asia_far(L, f, s1, k):
    rg = random.Random(31 + k)
    if k == 1:   # Çamlıca: the big six-minaret mosque on the crest and the TV tower beside it
        sm = arc(L.r, -8)
        S3.mini_mosque(L, sm, f(sm) - 2, 1.55, [(-30, 52), (-22, 60), (22, 60), (30, 52), (-36, 44), (36, 44)])
        tx = arc(L.r, 4)
        y0 = f(tx) - 2
        L.rect(tx - 2.5, tx + 2.5, y0, y0 + 150, 0xd8d4d0, -14)
        L.rect(tx - 8, tx + 8, y0 + 105, y0 + 122, 0xe8e2da, -15)
        L.rect(tx - 0.6, tx + 0.6, y0 + 150, y0 + 190, 0xc8433a, -15)
    for deg in (-50, -30, 22, 44):
        sm = arc(L.r, deg) + rg.uniform(-40, 40)
        S3.mini_mosque(L, sm, f(sm) - 2, (L.r / 1000.0) * rg.uniform(0.7, 0.95), rg.choice(([(-22, 36), (22, 46)], [(24, 34)])))


def north_far(L, f, s1, k):
    rg = random.Random(51 + k)
    if k == 0:   # Levent / Maslak towers in the haze
        for deg in (-24, -19, -15, -11, -6, -2, 3, 9, 14):
            sm = arc(L.r, deg) + rg.uniform(-15, 15)
            w, h = rg.uniform(14, 26), rg.uniform(70, 190)
            y0 = f(sm) - 4
            col = rg.choice((0x9fb2c8, 0xb8c4d0, 0x8ea4bc, 0xc9d0d6))
            L.rect(sm - w / 2, sm + w / 2, y0, y0 + h, col, -6)
            L.rect(sm - w / 2 + 2, sm + w / 2 - 2, y0 + h, y0 + h + rg.uniform(4, 12), col, -6.5)
    for deg in (-40, 30, 52):
        sm = arc(L.r, deg) + rg.uniform(-40, 40)
        S3.mini_mosque(L, sm, f(sm) - 2, (L.r / 1000.0) * 0.8, [(-22, 36), (22, 40)])


def west_far(L, f, s1, k):
    rg = random.Random(71 + k)
    for deg in (-35, 10, 38):
        sm = arc(L.r, deg) + rg.uniform(-40, 40)
        S3.mini_mosque(L, sm, f(sm) - 2, (L.r / 1000.0) * 0.85, rg.choice(([(-22, 36), (22, 46)], [(24, 34)])))


far = []
far += sector("asia", -55, 55, (
    (1500, 0.62, 112, 40, 3, 0xcdbfc2, 22), (1320, 0.5, 96, 36, 5, 0xbcaebb, 22), (1150, 0.38, 74, 30, 7, 0xa59bb2, 20)),
    asia_far)
far += sector("north", 62, 62, (
    (1450, 0.6, 96, 34, 11, 0xc6bfc8, 22), (1250, 0.46, 82, 32, 13, 0xb3aabb, 22)), north_far)
far += sector("west", 182, 58, (
    (1900, 0.6, 110, 38, 17, 0xc8bec2, 26), (1700, 0.46, 92, 34, 19, 0xb2a9b8, 26)), west_far, origin=(-450.0, -300.0))


# ---------------------------------------------------------------- mid: 3D shores
def hazefn(d):
    return 0.05 + 0.6 * smooth(500, 1600, d)


def satfn(d):
    return 1.0 + 0.45 * (1 - smooth(500, 1200, d))


ms = M3("skyline_asia")
me_ = M3("skyline_europe")
ml = M3("mid_lights", haze=0.0)
for m_ in (ms, me_):
    m_.hazefn, m_.satfn = hazefn, satfn
S3.LT[0] = ml
rg = random.Random(77)
MK = 1.8

# -- the Asian shore, north-east (Beylerbeyi) to south-west (Salacak, Harem); inland = left of travel (south-east)
asia_w = [(1200, 260), (1030, 0), (820, -230), (560, -430), (290, -590), (40, -700), (-220, -800)]
ac = S3.Curve([V(*p) for p in asia_w])
aL = ac.L
atp = lambda u: smooth(0, 160, u) * smooth(0, 200, aL - u)
avmax = lambda u: 330 * atp(u)


def abase(u, v):
    t = clamp01(v / max(avmax(u), 1.0))
    ridge = math.sin(math.pi * min(1.0, t * 0.9)) ** 0.8
    amp = (52 + 18 * math.sin(u * 0.009 + 0.5) + 10 * math.sin(u * 0.031 + 1.7)) * atp(u) ** 0.6
    return 1.4 + amp * ridge


aland = S3.Land(ac, avmax, abase)
U_USK = aL * 0.62   # Üsküdar centre
SITES = [  # (u, v, keep radius, builder)
    (U_USK, 30, 46, S3.yeni),                                    # Yeni Valide / Mihrimah by the square
    (U_USK + 120, 10, 22, lambda m, z: S3.small(m, z, 0)),      # Şemsi Paşa at the water's edge
    (U_USK - 260, 70, 22, lambda m, z: S3.small(m, z, 1)),
    (aL * 0.3, 60, 22, lambda m, z: S3.small(m, z, 0)),          # Kuzguncuk
    (U_USK + 420, 120, 30, S3.blue),                             # a big mosque on the Salacak slope
]
for u_, v_, rad, _ in SITES:
    aland.add_pad(u_, v_, rad)
aland.build(ms, S3.terrain_color)
keep = [(u_, v_, rad + 16) for u_, v_, rad, _ in SITES]
for u_, v_, rad, builder in SITES:
    x, y, yaw = ac.world(u_, v_)
    ms.frame(0, 0, x, y, yaw)
    ms.sc, ms.zo = MK, aland.h(u_, v_)
    builder(ms, 0.0)
u = 20.0
while u < aL - 30:   # yalı row along the water
    w, d = rg.uniform(14, 24), rg.uniform(9, 12)
    if not any(abs(u - ku) < kr for ku, kv, kr in keep if kv < 40):
        x, y, yaw = ac.world(u + w / 2, d / 2 + 6)
        S3.yali(ms, ml, x, y, yaw, w, d, rg.choice([2, 2, 3]), rg.choice(S3.FAC), rg.choice(S3.ROOF), rg)
    u += w + rg.uniform(3, 8)
# dense Üsküdar round the mosques, thinner (and hazier) towards Beylerbeyi and Harem: the mid layer stays ~ the
# original skyline's budget
u0, u1 = U_USK - 380, min(aL - 8, U_USK + 520)
placed = S3.city(ms, ml, aland, random.Random(53), u0, u1, 26, 300, keep, dens=0.8, per=(2, 3),
                 step_u=(40, 56), step_v=(30, 42), dens_v=lambda v: 1.0 if v < 200 else 0.5)
placed += S3.city(ms, ml, aland, random.Random(54), 8, u0, 26, 220, keep, dens=0.3, per=(1, 3),
                  step_u=(52, 70), step_v=(40, 56))
S3.terraces(ms, aland, random.Random(63), 12, aL - 12, cover=0.2)
S3.trees(ms, aland, rg, placed, 16, aL - 16, 16, keep, vmin=24)
S3.ridge_trees(ms, aland, rg, 30, aL - 30, 9)

# -- Kız Kulesi on its rock off Salacak (same build as the original skyline's islet)
ms.frame(0, 0, *V(-300, -700))
ol = [(math.cos(a) * rg.uniform(9, 12.5), math.sin(a) * rg.uniform(9, 12.5)) for a in [2 * math.pi * i / 11 for i in range(11)]]
ms.loft(ol, -1.4, 1.0, 1.6, 0.8, 0x6b655c, 0x9a9384)
ms.cyl(0, 0, 8.0, 7.6, -1.0, 2.2, 14, 0xd9d2c0, 0xece6d4)
ms.cyl(0, 0, 3.4, 3.2, 2.2, 10.0, 12, 0xf0ebe0, 0xfbf6ea)
for zz in (4.0, 6.6, 8.8):
    ms.fq(0, -3.38, 0.9, zz, zz + 1.4, 0x35566f, 0x6d8fae)
ms.cyl(0, 0, 4.3, 4.3, 9.6, 10.1, 12, 0xe8dcc2, 0xf4ecd8)
ms.cyl(0, 0, 4.0, 4.0, 10.1, 10.9, 12, 0xf6efe0, 0xf6efe0, cap=False)
ms.cyl(0, 0, 2.7, 2.6, 10.1, 13.4, 12, 0xf0ebe0, 0xfbf6ea)
for r0_, r1_, z0_, z1_ in ((2.9, 2.5, 13.4, 14.1), (2.5, 1.6, 14.1, 14.9), (1.6, 0.6, 14.9, 15.5)):
    ms.cyl(0, 0, r0_, r1_, z0_, z1_, 12, 0xd9482e, 0xf0694f)
ms.cyl(0, 0, 0.6, 0.0, 15.5, 16.6, 8, 0xd9b24a, 0xe8c860)
ms.box(5.3, 1.0, 4.2, 5.6, 2.2, 5.2, 0xf0e2c8)
ms.gable(5.3, 1.0, 5.2, 6.4, 5.2, 1.8, 0xc4552f, along_y=True)

# -- European shore beyond the map to the north-east (Ortaköy, its mosque on the water, the bridge's west end)
eu_w = [(740, 330), (880, 560), (1010, 800), (1120, 1040)]
ec = S3.Curve([V(*p) for p in eu_w])
eL = ec.L
etp = lambda u: smooth(0, 60, u) * smooth(0, 160, eL - u)
evmax = lambda u: 260 * etp(u)
eland = S3.Land(ec, evmax, lambda u, v: 1.4 + (44 + 10 * math.sin(u * 0.02)) *
                math.sin(math.pi * min(1.0, v / (evmax(u) + 1.0) * 0.9)) ** 0.8 * etp(u) ** 0.6)
eland.add_pad(70, 24, 22)
eland.build(me_, S3.terrain_color)
x, y, yaw = ec.world(70, 24)
me_.frame(0, 0, x, y, yaw)
me_.sc, me_.zo = MK, eland.h(70, 24)
S3.small(me_, 0.0, 1)   # Ortaköy Camii
u = 110.0
while u < eL - 30:
    w, d = rg.uniform(14, 22), rg.uniform(9, 12)
    x, y, yaw = ec.world(u + w / 2, d / 2 + 6)
    S3.yali(me_, ml, x, y, yaw, w, d, rg.choice([2, 3]), rg.choice(S3.FAC), rg.choice(S3.ROOF), rg)
    u += w + rg.uniform(3, 8)
eplaced = S3.city(me_, ml, eland, random.Random(57), 8, eL - 8, 24, 250, [(70, 24, 40)], dens=0.4, per=(1, 3),
                  step_u=(34, 48), step_v=(26, 36))
S3.trees(me_, eland, rg, eplaced, 16, eL - 16, 12, [(70, 24, 40)], vmin=20)

# -- the bridge: from the Ortaköy shore across to Beylerbeyi, seen end-on-ish from the quay
S3.bridge3d(me_, ml, V(860, 520), V(1300, 150), lambda x_, y_: 12.0, deck=60.0, tower=128.0)

# -- the historic peninsula across the Golden Horn, where the Galata Bridge's closed deck runs out (landmarks_karakoy):
# shore from Sarayburnu (east) to Unkapanı (west), inland = left of travel (south)
pen_w = [(-640, -1450), (-900, -1420), (-1110, -1350), (-1270, -1275), (-1440, -1160), (-1640, -960)]
pc = S3.Curve([V(*p) for p in pen_w])
pL = pc.L
ptp = lambda u: smooth(0, 120, u) * smooth(0, 140, pL - u)
pvmax = lambda u: 300 * ptp(u)
pland = S3.Land(pc, pvmax, lambda u, v: 1.5 + (40 + 14 * math.sin(u * 0.012)) *
                math.sin(math.pi * min(1.0, v / (pvmax(u) + 1.0) * 0.9)) ** 0.8 * ptp(u) ** 0.6)
U_EM = pc.L * 0.5    # Eminönü, at the bridge's end
PSITES = [  # (u, v, keep radius, builder)
    (U_EM - 25, 34, 40, S3.yeni),                                # Yeni Cami on the Eminönü square
    (U_EM + 190, 150, 52, S3.suleymaniye),                       # Süleymaniye on the third hill
    (U_EM - 300, 170, 44, S3.ayasofya),                          # Ayasofya ...
    (U_EM - 380, 250, 44, S3.blue),                              # ... and the Blue Mosque behind it
    (U_EM + 380, 120, 22, lambda m, z: S3.small(m, z, 1)),       # Rüstem Paşa / the Unkapanı side
]
for u_, v_, rad, _ in PSITES:
    pland.add_pad(u_, v_, rad)
pland.build(me_, S3.terrain_color)
pkeep = [(u_, v_, rad + 16) for u_, v_, rad, _ in PSITES]
for u_, v_, rad, builder in PSITES:
    x, y, yaw = pc.world(u_, v_)
    me_.frame(0, 0, x, y, yaw)
    me_.sc, me_.zo = MK, pland.h(u_, v_)
    builder(me_, 0.0)
pplaced = S3.city(me_, ml, pland, random.Random(43), 8, pL - 8, 10, 300, pkeep, dens=0.6, per=(1, 3),
                  step_u=(32, 46), step_v=(26, 36))
S3.trees(me_, pland, rg, pplaced, 16, pL - 16, 18, pkeep)

# -- boats at anchor and passing in the strait (the game's ferries sail on top of this)
for bx_, by_ in ((350, -420), (-120, -560), (620, -260), (150, -380), (-420, -620), (820, 60)):
    vx, vy = V(bx_, by_)
    boat3d(ms, 0, 0, vx, vy, rg.uniform(0, 6.28), rg.uniform(6, 10), rg.uniform(2.2, 3.0), hull_palette(rg), 0xf0eadc,
           "cabin", rg)

mid = [ms.build("mid"), me_.build("mid"), ml.build("mid_lights")]


def galata_far():
    """The Galata Tower's far stand-in (karakoy/tower/galata_tower.blend) in the fog-free mid layer, so the tower
    still reads from the link and Beşiktaş past the fog's far end. Where the near tower stands (Karaköy dress:
    SPOTS galata_kulesi, yaw 180, base 21.1 m) and 3 % inside it, so up close the near one wins without z-fighting.
    The skyline group sits at y = waterY in the game (WATER_Z -1.2: hence + 1.2). The mid material has no texture:
    the kit palette texel x the model's AO tint is baked into "Col"."""
    with bpy.data.libraries.load(os.path.join(HERE, "..", "karakoy", "tower", "galata_tower.blend"),
                                 link=False) as (src, dst):
        dst.objects = ["galata_far"]
    ob = dst.objects[0]
    me = ob.data
    img = bpy.data.images.load(os.path.join(HERE, "..", "kit", "textures", "kit_palette.png"), check_existing=True)
    w, h = img.size
    px = img.pixels[:]
    ao = me.color_attributes["Col"].data
    uv = me.uv_layers["UVMap"].data
    flat = []
    for i, lp in enumerate(me.loops):
        x = min(w - 1, max(0, int(uv[i].uv[0] * w)))
        y = min(h - 1, max(0, int(uv[i].uv[1] * h)))
        k = (y * w + x) * 4
        t = K.lin(px[k:k + 3])
        flat += [t[0] * ao[i].color[0], t[1] * ao[i].color[1], t[2] * ao[i].color[2], 1.0]
    me.color_attributes.remove(me.color_attributes["Col"])
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    ca.data.foreach_set("color", flat)
    me.color_attributes.active_color = ca
    me.uv_layers.remove(me.uv_layers["UVMap"])
    me.materials.clear()
    me.materials.append(MATS["mid"])
    ob.matrix_world = (Matrix.Translation((-1043.0, -667.0, 21.1 - 0.06 + 1.2)) @ Matrix.Rotation(math.pi, 4, "Z")
                       @ Matrix.Scale(0.97, 4))
    bpy.context.scene.collection.objects.link(ob)
    return ob


mid.append(galata_far())


# ---------------------------------------------------------------- export
def export(objs, path, normals=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=True, export_cameras=False, export_lights=False, export_texcoords=False,
                              export_normals=normals, export_vertex_color="ACTIVE")


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


os.makedirs(OUT, exist_ok=True)
export(far, os.path.join(OUT, "skyline.glb"))
export(mid, os.path.join(OUT, "skyline_mid.glb"), normals=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "skyline_besiktas.blend"))
print("SKYLINE_BESIKTAS_OK far tris", sum(tris(o) for o in far), "mid tris", sum(tris(o) for o in mid),
      {o.name: tris(o) for o in far + mid})
