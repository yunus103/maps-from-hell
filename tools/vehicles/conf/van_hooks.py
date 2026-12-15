# Panelvan: Tripo put a roof antenna on it (thin rod + sail); it reads as a black fin once glass/interior see it.
# The rod goes, the hole it leaves is capped, and its base is pressed into the roof and repainted with roof texture.
import bmesh
from mathutils import Vector


def before_classify(body, **_):
    bm = bmesh.new()
    bm.from_mesh(body.data)
    uvl = bm.loops.layers.uv.active
    rod = [f for f in bm.faces if min(v.co.z for v in f.verts) > 2.15]
    edges = {e for f in rod for e in f.edges}
    bmesh.ops.delete(bm, geom=rod, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    caps = bmesh.ops.holes_fill(bm, edges=[e for e in edges if e.is_valid and e.is_boundary], sides=0)["faces"]
    roof_ref = Vector((0, 0.5, 2.145))
    roof_face = min(bm.faces, key=lambda f: (f.calc_center_median() - roof_ref).length)
    roof_uv = roof_face.loops[0][uvl].uv.copy()
    base = [f for f in bm.faces if 0.3 < f.calc_center_median().x < 0.6 and -0.6 < f.calc_center_median().y < 0.0
            and f.calc_center_median().z > 2.1]
    for f in set(base) | set(caps):
        for l in f.loops:
            l[uvl].uv = roof_uv
            l.vert.co.z = min(l.vert.co.z, 2.143)
    bm.to_mesh(body.data)
    bm.free()
    print(f"[finish] van: removed {len(rod)} antenna faces, capped {len(caps)}, repainted {len(base)}", flush=True)
