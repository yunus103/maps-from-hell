# Builds the minivan ("Enişte Minivan", a generic Doblo-type high-roof MPV) as a clean low-poly model, straight to the
# vehicle GLB contract (src/carModel.ts): no texture, flat per-face colours x baked AO in COLOR_0.
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_minivan.py -- [--render DIR]
#
# Run from the worktree root. Writes public/models/vehicles/minivan.glb; --render also writes studio renders to DIR.
# Geometry is authored in game coordinates (x = left, y = up, z = forward, metres) and converted to Blender Z-up at the
# end; the glTF exporter's +Y-up conversion lands it back in game space.
#
# Body = one loft of cross-section rings along z. Every ring has the same topology, so bands between ring points carry
# the design: windows are glass faces of the loft itself (no boolean holes), wheel arches are stations whose floor
# follows the arch circle, the windscreen is the straight blend between the hood ring and the roof ring.
# Bumpers, lamps, mirrors, seams and handles are small closed parts on top. Contract dims (from the S4 GLB this
# replaces): length 4.30, wheel r 0.35 at x +-0.815, sockets roof / mirror / rear / horn at the same spots.
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "minivan.glb")

# ---------------------------------------------------------------- dimensions (game metres)
HW = 0.915  # body half width
YB = 0.30  # sill bottom
YS, YM = 0.58, 0.66  # rub-strip band
BELT, WIN_TOP, ROOF = 1.04, 1.68, 1.80
Z_NOSE, Z_TAIL = 2.11, -2.11  # body ends; bumpers stick out to +-2.15
Z_WB, Z_WT = 1.38, 0.32  # windscreen base / top
WHEEL_R, WHEEL_W, WHEEL_X = 0.35, 0.20, 0.815
WHEEL_Z = (1.30, -1.40)
ARCH_R = 0.40
# side window layout along z: glass / black pillar intervals (front door window runs from the windscreen)
GLASS = [(-0.10, Z_WB), (-1.12, -0.22), (-1.92, -1.26)]
PILLAR = [(-0.22, -0.10), (-1.26, -1.12)]

PAINT, BLACK, TRIM, DARK, UNDER = 0xffffff, 0x2a2a2d, 0x1f1f22, 0x161618, 0x121214
GLASS_COL = 0x1c2630


