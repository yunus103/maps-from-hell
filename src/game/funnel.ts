// The steps of a player's first shifts that a running shift can see, each reported once (telemetry.ts).
import type { ShiftWatcher, WatchHost } from './watchers';
import { careerShifts } from './progression';
import { firstTime } from './telemetry';

export function createFunnel({ state }: WatchHost): ShiftWatcher {
  const judged = (caught: boolean) => firstTime(caught ? 'first_lie_caught' : 'first_lie_believed', { daily: state.daily !== null });
  return {
    id: 'funnel',
    start() {
      if (state.week) firstTime('first_career_shift_started');
    },
    nav(e) {
      if (state.phase !== 'driving') return;
      if (e.type === 'decision' && !e.bend && (e.outcome === 'dodgeLie' || e.outcome === 'followLie')) judged(e.outcome === 'dodgeLie');
      else if (e.type === 'lieExposed' && e.kind === 'door') judged(e.caught);
    },
    event(e) {
      if (e.type === 'target' && e.kind === 'pickup' && state.week && careerShifts() === 1) firstTime('second_career_shift_order');
    },
    finish(sum) {
      if (sum.week) firstTime('first_career_shift_completed', { reason: sum.reason, deliveries: sum.deliveries });
    },
    reset() {},
  };
}
