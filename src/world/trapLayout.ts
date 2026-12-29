import type { BlockerKind, RoadEdge, RoadGraph } from '../game/types';
import { districtAt } from './districtMap';
import { MAP_ID } from './mapSelect';
import { FTUE_SEED, setback as mouth, type WorldGraph } from './roadGraph';
import spotsJson from './muralSpots.json?raw';

// Which streets are closed: the candidates, where on its street each blocker stands, and the week's choice from a
// seed. Plain data in, plain data out: traps.ts builds what this picks, the simulations in tools/ measure it.

const SPOT_SNAP = 3; // m: a mural spot sits on the street whose centreline passes this close

// Map candidates left out: a set piece there leaves a way around it over an open square.
const UNFIT: Record<string, number[]> = { besiktas: [43, 144] };
// Streets the map does not list but could: no place on them, and deliveries often pass their ends.
const EXTRA: Record<string, { edge: number; kinds: [BlockerKind, BlockerKind] }[]> = {
  besiktas: [
    { edge: 38, kinds: ['pit', 'market'] }, // Acısu Sokağı
    { edge: 57, kinds: ['teagarden', 'pit'] }, // Hattat Tahsin Sokağı
    { edge: 87, kinds: ['market', 'bollards'] }, // Maşuklar Yokuşu Sokağı
    { edge: 149, kinds: ['wedding', 'van'] }, // Maliye Caddesi
    { edge: 154, kinds: ['teagarden', 'van'] }, // Galata Şarap İskelesi Sokağı
    { edge: 156, kinds: ['parking', 'wedding'] }, // Ali Paşa Değirmeni Sokağı
  ],
};

// The career opens with a lie into a painted wall (game/firstShift.ts). The first week always has this one up, and the
// streets toward it open: one of them could have a wall of its own, and two in a row are one too many. The first shift
// starts at `start`, one block from the usual spot, in a street too narrow for a U-turn: whatever the first job is, the
// honest way leads past the wall.
interface Opening { wall: string; open: number[]; start: { edge: number; toward: number; t: number } }
const OPENING: Record<string, Opening> = {
  besiktas: { wall: 'suleyman_seba', open: [31, 32, 34, 36, 39], start: { edge: 31, toward: 27, t: 0.4 } },
};
export const openingStart = (): Opening['start'] | null => OPENING[MAP_ID]?.start ?? null;

type Spot = { id: string; x: number; z: number };
const SPOTS: Spot[] = (JSON.parse(spotsJson) as Record<string, Spot[]>)[MAP_ID] ?? [];

// Chance a street's second set piece comes first; those are mostly the late-reveal kinds.
const SECOND_KIND = 0.6;

function mulberry32(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// How a week looks: MURALS painted walls spread over the districts, then up to MAIN closed streets long enough for YOLDAŞ
// to lie someone into (LIE_RUN), then short ones up to CLOSED in all.
const MURALS = [3, 4];
const MAIN = 16;
const CLOSED = 24;
const LIE_RUN = 25.5; // m from a junction to the blocker (a little over FAKE_MIN_BLOCKER, game/yoldas/lies.ts)
const DETOUR = 350; // m a closed street may cost whoever wanted through it

// Every node keeps at least two true streets, so no junction becomes a dead end, and the way around each closed street
// stays short, so every place has a true route and no delivery turns into a tour of the city.
function layoutOk(graph: RoadGraph, fake: Set<number>): boolean {
  if (graph.nodes.some((n) => n.edges.filter((id) => !fake.has(id)).length < 2)) return false;
  for (const id of fake) if (wayAround(graph, fake, graph.edges[id]) > graph.edges[id].length + DETOUR) return false;
  return true;
}

// Shortest open way between the ends of a closed street (label-correcting search: a few dozen junctions at most).
function wayAround(graph: RoadGraph, fake: Set<number>, e: RoadEdge): number {
  const max = e.length + DETOUR;
  const best = new Map([[e.a, 0]]);
  const queue = [e.a];
  for (const n of queue) {
    for (const id of graph.nodes[n].edges) {
      if (fake.has(id)) continue;
      const o = graph.other(id, n);
      const d = best.get(n)! + graph.edges[id].length;
      if (d > max || d >= (best.get(o) ?? Infinity)) continue;
      best.set(o, d);
      queue.push(o);
    }
  }
  return best.get(e.b) ?? Infinity;
}

// Optional placement hints the map may add to a candidate; `mural` = the authored spot's id (t is the spot's).
export type Candidate = WorldGraph['map']['traps'][number] & { tMin?: number; tMax?: number; mural?: string };

const SHORT = 55; // m: streets with hardly any run-up
const RUN_TURN = 0.26; // rad: a straight run-up ends where the heading turns more than this
const FAR_RUN = 20; // m the blocker keeps from the far junction mouth
const FAR_BRAKE = 12; // m, on a short street
const BEND = 4; // m either way
const BEND_MAX = 0.2; // rad

const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);
const angle = (a: number, b: number) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));
const heading = (p: number[], q: number[]) => Math.atan2(q[0] - p[0], q[2] - p[2]);

