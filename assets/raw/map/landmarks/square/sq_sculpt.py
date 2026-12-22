# Sculpting kit and the Barbaros monument's bronzes. A Clay collects closed primitives (balls, tapered limbs, lofts);
# cast() fuses them with a voxel remesh, relaxes the seams and decimates to a triangle budget, which leaves the soft
# joints of a real casting instead of stuck-together solids. Colours carry the patina: ray-cast occlusion darkens the
# folds, skyward planes are worn bright.
# Figures are modelled as 1.8 m people: x to their right, y forward, z up from their feet.
import math
from collections import Counter

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from lm_lib import kit_lib

TAU = 2 * math.pi
V = Vector


class Clay:
    def __init__(s):
        s.v, s.f = [], []
        s.dark = []      # (centre, radius, factor): spots pour() darkens, e.g. eye sockets

    def _rings(s, rings):
        """Closed solid from rings of equal point count (its two ends capped)."""
        n = len(rings[0])
        b = len(s.v)
        for r in rings:
            s.v += [tuple(p) for p in r]
        for j in range(len(rings) - 1):
            for i in range(n):
                k = (i + 1) % n
                s.f.append((b + j * n + i, b + j * n + k, b + (j + 1) * n + k, b + (j + 1) * n + i))
        for r0, flip in ((b, True), (b + (len(rings) - 1) * n, False)):
            c = len(s.v)
            s.v.append(tuple(sum((V(s.v[r0 + i]) for i in range(n)), V()) / n))
            for i in range(n):
                k = (i + 1) % n
                s.f.append((r0 + k, r0 + i, c) if flip else (r0 + i, r0 + k, c))

    def ball(s, c, r, axes=None, seg=14, rows=8):
        """Ellipsoid; r = radius or (rx, ry, rz); axes = 3x3 rotation."""
        r = (r, r, r) if not isinstance(r, tuple) else r
        m = axes or Matrix.Identity(3)
        rings = []
        for j in range(1, rows):
            a = math.pi * j / rows
            rings.append([V(c) + m @ V((r[0] * math.sin(a) * math.cos(TAU * i / seg), r[1] * math.sin(a) * math.sin(TAU * i / seg), -r[2] * math.cos(a)))
                          for i in range(seg)])
        s._rings(rings)

    def limb(s, a, b, ra, rb, flat=1.0, side=None, seg=12):
        """Tapered round-ended limb; flat < 1 squashes it across `side`."""
        a, b = V(a), V(b)
        ax = (b - a).normalized()
        u = V(side) if side else (V((0, 0, 1)) if abs(ax.z) < 0.9 else V((1, 0, 0)))
        u = (u - ax * u.dot(ax)).normalized()
        w = ax.cross(u)
        rings = []
        for t, c, r in [(-math.cos(q), a, ra) for q in (0.35, 0.8, 1.2)] + [(0.0, a, ra), (0.0, b, rb)] + [(math.cos(q), b, rb) for q in (1.2, 0.8, 0.35)]:
            k = math.sqrt(max(0.0, 1 - t * t))
            rings.append([c + ax * (t * r) + (u * (math.cos(TAU * i / seg) * flat) + w * math.sin(TAU * i / seg)) * (r * k) for i in range(seg)])
        s._rings(rings)

    def chain(s, pts, flat=1.0, side=None):
        """Limb through [(point, radius), ...]."""
        for (a, ra), (b, rb) in zip(pts, pts[1:]):
            s.limb(a, b, ra, rb, flat, side)

    def loft(s, rings):
        s._rings([[V(p) for p in r] for r in rings])

    def oval(s, levels, seg=20, fold=None):
        """Vertical loft: levels = [(z, cx, cy, rx, ry), ...]; fold(theta, z) scales the radius."""
        s._rings([[V((cx + rx * math.cos(TAU * i / seg) * (fold(TAU * i / seg, z) if fold else 1.0),
                      cy + ry * math.sin(TAU * i / seg) * (fold(TAU * i / seg, z) if fold else 1.0), z)) for i in range(seg)]
                  for z, cx, cy, rx, ry in levels])

    def shell(s, levels, th=0.035, seg=22, fold=None):
        """Coat: a C-shaped sheet open to the front. levels = [(z, cx, cy, rx, ry, half opening in degrees), ...]."""
        rings = []
        for z, cx, cy, rx, ry, op in levels:
            a0, a1 = math.radians(90 + op), math.radians(450 - op)
            pts = []
            for i in range(seg + 1):
                t = a0 + (a1 - a0) * i / seg
                k = fold(t, z) if fold else 1.0
                pts.append((V((cx + rx * k * math.cos(t), cy + ry * k * math.sin(t), z)), V((math.cos(t), math.sin(t), 0))))
            rings.append([p for p, n in pts] + [p - n * th for p, n in reversed(pts)])
        s._rings(rings)

    def cast(s, voxel, tris, smooth=3):
        """-> (vertices, faces, normals) after the remesh."""
        me = bpy.data.meshes.new("clay")
        me.from_pydata(s.v, [], s.f)
        ob = bpy.data.objects.new("clay", me)
        bpy.context.scene.collection.objects.link(ob)
        m = ob.modifiers.new("r", "REMESH")
        m.mode, m.voxel_size = "VOXEL", voxel
        m = ob.modifiers.new("s", "SMOOTH")
        m.factor, m.iterations = 0.5, smooth
        dg = bpy.context.evaluated_depsgraph_get()
        n = sum(len(p.vertices) - 2 for p in ob.evaluated_get(dg).data.polygons)
        m = ob.modifiers.new("d", "DECIMATE")
        m.ratio = min(1.0, tris / max(1, n))
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg).data
        fs = [t for p in ev.polygons for t in ([tuple(p.vertices)] if len(p.vertices) == 3 else
                                               [(p.vertices[0], p.vertices[i], p.vertices[i + 1]) for i in range(1, len(p.vertices) - 1)])]
        seen = Counter(tuple(sorted(f)) for f in fs)      # the decimation can fold a sliver flat onto its neighbour
        out = ([V(v.co) for v in ev.vertices], [f for f in fs if seen[tuple(sorted(f))] == 1], [V(v.normal) for v in ev.vertices])
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        return out


