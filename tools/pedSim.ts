// Headless pedestrian check: runs pedBrain next to the real trafficBrain on real trap layouts with a scripted player
// (legal lanes, delivery stops, turn-rounds, now and then a run along the sidewalk) and a chase camera, and reports:
// spawns/despawns in view (must be 0), teleports in view, stuck peds, peds inside buildings or on the road where
// they have no business, anyone on the carriageway off a zebra crossing, crossings (zebras only), gap-acceptance
// conflicts with AI cars, near misses, close-pass and hit barks, and CPU cost.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/pedSim.ts')).run();await s.close()})"
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { MAP_FILE, createRoadGraph, type WorldGraph } from '../src/world/roadGraph';
import type { CarSample, CityEvent } from '../src/game/types';
import { seededRandom } from '../src/game/shift';
import { createTrafficBrain, type TrafficView } from '../src/world/trafficBrain';
import { createLanes } from '../src/world/trafficPaths';
import { createPedBrain, type CrossingClaim, type CrowdZone, type PedCar, type PedView, type ShopDoor } from '../src/world/pedBrain';
import { MAP_DIR } from '../src/world/mapSelect';
import type { Anchor } from '../src/world/tiles/anchorTypes';
import { dressingFromLayout } from '../src/world/pedCast';
import { createNpcBarkPicker, estimateSeconds } from '../src/game/npcBarks';
import type { DriverYell } from '../src/game/types';

const SHIFTS = Number(process.env.SHIFTS ?? 3);
const SHIFT_SECONDS = Number(process.env.SECONDS ?? 480);
const DT = 1 / 30;
const POOL = 23;
const DOLMUS = 2;
const PEDS = Number(process.env.PEDS ?? 39); // pedestrians.ts base: desktop QUALITY.peds × BUBBLE_MUL (1.4); mobile low 11
const CAM_BACK = 7;
const CAM_UP = 3;
const CAM_PITCH = 0.17;
const TAN_V = Math.tan((60 / 2) * (Math.PI / 180));
const TAN_H = TAN_V * (16 / 9);
const VIEW_FAR = 260;
const PLAYER_SPEED = 12;
const STOP_EVERY = 45;
const STOP_FOR = 6;
const SPIN_EVERY = 70;
const CURB_RUN_EVERY = 55; // s: the player mounts the right-hand sidewalk for a few seconds
const CURB_RUN_FOR = 5;
const HONK_EVERY = Number(process.env.HONK ?? 10); // s between horn blasts (the owner honks past crowds)
const PLAYER_GAP_CHECK = 4; // s: a crossing started with the player this close in time counts as stepping out on him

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

