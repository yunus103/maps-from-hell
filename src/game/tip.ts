// The running tip of the active order and YOLDAŞ's safe (GDD §2.0.1): one number in whole lira, moved by her (right
// turns, lies) and by the load, plus lateness and the passenger. Plain TS; shift.ts tells it what happened.
import { BASE_MODIFIERS } from './types';
import type { ActiveOrder, L10n, NavCommand, NavEvent, OrderOffer, Place, RoadGraph, ShiftEvent, ShiftState, TipReason, UpdateId } from './types';
import { routeLeg, tipShare, type RoutePos } from './orders';
import { safeCutMul } from './vehicles';

const TURN = 5; // ₺ for a right turn (a "go straight" pays nothing: there is one every 50 m)
const SAFE_BACK = 20; // ₺ back from the safe for a lie seen through
const IGNORED = 5; // ₺ off for not listening when she was right
export const LIE_CUT = 0.5; // share of the tip a believed lie puts into the safe
const LOAD_MAX = 20; // ₺ a job's load can cost in all
const LOAD_KEEP = 5; // ₺ of the tip no load can take
const LOAD_SETTLE = 0.4; // s: a crash spans frames, and YOLDAŞ's closed road is only known right after the hit

type Decision = Extract<NavEvent, { type: 'decision' }>;

// Where the way to `place` starts after leaving junction `node`: always at the junction itself, so the same exit
// always measures the same, however far into it the car is.
export function routeLeft(graph: RoadGraph, at: RoutePos, node: number, place: Place): number {
  const e = graph.edges[at.edge];
  const from = e.a === node ? { edge: at.edge, t: 0, toward: e.b } : e.b === node ? { edge: at.edge, t: 1, toward: e.a } : at;
  return routeLeg(graph, from, place).length;
}

export const startTip = (offer: OrderOffer, mods: ShiftState['mods']): number => Math.min(mods.tipCap, offer.tipStart);

