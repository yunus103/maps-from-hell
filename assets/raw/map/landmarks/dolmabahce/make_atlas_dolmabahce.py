# Draws atlas slot 6 (512 x 512 RGBA) for the dolmabahce group: python make_atlas_dolmabahce.py (system Python with
# Pillow, numpy, scipy). atlas_rects6.py holds the pixel contract shared with build_dolmabahce.py. The clock tower's
# carved pieces use the palace group's relief engine (../palace/make_atlas.py), drawn in white: the builder tints them.
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from atlas_rects6 import RECT as RECTS  # noqa: E402  (puts ../palace on the path)
import atlas_rects  # noqa: E402
import make_atlas as pa  # noqa: E402

OUT = os.path.join(HERE, "atlas", "slot6.png")
FONTS = "C:/Windows/Fonts/"
SS = 4  # supersampling


def font(name, size):
    return ImageFont.truetype(FONTS + name, size)


def canvas(w, h, bg=(0, 0, 0, 0)):
    return Image.new("RGBA", (w * SS, h * SS), bg)


def down(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def dial(w):
    """The real dial (refs/saat_kulesi/06): Ottoman numerals built of black wedges, their feet to the centre, black
    lines between the twelve sectors, an inner ring, minute dots with a lozenge at each hour, spade hands at 10:30."""
    im = canvas(w, w)
    d = ImageDraw.Draw(im)
    W = w * SS
    c = W / 2
    R = W / 2 - 1.5 * SS
    ink, white = (24, 24, 28, 255), (247, 247, 243, 255)
    disc = lambda x, y, r, **kw: d.ellipse([x - r, y - r, x + r, y + r], **kw)
    disc(c, c, R, fill=ink)
    disc(c, c, R * 0.955, fill=white)

    def at(deg, r, u=0.0):
        """Point at radius r (share of R) on the hour line at deg (clockwise from 12), u to its clockwise side."""
        t = math.radians(deg)
        return (c + (math.sin(t) * r + math.cos(t) * u) * R, c + (-math.cos(t) * r + math.sin(t) * u) * R)

    lw = lambda k: max(1, int(k * SS * w / 200))
    for k in range(12):
        d.line([at(k * 30 + 15, 0.50), at(k * 30 + 15, 0.96)], fill=ink, width=lw(2.0))
    for k in (1, 4):
        d.line([at(k * 30 + 15, 0.50), at(k * 30 + 195, 0.50)], fill=ink, width=lw(1.4))
    disc(c, c, R * 0.505, outline=ink, width=lw(2.4))
    for k in range(60):
        if k % 5:
            disc(*at(k * 6, 0.90), R * 0.017, fill=ink)
        else:
            d.polygon([at(k * 6, 0.935), at(k * 6, 0.90, 0.018), at(k * 6, 0.865), at(k * 6, 0.90, -0.018)], fill=ink)

    # one wedge: apex at (r0, u0), its head from ua to ub at r1 with a notch
    def wedge(deg, r0, u0, r1, ua, ub, notch=0.022):
        um = (ua + ub) / 2
        s = 1 if r1 > r0 else -1
        d.polygon([at(deg, r0, u0), at(deg, r1, ua), at(deg, r1 - s * notch, um), at(deg, r1 + s * 0.01, ub)], fill=ink)

    def hook(deg, r, u, side=1, k=1.0):
        x, y = at(deg, r, u)
        q = R * 0.034 * k
        a0 = deg - 90 + (-60 if side > 0 else 120)
        d.arc([x - q, y - q, x + q, y + q], a0 - 40, a0 + 200, fill=ink, width=lw(2.6))

    A, B = 0.565, 0.835          # feet and heads of the numerals
    wedge(30, A, -0.015, B, -0.075, 0.075)
    wedge(60, A, -0.03, B, -0.095, 0.045)
    hook(60, B - 0.015, 0.085)
    wedge(90, A, -0.035, B, -0.115, 0.015)
    hook(90, B - 0.02, 0.05)
    hook(90, B - 0.02, 0.112)
    wedge(120, A, -0.03, B, -0.105, 0.02)
    hook(120, B - 0.005, 0.062, 1, 0.9)
    hook(120, B - 0.062, 0.062, 1, 0.9)
    for r, k in ((1.0, ink), (0.62, white)):             # 5: a tall ring
        t = math.radians(150)
        pts = []
        for i in range(40):
            a = 2 * math.pi * i / 40
            pts.append(at(150, (A + B) / 2 + math.sin(a) * (0.135 if k == ink else 0.112), math.cos(a) * (0.062 if k == ink else 0.026)))
        d.polygon(pts, fill=k)
    wedge(180, A, 0.03, B, -0.045, 0.095)
    hook(180, B - 0.015, -0.085, -1)
    wedge(210, A, -0.012, B, -0.125, -0.022)             # 7: two wedges meeting at the foot
    wedge(210, A, 0.012, B, 0.022, 0.125)
    wedge(240, B, -0.012, A, -0.125, -0.022)             # 8: the same, meeting at the head
    wedge(240, B, 0.012, A, 0.022, 0.125)
    wedge(270, A, 0.02, B, -0.055, 0.045)
    disc(*at(270, B - 0.035, 0.075), R * 0.038, outline=ink, width=lw(2.4))
    wedge(300, A, -0.01, B, -0.095, 0.035)
    disc(*at(300, B - 0.01, 0.085), R * 0.019, fill=ink)
    wedge(330, A, -0.012, B, -0.125, -0.022)
    wedge(330, A, 0.012, B, 0.022, 0.125)
    wedge(0, A, -0.012, B, -0.125, -0.022)
    wedge(0, A, 0.012, B, 0.022, 0.095)
    hook(0, B - 0.012, 0.125)

    def hand(deg, length, k):
        """Baluster-shaped hand with a spade tip."""
        prof = [(-0.05, 0.034), (0.10, 0.026), (0.16, 0.044), (length * 0.55, 0.030), (length * 0.70, 0.020), (length * 0.74, 0.032),
                (length * 0.77, 0.070), (length * 0.83, 0.078), (length * 0.88, 0.040), (length, 0.004)]
        d.polygon([at(deg, r, u * k) for r, u in prof] + [at(deg, r, -u * k) for r, u in reversed(prof)], fill=ink)

    hand(315, 0.56, 1.15)
    hand(180, 0.80, 0.95)
    disc(c, c, R * 0.066, fill=ink)
    return down(im, w, w)


# ---------------------------------------------------------------- carved stone of the clock tower
def blocks(R, rows, seed, joint=-0.9, lo=0.16, hi=0.34):
    """Ashlar: courses of blocks in slightly different greys and sands, thin joints."""
    rnd = random.Random(seed)
    tones = [(236, 230, 216), (222, 217, 206), (240, 231, 213), (212, 209, 201), (230, 222, 206), (244, 238, 226)]
    p = R.pen()
    for i in range(rows):
        y0, y1 = R.h * i / rows, R.h * (i + 1) / rows
        x = -rnd.uniform(0, 0.2) * R.w
        while x < R.w:
            x1 = x + rnd.uniform(lo, hi) * R.w
            R.paint(R.pen().rect(max(0, x), y0, min(R.w, x1), y1), rnd.choice(tones), 0.85)
            if 0 < x1 < R.w:
                p.rect(x1 - 0.45, y0, x1 + 0.45, y1)
            x = x1
        if i:
            p.rect(0, y0 - 0.5, R.w, y0 + 0.5)
    R.up(p, joint, 0.5)


def ashlar(w, h):
    R = pa.Relief(w, h, pa.MARBLE, seed=5, veins=0)
    blocks(R, 8, 7)
    R.vein(0.35)
    return R.bake(soft=0.3)


def kpanel(w, h):
    """The clock storey's middle bay, 2.6 x 4.8 m (refs/saat_kulesi/06); the dial itself is a sharper picture on top."""
    R = pa.Relief(w, h, pa.MARBLE, seed=6, veins=0)
    blocks(R, 9, 11, -0.7, 0.3, 0.5)
    C, F = pa.CARVED, pa.FIELD
    c, cy, rd = w / 2, 101.0, 53.0
    R.up(R.pen().rect(0, 0, w, 5), 2.6, 1.6, C)
    # lattice field and the drapery hanging from the corner rosettes
    for sg in (-1, 1):
        x0, x1 = sorted((c + sg * 15, c + sg * 62))
        m = R.pen().rect(x0, 8, x1, 40).np()
        R.up(m, -1.6, 0.8, (186, 182, 172))
        q = R.pen()
        for k in range(-6, 14):
            q.line([(x0 + k * 7.5, 8), (x0 + k * 7.5 + 32, 40)], 2.0).line([(x0 + k * 7.5, 40), (x0 + k * 7.5 + 32, 8)], 2.0)
        R.up(q.np() & m, 1.8, 1.0, C)
        for k in range(4):
            pts = pa.bezier([(c + sg * 57, 17 + k * 6), (c + sg * (48 - k * 2), 38 + k * 8), (c + sg * 24, 36 + k * 5), (c + sg * 13, 16 + k * 4)])
            R.up(R.pen().taper(pts, 6.4, 4.0), 2.6, 2.6, C)
        pa.rosette_r(R, c + sg * 57, 17, 6.5, 8, 2.6, rim=False)
        for k in range(3):
            R.up(R.pen().taper([(c + sg * (60 - k * 3), 24), (c + sg * (62 - k * 3.4), 52 - k * 5)], 4.0, 2.0), 2.0, 1.6, C)
    # moulded ring round the dial
    pa.ring(R, c, cy, rd + 5.5, 9.0, 3.4, C)
    pa.ring(R, c, cy, rd + 0.5, 2.0, 1.6, C)
    R.paint(R.pen().ell(c, cy, rd - 0.5), (240, 240, 236))
    # keystone: a scrolled bracket with a palmette, a boss and a drop
    R.up(R.pen().poly([(c - 12, 5), (c + 12, 5), (c + 13, 18), (c + 8, 34), (c + 11, 47), (c - 11, 47), (c - 8, 34), (c - 13, 18)]), 4.6, 2.4, C)
    pa.shell_r(R, c, 17, 11, 2.6, 7)
    pa.dome(R, c, 25, 5.0, 3.6)
    pa.ring(R, c, 25, 6.4, 1.8, 1.4)
    for sg in (-1, 1):
        pa.volute(R, c + sg * 9.5, 41, 4.4, math.pi / 2, 1.3, 2.6, 2.4, sg)
    for k in range(3):
        pa.dome(R, c, 34 + k * 4.6, 2.6 - 0.4 * k, 2.4)
    # crest at the dial's foot, broken pediment on both sides
    for sg in (-1, 1):
        pts = pa.bezier([(c + sg * 58, 186), (c + sg * 38, 186), (c + sg * 28, 182), (c + sg * 20, 172), (c + sg * 9, 168)])
        R.up(R.pen().taper(pts, 8.6, 7.4), 4.2, 2.4, C)
        R.up(R.pen().taper([(x, y - 3.6) for x, y in pts], 3.0, 3.0), 1.8, 1.4, C)
        pa.acanthus(R, c + sg * 8, 184, 0.0 if sg > 0 else math.pi, 18, 9, 2.6, 3)
        pa.volute(R, c + sg * 14, 178, 5.0, math.pi / 2, 1.4, 2.8, 2.4, sg)
        pa.acanthus(R, c + sg * 6, 164, -0.5 if sg > 0 else math.pi + 0.5, 14, 8, 2.6, 3)
    pa.dome(R, c, 165, 9.0, 5.0)
    pa.ring(R, c, 165, 8.0, 2.2, 1.8)
    pa.acanthus(R, c, 172, math.pi / 2, 13, 9, 2.8, 3)
    # the lobed window: a moulded frame round three dark lights and two round ends
    lobed = lambda g: R.pen().rect(c - 45 - g, 200 - g, c + 45 + g, 230 + g).ell(c - 45, 215, 13 + g).ell(c + 45, 215, 13 + g)
    R.up(lobed(7), 3.2, 1.8, C)
    R.up(lobed(3), 1.6, 1.0, C)
    p = lobed(0)
    pa.glass(R, p, (58, 72, 88))
    q = R.pen()
    for x in (-16, 16):
        q.rect(c + x - 1.6, 200, c + x + 1.6, 230)
    for sg in (-1, 1):
        q.ell(c + sg * 45, 215, 12)
        q.ell(c + sg * 45, 215, 9, None, 0)
    q.rect(c - 45, 200, c + 45, 202.4).rect(c - 45, 227.6, c + 45, 230)
    R.up(q.np() & p.np(), 1.8, 1.0, (124, 84, 58))
    return R.bake(shadow=0.72, ao=0.7)


def karch(w, h):
    """Surround of an arched opening (refs 03, 08): opening radius 30 px, its springing on the bottom edge."""
    R = pa.Relief(w, h, pa.MARBLE, seed=8, veins=0)
    blocks(R, 5, 13, -0.8, 0.2, 0.4)
    C = pa.CARVED
    c, r = w / 2, 30.0
    R.up(R.pen().ell(c, h, r + 11), 2.4, 1.6, C)
    R.up(R.pen().ell(c, h, r + 7.6), 1.4, 1.0, C)
    for sg in (-1, 1):
        x = c + sg * (w / 2 - 6)
        R.up(R.pen().rect(x - 5, 0, x + 5, 5), 3.4, 1.6, C)
        for k in range(4):
            pa.acanthus(R, x, 6 + k * 9, math.pi / 2, 13, 8 - k, 2.8, 3)
        for k in range(3):
            pa.dome(R, x, 44 + k * 5, 3.0 - 0.5 * k, 2.4)
        pa.swag(R, c + sg * 11, 11, c + sg * 40, 20, 5, 4.6)
        pa.volute(R, c + sg * 11, 7, 5.0, math.pi / 2, 1.4, 2.8, 3.0, sg)
        pa.acanthus(R, c + sg * 4, 20, math.pi / 2 - sg * 0.7, 14, 8, 3.0, 3)
    R.up(R.pen().poly([(c - 9, 2), (c + 9, 2), (c + 6, 30), (c - 6, 30)]), 4.4, 3.0, C)
    pa.shell_r(R, c, 11, 9, 2.8, 7)
    pa.dome(R, c, 17, 5.6, 4.0)
    pa.acanthus(R, c, 20, math.pi / 2, 15, 9, 3.0, 3)
    R.cut(R.pen().ell(c, h, r))
    return R.bake(shadow=0.72, ao=0.7)


def kconsole(w, h):
    """Pedestal of the ornament band (refs 08, 09): rosette disc in a round hood, garland, side drops, scrolled top."""
    R = pa.Relief(w, h, pa.CARVED, solid=False, seed=9, veins=0)
    C = pa.CARVED
    c = w / 2
    R.up(R.pen().rect(5, 30, w - 5, h), 1.0, 0.8, pa.MARBLE)
    R.up(R.pen().poly([(c - 24, 34), (c - 19, 22), (c - 11, 16), (c - 8, 5), (c + 8, 5), (c + 11, 16), (c + 19, 22), (c + 24, 34)]), 1.0, 0.8, pa.FIELD)
    R.up(R.pen().rect(1, h - 7, w - 1, h), 3.2, 1.8, C)
    R.up(R.pen().rect(4, h - 10, w - 4, h - 7), 2.0, 1.2, C)
    p = R.pen().ell(c, 47, 19.5)
    p.ell(c, 47, 15.5, None, 0)
    p.rect(0, 47, w, h, 0)
    R.up(p, 3.4, 2.0, C)
    pa.rosette_r(R, c, 46, 13.5, 14, 2.8)
    pa.swag(R, c - 17, 58, c + 17, 58, 10, 4.6)
    for sg in (-1, 1):
        x = c + sg * 21
        for k in range(3):
            pa.acanthus(R, x, 50 + k * 8, math.pi / 2, 11, 7, 2.6, 3)
        pa.volute(R, c + sg * 22, 34, 5.6, math.pi / 2, 1.4, 3.2, 3.0, sg)
        R.up(R.pen().taper(pa.bezier([(c + sg * 24, 32), (c + sg * 22, 20), (c + sg * 11, 22), (c + sg * 9, 7)]), 5.0, 3.6), 3.0, 2.0, C)
        pa.acanthus(R, c + sg * 5, 27, -math.pi / 2 + sg * 0.5, 13, 8, 2.8, 3)
    pa.shell_r(R, c, 17, 9, 2.8, 7)
    R.up(R.pen().rect(c - 11, 0, c + 11, 5), 3.0, 1.8, C)
    return R.bake(shadow=0.72, ao=0.7)


def kcrest(w, h):
    """Marble crest on the block between the pedestals: a round field in leaf scrolls under a shell."""
    R = pa.Relief(w, h, pa.CARVED, solid=False, seed=10, veins=0)
    C = pa.CARVED
    c = w / 2
    R.up(R.pen().poly([(3, h), (12, h - 14), (c - 26, h - 22), (c - 18, 16), (c, 8), (c + 18, 16), (c + 26, h - 22), (w - 12, h - 14), (w - 3, h)]), 1.0, 0.8, pa.FIELD)
    R.up(R.pen().rect(0, h - 5, w, h), 3.0, 1.8, C)
    for sg in (-1, 1):
        R.up(R.pen().taper(pa.bezier([(c + sg * 45, h - 7), (c + sg * 26, h - 8), (c + sg * 32, 16), (c + sg * 8, 9)]), 6.6, 5.0), 3.2, 2.4, C)
        pa.volute(R, c + sg * 40, h - 12, 6.0, math.pi / 2, 1.5, 3.4, 3.0, sg)
        pa.volute(R, c + sg * 26, h - 24, 5.4, math.pi / 2, 1.5, 3.0, 3.0, sg)
        pa.acanthus(R, c + sg * 28, h - 26, -math.pi / 2 + sg * 0.5, 15, 9, 3.0, 3)
        pa.acanthus(R, c + sg * 15, 15, -math.pi / 2 + sg * 0.8, 12, 8, 2.8, 3)
        pa.acanthus(R, c + sg * 4, h - 5, 0 if sg > 0 else math.pi, 18, 8, 2.6, 3)
    R.up(R.pen().ell(c, 31, 16.5), 2.6, 1.6, C)
    R.up(R.pen().ell(c, 31, 12.5), -1.6, 1.0, (232, 230, 224))
    pa.shell_r(R, c, 14, 13, 3.0, 9)
    return R.bake(shadow=0.72, ao=0.7)


def kbalc(w, h):
    """Balcony parapet (refs 06, 07): a carved arabesque panel, then three balusters; two of each."""
    R = pa.Relief(w, h, pa.CARVED, solid=False, seed=12, veins=0)
    C = pa.CARVED
    for i in range(2):
        x0 = i * w / 2
        R.up(R.pen().rect(x0, 0, x0 + 45, h), 1.0, 0.8, pa.FIELD)
        cx = x0 + 22.5
        for sg in (-1, 1):
            pa.volute(R, cx + sg * 9, h * 0.42, 5.6, 0, 1.4, 2.8, 2.4, sg)
            pa.acanthus(R, cx + sg * 14, h * 0.70, -0.5 if sg > 0 else math.pi + 0.5, 11, 7, 2.6, 3)
            pa.acanthus(R, cx + sg * 3, h * 0.80, -math.pi / 2 + sg * 0.6, 12, 7, 2.6, 3)
            R.up(R.pen().rect(cx + sg * 21 - 1.6, 2, cx + sg * 21 + 1.6, h), 2.4, 1.4, C)
        pa.rosette_r(R, cx, h * 0.5, 5.6, 8, 2.8, rim=False)
        for k in range(3):
            x = x0 + 45 + (k + 0.5) * 10
            pa.dome(R, x, h * 0.62, 3.8, 3.0, C, h * 0.20)
            R.up(R.pen().rect(x - 1.7, 2, x + 1.7, h - 2), 2.4, 1.6, C)
            R.up(R.pen().rect(x - 3.0, h * 0.82, x + 3.0, h), 2.4, 1.4, C)
    R.up(R.pen().rect(0, 0, w, 4), 2.6, 1.6, C)
    R.up(R.pen().rect(0, h - 4, w, h), 2.6, 1.6, C)
    return R.bake()


def kpan(w, h):
    R = pa.Relief(w, h, pa.MARBLE, seed=13, veins=0.6)
    for i in range(2):
        x0, x1 = i * w / 2 + 4, (i + 1) * w / 2 - 4
        R.up(R.pen().rect(x0, 5, x1, h - 5), -2.0, 1.0, pa.FIELD)
        R.up(R.pen().rect(x0 + 4, 9, x1 - 4, h - 9), 2.0, 1.4, pa.MARBLE)
    return R.bake(shadow=0.7)


def baro(w):
    im = canvas(w, w)
    d = ImageDraw.Draw(im)
    W = w * SS
    c, R = W / 2, W / 2 - 2 * SS
    d.ellipse([c - R, c - R, c + R, c + R], fill=(245, 242, 232, 255), outline=(60, 50, 40, 255), width=int(4 * SS))
    for k in range(41):  # graduated arc over the upper 270 degrees
        a = math.radians(-135 + k * 270 / 40)
        r0 = R * (0.72 if k % 5 == 0 else 0.8)
        d.line([c + math.sin(a) * r0, c - math.cos(a) * r0, c + math.sin(a) * R * 0.88, c - math.cos(a) * R * 0.88],
               fill=(40, 36, 34, 255), width=int(1.6 * SS))
    a = math.radians(20)
    d.line([c, c, c + math.sin(a) * R * 0.85, c - math.cos(a) * R * 0.85], fill=(20, 20, 24, 255), width=int(3 * SS))
    d.ellipse([c - 6 * SS, c - 6 * SS, c + 6 * SS, c + 6 * SS], fill=(150, 120, 60, 255))
    return down(im, w, w)


def karma(w, h):
    """The Ottoman arms carved over the door (refs/saat_kulesi/10): sun and crescent on a fan of rays, flags, a jewelled
    shield, cannons and spears, hanging orders, leaf scrolls at the feet. The shield's centre stays a plain stone."""
    C, F = pa.CARVED, pa.FIELD
    R = pa.Relief(w, h, C, solid=False, seed=12, veins=0)
    c, m = w / 2, h - 34
    line = lambda a, r0, r1, cy=20: [(c + math.cos(a) * r0, cy + math.sin(a) * r0 * 0.95), (c + math.cos(a) * r1, cy + math.sin(a) * r1 * 0.95)]
    R.up(R.pen().ell(c, m, 38, 34).rect(c - 38, m, c + 38, h), 1.2, 1.0, F)
    R.up(R.pen().rect(c - 58, h - 4, c + 58, h), 2.2, 1.4, C)
    for i in range(15):                                         # rays of the sun
        a = math.pi * (0.08 + 0.84 * i / 14)
        R.up(R.pen().line(line(a, 8, 27), 1.7), 1.6, 0.9, C)
        R.up(R.pen().line(line(-a, 8, 13), 1.7), 1.6, 0.9, C)
    for sg in (-1, 1):
        for k, (y0, y1) in enumerate(((30, 21), (35, 28), (40, 35))):      # spears and rifles
            R.up(R.pen().line([(c + sg * 14, y0 + 6), (c + sg * 35, y1)], 1.5), 1.8, 0.8, C)
            R.up(R.pen().ell(c + sg * 34, y1, 2.0, 1.5), 1.0, 1.0, C)
        R.up(R.pen().line([(c + sg * 10, 34), (c + sg * 29, 11)], 1.8), 3.2, 0.9, C)       # flagstaff
        R.up(R.pen().ell(c + sg * 29.5, 10.5, 2.6), 2.4, 1.6, C)
        R.up(R.pen().poly([(c + sg * 26, 15), (c + sg * 11, 33), (c + sg * 9, 42), (c + sg * 17, 45), (c + sg * 21, 36)]), 3.0, 2.2, C)
        for t in (0.3, 0.6):
            R.up(R.pen().line([(c + sg * (26 - 9 * t), 15 + 24 * t), (c + sg * (18 - 6 * t), 41 + 3 * t)], 0.9), -1.2, 0.5)
        R.up(R.pen().poly([(c + sg * 17, 42), (c + sg * 35, 38), (c + sg * 36, 45), (c + sg * 17, 49)]), 3.0, 2.4, C)   # cannon
        R.up(R.pen().rect(min(c + sg * 32, c + sg * 34), 37.5, max(c + sg * 32, c + sg * 34), 46), 1.2, 0.8, C)
        pa.volute(R, c + sg * 10, 53, 5.0, math.pi / 2, 1.5, 2.6, 2.6, sg)
        pa.acanthus(R, c + sg * 16, 54, 0.15 if sg > 0 else math.pi - 0.15, 14, 7, 2.4, 3)
        for x, y in ((13, 66), (28, 62)):                       # orders on their ribbons
            R.up(R.pen().line([(c + sg * x, y - 8), (c + sg * x, y)], 1.2), 1.4, 0.6, C)
            pa.dome(R, c + sg * x, y, 3.0, 2.2, C)
        pa.volute(R, c + sg * 49, h - 13, 6.5, math.pi / 2, 1.6, 3.2, 3.0, sg)              # feet
        R.up(R.pen().rect(min(c + sg * 40, c + sg * 58), h - 6, max(c + sg * 40, c + sg * 58), h), 2.6, 1.8, C)
        pa.acanthus(R, c + sg * 41, h - 5, 0 if sg > 0 else math.pi, 17, 8, 2.6, 3)
    R.up(R.pen().ell(c, 18, 11.0), 3.0, 1.4, C)                 # crescent round the sun disc
    R.up(R.pen().ell(c, 16, 8.4), -2.4, 0.8, F)
    pa.dome(R, c, 15.6, 6.8, 3.0, C)
    R.up(R.pen().ell(c, 41, 8.0, 10.0), 3.6, 1.6, C)            # jewelled shield
    pa.ring(R, c, 41, 6.4, 1.2, 1.2, C, 8.2)
    pa.dome(R, c, 41, 3.0, 1.6, C, 4.4)
    pa.dome(R, c, 66, 3.6, 2.4, C)
    return R.bake(shadow=0.72, ao=0.7)


def railing(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    iron = (28, 30, 32, 255)
    gold = (214, 172, 64, 255)
    d.rectangle([0, H * 0.86, W, H * 0.92], fill=iron)                      # bottom rail
    d.rectangle([0, H * 0.22, W, H * 0.27], fill=iron)                      # top rail
    d.rectangle([0, H * 0.70, W, H * 0.735], fill=iron)                     # lower rail
    n = 16
    for k in range(n):  # bars with spear tips
        x = (k + 0.5) * W / n
        bw = 2.2 * SS
        d.rectangle([x - bw, H * 0.12, x + bw, H * 0.92], fill=iron)
        d.polygon([(x - 6 * SS, H * 0.13), (x, H * 0.02), (x + 6 * SS, H * 0.13)], fill=gold)
        d.ellipse([x - 3.4 * SS, H * 0.135, x + 3.4 * SS, H * 0.175], fill=gold)
    for k in range(n):  # rings between the lower rails
        x = (k + 1.0) * W / n
        r = (W / n) * 0.42
        cy = (H * 0.735 + H * 0.86) / 2
        d.ellipse([x - r, cy - r * 0.9, x + r, cy + r * 0.9], outline=iron, width=int(2.4 * SS))
    for k in range(n):  # small scrolls under the top rail
        x = (k + 1.0) * W / n
        d.arc([x - 9 * SS, H * 0.27, x + 9 * SS, H * 0.38], 0, 180, fill=iron, width=int(2 * SS))
    return down(im, w, h)


def plaque(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    d.rounded_rectangle([0, 0, W - 1, H - 1], radius=10 * SS, fill=(236, 233, 226, 255), outline=(170, 162, 150, 255),
                        width=int(3 * SS))
    for x, y in ((14, 14), (w - 14, 14), (14, h - 14), (w - 14, h - 14)):  # screw heads
        d.ellipse([(x - 4) * SS, (y - 4) * SS, (x + 4) * SS, (y + 4) * SS], fill=(90, 84, 78, 255))
    gold, shadow = (196, 150, 52, 255), (120, 92, 40, 255)
    lines = [("BEZMİ ÂLEM", 30), ("VALİDE SULTAN", 30), ("CAMİİ", 30), ("Dolmabahçe  1851", 30)]
    y = 16 * SS
    for t, s in lines:
        f = font("timesbd.ttf", int(s * SS))
        bb = d.textbbox((0, 0), t, font=f)
        tw = bb[2] - bb[0]
        k = min(1.0, (W - 30 * SS) / tw)
        if k < 1.0:
            f = font("timesbd.ttf", int(s * SS * k))
            bb = d.textbbox((0, 0), t, font=f)
            tw = bb[2] - bb[0]
        x = (W - tw) / 2 - bb[0]
        d.text((x + 1.5 * SS, y + 1.5 * SS - bb[1]), t, font=f, fill=shadow)
        d.text((x, y - bb[1]), t, font=f, fill=gold)
        y += (bb[3] - bb[1]) + 10 * SS
    return down(im, w, h)


def doorno(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    d.rounded_rectangle([2 * SS, 6 * SS, W - 2 * SS, H - 6 * SS], radius=5 * SS, fill=(196, 34, 40, 255),
                        outline=(240, 240, 236, 255), width=int(3 * SS))
    f = font("arialbd.ttf", int(40 * SS))
    bb = d.textbbox((0, 0), "36", font=f)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], (H - (bb[3] - bb[1])) / 2 - bb[1]), "36", font=f, fill=(250, 250, 248, 255))
    return down(im, w, h)


def balust(w, h):
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    stone, dark = (240, 234, 220, 255), (196, 186, 168, 255)
    d.rectangle([0, 0, W, H * 0.16], fill=stone)                    # handrail
    d.rectangle([0, H * 0.13, W, H * 0.17], fill=dark)
    d.rectangle([0, H * 0.86, W, H], fill=stone)                    # plinth
    n = 7
    for k in range(n):  # turned balusters: vase profile from stacked ellipses
        x = (k + 0.5) * W / n
        bw = W / n * 0.36
        d.rectangle([x - bw * 0.55, H * 0.16, x + bw * 0.55, H * 0.24], fill=stone)
        d.ellipse([x - bw * 0.42, H * 0.22, x + bw * 0.42, H * 0.40], fill=stone)
        d.rectangle([x - bw * 0.22, H * 0.36, x + bw * 0.22, H * 0.50], fill=stone)
        d.ellipse([x - bw, H * 0.46, x + bw, H * 0.82], fill=stone)
        d.ellipse([x - bw * 0.9, H * 0.66, x + bw * 0.9, H * 0.82], fill=dark)
        d.rectangle([x - bw * 0.7, H * 0.78, x + bw * 0.7, H * 0.87], fill=stone)
    return down(im, w, h)


def grille(w, h):
    im = canvas(w, h)
    W, H = w * SS, h * SS
    glass = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(glass)
    for y in range(H):  # dark glass, lighter toward the top (sky reflection)
        t = y / H
        col = (int(48 + 40 * (1 - t)), int(62 + 44 * (1 - t)), int(70 + 50 * (1 - t)), 255)
        g.line([0, y, W, y], fill=col)
    d = ImageDraw.Draw(glass)
    iron = (52, 66, 60, 255)
    step = W / 5
    for k in range(-12, 18):  # diamond lattice
        x0 = k * step
        d.line([x0, H, x0 + H * 0.6, 0], fill=iron, width=int(2.2 * SS))
        d.line([x0, 0, x0 + H * 0.6, H], fill=iron, width=int(2.2 * SS))
    for k in range(1, 6):  # rosettes on the lattice
        cy = H * (0.25 + 0.13 * k)
        d.ellipse([W / 2 - 7 * SS, cy - 7 * SS, W / 2 + 7 * SS, cy + 7 * SS], outline=iron, width=int(2 * SS))
    d.rectangle([0, H * 0.62, W, H * 0.645], fill=iron)                     # transom bar
    d.rectangle([W / 2 - 1.6 * SS, 0, W / 2 + 1.6 * SS, H], fill=iron)    # centre mullion
    d.rectangle([0, 0, 3 * SS, H], fill=iron)
    d.rectangle([W - 3 * SS, 0, W, H], fill=iron)
    d.rectangle([0, H - 4 * SS, W, H], fill=iron)
    mask = Image.new("L", (W, H), 0)
    m = ImageDraw.Draw(mask)
    r = W / 2
    m.rectangle([0, r, W, H], fill=255)
    m.ellipse([0, 0, W, 2 * r], fill=255)
    d.arc([1 * SS, 1 * SS, W - 1 * SS, 2 * r - 1 * SS], 180, 360, fill=iron, width=int(3 * SS))
    glass.putalpha(mask)
    return down(glass, w, h)


def flag(w, h):
    # Türk Bayrağı Kanunu ratios on the hoist G = h: outer crescent circle centre 0.5G from the hoist, diameter 0.5G;
    # inner circle 0.0625G further, diameter 0.4G; star circle (diameter 0.25G) 1/3 G beyond the inner circle
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    W, H = w * SS, h * SS
    G_ = H
    red, white = (227, 10, 23, 255), (255, 255, 255, 255)
    d.rectangle([0, 0, W, H], fill=red)
    cx, cy = 0.5 * G_, H / 2
    r1 = 0.25 * G_
    d.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], fill=white)
    cx2, r2 = cx + 0.0625 * G_, 0.2 * G_
    d.ellipse([cx2 - r2, cy - r2, cx2 + r2, cy + r2], fill=red)
    sx = cx2 + r2 + G_ / 3 + 0.125 * G_
    rs = 0.125 * G_
    pts = []
    for k in range(10):
        a = math.radians(180 + k * 36)
        rr = rs if k % 2 == 0 else rs * 0.382
        pts.append((sx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.polygon(pts, fill=white)
    return down(im, w, h)


def board(w, h):
    """Visitor board. No photo shows its wording: a picture of the tower and grey lines, nothing to read."""
    im = canvas(w, h)
    d = ImageDraw.Draw(im)
    B = lambda x0, y0, x1, y1, col: d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=col)
    B(0, 0, w, h, (24, 34, 44, 255))
    d.rectangle([4 * SS, 4 * SS, (w - 4) * SS, (h - 4) * SS], outline=(212, 172, 72, 255), width=int(2 * SS))
    cream = (236, 226, 204, 255)
    c, foot = w * 0.27, h * 0.86
    for hw, z0, z1 in ((17, 0, 5), (12, 5, 34), (13.5, 34, 37), (9.5, 37, 58), (11, 58, 61), (8, 61, 78), (9.5, 78, 80), (5, 80, 86)):
        B(c - hw, foot - z1 * h / 120, c + hw, foot - z0 * h / 120, cream)
    r, y = 4.6, foot - 70 * h / 120
    d.ellipse([(c - r) * SS, (y - r) * SS, (c + r) * SS, (y + r) * SS], fill=(24, 34, 44, 255))
    B(c - 4, foot - 26 * h / 120, c + 4, foot - 5 * h / 120, (110, 30, 34, 255))
    x0, x1 = w * 0.50, w * 0.92
    B(x0, h * 0.16, x1, h * 0.23, (212, 172, 72, 255))
    rng = random.Random(3)
    for k in range(9):
        B(x0, h * (0.32 + k * 0.062), x0 + (x1 - x0) * rng.uniform(0.62, 1.0), h * (0.32 + k * 0.062) + 2.2, (168, 176, 182, 255))
    return down(im, w, h)


def main():
    square = {"dial": lambda w, h: dial(w), "baro": lambda w, h: baro(w)}
    drawn = {"plaque": (248, 168), "doorno": (72, 72), "board": (152, 136)}     # lettering laid out at this size
    S, B = atlas_rects.SLOT_PX, atlas_rects.PAD
    slot = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    for k, (x, y, w, h) in RECTS.items():
        im = (square.get(k) or globals()[k])(*drawn.get(k, (w, h))).convert("RGBA").resize((w, h), Image.LANCZOS)
        for bx, by in ((-B, 0), (B, 0), (0, -B), (0, B), (0, 0)):      # the border bleeds into the gutter
            slot.paste(im, (x + bx, y + by))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    slot.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