def srgb(h):
    c = [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def lerp(a, b, t):
    return a + (b - a) * t


def pw(keys, z):
    # piecewise linear over (z, v) keys sorted by z descending; clamped at the ends
    if z >= keys[0][0]:
        return keys[0][1]
    for (z0, v0), (z1, v1) in zip(keys, keys[1:]):
        if z1 <= z <= z0:
            return lerp(v0, v1, (z0 - z) / (z0 - z1))
    return keys[-1][1]


# ---------------------------------------------------------------- mesh building (one bmesh, face mat + colour)
MAT_NAMES = ["paint", "baked", "glass", "lens_front", "lens_rear", "interior"]
MI = {n: i for i, n in enumerate(MAT_NAMES)}


class Builder:
    def __init__(self):
        self.bm = bmesh.new()
        self.col = self.bm.faces.layers.int.new("fcol")

    def piece(self, verts, faces, paint_fn, closed=True, flip=False):
        vs = [self.bm.verts.new(v) for v in verts]
        fs = []
        for f in faces:
            try:
                fs.append(self.bm.faces.new([vs[i] for i in f]))
            except ValueError:
                pass
        if closed:
            bmesh.ops.recalc_face_normals(self.bm, faces=fs)
        if flip:
            bmesh.ops.reverse_faces(self.bm, faces=fs)
        for f in fs:
            f.normal_update()
            self.set(f, *paint_fn(f.calc_center_median(), f.normal, f))
        return fs

    def set(self, f, mat, col):
        f.material_index = MI[mat]
        f[self.col] = col

    def mirrored(self, verts, faces, paint_fn, closed=True):
        self.piece(verts, faces, paint_fn, closed)
        self.piece([(-x, y, z) for x, y, z in verts], faces, paint_fn, closed)


def flat(mat, col):
    return lambda c, n, f: (mat, col)


def stack(levels, axis="y"):
    # Loft of 2D polygons (same point count) at heights along an axis; capped. levels: [(h, [(a, b), ...])] where
    # (a, b) are the other two axes in order (y: (x, z), z: (x, y), x: (z, y)).
    verts, faces = [], []
    n = len(levels[0][1])
    for h, poly in levels:
        for a, b in poly:
            verts.append({"y": (a, h, b), "z": (a, b, h), "x": (h, b, a)}[axis])
    for i in range(len(levels) - 1):
        for j in range(n):
            k = (j + 1) % n
            faces.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    faces.append(tuple(range(n)))
    faces.append(tuple(range((len(levels) - 1) * n, len(levels) * n)))
    return verts, faces


def inset(poly, d):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for x, y in poly:
        dx, dy = x - cx, y - cy
        L = math.hypot(dx, dy) or 1
        out.append((x - dx / L * d, y - dy / L * d))
    return out


def rect(a0, a1, b0, b1, ch=0.0):
    if ch <= 0:
        return [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
    return [(a0 + ch, b0), (a1 - ch, b0), (a1, b0 + ch), (a1, b1 - ch), (a1 - ch, b1), (a0 + ch, b1), (a0, b1 - ch), (a0, b0 + ch)]


def block(x0, x1, y0, y1, z0, z1, ch=0.0, axis="y"):
    # Box with chamfered edges around `axis` plus a small top/bottom chamfer when ch > 0.
    if axis == "y":
        p, h0, h1 = rect(x0, x1, z0, z1, ch), y0, y1
    elif axis == "z":
        p, h0, h1 = rect(x0, x1, y0, y1, ch), z0, z1
    else:
        p, h0, h1 = rect(z0, z1, y0, y1, ch), x0, x1
    if ch <= 0:
        return stack([(h0, p), (h1, p)], axis)
    e = min(ch, (h1 - h0) / 3)
    return stack([(h0, inset(p, e)), (h0 + e, p), (h1 - e, p), (h1, inset(p, e))], axis)


# ---------------------------------------------------------------- body loft
def arch_floor(z):
    for zc in WHEEL_Z:
        d = abs(z - zc)
        if d < ARCH_R:
            return max(YB, WHEEL_R + math.sqrt(ARCH_R * ARCH_R - d * d))
    return YB


HOOD = [(Z_NOSE, 0.80), (2.02, 0.86), (1.80, 0.935), (1.58, 0.99), (Z_WB, 1.02)]
NOSE_W = [(Z_NOSE, 0.80), (2.085, 0.865), (2.02, 0.90), (1.90, HW)]


def upper_hood(z):
    hy, w = pw(HOOD, z), pw(NOSE_W, z)
    return [(w, hy - 0.10), (w - 0.03, hy - 0.06), (w - 0.07, hy - 0.02), (w - 0.10, hy), (w - 0.25, hy + 0.008), (0, hy + 0.015)]


def upper_cabin():
    return [(HW, BELT), (HW - 0.025, BELT + 0.03), (HW - 0.08, WIN_TOP), (HW - 0.12, ROOF - 0.025), (HW - 0.24, ROOF), (0, ROOF + 0.012)]


def ring(z):
    # Left half, bottom centre -> top centre: 11 points; indices 5.. are the upper (hood / greenhouse) points.
    if z >= Z_WB:
        up = upper_hood(z)
    elif z >= Z_WT:
        t = (Z_WB - z) / (Z_WB - Z_WT)
        # belt points reach the belt line within the first quarter: the side glass gets a level bottom edge
        ts = [min(1.0, t * 4)] * 2 + [t] * 4
        up = [(lerp(a[0], b[0], k), lerp(a[1], b[1], k)) for a, b, k in zip(upper_hood(Z_WB), upper_cabin(), ts)]
    else:
        up = upper_cabin()
    w = pw(NOSE_W, z)
    yb = arch_floor(z)
    ys, ym = (0.50, 0.62) if z > 1.75 else (YS, YM)  # nose: headlights start right above the bumper
    lo = [(0, yb), (w - 0.05, yb), (w, yb + 0.05), (w, ys), (w, ym)]
    pts = lo + up
    for i in range(2, 6):  # arch stations lift the floor above the rub strip: keep the ring ordered
        pts[i] = (pts[i][0], max(pts[i][1], pts[i - 1][1] + 0.012))
    if z <= -2.0:  # rear edge chamfer
        k = (-2.0 - z) / (-2.0 - Z_TAIL)
        pts = [(x * (1 - 0.03 * k), y + (0.03 * k if i < 2 else -0.03 * k if i > 8 else 0)) for i, (x, y) in enumerate(pts)]
    return pts


def stations():
    st = {Z_NOSE, 2.085, 2.02, 1.90, 1.86, 1.76, Z_WB, Z_WB - 0.24, Z_WT, -2.0, -2.07, Z_TAIL, 1.60}
    for a, b in GLASS + PILLAR:
        st |= {a, b}
    for zc in WHEEL_Z:
        st |= {zc + ARCH_R + 0.02, zc - ARCH_R - 0.02}
        for deg in range(-80, 81, 20):
            st.add(round(zc + ARCH_R * math.sin(math.radians(deg)), 4))
    return sorted((z for z in st if Z_TAIL <= z <= Z_NOSE), reverse=True)


def in_iv(z, ivs):
    return any(a <= z <= b for a, b in ivs)


def body_kind(band, zm, y):
    # band i = faces between ring points i and i+1 (left side numbering)
    if band == 0:
        return "baked", UNDER
    if band == 3 and -1.05 <= zm <= 0.88:
        return "baked", BLACK  # door rub strip
    if band == 4 and zm > 1.86:
        return "lens_front", 0xffffff  # headlight wraps the front corner
    if Z_WT <= zm <= Z_WB:
        if band == 6:
            return ("baked", TRIM) if zm > Z_WB - 0.24 else ("glass", GLASS_COL)  # mirror sail
        if band in (8, 9):
            return "glass", GLASS_COL
        return "paint", PAINT
    if zm < Z_WT and band == 6:
        if in_iv(zm, GLASS):
            return "glass", GLASS_COL
        if in_iv(zm, PILLAR):
            return "baked", TRIM
    return "paint", PAINT


def cap_kind(front, c):
    ax, y = abs(c.x), c.y
    if front:
        if y < 0.62:
            return "baked", BLACK
        if ax > 0.48:
            return ("lens_front", 0xffffff) if y < 0.71 else ("paint", PAINT)
        if y < 0.78:
            return "baked", TRIM
        return "paint", PAINT
    if ax < 0.70 and 1.10 < y < WIN_TOP:
        return "glass", GLASS_COL
    return "paint", PAINT


def build_body(B):
    zs = stations()
    rings = []
    for z in zs:
        half = ring(z)
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]  # 20 points, closed
        rings.append([(x, y, z) for x, y in full])
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    bm = B.bm
    vs = [bm.verts.new(v) for v in verts]
    meta = {}
    for i in range(len(rings) - 1):
        for j in range(n):
            k = (j + 1) % n
            f = bm.faces.new([vs[i * n + j], vs[i * n + k], vs[(i + 1) * n + k], vs[(i + 1) * n + j]])
            band = j if j < 10 else n - 1 - j  # right side mirrors the left band numbering
            meta[f] = (band, (zs[i] + zs[i + 1]) / 2)
    front = bm.faces.new(vs[:n])
    back = bm.faces.new(vs[-n:])
    faces = list(meta) + [front, back]
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    for f, (band, zm) in meta.items():
        B.set(f, *body_kind(band, zm, f.calc_center_median().y))
    # Split the end caps on the lamp / grille / window lines, then colour the pieces.
    for cap, z, cuts in ((front, Z_NOSE, [("y", 0.62), ("y", 0.71), ("y", 0.78), ("x", 0.48), ("x", -0.48)]),
                         (back, Z_TAIL, [("y", 1.10), ("y", WIN_TOP), ("x", 0.70), ("x", -0.70)])):
        for ax, v in cuts:
            bm.normal_update()
            geom = [f for f in bm.faces if abs(f.calc_center_median().z - z) < 1e-4 and abs(f.normal.z) > 0.99]
            geom = geom + list({e for f in geom for e in f.edges}) + list({v_ for f in geom for v_ in f.verts})
            co = Vector((v, 0, 0)) if ax == "x" else Vector((0, v, 0))
            no = Vector((1, 0, 0)) if ax == "x" else Vector((0, 1, 0))
            bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=co, plane_no=no)
        bm.normal_update()
        for f in bm.faces:
            c = f.calc_center_median()
            if abs(c.z - z) < 1e-4 and abs(f.normal.z) > 0.99:
                B.set(f, *cap_kind(z > 0, c))


