import type {
  ActiveOrder, CarSample, DeliveryResult, EdgeId, ItemDef, L10n, NodeId, OrderOffer, PackageKind, PassengerId, Place,
  RoadGraph, ShiftModifiers, ShopTag,
} from './types';
import { CUSTOMER_NAMES, ITEM_NOTES, NOTES, portraitOf } from './customers';
import { exitDir } from '../world/roadGraph';
import { districtAt, districts } from '../world/districtMap';
import { activeVehicle, carries, fareMulFor } from './vehicles';
import { LIE_SLACK_S } from './yoldas/lies';
import { districtTuning } from './missions/tuning';

// Budget = the route YOLDAŞ will actually give (from the car's heading, never a U-turn at a junction, around fake
// streets) at ~7 m/s, plus time per junction and slack for the pickup stop and one dead end/reverse.
export const EXPECTED_SPEED = 7; // m/s
const EXPECTED_SLACK = 30; // s
const JUNCTION_TIME = 0.8; // s per junction passed
const UTURN_COST = 25; // m-equivalent of turning around mid-street
const MIN_TIME = 45; // s
const URGENT_TIME = 0.85;
const HEAVY_TIME = 1.2;
const PASSENGER_MIN_DIST = 450;
const NEAR_DROPOFF_MAX = 950; // m: short orders (slots B/C) stay under this when they can
const FALLBACK_DROPOFF_DIST = 90; // m: floor when nothing on the map reaches the full minimum from this pickup
const FALLBACK_PASSENGER_DIST = 120;
const NEAR_PICKUP = 200; // m along the given route: items with a shop this close are preferred
const NEAR_SHOPS = 0.5; // pickups come from the nearer half of the matching shops (at least one)
const FARE_BASE = 15;
const HEAVY_FARE = 1.4;
const PASSENGER_FARE = 1.3;
const TIP_SHARE = 0.65;
const TIP_BY_KIND: Record<PackageKind, number> = { normal: 1, fragile: 1.3, urgent: 1.4, heavy: 1.2, passenger: 1 };
const TIP_LONG = 1.3;
const CROSS_CHANCE = 0.3; // per board, on a map with two districts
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
const COND_STARS: [number, number][] = [[85, 5], [60, 4], [35, 3], [10, 2]]; // condition ≥ → stars, else 1
const COND_TIP_MIN = 0.3; // tip share at condition 0
const FARE_TRUST_SHARE = 0.15; // × (multiplier − 1) of the fare paid on top: ×4 → +45 %
const TIP_TRUST_SHARE = 0.5; // × (multiplier − 1) added to the tip: ×4 → tip ×2.5 (a full ×4 tip made ~₺2000 shifts)
const PASSENGER_STAR_UP = 8; // ₺ tipBonus from passenger reactions: +1 star
const PASSENGER_STAR_DOWN = -5; // −1 star
const FRAGILE_MIN_IMPACT = 3; // m/s
const FRAGILE_HIT_FREE = 2;
const FRAGILE_HIT_MUL = 6;
const FRAGILE_DRIFT_BETA = (20 * Math.PI) / 180;
const FRAGILE_DRIFT_PER_S = 8;
const HEAVY_MIN_IMPACT = 6;
const HEAVY_HIT_FREE = 5;
const HEAVY_HIT_MUL = 4;
const HEAVY_FLOOR = 1; // a heavy box is never ruined
const PASSENGER_MIN_IMPACT = 4;
const PASSENGER_HIT_FREE = 3;
const PASSENGER_HIT_MUL = 5;
// Board variety
const FRAGILE_SLOT_CHANCE = 0.6; // slot B: fragile, else heavy
const PASSENGER_SLOT_CHANCE = 0.5; // slot C: passenger, else urgent
const RECENT_ITEMS = 6; // items skipped on the next board (two boards' worth)
const RECENT_SHOPS = 4; // pickup places skipped on the next boards
const RECENT_FLAVOUR = 10; // customer names / generic notes not reused this soon
const NOTE_CHANCE = 0.7;
const ITEM_NOTE_CHANCE = 0.65; // share of notes taken from the item's own list when it has one

