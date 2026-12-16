# Builds the courier moto ("Courier Moto", a generic 125cc step-through scooter with an insulated delivery box, no
# badges) with carkit, straight to the vehicle GLB contract (src/carModel.ts): body + wheel_F/wheel_R at the hubs +
# socket_roof/mirror/rear/horn, plus the donor `rider` (mesh, material and palette texture) carried over from the
# Tripo moto. The game treats a model without wheel_FR as a two-wheeler and leans it.
#
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" --background --python tools/vehicles/build_moto.py -- [--render DIR]
#
# Run from the worktree root; writes public/models/vehicles/moto.glb (--render: studio renders + .blend to DIR).
# Everything is shaped around the rider's fixed pose: seat under the hips, feet on the footboard, fists on the grips.
import bpy, math, os, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit as K  # noqa: E402
from carkit import MD, Frame, pchip, rounded, rrect, circle, side_frame, lerp, smoothstep, FRONT, REAR, TOP  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER_DIR = ARGS[ARGS.index("--render") + 1] if "--render" in ARGS else None
OUT = os.path.join(REPO, "public", "models", "vehicles", "moto.glb")
DONOR = os.path.join(REPO, "assets", "raw", "vehicles", "tripo", "moto", "moto_v1.glb")
if not os.path.exists(DONOR):  # worktrees don't carry the raw assets
    DONOR = "C:/PROJECTS/maps-from-hell/assets/raw/vehicles/tripo/moto/moto_v1.glb"

# ---------------------------------------------------------------- key dimensions (game metres)
WHEEL_R = 0.242
WF, WR = 0.733, -0.617  # hub z
RAKE = math.radians(24)
FORK_X = 0.074
GRIP_Y, GRIP_Z = 1.037, 0.300  # grip axis, through the rider's fists

BLACK = 0x1e1e21
DARK = 0x111113
INNER = 0x2a2b2f  # inner leg shield plastic
MATC = 0x2c2d31  # floor mat
SEAT = 0x2b2c30
TRIM = 0x18181b
CHROME = 0xc9cdd3
ALU = 0x8f949b
ENGINE = 0x323438
RUBBER = 0x19191b
GLASS = 0x56606a

# ---------------------------------------------------------------- generic helpers
def bez3(pts, r, narc=4):
    # Open 3D polyline with each inner corner replaced by a quadratic fillet of about radius r.
    P = [Vector(p) for p in pts]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        u, v = (b - a).normalized(), (c - b).normalized()
        turn = math.acos(max(-1.0, min(1.0, u.dot(v))))
        t = min(r * math.tan(turn / 2), 0.45 * (b - a).length, 0.45 * (c - b).length)
        p0, p2 = b - u * t, b + v * t
        out.append(p0)
        for j in range(1, narc + 1):
            s = j / (narc + 1)
            out.append(p0 * (1 - s) ** 2 + b * 2 * s * (1 - s) + p2 * s * s)
        out.append(p2)
    out.append(P[-1])
    return out


def pipe(pts, r, n=8, mat="baked", col=BLACK, caps=True):
    # Round tube along a 3D polyline (parallel-transported frames); r may be a function of the point index.
    P = [Vector(p) for p in pts]
    T = [(P[min(len(P) - 1, i + 1)] - P[max(0, i - 1)]).normalized() for i in range(len(P))]
    N = T[0].orthogonal().normalized()
    rings = []
    for i, p in enumerate(P):
        N = (N - T[i] * N.dot(T[i])).normalized()
        B = T[i].cross(N)
        rr = r(i) if callable(r) else r
        rings.append([p + (N * math.cos(2 * math.pi * k / n) + B * math.sin(2 * math.pi * k / n)) * rr for k in range(n)])
    return K.loft(rings, caps, caps, mat=mat, col=col, cap_steps=1)


def mirror_half(h):
    return h + [(-x, y) for x, y in reversed(h[1:-1])]


def recolor(o, fn):
    # fn(centre, normal) -> (material, colour) or None, applied per face of a finished object.
    me = o.data
    att = me.attributes["fcol"]
    for p in me.polygons:
        r = fn(o.matrix_world @ p.center, (o.matrix_world.to_3x3() @ p.normal).normalized())
        if r:
            p.material_index = K.MI[r[0]]
            att.data[p.index].value = r[1]


def orient(p, n):
    # Matrix taking local +x to n (local y stays up-ish), placed at p.
    x = Vector(n).normalized()
    up = Vector((0, 1, 0)) if abs(x.y) < 0.95 else Vector((0, 0, 1))
    z = x.cross(up).normalized()
    y = z.cross(x).normalized()
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = p
    return m


# ---------------------------------------------------------------- floor (footboard + side skirts), loft along z
W_F = pchip([(0.30, 0.248), (0.0, 0.25), (-0.05, 0.247), (-0.09, 0.236), (-0.115, 0.215), (-0.13, 0.19), (-0.135, 0.17)])
FLOOR_Y0, FLOOR_Y1 = 0.165, 0.336


def build_floor():
    zs = [0.30, 0.22, 0.14, 0.06, 0.0, -0.05, -0.085, -0.105, -0.12, -0.13, -0.135]
    rings = []
    for z in zs:
        w = W_F(z)
        # Thin painted board over a deeply recessed dark undertray.
        h = rounded([(0, FLOOR_Y0), (w - 0.1, FLOOR_Y0), (w - 0.085, 0.262), (w - 0.012, 0.27), (w, 0.29),
                     (w - 0.004, FLOOR_Y1), (0, FLOOR_Y1)], [0, 0.02, 0.006, 0.006, 0.012, 0.016, 0], [2, 1, 1, 1, 2, 3],
                    [0, 1, 1, 1, 2, 2, 0])
        rings.append([(x, y, z) for x, y in mirror_half(h)])
    o = K.obj(K.loft(rings, bow0=0.0, bow1=0.02, cap_steps=3), "floor", sharp=40)
    # Black under-tray, a slim painted band, and a dark trim along the top edge of the footboard.
    recolor(o, lambda c, n: ("baked", BLACK) if c.y < 0.268 else ("baked", TRIM) if c.y > 0.318 and abs(c.x) > 0.2 else None)
    return o


# ---------------------------------------------------------------- rear body (seat column, side covers, tail), loft along z
Z_TAIL = -0.848
YT_R = pchip([(0.075, 0.655), (0.0, 0.675), (-0.2, 0.695), (-0.45, 0.712), (-0.56, 0.72), (-0.66, 0.726),
              (-0.74, 0.726), (-0.79, 0.72), (-0.82, 0.71), (-0.838, 0.698), (Z_TAIL, 0.69)])
YB_R = pchip([(0.075, 0.30), (-0.06, 0.30), (-0.11, 0.315), (-0.16, 0.345), (-0.22, 0.385), (-0.3, 0.43),
              (-0.4, 0.475), (-0.5, 0.508), (-0.6, 0.54), (-0.7, 0.575), (-0.78, 0.612), (-0.82, 0.635), (Z_TAIL, 0.655)])
