// Drive QA: an autopilot that drives every street of the loaded map in the real game (physics, streamed colliders,
// optional traffic) and logs where the car gets stuck, hits something, leaves the road or falls through.
// Dev only, never imported by the game. Needs ?dev (window.__mfh) and the sink for output files:
//   node tools/map/driveQA.sink.mjs            (writes into assets/raw/map/review/besiktas)
//   open http://localhost:5176/?dev&map=besiktas, then in the page console / browser JS tool:
//   const q = await import('/tools/map/driveQA.ts'); q.start();          // edge cover tour (resumes after a reload)
//   q.status()  ·  q.stop()  ·  q.startFakes()  ·  q.startTraffic(60)  ·  q.save()
// The harness steps the physics itself at a fixed 1/60 s (car.step + world.step + cityStream.focus) in short
// synchronous slices, so it doesn't depend on requestAnimationFrame: a hidden or throttled tab drives the same.
// The game's own loop stays on the title screen (no physics there), so the two never double-step.
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { cityStream } from '../../src/world/cityMap';
import { blockerT } from '../../src/world/traps';
import { buildPiece, type SetPiece } from '../../src/world/blockers';
import { AGENT_GROUPS } from '../../src/world/agentMesh';
import { setback, type WorldGraph } from '../../src/world/roadGraph';
import type { BlockerKind, RoadEdge } from '../../src/game/types';

/* eslint-disable @typescript-eslint/no-explicit-any */
const M = (window as any).__mfh;
const graph: WorldGraph = M.graph;
const car: any = M.car;
const world: any = car.world;

const SINK = 'http://localhost:5199/?name=';
const STORE = 'mfh.driveqa.v1';
const DT = 1 / 60;
const STEP = 1; // m between path samples
const V_MAX = 13; // m/s (~47 km/h) on straights
const A_LAT = 3.5; // m/s² allowed in curves
const BRAKE = 3; // m/s² planned deceleration
const WHEELBASE = 2.6;
const MAX_STEER = (35 * Math.PI) / 180; // car.ts maxSteerDeg
const STUCK_V = 2 / 3.6;
const STUCK_T = 3;
const OFFROAD_PAD = 1.5;
const STUCK_PROGRESS_T = 4; // s without path progress = stuck
const CURB_CLEAR = 4; // m from the curb to the lane centre: clear of parked cars at the curb (narrow streets: centre)
const BUMP_LOG = 6; // m/s: a hit with no body contact this hard is a step / seam in the road surface
const RESET_PAD = 8; // m past the road edge: give up and put the car back on the path
const IMPACT_LOG = 3; // m/s of velocity change (car.stats.impact) worth logging
const UTURN = (140 * Math.PI) / 180;
const ROUNDABOUT_DEGREE = 5; // trafficPaths.ts: a node with ≥ 5 streets drives as a roundabout
const SLICE_MS = 250; // wall time per synchronous slice before yielding to the event loop (fetches, tile builds)
const FAKE_V = 12.5; // m/s (45 km/h) fake-street approach

type Issue = { type: string; edge: number; node?: number; x: number; y: number; z: number; t: number; detail?: string; shot?: string };
type EdgeResult = { id: number; a: number; b: number; district: string; length: number; width: number; oneWay: boolean; places: string[]; driven: number; issues: number };
export type Trav = { edge: number; from: number; to: number };

const r1 = (v: number) => Math.round(v * 10) / 10;
export const angDiff = (a: number, b: number) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));
const placesOn = (id: number) => graph.map.places.filter((p) => p.edge === id).map((p) => p.name.en);

// ---------- Tour: every edge at least once in a legal direction ----------

function legal(e: RoadEdge, from: number) {
  return !e.oneWay || e.a === from;
}
function exitHeading(e: RoadEdge, to: number) {
  const p = e.pts, n = p.length;
  const [u, v] = to === e.b ? [p[n - 2], p[n - 1]] : [p[1], p[0]];
  return Math.atan2(v[0] - u[0], v[2] - u[2]);
}
function entryHeading(e: RoadEdge, from: number) {
  const p = e.pts, n = p.length;
  const [u, v] = from === e.a ? [p[0], p[1]] : [p[n - 1], p[n - 2]];
  return Math.atan2(v[0] - u[0], v[2] - u[2]);
}

function buildTour(start: number): { tour: Trav[]; unreachable: number[] } {
  const done = new Set<number>();
  const tour: Trav[] = [];
  let cur = start;
  let prev = null as Trav | null;
  const go = (id: number, from: number) => {
    const t = { edge: id, from, to: graph.other(id, from) };
    tour.push(t);
    done.add(id);
    prev = t;
    cur = t.to;
  };
  for (let guard = 0; guard < graph.edges.length * 20 && done.size < graph.edges.length; guard++) {
    const p = prev as Trav | null;
    const h = p ? exitHeading(graph.edges[p.edge], p.to) : 0;
    const open = graph.nodes[cur].edges.filter((id) => !done.has(id) && legal(graph.edges[id], cur));
    if (open.length) {
      // Straightest continuation first; a U-turn only when nothing else is left.
      open.sort((x, y) => (p ? angDiff(entryHeading(graph.edges[x], cur), h) - angDiff(entryHeading(graph.edges[y], cur), h) : 0));
      go(open[0], cur);
      continue;
    }
    // Dijkstra over legal directions to the nearest node with an undriven legal edge.
    const dist = new Map<number, number>([[cur, 0]]);
    const via = new Map<number, Trav>();
    const queue = [cur];
    let target = -1;
    while (queue.length) {
      queue.sort((x, y) => dist.get(x)! - dist.get(y)!);
      const n = queue.shift()!;
      if (graph.nodes[n].edges.some((id) => !done.has(id) && legal(graph.edges[id], n))) {
        target = n;
        break;
      }
      for (const id of graph.nodes[n].edges) {
        const e = graph.edges[id];
        if (!legal(e, n)) continue;
        const o = graph.other(id, n);
        const d = dist.get(n)! + e.length;
        if (d < (dist.get(o) ?? Infinity)) {
          if (!dist.has(o)) queue.push(o);
          dist.set(o, d);
          via.set(o, { edge: id, from: n, to: o });
        }
      }
    }
    if (target < 0) break;
    const path: Trav[] = [];
    for (let n = target; n !== cur; n = via.get(n)!.from) path.unshift(via.get(n)!);
    for (const t of path) go(t.edge, t.from);
  }
  const unreachable = graph.edges.filter((e) => !done.has(e.id)).map((e) => e.id);
  return { tour, unreachable };
}

