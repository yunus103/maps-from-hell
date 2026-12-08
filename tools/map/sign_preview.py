# Review-only copy of src/world/signs.ts drawAtlas (PIL): the place-sign atlas, so Blender review renders
# (assets/raw/map/review/render_v8.py) show the storefront name boards the game draws on a canvas.
#   python tools/map/sign_preview.py [en|tr]  -> assets/raw/map/review/city/_sign_atlas.png
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LANG = "tr"   # in-world signs are always Turkish (signs.ts)
STYLE = {  # = signs.ts STYLE
    "kebab": ("#9a2c26", "#7a201c", "#fbeed2"), "lahmacun": ("#c4472c", "#a23722", "#fbeed2"),
    "bakery": ("#e7a21e", "#c98416", "#4a2412"), "grocer": ("#2f9a54", "#237a42", "#fbeed2"),
    "icecream": ("#17aaa2", "#11847e", "#fbeed2"), "pharmacy": ("#d8392e", "#b02a22", "#ffffff"),
    "florist": ("#2a6e48", "#1e5636", "#f8e0ea"), "electronics": ("#2f66b8", "#244f92", "#fbeed2"),
    "petshop": ("#7d5aa8", "#624488", "#fbeed2"), "stationery": ("#f4c22c", "#d8a41c", "#2a3a7a"),
    "home": ("#24466e", "#1a3456", "#f6f0e0"), "mechanic": ("#1d3f6a", "#142e50", "#f8c628"),
}
FRAME = "#4a2a1a"
CW, CH, COLS = 512, 96, 2
FONT = "C:/Windows/Fonts/georgiab.ttf"   # = signs.ts FONT; covers Turkish


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def main():
    places = json.load(open(os.path.join(ROOT, "public", "map", "city.json"), encoding="utf8"))["places"]
    rows = (len(places) + COLS - 1) // COLS
    img = Image.new("RGB", (CW * COLS, CH * rows), FRAME)
    d = ImageDraw.Draw(img)
    for k, p in enumerate(places):
        key = "mechanic" if p["kind"] in ("mechanic", "garage", "dealer") else (p["shop"] or "home")
        bg, bg2, ink = STYLE[key]
        x, y = (k % COLS) * CW, (k // COLS) * CH
        a, b = hexrgb(bg), hexrgb(bg2)
        for j in range(CH - 16):
            f = j / (CH - 17)
            d.line([(x + 8, y + 8 + j), (x + CW - 9, y + 8 + j)], fill=tuple(round(a[i] + (b[i] - a[i]) * f) for i in range(3)))
        d.rectangle([x + 14, y + 14, x + CW - 15, y + CH - 15], outline=(236, 222, 196), width=2)
        for cx in (x + 30, x + CW - 30):
            d.ellipse([cx - 6, y + CH / 2 - 6, cx + 6, y + CH / 2 + 6], fill=ink)
        name = p["name"][LANG].replace("i", "İ" if LANG == "tr" else "I").upper() if LANG == "tr" else p["name"][LANG].upper()
        size = 54
        while True:
            font = ImageFont.truetype(FONT, size)
            w = d.textlength(name, font=font)
            if w <= CW - 100 or size <= 22:
                break
            size -= 2
        d.text((x + CW / 2 + 2, y + CH / 2 + 6), name, font=font, fill=(40, 20, 10), anchor="mm")
        d.text((x + CW / 2, y + CH / 2 + 3), name, font=font, fill=ink, anchor="mm")
    out = os.path.join(ROOT, "assets", "raw", "map", "review", "city", "_sign_atlas.png")
    img.save(out)
    print("SIGN_ATLAS", out, img.size)


main()
