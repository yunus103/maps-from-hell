# Builds the restyled traffic set -> public/models/traffic/{sedan,hatch,taxi,van,dolmus,moto}.glb (<= 6k tris each).
# Run: blender -b --factory-startup --python assets/raw/vehicles/build_traffic.py [-- --render]
# Same kit and look as the player vehicles, cut down for instancing: flush painted windows (agents draw opaque
# glass, so no interiors), low-segment wheels baked into the body (agents don't spin wheels), no atlas.
# Material names are src/palette.ts swatches ('paint' = instance-tinted), so the current agentMesh loader keeps
# working; COLOR_0 carries the baked look (base x AO x gradient x dust) for the integration agent to switch on.
import bpy, bmesh, math, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib, vkit  # noqa: E402
importlib.reload(vkit)
from vkit import *  # noqa: E402,F403

OUT = ROOT + r"\public\models\traffic"
REVIEW = HERE + r"\review"
RENDER = "--render" in sys.argv
VER = "v3"

TUB = 0x24212a
TYRE = 0x2f2e34
TRIM = 0x45444b
GLASS = 0x4d606b
CHROME = 0xc4c8cf
AMBER = 0xf2a13a
LAMP = 0xfff2c4
TAIL = 0xc8323a
PLATE = 0xf1ece2
FRAME = 0x2a2a30
SIL = 0x252d35  # seat / headrest silhouettes seen through the (opaque) glass


# ------------------------------------------------------------------ shared low-LOD parts
def low_wheel(x, y, z, R, W, hub=0xb9b5ad):
    # Tyre + flat hub, outer face only (inner side never shows under the arch). ~200 tris.
    sx = 1 if x > 0 else -1
    h = W / 2
    prof = [(R * 0.62, sx * h * 1.0), (R * 0.9, sx * h * 1.04), (R, sx * h * 0.6), (R, -sx * h * 0.6), (R * 0.9, -sx * h * 1.04)]
    t = lathe(prof, (x, y, z), seg=16, axis="x", mat="metal", col=TYRE, name="tyre", caps=False, sharp=70)
    rim = lathe([(R * 0.62, sx * h), (R * 0.5, sx * h * 0.92), (R * 0.18, sx * h * 1.02), (0.0, sx * h * 1.08)], (x, y, z), seg=12,
                axis="x", mat="concrete", col=hub, name="hub", caps=False)
    recolor_faces(rim, lambda c, n: 0x5a5c62 if math.hypot(c.y - y, c.z - z) < R * 0.24 else None)
    return [t, rim]


def arches(body, xs, zs, yc, R, seg=18):
    cut = bmesh.new()
    for sx in (1, -1):
        for zc in zs:
            x0, x1 = (xs, 1.4) if sx > 0 else (-1.4, -xs)
            tmp = lathe([(R, x0), (R, x1)], (0, yc, zc), seg=seg, axis="x", mat="metal", col=TUB, name="arch")
            cut.from_mesh(tmp.data)
            drop(tmp)
    boolean(body, part_from(cut, "metal", TUB, "arch_cut", sharp=60))


def gh_top_fn(belt, roof, ws0, ws1, rg0, rg1, crown=0.008):
    def f(z):
        if z > ws1:
            t = max(0.0, (ws0 - z) / (ws0 - ws1))
            return belt + (roof - belt) * (t ** 0.92)
        if z < rg1:
            t = max(0.0, (z - rg0) / (rg1 - rg0))
            return belt + (roof - belt) * (t ** 0.9)
        return roof + crown * math.sin(math.pi * (ws1 - z) / (ws1 - rg1))
    return f


def bisect_sel(ob, cuts):
    # bisect() limited by face orientation, so window borders don't slice the whole shell: (co, no, kind),
    # kind "all" | "side" (|n.x| > 0.5) | "ends" (|n.z| > 0.3).
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for co, no, kind in cuts:
        bm.normal_update()
        fs = [f for f in bm.faces if kind == "all" or (kind == "side" and abs(G(f.normal).x) > 0.5) or (kind == "ends" and abs(G(f.normal).z) > 0.3)]
        es = list({e for f in fs for e in f.edges})
        vs = list({v for f in fs for v in f.verts})
        bmesh.ops.bisect_plane(bm, geom=vs + es + fs, plane_co=P(*co), plane_no=P(*no), dist=1e-5)
    bm.to_mesh(ob.data)
    bm.free()


def glaze(gh, belt, roof, w, ws, rg, posts, frame=0.06):
    # Paints the windows onto a greenhouse shell: bisect for straight borders, then glass faces by plane tests.
    # ws / rg: ((y0, z0), (y1, z1)) windscreen / rear-glass base and top; posts: z of the B/C pillars.
    (wy0, wz0), (wy1, wz1) = ws
    (ry0, rz0), (ry1, rz1) = rg
    kw = (wz1 - wz0) / (wy1 - wy0)
    kr = (rz1 - rz0) / (ry1 - ry0)
    zw = lambda y: wz0 + kw * (y - wy0) - frame  # side glass ends this far behind the windscreen line
    zr = lambda y: rz0 + kr * (y - ry0) + frame
    f2 = frame + 0.035  # inner edge of the dark rubber surround
    zw2 = lambda y: wz0 + kw * (y - wy0) - f2
    zr2 = lambda y: rz0 + kr * (y - ry0) + f2
    cuts = [((0, belt + 0.035, 0), (0, 1, 0), "all"), ((0, roof - 0.05, 0), (0, 1, 0), "all"), ((0, belt + 0.065, 0), (0, 1, 0), "all"), ((0, roof - 0.08, 0), (0, 1, 0), "all"),
            ((w - frame, 0, 0), (1, 0, 0), "ends"), ((-(w - frame), 0, 0), (1, 0, 0), "ends"), ((w - f2, 0, 0), (1, 0, 0), "ends"), ((-(w - f2), 0, 0), (1, 0, 0), "ends"),
            ((0, wy0, wz0 - frame), (0, -kw, 1), "side"), ((0, ry0, rz0 + frame), (0, -kr, 1), "side"),
            ((0, wy0, wz0 - f2), (0, -kw, 1), "side"), ((0, ry0, rz0 + f2), (0, -kr, 1), "side")]
    for p in posts:
        cuts += [((0, 0, p + d), (0, 0, 1), "side") for d in (-0.075, -0.045, 0.045, 0.075)]
    bisect_sel(gh, cuts)

    def fn(c, n):
        if c.y < belt + 0.035 or c.y > roof - 0.05 + 1e-4:
            return None
        inner_y = belt + 0.065 < c.y < roof - 0.08
        if abs(n.x) > 0.5:  # side glass between the pillars, inside a rubber surround
            if not (zr(c.y) < c.z < zw(c.y)) or any(abs(c.z - p) < 0.045 for p in posts):
                return None
            if inner_y and zr2(c.y) < c.z < zw2(c.y) and not any(abs(c.z - p) < 0.075 for p in posts):
                return ("glass", GLASS)
            return ("metal", FRAME)
        if abs(c.x) < w - frame and abs(n.z) > 0.3:  # windscreen / rear glass
            return ("glass", GLASS) if (abs(c.x) < w - f2 and inner_y) else ("metal", FRAME)
        return None
    remat_faces(gh, fn)


