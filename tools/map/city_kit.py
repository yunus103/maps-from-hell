"""Build the common architecture kit from the undressed source modules.

Blender -b assets/raw/map/kit/kit.blend --python-exit-code 1 -P tools/map/city_kit.py -- output.glb --editable
"""
import json
from pathlib import Path
import re
import struct
import sys
import tempfile

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'assets/raw/map/kit'), str(Path(__file__).parent)]
import kit_lib as lib
from kit_modules import balcony, cumba, FH, WXC, p_wire_span, p_wire_wall, p_dress_ground, p_dress_floor
from luleci import House, append, atlas, bake
from street_trees import dress_tree
from street_detail import dress
from city_facades import facade
from city_ground import ground_floor
from city_props import BUILDERS as PAVEMENT, pavement_piece

# One colour family per lot, including corner returns and independently placed
# ground floors. Keep it close to the corresponding lower-detail stand-in.
FINISH = {
    'coral': ('terra', 'walnut'), 'mustard': ('saffron', 'walnut'),
    'turquoise': ('jade', 'cherry'), 'mint': ('mintwash', 'petrol'),
    'pink': ('peach', 'cherry'), 'cream': ('bone', 'walnut'),
    'lilac': ('mauve', 'cherry'), 'sky': ('skywash', 'petrol')
}


def joinery(g, name):
    if name.startswith('K_cumba_'):
        w, d, chamfer, floors, lights, wood = {
            'a': (2.8, .85, .12, 1, 3, 'walnut'),
            'b': (3., .9, .38, 1, 3, 'cherry'),
            'c': (3., .9, .38, 2, 3, 'walnut'),
            'd': (1.9, .75, 0, 1, 2, 'petrol')
        }[name[-1]]
        append(g, cumba(w,d,chamfer,floors,lights), replace={
            lib.SW['wood_mid'][0]: wood, lib.SW['wood_dark'][0]: 'deep',
            lib.SW['wood_light'][0]: 'honey'})
        half = w/2-chamfer
        for floor in range(floors):
            z = floor*FH
            for side in (-1,1):
                x = side*(half-.065)
                g.box(x-.055,x+.055,-d-.065,-d+.01,z,z+2.85,wood,skip=('back',))
            for j in range(4):
                low = z+.19+j*.15
                g.box(-half+.12,half-.12,-d-.047,-d-.026,low,low+.137,wood,
                      shade=1.06 if j%2 else .91,skip=('back','bottom','left','right'))
            g.mould(-half,half,z+.03,z+.18,d+.09,wood)
    else:
        w,d,extras = {'a':(3.,1.,0),'b':(3.,1.,1),'c':(4.,1.1,2)}[name[-1]]
        append(g,balcony(w,d,extras))
        g.box(-w/2-.02,w/2+.02,-d-.035,-d+.065,.97,1.045,
              'walnut' if extras!=1 else 'petrol',skip=('bottom',))
        for x in (-w/2+.04,w/2-.04):
            g.cyl(x,-d+.035,0,1.09,.045,6,'metal')
            g.sphere((x,-d+.035,1.12),.058,6,3,'brass')


def generate(name):
    if name in PAVEMENT:
        return pavement_piece(name)
    # Keep the same deterministic placement of clips, cables and window
    # accessories, including wires embedded in the dressing modules.
    if name == 'K_wire_wall_8':
        return p_wire_wall()
    if name.startswith('K_wire_span_'):
        args = {'10': (10., 3, 0., 0), '10_b': (10., 4, 1.2, 1), '14': (14., 3, 0., 2)}
        return p_wire_span(*args[name.removeprefix('K_wire_span_')])
    dress_name = re.fullmatch(r'K_dress_(floor|floor_alt|ground)_w([468])_([abc])', name)
    if dress_name:
        kind, w, var = dress_name.groups()
        width = int(w)
        if kind == 'ground':
            return p_dress_ground(width, var)
        return p_dress_floor(width, var, WXC[width] if kind == 'floor_alt' else None)
    g = House(ao=True)
    wall,wood = next((pair for key,pair in FINISH.items() if '_'+key in name), ('bone','walnut'))
    if name.startswith(('K_facade_w','K_corner_w')):
        facade(name,g,wall,wood)
    elif name.startswith(('K_ground_', 'K_shop_w')) and not name.endswith('_mechanic'):
        ground_floor(name,g,wall,wood)
    elif name.startswith(('K_cumba_','K_balcony_')):
        joinery(g,name)
    else:
        return None
    assert g.f, name
    return g


def data(path):
    with path.open('rb') as f:
        f.seek(12)
        n,kind=struct.unpack('<II',f.read(8))
        assert kind==0x4e4f534a
        return json.loads(f.read(n))


def export(target, tmp):
    ref=data(ROOT/'public/map/kit.glb')
    # The live district tiles also reference a workshop and three freestanding
    # canvas colours that were absent from the previous GLB.
    manifest=json.loads((ROOT/'public/map/besiktas/tiles/manifest.json').read_text())
    names=sorted({n['name'] for n in ref['nodes']} | set(manifest['modules']))
    lib.MAT.update({m:bpy.data.materials[m] for m in ('M_kit','M_signs','M_shadow','M_kit2')})
    lib.build_palette(str(tmp/'kit_palette.png'),str(tmp/'kit_palette_emit.png'))
    for filename in ('kit_palette.png','kit_palette_emit.png'):
        image=bpy.data.images[filename]
        image.filepath=str(tmp/filename)
        image.reload()
    paint=atlas(tmp/'limewash.png')
    preview=bpy.context.window.scene
    scene=bpy.data.scenes.new('Architecture export')
    bpy.context.window.scene=scene
    changed=0
    for name in names:
        ob=bpy.data.collections[name].objects[0]
        g=generate(name)
        if g:
            me=lib.to_mesh(g,name,extra_material=paint)
            assert len(me.polygons) and not me.validate(), name
            # These small dressing modules originally use the palette
            # directly. Baking AO across every wire and leaf splits smooth
            # vertices and obscures the original tiny coloured accents.
            if not name.startswith(('K_wire_', 'K_dress_')):
                bake(me,samples=8)
            ob.data=me
            changed+=1
            if changed%40==0:
                print('Baked',changed,name,flush=True)
        elif name.startswith('K_tree'):
            dress(ob,name)
            dress_tree(ob,name)
        scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(target),export_format='GLB',use_active_scene=True,
        export_apply=True,export_vertex_color='ACTIVE',export_image_format='WEBP',export_image_quality=90,
        export_draco_mesh_compression_enable=True,export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,export_draco_color_quantization=8)
    result=data(target)
    assert sorted(n['name'] for n in result['nodes'])==names
    assert all({'POSITION','NORMAL','COLOR_0','TEXCOORD_0'} <= p['attributes'].keys()
               for m in result['meshes'] for p in m['primitives'])
    if '--editable' in sys.argv:
        bpy.context.window.scene=preview
        bpy.data.scenes.remove(scene)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(target.with_suffix('.blend')))
    print('Verified',len(names),'modules including',changed,'architecture replacements',flush=True)


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        export(Path(sys.argv[sys.argv.index('--')+1]).resolve(),Path(tmp))
