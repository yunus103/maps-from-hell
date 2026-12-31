// The working week (GDD §2.0.3): 3-5 shifts with one income target. Reaching it ends the week, promotes the player and
// opens YOLDAŞ's safe. Saved between shifts: how far the week is, which roads are closed in it, what is known and held. Plain TS.
import { isNumber, isText, listOf, readRecord, writeJSON } from '../storage';
import type { EdgeId, UpdateId } from './types';

const KEY = 'mfh.week.v1';

// The owner makes about 1100 ₺ in a first shift (Dec 28), careerSim's average player about 700.
const WEEKS: { shifts: number; target: number }[] = [
  { shifts: 3, target: 2000 },
  { shifts: 3, target: 2700 },
  { shifts: 4, target: 3700 },
  { shifts: 4, target: 4400 },
  { shifts: 5, target: 6000 },
];
export const LAST_WEEK = WEEKS.length; // reaching this one is the finale; weeks go on after it
export const RETRY_CUT = 0.15; // off the target while a missed week is played again; the same cut however often
const LOAN_SHARE = 0.1; // of the target: a week that ends this close is made up out of YOLDAŞ's safe, if there is enough in it
const LATER_GROWTH = 1.12; // × target per week after the finale...
// ...up to here (week 8): the raise stops at the last rank, so the income does too. careerSim's average player makes
// 8000-10000 ₺ in a full week by then, the weak one 6400-7900.
const LATER_MAX = 8400;
export const BET_PAY = 500; // ₺ out of YOLDAŞ's pocket for winning her bet (Save.bet)
const BET_ROUND = 50;
export const MAX_RANK = WEEKS.length;
export const RAISE_PER_RANK = 0.15;

export function weekRule(week: number): { shifts: number; target: number } {
  const last = WEEKS[LAST_WEEK - 1];
  if (week <= LAST_WEEK) return WEEKS[week - 1];
  return { shifts: last.shifts, target: Math.min(LATER_MAX, Math.round((last.target * LATER_GROWTH ** (week - LAST_WEEK)) / 100) * 100) };
}

export interface WeekView {
  week: number; // 1..
  shift: number; // the shift being worked or next to work, 1..shifts
  shifts: number;
  target: number; // ₺
  earned: number; // ₺ in this week's finished shifts; spending does not lower it
  bet?: number; // ₺ to have earned by the week's end to win YOLDAŞ's bet; only once the target is reached with shifts left
}

export interface WeekResult {
  view: WeekView; // the week as this shift left it (shift = the one just worked)
  status: 'running' | 'reached' | 'missed'; // missed only after the week's last shift
  safePaid: number; // ₺ the player got out of YOLDAŞ's safe (reached)
  loan: number; // ₺ of the target she made up out of the safe first; 0 = reached without her, or not at all
  safeLeft: number; // ₺ in it afterwards
  rankBefore: number;
  rankAfter: number;
  finale: boolean; // the last week of the story was just reached for the first time
  bet?: 'on' | 'won' | 'lost'; // on: made by this shift; won, lost: settled with the week
}

interface Save {
  week: number;
  done: number; // finished shifts this week
  earned: number;
  safe: number; // ₺ in YOLDAŞ's safe; carries over a missed week
  retry: number; // 1 while a missed week is played again
  seed: number; // closed-road layout of the week
  roads: EdgeId[]; // closed roads found this week
  updates: UpdateId[]; // YOLDAŞ updates in force, oldest first
  seen: UpdateId[]; // updates already had, for "no repeats until the others had their turn"
  cards: UpdateId[]; // the player's cards this week
  updatedFor: number; // the last shift of this week that got its update
  picked: number; // cards chosen this week
  lastCards: UpdateId[]; // last week's cards, until one of them is carried over
  finaleDue: number; // 1 from winning the story's last week until its final scene has played: a reload must not skip it
  // The story's last week runs its full length. Reaching its target early used to leave shifts with nothing to play for:
  // she bets that the rest won't be as good as the shifts so far. ₺ of the whole week to beat, 0 = no bet. Losing costs nothing.
  bet: number;
  betWon: number; // 1 for good: the title on the finale's card
  lift: number; // 1: a code (codes.ts) has this week reached when the shift at hand ends
}

const newSeed = () => 1 + Math.floor(Math.random() * 0x7ffffffe); // never the FTUE layout (0)
const fresh = (): Save => ({ week: 1, done: 0, earned: 0, safe: 0, retry: 0, seed: newSeed(), roads: [], updates: [], seen: [], cards: [], updatedFor: 0, picked: 0, lastCards: [], finaleDue: 0, bet: 0, betWon: 0, lift: 0 });

function read(): Save {
  const s = readRecord(KEY, fresh());
  if (!Number.isInteger(s.week) || s.week < 1) return fresh();
  for (const k of ['updates', 'seen', 'cards', 'lastCards'] as const) s[k] = listOf(s[k], isText) as UpdateId[];
  s.roads = listOf(s.roads, isNumber);
  s.done = Math.min(Math.max(0, Math.floor(s.done)), weekRule(s.week).shifts - 1); // a week may have got shorter since
  return s;
}

const save = read();
const listeners = new Set<() => void>();
export const onWeekChange = (f: () => void) => void listeners.add(f);

function commit() {
  writeJSON(KEY, save);
  for (const f of listeners) f();
}