# ---------------------------------------------------------------- parts on top
def build_parts(B):
    # Bumpers: chamfered slabs, plan view clipped at the corners, ending just ahead / behind the arches.
    def bumper(zi, zo, y0, y1, nose_w):
        s = 1 if zo > 0 else -1
        p = [(-0.935, zi), (0.935, zi), (0.935, zo - s * 0.13), (nose_w, zo), (-nose_w, zo), (-0.935, zo - s * 0.13)]
        e = 0.025
        return stack([(y0, inset(p, e)), (y0 + e, p), (y1 - e, p), (y1, inset(p, e))])

    B.piece(*bumper(1.72, 2.15, 0.24, 0.62, 0.80), flat("baked", BLACK))
    B.piece(*bumper(-1.82, -2.15, 0.24, 0.56, 0.84), flat("baked", BLACK))
    B.piece(*block(-0.50, 0.50, 0.30, 0.43, 2.13, 2.162), flat("baked", DARK))  # lower intake
    for sx in (1, -1):  # fog lamp bezels
        x0, x1 = sorted((sx * 0.60, sx * 0.76))
        B.piece(*block(x0, x1, 0.32, 0.42, 2.12, 2.158, ch=0.03, axis="z"), flat("baked", 0x55565c))
    B.piece(*block(-0.26, 0.26, 0.46, 0.575, 2.13, 2.158), flat("baked", 0xdcdcd6))  # front plate
    B.piece(*block(-0.26, -0.225, 0.46, 0.575, 2.13, 2.160), flat("baked", 0x2b4c9a))
    for y in (0.66, 0.715):  # grille slats
        B.piece(*block(-0.45, 0.45, y, y + 0.022, 2.10, 2.122), flat("baked", 0x3a3a40))
    # Rear: plate recess + plate, door split (60/40), handle.
    B.piece(*block(-0.29, 0.29, 0.58, 0.76, -2.122, -2.10), flat("baked", BLACK))
    B.piece(*block(-0.26, 0.26, 0.60, 0.74, -2.128, -2.11), flat("baked", 0xdcdcd6))
    B.piece(*block(0.225, 0.26, 0.60, 0.74, -2.130, -2.11), flat("baked", 0x2b4c9a))  # EU strip: viewer's left
    B.piece(*block(0.145, 0.157, 0.58, 1.66, -2.116, -2.10), flat("baked", TRIM))
    B.piece(*block(0.05, 0.13, 0.98, 1.02, -2.126, -2.10), flat("baked", BLACK))

    # Tail lamps: tall blocks on the rear corners, red above a clear reversing segment; lit faces look back and out.
    def lamp(mat_lit, col_lit):
        return lambda c, n, f: (mat_lit, col_lit) if (n.z < -0.5 or abs(n.x) > 0.5) else ("baked", BLACK)

    for sx in (1, -1):
        x0, x1 = sorted((sx * 0.755, sx * 0.927))
        B.piece(*block(x0, x1, 0.94, 1.42, -2.124, -1.99, ch=0.012), lamp("lens_rear", 0xffffff))
        B.piece(*block(x0, x1, 0.80, 0.94, -2.124, -1.99, ch=0.012), lamp("baked", 0xdedbd2))

    # Side: mirrors, door seams, handles, sliding-door rail.
    mirror = lambda c, n, f: ("baked", BLACK)
    B.mirrored(*block(0.885, 1.075, 1.04, 1.21, 1.13, 1.27, ch=0.02), mirror)
    B.mirrored(*block(0.86, 0.95, 1.05, 1.11, 1.16, 1.24), mirror)
    seam = flat("baked", TRIM)
    for z, y0, y1 in ((0.93, 0.52, 1.03), (-0.16, 0.31, 1.05), (-1.19, 0.31, 1.05)):
        B.mirrored(*block(HW - 0.004, HW + 0.004, y0, y1, z - 0.005, z + 0.005), seam)
    B.mirrored(*block(HW - 0.03, HW + 0.004, 1.05, 1.075, -1.98, -1.20), seam)  # slide rail under the quarter glass
    for z in (0.04, -0.31):
        B.mirrored(*block(HW - 0.005, HW + 0.014, 0.89, 0.925, z - 0.075, z + 0.075, ch=0.006), flat("baked", BLACK))

    # Wipers resting on the cowl.
    for x in (0.05, -0.62):
        B.piece(*block(x, x + 0.56, 1.075, 1.09, Z_WB - 0.075, Z_WB - 0.06), flat("baked", TRIM))

    # Under-floor filler: blocks the view through the arch stations' tunnel, reads as the wheel-well liner.
    B.piece(*block(-0.62, 0.62, 0.20, 0.80, -1.86, 1.76), flat("baked", UNDER))


