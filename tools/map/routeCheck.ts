// Parity check and benchmark for roadGraph.ts routing (on-demand Dijkstra) and locate()/nearestNode() (XZ grid)
// against brute-force references (Floyd-Warshall, full scans), and for trafficPaths.ts route() (heap Dijkstra)
// against the old linear-scan version.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/map/routeCheck.ts')).run();await s.close()})"
import { readFileSync } from 'node:fs';
import type { RoadEdge, RoadPos } from '../../src/game/types';
import type { MapData } from '../../src/world/mapData';
import { createRoadGraph, type WorldGraph } from '../../src/world/roadGraph';
import { CLASS_SPEED, createLanes, type Lanes } from '../../src/world/trafficPaths';

let seed = 12345;
const rand = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);

function floyd(g: WorldGraph): Float64Array {
  const n = g.nodes.length;
  const D = new Float64Array(n * n).fill(Infinity);
  for (let i = 0; i < n; i++) D[i * n + i] = 0;
  for (const e of g.edges) if (!e.fake && e.length < D[e.a * n + e.b]) D[e.a * n + e.b] = D[e.b * n + e.a] = e.length;
  for (let k = 0; k < n; k++) {
    for (let i = 0; i < n; i++) {
      const ik = D[i * n + k];
      if (ik === Infinity) continue;
      for (let j = 0; j < n; j++) if (ik + D[k * n + j] < D[i * n + j]) D[i * n + j] = ik + D[k * n + j];
    }
  }
  return D;
}

// The pre-grid locate()/nearestNode(), verbatim apart from the closure variables.
function bruteLocate(g: WorldGraph, sidewalk: number, bounds: number[][], x: number, z: number): RoadPos {
  let node = -1;
  let best = Infinity;
  for (const nd of g.nodes) {
    const d = Math.sqrt((x - nd.x) ** 2 + (z - nd.z) ** 2) - nd.radius;
    if (d <= sidewalk && d < best) [node, best] = [nd.id, d];
  }
  if (node >= 0) return { kind: 'node', node };
  let edge = -1;
  let t = 0;
  best = Infinity;
  for (const e of g.edges) {
    const b = bounds[e.id];
    if (x < b[0] || x > b[1] || z < b[2] || z > b[3]) continue;
    const p = project(e, x, z);
    if (p.d <= e.width / 2 + sidewalk && p.d < best) [edge, t, best] = [e.id, p.s / e.length, p.d];
  }
  return edge >= 0 ? { kind: 'edge', edge, t } : { kind: 'off' };
}
function project(e: RoadEdge, x: number, z: number) {
  const r = { s: 0, d: Infinity };
  for (let i = 1; i < e.pts.length; i++) {
    const p = e.pts[i - 1], q = e.pts[i];
    const dx = q[0] - p[0], dz = q[2] - p[2];
    const l2 = dx * dx + dz * dz;
    const u = l2 > 0 ? Math.min(Math.max(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0), 1) : 0;
    const d = Math.sqrt((p[0] + dx * u - x) ** 2 + (p[2] + dz * u - z) ** 2);
    if (d < r.d) [r.d, r.s] = [d, e.cum[i - 1] + u * (e.cum[i] - e.cum[i - 1])];
  }
  return r;
}
function bruteNearest(g: WorldGraph, x: number, z: number) {
  let best = 0;
  let bestD = Infinity;
  for (const nd of g.nodes) {
    const d = (nd.x - x) ** 2 + (nd.z - z) ** 2;
    if (d < bestD) [best, bestD] = [nd.id, d];
  }
  return best;
}
function edgeBounds(g: WorldGraph, sidewalk: number) {
  return g.edges.map((e) => {
    const r = e.width / 2 + sidewalk;
    const xs = e.pts.map((p) => p[0]);
    const zs = e.pts.map((p) => p[2]);
    return [Math.min(...xs) - r, Math.max(...xs) + r, Math.min(...zs) - r, Math.max(...zs) + r];
  });
}
function extent(g: WorldGraph, pad: number) {
  const xs = g.nodes.map((n) => n.x), zs = g.nodes.map((n) => n.z);
  return [Math.min(...xs) - pad, Math.max(...xs) + pad, Math.min(...zs) - pad, Math.max(...zs) + pad];
}
const samePos = (a: RoadPos, b: RoadPos) =>
  a.kind === b.kind && (a.kind !== 'node' || a.node === (b as typeof a).node) &&
  (a.kind !== 'edge' || (a.edge === (b as typeof a).edge && a.t === (b as typeof a).t));

