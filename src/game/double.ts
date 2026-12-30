// Two orders at once (the power of the rank Kıdemli Kurye, GDD §2.0.4): which two cards of a board go together, and in
// what order their stops are driven. Both parcels are picked up first; shift.ts plays the stops one after the other.
import type { Leg, RoutePos } from './orders';
import type { ItemDef, OrderOffer, PairOffer, Place, RoadGraph, ShiftModifiers } from './types';
import { CUSTOMER_NAMES, portraitOf } from './customers';
import { ITEMS, buildOffer, routeLeg, timeBudget } from './orders';
import { careerShifts } from './progression';
import { activeVehicle, carries } from './vehicles';
import { districtTuning } from './missions/tuning';
import { readJSON, writeJSON } from '../storage';

const WAY_MAX = 0.75; // the way for both ÷ driving one after the other: above this they do not share enough of it
const LENGTH_MAX = 2200; // m, the whole round
const DAY_SPEED = 10; // m/s: what is left of the day must be enough for the round at this pace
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

type Way = Pick<OrderOffer, 'pickup' | 'dropoff'>;
// The shops for `item` and the doors near those of `stay`, nearest first.
function waysNextTo(graph: RoadGraph, stay: OrderOffer, item: ItemDef, used: Set<number>, doors = Infinity): Way[] {
  const nearest = (to: Place, fits: (p: Place) => boolean) =>
    graph.openPlaces.filter((p) => !used.has(p.id) && fits(p)).map((p) => ({ p, d: graph.placeDist(to, p) })).sort((a, b) => a.d - b.d).slice(0, NEAR_TRIED);
  const shops = nearest(stay.pickup, (p) => p.kind === 'shop' && p.shop === item.shop);
  const homes = nearest(stay.dropoff, (p) => p.kind === 'home').filter((c) => c.d <= doors);
  return shops.flatMap((s) => homes.map((h) => ({ way: { pickup: s.p, dropoff: h.p }, d: s.d + h.d })))
    .filter(({ way }) => graph.placeDist(way.pickup, way.dropoff) >= districtTuning().minDropoff)
    .sort((a, b) => a.d - b.d).map((c) => c.way);
}
const without = (offers: OrderOffer[], move: OrderOffer) => new Set(offers.filter((o) => o !== move).flatMap((o) => [o.pickup.id, o.dropoff.id]));

// Few boards hold such a pair by themselves: one card then gets a shop and a door near the way of another. Like
// withCrossDistrict: after the story and job slots are placed, and only plain cards are touched.
export function withPair(graph: RoadGraph, from: RoutePos, rand: () => number, mods: ShiftModifiers, offers: OrderOffer[]): OrderOffer[] {
  const cards = offers.filter(plain);
  if (cards.length < 2 || findPair(graph, from, offers)) return offers;
  const [stay, move] = cards;
  const ways = waysNextTo(graph, stay, move.item, without(offers, move));
  while (ways.length > 0) {
    const w = ways.splice(Math.floor(rand() * ways.length), 1)[0];
    if (!round(graph, from, [stay, { ...move, ...w }])) continue;
    const moved = { ...move, ...buildOffer(graph, from, move.item, w.pickup, w.dropoff, false, mods), note: undefined }; // the note may name the districts of the old way
    return offers.map((o) => (o === move ? moved : o));
  }
  return offers;
}

// ---------- the taste ----------
// From the career's second shift on, one easy pair with neighbouring doors, long before the rank that brings two at once
// for good: offered until it is taken, or passed over twice.
const TASTE_KEY = 'mfh.taste.v1';
const TASTE_REFUSED = 2;
const TASTE_DOORS = 300; // m of driving between the two doors
const TASTE_LENGTH = 1800; // m, the round
const TASTE_TIME = 180; // s of the day it needs
const TASTE_ROUNDS = 32; // tried on one board at most: measuring one is a dozen routes...
const TASTE_WAYS = 3; // ...and of these for one thing to carry, the nearest first
interface Taste { taken: boolean; refused: number }
const readTaste = (): Taste => {
  const v = readJSON<Partial<Taste>>(TASTE_KEY, {});
  return { taken: v.taken === true, refused: Number(v.refused) || 0 };
};
export function noteTaste(taken: boolean) {
  const t = readTaste();
  writeJSON(TASTE_KEY, { taken: t.taken || taken, refused: t.refused + (taken ? 0 : 1) } satisfies Taste);
}

/** The board with such a pair on it, null when it is not due or nothing fits: the next board is asked again. */
export function withTaste(graph: RoadGraph, from: RoutePos, rand: () => number, mods: ShiftModifiers, offers: OrderOffer[], dayLeft: number): OrderOffer[] | null {
  const t = readTaste();
  if (careerShifts() < 1 || t.taken || t.refused >= TASTE_REFUSED || dayLeft < TASTE_TIME) return null;
  const story = (o: OrderOffer) => o.mission?.kind === 'regular' || o.mission?.kind === 'special';
  const others = ITEMS.filter((i) => i.package === 'normal' && carries(activeVehicle(), i) && !offers.some((o) => o.item.id === i.id));
  // The other parcel takes the place of a plain card, else of a ride, a rush or a job. It stays what it is if its shop
  // allows, but anything ordinary will do.
  const swaps = offers.filter(plain).flatMap((stay) => offers.filter((o) => o !== stay && !story(o)).map((move) => ({ stay, move })))
    .sort((a, b) => Number(plain(b.move)) - Number(plain(a.move)));
  for (const { stay, move } of swaps) {
    const used = without(offers, move);
    const items = [...(plain(move) ? [move.item] : []), ...others];
    let rounds = Math.ceil(TASTE_ROUNDS / swaps.length);
    while (items.length > 0 && rounds > 0) {
      const [item] = items.splice(items[0] === move.item ? 0 : Math.floor(rand() * items.length), 1);
      const w = waysNextTo(graph, stay, item, used, TASTE_DOORS).slice(0, TASTE_WAYS).find((way) => {
        const r = rounds-- > 0 ? round(graph, from, [stay, { ...move, ...way }]) : null;
        return r && r.length <= TASTE_LENGTH;
      });
      if (!w) continue;
      const { customer, customerPortrait } = plain(move) ? move : someone(offers, rand);
      const built = { ...buildOffer(graph, from, item, w.pickup, w.dropoff, false, mods), customer, customerPortrait };
      return offers.map((o) => (o === move ? built : o));
    }
  }
  return null;
}
function someone(offers: OrderOffer[], rand: () => number): Pick<OrderOffer, 'customer' | 'customerPortrait'> {
  const names = CUSTOMER_NAMES.filter((n) => !offers.some((o) => o.customer?.en === n.en));
  const customer = names[Math.floor(rand() * names.length)];
  return { customer, customerPortrait: portraitOf(customer) };
}
