"""Touch pass: thin parts (grille and railing bars, glazing bars, pipes, brackets, chair legs) carry their width in the vertex alpha,
which nothing else reads. cityMap.ts (thinParts) fades them out where they are about a pixel wide and would only sparkle.
Alpha 1 = an ordinary surface, else width / FULL. Poles stay: without them things would
hang in the air. Lines that carry something (WEIGHT) go later, and a wire takes its knots and clamps along.
"""
import re

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

FULL = .5  # m, as THIN_FULL in cityMap.ts
WIDEST = .09
LONG = .25
WEIGHT = {'K_wire': 2, 'K_bunting': 3, 'K_festoon_10': 3, 'K_laundry': 3, 'touch_bunting': 3, 'touch_lights': 3}
KEEP = re.compile('K_(lamp|bus|ssign|rail|quay|water|kamyonet|car|scooter|boat)(_|$)|tree|pot|plant|vine|ivy|flower|garden')


def mark(mesh, weight=1, whole=False):
    """Sets the alpha of a mesh's thin parts (whole: of all of it); returns their triangle count."""
    _, spot = np.unique(np.round(mesh.P * 2000).astype(np.int64), axis=0, return_inverse=True)
    spot, tri = spot.reshape(-1), mesh.I.reshape(-1, 3)
    a, b, c = spot[tri].T
    n = spot.max() + 1
    _, part = connected_components(coo_matrix((np.ones(2 * len(a)), (np.r_[a, a], np.r_[b, c])), (n, n)), directed=False)
    of = part[spot]  # vertex -> connected part
    k = part.max() + 1
    lo, hi, area = np.full((k, 3), 1e9), np.full((k, 3), -1e9), np.zeros(k)
    np.minimum.at(lo, of, mesh.P)
    np.maximum.at(hi, of, mesh.P)
    q = mesh.P[tri]
    np.add.at(area, of[tri[:, 0]], np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1) / 2)
    faces = np.bincount(of[tri[:, 0]], minlength=k)
    long = np.maximum(np.linalg.norm(hi - lo, axis=1), 1e-6)
    width = area / (4 * long)  # a bar's girth over its length, whichever way it runs
    thin = (width < WIDEST) & (width < long / 5) & (long > LONG) & (faces >= 6)
    if not thin.any():
        return 0
    alpha = np.where(thin, np.maximum(weight * width / FULL * 65535, 1), 65535)
    if whole:
        alpha[:] = np.median(alpha[thin])
    mesh.C = mesh.C.copy()
    mesh.C[:, 3] = alpha[of].astype(np.uint16)
    return int(faces[thin].sum())


def kit(glb):
    total = 0
    for name, node in glb.nodes():
        if KEEP.search(name):
            continue
        for prim in glb.prims(node):
            if glb.material(prim) in ('M_kit', 'M_Luleci'):
                mesh = glb.read(prim)
                n = mark(mesh, next((w for k, w in WEIGHT.items() if name.startswith(k)), 1), name.startswith('K_wire'))
                if n:
                    glb.write_prim(prim, mesh, 14)  # 1 mm, as exported
                    total += n
    print('thin parts:', total, 'triangles')
