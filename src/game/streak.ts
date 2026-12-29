// Days in a row with a finished shift or Daily Route, by the player's own calendar. Plain TS.
import { readJSON, writeJSON } from '../storage';

const KEY = 'mfh.streak.v1';
const DAY_MS = 86_400_000;
const PARDON_EVERY = 7; // days: one missed day is forgiven, and the next one not before this

interface Run { days: number; last: number } // last: local day number of the latest day played
interface Save extends Run {
  pardoned: number; // local day a missed day was last forgiven
  before: Run | null; // the run that ended last: a clock set ahead and back again must not cost it
}
export interface Streak { days: number; today: boolean } // today: already played

// The number of a calendar day: whole days apart whatever the time zone or summer time does.
const localDay = (d: Date): number => Math.round(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / DAY_MS);

const fresh = (): Save => ({ days: 0, last: 0, pardoned: -PARDON_EVERY, before: null });
const isRun = (v: unknown): v is Run => !!v && Number.isFinite((v as Run).days) && Number.isFinite((v as Run).last);
function read(): Save {
  const v = readJSON<Save | null>(KEY, null);
  if (!isRun(v)) return fresh();
  const { days, last, pardoned, before } = v as Partial<Save> & Run;
  return { days, last, pardoned: Number.isFinite(pardoned) ? pardoned! : -PARDON_EVERY, before: isRun(before) ? before : null };
}

// Does playing on `day` go on with this run?
function holds(s: Save, run: Run, day: number): boolean {
  const gap = day - run.last;
  return gap <= 1 || (gap === 2 && day - s.pardoned >= PARDON_EVERY);
}

export function streak(now = new Date()): Streak {
  const s = read();
  const day = localDay(now);
  return { days: s.days > 0 && holds(s, s, day) ? s.days : 0, today: s.last === day };
}

export function playDay(now = new Date()): Streak {
  const s = read();
  const day = localDay(now);
  if (day < s.last && s.before && s.before.last <= day) [s.days, s.last, s.before] = [s.before.days, s.before.last, null];
  if (day < s.last) s.last = day; // the clock went back: the same run, counted on from here
  else if (day > s.last) {
    const on = s.days > 0 && holds(s, s, day);
    if (on && day - s.last === 2) s.pardoned = day;
    if (!on && s.days > 0) s.before = { days: s.days, last: s.last };
    s.days = on ? s.days + 1 : 1;
    s.last = day;
  }
  writeJSON(KEY, s);
  return { days: s.days, today: true };
}
