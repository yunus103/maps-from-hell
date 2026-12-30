"""Builds a car the daily track gives away (src/game/builds.ts) from a raw Tripo model whose wheels are fused with the
body: conf/<id>.json holds everything that belongs to one car (metres, +Z the nose, +Y up).

  python tools/vehicles/build_won_car.py super [--work DIR] [--from STAGE] [--to STAGE]
  python tools/models/pack_vehicles.py super --src <work>          shadow, chase and lite; writes public/models/vehicles

  cut    the raw position/normal/UV tuples as they are; the wheels leave along the body's own arch line and new wheels,
         brakes and liners (won_wheel.py) take their place
  bake   Cycles, on the dense mesh: creases, occlusion and what no eye can reach (won_bake.py)
  slim   without the unseen faces, meshoptimizer brings the body down
  coat   the albedo unmixed into grey paint and the rest, with the share of paint in alpha (src/coat.ts); every border and
         panel gap is drawn anew (won_lines.py)
  scrap  the same car as a wreck, painted in object space, so no texture island shows
  save   <work>/<id>.glb for pack_vehicles.py, its normals calmed along the borders and on the dents (won_lines.py);
         <id>_scrap.webp and its phone size straight into public/models/vehicles

No surface is smoothed, reprojected or scaled up. Needs numpy, scipy, Pillow, node and Blender."""
import argparse
import io
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'models')]
import won_lines as lines  # noqa: E402
import won_wheel as kit  # noqa: E402
from pack_lib import ROOT, Writer, compact, simplify  # noqa: E402

BLENDER = 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'
SHIPPED = ROOT / 'public/models/vehicles'
SIZE = 4096
STAGES = ('cut', 'bake', 'slim', 'coat', 'scrap', 'save')
SIDES = (('FL', 1, 'front'), ('FR', -1, 'front'), ('RL', 1, 'rear'), ('RR', -1, 'rear'))
RAYS = np.radians(np.arange(-90, 271))  # round a hub: 0 to the nose, 90 up


# ---------------------------------------------------------------- the raw model
def read_raw(path, length):
    data = Path(path).read_bytes()
    size, = struct.unpack_from('<I', data, 12)
    doc, blob = json.loads(data[20:20 + size]), data[28 + size:]
    (prim,), = [m['primitives'] for m in doc['meshes']]

    def view(i):
        v = doc['bufferViews'][i]
        return blob[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]

    def read(i, width, kind='<f4'):
        a = doc['accessors'][i]
        return np.frombuffer(view(a['bufferView']), kind, a['count'] * width, a.get('byteOffset', 0)).reshape(-1, width)

    at, mat = prim['attributes'], doc['materials'][prim['material']]
    pbr = mat['pbrMetallicRoughness']
    pics = {}
    for name, tex in (('albedo', pbr['baseColorTexture']), ('rough_metal', pbr['metallicRoughnessTexture']), ('normal', mat['normalTexture'])):
        pics[name] = Image.open(io.BytesIO(view(doc['images'][doc['textures'][tex['index']]['source']]['bufferView']))).convert('RGB')
        assert pics[name].size == (SIZE, SIZE)
    P = read(at['POSITION'], 3) * length
    assert np.allclose(P.min(0) + P.max(0), [0, P[:, 1].max(), 0], atol=.002), 'not centred on the ground'
    return P, read(at['NORMAL'], 3), read(at['TEXCOORD_0'], 2), read(prim['indices'], 1, '<u4').reshape(-1, 3).astype(np.int64), pics


# ---------------------------------------------------------------- wheels
def section(P, F, x, side, z):
    """The outline of one side at |x| as segments (n, 2, (z, y)), near z."""
    f = F[np.abs(P[F][:, :, 2].mean(1) - z) < .62]
    d = P[f][:, :, 0] * side - x
    s = d > 0
    crossed = (s.sum(1) % 3) > 0
    f, d, s = f[crossed], d[crossed], s[crossed]
    odd, i = np.where(s.sum(1) == 1, s.argmax(1), (~s).argmax(1)), np.arange(len(f))
    ends = []
    for k in (1, 2):
        a, b = odd, (odd + k) % 3
        t = d[i, a] / (d[i, a] - d[i, b])
        ends.append(P[f[i, a]] + (P[f[i, b]] - P[f[i, a]]) * t[:, None])
    return np.stack(ends, 1)[:, :, [2, 1]]


def walls(P, F, x, side, hub, r):
    """Distance from the hub to the first surface outside the tyre, along RAYS, in the section at |x|."""
    s = section(P, F, x, side, hub[0]) - hub
    a = np.degrees(np.unwrap(np.arctan2(s[..., 1], s[..., 0]), axis=1)) + 90  # as an index into RAYS
    rho = np.hypot(s[..., 0], s[..., 1])
    first, last = np.ceil(a.min(1)).astype(int), np.floor(a.max(1)).astype(int)
    out = np.full(len(RAYS), np.inf)
    for k in range(int((last - first).max(initial=-1)) + 1):
        i = np.flatnonzero(first + k <= last)
        t = (first[i] + k - a[i, 0]) / np.where(a[i, 1] == a[i, 0], 1, a[i, 1] - a[i, 0])
        q = rho[i, 0] + (rho[i, 1] - rho[i, 0]) * t
        near = (q > r + .010) & (q < r + .10)
        np.minimum.at(out, (first[i] + k)[near] % 360, q[near])
    out[360] = out[0]
    return out


