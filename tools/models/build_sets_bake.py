"""The bake of build_sets_run.py: sees what the cameras can see, packs one atlas, bakes the light and writes
  <set>_light.npy     (size, size, 4) float16, top row first: scene light and whether the texel belongs to anything
  <set>_place.npy     (size/2, size/2, 3) float16: where the texel is
  <set>_albedo.npy    (size, size, 3) float16: colour without light, the denoiser's guide
  <set>_mesh.npz      per node: positions (game space) and uv, three per triangle
  <set>_sky.npy       the sky as a full sphere of light, if the set has one
  <set>_over.npz      the light that the set's overlay node adds, by texel"""
import bpy
import numpy as np

import build_sets_kit as K


def bake(mod, folder, size, samples, log):
    s = mod.build()
    objs = s['objs']
    log('built', len(objs), 'objects', sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons), 'triangles')
    for targets, others in s.get('passes', [(objs, [])]):
        K.mark_visible(targets, mod.EYES, s.get('two_sided', ()), others)
    log('culled')
    K.unwrap(objs)
    log('unwrapped')
    K.pack(objs, size, s.get('gap', 3))
    log('packed')
    if samples == 0:
        return
    bpy.ops.wm.save_as_mainfile(filepath=f'{mod.STORE}/{mod.NAME}.blend', compress=True)

    nodes = {}
    for o in objs:
        nodes.setdefault(o['node'], []).append(o)
    extra = {f'{n}:{k}': v for n, os_ in nodes.items() for k, v in zip('pt', K.export(os_, *s.get('origins', {}).get(n, ((0, 0, 0),))))}
    for n, (p, c) in s.get('rays', {}).items():
        extra[f'{n}:p'], extra[f'{n}:c'] = np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1), c
    np.savez(f'{folder}/{mod.NAME}_mesh.npz', **extra)
    twins = [o for o in objs if o.get('hi')]
    plain = [o for o in objs if not o.get('hi')]
    for o in twins:
        o.hide_render = True
    groups = s.get('groups')  # {bake key: function that sets the lights}, default: everything at once
    K.cycles(samples)
    light = np.zeros((size, size, 4), np.float32)
    place, albedo = np.zeros((size, size, 3), np.float32), np.zeros((size, size, 3), np.float32)
    sorts = {}
    for o in plain:
        sorts.setdefault(o['bake'] if 'bake' in o else 'all', []).append(o)
    joined = {key: K.join(os_, f'bake_{key}') for key, os_ in sorts.items()}
    log('joined', {k: len(o.data.polygons) for k, o in joined.items()})

    def one(o, hi=None):
        nonlocal light
        got = {}
        for kind, n in (('POSITION', 1), ('DIFFUSE', 16), ('COMBINED', samples)):
            bpy.context.scene.cycles.samples = n
            im = K.target_image('t', size)
            K.bake(o, im, kind, hi, margin=0)
            got[kind] = K.take(im)[..., :3]
            bpy.data.images.remove(im)
        hit = got['POSITION'].any(-1)  # what no face covers stays 0
        albedo[hit] = got['DIFFUSE'][hit]
        place[hit], light[hit, :3], light[hit, 3] = got['POSITION'][hit], got['COMBINED'][hit], 1
    for key, o in sorted(joined.items()):
        if key == s.get('overlay'):  # a skin of added light: what is there without it, and what it brings
            groups['all']()
            o.hide_render = False
            one(o)
            base, light = light, np.zeros_like(light)
            groups[key]()
            one(o)
            idx = np.flatnonzero(light[..., 3] > 0)
            np.savez(f'{folder}/{mod.NAME}_over.npz', idx=idx, add=light.reshape(-1, 4)[idx, :3].astype(np.float16))
            light = base
            o.hide_render = True
        else:
            if groups:
                groups[key]()
            one(o)
        log('baked', key)
    if groups and twins:
        groups['all']()
    if twins:  # all at once: where two cars touch nobody looks
        his = [bpy.data.objects[o['hi']] for o in twins]
        o = K.join(twins, 'bake_twins')
        o.hide_render = False  # its own bake leaves it out of the scene
        one(o, his)
        log('baked twins')
    print('## covered', (light[..., 3] > 0).mean(), 'max', light[..., :3].max(), 'p99', np.percentile(light[light[..., 3] > 0][:, :3], 99))
    np.save(f'{folder}/{mod.NAME}_light.npy', light.astype(np.float16))
    np.save(f'{folder}/{mod.NAME}_place.npy', place[::2, ::2].astype(np.float16))
    np.save(f'{folder}/{mod.NAME}_albedo.npy', albedo.astype(np.float16))
    if 'sky' in s:
        np.save(f'{folder}/{mod.NAME}_sky.npy', s['sky'].astype(np.float16))