def dirs(n):
    """Even directions on the sphere."""
    out = []
    for k in range(n):
        z = 1 - 2 * (k + 0.5) / n
        a = k * 2.399963
        r = math.sqrt(1 - z * z)
        out.append(V((r * math.cos(a), r * math.sin(a), z)))
    return out


DIRS = dirs(40)
REC, MAIN, WORN = (0.022, 0.027, 0.028), (0.128, 0.122, 0.112), (0.54, 0.495, 0.42)


def patina(ao, up, edge):
    """Near-black bronze with greenish recesses, rubbed bright on the ridges and where the rain runs."""
    c = [r + (m - r) * ao ** 1.4 for r, m in zip(REC, MAIN)]
    k = min(1.0, max(0.0, up) ** 1.5 * ao ** 2 * 0.55 + edge * ao * 0.75)
    return tuple(min(1.0, a + (w - a) * k) for a, w in zip(c, WORN)) + (1.0,)


def ridges(vs, fs, ns):
    """0..1 per vertex: how far it stands out of its neighbourhood."""
    near = [set() for _ in vs]
    for f in fs:
        for i, a in enumerate(f):
            near[a].update((f[i - 1], f[(i + 1) % len(f)]))
    out = []
    for p, n, q in zip(vs, ns, near):
        k = sum((p - vs[i]).normalized().dot(n) for i in q) / max(1, len(q))
        out.append(min(1.0, max(0.0, k - 0.10) * 1.9))
    return out


def pour(g, cast, place, turn, reach, keep=None, flip=False, dark=()):
    """Adds a casting to the builder. place(v) -> world point, turn(n) -> world direction; reach = occlusion range;
    keep(p) drops faces that nobody can see (tested before placing); flip for a mirroring place."""
    vs, fs, ns = cast
    tree = BVHTree.FromPolygons(vs, fs)
    edge = ridges(vs, fs, ns)
    cols = []
    for p, n, e in zip(vs, ns, edge):
        hit = tot = 0.0
        for d in DIRS:
            c = d.dot(n)
            if c > 0.08:
                tot += c
                if tree.ray_cast(p + n * (reach * 0.02), d, reach)[0] is not None:
                    hit += c
        k = 1.0
        for q, r, f in dark:
            k *= min(1.0, f + (1 - f) * ((p - V(q)).length / r) ** 2)
        cols.append(tuple(k * c for c in patina(1 - hit / max(tot, 1e-6), turn(n).z, e)[:3]) + (1.0,))
    W = [tuple(place(p)) for p in vs]
    for f in fs:
        if keep and not keep(sum((vs[i] for i in f), V()) / len(f)):
            continue
        f = f[::-1] if flip else f
        pts = [W[i] for i in f]
        g._push(pts, [kit_lib.pal_uv("white", p, (0, 100)) for p in pts], [cols[i] for i in f], 0, True)


