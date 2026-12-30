// How often each dare of game/goals.ts gets done, played through the real shift code by orderSim's made-up players: every
// goal at every level is counted side by side in the same shifts. Then what the real one-a-shift dares paid.
//   run(player, shifts, seed)        everything at once; the player takes any order on the board
//   aim(player, shifts, seed)        goals about what is aboard: one career per goal by a player who picks for it
//   pay(player, shifts, seed)              a whole career from week 1: done rate, ₺ and what it does to the weeks
// Rank and vehicle come from the save it is started with (mfh.week.v1, mfh.garage.v1).
// The bots cannot drift or squeeze past traffic: those goals show as "-".
// node tools: see careerSim.ts for how to call an exported function.
import { existsSync, readFileSync } from 'node:fs';
import { createRoadGraph, loadMap, type WorldGraph } from '../src/world/roadGraph';
import { setDistrictData } from '../src/world/districtMap';
import { withMurals } from '../src/world/trapLayout';
import { createShift, seededRandom } from '../src/game/shift';
import { GOALS, LEVELS, runGoal, type GoalRun } from '../src/game/goals';
import { goalDay } from '../src/game/goalWatch';
import type { NavEvent, CarSample, OrderOffer, Shift, ShiftEvent } from '../src/game/types';
import { PLAYERS, VOICE, playShift, type Player } from './orderSim';

const BLIND = new Set(['sideways', 'rubber', 'slide', 'by_a_hair']);
const FOOD = ['kebab', 'lahmacun', 'bakery', 'icecream'];
const WANTS: Record<string, (o: OrderOffer, had: Set<string>) => boolean> = {
  gentle: (o) => o.package === 'fragile',
  vip: (o) => o.package === 'passenger',
  lifter: (o) => o.package === 'heavy',
  hungry: (o) => FOOD.includes(o.item.shop ?? ''),
  mixed: (o, had) => !had.has(o.package),
  long_haul: (o) => o.routeLength >= 1700,
  both_sides: (o) => !!o.crossing,
  big_job: (o) => o.mission?.kind === 'big',
  big_bite: (o) => o.baseFare >= 140,
  no_breaks: (o) => o.routeLength < 900,
  assembly: (o) => o.routeLength < 700,
  night_owl: (o) => o.routeLength < 900,
  early_bird: (o) => o.routeLength < 900,
  face_first: () => false, // believes nearly everything
  furious: () => false, // does the opposite of nearly everything
};

async function world(): Promise<WorldGraph> {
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
  return graph;
}

const playerOf = (name: string): Player => PLAYERS.find((p) => p.name === name)!;

// The shift with every goal counting along, as watchers.ts would call them.
function counted(graph: WorldGraph, shift: Shift, runs: Map<string, GoalRun>, done: Set<string>): Shift {
  const each = (f: (r: GoalRun) => void) => {
    for (const [key, r] of runs) {
      if (done.has(key)) continue;
      f(r);
      if (r.memo.n >= r.target) done.add(key);
    }
  };
  return {
    ...shift,
    onNavEvent(e: NavEvent) {
      each((r) => r.nav(e));
      shift.onNavEvent(e);
    },
    update(dt: number, car: CarSample) {
      shift.update(dt, car);
      if (shift.state.phase === 'driving' && !shift.state.cutscene) each((r) => r.tick(dt, car));
    },
    drain() {
      const out = shift.drain();
      for (const e of out as ShiftEvent[]) {
        if (e.type === 'phase' && e.phase === 'board' && !runs.size) {
          const day = goalDay(shift.state);
          for (const g of GOALS) for (let l = 0; l < LEVELS; l++) {
            const need = g.need(day, l);
            if (need > 0) runs.set(`${g.id}|${l}`, runGoal(g, need, graph, shift.state));
          }
        }
        each((r) => r.event(e));
      }
      return out;
    },
  };
}

type Tally = Map<string, { could: number; did: number; params: Set<number> }>;

