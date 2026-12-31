// Gameplay telemetry: the moments worth counting, each sent with cross-session counters (days since the first play,
// session number, shifts finished) so return and funnel rates can be computed from plain event counts.
// Logic only: events go to the sink src/net/analytics.ts installs; with no sink they are
// held (a few) and dropped.

import { fit, isText, listOf, readRecord, writeJSON } from '../storage';
import { onSettingsChange, settings } from '../settings';
import { getLang, onLangChange } from './lang';
import type { EndReason } from './types';
import { weekView, type WeekResult, type WeekView } from './week';

const KEY = 'mfh.stats.v1';
const DAY_MS = 86_400_000;
const HELD_MAX = 50; // events kept until a sink is installed

export type EventProps = Record<string, string | number | boolean | null>;
type Sink = (event: string, props: EventProps) => void;

interface Stats {
  firstDay: number; // local calendar day of the first play (days since 1970)
  lastDay: number;
  sessions: number;
  sessionsToday: number;
  shiftsStarted: number;
  shiftsCompleted: number;
  returned: boolean; // has played on a later day than the first
  played: number; // s of active play over all sessions (0 in saves from before Dec 25 2026)
  steps: string[]; // first-time steps already reported (firstTime)
  driveDay: number; // local calendar day of the last drive, 0 = none yet
  funnel: number; // 1: `steps` covers the career ones too (since Dec 30 2026)
  legacy: boolean; // the save predates these counters: firstDay is the day they started, not the real first play
  test: boolean; // for good: our own visits and automated ones...
  cheated: boolean; // ...and players who used a cheat code, so that both can be left out of every number
}
const blank = (): Stats => ({
  firstDay: 0, lastDay: 0, sessions: 0, sessionsToday: 0, shiftsStarted: 0, shiftsCompleted: 0, returned: false, played: 0, steps: [], driveDay: 0,
  funnel: 0, legacy: false, test: false, cheated: false,
});

// The player's own calendar day, so "next day" means after their midnight.
const localDay = (t = Date.now()): number => Math.floor((t - new Date(t).getTimezoneOffset() * 60_000) / DAY_MS);

// Null: a new player, or a record that has lost its days.
function read(): Stats | null {
  const s = readRecord(KEY, blank());
  const day = (d: number, other: number) => [d, other].find((x) => Number.isInteger(x) && x > 0) ?? 0;
  const { firstDay, lastDay } = s;
  s.firstDay = day(firstDay, lastDay);
  s.lastDay = day(lastDay, firstDay);
  s.steps = listOf(s.steps, isText);
  return s.firstDay ? s : null;
}

// Counting must never cost anybody the game: the frame loop and the shift call in here from the middle of their work.
function quietly(what: () => void) {
  try {
    what();
  } catch (err) {
    console.warn('telemetry', err);
  }
}

let stats: Stats | null = read();
let testVisit = false;
let sink: Sink | null = null;
const held: [string, EventProps][] = [];
const part = { seconds: 0, drive: 0, frames: 0, slow: 0 }; // play since the last play_time event
// Changes what is stored, not this page's copy: another tab may have counted in the meantime.
function count(change: (s: Stats) => void) {
  if (!stats) return;
  quietly(() => {
    stats = read() ?? stats!;
    change(stats);
    writeJSON(KEY, stats);
  });
}

const playedSeconds = (): number => (stats?.played ?? 0) + part.seconds;
const context = (): EventProps => ({
  days_since_first_play: stats ? localDay() - stats.firstDay : 0,
  session_number: stats?.sessions ?? 0,
  shifts_completed: stats?.shiftsCompleted ?? 0,
  played_minutes: Math.round(playedSeconds() / 6) / 10,
  legacy_save: stats?.legacy ?? false,
  test: testVisit || (stats?.test ?? false),
  cheated: stats?.cheated ?? false,
});

/** The player's row in PostHog's list of people. */
export function person(): EventProps {
  const { session_number, played_minutes, shifts_completed, test, cheated } = context();
  return { visits: session_number, played_minutes, shifts_completed, career_week: weekView().week, test, cheated };
}