// Every item has art under ui/orders/<id>.png; the emoji stays for toasts (they take an emoji or a ui/icons file).
const ART_EMOJI: Record<string, string> = {};
type Extra = Pick<ItemDef, 'fragility' | 'alarm'>;
const item = (id: string, pkg: PackageKind, shop: ShopTag, emoji: string, en: string, tr: string, extra?: Extra): ItemDef => {
  ART_EMOJI[id] = emoji;
  return { id, name: { en, tr }, icon: `ui/orders/${id}.png`, package: pkg, shop, ...extra };
};
const alarm = (en: string, tr: string): Extra['alarm'] => ({ en, tr });
const passenger = (id: PassengerId, emoji: string, en: string, tr: string): ItemDef => {
  ART_EMOJI[`p_${id}`] = emoji;
  return { id: `p_${id}`, name: { en, tr }, icon: `ui/passengers/${id}_neutral.png`, package: 'passenger', shop: null, passenger: id };
};

// Heavy items reuse `alarm` as their "it shifted" toast.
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
  item('cake', 'fragile', 'bakery', '🎂', 'Birthday cake', 'Doğum günü pastası', { alarm: alarm('The cake!', 'Pasta!') }),
  item('wedding_cake', 'fragile', 'bakery', '💒', 'Wedding cake (4 tiers)', 'Düğün pastası (4 kat)', {
    fragility: 1.6, alarm: alarm('The wedding cake!', 'Düğün pastası!'),
  }),
  item('baklava', 'fragile', 'bakery', '🍯', 'Baklava tray', 'Tepsi baklava', { fragility: 0.8, alarm: alarm('The baklava!', 'Baklava!') }),
  item('eggs', 'fragile', 'grocer', '🥚', 'Eggs (30 pack)', "Yumurta (30'lu)", { fragility: 1.3, alarm: alarm('The eggs!', 'Yumurtalar!') }),
  item('tea_glasses', 'fragile', 'grocer', '🍵', 'Tea glass set', 'Çay bardağı takımı', {
    fragility: 1.2, alarm: alarm('The tea glasses!', 'Çay bardakları!'),
  }),
  item('fish', 'fragile', 'petshop', '🐠', 'Goldfish in a bag', 'Poşette japon balığı', { fragility: 1.4, alarm: alarm('The fish!', 'Balık!') }),
  item('cat', 'fragile', 'petshop', '🐈', 'Angry cat (carrier)', 'Sinirli kedi (kafeste)', { fragility: 1.0, alarm: alarm('The cat!', 'Kedi!') }),
  item('phone', 'fragile', 'electronics', '📲', 'New phone', 'Yeni telefon', { fragility: 1.1, alarm: alarm('The phone!', 'Telefon!') }),
  item('tv', 'fragile', 'electronics', '📺', 'Flat-screen TV', 'Düz ekran TV', { fragility: 1.2, alarm: alarm('The TV!', 'Televizyon!') }),
  item('vase_flowers', 'fragile', 'florist', '🏺', 'Flowers in a crystal vase', 'Kristal vazoda çiçek', {
    fragility: 1.2, alarm: alarm('The vase!', 'Vazo!'),
  }),
  // urgent
  item('icecream', 'urgent', 'icecream', '🍦', 'Ice cream', 'Dondurma'),
  item('maras', 'urgent', 'icecream', '🍨', 'Maraş ice cream cone', 'Maraş dondurması'),
  item('medicine', 'urgent', 'pharmacy', '💊', 'Medicine', 'İlaç'),
  item('formula', 'urgent', 'pharmacy', '🍼', 'Baby formula', 'Bebek maması'),
  item('documents', 'urgent', 'stationery', '📜', 'Signed documents', 'İmzalı evrak'),
  item('iskender', 'urgent', 'kebab', '🍖', 'Hot İskender', 'Sıcak İskender'),
  item('kunefe', 'urgent', 'kebab', '🧀', 'Hot künefe', 'Sıcak künefe'),
  // heavy
  item('watermelon', 'heavy', 'grocer', '🍉', 'Giant watermelon', 'Dev karpuz', { alarm: alarm('The watermelon is rolling around!', 'Karpuz yuvarlanıyor!') }),
  item('water_jug', 'heavy', 'grocer', '💧', '19 L water jug', '19 litre damacana', { alarm: alarm('The water jug is sloshing!', 'Damacana çalkalanıyor!') }),
  item('rice', 'heavy', 'grocer', '🌾', '25 kg rice sack', '25 kg pirinç çuvalı', { alarm: alarm('The rice sack slid!', 'Pirinç çuvalı kaydı!') }),
  item('washing_machine', 'heavy', 'electronics', '🧺', 'Washing machine', 'Çamaşır makinesi', {
    alarm: alarm('The washing machine shifted!', 'Çamaşır makinesi kaydı!'),
  }),
  item('cat_litter', 'heavy', 'petshop', '🪣', '20 kg cat litter', '20 kg kedi kumu', { alarm: alarm('Cat litter everywhere!', 'Her yer kedi kumu!') }),
  item('printer', 'heavy', 'stationery', '🖨️', 'Office printer', 'Ofis yazıcısı', {
    alarm: alarm('The printer is printing by itself!', 'Yazıcı kendi kendine çıktı alıyor!'),
  }),
  item('ficus', 'heavy', 'florist', '🪴', 'Potted ficus', 'Saksıda ficus', { alarm: alarm('The ficus lost some leaves!', 'Ficus yaprak döktü!') }),
  // passengers (picked up at a home)
  passenger('teyze', '👵', 'Auntie (ride)', 'Teyze (yolcu)'),
  passenger('abi', '😎', 'Party abi (ride)', 'Abi (yolcu)'),
  passenger('plaza', '💼', 'Plaza guy (ride)', 'Plazacı (yolcu)'),
  passenger('tourist', '📸', 'Tourist (ride)', 'Turist (yolcu)'),
  passenger('grandpa', '👴', 'Grandpa (ride)', 'Dede (yolcu)'),
  passenger('bride', '👰', 'Bride (ride)', 'Gelin (yolcu)'),
  passenger('student', '🎧', 'Student (ride)', 'Öğrenci (yolcu)'),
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
};

