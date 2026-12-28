// What the intro stages, without any view code: the streets it drives, a driver that keeps the car on them on time,
// and the made-up shift numbers the real HUD, order board and end slip are fed with. ui/intro.ts plays it.
import type { DriveInput } from '../../input';
import { ITEMS } from '../orders';
import { PASSENGERS } from '../passengers';
import { BASE_MODIFIERS, type ActiveOrder, type NavView, type NodeId, type OrderOffer, type RoadGraph, type ShiftState, type ShiftSummary } from '../types';
import { RANKS, UNLOCKS, type ShiftProgress } from '../progression';
import { clockText } from '../shift';
import type { IntroBeatId } from './script';

// Length of each Turkish clip (s). The staging's cues are written on these; a voice of another length stretches them.
export const BEAT_SECONDS: Record<IntroBeatId, number> = {
  hello: 5.44, board: 8, fired: 5.2, trust: 5.68, lie: 7.36, tells: 10.64, mood: 9.2, wallet: 6.56, ranks: 5.68, top: 5.84, go: 4.16,
};

// ---------- streets ----------

// Ordinary back streets of the start district as node lists (city.json), none of them on a landmark or a square.
// The fake streets are the FTUE layout's (seed 0): 42–55 ends in road bollards, 22–36 and 46–48 are the other two it hits.
export const ROUTES = {
  hello: [61, 59, 60],
  board: [43, 56, 57],
  fired: [57, 44, 43],
  trust: [50, 49, 48, 47, 42, 43],
  wreck: [37, 36, 22],
  lie: [57, 56, 55, 42],
  dodge: [57, 56, 55, 48],
  tells: [39, 44, 43, 42],
  mood: [56, 43, 41, 38],
  spite: [50, 49, 48, 46],
} satisfies Record<string, NodeId[]>;

const STEP = 1; // m between path points
const LANE = 0.23; // of the street's width, right of the middle (one-way streets: the middle)
const CORNER_ROOM = 2; // m of straight lane given to a turn, past the junction's radius
const CORNER_ACC = 5; // m/s² sideways in a turn
const BRAKE = 4; // m/s² the plan slows down with

export interface Path {
  x: number[]; z: number[]; y: number[];
  heading: number[];
  nodeAt: number[]; // m along the path at each node of the route
  length: number;
}

export function buildPath(graph: RoadGraph, nodes: readonly NodeId[]): Path {
  const pts: { x: number; y: number; z: number }[] = [];
  const marks: number[] = [0]; // index into pts of each node
  let prev: { x: number; y: number; z: number; dx: number; dz: number } | null = null;
  for (let k = 0; k + 1 < nodes.length; k++) {
    const [a, b] = [nodes[k], nodes[k + 1]];
    const id = graph.nodes[a].edges.find((e) => graph.other(e, a) === b)!;
    const e = graph.edges[id];
    const fwd = e.a === a;
    const lane = e.oneWay ? 0 : e.width * LANE;
    const at = (s: number) => {
      const q = graph.sample(id, (fwd ? s : e.length - s) / e.length, fwd ? -lane : lane);
      return { x: q.x, y: q.y, z: q.z, dx: fwd ? q.dirX : -q.dirX, dz: fwd ? q.dirZ : -q.dirZ };
    };
    const from = k === 0 ? 0 : graph.nodes[a].radius + CORNER_ROOM;
    const to = e.length - (k + 2 === nodes.length ? 0 : graph.nodes[b].radius + CORNER_ROOM);
    const first = at(from);
    if (prev) {
      // The turn: a cubic between the two lanes' ends.
      const p0 = prev;
      const d = Math.hypot(first.x - p0.x, first.z - p0.z);
      const h = d * 0.39;
      const n = Math.max(2, Math.round(d / STEP));
      for (let i = 1; i < n; i++) {
        const t = i / n, u = 1 - t;
        const [w0, w1, w2, w3] = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t];
        if (i === Math.round(n / 2)) marks.push(pts.length);
        pts.push({
          x: w0 * p0.x + w1 * (p0.x + p0.dx * h) + w2 * (first.x - first.dx * h) + w3 * first.x,
          y: p0.y + (first.y - p0.y) * t,
          z: w0 * p0.z + w1 * (p0.z + p0.dz * h) + w2 * (first.z - first.dz * h) + w3 * first.z,
        });
      }
    }
    for (let s = from; s < to; s += STEP) pts.push(at(s));
    prev = at(to);
  }
  pts.push(prev!);
  marks.push(pts.length - 1);
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z));
  // Back to even steps, so an index is a distance.
  const out: Path = { x: [], y: [], z: [], heading: [], nodeAt: marks.map((i) => cum[i]), length: cum[cum.length - 1] };
  for (let s = 0, i = 1; s <= out.length; s += STEP) {
    while (i < pts.length - 1 && cum[i] < s) i++;
    const t = (s - cum[i - 1]) / Math.max(cum[i] - cum[i - 1], 1e-6);
    const [p, q] = [pts[i - 1], pts[i]];
    out.x.push(p.x + (q.x - p.x) * t);
    out.y.push(p.y + (q.y - p.y) * t);
    out.z.push(p.z + (q.z - p.z) * t);
  }
  const n = out.x.length;
  for (let i = 0; i < n; i++) {
    const [a, b] = [Math.max(i - 1, 0), Math.min(i + 1, n - 1)];
    out.heading.push(Math.atan2(out.x[b] - out.x[a], out.z[b] - out.z[a]));
  }
  return out;
}

