// YOLDAŞ's lies, clues and temper on the real map: whole career weeks driven by drivers who obey, catch half of the
// lies, ignore three honest calls per delivery, or defy everything. LIE_DELIVERIES=<n> per driver (default 400).
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/lieSim.ts')).run();await s.close();process.exit()})"
import { readFileSync } from 'node:fs';
import type { CarSample, EdgeId, LineId, NavCommand, NodeId, Place, ShiftModifiers, Voice } from '../src/game/types';
import { BASE_MODIFIERS } from '../src/game/types';
import { createNavigator } from '../src/game/navigator';
import { carPos, makeOffers } from '../src/game/orders';
import { seededRandom } from '../src/game/shift';
import { finishShift, knownRoads, weekView } from '../src/game/week';
import { exitCost } from '../src/game/yoldas/lies';
import { removeKey } from '../src/storage';
import { MAP_FILE, createRoadGraph, exitDir, setback, type WorldGraph } from '../src/world/roadGraph';

const DT = 1 / 15;
const SPEED = 9;
const PER_SHIFT = 5; // deliveries
const LEG_LIMIT = 400; // s

type Driver = 'obeys' | 'catches half' | 'ignores 3' | 'defies';

// The layout rules of world/traps.ts without the set pieces: the authored murals join the candidates, every junction
// keeps two true streets, the map stays connected.
const SPOTS = JSON.parse(readFileSync('src/world/muralSpots.json', 'utf8')).besiktas as { x: number; z: number }[];
function applyLayout(graph: WorldGraph, seed: number) {
  const rand = seededRandom(seed);
  const cands = graph.map.traps.map((c) => ({ edge: c.edge, t: blockerAt(graph, c.edge) }));
  for (const sp of SPOTS) {
    const pos = graph.locate(sp.x, sp.z);
    if (pos.kind !== 'edge') continue;
    const have = cands.find((c) => c.edge === pos.edge);
    if (have) have.t = pos.t;
    else cands.push({ edge: pos.edge, t: pos.t });
  }
  for (const e of graph.edges) e.fake = false;
  const fake = new Set<EdgeId>();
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
  for (const c of cands.sort(() => rand() - 0.5)) {
    if (fake.size >= graph.map.trapCount) break;
    fake.add(c.edge);
    if (!ok()) {
      fake.delete(c.edge);
      continue;
    }
    const at = graph.sample(c.edge, c.t);
    Object.assign(graph.edges[c.edge], { fake: true, blocker: 'van', blockerT: c.t, blockerX: at.x, blockerZ: at.z });
  }
  graph.refresh();
}

// About where traps.ts blockerT() puts it (always measured from end a here).
function blockerAt(graph: WorldGraph, id: EdgeId): number {
  const e = graph.edges[id];
  if (e.length < 55) return 0.5;
  const run = Math.min(Math.max(25 + 0.4 * (e.length - 40), 25), 45);
  return Math.min(setback(graph, id, e.a) + run, Math.max(e.length - setback(graph, id, e.b) - 20, e.length / 2)) / e.length;
}

