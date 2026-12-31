// What rides along and what the road does to it (GDD §2.0.9). Every load is a number of pieces (eggs, letters on a cake,
// scoops...): some are lost on the way, `keep` of them always arrive, and each lost one takes a few ₺ off the tip
// (tip.ts caps a job's total). Plain TS: orders.ts steps it, packageFx.ts sounds it, ui/loadArt.ts draws it.
import type { ActiveOrder, CarSample, ItemDef, L10n, LoadArrival, LoadBeat, LoadSoul, LoadState } from './types';

interface Rule {
  total: number;
  keep: number;
  lira: number; // ₺ off the tip per lost piece
  hit?: number; // most pieces one hit can take
  lean?: 'slide' | 'swing' | 'roll'; // how it moves in turns
  fine?: number; // lost pieces that still count as "all fine"
  why: L10n; // beside the tip when it cost something, {n} = pieces
}

const one = { total: 5, keep: 1, lira: 5, hit: 1 };
const heavy = { total: 6, keep: 1, lira: 4, hit: 1 };
const RULES: Record<LoadSoul, Rule> = {
  eggs: { total: 30, keep: 15, lira: 2, hit: 5, why: { en: '{n} eggs broke', tr: '{n} yumurta kırıldı' } },
  glasses: { total: 6, keep: 2, lira: 5, hit: 1, why: { en: 'A glass broke', tr: 'Bardak kırıldı' } },
  vase: { ...one, why: { en: 'The vase cracked', tr: 'Vazo çatladı' } },
  phone: { ...one, why: { en: 'The screen cracked', tr: 'Ekran çatladı' } },
  tv: { ...one, why: { en: 'The screen cracked', tr: 'Ekran çatladı' } },
  box: { ...one, why: { en: 'The box got crushed', tr: 'Kutu ezildi' } },
  parrot: { ...one, why: { en: 'It lost a feather', tr: 'Tüy döktü' } },
  fish: { ...one, lean: 'swing', why: { en: 'The water spilled', tr: 'Suyu döküldü' } },
  cat: { ...one, hit: undefined, why: { en: 'The cat scratched', tr: 'Kedi tırmaladı' } },
  cake: { total: 6, keep: 1, lira: 4, lean: 'slide', why: { en: 'The writing fell off', tr: 'Yazısı döküldü' } },
  tiers: { total: 4, keep: 1, lira: 7, lean: 'slide', why: { en: 'The top tier fell', tr: 'Üst katı düştü' } },
  cone: { total: 6, keep: 1, lira: 3, fine: 2, why: { en: 'The ice cream is melting', tr: 'Dondurma eriyor' } },
  crate: { ...heavy, lean: 'swing', why: { en: 'The load shifted', tr: 'Yük savruldu' } },
  machine: { ...heavy, lean: 'swing', why: { en: 'The machine got knocked', tr: 'Makine çarptı' } },
  printer: { ...heavy, lean: 'swing', why: { en: 'The printer got knocked', tr: 'Yazıcı çarptı' } },
  melon: { ...heavy, lean: 'roll', why: { en: 'The watermelon got bruised', tr: 'Karpuz zedelendi' } },
};
// Loads a drift alone can damage, without touching anything.
export const hatesSliding = (soul: LoadSoul): boolean => !!RULES[soul].lean || soul === 'cat';
const HEAVY = new Set<LoadSoul>(['crate', 'machine', 'printer', 'melon']);

