// Board balance check on real trap layouts (route lengths, time budgets, fares, repeats), then whole career shifts
// played through the real shift state machine by three made-up players, the GDD §2.0.1 example and the circling check.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/orderSim.ts')).run();await s.close()})"
import { readFileSync } from 'node:fs';
import { MAP_FILE, createRoadGraph, type WorldGraph } from '../src/world/roadGraph';
import { setDistrictData } from '../src/world/districtMap';
import { closeStreets, withMurals } from '../src/world/trapLayout';
import { BASE_MODIFIERS } from '../src/game/types';
import type { ActiveOrder, CarSample, DecisionOutcome, DeliveryResult, EdgeId, NavEvent, NodeId, OrderOffer, PairOffer, Place, ShiftEvent, ShiftState, Voice } from '../src/game/types';
import { ITEMS, carPos, makeOffers, routeLeg, startOrder } from '../src/game/orders';
import { plan, turnsInside } from '../src/game/route';
import { createShift, seededRandom } from '../src/game/shift';
import { createTip } from '../src/game/tip';
import { activeVehicle } from '../src/game/vehicles';
import { payRaise, weekView } from '../src/game/week';

const BOARDS = 60;

export async function run() {
  const graph = createRoadGraph(JSON.parse(readFileSync(`public/${MAP_FILE}`, 'utf8')));
  setDistrictData(graph.map);
  withMurals(graph);
  const rand = seededRandom(7);
  const rows: { kind: string; len: number; t: number; fare: number; tip: number }[] = [];
  let dupShops = 0;
  let shortBoards = 0;
  for (let s = 1; s <= BOARDS; s++) {
    if (s % 6 === 1) closeStreets(graph, graph.map.traps, s * 7919);
    const at = graph.openPlaces[Math.floor(rand() * graph.openPlaces.length)];
    const offers = makeOffers(graph, carPos(graph, at.x, at.z, rand() * 6), rand, BASE_MODIFIERS);
    const ids = offers.map((o) => o.pickup.id);
    if (new Set(ids).size < ids.length) dupShops++;
    if (offers.length < 3) shortBoards++;
    for (const o of offers) rows.push({ kind: o.package, len: o.routeLength, t: o.expectedTime, fare: o.baseFare, tip: o.tipStart });
  }
  const by = new Map<string, typeof rows>();
  for (const r of rows) by.set(r.kind, [...(by.get(r.kind) ?? []), r]);
  for (const [k, rs] of by) {
    const avg = (f: (r: (typeof rows)[0]) => number) => (rs.reduce((a, r) => a + f(r), 0) / rs.length).toFixed(0);
    const min = Math.min(...rs.map((r) => r.t)).toFixed(0);
    console.log(`${k.padEnd(9)} n=${rs.length} len=${avg((r) => r.len)}m t=${avg((r) => r.t)}s (min ${min}) fare=${avg((r) => r.fare)} tip=${avg((r) => r.tip)}`);
  }
  console.log('boards with a duplicate pickup:', dupShops, ' boards with < 3 offers:', shortBoards);
  example(graph);
  circling(graph);
  for (const p of PLAYERS) career(graph, p);
}

export const VOICE: Voice = {
  say() {}, sayText() {}, current: () => null, setModifiers() {}, setPaused() {}, stop() {}, flush() {}, drop() {}, update() {},
  turnAhead() {}, setMood() {},
};

// The tip rules alone, on a stand-in order.
function tipBench(graph: WorldGraph, tipStart = 40, baseFare = 150) {
  const state = { mods: { ...BASE_MODIFIERS }, safe: 0 } as ShiftState;
  const log: ShiftEvent[] = [];
  const tip = createTip(graph, state, (e) => log.push(e));
  const order: ActiveOrder = startOrder({ tipStart, baseFare, expectedTime: 200, item: ITEMS[0] } as OrderOffer);
  tip.start(order);
  return { state, tip, order, log };
}
const decision = (outcome: DecisionOutcome, node: NodeId) => ({ type: 'decision', outcome, node }) as Extract<NavEvent, { type: 'decision' }>;

