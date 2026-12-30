import type {
  ActiveOrder, CarSample, DeliveryResult, EdgeId, ItemDef, L10n, LoadArrival, LoadBeat, LoadSoul, OrderOffer, PackageKind, PassengerId, Place,
  RoadGraph, ShiftModifiers, ShopTag,
} from './types';
import { CUSTOMER_NAMES, ITEM_NOTES, NOTES, portraitOf } from './customers';
import { exitDir } from '../world/roadGraph';
import { districtAt, districts } from '../world/districtMap';
import { activeVehicle, carries, fareMulFor } from './vehicles';
import { LIE_SLACK_S } from './yoldas/lies';
import { UTURN_COST, bestExit, exitCost, plan, type RoutePos } from './route';
import { arrival, newLoad, stepLoad } from './loads';
import { readText } from '../storage';
import { districtTuning } from './missions/tuning';
import { feelRide } from './patience';
import {
  type BoardMemory, customerWeight, itemWeight, knownShare, pickWeighted, placeWeight, shownLately, stay, streetKey,
} from './jobHistory';

// Budget = the route YOLDAŞ will actually give (from the car's heading, U-turns only where the street has room, around
// fake streets) at ~7 m/s, plus time per junction and slack for the pickup stop and one dead end/reverse.
export const EXPECTED_SPEED = 7; // m/s
const EXPECTED_SLACK = 30; // s
const JUNCTION_TIME = 0.8; // s per junction passed
const MIN_TIME = 45; // s
const URGENT_TIME = 0.85;
const HEAVY_TIME = 1.2;
const PASSENGER_MIN_DIST = 450;
const NEAR_DROPOFF_MAX = 950; // m: short orders (slots B/C) stay under this when they can
const FALLBACK_DROPOFF_DIST = 90; // m: floor when nothing on the map reaches the full minimum from this pickup
const FALLBACK_PASSENGER_DIST = 120;
const NEAR_PICKUP = 200; // m along the given route: items with a shop this close are preferred
const NEAR_SHOPS = 0.5; // pickups come from the nearer half of the matching shops (at least one)
const FARE_BASE = 40;
const HEAVY_FARE = 1.25;
const PASSENGER_FARE = 1.2;
const TIP_START = 40; // ₺ on a plain job; the road moves it from there (tip.ts)
const TIP_START_MAX = 60;
const TIP_BY_KIND: Record<PackageKind, number> = { normal: 1, fragile: 1, urgent: 1.15, heavy: 1.1, passenger: 1 };
const TIP_LONG = 1.2;
const TIP_PAY_SHARE = 0.5; // of a mission order's extra pay that also shows in its starting tip
const CROSS_CHANCE = 0.3; // per board, on a map with two districts
const CROSS_STAY = 3; // in a career: doors in a row in one district from which the chance grows, until it is certain...
const CROSS_STAY_STEP = 0.15; // ...by this much per door more
const CROSS_MIN = 1300; // m, full route car → pickup → dropoff
const CROSS_MAX = 2200;
const CROSS_PAY = 1.1; // × the normal fare and tip
const CROSS_PICKUPS = 8; // nearest shops of the item in the car's district tried
const CROSS_TRIES = 6;
const LONG_MARGIN = 1.3; // × the board's second-longest route
// Late tips decay softly to a floor instead of falling off a cliff.
const TIP_DECAY = 0.7; // share lost over one extra expected time
const TIP_FLOOR = 0.3;
const CANCEL_AT = 2.5; // × expected time
const STARS_4_UNTIL = 1.3; // × expected time
const STARS_3_UNTIL = 1.7;
const COND_STARS: [number, number][] = [[85, 5], [60, 4], [35, 3], [10, 2]]; // passenger comfort ≥ → stars, else 1
const ARRIVAL_STARS: Record<LoadArrival, number> = { fine: 5, battered: 4, mess: 3 };
const RIDE_SHARE_MIN = 0.2; // of the fare, paid even when a job is called off right after it was taken
const PASSENGER_STAR_UP = 8; // ₺ from passenger reactions: +1 star
const PASSENGER_STAR_DOWN = -5; // −1 star
// Board variety
const FRAGILE_SLOT_CHANCE = 0.6; // slot B: fragile, else heavy
const PASSENGER_SLOT_CHANCE = 0.5; // slot C: passenger, else urgent
const RECENT_ITEMS = 6; // items skipped on the next board (two boards' worth)
const RECENT_SHOPS = 4; // pickup places skipped on the next boards
const RECENT_FLAVOUR = 10; // customer names / generic notes not reused this soon
const NOTE_CHANCE = 0.7;
const ITEM_NOTE_CHANCE = 0.65; // share of notes taken from the item's own list when it has one
const WAYS_TRIED = 4; // in a career: shop and door pairs drawn per slot, the way least driven lately is taken

