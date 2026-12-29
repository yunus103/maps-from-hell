// Are YOLDAŞ's honest calls right, unmistakable and short? No lies: an obedient car drives random orders on the live
// map. `ear` drivers also mix up two streets the spoken word fits alike (half the time), which shows whether the route
// brings them back. The judge here reads the raw geometry on purpose, never the navigator's own labels.
// Part of tools/navSim.ts; alone:
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/navDrive.ts')).run();await s.close();process.exit()})"
// NAV_ORDERS=<n> per driver (default 300), NAV_TRACE=1 lists every circle, wrong call and unguided junction.
import { existsSync, readFileSync } from 'node:fs';
import type { CarSample, EdgeId, NavCommand, NodeId, Place, SayOptions, Voice } from '../src/game/types';
import { BASE_MODIFIERS } from '../src/game/types';
import { createNavigator } from '../src/game/navigator';
import { carPos, makeOffers } from '../src/game/orders';
import { seededRandom } from '../src/game/shift';
import { setDistrictData } from '../src/world/districtMap';
import { createRoadGraph, loadMap, type WorldGraph } from '../src/world/roadGraph';
import { closeStreets, withMurals } from '../src/world/trapLayout';

const DT = 1 / 20;
const PER_LAYOUT = 6; // orders before the closed streets move
const LEG_LIMIT = 600; // s
const REACT = 1.2; // s from a U-turn call to turning
const SEEN = 10; // m past the junction disc: where a street seems to lead
const SIDE = 40; // °: from here on a street answers to "left" / "right" when nothing else does better
const APART = 20; // °: arms this close together look the same on the phone
// The reference: metres of the shortest legal way, a U-turn counted as this many. Same rule as the game's, written again.
const TURN = 60;
const TURN_NARROW = 120; // in a tighter one
const TURN_WIDTH = 13;
const TURN_EASY = 14; // m: from here on the default car sweeps round without touching the kerb
const ISLAND = 17; // the hairpin on Kadırgalar: only partly free, left out here

export async function liveGraph(): Promise<WorldGraph> {
  Object.assign(globalThis, {
    location: new URL('http://localhost/'),
    fetch: async (u: string) => {
      const f = `public/${String(u).replace(/^\//, '')}`;
      return existsSync(f) ? new Response(readFileSync(f)) : new Response(null, { status: 404 });
    },
  });
  const graph = createRoadGraph(await loadMap());
  setDistrictData(graph.map);
  withMurals(graph);
  return graph;
}

// Degrees from straight on (left +) of exit x for a car reaching n along ein.
function seenAngle(graph: WorldGraph, n: NodeId, ein: EdgeId, x: EdgeId): number {
  const nd = graph.nodes[n];
  const way = (e: EdgeId) => {
    const ed = graph.edges[e];
    const s = Math.min(nd.radius + SEEN, ed.length / 2) / ed.length;
    const p = graph.sample(e, ed.a === n ? s : 1 - s);
    return [p.x - nd.x, p.z - nd.z];
  };
  const [ix, iz] = way(ein);
  const [ox, oz] = way(x);
  return (Math.atan2(-iz * ox + ix * oz, -ix * ox - iz * oz) * 180) / Math.PI;
}

type Verdict = 'ok' | 'ambiguous' | 'wrong';

// What somebody who only hears `said` makes of it at this approach, when `meant` is the street.
function judge(graph: WorldGraph, n: NodeId, ein: EdgeId, meant: EdgeId, said: string): Verdict {
  const at = (x: EdgeId) => seenAngle(graph, n, ein, x);
  const a = at(meant);
  const rest = graph.nodes[n].edges.filter((x) => x !== ein && x !== meant).map(at);
  if (said === 'uturn') return Math.abs(a) > 165 ? 'ok' : 'wrong';
  if (said === 'straight') {
    if (Math.abs(a) > 60) return 'wrong';
    const rival = Math.min(...rest.map(Math.abs));
    return rival < Math.abs(a) - 10 ? 'wrong' : rival < Math.abs(a) + 10 ? 'ambiguous' : 'ok';
  }
  const side = said === 'left' ? 1 : -1;
  if (a * side < 15) return 'wrong';
  return rest.some((b) => b * side >= SIDE) ? 'ambiguous' : 'ok';
}

