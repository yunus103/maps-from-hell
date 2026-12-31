// The only module that touches localStorage. When it is missing or throws (private mode, node sims), values live in
// memory for the session instead.

const memory = new Map<string, string>();
const unsaved = new Set<string>(); // keys whose last write the browser refused: what it still holds is older than ours

function pickBackend(): Storage | null {
  try {
    const probe = 'mfh.probe';
    localStorage.setItem(probe, '1');
    localStorage.removeItem(probe);
    return localStorage;
  } catch {
    return null;
  }
}

const backend = pickBackend();

export function readText(key: string): string | null {
  if (backend && !unsaved.has(key)) {
    try {
      return backend.getItem(key);
    } catch {
      // Fall through to memory.
    }
  }
  return memory.get(key) ?? null;
}

export function writeText(key: string, value: string): void {
  memory.set(key, value);
  try {
    backend?.setItem(key, value);
    unsaved.delete(key);
  } catch {
    unsaved.add(key); // quota or blocked: kept in memory for this session
  }
}

export function removeKey(key: string): void {
  memory.delete(key);
  unsaved.delete(key);
  try {
    backend?.removeItem(key);
  } catch {
    // Nothing to do.
  }
}

// ---------- records that may be damaged ----------
// Whatever is stored may be cut off, of another shape, or right outside and wrong inside. Used as it is, it would throw much
// later, in the middle of the boot or the game, so reading repairs it: what is still sound stays, the rest is new.

export const isText = (v: unknown): v is string => typeof v === 'string';
export const isNumber = (v: unknown): v is number => Number.isFinite(v);
/** The entries that pass; none when it is no list at all. */
export const listOf = <T>(v: unknown, ok: (x: unknown) => x is T): T[] => (Array.isArray(v) ? v.filter(ok) : []);
/** The same for a record by id. */
export const recordOf = <T>(v: unknown, ok: (x: unknown) => x is T): Record<string, T> =>
  (kind(v) === 'object' ? Object.fromEntries(Object.entries(v as object).filter((e): e is [string, T] => ok(e[1]))) : {});

const kind = (v: unknown) => (Array.isArray(v) ? 'array' : v === null ? 'null' : typeof v);

/**
 * `value` in the shape of `like`: a field that is missing or of another type is `like`'s, one it does not know is dropped.
 * `like` says nothing about what is inside a list or an empty record ({}), and a null in it nothing at all: check those.
 */
export function fit<T>(value: unknown, like: T): T {
  if (like === null) return (value ?? null) as T;
  if (kind(value) !== kind(like) || (typeof value === 'number' && !isNumber(value))) return like;
  const fields = kind(like) === 'object' ? Object.entries(like as object) : [];
  if (!fields.length) return value as T;
  return Object.fromEntries(fields.map(([k, v]) => [k, fit((value as Record<string, unknown>)[k], v)])) as T;
}

/** A stored number written as text, 0 when it is none. */
export function readNumber(key: string): number {
  const n = Number(readText(key));
  return isNumber(n) ? n : 0;
}

/** What is stored, if it is of `fallback`'s type; with null as the fallback, a list or a record. */
export function readJSON<T>(key: string, fallback: T): T {
  const raw = readText(key);
  if (raw === null) return fallback;
  try {
    const value = JSON.parse(raw) as T;
    return (fallback === null ? typeof value === 'object' : kind(value) === kind(fallback)) ? value : fallback;
  } catch {
    return fallback;
  }
}

/** A record repaired against `like` (see fit). */
export const readRecord = <T extends object>(key: string, like: T): T => fit(readJSON<unknown>(key, null), like);

export function writeJSON(key: string, value: unknown): void {
  writeText(key, JSON.stringify(value));
}
