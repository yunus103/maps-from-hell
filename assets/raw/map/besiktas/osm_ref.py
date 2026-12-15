# OSM tracing reference for the Beşiktaş pilot (owner decision: OSM is a reference to trace over, not generated
# geometry). Reads osm/besiktas_osm.json (Overpass "out geom" dump of highway / building / coastline / park ways,
# untracked), projects it to local metres and writes osm/osm_local.json + osm/ref.png (raw, real scale) and
# osm/ref_game.png (the same data in game coordinates through TO_GAME, the projection the layout is traced over).
# Run: "<blender>/5.2/python/bin/python.exe" -I osm_ref.py
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from raster import Canvas  # noqa: E402

OSM = os.path.join(HERE, "osm")
LAT0, LON0 = 41.0425, 29.0050  # local origin, near the çarşı
KX = 111320.0 * math.cos(math.radians(LAT0))
KY = 110540.0

# Real local metres -> layout metres: real (x, y) -> (A*x + B*y + C, D*x + E*y + F). A UNIFORM scale (S3b): the S3
# pass squeezed x and y differently (0.33 / 0.45), which bent every angle and lost Beşiktaş. Half scale keeps the
# Dolmabahçe Camii -> Asariye crop near the old ~700 x 520 m footprint. layout_besiktas.py uses the same numbers.
SCALE, X0, Y0 = 0.5, -100.0, -130.0  # x' = 0.5 (x + 100), y' = 0.5 (y + 130)
TO_GAME = (SCALE, 0.0, -SCALE * X0, 0.0, SCALE, -SCALE * Y0)

MAJOR = {"motorway_link": 14, "primary": 14, "primary_link": 9, "secondary": 12, "secondary_link": 8,
         "tertiary": 10, "tertiary_link": 7, "residential": 7, "living_street": 6, "unclassified": 7,
         "service": 4, "pedestrian": 5, "construction": 6}
MINOR = {"footway": 1.5, "steps": 2.5, "path": 1.2, "cycleway": 1.5}
LABELS = ["Barbaros Bulvarı", "Çırağan Caddesi", "Dolmabahçe Caddesi", "Ihlamurdere Caddesi", "Ortabahçe Caddesi",
          "Süleyman Seba Caddesi", "Spor Caddesi", "Serencebey Yokuşu", "Beşiktaş Caddesi", "Şair Nedim Caddesi",
          "Hasfırın Caddesi", "Köyiçi Caddesi", "Yıldız Caddesi", "Akaretler", "Ihlamur Yıldız Caddesi",
          "Asariye Caddesi", "Türkali Köprü Sokağı", "Abbasağa", "Sinanpaşa", "Dolmabahçe Gazhane Caddesi",
          "Kadırgalar Caddesi", "Bayıldım Caddesi", "Meclis-i Mebusan Caddesi", "Mumcu Bakkal Sokağı",
          "Şehit Asım Caddesi", "Akmazçeşme Sokağı", "Selamlık Caddesi", "Akdoğan Sokağı", "Çitlenbik Sokağı",
          "Muhtar-ı Evvel Sokağı", "Vişnezade Cami Sokağı", "Hayrettin İskelesi Sokağı", "Cezayir Caddesi"]
SPOTS_REAL = {"stadium": (-877, -345), "mosque": (-824, -631), "saat_kulesi": (-727, -535)}  # OSM building centroids


def local(lat, lon):
    return ((lon - LON0) * KX, (lat - LAT0) * KY)


def to_game(p):
    a, b, c, d, e, f = TO_GAME
    return (a * p[0] + b * p[1] + c, d * p[0] + e * p[1] + f)


