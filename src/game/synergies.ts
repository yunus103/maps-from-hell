// Card synergies and the build guide's ready-made builds (D26). Plain data + one pure check, no three.js.
import type { L10n, SynergyDef, SynergyId, UpdateId } from './types';

const t = (en: string, tr: string): L10n => ({ en, tr });
const HUNTER: UpdateId[] = ['p_hunter', 'p_bounty'];
const SAHIN: UpdateId[] = ['p_sahin', 'p_dede'];
const LOCAL: UpdateId[] = ['p_local', 'p_ezber'];

export const SYNERGIES: SynergyDef[] = [
  {
    id: 'dust', name: t('Smoke Show', 'Tozu Dumana Kat'), cards: [SAHIN, ['drift_analytics']], mods: { tipMul: 1.2 },
    desc: t("Drift Analytics' tip penalty is gone.", "Drift Analitiği'nin bahşiş cezası kalkar."),
  },
  {
    id: 'cake', name: t('Cake Drift', 'Pastayla Drift'), cards: [SAHIN, ['p_box']], mods: { packageDriftMul: 0 },
    desc: t("Drifting doesn't hurt fragile packages.", 'Drift kırılacak pakete zarar vermez.'),
  },
  {
    id: 'esnaf', name: t('Shopkeeper Mindset', 'Esnaf Kafası'), cards: [['p_esnaf'], ['speedrun']], mods: { timeBudgetMul: 1.25 },
    desc: t("Speedrun's time cut is gone, its tips stay.", "Speedrun'ın süre kesintisi kalkar, bahşişi kalır."),
  },
  {
    id: 'teyze_tongue', name: t("Auntie's Tongue", 'Teyzenin Dili'), cards: [['teyze_voice'], ['p_sweet']], mods: { passengerMul: 1.5 },
    desc: t('Passenger tip reactions ×1.5 more.', 'Yolcu bahşiş tepkileri bir ×1,5 daha.'),
  },
  {
    id: 'hunt', name: t('Hunting Season', 'Avcı Sezonu'), cards: [HUNTER, ['ai']], mods: { lieBountyMul: 2 },
    desc: t('Lie bounty ×2.', 'Yalan ödülü 2 kat.'),
  },
  {
    id: 'ezber', name: t('By Heart', 'Ezber'), cards: [LOCAL, ['p_pirate']], mods: { revealFakes: 1, minimapFakes: true },
    desc: t('Known fake streets show on the minimap too, +1 fake street.', 'Sahte sokaklar mini haritada da görünür, +1 sahte sokak.'),
  },
  {
    id: 'old_soil', name: t('Old School', 'Eski Toprak'), cards: [LOCAL, ['offline']], mods: { discoveryMul: 5 },
    desc: t('Fake-street discovery pays ₺25 instead of ₺5.', 'Sahte sokak keşif ödülü ₺5 yerine ₺25.'),
  },
  {
    id: 'ad_break', name: t('Ad Break', 'Reklam Arası'), cards: [['ad'], ['sponsored']], mods: { adMul: 2 },
    desc: t('Ad income ×2.', 'Reklam geliri 2 kat.'),
  },
  {
    id: 'dert', name: t('Partners in Misery', 'Dert Ortağı'), cards: [['p_deaf'], ['mood']], mods: { moodGainMul: 1 / 1.4, spiteMul: 0.5 },
    desc: t('Her temper and spite go back to normal; the tips stay.', 'Sinirlenme ve inat normale döner, bahşiş kalır.'),
  },
  {
    id: 'door_door', name: t('Door to Door', 'Kapı Kapı'), cards: [HUNTER, ['door']], mods: { doorBounty: 25 },
    desc: t('+₺25 when you catch a wrong door.', 'Yanlış kapıyı yakalayınca +₺25.'),
  },
  {
    id: 'patience', name: t('Patience Stone', 'Sabır Taşı'), cards: [['p_deaf'], ['p_buddy']], mods: { insiderMul: 1.5 }, hidden: true,
    desc: t('Real shortcuts 3× as often.', 'Gerçek kestirme 3 kat sık.'),
  },
  {
    id: 'traffic_beast', name: t('Traffic Beast', 'Trafik Canavarı'), cards: [['traffic'], ['p_exhaust']], mods: { driftCashMul: 2 }, hidden: true,
    desc: t('Drift cash ×2.', 'Drift parası 2 kat.'),
  },
  {
    id: 'good_cop', name: t('Good Cop Bad Cop', 'İyi Polis Kötü Polis'), cards: [['p_ear'], ['merge']], mods: { tellChanceMul: 1.5 }, hidden: true,
    desc: t('The lying navigator gives itself away more.', 'Yalancı navigasyon ipucunu daha çok verir.'),
  },
  {
    id: 'black_box', name: t('Black Box', 'Kara Kutu'), cards: [['p_kasko'], ['p_sanayi']], mods: { repairBillMul: 0 }, hidden: true,
    desc: t('No end-of-shift repair bill at all.', 'Vardiya sonu tamir kesintisi tamamen kalkar.'),
  },
  {
    id: 'mult_beast', name: t('Multiplier Monster', 'Çarpan Canavarı'), cards: [['p_hype'], ['p_credit']], mods: { multMax: 5 }, hidden: true,
    desc: t('Trust multiplier cap ×4 → ×5.', 'Güven çarpanı tavanı ×4 yerine ×5.'),
  },
  {
    id: 'heart', name: t('Courier of Hearts', 'Gönül Kuryesi'), cards: [['p_sweet'], ['passenger_rating']], mods: { passengerNegMul: 0 }, hidden: true,
    desc: t('Passengers only ever add to your tip.', 'Yolcu tepkilerinin eksi tarafı kalkar.'),
  },
];

