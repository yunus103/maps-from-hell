"""The courier moto's wheels, used by street_car.py. The raw model is one closed shell with the tyres, rims and engine
grown together. The wheels are measured on it, cut out of it as clean solids of revolution (what they were grown into
gets a closed, dark wheel well) and modelled anew as lathes. Arrays are the raw file's: metres, y up, nose at +z."""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# The tyre across, as measured on the raw model: share of the half width, share of the radius.
CROWN = [(.10, 1), (.30, .991), (.50, .9735), (.68, .9475), (.83, .915)]
WALL = [(.93, .887), (.985, .855), (1, .80), (.985, .757), (.92, .718), (.87, .705)]
CLEARANCE = .0025, .0055  # m between a tyre and what is around it, sideways and outwards: simplifying flattens the well
GUARD = .011  # m, from the rear tyre to the outside of the mudguard that was grown onto it
GEARBOX = .070  # m, its inner side
ALBEDO = .6  # of the material: the vertex colours are 8 bits linear, dark rubber needs the lower ones


# ---------------------------------------------------------------- measuring
def measure(pos):
    """Hub and radius from the silhouette of the free part of each tread, half width from the walls."""
    specs = []
    for name, y, z, r, lo, hi in (("wheel_F", .241, .715, .241, 150, 365), ("wheel_R", .245, -.57, .245, 160, 350)):
        for reach in (.008, .008, .004, .002, .002, .002):
            d = pos[:, 1:] - (y, z)
            radial = np.hypot(*d.T)
            angle = (np.degrees(np.arctan2(d[:, 0], d[:, 1])) - lo) % 360
            tread = (np.abs(pos[:, 0]) < .03) & (np.abs(radial - r) < reach) & (angle < hi - lo)
            bins = (angle[tread] / 2.5).astype(int)
            order = np.lexsort((radial[tread], bins))
            last = np.append(np.diff(bins[order]) > 0, True)
            p = pos[tread][order][last][:, 1:]
            # Kåsa circle: |p|² = 2 c·p + k
            (cy, cz, k), *_ = np.linalg.lstsq(np.column_stack((2 * p, np.ones(len(p)))), (p ** 2).sum(1), rcond=None)
            y, z, r = cy, cz, math.sqrt(k + cy ** 2 + cz ** 2)
        d = pos[:, 1:] - (y, z)
        radial = np.hypot(*d.T)
        wall = (np.abs(radial / r - .80) < .03) & (d[:, 0] < -.5 * r) & (np.abs(pos[:, 0]) < .063)
        half = float(np.percentile(np.abs(pos[wall, 0]), 95))
        print(f"[moto] {name}: hub y {y:.4f} z {z:.4f}, radius {r:.4f}, half width {half:.4f}")
        specs.append({"name": name, "hub": Vector((0, -z, y)), "r": r, "half": half, "front": name == "wheel_F"})
    return specs


# ---------------------------------------------------------------- cutting
def tyre_radius(spec, x):
    """Of the tyre's surface at a distance from its middle plane."""
    u, v = np.array([(0, 1)] + CROWN + WALL[:3]).T
    return spec["r"] * np.interp(np.abs(x) / spec["half"], u, v)


def raise_guard(pos, normal, spec):
    # The rear mudguard's front end sinks into the tyre. Bring its outside far enough out to stay a mudguard.
    d = pos[:, 1:].astype(np.float64) - (spec["hub"].z, -spec["hub"].y)
    radial = np.hypot(*d.T)
    angle = np.degrees(np.arctan2(d[:, 0], d[:, 1])) % 360
    outward = (normal[:, 1:] * d).sum(1) / radial
    floor = tyre_radius(spec, pos[:, 0]) + GUARD
    skin = ((np.abs(pos[:, 0]) < spec["half"]) & (angle > 60) & (angle < 100) & (outward > .3)
            & (radial < floor) & (radial > floor - .035))
    out = pos.copy()
    out[skin, 1:] = (spec["hub"].z, -spec["hub"].y) + d[skin] * (floor / radial)[skin, None]
    return out


