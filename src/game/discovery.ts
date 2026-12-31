import { isText, listOf, readJSON, writeJSON } from '../storage';

// Landmark discovery: a landmark counts as found once the car has come within its footprint radius + REACH.
// The found ids persist across shifts and maps (ids are unique per map, so one set serves every city). The first pass
// during a shift also pays, whether it was found before (free drive, tutorial) or not.
const KEY = 'mfh.discovered';
const PAID_KEY = 'mfh.discovered.paid';
export const DISCOVER_REACH = 35; // metres past the landmark's own radius

const readIds = (key: string): string[] => listOf(readJSON<unknown>(key, null), isText);
export const foundSpots = (): string[] => readIds(KEY);

export interface DiscoverySpot {
  id: string;
  x: number;
  z: number;
  r: number;
}

export interface Discovery<T extends DiscoverySpot> {
  update(x: number, z: number, onShift: boolean): void; // cheap: only the spots still hidden or unpaid are tested
  has(id: string): boolean;
  onDiscover(cb: (spot: T, pays: boolean) => void): void;
}

export function createDiscovery<T extends DiscoverySpot>(spots: readonly T[]): Discovery<T> {
  const found = new Set(readIds(KEY));
  const paid = new Set(readIds(PAID_KEY));
  const open = spots.filter((s) => !found.has(s.id) || !paid.has(s.id));
  const listeners: ((spot: T, pays: boolean) => void)[] = [];

  function update(x: number, z: number, onShift: boolean) {
    for (let i = open.length - 1; i >= 0; i--) {
      const s = open[i];
      const isNew = !found.has(s.id);
      if (!isNew && !onShift) continue;
      const reach = s.r + DISCOVER_REACH;
      const dx = s.x - x;
      const dz = s.z - z;
      if (dx * dx + dz * dz > reach * reach) continue;
      if (isNew) {
        found.add(s.id);
        writeJSON(KEY, [...found]);
      }
      if (onShift) {
        open.splice(i, 1);
        paid.add(s.id);
        writeJSON(PAID_KEY, [...paid]);
      }
      for (const cb of listeners) cb(s, onShift);
    }
  }

  return {
    update,
    has: (id) => found.has(id),
    onDiscover: (cb) => void listeners.push(cb),
  };
}
