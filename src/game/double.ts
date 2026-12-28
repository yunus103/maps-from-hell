// Two orders at once (the power of the rank Kıdemli Kurye, GDD §2.0.4): which two cards of a board go together, and in
// what order their stops are driven. Both parcels are picked up first; shift.ts plays the stops one after the other.
import type { Leg, RoutePos } from './orders';
import type { OrderOffer, PairOffer, Place, RoadGraph, ShiftModifiers } from './types';
import { buildOffer, routeLeg, timeBudget } from './orders';
import { districtTuning } from './missions/tuning';

const WAY_MAX = 0.75; // the way for both ÷ driving one after the other: above this they do not share enough of it
const LENGTH_MAX = 2200; // m, the whole round
const DAY_SPEED = 12; // m/s: what is left of the day must be enough for the round at this pace
const BONUS = 0.15; // × both fares, when both arrive
const NEAR_TRIED = 8; // shops and homes nearest to the other card's stops tried when one is moved next to it
// Whose stop comes when: 0 = the first card of the pair, 1 = the second. Both pickups, then both doors.
const ROUNDS = [[0, 1, 0, 1], [0, 1, 1, 0], [1, 0, 0, 1], [1, 0, 1, 0]];

// Only plain parcels and loads: nobody waits in the back seat, and a story, a job or a deadline stays on its own.
const plain = (o: OrderOffer): boolean => !o.mission && o.package !== 'passenger' && o.package !== 'urgent';

function legsOf(graph: RoadGraph, from: RoutePos, places: Place[]): Leg[] {
  let at = from;
  return places.map((p) => {
    const leg = routeLeg(graph, at, p);
    at = leg.end;
    return leg;
  });
}
const total = (legs: Leg[]): number => legs.reduce((s, l) => s + l.length, 0);

// The shortest round for the two, null when they do not share the way.
function round(graph: RoadGraph, from: RoutePos, two: [OrderOffer, OrderOffer]): { stops: number[]; legs: Leg[]; length: number } | null {
  const best = ROUNDS.map((stops) => {
    const legs = legsOf(graph, from, stops.map((who, i) => (i < 2 ? two[who].pickup : two[who].dropoff)));
    return { stops, legs, length: total(legs) };
  }).reduce((a, b) => (b.length < a.length ? b : a));
  const [a, b] = two;
  const apart = Math.min(
    total(legsOf(graph, from, [a.pickup, a.dropoff, b.pickup, b.dropoff])),
    total(legsOf(graph, from, [b.pickup, b.dropoff, a.pickup, a.dropoff])),
  );
  return best.length <= LENGTH_MAX && best.length <= WAY_MAX * apart ? best : null;
}

// The two cards that go together best, if any do. dayLeft: s until the shift ends.
export function findPair(graph: RoadGraph, from: RoutePos, offers: OrderOffer[], dayLeft = Infinity): PairOffer | null {
  const cards = offers.filter(plain);
  let best: { two: [OrderOffer, OrderOffer]; r: NonNullable<ReturnType<typeof round>> } | null = null;
  for (let i = 0; i < cards.length; i++) {
    for (let j = i + 1; j < cards.length; j++) {
      const r = round(graph, from, [cards[i], cards[j]]);
      if (r && r.length <= DAY_SPEED * dayLeft && (!best || r.length < best.r.length)) best = { two: [cards[i], cards[j]], r };
    }
  }
  if (!best) return null;
  const { two, r } = best;
  // Each has the time to its own door on this round.
  const timed = two.map((o, who) => ({ ...o, expectedTime: timeBudget(o.package, r.legs.slice(0, r.stops.lastIndexOf(who) + 1)) }));
  return {
    orders: [timed[0], timed[1]], stops: r.stops, length: r.length, bonus: Math.round((BONUS * (two[0].baseFare + two[1].baseFare)) / 5) * 5,
  };
}

// Few boards hold such a pair by themselves: one card then gets a shop and a door near the way of another. Like
// withCrossDistrict: after the story and job slots are placed, and only plain cards are touched.
export function withPair(graph: RoadGraph, from: RoutePos, rand: () => number, mods: ShiftModifiers, offers: OrderOffer[]): OrderOffer[] {
  const cards = offers.filter(plain);
  if (cards.length < 2 || findPair(graph, from, offers)) return offers;
  const [stay, move] = cards;
  const used = new Set(offers.filter((o) => o !== move).flatMap((o) => [o.pickup.id, o.dropoff.id]));
  const nearest = (to: Place, fits: (p: Place) => boolean) =>
    graph.openPlaces.filter((p) => !used.has(p.id) && fits(p)).map((p) => ({ p, d: graph.placeDist(to, p) })).sort((a, b) => a.d - b.d).slice(0, NEAR_TRIED).map((c) => c.p);
  const shops = nearest(stay.pickup, (p) => p.kind === 'shop' && p.shop === move.item.shop);
  const homes = nearest(stay.dropoff, (p) => p.kind === 'home');
  const ways = shops.flatMap((pickup) => homes.map((dropoff) => ({ pickup, dropoff })))
    .filter((w) => graph.placeDist(w.pickup, w.dropoff) >= districtTuning().minDropoff);
  while (ways.length > 0) {
    const w = ways.splice(Math.floor(rand() * ways.length), 1)[0];
    if (!round(graph, from, [stay, { ...move, ...w }])) continue;
    const moved = { ...move, ...buildOffer(graph, from, move.item, w.pickup, w.dropoff, false, mods), note: undefined }; // the note may name the districts of the old way
    return offers.map((o) => (o === move ? moved : o));
  }
  return offers;
}
