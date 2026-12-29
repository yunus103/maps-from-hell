import type { LineId, ShiftModifiers, Turn } from '../types';
import { LINES } from '../lines';

// Dosing of the voice updates' own directions (rhyme, auntie, 1987, percent, comments, second voice, premium lock).
// There are two to four takes per direction for some 60-100 calls a shift, so a take rests after it was heard and most
// calls stay her plain ones. A joke says nothing about a lie: it is drawn alike for both.
const SHARE = 1 / 3; // of the calls that could be one, per update in force
const SHARE_STRAIGHT = 1 / 8; // "go straight" comes too often to be a joke each time
const OPENERS = 3; // the first calls of a shift always are: the update shows itself
const REST = 185; // s of driving before the same take may be heard again

export interface Joke { id: LineId; take: number }

const RHYMES = ['', '_2', '_3'] as const;
type Said = Exclude<Turn, 'uturn'>;
// Everything each update can say for a direction. Angry she drops the put-on voices.
function pools(mods: ShiftModifiers, said: Said, angry: boolean): LineId[][] {
  const out: LineId[][] = [];
  if (mods.teyzeVoice && !angry) out.push([`tz_${said}`]);
  if (mods.rhyme && !angry) out.push(RHYMES.map((r): LineId => `rhyme_${said}${r}`));
  if (mods.oldMap) out.push([`old_${said}`]);
  if (mods.confidence) out.push([`conf_${said}`]);
  return out;
}

export function createJokes() {
  const heard = new Map<string, number>(); // take -> clock it was last said
  let openers = OPENERS;
  const key = (j: Joke) => `${j.id}#${j.take}`;

  // A rested take of these lines, null when all of them were heard too recently.
  function rested(ids: readonly LineId[], now: number, rnd: () => number): Joke | null {
    const free = ids
      .flatMap((id) => [LINES[id].text, ...(LINES[id].variants ?? [])].map((_, take): Joke => ({ id, take })))
      .filter((j) => now - (heard.get(key(j)) ?? -Infinity) >= REST);
    return free.length ? free[Math.floor(rnd() * free.length)] : null;
  }

  const due = (said: Said, updates: number, rnd: () => number) =>
    rnd() < 1 - (1 - (said === 'straight' ? SHARE_STRAIGHT : SHARE)) ** updates || openers > 0;

  return {
    rested,
    // The updates' way of saying this direction, or null for her plain call.
    direction(mods: ShiftModifiers, said: Said, angry: boolean, now: number, rnd: () => number): Joke | null {
      const from = pools(mods, said, angry);
      if (!from.length || !due(said, from.length, rnd)) return null;
      const first = Math.floor(rnd() * from.length);
      for (let i = 0; i < from.length; i++) {
        const j = rested(from[(first + i) % from.length], now, rnd);
        if (j) return j;
      }
      return null;
    },
    // The Merge Update's second voice introducing itself.
    second(said: Said, now: number, rnd: () => number): Joke | null {
      return due(said, 1, rnd) ? rested([`mrg_${said}`], now, rnd) : null;
    },
    said(j: Joke, now: number) {
      heard.set(key(j), now);
      openers--;
    },
    reset() {
      heard.clear();
      openers = OPENERS;
    },
  };
}
