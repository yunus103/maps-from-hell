import { BASE_MODIFIERS } from './types';
import type {
  ActiveOrder, CarSample, DailyStatus, DeliveryResult, EdgeSample, EndReason, GamePhase, L10n, LineCtx, LineId, NavEvent, NavKept, OrderOffer, Place, RoadGraph,
  SavedRun, Shift, ShiftEvent, ShiftState, ShiftSummary, Spawn, Speaker, TargetKind, TipReason, UpdateId, Voice,
} from './types';
import {
  EXPECTED_SPEED, ITEMS, setRookieTimeScale, buildOffer, calledOffFare, carPos, boardMemory, deliver, distanceFare, isLate, legSeconds, recallBoards, resetOrderMemory, routeLeg,
  shouldCancel, skipOfferIds, startOrder, updatePackage,
} from './orders';
import { lossLira, lossWhy } from './loads';
import { findPair, noteTaste, withPair, withTaste } from './double';
import { createTip } from './tip';
import { createShiftLog } from './shiftLog';
import { createWatchers } from './watchers';
import { NEAR_MISS_PAY, driftPay, styleRoom } from './stylePay';
import { activeVehicle, carries, partsPay } from './vehicles';
import { BET_PAY, MAX_RANK, finishShift, payRaise, savedSafe, weekRank, weekSeed, weekView } from './week';
import { cardDue, cardsPicked, carryCard, finaleDue, finalePlayed, lastWeekCards, seenUpdates, setWeekCards, setWeekUpdates, updateDue, weekCards, weekUpdates } from './week';
import { addTotals } from './totals';
import { cardById, cardChoices, cardsById, combineUpdates, installCard, nextUpdate } from './updates';
import { openingBoard, openingSpawn } from './firstShift';
import { nextStart, takeStart } from './startSpots';
import { tx } from './lang';
import { resetLineMemory } from './lines';
import { pickFrom } from './lineBag';
import { TWIST_LINES } from './customers';
import { FTUE_SEED } from '../world/roadGraph';
import { activeVehicleId, bank, endLoan, loanVehicle, loanedVehicle, selectVehicle, spend, walletBalance } from './economy';
import { cityById, type CityId } from './cities';
import { cardRankIndex, anyShifts, careerShifts, currentRankIndex, discover, isCardUnlocked, rankPowers, recordShift, rookieTimeMul, setLastCity } from './progression';
import { fit, isNumber, readNumber, readRecord, readText, writeJSON, writeText } from '../storage';
import { RUN_VERSION, dropRun, hasRun, readRun, revived, sameNumbers, sum as checksum, writeRun, type RunSlot } from './runSave';
import { createMissionDirector } from './missions/director';
import { jobWaypoints, keepWaypoints } from './missions/vehicleJobs';
import { riderOutScene } from './missions/moments';
import { mayLeave, SULK } from './patience';
import type { CutsceneDef, CutsceneRequest } from './missions/contract';
import { finalePlace } from './missions/finale';
import { dailyNumber, dailyTheme, dailyUpdates } from './dailyProgramme';
import { CLASSIC_HOURS, DUSK_HOUR, NIGHT_HOURS, SUNSET_HOUR, careerHours, dailyHours, hourAt, hourText } from './dayHours';
import { PLAN_CHANGED_EMOJI, brokenPlan, planWord } from './planChange';
import { finaleSeen, firstTime, shiftClosing, shiftEnded, shiftGivenUp, shiftLeft, shiftResumed, shiftStarted, shiftTrace, tutorialDone } from './telemetry';
import { cheatMods, onUnlockChange } from './unlocks';

const SHIFT_SECONDS = 600;
export const secondsLeft = (clock01: number): number => (1 - clock01) * SHIFT_SECONDS; // of the working day
export const OVERTIME = 90; // s to hand over what is aboard when the day ends; one stretch, however many doors
const FIT_SPEED = 10; // m/s: an order longer than this pace covers in what is left of the day will not make it
const LAST_BOARD = 45; // s left: too late for another pickup, the shift ends on the delivery just made
// What the day leaves an order: picked up before it ends, handed over before the overtime does.
export function dayRoom(o: OrderOffer, clock01: number): { time: number; fits: boolean } {
  const left = secondsLeft(clock01);
  return {
    time: Math.min(o.expectedTime, left + OVERTIME),
    fits: (o.pickupLength ?? 0) <= FIT_SPEED * left && o.routeLength <= FIT_SPEED * (left + OVERTIME),
  };
}
const SAVE_EVERY = 5; // s of driving between two snapshots of the shift, besides those at every stop and pause
const SPOT_PAY = 25; // ₺ for the first pass by a landmark
export const FTUE_PAY = 150; // ₺ banked once, the first time the tutorial is completed: its delivery and, up to this sum, the hiring advance
const SUNRISE_HOUR = 29.5; // the end of a night shift
const SMALL_HOUR = 23.25; // YOLDAŞ wonders who is still ordering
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
const LAST_RESULT_HOLD = 3; // the day's last receipt: the shift ends on it, not on the slip that follows
const FTUE_RESULT_HOLD = 4;
const CONTINUE_HEALTH = 50; // continue restores the car to at least this
const CONTINUE_RATING = 3.5; // ...or the rating to at least this
const PED_RATING_PENALTY = 0.05; // owner, Dec 15 2026: hitting people should sting, not end the shift (was 0.2)
const PED_PENALTY_COOLDOWN = 2; // s
const PED_LINE_CHANCE = 0.5;
const REPAIR_EVENT_EVERY = 1; // s: mechanic spending is reported at most once per second
const CUTSCENE_TIMEOUT = 30; // s: resume on our own if the view never calls cutsceneDone() (the view caps a scene at ~26 s)

