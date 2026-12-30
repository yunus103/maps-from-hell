// Whole career shifts with the real navigator, the real shift and the real voice (as subtitles): what a player sees and
// hears that hangs on her lies, a rematch at a junction (rematch.ts) and the rare encounters (encounters.ts).
// One career per process, the saves are module state. Names from orderSim: weak | average | good.
// node -e "globalThis.localStorage=(m=>({getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}))(new Map());import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/liveSim.ts')).run('average',25,11);await s.close();process.exit()})"
import type { CarSample, EdgeId, NavCommand, NodeId, Place, ShiftEvent, Subtitle, Voice } from '../src/game/types';
import { createNavigator } from '../src/game/navigator';
import { carPos } from '../src/game/orders';
import { createShift, seededRandom } from '../src/game/shift';
import { ENCOUNTER_LINES, type Beat } from '../src/game/encounterLines';
import { REMATCH_LINES } from '../src/game/rematchLines';
import { exitCost } from '../src/game/yoldas/lies';
import type { WorldGraph } from '../src/world/roadGraph';
import { closeStreets } from '../src/world/trapLayout';
import { liveGraph } from './navDrive';
import { PLAYERS, type Player } from './orderSim';

const DT = 1 / 15;
const WALL_SECONDS = 6; // s to back out of a closed road
const TURN_SECONDS = 4; // s for a U-turn
const DRIFT_EVERY = 90; // s, about, between two short drifts

export interface LiveHooks {
  event?(e: ShiftEvent, shiftNo: number): void;
  line?(s: Subtitle, shiftNo: number, clock: number): void;
  ended?(shiftNo: number): void;
  // Called every simulated second: true closes the page here and takes the shift up again from disk.
  cutHere?(shiftNo: number, clock: number): boolean;
}

export async function silentVoice(): Promise<Voice> {
  const g = globalThis as Record<string, unknown>;
  g.addEventListener ??= () => {};
  g.window ??= { addEventListener() {}, removeEventListener() {}, setTimeout, clearTimeout };
  g.document ??= { addEventListener() {}, hidden: false };
  console.info = () => {};
  const { createVoice } = await import('../src/game/voice');
  return createVoice();
}

