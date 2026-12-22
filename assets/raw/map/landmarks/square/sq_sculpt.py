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
REC, MAIN, WORN = (0.055, 0.072, 0.066), (0.265, 0.230, 0.185), (0.70, 0.59, 0.43)


def patina(ao, up, edge):
    """Dark greenish recesses, brown bronze, rubbed bright on the ridges and where the rain runs."""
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


def pour(g, cast, place, turn, reach, keep=None, flip=False):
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
        cols.append(patina(1 - hit / max(tot, 1e-6), turn(n).z, e))
    W = [tuple(place(p)) for p in vs]
    for f in fs:
        if keep and not keep(sum((vs[i] for i in f), V()) / len(f)):
            continue
        f = f[::-1] if flip else f
        pts = [W[i] for i in f]
        g._push(pts, [kit_lib.pal_uv("white", p, (0, 100)) for p in pts], [cols[i] for i in f], 0, True)


# ---------------------------------------------------------------- figures
def head(c, x, y, z, yaw=0.0, beard=False, k=1.0):
    """Skull with brow, nose, ears, moustache; yaw turns it to the figure's left (degrees)."""
    a = math.radians(yaw)
    P = lambda px, py, pz: (x + k * (px * math.cos(a) - py * math.sin(a)), y + k * (px * math.sin(a) + py * math.cos(a)), z + k * pz)
    m = Matrix.Rotation(a, 3, "Z")
    c.ball(P(0, -0.012, 0.03), (0.083 * k, 0.102 * k, 0.108 * k), m)
    c.ball(P(0, 0.022, -0.05), (0.064 * k, 0.076 * k, 0.082 * k), m)          # jaw
    c.limb(P(-0.045, 0.078, 0.026), P(0.045, 0.078, 0.026), 0.018 * k, 0.018 * k)   # brow
    c.limb(P(0, 0.092, 0.020), P(0, 0.112, -0.028), 0.012 * k, 0.018 * k)    # nose
    for s_ in (-1, 1):
        c.ball(P(s_ * 0.085, -0.01, -0.005), (0.012 * k, 0.022 * k, 0.034 * k), m)
        c.limb(P(0.004 * s_, 0.098, -0.050), P(s_ * 0.045, 0.076, -0.062), 0.013 * k, 0.009 * k)
        c.ball(P(s_ * 0.044, 0.052, -0.030), 0.027 * k)
    c.limb(P(-0.018, 0.088, -0.078), P(0.018, 0.088, -0.078), 0.010 * k, 0.010 * k)
    if beard:
        c.ball(P(0, 0.060, -0.105), (0.074 * k, 0.058 * k, 0.070 * k), m)
        for s_ in (-1, 1):
            c.limb(P(s_ * 0.066, 0.02, -0.03), P(s_ * 0.045, 0.05, -0.115), 0.030 * k, 0.034 * k)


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
    head(c, 0, 0.03, 1.715, 0, True, 1.06)
    # the turban: a great bulb of wound cloth, the ribbed cap just showing in its crown
    c.ball((0, -0.015, 1.900), (0.195, 0.200, 0.135))
    n = 18
    for q in range(n):
        a, b, m_ = TAU * q / n, TAU * (q + 2.2) / n, TAU * (q + 1.1) / n
        P = lambda t, r, z: (r * math.cos(t), -0.015 + r * math.sin(t), z)
        c.chain([(P(a, 0.150, 1.795), 0.034), (P(m_, 0.192, 1.880), 0.042), (P(b, 0.120, 1.990), 0.036)])
    c.ball((0, -0.015, 2.025), (0.070, 0.070, 0.050))
    return c


