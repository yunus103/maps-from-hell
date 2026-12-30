// The daily reward track: seven steps, one for every day with a finished shift or Daily Route. It never goes back: a
// missed day costs nothing but time (the days in a row are streak.ts's business). A calendar day pays once, whatever the
// clock did in between, so days collected ahead of time are missing later. Plain TS.
import { readJSON, writeJSON } from '../storage';
import { localDay, now } from './clock';
import { COSMETICS, cosmetic } from './cosmetics';
import { bank, equip, equipped, grantCosmetic, loanedVehicle, ownsCosmetic, ownsVehicle } from './economy';
import { isGiftCosmetic } from './progression';
import { rewardClaimed } from './telemetry';
import type { ShiftSummary } from './types';
import { VEHICLE_ORDER, type VehicleId } from './vehicles';
import type { ShiftWatcher } from './watchers';
import { payRaise } from './week';

const KEY = 'mfh.rewards.v1';
export const CYCLE = 7;
const DAYS_KEPT = 60;

export type Reward =
  | { kind: 'cash'; amount: number }
  | { kind: 'repair' } // the next repair bill of a career shift is paid
  | { kind: 'trial'; vehicle: VehicleId } // one career shift with a vehicle the player does not own
  | { kind: 'item'; id: string };
export interface Claim { day: number; reward: Reward; worn: boolean; next: Reward } // day: 1..7; worn: put on at once

// ₺ of a first-week shift's money; grows with the rank's raise like every fare. Together under 2 % of what seven shifts bring.
const CASH: Record<number, number> = { 1: 30, 4: 60 };
// What only the track gives, in the order it gives it: a colour or a sticker, something with character, the week's big one.
const EXCLUSIVE: Record<number, string[]> = {
  3: ['paint_erguvan', 'sticker_rampa', 'paint_kilim', 'sticker_ara', 'paint_cini', 'sticker_kayip', 'paint_damali'],
  6: ['roof_cat', 'horn_vapur', 'mirror_galata', 'horn_davul', 'mirror_terlik', 'horn_elise'],
  7: ['rim_tea', 'look_kasket', 'rim_nazar', 'roof_tea', 'rim_simit', 'look_kral', 'rim_baklava'],
};
// With all of those won: something from the shop up to this price, and when that is empty too, money.
const SHOP_MAX: Record<number, number> = { 3: 110, 6: 160, 7: Infinity };
const SPARE_CASH: Record<number, number> = { 3: 25, 6: 40, 7: 90 };
// The order they are lent in: what is the most different from the starter comes first.
const TEMPTING: VehicleId[] = ['hatch', 'muscle', 'taxi', 'esuv', 'moto', 'van', 'minivan'];

interface Save {
  step: number; // rewards collected, ever
  days: number[]; // calendar days that paid, the latest last
  given: Reward[]; // of the cycle at hand
  won: string[]; // exclusive items, once more than in the garage: another tab's old copy of it may overwrite them
  repairs: number; // unused free repairs
  trials: VehicleId[]; // vehicles still to be driven for a shift
  waiting: boolean; // the player keeps their own car for now
  tried: VehicleId[];
}

const VEHICLE = new Set<string>(VEHICLE_ORDER);
const count = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? Math.max(0, Math.floor(v)) : 0);
const list = <T>(v: unknown, ok: (x: unknown) => boolean): T[] => (Array.isArray(v) ? v.filter(ok) as T[] : []);
const isVehicle = (v: unknown) => typeof v === 'string' && VEHICLE.has(v);
function isReward(v: unknown): boolean {
  const r = v as Reward | null;
  if (r?.kind === 'cash') return Number.isFinite(r.amount);
  if (r?.kind === 'trial') return isVehicle(r.vehicle);
  return r?.kind === 'repair' || (r?.kind === 'item' && !!cosmetic(r.id));
}

// Read anew each time: a second tab may have collected the day.
function read(): Save {
  const v = readJSON<Partial<Save>>(KEY, {});
  return {
    step: count(v.step), days: list(v.days, Number.isFinite), given: list<Reward>(v.given, isReward).slice(0, CYCLE), won: list(v.won, (x) => !!cosmetic(x as string)),
    repairs: count(v.repairs), trials: list(v.trials, isVehicle), waiting: v.waiting === true, tried: list(v.tried, isVehicle),
  };
}

// ---------- which reward ----------
interface Has { items: Set<string>; tried: VehicleId[] }

function shopGift(day: number, has: Has): string | undefined {
  return COSMETICS.filter((c) => !c.reward && c.price > 0 && c.price <= SHOP_MAX[day] && !has.items.has(c.id) && !isGiftCosmetic(c.id))
    .sort((a, b) => b.price - a.price)[0]?.id;
}

function trialVehicle(has: Has): VehicleId | undefined {
  const left = TEMPTING.filter((id) => !ownsVehicle(id));
  return left.find((id) => !has.tried.includes(id)) ?? left[0];
}

const cash = (amount: number): Reward => ({ kind: 'cash', amount: Math.round((amount * payRaise()) / 5) * 5 });

function rewardOf(day: number, has: Has): Reward {
  if (CASH[day]) return cash(CASH[day]);
  if (day === 2) return { kind: 'repair' };
  if (day === 5) {
    const vehicle = trialVehicle(has);
    return vehicle ? { kind: 'trial', vehicle } : { kind: 'repair' };
  }
  const id = EXCLUSIVE[day].find((x) => !has.items.has(x)) ?? shopGift(day, has);
  return id ? { kind: 'item', id } : cash(SPARE_CASH[day]);
}

