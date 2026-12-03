import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import type { CarSample, CityEvent, RoadGraph } from '../game/types';
import { QUALITY, MOBILE } from '../quality';
import { worldMaterial } from '../palette';
import { playSfx } from '../sfx';
import { AGENT_GROUPS, DOLMUS, SEDAN, createInstanced, dolmusGeometry, isTaxiSlot, sedanGeometry, trafficLamps } from './agentMesh';
import type { Parked } from './parked';
import { createTrafficBrain, type TCar, type TrafficView } from './trafficBrain';

// Draws the ambient traffic (trafficBrain.ts decides everything) and owns its Rapier bodies: kinematic while
// driving, dynamic for a few seconds after a hard hit so the car gets knocked around. Blinkers, hazards and
// brake lights are one extra InstancedMesh of small unlit lamp boxes, four per car.

const POOL_MUL = 1.6; // pool = ceil(QUALITY.traffic × this): Live Traffic, rush hour and busy districts add cars
const DOLMUS_COUNT = MOBILE ? 1 : 2;
const VIEW_FAR = 320; // m: past the fog's far end nothing shows
const HORN_RANGE = 50;
const MASS = { car: 900, dolmus: 1800 }; // kg; the player is 1200, so a hard hit shoves a car, not a wall
const KNOCK_DAMPING = { linear: 0.8, angular: 2 };
const BLINK_PERIOD = 0.66;
const BLINK_ON = 0.36;
const LAMP_SIZE = [0.3, 0.15, 0.05];
// Lamp colours (linear, > 1 blooms) scaled like the player's lenses: base + glow × per-glow.
const AMBER = new THREE.Color(1, 0.5, 0.08);
const RED = new THREE.Color(1, 0.1, 0.06);
const WHITE = new THREE.Color(1, 0.95, 0.85); // reversing
const AMBER_K = 2;
const BRAKE_K = 1.9;
const TAIL_K = 0.6; // tail lights at night, not braking
const REVERSE_K = 1.6;
const PER_GLOW = 0.35;
const COLORS = [0xf2f2f2, 0xb8bcc2, 0x4a4e55, 0x26282c, 0xb3302b, 0x2f5d9a, 0xf2c12e, 0xf2c12e, 0x2f5a44, 0xd8c7a0];

export interface Traffic {
  update(dt: number, car: CarSample, live: boolean, out: CityEvent[]): void;
  setDensity(mul: number): void;
  reset(x: number, z: number): void;
}