function example(graph: WorldGraph) {
  closeStreets(graph, graph.map.traps, 7919);
  const { state, tip, order } = tipBench(graph);
  // A long honest route: its junctions in order are the turns below.
  const [from, to] = [graph.openPlaces[0], graph.openPlaces.reduce((a, p) => (graph.placeDist(graph.openPlaces[0], p) > graph.placeDist(graph.openPlaces[0], a) ? p : a))];
  const start = { edge: from.edge, t: from.t, toward: graph.edges[from.edge].b };
  const path: EdgeId[] = [];
  routeLeg(graph, start, to, path);
  tip.leg(to, start);
  let node = start.toward;
  const turn = (outcome: DecisionOutcome) => {
    const edge = path.shift()!;
    tip.decision(order, decision(outcome, node), { edge, t: 0.5, toward: graph.other(edge, node) });
    node = graph.other(edge, node);
  };
  const steps: string[] = [`start ${order.tip}`];
  const note = (what: string) => steps.push(`${what} ${order.tip} (safe ${state.safe})`);
  for (let i = 0; i < 4; i++) turn('followTruth');
  note('4 right turns');
  tip.loadHit(6); // three of the 30 eggs
  tip.settleLoad(order);
  note('own crash');
  tip.loadHit(4);
  tip.believed(order);
  tip.forgiveLoad(order);
  tip.settleLoad(order);
  note('fooled into a wall');
  for (let i = 0; i < 4; i++) turn('followTruth');
  note('4 right turns');
  turn('dodgeLie');
  note('lie seen through');
  console.log(`\nGDD example: ${steps.join(' -> ')}; paid ${order.offer.baseFare + order.tip}`);
}

// Laps around city blocks with every junction reported as a right turn, or as a lie seen through with a full safe.
function circling(graph: WorldGraph) {
  const blocks: NodeId[][] = [];
  const open = (n: NodeId) => graph.nodes[n].edges.filter((x) => !graph.edges[x].fake);
  for (let a = 0; a < graph.nodes.length && blocks.length < 25; a++) {
    for (const x of open(a)) for (const y of open(graph.other(x, a))) {
      const b = graph.other(x, a), c = graph.other(y, b);
      if (c === a) continue;
      for (const z of open(c)) {
        const d = graph.other(z, c);
        if (d !== a && d !== b && open(d).some((w) => graph.other(w, d) === a) && a < b && a < c && a < d) blocks.push([a, b, c, d]);
      }
    }
  }
  for (const outcome of ['followTruth', 'dodgeLie'] as const) {
    let first = 0, later = 0;
    for (const block of blocks) {
      const { state, tip, order } = tipBench(graph, 20);
      state.safe = 500;
      state.mods.tipCap = 9999;
      const target = graph.openPlaces.find((p) => !block.includes(graph.edges[p.edge].a) && !block.includes(graph.edges[p.edge].b))!;
      const e0 = graph.nodes[block[3]].edges.find((x) => graph.other(x, block[3]) === block[0])!;
      tip.leg(target, { edge: e0, t: 0.5, toward: block[0] });
      for (let lap = 0; lap < 20; lap++) {
        const before = order.tip;
        for (let i = 0; i < 4; i++) {
          const n = block[i], next = block[(i + 1) % 4];
          const edge = graph.nodes[n].edges.find((x) => graph.other(x, n) === next)!;
          tip.decision(order, decision(outcome, n), { edge, t: 0.2 + 0.6 * ((lap * 7 + i) % 10) / 10, toward: next });
        }
        if (lap === 0) first += order.tip - before;
        else later += order.tip - before;
      }
    }
    console.log(`circling, all ${outcome}: ${blocks.length} blocks x 20 laps, first lap +${(first / blocks.length).toFixed(1)} per block, laps 2-20 together +${later}`);
  }
}

// ---------- whole shifts ----------