def measure(P, F, conf):
    """Per axle: hub, tyre radius, the arch line both sides share and where the fender's lip stands."""
    out = {}
    for axle, w in conf['wheels'].items():
        near = (np.abs(P[:, 0]) > w['depths'][0]) & (np.abs(P[:, 0]) < 1.04) & (np.abs(P[:, 2] - w['z']) < .5)
        # a tyre keeps its height however far the wheel is turned; its foot is flattened, its crown is not
        tyre = near & (np.hypot(P[:, 2] - w['z'], P[:, 1] - w['r']) < w['r'] + .006)
        r = P[tyre, 1].max() / 2
        z = [P[tyre & (P[:, 0] * s > 0), 2] for s in (1, -1)]
        z = np.mean([(q.min() + q.max()) / 2 for q in z])
        hub = np.array([z, r])
        # the arch runs straight inwards: the turned tyre touches it in places, never on both sides at one depth
        cuts = [walls(P, F, x, s, hub, r) for s in (1, -1) for x in w['depths']]
        edge = np.where(np.isfinite(cuts), cuts, 0).max(0)
        cuts = np.where(np.isfinite(cuts), cuts, np.nan)
        ends = []
        for way in (range(84, -1, -1), range(276, 361)):  # below the hub the wall drops nearly straight
            stand = edge[way[0]] * abs(np.cos(RAYS[way[0]]))
            end = way[0]
            for i in way[1:]:
                straight = stand / max(abs(np.cos(RAYS[i])), .05)
                q = cuts[:, i][np.abs(cuts[:, i] / straight - 1) < .03]
                edge[i] = np.median(q) if len(q) else straight
                if len(q):
                    stand, end = edge[i] * abs(np.cos(RAYS[i])), i
            ends.append(end)
        i0, i1 = ends
        # x of the outermost bit of that wall
        xs = np.arange(.70, 1.04, .006)
        rows = np.array([np.minimum(np.abs(walls(P, F, x, 1, hub, r) - edge), np.abs(walls(P, F, x, -1, hub, r) - edge)) < .004 for x in xs])
        lip = np.where(rows.any(0), xs[len(xs) - 1 - rows[::-1].argmax(0)], np.nan)
        known = np.isfinite(lip) & (np.arange(361) >= i0) & (np.arange(361) <= i1)
        lip = np.interp(np.arange(361), np.flatnonzero(known), ndimage.median_filter(lip[known], 9))
        out[axle] = {'z': float(z), 'r': float(r), 'edge': edge, 'lip': lip, 'ends': (i0, i1)}
        print(f'{axle}: hub z {z:.4f}, radius {r:.4f} = {r / conf["length"]:.4f} of the length, gap above '
              f'{edge[180] - r:.3f}, fore and aft {edge[90] - r:.3f} {edge[270] - r:.3f}, lip x {lip[180]:.3f}, '
              f'arch from {np.degrees(RAYS[i0]):.0f} to {np.degrees(RAYS[i1]):.0f} deg')
    return out


def drop_wheels(P, N, UV, F, axles, conf):
    """Takes tyre, rim, brake and the inner well away. The body keeps a strip of its own arch behind the lip, ended by a
    clean cut; not a face outside the arch is touched."""
    cut = conf['arch']
    for name, side, axle in SIDES:
        m = axles[axle]
        x = P[:, 0] * side
        a = np.degrees(np.arctan2(P[:, 1] - m['r'], P[:, 2] - m['z']))
        a = np.where(a < -90, a + 360, a) + 90
        rho = np.hypot(P[:, 2] - m['z'], P[:, 1] - m['r'])
        edge = np.interp(a, np.arange(361), m['edge'])
        deep = np.interp(a, np.arange(361), m['lip']) - cut['strip'] - x  # > 0: further in than the strip
        inside = (x > cut['back']) & (rho < edge + .012)
        zone = inside[F].all(1)
        wheel = zone & (rho[F].mean(1) < edge[F].mean(1) - .006)
        wall = zone & ~wheel
        F0, W = F[~zone], F[wall]
        s = deep[W] <= 0
        keep, cross = W[s.all(1)], np.flatnonzero(s.any(1) & ~s.all(1))
        # split the crossing triangles on the line; the new corners blend every attribute
        new_p, new_n, new_uv, new_f, seen = [], [], [], [], {}

        def on(i, j):
            key = (min(i, j), max(i, j))
            if key not in seen:
                i, j = key
                t = deep[i] / (deep[i] - deep[j])
                seen[key] = len(P) + len(new_p)
                for out, q in ((new_p, P), (new_n, N), (new_uv, UV)):
                    out.append(q[i] + (q[j] - q[i]) * t)
            return seen[key]

        for t in cross:
            f, k = W[t], s[t]
            i = int(k.argmax()) if k.sum() == 1 else int((~k).argmax())
            a0, b0, c0 = f[i], f[(i + 1) % 3], f[(i + 2) % 3]
            if k.sum() == 1:
                new_f.append((a0, on(a0, b0), on(a0, c0)))
            else:
                p, q = on(a0, b0), on(a0, c0)
                new_f += [(p, b0, c0), (p, c0, q)]
        P, N, UV = (np.concatenate([q, np.array(n, np.float32).reshape(-1, q.shape[1])]) for q, n in ((P, new_p), (N, new_n), (UV, new_uv)))
        F = np.concatenate([F0, keep, np.array(new_f, np.int64).reshape(-1, 3)])
        print(f'{name}: {wheel.sum()} faces of the wheel and {len(W) - len(keep)} of the well gone')
    # a turned wheel reaches further in than its well: its last shreds hang below the sills
    M = P[F]
    hang = (M[..., 1].min(1) < cut['belly']) & (np.abs(M[..., 0]).min(1) > cut['back'] - .12)
    hang &= np.min([np.hypot(M[..., 2] - m['z'], M[..., 1] - m['r']).max(1) - m['r'] for m in axles.values()], 0) < .02
    print(f'{hang.sum()} faces of tyre below the floor gone')
    F = F[~hang]
    # what hung on the wheels and is now in the air
    return P, N, UV, crumbs(P, F, cut.get('crumb', 400))