// ---------- Path: lane-centre polyline through the tour, 1 m samples ----------

export type Path = { x: number[]; y: number[]; z: number[]; trav: number[]; vmax: number[]; start: number[]; jump: boolean[] };

// Wide streets: the right lane's centre (a little in, clear of the splitter islands at roundabout entries);
// narrower ones: CURB_CLEAR from the curb, the centre line on narrow streets with cars parked both sides.
export function lane(e: RoadEdge) {
  if (e.oneWay) return 0;
  return e.width >= 12 ? e.width / 4 - 0.3 : Math.max(0, Math.min(e.width / 4, e.width / 2 - CURB_CLEAR));
}
function travPoints(t: Trav): [number, number, number][] {
  const e = graph.edges[t.edge];
  const fwd = t.from === e.a;
  const trimA = Math.min(graph.nodes[t.from].radius * 0.6, e.length * 0.3);
  const trimB = Math.min(graph.nodes[t.to].radius * 0.6, e.length * 0.3);
  const n = Math.max(2, Math.ceil((e.length - trimA - trimB) / STEP));
  const out: [number, number, number][] = [];
  for (let i = 0; i <= n; i++) {
    const s = trimA + ((e.length - trimA - trimB) * i) / n;
    const tt = fwd ? s / e.length : 1 - s / e.length;
    // Right of travel: −lateral going a→b, +lateral going b→a.
    const p = graph.sample(e.id, tt, fwd ? -lane(e) : lane(e));
    out.push([p.x, p.y, p.z]);
  }
  return out;
}

export function buildPath(tour: Trav[]): Path {
  const P: Path = { x: [], y: [], z: [], trav: [], vmax: [], start: [], jump: [] };
  const push = (p: number[], i: number) => {
    P.x.push(p[0]);
    P.y.push(p[1]);
    P.z.push(p[2]);
    P.trav.push(i);
  };
  tour.forEach((t, i) => {
    const pts = travPoints(t);
    const prevT = tour[i - 1];
    const jump = !!prevT && angDiff(exitHeading(graph.edges[prevT.edge], prevT.to), entryHeading(graph.edges[t.edge], t.from)) > UTURN;
    P.jump.push(jump);
    // Junction connector from the last edge's end to this one's start (skipped on a U-turn: the car is teleported).
    const node = graph.nodes[t.from];
    if (prevT && !jump && P.x.length && node.edges.length >= ROUNDABOUT_DEGREE) {
      // Roundabout (trafficPaths.ts rule): circulate on the ring, centre on the left, angle decreasing.
      const k = P.x.length - 1;
      const R = Math.max(node.radius * 0.78, 5); // mid-way between the island (traffic ring ~0.6 r) and the outer kerb
      const a0 = Math.atan2(P.z[k] - node.z, P.x[k] - node.x) - 0.35;
      const a2 = Math.atan2(pts[0][2] - node.z, pts[0][0] - node.x) + 0.35;
      let sweep = a0 - a2;
      while (sweep < 0.3) sweep += Math.PI * 2;
      while (sweep > Math.PI * 2 + 0.3) sweep -= Math.PI * 2;
      const n = Math.max(2, Math.ceil((sweep * R) / STEP));
      for (let j = 0; j <= n; j++) {
        const a = a0 - (sweep * j) / n;
        push([node.x + Math.cos(a) * R, node.y, node.z + Math.sin(a) * R], i);
      }
    } else if (prevT && !jump && P.x.length) {
      const k = P.x.length - 1;
      const [x0, y0, z0] = [P.x[k], P.y[k], P.z[k]];
      const d = Math.hypot(pts[0][0] - x0, pts[0][2] - z0);
      const n = Math.floor(d / STEP);
      for (let j = 1; j < n; j++) push([x0 + ((pts[0][0] - x0) * j) / n, y0 + ((pts[0][1] - y0) * j) / n, z0 + ((pts[0][2] - z0) * j) / n], i);
    }
    P.start.push(P.x.length);
    for (const p of pts) push(p, i);
  });
  // Speed limit per sample from the local curvature (heading change over ±4 m).
  const N = P.x.length;
  for (let i = 0; i < N; i++) {
    const a = Math.max(0, i - 4), b = Math.min(N - 1, i + 4);
    const m = Math.min(Math.max(i, 1), N - 2);
    const h1 = Math.atan2(P.x[m] - P.x[a], P.z[m] - P.z[a]);
    const h2 = Math.atan2(P.x[b] - P.x[m], P.z[b] - P.z[m]);
    const len = Math.max(1, b - a);
    const k = angDiff(h1, h2) / len;
    P.vmax.push(Math.max(3, Math.min(V_MAX, Math.sqrt(A_LAT / Math.max(k, 1e-4)))));
  }
  return P;
}

// ---------- State ----------

type Store = { trav: number; results: EdgeResult[]; issues: Issue[]; simT: number; shots: string[]; finished: boolean };

const { tour, unreachable } = buildTour(graph.nearestNode(graph.map.spawn.x, graph.map.spawn.z));
const path = buildPath(tour);

