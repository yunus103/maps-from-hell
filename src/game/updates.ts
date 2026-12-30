import { BASE_MODIFIERS } from './types';
import { PERKS } from './perks';
import { weekRule, type WeekView } from './week';
import type { ShiftModifiers, UpdateDef, UpdateGroup, UpdateId } from './types';

const t = (en: string, tr: string) => ({ en, tr });

// YOLDAŞ's updates (GDD §2.0.5): every shift opens with one, nobody chooses it and none of them pays.
const YOLDAS_UPDATES: UpdateDef[] = [
  {
    id: 'reverse_lr', family: 'update', group: 'directions', line: 'upd_reverse',
    name: t('Reverse Left-Right v2', 'Ters Sol-Sağ v2'),
    desc: t('She says left when she means right. The arrow too.', 'Sağ derken solu kastediyor. Ok da öyle.'),
    mods: { swapLeftRight: true },
  },
  {
    id: 'sponsored', family: 'update', group: 'road', line: 'upd_sponsored',
    name: t('Sponsored Route', 'Sponsorlu Rota'),
    desc: t("Today's roads all lead past one shop.", 'Bugün bütün yollar aynı dükkânın önünden geçiyor.'),
    mods: { sponsored: true },
  },
  {
    id: 'silent', family: 'update', group: 'speech', line: 'upd_silent',
    name: t('Silent Mode', 'Sessiz Mod'),
    desc: t('Not a word, only emoji. The arrow shows up late.', 'Tek kelime yok, sadece emoji. Ok da geç çıkıyor.'),
    mods: { silent: true },
  },
  {
    id: 'rhyme', family: 'update', group: 'speech', line: 'upd_rhyme',
    name: t('Rhyme Engine v1', 'Kafiye Motoru v1'),
    desc: t('She rhymes, so every direction comes late.', 'Kafiye arıyor, o yüzden tarif geç geliyor.'),
    mods: { rhyme: true, callDistance: 18 },
  },
  {
    id: 'beta_voice', family: 'update', group: 'speech', line: 'upd_beta',
    name: t('Beta Voice', 'Beta Ses'),
    desc: t('Half of what she says comes in the wrong language.', 'Dediklerinin yarısı yanlış dilde.'),
    mods: { betaVoice: true },
  },
  {
    id: 'ai', family: 'update', group: 'lies', line: 'upd_ai',
    name: t('AI Integration v2.0', 'Yapay Zekâ Entegrasyonu v2.0'),
    desc: t('Twice the lies, and harder to spot.', 'İki kat yalan, anlaması da daha zor.'),
    mods: { lieChanceMul: 2, tellChanceMul: 0.6 },
  },
  {
    id: 'offline', family: 'update', group: 'directions', line: 'upd_offline',
    name: t('1987 Map', '1987 Haritası'),
    desc: t('Old street names, no distances.', 'Sokakların eski adı var, mesafe yok.'),
    mods: { oldMap: true, hideDistance: true, lieChanceMul: 1.3 },
  },
  {
    id: 'confidence', family: 'update', group: 'directions', line: 'upd_confidence',
    name: t('Confidence Meter v1', 'Güven Ölçer v1'),
    desc: t('She tells you how sure she is. In percent. Made up.', 'Ne kadar emin olduğunu yüzdeyle söylüyor. Kafadan.'),
    mods: { confidence: true },
  },
  {
    id: 'crowdsourced', family: 'update', group: 'speech', line: 'upd_crowd',
    name: t('Crowdsourced Routes', 'Kitle Kaynaklı Rotalar'),
    desc: t('Half the directions are user comments.', 'Tariflerin yarısı kullanıcı yorumu.'),
    mods: { crowd: true },
  },
  {
    id: 'premium', family: 'update', group: 'directions', line: 'upd_premium',
    name: t('Premium Trial', 'Premium Deneme'),
    desc: t('One perfect minute. After that some turns are locked.', 'Bir dakika kusursuz. Sonra bazı dönüşler kilitli.'),
    mods: { premium: true },
  },
  {
    id: 'teyze_voice', family: 'update', group: 'speech', line: 'upd_teyze',
    name: t('Teyze Voice Pack', 'Teyze Ses Paketi'),
    desc: t('Directions by landmark. Some of them still stand.', 'Tarif yer işaretiyle. Bazıları hâlâ duruyor.'),
    mods: { teyzeVoice: true },
  },
  {
    id: 'merge', family: 'update', group: 'lies', line: 'upd_merge',
    name: t('Merge Update', 'Birleşme Güncellemesi'),
    desc: t('Two voices take turns. One never lies, the other loves to.', 'İki ses sırayla konuşuyor. Biri dürüst, öbürü hiç değil.'),
    mods: { merge: true },
  },
  {
    id: 'ad', family: 'update', group: 'road', line: 'upd_ad',
    name: t('Fullscreen Ad', 'Tam Ekran Reklam'),
    desc: t('Ads cover her arrow every now and then. Skip them.', 'Arada okun üstüne reklam çıkıyor. Geçebilirsin.'),
    mods: { ad: true },
  },
  {
    id: 'traffic', family: 'update', group: 'road', line: 'upd_traffic',
    name: t('Live Traffic Beta', 'Canlı Trafik Beta'),
    desc: t('The streets are jammed, and nobody is moving.', 'Yollar kilit, kimse kıpırdamıyor.'),
    mods: { trafficMul: 1.6, jam: true },
  },
  {
    id: 'confessor', family: 'update', group: 'lies', line: 'upd_confessor',
    name: t('Conscience Beta', 'Vicdan Beta'),
    desc: t('She still lies, then feels bad and tells you.', 'Yine yalan söylüyor, sonra dayanamayıp itiraf ediyor.'),
    mods: { confessor: true },
  },
  {
    id: 'scenic', family: 'update', group: 'lies', line: 'upd_scenic',
    name: t('Scenic Route', 'Manzaralı Rota'),
    desc: t('Every lie is the long way round. Lovely view, though.', 'Her yalanı uzun yol. Ama manzara güzel.'),
    mods: { scenic: true },
  },
  {
    id: 'convoy', family: 'update', group: 'road', line: 'upd_convoy',
    name: t('Wedding Season', 'Düğün Sezonu'),
    desc: t('Slow, honking wedding convoys are out on the streets.', 'Sokaklarda ağır ağır giden, korna çalan düğün konvoyları var.'),
    mods: { convoy: true },
  },
  {
    id: 'battery', family: 'update', group: 'road', line: 'upd_battery',
    name: t('Battery 5%', 'Şarj %5'),
    desc: t('Her phone keeps blacking out, and the target arrow with it.', 'Telefonu gidip geliyor, hedef oku da onunla.'),
    mods: { battery: true },
  },
  {
    id: 'night', family: 'update', group: 'road', line: 'upd_night',
    name: t('Night Shift', 'Gece Mesaisi'),
    desc: t('You start at nine. In the evening.', 'Mesai dokuzda başlıyor. Akşam dokuzda.'),
    mods: { night: true, trafficMul: 0.6 },
  },
];

