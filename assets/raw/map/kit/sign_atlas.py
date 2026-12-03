# Draws the sign atlas (icon boards + word boards) as flat vector shapes in a throwaway scene and renders it
# with Workbench (flat, Standard view transform) so the PNG holds the exact sRGB colours below.
import bpy, math, os, random
from kit_lib import ICONS, WORDS, ICON_W, ICON_H, WORD_W, WORD_H, SA, icon_cell, word_cell, srgb2lin, hex3

FONTS = [r"C:\Windows\Fonts\ROCKEB.TTF", r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
WOOD, GOLD = 0x4a2a1a, 0xd9b45a
_mats = {}
_z = [0.0]


def _mat(h):
    if h not in _mats:
        m = bpy.data.materials.new("sa_%06x" % h)
        c = srgb2lin(hex3(h))
        m.diffuse_color = (c[0], c[1], c[2], 1.0)
        _mats[h] = m
    return _mats[h]


class Atlas:
    def __init__(s, path):
        s.path = path
        sc = bpy.data.scenes.new("SignAtlas")
        s.sc = sc
        sc.render.engine = "BLENDER_WORKBENCH"
        sc.render.resolution_x = sc.render.resolution_y = SA
        sc.render.resolution_percentage = 100
        sh = sc.display.shading
        sh.light = "FLAT"
        sh.color_type = "MATERIAL"
        for a in ("show_object_outline", "show_cavity", "show_shadows", "show_specular_highlight", "show_xray"):
            if hasattr(sh, a):
                setattr(sh, a, False)
        sc.display.render_aa = "16"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        w = bpy.data.worlds.new("SignAtlasWorld")
        w.color = tuple(srgb2lin(hex3(WOOD)))
        sc.world = w
        cd = bpy.data.cameras.new("SignAtlasCam")
        cd.type = "ORTHO"
        cd.ortho_scale = SA / 100
        cam = bpy.data.objects.new("SignAtlasCam", cd)
        cam.location = (SA / 200, SA / 200, 50)
        sc.collection.objects.link(cam)
        sc.camera = cam
        s.font = None
        for f in FONTS:
            if os.path.exists(f):
                s.font = bpy.data.fonts.load(f, check_existing=True)
                break
        s.ox = s.oy = 0.0

    # all coordinates in pixels relative to the current cell origin
    def poly(s, pts, h, ang=0.0, c=None):
        if ang and c:
            ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            pts = [(c[0] + (x - c[0]) * ca - (y - c[1]) * sa, c[1] + (x - c[0]) * sa + (y - c[1]) * ca) for x, y in pts]
        _z[0] += 0.002
        me = bpy.data.meshes.new("sa")
        me.from_pydata([((s.ox + x) / 100, (s.oy + y) / 100, _z[0]) for x, y in pts], [], [list(range(len(pts)))])
        me.materials.append(_mat(h))
        ob = bpy.data.objects.new("sa", me)
        s.sc.collection.objects.link(ob)

    def rect(s, x, y, w, h, col, ang=0.0):
        s.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], col, ang, (x + w / 2, y + h / 2))

    def ell(s, cx, cy, rx, ry, col, ang=0.0, seg=36):
        s.poly([(cx + rx * math.cos(2 * math.pi * i / seg), cy + ry * math.sin(2 * math.pi * i / seg)) for i in range(seg)], col, ang, (cx, cy))

    def circ(s, cx, cy, r, col):
        s.ell(cx, cy, r, r, col)

    def ring(s, cx, cy, r0, r1, col, seg=40):
        for i in range(seg):
            a, b = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            s.poly([(cx + r1 * math.cos(a), cy + r1 * math.sin(a)), (cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
                    (cx + r0 * math.cos(b), cy + r0 * math.sin(b)), (cx + r1 * math.cos(b), cy + r1 * math.sin(b))], col)
            _z[0] -= 0.002  # keep the ring on one layer

    def bar(s, x0, y0, x1, y1, w, col):
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        nx, ny = -dy / L * w / 2, dx / L * w / 2
        s.poly([(x0 + nx, y0 + ny), (x0 - nx, y0 - ny), (x1 - nx, y1 - ny), (x1 + nx, y1 + ny)], col)

    def _glyph(s, ch, col):
        cu = bpy.data.curves.new("sat", "FONT")
        cu.body = ch
        if s.font:
            cu.font = s.font
        cu.size = 1.0
        cu.materials.append(_mat(col))
        ob = bpy.data.objects.new("sat", cu)
        s.sc.collection.objects.link(ob)
        s.sc.view_layers[0].update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(s.sc.view_layers[0].depsgraph))
        xs = [v.co.x for v in me.vertices] or [0, 0.3]
        ys = [v.co.y for v in me.vertices] or [0, 0.7]
        bpy.data.meshes.remove(me)
        return ob, (min(xs), max(xs), min(ys), max(ys))

    def text(s, body, cx, cy, maxw, maxh, col):
        # Per-glyph layout so the dotted I and soft G can be drawn even when the font lacks them.
        base = {"İ": "I", "Ğ": "G"}
        probe, (_, _, _, cap) = s._glyph("H", col)
        bpy.data.objects.remove(probe, do_unlink=True)
        track = 0.07 * cap
        items, x = [], 0.0
        for ch in body:
            if ch == " ":
                x += 0.35 * cap
                continue
            ob, (x0, x1, y0, y1) = s._glyph(base.get(ch, ch), col)
            items.append((ob, ch, x - x0, x1 - x0))
            x += x1 - x0 + track
        total = x - track
        k = min(maxw / 100 / total, maxh / 100 / (cap * 1.25))
        _z[0] += 0.002
        X0 = (s.ox + cx) / 100 - total * k / 2
        Y0 = (s.oy + cy) / 100 - cap * k / 2
        for ob, ch, off, w in items:
            ob.scale = (k, k, 1)
            ob.location = (X0 + off * k, Y0, _z[0])
            mid = ((X0 + off * k + w * k / 2) * 100 - s.ox, (Y0 + cap * k * 1.17) * 100 - s.oy)
            r = cap * k * 100
            if ch == "İ":
                s.circ(mid[0], mid[1], r * 0.11, col)
            elif ch == "Ğ":
                for i in range(6):
                    a0, a1 = math.pi + math.pi * i / 6, math.pi + math.pi * (i + 1) / 6
                    s.bar(mid[0] + r * 0.22 * math.cos(a0), mid[1] + r * 0.12 + r * 0.16 * math.sin(a0),
                          mid[0] + r * 0.22 * math.cos(a1), mid[1] + r * 0.12 + r * 0.16 * math.sin(a1), r * 0.07, col)

    def render(s):
        s.sc.render.filepath = s.path
        bpy.ops.render.render(write_still=True, scene=s.sc.name)


