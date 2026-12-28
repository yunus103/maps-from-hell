// Feedback for the active order's load: sounds, small shakes, the comic pops over its drawing, and the few lines it is
// worth (YOLDAŞ, the parrot, the match on TV, the worried customer on the phone).
import { playSfx } from '../sfx';
import { readJSON, writeJSON } from '../storage';
import { PHONE_ITEM_LINES, PHONE_LINES } from './customers';
import { getLang, tx } from './lang';
import { pickFrom } from './lineBag';
import { PARROT_LINES, PRINTER_NOTES, TV_LINES, type LoadLineId } from './loadLines';
import { arrival } from './loads';
import { itemEmoji } from './orders';
import type {
  ActiveOrder, CarSample, HudFx, ItemDef, L10n, LoadBeat, LoadSoul, LoadState, Mood, NavEvent, PackageFx, ShiftEvent, ShiftState,
  Speaker, Voice, YoldasMood,
} from './types';

const LINE_MAX = 3; // spoken lines about the load per job, whoever says them
// s a line may wait for a gap between her calls: what just happened, and what stays true for the whole ride.
const REACT_TTL = 10;
const RIDE_TTL = 40;
const TOLD_KEY = 'mfh.loadTold'; // kinds of load whose rule was explained once
const TOLD_MS = 2600;
const HUNGRY_AT = [12, 24]; // s after the pickup
const SLIDE_WARN = 0.6; // lean of the cake that gets a warning
const PARROT_ECHO = 1.6; // s after her call
const PARROT_WRONG = [14, 26]; // s until it shouts the wrong way
const TV_GAP = 9; // s between two comments
const TV_TURN = 7; // m/s² sideways
const TV_FAST = 24; // m/s
const TV_STOP = 4; // s standing
const NOTE_MAX = 2; // printed secrets per job
const NOTE_MS = 4500;
const URGENT_HALF = 0.5; // × expected time
const URGENT_LATE = 1;
const TICK_EVERY = 1;
const CUSTOMER_PITCH = [0.9, 1.3];
const HUNGRY = new Set(['doner', 'adana', 'lahmacun', 'pide', 'iskender']);
const OWN_SHOW = new Set<LoadSoul>(['cone', 'tv', 'parrot']); // their few lines are spoken for, no customer on the phone
const BOUQUETS = new Set(['bouquet', 'vj_sb_cicek', 'vj_da_buket']);

type Line = { text: L10n; mood: Mood; emoji: string };

const YOLDAS_FRAGILE: Line[] = [
  { text: { en: 'Package integrity dropping. I am telling the customer.', tr: 'Paket bütünlüğü düşüyor. Müşteriye söyleyeceğim.' }, mood: 'passive_aggressive', emoji: '📦📉' },
  { text: { en: 'Was that a pothole or your driving? Do not answer.', tr: 'Çukur muydu, senin sürüşün mü? Cevap verme.' }, mood: 'sarcastic', emoji: '🕳️🤔' },
  { text: { en: 'I can hear it breaking. I do not even have ears.', tr: 'Kırıldığını duyuyorum. Kulağım bile yok.' }, mood: 'annoyed', emoji: '👂💔' },
  { text: { en: 'Fragile means fragile. It is written on the box. In two languages.', tr: 'Kırılacak demek kırılacak demek. Kutunun üstünde yazıyor. İki dilde.' }, mood: 'passive_aggressive', emoji: '⚠️📦' },
  { text: { en: "We said fragile, and it's breaking.", tr: 'Kırılacak dedik, kırılıyor.' }, mood: 'passive_aggressive', emoji: '📦💔' },
  { text: { en: "There's a noise coming from the package. Not a good noise.", tr: 'Paketin içinden ses geliyor. İyi bir ses değil.' }, mood: 'annoyed', emoji: '📦👂' },
  { text: { en: "Easy, there's glass inside.", tr: 'Yavaş, içinde cam var.' }, mood: 'panic', emoji: '🥂⚠️' },
];
const YOLDAS_DRIFT: Line[] = [
  { text: { en: 'Drifting. With a fragile package. Bold.', tr: 'Kırılacak paketle drift. Cesur.' }, mood: 'sarcastic', emoji: '💨📦' },
  { text: { en: "There's a fragile package, no drifting!", tr: 'Kırılacak paket var, drift atma!' }, mood: 'annoyed', emoji: '💨📦' },
  { text: { en: 'Stop sliding, the package is flying!', tr: 'Kaydırma, paket uçuyor!' }, mood: 'panic', emoji: '💨📦' },
];
const YOLDAS_HEAVY: Line[] = [
  { text: { en: 'Heavy load. Brake earlier. I will not remind you.', tr: 'Ağır yük. Erken fren yap. Bir daha hatırlatmayacağım.' }, mood: 'passive_aggressive', emoji: '🏋️🛑' },
  { text: { en: 'Heavy load, brake early.', tr: 'Yük ağır, frene erken bas.' }, mood: 'helpful', emoji: '🏋️🛑' },
  { text: { en: 'The car is loaded, slow down in the bends.', tr: 'Araba yüklü, virajda yavaş.' }, mood: 'helpful', emoji: '🏋️↪️' },
];