function parity(map: MapData) {
  const g = createRoadGraph(map);
  const n = g.nodes.length;
  let worst = 0, pairs = 0;
  for (let set = 0; set < 8; set++) {
    for (const e of g.edges) e.fake = set > 0 && rand() < 0.08 * set; // set 0: no fakes; later sets cut more
    g.refresh();
    const D = floyd(g);
    // Shuffled query order so cache hits on a, on b and cold trees all occur.
    const order = Array.from({ length: n * n }, (_, i) => i).sort(() => rand() - 0.5);
    for (const k of order) {
      const a = Math.floor(k / n), b = k % n;
      const want = D[k], got = g.dist(a, b);
      const err = want === Infinity || got === Infinity ? (want === got ? 0 : Infinity) : Math.abs(want - got);
      worst = Math.max(worst, err);
      pairs++;
    }
  }
  for (const e of g.edges) e.fake = false;
  g.refresh();
  const bounds = edgeBounds(g, map.sidewalk);
  const [x0, x1, z0, z1] = extent(g, 150);
  let locBad = 0, nnBad = 0, kinds = { node: 0, edge: 0, off: 0 };
  const POINTS = 20000;
  for (let i = 0; i < POINTS; i++) {
    const x = x0 + rand() * (x1 - x0), z = z0 + rand() * (z1 - z0);
    const a = g.locate(x, z), b = bruteLocate(g, map.sidewalk, bounds, x, z);
    kinds[a.kind]++;
    if (!samePos(a, b)) locBad++;
    if (g.nearestNode(x, z) !== bruteNearest(g, x, z)) nnBad++;
  }
  // Exact node centres and disc rims hit the tie / boundary cases.
  for (const nd of g.nodes) {
    for (const [x, z] of [[nd.x, nd.z], [nd.x + nd.radius + map.sidewalk, nd.z], [nd.x, nd.z - nd.radius - map.sidewalk]]) {
      if (!samePos(g.locate(x, z), bruteLocate(g, map.sidewalk, bounds, x, z))) locBad++;
      if (g.nearestNode(x, z) !== bruteNearest(g, x, z)) nnBad++;
    }
  }
  console.log(`parity city.json (${n} nodes, ${g.edges.length} edges): ${pairs} dist pairs over 8 fake sets, max err ${worst}`);
  console.log(`  locate mismatches ${locBad}, nearestNode mismatches ${nnBad} (${POINTS} random + ${n * 3} edge-case points; random kinds ${JSON.stringify(kinds)})`);
  return worst <= 1e-9 && locBad === 0 && nnBad === 0;
}

// 25 x 20 jittered grid, ~10% of streets dropped, a bent midpoint per street.
function synthetic(): MapData {
  const W = 25, H = 20, S = 80;
  const nodes: MapData['nodes'] = [];
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) nodes.push({ x: i * S + (rand() - 0.5) * 30, y: 0, z: j * S + (rand() - 0.5) * 30, radius: 8 });
  const edges: MapData['edges'] = [];
  const add = (a: number, b: number) => {
    if (rand() < 0.11) return;
    const p = nodes[a], q = nodes[b];
    const mid: [number, number, number] = [(p.x + q.x) / 2 + (rand() - 0.5) * 10, 0, (p.z + q.z) / 2 + (rand() - 0.5) * 10];
    edges.push({ a, b, pts: [[p.x, 0, p.z], mid, [q.x, 0, q.z]], width: 10 + rand() * 4, lanes: 2, oneWay: rand() < 0.1, speed: (['alley', 'street', 'avenue'] as const)[Math.floor(rand() * 3)], district: 'x' as never });
  };
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
    if (i + 1 < W) add(j * W + i, j * W + i + 1);
    if (j + 1 < H) add(j * W + i, (j + 1) * W + i);
  }
  const places: MapData['places'] = Array.from({ length: 60 }, () => ({
    edge: Math.floor(rand() * edges.length), t: rand(), side: 1, kind: 'shop', shop: null, name: { en: '', tr: '' } as never,
  }));
  return { sidewalk: 3, nodes, edges, places, spawn: { x: 0, z: 0, heading: 0 }, ftue: {} } as unknown as MapData;
}