export async function run() {
  const file = process.env.MAP ? `map/${process.env.MAP}` : MAP_FILE;
  const graph = createRoadGraph(JSON.parse(readFileSync(`public/${file}`, 'utf8')));
  const rand = seededRandom(11);
  const traffic = createTrafficBrain(graph, {
    cars: POOL - DOLMUS, dolmus: DOLMUS, base: 14, carDims: { halfL: 2.2, halfW: 0.92 }, dolmusDims: { halfL: 2.7, halfW: 1.0 },
    isTaxi: (slot) => slot % 4 === 2, rand,
  });
  const layout = process.env.MAP ? null : JSON.parse(readFileSync(`public/${MAP_DIR}city_layout.json`, 'utf8'));
  const dressing = layout ? dressingFromLayout(layout) : undefined;
  // crowd zones and shop doors from the tile anchors (as pedestrians.ts gets them from tiles/anchors.ts)
  const crowds: CrowdZone[] = [];
  const shopDoors: ShopDoor[] = [];
  const tileDir = `public/${MAP_DIR}tiles/`;
  if (!process.env.MAP && existsSync(tileDir)) {
    for (const f of readdirSync(tileDir)) {
      if (!f.endsWith('.json') || f === 'manifest.json' || f === 'far.json') continue;
      for (const a of (JSON.parse(readFileSync(tileDir + f, 'utf8')).anchors ?? []) as Anchor[]) {
        if (a.type === 'crowd') {
          crowds.push({
            id: a.id, kind: a.kind, cx: a.p[0], cz: a.p[2], poly: a.poly, density: a.density, idle: a.idle.map(([x, y, z]) => ({ x, y, z })),
            seats: a.seats.map((st) => ({ x: st.p[0], y: st.p[1], z: st.p[2], yaw: st.heading })),
          });
        } else if (a.type === 'pickup') shopDoors.push({ x: a.door[0], y: a.door[1], z: a.door[2], yaw: a.heading + Math.PI });
      }
    }
  }
  if (process.env.NOZONES) crowds.length = shopDoors.length = 0;
  const brain = createPedBrain(graph, { pool: Math.ceil(PEDS * 1.2), base: PEDS, seated: Math.round(PEDS * 0.15), rand: seededRandom(5), dressing, crowds, shopDoors });
  const capacity = Math.ceil(PEDS * 1.2) + Math.round(PEDS * 0.15) + 10; // pedestrians.ts createPedCrowd(capacity)
  const L = createLanes(graph);
  const peds = brain.peds;
  const nav = brain.nav;

  // ---- scripted player (as tools/trafficSim.ts) ----
  const pl = { edge: 0, dir: 1 as 1 | -1, s: 0, path: null as ReturnType<typeof L.junctionPath> | null, pathD: 0, next: 0, nextDir: 1 as 1 | -1, x: 0, z: 0, heading: 0, speed: 0, curb: 0 };
  function plPick() {
    const e = graph.edges[pl.edge];
    const node = L.endNode(e, pl.dir);
    const exits = graph.nodes[node].edges.filter((id) => id !== pl.edge && L.usable(id) && L.legal(id, node));
    pl.next = exits.length ? exits[Math.floor(rand() * exits.length)] : pl.edge;
    pl.nextDir = pl.next === pl.edge ? (-pl.dir as 1 | -1) : graph.edges[pl.next].a === node ? 1 : -1;
  }
  function plPlace() {
    const e = graph.edges[pl.edge];
    const q = pl.path ? L.pathPoint(pl.path, pl.pathD) : L.lanePoint(e, pl.dir, pl.s, L.laneOff(e) + pl.curb);
    pl.x = q.x;
    pl.z = q.z;
    pl.heading = Math.atan2(q.dx, q.dz);
  }
  function plStart() {
    const sp = graph.spawn;
    const pos = graph.locate(sp.x, sp.z);
    pl.edge = pos.kind === 'edge' && L.usable(pos.edge) ? pos.edge : graph.edges.find((e) => L.usable(e.id))!.id;
    pl.dir = 1;
    pl.s = L.project(graph.edges[pl.edge], sp.x, sp.z).sA;
    pl.path = null;
    plPick();
    plPlace();
  }
  function plStep(dt: number, stopped: boolean, curbWanted: number) {
    const target = stopped ? 0 : curbWanted > 0 ? 7 : PLAYER_SPEED;
    pl.speed = pl.speed < target ? Math.min(target, pl.speed + 4 * dt) : Math.max(target, pl.speed - 9 * dt);
    if (pl.path) pl.curb = 0;
    else pl.curb += Math.sign(curbWanted - pl.curb) * Math.min(Math.abs(curbWanted - pl.curb), 2 * dt);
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
      if (pl.s >= L.sEnd(e, pl.dir) - (pl.curb > 0.5 ? 6 : 0)) {
        if (pl.curb > 0.1) return plPlace(); // waits to get off the curb first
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
  const frustum = (x: number, y: number, z: number, r: number) => {
    const [dx, dy, dz] = [x - cam.x, y - cam.y, z - cam.z];
    if (dx * dx + dy * dy + dz * dz > (VIEW_FAR + r) ** 2) return false;
    const fwd = dx * cam.fx + dz * cam.fz;
    const lat = dx * cam.fz - dz * cam.fx;
    const up = dy + fwd * Math.tan(CAM_PITCH);
    if (fwd < -r) return false;
    return Math.abs(lat) <= fwd * TAN_H + r * Math.hypot(1, TAN_H) && Math.abs(up) <= fwd * TAN_V + r * Math.hypot(1, TAN_V);
  };
  const tview: TrafficView = { visible: frustum };
  const pview: PedView = { visible: frustum, camX: 0, camZ: 0 };
  // The metric's own "in view": near the player, or in the frustum with a clear line through open ground.
  const inView = (x: number, y: number, z: number) =>
    Math.hypot(x - pl.x, z - pl.z) < 25 || (frustum(x, y + 0.9, z, 1) && nav.lineOfSight(cam.x, cam.z, x, z));
  // Stricter: frustum within 120 m, occlusion ignored (how much the occlusion test is relied on).
  const inFrustumNear = (x: number, y: number, z: number) => Math.hypot(x - cam.x, z - cam.z) < 120 && frustum(x, y + 0.9, z, 1);

  // ---- metrics ----
  const m = {
    popIn: 0, popOut: 0, popInNoOcc: 0, popOutNoOcc: 0, teleportSeen: 0, frames: 0, active: 0, bubble: 0, stacked: 0, seated: 0, waiter: 0, carsiMain: 0, carsiMainFrames: 0, inBuilding: 0, inRoad: 0, conflicts: 0,
    maxStuck: 0, slow: 0, inProp: 0, deepRoad: 0, cpu: 0, cpuMax: 0, claims: 0, claimFrames: 0,
  };
  const prev = peds.map(() => ({ active: false, gen: 0, x: 0, z: 0, seen: false, near: false }));
  const conflictPair = new Set<string>();
  const why = new Map<string, number>();
  const times: number[] = [];
  const out: CityEvent[] = [];
  const horns: { x: number; z: number }[] = [];
  const cars: PedCar[] = [];
  const claimList: CrossingClaim[] = [];
  const yields: { edge: number; s: number; halfWidth: number }[] = [];
  traffic.setYields(yields);
  const heldT = new Map<number, number>();
  let maxHeld = 0;
  const holds: number[] = [];
  const holdBy = new Map<number, Set<string>>();
  let events = { pedHit: 0, nearMiss: 0 };
  let resetFrame = false;
  let barks = 0;
  const topics = new Map<string, number>();
  // The real bark picker on top (game/npcBarks.ts): what would actually be said; a line holds the slot for its reading estimate.
  const picker = createNpcBarkPicker();
  const yells: DriverYell[] = [];
  const spoken = new Map<string, number>();
  let pickT = 0, busyUntil = 0;
  let zoneClosed = 0;
  let maxActive = 0, maxPool = 0, zoneSum = 0, esnafSum = 0, stepOuts = 0, stepOutsAhead = 0, nextHonk = 20;
  const wasCross = new Map<number, number>();
  // Into the carriageway in front of the player: any ped (crossing, dodging, scattering, squeezing) whose feet go
  // from the pavement into the road while the player's car is coming at that spot. Must be 0.
  const wasRoad = new Map<number, boolean>();
  const dartWhy = new Map<string, number>();
  let darts = 0;
  let onZebra = 0, offZebra = 0, roadOff = 0, offStripe = 0, retreats = 0;
  const wasBack = new Map<number, boolean>();
  const roadOffWhy = new Map<string, number>();
  const knockedAt = new Map<string, number>();
  const roadDepth = nav.roadDepth;

  for (let shift = 0; shift < SHIFTS; shift++) {
    applyLayout(graph, (shift + 1) * 7919);
    plStart();
    traffic.setDensity(1);
    traffic.reset(pl.x, pl.z);
    brain.reset(pl.x, pl.z, 0);
    resetFrame = true;
    let stopLeft = 0;
    let nextStop = STOP_EVERY;
    let nextSpin = SPIN_EVERY;
    let nextCurb = CURB_RUN_EVERY;
    let curbLeft = 0;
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
      if (t > nextCurb) {
        nextCurb += CURB_RUN_EVERY;
        curbLeft = CURB_RUN_FOR;
      }
      curbLeft -= DT;
      // right lane offset + this = on the right-hand sidewalk
      const e = graph.edges[pl.edge];
      plStep(DT, stopLeft > 0, curbLeft > 0 ? e.width / 2 - L.laneOff(e) + 1.4 : 0);
      cam = { x: pl.x - Math.sin(pl.heading) * CAM_BACK, y: CAM_UP, z: pl.z - Math.cos(pl.heading) * CAM_BACK, fx: Math.sin(pl.heading), fz: Math.cos(pl.heading) };
      pview.camX = cam.x;
      pview.camZ = cam.z;
      const sample: CarSample = {
        x: pl.x, z: pl.z, vx: Math.sin(pl.heading) * pl.speed, vz: Math.cos(pl.heading) * pl.speed, heading: pl.heading,
        speed: pl.speed, impact: 0, drifting: false, beta: 0, driftTime: 0,
      };
      out.length = 0;
      horns.length = 0;
      brain.claims(claimList);
      yields.length = 0;
      for (const c of claimList) yields.push({ edge: c.edgeId, s: c.s, halfWidth: c.halfWidth });
      yells.length = 0;
      traffic.update(DT, sample, tview, t / SHIFT_SECONDS, true, out, horns, yells);
      cars.length = 0;
      for (const c of traffic.cars) {
        if (!c.active) continue;
        const was = heldT.get(c.id) ?? 0;
        const h = c.yielding && c.speed < 0.5 ? was + DT : 0;
        if (h === 0 && was > 0) {
          holds.push(was);
          if (process.env.DEBUG && was > 8) console.log('HOLD', was.toFixed(1), JSON.stringify([...(holdBy.get(c.id) ?? [])]));
          holdBy.delete(c.id);
        }
        if (process.env.DEBUG && was < 5 && h >= 5) {
          const near = peds.filter((p) => p.active && p.legs[p.li]?.kind === 'cross' && p.crossState === 2 && Math.hypot(p.x - c.x, p.z - c.z) < 30);
          console.log('AT5', c.id, 'v', c.speed.toFixed(2), JSON.stringify(near.map((p) => [p.arch, +p.lt.toFixed(1), +(graph.edges[p.legs[p.li]!.edge].width + 1.8).toFixed(1), +p.speed.toFixed(2), p.hurry, +p.leadT.toFixed(2), +p.handT.toFixed(2), p.react, +Math.hypot(p.x - c.x, p.z - c.z).toFixed(1)])), 'claimsNear', claimList.filter((y) => Math.hypot(nav.at(y.edgeId, y.s, 0).x - c.x, nav.at(y.edgeId, y.s, 0).z - c.z) < 40).length);
        }
        if (h > 0 && process.env.DEBUG) {
          const set = holdBy.get(c.id) ?? new Set<string>();
          holdBy.set(c.id, set);
          for (const p of peds) {
            const l = p.legs[p.li];
            if (p.active && l?.kind === 'cross' && p.crossState === 2 && Math.hypot(p.x - c.x, p.z - c.z) < 25) set.add(`${p.arch}${p.handT > 0 ? 'H' : ''}`);
          }
        }
        heldT.set(c.id, h);
        maxHeld = Math.max(maxHeld, h);
        cars.push({ x: c.x, z: c.z, vx: Math.sin(c.heading) * c.speed, vz: Math.cos(c.heading) * c.speed, heading: c.heading, halfL: c.halfL, halfW: c.halfW });
      }
      out.length = 0;
          const t0 = performance.now();
      brain.update(DT, sample, cars, pview, t / SHIFT_SECONDS, true, out);
      const cpu = performance.now() - t0;
      m.cpu += cpu;
      if (cpu > 2) m.slow++;
      times.push(cpu);
      m.cpuMax = Math.max(m.cpuMax, cpu);
      for (const ev of out) if (ev.type === 'pedHit' || ev.type === 'nearMiss') events[ev.type]++;
      barks += brain.barks.length;
      for (const b of brain.barks) if (b.topic) topics.set(b.topic, (topics.get(b.topic) ?? 0) + 1);
      pickT += DT;
      const said = picker.pick(pickT, brain.barks, pl.x, pl.z, false, pickT < busyUntil, yells);
      if (said) {
        busyUntil = pickT + estimateSeconds(said.text.tr);
        const k = `${said.arch === 'driver' ? 'driver' : 'ped'}/${said.topic}`;
        spoken.set(k, (spoken.get(k) ?? 0) + 1);
      }
      brain.barks.length = 0;
      if (t > nextHonk) {
        nextHonk += HONK_EVERY;
        brain.honk(pl.x, pl.z, pl.heading);
      }
      // counts vs the renderer's capacity / the brain's pool; crossings started in front of the player
      let act = 0, poolN = 0;
      for (const p of peds) {
        if (!p.active) continue;
        act++;
        if (p.vendor < 0 && p.mode !== 'fixed') poolN++;
        if (p.mode === 'zone') zoneSum++;
        if (p.post >= 0) esnafSum++;
        const l = p.legs[p.li];
        const going = p.mode === 'nav' && l?.kind === 'cross' && p.crossState === 2 && p.leadT <= 0 ? 1 : 0;
        if (going && !wasCross.get(p.id)) {
          stepOuts++;
          const zb = nav.zebra((l as { edge: number }).edge);
          if (zb && Math.min(Math.abs((l as { s: number }).s - zb[0]), Math.abs((l as { s: number }).s - zb[1])) < 0.01 && Math.abs(p.crossDs) <= 1.6) onZebra++;
          else offZebra++;
          // the player's arrival time at this ped, if it is in the car's path
          const hx = Math.sin(pl.heading), hz = Math.cos(pl.heading);
          const ahead = (p.x - pl.x) * hx + (p.z - pl.z) * hz;
          const lat = Math.abs((p.x - pl.x) * hz - (p.z - pl.z) * hx);
          if (ahead > 0 && lat < 6 && pl.speed > 1 && ahead / pl.speed < PLAYER_GAP_CHECK) stepOutsAhead++;
        }
        wasCross.set(p.id, going);
        if (p.crossBack && !wasBack.get(p.id)) retreats++;
        wasBack.set(p.id, p.crossBack);
        // Strict: anyone (zone people, dwellers, reactions included) on drivable road who isn't out on a zebra
        // crossing or knocked down. Crossers must be on the stripes.
        if (p.mode !== 'fixed' && !resetFrame) {
          const ref3 = p.leader >= 0 ? peds[p.leader] : p;
          const rl3 = ref3.legs[ref3.li];
          const zebraNow = ref3.mode === 'nav' && rl3?.kind === 'cross' && ref3.crossState === 2 && ref3.leadT <= 0;
          if (p.react === 'tumble') knockedAt.set(`${p.id}:${p.gen}`, t);
          const down = t - (knockedAt.get(`${p.id}:${p.gen}`) ?? -99) < 9; // flung, lying, getting up, walking back
          const depth = nav.roadDepth(p.x, p.z);
          if (down) {
            // flung by the player's car: slapstick, not a choice
          } else if (zebraNow && rl3?.kind === 'cross') {
            const zb = nav.zebra(rl3.edge);
            const ps = nav.project(rl3.edge, p.x, p.z).s;
            if (!zb || Math.min(Math.abs(ps - zb[0]), Math.abs(ps - zb[1])) > 1.6 + 0.3) {
              offStripe++;
              if (process.env.DEBUG && offStripe % 40 === 1) console.log('STRIPE', p.kid, p.react, 'ps', ps.toFixed(1), 'zebra', JSON.stringify(zb), 'leg s', rl3.s.toFixed(1), 'crossDs', ref3.crossDs, 'lt', ref3.lt.toFixed(2), 'back', ref3.crossBack, 'ox', p.ox.toFixed(2), p.oz.toFixed(2));
            }
          } else if (depth > 0.1) {
            roadOff++;
            if (process.env.DEBUG && roadOff % 60 === 1) {
              const pos = graph.locate(p.x, p.z);
              console.log('ROAD', p.mode, p.react, rl3?.kind, ref3.goal, ref3.post, ref3.cart, ref3.chat, ref3.seat, 'depth', depth.toFixed(2), 'pos', JSON.stringify(pos), 'at', p.x.toFixed(1), p.z.toFixed(1), 'edge', p.edge, 'side', p.side, 's', p.s.toFixed(1), 'range', JSON.stringify(nav.sRange(p.edge).map((v) => +v.toFixed(1))), 'off', p.off.toFixed(2), 'w', graph.edges[p.edge].width, 'len', graph.edges[p.edge].length.toFixed(1), 'ox', p.ox.toFixed(2), p.oz.toFixed(2), rl3?.kind === 'line' ? JSON.stringify(rl3.pts.map((q) => q.map((v) => +v.toFixed(1)))) : '', pos.kind === 'node' ? JSON.stringify(graph.nodes[pos.node].edges.map((id) => [id, graph.edges[id].width, +nav.project(id, p.x, p.z).s.toFixed(1), +nav.project(id, p.x, p.z).lat.toFixed(1)])) + ' r ' + Math.hypot(p.x - graph.nodes[pos.node].x, p.z - graph.nodes[pos.node].z).toFixed(1) + ' R ' + graph.nodes[pos.node].radius : '');
            }
            const k = `${p.mode}/${p.react}/${rl3?.kind ?? '-'}${p.kid ? '/kid' : ''}`;
            roadOffWhy.set(k, (roadOffWhy.get(k) ?? 0) + 1);
          }
        }
        // Depth into the carriageway: on a sidewalk leg by the nav's own kerb line (junction discs overlap the
        // pavement corners), elsewhere by the road graph. Only the part beyond the ped's own route counts: a corner
        // path may graze a junction disc, and someone already out on a crossing is in the street legitimately
        // (crossings in the player's path are counted above); a squeeze onto the street edge moves the route itself.
        const ref2 = p.leader >= 0 ? peds[p.leader] : p;
        const rl = ref2.legs[ref2.li];
        const sideDepth = (x: number, z: number) => {
          const pr = nav.project(p.edge, x, z);
          return pr.s >= 0 && pr.s <= graph.edges[p.edge].length ? -(pr.lat * p.side - graph.edges[p.edge].width / 2) : roadDepth(x, z);
        };
        const onSideLeg = (rl?.kind === 'side' || ref2.mode === 'dwell') && nav.ok[p.edge];
        const depthNow = onSideLeg ? sideDepth(p.x, p.z) : roadDepth(p.x, p.z);
        const inStreet = ref2.mode === 'nav' && rl?.kind === 'cross' && ref2.crossState === 2 && ref2.leadT <= 0;
        const routeDepth = inStreet ? 99 : rl?.kind === 'line' || rl?.kind === 'cross' ? roadDepth(p.bx, p.bz) : -9; // curb slots near junctions sit on a disc's rim
        const inRoadNow = p.mode !== 'fixed' && depthNow > Math.max(0.3, routeDepth + 0.25);
        const knocked = p.react === 'tumble' || p.react === 'down' || p.react === 'getup'; // hit and flung: not a choice
        if (inRoadNow && !knocked && !wasRoad.get(p.id) && !resetFrame && pl.speed > 1) {
          const hx = Math.sin(pl.heading), hz = Math.cos(pl.heading);
          const ahead = (p.x - pl.x) * hx + (p.z - pl.z) * hz;
          const lat = Math.abs((p.x - pl.x) * hz - (p.z - pl.z) * hx);
          if (ahead > 0 && lat < 6 && ahead / pl.speed < PLAYER_GAP_CHECK) {
            darts++;
            const k = `${p.mode}/${p.react}/${l?.kind ?? '-'}${curbLeft > 0 ? '/curbRun' : ''}`;
            if (process.env.DEBUG) console.log('DART', k, 'depth', depthNow.toFixed(2), 'ahead', ahead.toFixed(1), 'lat', lat.toFixed(1), 'off', p.off.toFixed(2), 'ox', p.ox.toFixed(2), p.oz.toFixed(2), 'rt', p.rt.toFixed(2), 'from', p.fromX.toFixed(2), p.fromZ.toFixed(2), 'to', p.toX.toFixed(2), p.toZ.toFixed(2), 'toDepth', roadDepth(p.bx + p.toX, p.bz + p.toZ).toFixed(2), 'baseDepth', roadDepth(p.bx, p.bz).toFixed(2), 'kid', p.kid, p.leader);
            dartWhy.set(k, (dartWhy.get(k) ?? 0) + 1);
          }
        }
        wasRoad.set(p.id, inRoadNow);
      }
      maxActive = Math.max(maxActive, act);
      maxPool = Math.max(maxPool, poolN);
      brain.claims(claimList);
      m.claims += claimList.length;
      if (claimList.length) m.claimFrames++;

      // ---- measure ----
      m.frames++;
      if (Math.hypot(pl.x + 164, pl.z - 78) < 80) m.carsiMainFrames++;
      for (const p of peds) {
        const q = prev[p.id];
        const vis = p.active && inView(p.x, p.y, p.z);
        const near = p.active && inFrustumNear(p.x, p.y, p.z);
        if (!resetFrame) {
          if (p.active && (!q.active || q.gen !== p.gen)) {
            if (vis) m.popIn++;
            if (vis && process.env.DEBUG) console.log('POPIN', p.arch, p.kid, p.vendor, p.leader, Math.hypot(p.x - pl.x, p.z - pl.z).toFixed(1));
            if (near) m.popInNoOcc++;
          }
          if (q.active && (!p.active || q.gen !== p.gen)) {
            if (q.seen) m.popOut++;
            if (q.near) m.popOutNoOcc++;
          }
          if (p.active && q.active && q.gen === p.gen && (vis || q.seen) && Math.hypot(p.x - q.x, p.z - q.z) > 6 * DT + 0.5) {
            m.teleportSeen++;
            if (process.env.DEBUG) console.log('TELE', p.mode, p.react, p.legs[p.li]?.kind, p.kid, p.vendor, Math.hypot(p.x - q.x, p.z - q.z).toFixed(2), 'li', (q as { li?: number }).li, p.li, 'cs', p.crossState, 'lt', p.lt.toFixed(2), 'hurry', p.hurry, 'carD', Math.min(...cars.map((c) => Math.hypot(c.x - p.x, c.z - p.z))).toFixed(1), 'plD', Math.hypot(pl.x - p.x, pl.z - p.z).toFixed(1), 'prev', JSON.stringify(q), 'now', p.goal, p.edge, p.off.toFixed(2), p.legs.length);
          }
        }
        Object.assign(q, { active: p.active, gen: p.gen, x: p.x, z: p.z, seen: vis, near, li: p.li, kind: p.legs[p.li]?.kind, cs: p.crossState, goal: p.goal, edge: p.edge, off: p.off, mode: p.mode, react: p.react, ox: +p.ox.toFixed(2), oz: +p.oz.toFixed(2), hurry: p.hurry, clip: p.clip });
        if (!p.active) continue;
        m.active++;
        if (Math.hypot(p.x - pl.x, p.z - pl.z) < 120) m.bubble++;
        // stacking: someone else standing (nearly) where this ped stands; kids holding hands excluded
        if (p.mode === 'fixed' || (p.mode === 'dwell') || p.react !== 'none' || p.legs[p.li]?.kind === 'cross') {
          for (const o of peds) {
            if (o.id <= p.id || !o.active || o.leader === p.id || p.leader === o.id) continue;
            if (Math.abs(o.x - p.x) < 0.3 && Math.abs(o.z - p.z) < 0.3 && Math.hypot(o.x - p.x, o.z - p.z) < 0.3) {
              m.stacked++;
              if (process.env.DEBUG && m.stacked % 500 === 1) console.log('STACK', `${p.mode}/${p.react}/${p.legs[p.li]?.kind}/${p.goal}/cs${p.crossState}`, `${o.mode}/${o.react}/${o.legs[o.li]?.kind}/${o.goal}/cs${o.crossState}`, p.x.toFixed(1), p.z.toFixed(1));
            }
          }
        }
        if (p.mode === 'fixed') {
          if (p.plaza >= 0) m.seated++;
          else m.waiter++;
          continue;
        }
        if (p.mode === 'zone') {
          // off the sidewalk graph by design (squares, the pier): only check it is on open ground
          if (!nav.open(p.x, p.z)) { zoneClosed++; if (process.env.DEBUG) why.set(`zone ${crowds[p.zone].id} ${p.zspot >= 0 ? "spot" : p.zseat >= 0 ? "seat" : "pt"}`, (why.get(`zone ${crowds[p.zone].id} ${p.zspot >= 0 ? "spot" : p.zseat >= 0 ? "seat" : "pt"}`) ?? 0) + 1); }
          continue;
        }
        if (graph.edges[p.edge].district === 'carsi' && Math.hypot(p.x + 164, p.z - 78) < 40) m.carsiMain++;
        m.maxStuck = Math.max(m.maxStuck, p.stuckT);
        if (process.env.DEBUG && p.stuckT > 12 && p.stuckT - DT <= 12) console.log('STUCK', p.mode, p.react, p.legs[p.li]?.kind, p.kid, p.leader, 'cs', p.crossState, 'edge', p.edge, 'side', p.side, 's', p.s.toFixed(1), 'off', p.off.toFixed(2), 'goal', p.offGoal.toFixed(2), 'wall', nav.wallOff(p.edge, p.side, p.s).toFixed(2), 'leg', JSON.stringify(p.legs[p.li]).slice(0, 160), 'obst', JSON.stringify(nav.obstacles(p.edge, p.side).filter((q) => Math.abs(q.s - p.s) < 3).map((q) => [+q.s.toFixed(1), +q.off.toFixed(2), q.r])), 'peds', peds.filter((o) => o !== p && o.active && o.edge === p.edge && o.side === p.side && Math.abs(o.s - p.s) < 3).map((o) => `${o.mode}/${o.react}/${o.legs[o.li]?.kind}/${o.s.toFixed(1)}/${o.off.toFixed(2)}/${o.moving.toFixed(1)}`).join(' '));
        // legality: inside a building (off the street network) or standing in the road without a reason
        const flying = p.react === 'tumble' || p.react === 'down' || p.react === 'getup' || p.react === 'scatter' || p.react === 'angry' || p.react === 'stagger';
        const tag = `${p.mode}/${p.react}/${p.legs[p.li]?.kind ?? '-'}${p.kid ? '/kid' : ''}${p.vendor >= 0 ? '/vendor' : ''}/${p.goal}`;
        const note = (k: string) => why.set(`${k} ${tag}`, (why.get(`${k} ${tag}`) ?? 0) + 1);
        const ref = p.leader >= 0 ? peds[p.leader] : p; // a kid goes where its adult goes
        const leg = ref.legs[ref.li];
        const crossing = ref.mode === 'nav' && leg?.kind === 'cross' && ref.crossState === 2;
        const onSide = !crossing && (ref.mode === 'dwell' || leg?.kind === 'side') && nav.ok[p.edge];
        let e = graph.edges[p.edge];
        let off: number;
        let s0 = 0;
        if (onSide) {
          const pr = nav.project(p.edge, p.x, p.z);
          off = pr.lat * p.side - e.width / 2;
          s0 = pr.s;
          if (off > nav.wallOff(p.edge, p.side, pr.s) + 0.35 + 0.15) {
            m.inBuilding++;
            note('bld');
          }
          if (!flying) {
            for (const o of nav.obstacles(p.edge, p.side)) {
              if (Math.abs(o.s - s0) < o.r && Math.abs(o.off - off) < o.r - 0.1 && p.seat < 0 && p.vendor < 0) {
                m.inProp++;
                note('prop');
                if (process.env.DEBUG && m.inProp % 3000 === 1) console.log('PROP', tag, 'ped s', s0.toFixed(2), 'off', off.toFixed(2), 'p.off', p.off.toFixed(2), 'goal', p.offGoal.toFixed(2), 'home', p.homeOff.toFixed(2), 'dir', p.dir, 'moving', p.moving.toFixed(2), 'wall', nav.wallOff(p.edge, p.side, s0).toFixed(2), 'obst', JSON.stringify(nav.obstacles(p.edge, p.side).filter((q) => Math.abs(q.s - s0) < 4).map((q) => [+q.s.toFixed(1), +q.off.toFixed(2), q.r])));
                break;
              }
            }
          }
        } else {
          const pos = graph.locate(p.x, p.z);
          if (pos.kind === 'off') {
            m.inBuilding++;
            note('off');
            continue;
          }
          if (pos.kind !== 'edge') continue;
          e = graph.edges[pos.edge];
          off = Math.abs(nav.project(pos.edge, p.x, p.z).lat) - e.width / 2;
        }
        if (off < -0.3 && !crossing && !flying && !e.fake) {
          m.inRoad++;
          if (off < -1.0) m.deepRoad++;
          note('road');
        }
        if (crossing) {
          for (const c of cars) {
            if (Math.hypot(c.x - p.x, c.z - p.z) < c.halfL + 0.4) {
              const k = `${p.id}:${p.gen}:${p.li}`;
              if (!conflictPair.has(k)) {
                conflictPair.add(k);
                m.conflicts++;
                if (process.env.DEBUG) console.log('CONFLICT', p.arch, 'lt', p.lt.toFixed(2), 'hurry', p.hurry, 'handT', p.handT.toFixed(2), 'react', p.react, 'cs', p.crossState, 'carV', Math.hypot(c.vx, c.vz).toFixed(1), 'claimed', claimList.some((y) => y.edgeId === p.legs[p.li]?.edge), 'u', (p.lt / (graph.edges[p.legs[p.li]!.edge].width + 1.8)).toFixed(2), 'carFwd', ((p.x - c.x) * c.vx + (p.z - c.z) * c.vz).toFixed(1), 'edgeW', graph.edges[p.legs[p.li]!.edge].width, 'carProj', JSON.stringify(nav.project(p.legs[p.li]!.edge, c.x, c.z)), 'pedProj', JSON.stringify(nav.project(p.legs[p.li]!.edge, p.x, p.z)), 'carHdgAlong', (c.vx * nav.at(p.legs[p.li]!.edge, 1, 0).dirX + c.vz * nav.at(p.legs[p.li]!.edge, 1, 0).dirZ).toFixed(1));
              }
            }
          }
        }
      }
      resetFrame = false;
    }
  }

  const st = brain.stats;
  const minutes = (SHIFTS * SHIFT_SECONDS) / 60;
  const per = (n: number) => (n / minutes).toFixed(2);
  console.log(`map ${file}: ${SHIFTS} shifts × ${SHIFT_SECONDS}s, peds pool ${peds.length} (simit carts ${brain.carts.length}), avg active ${(m.active / m.frames).toFixed(1)}, within 120 m ${(m.bubble / m.frames).toFixed(1)}, seated ${(m.seated / m.frames).toFixed(1)}, waiters ${(m.waiter / m.frames).toFixed(2)}; stacked pairs (<0.3 m) ${(m.stacked / m.frames).toFixed(3)}/frame; çarşı main lane (40 m) ${(m.carsiMain / Math.max(1, m.carsiMainFrames)).toFixed(1)} when near (${m.carsiMainFrames} frames)`);
  console.log(`spawns ${st.spawns} (reset fills ${st.resetFills}), despawns ${st.despawns} (entered doors ${st.enters})`);
  console.log(`IN VIEW -> pop-ins ${m.popIn}, pop-outs ${m.popOut}, teleports ${m.teleportSeen}; frustum<120m ignoring occlusion: pop-ins ${m.popInNoOcc}, pop-outs ${m.popOutNoOcc}`);
  console.log(`stuck despawns ${st.stuck}, longest stuck ${m.maxStuck.toFixed(1)}s, route failures ${st.routeFails}`);
  console.log(`illegal ped-frames: inside buildings ${m.inBuilding}, inside map props ${m.inProp}, on the street edge (spill/squeeze) ${m.inRoad} of which > 1 m out ${m.deepRoad} (of ${m.active})`);
  console.log(`crossings ${st.crossings} (${per(st.crossings)}/min), started on a zebra ${onZebra}, elsewhere ${offZebra}, run back to the curb ${retreats}; AI-car conflicts while crossing ${m.conflicts}; claims avg ${(m.claims / m.frames).toFixed(2)}/frame; car holds at crossings ${holds.length}, p95 ${([...holds].sort((a, b) => a - b)[Math.floor(holds.length * 0.95)] ?? 0).toFixed(1)}s, over 8 s ${holds.filter((h) => h > 8).length}, longest ${maxHeld.toFixed(1)}s`);
  console.log(`ON THE ROAD off a zebra (ped-frames; 9 s after a hit excluded): ${roadOff} ${JSON.stringify(Object.fromEntries(roadOffWhy))}; crossers off the stripes ${offStripe}`);
  console.log(`close-pass barks ${topics.get('near') ?? 0} (${per(topics.get('near') ?? 0)}/min), hit barks ${topics.get('hit') ?? 0} for ${st.hits} hits`);
  console.log(`picker: spoken ${JSON.stringify(Object.fromEntries(spoken))}, stats ${JSON.stringify(picker.stats)}`);
  console.log(`reactions: looks ${st.looks}, startles ${st.scatters}, bumps ${st.bumps}, hits ${st.hits}, near misses ${st.nearMisses}; events pedHit ${events.pedHit} nearMiss ${events.nearMiss}; barks ${barks}`);
  console.log(`S7: max active ${maxActive} (renderer capacity ${capacity}), max pool-counted ${maxPool} (pool ${Math.ceil(PEDS * 1.2)}); zones ${crowds.length}, avg zone peds ${(zoneSum / m.frames).toFixed(1)} (frames off open ground ${zoneClosed}), avg esnaf at doors ${(esnafSum / m.frames).toFixed(2)} (doors ${shopDoors.length}); crossings started ${stepOuts}, in the player's path within ${PLAYER_GAP_CHECK}s ${stepOutsAhead}; topic barks ${JSON.stringify(Object.fromEntries(topics))}`);
  console.log(`DART-OUTS into the road in front of the player (within ${PLAYER_GAP_CHECK}s, 6 m of its line): ${darts} ${JSON.stringify(Object.fromEntries(dartWhy))}`);
  if (process.env.DEBUG) console.log([...why].sort((a, b) => b[1] - a[1]).slice(0, 14));
  console.log(`CPU pedBrain.update avg ${(m.cpu / m.frames).toFixed(3)} ms, p99 ${[...times].sort((a, b) => a - b)[Math.floor(times.length * 0.99)].toFixed(3)} ms, max ${m.cpuMax.toFixed(2)} ms (GC / host noise), frames over 2 ms: ${m.slow} of ${m.frames}`);
}