const HIT_MIN = 3; // m/s: a hit that breaks something
const HIT_MIN_HEAVY = 5;
const HIT_GAP = 1.2; // s: one crash is one hit, however many frames and bounces it takes
const HIT_STEP = 3; // m/s on top per extra piece (eggs)
const TURN_SMOOTH = 0.18; // s
const TURN_MAX = 25; // m/s², a reset or a cutscene turns the car on the spot
// Slide (cakes): pushed out by a turn sharper than SLIDE_FROM, creeps back when driven straight.
const SLIDE_FROM = 6.5; // m/s² sideways
const SLIDE_RATE = 0.2; // per s for each m/s² above it
const SLIDE_BACK = 0.35; // per s
const SLIDE_HIT = 10; // m/s: a hit this hard throws it all the way out
const SLIDE_AFTER = 0.4; // where it sits after a piece fell
const DROP_GAP = 3; // s
const SWING_GAP = 7; // s: a long bend is one swing
// Swing (heavy loads, the fish's water): a damped pendulum that hangs at turn / SWING_FULL.
const SWING_FULL = 14.5; // m/s²
const SWING_W = 3.4; // rad/s
const SWING_DAMP = 0.35; // of critical
// Roll (watermelon): free between the two walls of the boot.
const ROLL_ACC = 0.36; // per s² for each m/s² sideways
const ROLL_DRAG = 0.5; // per s
const ROLL_BOUNCE = 0.35;
const THUMP_FROM = 0.5; // per s: slower contacts are silent
const THUMP_HARD = 3.9; // and these bruise it
// The cat's temper: up with hits and sharp turns, down when driven gently. A full one scratches.
const TEMPER_START = 0.4;
const TEMPER_HIT = 0.45;
const TEMPER_TURN_FROM = 6; // m/s²
const TEMPER_TURN = 0.055; // per s for each m/s² above it
const TEMPER_CALM = 0.045; // per s
const TEMPER_AFTER = 0.5;
const CONE_HIT = 0.16; // melted share a hit adds
const CONE_TIME = 1.5; // × the time left at the pickup: on time it is still mostly there
const CONE_MIN_TIME = 60; // s
// The washing machine's own idea.
const SPIN_FIRST = [14, 24]; // s after the pickup
const SPIN_AGAIN = [45, 70]; // s after the last one ended
const SPIN_TIME = 7;
const TV_ON = 7; // s after the pickup

const CAKE_NAMES = ['Zeynep', 'Mert', 'Defne', 'Yiğit', 'Elif', 'Kaan'];
type Lines = [string, string]; // the two lines of icing
const lines = (en: Lines[], tr: Lines[]): { en: Lines; tr: Lines }[] => en.map((l, i) => ({ en: l, tr: tr[i] }));
const same = (l: Lines[]) => lines(l, l);
// What a cake says with 0, 1, 2... pieces lost. The door lines (customers.ts) read out the same steps.
const birthday = (name: string) => {
  const half = name.slice(0, Math.ceil(name.length / 2));
  return lines(
    [['Happy birthday', name], ['Happy birthday', half], ['Happy birthday', ''], ['Happy birth', ''], ['Happy', ''], ['Hap', '']],
    [['İyi ki doğdun', name], ['İyi ki doğdun', half], ['İyi ki doğdun', ''], ['İyi ki doğ', ''], ['İyi ki', ''], ['İyi', '']],
  );
};
const WRITINGS: Record<string, { en: Lines; tr: Lines }[]> = { // by item, or by the regular who ordered it
  sinan: lines(
    [['Marry', 'me'], ['Marry', 'm'], ['Marry', ''], ['Marr', ''], ['Mar', ''], ['Ma', '']],
    [['Evlen', 'benimle'], ['Evlen', 'beni'], ['Evlen', 'ben'], ['Evlen', ''], ['Evle', ''], ['Ev', '']],
  ),
  vj_tp_nisan: same([['Elif &', 'Can'], ['Elif &', 'Ca'], ['Elif &', ''], ['Elif', ''], ['Eli', ''], ['El', '']]),
  vj_tp_kina: same([['Kınalı', 'gelin'], ['Kınalı', 'gel'], ['Kınalı', ''], ['Kına', ''], ['Kın', ''], ['Kı', '']]),
  vj_tp_sunnet: same([['Maşallah', 'Mert'], ['Maşallah', 'Me'], ['Maşallah', ''], ['Maşal', ''], ['Maşa', ''], ['Ma', '']]),
};

export const soulOf = (item: ItemDef): LoadSoul | undefined =>
  item.soul ?? (item.package === 'fragile' ? 'box' : item.package === 'heavy' ? 'crate' : undefined);

