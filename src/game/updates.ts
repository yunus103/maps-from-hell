import { BASE_MODIFIERS } from './types';
import { isCardUnlocked } from './progression';
import type { ShiftModifiers, UpdateDef, UpdateId } from './types';

const CHOICES = 3;

const card = (id: UpdateId) => `ui/cards/${id}.png`;

export const UPDATES: UpdateDef[] = [
  {
    id: 'reverse_lr',
    name: { en: 'Reverse Left-Right v2', tr: 'Ters Sol-Sağ v2' },
    desc: { en: 'Left and right are swapped. ×1.5 tips', tr: 'Sol ve sağ yer değiştirdi. ×1,5 bahşiş' },
    card: card('reverse_lr'),
    line: 'upd_reverse',
    mods: { swapLeftRight: true, tipMul: 1.5 },
  },
  {
    id: 'sponsored',
    name: { en: 'Sponsored Route', tr: 'Sponsorlu Rota' },
    desc: { en: 'Deliveries detour past a sponsor. With ads. ×1.3 tips', tr: 'Teslimatlar bir sponsorun önünden dolaşır. Reklamlı. ×1,3 bahşiş' },
    card: card('sponsored'),
    line: 'upd_sponsored',
    mods: { sponsored: true, tipMul: 1.3 },
  },
  {
    id: 'silent',
    name: { en: 'Silent Mode', tr: 'Sessiz Mod' },
    desc: { en: 'Emoji only. The arrow shows up late. ×1.4 tips', tr: 'Sadece emoji. Ok geç belirir. ×1,4 bahşiş' },
    card: card('silent'),
    line: 'upd_silent',
    mods: { silent: true, tipMul: 1.4 },
  },
  {
    id: 'honesty',
    name: { en: 'Honesty Patch v1.2', tr: 'Dürüstlük Yaması v1.2' },
    desc: { en: 'Next delivery only: never lies. Brutally rude. Half multiplier gain', tr: 'Sadece sıradaki teslimat: asla yalan yok. Acımasızca kaba. Yarım çarpan' },
    card: card('honesty'),
    line: 'upd_honesty',
    mods: { honest: true, rude: true, multiplierGainMul: 0.5 },
    oneOrder: true,
  },
  {
    id: 'rhyme',
    name: { en: 'Rhyme Engine v1', tr: 'Kafiye Motoru v1' },
    desc: { en: 'Directions rhyme. And come late. ×1.25 tips', tr: 'Tarifler kafiyeli. Ve geç gelir. ×1,25 bahşiş' },
    card: card('rhyme'),
    line: 'upd_rhyme',
    mods: { rhyme: true, callDistance: 18, tipMul: 1.25 },
  },
  {
    id: 'beta_voice',
    name: { en: 'Beta Voice', tr: 'Beta Ses' },
    desc: { en: 'New voice. Sometimes wrong language. ×1.2 tips', tr: 'Yeni ses. Bazen yanlış dil. ×1,2 bahşiş' },
    card: card('beta_voice'),
    line: 'upd_beta',
    mods: { betaVoice: true, tipMul: 1.2 },
  },
  {
    id: 'ai',
    name: { en: 'AI Integration v2.0', tr: 'Yapay Zekâ Entegrasyonu v2.0' },
    desc: { en: 'Twice the lies, subtler tells. ×1.5 tips', tr: 'İki kat yalan, daha sinsi ipuçları. ×1,5 bahşiş' },
    card: card('ai'),
    line: 'upd_ai',
    mods: { lieChanceMul: 2, tellChanceMul: 0.6, tipMul: 1.5 },
  },
  {
    id: 'offline',
    name: { en: '1987 Map', tr: '1987 Haritası' },
    desc: { en: 'Old street names, no distances, demolished lots count as roads. ×1.3 tips', tr: 'Eski sokak adları, mesafe yok, yıkılan arsalar yol sayılır. ×1,3 bahşiş' },
    card: card('offline'),
    line: 'upd_offline',
    mods: { oldMap: true, hideDistance: true, lieChanceMul: 1.3, tipMul: 1.3 },
  },
  {
    id: 'drift_analytics',
    name: { en: 'Drift Analytics v1', tr: 'Drift Analitiği v1' },
    desc: { en: 'Drifts pay ×3. Tips −20%', tr: 'Driftler ×3 kazandırır. Bahşiş −%20' },
    card: card('drift_analytics'),
    line: 'upd_drift',
    mods: { driftCashMul: 3, tipMul: 0.8 },
  },
  {
    id: 'confidence',
    name: { en: 'Confidence Meter v1', tr: 'Güven Ölçer v1' },
    desc: { en: 'Every direction comes with a % certainty. The number lies too. ×1.2 tips', tr: 'Her tarif bir eminlik yüzdesiyle gelir. Sayı da yalan söyler. ×1,2 bahşiş' },
    card: card('confidence'),
    line: 'upd_confidence',
    mods: { confidence: true, tipMul: 1.2 },
  },
  {
    id: 'crowdsourced',
    name: { en: 'Crowdsourced Routes', tr: 'Kitle Kaynaklı Rotalar' },
    desc: { en: 'Some directions are user comments. No tells on those. ×1.3 tips', tr: 'Bazı tarifler kullanıcı yorumu. Onlarda ipucu yok. ×1,3 bahşiş' },
    card: card('crowdsourced'),
    line: 'upd_crowd',
    mods: { crowd: true, tipMul: 1.3 },
  },
  {
    id: 'premium',
    name: { en: 'Premium Trial', tr: 'Premium Deneme' },
    desc: { en: 'One minute of perfect directions. Then some turns are locked. ×1.2 tips', tr: 'Bir dakika kusursuz tarif. Sonra bazı dönüşler kilitli. ×1,2 bahşiş' },
    card: card('premium'),
    line: 'upd_premium',
    mods: { premium: true, tipMul: 1.2 },
  },
  {
    id: 'teyze_voice',
    name: { en: 'Teyze Voice Pack', tr: 'Teyze Ses Paketi' },
    desc: { en: 'Directions by landmarks. Some of them still exist. ×1.25 tips', tr: 'Tarifler yer işaretiyle. Bazıları hâlâ duruyor. ×1,25 bahşiş' },
    card: card('teyze_voice'),
    line: 'upd_teyze',
    mods: { teyzeVoice: true, tipMul: 1.25 },
  },
  {
    id: 'merge',
    name: { en: 'Merge Update', tr: 'Birleşme Güncellemesi' },
    desc: { en: 'Two navigators take turns. One never lies, one often does. ×1.4 tips', tr: 'İki navigasyon sırayla konuşur. Biri hiç yalan söylemez, biri sık söyler. ×1,4 bahşiş' },
    card: card('merge'),
    line: 'upd_merge',
    mods: { merge: true, tipMul: 1.4 },
  },
];