ICON_BG = {"bread": 0xf6e8c8, "tea": 0x3f7fc0, "fish": 0x92d4ec, "coffee": 0xf6e8c8, "doner": 0xc4402f,
           "lahmacun": 0xf0b63c, "icecream": 0x3fb8b2, "pharmacy": 0xfbf7ee, "flower": 0xbfe6c8, "tv": 0x5a6f96,
           "paw": 0xf09048, "pencil": 0x3a72c0, "scissors": 0xf4a2ac, "spool": 0xf6e8c8, "simit": 0xc4402f,
           "apple": 0x3fa060}

WORD_STYLE = {  # bg, text
    "FIRIN": (0xf0b63c, 0x4a2a1a), "BAKKAL": (0x3a72c0, 0xfaf0d8), "ECZANE": (0xfbf7ee, 0xd0302a),
    "KUAFÖR": (0xf4a2ac, 0x3a1e2a), "ÇAY OCAĞI": (0xc4402f, 0xfaf0d8), "LOKANTA": (0x2d6c4a, 0xfaf0d8),
    "TERZİ": (0xf6e8c8, 0x4a2a1a), "BÜFE": (0xf09048, 0xfffaf0), "KEBAP": (0xc4402f, 0xf8d440),
    "LAHMACUN": (0x4a2a1a, 0xf8d440), "DONDURMA": (0x3fb8b2, 0xfffaf0), "ÇİÇEKÇİ": (0x9cdcb0, 0x1f5a36),
    "ELEKTRONİK": (0x22506e, 0xfffaf0), "PETSHOP": (0x8e6fc0, 0xfffaf0), "KIRTASİYE": (0xf6c836, 0x1f4a90),
    "MANAV": (0x3fa060, 0xfaf0d8),
}