const FTUE_KEY = 'mfh.ftue.v1';
const BEST_KEY = 'mfh.best';
const BEST_DRIFT_KEY = 'mfh.bestDrift';

const layoutSeed = (rand: () => number) => 1 + Math.floor(rand() * 0x7ffffffe); // never FTUE_SEED (0)

// Daily Route: the same seeded run in the same loaned vehicle for everyone on a UTC day (dailyProgramme.ts), one attempt each.
const DAILY_KEY = 'mfh.daily';

// mulberry32: small, fast, good enough for gameplay rolls. A new one seeded with state() goes on where this one is.
export type SeededRandom = (() => number) & { state(): number };
export function seededRandom(seed: number): SeededRandom {
  let a = seed >>> 0;
  const next = () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return Object.assign(next, { state: () => a });
}

// What the slip and the shared picture count with.
const SLIP_NUMBERS = {
  deliveries: 0, cancelled: 0, fares: 0, tips: 0, discoveries: 0, discoveryBonus: 0, repairBill: 0, total: 0, trusted: 0, liesDodged: 0,
  liesFollowed: 0, best: 0, driftScore: 0, bestChain: 0, driftCash: 0, repairs: 0, pedsHit: 0, bestDrift: 0, rating: 0,
};
// The result as it was written, or without its details where that cannot be told (an older build's, a damaged one).
function readDaily(): { day: number; summary?: ShiftSummary } {
  const v = readRecord(DAILY_KEY, { day: 0, summary: null as ShiftSummary | null, sum: '' });
  if (!v.summary || v.sum === checksum(JSON.stringify(v.summary))) return { day: v.day, summary: v.summary ?? undefined };
  if (!sameNumbers(v.summary, SLIP_NUMBERS)) return { day: v.day };
  const { reason, streak, unranked } = v.summary;
  return { day: v.day, summary: { ...fit(v.summary, SLIP_NUMBERS), reason, unranked, unfinished: null, daily: v.day, ...(isNumber(streak) && { streak }) } };
}
const writeDaily = (day: number, summary: ShiftSummary) => writeJSON(DAILY_KEY, { day, summary, sum: checksum(JSON.stringify(summary)) });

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
  return readText(FTUE_KEY) === null && !anyShifts() && !hasRun('career'); // whoever quit it and worked a shift knows the job
}

// A passenger ride hears no package or food wording (lines.ts fits()).
const rideCtx = (o: ActiveOrder): LineCtx => ({ ride: o.offer.package === 'passenger' });

