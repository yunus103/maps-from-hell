import { getLang } from '../game/lang';

// A number with decimals as the player reads it: comma in Turkish, dot in English. Without `digits` two at most
// (×1.25, ×2), with it always that many (5.0).
export function decimal(n: number, digits?: number): string {
  const s = digits === undefined ? String(Math.round(n * 100) / 100) : n.toFixed(digits);
  return getLang() === 'tr' ? s.replace('.', ',') : s;
}
