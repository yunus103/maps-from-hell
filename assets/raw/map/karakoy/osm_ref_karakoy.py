# OSM tracing reference for Karaköy–Galata (same projection as besiktas/osm_ref.py: OSM is a reference to trace
# over, not generated geometry). Reads osm/karakoy_osm.json (Overpass "out geom" of highway / building / coastline /
# park / water / pier / tram ways, untracked) and writes, all in osm/:
#   ref_game.png   the data in game metres (TO_GAME), unshifted: Kabataş, Fındıklı and the district where they really are
#   ref_shift.png  the district shifted by SHIFT toward Beşiktaş (the frame layout_karakoy.py is traced in)
#   streets.txt    named streets as simplified polylines in shifted game metres (for reading node coordinates)
# Run: "<blender>/5.2/python/bin/python.exe" -I osm_ref_karakoy.py
import json
import math
import os
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "besiktas"))
from raster import Canvas  # noqa: E402

OSM = os.path.join(HERE, "osm")
LAT0, LON0 = 41.0425, 29.0050
KX = 111320.0 * math.cos(math.radians(LAT0))
KY = 110540.0
SCALE, X0, Y0 = 0.5, -100.0, -130.0
SHIFT = (200.0, 200.0)  # layout_karakoy.SHIFT: the district block moves toward Beşiktaş so the link is ~370 m

MAJOR = {"motorway_link": 14, "trunk": 14, "trunk_link": 9, "primary": 14, "primary_link": 9, "secondary": 12,
         "secondary_link": 8, "tertiary": 10, "tertiary_link": 7, "residential": 7, "living_street": 6,
         "unclassified": 7, "service": 4, "pedestrian": 5, "construction": 6}
MINOR = {"footway": 1.5, "steps": 2.5, "path": 1.2, "cycleway": 1.5}
SPOTS_REAL = {}


def local(lat, lon):
    return ((lon - LON0) * KX, (lat - LAT0) * KY)


def to_game(p, shift=(0.0, 0.0)):
    return (SCALE * (p[0] - X0) + shift[0], SCALE * (p[1] - Y0) + shift[1])


def ascii_(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).replace("ı", "i")


def load():
    raw = json.load(open(os.path.join(OSM, "karakoy_osm.json"), encoding="utf-8"))
    out = {"roads": [], "buildings": [], "coast": [], "parks": [], "water": [], "piers": [], "tram": []}
    for el in raw["elements"]:
        if el.get("type") != "way" or "geometry" not in el:
            continue
        t = el.get("tags", {})
        pts = [tuple(round(v, 2) for v in local(g["lat"], g["lon"])) for g in el["geometry"]]
        if "highway" in t:
            out["roads"].append({"hw": t["highway"], "name": t.get("name", ""), "pts": pts,
                                 "oneway": t.get("oneway") == "yes", "tunnel": "tunnel" in t,
                                 "bridge": "bridge" in t, "lanes": t.get("lanes", "")})
        elif t.get("railway") == "tram":
            out["tram"].append(pts)
        elif "building" in t:
            out["buildings"].append({"name": t.get("name", ""), "pts": pts, "b": t["building"],
                                     "amenity": t.get("amenity", "")})
        elif t.get("natural") == "coastline":
            out["coast"].append(pts)
        elif t.get("natural") == "water":
            out["water"].append(pts)
        elif t.get("man_made") in ("pier", "bridge"):
            out["piers"].append({"kind": t["man_made"], "name": t.get("name", ""), "pts": pts})
        elif t.get("leisure"):
            out["parks"].append({"kind": t["leisure"], "name": t.get("name", ""), "pts": pts})
    return out


