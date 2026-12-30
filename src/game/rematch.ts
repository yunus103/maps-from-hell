// The personal rematch: YOLDAŞ remembers the junctions where the player fell for one of her dearer lies in earlier
// shifts, and has a word to say when the same trick comes up there again. It only ever listens: her lies, their odds and
// her tone before the junction know nothing about it. Career only. Plain TS.
import { careerShifts } from './progression';
import { pickIndex } from './lineBag';
import { rematch as track } from './telemetry';
import { REMATCH_LINES, type RematchCase, type RematchLine } from './rematchLines';
import type { LieTold } from './shiftLog';
import type { BlockerKind, EdgeId, L10n, LineId, NavEvent, NodeId, ShiftEvent, ShiftSummary } from './types';
import type { ShiftWatcher, WatchHost } from './watchers';
import { readJSON, writeJSON } from '../storage';

const KEY = 'mfh.rematch.v1';
// The two dearest ones of a shift, small change left out: about one rematch every two or three shifts (tools/liveSim.ts).
const KEEP_PER_SHIFT = 2;
const WORTH_MIN = 20; // ₺
const KEEP = 12;
const KEEP_FOR = 8; // shifts
const WALL_WORTH = 25; // ₺ a closed road counts for on top: a crash is remembered
const HIT_WAIT = 2.5; // s: a lie into a closed road ends at its blocker, and so does her word on it
const SAY_WITHIN = 8; // s
const NOTICE_MS = 4200;

interface Spot {
  node: NodeId;
  edge: EdgeId; // where she sent them
  lira: number; // what the last time cost
  blocker: BlockerKind | null; // ...and the closed road it ended at
  shift: number; // the last time, 1 = the career's first shift
  times: number;
}
interface Save {
  spots: Spot[];
  week: number; // the first shift of the week being worked
  before: number | null; // and of the one before it
}

export type When = 'yesterday' | 'last' | 'week' | 'lastWeek' | 'older';
export interface RematchWon { lira: number; when: When }

const l = (tr: string, en: string): L10n => ({ tr, en });
const TITLE = l('RÖVANŞ!', 'REMATCH!');
const TOOK: Record<When, L10n> = {
  yesterday: l('Dün burada ₺{n} kaptırmıştın. Bu kez yutmadın.', 'You lost ₺{n} here yesterday. Not this time.'),
  last: l('Geçen mesai burada ₺{n} kaptırmıştın. Bu kez yutmadın.', 'You lost ₺{n} here last shift. Not this time.'),
  week: l('Bu hafta burada ₺{n} kaptırmıştın. Bu kez yutmadın.', 'You lost ₺{n} here this week. Not this time.'),
  lastWeek: l('Geçen hafta burada ₺{n} kaptırmıştın. Bu kez yutmadın.', 'You lost ₺{n} here last week. Not this time.'),
  older: l('Daha önce burada ₺{n} kaptırmıştın. Bu kez yutmadın.', 'You lost ₺{n} here before. Not this time.'),
};
const FOOLED: Record<When, L10n> = {
  yesterday: l('Dün burada kanmıştın. Bu kez yutmadın.', 'She fooled you here yesterday. Not this time.'),
  last: l('Geçen mesai burada kanmıştın. Bu kez yutmadın.', 'She fooled you here last shift. Not this time.'),
  week: l('Bu hafta burada kanmıştın. Bu kez yutmadın.', 'She fooled you here this week. Not this time.'),
  lastWeek: l('Geçen hafta burada kanmıştın. Bu kez yutmadın.', 'She fooled you here last week. Not this time.'),
  older: l('Daha önce burada kanmıştın. Bu kez yutmadın.', 'She fooled you here before. Not this time.'),
};
export const rematchText = (r: RematchWon): L10n => (r.lira > 0 ? TOOK : FOOLED)[r.when];

// What she usually says at that moment: the special line takes its place.
const LEVELS = [0, 1, 2, 3] as const;
const ANSWERS: Record<'caught' | 'believed', LineId[]> = {
  caught: [...LEVELS.map((m) => `dodge_${m}` as LineId), 'detour_skip_calm', 'detour_skip_angry', 'scenic_skip'],
  believed: [...LEVELS.flatMap((m) => [`fell_${m}`, `crash_mine_${m}`] as LineId[]), 'spite_won_2', 'spite_won_3', 'scenic_view',
    'fx_mural', 'fx_pit', 'fx_market', 'fx_wedding', 'fx_van', 'fx_teagarden', 'fx_stairs', 'fx_quay', 'fx_mosque', 'fx_bollards', 'fx_parking'] as LineId[],
};

const isSpot = (v: unknown): v is Spot => {
  const s = v as Spot | null;
  return !!s && [s.node, s.edge, s.lira, s.shift, s.times].every(Number.isFinite);
};
function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  return {
    spots: Array.isArray(v?.spots) ? v.spots.filter(isSpot) : [],
    week: Number.isFinite(v?.week) ? v!.week! : 0,
    before: Number.isFinite(v?.before) ? v!.before! : null,
  };
}

const worth = (s: Spot) => s.lira + (s.blocker ? WALL_WORTH : 0);
const fresh = () => ({
  fooled: [] as Spot[], // this shift, one per junction and street
  beaten: [] as Spot[], // rematches won: off the list
  again: false, // ...or fallen for it again: one of the two a shift, or it wears off
  won: null as RematchWon | null,
});

