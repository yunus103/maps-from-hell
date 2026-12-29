// Navigator check, two parts. First the live map (navDrive.ts): are the honest calls right, clear and short? Then
// stability: a synthetic car across the open areas of the old city (meydan plaza, hub roundabout, quay promenade) and
// through the live map's FTUE, reporting how the phone (distance, icon, recalcs) behaves.
// Lies and mood: tools/lieSim.ts.
// Run (NAV_TRACE="<scenario name>" prints its events):
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/navSim.ts')).run();await s.close()})"
import { readFileSync } from 'node:fs';
import type { CarSample, EdgeId, NodeId, Place, Voice } from '../src/game/types';
import { BASE_MODIFIERS } from '../src/game/types';
import { createRoadGraph, type WorldGraph } from '../src/world/roadGraph';
import { liveGraph, run as driveLive } from './navDrive';
import { run as goBackwards } from './navReverse';

const DT = 1 / 30;
const SPEED = 10;
const JUMP = 8; // m: a displayed-distance change this large within one frame is a jump

type Pt = [number, number];

function car(x: number, z: number, dx: number, dz: number, speed: number): CarSample {
  const l = Math.hypot(dx, dz) || 1;
  return { x, z, vx: (dx / l) * speed, vz: (dz / l) * speed, heading: Math.atan2(dx, dz), speed, impact: 0, drifting: false, beta: 0, driftTime: 0 };
}

// Polyline resampled at SPEED·DT.
function* walk(pts: Pt[]): Generator<CarSample> {
  for (let i = 1; i < pts.length; i++) {
    const [p, q] = [pts[i - 1], pts[i]];
    const l = Math.hypot(q[0] - p[0], q[1] - p[1]);
    for (let s = 0; s < l; s += SPEED * DT) {
      const k = s / l;
      yield car(p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k, q[0] - p[0], q[1] - p[1], SPEED);
    }
  }
}

function circle(cx: number, cz: number, r: number, a0: number, turns: number): Pt[] {
  const n = Math.ceil(turns * 48);
  return Array.from({ length: n + 1 }, (_, i) => {
    const a = a0 + (i / 48) * Math.PI * 2;
    return [cx + Math.cos(a) * r, cz + Math.sin(a) * r] as Pt;
  });
}

function stubVoice(log: string[]): Voice {
  return {
    say: (id, o) => {
      log.push(id);
      if (o?.then) log.push(`then:${o.then}`);
    },
    sayText() {},
    current: () => null,
    setModifiers() {},
    setPaused() {},
    stop() {},
    flush() {},
    drop() {},
    update() {},
    turnAhead() {},
    setMood() {},
  };
}

