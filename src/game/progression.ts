// The persistent courier career: rank, unlocks and collections. Plain TS, no three.js.
import { readJSON, writeJSON } from '../storage';
import type { L10n, UpdateId } from './types';
import { CITIES, type CityId } from './cities';
import { grantCosmetic, ownsCosmetic } from './economy';
import { UPDATES } from './updates';
import { hasWorkedAWeek, liftWeek, weekRank } from './week';

const KEY = 'mfh.career.v1';

// power: what the rank brings besides the raise (rankPowers switches it on)
export interface RankDef { index: number; name: L10n; power: { name: L10n; desc: L10n } | null }
export type Unlock =
  | { kind: 'card'; id: UpdateId }
  | { kind: 'cosmetic'; id: string; gift: boolean } // gift: granted free; else becomes purchasable
  | { kind: 'placeholder'; note: string }; // wave-2 content slot, not shown to players
export interface CareerView { rank: RankDef; next: RankDef | null; shifts: number }
export interface ShiftProgress { rank: RankDef; promoted: boolean; unlocked: Unlock[] } // unlocked: by this shift's promotion
export type CollectionId = 'malfunction' | 'story';

const t = (tr: string, en: string): L10n => ({ tr, en });
const r = (index: number, name: L10n, power: RankDef['power']): RankDef => ({ index, name, power });
// Every reached week is one rank (week.ts weekRank).
export const RANKS: RankDef[] = [
  r(0, t('Stajyer', 'Intern'), null),
  r(1, t('Çaylak', 'Rookie'), {
    name: t('Mini harita', 'Minimap'),
    desc: t('Sürerken sokaklar köşede. Yol göstermez ama yalan da söylemez.', 'The streets in the corner while you drive. No route, but no lies either.'),
  }),
  r(2, t('Kurye', 'Courier'), {
    name: t('Cepte kart', 'Card in the pocket'),
    desc: t('Bir kartın sonraki haftaya seninle gelir.', 'One of your cards comes along into the next week.'),
  }),
  r(3, t('Kıdemli Kurye', 'Senior Courier'), {
    name: t('Çifte sipariş', 'Double order'),
    desc: t('Aynı anda iki sipariş taşırsın.', 'You carry two orders at once.'),
  }),
  r(4, t('Sokakların Kurdu', 'Street Wolf'), {
    name: t('Büyük iş', 'Big job'),
    desc: t('Her mesai panoda bir büyük iş: zor, ama üç katı ödüyor.', 'One big job on the board every shift: hard, but it pays triple.'),
  }),
  r(5, t("YOLDAŞ'a Muhtaç Değil", "Doesn't Need YOLDAŞ"), {
    name: t('Final', 'The finale'),
    desc: t('YOLDAŞ bunu duymasın.', "Don't let YOLDAŞ hear about this."),
  }),
];

export interface RankPowers { minimap: boolean; carryCard: boolean; twoOrders: boolean; bigJob: boolean }
export const rankPowers = (rank: number): RankPowers => ({ minimap: rank >= 1, carryCard: rank >= 2, twoOrders: rank >= 3, bigJob: rank >= 4 });

const card = (id: UpdateId): Unlock => ({ kind: 'card', id });
const cosmetic = (id: string, gift: boolean): Unlock => ({ kind: 'cosmetic', id, gift });
const BASE_UNLOCKS: Unlock[][] = [
  [],
  [cosmetic('sticker_app', true)],
  [cosmetic('roof_carpet', false)],
  [cosmetic('horn_mehter', false)],
  [cosmetic('paint_night', true)],
  [cosmetic('roof_armchair', true)],
];
// The courier's cards by rank. YOLDAŞ's updates have no rank: they come in their own order (updates.ts nextUpdate).
const CARD_UNLOCKS: UpdateId[][] = [
  ['p_local', 'p_hunter', 'p_box', 'p_kasko', 'p_sahin', 'p_sweet', 'p_haggle'],
  ['p_credit', 'p_walls', 'p_sanayi'],
  ['p_fool', 'p_weaver', 'p_buddy'],
  ['p_greedy', 'p_dede'],
  ['p_last', 'p_ezber'],
  [],
];
export const UNLOCKS: Unlock[][] = BASE_UNLOCKS.map((row, i) => [...row, ...CARD_UNLOCKS[i].map(card)]);

