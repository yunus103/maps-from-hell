import type { EdgeId, LieKind, NodeId, Place, RoadGraph, YoldasMood } from '../types';
import { UTURN_COST, bestExit, costFrom, exitCost, plan, turnAhead, turnsInside, type RoutePos } from '../route';

export { exitCost }; // the honest metres every lie is measured against

// Lies (GDD §2.0.1): no quota, only chance. At every junction where a wrong road exists YOLDAŞ may lie, except right
// before the door. Her mood picks the kind of lie, not how many.

export const LIE_SLACK_S = 30; // s added to each order's time budget for the lies an average delivery carries

export const TIE = 1; // m: exits within this of the best are equally good (grids are full of ties)
// Chance per junction to send the car into a closed road, and else down an open wrong one, by mood. Together about
// 3.5 lies per delivery and 1 call in 6 (tools/lieSim.ts), those that end a long honest stretch (LieCtx.sure) included.
// A closed road at hand is rare, so it is seldom wasted.
const CLOSED_CHANCE: Record<YoldasMood, number> = { 0: 0.5, 1: 0.55, 2: 0.75, 3: 0.85 };
const OPEN_CHANCE: Record<YoldasMood, number> = { 0: 0.2, 1: 0.2, 2: 0.16, 3: 0.14 };
const CHANCE_MAX = 0.95; // however many modifiers stack up
const SPITE_SHARE: Record<YoldasMood, number> = { 0: 0, 1: 0.25, 2: 0.7, 3: 1 }; // of the open ones: on purpose, the rest are "nicer routes"
const DOOR_CHANCE = 0.12; // per delivery
const FINAL_JUNCTIONS = 1; // no lie at the last junctions before the target…
const FINAL_DIST = 90; // …nor this close (route metres) to it
const FAKE_MIN_BLOCKER = 25; // m from the junction to the blocker, so the gag is seen
// A wrong open road is this much longer, turning straight back included (route.ts): less is no lie anybody notices, more ruins the delivery.
const WRONG_MIN = 25;
const WRONG_MAX = 210;
const SCENIC_MAX = 320; // the long way may be this much longer, and so may the one lie after a long honest stretch
const FAR_MAX = 420; // …which may be this much longer where a junction has nothing nearer to offer
const SCENIC_CHANCE = 0.45; // instead of the two chances above: these are all the lies there are
const ASIDE_MAX = 220; // m of extra way, back again included, to a closed road beside the route
// Turning round for nothing: m of street left to begin it in, and m of way left at least.
const TURN_ROOM = 45;
const TURN_DIST = 160;
const DOOR_LATE = 260; // m from the door, the last stretch in which a dry spell can still end with the wrong one
const DOOR_MIN = 60;
const DOOR_MAX = 110;
const DOOR_END_PAD = 4; // m kept clear of the junction disc for a decoy on the same street

// Can a call into x be told from one into the honest exit? Two streets on the right are one and the same "right".
function tellsApart(graph: RoadGraph, n: NodeId, ein: EdgeId | null, x: EdgeId, best: EdgeId | null): boolean {
  if (ein === null || best === null) return true;
  return !graph.calls.alike(n, ein, x, best) && !graph.calls.alike(n, ein, best, x);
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
    const best = bestExit(graph, cur, from, place);
    if (edges.length >= 3) out.push({ node: cur, ein: from, dist: from === null ? graph.distToPlace(cur, place) : costFrom(graph, cur, from, place) });
    if (best === null || best === place.edge) break;
    from = best;
    if (!turnsInside(graph, cur, best, place)) cur = graph.other(best, cur);
  }
  return out;
}

