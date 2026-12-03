import * as THREE from 'three';
import type { CarSample } from '../game/types';
import { QUALITY } from '../quality';
import { playSfx } from '../sfx';
import { exitDir, type WorldGraph } from './roadGraph';
import { createInstanced, pigeonGeometry } from './agentMesh';

// Pigeon flocks pecking on junction corners; a car coming past scatters them into the sky. One InstancedMesh.

const FLOCK = 6;
const MAX_FLOCKS = 6;
const CORNER_IN = 1.2; // flock centre from both road edges
const SPREAD = 1.0; // pecking radius round the centre
const PECK_WALK = 0.15; // m/s
const SCATTER_RANGE = 12;
const SCATTER_SPEED = 4; // car speed that scares them
const FLY_SPEED = [3, 5];
const FLY_UP = [2.5, 4];
const FLY_LIFT = 1.5; // m/s² climbing
const FLY_TIME = 5; // then gone until respawn
const RESPAWN = 25; // s
const RESPAWN_DIST = 35; // ... and the car at least this far away (out of view)
const FOLDED = 0.45; // instance X scale on the ground (wings folded)
const FLAP_RATE = 26; // rad/s

const GROUND = 0;
const FLY = 1;
const GONE = 2;

type Bird = { x: number; y: number; z: number; vx: number; vy: number; vz: number; heading: number; phase: number };
type Flock = { x: number; y: number; z: number; state: number; t: number; birds: Bird[] };

export interface Birds {
  update(dt: number, car: CarSample, live: boolean): void;
  reset(): void;
}

// Sidewalk corner of node n between two of its streets (picked by node id), CORNER_IN inside both road edges;
// null when the node has no real corner (dead end, straight through).
function corner(graph: WorldGraph, n: number): { x: number; z: number } | null {
  const nd = graph.nodes[n];
  const corners: { x: number; z: number }[] = [];
  for (const e1 of nd.edges) {
    for (const e2 of nd.edges) {
      const [u, v] = [exitDir(graph, e1, n), exitDir(graph, e2, n)];
      const cross = u.x * v.z - u.z * v.x;
      if (cross < 0.5) continue; // one corner per ordered pair, and only real ones
      // The point CORNER_IN beyond both curb lines: along u by e2's half width, along v by e1's.
      const a = (graph.edges[e2].width / 2 + CORNER_IN) / cross;
      const b = (graph.edges[e1].width / 2 + CORNER_IN) / cross;
      corners.push({ x: nd.x + u.x * a + v.x * b, z: nd.z + u.z * a + v.z * b });
    }
  }
  return corners.length ? corners[n % corners.length] : null;
}

