"""Blender -b --factory-startup --python-exit-code 1 -P tools/vehicles/street_car.py -- sedan OUTPUT_DIRECTORY"""
import math
import json
import struct
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path
import sys
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assets/raw/vehicles/remake"))
import finish_min as kit

vid = kit.VID
out = Path(kit.ARGS[1]).resolve()
out.mkdir(parents=True, exist_ok=True)


def wheel(ob, spec, material):
    # Revolve a rounded sidewall and recessed steel rim about the existing X pivot.
    # All surfaces use one vertex-colour batch per wheel, including bolts and vents.
    r = spec["r"]
    half = max(.18 * r, (spec["xo"] - spec["xi"]) / 2)
    side = spec["sx"]
    rim = {"sedan": .585, "van": .56, "taxi": .64, "muscle": .70, "esuv": .72}.get(vid, .62)
    vertices, faces, colours, smooth = [], [], [], []

    def band(profile, segments=40, offset=(0, 0)):
        last = []
        for depth, radius, tone, rounded in profile:
            ring = []
            for i in range(segments if radius else 1):
                a = math.tau * i / segments
                ring.append(len(vertices))
                vertices.append((side * depth * half, r * (offset[0] + radius * math.cos(a)),
                                 r * (offset[1] + radius * math.sin(a))))
            if last:
                for i in range(segments):
                    j = (i + 1) % segments
                    face = list(dict.fromkeys([last[i % len(last)], last[j % len(last)],
                                               ring[j % len(ring)], ring[i % len(ring)]]))
                    faces.append(face if side > 0 else face[::-1])
                    colours.extend([(tone * .96, tone, tone * 1.04, 1)] * len(face))
                    smooth.append(rounded)
            last = ring

    sport = vid in ("muscle", "esuv")
    band([(-.92, 0, 0, False), (-.92, .86, .016, False), (-.82, .97, .024, True),
          (-.68, 1, .022, True), (.68, 1, .015, True), (.84, .974, .024, True),
          (.99, .89, .034, True), (1.02, .84, .027, True), (1, rim + .036, .022, True),
          (.94, rim, .012, True), (1, rim, .24, False), (1.015, rim - .035, .65, True),
          (.90, rim - .08, .35, True), (.84, rim - .10, .045 if sport else .13, True),
          (.91, .27, .068 if sport else .42, True),
          (1.01, .21, .55, True), (1.02, .17, .10, False), (1.07, .14, .25, True),
          (1.07, 0, .35, False)])
    if sport:
        count = 5 if vid == "muscle" else 10
        for i in range(count):
            a = i * math.tau / count
            k = len(vertices)
            for depth in (.85, 1.015):
                for radius, da in [(.19,-.29), (rim-.05,-.11), (rim-.05,.11), (.19,.29)]:
                    angle = a + da * 5/count + (.18 * radius if vid == "esuv" else 0)
                    vertices.append((side * depth * half, r * radius * math.cos(angle), r * radius * math.sin(angle)))
            for face in [(4,5,6,7), (0,1,5,4), (2,3,7,6), (1,2,6,5)]:
                faces.append([k + j for j in (face if side > 0 else face[::-1])])
                tone = (.58 if vid == "muscle" else .36) if face[0] == 4 else .12
                colours.extend([(tone, tone, tone * 1.04, 1)] * 4)
                smooth.append(False)
    vents = [] if sport else [(12, rim - .19, .057, .922, .028)]
    for count, orbit, size, depth, tone in vents + [(5, .215, .026, 1.055, .16)]:
        for i in range(count):
            a = i * math.tau / count
            band([(depth - .09, size, 0, False), (depth, size, .12, False),
                  (depth, 0, tone, False)], 7, (orbit * math.cos(a), orbit * math.sin(a)))
    mesh = bpy.data.meshes.new(ob.name + "_rim")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    mesh.polygons.foreach_set("use_smooth", smooth)
    attr = mesh.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    attr.data.foreach_set("color", np.array(colours, np.float32).ravel())
    mesh.color_attributes.active_color = attr
    mesh.update()
    ob.data = mesh


