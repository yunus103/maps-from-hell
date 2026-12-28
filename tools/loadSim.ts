// What the road does to every load (game/loads.ts), on the real car physics: the same 10-turn trip driven carefully,
// normally and wildly. Prints the tip each one costs. node tools/runSim.mjs loads
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { Car } from '../src/car';
import type { DriveInput } from '../src/input';
import { createLoad } from '../src/game/load';
import { arrival, lossLira, newLoad, stepLoad } from '../src/game/loads';
import { ITEMS } from '../src/game/orders';
import type { ActiveOrder, CarSample, ItemDef } from '../src/game/types';

const DT = 1 / 60;
const RUNS = 40;
const EXPECTED = 95; // s, what the job's clock allows for this trip
const TIP_MAX = 20;

// hits: crashes (m/s) over the trip, at random moments.
type Driver = { name: string; straight: number; corner: number; drift: boolean; hits: number[] };
const DRIVERS: Driver[] = [
  { name: 'careful', straight: 12, corner: 6, drift: false, hits: [] },
  { name: 'normal', straight: 17, corner: 9.5, drift: false, hits: [5] },
  { name: 'wild', straight: 24, corner: 15, drift: true, hits: [5, 8, 11, 6] },
];
const TURNS = [1, -1, 1, 1, -1, 1, -1, -1, 1, -1];
const LEG = 95; // m between turns

// One frame per entry, impacts left at 0: the hits are dealt out per run.
function trip(d: Driver, item?: ItemDef) {
  const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  world.timestep = DT;
  world.createCollider(RAPIER.ColliderDesc.cuboid(5000, 0.1, 5000).setTranslation(0, -0.1, 0));
  const car = new Car(world, new THREE.Scene());
  const load = createLoad(car.model);
  if (item) load.setLoad('heavy');
  const state = item && newLoad(item, 1);
  const input: DriveInput = { steer: 0, throttle: 0, brake: 0, handbrake: false, reset: false };
  const fwd = new THREE.Vector3();
  const q = new THREE.Quaternion();
  const out: CarSample[] = [];
  let peak = 0;
  const step = () => {
    car.step(input, DT);
    load.step(car.body, car.stats, input, DT);
    world.step();
    const p = car.body.translation();
    const v = car.body.linvel();
    const r = car.body.rotation();
    fwd.set(0, 0, 1).applyQuaternion(q.set(r.x, r.y, r.z, r.w));
    const s = car.stats;
    const sample: CarSample = { x: p.x, z: p.z, vx: v.x, vz: v.z, heading: Math.atan2(fwd.x, fwd.z), speed: s.speed, impact: 0, drifting: s.drifting, beta: s.beta, driftTime: s.driftTime };
    out.push(sample);
    if (state) {
      stepLoad(order(item!, state), state, sample, DT, 1, 1);
      load.update(DT, 0, state);
      peak = Math.max(peak, Math.abs(state.lean));
    }
    return sample;
  };
  const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
  let goal = 0;
  for (const dir of TURNS) {
    let s = step();
    const from = { x: s.x, z: s.z };
    for (let i = 0; i < 60 * 40; i++) {
      const left = LEG - Math.hypot(s.x - from.x, s.z - from.z);
      if (left <= 0) break;
      const allowed = Math.min(d.straight, Math.sqrt(d.corner ** 2 + 2 * 5 * left)); // brakes at 5 m/s²
      input.throttle = s.speed < allowed - 0.3 ? 1 : 0;
      input.brake = s.speed > allowed + 0.6 ? 0.7 : 0;
      input.steer = Math.max(-0.5, Math.min(0.5, wrap(goal - s.heading) * 2));
      s = step();
    }
    goal = wrap(goal + dir * (Math.PI / 2));
    input.brake = 0;
    for (let i = 0; i < 60 * 6 && Math.abs(wrap(goal - s.heading)) > 0.15; i++) {
      input.steer = dir * Math.min(1, Math.abs(wrap(goal - s.heading)) * 2.5);
      input.throttle = s.speed < d.corner ? 0.6 : 0;
      input.handbrake = d.drift && i < 18;
      s = step();
    }
    input.handbrake = false;
  }
  return { frames: out, peak };
}