async function scenario(graph: WorldGraph, name: string, target: Place, path: Iterable<CarSample>) {
  const { createNavigator } = await import('../src/game/navigator');
  const said: string[] = [];
  const nav = createNavigator(graph, stubVoice(said), () => 0.99); // 0.99: never rolls a lie or a tell
  nav.setModifiers({ ...BASE_MODIFIERS, lieChanceMul: 0 });
  nav.setTarget(target, 'dropoff');
  let prev: number | null = null;
  let jumps = 0;
  let maxJump = 0;
  let recalcs = 0;
  let recalcT = 0;
  let longestRecalc = 0;
  let run = 0;
  let cmds = 0;
  let sideFlips = 0;
  let side: string | null = null;
  let pinErr = 0;
  let sideWrong = 0;
  let risingRun = 0;
  let maxRise = 0;
  const icons: string[] = [];
  for (const c of path) {
    const evs = nav.update(DT, c);
    for (const e of evs) {
      if (e.type === 'recalc') recalcs++;
      if (e.type === 'command' && !evs.some((d) => d.type === 'decision')) cmds++;
      if (process.env.NAV_TRACE === name)
        console.log(`  ${c.x.toFixed(0)},${c.z.toFixed(0)} ${e.type} ${e.type === 'command' ? `${e.command.said} @${e.command.node}` : ''}`);
    }
    const v = nav.view();
    if (v.icon === 'recalc') {
      recalcT += DT;
      run += DT;
      longestRecalc = Math.max(longestRecalc, run);
    } else run = 0;
    if (v.icon === 'arrive_left' || v.icon === 'arrive_right') {
      if (side && side !== v.icon) sideFlips++;
      side = v.icon;
      const pinLeft = (target.x - c.x) * c.vz - (target.z - c.z) * c.vx > 0; // left of travel is (dz, -dx)
      if (pinLeft !== (v.icon === 'arrive_left') && Math.hypot(c.x - target.x, c.z - target.z) > 3) sideWrong++;
      if (v.distance !== null) pinErr = Math.max(pinErr, Math.abs(Math.hypot(c.x - target.x, c.z - target.z) - v.distance));
    }
    if (icons[icons.length - 1] !== v.icon) icons.push(v.icon);
    if (v.distance !== null && prev !== null) {
      const d = Math.abs(v.distance - prev);
      maxJump = Math.max(maxJump, d);
      if (d > JUMP && !evs.some((e) => e.type === 'decision')) jumps++; // passing a junction legitimately jumps
      // Driving on toward the next call the figure must only fall: count metres it rises (≤ JUMP per frame).
      if (v.distance > prev && d <= JUMP) {
        risingRun += v.distance - prev;
        maxRise = Math.max(maxRise, risingRun);
      } else risingRun = 0;
    }
    if (process.env.NAV_TRACE === name && v.distance !== null && prev !== null && Math.abs(v.distance - prev) > 0.6)
      console.log(`  ${c.x.toFixed(0)},${c.z.toFixed(0)} distance ${prev.toFixed(0)} -> ${v.distance.toFixed(0)} ${v.icon}`);
    prev = v.distance;
  }
  console.log(
    `${name.padEnd(18)} spuriousJumps>${JUMP}m=${jumps} maxJump=${maxJump.toFixed(0)}m recalcs=${recalcs} recalcTime=${recalcT.toFixed(1)}s ` +
      `longest=${longestRecalc.toFixed(1)}s reissues=${cmds} sideFlips=${sideFlips} sideWrongFrames=${sideWrong} pinErr=${pinErr.toFixed(0)}m maxRise=${maxRise.toFixed(1)}m`,
  );
  console.log(`${''.padEnd(18)} icons: ${icons.slice(0, 16).join(' ')}${icons.length > 16 ? ' …' : ''}`);
}

