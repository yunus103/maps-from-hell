import type * as THREE from 'three';
import { createPedCrowd, pickLook, type PedPose } from '../world/pedRig';
import type { Archetype } from '../world/pedCast';
import type { PassengerId } from './types';

// A passenger waiting on the sidewalk at the pickup, who waves the car down as it comes near: one of the street cast
// (world/pedRig.ts), so waiting customers look like everybody else. Only one exists at a time.

const WHO: Record<PassengerId, Archetype> = {
  teyze: 'teyze', abi: 'genc_m', plaza: 'business', tourist: 'genc_f', grandpa: 'amca', bride: 'kadin', student: 'genc_m',
};
// Without the id, passengers are told apart by their clothes colour (passengers.ts PASSENGERS[id].color).
const CAST: Record<number, Archetype> = {
  0x7a4b8c: 'teyze', 0x1f1f24: 'genc_m', 0x2f4a6d: 'business', 0xe3a33b: 'genc_f', 0x5b4a36: 'amca', 0xf2efe9: 'kadin', 0x3f7f6a: 'genc_m',
};

// Waves for WAVE s, then a rest, while the car is between NEAR and FAR away; otherwise just waits.
const WAVE = 1.8;
const WAVE_EVERY = 6;
const WAVE_FAR = 45; // m
const WAVE_NEAR = 6;
const FADE = 0.3; // s

export interface PassengerFigure {
  // y: ground (sidewalk) height; yaw: facing direction (0 = +Z); who: which passenger (else guessed from the colour)
  show(x: number, y: number, z: number, yaw: number, color: number, who?: PassengerId): void;
  hide(): void;
  update(dt: number, car: { x: number; z: number } | null): void;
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
  let waveT = WAVE_EVERY; // s since the last wave began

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
    update(dt, car) {
      time += dt;
      waveT += dt;
      const d = car ? Math.hypot(car.x - pose.x, car.z - pose.z) : Infinity;
      if (waveT >= WAVE_EVERY && d < WAVE_FAR && d > WAVE_NEAR) waveT = 0;
      pose.clipA = 'idle';
      pose.clipB = 'stop';
      pose.mix = Math.max(0, Math.min(1, waveT / FADE, (WAVE - waveT) / FADE));
      pose.tA = pose.tB = time;
      crowd.draw([pose], shown ? 1 : 0);
    },
  };
}