// Every item has art under ui/orders/<id>.png; the emoji stands in while a picture can't be loaded.
const ART_EMOJI: Record<string, string> = {};
const item = (id: string, pkg: PackageKind, shop: ShopTag, emoji: string, en: string, tr: string, soul?: LoadSoul): ItemDef => {
  ART_EMOJI[id] = emoji;
  return { id, name: { en, tr }, icon: `ui/orders/${id}.png`, package: pkg, shop, ...(soul ? { soul } : {}) };
};
const passenger = (id: PassengerId, emoji: string, en: string, tr: string): ItemDef => {
  ART_EMOJI[`p_${id}`] = emoji;
  return { id: `p_${id}`, name: { en, tr }, icon: `ui/passengers/${id}_neutral.png`, package: 'passenger', shop: null, passenger: id };
};

export const ITEMS: ItemDef[] = [
  // normal
  item('doner', 'normal', 'kebab', '🥙', 'Döner', 'Döner'),
  item('adana', 'normal', 'kebab', '🌯', 'Adana dürüm', 'Adana dürüm'),
  item('lahmacun', 'normal', 'lahmacun', '🫓', 'Lahmacun', 'Lahmacun'),
  item('pide', 'normal', 'lahmacun', '🫓', 'Pide', 'Pide'),
  item('simit', 'normal', 'bakery', '🥯', 'Simit (5 pcs)', 'Simit (5 adet)'),
  item('pogaca', 'normal', 'bakery', '🥐', 'Poğaça', 'Poğaça'),
  item('groceries', 'normal', 'grocer', '🛍️', 'Grocery bag', 'Bakkal poşeti'),
  item('bouquet', 'normal', 'florist', '💐', 'Bouquet', 'Buket'),
  item('catfood', 'normal', 'petshop', '🐟', 'Cat food', 'Kedi maması'),
  item('birdseed', 'normal', 'petshop', '🐦', 'Budgie seed', 'Muhabbet kuşu yemi'),
  item('charger', 'normal', 'electronics', '🔌', 'Phone charger', 'Telefon şarjı'),
  item('phone_case', 'normal', 'electronics', '📱', 'Glitter phone case', 'Simli telefon kılıfı'),
  item('school_supplies', 'normal', 'stationery', '✏️', 'School supplies', 'Okul malzemesi'),
  // fragile
  item('cake', 'fragile', 'bakery', '🎂', 'Birthday cake', 'Doğum günü pastası', 'cake'),
  item('wedding_cake', 'fragile', 'bakery', '💒', 'Wedding cake (4 tiers)', 'Düğün pastası (4 kat)', 'tiers'),
  item('baklava', 'fragile', 'bakery', '🍯', 'Baklava tray', 'Tepsi baklava'),
  item('eggs', 'fragile', 'grocer', '🥚', 'Eggs (30 pack)', "Yumurta (30'lu)", 'eggs'),
  item('tea_glasses', 'fragile', 'grocer', '🍵', 'Tea glass set', 'Çay bardağı takımı', 'glasses'),
  item('fish', 'fragile', 'petshop', '🐠', 'Goldfish in a bag', 'Poşette japon balığı', 'fish'),
  item('cat', 'fragile', 'petshop', '🐈', 'Angry cat (carrier)', 'Sinirli kedi (kafeste)', 'cat'),
  item('parrot', 'fragile', 'petshop', '🦜', 'Talking parrot', 'Konuşan papağan', 'parrot'),
  item('phone', 'fragile', 'electronics', '📲', 'New phone', 'Yeni telefon', 'phone'),
  item('tv', 'fragile', 'electronics', '📺', 'Flat-screen TV', 'Düz ekran TV', 'tv'),
  item('vase_flowers', 'fragile', 'florist', '🏺', 'Flowers in a crystal vase', 'Kristal vazoda çiçek', 'vase'),
  // urgent
  item('icecream', 'urgent', 'icecream', '🍦', 'Ice cream', 'Dondurma', 'cone'),
  item('maras', 'urgent', 'icecream', '🍨', 'Maraş ice cream cone', 'Maraş dondurması', 'cone'),
  item('medicine', 'urgent', 'pharmacy', '💊', 'Medicine', 'İlaç'),
  item('formula', 'urgent', 'pharmacy', '🍼', 'Baby formula', 'Bebek maması'),
  item('documents', 'urgent', 'stationery', '📜', 'Signed documents', 'İmzalı evrak'),
  item('iskender', 'urgent', 'kebab', '🍖', 'Hot İskender', 'Sıcak İskender'),
  item('kunefe', 'urgent', 'kebab', '🧀', 'Hot künefe', 'Sıcak künefe'),
  // heavy
  item('watermelon', 'heavy', 'grocer', '🍉', 'Giant watermelon', 'Dev karpuz', 'melon'),
  item('water_jug', 'heavy', 'grocer', '💧', '19 L water jug', '19 litre damacana'),
  item('rice', 'heavy', 'grocer', '🌾', '25 kg rice sack', '25 kg pirinç çuvalı'),
  item('washing_machine', 'heavy', 'electronics', '🧺', 'Washing machine', 'Çamaşır makinesi', 'machine'),
  item('cat_litter', 'heavy', 'petshop', '🪣', '20 kg cat litter', '20 kg kedi kumu'),
  item('printer', 'heavy', 'stationery', '🖨️', 'Office printer', 'Ofis yazıcısı', 'printer'),
  item('ficus', 'heavy', 'florist', '🪴', 'Potted ficus', 'Saksıda ficus'),
  // passengers (picked up at a home)
  passenger('teyze', '👵', 'Auntie (ride)', 'Teyze (yolcu)'),
  passenger('abi', '😎', 'Party abi (ride)', 'Abi (yolcu)'),
  passenger('plaza', '💼', 'Plaza guy (ride)', 'Plazacı (yolcu)'),
  passenger('tourist', '📸', 'Tourist (ride)', 'Turist (yolcu)'),
  passenger('grandpa', '👴', 'Grandpa (ride)', 'Dede (yolcu)'),
  passenger('bride', '👰', 'Bride (ride)', 'Gelin (yolcu)'),
  passenger('student', '🎧', 'Student (ride)', 'Öğrenci (yolcu)'),
  passenger('sleeper', '😴', 'Night-shift worker (ride)', 'Gececi (yolcu)'),
];

