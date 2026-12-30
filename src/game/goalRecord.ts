// What the dares leave behind between shifts: the stamps, which ones came lately and how hard the next one may be.
import { readJSON, writeJSON } from '../storage';
import { GOALS, LEVELS } from './goals';

const KEY = 'mfh.goals.v1';
// The level moves with every dare, so whoever plays well gets harder ones: these steps settle at about 6 done out of 10.
const UP = 0.4;
const DOWN = 0.6;
const AWAY_DAYS = 3; // after a break the next one is a level easier
const AWAY_DOWN = 1;
const GIVEN_KEPT = GOALS.length;
const DAY_MS = 86_400_000;

interface Save {
  stamps: string[]; // goals done at least once
  given: string[]; // handed out, the latest last
  level: number; // 0..LEVELS, whole part = the level
  at: number; // day the last one ended (days since 1970)
  today: { shift: number; id: string; level: number } | null; // a shift quit and started again keeps its goal
}

const known = (v: unknown): string[] => (Array.isArray(v) ? v.filter((id): id is string => GOALS.some((g) => g.id === id)) : []);

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null) ?? {};
  const today = v.today && Number.isFinite(v.today.shift) && Number.isFinite(v.today.level) && known([v.today.id]).length ? v.today : null;
  const num = (x: unknown) => (typeof x === 'number' && Number.isFinite(x) ? x : 0);
  return { stamps: [...new Set(known(v.stamps))], given: known(v.given), level: Math.min(LEVELS, Math.max(0, num(v.level))), at: num(v.at), today };
}

const save = read();
const commit = () => writeJSON(KEY, save);
const dayNow = () => Math.floor(Date.now() / DAY_MS);

export const stamps = (): readonly string[] => save.stamps;
export const stampCount = (): { found: number; total: number } => ({ found: save.stamps.length, total: GOALS.length });
export const goalsGiven = (): readonly string[] => save.given;

export function goalLevel(): number {
  const rusty = save.at > 0 && dayNow() - save.at >= AWAY_DAYS ? AWAY_DOWN : 0;
  return Math.min(LEVELS - 1, Math.max(0, Math.floor(save.level - rusty)));
}

export const goalOfShift = (shift: number) => (save.today?.shift === shift ? save.today : null);

export function giveGoal(shift: number, id: string, level: number) {
  save.today = { shift, id, level };
  save.given = [...save.given, id].slice(-GIVEN_KEPT);
  commit();
}

/** True for a stamp the player did not have yet. */
export function stampGoal(id: string): boolean {
  if (save.stamps.includes(id)) return false;
  save.stamps.push(id);
  commit();
  return true;
}

export function goalOver(done: boolean) {
  save.level = Math.min(LEVELS, Math.max(0, save.level + (done ? UP : -DOWN)));
  save.at = dayNow();
  commit();
}