def build_interior(B):
    # Dark cabin shell seen from inside only, plus seats and dash so the windows don't read as black holes.
    zs = [Z_WB - 0.06, Z_WT, -1.0, -2.04]
    rings = []
    for z in zs:
        h = ring(z)
        floor = 0.80
        up = [(max(0.05, x - 0.05), y - 0.05) for x, y in (h[5], h[7], h[9])]
        half = [(0, floor), (up[0][0], floor)] + up + [(0, h[10][1] - 0.05)]
        full = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x, y, z) for x, y in full])
    n = len(rings[0])
    verts = [v for r in rings for v in r]
    faces = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(zs) - 1) for j in range(n)]
    faces += [tuple(range(n)), tuple(range(len(verts) - n, len(verts)))]
    B.piece(verts, faces, flat("interior", 0xffffff), closed=True, flip=True)
    seat = flat("baked", 0x3a3a42)
    for sx in (1, -1):
        x0, x1 = sorted((sx * 0.20, sx * 0.66))
        B.piece(*block(x0, x1, 0.80, 0.95, -0.02, 0.48, ch=0.03), seat)
        B.piece(*block(x0, x1, 0.93, 1.50, -0.16, -0.02, ch=0.03), seat)
    B.piece(*block(-0.78, 0.78, 0.80, 0.95, -1.15, -0.70, ch=0.03), seat)
    B.piece(*block(-0.78, 0.78, 0.93, 1.45, -1.25, -1.11, ch=0.03), seat)
    B.piece(*block(-0.80, 0.80, 0.85, 1.02, 0.80, 1.12, ch=0.03), flat("baked", 0x26262b))
    B.piece(*block(0.30, 0.56, 0.98, 1.06, 0.66, 0.70), flat("baked", 0x1a1a1d))  # steering wheel (driver = left)


