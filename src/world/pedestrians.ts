import * as THREE from 'three';
import type { CarSample, CityEvent } from '../game/types';
import { QUALITY } from '../quality';
import { playSfxAt } from '../sfx';
import { createPedNav, pedNavSteps, type PedNav } from './pedNav';
import { createPedBrain, type CrossingClaim, type CrowdZone, type PedBark, type PedBrain, type PedCar, type PedView, type ShopDoor } from './pedBrain';
import { dressingFromLayout, KID_SCALE, type PedDressing } from './pedCast';
import { createCartMesh, createPedCrowd, pickLook, type PedPose } from './pedRig';
import { LEGACY, type WorldGraph } from './roadGraph';
import { later, pause } from './tiles/pause';
import { mapPlacements } from './tiles/tileData';
import { anchorsByType } from './tiles/anchors';
import { hyp } from '../hyp';

// Istanbul pedestrians: pedBrain.ts decides everything (goals, routes, crossings, reactions, who exists where),
// pedRig.ts draws them (GPU-skinned instancing). This module feeds the brain the camera view, the player and the
// traffic, plays the reaction sounds and hands out the crossing claims and barks.

// QUALITY.peds is the old city-wide count; the crowd now packs a ~110 m bubble around the player.
// Owner, Dec 16: "GTA yapmıyoruz": a believable street, not a crowd sim; fewer people, no frame cost for them.
const BUBBLE_MUL = 1.4; // base = peds × this (desktop 39, desktop low 31, mobile 14, mobile low 11)
const POOL_MUL = 1.2; // pool = base × this: rush hour and busy districts add people
const SEATED_MUL = 0.15; // terrace regulars on top (desktop 6, mobile low 2): seated, so cheap
const VIEW_FAR = 260;
const SFX_CUTOFF = 40; // m: the world panner is silent past ~36 m, don't build nodes for these
const MAX_BARKS = 32; // queued for drainBarks()
const HEAD_TOP = 1.85; // m over the feet: a speech bubble's tail points here

export interface Pedestrians {
  update(dt: number, car: CarSample, live: boolean, out: CityEvent[]): void;
  reset(x: number, z: number): void;
  setDensity(mul: number): void;
  /** Traffic cars for gap acceptance and dodging (the lead wires traffic in; until then peds only see the player). */
  setTraffic(cars: () => readonly PedCar[]): void;
  /** Peds committed to crossing a street this frame: traffic should yield to these. */
  crossingClaims(): readonly CrossingClaim[];
  /** Shouts since the last call (hook for voice / HUD): hey, scream, fist, stop (teyze's hand), grumble, simit. */
  drainBarks(): readonly PedBark[];
  /** The player's horn (car position and heading, 0 = +Z). */
  honk(x: number, z: number, heading: number): void;
  /** Circles nobody is drawn in (a cutscene's stage); an empty list clears them. */
  setKeepOut(spots: readonly KeepOut[]): void;
  /** Just above pedestrian `id`'s head, for a speech bubble; false when that person is gone. */
  headAt(id: number, out: { x: number; y: number; z: number }): boolean;
  /** The grown-up nearest (x, z) within maxD m, or null. */
  nearestAdult(x: number, z: number, maxD: number): number | null;
  readonly drawCalls: number;
}

// `camera` keeps people from popping in or out in view (without it everything not hidden behind buildings counts
// as seen); `clock01` (the shift clock) drives the rush hours. The agent material is unused (own shader).
export type KeepOut = { x: number; z: number; r: number };

