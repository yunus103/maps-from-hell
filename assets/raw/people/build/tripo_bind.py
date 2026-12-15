# Tripo-generated bases bound to our HumanArmature (used by build_people_v2.py).
# A Tripo GLB (textured, T-pose, ~5k tris) is fitted onto the rig's bind pose (height, arm reach, arm height),
# gets its skin weights from a CC0 donor mesh of the same rig (same T-pose; the rig's bones are FBX stubs, so
# Blender's bone-heat weighting fails on them), and its texture is reduced to flat colour regions: per-face colour,
# k-means, then an archetype rule turns each region into a palette slot (top/top2/bottom/accent/skin/hair) or c_RRGGBB.
import bpy, math
import numpy as np
from mathutils import Matrix, Vector, Quaternion

ARM_BONES = ("Shoulder", "UpperArm", "LowerArm", "Palm", "MiddleHand", "Fingers", "Thumb1", "Thumb2")


def wverts(o):
    mw = o.matrix_world
    return np.array([tuple(mw @ v.co) for v in o.data.vertices])


def bone_head(arm, b):
    return arm.matrix_world @ arm.data.bones[b].head_local


def load_fit(arm, donor, path, height_frac=1.0):
    """Import the Tripo GLB and fit it onto the rig rest pose. Returns the mesh object (world space, unparented)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    t = [o for o in new if o.type == "MESH"][0]
    mw = t.matrix_world.copy()
    t.parent = None
    for o in new:
        if o is not t:
            bpy.data.objects.remove(o, do_unlink=True)
    me = t.data
    me.transform(mw)
    t.matrix_world = Matrix()
    # T-pose: the arms are the widest axis -> X; the toes point to the front -> -Y
    T = np.array([tuple(v.co) for v in me.vertices])
    if np.ptp(T[:, 1]) > np.ptp(T[:, 0]):
        me.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
        T = np.array([tuple(v.co) for v in me.vertices])
    z0, h = T[:, 2].min(), np.ptp(T[:, 2])
    toes = T[T[:, 2] < z0 + 0.03 * h][:, 1].mean()
    shins = T[(T[:, 2] > z0 + 0.1 * h) & (T[:, 2] < z0 + 0.2 * h)][:, 1].mean()
    if toes > shins:
        me.transform(Matrix.Rotation(math.pi, 4, "Z"))
    R = wverts(donor)
    T = np.array([tuple(v.co) for v in me.vertices])
    s = (R[:, 2].max() - R[:, 2].min()) * height_frac / (T[:, 2].max() - T[:, 2].min())
    T = (T - np.array([0, 0, T[:, 2].min()])) * s + np.array([0, 0, R[:, 2].min()])
    T[:, 0] -= (T[:, 0].max() + T[:, 0].min()) / 2
    up = lambda P: P[P[:, 2] > np.percentile(P[:, 2], 30)][:, 1]
    T[:, 1] += np.median(up(R)) - np.median(up(T))
    # arms: stretch past the shoulder so the hands reach the rig's hands, and lift them onto the rig's arm line
    sx = bone_head(arm, "UpperArm.L").x
    reach, reach_ref = np.abs(T[:, 0]).max(), np.abs(R[:, 0]).max()
    armz = np.median(T[np.abs(T[:, 0]) > 0.6 * reach][:, 2])
    armz_ref = np.median(R[np.abs(R[:, 0]) > 0.6 * reach_ref][:, 2])
    ax = np.abs(T[:, 0])
    g = np.clip((bone_head(arm, "Neck").z - T[:, 2]) / 0.15, 0, 1)  # nothing above the neck (ears, cap brims)
    f = np.clip((ax - sx * 0.6) / (sx * 0.8), 0, 1) * g
    k = 1 + ((reach_ref - sx) / (reach - sx) - 1) * g
    T[:, 0] = np.sign(T[:, 0]) * np.where(ax > sx, sx + (ax - sx) * k, ax)
    T[:, 2] += f * (armz_ref - armz)
    for v, p in zip(me.vertices, T):
        v.co = p
    me.update()
    t["armz"] = float(armz_ref)
    return t


def transfer_weights(t, donor, arm, skirt=None):
    """Donor weights by nearest face, then cleanup: no arm weights on the torso below the armpit; optional skirt
    (hem_z, hip_z) blends Body with both upper legs so the hem follows the legs without tearing between them."""
    for g in donor.vertex_groups:
        if g.name not in t.vertex_groups:
            t.vertex_groups.new(name=g.name)
    md = t.modifiers.new("dt", "DATA_TRANSFER")
    md.object = donor
    md.use_vert_data = True
    md.data_types_verts = {"VGROUP_WEIGHTS"}
    md.vert_mapping = "POLYINTERP_NEAREST"
    md.layers_vgroup_select_src = "ALL"
    md.layers_vgroup_select_dst = "NAME"
    bpy.ops.object.select_all(action="DESELECT")
    t.select_set(True)
    bpy.context.view_layer.objects.active = t
    bpy.ops.object.modifier_apply(modifier="dt")
    G = {g.name: g for g in t.vertex_groups}
    sx = bone_head(arm, "UpperArm.L").x
    armpit = t["armz"] - 0.32
    hipx = bone_head(arm, "UpperLeg.L").x
    head_z = bone_head(arm, "Head").z
    neck_z = bone_head(arm, "Neck").z
    for v in t.data.vertices:
        w = {t.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 1e-4}
        x, z = v.co.x, v.co.z
        if abs(x) < sx * 0.7 or (abs(x) < sx * 1.05 and z < armpit):
            moved = sum(val for n, val in w.items() if n.split(".")[0] in ARM_BONES)
            if moved:
                w = {n: val for n, val in w.items() if n.split(".")[0] not in ARM_BONES}
                w["Torso"] = w.get("Torso", 0) + moved
        # ears, cap brims, earlobes: they follow the head only (shoulder weights stretch them into spikes)
        if z > head_z - 0.1 and abs(x) < sx * 1.3:
            w = {"Head": 1.0}
        elif z > neck_z - 0.08 and abs(x) < sx:
            moved = sum(val for n, val in w.items() if n.split(".")[0] in ARM_BONES)
            if moved:
                w = {n: val for n, val in w.items() if n.split(".")[0] not in ARM_BONES}
                w["Head"] = w.get("Head", 0) + moved
        if skirt and skirt[0] < z < skirt[1]:
            d = (skirt[1] - z) / (skirt[1] - skirt[0])
            leg = 0.65 * min(1.0, d * 1.2)
            sL = min(1.0, max(0.0, 0.5 + x / (2 * hipx)))
            w = {"Body": 1 - leg, "UpperLeg.L": leg * sL, "UpperLeg.R": leg * (1 - sL)}
        for g in list(v.groups):
            t.vertex_groups[g.group].remove([v.index])
        for n, val in w.items():
            if val > 1e-4:
                G[n].add([v.index], val, "REPLACE")


def face_colors(t, k=10, seed=1):
    """Per-face texture colour (sRGB 0..1, as stored) and its k-means cluster."""
    me = t.data
    img = None
    for m in me.materials:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                img = n.image
    W, H = img.size
    px = np.empty(W * H * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(H, W, 4)[:, :, :3]
    uv = me.uv_layers.active.data
    cols, areas = [], []
    for p in me.polygons:
        pts = [Vector(uv[li].uv) for li in p.loop_indices]
        c = sum(pts, Vector((0, 0))) / len(pts)
        samples = pts + [c, c] + [(q + c) / 2 for q in pts]
        cols.append(np.mean([px[min(H - 1, max(0, int(q.y * H))), min(W - 1, max(0, int(q.x * W)))] for q in samples], 0))
        areas.append(p.area)
    C, A = np.array(cols), np.array(areas)
    rng = np.random.default_rng(seed)
    cent = C[rng.choice(len(C), k, replace=False)]
    for _ in range(50):
        lab = ((C[:, None, :] - cent[None]) ** 2).sum(2).argmin(1)
        for j in range(k):
            m = lab == j
            if m.any():
                cent[j] = np.average(C[m], axis=0, weights=A[m])
    return C, lab, cent


def hexc(c):
    return "%02x%02x%02x" % tuple(int(round(min(1, max(0, x)) * 255)) for x in c)


def apply_slots(t, slots, get_mat, smooth_iters=2):
    """slots: one slot/material name per face. A few majority passes over face neighbours clean texture speckle."""
    me = t.data
    if smooth_iters:
        e2f = {}
        for p in me.polygons:
            for ek in p.edge_keys:
                e2f.setdefault(ek, []).append(p.index)
        nb = [set() for _ in me.polygons]
        for fs in e2f.values():
            for a in fs:
                nb[a].update(f for f in fs if f != a)
        for _ in range(smooth_iters):
            new = list(slots)
            for i, n in enumerate(nb):
                votes = {}
                for j in n:
                    votes[slots[j]] = votes.get(slots[j], 0) + 1
                if votes and votes.get(slots[i], 0) == 0:
                    best = max(votes, key=votes.get)
                    if votes[best] >= 2:
                        new[i] = best
            slots = new
    names = sorted(set(slots))
    me.materials.clear()
    for n in names:
        me.materials.append(get_mat(n))
    for p, s in zip(me.polygons, slots):
        p.material_index = names.index(s)
        p.use_smooth = True
    for uvl in list(me.uv_layers):
        me.uv_layers.remove(uvl)


# ---------- retarget: Tripo (Mixamo-named) animation onto HumanArmature ----------
# ours <- source. Our spine is Body > Hips > Abdomen > Torso > Neck > Head; Hips stays at rest under Body.
MAP = {
    "Body": "Hips", "Abdomen": "Spine", "Torso": "Spine2", "Neck": "Neck", "Head": "Head",
    "Shoulder.L": "LeftShoulder", "UpperArm.L": "LeftArm", "LowerArm.L": "LeftForeArm", "Palm.L": "LeftHand",
    "Shoulder.R": "RightShoulder", "UpperArm.R": "RightArm", "LowerArm.R": "RightForeArm", "Palm.R": "RightHand",
    "UpperLeg.L": "LeftUpLeg", "LowerLeg.L": "LeftLeg", "UpperLeg.R": "RightUpLeg", "LowerLeg.R": "RightLeg",
}
SPINE = ("Body", "Abdomen", "Torso", "Neck", "Head")
FEET = {"Foot.L": ("LeftFoot", "LowerLeg.L"), "Foot.R": ("RightFoot", "LowerLeg.R")}
# limb directions (head -> this head) used to align the two rest poses
OUR_NEXT = {"Abdomen": "Torso", "Torso": "Neck", "Neck": "Head", "Shoulder.L": "UpperArm.L", "UpperArm.L": "LowerArm.L",
            "LowerArm.L": "Palm.L", "Palm.L": "Fingers.L", "Shoulder.R": "UpperArm.R", "UpperArm.R": "LowerArm.R",
            "LowerArm.R": "Palm.R", "Palm.R": "Fingers.R", "UpperLeg.L": "LowerLeg.L", "UpperLeg.R": "LowerLeg.R"}
SRC_NEXT = {"Spine": "Spine2", "Spine2": "Neck", "Neck": "Head", "LeftShoulder": "LeftArm", "LeftArm": "LeftForeArm",
            "LeftForeArm": "LeftHand", "LeftHand": "LeftHandMiddle1", "RightShoulder": "RightArm", "RightArm": "RightForeArm",
            "RightForeArm": "RightHand", "RightHand": "RightHandMiddle1", "LeftUpLeg": "LeftLeg", "RightUpLeg": "RightLeg",
            "LeftLeg": "LeftFoot", "RightLeg": "RightFoot"}


def import_source(path):
    """Tripo animated GLB -> (armature facing -Y, {clip: action}). Meshes are dropped."""
    before, acts0 = set(bpy.data.objects), set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    src = [o for o in new if o.type == "ARMATURE"][0]
    for o in new:
        if o is not src:
            bpy.data.objects.remove(o, do_unlink=True)
    # turn about Z so the character's left (LeftArm side) is +X, i.e. it faces -Y like our rig
    bpy.context.view_layer.update()
    side = src.matrix_world @ src.data.bones["mixamorig:LeftArm"].head_local - src.matrix_world @ src.data.bones["mixamorig:RightArm"].head_local
    src.matrix_world = Matrix.Rotation(-math.atan2(side.y, side.x), 4, "Z") @ src.matrix_world
    if src.animation_data:
        for t in list(src.animation_data.nla_tracks):
            src.animation_data.nla_tracks.remove(t)
    bpy.context.view_layer.update()
    return src, [a for a in bpy.data.actions if a not in acts0]


def retarget(arm, src, action, name, in_place=True, ground=True, frames=None, upright=0.0):
    """Bake `action` (on src) into a new action `name` on arm. World-space rotation deltas from the source rest pose,
    corrected by the rest-pose limb direction difference; Body takes the hips motion scaled by leg length; feet follow
    the lower legs at the ankle. upright (0..1) takes that much of the spine's rotation out (a calmer lean for the run).
    Returns the action."""
    scene = bpy.context.scene
    P = lambda n: "mixamorig:" + n
    sa = src.matrix_world
    oa = arm.matrix_world
    oa_rot = oa.to_quaternion()

    def s_rest(n):
        return sa @ src.data.bones[P(n)].matrix_local

    def o_rest(n):
        return oa @ arm.data.bones[n].matrix_local

    def o_head(n):
        return oa @ arm.data.bones[n].head_local

    def s_head_rest(n):
        return sa @ src.data.bones[P(n)].head_local

    corr = {}
    for o, s in MAP.items():
        c = Quaternion()
        if o in OUR_NEXT and s in SRC_NEXT:
            do = (o_head(OUR_NEXT[o]) - o_head(o)).normalized()
            ds = (s_head_rest(SRC_NEXT[s]) - s_head_rest(s)).normalized()
            c = do.rotation_difference(ds)
        corr[o] = c
    src_hip_h = s_head_rest("Hips").z - min(s_head_rest("LeftToeBase").z, s_head_rest("RightToeBase").z)
    our_ground = min(o_head("Foot.L").z, o_head("Foot.R").z)
    k = (o_head("Body").z - our_ground) / src_hip_h
    # ankle point: on the lower leg line, at the source ankle's relative height
    ank_frac = (s_head_rest("LeftFoot").z - s_head_rest("LeftToeBase").z) / src_hip_h
    ankle = {f: o_head(f) + Vector((0, 0, ank_frac * (o_head("Body").z - our_ground))) for f in FEET}

    src.animation_data.action = action
    f0, f1 = [int(round(x)) for x in action.frame_range]
    if frames:
        f0, f1 = frames
    order = ["Body", "Abdomen", "Torso", "Neck", "Head", "Shoulder.L", "UpperArm.L", "LowerArm.L", "Palm.L",
             "Shoulder.R", "UpperArm.R", "LowerArm.R", "Palm.R", "UpperLeg.L", "LowerLeg.L", "UpperLeg.R", "LowerLeg.R"]
    # in place: the hips' horizontal position relative to its mean over the clip (Tripo's "stay in place" export
    # still carries a constant offset, and may drift)
    hips = []
    for fr in range(f0, f1 + 1):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        hips.append((sa @ src.pose.bones[P("Hips")].matrix).translation.copy())
    n = len(hips)
    if in_place:
        lin = [hips[0] + (hips[-1] - hips[0]) * (i / max(1, n - 1)) for i in range(n)]
        mean = sum((h - l for h, l in zip(hips, lin)), Vector()) / n
        for i in range(n):
            off = lin[i] + mean - s_head_rest("Hips")
            hips[i] = hips[i] - Vector((off.x, off.y, 0))
    keys = []
    for fi, fr in enumerate(range(f0, f1 + 1)):
        scene.frame_set(fr)
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix()
        bpy.context.view_layer.update()
        sp = {n: sa @ src.pose.bones[P(n)].matrix for n in set(MAP.values()) | {"LeftFoot", "RightFoot"}}
        hip = hips[fi]
        for o in order:
            s = MAP[o]
            dq = sp[s].to_quaternion() @ s_rest(s).to_quaternion().inverted()
            if upright and o in SPINE:
                dq = Quaternion().slerp(dq, 1 - upright)
            wq = dq @ corr[o] @ o_rest(o).to_quaternion()
            pb = arm.pose.bones[o]
            bpy.context.view_layer.update()
            head = pb.matrix.translation.copy()
            if o == "Body":
                d = (hip - s_head_rest("Hips")) * k
                head = (oa.inverted() @ (o_head("Body") + d))
            m = (oa_rot.inverted() @ wq).to_matrix().to_4x4()
            m.translation = head
            pb.matrix = m
        bpy.context.view_layer.update()
        for f, (sf, leg) in FEET.items():
            dq = sp[sf].to_quaternion() @ s_rest(sf).to_quaternion().inverted()
            wq = dq @ o_rest(f).to_quaternion()
            lp = oa @ arm.pose.bones[leg].matrix
            a_pose = lp @ (o_rest(leg).inverted() @ ankle[f])
            fr_rest = o_rest(f)
            l = fr_rest.to_quaternion().inverted() @ (ankle[f] - fr_rest.translation)
            m = (oa_rot.inverted() @ wq).to_matrix().to_4x4()
            m.translation = oa.inverted() @ (a_pose - wq @ l)
            arm.pose.bones[f].matrix = m
        bpy.context.view_layer.update()
        keys.append({pb.name: (pb.location.copy(), pb.rotation_quaternion.copy()) for pb in arm.pose.bones})
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = act
    for i, k_ in enumerate(keys):
        for pb in arm.pose.bones:
            loc, rot = k_[pb.name]
            pb.location, pb.rotation_quaternion = loc, rot
            pb.keyframe_insert("location", frame=i)
            pb.keyframe_insert("rotation_quaternion", frame=i)
    if ground:
        # constant lift so the lowest sole over the clip touches the rig's rest ground
        lo = 1e9
        for i in range(n):
            scene.frame_set(i)
            bpy.context.view_layer.update()
            for f in FEET:
                lo = min(lo, (oa @ arm.pose.bones[f].head).z)
        dz = our_ground - lo
        body = arm.pose.bones["Body"]
        ld = body.bone.matrix_local.to_3x3().inverted() @ (oa.to_3x3().inverted() @ Vector((0, 0, dz)))
        for i, k_ in enumerate(keys):
            body.location = k_["Body"][0] + ld
            body.rotation_quaternion = k_["Body"][1]
            body.keyframe_insert("location", frame=i)
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    return act


def best_loop(src, action, lo, hi):
    """Frame in [lo, hi] whose pose is closest to frame 0 (summed bone rotation angles): cut a long idle there."""
    scene = bpy.context.scene
    src.animation_data.action = action
    def pose(f):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        return [pb.matrix.to_quaternion() for pb in src.pose.bones]
    p0 = pose(int(action.frame_range[0]))
    best, bf = 1e9, hi
    for f in range(lo, hi + 1):
        d = sum(a.rotation_difference(b).angle for a, b in zip(p0, pose(f)))
        if d < best:
            best, bf = d, f
    return bf


def stance_speed(arm, act, fps):
    """Median ground speed (armature world units / s) of the planted foot over a locomotion clip."""
    scene = bpy.context.scene
    arm.animation_data.action = act
    n = int(act.frame_range[1])
    out = []
    for f in ("Foot.L", "Foot.R"):
        pts = []
        for i in range(n + 1):
            scene.frame_set(i)
            bpy.context.view_layer.update()
            pts.append(arm.matrix_world @ arm.pose.bones[f].head)
        z0 = min(p.z for p in pts)
        for a, b in zip(pts, pts[1:]):
            if a.z < z0 + 0.06 and b.z < z0 + 0.06:
                out.append(b.y - a.y)
    arm.animation_data.action = None
    out.sort()
    return out[len(out) // 2] * fps if out else 0.0
