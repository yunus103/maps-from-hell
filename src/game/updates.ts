import { BASE_MODIFIERS } from './types';
import { cardRankIndex, currentRankIndex, isCardUnlocked } from './progression';
import { PERKS } from './perks';
import { activeSynergies, synergiesWith } from './synergies';
import type { ShiftModifiers, SynergyDef, UpdateDef, UpdateId } from './types';

const CHOICES = 3;

const card = (id: UpdateId) => `ui/cards/${id}.png`;

export const UPDATES: UpdateDef[] = [
  {
    id: 'reverse_lr',
    family: 'update', rarity: 'common', tags: ['nav'],
    name: { en: 'Reverse Left-Right v2', tr: 'Ters Sol-Sağ v2' },
    desc: { en: 'Left and right are swapped. ×1.5 tips', tr: 'Sol ve sağ yer değiştirdi. ×1,5 bahşiş' },
    card: card('reverse_lr'),
    line: 'upd_reverse',
    mods: { swapLeftRight: true, tipMul: 1.5 },
  },
  {
    id: 'sponsored',
    family: 'update', rarity: 'common', tags: ['money', 'nav'],
    name: { en: 'Sponsored Route', tr: 'Sponsorlu Rota' },
    desc: { en: 'Deliveries detour past a sponsor. With ads. ×1.3 tips', tr: 'Teslimatlar bir sponsorun önünden dolaşır. Reklamlı. ×1,3 bahşiş' },
    card: card('sponsored'),
    line: 'upd_sponsored',
    mods: { sponsored: true, tipMul: 1.3 },
  },
  {
    id: 'silent',
    family: 'update', rarity: 'common', tags: ['nav'], slot: 'voice',
    name: { en: 'Silent Mode', tr: 'Sessiz Mod' },
    desc: { en: 'Emoji only. The arrow shows up late. ×1.4 tips', tr: 'Sadece emoji. Ok geç belirir. ×1,4 bahşiş' },
    card: card('silent'),
    line: 'upd_silent',
    mods: { silent: true, tipMul: 1.4 },
  },
  {
    id: 'honesty',
    family: 'update', rarity: 'common', tags: ['lie'],
    name: { en: 'Honesty Patch v1.2', tr: 'Dürüstlük Yaması v1.2' },
    desc: { en: 'Next delivery only: never lies. Brutally rude. Half trust multiplier gain', tr: 'Sadece sıradaki teslimat: asla yalan yok. Acımasızca kaba. Yarım güven çarpanı' },
    card: card('honesty'),
    line: 'upd_honesty',
    mods: { honest: true, rude: true, multiplierGainMul: 0.5 },
    oneOrder: true,
  },
  {
    id: 'rhyme',
    family: 'update', rarity: 'common', tags: ['nav'], slot: 'voice',
    name: { en: 'Rhyme Engine v1', tr: 'Kafiye Motoru v1' },
    desc: { en: 'Directions rhyme. And come late. ×1.25 tips', tr: 'Tarifler kafiyeli. Ve geç gelir. ×1,25 bahşiş' },
    card: card('rhyme'),
    line: 'upd_rhyme',
    mods: { rhyme: true, callDistance: 18, tipMul: 1.25 },
  },
  {
    id: 'beta_voice',
    family: 'update', rarity: 'common', tags: ['nav'], slot: 'voice',
    name: { en: 'Beta Voice', tr: 'Beta Ses' },
    desc: { en: 'New voice. Sometimes wrong language. ×1.2 tips', tr: 'Yeni ses. Bazen yanlış dil. ×1,2 bahşiş' },
    card: card('beta_voice'),
    line: 'upd_beta',
    mods: { betaVoice: true, tipMul: 1.2 },
  },
  {
    id: 'ai',
    family: 'update', rarity: 'common', tags: ['lie'],
    name: { en: 'AI Integration v2.0', tr: 'Yapay Zekâ Entegrasyonu v2.0' },
    desc: { en: 'Twice the lies, subtler tells. ×1.5 tips', tr: 'İki kat yalan, daha sinsi ipuçları. ×1,5 bahşiş' },
    card: card('ai'),
    line: 'upd_ai',
    mods: { lieChanceMul: 2, tellChanceMul: 0.6, tipMul: 1.5 },
  },
  {
    id: 'offline',
    family: 'update', rarity: 'common', tags: ['lie', 'local'],
    name: { en: '1987 Map', tr: '1987 Haritası' },
    desc: { en: 'Old street names, no distances, demolished lots count as roads. ×1.3 tips', tr: 'Eski sokak adları, mesafe yok, yıkılan arsalar yol sayılır. ×1,3 bahşiş' },
    card: card('offline'),
    line: 'upd_offline',
    mods: { oldMap: true, hideDistance: true, lieChanceMul: 1.3, tipMul: 1.3 },
  },
  {
    id: 'drift_analytics',
    family: 'update', rarity: 'common', tags: ['drift', 'money'],
    name: { en: 'Drift Analytics v1', tr: 'Drift Analitiği v1' },
    desc: { en: 'Drifts pay ×3. Tips −20%', tr: 'Driftler ×3 kazandırır. Bahşiş −%20' },
    card: card('drift_analytics'),
    line: 'upd_drift',
    mods: { driftCashMul: 3, tipMul: 0.8 },
  },
  {
    id: 'confidence',
    family: 'update', rarity: 'common', tags: ['lie'], slot: 'voice',
    name: { en: 'Confidence Meter v1', tr: 'Güven Ölçer v1' },
    desc: { en: 'Every direction comes with a % certainty. The number lies too. ×1.2 tips', tr: 'Her tarif bir eminlik yüzdesiyle gelir. Sayı da yalan söyler. ×1,2 bahşiş' },
    card: card('confidence'),
    line: 'upd_confidence',
    mods: { confidence: true, tipMul: 1.2 },
  },
  {
    id: 'crowdsourced',
    family: 'update', rarity: 'common', tags: ['lie'], slot: 'voice',
    name: { en: 'Crowdsourced Routes', tr: 'Kitle Kaynaklı Rotalar' },
    desc: { en: 'Some directions are user comments. No tells on those. ×1.3 tips', tr: 'Bazı tarifler kullanıcı yorumu. Onlarda ipucu yok. ×1,3 bahşiş' },
    card: card('crowdsourced'),
    line: 'upd_crowd',
    mods: { crowd: true, tipMul: 1.3 },
  },
  {
    id: 'premium',
    family: 'update', rarity: 'common', tags: ['nav'],
    name: { en: 'Premium Trial', tr: 'Premium Deneme' },
    desc: { en: 'One minute of perfect directions. Then some turns are locked. ×1.2 tips', tr: 'Bir dakika kusursuz tarif. Sonra bazı dönüşler kilitli. ×1,2 bahşiş' },
    card: card('premium'),
    line: 'upd_premium',
    mods: { premium: true, tipMul: 1.2 },
  },
  {
    id: 'teyze_voice',
    family: 'update', rarity: 'common', tags: ['passenger', 'local'], slot: 'voice',
    name: { en: 'Teyze Voice Pack', tr: 'Teyze Ses Paketi' },
    desc: { en: 'Directions by landmarks. Some of them still exist. ×1.25 tips', tr: 'Tarifler yer işaretiyle. Bazıları hâlâ duruyor. ×1,25 bahşiş' },
    card: card('teyze_voice'),
    line: 'upd_teyze',
    mods: { teyzeVoice: true, tipMul: 1.25 },
  },
  {
    id: 'merge',
    family: 'update', rarity: 'common', tags: ['lie'], slot: 'voice',
    name: { en: 'Merge Update', tr: 'Birleşme Güncellemesi' },
    desc: { en: 'Two navigators take turns. One never lies, one often does. ×1.4 tips', tr: 'İki navigasyon sırayla konuşur. Biri hiç yalan söylemez, biri sık söyler. ×1,4 bahşiş' },
    card: card('merge'),
    line: 'upd_merge',
    mods: { merge: true, tipMul: 1.4 },
  },
  // Wave-2 YOLDAŞ updates (Dec 15 2026)
  {
    id: 'speedrun',
    family: 'update', rarity: 'common', tags: ['package', 'money'],
    name: { en: 'Speedrun Patch', tr: 'Speedrun Yaması' },
    desc: { en: '−20% time. ×1.4 tips', tr: 'Süre −%20. ×1,4 bahşiş' },
    card: card('speedrun'),
    line: 'upd_speedrun',
    mods: { timeBudgetMul: 0.8, tipMul: 1.4 },
  },
  {
    id: 'leak',
    family: 'update', rarity: 'rare', tags: ['money'], leak: true,
    name: { en: 'Leaked Build', tr: 'Sızıntı Sürüm' },
    desc: { en: 'A random update. Sometimes one you have not unlocked yet. +₺20', tr: 'Rastgele bir güncelleme. Bazen henüz açılmamış bir kart. +₺20' },
    card: '',
    line: 'upd_leak',
    mods: {},
  },
  {
    id: 'ad',
    family: 'update', rarity: 'common', tags: ['nav', 'money'],
    name: { en: 'Fullscreen Ad', tr: 'Tam Ekran Reklam' },
    desc: { en: 'The destination arrow is hidden. +₺12 ad money per delivery. ×1.2 tips', tr: 'Hedef oku gizlenir. Teslimat başı +₺12 reklam. ×1,2 bahşiş' },
    card: '',
    line: 'upd_ad',
    mods: { hidePointer: true, adPerDelivery: 12, tipMul: 1.2 },
  },
  {
    id: 'traffic',
    family: 'update', rarity: 'common', tags: ['drift'],
    name: { en: 'Live Traffic Beta', tr: 'Canlı Trafik Beta' },
    desc: { en: 'Traffic ×1.6. ×1.3 tips', tr: 'Trafik ×1,6. ×1,3 bahşiş' },
    card: '',
    line: 'upd_traffic',
    mods: { trafficMul: 1.6, tipMul: 1.3 },
  },
  {
    id: 'mood',
    family: 'update', rarity: 'rare', tags: ['lie'],
    name: { en: 'Emotion Engine v3', tr: 'Duygu Motoru v3' },
    desc: { en: 'YOLDAŞ gets angry twice as fast, spite lies ×2. ×1.5 tips', tr: 'YOLDAŞ 2 kat hızlı sinirlenir, inadına yalanlar 2 kat. ×1,5 bahşiş' },
    card: '',
    line: 'upd_mood',
    mods: { moodGainMul: 2, spiteMul: 2, tipMul: 1.5 },
  },
  {
    id: 'door',
    family: 'update', rarity: 'common', tags: ['lie'],
    name: { en: 'Door Number Beta', tr: 'Kapı Numarası Beta' },
    desc: { en: 'Wrong-door lies ×2. ×1.3 tips', tr: 'Yanlış kapı yalanları 2 kat. ×1,3 bahşiş' },
    card: '',
    line: 'upd_door',
    mods: { doorLieMul: 2, tipMul: 1.3 },
  },
  {
    id: 'passenger_rating',
    family: 'update', rarity: 'common', tags: ['passenger', 'money'],
    name: { en: 'Passenger Rating 2.0', tr: 'Yolcu Puanı 2.0' },
    desc: { en: 'Passenger reactions ×1.5 (both ways), more passengers. ×1.2 tips', tr: 'Yolcu tepkileri ×1,5 (iki yöne de), yolcu siparişi sık. ×1,2 bahşiş' },
    card: '',
    line: 'upd_passenger',
    mods: { passengerMul: 1.5, tipMul: 1.2 },
  },
  ...PERKS,
];