const between = ([a, b]: number[], rand: () => number) => a + rand() * (b - a);

export function newLoad(item: ItemDef, orderId: number, rand: () => number = Math.random, writer: string = item.id): LoadState | undefined {
  const soul = soulOf(item);
  if (!soul) return undefined;
  const { total } = RULES[soul];
  return {
    soul, total, left: total, lean: 0, leanV: 0, level: soul === 'cat' ? TEMPER_START : 0, on: false,
    time: 0, wait: 0, next: soul === 'machine' ? between(SPIN_FIRST, rand) : TV_ON, turn: 0, heading: null, meltFrom: null,
    ...(soul === 'cake' ? { writing: WRITINGS[writer] ?? birthday(CAKE_NAMES[Math.abs(orderId) % CAKE_NAMES.length]) } : {}),
  };
}

export const lossLira = (l: LoadState, lost: number): number => lost * RULES[l.soul].lira;
export function lossWhy(l: LoadState, lost: number): L10n {
  const { why } = RULES[l.soul];
  return { en: why.en.replace('{n}', String(lost)), tr: why.tr.replace('{n}', String(lost)) };
}

// How it arrives: at most half of what can be lost is "a bit battered".
export function arrival(l: LoadState): LoadArrival {
  const { total, keep, fine = 0 } = RULES[l.soul];
  const lost = total - l.left;
  return lost <= fine ? 'fine' : (lost - fine) / (total - keep - fine) <= 0.5 ? 'battered' : 'mess';
}

// Sideways pull of the turn, m/s², + = pulled to the car's right (a left turn).
function pull(l: LoadState, car: CarSample, dt: number): number {
  const from = l.heading ?? car.heading;
  l.heading = car.heading;
  const d = Math.atan2(Math.sin(car.heading - from), Math.cos(car.heading - from));
  const now = Math.max(-TURN_MAX, Math.min(TURN_MAX, (d / dt) * car.speed));
  l.turn += (now - l.turn) * Math.min(1, dt / TURN_SMOOTH);
  return l.turn;
}

// One frame aboard. care: × damage (cards, vehicle; 0 = none at all);
// Returns what happened, if anything did: at most one thing per frame.
export function stepLoad(order: ActiveOrder, load: LoadState, car: CarSample, dt: number, care: number, rand: () => number = Math.random): LoadBeat | null {
  if (dt <= 0) return null;
  const rule = RULES[load.soul];
  load.time += dt;
  load.wait -= dt;
  const turn = pull(load, car, dt);
  const hard = car.impact >= (HEAVY.has(load.soul) ? HIT_MIN_HEAVY : HIT_MIN) && load.wait <= 0;

  const lose = (n: number, what: LoadBeat['what'], gap: number): LoadBeat => {
    const lost = care > 0 ? Math.min(n, load.left - rule.keep) : 0;
    load.left -= lost;
    load.wait = gap;
    return { what, lost, power: Math.min(1, car.impact / 12) };
  };

  if (rule.lean) {
    const beat = move(load, rule.lean, turn * care, dt);
    if (hard && rule.lean === 'slide') load.lean = Math.max(-1, Math.min(1, load.lean + (load.lean < 0 ? -1 : 1) * (car.impact / SLIDE_HIT) * care));
    if (Math.abs(load.lean) >= 1 && rule.lean !== 'roll' && load.wait <= 0) {
      load.lean = Math.sign(load.lean) * (rule.lean === 'slide' ? SLIDE_AFTER : 0.95);
      return lose(1, 'drop', rule.lean === 'slide' ? DROP_GAP : SWING_GAP);
    }
    if (beat === 'hard' && load.wait <= 0) return lose(1, 'drop', SWING_GAP);
    if (beat) return { what: 'thump', lost: 0, power: Math.min(1, Math.abs(load.leanV) / THUMP_HARD) };
  }
  if (hard && load.soul === 'cat') load.level += TEMPER_HIT * care;
  if (hard && load.soul === 'cone') load.level += CONE_HIT * care;
  if (hard && rule.hit) {
    // A piece at a time is saved by care as a chance, a box of eggs as a share.
    const n = rule.hit > 1 ? Math.max(1, Math.round(Math.min(rule.hit, 2 + Math.floor((car.impact - HIT_MIN) / HIT_STEP)) * care)) : rand() < care ? 1 : 0;
    return lose(n, 'hit', HIT_GAP);
  }
  if (hard) load.wait = HIT_GAP;

  if (load.soul === 'cat') return temper(load, car, Math.abs(turn) * care, dt, () => lose(1, 'drop', DROP_GAP));
  if (load.soul === 'cone') {
    const { expectedTime } = order.offer;
    load.meltFrom ??= order.elapsed;
    // From the due time on, being late is what costs (tip.ts), so it stops melting.
    if (order.elapsed < expectedTime) load.level += (dt * care) / Math.max(CONE_MIN_TIME, (expectedTime - load.meltFrom) * CONE_TIME);
    load.level = Math.min(1, load.level);
    if (load.total - load.left < Math.floor(load.level * (rule.total - rule.keep) + 1e-6)) return lose(1, 'drop', 0);
  }
  if (load.soul === 'machine') {
    load.next -= dt;
    if (load.next <= 0) {
      load.on = !load.on;
      load.next = load.on ? SPIN_TIME : between(SPIN_AGAIN, rand);
      return { what: load.on ? 'on' : 'off', lost: 0, power: 1 };
    }
  }
  if (load.soul === 'tv' && !load.on && (load.next -= dt) <= 0) {
    load.on = true;
    return { what: 'on', lost: 0, power: 1 };
  }
  return null;
}