# ---------------------------------------------------------------- figures
def head(c, x, y, z, yaw=0.0, k=1.0, beard=False):
    """Skull with brow, eye sockets, nose, ears and moustache; yaw turns it to the figure's left (degrees). beard: the
    admiral's full beard and his turban."""
    a = math.radians(yaw)
    P = lambda px, py, pz: (x + k * (px * math.cos(a) - py * math.sin(a)), y + k * (px * math.sin(a) + py * math.cos(a)), z + k * pz)
    m = Matrix.Rotation(a, 3, "Z")
    c.ball(P(0, -0.012, 0.03), (0.083 * k, 0.102 * k, 0.108 * k), m)
    c.ball(P(0, 0.022, -0.05), (0.064 * k, 0.074 * k, 0.082 * k), m)          # jaw
    c.limb(P(0, 0.086, 0.030), P(0, 0.117, -0.026), 0.012 * k, 0.019 * k)    # nose
    for s_ in (-1, 1):
        c.limb(P(s_ * 0.008, 0.088, 0.026), P(s_ * 0.058, 0.066, 0.034), 0.017 * k, 0.013 * k)       # brow
        c.ball(P(s_ * 0.030, 0.076, 0.002), 0.0135 * k)                                              # eye
        c.dark.append((P(s_ * 0.030, 0.088, 0.003), 0.021 * k, 0.10))
        c.ball(P(s_ * 0.013, 0.100, -0.030), 0.012 * k)
        c.ball(P(s_ * 0.085, -0.01, -0.005), (0.012 * k, 0.022 * k, 0.034 * k), m)
        c.chain([(P(s_ * 0.004, 0.104, -0.052), 0.014 * k), (P(s_ * 0.034, 0.096, -0.060), 0.013 * k), (P(s_ * 0.058, 0.072, -0.078), 0.007 * k)])
        c.ball(P(s_ * 0.046, 0.054, -0.030), 0.027 * k)
    c.limb(P(-0.018, 0.088, -0.080), P(0.018, 0.088, -0.080), 0.010 * k, 0.010 * k)
    c.limb(P(0, 0.0, -0.10), P(0, -0.02, -0.22), 0.060 * k, 0.062 * k)         # neck
    if not beard:
        return
    c.ball(P(0, 0.062, -0.112), (0.082 * k, 0.060 * k, 0.066 * k), m)
    c.ball(P(0, 0.070, -0.165), (0.062 * k, 0.048 * k, 0.056 * k), m)
    for s_ in (-1, 1):
        c.chain([(P(s_ * 0.080, 0.008, -0.010), 0.018 * k), (P(s_ * 0.076, 0.030, -0.070), 0.028 * k), (P(s_ * 0.052, 0.062, -0.150), 0.026 * k)])
        c.chain([(P(s_ * 0.006, 0.112, -0.052), 0.019 * k), (P(s_ * 0.044, 0.102, -0.070), 0.018 * k), (P(s_ * 0.072, 0.078, -0.104), 0.009 * k)])
        for px, pz in ((0.018, -0.222), (0.046, -0.205)):      # locks
            c.limb(P(s_ * px * 1.1, 0.110, -0.110), P(s_ * px, 0.104, pz), 0.014 * k, 0.009 * k)
    # the turban, half as wide again as the face: cloth wound in slanting folds round a ribbed cap
    c.ball(P(0, -0.012, 0.128), (0.110 * k, 0.122 * k, 0.082 * k), m)
    n = 13
    for q in range(n):
        T_ = lambda t, r, h: P(r * math.cos(t), -0.012 + 1.08 * r * math.sin(t), h)
        t = TAU * q / n
        c.chain([(T_(t, 0.086, 0.062), 0.026 * k), (T_(t + 0.40, 0.107, 0.112), 0.031 * k), (T_(t + 0.80, 0.088, 0.172), 0.028 * k), (T_(t + 1.1, 0.052, 0.205), 0.022 * k)])
    c.ball(P(0, -0.012, 0.215), (0.050 * k, 0.050 * k, 0.040 * k))


def hand(c, w, d, palm, curl=0.0, r=0.036):
    """Hand at the wrist w reaching along d; palm = its normal; curl 1 = a fist."""
    w, d, p = V(w), V(d).normalized(), V(palm).normalized()
    s_ = d.cross(p).normalized()
    k = w + d * 0.05
    c.limb(w, k, r * 0.9, r * 1.1, 0.6, p)
    for q in range(4):
        b = k + s_ * (0.027 * (q - 1.5)) + d * 0.02
        e = b + d * (0.040 - 0.02 * curl) + p * 0.028 * curl
        c.limb(b, e, 0.0135, 0.0125)
        c.limb(e, e + d * (0.036 * (1 - 1.9 * curl)) + p * (0.012 + 0.030 * curl), 0.0125, 0.010)
    t = k - s_ * 0.040 - d * 0.02
    c.limb(t, t - s_ * 0.022 + d * 0.035 + p * 0.022, 0.015, 0.012)


