# v2: builds the pedestrian cast on the Quaternius CC0 "HumanArmature" rig (assets/raw/people/cc0_src) and exports
#   public/models/people/people_m.glb  (genc_m, business, simitci: CC0 bases; amca, esnaf, taraftar, oltaci: Tripo)
#   public/models/people/people_f.glb  (genc_f, kadin: CC0 bases; teyze: Tripo)
#   public/models/people/simit_cart.glb                                    – static prop
# Each archetype is one skinned mesh on the rig; materials are palette slots read by src/world/pedRig.ts:
#   top, top2, bottom, accent, skin, hair (recoloured per instance) or c_RRGGBB (fixed colour).
# Tripo bases (assets/raw/people/tripo/models, generated from the T-pose references in tripo/ref) are fitted onto the
# rig and skinned from a CC0 donor of the same rig, their texture flattened into slots (tripo_bind.py).
# Clips: idle/walk/run/fall are Tripo's preset motions (tripo/anims) retargeted onto the rig; dive(RunningJump)/punch/
# clap/sit come from the CC0 source; stop, angry, talk, startle, phone, film, walk_back, walk_carry, walk_phone are
# authored here on top of idle/walk.
# Run headless: blender -b --factory-startup --python build_people_v2.py [-- --render]
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tripo_bind as TB

RAW = r"C:\PROJECTS\maps-from-hell\assets\raw\people"  # untracked raw assets live in the main checkout
SRC = RAW + r"\cc0_src"
TRIPO = RAW + r"\tripo"
OUT = os.environ.get("PEOPLE_OUT") or os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", "public", "models", "people"))
REVIEW = os.environ.get("PEOPLE_REVIEW") or RAW + r"\review"
RENDER = "--render" in sys.argv
os.makedirs(OUT, exist_ok=True)
os.makedirs(REVIEW, exist_ok=True)

FIXED = {"Eyes": "c_2a2420", "Eye": "c_2a2420", "Socks": "c_e8e4dc"}

# CC0 archetype -> (source file, {source material: slot}, accessories). The first entry is the rig master and the
# weight donor for the Tripo bases.
MALE = {
    "genc_m": ("Man_fjHyMd5Wxw.glb", {"Shirt": "top", "Shirt2": "top2", "Pants": "bottom", "Shoes": "c_efe9df", "Hair": "hair", "Hair2": "hair", "Skin": "skin"}, ["backpack"]),
    "business": ("Man_in_Suit_mQnGoME1ez.glb", {"Shirt": "top", "Pants": "bottom", "Hair": "hair", "Skin": "skin", "Details": "c_f3f0ea", "TieTexture": "accent"}, ["briefcase"]),
    "simitci": ("Man_B_HMnuH5geEG.glb", {"Shirt": "top", "Pants": "bottom", "Hair": "hair", "Skin": "skin"}, ["tray", "mustache"]),
}
FEMALE = {
    "genc_f": ("Woman_Casual_jpKRgGDxhk.glb", {"Shirt": "top", "Pants": "bottom", "Shoes": "c_efe9df", "HairBase": "hair", "Hair": "hair", "Skin": "skin"}, ["backpack"]),
    "kadin": ("Woman_AQsd9ngvKU.glb", {"Shirt": "top2", "LightJacket": "top", "Jacket": "top", "Pants": "bottom", "Shoes": "c_2b2a33", "HairBase": "hair", "Hair": "hair", "Eyebrows": "hair", "Skin": "skin"}, ["handbag"]),
}


# ---------- Tripo bases: texture colour (sRGB 0..1) + face centre (rig rest, z up, -y front) -> slot ----------
def _hsl(c):
    r, g, b = c
    return 0.3 * r + 0.59 * g + 0.11 * b, max(c) - min(c)


def _skin(c):
    r, g, b = c
    return r > 0.55 and r - b > 0.2 and g > b and max(c) - min(c) > 0.25


def rule_teyze(c, p, h):
    r, g, b = c
    lum, sat = _hsl(c)
    x, z = abs(p.x), p.z
    purple = b > g + 0.06 and r > g + 0.04
    if x > 1.95:
        return "top" if purple else "skin"
    if z < 0.24:
        return "c_3b2a22"
    if z < 0.78:
        return "c_3a2e2c"  # thick stockings
    if z < 2.2:
        return "bottom" if not purple else ("top" if lum > 0.3 else "top2")
    if x > 0.62 or (purple and z < 3.85):
        return "top" if lum > 0.33 or x > 0.62 else "top2"
    if z > 3.7:
        if _skin(c) and p.y < 0.0:
            return "skin"
        if sat < 0.1 and lum > 0.55 and p.y < 0.2:
            return "hair"
        return "accent"  # başörtüsü
    if _skin(c) and p.y < 0.0:
        return "skin"
    if z < 2.45:
        return "bottom" if lum < 0.3 else "top2"
    return "accent"


