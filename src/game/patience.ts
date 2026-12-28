// A rider's patience (GDD §2.0.9): ActiveOrder.packageHealth on a passenger ride. Drifts, hits, hard braking and close
// calls wear it, calm driving mends it. It falls in stages (fine, warned, angry), each held for a moment, so the
// player always hears the warning in time. Plain TS: passengers.ts speaks and moves the tip, shift.ts lets a rider out.
import type { ActiveOrder, CarSample, OrderOffer, PassengerId, PatienceCause, RideFeel } from './types';

export const WARN_AT = 60; // patience at which the rider warns
export const ANGRY_AT = 30; // ...and gets angry: the tip drops from here on
const FINE_AT = 75; // back above this, the warning is forgotten
const CALMED_AT = 45; // back above this, the anger is
const STAGE_ROOM = 15; // a single event never falls further than this past a stage's line
const STAGE_HOLD = [0, 3, 10]; // s a new stage lasts before patience can fall on: time to hear it and slow down
export const SULK = 8; // a rider who never leaves stays here, arms crossed

const MEND = 1; // per s of calm driving
const CALM_AFTER = 4; // s without a reason to complain
const GRIT = 0.5; // × every loss once angry: teeth clenched, one last chance
const MOVING = 3; // m/s: standing still is not calm driving
const DRIFT_PER_S = 8;
const DRIFT_FREE = 0.35; // s of sliding nobody minds
const DRIFT_JOY = 4; // per s, a drift lover's patience grows
const HIT_MIN = 4; // m/s of impact
const HIT_FREE = 3;
const HIT_MUL = 3;
const HIT_MAX = 20;
const HIT_SPAN = 0.6; // s one crash lasts: its frames count as one hit, the strongest
const NEAR_LOSS = 4;
const BRAKE_LOSS = 6;
const EASY_BRAKE = 5; // m/s²: braking up to this is nobody's business
const BRAKE_DROP = 6; // m/s lost beyond easy braking = one hard stop (a full stop from ~45 km/h)
const JUMP = 3; // m/s lost in one frame is a crash or a reset, not the brakes

// × each cause; 0 = does not mind. drift < 0: loves it. leaves: gets out when patience runs out, the others sulk.
type Temper = Record<PatienceCause, number> & { leaves?: true };
const TEMPER: Record<PassengerId, Temper> = {
  teyze: { drift: 1, hit: 1, brake: 1, near: 1, leaves: true },
  plaza: { drift: 1, hit: 1, brake: 1, near: 0.6, leaves: true },
  bride: { drift: 1.2, hit: 1, brake: 0.6, near: 0.6 },
  grandpa: { drift: -1, hit: 0.8, brake: 0.6, near: 0.4 },
  tourist: { drift: -0.4, hit: 0.7, brake: 0.6, near: 0 },
  abi: { drift: -1, hit: 0.5, brake: 0, near: 0 },
  student: { drift: -0.6, hit: 0.7, brake: 0.6, near: 0 },
  sleeper: { drift: 0.4, hit: 1.1, brake: 0.4, near: 0 },
};

export const driftTaste = (id: PassengerId): number => -TEMPER[id].drift;

// On the way to the maternity ward nobody gets out, whoever they are.
export function mayLeave(offer: OrderOffer): boolean {
  const birth = offer.mission?.kind === 'vehicle' && offer.mission.job === 'dogum';
  return !!offer.item.passenger && !!TEMPER[offer.item.passenger].leaves && !birth;
}

export const newRide = (speed: number): RideFeel => ({ stage: 0, hold: 0, cause: null, n: 0, calm: 0, slide: 0, easy: speed, hitLeft: 0, hitPaid: 0 });

export function feelRide(order: ActiveOrder, car: CarSample, dt: number) {
  const id = order.offer.item.passenger;
  if (!id) return;
  const f = (order.ride ??= newRide(car.speed));
  const temper = TEMPER[id];
  let loss = 0;
  const blame = (cause: PatienceCause, points: number, fresh = true) => {
    if (points <= 0) return;
    loss += f.stage === 2 ? points * GRIT : points;
    f.cause = cause;
    if (fresh) f.n++;
  };

  f.hitLeft -= dt;
  if (f.hitLeft <= 0) f.hitPaid = 0;
  if (car.impact >= HIT_MIN) {
    const due = Math.min(HIT_MAX, (car.impact - HIT_FREE) * HIT_MUL) * temper.hit;
    if (due > f.hitPaid) {
      blame('hit', due - f.hitPaid, f.hitPaid === 0);
      if (f.hitPaid === 0) f.hitLeft = HIT_SPAN;
      f.hitPaid = due;
    }
  }

  const slidBefore = f.slide;
  f.slide = car.drifting ? f.slide + dt : 0;
  if (f.slide > DRIFT_FREE) {
    if (temper.drift > 0) blame('drift', DRIFT_PER_S * temper.drift * dt, slidBefore <= DRIFT_FREE);
    else order.packageHealth = Math.min(100, order.packageHealth - DRIFT_JOY * temper.drift * dt);
  }

  // `easy` follows the speed down no faster than easy braking does; the gap is what the passengers feel.
  if (car.drifting || f.hitLeft > 0 || f.easy - car.speed > BRAKE_DROP + JUMP) f.easy = car.speed;
  else f.easy = Math.max(car.speed, f.easy - EASY_BRAKE * dt);
  if (f.easy - car.speed > BRAKE_DROP) {
    f.easy = car.speed;
    blame('brake', BRAKE_LOSS * temper.brake);
  }

  if (car.nearMiss) blame('near', NEAR_LOSS * temper.near);

  f.calm = loss > 0 ? 0 : f.calm + dt;
  if (f.calm > CALM_AFTER && car.speed > MOVING) order.packageHealth = Math.min(100, order.packageHealth + MEND * dt);
  f.hold -= dt;
  settle(order, f, loss);
}

function settle(order: ActiveOrder, f: RideFeel, loss: number) {
  const before = order.packageHealth;
  let now = before - loss;
  const next = f.stage === 0 ? WARN_AT : f.stage === 1 ? ANGRY_AT : 0;
  if (f.hold > 0) now = Math.max(now, Math.min(before, next + 1)); // the stage has just begun: no further yet
  if (f.stage < 2 && now <= next) {
    f.stage = f.stage === 0 ? 1 : 2;
    f.hold = STAGE_HOLD[f.stage];
    now = Math.max(now, next - STAGE_ROOM);
  } else if (f.stage === 2 && now >= CALMED_AT) f.stage = 1;
  else if (f.stage === 1 && now >= FINE_AT) f.stage = 0;
  order.packageHealth = Math.max(0, now);
}
