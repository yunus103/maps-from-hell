import { BASE_MODIFIERS } from './types';
import type {
  ActiveOrder, CarSample, DailyStatus, DeliveryResult, EdgeSample, EndReason, GamePhase, L10n, LineCtx, LineId, NavEvent, OrderOffer, Place, RoadGraph,
  Shift, ShiftEvent, ShiftState, ShiftSummary, Spawn, Speaker, TargetKind, TipReason, UpdateId, Voice,
} from './types';
import {
  EXPECTED_SPEED, ITEMS, setRookieTimeScale, buildOffer, calledOffFare, carPos, deliver, distanceFare, isLate, legSeconds, resetOrderMemory, routeLeg,
  shouldCancel, startOrder, updatePackage,
} from './orders';
import { lossLira, lossWhy } from './loads';
import { findPair, withPair } from './double';
import { createTip } from './tip';
import { partsPay } from './vehicles';
import { MAX_RANK, finishShift, payRaise, savedSafe, weekRank, weekSeed, weekView } from './week';
import { cardDue, cardsPicked, carryCard, finaleDue, finalePlayed, lastWeekCards, seenUpdates, setWeekCards, setWeekUpdates, updateDue, weekCards, weekUpdates } from './week';
import { addTotals } from './totals';
import { cardById, cardChoices, cardsById, combineUpdates, installCard, nextUpdate, randomUpdate } from './updates';
import { openingBoard, openingSpawn } from './firstShift';
import { tx } from './lang';
import { resetLineMemory } from './lines';
import { pickFrom } from './lineBag';
import { TWIST_LINES } from './customers';
import { FTUE_SEED } from '../world/roadGraph';
import { activeVehicleId, bank, spend, walletBalance } from './economy';
import { cityById, type CityId } from './cities';
import { cardRankIndex, careerShifts, currentRankIndex, discover, isCardUnlocked, rankPowers, recordShift, rookieTimeMul, setLastCity } from './progression';
import { readJSON, readText, writeJSON, writeText } from '../storage';
import { createMissionDirector } from './missions/director';
import { riderOutScene } from './missions/moments';
import { mayLeave, SULK } from './patience';
import type { CutsceneDef, CutsceneRequest } from './missions/contract';
import { FINALE_CLOCK, finalePlace } from './missions/finale';
import { finaleSeen, firstTime, shiftEnded, shiftLeft, shiftStarted, tutorialDone } from './telemetry';

const SHIFT_SECONDS = 600;
export const FTUE_PAY = 150; // ₺ banked once, the first time the tutorial is completed
const START_HOUR = 9;
const NIGHT_START_HOUR = 21;
const SHIFT_HOURS = 10;
const EVENING_AT = 0.85; // clock01
const EVENING_LOW_RATING = 4; // below this the evening line is the "so is your rating" one (start 5, fired under 3)
const ZONE_RADIUS = 6; // m
const ZONE_MAX_SPEED = 4; // m/s
const COMBO_AT = 100; // ₺: the running tip at which YOLDAŞ says how well this is going
const RATING_START = 5;
// Rating moves this share toward each order's stars: from 5.0, five straight cancels (or ~7 very late
// deliveries) get you fired, so a bad driver goes late in the shift, not after two minutes.
const RATING_WEIGHT = 0.15;
const FIRE_RATING = 3.0;
const CANCEL_STARS = 1;
const RIDER_OUT_RATING = 0.15; // rating points a passenger who gets out early costs; never the job itself
const RIDER_OUT_SAID = 2; // s for their last word in the car
const RIDER_OUT_SPEED = 5; // m/s: they get out once the car is this slow...
const RIDER_OUT_WAIT = 5; // s ...or after this long
const REPAIR_PER_POINT = 1;
const REPAIR_CAP_SHARE = 0.3; // end-of-shift bill never exceeds this share of the shift's gross, net of mechanic repairs // ₺ per health point
const DISCOVERY_BONUS = 5; // ₺, first hit of a fake street YOLDAŞ sent you into: a joke reward, not income
const LAST_ORDER_AT = 0.8; // clock01: the next delivery finished after this is the shift's last one (Last Order card)
const NEAR_MISS_MAX = 12; // cars per order the Weaver card pays for
const FELT_CAR = 4; // ...and hp for the Full Insurance
// Twists are rolled by missions/director.ts; the ex / chain ones still play out here.
const EX_DELAY = 7; // s into the dropoff leg before the customer changes the address
const EX_MIN_LEG = 80; // m
const EX_MAX_LEG = 320;
const TWIST_SLACK = 8; // s added on top of a twist leg's time
// Sponsored Route: the shift's shop costs a leg this much extra (m); half the extra time is added to the budget. The shop
// is chosen on the first leg; later ones go past it whenever it is not too far out of the way.
const SPONSOR_MIN_EXTRA = 20;
const SPONSOR_MAX_EXTRA = 220;
const SPONSOR_FAR = 320;
const SPONSOR_NEAREST = 6; // picked among these, so the first ad comes soon
const SPONSOR_TIME_SHARE = 0.5;
// YOLDAŞ Insurance: following a lie into a fake street is the joke, not the end of the order. Over a short window (the
// impact can span frames) what the crash does to the load costs no tip (her cut is the loss), and a passenger's
// comfort falls by so much at most.
const INSURE_WINDOW = 0.6; // s after the hit
const INSURE_MAX_LOSS = 35; // comfort points that hit may take
const FTUE_PICKUP_HINT_DIST = 25; // m
const FTUE_TELL_HINT_DELAY = 3; // s after the scripted crash
const RESULT_HOLD = 2; // s on the road with the delivery/cancel result before the next screen: its count-up and stamp take 1.1
const FTUE_RESULT_HOLD = 4;
const CONTINUE_HEALTH = 50; // continue restores the car to at least this
const CONTINUE_RATING = 3.5; // ...or the rating to at least this
const PED_RATING_PENALTY = 0.05; // owner, Dec 15 2026: hitting people should sting, not end the shift (was 0.2)
const PED_PENALTY_COOLDOWN = 2; // s
const PED_LINE_CHANCE = 0.5;
const DRIFT_CASH_PER_1000 = 2; // ₺ per 1000 banked drift points, × mods.driftCashMul
const REPAIR_EVENT_EVERY = 1; // s: mechanic spending is reported at most once per second
const CUTSCENE_TIMEOUT = 30; // s: resume on our own if the view never calls cutsceneDone() (the view caps a scene at ~26 s)

const FTUE_KEY = 'mfh.ftue.v1';
const BEST_KEY = 'mfh.best';
const BEST_DRIFT_KEY = 'mfh.bestDrift';

const layoutSeed = (rand: () => number) => 1 + Math.floor(rand() * 0x7ffffffe); // never FTUE_SEED (0)

// Daily Route: the same seeded run for everyone on a UTC day, one attempt each.
const DAILY_KEY = 'mfh.daily';
const DAILY_EPOCH = Date.UTC(2026, 0, 1);
const DAY_MS = 86_400_000;
export const dailyNumber = (now = Date.now()): number => Math.floor((now - DAILY_EPOCH) / DAY_MS) + 1;