function drive(graph: WorldGraph, driver: Driver, runs: number, mods: Partial<ShiftModifiers> = {}, printed = true) {
  const rand = seededRandom(4321);
  const said: LineId[] = [];
  const voice: Voice = {
    say: (id) => void said.push(id),
    sayText() {}, current: () => null, setModifiers() {}, setPaused() {}, stop() {}, flush() {}, drop() {}, update() {}, turnAhead() {}, setMood() {},
  };
  const navRand = seededRandom(99);
  // The two tempers are measured from a calm start: a driver she has no memory of.
  const forget = driver === 'ignores 3' || driver === 'defies';
  let nav = createNavigator(graph, voice, navRand);

  const perDelivery: { lies: number; closed: number; hits: number; start: number; peak: number; end: number; nth: number; s: number }[] = [];
  const kinds: Record<string, number> = {};
  const outcomes: Record<string, number> = {};
  const lieByMood = [0, 0, 0, 0];
  const closedByMood = [0, 0, 0, 0];
  const callsByMood = [0, 0, 0, 0];
  const clues = { none: [0, 0], arrow: [0, 0], tell: [0, 0], both: [0, 0] }; // [calls, lies]
  const heard = { straight: [0, 0, 0, 0], turn: [0, 0, 0, 0] }; // [calls, lies, of the honest against the target arrow, of the lies]
  let flips = 0; // mood turned round within 20 s
  let troubles = 0;
  let timeouts = 0;
  let calls = 0;

  let e: EdgeId = 0;
  let s = 0;
  let to: NodeId = 0;
  let clock = 0;
  let lastMood = { t: -99, up: true };
  let row = { lies: 0, closed: 0, hits: 0, start: 0, peak: 0, end: 0, nth: 0, s: 0 };
  let toIgnore = 0; // honest calls still to ignore in this delivery
  let ignoreP = 0;

  function sample(): CarSample {
    const ed = graph.edges[e];
    const dir = to === ed.b ? 1 : -1;
    const p = graph.sample(e, Math.min(1, Math.max(0, s / ed.length)), (-ed.width / 4) * dir);
    const [vx, vz] = [p.dirX * dir, p.dirZ * dir];
    return { x: p.x, z: p.z, vx: vx * SPEED, vz: vz * SPEED, heading: Math.atan2(vx, vz), speed: SPEED, impact: 0, drifting: false, beta: 0, driftTime: 0 };
  }

  function choose(c: NavCommand, n: NodeId, goal: Place): EdgeId {
    const cost = (x: EdgeId) => exitCost(graph, n, x, goal);
    const exits = graph.nodes[n].edges.filter((x) => x !== e && !graph.edges[x].fake).sort((a, b) => cost(a) - cost(b));
    const meant = c.meantEdge!;
    const best = exits[0] ?? meant;
    if (c.isLie) return driver === 'defies' || (driver === 'catches half' && rand() < 0.5) ? best : meant;
    if (toIgnore <= 0 || rand() >= ignoreP) return meant;
    const turn = (x: EdgeId) => graph.turn(graph.other(e, n), n, graph.other(x, n));
    const other = exits.find((x) => turn(x) !== turn(meant) && cost(x) > cost(meant) + 1 && cost(x) < cost(meant) + 200);
    if (other === undefined) return meant;
    toIgnore--;
    return other;
  }

  function leg(goal: Place, kind: 'pickup' | 'dropoff') {
    nav.setTarget(goal, kind, false);
    let cmd: NavCommand | null = null;
    let saidAt = said.length;
    for (let t = 0; t < LEG_LIMIT; t += DT) {
      clock += DT;
      row.s += DT;
      const ed = graph.edges[e];
      const car = sample();
      const blocked = ed.fake && Math.abs(s / ed.length - ed.blockerT) * ed.length < 2;
      if (blocked) car.impact = 5;
      for (const ev of nav.update(DT, car)) {
        if (ev.type === 'command') {
          cmd = ev.command;
          saidAt = said.length;
          if (cmd.said === 'uturn' && cmd.node < 0 && !ed.fake) to = graph.other(e, to);
        } else if (ev.type === 'lie') {
          row.lies++;
          kinds[ev.kind] = (kinds[ev.kind] ?? 0) + 1;
          lieByMood[nav.view().mood]++;
          if (ev.kind === 'fake') row.closed++, closedByMood[nav.view().mood]++;
        } else if (ev.type === 'fakeRoadHit') row.hits++;
        else if (ev.type === 'mood') {
          const up = ev.level > ev.prev;
          if (up !== lastMood.up && clock - lastMood.t < 20) flips++;
          lastMood = { t: clock, up };
        } else if (ev.type === 'decision') {
          const k = ev.bend ? 'bend' : ev.outcome;
          outcomes[k] = (outcomes[k] ?? 0) + 1;
        }
      }
      row.peak = Math.max(row.peak, nav.view().mood);
      const dir = to === ed.b ? 1 : -1;
      if (e === goal.edge && Math.abs(s - goal.t * ed.length) < 3) return;
      if (blocked) to = graph.other(e, to), s -= dir * 3;
      s += SPEED * DT * (to === ed.b ? 1 : -1);
      if (s <= ed.length && s >= 0) continue;
      const n = to;
      const open = graph.nodes[n].edges.filter((x) => x !== e && !graph.edges[x].fake);
      let next = open.sort((a, b) => exitCost(graph, n, a, goal) - exitCost(graph, n, b, goal))[0] ?? e;
      if (cmd && cmd.node === n && cmd.meantEdge !== null) {
        next = choose(cmd, n, goal);
        if (graph.nodes[n].edges.filter((x) => x !== e && !knownRoads().includes(x)).length > 1) {
          calls++;
          callsByMood[nav.view().mood]++;
          const u = exitDir(graph, cmd.meantEdge, n);
          const arrow = u.x * (goal.x - graph.nodes[n].x) + u.z * (goal.z - graph.nodes[n].z) < 0;
          const tell = cmd.tell !== null || said.slice(saidAt).includes('detour_why');
          const c = clues[arrow && tell ? 'both' : arrow ? 'arrow' : tell ? 'tell' : 'none'];
          c[0]++;
          if (cmd.isLie) c[1]++;
          const h = heard[cmd.said === 'straight' ? 'straight' : 'turn'];
          h[0]++;
          if (cmd.isLie) h[1]++;
          if (arrow) h[cmd.isLie ? 3 : 2]++;
        }
      }
      e = next;
      s = graph.edges[e].a === n ? 0 : graph.edges[e].length;
      to = graph.other(e, n);
    }
    timeouts++;
  }

  for (let d = 0; d < runs; d++) {
    const nth = (d % PER_SHIFT) + 1;
    if (nth === 1) {
      if (d > 0) {
        nav.endShift('time');
        finishShift(0, 0);
      }
      if (forget) {
        removeKey('yoldas.memory.v1');
        nav = createNavigator(graph, voice, navRand);
      }
      nav.setModifiers({ ...BASE_MODIFIERS, ...mods });
      nav.reset();
      if (weekView().shift === 1) applyLayout(graph, 1 + d);
      nav.setSeed(null);
      const sp = graph.spawn;
      const at = carPos(graph, sp.x, sp.z, sp.heading);
      e = at.edge;
      to = at.toward;
      s = at.t * graph.edges[e].length;
    }
    const offers = makeOffers(graph, { edge: e, t: Math.min(1, Math.max(0, s / graph.edges[e].length)), toward: to }, rand, BASE_MODIFIERS);
    const o = offers[Math.floor(rand() * offers.length)];
    row = { lies: 0, closed: 0, hits: 0, start: nav.view().mood, peak: 0, end: 0, nth, s: 0 };
    toIgnore = driver === 'ignores 3' ? 3 : driver === 'defies' ? 25 : 0;
    ignoreP = driver === 'ignores 3' ? 0.3 : 1;
    const before = said.length;
    leg(o.pickup, 'pickup');
    leg(o.dropoff, 'dropoff');
    troubles += said.slice(before).filter((x) => x === 'morning_trouble').length;
    nav.orderResult('onTime');
    row.end = nav.view().mood;
    perDelivery.push(row);
  }

  const mean = (f: (r: typeof row) => number, rows = perDelivery) => rows.reduce((a, r) => a + f(r), 0) / Math.max(1, rows.length);
  if (!printed) return { s: mean((r) => r.s), calls: calls / runs };
  const pct = (x: number) => `${(100 * x).toFixed(0)}%`;
  const hist = [0, 1, 2, 3, 4, 5, 6].map((n) => pct(mean((r) => +(n === 6 ? r.lies >= 6 : r.lies === n)))).join(' ');
  console.log(`\n== ${driver} ${JSON.stringify(mods)}: ${runs} deliveries, ${(calls / runs).toFixed(1)} real calls each, timeouts ${timeouts}`);
  console.log(`lies/delivery ${mean((r) => r.lies).toFixed(2)}  0..6+: ${hist}  kinds ${JSON.stringify(kinds)}`);
  console.log(`closed-road lie told in ${pct(mean((r) => +(r.closed > 0)))} of deliveries, hit in ${pct(mean((r) => +(r.hits > 0)))}`);
  console.log(`by mood 0..3: lies per call ${lieByMood.map((n, i) => pct(n / Math.max(1, callsByMood[i]))).join(' ')}, of them closed roads ${closedByMood.map((n, i) => pct(n / Math.max(1, lieByMood[i]))).join(' ')}`);
  const odds = (...ks: (keyof typeof clues)[]) => pct(ks.reduce((a, k) => a + clues[k][1], 0) / ks.reduce((a, k) => a + clues[k][0], 0));
  console.log(`a call is a lie: ${odds('none', 'arrow', 'tell', 'both')} of all, ${odds('none')} without a clue, ${odds('arrow', 'both')} against the target arrow, ${odds('tell', 'both')} with a tell, ${odds('both')} with both`);
  for (const [k, [n, l, ah, al]] of Object.entries(heard))
    console.log(`  ${k}: ${n} calls, ${pct(l / n)} lies; against the target arrow: ${pct(ah / (n - l))} of the honest, ${pct(al / l)} of the lies`);
  console.log(`decisions ${JSON.stringify(outcomes)}`);
  for (const nth of [1, 2, 3, 4, 5]) {
    const rows = perDelivery.filter((r) => r.nth === nth);
    const share = (f: (r: typeof row) => number) => [0, 1, 2, 3].map((l) => pct(mean((r) => +(f(r) === l), rows)).padStart(4)).join(' ');
    console.log(`  delivery ${nth}: peak mood 0..3 ${share((r) => r.peak)}   at its end ${share((r) => r.end)}`);
  }
  console.log(`mood turned round within 20 s: ${flips}   mornings of trouble: ${troubles} of ${Math.ceil(runs / PER_SHIFT)} shifts`);
  return { s: mean((r) => r.s), calls: calls / runs };
}

export async function run() {
  const graph = createRoadGraph(JSON.parse(readFileSync(`public/${MAP_FILE}`, 'utf8')));
  const n = Number(process.env.LIE_DELIVERIES ?? 400);
  const lied = drive(graph, 'obeys', n);
  const honest = drive(graph, 'obeys', n, { honest: true }, false);
  console.log(`believing every lie costs ${(lied.s - honest.s).toFixed(0)} s of driving per delivery (${lied.s.toFixed(0)} against ${honest.s.toFixed(0)} s, ${honest.calls.toFixed(1)} real calls)`);
  for (const d of ['catches half', 'ignores 3', 'defies'] as const) drive(graph, d, n);
  drive(graph, 'obeys', n, { lieChanceMul: 2, doorLieMul: 2, spiteMul: 2 });
}