export const itemEmoji = (i: ItemDef): string => (i.icon.includes('/') ? ART_EMOJI[i.id] ?? '📦' : i.icon);

let nextOfferId = 1;
// Module-level so variety carries across boards and shifts.
const recentItems: string[] = [];
const recentShops: number[] = [];
const recentNames: L10n[] = [];
const recentNotes: L10n[] = [];

// Daily Route: a run must not depend on the boards of earlier runs.
export function resetOrderMemory() {
  recentItems.length = recentShops.length = recentNames.length = recentNotes.length = 0;
}

function pick<T>(list: T[], rand: () => number): T {
  return list[Math.floor(rand() * list.length)];
}

function remember<T>(ring: T[], v: T, max: number) {
  ring.push(v);
  if (ring.length > max) ring.shift();
}

function pickFresh(list: L10n[], recent: L10n[], rand: () => number): L10n {
  const fresh = list.filter((v) => !recent.includes(v));
  const v = pick(fresh.length > 0 ? fresh : list, rand);
  remember(recent, v, RECENT_FLAVOUR);
  return v;
}

function flavour(item: ItemDef, rand: () => number): Pick<OrderOffer, 'customer' | 'note' | 'customerPortrait'> {
  const own = ITEM_NOTES[item.id];
  if (item.passenger) return { customer: PASSENGER_NAMES[item.passenger], note: own ? pick(own, rand) : undefined };
  const customer = pickFresh(CUSTOMER_NAMES, recentNames, rand);
  const customerPortrait = portraitOf(customer);
  if (rand() >= NOTE_CHANCE) return { customer, customerPortrait };
  return { customer, customerPortrait, note: own && rand() < ITEM_NOTE_CHANCE ? pick(own, rand) : pickFresh(NOTES, recentNotes, rand) };
}

