// The shift's dare: one extra goal, free to ignore. The pool as data, what each entry counts, and which one a shift
// gets. Plain TS; goalWatch.ts runs it during a shift, tools/goalSim.ts measures how often each one is done.
import type { DayHours, L10n, NavEvent, PackageKind, RoadGraph, ShiftEvent, ShiftModifiers, ShiftState, ShopTag } from './types';
import type { CarSample } from './types';
import type { VehicleDef } from './vehicles';
import type { RankPowers } from './progression';
import { districtAt, landmarks } from '../world/districtMap';
import { DISCOVER_REACH } from './discovery';
import { DUSK_HOUR, hourAt } from './dayHours';

const t = (en: string, tr: string): L10n => ({ en, tr });

export type GoalGroup = 'lies' | 'money' | 'jobs' | 'cargo' | 'places' | 'drive';
export type GoalUnit = 'n' | 'lira' | 'km' | 'time' | 's'; // time: s shown as 1:40
export const LEVELS = 3; // easy, normal, hard

// Everything that decides whether a goal can be done today, and how much of it.
export interface GoalDay {
  hours: DayHours;
  mods: ShiftModifiers;
  powers: RankPowers;
  vehicle: VehicleDef;
  raise: number; // × every fare: rank and vehicle parts
  districts: number;
  spots: number; // landmarks on the map
  furious: boolean; // the player's "always furious" setting
}

// What a goal has counted so far; plain numbers, saved with an unfinished shift.
export interface GoalMemo {
  n: number; // progress towards the target
  at: number; // the goal's own scratch number
  seen: string[];
}
interface Ctx {
  readonly param: number; // the number in the goal's text
  readonly state: Readonly<ShiftState>;
  readonly graph: RoadGraph;
  readonly left: number; // s until the current order is late, as of the last frame
}

export interface GoalDef {
  id: string;
  group: GoalGroup;
  name: L10n;
  text: L10n; // {n}: the number for the level; [one|many] picks the English word for it
  unit?: GoalUnit; // of the number and the progress; absent: a plain count
  // The number per level; 0: not possible today.
  need: (d: GoalDay, level: number) => number;
  once?: true; // the number is a condition, to be met one time
  quiet?: true; // the progress runs all the time: no wink at every step
  step?: number; // the progress shows in steps of this many
  // A clock to show instead of the progress, for goals the player can only time with one.
  clock?: (m: GoalMemo, c: Ctx) => number | null;
  nav?: (m: GoalMemo, e: NavEvent, c: Ctx) => void;
  event?: (m: GoalMemo, e: ShiftEvent, c: Ctx) => void;
  tick?: (m: GoalMemo, dt: number, car: CarSample, c: Ctx) => void;
}

const CRASH = 6; // m/s: from here on a knock costs health (damage.ts)
const RIDE_HAPPY = 4; // stars
const COMFORT_FINE = 85; // of 100, a passenger who has nothing to complain about
const GOOD_TIP = 60; // ₺
const LUNCH = 13;
const SUNRISE = 29.5;
const SHIFT_S = 600;
const EARLY = 60; // s
const LAST_CALL = 150; // s before the end of the shift
const DELIVERY_S = [160, 115, 95]; // s of the shift per delivery asked for, for goals tied to a part of the day
const MOVING = 1; // m/s
const FOOD: ShopTag[] = ['kebab', 'lahmacun', 'bakery', 'icecream'];

type Need = GoalDef['need'];
const of = (a: number, b: number, c: number): Need => (_, level) => [a, b, c][level];
const when = (can: (d: GoalDay) => boolean, need: Need): Need => (d, level) => (can(d) ? need(d, level) : 0);
const lira = (a: number, b: number, c: number, mul: (d: GoalDay) => number = (d) => d.raise): Need =>
  (d, level) => Math.round(([a, b, c][level] * mul(d)) / 5) * 5;
// Deliveries that fit between two hours of today's clock.
const during = (from: number, to: number): Need => (d, level) => {
  const { start, length } = d.hours;
  const share = (Math.min(start + length, to) - Math.max(start, from)) / length;
  return Math.max(0, Math.floor((share * SHIFT_S) / DELIVERY_S[level]));
};

