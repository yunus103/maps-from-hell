// Navigator stability check: drives a synthetic car across the open areas (meydan plaza, hub roundabout, quay
// promenade) and through the FTUE, and reports how the phone (distance, icon, recalcs) behaves.
// Run (NAV_TRACE="<scenario name>" prints its events):
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/navSim.ts')).run();await s.close()})"
import { readFileSync } from 'node:fs';
import type { CarSample, EdgeId, NodeId, Place, Voice } from '../src/game/types';
import { BASE_MODIFIERS } from '../src/game/types';
import { MAP_FILE, createRoadGraph, type WorldGraph } from '../src/world/roadGraph';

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
  nav.setModifiers({ ...BASE_MODIFIERS, honest: true });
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

// YOLDAŞ v2 balance: a sim driver does whole deliveries on a random trap layout. It follows calls blind, distrusts
// the ones with a tell, and now and then ignores an honest call; prints the lie budget and mood it ran into.
async function deliveries(graph: WorldGraph, runs: number, perShift: number, distrust: number) {
  const { createNavigator } = await import('../src/game/navigator');
  const { seededRandom } = await import('../src/game/shift');
  const { exitCost, routeJunctions } = await import('../src/game/yoldas/lies');
  const r = seededRandom(1234);
  const traps = [...graph.map.traps].sort(() => r() - 0.5).slice(0, graph.map.trapCount);
  for (const t of traps) {
    const e = graph.edges[t.edge];
    e.fake = true;
    e.blocker = t.kinds[0];
    e.blockerT = t.t;
    const at = graph.sample(e.id, t.t);
    e.blockerX = at.x;
    e.blockerZ = at.z;
  }
  graph.refresh();
  const said: string[] = [];
  const nav = createNavigator(graph, stubVoice(said), seededRandom(99));
  nav.setModifiers(BASE_MODIFIERS);
  const stops = graph.places.filter((p) => p.kind === 'shop' || p.kind === 'home');

  const kinds: Record<string, number> = {};
  const perDelivery: number[] = [];
  const moodTime = [0, 0, 0, 0];
  const decisions: Record<string, number> = {};
  let moodEvents = 0;
  let insiders = 0;
  let wrongDoors = 0;
  let finalApproach = 0;
  let shortLegMax = 0;
  let timeouts = 0;
  let fakeHits = 0;
  let mergedLies = 0; // lies told as the second half of a merged call

  let e: EdgeId = stops[0].edge;
  let s = graph.edges[e].length / 2;
  let to: NodeId = graph.edges[e].b;
  let level = 0;

  function drive(goal: Place, kind: 'pickup' | 'dropoff'): number {
    nav.setTarget(goal, kind);
    const legJ = routeJunctions(graph, graph.nearestNode(...xz()), null, goal).length;
    let lies = 0;
    let choice = new Map<NodeId, EdgeId>();
    let bumped = false;
    for (let step = 0; step < 20000; step++) {
      const ed = graph.edges[e];
      const dir = to === ed.b ? 1 : -1;
      const p = graph.sample(e, Math.min(1, Math.max(0, s / ed.length)), (-ed.width / 4) * dir);
      const c = car(p.x, p.z, p.dirX * dir, p.dirZ * dir, SPEED);
      const nearBlocker = ed.fake && Math.abs(s / ed.length - ed.blockerT) * ed.length < 2;
      if (nearBlocker && !bumped) {
        c.impact = 5;
        bumped = true;
      }
      const evs = nav.update(DT, c);
      for (const ev of evs) {
        // A merged half is 'told' in the same update that issues its command.
        if (ev.type === 'told' && ev.command.isLie && evs.some((x) => x.type === 'command' && x.command === ev.command)) mergedLies++;
        if (ev.type === 'lie') {
          kinds[ev.kind] = (kinds[ev.kind] ?? 0) + 1;
          lies++;
          if (ev.node >= 0) {
            const ahead = routeJunctions(graph, ev.node, e, goal);
            if (ahead.length <= 2 || graph.distToPlace(ev.node, goal) < 120) {
              finalApproach++;
              if (process.env.NAV_TRACE === 'final')
                console.log(`  final-approach ${ev.kind} @${ev.node} e=${e} ${kind} junctionsAhead=${ahead.length} d=${graph.distToPlace(ev.node, goal).toFixed(0)} first=${ahead[0]?.node}`);
            }
          }
        } else if (ev.type === 'mood') moodEvents++;
        else if (ev.type === 'insider') insiders++;
        else if (ev.type === 'wrongDoor') wrongDoors++;
        else if (ev.type === 'fakeRoadHit') fakeHits++;
        else if (ev.type === 'decision') decisions[ev.outcome] = (decisions[ev.outcome] ?? 0) + 1;
        else if (ev.type === 'command') {
          const cm = ev.command;
          if (cm.said === 'uturn' && cm.node < 0 && !graph.edges[e].fake) {
            to = graph.other(e, to);
          } else if (cm.node >= 0 && cm.node === to && !choice.has(cm.node) && cm.meantEdge !== null) {
            const exits = graph.nodes[cm.node].edges.filter((x) => x !== e && !graph.edges[x].fake);
            const best = exits.reduce((a, x) => (exitCost(graph, cm.node, x, goal) < exitCost(graph, cm.node, a, goal) ? x : a), exits[0]);
            const suspicious = cm.tell !== null;
            let pick = cm.meantEdge;
            if (suspicious && r() < 0.8) pick = best === cm.meantEdge ? (exits.find((x) => x !== best) ?? best) : best;
            else if (!suspicious && r() < distrust) {
              // Ignoring = a plausible real alternative (not a tie, which counts as following; not a long way round,
              // which turns the sim into a random walk).
              const cost = (x: EdgeId) => exitCost(graph, cm.node, x, goal);
              const extra = (x: EdgeId) => cost(x) - cost(cm.meantEdge!);
              const worse = exits.filter((x) => extra(x) > 1 && extra(x) <= Number(process.env.NAV_ALT ?? 150)).sort((a, b) => cost(a) - cost(b));
              pick = worse[0] ?? cm.meantEdge;
            }
            choice.set(cm.node, pick);
          }
        }
      }
      moodTime[nav.view().mood] += DT;
      peak = Math.max(peak, nav.view().mood);
      if (e === goal.edge && Math.abs(s - goal.t * ed.length) < 3) {
        if (legJ < 4) shortLegMax = Math.max(shortLegMax, lies);
        return lies;
      }
      const ahead = (ed.blockerT - s / ed.length) * dir;
      if (ed.fake && ahead >= 0 && ahead * ed.length < 1) to = graph.other(e, to); // the blocker: back out
      s += SPEED * DT * dir;
      if (s > ed.length || s < 0) {
        const n = to;
        const open = graph.nodes[n].edges.filter((x) => x !== e && !graph.edges[x].fake);
        const next = choice.get(n) ?? open.reduce((a, x) => (exitCost(graph, n, x, goal) < exitCost(graph, n, a, goal) ? x : a), open[0] ?? e);
        if (process.env.NAV_TRACE === 'deliveries') console.log(`  node ${n} -> edge ${next} chosen=${choice.has(n)} d=${graph.distToPlace(n, goal).toFixed(0)} goalEdge=${goal.edge} fake=${graph.edges[next].fake}`);
        choice = new Map();
        e = next;
        const ne = graph.edges[e];
        s = ne.a === n ? 0 : ne.length;
        to = graph.other(e, n);
        bumped = false;
      }
    }
    timeouts++;
    if (process.env.NAV_TRACE === 'deliveries') console.log(`  TIMEOUT e=${e} s=${s.toFixed(0)} to=${to} goal=${goal.edge}@${goal.t.toFixed(2)} icon=${nav.view().icon}`);
    return lies;
  }
  function xz(): [number, number] {
    const p = graph.sample(e, Math.min(1, Math.max(0, s / graph.edges[e].length)));
    return [p.x, p.z];
  }

  let peak = 0; // highest level this delivery
  // Per shift: 1-based delivery where each level was first reached (0 = never), and one-delivery jumps to Küplere.
  const firstAt: number[][] = [];
  let reached = [0, 0, 0, 0];
  let jumpsTo3 = 0;
  nav.reset();
  for (let d = 0; d < runs; d++) {
    if (d % perShift === 0 && d > 0) {
      nav.endShift('time');
      nav.reset();
      firstAt.push(reached);
      reached = [0, 0, 0, 0];
      level = 0;
    }
    nav.setDifficulty(level);
    const pick = () => stops[Math.floor(r() * stops.length)];
    const pu = pick();
    let dr = pick();
    while (dr.id === pu.id) dr = pick();
    // NAV_ANGRY=1: cancelled orders before each delivery push YOLDAŞ up to Küplere binmiş (exercises the angry paths).
    if (process.env.NAV_ANGRY) for (let i = 0; i < 8; i++) {
      nav.setTarget(pu, 'pickup');
      nav.orderResult('cancelled');
    }
    const startMood = nav.view().mood;
    peak = startMood;
    const lies = drive(pu, 'pickup') + drive(dr, 'dropoff');
    for (let l = 1; l <= 3; l++) if (peak >= l && !reached[l]) reached[l] = level + 1;
    if (peak === 3 && startMood <= 1) jumpsTo3++;
    nav.orderResult('onTime');
    nav.update(DT, car(...xz(), 1, 0, 0));
    perDelivery.push(lies);
    level++;
  }
  for (const t of traps) graph.edges[t.edge].fake = false;
  graph.refresh();

  firstAt.push(reached);
  const firstStats = [1, 2, 3].map((l) => {
    const hits = firstAt.map((f) => f[l]).filter((x) => x > 0);
    const avg = hits.length ? (hits.reduce((a, b) => a + b, 0) / hits.length).toFixed(1) : '-';
    return `L${l}: ${hits.length}/${firstAt.length} shifts, avg delivery ${avg}`;
  });
  const hist = [0, 0, 0, 0, 0];
  for (const n of perDelivery) hist[Math.min(4, n)]++;
  const mean = perDelivery.reduce((a, b) => a + b, 0) / perDelivery.length;
  const total = moodTime.reduce((a, b) => a + b, 0);
  const count = (id: string) => said.filter((x) => x === id).length;
  console.log(`deliveries=${runs} (${perShift}/shift, ignores ${distrust * 100}% of honest calls) lies/delivery=${mean.toFixed(2)} hist(0..4+)=${hist.join('/')} timeouts=${timeouts}`);
  console.log(`lie kinds: ${JSON.stringify(kinds)}  finalApproachLies=${finalApproach} shortLegMaxLies=${shortLegMax}`);
  console.log(`mood time %: ${moodTime.map((t) => ((100 * t) / total).toFixed(1)).join(' / ')}  moodChanges=${moodEvents} insiders=${insiders} wrongDoors=${wrongDoors} doorCaught=${count('door_caught')} fakeHits=${fakeHits}`);
  console.log(`first reached per shift: ${firstStats.join(' | ')}  oneDeliveryJumpsToKuplere(from ≤1)=${jumpsTo3}`);
  const honest = (decisions.followTruth ?? 0) + (decisions.ignoreTruth ?? 0);
  console.log(`decisions: ${JSON.stringify(decisions)}  actual ignore share of honest calls=${((100 * (decisions.ignoreTruth ?? 0)) / honest).toFixed(0)}%`);
  const tally = (re: RegExp) => said.filter((x) => re.test(x)).length;
  console.log(`lines: md_=${tally(/^md_/)} stam_=${tally(/^stam_/)} hes/sug_x=${tally(/_x$/)} spite_won=${tally(/^spite_won/)} ins_=${tally(/^ins_/)} fake_warn=${tally(/^fake_warn/)} detour_why=${tally(/^detour_why/)} mood_up/down=${tally(/^mood_/)}`);
  console.log(`merged calls: ${tally(/^then:/)} (arrive ${tally(/^then:then_arrive/)}) of ${tally(/^(dir|md)_(left|right)/)} plain turn calls, lies in a merged half=${mergedLies}`);
  console.log(`xs lines: ${said.filter((x) => x.startsWith('xs_')).join(' ')}`);
}

export async function run() {
  const g = globalThis as Record<string, unknown>;
  g.localStorage = { getItem: () => 'en', setItem() {} };
  const graph = createRoadGraph(JSON.parse(readFileSync(`public/${MAP_FILE}`, 'utf8')));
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
  await ftue(graph);
  // NAV_DISTRUST="0.1,0.35": share of honest calls the sim driver ignores, one run each.
  for (const d of (process.env.NAV_DISTRUST ?? '0.1,0.35,0.6').split(',')) await deliveries(graph, Number(process.env.NAV_DELIVERIES ?? 300), 8, Number(d));
}
