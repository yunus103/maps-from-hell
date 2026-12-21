import type { YoldasMood } from '../types';

// YOLDAŞ mood (GDD §2.7): a hidden heat 0..100 read as four levels.
export type MoodCause = 'ignoreTruth' | 'dodgeLie' | 'recalc' | 'cancelled' | 'followTruth' | 'followLie' | 'onTime';

const GAIN: Partial<Record<MoodCause, number>> = { ignoreTruth: 10, dodgeLie: 5, recalc: 3, cancelled: 10 };
const LOSS: Partial<Record<MoodCause, number>> = { followTruth: 2, followLie: 2, onTime: 6 };
const IGNORE_REPEAT = 13; // ignoreTruth from the 2nd time in one delivery
const DELIVERY_CAP = 45; // most heat one delivery can add: two or three deliberately defiant deliveries reach Küplere binmiş
const RECALC_GAP = 10; // s between counted recalcs
// Following calms her, but at most this much per delivery: long legs must not out-weigh the capped anger.
const FOLLOW_LOSS_CAP = 14;
const COOL_PER_S = 1 / 25; // while driving on the route she called
const CARRY: Record<YoldasMood, number> = { 0: 5, 1: 15, 2: 30, 3: 40 }; // start heat by last shift's final level
const HAPPY_STREAK = 3;

const FLOOR: Record<YoldasMood, number> = { 0: 0, 1: 25, 2: 50, 3: 75 }; // lowest heat of each level
const HYSTERESIS = 5; // a level only drops this far below its floor, so the lines don't flip-flop

const levelOf = (heat: number): YoldasMood => (heat >= 75 ? 3 : heat >= 50 ? 2 : heat >= 25 ? 1 : 0);

export function createMood() {
  let heat = CARRY[0];
  let gained = 0;
  let ignored = 0;
  let streak = 0;
  let recalcGap = 0;
  let followLost = 0;
  let level: YoldasMood = levelOf(heat);

  function settle() {
    const up = levelOf(heat);
    if (up > level) level = up;
    while (level > 0 && heat < FLOOR[level] - HYSTERESIS) level = (level - 1) as YoldasMood;
  }

  return {
    level: () => level,
    happy: () => level === 0 && streak >= HAPPY_STREAK,
    startShift(lastEndLevel: YoldasMood) {
      heat = CARRY[lastEndLevel];
      level = levelOf(heat);
      followLost = 0;
      gained = 0;
      ignored = 0;
      streak = 0;
      recalcGap = 0;
    },
    startDelivery() {
      followLost = 0;
      gained = 0;
      ignored = 0;
    },
    apply(cause: MoodCause, gainMul: number) {
      if (cause === 'followTruth' || cause === 'followLie') streak++;
      else if (cause === 'ignoreTruth' || cause === 'dodgeLie') streak = 0;
      if (cause === 'recalc') {
        if (recalcGap > 0) return;
        recalcGap = RECALC_GAP;
      }
      let gain = GAIN[cause] ?? 0;
      if (cause === 'ignoreTruth' && ++ignored > 1) gain = IGNORE_REPEAT;
      if (gain > 0) {
        const g = Math.min(gain * gainMul, Math.max(0, DELIVERY_CAP - gained));
        gained += g;
        heat = Math.min(100, heat + g);
      }
      let loss = LOSS[cause] ?? 0;
      if (cause === 'followTruth' || cause === 'followLie') {
        loss = Math.min(loss, Math.max(0, FOLLOW_LOSS_CAP - followLost));
        followLost += loss;
      }
      heat = Math.max(0, heat - loss);
      settle();
    },
    // A streak breaks on distrust only; skipping a safe detour is distrust too.
    breakStreak() {
      streak = 0;
    },
    tick(dt: number, onRoute: boolean) {
      recalcGap -= dt;
      if (onRoute) heat = Math.max(0, heat - COOL_PER_S * dt);
      settle();
    },
  };
}

export type MoodState = ReturnType<typeof createMood>;