export interface Player {
  name: string;
  speed: number; // m/s, average over the streets, junctions included
  believes: number; // share of lies followed
  ignores: number; // share of honest calls not followed
  crashes: number; // own crashes per km
  picky: boolean; // takes the offer that pays best for its time
  pick?: (offers: OrderOffer[]) => number; // instead: its own choice on the board (careerSim)
  pickPair?: (pair: PairOffer, offers: OrderOffer[]) => boolean; // takes two at once when they are offered
}
// Speeds with stops, mistakes and turning round in them: 36-42 km/h in whole shifts driven in the real game (Dec 28).
export const PLAYERS: Player[] = [
  { name: 'weak', speed: 9, believes: 0.7, ignores: 0.12, crashes: 1, picky: false },
  { name: 'average', speed: 11, believes: 0.5, ignores: 0.05, crashes: 0.5, picky: false },
  { name: 'good', speed: 13, believes: 0.3, ignores: 0.02, crashes: 0.2, picky: false },
  { name: 'picky', speed: 13, believes: 0.3, ignores: 0.02, crashes: 0.2, picky: true }, // good, and always takes the best-paid offer
  { name: 'slow', speed: 8, believes: 0.5, ignores: 0.05, crashes: 0.5, picky: false }, // average, at ~30 km/h
];
const LIE_CHANCE = 0.45; // per junction with a wrong road (yoldas/lies.ts)
const FINAL_JUNCTIONS = 2; // none this close to the door
const WRONG_MAX = 150; // m a wrong open road may add (SPITE_MAX in yoldas/lies.ts)
const WALL_SECONDS = 6; // s to back out of a closed road
const UTURN_SECONDS = 6; // s a U-turn in a wide street takes, speeding up again included
const SHIFTS = 60;
const catches = [0, 0, 0]; // lies seen through that paid, at the cap, and off the way (no nearer than before)
const junctions = [0, 0, 0, 0]; // passed, those where a lie was possible, right calls followed: turns, straight on
const DT = 0.1;

function career(graph: WorldGraph, p: Player) {
  const rand = seededRandom(4242);
  const shift = createShift(graph, VOICE, rand);
  const week0 = weekView().week;
  const sum = { base: 0, fares: 0, tips: 0, cut: 0, deliveries: 0, cancelled: 0, dodged: 0, followed: 0, total: 0, atCap: 0 };
  const incomes: number[] = [];
  junctions.fill(0);
  catches.fill(0);
  const weeks: string[] = [];
  for (let n = 0; n < SHIFTS; n++) {
    const raise = payRaise();
    playShift(graph, shift, p, rand, (r, cap) => { if (r.tip >= cap) sum.atCap++; });
    const s = shift.state.summary!;
    const base = s.fares / raise + s.tips + s.discoveryBonus + s.driftCash + (s.cardCash ?? 0);
    incomes.push(base);
    sum.base += base;
    sum.fares += s.fares / raise;
    sum.tips += s.tips;
    sum.cut += s.safeCut ?? 0;
    sum.deliveries += s.deliveries;
    sum.cancelled += s.cancelled;
    sum.dodged += s.liesDodged;
    sum.followed += s.liesFollowed;
    if (s.week && s.week.status !== 'running') weeks.push(`${s.week.view.week}:${s.week.view.earned}/${s.week.view.target}${s.week.status === 'reached' ? `+${s.week.safePaid}` : ' MISSED'}`);
  }
  const avg = (v: number) => (v / SHIFTS).toFixed(1);
  incomes.sort((a, b) => a - b);
  console.log(
    `\n${p.name.padEnd(8)} rank-0 income per shift ${avg(sum.base)} (10th..90th percentile ${incomes[Math.floor(SHIFTS * 0.1)].toFixed(0)}..${incomes[Math.floor(SHIFTS * 0.9)].toFixed(0)})` +
    `  fares ${avg(sum.fares)} tips ${avg(sum.tips)} her cut ${avg(sum.cut)}  deliveries ${avg(sum.deliveries)} cancelled ${avg(sum.cancelled)} lies dodged ${avg(sum.dodged)} followed ${avg(sum.followed)} deliveries at the tip cap ${avg(sum.atCap)}  junctions per delivery ${(junctions[0] / sum.deliveries).toFixed(1)}, a lie possible at ${(junctions[1] / sum.deliveries).toFixed(1)}, right turns ${(junctions[2] / sum.deliveries).toFixed(1)} and straights ${(junctions[3] / sum.deliveries).toFixed(1)}, catches paid/at cap/off the way ${catches.join('/')}`,
  );
  console.log(`         weeks from ${week0} (earned/target+safe): ${weeks.join('  ')}`);
}

