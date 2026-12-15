# Quick graph check for layout_besiktas (no Blender): degrees, crossings, grades, short edges, citygen warnings.
# Run: MAP_LAYOUT=besiktas python check_layout.py
import math
import os
import sys

os.environ.setdefault("MAP_LAYOUT", "besiktas")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blockout"))
import citygen as G  # noqa: E402

c = G.City()
L = G.L
print("nodes", len(c.nodes), "edges", len(c.edges))
for n, inc in enumerate(c.inc):
    if len(inc) < 2:
        print("DEGREE<2", c.names[n])
    if len(inc) >= 5:
        print("DEGREE>=5", c.names[n], len(inc))
for w in c.warnings:
    print("WARN", w)
pl = [[(*e.pos(s), e.z(s)) for s in e.samples(0, e.L)] for e in c.edges]


def inter(p, q, r, s):
    d1 = (q[0] - p[0], q[1] - p[1])
    d2 = (s[0] - r[0], s[1] - r[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9:
        return False
    w = (r[0] - p[0], r[1] - p[1])
    t = (w[0] * d2[1] - w[1] * d2[0]) / den
    u = (w[0] * d1[1] - w[1] * d1[0]) / den
    return 0.001 < t < 0.999 and 0.001 < u < 0.999


for i in range(len(c.edges)):
    for j in range(i + 1, len(c.edges)):
        ei, ej = c.edges[i], c.edges[j]
        if {ei.a, ei.b} & {ej.a, ej.b}:
            continue
        if any(inter(p, q, r, s) for p, q in zip(pl[i], pl[i][1:]) for r, s in zip(pl[j], pl[j][1:])):
            print("CROSS", c.names[ei.a], c.names[ei.b], "x", c.names[ej.a], c.names[ej.b])
lim = {"avenue": 0.085, "street": 0.12, "alley": 0.12}
for e in c.edges:
    g = e.max_grade()
    if g > lim[e.speed]:
        print(f"GRADE {c.names[e.a]}-{c.names[e.b]} {e.speed} {g * 100:.1f}% dz={abs(e.za - e.zb):.2f} L={e.L:.0f} "
              f"ra={e.ra:.1f} rb={e.rb:.1f}")
for e in c.edges:
    if G.in_water(e.pos(e.L / 2)) or G.in_water(e.pos(0)) or G.in_water(e.pos(e.L)):
        print("WATER", c.names[e.a], c.names[e.b])
xs = [p[0] for p in c.nodes]
ys = [p[1] for p in c.nodes]
print("bbox", round(max(xs) - min(xs)), "x", round(max(ys) - min(ys)), "z", min(p[2] for p in c.nodes), max(p[2] for p in c.nodes))

# Places / traps against the exporter's rules (approximate: citygen arc lengths and radii).
cand = {}
for k, (a, b, t, kinds, ftue) in enumerate(L.TRAPS):
    e = c.edge(a, b)
    if e.id in cand:
        print("TRAP dup edge", a, b)
    cand[e.id] = k
    for n in (e.a, e.b):
        if len(c.inc[n]) < 3:
            print("TRAP at degree-2 node", a, b, c.names[n])
ftue_e = c.edge(L.FTUE["spawn"]["from"], L.FTUE["spawn"]["to"]).id
sp_e = c.edge(L.SPAWN["from"], L.SPAWN["to"]).id
if ftue_e in cand or sp_e in cand:
    print("TRAP on a spawn street")
side_seen = {}
for k, (a, b, t, side, kind, shop, en, tr, *_) in enumerate(L.PLACES):
    e = c.edge(a, b)
    if c.nid[a] != e.a:
        t, side = 1 - t, -side
    bad = []
    if e.id in cand:
        bad.append("on trap")
    if e.id == ftue_e:
        bad.append("on ftue spawn street")
    if 0.40 <= t <= 0.46:
        bad.append("pole t")
    if t * e.L < e.ra + 4 or (1 - t) * e.L < e.rb + 4:
        lo, hi = (e.ra + 4) / e.L, 1 - (e.rb + 4) / e.L
        bad.append(f"near junction (ok t {lo:.2f}..{hi:.2f}, L={e.L:.0f})")
    for q in side_seen.get((e.id, side), []):
        if abs(q - t) * e.L < 20:
            bad.append("< 20 m from a neighbour")
    side_seen.setdefault((e.id, side), []).append(t)
    if bad:
        print("PLACE", k, en, a, b, bad)
print("places", len(L.PLACES), "traps", len(L.TRAPS), "ftue traps", sum(1 for t in L.TRAPS if t[4]))

# Width rule audit (S3b contract): one table row per street name (or unnamed edge), violations flagged.
rows = {}
bad = 0
for e in c.edges:
    need = L.width_min(e.one_way, e.speed, e.name) if hasattr(L, "width_min") else 0.0
    if e.width + 1e-6 < need:
        bad += 1
        print(f"WIDTH {c.names[e.a]}-{c.names[e.b]} '{e.name}' {e.width} m < {need} m")
    key = (e.name or f"(unnamed {c.names[e.a]}-{c.names[e.b]})", e.width, e.lanes, e.one_way)
    rows[key] = rows.get(key, 0) + 1
print(f"{'street':34s} {'width':>6s} {'lanes':>5s} {'oneWay':>6s} {'edges':>5s}")
for (n, w, ln, ow), k in sorted(rows.items()):
    print(f"{n[:34]:34s} {w:6.1f} {ln:5d} {str(ow):>6s} {k:5d}")
print("width violations", bad)
