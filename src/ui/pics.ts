import type { UpdateId } from '../game/types';
import type { VehicleId } from '../game/vehicles';

// Pictures named by a game id.
export const cardPic = (id: UpdateId) => `ui/cardart/${id}.webp`;
export const vehiclePic = (id: VehicleId) => `ui/garage/vehicles/${id}.webp`; // tools/models/bake_vehicle_pics.mjs