def levent_sword():
    """On his right: bald, moustached, open vest and broad sash, a short sword held low."""
    c = Clay()
    leg_bare(c, (0.10, 0.0, 0.93), (0.155, 0.04, 0.52), (0.175, 0.0, 0.10), (0.215, 0.18, 0.035))
    leg_bare(c, (-0.10, 0.0, 0.93), (-0.145, -0.01, 0.52), (-0.155, -0.05, 0.10), (-0.185, 0.13, 0.035))
    c.ball((0, 0, 0.90), (0.18, 0.15, 0.12))
    c.oval([(0.92, 0, 0, 0.15, 0.13), (1.02, 0, 0, 0.180, 0.140), (1.20, 0, 0.0, 0.205, 0.145), (1.34, 0, 0.0, 0.225, 0.145), (1.43, 0, -0.01, 0.17, 0.11), (1.49, 0, -0.01, 0.08, 0.075)])
    for q, z in enumerate((0.965, 1.01, 1.055, 1.10, 1.145)):
        c.oval([(z - 0.022, 0, 0.0, 0.185, 0.150), (z, 0, 0.0, 0.207 + 0.004 * q, 0.166), (z + 0.022, 0, 0.0, 0.188, 0.150)])
    c.oval([(1.165, 0, 0.0, 0.20, 0.155), (1.20, 0, 0.0, 0.228, 0.180), (1.245, 0, 0.0, 0.205, 0.158)])
    for s_ in (-1, 1):
        c.chain([((s_ * 0.105, 0.045, 1.475), 0.026), ((s_ * 0.120, 0.115, 1.36), 0.026), ((s_ * 0.035, 0.150, 1.23), 0.024)], 0.6, (s_, -0.6, 0))
        c.ball((s_ * 0.070, 0.095, 1.365), (0.070, 0.050, 0.055))            # chest
        c.ball((s_ * 0.205, -0.005, 1.405), 0.080)
    c.limb((0, -0.01, 1.45), (0, 0.01, 1.56), 0.060, 0.055)
    head(c, 0, 0.02, 1.655, 8)
    c.chain([((0.225, -0.01, 1.405), 0.066), ((0.300, -0.03, 1.15), 0.050), ((0.345, 0.05, 0.91), 0.034)])
    hand(c, (0.345, 0.05, 0.91), (0.10, 0.30, -0.9), (-0.8, 0.1, 0), 0.8)
    c.limb((0.345, 0.045, 0.86), (0.385, 0.115, 0.80), 0.018, 0.018)
    c.limb((0.335, 0.115, 0.845), (0.430, 0.080, 0.785), 0.014, 0.014)
    c.limb((0.385, 0.115, 0.80), (0.560, 0.330, 0.480), 0.028, 0.014, 0.4, (1, -0.6, 0))
    c.chain([((-0.225, -0.01, 1.405), 0.066), ((-0.285, -0.07, 1.15), 0.050), ((-0.250, 0.02, 0.92), 0.034)])
    hand(c, (-0.250, 0.02, 0.92), (0.1, 0.3, -0.9), (0.8, 0.1, 0), 0.5)
    return c


def levent_knife():
    """On his left: half turned away, looking out over his shoulder, a curved knife across the body, the other arm
    stretched back to the stele."""
    c = Clay()
    leg_bare(c, (0.10, 0.02, 0.88), (0.150, 0.20, 0.52), (0.170, 0.10, 0.10), (0.205, 0.28, 0.035))
    leg_bare(c, (-0.10, -0.02, 0.88), (-0.150, -0.05, 0.50), (-0.190, -0.24, 0.10), (-0.240, -0.08, 0.035))
    c.ball((0, 0, 0.87), (0.18, 0.15, 0.12))
    c.oval([(0.88, 0, 0, 0.15, 0.13), (0.98, 0, 0.01, 0.180, 0.140), (1.16, 0, 0.03, 0.205, 0.145), (1.30, 0, 0.05, 0.225, 0.145), (1.39, 0, 0.05, 0.17, 0.11), (1.45, 0, 0.055, 0.08, 0.075)])
    for q, z in enumerate((0.93, 0.975, 1.02, 1.065)):
        c.oval([(z - 0.022, 0, 0.012, 0.185, 0.150), (z, 0, 0.012, 0.208, 0.168), (z + 0.022, 0, 0.012, 0.188, 0.150)])
    for s_ in (-1, 1):
        c.chain([((s_ * 0.110, 0.105, 1.43), 0.024), ((s_ * 0.135, 0.180, 1.28), 0.026), ((s_ * 0.120, 0.175, 1.08), 0.024)], 0.6, (s_, -0.6, 0))
        c.ball((s_ * 0.070, 0.150, 1.325), (0.070, 0.050, 0.055))
        c.ball((s_ * 0.205, 0.045, 1.365), 0.082)
        c.ball((s_ * 0.090, -0.060, 1.310), (0.090, 0.045, 0.090))           # shoulder blades
    c.limb((0, 0.045, 1.41), (0, 0.07, 1.52), 0.062, 0.056)
    head(c, 0, 0.085, 1.615, -38)
    c.chain([((0.225, 0.045, 1.365), 0.070), ((0.315, 0.13, 1.13), 0.054), ((0.160, 0.325, 1.02), 0.036)])
    hand(c, (0.160, 0.325, 1.02), (-0.8, 0.5, -0.1), (-0.3, -0.7, 0.2), 0.85)
    c.chain([((0.13, 0.36, 1.03), 0.018), ((0.05, 0.40, 1.02), 0.026), ((-0.06, 0.46, 1.05), 0.024), ((-0.15, 0.49, 1.13), 0.010)], 0.4, (0, 1, 0))
    c.chain([((-0.225, 0.045, 1.365), 0.070), ((-0.400, -0.12, 1.22), 0.052), ((-0.520, -0.32, 1.08), 0.036)])
    hand(c, (-0.520, -0.32, 1.08), (-0.5, -0.7, -0.35), (-0.3, 0.2, 0.9), 0.1)
    return c


