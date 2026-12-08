# Replaces the K_tree mesh in kit.blend with K_tree_v2 (116 leaf cards) from the perf-trees experiment.
# blender -b kit.blend --python swap_tree_v2.py -- <tree_variants.blend>
import sys
import bpy

src = sys.argv[sys.argv.index("--") + 1]
obj = bpy.data.objects["K_tree"]
old = obj.data
with bpy.data.libraries.load(src, link=False) as (d_from, d_to):
    d_to.meshes = ["K_tree_v2"]
new = d_to.meshes[0]
mats = [bpy.data.materials[m.name.split(".")[0]] if m.name.split(".")[0] in bpy.data.materials else m for m in new.materials]
assert [m.name for m in old.materials] == [m.name for m in mats], ([m.name for m in old.materials], [m.name for m in mats])
for i, m in enumerate(mats):
    new.materials[i] = m
old.name = "K_tree_old_orphan"
new.name = "K_tree"
obj.data = new
print("TREE_SWAP", len(old.polygons), "->", len(new.polygons), [m.name for m in new.materials])
bpy.data.meshes.remove(old)
for m in [m for m in bpy.data.materials if m.users == 0 and m.name[-4:-3] == "."]:
    bpy.data.materials.remove(m)
for im in [i for i in bpy.data.images if i.users == 0 and i.name[-4:-3] == "."]:
    bpy.data.images.remove(im)
bpy.ops.wm.save_mainfile()
