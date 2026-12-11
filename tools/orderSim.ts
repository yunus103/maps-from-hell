// Board balance check on real trap layouts: route lengths, time budgets, fares, repeats and a rough orders-per-shift.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/orderSim.ts')).run();await s.close()})"
import { readFileSync } from 'node:fs';
import { MAP_FILE, createRoadGraph, type WorldGraph } from '../src/world/roadGraph';
import { BASE_MODIFIERS } from '../src/game/types';
import { carPos, legSeconds, makeOffers, routeLeg } from '../src/game/orders';
import { seededRandom } from '../src/game/shift';

const SHIFT_SECONDS = 780;
const STOP_AND_HOLD = 6; // s per order: stopping in two zones plus the result hold
const DRIVER_SPEED_MUL = 1.15; // a decent driver beats the budget's average speed a bit

// Same rules as world/traps.ts reroll (without the set pieces): shuffled candidates, every node keeps two true
// streets and the map stays connected.
function applyLayout(graph: WorldGraph, seed: number) {
  const rand = seededRandom(seed);
  const edges = graph.map.traps.map((c) => graph.edges[c.edge]);
  for (const e of edges) e.fake = false;
  const order = edges.map((_, i) => i).sort(() => rand() - 0.5);
  const fake = new Set<number>();
  const ok = () => {
    if (graph.nodes.some((n) => n.edges.filter((id) => !fake.has(id)).length < 2)) return false;
    const seen = new Set([0]);
    const stack = [0];
    while (stack.length) {
      const n = stack.pop()!;
      for (const id of graph.nodes[n].edges) {
        const o = graph.other(id, n);
        if (!fake.has(id) && !seen.has(o)) seen.add(o), stack.push(o);
      }
    }
    return seen.size === graph.nodes.length;
  };
  for (const i of order) {
    if (fake.size >= graph.map.trapCount) break;
    fake.add(edges[i].id);
    if (!ok()) fake.delete(edges[i].id);
  }
  for (const id of fake) graph.edges[id].fake = true;
  graph.refresh();
}

export async function run() {
  const graph = createRoadGraph(JSON.parse(readFileSync(`public/${MAP_FILE}`, 'utf8')));
  const rand = seededRandom(7);
  const rows: { kind: string; len: number; t: number; fare: number; tip: number }[] = [];
  let dupShops = 0;
  let shortBoards = 0;
  let shifts = 0;
  let ordersTotal = 0;
  for (let s = 1; s <= 20; s++) {
    applyLayout(graph, s * 7919);
    // One shift: start at spawn, take a random offer each time, drive it at the driver's speed.
    let clock = 0;
    let pos = carPos(graph, graph.spawn.x, graph.spawn.z, graph.spawn.heading);
    while (clock < SHIFT_SECONDS) {
      const offers = makeOffers(graph, pos, rand, BASE_MODIFIERS);
      const ids = offers.map((o) => o.pickup.id);
      if (new Set(ids).size < ids.length) dupShops++;
      if (offers.length < 3) shortBoards++;
      for (const o of offers) rows.push({ kind: o.package, len: o.routeLength, t: o.expectedTime, fare: o.baseFare, tip: o.tipMax });
      const o = offers[Math.floor(rand() * offers.length)];
      const a = routeLeg(graph, pos, o.pickup);
      const b = routeLeg(graph, a.end, o.dropoff);
      clock += (legSeconds(a) + legSeconds(b)) / DRIVER_SPEED_MUL + STOP_AND_HOLD;
      pos = b.end;
      if (clock <= SHIFT_SECONDS) ordersTotal++;
    }
    shifts++;
  }
  const by = new Map<string, typeof rows>();
  for (const r of rows) by.set(r.kind, [...(by.get(r.kind) ?? []), r]);
  for (const [k, rs] of by) {
    const avg = (f: (r: (typeof rows)[0]) => number) => (rs.reduce((a, r) => a + f(r), 0) / rs.length).toFixed(0);
    const min = Math.min(...rs.map((r) => r.t)).toFixed(0);
    console.log(`${k.padEnd(9)} n=${rs.length} len=${avg((r) => r.len)}m t=${avg((r) => r.t)}s (min ${min}) fare=${avg((r) => r.fare)} tip=${avg((r) => r.tip)}`);
  }
  console.log('boards with a duplicate pickup:', dupShops, ' boards with < 3 offers:', shortBoards, ' orders per 13-min shift:', (ordersTotal / shifts).toFixed(1));
}