const T = {
  pick_urgent: { en: 'On the clock: {item}', tr: 'Süre işliyor: {item}' },
  pick_urgent_sub: { en: 'Every second late costs tip', tr: 'Geciken her saniye bahşişten gider' },
  hurry: { en: 'Hurry up!', tr: 'Acele et!' },
  half_sub: { en: 'Half the time is gone', tr: 'Sürenin yarısı gitti' },
  late: { en: 'Late! The tip is melting away', tr: 'Geç kaldın! Bahşiş eriyor' },
  late_sub: { en: 'Tick… tick… tick…', tr: 'Tik… tak… tik…' },
  customer: { en: 'Customer', tr: 'Müşteri' },
  spin: { en: 'Spin cycle!', tr: 'Sıkma programı!' },
  spin_sub: { en: 'The machine shakes the car for a bit', tr: 'Makine arabayı biraz sallar' },
  printed: { en: 'The printer is printing', tr: 'Yazıcı bir şey bastı' },
} satisfies Record<string, L10n>;

const l = (en: string, tr: string): L10n => ({ en, tr });
// What to mind, said once per kind of load.
const RULE_TEXT: Record<LoadSoul, L10n> = {
  eggs: l("Don't hit anything", 'Bir yere çarpma'),
  glasses: l("Don't hit anything", 'Bir yere çarpma'),
  vase: l("Don't hit anything", 'Bir yere çarpma'),
  phone: l("Don't hit anything", 'Bir yere çarpma'),
  tv: l("Don't hit anything", 'Bir yere çarpma'),
  box: l("Don't hit anything", 'Bir yere çarpma'),
  parrot: l("Don't hit anything. Don't listen to it either.", 'Çarpma. Dediğine de kanma.'),
  fish: l('Smooth bends keep the water in', 'Yumuşak dön, suyu dökülmesin'),
  cat: l('Drive gently and it purrs', 'Yumuşak sürersen mırlar'),
  cake: l('Slides in sharp turns, settles when you go straight', 'Sert virajda kayar, düz gidince oturur'),
  tiers: l('Slides in sharp turns, settles when you go straight', 'Sert virajda kayar, düz gidince oturur'),
  cone: l("It's melting, don't dawdle", 'Eriyor, oyalanma'),
  crate: l('Stops late, swings in turns', 'Geç durur, virajda savrulur'),
  machine: l('Stops late, swings in turns', 'Geç durur, virajda savrulur'),
  printer: l('Stops late, swings in turns', 'Geç durur, virajda savrulur'),
  melon: l('Rolls around in turns', 'Virajda yuvarlanır'),
};

const POPS = {
  egg: l('Crack!', 'Çıt!'), glass: l('Clink!', 'Şangır!'), crash: l('Crash!', 'Çat!'), splash: l('Splash!', 'Şlap!'),
  hiss: l('Hisss!', 'Tıss!'), purr: l('Purr…', 'Mırr…'), flop: l('Plop!', 'Şlap!'), drip: l('Drip', 'Şıp'),
  thud: l('Thud!', 'Güm!'), thump: l('Thump!', 'Küt!'), spin: l('Vrrrr!', 'Vınnn!'), squawk: l('Squawk!', 'Gaak!'),
  goal: l('Gooal!', 'Gool!'), left: l('Left!', 'Sola!'), right: l('Right!', 'Sağa!'), print: l('Bzzt!', 'Cızt!'),
} satisfies Record<string, L10n>;

const URGENT_HALF_TEXT: Record<string, L10n> = {
  medicine: { en: 'Patient waiting!', tr: 'Hasta bekliyor!' },
  formula: { en: 'The baby is hungry!', tr: 'Bebek acıktı!' },
  documents: { en: 'The notary closes soon!', tr: 'Noter kapanmak üzere!' },
  iskender: { en: 'The İskender is getting cold!', tr: 'İskender soğuyor!' },
  kunefe: { en: 'The künefe cheese is setting!', tr: 'Künefenin peyniri donuyor!' },
};

