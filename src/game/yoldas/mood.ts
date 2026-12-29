import type { YoldasMood } from '../types';

// YOLDAŞ mood (GDD §2.0.2): a hidden heat 0..100 read as four levels. Doubting her is the game, so a few wrong turns in
// a shift leave her calm, doubting every other call takes minutes to make her furious, and calming her down is slow too.
export type MoodCause = 'ignoreTruth' | 'dodgeLie' | 'cancelled' | 'followTruth' | 'followLie' | 'onTime';

const IGNORED = 12; // an honest call not listened to
const IGNORE_GAP = 6; // s after it, less than one junction, in which another doesn't count
const EXCUSE = 12; // s after her own lie in which one doubt is forgiven
const FOLLOWED = 1.5; // cooler for each call listened to…
const FOLLOWED_FURIOUS = 1; // …less while Küplere binmiş: one good turn must not end that
const CANCELLED = 10;
const ON_TIME = 8;
const CARRY: Record<YoldasMood, number> = { 0: 5, 1: 10, 2: 20, 3: 30 }; // start heat by last shift's final level
const HAPPY_STREAK = 3;

const FLOOR: Record<YoldasMood, number> = { 0: 0, 1: 25, 2: 50, 3: 75 }; // lowest heat of each level
const HYSTERESIS = 5; // a level only drops this far below its floor, so the lines don't flip-flop
const TROUBLE_HEAT = 60; // a morning of her own trouble: Sinirli, two ignored calls from Küplere binmiş, about one obedient delivery from calm

const levelOf = (heat: number): YoldasMood => (heat >= 75 ? 3 : heat >= 50 ? 2 : heat >= 25 ? 1 : 0);

// locked: the player's "always furious" setting. The real heat goes on underneath and is back when it is switched off.
export function createMood(locked: () => boolean) {
  let heat = CARRY[0];
  let streak = 0; // calls followed in a row
  let gap = 0;
  let excused = 0; // s left in which the next doubt is her own fault
  let level: YoldasMood = levelOf(heat);

  function settle() {
    const up = levelOf(heat);
    if (up > level) level = up;
    while (level > 0 && heat < FLOOR[level] - HYSTERESIS) level = (level - 1) as YoldasMood;
  }

  function set(to: number) {
    heat = to;
    level = levelOf(heat);
  }

  function ignored() {
    streak = 0;
    if (gap > 0) return;
    gap = IGNORE_GAP;
    if (excused > 0) excused = 0;
    else heat += IGNORED;
  }

  return {
    level: (): YoldasMood => (locked() ? 3 : level),
    real: () => level,
    happy: () => !locked() && level === 0 && streak >= HAPPY_STREAK,
    startShift(lastEndLevel: YoldasMood) {
      set(CARRY[lastEndLevel]);
      streak = 0;
      gap = 0;
      excused = 0;
    },
    trouble: () => set(TROUBLE_HEAT),
    heat: () => heat,
    restore: set,
    apply(cause: MoodCause) {
      if (cause === 'ignoreTruth') ignored();
      else if (cause === 'cancelled') heat += CANCELLED;
      else if (cause === 'onTime') heat -= ON_TIME;
      else if (cause !== 'dodgeLie') {
        streak++;
        heat -= level === 3 ? FOLLOWED_FURIOUS : FOLLOWED;
      }
      if (cause === 'followLie' || cause === 'dodgeLie') excused = EXCUSE;
      heat = Math.max(0, Math.min(100, heat));
      settle();
    },
    tick(dt: number) {
      gap -= dt;
      excused -= dt;
    },
  };
}