// Shown on the ticket as the customer; must match the names in passengers.ts PASSENGERS.
export const PASSENGER_NAMES: Record<PassengerId, L10n> = {
  teyze: { en: 'Auntie Ayşe', tr: 'Ayşe Teyze' },
  abi: { en: 'Emre Abi', tr: 'Emre Abi' },
  plaza: { en: 'Office Guy Kerem', tr: 'Plazacı Kerem' },
  tourist: { en: 'Tourist Steve', tr: 'Turist Steve' },
  grandpa: { en: 'Grandpa Nuri', tr: 'Nuri Dede' },
  bride: { en: 'Bride Selin', tr: 'Gelin Selin' },
  student: { en: 'Student Deniz', tr: 'Öğrenci Deniz' },
  sleeper: { en: 'Night-Shift İsmail', tr: 'Gececi İsmail' },
};

export const itemEmoji = (i: ItemDef): string => ART_EMOJI[i.id] ?? '📦';

let nextOfferId = 1;
// Offers of an unfinished shift keep their ids: new ones must not get the same.
export const skipOfferIds = (used: number[]) => void (nextOfferId = Math.max(nextOfferId, ...used.map((id) => id + 1)));
// Module-level so variety carries across boards; a career shift starts with those of the last one.
const recentItems: string[] = [];
const recentShops: number[] = [];
const recentNames: L10n[] = [];
const recentNotes: L10n[] = [];

// daily: a run must not depend on the boards of earlier runs.
export function resetOrderMemory(daily: boolean) {
  recentItems.length = recentShops.length = recentNames.length = recentNotes.length = 0;
  if (!daily) recallBoards(shownLately());
}
// Also for a shift taken up again: its next boards depend on what it has already shown.
export function recallBoards(m: BoardMemory) {
  recentItems.length = recentShops.length = recentNames.length = recentNotes.length = 0;
  recentItems.push(...m.items);
  recentShops.push(...m.shops);
  recentNames.push(...CUSTOMER_NAMES.filter((n) => m.names.includes(n.en)));
  recentNotes.push(...NOTES.filter((n) => m.notes.includes(n.en)));
}
export const boardMemory = (): BoardMemory => ({
  items: [...recentItems], shops: [...recentShops], names: recentNames.map((n) => n.en), notes: recentNotes.map((n) => n.en),
});

function pick<T>(list: T[], rand: () => number): T {
  return list[Math.floor(rand() * list.length)];
}

function remember<T>(ring: T[], v: T, max: number) {
  ring.push(v);
  if (ring.length > max) ring.shift();
}

