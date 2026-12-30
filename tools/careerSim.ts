// Whole careers through the real shift code on the real map, tiles and anchors included: which story visit and finale
// comes when, ranks, targets and the safe. Uses orderSim's made-up players. One career per process (the saves are
// module state): add a name (weak | average | good | shy | stubborn), the number of shifts, a seed, and 'single' for a
// player who never takes two orders at once. Later ranks right away: put
// globalThis.localStorage=(m=>({getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}))(new Map([['mfh.week.v1','{\"week\":4}']]));
// in front of the import.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/careerSim.ts')).run('average',25);await s.close()})"
import { existsSync, readFileSync } from 'node:fs';
import { createRoadGraph, loadMap } from '../src/world/roadGraph';
import { setDistrictData } from '../src/world/districtMap';
import { withMurals } from '../src/world/trapLayout';
import { RANKS } from '../src/game/progression';
import { createShift, seededRandom } from '../src/game/shift';
import { payRaise, weekView } from '../src/game/week';
import { walletBalance } from '../src/game/economy';
import type { OrderOffer } from '../src/game/types';
import { PLAYERS, VOICE, playShift, type Player } from './orderSim';

const tag = (o: OrderOffer): string => (o.mission?.kind === 'regular' ? `${o.mission.regular}_${o.mission.visit + 1}` : o.mission?.kind === 'special' ? o.mission.special.toUpperCase() : '');

