// Where can a car really turn round? Real U-turns with the real cars on the live map's real colliders: full lock from
// the lane at town speed, every few metres of every wide street, both ways, all vehicles.
//   node tools/runSim.mjs turnDrive                                         divided streets (18 m and wider)
//   node tools/runSim.mjs turnDrive '{"min": 12, "step": 6}'                every street from 12 m
//   node tools/runSim.mjs turnDrive '{"edges": [96], "ids": ["van"], "kmh": 45, "trace": true}'   braking from 45
import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three';
import { Car } from '../../src/car';
import type { DriveInput } from '../../src/input';
import { VEHICLES, VEHICLE_ORDER } from '../../src/game/vehicles';
import type { EdgeId, RoadEdge, VehicleId } from '../../src/game/types';
import type { WorldGraph } from '../../src/world/roadGraph';
import { liveGraph } from '../navDrive';
import { loadMapWorld } from './mapWorld';

const DT = 1 / 60;
const LANES = [0.25, 0.36]; // of the width, right of the middle: the usual line and one close to the kerb
const TURNED = (165 * Math.PI) / 180;
const LIMIT = 9; // s
const PUSHED = 0.1; // s: the push that gets the car going reads as a crash
const BUMP = 1.5; // m/s lost at once: more than a kerb takes

const idle = (): DriveInput => ({ steer: 0, throttle: 0, brake: 0, handbrake: false, reset: false });
const facing = (car: Car) => {
  const f = new THREE.Vector3(0, 0, 1).applyQuaternion(car.body.rotation() as THREE.Quaternion);
  return Math.atan2(f.x, f.z);
};

// '' for a clean U-turn, else what went wrong.
function turnRound(world: RAPIER.World, car: Car, graph: WorldGraph, ed: RoadEdge, s: number, way: 1 | -1, lane: number, kmh: number): string {
  const p = graph.sample(ed.id, s / ed.length, -way * lane * ed.width);
  const heading = Math.atan2(p.dirX * way, p.dirZ * way);
  if (!car.spawnCheck(p.x, p.z, heading, p.y, { back: 0, up: 3 }).fits) return 'start';
  car.place(p.x, p.z, heading, p.y);
  const step = (input: DriveInput) => {
    car.step(input, DT);
    world.step();
  };
  for (let i = 0; i < 15; i++) step(idle());
  car.body.setLinvel({ x: (Math.sin(heading) * kmh) / 3.6, y: 0, z: (Math.cos(heading) * kmh) / 3.6 }, true);
  let turned = 0, last = facing(car), hit = 0;
  for (let t = 0; t < LIMIT; t += DT) {
    step({ ...idle(), steer: 1, throttle: car.stats.speed * 3.6 < 18 ? 0.7 : 0, brake: car.stats.speed * 3.6 > 26 ? 1 : 0 });
    const h = facing(car);
    turned += Math.atan2(Math.sin(h - last), Math.cos(h - last));
    last = h;
    if (t > PUSHED) hit = Math.max(hit, car.stats.impact);
    if (hit > BUMP) return `hit ${hit.toFixed(1)}`;
    if (car.isFlipped()) return 'flipped';
    if (Math.abs(turned) < TURNED) continue;
    const at = graph.locate(car.body.translation().x, car.body.translation().z);
    return at.kind === 'edge' && at.edge !== ed.id ? 'elsewhere' : '';
  }
  return 'slow';
}

export async function run(o: { min?: number; step?: number; edges?: EdgeId[]; ids?: VehicleId[]; kmh?: number; trace?: boolean }) {
  const { world, addPosts } = await loadMapWorld();
  addPosts();
  world.step();
  const graph = await liveGraph();
  const step = o.step ?? 3;
  const streets = graph.edges.filter((e) => (o.edges ? o.edges.includes(e.id) : e.width >= (o.min ?? 18)) && !e.oneWay && !e.ramp && !e.fake);
  for (const id of o.ids ?? VEHICLE_ORDER) {
    const car = new Car(world, new THREE.Scene());
    car.setVehicle(VEHICLES[id].spec);
    for (const ed of streets) {
      const lo = graph.nodes[ed.a].radius, hi = ed.length - graph.nodes[ed.b].radius;
      for (const way of [1, -1] as const) {
        let marks = '';
        const why: string[] = [];
        for (let s = lo; s <= hi; s += step) {
          const bad = LANES.flatMap((lane) => turnRound(world, car, graph, ed, s, way, lane, o.kmh ?? 22) || []);
          marks += '.xX'[bad.length];
          if (bad.length) why.push(`${s.toFixed(0)}: ${bad.join(' / ')}`);
        }
        console.log(`${id.padEnd(8)} ${String(ed.id).padStart(3)} ${ed.width} m ${way > 0 ? '→' : '←'} from ${lo.toFixed(0)} to ${hi.toFixed(0)}  ${marks}`);
        if (o.trace && why.length) console.log(`           ${why.join('  ')}`);
      }
    }
    world.removeRigidBody(car.body);
  }
}