def draw(data, cv, xf, width_k=SCALE):
    for p in data["parks"]:
        cv.poly([xf(q) for q in p["pts"]], (0.80, 0.90, 0.74))
    for w in data["water"]:
        cv.poly([xf(q) for q in w], (0.70, 0.82, 0.92))
    for b in data["buildings"]:
        col = (0.62, 0.55, 0.70) if b["b"] in ("mosque",) or b["amenity"] == "place_of_worship" else (0.78, 0.76, 0.72)
        cv.poly([xf(q) for q in b["pts"]], col)
    for p in data["piers"]:
        cv.poly([xf(q) for q in p["pts"]], (0.60, 0.50, 0.40)) if p["pts"][0] == p["pts"][-1] else \
            cv.line([xf(q) for q in p["pts"]], 6 * width_k, (0.60, 0.50, 0.40))
    for c in data["coast"]:
        cv.line([xf(q) for q in c], 3 * width_k, (0.20, 0.45, 0.70), min_px=2)
    for r in data["roads"]:
        if r["hw"] in MINOR:
            col = (0.75, 0.35, 0.15) if r["hw"] == "steps" else (0.55, 0.55, 0.60)
            cv.line([xf(q) for q in r["pts"]], MINOR[r["hw"]] * width_k * 2, col, 0.8)
    for t in data["tram"]:
        cv.line([xf(q) for q in t], 2 * width_k, (0.1, 0.6, 0.2), min_px=1.5)
    for r in sorted((r for r in data["roads"] if r["hw"] in MAJOR), key=lambda r: MAJOR[r["hw"]]):
        col = (0.55, 0.55, 0.55) if r["tunnel"] else (0.18, 0.18, 0.20) if MAJOR[r["hw"]] >= 10 else (0.35, 0.35, 0.38)
        if r["bridge"]:
            col = (0.6, 0.15, 0.15)
        cv.line([xf(q) for q in r["pts"]], MAJOR[r["hw"]] * width_k, col, min_px=1.5)
    done = set()
    for r in data["roads"]:
        n = r["name"]
        if not n or n in done or r["hw"] not in MAJOR:
            continue
        done.add(n)
        p = r["pts"][len(r["pts"]) // 2]
        cv.text(xf(p), ascii_(n).replace(" Caddesi", " CD").replace(" Sokagi", " SK").upper(), (0.6, 0.1, 0.1), 1,
                center=True)
    for b in data["buildings"]:
        if b["name"]:
            c = (sum(q[0] for q in b["pts"]) / len(b["pts"]), sum(q[1] for q in b["pts"]) / len(b["pts"]))
            cv.text(xf(c), ascii_(b["name"]).upper()[:28], (0.1, 0.1, 0.5), 1, center=True)


def simplify(pts, tol):
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1e-9
    best, k = -1, 0
    for i, p in enumerate(pts[1:-1], 1):
        d = abs(dx * (a[1] - p[1]) - dy * (a[0] - p[0])) / L
        if d > best:
            best, k = d, i
    if best <= tol:
        return [a, b]
    return simplify(pts[:k + 1], tol)[:-1] + simplify(pts[k:], tol)


def main():
    data = load()
    with open(os.path.join(OSM, "osm_local.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    g0 = lambda p: to_game(p)  # noqa: E731
    cg = Canvas(-1450, -1150, -300, -200, 3400)
    cg.grid(50)
    draw(data, cg, g0)
    cg.disc((-400, -280), 8, (0.9, 0.1, 0.1))
    cg.text((-400, -280), "D0 BESIKTAS SEAM", (0.6, 0.1, 0.1), 2, px_offset=(8, 8))
    cg.scale_bar(100)
    cg.text(None, f"KARAKOY OSM IN GAME METRES (UNIFORM X {SCALE}), UNSHIFTED", (0, 0, 0), 3, px_offset=(30, 30))
    cg.save(os.path.join(OSM, "ref_game.png"))
    gs = lambda p: to_game(p, SHIFT)  # noqa: E731
    cs = Canvas(-1250, -950, -350, -250, 3600)
    cs.grid(25)
    draw(data, cs, gs)
    cs.disc((-400, -280), 8, (0.9, 0.1, 0.1))
    cs.text((-400, -280), "D0", (0.6, 0.1, 0.1), 2, px_offset=(8, 8))
    cs.scale_bar(100)
    cs.text(None, f"KARAKOY OSM IN GAME METRES, DISTRICT SHIFTED {SHIFT}", (0, 0, 0), 3, px_offset=(30, 30))
    cs.save(os.path.join(OSM, "ref_shift.png"))
    lines = []
    for r in data["roads"]:
        if r["hw"] not in MAJOR and r["hw"] != "steps":
            continue
        pts = [tuple(round(v) for v in gs(p)) for p in simplify(r["pts"], 4.0)]
        if not (-1300 < pts[0][0] < -300 and -1000 < pts[0][1] < -200):
            continue
        lines.append(f"{r['name'] or '-'} | {r['hw']}{' ow' if r['oneway'] else ''}{' br' if r['bridge'] else ''}"
                     f"{' tun' if r['tunnel'] else ''} | {pts}")
    for b in data["buildings"]:
        if b["name"]:
            c = gs((sum(q[0] for q in b["pts"]) / len(b["pts"]), sum(q[1] for q in b["pts"]) / len(b["pts"])))
            lines.append(f"BLD {b['name']} | {b['b']} | ({round(c[0])}, {round(c[1])})")
    for c in data["coast"]:
        lines.append(f"COAST | {[tuple(round(v) for v in gs(p)) for p in simplify(c, 3.0)]}")
    for p in data["piers"]:
        lines.append(f"PIER {p['name']} | {p['kind']} | {[tuple(round(v) for v in gs(q)) for q in simplify(p['pts'], 2.0)]}")
    lines.sort()
    with open(os.path.join(OSM, "streets.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("roads", len(data["roads"]), "buildings", len(data["buildings"]), "lines", len(lines))


if __name__ == "__main__":
    main()