// Drives the route the navigator calls (FTUE script on), logging each spoken line with the arrow at that moment.
async function ftue(graph: WorldGraph) {
  const { createNavigator } = await import('../src/game/navigator');
  for (const t of graph.map.traps) {
    graph.edges[t.edge].fake = !!t.ftue;
  }
  graph.refresh();
  const said: string[] = [];
  const nav = createNavigator(graph, stubVoice(said), () => 0.5);
  const f = graph.ftue;
  nav.setScript({ firstLine: 'ftue_1', forced: { node: f.lieNode, exit: f.lieExit, line: { left: 'ftue_2_left', right: 'ftue_2_right' } }, fakeHitLine: 'ftue_3' });
  let goal = graph.places[f.pickup];
  nav.setTarget(goal, 'pickup');
  // Start on the spawn's edge, heading as spawned.
  const pos = graph.locate(f.spawn.x, f.spawn.z);
  if (pos.kind !== 'edge') throw new Error('spawn off road');
  let e: EdgeId = pos.edge;
  const hx = Math.sin(f.spawn.heading);
  const hz = Math.cos(f.spawn.heading);
  const at = graph.sample(e, pos.t);
  let to: NodeId = at.dirX * hx + at.dirZ * hz > 0 ? graph.edges[e].b : graph.edges[e].a;
  let s = pos.t * graph.edges[e].length;
  const out: string[] = [];
  let meant = new Map<NodeId, EdgeId>();
  for (let step = 0; step < 6000; step++) {
    const ed = graph.edges[e];
    const dir = to === ed.b ? 1 : -1;
    const p = graph.sample(e, s / ed.length, -ed.width / 4 * dir);
    const lenBefore = said.length;
    const c = car(p.x, p.z, p.dirX * dir, p.dirZ * dir, SPEED);
    for (const ev of nav.update(DT, c)) {
      if (ev.type === 'command') meant.set(ev.command.node, ev.command.meantEdge);
      if (ev.type === 'decision') out.push(`  decision ${ev.outcome} @${ev.node}`);
    }
    for (const id of said.slice(lenBefore)) out.push(`  said ${id.padEnd(16)} arrow=${nav.view().icon}`);
    if (goal.id === f.pickup && Math.hypot(c.x - goal.x, c.z - goal.z) < 6) {
      out.push('  picked up');
      goal = graph.places[f.dropoff];
      nav.setTarget(goal, 'dropoff');
    }
    if (ed.fake && Math.abs(s / ed.length - ed.blockerT) * ed.length < 3) {
      out.push('  reached the fake street blocker');
      break;
    }
    s += SPEED * DT * dir;
    if (s > ed.length || s < 0) {
      const next = meant.get(to) ?? graph.nodes[to].edges.find((x) => x !== e)!;
      meant = new Map();
      if (next === e) break;
      e = next;
      const ne = graph.edges[e];
      s = ne.a === to ? 0 : ne.length;
      to = graph.other(e, to);
    }
  }
  for (const t of graph.map.traps) graph.edges[t.edge].fake = false;
  graph.refresh();
  console.log('ftue:');
  console.log(out.join('\n'));
}

export async function run() {
  const g = globalThis as Record<string, unknown>;
  g.localStorage = { getItem: () => 'en', setItem() {} };
  await driveLive();
  goBackwards(await liveGraph());
  console.log('');
  const graph = createRoadGraph(JSON.parse(readFileSync('public/map/city.json', 'utf8')));
  const nodeAt = (x: number, z: number) => graph.nearestNode(x, z);
  const far = graph.places.reduce((a, p) => (p.x > a.x ? p : a)); // somewhere on the waterfront
  const west = graph.places.reduce((a, p) => (p.x < a.x ? p : a));
  const onHubEast = graph.places.find((p) => p.edge === 1)!; // on the H-RE spoke, beside the plaza

  // Meydan plaza: down the H-RN spoke, across the square round the clock tower (30, -26), out onto H-RE.
  const plaza: Pt[] = [[4.5, -68], [8, -52], [22, -46], [44, -42], [50, -24], [58, -12], [70, -3], [78, -3]];
  await scenario(graph, 'meydan crossing', far, walk(plaza));
  await scenario(graph, 'meydan to pin', onHubEast, walk(plaza.slice(0, 6)));
  await scenario(graph, 'plaza beside pin', onHubEast, walk([[4.5, -68], [8, -52], [20, -22], [45, -20], [70, -20]]));
  await scenario(graph, 'clock tower loop', far, walk([[4.5, -68], [8, -52], ...circle(30, -26, 14, -Math.PI / 2 - 0.6, 2)]));
  await scenario(graph, 'hub roundabout', far, walk([[-4, 70], [-1, 20], ...circle(0, 0, 12.6, Math.PI / 2, 1.2), [40, -2], [78, -3]]));
  // Quay promenade: the avenue Q4..Q7 shifted 10 m seaward (+x).
  const q = ['Q4', 'Q5', 'Q6', 'Q7'].map((_, i) => graph.nodes[nodeAt(...([[200, -56], [226, -20], [218, 36], [194, 92]][i] as Pt))]);
  await scenario(graph, 'quay promenade', west, walk(q.map((n) => [n.x + 10, n.z] as Pt)));
  await scenario(graph, 'quay avenue', west, walk(q.map((n) => [n.x + 2, n.z] as Pt)));
  await ftue(await liveGraph());
}
