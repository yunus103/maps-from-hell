// Passenger rides through the real shift, on the real map: every passenger with a careful, a normal and a wild driver.
// How often they warn, get angry and get out, what they do to the tip, how much they talk, and whether the shift goes on.
// RIDES=<n> per passenger and driver (default 150).
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/rideSim.ts')).run();await s.close();process.exit()})"
import { readFileSync } from 'node:fs';
import type { CarSample, NavCommand, PassengerId, Place, Voice } from '../src/game/types';
import { ITEMS, buildOffer, carPos, routeLeg } from '../src/game/orders';
import { PASSENGERS, createPassengers } from '../src/game/passengers';
import { createShift, seededRandom } from '../src/game/shift';
import { setDistrictData } from '../src/world/districtMap';
import { MAP_FILE, createRoadGraph, type WorldGraph } from '../src/world/roadGraph';
import { closeStreets, withMurals } from '../src/world/trapLayout';

const DT = 1 / 30;
const RIDES = Number(process.env.RIDES ?? 150);

// Events per minute of driving, and how strong they are: a guess at three kinds of player, not a measurement.
interface Driver { name: string; speed: number; hits: number; hit: [number, number]; drifts: number; drift: number; brakes: number; nears: number }
const DRIVERS: Driver[] = [
  { name: 'careful', speed: 9, hits: 0.4, hit: [3, 6], drifts: 0, drift: 0, brakes: 0.7, nears: 0.4 },
  { name: 'normal', speed: 12, hits: 1.3, hit: [3, 10], drifts: 1.5, drift: 1, brakes: 2, nears: 2 },
  { name: 'wild', speed: 15, hits: 3, hit: [5, 15], drifts: 6, drift: 1.5, brakes: 4, nears: 4 },
];

export async function run() {
  const graph = createRoadGraph(JSON.parse(readFileSync(`public/${MAP_FILE}`, 'utf8')));
  setDistrictData(graph.map);
  withMurals(graph);
  closeStreets(graph, graph.map.traps, 7919);
  console.log('passenger driver    s   warned angry   out | tip mean (min..max) | lines/ride: warn+angry complaints moments calls other | photos');
  for (const id of Object.keys(PASSENGERS) as PassengerId[]) for (const d of DRIVERS) rides(graph, id, d);
}

