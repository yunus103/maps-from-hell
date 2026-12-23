import * as THREE from 'three';
import type { CarStats } from './car';
import { readLook } from './input';

const DEG = Math.PI / 180;
// Beyond this the "drift" is really a spin; don't swing the camera around with it.
const MAX_DRIFT_YAW = 70 * DEG;

// Higher and further back than a hood-hugging chase cam: the road and the traffic ahead must stay visible over the car.
export const cameraParams = {
  distance: 6.2,
  height: 2.9,
  lookHeight: 1.3,
  lookAhead: 0.22, // metres the look point leads the car per m/s, along its travel direction
  maxLookAhead: 7,
  yawFollow: 8,
  driftYawBlend: 0.5, // 0: look where the car points, 1: look where it travels
  driftLookFollow: 1.5, // how fast the camera eases into the drift angle; low = no snap at drift start
  speedShake: 0.025, // metres of camera shake at top speed
  impactShake: 0.04, // metres of camera shake per m/s of collision impact
  baseFov: 66,
  fovPerSpeed: 0.35,
  maxFovAdd: 12,
  boostFov: 4,
  fovFollow: 4,
  collisionRadius: 0.35, // metres kept between the camera and walls
  lookDistance: 8, // metres the look point sits ahead of the car along the camera's yaw; flattens the pitch
  vehicleScale: 1, // × distance and height, set per vehicle (VehicleDef.camScale)
  speedPitch: 2, // extra degrees of down-pitch at SPEED_PITCH_FULL
};

// ?cam=<preset> to compare framings in play. The default ("a") is closer and lower than the Dec 3 one ("old").
const CAMERA_PRESETS: Record<string, Partial<typeof cameraParams>> = {
  b: { distance: 5.4, height: 2.5, lookDistance: 10, baseFov: 68 }, // tighter, car fills more of the frame
  c: { distance: 6.8, height: 3.2, lookDistance: 10, baseFov: 66 }, // a touch wider than the default
  old: { distance: 7.8, height: 3.4, lookDistance: 0, speedPitch: 0, baseFov: 62, maxFovAdd: 14 },
  high: { distance: 9.5, height: 4.8, lookDistance: 20, speedPitch: 3, baseFov: 70, maxFovAdd: 10 },
};

