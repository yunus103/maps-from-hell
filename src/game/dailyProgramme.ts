// The Daily Route's programme: which vehicle everybody is lent on which day, and what the day is about. Data only, read by
// the shift, the title and the share card. Plain TS.
//   A special week: add it to SPECIAL_WEEKS under its Monday (UTC). Days it leaves out, and every week without one, run
//   WEEKDAYS. Pay is balanced with tools/dailySim.ts balance: run it after changing a day.
import { now } from './clock';
import type { BoardTaste } from './orders';
import type { DayHours, L10n, Mood, UpdateId } from './types';
import type { VehicleId } from './vehicles';

const EPOCH = Date.UTC(2026, 0, 1); // route #1
const DAY_MS = 86_400_000;
/** Number of the route of that moment. It changes at midnight UTC, for everybody at once. */
export const dailyNumber = (at = now().getTime()): number => Math.floor((at - EPOCH) / DAY_MS) + 1;
/** "2026-12-30" */
export const dailyDate = (day: number): string => new Date(EPOCH + (day - 1) * DAY_MS).toISOString().slice(0, 10);

export interface DailyTheme {
  id: string;
  vehicle: VehicleId;
  name: L10n;
  pitch: L10n; // one plain line
  hours: Exclude<DayHours['kind'], 'night'>; // the Night Shift update has its own
  board: BoardTaste;
  updates: UpdateId[][]; // what YOLDAŞ installs, the last one her news of the day: another set every week, in turn
  card: UpdateId; // everybody has it from the start
  choices: UpdateId[]; // three of these to pick one from; the first is always there
  pay: number; // × every fare
  says: { text: L10n; mood: Mood; emoji: string }[]; // YOLDAŞ while the first board is open
}

const t = (en: string, tr: string): L10n => ({ en, tr });

const RUSH: DailyTheme = {
  id: 'rush', vehicle: 'moto', name: t('Rush Day', 'Acele Günü'),
  pitch: t('Mostly urgent orders, and a bike to fly on.', 'Siparişlerin çoğu acil, motorla yetişirsin.'),
  hours: 'early', board: { slots: [['urgent'], ['urgent', 'normal'], ['normal', 'urgent']] },
  updates: [['ad'], ['crowdsourced'], ['premium'], ['traffic'], ['confidence']],
  card: 'p_weaver', choices: ['p_haggle', 'p_kasko', 'p_walls', 'p_greedy', 'p_last'],
  pay: 0.87,
  says: [
    { text: t("Everybody's in a hurry today except you, it seems. Step on it.", 'Bugün herkesin acelesi var, bi senin yok galiba. Bas hadi.'), mood: 'sarcastic', emoji: '🛵💨' },
    { text: t("We borrowed that bike, okay? If you fall off, I don't know you.", 'Motoru emanet aldık bak. Düşersen ben seni tanımıyorum.'), mood: 'passive_aggressive', emoji: '🛵🤕' },
  ],
};

const HEAVY: DailyTheme = {
  id: 'heavy', vehicle: 'van', name: t('Heavy Load Day', 'Ağır Yük Günü'),
  pitch: t('Washing machines, printers, melons. Heavy pays well.', 'Çamaşır makinesi, yazıcı, karpuz. Ağır yük iyi öder.'),
  hours: 'long', board: { slots: [['heavy'], ['heavy'], ['fragile', 'heavy']], items: ['washing_machine', 'printer', 'ficus', 'tv', 'wedding_cake'] },
  updates: [['rhyme'], ['scenic'], ['crowdsourced'], ['merge'], ['battery']],
  card: 'p_box', choices: ['p_sanayi', 'p_kasko', 'p_last', 'p_credit', 'p_walls'],
  pay: 0.83,
  says: [
    { text: t("The van's here. How's your back? Good, you'll need it.", 'Panelvan geldi. Belin sağlam mı? İyi, lazım olacak.'), mood: 'helpful', emoji: '🚐💪' },
    { text: t("It's all heavy stuff today. I'm not lifting any of it, just so you know.", 'Bugün hep ağır iş var ya. Ben taşımam, baştan söyleyeyim.'), mood: 'sarcastic', emoji: '🧺🙅' },
  ],
};