export const cardById = (id: UpdateId): UpdateDef => UPDATES.find((u) => u.id === id)!;

// How each modifier stacks. tipMul: bonuses add (1 + sum of bonuses) instead of multiplying, since stacked ×1.x
// bonuses on top of the compliance multiplier would explode payouts. Unlisted numbers multiply, booleans OR.
type NumKey = { [K in keyof ShiftModifiers]: ShiftModifiers[K] extends number ? K : never }[keyof ShiftModifiers];
const ADD = new Set<NumKey>(['revealFakes', 'lieBounty', 'doorBounty', 'adPerDelivery', 'lieForgive', 'passengerHonesty']);
const MAX = new Set<NumKey>(['multMax']);

function merge(m: ShiftModifiers, d: Partial<ShiftModifiers>) {
  for (const k of Object.keys(d) as (keyof ShiftModifiers)[]) {
    const v = d[k];
    if (v === undefined) continue;
    if (typeof v === 'boolean') {
      (m as unknown as Record<string, boolean>)[k] ||= v;
      continue;
    }
    const n = k as NumKey;
    if (n === 'tipMul') m.tipMul += v - 1;
    else if (n === 'callDistance') m.callDistance = Math.min(m.callDistance, v);
    else if (ADD.has(n)) m[n] += v;
    else if (MAX.has(n)) m[n] = Math.max(m[n], v);
    else m[n] *= v;
  }
}