function freshStore(): Store {
  return {
    trav: 0,
    simT: 0,
    finished: false,
    shots: [],
    issues: [],
    results: graph.edges.map((e) => ({
      id: e.id, a: e.a, b: e.b, district: e.district, length: r1(e.length), width: e.width, oneWay: e.oneWay, places: placesOn(e.id), driven: 0, issues: 0,
    })),
  };
}
let S: Store = (() => {
  try {
    const s = JSON.parse(localStorage.getItem(STORE) ?? 'null');
    if (s && s.results?.length === graph.edges.length) return s as Store;
  } catch {
    /* fresh */
  }
  return freshStore();
})();
const persist = () => localStorage.setItem(STORE, JSON.stringify(S));

let running = false;
let stopFlag = false;
let traffic = false; // ambient city updated each step; contacts with agents (NPC cars, peds, props) not counted
let note = '';
const fakes: any[] = [];
const trafficLog: { simT: number; travs: number; issues: Issue[]; agentHits: number } = { simT: 0, travs: 0, issues: [], agentHits: 0 };

// ---------- Car helpers ----------

const fwd = { x: 0, z: 1 };
function carState() {
  const t = car.body.translation();
  const v = car.body.linvel();
  const r = car.body.rotation();
  fwd.x = 2 * (r.x * r.z + r.w * r.y);
  fwd.z = 1 - 2 * (r.x * r.x + r.y * r.y);
  const l = Math.hypot(fwd.x, fwd.z) || 1;
  fwd.x /= l;
  fwd.z /= l;
  return { x: t.x, y: t.y, z: t.z, vx: v.x, vz: v.z, v: Math.hypot(v.x, v.z), heading: Math.atan2(fwd.x, fwd.z) };
}

async function placeCar(x: number, y: number, z: number, heading: number, speed = 0) {
  if (!cityStream.placeNow(x, z)) await cityStream.placeAt(x, z);
  car.place(x, z, heading, y + 0.5);
  if (speed) {
    const v = { x: Math.sin(heading) * speed, y: 0, z: Math.cos(heading) * speed };
    car.body.setLinvel(v, true);
    car.lastVel.set(v.x, v.y, v.z);
  }
  car.syncVisual(1);
}

async function placeOnPath(i: number, speed = 0) {
  i = Math.min(Math.max(i, 0), path.x.length - 2);
  const h = Math.atan2(path.x[i + 1] - path.x[i], path.z[i + 1] - path.z[i]);
  await placeCar(path.x[i], path.y[i], path.z[i], h, speed);
}

// Distance from (x, z) to edge e's centreline.
function edgeDist(e: RoadEdge, x: number, z: number) {
  let best = Infinity;
  for (let i = 1; i < e.pts.length; i++) {
    const p = e.pts[i - 1], q = e.pts[i];
    const dx = q[0] - p[0], dz = q[2] - p[2];
    const l2 = dx * dx + dz * dz;
    const u = l2 > 0 ? Math.min(Math.max(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0), 1) : 0;
    best = Math.min(best, Math.hypot(p[0] + dx * u - x, p[2] + dz * u - z));
  }
  return best;
}
// Distance to the nearest edge (any), so a car on a junction or a neighbouring street doesn't count as off road.
function roadDist(x: number, z: number) {
  let best = Infinity;
  for (const e of graph.edges) best = Math.min(best, edgeDist(e, x, z) - e.width / 2);
  for (const n of graph.nodes) best = Math.min(best, Math.hypot(n.x - x, n.z - z) - n.radius);
  return best;
}
function nodeNear(x: number, z: number) {
  const n = graph.nodes.find((n) => Math.hypot(n.x - x, n.z - z) < n.radius + 3);
  return n?.id;
}

// What the car body touches: colliders intersecting its box grown 15 cm sideways and lengthwise (narrow-phase pairs
// proved unreliable one step after a hit). The road under the wheels doesn't reach the chassis box.
function contacts(): { agent: boolean; what: string; handle: number }[] {
  const out: { agent: boolean; what: string; handle: number }[] = [];
  const own = car.collider;
  const sh = own.shape;
  const grown = new RAPIER.RoundCuboid(sh.halfExtents.x + 0.15, sh.halfExtents.y, sh.halfExtents.z + 0.15, sh.borderRadius ?? 0);
  world.intersectionsWithShape(own.translation(), own.rotation(), grown, (other: any) => {
    const groups = other.collisionGroups();
    const body = other.parent();
    const agent = groups === AGENT_GROUPS || (body && !body.isFixed());
    const p = other.translation();
    const he = other.shape?.halfExtents;
    const kind = other.shape.type === RAPIER.ShapeType.TriMesh ? 'city mesh' : he ? `box ${r1(he.x * 2)}x${r1(he.y * 2)}x${r1(he.z * 2)}` : `shape ${other.shape.type}`;
    const who = groups === AGENT_GROUPS && !body ? 'parked car/static prop' : agent ? (body?.isKinematic() ? 'traffic' : 'dynamic agent/prop') : 'static';
    out.push({ handle: other.handle, agent: !!body && !body.isFixed(), what: `${who} ${kind} at ${r1(p.x)},${r1(p.y)},${r1(p.z)}` });
    return true;
  }, undefined, undefined, undefined, car.body);
  return out;
}

// ---------- Screenshots ----------

const camPos = new THREE.Vector3();
const look = new THREE.Vector3();
async function shot(name: string, back = 7, up = 2.8) {
  const s = carState();
  await cityStream.placeAt(s.x, s.z);
  car.syncVisual(1);
  camPos.set(s.x - fwd.x * back, s.y + up, s.z - fwd.z * back);
  look.set(s.x + fwd.x * 6, s.y + 1, s.z + fwd.z * 6);
  M.camera.position.copy(camPos);
  M.camera.lookAt(look);
  M.camera.updateMatrixWorld();
  M.lighting.follow(car.model.group.position, M.camera);
  M.post.render(DT);
  const url = M.renderer.domElement.toDataURL('image/png');
  await send(name, url);
  return name;
}