export function createRematch(host: WatchHost): ShiftWatcher {
  const { graph, state, voice } = host;
  let t = fresh();
  let mem = read();
  let waiting: { spot: Spot; when: When; times: number; paid: boolean; left: number } | null = null; // her word on falling for it again

  const now = () => careerShifts() + 1;
  const on = () => state.week !== null && state.phase === 'driving';
  const same = (a: { node: NodeId; edge: EdgeId }) => (b: { node: NodeId; edge: EdgeId }) => a.node === b.node && a.edge === b.edge;

  function whenWas(shift: number): When {
    if (shift >= mem.week) return shift === now() - 1 ? 'yesterday' : 'week';
    if (shift === now() - 1) return 'last';
    return mem.before !== null && shift >= mem.before ? 'lastWeek' : 'older';
  }

  function newWeek() {
    const first = now() - state.week!.shift + 1;
    if (first === mem.week) return;
    mem = { ...mem, before: mem.week || null, week: first };
    writeJSON(KEY, mem);
  }

  function say(which: RematchCase, when: When, paid: boolean, wall: boolean) {
    const { lines, mood, emoji } = REMATCH_LINES[which];
    const fits = (x: RematchLine) => !x.only || (x.only === 'paid' ? paid : (when === 'yesterday' || when === 'last') && (x.only === 'yesterday' ? when === 'yesterday' : wall));
    const at = pickIndex(`rematch_${which}`, lines.length, Math.random, (i) => fits(lines[i]));
    const order = state.order;
    voice.sayText(lines[at].text, { mood, emoji, critical: true, ttl: SAY_WITHIN, topic: 'rematch', valid: () => state.order === order });
  }

  function lieEnded(lie: LieTold) {
    const { node = -1, edge } = lie;
    if (node < 0 || edge === null) return;
    const spot = mem.spots.find(same({ node, edge }));
    const known = spot && !t.beaten.some(same(spot)) && !t.fooled.some(same(spot)) ? spot : null;
    if (lie.caught) {
      if (!known || t.won || t.again) return;
      const when = whenWas(known.shift);
      t.won = { lira: known.lira, when };
      t.beaten.push(known);
      for (const id of ANSWERS.caught) voice.drop(id);
      say('won', when, known.lira > 0, false);
      host.emit({ type: 'toast', text: TITLE, sub: rematchText(t.won), params: { n: known.lira }, icon: 'ui/yoldas/offended.png', tone: 'good', ms: NOTICE_MS, stamp: true });
      track('won');
      return;
    }
    const times = (known?.times ?? 0) + 1;
    const last = t.fooled.find(same({ node, edge }));
    if (last) last.lira = Math.max(last.lira, lie.lira);
    else t.fooled.push({ node, edge, lira: lie.lira, blocker: graph.edges[edge].blocker, shift: now(), times });
    if (!known || t.won || t.again) return;
    t.again = true;
    waiting = { spot: known, when: whenWas(known.shift), times, paid: known.lira > 0 && lie.lira > 0, left: graph.edges[edge].fake ? HIT_WAIT : 0 };
    if (!waiting.left) sayAgain(false);
    track('lost');
  }

  function sayAgain(wall: boolean) {
    if (!waiting) return;
    const { spot, when, times, paid } = waiting;
    waiting = null;
    for (const id of ANSWERS.believed) voice.drop(id);
    say(times > 2 ? 'always' : 'again', when, paid, wall && (spot.blocker === 'wall' || spot.blocker === 'mural') && graph.edges[spot.edge].blocker === spot.blocker);
  }

  return {
    id: 'rematch',
    start() {
      if (state.week) newWeek();
    },
    nav(e: NavEvent) {
      if (waiting && e.type === 'fakeRoadHit' && e.edge === waiting.spot.edge) sayAgain(true);
    },
    event(e: ShiftEvent) {
      if (e.type === 'lieEnded' && on()) lieEnded(e.lie);
      else if (e.type === 'target') waiting = null;
    },
    tick(dt) {
      if (waiting && (waiting.left -= dt) <= 0) sayAgain(false);
    },
    // Only a finished shift is remembered, so "yesterday" never means one that was thrown away.
    finish(sum: ShiftSummary) {
      if (t.won) sum.rematch = t.won;
      if (sum.week === undefined) return;
      const dear = t.fooled.filter((s) => worth(s) >= WORTH_MIN).sort((a, b) => worth(b) - worth(a)).filter((s, i) => i < KEEP_PER_SHIFT || s.times > 1);
      const rest = mem.spots.filter((s) => !t.beaten.some(same(s)) && !dear.some(same(s)) && careerShifts() - s.shift < KEEP_FOR);
      mem = { ...mem, spots: [...dear, ...rest].slice(0, KEEP) };
      writeJSON(KEY, mem);
    },
    reset() {
      t = fresh();
      mem = read();
      waiting = null;
    },
    save: () => t,
    load(saved) {
      const s = saved as Partial<typeof t> | undefined;
      if (Array.isArray(s?.fooled) && Array.isArray(s.beaten)) t = { ...t, ...s };
    },
  };
}