export function createTraffic(
  scene: THREE.Scene, world: RAPIER.World, graph: RoadGraph, material: THREE.Material, parked: Parked,
  camera: THREE.Camera, clock01: () => number,
): Traffic {
  const pool = Math.ceil(QUALITY.traffic * POOL_MUL);
  const carCount = pool - DOLMUS_COUNT;
  const brain = createTrafficBrain(graph, {
    cars: carCount,
    dolmus: DOLMUS_COUNT,
    base: QUALITY.traffic,
    carDims: SEDAN,
    dolmusDims: DOLMUS,
    isTaxi: isTaxiSlot,
    curbFree: parked.curbFree,
  });
  const sedans = createInstanced(sedanGeometry(true), material, carCount, true);
  const dolmuses = createInstanced(dolmusGeometry(), material, DOLMUS_COUNT, true);
  const lamps = new THREE.InstancedMesh(new THREE.BoxGeometry(...LAMP_SIZE), new THREE.MeshBasicMaterial(), pool * 4);
  lamps.frustumCulled = false;
  lamps.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  lamps.setColorAt(0, AMBER);
  scene.add(sedans, dolmuses, lamps);

  const hidden = new THREE.Matrix4().makeScale(0, 0, 0);
  const m = new THREE.Matrix4();
  const lm = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  const euler = new THREE.Euler(0, 0, 0, 'YXZ');
  const color = new THREE.Color();
  const vec = { x: 0, y: 0, z: 0 };
  const zero = { x: 0, y: 0, z: 0 };

  const bodies = brain.cars.map((c) => {
    const dims = c.kind === 'dolmus' ? DOLMUS : SEDAN;
    const body = world.createRigidBody(
      RAPIER.RigidBodyDesc.kinematicPositionBased()
        .setTranslation(0, -50, 0)
        .setLinearDamping(KNOCK_DAMPING.linear)
        .setAngularDamping(KNOCK_DAMPING.angular),
    );
    world.createCollider(
      RAPIER.ColliderDesc.cuboid(dims.halfW, dims.halfH, dims.halfL)
        .setTranslation(0, dims.halfH, 0)
        .setFriction(0.2)
        .setDensity(MASS[c.kind] / (8 * dims.halfW * dims.halfH * dims.halfL))
        .setCollisionGroups(AGENT_GROUPS),
      body,
    );
    body.setEnabled(false);
    return body;
  });
  const shown = brain.cars.map(() => -1); // gen on screen, −1 = hidden
  const dynamic = brain.cars.map(() => false);
  const meshOf = (c: TCar) => (c.kind === 'dolmus' ? dolmuses : sedans);
  for (const c of brain.cars) meshOf(c).setMatrixAt(c.slot, hidden);
  for (let i = 0; i < pool * 4; i++) lamps.setMatrixAt(i, hidden);

  // Camera frustum, refreshed each update from the last rendered camera.
  const frustum = new THREE.Frustum();
  const projView = new THREE.Matrix4();
  const sphere = new THREE.Sphere();
  const camPos = new THREE.Vector3();
  const view: TrafficView = {
    visible(x, y, z, r) {
      if (camPos.distanceToSquared(sphere.center.set(x, y, z)) > (VIEW_FAR + r) ** 2) return false;
      sphere.radius = r;
      return frustum.intersectsSphere(sphere);
    },
  };

  function toKinematic(i: number) {
    bodies[i].setBodyType(RAPIER.RigidBodyType.KinematicPositionBased, true);
    bodies[i].setLinvel(zero, false);
    bodies[i].setAngvel(zero, false);
    dynamic[i] = false;
  }

  function lamp(index: number, on: boolean, col: THREE.Color, k: number, x: number, y: number, z: number) {
    if (!on) return lamps.setMatrixAt(index, hidden);
    lm.makeTranslation(x, y, z).premultiply(m);
    lamps.setMatrixAt(index, lm);
    lamps.setColorAt(index, color.copy(col).multiplyScalar(k));
  }

  let time = 0;
  const horns: { x: number; z: number }[] = [];

  function sync() {
    const glow = worldMaterial.emissiveIntensity;
    const blinkOn = time % BLINK_PERIOD < BLINK_ON;
    for (const c of brain.cars) {
      const i = c.id;
      const body = bodies[i];
      const mesh = meshOf(c);
      if (!c.active) {
        if (shown[i] >= 0) {
          if (dynamic[i]) toKinematic(i);
          body.setEnabled(false);
          mesh.setMatrixAt(c.slot, hidden);
          for (let k = 0; k < 4; k++) lamps.setMatrixAt(i * 4 + k, hidden);
          shown[i] = -1;
        }
        continue;
      }
      const knocked = c.mode !== 'drive';
      if (shown[i] !== c.gen) {
        shown[i] = c.gen;
        if (dynamic[i]) toKinematic(i);
        body.setEnabled(true);
        vec.x = c.x;
        vec.y = c.y;
        vec.z = c.z;
        body.setTranslation(vec, true);
        if (c.kind === 'car') {
          mesh.setColorAt(c.slot, color.setHex(COLORS[Math.floor(Math.random() * COLORS.length)]));
          mesh.instanceColor!.needsUpdate = true;
        }
      }
      if (knocked && !dynamic[i]) {
        dynamic[i] = true;
        body.setBodyType(RAPIER.RigidBodyType.Dynamic, true);
        body.setLinvel({ x: c.kvx, y: c.kvy, z: c.kvz }, true);
        body.setAngvel({ x: 0, y: c.kspin, z: 0 }, true);
      } else if (!knocked && dynamic[i]) toKinematic(i);

      if (dynamic[i]) {
        const t = body.translation();
        const r = body.rotation();
        m.makeRotationFromQuaternion(q.set(r.x, r.y, r.z, r.w)).setPosition(t.x, t.y, t.z);
      } else {
        euler.set(-c.pitch, c.heading, 0);
        q.setFromEuler(euler);
        vec.x = c.x;
        vec.y = c.y;
        vec.z = c.z;
        body.setNextKinematicTranslation(vec);
        body.setNextKinematicRotation(q);
        m.makeRotationFromQuaternion(q).setPosition(c.x, c.y, c.z);
      }
      mesh.setMatrixAt(c.slot, m);

      // Lamps: [front left, front right, rear left, rear right]; left of a car facing +Z is +X.
      const L = trafficLamps(c.kind, c.slot);
      const left = blinkOn && (c.blink === 1 || c.blink === 3);
      const right = blinkOn && (c.blink === 2 || c.blink === 3);
      const g = 1 + glow * PER_GLOW;
      const tail = c.backT > 0 ? REVERSE_K * g : c.braking ? BRAKE_K * g : glow > 0.05 ? TAIL_K * g : 0;
      const rear = c.backT > 0 ? WHITE : RED;
      lamp(i * 4, left, AMBER, AMBER_K * g, L.x, L.y, L.z);
      lamp(i * 4 + 1, right, AMBER, AMBER_K * g, -L.x, L.y, L.z);
      lamp(i * 4 + 2, left || tail > 0, left ? AMBER : rear, left ? AMBER_K * g : tail, L.x, L.y, -L.z);
      lamp(i * 4 + 3, right || tail > 0, right ? AMBER : rear, right ? AMBER_K * g : tail, -L.x, L.y, -L.z);
    }
    sedans.instanceMatrix.needsUpdate = true;
    dolmuses.instanceMatrix.needsUpdate = true;
    lamps.instanceMatrix.needsUpdate = true;
    lamps.instanceColor!.needsUpdate = true;
  }

  return {
    update(dt, car, live, out) {
      time += dt;
      // Knocked cars: the physics pose is the truth.
      for (const c of brain.cars) {
        if (!c.active || !dynamic[c.id]) continue;
        const b = bodies[c.id];
        const t = b.translation();
        const r = b.rotation();
        const v = b.linvel();
        const fx = 2 * (r.x * r.z + r.w * r.y);
        const fz = 1 - 2 * (r.x * r.x + r.y * r.y);
        const upY = 1 - 2 * (r.x * r.x + r.z * r.z);
        brain.knockedPose(c, t.x, t.y, t.z, Math.atan2(fx, fz), Math.hypot(v.x, v.z), upY > 0.6);
      }
      camera.updateMatrixWorld();
      projView.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(projView);
      camPos.setFromMatrixPosition(camera.matrixWorld);
      horns.length = 0;
      brain.update(dt, car, view, clock01(), live, out, horns);
      if (live) {
        for (const h of horns) {
          const gain = 1 - Math.hypot(h.x - car.x, h.z - car.z) / HORN_RANGE;
          if (gain > 0) playSfx('horn', gain);
        }
      }
      sync();
    },
    setDensity(mul) {
      brain.setDensity(mul);
      sync();
    },
    reset(x, z) {
      brain.reset(x, z);
      sync();
    },
  };
}