const RIDES: DailyTheme = {
  id: 'rides', vehicle: 'taxi', name: t('Passenger Day', 'Yolcu Günü'),
  pitch: t('Few parcels, a lot of riders. Keep them happy.', 'Paket az, yolcu çok. Keyifleri yerindeyse bahşiş de yerinde.'),
  hours: 'late', board: { slots: [['passenger'], ['passenger'], ['urgent', 'normal']] },
  updates: [['teyze_voice'], ['traffic'], ['confessor'], ['sponsored'], ['reverse_lr']],
  card: 'p_sweet', choices: ['p_greedy', 'p_haggle', 'p_buddy', 'p_last'],
  pay: 0.78,
  says: [
    { text: t("You're a cabbie today. If they ask who's giving directions, it wasn't me.", 'Bugün taksicisin. Yolu kim tarif ediyo derlerse beni gösterme.'), mood: 'sarcastic', emoji: '🚕🤫' },
    { text: t('If a passenger says something about me, you heard nothing. Deal?', 'Yolcu bana laf ederse duymazdan gel, tamam mı?'), mood: 'passive_aggressive', emoji: '🚕🙉' },
  ],
};

const SIDEWAYS: DailyTheme = {
  id: 'sideways', vehicle: 'muscle', name: t('Sideways Day', 'Yan Yan Günü'),
  pitch: t('Drifts pay extra, and nothing on board minds.', 'Drift fazla öder. Kaymayı sevmeyen yük de yok.'),
  hours: 'late',
  board: { slots: [['normal'], ['urgent', 'normal'], ['passenger', 'normal']], items: ['medicine', 'formula', 'documents', 'iskender', 'kunefe', 'p_abi', 'p_grandpa', 'p_student', 'p_tourist'] },
  updates: [['night'], ['convoy'], ['ai'], ['premium'], ['beta_voice']],
  card: 'p_sahin', choices: ['p_dede', 'p_kasko', 'p_weaver', 'p_sanayi', 'p_walls'],
  pay: 1,
  says: [
    { text: t("This car doesn't do straight lines, does it? Your problem.", 'Abi bu araba düz gitmiyo ki. Neyse, sen bilirsin.'), mood: 'sarcastic', emoji: '💨🌀' },
    { text: t("The tyres are on the company. Burn them, I saw nothing.", 'Lastikler şirketten. Yak gitsin, ben görmedim.'), mood: 'helpful', emoji: '🛞🔥' },
  ],
};

const FRAGILE: DailyTheme = {
  id: 'fragile', vehicle: 'esuv', name: t('Fragile Day', 'Kırılacak Eşya Günü'),
  pitch: t('Cakes, eggs, a parrot. No bumps, please.', 'Pasta, yumurta, papağan. Sarsmadan götür.'),
  hours: 'long', board: { slots: [['fragile'], ['fragile'], ['normal', 'fragile']] },
  updates: [['confessor'], ['traffic'], ['beta_voice'], ['merge'], ['ad']],
  card: 'p_haggle', choices: ['p_box', 'p_credit', 'p_greedy', 'p_local', 'p_kasko'],
  pay: 1.2,
  says: [
    { text: t("It's all glass back there. Don't brake. Don't speed up either. Work it out.", 'Arkada hep cam var bugün. Fren yapma, gaza da basma. Bul bi yolunu.'), mood: 'panic', emoji: '🥚🙏' },
    { text: t("That car's my cousin. Scratch her and my whole family calls.", 'Bu araba benim kuzen, çizdirme. Sonra bütün sülale beni arıyo.'), mood: 'passive_aggressive', emoji: '🔌👀' },
  ],
};