W_R = pchip([(0.075, 0.02), (0.072, 0.048), (0.066, 0.07), (0.056, 0.088), (0.042, 0.102), (0.022, 0.112),
             (0.0, 0.118), (-0.04, 0.128), (-0.10, 0.148), (-0.18, 0.172), (-0.28, 0.188), (-0.40, 0.195),
             (-0.50, 0.192), (-0.58, 0.18), (-0.66, 0.158), (-0.73, 0.128), (-0.78, 0.102), (-0.815, 0.08),
             (-0.835, 0.062), (-0.845, 0.04), (Z_TAIL, 0.02)])
Z_RB = [0.075, 0.074, 0.071, 0.066, 0.059, 0.049, 0.035, 0.012, -0.03, -0.09, -0.15, -0.22, -0.31,
        -0.43, -0.56, -0.66, -0.74, -0.79, -0.822, -0.834, -0.842, -0.846, Z_TAIL]


def rb_half(z):
    # Side panel section; where it stands on the footboard its foot flares out into a concave fillet.
    yb, yt, w = YB_R(z), YT_R(z), W_R(z)
    on = 1 - smoothstep(-0.03, -0.1, z)
    f = 0.003 + 0.04 * on
    ya = lerp(yb + 0.006, FLOOR_Y1 - 0.004, on)
    wl = 0.9 * w
    h = yt - ya
    pts = [(0, yb), (wl + 2 * f, yb), (wl + 2 * f, ya), (wl, ya), (w, ya + 0.5 * h), (0.86 * w, yt), (0, yt + 0.01)]
    return rounded(pts, [0, 0.006, 0.006, 1.2 * f, 0.6, min(0.07, 0.3 * h), 0], [2, 1, 1, 2, 3, 3], [0, 1, 1, 2, 3, 3, 0])


def build_rear_body():
    rings = [[(x, y, z) for x, y in mirror_half(rb_half(z))] for z in Z_RB]
    md = K.loft(rings, bow0=0.02, bow1=0.008, cap_steps=3)
    # Side-view fillet: the foot of the seat column's nose runs forward onto the footboard.
    for v in md.v:
        if v.y < 0.52:
            v.z += 0.075 * (1 - smoothstep(FLOOR_Y1, 0.52, v.y)) ** 2 * smoothstep(-0.03, 0.075, v.z)
    o = K.obj(md, "rear_body", sharp=40)
    recolor(o, lambda c, n: ("baked", BLACK) if n.y < -0.75 and c.z < -0.1 else None)
    return o


# ---------------------------------------------------------------- apron (front shield + leg shield), loft along y
ZB = pchip([(0.18, 0.245), (0.34, 0.262), (0.5, 0.272), (0.65, 0.29), (0.8, 0.322), (0.9, 0.355), (0.95, 0.37),
            (0.98, 0.378), (1.01, 0.385)])
ZF = pchip([(0.18, 0.44), (0.3, 0.45), (0.4, 0.47), (0.48, 0.51), (0.55, 0.56), (0.6, 0.583), (0.66, 0.593),
            (0.72, 0.584), (0.8, 0.555), (0.88, 0.515), (0.94, 0.48), (0.98, 0.458), (1.01, 0.447)])
WB = pchip([(0.18, 0.248), (0.3, 0.245), (0.4, 0.235), (0.5, 0.21), (0.6, 0.188), (0.7, 0.175), (0.78, 0.168),
            (0.85, 0.155), (0.9, 0.138), (0.94, 0.12), (0.97, 0.105), (0.99, 0.095), (1.01, 0.085)])
P_AP = pchip([(0.18, 2.2), (0.45, 2.1), (0.62, 2.0), (0.75, 1.7), (0.85, 1.55), (1.01, 1.7)])
Y_AP = [0.18, 0.24, 0.32, 0.40, 0.47, 0.53, 0.59, 0.65, 0.71, 0.77, 0.82, 0.86, 0.89, 0.92, 0.945,
        0.965, 0.985, 1.01]


def apron_half(y):
    zb, zf, wb, p = ZB(y), ZF(y), WB(y), P_AP(y)
    rc = 0.035
    pts = [((wb - rc) * i / 3, zb) for i in range(3)]
    pts += [(wb - rc + rc * math.cos(a), zb + rc + rc * math.sin(a)) for a in (-math.pi / 2 + math.pi / 2 * k / 3 for k in range(4))]
    for k in range(1, 13):
        t = math.pi / 2 * (1 - (1 - k / 12) ** 1.4)  # denser toward the centre crease
        x = wb * max(0.0, math.cos(t)) ** (2 / p)
        z = zb + rc + (zf - zb - rc) * math.sin(t) ** (2 / p)
        pts.append((x, z + 0.007 * max(0.0, 1 - x / 0.05) ** 2))
    pts[-1] = (0.0, zf + 0.007)
    return pts


def build_apron():
    rings = [[(x, y, z) for x, z in mirror_half(apron_half(y))] for y in Y_AP]
    o = K.obj(K.loft(rings, bow0=0.0, bow1=0.004, cap_steps=3), "apron", sharp=40)
    # The rider-facing leg shield is dark plastic, its edge reads as the trim line along the apron side.
    recolor(o, lambda c, n: ("baked", INNER) if n.z < -0.55 else None)
    return o


# ---------------------------------------------------------------- handlebar cover, loft along x
HB_X = 0.2


def hb_ring(x, k=1.0):
    # Low, flat cowl: a superellipse section, nose down, that slims and settles onto the grip axis toward the ends.
    e = smoothstep(0.06, HB_X, abs(x))
    a, b = lerp(0.125, 0.032, e) * k, lerp(0.036, 0.026, e) * k
    cz, cy, tl = lerp(0.415, 0.305, e), lerp(1.035, GRIP_Y, e), math.radians(-8) * (1 - e)
    ring = []
    for i in range(24):
        t = 2 * math.pi * i / 24
        c, sn = math.cos(t), math.sin(t)
        z = a * math.copysign(abs(c) ** (2 / 2.6), c)
        y = b * math.copysign(abs(sn) ** (2 / 2.6), sn)
        ring.append((x, cy + z * math.sin(tl) + y * math.cos(tl), cz + z * math.cos(tl) - y * math.sin(tl)))
    return ring


def build_cover():
    st = [(-0.214, 0.5), (-0.21, 0.8), (-0.2, 0.95), (-0.185, 1.0), (-0.16, 1.0), (-0.13, 1.0), (-0.09, 1.0),
          (-0.045, 1.0), (0.0, 1.0)]
    st += [(-x, k) for x, k in reversed(st[:-1])]
    return K.obj(K.loft([hb_ring(x, k) for x, k in st], bow0=0.004, bow1=0.004, cap_steps=2), "cover", sharp=40)