def leg_bare(c, hip, knee, ankle, toe):
    """Şalvar to the knee, bare calf and foot."""
    h, k, a, t = V(hip), V(knee), V(ankle), V(toe)
    c.limb(h, k + (h - k) * 0.10, 0.145, 0.128)
    ax = (k - h).normalized()
    side = ax.cross(V((0, 1, 0))).normalized()
    fr = side.cross(ax)
    for q in range(6):      # hanging folds of the cloth
        an = TAU * q / 6 + 0.4
        o = side * math.cos(an) + fr * math.sin(an)
        c.limb(h + o * 0.115 + ax * 0.06, k - ax * 0.05 + o * 0.128, 0.018, 0.026)
    c.limb(k - ax * 0.06, k + ax * 0.02, 0.066, 0.060)
    c.limb(k, a, 0.056, 0.040)
    c.ball(k.lerp(a, 0.32) - V((0, 0.018, 0)), (0.056, 0.060, 0.110))
    c.limb(a, a + (t - a) * 0.15 - V((0, 0, 0.03)), 0.044, 0.044)
    c.limb(a - V((0, 0.01, 0.035)), t, 0.042, 0.032, 0.75, (0, 0, 1))


def barbaros_figure():
    """-> ((clay, voxel, triangles), ...): the body and, finer, the head."""
    c = Clay()
    for s_, y in ((1, 0.0), (-1, 0.05)):      # boots, baggy trousers gathered over them
        c.limb((s_ * 0.17, y, 0.48), (s_ * 0.19, y - 0.01, 0.10), 0.080, 0.066)
        c.limb((s_ * 0.19, y - 0.05, 0.05), (s_ * 0.225, y + 0.19, 0.045), 0.058, 0.044, 0.8, (0, 0, 1))
        c.limb((s_ * 0.11, 0.0, 0.98), (s_ * 0.175, y + 0.02, 0.46), 0.165, 0.150)
        c.ball((s_ * 0.18, y + 0.025, 0.42), (0.160, 0.160, 0.075))
        c.ball((s_ * 0.18, y + 0.025, 0.355), (0.128, 0.130, 0.050))
        for q in range(7):
            a = TAU * q / 7 + 0.3 * s_
            c.limb((s_ * 0.11 + 0.135 * math.cos(a), 0.135 * math.sin(a), 0.98), (s_ * 0.178 + 0.148 * math.cos(a + 0.25), y + 0.02 + 0.148 * math.sin(a + 0.25), 0.50),
                   0.022, 0.026)
    c.oval([(0.94, 0, 0, 0.17, 0.15), (1.02, 0, 0, 0.215, 0.175), (1.20, 0, 0.0, 0.215, 0.170), (1.36, 0, 0.0, 0.235, 0.165), (1.47, 0, -0.01, 0.20, 0.13),
            (1.53, 0, -0.01, 0.10, 0.09)])
    for q, z in enumerate((1.03, 1.075, 1.12, 1.165)):      # the wound sash
        c.oval([(z - 0.022, 0, 0.002, 0.222, 0.180), (z, 0, 0.004, 0.238 - 0.004 * q, 0.194 - 0.004 * q), (z + 0.022, 0, 0.002, 0.222, 0.180)])
    for x in (-0.09, 0.0, 0.10):
        c.limb((x, 0.155, 1.40), (x * 1.1, 0.165, 1.20), 0.010, 0.014)
    c.limb((0, -0.005, 1.50), (0, 0.01, 1.60), 0.072, 0.066)
    # the great kaftan: open in front, to the ankles behind, drawn a little to his right by the wind
    fold = lambda t, z: 1.0 + (0.075 * math.cos(9 * t + 0.5) + 0.035 * math.cos(16 * t + 1.7)) * min(1.0, max(0.0, (1.35 - z) / 0.9))
    c.shell([(1.53, 0.0, -0.03, 0.17, 0.13, 34), (1.44, 0.0, -0.02, 0.265, 0.175, 38), (1.20, 0.0, -0.02, 0.285, 0.215, 44), (0.90, 0.01, -0.03, 0.330, 0.270, 52),
             (0.55, 0.03, -0.05, 0.390, 0.330, 58), (0.22, 0.05, -0.08, 0.440, 0.380, 62), (0.05, 0.06, -0.09, 0.460, 0.400, 64)], 0.045, 30, fold)
    for s_ in (-1, 1):      # its facings
        c.chain([((s_ * 0.085, 0.085, 1.54), 0.030), ((s_ * 0.150, 0.150, 1.36), 0.030), ((s_ * 0.190, 0.165, 1.10), 0.028), ((s_ * 0.255, 0.155, 0.80), 0.026)], 0.55, (s_, -0.8, 0))
    # right arm: short wide sleeve, forearm down and forward, the baton
    c.chain([((0.215, -0.01, 1.455), 0.095), ((0.330, 0.02, 1.26), 0.105), ((0.365, 0.05, 1.15), 0.118)])
    c.chain([((0.355, 0.05, 1.20), 0.062), ((0.375, 0.08, 1.08), 0.058), ((0.325, 0.225, 0.945), 0.040)])
    c.limb((0.345, 0.17, 0.99), (0.330, 0.21, 0.955), 0.050, 0.050)
    hand(c, (0.325, 0.225, 0.945), (-0.18, 0.55, -0.75), (-0.7, -0.4, -0.2), 0.7)
    c.limb((0.300, 0.24, 0.96), (0.250, 0.41, 0.70), 0.021, 0.021)
    # left arm: the open hand held out over the sea
    c.chain([((-0.215, -0.01, 1.455), 0.095), ((-0.335, 0.0, 1.26), 0.105), ((-0.375, 0.02, 1.15), 0.118)])
    c.chain([((-0.365, 0.02, 1.20), 0.062), ((-0.400, 0.05, 1.08), 0.058), ((-0.455, 0.20, 0.965), 0.040)])
    c.limb((-0.438, 0.15, 1.00), (-0.450, 0.19, 0.975), 0.050, 0.050)
    hand(c, (-0.455, 0.20, 0.965), (-0.25, 0.62, -0.62), (0.35, 0.45, 0.65), 0.12)
    # dagger in the sash
    c.limb((-0.135, 0.185, 1.33), (-0.110, 0.195, 1.13), 0.017, 0.022)
    c.ball((-0.137, 0.185, 1.345), 0.030)
    h = Clay()
    head(h, 0, 0.03, 1.715, 0, 1.06, True)
    return (c, 0.0115, 2000), (h, 0.0075, 1150)


