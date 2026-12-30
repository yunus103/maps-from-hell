"""Blender's half of build_won_car.py: light maps of the dense mesh and the wreck's paint, baked in Cycles on the raw UVs.

  blender -b --factory-startup --python-exit-code 1 -P tools/vehicles/won_bake.py -- <work folder> light|scrap"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

work, job = Path(sys.argv[sys.argv.index('--') + 1]), sys.argv[sys.argv.index('--') + 2]
conf = json.loads((work / 'conf.json').read_text(encoding='utf8'))
SIZE = 4096


def z_up(a):
    return np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1)


def mesh(name, P, N, I, UV=None):
    """Straight from the arrays: the seams stay split, so the texture's islands keep Tripo's normals."""
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(P))
    me.vertices.foreach_set('co', z_up(P).astype(np.float32).ravel())
    me.loops.add(I.size)
    me.loops.foreach_set('vertex_index', I.astype(np.int32).ravel())
    me.polygons.add(len(I))
    me.polygons.foreach_set('loop_start', np.arange(0, I.size, 3, dtype=np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(I), bool))
    if UV is not None:
        me.uv_layers.new(name='UV').data.foreach_set('uv', np.stack([UV[:, 0], 1 - UV[:, 1]], 1)[I.ravel()].astype(np.float32).ravel())
    me.update()
    me.normals_split_custom_set_from_vertices(z_up(N).astype(np.float32))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def picture(name, data=True):
    im = bpy.data.images.load(str(work / name))
    if data:
        im.colorspace_settings.name = 'Non-Color'
    return im


class Nodes:
    """A material's graph written as calls: n.make('Noise', Scale=3, Vector=x) gives the node."""

    def __init__(s, name):
        s.mat = bpy.data.materials.new(name)
        s.mat.use_nodes = True
        s.tree = s.mat.node_tree
        s.tree.nodes.clear()
        s.out = s.tree.nodes.new('ShaderNodeOutputMaterial')
        s.emit = s.tree.nodes.new('ShaderNodeEmission')
        s.tree.links.new(s.emit.outputs[0], s.out.inputs[0])

    def make(s, kind, settings=None, **inputs):
        n = s.tree.nodes.new('ShaderNode' + kind)
        for k, v in (settings or {}).items():
            setattr(n, k, v)
        for k, v in inputs.items():
            s.put(n.inputs[int(k[1:]) if k[0] == '_' else k.replace('_', ' ')], v)
        return n

    def put(s, socket, v):
        if isinstance(v, bpy.types.Node):
            v = v.outputs[0]
        if isinstance(v, bpy.types.NodeSocket):
            s.tree.links.new(v, socket)
        elif hasattr(socket.default_value, '__len__') and not hasattr(v, '__len__'):
            socket.default_value = [v] * len(socket.default_value)
        elif hasattr(socket.default_value, '__len__') and len(v) == 3 and len(socket.default_value) == 4:
            socket.default_value = (*v, 1)
        else:
            socket.default_value = v

    def math(s, op, a, b=0., c=0., clamp=False):
        return s.make('Math', {'operation': op, 'use_clamp': clamp}, _0=a, _1=b, _2=c).outputs[0]

    def ramp(s, v, lo, hi, a=0., b=1.):
        return s.make('MapRange', {'interpolation_type': 'SMOOTHSTEP'}, Value=v, From_Min=lo, From_Max=hi, To_Min=a, To_Max=b).outputs[0]

    def mix(s, t, a, b):
        return s.make('MixRGB', None, _0=t, _1=a, _2=b).outputs[0]