def ends(zf, zr, hw, lamp_y, lamp_h, tail_y, bumper_y, plate=True, grille=True, round_lamps=False, tail="box", plate_txt="34 MFH 21", grille_style="slats"):
    # Front lamps + grille, tail lamps, indicators, bumpers with insert/caps, plates. Returns parts.
    ps = []
    for sx in (1, -1):
        x0, x1 = sorted((sx * (hw - 0.07), sx * (hw - 0.36)))
        if round_lamps:
            ps.append(lathe([(0.0, 0.0), (0.085, 0.0), (0.085, 0.02), (0.0, 0.03)], (sx * (hw - 0.2), lamp_y + lamp_h / 2, zf - 0.01), seg=10,
                            axis="z", mat="lamp", col=LAMP, name="hl"))
        else:
            ps.append(rbox(x0, x1, lamp_y, lamp_y + lamp_h, zf - 0.03, zf + 0.012, 0.01, 1, mat="lamp", col=LAMP, name="hl"))
        ps.append(rbox(x0 + 0.0, x1, lamp_y - 0.075, lamp_y - 0.02, zf - 0.03, zf + 0.008, 0.008, 1, mat="orange", col=AMBER, name="ind"))
        if tail == "wide":  # long horizontal cluster: red, amber, white segments with a dark bezel
            xo, xi = sx * (hw - 0.04), sx * (hw - 0.50)
            ps.append(rbox(*sorted((xo, xi)), tail_y - 0.01, tail_y + 0.14, zr - 0.006, zr + 0.03, 0.01, 1, mat="metal", col=0x1f1e23, name="tl_bezel"))
            for (a, b_), m, c in (((0.05, 0.24), "red", TAIL), ((0.25, 0.34), "orange", AMBER), ((0.35, 0.49), "white", 0xeae6dc)):
                ps.append(rbox(*sorted((sx * (hw - a), sx * (hw - b_))), tail_y, tail_y + 0.13, zr - 0.012, zr + 0.02, 0.0, mat=m, col=c, name="tl"))
        elif tail == "vertical":  # tall lamps up the rear corners
            xa, xb = sorted((sx * (hw - 0.05), sx * (hw - 0.19)))
            ps.append(rbox(xa, xb, tail_y, tail_y + 0.24, zr - 0.012, zr + 0.03, 0.012, 1, mat="red", col=TAIL, name="tl"))
            ps.append(rbox(xa, xb, tail_y + 0.245, tail_y + 0.3, zr - 0.01, zr + 0.03, 0.006, 1, mat="orange", col=AMBER, name="tl_ind"))
        else:
            ps.append(rbox(x0, x1, tail_y, tail_y + 0.15, zr - 0.012, zr + 0.03, 0.01, 1, mat="red", col=TAIL, name="tl"))
            xa, xb = sorted((sx * (hw - 0.07), sx * (hw - 0.16)))
            ps.append(rbox(xa, xb, tail_y + 0.15, tail_y + 0.2, zr - 0.01, zr + 0.03, 0.006, 1, mat="orange", col=AMBER, name="tl_ind"))
    if grille and grille_style == "vertical":  # minibus: tall chrome-framed grille with vertical bars
        gw = hw - 0.36
        ps.append(rbox(-gw - 0.03, gw + 0.03, lamp_y - 0.06, lamp_y + lamp_h + 0.06, zf - 0.03, zf + 0.01, 0.012, 1, mat="concrete", col=CHROME, name="grille_frame"))
        ps.append(rbox(-gw, gw, lamp_y - 0.035, lamp_y + lamp_h + 0.035, zf - 0.02, zf + 0.016, 0.0, mat="metal", col=0x26252b, name="grille"))
        for i in range(7):
            x = -gw + 0.04 + i * (2 * gw - 0.08) / 6
            ps.append(rbox(x - 0.008, x + 0.008, lamp_y - 0.03, lamp_y + lamp_h + 0.03, zf - 0.01, zf + 0.02, 0.0, mat="concrete", col=0xa9adb4, name="slat"))
        grille = False
    elif grille and grille_style == "badge":  # van: one wide black grille bar with a round badge
        ps.append(rbox(-(hw - 0.06), hw - 0.06, lamp_y + lamp_h + 0.005, lamp_y + lamp_h + 0.035, zf - 0.02, zf + 0.012, 0.008, 1, mat="concrete", col=CHROME, name="grille_frame"))
        ps.append(rbox(-(hw - 0.38), hw - 0.38, lamp_y, lamp_y + lamp_h, zf - 0.03, zf + 0.008, 0.01, 1, mat="metal", col=0x26252b, name="grille"))
        ps.append(lathe([(0.0, 0.0), (0.06, 0.0), (0.06, 0.012), (0.0, 0.016)], (0, lamp_y + lamp_h / 2, zf + 0.008), seg=10, axis="z", mat="concrete", col=CHROME, name="badge"))
        grille = False
    if grille:
        ps.append(rbox(-(hw - 0.38), hw - 0.38, lamp_y, lamp_y + lamp_h, zf - 0.03, zf + 0.008, 0.01, 1, mat="metal", col=0x26252b, name="grille"))
        for i in range(3):
            y = lamp_y + 0.025 + i * lamp_h / 3
            ps.append(rbox(-(hw - 0.40), hw - 0.40, y, y + 0.014, zf - 0.01, zf + 0.014, 0.0, mat="concrete", col=0x9da2aa, name="slat"))
    for zb, sg in ((zf + 0.06, 1), (zr - 0.06, -1)):
        pts = [(x, bumper_y, zb - sg * (0.22 * max(0.0, (abs(x) / hw - 0.8) / 0.2) ** 2)) for x in [-hw + 2 * hw * i / 8 for i in range(9)]]
        pts = [(-hw - 0.01, bumper_y, zb - sg * 0.30)] + pts + [(hw + 0.01, bumper_y, zb - sg * 0.30)]
        if sg < 0:
            pts = pts[::-1]
        n = len(pts)
        sc = lambda t: 0.8 + 0.2 * min(1.0, min(t, 1 - t) * n / 1.5)
        ps.append(sweep(pts, rsect(0.13, 0.17, 0.05, 1), "metal", 0x5e5d66, "bumper", up=(0, 1, 0), scale=sc, sharp=50))
        ins = [(0.069, 0.022), (0.055, 0.022), (0.055, -0.022), (0.069, -0.022)]
        ps.append(sweep(pts[1:-1], ins, "metal", 0x2c2b31, "bumper_insert", up=(0, 1, 0), scale=sc))
        if plate:
            ps.append(rbox(-0.25, 0.25, bumper_y - 0.05, bumper_y + 0.055, zb + sg * 0.065, zb + sg * 0.078, 0.0, mat="white", col=PLATE, name="plate"))
            xa, xb = -0.25, -0.215
            ps.append(rbox(xa, xb, bumper_y - 0.05, bumper_y + 0.055, zb + sg * 0.066, zb + sg * 0.080, 0.0, mat="blue", col=0x2f62a0, name="plate_tr"))
            if sg < 0:
                ps.append(plate_text(plate_txt, 0.02, bumper_y + 0.002, zb - 0.0785, -1))
            else:
                for k in range(3):  # characters read as dark dashes from the front at traffic distance
                    xx = -0.13 + k * 0.13
                    ps.append(rbox(xx - 0.045, xx + 0.045, bumper_y - 0.02, bumper_y + 0.025, zb + 0.077, zb + 0.0785, 0.0, mat="metal", col=0x1d1c22, name="plate_txt"))
    return ps


