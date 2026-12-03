import type { CarSample, CityEvent, DistrictId, RoadGraph } from '../game/types';
import { CLASS_RANK, CLASS_SPEED, createLanes, laneId, type Path } from './trafficPaths';

// Ambient traffic logic without rendering or physics (traffic.ts draws it and owns the Rapier bodies;
// tools/trafficSim.ts runs it headless).
//
// Cars live in a bubble around the player: they spawn only out of view at its edge on lanes heading in, and
// despawn only out of view, far away and behind the player. Each car drives a shortest route to a goal node,
// claims junctions (higher street class first, otherwise yield to the right; conflicting paths never share a
// junction) and has a personality. Anything surprising is telegraphed with blinkers / hazards / brake lights,
// and a small director spaces the special events the player can see.

export type Persona = 'normal' | 'aggressive' | 'dolmus' | 'taxi' | 'parker'; // moto courier / truck: add here
export type Blink = 0 | 1 | 2 | 3; // off, left, right, hazards
type Special = 'none' | 'curb' | 'uturn' | 'park';
type Mode = 'drive' | 'knocked' | 'wreck';

// ---------- tuning ----------
const BUBBLE = 175; // m: spawn ring outer radius
const SPAWN_MIN = 100; // spawn ring inner radius
const SPAWN_EVERY = 0.15; // s between spawn attempts
const SPAWN_CLEAR = 12; // m from any other car
const RESET_MIN = 40; // reset() fills the bubble from here out (a scene cut: no view test)
const DESPAWN_R = 195;
const SURPLUS_R = 120; // over the target count: despawn from here out
const STUCK_FAR = 60; // a car stuck this long (STUCK_T) despawns from here out
const STUCK_T = 25;
const WRECK_FAR = 50;
const NEAR_SEEN = 30; // m: always counts as seen (the chase camera swings)
const UNSEEN_T = 1; // s out of view before a car may despawn (the camera can swing back)
const BEHIND_COS = 0.5; // "behind" = outside ±60° of the player's heading
const LOOK = 40; // m of forward scan
const ACCEL = 2.8;
const SOFT_DECEL = 3.5;
const HARD_DECEL = 9;
const TURN_SPEED = 4.5;
const RING_SPEED = 5.5;
const RING_GAP = 3;
const RING_HOLD = 4; // m: an entering car's nose waits this far up the entry curve from the ring
const NARROW = 9; // m: two-way streets narrower than this are entered one at a time at the mouth
const NARROW_CLEAR = 8; // m from the junction a car coming out keeps the mouth
const MOUTH_PATIENCE = 2; // s
const STARVE_T = 5; // s at a stop line before the cross traffic holds back for this car // s: entering cars leave circulating cars at least this
const LAT_RATE = 1.6; // m/s sideways
const TELEGRAPH = 1.3; // s of blinker / hazards before a manoeuvre
const BLINK_AHEAD = 30; // m before a junction the turn signal comes on
const COMMIT_HOLD = 4; // s stopped while holding a junction claim before giving it back
const DEADLOCK_T = 6;
const GHOST_T = 2.5; // deadlock breaker, only with nobody watching: ignore other cars this long
const BACK_MAX = 4; // m a car backs up to break a deadlock in view
const GIVE_WAY_T = 3; // s it then waits for the others
const STANDOFF = 3; // s blocked by the player before backing up
const BACK_TIME = 2.5;
const BACK_SPEED = 2;
const HIT_IMPACT = 3;
const KNOCK_IMPACT = 5; // m/s: hard enough to knock the car loose (dynamic body)
const KNOCK_T = 2.5;
const KNOCK_LIFT = 0.6; // m/s up on a knock, so it skips instead of grinding
// Going dynamic only after the hit makes the first frame feel like a wall: a car the player is about to hit
// hard goes dynamic a step or two early, keeping its own velocity.
const PRE_RANGE = 12; // m
const PRE_CLOSING = 5; // m/s closing speed
const PRE_T = [0.06, 0.12]; // s ahead checked
const PRE_MAX = 4; // candidates per frame
const LOOSE_T = 0.5; // s an early-dynamic car waits for the hit before rejoining traffic
const RECOVER_T = 1.3;
const WRECK_RETRY = 3; // s between a wreck's attempts to rejoin
const HIT_REACH = 2.5;
const HIT_STOP = 3;
const NEAR_SPEED = 8;
const NEAR_GAP = 1.3;
const NEAR_CONFIRM = 0.4;
const NEAR_COOLDOWN = 3;
const PLAYER_HALF_W = 0.93;
const PLAYER_HALF_L = 2.25;
const OT_SIGNAL = 1.0;
const OT_BACK_GAP = 4; // m past the obstacle before pulling back in
const DISTRICT_W: Record<DistrictId, number> = { carsi: 1.3, meydan: 1.3, sahil: 1, mahalle: 0.8, sanayi: 0.75 };

type Drive = {
  speed: [number, number]; // × street class cruise
  headway: number; // s
  minGap: number; // m bumper to bumper when stopped
  accel: number;
  honkAfter: number;
  honkChance: number;
  honkCd: number;
  yieldMax: number; // s at a stop line before ignoring right-of-way (never conflicts in the junction)
  gapTake: number; // m: a priority car farther than this from its stop line is ignored (0 = never)
  otClear: number; // m of free oncoming lane needed to overtake a stopped car
};
const DRIVE: Record<Persona, Drive> = {
  normal: { speed: [0.85, 1], headway: 1.3, minGap: 2.5, accel: ACCEL, honkAfter: 3, honkChance: 0.3, honkCd: 7, yieldMax: 2.5, gapTake: 0, otClear: 70 },
  parker: { speed: [0.85, 1], headway: 1.3, minGap: 2.5, accel: ACCEL, honkAfter: 3, honkChance: 0.3, honkCd: 7, yieldMax: 2.5, gapTake: 0, otClear: 70 },
  dolmus: { speed: [0.9, 1], headway: 1.1, minGap: 2.2, accel: 2.4, honkAfter: 2, honkChance: 0.5, honkCd: 6, yieldMax: 2, gapTake: 0, otClear: 70 },
  aggressive: { speed: [1.05, 1.15], headway: 0.7, minGap: 1.4, accel: 3.8, honkAfter: 1.2, honkChance: 0.75, honkCd: 4, yieldMax: 1, gapTake: 10, otClear: 50 },
  taxi: { speed: [1, 1.1], headway: 0.9, minGap: 1.8, accel: 3.4, honkAfter: 1.5, honkChance: 0.6, honkCd: 5, yieldMax: 1.5, gapTake: 6, otClear: 55 },
};
const AGGRESSIVE_SHARE = 0.18;
const PARKER_SHARE = 0.15;

// Specials: per-car timers (s between attempts) and stop lengths.
const DOLMUS_EVERY: [number, number] = [20, 35];
const DOLMUS_STOP: [number, number] = [3, 4.5];
const TAXI_EVERY: [number, number] = [25, 50];
const TAXI_UTURN_SHARE = 0.5; // of a taxi's attempts; the rest are curb stops
const TAXI_STOP: [number, number] = [4, 6];
const PARK_EVERY: [number, number] = [35, 80];
const PARK_STOP: [number, number] = [8, 14];
const CURB_ROOM = 25; // m of lane left needed for a curb stop
// Director: special events (U-turn, double parking) near the player.
const DIRECTOR_R = 150; // m: events farther out are free
const DIRECTOR_GAP = 35; // s between any two near the player
const DIRECTOR_CD: Record<'uturn' | 'park', number> = { uturn: 120, park: 50 };
const DIRECTOR_FRONT = 3; // s × player speed (min 30 m) straight ahead stays clear
const UTURN_MIN_WIDTH = 10;

const rnd = (rand: () => number, r: [number, number]) => r[0] + rand() * (r[1] - r[0]);
const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));

export interface TrafficView {
  visible(x: number, y: number, z: number, r: number): boolean; // camera frustum within view distance
}

