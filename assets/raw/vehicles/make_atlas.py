# Paints the shared vehicle decal atlas (plates, courier wordmark, stickers, hubcap, badges) -> atlas.png.
# Run with system Python + Pillow: python assets/raw/vehicles/make_atlas.py
# Rects must match ATLAS in vkit.py. All names/plates are fictional; the YOLDAŞ pin is the game's own app icon.
import os, random, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FONTS = r"C:\Windows\Fonts"
S = 1024
img = Image.new("RGB", (S, S), (255, 255, 255))
d = ImageDraw.Draw(img)

CREAM = (243, 232, 208)
INK = (40, 34, 38)
CORAL = (232, 100, 60)
TEAL = (42, 157, 143)
MUSTARD = (226, 178, 49)
BLUE = (47, 98, 160)


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def rrect(box, r, fill, outline=None, width=0):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def ctext(box, text, f, fill, dy=0):
    x0, y0, x1, y1 = box
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    d.text(((x0 + x1 - (r - l)) / 2 - l, (y0 + y1 - (b - t)) / 2 - t + dy), text, font=f, fill=fill)


def bolt(cx, cy, s, fill):
    pts = [(0.15, -1), (-0.55, 0.12), (-0.05, 0.12), (-0.25, 1), (0.55, -0.2), (0.05, -0.2), (0.3, -1)]
    d.polygon([(cx + x * s, cy + y * s) for x, y in pts], fill=fill)


# white texel block for every untextured baked face
d.rectangle((0, 0, 63, 63), fill=(255, 255, 255))

# Turkish-style plate (fictional): white, blue TR band, black characters
P = (64, 0, 576, 112)
rrect(P, 10, (246, 244, 238), outline=INK, width=4)
d.rectangle((P[0] + 4, P[1] + 4, P[0] + 54, P[3] - 4), fill=BLUE)
ctext((P[0] + 4, P[1] + 50, P[0] + 54, P[3] - 6), "TR", font("arialbd.ttf", 26), (240, 240, 240))
ctext((P[0] + 60, P[1], P[2], P[3]), "34 MFH 666", font("arialbd.ttf", 74), INK, 2)

# bumper sticker
St = (576, 0, 1024, 112)
rrect(St, 14, MUSTARD)
rrect((St[0] + 8, St[1] + 8, St[2] - 8, St[3] - 8), 10, MUSTARD, outline=INK, width=4)
ctext(St, "ACELEM VAR!", font("impact.ttf", 70), INK)

# courier wordmark panel: ŞİMŞEK KURYE with a lightning bolt (fictional)
L = (0, 256, 512, 512)
rrect(L, 28, CREAM)
rrect((L[0] + 14, L[1] + 14, L[2] - 14, L[3] - 14), 20, CREAM, outline=CORAL, width=8)
d.ellipse((L[0] + 40, L[1] + 58, L[0] + 180, L[1] + 198), fill=CORAL)
bolt(L[0] + 110, L[1] + 128, 52, CREAM)
ctext((L[0] + 190, L[1] + 50, L[2] - 20, L[1] + 140), "ŞİMŞEK", font("impact.ttf", 82), INK)
ctext((L[0] + 190, L[1] + 128, L[2] - 20, L[1] + 200), "KURYE", font("arialbd.ttf", 58), CORAL)
ctext((L[0] + 20, L[1] + 200, L[2] - 20, L[3] - 18), "0 212 MFH 00 00", font("arialbd.ttf", 30), INK)

# YOLDAŞ app sticker (game brand)
Y = (512, 256, 768, 512)
icon = Image.open(os.path.join(ROOT, "assets", "raw", "brand", "b03_yoldas_app_icon.png")).convert("RGB").resize((256, 256), Image.LANCZOS)
mask = Image.new("L", (256, 256), 0)
ImageDraw.Draw(mask).rounded_rectangle((3, 3, 252, 252), 56, fill=255)
d.rectangle(Y, fill=CREAM)
img.paste(icon, (Y[0], Y[1]), mask)

# 90s dished hubcap, seen face-on: silver dish, ring of vents, centre cap
H = (768, 256, 1024, 512)
cx, cy, R = (H[0] + H[2]) / 2, (H[1] + H[3]) / 2, 128
for r in range(R, 0, -1):  # radial shading: darker rim, bright dish shoulder, mid centre
    t = r / R
    v = 150 + 70 * math.sin(math.pi * min(1.0, t * 1.05)) - 30 * max(0.0, t - 0.92) * 10
    v = int(max(70, min(235, v)))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(v, v + 3, v + 8))