function pickFresh(list: L10n[], recent: L10n[], rand: () => number, weight: (name: string) => number = () => 1): L10n {
  const fresh = list.filter((v) => !recent.includes(v));
  const v = pickWeighted(fresh.length > 0 ? fresh : list, (n) => weight(n.en), rand);
  remember(recent, v, RECENT_FLAVOUR);
  return v;
}

function flavour(item: ItemDef, rand: () => number, career: boolean): Pick<OrderOffer, 'customer' | 'note' | 'customerPortrait'> {
  const own = ITEM_NOTES[item.id];
  if (item.passenger) return { customer: PASSENGER_NAMES[item.passenger], note: own ? pick(own, rand) : undefined };
  const customer = pickFresh(CUSTOMER_NAMES, recentNames, rand, career ? customerWeight : undefined);
  const customerPortrait = portraitOf(customer);
  if (rand() >= NOTE_CHANCE) return { customer, customerPortrait };
  return { customer, customerPortrait, note: own && rand() < ITEM_NOTE_CHANCE ? pick(own, rand) : pickFresh(NOTES, recentNotes, rand) };
}

export type { RoutePos };

export interface Leg {
  length: number; // m, U-turns included at their price (route.ts)
  junctions: number;
  end: RoutePos; // at the place, moving the way the car arrives
}

// The honest route as the navigator would give it. `path` (optional) collects the edges taken after the start edge, in
// order; an edge that follows itself, or the start edge coming first, means turning round in it.
export function routeLeg(graph: RoadGraph, from: RoutePos, place: Place, path?: EdgeId[]): Leg {
  let pos = from;
  let length = 0;
  for (let junctions = 0; junctions < 60; ) {
    const p = plan(graph, pos, place);
    if (p.kind === 'ahead') return { length: length + p.cost, junctions, end: { edge: pos.edge, t: place.t, toward: pos.toward } };
    const e = graph.edges[pos.edge];
    length += Math.abs(p.s - pos.t * e.length);
    if (p.kind === 'turn') {
      const back: RoutePos = { edge: pos.edge, t: p.s / e.length, toward: graph.other(pos.edge, pos.toward) };
      length += p.cost - Math.abs(p.s - pos.t * e.length) - plan(graph, back, place).cost;
      path?.push(pos.edge);
      pos = back;
      continue;
    }
    const n = pos.toward;
    const next = bestExit(graph, n, pos.edge, place);
    if (next === null || exitCost(graph, n, next, place) === Infinity) length += UTURN_COST; // a dead end: the only way on is back
    const x = next === null || exitCost(graph, n, next, place) === Infinity ? pos.edge : next;
    path?.push(x);
    junctions++;
    pos = { edge: x, t: graph.edges[x].a === n ? 0 : 1, toward: graph.other(x, n) };
  }
  // Should not happen on a connected map: fall back to the plain shortest path.
  return { length: length + graph.distToPlace(pos.toward, place), junctions: 40, end: { edge: place.edge, t: place.t, toward: graph.edges[place.edge].b } };
}

/** The streets of the way over a pickup to a door, as the job history keeps them. */
export function streetsOf(graph: RoadGraph, from: RoutePos, pickup: Place, dropoff: Place): number[] {
  const out: number[] = [];
  let at = from;
  for (const place of [pickup, dropoff]) {
    const path: EdgeId[] = [];
    const { end } = routeLeg(graph, at, place, path);
    let { edge, toward } = at;
    out.push(streetKey(graph, edge, toward));
    for (const next of path) {
      toward = graph.other(next, toward);
      edge = next;
      out.push(streetKey(graph, edge, toward));
    }
    at = end;
  }
  return out;
}

// Where the car is, moving the way it faces. At a junction or off-road: on the open street it faces most.
export function carPos(graph: RoadGraph, x: number, z: number, heading: number): RoutePos {
  const hx = Math.sin(heading);
  const hz = Math.cos(heading);
  const pos = graph.locate(x, z);
  if (pos.kind === 'edge') {
    const e = graph.edges[pos.edge];
    const at = graph.sample(pos.edge, pos.t);
    const toB = hx * at.dirX + hz * at.dirZ >= 0;
    return { edge: pos.edge, t: pos.t, toward: toB ? e.b : e.a };
  }
  const n = pos.kind === 'node' ? pos.node : graph.nearestNode(x, z);
  const nd = graph.nodes[n];
  let best = nd.edges.find((id) => !graph.edges[id].fake) ?? nd.edges[0];
  let bestDot = -Infinity;
  for (const id of nd.edges) {
    if (graph.edges[id].fake) continue;
    const u = exitDir(graph, id, n);
    const dot = hx * u.x + hz * u.z;
    if (dot > bestDot) [best, bestDot] = [id, dot];
  }
  return { edge: best, t: graph.edges[best].a === n ? 0 : 1, toward: graph.other(best, n) };
}

