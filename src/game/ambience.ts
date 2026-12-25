// City ambience as data: which bed loops and which street calls play where. Pure logic (no WebAudio, no three);
// src/ambience.ts plays what this picks. Files live in public/audio/ambience/<name>.mp3.
//
// A profile is picked by place: a signature landmark nearby wins (piers, the bridge, Galata), else the map's
// sub-district polygon, else DEFAULT. The shore layer is separate: it fades in near any water, on top of the profile.

export type AmbBed = 'amb_shore' | 'amb_street' | 'amb_market' | 'amb_quiet' | 'amb_industry' | 'amb_pier' | 'amb_bridge' | 'amb_galata';

// near: somewhere on the street around the listener. sea: out over the water, beyond the nearest shore point.
export interface AmbSpot { clips: string[]; every: [number, number]; gain: number; where: 'near' | 'sea' }
export interface AmbProfile { bed: AmbBed; bedGain: number; spots: AmbSpot[] }

const SIMIT: AmbSpot = { clips: ['call_simit_1', 'call_simit_2'], every: [35, 70], gain: 0.8, where: 'near' };
const HURDA: AmbSpot = { clips: ['call_hurda_1', 'call_hurda_2'], every: [40, 80], gain: 0.9, where: 'near' };
const DOG: AmbSpot = { clips: ['dog_bark'], every: [45, 90], gain: 0.6, where: 'near' };
const CAY: AmbSpot = { clips: ['call_cay'], every: [30, 60], gain: 0.8, where: 'near' };
const MIDYE: AmbSpot = { clips: ['call_midye'], every: [40, 80], gain: 0.8, where: 'near' };
const FERRY: AmbSpot = { clips: ['ferry_horn'], every: [25, 50], gain: 1, where: 'sea' };

const DEFAULT: AmbProfile = { bed: 'amb_street', bedGain: 0.9, spots: [SIMIT] };

// Keys: sub-district ids (DistrictId) and landmark ids. Unknown keys fall back to DEFAULT.
export const AMB_PROFILES: Record<string, AmbProfile> = {
  // Beşiktaş
  sahil: { bed: 'amb_street', bedGain: 0.6, spots: [SIMIT] },
  carsi: { bed: 'amb_market', bedGain: 1, spots: [{ clips: ['call_balik'], every: [30, 60], gain: 0.85, where: 'near' }, SIMIT] },
  meydan: { bed: 'amb_street', bedGain: 1, spots: [{ clips: ['bus_brake'], every: [25, 50], gain: 0.6, where: 'near' }, SIMIT] },
  mahalle: { bed: 'amb_quiet', bedGain: 1, spots: [HURDA, DOG] },
  sanayi: { bed: 'amb_industry', bedGain: 1, spots: [HURDA, DOG] },
  iskele: { bed: 'amb_pier', bedGain: 1, spots: [FERRY, CAY, SIMIT] },
  // Karaköy–Galata (landmark ids from session B's contract)
  karakoy_iskele: { bed: 'amb_pier', bedGain: 1, spots: [FERRY, CAY, MIDYE] },
  galata_koprusu: { bed: 'amb_bridge', bedGain: 1, spots: [{ clips: ['reel_cast'], every: [12, 25], gain: 0.7, where: 'near' }, MIDYE] },
  galata_kulesi: { bed: 'amb_galata', bedGain: 1, spots: [SIMIT, MIDYE] },
  karakoy: { bed: 'amb_galata', bedGain: 0.8, spots: [SIMIT, MIDYE] },
};

// Landmarks that own a soundscape reach this far past their footprint radius.
const LANDMARK_REACH: Record<string, number> = { iskele: 40, karakoy_iskele: 50, galata_koprusu: 60, galata_kulesi: 90 };

// The shore layer: sea bed and gulls, full at the water's edge, gone SHORE_FADE m inland.
export const SHORE_FADE = 90;
export const SHORE_SPOTS: AmbSpot[] = [
  { clips: ['gull_1', 'gull_2'], every: [8, 18], gain: 0.7, where: 'near' },
  FERRY,
];

