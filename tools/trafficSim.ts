// Headless traffic check: runs trafficBrain on real trap layouts with a scripted player and chase camera for a few
// shifts and reports anything popping in or out of view, teleports, AI-AI overlaps, deadlocks, special events the
// player saw, average speeds, heading smoothness (per-frame heading jumps, yaw rate vs speed) and what the ram throws. MAP=city.json
// switches the map (default: the game's MAP_FILE); MOTOS=n courier count (default 3); YIELD=1 adds standing
// crossings (yield hook); JAM=1 the Live Traffic update, WEDDING=1 the convoy; DEBUG=1 prints the context of every violation.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/trafficSim.ts')).run();await s.close()})"
import { readFileSync } from 'node:fs';
import { MAP_FILE, createRoadGraph, type WorldGraph } from '../src/world/roadGraph';
import { setDistrictData } from '../src/world/districtMap';
import { closeStreets, withMurals } from '../src/world/trapLayout';
import type { CarSample, CityEvent, SpeedClass } from '../src/game/types';
import { seededRandom } from '../src/game/shift';
import { createTrafficBrain, type TCar, type TrafficView } from '../src/world/trafficBrain';
import { createLanes } from '../src/world/trafficPaths';

const SHIFTS = Number(process.env.SHIFTS ?? 4);
const SHIFT_SECONDS = 480;
const DT = 1 / 30;
const POOL = 23; // desktop: ceil(14 × 1.6)
const DOLMUS = 2;
const MOTOS = Number(process.env.MOTOS ?? 3); // couriers (not in the game's pool until a traffic moto model exists)
const CAM_BACK = 7;
const CAM_UP = 3;
const CAM_PITCH = 0.17; // rad down
const TAN_V = Math.tan((60 / 2) * (Math.PI / 180));
const TAN_H = TAN_V * (16 / 9);
const VIEW_FAR = 320;
const PLAYER_SPEED = 12;
const STOP_EVERY = 45; // s: a delivery stop
const STOP_FOR = 6;
const SPIN_EVERY = 70; // s: the player turns round on the spot (worst case for what the camera sees)
const KNOCK_EVERY = 90; // s: a hard hit on the nearest car
// The player stops dead in a car's way (as if teleported there): across its lane, half on the curb, or right on
// its nose. Traffic must stop short or back off / go round, never stay inside the player.
const PARKED_EVERY = 40; // s
const PARKED_FOR = 12;
const PARKED_KINDS = ['across', 'curb', 'onNose'] as const;
const STUCK_IN_PLAYER = 3; // s: longest a car may stay inside the player's box (backing out of a deep drop-in)
// Smooth driving: a driving car's heading may change at most this much in one frame, and its yaw rate stays
// within what a car on a R_MIN turning circle could do at its speed (moved distance / frame: reversing counts too) (+ YAW_SLACK m/s: no turning on the spot).
const FRAME_JUMP_MAX = 4; // deg
const R_MIN = { car: 2.25, dolmus: 2.25, moto: 1.5 }; // m (cars: the tightest acute street corners are ≈ 2.3 m)
const YAW_SLACK = 0.5; // m/s

// Rectangles (centre, heading, half sizes) overlap? Separating axis test on the four box axes.
type Box = { x: number; z: number; heading: number; halfL: number; halfW: number };
function overlap(a: Box, b: Box) {
  const axes = [a.heading, a.heading + Math.PI / 2, b.heading, b.heading + Math.PI / 2];
  const ext = (c: Box, ax: number, ay: number) => {
    const [fx, fz] = [Math.sin(c.heading), Math.cos(c.heading)];
    return Math.abs(fx * ax + fz * ay) * (c.halfL - 0.1) + Math.abs(fz * ax - fx * ay) * (c.halfW - 0.1);
  };
  for (const h of axes) {
    const [ax, ay] = [Math.sin(h), Math.cos(h)];
    const d = Math.abs((b.x - a.x) * ax + (b.z - a.z) * ay);
    if (d > ext(a, ax, ay) + ext(b, ax, ay)) return false;
  }
  return true;
}

