"""Blender -b assets/raw/map/kit/kit.blend --python-exit-code 1 -P tools/map/finish_streets.py -- output.glb

Use the shipping module list (including both districts), keeping the authored .blend untouched.
"""
from pathlib import Path
import json
import struct
import sys
import tempfile

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assets/raw/map/kit"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from street_detail import dress
from street_trees import dress_tree
import kit_lib
from kit_modules import balcony, cumba, shop, GF, FH


def contact(me):
    # Paint a soft band under cornices, around the street-level plinth and inside
    # reveals. Vertex colours survive batching and cost no texture reads on phones.
    col = me.color_attributes["Col"]
    assert col.domain == "CORNER"
    rgba = np.empty((len(me.loops), 4), np.float32)
    col.data.foreach_get("color", rgba.ravel())
    pos = np.empty((len(me.vertices), 3), np.float32)
    me.vertices.foreach_get("co", pos.ravel())
    idx = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", idx)
    x, y, z = pos[idx].T
    # Both street-facing planes on corner lots. Leave side/rear walls alone.
    d = np.minimum(x, y) if me.name.startswith("K_corner") else y
    recess = np.clip(d / .15, 0, 1) * np.clip((.45 - d) / .2, 0, 1)
    below = (GF - z + .1) % FH
    cornice = np.clip(1 - below / .65, 0, 1) * (z > GF - .6) * (d >= -.01)
    foot = np.clip(1 - np.maximum(z, 0) / .85, 0, 1)
    weight = (.22 * recess + .17 * cornice + .20 * foot)[:, None]
    rgba[:, :3] *= 1 - weight * np.array([1, .92, .76])
    # The glTF exporter stores normalized ushort colours. Avoid coding sub-visible noise.
    rgba[:, :3] = np.round(rgba[:, :3] * 255) / 255
    col.data.foreach_set("color", rgba.ravel())


def read_glb(path):
    with path.open("rb") as f:
        n = struct.unpack("<4I", f.read(16))[3]
        f.read(4)
        return json.loads(f.read(n))


target = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
original = read_glb(ROOT / "public/map/kit.glb")
# The source images are untracked and shared by every branch. Point only this
# Blender session at fresh atlases and keep the originals on disk untouched.
scratch = tempfile.TemporaryDirectory()
textures = Path(scratch.name)
kit_lib.build_palette(str(textures / "kit_palette.png"), str(textures / "kit_palette_emit.png"))
for filename in ("kit_palette.png", "kit_palette_emit.png"):
    image = bpy.data.images[filename]
    image.filepath = str(textures / filename)
    image.reload()
names = sorted(n["name"] for n in original["nodes"])
kit_lib.MAT.update({m: bpy.data.materials[m] for m in ("M_kit", "M_signs", "M_shadow", "M_kit2")})
changed = {
    # These two high-frequency fronts account for most of the waterfront rows.
    "K_shop_w6_cayocagi": shop("cayocagi", name="cayocagi", canvas=False),
    "K_shop_w8_lokanta": shop("lokanta", name="lokanta", canvas=False),
    "K_cumba_b": cumba(3, .9, .38, 1, 3),
    "K_cumba_c": cumba(3, .9, .38, 2, 3),
    "K_balcony_w3_a": balcony(3, 1, 0),
    "K_balcony_w4_c": balcony(4, 1.1, 2),
}
# Use a clean scene, so none of the kit's preview instances get exported.
scene = bpy.data.scenes.new("Street export")
preview = bpy.context.window.scene
bpy.context.window.scene = scene
for name in names:
    ob = bpy.data.collections[name].objects[0]
    if name in changed:
        ob.data = kit_lib.to_mesh(changed[name], name)
    if name.startswith(("K_facade_", "K_ground_", "K_corner_")):
        contact(ob.data)
    dress(ob, name)
    dress_tree(ob, name)
    scene.collection.objects.link(ob)
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(filepath=str(target), export_format="GLB", use_active_scene=True,
    export_apply=True, export_vertex_color="ACTIVE", export_image_format="WEBP", export_image_quality=90,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
    export_draco_position_quantization=14, export_draco_normal_quantization=10,
    export_draco_texcoord_quantization=12, export_draco_color_quantization=8)
result = read_glb(target)
assert sorted(n["name"] for n in result["nodes"]) == names
print("Verified", len(names), "modules")
if "--editable" in sys.argv:
    # Restore the kit's authored lineup scenes. The export-only scene would
    # show all 877 modules stacked at their local origins.
    bpy.context.window.scene = preview
    bpy.data.scenes.remove(scene)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(target.with_suffix(".blend")))
scratch.cleanup()