// Seconds an average driver needs for `leg`, before package-kind and modifier scaling.
export const legSeconds = (leg: Leg): number => leg.length / EXPECTED_SPEED + leg.junctions * JUNCTION_TIME;

// Rank-based head start, set by the shift at run start (1 on the Daily Route so every player sees the same timers).
let rookieTimeScale = 1;
export const setRookieTimeScale = (mul: number) => void (rookieTimeScale = mul);

export const distanceFare = (m: number): number => districtTuning().farePerM * m;

// legs: the way from accepting the job to its door; the slack is for two stops, so a door with more before it gets more.
export function timeBudget(kind: PackageKind, legs: Leg[]): number {
  const kindMul = kind === 'urgent' ? URGENT_TIME : kind === 'heavy' ? HEAVY_TIME : 1;
  const slack = ((EXPECTED_SLACK + LIE_SLACK_S) * legs.length) / 2;
  return (legs.reduce((s, l) => s + legSeconds(l), 0) + slack) * kindMul * rookieTimeScale;
}

// pay: × fare and tip in place of the vehicle's fare bonus (mission orders); time: × the time budget.
interface OfferScale { pay: number; time: number }

export function buildOffer(
  graph: RoadGraph, from: RoutePos, item: ItemDef, pickup: Place, dropoff: Place, long: boolean, _mods: ShiftModifiers,
  scale?: OfferScale,
): OrderOffer {
  const kind = item.package;
  const toPickup = routeLeg(graph, from, pickup);
  const toDropoff = routeLeg(graph, toPickup.end, dropoff);
  const routeLength = toPickup.length + toDropoff.length;
  const expectedTime = Math.max(MIN_TIME, timeBudget(kind, [toPickup, toDropoff]) * (scale?.time ?? 1));
  const fare = Math.round(FARE_BASE + distanceFare(routeLength));
  const v = activeVehicle();
  const pay = scale?.pay ?? 1;
  const fareMul = (kind === 'heavy' ? HEAVY_FARE : kind === 'passenger' ? PASSENGER_FARE : 1) * (scale ? scale.pay : fareMulFor(v, item));
  return {
    id: nextOfferId++,
    item,
    pickup,
    dropoff,
    package: kind,
    long,
    routeLength,
    pickupLength: toPickup.length,
    expectedTime,
    baseFare: Math.round(fare * fareMul),
    tipStart: Math.round(Math.min(TIP_START_MAX, TIP_START * (long ? TIP_LONG : 1) * TIP_BY_KIND[kind] * v.tipMul * (1 + (pay - 1) * TIP_PAY_SHARE))),
  };
}

// An order for a given item / pickup / dropoff, for the mission stubs (regulars, specials, vehicle jobs).
// payMul replaces the vehicle's fare bonus and also scales the tip; the caller adds flavour and the `mission` tag.
export function buildMissionOffer(
  graph: RoadGraph, from: RoutePos, item: ItemDef, pickup: Place, dropoff: Place, mods: ShiftModifiers, payMul = 1, timeMul = 1,
): OrderOffer {
  return buildOffer(graph, from, item, pickup, dropoff, false, mods, { pay: payMul, time: timeMul });
}

// Dev: localStorage.setItem('mfh.dev.item', 'eggs') puts that item first on every board.
const devItem = () => (import.meta.env.DEV ? ITEMS.find((i) => i.id === readText('mfh.dev.item')) : undefined);

/** What a day's board is about (dailyProgramme.ts), in place of the usual three slots. */
export interface BoardTaste {
  slots: readonly PackageKind[][]; // per card the kinds it may be, the wanted one first; the first card goes far
  items?: readonly string[]; // item ids that come before the others of their kind
}