def load():
    raw = json.load(open(os.path.join(OSM, "besiktas_osm.json"), encoding="utf-8"))
    out = {"roads": [], "buildings": [], "coast": [], "parks": []}
    for el in raw["elements"]:
        if el.get("type") != "way" or "geometry" not in el:
            continue
        t = el.get("tags", {})
        pts = [tuple(round(v, 2) for v in local(g["lat"], g["lon"])) for g in el["geometry"]]
        if "highway" in t:
            out["roads"].append({"hw": t["highway"], "name": t.get("name", ""), "pts": pts,
                                 "oneway": t.get("oneway") == "yes", "tunnel": "tunnel" in t})
        elif "building" in t:
            out["buildings"].append(pts)
        elif t.get("natural") == "coastline":
            out["coast"].append(pts)
        elif t.get("leisure") in ("park", "stadium"):
            out["parks"].append({"kind": t["leisure"], "name": t.get("name", ""), "pts": pts})
    return out


def draw(data, cv, xf, width_k=1.0, label=True):
    for p in data["parks"]:
        cv.poly([xf(q) for q in p["pts"]], (0.80, 0.90, 0.74) if p["kind"] == "park" else (0.85, 0.80, 0.86))
    for b in data["buildings"]:
        cv.poly([xf(q) for q in b], (0.78, 0.76, 0.72))
    for c in data["coast"]:
        cv.line([xf(q) for q in c], 3 * width_k, (0.20, 0.45, 0.70), min_px=2)
    for r in data["roads"]:
        if r["hw"] in MINOR:
            cv.line([xf(q) for q in r["pts"]], MINOR[r["hw"]] * width_k, (0.55, 0.55, 0.60), 0.8)
    for r in sorted((r for r in data["roads"] if r["hw"] in MAJOR), key=lambda r: MAJOR[r["hw"]]):
        col = (0.55, 0.55, 0.55) if r["tunnel"] else (0.18, 0.18, 0.20) if MAJOR[r["hw"]] >= 10 else (0.35, 0.35, 0.38)
        cv.line([xf(q) for q in r["pts"]], MAJOR[r["hw"]] * width_k, col, min_px=1.5)
    if not label:
        return
    done = set()
    for r in data["roads"]:
        n = r["name"]
        if not n or n in done or not any(n.startswith(l.split()[0]) and l.split()[-1][:3] in n for l in LABELS):
            continue
        done.add(n)
        p = r["pts"][len(r["pts"]) // 2]
        cv.text(xf(p), n.replace(" Caddesi", " Cd").replace(" Sokağı", " Sk"), (0.6, 0.1, 0.1), 2, center=True)


def main():
    data = load()
    with open(os.path.join(OSM, "osm_local.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    xs = [p[0] for r in data["roads"] for p in r["pts"]]
    ys = [p[1] for r in data["roads"] for p in r["pts"]]
    cv = Canvas(-1000, -650, 1250, 1050, 3000)  # the pilot area (the dump runs further out along tunnels)
    cv.grid(100)
    draw(data, cv, lambda p: p)
    cv.scale_bar(200)
    cv.text(None, "BESIKTAS OSM REFERENCE (ODBL, OPENSTREETMAP CONTRIBUTORS) - LOCAL METRES, NORTH UP", (0, 0, 0), 3,
            px_offset=(30, 30))
    cv.save(os.path.join(OSM, "ref.png"))
    cg = Canvas(-420, -300, 420, 300, 2400)
    cg.grid(50)
    draw(data, cg, to_game, SCALE)
    for k, p in SPOTS_REAL.items():
        cg.disc(to_game(p), 6, (0.8, 0.1, 0.1))
        cg.text(to_game(p), k.upper(), (0.6, 0.1, 0.1), 2, px_offset=(8, 8))
    cg.scale_bar(100)
    cg.text(None, f"OSM IN GAME METRES (UNIFORM X {SCALE})", (0, 0, 0), 3, px_offset=(30, 30))
    cg.save(os.path.join(OSM, "ref_game.png"))
    print("roads", len(data["roads"]), "buildings", len(data["buildings"]), "extent",
          round(max(xs) - min(xs)), round(max(ys) - min(ys)))


if __name__ == "__main__":
    main()