# ---------------------------------------------------------------- reliefs (x along the panel, y out of it, z up; 2.3 x 1.4 m)
SLAB = [[(-1.15, -0.05, z), (1.15, -0.05, z), (1.15, 0.0, z), (-1.15, 0.0, z)] for z in (0.0, 1.4)]


def low(c, x, z, h, lean=0.0, turban=False, robe=False, arm=None, arm2=None, d=0.03, step=0.10):
    """Relief figure of height h standing at (x, z)."""
    k = h / 1.8
    P = lambda a, b: (x + a * k + lean * b * k, d, z + b * k)
    f = dict(flat=0.55, side=(0, 1, 0))
    if robe:
        c.limb(P(0, 1.25), P(0, 0.10), 0.17 * k, 0.30 * k, **f)
        for q in (-0.18, -0.06, 0.07, 0.19):
            c.limb((P(q * 0.7, 1.1)[0], d + 0.05 * k, P(0, 1.1)[2]), (P(q * 1.3, 0.05)[0], d + 0.08 * k, P(0, 0.05)[2]), 0.030 * k, 0.040 * k)
    else:
        for s_ in (-1, 1):
            c.limb(P(s_ * 0.09, 0.95), P(s_ * (0.14 + step), 0.52), 0.13 * k, 0.11 * k, **f)
            c.limb(P(s_ * (0.14 + step), 0.52), P(s_ * (0.14 + 1.5 * step), 0.06), 0.060 * k, 0.045 * k, **f)
            c.limb(P(s_ * (0.14 + 1.5 * step), 0.05), P(s_ * (0.14 + 1.5 * step) + 0.14, 0.04), 0.045 * k, 0.035 * k, **f)
        c.limb(P(0, 0.95), P(0, 1.35), 0.15 * k, 0.19 * k, **f)
    c.limb(P(-0.17, 1.40), P(0.17, 1.40), 0.085 * k, 0.085 * k, **f)
    c.ball(P(0, 1.66), (0.095 * k, 0.075 * k, 0.125 * k))
    if turban:
        c.ball(P(0, 1.78), (0.155 * k, 0.10 * k, 0.095 * k))
        c.ball(P(0.02, 1.54), (0.07 * k, 0.07 * k, 0.09 * k))
    for a in (arm, arm2):
        if a:
            (ex, ez), (hx, hz) = a
            c.limb(P(math.copysign(0.18, ex), 1.38), P(ex, ez), 0.062 * k, 0.050 * k, **f)
            c.limb(P(ex, ez), P(hx, hz), 0.050 * k, 0.038 * k, **f)