const hasNow = (s: Save): Has => ({ items: new Set(COSMETICS.filter((c) => ownsCosmetic(c.id, c.price) || s.won.includes(c.id)).map((c) => c.id)), tried: [...s.tried] });

// The next `n` rewards as they stand today.
function coming(s: Save, n: number): Reward[] {
  const has = hasNow(s);
  return Array.from({ length: n }, (_, i) => {
    const r = rewardOf(((s.step + i) % CYCLE) + 1, has);
    if (r.kind === 'item') has.items.add(r.id);
    if (r.kind === 'trial') has.tried.push(r.vehicle);
    return r;
  });
}

// ---------- the track, for the screens ----------
export interface Track {
  rewards: Reward[]; // the seven of the cycle at hand
  got: number; // how many of them are collected
  today: Reward | null; // still to earn today; null = done
  next: Reward; // the one after that: tomorrow's
}

export function track(at = now()): Track {
  const s = read();
  const paid = s.days.includes(localDay(at));
  // The full row stays up for the rest of its last day.
  const got = paid && s.step > 0 && s.step % CYCLE === 0 ? CYCLE : s.step % CYCLE;
  const ahead = coming(s, CYCLE + 1);
  const given = s.given.slice(0, got);
  while (given.length < got) given.push(rewardOf(given.length + 1, hasNow(s))); // a damaged save
  return { rewards: [...given, ...ahead].slice(0, CYCLE), got, today: paid ? null : ahead[0], next: ahead[paid ? 0 : 1] };
}

/** How many rewards away an exclusive item is: 1 = the next one. Null: the track does not give it (any more). */
export function rewardsUntil(id: string): number | null {
  const at = coming(read(), CYCLE * (EXCLUSIVE[7].length + 1)).findIndex((r) => r.kind === 'item' && r.id === id);
  return at < 0 ? null : at + 1;
}
export const rewardDay = (id: string): number => Number(Object.keys(EXCLUSIVE).find((d) => EXCLUSIVE[Number(d)].includes(id)) ?? 0);

// ---------- collecting ----------
function hand(s: Save, reward: Reward): boolean {
  if (reward.kind === 'cash') bank(reward.amount);
  else if (reward.kind === 'repair') s.repairs++;
  else if (reward.kind === 'trial') {
    s.trials.push(reward.vehicle);
    s.waiting = false;
    s.tried = s.tried.includes(reward.vehicle) ? [reward.vehicle] : [...s.tried, reward.vehicle]; // all had their turn: from the top
  } else {
    const { slot } = cosmetic(reward.id)!;
    s.won.push(reward.id);
    grantCosmetic(reward.id);
    if (equipped(slot) !== undefined) return false;
    equip(slot, reward.id); // an empty slot: seen on the next drive without a visit to the garage
    return true;
  }
  return false;
}

/** A shift or Daily Route was finished: the day's reward, or null when the day has paid already. */
export function claimDay(at = now()): Claim | null {
  const s = read();
  const today = localDay(at);
  if (s.days.includes(today)) return null;
  const reward = coming(s, 1)[0];
  const day = (s.step % CYCLE) + 1;
  if (day === 1) s.given = [];
  s.given.push(reward);
  s.step++;
  s.days = [...s.days, today].slice(-DAYS_KEPT);
  const worn = hand(s, reward);
  writeJSON(KEY, s);
  rewardClaimed(day, reward.kind === 'item' ? reward.id : reward.kind === 'trial' ? `trial_${reward.vehicle}` : reward.kind);
  return { day, reward, worn, next: coming(s, 1)[0] };
}

for (const id of read().won) grantCosmetic(id);

// ---------- using what was won ----------
const SMALL_BILL = 25; // ₺: a scratch does not use up a free repair

export const freeRepairs = (): number => read().repairs;
/** Pays a repair bill with a free repair, if there is one and the bill is worth it. */
export function payRepair(bill: number): boolean {
  const s = read();
  if (!s.repairs || bill < SMALL_BILL) return false;
  s.repairs--;
  writeJSON(KEY, s);
  return true;
}

/** The vehicle waiting for its one shift. `waiting`: the player goes with their own for now. */
export function trialAhead(): { vehicle: VehicleId; waiting: boolean } | null {
  const s = read();
  const vehicle = s.trials.find((id) => !ownsVehicle(id)); // bought in the meantime: nothing left to try
  return vehicle ? { vehicle, waiting: s.waiting } : null;
}
export function holdTrial(waiting: boolean) {
  writeJSON(KEY, { ...read(), waiting });
}
/** The vehicle to begin a career shift in. It counts as driven once that shift is over: one started anew keeps it. */
export function trialToday(): VehicleId | null {
  const t = trialAhead();
  return t && !t.waiting ? t.vehicle : null;
}
function trialDriven(): VehicleId | undefined {
  const s = read();
  const at = s.trials.indexOf(loanedVehicle() as VehicleId);
  if (at < 0) return undefined;
  const [vehicle] = s.trials.splice(at, 1);
  writeJSON(KEY, s);
  return vehicle;
}

export const rewardWatcher = (): ShiftWatcher => ({
  id: 'reward',
  finish(sum: ShiftSummary) {
    if (!sum.deliveries) return; // quit on the first board is not a day's work
    const driven = sum.week ? trialDriven() : undefined;
    if (driven) sum.trial = driven;
    const claim = claimDay();
    if (claim) sum.reward = claim;
  },
  reset() {},
});
