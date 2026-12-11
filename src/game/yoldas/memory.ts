import type { EndReason, LineId, YoldasMood } from '../types';

// Light cross-shift memory: what YOLDAŞ remembers about the driver between shifts.
export interface YoldasMemory {
  shifts: number;
  lastEndLevel: YoldasMood;
  lastEnd: EndReason | null;
  liesFollowed: number; // lifetime
  liesDodged: number;
  lastShiftFollowed: number;
  lastShiftDodged: number;
}

const KEY = 'yoldas.memory.v1';
const HABIT = 4; // lies followed/dodged in the last shift before YOLDAŞ calls it a habit

const fresh = (): YoldasMemory => ({ shifts: 0, lastEndLevel: 0, lastEnd: null, liesFollowed: 0, liesDodged: 0, lastShiftFollowed: 0, lastShiftDodged: 0 });

// Moves to S1's storage module once that is merged.
export function loadMemory(): YoldasMemory {
  try {
    const raw = globalThis.localStorage?.getItem(KEY);
    return raw ? { ...fresh(), ...(JSON.parse(raw) as Partial<YoldasMemory>) } : fresh();
  } catch {
    return fresh();
  }
}

export function saveMemory(m: YoldasMemory) {
  try {
    globalThis.localStorage?.setItem(KEY, JSON.stringify(m));
  } catch {
    // no storage (node sims, private mode): memory lasts for this session only
  }
}

// The one line said at the first pickup of a shift, null on the very first shift.
export function crossShiftLine(m: YoldasMemory): LineId | null {
  if (m.shifts < 1) return null;
  if (m.lastEnd === 'fired') return 'xs_fired';
  if (m.lastEnd === 'towed') return 'xs_towed';
  if (m.lastShiftDodged >= HABIT) return 'xs_hunter';
  if (m.lastShiftFollowed >= HABIT) return 'xs_follower';
  if (m.lastEndLevel >= 2) return 'xs_angry';
  if (m.lastEndLevel === 0) return 'xs_calm';
  return 'xs_back';
}