def crumbs(P, F, least):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, inv = np.unique(np.round(P * 1e5).astype(np.int64), axis=0, return_inverse=True)
    w = inv.reshape(-1)[F]
    n = w.max() + 1
    g = coo_matrix((np.ones(len(w) * 2), (np.r_[w[:, 0], w[:, 1]], np.r_[w[:, 1], w[:, 2]])), (n, n))
    lab = connected_components(g, directed=False)[1][w[:, 0]]
    big = np.bincount(lab)[lab] >= least
    print(f'{(~big).sum()} loose faces dropped')
    return F[big]


def new_wheels(axles, conf):
    parts, liners = {}, kit.Parts()
    for name, side, axle in SIDES:
        m, w = axles[axle], conf['wheels'][axle]
        r, width, face = m['r'], w['width'], m['lip'][180] - w['tuck']
        hub = face - width / 2
        P, N, C, I = kit.wheel(r, width).arrays(side)
        P[:, 0] += side * width / 2
        parts[f'wheel_{name}'] = (P, N, C, I), [side * hub, r, m['z']]
        half = kit.Parts()
        kit.brake(half, np.array([hub + .004, r, m['z']]), r, w['disc'], w['caliper'], conf['caliper'])
        i0, i1 = m['ends']
        pick = np.unique(np.linspace(i0, i1, 34).round().astype(int))
        line = np.stack([m['z'] + m['edge'][pick] * np.cos(RAYS[pick]), r + m['edge'][pick] * np.sin(RAYS[pick])], 1)
        kit.arch(half, line, m['lip'][pick] - conf['arch']['strip'] + .012, conf['arch']['back'], np.array([m['z'], r]))
        P, N, C, I = half.arrays(side)
        liners.P.append(P), liners.N.append(N), liners.C.append(C), liners.I.append(I + liners.n)
        liners.n += len(P)
        print(f'wheel_{name}: {len(parts["wheel_" + name][0][3])} triangles, hub {np.round(parts["wheel_" + name][1], 4).tolist()}')
    parts['liners'] = liners.arrays(), [0, 0, 0]
    return parts


def cut(conf, work):
    P, N, UV, F, pics = read_raw(conf['raw'], conf['length'])
    for k, im in pics.items():
        im.save(work / f'{k}.png', compress_level=1)
    axles = measure(P, F, conf)
    P, N, UV, F = drop_wheels(P, N, UV, F, axles, conf)
    parts = new_wheels(axles, conf)
    a, F = compact({'P': P, 'N': N, 'UV': UV}, F)
    np.savez(work / 'dense.npz', F=F, **a)
    np.savez(work / 'parts.npz', names=list(parts), at=np.array([p[1] for p in parts.values()]),
             **{f'{k}_{q}': v for k, p in parts.items() for q, v in zip('PNCI', p[0])})


def load(work):
    d, q = np.load(work / 'dense.npz'), np.load(work / 'parts.npz')
    return {k: d[k] for k in d}, {str(n): (tuple(q[f'{n}_{k}'] for k in 'PNCI'), at) for n, at in zip(q['names'], q['at'])}


# ---------------------------------------------------------------- body
def bake(conf, work, job='light'):
    (work / 'conf.json').write_text(json.dumps(conf), encoding='utf8')
    subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '-P', str(HERE / 'won_bake.py'), '--', str(work), job],
                   check=True, stdout=subprocess.DEVNULL)


def at_uv(picture, uv):
    q = np.clip((uv * SIZE).astype(int), 0, SIZE - 1)
    return picture[q[..., 1], q[..., 0]]


def unseen(d, light):
    """Faces no ray from outside reaches: folds and pockets under the skin, which would surface as specks later."""
    w = np.array([[1, 1, 1], [2.4, .3, .3], [.3, 2.4, .3], [.3, .3, 2.4]], np.float32) / 3
    return np.stack([at_uv(light[..., 2], np.einsum('ijk,j->ik', d['UV'][d['F']], q)) for q in w]).max(0) < .02


# ---------------------------------------------------------------- what the source only painted, badly
def panel(corners):
    """One flat quad: its four corners, the last two over the first two."""
    c = np.array(corners, np.float32)
    n = np.cross(c[1] - c[0], c[3] - c[0])
    return c, np.tile(n / np.linalg.norm(n), (4, 1)).astype(np.float32)


def plate_box(e):
    """A small box with a bevelled face, standing off the tail; its picture is drawn by position (regions with its `part`)."""
    (y0, z0), (y1, z1), x, t, b = e['low'], e['high'], e['half'], e['thick'], .004
    up = np.array([y1 - y0, z1 - z0]) / np.hypot(y1 - y0, z1 - z0)
    inner = ((-x + b, b), (x - b, b), (x - b, -b), (-x + b, -b))
    at = lambda px, lift, top, deep: (px, (y1 if top else y0) + up[0] * lift + up[1] * deep, (z1 if top else z0) + up[1] * lift + up[0] * deep)
    front = [at(px, l, k > 1, 0) for k, (px, l) in enumerate(inner)][::-1]
    rim = [at(px, 0, k > 1, b * .5) for k, px in enumerate((-x, x, x, -x))][::-1]
    back = [at(px, 0, k > 1, t) for k, px in enumerate((-x, x, x, -x))][::-1]
    out = [panel(front)]
    for ring, deeper in ((front, rim), (rim, back)):
        for k in range(4):
            j = (k + 1) % 4
            out.append(panel([ring[j], ring[k], deeper[k], deeper[j]]))
    uv = lambda c: np.stack([(x - c[:, 0]) / (2 * x), (y1 - c[:, 1]) / (y1 - y0)], 1)
    return [(c, n, uv(c)) for c, n in out]