export interface LieCtx {
  graph: RoadGraph;
  place: Place;
  discovered: ReadonlySet<EdgeId>;
  mood: YoldasMood;
  chanceMul: number; // 0 = always honest
  scenic: boolean; // every lie is a long way round: no closed roads, no spite
  sure: boolean; // a long time without a lie: any chance is taken
  far: boolean; // ...and where there is none, a longer detour: only for a car nearer to the place than ever, or it never arrives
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

// Open exits of n that are clearly longer than the best one.
function wrongExits(ctx: LieCtx, n: NodeId, ein: EdgeId | null, max: number): EdgeId[] {
  const { graph, place } = ctx;
  const best = bestExit(graph, n, ein, place);
  if (best === null) return [];
  const driven = exitCost(graph, n, best, place);
  return graph.nodes[n].edges.filter((x) => {
    if (x === ein || x === best || graph.edges[x].fake || turnsInside(graph, n, x, place) || !tellsApart(graph, n, ein, x, best)) return false;
    const extra = exitCost(graph, n, x, place) - driven;
    return extra >= WRONG_MIN && extra <= max;
  });
}

// Ways into a closed road from junction route[0]. aside: with none ahead there may be one a street aside.
function closedLies(ctx: LieCtx, route: RouteJunction[], aside: boolean): Lie[] {
  const { graph, place } = ctx;
  const { node, ein } = route[0];
  const here = closedExits(ctx, node, ein).map((exit): Lie => ({ kind: 'fake', exit, trap: null }));
  if (here.length || !aside || route.some((j, i) => approachOk(route, i) && closedExits(ctx, j.node, j.ein).length)) return here;
  const best = bestExit(graph, node, ein, place);
  return graph.nodes[node].edges.flatMap((exit) => {
    const n = graph.other(exit, node);
    if (exit === ein || graph.edges[exit].fake || exit === place.edge) return [];
    if (!tellsApart(graph, node, ein, exit, best)) return [];
    return closedExits(ctx, n, exit).flatMap((x): Lie[] => {
      const rest = costFrom(graph, n, x, place); // out of the closed road again
      const extra = graph.edges[exit].length + rest - route[0].dist;
      if (rest < FINAL_DIST || extra <= TIE || extra > ASIDE_MAX) return [];
      return [{ kind: 'fake', exit, trap: { node: n, ein: exit, exit: x } }];
    });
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
  if (ctx.chanceMul <= 0 || !approachOk(route, 0)) return null;
  const { mood } = ctx;
  const walls = ctx.wall ? wallsAt(ctx, route[0].node, route[0].ein) : [];
  if (walls.length) return { kind: 'fake', exit: walls[0], trap: null };
  if (ctx.hush) return null;
  const pick = <T>(list: T[]) => list[Math.floor(rnd() * list.length)];
  const hit = (chance: number) => ctx.sure || rnd() < Math.min(CHANCE_MAX, chance * ctx.chanceMul);
  if (ctx.scenic) {
    const views = wrongExits(ctx, route[0].node, route[0].ein, ctx.far ? FAR_MAX : SCENIC_MAX);
    return views.length && hit(SCENIC_CHANCE) ? { kind: 'detour', exit: pick(views), trap: null } : null;
  }
  const closed = closedLies(ctx, route, mood >= 2);
  if (closed.length && hit(CLOSED_CHANCE[mood])) return pick(closed);
  const wrong = wrongExits(ctx, route[0].node, route[0].ein, ctx.sure ? SCENIC_MAX : WRONG_MAX);
  if (!wrong.length && ctx.far) {
    const aside = closedLies(ctx, route, true);
    if (aside.length) return pick(aside);
    wrong.push(...wrongExits(ctx, route[0].node, route[0].ein, FAR_MAX));
  }
  if (!wrong.length || !hit(OPEN_CHANCE[mood])) return null;
  return { kind: rnd() < SPITE_SHARE[mood] ? 'spite' : 'detour', exit: pick(wrong), trap: null };
}

// Where a long honest stretch can end with "turn back" for nothing, in the street the car is in; null: nowhere.
export function turnLie(ctx: LieCtx, pos: RoutePos): number | null {
  const { graph, place } = ctx;
  const spot = turnAhead(graph, pos);
  const honest = plan(graph, pos, place);
  if (!spot || spot.room < TURN_ROOM || honest.kind !== 'on' || honest.cost < TURN_DIST) return null;
  const { length } = graph.edges[pos.edge];
  const back = plan(graph, { edge: pos.edge, t: spot.s / length, toward: graph.other(pos.edge, pos.toward) }, place).cost;
  const extra = Math.abs(spot.s - pos.t * length) + UTURN_COST + back - honest.cost;
  return extra >= WRONG_MIN && extra <= SCENIC_MAX ? spot.s : null;
}

export const lateDoor = (route: RouteJunction[]) => route.length > 0 && route[0].dist >= FINAL_DIST && route[0].dist <= DOOR_LATE;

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
