import type { EdgeId, LieKind, NodeId, Place, RoadGraph, YoldasMood } from '../types';

// Lie budget (GDD §2.7): a planned number of lies per delivery, spread over the route instead of rolled per junction.

export const LIE_SLACK_S = 18; // s added to each order's time budget for the lies it will carry

export const TIE = 1; // m: exits within this of the best are equally good (grids are full of ties)
const SPACING = 2; // honest junctions after a lie
const SHORT_LEG = 4; // junctions: a leg shorter than this carries at most one lie
const FINAL_JUNCTIONS = 2; // no lie at the last junctions before the target…
const FINAL_DIST = 120; // …nor this close (route metres) to it
const FAKE_MIN_BLOCKER = 25; // m from the junction to the blocker, so the gag is seen
const DETOUR_MIN = 85;
const DETOUR_MAX = 130;
const SPITE_MAX = 150;
const W_FAKE = 3;
const W_DETOUR = 2;
const W_SPITE: Record<YoldasMood, number> = { 0: 0, 1: 0, 2: 2, 3: 4 };
const DOOR_CHANCE = 0.25;
const DOOR_MIN = 60;
const DOOR_MAX = 110;
const DOOR_END_PAD = 4; // m kept clear of the junction disc for a decoy on the same street
const DROP_JUNCTIONS_GUESS = 8; // dropoff leg junctions before any delivery was seen

// Cost of leaving junction n along x toward place (Infinity for a fake street).
export function exitCost(graph: RoadGraph, n: NodeId, x: EdgeId, place: Place): number {
  const e = graph.edges[x];
  if (e.fake) return Infinity;
  // distToPlace from the far node would route back along this edge; measure from n directly instead.
  if (place.edge === x) return (n === e.a ? place.t : 1 - place.t) * e.length;
  return e.length + graph.distToPlace(graph.other(x, n), place);
}

export function plannedLies(level: number, lieChanceMul: number, rnd: () => number): number {
  const base = Math.min(0.6, 0.35 + 0.07 * level); // level = deliveries done this shift; lying is the game, keep it frequent
  if (lieChanceMul >= 2) return 1 + (rnd() < base ? 1 : 0) + (rnd() < base ? 1 : 0);
  return 1 + (rnd() < base * lieChanceMul ? 1 : 0);
}

export interface RouteJunction {
  node: NodeId;
  ein: EdgeId | null; // street the route arrives along (null at a walk's start)
  dist: number; // route metres to the place
}

// Junctions (3+ streets) along the best route from n (arrived along ein) to place, n included.
export function routeJunctions(graph: RoadGraph, n: NodeId, ein: EdgeId | null, place: Place): RouteJunction[] {
  const out: RouteJunction[] = [];
  let cur = n;
  let from = ein;
  for (let step = 0; step < 200; step++) {
    const edges = graph.nodes[cur].edges;
    if (edges.length >= 3) out.push({ node: cur, ein: from, dist: graph.distToPlace(cur, place) });
    let best: EdgeId | null = null;
    let bestCost = Infinity;
    for (const x of edges) {
      if (x === from) continue;
      const c = exitCost(graph, cur, x, place);
      if (c < bestCost) {
        bestCost = c;
        best = x;
      }
    }
    if (best === null || bestCost === Infinity || best === place.edge) break;
    from = best;
    cur = graph.other(best, cur);
  }
  return out;
}

export interface LieCtx {
  graph: RoadGraph;
  place: Place;
  discovered: ReadonlySet<EdgeId>;
  mood: YoldasMood;
  spiteMul: number;
}

export interface LieOption {
  kind: Exclude<LieKind, 'door'>;
  exits: EdgeId[];
  w: number;
}

// Lie types possible at junction n approached along ein.
export function lieOptions(ctx: LieCtx, n: NodeId, ein: EdgeId | null): LieOption[] {
  const { graph, place } = ctx;
  const exits = graph.nodes[n].edges.filter((x) => x !== ein);
  let best = Infinity;
  const cost = new Map<EdgeId, number>();
  for (const x of exits) {
    const c = exitCost(graph, n, x, place);
    cost.set(x, c);
    best = Math.min(best, c);
  }
  if (best === Infinity) return [];
  const from = ein === null ? null : graph.other(ein, n);
  const real = exits.filter((x) => {
    const c = cost.get(x)!;
    return c !== Infinity && c > best + TIE && (from === null || graph.turn(from, n, graph.other(x, n)) !== 'uturn');
  });
  const fake = exits.filter((x) => {
    const e = graph.edges[x];
    return e.fake && !ctx.discovered.has(x) && (n === e.a ? e.blockerT : 1 - e.blockerT) * e.length >= FAKE_MIN_BLOCKER;
  });
  const detour = real.filter((x) => {
    const extra = cost.get(x)! - best;
    return extra >= DETOUR_MIN && extra <= DETOUR_MAX;
  });
  const spite = real.filter((x) => cost.get(x)! - best <= SPITE_MAX);
  const out: LieOption[] = [];
  if (fake.length) out.push({ kind: 'fake', exits: fake, w: W_FAKE });
  if (detour.length) out.push({ kind: 'detour', exits: detour, w: W_DETOUR });
  const ws = W_SPITE[ctx.mood] * ctx.spiteMul;
  if (spite.length && ws > 0) out.push({ kind: 'spite', exits: spite, w: ws });
  return out;
}