export interface TCar {
  id: number;
  kind: 'car' | 'dolmus';
  slot: number; // instance slot in its kind's mesh
  persona: Persona;
  halfL: number;
  halfW: number;
  active: boolean;
  gen: number; // bumped on every spawn: a new car in this slot
  mode: Mode;
  visible: boolean;
  unseenT: number;
  edge: number;
  dir: 1 | -1;
  s: number;
  lat: number; // m right of the centreline (travel frame)
  latGoal: number;
  path: Path | null; // junction or U-turn path being driven
  pathD: number;
  pathNode: number; // node of the claimed junction, −1 when none
  committed: boolean;
  next: number;
  nextDir: 1 | -1;
  nextPath: Path | null;
  route: number[];
  ri: number;
  cruise: number;
  speed: number;
  prevSpeed: number;
  x: number;
  y: number;
  z: number;
  heading: number;
  pitch: number;
  hOff: number; // heading offset after a knock, eased out while driving
  blink: Blink;
  braking: boolean;
  blocker: number; // car index blocking this one, −1 none, −2 the player
  waitT: number; // s stopped not by choice
  lineT: number; // s waiting at a stop line
  holdT: number; // s stopped while holding a junction claim
  ignoreAi: number;
  hornCd: number;
  blockP: number;
  blockedT: number;
  backT: number; // s of reversing left (reverse lights)
  giveWayT: number; // s holding still after backing up for a deadlock
  hitStop: number;
  nearCd: number;
  nearPending: number;
  special: Special;
  phase: number;
  spT: number; // special: phase timer, or time to the next attempt when 'none'
  ot: number; // overtake: 0 none, 1 signal, 2 out, 3 back in
  otT: number;
  otPast: number; // s the obstacle's rear is passed at
  otStart: number; // s where it would draw level with the obstacle
  knockT: number;
  recoverT: number;
  upright: boolean;
  // set on a knock for traffic.ts: impulse velocity (m/s) and yaw spin (rad/s)
  kvx: number;
  kvz: number;
  kspin: number;
  kvy: number;
  struck: boolean; // the player actually hit it since it went dynamic
}

export interface TrafficStats {
  spawns: number;
  despawns: number;
  resetFills: number;
  deadlocks: number;
  deadlockWait: number; // s summed over broken deadlocks
  deadlockMax: number;
  ghosts: number; // deadlocks broken by squeezing through (only ever with every member unseen)
  reversals: number; // deadlocks broken by one car backing up
  specials: { t: number; type: 'uturn' | 'park' | 'curb'; visible: boolean }[];
  knocks: number;
  preKnocks: number; // went dynamic ahead of a predicted hard hit
  wrecksUnhit: number; // wrecks among cars that went dynamic early and were never hit
  recovered: number;
  wrecks: number;
}

export type BrainOptions = {
  cars: number; // car pool
  dolmus: number; // dolmuş pool
  base: number; // cars at density 1 (QUALITY.traffic)
  carDims: { halfL: number; halfW: number };
  dolmusDims: { halfL: number; halfW: number };
  isTaxi: (slot: number) => boolean; // the car pool's taxi model slots
  curbFree?: (edge: number, side: 1 | -1, sA0: number, sA1: number) => boolean;
  rand?: () => number;
};

