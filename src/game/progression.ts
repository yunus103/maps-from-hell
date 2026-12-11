// The persistent courier career: rank, unlocks and collections. Plain TS, no three.js. Stubs for now.
import type { L10n, UpdateId } from './types';
import type { VehicleId } from './vehicles';
import type { CityId } from './cities';

const KEY = 'mfh.career.v1';
void KEY;

export interface RankDef { index: number; name: L10n; points: number }
export type Unlock =
  | { kind: 'vehicle'; id: VehicleId }
  | { kind: 'card'; id: UpdateId }
  | { kind: 'cosmetic'; id: string; gift: boolean } // gift: granted free; else becomes purchasable
  | { kind: 'placeholder'; note: string }; // wave-2 content slot, not shown to players
export interface CareerView { rank: RankDef; points: number; next: RankDef | null; shifts: number }
export interface ShiftProgress { pointsGained: number; before: CareerView; after: CareerView; rankUps: RankDef[]; unlocked: Unlock[] }
export type CollectionId = 'malfunction' | 'story';

export const RANKS: RankDef[] = [{ index: 0, name: { tr: 'Çırak', en: 'Rookie' }, points: 0 }];
export const UNLOCKS: Unlock[][] = [[]]; // index = rank index
export const MALFUNCTIONS: { id: string; name: L10n }[] = [];
export const STORIES: { id: string; name: L10n }[] = [];

export const career = (): CareerView => ({ rank: RANKS[0], points: 0, next: null, shifts: 0 });
export const careerShifts = (): number => 0; // finished real shifts so far (FTUE excluded)
export const rookieTimeMul = (): number => 1; // timer multiplier by rank
export const isCardUnlocked = (_id: UpdateId): boolean => false;
export const isVehicleUnlocked = (_id: VehicleId): boolean => false;
export const vehicleRank = (_id: VehicleId): RankDef | null => null; // rank that unlocks it; null = always available
export const isCosmeticUnlocked = (_id: string): boolean => false;
export const cosmeticRank = (_id: string): RankDef | null => null;
export function recordShift(_stars: number): ShiftProgress { // end of a real shift
  const v = career();
  return { pointsGained: 0, before: v, after: v, rankUps: [], unlocked: [] };
}
export const discover = (_c: CollectionId, _id: string): boolean => false; // true when new
export const collectionCount = (_c: CollectionId): { found: number; total: number } => ({ found: 0, total: 0 });
export const lastCity = (): CityId => 'istanbul';
export function setLastCity(_id: CityId): void {}
export function onProgressChange(_f: () => void): void {}