// felt: a held card just did something for the player, with what it brought in ₺ (0: it only spared a loss).
export function createTip(graph: RoadGraph, state: ShiftState, emit: (e: ShiftEvent) => void, felt: (id: UpdateId, amount?: number) => void) {
  let target: Place | null = null;
  let closest = Infinity; // m of route left after the best turn of this leg
  let straightAt = -1; // junction of the last call when it was "straight"
  let uturnPaid = false; // one U-turn a leg pays: turning away and back again earns nothing
  let forgiveLeft = 0; // believed lies without a cut left on this order
  let share = 1; // what lateness has left of the tip so far
  let meltOwed = 0; // melted, not yet a whole lira
  let loadDue = 0; // ₺ of damage by the player's own driving so far
  let loadWhy: L10n | undefined;
  let settleIn = -1; // s until the last damage is charged, < 0 = nothing to charge
  let taken = 0; // ₺ she put into the safe this shift

  function start(order: ActiveOrder) {
    forgiveLeft = state.mods.lieForgive;
    share = 1;
    meltOwed = loadDue = 0;
    settleIn = -1;
    order.tip = startTip(order.offer, state.mods);
  }

  // A new place to drive to. Only turns that end up nearer to it than ever before pay, so circling earns nothing.
  function leg(place: Place | null, from: RoutePos) {
    target = place;
    closest = place ? routeLeg(graph, from, place).length : Infinity;
    uturnPaid = false;
  }

  function progress(node: number, at: RoutePos): boolean {
    if (!target) return false;
    const left = routeLeft(graph, at, node, target);
    if (left >= closest - 0.5) return false;
    closest = left;
    return true;
  }

  function move(order: ActiveOrder, delta: number, reason: TipReason, why?: L10n): number {
    const before = order.tip;
    order.tip = Math.max(0, Math.min(Math.max(before, state.mods.tipCap), before + Math.round(delta)));
    const moved = order.tip - before;
    if (order.tip > BASE_MODIFIERS.tipCap && moved > 0) felt('p_greedy');
    if (moved !== 0) emit({ type: 'tip', value: order.tip, delta: moved, reason, why });
    return moved;
  }

  function believed(order: ActiveOrder) {
    if (forgiveLeft > 0) {
      forgiveLeft--;
      return void emit({ type: 'tip', value: order.tip, delta: 0, reason: 'forgiven' });
    }
    const cut = Math.floor(order.tip * LIE_CUT * safeCutMul());
    order.tip -= cut;
    state.safe += cut;
    taken += cut;
    emit({ type: 'tip', value: order.tip, delta: -cut, reason: 'lie' });
    if (cut > 0) emit({ type: 'safe', value: state.safe, delta: cut, reason: 'cut' });
  }

  // Up to SAFE_BACK (more with the Lie Hunter) out of the safe, no more than `room`.
  function fromSafe(room: number): number {
    const back = Math.min(SAFE_BACK * state.mods.safeBackMul, state.safe, room);
    if (back <= 0) return 0;
    state.safe -= back;
    if (back > SAFE_BACK) felt('p_hunter', back - SAFE_BACK);
    emit({ type: 'safe', value: state.safe, delta: -back, reason: 'caught' });
    return back;
  }

  function decision(order: ActiveOrder, e: Decision, at: RoutePos) {
    if (e.outcome === 'followLie') believed(order);
    else if (e.outcome === 'ignoreTruth') move(order, -IGNORED, 'ignored');
    else if (e.outcome === 'followTruth' && e.node < 0) {
      if (uturnPaid || !progress(e.node, at)) return;
      uturnPaid = true;
      move(order, TURN, 'truth');
    } else if (e.outcome === 'followTruth') {
      const nearer = progress(e.node, at);
      if (nearer && e.node !== straightAt) move(order, TURN, 'truth');
    } else if (e.outcome === 'dodgeLie') {
      const before = order.tip;
      if (progress(e.node, at)) {
        order.tip = Math.max(before, Math.min(state.mods.tipCap, before + TURN));
        order.tip += fromSafe(state.mods.tipCap - order.tip);
      }
      emit({ type: 'tip', value: order.tip, delta: order.tip - before, reason: 'dodge' }); // a catch is named even when it brings nothing
    }
  }

  function loadHit(lira: number, why?: L10n) {
    loadDue += lira;
    loadWhy = why;
    if (settleIn < 0) settleIn = LOAD_SETTLE;
  }

  function settleLoad(order: ActiveOrder) {
    settleIn = -1;
    const due = Math.min(LOAD_MAX, loadDue) - order.loadLoss;
    if (due <= 0) return;
    order.loadLoss += due;
    move(order, -Math.min(due, Math.max(0, order.tip - LOAD_KEEP)), 'load', loadWhy);
  }

  function update(order: ActiveOrder, dt: number) {
    const now = tipShare(order, state.mods);
    if (now < share) {
      meltOwed += order.tip * (1 - now / share);
      const whole = Math.floor(meltOwed);
      order.tip -= whole;
      meltOwed -= whole;
    }
    share = now;
    if (settleIn < 0) return;
    settleIn -= dt;
    if (settleIn < 0) settleLoad(order);
  }

  return {
    start, leg, move, believed, fromSafe, decision, loadHit, settleLoad, update,
    called: (c: NavCommand) => void (straightAt = c.said === 'straight' ? c.node : -1),
    // Her closed road did it: she takes her cut, the load's share of the same crash is free.
    forgiveLoad(order: ActiveOrder) {
      loadDue = Math.min(loadDue, order.loadLoss);
      settleIn = -1;
    },
    taken: () => taken,
    // For an unfinished shift on disk (runSave.ts); load() comes after leg().
    save: () => ({ closest: Number.isFinite(closest) ? closest : null, forgiveLeft, share, meltOwed, loadDue, taken, uturnPaid }),
    load(s: { closest: number | null; forgiveLeft: number; share: number; meltOwed: number; loadDue: number; taken: number; uturnPaid: boolean }) {
      ({ forgiveLeft, share, meltOwed, loadDue, taken, uturnPaid } = s);
      closest = Math.min(closest, s.closest ?? Infinity);
    },
    resetShift: () => void (taken = 0),
  };
}