export const UPDATES: UpdateDef[] = [...YOLDAS_UPDATES, ...PERKS];

// Ids from a save: anything this version does not know is skipped.
export const cardsById = (ids: readonly UpdateId[]): UpdateDef[] => ids.flatMap((id) => UPDATES.find((u) => u.id === id) ?? []);
export const cardById = (id: UpdateId): UpdateDef => UPDATES.find((u) => u.id === id)!;

// How modifiers combine: numbers multiply unless listed here, booleans OR, callDistance takes the min.
type NumKey = { [K in keyof ShiftModifiers]: ShiftModifiers[K] extends number ? K : never }[keyof ShiftModifiers];
const ADD = new Set<NumKey>(['revealFakes', 'wallPay', 'nearMissPay', 'lieForgive']);
const MAX = new Set<NumKey>(['tipCap']);

export function combineUpdates(list: UpdateDef[]): ShiftModifiers {
  const m: ShiftModifiers = { ...BASE_MODIFIERS };
  for (const { mods } of list) {
    for (const k of Object.keys(mods) as (keyof ShiftModifiers)[]) {
      const v = mods[k];
      if (typeof v === 'boolean') (m as unknown as Record<string, boolean>)[k] ||= v;
      else if (typeof v === 'number') {
        const n = k as NumKey;
        if (n === 'callDistance') m[n] = Math.min(m[n], v);
        else if (ADD.has(n)) m[n] += v;
        else if (MAX.has(n)) m[n] = Math.max(m[n], v);
        else m[n] *= v;
      }
    }
  }
  return m;
}

// ---------- which update comes next ----------
const UPDATE_CAP = 3; // in force at once; the oldest makes room
// Pairs of different groups that never sit together: with her voice off nothing of the other one is left to notice.
const SILENCED: UpdateId[] = [
  'confidence', // the percentage is only spoken
  'merge', // two voices, both mute
  'confessor', // so is the confession
  'scenic', // and the praise
  'offline', // no voice, a late arrow and no distance: nothing to drive by
];
// The very first update of a career: loud, funny, and the directions stay readable.
const FIRST: UpdateId[] = ['confessor', 'teyze_voice'];
const PLAN_STEPS = 3000; // search steps before the plan gives up on the updates left
const OLDEST = 1 / 3; // once all had their turn: one of this share that waited longest

const groupOf = (id: UpdateId): UpdateGroup | undefined => cardById(id).group;
export const canStack = (a: UpdateId, b: UpdateId): boolean =>
  a !== b && groupOf(a) !== groupOf(b) && !(a === 'silent' && SILENCED.includes(b)) && !(b === 'silent' && SILENCED.includes(a));