// Arc length from one end before the edge first bends away from its starting heading.
function straightRun(e: RoadEdge, fromA: boolean): number {
  const pts = fromA ? e.pts : [...e.pts].reverse();
  const h0 = heading(pts[0], pts[1]);
  let run = 0;
  for (let i = 1; i < pts.length; i++) {
    if (angle(heading(pts[i - 1], pts[i]), h0) > RUN_TURN) break;
    run += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][2] - pts[i - 1][2]);
  }
  return run;
}

// Blocker spot: far enough past the junction mouth (where the curb starts) for the car to get up to speed, measured
// from the end with the longer straight run-up, where the lie is most likely told from. A street too short for that gets
// it as soon as a lie from there works, or in the middle if the far end would then be left without room to brake.
export function blockerT(graph: WorldGraph, c: Candidate, e: RoadEdge): number {
  const fromA = straightRun(e, true) >= straightRun(e, false);
  const far = e.length - mouth(graph, e.id, fromA ? e.b : e.a); // the far mouth
  let s = e.length / 2;
  if (e.length >= SHORT) {
    const d = clamp(25 + 0.4 * (e.length - 40), 25, 45);
    // Past the middle is fine (the lie comes from this end), but a car from the far end still gets a run-up.
    s = Math.min(mouth(graph, e.id, fromA ? e.a : e.b) + d, Math.max(far - FAR_RUN, s));
  } else if (s < LIE_RUN && far - LIE_RUN >= FAR_BRAKE) s = LIE_RUN;
  // Set pieces are straight and as deep as BEND: in a bend the sidewalk would run through them.
  const bend = (at: number) => angle(headingAt(graph, e, at - BEND), headingAt(graph, e, at + BEND));
  const near = mouth(graph, e.id, fromA ? e.a : e.b) + FAR_BRAKE;
  let best = fromA ? s : e.length - s;
  if (bend(best) > BEND_MAX) {
    for (let d = 1; d < e.length / 2; d++) {
      const ok = [best - d, best + d].find((at) => {
        const from = fromA ? at : e.length - at;
        return from >= near && from <= far - FAR_BRAKE && bend(at) <= BEND_MAX;
      });
      if (ok === undefined) continue;
      best = ok;
      break;
    }
  }
  return clamp(best / e.length, c.tMin ?? 0, c.tMax ?? 1);
}

function headingAt(graph: WorldGraph, e: RoadEdge, s: number) {
  const p = graph.sample(e.id, s / e.length);
  return Math.atan2(p.dirX, p.dirZ);
}

// What closes a street: one of the map's two kinds for it, unless this layout has shown enough of that; then whatever it
// has shown least. Plain walls look placed and a mural only stands at its authored spot, so neither is ever drawn here;
// short streets take kinds that stay hidden until close.
const LATE: BlockerKind[] = ['wedding', 'van', 'parking', 'teagarden'];
const OPEN: BlockerKind[] = [...LATE, 'pit', 'market', 'bollards'];
const ENOUGH = 3; // of one kind per layout
function pickKind(c: Candidate, e: RoadEdge, shown: Map<BlockerKind, number>, rand: () => number): BlockerKind {
  const count = (k: BlockerKind) => shown.get(k) ?? 0;
  const pool = e.length < SHORT ? LATE : OPEN;
  const own = (rand() < SECOND_KIND ? [1, 0] : [0, 1]).map((v) => c.kinds[v]);
  const some = pool[Math.floor(rand() * pool.length)]; // decides between equals
  const k = own.find((o) => (pool.includes(o) || (o === 'stairs' && pool === OPEN)) && count(o) < ENOUGH)
    ?? pool.reduce((best, o) => (count(o) < count(best) ? o : best), some);
  shown.set(k, count(k) + 1);
  return k;
}

// Nearest centreline point of edge e to (x, z): arc fraction and distance.
function nearestOn(e: RoadEdge, x: number, z: number) {
  let best = { t: 0, d: Infinity };
  for (let i = 1; i < e.pts.length; i++) {
    const p = e.pts[i - 1];
    const q = e.pts[i];
    const dx = q[0] - p[0];
    const dz = q[2] - p[2];
    const l2 = dx * dx + dz * dz;
    const u = l2 > 0 ? clamp(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0, 1) : 0;
    const d = Math.hypot(p[0] + dx * u - x, p[2] + dz * u - z);
    if (d < best.d) best = { t: (e.cum[i - 1] + u * (e.cum[i] - e.cum[i - 1])) / e.length, d };
  }
  return best;
}