const time = (f: () => void) => {
  const t = performance.now();
  f();
  return performance.now() - t;
};

function bench() {
  const map = synthetic();
  const g = createRoadGraph(map);
  const n = g.nodes.length;
  const ms = (v: number) => v.toFixed(3);
  console.log(`bench synthetic: ${n} nodes, ${g.edges.length} edges`);
  console.log(`  old Floyd-Warshall refresh: ${ms(time(() => floyd(g)))} ms`);
  for (let i = 0; i < 50; i++) g.dist(Math.floor(rand() * n), Math.floor(rand() * n)); // JIT warm-up
  console.log(`  refresh(): ${ms(time(() => g.refresh()))} ms`);
  console.log(`  first dist (cold tree): ${ms(time(() => g.dist(3, 400)))} ms`);
  let cold = 0;
  const COLD = 200;
  for (let i = 0; i < COLD; i++) {
    g.refresh();
    cold += time(() => g.dist(Math.floor(rand() * n), Math.floor(rand() * n)));
  }
  console.log(`  cold dist avg over ${COLD}: ${ms(cold / COLD)} ms`);
  const WARM = 100000;
  const qa = Array.from({ length: WARM }, () => Math.floor(rand() * n));
  const warm = time(() => {
    for (let i = 0; i < WARM; i++) g.dist(qa[i], 400);
  });
  console.log(`  warm dist: ${ms((warm / WARM) * 1000)} us/query`);

  // Navigator-like: each frame ~6 distToPlace to the current target from different nodes + 1 placeDist; the
  // target changes every 300 frames (new order), and refresh() runs every 3000 frames (new trap layout).
  g.refresh();
  const FRAMES = 6000;
  let total = 0, worst = 0, place = g.places[0], other = g.places[1];
  for (let f = 0; f < FRAMES; f++) {
    if (f % 300 === 0) [place, other] = [g.places[Math.floor(rand() * g.places.length)], g.places[Math.floor(rand() * g.places.length)]];
    if (f % 3000 === 0) g.refresh();
    const t = time(() => {
      for (let i = 0; i < 6; i++) g.distToPlace(Math.floor(rand() * n), place);
      g.placeDist(other, place);
    });
    total += t;
    worst = Math.max(worst, t);
  }
  console.log(`  navigator pattern: avg ${ms(total / FRAMES)} ms/frame, worst ${ms(worst)} ms/frame (${FRAMES} frames)`);

  const bounds = edgeBounds(g, map.sidewalk);
  const [x0, x1, z0, z1] = extent(g, 40);
  const P = 5000;
  const pts = Array.from({ length: P }, () => [x0 + rand() * (x1 - x0), z0 + rand() * (z1 - z0)]);
  for (const [x, z] of pts) (g.locate(x, z), bruteLocate(g, map.sidewalk, bounds, x, z), g.nearestNode(x, z), bruteNearest(g, x, z));
  let bad = 0;
  for (const [x, z] of pts) if (!samePos(g.locate(x, z), bruteLocate(g, map.sidewalk, bounds, x, z)) || g.nearestNode(x, z) !== bruteNearest(g, x, z)) bad++;
  const tb = time(() => { for (const [x, z] of pts) bruteLocate(g, map.sidewalk, bounds, x, z); });
  const tg = time(() => { for (const [x, z] of pts) g.locate(x, z); });
  const nb = time(() => { for (const [x, z] of pts) bruteNearest(g, x, z); });
  const ng = time(() => { for (const [x, z] of pts) g.nearestNode(x, z); });
  console.log(`  locate x${P}: brute ${ms(tb)} ms, grid ${ms(tg)} ms; nearestNode x${P}: brute ${ms(nb)} ms, grid ${ms(ng)} ms; mismatches ${bad}`);
  return bad === 0;
}