def mirrors(x, y, z, big=False):
    ps = []
    for sx in (1, -1):
        w, h = (0.1, 0.26) if big else (0.09, 0.07)
        ps.append(rbox(sx * x, sx * (x + w), y, y + h, z - 0.05, z + 0.02, 0.012, 1, mat="metal", col=0x2f2e34, name="mirror"))
    return ps


def shape(target, center, cast, su, sv, col, mat="metal", r=0.03, lift=0.004, uax=(0, 0, 1), circle_n=0, name="shape"):
    # Flat rounded rect / disc lying on `target`'s surface (found by ray cast): silhouettes, stickers.
    p, n = surface_hits(target, [center], cast)[0]
    u = Vector(uax)
    u = (u - n * u.dot(n)).normalized()
    v = n.cross(u)
    if v.y < 0:
        v, u = -v, -u
    if circle_n:
        poly = [(su * math.cos(2 * math.pi * i / circle_n), su * math.sin(2 * math.pi * i / circle_n)) for i in range(circle_n)]
    else:
        poly = fillet([(-su / 2, -sv / 2), (su / 2, -sv / 2), (su / 2, sv / 2), (-su / 2, sv / 2)], r, 2)
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(P(*(p + n * lift + u * a + v * b))) for a, b in poly])
    bm.normal_update()
    if G(f.normal).dot(n) < 0:
        f.normal_flip()
    return part_from(bm, mat, col, name, sharp=0)


def nazar(target, center, cast, r=0.045, uax=(1, 0, 0)):
    return [shape(target, center, cast, rr, 0, c, mat=m, lift=0.004 + k * 0.0012, uax=uax, circle_n=10, name="nazar")
            for k, (rr, c, m) in enumerate(((r, 0x1f4fa8, "blue"), (r * 0.66, 0xf3efe6, "white"), (r * 0.44, 0x7ec8e8, "blue"), (r * 0.2, 0x111014, "metal")))]


def plate_text(txt, x, y, z, facing):
    t = text_mesh(txt, 0.062, (x, y, z), facing, 0x1d1c22, "plate_txt", extrude=0.0)
    remat_faces(t, lambda c, n: ("metal", 0x1d1c22))
    return t


def side_text(target, txt, size, y, z, sx, mat, col, lift=0.006):
    # Flat text on a car flank (reads front-to-back on either side), placed on `target`'s surface.
    p, _ = surface_hits(target, [(sx * 2.0, y, z)], (-sx, 0, 0))[0]
    t = text_mesh(txt, size, (0, 0, 0), 1, col, "livery_txt", extrude=0.0)
    rotate(t, (0, sx * math.pi / 2, 0), (0, 0, 0))
    translate(t, (p.x + sx * lift, y, z))
    remat_faces(t, lambda c, n: (mat, col))
    return t


def side_strip(body, hw, y, z0, z1, col=0x3d3c42, mat="metal", w=0.05):
    ps = []
    for sx in (1, -1):
        pts = [(sx * (hw + 0.4), y, z0 + (z1 - z0) * t / 5) for t in range(6)]
        ps.append(surface_strip(body, pts, (-sx, 0, 0), w, 0.012, col, "rub", mat=mat, r=0))
    return ps


