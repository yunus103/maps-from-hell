// The working week (GDD §2.0.3): 3-5 shifts with one income target. Reaching it promotes the player and opens YOLDAŞ's
// safe. Saved between shifts: how far the week is, which roads are closed in it, what is known and held. Plain TS.
import { readJSON, writeJSON } from '../storage';
import type { EdgeId, UpdateId } from './types';

const KEY = 'mfh.week.v1';

// Starting values from the owner's design talk, tuned by playing.
const WEEKS: { shifts: number; target: number }[] = [
  { shifts: 3, target: 2500 },
  { shifts: 3, target: 3300 },
  { shifts: 4, target: 5000 },
  { shifts: 4, target: 5800 },
  { shifts: 5, target: 8000 },
];
export const LAST_WEEK = WEEKS.length; // reaching this one is the finale; weeks go on after it
const LATER_GROWTH = 1.12; // × target per week after the finale
export const MAX_RANK = WEEKS.length;
export const RAISE_PER_RANK = 0.15;

export function weekRule(week: number): { shifts: number; target: number } {
  const last = WEEKS[LAST_WEEK - 1];
  if (week <= LAST_WEEK) return WEEKS[week - 1];
  return { shifts: last.shifts, target: Math.round((last.target * LATER_GROWTH ** (week - LAST_WEEK)) / 100) * 100 };
}

export interface WeekView {
  week: number; // 1..
  shift: number; // the shift being worked or next to work, 1..shifts
  shifts: number;
  target: number; // ₺
  earned: number; // ₺ in this week's finished shifts; spending does not lower it
}

export interface WeekResult {
  view: WeekView; // the week as this shift left it (shift = the one just worked)
  status: 'running' | 'reached' | 'missed'; // reached and missed only after the week's last shift
  safePaid: number; // ₺ the player got out of YOLDAŞ's safe (reached)
  safeLeft: number; // ₺ in it afterwards
  rankBefore: number;
  rankAfter: number;
  finale: boolean; // the last week of the story was just reached for the first time
}

interface Save {
  week: number;
  done: number; // finished shifts this week
  earned: number;
  safe: number; // ₺ in YOLDAŞ's safe; carries over a missed week
  seed: number; // closed-road layout of the week
  roads: EdgeId[]; // closed roads found this week
  updates: UpdateId[]; // YOLDAŞ updates in force, oldest first
  seen: UpdateId[]; // updates already had, for "no repeats until the others had their turn"
  cards: UpdateId[]; // the player's cards this week
}

const newSeed = () => 1 + Math.floor(Math.random() * 0x7ffffffe); // never the FTUE layout (0)
const fresh = (): Save => ({ week: 1, done: 0, earned: 0, safe: 0, seed: newSeed(), roads: [], updates: [], seen: [], cards: [] });

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  return v && typeof v.week === 'number' && v.week >= 1 ? { ...fresh(), ...v } : fresh();
}

const save = read();
const listeners = new Set<() => void>();
export const onWeekChange = (f: () => void) => void listeners.add(f);

function commit() {
  writeJSON(KEY, save);
  for (const f of listeners) f();
}

export function weekView(): WeekView {
  const { shifts, target } = weekRule(save.week);
  return { week: save.week, shift: save.done + 1, shifts, target, earned: save.earned };
}

// Every reached week is one promotion.
export const weekRank = (): number => Math.min(MAX_RANK, save.week - 1);
export const payRaise = (): number => 1 + RAISE_PER_RANK * weekRank();
export const weekSeed = (): number => save.seed;
export const savedSafe = (): number => save.safe;

export const knownRoads = (): readonly EdgeId[] => save.roads;
export function learnRoad(edge: EdgeId) {
  if (save.roads.includes(edge)) return;
  save.roads.push(edge);
  commit();
}

export const weekUpdates = (): readonly UpdateId[] => save.updates;
export const seenUpdates = (): readonly UpdateId[] => save.seen;
export const weekCards = (): readonly UpdateId[] => save.cards;
export function setWeekUpdates(updates: readonly UpdateId[], seen: readonly UpdateId[]) {
  save.updates = [...updates];
  save.seen = [...seen];
  commit();
}
export function setWeekCards(cards: readonly UpdateId[]) {
  save.cards = [...cards];
  commit();
}

// A finished shift (not the Daily Route, not one quit from the menu): its income, and what the safe holds after it.
// A week that ends clears its updates, cards and closed roads; the caller may put a carried card back afterwards.
export function finishShift(income: number, safe: number): WeekResult {
  const rankBefore = weekRank();
  const { shifts, target } = weekRule(save.week);
  save.done++;
  save.earned = Math.max(0, save.earned + Math.round(income));
  save.safe = Math.round(safe);
  const view: WeekView = { week: save.week, shift: save.done, shifts, target, earned: save.earned };
  if (save.done < shifts) {
    commit();
    return { view, status: 'running', safePaid: 0, safeLeft: save.safe, rankBefore, rankAfter: rankBefore, finale: false };
  }
  const reached = save.earned >= target;
  const safePaid = reached ? save.safe : 0;
  if (reached) {
    save.week++;
    save.safe = 0;
  }
  Object.assign(save, { done: 0, earned: 0, seed: newSeed(), roads: [], updates: [], cards: [] });
  commit();
  return { view, status: reached ? 'reached' : 'missed', safePaid, safeLeft: save.safe, rankBefore, rankAfter: weekRank(), finale: reached && view.week === LAST_WEEK };
}
