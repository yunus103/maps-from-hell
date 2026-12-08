# Re-exports only public/map/kit.glb, exactly as tools/map/export_city.py export_kit() does, for the modules already
# in public/map/city_layout.json (no layout / city / tile files are touched).
# blender -b assets/raw/map/city/city_dressed.blend --python-exit-code 1 --python assets/raw/map/kit/export_kit_only.py
import json
import os
import bpy

ROOT = "C:/PROJECTS/maps-from-hell"
OUT = ROOT + "/public/map/kit.glb"
names = sorted(json.load(open(ROOT + "/public/map/city_layout.json", encoding="utf-8"))["modules"])
DRACO = dict(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
             export_draco_position_quantization=14, export_draco_normal_quantization=10,
             export_draco_texcoord_quantization=12, export_draco_color_quantization=8)
tmp = bpy.data.collections.new("_KIT_EXPORT")
bpy.context.scene.collection.children.link(tmp)
objs = []
for n in names:
    src = bpy.data.collections[n].objects[0]
    tmp.objects.link(src)
    objs.append(src)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_materials="EXPORT", export_cameras=False, export_lights=False, export_texcoords=True,
                          export_normals=True, export_vertex_color="ACTIVE", export_image_format="WEBP",
                          export_image_quality=90, **DRACO)
print("KIT_EXPORTED", len(objs), "modules,", os.path.getsize(OUT), "bytes")