// A point on the road moving toward node `toward`.
export interface RoutePos {
  edge: EdgeId;
  t: number;
  toward: NodeId;
}

export interface Leg {
  length: number; // m, U-turns included as UTURN_COST
  junctions: number;
  end: RoutePos; // at the place, moving the way the car arrives
}

function exitCost(graph: RoadGraph, n: NodeId, x: EdgeId, place: Place): number {
  const e = graph.edges[x];
  if (e.fake) return Infinity;
  if (place.edge === x) return (n === e.a ? place.t : 1 - place.t) * e.length;
  return e.length + graph.distToPlace(graph.other(x, n), place);
}

// The honest route as the navigator would give it: best exit at every junction, never back the way it came.
// `path` (optional) collects the edges taken after the start edge, in order.
export function routeLeg(graph: RoadGraph, from: RoutePos, place: Place, path?: EdgeId[]): Leg {
  const e0 = graph.edges[from.edge];
  const forward = from.toward === e0.b;
  if (from.edge === place.edge) {
    const ahead = forward ? place.t >= from.t : place.t <= from.t;
    const d = Math.abs(place.t - from.t) * e0.length;
    if (ahead) return { length: d, junctions: 0, end: { edge: from.edge, t: place.t, toward: from.toward } };
    return { length: d + UTURN_COST, junctions: 0, end: { edge: from.edge, t: place.t, toward: graph.other(from.edge, from.toward) } };
  }
  let length = (forward ? 1 - from.t : from.t) * e0.length;
  let n = from.toward;
  let ein = from.edge;
  for (let junctions = 1; junctions < 40; junctions++) {
    const exits = graph.nodes[n].edges.filter((x) => x !== ein);
    let best = -1;
    let bestCost = Infinity;
    for (const x of exits) {
      const c = exitCost(graph, n, x, place);
      if (c < bestCost) [best, bestCost] = [x, c];
    }
    if (best < 0) {
      // Dead end: the only way on is back.
      best = ein;
      length += UTURN_COST;
    }
    const be = graph.edges[best];
    const next = graph.other(best, n);
    path?.push(best);
    if (best === place.edge) {
      length += (n === be.a ? place.t : 1 - place.t) * be.length;
      return { length, junctions, end: { edge: best, t: place.t, toward: next } };
    }
    length += be.length;
    ein = best;
    n = next;
  }
  // Should not happen on a connected map: fall back to the plain shortest path.
  return { length: length + graph.distToPlace(n, place), junctions: 40, end: { edge: place.edge, t: place.t, toward: graph.edges[place.edge].b } };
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

// pay: × fare and tip in place of the vehicle's fare bonus (mission orders); time: × the time budget.
interface OfferScale { pay: number; time: number }

export function buildOffer(
  graph: RoadGraph, from: RoutePos, item: ItemDef, pickup: Place, dropoff: Place, long: boolean, mods: ShiftModifiers,
  scale?: OfferScale,
): OrderOffer {
  const kind = item.package;
  const toPickup = routeLeg(graph, from, pickup);
  const toDropoff = routeLeg(graph, toPickup.end, dropoff);
  const routeLength = toPickup.length + toDropoff.length;
  const timeMul = kind === 'urgent' ? URGENT_TIME : kind === 'heavy' ? HEAVY_TIME : 1;
  const raw = (legSeconds(toPickup) + legSeconds(toDropoff) + EXPECTED_SLACK + LIE_SLACK_S) * timeMul * mods.timeBudgetMul * rookieTimeScale;
  const expectedTime = Math.max(MIN_TIME, raw * (scale?.time ?? 1));
  const fare = Math.round(FARE_BASE + distanceFare(routeLength));
  const v = activeVehicle();
  const fareMul = (kind === 'heavy' ? HEAVY_FARE : kind === 'passenger' ? PASSENGER_FARE : 1) * (scale ? scale.pay : fareMulFor(v, item));
  return {
    id: nextOfferId++,
    item,
    pickup,
    dropoff,
    package: kind,
    long,
    routeLength,
    expectedTime,
    baseFare: Math.round(fare * fareMul),
    // The tip is a share of the distance fare, so heavy/passenger fare bonuses don't compound into it.
    tipMax: Math.round(TIP_SHARE * fare * (long ? TIP_LONG : 1) * TIP_BY_KIND[kind] * v.tipMul * (scale?.pay ?? 1)),
  };
}

// An order for a given item / pickup / dropoff, for the mission stubs (regulars, specials, vehicle jobs).
// payMul replaces the vehicle's fare bonus and also scales the tip; the caller adds flavour and the `mission` tag.
export function buildMissionOffer(
  graph: RoadGraph, from: RoutePos, item: ItemDef, pickup: Place, dropoff: Place, mods: ShiftModifiers, payMul = 1, timeMul = 1,
): OrderOffer {
  return buildOffer(graph, from, item, pickup, dropoff, false, mods, { pay: payMul, time: timeMul });
}

// Three slots: A normal food (far dropoff), B fragile or heavy, C urgent or passenger. A slot first tries items not
// offered on the last two boards, its other kind next, then normal; a slot with nothing on the map stays empty.
// No shop or home appears twice on a board, recent pickup shops are avoided, and pickups come from the shops nearest
// along the given route. "Long haul" goes to whichever offer has the longest full route afterwards.
export function makeOffers(graph: RoadGraph, from: RoutePos, rand: () => number, mods: ShiftModifiers): OrderOffer[] {
  const homes = graph.openPlaces.filter((p) => p.kind === 'home');
  if (homes.length === 0) return [];
  const tuning = districtTuning();
  const vehicle = activeVehicle();
  const onBoard = new Set<string>();
  const usedPlaces = new Set<number>();
  const offers: OrderOffer[] = [];
  const free = (p: Place) => !usedPlaces.has(p.id);

  const shopsFor = (i: ItemDef) => graph.openPlaces.filter((p) => p.kind === 'shop' && p.shop === i.shop && free(p));
  const usable = (i: ItemDef) =>
    carries(vehicle, i) && !onBoard.has(i.id) && (i.package === 'passenger' ? homes.filter(free).length > 1 : shopsFor(i).length > 0);

  // Items whose shop (or, for rides, some home) is close along the given route come first: short orders, more of them.
  const legTo = new Map<number, number>();
  const legLen = (p: Place) => legTo.get(p.id) ?? legTo.set(p.id, routeLeg(graph, from, p).length).get(p.id)!;
  const near = (i: ItemDef) => (i.package === 'passenger' ? homes.filter(free) : shopsFor(i)).some((p) => legLen(p) <= NEAR_PICKUP);
  const choose = (kinds: PackageKind[]): ItemDef | null => {
    for (const [fresh, close] of [[true, true], [false, true], [true, false], [false, false]]) {
      for (const k of kinds) {
        const pool = ITEMS.filter(
          (i) => i.package === k && usable(i) && (!fresh || !recentItems.includes(i.id)) && (!close || near(i)),
        );
        if (pool.length > 0) return pick(pool, rand);
      }
    }
    return null;
  };

  const pickPickup = (list: Place[]): Place => {
    const fresh = list.filter((p) => !recentShops.includes(p.id));
    const byDist = (fresh.length ? fresh : list)
      .map((p) => ({ p, d: legLen(p) }))
      .sort((a, b) => a.d - b.d);
    return pick(byDist.slice(0, Math.max(1, Math.ceil(byDist.length * NEAR_SHOPS))), rand).p;
  };

  const slot = (kinds: PackageKind[], far: boolean) => {
    const item = choose(kinds);
    if (!item) return;
    onBoard.add(item.id);
    const ride = item.package === 'passenger';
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
      if (candidates.length === 0) return;
    } else if (far) candidates = candidates.slice(Math.floor(candidates.length / 4), Math.ceil((candidates.length * 3) / 5));
    else {
      const near = candidates.filter((c) => c.d <= NEAR_DROPOFF_MAX);
      candidates = near.length ? near : candidates.slice(0, 1);
    }
    const dropoff = pick(candidates, rand).h;
    usedPlaces.add(pickup.id);
    usedPlaces.add(dropoff.id);
    offers.push({ ...buildOffer(graph, from, item, pickup, dropoff, false, mods), ...flavour(item, rand) });
  };

  slot(['normal'], true);
  const fragileFirst = rand() < FRAGILE_SLOT_CHANCE && !vehicle.heavyFirst; // rand drawn either way (daily determinism)
  slot(fragileFirst ? ['fragile', 'heavy', 'normal'] : ['heavy', 'fragile', 'normal'], false);
  slot(rand() < PASSENGER_SLOT_CHANCE ? ['passenger', 'urgent', 'normal'] : ['urgent', 'passenger', 'normal'], false);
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
// the story / job slots are placed; only slots without a mission are touched.
export function withCrossDistrict(graph: RoadGraph, from: RoutePos, rand: () => number, mods: ShiftModifiers, offers: OrderOffer[]): OrderOffer[] {
  const areas = districts();
  if (areas.length < 2) return offers;
  const at = graph.sample(from.edge, from.t);
  const here = areas.find((a) => a.id === districtAt(at.x, at.z));
  if (!here || rand() >= CROSS_CHANCE) return offers;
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
      const { p, h } = pairs.splice(Math.floor(rand() * pairs.length), 1)[0];
      const built = buildOffer(graph, from, old.item, p, h, false, mods);
      if (built.routeLength < CROSS_MIN || built.routeLength > CROSS_MAX) continue;
      const out = offers.slice();
      out[slot] = {
        ...built, customer: old.customer, customerPortrait: old.customerPortrait, note,
        baseFare: Math.round(built.baseFare * CROSS_PAY), tipMax: Math.round(built.tipMax * CROSS_PAY),
      };
      return out;
    }
  }
  return offers;
}

