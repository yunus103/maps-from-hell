// How different the shifts of a career are, measured through the real shift code: road driven before, how often a kind of
// job, a customer, a shop or a door comes back, and which cutscenes play when. One career per process (the saves are
// module state); it prints one JSON line. tools/varietyRuns.mjs runs many of them and prints the table.
import { existsSync, readFileSync } from 'node:fs';
import { createRoadGraph, loadMap } from '../src/world/roadGraph';
import { districtAt, setDistrictData } from '../src/world/districtMap';
import { withMurals } from '../src/world/trapLayout';
import { createShift, seededRandom } from '../src/game/shift';
import { payRaise } from '../src/game/week';
import { SPOTS } from '../src/game/startSpots';
import type { OrderOffer } from '../src/game/types';
import { PLAYERS, VOICE, playShift, type Player } from './orderSim';

const special = (o: OrderOffer): boolean => o.mission?.kind === 'regular' || o.mission?.kind === 'special';
/** The kind of job as a player would name it: the same one again is what feels repeated. */
export function family(o: OrderOffer): string {
  const m = o.mission;
  if (!m) return o.item.passenger ? `ride:${o.item.passenger}` : 'plain';
  return m.kind === 'vehicle' || m.kind === 'big' ? `${m.kind}:${m.job}` : m.kind === 'regular' ? `regular:${m.regular}` : `special:${m.special}`;
}

export interface ShiftReport {
  income: number; // ₺ earned, repairs not taken off, without the rank's raise
  jobs: number; // accepted
  done: number;
  known: number; // share of the metres driven on a street and in a direction driven in an earlier shift
  last3: number; // ...in one of the last three shifts
  last1: number; // ...in the shift before
  seen: number; // share of the city's streets, each direction for itself, driven so far
  families: string[]; items: string[]; shops: number[]; doors: number[]; customers: string[]; districts: string[];
  scenes: string[]; sceneAt: { order: number; time: number }[]; // the order it played on, s into the shift
  boardMs: number[];
  pairs: number[]; // boards that offered two at once, 1 = taken
  taste: number[]; // of the one-time trial: 1 = taken, m of its round
}

export async function run(name = 'average', shifts = 10, seed = 11) {
  Object.assign(globalThis, {
    location: new URL('http://localhost/'),
    fetch: async (u: string) => {
      const f = `public/${String(u).replace(/^\//, '')}`;
      return existsSync(f) ? new Response(readFileSync(f), { headers: { 'content-type': 'application/json' } }) : new Response(null, { status: 404 });
    },
  });
  const graph = createRoadGraph(await loadMap());
  setDistrictData(graph.map);
  withMurals(graph);
  for (const s of SPOTS) {
    const at = graph.locate(s.x, s.z);
    if (at.kind !== 'edge' || graph.map.traps.some((t) => t.edge === at.edge)) console.log(`start ${s.id} is not on a street that is always open`);
    const near = Math.min(...graph.places.map((q) => Math.hypot(q.x - s.x, q.z - s.z)));
    if (near < 25) console.log(`start ${s.id} is ${near.toFixed(0)} m from an address`);
  }
  const rand = seededRandom(Number(seed));
  const base = PLAYERS.find((q) => q.name === name)!;
  // As in careerSim: a story card is taken most of the time, whatever else is on the board.
  const story = name === 'weak' ? 0.5 : 0.85;
  const lastDriven = new Map<string, number>(); // street and direction -> last shift it was driven in
  const twoWay = graph.edges.reduce((sum, e) => sum + e.length * (e.oneWay ? 1 : 2), 0);
  const out: ShiftReport[] = [];
  let r: ShiftReport;
  const took = (o: OrderOffer) => {
    r.families.push(family(o));
    r.items.push(o.item.id);
    if (o.pickup.kind === 'shop') r.shops.push(o.pickup.id);
    r.doors.push(o.dropoff.id);
    r.customers.push(o.customer?.en ?? '');
    r.districts.push(districtAt(o.dropoff.x, o.dropoff.z) ?? '');
  };
  const p: Player = {
    ...base,
    pickPair(pair, offers) {
      const yes = !offers.some(special) && rand() < 0.5;
      r.pairs.push(yes ? 1 : 0);
      if (pair.taste) r.taste.push(yes ? 1 : 0, Math.round(pair.length));
      if (yes) pair.orders.forEach(took);
      return yes;
    },
    pick(offers) {
      const at = offers.findIndex(special);
      const worth = (o: OrderOffer) => (o.baseFare + o.tipStart) / (o.routeLength / base.speed + 12);
      const rest = offers.map((_, i) => i).filter((i) => !special(offers[i]));
      const i = at >= 0 && (!rest.length || rand() < story) ? at
        : base.picky ? rest.reduce((b, k) => (worth(offers[k]) > worth(offers[b]) ? k : b)) : rest[Math.floor(rand() * rest.length)];
      took(offers[i]);
      return i;
    },
  };
  const shift = createShift(graph, VOICE, rand);
  for (let n = 1; n <= Number(shifts); n++) {
    r = { income: 0, jobs: 0, done: 0, known: 0, last3: 0, last1: 0, seen: 0, families: [], items: [], shops: [], doors: [], customers: [], districts: [], scenes: [], sceneAt: [], boardMs: [], pairs: [], taste: [] };
    const raise = payRaise();
    const now = new Map<string, number>();
    let all = 0;
    playShift(graph, shift, p, rand, () => {}, {
      road(edge, to, m) {
        const key = `${edge}:${to}`;
        const last = lastDriven.get(key);
        all += m;
        if (last !== undefined) r.known += m;
        if (last !== undefined && n - last <= 3) r.last3 += m;
        if (last === n - 1) r.last1 += m;
        now.set(key, n);
      },
      scene(id) {
        r.scenes.push(id);
        r.sceneAt.push({ order: r.families.length, time: shift.state.clock01 * 600 });
      },
      board: (_, ms) => void r.boardMs.push(ms),
    });
    for (const [k, v] of now) lastDriven.set(k, v);
    const s = shift.state.summary!;
    r.income = s.total + s.repairs + s.repairBill - s.fares * (1 - 1 / raise);
    r.jobs = r.families.length;
    r.done = s.deliveries;
    r.known /= all;
    r.last3 /= all;
    r.last1 /= all;
    r.seen = [...lastDriven.keys()].reduce((sum, k) => sum + graph.edges[Number(k.split(':')[0])].length, 0) / twoWay;
    out.push(r);
  }
  console.log(`@@${JSON.stringify({ name, seed, shifts: out })}`);
}