export function combineUpdates(list: UpdateDef[]): ShiftModifiers {
  const m: ShiftModifiers = { ...BASE_MODIFIERS };
  for (const u of list) merge(m, u.mods);
  for (const s of activeSynergies(list.map((u) => u.id))) merge(m, s.mods);
  return m;
}

// Dürüstlük Yaması makes no sense next to cards that add lies or pay for them.
const HONESTY_BLOCKERS: UpdateId[] = ['ai', 'offline', 'merge', 'mood', 'door', 'p_hunter', 'p_bounty'];
// Pairs that never sit together (Sesinden Tanırım needs a voice to listen to).
const EXCLUDE: [UpdateId, UpdateId][] = [['p_ear', 'silent']];
const RARITY_WEIGHT = { common: 3, rare: 1, legendary: 2 };
const SYNERGY_WEIGHT = 2;
const LEAK_CASH = 20;
const LEAK_PREVIEW_CHANCE = 0.4; // a leaked build comes from the next rank's locked cards this often
export { LEAK_CASH };

// Can `u` be offered (or leaked) next to the held cards? Ignores rank: callers filter unlock state.
function fits(held: UpdateDef[], u: UpdateDef): boolean {
  const ids = held.map((h) => h.id);
  if (ids.includes(u.id)) return false;
  if (u.upgradeOf && !ids.includes(u.upgradeOf)) return false;
  if (held.some((h) => h.upgradeOf === u.id)) return false; // the upgrade is held
  if (u.id === 'honesty' && ids.some((id) => HONESTY_BLOCKERS.includes(id))) return false;
  if (HONESTY_BLOCKERS.includes(u.id) && ids.includes('honesty')) return false;
  return !EXCLUDE.some(([a, b]) => (u.id === a && ids.includes(b)) || (u.id === b && ids.includes(a)));
}

