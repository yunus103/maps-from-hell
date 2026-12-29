import { activeVehicle } from './vehicles';
import type { EdgeId, NodeId, Place, RoadGraph } from './types';

// YOLDAŞ's honest way: the shortest drive for a car that cannot turn round at a junction, only in the middle of a
// street wide enough for it. Navigator, order lengths, tip and lies all measure with these numbers, so none of them
// calls a way short that the car cannot drive.

export const UTURN_COST = 60; // m of driving one U-turn is worth: she only asks for it when it saves more than this
const NARROW_UTURN_COST = 120; // over the kerb, or to and fro: worth it only for a longer way round
const TURN_ROOM = 3; // m of carriageway a U-turn needs beyond the car's turning circle
// …and this much for one sweep out of the car's own lane, a quarter of the width off the middle, half a car short of the kerb.
const sweepWidth = (circle: number) => ((circle + 1) * 4) / 3;
const TURN_MIN_WIDTH = 10; // m: no U-turns in lanes, however small the vehicle
// What stands in the carriageway itself. Everything else, the green strips of Barbaros too, can be driven over; prove a
// change with real cars: node tools/runSim.mjs turnDrive.
const ISLANDS = [{ x: -364, z: 36, r: 22 }]; // the hairpin on Kadırgalar
const TURN_CLEAR = 4; // m kept to the junction discs at both ends
const TURN_SPAN = 8; // m of street that must be left to turn in
const AVOID_COST = 250; // m: a turn the player has just mixed up is only asked for again if the way round is longer

// A point on the road moving toward node `toward`.
export interface RoutePos {
  edge: EdgeId;
  t: number;
  toward: NodeId;
}

// Stretch of a street (metres from its a end) where the car may turn round.
interface TurnSpot { cost: number; lo: number; hi: number }

// Everything known about the city in one layout of closed streets, for a vehicle with this turning circle.
interface City {
  graph: RoadGraph;
  layout: number;
  circle: number;
  wide: (TurnSpot | null)[]; // per street: room for a real U-turn
  solved: Map<string, Left>;
}

// The longest part of lo..hi without an island.
function openStretch(graph: RoadGraph, e: EdgeId, lo: number, hi: number): [number, number] {
  let best: [number, number] = [lo, lo];
  let from = lo;
  for (let s = lo; s <= hi; s++) {
    const p = graph.sample(e, s / graph.edges[e].length);
    if (ISLANDS.some((i) => Math.hypot(p.x - i.x, p.z - i.z) < i.r)) from = s + 1;
    else if (s - from > best[1] - best[0]) best = [from, s];
  }
  return best;
}

function wideSpot(graph: RoadGraph, e: EdgeId, circle: number): TurnSpot | null {
  const ed = graph.edges[e];
  if (ed.fake || ed.oneWay || ed.ramp || ed.speed === 'alley') return null;
  if (ed.width < Math.max(TURN_MIN_WIDTH, circle + TURN_ROOM)) return null;
  const [lo, hi] = openStretch(graph, e, graph.nodes[ed.a].radius + TURN_CLEAR, ed.length - graph.nodes[ed.b].radius - TURN_CLEAR);
  return hi - lo < TURN_SPAN ? null : { cost: ed.width < sweepWidth(circle) ? NARROW_UTURN_COST : UTURN_COST, lo, hi };
}

function turnSpot({ graph, wide }: City, e: EdgeId, place: Place): TurnSpot | null {
  if (wide[e] || e !== place.edge) return wide[e];
  const ed = graph.edges[e];
  if (ed.fake) return null;
  const half = ed.length / 2;
  return { cost: NARROW_UTURN_COST, lo: Math.min(graph.nodes[ed.a].radius, half), hi: Math.max(ed.length - graph.nodes[ed.b].radius, half) };
}

const along = (graph: RoadGraph, n: NodeId, place: Place) => {
  const e = graph.edges[place.edge];
  return (n === e.a ? place.t : 1 - place.t) * e.length;
};

// Metres left for a car that has come to the end of a street: index 2e for its a end, 2e + 1 for its b end.
type Left = Float64Array;
const at = (graph: RoadGraph, e: EdgeId, n: NodeId) => 2 * e + (graph.edges[e].b === n ? 1 : 0);

// Metres from node n through its street x: on to the far end, or back again after a U-turn in x.
function through(city: City, left: Left, n: NodeId, x: EdgeId, place: Place): { cost: number; back: boolean } {
  const { graph } = city;
  const ed = graph.edges[x];
  if (ed.fake) return { cost: Infinity, back: false };
  if (x === place.edge) return { cost: along(graph, n, place), back: false };
  const on = ed.length + left[at(graph, x, graph.other(x, n))];
  const spot = turnSpot(city, x, place);
  const back = spot ? 2 * (n === ed.a ? spot.lo : ed.length - spot.hi) + spot.cost + left[at(graph, x, n)] : Infinity;
  return back < on ? { cost: back, back: true } : { cost: on, back: false };
}

