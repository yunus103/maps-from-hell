// Gameplay telemetry: the moments worth counting, each sent with cross-session counters (days since the first play,
// session number, shifts finished) so return and funnel rates can be computed from plain event counts, without a
// cookie or any stored id. Logic only: events go to the sink src/net/analytics.ts installs; with no sink they are
// held (a few) and dropped.

import { readJSON, writeJSON } from '../storage';
import { onSettingsChange, settings } from '../settings';
import type { EndReason } from './types';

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
  legacy: boolean; // the save predates these counters: firstDay is the day they started, not the real first play
}

// The player's own calendar day, so "next day" means after their midnight.
const localDay = (t = Date.now()): number => Math.floor((t - new Date(t).getTimezoneOffset() * 60_000) / DAY_MS);

let stats: Stats | null = readJSON<Stats | null>(KEY, null);
let sink: Sink | null = null;
const held: [string, EventProps][] = [];
const save = () => stats && writeJSON(KEY, stats);

function context(): EventProps {
  if (!stats) return { days_since_first_play: 0, session_number: 0, shifts_completed: 0, legacy_save: false };
  return {
    days_since_first_play: localDay() - stats.firstDay,
    session_number: stats.sessions,
    shifts_completed: stats.shiftsCompleted,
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
  if (!stats) {
    stats = {
      firstDay: today, lastDay: today, sessions: 0, sessionsToday: 0, shiftsStarted: priorShifts, shiftsCompleted: priorShifts,
      returned: false, legacy: priorShifts > 0,
    };
  }
  const s = stats;
  s.sessionsToday = s.lastDay === today ? s.sessionsToday + 1 : 1;
  s.lastDay = today;
  s.sessions++;
  const firstReturn = !s.returned && today > s.firstDay;
  if (firstReturn) s.returned = true;
  save();
  if (isNew && !s.legacy) track('first_launch');
  // first_of_day + days_since_first_play give next-day / 7-day return; first_return counts each returning player once.
  track('boot_ok', { load_ms: Math.round(loadMs), first_of_day: s.sessionsToday === 1, first_return: firstReturn });
}

export function tutorialDone() {
  track('tutorial_done');
}

let running: { started: number; daily: boolean; progress: () => { deliveries: number; earnings: number } } | null = null;

function abandon(via: 'title' | 'restart' | 'closed') {
  if (!running) return;
  const r = running;
  running = null;
  track('shift_end', {
    outcome: 'abandoned', via, daily: r.daily, ...r.progress(), seconds: Math.round((Date.now() - r.started) / 1000),
  });
}

// `progress`: deliveries and earnings so far, read if the shift is abandoned.
export function shiftStarted(info: { daily: boolean; city: string; vehicle: string }, progress: () => { deliveries: number; earnings: number }) {
  abandon('restart');
  running = { started: Date.now(), daily: info.daily, progress };
  if (stats) {
    stats.shiftsStarted++;
    save();
  }
  const n = stats?.shiftsStarted ?? 1;
  track('shift_start', { shift_number: n, ...info });
  if (n === 2) track('second_shift_started');
}

export function shiftEnded(info: {
  reason: EndReason; daily: boolean; unranked: boolean; earnings: number; deliveries: number; liesCaught: number;
  liesFollowed: number; rating: number;
}) {
  const seconds = running ? Math.round((Date.now() - running.started) / 1000) : null;
  running = null;
  if (stats) {
    stats.shiftsCompleted++;
    save();
  }
  track('shift_end', {
    outcome: 'completed', reason: info.reason, daily: info.daily, unranked: info.unranked, earnings: Math.round(info.earnings),
    deliveries: info.deliveries, lies_caught: info.liesCaught, lies_followed: info.liesFollowed,
    rating: Math.round(info.rating * 10) / 10, seconds,
  });
  if (stats?.shiftsCompleted === 1) track('first_shift_completed');
}

// Back to the title (pause menu quit), or the page is going away, with a shift still running.
export const shiftLeft = () => abandon('title');
export const pageClosing = () => abandon('closed');

export function vehicleBought(vehicle: string, price: number) {
  track('vehicle_bought', { vehicle, price });
}

// The settings that matter for the numbers: the swear filter and the graphics tier (null until the first-launch
// screen picks one, so that pick is reported too).
let seen = { swearFilter: settings.swearFilter, graphics: settings.graphics };
onSettingsChange(() => {
  if (settings.swearFilter !== seen.swearFilter) track('setting_changed', { setting: 'swear_filter', value: settings.swearFilter });
  if (settings.graphics !== seen.graphics) {
    track('setting_changed', { setting: 'graphics', value: settings.graphics, from: seen.graphics ?? 'unset' });
  }
  seen = { swearFilter: settings.swearFilter, graphics: settings.graphics };
});
