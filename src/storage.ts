// The only module that touches localStorage. When it is missing or throws (private mode, node sims), values live in
// memory for the session instead.

const memory = new Map<string, string>();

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
  if (backend) {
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
  } catch {
    // Quota or blocked: kept in memory for this session.
  }
}

export function removeKey(key: string): void {
  memory.delete(key);
  try {
    backend?.removeItem(key);
  } catch {
    // Nothing to do.
  }
}

export function readJSON<T>(key: string, fallback: T): T {
  const raw = readText(key);
  if (raw === null) return fallback;
  try {
    const value = JSON.parse(raw) as T;
    // A damaged save of another shape would throw much later, in the middle of the game.
    const kind = (v: unknown) => (Array.isArray(v) ? 'array' : v === null ? 'null' : typeof v);
    return fallback === null || kind(value) === kind(fallback) ? value : fallback;
  } catch {
    return fallback;
  }
}

export function writeJSON(key: string, value: unknown): void {
  writeText(key, JSON.stringify(value));
}
