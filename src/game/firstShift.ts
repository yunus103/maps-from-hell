import type { OrderOffer, Place, RoadGraph, Spawn } from './types';
import type { RoutePos } from './orders';
import { plan } from './route';
import { awayFromTarget, routeJunctions, wallsAt } from './yoldas/lies';
import { openingStart } from '../world/trapLayout';

// The very first shift is a player's first look at the real game, so it may bend the rules a little. Every such
// exception belongs here, in one place.

const NEAR_ORDERS = 2; // the third is Nermin's visit (missions/stories.ts), which brings its own pickup
const NEAR_PICKUP = 600; // m of driving

/**
 * The first orders of the first career shift are picked up close by: nobody should drive for minutes before they have
 * something in the car. Returns the longest way to a pickup the board may offer, null for a board with no limit.
 */
export const firstPickupLimit = (shiftIndex: number, ordersStarted: number, daily: boolean): number | null =>
  !daily && shiftIndex === 0 && ordersStarted < NEAR_ORDERS ? NEAR_PICKUP : null;

// The career's opening lie (GDD §2.0.1): the first shift's first drive leads past a painted wall YOLDAŞ sends the car
// into. The first week's layout always closes that street (trapLayout.ts) and the navigator tells the lie. Here the car
// starts near it, and the first board only offers jobs whose way to the pickup comes by it.
const TRIES = 12; // boards drawn for a full one
const NEAR = 400; // m of driving before the wall's junction at most

export function openingSpawn(graph: RoadGraph): Spawn {
  const start = openingStart();
  if (!start) return graph.spawn;
  const e = graph.edges[start.edge];
  const dir = start.toward === e.b ? 1 : -1;
  const at = graph.sample(e.id, start.t, (-dir * e.width) / 4);
  return { x: at.x, z: at.z, heading: Math.atan2(at.dirX * dir, at.dirZ * dir) };
}

function leadsPastWall(graph: RoadGraph, from: RoutePos, pickup: Place): boolean {
  if (plan(graph, from, pickup).kind !== 'on') return false; // the way there starts with a U-turn
  const none = new Set<number>();
  const route = routeJunctions(graph, from.toward, from.edge, pickup);
  let way = graph.edges[from.edge].length;
  for (let i = 0; i < route.length && way <= NEAR; i++) {
    const { node, ein } = route[i];
    if (awayFromTarget(route.slice(i)) && wallsAt({ graph, place: pickup, discovered: none }, node, ein).length) return true;
    if (route[i + 1]) way += route[i].dist - route[i + 1].dist;
  }
  return false;
}

// A board of jobs that all lead past the wall. The shops that do not are taken off the map it is drawn from; a ride starts
// at any home, so boards are drawn until those fit too. If the map allows none it is a plain board.
export function openingBoard<B extends { offers: OrderOffer[] }>(graph: RoadGraph, from: RoutePos, draw: (g: RoadGraph) => B): B {
  const past = (p: Place) => leadsPastWall(graph, from, p);
  const near = { ...graph, openPlaces: graph.openPlaces.filter((p) => p.kind !== 'shop' || past(p)) };
  let best: B | null = null;
  for (let i = 0; i < TRIES; i++) {
    const board = draw(near);
    const offers = board.offers.filter((o) => past(o.pickup));
    if (offers.length > (best?.offers.length ?? 0)) best = { ...board, offers };
    if (offers.length && offers.length === board.offers.length) break;
  }
  return best ?? draw(graph);
}