export function track(event: string, props: EventProps = {}) {
  quietly(() => {
    const all = { ...context(), ...props };
    if (sink) sink(event, all);
    else if (held.length < HELD_MAX) held.push([event, all]);
  });
}

export function setTelemetrySink(s: Sink) {
  sink = s;
  for (const [e, p] of held.splice(0)) quietly(() => s(e, p));
}

/** This visit and every later one of this browser is ours, not a player's. */
export function markTest() {
  testVisit = true;
  count((s) => (s.test = true));
}

// The first event of every visit, sent while the game still loads: without a boot_ok after it, loading is where they left.
export const pageOpened = () => track('page_open', { first_visit: !stats });

// Once per page load, when the first frame is on screen. `priorShifts`: shifts finished before these counters
// existed, so an old save isn't reported as a new player.
export function sessionStarted(loadMs: number, priorShifts: number) {
  const today = localDay();
  const isNew = !stats;
  if (stats && !stats.funnel) markPassed(priorShifts);
  if (!stats) {
    stats = {
      ...blank(), firstDay: today, lastDay: today, shiftsStarted: priorShifts, shiftsCompleted: priorShifts, legacy: priorShifts > 0,
      steps: passedBefore(priorShifts, priorShifts, priorShifts), funnel: 1, test: testVisit,
    };
  }
  const back = countSession();
  if (isNew && !stats.legacy) track('first_launch');
  track('boot_ok', { load_ms: Math.round(loadMs), ...back });
}

// The career steps a save from before they were counted may already have behind it. Where it cannot tell, the step counts
// as passed: better one player missing from the funnel than an old one reported as new.
function passedBefore(careerShifts: number, started: number, completed: number): Step[] {
  const out: Step[] = [];
  if (started > 0) out.push('first_career_shift_started', 'first_lie_caught', 'first_lie_believed');
  if (completed > 0) out.push('first_delivery');
  if (careerShifts > 0) out.push('first_career_shift_completed');
  if (careerShifts > 1 || (careerShifts === 1 && started > 1)) out.push('second_career_shift_order');
  return out;
}
function markPassed(careerShifts: number) {
  count((s) => {
    s.steps = [...new Set([...s.steps, ...passedBefore(careerShifts, s.shiftsStarted, s.shiftsCompleted)])];
    if (s.shiftsStarted > 0) s.driveDay = s.lastDay;
    s.funnel = 1;
  });
}

// first_of_day + days_since_first_play give next-day / 7-day return; first_return counts each returning player once.
function countSession() {
  const today = localDay();
  const back = { first_of_day: false, first_return: false };
  count((s) => {
    back.first_of_day = s.lastDay !== today || s.sessions === 0;
    back.first_return = !s.returned && today > s.firstDay;
    s.sessionsToday = back.first_of_day ? 1 : s.sessionsToday + 1;
    s.lastDay = today;
    s.sessions++;
    if (back.first_return) s.returned = true;
  });
  return back;
}

export function tutorialDone() {
  track('tutorial_done');
}

// The first-run funnel: first_launch → first_tap → intro_end → tutorial_start → first_drive → tutorial_done → first_career_shift_started →
// first_delivery → first_lie_caught / first_lie_believed → first_career_shift_completed → second_career_shift_order (came back
// for more). A step that can repeat is sent only the first time.
type Step =
  | 'first_tap' | 'tutorial_start' | 'first_drive' | 'first_delivery' | 'first_career_shift_started' | 'first_lie_caught' | 'first_lie_believed'
  | 'first_career_shift_completed' | 'second_career_shift_order';
const BEFORE_SHIFTS: Step[] = ['first_tap', 'tutorial_start']; // a save with a finished shift had them before they were counted
export function firstTime(step: Step, props: EventProps = {}) {
  if (!stats || stats.steps.includes(step) || (BEFORE_SHIFTS.includes(step) && stats.shiftsCompleted)) return;
  count((s) => s.steps.push(step));
  track(step, props);
}