def cutter(spec, uv):
    """The space the wheel turns in. Its faces become the walls of the wheel well: normals towards the axle."""
    r, half = spec["r"], spec["half"]
    tyre = [(half * u, r * v) for u, v in CROWN + WALL[:3]]
    # The clearance goes along the profile's normal
    out = []
    for i, (x, y) in enumerate(tyre):
        (x0, y0), (x1, y1) = tyre[max(i - 1, 0)], tyre[min(i + 1, len(tyre) - 1)]
        n = Vector((y0 - y1, x1 - x0)).normalized()
        out.append((x + CLEARANCE[0] * n.x, y + CLEARANCE[1] * n.y))
    wide = half + CLEARANCE[0]
    # No wheel part is wider than the tyre: carModel.ts sizes a bought wheel by the stock one's bounding box, and its
    # spokes need the room inside the rim. Beyond that a stub of the axle stays with the body.
    if spec["front"]:
        # hub and discs up to the fork, the calipers' inner halves
        left = right = [(half + .0008, 0), (half + .0008, .013), (.0635, .013), (.0635, .066), (.0600, .068), (.0600, .140), (wide, .152)]
    else:
        # The disc and the bits of bracket round it are the wheel's too, up to the gearbox
        left, right = [(half + .0008, 0), (half + .0008, .0325), (GEARBOX, .0325), (GEARBOX, .150), (wide, .152)], [(wide, 0), (wide, .152)]
    crown = [(wide, r * .80)] + out[::-1][1:]
    profile = left + crown + [(-x, y) for x, y in crown[::-1] + right[::-1]]
    count = 96
    verts, faces, normals = [], [], []
    rings = []
    for x, y in profile:
        n = 1 if y == 0 else count
        rings.append(range(len(verts), len(verts) + n))
        verts += [(x, spec["hub"].z + y * math.sin(math.tau * i / count), -spec["hub"].y + y * math.cos(math.tau * i / count)) for i in range(n)]
    for k in range(len(rings) - 1):
        (x0, y0), (x1, y1) = profile[k], profile[k + 1]
        n = Vector((y0 - y1, x1 - x0)).normalized()  # into the solid when walked from +x over the crown to -x
        for i in range(count):
            j = (i + 1) % count
            a, b = rings[k], rings[k + 1]
            corners = [(a[i % len(a)], i), (a[j % len(a)], i + 1), (b[j % len(b)], i + 1), (b[i % len(b)], i)]
            seen, face, nrm = set(), [], []
            for v, at in corners:
                if v not in seen:
                    seen.add(v)
                    face.append(v)
                    t = math.tau * at / count
                    nrm.append((n.x, n.y * math.sin(t), n.y * math.cos(t)))
            faces.append(face)
            normals += nrm
    return np.array(verts), faces, np.array(normals, np.float32), np.tile(np.asarray(uv, np.float32), (len(normals), 1))


