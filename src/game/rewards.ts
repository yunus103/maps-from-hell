// The daily reward track: one step for every day with a finished shift or Daily Route. A week of it rebuilds a car from
// scrap (builds.ts), the cars one after another; with all of them built every day still pays, and brings one of the things
// that cannot be bought while there are any left. It never goes back: a missed day costs nothing but time (the days in a
// row are streak.ts's business). A calendar day pays once, whatever the clock did in between, so days collected ahead of
// time are missing later. The money goes into the wallet, not towards the week's target. Plain TS.
import { readJSON, writeJSON } from '../storage';
import { BUILDS, BUILD_STEPS, buildOf, type Build, type BuildState, type BuildStep } from './builds';
import { localDay, now } from './clock';
import { cosmetic } from './cosmetics';
import { activeVehicleId, bank, equip, equipped, grantCosmetic, grantVehicle, ownsCosmetic, takeBack, wonColor } from './economy';
import { rewardClaimed } from './telemetry';
import type { ShiftSummary } from './types';
import type { VehicleId } from './vehicles';
import type { ShiftWatcher } from './watchers';

const KEY = 'mfh.build.v1';
export const CYCLE = BUILD_STEPS.length; // days a week of the track has
const DAYS_KEPT = 60;

export type Reward =
  | { kind: 'build'; vehicle: VehicleId; step: BuildStep; day: number; cash: number; items: string[] } // day: 1..7
  | { kind: 'item'; id: string; cash: number }
  | { kind: 'cash'; amount: number };
export interface Claim { day: number; reward: Reward; worn: string[]; next: Reward } // day: 1..7; worn: items put on at once

// What comes after the last car: the money of each day of the week. Like the cars' the same at every rank: 10-13 % of the
// first seven shifts, a little less once the raises are in (tools/rewardSim.ts, careerSim.ts)...
const CASH = [80, 100, 120, 140, 150, 160, 250];
// ...and, one a day in this order, what only the track gives and no car brings along.
const EXCLUSIVE = [
  'rim_tea', 'paint_erguvan', 'roof_cat', 'sticker_rampa', 'horn_davul', 'mirror_galata', 'look_kral',
  'rim_nazar', 'paint_kilim', 'roof_tea', 'sticker_ara', 'horn_elise', 'mirror_terlik', 'rim_simit',
  'paint_cini', 'sticker_kayip', 'paint_damali', 'rim_baklava',
];

interface Given { cash: number; id?: string }
interface Save {
  built: Partial<Record<VehicleId, number>>; // days collected, by car
  of: string; // the car the week at hand builds, '' = none...
  given: Given[]; // ...and what the days of such a week have brought
  days: number[]; // calendar days that paid, the latest last
  won: string[]; // items, once more than in the garage: another tab's old copy of it may overwrite them
  colors: Partial<Record<VehicleId, string>>; // BuildColor ids the player picked
  scenes: Partial<Record<VehicleId, number>>; // cutscenes watched
}

const count = (v: unknown, max: number): number => (typeof v === 'number' && Number.isFinite(v) ? Math.min(max, Math.max(0, Math.floor(v))) : 0);
const list = <T>(v: unknown, ok: (x: unknown) => boolean): T[] => (Array.isArray(v) ? v.filter(ok) as T[] : []);
const isGiven = (v: unknown): boolean => {
  const g = v as Given | null;
  return !!g && Number.isFinite(g.cash) && (g.id === undefined || !!cosmetic(g.id));
};

// Read anew each time: a second tab may have collected the day.
function read(): Save {
  const v = readJSON<Partial<Save>>(KEY, {});
  const s: Save = {
    built: {}, colors: {}, scenes: {},
    of: buildOf(v.of as string)?.vehicle ?? '', given: list<Given>(v.given, isGiven).slice(0, CYCLE),
    days: list(v.days, Number.isFinite), won: list(v.won, (x) => !!cosmetic(x as string)),
  };
  for (const { vehicle, colors } of BUILDS) {
    s.built[vehicle] = count(v.built?.[vehicle], CYCLE);
    s.scenes[vehicle] = count(v.scenes?.[vehicle], s.built[vehicle]!);
    const picked = v.colors?.[vehicle];
    if (colors.some((c) => c.id === picked)) s.colors[vehicle] = picked;
  }
  return s;
}