export function introEnded(outcome: 'watched' | 'skipped' | 'failed', beat: string, seconds: number, replay: boolean) {
  track('intro_end', { outcome, beat, seconds: Math.round(seconds), replay });
}

export function finaleSeen(skipped: boolean, seconds: number, replay: boolean) {
  track('finale_seen', { skipped, seconds: Math.round(seconds), replay });
}

// Time actually played, told by src/net/analytics.ts (the page in front) and main.ts (each frame with the car moving).
// Sent in parts, so a page that dies loses little: `seconds` adds up to the play time, `session_seconds` is the
// running total of this page load, and the last part's `stage` is where the player left.
const PLAY_EVERY = 120; // s of play between two parts
const SLOW_FRAME = 0.05; // s
const AWAY_MS = 30 * 60_000; // phones keep a page for days: play after this long a break is a new session
const MILESTONES = [1, 2, 3, 5, 10, 15, 30, 60]; // min of play in all: how many players get that far
let sessionSeconds = 0;
let lastPlayed = 0; // ms
let stage = '';
let drove = false; // since the last look
export type DrivenWith = 'touch' | 'keys' | 'pad';
let input: DrivenWith | null = null; // null: not driven yet

/** `used`: a key or a touch within the last minute. A page left open on a menu or with the car parked doesn't count. */
export function played(seconds: number, now: string, used: boolean) {
  if (drove) droveToday();
  if (!used && !drove && !now.startsWith('intro')) return;
  drove = false;
  if (lastPlayed && Date.now() - lastPlayed > AWAY_MS) {
    sessionSeconds = 0;
    track('session_resumed', countSession());
  }
  lastPlayed = Date.now();
  const before = playedSeconds();
  part.seconds += seconds;
  sessionSeconds += seconds;
  stage = now;
  for (const m of MILESTONES) if (before < m * 60 && before + seconds >= m * 60) track('play_milestone', { minutes: m, stage });
  if (part.seconds >= PLAY_EVERY) reportPlay();
}

// The first drive of a calendar day later than the last one: the player came back and really drove.
function droveToday() {
  const today = localDay();
  if (!stats || stats.driveDay === today) return;
  const last = stats.driveDay;
  count((s) => (s.driveDay = today));
  if (!last) firstTime('first_drive', { input });
  else if (today > last) track('drove_another_day', { day_gap: today - last });
}

export function droveFrame(dt: number, by: DrivenWith) {
  if (dt > 1) return; // back from another tab
  drove = true;
  input = by;
  part.drive += dt;
  part.frames++;
  if (dt > SLOW_FRAME) part.slow++;
}

export function reportPlay() {
  if (part.seconds < 1) return;
  const { seconds } = part;
  part.seconds = 0; // it is in the stored total from here on
  count((s) => (s.played += seconds));
  track('play_time', {
    seconds: Math.round(seconds), session_seconds: Math.round(sessionSeconds),
    drive_seconds: Math.round(Math.min(part.drive, seconds)), stage, input,
    fps: part.drive > 5 ? Math.round(part.frames / part.drive) : null,
    slow_frames_pct: part.drive > 5 ? Math.round((1000 * part.slow) / part.frames) / 10 : null,
  });
  part.drive = part.frames = part.slow = 0;
}

// What the side features report.
export const challengeEnded = (id: string, done: boolean, reward: number) => track('challenge_ended', { id, done, reward });
export const rewardClaimed = (day: number, id: string) => track('reward_claimed', { day, id });
export const dailyShared = (day: number, via: string) => track('daily_shared', { day, via });
export const dailyLinkOpened = (day: number, today: boolean) => track('daily_link_opened', { day, today });
export const encounterSeen = (id: string) => track('encounter_seen', { id });
export const rematch = (result: 'won' | 'lost') => track('rematch', { result });

export function shared(kind: 'card' | 'clip' | 'finale', result: string) {
  track('shared', { kind, result });
}

// Null on the Daily Route, which is outside the weeks.
const weekProps = (w: WeekView | null | undefined): EventProps => ({ week: w?.week ?? null, shift_in_week: w?.shift ?? null });