type Delivered = Extract<ShiftEvent, { type: 'delivered' }>['result'];
type Counter = GoalDef['event'];
const delivered = (f: (m: GoalMemo, r: Delivered, c: Ctx) => void): Counter => (m, e, c) => void (e.type === 'delivered' && f(m, e.result, c));
const countIf = (ok: (r: Delivered, c: Ctx) => boolean): Counter => delivered((m, r, c) => void (ok(r, c) && m.n++));
const orderOver = (e: ShiftEvent) => e.type === 'delivered' || e.type === 'cancelled';
const paid = (r: Delivered) => r.fare + r.tip + (r.pair ?? 0);
const arrivedWell = (r: Delivered) => (r.arrived ?? 'fine') === 'fine' && r.condition >= COMFORT_FINE;
const add = (m: GoalMemo, what: string) => {
  if (!m.seen.includes(what)) m.seen.push(what);
  m.n = m.seen.length;
};

// A lie seen through: true. Believed: false. Anything else: null.
function lieEnded(e: NavEvent): boolean | null {
  if (e.type === 'decision' && !e.bend && (e.outcome === 'dodgeLie' || e.outcome === 'followLie')) return e.outcome === 'dodgeLie';
  return e.type === 'lieExposed' && e.kind === 'door' ? e.caught : null;
}

const dayLeft = (s: Readonly<ShiftState>) => (1 - s.clock01) * SHIFT_S;
const canDrift = (d: GoalDay) => (d.vehicle.spec.tune.driftAssist ?? 1) >= 0.8;
const driftMoney = (e: ShiftEvent) => (e.type === 'money' && e.reason === 'drift' ? e.amount : 0);