async function send(name: string, body: string) {
  try {
    await fetch(SINK + name, { method: 'POST', body });
  } catch {
    note = `sink unreachable for ${name}`;
  }
}

const tick = () => new Promise<void>((r) => {
  const ch = new MessageChannel();
  ch.port1.onmessage = () => r();
  ch.port2.postMessage(0);
});

// ---------- Driver ----------

const input = { steer: 0, throttle: 0, brake: 0, handbrake: false, reset: false };
let shotBudget = 8;

function steerTo(s: ReturnType<typeof carState>, tx: number, tz: number, ld: number) {
  const dx = tx - s.x, dz = tz - s.z;
  // Left of travel is (fz, −fx); steer +1 = full left.
  const alpha = Math.atan2(dx * fwd.z - dz * fwd.x, dx * fwd.x + dz * fwd.z);
  const delta = Math.atan((2 * WHEELBASE * Math.sin(alpha)) / ld);
  const eff = MAX_STEER * (1 - 0.6 * Math.min(s.v / 30, 1));
  return Math.max(-1, Math.min(1, delta / eff));
}
function pedals(v: number, target: number) {
  const e = target - v;
  input.throttle = e > 0 ? Math.min(1, 0.15 + e * 0.5) : 0;
  input.brake = e < -0.8 ? Math.min(1, -e * 0.3) : 0;
}

function sampleCar(s: ReturnType<typeof carState>) {
  return { x: s.x, z: s.z, vx: s.vx, vz: s.vz, heading: s.heading, speed: s.v, impact: car.stats.impact, drifting: false, beta: 0, driftTime: 0 };
}

// car.step measures the hit of the previous world step (velocity change beyond its own forces), so the contacts
// that caused it are read before the next world.step clears them.
let stepImpact = 0;
let stepContacts: ReturnType<typeof contacts> = [];
function physicsStep() {
  car.step(input, DT);
  stepImpact = car.stats.impact;
  stepContacts = stepImpact >= IMPACT_LOG ? contacts() : [];
  world.step();
  const s = carState();
  cityStream.focus(s.x, s.z, s.vx, s.vz);
  if (traffic) M.game.city.update(DT, sampleCar(s), true);
  return s;
}

// The harness runs faster than real time, so the stream's own budgeted collider ring can fall behind: colliders
// around a point ahead on the path are forced in (and fetched if missing) before the car gets there.
async function guardColliders(idx: number) {
  const j = Math.min(idx + 25, path.x.length - 1);
  for (const k of [idx, j]) if (!cityStream.placeNow(path.x[k], path.z[k])) await cityStream.placeAt(path.x[k], path.z[k]);
}

// After a fall: is there a road collider at the path height here at all (a hole) or did the car pass through one?
function surfaceAt(x: number, y: number, z: number) {
  const ray = new RAPIER.Ray({ x, y: y + 4, z }, { x: 0, y: -1, z: 0 });
  const F = RAPIER.QueryFilterFlags;
  const h = world.castRay(ray, 8, true, F.EXCLUDE_KINEMATIC | F.EXCLUDE_DYNAMIC | F.EXCLUDE_SENSORS);
  return h ? `surface at y ${r1(y + 4 - h.timeOfImpact)}` : 'no collider within 4 m of the road height (hole)';
}

function issue(list: Issue[], type: string, edge: number, s: { x: number; y: number; z: number }, detail?: string): Issue {
  const it: Issue = { type, edge, node: nodeNear(s.x, s.z), x: r1(s.x), y: r1(s.y), z: r1(s.z), t: r1(S.simT), detail };
  list.push(it);
  if (list === S.issues) S.results[edge].issues++;
  return it;
}

