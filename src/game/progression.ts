// The persistent courier career: rank, unlocks and collections. Plain TS, no three.js.
import { readJSON, writeJSON } from '../storage';
import type { L10n, UpdateId } from './types';
import type { VehicleId } from './vehicles';
import { CITIES, type CityId } from './cities';
import { grantCosmetic, ownsCosmetic } from './economy';
import { UPDATES } from './updates';
import { SYNERGIES } from './synergies';

const KEY = 'mfh.career.v1';

export interface RankDef { index: number; name: L10n; points: number }
export type Unlock =
  | { kind: 'vehicle'; id: VehicleId }
  | { kind: 'card'; id: UpdateId }
  | { kind: 'cosmetic'; id: string; gift: boolean } // gift: granted free; else becomes purchasable
  | { kind: 'placeholder'; note: string }; // wave-2 content slot, not shown to players
export interface CareerView { rank: RankDef; points: number; next: RankDef | null; shifts: number }
export interface ShiftProgress { pointsGained: number; before: CareerView; after: CareerView; rankUps: RankDef[]; unlocked: Unlock[] }
export type CollectionId = 'malfunction' | 'story' | 'synergy';

const r = (index: number, tr: string, en: string, points: number): RankDef => ({ index, name: { tr, en }, points });
export const RANKS: RankDef[] = [
  r(0, 'Stajyer', 'Intern', 0),
  r(1, 'Çaylak', 'Rookie', 30),
  r(2, 'Kurye', 'Courier', 100),
  r(3, 'Kıdemli Kurye', 'Senior Courier', 220),
  r(4, 'Sokakların Kurdu', 'Street Wolf', 400),
  r(5, "YOLDAŞ'a Muhtaç Değil", "Doesn't Need YOLDAŞ", 650),
];

const card = (id: UpdateId): Unlock => ({ kind: 'card', id });
const vehicle = (id: VehicleId): Unlock => ({ kind: 'vehicle', id });
const cosmetic = (id: string, gift: boolean): Unlock => ({ kind: 'cosmetic', id, gift });
const BASE_UNLOCKS: Unlock[][] = [
  (['reverse_lr', 'sponsored', 'silent', 'honesty', 'rhyme', 'confidence', 'drift_analytics', 'premium'] as UpdateId[]).map(card),
  [vehicle('moto'), vehicle('minivan'), card('beta_voice'), card('teyze_voice'), cosmetic('sticker_app', true)],
  [vehicle('van'), card('ai'), card('offline'), cosmetic('roof_carpet', false)],
  [vehicle('taxi'), vehicle('hatch'), card('crowdsourced'), card('merge'), cosmetic('horn_mehter', false)],
  [cosmetic('paint_night', true), vehicle('esuv')],
  [vehicle('muscle'), cosmetic('roof_armchair', true)],
];
// Wave-2 cards (S5), appended per rank to the rows above.
const CARD_UNLOCKS: UpdateId[][] = [
  ['p_hunter', 'p_local', 'p_box', 'p_sahin', 'p_esnaf'],
  ['speedrun', 'leak', 'p_deaf', 'p_sweet', 'p_kasko', 'p_exhaust'],
  ['ad', 'traffic', 'p_pirate', 'p_buddy', 'p_ear', 'p_hype'],
  ['mood', 'door', 'p_sanayi', 'p_credit', 'p_haggle', 'p_bounty'],
  ['passenger_rating', 'p_teyze_net', 'p_dede'],
  ['p_ezber'],
];
export const UNLOCKS: Unlock[][] = BASE_UNLOCKS.map((row, i) => [...row, ...CARD_UNLOCKS[i].map(card)]);

const LIES: { id: string; name: L10n }[] = [
  { id: 'fake_street', name: { tr: 'Sahte sokak', en: 'Fake street' } },
  { id: 'lie_detour', name: { tr: 'Çıkarcı sapma', en: 'Self-serving detour' } },
  { id: 'lie_spite', name: { tr: 'İnadına yalan', en: 'Spite lie' } },
  { id: 'lie_wrong_door', name: { tr: 'Yanlış kapı', en: 'Wrong door' } },
];
// Only cursed YOLDAŞ updates are malfunctions; courier perks and the leak card are not.
const CARD_IDS: UpdateId[] = [
  ...BASE_UNLOCKS.flat().flatMap((u) => (u.kind === 'card' ? [u.id] : [])),
  ...(['speedrun', 'ad', 'traffic', 'mood', 'door', 'passenger_rating'] as UpdateId[]),
];
// Names are read lazily: updates.ts imports this module, so UPDATES may not exist yet at load time.
export const MALFUNCTIONS: { id: string; name: L10n }[] = [
  ...CARD_IDS.map((id) => ({ id: `card_${id}`, get name() { return UPDATES.find((u) => u.id === id)!.name; } })),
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
  { id: 'olta', name: { tr: 'Olta', en: 'The Fishing Reel' } },
  { id: 'vapur', name: { tr: 'Vapur', en: 'The Ferry' } },
  { id: 'duvak', name: { tr: 'Duvak', en: 'The Veil' } },
];