const holds = (ids: UpdateId[], slot: UpdateId[]) => slot.some((id) => ids.includes(id));
export function activeSynergies(ids: UpdateId[]): SynergyDef[] {
  return SYNERGIES.filter((s) => holds(ids, s.cards[0]) && holds(ids, s.cards[1]));
}
// Synergies this card would complete together with the held ones (pick screen hint, choice weighting).
export function synergiesWith(held: UpdateId[], card: UpdateId): SynergyDef[] {
  const before = new Set(activeSynergies(held).map((s) => s.id));
  return activeSynergies([...held, card]).filter((s) => !before.has(s.id));
}
export const synergyById = (id: SynergyId): SynergyDef => SYNERGIES.find((s) => s.id === id)!;

export interface BuildDef { name: L10n; cards: UpdateId[]; comment: L10n } // comment: YOLDAŞ's take, text only
export const BUILDS: BuildDef[] = [
  { name: t('Lie Hunter', 'Yalan Avcısı'), cards: ['ai', 'p_hunter', 'p_ear'], comment: t("Setting a trap for me? Get outta here.", 'Bana tuzak mı kuruyon? Hadi ordan.') },
  { name: t('Drift Courier', 'Drift Kuryesi'), cards: ['p_sahin', 'drift_analytics', 'p_box'], comment: t("The cake'll tip over, don't come crying to me.", 'Pasta yan yatar, sonra bana ağlama.') },
  { name: t('Local', 'Mahalleli'), cards: ['p_local', 'p_pirate', 'offline'], comment: t('Knows it by heart, apparently. Sure.', 'Ezbere biliyomuş. Gel de inanma.') },
  { name: t("Aunties' Favourite", 'Teyzelerin Gözdesi'), cards: ['teyze_voice', 'p_sweet', 'p_teyze_net'], comment: t("The whole street's chatting with you. Am I a wall?", 'Bütün mahalle seninle muhabbette, ben duvar mıyım?') },
  { name: t('Ad Baron', 'Reklam Baronu'), cards: ['ad', 'sponsored', 'p_hype'], comment: t("Money money money. Roads? Who cares.", 'Para para para. Yol mol umurunda değil.') },
  { name: t('Powder Keg', 'Sinir Küpü'), cards: ['mood', 'p_deaf', 'p_credit'], comment: t("You're driving me mad on purpose, I know it.", 'Beni bile bile delirtiyon, biliyom.') },
  { name: t('In a Hurry', 'Aceleci'), cards: ['speedrun', 'p_esnaf', 'p_haggle'], comment: t('Where to, smuggling goods out of a fire?', 'Nereye böyle, yangından mal mı kaçırıyon?') },
  { name: t('Doorman', 'Kapıcı'), cards: ['door', 'p_hunter', 'p_haggle'], comment: t("Dikilitaş, Beşiktaş, what's the difference?", 'Ha Dikilitaş ha Beşiktaş, ne fark eder?') },
];