export function createTrafficBrain(graph: RoadGraph, opt: BrainOptions) {
  const rand = opt.rand ?? Math.random;
  const L = createLanes(graph);
  const { nodes, edges } = graph;
  const occ: number[][] = nodes.map(() => []); // cars claiming each junction
  const avenueNode = nodes.map((n) => n.edges.some((id) => edges[id].speed === 'avenue'));
  const pool = opt.cars + opt.dolmus;
  const cars: TCar[] = [];
  for (let i = 0; i < pool; i++) {
    const dolmus = i >= opt.cars;
    const dims = dolmus ? opt.dolmusDims : opt.carDims;
    const slot = dolmus ? i - opt.cars : i;
    cars.push({
      id: i, kind: dolmus ? 'dolmus' : 'car', slot, persona: dolmus ? 'dolmus' : opt.isTaxi(slot) ? 'taxi' : 'normal',
      halfL: dims.halfL, halfW: dims.halfW, active: false, gen: 0, mode: 'drive', visible: false, unseenT: 0,
      edge: 0, dir: 1, s: 0, lat: 0, latGoal: 0, path: null, pathD: 0, pathNode: -1, committed: false,
      next: 0, nextDir: 1, nextPath: null, route: [], ri: 0, cruise: 8, speed: 0, prevSpeed: 0,
      x: 0, y: -50, z: 0, heading: 0, pitch: 0, hOff: 0, blink: 0, braking: false,
      blocker: -1, waitT: 0, lineT: 0, holdT: 0, ignoreAi: 0, hornCd: 0, blockP: 0, blockedT: 0, backT: 0, giveWayT: 0,
      hitStop: 0, nearCd: 0, nearPending: 0, special: 'none', phase: 0, spT: 0, ot: 0, otT: 0, otPast: 0, otStart: 0,
      knockT: 0, recoverT: 0, upright: true, kvx: 0, kvz: 0, kspin: 0, kvy: 0, struck: false,
    });
  }
  const stats: TrafficStats = {
    spawns: 0, despawns: 0, resetFills: 0, deadlocks: 0, deadlockWait: 0, deadlockMax: 0, ghosts: 0, specials: [],
    knocks: 0, preKnocks: 0, wrecksUnhit: 0, reversals: 0, recovered: 0, wrecks: 0,
  };

  let time = 0;
  let density = 1;
  let clock = 0;
  let px = graph.spawn.x;
  let pz = graph.spawn.z;
  let pfx = 0;
  let pfz = 1;
  let pSpeed = 0;
  let district: DistrictId = 'meydan';
  let districtT = 0;
  let spawnT = 0;
  let cut = false; // reset() ran this frame: a density change now belongs to the scene cut
  const director = { near: -Infinity, uturn: -Infinity, park: -Infinity };
  let honks: { x: number; z: number }[] = [];
  let events: CityEvent[] = [];
  let live = false;

  const P = (c: TCar) => DRIVE[c.persona];
  const big = (c: TCar) => c.kind === 'dolmus'; // large vehicles (truck later) keep out of alleys
  const dist2P = (x: number, z: number) => (x - px) ** 2 + (z - pz) ** 2;
  // Outside ±60° of the player's heading (rule 1's "behind").
  const behind = (x: number, z: number) => {
    const d = Math.sqrt(dist2P(x, z)) || 1;
    return ((x - px) * pfx + (z - pz) * pfz) / d < BEHIND_COS;
  };
  const despawnable = (c: TCar, far: number) => c.unseenT > UNSEEN_T && dist2P(c.x, c.z) > far * far && behind(c.x, c.z);

  // ---------- density ----------
  // 09:00 starts in the morning rush, easing off by ~10:15; the evening rush builds from ~16:30.
  const rush = (c01: number) => 1 + 0.3 * Math.max(0, 1 - c01 / 0.12) + 0.35 * smooth((c01 - 0.75) / 0.15);
  const smooth = (u: number) => (u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u));
  const target = () => Math.min(pool, Math.max(0, Math.round(opt.base * density * rush(clock) * DISTRICT_W[district])));

  function districtAt(x: number, z: number): DistrictId {
    const p = graph.locate(x, z);
    if (p.kind === 'edge') return edges[p.edge].district;
    if (p.kind === 'node') return edges[nodes[p.node].edges[0]].district;
    return district;
  }

  // ---------- placement ----------
  function place(c: TCar) {
    if (c.path) {
      const q = L.pathPoint(c.path, c.pathD);
      c.x = q.x;
      c.y = q.y;
      c.z = q.z;
      c.heading = Math.atan2(q.dx, q.dz) + c.hOff;
      const y2 = L.pathPoint(c.path, Math.min(c.pathD + 1.5, c.path.len)).y;
      const y1 = L.pathPoint(c.path, Math.max(c.pathD - 1.5, 0)).y;
      c.pitch = Math.atan2(y2 - y1, 3);
      return;
    }
    const e = edges[c.edge];
    const s = Math.min(Math.max(c.s, 0), e.length);
    const y0 = L.lanePoint(e, c.dir, Math.max(s - 1.5, 0), c.lat).y;
    const y1 = L.lanePoint(e, c.dir, Math.min(s + 1.5, e.length), c.lat).y;
    const q = L.lanePoint(e, c.dir, s, c.lat);
    c.x = q.x;
    c.y = q.y;
    c.z = q.z;
    // Lean into lane changes: moving right of travel turns the heading down.
    const latVel = Math.sign(c.latGoal - c.lat) * (Math.abs(c.latGoal - c.lat) > 0.02 ? LAT_RATE : 0);
    c.heading = Math.atan2(q.dx, q.dz) - Math.atan2(latVel, Math.max(c.speed, 2)) + c.hOff;
    c.pitch = Math.atan2(y1 - y0, 3);
  }

  // ---------- routing ----------
  function pickGoal(from: number): number {
    let best = -1;
    let bestScore = -1;
    for (let k = 0; k < 5; k++) {
      const n = Math.floor(rand() * nodes.length);
      if (n === from) continue;
      const d = Math.hypot(nodes[n].x - nodes[from].x, nodes[n].z - nodes[from].z);
      const score = d * (avenueNode[n] ? 1.6 : 1) * (0.6 + rand() * 0.8);
      if (score > bestScore) [best, bestScore] = [n, score];
    }
    return best;
  }

  // Sets next / nextDir / nextPath for the junction at the end of the current lane, re-planning when needed.
  function planNext(c: TCar) {
    const e = edges[c.edge];
    const node = L.endNode(e, c.dir);
    const want = c.route[c.ri];
    const valid = want !== undefined && L.usable(want) && nodes[node].edges.includes(want) && L.legal(want, node) && want !== c.edge;
    if (!valid) {
      c.ri = 0;
      c.route.length = 0;
      for (let k = 0; k < 4 && !c.route.length; k++) {
        const goal = pickGoal(node);
        if (goal >= 0) L.route(node, c.edge, goal, big(c), c.route);
      }
      if (!c.route.length) {
        // Nowhere legal to go but back: dead end (or every exit fake / wrong way).
        const legal = nodes[node].edges.filter((id) => id !== c.edge && L.usable(id) && L.legal(id, node));
        const roomy = legal.filter((id) => !big(c) || edges[id].speed !== 'alley');
        const exits = roomy.length ? roomy : legal;
        c.route.push(exits.length ? exits[Math.floor(rand() * exits.length)] : c.edge);
      }
    }
    c.next = c.route[c.ri];
    const ne = edges[c.next];
    c.nextDir = c.next === c.edge ? (-c.dir as 1 | -1) : ne.a === node ? 1 : -1;
    c.nextPath = L.junctionPath(e, c.dir, c.next, c.nextDir);
  }

  // ---------- junctions ----------
  function rightOf(c: TCar, o: TCar, node: number) {
    const n = nodes[node];
    const q = L.lanePoint(edges[c.edge], c.dir, L.sEnd(edges[c.edge], c.dir), 0);
    const [ux, uz] = [q.dx, q.dz];
    const [vx, vz] = [o.x - n.x, o.z - n.z];
    const l = Math.hypot(vx, vz) || 1;
    // Right of travel is (−uz, ux).
    return (-uz * vx + ux * vz) / l > 0.35;
  }

  function hasPriority(o: TCar, c: TCar, node: number) {
    const ro = CLASS_RANK[edges[o.edge].speed];
    const rc = CLASS_RANK[edges[c.edge].speed];
    if (ro !== rc) return ro > rc;
    if (L.roundabout[node]) return false; // only cars already circulating have priority there
    return rightOf(c, o, node);
  }

  function claim(c: TCar, node: number) {
    c.committed = true;
    c.pathNode = node;
    occ[node].push(c.id);
  }
  function release(c: TCar) {
    if (c.pathNode >= 0) {
      const list = occ[c.pathNode];
      const i = list.indexOf(c.id);
      if (i >= 0) list.splice(i, 1);
    }
    c.committed = false;
    c.pathNode = -1;
    c.holdT = 0;
  }

  // May c enter the junction now? Sets c.blocker to whoever it waits for.
  function tryCommit(c: TCar): boolean {
    if (!L.usable(c.next) && c.next !== c.edge) planNext(c);
    if (!c.nextPath) planNext(c);
    const e = edges[c.edge];
    const node = L.endNode(e, c.dir);
    const mine = c.nextPath!;
    const ghost = c.ignoreAi > 0;
    if (!ghost && L.roundabout[node]) {
      // Roundabout: many cars circulate at once (following handles spacing); give way to the ring.
      const k = ringBusy(c, node, mine, RING_GAP);
      if (k >= 0) {
        c.blocker = k;
        return false;
      }
    }
    if (!ghost && !L.roundabout[node]) {
      // Someone kept waiting at this junction too long (an alley onto a busy street): let them in first.
      for (const w of cars) {
        if (w === c || !w.active || w.committed || w.path || w.lineT < STARVE_T || w.lineT <= c.lineT || !w.nextPath) continue;
        if (L.endNode(edges[w.edge], w.dir) !== node || !L.conflict(w.nextPath, mine)) continue;
        c.blocker = w.id;
        return false;
      }
      for (const id of occ[node]) {
        const o = cars[id];
        const op = o.path ?? o.nextPath;
        if (op && L.conflict(op, mine)) {
          c.blocker = id;
          return false;
        }
      }
      // Don't block the box: room on the exit lane.
      const ne = edges[c.next];
      const room = L.sStart(ne, c.nextDir) + c.halfL * 2 + 3;
      for (const o of cars) {
        if (o === c || !o.active || o.path || o.edge !== c.next || o.dir !== c.nextDir) continue;
        if (o.s < room && o.speed < 3) {
          c.blocker = o.id;
          return false;
        }
      }
      // Narrow two-way street: wait at the mouth while someone coming out of it is in the way of our turn
      // (unless they have been standing still a while: they are waiting for us).
      if (!ne.oneWay && ne.width < NARROW) {
        const back = -c.nextDir as 1 | -1;
        const end = L.sEnd(ne, back);
        for (const o of cars) {
          if (o === c || !o.active || o.path || o.edge !== c.next || o.dir !== back || end - o.s > NARROW_CLEAR) continue;
          if ((o.speed < 0.2 && c.lineT > MOUTH_PATIENCE) || pathGap(c, o, mine, 0) === Infinity) continue;
          c.blocker = o.id;
          return false;
        }
      }
    }
    if (!ghost) {
      // Right of way among cars about to enter (at a roundabout only the ring has it).
      if (!L.roundabout[node] && (c.lineT < P(c).yieldMax || occ[node].length)) {
        for (const o of cars) {
          if (o === c || !o.active || o.mode !== 'drive' || o.path || o.committed) continue;
          const oe = edges[o.edge];
          if (L.endNode(oe, o.dir) !== node || (o.edge === c.edge && o.dir === c.dir)) continue;
          if (o.next === c.edge && o.nextDir !== c.dir) continue; // it waits for us to come out of our street
          const dO = L.sEnd(oe, o.dir) - o.s;
          if (dO > 25 || (o.speed > 0.5 ? dO / o.speed > 3.5 : dO > o.halfL + 1)) continue;
          if (P(c).gapTake > 0 && dO > P(c).gapTake) continue;
          if (!o.nextPath) planNext(o);
          if (!hasPriority(o, c, node) || !L.conflict(o.nextPath!, mine)) continue;
          // A priority car that has itself waited longer than its patience goes first; otherwise the longest
          // waiter breaks a four-way standoff.
          if (o.lineT > c.lineT || c.lineT < P(c).yieldMax) {
            c.blocker = o.id;
            return false;
          }
        }
      }
    }
    claim(c, node);
    return true;
  }

  // Another car in the roundabout whose path reaches our merge point within `window` s (or is on it now).
  function ringBusy(c: TCar, node: number, p: Path, window: number): number {
    const m = p.raw1;
    const [ex, ez] = [p.pts[m * 3], p.pts[m * 3 + 2]];
    for (const id of occ[node]) {
      const o = cars[id];
      const op = o.path ?? o.nextPath;
      if (o === c || !op || op.inLane === p.inLane) continue;
      const oD = o.path ? o.pathD : L.sEnd(edges[o.edge], o.dir) - o.s;
      for (let i = 0; i < op.cum.length; i++) {
        if ((op.pts[i * 3] - ex) ** 2 + (op.pts[i * 3 + 2] - ez) ** 2 > 9) continue;
        const ahead = o.path ? op.cum[i] - oD : op.cum[i] + oD;
        if (ahead > -(o.halfL + 2) && ahead / Math.max(o.speed, 2.5) < window) return id;
        break;
      }
    }
    return -1;
  }

  // ---------- scanning ----------
  // Nearest obstacle ahead: bumper gap in m and who (car index, −2 player, −1 none).
  const scanOut = { gap: LOOK, who: -1 };
  function scan(c: TCar, car: CarSample) {
    scanOut.gap = LOOK;
    scanOut.who = -1;
    const fx = Math.sin(c.heading);
    const fz = Math.cos(c.heading);
    if (c.ignoreAi <= 0) {
      for (const o of cars) {
        if (o === c || !o.active) continue;
        const dx = o.x - c.x;
        const dz = o.z - c.z;
        if (Math.abs(dx) > LOOK + 6 || Math.abs(dz) > LOOK + 6) continue;
        let gap: number;
        const inLane = o.mode === 'drive' && !o.path;
        // Lateral gap counts where either car is heading, so a car merging in is an obstacle from the start.
        const latGap = Math.min(Math.abs(o.lat - c.lat), Math.abs(o.latGoal - c.lat), Math.abs(o.lat - c.latGoal));
        if (!c.path && inLane && o.edge === c.edge && o.dir === c.dir && o.s > c.s && latGap < c.halfW + o.halfW - 0.2) {
          gap = o.s - c.s - c.halfL - o.halfL; // same lane: arc length, robust on curves
        } else if (!c.path && o.path && o.path.inLane === laneId(c.edge, c.dir)) {
          gap = L.sEnd(edges[c.edge], c.dir) - c.s + o.pathD - c.halfL - o.halfL; // leader already in the junction
        } else if (c.path && o.path === c.path && o.pathD > c.pathD) {
          // Same junction path (a near-full lap of a roundabout can also pass close to itself).
          gap = Math.min(o.pathD - c.pathD - c.halfL - o.halfL, pathGap(c, o, c.path, c.pathD));
        } else if (c.path && c.special === 'none' && inLane && o.edge === c.next && o.dir === c.nextDir && Math.abs(o.lat - L.laneOff(edges[o.edge])) < 1.6) {
          gap = c.path.len - c.pathD + o.s - L.sStart(edges[o.edge], o.dir) - c.halfL - o.halfL; // just out of it
        } else if (c.path && o.path && c.path.inLane >= 0 && o.path.inLane === c.path.inLane && o.pathD < c.pathD) {
          continue; // came in behind us from the same lane: ours to lead (a long lap passes close to its own entry)
        } else if (c.path && o.path && c.pathNode >= 0 && o.pathNode === c.pathNode && L.roundabout[c.pathNode]
          && o.pathD < o.path.cum[o.path.raw1] - o.halfL - RING_HOLD + 1) {
          continue; // held on its entry curve, clear of the ring
        } else {
          // Through a junction the path itself is the corridor (a straight one sweeps across waiting cars).
          const p = c.path ?? (c.committed ? c.nextPath : null);
          gap = p ? pathGap(c, o, p, c.path ? c.pathD : c.s - L.sEnd(edges[c.edge], c.dir)) : Infinity;
          const along = dx * fx + dz * fz;
          const left = dx * fz - dz * fx;
          const oncoming = Math.cos(o.heading - c.heading) < -0.5;
          const narrow = oncoming && c.ot === 0 && o.ot === 0; // oncoming traffic in its own lane passes close by
          if (!c.path && along > 0 && Math.abs(left) <= (narrow ? 1.0 : c.halfW + o.halfW - 0.25)) gap = Math.min(gap, along - c.halfL - o.halfL);
          if (gap === Infinity) continue;
        }
        if (gap < scanOut.gap) {
          scanOut.gap = gap;
          scanOut.who = o.id;
        }
      }
    }
    const dx = car.x - c.x;
    const dz = car.z - c.z;
    const along = dx * fx + dz * fz;
    const left = dx * fz - dz * fx;
    const front = Math.hypot(car.x - (c.x + fx * c.halfL), car.z - (c.z + fz * c.halfL));
    if (front < 3.2 || (along > 0 && Math.abs(left) < 1.7)) {
      const gap = Math.max(0, along - c.halfL - PLAYER_HALF_L);
      if (front < 3.2 || gap < scanOut.gap) {
        scanOut.gap = front < 3.2 ? 0 : gap;
        scanOut.who = -2;
      }
    }
    return scanOut;
  }

  // Distance along path p (c is at d0 on it) to where o's footprint comes within c's half width, minus c's half length.
  function pathGap(c: TCar, o: TCar, p: Path, d0: number) {
    const fx = Math.sin(o.heading);
    const fz = Math.cos(o.heading);
    for (let i = 0; i < p.cum.length; i++) {
      const d = p.cum[i] - d0;
      if (d < 0) continue;
      if (d > LOOK) break;
      const dx = p.pts[i * 3] - o.x;
      const dz = p.pts[i * 3 + 2] - o.z;
      const qa = Math.max(Math.abs(dx * fx + dz * fz) - o.halfL, 0);
      const ql = Math.max(Math.abs(dx * fz - dz * fx) - o.halfW, 0);
      if (qa * qa + ql * ql < (c.halfW + 0.05) ** 2) return d - c.halfL; // 8 m alleys: lanes 2 m apart
    }
    return Infinity;
  }

  // The chain of blockers ends at the player: a queue the player causes, not a deadlock.
  function waitsOnPlayer(c: TCar) {
    let k = c.blocker;
    for (let n = 0; n < cars.length && k >= 0 && cars[k] !== c; n++) k = cars[k].blocker;
    return k === -2;
  }

  function inCycle(c: TCar) {
    let k = c.blocker;
    for (let n = 0; n < cars.length && k >= 0; n++) {
      if (cars[k] === c) return true;
      k = cars[k].blocker;
    }
    return false;
  }

  // Free stretch of this edge at lateral `lat` (travel frame) from s − back to s + ahead, cars and player.
  function laneFree(c: TCar, lat: number, back: number, ahead: number, car: CarSample) {
    const e = edges[c.edge];
    for (const o of cars) {
      if (o === c || !o.active) continue;
      if (!o.path && o.edge === c.edge) {
        const os = o.dir === c.dir ? o.s : e.length - o.s;
        const ol = o.dir === c.dir ? o.lat : -o.lat;
        if (os > c.s - back && os < c.s + ahead && Math.abs(ol - lat) < 2.2) return false;
      }
      // About to turn into this edge against us.
      // Turning into this edge against us within ~8 s.
      if (!o.path && o.next === c.edge && o.nextDir !== c.dir && e.length - c.s < ahead + 10) {
        if ((L.sEnd(edges[o.edge], o.dir) - o.s) / Math.max(o.speed, 3) < 8) return false;
      }
      if (o.path && (o.x - c.x) ** 2 + (o.z - c.z) ** 2 < 144) return false;
      if (o.path && o.next === c.edge && o.nextDir !== c.dir) return false;
    }
    const fx = Math.sin(c.heading);
    const fz = Math.cos(c.heading);
    const dx = car.x - c.x;
    const dz = car.z - c.z;
    const along = dx * fx + dz * fz;
    const right = -(dx * fz - dz * fx) + c.lat;
    return !(along > -back && along < ahead && Math.abs(right - lat) < 3);
  }

  // ---------- director ----------
  function approve(c: TCar, type: 'uturn' | 'park'): boolean {
    const d2 = dist2P(c.x, c.z);
    if (d2 < 15 * 15) return false;
    const along = (c.x - px) * pfx + (c.z - pz) * pfz;
    const side = Math.abs((c.x - px) * pfz - (c.z - pz) * pfx);
    if (along > 0 && along < Math.max(30, DIRECTOR_FRONT * pSpeed) && side < 15) return false;
    if (d2 > DIRECTOR_R * DIRECTOR_R && !c.visible) return true;
    if (time - director.near < DIRECTOR_GAP || time - director[type] < DIRECTOR_CD[type]) return false;
    director.near = time;
    director[type] = time;
    return true;
  }

  function logSpecial(c: TCar, type: 'uturn' | 'park' | 'curb') {
    stats.specials.push({ t: time, type, visible: c.visible });
  }

  function nextAttempt(c: TCar) {
    c.spT =
      c.persona === 'dolmus' ? rnd(rand, DOLMUS_EVERY)
      : c.persona === 'taxi' ? rnd(rand, TAXI_EVERY)
      : c.persona === 'parker' ? rnd(rand, PARK_EVERY)
      : Infinity;
  }

  function endSpecial(c: TCar) {
    c.special = 'none';
    c.phase = 0;
    c.latGoal = L.laneOff(edges[c.edge]);
    nextAttempt(c);
  }

  // Starts a special if this car's turn has come and the spot allows it.
  function trySpecial(c: TCar, car: CarSample) {
    const e = edges[c.edge];
    const room = L.sEnd(e, c.dir) - c.s;
    if (c.persona === 'dolmus' || (c.persona === 'taxi' && rand() >= TAXI_UTURN_SHARE)) {
      const sA = c.dir > 0 ? c.s : e.length - c.s;
      const free = opt.curbFree?.(e.id, c.dir > 0 ? -1 : 1, sA, sA + c.dir * 14) ?? true;
      if (room > CURB_ROOM && free && c.s > L.sStart(e, c.dir) + 4 && laneFree(c, L.curbOff(e), 6, 20, car)) {
        c.special = 'curb';
        c.phase = 0;
        c.spT = TELEGRAPH;
        logSpecial(c, 'curb');
        return;
      }
    } else if (c.persona === 'taxi') {
      const ok = !e.oneWay && e.width >= UTURN_MIN_WIDTH && L.usable(e.id) && room > 15 && c.s > L.sStart(e, c.dir) + 12
        && laneFree(c, L.laneOff(e), 25, 2, car) && laneFree(c, -L.laneOff(e), 40, 40, car);
      if (ok && approve(c, 'uturn')) {
        c.special = 'uturn';
        c.phase = 0;
        c.spT = TELEGRAPH;
        logSpecial(c, 'uturn');
        return;
      }
    } else if (c.persona === 'parker') {
      if (room > 30 && c.s > L.sStart(e, c.dir) + 10 && laneFree(c, L.curbOff(e), 8, 10, car) && approve(c, 'park')) {
        c.special = 'park';
        c.phase = 0;
        c.spT = TELEGRAPH + 0.2;
        logSpecial(c, 'park');
        return;
      }
    }
    c.spT = 3; // try again a bit further on
  }

  // Runs the active special; returns a speed cap.
  function runSpecial(c: TCar, dt: number, car: CarSample): number {
    const e = edges[c.edge];
    c.spT -= dt;
    if (c.special === 'curb') {
      if (c.phase === 0) {
        c.blink = 2;
        if (c.spT <= 0) c.phase = 1;
        return 5;
      }
      if (c.phase === 1) {
        c.blink = 2;
        c.latGoal = L.curbOff(e);
        if (L.sEnd(e, c.dir) - c.s < 8) endSpecial(c); // ran out of street: give up
        else if (Math.abs(c.lat - c.latGoal) < 0.15) {
          if (c.speed < 0.1) {
            c.phase = 2;
            c.spT = rnd(rand, c.persona === 'dolmus' ? DOLMUS_STOP : TAXI_STOP);
          }
          return 0;
        }
        return Math.abs(c.lat - c.latGoal) < 0.6 ? 2 : 4;
      }
      if (c.phase === 2) {
        c.blink = c.persona === 'taxi' ? 3 : 2;
        if (c.spT <= 0) {
          c.phase = 3;
          c.spT = TELEGRAPH;
        }
        return 0;
      }
      if (c.phase === 3) {
        c.blink = 1;
        if (c.spT <= 0 && laneFree(c, L.laneOff(e), 30, 6, car)) {
          c.phase = 4;
          c.latGoal = L.laneOff(e);
        }
        return 0;
      }
      c.blink = 1;
      if (Math.abs(c.lat - c.latGoal) < 0.1) endSpecial(c);
      return 4;
    }
    if (c.special === 'park') {
      c.blink = 3;
      if (c.phase === 0) {
        if (c.spT <= 0 && c.speed < 0.1) {
          c.phase = 1;
          c.spT = rnd(rand, PARK_STOP);
        }
        return Math.max(0, c.spT) * 3; // eases to a stop over the telegraph
      }
      if (c.phase === 1) {
        if (c.spT <= 0) {
          c.phase = 2;
          c.spT = TELEGRAPH;
        }
        return 0;
      }
      c.blink = 1; // already in its lane: signal, then simply drive on
      if (c.spT <= 0) endSpecial(c);
      return 0;
    }
    // uturn
    if (c.phase === 0) {
      c.blink = 1;
      if (c.spT > 0) return 3;
      if (!laneFree(c, -L.laneOff(e), 35, 35, car) || L.sEnd(e, c.dir) - c.s < 10) {
        endSpecial(c);
        return Infinity;
      }
      c.phase = 1;
      c.path = L.uturnPath(e, c.dir, c.s);
      c.pathD = 0;
      return 3;
    }
    c.blink = 1;
    return 3.5;
  }

  // ---------- spawning ----------
  function personaFor(c: TCar): Persona {
    if (c.kind === 'dolmus') return 'dolmus';
    if (opt.isTaxi(c.slot)) return 'taxi';
    const r = rand();
    return r < AGGRESSIVE_SHARE ? 'aggressive' : r < AGGRESSIVE_SHARE + PARKER_SHARE ? 'parker' : 'normal';
  }

  function activate(c: TCar, edge: number, dir: 1 | -1, s: number) {
    const e = edges[edge];
    c.active = true;
    c.gen++;
    c.unseenT = 0;
    c.mode = 'drive';
    c.persona = personaFor(c);
    c.edge = edge;
    c.dir = dir;
    c.s = s;
    c.lat = c.latGoal = L.laneOff(e);
    c.path = null;
    c.pathNode = -1;
    c.committed = false;
    c.route.length = 0;
    c.ri = 0;
    const d = P(c);
    c.cruise = CLASS_SPEED[e.speed] * rnd(rand, d.speed);
    c.speed = c.prevSpeed = Math.min(c.cruise * 0.8, CLASS_SPEED[e.speed]);
    c.hOff = 0;
    c.blink = 0;
    c.blocker = -1;
    c.waitT = c.lineT = c.holdT = c.ignoreAi = c.blockP = c.blockedT = c.backT = c.giveWayT = c.hitStop = c.nearPending = 0;
    c.ot = c.otT = c.knockT = c.recoverT = 0;
    c.hornCd = rand() * 3;
    c.special = 'none';
    c.phase = 0;
    nextAttempt(c);
    c.spT *= 0.3 + rand() * 0.7; // stagger the first attempt
    c.upright = true;
    planNext(c);
    place(c);
  }

  function deactivate(c: TCar) {
    release(c);
    c.active = false;
    c.path = null;
    c.mode = 'drive';
    c.y = -50;
  }

  // A spot on a random lane in the ring [min, max] around the player; `view` set: out of view and heading in.
  function findSpot(c: TCar, min: number, max: number, view: TrafficView | null, tries: number) {
    for (let t = 0; t < tries; t++) {
      const e = edges[Math.floor(rand() * edges.length)];
      if (!L.usable(e.id) || rand() * 1.3 > DISTRICT_W[e.district] || (big(c) && e.speed === 'alley')) continue;
      const dir: 1 | -1 = e.oneWay || rand() < 0.5 ? 1 : -1;
      const [s0, s1] = [L.sStart(e, dir) + 3, L.sEnd(e, dir) - 3];
      if (s1 <= s0) continue;
      const s = s0 + rand() * (s1 - s0);
      const q = L.lanePoint(e, dir, s, L.laneOff(e));
      const d2 = dist2P(q.x, q.z);
      if (d2 < min * min || d2 > max * max) continue;
      if (view) {
        if (t < tries * 0.75 && (px - q.x) * q.dx + (pz - q.z) * q.dz <= 0) continue; // mostly lanes heading in
        if (view.visible(q.x, q.y + 0.8, q.z, 4)) continue;
      }
      const [x, z] = [q.x, q.z];
      if (cars.some((o) => o.active && (o.x - x) ** 2 + (o.z - z) ** 2 < SPAWN_CLEAR * SPAWN_CLEAR)) continue;
      return { edge: e.id, dir, s };
    }
    return null;
  }

  function freeCar(): TCar | undefined {
    const free = cars.filter((c) => !c.active);
    return free[Math.floor(rand() * free.length)];
  }

  function fill(n: number) {
    for (let k = 0; k < n; k++) {
      const c = freeCar();
      const spot = c && findSpot(c, RESET_MIN, BUBBLE, null, 60);
      if (!c || !spot) return;
      activate(c, spot.edge, spot.dir, spot.s);
      stats.resetFills++;
    }
  }

  function population(dt: number, view: TrafficView) {
    const want = target();
    let n = cars.reduce((a, c) => a + (c.active ? 1 : 0), 0);
    for (const c of cars) {
      if (!c.active) continue;
      const gone =
        despawnable(c, DESPAWN_R)
        || (c.mode === 'wreck' && despawnable(c, WRECK_FAR))
        || (c.waitT > STUCK_T && despawnable(c, STUCK_FAR));
      if (gone) {
        deactivate(c);
        stats.despawns++;
        n--;
      }
    }
    if (n > want + 1) {
      let far: TCar | null = null;
      for (const c of cars) if (c.active && despawnable(c, SURPLUS_R) && (!far || dist2P(c.x, c.z) > dist2P(far.x, far.z))) far = c;
      if (far) {
        deactivate(far);
        stats.despawns++;
      }
    }
    spawnT -= dt;
    if (n < want && spawnT <= 0) {
      spawnT = SPAWN_EVERY;
      const c = freeCar();
      const spot = c && findSpot(c, SPAWN_MIN, BUBBLE, view, 12);
      if (c && spot) {
        activate(c, spot.edge, spot.dir, spot.s);
        stats.spawns++;
      }
    }
  }

  // ---------- knocks ----------
  function loosen(c: TCar) {
    release(c);
    c.path = null;
    c.special = 'none';
    c.ot = 0;
    c.mode = 'knocked';
    c.knockT = KNOCK_T;
    c.kvx = Math.sin(c.heading) * c.speed;
    c.kvz = Math.cos(c.heading) * c.speed;
    c.kvy = 0;
    c.struck = false;
    c.kspin = 0;
  }

  // Will the player's box (three circles along it) touch c's within PRE_T, closing fast?
  let preChecks = 0;
  function aboutToHit(c: TCar, car: CarSample) {
    const dx = car.x - c.x;
    const dz = car.z - c.z;
    const d2 = dx * dx + dz * dz;
    if (d2 > PRE_RANGE * PRE_RANGE) return false;
    const [fx, fz] = [Math.sin(c.heading), Math.cos(c.heading)];
    const [rvx, rvz] = [car.vx - fx * c.speed, car.vz - fz * c.speed];
    if (-(rvx * dx + rvz * dz) / (Math.sqrt(d2) || 1) < PRE_CLOSING || preChecks++ >= PRE_MAX) return false;
    const [px, pz] = [Math.sin(car.heading), Math.cos(car.heading)];
    for (const t of PRE_T) {
      for (const k of [-1.3, 0, 1.3]) {
        const qx = dx + rvx * t + px * k;
        const qz = dz + rvz * t + pz * k;
        const qa = Math.max(Math.abs(qx * fx + qz * fz) - c.halfL, 0);
        const ql = Math.max(Math.abs(qx * fz - qz * fx) - c.halfW, 0);
        if (qa * qa + ql * ql < (PLAYER_HALF_W + 0.1) ** 2) return true;
      }
    }
    return false;
  }

  function knock(c: TCar, car: CarSample) {
    loosen(c);
    // Push away from the player, roughly the share of the impact a ~900 kg car takes from a 1200 kg one.
    const [dx, dz] = [c.x - car.x, c.z - car.z];
    const l = Math.hypot(dx, dz) || 1;
    const push = car.impact * 0.8;
    c.kvx = Math.sin(c.heading) * c.speed + (dx / l) * push;
    c.kvz = Math.cos(c.heading) * c.speed + (dz / l) * push;
    // Off-centre hits spin it: the player's velocity crossed with the offset.
    c.kspin = Math.max(-3, Math.min(3, ((dx * car.vz - dz * car.vx) / l) * 0.12));
    c.kvy = KNOCK_LIFT;
    c.struck = true;
    stats.knocks++;
  }

  // After a knock: back into traffic if upright and on the road, otherwise a hazard-lit wreck (rule 1 clears it).
  function settle(c: TCar) {
    c.mode = 'wreck';
    c.blink = 3;
    const pos = graph.locate(c.x, c.z);
    if (!c.upright || pos.kind === 'off') return;
    let node = pos.kind === 'node' ? pos.node : -1;
    // Its street (or, inside a junction disc, any street there): straight back into the lane where it stands.
    const cands = pos.kind === 'edge' ? [pos.edge] : nodes[pos.node].edges;
    for (const id of cands) {
      if (!L.usable(id)) continue;
      const e = edges[id];
      const pr = L.project(e, c.x, c.z);
      for (const dir of [1, -1] as const) {
        if (dir < 0 && e.oneWay) continue;
        const s = dir > 0 ? pr.sA : e.length - pr.sA;
        const lat = dir > 0 ? -pr.left : pr.left;
        const q = L.lanePoint(e, dir, s, 0);
        const off = wrap(c.heading - Math.atan2(q.dx, q.dz));
        if (Math.abs(off) > 1.3 || Math.abs(lat) > e.width / 2 + 0.3) continue;
        if (s < L.sStart(e, dir) || s > L.sEnd(e, dir)) {
          if (pos.kind === 'edge') node = s < L.sStart(e, dir) ? L.startNode(e, dir) : L.endNode(e, dir);
          continue;
        }
        c.edge = e.id;
        c.dir = dir;
        c.s = s;
        c.lat = lat;
        c.hOff = off;
        c.route.length = 0;
        c.ri = 0;
        return recover(c);
      }
    }
    if (node < 0) return;
    // In or at a junction: a short path onto the best-aligned lane leaving it.
    let best = -1;
    let bestOff = 1.3;
    // Never hit: it still knows where it was going.
    if (!c.struck && nodes[node].edges.includes(c.next) && L.usable(c.next) && L.legal(c.next, node) && c.next !== c.edge) best = c.next;
    else for (const id of nodes[node].edges) {
      if (!L.usable(id) || !L.legal(id, node)) continue;
      const e = edges[id];
      const q = L.lanePoint(e, e.a === node ? 1 : -1, L.sStart(e, e.a === node ? 1 : -1), L.laneOff(e));
      if (Math.hypot(q.x - c.x, q.z - c.z) < 3) continue;
      const off = Math.abs(wrap(c.heading - Math.atan2(q.x - c.x, q.z - c.z)));
      if (off < bestOff) [best, bestOff] = [id, off];
    }
    if (best < 0) return;
    const e = edges[best];
    const dir: 1 | -1 = e.a === node ? 1 : -1;
    c.path = L.rejoinPath(c.x, c.y, c.z, c.heading, e, dir);
    c.pathD = 0;
    c.pathNode = node; // claimed once the recovery pause is over
    c.edge = c.next = best;
    c.dir = c.nextDir = dir;
    c.lat = L.laneOff(e);
    c.hOff = 0;
    c.route.length = 0;
    c.ri = -1; // leavePath steps it to 0: a fresh route from the lane's end
    recover(c);
  }

  function recover(c: TCar) {
    c.mode = 'drive';
    c.latGoal = L.laneOff(edges[c.edge]);
    // Never hit (went dynamic for a predicted crash that didn't come): just carry on.
    if (c.struck) c.speed = 0;
    c.recoverT = c.struck ? RECOVER_T : 0.01; // a tick, so a junction rejoin still gets claimed
    c.special = 'none';
    c.ot = 0;
    nextAttempt(c);
    if (!c.path) planNext(c);
    stats.recovered++;
  }

  // ---------- one car ----------
  function contact(c: TCar, dt: number, car: CarSample) {
    const fx = Math.sin(c.heading);
    const fz = Math.cos(c.heading);
    const dx = car.x - c.x;
    const dz = car.z - c.z;
    const qa = Math.max(Math.abs(dx * fx + dz * fz) - c.halfL, 0);
    const ql = Math.max(Math.abs(dx * fz - dz * fx) - c.halfW, 0);
    const gap = Math.hypot(qa, ql);
    if (live && car.impact >= HIT_IMPACT && gap < HIT_REACH && c.hitStop <= 0) {
      events.push({ type: 'trafficHit', impact: car.impact });
      c.hitStop = HIT_STOP;
      c.nearPending = 0;
      honks.push({ x: c.x, z: c.z });
      if (car.impact >= KNOCK_IMPACT && c.mode === 'drive') knock(c, car);
      c.struck = true;
    }
    if (c.nearPending > 0) {
      c.nearPending -= dt;
      if (c.nearPending <= 0) {
        c.nearCd = NEAR_COOLDOWN;
        if (live) events.push({ type: 'nearMiss', target: 'car' });
      }
    } else if (live && c.nearCd <= 0 && c.hitStop <= 0 && car.speed > NEAR_SPEED) {
      const clearance = gap - PLAYER_HALF_W;
      if (clearance > 0.05 && clearance < NEAR_GAP) c.nearPending = NEAR_CONFIRM;
    }
  }

  function step(c: TCar, dt: number, car: CarSample) {
    c.hitStop = Math.max(0, c.hitStop - dt);
    c.nearCd = Math.max(0, c.nearCd - dt);
    contact(c, dt, car);
    if (live && c.mode === 'drive' && aboutToHit(c, car)) {
      loosen(c);
      stats.preKnocks++;
    }
    if (c.mode !== 'drive') c.blocker = -1;
    if (c.mode === 'knocked') {
      c.knockT -= dt;
      c.blink = 0;
      c.braking = false;
      if ((c.knockT <= 0 && c.speed < 1.2) || c.knockT < -4 || (!c.struck && c.knockT < KNOCK_T - LOOSE_T)) {
        settle(c);
        if ((c.mode as Mode) === 'wreck') {
          stats.wrecks++;
          if (!c.struck) stats.wrecksUnhit++;
        }
        c.knockT = 0;
      }
      return;
    }
    if (c.mode === 'wreck') {
      c.blink = 3;
      c.braking = false;
      // The player may have shoved it back onto the road.
      c.knockT -= dt;
      if (c.knockT < -WRECK_RETRY && c.upright) {
        c.knockT = 0;
        settle(c);
      }
      return;
    }
    const d = P(c);
    const e = edges[c.edge];
    c.ignoreAi = Math.max(0, c.ignoreAi - dt);
    c.hornCd = Math.max(0, c.hornCd - dt);
    c.blink = 0;

    // ---- obstacles ----
    const sc = scan(c, car);
    const gap = sc.gap;
    c.blocker = sc.who;
    const stopped = c.speed < 0.3;
    if (sc.who !== -1 && stopped) c.blockedT += dt;
    else c.blockedT = 0;
    c.blockP = sc.who === -2 && gap < 4 ? c.blockP + dt : 0;
    if (c.blockedT > d.honkAfter && c.hornCd <= 0) {
      if (rand() < d.honkChance) honks.push({ x: c.x, z: c.z });
      c.hornCd = d.honkCd;
    }
    if (c.blockP > STANDOFF && c.backT <= 0 && !c.path && c.s > L.sStart(e, c.dir) + 1 && laneFree(c, c.lat, 8, -c.halfL, car)) {
      c.backT = BACK_TIME;
      c.blockP = 0;
    }

    // ---- target speed ----
    let v = c.cruise;
    if (c.recoverT > 0) {
      c.recoverT -= dt;
      c.blink = 1;
      v = 0;
      // Rejoining through a junction it already stands in: claim it, so nobody else starts across.
      if (c.recoverT <= 0 && c.path && c.pathNode >= 0 && !c.committed) {
        // Wait for the ring, unless the ring is waiting for us (we stand in its way).
        const k = L.roundabout[c.pathNode] ? ringBusy(c, c.pathNode, c.path, RING_GAP) : -1;
        if (k >= 0 && cars[k].speed > 0.2) {
          c.recoverT = 0.2;
          c.blocker = k;
        } else claim(c, c.pathNode);
      }
    }
    if (c.path) {
      const ring = c.pathNode >= 0 && L.roundabout[c.pathNode];
      v = Math.min(v, ring ? RING_SPEED : turnSpeed(c, c.path));
      // Still on the entry curve: hold short of the ring while someone comes round.
      const merge = c.path.cum[c.path.raw1];
      if (ring && c.pathD < merge - c.halfL - RING_HOLD + 0.5 && ringBusy(c, c.pathNode, c.path, RING_GAP) >= 0) {
        v = Math.min(v, Math.sqrt(2 * SOFT_DECEL * Math.max(0, merge - c.pathD - c.halfL - RING_HOLD)));
      }
    } else {
      const dEnd = L.sEnd(e, c.dir) - c.s;
      if (dEnd < BLINK_AHEAD && c.special === 'none' && c.ot === 0 && c.next !== c.edge) {
        const side = L.turnSide(e, c.dir, c.next);
        if (side) c.blink = side < 0 ? 1 : 2;
      }
      if (c.nextPath) v = Math.min(v, Math.sqrt(turnSpeed(c, c.nextPath) ** 2 + 2 * 2.5 * Math.max(0, dEnd - 4)));
      if (!c.committed) {
        const commitAt = Math.max(5, (c.speed * c.speed) / (2 * SOFT_DECEL) + 3);
        if (dEnd < commitAt && c.special === 'none' && c.ot === 0 && !tryCommit(c)) {
          if (stopped && dEnd < c.halfL + 3) c.lineT += dt;
        }
        // Waiting cars stop with the front bumper at the curb line, clear of the junction paths.
        // In a narrow two-way street turning cars cut close: wait further back.
        const hold = L.laneOff(e) < 1.5 && !e.oneWay ? -1.5 : 0.7;
        if (!c.committed) v = Math.min(v, Math.sqrt(2 * SOFT_DECEL * Math.max(0, dEnd - c.halfL + hold)));
        // ...and well back from the mouth while someone is already turning in.
        if (!c.committed && !e.oneWay && e.width < NARROW && dEnd > NARROW_CLEAR - c.halfL) {
          const o = cars.find((o) => o.active && o !== c && (o.path || o.committed) && o.next === c.edge && o.nextDir !== c.dir && o.speed > 0.2);
          if (o) {
            v = Math.min(v, Math.sqrt(2 * SOFT_DECEL * Math.max(0, dEnd - NARROW_CLEAR - c.halfL)));
            if (c.blocker === -1) c.blocker = o.id;
          }
        }
      } else {
        c.lineT = 0;
        c.holdT = stopped ? c.holdT + dt : 0;
        if (c.holdT > COMMIT_HOLD) release(c); // stuck short of the junction: let the others through
      }
      // Specials and overtaking happen mid-block only.
      if (c.special === 'none' && c.ot === 0 && c.recoverT <= 0) {
        c.spT -= dt;
        if (c.spT <= 0 && !c.committed) trySpecial(c, car);
      }
      if (c.special !== 'none') v = Math.min(v, runSpecial(c, dt, car));
      v = Math.min(v, overtake(c, dt, car));
      if (c.ot === 0 && c.special === 'none') c.latGoal = L.laneOff(e);
    }
    if (c.special === 'uturn' && c.path) v = Math.min(v, runSpecial(c, dt, car));
    if (gap < LOOK) v = Math.min(v, Math.max(0, gap - d.minGap) / d.headway);
    if (gap < d.minGap * 0.6) v = 0;
    if (c.hitStop > 0) v = 0;
    if (c.giveWayT > 0 && c.backT <= 0) {
      c.giveWayT -= dt;
      v = 0;
    }

    c.prevSpeed = c.speed;
    if (c.speed < v) c.speed = Math.min(v, c.speed + d.accel * dt);
    else c.speed = Math.max(v, c.speed - (v < c.speed - 2 || gap < d.minGap * 1.5 ? HARD_DECEL : SOFT_DECEL) * dt);
    c.braking = c.speed < c.prevSpeed - 0.8 * dt || (c.speed < 0.2 && c.active);

    // ---- deadlock breaker ----
    const byChoice = c.special !== 'none' || c.hitStop > 0 || c.recoverT > 0 || c.giveWayT > 0 || waitsOnPlayer(c);
    c.waitT = stopped && !byChoice ? c.waitT + dt : 0;
    if (c.waitT > DEADLOCK_T && c.blocker >= 0 && inCycle(c)) breakDeadlock(c, car);

    // ---- move ----
    if (c.backT > 0) {
      c.backT -= dt;
      c.speed = 0;
      if (laneFree(c, c.lat, c.halfL * 2 + 1.5, -c.halfL, car)) c.s = Math.max(L.sStart(e, c.dir), c.s - BACK_SPEED * dt);
      else c.backT = 0;
    } else if (c.path) {
      c.pathD += c.speed * dt;
      if (c.pathD >= c.path.len) leavePath(c);
    } else {
      const end = L.sEnd(e, c.dir);
      const s = c.s + c.speed * dt;
      if (s >= end && c.committed && c.nextPath) {
        c.path = c.nextPath;
        c.pathD = s - end;
        c.latGoal = c.lat = L.laneOff(e);
      } else c.s = s >= end ? Math.max(c.s, end) : s;
    }
    const dl = c.latGoal - c.lat;
    c.lat += Math.sign(dl) * Math.min(Math.abs(dl), LAT_RATE * dt);
    if (c.hOff) c.hOff -= c.hOff * Math.min(1, (c.speed * dt) / 5);
    place(c);
  }

  function turnSpeed(c: TCar, p: Path) {
    // Straight-ish paths keep more speed.
    const straight = Math.hypot(p.pts[0] - p.pts[p.pts.length - 3], p.pts[2] - p.pts[p.pts.length - 1]) / p.len;
    return straight > 0.97 ? Math.min(c.cruise, 9) : TURN_SPEED;
  }

  function leavePath(c: TCar) {
    const over = c.pathD - c.path!.len;
    if (c.special === 'uturn') {
      const e = edges[c.edge];
      const q = L.pathPoint(c.path!, c.path!.len);
      c.dir = -c.dir as 1 | -1;
      c.s = L.project(e, q.x, q.z).sA;
      if (c.dir < 0) c.s = e.length - c.s;
      c.path = null;
      endSpecial(c);
      c.lat = c.latGoal;
      c.route.length = 0;
      c.ri = 0;
      planNext(c);
      return;
    }
    release(c);
    c.path = null;
    c.edge = c.next;
    c.dir = c.nextDir;
    c.ri++;
    const e = edges[c.edge];
    c.s = L.sStart(e, c.dir) + over;
    c.lat = c.latGoal = L.laneOff(e);
    c.cruise = CLASS_SPEED[e.speed] * rnd(rand, P(c).speed);
    planNext(c);
  }

  // Around a stopped car (double parker, wreck) when the other lane is clear; returns a speed cap.
  function overtake(c: TCar, dt: number, car: CarSample): number {
    const e = edges[c.edge];
    const otLat = -L.laneOff(e);
    const canLane = !e.oneWay || e.lanes === 2;
    if (c.ot === 0) {
      const o = c.blocker >= 0 ? cars[c.blocker] : null;
      if (!o || !canLane || c.special !== 'none' || c.committed) return Infinity;
      const parker = o.special === 'park' && o.phase >= 1 && o.edge === c.edge && o.dir === c.dir && !o.path;
      if (!parker && o.mode === 'drive') return Infinity;
      // A knocked car's lane fields are stale: place it by distance ahead.
      const os = c.s + scanOut.gap + c.halfL + o.halfL;
      const past = os + o.halfL + c.halfL + OT_BACK_GAP;
      if (past > L.sEnd(e, c.dir) - 2 || scanOut.gap > 12) return Infinity;
      c.ot = 1;
      c.otT = OT_SIGNAL;
      c.otPast = past;
      c.otStart = os - o.halfL - c.halfL;
    }
    if (c.ot === 1) {
      c.blink = 1;
      c.otT -= dt;
      if (c.otT > 0) return 2;
      if (!laneFree(c, otLat, 6, P(c).otClear, car)) {
        c.otT = 0.5; // keep signalling, wait for a gap
        return 0;
      }
      c.ot = 2;
      c.latGoal = otLat;
    }
    if (c.ot === 2) {
      c.blink = 1;
      c.latGoal = otLat;
      // Someone came round the corner after all: duck back in if not yet level with the obstacle.
      const o = c.blocker >= 0 ? cars[c.blocker] : null;
      const headOn = o && Math.cos(o.heading - c.heading) < -0.5 && scanOut.gap < 20;
      const room = laneFree(c, L.laneOff(e), c.halfL + 3, c.halfL + 4, car);
      if ((c.s > c.otPast && room) || (headOn && c.s < c.otStart - 1 && room) || L.sEnd(e, c.dir) - c.s < 4) {
        c.ot = 3;
        c.latGoal = L.laneOff(e);
      }
      return Math.abs(c.lat - otLat) < 0.5 ? 6 : 3;
    }
    c.blink = 2;
    c.latGoal = L.laneOff(e);
    if (Math.abs(c.lat - c.latGoal) < 0.1) c.ot = 0;
    return 6;
  }

  function breakDeadlock(c: TCar, car: CarSample) {
    stats.deadlocks++;
    stats.deadlockWait += c.waitT;
    stats.deadlockMax = Math.max(stats.deadlockMax, c.waitT);
    c.waitT = 0;
    const members: TCar[] = [];
    for (let k = c.blocker; k >= 0 && members.length < cars.length; k = cars[k].blocker) {
      members.push(cars[k]);
      if (cars[k] === c) break;
    }
    // 1. A member vanishes where nobody can see it.
    const gone = members.find((o) => despawnable(o, STUCK_FAR));
    if (gone) {
      deactivate(gone);
      stats.despawns++;
      return;
    }
    // 2. Nobody watching: squeeze through.
    if (members.every((o) => !o.visible)) {
      c.ignoreAi = GHOST_T;
      stats.ghosts++;
      return;
    }
    // 3. The member with the most room behind backs up (reverse lights) and lets the others go first.
    let best: TCar | null = null;
    let bestRoom = 3;
    for (const o of members) {
      if (o.mode !== 'drive' || o.path || o.backT > 0) continue;
      const room = roomBehind(o, car);
      if (room > bestRoom) [best, bestRoom] = [o, room];
    }
    if (!best) return; // wait and try again
    release(best);
    best.backT = Math.min(bestRoom - 1, BACK_MAX) / BACK_SPEED;
    best.giveWayT = GIVE_WAY_T;
    stats.reversals++;
  }

  // Free lane behind c (m), up to BACK_MAX + 1: other cars, the lane start and the player.
  function roomBehind(c: TCar, car: CarSample) {
    const e = edges[c.edge];
    let room = Math.min(BACK_MAX + 1, c.s - L.sStart(e, c.dir));
    for (const o of cars) {
      if (o === c || !o.active || o.path || o.edge !== c.edge || o.dir !== c.dir || o.s > c.s || Math.abs(o.lat - c.lat) > 2) continue;
      room = Math.min(room, c.s - o.s - c.halfL - o.halfL);
    }
    const [fx, fz] = [Math.sin(c.heading), Math.cos(c.heading)];
    const along = (car.x - c.x) * fx + (car.z - c.z) * fz;
    const side = Math.abs((car.x - c.x) * fz - (car.z - c.z) * fx);
    if (along < 0 && side < 2.5) room = Math.min(room, -along - c.halfL - PLAYER_HALF_L);
    return room;
  }

  return {
    cars,
    stats,
    update(dt: number, car: CarSample, view: TrafficView, clock01: number, isLive: boolean, out: CityEvent[], horns: { x: number; z: number }[]) {
      time += dt;
      clock = clock01;
      live = isLive;
      events = out;
      preChecks = 0;
      honks = horns;
      px = car.x;
      pz = car.z;
      pfx = Math.sin(car.heading);
      pfz = Math.cos(car.heading);
      pSpeed = car.speed;
      districtT -= dt;
      if (districtT <= 0) {
        district = districtAt(px, pz);
        districtT = 1;
      }
      for (const c of cars) {
        if (!c.active) continue;
        c.visible = dist2P(c.x, c.z) < NEAR_SEEN * NEAR_SEEN || view.visible(c.x, c.y + 0.8, c.z, c.halfL + 1.5);
        c.unseenT = c.visible ? 0 : c.unseenT + dt;
      }
      population(dt, view);
      for (const c of cars) if (c.active) step(c, dt, car);
      cut = false;
    },
    setDensity(mul: number) {
      if (mul === density) return;
      density = mul;
      if (cut) {
        for (const c of cars) if (c.active) deactivate(c);
        fill(target());
      }
    },
    // A scene cut (shift start, respawn, new layout): every car re-placed around (x, z), none closer than RESET_MIN.
    reset(x: number, z: number) {
      px = x;
      pz = z;
      district = districtAt(x, z);
      for (const o of occ) o.length = 0;
      for (const c of cars) if (c.active) deactivate(c);
      fill(target());
      cut = true;
    },
    knockedPose(c: TCar, x: number, y: number, z: number, heading: number, speed: number, upright: boolean) {
      c.x = x;
      c.y = y;
      c.z = z;
      c.heading = heading;
      c.speed = speed;
      c.upright = upright;
    },
  };
}

export type TrafficBrain = ReturnType<typeof createTrafficBrain>;
