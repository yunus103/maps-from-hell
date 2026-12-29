// A photo of the closed road the day's lie ended in, for the slip and the share card: one small copy of the game canvas,
// taken a moment after the crash and only replaced by a dearer lie's.
import type { EdgeId } from '../game/types';
import { MOBILE } from '../quality';

const AFTER_MS = 260; // the debris is in the air
const WIDTH = MOBILE ? 560 : 800;
const ASPECT = 4 / 3;

let photo: { edge: EdgeId; canvas: HTMLCanvasElement } | null = null;
export const crashPhoto = (edge: EdgeId | null | undefined): HTMLCanvasElement | null =>
  (photo && photo.edge === edge ? photo.canvas : null);

// `worth`: is this the crash the shift would tell about?
export function createCrashCamera(source: HTMLCanvasElement, worth: (edge: EdgeId) => boolean) {
  let edge: EdgeId | null = null;
  let at = 0;

  function take(of: EdgeId) {
    const canvas = photo?.canvas ?? document.createElement('canvas');
    canvas.width = WIDTH;
    canvas.height = WIDTH / ASPECT;
    // The car stands in the middle of the lower half: a crop from the centre keeps it and the wall.
    const w = Math.min(source.width, source.height * ASPECT);
    const h = w / ASPECT;
    canvas.getContext('2d')!.drawImage(source, (source.width - w) / 2, (source.height - h) / 2, w, h, 0, 0, canvas.width, canvas.height);
    photo = { edge: of, canvas };
  }

  return {
    arm(e: EdgeId) {
      edge = e;
      at = performance.now() + AFTER_MS;
    },
    // Right after the game rendered, in the same frame (the WebGL buffer is only readable until then).
    frame() {
      if (edge === null || performance.now() < at) return;
      if (worth(edge)) take(edge);
      edge = null;
    },
    clear: () => void (photo = edge = null),
  };
}
