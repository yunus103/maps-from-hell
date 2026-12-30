import type {
  ActiveOrder, CarSample, CustomerPortrait, DeliveryResult, DoorWait, L10n, LineId, OrderOffer, OrderTwist, Place, RoadGraph, ShiftEvent,
  ShiftModifiers, Speaker, TargetKind, Voice,
} from '../types';
import { ftueScene, loadMoments, sceneAgo, momentAtArrival, momentAtPickup, momentsElapse, resetMomentsShift, saveMoments, sceneShown } from './moments';
import type { CutsceneDef, CutsceneRequest, DoorMoment, LockedCard, RegularId, SpecialId } from './contract';
import { boardMemory, distanceFare, makeOffers, routeLeg, streetsOf, withCrossDistrict, type BoardTaste, type RoutePos } from '../orders';
import { noteJob } from '../jobHistory';
import { firstPickupLimit } from '../firstShift';
import { TWIST_LINES, customerLine, customerSpeakerOf, type TwistLineKey } from '../customers';
import { career, careerShifts } from '../progression';
import { anchorOfPlace } from '../../world/tiles/anchors';
import * as stories from './stories';
import { readText } from '../../storage';
import { jobLines, jobMods, jobRule, jobWaypoints, lockedCard, vehicleJobOffer, type Waypoint } from './vehicleJobs';
import { bigJob, bigJobOffer } from './bigJobs';

// Twists: about one per (10-minute) shift.
const TWIST_CHANCE = 0.3;
const TWIST_MAX = 1;
const TWIST_FORCE_AFTER = 3; // orders started without a twist before one is forced
const NEIGHBOUR_MAX = 150; // m (straight line) from the customer's door to a neighbour's
const NEIGHBOUR_SLACK = 10; // s added to the budget for walking it next door
const EKMEK_MAX_EXTRA = 300; // m: the bread stop may lengthen the pickup → door route by this much
const EKMEK_SPEED = 7; // m/s, same as orders.ts EXPECTED_SPEED: the stop's extra time
const EKMEK_SLACK = 8; // s for the stop itself
const BASKET_WAIT = 3; // s standing still under the balcony
const STILL_SPEED = 0.5; // m/s
const HONK_RADIUS = 15; // m from the door: a honk the customer hears
const COME_DOWN = 2; // s from the first honk until the customer is at the car
const DOOR_PATIENCE = 6; // s at the door after which the customer has come down or reached the basket whatever the player does
const HONK_MAX = 3; // honks at the door before a neighbour shouts
const SHOUT_RATING = 0.1;
const SCENE_JUST = 40; // s of driving
// Vehicle-job rules
const VIA_RADIUS = 30; // m: passing this close to a signature spot counts
const DEADLINE_AT = 1; // × expected time: a deadline job is cancelled here
const QUICK_AT = 0.7; // × expected time: timeAttack bonus when delivered before this
const QUICK_BONUS = 0.5; // × tipStart
const QUIET_COST = 0.15; // × tipStart per honk / hard hit while carrying
const QUIET_MIN = 3; // ₺
const QUIET_HIT = 5; // m/s impact
const QUIET_HIT_GAP = 1.5; // s between two charged hits
const SHOW_RADIUS = 60; // m from the dropoff: banked drift here pays
const SHOW_PER_1000 = 6; // ₺ per 1000 banked drift points (show), capped at tipStart per order
const OLD_DAYS_PER_1000 = 3; // eski_gunler: the grandpa pays for drift anywhere on the ride
const COMFORT_MUL = 2; // dogum: passenger comfort loss
// Dev: localStorage.setItem('mfh.dev.twist', 'korna') puts that twist on every plain order where it is feasible.
const devTwist = (): OrderTwist | null => (import.meta.env.DEV ? (readText('mfh.dev.twist') as OrderTwist | null) : null);

const BREAD_SHOPS = new Set(['bakery', 'grocer']);
const KAPICI_LABEL: L10n = { en: 'Doorman Recep', tr: 'Kapıcı Recep Efendi' };
const NEIGHBOUR_LABEL: L10n = { en: 'Sevim Hanım (next door)', tr: 'Sevim Hanım (yan daire)' };
const SHOUT_LABEL: L10n = { en: 'Neighbour', tr: 'Komşu' };
const ARCHETYPE: Record<Exclude<CustomerPortrait, 'kid'>, string> = { aunt: 'teyze', uncle: 'amca', woman: 'kadin', office: 'business' };

