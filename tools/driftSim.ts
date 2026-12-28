// Headless handling benchmark: drives the real Car on a flat plane with scripted inputs and prints metrics.
// Numbers are a sanity floor for tuning, not a substitute for driving it.
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Car, carParams, type VehicleSpec } from '../src/car';
import type { DriveInput } from '../src/input';
import { VEHICLES, VEHICLE_ORDER, withParts } from '../src/game/vehicles';
import { settings } from '../src/settings';

const DT = 1 / 60;
const DEG = 180 / Math.PI;
const KMH = 3.6;

let spec: VehicleSpec | null = null; // the vehicle under test; null = the plain sedan

type Rig = { world: RAPIER.World; car: Car; time: number };

function rig(): Rig {
  const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  world.timestep = DT;
  world.createCollider(RAPIER.ColliderDesc.cuboid(5000, 0.1, 5000).setTranslation(0, -0.1, 0));
  const car = new Car(world, new THREE.Scene());
  if (spec) car.setVehicle(spec);
  const r = { world, car, time: 0 };
  tick(r, idle(), 1); // settle on the springs
  return r;
}

function idle(): DriveInput {
  return { steer: 0, throttle: 0, brake: 0, handbrake: false, reset: false };
}

function tick(r: Rig, input: DriveInput, seconds: number, each?: () => void) {
  for (let i = 0; i < Math.round(seconds / DT); i++) {
    r.car.step(input, DT);
    r.world.step();
    r.time += DT;
    each?.();
  }
}

function tiltDeg(car: Car): number {
  const q = car.body.rotation();
  const up = new THREE.Vector3(0, 1, 0).applyQuaternion(new THREE.Quaternion(q.x, q.y, q.z, q.w));
  return Math.acos(Math.min(up.y, 1)) * DEG;
}

// Holds a target speed on a straight with bang-bang throttle.
function reachSpeed(r: Rig, kmh: number) {
  const input = idle();
  for (let i = 0; i < 60 * 30 && r.car.stats.speed * KMH < kmh; i++) {
    input.throttle = 1;
    tick(r, input, DT);
  }
}

function accel() {
  const r = rig();
  let t60 = NaN;
  let t100 = NaN;
  let top = 0;
  tick(r, { ...idle(), throttle: 1 }, 40, () => {
    const kmh = r.car.stats.speed * KMH;
    if (isNaN(t60) && kmh >= 60) t60 = r.time - 1;
    if (isNaN(t100) && kmh >= 100) t100 = r.time - 1;
    top = Math.max(top, kmh);
  });
  return { '0-60 s': t60.toFixed(1), '0-100 s': t100.toFixed(1), 'top km/h': top.toFixed(0) };
}

function corner(kmh: number, throttle: number) {
  const r = rig();
  reachSpeed(r, kmh);
  let maxBeta = 0;
  let maxTilt = 0;
  let drifted = false;
  let spun = false;
  tick(r, { ...idle(), steer: 1, throttle }, 4, () => {
    const s = r.car.stats;
    maxBeta = Math.max(maxBeta, Math.abs(s.beta) * DEG);
    maxTilt = Math.max(maxTilt, tiltDeg(r.car));
    drifted ||= s.drifting;
    spun ||= Math.abs(s.beta) * DEG > 100 || s.vLong < 0;
  });
  return { kmh, throttle, 'max angle°': maxBeta.toFixed(1), 'max tilt°': maxTilt.toFixed(1), drifted, spun };
}

type Throttle = 'full' | 'feather' | 'none';
type DriftOpts = {
  entryKmh: number;
  target: number;
  throttle: Throttle;
  steer: 'driver' | 'hands-off';
  liftAfter?: number; // seconds into the hold: throttle and steer to zero
  switchAfter?: number; // seconds into the hold: flick into a drift the other way
};