def torso(c, z, y=0.0, lean=0.0):
    """Hips to neck of a levent, hips at height z: open vest, bare chest, the broad wound sash."""
    Y = lambda h: y + lean * h
    c.ball((0, Y(0), z), (0.18, 0.15, 0.12))
    c.oval([(z + h, 0, Y(h), rx, ry) for h, rx, ry in ((0.01, 0.15, 0.13), (0.11, 0.180, 0.140), (0.29, 0.205, 0.145), (0.43, 0.225, 0.145), (0.52, 0.17, 0.11), (0.58, 0.08, 0.075))])
    for q, h in enumerate((0.06, 0.105, 0.15, 0.195, 0.24)):
        c.oval([(z + h - 0.022, 0, Y(h), 0.185, 0.150), (z + h, 0, Y(h), 0.207 + 0.004 * q, 0.167), (z + h + 0.022, 0, Y(h), 0.188, 0.150)])
    c.oval([(z + 0.262, 0, Y(0.26), 0.20, 0.155), (z + 0.30, 0, Y(0.30), 0.226, 0.180), (z + 0.34, 0, Y(0.34), 0.205, 0.158)])
    for s_ in (-1, 1):
        c.chain([((s_ * 0.105, Y(0.57) + 0.045, z + 0.57), 0.026), ((s_ * 0.120, Y(0.46) + 0.115, z + 0.46), 0.026), ((s_ * 0.050, Y(0.33) + 0.150, z + 0.33), 0.024)], 0.6, (s_, -0.6, 0))
        c.ball((s_ * 0.070, Y(0.46) + 0.095, z + 0.46), (0.070, 0.050, 0.055))
        c.ball((s_ * 0.205, Y(0.50) - 0.005, z + 0.50), 0.081)
        c.ball((s_ * 0.090, Y(0.44) - 0.100, z + 0.44), (0.090, 0.045, 0.090))
    c.limb((0, Y(0.55) - 0.005, z + 0.54), (0, Y(0.62) + 0.01, z + 0.66), 0.062, 0.056)


