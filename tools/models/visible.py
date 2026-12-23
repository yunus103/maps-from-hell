"""Blender helper of pack_skyline.py: which triangles any of the viewpoints can see. A triangle stays when a ray from a
viewpoint on its front side reaches one of its sample points past every other triangle.
  blender --background --factory-startup --python visible.py -- <in.npz: tris (n,3,3), eyes (m,3)> <out.npy>
"""
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

NEAR_HIT = 0.4  # m: a hit this close to the sample is the wall the sample lies on (window lights sit just off theirs)
SPACING = 2.5  # m between sample points on a triangle
MAX_SPLIT = 14

src, dst = sys.argv[sys.argv.index('--') + 1:]
data = np.load(src)
tris, eyes = data['tris'].astype(np.float64), data['eyes'].astype(np.float64)
n = len(tris)
bvh = BVHTree.FromPolygons([Vector(p) for p in tris.reshape(-1, 3)], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(n)], all_triangles=True)
normal = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
front = normal @ eyes.T - (normal * tris[:, 0]).sum(1)[:, None] > 0
eye = [Vector(e) for e in eyes]


def samples(t):
    """Centres of the triangle's sub-triangles: an even spread that stays off the edges."""
    k = int(np.clip(np.ceil(max(np.linalg.norm(t[i] - t[i - 1]) for i in range(3)) / SPACING), 1, MAX_SPLIT))
    for i in range(k):
        for j in range(k - i):
            for a, b in ((i + 1 / 3, j + 1 / 3), (i + 2 / 3, j + 2 / 3))[:1 if i + j == k - 1 else 2]:
                yield Vector(t[0] + (t[1] - t[0]) * a / k + (t[2] - t[0]) * b / k)


keep = np.zeros(n, bool)
recent = []  # eyes that saw the last triangles: neighbours are mostly seen from the same place
for i in range(n):
    spots = list(samples(tris[i]))
    order = [e for e in recent if front[i, e]] + [e for e in np.flatnonzero(front[i]) if e not in recent]
    for e in order:
        for p in spots:
            d = p - eye[e]
            hit = bvh.ray_cast(eye[e], d, d.length - NEAR_HIT)
            if hit[0] is None:
                keep[i] = True
                break
        if keep[i]:
            recent = [e] + [r for r in recent if r != e][:7]
            break
np.save(dst, keep)
print('visible', keep.sum(), 'of', n)
