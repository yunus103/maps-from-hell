import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import type { DriveInput } from './input';
import { lateralGrip } from './tire';
import { settings } from './settings';
import { PLAYER_SOLID } from './world/agentMesh';
import { CAR_DIMS, WHEEL_LAYOUT, WHEEL_TRAVEL, createCarModel, modelParams, type CarModel } from './carModel';

const DEG = Math.PI / 180;
// Suspension top mount height in chassis space (chassis origin = ground at design ride height).
const HARDPOINT_Y = 0.7;
// Collision box (centre y in chassis space); also used for the inertia estimate.
const BOX = { w: CAR_DIMS.W, h: 0.9, l: CAR_DIMS.L, y: 0.85 };
// Force-like params scale with a vehicle's massScale, so a lighter or heavier body keeps the tuned sedan's balance.
const MASS_KEYS: CarParamKey[] = ['mass', 'springK', 'damperC', 'engineForce', 'brakeForce', 'reverseForce', 'handbrakeForce'];
// How long after a handbrake pull a slide still counts as an intended drift.
const HANDBRAKE_WINDOW = 0.6;
const SPAWN_Y = 1;
const PLACE_PROBE = 60; // m: place() looks for the ground from this high down
const PLACE_GROUPS = 0xffff0001;
const PLACE_MAX_SURFACES = 8;
const SPAWN_LIFT = 0.15; // m
const SPAWN_AHEAD = 8; // m of road ahead a reset spot is checked for
const SPAWN_CAM_R = 0.4; // m, open air the chase camera needs at a reset spot
const spawnQuat = new THREE.Quaternion();
const spawnAxis = new THREE.Vector3(0, 1, 0);
const BEACHED_TIME = 2; // s
// Flipped: the car's up axis this far from vertical (y below FLIP_UP, ~66°), moving slower than FLIP_STILL m/s.
const FLIP_TIME = 2; // s
const FLIP_UP = 0.4;
const FLIP_STILL = 1.5;
// Automatic 5-speed box: each gear's top speed as a fraction of maxSpeed (the last is the limiter).
const GEAR_TOPS = [0.22, 0.38, 0.55, 0.75, 1];
const UPSHIFT_AT = 0.97; // fraction of the gear's top speed
const DOWNSHIFT_AT = 0.7; // fraction of the lower gear's top speed
const IDLE_RPM = 0.2;
// Single-speed (electric) drive: full force up to EV_BASE of maxSpeed, then constant power (force ∝ 1/speed), plus a
// launch surge that is EV_LAUNCH extra at standstill and gone by EV_BASE. Top speed stays maxSpeed.
const EV_BASE = 0.4;
const EV_LAUNCH = 0.5;
// Above this yaw rate (rad/s) a slide past 90° (a donut) still counts as a drift.
const DONUT_YAW_RATE = 1.5;
// Velocity change (m/s) in one physics step, beyond gravity, that counts as a hit.
const IMPACT_MIN = 2;
// Hits on fixed boxes count at a fraction of their velocity change, by size: small street furniture (café chairs,
// pots, bollards, posts) barely hurts, plaza furniture (benches, planters: low and up to 2 m across) half;
// buildings, walls, vehicles and big props count in full.
const SMALL_PROP_HALF = 0.6; // m, max half-footprint
const SOFT_HIT = 0.2;
// No height test: the city's prop colliders are all 3 m tall posts (cityMap POST_HEIGHT), whatever the prop.
// Vehicles, kiosks and containers are wider than this, buildings aren't boxes.
const MID_PROP_HALF = 1.0; // m, max half-footprint
const MID_HIT = 0.5;
// Rounded collider corners (m): a square nose snagged on poles and parked-car corners; a round one slides off.
const BOX_ROUND = 0.22;
// Anti-wedge: pedal held this long while barely moving pops the car loose.
const STUCK_TIME = 1.5; // s
const STUCK_SPEED = 0.8; // m/s
const UNSTICK_PUSH = 2.6; // m/s away from the obstacle
const UNSTICK_LIFT = 1.2; // m/s up, to unhook from curbs and bumpers
const UNSTICK_YAW = 1.4; // rad/s
// A two-wheeler shows this share of its steering: the GLB's fork stays put, and the tyre goes through its leg past 8 degrees.
const FORK_STEER = 0.28;
const HOLD_SPEED = 1; // m/s
const HOLD_DECEL = 2; // m/s², holds slopes up to ~11°
const SLIP_READ_SPEED = 0.3; // m/s
const SNAPSHOT_SPEED = 1.5; // m/s
// ESP (grip assist, settings.esp): no power-over or automatic drifts, a planted rear, tyres that keep most of their
// grip past the peak, firmer counter-steer, and braking that doesn't unload the rear. A handbrake pull drops all of it
// for the handbrake window, so a drift is still one deliberate input away.
const ESP_REAR_GRIP = 0.35; // extra rear grip multiplier outside a drift
const ESP_SLIDE_GRIP = 0.97;
const ESP_ASSIST = 0.9;
const ESP_DRIFT_MAX_DEG = 30; // ESP's spin guard: lower angle cap, and it stays on at low speed (no handbrake spin-outs)
const ESP_BRAKE_LAT = 0.3; // share of rear braking that eats lateral grip (friction circle); trail-braking kicked the tail out

