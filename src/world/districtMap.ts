import type { L10n } from '../game/types';
import type { MapData } from './mapData';

// Which İstanbul district a point is in, and the signature spots per district. Plain data, no three / DOM: the
// pause map (landmarks, names), per-district ambience and missions read it. Filled from city.json (`areas`,
// `landmarks`) when the map loads; empty before that and on maps without areas (?map=old).

export type DistrictKey = 'besiktas' | 'karakoy';
export interface DistrictArea { id: DistrictKey; name: L10n; poly: [number, number][] } // XZ, game coords
export interface LandmarkInfo { id: string; name: L10n; x: number; z: number; r: number; district: DistrictKey | null }

let areas: DistrictArea[] = [];
let marks: LandmarkInfo[] = [];

function inside(poly: [number, number][], x: number, z: number): boolean {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i];
    const [xj, zj] = poly[j];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) hit = !hit;
  }
  return hit;
}

// Point-in-polygon over a handful of outlines: cheap, but meant for a few calls per second, not per object per frame.
export function districtAt(x: number, z: number): DistrictKey | null {
  for (const a of areas) if (inside(a.poly, x, z)) return a.id;
  return null;
}

export const districts = (): DistrictArea[] => areas;
export const landmarks = (): LandmarkInfo[] => marks;

export function setDistrictData(map: MapData) {
  areas = map.areas ?? [];
  marks = (map.landmarks ?? []).map((l) => ({ ...l, district: districtAt(l.x, l.z) }));
}