// The pre-heap trafficPaths route(), verbatim apart from the closure variables.
function oldRoute(g: WorldGraph, L: Lanes, from: number, ban: number, goal: number, big: boolean, out: number[]): boolean {
  const { nodes, edges } = g;
  const n = nodes.length;
  const cost = new Float64Array(n).fill(Infinity);
  const via = new Int32Array(n).fill(-1);
  const done = new Uint8Array(n);
  cost[from] = 0;
  for (;;) {
    let u = -1;
    for (let i = 0; i < n; i++) if (!done[i] && cost[i] < Infinity && (u < 0 || cost[i] < cost[u])) u = i;
    if (u < 0) return false;
    if (u === goal) break;
    done[u] = 1;
    for (const id of nodes[u].edges) {
      if ((u === from && id === ban) || !L.usable(id) || !L.legal(id, u) || (big && edges[id].speed === 'alley')) continue;
      const e = edges[id];
      const v = e.a === u ? e.b : e.a;
      const c = cost[u] + e.length / CLASS_SPEED[e.speed] + 1.5; // TURN_COST
      if (c < cost[v]) {
        cost[v] = c;
        via[v] = id;
      }
    }
  }
  out.length = 0;
  for (let v = goal; v !== from; ) {
    const id = via[v];
    out.push(id);
    v = edges[id].a === v ? edges[id].b : edges[id].a;
  }
  out.reverse();
  return out.length > 0;
}

// Random from/goal/ban/big queries over several fake-edge sets; returns mismatching queries.
function routeParity(g: WorldGraph, L: Lanes, queries: number) {
  const n = g.nodes.length;
  const a: number[] = [], b: number[] = [];
  let bad = 0, found = 0;
  for (let set = 0; set < 6; set++) {
    for (const e of g.edges) e.fake = set > 0 && rand() < 0.06 * set;
    for (let q = 0; q < queries; q++) {
      const from = Math.floor(rand() * n), goal = rand() < 0.03 ? from : Math.floor(rand() * n);
      const es = g.nodes[from].edges;
      const ban = rand() < 0.5 && es.length ? es[Math.floor(rand() * es.length)] : -1;
      const big = rand() < 0.3;
      const ra = L.route(from, ban, goal, big, a), rb = oldRoute(g, L, from, ban, goal, big, b);
      if (ra) found++;
      if (ra !== rb || (ra && (a.length !== b.length || a.some((id, i) => id !== b[i])))) bad++;
    }
  }
  for (const e of g.edges) e.fake = false;
  return { bad, found, total: queries * 6 };
}

function trafficRoutes(map: MapData) {
  const g = createRoadGraph(map);
  const r = routeParity(g, createLanes(g), 5000);
  console.log(`traffic route parity city.json: ${r.total} queries over 6 fake sets (${r.found} found a route), mismatches ${r.bad}`);
  const sg = createRoadGraph(synthetic());
  const L = createLanes(sg);
  const r2 = routeParity(sg, L, 1000);
  console.log(`traffic route parity synthetic: ${r2.total} queries (${r2.found} found a route), mismatches ${r2.bad}`);
  const n = sg.nodes.length, Q = 2000, out: number[] = [];
  const qs = Array.from({ length: Q }, () => [Math.floor(rand() * n), Math.floor(rand() * n)]);
  for (const [f, t] of qs) (L.route(f, -1, t, false, out), oldRoute(sg, L, f, -1, t, false, out)); // JIT warm-up
  const tNew = time(() => { for (const [f, t] of qs) L.route(f, -1, t, false, out); });
  const tOld = time(() => { for (const [f, t] of qs) oldRoute(sg, L, f, -1, t, false, out); });
  console.log(`  route() x${Q} on ${n} nodes / ${sg.edges.length} edges: old ${(tOld / Q).toFixed(4)} ms/call, heap ${(tNew / Q).toFixed(4)} ms/call`);
  return r.bad === 0 && r2.bad === 0;
}

export function run() {
  const map: MapData = JSON.parse(readFileSync(process.env.MAP_JSON ?? 'public/map/city.json', 'utf8'));
  const p = parity(map);
  const t = trafficRoutes(map);
  const ok = bench() && p && t;
  console.log(ok ? 'OK' : 'FAIL');
  if (!ok) process.exitCode = 1;
}