def levent_sword():
    """On his right: bald, moustached, stepping forward, a short sword held low."""
    c = Clay()
    leg_bare(c, (-0.10, 0.02, 0.89), (-0.135, 0.19, 0.51), (-0.145, 0.15, 0.10), (-0.170, 0.34, 0.035))
    leg_bare(c, (0.10, -0.02, 0.89), (0.160, -0.14, 0.49), (0.205, -0.38, 0.11), (0.265, -0.21, 0.035))
    torso(c, 0.87, 0.0, 0.04)
    c.chain([((0.225, 0.01, 1.375), 0.066), ((0.305, -0.02, 1.12), 0.050), ((0.350, 0.06, 0.88), 0.034)])
    hand(c, (0.350, 0.06, 0.88), (0.10, 0.30, -0.9), (-0.8, 0.1, 0), 0.8)
    c.limb((0.350, 0.055, 0.83), (0.390, 0.125, 0.77), 0.018, 0.018)
    c.limb((0.340, 0.125, 0.815), (0.435, 0.090, 0.755), 0.014, 0.014)
    c.limb((0.390, 0.125, 0.77), (0.565, 0.340, 0.450), 0.030, 0.014, 0.4, (1, -0.6, 0))
    c.chain([((-0.225, 0.01, 1.375), 0.066), ((-0.300, -0.10, 1.13), 0.050), ((-0.270, -0.02, 0.90), 0.034)])
    hand(c, (-0.270, -0.02, 0.90), (0.1, 0.3, -0.9), (0.8, 0.1, 0), 0.5)
    h = Clay()
    head(h, 0, 0.055, 1.590, 8)
    return (c, 0.0115, 1500), (h, 0.0085, 440)


def levent_knife():
    """On his left: lunging, the right knee bent forward and the left leg stretched back off the plate, the right arm
    raised behind him to the banner and the stele, a curved knife in the left hand."""
    c = Clay()
    leg_bare(c, (0.10, 0.04, 0.80), (0.135, 0.36, 0.57), (0.145, 0.34, 0.10), (0.170, 0.53, 0.035))
    leg_bare(c, (-0.10, -0.04, 0.80), (-0.150, -0.27, 0.44), (-0.200, -0.55, 0.11), (-0.250, -0.37, 0.035))
    torso(c, 0.78, 0.0, 0.02)
    c.chain([((0.225, 0.0, 1.285), 0.070), ((0.365, -0.22, 1.27), 0.053), ((0.330, -0.43, 1.45), 0.036)])
    hand(c, (0.330, -0.43, 1.45), (-0.1, -0.55, 0.8), (0, -0.8, -0.5), 0.15)
    c.chain([((-0.225, 0.02, 1.285), 0.070), ((-0.385, 0.07, 1.05), 0.054), ((-0.310, 0.30, 0.93), 0.036)])
    hand(c, (-0.310, 0.30, 0.93), (0.15, 0.95, -0.1), (0.8, -0.1, -0.2), 0.85)
    c.chain([((-0.265, 0.31, 0.925), 0.018), ((-0.335, 0.37, 0.92), 0.024), ((-0.420, 0.46, 0.93), 0.026), ((-0.480, 0.56, 1.00), 0.010)], 0.4, (0, 0, 1))
    h = Clay()
    head(h, 0, 0.045, 1.500, 24)
    return (c, 0.0115, 1500), (h, 0.0085, 440)


# ---------------------------------------------------------------- reliefs (x along the panel, y out of it, z up; 2.3 x 1.4 m)
SLAB = [[(-1.15, -0.05, z), (1.15, -0.05, z), (1.15, 0.0, z), (-1.15, 0.0, z)] for z in (0.0, 1.4)]


