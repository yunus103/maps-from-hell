// Does a car that goes backwards still get sensible calls? After a crash into a closed street it bounces, stands, backs
// up or turns; the U-turn arrow has to stay until the nose has come round. Part of tools/navSim.ts.
import type { CarSample, EdgeId, NodeId, Place, Voice } from '../src/game/types';
import { BASE_MODIFIERS } from '../src/game/types';
import { createNavigator } from '../src/game/navigator';
import { closeStreets } from '../src/world/trapLayout';
import type { WorldGraph } from '../src/world/roadGraph';

const DT = 1 / 30;
const SILENT: Voice = {
  say() {}, sayText() {}, current: () => null, setModifiers() {}, setPaused() {}, stop() {}, flush() {}, drop() {}, update() {}, turnAhead() {}, setMood() {},
};
type Step = { v: number; turn?: number; s: number; hit?: boolean }; // m/s (backwards < 0), ° of the nose to the left, seconds

function play(graph: WorldGraph, start: { x: number; z: number; heading: number }, target: Place, steps: Step[]) {
  const nav = createNavigator(graph, SILENT, () => 0.5);
  nav.setModifiers({ ...BASE_MODIFIERS, lieChanceMul: 0, tellChanceMul: 0 });
  nav.reset();
  let { x, z, heading } = start;
  const seen: string[] = [];
  const decisions: string[] = [];
  const go = (v: number, impact = 0) => {
    const [vx, vz] = [Math.sin(heading) * v, Math.cos(heading) * v];
    x += vx * DT;
    z += vz * DT;
    const car: CarSample = { x, z, vx, vz, heading, speed: Math.abs(v), impact, drifting: false, beta: 0, driftTime: 0 };
    for (const e of nav.update(DT, car)) if (e.type === 'decision') decisions.push(e.outcome);
    const { icon } = nav.view();
    if (seen[seen.length - 1] !== icon) seen.push(icon);
  };
  go(0);
  nav.setTarget(target, 'dropoff', false);
  steps.forEach(({ v, turn = 0, s, hit }) => {
    for (let t = 0; t < s; t += DT) {
      heading += ((turn * Math.PI) / 180 / s) * DT;
      go(v, hit && t === 0 ? 8 : 0);
    }
    seen.push('|');
  });
  return { icons: seen.join(' '), decisions };
}

const placeOn = (graph: WorldGraph, e: EdgeId, t: number): Place => {
  const ed = graph.edges[e];
  const p = graph.sample(e, t, ed.width / 2 - 2);
  return { id: 9000 + e, edge: e, t, side: 1, x: p.x, y: p.y, z: p.z, kind: 'home', shop: null, name: { en: 'Door', tr: 'Kapı' }, district: ed.district } as Place;
};

export function run(graph: WorldGraph) {
  const bad = new Map<string, string[]>();
  let walls = 0;
  const check = (name: string, ok: boolean, detail: string) => {
    if (!bad.has(name)) bad.set(name, []);
    if (!ok) bad.get(name)!.push(detail);
  };
  for (let seed = 1; seed <= 12; seed++) {
    closeStreets(graph, graph.map.traps, seed);
    for (const e of graph.edges.filter((x) => x.fake)) {
      for (const from of [e.a, e.b] as NodeId[]) {
        const dir = from === e.a ? 1 : -1;
        const wall = e.blockerT * e.length;
        const run = dir > 0 ? wall : e.length - wall;
        if (run < graph.nodes[from].radius + 16) continue;
        const target = graph.nodes[from].edges.find((x) => x !== e.id && !graph.edges[x].fake && graph.edges[x].length > 40);
        if (target === undefined) continue;
        walls++;
        const p = graph.sample(e.id, (wall - 5 * dir) / e.length, 0);
        const start = { x: p.x, z: p.z, heading: Math.atan2(p.dirX * dir, p.dirZ * dir) };
        const door = placeOn(graph, target, 0.5);
        const crash: Step = { v: -5, s: 1, hit: true };
        const at = `${e.blocker} on ${e.id} from ${from}, seed ${seed}`;
        const stays = (icons: string) => icons.split('|').slice(0, -1).every((part, i) => (part.trim() || 'uturn').split(' ').every((icon) => icon === 'uturn' || i === 0));
        for (const [name, steps] of Object.entries<Step[]>({
          'thrown back, then nothing': [crash, { v: 0, s: 4 }],
          'gas against the wall': [crash, { v: 1, s: 1 }, { v: -2, s: 0.8 }, { v: 1, s: 1 }],
          'backing up in the street': [crash, { v: -4, s: (run - graph.nodes[from].radius - 12) / 4 }],
        })) {
          const { icons } = play(graph, start, door, steps);
          check(name, stays(icons), `${at}: ${icons}`);
        }
        // Forward left, back right, forward left: only then is it round.
        const three = play(graph, start, door, [crash, { v: 2.5, turn: 60, s: 1.5 }, { v: -2.5, turn: 60, s: 1.5 }, { v: 3, turn: 60, s: 1.5 }, { v: 5, s: 1 }]);
        check('three-point turn', /(left|right|straight|arrive\w*)[ |]*$/.test(three.icons), `${at}: ${three.icons}`);
      }
    }
  }
  console.log(`\ngoing backwards after a crash, ${walls} ways into a closed street:`);
  for (const [name, list] of bad) console.log(`  ${name.padEnd(28)} ${list.length ? `${list.length} WRONG, e.g. ${list.slice(0, process.env.NAV_TRACE ? 99 : 2).join('; ')}` : 'ok'}`);
}