export function createPedestrians(
  scene: THREE.Scene, graph: WorldGraph, _material?: THREE.Material, camera?: THREE.Camera, clock01: () => number = () => 0.3,
): Pedestrians {
  const base = Math.round(QUALITY.peds * BUBBLE_MUL);
  const pool = Math.ceil(base * POOL_MUL);
  const seated = Math.round(base * SEATED_MUL);
  const capacity = pool + seated + 10; // + simitçis and waiters
  const crowd = createPedCrowd(scene, capacity);
  let brain: PedBrain | null = null;
  let pendingReset: [number, number] | null = null;
  let density = 1;
  let traffic: () => readonly PedCar[] = () => [];

  // Crowd zones and pickup shop doors from the map anchors (indexed with the tile set, before mapPlacements resolves).
  const crowds = (): CrowdZone[] =>
    anchorsByType('crowd').map((a) => ({
      id: a.id, kind: a.kind, cx: a.p[0], cz: a.p[2], poly: a.poly, density: a.density,
      idle: a.idle.map(([x, y, z]) => ({ x, y, z })),
      seats: a.seats.map((s) => ({ x: s.p[0], y: s.p[1], z: s.p[2], yaw: s.heading })),
    }));
  const shopDoors = (): ShopDoor[] => anchorsByType('pickup').map((a) => ({ x: a.door[0], y: a.door[1], z: a.door[2], yaw: a.heading + Math.PI }));
  const make = (nav: PedNav, dressing?: PedDressing) => {
    brain = createPedBrain(graph, { nav, pool, base, seated, dressing, crowds: crowds(), shopDoors: shopDoors() });
    brain.setDensity(density);
    if (brain.ownCarts) createCartMesh(scene, brain.carts);
  };
  const populate = () => {
    const [x, z] = pendingReset ?? [graph.spawn.x, graph.spawn.z];
    brain!.reset(x, z, clock01());
  };
  if (LEGACY) {
    make(createPedNav(graph));
    populate();
  } else {
    // The menus can do without people.
    later(async () => {
      const steps = pedNavSteps(graph);
      let step = steps.next();
      for (; !step.done; step = steps.next()) await pause();
      const nav = step.value;
      try {
        const dressing = dressingFromLayout(await mapPlacements());
        await pause();
        nav.setDressing(dressing);
        await pause();
        make(nav, dressing);
      } catch (err) {
        console.warn('pedestrians: no map dressing, sidewalks treated as empty', err);
        make(nav);
      }
      await pause();
      populate();
    });
  }

  // Camera frustum, refreshed each update from the last rendered camera.
  const frustum = new THREE.Frustum();
  const projView = new THREE.Matrix4();
  const sphere = new THREE.Sphere();
  const camPos = new THREE.Vector3();
  const view: PedView = {
    visible(x, y, z, r) {
      if (!camera) return true;
      if (camPos.distanceToSquared(sphere.center.set(x, y, z)) > (VIEW_FAR + r) ** 2) return false;
      sphere.radius = r;
      return frustum.intersectsSphere(sphere);
    },
    camX: 0,
    camZ: 0,
  };

  const poses: PedPose[] = [];
  const looks: { gen: number; look: Float32Array }[] = [];
  const claims: CrossingClaim[] = [];
  const barks: PedBark[] = [];
  let seed = 0;
  const lookRand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };

  let keepOut: readonly KeepOut[] = [];
  const kept = (x: number, z: number) => keepOut.some((k) => (x - k.x) ** 2 + (z - k.z) ** 2 < k.r * k.r);

  function draw(b: PedBrain) {
    let n = 0;
    for (const p of b.peds) {
      if (!p.active || (keepOut.length && kept(p.x, p.z))) continue;
      let L = looks[p.id];
      if (!L || L.gen !== p.gen) {
        seed = 1 + Math.floor(p.rand * 2147483000);
        L = looks[p.id] = { gen: p.gen, look: pickLook(p.arch, p.kid, lookRand, L?.look) };
      }
      const pose = (poses[n] ??= {
        arch: p.arch, kid: false, x: 0, y: 0, z: 0, yaw: 0, pitch: 0, roll: 0, clipA: 'idle', tA: 0, clipB: 'idle', tB: 0, mix: 0, look: L.look,
      });
      pose.arch = p.arch;
      pose.kid = p.kid;
      pose.x = p.x;
      pose.y = p.y;
      pose.z = p.z;
      pose.yaw = p.yaw;
      pose.pitch = p.pitch;
      pose.roll = p.roll;
      pose.look = L.look;
      if (p.fade < 1) {
        pose.clipA = p.prev;
        pose.tA = p.pt;
        pose.clipB = p.clip;
        pose.tB = p.ct;
        pose.mix = p.fade;
      } else {
        pose.clipA = pose.clipB = p.clip;
        pose.tA = pose.tB = p.ct;
        pose.mix = 0;
      }
      n++;
    }
    crowd.draw(poses, n, camPos.x, camPos.z);
  }

  return {
    get drawCalls() {
      return crowd.drawCalls;
    },
    update(dt, car, live, out) {
      if (!brain) return;
      if (camera) {
        camera.updateMatrixWorld();
        projView.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
        frustum.setFromProjectionMatrix(projView);
        camPos.setFromMatrixPosition(camera.matrixWorld);
      } else camPos.set(car.x, 3, car.z);
      view.camX = camPos.x;
      view.camZ = camPos.z;
      brain.update(dt, car, traffic(), view, clock01(), live, out);
      for (const b of brain.barks) {
        // Nothing drains these yet (drainBarks has no caller): keep only the latest instead of growing forever.
        if (barks.length >= MAX_BARKS) barks.shift();
        barks.push(b);
        // barks with a topic are voiced (or given their own fallback) by the NPC voice module; the rest are sound only
        if (b.topic || hyp(b.x - car.x, b.z - car.z) > SFX_CUTOFF) continue;
        if (b.kind === 'scream') playSfxAt('bonk', b.x, b.z, 1);
        else if (b.kind === 'hey' || b.kind === 'fist' || b.kind === 'grumble' || b.kind === 'stop') playSfxAt('ped_hey', b.x, b.z, b.kind === 'hey' ? 1 : 0.7);
      }
      brain.barks.length = 0;
      draw(brain);
    },
    reset(x, z) {
      pendingReset = [x, z];
      brain?.reset(x, z, clock01());
    },
    setDensity(mul) {
      density = mul;
      brain?.setDensity(mul);
    },
    setTraffic(cars) {
      traffic = cars;
    },
    crossingClaims() {
      return brain ? brain.claims(claims) : claims;
    },
    honk(x, z, heading) {
      brain?.honk(x, z, heading);
    },
    setKeepOut(spots) {
      keepOut = spots;
    },
    headAt(id, out) {
      const p = brain?.peds[id];
      if (!p?.active) return false;
      out.x = p.x;
      out.y = p.y + (p.kid ? HEAD_TOP * KID_SCALE : HEAD_TOP);
      out.z = p.z;
      return true;
    },
    nearestAdult(x, z, maxD) {
      let best: number | null = null;
      let bestD = maxD;
      const all = brain?.peds ?? [];
      for (let i = 0; i < all.length; i++) {
        const p = all[i];
        const d = Math.hypot(p.x - x, p.z - z);
        if (p.active && !p.kid && d < bestD) [best, bestD] = [i, d];
      }
      return best;
    },
    drainBarks() {
      const copy = barks.slice();
      barks.length = 0;
      return copy;
    },
  };
}