# ---------------------------------------------------------------- wheels
def lathe(B, prof, seg, paint_fn, ref):
    # profile [(radius, x)] around the x axis; ref = (profile segment, expected normal (nx, radial)) fixes the winding
    verts, faces = [], []
    n = len(prof)
    for s in range(seg):
        a = 2 * math.pi * (s + 0.5) / seg
        for r, x in prof:
            verts.append((x, r * math.cos(a), r * math.sin(a)))
    for s in range(seg):
        t = (s + 1) % seg
        for i in range(n - 1):
            faces.append((s * n + i, t * n + i, t * n + i + 1, s * n + i + 1))
    vs = [B.bm.verts.new(v) for v in verts]
    fs = [B.bm.faces.new([vs[i] for i in f]) for f in faces]
    f0 = fs[ref[0]]
    f0.normal_update()
    c = f0.calc_center_median()
    want = Vector((ref[1][0], 0, 0)) + Vector((0, c.y, c.z)).normalized() * ref[1][1]
    if f0.normal.dot(want) < 0:
        bmesh.ops.reverse_faces(B.bm, faces=fs)
    for f in fs:
        f.normal_update()
        B.set(f, *paint_fn(f.calc_center_median(), f.normal, f))
    return fs


def build_wheel(sx):
    B = Builder()
    h = WHEEL_W / 2
    R = WHEEL_R
    tyre = [(0.235, -0.085), (0.30, -h), (0.333, -0.094), (R, -0.068), (R, 0.068), (0.333, 0.094), (0.30, h), (0.235, 0.085)]
    tread = lambda c, n, f: ("baked", 0x232226 if abs(n.x) < 0.45 else 0x2d2c30)
    rim = [(0.235, 0.085), (0.222, 0.068), (0.205, 0.062), (0.13, 0.062), (0.115, 0.074), (0.062, 0.078), (0.0, 0.078)]
    back = [(0.235, -0.085), (0.0, -0.085)]
    lathe(B, tyre, 24, tread, (3, (0, 1)))  # tread faces out
    lathe(B, rim, 24, flat("baked", 0x37383d), (3, (1, 0)))  # dish faces the outside (+x)
    lathe(B, back, 24, flat("baked", DARK), (0, (-1, 0)))
    for k in range(8):  # vent holes in the dish
        a = 2 * math.pi * k / 8
        cy, cz = 0.168 * math.cos(a), 0.168 * math.sin(a)
        ty, tz = -math.sin(a), math.cos(a)
        q = [(0.0625, cy + dy * math.cos(a) + dt * ty, cz + dy * math.sin(a) + dt * tz) for dy, dt in ((-0.018, -0.026), (0.018, -0.026), (0.018, 0.026), (-0.018, 0.026))]
        f = B.bm.faces.new([B.bm.verts.new(v) for v in q])
        f.normal_update()
        if f.normal.x < 0:
            f.normal_flip()
        B.set(f, "baked", 0x111113)
    bmesh.ops.remove_doubles(B.bm, verts=B.bm.verts, dist=1e-5)
    if sx < 0:
        bmesh.ops.scale(B.bm, vec=(-1, 1, 1), verts=B.bm.verts)
        bmesh.ops.reverse_faces(B.bm, faces=B.bm.faces)
    return B