function shuffled<T>(list: readonly T[], rand: () => number): T[] {
  const out = [...list];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

// Can every update in `left` still get a shift of its own, starting with shift `shift` of week `week`, after `held`?
// Without looking ahead the last weeks run into two updates of one group.
function fitsAll(left: UpdateId[], held: UpdateId[], week: number, shift: number, steps: { n: number }): boolean {
  if (left.length === 0) return true;
  if (steps.n-- <= 0) return false;
  const beside = stillHeld(held, shift);
  const last = shift === weekRule(week).shifts;
  const size = (id: UpdateId) => left.filter((x) => groupOf(x) === groupOf(id)).length;
  return left
    .filter((id) => beside.every((h) => canStack(h, id)))
    .sort((a, b) => size(b) - size(a))
    .some((id) => fitsAll(left.filter((x) => x !== id), [...beside, id], last ? week + 1 : week, last ? 1 : shift + 1, steps));
}

// What is still installed when shift `shift` of the week adds its own.
export const stillHeld = (held: readonly UpdateId[], shift: number): UpdateId[] => (shift === 1 ? [] : held.slice(1 - UPDATE_CAP));

// The update that today's one pushed out. seen: every one had so far, the latest last; a week brings one a shift.
export function pushedOut(week: Pick<WeekView, 'shift'>, held: readonly unknown[], seen: readonly UpdateId[]): UpdateDef | null {
  const id = week.shift > UPDATE_CAP && held.length === UPDATE_CAP ? seen[seen.length - 1 - UPDATE_CAP] : undefined;
  return UPDATES.find((u) => u.id === id) ?? null;
}

export interface NextUpdate { id: UpdateId; held: UpdateId[]; seen: UpdateId[] }

// The update of a career shift. held: this week's, oldest first. seen: every one had so far, the latest last. None comes
// back before the others had their turn, unless only updates that cannot stack with the held ones are left.
export function nextUpdate(week: Pick<WeekView, 'week' | 'shift'>, held: readonly UpdateId[], seen: readonly UpdateId[], rand: () => number): NextUpdate {
  const beside = stillHeld(held, week.shift);
  const free = (ids: readonly UpdateId[]) => ids.filter((id) => beside.every((h) => canStack(h, id)));
  const fresh = YOLDAS_UPDATES.map((u) => u.id).filter((id) => !seen.includes(id));
  const last = week.shift === weekRule(week.week).shifts;
  const after = last ? ([week.week + 1, 1] as const) : ([week.week, week.shift + 1] as const);
  const open = shuffled(free(seen.length === 0 ? FIRST : fresh), rand);
  const waited = free(seen);
  const id = open.find((x) => fitsAll(fresh.filter((y) => y !== x), [...beside, x], ...after, { n: PLAN_STEPS }))
    ?? open[0]
    ?? shuffled(waited.slice(0, Math.ceil(waited.length * OLDEST)), rand)[0];
  return { id, held: [...beside, id], seen: [...seen.filter((x) => x !== id), id] };
}

export const randomUpdate = (rand: () => number): UpdateDef => YOLDAS_UPDATES[Math.floor(rand() * YOLDAS_UPDATES.length)];

// ---------- the courier's cards ----------
const CHOICES = 3;
const STRONGER_WEIGHT = 3; // the stronger form of a held card turns up more often

// The held card a new one pushes out: the base of its stronger form.
export const replacedBy = (held: UpdateDef[], card: UpdateDef): UpdateDef | null => held.find((h) => h.id === card.upgradeOf) ?? null;

export const installCard = (held: UpdateDef[], card: UpdateDef): UpdateDef[] => [...held.filter((h) => h.id !== card.upgradeOf), card];

// Three cards to pick from. usable: may this one come at all (rank). surely: at least one of these must be among them.
export function cardChoices(held: UpdateDef[], usable: (id: UpdateId) => boolean, rand: () => number, surely: (id: UpdateId) => boolean = () => false): UpdateDef[] {
  const has = (id?: UpdateId) => held.some((h) => h.id === id);
  const pool = PERKS.filter((c) => usable(c.id) && !has(c.id) && (!c.upgradeOf || has(c.upgradeOf)) && !held.some((h) => h.upgradeOf === c.id));
  const take = (from: UpdateDef[]): UpdateDef => {
    const weight = (c: UpdateDef) => (c.upgradeOf ? STRONGER_WEIGHT : 1);
    let r = rand() * from.reduce((a, c) => a + weight(c), 0);
    const card = from.find((c) => (r -= weight(c)) < 0) ?? from[from.length - 1];
    pool.splice(pool.indexOf(card), 1);
    return card;
  };
  const out: UpdateDef[] = [];
  const promised = pool.filter((c) => surely(c.id));
  if (promised.length) out.push(take(promised));
  while (out.length < CHOICES && pool.length) out.push(take(pool));
  return shuffled(out, rand);
}
