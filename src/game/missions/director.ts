import type {
  ActiveOrder, CarSample, CustomerPortrait, DeliveryResult, L10n, LineId, OrderOffer, OrderTwist, Place, RoadGraph, ShiftEvent,
  ShiftModifiers, Speaker, TargetKind, Voice,
} from '../types';
import type { CutsceneDef, CutsceneRequest, DoorMoment, LockedCard } from './contract';
import { distanceFare, makeOffers, type RoutePos } from '../orders';
import { TWIST_LINES, customerLine, customerSpeakerOf, type TwistLineKey } from '../customers';
import { career, careerShifts } from '../progression';
import { anchorOfPlace } from '../../world/tiles/anchors';
import * as stories from './stories';
import { lockedCard, vehicleJobOffer } from './vehicleJobs';

// Twists: about one or two per shift.
const TWIST_CHANCE = 0.3;
const TWIST_MAX = 2;
const TWIST_FORCE_AFTER = 4; // orders started without a twist before one is forced
const NEIGHBOUR_MAX = 150; // m (straight line) from the customer's door to a neighbour's
const NEIGHBOUR_SLACK = 10; // s added to the budget for walking it next door
const EKMEK_MAX_EXTRA = 300; // m: the bread stop may lengthen the pickup → door route by this much
const EKMEK_SPEED = 7; // m/s, same as orders.ts EXPECTED_SPEED: the stop's extra time
const EKMEK_SLACK = 8; // s for the stop itself
const BASKET_WAIT = 3; // s standing still under the balcony
const STILL_SPEED = 0.5; // m/s
const HONK_RADIUS = 15; // m from the door: a honk the customer hears
const COME_DOWN = 2; // s from the first honk until the customer is at the car
const HONK_MAX = 3; // honks at the door before a neighbour shouts
const SHOUT_RATING = 0.1;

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
}

// What the stubs (stories.ts, vehicleJobs.ts) get to decide a board slot.
export interface BoardCtx extends ShiftInfo {
  graph: RoadGraph;
  from: RoutePos;
  rand: () => number;
  mods: ShiftModifiers;
  shiftIndex: number; // finished career shifts before this one
  rank: number; // progression rank index
  regularOffered: boolean; // this shift
  specialOffered: boolean;
  regularDone: boolean;
  specialDone: boolean;
  offers: readonly OrderOffer[]; // the procedural board so far
}

// The shift's side of the twists that play out on the road.
export interface DirectorHost {
  voice: Voice;
  current(): ActiveOrder | null;
  customerSpeaker(offer: OrderOffer): Speaker;
  setTarget(place: Place, kind: TargetKind): void;
  inZone(car: CarSample, place: Place): boolean;
  emit(e: ShiftEvent): void;
  lowerRating(points: number): void;
}

// The current order's twist details and one-shot flags.
interface Plan {
  offerId: number;
  twist?: OrderTwist;
  neighbour?: Place; // kapici without a kapıcı: the next-door home
  stop?: Place; // ekmek: the bakery / grocer, until visited
  stopExtra: number; // m the stop adds
  basket: number; // s stood under the balcony
  basketShown: boolean;
  honks: number;
  comeDown: number; // s until the customer is down; < 0 = not called yet
  shouted: boolean;
  arrivalAsked: boolean;
}

const newPlan = (offerId: number): Plan => ({
  offerId, stopExtra: 0, basket: 0, basketShown: false, honks: 0, comeDown: -1, shouted: false, arrivalAsked: false,
});

const doorAnchorOf = (p: Place) => {
  const a = anchorOfPlace(p.id);
  return a?.type === 'door' ? a : undefined;
};