def draw_icon(A, name):
    W, H = ICON_W, ICON_H
    A.rect(3, 3, W - 6, H - 6, WOOD)
    A.rect(13, 13, W - 26, H - 26, GOLD)
    A.rect(16, 16, W - 32, H - 32, ICON_BG[name])
    cx, cy = W / 2, H / 2
    if name == "bread":
        A.ell(cx, cy - 4, 82, 40, 0xb8742e)
        A.ell(cx, cy + 2, 74, 30, 0xdca050)
        for dx in (-34, 0, 34):
            A.rect(cx + dx - 4, cy - 12, 9, 34, 0xf6dca0, 35)
    elif name == "tea":
        A.ell(cx, 34, 56, 11, 0xd8443a)
        A.ell(cx, 36, 40, 6, 0xf6e8c8)
        A.poly([(110, 40), (146, 40), (138, 74), (154, 124), (102, 124), (118, 74)], 0xeef6f4)
        A.poly([(114, 44), (142, 44), (135, 74), (148, 112), (108, 112), (121, 74)], 0xb3361c)
        A.ell(cx, 124, 26, 4, 0xd8e8e8)
    elif name == "fish":
        A.poly([(168, 80), (210, 112), (200, 80), (210, 48)], 0x2a5f98)
        A.ell(118, 80, 64, 32, 0x2f6fa8)
        A.ell(118, 72, 50, 14, 0x5f9bd0)
        A.circ(80, 88, 8, 0xffffff)
        A.circ(80, 88, 4, 0x1a1a22)
        A.bar(104, 60, 104, 100, 4, 0x1f4f80)
    elif name == "coffee":
        A.ell(cx, 36, 66, 12, 0xc4402f)
        A.ell(cx, 38, 50, 7, 0xf6e8c8)
        A.ring(176, 82, 9, 17, 0xc9442f)
        A.poly([(92, 44), (164, 44), (172, 112), (84, 112)], 0xc9442f)
        A.rect(87, 88, 82, 9, 0xfaf4e6)
        A.ell(cx, 112, 44, 6, 0x4a2a1a)
        for dx in (-16, 0, 16):
            A.ell(cx + dx, 132, 4, 9, 0xa88a6a, 20)
    elif name == "doner":
        A.rect(cx - 3, 18, 6, 128, 0x9aa0a8)
        A.poly([(92, 130), (164, 130), (150, 34), (106, 34)], 0x8a4a22)
        for y in (52, 72, 92, 112):
            A.rect(100 + (y - 34) * 0.12, y, 56 + (y - 34) * 0.18 - 4, 5, 0x6a3416)
        A.ell(cx, 130, 36, 6, 0xa85e2e)
        A.ell(cx, 22, 30, 5, 0x6a6a72)
    elif name == "lahmacun":
        A.circ(cx, cy, 62, 0xe6c48a)
        A.circ(cx, cy, 54, 0xc8502e)
        rnd = random.Random(3)
        for _ in range(14):
            a, r = rnd.random() * 6.28, rnd.random() * 44
            A.circ(cx + r * math.cos(a), cy + r * math.sin(a), 5, 0x4f9a3a)
        A.ell(196, 38, 18, 10, 0xf6dc4a)
    elif name == "icecream":
        A.poly([(104, 92), (152, 92), (128, 20)], 0xd99a4a)
        A.bar(112, 80, 136, 34, 3, 0xb87a32)
        A.bar(144, 80, 120, 34, 3, 0xb87a32)
        A.circ(112, 98, 20, 0xf4a2b8)
        A.circ(144, 98, 20, 0xfaf0dc)
        A.circ(128, 118, 21, 0x8fd6a6)
        A.circ(128, 140, 7, 0xd8443a)
    elif name == "pharmacy":
        A.text("E", cx, cy, 120, 104, 0xd0302a)
    elif name == "flower":
        A.rect(cx - 3, 20, 6, 70, 0x3a8030)
        A.ell(108, 46, 18, 7, 0x4f9a3a, 30)
        A.ell(148, 56, 18, 7, 0x4f9a3a, -30)
        for i in range(6):
            a = 2 * math.pi * i / 6
            A.circ(cx + 26 * math.cos(a), 102 + 26 * math.sin(a), 18, 0xf06a9a)
        A.circ(cx, 102, 14, 0xf8d440)
    elif name == "tv":
        A.bar(128, 120, 104, 142, 4, 0x2b2f36)
        A.bar(128, 120, 152, 142, 4, 0x2b2f36)
        A.rect(72, 32, 112, 88, 0x2b2f36)
        A.rect(82, 42, 82, 68, 0x9fd8f4)
        A.circ(174, 90, 4, 0xd8443a)
        A.circ(174, 72, 4, 0x8a8f98)
        A.rect(86, 22, 10, 12, 0x2b2f36)
        A.rect(160, 22, 10, 12, 0x2b2f36)
    elif name == "paw":
        A.ell(cx, 62, 34, 28, 0x4a2a1a)
        for x, y, a in ((86, 100, 25), (112, 120, 8), (144, 120, -8), (170, 100, -25)):
            A.ell(x, y, 12, 16, 0x4a2a1a, a)
    elif name == "pencil":
        c = (cx, cy)
        A.poly([(60, 68), (172, 68), (172, 92), (60, 92)], 0xf6c836, 30, c)
        A.poly([(172, 68), (204, 80), (172, 92)], 0xe8c08a, 30, c)
        A.poly([(192, 76), (204, 80), (192, 84)], 0x2a2a30, 30, c)
        A.poly([(46, 68), (60, 68), (60, 92), (46, 92)], 0xb8bcc4, 30, c)
        A.poly([(30, 68), (46, 68), (46, 92), (30, 92)], 0xf47aaa, 30, c)
    elif name == "scissors":
        A.bar(108, 64, 156, 140, 12, 0xb8c0c8)
        A.bar(148, 64, 100, 140, 12, 0xc8d0d8)
        A.ring(100, 48, 9, 19, 0x33363c)
        A.ring(156, 48, 9, 19, 0x33363c)
        A.circ(128, 92, 4, 0x33363c)
    elif name == "spool":
        A.rect(84, 122, 74, 12, 0xc48a52)
        A.rect(84, 30, 74, 12, 0xc48a52)
        A.rect(92, 42, 58, 80, 0xd8443a)
        for y in (54, 70, 86, 102):
            A.rect(92, y, 58, 3, 0xa82e26)
        A.bar(184, 28, 196, 140, 4, 0x9aa0a8)
        A.bar(150, 90, 190, 120, 2, 0xd8443a)
    elif name == "simit":
        A.ring(cx, cy, 24, 56, 0xb8682a)
        A.ring(cx, cy + 3, 30, 50, 0xcf8a44)
        rnd = random.Random(5)
        for _ in range(40):
            a, r = rnd.random() * 6.28, 30 + rnd.random() * 20
            A.ell(cx + r * math.cos(a), cy + 3 + r * math.sin(a), 3, 1.6, 0xf6e4b0, rnd.random() * 180)
    elif name == "apple":
        A.circ(112, 74, 32, 0xd8443a)
        A.circ(142, 74, 30, 0xd8443a)
        A.ell(106, 88, 8, 12, 0xf08070)
        A.rect(124, 102, 5, 18, 0x6a4020)
        A.ell(146, 116, 16, 7, 0x8fd06a, 25)


def draw_word(A, word):
    bg, fg = WORD_STYLE[word]
    W, H = WORD_W, WORD_H
    A.rect(1, 1, W - 2, H - 2, WOOD)
    A.rect(5, 5, W - 10, H - 10, bg)
    A.circ(24, H / 2, 5, fg)
    A.circ(W - 24, H / 2, 5, fg)
    A.text(word, W / 2, H / 2, W - 90, H - 18, fg)


def build_signs(path):
    A = Atlas(path)
    for n in ICONS:
        A.ox, A.oy = icon_cell(n)
        draw_icon(A, n)
    for w in WORDS:
        A.ox, A.oy = word_cell(w)
        draw_word(A, w)
    A.render()
    sc = A.sc
    for o in list(sc.collection.objects):
        d = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if isinstance(d, bpy.types.Mesh):
            bpy.data.meshes.remove(d)
        elif isinstance(d, bpy.types.Curve):
            bpy.data.curves.remove(d)
    bpy.data.scenes.remove(sc)
    for m in _mats.values():
        bpy.data.materials.remove(m)
    _mats.clear()
