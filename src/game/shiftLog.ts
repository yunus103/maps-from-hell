// What a shift did for the player, beyond its sums: the lie worth telling, what every card brought, what the rank and
// the parts added to the fares, what was found. Fed with the shift's own events and the navigator's; plain TS.
import type {
  BlockerKind, EdgeId, L10n, LieKind, NavEvent, NodeId, RoadGraph, ShiftEvent, ShiftState, ShiftSummary, UpdateId, YoldasMood,
} from './types';
import { BASE_MODIFIERS } from './types';
import { COLLECTION_KEYS, collections, type CollectionKey, type Collections } from './collections';
import { isLate, tipShare } from './orders';
import { careerShifts } from './progression';
import { playDay, type Streak } from './streak';
import { LIE_CUT } from './tip';
import { partsPay, safeCutMul } from './vehicles';
import { payRaise } from './week';

export interface LieTold {
  kind: LieKind;
  caught: boolean;
  lira: number; // believed: what went into her safe; caught: what would have gone there
  edge: EdgeId | null; // the street she named
  street: string | null; // its name on the plate
  blocker: BlockerKind | null; // what the car ran into at its end
  opening?: true; // the career's first, into the painted wall
  node?: NodeId; // where it was told; -1 between two junctions
}
export interface CardGain {
  id: UpdateId;
  paid: number; // ₺ it brought
  saved: number; // ₺ it kept from being lost
  times: number; // for those without a price: how often it helped
}
export type ShareMark = 'ok' | 'late' | 'fail' | 'wall';
export interface ShiftStory {
  lie: LieTold | null;
  mood: YoldasMood; // hers when the shift ended
  cards: CardGain[]; // the ones that did something, the best first
  raise: number; // ₺ of the fares that came from the rank
  parts: number; // ...and from the vehicle's parts
  pair: number; // ₺ of them for carrying two at once
  big: number; // ₺ of the fares a big job paid
  loadLoss: number; // ₺ of tip the damaged loads cost
  riders: number; // ₺ of tip the passengers added, less what they took
  bestTip: { who: L10n | null; tip: number } | null;
  found: Partial<Record<CollectionKey, number>>; // new this shift
  marks: ShareMark[]; // one per order outcome and closed road hit, in order: the Daily Route's result as emoji
}

const fresh = () => ({
  believed: null as LieTold | null,
  caught: null as LieTold | null,
  mood: 0 as YoldasMood,
  cards: {} as Partial<Record<UpdateId, CardGain>>,
  harm: 0, // health points lost
  raise: 0, parts: 0, pair: 0, big: 0, loadLoss: 0, riders: 0,
  bestTip: null as ShiftStory['bestTip'],
  marks: [] as ShareMark[],
  wall: null as EdgeId | null, // the street of the career's opening lie
});

const HIT_BONUS = 1.5; // a crash makes the better story than a dearer detour
const worth = (l: LieTold) => l.opening ? Infinity : l.lira * (l.blocker ? HIT_BONUS : 1) + (l.blocker ? 1 : 0);