// What a board needs from the shift.
export interface ShiftInfo {
  deliveries: number; // this shift
  clock01: number;
  daily: boolean; // Daily Route: no missions, no cutscenes
  taste?: BoardTaste; // ...and the day's own mix of orders
}

// What the stubs (stories.ts, vehicleJobs.ts) get to decide a board slot.
export interface BoardCtx extends ShiftInfo {
  graph: RoadGraph;
  from: RoutePos;
  rand: () => number;
  mods: ShiftModifiers;
  shiftIndex: number; // finished career shifts before this one
  rank: number; // progression rank index
  orders: number; // started this shift, before this board
  regularsDone: readonly RegularId[]; // delivered or cancelled this shift
  lastRegular: RegularId | null; // the order that just ended was theirs
  specialsDone: readonly SpecialId[]; // delivered or cancelled this shift
  offers: readonly OrderOffer[]; // the procedural board so far
  sceneJust: boolean; // the last stop was a cutscene: no job on this board that starts with another one
}

// The shift's side of the twists that play out on the road.
export interface DirectorHost {
  voice: Voice;
  current(): ActiveOrder | null;
  daily(): boolean;
  clock01(): number;
  here(): RoutePos; // where the car is
  customerSpeaker(offer: OrderOffer): Speaker;
  setTarget(place: Place, kind: TargetKind): void;
  inZone(car: CarSample, place: Place): boolean;
  emit(e: ShiftEvent): void;
  lowerRating(points: number): void;
  adjustTip(delta: number): void; // ₺ on the active order's tip, shown as a float
}

// The current order's twist details and one-shot flags.
interface Plan {
  offerId: number;
  twist?: OrderTwist;
  neighbour?: Place; // kapici without a kapıcı: the next-door home
  stop?: Place; // ekmek: the bakery / grocer, until visited
  stopExtra: number; // m the stop adds
  waited: number; // s at the door with a horn or basket twist
  basket: number; // s of those stood still under the balcony
  basketShown: boolean;
  honks: number;
  comeDown: number; // s until the customer is down; < 0 = not called yet
  shouted: boolean;
  arrivalAsked: boolean;
  arrivalScene: boolean; // storyArrival played a cutscene: no generic door moment
  waypoints: Waypoint[]; // vehicle job: extra doors / signature spots still ahead of the final door
  health: number; // packageHealth last frame (dogum doubles the loss)
  hitGap: number; // s until a quiet job charges another hit
  showPaid: number; // ₺ of drift bonus paid on this order
}

const newPlan = (offerId: number): Plan => ({
  offerId, stopExtra: 0, waited: 0, basket: 0, basketShown: false, honks: 0, comeDown: -1, shouted: false, arrivalAsked: false,
  arrivalScene: false, waypoints: [], health: 100, hitGap: 0, showPaid: 0,
});

const doorAnchorOf = (p: Place) => {
  const a = anchorOfPlace(p.id);
  return a?.type === 'door' ? a : undefined;
};

