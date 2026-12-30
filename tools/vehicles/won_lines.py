"""The borders and panel gaps of a won car, drawn as curves on the car itself (build_won_car.py, stages coat and save).

Tripo paints them by hand: frayed, dashed, some a centimetre off the gap in the metal. Everything here is decided by where
a texel lies on the car, never in the texture, whose islands are far too small. Paint and trim always share one edge, so
no texel is left half red under another colour."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

SIZE = 4096
# The mask reaches this far under dark trim: with both edges in one place the filter mixes bright grey with half a mask,
# and black paint gets a pale thread round every window.
UNDER = .0045
DARK = .06
PLANES = {'x': (2, 1), 'y': (0, 2), 'z': (0, 1)}  # what a region is looked at along -> its two coordinates


def ramp(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def look(region, P):
    """The two coordinates and the depth of points as a region sees them: along an axis, or tilted down on it by some degrees."""
    along = 'xyz'.index(region['along'])
    u, v = PLANES[region['along']]
    A, B, D = P[..., u], P[..., v], P[..., along]
    if along == 0:
        D = np.abs(D)
    if u == 0 and region.get('both', True):
        A = np.abs(A)
    if 'tilt' in region:
        c, s = np.cos(np.radians(region['tilt'])), np.sin(np.radians(region['tilt']))
        B, D = B * c - D * s, D * c + B * s
    return A, B, D


def curve(pieces, step=.0008):
    """Dense points along a chain of curves, each a spline through its own control points; between two pieces is a corner."""
    out = []
    for piece in pieces:
        p = np.array(piece, float)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        t = np.linspace(0, s[-1], int(s[-1] / step) + 2)
        out.append(CubicSpline(s, p)(t) if len(p) > 2 else np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])])
    return np.concatenate(out)


def away(line, q):
    """Distance of points q from a dense line."""
    d, k = cKDTree(line).query(q, workers=-1)
    a, b = line[np.maximum(k - 1, 0)], line[np.minimum(k + 1, len(line) - 1)]
    for p, r in ((a, line[k]), (line[k], b)):
        e = r - p
        t = np.clip(((q - p) * e).sum(1) / np.maximum((e * e).sum(1), 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(*(q - p - t[:, None] * e).T))
    return d.astype(np.float32)


def cover(where, x, floor):
    """How much of each texel (at `where` in the texture) lies past the zero of x, a value known on them: the ramp is as wide
    as x changes from texel to texel, which are neither square nor of one size."""
    full = np.full(SIZE * SIZE + 2 * SIZE, np.nan, np.float32)
    full[where + SIZE] = x
    wide = 0
    for step in (1, SIZE):
        a, b = (np.abs(full[where + SIZE + k] - x) for k in (step, -step))
        wide = wide + np.nan_to_num(np.fmin(a, b), nan=0)
    return np.clip(.5 + x / (1.6 * np.clip(wide, floor, 8 * floor)), 0, 1).astype(np.float32)


def candidates(region, P, part, box, pad):
    A, B, D = look(region, P)
    lo, hi = region['depth']
    near = (part == 0) & (D > lo) & (D < hi)
    near &= (A > box[0][0] - pad) & (A < box[1][0] + pad) & (B > box[0][1] - pad) & (B < box[1][1] + pad)
    if region.get('side'):
        near &= P[:, 'xyz'.index(region['along'])] * region['side'] > 0
    i = np.flatnonzero(near)
    return i, np.stack([A[i], B[i]], 1).astype(np.float64), D[i]


def outline(region, P, part):
    """(texels, metres inside the closed curve) of everything inside it or within the band around it."""
    line, band = curve(region['curves']), region.get('band', .02)
    box = line.min(0), line.max(0)
    i, q, D = candidates(region, P, part, box, band)
    px = 4000  # a picture of the shape says which side a point is on
    size = np.ceil((box[1] - box[0] + 2 * band) * px).astype(int) + 1
    im = Image.new('1', tuple(size))
    ImageDraw.Draw(im).polygon([tuple(p) for p in (line - box[0] + band) * px], fill=1)
    c = np.clip(((q - box[0] + band) * px).astype(int), 0, size - 1)
    d = away(line, q) * np.where(np.asarray(im)[c[:, 1], c[:, 0]], 1, -1)
    d = d + region.get('grow', 0)  # past the wall below the edge, which a look from straight above cannot tell from it
    if 'lip' in region:  # the shape ends where the surface comes out this far, too
        d = np.minimum(d, region['lip'] - D)
    keep = d > -band
    if 'within' in region:  # only this stretch of the border is meant
        lo, hi = region['within']
        keep &= (q > lo).all(1) & (q < hi).all(1)
    return i[keep], d[keep]


def faces(region, N):
    """Whether a surface looks the way the region wants: `facing` is the least share of its normal along the axis, signed."""
    if 'facing' not in region:
        return np.ones(len(N), bool)
    f = region['facing']
    return N[:, 'xyz'.index(region['along'])] * np.sign(f) > abs(f)


def soften(P, N, paint, rest, crease, fixed, own, cell=.0025, sigma=.004):
    """Averages over the car's own surface, a few millimetres wide and never round an edge of the metal: (share of paint,
    colour of the trim there, how much trim that is, creases). `fixed` texels are left out and left alone; the average is over
    the `own` ones, which lie on a triangle and not beside it."""
    key = np.floor(P / .010).astype(np.int64) + 512
    key = key[:, 0] << 20 | key[:, 1] << 10 | key[:, 2]
    names, inv = np.unique(key, return_inverse=True)
    lo, hi, dark = np.full(len(names), 9.), np.full(len(names), -9.), np.full(len(names), 9.)
    np.minimum.at(lo, inv, paint)
    np.maximum.at(hi, inv, paint)
    np.minimum.at(dark, inv, crease)
    busy = names[(hi - lo > .06) | (dark < .97)]
    busy = np.unique((busy[:, None] + np.array([(x << 20) + (y << 10) + z for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)])).ravel())
    on = np.isin(names, busy)[inv]

    k = np.flatnonzero(on & ~fixed & own)
    v = np.c_[np.floor(P[k] / cell).astype(np.int64) + 1024, np.round(N[k] * 2).astype(np.int64) + 2]
    key = v[:, 0] << 34 | v[:, 1] << 22 | v[:, 2] << 9 | v[:, 3] << 6 | v[:, 4] << 3 | v[:, 5]
    _, inv, count = np.unique(key, return_inverse=True, return_counts=True)

    def mean(x, w=None):
        return np.bincount(inv, x if w is None else x * w, len(count)) / count

    trim = 1 - np.clip(paint[k], 0, 1)
    space = np.stack([mean(P[k, j]) for j in range(3)] + [mean(N[k, j]) * .012 for j in range(3)], 1)
    whole = trim > .97
    values = np.stack([mean(1 - trim), mean(crease[k])] + [mean(rest[k, j], whole) for j in range(3)] + [mean(whole.astype(float))], 1)
    tree = cKDTree(space)
    todo = np.flatnonzero(on & ~fixed)
    share, colour, much, soft = paint.copy(), rest.copy(), np.zeros(len(P), np.float32), crease.copy()
    for t in np.array_split(todo, len(todo) // 200_000 + 1):
        d, j = tree.query(np.c_[P[t], N[t] * .012], k=48, distance_upper_bound=3 * sigma, workers=-1)
        w = np.exp(-(d / sigma) ** 2 / 2)
        j = np.minimum(j, len(space) - 1)
        w *= np.isfinite(d)
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        a = np.einsum('ij,ijk->ik', w, values[j])
        share[t], soft[t], much[t] = a[:, 0], a[:, 1], a[:, 5]
        colour[t] = a[:, 2:5] / np.maximum(a[:, 5:], 1e-4)
    return share, colour, much, soft


def draw(conf, where, on_car, P, N, part, e, rest, crease, reach, fixed):
    """The share of paint, how dark it is (the gaps), the colour of the trim, the creases, the reach of the light and the least
    the mask may be, drawn anew from the share `e`, the trim `rest` (linear, already times its share), the creases and the
    reach of the source. `fixed` ones stay."""
    own = np.clip(e, 0, 1)
    wide, around, much, crease = soften(P, N, own, rest, crease, fixed, on_car)
    share = np.where(fixed, own, cover(where, wide - .5, .08))
    mask = np.where(fixed, 0, np.clip((wide - .12) / .1, 0, 1)).astype(np.float32)
    # What is under the paint where the trim goes on: its own colour if there is any, else its surroundings'.
    trim = rest / np.maximum(1 - own, .05)[:, None]
    trim += (ramp(own, .04, .25) * ~fixed)[:, None] * (around - trim)
    known = np.where(own < .04, 1, np.clip(much * 8, 0, 1))
    shade = np.ones(len(P), np.float32)

    for r in conf['outlines']:
        i, d = outline(r, P, part)
        free = ~fixed[i] & faces(r, N[i])
        if r.get('timid'):  # paint only where the source has some
            free &= (d > 0) | (wide[i] > .15)
        i, d = i[free], d[free]
        base = np.array(r['colour'], np.float32)
        t = base + (0 if r.get('flat') else known[i, None]) * (trim[i] - base)
        if not r.get('tint'):  # the source's paint mirrored in its trim
            t[:, 0] = np.minimum(t[:, 0], 1.05 * t[:, 1:].mean(1))
        if 'lens' in r:  # in here the source stays
            k, inside = outline({**r, 'curves': r['lens'], 'grow': 0}, P, part)
            glass = np.zeros(len(P), np.float32)
            glass[k] = cover(where[k], inside, .0008)
            t += glass[i, None] * (trim[i] - t)
        if r['seal']:
            t += cover(where[i], r['seal'] - d, .0008)[:, None] * (np.array(r.get('sealColour', r['colour']), np.float32) - t)
        share[i], trim[i], mask[i] = cover(where[i], -d, .0008), t, cover(where[i], UNDER - d, .0008)
        crease[i] += (1 - ramp(np.abs(d), .010, .016)) * (1 - crease[i])
        print(f"{r['name']}: {len(i)} texels")
    for r in conf['seams']:
        line = curve(r['curves'])
        i, q, _ = candidates(r, P, part, (line.min(0), line.max(0)), .016)
        d = away(line, q)
        near = (d < .016) & (share[i] > .5) & ~fixed[i]
        i, d = i[near], d[near]
        crease[i] += (1 - ramp(d, .009, .016)) * (1 - crease[i])
        shade[i] = np.minimum(shade[i], 1 - r.get('dark', .8) * cover(where[i], r['width'] / 2 - d, .0008))
        print(f"{r['name']}: {len(i)} texels")
    for r in conf['calm']:
        i, d = outline(r, P, part)
        crease[i] += ramp(d, -.02, 0) * (1 - crease[i])
    reach = reach.copy()
    for r in conf['dents']:
        i, d = outline(r, P, part)
        crease[i] += ramp(d, -.008, 0) * (1 - crease[i])
        A = np.c_[np.ones(len(i)), P[i]]
        rim = d < -.006
        level = A @ np.linalg.lstsq(A[rim], reach[i[rim]], rcond=1e-4)[0]
        reach[i] += ramp(d, -.006, .002) * (level - reach[i])
    return share, shade, trim, crease, reach, mask * (trim.max(1) < DARK)


def settle(conf, P, N, I, spacing=.0025):
    """Normals without the bevels of the panel gaps, the edges of the trim and the small dents, which a polished car shows as
    rows of sparks: there a vertex gets the normals of the clean surface around it, the nearest counting most and only those on
    its own side of a border. Nothing moves."""
    T = P[I].astype(np.float64)
    face = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area = np.linalg.norm(face, axis=1) / 2
    face *= (np.sign((face * N[I].mean(1)).sum(1)) / np.maximum(2 * area, 1e-12))[:, None]
    dice = np.random.default_rng(0)
    k = dice.choice(len(I), int(area.sum() / spacing ** 2), p=area / area.sum())
    u, v = np.sqrt(dice.random(len(k))), dice.random(len(k))
    S, M = (T[k] * np.stack([1 - u, u * (1 - v), u * v], 1)[..., None]).sum(1), face[k]

    def beyond(r, Q, look_):
        """Metres from each point to the strip or shape that is to be smoothed, negative in it; which points are inside."""
        out, inside, none = np.full(len(Q), 9., np.float32), np.zeros(len(Q), bool), np.zeros(len(Q), np.uint8)
        if r['kind'] == 'seam':
            line = curve(r['curves'])
            i, q, _ = candidates(r, Q, none, (line.min(0), line.max(0)), .016)
            out[i] = away(line, q) - r.get('settle', .007)
        elif r['kind'] == 'outline':
            outer, inner = r.get('settle', (.007, .007))
            i, d = outline({**{k: v for k, v in r.items() if k not in ('lip', 'within')}, 'grow': 0, 'band': .03}, Q, none)
            out[i], inside[i] = np.maximum(-d - outer, d - inner), d > 0
            if 'settleTo' in r:
                out[look(r, Q)[1] > r['settleTo']] = 9
        else:
            i, d = outline(r, Q, none)
            out[i] = -d
        out[~faces(r, look_)] = 9
        return out, inside

    places = conf['outlines'] + conf['seams'] + conf['dents']
    at, on = [beyond(r, P, N) for r in places], [beyond(r, S, M) for r in places]
    clean = np.min([g for g, _ in on], 0) > 0
    gap, nearest = np.min([g for g, _ in at], 0), np.argmin([g for g, _ in at], 0)
    S, M = S[clean], M[clean]
    tree, out = cKDTree(S), N.copy()
    for k, r in enumerate(places):
        i = np.flatnonzero((gap < .004) & (nearest == k))
        if not len(i):
            continue
        d, j = tree.query(P[i], k=400, distance_upper_bound=.10, workers=-1)
        w = np.where(np.isfinite(d), 1 / (np.minimum(d, 1) ** 2 + .004 ** 2) ** 1.5, 0)
        j = np.minimum(j, len(S) - 1)
        if r['kind'] == 'outline':
            w *= on[k][1][clean][j] == at[k][1][i, None]
        n = np.einsum('ij,ijk->ik', w, M[j])
        w *= np.einsum('ijk,ik->ij', M[j], n) > .2 * np.linalg.norm(n, axis=1, keepdims=True)
        n = np.einsum('ij,ijk->ik', w, M[j])
        size = np.linalg.norm(n, axis=1, keepdims=True)
        out[i] += (1 - ramp(gap[i], 0, .004))[:, None] * (np.where(size > 1e-9, n / np.maximum(size, 1e-9), N[i]) - out[i])
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
    # On a strip as narrow as the pillar few clean places are left, and one triangle's normal next to another's makes waves.
    trim = np.array([r['kind'] == 'outline' for r in places])[nearest] & np.array([g for _, g in at])[nearest, np.arange(len(P))]
    some, i = np.flatnonzero(gap < .03), np.flatnonzero(gap < .004)
    d, j = cKDTree(P[some]).query(P[i], k=120, distance_upper_bound=.045, workers=-1)
    w = np.where(np.isfinite(d), np.exp(-(np.minimum(d, 1) / .015) ** 2 / 2), 0)
    j = some[np.minimum(j, len(some) - 1)]
    w *= (trim[j] == trim[i, None]) & (np.einsum('ijk,ik->ij', out[j], out[i]) > .7)
    n = np.einsum('ij,ijk->ik', w, out[j])
    out[i] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    turned = np.degrees(np.arccos(np.clip((out * N).sum(1), -1, 1)))
    print(f'{(turned > 1).sum()} of {len(P)} normals settled')
    return out.astype(np.float32)
