// What the codes (codes.ts) have switched on in this browser. On its own, because the settings read it before anything else
// is there. Plain TS.
import { readRecord, writeJSON } from '../storage';
import type { ShiftModifiers } from './types';

const KEY = 'mfh.codes.v1';

export type Unlock = 'uncensored' | 'tank' | 'liar';
const on: Record<Unlock, boolean> = readRecord(KEY, { uncensored: false, tank: false, liar: false });
const listeners = new Set<() => void>();
export const onUnlockChange = (f: () => void) => void listeners.add(f);

export const unlocked = (id: Unlock): boolean => on[id];
export function setUnlocked(id: Unlock, value: boolean) {
  on[id] = value;
  writeJSON(KEY, on);
  for (const f of listeners) f();
}

/** The two toggles as shift modifiers. Not for the Daily Route: everybody drives the same one. */
export const cheatMods = (): Partial<ShiftModifiers> => ({
  ...(unlocked('tank') ? { carDamageMul: 0, packageDamageMul: 0 } : {}),
  ...(unlocked('liar') ? { alwaysLie: true } : {}),
});