// ---------- a shift from its start to its one end ----------
// A shift may be left and taken up again, on another day too, so leaving is an event of its own (shift_left, then
// shift_resumed) and shift_end comes once: worked to the end (completed), closed from the title as it stood (ended_early),
// or never to be gone on with (abandoned: started over, a Daily Route of a past day, one this build cannot read). Whoever
// leaves and never comes back has a shift_start without a shift_end. All of them carry the same shift_id.

/** What is kept of it with an unfinished shift on disk (shift.ts capture). */
export interface ShiftTrace {
  id: string; // random, nothing about the player
  seconds: number; // spent on it so far with the page in front, pauses included
  sittings: number;
  lies: number; // told
  doubts: number; // honest calls not followed
}
type Progress = { deliveries: number; earnings: number; day_pct: number }; // day_pct: share of the shift's day worked
interface Running extends ShiftTrace {
  since: number | null; // ms, of the time not yet in `seconds`; null: the page is in the background
  early: boolean; // closed from the title
  daily: boolean;
  week: WeekView | null;
  progress: () => Progress;
}
let running: Running | null = null;

const newTrace = (): ShiftTrace => ({ id: Math.random().toString(36).slice(2, 12), seconds: 0, sittings: 1, lies: 0, doubts: 0 });
const spent = (r: Running): number => r.seconds + (r.since === null ? 0 : (Date.now() - r.since) / 1000);
const shiftProps = (t: ShiftTrace): EventProps => ({ shift_id: t.id, seconds: Math.round(t.seconds), sittings: t.sittings });
const soFar = (r: Running): EventProps => ({ ...shiftProps({ ...r, seconds: spent(r) }), daily: r.daily, ...weekProps(r.week), ...r.progress() });
const lieProps = (t: ShiftTrace): EventProps => ({ lies_told: t.lies, honest_ignored: t.doubts });

/** Of the shift being worked, for its save. */
export const shiftTrace = (): ShiftTrace | undefined =>
  running ? { id: running.id, seconds: Math.round(spent(running) * 10) / 10, sittings: running.sittings, lies: running.lies, doubts: running.doubts } : undefined;

export const lieTold = () => void (running && running.lies++);
export const truthDoubted = () => void (running && running.doubts++);

/** The page went to the background or came back: a phone in a pocket is not working a shift. */
export function pageInFront(on: boolean) {
  if (!running) return;
  running.seconds = spent(running);
  running.since = on ? Date.now() : null;
}

function left(via: 'title' | 'closed') {
  if (running) track('shift_left', { via, ...soFar(running) });
}

// `progress` is read when it is left.
export function shiftStarted(info: { daily: boolean; city: string; vehicle: string }, week: WeekView | null, progress: () => Progress) {
  running = { ...newTrace(), since: Date.now(), early: false, daily: info.daily, week, progress };
  count((s) => s.shiftsStarted++);
  const n = stats?.shiftsStarted ?? 1;
  track('shift_start', { shift_id: running.id, shift_number: n, ...info, ...weekProps(week) });
  if (n === 2) track('second_shift_started'); // any second start, a restart or a Daily Route too: second_career_shift_order is the real one
  if (info.daily) track('daily_started');
}

// Taken up again after a quit or a closed page. `kept`: missing in a shift saved by an older build.
export function shiftResumed(info: { daily: boolean }, week: WeekView | null, progress: () => Progress, kept: ShiftTrace | undefined) {
  const t = fit(kept, newTrace());
  running = { ...t, sittings: t.sittings + 1, since: Date.now(), early: false, daily: info.daily, week, progress };
  track('shift_resumed', soFar(running));
}

/** The kept shift is about to be closed from the title: the shiftEnded that follows is its end. */
export function shiftClosing(week: WeekView | null, kept: ShiftTrace | undefined) {
  running = { ...fit(kept, newTrace()), since: null, early: true, daily: false, week, progress: () => ({ deliveries: 0, earnings: 0, day_pct: 0 }) };
}

