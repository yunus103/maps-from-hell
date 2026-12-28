// Whole careers through the real shift code on the real map, tiles and anchors included: which story visit and finale
// comes when, ranks, targets and the safe. Uses orderSim's made-up players. One career per process (the saves are
// module state): add a name (weak | average | good | shy | stubborn) and the number of shifts.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/careerSim.ts')).run('average',25);await s.close()})"
import { existsSync, readFileSync } from 'node:fs';
import { createRoadGraph, loadMap } from '../src/world/roadGraph';
import { setDistrictData } from '../src/world/districtMap';
import { withMurals } from '../src/world/trapLayout';
import { RANKS } from '../src/game/progression';
import { createShift, seededRandom } from '../src/game/shift';
import { weekView } from '../src/game/week';
import { walletBalance } from '../src/game/economy';
import type { OrderOffer } from '../src/game/types';
import { PLAYERS, VOICE, playShift, type Player } from './orderSim';

const tag = (o: OrderOffer): string => (o.mission?.kind === 'regular' ? `${o.mission.regular}_${o.mission.visit + 1}` : o.mission?.kind === 'special' ? o.mission.special.toUpperCase() : '');

export async function run(name = 'average', shifts = 25, seed = 11) {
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
  const intact = new Set<number>(); // indexes in `picks`
  const p: Player = {
    ...base,
    pick(offers) {
      boards++;
      const at = offers.findIndex((o) => tag(o));
      const plain = offers.map((_, i) => i).filter((i) => !tag(offers[i]));
      const i = at >= 0 && (plain.length === 0 || rand() < story) ? at : plain.length ? plain[Math.floor(rand() * plain.length)] : 0;
      const t = tag(offers[i]);
      picks.push(t);
      if (offers.length === 1) log.push(`[only card on board ${boards}]`);
      if (t) {
        log.push(`${t}${offers[i].routeLength > 1500 ? `(${Math.round(offers[i].routeLength)} m)` : ''}`);
        if (offers.length === 1 && (boards !== 1 || t !== t.toUpperCase()) && t !== 'nermin_1') problems.push(`${t} was the only card on board ${boards}`);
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
    intact.clear();
    playShift(graph, shift, p, rand, (r) => { if (!r.ruined) intact.add(picks.length - 1); });
    const s = shift.state.summary!;
    // Ruined, called off or caught by the clock: the story was not told and has to come back.
    for (const [k, t] of picks.entries()) {
      if (!/_[1-3]$|^[A-Z]/.test(t)) continue;
      if (!intact.has(k)) log.push(`[${t} not delivered intact]`);
      else if (told.has(t)) problems.push(`${t} was told twice`);
      else told.add(t);
    }
    const r = s.week!;
    console.log(
      `${String(n).padStart(2)} week ${w.week} ${w.shift}/${w.shifts}  +${String(s.total + s.repairs + s.repairBill).padStart(4)} -> ${r.view.earned}/${r.view.target}` +
      `  jobs ${s.deliveries}${s.cancelled ? `(-${s.cancelled})` : ''}  safe ${Math.round(r.safeLeft)}  minimap ${shift.state.mods.minimap ? 'on ' : 'off'}  ${log.join(' ')}` +
      (r.status === 'running' ? '' : `\n   == ${r.status.toUpperCase()} rank ${RANKS[r.rankBefore].name.en} -> ${RANKS[r.rankAfter].name.en}, safe paid ${r.safePaid}, wallet ${walletBalance()}${r.finale ? ', FINALE' : ''}${s.hint ? `, next: ${s.hint.en}` : ''}`),
    );
  }
  console.log(`stories told: ${[...told].join(' ')}`);
  console.log(problems.length ? `PROBLEMS: ${problems.join('; ')}` : 'no story told twice, none forced where it should not be');
}
