// What driving with style pays (GDD §3): a banked drift and a car passed by a hair, out of one pot per order. The pot is
// what keeps circling a square from beating a delivery. Plain TS; shift.ts pays it out.
import type { ActiveOrder, ShiftModifiers } from './types';
import { hatesSliding } from './loads';
import { driftTaste } from './patience';

const POT = 40; // ₺ per order, × the drift cards
const CAREFUL_POT = 20; // with a load or a rider aboard that sliding hurts: no more than the load can cost (tip.ts LOAD_MAX)
const DRIFT_AT_1000 = 10; // ₺ for a chain of 1000 points; a clean corner makes 300-1300 of them
const DRIFT_CURVE = 0.6; // a long chain pays more than a corner, but not in proportion
export const NEAR_MISS_PAY = 2; // ₺ a car

export const driftPay = (points: number): number => DRIFT_AT_1000 * (points / 1000) ** DRIFT_CURVE;

function careful(o: ActiveOrder): boolean {
  if (o.phase !== 'toDropoff') return false;
  const rider = o.offer.item.passenger;
  return rider ? driftTaste(rider) < 0 : !!o.load && hatesSliding(o.load.soul);
}

// ₺ this order still pays for style; `paid`: what it has paid so far.
export const styleRoom = (o: ActiveOrder, mods: ShiftModifiers, paid: number): number =>
  Math.max(0, Math.round((careful(o) ? CAREFUL_POT : POT) * mods.driftCashMul) - paid);