function currentRule(): { shifts: number; target: number } {
  const { shifts, target } = weekRule(save.week);
  return { shifts, target: save.retry ? Math.round((target * (1 - RETRY_CUT)) / 10) * 10 : target };
}

export function weekView(): WeekView {
  const { shifts, target } = currentRule();
  return { week: save.week, shift: save.done + 1, shifts, target, earned: save.earned, ...(save.bet ? { bet: save.bet } : {}) };
}
export const betWon = (): boolean => save.betWon > 0;

// Every reached week is one promotion.
export const weekRank = (): number => Math.min(MAX_RANK, save.week - 1);
export const payRaise = (): number => 1 + RAISE_PER_RANK * weekRank();
export const weekSeed = (): number => save.seed;
export const hasWorkedAWeek = (): boolean => save.week > 1 || save.done > 0 || save.retry > 0; // a shift of it was finished
export const savedSafe = (): number => save.safe;

export const knownRoads = (): readonly EdgeId[] => save.roads;
export function learnRoad(edge: EdgeId) {
  if (save.roads.includes(edge)) return;
  save.roads.push(edge);
  commit();
}

export const weekUpdates = (): readonly UpdateId[] => save.updates;
export const seenUpdates = (): readonly UpdateId[] => save.seen;
export const updateDue = (): boolean => save.updatedFor <= save.done; // the shift at hand has no update yet
export const weekCards = (): readonly UpdateId[] => save.cards;
export const finaleDue = (): boolean => save.finaleDue > 0;
export function finalePlayed() {
  if (!save.finaleDue) return;
  save.finaleDue = 0;
  commit();
}
export const lastWeekCards = (): readonly UpdateId[] => save.lastCards;
// One card a shift. A shift quit and started again owes nothing twice.
export const cardDue = (): boolean => save.picked <= save.done;
export const cardsPicked = (): number => save.picked;
export function setWeekUpdates(updates: readonly UpdateId[], seen: readonly UpdateId[]) {
  save.updates = [...updates];
  save.seen = [...seen];
  save.updatedFor = save.done + 1;
  commit();
}
export function setWeekCards(cards: readonly UpdateId[]) {
  save.cards = [...cards];
  save.picked++;
  commit();
}
export function carryCard(card: UpdateId) {
  save.cards = [card];
  save.lastCards = [];
  commit();
}

function clearWeek() {
  Object.assign(save, { done: 0, earned: 0, seed: newSeed(), roads: [], updates: [], cards: [], updatedFor: 0, picked: 0, lastCards: save.cards, bet: 0, lift: 0 });
}

/**
 * One rank up without the income (codes.ts). A rank is a reached week, so the week goes with it, and the story's last one
 * still owes its finale. In the middle of a shift that would pull the week out from under it: there the shift's end does
 * it, with everything a promotion shows. Null: there is no rank left.
 */
export function liftWeek(midShift: boolean): 'now' | 'later' | null {
  if (weekRank() >= MAX_RANK) return null;
  if (midShift) save.lift = 1;
  else {
    if (save.week === LAST_WEEK) save.finaleDue = 1;
    save.week++;
    save.retry = 0;
    clearWeek();
  }
  commit();
  return midShift ? 'later' : 'now';
}

// A finished shift (not the Daily Route, not one quit from the menu): its income, and what the safe holds after it.
// A week that ends clears its updates, cards and closed roads; its cards wait in lastCards for the one carried over.
export function finishShift(income: number, safe: number): WeekResult {
  const rankBefore = weekRank();
  const { shifts, target } = currentRule();
  save.done++;
  save.earned = Math.max(0, save.earned + Math.round(income));
  save.safe = Math.round(safe);
  const short = target - save.earned;
  const lastShift = save.done >= shifts;
  const newBet = save.week === LAST_WEEK && !lastShift && short <= 0 && !save.bet && !save.lift;
  if (newBet) save.bet = Math.round((save.earned * shifts) / save.done / BET_ROUND) * BET_ROUND;
  const view: WeekView = { week: save.week, shift: save.done, shifts, target, earned: save.earned, ...(save.bet ? { bet: save.bet } : {}) };
  // Once per week number at most: it reaches the week, and a reached week never comes back.
  const loan = lastShift && !save.lift && short > 0 && short <= target * LOAN_SHARE && short <= save.safe ? short : 0;
  const reached = short <= 0 || loan > 0 || save.lift > 0;
  // The story's last week runs its full length: its visits and finale come before the final scene.
  if (!lastShift && !save.lift && !(reached && save.week !== LAST_WEEK)) {
    commit();
    return { view, status: 'running', safePaid: 0, loan, safeLeft: save.safe, rankBefore, rankAfter: rankBefore, finale: false, ...(newBet ? { bet: 'on' } : {}) };
  }
  const safePaid = reached ? save.safe - loan : 0;
  const finale = reached && save.week === LAST_WEEK;
  const bet = !save.bet ? {} : { bet: save.earned >= save.bet ? 'won' : 'lost' } as const;
  if (bet.bet === 'won') save.betWon = 1;
  if (finale) save.finaleDue = 1;
  if (reached) {
    save.week++;
    save.safe = 0;
  }
  save.retry = reached ? 0 : 1;
  clearWeek();
  commit();
  return { view, status: reached ? 'reached' : 'missed', safePaid, loan, safeLeft: save.safe, rankBefore, rankAfter: weekRank(), finale, ...bet };
}
