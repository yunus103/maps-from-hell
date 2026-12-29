// Drives the real car on the live map's real colliders, without a browser.
//   node tools/runSim.mjs wallDrive '{"climb": true}'                      what height of step each vehicle takes
//   node tools/runSim.mjs wallDrive '{"spots": [[149, -76], …]}'           straight across each spot from eight sides
//   node tools/runSim.mjs wallDrive '{"wander": 300, "near": [x, z, r]}'   off the streets at random; where it gets stuck
import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three';
import { Car } from '../../src/car';
import type { DriveInput } from '../../src/input';
import { VEHICLES } from '../../src/game/vehicles';
import { loadMapWorld, type MapWorld } from './mapWorld';

const DT = 1 / 60;
const idle = (): DriveInput => ({ steer: 0, throttle: 0, brake: 0, handbrake: false, reset: false });
type Id = keyof typeof VEHICLES;
type Rig = { world: RAPIER.World; car: Car };

function rig(world: RAPIER.World, id: Id): Rig {
  const car = new Car(world, new THREE.Scene());
  car.setVehicle(VEHICLES[id].spec);
  return { world, car };
}
function tick({ car, world }: Rig, input: DriveInput) {
  car.step(input, DT);
  world.step();
}
const put = (r: Rig, x: number, z: number, heading: number, y?: number) => {
  r.car.place(x, z, heading, y);
  for (let i = 0; i < 40; i++) tick(r, idle());
};
const facing = (car: Car) => {
  const f = new THREE.Vector3(0, 0, 1).applyQuaternion(car.body.rotation() as THREE.Quaternion);
  return Math.atan2(f.x, f.z);
};
const turnTo = (from: number, to: number) => Math.atan2(Math.sin(to - from), Math.cos(to - from));

function climb(ids: Id[]) {
  const rows = ids.flatMap((id) =>
    [10, 30, 60].map((kmh) => {
      const row: Record<string, unknown> = { id, kmh };
      for (const h of [0.15, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6]) {
        const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
        world.timestep = DT;
        world.createCollider(RAPIER.ColliderDesc.cuboid(200, 0.1, 200).setTranslation(0, -0.1, 0));
        world.createCollider(RAPIER.ColliderDesc.cuboid(20, h / 2, 5).setTranslation(0, h / 2, 40).setFriction(0.2));
        const r = rig(world, id);
        put(r, 0, 0, 0);
        let hit = 0;
        for (let i = 0; i < 60 * 14; i++) {
          tick(r, { ...idle(), throttle: r.car.stats.speed * 3.6 < kmh ? 1 : 0 });
          hit = Math.max(hit, r.car.stats.impact);
        }
        row[`${h} m`] = `${r.car.body.translation().z > 46 ? 'over' : 'STOP'} ${hit.toFixed(1)}`;
        world.free();
      }
      return row;
    }),
  );
  console.table(rows);
}

const RUN_UP = 14; // m
function spots({ world, map }: MapWorld, list: number[][], ids: Id[], kmh: number) {
  const height = (x: number, z: number) => map.edges.flatMap((e) => e.pts).reduce((a, b) => (Math.hypot(b[0] - x, b[2] - z) < Math.hypot(a[0] - x, a[2] - z) ? b : a))[1];
  const rows: Record<string, unknown>[] = [];
  for (const id of ids) {
    const r = rig(world, id);
    for (const [x, z] of list) {
      const row: Record<string, unknown> = { id, x, z };
      for (let k = 0; k < 8; k++) {
        const heading = (k * Math.PI) / 4;
        const dx = Math.sin(heading), dz = Math.cos(heading);
        const y = height(x, z);
        const from = [RUN_UP, 9, 6].find((d) => r.car.spawnCheck(x - dx * d, z - dz * d, heading, y, { back: 0, up: 3 }).fits);
        if (from === undefined) {
          row[k * 45] = '-';
          continue;
        }
        put(r, x - dx * from, z - dz * from, heading, y);
        let hit = 0, far = 0, slow = Infinity;
        for (let i = 0; i < 60 * 8 && far < from + 8; i++) {
          tick(r, { ...idle(), throttle: r.car.stats.speed * 3.6 < kmh ? 1 : 0, steer: Math.max(-1, Math.min(1, 2 * turnTo(facing(r.car), heading))) });
          const p = r.car.body.translation();
          far = (p.x - x) * dx + (p.z - z) * dz + from;
          hit = Math.max(hit, r.car.stats.impact);
          if (far > from - 4) slow = Math.min(slow, r.car.stats.speed * 3.6);
        }
        row[k * 45] = far >= from + 8 ? `over ${slow.toFixed(0)} km/h${hit ? ` hit ${hit.toFixed(0)}` : ''}` : `STOP at ${[r.car.body.translation()].map((p) => `${p.x.toFixed(1)}, ${p.y.toFixed(1)}, ${p.z.toFixed(1)}`)}`;
      }
      rows.push(row);
    }
    world.removeRigidBody(r.car.body);
  }
  console.table(rows);
}