def liners(specs, material):
    # A fixed inner arch behind each turning wheel. Extend the lip over the
    # irregular Tripo cut on vehicles with a tight arch.
    verts, faces = [], []
    for spec in specs:
        x, y, z = spec["hub"]
        r, side = spec["r"], spec["sx"]
        lip = {"van": .055, "esuv": .047}.get(vid, -.015)
        extension = .37 if vid == "taxi" else .28
        for i in range(33):
            a = -extension + (math.pi + 2*extension) * i / 32
            outer = spec["xo"] + lip - .032 * math.cos(a)**4
            inner, rim = 1.01, 1.085
            if vid == "sedan":
                outer = .917 if y < 0 else .909 + .021 * math.cos(a)**2
                if y < 0:
                    outer -= .044 * min(1, max(0, (.18-math.sin(a))/.36))
                inner, rim = .985, 1.063
            elif vid == "taxi":
                # The bottom of the original yellow arch wraps behind the tyre.
                outer = (.969 if y < 0 else .974) - .010 * math.cos(a)**6
                outer -= .07 * max(0, (-math.sin(a) - .23) / .14)
                inner, rim = .958, 1.073
            elif vid == "muscle":
                outer = (1.008 if y < 0 else 1.054) - .067 * math.cos(a)**4
                inner, rim = .982, 1.061
            for depth, radius in [(spec["xi"]-.07, 1.17), (spec["xi"]-.07, 1.01),
                                  (outer, inner), (outer, rim), (outer-.09, 1.14)]:
                verts.append((side * depth, y + radius * r * math.cos(a), z + radius * r * math.sin(a)))
            if i:
                for j in range(len(verts)-5, len(verts)-1):
                    face = (j-5, j-4, j+1, j)
                    faces.append(face if side > 0 else face[::-1])
        # Close the wheel well on the chassis side.
        base = len(verts)
        verts.append((side*(spec["xi"]-.07), y, z))
        for j in range(32):
            p = base - 33 * 5 + 1 + 5*j
            faces.append((base, p, p+5) if side > 0 else (base, p+5, p))
    mesh = bpy.data.meshes.new("liners")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    attr = mesh.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", np.tile(np.array([.014, .016, .021, 1], np.float32), len(verts)))
    mesh.color_attributes.active_color = attr
    mesh.update()
    ob = bpy.data.objects.new("liners", mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def hd_meshes(body, specs, img, rubber):
    """Read the unwelded HD tuples. The wheel cut uses the same pivots as the game."""
    data = Path(kit.SRC).read_bytes()
    size, = struct.unpack_from("<I", data, 12)
    doc = json.loads(data[20:20+size])
    primitive, = doc["meshes"][0]["primitives"]
    def read(index, width, dtype="<f4"):
        acc = doc["accessors"][index]
        view = doc["bufferViews"][acc["bufferView"]]
        assert acc["componentType"] == (5126 if dtype == "<f4" else 5125)
        assert view.get("byteStride", 4*width) == 4*width
        offset = 28+size+view.get("byteOffset", 0)+acc.get("byteOffset", 0)
        return np.frombuffer(data, dtype, acc["count"]*width, offset).reshape(-1, width)

    attrs = primitive["attributes"]
    pos = read(attrs["POSITION"], 3) * kit.C["length"]
    normal = read(attrs["NORMAL"], 3)
    uv = read(attrs["TEXCOORD_0"], 2)
    faces = read(primitive["indices"], 1, "<u4").reshape(-1, 3)
    assert np.allclose(pos.min(0) + pos.max(0), [0, pos[:, 1].max(), 0], atol=.001)
    # Source paint is yellow. Preserve contrast against black trim during
    # simplification even where both share a continuous UV island.
    w, h = img.size
    cols = np.clip((uv[:, 0]*w).astype(np.int32), 0, w-1)
    rows = np.clip((uv[:, 1]*h).astype(np.int32), 0, h-1)
    red, blue = kit.pixels(img)[h-1-rows, cols][:, (0, 2)].T
    def srgb(c):
        return np.where(c <= .0031308, 12.92*c, 1.055*np.maximum(c, 0)**(1/2.4)-.055)
    tone = np.maximum(srgb(red)-srgb(blue), 0).astype(np.float32)
    attributes = np.column_stack((normal, uv, tone))

    # Keep the original motorcycle tyres and hub textures. For cars only
    # the pivot is reused, with a separate, fully closed wheel on each axle.
    wheels = []
    bike = kit.C["two_wheels"]
    for spec in specs:
        _, y, z = spec["hub"]
        radial = np.hypot(pos[:, 1]-z, pos[:, 2]+y)
        inside = (np.abs(pos[:, 0]) < spec["xo"] if bike else
                  pos[:, 0]*spec["sx"] > spec["xi"]-.09)
        radius = spec["r"]+.01
        if vid == "taxi":
            radius = spec["r"] * 1.037
        if bike:
            # Keep the fixed front fork, mudguard and casing off the spinning
            # mesh. The narrow tyre passes close to the inside of the fork.
            inside &= (tone < .17) & (radial < spec["r"] + .003)
            if y < 0:
                fork = (pos[:, 1] > z+.035) & (np.abs(pos[:, 2]+y+.42*(pos[:, 1]-z)) < .043)
                inside &= ~(fork & (np.abs(pos[:, 0]) > .066))
        cut = (inside & (radial < radius))[faces].all(axis=1)
        if vid == "taxi":
            # Place the irregular boundary behind the lip. Removing whole
            # crossing faces here would leave notches in the bumper.
            edge = np.unique(faces[~cut & (radial[faces] < radius).any(axis=1)])
            edge = edge[inside[edge] & (radial[edge] < radius) & (radial[edge] > .8*spec["r"])]
            centre = np.array([z, -y])
            pos[edge, 1:] = centre + (pos[edge, 1:] - centre) * (radius/radial[edge, None])
        assert cut.any(), spec["name"]
        ob = bpy.data.objects.new(spec["name"], bpy.data.meshes.new(spec["name"]))
        bpy.context.scene.collection.objects.link(ob)
        ob.location = spec["hub"]
        if bike:
            hd_part(ob, pos, attributes, faces[cut], 5500, spec["r"])
        else:
            wheel(ob, spec, rubber)
        wheels.append(ob)
        faces = faces[~cut]
    hd_part(body, pos, attributes, faces, 46000 if bike else 54000)
    return wheels


def hd_part(obj, pos, attributes, faces, target, tyre_radius=None):
    normal, uv = attributes[:, :3], attributes[:, 3:5]
    with TemporaryDirectory() as tmp:
        stream, result = Path(tmp)/"source.bin", Path(tmp)/"triangles.bin"
        with stream.open("wb") as file:
            pos.tofile(file)
            attributes.tofile(file)
            faces.tofile(file)
        subprocess.run(["node", str(Path(__file__).with_name("simplify_vehicle.mjs")),
                        str(stream), str(result), str(len(pos)), str(target), vid, obj.name], check=True)
        faces = np.fromfile(result, "<u4").reshape(-1, 3)
    assert target*.95 <= len(faces) <= target, len(faces)
    indices, remap = np.unique(faces.ravel(), return_inverse=True)
    # glTF +Y up to Blender +Z up. UV origin changes once, with no reprojection.
    def z_up(a):
        v = a[indices][:, [0, 2, 1]]
        v[:, 1] *= -1
        return v
    me = bpy.data.meshes.new(vid + "_" + obj.name + "_hd")
    local = z_up(pos) - np.array(obj.location, dtype=np.float32)
    triangles = remap.reshape(-1, 3)
    normals = z_up(normal)
    texcoords = uv[faces.ravel()]
    if tyre_radius:
        # The scooter tyre and fixed mudguard share a strip of faces. Back
        # the cut from inside with a double-sided annulus, leaving spokes
        # open. Sample rubber from the underside on the existing atlas.
        count = 48
        angle = np.arange(count) * math.tau / count
        strip = np.column_stack((np.zeros(count), np.cos(angle), np.sin(angle)))
        i = np.arange(count) + len(local)
        j = np.roll(i, -1)
        extra = np.vstack((np.column_stack((i, i+count, j)), np.column_stack((j, i+count, j+count))))
        rubber_uv = uv[indices[local[:, 2].argmin()]]
        local = np.vstack((local, strip*.68*tyre_radius, strip*.95*tyre_radius))
        normals = np.vstack((normals, np.tile([1., 0., 0.], (count*2, 1))))
        triangles = np.vstack((triangles, extra))
        texcoords = np.vstack((texcoords, np.tile(rubber_uv, (extra.size, 1))))
    me.from_pydata(local.tolist(), [], triangles.tolist())
    me.polygons.foreach_set("use_smooth", np.ones(len(triangles), dtype=bool))
    texcoords[:, 1] = 1-texcoords[:, 1]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", texcoords.ravel())
    me.update()
    me.normals_split_custom_set_from_vertices(normals.tolist())
    obj.data = me
    kit.white_colors(obj)


def surface(img, samples):
    # Neutralise only the yellow studio paint. Reserve alpha for the colour mask.
    # RGB remains opaque even on glass and tyres. A nonzero floor avoids transparent
    # pixel optimisation in encoders. The shader reverses this bias.
    assert tuple(img.size) == (4096, 4096), tuple(img.size)
    px = kit.pixels(img)
    h, s, v = kit.hsv(px)
    hs, ss, vs = kit.hsv(samples)
    good = (hs > .07) & (hs < .19) & (ss > .35) & (vs > .30)
    hue = np.median(hs[good])
    lum = np.array([.2126, .7152, .0722], np.float32)
    gain = .87 / np.median(samples[good] @ lum)
    mask = np.clip((.054 - np.abs(h - hue)) / .025, 0, 1)
    mask *= np.clip((s - .12) / .26, 0, 1) * np.clip((v - .04) / .18, 0, 1)
    grey = np.minimum(1, (px @ lum) * gain)
    neutral = np.clip(mask * 3, 0, 1)[..., None]
    rgb = px * (1 - neutral) + grey[..., None] * neutral
    packed = bpy.data.images.new("coat_sedan" if vid == "sedan" else "coat_hd", *img.size, alpha=True)
    packed.alpha_mode = "CHANNEL_PACKED"
    packed.pixels.foreach_set(np.dstack((rgb, .125 + .875 * mask)).astype(np.float32).ravel())
    packed.pack()
    mat = bpy.data.materials.new("paint")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = packed
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    return mat


def taxi_sign(body):
    # The light box is fused to the HD roof. Split at its foot without
    # deleting any faces or changing the UVs, normals or socket coordinates.
    kit.select_only(body)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    faces = body.data.polygons
    centers = np.empty((len(faces), 3), np.float32)
    faces.foreach_get("center", centers.ravel())
    mask = centers[:, 2] > 1.59
    assert 10 < mask.sum() < 2500
    faces.foreach_set("select", mask)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    sign, = [o for o in bpy.context.selected_objects if o != body]
    sign.name = sign.data.name = "roof_sign"
    return sign


def fit_rider(rider):
    # The donor was posed for the scripted bike. Flatten two pointed folds
    # in the trousers and seat the hips and rest the soles on the footboard.
    world = rider.matrix_world
    local = world.inverted()
    for v in rider.data.vertices:
        p = world @ v.co
        if .81 < p.z < 1.01 and abs(p.x) > .1 and p.y < .08:
            p.z -= .98 * max(0, p.z - .88) * min(1, (.08 - p.y) / .11)
        boot = min(1, max(0, (.78 - p.z) / .23))
        p.z -= .056 * boot
        p.y -= .018 * boot
        hip = min(1, max(0, (p.y + .02) / .16))
        p.z -= .036 * hip * max(0, 1 - abs(p.z - .87) / .23)
        v.co = local @ p
    rider.data.update()


def save_editable(path):
    # The game's shader interprets alpha as a paint mask. Mirror that in Blender
    # after the glTF export so the editable files open with opaque stock paint.
    mat = bpy.data.materials["paint"]
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = bsdf.inputs["Base Color"].links[0].from_node
    nt.links.remove(bsdf.inputs["Alpha"].links[0])
    bsdf.inputs["Alpha"].default_value = 1
    tex.location = (-960, 300)
    scale = nt.nodes.new("ShaderNodeMapRange")
    scale.location = (-640, 0)
    scale.inputs["From Min"].default_value = .125
    nt.links.new(tex.outputs["Alpha"], scale.inputs["Value"])
    tint = nt.nodes.new("ShaderNodeMixRGB")
    tint.location = (-420, 300)
    tint.blend_type = "MULTIPLY"
    tint.label = "Body paint"
    c = kit.STOCK[vid]
    tint.inputs[2].default_value = [(((c >> k & 255) / 255 + .055) / 1.055) ** 2.4 for k in (16, 8, 0)] + [1]
    nt.links.new(scale.outputs[0], tint.inputs[0])
    nt.links.new(tex.outputs["Color"], tint.inputs[1])
    nt.links.new(tint.outputs[0], bsdf.inputs["Base Color"])
    if "wheel" in bpy.data.materials:
        rubber = bpy.data.materials["wheel"]
        rubber.use_nodes = True
        nodes = rubber.node_tree
        col = nodes.nodes.new("ShaderNodeVertexColor")
        col.layer_name = "Col"
        nodes.links.new(col.outputs["Color"], nodes.nodes.get("Principled BSDF").inputs["Base Color"])
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


def main():
    body = kit.import_body()
    img = kit.base_image(body)
    specs = kit.find_wheels(body)
    bike = kit.C["two_wheels"]
    rubber = bpy.data.materials.new("wheel")
    rubber.diffuse_color = (1, 1, 1, 1)
    rubber.roughness = .58
    wheels = hd_meshes(body, specs, img, rubber)
    samples = kit.face_samples(body.data, kit.pixels(img))
    paint = surface(img, samples)
    for obj in [body] + (wheels if bike else []):
        obj.data.materials.clear()
        obj.data.materials.append(paint)
    # Replacing wheel data does not immediately refresh matrix_world.
    bpy.context.view_layer.update()
    zmin = min((o.matrix_world @ v.co).z for o in wheels for v in o.data.vertices)
    assert abs(zmin) < .002, zmin
    # Keep the original rack datum. Vertex density changes the roof median.
    kit.C["roof_y"] = {"sedan": .38839859, "esuv": .3556, "muscle": .1955}.get(vid, kit.C["roof_y"])
    # Dark trim along the boot lid confuses the automatic rear glass estimate.
    if vid in ("taxi", "muscle"):
        kit.C["rear"] = [0, 1.38 if vid == "taxi" else 1.244]
    for obj in [body] + wheels:
        obj.location.z -= zmin
    bpy.context.view_layer.update()
    sockets = kit.sockets(body, samples)
    extras = kit.donors(sockets)
    if bike:
        fit_rider(next(o for o in extras if o.name == "rider"))
    if not bike:
        extras.append(liners(specs, rubber))
    if vid == "taxi":
        extras.append(taxi_sign(body))
    for obj in extras:
        if obj.type == "MESH" and not obj.data.color_attributes:
            kit.white_colors(obj)
    # Collapse can leave a duplicate triangle. Validate before saving the editable copy too.
    for obj in [body] + wheels + extras:
        if obj.type == "MESH":
            obj.data.validate()
    path = out / (vid + ".glb")
    kit.export([body] + wheels + sockets + extras, str(path), quality=95, uv_bits=16, position_bits=16)
    # Linking alpha is how Blender includes the fourth channel in the WebP.
    # It's data, not coverage. Keep raw viewers and shadow passes opaque.
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+size])
    coat, = [m for m in doc["materials"] if m["name"] == "paint"]
    coat.pop("alphaMode", None)
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    path.write_bytes(data[:8] + struct.pack("<II", len(data) + len(meta) - size, len(meta))
                     + b"JSON" + meta + data[20+size:])
    save_editable(out / (vid + ".blend"))


if __name__ == "__main__":
    main()