# ------------------------------------------------------------------ saloon family: sedan / taxi / hatch
def saloon(kind):
    taxi = kind == "taxi"
    hatch = kind == "hatch"
    body_mat, body_col = ("yellow", 0xe8b52c) if taxi else ("paint", 0xffffff)
    if hatch:
        KEYS = [(1.95, 0.77, 0.42, 0.84, 0.03, 0.03, 0.0), (1.94, 0.83, 0.36, 0.87, 0.06, 0.05, 0.008), (1.91, 0.86, 0.32, 0.885, 0.08, 0.06, 0.014),
                (1.84, 0.87, 0.30, 0.895, 0.09, 0.065, 0.02), (1.40, 0.875, 0.295, 0.92, 0.095, 0.065, 0.024), (0.75, 0.88, 0.29, 0.95, 0.095, 0.065, 0.02),
                (-1.60, 0.88, 0.29, 0.95, 0.095, 0.065, 0.02), (-1.84, 0.87, 0.30, 0.95, 0.09, 0.06, 0.02), (-1.92, 0.855, 0.33, 0.945, 0.07, 0.05, 0.012),
                (-1.95, 0.81, 0.39, 0.935, 0.04, 0.035, 0.004)]
        ZF, ZR, WZF, WZR, R, BELT, ROOF = 1.95, -1.95, 1.23, -1.22, 0.31, 0.95, 1.43
        GH = dict(ws0=0.75, ws1=0.05, rg0=-1.93, rg1=-1.74, w=0.83)
        st = [1.95, 1.94, 1.91, 1.85, 1.6, 1.3, 0.75, 0.3, -0.3, -0.9, -1.4, -1.6, -1.84, -1.92, -1.95]
    else:
        sxs = 0.96
        KEYS = [(z, w * sxs, yb, yt, rt, rb, cr) for z, w, yb, yt, rt, rb, cr in [
            (2.168, 0.80, 0.42, 0.865, 0.03, 0.03, 0.0), (2.155, 0.87, 0.34, 0.895, 0.07, 0.055, 0.01), (2.09, 0.905, 0.302, 0.913, 0.09, 0.065, 0.02),
            (1.60, 0.912, 0.295, 0.935, 0.095, 0.065, 0.026), (0.950, 0.916, 0.29, 0.962, 0.095, 0.065, 0.026), (0.780, 0.917, 0.29, 0.975, 0.095, 0.065, 0.02),
            (-1.300, 0.917, 0.29, 0.975, 0.095, 0.065, 0.02), (-1.460, 0.914, 0.29, 0.968, 0.095, 0.065, 0.02), (-2.000, 0.906, 0.30, 0.948, 0.09, 0.065, 0.02),
            (-2.12, 0.885, 0.33, 0.92, 0.075, 0.055, 0.012), (-2.168, 0.80, 0.42, 0.868, 0.03, 0.03, 0.0)]]
        ZF, ZR, WZF, WZR, R, BELT, ROOF = 2.168, -2.168, 1.40, -1.40, 0.33, 0.975, 1.46
        GH = dict(ws0=0.90, ws1=0.12, rg0=-1.34, rg1=-0.95, w=0.83) if not taxi else dict(ws0=0.90, ws1=0.12, rg0=-2.10, rg1=-1.97, w=0.83)
        st = [2.168, 2.155, 2.12, 2.06, 1.8, 1.4, 0.95, 0.78, 0.2, -0.4, -1.0, -1.3, -1.46, -1.8, -2.06, -2.12, -2.155, -2.168]
    hw = max(k[1] for k in KEYS)

    def ring(z):
        w, yb, yt, rt, rb, cr = lerp_keys(KEYS, z)
        return rrect_ring(w, yb, yt, rt, rb, crown=cr, n_corner=3, n_top=2, n_side=2, n_bot=1)

    body = part_from(loft(st, ring), body_mat, body_col, "body")
    arches(body, hw - 0.3, (WZF, WZR), R + 0.01, R + 0.07)
    weighted_normals(body)
    recolor_faces(body, lambda c, n: TUB if n.y < -0.6 else None)
    parts = [body]
    # arch flares in the body material (dark plastic on the taxi would hide the yellow; keep body colour)
    for sx in (1, -1):
        for zc in (WZF, WZR):
            parts.append(arch_flare(body, sx, zc, R + 0.01, R + 0.07, w=0.045, h=0.018, col=body_col, mat=body_mat, a0=-10, a1=190, ymin=0.33, step=18))
    # greenhouse
    top = gh_top_fn(BELT, ROOF, GH["ws0"], GH["ws1"], GH["rg0"], GH["rg1"])
    tuck = 0.17

    def gring(z):
        yt = max(top(z), BELT + 0.03)
        return rrect_ring(GH["w"], BELT - 0.02, yt, 0.1, 0.01, crown=0.03, tuck=tuck * (yt - BELT) / (ROOF - BELT), n_corner=2, n_top=2, n_side=2, n_bot=1)

    gst = [GH["ws0"] + 0.01, GH["ws0"] - 0.1, (GH["ws0"] + GH["ws1"]) / 2, GH["ws1"] + 0.06, GH["ws1"] - 0.05,
           (GH["ws1"] + GH["rg1"]) / 2, GH["rg1"] + 0.05, GH["rg1"] - 0.06, (GH["rg1"] + GH["rg0"]) / 2, GH["rg0"] + 0.06, GH["rg0"] - 0.01]
    gh = part_from(loft(gst, gring), body_mat, body_col, "greenhouse")
    weighted_normals(gh)
    posts = [-0.30] if hatch else ([-0.35, -1.45] if taxi else [-0.35])
    rg = ((BELT, GH["rg0"]), (ROOF, GH["rg1"]))
    ws = ((BELT, GH["ws0"]), (ROOF, GH["ws1"]))
    glaze(gh, BELT, ROOF, GH["w"] * 1.0, ws, rg, posts)
    parts.append(gh)
    # trims: belt line, rubbing strip, door seam lines in dark, handles
    for sx in (1, -1):
        parts.append(surface_strip(body, [(sx * 1.3, BELT - 0.025, z) for z in (GH["ws0"] - 0.05, 0.0, GH["rg0"] + 0.05)], (-sx, 0, 0), 0.02, 0.008, 0x8d9097, "belt", mat="concrete", r=0))
        for zz in (GH["ws0"] - 0.08, posts[0]) + (() if hatch else (GH["rg0"] + 0.30,)):
            parts.append(surface_strip(body, [(sx * 1.3, y, zz) for y in (0.36, 0.6, 0.9)], (-sx, 0, 0), 0.012, 0.006, 0x34323b, "seam", mat="metal", r=0))
        for hz in (posts[0] + 0.12, posts[0] - 0.55):
            parts.append(rbox(sx * (hw - 0.01), sx * (hw + 0.012), 0.84, 0.865, hz - 0.06, hz + 0.06, 0.0, mat="concrete", col=CHROME, name="handle"))
    parts += side_strip(body, hw, 0.58, GH["ws0"] + 0.05, max(GH["rg0"] - 0.05, ZR + 0.25))
    parts += ends(ZF, ZR, hw - 0.02, 0.66, 0.16, 0.66 if kind == "sedan" else 0.62, 0.46, tail="wide" if kind == "sedan" else "vertical",
                  plate_txt={"sedan": "34 MFH 21", "hatch": "34 KZ 707", "taxi": "34 T 6061"}[kind])
    # silhouettes through the glass: front + rear headrests on the side windows, two on the rear glass
    yh = BELT + 0.30
    rear_hz = {"sedan": -0.88, "hatch": -1.25, "taxi": -1.15}[kind]
    for sx in (1, -1):
        for hz in (posts[0] + 0.14, rear_hz):
            parts.append(shape(gh, (sx * 2.0, yh, hz), (-sx, 0, 0), 0.2, 0.17, SIL, r=0.05, name="headrest"))
        parts.append(shape(gh, (sx * 2.0, BELT + 0.14, posts[0] + 0.2), (-sx, 0, 0), 0.34, 0.18, SIL, r=0.04, name="seatback"))
    for x in (-0.36, 0.36):
        parts.append(shape(gh, (x, BELT + 0.17, -6.0), (0, 0, 1), 0.22, 0.13, SIL, r=0.05, uax=(1, 0, 0), name="headrest"))
    # stickers: a nazar on the rear glass corner, a bumper sticker
    parts += nazar(gh, (-0.55, BELT + 0.12, -6.0), (0, 0, 1))
    if kind == "sedan":
        # boot lid seam + a rear spoiler lip
        parts.append(surface_strip(body, [(x, 1.5, -1.42) for x in (-0.78, -0.4, 0.0, 0.4, 0.78)], (0, -1, 0), 0.01, 0.006, 0x34323b, "seam", mat="metal", r=0))
        parts.append(rbox(0.42, 0.72, 0.40, 0.45, ZR - 0.142, ZR - 0.13, 0.0, mat="yellow", col=0xf2c230, name="sticker"))
        parts.append(rbox(0.44, 0.70, 0.418, 0.43, ZR - 0.1435, ZR - 0.142, 0.0, mat="metal", col=0x1d1c22, name="sticker"))
    if taxi:  # estate roof rails
        for sx in (1, -1):
            parts.append(rbox(sx * 0.55, sx * 0.62, ROOF - 0.005, ROOF + 0.035, -1.9, 0.0, 0.01, 1, mat="metal", col=0x3a393f, name="rail"))
    if hatch:  # roof spoiler over the hatch, wiper
        parts.append(rbox(-0.62, 0.62, ROOF - 0.04, ROOF + 0.0, GH["rg1"] - 0.14, GH["rg1"] + 0.06, 0.015, 1, mat=body_mat, col=body_col, name="spoiler"))
        parts.append(rbox(0.40, 0.68, 0.40, 0.45, ZR - 0.142, ZR - 0.13, 0.0, mat="white", col=0xf3ede0, name="sticker"))
        parts.append(rbox(0.42, 0.48, 0.405, 0.445, ZR - 0.1435, ZR - 0.142, 0.0, mat="red", col=0xc8323a, name="sticker"))
    parts += mirrors(GH["w"] - 0.02, BELT + 0.04, GH["ws0"] - 0.12)
    for sx in (1, -1):
        for zc in (WZF, WZR):
            parts += low_wheel(sx * (hw - 0.11), R, zc, R, 0.21)
    if taxi:
        # TAKSİ roof light + checker band
        TS = ROOF + 0.005
        parts.append(rbox(-0.28, 0.28, TS - 0.01, TS + 0.03, -0.38, -0.12, 0.01, 1, mat="metal", col=0x2f2e34, name="ts_base"))
        parts.append(rbox(-0.26, 0.26, TS + 0.03, TS + 0.17, -0.36, -0.14, 0.03, 1, mat="lamp", col=0xf7e7a0, name="ts"))
        for zz, f in ((-0.138, 1), (-0.362, -1)):
            parts.append(text_mesh("TAKSİ", 0.085, (0.0, TS + 0.10, zz), f, 0x1d1c22, "taksi", extrude=0.0))
            remat_faces(parts[-1], lambda c, n: ("metal", 0x1d1c22))
        for sx in (1, -1):
            for i in range(10):
                z = 1.0 - i * 0.24
                if abs(abs(z) - 1.40) < 0.42 or z < -1.9:
                    continue
                parts.append(surface_strip(body, [(sx * 1.3, 0.735, z), (sx * 1.3, 0.735, z - 0.12)], (-sx, 0, 0), 0.06, 0.004, 0x1d1c22, "chk", mat="metal", r=0))
    return parts, dict(lamp=(hw - 0.2, 0.74, ZF + 0.012), wheels=[(sx * hw, R, zc) for sx in (1, -1) for zc in (WZF, WZR)])