function rides(graph: WorldGraph, id: PassengerId, d: Driver) {
  const rand = seededRandom(1234);
  let now = 0;
  const said: string[] = [];
  const def = PASSENGERS[id];
  const kindOf = (tr: string): string => (Object.entries(def.lines).find(([, list]) => list.some((l) => l.tr === tr))?.[0] ?? (tr.startsWith('Perfect') ? 'photo' : 'other'));
  // YOLDAŞ's calls are on the subtitle now and then, with a "canım" in them.
  const yoldas = [{ text: 'Sağa dön canım.', mood: 'neutral' as const }, { text: 'Düz git.', mood: 'neutral' as const }];
  const voice: Voice = {
    say() {},
    sayText(text, o) {
      if (o?.speaker) said.push(kindOf(text.tr));
      o?.onPlay?.();
    },
    current: () => yoldas[Math.floor(now / 6) % 2],
    setModifiers() {}, setPaused() {}, stop() {}, flush() {}, drop() {}, update() {}, turnAhead() {}, setWhisper() {}, setMood() {},
  };
  const figure = { show() {}, hide() {}, update() {} };
  const sum = { s: 0, warned: 0, angry: 0, out: 0, tip: 0, min: 0, max: 0, warn: 0, complaints: 0, moments: 0, calls: 0, other: 0, photos: 0 };
  const rides = RIDES;
  for (let n = 0; n < rides; n++) {
    const shift = createShift(graph, voice, rand);
    const pas = createPassengers(figure, graph, voice, shift, rand);
    shift.startShift();
    shift.pickCity('istanbul');
    shift.closeUpdate();
    while (shift.state.phase === 'cards') shift.pickCard(0);
    shift.drain();
    let car: CarSample = { x: graph.spawn.x, z: graph.spawn.z, vx: 0, vz: 0, heading: graph.spawn.heading, speed: 0, impact: 0, drifting: false, beta: 0, driftTime: 0 };
    shift.update(DT, car);
    const homes = graph.openPlaces.filter((p) => p.kind === 'home');
    let pickup: Place, dropoff: Place;
    do {
      pickup = homes[Math.floor(rand() * homes.length)];
      dropoff = graph.openPlaces[Math.floor(rand() * graph.openPlaces.length)];
    } while (graph.placeDist(pickup, dropoff) < 450 || graph.placeDist(pickup, dropoff) > 950);
    const item = ITEMS.find((i) => i.passenger === id)!;
    const from = { edge: pickup.edge, t: pickup.t, toward: graph.edges[pickup.edge].b };
    shift.state.offers = [buildOffer(graph, from, item, pickup, dropoff, false, shift.state.mods)];
    shift.pickOffer(0);
    const order = shift.state.order!;
    delete order.offer.twist;
    // The honest route as samples: edge by edge.
    const path: number[] = [];
    routeLeg(graph, from, dropoff, path);
    let edge = from.edge, toward = from.toward, s = pickup.t * graph.edges[edge].length, speed = 0;
    let slide = 0, brake = 0, wait = 0, t = 0;
    let warned = false, angry = false, out = false;
    said.length = 0;
    let commanded = -1;
    const chance = (perMin: number) => rand() < (perMin / 60) * DT;
    for (let step = 0; step < 12000 && shift.state.order; step++) {
      now += DT;
      const e = graph.edges[edge];
      const last = edge === dropoff.edge && path.length === 0;
      const goal = dropoff.t * e.length;
      const toGoal = last ? Math.abs(goal - s) : Infinity;
      const riding = order.phase === 'toDropoff';
      const photo = pas.view()?.wants === 'photo';
      let want = !riding ? 0 : last ? Math.min(d.speed, Math.sqrt(2 * 4 * Math.max(0, toGoal - 1))) : d.speed;
      if (photo || order.leaving !== undefined) want = 0;
      if (brake > 0) want = 0;
      let impact = 0;
      if (riding && order.leaving === undefined && wait <= 0) {
        if (chance(d.brakes)) brake = 1.3;
        if (slide <= 0 && chance(d.drifts)) slide = d.drift * (0.6 + 0.8 * rand());
        if (chance(d.hits)) {
          impact = d.hit[0] + rand() * (d.hit[1] - d.hit[0]);
          wait = 1;
          speed *= 0.3;
        }
      }
      speed += Math.max(-(brake > 0 ? 10 : 4) * DT, Math.min(4 * DT, want - speed));
      brake -= DT;
      slide -= DT;
      wait -= DT;
      const forward = toward === e.b;
      s += (last ? Math.sign(goal - s) : forward ? 1 : -1) * speed * DT;
      if (!last && (forward ? s >= e.length : s <= 0) && path.length) {
        const next = path.shift()!;
        const ne = graph.edges[next];
        s = ne.a === toward ? 0 : ne.length;
        toward = graph.other(next, toward);
        edge = next;
      }
      const now2 = graph.edges[edge];
      const at = graph.sample(edge, Math.min(1, Math.max(0, s / now2.length)));
      const sign = toward === now2.b ? 1 : -1;
      if (!riding) Object.assign(car, { x: pickup.x, z: pickup.z });
      car = {
        x: !riding ? pickup.x : at.x, z: !riding ? pickup.z : at.z, vx: 0, vz: 0, heading: Math.atan2(at.dirX * sign, at.dirZ * sign), speed: Math.abs(speed),
        impact, drifting: slide > 0, beta: 0, driftTime: 0, nearMiss: riding && chance(d.nears),
      };
      if (riding && toward !== commanded && path.length) {
        commanded = toward;
        const command: NavCommand = { node: toward, said: graph.turn(graph.other(edge, toward), toward, graph.other(path[0], toward)), meantEdge: path[0], isLie: false, tell: null, arriveSide: null };
        pas.onNavEvent({ type: 'command', command });
        pas.onNavEvent({ type: 'told', command });
      }
      pas.update(DT, car, shift.state);
      shift.update(DT, car);
      if (shift.state.cutscene) shift.cutsceneDone();
      for (const ev of shift.drain()) {
        pas.onShiftEvent(ev);
        if (ev.type === 'cancelled') out = !!ev.fled;
      }
      warned ||= (order.ride?.stage ?? 0) >= 1;
      angry ||= order.ride?.stage === 2;
      if (riding) t += DT;
    }
    if (shift.state.order) throw new Error(`${id} ${d.name}: the ride never ended (${order.phase}, ${order.leaving})`);
    // The shift goes on: the hold runs out, the next board comes up, a new order starts.
    for (let i = 0; i < 200 && shift.state.phase === 'driving'; i++) {
      shift.update(DT, car);
      shift.drain();
    }
    if (shift.state.phase !== 'board' || !shift.state.offers.length) throw new Error(`${id} ${d.name}: no board after the ride (${shift.state.phase})`);
    shift.pickOffer(0);
    if (!shift.state.order || shift.state.order.leaving !== undefined) throw new Error('the next order did not start');
    const count = (...kinds: string[]) => said.filter((k) => kinds.includes(k)).length;
    sum.s += t;
    sum.warned += +warned;
    sum.angry += +angry;
    sum.out += +out;
    sum.tip += order.passengerTip;
    sum.min = Math.min(sum.min, order.passengerTip);
    sum.max = Math.max(sum.max, order.passengerTip);
    sum.warn += count('warn', 'angry');
    sum.complaints += count('drift', 'crash', 'fast', 'slow');
    sum.moments += count('chatter', 'happy');
    sum.other += count('other');
    sum.photos += count('photo');
  }
  const pct = (v: number) => `${((100 * v) / rides).toFixed(0)}%`.padStart(5);
  const avg = (v: number) => (v / rides).toFixed(1);
  console.log(
    `${id.padEnd(9)} ${d.name.padEnd(8)} ${avg(sum.s).padStart(5)} ${pct(sum.warned)} ${pct(sum.angry)} ${pct(sum.out)} | ${avg(sum.tip).padStart(5)} (${sum.min}..${sum.max}) | ` +
    `${avg(sum.warn)} ${avg(sum.complaints)} ${avg(sum.moments)} other ${avg(sum.other)} | ${pct(sum.photos)}`,
  );
}