export function createMissionDirector(graph: RoadGraph, rand: () => number, host: DirectorHost) {
  let twists = 0;
  let ordersStarted = 0;
  let lastTwist: OrderTwist | undefined;
  let regularsDone: RegularId[] = [];
  let lastRegular: RegularId | null = null;
  let specialsDone: SpecialId[] = [];
  let bigShown = false; // this shift's big job was on a board
  let plan = newPlan(-1);

  const pickOne = <T>(list: T[]): T => list[Math.floor(rand() * list.length)];
  const line = (k: TwistLineKey) => pickOne(TWIST_LINES[k]);
  const planOf = (order: ActiveOrder): Plan | null => (plan.offerId === order.offer.id ? plan : null);

  function resetShift() {
    twists = ordersStarted = 0;
    lastTwist = undefined;
    specialsDone = [];
    bigShown = false;
    regularsDone = [];
    lastRegular = null;
    resetMomentsShift();
    plan = newPlan(-1);
  }

  // For an unfinished shift on disk (runSave.ts).
  const save = () => ({ twists, ordersStarted, lastTwist, regularsDone, lastRegular, specialsDone, bigShown, plan, moments: saveMoments() });
  function load(s: ReturnType<typeof save>) {
    ({ twists, ordersStarted, lastTwist, regularsDone, lastRegular, specialsDone, bigShown } = s);
    plan = { ...newPlan(-1), ...s.plan };
    loadMoments(s.moments);
  }

  function board(g: RoadGraph, from: RoutePos, rnd: () => number, mods: ShiftModifiers, info: ShiftInfo): { offers: OrderOffer[]; locked: LockedCard | null } {
    const maxPickup = firstPickupLimit(careerShifts(), ordersStarted, info.daily);
    const offers = makeOffers(g, from, rnd, mods, maxPickup, !info.daily, info.taste);
    if (info.daily) return { offers, locked: null };
    // The week's story first (GDD §2.0.3); then, by chance, someone else's.
    const ctx: BoardCtx = {
      ...info, graph: g, from, rand: rnd, mods, shiftIndex: careerShifts(), rank: career().rank.index,
      orders: ordersStarted, regularsDone, lastRegular, specialsDone, offers, sceneJust: sceneAgo() < SCENE_JUST,
    };
    const fixed = stories.fixedOffer(ctx);
    if (fixed) return { offers: [fixed], locked: null };
    const put = (i: number, o: OrderOffer) => {
      if (maxPickup !== null && routeLeg(g, from, o.pickup).length > maxPickup) return;
      if (i < offers.length) offers[i] = o;
      else offers.push(o);
    };
    // A story takes the first slot (the plain far order), a regular next to a pending special, a vehicle job the last,
    // the shift's big job one that is left.
    const visit = stories.weekOffer(ctx);
    const special = visit ? null : stories.specialOffer(ctx);
    const story = visit ?? special;
    if (story) put(0, story);
    const other = visit ? null : stories.otherRegularOffer(ctx);
    if (other) put(special ? 1 : 0, other);
    const job = vehicleJobOffer(ctx);
    if (job) put(Math.max(1, offers.length - 1), job);
    const big = bigJobOffer(ctx, bigShown, !!visit);
    if (big) {
      bigShown = true;
      const free = [1, 2, 0].find((i) => offers[i] && !offers[i].mission);
      put(free ?? offers.length - 1, big);
    }
    return { offers: maxPickup === null ? withCrossDistrict(g, from, rnd, mods, offers) : offers, locked: lockedCard(ctx) };
  }

  // The twist this offer can have, given the map's anchors and places.
  function feasible(offer: OrderOffer, t: OrderTwist): boolean {
    const door = doorAnchorOf(offer.dropoff);
    switch (t) {
      case 'chain':
        return offer.package !== 'urgent';
      case 'kapici':
        return !!door && (!!door.kapici || !!neighbourOf(offer));
      case 'sepet':
        return !!door?.balcony;
      case 'ekmek':
        return !!breadStop(offer);
      default:
        return true;
    }
  }

  function neighbourOf(offer: OrderOffer): Place | undefined {
    const d = offer.dropoff;
    let best: Place | undefined;
    let bestD = NEIGHBOUR_MAX;
    for (const p of graph.openPlaces) {
      if (p.kind !== 'home' || p === d || p === offer.pickup) continue;
      const dist = Math.hypot(p.x - d.x, p.z - d.z);
      if (dist <= bestD) [best, bestD] = [p, dist];
    }
    return best;
  }

  function breadStop(offer: OrderOffer): { place: Place; extra: number } | null {
    const direct = graph.placeDist(offer.pickup, offer.dropoff);
    let best: { place: Place; extra: number } | null = null;
    for (const p of graph.openPlaces) {
      if (p.kind !== 'shop' || !p.shop || !BREAD_SHOPS.has(p.shop) || p === offer.pickup) continue;
      const extra = graph.placeDist(offer.pickup, p) + graph.placeDist(p, offer.dropoff) - direct;
      if (extra <= EKMEK_MAX_EXTRA && (!best || extra < best.extra)) best = { place: p, extra };
    }
    return best;
  }

  function fillPlan(offer: OrderOffer, t: OrderTwist) {
    plan.twist = t;
    if (t === 'kapici' && !doorAnchorOf(offer.dropoff)?.kapici) plan.neighbour = neighbourOf(offer);
    if (t === 'ekmek') {
      const s = breadStop(offer);
      plan.stop = s?.place;
      plan.stopExtra = s?.extra ?? 0;
    }
  }

  // Rolled when an order starts. Story / job orders get only the twist their stub put on the offer.
  function rollTwist(offer: OrderOffer, rnd: () => number): OrderTwist | undefined {
    taken(offer);
    ordersStarted++;
    plan = newPlan(offer.id);
    plan.waypoints = jobWaypoints(offer);
    if (offer.mission) {
      if (offer.twist && feasible(offer, offer.twist)) {
        twists++;
        lastTwist = offer.twist;
        fillPlan(offer, offer.twist);
        return offer.twist;
      }
      return undefined;
    }
    const dev = devTwist();
    if (dev && feasible(offer, dev)) {
      twists++;
      lastTwist = dev;
      fillPlan(offer, dev);
      return dev;
    }
    if (twists >= TWIST_MAX) return undefined;
    const forced = twists === 0 && ordersStarted > TWIST_FORCE_AFTER;
    if (!forced && rnd() >= TWIST_CHANCE) return undefined;
    const pid = offer.item.passenger;
    const all: OrderTwist[] = pid === 'teyze' ? ['sarma'] : pid ? ['phone_dead'] : ['ex', 'chain', 'kapici', 'ekmek', 'sepet', 'korna'];
    const options = all.filter((t) => t !== lastTwist && feasible(offer, t));
    if (options.length === 0) return undefined;
    const t = options[Math.floor(rnd() * options.length)];
    twists++;
    lastTwist = t;
    fillPlan(offer, t);
    return t;
  }

  function taken(offer: OrderOffer) {
    if (!host.daily()) noteJob(offer, streetsOf(graph, host.here(), offer.pickup, offer.dropoff), boardMemory());
  }

  // Two orders at once: no twist, no arrival scene, nothing planned for either.
  function startPair(orders: readonly OrderOffer[]) {
    orders.forEach(taken);
    ordersStarted += 2;
    plan = newPlan(-1);
  }

  function onAccept(offer: OrderOffer) {
    if (offer.mission?.kind === 'regular') host.voice.say('re_regular');
    else if (offer.mission?.kind === 'special') host.voice.say('re_special');
    const big = bigJob(offer);
    if (big) {
      if (big.upset) host.emit({ type: 'upset' });
      host.voice.sayText(big.yoldas, { mood: big.upset ? 'offended' : 'sarcastic', critical: true, valid: () => host.current()?.offer.id === offer.id });
    }
    const phone = jobLines(offer).phone;
    if (phone) host.voice.sayText(phone, { speaker: host.customerSpeaker(offer), critical: true, valid: () => host.current()?.offer.id === offer.id });
  }

  function orderEnded(offer: OrderOffer) {
    lastRegular = offer.mission?.kind === 'regular' ? offer.mission.regular : null;
    if (lastRegular) regularsDone.push(lastRegular);
    if (offer.mission?.kind === 'special') specialsDone.push(offer.mission.special);
  }

  const waypointKind = (w: Waypoint): TargetKind => (w.kind === 'door' ? 'dropoff' : 'pickup');

  // The customer's call for the S6 twists comes as the package is picked up.
  function onPickedUp(order: ActiveOrder) {
    const p = planOf(order);
    const t = order.offer.twist;
    if (p) p.health = order.packageHealth;
    if (p?.waypoints.length) host.setTarget(p.waypoints[0].place, waypointKind(p.waypoints[0]));
    if (!p || order.twistDone || (t !== 'kapici' && t !== 'ekmek' && t !== 'sepet' && t !== 'korna')) return;
    order.twistDone = true;
    const valid = () => host.current() === order;
    const call = (key: TwistLineKey, yoldas: LineId) => {
      host.voice.sayText(line(key), { speaker: host.customerSpeaker(order.offer), critical: true, valid });
      host.voice.say(yoldas, { valid });
    };
    if (t === 'kapici') {
      call(p.neighbour ? 'neighbour' : 'kapici', 're_kapici');
      if (p.neighbour) {
        order.offer = { ...order.offer, dropoff: p.neighbour, expectedTime: order.offer.expectedTime + NEIGHBOUR_SLACK };
        host.setTarget(p.neighbour, 'dropoff');
      }
    } else if (t === 'ekmek' && p.stop) {
      call('ekmek', 're_ekmek');
      order.offer = { ...order.offer, expectedTime: order.offer.expectedTime + p.stopExtra / EKMEK_SPEED + EKMEK_SLACK };
      host.setTarget(p.stop, 'pickup');
    } else if (t === 'sepet') call('sepet', 're_sepet');
    else if (t === 'korna') call('korna', 're_korna');
  }

  // Every frame of the dropoff leg (not FTUE): the bread stop, job waypoints, quiet hits, double comfort loss.
  function tick(order: ActiveOrder, car: CarSample, dt = 0) {
    momentsElapse(dt);
    const p = planOf(order);
    if (!p || order.phase !== 'toDropoff') return;
    jobTick(order, p, car, dt);
    if (!p.stop || !host.inZone(car, p.stop)) return;
    order.offer = { ...order.offer, baseFare: order.offer.baseFare + Math.round(distanceFare(p.stopExtra)) };
    p.stop = undefined;
    host.setTarget(order.offer.dropoff, 'dropoff');
  }

  function jobTick(order: ActiveOrder, p: Plan, car: CarSample, dt: number) {
    const rule = jobRule(order.offer);
    const w = p.waypoints[0];
    if (w && (w.kind === 'via' ? Math.hypot(car.x - w.place.x, car.z - w.place.z) < VIA_RADIUS : host.inZone(car, w.place))) {
      p.waypoints.shift();
      // A round's extra doors belong to other people than the one who ordered it.
      const stranger = { ...order.offer, customer: undefined, customerPortrait: undefined };
      if (w.kind === 'door') host.emit({ type: 'door', moment: { ...customerMoment(stranger, null), anchor: anchorOfPlace(w.place.id)?.id ?? null } });
      const next = p.waypoints[0];
      host.setTarget(next ? next.place : order.offer.dropoff, next ? waypointKind(next) : 'dropoff');
    }
    if (order.offer.mission?.kind === 'vehicle' && order.offer.mission.job === 'dogum' && order.packageHealth < p.health) {
      order.packageHealth = Math.max(0, order.packageHealth - (COMFORT_MUL - 1) * (p.health - order.packageHealth));
    }
    p.health = order.packageHealth;
    p.hitGap -= dt;
    if (rule.kind === 'quiet' && car.impact >= QUIET_HIT && p.hitGap <= 0) {
      p.hitGap = QUIET_HIT_GAP;
      quietCost(order);
    }
  }

  const quietCost = (order: ActiveOrder) => host.adjustTip(-Math.max(QUIET_MIN, Math.round(QUIET_COST * order.offer.tipStart)));

  // A deadline job is cancelled at its expected time instead of the usual 2.5 ×.
  const deadlinePassed = (order: ActiveOrder): boolean =>
    jobRule(order.offer).kind === 'deadline' && order.elapsed >= DEADLINE_AT * order.offer.expectedTime;

  // Banked drift (shift.addDrift): show jobs pay for drift near the dropoff, the old-days grandpa for any drift aboard.
  function onDrift(order: ActiveOrder | null, points: number, x: number, z: number) {
    const p = order && planOf(order);
    if (!order || !p || order.phase !== 'toDropoff') return;
    const d = order.offer.dropoff;
    const oldDays = order.offer.mission?.kind === 'vehicle' && order.offer.mission.job === 'eski_gunler';
    const show = jobRule(order.offer).kind === 'show' && Math.hypot(x - d.x, z - d.z) <= SHOW_RADIUS;
    if (!oldDays && !show) return;
    const pay = Math.min(order.offer.tipStart - p.showPaid, Math.round((points / 1000) * (show ? SHOW_PER_1000 : OLD_DAYS_PER_1000)));
    if (pay <= 0) return;
    p.showPaid += pay;
    host.adjustTip(pay);
  }

  // In the dropoff zone: what still holds the delivery, undefined when it can be handed over. Only a missed stop holds
  // for good (the target is elsewhere then); the horn and the basket give in after DOOR_PATIENCE.
  function holdAtDoor(order: ActiveOrder, car: CarSample, dt: number): DoorWait | undefined {
    const p = planOf(order);
    if (!p) return undefined;
    if (p.stop || p.waypoints.length) return 'stop';
    if (order.offer.twist === 'sepet') {
      if (!p.basketShown) {
        p.basketShown = true;
        host.emit({ type: 'door', moment: { ...customerMoment(order.offer, line('sepetDoor')), spot: 'basket' } });
      }
      p.waited += dt;
      if (car.speed < STILL_SPEED) p.basket += dt;
      return p.basket < BASKET_WAIT && p.waited < DOOR_PATIENCE ? 'basket' : undefined;
    }
    if (order.offer.twist === 'korna') {
      p.waited += dt;
      if (p.comeDown < 0) {
        if (p.waited < DOOR_PATIENCE - COME_DOWN) return 'horn';
        p.comeDown = COME_DOWN;
      }
      p.comeDown -= dt;
      return p.comeDown > 0 ? 'coming' : undefined;
    }
    if (jobRule(order.offer).kind === 'timeAttack' && order.elapsed < QUICK_AT * order.offer.expectedTime) {
      host.adjustTip(Math.round(QUICK_BONUS * order.offer.tipStart));
    }
    return undefined;
  }

  function honk(order: ActiveOrder, x: number, z: number) {
    const p = planOf(order);
    const d = order.offer.dropoff;
    if (p && order.phase === 'toDropoff' && jobRule(order.offer).kind === 'quiet') quietCost(order);
    if (!p || order.offer.twist !== 'korna' || order.phase !== 'toDropoff' || Math.hypot(x - d.x, z - d.z) > HONK_RADIUS) return;
    p.honks++;
    if (p.comeDown < 0) p.comeDown = COME_DOWN;
    if (p.honks <= HONK_MAX || p.shouted) return;
    p.shouted = true;
    const female = rand() < 0.5;
    const speaker: Speaker = { kind: 'customer', label: SHOUT_LABEL, pitch: 1, rate: 1.1, voiceRank: female ? 2 : 1, voiceKey: female ? 'customer_f' : 'customer_m' };
    host.voice.sayText(line(female ? 'shout_f' : 'shout_m'), { speaker, critical: true });
    host.voice.say('re_neighbour');
    host.lowerRating(SHOUT_RATING);
  }

  function customerMoment(offer: OrderOffer, l: L10n | null): DoorMoment {
    const name = offer.customer ?? { en: 'Customer', tr: 'Müşteri' };
    const speaker = customerSpeakerOf(name);
    const portrait = offer.customerPortrait;
    const archetype = !portrait ? (speaker === 'customer_f' ? 'kadin' : 'amca')
      : portrait === 'kid' ? (speaker === 'customer_f' ? 'genc_f' : 'genc_m')
      : ARCHETYPE[portrait];
    return { anchor: anchorOfPlace(offer.dropoff.id)?.id ?? null, spot: 'door', archetype, line: l, speaker, label: name };
  }

  // Who opens the door for a finished delivery; null for passengers and when the moment is already showing (basket).
  function doorMoment(order: ActiveOrder, result: DeliveryResult, rnd: () => number): DoorMoment | null {
    const offer = order.offer;
    if (offer.package === 'passenger') return null;
    const p = planOf(order);
    if (offer.twist === 'sepet' && p?.basketShown) return null;
    if (p?.arrivalScene) return null;
    const jobDoor = jobLines(offer).door;
    if (jobDoor && (result.arrived ?? 'fine') === 'fine' && result.stars >= 3) return customerMoment(offer, jobDoor);
    if (offer.twist === 'kapici' && p) {
      const anchor = anchorOfPlace(offer.dropoff.id)?.id ?? null;
      if (p.neighbour) {
        return { anchor, spot: 'door', archetype: 'teyze', line: line('neighbourDoor'), speaker: 'customer_f', label: NEIGHBOUR_LABEL };
      }
      return { anchor, spot: 'kapici', archetype: 'amca', line: line('kapiciDoor'), speaker: 'customer_m', label: KAPICI_LABEL };
    }
    const opener = stories.sentByShop(offer) ? { ...offer, customer: undefined, customerPortrait: undefined } : offer;
    return customerMoment(opener, customerLine(result, rnd, customerSpeakerOf(opener.customer ?? { en: 'Customer', tr: 'Müşteri' })));
  }

  function onDelivered(offer: OrderOffer, result: DeliveryResult) {
    const kind = offer.mission?.kind;
    // Passengers have no door moment: a job rider says their door line as they get out.
    const rideDoor = offer.package === 'passenger' && result.stars >= 3 ? jobLines(offer).door : undefined;
    if (rideDoor && offer.customer) {
      const female = customerSpeakerOf(offer.customer) === 'customer_f';
      host.voice.sayText(rideDoor, { speaker: { kind: 'customer', label: offer.customer, pitch: 1, rate: 1.1, voiceRank: female ? 2 : 1 }, critical: true });
    }
    orderEnded(offer);
    if (kind === 'regular' || kind === 'special') stories.onStoryDelivered(offer, result);
  }

  // A job's own modifiers on top of the shift's while it lasts: numbers multiply, booleans OR. None changes how often she lies.
  function withOrderMods(mods: ShiftModifiers, offer: OrderOffer | undefined): ShiftModifiers {
    if (!offer?.mission) return mods;
    const out: Record<string, number | boolean> = { ...mods };
    for (const [k, v] of Object.entries(jobMods(offer))) {
      out[k] = typeof v === 'number' ? (out[k] as number) * v : Boolean(out[k]) || Boolean(v);
    }
    return out as unknown as ShiftModifiers;
  }

  // Cutscene asks (the shift gates them: never Daily Route; FTUE asks ftueScene). Arrival asks once per order.
  // A story scene first, else a street / landmark moment; every scene shown counts towards the shift's cap.
  const shown = (scene: CutsceneDef | null): CutsceneDef | null => {
    if (scene) sceneShown(ordersStarted);
    return scene;
  };
  const momentCtx = (order: ActiveOrder) => ({ order, orderIndex: ordersStarted, clock01: host.clock01(), shiftIndex: careerShifts(), pair: !planOf(order), rand });
  const acceptScene = (offer: OrderOffer): CutsceneDef | null => shown(stories.storyAccept(offer));
  const pickupScene = (order: ActiveOrder): CutsceneDef | null => shown(stories.storyPickup(order) ?? momentAtPickup(momentCtx(order)));
  function arrivalScene(order: ActiveOrder): CutsceneDef | null {
    const p = planOf(order);
    if (!p || p.arrivalAsked) return null;
    p.arrivalAsked = true;
    const scene = shown(stories.storyArrival(order) ?? momentAtArrival(momentCtx(order)));
    p.arrivalScene = !!scene;
    return scene;
  }

  function cutsceneRequest(scene: CutsceneDef, offer: OrderOffer): CutsceneRequest {
    const at = scene.template === 'shopfront' ? offer.pickup : scene.template === 'door' || scene.template === 'balcony' ? offer.dropoff : null;
    const doorAnchor = scene.anchor ?? (at ? anchorOfPlace(at.id)?.id : undefined);
    return doorAnchor ? { scene, doorAnchor } : { scene };
  }

  return {
    resetShift, save, load, board, rollTwist, startPair, onAccept, onCancelled: orderEnded, onPickedUp, tick, holdAtDoor, honk, onDrift, deadlinePassed, doorMoment, onDelivered,
    withOrderMods,
    acceptScene, pickupScene, arrivalScene, ftueScene, cutsceneRequest, hint: stories.nextHint,
  };
}

export type MissionDirector = ReturnType<typeof createMissionDirector>;