# ------------------------------------------------------------------ boxy family: panel van / dolmuş minibus
def boxy(kind):
    dol = kind == "dolmus"
    if dol:
        ZF, ZR, HW, BELT, ROOF, WZF, WZR, R = 2.70, -2.70, 0.99, 1.15, 2.22, 1.80, -1.75, 0.36
        WS0, WS1 = 1.95, 1.40
        body_mat, body_col = "yellow", 0xe8b52c
    else:
        ZF, ZR, HW, BELT, ROOF, WZF, WZR, R = 2.15, -2.15, 0.89, 1.0, 1.86, 1.40, -1.38, 0.33
        WS0, WS1 = 1.20, 0.45
        body_mat, body_col = "paint", 0xffffff
    KEYS = [(ZF, HW - 0.1, 0.44, BELT - 0.14, 0.04, 0.04, 0.0), (ZF - 0.03, HW - 0.02, 0.35, BELT - 0.07, 0.09, 0.06, 0.015),
            (ZF - 0.12, HW, 0.33, BELT - 0.04, 0.10, 0.06, 0.02), (WS0, HW, 0.32, BELT, 0.06, 0.06, 0.02), (ZR + 0.06, HW, 0.32, BELT, 0.02, 0.06, 0.0),
            (ZR, HW - 0.03, 0.36, BELT, 0.02, 0.03, 0.0)]

    def ring(z):
        w, yb, yt, rt, rb, cr = lerp_keys(KEYS, z)
        return rrect_ring(w, yb, yt, rt, rb, crown=cr, n_corner=3, n_top=2, n_side=2, n_bot=1)

    st = [ZF, ZF - 0.03, ZF - 0.12, WS0 + 0.2, WS0, WZF + R + 0.1, WZF - R - 0.1, 0.0, WZR + R + 0.1, WZR - R - 0.1, ZR + 0.06, ZR]
    st = sorted(set(round(z, 3) for z in st), reverse=True)
    body = part_from(loft(st, ring), body_mat, body_col, "body")
    arches(body, HW - 0.32, (WZF, WZR), R + 0.01, R + 0.07)
    weighted_normals(body)
    recolor_faces(body, lambda c, n: TUB if n.y < -0.6 else None)
    parts = [body]

    def top(z):
        if z > WS1:
            t = max(0.0, (WS0 - z) / (WS0 - WS1))
            return BELT + (ROOF - 0.06 - BELT) * (t ** 0.85) + 0.06 * max(0.0, (t - 0.8) / 0.2) ** 2
        return ROOF

    def uring(z):
        yt = max(top(z), BELT + 0.04)
        return rrect_ring(HW - 0.005, BELT - 0.03, yt, 0.15, 0.01, crown=0.03, tuck=0.035 * (yt - BELT) / (ROOF - BELT), n_corner=3, n_top=2, n_side=2, n_bot=1)

    ust = [WS0 + 0.01, (WS0 + WS1) / 2 + 0.1, (WS0 + WS1) / 2 - 0.1, WS1 + 0.05, WS1 - 0.08, 0.0 if not dol else 0.4, ZR + 0.5, ZR + 0.04, ZR]
    ust = sorted(set(round(z, 3) for z in ust), reverse=True)
    up = part_from(loft(ust, uring), body_mat, body_col, "upper")
    weighted_normals(up)
    # windows
    if dol:
        posts = [-1.55, -0.6, 0.35]
        win_y = (1.32, 1.98)
        side_z = (ZR + 0.25, WS1 + 0.05)
    else:
        posts = []
        win_y = (BELT + 0.12, 1.66)
        side_z = (WS1 - 0.02, WS1 + 0.6)
    F = 0.035  # rubber surround width
    rw_x, rw_y = (0.1, 0.78), (1.32, 1.74)
    cuts = []
    for k in (0.0, F):
        cuts += [((0, win_y[0] + k, 0), (0, 1, 0), "side"), ((0, win_y[1] - k, 0), (0, 1, 0), "side"), ((0, 0, side_z[0] + k), (0, 0, 1), "side"),
                 ((0, 0, side_z[1] - k), (0, 0, 1), "side"), ((HW - 0.1 - k, 0, 0), (1, 0, 0), "ends"), ((-(HW - 0.1 - k), 0, 0), (1, 0, 0), "ends"),
                 ((0, BELT + 0.06 + k, 0), (0, 1, 0), "ends"), ((0, ROOF - 0.08 - k, 0), (0, 1, 0), "ends")]
        for p in posts:
            cuts += [((0, 0, p - 0.05 - k), (0, 0, 1), "side"), ((0, 0, p + 0.05 + k), (0, 0, 1), "side")]
        if not dol:
            cuts += [((rw_x[0] + k, 0, 0), (1, 0, 0), "ends"), ((-(rw_x[0] + k), 0, 0), (1, 0, 0), "ends"), ((rw_x[1] - k, 0, 0), (1, 0, 0), "ends"),
                     ((-(rw_x[1] - k), 0, 0), (1, 0, 0), "ends"), ((0, rw_y[0] + k, 0), (0, 1, 0), "ends"), ((0, rw_y[1] - k, 0), (0, 1, 0), "ends")]
        else:
            cuts += [((0, 1.32 + k, 0), (0, 1, 0), "ends"), ((0, 1.98 - k, 0), (0, 1, 0), "ends")]
    bisect_sel(up, cuts)

    def win(c, n, k):
        if abs(n.x) > 0.6 and win_y[0] + k < c.y < win_y[1] - k and side_z[0] + k < c.z < side_z[1] - k and not any(abs(c.z - p) < 0.05 + k for p in posts):
            return True
        if n.z > 0.3 and abs(c.x) < HW - 0.1 - k and BELT + 0.06 + k < c.y < ROOF - 0.08 - k:
            return True
        if not dol and n.z < -0.8 and rw_y[0] + k < c.y < rw_y[1] - k and rw_x[0] + k < abs(c.x) < rw_x[1] - k:
            return True
        if dol and n.z < -0.8 and 1.32 + k < c.y < 1.98 - k and abs(c.x) < HW - 0.1 - k:
            return True
        return False

    def wfn(c, n):
        if win(c, n, F):
            return ("glass", GLASS)
        if win(c, n, 0.0):
            return ("metal", FRAME)
        return None
    remat_faces(up, wfn)
    parts.append(up)
    if dol:
        # turquoise band at the belt, roof route board
        bisect(body, [((0, 0.80, 0), (0, 1, 0)), ((0, 0.94, 0), (0, 1, 0))])
        remat_faces(body, lambda c, n: ("blue", 0x1f9e9a) if 0.80 < c.y < 0.94 and n.y > -0.5 else None)
        for sx in (1, -1):
            parts.append(rbox(sx * (HW - 0.004), sx * (HW + 0.012), 1.30, 1.32, ZR + 0.2, WS1, 0.0, mat="metal", col=0x2f2e34, name="sill"))
        RB = ROOF + 0.02
        parts.append(rbox(-0.03, 0.03, ROOF - 0.01, RB + 0.04, 1.06, 1.12, 0.0, mat="metal", col=0x2f2e34, name="board_post"))
        parts.append(rbox(-0.62, 0.62, RB + 0.04, RB + 0.28, 1.04, 1.14, 0.015, 1, mat="lamp", col=0xf7e7a0, name="board"))
        for zz, f, txt, size in ((1.142, 1, "TAKSİM", 0.12), (1.038, -1, "TAKSİM - BEŞİKTAŞ", 0.072)):
            parts.append(text_mesh(txt, size, (0.0, RB + 0.16, zz), f, 0x1d1c22, "route", extrude=0.0))
            remat_faces(parts[-1], lambda c, n: ("metal", 0x1d1c22))
        # sliding door seam (kerb side) + rubbing strip
        parts.append(surface_strip(up, [(-1.4, y, WS1 - 0.15) for y in (BELT + 0.02, 1.6, ROOF - 0.05)], (1, 0, 0), 0.012, 0.006, 0x34323b, "seam", mat="metal", r=0))
        parts.append(surface_strip(body, [(-1.4, y, WS1 - 1.2) for y in (0.38, 0.8, BELT + 0.0)], (1, 0, 0), 0.012, 0.006, 0x34323b, "seam", mat="metal", r=0))
        parts += side_strip(body, HW, 0.56, ZF - 0.2, ZR + 0.1, w=0.06)
        parts += ends(ZF, ZR, HW - 0.02, 0.80, 0.16, 0.74, 0.48, round_lamps=True, tail="vertical", plate_txt="34 D 1923", grille_style="vertical")
        # route card behind the windscreen, red route stripe under the turquoise band
        parts.append(shape(up, (0.45, BELT + 0.16, 6.0), (0, 0, -1), 0.42, 0.14, 0xf3ede0, mat="white", r=0.01, uax=(1, 0, 0), name="route_card"))
        parts.append(shape(up, (0.45, BELT + 0.205, 6.0), (0, 0, -1), 0.42, 0.04, 0xc8323a, mat="red", r=0.0, lift=0.006, uax=(1, 0, 0), name="route_card"))
        for sx in (1, -1):
            parts.append(rbox(sx * (HW - 0.002), sx * (HW + 0.014), 0.755, 0.785, ZR + 0.15, ZF - 0.25, 0.0, mat="red", col=0xc8323a, name="route_stripe"))
        # passengers' heads in the side windows, the driver's in the cab, a nazar on the back window
        for sx in (1, -1):
            for hz in (-2.1, -1.2, -0.25, 0.75) if sx > 0 else (-1.85, -0.95, 0.1, 0.75):
                parts.append(shape(up, (sx * 2.0, 1.62, hz), (-sx, 0, 0), 0.085, 0, SIL, circle_n=10, name="head"))
                parts.append(shape(up, (sx * 2.0, 1.40, hz), (-sx, 0, 0), 0.30, 0.14, SIL, r=0.06, name="shoulders"))
        parts += nazar(up, (0.6, 1.45, -6.0), (0, 0, 1))
        parts += mirrors(HW - 0.02, BELT + 0.08, WS0 - 0.15, big=True)
    else:
        # cargo van: belt crease, sliding door + barn door seams, roof bars, a ladder
        for sx in (1, -1):
            parts.append(surface_strip(up, [(sx * 1.4, y, WS1 - 0.08) for y in (BELT + 0.02, 1.4, ROOF - 0.05)], (-sx, 0, 0), 0.012, 0.006, 0x34323b, "seam", mat="metal", r=0))
            parts.append(rbox(sx * 0.70, sx * 0.78, ROOF - 0.01, ROOF + 0.05, -2.0, 0.2, 0.01, 1, mat="metal", col=0x3a393f, name="roof_bar"))
        parts.append(surface_strip(up, [(-1.4, y, -1.0) for y in (BELT + 0.02, 1.4, ROOF - 0.05)], (1, 0, 0), 0.012, 0.006, 0x34323b, "seam", mat="metal", r=0))
        parts.append(rbox(-0.008, 0.008, 0.40, ROOF - 0.04, ZR - 0.012, ZR + 0.01, 0.0, mat="metal", col=0x34323b, name="door_split"))
        for x in (0.2, 0.55):
            parts.append(rbox(x - 0.02, x + 0.02, ROOF + 0.05, ROOF + 0.1, -2.1, 0.35, 0.0, mat="concrete", col=0xb9bec6, name="ladder"))
        for i in range(5):
            z = 0.25 - i * 0.55
            parts.append(rbox(0.2, 0.55, ROOF + 0.06, ROOF + 0.085, z - 0.015, z + 0.015, 0.0, mat="concrete", col=0xa3a8b0, name="rung"))
        parts += side_strip(body, HW, 0.56, ZF - 0.3, ZR + 0.1, w=0.07)
        parts += ends(ZF, ZR, HW - 0.02, 0.70, 0.18, 0.62, 0.46, tail="vertical", plate_txt="34 HU 345", grille_style="badge")
        for sx in (1, -1):  # trade livery on both flanks: white panel, name, phone
            parts.append(shape(up, (sx * 2.0, 1.43, -1.0), (-sx, 0, 0), 1.3, 0.46, 0xf3ede0, mat="white", r=0.03, name="sign"))
            parts.append(side_text(up, "ÖZ USTA", 0.19, 1.47, -1.0, sx, "blue", 0x23324f, lift=0.008))
            parts.append(side_text(up, "0 212 MFH 12 34", 0.075, 1.29, -1.0, sx, "red", 0xc8323a, lift=0.008))
        for sx in (1, -1):  # driver / passenger headrests in the cab windows
            parts.append(shape(up, (sx * 2.0, BELT + 0.34, WS1 + 0.12), (-sx, 0, 0), 0.2, 0.17, SIL, r=0.05, name="headrest"))
        parts.append(rbox(0.35, 0.70, 0.40, 0.45, ZR - 0.142, ZR - 0.13, 0.0, mat="yellow", col=0xf2c230, name="sticker"))
        parts.append(rbox(0.37, 0.68, 0.418, 0.43, ZR - 0.1435, ZR - 0.142, 0.0, mat="metal", col=0x1d1c22, name="sticker"))
        parts += mirrors(HW - 0.02, BELT + 0.12, WS0 - 0.12, big=True)
    for sx in (1, -1):
        for zc in (WZF, WZR):
            parts += low_wheel(sx * (HW - 0.12), R, zc, R, 0.23)
    return parts, dict(lamp=(HW - 0.2, 0.88 if dol else 0.79, ZF + 0.012), wheels=[(sx * HW, R, zc) for sx in (1, -1) for zc in (WZF, WZR)])


