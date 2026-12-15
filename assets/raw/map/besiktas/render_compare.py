# Side-by-side review: the dressed top-down render (render_dressed.py "top": ortho 900 m, centre (-40, -10)) next to
# the OSM reference drawn through the same uniform projection (osm_ref.TO_GAME), same window, north up, with the
# layout's street centrelines over the OSM half. -> assets/raw/map/review/besiktas/s3b/compare_top.png
# Run: "<blender>/5.2/python/bin/python.exe" -I render_compare.py
import json
import os
import sys

import numpy as np
import OpenImageIO as oiio

os.environ["MAP_LAYOUT"] = "besiktas"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "blockout"))
import citygen as G  # noqa: E402
import osm_ref  # noqa: E402
from raster import Canvas  # noqa: E402

OUT = os.path.join(HERE, "..", "review", "besiktas", "s3b")
CX, CY, W, PX = -40.0, -10.0, 900.0, 1600


def main():
    top = oiio.ImageBuf(os.path.join(OUT, "dressed_top.png"))
    a = top.get_pixels(oiio.FLOAT)[:, :, :3]
    cv = Canvas(CX - W / 2, CY - W / 2, CX + W / 2, CY + W / 2, PX)
    data = json.load(open(os.path.join(HERE, "osm", "osm_local.json"), encoding="utf-8"))
    osm_ref.draw(data, cv, osm_ref.to_game, osm_ref.SCALE, label=True)
    cv.img[:] = cv.img * 0.6 + 0.4
    city = G.City()
    for e in city.edges:
        cv.line([e.pos(s) for s in e.samples(0, e.L)], 2.0, (0.85, 0.15, 0.1), 0.9, min_px=2)
    for k, (x, y, _) in G.L.SPOTS.items():
        cv.disc((x, y), 7, (0.1, 0.3, 0.9))
        cv.text((x, y), k.upper(), (0.1, 0.2, 0.7), 2, px_offset=(9, -6))
    cv.text(None, "OSM (UNIFORM X0.5) + S3B STREETS (RED)        |        DRESSED TOP", (0, 0, 0), 3, px_offset=(20, 20))
    b = cv.img[:, :, :3] if cv.img.shape[0] == a.shape[0] else None
    if b is None:
        raise SystemExit(f"size mismatch {cv.img.shape} vs {a.shape}")
    both = np.concatenate([b, a], axis=1).astype(np.float32)
    spec = oiio.ImageSpec(both.shape[1], both.shape[0], 3, oiio.UINT8)
    o = oiio.ImageBuf(spec)
    o.set_pixels(oiio.ROI(0, both.shape[1], 0, both.shape[0]), both)
    path = os.path.join(OUT, "compare_top.png")
    o.write(path)
    print("wrote", os.path.normpath(path))


if __name__ == "__main__":
    main()