// Drives the path from tour index `from` to `to` (exclusive). Issues go to `list`.
async function drivePath(from: number, to: number, list: Issue[], onTrav: (i: number) => void) {
  let i = from;
  let idx = path.start[i];
  await placeOnPath(idx);
  let stuckT = 0, travT = 0, resets = 0, guardT = 0;
  await guardColliders(idx);
  let offLogged = -1, hitCooldown = 0, stuckProgressT = 0, lastProgressIdx = idx;
  let wall = performance.now();
  const end = to >= tour.length ? path.x.length - 1 : path.start[to];
  while (i < to && !stopFlag) {
    const s = physicsStep();
    S.simT += DT;
    travT += DT;
    hitCooldown -= DT;
    // Progress: nearest path sample a little ahead of the last one.
    let best = idx, bd = Infinity;
    for (let j = idx; j < Math.min(idx + 40, path.x.length); j++) {
      const d = (path.x[j] - s.x) ** 2 + (path.z[j] - s.z) ** 2;
      if (d < bd) [bd, best] = [d, j];
    }
    idx = best;
    guardT -= DT;
    if (guardT <= 0) {
      guardT = 0.25;
      await guardColliders(idx);
    }
    const cur = path.trav[idx];
    const edge = tour[cur].edge;
    const e = graph.edges[edge];
    // Finished travs (the connector into the next one belongs to the next).
    // Before a U-turn teleport the next edge's samples run back over this one (other lane), so the end can't be
    // reached by snapping onto them: within 3 samples of the end counts, or the car overshoots into the junction.
    const done = (k: number) => (k + 1 >= tour.length ? idx >= path.x.length - 2 : idx >= path.start[k + 1] - (path.jump[k + 1] ? 3 : 0));
    while (i < to && done(i)) {
      S.results[tour[i].edge].driven++;
      onTrav(i);
      i++;
      travT = 0;
      resets = 0;
      if (i < to && path.jump[i]) {
        // U-turn at the node: teleport to the next edge's start.
        idx = path.start[i];
        await placeOnPath(idx);
      }
    }
    if (i >= to || idx >= end) break;

    const ld = Math.max(5, Math.min(14, 4 + 0.6 * s.v));
    const ti = Math.min(idx + Math.round(ld / STEP), path.x.length - 1);
    input.steer = steerTo(s, path.x[ti], path.z[ti], ld);
    let target = V_MAX;
    for (let j = idx; j < Math.min(idx + 60, path.x.length); j++) target = Math.min(target, Math.sqrt(path.vmax[j] ** 2 + 2 * BRAKE * (j - idx) * STEP));
    pedals(s.v, target);

    // Collisions.
    const imp = stepImpact;
    const cs = stepContacts;
    if (imp >= IMPACT_LOG && hitCooldown <= 0) {
      const real = cs.filter((c) => !(traffic && c.agent));
      if (traffic && cs.some((c) => c.agent)) trafficLog.agentHits++;
      if (real.length || (!cs.length && imp >= BUMP_LOG)) {
        const onRoad = edgeDist(e, s.x, s.z) <= e.width / 2;
        const type = !cs.length ? 'bump' : onRoad ? 'collision-on-road' : 'collision-off-path';
        const it = issue(list, type, edge, s, `impact ${r1(imp)} m/s at ${r1(s.v * 3.6)} km/h; ${real.map((c) => c.what).join(' | ') || 'no body contact (wheels hit a step/seam)'}`);
        if (shotBudget > 0 && imp >= 5) {
          shotBudget--;
          it.shot = await shot(`driveqa_hit_${edge}_${S.issues.length}.png`);
          S.shots.push(it.shot);
        }
        hitCooldown = 1.5;
      }
    }
    // Off road (relative to every road, so junctions and neighbouring streets count as road).
    const off = roadDist(s.x, s.z);
    if (off > OFFROAD_PAD && offLogged !== cur) {
      offLogged = cur;
      issue(list, 'left-road', edge, s, `${r1(off)} m past the road edge`);
    }
    // Fell through / under the road.
    const fell = s.y < path.y[idx] - 3 || s.y < -3;
    // Stuck.
    stuckT = s.v < STUCK_V && input.throttle > 0.3 ? stuckT + DT : 0;
    if (idx > lastProgressIdx) {
      lastProgressIdx = idx;
      stuckProgressT = 0;
    } else stuckProgressT += DT;
    const noProgress = stuckProgressT > STUCK_PROGRESS_T;
    const lost = off > RESET_PAD;
    if (fell || stuckT > STUCK_T || noProgress || lost || travT > 120) {
      const type = fell ? 'fell' : stuckT > STUCK_T || noProgress ? 'stuck' : lost ? 'lost-path' : 'timeout';
      const why = fell ? surfaceAt(path.x[idx], path.y[idx], path.z[idx]) : contacts().map((c) => c.what).join(' | ') || 'no body contact';
      const it = issue(list, type, edge, s, `${r1(s.v * 3.6)} km/h, y ${r1(s.y)} vs road ${r1(path.y[idx])}; ${why}`);
      if (shotBudget > 0 && type !== 'timeout') {
        shotBudget--;
        it.shot = await shot(`driveqa_${type}_${edge}_${S.issues.length}.png`);
        S.shots.push(it.shot);
      }
      resets++;
      stuckT = 0;
      stuckProgressT = 0;
      if (resets >= 3 || travT > 120) {
        issue(list, 'abandoned', edge, s, 'skipped to the next street after 3 resets');
        i++;
        if (i >= to) break;
        idx = path.start[i];
        travT = 0;
        resets = 0;
      } else idx = Math.min(idx + 12, path.x.length - 2);
      lastProgressIdx = idx;
      await placeOnPath(idx);
    }

    if (performance.now() - wall > SLICE_MS) {
      persist();
      await tick();
      wall = performance.now();
    }
  }
  input.throttle = 0;
  input.brake = 1;
  return i;
}

// ---------- Public ----------

export function status() {
  const driven = S.results.filter((r) => r.driven > 0).length;
  return {
    running, note, trav: S.trav, tour: tour.length, edges: graph.edges.length, driven, unreachable, simT: r1(S.simT), issues: S.issues.length,
    lastIssues: S.issues.slice(-5), fps: 0, finished: S.finished, fakes: fakes.length, traffic: trafficLog,
  };
}
export function stop() {
  stopFlag = true;
}
export function reset() {
  S = freshStore();
  persist();
}

// The boot layout's fake streets are live even on the title: their blocker colliders (a box spanning the street at
// blockerX/Z) are switched off for the cover run, so a planned blocker isn't reported as a map bug.
function disableLayoutBlockers() {
  let n = 0;
  for (const e of graph.edges) {
    if (!e.fake) continue;
    const half = e.width / 2 + graph.map.sidewalk;
    world.colliders.forEach((o: any) => {
      const t = o.translation(), he = o.shape?.halfExtents;
      if (!o.parent() && he && Math.abs(he.x - half) < 0.01 && Math.hypot(t.x - e.blockerX, t.z - e.blockerZ) < 1 && o.isEnabled()) {
        o.setEnabled(false);
        n++;
      }
    });
  }
  M.scene.traverse((o: any) => {
    if (typeof o.name === 'string' && o.name.startsWith('trap-')) o.visible = false;
  });
  return n;
}

export async function start(opts: { to?: number } = {}) {
  if (running) return 'already running';
  note = `layout blockers disabled: ${disableLayoutBlockers()}`;
  running = true;
  stopFlag = false;
  traffic = false;
  M.game?.city.setDensity(0);
  const to = Math.min(opts.to ?? tour.length, tour.length);
  (async () => {
    try {
      while (S.trav < to && !stopFlag) {
        const next = await drivePath(S.trav, to, S.issues, (i) => {
          S.trav = i + 1;
          if (S.trav % 10 === 0) void save();
        });
        S.trav = Math.max(S.trav, next);
      }
      S.finished = S.trav >= tour.length;
      persist();
      await save();
    } catch (err) {
      note = `error: ${(err as Error).stack ?? err}`;
    } finally {
      running = false;
    }
  })();
  return status();
}