def build_headset():
    # Dark instrument top sitting on the rear half of the cowl; its sloped back carries the speedo.
    prof = [(0.284, 1.036), (0.342, 1.098), (0.43, 1.084), (0.47, 1.056), (0.44, 1.04)]
    sec = rounded(prof, [0.01, 0.02, 0.035, 0.015, 0.01], 1, 2, closed=True)
    rings = []
    for x, k in ((-0.108, 0.55), (-0.104, 0.85), (-0.095, 1.0), (0.0, 1.0), (0.095, 1.0), (0.104, 0.85), (0.108, 0.55)):
        cz, cy = 0.375, 1.06
        rings.append([(x, cy + (y - cy) * k, cz + (z - cz) * k) for z, y in sec])
    return K.obj(K.loft(rings, bow0=0.004, bow1=0.004, cap_steps=1, mat="baked", col=0x232427), "headset", sharp=40)


# ---------------------------------------------------------------- seat
SEAT_TOP = pchip([(0.045, 0.668), (0.03, 0.70), (0.01, 0.735), (-0.02, 0.762), (-0.06, 0.776), (-0.12, 0.785),
                  (-0.2, 0.79), (-0.3, 0.797), (-0.4, 0.808), (-0.45, 0.812), (-0.475, 0.806), (-0.492, 0.79),
                  (-0.5, 0.77)])
SEAT_W = pchip([(0.045, 0.06), (0.035, 0.09), (0.02, 0.11), (0.0, 0.126), (-0.05, 0.148), (-0.12, 0.17),
                (-0.25, 0.19), (-0.4, 0.196), (-0.46, 0.19), (-0.485, 0.17), (-0.497, 0.13), (-0.5, 0.09)])


def build_fillet():
    # Moulded radius where the dark leg shield meets the floor; its ends show as a curved trim on each side.
    y0 = FLOOR_Y1 - 0.005
    rf = 0.07
    rings = []
    for x in (-0.228, -0.19, 0.19, 0.228):
        zb = ZB(y0 + rf) - 0.002
        sec = [(zb, y0 + rf)] + [(zb - rf + rf * math.cos(t), y0 + rf - rf * math.sin(t)) for t in (math.pi / 2 * k / 7 for k in range(1, 8))]
        sec += [(zb + 0.02, y0 - 0.01)]
        rings.append([(x, y, z) for z, y in sec])
    return K.obj(K.loft(rings, cap_steps=1, mat="baked", col=INNER), "fillet", sharp=40)


def build_seat():
    zs = [0.045, 0.042, 0.035, 0.025, 0.01, -0.02, -0.07, -0.14, -0.22, -0.31, -0.39, -0.43, -0.458,
          -0.476, -0.488, -0.495, -0.499, -0.5]
    rings = []
    for z in zs:
        yt, w = SEAT_TOP(z), SEAT_W(z)
        yb = min(YT_R(z) - 0.02, yt - 0.04)
        h = rounded([(0, yb), (w - 0.012, yb), (w, yb + 0.35 * (yt - yb)), (w * 0.82, yt), (0, yt + 0.004)],
                    [0, 0.01, 0.2, 0.07, 0], [2, 2, 2, 3], [0, 2, 2, 3, 0])
        rings.append([(x, y, z) for x, y in mirror_half(h)])
    o = K.obj(K.loft(rings, bow0=0.006, bow1=0.01, cap_steps=3, mat="baked", col=SEAT), "seat", sharp=40)
    # Piping along the top edge of each side.
    S = K.Surf(o)
    pip = MD()
    for sx in (1, -1):
        pts = [(z, SEAT_TOP(z) - 0.018) for z in (0.0, -0.06, -0.14, -0.24, -0.34, -0.42, -0.465)]
        pip.extend(K.strip(S, side_frame(sx), pts, 0.007, 0.004, col=0x45464b, base=-0.001, step=0.09, taper_ends=0))
    return o, K.obj(pip, "piping", sharp=40)


# ---------------------------------------------------------------- front fender (body-mounted), swept round the hub
def fender_ring(th, s, kx=1.0):
    # Slim inverted-U section (x, r about the hub) a few cm off the tyre; s deepens the side skirts.
    ro, ri = 0.325, 0.31
    xo, xi = 0.1 * kx, 0.09 * kx
    rb = ro - 0.035 - 0.08 * s
    prof = [(xo, rb), (xo + 0.003, ro - 0.02), (xo - 0.025, ro), (-xo + 0.025, ro), (-xo - 0.003, ro - 0.02),
            (-xo, rb), (-xi, rb), (-xi, ri - 0.015), (-xi + 0.022, ri), (xi - 0.022, ri), (xi, ri - 0.015), (xi, rb)]
    sec = rounded(prof, [0.003, 0.02, 0.035, 0.035, 0.02, 0.003, 0.003, 0.015, 0.03, 0.03, 0.015, 0.003],
                  [1, 1, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1], [0, 2, 2, 2, 2, 0, 0, 1, 1, 1, 1, 0], closed=True)
    inner = [abs(x) < (xo + xi) / 2 and r < (ri + ro) / 2 for x, r in sec]
    sec = [(x, r + 0.006 * (1 - (x / xo) ** 2) if r > ri + 0.004 else r) for x, r in sec]
    return [(x, WHEEL_R + r * math.sin(th), WF + r * math.cos(th)) for x, r in sec], inner


def build_fender():
    t0, t1 = math.radians(52), math.radians(132)
    n = 15
    rings = []
    for i in range(n + 1):
        u = (i / n) ** 1.35  # denser at the front, where the skirt deepens
        th = lerp(t0, t1, u)
        s = smoothstep(0.0, 0.42, u) * (1 - smoothstep(0.85, 1.0, u) * 0.3)
        ring, inner = fender_ring(th, s, 0.75 + 0.25 * smoothstep(0.0, 0.3, u))
        rings.append(ring)
    md = K.loft(rings, bow0=0.012, bow1=0.0, cap_steps=2)
    # Unpainted liner on the wheel side, so the skirt edge reads crisp instead of a murky AO gradient.
    m = len(inner)
    for i in range(len(rings) - 1):
        for j in range(m):
            if inner[j] and inner[(j + 1) % m]:
                md.m[i * m + j], md.c[i * m + j] = "baked", 0x26272a
    return K.obj(md, "fender", sharp=40)


def build_hugger():
    # Dark inner mudguard over the rear wheel, seen under the lifted side panels.
    prof = [(0.07, 0.262), (0.07, 0.28), (0.05, 0.29), (-0.05, 0.29), (-0.07, 0.28), (-0.07, 0.262),
            (-0.062, 0.262), (-0.062, 0.276), (0.062, 0.276), (0.062, 0.262)]
    rings = []
    for k in range(13):
        ph = math.radians(lerp(-30, 62, k / 12))
        rings.append([(x, WHEEL_R + r * math.cos(ph), WR - r * math.sin(ph)) for x, r in prof])
    return K.obj(K.loft(rings, cap_steps=1, mat="baked", col=0x1c1c1f), "hugger", sharp=40)


# ---------------------------------------------------------------- box + rack
BOX = dict(x=0.262, y0=0.84, y1=1.25, z0=-0.975, z1=-0.55)