const LIES: { id: string; name: L10n }[] = [
  { id: 'fake_street', name: { tr: 'Sahte sokak', en: 'Fake street' } },
  { id: 'lie_detour', name: { tr: 'Çıkarcı sapma', en: 'Self-serving detour' } },
  { id: 'lie_spite', name: { tr: 'İnadına yalan', en: 'Spite lie' } },
  { id: 'lie_wrong_door', name: { tr: 'Yanlış kapı', en: 'Wrong door' } },
];
// YOLDAŞ's updates seen so far, and the kinds of lies.
export const MALFUNCTIONS: { id: string; name: L10n }[] = [
  ...UPDATES.filter((u) => u.family === 'update').map((u) => ({ id: `card_${u.id}`, name: u.name })),
  ...LIES,
];
// Ids match missions/stories.ts: `<regular>_<visit 1..3>` and the special ids.
export const STORIES: { id: string; name: L10n }[] = [
  { id: 'nermin_1', name: { tr: 'Nermin Teyze: Sepet', en: 'Auntie Nermin: The Basket' } },
  { id: 'nermin_2', name: { tr: 'Nermin Teyze: Baklava', en: 'Auntie Nermin: Baklava' } },
  { id: 'nermin_3', name: { tr: 'Nermin Teyze: Tansiyon İlacı', en: 'Auntie Nermin: Blood Pressure Pills' } },
  { id: 'riza_1', name: { tr: 'Rıza Dayı: Yeni Çocuk', en: 'Uncle Rıza: The New Kid' } },
  { id: 'riza_2', name: { tr: 'Rıza Dayı: Pide', en: 'Uncle Rıza: Pide' } },
  { id: 'riza_3', name: { tr: 'Rıza Dayı: Pazar Maç Var', en: "Uncle Rıza: Sunday's Match" } },
  { id: 'sinan_1', name: { tr: 'Sinan: Papatya mı, Gül mü?', en: 'Sinan: Daisies or Roses?' } },
  { id: 'sinan_2', name: { tr: 'Sinan: Evlen Benimle', en: 'Sinan: Marry Me' } },
  { id: 'sinan_3', name: { tr: 'Sinan: Kayınvalide', en: 'Sinan: Meeting Her Mother' } },
  { id: 'torun', name: { tr: 'Torun', en: 'The Grandson' } },
  { id: 'mac_gunu', name: { tr: 'Maç Günü', en: 'Match Day' } },
  { id: 'teklif', name: { tr: 'Teklif', en: 'The Proposal' } },
  { id: 'pazarlik', name: { tr: 'Pazarlık', en: 'The Haggle' } },
  { id: 'kemal_1', name: { tr: 'Kemal Usta: Vida', en: 'Master Kemal: Screws' } },
  { id: 'kemal_2', name: { tr: 'Kemal Usta: Pervane', en: 'Master Kemal: The Propeller' } },
  { id: 'kemal_3', name: { tr: 'Kemal Usta: Gemi Çanı', en: "Master Kemal: The Ship's Bell" } },
  { id: 'eleni_1', name: { tr: 'Madam Eleni: Sepet', en: 'Madame Eleni: The Basket' } },
  { id: 'eleni_2', name: { tr: 'Madam Eleni: Lakerda', en: 'Madame Eleni: Lakerda' } },
  { id: 'eleni_3', name: { tr: 'Madam Eleni: Kız Kardeş', en: 'Madame Eleni: The Sister' } },
  { id: 'pinar_1', name: { tr: 'Pınar: Mama', en: 'Pınar: Cat Food' } },
  { id: 'pinar_2', name: { tr: 'Pınar: Yirmi Kilo Kum', en: 'Pınar: Twenty Kilos of Litter' } },
  { id: 'pinar_3', name: { tr: 'Pınar: On Dördüncü Kedi', en: 'Pınar: Cat Number Fourteen' } },
  { id: 'kerem_1', name: { tr: 'Kerem: Mute', en: 'Kerem: On Mute' } },
  { id: 'kerem_2', name: { tr: 'Kerem: Yazıcı', en: 'Kerem: The Printer' } },
  { id: 'kerem_3', name: { tr: 'Kerem: Künefe', en: 'Kerem: Künefe' } },
  { id: 'olta', name: { tr: 'Olta', en: 'The Fishing Reel' } },
  { id: 'vapur', name: { tr: 'Vapur', en: 'The Ferry' } },
  { id: 'duvak', name: { tr: 'Duvak', en: 'The Veil' } },
];

interface Save { shifts: number; dailies: number; found: Record<CollectionId, string[]>; city: CityId }
const fresh = (): Save => ({ shifts: 0, dailies: 0, found: { malfunction: [], story: [] }, city: 'istanbul' });

const ids = (v: unknown, known: { id: string }[]): string[] =>
  (Array.isArray(v) ? v.filter((x): x is string => known.some((k) => k.id === x)) : []);