def shell(name, verts, faces, normals, uv):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(verts).tolist(), [], faces if isinstance(faces, list) else faces.tolist())
    me.attributes.new("nrm", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", np.asarray(normals, np.float32).ravel())
    me.attributes.new("st", "FLOAT2", "CORNER").data.foreach_set("vector", np.asarray(uv, np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def dark_texel(pos, uv, spec, pixels):
    """A spot of the raw tyre's wall whose surroundings on the atlas are even and dark."""
    h, w = pixels.shape[:2]
    d = pos[:, 1:] - (spec["hub"].z, -spec["hub"].y)
    wall = np.where((np.abs(np.hypot(*d.T) / spec["r"] - .81) < .05) & (d[:, 0] < -.4 * spec["r"]))[0][::7]
    x, y = (uv[wall, 0] * w).astype(int), ((1 - uv[wall, 1]) * h).astype(int)
    fits = (x > 24) & (y > 24) & (x < w - 24) & (y < h - 24)
    spread = [np.ptp(pixels[b - 24:b + 24:4, a - 24:a + 24:4].max(-1)) for a, b in zip(x[fits], y[fits])]
    return uv[wall[fits][int(np.argmin(spread))]]


def carve(pos, normal, uv, faces, specs, pixels):
    """The body without its wheels: closed where they were grown into it, everything else as it came."""
    dark = dark_texel(pos, uv, specs[0], pixels)
    pos = raise_guard(pos, normal, specs[1])
    # One vertex per place makes the shell closed; the split normals and UVs go along on the corners.
    _, first, weld = np.unique(np.round(pos * 1e5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    corners = faces.ravel()
    body = shell("fused", pos[first], weld.ravel()[faces], normal[corners], uv[corners])
    for spec in specs:
        mod = body.modifiers.new(spec["name"], "BOOLEAN")
        mod.operation, mod.solver, mod.object = "DIFFERENCE", "MANIFOLD", shell("cut", *cutter(spec, dark))
    me = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    me.calc_loop_triangles()
    loops = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", loops)
    at = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", at)

    def read(attribute, count, width, key="vector"):
        a = np.empty(count * width, np.float32)
        attribute.foreach_get(key, a)
        return a.reshape(-1, width)
    P = read(me.vertices, len(me.vertices), 3, "co")[at[loops]]
    N = read(me.attributes["nrm"].data, len(me.loops), 3)[loops]
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    UV = read(me.attributes["st"].data, len(me.loops), 2)[loops]
    for ob in [m.object for m in body.modifiers] + [body]:
        bpy.data.objects.remove(ob)
    P, N, UV = drop_crumbs(P, N, UV)
    _, first, index = np.unique(np.column_stack((np.round(P * 1e6), np.round(N * 1e3), np.round(UV * 1e6))).astype(np.int64),
                                axis=0, return_index=True, return_inverse=True)
    print(f"[moto] carved body: {len(P) // 3} triangles")
    return P[first], N[first], UV[first], index.reshape(-1, 3).astype(np.uint32)


def drop_crumbs(P, N, UV):
    """Removes what the cut left without a connection to the moto."""
    _, v = np.unique(np.round(P * 1e6).astype(np.int64), axis=0, return_inverse=True)
    tri = v.reshape(-1, 3)
    label = np.arange(tri.max() + 1)
    while True:
        low = label[tri].min(1)
        new = label.copy()
        for k in range(3):
            np.minimum.at(new, tri[:, k], low)
        new = new[new]
        if (new == label).all():
            break
        label = new
    part = label[tri[:, 0]]
    keep = np.zeros(len(tri), bool)
    for i, count in zip(*np.unique(part, return_counts=True)):
        m = part == i
        p = P.reshape(-1, 3, 3)[m].reshape(-1, 3)
        size = np.ptp(p, axis=0)
        keep[m] = size.max() > .12
        print("[moto] part", count, p.min(0).round(3), p.max(0).round(3), "kept" if size.max() > .12 else "dropped")
    k = np.repeat(keep, 3)
    return P[k], N[k], UV[k]


# ---------------------------------------------------------------- the new wheel
RUBBER, STEEL = .028, .46
PITCHES, SEGMENTS = 24, 48
SPOKES = 5
AO_DIRS = 48


class Surface:
    """Triangles with their own normals and a brightness. `group`: vertices that are alike by symmetry, they share
    their occlusion so that the turning wheel has no spots."""

    def __init__(self):
        self.P, self.N, self.tone, self.group, self.F, self.count, self.groups = [], [], [], [], [], 0, 0

    def add(self, P, N, tone, group, F):
        P, N, F = np.asarray(P, float), np.asarray(N, float), np.asarray(F, int)
        a, b, c = (P[F[:, i]] for i in range(3))
        across = np.cross(b - a, c - a)
        solid = np.linalg.norm(across, axis=1) > 1e-10
        flip = (across * N[F].sum(1)).sum(1) < 0
        F = np.where(flip[:, None], F[:, ::-1], F)[solid]
        self.P.append(P)
        self.N.append(N)
        self.tone.append(np.broadcast_to(np.asarray(tone, float), len(P)))
        self.group.append(np.where(np.asarray(group) < 0, -1, np.asarray(group) + self.groups))
        self.groups = max(self.groups, self.group[-1].max() + 1)
        self.F.append(F + self.count)
        self.count += len(P)

    def lathe(self, profile, tones, segments=SEGMENTS):
        """Smooth along the profile, [(x, radius)] walked up on the +x side, over the top and down on the other."""
        x, r = np.array(profile, float).T
        n = profile_normals(x, r)
        angle = np.arange(segments) * math.tau / segments
        P = np.concatenate([ring(x[i], r[i], angle) for i in range(len(x))])
        N = np.concatenate([ring(n[i, 0], n[i, 1], angle) for i in range(len(x))])
        i, j = np.meshgrid(np.arange(len(x) - 1) * segments, np.arange(segments), indexing="ij")
        k = (j + 1) % segments
        F = np.concatenate([np.stack(t, -1).reshape(-1, 3) for t in ((i + j, i + k, i + segments + k), (i + j, i + segments + k, i + segments + j))])
        self.add(P, N, np.repeat(np.broadcast_to(tones, len(x)), segments), np.repeat(np.arange(len(x)), segments), F)

    def grids(self, grids, tones, hints):
        """The same patch of (rows, columns) points at several places round the wheel; `hints`: roughly outwards."""
        for grid, hint in zip(grids, hints):
            rows, cols = grid.shape[:2]
            quads = np.cross(grid[1:, :-1] - grid[:-1, 1:], grid[1:, 1:] - grid[:-1, :-1])
            n = np.zeros_like(grid)
            for a, b in ((slice(None, -1), slice(None, -1)), (slice(1, None), slice(None, -1)), (slice(None, -1), slice(1, None)), (slice(1, None), slice(1, None))):
                n[a, b] += quads
            n /= np.linalg.norm(n, axis=2, keepdims=True)
            n *= np.sign((n * hint).sum(2, keepdims=True))
            i = (np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)).ravel()
            F = np.concatenate((np.column_stack((i, i + 1, i + cols + 1)), np.column_stack((i, i + cols + 1, i + cols))))
            start = self.groups
            self.add(grid.reshape(-1, 3), n.reshape(-1, 3), np.broadcast_to(tones, (rows, cols)).ravel(), np.arange(rows * cols), F)
            self.groups = start  # the next copy joins these groups
        self.groups = start + rows * cols

    def spots(self, x, facing, orbit, size, tone, count, turn=0., sides=6, long=1.):
        """Holes and bolt heads: small polygons lying on a face at `x`."""
        a = np.arange(sides) * math.tau / sides
        for k in range(count):
            t = turn + k * math.tau / count
            u, v = orbit + size * np.cos(a), size * long * np.sin(a)
            P = np.column_stack((np.full(sides, x), u * math.cos(t) - v * math.sin(t), u * math.sin(t) + v * math.cos(t)))
            F = [(0, i, i + 1) for i in range(1, sides - 1)]
            self.add(P, np.tile((facing, 0, 0), (sides, 1)), tone, np.full(sides, -1), F)

    def arrays(self):
        return (np.concatenate(self.P), np.concatenate(self.N), np.concatenate(self.tone),
                np.concatenate(self.group).astype(int), np.concatenate(self.F))


def ring(x, r, angle):
    return np.column_stack((np.full(len(angle), x), r * np.cos(angle), r * np.sin(angle)))


def profile_normals(x, r):
    """(axial, radial), outwards for a profile walked as `lathe` wants it."""
    d = np.column_stack((np.diff(x), np.diff(r)))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    t = np.vstack((d[:1], d[:-1] + d[1:], d[-1:]))
    n = np.column_stack((t[:, 1], -t[:, 0]))
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def tyre(s, spec):
    r, half = spec["r"], spec["half"]
    x, y = np.array(CROWN + WALL).T * [[half], [r]]
    n = -profile_normals(np.append(-x[0], x), np.append(y[0], y))[1:]
    tones = RUBBER * np.array([1.25, 1.25, 1.2, 1.15, 1.05, 1, .95, .95, .9, .85, .8])
    crown = len(CROWN)
    pitch = math.tau / PITCHES
    wide = np.array([0, 1, 1, .85, 0]) * math.radians(1.6) / 2  # half the groove, by column
    skew = np.radians([0, 3, 7.5, 12, 16])
    base = np.arange(PITCHES)[:, None] * pitch

    rib = np.arange(PITCHES * 3) * pitch / 3
    s.add(np.concatenate([ring(e * x[0], y[0], rib) for e in (1, -1)]), np.concatenate([ring(e * n[0, 0], n[0, 1], rib) for e in (1, -1)]),
          tones[0], np.zeros(len(rib) * 2, int), bands(2, len(rib)))
    stitches = []
    for side in (1, -1):
        phase = 0 if side > 0 else pitch / 3
        # per column, per pitch: groove's edges, then the two ribs between grooves, then the next groove's first edge
        angle = np.array([phase + skew[c] + base + np.array([wide[c], pitch / 3, 2 * pitch / 3, pitch - wide[c]]) for c in range(crown)])
        P = np.stack([ring(side * x[c], y[c], angle[c].ravel()) for c in range(crown)])
        N = np.stack([ring(side * n[c, 0], n[c, 1], angle[c].ravel()) for c in range(crown)])
        m = PITCHES * 4
        i = np.array([c * m + j for c in range(crown - 1) for j in range(m) if j % 4 != 3])
        F = np.concatenate((np.column_stack((i, i + 1, i + m + 1)), np.column_stack((i, i + m + 1, i + m))))
        s.add(P.reshape(-1, 3), N.reshape(-1, 3), np.repeat(tones[:crown], m), np.repeat(np.arange(crown), m), F)
        # grooves: two walls meeting at the bottom, pointed at both ends
        depth = .0024 * wide / wide.max()
        for k in range(PITCHES):
            mid = phase + skew + k * pitch
            bottom = np.concatenate([ring(side * x[c], y[c] - depth[c], mid[c:c + 1]) for c in range(crown)])
            for e in (-1, 1):
                edge = np.concatenate([ring(side * x[c], y[c], mid[c:c + 1] + e * wide[c]) for c in range(crown)])
                grid = np.stack((edge, bottom))
                hint = np.array((0, math.cos(mid[2]), math.sin(mid[2])))
                q = np.cross(grid[1, 1:-1] - grid[0, 1:-1], np.gradient(bottom, axis=0)[1:-1])
                q = np.vstack((q[:1], q, q[-1:]))
                q *= np.sign((q * hint).sum(1, keepdims=True)) / np.linalg.norm(q, axis=1, keepdims=True)
                i = np.arange(crown - 1)
                F = np.concatenate((np.column_stack((i, i + 1, i + crown + 1)), np.column_stack((i, i + crown + 1, i + crown))))
                s.add(grid.reshape(-1, 3), np.concatenate((q, q)), np.repeat([.010, .005], crown), np.full(2 * crown, -1), F)
        stitches.append((side, phase + skew[-1]))
    for side, turn in stitches:
        c = crown - 1
        stitch(s, side, (x[c], y[c], n[c], tones[c], PITCHES * 3, turn), (x[c + 1], y[c + 1], n[c + 1], tones[c + 1], SEGMENTS, 0.))
        wall = slice(c + 1, None)
        m = len(x) - c - 1
        P = np.concatenate([ring(side * a, b, ANGLES) for a, b in zip(x[wall], y[wall])])
        N = np.concatenate([ring(side * a, b, ANGLES) for a, b in n[wall]])
        s.add(P, N, np.repeat(tones[wall], SEGMENTS), np.repeat(np.arange(m), SEGMENTS), bands(m, SEGMENTS))


ANGLES = np.arange(SEGMENTS) * math.tau / SEGMENTS


def bands(rows, n):
    i, j = np.meshgrid(np.arange(rows - 1) * n, np.arange(n), indexing="ij")
    k = (j + 1) % n
    return np.concatenate([np.stack(t, -1).reshape(-1, 3) for t in ((i + j, i + k, i + n + k), (i + j, i + n + k, i + n + j))])


def stitch(s, side, outer, inner):
    """A band between two rings of different density."""
    P, N, tone, group, turns = [], [], [], [], []
    for g, (x, y, n, t, count, turn) in enumerate((outer, inner)):
        a = np.sort((turn + np.arange(count) * math.tau / count) % math.tau)
        P.append(ring(side * x, y, a))
        N.append(ring(side * n[0], n[1], a))
        tone += [t] * count
        group += [g] * count
        turns.append(np.append(a, a[0] + math.tau))
    F, i, j, (a, b) = [], 0, 0, turns
    n, m = len(a) - 1, len(b) - 1
    while i < n or j < m:
        if j == m or (i < n and a[i + 1] <= b[j + 1]):
            F.append((i % n, (i + 1) % n, n + j % m))
            i += 1
        else:
            F.append((i % n, n + (j + 1) % m, n + j % m))
            j += 1
    s.add(np.concatenate(P), np.concatenate(N), tone, group, F)


def rim(s, spec):
    r, half = spec["r"], spec["half"]
    for side in (1, -1):
        at = lambda *p: [(side * half * u, r * v) for u, v in p][::-side]
        s.lathe(at((.84, .708), (.90, .690), (.885, .668), (.85, .660)), .075)  # the lip
        s.lathe(at((.85, .660), (.765, .634)), .040)
        s.lathe(at((.765, .634), (.70, .604), (.42, .572), (.34, .555)), .034)
    s.lathe([(-half * .34, r * .555), (half * .34, r * .555)], .030)
    # Cast spokes, H-shaped across: two ridges and a sunk middle
    stations = np.array([.034, .062, .092, .118, .1335]) * r / .2428
    widths = np.array([.0200, .0185, .0175, .0205, .0290])
    turns = math.pi / 2 + np.arange(SPOKES) * math.tau / SPOKES
    along = [np.array((0, math.cos(t), math.sin(t))) for t in turns]
    across = [np.array((0, -math.sin(t), math.cos(t))) for t in turns]
    axle = np.array((1., 0, 0))

    def patch(a, b, tones):
        grids = []
        for u, v in zip(along, across):
            grids.append(np.array([[q * u + w * k * v + h * axle for k, h in (a, b)] for q, w in zip(stations, widths)]))
        return grids, tones
    edge, ridge, web = .0125, .0165, .0085
    for side in (1, -1):
        out = [side * axle] * SPOKES
        for e in (1, -1):
            s.grids(*patch((e, side * edge), (e * .88, side * ridge), .10), out)
            s.grids(*patch((e * .88, side * ridge), (e * .62, side * ridge), .058), out)
            s.grids(*patch((e * .62, side * ridge), (e * .50, side * web), .030), out)
        s.grids(*patch((.50, side * web), (-.50, side * web), .036), out)
        s.grids(*patch((side, -edge), (side, edge), .034), [side * v for v in across])
    # The valve, on the inside of the rim between the two lower spokes
    top, end = r * .556, r * .556 - .027
    a = np.arange(6) * math.tau / 6
    for (r0, w0), (r1, w1), tone in (((top, .0042), (end + .008, .0030), .03), ((end + .008, .0024), (end, .0024), .30), ((end, .0024), (end - .0001, 0), .30)):
        P = [(w * math.cos(t), w * math.sin(t), -q) for q, w in ((r0, w0), (r1, w1)) for t in a]
        N = [(math.cos(t), math.sin(t), 0) for _ in range(2) for t in a] if w1 else [(0, 0, 1)] * 12
        s.add(P, N, tone, np.repeat([0, 1], 6), bands(2, 6))


def brake_disc(s, x, side):
    """Steel band with drilled holes on a darker carrier with cooling windows; `x`: the outermost of it."""
    face = x - .0018
    at = lambda *p: [(side * (face + d), r) for d, r in p][::-side]
    s.lathe(at((-.0042, .1015), (-.0007, .1015)), .30)
    s.lathe(at((-.0007, .1015), (0, .1005)), .60)
    s.lathe(at((0, .1005), (0, .0635)), STEEL)
    s.lathe(at((0, .0635), (.0014, .0615)), .60)
    s.lathe(at((.0014, .0615), (.0014, .0335)), .22, 24)
    s.lathe(at((-.0042, .0560), (-.0042, .1015)), STEEL * .8)
    for orbit, turn in ((.0725, 0), (.0825, math.tau / 36), (.0925, math.tau / 18)):
        s.spots(side * (face + .0004), side, orbit, .0030, .012, 12, turn)
        s.spots(side * (face - .0046), -side, orbit, .0030, .012, 12, turn, 5)
    s.spots(side * x, side, .0490, .0045, .012, 12, math.tau / 24, 8, 1.7)
    # the hub's cap inside the carrier, with the end of the axle
    s.lathe(at((.0014, .0335), (0, .0315)), .30, 24)
    s.lathe(at((0, .0315), (0, .0120)), .070, 24)
    s.lathe(at((0, .0125), (.0018, .0125)), .30, 12)
    s.lathe(at((.0018, .0125), (.0018, 0)), .30, 12)
    s.spots(side * (face + .0004), side, .0225, .0038, .34, 5, math.pi / 2)


def hub(s, spec):
    if spec["front"]:
        for side in (1, -1):
            s.lathe([(side * x, r) for x, r in ((0, .042), (.018, .042), (.040, .0375), (.0505, .036))][::-side], .055, 24)
            brake_disc(s, spec["half"], side)
        return
    brake_disc(s, spec["half"], 1)
    s.lathe([(.0560, .050), (.030, .056), (-.036, .056), (-.0445, .053)], .28, 32)  # the drum
    s.lathe([(-.0445, .053), (-.0470, .050)], .46, 32)
    s.lathe([(-.0470, .050), (-.0470, .030)], .20, 32)
    s.lathe([(-.0470, .030), (-.0510, .027)], .30, 24)
    s.lathe([(-.0510, .027), (-.0510, 0)], .16, 24)
    s.lathe([(-.0510, .0115), (-.0585, .0115)], .34, 6)
    s.lathe([(-.0585, .0115), (-.0585, 0)], .40, 6)
    s.spots(-.0474, -1, .0400, .0042, .34, 5, math.pi / 2)


def occlusion(P, N, F, group):
    tree = BVHTree.FromPolygons(P.tolist(), F.tolist())
    # Cosine-weighted directions, the same for every vertex
    k = np.arange(AO_DIRS) + .5
    z, turn = np.sqrt(1 - k / AO_DIRS), k * math.pi * (3 - math.sqrt(5))
    flat = np.sqrt(1 - z ** 2)
    out = np.ones(len(P))
    for i in np.where(group >= 0)[0]:
        n = Vector(N[i])
        t = n.orthogonal().normalized()
        b = n.cross(t)
        at = Vector(P[i]) + n * .0006
        hits = sum(tree.ray_cast(at, n * float(c) + (t * math.cos(a) + b * math.sin(a)) * float(f), .16)[0] is not None
                   for c, f, a in zip(z, flat, turn))
        out[i] = 1 - hits / AO_DIRS
    shared = group >= 0
    total, count = np.bincount(group[shared], out[shared]), np.bincount(group[shared])
    out[shared] = (total / np.maximum(count, 1))[group[shared]]
    return out


def build(ob, spec, material):
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (ALBEDO, ALBEDO, ALBEDO, 1)
    s = Surface()
    tyre(s, spec)
    rim(s, spec)
    hub(s, spec)
    P, N, tone, group, F = s.arrays()
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    tone = tone * np.where(group < 0, 1, .30 + .70 * occlusion(P, N, F, group)) / ALBEDO
    me = bpy.data.meshes.new(ob.name + "_lathe")
    me.from_pydata(P.tolist(), [], F.tolist())
    me.materials.append(material)
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    colour = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    colour.data.foreach_set("color", np.column_stack((tone * 1.01, tone, tone * .98, np.ones(len(P)))).astype(np.float32).ravel())
    me.color_attributes.active_color = colour
    me.update()
    me.normals_split_custom_set_from_vertices(N.tolist())
    ob.data = me
    print(f"[moto] {ob.name}: {len(F)} triangles")