export async function run(name = 'average', shifts = 25, seed = 11, two = 'pairs') {
  Object.assign(globalThis, {
    location: new URL('http://localhost/'),
    fetch: async (u: string) => {
      const f = `public/${String(u).replace(/^\//, '')}`;
      return existsSync(f) ? new Response(readFileSync(f), { headers: { 'content-type': 'application/json' } }) : new Response(null, { status: 404 });
    },
  });
  const graph = createRoadGraph(await loadMap());
  setDistrictData(graph.map);
  withMurals(graph);
  const rand = seededRandom(Number(seed));
  // shy: average, but takes a story card only one time in four; stubborn: never, unless it is the only card.
  const story = name === 'shy' ? 0.25 : name === 'stubborn' ? 0 : name === 'weak' ? 0.5 : 0.85;
  const base = PLAYERS.find((p) => p.name === name) ?? PLAYERS.find((p) => p.name === 'average')!;
  let log: string[] = [];
  const told = new Set<string>(); // stories delivered
  const problems: string[] = [];
  let boards = 0;
  let picks: string[] = []; // of this shift, '' for an ordinary order
  const delivered = new Set<number>(); // indexes in `picks`
  const big = { shown: 0, taken: 0, done: 0, fares: 0, twice: 0 };
  let bigToday = 0;
  const pairs = { offered: 0, taken: 0, both: 0, paid: 0 };
  const all = { flat: 0, boards: 0, income: 0, jobs: 0, late: 0, tips: 0 };
  const p: Player = {
    ...base,
    pickPair(_, offers) {
      pairs.offered++;
      if (two === 'single' || (offers.some((o) => tag(o)) && rand() < story)) return false;
      boards++;
      pairs.taken++;
      picks.push('');
      return true;
    },
    pick(offers) {
      boards++;
      const bigAt = offers.findIndex((o) => o.mission?.kind === 'big');
      if (bigAt >= 0) {
        big.shown++;
        if (bigToday++) big.twice++;
        // With no story card to take, half of the players go for it.
        if (!offers.some((o) => tag(o)) && rand() < 0.5) {
          const o = offers[bigAt];
          const m = o.mission!;
          log.push(`BIG:${m.kind === 'big' ? m.job : ''}(${Math.round(o.routeLength)} m, ${Math.round(o.expectedTime)} s, ${o.baseFare}+${o.tipStart} next to ${offers.filter((x) => x !== o).map((x) => x.baseFare).join('/')})`);
          big.taken++;
          picks.push(`big_${o.baseFare}`);
          return bigAt;
        }
      }
      const at = offers.findIndex((o) => tag(o));
      const plain = offers.map((_, i) => i).filter((i) => !tag(offers[i]));
      const i = at >= 0 && (plain.length === 0 || rand() < story) ? at : plain.length ? plain[Math.floor(rand() * plain.length)] : 0;
      const t = tag(offers[i]);
      picks.push(t);
      if (offers.length === 1) log.push(`[only card on board ${boards}]`);
      if (t) {
        log.push(`${t}${offers[i].routeLength > 1500 ? `(${Math.round(offers[i].routeLength)} m)` : ''}`);
        if (offers.length === 1 && (boards !== 1 || t !== t.toUpperCase()) && t !== 'nermin_1' && t !== 'VAPUR') problems.push(`${t} was the only card on board ${boards}`);
      }
      return i;
    },
  };
  const shift = createShift(graph, VOICE, rand);
  for (let n = 1; n <= Number(shifts); n++) {
    const w = weekView();
    log = [];
    boards = 0;
    picks = [];
    bigToday = 0;
    delivered.clear();
    const raise = payRaise();
    playShift(graph, shift, p, rand, (r) => {
      delivered.add(picks.length - 1);
      if (r.late) all.late++;
      if (!r.pair) return;
      pairs.both++;
      pairs.paid += r.pair;
    });
    const s = shift.state.summary!;
    all.income += s.total + s.repairs + s.repairBill;
    all.flat += s.total + s.repairs + s.repairBill - s.fares * (1 - 1 / raise);
    all.jobs += s.deliveries;
    all.tips += s.tips;
    all.boards += boards;
    // Called off or caught by the clock: the story was not told and has to come back.
    for (const [k, t] of picks.entries()) {
      if (t.startsWith('big_')) {
        if (delivered.has(k)) {
          big.done++;
          big.fares += Number(t.slice(4));
        } else log.push('[big job not delivered]');
      }
      if (!/_[1-3]$|^[A-Z]/.test(t)) continue;
      if (!delivered.has(k)) log.push(`[${t} not delivered]`);
      else if (told.has(t)) problems.push(`${t} was told twice`);
      else told.add(t);
    }
    const r = s.week!;
    console.log(
      `${String(n).padStart(2)} week ${w.week} ${w.shift}/${w.shifts}  +${String(s.total + s.repairs + s.repairBill).padStart(4)} -> ${r.view.earned}/${r.view.target}` +
      `  jobs ${s.deliveries}${s.cancelled ? `(-${s.cancelled})` : ''}  safe ${Math.round(r.safeLeft)}  minimap ${shift.state.mods.minimap ? 'on ' : 'off'}  ${log.join(' ')}` +
      (r.bet ? `  BET ${r.view.bet} ${r.bet}` : '') +
      (r.status === 'running' ? '' : `\n   == ${r.status.toUpperCase()} rank ${RANKS[r.rankBefore].name.en} -> ${RANKS[r.rankAfter].name.en}, safe paid ${r.safePaid}, wallet ${walletBalance()}${r.finale ? ', FINALE' : ''}${s.hint ? `, next: ${s.hint.en}` : ''}`),
    );
  }
  console.log(`big jobs: on ${big.shown} boards (${big.twice} a second time in a shift), taken ${big.taken}, delivered delivered ${big.done}, mean fare ${Math.round(big.fares / Math.max(1, big.done))}`);
  const each = (v: number) => (v / Number(shifts)).toFixed(1);
  console.log(`per shift: income ${each(all.income)} (${each(all.flat)} without the raises), tips ${each(all.tips)}, boards ${each(all.boards)}, deliveries ${each(all.jobs)}, late ${each(all.late)}`);
  console.log(`two at once: offered on ${pairs.offered} boards, taken ${pairs.taken}, both delivered ${pairs.both}, bonuses ${pairs.paid}`);
  console.log(`stories told: ${[...told].join(' ')}`);
  console.log(problems.length ? `PROBLEMS: ${problems.join('; ')}` : 'no story told twice, none forced where it should not be');
}
