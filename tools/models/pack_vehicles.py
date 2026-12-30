"""Adds what the game's camera and shadow map need to the player vehicles (public/models/vehicles/<id>.glb), in place:
  node `shadow`  body, wheel arches, wheels and rider as one coarse mesh: the shadow map's texels are 3-7 cm
and writes the phone set m/<id>.glb: the same file with the coat at 2048 (4096 with its mipmaps is 85 MB of texture
memory) and
  node `chase`   the body at half its triangles, for the chase view on a phone screen (the garage draws the full one);
                 its back, which the player looks at all the time, stays as it is, and
  node `lite`    (LITE only) the body coarser still, for the road on the two lowest graphics tiers.
carModel.ts merges both into the body's buffers. Run after a vehicle's build (tools/vehicles/build_<id>.py):
  python tools/models/pack_vehicles.py [id ...] [--src folder with the built files] [--out public/models/vehicles]
"""
import io

from PIL import Image

from pack_lib import *

IDS = ('sedan', 'taxi', 'hatch', 'minivan', 'van', 'esuv', 'muscle', 'moto', 'super')
SHADOW = 1600  # triangles
SHADOW_PARTS = {'wheel_': 100, 'liners': 200, 'rider': 500}  # without the liners the sun shines through the arches
TWO_SIDED = ('wheel_', 'liners')  # their own material is, the paint that draws `shadow` is not: both windings
SHADOW_ERROR = 0.02  # m; the sun's normal bias (lighting.ts) is 0.03
CHASE = 26000
BACK = .4  # of the length, from the rear: what faces backwards there is the car's back
CHASE_ERROR = 0.01  # m (a pixel is about 1 cm at the car on a phone)
CHASE_WEIGHTS = (.2, .2, .2, 8, 8, .1)  # normal (dents show up in the light first), uv, paint shade, against metres
LITE = {'super': (15000, 5500)}  # triangles of all of it and of its back
LITE_ERROR = .03  # m
COAT = 2048
COAT_QUALITY = 90
BITS = (14, 10, 14, 8, 8)

argv = sys.argv[1:]


def option(name, default):
    return Path(argv.pop(argv.index(name) + 1)) if name in argv else default


out = option('--out', ROOT / 'public/models/vehicles')
src = option('--src', out)
ids = [a for a in argv if not a.startswith('--')] or IDS


def welded(m):
    """Positions only, one vertex per place."""
    key, first, inv = np.unique(np.round(m.P * 1e4).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    return m.P[first], inv.reshape(-1)[m.I]


def coarse(m, target):
    P, I = welded(m)
    I = simplify(P, np.zeros((len(P), 1)), [0], I, target, SHADOW_ERROR, options=['Prune'])
    a, I = compact({'P': P}, I)
    return a['P'], I


def back(m):
    """Vertices of the car's back."""
    a, b, c = (m.P[m.I[:, i]] for i in range(3))
    n = np.cross(b - a, c - a)
    z, z0 = (a + b + c)[:, 2] / 3, m.P[:, 2].min()
    out = np.zeros(len(m.P), bool)
    out[m.I[(n[:, 2] < -.35 * np.linalg.norm(n, axis=1)) & (z < z0 + BACK * np.ptp(m.P[:, 2]))]] = True
    return out


def attrs(m):
    return {'POSITION': m.P, 'NORMAL': m.N, 'TEXCOORD_0': m.UV, 'COLOR_0': m.C}


def at(nd):
    return np.array(nd.get('translation', (0, 0, 0)), np.float32)


(out / 'm').mkdir(parents=True, exist_ok=True)
for vid in ids:
    g = T.Glb(src / f'{vid}.glb')
    nodes = dict(g.nodes())
    assert 'shadow' not in nodes, f'{vid} is already packed: pass --src with the built file'
    body = nodes['body']
    prim, = g.prims(body)
    full = g.read(prim)
    P, I = coarse(full, SHADOW)
    P, I = [P], [I]
    for n, nd in nodes.items():
        target = next((t for k, t in SHADOW_PARTS.items() if n.startswith(k)), 0)
        if target:
            p, i = coarse(g.read(g.prims(nd)[0]), target)
            if n.startswith(TWO_SIDED):
                i = np.concatenate([i, i[:, ::-1]])
            I.append(i + sum(map(len, P)))
            P.append(p + at(nd) - at(body))
    P, I = np.concatenate(P), np.concatenate(I)
    zero = np.zeros((len(P), 4), np.float32)
    shadow = {'POSITION': P, 'NORMAL': zero[:, :3] + [0, 1, 0], 'TEXCOORD_0': zero[:, :2], 'COLOR_0': zero.astype(np.uint16)}
    shadow['NORMAL'] = shadow['NORMAL'].astype(np.float32)

    def packed():
        w = Writer.open(src / f'{vid}.glb')
        w.add('shadow', [{**w.draco(shadow, I, BITS), 'material': prim['material']}], translation=[float(x) for x in at(body)])
        return w

    packed().save(out / f'{vid}.glb')
    w = packed()
    keep = back(full)
    target = CHASE + keep[full.I].all(1).sum() / 2  # the rest of the body gets the same share as without it
    J = simplify(full.P, np.concatenate([full.N, full.UV, full.C[:, :1] / 65535], 1), CHASE_WEIGHTS, full.I, target, CHASE_ERROR, lock=keep)
    a, J = compact(attrs(full), J)
    w.add('chase', [{**w.draco(a, J, BITS), 'material': prim['material']}], translation=[float(x) for x in at(body)])
    if vid in LITE:
        total, rear = LITE[vid]
        data = np.concatenate([full.N, full.UV, full.C[:, :1] / 65535], 1)
        other = len(full.I) - keep[full.I].all(1).sum()
        L = simplify(full.P, data, CHASE_WEIGHTS, full.I, other + rear, LITE_ERROR, lock=~keep)
        L = simplify(full.P, data, CHASE_WEIGHTS, L, total, LITE_ERROR, lock=keep)
        a, L = compact(attrs(full), L)
        w.add('lite', [{**w.draco(a, L, BITS), 'material': prim['material']}], translation=[float(x) for x in at(body)])
        print(f'{vid}: lite {len(L)} triangles')
    im = w.doc['images'][0]
    assert im['name'].startswith('coat')
    pic, buf = Image.open(io.BytesIO(w.views[im['bufferView']])), io.BytesIO()
    pic.resize((COAT, COAT), Image.LANCZOS).save(buf, 'WEBP', quality=COAT_QUALITY, method=6)
    w.views[im['bufferView']] = buf.getvalue()
    w.save(out / 'm' / f'{vid}.glb')
    print(f'{vid}: body {len(full.I)}, chase {len(J)}, shadow {len(I)} triangles')
