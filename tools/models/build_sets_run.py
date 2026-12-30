"""Blender side of build_sets.py:
  blender -b --factory-startup -P build_sets_run.py -- <yard|shop> look <folder> [camera ...]      Cycles pictures of the scene
                                                     -- <yard|shop> bake <folder> <size> <samples>  atlas and light, as npy/npz
                                                     -- <yard|shop> clean <folder>                  the noise out of it
                                                     -- <yard|shop> review <folder> <glb> [camera ...]  what the game shows"""
import importlib
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_sets_kit as K  # noqa: E402

CAR = 'C:/PROJECTS/maps-from-hell/assets/raw/vehicles/new_dec30/supercar/raw/supercar.glb'
T0 = time.time()


def log(*a):
    print(f'## {time.time() - T0:6.0f}s', *a, flush=True)


def stand_in():
    """The raw car, only to judge size and light by."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=CAR)
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new('car', None)
    bpy.context.scene.collection.objects.link(root)
    for o in new:
        if not o.parent:
            o.parent = root
    root.scale = (4.57,) * 3
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ Vector(c)).z for o in new if o.type == 'MESH' for c in o.bound_box)
    root.location.z = -low
    return [o for o in new if o.type == 'MESH']


def fresh():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def look(mod, folder, names):
    s = mod.build()
    K.cycles(48)
    stand_in()
    for o in s['objs']:
        if o.get('hi'):
            o.hide_render = True
    tris = sum(len(p.vertices) - 2 for o in s['objs'] for p in o.data.polygons)
    log('built', len(s['objs']), 'objects', tris, 'triangles')
    for name in names or mod.CAMS:
        eye, target, fov, size = mod.CAMS[name]
        K.shoot(f'{folder}/look_{mod.NAME}_{name}.png', eye, target, fov, [v // 2 for v in size], mod.grade)
        log('shot', name)


def run():
    which, mode, folder, *rest = sys.argv[sys.argv.index('--') + 1:]
    mod = importlib.import_module(f'build_sets_{which}')
    fresh()
    if mode == 'look':
        look(mod, folder, rest)
    elif mode == 'bake':
        import build_sets_bake
        build_sets_bake.bake(mod, folder, int(rest[0]), int(rest[1]), log)
    elif mode == 'clean':
        for kind in ('light', 'over'):
            if os.path.exists(f := f'{folder}/{which}_{kind}_raw.npy'):
                albedo = np.load(f'{folder}/{which}_albedo_raw.npy').astype(np.float32)
                np.save(f'{folder}/{which}_{kind}_clean.npy', K.denoise(np.load(f).astype(np.float32), albedo, f'{folder}/tmp.exr').astype(np.float16))
                log('cleaned', kind)
    else:
        import build_sets_review
        build_sets_review.review(mod, folder, rest[0], rest[1:], stand_in, log)


run()