// ended: every lie as it ends, with what it cost or kept.
export function createShiftLog(graph: RoadGraph, state: ShiftState, ended?: (lie: LieTold) => void) {
  let t = fresh();
  let had: Collections = collections();
  const calls = new Map<NodeId, EdgeId | null>(); // where her latest call at a junction led
  const kinds = new Map<NodeId, LieKind>();
  let open: Omit<LieTold, 'lira'> | null = null; // decided, its money follows with the tip event
  let hit: { edge: EdgeId; blocker: BlockerKind } | null = null; // the closed road the car just ran into
  let back = 0; // ₺ just out of the safe

  function told(kind: LieKind, caught: boolean, edge: EdgeId | null, node = -1): Omit<LieTold, 'lira'> {
    const e = edge === null ? null : graph.edges[edge];
    if (e && edge === t.wall) return { kind: 'fake', caught, edge, street: e.name ?? null, blocker: caught ? null : e.blocker ?? null, opening: true, node };
    // Second half of a lie in two steps: only the first junction has a 'lie' event.
    return { kind: e?.fake ? 'fake' : kind, caught, edge, street: e?.name ?? null, blocker: !caught && hit && hit.edge === edge ? hit.blocker : null, node };
  }

  function settle(lira: number) {
    if (!open) return;
    const lie: LieTold = { ...open, lira };
    open = null;
    const slot = lie.caught ? 'caught' : 'believed';
    const best = t[slot];
    if (!best || worth(lie) > worth(best)) t[slot] = lie;
    ended?.(lie);
  }

  // A card's work. Cards not held are never named by the events, so no check here.
  function gain(id: UpdateId, what: Partial<Omit<CardGain, 'id'>>) {
    const g = (t.cards[id] ??= { id, paid: 0, saved: 0, times: 0 });
    g.paid += what.paid ?? 0;
    g.saved += what.saved ?? 0;
    g.times += what.times ?? 0;
  }
  const held = (id: UpdateId) => state.cards.some((c) => c.id === id);
  const cutOf = (tip: number) => Math.floor(tip * LIE_CUT * safeCutMul());

  // Before the shift handles it: its tip events belong to this one.
  function nav(e: NavEvent) {
    if (e.type === 'mood') t.mood = e.level;
    if (e.type === 'fakeRoadHit') t.marks.push('wall');
    if (state.phase !== 'driving') return;
    if (e.type === 'command') calls.set(e.command.node, e.command.meantEdge);
    else if (e.type === 'lie') kinds.set(e.node, e.kind);
    else if (e.type === 'decision') {
      const lie = !e.bend && (e.outcome === 'followLie' || e.outcome === 'dodgeLie');
      const edge = calls.get(e.node) ?? null;
      if (lie && t.wall === null && edge !== null && graph.edges[edge].blocker === 'mural' && state.week && careerShifts() === 0) t.wall = edge;
      open = lie ? told(kinds.get(e.node) ?? 'detour', e.outcome === 'dodgeLie', edge, e.node) : null;
    } else if (e.type === 'lieExposed' && e.kind === 'door') open = told('door', e.caught, null);
    else if (e.type === 'fakeRoadHit' && e.followed) {
      const { blocker } = graph.edges[e.edge];
      if (!blocker) return;
      hit = { edge: e.edge, blocker };
      if (t.believed?.edge === e.edge) t.believed.blocker = blocker;
    }
  }

  function delivered(e: Extract<ShiftEvent, { type: 'delivered' }>) {
    const { offer, fare, tip, pair, late } = e.result;
    t.marks.push(late ? 'late' : 'ok');
    if (state.daily === null) {
      const parts = partsPay();
      t.parts += fare * (1 - 1 / parts);
      t.raise += (fare / parts) * (1 - 1 / payRaise());
    }
    t.pair += pair ?? 0;
    if (offer.mission?.kind === 'big') t.big += fare;
    if (tip > (t.bestTip?.tip ?? 0)) t.bestTip = { who: offer.customer ?? null, tip };
    if (held('p_greedy')) gain('p_greedy', { paid: Math.max(0, tip - BASE_MODIFIERS.tipCap) });
    const o = state.order;
    if (o && held('p_haggle') && isLate(o)) gain('p_haggle', { saved: tip * (1 - tipShare(o, { ...state.mods, tipDecayMul: 1 }) / tipShare(o, state.mods)) });
  }

  function event(e: ShiftEvent) {
    if (e.type === 'delivered') delivered(e);
    else if (e.type === 'cancelled') t.marks.push('fail');
    else if (e.type === 'safe') back = e.reason === 'caught' ? -e.delta : 0;
    else if (e.type === 'cardFelt') gain(e.card.id, e.amount > 0 ? { paid: e.amount } : { times: 1 });
    else if (e.type === 'tip') {
      if (e.reason === 'lie') settle(-e.delta);
      else if (e.reason === 'dodge') settle(open?.kind === 'door' ? back : cutOf(e.value - e.delta));
      else if (e.reason === 'forgiven') {
        gain('p_credit', { saved: cutOf(e.value) });
        if (open) ended?.({ ...open, lira: 0 });
        open = null;
      } else if (e.reason === 'load') {
        t.loadLoss -= e.delta;
        if (held('p_box')) gain('p_box', { saved: -e.delta * (1 / (state.mods.packageDamageMul || 1) - 1) });
      } else if (e.reason === 'passenger') {
        t.riders += e.delta;
        if (e.delta > 0 && held('p_sweet')) gain('p_sweet', { paid: e.delta * (1 - 1 / state.mods.passengerMul) });
      }
      back = 0;
    }
  }

  // The lie to tell: the career's opening one, else one seen through if there were more of those, else the one that cost the most.
  function lie(caughtMore: boolean): LieTold | null {
    if (t.caught?.opening) return t.caught;
    if (t.believed?.opening) return t.believed;
    return caughtMore ? t.caught ?? t.believed : t.believed ?? t.caught;
  }

  function lateGains(sum: ShiftSummary) {
    if (sum.repairFree) return;
    if (held('p_sanayi')) gain('p_sanayi', { saved: sum.repairs + (sum.repairCapped ? 0 : sum.repairBill) }); // half price: it saved what was paid
    if (held('p_kasko') && !sum.repairCapped) gain('p_kasko', { saved: t.harm * (1 / (state.mods.carDamageMul || 1) - 1) });
    if (sum.week?.status === 'reached' && held('p_fool')) gain('p_fool', { paid: sum.week.safePaid * (1 - 1 / state.mods.safePaidMul) });
  }

  // Adds what it knows to the summary of the shift that just ended, and marks the day as played.
  function finish(sum: ShiftSummary) {
    lateGains(sum);
    const round = (g: CardGain): CardGain => ({ ...g, paid: Math.round(g.paid), saved: Math.round(g.saved) });
    const now = collections();
    const found: ShiftStory['found'] = {};
    for (const k of COLLECTION_KEYS) if (now[k].found > had[k].found) found[k] = now[k].found - had[k].found;
    sum.story = {
      lie: lie(sum.liesDodged > sum.liesFollowed),
      mood: t.mood,
      cards: Object.values(t.cards).map(round).filter((g) => g.paid + g.saved + g.times > 0).sort((a, b) => b.paid + b.saved - a.paid - a.saved),
      raise: Math.round(t.raise), parts: Math.round(t.parts), pair: t.pair, big: t.big, loadLoss: t.loadLoss, riders: t.riders,
      bestTip: t.bestTip, found, marks: t.marks,
    };
    const day: Streak = playDay();
    sum.streak = day.days;
  }

  return {
    nav, event, finish,
    sawWall: (): boolean => !!open?.opening && open.caught, // right after the decision
    sawFake: (): boolean => open?.kind === 'fake' && open.caught, // any closed road she wanted the car in; same moment
    harm: (points: number) => void (t.harm += points),
    // The closed road of the dearest lie so far: is it this one? (which crash is worth a photo)
    isStory: (edge: EdgeId): boolean => t.believed?.edge === edge && t.believed.blocker !== null,
    // For an unfinished shift on disk; load() comes after reset(). A snapshot without it just tells the rest of the shift.
    save: () => ({ t, had }),
    load(s: { t: typeof t; had: typeof had } | undefined) {
      if (!s?.t || !s.had) return;
      t = { ...t, ...s.t };
      had = { ...had, ...s.had };
    },
    reset() {
      t = fresh();
      had = collections();
      calls.clear();
      kinds.clear();
      open = hit = null;
      back = 0;
    },
  };
}