// ---------- which reward ----------
function stepOf(b: Build, at: number): Reward {
  const step = BUILD_STEPS[at];
  const { cash, items = [] } = b.days[step];
  return { kind: 'build', vehicle: b.vehicle, step, day: at + 1, cash, items: [...items] };
}
const loose = ({ cash, id }: Given): Reward => (id ? { kind: 'item', id, cash } : { kind: 'cash', amount: cash });

// The next `n` rewards as they stand today.
function coming(s: Save, n: number): Reward[] {
  const out: Reward[] = BUILDS.flatMap((b) => BUILD_STEPS.map((_, i) => i).slice(s.built[b.vehicle]).map((i) => stepOf(b, i)));
  const left = EXCLUSIVE.filter((id) => !s.won.includes(id) && !ownsCosmetic(id, cosmetic(id)!.price));
  const at = s.of || out.length ? 0 : s.given.length;
  for (let i = 0; out.length < n; i++) out.push(loose({ cash: CASH[(at + i) % CYCLE], id: left[i] }));
  return out.slice(0, n);
}

// ---------- the track, for the screens ----------
export interface Track {
  rewards: Reward[]; // the seven days of the week at hand
  got: number; // how many of them are collected
  today: Reward | null; // still to earn today; null = done
  next: Reward; // the one after that: tomorrow's
}

// A finished week stays up for the rest of its last day.
const stillUp = (s: Save, at: Date): boolean => s.days.includes(localDay(at)) && (s.of ? s.built[s.of as VehicleId] : s.given.length) === CYCLE;
const current = (s: Save): Build | undefined => BUILDS.find((b) => s.built[b.vehicle]! < CYCLE);

export function track(at = now()): Track {
  const s = read();
  const paid = s.days.includes(localDay(at));
  const build = stillUp(s, at) ? buildOf(s.of) : current(s);
  const ahead = coming(s, CYCLE + 1);
  const ends = { today: paid ? null : ahead[0], next: ahead[paid ? 0 : 1] };
  if (build) return { rewards: BUILD_STEPS.map((_, i) => stepOf(build, i)), got: s.built[build.vehicle]!, ...ends };
  const given = s.of || (s.given.length === CYCLE && !paid) ? [] : s.given.map(loose);
  return { rewards: [...given, ...ahead].slice(0, CYCLE), got: given.length, ...ends };
}

/** How many rewards away an exclusive item is: 1 = the next one. Null: the track does not give it (any more). */
export function rewardsUntil(id: string): number | null {
  const at = coming(read(), BUILDS.length * CYCLE + EXCLUSIVE.length).findIndex((r) => (r.kind === 'item' && r.id === id) || (r.kind === 'build' && r.items.includes(id)));
  return at < 0 ? null : at + 1;
}

// ---------- the car ----------
const colorOf = (s: Save, b: Build): string => (b.colors.find((c) => c.id === s.colors[b.vehicle]) ?? b.colors[0]).color;

/** How far a car is: without `vehicle` the one being built (0 days: nothing of it yet), or the last one with all done. */
export function buildState(vehicle?: string, at = now()): BuildState | null {
  const s = read();
  const b = vehicle ? buildOf(vehicle) : (stillUp(s, at) ? buildOf(s.of) : undefined) ?? current(s) ?? BUILDS[BUILDS.length - 1];
  return b ? { vehicle: b.vehicle, done: s.built[b.vehicle]!, color: colorOf(s, b) } : null;
}

const PAINTED = BUILD_STEPS.indexOf('paint') + 1;
/** The car whose paint day has come and which has no colour picked yet: until then it wears the first one. */
export function colorPending(): VehicleId | null {
  const s = read();
  return BUILDS.find(({ vehicle }) => s.built[vehicle]! >= PAINTED && !s.colors[vehicle])?.vehicle ?? null;
}
/** From the paint day on, as often as they like until the key is theirs; whoever has never picked can still do it then. */
export function pickBuildColor(vehicle: string, colorId: string): boolean {
  const s = read();
  const b = buildOf(vehicle);
  const done = b ? s.built[b.vehicle]! : 0;
  if (!b || !b.colors.some((c) => c.id === colorId) || done < PAINTED || (done === CYCLE && s.colors[b.vehicle])) return false;
  s.colors[b.vehicle] = colorId;
  writeJSON(KEY, s);
  if (done === CYCLE) grantVehicle(vehicle, colorOf(s, b));
  return true;
}