export const carParams = {
  mass: 1200,
  comHeight: 0.55,
  yawInertia: 2.14, // multiplier on the box inertia around Y
  extraGravity: 6.3,
  angularDamping: 0.3,
  rollReduce: 0.5, // 0: tire forces at the contact patch, 1: at CoM height (no roll torque)

  restLength: 0.35,
  springK: 38000,
  damperC: 3500,

  frontGrip: 1.15,
  rearGrip: 1.0,
  peakSlipDeg: 8,
  falloffDeg: 13,
  slideGrip: 0.84,
  handbrakeGrip: 0.45,

  engineForce: 6000, // first-gear force; higher gears get less (gearSpread)
  maxSpeed: 45,
  gearSpread: 1.15, // force ratio between neighbouring gears
  shiftTime: 0.15, // seconds without drive during an upshift
  driftPower: 1.2, // drive force in a drift as a multiple of engineForce, independent of gear
  driftRampTime: 0.4, // seconds to blend drift power/assists in and out, so drift start and end don't jolt
  brakeForce: 12000,
  reverseForce: 4000,
  maxReverse: 10,
  rollResistance: 8,
  handbrakeForce: 4000,

  maxSteerDeg: 35,
  highSpeedSteer: 0.4, // steer limit fraction at steerFalloffSpeed
  steerFalloffSpeed: 30,

  driftAssist: 0.55,
  assistStartDeg: 6,

  // Drift state: entered above driftEnterDeg with intent (handbrake or low-speed power-over),
  // or above driftAutoEnterDeg regardless; left after driftExitTime below driftExitDeg.
  driftEnterDeg: 12,
  driftAutoEnterDeg: 25,
  driftExitDeg: 6,
  driftExitTime: 0.35,
  driftMinSpeed: 5,
  driftGripLift: 1.15, // rear grip multiplier in a drift with no throttle
  driftGripThrottle: 0.9, // ... and at full throttle: throttle holds the angle
  driftMaxDeg: 42, // past this the rear regains grip so the car doesn't spin
  spinGuardGrip: 2.3,
  spinGuardSpeed: 15, // m/s; the guard fades out below this (off under half) so low-speed donuts work
  driftSpeedKeep: 0.2, // fraction of slide drag given back as thrust while on throttle
  driftSteerYaw: 1.5, // rad/s² of yaw from steering input while drifting
  powerOversteer: 0.5, // rear grip lost to full throttle + full steer outside a drift
  powerOversteerMaxSpeed: 20, // m/s; power-over fades out above this, so fast grip corners stay grippy
  highSpeedStability: 0.3, // extra rear grip outside a drift, ramping in over 15 m/s above powerOversteerMaxSpeed

  // A drift longer than boostMinTime ends in a boost: flames, pops and a wider FOV for boostDuration, no push
  // (a shove from behind read as being rear-ended).
  boostMinTime: 1.2,
  boostDuration: 1,

  airLevel: 20, // 1/s²: how hard the car rights itself while all wheels are off the ground
};

export type CarParamKey = keyof typeof carParams;

// Per-vehicle physics on top of the tuned carParams: multipliers, plus a body/collider scale (x width, y height, z length).
export type VehicleSpec = {
  massScale: number;
  tune: Partial<Record<CarParamKey, number>>;
  scale: { x: number; y: number; z: number };
  singleSpeed?: boolean; // electric: no gearbox, no shift cuts
};
const SEDAN_SPEC: VehicleSpec = { massScale: 1, tune: {}, scale: { x: 1, y: 1, z: 1 } };

export type CarStats = {
  speed: number;
  vLong: number;
  beta: number; // body slip angle, + = sliding toward the car's left
  frontSlip: number;
  rearSlip: number;
  drifting: boolean;
  driftTime: number;
  boosting: boolean;
  gear: number;
  rpm: number; // 0..1, idle to redline
  impact: number; // m/s of velocity change from a collision in the last step (× SOFT_HIT on small props), 0 if none
};

type Wheel = {
  local: THREE.Vector3;
  front: boolean;
  compression: number;
  susp: number;
  steer: number;
  spin: number;
  slip: number; // rad
  grounded: boolean;
};

const pos = new THREE.Vector3();
const quat = new THREE.Quaternion();
const up = new THREE.Vector3();
const down = new THREE.Vector3();
const fwd = new THREE.Vector3();
const left = new THREE.Vector3();
const com = new THREE.Vector3();
const hp = new THREE.Vector3();
const contact = new THREE.Vector3();
const point = new THREE.Vector3();
const wFwd = new THREE.Vector3();
const linV = new THREE.Vector3();
const angV = new THREE.Vector3();
const comV = new THREE.Vector3();
const wLeft = new THREE.Vector3();
const vec = new THREE.Vector3();
const force = new THREE.Vector3();
const velDir = new THREE.Vector3();