// The held card the new one pushes out: its base (upgrade) or the voice module it replaces.
export function replacedBy(held: UpdateDef[], u: UpdateDef): UpdateDef | null {
  if (u.upgradeOf) return held.find((h) => h.id === u.upgradeOf) ?? null;
  if (u.slot) return held.find((h) => h.slot === u.slot) ?? null;
  return null;
}

function weightOf(held: UpdateDef[], u: UpdateDef): number {
  const w = RARITY_WEIGHT[u.rarity];
  return synergiesWith(held.map((h) => h.id), u.id).length > 0 ? w * SYNERGY_WEIGHT : w;
}

function draw(pool: UpdateDef[], held: UpdateDef[], rand: () => number): UpdateDef | null {
  if (pool.length === 0) return null;
  const ws = pool.map((u) => weightOf(held, u));
  let r = rand() * ws.reduce((a, b) => a + b, 0);
  for (let i = 0; i < pool.length; i++) if ((r -= ws[i]) < 0) return pool.splice(i, 1)[0];
  return pool.pop()!;
}

// Three cards: one courier perk, one YOLDAŞ update, one of either (when the pool allows).
export function updateChoices(active: UpdateDef[], rand: () => number): UpdateDef[] {
  const pool = UPDATES.filter((u) => isCardUnlocked(u.id) && fits(active, u));
  const perks = pool.filter((u) => u.family === 'perk');
  const updates = pool.filter((u) => u.family === 'update');
  const out: UpdateDef[] = [];
  for (const list of [perks, updates]) {
    const u = draw(list, active, rand);
    if (u) out.push(u);
  }
  const rest = [...perks, ...updates];
  while (out.length < CHOICES) {
    const u = draw(rest, active, rand);
    if (!u) break;
    out.push(u);
  }
  // Shuffle so the perk is not always the first card.
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

export interface Install { list: UpdateDef[]; installed: UpdateDef; replaced: UpdateDef | null; leaked: boolean; completed: SynergyDef[] }

// Adds a picked card to the held list: resolves a leak into a real update, drops what it replaces and reports the
// synergies it completed.
export function installCard(held: UpdateDef[], picked: UpdateDef, rand: () => number): Install {
  let card = picked;
  const leaked = !!picked.leak;
  if (leaked) {
    const ok = UPDATES.filter((u) => u.family === 'update' && !u.leak && fits(held, u));
    const next = currentRankIndex() + 1;
    const preview = ok.filter((u) => cardRankIndex(u.id) === next);
    const unlocked = ok.filter((u) => isCardUnlocked(u.id));
    const from = preview.length > 0 && (rand() < LEAK_PREVIEW_CHANCE || unlocked.length === 0) ? preview : unlocked;
    card = from.length > 0 ? from[Math.floor(rand() * from.length)] : picked;
  }
  const replaced = card.leak ? null : replacedBy(held, card);
  const before = new Set(activeSynergies(held.map((h) => h.id)).map((s) => s.id));
  const list = card.leak ? held : [...held.filter((h) => h !== replaced), card];
  const completed = activeSynergies(list.map((h) => h.id)).filter((s) => !before.has(s.id));
  return { list, installed: card, replaced, leaked, completed };
}
