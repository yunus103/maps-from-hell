// Rare encounters: at most one in a shift and none in about half of them, so that somebody who has played for weeks
// still meets something new. A side system (watchers.ts): it waits for a quiet stretch, speaks through the voice queue
// like everybody else, and remembers what it needs to refer back to. Career only: a Daily Route is the same for all.
import { hourAt } from './dayHours';
import { customerSpeakerOf } from './customers';
import { DARE_LINES, ENCOUNTER_LINES, type Beat, type DareId, type EncounterId } from './encounterLines';
import { pickIndex } from './lineBag';
import { PASSENGERS } from './passengers';
import { careerShifts, isFound } from './progression';
import { encounterSeen } from './telemetry';
import type { CarSample, L10n, NavEvent, PassengerId, ShiftEvent, ShiftSummary, Speaker } from './types';
import type { ShiftWatcher, WatchHost } from './watchers';
import { readJSON, writeJSON } from '../storage';
import { landmarks } from '../world/districtMap';

const KEY = 'mfh.encounters.v1';
const CHANCE = 0.68; // of a shift getting one; some never find their moment, about half do (tools/liveSim.ts)
const FROM = [0.08, 0.45]; // share of the shift worked before it may come
const UNTIL = 0.9;
const FIRST_AFTER = 2; // deliveries in the career's first shift: she has enough to teach there
const REST = 25; // shifts before the same one again
const APOLOGY_REST = 60; // she means it, so it must not become a habit
const NEW_WEIGHT = 4; // one never seen is this much likelier
const SHORTLIST = 6; // of the shift's ranking may come at first, all of them by the end: the special ones get their chance
const QUIET = 3.5; // s without a word or a crash
const ABOARD = 12; // s after a pickup
const START_WITHIN = 10; // s for the first word to find its gap, or something else is tried
const REPLY_WITHIN = 14;
const CUSTOMERS = 24;
const SPOTS = 8;
const SPOT_R = 12; // m
const CRASH = 5; // m/s
const CRASH_SETTLE = 1.5; // s: by then a closed road has made itself known, she has her own words for those
const PLACE_R = 90; // m
const LAST_SECOND = 10; // s left at the door
const ROUGH = 55; // health
const AWAY = 3; // shifts within which the hairdresser's customer calls back

interface Known { name: string; how: 'good' | 'late' | 'mess'; shift: number }
interface Spot { x: number; z: number; shift: number }
interface Save {
  seen: Partial<Record<EncounterId, number>>; // the shift it last came in, 1 = the career's first
  last: number;
  known: Known[]; // customers, the latest first
  spots: Spot[]; // where the car was crashed
  teyze: number; // the last shift Ayşe Teyze rode in
  great: number; // the last outstanding shift
}

interface Dare { id: DareId; left: number; got: number; order: number | null }
const DARES: Record<DareId, { pay: number; time: number; title: L10n; sub: L10n }> = {
  drift: { pay: 40, time: 45, title: { tr: '3 saniye yan git', en: 'Slide for 3 seconds' }, sub: { tr: '45 saniyen var · ₺40', en: '45 seconds · ₺40' } },
  hurry: { pay: 35, time: 0, title: { tr: '{n} saniyede kapıda ol', en: 'Be at the door in {n} seconds' }, sub: { tr: 'Erken gelirsen ₺35', en: 'Make it for ₺35' } },
  clean: { pay: 25, time: 60, title: { tr: '1 dakika hiç çarpma', en: 'No crash for 1 minute' }, sub: { tr: 'İddia: ₺25', en: 'The bet: ₺25' } },
};
const DRIFT_NEED = 3; // s in all
const HURRY_SHARE = 0.55; // of the time left
const HURRY_MIN = 40; // s left on the order for the offer to be made
const WON: L10n = { tr: 'SÖZ SÖZDÜR!', en: 'A DEAL IS A DEAL!' };
const SORRY_PAY = 30;
const SORRY: L10n = { tr: 'YOLDAŞ özür diledi', en: 'YOLDAŞ said sorry' };
const PAID: L10n = { tr: '+₺{n}', en: '+₺{n}' };

