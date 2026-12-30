"""The two sets of the scrap-to-supercar cutscenes: public/models/build/yard.glb and shop.glb, phone copies in m/.
Modelled and lit by script in Blender (build_sets_yard.py, build_sets_shop.py on build_sets_kit.py), the light baked into
one atlas per set and drawn unlit: what is in the texture is what the screen shows (materials `set_*`, no tone mapping).

  python tools/models/build_sets_art.py                                     signs and posters, once
  python tools/models/build_sets.py <yard|shop> [bake] [clean] [pack] [review] [--work folder] [--size 4096] [--samples 512]

bake leaves the light as arrays in the work folder, so pack (colour grade, textures, GLB) can be repeated without it.
Needs numpy, scipy, Pillow, node and an installed Blender with a GPU."""
import io
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, zoom

import build_sets_tone as tone
from pack_lib import ROOT, Writer, compact, simplify

BLENDER = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'public/models/build'
BITS = (14, 8, 14, 8, 8)  # position, normal, uv, colour, other
SETS = {
    # quality, grain of the floor, phone texture and quality, share of the triangles a phone keeps
    'yard': dict(quality=77, grain=.026, phone=2048, phone_quality=70, keep=.62, size=4096),
    'shop': dict(quality=85, grain=.04, phone=2048, phone_quality=82, keep=.7, size=4096),
}


def webp(px, quality):
    buf = io.BytesIO()
    Image.fromarray((np.clip(px, 0, 1) * 255 + .5).astype(np.uint8)).save(buf, 'WEBP', quality=quality, method=6)
    return buf.getvalue()


def fill(c, hit, near=6, grain=False):
    """Carries the colours past the islands' edges: the closest one for a few texels, further out a soft average that mipmaps
    and the compressor like. With grain the few texels are picked at random from the edge: the closest one alone makes
    streaks of the bake's noise, which the denoiser takes for a drawing."""
    dist, (iy, ix) = distance_transform_edt(~hit, return_indices=True)
    if grain:
        h, w = hit.shape
        rng = np.random.default_rng(3)
        y, x = np.mgrid[0:h, 0:w]
        ty, tx = (np.clip(a + rng.integers(-5, 6, (h, w)), 0, n - 1) for a, n in ((y, h), (x, w)))
        jy, jx = iy[ty, tx], ix[ty, tx]
        ok = ~hit & (np.hypot(jy - y, jx - x) < dist + 5)
        iy, ix = np.where(ok, jy, iy), np.where(ok, jx, ix)
    out = c[iy, ix]
    level, w, stack = np.where(hit[..., None], c, 0), hit.astype(np.float32)[..., None], []
    while level.shape[0] > 4:
        stack.append((level, w))
        h = level.shape[0] // 2
        level = level.reshape(h, 2, h, 2, 3).sum((1, 3))
        w = w.reshape(h, 2, h, 2, 1).sum((1, 3))
        level, w = level / np.maximum(w, 1), np.minimum(w, 1)
        level = level * (w > 0)
    soft = np.where(w > 0, level / np.maximum(w, 1e-6), 0)
    for lv, wv in reversed(stack):
        soft = np.repeat(np.repeat(soft, 2, 0), 2, 1)
        soft = np.where(wv > 0, lv / np.maximum(wv, 1e-6), soft)
    return np.where((dist <= near)[..., None], out, soft)


def weld(P, T):
    key = np.concatenate([np.round(P * 5000), np.round(T * 16384)], 1).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    I = inv.reshape(-1, 3)
    I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
    return compact({'POSITION': P[first].astype(np.float32), 'TEXCOORD_0': T[first].astype(np.float32)}, I)


def lighter(a, I, keep):
    """Fewer triangles; the picture may not slide on the surface."""
    P, T = a['POSITION'], a['TEXCOORD_0']
    out = simplify(P, T, [6, 6], I, len(I) * keep, .012, options=['Prune'])
    return compact(a, out)