# ------------------------------------------------------------------ traffic moto: courier on a 125 with a tinted box
def moto():
    FZ, RZ, HY, TR = 0.63, -0.63, 0.31, 0.31
    ps = []
    for z in (FZ, RZ):
        ps.append(lathe([(0.23, -0.045), (0.28, -0.055), (TR, -0.03), (TR, 0.03), (0.28, 0.055), (0.23, 0.045)], (0, HY, z), seg=20, axis="x",
                        mat="metal", col=TYRE, name="tyre", caps=False, sharp=70))
        ps.append(lathe([(0.23, 0.035), (0.06, 0.04), (0.0, 0.05)], (0, HY, z), seg=12, axis="x", mat="concrete", col=0x9da2aa, name="hub"))
        ps.append(lathe([(0.23, -0.035), (0.06, -0.04), (0.0, -0.05)], (0, HY, z), seg=12, axis="x", mat="concrete", col=0x9da2aa, name="hub"))
    T = (0.0, 0.98, 0.31)
    for sx in (1, -1):
        ps.append(sweep([(sx * 0.075, HY, FZ), (sx * 0.075, T[1], T[2])], circle(0.026, 6), "concrete", CHROME, "fork"))
    ps.append(lathe([(0.0, -0.08), (0.07, -0.08), (0.09, 0.0), (0.0, 0.02)], (0, 0.89, 0.45), seg=10, axis="z", mat="lamp", col=LAMP, name="hl"))
    ff = [(0.0, HY + 0.36 * math.sin(math.radians(a)), FZ + 0.36 * math.cos(math.radians(a))) for a in range(20, 150, 18)]
    ps.append(sweep(ff, crescent(0.12, 0.008, 0.025, n=5), "red", 0xc8402e, "fender", up=(1, 0, 0)))
    ps.append(sweep([T, (0, 0.80, 0.30), (0, 0.45, 0.15)], circle(0.024, 6), "metal", 0x2b2a30, "downtube"))
    ps.append(sweep([T, (0, 0.92, 0.05), (0, 0.84, -0.62)], circle(0.022, 6), "metal", 0x2b2a30, "backbone"))
    tank = rbox(-0.15, 0.15, 0.76, 1.0, -0.02, 0.38, 0.07, 2, mat="red", col=0xc8402e, name="tank")
    ps.append(tank)
    ps.append(rbox(-0.13, 0.13, 0.84, 0.93, -0.64, 0.02, 0.04, 1, mat="metal", col=0x2a2626, name="seat"))
    ps.append(rbox(-0.12, 0.12, 0.30, 0.58, -0.12, 0.20, 0.03, 1, mat="metal", col=0x6d7078, name="engine"))
    ps.append(lathe([(0.0, 0.0), (0.05, 0.03), (0.05, 0.40), (0.0, 0.43)], (-0.17, 0.34, -0.20), seg=8, axis="z", mat="concrete", col=CHROME, name="muffler"))
    rotate(ps[-1], (0, math.pi, 0), (-0.17, 0.34, -0.20))
    for sx in (1, -1):
        ps.append(sweep([(sx * 0.10, 0.42, -0.06), (sx * 0.11, HY, RZ)], rsect(0.03, 0.05, 0.012, 1), "metal", 0x2b2a30, "swingarm"))
        ps.append(sweep([(sx * 0.12, 0.36, -0.52), (sx * 0.115, 0.82, -0.42)], circle(0.025, 6), "orange", 0xe8643c, "shock"))
    # bars + mirrors
    BY_, BZ_ = 1.06, 0.26
    ps.append(sweep([(-0.36, BY_, BZ_ - 0.06), (0.0, BY_ - 0.02, BZ_), (0.36, BY_, BZ_ - 0.06)], circle(0.014, 6), "metal", 0x222126, "bar"))
    for sx in (1, -1):
        ps.append(sweep([(sx * 0.2, BY_, BZ_), (sx * 0.36, BY_ + 0.32, BZ_ - 0.02)], circle(0.008, 4), "metal", 0x222126, "stalk"))
        ps.append(lathe([(0.0, -0.012), (0.055, -0.012), (0.055, 0.012), (0.0, 0.012)], (sx * 0.37, BY_ + 0.35, BZ_ - 0.02), seg=10, axis="z", mat="metal", col=0x222126, name="mirror"))
    # rear: rack, box (paint = instance tint), light bar below the box
    BX0, BX1, BY0, BY1, BZ0, BZ1 = -0.29, 0.29, 0.94, 1.46, -1.02, -0.47
    ps.append(rbox(-0.17, 0.17, 0.90, 0.935, -1.0, -0.45, 0.0, mat="metal", col=0x2b2a30, name="rack"))
    ps.append(rbox(BX0, BX1, BY0, BY1 - 0.07, BZ0, BZ1, 0.05, 2, mat="paint", col=0xffffff, name="box"))
    ps.append(rbox(BX0 - 0.012, BX1 + 0.012, BY1 - 0.09, BY1, BZ0 - 0.012, BZ1 + 0.012, 0.04, 1, mat="paint", col=0xd8d8d8, name="box_lid"))
    for x0, x1, y0, y1 in ((-0.2, 0.2, BY0 + 0.20, BY0 + 0.36), (-0.24, 0.24, BY0 + 0.03, BY0 + 0.07)):
        ps.append(rbox(x0, x1, y0, y1, BZ0 - 0.008, BZ0 + 0.01, 0.0, mat="white", col=0xf3ede0, name="box_label"))
    for sx in (1, -1):
        ps.append(rbox(sx * (BX1 + 0.002), sx * (BX1 + 0.012), BY0 + 0.15, BY0 + 0.33, -0.9, -0.58, 0.0, mat="white", col=0xf3ede0, name="box_label"))
        ps.append(lathe([(0.0, 0.0), (0.03, 0.0), (0.03, -0.01), (0.0, -0.012)], (sx * 0.23, BY0 + 0.05, BZ0), seg=8, axis="z", mat="red", col=0xd8323f, name="reflector"))
    ps.append(rbox(-0.12, 0.12, 0.77, 0.87, -1.09, -1.06, 0.015, 1, mat="red", col=TAIL, name="tl"))
    for sx in (1, -1):
        ps.append(sweep([(sx * 0.1, 0.82, -1.075), (sx * 0.28, 0.83, -1.075)], circle(0.009, 4), "metal", 0x222126, "ind_stalk"))
        ps.append(lathe([(0.0, 0.0), (0.026, 0.0), (0.0, -0.05)], (sx * 0.29, 0.83, -1.075), seg=8, axis="z", mat="orange", col=AMBER, name="ind"))
    ps.append(rbox(-0.11, 0.11, 0.64, 0.74, -1.07, -1.06, 0.0, mat="white", col=PLATE, name="plate"))
    ps.append(rbox(-0.11, -0.09, 0.64, 0.74, -1.0705, -1.0695, 0.0, mat="blue", col=0x2f62a0, name="plate_tr"))
    t = text_mesh("34 MFH 07", 0.042, (0.01, 0.69, -1.0705), -1, 0x1d1c22, "plate_txt", extrude=0.0)
    remat_faces(t, lambda c, n: ("metal", 0x1d1c22))
    ps.append(t)
    # rider: same shapes as the player courier, lower resolution
    J = [capsule((0.0, 1.07, -0.15), (0.0, 1.30, -0.07), 0.18), ("ellipsoid", (0.0, 1.17, -0.13), 0.2, (1.18, 1.05, 0.92), 2.0),
         ("ellipsoid", (0.0, 1.01, -0.20), 0.16, (1.18, 0.7, 0.85), 2.0), ("ellipsoid", (0.0, 1.30, -0.10), 0.17, (1.25, 0.75, 0.9), 2.0),
         ("ellipsoid", (0.0, 1.395, -0.05), 0.12, (1.2, 0.45, 1.0), 2.0)]
    for sx in (1, -1):
        S, E, W = (sx * 0.19, 1.335, -0.035), (sx * 0.275, 1.18, 0.10), (sx * 0.30, BY_ + 0.03, BZ_ - 0.11)
        J += [("ball", S, 0.085, None, 2.0), capsule(S, E, 0.07), capsule(E, W, 0.058)]
    ps.append(figure("t_gaiter", [("ellipsoid", (0.0, 1.43, 0.0), 0.09, (1.0, 0.8, 1.0), 2.0)], 0x2b3f6b, mat="blue", res=0.04))
    jk = figure("t_jacket", J, 0xe0a23a, mat="orange", res=0.036)
    decimate(jk, 0.4)
    bisect(jk, [((0, 1.16, 0), (0, 1, 0)), ((0, 1.205, 0), (0, 1, 0))])
    remat_faces(jk, lambda c, n: ("white", 0xf3e8d0) if 1.16 < c.y < 1.205 else ("orange", 0xe0a23a))
    ps.append(jk)
    L = []
    for sx in (1, -1):
        H, K, A = (sx * 0.10, 1.0, -0.17), (sx * 0.235, 0.92, 0.17), (sx * 0.20, 0.52, 0.04)
        L += [capsule(H, K, 0.085), capsule(K, A, 0.06), ("ellipsoid", (sx * 0.20, 0.445, 0.10), 0.09, (0.75, 0.6, 1.45), 2.0)]
    lg = figure("t_legs", L, 0x2e3a55, mat="blue", res=0.045)
    decimate(lg, 0.45)
    remat_faces(lg, lambda c, n: ("metal", 0x3a2e28) if c.y < 0.58 else None)
    ps.append(lg)
    hm = figure("t_helmet", [("ellipsoid", (0, 1.555, 0.02), 0.18, (0.92, 1.0, 1.1), 2.0), ("ellipsoid", (0.0, 1.46, 0.10), 0.1, (1.05, 0.7, 0.9), 2.0)],
                0xf1ebe0, mat="white", res=0.03)
    decimate(hm, 0.5)
    bisect(hm, [((0, 1.48, 0), (0, 1, 0)), ((0, 1.60, 0), (0, 1, 0)), ((0.11, 0, 0), (1, 0, 0)), ((-0.11, 0, 0), (1, 0, 0)), ((0.028, 0, 0), (1, 0, 0)), ((-0.028, 0, 0), (1, 0, 0))])
    remat_faces(hm, lambda c, n: ("metal", 0x2b3444) if (n.z > 0.45 and 1.48 < c.y < 1.60 and abs(c.x) < 0.11) else
                (("orange", 0xe8643c) if (abs(c.x) < 0.028 and c.y > 1.55 and n.z < 0.6) else None))
    ps.append(hm)
    for sx in (1, -1):
        ps.append(figure("t_glove", [("ellipsoid", (sx * 0.31, BY_ + 0.02, BZ_ - 0.05), 0.055, (1.0, 0.9, 1.3), 2.0)], 0x2f2a28, mat="metal", res=0.03))
    return ps, dict(lamp=(0.29, 0.83, 0.45), wheels=[(0.0, HY, FZ), (0.0, HY, RZ)])