export async function run() {
  const file = process.env.MAP ? `map/${process.env.MAP}` : MAP_FILE;
  const graph = createRoadGraph(JSON.parse(readFileSync(`public/${file}`, 'utf8')));
  setDistrictData(graph.map);
  withMurals(graph);
  const rand = seededRandom(Number(process.env.SEED ?? 11));
  const brain = createTrafficBrain(graph, {
    cars: POOL - DOLMUS,
    dolmus: DOLMUS,
    base: 14,
    carDims: { halfL: 2.2, halfW: 0.92 },
    dolmusDims: { halfL: 2.7, halfW: 1.0 },
    motos: MOTOS,
    motoDims: { halfL: 1.05, halfW: 0.4 },
    isTaxi: (slot) => slot % 4 === 2,
    rand,
  });
  const L = createLanes(graph);
  const cars = brain.cars;

  // ---- scripted player: drives legal lanes, picks random exits, stops for deliveries and AI cars ----
  const pl = { edge: 0, dir: 1 as 1 | -1, s: 0, path: null as ReturnType<typeof L.junctionPath> | null, pathD: 0, next: 0, nextDir: 1 as 1 | -1, x: 0, z: 0, heading: 0, speed: 0 };
  function plPick() {
    const e = graph.edges[pl.edge];
    const node = L.endNode(e, pl.dir);
    const exits = graph.nodes[node].edges.filter((id) => id !== pl.edge && L.usable(id) && L.legal(id, node));
    pl.next = exits.length ? exits[Math.floor(rand() * exits.length)] : pl.edge;
    pl.nextDir = pl.next === pl.edge ? (-pl.dir as 1 | -1) : graph.edges[pl.next].a === node ? 1 : -1;
  }
  function plPlace() {
    const q = pl.path ? L.pathPoint(pl.path, pl.pathD) : L.lanePoint(graph.edges[pl.edge], pl.dir, pl.s, L.laneOff(graph.edges[pl.edge]));
    pl.x = q.x;
    pl.z = q.z;
    pl.heading = Math.atan2(q.dx, q.dz);
  }
  function plStart() {
    const sp = graph.spawn;
    const pos = graph.locate(sp.x, sp.z);
    pl.edge = pos.kind === 'edge' && L.usable(pos.edge) ? pos.edge : graph.edges.find((e) => L.usable(e.id))!.id;
    const e = graph.edges[pl.edge];
    pl.dir = e.oneWay ? 1 : 1;
    pl.s = L.project(e, sp.x, sp.z).sA;
    pl.path = null;
    plPick();
    plPlace();
  }
  function plStep(dt: number, stopped: boolean) {
    // Polite: stops for an AI car right ahead.
    const [fx, fz] = [Math.sin(pl.heading), Math.cos(pl.heading)];
    const blocked = cars.some((c) => {
      if (!c.active || c.mode !== 'drive') return false; // shoves wrecks aside
      const [dx, dz] = [c.x - pl.x, c.z - pl.z];
      const along = dx * fx + dz * fz;
      return along > 0 && along < 9 && Math.abs(dx * fz - dz * fx) < 1.8;
    });
    const target = stopped || blocked ? 0 : PLAYER_SPEED;
    pl.speed = pl.speed < target ? Math.min(target, pl.speed + 4 * dt) : Math.max(target, pl.speed - 9 * dt);
    if (pl.path) {
      pl.pathD += pl.speed * dt;
      if (pl.pathD >= pl.path.len) {
        pl.path = null;
        pl.edge = pl.next;
        pl.dir = pl.nextDir;
        pl.s = L.sStart(graph.edges[pl.edge], pl.dir);
        plPick();
      }
    } else {
      const e = graph.edges[pl.edge];
      pl.s += pl.speed * dt;
      if (pl.s >= L.sEnd(e, pl.dir)) {
        pl.path = L.junctionPath(e, pl.dir, pl.next, pl.nextDir);
        pl.pathD = 0;
      }
    }
    plPlace();
  }
  function plSpin() {
    if (pl.path || graph.edges[pl.edge].oneWay) return;
    const e = graph.edges[pl.edge];
    pl.dir = -pl.dir as 1 | -1;
    pl.s = Math.max(e.length - pl.s, L.sStart(e, pl.dir));
    plPick();
    plPlace();
  }

  // ---- camera ----
  let cam = { x: 0, y: 0, z: 0, fx: 0, fz: 1 };
  const view: TrafficView = {
    visible(x, y, z, r) {
      const [dx, dy, dz] = [x - cam.x, y - cam.y, z - cam.z];
      if (dx * dx + dy * dy + dz * dz > (VIEW_FAR + r) ** 2) return false;
      const fwd = dx * cam.fx + dz * cam.fz;
      const lat = dx * cam.fz - dz * cam.fx;
      const up = dy + fwd * Math.tan(CAM_PITCH);
      if (fwd < -r) return false;
      return Math.abs(lat) <= fwd * TAN_H + r * Math.hypot(1, TAN_H) && Math.abs(up) <= fwd * TAN_V + r * Math.hypot(1, TAN_V);
    },
  };
  const seen = (c: TCar) => view.visible(c.x, c.y + 0.8, c.z, c.halfL);

  // ---- metrics ----
  const m = {
    popIn: 0, popOut: 0, teleportSeen: 0, teleportAny: 0, overlaps: 0, ghostOverlaps: 0, longStops: 0, playerStops: 0, maxStop: 0,
    frames: 0, active: 0,
  };
  const spd: Record<SpeedClass, { sum: number; n: number }> = { alley: { sum: 0, n: 0 }, street: { sum: 0, n: 0 }, avenue: { sum: 0, n: 0 } };
  const prev = cars.map(() => ({ active: false, gen: 0, x: 0, z: 0, seen: false, speed: 0 }));
  const touching = new Set<string>();
  const stopT = cars.map(() => 0);
  const physics = cars.map(() => ({ upright: true }));
  const wasDrive = cars.map(() => true);
  const out: CityEvent[] = [];
  const horns: { x: number; z: number }[] = [];
  let honks = 0;
  let events = 0;
  let minutes = 0;
  let resetFrame = false;
  const parked = { x: 0, z: 0, heading: 0, halfL: 2.25, halfW: 0.93 };
  let parkedLeft = 0;
  let parkedN = 0;
  let parkedKind: (typeof PARKED_KINDS)[number] = 'across';
  const inPlayer = cars.map(() => 0); // s a driving car has been overlapping the player
  const plHits: Record<string, { touches: number; over1s: number; max: number }> = { across: { touches: 0, over1s: 0, max: 0 }, curb: { touches: 0, over1s: 0, max: 0 }, onNose: { touches: 0, over1s: 0, max: 0 }, driving: { touches: 0, over1s: 0, max: 0 } };
  // Heading smoothness, per driving frame (knocked → driving counted apart: the rejoin).
  const yaw = { maxJump: 0, maxRate: 0, maxCurv: 0, over4: 0, overRate: 0, frames: 0, rejoinMax: 0, rejoinOver: 0, rejoins: 0 };
  const jumps: number[] = [];
  const prevH = cars.map(() => ({ h: 0, mode: 'drive' as string, gen: -1 }));
  let brainMs = 0;
  let yieldStopT = 0;
  let yieldInBand = 0;
  let yieldCreep = 0;
  const wasYielding = cars.map(() => 0);
  const dbg = new Map<string, number>();
  let dbgN = 0;

  for (let shift = 0; shift < SHIFTS; shift++) {
    closeStreets(graph, graph.map.traps, (shift + 1) * 7919);
    plStart();
    brain.setDensity(process.env.JAM ? 1.6 : 1, !!process.env.JAM, !!process.env.WEDDING);
    brain.reset(pl.x, pl.z);
    resetFrame = true;
    // YIELD=1: a crossing mid-street on every 4th usable street, busy 8 s of every 20 (staggered), with a person
    // walking across (lat) — exercises the pedestrian yield hook.
    const crossAll = process.env.YIELD ? graph.edges.filter((e) => L.usable(e.id) && e.id % 4 === 0).map((e) => ({ edge: e.id, s: e.length / 2, halfWidth: 1.3, lat: 0 })) : [];
    const crossings: typeof crossAll = [];
    brain.setYields(crossings);
    let stopLeft = 0;
    let nextStop = STOP_EVERY;
    let nextSpin = SPIN_EVERY;
    let nextKnock = KNOCK_EVERY;
    let nextParked = PARKED_EVERY / 2;
    parkedLeft = 0;
    for (let t = 0; t < SHIFT_SECONDS; t += DT) {
      if (t > nextStop) {
        nextStop += STOP_EVERY;
        stopLeft = STOP_FOR;
      }
      stopLeft -= DT;
      if (t > nextSpin) {
        nextSpin += SPIN_EVERY;
        plSpin();
      }
      plStep(DT, stopLeft > 0);
      crossings.length = 0;
      for (const y of crossAll) {
        const k = (t + y.edge * 3.7) % 20;
        if (k >= 8) continue;
        const w = graph.edges[y.edge].width;
        y.lat = w / 2 - (w * k) / 8; // walks from the left curb to the right one
        crossings.push(y);
      }
      if (process.env.PARKED !== '0' && t > nextParked && parkedLeft <= 0) {
        // Pick a driving car on a lane near the player and park in front of it.
        const c = cars.find((o) => o.active && o.mode === 'drive' && !o.path && o.special === 'none' && Math.hypot(o.x - pl.x, o.z - pl.z) < 100
          && L.sEnd(graph.edges[o.edge], o.dir) - o.s > 20);
        if (c) {
          nextParked = t + PARKED_EVERY;
          parkedLeft = PARKED_FOR;
          parkedKind = PARKED_KINDS[parkedN++ % PARKED_KINDS.length];
          const e = graph.edges[c.edge];
          const ahead = parkedKind === 'onNose' ? c.halfL + 1.5 : 12;
          const lat = parkedKind === 'curb' ? L.laneOff(e) + 1.6 : L.laneOff(e);
          const q = L.lanePoint(e, c.dir, c.s + ahead, lat);
          parked.x = q.x;
          parked.z = q.z;
          parked.heading = Math.atan2(q.dx, q.dz) + (parkedKind === 'across' ? Math.PI / 2 : 0);
        } else nextParked = t + 1;
      }
      parkedLeft -= DT;
      if (parkedLeft > 0) Object.assign(pl, { x: parked.x, z: parked.z, heading: parked.heading, speed: 0 });
      cam = { x: pl.x - Math.sin(pl.heading) * CAM_BACK, y: CAM_UP, z: pl.z - Math.cos(pl.heading) * CAM_BACK, fx: Math.sin(pl.heading), fz: Math.cos(pl.heading) };
      const sample: CarSample = {
        x: pl.x, z: pl.z, vx: Math.sin(pl.heading) * pl.speed, vz: Math.cos(pl.heading) * pl.speed, heading: pl.heading,
        speed: pl.speed, impact: 0, drifting: false, beta: 0, driftTime: 0,
      };
      let scripted = -1;
      // A hard hit: the sample sits beside the nearest driving car for one frame.
      if (t > nextKnock && parkedLeft <= 0) {
        let best: TCar | null = null;
        for (const c of cars) if (c.active && c.mode === 'drive' && (!best || (c.x - pl.x) ** 2 + (c.z - pl.z) ** 2 < (best.x - pl.x) ** 2 + (best.z - pl.z) ** 2)) best = c;
        if (best && Math.hypot(best.x - pl.x, best.z - pl.z) < 80) {
          nextKnock += KNOCK_EVERY;
          sample.x = best.x + Math.cos(best.heading) * 2.4;
          sample.z = best.z - Math.sin(best.heading) * 2.4;
          sample.vx = -Math.cos(best.heading) * 8;
          sample.vz = Math.sin(best.heading) * 8;
          sample.impact = 7;
          physics[best.id].upright = rand() > 0.2;
          scripted = best.id;
        }
      }
      // Stand-in physics for knocked cars: slide, spin and settle (upright unless a scripted hit rolled it).
      for (const c of cars) {
        if (!c.active || c.mode === 'drive') continue;
        const k = Math.exp(-2 * DT);
        c.kvx *= k;
        c.kvz *= k;
        c.kspin *= k;
        brain.knockedPose(c, c.x + c.kvx * DT, c.y, c.z + c.kvz * DT, c.heading + c.kspin * DT, Math.hypot(c.kvx, c.kvz), physics[c.id].upright);
      }
      out.length = 0;
      horns.length = 0;
      const t0 = performance.now();
      brain.update(DT, sample, view, 9 + (10 * t) / SHIFT_SECONDS, true, out, horns);
      brainMs += performance.now() - t0;
      for (const c of cars) {
        if (c.mode === 'knocked' && wasDrive[c.id] && c.id !== scripted) physics[c.id].upright = true;
        wasDrive[c.id] = c.mode === 'drive';
      }
      honks += horns.filter((h) => Math.hypot(h.x - pl.x, h.z - pl.z) < 50).length;
      events += out.length;

      // ---- measure ----
      m.frames++;
      for (const c of cars) {
        const p = prev[c.id];
        const vis = c.active && seen(c);
        if (!resetFrame) {
          if (c.active && (!p.active || p.gen !== c.gen) && vis) m.popIn++;
          if (p.active && (!c.active || p.gen !== c.gen) && p.seen) m.popOut++;
          if (c.active && p.active && p.gen === c.gen) {
            const jump = Math.hypot(c.x - p.x, c.z - p.z);
            if (jump > Math.max(c.speed, p.speed, Math.hypot(c.kvx, c.kvz)) * DT + 0.6) {
              m.teleportAny++;
              if (vis || p.seen) m.teleportSeen++;
            }
          }
        }
        const h = prevH[c.id];
        if (!resetFrame && c.active && h.gen === c.gen && c.mode === 'drive') {
          const jump = Math.abs(Math.atan2(Math.sin(c.heading - h.h), Math.cos(c.heading - h.h))) * (180 / Math.PI);
          if (h.mode === 'drive') {
            const rate = (jump * Math.PI) / 180 / DT;
            yaw.frames++;
            jumps.push(jump);
            yaw.maxJump = Math.max(yaw.maxJump, jump);
            yaw.maxRate = Math.max(yaw.maxRate, jump / DT);
            if (c.speed > 1) yaw.maxCurv = Math.max(yaw.maxCurv, rate / c.speed);
            if (jump > FRAME_JUMP_MAX) yaw.over4++;
            if (rate > (Math.max(c.speed, p.speed, Math.hypot(c.x - p.x, c.z - p.z) / DT) + YAW_SLACK) / R_MIN[c.kind]) yaw.overRate++;
            if (process.env.DEBUG && (jump > FRAME_JUMP_MAX || rate > (Math.max(c.speed, p.speed, Math.hypot(c.x - p.x, c.z - p.z) / DT) + YAW_SLACK) / R_MIN[c.kind])) {
              const k = `${jump > FRAME_JUMP_MAX ? 'J' : 'R'} ${c.kind} ${c.path ? (c.path.key[0] === 'u' ? 'uturn' : c.path.key === 'rejoin' ? 'rejoin' : c.pathNode >= 0 && L.roundabout[c.pathNode] ? 'ring' : 'junction') : 'lane'} ot${c.ot} ${c.special} back${c.backT > 0 ? 1 : 0}`;
              dbg.set(k, (dbg.get(k) ?? 0) + 1);
              if (jump <= FRAME_JUMP_MAX && dbgN++ < 8) console.log('RATE', k, jump.toFixed(2), 'moved', Math.hypot(c.x - p.x, c.z - p.z).toFixed(3), 'v', c.speed.toFixed(2), 'rel', c.rel.toFixed(3), 'lat', c.lat.toFixed(2), '>', c.latGoal.toFixed(2), 'special', c.special, c.phase, 'backT', c.backT.toFixed(2), 'blockedT', c.blockedT.toFixed(1));
              if (jump > FRAME_JUMP_MAX && dbgN++ < 8) console.log(k, jump.toFixed(1), 'v', c.speed.toFixed(2), p.speed.toFixed(2), 'rel', c.rel.toFixed(2), 'lat', c.lat.toFixed(2), 'pathD', c.pathD.toFixed(2), c.path?.key);
            }
          } else {
            yaw.rejoins++;
            yaw.rejoinMax = Math.max(yaw.rejoinMax, jump);
            if (jump > FRAME_JUMP_MAX) yaw.rejoinOver++;
          }
        }
        Object.assign(h, { h: c.heading, mode: c.mode, gen: c.active ? c.gen : -1 });
        Object.assign(p, { active: c.active, gen: c.gen, x: c.x, z: c.z, seen: vis, speed: c.speed });
        if (!c.active) continue;
        m.active++;
        if (c.yielding && c.speed < 0.1) yieldStopT += DT;
        wasYielding[c.id] = c.yielding ? wasYielding[c.id] + DT : 0;
        const live = crossings.find((y) => y.edge === c.edge);
        if (live && c.mode === 'drive' && !c.path) {
          const mid = graph.edges[c.edge].length / 2;
          const left = c.dir > 0 ? -c.lat : c.lat;
          // Driving on through a busy crossing while the person is in or next to its lane.
          if (Math.abs(c.s - mid) < live.halfWidth + c.halfL && c.speed > 0.5 && Math.abs(live.lat - left) < c.halfW + 1.5) {
            yieldInBand++;
            if (wasYielding[c.id] > 1) yieldCreep++; // had already stopped/slowed for it: creeping in
            if (process.env.DEBUG && yieldInBand % 200 === 1) console.log('INBAND', c.kind, (c.s - mid).toFixed(2), 'yielding', c.yielding, 'blk', c.blocker, c.blocker >= 0 ? `${cars[c.blocker].edge === c.edge} s${(cars[c.blocker].s - mid).toFixed(1)} v${cars[c.blocker].speed.toFixed(1)}` : '', 'ot', c.ot, c.special, 'dEnd', (L.sEnd(graph.edges[c.edge], c.dir) - c.s).toFixed(1));
          }
        }
        if (c.mode === 'drive' && !c.path) {
          const s = spd[graph.edges[c.edge].speed];
          s.sum += c.speed;
          s.n++;
        }
        const byChoice = c.special !== 'none' || c.mode !== 'drive' || c.blocker === -2 || c.recoverT > 0;
        // Queues that end at the scripted player or a wreck it made are the player's doing, counted apart.
        let root = c.blocker;
        for (let n = 0; n < cars.length && root >= 0 && cars[root].mode === 'drive' && cars[root] !== c; n++) root = cars[root].blocker;
        const player = root === -2 || (root >= 0 && cars[root].mode !== 'drive');
        stopT[c.id] = c.speed < 0.1 && !byChoice && !player ? stopT[c.id] + DT : 0;
        m.maxStop = Math.max(m.maxStop, stopT[c.id]);
        if (Math.abs(stopT[c.id] - 20) < DT / 2) {
          m.longStops++;
          if (process.env.DEBUG) {
            const b = c.blocker >= 0 ? cars[c.blocker] : null;
            if (c.ot === 4) for (const o of cars) if (o !== c && o.active && !o.path && o.edge === c.edge && Math.abs(o.s - c.s) < 12) console.log('   near', o.kind, 'dir', o.dir === c.dir, 'ds', (o.s - c.s).toFixed(1), 'lat', o.lat.toFixed(2), 'v', o.speed.toFixed(1), 'blk', o.blocker, 'com', o.committed, 'line', o.lineT.toFixed(1), 'ot', o.ot, 'yield', o.yielding);
            for (let k = c.blocker, n = 0; k >= 0 && n < 8; k = cars[k].blocker, n++) {
              const b = cars[k];
              console.log('   chain', k, b.kind, b.path?.key ?? `e${b.edge}d${b.dir} dEnd ${(L.sEnd(graph.edges[b.edge], b.dir) - b.s).toFixed(1)}`, 'pathD', b.pathD.toFixed(1), 'v', b.speed.toFixed(2), 'blk', b.blocker, 'com', b.committed, 'node', b.pathNode, 'ot', b.ot, 'wait', b.waitT.toFixed(1), 'ghost', b.ignoreAi.toFixed(1), 'lat', b.lat.toFixed(2), 'rel', b.rel.toFixed(2));
            }
            console.log('LONGSTOP', c.kind, c.path?.key ?? `e${c.edge} dEnd ${(L.sEnd(graph.edges[c.edge], c.dir) - c.s).toFixed(1)}`, 'ot', c.ot, 'com', c.committed, 'blk', c.blocker, b ? `${b.kind} ${b.path?.key ?? `e${b.edge}`} ot${b.ot} v${b.speed.toFixed(1)} mode ${b.mode} ${b.special}` : '');
          }
        }
        if (player && c.speed < 0.1) m.playerStops += DT;
      }
      for (let i = 0; i < cars.length; i++) {
        for (let j = i + 1; j < cars.length; j++) {
          const [a, b] = [cars[i], cars[j]];
          const key = `${i}:${j}`;
          if (!a.active || !b.active || a.mode !== 'drive' || b.mode !== 'drive' || !overlap(a, b)) {
            touching.delete(key);
            continue;
          }
          if (touching.has(key)) continue;
          touching.add(key);
          if (process.env.DEBUG) {
            const d = (c: TCar) => `${c.kind}/${c.persona} ${c.path ? c.path.key : `e${c.edge}d${c.dir} s${c.s.toFixed(1)}`} lat${c.lat.toFixed(2)}>${c.latGoal.toFixed(2)} rel${c.rel.toFixed(2)} v${c.speed.toFixed(1)} ot${c.ot} ${c.special}${c.phase} blk${c.blocker} rec${c.recoverT > 0 ? 1 : 0} com${c.committed ? 1 : 0}`;
            console.log('OVERLAP', d(a), '|', d(b));
          }
          if (a.ignoreAi > 0 || b.ignoreAi > 0) m.ghostOverlaps++;
          else m.overlaps++;
        }
      }
      // ---- AI cars inside the player's box ----
      const pbox = { x: pl.x, z: pl.z, heading: pl.heading, halfL: 2.25, halfW: 0.93 };
      const bucket = plHits[parkedLeft > 0 ? parkedKind : 'driving'];
      for (const c of cars) {
        const ins = !resetFrame && c.active && c.mode === 'drive' && overlap(pbox, c);
        if (ins && inPlayer[c.id] === 0) bucket.touches++;
        inPlayer[c.id] = ins ? inPlayer[c.id] + DT : 0;
        if (Math.abs(inPlayer[c.id] - (process.env.AT ? Number(process.env.AT) : 1)) < DT / 2) {
          bucket.over1s++;
          if (process.env.DEBUG) for (const o of cars) if (o !== c && o.active && Math.hypot(o.x - c.x, o.z - c.z) < 10) console.log('   nb', o.kind, o.path?.key ?? `e${o.edge}d${o.dir} s${o.s.toFixed(1)}`, 'd', Math.hypot(o.x - c.x, o.z - c.z).toFixed(1), 'v', o.speed.toFixed(1), 'backT', o.backT.toFixed(1), 'intoP', o.intoP, 'blk', o.blocker, 'mode', o.mode);
          if (process.env.DEBUG) console.log('INPLAYER', parkedLeft > 0 ? parkedKind : 'driving', c.kind, c.path?.key ?? `e${c.edge} s${c.s.toFixed(1)}`, 'v', c.speed.toFixed(1), 'backT', c.backT.toFixed(2), 'blk', c.blocker, 'mode', c.mode, 'ot', c.ot, 'pl', pl.x.toFixed(1), pl.z.toFixed(1), 'car', c.x.toFixed(1), c.z.toFixed(1), 'plspeed', pl.speed.toFixed(1), 'sStart', c.path ? '-' : L.sStart(graph.edges[c.edge], c.dir).toFixed(1), 'phead', (pl.heading - c.heading).toFixed(2), 'pathD', c.pathD.toFixed(1));
        }
        bucket.max = Math.max(bucket.max, inPlayer[c.id]);
      }
      resetFrame = false;
    }
    minutes += SHIFT_SECONDS / 60;
  }

  const st = brain.stats;
  const seenSpecial = st.specials.filter((s) => s.visible);
  const perMin = (n: number) => (n / minutes).toFixed(2);
  console.log(`map ${file}: ${SHIFTS} shifts × ${SHIFT_SECONDS}s, avg active cars ${(m.active / m.frames).toFixed(1)} / ${POOL}`);
  console.log(`spawns ${st.spawns}, despawns ${st.despawns}, reset fills ${st.resetFills} (scene cuts)`);
  console.log(`IN VIEW -> pop-ins ${m.popIn}, pop-outs ${m.popOut}, teleports ${m.teleportSeen} (any teleport: ${m.teleportAny})`);
  console.log(`AI-AI overlaps ${m.overlaps} (+${m.ghostOverlaps} while a deadlock breaker ghosted)`);
  console.log(`deadlocks broken ${st.deadlocks} (squeezed through unseen ${st.ghosts}, backed up ${st.reversals}), wait avg ${(st.deadlockWait / Math.max(1, st.deadlocks)).toFixed(1)}s max ${st.deadlockMax.toFixed(1)}s; AI-caused stops > 20s: ${m.longStops}, longest ${m.maxStop.toFixed(1)}s; car-seconds queued behind the player/wrecks ${m.playerStops.toFixed(0)}`);
  for (const type of ['uturn', 'park', 'curb'] as const) {
    const all = st.specials.filter((s) => s.type === type);
    const vis = seenSpecial.filter((s) => s.type === type);
    console.log(`${type.padEnd(6)} total ${all.length} (${perMin(all.length)}/min), seen ${vis.length} (${perMin(vis.length)}/min)`);
  }
  const gaps = seenSpecial.filter((s) => s.type !== 'curb').map((s, i, a) => (i ? s.t - a[i - 1].t : Infinity)).filter((g) => g < Infinity);
  console.log(`seen U-turn/park events: ${perMin(gaps.length + (gaps.length ? 1 : 0))}/min, min gap ${gaps.length ? Math.min(...gaps).toFixed(0) : '-'}s`);
  console.log(`knocks ${st.knocks} (+${st.preKnocks} early): recovered ${st.recovered}, wrecks ${st.wrecks} (${st.wrecksUnhit} never hit); honks within 50 m ${perMin(honks)}/min; city events ${events}`);
  jumps.sort((a, b) => a - b);
  const pct = (q: number) => (jumps.length ? jumps[Math.min(jumps.length - 1, Math.floor(q * jumps.length))] : 0).toFixed(2);
  const pass = yaw.over4 === 0 && yaw.overRate === 0 && yaw.rejoinOver === 0;
  console.log(`HEADING ${pass ? 'PASS' : 'FAIL'}: max jump/frame ${yaw.maxJump.toFixed(1)}° (p99 ${pct(0.99)}°, p99.9 ${pct(0.999)}°), frames > ${FRAME_JUMP_MAX}° ${yaw.over4} / ${yaw.frames}`);
  console.log(`  max yaw rate ${yaw.maxRate.toFixed(0)}°/s, max yaw/speed ${yaw.maxCurv.toFixed(3)} 1/m (R ${(1 / Math.max(yaw.maxCurv, 1e-6)).toFixed(1)} m), frames over (v + ${YAW_SLACK})/R_min (car ${R_MIN.car} m, moto ${R_MIN.moto} m) ${yaw.overRate}; rejoins ${yaw.rejoins}: max snap ${yaw.rejoinMax.toFixed(1)}°, > ${FRAME_JUMP_MAX}° ${yaw.rejoinOver}`);
  if (process.env.DEBUG) console.log([...dbg].sort((a, b) => b[1] - a[1]).slice(0, 20));
  if (process.env.YIELD) console.log(`yield: car-seconds standing for crossings ${yieldStopT.toFixed(0)}, car-frames driving through a busy crossing next to the person ${yieldInBand} (after yielding > 1 s, i.e. creeping: ${yieldCreep}; the rest could not stop when it switched on)`);
  console.log(`brain.update ${((brainMs / m.frames) * 1000).toFixed(0)} µs/frame avg`);
  // 'driving': the scripted player has no physics and rams cars itself (in game the bodies push apart); not gated.
  const plPass = Object.entries(plHits).every(([k, v]) => k === 'driving' || v.max < STUCK_IN_PLAYER);
  console.log(`PLAYER BOX ${plPass ? 'PASS' : 'FAIL'}: ` + Object.entries(plHits).map(([k, v]) => `${k} touches ${v.touches}, stuck > 1 s ${v.over1s}, longest ${v.max.toFixed(1)}s`).join('; '));
  console.log(`spillback: stuck in a box squeezed on unseen ${st.boxStuck}, took another exit ${st.reroutes}`);
  console.log(`moto couriers filtered past blockers ${st.splits} times (${perMin(st.splits)}/min), seen ${st.splitsSeen}`);
  console.log('avg speed m/s:', Object.entries(spd).map(([k, v]) => `${k} ${v.n ? (v.sum / v.n).toFixed(1) : '-'}`).join(', '));
  ramCheck(graph);
}