const pickOne = <T>(list: T[]): T => list[Math.floor(Math.random() * list.length)];
const between = ([a, b]: number[]) => a + Math.random() * (b - a);

// "the birthday cake" mid-sentence in English; Turkish templates put the name where a capital is right.
function itemName(item: ItemDef): string {
  const n = tx(item.name);
  return getLang() === 'en' ? n.charAt(0).toLowerCase() + n.slice(1) : n;
}

const PARROT: Speaker = { kind: 'passenger', label: l('Parrot', 'Papağan'), pitch: 1.8, rate: 1.25, voiceRank: 2, voiceKey: 'parrot' };
const COMMENTATOR: Speaker = { kind: 'passenger', label: l('Match on TV', 'TV · Spiker'), pitch: 0.95, rate: 1.3, voiceRank: 1, voiceKey: 'spiker' };

export function createPackageFx(voice: Voice): PackageFx {
  const out: HudFx[] = []; // reused: update()'s result is valid until the next call
  let orderId = -1;
  let pitch = 1;
  let mood: YoldasMood = 0;
  let said = 0; // of LINE_MAX, this job
  let used = new Set<string>(); // lines of this job that are not said twice
  let waiting = new Map<string, number>(); // lines handed to the voice: until when (`aboard`) they may still start
  let later: HudFx[] = []; // what a line brings along when it starts
  let urgentLevel = 0;
  let tickT = 0;
  let aboard = 0; // s since the pickup
  let hungryAt = 0;
  let notes = 0;
  let thumps = 0;
  let heard: 'left' | 'right' | null = null; // her last call, for the parrot
  let echoT = 0;
  let wrongT = 0;
  let tvT = 0;
  let stillT = 0;
  let tvCalls = 0;

  function track(order: ActiveOrder) {
    if (order.offer.id === orderId) return;
    orderId = order.offer.id;
    pitch = between(CUSTOMER_PITCH);
    said = urgentLevel = notes = thumps = tvCalls = 0;
    tickT = aboard = echoT = tvT = stillT = 0;
    used = new Set();
    waiting = new Map();
    later = [];
    heard = null;
    hungryAt = between(HUNGRY_AT);
    wrongT = between(PARROT_WRONG);
  }

  // Hands a line to the voice if the job has one left. It counts once it starts: many wait in vain for a gap.
  type Say = { ttl: number; valid: () => boolean; onPlay: () => void };
  function talk(key: string, ttl: number, say: (o: Say) => void, onPlay?: () => void) {
    if (said >= LINE_MAX || used.has(key) || (waiting.get(key) ?? -1) > aboard) return;
    waiting.set(key, aboard + ttl);
    const id = orderId;
    say({
      ttl,
      valid: () => orderId === id && (used.has(key) || said < LINE_MAX),
      onPlay() {
        used.add(key);
        said++;
        onPlay?.();
      },
    });
  }
  const yoldas = (id: LoadLineId, ttl = REACT_TTL) => talk(id, ttl, (o) => voice.say(id, o));
  const yoldasAny = (key: string, list: Line[], ttl = REACT_TTL) =>
    talk(key, ttl, (o) => {
      const line = pickFrom(key, list);
      voice.sayText(line.text, { ...o, mood: line.mood, emoji: line.emoji });
    });
  const other = (key: string, speaker: Speaker, text: () => L10n, ttl = REACT_TTL, onPlay?: () => void) =>
    talk(key, ttl, (o) => voice.sayText(text(), { ...o, speaker }), onPlay);

  function customer(offer: ActiveOrder['offer']): Speaker {
    const name = offer.customer ?? T.customer;
    return { kind: 'customer', label: l(`📞 ${name.en}`, `📞 ${name.tr}`), pitch, rate: 1.1, voiceRank: 1 };
  }

  function toast(fx: HudFx[], text: L10n, item: ItemDef, tone: 'good' | 'bad' | 'info', sub?: L10n, ms?: number) {
    fx.push({ type: 'toast', text, params: { item: itemName(item) }, sub, icon: itemEmoji(item), tone, ms });
  }

  function pickedUp(order: ActiveOrder, fx: HudFx[]) {
    const { item } = order.offer;
    if (order.load) {
      const told = readJSON<Partial<Record<LoadSoul, 1>>>(TOLD_KEY, {});
      if (!told[order.load.soul]) {
        writeJSON(TOLD_KEY, { ...told, [order.load.soul]: 1 });
        toast(fx, item.name, item, 'info', RULE_TEXT[order.load.soul], TOLD_MS);
      }
    } else if (order.offer.package === 'urgent') {
      toast(fx, T.pick_urgent, item, 'info', T.pick_urgent_sub);
    }
    if (BOUQUETS.has(item.id)) yoldas('load_bouquet', RIDE_TTL);
    else if (order.load?.soul === 'fish') yoldas('load_fish', RIDE_TTL);
    else if (order.load?.soul === 'crate') yoldasAny('pkg_heavy', YOLDAS_HEAVY);
  }

  function happened(beat: LoadBeat, order: ActiveOrder, load: LoadState, fx: HudFx[]) {
    const pop = (text: L10n) => fx.push({ type: 'loadPop', text });
    const jolt = (strength: number) => fx.push({ type: 'pkgWobble', strength });
    const loud = 0.45 + 0.5 * beat.power;
    if (beat.what === 'hit') fx.push({ type: 'shake', strength: 0.2 + 0.5 * beat.power });
    if (beat.lost > 0) jolt(0.4 + 0.6 * beat.power);
    switch (load.soul) {
      case 'eggs':
        playSfx('crack', loud);
        pop(beat.lost > 0 ? l(`−${beat.lost}`, `−${beat.lost}`) : POPS.egg);
        yoldas('load_eggs');
        break;
      case 'glasses':
      case 'vase':
        // The set sounds duller with every piece it loses.
        playSfx('clink', loud, 0.55 + 0.45 * (load.left / load.total));
        pop(POPS.glass);
        yoldas('load_glass');
        break;
      case 'phone':
      case 'tv':
      case 'box':
        if (beat.what === 'on') {
          playSfx('cheer', 0.3);
          pop(POPS.goal);
          yoldas('load_tv', RIDE_TTL);
          break;
        }
        playSfx(load.soul === 'box' ? 'thud_box' : 'crack', loud);
        pop(POPS.crash);
        if (load.soul === 'tv') comment('hit');
        else yoldasAny('pkg_fragile', YOLDAS_FRAGILE);
        break;
      case 'parrot':
        playSfx('squawk', loud);
        pop(POPS.squawk);
        break;
      case 'fish':
        playSfx('splash', loud);
        pop(POPS.splash);
        yoldas('load_fish_spill');
        break;
      case 'cat':
        if (beat.what === 'purr') {
          playSfx('purr', 0.8);
          pop(POPS.purr);
          yoldas('load_purr');
        } else {
          playSfx('growl', beat.what === 'growl' ? 0.7 : 1);
          pop(POPS.hiss);
          yoldas('load_growl');
        }
        break;
      case 'cake':
      case 'tiers':
        playSfx('squish', 0.7);
        pop(POPS.flop);
        yoldas(load.soul === 'cake' ? 'load_cake_drop' : 'load_tier');
        break;
      case 'cone':
        playSfx('pop', 0.35);
        pop(POPS.drip);
        if (load.left <= load.total / 2) yoldas('load_cone', RIDE_TTL);
        break;
      case 'melon':
        playSfx('thud_box', beat.what === 'thump' ? 0.35 + 0.45 * beat.power : loud);
        pop(POPS.thump);
        if (++thumps >= 2) yoldas('load_melon');
        break;
      case 'machine':
        if (beat.what === 'on') {
          playSfx('spin', 0.8);
          pop(POPS.spin);
          if (!used.has('spin')) toast(fx, T.spin, order.offer.item, 'info', T.spin_sub, TOLD_MS);
          used.add('spin');
          yoldas('load_spin');
          break;
        }
        if (beat.what === 'off') break;
        playSfx('thud_box', loud);
        pop(POPS.thud);
        break;
      case 'printer':
        if (beat.what === 'hit' && notes < NOTE_MAX) {
          notes++;
          playSfx('print', 0.7);
          pop(POPS.print);
          fx.push({ type: 'toast', text: T.printed, sub: pickFrom('printer_note', PRINTER_NOTES), icon: '🖨️', tone: 'info', ms: NOTE_MS });
          yoldas('load_printer', NOTE_MS / 1000);
          break;
        }
        playSfx('thud_box', loud);
        pop(POPS.thud);
        break;
      case 'crate':
        playSfx('thud_box', loud);
        pop(POPS.thud);
        break;
    }
    // The map shows the customer how it goes: one worried call, when it starts to look bad.
    if (beat.lost > 0 && !OWN_SHOW.has(load.soul) && arrival(load) === 'mess') {
      other('phone', customer(order.offer), () => PHONE_ITEM_LINES[order.offer.item.id] ?? pickOne(PHONE_LINES));
    }
  }

  function comment(on: keyof typeof TV_LINES) {
    if (tvT > 0) return;
    tvT = TV_GAP;
    other(`tv_${tvCalls++}`, COMMENTATOR, () => pickFrom(`tv_${on}`, TV_LINES[on]));
  }

  // The match only needs the driving: what the car does is what the player on the pitch does.
  function tv(load: LoadState, car: CarSample, dt: number) {
    tvT = Math.max(0, tvT - dt);
    stillT = car.speed < 0.5 ? stillT + dt : 0;
    if (!load.on) return;
    if (Math.abs(load.turn) > TV_TURN) comment('turn');
    else if (car.speed > TV_FAST) comment('fast');
    else if (stillT > TV_STOP) comment('stop');
  }

  // It repeats one of her calls, and later shouts the other way where there is no junction at all.
  function parrot(dt: number) {
    if (!heard) return;
    if (echoT > 0 && (echoT -= dt) <= 0) squawk(heard, 'parrot_echo');
    wrongT -= dt;
    if (wrongT > 0) return;
    wrongT = between(PARROT_WRONG);
    const wrong = heard === 'left' ? 'right' : 'left';
    if (said < LINE_MAX) squawk(wrong, 'parrot_wrong', () => yoldas('load_parrot'));
    else later.push(cry(wrong));
  }
  function cry(side: 'left' | 'right'): HudFx {
    playSfx('squawk', 0.5);
    return { type: 'loadPop', text: POPS[side] };
  }
  const squawk = (side: 'left' | 'right', key: string, then?: () => void) =>
    other(key, PARROT, () => PARROT_LINES[side][mood >= 2 ? 'angry' : 'calm'], REACT_TTL, () => {
      later.push(cry(side));
      then?.();
    });

  function urgent(order: ActiveOrder, dt: number) {
    const r = order.elapsed / order.offer.expectedTime;
    const item = order.offer.item;
    if (urgentLevel < 1 && r >= URGENT_HALF) {
      urgentLevel = 1;
      out.push({ type: 'urgentTick', level: 1 });
      if (!order.load) toast(out, URGENT_HALF_TEXT[item.id] ?? T.hurry, item, 'bad', T.half_sub);
      playSfx('tick');
    }
    if (urgentLevel < 2 && r >= URGENT_LATE) {
      urgentLevel = 2;
      tickT = 0;
      toast(out, T.late, item, 'bad', T.late_sub);
    }
    if (urgentLevel < 2) return;
    tickT -= dt;
    if (tickT <= 0) {
      tickT = TICK_EVERY;
      out.push({ type: 'urgentTick', level: 2 });
      playSfx('tick');
    }
  }

  function update(dt: number, car: CarSample, state: ShiftState): HudFx[] {
    out.length = 0;
    if (state.phase !== 'driving' && state.phase !== 'ftue') return out;
    const order = state.order;
    if (!order) {
      orderId = -1;
      return out;
    }
    track(order);
    if (order.offer.package === 'urgent') urgent(order, dt);
    if (order.phase !== 'toDropoff') return out;
    aboard += dt;
    if (aboard >= hungryAt && HUNGRY.has(order.offer.item.id)) yoldas('load_hungry', RIDE_TTL);
    const { load } = order;
    if (load?.soul === 'tv') tv(load, car, dt);
    else if (load?.soul === 'parrot') parrot(dt);
    else if ((load?.soul === 'cake' || load?.soul === 'tiers') && Math.abs(load.lean) > SLIDE_WARN) {
      if (car.drifting) yoldasAny('load_cake', YOLDAS_DRIFT);
      else yoldas('load_cake');
    }
    out.push(...later.splice(0));
    return out;
  }

  function onShiftEvent(e: ShiftEvent, state: ShiftState): HudFx[] {
    const fx: HudFx[] = [];
    switch (e.type) {
      case 'pickedUp':
        if (!state.order) break;
        track(state.order);
        pickedUp(state.order, fx);
        break;
      case 'load':
        if (state.order?.load) happened(e.beat, state.order, state.order.load, fx);
        break;
      case 'delivered':
        if (e.result.stars >= 5) playSfx('cheer');
        else if (e.result.stars <= 1) playSfx('boo', 0.7);
        // The receipt's coin count-up covers the cash sound.
        // The customer's line comes with the door moment (fx/doorFigure.ts); passengers say goodbye themselves.
        orderId = -1;
        break;
      case 'cancelled':
        orderId = -1;
        break;
    }
    return fx;
  }

  function onNavEvent(e: NavEvent) {
    if (e.type === 'mood') mood = e.level;
    if (e.type !== 'told' || (e.command.said !== 'left' && e.command.said !== 'right')) return;
    if (!heard && aboard > 0) echoT = PARROT_ECHO;
    heard = e.command.said;
  }

  return { update, onShiftEvent, onNavEvent };
}
