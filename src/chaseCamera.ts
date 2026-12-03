import * as THREE from 'three';
import type { CarStats } from './car';

const DEG = Math.PI / 180;
// Beyond this the "drift" is really a spin; don't swing the camera around with it.
const MAX_DRIFT_YAW = 70 * DEG;

// Higher and further back than a hood-hugging chase cam: the road and the traffic ahead must stay visible over the car.
export const cameraParams = {
  distance: 7.8,
  height: 3.4,
  lookHeight: 1.3,
  distPerSpeed: 0.05,
  lookAhead: 0.22, // metres the look point leads the car per m/s, along its travel direction
  maxLookAhead: 7,
  yawFollow: 5,
  driftYawBlend: 0.5, // 0: look where the car points, 1: look where it travels
  driftLookFollow: 1.5, // how fast the camera eases into the drift angle; low = no snap at drift start
  speedShake: 0.025, // metres of camera shake at top speed
  impactShake: 0.04, // metres of camera shake per m/s of collision impact
  baseFov: 62,
  fovPerSpeed: 0.35,
  maxFovAdd: 14,
  boostFov: 4,
  fovFollow: 4,
  collisionRadius: 0.35, // metres kept between the camera and walls
  lookDistance: 0, // metres the look point sits ahead of the car along the camera's yaw; flattens the pitch
  speedPitch: 0, // extra degrees of down-pitch at SPEED_PITCH_FULL
};

// ?cam=high: a taller, flatter, wider framing to compare against the default (~-7 deg pitch instead of ~-15).
export function useHighCamera() {
  Object.assign(cameraParams, { distance: 9.5, height: 4.8, lookDistance: 20, speedPitch: 3, baseFov: 70, maxFovAdd: 10 });
}

const fwd = new THREE.Vector3();
const look = new THREE.Vector3();
const pivot = new THREE.Vector3();
const desired = new THREE.Vector3();
// Speed (m/s) where shake starts and where it is full.
const SHAKE_FROM = 20;
const SHAKE_FULL = 42;
const IMPACT_SHAKE_MAX = 0.6;
const IMPACT_SHAKE_DECAY = 6; // 1/s
// How fast the camera eases back out after a wall stops blocking it (1/s); pulling in is instant.
const CLEAR_RETURN_RATE = 8;
const LOOK_AHEAD_FOLLOW = 3; // 1/s
const PUNCH_DECAY = 4; // 1/s
const PUNCH_DIST = 0.35; // fraction of the distance a full punch takes away
const PUNCH_FOV = 9; // degrees
const REVERSING = -0.5;
const SPEED_PITCH_FULL = 40; // m/s // m/s of vLong below which the car counts as backing up

// Fraction (0..1) of the way from `from` to `to` that a ball of `radius` can travel before hitting the world.
// agents: also stop at traffic and parked cars (normally they pass through the view without moving the camera).
export type Clearance = (from: THREE.Vector3, to: THREE.Vector3, radius: number, agents: boolean) => number;

function dampAngle(from: number, to: number, rate: number, dt: number): number {
  const diff = Math.atan2(Math.sin(to - from), Math.cos(to - from));
  return from + diff * (1 - Math.exp(-rate * dt));
}

export function createChaseCamera(camera: THREE.PerspectiveCamera, clearance: Clearance) {
  let yaw: number | null = null;
  let pull = 1;
  let driftLook = 0;
  let time = 0;
  let impactShake = 0;
  let punch = 0;
  let fovNow: number | null = null;
  const ahead = new THREE.Vector3();

  function update(dt: number, target: THREE.Object3D, stats: CarStats, impact: number, vel: { x: number; z: number }) {
    const p = cameraParams;
    fwd.set(0, 0, 1).applyQuaternion(target.quaternion);
    const heading = Math.atan2(fwd.x, fwd.z);
    const drift = stats.vLong > 0 ? Math.min(Math.max(stats.beta, -MAX_DRIFT_YAW), MAX_DRIFT_YAW) : 0;
    driftLook += (drift - driftLook) * (1 - Math.exp(-p.driftLookFollow * dt));
    const targetYaw = heading + p.driftYawBlend * driftLook;
    yaw = yaw === null ? targetYaw : dampAngle(yaw, targetYaw, p.yawFollow, dt);

    // Lead the look point along the velocity (forward only), so the view opens up toward where the car is going.
    const lead = stats.vLong > 0 ? Math.min(stats.speed * p.lookAhead, p.maxLookAhead) / Math.max(stats.speed, 1e-3) : 0;
    ahead.lerp(desired.set(vel.x * lead, 0, vel.z * lead), 1 - Math.exp(-LOOK_AHEAD_FOLLOW * dt));

    punch *= Math.exp(-PUNCH_DECAY * dt);
    const dist = (p.distance + stats.speed * p.distPerSpeed) * (1 - PUNCH_DIST * punch);
    desired.set(
      target.position.x - Math.sin(yaw) * dist,
      target.position.y + p.height * (1 - 0.3 * punch),
      target.position.z - Math.cos(yaw) * dist,
    );
    pivot.copy(target.position).setY(target.position.y + p.lookHeight);
    // Keep the camera out of walls: cast from the car back to where the camera wants to be. Backing up drives the
    // camera into whatever is behind, so then parked and moving cars block it too.
    const free = clearance(pivot, desired, p.collisionRadius, stats.vLong < REVERSING);
    pull = free < pull ? free : pull + (free - pull) * (1 - Math.exp(-CLEAR_RETURN_RATE * dt));
    camera.position.lerpVectors(pivot, desired, pull);
    look.copy(pivot).add(ahead);
    look.x += Math.sin(yaw) * p.lookDistance;
    look.z += Math.cos(yaw) * p.lookDistance;
    const run = Math.hypot(look.x - camera.position.x, look.z - camera.position.z);
    look.y -= run * Math.tan(p.speedPitch * DEG * Math.min(stats.speed / SPEED_PITCH_FULL, 1));
    camera.lookAt(look);

    // Two detuned sines read as road buzz without the jitter of random noise.
    time += dt;
    const shake = p.speedShake * Math.min(Math.max((stats.speed - SHAKE_FROM) / (SHAKE_FULL - SHAKE_FROM), 0), 1);
    camera.position.x += shake * Math.sin(time * 37.1) * Math.cos(time * 23.3);
    camera.position.y += shake * Math.sin(time * 29.7 + 1.3);
    impactShake = Math.max(impactShake * Math.exp(-IMPACT_SHAKE_DECAY * dt), Math.min(impact * p.impactShake, IMPACT_SHAKE_MAX));
    camera.position.x += impactShake * Math.sin(time * 61.3);
    camera.position.y += impactShake * Math.sin(time * 53.9 + 0.7);

    const fov = p.baseFov + Math.min(stats.speed * p.fovPerSpeed, p.maxFovAdd) + (stats.boosting ? p.boostFov : 0);
    fovNow = fovNow === null ? fov : fovNow + (fov - fovNow) * (1 - Math.exp(-p.fovFollow * dt));
    // The punch bypasses the easing so it lands on the frame it is called.
    camera.fov = fovNow - PUNCH_FOV * punch;
    camera.updateProjectionMatrix();
  }

  return {
    update,
    // Extra shake in metres, on top of the impact-driven one.
    kick(metres: number) {
      impactShake = Math.min(Math.max(impactShake, metres), IMPACT_SHAKE_MAX);
    },
    // 0..1: a quick push-in toward the car that eases back out.
    punch(amount: number) {
      punch = Math.max(punch, Math.min(amount, 1));
    },
  };
}
