import type * as THREE from 'three';
import { createPedCrowd, pickLook, type PedPose } from '../world/pedRig';
import { ARCHETYPES, type Archetype } from '../world/pedCast';
import { anchorById } from '../world/tiles/anchors';
import type { Vec3 } from '../world/tiles/anchorTypes';
import type { DoorMoment } from '../game/missions/contract';
import type { L10n, Speaker, Voice } from '../game/types';

// The customer at the door for every delivery: one street-cast figure that waves at the car and says its line.
// One small crowd instance, like game/passengerFigure.ts; only one figure at a time.

const SHOW_FOR = 6; // s, unless doorClear comes first
const WAVE_FOR = 1.6; // s of hailing before talking
const SIDEWALK = 3; // m from the place's lane point to the sidewalk, when the map has no door anchor

// Voice speaker key (tools/audio/voices.json) → the voice queue's Speaker. Also used by the cutscene player.
export function speakerFor(key: string, label: L10n): Speaker | undefined {
  if (key === 'yoldas') return undefined;
  if (key === 'mechanic') return { kind: 'mechanic', label, pitch: 0.85, rate: 1.1, voiceRank: 1, voiceKey: key };
  const female = key === 'customer_f' || key === 'nermin' || key === 'teyze' || key === 'bride';
  const pitch = key === 'nermin' ? 1.0 : female ? 1.1 + Math.random() * 0.2 : 0.9 + Math.random() * 0.15;
  return { kind: 'customer', label, pitch, rate: 1.1, voiceRank: female ? 2 : 1, voiceKey: key };
}

export const asArchetype = (s: string | undefined, fallback: Archetype): Archetype =>
  (ARCHETYPES as readonly string[]).includes(s ?? '') ? (s as Archetype) : fallback;

// Where the figure stands for a moment; null when its anchor is missing (the caller falls back to the place).
export function doorSpot(moment: DoorMoment): Vec3 | null {
  const a = moment.anchor ? anchorById(moment.anchor) : undefined;
  if (!a || a.type !== 'door') return a?.type === 'pickup' ? a.door : null;
  if (moment.spot === 'kapici' && a.kapici) return a.kapici.p;
  if (moment.spot === 'basket' && a.balcony) return a.balcony.basket;
  return a.door;
}

export interface DoorFigure {
  // place: the dropoff's lane point, for maps without anchors; heading: the car's (0 = +Z)
  show(moment: DoorMoment, place: { x: number; y: number; z: number } | null, car: { heading: number }): void;
  hide(): void;
  update(dt: number, car: { x: number; z: number }): void;
}

export function createDoorFigure(scene: THREE.Scene, voice: Voice): DoorFigure {
  const crowd = createPedCrowd(scene, 1, true);
  const pose: PedPose = {
    arch: 'kadin', kid: false, x: 0, y: 0, z: 0, yaw: 0, pitch: 0, roll: 0, clipA: 'stop', tA: 0, clipB: 'talk', tB: 0, mix: 0,
    look: new Float32Array(18),
  };
  let seed = 1;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };
  let left = 0; // s until it hides; 0 = hidden
  let time = 0;

  return {
    show(moment, place, car) {
      let at = doorSpot(moment);
      // No anchor: on the curb to the car's right (traffic drives on the right) beside the place's lane point.
      if (!at && place) at = [place.x - Math.cos(car.heading) * SIDEWALK, place.y, place.z + Math.sin(car.heading) * SIDEWALK];
      if (!at) return;
      pose.arch = asArchetype(moment.archetype, 'kadin');
      seed = 1 + Math.floor(Math.random() * 100000);
      pickLook(pose.arch, false, rand, pose.look);
      [pose.x, pose.y, pose.z] = at;
      left = SHOW_FOR;
      time = 0;
      if (moment.line) voice.sayText(moment.line, { speaker: speakerFor(moment.speaker, moment.label), critical: true, ttl: SHOW_FOR });
    },
    hide() {
      left = 0;
      crowd.draw([pose], 0);
    },
    update(dt, car) {
      if (left <= 0) return;
      left -= dt;
      time += dt;
      pose.yaw = Math.atan2(car.x - pose.x, car.z - pose.z);
      // wave first, then talk (0.3 s crossfade)
      pose.mix = Math.min(1, Math.max(0, (time - WAVE_FOR) / 0.3));
      pose.tA = pose.tB = time;
      crowd.draw([pose], left > 0 ? 1 : 0);
    },
  };
}