def build_box():
    b = BOX
    md = K.rbox(-b["x"], b["x"], b["y0"], 1.17, b["z0"], b["z1"], r=0.045, seg=4, mat="paint", col=K.PAINT)
    md.extend(K.rbox(-b["x"] - 0.004, b["x"] + 0.004, 1.176, b["y1"], b["z0"] - 0.004, b["z1"] + 0.004, r=0.03, seg=4,
                     mat="paint", col=K.PAINT))
    # Rubber seal between lid and body, following the box's rounded plan.
    ring = rrect(-b["x"] + 0.002, b["x"] - 0.002, b["z0"] + 0.002, b["z1"] - 0.002, 0.043, 3)
    md.extend(K.loft([[(x, y, z) for x, z in ring] for y in (1.163, 1.181)], mat="baked", col=DARK, cap_steps=1))
    # Back face leans in a little toward the top (the sticker socket follows it).
    for v in md.v:
        if v.z < -0.76:
            v.z += 0.022 * (v.y - b["y0"]) / (b["y1"] - b["y0"])
    return K.obj(md, "box", sharp=40)


def box_details(S):
    b = BOX
    back = lambda y: b["z0"] + 0.022 * (y - b["y0"]) / (b["y1"] - b["y0"])
    cuts, adds = [], MD()
    for sx in (1, -1):
        # Lid latches on the front face, hinges on the back above the sticker panel, reflectors below it.
        x = 0.15 * sx
        adds.extend(K.rbox(x - 0.019, x + 0.019, 1.13, 1.205, b["z1"] - 0.004, b["z1"] + 0.012, r=0.006, seg=1, col=BLACK))
        adds.extend(K.rbox(x - 0.012, x + 0.012, 1.168, 1.182, b["z1"] + 0.008, b["z1"] + 0.016, r=0.003, seg=1, col=ALU))
        x = 0.16 * sx
        adds.extend(K.rbox(x - 0.03, x + 0.03, 1.158, 1.19, back(1.17) - 0.01, back(1.17) + 0.004, r=0.006, seg=1, col=BLACK))
        x = 0.205 * sx
        cuts.append(K.pocket(S, REAR, rrect(x - 0.03, x + 0.03, 0.87, 0.9, 0.008), 0.004, ("baked", 0xa3232a), ("baked", 0x5a1a1d), rows=3, cols=4))
        # Recessed carry grip on each side.
        cuts.append(K.pocket(S, side_frame(sx), rrect(-0.84, -0.69, 1.035, 1.075, 0.02), 0.018, ("baked", DARK), ("baked", BLACK), rows=4, cols=5))
    return cuts, adds


def build_rack():
    md = MD()
    for sx in (1, -1):
        rail = bez3([(0.16 * sx, 0.70, -0.44), (0.178 * sx, 0.79, -0.52), (0.178 * sx, 0.81, -0.93)], 0.05)
        md.extend(pipe(rail, 0.013, 8))
        md.extend(pipe([(0.176 * sx, 0.81, -0.66), (0.11 * sx, 0.70, -0.66)], 0.011, 8))
    hoop = bez3([(0.178, 0.80, -0.53), (0.178, 0.97, -0.525), (-0.178, 0.97, -0.525), (-0.178, 0.80, -0.53)], 0.06, 5)
    md.extend(pipe(hoop, 0.0135, 8))
    md.extend(K.rbox(-0.205, 0.205, 0.815, 0.84, -0.95, -0.57, r=0.008, seg=1, col=BLACK))
    return K.obj(md, "rack", sharp=40)


# ---------------------------------------------------------------- fork, engine, exhaust
def fork_point(t, x):
    return Vector((x, WHEEL_R + t * math.cos(RAKE), WF - t * math.sin(RAKE)))


def fork_entry(S):
    # First point up the leg axis that is inside the apron (a +z ray from it hits the front skin from behind).
    t = 0.3
    while t < 0.7:
        h = S.bvh.ray_cast(fork_point(t, FORK_X), Vector((0, 0, 1)), 1.0)
        if h[0] is not None and h[1].z > 0:
            return t
        t += 0.005
    raise RuntimeError("fork never enters the apron")


def build_fork(t_in):
    md = MD()
    for sx in (1, -1):
        x = FORK_X * sx
        md.extend(pipe([fork_point(-0.03, x), fork_point(0.2, x)], 0.0155, 12, col=0x2d2e32))
        md.extend(pipe([fork_point(0.18, x), fork_point(t_in + 0.12, x)], 0.0135, 12, col=0x26272b))
        md.extend(pipe([fork_point(t_in - 0.035, x), fork_point(t_in - 0.02, x), fork_point(t_in + 0.03, x)],
                       lambda i: (0.018, 0.022, 0.022)[i], 12, col=RUBBER))
    md.extend(pipe([(0.1, WHEEL_R, WF), (-0.1, WHEEL_R, WF)], 0.009, 8, col=ALU))
    # Brake caliper on the right leg, straddling the disc.
    c = fork_point(0.06, -0.058) + Vector((0, 0.03, -0.06))
    md.extend(K.rbox(c.x - 0.012, c.x + 0.012, c.y - 0.04, c.y + 0.04, c.z - 0.03, c.z + 0.03, r=0.012, seg=1, col=0x3a3c41))
    return K.obj(md, "fork", sharp=40)