interface Save { points: number; shifts: number; found: Record<CollectionId, string[]>; city: CityId }
const fresh = (): Save => ({ points: 0, shifts: 0, found: { malfunction: [], story: [], synergy: [] }, city: 'istanbul' });

const ids = (v: unknown, known: { id: string }[]): string[] =>
  (Array.isArray(v) ? v.filter((x): x is string => known.some((k) => k.id === x)) : []);
const count = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? Math.max(0, Math.floor(v)) : 0);

function read(): Save {
  const v = readJSON<Partial<Save> | null>(KEY, null);
  if (!v || typeof v !== 'object') return fresh();
  const city = CITIES.find((c) => c.id === v.city && c.open)?.id ?? 'istanbul';
  return { points: count(v.points), shifts: count(v.shifts), found: { malfunction: ids(v.found?.malfunction, MALFUNCTIONS), story: ids(v.found?.story, STORIES), synergy: ids(v.found?.synergy, SYNERGIES) }, city };
}

const save = read();
const listeners = new Set<() => void>();

function commit() {
  writeJSON(KEY, save);
  for (const f of listeners) f();
}

const rankAt = (points: number): RankDef => RANKS.reduce((best, k) => (points >= k.points ? k : best), RANKS[0]);
const view = (): CareerView => {
  const rank = rankAt(save.points);
  return { rank, points: save.points, next: RANKS[rank.index + 1] ?? null, shifts: save.shifts };
};
const curRank = (): number => rankAt(save.points).index;

function unlockRank(match: (u: Unlock) => boolean): RankDef | null {
  const i = UNLOCKS.findIndex((list) => list.some(match));
  return i < 0 ? null : RANKS[i];
}
const cardRank = (id: UpdateId) => unlockRank((u) => u.kind === 'card' && u.id === id);
export const cardRankDef = (id: UpdateId): RankDef => cardRank(id) ?? RANKS[0];
export const cardRankIndex = (id: UpdateId): number => cardRank(id)?.index ?? 0;
export const currentRankIndex = (): number => curRank();
export const vehicleRank = (id: VehicleId): RankDef | null => unlockRank((u) => u.kind === 'vehicle' && u.id === id);
export const cosmeticRank = (id: string): RankDef | null => unlockRank((u) => u.kind === 'cosmetic' && u.id === id);

export const isGiftCosmetic = (id: string): boolean =>
  UNLOCKS.some((list) => list.some((u) => u.kind === 'cosmetic' && u.id === id && u.gift));

export const career = (): CareerView => view();
export const careerShifts = (): number => save.shifts; // finished real shifts so far (FTUE excluded)
export const rookieTimeMul = (): number => (curRank() === 0 ? 1.4 : curRank() === 1 ? 1.2 : 1);
export const isCardUnlocked = (id: UpdateId): boolean => (cardRank(id)?.index ?? 0) <= curRank();
export const isVehicleUnlocked = (id: VehicleId): boolean => (vehicleRank(id)?.index ?? 0) <= curRank();
export const isCosmeticUnlocked = (id: string): boolean => {
  const k = cosmeticRank(id);
  return !k || k.index <= curRank() || ownsCosmetic(id, 1);
};

export function recordShift(stars: number): ShiftProgress { // end of a real shift
  const before = view();
  save.points = Math.max(0, save.points + stars);
  save.shifts += 1;
  const after = view();
  const rankUps = RANKS.slice(before.rank.index + 1, after.rank.index + 1);
  const unlocked = rankUps.flatMap((k) => UNLOCKS[k.index]).filter((u) => u.kind !== 'placeholder');
  // Every rank up to the current one, not just this shift's rank-ups: the Dec 20 threshold cut put some saves a rank
  // higher without a rank-up, and their gift would otherwise never come. grantCosmetic ignores ones already owned.
  for (const k of RANKS.slice(0, after.rank.index + 1))
    for (const u of UNLOCKS[k.index]) if (u.kind === 'cosmetic' && u.gift) grantCosmetic(u.id);
  commit();
  return { pointsGained: stars, before, after, rankUps, unlocked };
}

const list = (c: CollectionId): { id: string }[] => (c === 'malfunction' ? MALFUNCTIONS : c === 'story' ? STORIES : SYNERGIES);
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