# ---------------------------------------------------------------- to Blender, AO, export
GAME_TO_BL = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def P(x, y, z):
    return GAME_TO_BL @ Vector((x, y, z))


def make_materials():
    mats = []
    for name in MAT_NAMES:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = name != "glass"
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Metallic"].default_value = 0.0
        b.inputs["Roughness"].default_value = {"paint": 0.4, "glass": 0.08}.get(name, 0.6)
        col = {"glass": srgb(GLASS_COL), "lens_front": srgb(0xf2e6c0), "lens_rear": srgb(0xd8323f), "interior": srgb(0x0b0b0d)}.get(name, [1, 1, 1])
        b.inputs["Base Color"].default_value = col + [1]
        if name.startswith("lens"):
            b.inputs["Emission Color"].default_value = col + [1]
            b.inputs["Emission Strength"].default_value = 1.0
        mats.append(m)
    return mats


def to_object(B, name, mats, loc=Vector()):
    bm = B.bm
    bm.transform(Matrix.Translation(-loc))
    bm.transform(GAME_TO_BL)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = False
    ob = bpy.data.objects.new(name, me)
    ob.location = GAME_TO_BL @ loc
    bpy.context.scene.collection.objects.link(ob)
    return ob


def bake_colors(objs, rays=32, dist=0.9, strength=0.6):
    # COLOR_0 per face corner = face colour (sRGB hex -> linear) x AO; paint stays white x AO (tinted in game).
    verts, polys = [], []
    for o in objs:
        me = o.data
        off = len(verts)
        verts += [o.matrix_world @ v.co for v in me.vertices]
        polys += [[off + i for i in p.vertices] for p in me.polygons if me.materials[p.material_index].name != "glass"]
    g = len(verts)
    verts += [Vector((-20, -20, -0.001)), Vector((20, -20, -0.001)), Vector((20, 20, -0.001)), Vector((-20, 20, -0.001))]
    polys.append([g, g + 1, g + 2, g + 3])
    tree = BVHTree.FromPolygons(verts, polys)
    dirs = []
    for i in range(rays):
        zz = (i + 0.5) / rays
        a = i * 2.399963
        rr = math.sqrt(1 - zz * zz)
        dirs.append(Vector((math.cos(a) * rr, math.sin(a) * rr, zz)))
    for o in objs:
        me = o.data
        fcol = me.attributes["fcol"]
        att = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        cache = {}
        for p in me.polygons:
            base = srgb(fcol.data[p.index].value)
            n = (o.matrix_world.to_3x3() @ p.normal).normalized()
            t = n.orthogonal().normalized()
            b = n.cross(t)
            for li, vi in zip(p.loop_indices, p.vertices):
                key = (vi, round(n.x, 2), round(n.y, 2), round(n.z, 2))
                if key not in cache:
                    co = o.matrix_world @ me.vertices[vi].co
                    co = co + (o.matrix_world @ p.center - co) * 0.02  # off the edge, so the face's neighbours don't self-hit
                    hit = 0
                    for d in dirs:
                        w = t * d.x + b * d.y + n * d.z
                        if tree.ray_cast(co + n * 0.004, w, dist)[0] is not None:
                            hit += 1
                    cache[key] = 1 - strength * hit / rays
                a = cache[key]
                att.data[li].color = (base[0] * a, base[1] * a, base[2] * a, 1)
        me.color_attributes.active_color = att
        me.attributes.remove(fcol)


