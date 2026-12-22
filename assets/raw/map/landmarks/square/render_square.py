# Renders of the square group in its context: appends square.blend's LM_VIS into the context cut and renders the
# views below; writes renders/r<N>_*.png and renders/r<N>_index.json.
#   blender -b --factory-startup --python-exit-code 1 -P render_square.py -- <round> [view,view,...]
# A view list renders only those views (the index is left untouched).
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "map"))
import lm_lib  # noqa: E402

K = (36.0, 4.0)
B = (148.0, 6.0)
I_ = (82.2, -113.0)


def at(o, yaw_fwd, x, y, z):
    """Point in a monument's frame: x to its right, y along its front direction, z up."""
    f = Vector((yaw_fwd[0], yaw_fwd[1])).normalized()
    r = Vector((f.y, -f.x))
    return (o[0] + r.x * x + f.x * y, o[1] + r.y * x + f.y * y, z)


def fwd(yaw):
    a = math.radians(yaw)
    return (math.sin(a), -math.cos(a))


KF, BF = fwd(-44.0), fwd(-5.0)           # KARTAL_YAW of build_square.py, the admiral's heading
IU = (Vector((82.0, -112.0)) - Vector((74.0, -74.0))).normalized()
IF = (-IU.x, -IU.y)                                   # the portal faces back up the pier
IO = (74.0 + IU.x * 36.5, -74.0 + IU.y * 36.5)        # building front centre

# name: (kind, ref, what, cam, target, lens)
VIEWS = {
    "ref_kartal_side": ("ref", "kartal/01_kartal_statue_rock_bed.jpg", "Kartal from beside its bed: the eagle's profile, wings up, the boulder and gravel, the planting bed running away",
                        at(K, KF, -10.0, 1.5, 1.6), (36.0, 4.0, 3.8), 24),
    "ref_kartal_front": ("ref", "kartal/02_front_opening_press.jpg", "Kartal head-on: the V of the tube wings, head and talons, the plaque on the boulder",
                         at(K, KF, 0.0, 10.5, 1.7), (36.0, 4.0, 4.0), 26),
    "ref_kartal_cutscene": ("ref", "kartal/03_side_profile_press.jpg", "Kartal from the meydan_meet cutscene camera (east), the marks in front stay clear",
                            (51.5, 1.0, 1.9), (40.0, 4.2, 2.6), 24),
    "ref_barbaros_portrait": ("ref", "barbaros/03_monument_portrait.jpg", "Barbaros from the south-west: the stele, the prow pedestal, the three bronzes, the steps and the flag",
                              at(B, BF, 7.0, 13.0, 1.7), at(B, BF, 0.0, 0.0, 5.0), 24),
    "ref_barbaros_front": ("ref", "barbaros/08_monument_pd.jpg", "Barbaros from the front (sea side): the admiral between the levents, the banner, the stele behind",
                           at(B, BF, 0.0, 16.0, 1.7), at(B, BF, 0.0, 0.0, 5.2), 30),
    "ref_iskele_front": ("ref", "iskele/02_pier_sep2021_2.jpg", "the terminal's land front from the pier: two wings, the portal between its towers, the Şehir Hatları board",
                         at(IO, IF, 4.0, 24.0, 1.7), at(IO, IF, 0.0, -4.0, 5.0), 22),
    "ref_iskele_portal": ("ref", "iskele/06_pier_2022.jpg", "the portal close: keel-arch lattice, the BEŞİKTAŞ İSKELESİ band, the çini frieze, the doors",
                          at(IO, IF, 0.0, 9.0, 1.6), at(IO, IF, 0.0, -2.0, 5.4), 24),
    "ref_iskele_sea": ("ref", "iskele/07_iskele_wlm2026.jpg", "from the Bosphorus: the head, its railing, the roofs, the lantern, the berthed vapur",
                       at(IO, IF, -18.0, -75.0, 3.0), at(IO, IF, 4.0, -6.0, 4.0), 40),
    "ref_barbaros_reliefs": ("ref", "barbaros/07_monument_2022_b.jpg", "the pedestal's flank: the gun-crew relief sunk into the stone, the prow, the cornice",
                             at(B, BF, 7.5, 2.0, 2.4), at(B, BF, 2.2, -1.6, 2.4), 28),
    "ref_barbaros_back": ("ref", "barbaros/02_square_nov2024.jpg", "the back (Bulvar side): the inscription on the base block, the stele",
                          at(B, BF, -1.5, -15.0, 1.8), at(B, BF, 0.0, 0.0, 4.6), 26),
    "ref_turbe": ("ref", "barbaros/10_turbe_5155.jpg", "the türbe from its gate: porch, octagon, two rows of windows, lead cornices and dome",
                  (150.5, 37.5, 2.4), (156.0, 24.5, 4.6), 26),
    "ref_iskele_lantern": ("ref", "iskele/08_kadikoy_iskelesi_panoramio.jpg", "the wing's side: timber bay on corbels, the glazed octagon and stone lantern of the sea corner",
                           at(IO, IF, -33.0, -2.0, 4.5), at(IO, IF, -12.0, -8.0, 5.0), 28),
    "ref_vapur": ("ref", None, "the vapur Beşiktaş-1 from the shore (ref: Commons photo in kabatas/refs/kabatas_iskele/07_vapur_besiktas_I_2019.jpg)",
                  (93.0, -58.0, 5.0), (110.0, -108.0, 5.0), 28),
    "street_kartal_hero": ("street", None, "hero: Beşiktaş Cd. eastbound past the square, the eagle, its bed and flags on the right (27 m)",
                           ((12.0, 16.75), 0.0, (22.0, 19.25)), None, 66),
}