const caller = (tr: string, en: string, voiceKey: string): Speaker => ({ kind: 'customer', label: { tr: `📞 ${tr}`, en: `📞 ${en}` }, pitch: 1, rate: 1.1, voiceRank: 1, voiceKey });
const CALLERS: Partial<Record<Beat['who'], Speaker>> = {
  nermin: caller('Nermin Teyze', 'Auntie Nermin', 'nermin'),
  mechanic: caller('Usta', 'Mechanic', 'mechanic'),
  yoldas_b: caller('RotaCan', 'RotaCan', 'yoldas_b'),
  customer_f: caller('Bilinmeyen numara', 'Unknown number', 'customer_f'),
  customer_m: caller('Bilinmeyen numara', 'Unknown number', 'customer_m'),
};

const fresh = () => ({
  due: false,
  from: 0,
  ranking: [] as EncounterId[],
  known: [] as Known[], // this shift's, remembered once it is finished
  spots: [] as Spot[],
  teyze: false,
  believed: 0,
  dare: null as Dare | null,
});

function read(): Save {
  const v = readJSON<Partial<Save>>(KEY, {});
  const n = (x: unknown) => (Number.isFinite(x) ? (x as number) : 0);
  return {
    seen: v.seen && typeof v.seen === 'object' ? v.seen : {},
    last: n(v.last), teyze: n(v.teyze), great: n(v.great),
    known: Array.isArray(v.known) ? v.known.filter((k) => typeof k?.name === 'string') : [],
    spots: Array.isArray(v.spots) ? v.spots.filter((s) => Number.isFinite(s?.x) && Number.isFinite(s.z)) : [],
  };
}

let running: () => number | null = () => null;
/** s left of a bet made on the road, null without one. For the view. */
export const dareLeft = () => running();

