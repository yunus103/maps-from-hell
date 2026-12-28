// The whole career in five numbers, for the end card (missions/finale.ts). Career shifts only.
import { readJSON, writeJSON } from '../storage';

const KEY = 'mfh.totals.v1';

export interface Totals {
  weeks: number; // worked to the end, missed ones too
  deliveries: number;
  caught: number; // lies seen through
  believed: number;
  stolen: number; // ₺ YOLDAŞ put into her safe, whoever got it in the end
}

const fresh = (): Totals => ({ weeks: 0, deliveries: 0, caught: 0, believed: 0, stolen: 0 });
const save = fresh();
const stored = readJSON<Partial<Totals> | null>(KEY, null);
for (const k of Object.keys(save) as (keyof Totals)[]) if (Number.isFinite(stored?.[k])) save[k] = stored![k]!;

export const totals = (): Readonly<Totals> => save;

export function addTotals(shift: Totals) {
  for (const k of Object.keys(shift) as (keyof Totals)[]) save[k] += shift[k];
  writeJSON(KEY, save);
}