def bake(ob, n, value, name, samples):
    """Bakes a socket into <work>/<name>.npy as (SIZE, SIZE, 4) floats, first row = v 0."""
    sc = bpy.context.scene
    n.put(n.emit.inputs[0], value)
    im = bpy.data.images.new(name, SIZE, SIZE, alpha=False, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    t = n.tree.nodes.new('ShaderNodeTexImage')
    t.image = im
    n.tree.nodes.active = t
    ob.data.materials.clear()
    ob.data.materials.append(n.mat)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    sc.cycles.samples = samples
    bpy.ops.object.bake(type='EMIT', margin=4, use_clear=True)
    a = np.empty(SIZE * SIZE * 4, np.float32)
    im.pixels.foreach_get(a)
    np.save(work / f'{name}.npy', a.reshape(SIZE, SIZE, 4)[::-1, :, :3].astype(np.float16))
    bpy.data.images.remove(im)
    print('baked', name)


def start():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
    sc.cycles.use_denoising = False
    d, q = np.load(work / 'dense.npz'), np.load(work / 'parts.npz')
    a, F = {k: d[k] for k in ('P', 'N', 'UV')}, d['F']
    if job == 'scrap':  # by then the plate and the louvres exist
        x = np.load(work / 'extras.npz')
        F = np.concatenate([F, x['I'] + len(a['P'])])
        a = {k: np.concatenate([a[k], x[k]]) for k in a}
    body = mesh('body', a['P'], a['N'], F, a['UV'])
    mesh('liners', q['liners_P'], q['liners_N'], q['liners_I'])  # they close the wheel wells
    return body


def light(body):
    n = Nodes('light')
    bump = n.make('NormalMap', None, Color=n.make('TexImage', {'image': picture('normal.png')}))
    ao = lambda reach, normal=None: n.make('AmbientOcclusion', {'samples': 16}, Distance=reach, **({'Normal': normal} if normal else {})).outputs['AO']
    out = n.make('CombineColor', None, _0=ao(conf['light']['crease'], bump), _1=ao(conf['light']['reach']), _2=ao(20.))
    bake(body, n, out, 'light', 24)


def scrap(body):
    """Rust, primer, faded paint and dirt as functions of the place on the car, never of the texture."""
    n = Nodes('scrap')
    c = conf['scrap']
    at = n.make('TexCoord').outputs['Object']
    x, y, h = n.make('SeparateXYZ', None, _0=at).outputs
    up = n.make('SeparateXYZ', None, _0=n.make('NewGeometry').outputs['Normal']).outputs[2]
    seed = iter(range(1, 99))

    def noise(scale, detail=5., rough=.6, stretch=(1, 1, 1)):
        k = next(seed)
        v = n.make('Mapping', None, Vector=at, Location=(k * 3.7, k * 1.9, k * 5.3), Scale=stretch)
        return n.make('TexNoise', None, Vector=v, Scale=scale, Detail=detail, Roughness=rough).outputs[0]

    def channels(name):
        return n.make('SeparateColor', None, _0=n.make('TexImage', {'image': picture(name)})).outputs

    mul, add, sub = (lambda a, b: n.math('MULTIPLY', a, b)), (lambda a, b: n.math('ADD', a, b)), (lambda a, b: n.math('SUBTRACT', a, b))
    inv = lambda a: n.math('SUBTRACT', 1., a)

    def total(*terms):
        out = terms[0]
        for t in terms[1:]:
            out = add(out, t)
        return out

    glass, lamp, paint = channels('marks.png')[:3]
    donor, arch, bare = channels('marks2.png')[:3]
    crease, reach, shade = channels('shade.png')[:3]
    clean = n.make('TexImage', {'image': picture('clean.png')}).outputs[0]
    edge = n.ramp(n.make('AmbientOcclusion', {'samples': 16, 'inside': True, 'only_local': True}, Distance=.012).outputs['AO'], .80, .45)
    seam = n.ramp(crease, .85, .35)
    low = n.ramp(h, .52, .16)

    big, mid, fine = noise(1.9, 8., .68), noise(9., 8., .72), noise(70., 3.)
    # where the rust has got to: 1 is the edge of a patch, the noise wanders about .72
    front = total(mul(big, 1.05), mul(mid, .42), mul(fine, .08), mul(low, .20), mul(arch, .26), mul(edge, .14), mul(seam, .20), mul(donor, -.10), c['rust'])
    rust, ring, stain = n.ramp(front, .995, 1.02), n.ramp(front, .955, .965), n.ramp(front, .80, 1.)
    deep = n.ramp(front, 1.06, 1.26)

    # paint: the red it once had, chalky where the sun got at it, down to the primer in flakes
    sun = mul(n.ramp(up, .2, .95), n.ramp(noise(2.6), .35, .65))
    red = n.mix(n.ramp(noise(3.3), .3, .7), (.120, .015, .011), (.190, .028, .019))
    red = n.mix(mul(sun, .70), red, (.270, .105, .076))
    flake = n.ramp(add(noise(2.3, 7., .68), mul(fine, .06)), .612, .624)
    primer = n.mix(n.ramp(noise(5.), .35, .65), (.150, .143, .130), (.215, .205, .185))
    coat = n.mix(flake, red, primer)
    coat = n.mix(donor, coat, n.mix(n.ramp(noise(4., 5., .5, (1, 1, .5)), .40, .62), (.085, .115, .130), (.135, .165, .175)))
    coat = n.mix(ring, coat, n.mix(n.ramp(mid, .4, .6), (.150, .120, .095), (.235, .200, .160)))
    coat = n.make('MixRGB', {'blend_type': 'MULTIPLY'}, _0=1., _1=coat, _2=shade).outputs[0]
    coat = n.mix(mul(stain, .62), coat, (.200, .070, .024))

    grain = add(mul(noise(26., 6., .7), .75), mul(noise(130., 2.), .25))
    iron = n.mix(n.ramp(grain, .36, .52), (.042, .017, .010), (.150, .052, .020))
    iron = n.mix(n.ramp(grain, .52, .66), iron, (.330, .125, .038))
    iron = n.mix(mul(deep, .72), iron, (.022, .011, .008))

    side = n.ramp(n.math('ABSOLUTE', up), .75, .35)
    runs = mul(mul(n.ramp(noise(1., 4., .55, (26, 26, 1.1)), .56, .74), side), n.ramp(noise(2.1), .42, .60))
    trim = n.mix(.35, n.make('HueSaturation', None, Saturation=.45, Value=.62, Color=clean).outputs[0], (.060, .054, .046))
    metal = n.math('MAXIMUM', paint, bare)
    out = n.mix(paint, trim, coat)
    out = n.mix(mul(rust, metal), out, iron)
    out = n.mix(mul(mul(runs, metal), .55), out, (.130, .046, .018))

    dirt = n.mix(n.ramp(noise(6.), .3, .7), (.150, .122, .086), (.245, .210, .155))
    dull = n.mix(.30, n.make('MixRGB', {'blend_type': 'MULTIPLY'}, _0=1., _1=clean, _2=(.30, .26, .19)).outputs[0], (.060, .050, .034))
    out = n.mix(lamp, out, dull)
    film = add(.14, mul(n.ramp(noise(3.6, 6., .65), .34, .70), .42))
    film = add(film, mul(n.ramp(reach, .95, .55), .30))
    film = sub(film, mul(n.ramp(noise(1., 3., .5, (30, 30, 1.6)), .58, .70), .16))
    out = n.mix(glass, out, n.mix(film, (.012, .014, .015), n.mix(n.ramp(up, 0., 1.), (.135, .118, .090), (.225, .198, .152))))

    dust = mul(n.ramp(up, .25, .95), add(.10, mul(n.ramp(noise(4.4, 6., .66), .38, .70), .42)))
    mud = mul(n.ramp(add(h, mul(sub(mid, .5), .55)), .40, .17), .72)
    washed = mul(mul(n.ramp(noise(1., 3., .5, (34, 34, 1.4)), .54, .70), side), .28)
    out = n.mix(mul(n.math('MAXIMUM', dust, washed), inv(glass)), out, dirt)
    out = n.mix(mud, out, (.105, .084, .058))
    dark = mul(n.ramp(crease, .30, 1., .38, 1.), n.ramp(reach, .0, 1., .50, 1.))
    out = n.make('MixRGB', {'blend_type': 'MULTIPLY'}, _0=1., _1=out, _2=n.make('CombineColor', None, _0=dark, _1=dark, _2=dark)).outputs[0]
    bake(body, n, out, 'scrap', 6)


globals()[job](start())