def robed(c, x, z, h, d, face=0, lean=0.0, arms=(), cap=False):
    """Relief figure of a courtier, height h, standing at (x, z), its robe falling in long folds to a flat hem. face: -1
    looks left, 1 right, 0 out of the panel; lean bows it that way; arms = ((elbow, hand), ...) in units of a 1.8 m man."""
    k = h / 1.8
    P = lambda a, b, o=0.0: (x + k * (a + lean * max(0.0, b - 0.2)), d + k * o, z + k * b)
    rings = []
    for b, w, t, f in ((0.0, 0.33, 0.13, 1.0), (0.04, 0.33, 0.14, 1.0), (0.45, 0.255, 0.13, 0.8), (0.90, 0.170, 0.11, 0.35), (1.02, 0.155, 0.11, 0.0), (1.20, 0.190, 0.125, 0.0), (1.36, 0.205, 0.115, 0.0), (1.44, 0.120, 0.09, 0.0)):
        row = [P(w * (1 - 2 * q / 24), b, t * math.sin(math.pi * (0.06 + 0.88 * q / 24)) ** 0.5 + 0.030 * f * math.cos(TAU * 6.5 * q / 24)) for q in range(25)]
        rings.append(row + [P(-w, b, -0.10), P(w, b, -0.10)])
    c.loft(rings)
    c.chain([(P(-0.165, 1.00, 0.07), 0.026 * k), (P(0, 0.98, 0.115), 0.028 * k), (P(0.165, 1.00, 0.07), 0.026 * k)])       # sash
    for s_ in (-1, 1):                                                                                  # the kaftan's borders
        c.chain([(P(s_ * 0.075, 1.40, 0.10), 0.020 * k), (P(s_ * 0.022, 1.02, 0.13), 0.016 * k), (P(s_ * 0.050, 0.03, 0.165), 0.020 * k)])
    X = 0.030 * face
    c.limb(P(0, 1.38), P(X, 1.52), 0.075 * k, 0.070 * k)
    c.ball(P(X, 1.585, 0.03), (0.090 * k, 0.085 * k, 0.100 * k))
    c.ball(P(X + 0.080 * face, 1.585, 0.05 if face else 0.12), 0.022 * k)                                # nose
    c.ball(P(X + 0.045 * face, 1.475, 0.055), (0.068 * k, 0.065 * k, 0.090 * k))                         # beard
    if cap:
        c.ball(P(X, 1.70, 0.02), (0.100 * k, 0.085 * k, 0.050 * k))
        c.limb(P(X, 1.70, 0.02), P(X - 0.02 * face, 1.80, 0.02), 0.085 * k, 0.050 * k)
    else:
        c.ball(P(X - 0.015 * face, 1.715, 0.02), (0.158 * k, 0.110 * k, 0.082 * k))
        for q in (-1, 0, 1):
            c.limb(P(X - 0.13, 1.705 + 0.045 * q, 0.07), P(X + 0.12, 1.735 + 0.045 * q, 0.07), 0.026 * k, 0.026 * k)
        c.ball(P(X - 0.015 * face, 1.80, 0.02), (0.060 * k, 0.050 * k, 0.040 * k))
    for (ex, ez), (hx, hz) in arms:
        c.limb(P(math.copysign(0.165, ex), 1.33, 0.05), P(ex, ez, 0.09), 0.076 * k, 0.074 * k)
        c.limb(P(ex, ez, 0.09), P(hx, hz, 0.13), 0.074 * k, 0.082 * k)
        t = V((hx - ex, hz - ez)).normalized() * 0.10
        c.limb(P(hx, hz, 0.13), P(hx + t.x, hz + t.y, 0.13), 0.036 * k, 0.030 * k)


def galley(c, x0, z0, k, y, oars=0, sails=()):
    """Galley under lateen sails, bow to the left; (x0, z0) = its waterline amidships, k = size (1 = 1.7 m long)."""
    P = lambda x, d, z: (x0 + k * x, y + k * d, z0 + k * z)
    st = ((-0.80, 0.13, 0.21), (-0.62, 0.05, 0.20), (-0.30, 0.0, 0.19), (0.20, 0.0, 0.20), (0.50, 0.03, 0.24), (0.68, 0.10, 0.34), (0.80, 0.22, 0.46))      # x, keel, rail
    c.loft([[P(x, -0.06, a), P(x, 0.05, a), P(x, 0.09, a + 0.45 * (b - a)), P(x, 0.075, b), P(x, -0.06, b)] for x, a, b in st])
    c.chain([(P(x, 0.085, b), 0.017 * k) for x, a, b in st])                          # gunwale
    c.limb(P(-0.79, 0.04, 0.18), P(-1.00, 0.04, 0.235), 0.022 * k, 0.010 * k)         # the beak over the bow
    c.chain([(P(0.44, 0.06, 0.25), 0.014 * k), (P(0.47, 0.06, 0.40), 0.014 * k), (P(0.58, 0.06, 0.48), 0.016 * k), (P(0.74, 0.06, 0.52), 0.016 * k)])      # stern awning
    c.loft([[P(x, -0.05, a), P(x, 0.05, a), P(x, 0.055, b), P(x, -0.05, b)] for x, a, b in ((0.47, 0.22, 0.38), (0.60, 0.26, 0.47), (0.76, 0.38, 0.51))])
    for i in range(oars):
        x = -0.56 + 0.98 * i / max(1, oars - 1)
        c.limb(P(x, 0.09, 0.11), P(x + 0.10, 0.10, -0.10), 0.011 * k, 0.014 * k)
    for F, H, C in sails:       # forward foot of the yard, its peak, the sheet; mast through the yard
        F, H, C = V(F), V(H), V(C)
        m = F.lerp(H, 0.52)
        c.limb(P(m.x, 0.02, 0.18), P(m.x, 0.02, m.y + 0.16), 0.020 * k, 0.016 * k)
        rings = []
        for i in range(9):
            t = 0.05 + 0.95 * i / 8
            a, b = F.lerp(H, t), F.lerp(C, t)
            front = []
            for q in range(9):
                h = q / 8
                p = a.lerp(b, h)
                front.append(P(p.x + 0.05 * math.sin(math.pi * h) * t, 0.030 + 0.075 * math.sin(math.pi * h) ** 0.8 * t ** 0.5 + 0.010 * math.cos(6 * math.pi * h), p.y))
            rings.append(front + [(front[-1][0], y - 0.05 * k, front[-1][2]), (front[0][0], y - 0.05 * k, front[0][2])])
        c.loft(rings)
        d = (H - F).normalized() * 0.05
        c.limb(P(F.x - d.x, 0.045, F.y - d.y), P(H.x + d.x, 0.045, H.y + d.y), 0.017 * k, 0.013 * k)
        top = V((m.x, m.y + 0.15))      # pennant
        rows = []
        for i in range(8):
            f = i / 7
            zc = top.y + 0.022 * math.sin(f * 7.5)
            rows.append([P(top.x + 0.27 * f, -0.03, zc - 0.036 * (1 - f) - 0.004), P(top.x + 0.27 * f, 0.035, zc - 0.036 * (1 - f) - 0.004),
                         P(top.x + 0.27 * f, 0.035, zc + 0.036 * (1 - f) + 0.004), P(top.x + 0.27 * f, -0.03, zc + 0.036 * (1 - f) + 0.004)])
        c.loft(rows)