export async function live(name: string, shifts: number, seed: number, hooks: LiveHooks = {}) {
  const graph: WorldGraph = await liveGraph();
  const voice = await silentVoice();
  const rand = seededRandom(seed);
  const p: Player = PLAYERS.find((x) => x.name === name) ?? PLAYERS[1];
  const nav = createNavigator(graph, voice, rand);
  let shift = createShift(graph, voice, rand);
  shift.keepWith(nav.save);

  let target: Place | null = null;
  let edge: EdgeId = 0, s = 0, to: NodeId = 0;
  let wait = 0; // s standing or turning round
  let turnAfter = false;
  let speed = 0;
  let impact = 0;
  let cmd: NavCommand | null = null;
  let believed = false;
  let driftLeft = 0;
  let shown: Subtitle | null = null;
  let no = 0;

  const drain = () => {
    for (const e of shift.drain()) {
      if (e.type === 'layout') {
        closeStreets(graph, graph.map.traps, e.seed, e.opening);
        nav.setSeed(e.daily ? e.seed : null);
      } else if (e.type === 'placeCar') {
        const at = carPos(graph, e.spawn.x, e.spawn.z, e.spawn.heading);
        [edge, to, s] = [at.edge, at.toward, at.t * graph.edges[at.edge].length];
        cmd = null;
      } else if (e.type === 'target') {
        target = e.place;
        cmd = null;
        nav.setTarget(e.place, e.kind, e.ride);
      } else if (e.type === 'navScript') nav.setScript(e.script);
      else if (e.type === 'mods') {
        nav.setModifiers(e.mods);
        voice.setModifiers(e.mods);
      } else if (e.type === 'resumed') nav.load(e.her);
      else if (e.type === 'upset') nav.upset();
      else if (e.type === 'delivered') nav.orderResult(e.result.late ? 'late' : 'onTime');
      else if (e.type === 'cancelled') nav.orderResult('cancelled');
      else if (e.type === 'shiftEnd') nav.endShift(e.reason);
      hooks.event?.(e, no);
    }
  };
  const sample = (): CarSample => {
    const ed = graph.edges[edge];
    const d = to === ed.b ? 1 : -1;
    const at = graph.sample(edge, Math.min(1, Math.max(0, s / ed.length)), (-ed.width / 4) * d);
    return {
      x: at.x, z: at.z, vx: at.dirX * d * speed, vz: at.dirZ * d * speed, heading: Math.atan2(at.dirX * d, at.dirZ * d), speed, impact,
      drifting: driftLeft > 0, beta: driftLeft > 0 ? 0.5 : 0, driftTime: driftLeft > 0 ? 2.6 - driftLeft : 0,
    };
  };

  function step(goal: Place) {
    const ed = graph.edges[edge];
    const dir = to === ed.b ? 1 : -1;
    const ahead = (goal.t * ed.length - s) * dir;
    if (goal.edge === edge && Math.abs(ahead) < 3) {
      speed = 0;
      return true;
    }
    const wall = ed.fake ? (ed.blockerT * ed.length - s) * dir : Infinity;
    if (Math.abs(wall) < 2) {
      impact = 7;
      wait = WALL_SECONDS;
      turnAfter = true;
      s -= dir * 3;
      return false;
    }
    if (goal.edge === edge && ahead < 0) {
      wait = TURN_SECONDS;
      turnAfter = true;
      return false;
    }
    speed = p.speed;
    if (rand() < (p.crashes * speed * DT) / 1000) impact = 6 + rand() * 4;
    s += speed * DT * dir;
    if (s <= ed.length && s >= 0) return false;
    const n = to;
    const cost = (x: EdgeId) => exitCost(graph, n, x, goal);
    const open = graph.nodes[n].edges.filter((x) => x !== edge && !graph.edges[x].fake).sort((a, b) => cost(a) - cost(b));
    let next = open[0] ?? edge;
    if (cmd && cmd.node === n && cmd.meantEdge !== null) {
      if (cmd.isLie ? believed : rand() >= p.ignores || open.length < 2) next = cmd.meantEdge;
      else if (!cmd.isLie) next = open[1];
    }
    edge = next;
    s = graph.edges[edge].a === n ? 0 : graph.edges[edge].length;
    to = graph.other(edge, n);
    return false;
  }

  for (no = 1; no <= shifts; no++) {
    nav.reset();
    shift.startShift();
    shift.pickCity('istanbul');
    drain();
    let second = 0;
    for (let i = 0; i < 30000 && shift.state.phase !== 'shiftEnd'; i++) {
      const st = shift.state;
      if (st.phase === 'board' && st.offers.length) shift.pickOffer(Math.floor(rand() * st.offers.length));
      else if (st.phase === 'update') shift.closeUpdate();
      else if (st.phase === 'cards') shift.pickCard(Math.floor(rand() * st.cardChoices.length));
      else if (st.phase === 'continue') shift.declineContinue();
      if (st.cutscene) shift.cutsceneDone();
      if (st.order?.doorWait === 'horn') shift.honk();
      drain();
      impact = 0;
      driftLeft -= DT;
      if (driftLeft <= 0 && speed > 0 && rand() < DT / DRIFT_EVERY) driftLeft = 2.6;
      let atDoor = false;
      if (wait > 0) {
        speed = 0;
        wait -= DT;
        if (wait <= 0 && turnAfter) [to, turnAfter] = [graph.other(edge, to), false];
      } else if (target && st.phase === 'driving') atDoor = step(target);
      else speed = 0;
      const goal = target;
      const car = atDoor && goal ? { ...sample(), x: goal.x, z: goal.z } : sample();
      if (shift.state.phase === 'driving') {
        for (const e of nav.update(DT, car)) {
          if (e.type === 'command') {
            cmd = e.command;
            believed = rand() < p.believes;
            if (cmd.said === 'uturn' && cmd.node < 0 && !graph.edges[edge].fake && (!cmd.isLie || believed)) [wait, turnAfter] = [TURN_SECONDS, true];
          }
          shift.onNavEvent(e);
        }
        if (impact > 0) shift.applyDamage(impact - 2);
      }
      shift.update(DT, car);
      drain();
      voice.update(DT);
      const sub = voice.current();
      if (sub && sub !== shown) hooks.line?.(sub, no, st.clock01);
      shown = sub;
      if (++second % 15 === 0 && shift.state.phase === 'driving' && hooks.cutHere?.(no, st.clock01)) {
        shift.toTitle();
        voice.stop();
        drain();
        shift = createShift(graph, voice, rand); // a new page
        shift.keepWith(nav.save);
        nav.reset();
        if (!shift.resumeRun('career')) throw new Error('the shift could not be taken up again');
        drain();
      }
    }
    hooks.ended?.(no);
  }
  return shift;
}

