import type { UpdateId } from '../game/types';
import type { VehicleId } from '../game/vehicles';
import { BUILD_STEPS, buildOf, buildParts, type BuildState } from '../game/builds';
import { wonColor } from '../game/economy';
import { colorPending } from '../game/rewards';

// Pictures named by a game id.
export const cardPic = (id: UpdateId) => `ui/cardart/${id}.webp`;

const inColor = (vehicle: VehicleId, done: number, color: string): string => {
  const { colors } = buildOf(vehicle)!;
  return `ui/build/${vehicle}_${done}_${(colors.find((c) => c.color === color) ?? colors[0]).id}.webp`;
};

/** A car of the daily track as it stands; from the paint on in its colour, in stripes of all of them until one is picked (tools/models/bake_build_pics.mjs). */
export function buildPic(car: BuildState): string {
  const { vehicle, done, color } = car;
  if (!buildParts(car).paint) return `ui/build/${vehicle}_${done}.webp`;
  return colorPending() === vehicle && done < BUILD_STEPS.length ? `ui/build/${vehicle}_${done}_open.webp` : inColor(vehicle, done, color);
}

/** tools/models/bake_vehicle_pics.mjs; a car that was won in the colour it got. */
export function vehiclePic(id: VehicleId): string {
  const color = wonColor(id);
  return color ? inColor(id, BUILD_STEPS.length, color) : `ui/garage/vehicles/${id}.webp`;
}