// Traffic run: free-drive density ambient city on, `travs` tour steps from the middle of the tour.
export async function startTraffic(travs = 40, from = Math.floor(tour.length / 3)) {
  if (running) return 'already running';
  running = true;
  stopFlag = false;
  traffic = true;
  const city = M.game.city;
  (async () => {
    try {
      const i0 = path.start[from];
      city.setDensity(1);
      city.reset(path.x[i0], path.z[i0]);
      const t0 = S.simT;
      await drivePath(from, Math.min(tour.length, from + travs), trafficLog.issues, () => trafficLog.travs++);
      trafficLog.simT = r1(S.simT - t0);
      await shot('driveqa_traffic.png');
      await save();
    } catch (err) {
      note = `error: ${(err as Error).stack ?? err}`;
    } finally {
      traffic = false;
      city.setDensity(0);
      running = false;
    }
  })();
  return status();
}

// Fake-street candidates: each blocker built on its own at the spot traps.ts picks (kind as a random layout would
// show it), then approached at 45 km/h from each end's junction mouth. Logged: hit or not, speed at the hit, whether
// the blocker is in line of sight 30 m and 15 m before it, how far the street bends before it, and whether a static
// collider (building) overlaps the blocker's box.
const SHORT = 55, LATE: BlockerKind[] = ['wedding', 'van'];
function poolKind(kinds: BlockerKind[], e: RoadEdge): BlockerKind {
  const k = kinds[0];
  if (e.length < SHORT) return LATE.includes(k) ? k : 'van';
  if (k === 'wall') return kinds.includes('van') ? 'wedding' : 'van';
  if (k === 'mural') return 'wall'; // the mural piece isn't exported; its collider is a wall of the same size
  return k;
}

function rayFirst(o: { x: number; y: number; z: number }, d: { x: number; y: number; z: number }, max: number) {
  const l = Math.hypot(d.x, d.y, d.z);
  const ray = new RAPIER.Ray(o, { x: d.x / l, y: d.y / l, z: d.z / l });
  const F = RAPIER.QueryFilterFlags;
  return world.castRay(ray, max, true, F.EXCLUDE_KINEMATIC | F.EXCLUDE_DYNAMIC | F.EXCLUDE_SENSORS);
}

async function testFake(c: { edge: number; t: number; kinds: BlockerKind[] }, fromA: boolean, piece: SetPiece, bt: number) {
  const e = graph.edges[c.edge];
  const node = fromA ? e.a : e.b;
  const sBlock = fromA ? bt * e.length : (1 - bt) * e.length;
  const sStart = Math.min(setback(graph, e.id, node), sBlock - 10);
  const res: any = { edge: e.id, from: node, kind: piece.mesh.name.replace('trap-', ''), blockerS: r1(sBlock), startS: r1(sStart) };
  // Bend between the mouth and the blocker.
  const tA = fromA ? sStart / e.length : 1 - sStart / e.length;
  const p0 = graph.sample(e.id, tA), pB = graph.sample(e.id, bt);
  const h0 = fromA ? Math.atan2(p0.dirX, p0.dirZ) : Math.atan2(-p0.dirX, -p0.dirZ);
  let bend = 0;
  for (let s = sStart; s <= sBlock; s += 2) {
    const p = graph.sample(e.id, fromA ? s / e.length : 1 - s / e.length);
    const h = fromA ? Math.atan2(p.dirX, p.dirZ) : Math.atan2(-p.dirX, -p.dirZ);
    bend = Math.max(bend, angDiff(h, h0));
  }
  res.bendDeg = Math.round((bend * 180) / Math.PI);
  res.runUp = r1(sBlock - sStart);
  // Building overlap: static colliders intersecting a slightly shrunk copy of the blocker box (not the road under it).
  const sh = piece.collider.shape as RAPIER.Cuboid;
  const shrunk = new RAPIER.Cuboid(Math.max(0.1, sh.halfExtents.x - graph.map.sidewalk - 0.3), Math.max(0.1, sh.halfExtents.y - 0.3), Math.max(0.1, sh.halfExtents.z));
  const ct = piece.collider.translation();
  const overlaps: string[] = [];
  world.intersectionsWithShape({ x: ct.x, y: ct.y + 0.3, z: ct.z }, piece.collider.rotation(), shrunk, (o: any) => {
    if (o.handle !== piece.collider.handle && o.collisionGroups() !== AGENT_GROUPS && (!o.parent() || o.parent().isFixed())) {
      const p = o.translation();
      overlaps.push(`${r1(p.x)},${r1(p.z)}`);
    }
    return true;
  });
  res.overlaps = overlaps.slice(0, 5);
  // Drive.
  const lat = fromA ? -lane(e) : lane(e);
  const start = graph.sample(e.id, tA, lat);
  await placeCar(start.x, start.y, start.z, h0, FAKE_V);
  let hit = false, hitV = 0, t = 0;
  const seen: Record<string, boolean | string> = {};
  while (t < 15 && !hit) {
    const s = physicsStep();
    t += DT;
    // Along-edge position of the car.
    const along = sStart + Math.hypot(s.x - start.x, s.z - start.z);
    const look = graph.sample(e.id, fromA ? Math.min(1, (along + 8) / e.length) : Math.max(0, 1 - (along + 8) / e.length), lat);
    input.steer = steerTo(s, look.x, look.z, 8);
    pedals(s.v, FAKE_V);
    for (const at of [30, 15]) {
      const key = `los${at}`;
      if (seen[key] === undefined && sBlock - along <= at) {
        const o = { x: s.x, y: s.y + 1.3, z: s.z };
        const d = { x: pB.x - o.x, y: pB.y + 1.2 - o.y, z: pB.z - o.z };
        const h = rayFirst(o, d, Math.hypot(d.x, d.y, d.z) + 2);
        seen[key] = !h ? 'nothing hit' : h.collider.handle === piece.collider.handle ? true : `blocked at ${r1(h.timeOfImpact)} m`;
      }
    }
    const touching = contacts().some((c) => c.handle === piece.collider.handle);
    if (touching || (car.stats.impact >= IMPACT_LOG && Math.hypot(s.x - pB.x, s.z - pB.z) < 8)) {
      hit = true;
      hitV = r1((car.lastVel ? Math.hypot(car.lastVel.x, car.lastVel.z) : s.v) * 3.6);
    }
    if (t > 1 && s.v < STUCK_V) break;
  }
  const s = carState();
  Object.assign(res, seen, { hit, hitKmh: hitV, endDistToBlocker: r1(Math.hypot(s.x - pB.x, s.z - pB.z)) });
  const bad = !hit || seen.los30 !== true || res.bendDeg > 45 || overlaps.length > 0;
  res.ok = !bad;
  if (bad && fakes.filter((f) => !f.ok && f.shot).length < 3) {
    // Back off to 20 m before the blocker for the shot.
    const back = graph.sample(e.id, fromA ? Math.max(0, (sBlock - 20) / e.length) : Math.min(1, 1 - (sBlock - 20) / e.length), lat);
    await placeCar(back.x, back.y, back.z, h0);
    res.shot = await shot(`driveqa_fake_${e.id}_${node}.png`, 5, 2.2);
  }
  return res;
}

