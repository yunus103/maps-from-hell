import type { DistrictTuning } from './contract';
import { MAP_ID } from '../../world/mapSelect';

// The old city's values (before per-district tuning); also the fallback for a map without its own entry.
const DEFAULT: DistrictTuning = { deliveryMin: 600, deliveryMax: 1200, minDropoff: 450, longMin: 1000, farePerM: 0.055 };

const BY_MAP: Record<string, DistrictTuning> = {
  old: DEFAULT,
  besiktas: { deliveryMin: 800, deliveryMax: 1200, minDropoff: 500, longMin: 1000, farePerM: 0.055 },
};

export const districtTuning = (): DistrictTuning => BY_MAP[MAP_ID] ?? DEFAULT;