def relief_fleet():
    """The fleet at sea: a galley under two lateen sails with her oars out, another on the horizon, rolling waves."""
    c = Clay()
    c.loft(SLAB)
    galley(c, 0.86, 0.50, 0.42, 0.0, 0, (((-0.46, 0.34), (0.28, 1.20), (0.34, 0.32)),))
    galley(c, -0.10, 0.23, 1.0, 0.02, 12, (((-0.78, 0.30), (-0.34, 0.80), (-0.30, 0.28)), ((-0.27, 0.32), (0.40, 1.02), (0.42, 0.34))))
    for z, y, r, n, s_ in ((0.045, 0.055, 0.034, 5.0, 0.0), (0.125, 0.030, 0.026, 6.0, 1.3), (0.200, 0.012, 0.018, 7.0, 2.4)):
        pts = []
        for i in range(47):
            x = -1.15 + 2.30 * i / 46
            f = (n * (x + 1.15) / 2.3 + s_) % 1.0
            pts.append(((x, y, z + 0.050 * (1 - abs(2 * f - 1)) ** 2.2), r))      # crested waves
        c.chain(pts)
    c.chain([((0.52, 0.0, 0.50), 0.010), ((1.15, 0.0, 0.50), 0.010)])
    return c


def relief_court():
    """Barbaros received by the sultan: robed, turbaned figures before arched doors."""
    c = Clay()
    c.loft(SLAB)
    for cx, w, top in ((-0.88, 0.40, 1.18), (0.10, 0.20, 1.26), (0.66, 0.20, 1.26)):
        pts = [(cx - w / 2, 0.0, 0.25), (cx - w / 2, 0.0, top - w / 2)] + [(cx - w / 2 * math.cos(math.pi * q / 8), 0.0, top - w / 2 + w / 2 * math.sin(math.pi * q / 8)) for q in range(1, 8)] \
            + [(cx + w / 2, 0.0, top - w / 2), (cx + w / 2, 0.0, 0.25)]
        c.chain([(p, 0.020) for p in pts])
    fold = (((-0.23, 1.10), (-0.05, 1.03)), ((0.23, 1.10), (0.05, 1.01)))
    robed(c, -0.97, 0.22, 0.72, -0.03, 1, 0.05, fold)
    robed(c, -0.02, 0.22, 0.82, -0.02, 1, 0.0, fold, True)
    robed(c, 0.68, 0.22, 0.84, -0.02, -1, 0.0, fold, True)
    robed(c, -0.66, 0.10, 0.94, 0.02, 1, 0.13, (((0.10, 1.05), (0.24, 0.96)),))
    robed(c, -0.34, 0.07, 1.04, 0.05, 1, 0.10, (((0.12, 1.06), (0.34, 1.02)),))
    c.loft([[(xx, 0.0, zz), (xx, 0.10, zz), (xx, 0.10, zz + 0.12), (xx, 0.0, zz + 0.12)] for xx, zz in ((0.12, 0.10), (0.68, 0.10))])       # dais
    robed(c, 0.40, 0.21, 1.08, 0.04, -1, -0.03, (((-0.24, 1.08), (-0.42, 0.98)), ((0.25, 1.10), (0.06, 1.00))))
    robed(c, 0.92, 0.07, 1.06, 0.04, 0, 0.0, (((0.27, 1.06), (0.24, 0.80)), ((-0.23, 1.10), (-0.05, 1.03))))
    return c
