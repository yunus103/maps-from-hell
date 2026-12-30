// What the clock says during a shift. A shift always lasts the same ten minutes (clock01 runs 0..1); which part of the day
// they cover changes from one to the next, so the city is seen at dawn, in the sun and in the dark. Hours run past 24.
import type { DayHours, L10n } from './types';

export const CLASSIC_HOURS: DayHours = { kind: 'long', start: 9, length: 10 }; // tutorial, intro
export const NIGHT_HOURS: DayHours = { kind: 'night', start: 21, length: 10 }; // the Night Shift update: until sunrise
export const SUNSET_HOUR = 18.5;
export const DUSK_HOUR = 19; // lamps matter from here

const SHIFTS: Record<'long' | 'late' | 'early', DayHours> = {
  long: { kind: 'long', start: 10, length: 14 },
  late: { kind: 'late', start: 14, length: 12 },
  early: { kind: 'early', start: 6.5, length: 12.5 },
};
// Never the same twice in a row, the last to the first included; all three within the first week.
const ROTA = ['long', 'late', 'early', 'late', 'long', 'early', 'late', 'long', 'late', 'early'] as const;

export const SHIFT_NAME: Record<DayHours['kind'], L10n> = {
  long: { tr: 'Uzun gün', en: 'Long day' },
  late: { tr: 'Akşam vardiyası', en: 'Evening shift' },
  early: { tr: 'Sabah vardiyası', en: 'Morning shift' },
  night: { tr: 'Gece vardiyası', en: 'Night shift' },
};

// 0..count-1, always the same for one n.
const pick = (n: number, count: number): number => (Math.imul(n + 1, 0x9e3779b1) >>> 16) % count;
const moved = (h: DayHours, n: number): DayHours => ({ ...h, start: h.start + (pick(n, 3) - 1) / 2 });

/** Hours of the career's nth shift (from 0), the same however often it is quit and started again. */
export const careerHours = (n: number): DayHours => (n === 0 ? SHIFTS.long : moved(SHIFTS[ROTA[n % ROTA.length]], n));

/** Hours of a Daily Route: everybody's the same. */
export const dailyHours = (day: number, kind: keyof typeof SHIFTS): DayHours => moved(SHIFTS[kind], day);

export const hourAt = (h: DayHours, clock01: number): number => h.start + clock01 * h.length;

export function hourText(hour: number): string {
  const min = Math.floor(hour * 60 + 1e-6) % (24 * 60);
  return `${String(Math.floor(min / 60)).padStart(2, '0')}:${String(min % 60).padStart(2, '0')}`;
}

export const hoursText = (h: DayHours): string => `${hourText(h.start)} – ${hourText(h.start + h.length)}`;

const smooth = (u: number) => (u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u));
const LATE_QUIET = 0.2; // share of the street that has gone home by midnight

/** How full the streets are by the hour, 1 = midday. morning, evening: what the two rush hours add. */
export function streetLife(hour: number, morning: number, evening: number): number {
  const h = hour % 24;
  const early = smooth((h - 5.5) / 1.5) * (1 - smooth((h - 9) / 1.2));
  const late = smooth((h - 16.5) / 1.5) * (1 - smooth((h - 19.5) / 2));
  const quiet = h < 6.5 ? 1 - smooth((h - 5) / 1.5) : smooth((h - 21.5) / 2.5);
  return 1 + morning * early + evening * late - LATE_QUIET * quiet;
}

export const isRushHour = (hour: number): boolean => {
  const h = hour % 24;
  return (h > 6 && h < 10.5) || (h > 16.5 && h < 20);
};
