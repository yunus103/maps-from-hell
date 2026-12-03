// Headless traffic check: runs trafficBrain on real trap layouts with a scripted player and chase camera for a few
// shifts and reports anything popping in or out of view, teleports, AI-AI overlaps, deadlocks, special events the
// player saw and average speeds. MAP=city.json switches the map (default: the game's MAP_FILE).
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/trafficSim.ts')).run();await s.close()})"
import { readFileSync } from 'node:fs';
import { MAP_FILE, createRoadGraph, type WorldGraph } from '../src/world/roadGraph';
import type { CarSample, CityEvent, SpeedClass } from '../src/game/types';
import { seededRandom } from '../src/game/shift';
import { createTrafficBrain, type TCar, type TrafficView } from '../src/world/trafficBrain';
import { createLanes } from '../src/world/trafficPaths';

const SHIFTS = Number(process.env.SHIFTS ?? 4);
const SHIFT_SECONDS = 480;
const DT = 1 / 30;
const POOL = 23; // desktop: ceil(14 × 1.6)
const DOLMUS = 2;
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

function applyLayout(graph: WorldGraph, seed: number) {
  const rand = seededRandom(seed);
  const edges = graph.map.traps.map((c) => graph.edges[c.edge]);
  for (const e of edges) e.fake = false;
  const order = edges.map((_, i) => i).sort(() => rand() - 0.5);
  const fake = new Set<number>();
  const connected = () => {
    if (graph.nodes.some((n) => n.edges.filter((id) => !fake.has(id)).length < 2)) return false;
    const seen = new Set([0]);
    const stack = [0];
    while (stack.length) {
      const n = stack.pop()!;
      for (const id of graph.nodes[n].edges) {
        const o = graph.other(id, n);
        if (!fake.has(id) && !seen.has(o)) seen.add(o), stack.push(o);
      }
    }
    return seen.size === graph.nodes.length;
  };
  for (const i of order) {
    if (fake.size >= graph.map.trapCount) break;
    fake.add(edges[i].id);
    if (!connected()) fake.delete(edges[i].id);
  }
  for (const id of fake) graph.edges[id].fake = true;
  graph.refresh();
}

// Rectangles (centre, heading, half sizes) overlap? Separating axis test on the four box axes.
function overlap(a: TCar, b: TCar) {
  const axes = [a.heading, a.heading + Math.PI / 2, b.heading, b.heading + Math.PI / 2];
  const ext = (c: TCar, ax: number, ay: number) => {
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
  const rand = seededRandom(11);
  const brain = createTrafficBrain(graph, {
    cars: POOL - DOLMUS,
    dolmus: DOLMUS,
    base: 14,
    carDims: { halfL: 2.2, halfW: 0.92 },
    dolmusDims: { halfL: 2.7, halfW: 1.0 },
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

  for (let shift = 0; shift < SHIFTS; shift++) {
    applyLayout(graph, (shift + 1) * 7919);
    plStart();
    brain.setDensity(1);
    brain.reset(pl.x, pl.z);
    resetFrame = true;
    let stopLeft = 0;
    let nextStop = STOP_EVERY;
    let nextSpin = SPIN_EVERY;
    let nextKnock = KNOCK_EVERY;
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
      cam = { x: pl.x - Math.sin(pl.heading) * CAM_BACK, y: CAM_UP, z: pl.z - Math.cos(pl.heading) * CAM_BACK, fx: Math.sin(pl.heading), fz: Math.cos(pl.heading) };
      const sample: CarSample = {
        x: pl.x, z: pl.z, vx: Math.sin(pl.heading) * pl.speed, vz: Math.cos(pl.heading) * pl.speed, heading: pl.heading,
        speed: pl.speed, impact: 0, drifting: false, beta: 0, driftTime: 0,
      };
      let scripted = -1;
      // A hard hit: the sample sits beside the nearest driving car for one frame.
      if (t > nextKnock) {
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
      brain.update(DT, sample, view, t / SHIFT_SECONDS, true, out, horns);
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
        Object.assign(p, { active: c.active, gen: c.gen, x: c.x, z: c.z, seen: vis, speed: c.speed });
        if (!c.active) continue;
        m.active++;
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
        if (Math.abs(stopT[c.id] - 20) < DT / 2) m.longStops++;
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
          if (a.ignoreAi > 0 || b.ignoreAi > 0) m.ghostOverlaps++;
          else m.overlaps++;
        }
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
  console.log('avg speed m/s:', Object.entries(spd).map(([k, v]) => `${k} ${v.n ? (v.sum / v.n).toFixed(1) : '-'}`).join(', '));
}