// Three slots: A normal food (far dropoff), B fragile or heavy, C urgent or passenger. A slot first tries items not
// offered on the last two boards, its other kind next, then normal; a slot with nothing on the map stays empty.
// No shop or home appears twice on a board, recent pickup shops are avoided, and pickups come from the shops nearest
// along the given route. "Long haul" goes to whichever offer has the longest full route afterwards.
// maxPickup: m of driving to a pickup, kept to wherever some shop of the item is that close (firstShift.ts).
// career: what the last shifts brought is less likely (jobHistory.ts). Without it nothing but `rand` decides.
export function makeOffers(
  graph: RoadGraph, from: RoutePos, rand: () => number, mods: ShiftModifiers, maxPickup: number | null = null, career = false,
  taste?: BoardTaste,
): OrderOffer[] {
  const homes = graph.openPlaces.filter((p) => p.kind === 'home');
  if (homes.length === 0) return [];
  const tuning = districtTuning();
  const vehicle = activeVehicle();
  const onBoard = new Set<string>();
  const usedPlaces = new Set<number>();
  const offers: OrderOffer[] = [];
  const free = (p: Place) => !usedPlaces.has(p.id);
  const placeW = new Map<number, number>();
  const placeWOf = (p: Place) => (career ? placeW.get(p.id) ?? placeW.set(p.id, placeWeight(p)).get(p.id)! : 1);

  const shopsFor = (i: ItemDef) => graph.openPlaces.filter((p) => p.kind === 'shop' && p.shop === i.shop && free(p));
  const usable = (i: ItemDef) =>
    carries(vehicle, i) && !onBoard.has(i.id) && (i.package === 'passenger' ? homes.filter(free).length > 1 : shopsFor(i).length > 0);

  // Items whose shop (or, for rides, some home) is close along the given route come first: short orders, more of them.
  const legTo = new Map<number, number>();
  const legLen = (p: Place) => legTo.get(p.id) ?? legTo.set(p.id, routeLeg(graph, from, p).length).get(p.id)!;
  const near = (i: ItemDef) => (i.package === 'passenger' ? homes.filter(free) : shopsFor(i)).some((p) => legLen(p) <= (maxPickup ?? NEAR_PICKUP));
  // In a career: neither the same thing again nor another one from the same counter, nor the same passenger.
  const itemWOf = (i: ItemDef): number => {
    if (!career) return 1;
    return itemWeight(i.id) * (i.passenger ? customerWeight(PASSENGER_NAMES[i.passenger].en) : Math.max(...shopsFor(i).map(placeWOf)));
  };
  const choose = (kinds: PackageKind[]): ItemDef | null => {
    const passes = [[true, true], [false, true], [true, false], [false, false]].map(([fresh, close]) => ({ fresh, close }));
    // On a day with a theme the wanted kind counts for more than a shop close by.
    const tries = taste ? kinds.flatMap((k) => passes.map((p) => ({ k, ...p }))) : passes.flatMap((p) => kinds.map((k) => ({ k, ...p })));
    for (const { k, fresh, close } of tries) {
      const pool = ITEMS.filter(
        (i) => i.package === k && usable(i) && (!fresh || !recentItems.includes(i.id)) && (!close || near(i)),
      );
      const wanted = pool.filter((i) => taste?.items?.includes(i.id));
      if (pool.length > 0) return pickWeighted(wanted.length > 0 ? wanted : pool, itemWOf, rand);
    }
    return null;
  };

  const pickPickup = (list: Place[]): Place => {
    const close = maxPickup === null ? [] : list.filter((p) => legLen(p) <= maxPickup);
    const shops = close.length ? close : list;
    const fresh = shops.filter((p) => !recentShops.includes(p.id));
    const byDist = (fresh.length ? fresh : shops)
      .map((p) => ({ p, d: legLen(p) }))
      .sort((a, b) => a.d - b.d);
    return pickWeighted(byDist.slice(0, Math.max(1, Math.ceil(byDist.length * NEAR_SHOPS))), (c) => placeWOf(c.p), rand).p;
  };

  const slot = (kinds: PackageKind[], far: boolean) => {
    const item = choose(kinds);
    if (!item) return;
    onBoard.add(item.id);
    const ride = item.package === 'passenger';
    let way: [Place, Place] | null = null;
    let known = Infinity;
    for (let i = 0; i < (career ? WAYS_TRIED : 1); i++) {
      const w = drawWay(item, ride, far);
      if (!w) continue;
      const k = career ? knownShare(graph, streetsOf(graph, from, ...w)) : 0;
      if (k < known) [way, known] = [w, k];
    }
    if (!way) return;
    const [pickup, dropoff] = way;
    usedPlaces.add(pickup.id);
    usedPlaces.add(dropoff.id);
    offers.push({ ...buildOffer(graph, from, item, pickup, dropoff, false, mods), ...flavour(item, rand, career) });
  };

  const drawWay = (item: ItemDef, ride: boolean, far: boolean): [Place, Place] | null => {
    const pickup = pickPickup(ride ? homes.filter(free) : shopsFor(item));
    const targets = (ride ? graph.openPlaces.filter((p) => p.kind !== 'mechanic') : homes).filter((p) => p !== pickup && free(p));
    const minDist = ride ? PASSENGER_MIN_DIST : tuning.minDropoff;
    const reachable = targets
      .map((h) => ({ h, d: graph.placeDist(pickup, h) }))
      .filter((c) => c.d < Infinity)
      .sort((a, b) => a.d - b.d);
    let candidates = reachable.filter((c) => c.d >= minDist);
    if (candidates.length === 0) {
      // Keep the slot: the farthest few above the old minimum instead of an empty board card.
      const floor = ride ? FALLBACK_PASSENGER_DIST : FALLBACK_DROPOFF_DIST;
      candidates = reachable.filter((c) => c.d >= floor).slice(-3);
      if (candidates.length === 0) return null;
    } else if (far) candidates = candidates.slice(Math.floor(candidates.length / 4), Math.ceil((candidates.length * 3) / 5));
    else {
      const near = candidates.filter((c) => c.d <= NEAR_DROPOFF_MAX);
      candidates = near.length ? near : candidates.slice(0, 1);
    }
    return [pickup, pickWeighted(candidates, (c) => placeWOf(c.h), rand).h];
  };

  if (taste) taste.slots.forEach((kinds, i) => slot([...kinds, 'normal'], i === 0));
  else {
    slot(['normal'], true);
    const fragileFirst = rand() < FRAGILE_SLOT_CHANCE && !vehicle.heavyFirst;
    slot(fragileFirst ? ['fragile', 'heavy', 'normal'] : ['heavy', 'fragile', 'normal'], false);
    slot(rand() < 1 - (1 - PASSENGER_SLOT_CHANCE) / mods.passengerMul ? ['passenger', 'urgent', 'normal'] : ['urgent', 'passenger', 'normal'], false);
  }
  for (const o of offers) {
    remember(recentItems, o.item.id, RECENT_ITEMS);
    if (o.pickup.kind === 'shop') remember(recentShops, o.pickup.id, RECENT_SHOPS);
  }

  if (offers.length < 2) return offers;
  // "Long haul" only when one offer clearly stands out: never a label on a card as short as its neighbours.
  const byLen = [...offers].sort((a, b) => b.routeLength - a.routeLength);
  const longest = byLen[0];
  if (longest.routeLength < tuning.longMin || longest.routeLength < LONG_MARGIN * byLen[1].routeLength) return offers;
  return offers.map((o) =>
    o === longest ? { ...o, ...buildOffer(graph, from, o.item, o.pickup, o.dropoff, true, mods), id: o.id } : o,
  );
}