def build_engine():
    md = MD()
    # CVT case on the left: long rounded case from the pivot to the rear hub.
    rings = []
    for z in [-0.20, -0.21, -0.24, -0.30, -0.38, -0.46, -0.54, -0.60, -0.64, -0.665, -0.675]:
        f = (z + 0.20) / -0.475
        yt = lerp(0.395, 0.315, smoothstep(0.0, 0.8, f))
        yb = lerp(0.17, 0.185, f)
        k = math.sqrt(max(0.0, 1 - max(0.0, (f - 0.86) / 0.14) ** 2)) * 0.8 + 0.2 if f > 0.86 else (
            math.sqrt(max(0.0, 1 - max(0.0, (0.08 - f) / 0.08) ** 2)) * 0.7 + 0.3 if f < 0.08 else 1.0)
        cy = (yt + yb) / 2
        sec = rrect(0.072, 0.072 + 0.10 * k, cy - (cy - yb) * k, cy + (yt - cy) * k, 0.03 * k + 0.005, 3)
        rings.append([(x, y, z) for x, y in sec])
    md.extend(K.loft(rings, cap_steps=2, mat="baked", col=ENGINE))
    md.extend(K.rbox(-0.09, 0.09, 0.175, 0.34, -0.43, -0.18, r=0.03, seg=2, col=ENGINE))
    # Right swingarm, header pipe and muffler with a chrome heat shield.
    md.extend(pipe([(-0.10, 0.26, -0.36), (-0.095, WHEEL_R, WR)], 0.022, 8, col=ENGINE))
    hdr = bez3([(-0.03, 0.22, -0.20), (-0.10, 0.20, -0.30), (-0.15, 0.27, -0.42)], 0.08)
    md.extend(pipe(hdr, 0.018, 8, col=0x3a3a3e))
    mrings = []
    for z in [-0.40, -0.41, -0.43, -0.48, -0.56, -0.64, -0.72, -0.78, -0.81, -0.825, -0.83]:
        f = (z + 0.40) / -0.43
        k = math.sqrt(max(0.0, 1 - max(0.0, (0.12 - f) / 0.12) ** 2)) * 0.6 + 0.4 if f < 0.12 else (
            math.sqrt(max(0.0, 1 - max(0.0, (f - 0.9) / 0.1) ** 2)) * 0.5 + 0.5 if f > 0.9 else 1.0)
        ry = lerp(0.065, 0.058, f) * k
        rx = lerp(0.058, 0.052, f) * k
        cy = lerp(0.30, 0.335, f)
        mrings.append([(-0.155 + rx * math.cos(a), cy + ry * math.sin(a), z) for a in (2 * math.pi * i / 12 for i in range(12))])
    md.extend(K.loft(mrings, cap_steps=2, mat="baked", col=0x2a2a2d))
    shield = []
    for k in range(9):
        f = k / 8
        z = lerp(-0.45, -0.75, f)
        span = math.radians(55) * max(0.12, math.sqrt(max(0.0, 1 - abs(2 * f - 1) ** 5)))
        cy = lerp(0.302, 0.33, f)
        arc = [math.radians(15) + span * (2 * j / 8 - 1) for j in range(9)]
        sec = [(-0.155 - 0.074 * math.cos(t), cy + 0.078 * math.sin(t)) for t in arc]
        sec += [(-0.155 - 0.064 * math.cos(t), cy + 0.068 * math.sin(t)) for t in reversed(arc)]
        shield.append([(x, y, z) for x, y in sec])
    md.extend(K.loft(shield, cap_steps=1, mat="baked", col=0x9a9fa6))
    md.extend(pipe([(-0.155, 0.335, -0.82), (-0.16, 0.34, -0.86)], 0.017, 10, col=0x55565b))
    for sx in (1, -1):
        md.extend(pipe([(0.07 * sx, 0.2, -0.24), (0.085 * sx, 0.178, -0.42)], 0.011, 8, col=0x26272b))
        x0, x1 = sorted((0.06 * sx, 0.11 * sx))
        md.extend(K.rbox(x0, x1, 0.164, 0.176, -0.45, -0.405, r=0.004, seg=1, col=0x26272b))
    md.extend(pipe([(0.08, 0.186, -0.36), (-0.08, 0.186, -0.36)], 0.009, 8, col=0x26272b))
    return K.obj(md, "engine", sharp=40)


# ---------------------------------------------------------------- bars, mirrors, windscreen
def build_bars():
    md = MD()
    for sx in (1, -1):
        g = K.lathe([(0.0, 0.18), (0.013, 0.18), (0.013, 0.205), (0.019, 0.21), (0.0175, 0.31), (0.019, 0.315),
                     (0.0145, 0.322), (0.0145, 0.334), (0.0, 0.339)], 10, col=RUBBER, ref=(4, (0, 1)))
        for i, f in enumerate(g.f):
            c = sum((g.v[j] for j in f), Vector()) / len(f)
            if c.x > 0.318:
                g.c[i] = CHROME
        if sx < 0:
            g = K.mirror_x(g)
        md.extend(K.transform(g, Matrix.Translation((0, GRIP_Y, GRIP_Z))))
        # Brake lever in front of the grip.
        lv = bez3([(0.19 * sx, GRIP_Y + 0.01, GRIP_Z + 0.06), (0.24 * sx, GRIP_Y + 0.005, GRIP_Z + 0.085),
                   (0.30 * sx, GRIP_Y - 0.005, GRIP_Z + 0.08)], 0.04)
        md.extend(pipe(lv, lambda i: 0.0065, 6, col=0x2a2b2f))
        # Mirror: stalk up and out, round head with its glass facing back.
        stalk = bez3([(0.13 * sx, 1.055, 0.35), (0.2 * sx, 1.14, 0.345), (0.262 * sx, 1.198, 0.345)], 0.05)
        md.extend(pipe(stalk, 0.007, 6, col=BLACK))
        head = []
        for k, (dz, rr) in enumerate(((0.022, 0.025), (0.018, 0.043), (0.008, 0.052), (-0.006, 0.054), (-0.012, 0.05))):
            head.append([(0.285 * sx + rr * 1.05 * math.cos(a), 1.215 + rr * 0.9 * math.sin(a), 0.36 + dz)
                         for a in (2 * math.pi * i / 14 for i in range(14))])
        md.extend(K.loft(head, cap_steps=1, mat="baked", col=BLACK))
        md.extend(K.disc((0.285 * sx, 1.215, 0.346), (0, 0, -1), 0.046, 14, "baked", 0x5b6670, thick=0.003))
    return K.obj(md, "bars", sharp=45)


def build_screen():
    rings = []
    for v in [0.0, 0.25, 0.5, 0.75, 0.9, 1.0]:
        y = lerp(1.05, 1.245, v)
        z0 = lerp(0.478, 0.395, v) + 0.03 * v * v
        hw = lerp(0.12, 0.18, v) * (1 - 0.18 * smoothstep(0.85, 1.0, v))
        row = []
        for i in range(11):
            u = -1 + 2 * i / 10
            x = hw * u
            z = z0 - 0.055 * u * u
            row.append((x, y, z))
        rings.append(row)
    # Thin closed sheet: front and back skins.
    md = MD()
    R, C = len(rings), len(rings[0])
    front = [Vector(p) for row in rings for p in row]
    back = [p + Vector((0, 0.0, -0.005)) for p in front]
    verts = front + back
    off = R * C
    faces = []
    for r in range(R - 1):
        for c in range(C - 1):
            a = r * C + c
            faces.append((a, a + 1, a + C + 1, a + C))
            faces.append((off + a, off + a + C, off + a + C + 1, off + a + 1))
    loop = [(0, c) for c in range(C)] + [(r, C - 1) for r in range(1, R)] + [(R - 1, c) for c in range(C - 2, -1, -1)] + [(r, 0) for r in range(R - 2, 0, -1)]
    idx = [r * C + c for r, c in loop]
    for i in range(len(idx)):
        a, b = idx[i], idx[(i + 1) % len(idx)]
        faces.append((a, b, off + b, off + a))
    md.add(verts, faces, "glass", GLASS)
    for sx in (1, -1):
        md.extend(K.rbox(0.09 * sx - 0.01, 0.09 * sx + 0.01, 1.045, 1.12, 0.43, 0.455, r=0.006, seg=1, col=BLACK))
    return K.obj(md, "screen", sharp=50)