function order(item: ItemDef, load: ReturnType<typeof newLoad>, elapsed = 0): ActiveOrder {
  return { offer: { item, expectedTime: EXPECTED }, phase: 'toDropoff', elapsed, tip: 60, packageHealth: 100, load, loadLoss: 0, passengerTip: 0 } as unknown as ActiveOrder;
}

function deliver(item: ItemDef, frames: CarSample[], hits: number[]) {
  const load = newLoad(item, Math.floor(Math.random() * 6))!;
  const o = order(item, load);
  const at = new Map(hits.map((h) => [Math.floor(Math.random() * frames.length), h]));
  let lira = 0;
  let thumps = 0;
  frames.forEach((f, i) => {
    o.elapsed = i * DT;
    const b = stepLoad(o, load, { ...f, impact: at.get(i) ?? 0 }, DT, 1, 1);
    if (b?.lost) lira += lossLira(load, b.lost);
    if (b?.what === 'thump') thumps++;
  });
  return { tip: Math.min(TIP_MAX, lira), raw: lira, left: load.left, arrived: arrival(load), thumps };
}

export async function run() {
  await RAPIER.init();
  const trips = DRIVERS.map((d) => ({ d, ...trip(d) }));
  console.table(trips.map(({ d, frames }) => {
    const pull = frames.map((f, i) => (i ? Math.abs(Math.atan2(Math.sin(f.heading - frames[i - 1].heading), Math.cos(f.heading - frames[i - 1].heading)) / DT) * f.speed : 0)).sort((a, b) => a - b);
    return { driver: d.name, seconds: Math.round(frames.length * DT), 'sideways p90 m/s²': pull[Math.floor(pull.length * 0.9)].toFixed(1), 'p98': pull[Math.floor(pull.length * 0.98)].toFixed(1), drifting: `${Math.round((100 * frames.filter((f) => f.drifting).length) / frames.length)}%` };
  }));
  const loads = [...new Map(ITEMS.filter((i) => newLoad(i, 1)).map((i) => [newLoad(i, 1)!.soul, i])).values()];
  let bad = 0;
  console.table(loads.map((item) => {
    const row: Record<string, string> = { load: `${newLoad(item, 1)!.soul} (${item.id})` };
    const mean: number[] = [];
    for (const { d, frames } of trips) {
      const runs = Array.from({ length: RUNS }, () => deliver(item, frames, d.hits));
      const avg = (f: (r: (typeof runs)[number]) => number) => runs.reduce((a, r) => a + f(r), 0) / RUNS;
      mean.push(avg((r) => r.tip));
      const tally = (['fine', 'battered', 'mess'] as const).map((a) => runs.filter((r) => r.arrived === a).length).join('/');
      row[d.name] = `−${avg((r) => r.tip).toFixed(1)} ₺ (max ${Math.max(...runs.map((r) => r.tip))}, uncapped ${Math.max(...runs.map((r) => r.raw))}) left ${avg((r) => r.left).toFixed(1)} · ${tally}${runs[0].thumps ? ` · ${avg((r) => r.thumps).toFixed(0)} thumps` : ''}`;
    }
    if (mean[2] <= mean[0]) bad++;
    return row;
  }));
  console.log(`loads where wild does not cost more than careful: ${bad}`);
  // The heavy load's pull on the car: how far the same inputs carry it off the unloaded line.
  const crate = ITEMS.find((i) => i.id === 'rice')!;
  console.table(DRIVERS.map((d, i) => {
    const a = trips[i].frames;
    const { frames: b, peak } = trip(d, crate);
    return { driver: d.name, 'trip s, empty': (a.length * DT).toFixed(1), 'trip s, loaded': (b.length * DT).toFixed(1), 'peak swing': peak.toFixed(2) };
  }));
}
