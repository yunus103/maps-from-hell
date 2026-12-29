import type { EdgeId, LieKind, NodeId, Place, RoadGraph, YoldasMood } from '../types';

// Lies (GDD §2.0.1): no quota, only chance. At every junction where a wrong road exists YOLDAŞ may lie, except right
// before the door. Her mood picks the kind of lie, not how many.

export const LIE_SLACK_S = 30; // s added to each order's time budget for the lies an average delivery carries

export const TIE = 1; // m: exits within this of the best are equally good (grids are full of ties)
// Chance per junction to send the car into a closed road, and else down an open wrong one, by mood. Together about
// 3.5 lies per delivery and 1 call in 6 (tools/lieSim.ts), those that end a long honest stretch (LieCtx.sure) included.
// A closed road at hand is rare, so it is seldom wasted.
const CLOSED_CHANCE: Record<YoldasMood, number> = { 0: 0.6, 1: 0.65, 2: 0.85, 3: 0.9 };
const OPEN_CHANCE: Record<YoldasMood, number> = { 0: 0.32, 1: 0.31, 2: 0.24, 3: 0.2 };
const CHANCE_MAX = 0.95; // however many modifiers stack up
const SPITE_SHARE: Record<YoldasMood, number> = { 0: 0, 1: 0.25, 2: 0.7, 3: 1 }; // of the open ones: on purpose, the rest are "nicer routes"
const DOOR_CHANCE = 0.12; // per delivery
const FINAL_JUNCTIONS = 1; // no lie at the last junctions before the target…
const FINAL_DIST = 90; // …nor this close (route metres) to it
const FAKE_MIN_BLOCKER = 25; // m from the junction to the blocker, so the gag is seen
// A wrong open road is this much longer: less is no lie anybody notices, more ruins the delivery.
const WRONG_MIN = 25;
const WRONG_MAX = 210;
const SCENIC_MAX = 320; // the long way may be this much longer, and so may the one lie after a long honest stretch
const SCENIC_CHANCE = 0.45; // instead of the two chances above: these are all the lies there are
const ASIDE_MAX = 220; // m of extra way, back again included, to a closed road beside the route
const DOOR_MIN = 60;
const DOOR_MAX = 110;
const DOOR_END_PAD = 4; // m kept clear of the junction disc for a decoy on the same street

// Cost of leaving junction n along x toward place (Infinity for a fake street).
export function exitCost(graph: RoadGraph, n: NodeId, x: EdgeId, place: Place): number {
  const e = graph.edges[x];
  if (e.fake) return Infinity;
  // distToPlace from the far node would route back along this edge; measure from n directly instead.
  if (place.edge === x) return (n === e.a ? place.t : 1 - place.t) * e.length;
  return e.length + graph.distToPlace(graph.other(x, n), place);
}

// The exit an honest call names at n, reached along ein; null when nothing leads on.
function bestExit(graph: RoadGraph, n: NodeId, ein: EdgeId | null, place: Place): EdgeId | null {
  let best: EdgeId | null = null;
  let bestCost = Infinity;
  for (const x of graph.nodes[n].edges) {
    if (x === ein) continue;
    const c = exitCost(graph, n, x, place);
    if (c < bestCost) {
      bestCost = c;
      best = x;
    }
  }
  return best;
}

// Can a call into x be told from one into the honest exit? Two streets on the right are one and the same "right", and
// "turn round" is no call at a junction.
function tellsApart(graph: RoadGraph, n: NodeId, ein: EdgeId | null, x: EdgeId, best: EdgeId | null): boolean {
  if (ein === null) return true;
  const turn = (e: EdgeId) => graph.turn(graph.other(ein, n), n, graph.other(e, n));
  return turn(x) !== 'uturn' && (best === null || turn(x) !== turn(best));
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
    const best = bestExit(graph, cur, from, place);
    if (best === null || best === place.edge) break;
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
  chanceMul: number;
  scenic: boolean; // every lie is a long way round: no closed roads, no spite
  sure: boolean; // a long time without a lie: any chance is taken
  wall: boolean; // the career's opening lie is still to come: the first painted wall at hand is it
  hush: boolean; // ...and nothing else before it
}

// The closed road a side street leads to: at `node`, reached along `ein`, she goes on into `exit`.
export interface SideTrap {
  node: NodeId;
  ein: EdgeId;
  exit: EdgeId;
}

export interface Lie {
  kind: Exclude<LieKind, 'door'>;
  exit: EdgeId;
  trap: SideTrap | null; // set: `exit` is only the side street, the closed road comes at the next junction
}

// Undiscovered closed roads a car reaching n along ein could be sent into.
function closedExits(ctx: Pick<LieCtx, 'graph' | 'place' | 'discovered'>, n: NodeId, ein: EdgeId | null): EdgeId[] {
  const { graph } = ctx;
  const best = bestExit(graph, n, ein, ctx.place);
  return graph.nodes[n].edges.filter((x) => {
    const e = graph.edges[x];
    if (x === ein || !e.fake || ctx.discovered.has(x) || !tellsApart(graph, n, ein, x, best)) return false;
    return (n === e.a ? e.blockerT : 1 - e.blockerT) * e.length >= FAKE_MIN_BLOCKER;
  });
}

