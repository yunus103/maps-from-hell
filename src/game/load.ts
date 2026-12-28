// Heavy-package handling: extra horizontal forces after car.step() and before world.step().
// Car code, tuning and saved params stay untouched. Every force ramps to 0 while drifting so drifts feel the same,
// and the per-step Δv stays far below IMPACT_MIN so the car never reads it as a collision.
import * as THREE from 'three';
import type RAPIER from '@dimforge/rapier3d-compat';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { carParams, type CarStats } from '../car';
import { setAttachment, type CarModel } from '../carModel';
import type { DriveInput } from '../input';
import type { LoadState, PackageKind } from './types';
import { activeVehicle } from './vehicles';

const HEAVY_DRAG = 900; // N × throttle, against forward motion (slower acceleration)
const HEAVY_BRAKE_PUSH = 0.18; // × carParams.brakeForce × brake, pushing forward (longer stops)
const BRAKE_PUSH_MIN_V = 1; // m/s; below this the brake input is reverse
const HEAVY_MAX_SPEED = 30; // m/s soft top speed
const HEAVY_TOP_DRAG = 1500; // N above it
const SWING_FORCE = 1500; // N sideways at full swing (LoadState.lean): the load pulls the car out of the turn, and back after it
const SPIN_FORCE = 1500; // N, the washing machine's shake
const SPIN_HZ = 9;
const RAMP_TIME = 0.4; // s for the forces to fade out (drift, unload) or back in
// Roof crate
const CRATE = { w: 1.25, h: 0.5, d: 1.0 };
const WOBBLE_MIN_IMPACT = 2.5;
const WOBBLE_KICK = 0.12; // rad/s per m/s of impact
const WOBBLE_K = 160; // spring
const WOBBLE_D = 7; // damping
const SWING_ROLL = 0.16; // rad the crate tilts at full swing
const SPIN_ROLL = 0.03; // rad

export interface Load {
  /** The detached roof load can participate in the boot draw without changing the car's load or livery. */
  readonly preview: THREE.Group;
  setLoad(kind: PackageKind | null): void;
  step(body: RAPIER.RigidBody, stats: CarStats, input: DriveInput, dt: number): void;
  update(dt: number, impact: number, state?: LoadState): void; // state: how the load swings now (loads.ts)
}

function crateMesh(): THREE.Mesh {
  const part = (w: number, h: number, d: number, x: number, y: number, z: number, color: number) => {
    const g = new THREE.BoxGeometry(w, h, d).translate(x, y + h / 2, z);
    const c = new THREE.Color(color);
    const n = g.attributes.position.count;
    const arr = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) arr.set([c.r, c.g, c.b], i * 3);
    g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
    return g;
  };
  const { w, h, d } = CRATE;
  const geo = mergeGeometries([
    part(0.06, 0.05, d + 0.3, w / 2 - 0.1, -0.05, 0, 0x2a2a30), // roof rails
    part(0.06, 0.05, d + 0.3, -w / 2 + 0.1, -0.05, 0, 0x2a2a30),
    part(w, h, d, 0, 0, 0, 0xb5823f), // crate
    part(w - 0.08, 0.04, d + 0.02, 0, h * 0.5, 0, 0x8a5e2a), // plank line
    part(w + 0.03, h + 0.03, 0.09, 0, -0.015, d * 0.25, 0xd9702e), // orange straps
    part(w + 0.03, h + 0.03, 0.09, 0, -0.015, -d * 0.25, 0xd9702e),
  ]);
  const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.8, flatShading: true }));
  mesh.castShadow = true;
  return mesh;
}

// The crate sits on the vehicle's roof socket and, while carried, takes the roof from livery boxes and roof cosmetics.
export function createLoad(model: CarModel): Load {
  const crate = crateMesh();
  const pivot = new THREE.Group(); // rotates about the crate's base so it rocks on the roof
  pivot.add(crate);

  const q = new THREE.Quaternion();
  const fwd = new THREE.Vector3();
  const side = new THREE.Vector3();
  const impulse = { x: 0, y: 0, z: 0 };
  let heavy = false;
  let ramp = 0;
  let roll = 0;
  let rollV = 0;
  let pitch = 0;
  let pitchV = 0;
  let swing = 0; // -1..1, + = to the car's right
  let spinT = -1; // s into the spin cycle, < 0 when it is off

  function setLoad(kind: PackageKind | null) {
    heavy = kind === 'heavy';
    // Leave the taxi's light box visible in front of the rocking crate.
    const taxi = model.file === 'taxi.glb';
    pivot.position.z = taxi ? -0.18 : 0;
    crate.scale.z = taxi ? 0.8 : 1;
    setAttachment(model, 'load', 'roof', heavy ? pivot : null);
    if (!heavy) roll = rollV = pitch = pitchV = swing = 0;
    spinT = -1;
  }

  function step(body: RAPIER.RigidBody, stats: CarStats, input: DriveInput, dt: number) {
    const target = heavy && !stats.drifting ? activeVehicle().heavyLoad : 0;
    ramp = target > ramp ? Math.min(target, ramp + dt / RAMP_TIME) : Math.max(target, ramp - dt / RAMP_TIME);
    if (ramp <= 0) return;

    const v = stats.vLong;
    let f = 0; // N, + = forward
    if (v > 0) f -= HEAVY_DRAG * input.throttle;
    if (v > BRAKE_PUSH_MIN_V) f += HEAVY_BRAKE_PUSH * carParams.brakeForce * input.brake;
    if (v > HEAVY_MAX_SPEED) f -= HEAVY_TOP_DRAG;
    let out = 0; // N, + = to the right
    if (v > BRAKE_PUSH_MIN_V) out += swing * SWING_FORCE;
    if (spinT >= 0) out += Math.sin(spinT * SPIN_HZ * Math.PI * 2) * SPIN_FORCE;
    if (f === 0 && out === 0) return;

    // Horizontal only: no downforce/lift on slopes or ramps.
    const r = body.rotation();
    fwd.set(0, 0, 1).applyQuaternion(q.set(r.x, r.y, r.z, r.w));
    fwd.y = 0;
    const len = fwd.length();
    if (len < 0.5) return; // nose straight up/down (tumbling): leave it alone
    const j = (ramp * dt) / len;
    side.set(-fwd.z, 0, fwd.x); // the car's right
    impulse.x = (fwd.x * f + side.x * out) * j;
    impulse.z = (fwd.z * f + side.z * out) * j;
    body.applyImpulse(impulse, true);
  }

  function update(dt: number, impact: number, state?: LoadState) {
    if (!heavy) return;
    swing = state?.lean ?? 0;
    spinT = state?.on && state.soul === 'machine' ? Math.max(0, spinT) + dt : -1;
    if (impact >= WOBBLE_MIN_IMPACT) {
      const kick = impact * WOBBLE_KICK;
      rollV += (Math.random() < 0.5 ? -1 : 1) * kick;
      pitchV += (Math.random() * 2 - 1) * kick;
    }
    const h = Math.min(dt, 1 / 30); // keep the spring stable on long frames
    rollV += (-WOBBLE_K * roll - WOBBLE_D * rollV) * h;
    pitchV += (-WOBBLE_K * pitch - WOBBLE_D * pitchV) * h;
    roll += rollV * h;
    pitch += pitchV * h;
    const shake = spinT < 0 ? 0 : Math.sin(spinT * SPIN_HZ * Math.PI * 2) * SPIN_ROLL;
    pivot.rotation.set(pitch, 0, roll + shake + swing * SWING_ROLL);
  }

  return { preview: pivot, setLoad, step, update };
}
