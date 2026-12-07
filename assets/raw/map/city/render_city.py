# Review renders of the dressed city -> assets/raw/map/review/city/ (same cameras as every map stage,
# review/cameras.py; nothing is saved to the .blend). Game-like light: warm sun, sky gradient + hemisphere fill,
# EEVEE AO, mild distance fog (mist pass in the compositor), the sea plane, and D's skyline for the far shore.
#   blender --background assets/raw/map/city/city_dressed.blend --python assets/raw/map/city/render_city.py [-- names]
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
REVIEW = os.path.normpath(os.path.join(HERE, "..", "review"))
sys.path.insert(0, REVIEW)
import cameras  # noqa: E402

OUT = os.path.join(REVIEW, "city")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
sc = bpy.context.scene
FOG = (0.80, 0.86, 0.92)


def srgb(h):
    c = [((h >> s) & 255) / 255 for s in (16, 8, 0)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def world():
    w = bpy.data.worlds.new("city_review")
    nt = w.node_tree
    nt.nodes.clear()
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
        mx.inputs[6].default_value = (*srgb(ca), 1)
        mx.inputs[7].default_value = (*srgb(cb), 1)
        nt.links.new(mr.outputs["Result"], mx.inputs[0])
        return mx.outputs[2]
    sky = ramp(0.0, 0.45, 0xe6dcc8, 0x5f9cd4)
    hemi = ramp(-0.4, 0.4, 0x9c8466, 0xcddff0)
    b_cam = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(sky, b_cam.inputs["Color"])
    b_light = nt.nodes.new("ShaderNodeBackground")
    b_light.inputs["Strength"].default_value = 0.55
    nt.links.new(hemi, b_light.inputs["Color"])
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(b_light.outputs[0], mix.inputs[1])
    nt.links.new(b_cam.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    w.mist_settings.start = 70
    w.mist_settings.depth = 900
    w.mist_settings.falloff = "QUADRATIC"
    return w


def setup():
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "None"
    ee = sc.eevee
    for attr, val in (("taa_render_samples", 32), ("use_raytracing", False), ("use_shadows", True),
                      ("use_gtao", True), ("gtao_distance", 1.2), ("shadow_resolution_scale", 1.0)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    sc.world = world()
    ld = bpy.data.lights.new("city_sun", "SUN")
    ld.energy = 2.6
    ld.color = srgb(0xfff0d6)
    ld.angle = math.radians(1.0)
    sun = bpy.data.objects.new("city_sun", ld)
    d = Vector((-0.45, 0.55, 0.85)).normalized()
    sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(sun)
    # sea
    w0 = bpy.data.objects.get("W_0")
    if w0:
        m = bpy.data.materials.new("review_sea")
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*srgb(0x2a8ec4), 1)
        b.inputs["Roughness"].default_value = 0.12
        w0.data.materials.clear()
        w0.data.materials.append(m)
        w0.hide_render = False
    # D's skyline (far shore) for honest vistas
    for f in ("skyline.glb", "skyline_mid.glb"):
        p = os.path.join(ROOT, "public", "map", f)
        if os.path.exists(p):
            try:
                bpy.ops.import_scene.gltf(filepath=p)
            except Exception as ex:
                print("skyline import failed", f, ex)
    # mild distance fog through the mist pass
    vl = sc.view_layers[0]
    vl.use_pass_mist = True
    try:
        ng = bpy.data.node_groups.new("review_fog", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl = ng.nodes.new("CompositorNodeRLayers")
        mix = ng.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mx = ng.nodes.new("ShaderNodeMath")
        mx.operation = "MULTIPLY"
        mx.inputs[1].default_value = 0.55
        ng.links.new(rl.outputs["Mist"], mx.inputs[0])
        ng.links.new(mx.outputs[0], mix.inputs[0])
        ng.links.new(rl.outputs["Image"], mix.inputs[6])
        mix.inputs[7].default_value = (*FOG, 1)
        go = ng.nodes.new("NodeGroupOutput")
        ng.links.new(mix.outputs[2], go.inputs[0])
        sc.compositing_node_group = ng
        sc.render.use_compositing = True
        print("fog: compositor mist")
    except Exception as ex:
        print("fog disabled:", ex)


def main():
    setup()
    os.makedirs(OUT, exist_ok=True)
    for name, loc, target, ortho in cameras.CAMERAS:
        if name == "overview_legend" or (ARGS and name not in ARGS):
            continue
        cameras._camera(sc, name, loc, target, ortho)
        sc.render.use_compositing = not ortho  # no fog on the top-down overview
        sc.render.resolution_x, sc.render.resolution_y = (1400, 1400) if ortho else (1600, 900)
        sc.render.resolution_percentage = 100
        cam = sc.camera.data
        if cam.type == "PERSP" and name in cameras.FOV:   # per-view FOV (chase-camera views)
            cam.angle_y = math.radians(cameras.FOV[name])
        sc.render.filepath = os.path.join(OUT, name + cameras.SUFFIX + ".png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", sc.render.filepath)


if __name__ == "__main__":   # tools/map/render_mural.py imports setup() only
    main()
