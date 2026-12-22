"""blender -b -t 4 --factory-startup -P tools/map/pilot/preview.py -- <outDir> [view ...] [--lots=L0,L1] [--far]
Street previews without export or bake. Views: ref top mid low up, front:<lot id>, corner:<lot id>. Default: ref mid."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import blend
from core import G
from street_site import Site

args = sys.argv[sys.argv.index('--') + 1:]
opts = dict(a[2:].split('=') if '=' in a else (a[2:], '') for a in args if a.startswith('--'))
out, *views = [a for a in args if not a.startswith('--')]
Path(out).mkdir(parents=True, exist_ok=True)
site = Site()
lots = site.lots()
ground = G('ground')
for n in ('city_road', 'city_sidewalk', 'city_stairs', 'city_land'):
    for f in site.meshes.get(n, []):
        s, off = site.locate(*f[0][:2])
        if -30 < s < 150 and abs(off) < 60:
            ground.face(f, 'plain', {'city_road': 0xA79A92, 'city_sidewalk': 0xD9A98C}.get(n, 0xCDB79A), nrm=(0, 0, 1))
blend.to_objects(ground)
pick = [l for l in lots if not opts.get('lots') or l.id in opts['lots'].split(',')]
try:
    import houses
    for l in pick:
        blend.to_objects(houses.build(l, site, 0 if 'far' in opts else 1))
except ModuleNotFoundError as e:
    print('no houses', e)
try:
    import props
    for g in props.build(site, lots, 0 if 'far' in opts else 1):
        blend.to_objects(g)
except ModuleNotFoundError as e:
    print('no props', e)


def eye(s, off, h):
    x, y = site.at(s, off)
    return x, y, site.ground(x, y) + h


V = dict(ref=(eye(4, 1.5, 5.6), eye(58, -1, 1.5), 50), top=(eye(2, 0, 3.4), eye(40, 0, 1.6), 60),
         mid=(eye(30, 0, 3.2), eye(62, 0, 1.6), 60), low=(eye(62, 0, 3.2), eye(98, 0, 1.6), 60),
         up=(eye(98, 0, 2.6), eye(60, 0, 3), 60))
for v in views or ['ref', 'mid']:
    kind, _, id = v.partition(':')
    if id:
        l = next(q for q in lots if q.id == id)
        dx = 0 if kind == 'front' else l.w * 1.1
        p, q, fov = l.frame((l.w / 2 + dx, -11, 3.5)), l.frame((l.w / 2, 0, 4.6)), 60
    else:
        p, q, fov = V[v]
    blend.render(Path(out) / f"{v.replace(':', '_')}.jpg", p, q, fov)
    print('rendered', v)
print('tris', {o.name: len(o.data.polygons) for o in blend.bpy.data.objects if o.type == 'MESH' and o.name != 'ground:a'})
