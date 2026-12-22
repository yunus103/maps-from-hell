"""Geometry of the kit modules, in plain Python (no Blender): lists of faces -> welded arrays with paint shares."""
import hashlib
import importlib
import multiprocessing
import pickle
import tempfile
from pathlib import Path

import lib
import numpy as np
from core import G
from touch_lib import Mesh
from touch_thin import mark

SOURCES = ('uppers', 'grounds', 'roofs', 'shops', 'street')  # modules register themselves on import
PAINT = .25, .6      # the two test paints
MEAN = .42           # a typical wall paint (linear), where the split below is exact
LIFT = .66           # the game's grading darkens and saturates: hues are lifted beforehand, as in pilot/build.py


def lift(rgb):
    return np.clip(rgb, 0, 1) ** LIFT


def arrays(name, detail):
    f, o = lib.MODULES[name]
    gs = []
    for p in PAINT:
        g = G(name, None, detail)
        g.lit = .5
        f(g, (p, p, p))
        gs.append(g)
    a, b = gs
    assert len(a.v) == len(b.v) and a.t == b.t, f'{name}: geometry must not depend on the paint'
    if not a.t:
        return []
    ca, cb = np.array(a.c, float), np.array(b.c, float)
    share = np.clip((cb - ca).mean(1) / (PAINT[1] - PAINT[0]), 0, None)[:, None]
    rest = np.clip(ca - share * PAINT[0], 0, None)
    lum = rest @ np.array([[.3], [.59], [.11]])
    w = share ** LIFT * share * MEAN / np.maximum(lum + share * MEAN, 1e-6)
    rgb = lift(rest + share * MEAN) + w * (1 - MEAN ** LIFT)
    v, n, uv = (np.array(q, np.float32) for q in (a.v, a.n, a.uv))
    key = np.concatenate([np.round(v * 2000), np.round(n * 100), np.round(uv * 8192), np.round(rgb * 500), np.round(w * 500)], 1).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v, n, uv, rgb, w = (q[first] for q in (v, n, uv, rgb, w))
    t, mats = inv.reshape(-1)[np.array(a.t, np.int64)], np.array(a.m)
    keep = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    t, mats, out = t[keep], mats[keep], []
    for m in sorted(set(mats)):
        used, inv = np.unique(t[mats == m], return_inverse=True)
        tri, thin = inv.reshape(-1, 3), np.ones(len(used))
        if m == 'a' and detail and o.get('thin', True):
            mesh = Mesh(v[used], n[used], uv[used], np.ones((len(used), 4)), tri)
            if mark(mesh, 1, False):
                thin = mesh.C[:, 3] / 65535
        out.append(dict(mat=m, v=v[used], n=n[used], uv=uv[used], c=rgb[used].astype(np.float32), w=np.clip(w[used, 0], 0, 1), thin=thin, t=tri))
    return out


def _load():
    for s in SOURCES:
        if (lib.HERE / f'{s}.py').exists():
            importlib.import_module(s)


def _work(job):
    _load()
    return job, arrays(*job)


def build(prefixes=()):
    """[(name, detail, parts)] of all modules, or of those starting with one of the prefixes."""
    _load()
    src = b''.join(p.read_bytes() for p in sorted([*lib.HERE.glob('*.py'), *(lib.HERE.parent / 'pilot').glob('*.py'), lib.HERE.parent / 'touch_thin.py']) if p.name not in ('build.py', 'bake.py', 'place.py', 'sheet.py'))
    jobs = [(n, d) for n, (_, o) in lib.MODULES.items() if not prefixes or n.startswith(tuple(prefixes)) for d in ((1, 0) if o['far'] else (1,))]
    cache = Path(tempfile.gettempdir()) / f'mfh_kit3_{hashlib.md5(src + repr(jobs).encode()).hexdigest()}.pickle'
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    with multiprocessing.Pool(6) as pool:
        done = dict(pool.imap_unordered(_work, jobs, 4))
    out = [(*j, done[j]) for j in jobs]
    cache.write_bytes(pickle.dumps(out))
    return out
