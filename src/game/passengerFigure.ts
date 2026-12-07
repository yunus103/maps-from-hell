import type * as THREE from 'three';
import { createPedCrowd, pickLook, type PedPose } from '../world/pedRig';
import type { Archetype } from '../world/pedCast';
import type { PassengerId } from './types';

// A passenger waiting on the sidewalk at the pickup, hailing with a raised hand: one of the street cast
// (world/pedRig.ts), so waiting customers look like everybody else. Only one exists at a time.

const WHO: Record<PassengerId, Archetype> = {
  teyze: 'teyze', abi: 'genc_m', plaza: 'business', tourist: 'genc_f', grandpa: 'amca', bride: 'kadin', student: 'genc_m',
};
// Without the id, passengers are told apart by their clothes colour (passengers.ts PASSENGERS[id].color).
const CAST: Record<number, Archetype> = {
  0x7a4b8c: 'teyze', 0x1f1f24: 'genc_m', 0x2f4a6d: 'business', 0xe3a33b: 'genc_f', 0x5b4a36: 'amca', 0xf2efe9: 'kadin', 0x3f7f6a: 'genc_m',
};

export interface PassengerFigure {
  // y: ground (sidewalk) height; yaw: facing direction (0 = +Z); who: which passenger (else guessed from the colour)
  show(x: number, y: number, z: number, yaw: number, color: number, who?: PassengerId): void;
  hide(): void;
  update(dt: number): void;
}

export function createPassengerFigure(scene: THREE.Scene): PassengerFigure {
  const crowd = createPedCrowd(scene, 1, true);
  let seed = 1;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };
  const pose: PedPose = {
    arch: 'genc_m', kid: false, x: 0, y: 0, z: 0, yaw: 0, pitch: 0, roll: 0, clipA: 'stop', tA: 0, clipB: 'stop', tB: 0, mix: 0,
    look: new Float32Array(18),
  };
  let shown = false;
  let lastColor = -1;
  let time = 0;

  return {
    show(x, y, z, yaw, color, who) {
      if (color !== lastColor) {
        lastColor = color;
        pose.arch = (who && WHO[who]) ?? CAST[color] ?? 'genc_m';
        seed = 1 + (color % 100000);
        pickLook(pose.arch, false, rand, pose.look);
        // the outfit colour is the passenger's own
        const c = [((color >> 16) & 255) / 255, ((color >> 8) & 255) / 255, (color & 255) / 255].map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
        pose.look.set(c, 0);
      }
      pose.x = x;
      pose.y = y;
      pose.z = z;
      pose.yaw = yaw;
      shown = true;
    },
    hide() {
      shown = false;
      crowd.draw([pose], 0);
    },
    update(dt) {
      time += dt;
      // hail for four seconds, a breather, hail again (0.3 s crossfades)
      const ph = time % 6;
      const hailing = ph < 4;
      const since = hailing ? ph : ph - 4;
      pose.clipB = hailing ? 'stop' : 'idle';
      pose.clipA = hailing ? 'idle' : 'stop';
      pose.mix = Math.min(1, since / 0.3);
      pose.tA = pose.tB = time;
      crowd.draw([pose], shown ? 1 : 0);
    },
  };
}
