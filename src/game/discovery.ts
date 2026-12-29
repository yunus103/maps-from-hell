import { readJSON, writeJSON } from '../storage';

// Landmark discovery: a landmark counts as found once the car has come within its footprint radius + REACH.
// The found ids persist across shifts and maps (ids are unique per map, so one set serves every city).
const KEY = 'mfh.discovered';
export const DISCOVER_REACH = 35; // metres past the landmark's own radius

export const foundSpots = (): string[] => readJSON<string[]>(KEY, []);

export interface DiscoverySpot {
  id: string;
  x: number;
  z: number;
  r: number;
}

export interface Discovery<T extends DiscoverySpot> {
  update(x: number, z: number): void; // cheap: only the still-hidden spots are tested
  has(id: string): boolean;
  onDiscover(cb: (spot: T) => void): void;
}

export function createDiscovery<T extends DiscoverySpot>(spots: readonly T[]): Discovery<T> {
  const found = new Set<string>(readJSON<string[]>(KEY, []));
  const hidden = spots.filter((s) => !found.has(s.id));
  const listeners: ((spot: T) => void)[] = [];

  function update(x: number, z: number) {
    for (let i = hidden.length - 1; i >= 0; i--) {
      const s = hidden[i];
      const reach = s.r + DISCOVER_REACH;
      const dx = s.x - x;
      const dz = s.z - z;
      if (dx * dx + dz * dz > reach * reach) continue;
      hidden.splice(i, 1);
      found.add(s.id);
      writeJSON(KEY, [...found]);
      for (const cb of listeners) cb(s);
    }
  }

  return {
    update,
    has: (id) => found.has(id),
    onDiscover: (cb) => void listeners.push(cb),
  };
}