export function createMissionDirector(graph: RoadGraph, rand: () => number, host: DirectorHost) {
  let twists = 0;
  let ordersStarted = 0;
  let lastTwist: OrderTwist | undefined;
  let regularOffered = false;
  let specialOffered = false;
  let regularDone = false;
  let specialDone = false;
  let plan = newPlan(-1);

  const pickOne = <T>(list: T[]): T => list[Math.floor(rand() * list.length)];
  const line = (k: TwistLineKey) => pickOne(TWIST_LINES[k]);
  const planOf = (order: ActiveOrder): Plan | null => (plan.offerId === order.offer.id ? plan : null);

  function resetShift() {
    twists = ordersStarted = 0;
    lastTwist = undefined;
    regularOffered = specialOffered = regularDone = specialDone = false;
    plan = newPlan(-1);
  }

  function board(g: RoadGraph, from: RoutePos, rnd: () => number, mods: ShiftModifiers, info: ShiftInfo): { offers: OrderOffer[]; locked: LockedCard | null } {
    const offers = makeOffers(g, from, rnd, mods);
    if (info.daily) return { offers, locked: null };
    const ctx: BoardCtx = {
      ...info, graph: g, from, rand: rnd, mods, shiftIndex: careerShifts(), rank: career().rank.index,
      regularOffered, specialOffered, regularDone, specialDone, offers,
    };
    const put = (i: number, o: OrderOffer) => (i < offers.length ? (offers[i] = o) : offers.push(o));
    // A story takes the first slot (the plain far order), a vehicle job the last.
    const special = stories.specialOffer(ctx);
    const regular = special ? null : stories.regularOffer(ctx);
    if (special) specialOffered = true;
    if (regular) regularOffered = true;
    if (special ?? regular) put(0, (special ?? regular)!);
    const job = vehicleJobOffer(ctx);
    if (job) put(Math.max(1, offers.length - 1), job);
    return { offers, locked: lockedCard(ctx) };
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
    for (const p of graph.places) {
      if (p.kind !== 'home' || p === d || p === offer.pickup) continue;
      const dist = Math.hypot(p.x - d.x, p.z - d.z);
      if (dist <= bestD) [best, bestD] = [p, dist];
    }
    return best;
  }

  function breadStop(offer: OrderOffer): { place: Place; extra: number } | null {
    const direct = graph.placeDist(offer.pickup, offer.dropoff);
    let best: { place: Place; extra: number } | null = null;
    for (const p of graph.places) {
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
    ordersStarted++;
    plan = newPlan(offer.id);
    if (offer.mission) {
      if (offer.twist && feasible(offer, offer.twist)) {
        twists++;
        lastTwist = offer.twist;
        fillPlan(offer, offer.twist);
        return offer.twist;
      }
      return undefined;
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

  function onAccept(offer: OrderOffer) {
    if (offer.mission?.kind === 'regular') host.voice.say('re_regular');
    else if (offer.mission?.kind === 'special') host.voice.say('re_special');
  }

  // The customer's call for the S6 twists comes as the package is picked up.
  function onPickedUp(order: ActiveOrder) {
    const p = planOf(order);
    const t = order.offer.twist;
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

  // Every frame of the dropoff leg (not FTUE): the bread stop.
  function tick(order: ActiveOrder, car: CarSample) {
    const p = planOf(order);
    if (!p?.stop || order.phase !== 'toDropoff' || !host.inZone(car, p.stop)) return;
    order.offer = { ...order.offer, baseFare: order.offer.baseFare + Math.round(distanceFare(p.stopExtra)) };
    p.stop = undefined;
    host.setTarget(order.offer.dropoff, 'dropoff');
  }

  // In the dropoff zone: true while the twist holds the delivery (bread not bought, basket coming down, no honk yet).
  function holdAtDoor(order: ActiveOrder, car: CarSample, dt: number): boolean {
    const p = planOf(order);
    if (!p) return false;
    if (p.stop) return true;
    if (order.offer.twist === 'sepet') {
      if (!p.basketShown) {
        p.basketShown = true;
        host.emit({ type: 'door', moment: { ...customerMoment(order.offer, line('sepetDoor')), spot: 'basket' } });
      }
      if (car.speed < STILL_SPEED) p.basket += dt;
      return p.basket < BASKET_WAIT;
    }
    if (order.offer.twist === 'korna') {
      if (p.comeDown < 0) return true;
      p.comeDown -= dt;
      return p.comeDown > 0;
    }
    return false;
  }

  function honk(order: ActiveOrder, x: number, z: number) {
    const p = planOf(order);
    const d = order.offer.dropoff;
    if (!p || order.offer.twist !== 'korna' || order.phase !== 'toDropoff' || Math.hypot(x - d.x, z - d.z) > HONK_RADIUS) return;
    p.honks++;
    if (p.comeDown < 0) p.comeDown = COME_DOWN;
    if (p.honks <= HONK_MAX || p.shouted) return;
    p.shouted = true;
    const female = rand() < 0.5;
    const speaker: Speaker = { kind: 'customer', label: SHOUT_LABEL, pitch: 1, rate: 1.1, voiceRank: female ? 2 : 1 };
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
    if (offer.twist === 'kapici' && p) {
      const anchor = anchorOfPlace(offer.dropoff.id)?.id ?? null;
      if (p.neighbour) {
        return { anchor, spot: 'door', archetype: 'teyze', line: line('neighbourDoor'), speaker: 'customer_f', label: NEIGHBOUR_LABEL };
      }
      return { anchor, spot: 'kapici', archetype: 'amca', line: line('kapiciDoor'), speaker: 'customer_m', label: KAPICI_LABEL };
    }
    return customerMoment(offer, customerLine(result, result.condition, rnd, customerSpeakerOf(offer.customer ?? { en: 'Customer', tr: 'Müşteri' })));
  }

  function onDelivered(offer: OrderOffer, result: DeliveryResult) {
    const kind = offer.mission?.kind;
    if (kind !== 'regular' && kind !== 'special') return;
    if (kind === 'regular') regularDone = true;
    else specialDone = true;
    stories.onStoryDelivered(offer, result);
  }

  // Story modifiers on top of the shift's for the length of a story order: numbers multiply, booleans OR.
  function withOrderMods(mods: ShiftModifiers, offer: OrderOffer | undefined): ShiftModifiers {
    if (!offer?.mission) return mods;
    const out: Record<string, number | boolean> = { ...mods };
    for (const [k, v] of Object.entries(stories.storyMods(offer))) {
      out[k] = typeof v === 'number' ? (out[k] as number) * v : Boolean(out[k]) || Boolean(v);
    }
    return out as unknown as ShiftModifiers;
  }

  // Cutscene asks (the shift gates them: never FTUE or Daily Route). Arrival asks once per order.
  const acceptScene = (offer: OrderOffer): CutsceneDef | null => stories.storyAccept(offer);
  const pickupScene = (order: ActiveOrder): CutsceneDef | null => stories.storyPickup(order);
  function arrivalScene(order: ActiveOrder): CutsceneDef | null {
    const p = planOf(order);
    if (!p || p.arrivalAsked) return null;
    p.arrivalAsked = true;
    return stories.storyArrival(order);
  }

  function cutsceneRequest(scene: CutsceneDef, offer: OrderOffer): CutsceneRequest {
    const at = scene.template === 'shopfront' ? offer.pickup : scene.template === 'door' || scene.template === 'balcony' ? offer.dropoff : null;
    const doorAnchor = scene.anchor ?? (at ? anchorOfPlace(at.id)?.id : undefined);
    return doorAnchor ? { scene, doorAnchor } : { scene };
  }

  return {
    resetShift, board, rollTwist, onAccept, onPickedUp, tick, holdAtDoor, honk, doorMoment, onDelivered, withOrderMods,
    acceptScene, pickupScene, arrivalScene, cutsceneRequest, hint: stories.nextHint,
  };
}

export type MissionDirector = ReturnType<typeof createMissionDirector>;
