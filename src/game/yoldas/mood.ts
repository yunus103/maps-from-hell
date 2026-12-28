import type { YoldasMood } from '../types';

// YOLDAŞ mood (GDD §2.0.2): a hidden heat 0..100 read as four levels. About three honest calls ignored in one delivery
// make her Sinirli, going on like that Küplere binmiş; a driver who defies her on purpose gets there in the first one.
export type MoodCause = 'ignoreTruth' | 'dodgeLie' | 'recalc' | 'cancelled' | 'followTruth' | 'followLie' | 'onTime';

const GAIN: Partial<Record<MoodCause, number>> = { ignoreTruth: 20, dodgeLie: 4, recalc: 3, cancelled: 10 };
const IGNORE_REPEAT = 24; // ignoreTruth from the 2nd time in one delivery
const LOSS: Partial<Record<MoodCause, number>> = { followTruth: 2, followLie: 2, onTime: 8 };
const GRUDGE = 25; // s after being ignored before anything calms her: one good turn doesn't undo the last bad one
const FOLLOW_LOSS_CAP = 20; // per delivery, so a long leg doesn't wipe everything out
const RECALC_GAP = 10; // s between counted recalcs
const COOL_PER_S = 1 / 25; // while driving on the route she called, the grudge gone
const CARRY: Record<YoldasMood, number> = { 0: 5, 1: 15, 2: 30, 3: 40 }; // start heat by last shift's final level
const HAPPY_STREAK = 3;

const FLOOR: Record<YoldasMood, number> = { 0: 0, 1: 25, 2: 50, 3: 75 }; // lowest heat of each level
const HYSTERESIS = 5; // a level only drops this far below its floor, so the lines don't flip-flop
const TROUBLE_HEAT = 62; // a morning of her own trouble: Sinirli, about one obedient delivery from calming down

const levelOf = (heat: number): YoldasMood => (heat >= 75 ? 3 : heat >= 50 ? 2 : heat >= 25 ? 1 : 0);

export function createMood() {
  let heat = CARRY[0];
  let ignored = 0;
  let streak = 0; // calls followed in a row
  let grudge = 0;
  let recalcGap = 0;
  let followLost = 0;
  let level: YoldasMood = levelOf(heat);

  function settle() {
    const up = levelOf(heat);
    if (up > level) level = up;
    while (level > 0 && heat < FLOOR[level] - HYSTERESIS) level = (level - 1) as YoldasMood;
  }

  function startDelivery() {
    followLost = 0;
    ignored = 0;
  }

  function set(to: number) {
    heat = to;
    level = levelOf(heat);
  }

  return {
    level: () => level,
    happy: () => level === 0 && streak >= HAPPY_STREAK,
    startShift(lastEndLevel: YoldasMood) {
      set(CARRY[lastEndLevel]);
      startDelivery();
      streak = 0;
      grudge = 0;
      recalcGap = 0;
    },
    startDelivery,
    trouble: () => set(TROUBLE_HEAT),
    apply(cause: MoodCause, gainMul: number) {
      const followed = cause === 'followTruth' || cause === 'followLie';
      if (followed) streak++;
      else if (cause === 'ignoreTruth' || cause === 'dodgeLie') streak = 0;
      if (cause === 'recalc') {
        if (recalcGap > 0) return;
        recalcGap = RECALC_GAP;
      }
      let gain = GAIN[cause] ?? 0;
      if (cause === 'ignoreTruth') {
        grudge = GRUDGE;
        if (++ignored > 1) gain = IGNORE_REPEAT;
      }
      heat = Math.min(100, heat + gain * gainMul);
      let loss = LOSS[cause] ?? 0;
      if (followed) {
        loss = grudge > 0 ? 0 : Math.min(loss, FOLLOW_LOSS_CAP - followLost);
        followLost += loss;
      }
      heat = Math.max(0, heat - loss);
      settle();
    },
    tick(dt: number, onRoute: boolean) {
      recalcGap -= dt;
      grudge -= dt;
      if (onRoute && grudge <= 0) heat = Math.max(0, heat - COOL_PER_S * dt);
      settle();
    },
  };
}