const WEDDING: DailyTheme = {
  id: 'wedding', vehicle: 'minivan', name: t('Wedding Day', 'Düğün Günü'),
  pitch: t('Convoys in the streets, wedding stuff in the back, two updates at once.', 'Yollar konvoy, bagaj düğün malzemesi. Güncelleme de iki tane.'),
  hours: 'late',
  board: {
    slots: [['fragile'], ['passenger', 'normal'], ['heavy', 'normal']],
    items: ['wedding_cake', 'baklava', 'cake', 'tea_glasses', 'vase_flowers', 'tv', 'bouquet', 'p_bride', 'p_abi', 'p_teyze', 'washing_machine'],
  },
  updates: [['convoy', 'reverse_lr'], ['convoy', 'crowdsourced'], ['convoy', 'ai'], ['convoy', 'confidence'], ['convoy', 'beta_voice']],
  card: 'p_hunter', choices: ['p_kasko', 'p_sweet', 'p_box', 'p_weaver', 'p_credit'],
  pay: 1.1,
  says: [
    { text: t('Weddings everywhere, horns everywhere. My head is killing me.', 'Her yer düğün, her yer korna. Valla başım tuttu.'), mood: 'annoyed', emoji: '💒📢' },
    { text: t("It's uncle's minivan, the back is full of roasted chickpeas. Don't touch.", 'Eniştenin arabası bu, arkası hep leblebi. Elleme.'), mood: 'sarcastic', emoji: '🚙🥜' },
  ],
};

const CLASSIC: DailyTheme = {
  id: 'classic', vehicle: 'sedan', name: t('Old İstanbul Day', 'Eski İstanbul Günü'),
  pitch: t('Simit, baklava, tea glasses, and Grandpa Nuri.', 'Simit, baklava, çay bardağı, bir de Nuri Dede.'),
  hours: 'early',
  board: {
    slots: [['normal'], ['fragile', 'heavy'], ['passenger', 'normal']],
    items: ['simit', 'pogaca', 'doner', 'lahmacun', 'pide', 'baklava', 'tea_glasses', 'watermelon', 'water_jug', 'p_grandpa', 'p_teyze', 'p_tourist'],
  },
  updates: [['offline'], ['teyze_voice'], ['sponsored'], ['scenic'], ['rhyme']],
  card: 'p_local', choices: ['p_ezber', 'p_buddy', 'p_greedy', 'p_hunter', 'p_last'],
  pay: 1.2,
  says: [
    { text: t('Working on a Sunday, unbelievable. At least there is simit.', 'Pazar pazar çalıştırıyolar bizi ya. Neyse, simit var bari.'), mood: 'helpful', emoji: '🥯☕' },
    { text: t("We're doing it the old way today. I barely know these streets, don't argue.", 'Bugün eski usul gidiyoruz. Yolları ben de pek bilmiyorum, karışma.'), mood: 'neutral', emoji: '📜🤷' },
  ],
};

type Week = readonly [mon: DailyTheme, tue: DailyTheme, wed: DailyTheme, thu: DailyTheme, fri: DailyTheme, sat: DailyTheme, sun: DailyTheme];
export const WEEKDAYS: Week = [RUSH, HEAVY, RIDES, SIDEWAYS, FRAGILE, WEDDING, CLASSIC];

export interface SpecialWeek {
  monday: string; // "2027-02-08"
  days: Partial<Record<0 | 1 | 2 | 3 | 4 | 5 | 6, DailyTheme>>; // 0 = Monday
}
export const SPECIAL_WEEKS: SpecialWeek[] = [];

const MONDAY_1 = 5; // January 5 2026
const weekdayOf = (day: number) => ((((day - MONDAY_1) % 7) + 7) % 7) as 0 | 1 | 2 | 3 | 4 | 5 | 6;
const weekOf = (day: number) => Math.floor((day - MONDAY_1) / 7) + 1; // whole weeks since route #1

export function dailyTheme(day: number, special: readonly SpecialWeek[] = SPECIAL_WEEKS): DailyTheme {
  const weekday = weekdayOf(day);
  const monday = dailyDate(day - weekday);
  return special.find((w) => w.monday === monday)?.days[weekday] ?? WEEKDAYS[weekday];
}

/** The day's updates: the same weekday brings another set every week until all had their turn. */
export const dailyUpdates = (day: number): UpdateId[] => {
  const { updates } = dailyTheme(day);
  return updates[weekOf(day) % updates.length];
};
