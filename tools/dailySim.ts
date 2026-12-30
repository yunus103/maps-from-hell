// The Daily Route's programme (src/game/dailyProgramme.ts) through the real shift code on the real map. The save is module
// state: one call per process.
//   balance(player, weeks, first day): what each weekday pays the made-up player, and what its boards look like. Drifts are
//     not driven here.
//   same(day, 'career' | ''): a fingerprint of everything the day offers when the same choices are made. It must come out
//     the same whatever the save holds, and after a career shift played first. (Stars and tips are left out: when the
//     washing machine starts to spin is chance.)
//   special(): a dated week replaces its days and nothing else.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/dailySim.ts')).balance('average',4);await s.close()})"
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { createRoadGraph, loadMap } from '../src/world/roadGraph';
import { setDistrictData } from '../src/world/districtMap';
import { withMurals } from '../src/world/trapLayout';
import { WEEKDAYS, dailyDate, dailyNumber, dailyTheme } from '../src/game/dailyProgramme';
import { activeVehicleId } from '../src/game/economy';
import { hoursText } from '../src/game/dayHours';
import { createNavigator } from '../src/game/navigator';
import { createShift, seededRandom } from '../src/game/shift';
import type { VehicleId } from '../src/game/vehicles';
import { PLAYERS, VOICE, playShift } from './orderSim';

// How fast each one gets through the streets next to the sedan: a guess from its power, weight and grip.
const PACE: Record<VehicleId, number> = { sedan: 1, moto: 1.08, minivan: 0.97, van: 0.92, taxi: 1.03, hatch: 1.06, esuv: 1.05, muscle: 1.05, super: 1.1 };

async function city() {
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
  return graph;
}

const setDay = (day: number) => void (Date.now = () => Date.parse(dailyDate(day)) + 3_600_000);

export async function balance(name = 'average', weeks = 4, first = 366) {
  const graph = await city();
  const base = PLAYERS.find((p) => p.name === name)!;
  const rows = WEEKDAYS.map((t) => ({ t, pay: [] as number[], fares: 0, tips: 0, jobs: 0, late: 0, towed: 0, boards: 0, thin: 0, kinds: {} as Record<string, number>, wanted: 0, cards: 0 }));
  for (let day = first; day < first + weeks * 7; day++) {
    setDay(day);
    const theme = dailyTheme(day);
    const row = rows.find((r) => r.t === theme)!;
    const rand = seededRandom(day * 31);
    const shift = createShift(graph, VOICE, rand);
    const player = {
      ...base, speed: base.speed * PACE[theme.vehicle],
      pick(offers: { package: string; item: { id: string } }[]) {
        row.boards++;
        if (offers.length < 3) row.thin++;
        const main = theme.board.slots[0][0];
        for (const o of offers) {
          row.cards++;
          row.kinds[o.package] = (row.kinds[o.package] ?? 0) + 1;
          if (o.package === main || theme.board.items?.includes(o.item.id)) row.wanted++;
        }
        return Math.floor(rand() * offers.length);
      },
    };
    playShift(graph, shift, player, rand, (r) => void (r.late && row.late++), {}, (s) => s.startDaily());
    const s = shift.state.summary!;
    row.pay.push(s.total);
    row.fares += s.fares;
    row.tips += s.tips;
    row.jobs += s.deliveries;
    if (s.reason !== 'time') row.towed++;
  }
  const mean = (l: number[]) => l.reduce((a, b) => a + b, 0) / l.length;
  const all = mean(rows.map((r) => mean(r.pay)));
  console.log(`${name}, ${weeks} weeks, mean ₺${all.toFixed(0)}`);
  for (const { t, pay, ...r } of rows) {
    const kinds = Object.entries(r.kinds).map(([k, n]) => `${k} ${Math.round((100 * n) / r.cards)}%`).join(' ');
    console.log(
      `${t.id.padEnd(9)}${t.vehicle.padEnd(8)} ₺${mean(pay).toFixed(0)} (${((100 * mean(pay)) / all - 100).toFixed(0)}%, ${Math.min(...pay)}..${Math.max(...pay)}) fares ${(r.fares / weeks).toFixed(0)} tips ${(r.tips / weeks).toFixed(0)}` +
      ` jobs ${(r.jobs / weeks).toFixed(1)} late ${(r.late / weeks).toFixed(1)} ended early ${r.towed} | boards < 3 cards ${r.thin}/${r.boards}, on theme ${Math.round((100 * r.wanted) / r.cards)}%: ${kinds}`,
    );
  }
}

export async function same(day = 366, before = '') {
  const graph = await city();
  setDay(day);
  const mine = activeVehicleId();
  const nav = createNavigator(graph, VOICE);
  const shift = createShift(graph, VOICE);
  const average = PLAYERS.find((p) => p.name === 'average')!;
  if (before === 'career') playShift(graph, shift, average, seededRandom(1), () => {});
  nav.reset();
  nav.setSeed(1);
  const seen: string[] = [`her heat ${nav.save!().heat}`];
  const st = shift.state;
  // The first card and the first order every time, driven the same way.
  const player = {
    ...average,
    pick(offers: typeof st.offers) {
      if (seen.length === 1) seen.push(`${activeVehicleId()} ${hoursText(st.hours)} ${st.activeUpdates.map((u) => u.id)} ${st.cards.map((c) => c.id)}`);
      seen.push(offers.map((o) => [o.item.id, o.pickup.id, o.dropoff.id, o.baseFare, o.tipStart, o.routeLength.toFixed(1), o.expectedTime.toFixed(1)].join(':')).join(' '));
      return 0;
    },
  };
  playShift(graph, shift, player, seededRandom(5), (r) => void seen.push(`${r.offer.twist ?? '-'} ${r.fare}`), {}, (s) => s.startDaily());
  const print = createHash('sha1').update(seen.join('\n')).digest('hex').slice(0, 12);
  console.log(`#${day} ${print}  ${seen[1]}  ${seen.length} entries; own vehicle ${mine} -> ${activeVehicleId()}`);
  return seen;
}

export function special() {
  const monday = dailyNumber(Date.parse('2027-02-08T12:00Z'));
  const week = [{ monday: '2027-02-08', days: { 2: WEEKDAYS[0] } }];
  const ids = (from: number) => Array.from({ length: 7 }, (_, i) => dailyTheme(from + i, week).id).join(' ');
  console.log(`week before: ${ids(monday - 7)}\nspecial:     ${ids(monday)}\nweek after:  ${ids(monday + 7)}`);
}
