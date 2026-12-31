// Gameplay telemetry: the moments worth counting, each sent with cross-session counters (days since the first play,
// session number, shifts finished) so return and funnel rates can be computed from plain event counts.
// Logic only: events go to the sink src/net/analytics.ts installs; with no sink they are
// held (a few) and dropped.

import { readJSON, writeJSON } from '../storage';
import { onSettingsChange, settings } from '../settings';
import type { EndReason } from './types';
import type { WeekResult, WeekView } from './week';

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
  played?: number; // s of active play over all sessions (missing in saves from before Dec 25 2026)
  steps?: string[]; // first-time steps already reported (firstTime)
  driveDay?: number; // local calendar day of the last drive
  funnel?: 1; // `steps` covers the career ones too (since Dec 30 2026)
  legacy: boolean; // the save predates these counters: firstDay is the day they started, not the real first play
}

// The player's own calendar day, so "next day" means after their midnight.
const localDay = (t = Date.now()): number => Math.floor((t - new Date(t).getTimezoneOffset() * 60_000) / DAY_MS);

let stats: Stats | null = readJSON<Stats | null>(KEY, null);
let sink: Sink | null = null;
const held: [string, EventProps][] = [];
// Changes what is stored, not this page's copy: another tab may have counted in the meantime.
function count(change: (s: Stats) => void) {
  if (!stats) return;
  stats = readJSON<Stats | null>(KEY, null) ?? stats;
  change(stats);
  writeJSON(KEY, stats);
}

function context(): EventProps {
  if (!stats) return { days_since_first_play: 0, session_number: 0, shifts_completed: 0, legacy_save: false };
  return {
    days_since_first_play: localDay() - stats.firstDay,
    session_number: stats.sessions,
    shifts_completed: stats.shiftsCompleted,
    played_minutes: Math.round((stats.played ?? 0) / 60),
    legacy_save: stats.legacy,
  };
}

export function track(event: string, props: EventProps = {}) {
  const all = { ...context(), ...props };
  if (sink) sink(event, all);
  else if (held.length < HELD_MAX) held.push([event, all]);
}

export function setTelemetrySink(s: Sink) {
  sink = s;
  for (const [e, p] of held.splice(0)) s(e, p);
}