def by_protos(protos):
    """Slot rule from colour prototypes: (slot, RRGGBB, z_lo, z_hi) with z as a fraction of the body height; a face
    takes the nearest prototype colour among those whose height band holds it."""
    P = [(slot, ((c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255), lo, hi) for slot, c, lo, hi in protos]

    def rule(c, p, h):
        z = p.z / h
        best, bd = None, 1e9
        for slot, pc, lo, hi in P:
            if lo <= z <= hi:
                d = sum((a - b) ** 2 for a, b in zip(c, pc))
                if d < bd:
                    best, bd = slot, d
        return best or "c_2a2420"
    return rule


SHOE, LEG, BODY, HEAD = (0, 0.07), (0.03, 0.52), (0.38, 0.86), (0.78, 1.01)
rule_esnaf = by_protos([
    ("c_1e1e20", 0x21201f, *SHOE), ("bottom", 0x302f2d, *LEG), ("top", 0x92bacf, *BODY), ("top2", 0xd1cbbf, 0.2, 0.84),
    ("top2", 0xbac1c2, 0.2, 0.84), ("top2", 0x9a968e, 0.2, 0.84), ("skin", 0xeab79a, 0.3, 1.01), ("skin", 0xd2a083, 0.3, 1.01),
    ("hair", 0x2e2013, 0.8, 1.01)])
rule_taraftar = by_protos([
    ("c_f2f0ec", 0xe6e6e5, *SHOE), ("bottom", 0x3b5c82, *LEG), ("top", 0x1c1c1c, *BODY), ("top", 0x383635, *BODY),
    ("top2", 0xcfcfcf, *BODY), ("top2", 0x9fa0a1, *BODY), ("top2", 0xe6e6e5, *BODY),
    ("skin", 0xd3a083, 0.3, 1.01), ("skin", 0xc19278, 0.3, 1.01), ("hair", 0x2a2724, 0.88, 1.01)])
rule_oltaci = by_protos([
    ("c_4a3428", 0x3f2f23, *SHOE), ("bottom", 0x877052, *LEG), ("top", 0x565b33, *BODY), ("top", 0x6f6848, *BODY),
    ("top2", 0x7b273b, *BODY), ("top2", 0x533158, *BODY), ("skin", 0xdd9e7e, 0.3, 1.01), ("skin", 0xca9176, 0.3, 1.01),
    ("hair", 0xc2aea3, *HEAD), ("c_3e3936", 0x4a3b2e, 0.9, 1.01)])
rule_amca = by_protos([
    ("c_5a3a28", 0x3e2b20, *SHOE), ("bottom", 0x353432, *LEG), ("top", 0x5f4128, *BODY), ("top2", 0xb39a81, 0.38, 0.83),
    ("top2", 0xa98264, 0.38, 0.83), ("skin", 0xe28a66, 0.3, 1.01), ("hair", 0xcead99, 0.84, 1.01),
    ("hair", 0xd9d1c8, 0.82, 1.01), ("accent", 0x715a46, 0.9, 1.01)])

# archetype -> (model file, height vs the donor, skirt (hem_z, hip_z) or None, accessories, slot rule)
TRIPO_F = {
    "teyze": ("teyze_tex.glb", 0.97, (0.78, 2.15), ["bags"], rule_teyze),
}
TRIPO_M = {
    "amca": ("amca_tex.glb", 0.97, None, [], rule_amca),
    "esnaf": ("esnaf_tex.glb", 1.0, None, [], rule_esnaf),
    "taraftar": ("taraftar_tex.glb", 1.0, None, [], rule_taraftar),
    "oltaci": ("oltaci_tex.glb", 0.98, None, ["rod", "bucket"], rule_oltaci),
}
TRIPO_ANIMS = TRIPO + r"\anims\teyze_anims.glb"
# Preview colours per slot (runtime recolours per instance).
SLOT_PREVIEW = {"top": 0xd9654a, "top2": 0x2f8f8a, "bottom": 0x2f3f5a, "accent": 0xd9a63a, "skin": 0xd9a77e, "hair": 0x3a2a20}
LOD_RATIO = 0.3
KEEP = {"Idle": "idle", "Walk": "walk", "Run": "run", "Death": "fall", "RunningJump": "dive", "Punch": "punch", "Clapping": "clap", "Sitting": "sit"}


def hexrgb(h):
    return ((h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255)


def get_mat(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    c = int(name[2:], 16) if name.startswith("c_") else SLOT_PREVIEW[name]
    r, g, b = hexrgb(c)
    m.diffuse_color = (r, g, b, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (r ** 2.2, g ** 2.2, b ** 2.2, 1)
    bsdf.inputs["Roughness"].default_value = 0.85
    return m


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_glb(f):
    before = set(bpy.data.objects)
    acts = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=os.path.join(SRC, f))
    new = [o for o in bpy.data.objects if o not in before]
    for o in list(new):
        if o.name.startswith("Icosphere"):
            new.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)
    arm = [o for o in new if o.type == "ARMATURE"][0]
    mesh = [o for o in new if o.type == "MESH"][0]
    return arm, mesh, [a for a in bpy.data.actions if a not in acts]


def upd():
    bpy.context.view_layer.update()


# ---------- pose helpers (armature space: forward −Y, up +Z, character's left +X) ----------
CHILD = {"UpperArm": "LowerArm", "LowerArm": "Palm", "Palm": "Fingers", "Torso": "Neck", "Neck": "Head", "UpperLeg": "LowerLeg"}


def aim(arm, bone, d):
    """Rotate `bone` about its head so the limb (head -> child's head) points along world direction d.
    The FBX-born bones are stubs whose own axes don't follow the limbs."""
    pb = arm.pose.bones[bone]
    base, side = (bone.split(".") + [""])[:2]
    child = arm.pose.bones[CHILD[base] + ("." + side if side else "")]
    upd()
    m = pb.matrix.copy()
    v = (child.head - pb.head).normalized()
    q = v.rotation_difference((arm.matrix_world.inverted().to_3x3() @ Vector(d)).normalized())
    nm = (q.to_matrix() @ m.to_3x3()).to_4x4()
    nm.translation = m.translation
    pb.matrix = nm
    upd()


def turn(arm, bone, axis, deg):
    pb = arm.pose.bones[bone]
    upd()
    m = pb.matrix.copy()
    ax = (arm.matrix_world.inverted().to_3x3() @ Vector(axis)).normalized()
    nm = (Matrix.Rotation(math.radians(deg), 3, ax) @ m.to_3x3()).to_4x4()
    nm.translation = m.translation
    pb.matrix = nm
    upd()


def author(arm, name, base, frames, base_frame, pose):
    """New action `name`: every frame copies `base` at base_frame(i) then applies pose(arm, u) (u = 0..1 loop phase)."""
    scene = bpy.context.scene
    keys = []
    for i in range(frames + 1):
        # channels the base action doesn't key would keep the previous frame's override: start from rest
        for pb in arm.pose.bones:
            pb.location, pb.rotation_quaternion, pb.scale = Vector(), Quaternion(), Vector((1, 1, 1))
        arm.animation_data.action = base
        scene.frame_set(base_frame(i))
        upd()
        pose(arm, i / frames)
        keys.append({pb.name: (pb.location.copy(), pb.rotation_quaternion.copy(), pb.scale.copy()) for pb in arm.pose.bones})
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    for i, k in enumerate(keys):
        for pb in arm.pose.bones:
            loc, rot, scl = k[pb.name]
            pb.location, pb.rotation_quaternion, pb.scale = loc, rot, scl
            pb.keyframe_insert("location", frame=i)
            pb.keyframe_insert("rotation_quaternion", frame=i)
            pb.keyframe_insert("scale", frame=i)
    arm.animation_data.action = None
    return act


def mirror(d):
    return (-d[0], d[1], d[2])


def lerp3(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def phone_arm(arm, side="R"):
    s = -1 if side == "R" else 1
    aim(arm, "UpperArm." + side, (s * 0.38, -0.3, -0.88))
    aim(arm, "LowerArm." + side, (-s * 0.22, -0.05, 0.97))
    aim(arm, "Palm." + side, (-s * 0.3, 0.1, 0.95))


def author_clips(arm, acts, to_m):
    """to_m: metres per world unit once pedRig scales the rig to its runtime height."""
    A = {}
    for a in acts:
        key = a.name.split("|")[-1].split("_", 1)[-1]
        if key in KEEP:
            a.name = KEEP[key]
            a.use_fake_user = True
            A[KEEP[key]] = a
        else:
            bpy.data.actions.remove(a)
    for t in list(arm.animation_data.nla_tracks):
        arm.animation_data.nla_tracks.remove(t)
    # locomotion, idle and fall: Tripo presets retargeted onto this rig (in place; the run's lean calmed down)
    src, sacts = TB.import_source(TRIPO_ANIMS)
    S = {a.name.split(".")[0]: a for a in sacts}  # our CC0 clips already hold these names
    for k, a in S.items():
        a.name = "src_" + k
    loop = TB.best_loop(src, S["idle"], 72, 144)
    for key, opts in (("walk", {}), ("run", {"upright": 0.4}), ("idle", {"in_place": False, "frames": (0, loop)}),
                      ("fall", {"in_place": False, "ground": False})):
        new = TB.retarget(arm, src, S[key], key + "_t", **opts)
        bpy.data.actions.remove(A[key])
        new.name = key
        A[key] = new
    for a in sacts:
        bpy.data.actions.remove(a)
    bpy.data.objects.remove(src, do_unlink=True)
    for key in ("walk", "run"):
        print("CLIP_SPEED", key, round(TB.stance_speed(arm, A[key], bpy.context.scene.render.fps) * to_m, 3), "m/s")
    idle, walk = A["idle"], A["walk"]
    wl = int(walk.frame_range[1])

    def stop(arm, u):
        w = math.sin(u * 2 * math.pi)
        aim(arm, "UpperArm.R", (-0.42, -0.62, 0.42))
        aim(arm, "LowerArm.R", (-0.08, -0.22 + 0.12 * w, 1.0))
        aim(arm, "Palm.R", (0.0, 0.05, 1.0))
        turn(arm, "Head", (0, 0, 1), -18)
    author(arm, "stop", idle, 24, lambda i: i, stop)

    def angry(arm, u):
        w = 0.5 + 0.5 * math.sin(u * 6 * math.pi)
        turn(arm, "Torso", (1, 0, 0), 9)
        aim(arm, "UpperArm.R", (-0.3, -0.5, 0.6 + 0.1 * w))
        aim(arm, "LowerArm.R", lerp3((-0.05, -0.15, 1.0), (-0.05, -0.65, 0.75), w))
        aim(arm, "UpperArm.L", (0.6, 0.15, -0.78))
        aim(arm, "LowerArm.L", (-0.6, -0.4, -0.4))
        turn(arm, "Head", (1, 0, 0), -6 + 8 * w)
    author(arm, "angry", idle, 30, lambda i: i, angry)

    def talk(arm, u):
        a = 0.5 + 0.5 * math.sin(u * 4 * math.pi)
        b = 0.5 + 0.5 * math.sin(u * 2 * math.pi + 1.3)
        aim(arm, "UpperArm.R", (-0.28, -0.3, -0.91))
        aim(arm, "LowerArm.R", lerp3((-0.15, -0.95, 0.05), (-0.45, -0.75, 0.45), a))
        aim(arm, "UpperArm.L", (0.25, -0.15 * b, -0.95))
        aim(arm, "LowerArm.L", lerp3((0.12, -0.2, -0.97), (0.3, -0.9, 0.2), b))
        turn(arm, "Head", (1, 0, 0), 6 * math.sin(u * 6 * math.pi))
    author(arm, "talk", idle, 72, lambda i: i, talk)

    def startle(arm, u):
        t = 0.6 * math.sin(u * 2 * math.pi)
        turn(arm, "Torso", (1, 0, 0), -11)
        for sd, s in (("L", 1), ("R", -1)):
            aim(arm, "UpperArm." + sd, (s * 0.4, -0.75, -0.25 + 0.04 * t))
            aim(arm, "LowerArm." + sd, (-s * 0.05, -0.45, 0.89))
        turn(arm, "Head", (1, 0, 0), -10)
    author(arm, "startle", idle, 20, lambda i: i, startle)

    def phone(arm, u):
        phone_arm(arm)
        turn(arm, "Head", (0, 1, 0), 8)
    author(arm, "phone", idle, 50, lambda i: i * 2, phone)

    def film(arm, u):
        # phone held up in both hands at chest/face height, filming; a slow sway and a little tracking turn
        w = math.sin(u * 2 * math.pi)
        turn(arm, "Torso", (0, 0, 1), 4 * w)
        for sd, s in (("L", 1), ("R", -1)):
            aim(arm, "UpperArm." + sd, (s * 0.12, -0.62, -0.78))
            aim(arm, "LowerArm." + sd, (-s * 0.38, -0.86, 0.34 + 0.03 * w))
            aim(arm, "Palm." + sd, (-s * 0.2, -0.55, 0.81))
        turn(arm, "Head", (1, 0, 0), 6)
    author(arm, "film", idle, 48, lambda i: i, film)

    def walk_back(arm, u):
        turn(arm, "Torso", (1, 0, 0), 7)
        for sd, s in (("L", 1), ("R", -1)):
            aim(arm, "UpperArm." + sd, (s * 0.18, 0.5, -0.85))
            aim(arm, "LowerArm." + sd, (-s * 0.85, 0.42, 0.18))
    author(arm, "walk_back", walk, wl, lambda i: i, walk_back)

    def walk_carry(arm, u):
        for sd, s, ph in (("L", 1, 0), ("R", -1, math.pi)):
            sw = 0.1 * math.sin(u * 4 * math.pi + ph)  # the walk holds two gait cycles
            aim(arm, "UpperArm." + sd, (s * 0.26, sw, -0.96))
            aim(arm, "LowerArm." + sd, (s * 0.1, sw * 0.5, -1.0))
            aim(arm, "Palm." + sd, (0, 0, -1))
    author(arm, "walk_carry", walk, wl, lambda i: i, walk_carry)

    def walk_phone(arm, u):
        phone_arm(arm)
    author(arm, "walk_phone", walk, wl, lambda i: i, walk_phone)
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.location, pb.rotation_quaternion, pb.scale = Vector(), Quaternion(), Vector((1, 1, 1))


# ---------- accessories (world space, rest pose) ----------
def bone_head(arm, b):
    return arm.matrix_world @ arm.data.bones[b].head_local


def bone_tail(arm, b):
    return arm.matrix_world @ arm.data.bones[b].tail_local


def head_box(arm, mesh):
    gi = mesh.vertex_groups["Head"].index
    pts = []
    for v in mesh.data.vertices:
        for g in v.groups:
            if g.group == gi and g.weight > 0.6:
                pts.append(mesh.matrix_world @ v.co)
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


class Part:
    def __init__(self):
        self.bm = bmesh.new()
        self.groups = {}  # vert index -> bone
        self.mats = []

    def add(self, bm2, bone, mat):
        """Merge bm2 (world space) bound rigidly to `bone`, all faces with material `mat`."""
        if mat not in self.mats:
            self.mats.append(mat)
        mi = self.mats.index(mat)
        off = len(self.bm.verts)
        vmap = []
        for v in bm2.verts:
            nv = self.bm.verts.new(v.co)
            vmap.append(nv)
            self.groups[off + len(vmap) - 1] = bone
        self.bm.verts.index_update()
        for f in bm2.faces:
            nf = self.bm.faces.new([vmap[v.index] for v in f.verts])
            nf.material_index = mi
            nf.smooth = True
        bm2.free()


def bm_box(center, size, bevel=0.15, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(size) * bevel, segments=2, affect="EDGES")
    if rot:
        bmesh.ops.rotate(bm, cent=Vector(), matrix=rot, verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    bm.verts.index_update()
    return bm


def bm_sphere(center, radii, segs=14, rings=9):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=Vector(radii), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    bm.verts.index_update()
    return bm


def bm_cyl(center, r1, r2, depth, segs=14, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=depth)
    if rot:
        bmesh.ops.rotate(bm, cent=Vector(), matrix=rot, verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    bm.verts.index_update()
    return bm


def bm_torus(center, R, r, segs=12, ring=6):
    bm = bmesh.new()
    verts = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        row = []
        for j in range(ring):
            b = 2 * math.pi * j / ring
            p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
            row.append(bm.verts.new(p + Vector(center)))
        verts.append(row)
    for i in range(segs):
        for j in range(ring):
            a, b = verts[i][j], verts[(i + 1) % segs][j]
            c, d = verts[(i + 1) % segs][(j + 1) % ring], verts[i][(j + 1) % ring]
            bm.faces.new([a, b, c, d])
    bm.verts.index_update()
    return bm


def delete_where(bm, pred):
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if pred(v.co)], context="VERTS")
    bm.verts.index_update()


def accessories(kind_list, arm, mesh):
    lo, hi = head_box(arm, mesh)
    hc = (lo + hi) / 2
    hs = hi - lo  # head size (x width, y depth, z height incl. neck part)
    H = hi.z - bone_head(arm, "Foot.L").z  # character height
    P = Part()
    for k in kind_list:
        if k == "cap":  # kasket: flat wool cap with a short brim
            top = hi.z - hs.z * 0.17
            P.add(bm_sphere((hc.x, hc.y + hs.y * 0.02, top), (hs.x * 0.6, hs.y * 0.66, hs.z * 0.2)), "Head", "accent")
            brim = bm_sphere((hc.x, lo.y - hs.y * 0.02, top - hs.z * 0.03), (hs.x * 0.44, hs.y * 0.3, hs.z * 0.045))
            P.add(brim, "Head", "accent")
        elif k == "mustache":
            P.add(bm_sphere((hc.x, lo.y + hs.y * 0.02, lo.z + hs.z * 0.36), (hs.x * 0.22, hs.y * 0.07, hs.z * 0.045), 10, 6), "Head", "hair")
        elif k == "scarf":  # başörtüsü: covers hair and neck, face open, falls on the shoulders
            sc = bm_sphere((hc.x, hc.y + hs.y * 0.04, hc.z + hs.z * 0.06), (hs.x * 0.64, hs.y * 0.64, hs.z * 0.6), 16, 12)
            fy = lo.y + hs.y * 0.3
            delete_where(sc, lambda c: c.y < fy and lo.z + hs.z * 0.12 < c.z < hi.z - hs.z * 0.18 and abs(c.x - hc.x) < hs.x * 0.36)
            P.add(sc, "Head", "accent")
            neck = bone_head(arm, "Neck")
            sh = abs(bone_head(arm, "UpperArm.L").x - bone_head(arm, "UpperArm.R").x)
            P.add(bm_cyl((neck.x, neck.y + hs.y * 0.06, neck.z - hs.z * 0.05), sh * 0.42, hs.x * 0.5, hs.z * 0.42), "Neck", "accent")
        elif k == "bags":  # pazar filesi (left) + plastic bag (right)
            for sd, mat, w in (("L", "top2", 1.0), ("R", "c_f1eee6", 0.85)):
                p = bone_tail(arm, "Palm." + sd)
                bh = H * 0.15 * w
                P.add(bm_box((p.x, p.y, p.z - H * 0.03 - bh / 2), (H * 0.11 * w, H * 0.05, bh), 0.3), "Palm." + sd, mat)
                P.add(bm_torus((p.x, p.y, p.z - H * 0.03), H * 0.03, H * 0.006, 10, 4), "Palm." + sd, mat)
        elif k == "rod":  # fishing rod in the right hand; set along the arm in the T-pose so it stands up once the arm hangs
            g = bone_head(arm, "MiddleHand.R")
            d = Vector((0.92, -0.35, 0.12)).normalized()
            L = H * 0.8
            rot = Vector((0, 0, 1)).rotation_difference(d).to_matrix()
            P.add(bm_cyl(g + d * (L / 2 - H * 0.06), H * 0.009, H * 0.004, L, 6, rot), "Palm.R", "c_3a3430")
            P.add(bm_cyl(g + d * (H * 0.02) + Vector((0, 0, -H * 0.02)), H * 0.018, H * 0.018, H * 0.02, 10, rot), "Palm.R", "c_b8b4ac")
        elif k == "bucket":  # small bait bucket in the left hand
            p = bone_tail(arm, "Palm.L")
            bh = H * 0.1
            P.add(bm_cyl((p.x, p.y, p.z - H * 0.04 - bh / 2), H * 0.042, H * 0.05, bh, 14), "Palm.L", "accent")
            P.add(bm_torus((p.x, p.y, p.z - H * 0.035), H * 0.035, H * 0.004, 12, 4), "Palm.L", "c_b8b4ac")
        elif k == "handbag":
            p = bone_head(arm, "LowerArm.L")
            P.add(bm_box((p.x + H * 0.03, p.y + H * 0.01, p.z - H * 0.07), (H * 0.05, H * 0.09, H * 0.07), 0.3), "LowerArm.L", "accent")
        elif k == "briefcase":
            p = bone_tail(arm, "Palm.R")
            P.add(bm_box((p.x, p.y, p.z - H * 0.08), (H * 0.04, H * 0.2, H * 0.14), 0.15), "Palm.R", "c_4a3020")
        elif k == "backpack":
            t = bone_head(arm, "Torso")
            P.add(bm_box((t.x, t.y + H * 0.075, t.z + H * 0.01), (H * 0.16, H * 0.07, H * 0.2), 0.35), "Torso", "accent")
            P.add(bm_box((t.x, t.y + H * 0.11, t.z - H * 0.035), (H * 0.12, H * 0.035, H * 0.08), 0.35), "Torso", "accent")
        elif k == "tray":  # simit tablası on the head, with a cloth ring under it
            top = hi.z + H * 0.005
            P.add(bm_torus((hc.x, hc.y, top - H * 0.006), hs.x * 0.28, hs.x * 0.09, 12, 6), "Head", "c_f1eee6")
            P.add(bm_cyl((hc.x, hc.y, top + H * 0.018), H * 0.16, H * 0.16, H * 0.012, 20), "Head", "c_8a5f3c")
            for i in range(9):
                a = 2 * math.pi * i / 9
                r = H * 0.105
                P.add(bm_torus((hc.x + r * math.cos(a), hc.y + r * math.sin(a), top + H * 0.03), H * 0.032, H * 0.012, 10, 5), "Head", "c_b9772f")
            P.add(bm_torus((hc.x, hc.y, top + H * 0.035), H * 0.032, H * 0.012, 10, 5), "Head", "c_b9772f")
    if not P.mats:
        return
    me = bpy.data.meshes.new("acc")
    P.bm.to_mesh(me)
    P.bm.free()
    for m in P.mats:
        me.materials.append(get_mat(m))
    ob = bpy.data.objects.new("acc", me)
    bpy.context.scene.collection.objects.link(ob)
    for vi, bone in P.groups.items():
        vg = ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
        vg.add([vi], 1.0, "REPLACE")
    # join into the body (the body keeps its armature modifier and parent)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.join()


def restyle(mesh, mapping):
    for i, m in enumerate(mesh.data.materials):
        base = m.name.split(".")[0]
        slot = mapping.get(base) or FIXED.get(base) or "c_2a2420"
        mesh.data.materials[i] = get_mat(slot)
    # merge duplicate slots
    names = [m.name for m in mesh.data.materials]
    first = {}
    for i, n in enumerate(names):
        first.setdefault(n, i)
    for p in mesh.data.polygons:
        p.material_index = first[names[p.material_index]]
        p.use_smooth = True


def smooth(mesh):
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = mesh
    if mesh.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p in mesh.data.polygons:
        p.use_smooth = True


def decimate(ob, ratio):
    md = ob.modifiers.new("dec", "DECIMATE")
    md.ratio = ratio
    md.use_collapse_triangulate = True
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_move_to_index(modifier="dec", index=0)
    bpy.ops.object.modifier_apply(modifier="dec")


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def build_rig(table, tripo, height, out_name):
    clear()
    master = donor = None
    meshes = []
    for arch, (f, mapping, acc) in table.items():
        arm, mesh, acts = import_glb(f)
        if master is None:
            master = arm
            # untouched copy of the first CC0 mesh: weight donor for the Tripo bases
            donor = mesh.copy()
            donor.data = mesh.data.copy()
            bpy.context.scene.collection.objects.link(donor)
            zs = [(mesh.matrix_world @ v.co).z for v in mesh.data.vertices]
            author_clips(arm, acts, height / (max(zs) - min(zs)))
        else:
            for a in acts:
                bpy.data.actions.remove(a)
            # same rest pose (checked), re-bind to the master armature
            for b in arm.data.bones:
                d = (b.head_local - master.data.bones[b.name].head_local).length
                if d > 1e-3:
                    print("WARN rest mismatch", arch, b.name, d)
            mw = mesh.matrix_world.copy()
            mesh.parent = master
            mesh.matrix_world = mw
            for md in mesh.modifiers:
                if md.type == "ARMATURE":
                    md.object = master
            bpy.data.objects.remove(arm, do_unlink=True)
        mesh.name = arch
        mesh.data.name = arch
        restyle(mesh, mapping)
        accessories(acc, master, mesh)
        smooth(mesh)
        mesh.name = arch
        meshes.append(mesh)
    for arch, (glb, hfrac, skirt, acc, rule) in tripo.items():
        if not os.path.exists(os.path.join(TRIPO, "models", glb)):
            print("MISSING", arch)
            continue
        t = TB.load_fit(master, donor, os.path.join(TRIPO, "models", glb), hfrac)
        if tris(t) > 6000:
            decimate(t, 5000 / tris(t))
        C, _, _ = TB.face_colors(t)
        h = max((donor.matrix_world @ v.co).z for v in donor.data.vertices)
        TB.apply_slots(t, [rule(c, p.center, h) for c, p in zip(C, t.data.polygons)], get_mat)
        TB.transfer_weights(t, donor, master, skirt)
        t.parent = master
        t.matrix_parent_inverse = master.matrix_world.inverted()
        t.modifiers.new("arm", "ARMATURE").object = master
        t.name = t.data.name = arch
        accessories(acc, master, t)
        smooth(t)
        t.name = arch
        meshes.append(t)
    bpy.data.objects.remove(donor, do_unlink=True)
    for m in meshes:
        print("TRIS", m.name, tris(m))
    # far LOD (<arch>_lod): the same skinned mesh decimated, drawn past ~40 m without shadows
    lods = []
    for mesh in meshes:
        lod = mesh.copy()
        lod.data = mesh.data.copy()
        bpy.context.scene.collection.objects.link(lod)
        lod.name = mesh.name + "_lod"
        lod.data.name = lod.name
        dec = lod.modifiers.new("dec", "DECIMATE")
        dec.ratio = LOD_RATIO
        dec.use_collapse_triangulate = True
        bpy.ops.object.select_all(action="DESELECT")
        lod.select_set(True)
        bpy.context.view_layer.objects.active = lod
        bpy.ops.object.modifier_move_to_index(modifier="dec", index=0)
        bpy.ops.object.modifier_apply(modifier="dec")
        lods.append(lod)
    meshes = meshes + lods
    # limit to 2 bone weights (runtime skinning reads two) and normalise
    for mesh in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        mesh.select_set(True)
        bpy.context.view_layer.objects.active = mesh
        bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=2)
        bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    master.name = "rig"
    bpy.ops.object.select_all(action="DESELECT")
    master.select_set(True)
    for m in meshes:
        m.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(OUT, out_name), export_format="GLB", use_selection=True, export_animation_mode="ACTIONS",
        export_skins=True, export_morph=False, export_yup=True, export_apply=False, export_force_sampling=True,
        export_frame_step=1, export_optimize_animation_size=True, export_def_bones=True, export_materials="EXPORT",
        export_texcoords=False, export_extras=False,
    )
    if RENDER:
        preview(master, meshes, out_name.replace(".glb", "_v2"))


def preview(arm, meshes, tag):
    """Lineup of every archetype in a few clips (copies the meshes under linked-duplicate armatures)."""
    scene = bpy.context.scene
    shots = ["idle", "walk", "run", "walk_back", "walk_carry", "stop", "angry", "talk", "phone", "film", "fall"]
    frame = {"fall": 70, "walk": 6, "run": 4, "walk_back": 20, "walk_carry": 6, "talk": 10, "angry": 8, "film": 12}
    F = 500
    col = bpy.data.collections.new("preview")
    scene.collection.children.link(col)
    for j, m in enumerate(meshes):
        for i, s in enumerate(shots):
            a2 = arm.copy()
            a2.data = arm.data
            col.objects.link(a2)
            a2.location = (i * 3.2, 0, -j * 6.2)
            a2.animation_data_create()
            a2.animation_data.action = None
            t = a2.animation_data.nla_tracks.new()
            t.strips.new(s, F - frame.get(s, 0), bpy.data.actions[s])
            m2 = m.copy()
            col.objects.link(m2)
            m2.parent = a2
            m2.matrix_parent_inverse = m.matrix_parent_inverse
            for md in m2.modifiers:
                if md.type == "ARMATURE":
                    md.object = a2
    arm.hide_render = True
    for m in meshes:
        m.hide_render = True
    scene.frame_set(F)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    n = len(meshes)
    cam.location = ((len(shots) - 1) * 1.6, -34 - n * 3, 2.4 - (n - 1) * 3.1)
    cam.rotation_euler = (math.radians(88), 0, 0)
    cam.data.lens = 32
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x = 1950
    scene.render.resolution_y = 300 + 260 * n
    scene.render.filepath = os.path.join(REVIEW, tag + ".png")
    bpy.ops.render.render(write_still=True)


def build_cart():
    """Istanbul simit cart: red body on two bicycle wheels, glass display box full of simits, small roof."""
    clear()
    P = Part()
    W, D = 1.15, 0.62
    P.add(bm_box((0, 0, 0.72), (W, D, 0.5), 0.08), "x", "c_c0392b")
    P.add(bm_box((0, 0, 0.98), (W + 0.06, D + 0.06, 0.04), 0.2), "x", "c_f1eee6")
    # glass box (frame + panes)
    for x in (-W / 2 + 0.03, W / 2 - 0.03):
        for y in (-D / 2 + 0.03, D / 2 - 0.03):
            P.add(bm_box((x, y, 1.27), (0.04, 0.04, 0.54), 0), "x", "c_f1eee6")
    P.add(bm_box((0, 0, 1.27), (W - 0.06, D - 0.06, 0.52), 0), "x", "c_bfd8dc")
    P.add(bm_box((0, 0, 1.56), (W + 0.04, D + 0.04, 0.05), 0.2), "x", "c_c0392b")
    # stacked simits inside
    for row in range(3):
        for i in range(4):
            P.add(bm_torus((-0.4 + i * 0.27, -0.1 + row * 0.1, 1.06 + row * 0.12), 0.09, 0.03, 10, 5), "x", "c_b9772f")
    # wheels, axle, handles, legs
    for y in (-D / 2 - 0.05, D / 2 + 0.05):
        P.add(bm_cyl((0.15, y, 0.38), 0.36, 0.36, 0.05, 18, Matrix.Rotation(math.pi / 2, 3, "X")), "x", "c_2b2a33")
        P.add(bm_cyl((0.15, y, 0.38), 0.12, 0.12, 0.06, 10, Matrix.Rotation(math.pi / 2, 3, "X")), "x", "c_e2b231")
    for y in (-D / 2 + 0.06, D / 2 - 0.06):
        P.add(bm_box((-W / 2 - 0.35, y, 0.86), (0.7, 0.04, 0.04), 0), "x", "c_3b3d40")
        P.add(bm_box((-W / 2 + 0.08, y, 0.25), (0.04, 0.04, 0.5), 0), "x", "c_3b3d40")
    me = bpy.data.meshes.new("simit_cart")
    P.bm.to_mesh(me)
    for m in P.mats:
        me.materials.append(get_mat(m))
    ob = bpy.data.objects.new("simit_cart", me)
    bpy.context.scene.collection.objects.link(ob)
    # the glass box is see-through-ish: keep it light, the runtime treats c_bfd8dc as glass
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "simit_cart.glb"), export_format="GLB", use_selection=True, export_texcoords=False, export_yup=True)


build_rig(MALE, TRIPO_M, 1.76, "people_m.glb")
build_rig(FEMALE, TRIPO_F, 1.64, "people_f.glb")
build_cart()
print("DONE")
