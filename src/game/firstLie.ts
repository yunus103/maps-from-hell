import type { OrderOffer, Place, RoadGraph, Spawn } from './types';
import { carPos, type RoutePos } from './orders';
import { awayFromTarget, routeJunctions, wallsAt } from './yoldas/lies';

// The career's opening lie (GDD §2.0.1): the first shift's first drive leads past a painted wall YOLDAŞ sends the car
// into. The first week's layout always closes that street (trapLayout.ts) and the navigator tells the lie. Here the car
// starts the other way round, toward it, and the first board only offers jobs whose way to the pickup comes by it.
const TRIES = 12; // boards drawn for a full one
const NEAR = 400; // m of driving before the wall's junction at most

// The usual spot, facing the other way in the other lane.
export function openingSpawn(graph: RoadGraph): Spawn {
  const { x, z, heading } = graph.spawn;
  const { edge, t, toward } = carPos(graph, x, z, heading);
  const e = graph.edges[edge];
  const back = toward === e.b ? -1 : 1;
  const at = graph.sample(edge, t, (-back * e.width) / 4);
  return { x: at.x, z: at.z, heading: Math.atan2(at.dirX * back, at.dirZ * back) };
}

function leadsPastWall(graph: RoadGraph, from: RoutePos, pickup: Place): boolean {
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