export const GOALS: GoalDef[] = [
  // ---------- YOLDAŞ ----------
  {
    id: 'caught', group: 'lies', name: t("Can't Fool Me", 'Beni Kandıramazsın'), text: t('Catch {n} lies', '{n} yalan yakala'),
    need: of(4, 8, 12), nav: (m, e) => void (lieEnded(e) && m.n++),
  },
  {
    id: 'nightmare', group: 'lies', name: t("YOLDAŞ's Nightmare", "YOLDAŞ'ın Kâbusu"), text: t('Catch {n} lies in a row', 'Art arda {n} yalan yakala'),
    need: of(2, 3, 5),
    nav(m, e) {
      const end = lieEnded(e);
      if (end !== null) m.n = end ? m.n + 1 : 0;
    },
  },
  {
    id: 'safe', group: 'lies', unit: 'lira', name: t('Crack the Safe', 'Kasayı Boşalt'), text: t("Win {n} back from YOLDAŞ's safe", "YOLDAŞ'ın kasasından {n} geri al"),
    need: lira(50, 120, 150, (d) => (d.mods.safeBackMul > 1 ? 1.4 : 1)),
    event: (m, e) => void (e.type === 'safe' && e.reason === 'caught' && (m.n -= e.delta)),
  },
  {
    id: 'no_sucker', group: 'lies', name: t("Nobody's Sucker", 'Keriz Değilim'), text: t('Deliver {n} [order|orders] without believing a lie', '{n} siparişi hiç yalan yutmadan teslim et'),
    need: of(1, 1, 2),
    nav: (m, e) => void (lieEnded(e) === false && (m.at = 1)),
    event(m, e) {
      if (!orderOver(e)) return;
      if (e.type === 'delivered' && !m.at) m.n++;
      m.at = 0;
    },
  },
  {
    id: 'detector', group: 'lies', name: t('Lie Detector', 'Yalan Makinesi'), text: t('Catch {n} lies in one order', 'Tek siparişte {n} yalan yakala'),
    need: of(3, 4, 5), nav: (m, e) => void (lieEnded(e) && m.n++), event: (m, e) => void (orderOver(e) && (m.n = 0)),
  },
  {
    id: 'once', group: 'lies', name: t('Fool Me Once', 'Bir Kere Yutarım'), text: t('Catch the very next lie after one you believed, {n} times', 'Yuttuğun yalanın hemen ardından geleni yakala, {n} kez'),
    need: of(3, 4, 4),
    nav(m, e) {
      const end = lieEnded(e);
      if (end === null) return;
      if (end && m.at) m.n++;
      m.at = end ? 0 : 1;
    },
  },
  // In steps: a call that is not counted on a closed road would give the wall away.
  {
    id: 'listener', group: 'lies', step: 5, name: t('Good Listener', 'Söz Dinleyen'), text: t('Follow {n} honest directions in a row', "YOLDAŞ'ın {n} doğru tarifine art arda uy"),
    need: of(25, 40, 50),
    nav(m, e) {
      if (e.type !== 'decision' || e.bend || e.node < 0) return;
      if (e.outcome === 'followTruth') m.n++;
      else if (e.outcome === 'ignoreTruth') m.n = 0;
    },
  },
  {
    id: 'furious', group: 'lies', name: t('Push Her Buttons', 'Damarına Bas'), text: t('Make YOLDAŞ furious', "YOLDAŞ'ı küplere bindir"),
    need: when((d) => !d.furious, of(0, 1, 1)), nav: (m, e) => void (e.type === 'mood' && e.level === 3 && (m.n = 1)),
  },
  // ---------- money ----------
  {
    id: 'big_tip', group: 'money', unit: 'lira', name: t('Tip Collector', 'Bahşiş Koleksiyoncusu'), text: t('Get a {n} tip on one order', 'Tek siparişte {n} bahşiş al'),
    need: lira(60, 90, 100, (d) => d.mods.tipCap / 120), event: delivered((m, r) => void (m.n = Math.max(m.n, r.tip))),
  },
  {
    id: 'tip_jar', group: 'money', unit: 'lira', name: t('Tip Jar', 'Bozukluk Kavanozu'), text: t('Collect {n} in tips', 'Toplam {n} bahşiş topla'),
    need: lira(160, 260, 380, () => 1), event: delivered((m, r) => void (m.n += r.tip)),
  },
  {
    id: 'spenders', group: 'money', name: t('Big Spenders', 'Eli Açıklar'), text: t(`Get a tip of ₺${GOOD_TIP} or more on {n} orders`, `{n} siparişte en az ₺${GOOD_TIP} bahşiş al`),
    need: of(2, 2, 4), event: countIf((r) => r.tip >= GOOD_TIP),
  },
  {
    id: 'pockets', group: 'money', unit: 'lira', quiet: true, name: t('Full Pockets', 'Cebi Doldur'), text: t('Make {n} this shift', 'Bu mesaide {n} kazan'),
    need: lira(650, 1000, 1200, (d) => (1 + 2 * d.raise) / 3),
    event(m, e) {
      if (e.type === 'delivered') m.n += paid(e.result);
      else if (e.type === 'cancelled') m.n += e.pay;
      else if (e.type === 'cardFelt' || (e.type === 'money' && e.amount > 0)) m.n += e.amount;
    },
  },
  {
    id: 'big_bite', group: 'money', unit: 'lira', name: t('Big Bite', 'Büyük Lokma'), text: t('Make {n} on one order', 'Tek siparişten {n} kazan'),
    need: lira(235, 285, 305, (d) => (1 + d.raise) / 2), event: delivered((m, r) => void (m.n = Math.max(m.n, paid(r)))),
  },
  // ---------- deliveries ----------
  {
    id: 'no_breaks', group: 'jobs', name: t('No Breaks', 'Durmak Yok'), text: t('Make {n} [delivery|deliveries]', '{n} teslimat yap'),
    need: of(3, 4, 5), event: countIf(() => true),
  },
  {
    id: 'clean', group: 'jobs', name: t('Clean Record', 'Tertemiz Sicil'), text: t('Deliver {n} [order|orders] without a crash', '{n} siparişi hiç çarpmadan teslim et'),
    need: of(1, 2, 3),
    event(m, e) {
      if (e.type === 'pickedUp') m.at = 0;
      else if (e.type === 'delivered' && !m.at && arrivedWell(e.result)) m.n++;
    },
    tick: (m, _, car) => void (car.impact >= CRASH && (m.at = 1)),
  },
  {
    id: 'five', group: 'jobs', name: t('Five Stars', 'Beş Yıldız'), text: t('{n} five-star deliveries in a row', 'Art arda {n} beş yıldızlı teslimat yap'),
    need: of(2, 3, 4),
    event(m, e) {
      if (e.type === 'cancelled') m.n = 0;
      else if (e.type === 'delivered') m.n = e.result.stars >= 5 ? m.n + 1 : 0;
    },
  },
  {
    id: 'on_time', group: 'jobs', name: t('On the Dot', 'Dakik Kurye'), text: t('Deliver {n} orders on time', '{n} siparişi vaktinde teslim et'),
    need: of(3, 4, 5), event: countIf((r) => !r.late),
  },
  {
    id: 'wind', group: 'jobs', name: t('Like the Wind', 'Rüzgâr Gibi'), text: t('Deliver {n} orders at least a minute early', '{n} siparişi en az bir dakika erken teslim et'),
    need: of(2, 4, 5), clock: (_, c) => (c.left > EARLY ? c.left - EARLY : null), event: countIf((_, c) => c.left >= EARLY),
  },
  {
    id: 'last_minute', group: 'jobs', unit: 's', once: true, name: t('Last Minute', 'Son Dakikacı'), text: t('Make a delivery in the last {n} seconds of the shift', 'Mesainin son {n} saniyesinde teslimat yap'),
    need: of(60, 45, 30),
    clock: (_, c) => (dayLeft(c.state) < LAST_CALL && c.state.overtime === null ? dayLeft(c.state) : null),
    event: countIf((_, c) => dayLeft(c.state) <= c.param),
  },
  {
    id: 'assembly', group: 'jobs', unit: 'time', once: true, name: t('Assembly Line', 'Seri Üretim'), text: t('Two deliveries within {n}', '{n} içinde iki teslimat yap'),
    need: when((d) => !d.powers.twoOrders, of(150, 120, 90)),
    clock: (m, c) => (m.at > 0 ? Math.max(0, c.param - m.at) : null),
    event: delivered((m, _, c) => {
      if (m.at > 0 && m.at <= c.param) m.n = 1;
      m.at = 0.001;
    }),
    tick: (m, dt) => void (m.at > 0 && (m.at += dt)),
  },
  // ---------- what is aboard ----------
  {
    id: 'gentle', group: 'cargo', name: t('Gentle Hands', 'Hassas Eller'), text: t('Deliver {n} fragile [load|loads] in one piece', '{n} kırılabilir yükü kusursuz teslim et'),
    need: of(1, 2, 3), event: countIf((r) => r.offer.package === 'fragile' && r.arrived === 'fine'),
  },
  {
    id: 'vip', group: 'cargo', name: t('VIP Driver', 'VIP Şoför'), text: t('Drop off {n} happy passengers', '{n} yolcuyu memnun indir'),
    need: of(2, 3, 4), event: countIf((r) => r.offer.package === 'passenger' && r.stars >= RIDE_HAPPY),
  },
  {
    id: 'lifter', group: 'cargo', name: t('Heavy Lifter', 'Hamal'), text: t('Deliver {n} heavy [load|loads]', '{n} ağır yük teslim et'),
    need: when((d) => d.vehicle.heavyFirst, of(1, 2, 3)), event: countIf((r) => r.offer.package === 'heavy'),
  },
  {
    id: 'hungry', group: 'cargo', name: t('They Are Starving', 'Karnı Aç Bunların'), text: t('Deliver {n} food orders', '{n} yemek siparişi teslim et'),
    need: of(2, 3, 3), event: countIf((r) => r.offer.item.shop !== null && FOOD.includes(r.offer.item.shop)),
  },
  {
    id: 'double', group: 'cargo', name: t('Double Trouble', 'Çifte Bela'), text: t('Complete {n} double [order|orders]', '{n} çifte siparişi tamamla'),
    need: when((d) => d.powers.twoOrders, of(1, 1, 2)), event: countIf((r) => !!r.pair),
  },
  {
    id: 'big_job', group: 'cargo', name: t('Big Fish', 'Büyük Balık'), text: t('Deliver the big job on time', 'Büyük işi vaktinde teslim et'),
    need: when((d) => d.powers.bigJob, of(1, 1, 0)), event: countIf((r) => r.offer.mission?.kind === 'big' && !r.late),
  },
  {
    id: 'mixed', group: 'cargo', name: t('Bit of Everything', 'Her Telden'), text: t('Deliver {n} different kinds of order', '{n} farklı türde sipariş teslim et'),
    need: of(3, 3, 4), event: delivered((m, r) => add(m, r.offer.package satisfies PackageKind)),
  },
  // ---------- the map ----------
  {
    id: 'long_haul', group: 'places', unit: 'km', once: true, name: t('Long Hauler', 'Uzun Yolcu'), text: t('Deliver an order of {n} km or more', "En az {n} km'lik bir sipariş teslim et"),
    need: of(1.7, 2, 2.1), event: delivered((m, r, c) => void (r.offer.routeLength >= c.param * 1000 && (m.n = 1))),
  },
  {
    id: 'both_sides', group: 'places', name: t('Local Kid', 'Mahallenin Çocuğu'), text: t('Deliver in {n} different districts', '{n} farklı semtte teslimat yap'),
    need: when((d) => d.districts >= 2, of(2, 0, 0)),
    event: delivered((m, r) => {
      const where = districtAt(r.offer.dropoff.x, r.offer.dropoff.z);
      if (where) add(m, where);
    }),
  },
  {
    id: 'sights', group: 'places', name: t('Sightseer', 'Mahalle Gezgini'), text: t('Drive past {n} different landmarks', '{n} farklı simge yapının yanından geç'),
    need: when((d) => d.spots >= 14, of(6, 9, 11)),
    tick(m, _, car) {
      for (const l of landmarks()) {
        if (Math.abs(l.x - car.x) < l.r + DISCOVER_REACH && Math.hypot(l.x - car.x, l.z - car.z) < l.r + DISCOVER_REACH) add(m, l.id);
      }
    },
  },
  {
    id: 'road_warrior', group: 'places', unit: 'km', quiet: true, name: t('Road Warrior', 'Direksiyon Eskiten'), text: t('Drive {n} km', '{n} km yol yap'),
    need: (d, level) => Math.round([5, 6.3, 7.5][level] * Math.min(1, (1 + (d.vehicle.spec.tune.maxSpeed ?? 1)) / 2) * 10) / 10,
    tick: (m, dt, car) => void (m.n += (car.speed * dt) / 1000),
  },
  {
    id: 'face_first', group: 'places', name: t('Face First', 'Kafa Göz'), text: t('Crash into {n} closed roads', '{n} kapalı yola tosla'),
    need: when((d) => !d.mods.scenic, of(3, 4, 5)), nav: (m, e) => void (e.type === 'fakeRoadHit' && add(m, String(e.edge))),
  },
  // ---------- driving ----------
  {
    id: 'angel', group: 'drive', unit: 'time', quiet: true, name: t('Traffic Angel', 'Trafik Meleği'), text: t('Drive {n} without a crash', '{n} çarpışmadan sür'),
    need: of(180, 210, 300),
    tick(m, dt, car) {
      if (car.impact >= CRASH) m.n = 0;
      else if (car.speed > MOVING) m.n += dt;
    },
  },
  {
    id: 'sideways', group: 'drive', unit: 'lira', name: t('Sideways', 'Yan Yan Gideriz'), text: t('Make {n} drifting on one order', 'Tek siparişte {n} drift parası kazan'),
    need: when(canDrift, lira(10, 20, 35, (d) => d.mods.driftCashMul)),
    event: (m, e) => void (orderOver(e) ? (m.n = 0) : (m.n += driftMoney(e))),
  },
  {
    id: 'rubber', group: 'drive', unit: 'lira', name: t('Burning Rubber', 'Lastik Yakan'), text: t('Make {n} drifting this shift', 'Drift yaparak {n} kazan'),
    need: when(canDrift, lira(25, 50, 80, (d) => d.mods.driftCashMul)), event: (m, e) => void (m.n += driftMoney(e)),
  },
  {
    id: 'slide', group: 'drive', unit: 's', once: true, name: t('Slide Master', 'Yanlama Ustası'), text: t('Hold a drift for {n} seconds', '{n} saniye kesintisiz drift yap'),
    need: when(canDrift, of(2, 3, 4)), tick: (m, _, car, c) => void (car.drifting && car.driftTime >= c.param && (m.n = 1)),
  },
  {
    id: 'by_a_hair', group: 'drive', name: t('By a Hair', 'Kıl Payı'), text: t('{n} near misses', 'Trafikte {n} kez kıl payı geç'),
    need: when((d) => d.mods.trafficMul >= 1, of(5, 10, 16)), tick: (m, _, car) => void (car.nearMiss && m.n++),
  },
  // ---------- the hour ----------
  {
    id: 'night_owl', group: 'jobs', name: t('Night Owl', 'Gece Kuşu'), text: t('Make {n} [delivery|deliveries] after dark', 'Hava karardıktan sonra {n} teslimat yap'),
    need: during(DUSK_HOUR, SUNRISE), event: countIf((_, { state }) => ((h) => h >= DUSK_HOUR && h < SUNRISE)(hourAt(state.hours, state.clock01))),
  },
  {
    id: 'early_bird', group: 'jobs', name: t('Early Bird', 'Erkenci'), text: t('Make {n} [delivery|deliveries] before 1 pm', 'Saat 13.00 olmadan {n} teslimat yap'),
    need: during(5, LUNCH), event: countIf((_, { state }) => hourAt(state.hours, state.clock01) < LUNCH),
  },
];

