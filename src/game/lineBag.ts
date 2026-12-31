import { isNumber, readJSON, recordOf, writeJSON } from '../storage';

// Shuffle bags for spoken lines: every variant of a pool plays once before any of them repeats, and the last one of a
// round never opens the next. Bags are kept across shifts. A bag only decides which variant is said, never whether
// something is said, so nobody goes quiet to avoid a repeat.
const KEY = 'mfh.lineBags';

interface Bag {
  n: number; // pool size the bag was filled for; a pool that grew or shrank starts a fresh bag
  left: number[];
  last: number;
}

const isBag = (v: unknown): v is Bag => {
  const b = v as Bag | null;
  return isNumber(b?.n) && isNumber(b.last) && Array.isArray(b.left) && b.left.every((i) => Number.isInteger(i) && i >= 0);
};
const bags = recordOf(readJSON<unknown>(KEY, null), isBag);

// only: nothing but the variants it accepts, even ahead of their turn in the bag (e.g. no longer than there is time for).
export function pickIndex(key: string, n: number, rand: () => number = Math.random, only?: (i: number) => boolean): number {
  if (n <= 1) return 0;
  let bag = bags[key];
  if (!bag || bag.n !== n || bag.left.some((i) => i >= n)) bag = bags[key] = { n, left: [], last: -1 };
  if (!bag.left.length) bag.left = [...Array(n).keys()];
  let choices = bag.left.length > 1 ? bag.left.filter((i) => i !== bag.last) : bag.left;
  if (only) {
    const { last } = bag;
    const allowed = [...Array(n).keys()].filter(only);
    const left = choices.filter(only);
    if (allowed.length) choices = left.length ? left : allowed.length > 1 ? allowed.filter((i) => i !== last) : allowed;
  }
  const i = choices[Math.min(choices.length - 1, Math.floor(rand() * choices.length))];
  bag.left = bag.left.filter((x) => x !== i);
  bag.last = i;
  writeJSON(KEY, bags);
  return i;
}

export const pickFrom = <T>(key: string, list: readonly T[], rand?: () => number): T => list[pickIndex(key, list.length, rand)];