// mulberry32: small, fast, good enough for gameplay rolls.
export function seededRandom(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function readDaily(): { day: number; summary?: ShiftSummary } | null {
  const v = readJSON<{ day: number; summary?: ShiftSummary } | null>(DAILY_KEY, null);
  return v && typeof v.day === 'number' ? v : null;
}

const CONTINUE_LINE = { en: "Want to continue? It's free. For now.", tr: 'Devam etmek ister misin? Ücretsiz. Şimdilik.' };
const PED_LINES: L10n[] = [
  { en: 'That was a pedestrian. They have ratings too.', tr: 'O bir yayaydı. Onların da puanı var.' },
  { en: 'You hit a pedestrian. Nobody saw. I hope.', tr: 'Yayaya çarptın. Kimse görmedi. Umarım.' },
  { en: "Pedestrian! Didn't you see the crossing?", tr: 'Yaya! Yaya geçidini görmedin mi?' },
  { en: "That guy's going to complain, you'll see.", tr: 'O adam şikâyet edecek, bak görürsün.' },
];

// First run (or ?ftue): main.ts should call startFtue() instead of toTitle().
export function needsFtue(): boolean {
  if (new URLSearchParams(location.search).has('ftue')) return true;
  return readText(FTUE_KEY) === null && careerShifts() === 0; // whoever quit it and worked a shift knows the job
}

const readNum = (key: string): number => Number(readText(key)) || 0;
// A passenger ride hears no package or food wording (lines.ts fits()).
const rideCtx = (o: ActiveOrder): LineCtx => ({ ride: o.offer.package === 'passenger' });

export function clockText(t01: number, night = false): string {
  const min = Math.floor((night ? NIGHT_START_HOUR : START_HOUR) * 60 + t01 * SHIFT_HOURS * 60) % (24 * 60);
  return `${String(Math.floor(min / 60)).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;
}

export function createShift(graph: RoadGraph, voice: Voice, rand: () => number = Math.random): Shift {
  let rnd = rand; // the daily run swaps in its seeded stream
  const state: ShiftState = {
    phase: 'title',
    pausedFrom: null,
    city: 'istanbul',
    clock01: 0,
    clockText: clockText(0),
    money: 0,
    spent: 0,
    rating: RATING_START,
    health: 100,
    deliveries: 0,
    safe: 0,
    week: null,
    order: null,
    second: null,
    offers: [],
    pair: null,
    activeUpdates: [],
    cards: [],
    cardChoices: [],
    carrying: false,
    sponsor: null,
    lastOrder: false,
    mods: { ...BASE_MODIFIERS },
    summary: null,
    continueUsed: false,
    unranked: false,
    pendingEnd: null,
    daily: null,
    repairFree: false,
    locked: null,
    cutscene: null,
  };
  let events: ShiftEvent[] = [];

  // Per-shift tallies for the summary.
  let cancelled = 0;
  let fares = 0;
  let tips = 0;
  let cardCash = 0; // ₺ the courier's cards paid
  let discoveries = 0;
  let discoveryBonus = 0;
  let trusted = 0;
  let liesDodged = 0;
  let liesFollowed = 0;
  let driftScore = 0;
  let bestChain = 0;
  let driftCash = 0;
  let repairs = 0;
  let walletRepairs = 0; // the share of `repairs` already paid from the wallet
  let pedsHit = 0;
  let starsSum = 0;
  let ftuePaid = false; // this FTUE run pays out (first completion)

  let resumeAfterContinue: (() => void) | null = null;
  let penaltyCooldown = 0;
  let walletDue = 0; // and the share still to be taken from it, once per money event
  let repairPending = 0; // ₺ spent at the mechanic not yet reported as a money event
  let repairClock = 0;
  let eveningSaid = false;
  let lateSaid = false;
  let comboSaid = false;
  let lastCalled = false; // the last order has been announced
  let feltNow = new Set<UpdateId>(); // cards that already said they helped on this order
  let nearMisses = 0; // paid on this order
  let lastSponsor: Place | null = null; // the previous shift's shop: never twice in a row
  let ftuePickupSaid = false;
  let ftueHintTimer = -1; // < 0 = not scheduled
  let ftueHintDone = false;
  let resultHold = -1; // >= 0 while a result is on screen; afterHold runs when it runs out
  let afterHold: (() => void) | null = null;
  let carX = graph.spawn.x;
  let carZ = graph.spawn.z;
  let carHeading = graph.spawn.heading;
  let cutsceneResume: ((skipped: boolean) => void) | null = null;
  let cutsceneT = 0;
  let stops: ActiveOrder[] = []; // two orders at once: whose stop comes when, the current one first; empty with one order
  let pairBonus = 0; // ₺ due when the second of the two arrives as well
  let fareRaise = 1; // the rank's raise on every job of the run
  let legClock = 0; // s since the current leg started
  let insureT = 0; // s of the current insurance window left
  let insureLeft = 0; // condition points the window may still take
  // The 'layout' event is applied by main after drain(); a board built before that would use the old fakes.
  let layoutInFlight = false;
  let boardPending = false;

  const street: EdgeSample = { x: 0, y: 0, z: 0, dirX: 0, dirZ: 0 }; // inZone's scratch

  const emit = (e: ShiftEvent) => events.push(e);
  const placeById = (id: number): Place => graph.places.find((p) => p.id === id)!;

  function setPhase(phase: GamePhase) {
    state.phase = phase;
    emit({ type: 'phase', phase });
  }

  function setTarget(place: Place | null, kind: TargetKind | null) {
    runningTip.leg(place, here());
    target = place;
    emit({ type: 'target', place, kind, ride: !!place && !!state.order && rideCtx(state.order).ride });
  }

  function placeCar(spawn: Spawn) {
    carX = spawn.x;
    carZ = spawn.z;
    carHeading = spawn.heading;
    emit({ type: 'placeCar', spawn });
  }

  function emitLayout(seed: number) {
    emit({ type: 'layout', seed });
    layoutInFlight = true;
  }

  const here = () => carPos(graph, carX, carZ, carHeading);
  // × every fare: the rank's raise and the vehicle's parts (they can be bought mid-shift). The Daily Route pays everyone the same.
  const fareMul = () => (state.daily === null ? fareRaise * partsPay() : 1);
  const runningTip = createTip(graph, state, emit, felt);
  let target: Place | null = null; // where the shift sends the car now

  const missions = createMissionDirector(graph, () => rnd(), {
    voice, customerSpeaker, setTarget, inZone, emit, adjustTip: (delta) => adjustTip(delta, 'job'),
    current: () => state.order,
    lowerRating: (points) => {
      state.rating = Math.max(0, state.rating - points);
      checkEnd();
    },
  });

  // A held card just paid (₺) or spared the player something (0: said once per order).
  function felt(id: UpdateId, amount = 0) {
    const card = state.cards.find((c) => c.id === id);
    if (!card || (amount === 0 && feltNow.has(id))) return;
    feltNow.add(id);
    emit({ type: 'cardFelt', card, amount });
  }

  function cardPays(id: UpdateId, amount: number) {
    if (amount <= 0) return;
    state.money += amount;
    cardCash += amount;
    felt(id, amount);
  }

  // Updates and cards plus the active order's own modifiers (phone_dead), sent to everyone who listens.
  function syncMods() {
    const o = state.order;
    const phoneDead = o?.offer.twist === 'phone_dead' && o.phase === 'toDropoff';
    const mods = combineUpdates([...state.activeUpdates, ...state.cards]);
    const minimap = mods.minimap || (state.week !== null && rankPowers(weekRank()).minimap);
    state.mods = missions.withOrderMods({ ...mods, minimap, phoneDead }, o?.offer);
    emit({ type: 'mods', mods: state.mods });
  }

  function customerSpeaker(offer: OrderOffer): Speaker {
    const name = offer.customer ?? { en: 'Customer', tr: 'Müşteri' };
    return { kind: 'customer', label: { en: `📞 ${name.en}`, tr: `📞 ${name.tr}` }, pitch: 1, rate: 1.1, voiceRank: 1 };
  }

  const pickOne = <T>(list: T[]): T => list[Math.floor(rnd() * list.length)];

  // The title and the final scene play without the shift's updates: YOLDAŞ talks aloud there and the sun is up.
  function dropUpdates() {
    state.activeUpdates = [];
    state.cards = [];
    state.mods = { ...BASE_MODIFIERS };
    emit({ type: 'mods', mods: state.mods });
  }

  function clearOrder() {
    const phoneWasDead = state.mods.phoneDead;
    state.order = null;
    state.second = null;
    stops = [];
    state.cutscene = null;
    cutsceneResume = null;
    emit({ type: 'navScript', script: null });
    setTarget(null, null);
    if (phoneWasDead) {
      syncMods();
      voice.say('re_phone_back');
    }
  }

  function activate(order: ActiveOrder) {
    state.order = order;
    runningTip.start(order);
    lateSaid = false;
    comboSaid = false;
    feltNow = new Set();
    nearMisses = 0;
    legClock = 0;
    pairBonus = 0;
    if (state.mods.sponsored) viaSponsor(order, order.offer.pickup);
    setTarget(order.offer.pickup, 'pickup');
  }

  // Two at once, after a pickup: on to the next stop, whoever it belongs to. There is one running tip, the next door's,
  // so it goes along.
  function nextStop() {
    stops = stops.slice(1);
    const next = stops[0];
    next.tip = state.order!.tip;
    state.order = next;
    state.second = stops.find((o) => o !== next)!;
    if (next.phase === 'toDropoff') sayPickedUp(next);
    headFor(next);
  }

  // One of the two is over: the other one goes on as a single order, with a tip of its own.
  function goOn(next: ActiveOrder) {
    state.order = next;
    runningTip.start(next);
    lateSaid = comboSaid = false;
    feltNow = new Set();
    nearMisses = 0;
    if (state.lastOrder) felt('p_last');
    headFor(next);
  }

  function headFor(order: ActiveOrder) {
    legClock = 0;
    const kind = order.phase === 'toPickup' ? 'pickup' : 'dropoff';
    if (state.mods.sponsored) viaSponsor(order, order.offer[kind]);
    setTarget(order.offer[kind], kind);
  }

  const isOpening = () => state.week !== null && careerShifts() === 0; // the career's first shift

  function toBoard() {
    const draw = (g: RoadGraph) => missions.board(g, here(), rnd, state.mods, { deliveries: state.deliveries, clock01: state.clock01, daily: state.daily !== null });
    const b = isOpening() && state.deliveries === 0 ? openingBoard(graph, here(), draw) : draw(graph);
    const raise = fareMul();
    const two = state.week !== null && rankPowers(weekRank()).twoOrders;
    const offers = two ? withPair(graph, here(), rnd, state.mods, b.offers) : b.offers;
    state.offers = offers.map((o) => ({ ...o, baseFare: Math.round(o.baseFare * raise) }));
    state.pair = two ? findPair(graph, here(), state.offers, (1 - state.clock01) * SHIFT_SECONDS) : null;
    state.locked = b.locked && { ...b.locked, pay: Math.round(b.locked.pay * raise) };
    emit({ type: 'doorClear' });
    setPhase('board');
  }

  // A cutscene (never Daily Route): the shift's clocks freeze until cutsceneDone(), then `then` runs.
  function playCutscene(ask: () => CutsceneDef | null, offer: OrderOffer, then: () => void): boolean {
    if (state.daily !== null || (state.phase !== 'driving' && state.phase !== 'ftue')) return false;
    const scene = ask();
    if (!scene) return false;
    state.cutscene = missions.cutsceneRequest(scene, offer);
    cutsceneT = 0;
    cutsceneResume = then;
    emit({ type: 'cutscene', req: state.cutscene });
    return true;
  }

  // `req`: the scene that ended. A stale one (replaced by a newer scene) must not end the newer one.
  function cutsceneDone(req?: CutsceneRequest, skipped = false) {
    if (!state.cutscene || (req && req !== state.cutscene)) return;
    const then = cutsceneResume;
    state.cutscene = null;
    cutsceneResume = null;
    then?.(skipped);
  }

  function cutsceneClock(dt: number) {
    cutsceneT += dt;
    if (cutsceneT >= Math.max(CUTSCENE_TIMEOUT, (state.cutscene!.scene.maxSeconds ?? 0) + 5)) cutsceneDone();
  }

  // Re-route the active order to `place` for its dropoff (twists): the budget and fare grow with the new leg.
  function redirect(order: ActiveOrder, place: Place, customer: L10n, yoldasLine: LineId) {
    const leg = routeLeg(graph, here(), place);
    const o = order.offer;
    order.offer = {
      ...o,
      dropoff: place,
      expectedTime: Math.max(o.expectedTime, order.elapsed + legSeconds(leg) + TWIST_SLACK),
      baseFare: o.baseFare + Math.round(distanceFare(leg.length) * fareMul()),
    };
    order.twistDone = true;
    legClock = 0;
    const valid = () => state.order === order;
    voice.sayText(customer, { speaker: customerSpeaker(o), critical: true, valid });
    voice.say(yoldasLine, { valid });
    setTarget(place, 'dropoff');
  }

  function exTwist(order: ActiveOrder) {
    const o = order.offer;
    const homes = graph.openPlaces
      .filter((p) => p.kind === 'home' && p !== o.dropoff && p !== o.pickup)
      .filter((p) => {
        const d = routeLeg(graph, here(), p).length;
        return d >= EX_MIN_LEG && d <= EX_MAX_LEG;
      });
    if (!homes.length) {
      order.twistDone = true;
      return;
    }
    redirect(order, pickOne(homes), pickOne(TWIST_LINES.ex), 're_addr_change');
  }

  // Sponsored Route: the way from here to `to` leads past the shift's shop.
  function viaSponsor(order: ActiveOrder, to: Place) {
    const direct = routeLeg(graph, here(), to).length;
    const away = (p: Place) => routeLeg(graph, here(), p).length;
    const extra = (p: Place) => away(p) + graph.placeDist(p, to) - direct;
    const ends = [order.offer.pickup, order.offer.dropoff];
    if (!state.sponsor) {
      const options = graph.openPlaces
        .filter((p) => p.kind === 'shop' && p !== lastSponsor && !ends.includes(p))
        .map((place) => ({ place, extra: extra(place) }))
        .sort((a, b) => a.extra - b.extra);
      const fair = options
        .filter((c) => c.extra >= SPONSOR_MIN_EXTRA && c.extra <= SPONSOR_MAX_EXTRA)
        .sort((a, b) => away(a.place) - away(b.place))
        .slice(0, SPONSOR_NEAREST);
      // A very short or cornered first leg may have none: the shop nearest the way still sponsors the shift.
      state.sponsor = lastSponsor = (fair.length ? pickOne(fair) : options[0]).place;
    }
    const more = extra(state.sponsor);
    if (ends.includes(state.sponsor) || more > SPONSOR_FAR) return;
    for (const o of [order, state.second]) {
      if (o) o.offer = { ...o.offer, expectedTime: o.offer.expectedTime + (SPONSOR_TIME_SHARE * Math.max(0, more)) / EXPECTED_SPEED };
    }
    emit({ type: 'navScript', script: { via: state.sponsor, viaLine: 'ad_sponsor' } });
  }

  // ---------- the start of a shift: YOLDAŞ's update, then the courier's cards, then the board ----------
  // A career shift gets the next update of the plan (updates.ts); one quit and started again keeps its update.
  function openDay() {
    if (state.week) {
      const known = (ids: readonly UpdateId[]) => cardsById(ids).map((u) => u.id);
      if (updateDue() || known(weekUpdates()).length === 0) {
        const next = nextUpdate(state.week, known(weekUpdates()), known(seenUpdates()), rnd);
        setWeekUpdates(next.held, next.seen);
      }
      state.activeUpdates = cardsById(weekUpdates());
      state.cards = cardsById(weekCards());
    } else state.activeUpdates = [randomUpdate(rnd)];
    syncMods();
    state.clockText = clockText(0, state.mods.night);
    const today = state.activeUpdates[state.activeUpdates.length - 1];
    discover('malfunction', `card_${today.id}`);
    voice.say(today.line); // already in the new state: Silent Mode shows it as emoji
    setPhase('update');
  }

  function closeUpdate() {
    if (state.phase !== 'update') return;
    voice.flush(); // read on: her line was printed on the screen
    offerCards();
  }

  function offerCards() {
    const kept = state.week && rankPowers(weekRank()).carryCard ? cardsById(lastWeekCards()) : [];
    state.carrying = kept.length > 0;
    if (state.carrying) state.cardChoices = kept;
    else if (state.week) {
      // The same three however often the shift is quit and started again; a new rank's first pick shows what it opened.
      const isNew = (id: UpdateId) => cardsPicked() === 0 && weekRank() > 0 && cardRankIndex(id) === weekRank();
      state.cardChoices = cardDue() ? cardChoices(state.cards, isCardUnlocked, seededRandom(weekSeed() + cardsPicked()), isNew) : [];
    } else state.cardChoices = state.cards.length ? [] : cardChoices([], (id) => !cardById(id).mods.safePaidMul, rnd); // no safe to open on the Daily Route
    if (state.cardChoices.length) return setPhase('cards');
    // The board is built in update() once main has applied the shift's layout.
    boardPending = true;
    voice.say(state.mods.night ? 'night_start' : state.week && missions.hint() ? 'shift_fixed' : 'shift_start'); // also announces the board, so it plays while the board is open
    setPhase('board');
  }

  function pickCard(index: number) {
    const card = state.cardChoices[index];
    if (state.phase !== 'cards' || !card) return;
    for (const c of state.cards) voice.drop(c.line); // the first pick's remark still waiting
    state.cards = installCard(state.cards, card);
    if (state.carrying) carryCard(card.id);
    else if (state.week) setWeekCards(state.cards.map((c) => c.id));
    syncMods();
    voice.say(card.line);
    offerCards();
  }

  function hold(seconds: number, then: () => void) {
    resultHold = seconds;
    afterHold = then;
  }

  function clearHold() {
    resultHold = -1;
    afterHold = null;
  }

  // The FTUE keeps its hold: the welcome line plays over it.
  function skipResult() {
    if (state.phase === 'driving' && resultHold > 0) resultHold = 0;
  }

  function tickHold(dt: number) {
    if (resultHold < 0) return;
    resultHold -= dt;
    if (resultHold >= 0) return;
    const then = afterHold;
    clearHold();
    then?.();
  }

  function rate(stars: number) {
    state.rating = Math.min(5, Math.max(0, state.rating + (stars - state.rating) * RATING_WEIGHT));
  }

  function endShift(reason: EndReason) {
    const o = state.order;
    const unfinished = o ? { item: o.offer.item, phase: o.phase, both: state.second !== null } : null;
    voice.say(reason === 'fired' ? 're_suspended' : reason === 'towed' ? 're_towed' : 'shift_end');
    const gross = fares + tips + discoveryBonus + driftCash + cardCash;
    const rawBill = Math.round((100 - state.health) * REPAIR_PER_POINT);
    const cap = Math.max(0, Math.round(REPAIR_CAP_SHARE * gross - repairs));
    const repairBill = state.repairFree ? 0 : Math.min(Math.round(rawBill * state.mods.repairBillMul), cap);
    const total = Math.round(gross - repairs - repairBill); // may be negative
    const drift = Math.round(driftScore);
    // A continued shift is unranked: show the stored records, never overwrite them.
    const best = state.unranked ? readNum(BEST_KEY) : Math.max(readNum(BEST_KEY), total);
    const bestDrift = state.unranked ? readNum(BEST_DRIFT_KEY) : Math.max(readNum(BEST_DRIFT_KEY), drift);
    if (!state.unranked) {
      writeText(BEST_KEY, String(best));
      writeText(BEST_DRIFT_KEY, String(bestDrift));
    }
    const summary: ShiftSummary = {
      reason, deliveries: state.deliveries, cancelled, fares, tips, discoveries, discoveryBonus, repairBill,
      safeCut: runningTip.taken(), total, trusted, liesDodged, liesFollowed, best,
      driftScore: drift, bestChain, driftCash, repairs: Math.round(repairs), pedsHit, unranked: state.unranked, bestDrift,
      unfinished, rating: state.rating, stars: starsSum, city: state.city,
    };
    if (state.repairFree) summary.repairFree = true;
    else if (repairBill < rawBill) summary.repairCapped = true;
    if (cardCash > 0) summary.cardCash = cardCash;
    const rankBefore = currentRankIndex();
    // The week counts what was earned: repairs are spending, and spending does not lower it.
    if (state.daily === null) {
      summary.week = finishShift(gross, state.safe);
      summary.week.safePaid *= state.mods.safePaidMul;
      const hint = missions.hint();
      if (hint) summary.hint = hint;
      addTotals({
        weeks: summary.week.status === 'running' ? 0 : 1, deliveries: state.deliveries, caught: liesDodged, believed: liesFollowed, stolen: runningTip.taken(),
      });
    }
    summary.progress = recordShift(rankBefore);
    Object.assign(summary, bank(total + walletRepairs + (summary.week?.safePaid ?? 0)));
    if (state.daily !== null) {
      summary.daily = state.daily;
      writeJSON(DAILY_KEY, { day: state.daily, summary });
    }
    state.summary = summary;
    shiftEnded({
      reason, daily: state.daily !== null, unranked: state.unranked, earnings: total, deliveries: state.deliveries,
      liesCaught: liesDodged, liesFollowed, rating: state.rating, week: summary.week,
    });
    state.pendingEnd = null;
    resumeAfterContinue = null;
    clearOrder();
    emit({ type: 'shiftEnd', reason });
    setPhase('shiftEnd');
  }

  // The week's own screen, after the slip of its last shift. Everything it shows is already banked and saved.
  function closeWeek() {
    const status = state.summary?.week?.status;
    if (state.phase !== 'shiftEnd' || !status || status === 'running') return;
    setPhase('week');
    voice.flush();
    voice.say(status === 'reached' ? 'week_reached' : 'week_missed');
  }

  // After the week that made the courier independent, and from the title for whoever wants to see it again. Nothing hangs
  // on it: the week is banked, and the next one starts the same with or without it.
  function startFinale() {
    if (weekRank() < MAX_RANK || (state.phase !== 'week' && state.phase !== 'title')) return;
    const replay = !finaleDue();
    const { spawn, scene } = finalePlace({ x: carX, z: carZ, heading: carHeading });
    dropUpdates();
    clearOrder();
    state.health = 100; // no smoking wreck in the last picture
    state.clock01 = FINALE_CLOCK;
    placeCar(spawn);
    setPhase('finale');
    state.cutscene = { scene };
    cutsceneT = 0;
    cutsceneResume = (skipped) => {
      voice.flush();
      finaleSeen(skipped, cutsceneT, replay);
      finalePlayed();
    };
    emit({ type: 'cutscene', req: state.cutscene });
  }

  // Back on the road where the shift stopped: the order (if any) and a pending result hold are untouched.
  const backToDriving = () => setPhase('driving');

  // A lost life offers the one continue per shift; `resume` is where play goes on if it is accepted.
  function failOrContinue(reason: 'fired' | 'towed', resume: () => void) {
    if (state.continueUsed || state.daily !== null) return endShift(reason); // the daily has no continue
    state.pendingEnd = reason;
    resumeAfterContinue = resume;
    voice.sayText(CONTINUE_LINE, { mood: 'sarcastic', emoji: '🔁❓', critical: true });
    setPhase('continue');
  }

  // Ends the shift (or offers a continue) if a life ran out or the day is over; true if play stopped.
  function checkEnd(resume: () => void = backToDriving): boolean {
    const lost = state.rating < FIRE_RATING ? 'fired' : state.health <= 0 ? 'towed' : null;
    if (state.clock01 >= 1) endShift(lost ?? 'time'); // nothing left to continue
    else if (lost) failOrContinue(lost, resume);
    else return false;
    return true;
  }

  function acceptContinue() {
    const resume = resumeAfterContinue;
    if (state.phase !== 'continue' || !resume || state.daily !== null) return;
    // Restore whichever life is out, so a double failure can't end the shift right after the continue.
    if (state.health <= 0 || state.pendingEnd === 'towed') state.health = Math.max(state.health, CONTINUE_HEALTH);
    if (state.rating < FIRE_RATING || state.pendingEnd === 'fired') state.rating = Math.max(state.rating, CONTINUE_RATING);
    state.continueUsed = true;
    state.unranked = true;
    state.pendingEnd = null;
    resumeAfterContinue = null;
    voice.flush(); // the continue prompt (and anything queued behind it) is over
    emit({ type: 'respawn' });
    resume();
  }

  function declineContinue() {
    if (state.phase !== 'continue' || !state.pendingEnd) return;
    voice.flush();
    endShift(state.pendingEnd);
  }

  function sayPickedUp(order: ActiveOrder) {
    // Some names end in a dot ("Kardeşler Apt.") and the line ends in one too.
    voice.say('re_picked_up', { params: { name: tx(order.offer.dropoff.name).replace(/\.$/, '') }, valid: () => state.order === order, ctx: rideCtx(order) });
  }

  function pickUp(order: ActiveOrder) {
    order.phase = 'toDropoff';
    legClock = 0;
    emit({ type: 'pickedUp', ride: rideCtx(order).ride });
    if (state.second) return; // the next update goes on to nextStop(), once everyone has seen this one aboard
    // Lines about this order are moot once it is delivered or cancelled.
    const valid = () => state.order === order;
    // Not in the FTUE: its scripted lie is the next junction, a few seconds away, and this line could hold it until
    // the junction had been passed.
    if (state.phase !== 'ftue') sayPickedUp(order);
    if (state.phase === 'driving' && order.offer.twist === 'phone_dead') {
      voice.say('re_phone_dead', { valid });
      syncMods();
    }
    if (state.phase === 'driving' && state.mods.sponsored) viaSponsor(order, order.offer.dropoff);
    setTarget(order.offer.dropoff, 'dropoff');
    if (state.phase === 'driving') missions.onPickedUp(order);
  }

  function complete(order: ActiveOrder, ftue = false): DeliveryResult {
    runningTip.settleLoad(order);
    let result = deliver(order);
    // The FTUE is not timed and teaches by lying: "You're hired!" always comes with a clean result.
    if (ftue) {
      const o = order.offer;
      result = { ...result, stars: 5, late: false, lateBy: 0, fare: o.baseFare, tip: o.tipStart, condition: 100 };
    }
    if (state.second) emit({ type: 'delivered', result, more: true });
    else {
      if (pairBonus > 0) result = { ...result, pair: pairBonus };
      emit({ type: 'delivered', result });
    }
    clearOrder();
    return result;
  }

  function finishDelivery(order: ActiveOrder) {
    const other = state.second;
    const result = complete(order);
    const door = missions.doorMoment(order, result, rnd);
    if (door) emit({ type: 'door', moment: door });
    missions.onDelivered(order.offer, result);
    const fare = result.fare + (result.pair ?? 0);
    fares += fare;
    tips += result.tip;
    state.money += fare + result.tip;
    if (state.lastOrder && !other) { // of two at once, the second door is the last one
      state.lastOrder = false;
      cardPays('p_last', Math.round((result.fare + result.tip) * (state.mods.lastOrderMul - 1)));
    }
    rate(result.stars);
    const line = result.load?.soul === 'fish' ? 'load_fish_bye' : result.arrived === 'mess' ? 're_mess' : result.stars >= 5 ? 're_five_star' : result.stars === 2 ? 're_two_star' : result.stars <= 1 ? 're_one_star'
      : result.tip > 0 && !result.late ? 're_tip' : null;
    if (other) voice.say('two_first', { valid: () => state.order === other });
    else if (result.pair && result.stars >= 4) voice.say('two_done');
    else if (line) voice.say(line, { ctx: rideCtx(order) });
    starsSum += result.stars;
    state.deliveries++;
    firstTime('first_delivery');
    if (other) return goOn(other);
    syncMods();
    if (!checkEnd(toBoard)) hold(RESULT_HOLD, toBoard);
  }

  // `scene`: the arrival cutscene already showed the customer, so no door moment.
  function finishFtue(order: ActiveOrder, scene = false) {
    const result = complete(order, true);
    const door = scene ? null : missions.doorMoment(order, result, rnd);
    if (door) emit({ type: 'door', moment: door });
    voice.say('ftue_hired');
    writeText(FTUE_KEY, '1');
    tutorialDone();
    if (ftuePaid) bank(FTUE_PAY);
    hold(FTUE_RESULT_HOLD, toTitle);
  }

  // riderOut: the passenger ran out of patience. A bad word in the reviews, not a lost life.
  function cancelOrder(riderOut = false) {
    const o = state.order;
    if (!o || !target) return;
    const other = state.second;
    missions.onCancelled(o.offer);
    const left = routeLeg(graph, here(), target).length + (o.phase === 'toPickup' ? graph.placeDist(o.offer.pickup, o.offer.dropoff) : 0);
    const pay = calledOffFare(o.offer, left);
    fares += pay;
    state.money += pay;
    cancelled++;
    voice.flush(); // chatter and calls about this order are moot now
    if (riderOut) state.rating = Math.max(Math.min(state.rating, FIRE_RATING), state.rating - RIDER_OUT_RATING);
    else {
      voice.say('re_cancel', { ctx: rideCtx(o) });
      rate(CANCEL_STARS);
    }
    clearOrder();
    emit({ type: 'cancelled', pay, fled: riderOut, more: other !== null });
    if (other) {
      pairBonus = 0;
      return goOn(other);
    }
    syncMods();
    if (!checkEnd(toBoard)) hold(RESULT_HOLD, toBoard);
  }

  // At the curb, or anywhere across the street from it: on a wide street the opposite lane is over ZONE_RADIUS away
  // while the navigator already says 0 m.
  function inZone(car: CarSample, p: Place): boolean {
    if (car.speed >= ZONE_MAX_SPEED) return false;
    if (Math.hypot(car.x - p.x, car.z - p.z) < ZONE_RADIUS) return true;
    const mid = graph.sample(p.edge, p.t, 0, street);
    const dx = car.x - mid.x;
    const dz = car.z - mid.z;
    return Math.abs(dx * mid.dirX + dz * mid.dirZ) < ZONE_RADIUS && Math.abs(dx * mid.dirZ - dz * mid.dirX) < graph.edges[p.edge].width / 2;
  }

  // Patience ran out: they say so, and get out as soon as the car lets them (or the door comes first). True once out.
  function riderLeaves(order: ActiveOrder, car: CarSample, dt: number): boolean {
    order.leaving = (order.leaving ?? 0) + dt;
    if (order.leaving < RIDER_OUT_SAID || (car.speed > RIDER_OUT_SPEED && order.leaving < RIDER_OUT_WAIT)) return false;
    emit({ type: 'riderOut' });
    const out = () => cancelOrder(true);
    if (!playCutscene(() => riderOutScene(order.offer.item.passenger!), order.offer, out)) out();
    return true;
  }

  function updateOrder(dt: number, car: CarSample, ftue: boolean) {
    if (state.second && stops.length > 2 && state.order?.phase === 'toDropoff') nextStop(); // just picked up, a pickup or both doors still to go
    const order = state.order;
    if (!order) return;
    order.elapsed += dt;
    // The other parcel lies safe in the back: only the one on the strip, the next to be delivered, can be damaged.
    if (state.second) state.second.elapsed += dt;
    order.doorWait = undefined;
    legClock += dt;
    if (!ftue) runningTip.update(order, dt);
    if (order.phase === 'toDropoff') {
      const before = order.packageHealth;
      const beat = updatePackage(order, car, dt, state.mods);
      insureT -= dt;
      if (beat && order.load) {
        emit({ type: 'load', beat });
        if (beat.lost > 0) felt('p_box');
        if (beat.lost > 0 && insureT <= 0 && !ftue) runningTip.loadHit(lossLira(order.load, beat.lost), lossWhy(order.load, beat.lost));
      } else if (insureT > 0 && order.packageHealth < before) {
        const loss = Math.min(before - order.packageHealth, insureLeft);
        if (before - order.packageHealth > loss && !order.insured) voice.say('re_insured', { valid: () => state.order === order, ctx: rideCtx(order) });
        order.insured = true;
        insureLeft -= loss;
        order.packageHealth = Math.max(1, before - loss);
      }
    }
    if (!ftue && order.offer.package === 'passenger' && (order.packageHealth <= 0 || order.leaving !== undefined)) {
      if (!mayLeave(order.offer)) order.packageHealth = SULK;
      else if (riderLeaves(order, car, dt)) return;
    }

    if (ftue && order.phase === 'toPickup' && !ftuePickupSaid) {
      if (Math.hypot(car.x - order.offer.pickup.x, car.z - order.offer.pickup.z) < FTUE_PICKUP_HINT_DIST) {
        ftuePickupSaid = true;
        voice.say('ftue_pickup');
      }
    }

    if (!ftue) {
      if (!lateSaid && isLate(order)) {
        lateSaid = true;
        felt('p_haggle');
        if (!state.mods.phoneDead) voice.say('re_late', { valid: () => state.order === order, ctx: rideCtx(order) });
      }
      if (shouldCancel(order) || missions.deadlinePassed(order)) return cancelOrder();
      if (order.offer.twist === 'ex' && !order.twistDone && order.phase === 'toDropoff' && legClock > EX_DELAY) exTwist(order);
      missions.tick(order, car, dt);
    }

    if (order.phase === 'toPickup') {
      const scene = () => (ftue ? missions.ftueScene('pickup') : missions.pickupScene(order));
      if (inZone(car, order.offer.pickup) && !playCutscene(scene, order.offer, () => pickUp(order))) pickUp(order);
    } else if (inZone(car, order.offer.dropoff)) {
      // Twists (basket, horn, bread) may hold the delivery at the door.
      const arrive = (step: number) => {
        if (state.order !== order) return;
        order.doorWait = missions.holdAtDoor(order, car, step);
        if (!order.doorWait) finishDelivery(order);
      };
      if (ftue) {
        if (!playCutscene(() => missions.ftueScene('arrival'), order.offer, () => finishFtue(order, true))) finishFtue(order);
      } else if (order.offer.twist === 'chain' && !order.twistDone) {
        redirect(order, order.offer.pickup, pickOne(TWIST_LINES.chain), 're_chain');
      } else if (!playCutscene(() => missions.arrivalScene(order), order.offer, () => arrive(0))) arrive(dt);
    }
  }

  function resetShiftState() {
    state.pausedFrom = null;
    state.clock01 = 0;
    state.clockText = clockText(0);
    state.money = 0;
    state.spent = 0;
    state.rating = RATING_START;
    state.health = 100;
    state.deliveries = 0;
    state.safe = 0;
    state.week = null;
    state.order = null;
    state.second = null;
    stops = [];
    state.offers = [];
    state.pair = null;
    state.activeUpdates = [];
    state.cards = [];
    state.cardChoices = [];
    state.carrying = false;
    state.sponsor = null;
    state.lastOrder = false;
    state.mods = { ...BASE_MODIFIERS };
    state.summary = null;
    state.continueUsed = false;
    state.unranked = false;
    state.pendingEnd = null;
    state.daily = null;
    state.repairFree = false;
    rnd = rand;
    resumeAfterContinue = null;
    driftScore = bestChain = driftCash = repairs = walletRepairs = walletDue = pedsHit = starsSum = 0;
    penaltyCooldown = repairPending = repairClock = 0;
    cancelled = fares = tips = cardCash = discoveries = discoveryBonus = 0;
    trusted = liesDodged = liesFollowed = 0;
    eveningSaid = lateSaid = comboSaid = lastCalled = false;
    state.locked = null;
    state.cutscene = null;
    cutsceneResume = null;
    fareRaise = 1;
    insureT = 0;
    runningTip.resetShift();
    missions.resetShift();
    boardPending = false;
    resetLineMemory();
    clearHold();
    emit({ type: 'mods', mods: state.mods });
  }

  function startFtue() {
    firstTime('tutorial_start');
    resetShiftState();
    const f = graph.ftue;
    ftuePickupSaid = false;
    ftueHintTimer = -1;
    ftueHintDone = false;
    ftuePaid = readText(FTUE_KEY) === null;
    emitLayout(FTUE_SEED); // the scripted lie needs the FTUE layout's fake street
    placeCar(f.spawn);
    const doner = ITEMS.find((i) => i.id === 'doner')!;
    const offer = buildOffer(
      graph, here(), doner, placeById(f.pickup), placeById(f.dropoff), false, state.mods,
    );
    emit({
      type: 'navScript',
      script: { firstLine: 'ftue_1', forced: { node: f.lieNode, exit: f.lieExit, line: { left: 'ftue_2_left', right: 'ftue_2_right' } }, fakeHitLine: 'ftue_3' },
    });
    setPhase('ftue');
    activate(startOrder(offer));
  }

  function startShift() {
    clearOrder();
    clearHold();
    resetShiftState();
    placeCar(graph.spawn);
    setPhase('city');
  }

  function pickCity(id: CityId) {
    if (state.phase !== 'city' || !cityById(id).open) return;
    setLastCity(id);
    state.city = id;
    startRun(null);
  }

  function dailyStatus(): DailyStatus {
    const day = dailyNumber();
    const stored = readDaily();
    const played = stored?.day === day;
    return { day, played, summary: played ? stored?.summary : undefined };
  }

  function startDaily() {
    const status = dailyStatus();
    if (status.played) {
      // One attempt a day: show what it scored (an abandoned attempt has no summary and just goes back to the title).
      clearOrder();
      clearHold();
      if (!status.summary) return toTitle();
      state.summary = { ...status.summary, wallet: undefined, forgiven: undefined, progress: undefined }; // as they were that evening
      setPhase('shiftEnd');
      return;
    }
    writeJSON(DAILY_KEY, { day: status.day }); // the attempt counts from the start: no quit-and-retry
    state.city = 'istanbul';
    startRun(status.day);
  }

  function startRun(daily: number | null) {
    resetShiftState();
    state.daily = daily;
    if (daily === null) {
      state.week = weekView();
      state.safe = savedSafe();
      fareRaise = payRaise();
      syncMods(); // the rank's powers
    }
    state.repairFree = careerShifts() === 0;
    setRookieTimeScale(daily === null ? rookieTimeMul() : 1);
    rnd = daily === null ? rand : seededRandom(daily);
    resetOrderMemory(); // board variety must not depend on earlier runs (daily determinism)
    clearOrder();
    const seed = daily === null ? weekSeed() : layoutSeed(rnd); // the closed roads stay the same for a week
    emit({ type: 'layout', seed, daily: daily !== null, opening: state.week?.week === 1 });
    layoutInFlight = true;
    placeCar(isOpening() ? openingSpawn(graph) : graph.spawn);
    shiftStarted(
      { daily: daily !== null, city: state.city, vehicle: activeVehicleId() },
      state.week,
      () => ({ deliveries: state.deliveries, earnings: Math.round(state.money) }),
    );
    openDay();
  }

  function startFree(spawn = graph.spawn) {
    clearOrder();
    resetShiftState(); // the last shift's wreck and cards stay behind
    emitLayout(layoutSeed(rand));
    placeCar(spawn);
    setPhase('free');
  }

  function toTitle() {
    shiftLeft(); // no-op unless a shift is still running (quit from the pause menu)
    dropUpdates();
    clearOrder();
    clearHold();
    state.pausedFrom = null;
    state.health = 100; // no smoking wreck behind the menu
    setPhase('title');
  }

  function leaveBoard() {
    state.offers = [];
    state.pair = null;
    state.locked = null;
    voice.drop('shift_start');
    voice.drop('shift_fixed');
    voice.drop('night_start');
    for (const c of state.cards) voice.drop(c.line);
    emit({ type: 'doorClear' });
    setPhase('driving');
  }

  // No twists on two at once: the round is as agreed on the board.
  function pickPair() {
    const { pair } = state;
    if (state.phase !== 'board' || !pair) return;
    leaveBoard();
    missions.startPair();
    const orders = pair.orders.map(startOrder);
    const round = pair.stops.map((i) => orders[i]);
    stops = round;
    state.second = round[1];
    activate(round[0]);
    pairBonus = pair.bonus;
    voice.say('two_taken', { valid: () => state.second !== null });
  }

  function pickOffer(index: number) {
    const offer = state.offers[index];
    if (state.phase !== 'board' || !offer) return;
    leaveBoard();
    const order = startOrder({ ...offer, twist: missions.rollTwist(offer, rnd) });
    activate(order);
    if (offer.mission) syncMods();
    if (state.deliveries === 0) for (const id of ['p_local', 'p_ezber'] as const) felt(id);
    if (state.lastOrder) felt('p_last');
    // The accept lines (re_regular, a job's phone call) come after an accept scene, not cut by it.
    const accepted = () => missions.onAccept(offer);
    if (!playCutscene(() => missions.acceptScene(order.offer), order.offer, accepted)) accepted();
  }

  function setPaused(p: boolean) {
    if (p && (state.phase === 'ftue' || state.phase === 'driving' || state.phase === 'free')) {
      state.pausedFrom = state.phase;
      setPhase('paused');
    } else if (!p && state.phase === 'paused' && state.pausedFrom) {
      const back = state.pausedFrom;
      state.pausedFrom = null;
      setPhase(back);
    }
  }

  function update(dt: number, car: CarSample) {
    if (boardPending && !layoutInFlight && state.phase === 'board') {
      boardPending = false;
      toBoard();
    }
    const phase = state.phase;
    if (phase === 'finale') {
      if (state.cutscene) cutsceneClock(dt);
      return;
    }
    if (phase !== 'ftue' && phase !== 'driving' && phase !== 'free') return;
    carX = car.x;
    carZ = car.z;
    carHeading = car.heading;
    if (phase === 'free') return;
    if (state.cutscene) return cutsceneClock(dt);

    if (phase === 'ftue') {
      if (ftueHintTimer >= 0) {
        ftueHintTimer -= dt;
        if (ftueHintTimer < 0) voice.say('ftue_hint_tells');
      }
      updateOrder(dt, car, true);
      tickHold(dt);
      return;
    }

    penaltyCooldown -= dt;
    repairClock -= dt;
    if (repairPending > 0 && repairClock <= 0) flushRepair();
    state.clock01 = Math.min(1, state.clock01 + dt / SHIFT_SECONDS);
    state.clockText = clockText(state.clock01, state.mods.night);
    if (!eveningSaid && state.clock01 >= EVENING_AT) {
      eveningSaid = true;
      voice.say(state.mods.night ? 'night_late' : state.rating < EVENING_LOW_RATING ? 'shift_evening_low' : 'shift_evening');
    }
    if (!lastCalled && state.mods.lastOrderMul > 1 && state.clock01 >= LAST_ORDER_AT) {
      lastCalled = state.lastOrder = true;
      if (state.order && !state.second) felt('p_last');
    }
    updateOrder(dt, car, false);
    if (state.phase === 'driving' && !checkEnd()) tickHold(dt);
  }

  function onNavEvent(e: NavEvent) {
    const phase = state.phase;
    if (phase !== 'ftue' && phase !== 'driving') return;
    const order = phase === 'driving' ? state.order : null; // the tutorial's tip stands still
    if (e.type === 'decision') {
      if (e.bend) return;
      if (e.outcome === 'followTruth') trusted++;
      else if (e.outcome === 'dodgeLie') liesDodged++;
      else if (e.outcome === 'followLie') liesFollowed++;
      if (!order) return;
      runningTip.decision(order, e, here());
      if (order.tip >= COMBO_AT && !comboSaid) {
        comboSaid = true;
        voice.say('re_combo');
      }
    } else if (e.type === 'command') runningTip.called(e.command);
    else if (e.type === 'insider') {
      if (e.card) felt('p_buddy');
    } else if (e.type === 'lieExposed') {
      // The wrong door has no junction decision. Seen through, it is known only once the order is paid: straight to cash.
      if (e.kind === 'door' && !e.caught && order) {
        liesFollowed++;
        runningTip.believed(order);
      } else if (e.kind === 'door' && e.caught && phase === 'driving') {
        liesDodged++;
        const back = runningTip.fromSafe(Infinity);
        tips += back;
        state.money += back;
        emit({ type: 'tip', value: 0, delta: 0, reason: 'dodge' }); // names the catch, as at a junction
      }
      if (phase === 'driving') discover('malfunction', e.kind === 'door' ? 'lie_wrong_door' : `lie_${e.kind}`);
    } else if (e.type === 'fakeRoadHit') {
      if (phase === 'ftue') {
        if (!ftueHintDone) {
          ftueHintDone = true;
          ftueHintTimer = FTUE_TELL_HINT_DELAY;
        }
      } else {
        if (e.followed && state.order?.phase === 'toDropoff') {
          insureT = INSURE_WINDOW;
          insureLeft = INSURE_MAX_LOSS;
          runningTip.forgiveLoad(state.order);
        }
        if (e.first) cardPays('p_walls', state.mods.wallPay);
        if (!e.first || !e.followed) return;
        discover('malfunction', 'fake_street');
        discoveries++;
        discoveryBonus += DISCOVERY_BONUS;
        state.money += DISCOVERY_BONUS;
        emit({ type: 'money', amount: DISCOVERY_BONUS, reason: 'discovery' });
      }
    }
  }

  function applyDamage(points: number) {
    if (state.phase !== 'driving' || points <= 0) return;
    state.health = Math.max(0, state.health - points);
    if (points >= FELT_CAR) felt('p_kasko');
  }

  function adjustTip(delta: number, reason: TipReason = 'passenger') {
    const order = state.order;
    if (state.phase !== 'driving' || !order) return;
    if (delta < 0 && insureT > 0) return; // her closed road just took her cut: one event, one loss
    const moved = runningTip.move(order, delta, reason);
    if (reason === 'passenger') order.passengerTip += moved;
    if (reason === 'passenger' && moved > 0 && order.offer.package === 'passenger') felt('p_sweet');
  }

  function nearMiss() {
    if (state.phase !== 'driving' || !state.order || nearMisses >= NEAR_MISS_MAX) return;
    nearMisses++;
    cardPays('p_weaver', state.mods.nearMissPay);
  }

  function penalty(reason: 'pedestrian') {
    if (state.phase !== 'driving' || state.cutscene || penaltyCooldown > 0) return;
    penaltyCooldown = PED_PENALTY_COOLDOWN;
    state.rating = Math.max(0, state.rating - PED_RATING_PENALTY);
    pedsHit++;
    emit({ type: 'penalty', amount: PED_RATING_PENALTY, reason });
    if (rand() < PED_LINE_CHANCE) voice.sayText(pickFrom('ped_hit', PED_LINES, rand), { mood: 'passive_aggressive', emoji: '🚶💥⭐' });
    checkEnd();
  }

  function addDrift(points: number, chain: number) {
    if (state.phase !== 'driving' || points <= 0) return;
    driftScore += points;
    bestChain = Math.max(bestChain, chain);
    missions.onDrift(state.order, points, carX, carZ);
    const cash = Math.round((points / 1000) * DRIFT_CASH_PER_1000 * state.mods.driftCashMul);
    if (cash <= 0) return;
    driftCash += cash;
    state.money += cash;
    emit({ type: 'money', amount: cash, reason: 'drift' });
    const extra = Math.round(cash * (1 - 1 / state.mods.driftCashMul));
    if (extra > 0) for (const id of ['p_sahin', 'p_dede'] as const) felt(id, extra);
  }

  function flushRepair() {
    const due = Math.min(Math.round(walletDue), walletBalance());
    if (spend(due)) walletRepairs += due;
    walletDue = 0;
    emit({ type: 'money', amount: -Math.round(repairPending), reason: 'repair' });
    repairPending = 0;
    repairClock = REPAIR_EVENT_EVERY;
  }

  function repair(points: number, cost: number) {
    if (state.phase !== 'driving' || points <= 0) return;
    state.health = Math.min(100, state.health + points);
    felt('p_sanayi');
    // Today's takings pay first; the rest comes out of the wallet (the mechanic checks it can). A shift that ends
    // before the wallet's share is taken settles it with the payout.
    const fromShift = Math.min(cost, Math.max(0, state.money));
    walletDue += cost - fromShift;
    state.money -= fromShift;
    state.spent += fromShift;
    repairs += cost;
    repairPending += cost;
    if (repairClock <= 0) flushRepair();
  }

  function honk() {
    const o = state.order;
    if (state.phase === 'driving' && o && !state.cutscene) missions.honk(o, carX, carZ);
  }

  function drain(): ShiftEvent[] {
    const out = events;
    events = [];
    layoutInFlight = false; // main applies everything drained, the layout included, before the next update
    return out;
  }

  return {
    state, startFtue, startShift, pickCity, startFree, startDaily, dailyStatus, toTitle, pickOffer, pickPair, closeUpdate, pickCard, nearMiss, setPaused, update, onNavEvent, applyDamage,
    acceptContinue, declineContinue, closeWeek, startFinale, adjustTip, penalty, addDrift, repair, honk, skipResult, cutsceneDone, drain,
  };
}
