import { readJSON, writeJSON } from '../storage';

// Shuffle bags for spoken lines: every variant of a pool plays once before any of them repeats, and the last one of a
// round never opens the next. Bags are kept across shifts. A bag only decides which variant is said, never whether
// something is said, so nobody goes quiet to avoid a repeat.
const KEY = 'mfh.lineBags';

interface Bag {
  n: number; // pool size the bag was filled for; a pool that grew or shrank starts a fresh bag
  left: number[];
  last: number;
}

const bags = readJSON<Record<string, Bag>>(KEY, {});

// prefer: among the variants still in the bag, take one it accepts if there is any (e.g. a clip already decoded).
export function pickIndex(key: string, n: number, rand: () => number = Math.random, prefer?: (i: number) => boolean): number {
  if (n <= 1) return 0;
  let bag = bags[key];
  if (!bag || bag.n !== n || bag.left.some((i) => i >= n)) bag = bags[key] = { n, left: [], last: -1 };
  if (!bag.left.length) bag.left = [...Array(n).keys()];
  let choices = bag.left.length > 1 ? bag.left.filter((i) => i !== bag.last) : bag.left;
  const liked = prefer ? choices.filter(prefer) : [];
  if (liked.length) choices = liked;
  const i = choices[Math.min(choices.length - 1, Math.floor(rand() * choices.length))];
  bag.left = bag.left.filter((x) => x !== i);
  bag.last = i;
  writeJSON(KEY, bags);
  return i;
}

export const pickFrom = <T>(key: string, list: readonly T[], rand?: () => number): T => list[pickIndex(key, list.length, rand)];