def visible(cam, tgt):
    """True when nothing but this group's own meshes stands between the camera and the target point."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    o = Vector(cam)
    d = Vector(tgt) - o
    L = d.length
    hit, loc, _, _, ob, _ = sc.ray_cast(dg, o, d.normalized(), distance=L)
    return (not hit) or ob.name.startswith("lmx_") or (loc - o).length > L - 1.5


def street_views():
    """Chase views from the road graph: per landmark, road points 18-75 m away whose heading keeps the landmark
    inside the frame (<= 40 deg off-axis) with a clear line of sight from the chase camera to it; the best per road
    (two roads at most), scored on off-axis angle, distance and how much of the landmark is unobstructed."""
    data = json.load(open(lm_lib.CITY_JSON, encoding="utf-8"))
    out = {}
    for tag, tgt, zs, dmin, dmax in (("kartal", K, (2.5, 4.5, 6.0), 18.0, 55.0), ("barbaros", B, (4.0, 7.0, 10.5), 22.0, 65.0),
                                     ("iskele", I_, (4.0, 7.0, 11.0), 25.0, 75.0)):
        best = {}
        for e in data["edges"]:
            pts = [Vector((p[0], -p[2], p[1])) for p in e["pts"]]
            name = e.get("name", "") or "road"
            for a, b in zip(pts, pts[1:]):
                L = (b - a).length
                if L < 1e-3:
                    continue
                n = max(1, int(L / 4.0))
                for i in range(n + 1):
                    p = a.lerp(b, i / n)
                    for d in ((b - a).normalized(), (a - b).normalized()):   # two-way roads: both headings
                        to = Vector((tgt[0] - p.x, tgt[1] - p.y, 0.0))
                        dist = to.length
                        if not dmin <= dist <= dmax:
                            continue
                        ang = math.degrees(math.acos(max(-1.0, min(1.0, to.normalized().dot(Vector((d.x, d.y, 0.0)))))))
                        if ang > 40.0:
                            continue
                        hd = (p.x + d.x * 10.0, p.y + d.y * 10.0)
                        cam, _ = lm_lib.chase_view((p.x, p.y), p.z, hd)
                        vis = sum(visible(cam, (tgt[0], tgt[1], z)) for z in zs)
                        if vis < 2:
                            continue
                        score = ang + 0.2 * abs(dist - (dmin + dmax) / 2) - 12.0 * vis
                        if name not in best or score < best[name][0]:
                            best[name] = (score, (p.x, p.y), p.z, hd, dist, ang, vis)
        for name, (score, xy, z, hd, dist, ang, vis) in sorted(best.items(), key=lambda kv: kv[1][0])[:1]:
            key = "street_%s_%s" % (tag, "".join(c if c.isalnum() else "_" for c in name.lower())[:24])
            out[key] = ("street", None, "%s from %s (%.0f m, %.0f deg off-axis)" % (tag, name, dist, ang), (xy, z, hd), None, 66)
    out["street_iskele_cutscene"] = ("street", None, "iskele_arrival cutscene camera on the pier, looking at the portal",
                                     None, None, None)
    return out


def inside(poly, x, y):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def setup():
    lm_lib.link_context("square")
    with bpy.data.libraries.load(os.path.join(HERE, "square.blend"), link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c in ("LM_VIS",)]
    for c in dst.collections:
        bpy.context.scene.collection.children.link(c)
    # preview of the patch's dress_clear: the kit placements it drops leave the render too
    with open(os.path.join(HERE, "patch.json"), encoding="utf-8") as f:
        rules = json.load(f).get("dress_clear", [])
    bpy.context.view_layer.update()   # appended instances have no world matrix until the scene is evaluated
    for o in list(bpy.data.collections["DRESSING"].all_objects):
        ic = o.instance_collection.name if o.instance_collection else o.name
        p = o.matrix_world.translation
        for r in rules:
            if any(ic.startswith(k) for k in r["kinds"]) and inside(r["poly"], p.x, p.y):
                o.hide_render = True
                print("DRESS_CLEAR", o.name, ic, round(p.x, 1), round(p.y, 1))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    rnd = int(argv[0]) if argv else 1
    only = set(argv[1].split(",")) if len(argv) > 1 else None
    setup()
    views = dict(VIEWS)
    views.update(street_views())
    for f in os.listdir(os.path.join(HERE, "renders")) if not only else []:   # stale street views of this round
        if f.startswith("r%d_street_" % rnd):
            os.remove(os.path.join(HERE, "renders", f))
    index = []
    for name, (kind, ref, what, cam, tgt, lens) in views.items():
        if name == "street_iskele_cutscene":
            cam, tgt, fov, ln = (81.87, -89.54, 1.85), (82.0, -112.0, 3.15), 66, None
        elif kind == "street":
            (xy, z, hd) = cam
            cam, tgt = lm_lib.chase_view(xy, z, hd)
            fov, ln = 66, None
        else:
            fov, ln = None, lens
        fn = "r%d_%s.png" % (rnd, name)
        index.append({"file": fn, "kind": kind, "ref": ("refs/" + ref) if ref else None, "what": what})
        if only and name not in only:
            continue
        print("VIEW", name, [round(v, 2) for v in cam], [round(v, 2) for v in tgt], what)
        lm_lib.render(os.path.join(HERE, "renders", fn), cam, tgt, fov_y=fov, lens=ln)
    if not only:
        with open(os.path.join(HERE, "renders", "r%d_index.json" % rnd), "w", encoding="utf-8") as f:
            json.dump(index, f, indent=1, ensure_ascii=False)


main()
