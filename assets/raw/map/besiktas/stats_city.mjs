// Self-check over an exported city.json: counts, connectivity, extent, grades and shop -> home route lengths.
// Run: node assets/raw/map/besiktas/stats_city.mjs [public/map/besiktas/city.json]
import { readFileSync } from 'node:fs';

const map = JSON.parse(readFileSync(process.argv[2] ?? 'public/map/besiktas/city.json', 'utf8'));
const { nodes, edges, places, traps } = map;
const len = (pts) => pts.slice(1).reduce((s, p, i) => s + Math.hypot(p[0] - pts[i][0], p[2] - pts[i][2]), 0);
const L = edges.map((e) => len(e.pts));

const count = (xs) => xs.reduce((m, x) => ((m[x] = (m[x] ?? 0) + 1), m), {});
console.log('nodes', nodes.length, 'edges', edges.length, 'traps', traps.length, 'trapCount', map.trapCount, 'ftue traps', traps.filter((t) => t.ftue).length);
console.log('places by kind', count(places.map((p) => p.kind)));
console.log('shop tags', count(places.filter((p) => p.shop).map((p) => p.shop)));
console.log('edges by district', count(edges.map((e) => e.district)), 'by speed', count(edges.map((e) => e.speed)), 'one-way', edges.filter((e) => e.oneWay).length);
const deg = nodes.map(() => 0);
for (const e of edges) (deg[e.a]++, deg[e.b]++);
console.log('degree histogram', count(deg), 'roundabouts (>=5)', deg.filter((d) => d >= 5).length);
const xs = nodes.map((n) => n.x);
const zs = nodes.map((n) => n.z);
const ys = nodes.map((n) => n.y);
console.log(`extent ${(Math.max(...xs) - Math.min(...xs)).toFixed(0)} x ${(Math.max(...zs) - Math.min(...zs)).toFixed(0)} m, height ${Math.min(...ys)}..${Math.max(...ys)} m, street length ${L.reduce((a, b) => a + b, 0).toFixed(0)} m`);

let worst = [0, -1];
const avenue = [0, -1];
edges.forEach((e, i) => {
  for (let k = 1; k < e.pts.length; k++) {
    const p = e.pts[k - 1];
    const q = e.pts[k];
    const g = Math.abs(q[1] - p[1]) / Math.max(Math.hypot(q[0] - p[0], q[2] - p[2]), 1e-6);
    if (g > worst[0]) worst = [g, i];
    if (e.speed === 'avenue' && g > avenue[0]) avenue.splice(0, 2, g, i);
  }
});
console.log(`max grade ${(worst[0] * 100).toFixed(1)}% (E_${worst[1]}), avenues ${(avenue[0] * 100).toFixed(1)}% (E_${avenue[1]})`);

// Directed graph (oneWay: a -> b only); Dijkstra from a point on an edge.
const out = nodes.map(() => []);
edges.forEach((e, i) => {
  out[e.a].push([e.b, L[i]]);
  if (!e.oneWay) out[e.b].push([e.a, L[i]]);
});
function dijkstra(src) {
  const d = new Float64Array(nodes.length).fill(Infinity);
  const done = new Uint8Array(nodes.length);
  for (const [n, c] of src) d[n] = Math.min(d[n], c);
  for (;;) {
    let u = -1;
    for (let i = 0; i < nodes.length; i++) if (!done[i] && d[i] < Infinity && (u < 0 || d[i] < d[u])) u = i;
    if (u < 0) return d;
    done[u] = 1;
    for (const [v, c] of out[u]) if (d[u] + c < d[v]) d[v] = d[u] + c;
  }
}
const reachAll = dijkstra([[0, 0]]).every((x) => x < Infinity);
console.log('strongly connected (from node 0, one-way aware):', reachAll && nodes.every((_, i) => dijkstra([[i, 0]])[0] < Infinity));

function placeDist(p, q) {
  const e = edges[p.edge];
  const src = [[e.b, (1 - p.t) * L[p.edge]]];
  if (!e.oneWay) src.push([e.a, p.t * L[p.edge]]);
  const d = dijkstra(src);
  const f = edges[q.edge];
  let best = Math.min(d[f.a] + q.t * L[q.edge], f.oneWay ? Infinity : d[f.b] + (1 - q.t) * L[q.edge]);
  if (p.edge === q.edge && (!e.oneWay || q.t >= p.t)) best = Math.min(best, Math.abs(q.t - p.t) * L[p.edge]);
  return best;
}
const shops = places.filter((p) => p.kind === 'shop');
const homes = places.filter((p) => p.kind === 'home');
const legs = [];
for (const s of shops) for (const h of homes) legs.push(placeDist(s, h));
legs.sort((a, b) => a - b);
const q = (f) => legs[Math.min(legs.length - 1, Math.floor(f * legs.length))];
console.log(`shop -> home routes (${legs.length} pairs): min ${q(0).toFixed(0)} p25 ${q(0.25).toFixed(0)} median ${q(0.5).toFixed(0)} p75 ${q(0.75).toFixed(0)} max ${q(1).toFixed(0)} m; ` +
  `game 'far' slot band (p25..p60 per shop) ~${q(0.25).toFixed(0)}..${q(0.6).toFixed(0)} m; share in 600..1000 m: ${((legs.filter((x) => x >= 600 && x <= 1000).length / legs.length) * 100).toFixed(0)}%`);