/** The oldest collected step whose cutscene has not been watched. `car`: as it stands with that step. */
export function sceneUnseen(): { vehicle: VehicleId; step: BuildStep; day: number; car: BuildState } | null {
  const s = read();
  const b = BUILDS.find(({ vehicle }) => s.scenes[vehicle]! < s.built[vehicle]!);
  if (!b) return null;
  const at = s.scenes[b.vehicle]!;
  return { vehicle: b.vehicle, step: BUILD_STEPS[at], day: at + 1, car: { vehicle: b.vehicle, done: at + 1, color: colorOf(s, b) } };
}
/** The one sceneUnseen() gives has been watched or skipped. */
export function markSceneSeen() {
  const scene = sceneUnseen();
  if (!scene) return;
  const s = read();
  s.scenes[scene.vehicle] = scene.day;
  writeJSON(KEY, s);
}

// ---------- collecting ----------
// Into the garage; put on at once where the slot is empty: seen on the next drive without a visit to the garage.
function giveItem(s: Save, id: string): boolean {
  const { slot } = cosmetic(id)!;
  if (!s.won.includes(id)) s.won.push(id);
  grantCosmetic(id);
  if (equipped(slot) !== undefined || (slot === 'paint' && drivesWon())) return false;
  equip(slot, id);
  return true;
}
// The colour of such a car was picked by the player: a new paint does not go over it by itself.
const drivesWon = (): boolean => wonColor(activeVehicleId()) !== undefined;

const cashOf = (r: Reward): number => (r.kind === 'cash' ? r.amount : r.cash);
const itemsOf = (r: Reward): string[] => (r.kind === 'build' ? r.items : r.kind === 'item' ? [r.id] : []);
const idOf = (r: Reward): string => (r.kind === 'build' ? `${r.vehicle}_${r.step}` : r.kind === 'item' ? r.id : 'cash');

/** A shift or Daily Route was finished: the day's reward, or null when the day has paid already. */
export function claimDay(at = now()): Claim | null {
  const s = read();
  const today = localDay(at);
  if (s.days.includes(today)) return null;
  const reward = coming(s, 1)[0];
  if (reward.kind === 'build') s.built[(s.of = reward.vehicle)] = reward.day;
  else {
    if (s.of || s.given.length === CYCLE) s.given = [];
    s.of = '';
    s.given.push({ cash: cashOf(reward), ...(reward.kind === 'item' ? { id: reward.id } : {}) });
  }
  s.days = [...s.days, today].slice(-DAYS_KEPT);
  bank(cashOf(reward));
  const worn = itemsOf(reward).filter((id) => giveItem(s, id));
  writeJSON(KEY, s);
  handOver(s);
  const day = reward.kind === 'build' ? reward.day : s.given.length;
  rewardClaimed(day, idOf(reward));
  return { day, reward, worn, next: coming(s, 1)[0] };
}

// What the collected days have brought is the player's, whatever another tab or a damaged garage makes of it.
function handOver(s: Save) {
  for (const b of BUILDS) {
    const done = s.built[b.vehicle]!;
    for (const step of BUILD_STEPS.slice(0, done)) for (const id of b.days[step].items ?? []) grantCosmetic(id);
    if (done === CYCLE) grantVehicle(b.vehicle, colorOf(s, b));
  }
}
{
  const s = read();
  for (const id of s.won) grantCosmetic(id);
  handOver(s);
}

// For trying it out (main.ts, ?dev). `done`: the first car as after so many days, with what the later ones gave taken back.
// Either way today is still to be earned.
export function devTrack(done?: number) {
  const s = read();
  s.days = s.days.filter((d) => d !== localDay(now()));
  if (done !== undefined) {
    const [b] = BUILDS;
    const days = count(done, CYCLE);
    const items = BUILD_STEPS.map((step) => b.days[step].items ?? []);
    s.built = { [b.vehicle]: days };
    s.scenes = { [b.vehicle]: days };
    s.of = b.vehicle;
    if (days < PAINTED) delete s.colors[b.vehicle];
    s.won = s.won.filter((id) => !items.flat().includes(id));
    takeBack(b.vehicle, items.flat());
    for (const id of items.slice(0, days).flat()) giveItem(s, id);
  }
  writeJSON(KEY, s);
  handOver(read());
}

export const rewardWatcher = (): ShiftWatcher => ({
  id: 'reward',
  finish(sum: ShiftSummary) {
    if (!sum.deliveries) return; // quit on the first board is not a day's work
    const claim = claimDay();
    if (claim) sum.reward = claim;
  },
  reset() {},
});