// The tip's factor at a trust multiplier.
export const tipTrustMul = (multiplier: number): number => 1 + (multiplier - 1) * TIP_TRUST_SHARE;

// The fare's share of the trust multiplier.
export const trustBonusFor = (baseFare: number, multiplier: number): number =>
  Math.round(baseFare * (multiplier - 1) * FARE_TRUST_SHARE);

// What an offer pays at this multiplier on time and undamaged: the board's preview of deliver().
export function payoutAt(offer: OrderOffer, multiplier: number, mods: ShiftModifiers): { fare: number; tip: number } {
  return { fare: offer.baseFare + trustBonusFor(offer.baseFare, multiplier), tip: Math.round(offer.tipMax * tipTrustMul(multiplier) * mods.tipMul) };
}

export function startOrder(offer: OrderOffer): ActiveOrder {
  return { offer, phase: 'toPickup', elapsed: 0, tipNow: offer.tipMax, packageHealth: 100, tipBonus: 0 };
}

export function tipAt(order: ActiveOrder, mods: ShiftModifiers): number {
  const T = order.offer.expectedTime;
  const late = Math.max(0, order.elapsed - T) / T;
  return order.offer.tipMax * Math.max(TIP_FLOOR, 1 - TIP_DECAY * mods.tipDecayMul * late);
}