// On a map with two districts, some boards turn one plain slot into a cross-district order: pickup in the district the
// car is in, dropoff in the other, a longer route and a bit more pay. The card's note says where it goes. Call after
// the story / job slots are placed; only slots without a mission are touched. Career boards only.
export function withCrossDistrict(graph: RoadGraph, from: RoutePos, rand: () => number, mods: ShiftModifiers, offers: OrderOffer[]): OrderOffer[] {
  const forced = devItem();
  if (forced && offers.length > 0) {
    const shop = graph.openPlaces.find((p) => p.kind === 'shop' && p.shop === forced.shop) ?? offers[0].pickup;
    const home = offers.find((o) => o.dropoff.kind === 'home')?.dropoff ?? offers[0].dropoff;
    return [{ ...buildOffer(graph, from, forced, shop, home, false, mods), ...flavour(forced, rand, true) }, ...offers.slice(1)];
  }
  const areas = districts();
  if (areas.length < 2) return offers;
  const at = graph.sample(from.edge, from.t);
  const here = areas.find((a) => a.id === districtAt(at.x, at.z));
  if (!here || rand() >= CROSS_CHANCE + CROSS_STAY_STEP * Math.max(0, stay(here.id) - CROSS_STAY)) return offers;
  const there = areas.find((a) => a !== here)!;
  const note: L10n = { en: `${here.name.en} → ${there.name.en}`, tr: `${here.name.tr} → ${there.name.tr}` };
  const plain = offers.flatMap((o, i) => (!o.mission && o.package !== 'passenger' ? [i] : []));
  const inside = (p: Place, id: string) => districtAt(p.x, p.z) === id;
  // The first slot (in random order) whose item has a shop here and a long enough way over there.
  while (plain.length > 0) {
    const slot = plain.splice(Math.floor(rand() * plain.length), 1)[0];
    const old = offers[slot];
    const used = new Set(offers.filter((_, i) => i !== slot).flatMap((o) => [o.pickup.id, o.dropoff.id]));
    const pickups = graph.openPlaces
      .filter((p) => p.kind === 'shop' && p.shop === old.item.shop && inside(p, here.id) && !used.has(p.id))
      .map((p) => ({ p, lead: routeLeg(graph, from, p).length }))
      .sort((a, b) => a.lead - b.lead)
      .slice(0, CROSS_PICKUPS);
    const homes = graph.openPlaces.filter((p) => p.kind === 'home' && inside(p, there.id) && !used.has(p.id));
    const pairs = pickups.flatMap(({ p, lead }) =>
      homes.filter((h) => { const total = lead + graph.placeDist(p, h); return total >= CROSS_MIN && total <= CROSS_MAX; }).map((h) => ({ p, h })),
    );
    for (let i = 0; i < CROSS_TRIES && pairs.length > 0; i++) {
      const way = pickWeighted(pairs, (w) => placeWeight(w.p) * placeWeight(w.h), rand);
      pairs.splice(pairs.indexOf(way), 1);
      const { p, h } = way;
      const built = buildOffer(graph, from, old.item, p, h, false, mods);
      if (built.routeLength < CROSS_MIN || built.routeLength > CROSS_MAX) continue;
      const out = offers.slice();
      out[slot] = {
        ...built, customer: old.customer, customerPortrait: old.customerPortrait, note, crossing: true,
        baseFare: Math.round(built.baseFare * CROSS_PAY), tipStart: Math.round(built.tipStart * CROSS_PAY),
      };
      return out;
    }
  }
  return offers;
}