# ---------------------------------------------------------------- wheels
def build_wheel(front):
    md = MD()
    tyre = [(0.152, -0.048), (0.172, -0.0565), (0.198, -0.0585), (0.22, -0.053), (0.234, -0.04), (0.2408, -0.02),
            (WHEEL_R, 0.0), (0.2408, 0.02), (0.234, 0.04), (0.22, 0.053), (0.198, 0.0585), (0.172, 0.0565),
            (0.152, 0.048)]
    t = K.lathe(tyre, 30, col=0x242426, ref=(5, (0, 1)))
    for i, f in enumerate(t.f):
        c = sum((t.v[j] for j in f), Vector()) / 4
        if math.hypot(c.y, c.z) > 0.236:
            t.c[i] = 0x1a1a1c
    md.extend(t)
    rim = [(0.152, 0.048), (0.159, 0.045), (0.156, 0.034), (0.146, 0.03), (0.146, -0.03), (0.156, -0.034),
           (0.159, -0.045), (0.152, -0.048)]
    rt = K.lathe(rim, 30, col=0x2b2c30, ref=(3, (0, -1)))
    for i, f in enumerate(rt.f):  # machined lip on the outer flange
        c = sum((rt.v[j] for j in f), Vector()) / 4
        if c.x > 0.04 and math.hypot(c.y, c.z) > 0.153:
            rt.c[i] = 0x9da2a8
    md.extend(rt)
    hub = [(0.0, 0.05), (0.02, 0.05), (0.036, 0.04), (0.04, 0.02), (0.04, -0.03), (0.034, -0.046), (0.0, -0.046)]
    md.extend(K.lathe(hub, 12, col=0x2b2c30, ref=(2, (0, 1))))
    md.extend(K.lathe([(0.0, 0.055), (0.012, 0.055), (0.012, 0.048), (0.0, 0.048)], 6, col=ALU, ref=(0, (1, 0))))
    sp = MD()
    # Five split spokes, dished toward the outer face.
    for k in range(10):
        a = 2 * math.pi * (k // 2) / 5 + (0.16 if k % 2 else -0.16)
        b = 2 * math.pi * (k // 2) / 5 + (0.05 if k % 2 else -0.05)
        rings = []
        for s_ in (0.0, 0.5, 1.0):
            r = lerp(0.034, 0.149, s_)
            ang = lerp(b, a, s_)
            hw, hx, xc = lerp(0.009, 0.0065, s_), lerp(0.012, 0.009, s_), lerp(0.014, 0.0, s_)
            cy, cz = r * math.cos(ang), r * math.sin(ang)
            ty, tz = -math.sin(ang), math.cos(ang)
            sec = [(hw, xc), (hw * 0.7, xc + hx), (-hw * 0.7, xc + hx), (-hw, xc), (-hw * 0.7, xc - hx), (hw * 0.7, xc - hx)]
            rings.append([(xx, cy + ty * u, cz + tz * u) for u, xx in sec])
        sp.extend(K.loft(rings, cap_steps=1, mat="baked", col=0x2b2c30))
    if front:
        md.extend(K.lathe([(0.108, -0.054), (0.108, -0.05), (0.072, -0.05), (0.072, -0.054), (0.108, -0.054)], 24,
                          col=0x8e9298, ref=(0, (0, 1))))
        md.extend(K.lathe([(0.072, -0.052), (0.04, -0.049), (0.03, -0.048)], 12, col=0x3b3c40, ref=(0, (-1, 0))))
    else:
        md.extend(K.lathe([(0.0, -0.068), (0.07, -0.068), (0.078, -0.06), (0.078, -0.04), (0.04, -0.035)], 18,
                          col=0x34353a, ref=(1, (0, 1))))
    a, b = K.obj(md, "wl", closed=False, sharp=40), K.obj(sp, "ws", sharp=40)
    md = K.join([a, b], "wheel")
    bpy.data.objects.remove(a)
    bpy.data.objects.remove(b)
    return K.obj(md, "wheel", closed=False, sharp=40)


def diag(dx, dz):
    d = Vector((dx, 0, dz)).normalized()
    return Frame((-d.z, 0, d.x), (0, 1, 0), d)


def u_of(fr, x, z):
    return fr.U.dot(Vector((x, 0, z)))


def plate(center, normal, w=0.17, h=0.12):
    # Plain plate (white, blue strip on the viewer's left), dark holder behind.
    md = MD()
    md.extend(K.rbox(-0.004, 0.004, -h / 2, h / 2, -w / 2, w / 2, r=0.006, seg=2, col=0xe6e6e1))
    md.extend(K.rbox(-0.0045, 0.0045, -h / 2 + 0.004, h / 2 - 0.004, w / 2 - 0.03, w / 2 - 0.004, r=0.002, seg=1, col=0x2b4c9a))
    md.extend(K.rbox(-0.012, -0.004, -h / 2 - 0.008, h / 2 + 0.008, -w / 2 - 0.008, w / 2 + 0.008, r=0.006, seg=1, col=BLACK))
    return K.transform(md, orient(Vector(center), normal))


# ---------------------------------------------------------------- details cut into / added onto the shells
def apron_cuts(S):
    cuts, cuts2, adds = [], [], MD()
    # Headlamp: egg-shaped, wider at the top, in a chrome bezel; drawn in a frame lying on the apron face.
    p0, n0 = FRONT.on(S, 0.0, 0.885)
    U = Vector((1, 0, 0))
    hf = Frame(U, n0.cross(U), -n0, origin=p0 + Vector((1e-4, 0, 0)))  # off the centre seam: rays exactly on it can miss

    def egg(k, n=30):
        return [(0.068 * k * math.cos(t) * (1 + 0.14 * math.sin(t)), 0.086 * k * math.sin(t) - 0.004) for t in (2 * math.pi * i / n for i in range(n))]

    cuts.append(K.pocket(S, hf, egg(1.0), 0.005, ("baked", CHROME), ("paint", K.PAINT), rows=8, cols=8))
    cuts2.append(K.pocket(S, hf, egg(0.85), 0.024, ("lens_front", 0xffffff), ("baked", 0xb9bec5), rows=7, cols=7))
    p, n = hf.on(S, 0.0, 0.004)
    adds.extend(K.disc(p - n * 0.02, n, 0.028, 16, "baked", 0xd9dde2, thick=0.01))
    adds.extend(K.disc(p - n * 0.012, n, 0.012, 12, "lens_front", 0xffffff, thick=0.01))
    # Horn grille under the headlamp.
    cuts.append(K.pocket(S, FRONT, rrect(-0.055, 0.055, 0.605, 0.665, 0.025), 0.01, ("baked", DARK), ("baked", BLACK), rows=4, cols=6))
    for y in (0.622, 0.636, 0.65):
        adds.extend(K.strip(S, FRONT, [(-0.045, y), (0.045, y)], 0.006, 0.006, col=0x2a2b2f, base=-0.008, step=0.05, taper_ends=0))
    return cuts, cuts2, adds


def rear_cuts(S):
    cuts, cuts2, adds = [], [], MD()
    # Tail lamp across the tail tip, amber indicators either side of it.
    tl = rounded([(-0.048, 0.656), (0.048, 0.656), (0.055, 0.705), (-0.055, 0.705)], [0.015, 0.015, 0.02, 0.02], 1, 3, closed=True)
    cuts.append(K.pocket(S, REAR, tl, 0.012, ("lens_rear", 0xffffff), ("baked", BLACK), rows=4, cols=6))
    for sx in (1, -1):
        df = diag(-0.8 * sx, 0.6)
        u0 = u_of(df, 0.085 * sx, -0.805)
        cuts2.append(K.pocket(S, df, rrect(u0 - 0.02, u0 + 0.02, 0.672, 0.698, 0.01), 0.008, ("baked", 0xe39a3a), ("baked", BLACK), rows=3, cols=4))
    return cuts, cuts2, adds


def cover_details(S, H):
    cuts, hcuts, adds = [], [], MD()
    d = Vector((0, -0.72, 0.69)).normalized()
    p, n = Frame((1, 0, 0), d.cross(Vector((1, 0, 0))), d, origin=(1e-4, 1.07, 0.31)).on(H, 0, 0)
    U = Vector((1, 0, 0))
    sf = Frame(U, n.cross(U), -n, origin=p + U * 1e-4)
    hcuts.append(K.pocket(H, sf, rrect(-0.058, 0.058, -0.028, 0.028, 0.024), 0.006, ("baked", 0x111214), ("baked", 0x111214), rows=4, cols=6))
    hcuts.append(K.pocket(H, sf, rrect(-0.047, 0.047, -0.019, 0.019, 0.016), 0.01, ("baked", 0x8d9aa3), ("baked", 0x111214), rows=3, cols=5))
    for sx in (1, -1):
        df = diag(-0.6 * sx, -0.8)
        u0 = u_of(df, 0.175 * sx, 0.37)
        cuts.append(K.pocket(S, df, rrect(u0 - 0.022, u0 + 0.022, 1.027, 1.049, 0.01), 0.008, ("baked", 0xe39a3a), ("baked", BLACK), rows=3, cols=4))
    return cuts, hcuts, adds


def floor_cuts(S):
    cuts, adds = [], MD()
    cuts.append(K.pocket(S, TOP, rrect(-0.222, 0.222, -0.03, 0.30, 0.04), 0.005, ("baked", MATC), ("baked", BLACK), rows=4, cols=4))
    for x in (-0.17, -0.085, 0.0, 0.085, 0.17):
        adds.extend(K.strip(S, TOP, [(x, 0.25), (x, 0.03)], 0.012, 0.005, col=0x3a3b40, base=-0.005, step=0.06))
    return cuts, adds


# ---------------------------------------------------------------- rider, AO, export
def import_rider():
    colls = (bpy.data.meshes, bpy.data.materials, bpy.data.images)
    before = set(bpy.data.objects)
    old = [set(c) for c in colls]
    bpy.ops.import_scene.gltf(filepath=DONOR)
    new = [o for o in bpy.data.objects if o not in before]
    rider = next(o for o in new if o.name == "rider")
    for o in new:
        if o is not rider:
            bpy.data.objects.remove(o)
    for coll, keep in zip(colls, old):
        for d in list(coll):
            if d not in keep and d.users == 0:
                coll.remove(d)
    if rider.parent:
        mw = rider.matrix_world.copy()
        rider.parent = None
        rider.matrix_world = mw
    for c in list(rider.users_collection):
        c.objects.unlink(rider)
    bpy.context.scene.collection.objects.link(rider)
    assert rider.data.materials[0].name == "rider", rider.data.materials[0].name
    return rider


def rider_occluder(rider):
    G = K.GAME_TO_BL.inverted()
    vs = [G @ (rider.matrix_world @ v.co) for v in rider.data.vertices]
    return vs, [list(p.vertices) for p in rider.data.polygons]


def bake_colors(objs, occ, rays=64, dist=0.45, strength=0.6, grad=(0.86, 1.0, 0.2, 1.1)):
    # carkit.bake_colors with an extra occluder (the rider) and scooter-scale AO distance/gradient.
    MN = K.MAT_NAMES
    verts, polys = [], []
    for o in objs:
        me = o.data
        off = len(verts)
        verts += [o.matrix_world @ v.co for v in me.vertices]
        polys += [[off + i for i in p.vertices] for p in me.polygons if MN[p.material_index] != "glass"]
    off = len(verts)
    verts += occ[0]
    polys += [[off + i for i in p] for p in occ[1]]
    g = len(verts)
    verts += [Vector((-20, -0.001, -20)), Vector((20, -0.001, -20)), Vector((20, -0.001, 20)), Vector((-20, -0.001, 20))]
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
        rot = o.matrix_world.to_3x3()
        ao = []
        for v in me.vertices:
            n = (rot @ v.normal).normalized()
            co = o.matrix_world @ v.co
            t = n.orthogonal().normalized()
            b = n.cross(t)
            hit = 0
            for d in dirs:
                w = t * d.x + b * d.y + n * d.z
                if tree.ray_cast(co + n * 0.006, w, dist)[0] is not None:
                    hit += 1
            ao.append(hit / rays)
        nb = [[] for _ in me.vertices]
        for e in me.edges:
            a, b_ = e.vertices
            nb[a].append(b_)
            nb[b_].append(a)
        for _ in range(3):
            ao = [0.5 * ao[i] + 0.5 * (sum(ao[j] for j in nb[i]) / len(nb[i]) if nb[i] else ao[i]) for i in range(len(ao))]
        att = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        for p in me.polygons:
            base = K.srgb(fcol.data[p.index].value)
            paint = MN[p.material_index] == "paint"
            for li, vi in zip(p.loop_indices, p.vertices):
                a = 1 - strength * ao[vi]
                if paint:
                    a *= lerp(grad[0], grad[1], smoothstep(grad[2], grad[3], (o.matrix_world @ me.vertices[vi].co).y))
                att.data[li].color = (base[0] * a, base[1] * a, base[2] * a, 1)
        me.color_attributes.active_color = att
        me.attributes.remove(fcol)


def export(objs, path):
    # carkit.export with texcoords and images kept: the rider samples its palette texture.
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
        export_texcoords=True, export_normals=True, export_vertex_color="ACTIVE", export_image_format="AUTO",
        export_cameras=False, export_lights=False, export_extras=False,
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_color_quantization=8,
    )


def verify(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    r = bpy.data.objects["rider"]
    mat = r.data.materials[0]
    imgs = [n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    ok = mat.name == "rider" and imgs and imgs[0].name == "rider_palette" and imgs[0].size[0] > 0 and r.data.uv_layers
    print(f"[moto] verify rider: material={mat.name} images={[(i.name, tuple(i.size)) for i in imgs]} "
          f"uv={[u.name for u in r.data.uv_layers]} tris={sum(len(p.vertices) - 2 for p in r.data.polygons)} -> {'OK' if ok else 'FAIL'}", flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K.make_materials(GLASS)
    rider = import_rider()
    floor = build_floor()
    rb = build_rear_body()
    apron = build_apron()
    cover = build_cover()
    fender = build_fender()
    box = build_box()
    head = build_headset()
    Sf, Sr, Sa, Sc, Sb, Sh = K.Surf(floor), K.Surf(rb), K.Surf(apron), K.Surf(cover), K.Surf(box), K.Surf(head)
    surfs = [Sf, Sr, Sa, Sc, Sb, Sh, K.Surf(fender)]
    roof_p, _ = TOP.on(Sb, 0.0, -0.768)
    # Sticker panel: the flat back face's own normal (interpolated vertex normals lean toward the edge bevels).
    rear_p, rear_n, _, _ = Sb.bvh.ray_cast(*REAR.ray(0.0, 1.052))
    rear_n = -rear_n if rear_n.z > 0 else rear_n
    horn_p, horn_n = FRONT.on(Sa, 0.0, 0.634)
    mir_p, _ = FRONT.on(Sc, 0.0, 1.0)

    adds = MD()
    ca, ca2, aa = apron_cuts(Sa)
    adds.extend(aa)
    K.cut(apron, ca)
    K.cut(apron, ca2)
    cr, cr2, ar = rear_cuts(Sr)
    adds.extend(ar)
    K.cut(rb, cr)
    K.cut(rb, cr2)
    # Rear wheel tunnel through the side covers' underside.
    tun = MD()
    ring0 = [(0.085, WHEEL_R + 0.285 * math.sin(a), WR + 0.285 * math.cos(a)) for a in (2 * math.pi * i / 40 for i in range(40))]
    tun.extend(K.loft([ring0, [(-0.085, y, z) for _, y, z in ring0]], mat="baked", col=DARK, cap_steps=1))
    K.cut(rb, [tun])
    cb, ab = box_details(Sb)
    adds.extend(ab)
    K.cut(box, cb)
    cc, ch, ac = cover_details(Sc, Sh)
    adds.extend(ac)
    K.cut(cover, cc)
    K.cut(head, ch)
    cf, af = floor_cuts(Sf)
    adds.extend(af)
    K.cut(floor, cf)

    # Plate hugger: a short dark bracket tucked under the tail tip.
    adds.extend(K.rbox(-0.045, 0.045, 0.575, 0.66, -0.85, -0.74, r=0.02, seg=2, col=BLACK))
    adds.extend(pipe(bez3([(0.0, 0.60, 0.06), (0.0, 0.60, 0.115), (0.0, 0.56, 0.12), (0.0, 0.565, 0.10)], 0.015, 3),
                     0.006, 6, col=BLACK))
    tilt = Vector((0, math.sin(math.radians(10)), -math.cos(math.radians(10))))
    adds.extend(plate((0, 0.585, -0.858), tilt))
    adds.extend(K.transform(K.rbox(-0.003, 0.003, -0.01, 0.01, -0.04, 0.04, r=0.004, seg=1, col=0x9c1f24), orient(Vector((0, 0.508, -0.846)), tilt)))
    details = K.obj(adds, "details", sharp=40)
    parts = [floor, rb, apron, cover, head, fender, box, build_fillet(), build_hugger(), *build_seat(), build_rack(), build_fork(fork_entry(Sa)), build_engine(), build_bars(),
             build_screen(), details]
    # Steering stem between the apron top and the handlebar cover.
    stem = K.obj(pipe([(0, 0.99, 0.415), (0, 1.02, 0.41)], 0.035, 12, col=BLACK), "stem")
    parts.append(stem)
    print("[moto] tris per part", {o.name: K.tri_count([o]) for o in parts}, flush=True)
    md = K.join(parts, "body")
    for o in parts:
        bpy.data.objects.remove(o)
    body = K.obj(md, "body", closed=False, sharp=40)
    wheels = []
    for name, z, front in (("wheel_F", WF, True), ("wheel_R", WR, False)):
        w = build_wheel(front)
        w.name = w.data.name = name
        w.location = Vector((0, WHEEL_R, z))
        wheels.append(w)
    for o in [body] + wheels:
        K.shade(o)
    K.keep_normals(body, surfs)
    bake_colors([body] + wheels, rider_occluder(rider))
    socks = [
        K.empty("socket_roof", roof_p + Vector((0, 0.004, 0))),
        K.empty("socket_mirror", mir_p + Vector((0, 0, 0.004))),
        K.empty("socket_rear", rear_p + rear_n * 0.006, math.atan2(rear_n.y, -rear_n.z)),
        K.empty("socket_horn", horn_p + horn_n * 0.01),
    ]
    objs = [body] + wheels + socks
    print(f"[moto] tris body {K.tri_count([body])} wheels {K.tri_count(wheels)} rider {K.tri_count([rider])} "
          f"total {K.tri_count(objs + [rider])}", flush=True)
    for e in socks:
        print("[moto]", e.name, tuple(round(v, 3) for v in e.location), round(e.rotation_euler.x, 3), flush=True)
    K.to_blender(objs)
    export(objs + [rider], OUT)
    print(f"[moto] wrote {OUT} {os.path.getsize(OUT) / 1e6:.3f} MB", flush=True)
    if RENDER_DIR:
        os.makedirs(RENDER_DIR, exist_ok=True)
        tgt = (0, 0.68, -0.03)
        K.studio([("q_front", (-3.3, 1.25, 3.0)), ("side", (-5.6, 0.72, -0.03)), ("q_rear", (-3.1, 1.9, -3.4)),
                  ], RENDER_DIR, "moto", paint_hex=0xd9452e, lens=70, target=tgt)
        sc = bpy.context.scene
        cam = sc.camera

        def shot(name, eye, target):
            t = K.GAME_TO_BL @ Vector(target)
            cam.location = K.GAME_TO_BL @ Vector(eye)
            cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(RENDER_DIR, name + ".png")
            bpy.ops.render.render(write_still=True)

        cam.data.lens = 120
        shot("moto_chase", (0.0, 3.0, -7.5), (0, 0.75, -0.1))
        cam.data.lens = 70
        shot("moto_detail", (-1.3, 1.2, 1.7), (0, 0.8, 0.35))
        shot("moto_detail_rear", (-1.2, 1.5, -2.0), (0, 0.85, -0.6))
        shot("dbg_left", (3.3, 1.25, 2.6), (0, 0.68, -0.03))
        shot("dbg_fender", (-1.0, 0.75, 1.7), (0, 0.5, 0.72))
        shot("dbg_bars", (-0.3, 1.55, -0.35), (0, 1.03, 0.35))
        shot("dbg_front", (0.0, 0.9, 5.0), (0, 0.68, 0.0))
        shot("dbg_top", (0.0, 5.5, -0.05), (0, 0.6, -0.03))
        shot("dbg_hand", (-1.2, 1.1, 0.3), (-0.25, 1.03, 0.3))
        # Same framing without the rider, to compare the scooter itself with the reference.
        rider.hide_render = True
        for tag, eye in (("q_front", (-3.3, 1.25, 3.0)), ("side", (-5.6, 0.72, -0.03)), ("q_rear", (-3.1, 1.9, -3.4))):
            shot(f"motonr_{tag}", eye, tgt)
        rider.hide_render = False
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "moto_v2.blend"))
    verify(OUT)


main()
