import type { LineId, TellKind, Turn, YoldasMood } from '../types';

// Tells (GDD §2.0.1): never certain. Some lies carry one and some honest calls too, in every mood alike.
const LIE_TELL = 1 / 3;
const HONEST_TELL = 0.1;
const HONEST_TELL_STRAIGHT = 0.05; // straight calls are rarely lies, and without a tell they are not even spoken
const STAMMER: Record<YoldasMood, number> = { 0: 0, 1: 0, 2: 0.2, 3: 0.3 };

// excuse: a plain call with a made-up reason right after it.
export type Tell = TellKind | 'excuse';

export const tellChance = (lie: boolean, said: Turn, tellMul: number) =>
  lie ? LIE_TELL * tellMul : said === 'straight' ? HONEST_TELL_STRAIGHT : HONEST_TELL;

// Angry stammer: mood noise, lie or not.
export const stammerChance = (mood: YoldasMood) => STAMMER[mood];

export function pickTell(said: Turn, mood: YoldasMood, rnd: () => number): Tell {
  if (said === 'uturn') return 'glitch';
  const r = rnd();
  if (mood <= 1 && r < 0.3) return 'excuse'; // the reasons are written for a sweet voice
  const q = mood <= 1 ? (r - 0.3) / 0.7 : r;
  return q < 0.4 ? 'hesitate' : q < 0.65 ? 'suggest' : q < 0.85 ? 'precise' : 'glitch';
}

// Spoken line of a tell (glitch has none: it is the phone, not the voice; an excuse follows the plain call).
export function tellLine(said: 'left' | 'right' | 'straight', tell: Tell, mood: YoldasMood): LineId | null {
  const x = mood >= 2 ? '_x' : '';
  if (tell === 'hesitate') return `hes_${said}${x}` as LineId;
  if (tell === 'suggest') return `sug_${said}${x}` as LineId;
  if (tell === 'precise') return `pre_${said}`;
  return null;
}
