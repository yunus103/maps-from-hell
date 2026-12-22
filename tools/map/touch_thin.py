"""Touch pass: thin parts on buildings (grille and railing bars, glazing bars, pipes) carry their width in the vertex alpha,
which nothing else reads. cityMap.ts (thinParts) fades them out where they are about a pixel wide and would only sparkle.
Alpha 1 = an ordinary surface, else width / FULL. Poles, wires and props keep: they would leave things hanging in the air.
"""
import re

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

FULL = .5  # m, as THIN_FULL in cityMap.ts
WIDEST = .09
LONG = .25
BUILDING = re.compile('K_(facade|ground|corner|dress|roof|shop|shed|cumba|balcony|canopy|grille|ac|lodu|lodm|drainpipe)(_|$)')


def mark(mesh):
    """Sets the alpha of a mesh's thin parts; returns their triangle count."""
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
    alpha = np.where(thin, np.maximum(width / FULL * 65535, 1), 65535)
    mesh.C = mesh.C.copy()
    mesh.C[:, 3] = alpha[of].astype(np.uint16)
    return int(faces[thin].sum())


def kit(glb):
    total = 0
    for name, node in glb.nodes():
        if not BUILDING.match(name):
            continue
        for prim in glb.prims(node):
            if glb.material(prim) in ('M_kit', 'M_Luleci'):
                mesh = glb.read(prim)
                n = mark(mesh)
                if n:
                    glb.write_prim(prim, mesh, 14)  # 1 mm, as exported
                    total += n
    print('thin parts:', total, 'triangles')