// Metres really driven from n through exit x to place when every later call is honest: no turning round in the street,
// so one wrong turn can mean going all the way round a block.
function drivenLength(graph: RoadGraph, n: NodeId, x: EdgeId, place: Place): number {
  let cur = n;
  let e = x;
  let sum = 0;
  for (let step = 0; step < 60; step++) {
    if (e === place.edge) return sum + exitCost(graph, cur, e, place);
    sum += graph.edges[e].length;
    cur = graph.other(e, cur);
    const next = bestExit(graph, cur, e, place);
    if (next === null) return Infinity;
    e = next;
  }
  return Infinity;
}

// Open exits of n that are clearly longer than the best one.
function wrongExits(ctx: LieCtx, n: NodeId, ein: EdgeId | null): EdgeId[] {
  const { graph, place } = ctx;
  const best = bestExit(graph, n, ein, place);
  if (best === null) return [];
  const driven = drivenLength(graph, n, best, place);
  return graph.nodes[n].edges.filter((x) => {
    if (x === ein || x === best || graph.edges[x].fake || !tellsApart(graph, n, ein, x, best)) return false;
    const extra = drivenLength(graph, n, x, place) - driven;
    return extra >= WRONG_MIN && extra <= (ctx.scenic || ctx.sure ? SCENIC_MAX : WRONG_MAX);
  });
}

// Ways into a closed road from junction route[0]. Angry and none ahead: one street aside there may be one.
function closedLies(ctx: LieCtx, route: RouteJunction[]): Lie[] {
  const { graph, place } = ctx;
  const { node, ein } = route[0];
  const here = closedExits(ctx, node, ein).map((exit): Lie => ({ kind: 'fake', exit, trap: null }));
  if (here.length || ctx.mood < 2 || route.some((j, i) => approachOk(route, i) && closedExits(ctx, j.node, j.ein).length)) return here;
  const best = bestExit(graph, node, ein, place);
  return graph.nodes[node].edges.flatMap((exit) => {
    const n = graph.other(exit, node);
    const rest = graph.distToPlace(n, place);
    if (exit === ein || graph.edges[exit].fake || exit === place.edge || rest < FINAL_DIST) return [];
    if (!tellsApart(graph, node, ein, exit, best)) return [];
    const extra = graph.edges[exit].length + rest - route[0].dist;
    if (extra <= TIE || extra > ASIDE_MAX) return [];
    return closedExits(ctx, n, exit).map((x): Lie => ({ kind: 'fake', exit, trap: { node: n, ein: exit, exit: x } }));
  });
}

// Painted walls a car reaching junction n along ein can be sent into: what the career's opening lie is made of.
export const wallsAt = (ctx: Pick<LieCtx, 'graph' | 'place' | 'discovered'>, n: NodeId, ein: EdgeId | null): EdgeId[] =>
  closedExits(ctx, n, ein).filter((x) => ctx.graph.edges[x].blocker === 'mural');

const approachOk = (route: RouteJunction[], i: number) => i < route.length - FINAL_JUNCTIONS && route[i].dist >= FINAL_DIST;

// Is junction route[0] clear of the final approach (also used for the insider call)?
export const awayFromTarget = (route: RouteJunction[]) => route.length > 0 && approachOk(route, 0);

// The call at junction route[0]: maybe a lie (null = honest).
export function rollLie(ctx: LieCtx, route: RouteJunction[], rnd: () => number): Lie | null {
  if (!approachOk(route, 0)) return null;
  const { mood } = ctx;
  const walls = ctx.wall ? wallsAt(ctx, route[0].node, route[0].ein) : [];
  if (walls.length) return { kind: 'fake', exit: walls[0], trap: null };
  if (ctx.hush) return null;
  const pick = <T>(list: T[]) => list[Math.floor(rnd() * list.length)];
  const hit = (chance: number) => ctx.sure || rnd() < Math.min(CHANCE_MAX, chance * ctx.chanceMul);
  if (ctx.scenic) {
    const views = wrongExits(ctx, route[0].node, route[0].ein);
    return views.length && hit(SCENIC_CHANCE) ? { kind: 'detour', exit: pick(views), trap: null } : null;
  }
  const closed = closedLies(ctx, route);
  if (closed.length && hit(CLOSED_CHANCE[mood])) return pick(closed);
  const wrong = wrongExits(ctx, route[0].node, route[0].ein);
  if (!wrong.length || !hit(OPEN_CHANCE[mood])) return null;
  return { kind: rnd() < SPITE_SHARE[mood] ? 'spite' : 'detour', exit: pick(wrong), trap: null };
}

export const rollDoor = (chanceMul: number, rnd: () => number) => rnd() < DOOR_CHANCE * chanceMul;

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