const clamp01 = (x: number) => Math.min(Math.max(x, 0), 1);

function propHardness(c: RAPIER.Collider): number {
  const body = c.parent();
  if ((body && !body.isFixed()) || c.shapeType() !== RAPIER.ShapeType.Cuboid) return 1;
  const h = c.halfExtents();
  if (!h) return 1;
  const foot = Math.max(h.x, h.z);
  if (foot < SMALL_PROP_HALF) return SOFT_HIT;
  return foot <= MID_PROP_HALF ? MID_HIT : 1;
}

export class Car {
  readonly model: CarModel;
  readonly stats: CarStats = {
    speed: 0,
    vLong: 0,
    beta: 0,
    frontSlip: 0,
    rearSlip: 0,
    drifting: false,
    driftTime: 0,
    boosting: false,
    gear: 1,
    rpm: IDLE_RPM,
    impact: 0,
  };
  readonly body: RAPIER.RigidBody;
  // carParams with the active vehicle's multipliers applied; physics reads only this.
  readonly params = { ...carParams };
  private spec = SEDAN_SPEC;
  private collider: RAPIER.Collider;
  private readonly world: RAPIER.World;
  private readonly wheels: Wheel[];
  private readonly ray = new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: -1, z: 0 });
  private readonly prevPos = new THREE.Vector3(0, SPAWN_Y, 0);
  private readonly prevQuat = new THREE.Quaternion();
  private readonly lastVel = new THREE.Vector3();
  private ploughed = 0; // m/s of impact the next step reports for plough()
  private yawInertia = 1;
  private sag = 0; // m, static spring sag the visual body is raised by
  private handbrakeWindow = 0;
  private beachedTime = 0;
  private flippedTime = 0;
  private straightTime = 0;
  private boostTime = 0;
  private shiftTimer = 0;
  private driftRamp = 0; // 0..1, eases drift-only forces in and out
  private stuckTime = 0;

  constructor(world: RAPIER.World, scene: THREE.Scene) {
    this.world = world;
    this.body = world.createRigidBody(
      RAPIER.RigidBodyDesc.dynamic().setTranslation(0, SPAWN_Y, 0).setCcdEnabled(true).setCanSleep(false),
    );
    this.collider = this.createCollider();
    this.wheels = WHEEL_LAYOUT.map(({ x, z, front }) => ({
      local: new THREE.Vector3(x, HARDPOINT_Y, z),
      front,
      compression: 0,
      susp: carParams.restLength,
      steer: 0,
      spin: 0,
      slip: 0,
      grounded: false,
    }));
    this.model = createCarModel();
    scene.add(this.model.group);
    this.applyParams();
  }

  private box() {
    const { x, y, z } = this.spec.scale;
    return { w: BOX.w * x, h: BOX.h * y, l: BOX.l * z, y: BOX.y * y };
  }

  private createCollider(): RAPIER.Collider {
    const b = this.box();
    // Density 0: mass and inertia come only from applyParams.
    return this.world.createCollider(
      RAPIER.ColliderDesc.roundCuboid(b.w / 2 - BOX_ROUND, b.h / 2 - BOX_ROUND, b.l / 2 - BOX_ROUND, BOX_ROUND)
        .setTranslation(0, b.y, 0)
        .setDensity(0)
        // Near-zero friction so a scraping body slides instead of snagging; restitution makes hits bounce.
        .setFriction(0.05)
        .setRestitution(0.4)
        .setRestitutionCombineRule(RAPIER.CoefficientCombineRule.Max)
        .setSolverGroups(PLAYER_SOLID),
      this.body,
    );
  }

  // Swaps the vehicle: physics multipliers, collider and wheel track; the model scales to match.
  setVehicle(spec: VehicleSpec) {
    this.spec = spec;
    this.world.removeCollider(this.collider, false);
    this.collider = this.createCollider();
    this.wheels.forEach((w, i) => w.local.set(WHEEL_LAYOUT[i].x * spec.scale.x, HARDPOINT_Y, WHEEL_LAYOUT[i].z * spec.scale.z));
    const { x, y, z } = spec.scale;
    this.model.group.scale.set(x, y, z);
    this.applyParams();
  }

  applyParams() {
    const p = this.params;
    for (const k of Object.keys(carParams) as CarParamKey[]) {
      p[k] = carParams[k] * (MASS_KEYS.includes(k) ? this.spec.massScale : 1) * (this.spec.tune[k] ?? 1);
    }
    const m = p.mass;
    const { w, h, l } = this.box();
    this.yawInertia = (m / 12) * (w * w + l * l) * p.yawInertia;
    this.body.setAdditionalMassProperties(
      m,
      { x: 0, y: p.comHeight, z: 0 },
      { x: (m / 12) * (h * h + l * l), y: this.yawInertia, z: (m / 12) * (w * w + h * h) },
      { x: 0, y: 0, z: 0, w: 1 },
      true,
    );
    this.body.setAngularDamping(p.angularDamping);
    this.model.paint.color.set(modelParams.paint);
    // The springs settle the body below its design height (the road ends up ~10 cm above the origin), so the model is
    // raised by that static sag; otherwise low bumpers and exhausts sit in the road. Handling is untouched.
    this.sag = HARDPOINT_Y - p.restLength + (p.mass * (9.81 + p.extraGravity)) / (4 * p.springK) - CAR_DIMS.wheelR;
    this.model.body.position.y = this.sag;
  }

  // Places the car upright at (x, z) facing `heading` (radians, 0 = +Z), at rest.
  place(x: number, z: number, heading: number, refY?: number) {
    quat.setFromAxisAngle(up.set(0, 1, 0), heading);
    const y = this.groundBelow(x, z, refY) + SPAWN_Y;
    this.body.setTranslation({ x, y, z }, true);
    this.body.setRotation(quat, true);
    this.body.setLinvel({ x: 0, y: 0, z: 0 }, true);
    this.body.setAngvel({ x: 0, y: 0, z: 0 }, true);
    this.prevPos.set(x, y, z);
    this.prevQuat.copy(quat);
    this.stats.drifting = false;
    this.stats.driftTime = 0;
    this.boostTime = 0;
    this.driftRamp = 0;
    this.lastVel.set(0, 0, 0);
    this.ploughed = 0;
    this.stats.gear = 1;
    this.stuckTime = 0;
    this.beachedTime = 0;
    this.flippedTime = 0;
    for (const w of this.wheels) w.compression = 0;
  }

  // Ground height at (x, z). With refY (the height the car was driving at), the upward-facing surface on the vertical
  // line closest to it: the road, not a roof, awning or arcade over it. The first hit from above had put a reset car
  // on the mosque roof, or beached on a canopy with its wheels in the air. Without refY, the topmost surface.
  // Only main-group colliders count (no street furniture or parked cars).
  private groundBelow(x: number, z: number, refY?: number): number {
    let top = PLACE_PROBE;
    let ground: number | null = null;
    for (let i = 0; i < PLACE_MAX_SURFACES; i++) {
      this.ray.origin = { x, y: top, z };
      this.ray.dir = { x: 0, y: -1, z: 0 };
      const hit = this.world.castRayAndGetNormal(this.ray, top + PLACE_PROBE, false, RAPIER.QueryFilterFlags.EXCLUDE_DYNAMIC, PLACE_GROUPS);
      if (!hit) break;
      const y = top - hit.timeOfImpact;
      if (hit.normal.y > 0.5) {
        if (refY === undefined) return y;
        if (ground === null || Math.abs(y - refY) < Math.abs(ground - refY)) ground = y;
      }
      top = y - 0.05;
    }
    return ground ?? 0;
  }

  // Whether the car would rest at (x, z) facing `heading` without any static collider inside its box (bollards,
  // planters, walls, a road drawn through a building), how much open road it has ahead (m, up to SPAWN_AHEAD), and
  // whether a chase camera `cam.back` m behind and `cam.up` m above the ground has open air and a clear line to the car.
  spawnCheck(
    x: number, z: number, heading: number, refY: number | undefined, cam: { back: number; up: number },
  ): { fits: boolean; ahead: number; camClear: boolean } {
    const ground = this.groundBelow(x, z, refY);
    const b = this.box();
    const flags = RAPIER.QueryFilterFlags.EXCLUDE_DYNAMIC | RAPIER.QueryFilterFlags.EXCLUDE_SENSORS;
    spawnQuat.setFromAxisAngle(spawnAxis, heading);
    const rot = { x: spawnQuat.x, y: spawnQuat.y, z: spawnQuat.z, w: spawnQuat.w };
    // Lifted SPAWN_LIFT so the road itself (slopes, cobbles) doesn't count as an overlap.
    const shape = new RAPIER.Cuboid(b.w / 2, b.h / 2, b.l / 2);
    const blocked = this.world.intersectionWithShape({ x, y: ground + b.y + SPAWN_LIFT, z }, rot, shape, flags);
    this.ray.origin = { x, y: ground + b.y + SPAWN_LIFT, z };
    this.ray.dir = { x: Math.sin(heading), y: 0, z: Math.cos(heading) };
    const hit = this.world.castRay(this.ray, SPAWN_AHEAD, true, flags);
    const camPos = { x: x - Math.sin(heading) * cam.back, y: ground + cam.up, z: z - Math.cos(heading) * cam.back };
    const roof = { x, y: ground + b.y + b.h / 2 + SPAWN_LIFT, z };
    const toCam = { x: camPos.x - roof.x, y: camPos.y - roof.y, z: camPos.z - roof.z };
    const camDist = Math.hypot(toCam.x, toCam.y, toCam.z);
    this.ray.origin = roof;
    this.ray.dir = { x: toCam.x / camDist, y: toCam.y / camDist, z: toCam.z / camDist };
    const camBlocked =
      !!this.world.castRay(this.ray, camDist, true, flags) ||
      !!this.world.intersectionWithShape(camPos, { x: 0, y: 0, z: 0, w: 1 }, new RAPIER.Ball(SPAWN_CAM_R), flags);
    return { fits: !blocked, ahead: hit ? hit.timeOfImpact : SPAWN_AHEAD, camClear: !camBlocked };
  }

  // True once the car has sat still with a pedal down and fewer than two wheels on the ground for BEACHED_TIME
  // (resting on its body on a bollard, kerb or roof edge): no wheel force can free it, so main puts it back on the road.
  needsReset(): boolean {
    return this.beachedTime >= BEACHED_TIME;
  }

  // True once the car has lain still on its roof or side for FLIP_TIME: the HUD prompts for a reset, nothing resets by
  // itself. "Still" leaves out a car falling into the sea, which has its own respawn.
  isFlipped(): boolean {
    return this.flippedTime >= FLIP_TIME;
  }

  // The battering ram went through a car: `keep` (< 1) of the speed is left, the way it was going. Never a push. `impact`:
  // what the hit counts as.
  plough(keep: number, impact: number) {
    const v = this.body.linvel();
    const lost = Math.min(keep, 1) - 1;
    this.body.setLinvel({ x: v.x + v.x * lost, y: v.y, z: v.z + v.z * lost }, true);
    this.lastVel.x += v.x * lost;
    this.lastVel.z += v.z * lost;
    this.ploughed = impact;
  }

  // Call once per fixed step, before world.step().
  step(input: DriveInput, dt: number) {
    const p = this.params;
    const body = this.body;
    const stats = this.stats;
    const t = body.translation();
    const r = body.rotation();
    pos.set(t.x, t.y, t.z);
    quat.set(r.x, r.y, r.z, r.w);
    this.prevPos.copy(pos);
    this.prevQuat.copy(quat);

    // Our own forces are impulses applied before the world step and already in lastVel,
    // so what the step changed beyond gravity is contact: a hit.
    const lv = body.linvel();
    const hit = Math.hypot(lv.x - this.lastVel.x, lv.y - this.lastVel.y + 9.81 * dt, lv.z - this.lastVel.z);
    stats.impact = hit >= IMPACT_MIN ? hit * this.hitHardness() : 0;
    if (stats.impact < IMPACT_MIN) stats.impact = 0;
    stats.impact = Math.max(stats.impact, this.ploughed);
    this.ploughed = 0;

    up.set(0, 1, 0).applyQuaternion(quat);
    down.copy(up).negate();
    fwd.set(0, 0, 1).applyQuaternion(quat);
    left.set(1, 0, 0).applyQuaternion(quat);
    com.copy(up).multiplyScalar(p.comHeight).add(pos);
    this.flippedTime = up.y < FLIP_UP && Math.hypot(lv.x, lv.y, lv.z) < FLIP_STILL ? this.flippedTime + dt : 0;

    vec.set(lv.x, lv.y, lv.z);
    const vLong = vec.dot(fwd);
    const vLeft = vec.dot(left);
    const speed = Math.hypot(vLong, vLeft);
    velDir.copy(fwd).multiplyScalar(vLong).addScaledVector(left, vLeft).divideScalar(Math.max(speed, 1e-3));
    const beta = speed > 1 ? Math.atan2(vLeft, Math.abs(vLong)) : 0;
    const absBeta = Math.abs(beta);

    // Drift state. Entry needs intent so fast grip cornering doesn't fall into it; exit waits
    // driftExitTime so a direction change (angle passing through zero) stays one drift.
    this.handbrakeWindow = input.handbrake ? HANDBRAKE_WINDOW : Math.max(this.handbrakeWindow - dt, 0);
    const powerOver = clamp01((p.powerOversteerMaxSpeed - speed) / 5);
    const esp = settings.esp;
    const espGrip = esp && this.handbrakeWindow <= 0; // ESP's grip help, off while the player asks for a drift
    const wasDrifting = stats.drifting;
    const yawRate = Math.abs(body.angvel().y);
    if (speed < p.driftMinSpeed || (vLong <= 0 && yawRate < DONUT_YAW_RATE)) {
      stats.drifting = false;
    } else if (!stats.drifting) {
      const intent = this.handbrakeWindow > 0 || (!esp && input.throttle > 0.5 && powerOver > 0);
      stats.drifting = (intent && absBeta > p.driftEnterDeg * DEG) || (!esp && absBeta > p.driftAutoEnterDeg * DEG);
      this.straightTime = 0;
    } else if (absBeta < p.driftExitDeg * DEG) {
      this.straightTime += dt;
      if (this.straightTime >= p.driftExitTime) stats.drifting = false;
    } else {
      this.straightTime = 0;
    }

    // Steering: speed-sensitive limit on player input, assist counter-steers toward the travel direction.
    const maxSteer = p.maxSteerDeg * DEG;
    const speedT = Math.min(speed / p.steerFalloffSpeed, 1);
    let steer = input.steer * maxSteer * (1 + (p.highSpeedSteer - 1) * speedT);
    if (vLong > 0) {
      const start = p.assistStartDeg * DEG;
      steer += (espGrip && !stats.drifting ? ESP_ASSIST : p.driftAssist) * beta * clamp01((absBeta - start) / Math.max(start, DEG));
    }
    steer = Math.min(Math.max(steer, -maxSteer), maxSteer);

    // Rear grip multiplier: throttle loosens the rear in a drift, the spin guard tightens it past the max angle.
    let rearMul: number;
    if (stats.drifting) {
      rearMul = p.driftGripLift + (p.driftGripThrottle - p.driftGripLift) * input.throttle;
      const half = p.spinGuardSpeed / 2;
      const maxDeg = esp ? Math.min(p.driftMaxDeg, ESP_DRIFT_MAX_DEG) : p.driftMaxDeg;
      const over = clamp01((absBeta - maxDeg * DEG) / (10 * DEG)) * (esp ? 1 : clamp01((speed - half) / half));
      rearMul += (p.spinGuardGrip - rearMul) * over;
    } else {
      rearMul = espGrip ? 1 + ESP_REAR_GRIP : 1 - p.powerOversteer * input.throttle * Math.abs(input.steer) * clamp01(speed / 4.2) * powerOver;
      rearMul *= 1 + p.highSpeedStability * clamp01((speed - p.powerOversteerMaxSpeed) / 15);
    }

    let drive = 0;
    let brake = 0;
    const rampStep = dt / Math.max(p.driftRampTime, 1e-3);
    this.driftRamp = clamp01(this.driftRamp + (stats.drifting ? rampStep : -rampStep));
    const gearForce = this.updateGearbox(Math.max(vLong, 0) / p.maxSpeed, stats.drifting, dt);
    if (input.throttle > 0) drive = input.throttle * p.engineForce * gearForce;
    if (input.brake > 0) {
      if (vLong > 1) brake = input.brake * p.brakeForce;
      else if (vLong > -p.maxReverse) drive -= input.brake * p.reverseForce;
    }

    const wheelMass = p.mass / 4;
    // Auto-hold: no pedal near standstill holds the car, so it doesn't roll off a cambered road.
    const hold = input.throttle === 0 && input.brake === 0 && speed < HOLD_SPEED ? HOLD_DECEL * p.mass : 0;
    // Near standstill, contact velocities come from the state before this step's impulses. Read live, each wheel
    // sees the roll its neighbours' impulses just added, the left/right tyre forces cancel each other, and the real
    // sideways drift goes undamped: the car crept at rest. Above that speed the live reads stay: the drift feel
    // (how long a coasting slide lasts) was tuned on them.
    const snapshot = speed < SNAPSHOT_SPEED;
    const lin0 = body.linvel();
    const ang0 = body.angvel();
    const com0 = body.worldCom();
    linV.set(lin0.x, lin0.y, lin0.z);
    angV.set(ang0.x, ang0.y, ang0.z);
    comV.set(com0.x, com0.y, com0.z);
    let grounded = 0;
    let frontSlip = 0;
    let rearSlip = 0;
    let slideDrag = 0;
    for (const w of this.wheels) {
      w.steer = w.front ? steer : 0;
      hp.copy(w.local).applyQuaternion(quat).add(pos);
      this.ray.origin = hp;
      this.ray.dir = down;
      const maxLen = p.restLength + CAR_DIMS.wheelR;
      const hit = this.world.castRay(this.ray, maxLen, true, RAPIER.QueryFilterFlags.EXCLUDE_DYNAMIC);
      w.grounded = !!hit;
      if (!hit) {
        w.compression = 0;
        w.susp = p.restLength;
        w.slip = 0;
        continue;
      }
      grounded++;
      const dist = hit.timeOfImpact;
      w.susp = Math.max(dist - CAR_DIMS.wheelR, 0);
      const compression = p.restLength - w.susp;
      const load = Math.max(p.springK * compression + (p.damperC * (compression - w.compression)) / dt, 0);
      w.compression = compression;
      contact.copy(down).multiplyScalar(dist).add(hp);
      body.applyImpulseAtPoint(force.copy(up).multiplyScalar(load * dt), contact, true);

      const c = Math.cos(w.steer);
      const s = Math.sin(w.steer);
      wFwd.copy(fwd).multiplyScalar(c).addScaledVector(left, s);
      wLeft.copy(left).multiplyScalar(c).addScaledVector(fwd, -s);
      if (snapshot) vec.subVectors(contact, comV).crossVectors(angV, vec).add(linV);
      else {
        const pv = body.velocityAtPoint(contact);
        vec.set(pv.x, pv.y, pv.z);
      }
      const vx = vec.dot(wFwd);
      const vy = vec.dot(wLeft);
      const slip = Math.atan2(Math.abs(vy), Math.abs(vx));
      // Readouts (debug, screech, skid marks) ignore the meaningless angle of a near-still contact.
      w.slip = Math.hypot(vx, vy) < SLIP_READ_SPEED ? 0 : slip;
      if (w.front) frontSlip = Math.max(frontSlip, w.slip);
      else rearSlip = Math.max(rearSlip, w.slip);

      const handbrake = !w.front && input.handbrake;
      // A loosened rear also spins up instead of putting full power down, which caps speed gain in a drift.
      const axleGrip = (w.front ? p.frontGrip : p.rearGrip * rearMul) * load;
      const latMaxF = axleGrip * (handbrake ? p.handbrakeGrip : 1);
      // Force that would stop this wheel's share of mass in one step; caps resistive forces so they never overshoot.
      const stopLong = (Math.abs(vx) * wheelMass) / dt;
      const stopLat = (Math.abs(vy) * wheelMass) / dt;

      const fDrive = w.front ? 0 : drive / 2;
      const braking = brake / 4 + (handbrake ? p.handbrakeForce / 2 : 0) + hold / 4;
      const resist = Math.abs(vx) * p.rollResistance + braking;
      let fx = fDrive - Math.sign(vx) * Math.min(resist, stopLong);
      fx = Math.min(Math.max(fx, -axleGrip), axleGrip);

      // Friction circle only for braking: trail-braking eats lateral grip, throttle is handled by rearMul.
      const brakeUse = Math.min(braking, axleGrip) * (espGrip && !stats.drifting && !w.front ? ESP_BRAKE_LAT : 1);
      const latBudget = Math.sqrt(Math.max(latMaxF * latMaxF - brakeUse * brakeUse, 0));
      const slide = espGrip && !stats.drifting ? Math.max(p.slideGrip, ESP_SLIDE_GRIP) : p.slideGrip;
      const curve = lateralGrip(slip, p.peakSlipDeg * DEG, p.falloffDeg * DEG, slide);
      const fy = -Math.sign(vy) * Math.min(curve * latMaxF, stopLat, latBudget);

      // Raise the application point toward CoM height to tame body roll.
      point.copy(up).multiplyScalar(p.rollReduce * vec.subVectors(com, contact).dot(up)).add(contact);
      force.copy(wFwd).multiplyScalar(fx).addScaledVector(wLeft, fy);
      slideDrag -= wLeft.dot(velDir) * fy;
      body.applyImpulseAtPoint(force.multiplyScalar(dt), point, true);

      w.spin = handbrake ? w.spin : w.spin + (vx * dt) / CAR_DIMS.wheelR;
    }

    body.applyImpulse({ x: 0, y: -p.extraGravity * p.mass * dt, z: 0 }, true);

    if (grounded === 0) {
      // Airborne: critically damped spring toward level so jumps land on the wheels, not the nose.
      // Axis is up × world-up; yaw is left alone.
      const av = body.angvel();
      const damp = 2 * Math.sqrt(p.airLevel);
      body.setAngvel(
        {
          x: av.x + (-up.z * p.airLevel - av.x * damp) * dt,
          y: av.y,
          z: av.z + (up.x * p.airLevel - av.z * damp) * dt,
        },
        true,
      );
    }

    if (stats.drifting && grounded >= 2) {
      // Give back part of the speed the sideways tires scrub off, so a held drift doesn't die.
      if (slideDrag > 0) {
        body.applyImpulse(force.copy(velDir).multiplyScalar(slideDrag * p.driftSpeedKeep * input.throttle * this.driftRamp * dt), true);
      }
      // Steering input nudges the drift angle directly.
      body.applyTorqueImpulse(force.copy(up).multiplyScalar(input.steer * p.driftSteerYaw * this.yawInertia * this.driftRamp * dt), true);
    }

    if (stats.drifting) {
      stats.driftTime += dt;
    } else if (wasDrifting) {
      if (stats.driftTime >= p.boostMinTime) this.boostTime = p.boostDuration;
      stats.driftTime = 0;
    }
    this.boostTime = Math.max(this.boostTime - dt, 0);

    this.unstick(input, speed, grounded, dt);

    Object.assign(stats, { speed, vLong, beta, frontSlip, rearSlip, boosting: this.boostTime > 0 });
    const after = body.linvel();
    this.lastVel.set(after.x, after.y, after.z);
  }

  // Nose-first into a pole or a parked car, the car could sit pinned with the pedal down until R. After STUCK_TIME
  // of that, hop it back away from the obstacle with a little yaw so the next try goes around.
  private unstick(input: DriveInput, speed: number, grounded: number, dt: number) {
    const pedal = Math.max(input.throttle, input.brake);
    this.beachedTime = pedal >= 0.3 && speed < STUCK_SPEED && grounded < 2 ? this.beachedTime + dt : 0;
    if (pedal < 0.3 || speed > STUCK_SPEED || grounded < 2) {
      this.stuckTime = 0;
      return;
    }
    this.stuckTime += dt;
    if (this.stuckTime < STUCK_TIME) return;
    this.stuckTime = 0;
    const away = input.throttle >= input.brake ? -1 : 1;
    const turn = input.steer !== 0 ? Math.sign(input.steer) : Math.random() < 0.5 ? -1 : 1;
    const v = this.body.linvel();
    this.body.setLinvel(
      { x: v.x + fwd.x * away * UNSTICK_PUSH, y: v.y + UNSTICK_LIFT, z: v.z + fwd.z * away * UNSTICK_PUSH },
      true,
    );
    const av = this.body.angvel();
    this.body.setAngvel({ x: av.x, y: av.y + turn * UNSTICK_YAW, z: av.z }, true);
  }

  // Ground contact of wheel i in world space from the interpolated visual pose; false while it is in the air.
  wheelGround(i: number, out: THREE.Vector3): boolean {
    const w = this.wheels[i];
    const g = this.model.group;
    out.set(w.local.x, HARDPOINT_Y - w.susp - CAR_DIMS.wheelR, w.local.z).applyQuaternion(g.quaternion).add(g.position);
    return w.grounded;
  }

  get wheelCount(): number {
    return this.wheels.length;
  }

  wheelSlip(i: number): number {
    return this.wheels[i].slip;
  }

  isRearWheel(i: number): boolean {
    return !this.wheels[i].front;
  }

  // Shifts by road speed and returns the drive-force multiplier for the current gear and revs.
  // In a drift the gear is held (no power cut mid-slide) and power is gear-independent:
  // the gearing shapes straight-line acceleration, it shouldn't starve a drift.
  private updateGearbox(speedFrac: number, drifting: boolean, dt: number): number {
    const p = this.params;
    const stats = this.stats;
    this.shiftTimer = Math.max(this.shiftTimer - dt, 0);
    const drift = p.driftPower * Math.max(1 - speedFrac * speedFrac, 0);
    if (this.spec.singleSpeed) {
      stats.gear = 1;
      stats.rpm = IDLE_RPM + (1 - IDLE_RPM) * Math.min(speedFrac, 1);
      const motor = speedFrac >= 1 ? 0 : speedFrac < EV_BASE ? 1 + EV_LAUNCH * (1 - speedFrac / EV_BASE) : EV_BASE / speedFrac;
      return motor + (drift - motor) * this.driftRamp;
    }
    if (drifting) {
      // hold gear
    } else if (stats.gear < GEAR_TOPS.length && speedFrac > GEAR_TOPS[stats.gear - 1] * UPSHIFT_AT) {
      stats.gear++;
      this.shiftTimer = p.shiftTime;
    } else if (stats.gear > 1 && speedFrac < GEAR_TOPS[stats.gear - 2] * DOWNSHIFT_AT) {
      stats.gear--;
    }
    const inGear = clamp01(speedFrac / GEAR_TOPS[stats.gear - 1]);
    stats.rpm = IDLE_RPM + (1 - IDLE_RPM) * (drifting ? Math.min(inGear, 0.85) : inGear);
    // Flat torque, tailing off to 40% near redline.
    const torque = stats.rpm < 0.85 ? 1 : 1 - ((stats.rpm - 0.85) / 0.15) * 0.6;
    const geared = this.shiftTimer > 0 || speedFrac >= 1 ? 0 : torque * p.gearSpread ** -(stats.gear - 1);
    return geared + (drift - geared) * this.driftRamp;
  }

  // The hardest thing the car touches sideways (1 if nothing identifiable).
  private hitHardness(): number {
    let hard = 0;
    let any = false;
    this.world.contactPairsWith(this.collider, (other) => {
      // A streamed tile's collider removed while touching can still be listed for a step, with no JS object.
      if (!other) return;
      this.world.contactPair(this.collider, other, (m) => {
        if (m.numContacts() === 0 || Math.abs(m.normal().y) > 0.7) return; // ground, landings
        any = true;
        hard = Math.max(hard, propHardness(other));
      });
    });
    return any ? hard : 1;
  }

  // Interpolates between the last two physics states so rendering is smooth at any refresh rate.
  syncVisual(alpha: number) {
    const t = this.body.translation();
    const r = this.body.rotation();
    const g = this.model.group;
    g.position.lerpVectors(this.prevPos, pos.set(t.x, t.y, t.z), alpha);
    g.quaternion.slerpQuaternions(this.prevQuat, quat.set(r.x, r.y, r.z, r.w), alpha);
    // Spin is tracked for the physics wheel radius; the shown wheel may be smaller (moto) or scaled (placeholder).
    this.wheels.forEach((w, i) => {
      const { pivot, spin } = this.model.wheels[i];
      // Clamped so the wheel stays inside its arch.
      pivot.position.y = Math.min(Math.max(HARDPOINT_Y - this.sag - w.susp, WHEEL_TRAVEL.min), WHEEL_TRAVEL.max);
      pivot.rotation.y = this.model.leans ? w.steer * FORK_STEER : w.steer;
      spin.rotation.x = (w.spin * CAR_DIMS.wheelR) / (this.model.dims.wheelR[i] * g.scale.y);
    });
  }
}