// The battering ram throws the car the player ran into, every time, and never one that only stands next to a wall the
// player scrapes; such a scrape is no traffic hit either. Each case on fresh traffic: the frame before the hit, then the hit.
function ramCheck(graph: WorldGraph) {
  const rand = seededRandom(5);
  const brain = createTrafficBrain(graph, {
    cars: 12, dolmus: 0, base: 12, carDims: { halfL: 2.2, halfW: 0.92 }, dolmusDims: { halfL: 2.7, halfW: 1 }, motos: 0,
    motoDims: { halfL: 1.05, halfW: 0.4 }, isTaxi: () => false, rand,
  });
  const view: TrafficView = { visible: () => true };
  const { x: homeX, z: homeZ } = graph.spawn;
  // Heading of the player, where (along, across the car's own axes) and the push of the hit, all as seen from the car.
  const touch = 0.05;
  const cases: { name: string; hit: boolean; turn: number; along: number; across: number; push: [number, number] }[] = [
    { name: 'rear', hit: true, turn: 0, along: -4.45 - touch, across: 0, push: [-1, 0] },
    { name: 'head-on', hit: true, turn: Math.PI, along: 4.45 + touch, across: 0, push: [1, 0] },
    { name: 'side', hit: true, turn: Math.PI / 2, along: 0, across: -3.17 - touch, push: [0, -1] },
    { name: 'corner', hit: true, turn: 0, along: -4.45 - touch, across: 1.4, push: [-1, 0.2] },
    { name: 'wall, car beside', hit: false, turn: 0, along: 0.5, across: -2.2, push: [0, 1] },
    { name: 'wall, car right ahead', hit: false, turn: 0, along: -4.8, across: 0, push: [0, 1] },
    { name: 'wall, oncoming car', hit: false, turn: Math.PI, along: 3, across: -2.2, push: [0, 1] },
  ];
  const wrong: string[] = [];
  let n = 0;
  for (const c of cases) for (const impact of [3.5, 8, 20]) for (let k = 0; k < 5; k++) {
    brain.reset(homeX, homeZ);
    const events: CityEvent[] = [];
    const still = { x: homeX, z: homeZ, vx: 0, vz: 0, heading: 0, speed: 0, impact: 0, drifting: false, beta: 0, driftTime: 0, ram: true };
    for (let i = 0; i < 15; i++) brain.update(DT, still, view, 12, true, events, []);
    const t = brain.cars.filter((o) => o.active && o.mode === 'drive' && o.speed > 2)[k];
    if (!t) continue;
    const fx = Math.sin(t.heading), fz = Math.cos(t.heading);
    const world = (along: number, across: number) => ({ x: fx * along + fz * across, z: fz * along - fx * across });
    const at = world(c.along, c.across), push = world(...c.push);
    const before = { ...still, x: t.x + at.x, z: t.z + at.z, heading: t.heading + c.turn, speed: 20, vx: Math.sin(t.heading + c.turn) * 20, vz: Math.cos(t.heading + c.turn) * 20 };
    events.length = 0;
    brain.update(0, before, view, 12, true, events, []);
    brain.update(0, { ...before, impact, vx: before.vx + push.x * impact, vz: before.vz + push.z * impact }, view, 12, true, events, []);
    const flung = brain.cars.filter((o) => o.flung);
    n++;
    if (c.hit ? flung.length !== 1 || flung[0] !== t : flung.length || events.some((e) => e.type === 'trafficHit')) wrong.push(`${c.name} at ${impact} m/s`);
    for (const o of brain.cars) o.flung = false; // traffic.ts does this once the body has its speed
  }
  console.log(`RAM ${wrong.length || !n ? 'FAIL' : 'PASS'}: ${n} hits and wall scrapes${wrong.length ? `, wrong: ${[...new Set(wrong)].join('; ')}` : ''}`);
}