function shifts(graph: WorldGraph, p: Player, n: number, seed: number, tally: Tally, only?: string) {
  const rand = seededRandom(seed);
  const base = createShift(graph, VOICE, rand);
  const had = new Set<string>();
  const want = only ? WANTS[only] : undefined;
  const bot: Player = want
    ? { ...p, ...(only === 'face_first' ? { believes: 0.9 } : only === 'furious' ? { believes: 0, ignores: 0.5 } : {}), pick: (offers) => { const i = offers.findIndex((o) => want(o, had)); return i >= 0 ? i : Math.floor(rand() * offers.length); }, pickPair: () => only === 'double' }
    : { ...p, pickPair: () => only === 'double' || rand() < 0.3 };
  for (let k = 0; k < n; k++) {
    const runs = new Map<string, GoalRun>();
    const done = new Set<string>();
    had.clear();
    playShift(graph, counted(graph, base, runs, done), bot, rand, (r) => void had.add(r.offer.package));
    for (const [key, r] of runs) {
      if (only && !key.startsWith(`${only}|`)) continue;
      const t = tally.get(key) ?? tally.set(key, { could: 0, did: 0, params: new Set() }).get(key)!;
      t.could++;
      t.params.add(r.param);
      if (done.has(key)) t.did++;
    }
  }
}

function print(tally: Tally, ids: string[], n: number) {
  for (const id of ids) {
    const cells = [0, 1, 2].map((l) => {
      const t = tally.get(`${id}|${l}`);
      if (!t) return 'never'.padEnd(18);
      const ps = [...t.params].sort((a, b) => a - b);
      const rate = BLIND.has(id) ? '  -' : `${String(Math.round((100 * t.did) / t.could)).padStart(3)}`;
      return `${rate}% (${ps.length > 1 ? `${ps[0]}..${ps[ps.length - 1]}` : ps[0]}${t.could < n ? `, ${t.could}/${n}` : ''})`.padEnd(18);
    });
    console.log(`${id.padEnd(13)} ${cells.join(' ')}`);
  }
}

export async function run(name = 'average', n = 40, seed = 7) {
  const graph = await world();
  const tally: Tally = new Map();
  shifts(graph, playerOf(name), Number(n), Number(seed), tally);
  console.log(`${name}: easy, normal, hard; done in % of the shifts where it was possible (the number asked for)`);
  print(tally, GOALS.map((g) => g.id), Number(n));
}

export async function aim(name = 'average', n = 25, seed = 7) {
  const graph = await world();
  const tally: Tally = new Map();
  for (const id of [...Object.keys(WANTS), 'double']) shifts(graph, playerOf(name), Number(n), Number(seed), tally, id);
  console.log(`${name}, picking orders for the goal:`);
  print(tally, [...Object.keys(WANTS), 'double'], Number(n));
}

export async function pay(name = 'average', n = 19, seed = 7) {
  const graph = await world();
  const rand = seededRandom(Number(seed));
  const shift = createShift(graph, VOICE, rand);
  let income = 0, reward = 0, done = 0, given = 0, weeks = 0, lost = 0;
  const seen: string[] = [];
  for (let k = 0; k < Number(n); k++) {
    playShift(graph, shift, playerOf(name), rand, () => undefined);
    const s = shift.state.summary!;
    income += s.total + s.repairs + s.repairBill;
    if (s.goal) {
      given++;
      seen.push(`${s.goal.id}${s.goal.done ? '+' : `(${Math.round(s.goal.have * 10) / 10}/${s.goal.target})`}`);
      if (s.goal.done) [done, reward] = [done + 1, reward + s.goal.reward];
    }
    const w = s.week!;
    if (w.status === 'reached') weeks++;
    else if (w.status === 'missed') lost++;
  }
  console.log(`${name} ${seed}: dares ${done}/${given}, income ${Math.round(income / Number(n))} a shift, of it dares ${Math.round(reward / Number(n))} = ${((100 * reward) / (income - reward)).toFixed(1)} %; weeks reached ${weeks}, missed ${lost}\n  ${seen.join(' ')}`);
}
