// The date that daily things go by. A device clock can be moved to collect tomorrow's reward today, so where the
// network told the real time (net/trueTime.ts) that one counts; offline it is the device's. Plain TS.
export const DAY_MS = 86_400_000;

let trueNow: () => number | null = () => null; // ms since 1970
export const setTrueTime = (read: () => number | null) => void (trueNow = read);
export const now = (): Date => new Date(trueNow() ?? Date.now());

// The number of a calendar day: whole days apart whatever the time zone or summer time does.
export const localDay = (d: Date): number => Math.round(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / DAY_MS);