function move(l: LoadState, how: 'slide' | 'swing' | 'roll', turn: number, dt: number): 'soft' | 'hard' | null {
  const h = Math.min(dt, 1 / 20);
  if (how === 'slide') {
    const over = Math.abs(turn) - SLIDE_FROM;
    if (over > 0) l.lean += Math.sign(turn) * over * SLIDE_RATE * h;
    else l.lean -= Math.sign(l.lean) * Math.min(Math.abs(l.lean), SLIDE_BACK * h);
    l.lean = Math.max(-1, Math.min(1, l.lean));
    return null;
  }
  if (how === 'swing') {
    l.leanV += (SWING_W * SWING_W * (turn / SWING_FULL - l.lean) - 2 * SWING_DAMP * SWING_W * l.leanV) * h;
    l.lean += l.leanV * h;
    if (Math.abs(l.lean) > 1.1) {
      l.lean = Math.sign(l.lean) * 1.1;
      l.leanV = 0;
    }
    return null;
  }
  l.leanV += (turn * ROLL_ACC - ROLL_DRAG * l.leanV) * h;
  l.lean += l.leanV * h;
  if (Math.abs(l.lean) < 1) return null;
  l.lean = Math.sign(l.lean);
  const v = Math.abs(l.leanV);
  const outward = l.leanV * l.lean > 0;
  if (outward && v >= THUMP_FROM) {
    l.leanV *= -ROLL_BOUNCE;
    return v >= THUMP_HARD ? 'hard' : 'soft';
  }
  if (outward) l.leanV = 0;
  return null;
}

function temper(l: LoadState, car: CarSample, turn: number, dt: number, scratch: () => LoadBeat): LoadBeat | null {
  const before = l.level;
  if (turn > TEMPER_TURN_FROM) l.level += (turn - TEMPER_TURN_FROM) * TEMPER_TURN * dt;
  else if (car.speed > 2) l.level = Math.max(0, l.level - TEMPER_CALM * dt);
  if (l.level >= 1 && l.wait <= 0) {
    l.level = TEMPER_AFTER;
    return scratch();
  }
  l.level = Math.min(1, l.level);
  if (before < 0.7 && l.level >= 0.7) return { what: 'growl', lost: 0, power: 0.7 };
  if (before > 0.12 && l.level <= 0.12) return { what: 'purr', lost: 0, power: 0.7 };
  return null;
}