// A player who has lost the way: full throttle in slow bends, back and round when something is in front.
const WANDER = 40; // s each
const HELD = 12; // s within HELD_R: stuck
const HELD_R = 2.5; // m
const OUT = 6; // s per try to get out
const OUT_R = 6; // m
// Whether a driver who thinks gets out: back off one way, then ahead another, or the other way round.
function wayOut(r: Rig) {
  const { body } = r.car;
  const p = { ...body.translation() }, q = { ...body.rotation() };
  for (const first of [-1, 1])
    for (const a of [0, -1, 1])
      for (const b of [0, -1, 1]) {
        body.setTranslation(p, true);
        body.setRotation(q, true);
        body.setLinvel({ x: 0, y: 0, z: 0 }, true);
        body.setAngvel({ x: 0, y: 0, z: 0 }, true);
        for (let i = 0; i < OUT / DT; i++) {
          const ahead = (i * DT < OUT / 3 ? first : -first) > 0;
          tick(r, { ...idle(), steer: i * DT < OUT / 3 ? a : b, throttle: ahead ? 1 : 0, brake: ahead ? 0 : 1 });
          const t = body.translation();
          if (Math.hypot(t.x - p.x, t.z - p.z) > OUT_R && t.y > p.y - 2) return true;
        }
      }
  return false;
}
function wander({ world, map }: MapWorld, n: number, ids: Id[], near: number[] | undefined, seed: number) {
  const rand = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
  const starts = map.edges.flatMap((e) => e.pts.slice(1).flatMap((b, i) => {
    const a = e.pts[i], steps = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[2] - a[2]) / 4));
    return Array.from({ length: steps }, (_, k) => a.map((v, j) => v + ((b[j] - v) * k) / steps));
  })).filter(([x, , z]) => !near || Math.hypot(x - near[0], z - near[1]) < near[2]);
  const held: { id: Id; x: number; z: number; y: number; why: string }[] = [];
  let drives = 0;
  for (const id of ids) {
    const r = rig(world, id);
    for (let k = 0; k < n; k++) {
      const [x, y, z] = starts[Math.floor(rand() * starts.length)];
      const heading = rand() * 2 * Math.PI;
      if (!r.car.spawnCheck(x, z, heading, y, { back: 0, up: 3 }).fits) continue;
      put(r, x, z, heading, y);
      drives++;
      let back = 0, slow = 0, steer = 0, since = 0;
      const anchor = new THREE.Vector3(x, y, z);
      for (let i = 0; i < WANDER / DT; i++) {
        const v = r.car.stats.speed;
        slow = v < 0.7 ? slow + DT : 0;
        if (slow > 0.8 && back <= 0) {
          back = 1 + rand();
          steer = rand() < 0.5 ? -1 : 1;
          slow = 0;
        } else if (i % 90 === 0 && back <= 0) steer = rand() < 0.4 ? 0 : (rand() * 2 - 1) * 0.6;
        const input = idle();
        input.steer = back > 0 ? -steer : steer;
        if (back > 0) input.brake = 1;
        else input.throttle = v < 11 ? 1 : 0;
        back -= DT;
        tick(r, input);
        const p = r.car.body.translation();
        if (anchor.distanceTo(p as THREE.Vector3) > HELD_R) {
          anchor.set(p.x, p.y, p.z);
          since = 0;
        }
        since += DT;
        const why = since > HELD ? 'stuck' : r.car.needsReset() ? 'beached' : r.car.isFlipped() ? 'flipped' : '';
        if (p.y < -8 || why) {
          if (why) held.push({ id, x: p.x, z: p.z, y: p.y, why: why === 'stuck' && wayOut(r) ? 'dawdled' : why });
          break;
        }
      }
    }
    world.removeRigidBody(r.car.body);
  }
  console.log(`${drives} drives of ${WANDER} s, ${held.filter((h) => h.why !== 'dawdled').length} ended stuck, ${held.filter((h) => h.why === 'dawdled').length} dawdled where two moves lead out`);
  for (const h of held) if (h.why !== 'dawdled') console.log(`  ${h.why} ${h.id} (${h.x.toFixed(1)}, ${h.y.toFixed(1)}, ${h.z.toFixed(1)})`);
}

export async function run(o: { climb?: boolean; spots?: number[][]; wander?: number; near?: number[]; seed?: number; ids?: Id[]; kmh?: number; dir?: string }) {
  await RAPIER.init();
  const ids = o.ids ?? (['moto', 'sedan'] as Id[]);
  if (o.climb) climb(ids);
  if (!o.spots && !o.wander) return;
  const m = await loadMapWorld(o.dir);
  m.addPosts();
  if (o.spots) spots(m, o.spots, ids, o.kmh ?? 35);
  if (o.wander) wander(m, o.wander, ids, o.near, o.seed ?? 1);
}