export function useCameraPreset(name: string) {
  const preset = CAMERA_PRESETS[name];
  if (preset) Object.assign(cameraParams, preset);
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
// How fast the camera eases in front of a wall and back out once it stops blocking (1/s). Pulling in is fast but
// not instant: a pole or a trap wall flicking through the cast used to snap the view.
const CLEAR_IN_RATE = 14;
const CLEAR_RETURN_RATE = 5;
// Pulled in by a wall, the camera stops at this fraction of its distance: closer, it sat inside the car body and
// the view went black (the cabin from inside). Past this it accepts the wall instead; the see-through cone and
// back-face culling hide a wall around the camera, nothing hides the cabin.
const MIN_PULL = 0.5;
const MAX_DT = 0.1; // s; a stalled frame must not overshoot the easing
const LOOK_AHEAD_FOLLOW = 3; // 1/s
const PUNCH_DECAY = 4; // 1/s
const PUNCH_DIST = 0.35; // fraction of the distance a full punch takes away
const PUNCH_FOV = 9; // degrees
const REVERSING = -0.5;
const SPEED_PITCH_FULL = 40; // m/s // m/s of vLong below which the car counts as backing up
// Free look (mouse drag, right stick): the camera orbits the car, and after LOOK_HOLD s without look input eases back
// behind it. Yaw goes all the way round; elevation above the look pivot stays in these bounds so the camera neither
// scrapes the road nor ends up overhead.
const LOOK_HOLD = 1; // s
const LOOK_RETURN = 2.5; // 1/s
const LOOK_MIN_ELEV = 3 * DEG;
const LOOK_MAX_ELEV = 50 * DEG;

// Fraction (0..1) of the way from `from` to `to` that a ball of `radius` can travel before hitting the world.
// agents: also stop at traffic and parked cars (normally they pass through the view without moving the camera).
export type Clearance = (from: THREE.Vector3, to: THREE.Vector3, radius: number, agents: boolean) => number;

// See-through cone: city fragments between the camera and the car (tree crowns, arcades, awnings — anything the
// clearance cast lets the camera pass) are dithered away, so the camera never sits blind inside them. Walls don't
// need it: the cast keeps the camera out of them. Radius (m) at the camera end and at the car end; the cone stops
// short of the car so the road under it stays.
const CUT = { camR: 1.3, carR: 0.5, end: 0.92 };
const cutUniforms = {
  uCutTarget: { value: new THREE.Vector3() }, // the car's look pivot in view space
  uCutOn: { value: 0 },
};
// Off once the chase camera stops updating (free cam, menus with another camera).
const CUT_STALE = 200; // ms
let cutUpdated = -Infinity;
let cutWatched = false;
function watchCut() {
  const left = cutUpdated + CUT_STALE - performance.now();
  cutWatched = left > 0;
  if (cutWatched) setTimeout(watchCut, left);
  else cutUniforms.uCutOn.value = 0;
}
const CUT_VERT = 'varying vec3 vCutView;';
const CUT_FRAG = `uniform vec3 uCutTarget;
uniform float uCutOn;
varying vec3 vCutView;`;
const CUT_TEST = `if ( uCutOn > 0.5 ) {
  float cutT = clamp( dot( vCutView, uCutTarget ) / dot( uCutTarget, uCutTarget ), 0.0, 1.0 );
  float cutR = mix( ${CUT.camR.toFixed(2)}, ${CUT.carR.toFixed(2)}, cutT );
  float cutD = length( vCutView - uCutTarget * cutT );
  float cutK = smoothstep( cutR, cutR * 0.55, cutD ) * smoothstep( ${CUT.end.toFixed(2)}, ${(CUT.end - 0.12).toFixed(2)}, cutT );
  float cutN = fract( 52.9829189 * fract( dot( gl_FragCoord.xy, vec2( 0.06711056, 0.00583715 ) ) ) );
  if ( cutN < cutK ) discard;
}`;

// Adds the see-through cone to a built-in lit/unlit material, keeping any shader tweak it already has.
export function addCameraCutout(m: THREE.Material) {
  const prev = m.onBeforeCompile;
  const key = `${m.customProgramCacheKey()}|${prev.toString()}|camcut`; // keep the previous key: two hazes share one onBeforeCompile text
  m.onBeforeCompile = (shader, renderer) => {
    prev.call(m, shader, renderer);
    Object.assign(shader.uniforms, cutUniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>
${CUT_VERT}`)
      .replace('#include <project_vertex>', '#include <project_vertex>\nvCutView = mvPosition.xyz;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>
${CUT_FRAG}`)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
${CUT_TEST}`);
  };
  m.customProgramCacheKey = () => key;
  m.needsUpdate = true;
}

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
  let lookYaw = 0;
  let lookPitch = 0; // rad of extra elevation, + = higher, looking down at the car
  let lookIdle = Infinity;
  const ahead = new THREE.Vector3();
  const castFrom = new THREE.Vector3();
  const lastPos = new THREE.Vector3();
  const lastQuat = new THREE.Quaternion();
  let lastFov = cameraParams.baseFov;
  let hasLast = false;

  // Forget the easing: the next update puts the camera straight behind the car (a cut, or a bad pose).
  function snap() {
    yaw = null;
    fovNow = null;
    pull = 1;
    driftLook = 0;
    impactShake = 0;
    punch = 0;
    lookYaw = 0;
    lookPitch = 0;
    ahead.set(0, 0, 0);
  }

  function update(rawDt: number, target: THREE.Object3D, stats: CarStats, impact: number, vel: { x: number; z: number }) {
    // Negative or NaN dt overflowed the exp easing into NaN, and a NaN camera stays black for good.
    const dt = rawDt > 0 ? Math.min(rawDt, MAX_DT) : 0;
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

    const l = readLook(dt);
    lookIdle = l.held || l.yaw !== 0 || l.pitch !== 0 ? 0 : lookIdle + dt;
    lookYaw = Math.atan2(Math.sin(lookYaw + l.yaw), Math.cos(lookYaw + l.yaw));
    const elev0 = Math.atan2(p.height * p.vehicleScale - p.lookHeight, p.distance * p.vehicleScale);
    lookPitch = Math.min(Math.max(lookPitch + l.pitch, LOOK_MIN_ELEV - elev0), LOOK_MAX_ELEV - elev0);
    if (lookIdle > LOOK_HOLD) {
      const k = Math.exp(-LOOK_RETURN * dt);
      lookYaw *= k;
      lookPitch *= k;
    }
    const camYaw = yaw + lookYaw;

    punch *= Math.exp(-PUNCH_DECAY * dt);
    let dist = p.distance * p.vehicleScale * (1 - PUNCH_DIST * punch);
    let camH = p.height * p.vehicleScale * (1 - 0.3 * punch);
    if (lookPitch !== 0) {
      // Swing the camera up or down around the look pivot, same radius.
      const rise = camH - p.lookHeight;
      const r = Math.hypot(dist, rise);
      const e = Math.atan2(rise, dist) + lookPitch;
      dist = r * Math.cos(e);
      camH = p.lookHeight + r * Math.sin(e);
    }
    desired.set(
      target.position.x - Math.sin(camYaw) * dist,
      target.position.y + camH,
      target.position.z - Math.cos(camYaw) * dist,
    );
    pivot.copy(target.position).setY(target.position.y + p.lookHeight);
    // Keep the camera out of walls: cast at camera height from above the car back to where the camera wants to be.
    // At that height low boxes, kerbs, parked cars and the ground don't count; only what would really stand
    // between the camera and the car does. Backing up drives the camera into whatever is behind, so then parked
    // and moving cars block it too.
    castFrom.set(target.position.x, desired.y, target.position.z);
    const free = Math.max(clearance(castFrom, desired, p.collisionRadius, stats.vLong < REVERSING), MIN_PULL);
    pull += (free - pull) * (1 - Math.exp(-(free < pull ? CLEAR_IN_RATE : CLEAR_RETURN_RATE) * dt));
    // Pulled in along the ground only: the height stays, so the camera never drops into the car.
    camera.position.lerpVectors(castFrom, desired, pull);
    // The travel lead fades as the view turns away from the car's front; looking back, it would pull the aim
    // toward the camera.
    look.copy(pivot).addScaledVector(ahead, Math.max(Math.cos(lookYaw), 0));
    look.x += Math.sin(camYaw) * p.lookDistance;
    look.z += Math.cos(camYaw) * p.lookDistance;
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

    camera.updateMatrixWorld();
    if (!poseValid()) {
      // Something upstream (car state, dt) went NaN: hold the last good pose and restart the easing from it.
      snap();
      if (hasLast) {
        camera.position.copy(lastPos);
        camera.quaternion.copy(lastQuat);
        camera.fov = lastFov;
        camera.updateProjectionMatrix();
        camera.updateMatrixWorld();
      }
      return;
    }
    lastPos.copy(camera.position);
    lastQuat.copy(camera.quaternion);
    lastFov = camera.fov;
    hasLast = true;
    cutUniforms.uCutTarget.value.copy(pivot).applyMatrix4(camera.matrixWorldInverse);
    cutUniforms.uCutOn.value = 1;
    cutUpdated = performance.now();
    if (!cutWatched) watchCut();
  }

  function poseValid() {
    const e = camera.matrixWorld.elements;
    for (let i = 0; i < 16; i++) if (!Number.isFinite(e[i])) return false;
    return Number.isFinite(camera.fov);
  }

  return {
    update,
    snap,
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