export function auditCalls(graph: WorldGraph) {
  const heard = { ok: 0, ambiguous: 0, wrong: 0 };
  let approaches = 0;
  let twice = 0;
  let same = 0; // pairs of exits the phone draws alike
  for (const nd of graph.nodes) {
    if (nd.edges.length < 3) continue;
    for (const ein of nd.edges) {
      approaches++;
      const exits = nd.edges.filter((x) => x !== ein);
      const said = exits.map((x) => graph.turn(graph.other(ein, nd.id), nd.id, graph.other(x, nd.id)));
      if (new Set(said).size < said.length) twice++;
      exits.forEach((x, i) => {
        const v = judge(graph, nd.id, ein, x, said[i]);
        heard[v]++;
        if (v === 'wrong' && process.env.NAV_TRACE) console.log(`  wrong: node ${nd.id} from ${ein} into ${x} (${seenAngle(graph, nd.id, ein, x).toFixed(0)}°) "${said[i]}" of ${exits.map((y) => seenAngle(graph, nd.id, ein, y).toFixed(0)).join(' ')}`);
        for (let j = 0; j < i; j++) if (Math.abs(seenAngle(graph, nd.id, ein, x) - seenAngle(graph, nd.id, ein, exits[j])) < APART) same++;
      });
    }
  }
  console.log(`audit: ${approaches} approaches, ${twice} with one word for two streets; of ${heard.ok + heard.ambiguous + heard.wrong} calls by ear alone ${heard.ok} clear, ${heard.ambiguous} ambiguous, ${heard.wrong} wrong; drawn with the junction's real shape ${same} pairs look alike`);
}

interface State { edge: EdgeId; toward: NodeId; s: number } // s: metres from the edge's a end

const turnCost = (graph: WorldGraph, e: EdgeId, place: Place): number => {
  const ed = graph.edges[e];
  if (ed.fake) return Infinity;
  if (!ed.oneWay && e !== ISLAND && ed.width >= TURN_WIDTH && ed.length > 40) return ed.width >= TURN_EASY ? TURN : TURN_NARROW;
  return place.edge === e ? TURN_NARROW : Infinity;
};

// Shortest way in metres (U-turns at their price), by plain label correcting over (street, direction).
function shortest(graph: WorldGraph, from: State, place: Place): number {
  const best = new Map<number, number>(); // at the end `n` of edge e
  const key = (e: EdgeId, n: NodeId) => e * 2 + (graph.edges[e].b === n ? 1 : 0);
  let answer = Infinity;
  const queue: [EdgeId, NodeId][] = [];
  const reach = (e: EdgeId, n: NodeId, d: number) => {
    if (d >= Math.min(answer, best.get(key(e, n)) ?? Infinity)) return;
    best.set(key(e, n), d);
    queue.push([e, n]);
  };
  const drive = (e: EdgeId, toward: NodeId, s: number, d: number) => {
    const ed = graph.edges[e];
    const dir = toward === ed.b ? 1 : -1;
    const goal = place.t * ed.length;
    const u = d + turnCost(graph, e, place);
    if (e === place.edge) {
      answer = Math.min(answer, (goal - s) * dir >= 0 ? d + Math.abs(goal - s) : u + Math.abs(goal - s));
      if ((goal - s) * dir >= 0) return;
    }
    reach(e, toward, d + (dir > 0 ? ed.length - s : s));
    reach(e, graph.other(e, toward), u + (dir > 0 ? s : ed.length - s) + (s === 0 || s === ed.length ? 30 : 0));
  };
  drive(from.edge, from.toward, from.s, 0);
  for (let i = 0; i < queue.length; i++) {
    const [e, n] = queue[i];
    const d = best.get(key(e, n))!;
    const open = graph.nodes[n].edges.filter((x) => x !== e && !graph.edges[x].fake);
    for (const x of open.length ? open : [e]) drive(x, graph.other(x, n), graph.edges[x].a === n ? 0 : graph.edges[x].length, d + (open.length ? 0 : TURN));
  }
  return answer;
}