// Once per page load, when the first frame is on screen. `priorShifts`: shifts finished before these counters
// existed, so an old save isn't reported as a new player.
export function sessionStarted(loadMs: number, priorShifts: number) {
  const today = localDay();
  const isNew = !stats;
  if (stats && !stats.funnel) markPassed(priorShifts);
  if (!stats) {
    stats = {
      firstDay: today, lastDay: today, sessions: 0, sessionsToday: 0, shiftsStarted: priorShifts, shiftsCompleted: priorShifts,
      returned: false, legacy: priorShifts > 0, steps: passedBefore(priorShifts, priorShifts, priorShifts), funnel: 1,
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
    s.steps = [...new Set([...(s.steps ?? []), ...passedBefore(careerShifts, s.shiftsStarted, s.shiftsCompleted)])];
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

// The first-run funnel: first_launch → first_tap → intro_end → tutorial_start → tutorial_done → first_career_shift_started →
// first_delivery → first_lie_caught / first_lie_believed → first_career_shift_completed → second_career_shift_order (came back
// for more). A step that can repeat is sent only the first time.
type Step =
  | 'first_tap' | 'tutorial_start' | 'first_delivery' | 'first_career_shift_started' | 'first_lie_caught' | 'first_lie_believed'
  | 'first_career_shift_completed' | 'second_career_shift_order';
const BEFORE_SHIFTS: Step[] = ['first_tap', 'tutorial_start']; // a save with a finished shift had them before they were counted
export function firstTime(step: Step, props: EventProps = {}) {
  if (!stats || stats.steps?.includes(step) || (BEFORE_SHIFTS.includes(step) && stats.shiftsCompleted)) return;
  count((s) => (s.steps ??= []).push(step));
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
const part = { seconds: 0, drive: 0, frames: 0, slow: 0 };
let sessionSeconds = 0;
let lastPlayed = 0; // ms
let stage = '';
let drove = false; // since the last look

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
  part.seconds += seconds;
  sessionSeconds += seconds;
  stage = now;
  if (part.seconds >= PLAY_EVERY) reportPlay();
}

// The first drive of a calendar day later than the last one: the player came back and really drove.
function droveToday() {
  const today = localDay();
  const last = stats?.driveDay;
  if (!stats || last === today) return;
  count((s) => (s.driveDay = today));
  if (last !== undefined && today > last) track('drove_another_day', { day_gap: today - last });
}

export function droveFrame(dt: number) {
  if (dt > 1) return; // back from another tab
  drove = true;
  part.drive += dt;
  part.frames++;
  if (dt > SLOW_FRAME) part.slow++;
}

export function reportPlay() {
  if (part.seconds < 1) return;
  count((s) => (s.played = (s.played ?? 0) + part.seconds));
  track('play_time', {
    seconds: Math.round(part.seconds), session_seconds: Math.round(sessionSeconds),
    drive_seconds: Math.round(Math.min(part.drive, part.seconds)), stage,
    fps: part.drive > 5 ? Math.round(part.frames / part.drive) : null,
    slow_frames_pct: part.drive > 5 ? Math.round((1000 * part.slow) / part.frames) / 10 : null,
  });
  part.seconds = part.drive = part.frames = part.slow = 0;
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

let running: { started: number; daily: boolean; week: WeekView | null; progress: () => { deliveries: number; earnings: number } } | null = null;

function abandon(via: 'title' | 'restart' | 'closed') {
  if (!running) return;
  const r = running;
  running = null;
  track('shift_end', {
    outcome: 'abandoned', via, daily: r.daily, ...weekProps(r.week), ...r.progress(), seconds: Math.round((Date.now() - r.started) / 1000),
  });
}

// `progress`: deliveries and earnings so far, read if the shift is abandoned.
export function shiftStarted(info: { daily: boolean; city: string; vehicle: string }, week: WeekView | null, progress: () => { deliveries: number; earnings: number }) {
  abandon('restart');
  running = { started: Date.now(), daily: info.daily, week, progress };
  count((s) => s.shiftsStarted++);
  const n = stats?.shiftsStarted ?? 1;
  track('shift_start', { shift_number: n, ...info, ...weekProps(week) });
  if (n === 2) track('second_shift_started'); // any second start, a restart or a Daily Route too: second_career_shift_order is the real one
  if (info.daily) track('daily_started');
}

// Taken up again after a quit or a closed page. `seconds` of its end count from here.
export function shiftResumed(info: { daily: boolean }, week: WeekView | null, progress: () => { deliveries: number; earnings: number }) {
  running = { started: Date.now(), daily: info.daily, week, progress };
  track('shift_resumed', { ...info, ...weekProps(week), ...progress() });
}

export function shiftEnded(info: {
  reason: EndReason; daily: boolean; unranked: boolean; earnings: number; deliveries: number; liesCaught: number;
  liesFollowed: number; rating: number; week: WeekResult | undefined;
}) {
  const seconds = running ? Math.round((Date.now() - running.started) / 1000) : null;
  running = null;
  count((s) => s.shiftsCompleted++);
  track('shift_end', {
    outcome: 'completed', reason: info.reason, daily: info.daily, unranked: info.unranked, ...weekProps(info.week?.view), earnings: Math.round(info.earnings),
    deliveries: info.deliveries, lies_caught: info.liesCaught, lies_followed: info.liesFollowed,
    rating: Math.round(info.rating * 10) / 10, seconds,
  });
  if (stats?.shiftsCompleted === 1) track('first_shift_completed'); // of any kind
  if (info.daily) track('daily_completed', { reason: info.reason, earnings: Math.round(info.earnings), deliveries: info.deliveries });
  const w = info.week;
  if (w && w.status !== 'running') {
    track(`week_${w.status}`, { week: w.view.week, shift: w.view.shift, shifts: w.view.shifts, earned: w.view.earned, target: w.view.target, safe_paid: Math.round(w.safePaid), loan: w.loan, bet: w.bet ?? null });
  }
}

// Back to the title (pause menu quit), or the page is going away, with a shift still running.
export const shiftLeft = () => abandon('title');
export const pageClosing = () => abandon('closed');

export function vehicleBought(vehicle: string, price: number) {
  track('vehicle_bought', { vehicle, price });
}

// The code box (src/game/codes.ts). `id`: which code, null for a wrong one; the typed text is never sent. `cheat`: it changes
// what the career numbers mean, so the player is marked for good.
export function codeEntered(id: string | null, cheat: boolean) {
  track('code_entered', { id, ok: id !== null, cheat });
}

// The settings that matter for the numbers: the swear filter, YOLDAŞ's temper and the graphics tier. The tier is null until the
// first launch saves the device's recommended one, which is nobody's choice and not reported.
let seen = { swearFilter: settings.swearFilter, alwaysFurious: settings.alwaysFurious, graphics: settings.graphics };
onSettingsChange(() => {
  if (settings.swearFilter !== seen.swearFilter) track('setting_changed', { setting: 'swear_filter', value: settings.swearFilter });
  if (settings.alwaysFurious !== seen.alwaysFurious) track('setting_changed', { setting: 'always_furious', value: settings.alwaysFurious });
  if (seen.graphics !== null && settings.graphics !== seen.graphics) {
    track('setting_changed', { setting: 'graphics', value: settings.graphics, from: seen.graphics });
  }
  seen = { swearFilter: settings.swearFilter, alwaysFurious: settings.alwaysFurious, graphics: settings.graphics };
});