function solve(city: City, place: Place): Left {
  const { graph } = city;
  const left: Left = new Float64Array(2 * graph.edges.length).fill(Infinity);
  const queue: number[] = [];
  const lower = (state: number, cost: number) => {
    if (cost >= left[state] - 1e-6) return;
    left[state] = cost;
    queue.push(state);
  };
  const avoid = graph.avoid;
  // The way through x got shorter for everybody at n who does not come out of x.
  const spread = (n: NodeId, x: EdgeId) => {
    const { cost } = through(city, left, n, x, place);
    if (cost === Infinity) return;
    const streets = graph.nodes[n].edges;
    for (const e of streets) {
      if (e === x) continue;
      const mixed = avoid !== null && avoid.node === n && avoid.ein === e && avoid.exit === x;
      lower(at(graph, e, n), cost + (mixed ? AVOID_COST : 0));
    }
    // A dead end: the only way on is back.
    if (streets.every((e) => e === x || graph.edges[e].fake)) lower(at(graph, x, n), cost + UTURN_COST);
  };
  const goal = graph.edges[place.edge];
  spread(goal.a, place.edge);
  spread(goal.b, place.edge);
  for (let i = 0; i < queue.length; i++) {
    const x = queue[i] >> 1;
    spread(graph.edges[x].a, x);
    spread(graph.edges[x].b, x);
  }
  return left;
}

const CACHE = 96; // places: a board looks at every shop on the map
let known: City | null = null;
let last: { city: City; edge: EdgeId; t: number; avoid: RoadGraph['avoid']; left: Left } | null = null;

function cityOf(graph: RoadGraph): City {
  const circle = activeVehicle().turnCircle;
  if (known?.graph !== graph || known.layout !== graph.layout || known.circle !== circle)
    known = { graph, layout: graph.layout, circle, wide: graph.edges.map((e) => wideSpot(graph, e.id, circle)), solved: new Map() };
  return known;
}

function solved(city: City, place: Place): Left {
  const { avoid } = city.graph;
  if (last && last.city === city && last.edge === place.edge && last.t === place.t && last.avoid === avoid) return last.left;
  const key = `${place.edge}:${place.t}:${avoid ? `${avoid.node},${avoid.ein},${avoid.exit}` : ''}`;
  let left = city.solved.get(key);
  if (!left) {
    if (city.solved.size >= CACHE) city.solved.delete(city.solved.keys().next().value as string);
    city.solved.set(key, (left = solve(city, place)));
  }
  last = { city, edge: place.edge, t: place.t, avoid, left };
  return left;
}

function leaving(graph: RoadGraph, n: NodeId, x: EdgeId, place: Place) {
  const city = cityOf(graph);
  return through(city, solved(city, place), n, x, place);
}

// Metres of honest driving left when leaving junction n along x (Infinity for a closed street).
export const exitCost = (graph: RoadGraph, n: NodeId, x: EdgeId, place: Place): number => leaving(graph, n, x, place).cost;

// The same for a car that has just reached junction n along ein.
export const costFrom = (graph: RoadGraph, n: NodeId, ein: EdgeId, place: Place): number => solved(cityOf(graph), place)[at(graph, ein, n)];

// Does the honest way through x turn round inside it?
export const turnsInside = (graph: RoadGraph, n: NodeId, x: EdgeId, place: Place): boolean => leaving(graph, n, x, place).back;

// Best street out of n for a car that came along ein, null when nothing leads on.
export function bestExit(graph: RoadGraph, n: NodeId, ein: EdgeId | null, place: Place): EdgeId | null {
  const city = cityOf(graph);
  const left = solved(city, place);
  const avoid = graph.avoid;
  let best: EdgeId | null = null;
  let bestCost = Infinity;
  for (const x of graph.nodes[n].edges) {
    if (x === ein) continue;
    const mixed = avoid !== null && avoid.node === n && avoid.ein === ein && avoid.exit === x;
    const c = through(city, left, n, x, place).cost + (mixed ? AVOID_COST : 0);
    if (c < bestCost) [best, bestCost] = [x, c];
  }
  return best;
}

export interface Plan {
  kind: 'ahead' | 'turn' | 'on'; // the place comes up in this street; turn round here; drive on to the next junction
  cost: number; // m left
  s: number; // m from the street's a end where it happens: the place, the turning point, the junction
  room: number; // m of street left to begin the U-turn in
}

// Where in this street the car could next turn round in one sweep; null when it cannot, or no longer.
export function turnAhead(graph: RoadGraph, pos: RoutePos): { s: number; room: number } | null {
  const spot = cityOf(graph).wide[pos.edge];
  const ed = graph.edges[pos.edge];
  const s = pos.t * ed.length;
  if (!spot || spot.cost > UTURN_COST || (pos.toward === ed.b ? s > spot.hi : s < spot.lo)) return null;
  return pos.toward === ed.b ? { s: Math.max(s, spot.lo), room: spot.hi - s } : { s: Math.min(s, spot.hi), room: s - spot.lo };
}

// What a car in the middle of a street should do now.
export function plan(graph: RoadGraph, pos: RoutePos, place: Place): Plan {
  const ed = graph.edges[pos.edge];
  const forward = pos.toward === ed.b;
  const s = pos.t * ed.length;
  const goal = place.t * ed.length;
  const here = pos.edge === place.edge;
  if (here && (forward ? goal >= s : goal <= s)) return { kind: 'ahead', cost: Math.abs(goal - s), s: goal, room: 0 };
  const city = cityOf(graph);
  const left = solved(city, place);
  const on: Plan = { kind: 'on', cost: (forward ? ed.length - s : s) + left[at(graph, pos.edge, pos.toward)], s: forward ? ed.length : 0, room: 0 };
  const spot = turnSpot(city, pos.edge, place);
  if (!spot || (forward ? s > spot.hi : s < spot.lo)) return on;
  const from = forward ? Math.max(s, spot.lo) : Math.min(s, spot.hi);
  const back = here ? Math.abs(goal - from) : (forward ? from : ed.length - from) + left[at(graph, pos.edge, graph.other(pos.edge, pos.toward))];
  const cost = Math.abs(from - s) + spot.cost + back;
  return cost < on.cost ? { kind: 'turn', cost, s: from, room: forward ? spot.hi - s : s - spot.lo } : on;
}