const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);

export interface Driver {
  start: { x: number; y: number; z: number; heading: number; speed: number };
  path: Path;
  at(): number; // m along the path
  drive(t: number, car: { x: number; z: number; heading: number; speed: number }): DriveInput;
}

// Drives `path` so the car is `event.s` metres along it `event.t` seconds after the cut, at about `speed` between turns.
export function createDriver(path: Path, speed: number, event: { s: number; t: number }): Driver {
  const n = path.x.length;
  const v: number[] = [];
  for (let i = 0; i < n; i++) {
    const [a, b] = [Math.max(i - 3, 0), Math.min(i + 3, n - 1)];
    const bend = Math.abs(wrap(path.heading[b] - path.heading[a])) / Math.max((b - a) * STEP, STEP);
    v.push(Math.min(speed, Math.sqrt(CORNER_ACC / Math.max(bend, 1e-3))));
  }
  for (let i = n - 2; i >= 0; i--) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] ** 2 + 2 * BRAKE * STEP));
  for (let i = 1; i < n; i++) v[i] = Math.min(v[i], Math.sqrt(v[i - 1] ** 2 + 2 * BRAKE * STEP));
  // Plan time at each point, 0 at the event; the start is where the plan was event.t before it.
  const time = [0];
  for (let i = 1; i < n; i++) time.push(time[i - 1] + (2 * STEP) / (v[i - 1] + v[i]));
  const lookup = (xs: number[], key: number) => { // index (fractional) at which the rising list reaches key
    let i = 1;
    while (i < n - 1 && xs[i] < key) i++;
    return clamp(i - 1 + (key - xs[i - 1]) / Math.max(xs[i] - xs[i - 1], 1e-6), 0, n - 1);
  };
  const val = (xs: number[], f: number) => {
    const i = Math.min(Math.floor(f), n - 2);
    return xs[i] + (xs[i + 1] - xs[i]) * (f - i);
  };
  const eventTime = val(time, clamp(event.s / STEP, 0, n - 1));
  const s0 = lookup(time, eventTime - event.t);
  const i0 = Math.round(s0);
  let near = i0;
  return {
    path,
    start: { x: path.x[i0], y: path.y[i0], z: path.z[i0], heading: path.heading[i0], speed: v[i0] },
    at: () => near * STEP,
    drive(t, car) {
      for (let i = near, best = Infinity; i < Math.min(near + 12, n); i++) {
        const d = (path.x[i] - car.x) ** 2 + (path.z[i] - car.z) ** 2;
        if (d < best) [best, near] = [d, i];
      }
      const planned = lookup(time, eventTime - event.t + t);
      const target = clamp(val(v, planned) + (planned * STEP - near * STEP) * 1.2, 0, speed * 1.35);
      const ahead = Math.min(near + Math.round((3.5 + 0.4 * car.speed) / STEP), n - 1);
      const [dx, dz] = [path.x[ahead] - car.x, path.z[ahead] - car.z];
      const [fx, fz] = [Math.sin(car.heading), Math.cos(car.heading)];
      const off = Math.atan2(dx * fz - dz * fx, dx * fx + dz * fz); // + = to the left
      const slow = target - car.speed;
      return {
        steer: clamp(off * 2, -1, 1),
        throttle: clamp(slow * 0.45 + 0.15, 0, 1),
        brake: slow < -0.8 ? clamp(-slow * 0.3, 0, 1) : 0,
        handbrake: false,
        reset: false,
      };
    },
  };
}