# ------------------------------------------------------------------ build all
reset()
materials(["paint", "baked", "glass", "metal", "lamp", "red", "white", "yellow", "blue", "orange", "concrete"])
os.makedirs(OUT, exist_ok=True)
BUILDERS = {"sedan": lambda: saloon("sedan"), "hatch": lambda: saloon("hatch"), "taxi": lambda: saloon("taxi"),
            "van": lambda: boxy("van"), "dolmus": lambda: boxy("dolmus"), "moto": moto}
LINEUP = {}
INFO = {}
for i, (name, fn) in enumerate(BUILDERS.items()):
    vkit.TRI_LOG.clear()
    parts, info = fn()
    ob = assemble(name, parts)
    bake_colors([ob], height=2.2 if name in ("van", "dolmus") else 1.6, rays=32, exclude=("glass",),
                dust=(0.5, 0xc8b593, 0.28), splash=[(x, y, z, 0.75) for x, y, z in info["wheels"]], paint_mats=("paint", "yellow"))
    export_glb(f"{OUT}\\{name}.glb", [ob])
    INFO[name] = (tri_count([ob]), info)
    print("TRAFFIC", name, tri_count([ob]), sorted(vkit.TRI_LOG.items(), key=lambda kv: -kv[1])[:8])
    LINEUP[name] = ob
    ob.hide_render = True