// The map's candidates with the authored mural spots merged in. A spot's street shows its mural there or, in other
// weeks, one of its other set pieces; a street the map has no candidate on only ever gets the mural. Written back to the
// map so parked cars, carts and bus stops keep clear.
export function withMurals(graph: WorldGraph): Candidate[] {
  const list: Candidate[] = [
    ...graph.map.traps.filter((c) => !UNFIT[MAP_ID]?.includes(c.edge)),
    ...(EXTRA[MAP_ID] ?? []).map((c) => ({ ...c, t: 0.5 })),
  ];
  for (const sp of SPOTS) {
    let hit: { e: RoadEdge; t: number; d: number } | null = null;
    for (const e of graph.edges) {
      const n = nearestOn(e, sp.x, sp.z);
      if (n.d <= SPOT_SNAP && (!hit || n.d < hit.d)) hit = { e, ...n };
    }
    const i = hit ? list.findIndex((c) => c.edge === hit.e.id) : -1;
    if (!hit || list[i]?.ftue) {
      console.warn(`[traps] mural spot ${sp.id}: ${hit ? 'on an FTUE street' : 'no street there (map changed?)'}`);
      continue;
    }
    const c: Candidate = { edge: hit.e.id, t: hit.t, kinds: list[i]?.kinds ?? ['mural', 'mural'], mural: sp.id };
    if (i >= 0) list[i] = c;
    else list.push(c);
  }
  graph.map.traps = list;
  return list;
}

export type Closed = { kind: BlockerKind; t: number } | null; // null = open street

// Whether the deepest set piece leaves room for a run-up on one side of it and for braking on the other.
const DEEPEST = 3.5; // m, half
function roomy(graph: WorldGraph, c: Candidate): boolean {
  const e = graph.edges[c.edge], s = blockerT(graph, c, e) * e.length;
  const a = s - mouth(graph, e.id, e.a) - DEEPEST, b = e.length - s - mouth(graph, e.id, e.b) - DEEPEST;
  return Math.min(a, b) >= 2 && Math.max(a, b) >= 5;
}

// The closed streets of a layout, per candidate. The same seed gives the same ones. opening: the first week's.
function pickLayout(graph: WorldGraph, list: Candidate[], seed: number, opening: boolean): Closed[] {
  // The FTUE layout keeps its authored spots and kinds.
  if (seed === FTUE_SEED) return list.map((c) => (c.ftue ? { kind: c.kinds[0], t: c.t } : null));
  const rand = mulberry32(seed);
  const out: Closed[] = list.map(() => null);
  const fake = new Set<number>();
  const shuffled = (of: number[]) => {
    for (let i = of.length - 1; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
      [of[i], of[j]] = [of[j], of[i]];
    }
    return of;
  };
  const close = (i: number, what: () => Closed) => {
    fake.add(list[i].edge);
    if (layoutOk(graph, fake)) out[i] = what();
    else fake.delete(list[i].edge);
  };

  const first = opening ? OPENING[MAP_ID] : undefined;
  const keptOpen = (i: number) => !!first?.open.includes(list[i].edge);
  const walls = shuffled(list.flatMap((c, i) => (c.mural && !keptOpen(i) ? [i] : [])));
  if (first) walls.sort((a, b) => Number(list[b].mural === first.wall) - Number(list[a].mural === first.wall));
  const wanted = MURALS[Math.floor(rand() * MURALS.length)];
  const here = (i: number) => {
    const at = graph.sample(list[i].edge, list[i].t);
    return districtAt(at.x, at.z);
  };
  // The districts take turns, whichever comes first in the shuffle.
  for (let last = null as ReturnType<typeof here> | undefined; walls.length && fake.size < wanted; ) {
    const other = walls.findIndex((i) => here(i) !== last);
    const [i] = walls.splice(Math.max(other, 0), 1);
    close(i, () => ({ kind: 'mural', t: list[i].t }));
    if (out[i]) last = here(i);
  }

  const rest = shuffled(list.map((_, i) => i).filter((i) => !out[i] && list[i].kinds[0] !== 'mural' && !keptOpen(i) && roomy(graph, list[i])));
  const long = (i: number) => {
    const e = graph.edges[list[i].edge], t = blockerT(graph, list[i], e);
    return Math.max(t, 1 - t) * e.length >= LIE_RUN;
  };
  const shown = new Map<BlockerKind, number>();
  for (const [of, max] of [[rest.filter(long), MAIN], [rest.filter((i) => !long(i)), CLOSED]] as const) {
    for (const i of of) {
      if (fake.size >= max) break;
      const e = graph.edges[list[i].edge];
      close(i, () => ({ kind: pickKind(list[i], e, shown, rand), t: blockerT(graph, list[i], e) }));
    }
  }
  return out;
}

// Picks a layout and writes it to the graph's streets.
export function closeStreets(graph: WorldGraph, list: Candidate[], seed: number, opening = false): Closed[] {
  const layout = pickLayout(graph, list, seed, opening);
  layout.forEach((closed, i) => {
    const edge = graph.edges[list[i].edge];
    edge.fake = !!closed;
    edge.blocker = closed?.kind ?? null;
    edge.blockerT = closed?.t ?? 0.5;
    const at = graph.sample(edge.id, edge.blockerT);
    edge.blockerX = at.x;
    edge.blockerZ = at.z;
  });
  graph.refresh();
  return layout;
}
