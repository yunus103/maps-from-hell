// Closed roads over 20 weeks' layouts: does everything stay reachable, how much longer routes get, how often a delivery
// passes a closed road YOLDAŞ can lie it into, and how different two weeks are. Run after changing world/trapLayout.ts,
// muralSpots.json or the map.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/closedRoadSim.ts')).run();await s.close()})"
import { readFileSync } from 'node:fs';
import type { BlockerKind, NodeId } from '../src/game/types';
import { seededRandom } from '../src/game/shift';
import { routeJunctions } from '../src/game/yoldas/lies';
import { districtAt, setDistrictData } from '../src/world/districtMap';
import { MAP_FILE, createRoadGraph } from '../src/world/roadGraph';
import { closeStreets, withMurals } from '../src/world/trapLayout';

const WEEKS = 20;
const TRIPS = 400; // per week, those of 500-1500 m count
const LIE_RUN = 25; // m to the blocker, as lies.ts
const pct = (a: number, b: number) => `${((100 * a) / b).toFixed(0)}%`;

export async function run() {
  const graph = createRoadGraph(JSON.parse(readFileSync(`public/${MAP_FILE}`, 'utf8')));
  setDistrictData(graph.map);
  const list = withMurals(graph);
  const rand = seededRandom(5);
  const kinds: Partial<Record<BlockerKind, number>> = {};
  const walls: string[] = [];
  const weeks: Set<number>[] = [];
  let trips = 0, exits = 0, noExit = 0, lies = 0, noLie = 0, growth = 0, worst = 0, cutOff = 0;
  for (let week = 1; week <= WEEKS; week++) {
    for (const c of list) graph.edges[c.edge].fake = false;
    graph.refresh();
    const free = graph.nodes.map((n) => graph.nodes.map((o) => graph.dist(n.id, o.id)));
    const layout = closeStreets(graph, list, week * 7919);
    layout.forEach((c) => c && (kinds[c.kind] = (kinds[c.kind] ?? 0) + 1));
    const count = { besiktas: 0, karakoy: 0 };
    layout.forEach((c, i) => {
      const at = graph.sample(list[i].edge, 0.5);
      if (c?.kind === 'mural') count[districtAt(at.x, at.z) ?? 'besiktas']++;
    });
    walls.push(`${count.besiktas}+${count.karakoy}`);
    weeks.push(new Set(list.filter((_, i) => layout[i]).map((c) => c.edge)));
    cutOff += graph.places.filter((p) => graph.edges[p.edge].fake).length + graph.nodes.filter((n) => graph.dist(0, n.id) === Infinity).length;

    const [shops, homes] = (['shop', 'home'] as const).map((k) => graph.openPlaces.filter((p) => p.kind === k));
    for (let i = 0; i < TRIPS; i++) {
      const from = shops[Math.floor(rand() * shops.length)], to = homes[Math.floor(rand() * homes.length)];
      const len = graph.placeDist(from, to);
      if (len < 500 || len > 1500) continue;
      const e = graph.edges[from.edge], o = graph.edges[to.edge];
      const legs = ([[e.a, from.t], [e.b, 1 - from.t]] as [NodeId, number][]).map(([n, t]) => ({ n, d: t * e.length + graph.distToPlace(n, to) }));
      const start = legs[0].d < legs[1].d ? legs[0].n : legs[1].n;
      const before = Math.min(...([[e.a, from.t], [e.b, 1 - from.t]] as const).flatMap(([n, t]) => ([[o.a, to.t], [o.b, 1 - to.t]] as const).map(([m, u]) => t * e.length + free[n][m] + u * o.length)));
      trips++;
      growth += len / before - 1;
      worst = Math.max(worst, len / before);
      let any = 0, usable = 0;
      for (const j of routeJunctions(graph, start, from.edge, to)) {
        const closed = graph.nodes[j.node].edges.map((x) => graph.edges[x]).filter((x) => x.id !== j.ein && x.fake);
        if (closed.length) any++;
        if (closed.some((x) => (j.node === x.a ? x.blockerT : 1 - x.blockerT) * x.length >= LIE_RUN)) usable++;
      }
      exits += any;
      lies += usable;
      if (!any) noExit++;
      if (!usable) noLie++;
    }
  }
  let same = 0, pairs = 0;
  weeks.forEach((a, i) => weeks.slice(0, i).forEach((b) => ((same += [...a].filter((x) => b.has(x)).length / a.size), pairs++)));
  console.log(`closed per week ${weeks.map((w) => w.size).join(' ')}; painted walls (Beşiktaş+Karaköy) ${walls.join(' ')}`);
  console.log('kinds', kinds, `streets two weeks share ${pct(same, pairs)}`);
  console.log(`places or junctions cut off: ${cutOff}; routes longer by ${((100 * growth) / trips).toFixed(1)}% on average, x${worst.toFixed(2)} at worst`);
  console.log(`junctions with a closed exit per delivery ${(exits / trips).toFixed(2)} (none ${pct(noExit, trips)}); with ${LIE_RUN} m before the blocker ${(lies / trips).toFixed(2)} (none ${pct(noLie, trips)})`);
}