def sky_dome(name, light, radius=150, up=56, rows=14, cols=48):
    """Picture and mesh of the sky from a little under the horizon to the zenith; rows are denser near the horizon."""
    h, w = light.shape[:2]
    H, W = 640, 2048
    t = (np.arange(H) + .5) / H  # 0 top
    el = np.radians(90 - 95 * t ** .62)
    v = np.clip((.5 - el / np.pi) * h - .5, 0, h - 1.001)
    v0 = v.astype(int)
    f = (v - v0)[:, None, None]
    px = light[v0] * (1 - f) + light[v0 + 1] * f
    if w != W:
        px = zoom(px, (1, W / w, 1), order=1)
    pos, uv, idx = [], [], []
    for r in range(rows + 1):
        q = r / rows
        e = np.radians(90 - 95 * q ** .62)
        for c in range(cols + 1):
            a = (c / cols - .5) * 2 * np.pi
            x, y, z = np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)
            pos.append((x * radius, z * radius, -y * radius))
            uv.append((c / cols, q))
    for r in range(rows):
        for c in range(cols):
            a, b = r * (cols + 1) + c, (r + 1) * (cols + 1) + c
            idx += [(a, a + 1, b + 1), (a, b + 1, b)]
    return px, {'POSITION': np.array(pos, np.float32), 'TEXCOORD_0': np.array(uv, np.float32)}, np.array(idx, np.int64)


def clean(name, work):
    """Takes the bake's grain away. The gaps between the islands are filled first, or their black would creep in."""
    light = np.load(work / f'{name}_light.npy').astype(np.float32)
    hit = light[..., 3] > 0
    np.save(work / f'{name}_light_raw.npy', fill(light[..., :3], hit, 12, True).astype(np.float16))
    np.save(work / f'{name}_albedo_raw.npy', fill(np.load(work / f'{name}_albedo.npy').astype(np.float32), hit, 12, True).astype(np.float16))
    if (over := work / f'{name}_over.npz').exists():
        o = np.load(over)
        add, has = np.zeros_like(light[..., :3]), np.zeros(hit.shape, bool)
        add.reshape(-1, 3)[o['idx']], has.reshape(-1)[o['idx']] = o['add'], True
        np.save(work / f'{name}_over_raw.npy', fill(add, has, 12, True).astype(np.float16))
    blender(name, 'clean', work)
    for f in work.glob(f'{name}_*_raw.npy'):
        f.unlink()


