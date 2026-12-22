"""python tools/map/kit3/build.py [--only=P_up,P_shop] [--samples=64] [--nobake] [--out=public/map/kit3.glb]

Builds the P_ modules (gen.py), bakes their light (bake.py, in Blender) and writes public/map/kit3.glb and kit3.json (bounds
and triangles per module). With --only the other modules in the file are kept."""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import lib
import numpy as np

sys.path.insert(0, str(lib.HERE.parent))
import gen
from touch_lib import Glb, Mesh

BLENDER = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
STEP = 40            # m between modules in the bake
THIN = .45           # vertex alpha: THIN * width share for thin parts, 1 - PAINT + PAINT * share of wall paint for the rest
PAINT = .45
T = time.time()


def log(*a): print(f'@{time.time() - T:.0f}s', *a, flush=True)


def quad(a, b, c, d): return [[a, b, c], [a, c, d]]


def context(kind, w):
    """What stands around a module, so its light matches its place in a street: triangles in its own frame."""
    def wall(x0, x1, y, z0, z1, flip=False):
        p = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        return quad(*(p[::-1] if flip else p))
    ground = quad((-14, -14, -.5), (w + 14, -14, -.5), (w + 14, 14, -.5), (-14, 14, -.5))
    across = wall(-14, w + 14, -13, -.5, 11, True)
    sides = lambda z1: wall(-9, -.02, .03, -.5, z1) + wall(w + .02, w + 9, .03, -.5, z1)
    if kind == 'ground':
        return ground + across + sides(12) + wall(0, w, .03, lib.GF, 12)
    if kind == 'up':
        return ground + across + sides(11) + wall(0, w, 0, -.5, lib.GF)
    if kind == 'prop':
        return quad((-14, -14, -.02), (w + 14, -14, -.02), (w + 14, 14, -.02), (-14, 14, -.02))
    return ground + across if kind == 'body' else []


def light(items, samples):
    """Relative light per vertex of every part: 1 = open sky."""
    V, N, I, C, at = [], [], [], [], 0
    spots = {}
    parts = [(name, d, p) for name, d, ps in items for p in ps]
    for name, d, p in parts:
        k = spots.setdefault((name, d), len(spots))
        off = np.array([k % 40 * STEP, k // 40 * STEP, 0], np.float32)
        V.append(p['v'] + off)
        N.append(p['n'])
        I.append(p['t'] + at)
        C.append(np.clip(p['c'] - p['w'][:, None] * .4, 0, 1))
        at += len(p['v'])
    count = at
    for (name, d), k in spots.items():
        tri = np.array(context(lib.MODULES[name][1]['kind'], max(4, *(p['v'][:, 0].max() for n, e, p in parts if (n, e) == (name, d)))), np.float32).reshape(-1, 3)
        if len(tri):
            V.append(tri + np.array([k % 40 * STEP, k // 40 * STEP, 0], np.float32))
            N.append(np.repeat(np.cross(tri[1::3] - tri[::3], tri[2::3] - tri[::3]), 3, 0))
            N[-1] /= np.linalg.norm(N[-1], axis=1, keepdims=True)
            I.append(np.arange(len(tri)).reshape(-1, 3) + at)
            C.append(np.full((len(tri), 3), .45))
            at += len(tri)
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / 'in.npz', Path(tmp) / 'out.npy'
        np.savez(src, v=np.concatenate(V), n=np.concatenate(N), t=np.concatenate(I), col=np.concatenate(C), count=count)
        r = subprocess.run([BLENDER, '-b', '-t', '6', '--factory-startup', '--python-exit-code', '1', '-P', str(lib.HERE / 'bake.py'), '--', str(src), str(out), str(samples)],
                           capture_output=True, text=True, encoding='utf8', errors='replace')
        if r.returncode or not out.exists():
            raise SystemExit(r.stdout[-3000:] + r.stderr[-3000:])
        li = np.load(out)
    at = 0
    for _, _, p in parts:
        p['light'] = li[at:at + len(p['v'])]
        at += len(p['v'])


def finish(p):
    """Vertex colours: painted colour x light; alpha as in THIN / PAINT."""
    c, w = p['c'], p['w'][:, None]
    if p['mat'] not in ('a', 'leaf'):  # painted cells (windows, boards) keep their own light, as in the pilot
        c = c ** (1 / gen.LIFT)
    if 'light' in p:
        li = p['light']
        lum = li @ np.array([[.3], [.59], [.11]], np.float32)
        amount = np.clip(lum, 0, 1) ** .75   # painterly: open sky stays 1, corners sink to a cool half shade and keep the bounced hue
        hue = np.clip(li / np.maximum(lum, .02), .6, 1.6) ** .85 * (np.array([.95, .97, 1.10]) + (1 - np.array([.95, .97, 1.10])) * amount)
        hue += (1 - hue) * w                 # wall paint is multiplied in later: a hue here would add, not multiply
        shade = .62 + .42 * amount if p['mat'] == 'leaf' else .30 + .74 * amount
        c, w = c * shade * hue, w * shade
    alpha = np.where(p['thin'] < .999, THIN * p['thin'], 1 - PAINT + PAINT * np.clip(w[:, 0], 0, 1))
    return np.concatenate([np.clip(c, 0, 1), alpha[:, None]], 1)


def empty():
    g = Glb.__new__(Glb)
    g.doc, g.views, g.dirty = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [], 'accessors': []}, [], True
    return g


def main():
    opts = dict(a[2:].split('=') if '=' in a else (a[2:], '') for a in sys.argv[1:])
    only = [p for p in opts.get('only', '').split(',') if p]
    out = Path(opts.get('out', lib.ROOT / 'public/map/kit3.glb'))
    items = gen.build(only)
    log('geometry', len(items), 'modules', sum(len(p['t']) for _, _, ps in items for p in ps), 'triangles')
    if 'nobake' not in opts:
        light(items, int(opts.get('samples', 64)))
        log('light')
    glb, info = empty(), {}
    if only and out.exists():
        glb, info = Glb(out), json.loads(out.with_suffix('.json').read_text())
        names = {n + ('' if d else '~') for n, d, _ in items}
        glb.drop(lambda n: n in names)
    for name, d, parts in items:
        if not parts:
            continue
        key = name + ('' if d else '~')
        meshes = [Mesh(p['v'][:, [0, 2, 1]] * [1, 1, -1], p['n'][:, [0, 2, 1]] * [1, 1, -1], p['uv'] * [1, -1] + [0, 1], finish(p), p['t'], f"P_{p['mat']}") for p in parts]
        glb.add_node(key, meshes, 14)
        v = np.concatenate([m.P for m in meshes])
        info[key] = dict(tris=sum(len(p['t']) for p in parts), min=[round(float(q), 3) for q in v.min(0)], max=[round(float(q), 3) for q in v.max(0)])
    glb.save(out)
    out.with_suffix('.json').write_text(json.dumps(info, separators=(',', ':'), sort_keys=True))
    log(out.name, f'{out.stat().st_size / 1e6:.2f} MB', len(info), 'nodes')


if __name__ == '__main__':
    main()