export function createShift(graph: RoadGraph, voice: Voice, rand: () => number = Math.random): Shift {
  let rnd = rand; // the daily run swaps in its seeded stream
  const state: ShiftState = {
    phase: 'title',
    pausedFrom: null,
    city: 'istanbul',
    clock01: 0,
    hours: CLASSIC_HOURS,
    clockText: hourText(CLASSIC_HOURS.start),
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
    overtime: null,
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
  const log = createShiftLog(graph, state, (lie) => emit({ type: 'lieEnded', lie }));

  // Per-shift tallies for the summary.
  let cancelled = 0;
  let fares = 0;
  let tips = 0;
  let cardCash = 0; // ₺ the courier's cards paid
  let discoveries = 0;
  let discoveryBonus = 0;
  let bonusCash = 0; // ₺ the watchers paid
  let trusted = 0;
  let liesDodged = 0;
  let liesFollowed = 0;
  let driftScore = 0;
  let bestChain = 0;
  let driftCash = 0; // ₺, near misses included
  let spotCash = 0; // ₺ for landmarks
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
  let smallSaid = false;
  let lateSaid = false;
  let comboSaid = false;
  let lastCalled = false; // the last order has been announced
  let feltNow = new Set<UpdateId>(); // cards that already said they helped on this order
  let nearMisses = 0; // paid on this order
  let stylePaid = 0; // ₺ this order has paid for drifts and near misses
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
  let layout = 0; // the run's closed roads
  let dailyRnd: SeededRandom | null = null;
  let saveIn = SAVE_EVERY; // s of driving until the next snapshot
  let returning: Job | null = null; // the order of a shift taken up again, until the first frame on the road

  const street: EdgeSample = { x: 0, y: 0, z: 0, dirX: 0, dirZ: 0 }; // inZone's scratch

  const emit = (e: ShiftEvent) => {
    log.event(e);
    events.push(e);
    for (const w of watchers) w.event?.(e);
  };
  const watchers = createWatchers({
    graph, state, voice, rand: () => rnd(), emit,
    pay(amount) {
      if (state.phase !== 'driving' || amount <= 0) return;
      bonusCash += amount;
      state.money += amount;
      emit({ type: 'money', amount, reason: 'bonus' });
    },
  });
  const placeById = (id: number): Place => graph.places.find((p) => p.id === id)!;

  function setPhase(phase: GamePhase) {
    state.phase = phase;
    if (phase !== 'driving') saveRun();
    emit({ type: 'phase', phase });
  }

  function setTarget(place: Place | null, kind: TargetKind | null) {
    runningTip.leg(place, here());
    target = place;
    targetKind = kind;
    saveIn = 0; // picked up, delivered, called off, sent elsewhere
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
  const fareMul = () => (state.daily === null ? fareRaise * partsPay() : dailyTheme(state.daily).pay);
  const runningTip = createTip(graph, state, emit, felt);
  let target: Place | null = null; // where the shift sends the car now
  let targetKind: TargetKind | null = null;

  const missions = createMissionDirector(graph, () => rnd(), {
    voice, customerSpeaker, setTarget, inZone, emit, adjustTip: (delta) => adjustTip(delta, 'job'),
    current: () => state.order, daily: () => state.daily !== null, clock01: () => state.clock01, here: () => here(),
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
    const cheats = state.daily === null ? cheatMods() : {}; // everybody drives the same Daily Route
    state.mods = missions.withOrderMods({ ...mods, ...cheats, minimap, phoneDead }, o?.offer);
    emit({ type: 'mods', mods: state.mods });
  }
  onUnlockChange(() => state.week && syncMods()); // in the middle of a shift

  function customerSpeaker(offer: OrderOffer): Speaker {
    const name = offer.customer ?? { en: 'Customer', tr: 'Müşteri' };
    return { kind: 'customer', label: { en: `📞 ${name.en}`, tr: `📞 ${name.tr}` }, pitch: 1, rate: 1.1, voiceRank: 1 };
  }

  const pickOne = <T>(list: T[], dice = rnd): T => list[Math.floor(dice() * list.length)];

  // What the Daily Route hands out comes from the day and how many jobs are behind, never from what was drawn on the way
  // there: a crash more or less must not change the next board.
  const DEAL = { board: 0, twist: 1, address: 2 };
  const deal = (what: keyof typeof DEAL): (() => number) =>
    (state.daily === null ? rnd : seededRandom((state.daily * 64 + state.deliveries + cancelled) * 4 + DEAL[what]));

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
    nearMisses = stylePaid = 0;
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
    nearMisses = stylePaid = 0;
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
  const openingWeek = () => state.week?.week === 1; // its closed roads include the opening lie's wall

  function toBoard() {
    if (secondsLeft(state.clock01) < LAST_BOARD) return endShift('time');
    const draw = (g: RoadGraph) => missions.board(g, here(), deal('board'), state.mods, { deliveries: state.deliveries, clock01: state.clock01, daily: state.daily !== null, taste: state.daily === null ? undefined : dailyTheme(state.daily).board });
    const b = isOpening() && state.deliveries === 0 ? openingBoard(graph, here(), draw) : draw(graph);
    const raise = fareMul();
    const power = state.week !== null && rankPowers(weekRank()).twoOrders;
    // Not on the shift's first board: the way back into the car comes first.
    const taste = !power && state.week !== null && state.deliveries > 0 ? withTaste(graph, here(), rnd, state.mods, b.offers, secondsLeft(state.clock01)) : null;
    const two = power || taste !== null;
    const offers = power ? withPair(graph, here(), rnd, state.mods, b.offers) : taste ?? b.offers;
    state.offers = offers.map((o) => ({ ...o, baseFare: Math.round(o.baseFare * raise) }));
    state.pair = two ? findPair(graph, here(), state.offers, secondsLeft(state.clock01)) : null;
    if (taste && state.pair) {
      state.pair.taste = true;
      voice.say('two_taste', { valid: () => state.pair?.taste === true });
    }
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
    redirect(order, pickOne(homes, deal('address')), pickOne(TWIST_LINES.ex), 're_addr_change');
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

  const hour = () => hourAt(state.hours, state.clock01);
  const hoursOf = (daily: number | null, night: boolean) => (night ? NIGHT_HOURS : daily === null ? careerHours(careerShifts()) : dailyHours(daily, dailyTheme(daily).hours));
  function setHours() {
    state.hours = hoursOf(state.daily, state.mods.night);
    state.clockText = hourText(hour());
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
    } else {
      state.activeUpdates = cardsById(dailyUpdates(state.daily!));
      state.cards = [cardById(dailyTheme(state.daily!).card)];
    }
    syncMods();
    setHours();
    const today = state.activeUpdates[state.activeUpdates.length - 1];
    discover('malfunction', `card_${today.id}`);
    // Already in the new state: Silent Mode shows it as emoji.
    if (brokenPlan(state)) voice.sayText(planWord(), { mood: 'sarcastic', emoji: PLAN_CHANGED_EMOJI, critical: true });
    else voice.say(today.line);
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
    } else {
      const { card, choices } = dailyTheme(state.daily!);
      state.cardChoices = state.cards.some((c) => c.id !== card) ? [] : cardChoices(state.cards, (id) => choices.includes(id), rnd, (id) => id === choices[0]);
    }
    if (state.cardChoices.length) return setPhase('cards');
    // The board is built in update() once main has applied the shift's layout.
    boardPending = true;
    if (state.daily !== null) sayDay(state.daily);
    else voice.say(state.mods.night ? 'night_start' : missions.hint() ? 'shift_fixed' : 'shift_start', { ctx: { ride: false, hour: hour() } }); // also announces the board, so it plays while the board is open
    setPhase('board');
  }

  function sayDay(day: number) {
    const { id, says } = dailyTheme(day);
    const { text, mood, emoji } = pickFrom(`daily_${id}`, says);
    voice.sayText(text, { mood, emoji, critical: true, valid: () => state.phase === 'board' });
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

  // The order is over: its result on the road for a moment, then the next board or, with the day done, the slip.
  function showResult() {
    hold(secondsLeft(state.clock01) < LAST_BOARD ? LAST_RESULT_HOLD : RESULT_HOLD, toBoard);
    if (checkEnd(toBoard)) clearHold();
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
    dropRun(state.daily === null ? 'career' : 'daily'); // before anything is banked: never both
    const o = state.order;
    const unfinished = o ? { item: o.offer.item, phase: o.phase, both: state.second !== null } : null;
    for (const id of ['confess_calm', 'confess_angry'] as const) voice.drop(id); // nothing stale over the slip
    const gross = fares + tips + discoveryBonus + driftCash + spotCash + cardCash + bonusCash;
    const rawBill = Math.round((100 - state.health) * REPAIR_PER_POINT);
    const cap = Math.max(0, Math.round(REPAIR_CAP_SHARE * gross - repairs));
    const repairBill = state.repairFree ? 0 : Math.min(Math.round(rawBill * state.mods.repairBillMul), cap);
    const total = Math.round(gross - repairs - repairBill); // may be negative
    const drift = Math.round(driftScore);
    // A continued shift and the Daily Route, with its lent vehicle and own fares, show the stored records but never overwrite them.
    const ranked = !state.unranked && state.daily === null;
    const before = readNumber(BEST_KEY);
    const best = !ranked ? before : Math.max(before, total);
    const bestDrift = !ranked ? readNumber(BEST_DRIFT_KEY) : Math.max(readNumber(BEST_DRIFT_KEY), drift);
    if (ranked) {
      writeText(BEST_KEY, String(best));
      writeText(BEST_DRIFT_KEY, String(bestDrift));
    }
    const summary: ShiftSummary = {
      reason, deliveries: state.deliveries, cancelled, fares, tips, discoveries, discoveryBonus, repairBill,
      safeCut: runningTip.taken(), total, trusted, liesDodged, liesFollowed, best,
      driftScore: drift, bestChain, driftCash, repairs: Math.round(repairs), pedsHit, unranked: state.unranked, bestDrift,
      unfinished, rating: state.rating, stars: starsSum, city: state.city,
    };
    if (ranked && before > 0 && total > before) summary.record = true;
    if (state.repairFree) summary.repairFree = true;
    else if (repairBill < rawBill) summary.repairCapped = true;
    if (cardCash > 0) summary.cardCash = cardCash;
    if (spotCash > 0) summary.spotCash = spotCash;
    if (bonusCash > 0) summary.bonusCash = bonusCash;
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
    voice.say(reason === 'fired' ? 're_suspended' : reason === 'towed' ? 're_towed' : summary.week?.bet === 'on' ? 'week_bet' : 'shift_end');
    summary.progress = recordShift(rankBefore, state.daily !== null);
    Object.assign(summary, bank(total + walletRepairs + (summary.week?.safePaid ?? 0) + (summary.week?.bet === 'won' ? BET_PAY : 0)));
    log.finish(summary);
    for (const w of watchers) w.finish?.(summary);
    if (state.daily !== null) {
      summary.daily = state.daily;
      writeDaily(state.daily, summary);
    }
    state.summary = summary;
    shiftEnded({
      reason, daily: state.daily !== null, unranked: state.unranked, earnings: total, deliveries: state.deliveries,
      liesCaught: liesDodged, liesFollowed, honestFollowed: trusted, rating: state.rating, week: summary.week,
    });
    state.pendingEnd = null;
    resumeAfterContinue = null;
    clearOrder();
    endLoan();
    emit({ type: 'shiftEnd', reason });
    setPhase('shiftEnd');
  }

  // The week's own screen, after the slip of its last shift. Everything it shows is already banked and saved.
  function closeWeek() {
    const week = state.summary?.week;
    if (state.phase !== 'shiftEnd' || !week || week.status === 'running') return;
    setPhase('week');
    voice.flush();
    const { target, earned } = week.view;
    voice.say(week.status === 'reached' ? 'week_reached' : 'week_missed', { ctx: { ride: false, loan: week.loan > 0, missing: 1 - earned / target } });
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
    state.clock01 = 0;
    state.hours = { ...CLASSIC_HOURS, start: SUNSET_HOUR };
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

  const lostLife = (): 'fired' | 'towed' | null => (state.rating < FIRE_RATING ? 'fired' : state.health <= 0 ? 'towed' : null);

  // The day is over with a parcel or a passenger aboard: a little longer to hand it over. A second order nobody has
  // picked up yet stays where it is.
  function startOvertime(): boolean {
    const { order, second } = state;
    const aboard = [order, second].find((o) => o?.phase === 'toDropoff');
    if (!order || !aboard) return false;
    state.overtime = OVERTIME;
    const behind = [order, second].find((o) => o?.phase === 'toPickup');
    if (behind) {
      aboard.tip = order.tip; // there is one running tip
      state.order = aboard;
      state.second = null;
      stops = [];
      pairBonus = 0;
      headFor(aboard);
    }
    emit({ type: 'overtime', seconds: OVERTIME, left: behind?.offer.item.name });
    return true;
  }
  const handingOver = (): boolean => (state.overtime === null ? startOvertime() : state.overtime > 0 && state.order !== null);

  // Ends the shift (or offers a continue) if a life ran out or the day is over; true if play stopped.
  function checkEnd(resume: () => void = backToDriving): boolean {
    const lost = lostLife();
    if (!lost && !state.order && resultHold >= 0) return false; // the hold ends in toBoard, which closes the day
    if (state.clock01 >= 1 && (lost || !handingOver())) endShift(lost ?? 'time'); // nothing left to continue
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
      const hired = ftuePaid ? Math.max(FTUE_PAY, o.baseFare + o.tipStart) : 0;
      result = { ...result, stars: 5, late: false, lateBy: 0, fare: o.baseFare, tip: o.tipStart, condition: 100, hired };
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
    if (door) for (const w of watchers) door.line = w.door?.(door, result) ?? door.line;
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
    showResult();
  }

  // `scene`: the arrival cutscene already showed the customer, so no door moment.
  function finishFtue(order: ActiveOrder, scene = false) {
    const result = complete(order, true);
    const door = scene ? null : missions.doorMoment(order, result, rnd);
    if (door) emit({ type: 'door', moment: door });
    voice.say('ftue_hired');
    writeText(FTUE_KEY, '1');
    if (ftuePaid) {
      tutorialDone();
      state.hiredPay = result.hired!;
      bank(state.hiredPay);
    }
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
    showResult();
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
      if (order.offer.twist === 'ex' && !order.twistDone && order.phase === 'toDropoff' && legClock > EX_DELAY && state.overtime === null) exTwist(order);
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
      } else if (order.offer.twist === 'chain' && !order.twistDone && state.overtime === null) {
        redirect(order, order.offer.pickup, pickOne(TWIST_LINES.chain), 're_chain');
      } else if (!playCutscene(() => missions.arrivalScene(order), order.offer, () => arrive(0))) arrive(dt);
    }
  }

  function resetShiftState() {
    state.pausedFrom = null;
    state.clock01 = 0;
    state.hours = CLASSIC_HOURS;
    state.clockText = hourText(CLASSIC_HOURS.start);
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
    state.overtime = null;
    state.mods = { ...BASE_MODIFIERS };
    state.summary = null;
    state.continueUsed = false;
    state.unranked = false;
    state.pendingEnd = null;
    state.daily = null;
    state.hiredPay = 0;
    state.repairFree = false;
    rnd = rand;
    dailyRnd = returning = null;
    saveIn = SAVE_EVERY;
    resumeAfterContinue = null;
    driftScore = bestChain = driftCash = repairs = walletRepairs = walletDue = pedsHit = starsSum = 0;
    penaltyCooldown = repairPending = repairClock = 0;
    cancelled = fares = tips = cardCash = discoveries = discoveryBonus = spotCash = bonusCash = 0;
    trusted = liesDodged = liesFollowed = 0;
    eveningSaid = smallSaid = lateSaid = comboSaid = lastCalled = false;
    state.locked = null;
    state.cutscene = null;
    cutsceneResume = null;
    fareRaise = 1;
    insureT = 0;
    runningTip.resetShift();
    log.reset();
    for (const w of watchers) w.reset();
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
    const played = stored.day === day;
    const summary = played ? stored.summary : undefined;
    return { day, played, summary, running: played && !summary && keptRun('daily') !== null };
  }

  function startDaily() {
    const status = dailyStatus();
    if (status.played) {
      // One attempt a day: go on with it, or show what it scored (one that is lost has no summary: back to the title).
      if (status.running && resumeRun('daily')) return;
      clearOrder();
      clearHold();
      if (!status.summary) return toTitle();
      state.summary = { ...status.summary, wallet: undefined, forgiven: undefined, progress: undefined, reward: undefined }; // as they were that evening
      setPhase('shiftEnd');
      return;
    }
    writeJSON(DAILY_KEY, { day: status.day }); // the attempt counts from the start: no quit-and-retry
    state.city = 'istanbul';
    lastSponsor = null; // the last shift's shop must not decide this one's
    loanVehicle(dailyTheme(status.day).vehicle);
    startRun(status.day);
  }

  const progress = () => ({ deliveries: state.deliveries, earnings: Math.round(state.money), day_pct: Math.round(100 * state.clock01) });

  function startRun(daily: number | null) {
    giveUpRun(daily === null ? 'career' : 'daily', 'restart');
    resetShiftState();
    state.daily = daily;
    if (daily === null) {
      state.week = weekView();
      state.safe = savedSafe();
      fareRaise = payRaise();
      syncMods(); // the rank's powers
    }
    state.repairFree = isOpening();
    setRookieTimeScale(daily === null ? rookieTimeMul() : 1);
    if (daily !== null) rnd = dailyRnd = seededRandom(daily);
    resetOrderMemory(daily !== null);
    clearOrder();
    layout = daily === null ? weekSeed() : layoutSeed(rnd); // the closed roads stay the same for a week
    emit({ type: 'layout', seed: layout, daily: daily !== null, opening: openingWeek() });
    layoutInFlight = true;
    placeCar(isOpening() ? openingSpawn(graph) : daily === null ? takeStart(graph) : graph.spawn);
    shiftStarted(
      { daily: daily !== null, city: state.city, vehicle: activeVehicleId() },
      state.week,
      progress,
    );
    openDay();
    for (const w of watchers) w.start?.();
  }

  function startFree(spawn = graph.spawn) {
    clearOrder();
    resetShiftState(); // the last shift's wreck and cards stay behind
    emitLayout(layoutSeed(rand));
    placeCar(spawn);
    setPhase('free');
  }

  function toTitle() {
    if (state.phase !== 'ftue') voice.stop(); // her last word about the shift would lie over the menu; the trial's is about signing on
    saveRun(); // quit from the pause menu: the title offers to go on
    shiftLeft(); // no-op unless a shift is still running
    endLoan();
    closeStaleRuns();
    dropUpdates();
    clearOrder();
    clearHold();
    state.pausedFrom = null;
    state.health = 100; // no smoking wreck behind the menu
    setPhase('title');
  }

  // ---------- an unfinished shift on disk (runSave.ts) ----------
  // Saved at every stop and pause, when the page goes away, and every few seconds of driving: closing the page changes
  // nothing about the shift, for better or worse. A playing cutscene is not kept, its order stands where it began.
  const stateNumbers = () => {
    const { clock01, money, spent, rating, health, deliveries, safe } = state;
    return { clock01, money, spent, rating, health, deliveries, safe };
  };
  const counts = () => ({
    cancelled, fares, tips, cardCash, discoveries, discoveryBonus, spotCash, trusted, liesDodged, liesFollowed, driftScore, bestChain, driftCash, repairs,
    walletRepairs, walletDue, repairPending, pedsHit, starsSum, nearMisses, stylePaid, legClock, pairBonus,
  });
  const jobNow = () => ({ order: state.order, second: state.second, stops: stops.map((o) => (o === state.order ? 0 : 1)), target, targetKind });
  type Job = ReturnType<typeof jobNow>;
  const boardNow = () => ({
    offers: state.offers, pair: state.pair, locked: state.locked, waypoints: state.offers.map((o) => ({ offer: o.id, list: jobWaypoints(o) })).filter((w) => w.list.length > 0),
  });
  const idsOf = (list: { id: UpdateId }[]) => list.map((u) => u.id);
  let keptMood: () => NavKept | null = () => null;
  const capture = () => ({
    v: RUN_VERSION,
    daily: state.daily, rng: dailyRnd?.state() ?? null,
    week: state.week?.week ?? null, shift: state.week?.shift ?? null, layout, vehicle: activeVehicleId(),
    phase: state.phase === 'paused' || state.phase === 'continue' ? 'driving' : state.phase, // a lost life is asked about again at once
    at: { x: carX, z: carZ, heading: carHeading },
    numbers: stateNumbers(), counts: counts(), tip: runningTip.save(),
    flags: { overtime: state.overtime, lastOrder: state.lastOrder, continueUsed: state.continueUsed, unranked: state.unranked, repairFree: state.repairFree, carrying: state.carrying },
    said: { eveningSaid, smallSaid, lateSaid, comboSaid, lastCalled },
    updates: idsOf(state.activeUpdates), cards: idsOf(state.cards), choices: idsOf(state.cardChoices),
    job: jobNow(), board: boardNow(), missions: missions.save(), sponsor: state.sponsor, her: keptMood(), log: log.save(),
    shown: boardMemory(), bonusCash, loan: loanedVehicle(), trace: shiftTrace(), watchers: Object.fromEntries(watchers.map((w) => [w.id, w.save?.()])) as Record<string, unknown>,
  });
  type Kept = ReturnType<typeof capture>;

  const RUN_PHASES: GamePhase[] = ['update', 'cards', 'board', 'driving', 'paused', 'continue'];
  function saveRun() {
    if (returning || (state.daily === null && !state.week) || !RUN_PHASES.includes(state.phase)) return;
    saveIn = SAVE_EVERY;
    writeRun(graph, state.daily === null ? 'career' : 'daily', capture());
  }

  // Null: there is none, or it does not belong to this build, week or day.
  function keptRun(slot: RunSlot): Kept | null {
    const s = readRun(slot) as Kept | null;
    if (!s || s.v !== RUN_VERSION || !sameNumbers(s.numbers, stateNumbers()) || !sameNumbers(s.counts, counts()) || !sameNumbers(s.at, { x: 0, z: 0, heading: 0 })) return null;
    if (slot === 'daily') return s.daily === dailyNumber() && Number.isFinite(s.rng) ? s : null;
    const w = weekView();
    return s.week === w.week && s.shift === w.shift && s.layout === weekSeed() ? s : null;
  }

  // The kept shift will not be gone on with: off the disk, and for the numbers this is its end.
  function giveUpRun(slot: RunSlot, via: 'restart' | 'expired' | 'broken') {
    const s = readRun(slot) as Partial<Kept> | null;
    dropRun(slot);
    if (!s?.trace || !s.numbers) return;
    const { deliveries, money, clock01 } = s.numbers;
    shiftGivenUp(via, s.trace, {
      daily: slot === 'daily', week: s.week ?? null, shift_in_week: s.shift ?? null, deliveries, earnings: Math.round(money), day_pct: Math.round(100 * clock01),
      lies_caught: s.counts?.liesDodged ?? 0, lies_followed: s.counts?.liesFollowed ?? 0,
    });
  }

  // From an older build, or a Daily Route of another day: nobody can go on with it, but what it earned is the player's.
  // One of another week is neither paid nor counted: that shift was finished in another tab.
  function closeStaleRuns() {
    for (const slot of ['career', 'daily'] as const) {
      if (!hasRun(slot) || keptRun(slot)) continue;
      const s = readRun(slot) as Partial<Kept> | null;
      if (slot === 'career' && s?.v === RUN_VERSION) {
        dropRun(slot);
        continue;
      }
      giveUpRun(slot, 'expired');
      const money = s?.numbers?.money ?? 0;
      if (Number.isFinite(money) && money > 0) bank(money);
    }
  }

  // Everything but the road. Throws on a damaged one.
  function putBack(s: Kept): Job | null {
    resetShiftState();
    state.daily = s.daily;
    if (s.daily === null) {
      state.week = weekView();
      fareRaise = payRaise();
    } else rnd = dailyRnd = seededRandom(s.rng!);
    setRookieTimeScale(s.daily === null ? rookieTimeMul() : 1);
    resetOrderMemory(s.daily !== null);
    if (s.shown) recallBoards(s.shown);
    layout = s.layout;
    Object.assign(state, s.numbers, s.flags);
    ({
      cancelled, fares, tips, cardCash, discoveries, discoveryBonus, spotCash, trusted, liesDodged, liesFollowed, driftScore, bestChain, driftCash, repairs,
      walletRepairs, walletDue, repairPending, pedsHit, starsSum, nearMisses, stylePaid, legClock, pairBonus,
    } = s.counts);
    ({ eveningSaid, smallSaid, lateSaid, comboSaid, lastCalled } = s.said);
    state.activeUpdates = cardsById(s.updates);
    state.cards = cardsById(s.cards);
    state.sponsor = lastSponsor = revived(graph, s.sponsor);
    const story = revived(graph, s.missions);
    if (story) missions.load(story);
    runningTip.load(s.tip);
    log.load(s.log);
    // These three are missing in a shift saved before they existed. A Daily Route of then goes on in the player's own vehicle.
    loanVehicle(s.loan ?? (s.daily === null ? null : s.vehicle));
    bonusCash = s.bonusCash ?? 0;
    for (const w of watchers) w.load?.(s.watchers?.[w.id]);
    syncMods();
    setHours();
    const job = revived(graph, s.job);
    if (!job?.order) return null;
    const orders = [job.order, job.second].flatMap((o) => o ?? []);
    skipOfferIds(orders.map((o) => o.offer.id));
    // Another vehicle since, one that cannot take what is aboard: back into the one it was loaded in.
    if (activeVehicleId() !== s.vehicle && !orders.every((o) => carries(activeVehicle(), o.offer.item))) selectVehicle(s.vehicle);
    return job;
  }

  function resumeRun(slot: RunSlot): boolean {
    const s = keptRun(slot);
    if (!s) return false;
    clearOrder();
    clearHold();
    try {
      const job = putBack(s);
      const board = revived(graph, s.board);
      if (s.phase === 'cards') state.cardChoices = cardsById(s.choices);
      else if (s.phase === 'board' && board && (activeVehicleId() === s.vehicle || board.offers.every((o) => carries(activeVehicle(), o.item)))) {
        skipOfferIds(board.offers.map((o) => o.id));
        for (const w of board.waypoints) keepWaypoints(w.offer, w.list);
        Object.assign(state, { offers: board.offers, pair: board.pair, locked: board.locked });
      }
      if (s.phase === 'driving') returning = job ?? { ...jobNow(), order: null };
    } catch {
      giveUpRun(slot, 'broken');
      endLoan();
      return false;
    }
    emit({ type: 'layout', seed: layout, daily: s.daily !== null, opening: openingWeek() });
    if (s.her) emit({ type: 'resumed', her: s.her });
    layoutInFlight = true;
    placeCar(s.at);
    emit({ type: 'respawn' }); // onto the road, wherever it stood
    shiftResumed({ daily: s.daily !== null }, state.week, progress, s.trace);
    if (s.phase === 'update' || s.phase === 'driving') setPhase(s.phase);
    else if (state.cardChoices.length) setPhase('cards');
    else if (s.phase === 'cards') offerCards();
    else {
      boardPending = state.offers.length === 0;
      setPhase('board');
    }
    return true;
  }

  // The first frame back on the road: the navigator knows by now where the car stands.
  function rejoin(job: Job) {
    returning = null;
    const { order, second } = job;
    if (order) {
      state.order = order;
      state.second = second;
      stops = second ? job.stops.map((i) => (i === 0 ? order : second)) : [];
      syncMods();
      const tip = runningTip.save();
      setTarget(job.target ?? order.offer[order.phase === 'toPickup' ? 'pickup' : 'dropoff'], job.targetKind ?? (order.phase === 'toPickup' ? 'pickup' : 'dropoff'));
      runningTip.load(tip);
      if (order.phase === 'toDropoff' || second?.phase === 'toDropoff') emit({ type: 'pickedUp', ride: rideCtx(order).ride });
    }
    if (!checkEnd(order ? backToDriving : toBoard) && !order) toBoard();
  }

  // The shift is over for the player: closed as it stands, with its slip, and it counts as one of the week's.
  function endKeptRun() {
    const s = keptRun('career');
    if (!s || state.phase !== 'title') return;
    try {
      const job = putBack(s);
      state.order = job?.order ?? null;
      state.second = job?.second ?? null;
    } catch {
      giveUpRun('career', 'broken');
      return toTitle();
    }
    shiftClosing(state.week, s.trace);
    endShift(lostLife() ?? 'time');
  }

  function savedRun(slot: RunSlot): SavedRun | null {
    const s = keptRun(slot);
    if (!s) return null;
    const night = Array.isArray(s.updates) && s.updates.includes('night');
    return { money: s.numbers.money, clockText: hourText(hourAt(hoursOf(s.daily, night), s.numbers.clock01)), deliveries: s.numbers.deliveries, at: s.at };
  }

  function leaveBoard() {
    voice.drop('two_taste');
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
    if (pair.taste) noteTaste(true);
    leaveBoard();
    missions.startPair(pair.orders);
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
    if (state.pair?.taste) noteTaste(false);
    leaveBoard();
    const order = startOrder({ ...offer, twist: missions.rollTwist(offer, deal('twist')) });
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
    if (returning) return rejoin(returning);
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
    const now = hour();
    state.clockText = hourText(now);
    if (!smallSaid && !state.mods.night && now >= SMALL_HOUR) {
      smallSaid = true;
      voice.say('night_start', { ctx: { ride: false, hour: now } });
    }
    if (!eveningSaid && now >= (state.mods.night ? SUNRISE_HOUR : DUSK_HOUR)) {
      eveningSaid = true;
      voice.say(state.mods.night ? 'night_late' : state.rating < EVENING_LOW_RATING ? 'shift_evening_low' : 'shift_evening');
    }
    if (!lastCalled && state.mods.lastOrderMul > 1 && state.clock01 >= LAST_ORDER_AT) {
      lastCalled = state.lastOrder = true;
      if (state.order && !state.second) felt('p_last');
    }
    if (state.overtime !== null) state.overtime = Math.max(0, state.overtime - dt);
    updateOrder(dt, car, false);
    if (state.phase === 'driving' && !state.cutscene) for (const w of watchers) w.tick?.(dt, car);
    if (state.phase === 'driving' && !checkEnd()) tickHold(dt);
    saveIn -= dt;
    if (saveIn <= 0) saveRun();
  }

  function onNavEvent(e: NavEvent) {
    log.nav(e);
    for (const w of watchers) w.nav?.(e);
    const phase = state.phase;
    if (phase !== 'ftue' && phase !== 'driving') return;
    const order = phase === 'driving' ? state.order : null; // the tutorial's tip stands still
    if (e.type === 'decision') {
      if (e.bend) return;
      if (log.sawWall()) emit({ type: 'wallSpotted' });
      if (phase === 'driving' && log.sawFake()) discover('malfunction', 'fake_street'); // the report's ₺ is for driving into one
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
    log.harm(points);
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
    payStyle(NEAR_MISS_PAY, 'nearMiss');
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

  // ₺ paid: what is left in the order's pot at most (stylePay.ts).
  function payStyle(due: number, reason: 'drift' | 'nearMiss'): number {
    if (!state.order) return 0;
    const room = styleRoom(state.order, state.mods, stylePaid);
    const cash = Math.min(room, Math.round(due));
    if (cash <= 0) return 0;
    stylePaid += cash;
    driftCash += cash;
    state.money += cash;
    emit({ type: 'money', amount: cash, reason, full: cash === room });
    return cash;
  }

  // The first pass by a landmark (discovery.ts knows which one is the first).
  function paySpot(): number {
    if (state.phase !== 'driving' || !state.week) return 0;
    spotCash += SPOT_PAY;
    state.money += SPOT_PAY;
    saveIn = 0;
    return SPOT_PAY;
  }

  function addDrift(points: number, chain: number, near = false) {
    if (state.phase !== 'driving' || points <= 0) return;
    driftScore += points;
    bestChain = Math.max(bestChain, chain);
    missions.onDrift(state.order, points, carX, carZ);
    const cash = payStyle(driftPay(points) * state.mods.driftCashMul, near ? 'nearMiss' : 'drift');
    const extra = Math.round(cash * (1 - 1 / state.mods.driftCashMul));
    if (extra > 0) for (const id of ['p_sahin', 'p_dede'] as const) felt(id, extra);
  }

  function flushRepair() {
    const due = Math.min(Math.round(walletDue), walletBalance());
    if (spend(due)) walletRepairs += due;
    saveIn = 0; // the wallet has paid: the repaired car must be on disk too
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
    state, startsAt: () => nextStart(graph), startFtue, startShift, pickCity, startFree, startDaily, dailyStatus, tellsOfCrash: log.isStory, toTitle, pickOffer, pickPair, closeUpdate, pickCard, nearMiss, setPaused, update, onNavEvent, applyDamage,
    keepWith: (f) => void (keptMood = f), save: saveRun, savedRun, resumeRun, endKeptRun, paySpot, acceptContinue, declineContinue, closeWeek, startFinale, adjustTip, penalty, addDrift, repair, honk, skipResult, cutsceneDone, drain,
  };
}