def pack(name, work):
    cfg = SETS[name]
    grade = getattr(tone, f'grade_{name}')
    hit = np.load(work / f'{name}_light.npy', mmap_mode='r')[..., 3] > 0
    light = np.load(work / f'{name}_light_clean.npy').astype(np.float32)
    place = np.load(work / f'{name}_place.npy').astype(np.float32)
    place = np.repeat(np.repeat(place, 2, 0), 2, 1)
    px, floor = grade(light, place), hit & (np.abs(place[..., 2]) < .02) & (np.hypot(place[..., 0], place[..., 1]) < 14)
    over = work / f'{name}_over.npz'
    if over.exists():  # an added light is the difference on the screen, so that adding it there comes out right
        idx = np.load(over)['idx']
        a, add = light.reshape(-1, 3)[idx], np.load(work / f'{name}_over_clean.npy').reshape(-1, 3)[idx].astype(np.float32)
        floor.reshape(-1)[idx] = False
        px.reshape(-1, 3)[idx] = np.maximum(grade(a + np.maximum(add, 0)) - grade(a), 0)
    floor &= px[..., 2] < px[..., 0]  # not the sky in the puddles
    px = fill(px, hit)
    del light, place
    Image.fromarray((np.clip(px, 0, 1) * 255 + .5).astype(np.uint8)).save(work / f'{name}_atlas.png')
    size = px.shape[0]
    mesh = np.load(work / f'{name}_mesh.npz')
    nodes = sorted({k.split(':')[0] for k in mesh.files})
    extra = tone.NODES.get(name, {})
    sky = work / f'{name}_sky.npy'
    for phone in (False, True):
        side = cfg['phone'] if phone else size
        k = max(1, size // side)
        small = tone.grain(px.reshape(size // k, k, size // k, k, 3).mean((1, 3)), floor[::k, ::k], cfg['grain'])
        w = Writer(materials=[], textures=[], images=[], samplers=[{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}])

        def material(label, picture, quality, **more):
            w.doc['images'].append({'name': label, 'mimeType': 'image/webp', 'bufferView': w.view(webp(picture, quality))})
            w.doc['textures'].append({'sampler': 0, 'extensions': {'EXT_texture_webp': {'source': len(w.doc['images']) - 1}}})
            w.doc['materials'].append({'name': label, 'doubleSided': True, 'extensions': {'KHR_materials_unlit': {}},
                                       'pbrMetallicRoughness': {'baseColorTexture': {'index': len(w.doc['textures']) - 1}, 'metallicFactor': 0}, **more})
            return len(w.doc['materials']) - 1
        w.doc['extensionsUsed'] = ['KHR_materials_unlit', 'EXT_texture_webp']
        w.doc['extensionsRequired'] = ['EXT_texture_webp']
        main = material(f'set_{name}', small, cfg['phone_quality'] if phone else cfg['quality'])
        total = 0
        for n in nodes:
            if f'{n}:c' in mesh.files:  # beams of light: colour and alpha per vertex
                P, C = mesh[f'{n}:p'], mesh[f'{n}:c']
                a, I = {'POSITION': P.astype(np.float32), 'COLOR_0': (np.clip(C, 0, 1) * 65535).astype(np.uint16)}, np.arange(len(P)).reshape(-1, 3)
                if (label := f'set_{name}_rays') not in [x['name'] for x in w.doc['materials']]:
                    w.doc['materials'].append({'name': label, 'doubleSided': True, 'alphaMode': 'BLEND', 'extensions': {'KHR_materials_unlit': {}}, 'pbrMetallicRoughness': {'metallicFactor': 0}})
                prim = w.draco(a, I, BITS)
                prim['material'] = [x['name'] for x in w.doc['materials']].index(label)
                w.add(n, [prim])
                continue
            a, I = weld(mesh[f'{n}:p'], mesh[f'{n}:t'])
            if phone:
                a, I = lighter(a, I, cfg['keep'])
            total += len(I)
            prim = w.draco(a, I, BITS)
            prim['material'] = main
            if n == 'daylight':
                w.doc['materials'].append({**w.doc['materials'][main], 'name': f'set_{name}_daylight', 'alphaMode': 'BLEND'})
                prim['material'] = len(w.doc['materials']) - 1
            w.add(n, [prim], **extra.get(n, {}))
        if sky.exists():
            p, a, I = sky_dome(name, np.load(sky).astype(np.float32))
            p = grade(p)
            if phone:
                p = p.reshape(p.shape[0] // 2, 2, p.shape[1] // 2, 2, 3).mean((1, 3))
            prim = w.draco(a, I, BITS)
            prim['material'] = material(f'set_{name}_sky', p, 88)
            total += len(I)
            w.add('sky', [prim])
        dest = OUT / ('m' if phone else '') / f'{name}.glb'
        dest.parent.mkdir(parents=True, exist_ok=True)
        w.save(dest)
        print(f'  {total} triangles, texture {small.shape[0]}, {[len(v) for v in w.views]} bytes')


def blender(*args):
    subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', str(HERE / 'build_sets_run.py'), '--', *map(str, args)], check=True)


if __name__ == '__main__':
    argv = sys.argv[1:]

    def option(key, default):
        return argv.pop(argv.index(key) + 1) if key in argv else default
    work = Path(option('--work', 'C:/PROJECTS/maps-from-hell/assets/raw/build_sets/work'))
    size, samples = int(option('--size', 0)), int(option('--samples', 512))
    name, *steps = [a for a in argv if not a.startswith('--')]
    steps = steps or ['bake', 'pack', 'review']
    work.mkdir(parents=True, exist_ok=True)
    if 'bake' in steps:
        blender(name, 'bake', work, size or SETS[name]['size'], samples)
    if 'bake' in steps or 'clean' in steps:
        clean(name, work)
    if 'pack' in steps:
        pack(name, work)
    if 'review' in steps:
        for tag, f in (('', OUT / f'{name}.glb'), ('m_', OUT / 'm' / f'{name}.glb')):
            blender(name, 'review', f'{work}/{tag}', f)