def louvres(e):
    """Blades over the engine that rise towards the back, with a lip and an open gap under each."""
    zs, ys, ws = np.array(e['floor'], np.float32)[::-1].T
    floor, half = (lambda z: np.interp(z, zs, ys)), (lambda z: np.interp(z, zs, ws))
    out, count, reach = [], e['count'], e['blade']
    profile = [(0, .002), (.05, .014), (.94, .030), (1, .026), (1, .002)]  # share of the blade's length, height over the floor
    for i in range(count):
        z0 = e['start'] - i * e['step']
        z, y = np.array([(z0 - f * reach, floor(z0 - f * reach) + h) for f, h in profile], np.float32).T
        for k in range(len(profile) - 1):
            a, b = half(z[k]), half(z[k + 1])
            c, n = panel([(a, y[k], z[k]), (-a, y[k], z[k]), (-b, y[k + 1], z[k + 1]), (b, y[k + 1], z[k + 1])])
            v = (i + np.array([k, k, k + 1, k + 1]) / (len(profile) - 1) * .8 + .1) / count
            out.append((c, n, np.stack([.5 + c[:, 0] / (2 * ws.max()), v], 1)))
    return out


EXTRAS = {'plate': plate_box, 'louvres': louvres}


def vacancy(taken, size):
    """A free corner of the texture for a patch of `size` texels with some air round it; the wheels left plenty."""
    w, h = size
    s = np.pad(np.cumsum(np.cumsum(taken, 0, dtype=np.int64), 1), ((1, 0), (1, 0)))
    full = s[h:, w:] - s[:-h, w:] - s[h:, :-w] + s[:-h, :-w]
    y, x = np.unravel_index(np.argmin(full), full.shape)
    assert full[y, x] == 0, f'no room for {size}'
    return x, y


def extras(conf, taken):
    out = {k: [] for k in ('P', 'N', 'UV', 'I', 'part')}
    count = 0
    for k, e in enumerate(conf['extras']):
        w, h = e['texels']
        x, y = vacancy(taken, (w + 16, h + 16))
        taken[y:y + h + 16, x:x + w + 16] = True
        for c, n, uv in EXTRAS[e['shape']](e):
            out['P'].append(c), out['N'].append(n)
            out['UV'].append((np.array([x + 8, y + 8]) + .5 + uv * [w - 1, h - 1]) / SIZE)
            out['I'].append(np.array([[0, 1, 2], [0, 2, 3]]) + count)
            out['part'].append(np.full(2, k + 1))
            count += 4
        print(f"{e['name']}: patch {w} x {h} at {x + 8}, {y + 8}")
    return {k: np.concatenate(v).astype(np.int32 if k in ('I', 'part') else np.float32) for k, v in out.items()}


def slim(conf, work):
    """meshoptimizer keeps whole vertices, so every normal is still Tripo's own. The underside goes first and furthest."""
    d, parts = load(work)
    c, P, light = conf['simplify'], d['P'], np.load(work / 'light.npy').astype(np.float32)
    hidden = unseen(d, light)
    colour = at_uv(np.asarray(Image.open(work / 'albedo.png'), np.float32) / 255, d['UV'])
    A = np.concatenate([d['N'], d['UV'], (colour[:, 0] - colour[:, 1:].max(1))[:, None]], 1)
    under = (P[:, 1] < c['floor'][0]) & (np.abs(P[:, 0]) < c['floor'][1]) & (np.abs(P[:, 2]) < c['floor'][2])
    I = simplify(P, A, c['weights'], d['F'][~hidden], 0, c['errors'][0], lock=~under)
    I = simplify(P, A, c['weights'], I, c['triangles'], c['errors'][1])
    assert len(I) <= c['triangles'] * 1.01, 'the error limit is too small'
    a, I = compact({k: d[k] for k in ('P', 'N', 'UV')}, I)
    x = extras(conf, (raster(d['UV'], d['F'][~hidden])[0] >= 0) | (raster(a['UV'], I)[0] >= 0))
    np.savez(work / 'extras.npz', **x)
    I = np.concatenate([I, x['I'] + len(a['P'])])
    np.savez(work / 'body.npz', I=I, **{k: np.concatenate([a[k], x[k]]) for k in a})
    print(f'{hidden.sum()} unseen faces dropped, body {len(I)}, all {len(I) + sum(len(p[0][3]) for p in parts.values())} triangles')