// Tip bonuses add up (1 + sum of bonuses) instead of multiplying: stacked ×1.x bonuses on top of the
// compliance multiplier would otherwise explode payouts.
export function combineUpdates(list: UpdateDef[]): ShiftModifiers {
  const m: ShiftModifiers = { ...BASE_MODIFIERS };
  for (const u of list) {
    const d = u.mods;
    if (d.tipMul !== undefined) m.tipMul += d.tipMul - 1;
    if (d.lieChanceMul !== undefined) m.lieChanceMul *= d.lieChanceMul;
    if (d.tellChanceMul !== undefined) m.tellChanceMul *= d.tellChanceMul;
    if (d.multiplierGainMul !== undefined) m.multiplierGainMul *= d.multiplierGainMul;
    if (d.timeBudgetMul !== undefined) m.timeBudgetMul *= d.timeBudgetMul;
    if (d.driftCashMul !== undefined) m.driftCashMul *= d.driftCashMul;
    if (d.passengerMul !== undefined) m.passengerMul *= d.passengerMul;
    if (d.trafficMul !== undefined) m.trafficMul *= d.trafficMul;
    if (d.spiteMul !== undefined) m.spiteMul *= d.spiteMul;
    if (d.moodGainMul !== undefined) m.moodGainMul *= d.moodGainMul;
    if (d.insiderMul !== undefined) m.insiderMul *= d.insiderMul;
    if (d.revealFakes !== undefined) m.revealFakes += d.revealFakes;
    m.hidePointer ||= d.hidePointer ?? false;
    if (d.callDistance !== undefined) m.callDistance = Math.min(m.callDistance, d.callDistance);
    m.swapLeftRight ||= d.swapLeftRight ?? false;
    m.silent ||= d.silent ?? false;
    m.rhyme ||= d.rhyme ?? false;
    m.rude ||= d.rude ?? false;
    m.betaVoice ||= d.betaVoice ?? false;
    m.hideDistance ||= d.hideDistance ?? false;
    m.honest ||= d.honest ?? false;
    m.sponsored ||= d.sponsored ?? false;
    m.oldMap ||= d.oldMap ?? false;
    m.confidence ||= d.confidence ?? false;
    m.crowd ||= d.crowd ?? false;
    m.premium ||= d.premium ?? false;
    m.teyzeVoice ||= d.teyzeVoice ?? false;
    m.merge ||= d.merge ?? false;
  }
  return m;
}

export function updateChoices(active: UpdateDef[], rand: () => number): UpdateDef[] {
  const pool = UPDATES.filter((u) => isCardUnlocked(u.id) && !active.includes(u));
  const out: UpdateDef[] = [];
  while (out.length < CHOICES && pool.length > 0) out.push(pool.splice(Math.floor(rand() * pool.length), 1)[0]);
  return out;
}