/** Nobody can go on with this kept shift any more. */
export function shiftGivenUp(
  via: 'restart' | 'expired' | 'broken', kept: ShiftTrace,
  at: Progress & { daily: boolean; week: number | null; shift_in_week: number | null; lies_caught: number; lies_followed: number },
) {
  const t = fit(kept, newTrace());
  track('shift_end', { outcome: 'abandoned', via, ...shiftProps(t), ...at, ...lieProps(t) });
}

export function shiftEnded(info: {
  reason: EndReason; daily: boolean; unranked: boolean; earnings: number; deliveries: number; liesCaught: number;
  liesFollowed: number; honestFollowed: number; rating: number; week: WeekResult | undefined;
}) {
  const r = running;
  running = null;
  count((s) => s.shiftsCompleted++);
  track('shift_end', {
    outcome: r?.early ? 'ended_early' : 'completed', ...(r && { ...shiftProps({ ...r, seconds: spent(r) }), ...lieProps(r) }), input,
    reason: info.reason, daily: info.daily, unranked: info.unranked, ...weekProps(info.week?.view), earnings: Math.round(info.earnings),
    deliveries: info.deliveries, lies_caught: info.liesCaught, lies_followed: info.liesFollowed, honest_followed: info.honestFollowed,
    rating: Math.round(info.rating * 10) / 10,
  });
  if (stats?.shiftsCompleted === 1) track('first_shift_completed'); // of any kind
  if (info.daily) track('daily_completed', { reason: info.reason, earnings: Math.round(info.earnings), deliveries: info.deliveries });
  const w = info.week;
  if (w && w.status !== 'running') {
    track(`week_${w.status}`, { week: w.view.week, shift: w.view.shift, shifts: w.view.shifts, earned: w.view.earned, target: w.view.target, safe_paid: Math.round(w.safePaid), loan: w.loan, bet: w.bet ?? null });
  }
}

/** Back to the title (pause menu quit) with a shift still running; it is on disk by now. */
export function shiftLeft() {
  left('title');
  running = null;
}
// The page is going away. A browser may keep it for the back button: then the shift goes on where it was.
export function pageClosing() {
  pageInFront(false);
  left('closed');
}
export function pageBack() {
  if (!running) return;
  pageInFront(true);
  running.sittings++;
  track('shift_resumed', soFar(running));
}

export function vehicleBought(vehicle: string, price: number) {
  track('vehicle_bought', { vehicle, price });
}
export const partBought = (vehicle: string, id: string, level: number, price: number) => track('part_bought', { vehicle, part: id, level, price });
export const cosmeticBought = (id: string, price: number) => track('cosmetic_bought', { id, price });

// The code box (src/game/codes.ts). `id`: which code, null for a wrong one; the typed text is never sent. `cheat`: it changes
// what the career numbers mean, so the player is marked for good.
export function codeEntered(id: string | null, cheat: boolean) {
  if (cheat) count((s) => (s.cheated = true));
  track('code_entered', { id, ok: id !== null, cheat });
}

// The switches a player finds in the settings, by the name they are reported under (volumes are not: a slider saves at every
// step). The tier is null until the first launch saves the device's recommended one, which is nobody's choice and not reported.
const SWITCHES = {
  swearFilter: 'swear_filter', alwaysFurious: 'always_furious', graphics: 'graphics', clip: 'clip', esp: 'grip_assist', fpsCap: 'fps_cap',
  controlSize: 'control_size', muteAll: 'mute_all',
} as const;
const keys = Object.keys(SWITCHES) as (keyof typeof SWITCHES)[];
let seen = { ...settings };
onSettingsChange(() => {
  for (const k of keys) {
    if (settings[k] === seen[k] || (k === 'graphics' && seen.graphics === null)) continue;
    track('setting_changed', { setting: SWITCHES[k], value: settings[k], from: seen[k] ?? 'unset' });
  }
  seen = { ...settings };
});
let lang = getLang();
onLangChange((l) => {
  if (l !== lang) track('setting_changed', { setting: 'language', value: l, from: lang });
  lang = l;
});