print("TRAFFIC_INFO", INFO)

if RENDER:
    # Preview the agent look: every swatch material shows COLOR_0, paint = COLOR_0 x an instance-like tint.
    TINTS = {"sedan": 0xc8463c, "hatch": 0x5a9be8, "van": 0xf0e6d2, "moto": 0x2a9d8f}
    for mname, m in list(MATS.items()):
        if not hasattr(m, "node_tree") or m.node_tree is None:
            continue
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        if mname == "paint":
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1
            nt.links.new(vc.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], b.inputs["Base Color"])
            MATS["_tint"] = mix
        else:
            nt.links.new(vc.outputs["Color"], b.inputs["Base Color"])
        if mname == "glass":
            b.inputs["Alpha"].default_value = 1.0
            b.inputs["Roughness"].default_value = 0.15
    co = stage()
    order = ["moto", "hatch", "sedan", "taxi", "van", "dolmus"]
    # paint is one material: preview each car in turn would need copies; tint per object via duplicated material
    for name in order:
        ob = LINEUP[name]
        ob.hide_render = False
        if name in TINTS:
            pm = MATS["paint"].copy()
            pm.node_tree.nodes[MATS["_tint"].name].inputs[7].default_value = srgb(TINTS[name]) + [1]
            for k, sl in enumerate(ob.material_slots):
                if sl.material == MATS["paint"]:
                    sl.link = "OBJECT"
                    sl.material = pm
    xs = {"moto": -5.2, "hatch": -3.3, "sedan": -1.1, "taxi": 1.1, "van": 3.3, "dolmus": 5.6}
    for name in order:
        LINEUP[name].location = P(xs[name], 0, 0)
    shoot(co, f"{REVIEW}\\traffic_lineup_{VER}.png", (0.0, 4.4, -15.0), (0.2, 0.9, 0.0), 30)
    shoot(co, f"{REVIEW}\\traffic_lineup_rear34_{VER}.png", (9.5, 4.2, -11.5), (0.2, 0.9, 0.0), 28)
    shoot(co, f"{REVIEW}\\traffic_lineup_front34_{VER}.png", (-9.0, 3.4, 11.5), (0.2, 0.9, 0.0), 28)