type Pt = [number, number];
export interface AmbMap {
  districts: { id: string; poly: Pt[] }[];
  water: { poly: Pt[] }[];
  landmarks?: { id: string; x: number; z: number; r: number }[];
}
export interface AmbZone {
  key: string; // AMB_PROFILES key, or '' for DEFAULT
  profile: AmbProfile;
  shore: number; // 0..1
  seaX: number; // nearest water point (valid when shore > 0)
  seaZ: number;
}

function inPoly(x: number, z: number, p: Pt[]): boolean {
  let inside = false;
  for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
    const xi = p[i][0], zi = p[i][1], xj = p[j][0], zj = p[j][1];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

export function createAmbienceZones(map: AmbMap) {
  const marks = (map.landmarks ?? []).filter((l) => LANDMARK_REACH[l.id] !== undefined && AMB_PROFILES[l.id]);
  const zone: AmbZone = { key: '', profile: DEFAULT, shore: 0, seaX: 0, seaZ: 0 };

  // Distance to the nearest water edge (0 inside water), plus that edge point.
  function shoreAt(x: number, z: number) {
    let best = Infinity;
    for (const w of map.water) {
      if (inPoly(x, z, w.poly)) {
        zone.seaX = x;
        zone.seaZ = z;
        return 0;
      }
      const p = w.poly;
      for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
        const ax = p[j][0], az = p[j][1];
        const dx = p[i][0] - ax;
        const dz = p[i][1] - az;
        const len2 = dx * dx + dz * dz || 1;
        const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / len2));
        const qx = ax + t * dx;
        const qz = az + t * dz;
        const d2 = (x - qx) * (x - qx) + (z - qz) * (z - qz);
        if (d2 < best * best) {
          best = Math.hypot(x - qx, z - qz);
          zone.seaX = qx;
          zone.seaZ = qz;
        }
      }
    }
    return best;
  }

  // Call a few times a second, not per frame: the shore search walks every water edge.
  function at(x: number, z: number): AmbZone {
    let key = '';
    for (const l of marks) {
      if (Math.hypot(x - l.x, z - l.z) < l.r + LANDMARK_REACH[l.id]) {
        key = l.id;
        break;
      }
    }
    if (!key) key = map.districts.find((d) => inPoly(x, z, d.poly))?.id ?? '';
    zone.key = key;
    zone.profile = AMB_PROFILES[key] ?? DEFAULT;
    zone.shore = Math.max(0, 1 - shoreAt(x, z) / SHORE_FADE);
    return zone;
  }

  return { at };
}

// Per-spot countdowns. Spots are keyed by object identity, so shared spots (SIMIT) keep one timer across profiles.
export function createSpotClock(rand: () => number = Math.random) {
  const due = new Map<AmbSpot, number>();
  const pick = (s: AmbSpot) => s.every[0] + rand() * (s.every[1] - s.every[0]);

  // Returns the spot whose time has come (at most one per call), scaled by `weight` per list.
  function tick(dt: number, lists: [AmbSpot[], number][]): { spot: AmbSpot; clip: string; gain: number } | null {
    let fire: { spot: AmbSpot; clip: string; gain: number } | null = null;
    const seen = new Set<AmbSpot>(); // a spot in two lists (the ferry) counts down once
    for (const [spots, weight] of lists) {
      if (weight <= 0.05) continue;
      for (const s of spots) {
        if (seen.has(s)) continue;
        seen.add(s);
        // A fresh spot waits a random part of its interval, so a district doesn't greet you with every call at once.
        const left = (due.get(s) ?? pick(s) * rand()) - dt;
        if (left <= 0 && !fire) {
          fire = { spot: s, clip: s.clips[Math.floor(rand() * s.clips.length)], gain: s.gain * weight };
          due.set(s, pick(s));
        } else due.set(s, Math.max(left, 0));
      }
    }
    return fire;
  }
  return { tick };
}