const shiftOf = (n: number, of: Map<number, string[]>) => of.get(n) ?? of.set(n, []).get(n)!;

// What came up in a career: the rematches and the encounters, shift by shift. cutEvery: s after which the page is closed
// and the shift taken up again, over and over.
export async function run(name = 'average', shifts = 25, seed = 11, print = 'list', cutEvery = 0) {
  const log = new Map<number, string[]>();
  let lies = 0;
  let won = 0;
  let lost = 0;
  let whole = 0; // exchanges heard to the end
  const came = new Map<string, number[]>();
  const ended = new Map<string, number>();
  let second = 0;
  await live(name, shifts, seed, {
    cutHere: () => cutEvery > 0 && ++second % cutEvery === 0,
    event(e, no) {
      if (e.type === 'lieEnded') lies++;
      if (e.type === 'toast') {
        shiftOf(no, log).push(`[${e.text.tr} ${(e.sub?.tr ?? '').replace('{n}', String(e.params?.n))}]`);
        if (e.text.en === 'REMATCH!') won++;
      }
    },
    line(s, no) {
      const enc = Object.entries(ENCOUNTER_LINES).find(([, takes]) => (takes as Beat[][]).some((k) => k.some((x) => x.text.tr === s.text || x.text.en === s.text)));
      if (enc) {
        const [id, takes] = enc as [string, Beat[][]];
        const at = takes.find((k) => k.some((x) => x.text.tr === s.text || x.text.en === s.text))!;
        const n = at.findIndex((x) => x.text.tr === s.text || x.text.en === s.text);
        if (n === 0 && came.get(id)?.at(-1) !== no) { // a line cut by a direction starts twice
          came.set(id, [...(came.get(id) ?? []), no]);
          shiftOf(no, log).push(`<${id}>`);
        }
        if (n === at.length - 1 && ended.get(id) !== no) {
          ended.set(id, no);
          whole++;
        }
      }
      const kind = Object.entries(REMATCH_LINES).find(([, c]) => c.lines.some((x) => x.text.tr === s.text || x.text.en === s.text))?.[0];
      if (!kind) return;
      if (kind !== 'won') lost++;
      shiftOf(no, log).push(`${kind}: ${s.text}`);
    },
  });
  if (print === 'list') for (let n = 1; n <= shifts; n++) console.log(`${String(n).padStart(2)} ${(log.get(n) ?? []).join(' | ')}`);
  console.log(`${name} seed ${seed}: ${shifts} shifts, ${(lies / shifts).toFixed(1)} lies each, rematches won ${won}, lost ${lost}: ${((10 * (won + lost)) / shifts).toFixed(1)} per 10 shifts`);
  const all = [...came.values()].flat();
  const again = [...came.values()].flatMap((at) => at.slice(1).map((n, i) => n - at[i]));
  console.log(`  encounters in ${all.length} of ${shifts} shifts (${Math.round((100 * all.length) / shifts)} %), ${came.size} kinds, ${whole} heard to the end, soonest repeat after ${again.length ? Math.min(...again) : '-'} shifts, most in one shift ${Math.max(0, ...all.map((n) => all.filter((x) => x === n).length))}`);
  if (print === 'kinds') console.log(`  ${[...came].map(([id, at]) => `${id} ${at.join(',')}`).join(' | ')}`);
}