export function isLate(order: ActiveOrder): boolean {
  return order.elapsed > order.offer.expectedTime;
}

export function shouldCancel(order: ActiveOrder): boolean {
  return order.elapsed >= CANCEL_AT * order.offer.expectedTime;
}

// Condition while the package is aboard: fragile health, heavy box condition, passenger comfort.
// Returns true only on the frame a fragile package becomes ruined (comfort 0 is handled by the shift).
export function updatePackage(order: ActiveOrder, car: CarSample, dt: number, mods: ShiftModifiers): boolean {
  if (order.packageHealth <= 0) return false;
  const impact = car.impact;
  switch (order.offer.package) {
    case 'fragile': {
      const f = order.offer.item.fragility ?? 1;
      let loss = 0;
      if (impact >= FRAGILE_MIN_IMPACT) loss += (impact - FRAGILE_HIT_FREE) * FRAGILE_HIT_MUL * f * mods.packageDamageMul;
      if (car.drifting && Math.abs(car.beta) > FRAGILE_DRIFT_BETA) loss += FRAGILE_DRIFT_PER_S * f * dt * mods.packageDamageMul * mods.packageDriftMul;
      order.packageHealth = Math.max(0, order.packageHealth - loss * activeVehicle().fragileCare);
      return order.packageHealth <= 0;
    }
    case 'heavy':
      if (impact >= HEAVY_MIN_IMPACT) {
        order.packageHealth = Math.max(HEAVY_FLOOR, order.packageHealth - (impact - HEAVY_HIT_FREE) * HEAVY_HIT_MUL);
      }
      return false;
    case 'passenger':
      if (impact >= PASSENGER_MIN_IMPACT) {
        order.packageHealth = Math.max(0, order.packageHealth - (impact - PASSENGER_HIT_FREE) * PASSENGER_HIT_MUL);
      }
      return false;
    default:
      return false;
  }
}