export function createBirds(scene: THREE.Scene, graph: WorldGraph, material: THREE.Material): Birds {
  const curbH = graph.map.curbH;
  // The busiest junctions nearest the middle of the map, in the order flocks are added.
  const cx = graph.nodes.reduce((s, nd) => s + nd.x, 0) / graph.nodes.length;
  const cz = graph.nodes.reduce((s, nd) => s + nd.z, 0) / graph.nodes.length;
  const spots = graph.nodes
    .filter((nd) => nd.edges.length >= 3)
    .sort((p, q) => Math.hypot(p.x - cx, p.z - cz) - Math.hypot(q.x - cx, q.z - cz))
    .map((nd) => ({ nd, c: corner(graph, nd.id) }))
    .filter((s) => s.c !== null)
    .slice(0, MAX_FLOCKS);
  const flockCount = Math.min(Math.floor(QUALITY.birds / FLOCK), spots.length);
  const mesh = createInstanced(pigeonGeometry(), material, flockCount * FLOCK, false);
  scene.add(mesh);

  const flocks: Flock[] = [];
  for (let f = 0; f < flockCount; f++) {
    const { nd, c } = spots[f];
    const birds: Bird[] = [];
    for (let b = 0; b < FLOCK; b++) birds.push({ x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, heading: 0, phase: 0 });
    flocks.push({ x: c!.x, y: nd.y + curbH, z: c!.z, state: GROUND, t: 0, birds });
  }

  function land(f: Flock) {
    f.state = GROUND;
    f.t = 0;
    for (const b of f.birds) {
      const a = Math.random() * Math.PI * 2;
      const r = Math.sqrt(Math.random()) * SPREAD;
      b.x = f.x + Math.cos(a) * r;
      b.z = f.z + Math.sin(a) * r;
      b.y = f.y;
      b.heading = Math.random() * Math.PI * 2;
      b.phase = Math.random() * 6;
    }
  }
  flocks.forEach(land);

  const m = new THREE.Matrix4();
  const hidden = new THREE.Matrix4().makeScale(0, 0, 0);
  const pos = new THREE.Vector3();
  const quat = new THREE.Quaternion();
  const euler = new THREE.Euler(0, 0, 0, 'YXZ');
  const scale = new THREE.Vector3(1, 1, 1);

  function step(f: Flock, k: number, dt: number, car: CarSample, live: boolean) {
    f.t += dt;
    const cd = Math.hypot(car.x - f.x, car.z - f.z);
    if (f.state === GROUND && car.speed > SCATTER_SPEED && cd < SCATTER_RANGE) {
      f.state = FLY;
      f.t = 0;
      for (const b of f.birds) {
        let dx = b.x - car.x + (Math.random() - 0.5) * 3;
        let dz = b.z - car.z + (Math.random() - 0.5) * 3;
        const l = Math.hypot(dx, dz) || 1;
        const v = FLY_SPEED[0] + Math.random() * (FLY_SPEED[1] - FLY_SPEED[0]);
        dx /= l;
        dz /= l;
        b.vx = dx * v;
        b.vz = dz * v;
        b.vy = FLY_UP[0] + Math.random() * (FLY_UP[1] - FLY_UP[0]);
        b.heading = Math.atan2(dx, dz);
      }
      if (live) playSfx('pigeons', Math.max(0.3, 1 - cd / SCATTER_RANGE));
    } else if (f.state === FLY && f.t > FLY_TIME) {
      f.state = GONE;
      f.t = 0;
    } else if (f.state === GONE && f.t > RESPAWN && cd > RESPAWN_DIST) {
      land(f);
    }

    for (let n = 0; n < FLOCK; n++) {
      const b = f.birds[n];
      const slot = k * FLOCK + n;
      if (f.state === GONE) {
        mesh.setMatrixAt(slot, hidden);
        continue;
      }
      let pitch = 0;
      if (f.state === GROUND) {
        b.phase += dt * 6;
        b.heading += Math.sin(b.phase * 0.37) * dt; // meander
        b.x += Math.sin(b.heading) * PECK_WALK * dt;
        b.z += Math.cos(b.heading) * PECK_WALK * dt;
        if (Math.hypot(b.x - f.x, b.z - f.z) > SPREAD) b.heading = Math.atan2(f.x - b.x, f.z - b.z);
        pitch = Math.max(0, Math.sin(b.phase)) * 0.6; // pecking
        scale.x = FOLDED;
      } else {
        b.vy += FLY_LIFT * dt;
        b.x += b.vx * dt;
        b.y += b.vy * dt;
        b.z += b.vz * dt;
        b.phase += dt * FLAP_RATE;
        pitch = -0.25;
        scale.x = 0.7 + 0.5 * Math.sin(b.phase);
      }
      euler.set(pitch, b.heading, 0);
      quat.setFromEuler(euler);
      pos.set(b.x, b.y, b.z);
      mesh.setMatrixAt(slot, m.compose(pos, quat, scale));
    }
  }

  return {
    update(dt, car, live) {
      for (let k = 0; k < flocks.length; k++) step(flocks[k], k, dt, car, live);
      mesh.instanceMatrix.needsUpdate = true;
    },
    reset() {
      flocks.forEach(land);
    },
  };
}