export function createEncounters(host: WatchHost): ShiftWatcher {
  const { graph, state, voice } = host;
  let mem = read();
  let t = fresh();
  let quiet = 0;
  let aboard = 0; // s since the last pickup
  let starting = 0; // s left for a chosen one's first word
  let mood = 0;
  let toldInto: { node: number; edge: number | null } | null = null; // where her last call pointed
  let crash: { x: number; z: number; settle: number } | null = null;
  let crashRest = 0;
  let leftAtDoor = 0;
  let near: string[] = [];

  const now = () => careerShifts() + 1;
  const on = () => state.week !== null && state.phase === 'driving';
  running = () => (on() && t.dare ? t.dare.left : null);
  const rider = (): PassengerId | null => (state.order?.phase === 'toDropoff' ? state.order.offer.item.passenger ?? null : null);
  // Somebody who ordered a parcel that is on its way to them, and nobody with a story of their own.
  const buyer = (): L10n | null => {
    const o = state.order;
    return o && o.phase === 'toDropoff' && !o.offer.item.passenger && !o.offer.mission && !state.second ? o.offer.customer ?? null : null;
  };
  const before = (how: Known['how']) => {
    const name = buyer()?.en;
    return !!name && mem.known.find((k) => k.name === name)?.how === how;
  };
  const alone = () => !!state.order && !rider();
  const timeLeft = () => (state.order ? state.order.offer.expectedTime - state.order.elapsed : 0);
  const rested = (id: EncounterId) => mem.seen[id] === undefined || now() - mem.seen[id]! >= (id === 'apology' ? APOLOGY_REST : REST);

  // weight: how readily it comes. when: true only if every word of it is true right now. Without `when` it answers
  // something that just happened, see tryNow.
  const POOL: Record<EncounterId, { weight: number; when?: () => boolean }> = {
    teyze_gurbet: { weight: 3, when: () => rider() === 'teyze' },
    abi_flirt: { weight: 3, when: () => rider() === 'abi' },
    plaza_hire: { weight: 3, when: () => rider() === 'plaza' },
    student_homework: { weight: 3, when: () => rider() === 'student' },
    tourist_word: { weight: 3, when: () => rider() === 'tourist' },
    bride_doubt: { weight: 3, when: () => rider() === 'bride' },
    grandpa_dare: { weight: 3, when: () => rider() === 'grandpa' && timeLeft() > DARES.drift.time },
    grandpa_gossip: { weight: 3, when: () => rider() === 'grandpa' && mem.teyze > 0 },
    again_good: { weight: 1, when: () => before('good') },
    again_late: { weight: 3, when: () => before('late') },
    again_mess: { weight: 3, when: () => before('mess') },
    hurry_dare: { weight: 1, when: () => !!buyer() && timeLeft() > HURRY_MIN },
    nermin_riza: { weight: 0.8, when: () => alone() && isFound('story', 'nermin_1') && isFound('story', 'riza_1') },
    wrong_number: { weight: 0.7, when: alone },
    wrong_number_back: { weight: 6, when: () => alone() && mem.seen.wrong_number !== undefined && now() - mem.seen.wrong_number <= AWAY },
    rival: { weight: 0.6, when: () => alone() && now() > 3 },
    mechanic_noise: { weight: 1.5, when: () => alone() && state.health < ROUGH },
    clean_dare: { weight: 0.8, when: alone },
    midnight: { weight: 0.8, when: () => alone() && mood < 2 && hourAt(state.hours, state.clock01) >= 24.1 && hourAt(state.hours, state.clock01) < 28 },
    galata: { weight: 1.5, when: () => near.includes('galata_kulesi') },
    apology: { weight: 0.1, when: () => mood < 2 && now() >= 8 && t.believed >= 3 },
    proud: { weight: 3, when: () => mem.great > 0 && mem.great === now() - 1 && mood < 2 },
    short_lie: { weight: 1 },
    same_spot: { weight: 1 },
    last_second: { weight: 1 },
  };
  const ALL = Object.keys(POOL) as EncounterId[];

  const open = () => on() && t.due && starting <= 0 && !t.dare && state.clock01 >= t.from && state.clock01 < UNTIL
    && (careerShifts() > 0 || state.deliveries >= FIRST_AFTER) && !state.mods.silent && !state.mods.phoneDead && state.overtime === null;

  function seen(id: EncounterId) {
    t.due = false;
    starting = 0;
    mem.seen[id] = mem.last = now();
    writeJSON(KEY, mem);
    encounterSeen(id);
  }

  function speakerOf(who: Beat['who'], customer: L10n | null): Speaker | undefined {
    if (who === 'yoldas') return undefined;
    if (who === 'customer') return customer ? caller(customer.tr, customer.en, customerSpeakerOf(customer)) : CALLERS.customer_m;
    return CALLERS[who] ?? PASSENGERS[who as PassengerId].speaker;
  }

  // One line at a time: the next goes into the queue when the one before it starts.
  function say(beats: readonly Beat[], customer: L10n | null, begun?: () => void, done?: () => void, valid = () => state.phase === 'driving') {
    const [beat, ...rest] = beats;
    let heard = false; // a line cut short by a direction is said again, and starts twice
    voice.sayText(beat.text, {
      speaker: speakerOf(beat.who, customer), mood: beat.mood, critical: true, ttl: begun ? START_WITHIN : REPLY_WITHIN, valid,
      onPlay() {
        if (heard) return;
        heard = true;
        begun?.();
        if (rest.length) say(rest, customer, undefined, done, valid);
        else done?.();
      },
    });
  }

  const takeOf = (id: EncounterId): readonly Beat[] => ENCOUNTER_LINES[id][pickIndex(`enc_${id}`, ENCOUNTER_LINES[id].length)];

  function begin(id: EncounterId) {
    starting = START_WITHIN;
    const order = state.order;
    const own = !!rider() || !!buyer() && takeOfNeedsBuyer(id);
    say(takeOf(id), buyer(), () => seen(id), () => after(id), () => state.phase === 'driving' && (!own || state.order === order));
  }
  const takeOfNeedsBuyer = (id: EncounterId) => ENCOUNTER_LINES[id].some((take: readonly Beat[]) => take.some((x) => x.who === 'customer'));

  function after(id: EncounterId) {
    if (id === 'grandpa_dare') dare('drift');
    else if (id === 'hurry_dare') dare('hurry');
    else if (id === 'clean_dare') dare('clean');
    else if (id === 'apology') {
      host.pay(SORRY_PAY);
      host.emit({ type: 'toast', text: SORRY, sub: PAID, params: { n: SORRY_PAY }, icon: 'ui/yoldas/sad.png', tone: 'good', ms: 3500, stamp: true });
    }
  }

  function tryNow(id: EncounterId) {
    if (open() && rested(id)) begin(id);
  }

  function dare(id: DareId) {
    const { title, sub, time } = DARES[id];
    const left = time || Math.floor(timeLeft() * HURRY_SHARE);
    if (left <= 0) return;
    t.dare = { id, left, got: 0, order: id === 'clean' ? null : state.order?.offer.id ?? null };
    host.emit({ type: 'toast', text: title, sub, params: { n: left }, icon: 'ui/icons/timer.svg', tone: 'info', ms: 4000 });
  }

  function endDare(won: boolean, customer: L10n | null = null, quietly = false) {
    const { id } = t.dare!;
    t.dare = null;
    const { pay } = DARES[id];
    if (won) {
      host.pay(pay);
      host.emit({ type: 'toast', text: WON, sub: PAID, params: { n: pay }, icon: 'ui/icons/cash.svg', tone: 'good', ms: 3500, stamp: true });
    }
    if (!quietly) say(DARE_LINES[id][won ? 'won' : 'lost'], customer);
  }

  function runDare(dt: number, car: CarSample) {
    const d = t.dare!;
    d.left -= dt;
    if (d.id === 'drift') {
      if (car.drifting) d.got += dt;
      if (d.got >= DRIFT_NEED) return endDare(true);
    } else if (d.id === 'clean' && car.impact >= CRASH) return endDare(false);
    if (d.left <= 0) endDare(d.id === 'clean');
  }

  // The one that stands highest in this shift's ranking and is true right now.
  function look() {
    const share = (state.clock01 - t.from) / (UNTIL - t.from);
    const list = t.ranking.slice(0, SHORTLIST + Math.ceil(share * t.ranking.length));
    const id = list.find((x) => POOL[x].when!());
    if (id) begin(id);
  }

  const sameSpot = (a: { x: number; z: number }) => (b: Spot) => Math.hypot(a.x - b.x, a.z - b.z) < SPOT_R;

  function crashed(dt: number, car: CarSample) {
    crashRest -= dt;
    if (!crash && car.impact >= CRASH && crashRest <= 0) {
      crash = { x: car.x, z: car.z, settle: CRASH_SETTLE };
      crashRest = 4;
    }
    if (!crash || (crash.settle -= dt) > 0) return;
    if (mem.spots.some(sameSpot(crash))) tryNow('same_spot');
    if (!t.spots.some(sameSpot(crash))) t.spots.push({ x: Math.round(crash.x), z: Math.round(crash.z), shift: now() });
    crash = null;
  }

  function delivered(e: Extract<ShiftEvent, { type: 'delivered' }>) {
    leftAtDoor = timeLeft();
    const { offer, late, arrived } = e.result;
    if (offer.item.passenger === 'teyze') t.teyze = true;
    else if (!offer.item.passenger && !offer.mission && offer.customer) {
      const how = arrived === 'mess' ? 'mess' : late ? 'late' : e.result.stars >= 4 ? 'good' : null;
      if (how) t.known.unshift({ name: offer.customer.en, how, shift: now() });
    }
    if (t.dare?.order === offer.id) endDare(t.dare.id === 'hurry', offer.customer ?? null, t.dare.id === 'hurry');
  }

  return {
    id: 'encounters',
    start() {
      if (state.week === null || mem.last === now()) return;
      t.due = host.rand() < CHANCE;
      t.from = FROM[0] + host.rand() * (FROM[1] - FROM[0]);
      const luck = new Map(ALL.map((id) => [id, host.rand() ** (1 / (POOL[id].weight * (mem.seen[id] === undefined ? NEW_WEIGHT : 1)))]));
      t.ranking = ALL.filter((id) => POOL[id].when && rested(id)).sort((a, b) => luck.get(b)! - luck.get(a)!);
    },
    nav(e: NavEvent) {
      if (e.type === 'mood') mood = e.level;
      else if (e.type === 'command') toldInto = { node: e.command.node, edge: e.command.meantEdge };
      else if (e.type === 'fakeRoadHit') {
        crash = null;
        crashRest = 4; // the hit itself is told only after this
      }
      else if (e.type === 'decision' && e.outcome === 'ignoreLie' && !e.bend && toldInto?.node === e.node && toldInto.edge !== null && !graph.edges[toldInto.edge].fake) tryNow('short_lie');
    },
    event(e) {
      if (!on()) return;
      if (e.type === 'lieEnded' && !e.lie.caught) t.believed++;
      else if (e.type === 'pickedUp') aboard = 0;
      else if (e.type === 'delivered') delivered(e);
      else if (e.type === 'cancelled' && t.dare?.order != null) t.dare = null;
    },
    door(moment, result) {
      const customer = result.offer.customer;
      if (!moment.line || !open() || !rested('last_second') || result.late || leftAtDoor > LAST_SECOND || result.offer.item.passenger || result.offer.mission || !customer) return null;
      seen('last_second');
      return takeOf('last_second')[0].text;
    },
    tick(dt, car) {
      if (!on()) return;
      aboard += dt;
      starting -= dt;
      crashed(dt, car);
      if (t.dare) runDare(dt, car);
      quiet = voice.current() || car.impact >= CRASH ? 0 : quiet + dt;
      if (quiet < QUIET || !open() || (state.order?.phase === 'toDropoff' && aboard < ABOARD)) return;
      quiet = QUIET - 1; // looks once a second
      near = landmarks().filter((l) => Math.hypot(l.x - car.x, l.z - car.z) < PLACE_R).map((l) => l.id);
      look();
    },
    // Only a finished shift is remembered.
    finish(sum: ShiftSummary) {
      if (sum.week === undefined) return;
      const shift = careerShifts();
      const names = new Set(t.known.map((k) => k.name));
      mem.known = [...t.known, ...mem.known.filter((k) => !names.has(k.name))].slice(0, CUSTOMERS);
      mem.spots = [...t.spots, ...mem.spots.filter((s) => !t.spots.some(sameSpot(s)))].slice(0, SPOTS);
      if (t.teyze) mem.teyze = shift;
      if (sum.record && sum.reason === 'time' && !sum.unranked) mem.great = shift;
      writeJSON(KEY, mem);
    },
    reset() {
      mem = read();
      t = fresh();
      quiet = aboard = starting = crashRest = leftAtDoor = mood = 0;
      toldInto = crash = null;
      near = [];
    },
    save: () => t,
    load(saved) {
      const s = saved as Partial<typeof t> | undefined;
      if (!Array.isArray(s?.ranking) || !Array.isArray(s.known) || !Array.isArray(s.spots)) return;
      t = { ...t, ...s, ranking: s.ranking.filter((id) => id in POOL) };
    },
  };
}