// Stars are the worse of time and condition; the tip follows the same two, so a late, battered package can never
// earn a big tip, and the compliance multiplier pays part of itself on the fare so a late order still rewards trust.
export function deliver(order: ActiveOrder, multiplier: number, mods: ShiftModifiers): DeliveryResult {
  const T = order.offer.expectedTime;
  const e = order.elapsed;
  const kind = order.offer.package;
  const condition = kind === 'fragile' || kind === 'heavy' || kind === 'passenger' ? order.packageHealth : 100;
  const ruined = kind === 'fragile' && condition <= 0;
  const timeStars = e <= T ? 5 : e <= STARS_4_UNTIL * T ? 4 : e <= STARS_3_UNTIL * T ? 3 : 2;
  const condStars = COND_STARS.find(([min]) => condition >= min)?.[1] ?? (kind === 'heavy' ? 2 : 1);
  let stars = ruined ? 1 : Math.min(timeStars, condStars);
  if (!ruined && kind === 'passenger') {
    if (order.tipBonus >= PASSENGER_STAR_UP) stars++;
    else if (order.tipBonus <= PASSENGER_STAR_DOWN) stars--;
    stars = Math.min(5, Math.max(1, stars));
  }
  const condShare = COND_TIP_MIN + (1 - COND_TIP_MIN) * (condition / 100);
  const trustBonus = ruined ? 0 : trustBonusFor(order.offer.baseFare, multiplier);
  return {
    offer: order.offer,
    stars,
    fare: ruined ? 0 : order.offer.baseFare + trustBonus,
    tip: ruined ? 0 : Math.max(0, Math.round(order.tipNow * condShare * tipTrustMul(multiplier) * mods.tipMul + order.tipBonus)),
    ruined,
    late: e > T,
    condition: Math.round(condition),
    trustBonus,
    lateBy: Math.max(0, e - T),
    customerPortrait: order.offer.customerPortrait,
  };
}