export function startOrder(offer: OrderOffer): ActiveOrder {
  const writer = offer.mission?.kind === 'regular' ? offer.mission.regular : undefined;
  return { offer, phase: 'toPickup', elapsed: 0, tip: offer.tipStart, packageHealth: 100, load: newLoad(offer.item, offer.id, undefined, writer), loadLoss: 0, passengerTip: 0 };
}

// What lateness leaves of the tip.
export function tipShare(order: ActiveOrder, mods: ShiftModifiers): number {
  const T = order.offer.expectedTime;
  const late = Math.max(0, order.elapsed - T) / T;
  return Math.max(TIP_FLOOR, 1 - TIP_DECAY * mods.tipDecayMul * late);
}

// A job called off on the way pays for the road already driven. left: m of route still to go.
export function calledOffFare(offer: OrderOffer, left: number): number {
  return Math.round(offer.baseFare * Math.min(1, Math.max(RIDE_SHARE_MIN, 1 - left / offer.routeLength)));
}

export function isLate(order: ActiveOrder): boolean {
  return order.elapsed > order.offer.expectedTime;
}

export function shouldCancel(order: ActiveOrder): boolean {
  return order.elapsed >= CANCEL_AT * order.offer.expectedTime;
}

// One frame with the package aboard: what the road did to the load, or to the passenger's patience (at 0 the shift ends the ride).
export function updatePackage(order: ActiveOrder, car: CarSample, dt: number, mods: ShiftModifiers): LoadBeat | null {
  const { load, offer } = order;
  if (load) {
    const care = mods.packageDamageMul * (offer.package === 'heavy' ? 1 : activeVehicle().fragileCare);
    return stepLoad(order, load, car, dt, care);
  }
  if (offer.package === 'passenger') feelRide(order, car, dt);
  return null;
}

// Stars are the worse of time and how it arrived. The fare is always paid; the tip is what the road left of it.
export function deliver(order: ActiveOrder): DeliveryResult {
  const T = order.offer.expectedTime;
  const e = order.elapsed;
  const kind = order.offer.package;
  const condition = order.packageHealth;
  const arrived = order.load && arrival(order.load);
  const timeStars = e <= T ? 5 : e <= STARS_4_UNTIL * T ? 4 : e <= STARS_3_UNTIL * T ? 3 : 2;
  const condStars = arrived ? ARRIVAL_STARS[arrived] : COND_STARS.find(([min]) => condition >= min)?.[1] ?? 1;
  let stars = Math.min(timeStars, condStars);
  if (kind === 'passenger') {
    if (order.passengerTip >= PASSENGER_STAR_UP) stars++;
    else if (order.passengerTip <= PASSENGER_STAR_DOWN) stars--;
    stars = Math.min(5, Math.max(1, stars));
  }
  return {
    offer: order.offer,
    stars,
    fare: order.offer.baseFare,
    tip: order.tip,
    ...(order.load ? { load: order.load, arrived } : {}),
    late: e > T,
    condition: Math.round(condition),
    lateBy: Math.max(0, e - T),
    customerPortrait: order.offer.customerPortrait,
  };
}