for i in range(14):  # trapezoid vents
    a0 = 2 * math.pi * i / 14
    pts = []
    for rr, da in ((0.56, -0.12), (0.84, -0.09), (0.84, 0.09), (0.56, 0.12)):
        pts.append((cx + R * rr * math.cos(a0 + da), cy + R * rr * math.sin(a0 + da)))
    d.polygon(pts, fill=(52, 54, 60))
    # bright lip on the vent's lower edge
    d.line([pts[0], pts[3]], fill=(215, 218, 224), width=3)
for r, c in ((0.36, (120, 124, 132)), (0.33, (205, 208, 214)), (0.2, (232, 234, 238))):
    d.ellipse((cx - R * r, cy - R * r, cx + R * r, cy + R * r), fill=c)
d.ellipse((cx - R * 0.98, cy - R * 0.98, cx + R * 0.98, cy + R * 0.98), outline=(95, 98, 105), width=5)

# moto side-cover badge (fictional make) + race-ish number
B = (0, 512, 512, 640)
rrect(B, 16, CREAM)
ctext((B[0] + 10, B[1], B[0] + 330, B[3]), "ŞAHBAZ", font("impact.ttf", 84), CORAL)
rrect((B[0] + 340, B[1] + 18, B[2] - 16, B[3] - 18), 14, INK)
ctext((B[0] + 340, B[1] + 18, B[2] - 16, B[3] - 18), "125", font("arialbd.ttf", 64), CREAM)

# reflective chevrons (box tail band)
C = (512, 512, 1024, 576)
ch = Image.new("RGB", (C[2] - C[0], C[3] - C[1]), (250, 248, 240))
cd = ImageDraw.Draw(ch)
for k in range(-2, 12):
    x = k * 48
    cd.polygon([(x, 64), (x + 24, 64), (x + 56, 0), (x + 32, 0)], fill=(214, 58, 48))
img.paste(ch, (C[0], C[1]))

# tradesman van side sign (fictional business)
V = (0, 640, 640, 896)
rrect(V, 24, (248, 244, 234))
d.rectangle((V[0] + 16, V[1] + 16, V[2] - 16, V[1] + 30), fill=CORAL)
ctext((V[0] + 20, V[1] + 36, V[2] - 20, V[1] + 136), "HÜSNÜ USTA", font("impact.ttf", 104), (36, 64, 112))
ctext((V[0] + 20, V[1] + 140, V[2] - 20, V[1] + 190), "NAKLİYAT • TESİSAT • ELEKTRİK", font("arialbd.ttf", 34), INK)
rrect((V[0] + 130, V[1] + 196, V[2] - 130, V[1] + 240), 10, CORAL)
ctext((V[0] + 130, V[1] + 196, V[2] - 130, V[1] + 240), "0 555 MFH 00 00", font("arialbd.ttf", 32), (250, 246, 236))
# slow-vehicle triangle for the pat-pat trailer
T3 = (640, 640, 896, 896)
d.rectangle(T3, fill=(250, 250, 250))
cx = (T3[0] + T3[2]) / 2
d.polygon([(cx, T3[1] + 14), (T3[2] - 10, T3[3] - 20), (T3[0] + 10, T3[3] - 20)], fill=(214, 58, 48))
d.polygon([(cx, T3[1] + 62), (T3[2] - 52, T3[3] - 44), (T3[0] + 52, T3[3] - 44)], fill=(240, 140, 40))
ctext((T3[0], T3[1] + 140, T3[2], T3[3] - 50), "YAVAŞ", font("impact.ttf", 40), INK)
# rear-door banner
RB = (512, 576, 1024, 640)
d.rectangle(RB, fill=(36, 64, 112))
ctext(RB, "HER YERE GİDERİZ!", font("impact.ttf", 50), (250, 246, 236))
# pat-pat bonnet badge
PB = (896, 640, 1024, 768)
d.ellipse((PB[0] + 4, PB[1] + 4, PB[2] - 4, PB[3] - 4), fill=MUSTARD, outline=INK, width=6)
ctext(PB, "PAT", font("impact.ttf", 46), INK)

# painterly grain over the decals (not the white block)
rnd = random.Random(3)
px = img.load()
for y in range(S):
    for x in range(64 if y < 64 else 0, S):
        n = rnd.randint(-6, 6)
        r, g, b = px[x, y]
        px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
img = img.filter(ImageFilter.GaussianBlur(0.6))
img.save(os.path.join(HERE, "atlas.png"))
print("atlas ok")