export function drive(graph: WorldGraph, orders: number, ear: boolean, speed: number) {
  const trace = !!process.env.NAV_TRACE;
  const rand = seededRandom(77);
  let clock = 0;
  const leads: number[] = []; // s to the junction when its call was handed to the voice
  let cmd: NavCommand | null = null;
  const spoken: (string | null)[] = []; // this frame's calls, each with its merged second half
  let said: { then: string; node: number } | null = null;
  let thenWrong = 0;
  let merged = 0;
  const words = { ok: 0, ambiguous: 0, wrong: 0 };
  const voice: Voice = {
    say: (_id, o?: SayOptions) => {
      if (o?.priority === 'nav') spoken.push(o.then?.replace(/^then_/, '') ?? null);
    },
    sayText() {}, current: () => null, setModifiers() {}, setPaused() {}, stop() {}, flush() {}, drop() {}, update() {}, turnAhead() {}, setMood() {},
  };
  const nav = createNavigator(graph, voice, seededRandom(78));
  const n0 = { legs: 0, metres: 0, best: 0, circles: 0, circledLegs: 0, lost: 0, uturns: 0, avenue: 0, passed: 0, unguided: 0, mixed: 0, calls: 0, side: 0, sideWrong: 0, jumps: 0, late: 0, ratios: [] as number[], arrows: 0 };
  let bendsSaid = 0;
  let at: State = { edge: 0, toward: 0, s: 0 };

  function sample(v: number): CarSample {
    const ed = graph.edges[at.edge];
    const dir = at.toward === ed.b ? 1 : -1;
    const p = graph.sample(at.edge, Math.min(1, Math.max(0, at.s / ed.length)), (-ed.width / 4) * dir);
    const [x, z] = [p.dirX * dir, p.dirZ * dir];
    return { x: p.x, z: p.z, vx: x * v, vz: z * v, heading: Math.atan2(x, z), speed: v, impact: 0, drifting: false, beta: 0, driftTime: 0 };
  }

  function leg(goal: Place, kind: 'pickup' | 'dropoff') {
    n0.legs++;
    const best = shortest(graph, at, goal);
    let metres = 0;
    nav.setTarget(goal, kind, false);
    cmd = said = null;
    let turnIn = -1;
    let hold = 0;
    let prev: number | null = null;
    const entered = new Map<string, number>();
    const mixedAt = new Set<string>();
    let circled = 0;
    let sided = false;
    const path: string[] = [];
    for (let t = 0; t < LEG_LIMIT; t += DT) {
      clock += DT;
      const car = sample(hold > 0 ? 0.1 : speed);
      const evs = nav.update(DT, car);
      let fresh = false;
      for (const ev of evs) {
        if (ev.type !== 'command') continue;
        const again = cmd !== null && ev.command.node >= 0 && cmd.node === ev.command.node && cmd.said === ev.command.said;
        cmd = ev.command;
        fresh = true;
        turnIn = cmd.said === 'uturn' ? REACT : -1;
        if (cmd.node < 0 || again) continue;
        n0.calls++;
      }
      const v = nav.view();
      for (const then of spoken.splice(0)) {
        const c = cmd as NavCommand | null;
        if (!c || c.node < 0) continue;
        if (v.distance !== null) leads.push(v.distance / speed);
        if (graph.nodes[c.node].edges.length === 2) bendsSaid++;
        said = then ? { then, node: c.node } : null;
      }
      // At a junction the figure rightly jumps to the next one.
      const near = graph.nodes[graph.nearestNode(car.x, car.z)];
      if (v.distance !== null && prev !== null && !fresh && Math.hypot(car.x - near.x, car.z - near.z) > near.radius + 12 && Math.abs(v.distance - prev) > Math.max(8, 2 * speed * DT)) n0.jumps++;
      prev = v.distance;
      if ((v.icon === 'arrive_left' || v.icon === 'arrive_right') && !sided && Math.hypot(goal.x - car.x, goal.z - car.z) < 25 && at.edge === goal.edge) {
        sided = true;
        n0.side++;
        const e = graph.edges[goal.edge];
        const left = (goal.x - graph.sample(e.id, goal.t).x) * car.vz - (goal.z - graph.sample(e.id, goal.t).z) * car.vx > 0;
        if (left !== (v.icon === 'arrive_left')) n0.sideWrong++;
      }
      const ed = graph.edges[at.edge];
      if (at.edge === goal.edge && Math.abs(at.s - goal.t * ed.length) < 2) break;
      if (hold > 0) {
        hold -= DT;
        continue;
      }
      if (turnIn >= 0 && (turnIn -= DT) < 0) {
        n0.uturns++;
        if (ed.width >= TURN_WIDTH) n0.avenue++;
        if (at.edge === goal.edge) n0.passed++;
        else if ((at.toward === ed.b ? ed.length - at.s : at.s) < graph.nodes[at.toward].radius) n0.late++;
        path.push(`U@${at.edge}`);
        at.toward = graph.other(at.edge, at.toward);
        metres += TURN;
        hold = 3;
        continue;
      }
      const dir = at.toward === ed.b ? 1 : -1;
      at.s += speed * DT * dir;
      metres += speed * DT;
      if (at.s >= 0 && at.s <= ed.length) continue;
      const n = at.toward;
      const ways = graph.nodes[n].edges.filter((x) => x !== at.edge);
      let next = ways.find((x) => !graph.edges[x].fake) ?? at.edge;
      const c = cmd as NavCommand | null;
      if (c && c.node === n && c.meantEdge !== null) {
        next = c.meantEdge;
        if (ways.length > 1) {
          const verdict = judge(graph, n, at.edge, next, c.said);
          words[verdict]++;
          const first = said as { then: string; node: number } | null;
          if (first && first.node !== n) {
            merged++;
            if (first.then !== c.said) thenWrong++;
            if (trace && first.then !== c.said) console.log(`  merged at ${first.node}: "then ${first.then}", but ${n} from ${at.edge} got "${c.said}"`);
            said = null;
          }
          if (trace && verdict === 'wrong') console.log(`  wrong "${c.said}" at ${n} from ${at.edge} into ${next}`);
          const angle = (x: EdgeId) => seenAngle(graph, n, at.edge, x);
          const wrongs = ways.filter((x) => x !== next && !graph.edges[x].fake && Math.sign(angle(x)) === Math.sign(angle(next)) && Math.abs(angle(x)) >= SIDE && c.said !== 'straight');
          const spot = `${n}:${at.edge}`;
          if (ear && wrongs.length && rand() < 0.5) {
            mixedAt.add(spot);
            n0.mixed++;
            next = wrongs[0];
          }
        }
      } else if (ways.length > 1) {
        n0.unguided++;
        if (trace) console.log(`  unguided at ${n} from ${at.edge} (call: ${c?.said} @${c?.node})`);
      }
      at = { edge: next, toward: graph.other(next, n), s: graph.edges[next].a === n ? 0 : graph.edges[next].length };
      const k = `${next}>${at.toward}`;
      path.push(k);
      entered.set(k, (entered.get(k) ?? 0) + 1);
      if (entered.get(k)! > 1) circled++;
    }
    if (metres > LEG_LIMIT * speed * 0.8) n0.lost++;
    if (circled) n0.circledLegs++;
    n0.circles += circled;
    if (trace && circled) console.log(`  circle to ${goal.name.en} on ${goal.edge}: ${path.join(' ')}`);
    n0.metres += metres;
    n0.best += best;
    n0.ratios.push(metres / Math.max(best, 20));
  }

  for (let d = 0; d < orders; d++) {
    if (d % PER_LAYOUT === 0) {
      closeStreets(graph, graph.map.traps, 1 + d);
      nav.setModifiers({ ...BASE_MODIFIERS, lieChanceMul: 0, tellChanceMul: 0 });
      nav.reset();
      nav.setSeed(null);
      const sp = graph.spawn;
      const p = carPos(graph, sp.x, sp.z, sp.heading);
      at = { edge: p.edge, toward: p.toward, s: p.t * graph.edges[p.edge].length };
    }
    const len = graph.edges[at.edge].length;
    const offers = makeOffers(graph, { edge: at.edge, t: Math.min(1, Math.max(0, at.s / len)), toward: at.toward }, rand, BASE_MODIFIERS);
    const o = offers[Math.floor(rand() * offers.length)];
    leg(o.pickup, 'pickup');
    leg(o.dropoff, 'dropoff');
    nav.orderResult('onTime');
  }
  const pct = (a: number, b: number) => `${((100 * a) / Math.max(1, b)).toFixed(1)}%`;
  n0.ratios.sort((a, b) => a - b);
  leads.sort((a, b) => a - b);
  const heard = words.ok + words.ambiguous + words.wrong;
  console.log(`\n${ear ? 'by ear' : 'by phone'} at ${(speed * 3.6).toFixed(0)} km/h: ${orders} orders, ${n0.legs} legs, ${(clock / 60).toFixed(0)} min`);
  console.log(`  way: ${(n0.metres / n0.legs).toFixed(0)} m a leg, ${(n0.metres / n0.best).toFixed(3)} × the shortest; worst leg ${n0.ratios[n0.ratios.length - 1].toFixed(1)} ×, ${n0.ratios.filter((r) => r > 1.5).length} legs over 1.5 ×`);
  console.log(`  circles: ${n0.circledLegs} legs (${n0.circles} streets driven again), never arrived: ${n0.lost}; mixed-up turns ${n0.mixed}`);
  console.log(`  calls: ${heard}, by ear ${pct(words.ambiguous, heard)} ambiguous, ${pct(words.wrong, heard)} wrong; junctions without a call ${n0.unguided}; said at plain bends ${bendsSaid}; merged ${merged}, second half wrong ${thenWrong}`);
  console.log(`  U-turns: ${n0.uturns} (${n0.avenue} on wide streets, ${n0.passed} to a door on the same street, ${n0.late} begun in the next junction), one per ${(n0.legs / Math.max(1, n0.uturns)).toFixed(1)} legs`);
  console.log(`  spoken ${leads.length}, s before the junction: p5 ${leads[Math.floor(leads.length * 0.05)]?.toFixed(1)} median ${leads[leads.length >> 1]?.toFixed(1)} p95 ${leads[Math.floor(leads.length * 0.95)]?.toFixed(1)}; distance jumps ${n0.jumps}; arrival side wrong ${n0.sideWrong} of ${n0.side}`);
}

export async function run() {
  const g = globalThis as Record<string, unknown>;
  g.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
  const graph = await liveGraph();
  auditCalls(graph);
  const n = Number(process.env.NAV_ORDERS ?? 300);
  drive(graph, n, false, 9);
  drive(graph, n, true, 9);
  drive(graph, n, false, 20);
}