export const goalById = (id: string): GoalDef | undefined => GOALS.find((g) => g.id === id);

// ---------- one goal being worked on ----------
export interface GoalRun {
  def: GoalDef;
  param: number;
  target: number;
  memo: GoalMemo;
  clock(): number | null;
  nav(e: NavEvent): void;
  event(e: ShiftEvent): void;
  tick(dt: number, car: CarSample): void;
}

export function runGoal(def: GoalDef, param: number, graph: RoadGraph, state: Readonly<ShiftState>, memo: GoalMemo = { n: 0, at: 0, seen: [] }): GoalRun {
  const ctx = { param, state, graph, left: 0 };
  return {
    def, param, memo, target: def.once ? 1 : param,
    clock: () => (state.order && def.clock ? def.clock(memo, ctx) : null),
    nav: (e) => def.nav?.(memo, e, ctx),
    event: (e) => def.event?.(memo, e, ctx),
    tick(dt, car) {
      const o = state.order;
      if (o) ctx.left = o.offer.expectedTime - o.elapsed;
      def.tick?.(memo, dt, car, ctx);
    },
  };
}

// ---------- which one a shift gets ----------
const REST = 20; // goals before one may come back, as far as there are others
const CHOICE = 5; // ...but never fewer than this to choose from
const NEW_WEIGHT = 2; // one not stamped yet comes this much more often

// given: the ones handed out so far, the latest last. stamped: those done at least once.
export function pickGoal(day: GoalDay, level: number, given: readonly string[], stamped: readonly string[], rand: () => number): GoalDef {
  const open = GOALS.filter((g) => g.need(day, level) > 0);
  const age = (g: GoalDef) => given.length - given.lastIndexOf(g.id); // never given: older than any
  const waited = [...open].sort((a, b) => age(b) - age(a)).filter((g, i) => i < CHOICE || !given.slice(-REST).includes(g.id));
  const last = goalById(given[given.length - 1] ?? '')?.group;
  const other = waited.filter((g) => g.group !== last);
  const from = other.length ? other : waited;
  const weight = (g: GoalDef) => (stamped.includes(g.id) ? 1 : NEW_WEIGHT);
  let r = rand() * from.reduce((s, g) => s + weight(g), 0);
  return from.find((g) => (r -= weight(g)) < 0) ?? from[from.length - 1];
}
