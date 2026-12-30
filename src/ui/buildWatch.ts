// When the cutscenes of the car from the scrapyard (buildScene.ts) play, and what follows from having seen one.
import { BUILD_STEPS, type BuildState } from '../game/builds';
import { grantVehicle, ownsVehicle, selectVehicle } from '../game/economy';
import { buildState, colorPending, markSceneSeen, pickBuildColor, sceneUnseen } from '../game/rewards';
import type { VehicleId } from '../game/vehicles';
import { buildSceneOpen, playBuildScene, type BuildSceneRequest } from './buildScene';

let rev = 0;
/** Another number once a scene was watched or the colour changed: the screens that show the car are out of date. */
export const buildRev = () => rev;

export function pickColor(vehicle: string, colorId: string) {
  if (pickBuildColor(vehicle, colorId)) rev++;
}

/** The finished car is the player's, also where the key was collected in another tab and this one's garage knows nothing of it. */
export function takeFinished(car: BuildState | null) {
  if (car?.done === BUILD_STEPS.length && !ownsVehicle(car.vehicle)) grantVehicle(car.vehicle, car.color);
}

// With the key the colour is settled: the scene of the paint, seen as late as that, only shows it.
const colorOpen = (vehicle: VehicleId) => buildState(vehicle)!.done < BUILD_STEPS.length || colorPending() === vehicle;

const request = (car: BuildState): BuildSceneRequest => {
  const step = BUILD_STEPS[car.done - 1];
  return { vehicle: car.vehicle, step, day: car.done, car, ...(step === 'paint' && colorOpen(car.vehicle) ? { onColor: (id: string) => pickColor(car.vehicle, id) } : {}) };
};

const failed = new Set<string>(); // scenes that could not be shown: until the page is loaded again only a press starts them
const idOf = ({ vehicle, day }: { vehicle: VehicleId; day: number }) => `${vehicle}_${day}`;
/** The next scene to watch cannot be shown: nothing may wait for it. */
export const sceneFailed = (): boolean => {
  const scene = sceneUnseen();
  return !!scene && failed.has(idOf(scene));
};

export interface Watching {
  byItself?: boolean; // nobody has asked for it
  ride?: (vehicle: VehicleId) => boolean; // does the key's scene put the player into its car? Without it: yes
}

/** All that has not been watched yet, the oldest first, then `go`: at once when one cannot be shown. */
export function watchUnseen(root: HTMLElement, go: () => void, how: Watching = {}) {
  if (buildSceneOpen()) return; // pressed again
  const scene = sceneUnseen();
  if (!scene || (how.byItself && sceneFailed())) return go();
  playBuildScene(root, request(scene.car), (end) => {
    if (end === 'failed') {
      failed.add(idOf(scene));
      return go();
    }
    markSceneSeen();
    if (scene.step === 'key' && (how.ride?.(scene.vehicle) ?? true)) {
      takeFinished(scene.car);
      selectVehicle(scene.vehicle);
    }
    rev++;
    watchUnseen(root, go, how);
  });
}

/** The scene of the day `car` stands at, once more. */
export function watchAgain(root: HTMLElement, car: BuildState, go: () => void) {
  if (!buildSceneOpen()) playBuildScene(root, request(car), go);
}
