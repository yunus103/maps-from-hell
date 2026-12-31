// The unfinished shift on disk, one for the career and one for the Daily Route: text in, text out. What goes into it and
// how it is put back is shift.ts's business (capture / resumeRun).
import { readText, removeKey, writeText } from '../storage';
import type { Place, RoadGraph } from './types';

export type RunSlot = 'career' | 'daily';
const KEYS: Record<RunSlot, string> = { career: 'mfh.run.v1', daily: 'mfh.run.daily.v1' };
export const RUN_VERSION = 1; // raise it when an older snapshot cannot be put back: it is closed and its money banked
const SAME_PLACE = 1; // m: the map may have been rebuilt since, with the same id somewhere else

// A place is part of the map and compared by identity: stored by id, and looked up again.
interface PlaceRef { $place: number; x: number; z: number }
const isRef = (v: unknown): v is PlaceRef => !!v && typeof v === 'object' && '$place' in v;

// In front of the text: a snapshot damaged anywhere is told from a good one before a single field of it is believed.
export function sum(text: string): string {
  let h = 5381;
  for (let i = 0; i < text.length; i++) h = (Math.imul(h, 33) ^ text.charCodeAt(i)) >>> 0;
  return h.toString(36);
}

export function writeRun(graph: RoadGraph, slot: RunSlot, run: object) {
  const places = new Set<unknown>(graph.places);
  const text = JSON.stringify(run, (_, v: unknown) => {
    if (!places.has(v)) return v;
    const { id, x, z } = v as Place;
    return { $place: id, x, z } satisfies PlaceRef;
  });
  writeText(KEYS[slot], `${sum(text)}|${text}`);
}

/** Throws when it names a place this map does not have. */
function revive<T>(graph: RoadGraph, value: T): T {
  return JSON.parse(JSON.stringify(value), (_, v: unknown) => {
    if (!isRef(v)) return v;
    const place = graph.places.find((p) => p.id === v.$place);
    if (!place || Math.hypot(place.x - v.x, place.z - v.z) > SAME_PLACE) throw new Error(`no place ${v.$place}`);
    return place;
  }) as T;
}

/** The part with its places looked up, or null if this build cannot use it. */
export function revived<T>(graph: RoadGraph, part: T): T | null {
  try {
    return revive(graph, part);
  } catch {
    return null;
  }
}

export const hasRun = (slot: RunSlot): boolean => readText(KEYS[slot]) !== null;
export const dropRun = (slot: RunSlot) => removeKey(KEYS[slot]);
/** As it was written (its version and its places are still to be checked); null when there is none or it is damaged. */
export function readRun(slot: RunSlot): unknown {
  const stored = readText(KEYS[slot]) ?? '';
  const cut = stored.indexOf('|');
  const text = stored.slice(cut + 1);
  return cut > 0 && stored.slice(0, cut) === sum(text) ? JSON.parse(text) : null;
}

/** Every number the shift counts with is there and is one. */
export const sameNumbers = (saved: unknown, like: Record<string, number>): boolean =>
  !!saved && typeof saved === 'object' && Object.keys(like).every((k) => Number.isFinite((saved as Record<string, unknown>)[k]));