# ---------------------------------------------------------------- texture
def raster(UV, F):
    """Triangle under every texel (-1: none) and its second and third barycentric weight."""
    T = UV[F] * SIZE - .5
    lo = np.clip(np.ceil(T.min(1) - 1e-3), 0, SIZE - 1).astype(np.int64)
    hi = np.clip(np.floor(T.max(1) + 1e-3), -1, SIZE - 1).astype(np.int64)
    span = hi - lo + 1
    (a, b, c) = T[:, 0], T[:, 1], T[:, 2]
    e, f = b - a, c - a
    area = e[:, 0] * f[:, 1] - f[:, 0] * e[:, 1]
    use = (span > 0).all(1) & (np.abs(area) > 1e-12)
    ids, W = np.full(SIZE * SIZE, -1, np.int32), np.zeros((SIZE * SIZE, 2), np.float32)
    kind = np.ceil(np.log2(np.maximum(span, 1))).astype(int) @ [16, 1]
    for k in np.unique(kind[use]):  # boxes of one size at a time
        t, w, h = np.flatnonzero(use & (kind == k)), 1 << (k // 16), 1 << (k % 16)
        gx, gy = (g.ravel() for g in np.meshgrid(np.arange(w), np.arange(h)))
        for q in np.array_split(t, len(t) * w * h // 4_000_000 + 1):
            x, y = lo[q, 0, None] + gx, lo[q, 1, None] + gy
            px, py = x - a[q, 0, None], y - a[q, 1, None]
            u = (px * f[q, 1, None] - py * f[q, 0, None]) / area[q, None]
            v = (py * e[q, 0, None] - px * e[q, 1, None]) / area[q, None]
            m = (u > -1e-4) & (v > -1e-4) & (u + v < 1 + 1e-4) & (x <= hi[q, 0, None]) & (y <= hi[q, 1, None])
            i = (y * SIZE + x)[m]
            ids[i], W[i, 0], W[i, 1] = np.broadcast_to(q[:, None], m.shape)[m], u[m], v[m]
    return ids.reshape(SIZE, SIZE), W.reshape(SIZE, SIZE, 2)


def nearest(on):
    """For every texel the index of the nearest one that is `on`, and the distance to it."""
    far, at = ndimage.distance_transform_edt(~on, return_indices=True)
    return at[0] * SIZE + at[1], far


def atlas(b, x):
    """Where every texel lies on the slim car, which is where it will be seen. The gutters go on past the edge of their triangle for a few texels, so a line drawn
    across two islands meets itself; further out they take the nearest texel somebody can see, so neither a mipmap nor a
    pocket under the skin bleeds into a panel. Returns (index of that texel, positions, normals, part: 0 the body, else the
    extra, which texels are within reach of a triangle)."""
    F, UV, V = b['I'], b['UV'], b['P']
    part = np.concatenate([np.zeros(len(F) - len(x['I']), np.uint8), x['part'].astype(np.uint8)])
    ids, w = raster(UV, F)
    near, far = nearest(ids >= 0)
    step = [(k - n).astype(np.float32).ravel() for k, n in zip(np.indices(ids.shape, np.int32), np.divmod(near, SIZE))]  # rows, columns
    face, w = ids.ravel()[near], w.reshape(-1, 2)[near]
    f, w = F[face], np.dstack([1 - w.sum(2), w])[..., None]
    P, N = ((b[k][f] * w).sum(2).astype(np.float32) for k in 'PN')
    beside = np.flatnonzero((far > 0) & (far < 4.5))
    f = F[face.ravel()[beside]]
    (e, g), (E, G) = (((q[f[:, k]] - q[f[:, 0]]) for k in (1, 2)) for q in (UV.astype(np.float64) * SIZE, V))
    area = e[:, 0] * g[:, 1] - g[:, 0] * e[:, 1]
    dy, dx = (s[beside] for s in step)
    with np.errstate(divide='ignore', invalid='ignore'):
        on = ((dx * g[:, 1] - dy * g[:, 0]) / area)[:, None] * E + ((dy * e[:, 0] - dx * e[:, 1]) / area)[:, None] * G
    on[~(np.linalg.norm(on, axis=1) < .02)] = 0  # a sliver leads nowhere
    P.reshape(-1, 3)[beside] += on.astype(np.float32)
    return near, P, N / np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-6), part[face], far < 4.5


def linear(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype(np.float32)


def encoded(c):
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055).astype(np.float32)


def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def shape(region, P, N, part):
    """A polygon projected on the car: (texels, how far inside 0..1, the two coordinates). Metres, on both sides. A region
    `like` a drawn outline is what lies inside that one."""
    if 'like' in region:
        i, inside = lines.outline(region['like'], P.reshape(-1, 3), part.ravel())
        return i[inside > 0], np.ones((inside > 0).sum(), np.float32), None
    along = 'xyz'.index(region['along'])
    poly = np.array(region['poly'], np.float32)
    A, B, D = lines.look(region, P)
    pad = .01
    near = (A > poly[:, 0].min() - pad) & (A < poly[:, 0].max() + pad) & (B > poly[:, 1].min() - pad) & (B < poly[:, 1].max() + pad)
    lo, hi = region['depth']
    near &= (D > lo) & (D < hi) & (part == region.get('part', 0))
    if 'side' in region:
        near &= P[..., along] * region['side'] > 0
    if 'facing' in region:
        near &= np.abs(N[..., along]) > region['facing']
    i = np.flatnonzero(near)
    q = np.stack([A.ravel()[i], B.ravel()[i]], 1)
    dist, odd = np.full(len(q), 9, np.float32), np.zeros(len(q), bool)
    for a, b in zip(poly, np.roll(poly, -1, 0)):
        e = b - a
        t = np.clip((q - a) @ e / (e @ e), 0, 1)
        dist = np.minimum(dist, np.hypot(*(q - a - t[:, None] * e).T))
        with np.errstate(divide='ignore', invalid='ignore'):
            odd ^= ((a[1] > q[:, 1]) != (b[1] > q[:, 1])) & (q[:, 0] < e[0] * (q[:, 1] - a[1]) / e[1] + a[0])
    soft = region.get('soft', .0012)
    return i, smooth(np.where(odd, dist, -dist), -soft, soft), q


def plate(region, q):
    """The number plate, drawn large and looked up by position; q[:, 0] is +x, the left as seen from behind."""
    (x0, y0), (x1, y1) = np.min(region['poly'], 0), np.max(region['poly'], 0)
    h = 512
    w = round(h * (x1 - x0) / (y1 - y0))
    im = Image.new('RGB', (w, h), (18, 19, 21))
    g = ImageDraw.Draw(im)
    g.rounded_rectangle((22, 22, w - 23, h - 23), 34, fill=(226, 227, 222))
    g.rounded_rectangle((22, 22, 210, h - 23), 34, fill=(24, 60, 150))
    g.rectangle((150, 22, 210, h - 23), fill=(24, 60, 150))
    small, font = ImageFont.truetype('arialbd.ttf', 120), ImageFont.truetype('arialbd.ttf', 372)
    g.text((116, h - 110), 'TR', font=small, fill=(235, 236, 232), anchor='mm')
    g.text(((w + 200) / 2, h / 2), region['text'], font=font, fill=(22, 23, 26), anchor='mm')
    a = linear(np.asarray(im.filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255)
    c, r = (x1 - q[:, 0]) / (x1 - x0) * w, (y1 - q[:, 1]) / (y1 - y0) * h
    return ndimage.map_coordinates(a, [np.repeat(r[:, None] - .5, 3, 1), np.repeat(c[:, None] - .5, 3, 1), np.tile(np.arange(3), (len(q), 1))], order=1, mode='nearest')


def byte_image(*channels):
    return Image.fromarray((np.clip(np.stack(channels, -1), 0, 1).reshape(SIZE, SIZE, 3) * 255 + .5).astype(np.uint8))


def marks(conf, work, near, P, N, part, light, e, rest):
    """What won_bake.py's scrap paint needs to know about every texel, as pictures over the same UVs."""
    paint = np.clip(e / np.maximum(e + rest.max(1), 1e-4), 0, 1)

    def of(kind):
        out = np.zeros(SIZE * SIZE, np.float32)
        for r in conf['regions'] + conf['scrap']['regions']:
            if r.get('mark') == kind:
                i, m, _ = shape(r, P, N, part)
                out[i] = np.maximum(out[i], m)
        return out

    glass, lamp = (of(k) * (1 - smooth(paint, .2, .6)) for k in ('glass', 'lamp'))
    arch = np.zeros(paint.shape, np.float32)
    for end, a in conf['wheels'].items():
        rho = np.hypot(P[..., 2] - a['z'], P[..., 1] - a['r']).ravel()
        arch = np.maximum(arch, 1 - smooth(rho - a['r'], .03, .17))
    byte_image(glass, lamp, paint).save(work / 'marks.png', compress_level=1)
    byte_image(of('donor'), arch, (part.ravel() == 2).astype(np.float32)).save(work / 'marks2.png', compress_level=1)
    byte_image(light[..., 0], light[..., 1], e.reshape(SIZE, SIZE)).save(work / 'shade.png', compress_level=1)
    byte_image(*rest.T).save(work / 'clean.png', compress_level=1)


def coat(conf, work):
    """Takes every texel apart into red paint and the rest, exactly as the shader puts them together again."""
    d, _ = load(work)
    c = conf['coat']
    light = np.load(work / 'light.npy').astype(np.float32)
    x = np.load(work / 'extras.npz')
    near, P, N, part, drawable = atlas(np.load(work / 'body.npz'), x)
    # The slim triangles reach a little past the dense ones, where neither the source nor a bake has anything.
    source = nearest((raster(d['UV'], d['F'][~unseen(d, light)])[0] >= 0) | (raster(x['UV'], x['I'])[0] >= 0))[0].ravel()[near]
    px = linear(np.asarray(Image.open(work / 'albedo.png'), np.float32) / 255).reshape(-1, 3)[source]
    light = light.reshape(-1, 3)[source]
    light[part > 0] = 1
    np.savez(work / 'atlas.npz', source=source, P=P, N=N, part=part)
    R, G, B = (px[..., k] for k in range(3))
    red = R - np.maximum(G, B)
    pure = (red > .45) & (G < .03)
    stock = np.median(px[pure], 0)
    print('paint', np.round(stock, 3), f'{pure.mean():.1%} of the texture')
    e = np.clip(red / (stock[0] - stock[1:].max()), 0, 1.12)
    e *= 1 - smooth(G - B, .04, .12)  # yellow and orange are nobody's paint
    rest = np.maximum(px - e[..., None] * stock, 0)
    e, rest = e.ravel(), rest.reshape(-1, 3)
    crease, reach = light[..., 0].ravel(), light[..., 1].ravel()
    lum = np.array([.2126, .7152, .0722], np.float32)
    fixed = part.ravel() > 0
    named = {r['name']: r for r in conf['lines']['outlines']}
    for r in conf['regions']:
        r = {**r, 'like': named[r['like']]} if 'like' in r else r
        i, m, q = shape(r, P, N, part)
        kind = r['kind']
        if kind == 'paint':  # one even panel wherever the source has any red
            t = m * smooth(px.reshape(-1, 3)[i, 0] - px.reshape(-1, 3)[i, 1], *r['red']) if 'red' in r else m
            e[i] += t * (1 - e[i])
            rest[i] *= 1 - t[:, None]
        else:
            t, was = m, px.reshape(-1, 3)[i]
            if kind == 'keep':  # red that is no paint
                new = was
            elif kind == 'mend':  # neither paint nor the thing itself: to be filled from around it
                t = m * smooth(was[:, 0] / np.maximum(was[:, 1], .02), 1., 1.15) * (e[i] < .5)
                e[i] += t * (.5 - e[i])
                continue
            elif kind == 'flat':
                new = np.tile(np.array(r['colour'], np.float32), (len(i), 1))
            elif kind == 'glass':
                # the pale reflections of the source, pressed into dark glass
                grey = was if 'like' not in r else np.repeat((was @ lum)[:, None], 3, 1)
                g, k = np.minimum(encoded(grey), .75), encoded(np.array(r['colour'], np.float32))
                sky = smooth(P[..., 1].ravel()[i], *r['sky'])[:, None] * r['lift']
                new = linear(np.where(g > k, k + (g - k) * r['keep'], g) + sky * np.array([.85, 1, 1.1]))
                if 'like' not in r:
                    t = m * (1 - smooth((was[:, 0] - was[:, 1:].max(1)) / np.maximum(was[:, 0], .02), .40, .75))  # pink sky stays glass, paint does not
            elif kind == 'louvres':
                ny, nz = N.reshape(-1, 3)[i, 1], N.reshape(-1, 3)[i, 2]
                new = np.repeat(np.where(nz < -.6, .004, np.where(nz > .45, .10, np.where(nz < -.2, .16, .040)))[:, None], 3, 1).astype(np.float32)
            elif kind == 'plate':
                new = plate(r, q)
            e[i] *= 1 - t
            rest[i] += t[:, None] * (new - rest[i])
        print(f"{r['name']}: {len(i)} texels")
    at = np.arange(near.size)
    seen = np.flatnonzero(drawable)
    drawn = lines.draw(conf['lines'], seen, near.ravel()[seen] == seen, P.reshape(-1, 3)[seen], N.reshape(-1, 3)[seen], part.ravel()[seen],
                       e[seen], rest[seen], crease[seen], reach[seen], fixed[seen])
    spread = np.empty(near.size, np.int64)
    spread[seen] = np.arange(len(seen))
    spread = spread[np.where(drawable.ravel(), at, near.ravel())]
    share, shade, trim, crease, reach, mask = (a[spread] for a in drawn)
    e = np.where(fixed, e, share * shade)
    rest = np.where(fixed[:, None], rest, (1 - share)[:, None] * trim)
    light[..., 0], light[..., 1] = crease.reshape(SIZE, SIZE), reach.reshape(SIZE, SIZE)
    marks(conf, work, near, P, N, part, light, e, rest)
    e *= c['grey'] * (1 - c['crease'] * (1 - crease)) * (1 - c['reach'] * (1 - reach))
    rest *= ((1 - .7 * c['crease'] * (1 - crease)) * (1 - .7 * c['reach'] * (1 - reach)))[:, None]
    share = np.maximum(e / np.maximum(e + rest @ lum, 1e-5), mask)
    rgb = np.clip(encoded(e[:, None] + rest), 0, 1)
    out = np.concatenate([rgb, (.125 + .875 * share)[:, None]], 1).reshape(SIZE, SIZE, 4)
    Image.fromarray((out * 255 + .5).astype(np.uint8), 'RGBA').save(work / 'coat.png', compress_level=1)


def crack(c, P, on):
    """A stone's work on the windscreen, seen from above: rays, a few rings and the white of the crushed middle."""
    rng, (cx, cz), scale = np.random.default_rng(c['seed']), c['at'], 2600  # px/m
    w, h = (round(q * scale) for q in c['size'])
    im = Image.new('L', (w, h))
    g = ImageDraw.Draw(im)
    mx, my = w / 2, h / 2
    rays = []
    for a in np.sort(np.linspace(0, 2 * np.pi, c['rays'], endpoint=False) + rng.normal(0, .13, c['rays'])):
        far, r, bend = rng.uniform(.25, 1) ** 1.3 * min(mx, my), 0., 0.
        line = [(mx, my)]
        while r < far:
            r += rng.uniform(.03, .08) * scale
            bend += rng.normal(0, .05)
            line.append((mx + r * np.cos(a + bend), my + r * np.sin(a + bend)))
        g.line(line, fill=205, width=5, joint='curve')
        if len(line) > 3 and rng.random() < .6:
            k = rng.integers(1, len(line) - 1)
            t = a + bend + rng.choice([-1, 1]) * rng.uniform(.4, .8)
            r = rng.uniform(.06, .16) * scale
            g.line([line[k], (line[k][0] + r * np.cos(t), line[k][1] + r * np.sin(t))], fill=170, width=4)
        rays.append((a, line))
    for radius in c['rings']:
        q = [(mx + radius * scale * rng.uniform(.8, 1.2) * np.cos(a), my + radius * scale * rng.uniform(.8, 1.2) * np.sin(a)) for a, _ in rays]
        for a, b in zip(q, q[1:] + q[:1]):
            if rng.random() < .75:
                g.line([a, b], fill=190, width=4)
    r = .012 * scale
    g.ellipse((mx - r, my - r, mx + r, my + r), fill=235)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255
    out = ndimage.map_coordinates(a, [(P[..., 2] - cz) * scale + my, (P[..., 0] - cx) * scale + mx], order=1)
    return out * on * (P[..., 1] > c['above'])


def droppings(spots, P, N):
    """(how white, how dark) of what the pigeons left: ragged splats, each with a dark middle, running down where it is steep."""
    white, dark = np.zeros(P.shape[:2], np.float32), np.zeros(P.shape[:2], np.float32)
    for k, (x, y, z, r) in enumerate(spots):
        rng = np.random.default_rng(k)
        i = np.flatnonzero((np.abs(P - np.array([x, y, z], np.float32)) < r * 7).all(2))
        d, n = P.reshape(-1, 3)[i] - [x, y, z], N.reshape(-1, 3)[i].mean(0)
        n /= np.linalg.norm(n)
        a = np.cross(n, [0, 0, 1.]) if abs(n[1]) > .9 else np.cross(n, [0, 1., 0])
        a /= np.linalg.norm(a)
        down = np.cross(n, a)
        down *= -np.sign(down[1]) or 1
        u, v = d @ a, d @ down
        steep = np.hypot(n[0], n[2])
        for q, (du, dv, size) in enumerate([(0, 0, 1.)] + [(*rng.normal(0, 1.7, 2), rng.uniform(.12, .32)) for _ in range(9)]):
            pu, pv = u - du * r, v - dv * r
            t = np.arctan2(pv, pu)
            ragged = 1 + sum(rng.uniform(.04, .13) * np.sin(m * t + rng.uniform(0, 6.3)) for m in (2, 3, 5, 8, 13))
            rho = np.hypot(pu, pv) / (r * size * ragged)
            white.ravel()[i] = np.maximum(white.ravel()[i], 1 - smooth(rho, .88, 1.05))
            if q == 0:
                dark.ravel()[i] = np.maximum(dark.ravel()[i], 1 - smooth(rho, .25, .55))
        for run in range(3 if steep > .35 else 0):
            c, long, wide = rng.uniform(-.6, .6) * r, rng.uniform(1.5, 4.5) * r, rng.uniform(.18, .30) * r
            m = (v > 0) & (v < long)
            white.ravel()[i] = np.maximum(white.ravel()[i], m * (1 - smooth(np.abs(u - c) / (wide * (1.15 - .5 * v / long)), .6, 1.2)))
    return white, dark


def scrap(conf, work):
    a, c = np.load(work / 'atlas.npz'), conf['scrap']
    bake(conf, work, 'scrap')
    px = np.load(work / 'scrap.npy').astype(np.float32).reshape(-1, 3)[a['source']]
    glass = np.asarray(Image.open(work / 'marks.png'), np.float32)[..., 0] / 255
    lines = crack(c['crack'], a['P'], glass)[..., None]
    px += lines * (np.array([.44, .46, .45]) - px)
    white, dark = droppings(c['droppings'], a['P'], a['N'])
    px += (.88 * white)[..., None] * (np.array([.47, .46, .40]) - px)
    px += (.75 * dark)[..., None] * (np.array([.13, .12, .08]) - px)
    small = px.reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean((1, 3))
    Image.fromarray((np.clip(encoded(small), 0, 1) * 255 + .5).astype(np.uint8)).save(work / 'scrap.png', compress_level=1)


def webp(im, **how):
    b = io.BytesIO()
    im.save(b, 'WEBP', method=6, exact=True, **how)
    return b.getvalue()


def save(conf, work):
    wreck, name = Image.open(work / 'scrap.png'), f"{conf['id']}_scrap.webp"
    (SHIPPED / name).write_bytes(webp(wreck, quality=conf['scrap']['quality']))
    (SHIPPED / 'm' / name).write_bytes(webp(wreck.resize((SIZE // 4, SIZE // 4), Image.LANCZOS), quality=conf['scrap']['quality'] - 4))
    b, x, parts = np.load(work / 'body.npz'), np.load(work / 'extras.npz'), load(work)[1]
    n, k = len(b['P']) - len(x['P']), len(b['I']) - len(x['I'])
    N = np.concatenate([lines.settle(conf['lines'], b['P'][:n], b['N'][:n], b['I'][:k]), b['N'][n:]])
    sockets = {k: (v[:3], np.radians(v[3]) if len(v) > 3 else 0) for k, v in conf['sockets'].items()}
    path = work / f"{conf['id']}.glb"
    write_glb(path, (b['P'], N, b['UV'], b['I']), parts, sockets, webp(Image.open(work / 'coat.png'), quality=conf['coat']['quality']))


def packed_colour(C):
    return (np.c_[np.clip(C, 0, 1), np.ones(len(C))] * 65535).round().astype(np.uint16)


def write_glb(path, body, parts, sockets, picture):
    """body: P, N, UV, I. The materials say what the other vehicles' do (tools/vehicles/check_street_cars.py)."""
    w = Writer(
        extensionsUsed=['EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'],
        materials=[{'doubleSided': True, 'name': 'paint', 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0, 'roughnessFactor': .5}},
                   {'doubleSided': True, 'name': 'wheel', 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': .5}}],
        textures=[{'extensions': {'EXT_texture_webp': {'source': 0}}, 'sampler': 0}], samplers=[{'magFilter': 9729, 'minFilter': 9987}])
    P, N, UV, I = body
    white = np.full((len(P), 4), 65535, np.uint16)
    w.add('body', [{**w.draco({'POSITION': P, 'NORMAL': N, 'TEXCOORD_0': UV, 'COLOR_0': white}, I, (16, 11, 16, 8, 8)), 'material': 0}])
    for name, ((p, n, c, i), at) in parts.items():
        w.add(name, [{**w.draco({'POSITION': p, 'NORMAL': n, 'COLOR_0': packed_colour(c)}, i, (14, 10, 12, 8, 8)), 'material': 1}],
              translation=[float(x) for x in at])
    for name, (at, tilt) in sockets.items():
        node = {'name': f'socket_{name}', 'translation': [float(x) for x in at]}
        if tilt:
            node['rotation'] = [float(np.sin(tilt / 2)), 0, 0, float(np.cos(tilt / 2))]
        w.doc['nodes'].append(node)
        w.doc['scenes'][0]['nodes'].append(len(w.doc['nodes']) - 1)
    w.doc['images'] = [{'bufferView': w.view(picture), 'mimeType': 'image/webp', 'name': 'coat_hd'}]
    w.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('car')
    ap.add_argument('--work', type=Path)
    ap.add_argument('--from', dest='first', default='cut', choices=STAGES)
    ap.add_argument('--to', dest='last', default='save', choices=STAGES)
    args = ap.parse_args()
    conf = json.loads((HERE / 'conf' / f'{args.car}.json').read_text(encoding='utf8'))
    conf['id'] = args.car
    work = (args.work or ROOT / 'assets/raw/vehicles' / args.car).resolve()
    work.mkdir(parents=True, exist_ok=True)
    for stage in STAGES[STAGES.index(args.first):STAGES.index(args.last) + 1]:
        print(f'--- {stage}')
        globals()[stage](conf, work)


if __name__ == '__main__':
    main()