// ---------- the shift on show ----------

// Three tickets a first board could deal: a plain one, a fragile one, a passenger. Negative ids: never a real order's.
export function introOffers(graph: RoadGraph): OrderOffer[] {
  const homes = graph.places.filter((p) => p.kind === 'home' && p.name.en.endsWith(' Apt.'));
  const make = (id: number, item: string, home: number, km: number, fare: number, tip: number): OrderOffer => {
    const def = ITEMS.find((i) => i.id === item)!;
    const passenger = def.passenger;
    return {
      id, item: def, package: def.package, long: false,
      pickup: passenger ? homes[home + 3] : graph.places.find((p) => p.shop === def.shop)!,
      dropoff: homes[home],
      routeLength: km * 1000, expectedTime: km * 95, baseFare: fare, tipMax: tip,
      customer: passenger ? PASSENGERS[passenger].name : undefined,
    };
  };
  return [make(-1, 'doner', 0, 0.8, 64, 32), make(-2, 'cake', 1, 1.1, 78, 48), make(-3, 'p_teyze', 2, 1.4, 96, 40)];
}

export function introShift(): ShiftState {
  return {
    phase: 'driving', pausedFrom: null, city: 'istanbul', clock01: 0, clockText: clockText(0), money: 0, rating: 5, health: 100,
    multiplier: 1, deliveries: 0, safe: 0, week: null, order: null, offers: [], updateChoices: [], activeUpdates: [], mods: { ...BASE_MODIFIERS },
    summary: null, continueUsed: false, unranked: false, pendingEnd: null, daily: null, repairFree: false, locked: null, cutscene: null,
  };
}

export const introOrder = (offer: OrderOffer): ActiveOrder => ({
  offer, phase: 'toDropoff', elapsed: 0, tipNow: offer.tipMax, packageHealth: 100, tipBonus: 0,
});

export function introNav(): NavView {
  return { icon: 'none', distance: null, distanceText: null, glitch: false, target: 'dropoff', mood: 0, dest: null, car: { x: 0, z: 0, heading: 0 } };
}

const SLIPS = {
  time: { fares: 640, tips: 210, discoveries: 2, discoveryBonus: 40, repairBill: 90, deliveries: 8, bestMultiplier: 2.5, trusted: 21, liesDodged: 5, liesFollowed: 2 },
  towed: { fares: 130, tips: 50, discoveries: 0, discoveryBonus: 0, repairBill: 90, deliveries: 2, bestMultiplier: 1.5, trusted: 6, liesDodged: 1, liesFollowed: 1 },
};
export function introSummary(reason: 'time' | 'towed'): ShiftSummary {
  const slip = SLIPS[reason];
  const total = slip.fares + slip.tips + slip.discoveryBonus - slip.repairBill;
  return {
    ...slip, reason, cancelled: 1, adIncome: 0, total, wallet: total, best: 1060, driftScore: 0, bestChain: 1, driftCash: 0, repairs: 0,
    pedsHit: 0, unranked: false, bestDrift: 0, unfinished: null, rating: 4.4,
  };
}

// A first shift that earns the first promotion.
export function introProgress(): ShiftProgress {
  const view = (rank: number, points: number) => ({ rank: RANKS[rank], points, next: RANKS[rank + 1], shifts: 1 });
  return { pointsGained: 36, before: view(0, 0), after: view(1, 36), rankUps: [RANKS[1]], unlocked: UNLOCKS[1].filter((u) => u.kind === 'vehicle') };
}