const count = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? Math.max(0, Math.floor(v)) : 0);

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  if (!v || typeof v !== 'object') return fresh();
  const city = CITIES.find((c) => c.id === v.city && c.open)?.id ?? 'istanbul';
  const past = count(v.shifts);
  // Daily Routes used to count as career shifts. Whoever played one and never finished a shift of the week still has
  // their first shift ahead of them; how many of an older career's shifts were dailies nobody knows, so those stay.
  const onlyDailies = v.dailies === undefined && past > 0 && readJSON<object | null>('mfh.daily', null) !== null && !hasWorkedAWeek();
  return { shifts: onlyDailies ? 0 : past, dailies: onlyDailies ? past : count(v.dailies), found: { malfunction: ids(v.found?.malfunction, MALFUNCTIONS), story: ids(v.found?.story, STORIES) }, city };
}

const save = read();
const listeners = new Set<() => void>();

function commit() {
  writeJSON(KEY, save);
  for (const f of listeners) f();
}

function unlockRank(match: (u: Unlock) => boolean): RankDef | null {
  const i = UNLOCKS.findIndex((list) => list.some(match));
  return i < 0 ? null : RANKS[i];
}
const cardRank = (id: UpdateId) => unlockRank((u) => u.kind === 'card' && u.id === id);
export const cardRankDef = (id: UpdateId): RankDef => cardRank(id) ?? RANKS[0];
export const cardRankIndex = (id: UpdateId): number => cardRank(id)?.index ?? 0;
export const currentRankIndex = (): number => weekRank();
export const cosmeticRank = (id: string): RankDef | null => unlockRank((u) => u.kind === 'cosmetic' && u.id === id);

export const isGiftCosmetic = (id: string): boolean =>
  UNLOCKS.some((list) => list.some((u) => u.kind === 'cosmetic' && u.id === id && u.gift));

export const career = (): CareerView => ({ rank: RANKS[weekRank()], next: RANKS[weekRank() + 1] ?? null, shifts: save.shifts });
export const careerShifts = (): number => save.shifts; // finished career shifts so far (tutorial and Daily Routes excluded)
export const anyShifts = (): boolean => save.shifts + save.dailies > 0;
export const rookieTimeMul = (): number => (weekRank() === 0 ? 1.4 : weekRank() === 1 ? 1.2 : 1);
export const isCardUnlocked = (id: UpdateId): boolean => (cardRank(id)?.index ?? 0) <= weekRank();
export const isCosmeticUnlocked = (id: string): boolean => {
  const k = cosmeticRank(id);
  return !k || k.index <= weekRank() || ownsCosmetic(id, 1);
};

const giveGifts = (unlocks: Unlock[]) => {
  for (const u of unlocks) if (u.kind === 'cosmetic' && u.gift) grantCosmetic(u.id);
};

/** One rank up by a code (week.ts liftWeek): the rank it leads to, and whether the running shift has to end first. */
export function liftRank(midShift: boolean): { rank: RankDef; later: boolean } | null {
  const next = RANKS[weekRank() + 1];
  const when = liftWeek(midShift);
  if (!when) return null;
  if (when === 'now') giveGifts(UNLOCKS[next.index]);
  return { rank: next, later: when === 'later' };
}

// End of a shift; a career one after week.ts finishShift moved the week on.
export function recordShift(rankBefore: number, daily: boolean): ShiftProgress {
  if (daily) save.dailies += 1;
  else save.shifts += 1;
  const rank = RANKS[weekRank()];
  const promoted = rank.index > rankBefore;
  const unlocked = promoted ? UNLOCKS[rank.index].filter((u) => u.kind !== 'placeholder') : [];
  giveGifts(unlocked);
  commit();
  return { rank, promoted, unlocked };
}

const list = (c: CollectionId): { id: string }[] => (c === 'malfunction' ? MALFUNCTIONS : STORIES);
export function discover(c: CollectionId, id: string): boolean { // true when new
  if (!list(c).some((e) => e.id === id) || save.found[c].includes(id)) return false;
  save.found[c].push(id);
  commit();
  return true;
}
export const isFound = (c: CollectionId, id: string): boolean => save.found[c].includes(id);
export const collectionCount = (c: CollectionId): { found: number; total: number } =>
  ({ found: save.found[c].length, total: list(c).length });

export const lastCity = (): CityId => save.city;
export function setLastCity(id: CityId): void {
  if (!CITIES.find((c) => c.id === id)?.open || save.city === id) return;
  save.city = id;
  commit();
}
export function onProgressChange(f: () => void): void { listeners.add(f); }