function pick(options: LieOption[], rnd: () => number): { kind: LieOption['kind']; exit: EdgeId } {
  let r = rnd() * options.reduce((s, o) => s + o.w, 0);
  const o = options.find((x) => (r -= x.w) < 0) ?? options[options.length - 1];
  return { kind: o.kind, exit: o.exits[Math.floor(rnd() * o.exits.length)] };
}

const approachOk = (route: RouteJunction[], i: number) => i < route.length - FINAL_JUNCTIONS && route[i].dist >= FINAL_DIST;

const legCap = (lies: number, junctions: number) => (junctions < SHORT_LEG ? Math.min(lies, 1) : lies);

// Is junction route[0] clear of the final approach (also used for the insider call)?
export const awayFromTarget = (route: RouteJunction[]) => route.length > 0 && approachOk(route, 0);

// The current delivery's lie budget, split over its pickup and dropoff legs.
export function createLiePlan() {
  let total = 0;
  let spent = 0;
  let left = 0; // this leg
  let sinceLie = SPACING;
  let dropMean = DROP_JUNCTIONS_GUESS;

  return {
    startPickup(planned: number, pickupJunctions: number, rnd: () => number) {
      total = planned;
      spent = 0;
      sinceLie = SPACING;
      // The dropoff is not known yet: its share uses the running mean of past dropoff legs.
      const share = (planned * pickupJunctions) / Math.max(1, pickupJunctions + dropMean);
      left = legCap(Math.floor(share) + (rnd() < share % 1 ? 1 : 0), pickupJunctions);
    },
    // Unspent pickup lies carry over to the dropoff leg.
    startDropoff(dropJunctions: number) {
      dropMean += (dropJunctions - dropMean) * 0.2;
      sinceLie = SPACING;
      left = legCap(total - spent, dropJunctions);
    },
    // Wrong door: decided at the start of the dropoff leg, counts toward the budget.
    wantDoor(level: number, rnd: () => number, chanceMul = 1): boolean {
      return left > 0 && level >= 1 && rnd() < DOOR_CHANCE * chanceMul;
    },
    spendDoor() {
      left--;
      spent++;
    },
    // A fresh call at junction route[0]: maybe a lie (null = honest).
    atJunction(route: RouteJunction[], ctx: LieCtx, rnd: () => number): { kind: LieOption['kind']; exit: EdgeId } | null {
      sinceLie++;
      if (left <= 0 || sinceLie <= SPACING || !approachOk(route, 0)) return null;
      const here = lieOptions(ctx, route[0].node, route[0].ein);
      if (!here.length) return null;
      let slots = 0;
      for (let i = 0; i < route.length; i++) if (approachOk(route, i) && lieOptions(ctx, route[i].node, route[i].ein).length) slots++;
      // Spacing eats junctions between the lies still to tell, so the budget is spent where it can be.
      if (rnd() >= Math.min(1, left / Math.max(1, slots - SPACING * (left - 1)))) return null;
      left--;
      spent++;
      sinceLie = 0;
      return pick(here, rnd);
    },
  };
}

// A decoy for the wrong-door lie: the other end of the same street if it is long enough, else a place nearby.
export function pickDecoy(graph: RoadGraph, real: Place, rnd: () => number): Place | null {
  const e = graph.edges[real.edge];
  const s = real.t * e.length;
  const lo = graph.nodes[e.a].radius + DOOR_END_PAD;
  const hi = e.length - graph.nodes[e.b].radius - DOOR_END_PAD;
  // Toward the farther end first.
  for (const dir of s < e.length / 2 ? [1, -1] : [-1, 1]) {
    const room = dir > 0 ? hi - s : s - lo;
    if (room < DOOR_MIN) continue;
    const at = s + dir * (DOOR_MIN + rnd() * (Math.min(DOOR_MAX, room) - DOOR_MIN));
    const p = graph.sample(real.edge, at / e.length, (real.side * e.width) / 4);
    return { ...real, id: -1, t: at / e.length, x: p.x, y: p.y, z: p.z };
  }
  const near = graph.openPlaces.filter((p) => {
    if (p.edge === real.edge || (p.kind !== 'shop' && p.kind !== 'home')) return false;
    const d = graph.placeDist(real, p);
    return d >= DOOR_MIN && d <= DOOR_MAX;
  });
  return near.length ? near[Math.floor(rnd() * near.length)] : null;
}
