"""Sculpted crowns for the three kit trees. Keep the original trunks, beds and shadows."""
from math import cos, sin, tau
from random import Random

import bmesh
import bpy
from mathutils import Vector

from kit_lib import G, card_uv, pal_uv, to_mesh
from kit_modules import leaf_card_lit


# Seed and dimensions match the branch forks in kit_modules.p_tree.
TREES = {
    "K_tree": (21, 5.2, 1.7, 5, 2.4, 7),
    "K_tree_park": (7, 7.5, 2.6, 6, 2.8, 17),
    "K_tree_plane": (3, 10., 4.2, 7, 3.2, 16),
}


def _cluster(g, rng, centre, r, depth, cards, light):
    # Staggered pentagons make a rounded asymmetrical volume with just 20 triangles.
    phase = rng.random() * tau
    extent = Vector((r * rng.uniform(.89, 1.08), r, depth))
    rings = []
    for level in range(2):
        ring = []
        for j in range(5):
            a = phase + tau * (j + .5 * level) / 5
            s = rng.uniform(.83, 1.)
            d = Vector((cos(a) * s, sin(a) * s, level * .86 - .43 + rng.uniform(-.1, .1)))
            ring.append(centre + d * extent)
        rings.append(ring)
    lo, hi = rings
    bottom = centre + Vector((0, 0, -depth * .88))
    top = centre + Vector((r * .12, -r * .1, depth))
    span = (bottom.z, top.z)

    def surface(*points):
        colors = []
        for p in points:
            t = (p.z - bottom.z) / (top.z - bottom.z)
            colors.append(((.16 + .77*t) * light, (.34 + .62*t) * light, .68 - .29*t, 1))
        g._push([tuple(p) for p in points], [pal_uv("plant", p, span) for p in points],
                colors, 0, True)

    for j in range(5):
        surface(bottom, lo[j], lo[j-1])
        surface(lo[j-1], lo[j], hi[j-1])
        surface(hi[j-1], lo[j], hi[j])
        surface(hi[j-1], hi[j], top)

    # Broad cutout sprays only on the perimeter. The opaque core keeps the
    # crown readable at a distance when mipmaps eat away the individual leaves.
    def shades(p):
        t = max(0., min(1., (p.z - bottom.z) / (top.z - bottom.z)))
        return ((.53 + .95*t)*light, (.78 + .54*t)*light, 1.07 - .33*t, 1.)

    for j in range(cards):
        a = phase + j * 2.399963
        z = 1.52 * (j + .5) / cards - .68
        h = (1 - z*z)**.5
        d = Vector((cos(a)*h, sin(a)*h, z))
        pos = centre + d * extent * rng.uniform(.8, .97)
        leaf_card_lit(g, pos, d, r*rng.uniform(.69, .99), rng.uniform(-.62, .62), shades)


def dress_tree(ob, name):
    if name not in TREES:
        return
    seed, height, radius, n, fork, cards = TREES[name]
    rng = Random(seed)
    lean = Vector((rng.uniform(-.25, .25), rng.uniform(-.25, .25), 0))
    plane = name == "K_tree_plane"
    if plane:
        for _ in range(6):  # Three bent trunk segments in the plane tree
            rng.random()
    clusters = []
    mid = (height + fork) * .5
    for i in range(n):
        a = i * tau/n + rng.uniform(-.35, .35)
        dist = radius * rng.uniform(.45, .62)
        z = mid + rng.uniform(-.25, .35) * (height - fork) * .5
        c = lean + Vector((dist*cos(a), dist*sin(a), z))
        clusters.append((c, radius * rng.uniform(.5, .62)))
    clusters.append((lean + Vector((0, 0, height - radius*.55)), radius*.6))
    if plane:
        clusters.append((lean + Vector((0, 0, mid)), radius*.55))

    g = G()
    for i, (c, r) in enumerate(clusters):
        depth = r * (.79 if plane else 1.09)
        if i == n:
            depth = height - c.z
        light = rng.uniform(.81, .97) if i != n else 1.
        _cluster(g, rng, c, r, depth, cards, light)
        if i < n and (plane or name == "K_tree_park"):
            # Lower lateral tufts soften the outline of the mature specimens.
            out = Vector((c.x - lean.x, c.y - lean.y, 0)).normalized()
            _cluster(g, rng, c + out*r*.69 - Vector((0, 0, depth*.4)),
                     r*.55, depth*.54, 6, light*.93)

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv = bm.loops.layers.uv["UVMap"]
    u0, v0 = card_uv("tree", 0, 0)
    u1, v1 = card_uv("tree", 1, 1)
    old = [f for f in bm.faces if f.material_index == 0 and
           all(u0 <= l[uv].uv.x <= u1 and v0 <= l[uv].uv.y <= v1 for l in f.loops)]
    assert old, name
    bmesh.ops.delete(bm, geom=old, context="FACES")
    mesh = to_mesh(g, name + "_crown")
    bm.from_mesh(mesh)
    bm.to_mesh(ob.data)
    bm.free()
    bpy.data.meshes.remove(mesh)
    ob.data.update()