// Handbrake entry into a left drift, then a simple driver holds `target` degrees of angle.
function drift(o: DriftOpts) {
  const r = rig();
  reachSpeed(r, o.entryKmh);
  const s = r.car.stats;
  // Hold the handbrake until the drift starts, like a player would.
  const entry = { ...idle(), steer: 1, throttle: 1, handbrake: true };
  for (let i = 0; i < 90 && !s.drifting; i++) tick(r, entry, DT);

  const input = idle();
  const startSpeed = s.speed * KMH;
  let dir = 1; // +1: left drift (car slides right, beta < 0)
  let held = 0;
  let sumAngle = 0;
  let maxAngle = 0;
  let spun = false;
  let recoverS = NaN;
  let switchedAngle = 0;
  for (let i = 0; i < 60 * 15; i++) {
    const t = i * DT;
    const angle = -dir * s.beta * DEG; // positive when sliding the intended way
    const lifted = o.liftAfter !== undefined && t >= o.liftAfter;
    const flicking = o.switchAfter !== undefined && t >= o.switchAfter && t < o.switchAfter + 0.35;
    if (o.switchAfter !== undefined && t >= o.switchAfter) dir = -1;
    const driver = Math.max(-1, Math.min(1, -(angle - o.target) / 15));
    input.steer = flicking ? -1 : o.steer === 'driver' ? dir * driver : 0;
    input.throttle = o.throttle === 'full' ? 1 : o.throttle === 'none' ? 0 : angle < o.target ? 1 : 0.4;
    if (lifted) {
      input.throttle = 0;
      input.steer = 0;
    }
    tick(r, input, DT);
    spun ||= Math.abs(s.beta) * DEG > 100 || s.vLong < 0;
    if (lifted) {
      if (isNaN(recoverS) && !s.drifting) recoverS = t - o.liftAfter!;
      continue;
    }
    if (!s.drifting) break;
    held = t + DT;
    sumAngle += Math.abs(angle);
    maxAngle = Math.max(maxAngle, Math.abs(angle));
    if (dir === -1) switchedAngle = Math.max(switchedAngle, angle);
  }
  const frames = Math.max(Math.round(held / DT), 1);
  return {
    entry: o.entryKmh,
    target: o.target,
    throttle: o.throttle,
    steer: o.steer,
    'held s': held.toFixed(1),
    'avg°': (sumAngle / frames).toFixed(0),
    'max°': maxAngle.toFixed(0),
    'speed in→out': `${startSpeed.toFixed(0)}→${(s.speed * KMH).toFixed(0)}`,
    ...(o.liftAfter !== undefined ? { 'recover s': isNaN(recoverS) ? 'never' : recoverS.toFixed(2) } : {}),
    ...(o.switchAfter !== undefined ? { 'other-way max°': switchedAngle.toFixed(0) } : {}),
    spun,
  };
}

// Steady-state cornering at full lock and 60 km/h, held with the throttle: the sideways pull in g.
function lateralG(): number {
  const r = rig();
  reachSpeed(r, 60);
  let sum = 0;
  let n = 0;
  const input = { ...idle(), steer: 0.6 };
  tick(r, input, 3, () => {
    const s = r.car.stats;
    input.throttle = s.speed * KMH < 60 ? 0.8 : 0;
    if (++n > 60) sum += Math.abs(s.speed * r.car.body.angvel().y) / 9.81;
  });
  return sum / (n - 60);
}

function brakeFrom60(): number {
  const r = rig();
  reachSpeed(r, 60);
  const from = r.car.body.translation().z;
  while (r.car.stats.speed > 0.5) tick(r, { ...idle(), brake: 1 }, DT);
  return Math.abs(r.car.body.translation().z - from);
}

// Every vehicle, stock and fully upgraded: what the parts do, and that nothing spins out with them on.
export async function runParts() {
  await RAPIER.init();
  const line: Record<string, unknown>[] = [];
  const slide: Record<string, unknown>[] = [];
  for (const id of VEHICLE_ORDER) {
    for (const level of [0, 1, 2, 3]) {
      const v = withParts(VEHICLES[id], { engine: level, tyres: level, body: level });
      spec = v.spec;
      const name = `${id} ${level}`;
      if (level === 0 || level === 3) {
        const a = accel();
        line.push({ name, '0-60 s': a['0-60 s'], '0-100 s': a['0-100 s'], 'top km/h': a['top km/h'], 'lateral g': lateralG().toFixed(2), 'stop from 60 m': brakeFrom60().toFixed(1), 'damage ×': v.damageMul.toFixed(2) });
      }
      for (const esp of [false, true]) {
        settings.esp = esp;
        const c60 = corner(60, 1);
        const c100 = corner(100, 1);
        const base = { entryKmh: 60, target: 30, throttle: 'full', steer: 'driver' } as const;
        const d = drift(base);
        const lift = drift({ ...base, liftAfter: 4 });
        const flick = drift({ ...base, switchAfter: 3 });
        slide.push({
          name, esp, 'corner 60°': c60['max angle°'], 'corner 100°': c100['max angle°'], tilt: c100['max tilt°'],
          'drift held s': d['held s'], 'avg°': d['avg°'], 'max°': d['max°'], speed: d['speed in→out'],
          'recover s': lift['recover s'], 'other way°': flick['other-way max°'],
          spun: [c60, c100, d, lift, flick].map((x) => (x.spun ? 'X' : '.')).join(''),
        });
      }
    }
  }
  console.table(line);
  console.table(slide);
}

export async function run(overrides: Record<string, number>) {
  await RAPIER.init();
  Object.assign(carParams, overrides);

  console.log('\n# Straight line');
  console.table([accel()]);

  console.log('\n# Full lock, no handbrake (4 s). Fast corners must not drift.');
  console.table([corner(60, 0.3), corner(60, 1), corner(100, 1), corner(130, 1)]);

  const base = { entryKmh: 60, target: 30, throttle: 'full', steer: 'driver' } as const;
  console.log('\n# Handbrake entry, then hold (15 s cap)');
  console.table([
    drift(base),
    drift({ ...base, throttle: 'feather' }),
    drift({ ...base, entryKmh: 80, target: 40 }),
    drift({ ...base, entryKmh: 110, target: 30 }),
    drift({ ...base, steer: 'hands-off' }),
    drift({ ...base, throttle: 'none' }),
  ]);

  console.log('\n# Lift off after 4 s / switch direction after 3 s (held s counts the whole chain)');
  console.table([drift({ ...base, liftAfter: 4 }), drift({ ...base, switchAfter: 3 })]);
}
