// The shift's dare while it is being driven: given with the first board of a career shift, once the cards are known,
// counted, paid the moment it is done, kept with an unfinished shift. The view reads goalNow().
import type { L10n } from './types';
import type { ShiftWatcher, WatchHost } from './watchers';
import type { GoalDay, GoalMemo, GoalRun, GoalUnit } from './goals';
import { goalById, pickGoal, runGoal } from './goals';
import { giveGoal, goalLevel, goalOfShift, goalOver, goalsGiven, stampCount, stampGoal, stamps } from './goalRecord';
import { careerShifts, rankPowers } from './progression';
import { payRaise, weekRank } from './week';
import { activeVehicle, partsPay } from './vehicles';
import { districts, landmarks } from '../world/districtMap';
import { settings } from '../settings';
import { challengeEnded } from './telemetry';

const REWARD = [35, 45, 60]; // ₺ by level, × the raise (tools/goalSim.ts pay: 2-3 % of what a shift makes)
const LINE_TTL = 12; // s: it may have to wait for the delivery's own words

export interface GoalView {
  id: string;
  name: L10n;
  text: L10n;
  unit: GoalUnit;
  have: number;
  target: number;
  quiet: boolean; // progress runs all the time
  clock: number | null; // s, shown in place of the progress
  done: boolean;
  reward: number; // ₺
}
/** On the slip (ShiftSummary.goal). */
export type GoalResult = Omit<GoalView, 'clock' | 'quiet'> & { stamp: boolean; stamps: number };

interface Running { run: GoalRun; level: number; reward: number; done: boolean; stamp: boolean }
interface Saved { id: string; level: number; param: number; reward: number; done: boolean; stamp: boolean; memo: GoalMemo }

let view: () => GoalView | null = () => null;
/** The dare of the shift at hand; null: there is none (Daily Route, tutorial, a career's first shift). */
export const goalNow = (): GoalView | null => view();

export function goalDay(state: WatchHost['state']): GoalDay {
  return {
    hours: state.hours, mods: state.mods, powers: rankPowers(weekRank()), vehicle: activeVehicle(), raise: payRaise() * partsPay(),
    districts: districts().length, spots: landmarks().length, furious: settings.alwaysFurious,
  };
}

// The number in the text, in both languages ("1,4 km" in Turkish).
function wording(text: L10n, n: number, unit: GoalUnit): L10n {
  const fill = (lang: 'en' | 'tr') => {
    const tr = lang === 'tr';
    const num = tr ? String(unit === 'time' ? n / 60 : n).replace('.', ',') : String(unit === 'time' ? n / 60 : n);
    const whole = unit === 'lira' ? `₺${n}` : unit === 'time' ? `${num} ${tr ? 'dakika' : 'minutes'}` : num;
    return text[lang].replace('{n}', whole).replace(/\[(.+?)\|(.+?)\]/, n === 1 ? '$1' : '$2');
  };
  return { en: fill('en'), tr: fill('tr') };
}

const stepped = (n: number, step = 0) => (step ? Math.floor(n / step) * step : n);

export function createGoals(host: WatchHost): ShiftWatcher {
  const { state, graph, voice } = host;
  let on: Running | null = null;

  const show = (): GoalView | null => {
    if (!on) return null;
    const { run, done, reward } = on;
    const { def, param, target, memo } = run;
    const unit = def.unit ?? 'n';
    return {
      id: def.id, name: def.name, text: wording(def.text, param, unit), unit: def.once ? 'n' : unit, quiet: !!def.quiet,
      have: done ? target : Math.min(target, stepped(memo.n, def.step)), target, clock: done ? null : run.clock(), done, reward,
    };
  };
  view = show;

  function give() {
    if (on || !state.week || careerShifts() === 0 || state.clock01 > 0) return;
    const day = goalDay(state);
    const shift = careerShifts();
    const kept = goalOfShift(shift);
    const again = kept && goalById(kept.id);
    const level = kept?.level ?? goalLevel();
    const def = again && again.need(day, level) > 0 ? again : pickGoal(day, level, goalsGiven(), stamps(), host.rand);
    if (def !== again) giveGoal(shift, def.id, level);
    start(def.id, level, def.need(day, level), Math.round((REWARD[level] * day.raise) / 5) * 5);
  }

  function start(id: string, level: number, param: number, reward: number, memo?: GoalMemo) {
    on = { run: runGoal(goalById(id)!, param, graph, state, memo), level, reward, done: false, stamp: false };
  }

  function check() {
    if (!on || on.done || on.run.memo.n < on.run.target || state.phase !== 'driving') return;
    on.done = true;
    on.stamp = stampGoal(on.run.def.id);
    host.pay(on.reward);
    voice.say('goal_done', { ttl: LINE_TTL });
  }

  const running = () => (on && !on.done && state.phase === 'driving' ? on.run : null);

  return {
    id: 'goal',
    nav(e) {
      running()?.nav(e);
      check();
    },
    event(e) {
      if (e.type === 'phase' && e.phase === 'board') give();
      running()?.event(e);
      check();
    },
    tick(dt, car) {
      running()?.tick(dt, car);
      check();
    },
    finish(sum) {
      const v = show();
      if (!on || !v) return;
      const { id, name, text, unit, have, target, done, reward } = v;
      sum.goal = { id, name, text, unit, have, target, done, reward, stamp: on.stamp, stamps: stampCount().found };
      goalOver(done);
      challengeEnded(id, done, done ? reward : 0);
    },
    reset: () => void (on = null),
    save: (): Saved | null => on && { id: on.run.def.id, level: on.level, param: on.run.param, reward: on.reward, done: on.done, stamp: on.stamp, memo: on.run.memo },
    load(saved) {
      const s = saved as Partial<Saved> | null | undefined;
      const m = s?.memo;
      if (!s?.id || !goalById(s.id) || ![s.level, s.param, s.reward, m?.n, m?.at].every(Number.isFinite) || !Array.isArray(m?.seen)) return;
      start(s.id, s.level!, s.param!, s.reward!, { n: m.n, at: m.at, seen: m.seen.map(String) });
      Object.assign(on!, { done: !!s.done, stamp: !!s.stamp });
    },
  };
}
