# Top-down review of the Beşiktaş blockout over the OSM reference: streets coloured by district, building lots,
# places (shop red / home blue / mechanic-garage-dealer purple), trap candidates (FTUE ones ringed), landmarks and
# seams. Writes assets/raw/map/review/besiktas/blockout_top.png, and blockout_streets.png: the street pattern alone
# (no OSM underlay, no lots). No Blender scene needed (citygen is pure Python).
# Run: "<blender>/5.2/python/bin/python.exe" -I render_review.py   (osm/osm_local.json from osm_ref.py, optional)
import json
import os
import sys

os.environ["MAP_LAYOUT"] = "besiktas"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "blockout"))
import citygen as G  # noqa: E402
import osm_ref  # noqa: E402
from raster import Canvas  # noqa: E402

L = G.L
OUT = os.path.join(HERE, "..", "review", "besiktas", "s3b")
DCOL = {"meydan": (0.85, 0.55, 0.10), "carsi": (0.75, 0.20, 0.20), "sahil": (0.15, 0.45, 0.75),
        "mahalle": (0.30, 0.55, 0.25), "sanayi": (0.45, 0.35, 0.60)}
KCOL = {"shop": (0.85, 0.10, 0.10), "home": (0.10, 0.25, 0.85)}


def render(city, ex, full, path):
    cv = Canvas(-500, -330, 420, 300, 3000)
    osm = os.path.join(HERE, "osm", "osm_local.json")
    if full and os.path.exists(osm):
        data = json.load(open(osm, encoding="utf-8"))
        osm_ref.draw(data, cv, osm_ref.to_game, osm_ref.SCALE, label=False)
        cv.img[:] = cv.img * 0.45 + 0.55  # fade the reference
    cv.grid(50, (0.85, 0.85, 0.85))
    cv.poly(G.WATER, (0.62, 0.78, 0.90), 0.8)
    for k in L.KEEP_OUT:
        cv.poly(k, (0.75, 0.88, 0.70), 0.5)
    for base, _, zt, d in ex["lots"] if full else []:
        cv.poly(base, (0.55, 0.53, 0.50), 0.55)
    for e in city.edges:
        line = [e.pos(s) for s in e.samples(0, e.L)]
        cv.line(line, e.width, DCOL[e.district], 0.9)
        if e.one_way:
            m = e.pos(e.L * 0.55)
            t = e.tan(e.L * 0.55)
            cv.line([G.add(m, G.mul(t, -4)), G.add(m, G.mul(t, 4))], 1.2, (1, 1, 1))
            cv.disc(G.add(m, G.mul(t, 4)), 4, (1, 1, 1))
    for i, (x, y, z) in enumerate(city.nodes):
        cv.disc((x, y), city.radius[i] * cv.s * 0.5, (0.25, 0.25, 0.25), 0.6)
        cv.text((x, y), f"{city.names[i]} {z:g}", (0.15, 0.15, 0.15), 1, (1, 1, 1), px_offset=(5, 4))
    for a, b, t, kinds, ftue in L.TRAPS:
        e = city.edge(a, b)
        if city.nid[a] != e.a:
            t = 1 - t
        p = e.pos(t * e.L)
        if ftue:
            cv.disc(p, 9, (1.0, 0.85, 0.0))
        cv.line([(p[0] - 4, p[1] - 4), (p[0] + 4, p[1] + 4)], 2.2, (0, 0, 0))
        cv.line([(p[0] - 4, p[1] + 4), (p[0] + 4, p[1] - 4)], 2.2, (0, 0, 0))
        cv.text(p, kinds[0][:4], (0, 0, 0), 1, (1, 1, 0.6), px_offset=(6, -10))
    for i, (a, b, t, side, kind, shop, en, tr, *_) in enumerate(L.PLACES):
        e = city.edge(a, b)
        if city.nid[a] != e.a:
            t, side = 1 - t, -side
        p = e.pos(t * e.L)
        p = G.add(p, G.mul(G.left(e.tan(t * e.L)), side * (e.h + 3)))
        cv.disc(p, 6, KCOL.get(kind, (0.55, 0.15, 0.70)))
        if kind != "home":
            cv.text(p, tr, (0.5, 0.0, 0.0) if kind == "shop" else (0.4, 0.0, 0.5), 1, (1, 1, 1), px_offset=(8, -4))
    for kind, x, y in L.LANDMARKS:
        cv.disc((x, y), 7, (0, 0, 0))
        cv.text((x, y), kind.replace("_", " "), (0, 0, 0), 2, (1, 1, 1), px_offset=(10, -6))
    for name, (n, d) in L.SEAMS.items():
        x, y, _ = L.NODES[n]
        cv.line([(x, y), (x + d[0] * 30, y + d[1] * 30)], 8, (0.95, 0.45, 0.0))
    ys = 40
    for d, col in DCOL.items():
        cv.img[ys:ys + 16, 30:60] = col
        cv.text(None, f"{d} - {L.DISTRICTS[d][1]}", (0, 0, 0), 2, (1, 1, 1), px_offset=(70, ys))
        ys += 26
    cv.text(None, f"BESIKTAS BLOCKOUT: {len(city.nodes)} NODES, {len(city.edges)} EDGES, {len(L.PLACES)} PLACES, "
            f"{len(L.TRAPS)} TRAP CANDIDATES (YELLOW = FTUE). NODE LABEL = NAME Z", (0, 0, 0), 2, (1, 1, 1),
            px_offset=(30, 12))
    cv.scale_bar(100)
    cv.save(path)
    print("wrote", os.path.normpath(path))


def main():
    city, _, ex = G.build()
    os.makedirs(OUT, exist_ok=True)
    render(city, ex, True, os.path.join(OUT, "blockout_top.png"))
    render(city, ex, False, os.path.join(OUT, "blockout_streets.png"))


if __name__ == "__main__":
    main()
