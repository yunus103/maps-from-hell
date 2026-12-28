import type * as THREE from 'three';
import type RAPIER from '@dimforge/rapier3d-compat';
import type { City, CityEvent } from '../game/types';
import type { YieldObstacle } from './trafficBrain';
import { worldMaterial } from '../palette';
import { createAgentMaterial } from './agentMesh';
import { createParked } from './parked';
import { createTraffic } from './traffic';
import { createPedestrians } from './pedestrians';
import { createBirds } from './birds';
import { buildStreetProps } from './streetProps';
import { LEGACY, type WorldGraph } from './roadGraph';

const BYSTANDER_M = 20; // a crowd shout (SpeakerRef 'near') is pinned on someone at most this far from its spot

// The ambient city: parked cars, traffic, pedestrians, pigeons and street props. Agent counts come from the
// QUALITY tier; every agent kind is instanced (a few draw calls each; pedestrians report theirs in drawCalls).
// `camera` keeps traffic and pedestrians from popping in or out in view; `clock01` (the shift clock) drives rush
// hours. Pedestrians see the traffic cars; traffic yields to their crossings (a frame late, which is fine).
export function createCity(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph, camera: THREE.Camera, clock01: () => number): City {
  const material = createAgentMaterial();
  const parked = createParked(scene, world, graph, material);
  const traffic = createTraffic(scene, world, graph, material, parked, camera, clock01);
  const peds = createPedestrians(scene, graph, material, camera, clock01);
  peds.setTraffic(traffic.samples);
  const yieldPool: YieldObstacle[] = [];
  const yields: YieldObstacle[] = [];
  traffic.setYields(yields);
  // The birds are a plain InstancedMesh: sharing the material with the vehicles' BatchedMesh made three switch
  // programs (getParameters + cache key) twice a frame.
  const birdMaterial = material.clone();
  birdMaterial.onBeforeCompile = material.onBeforeCompile;
  const birds = createBirds(scene, graph, birdMaterial);
  // The Blender city dresses its own streets and sanayi workshops.
  if (LEGACY) buildStreetProps(scene, world, graph);
  const events: CityEvent[] = []; // reused every frame: read it before the next update

  return {
    update(dt, car, live) {
      // Headlights glow with the street lamps (the lighting preset drives worldMaterial).
      material.emissiveIntensity = birdMaterial.emissiveIntensity = worldMaterial.emissiveIntensity;
      events.length = 0;
      yields.length = 0;
      for (const c of peds.crossingClaims()) {
        const y = (yieldPool[yields.length] ??= { edge: 0, s: 0, halfWidth: 0 });
        y.edge = c.edgeId;
        y.s = c.s;
        y.halfWidth = c.halfWidth;
        y.lat = c.lat;
        yields.push(y);
      }
      traffic.update(dt, car, live, events);
      peds.update(dt, car, live, events);
      birds.update(dt, car, live);
      return events;
    },
    setDensity(mul, jam, convoy) {
      traffic.setDensity(mul, jam, convoy);
      peds.setDensity(mul);
    },
    reset(x, z, heading) {
      traffic.reset(x, z, heading);
      peds.reset(x, z);
      birds.reset();
    },
    drainBarks: peds.drainBarks,
    speakerAt: (who, out) =>
      who.kind === 'ped' ? peds.headAt(who.id, out) : who.kind === 'car' ? traffic.driverAt(who.seed, out) : false,
    bystander(x, z) {
      const id = peds.nearestAdult(x, z, BYSTANDER_M);
      return id === null ? null : { kind: 'ped', id };
    },
    honk: peds.honk,
    setKeepOut: peds.setKeepOut,
    setCarKeepOut: traffic.setKeepOut,
  };
}