def relief_gun():
    """The gun crew: a wheeled cannon run out, barrels and coiled rope."""
    c = Clay()
    c.loft(SLAB)
    f = dict(flat=0.6, side=(0, 1, 0))
    c.limb((-0.62, 0.04, 0.70), (0.02, 0.05, 0.52), 0.060, 0.090, **f)
    c.limb((-0.66, 0.04, 0.71), (-0.60, 0.04, 0.695), 0.078, 0.078, **f)
    c.limb((-0.42, 0.03, 0.42), (0.08, 0.03, 0.32), 0.085, 0.085, **f)
    for x, z in ((-0.42, 0.26), (0.06, 0.17)):
        c.ball((x, 0.05, z), (0.105, 0.045, 0.105))
        c.ball((x, 0.09, z), 0.034)
    low(c, -0.86, 0.10, 1.02, 0.08, True, False, ((0.34, 1.08), (0.55, 0.92)), ((0.10, 1.0), (0.42, 0.85)), 0.05, 0.16)
    low(c, 0.27, 0.06, 0.92, -0.16, False, False, ((-0.32, 1.10), (-0.55, 0.92)), ((-0.15, 1.0), (-0.42, 0.80)), 0.06, 0.18)
    low(c, -0.40, 0.42, 0.72, -0.12, False, False, ((-0.40, 1.15), (-0.75, 1.25)), None, 0.01, 0.10)
    low(c, -0.06, 0.52, 0.80, 0.0, True, False, ((0.38, 1.15), (0.62, 1.30)), None, 0.0, 0.08)
    low(c, 0.80, 0.24, 0.80, 0.0, False, False, ((-0.30, 1.32), (-0.10, 1.62)), ((0.32, 1.35), (0.15, 1.66)), 0.02, 0.05)
    for x in (0.58, 0.76):
        c.limb((x, 0.02, 0.08), (x, 0.02, 0.30), 0.090, 0.090, 0.7, (0, 1, 0))
        c.limb((x, 0.02, 0.14), (x, 0.02, 0.24), 0.100, 0.100, 0.7, (0, 1, 0))
    c.limb((1.02, 0.0, 0.0), (1.02, 0.0, 1.4), 0.050, 0.050)
    c.limb((0.50, 0.0, 1.18), (0.98, 0.0, 1.18), 0.030, 0.030)
    c.limb((0.52, 0.0, 0.85), (0.52, 0.0, 1.18), 0.028, 0.028)
    for r in (0.05, 0.09, 0.13):
        for q in range(10):
            a, b = TAU * q / 10, TAU * (q + 1) / 10
            c.limb((0.95 + r * math.cos(a), 0.03, 0.09 + 0.5 * r * math.sin(a)), (0.95 + r * math.cos(b), 0.03, 0.09 + 0.5 * r * math.sin(b)), 0.014, 0.014)
    return c


def relief_court():
    """Barbaros received by the sultan: robed, turbaned figures before arched doors."""
    c = Clay()
    c.loft(SLAB)
    for cx, w, top in ((-0.88, 0.40, 1.18), (0.10, 0.20, 1.26), (0.66, 0.20, 1.26)):
        pts = [(cx - w / 2, 0.0, 0.25), (cx - w / 2, 0.0, top - w / 2)] + [(cx - w / 2 * math.cos(math.pi * q / 8), 0.0, top - w / 2 + w / 2 * math.sin(math.pi * q / 8)) for q in range(1, 8)] \
            + [(cx + w / 2, 0.0, top - w / 2), (cx + w / 2, 0.0, 0.25)]
        c.chain([(p, 0.020) for p in pts])
    low(c, -0.96, 0.16, 0.70, 0.0, False, True, None, None, -0.01)
    low(c, -0.62, 0.10, 0.92, 0.12, True, True, ((0.28, 1.05), (0.34, 0.92)), None, 0.03)
    low(c, -0.34, 0.08, 1.04, 0.10, True, True, ((0.36, 1.05), (0.62, 0.98)), None, 0.06)
    low(c, -0.04, 0.22, 0.84, 0.0, False, True, None, None, 0.0)
    c.limb((0.12, 0.03, 0.13), (0.58, 0.03, 0.13), 0.070, 0.070)
    low(c, 0.35, 0.20, 1.10, -0.02, True, True, ((-0.34, 1.05), (-0.55, 0.95)), ((0.26, 1.08), (0.10, 0.95)), 0.06)
    low(c, 0.70, 0.20, 0.92, 0.0, True, True, None, None, 0.01)
    low(c, 0.95, 0.07, 1.06, -0.02, True, True, ((0.30, 1.05), (0.22, 0.72)), None, 0.06)
    return c
