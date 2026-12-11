import type { LineId, TellKind, Turn, YoldasMood } from '../types';

// Tells (GDD §2.7): lies carry one most of the time; honest calls only slip one when YOLDAŞ is angry.
const HONEST_TELL: Record<YoldasMood, number> = { 0: 0, 1: 0, 2: 0.03, 3: 0.06 };
const STAMMER: Record<YoldasMood, number> = { 0: 0, 1: 0, 2: 0.2, 3: 0.3 };
const HAPPY_TELL = 0.95;

export function lieTellChance(level: number, mood: YoldasMood, happy: boolean, tellMul: number): number {
  let p = happy ? HAPPY_TELL : Math.max(0.7, level <= 1 ? 0.9 : 0.9 - (0.15 * (level - 1)) / 4);
  if (mood === 2) p -= 0.05;
  else if (mood === 3) p -= 0.1;
  return p * tellMul;
}

export const honestTellChance = (mood: YoldasMood) => HONEST_TELL[mood];

// Angry stammer on an honest call: mood noise, not a tell.
export const stammerChance = (mood: YoldasMood) => STAMMER[mood];

export function pickTell(said: Turn, level: number, rnd: () => number): TellKind {
  if (said === 'uturn') return 'glitch';
  const r = rnd();
  // Early on the loudest tell (hesitation) dominates so players learn it first.
  if (level < 3) return r < 0.5 ? 'hesitate' : r < 0.7 ? 'suggest' : r < 0.85 ? 'precise' : 'glitch';
  return r < 0.25 ? 'hesitate' : r < 0.5 ? 'suggest' : r < 0.75 ? 'precise' : 'glitch';
}

// Spoken line of a tell (glitch has none: it is the phone, not the voice).
export function tellLine(said: 'left' | 'right' | 'straight', tell: TellKind, mood: YoldasMood): LineId | null {
  const x = mood >= 2 ? '_x' : '';
  if (tell === 'hesitate') return `hes_${said}${x}` as LineId;
  if (tell === 'suggest') return `sug_${said}${x}` as LineId;
  if (tell === 'precise') return `pre_${said}`;
  return null;
}