export async function startFakes() {
  if (running) return 'already running';
  disableLayoutBlockers();
  running = true;
  stopFlag = false;
  traffic = false;
  (async () => {
    try {
      for (const c of graph.map.traps as any[]) {
        if (stopFlag) break;
        const e = graph.edges[c.edge];
        const bt = blockerT(graph, c, e);
        const piece = buildPiece(M.scene, world, graph, e, bt, poolKind(c.kinds, e));
        piece.collider.setEnabled(true);
        piece.mesh.visible = true;
        const at = graph.sample(e.id, bt);
        if (!cityStream.placeNow(at.x, at.z)) await cityStream.placeAt(at.x, at.z);
        for (const fromA of e.oneWay ? [true] : [true, false]) fakes.push(await testFake(c, fromA, piece, bt));
        M.scene.remove(piece.mesh);
        piece.mesh.geometry.dispose();
        world.removeCollider(piece.collider, false);
        await tick();
      }
      await save();
    } catch (err) {
      note = `error: ${(err as Error).stack ?? err}`;
    } finally {
      running = false;
    }
  })();
  return status();
}

export async function save() {
  const driven = S.results.filter((r) => r.driven > 0).length;
  const out = {
    map: 'besiktas',
    when: new Date().toISOString(),
    method: 'tools/map/driveQA.ts: fixed-step autopilot (pure pursuit on lane centre, ~47 km/h straights), edge-cover tour, no traffic unless noted',
    coverage: { driven, total: graph.edges.length, tourSteps: tour.length, doneSteps: S.trav, simSeconds: r1(S.simT), finished: S.finished },
    unreachable,
    issues: S.issues,
    edges: S.results,
    fakes,
    carriageway: scan,
    traffic: trafficLog,
    shots: S.shots,
    tour: tour.map((t) => [t.edge, t.from, t.to]),
  };
  persist();
  await send('driveqa.json', JSON.stringify(out, null, 1));
  return out.coverage;
}

export const snap = (name: string) => shot(name);

// Reference shots of ordinary streets: the car parked on the lane at the middle of each edge.
export async function streetShots(edges: number[]) {
  const names: string[] = [];
  for (const id of edges) {
    const e = graph.edges[id];
    const p = graph.sample(id, 0.35, -lane(e));
    await placeCar(p.x, p.y, p.z, Math.atan2(p.dirX, p.dirZ));
    for (let k = 0; k < 30; k++) physicsStep();
    names.push(await shot(`driveqa_street_${id}.png`));
  }
  S.shots.push(...names);
  persist();
  return names;
}