def empty(name, pos, rot_x=0.0):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.15
    e.location = P(*pos)
    e.rotation_euler = (rot_x, 0, 0)
    bpy.context.scene.collection.objects.link(e)
    return e


def export(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
        export_texcoords=False, export_normals=True, export_vertex_color="ACTIVE", export_cameras=False,
        export_lights=False, export_extras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_color_quantization=8,
    )


# ---------------------------------------------------------------- studio renders (review only)
def render_views(objs, out_dir, paint_hex=0xf4f2ec):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1184, 864  # the reference image's size
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.63, 0.65, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = w
    for m in bpy.data.materials:
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        if m.name in ("paint", "baked", "glass"):
            vc = nt.nodes.new("ShaderNodeVertexColor")
            vc.layer_name = "Col"
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs["Factor"].default_value = 1
            mix.inputs[7].default_value = (srgb(paint_hex) if m.name == "paint" else list(b.inputs["Base Color"].default_value)[:3]) + [1]
            nt.links.new(vc.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        if m.name == "glass":
            b.inputs["Alpha"].default_value = 0.6
            m.surface_render_method = "BLENDED"
    ground = bpy.data.objects.new("ground", bpy.data.meshes.new("ground"))
    ground.data.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    gm = bpy.data.materials.new("groundm")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.6, 0.61, 0.63, 1)
    ground.data.materials.append(gm)
    sc.collection.objects.link(ground)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.data.angle = math.radians(8)
    sun.rotation_euler = (math.radians(40), 0, math.radians(200))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = 70
    tgt = P(0, 0.85, 0.1)
    for tag, eye in (("q_front", (6.9, 1.9, 9.5)), ("side", (13.0, 1.0, 0.0)), ("q_rear", (-6.9, 2.4, -9.5))):
        cam.location = P(*eye)
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(out_dir, f"minivan_{tag}.png")
        bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()
    B = Builder()
    build_body(B)
    build_parts(B)
    build_interior(B)
    body = to_object(B, "body", mats)
    wheels = []
    for name, sx, z in (("wheel_FL", 1, WHEEL_Z[0]), ("wheel_FR", -1, WHEEL_Z[0]), ("wheel_RL", 1, WHEEL_Z[1]), ("wheel_RR", -1, WHEEL_Z[1])):
        hub = Vector((sx * WHEEL_X, WHEEL_R, z))
        wb = build_wheel(sx)
        wheels.append(to_object(wb, name, mats, loc=Vector()))
        wheels[-1].location = GAME_TO_BL @ hub
    bake_colors([body] + wheels)
    socks = [
        empty("socket_roof", (0, ROOF + 0.012, -0.88)),
        empty("socket_mirror", (0, 1.70, 0.22)),
        empty("socket_rear", (0, 1.50, Z_TAIL - 0.012)),
        empty("socket_horn", (0, 0.48, 2.0)),
    ]
    objs = [body] + wheels + socks
    tris = sum(len(p.vertices) - 2 for o in objs if o.type == "MESH" for p in o.data.polygons)
    print(f"[minivan] tris {tris}", flush=True)
    export(objs, OUT)
    print(f"[minivan] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "minivan_v2.blend"))
        render_views(objs, RENDER_DIR)


main()