const nextShift = (shift: ReturnType<typeof createShift>) => {
  shift.startShift();
  shift.pickCity('istanbul');
};
// What a sim may want to follow besides the deliveries (varietySim).
export interface Watch {
  road?(edge: EdgeId, to: NodeId, meters: number): void; // every step of driving
  scene?(id: string): void; // a cutscene the shift asked for, as the game would show it
  board?(state: Readonly<ShiftState>, ms: number): void; // a new board, and how long the step that built it took
  event?(e: ShiftEvent): void;
}

export function playShift(graph: WorldGraph, shift: ReturnType<typeof createShift>, p: Player, rand: () => number, delivered: (r: DeliveryResult, tipCap: number) => void, watch: Watch = {}, begin = nextShift) {
  let target: Place | null = null;
  let edge: EdgeId = 0, s = 0, to: NodeId = 0;
  let stuck = 0; // s standing in a closed road
  let waits = 0; // s turning round in the street
  let speed = 0;
  let impact = 0;
  const place = (x: number, z: number, heading: number) => {
    const at = carPos(graph, x, z, heading);
    [edge, to, s] = [at.edge, at.toward, at.t * graph.edges[at.edge].length];
  };
  const drain = () => {
    for (const e of shift.drain()) {
      watch.event?.(e);
      if (e.type === 'cutscene') watch.scene?.(e.req.scene.id);
      if (e.type === 'tip' && e.reason === 'dodge') catches[e.delta > 0 ? 0 : e.value >= shift.state.mods.tipCap ? 1 : 2]++;
      if (e.type === 'layout') closeStreets(graph, graph.map.traps, e.seed);
      else if (e.type === 'placeCar') place(e.spawn.x, e.spawn.z, e.spawn.heading);
      else if (e.type === 'target') target = e.place;
      else if (e.type === 'delivered') delivered(e.result, shift.state.mods.tipCap);
    }
  };
  const sample = (): CarSample => {
    const ed = graph.edges[edge];
    const d = to === ed.b ? 1 : -1;
    const at = graph.sample(edge, Math.min(1, Math.max(0, s / ed.length)), (-ed.width / 4) * d);
    return { x: at.x, z: at.z, vx: at.dirX * d * speed, vz: at.dirZ * d * speed, heading: Math.atan2(at.dirX * d, at.dirZ * d), speed, impact, drifting: false, beta: 0, driftTime: 0 };
  };
  begin(shift);
  drain();
  let took = 0;
  for (let step = 0; step < 40000; step++) {
    const st = shift.state;
    if (st.phase === 'shiftEnd') return;
    if (st.phase === 'board' && st.offers.length) {
      watch.board?.(st, took);
      const worth = (o: OrderOffer) => (o.baseFare + o.tipStart) / (o.routeLength / p.speed + 12);
      if (st.pair && p.pickPair?.(st.pair, st.offers)) shift.pickPair();
      else shift.pickOffer(p.pick ? p.pick(st.offers) : p.picky ? st.offers.reduce((b, o, k) => (worth(o) > worth(st.offers[b]) ? k : b), 0) : Math.floor(rand() * st.offers.length));
    } else if (st.phase === 'update') shift.closeUpdate();
    else if (st.phase === 'cards') shift.pickCard(Math.floor(rand() * st.cardChoices.length));
    else if (st.phase === 'continue') shift.declineContinue();
    if (st.cutscene) shift.cutsceneDone();
    if (st.order?.doorWait === 'horn') shift.honk();
    drain();
    impact = 0;
    const goal = target as Place | null;
    const pending: NavEvent[] = [];
    if (waits > 0) {
      waits -= DT;
      speed = 0;
    } else if (stuck > 0) {
      stuck -= DT;
      speed = 0;
      if (stuck <= 0) to = graph.other(edge, to);
    } else if (goal && st.phase === 'driving') {
      const ed = graph.edges[edge];
      const fwd = to === ed.b;
      const ahead = (goal.t * ed.length - s) * (fwd ? 1 : -1);
      if (goal.edge === edge && Math.abs(ahead) < 3) {
        speed = 0;
        const c = sample();
        shift.update(DT, { ...c, x: goal.x, z: goal.z });
        drain();
        continue;
      }
      const turning = plan(graph, { edge, t: s / ed.length, toward: to }, goal).kind === 'turn';
      if (turning || (goal.edge === edge && ahead < 0)) to = graph.other(edge, to);
      if (turning) {
        waits = UTURN_SECONDS;
        speed = 0;
        continue;
      }
      speed = p.speed;
      s += speed * DT * (to === ed.b ? 1 : -1);
      watch.road?.(edge, to, speed * DT);
      if (rand() < (p.crashes * speed * DT) / 1000) impact = 4 + rand() * 4;
      const wall = ed.fake ? (ed.blockerT * ed.length - s) * (to === ed.b ? 1 : -1) : Infinity;
      if (ed.fake && Math.abs(wall) < 2) {
        impact = 7;
        stuck = WALL_SECONDS;
        pending.push({ type: 'decision', outcome: 'followLie', node: graph.other(edge, to) }, { type: 'fakeRoadHit', edge, first: true, followed: true });
      }
      if (s > ed.length || s < 0) {
        const n = to;
        const from = graph.other(edge, n);
        const path: EdgeId[] = [];
        routeLeg(graph, { edge, t: n === ed.b ? 1 : 0, toward: n }, goal, path);
        const best = path[0];
        const left = (x: EdgeId) => routeLeg(graph, { edge: x, t: graph.edges[x].a === n ? 0 : 1, toward: graph.other(x, n) }, goal).length;
        const others = graph.nodes[n].edges.filter((x) => x !== edge && x !== best);
        // A wrong road worth sending someone down: closed, or longer but not a trip around the city, nor put right by turning back.
        const wrong = others.filter((x) => graph.edges[x].fake || (!turnsInside(graph, n, x, goal) && left(x) > left(best) + 5 && left(x) < left(best) + WRONG_MAX));
        const wrongOpen = wrong.filter((x) => !graph.edges[x].fake);
        junctions[0]++;
        if (wrong.length && path.length > FINAL_JUNCTIONS) junctions[1]++;
        let next = best;
        let outcome: DecisionOutcome = 'followTruth';
        if (wrong.length && path.length > FINAL_JUNCTIONS && rand() < LIE_CHANCE) {
          outcome = 'dodgeLie';
          if (rand() < p.believes) [next, outcome] = [wrong[Math.floor(rand() * wrong.length)], 'followLie'];
        } else if (wrongOpen.length && rand() < p.ignores) [next, outcome] = [wrongOpen[Math.floor(rand() * wrongOpen.length)], 'ignoreTruth'];
        edge = next;
        const ne = graph.edges[edge];
        s = ne.a === n ? 0 : ne.length;
        to = graph.other(edge, n);
        const said = graph.turn(from, n, to);
        shift.onNavEvent({ type: 'command', command: { node: n, said, meantEdge: next, isLie: false, tell: null, arriveSide: null } });
        if (outcome === 'followTruth' && others.length > 0) junctions[said === 'straight' ? 3 : 2]++;
        if (!ne.fake) pending.push({ type: 'decision', outcome, node: n, bend: others.length === 0 });
      }
    } else speed = 0;
    const t0 = performance.now();
    shift.update(DT, sample());
    took = performance.now() - t0;
    for (const e of pending) shift.onNavEvent(e);
    if (impact > 0) shift.applyDamage((impact - 2) * activeVehicle().damageMul);
    drain();
  }
  throw new Error(`shift never ended: ${shift.state.phase}, ${shift.state.order?.offer.item.id ?? 'no order'}`);
}