// Static sweep of every carriageway: a box from 0.5 m to 2 m above the road surface, the street's width less 0.3 m
// a side, stepped along each edge (and over each junction disc). Anything solid in it except parked cars at the
// curb (static agent boxes) and moving agents is listed: walls, props, building corners in the road.
const scan: { edge?: number; node?: number; x: number; y: number; z: number; what: string; lateral?: string; yaw?: number; shot?: string }[] = [];
export async function startScan() {
  if (running) return 'already running';
  running = true;
  scan.length = 0;
  const F = RAPIER.QueryFilterFlags;
  const seen = new Set<number>();
  const fakeHandles = new Set<number>();
  for (const e of graph.edges) {
    if (!e.fake) continue;
    world.colliders.forEach((o: any) => {
      const t = o.translation();
      if (!o.parent() && Math.hypot(t.x - e.blockerX, t.z - e.blockerZ) < 1) fakeHandles.add(o.handle);
    });
  }
  const ground = (x: number, z: number, yRef: number) => {
    const hit = world.castRay(new RAPIER.Ray({ x, y: yRef + 3, z }, { x: 0, y: -1, z: 0 }), 6, true, F.EXCLUDE_KINEMATIC | F.EXCLUDE_DYNAMIC | F.EXCLUDE_SENSORS);
    return hit ? yRef + 3 - hit.timeOfImpact : yRef;
  };
  // Solid things in a box from 0.5 to 2 m above the road (parked cars and moving agents skipped).
  const solids = (x: number, y: number, z: number, yaw: number, halfW: number, halfL: number) => {
    const out: any[] = [];
    const rot = { x: 0, y: Math.sin(yaw / 2), z: 0, w: Math.cos(yaw / 2) };
    world.intersectionsWithShape({ x, y: y + 1.25, z }, rot, new RAPIER.Cuboid(halfW, 0.75, halfL), (o: any) => {
      const body = o.parent();
      if ((body && !body.isFixed()) || !o.isEnabled() || fakeHandles.has(o.handle)) return true;
      const he = o.shape?.halfExtents;
      if (o.collisionGroups() === AGENT_GROUPS && he && he.y <= 1 && he.z >= 1.8 && he.z <= 3) return true;
      out.push(o);
      return true;
    }, F.EXCLUDE_SENSORS);
    return out;
  };
  const describe = (o: any) => {
    const p = o.translation();
    const he = o.shape?.halfExtents;
    const kind = o.shape.type === RAPIER.ShapeType.TriMesh ? 'city mesh' : o.shape.type === RAPIER.ShapeType.ConvexPolyhedron ? 'convex hull' : he ? `box ${r1(he.x * 2)}x${r1(he.y * 2)}x${r1(he.z * 2)}` : `shape ${o.shape.type}`;
    return `${o.collisionGroups() === AGENT_GROUPS ? 'static prop' : 'static'} ${kind}${p.x || p.z ? ` (collider at ${r1(p.x)},${r1(p.z)})` : ''}`;
  };
  // Strip probe along a street direction: on a hit, 0.5 m slices across find how far it reaches into the road.
  const strip = async (x: number, z: number, yRef: number, dirX: number, dirZ: number, halfW: number, tag: { edge?: number; node?: number }) => {
    if (!cityStream.placeNow(x, z)) await cityStream.placeAt(x, z);
    const y = ground(x, z, yRef);
    const yaw = Math.atan2(dirX, dirZ);
    for (const o of solids(x, y, z, yaw, halfW, 0.5)) {
      if (seen.has(o.handle)) continue;
      seen.add(o.handle);
      const hitAt: number[] = [];
      for (let l = -halfW + 0.25; l <= halfW - 0.25 + 1e-6; l += 0.5) {
        // Left of travel is (dirZ, −dirX).
        const sx = x + dirZ * l, sz = z - dirX * l;
        if (solids(sx, y, sz, yaw, 0.25, 0.5).some((q) => q.handle === o.handle)) hitAt.push(l);
      }
      const lateral = hitAt.length ? `${r1(Math.min(...hitAt) - 0.25)}..${r1(Math.max(...hitAt) + 0.25)} m from the centre line (+ = left), road half width ${r1(halfW + 0.3)}` : 'between slices';
      scan.push({ ...tag, x: r1(x), y: r1(y), z: r1(z), what: describe(o), lateral, yaw: Math.round(yaw * 100) / 100 });
    }
  };
  (async () => {
    try {
      for (const e of graph.edges) {
        const a = setback(graph, e.id, e.a), b = e.length - setback(graph, e.id, e.b);
        for (let sAt = a; sAt <= b; sAt += 1) {
          const p = graph.sample(e.id, sAt / e.length);
          await strip(p.x, p.z, p.y, p.dirX, p.dirZ, e.width / 2 - 0.3, { edge: e.id });
        }
        seen.clear(); // a mesh collider may span many edges: report it once per edge
        await tick();
      }
      // Junctions: each street's strip carried on from its mouth to the node centre (roundabouts: to the ring).
      for (const n of graph.nodes) {
        const r0 = n.edges.length >= ROUNDABOUT_DEGREE ? Math.max(n.radius * 0.6, 4) + 1.5 : 0;
        for (const id of n.edges) {
          const e = graph.edges[id];
          const m = setback(graph, id, n.id);
          const end = graph.sample(id, n.id === e.a ? m / e.length : 1 - m / e.length);
          const dx = end.x - n.x, dz = end.z - n.z, len = Math.hypot(dx, dz) || 1;
          for (let r = r0; r < len; r += 1) await strip(n.x + (dx * r) / len, n.z + (dz * r) / len, n.y, dx / len, dz / len, e.width / 2 - 0.3, { node: n.id });
        }
        seen.clear();
      }
      await save();
    } catch (err) {
      note = `error: ${(err as Error).stack ?? err}`;
    } finally {
      running = false;
    }
  })();
  return 'scanning';
}

// Chase-camera shots of carriageway findings: the car 12 m before the spot, facing it along the street.
export async function scanShots(max = 6, skip: number[] = []) {
  const names: string[] = [];
  for (const [k, f] of scan.entries()) {
    if (names.length >= max) break;
    if (skip.includes(k) || f.yaw === undefined) continue;
    f.shot = await topShot(f.x, f.y, f.z, f.yaw, `driveqa_road_${f.edge !== undefined ? `e${f.edge}` : `n${f.node}`}_${k}.png`);
    names.push(f.shot);
  }
  S.shots.push(...names);
  await save();
  return names;
}

// High oblique shot of a spot (red post marks it), for findings where a chase camera would sit in a wall.
export async function topShot(x: number, y: number, z: number, yaw: number, name: string) {
  await cityStream.placeAt(x, z);
  const marker = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 6), new THREE.MeshBasicMaterial({ color: 0xff0000 }));
  marker.position.set(x, y + 3, z);
  M.scene.add(marker);
  M.camera.position.set(x - Math.sin(yaw) * 14, y + 20, z - Math.cos(yaw) * 14);
  M.camera.lookAt(x, y, z);
  M.camera.updateMatrixWorld();
  M.lighting.follow(marker.position, M.camera);
  M.post.render(DT);
  const url = M.renderer.domElement.toDataURL('image/png');
  M.scene.remove(marker);
  marker.geometry.dispose();
  await send(name, url);
  return name;
}
