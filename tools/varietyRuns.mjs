// Many careers of tools/varietySim.ts at once, and what they have in common.
// node tools/varietyRuns.mjs [shifts=20] [seeds=6] [players=weak,average,good,picky] [saves.json]   (saves: localStorage to start from)
import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { createServer } from 'vite';

const [, , a, b, c, d] = process.argv;
if (a === 'one') {
  const saved = new Map(Object.entries(c === '-' ? {} : JSON.parse(readFileSync(c, 'utf8'))));
  globalThis.localStorage = { getItem: (k) => saved.get(k) ?? null, setItem: (k, v) => void saved.set(k, String(v)), removeItem: (k) => void saved.delete(k) };
  globalThis.location = new URL('http://localhost/');
  const server = await createServer({ cacheDir: process.env.VITE_CACHE, server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom', logLevel: 'error' });
  const [name, shifts, seed] = b.split(',');
  await (await server.ssrLoadModule('/tools/varietySim.ts')).run(name, Number(shifts), Number(seed));
  await server.close();
  process.exit(0);
}
const shifts = Number(a ?? 20);
const seeds = Number(b ?? 6);
const players = (c ?? 'weak,average,good,picky').split(',');
const PARALLEL = 6;

const jobs = players.flatMap((name) => Array.from({ length: seeds }, (_, i) => `${name},${shifts},${11 + i * 37}`));
const runs = [];
await Promise.all(Array.from({ length: PARALLEL }, async () => {
  for (let job = jobs.shift(); job; job = jobs.shift()) {
    const text = await new Promise((done) => {
      const child = spawn(process.execPath, [process.argv[1], 'one', job, d ?? '-'], { stdio: ['ignore', 'pipe', 'inherit'] });
      let out = '';
      child.stdout.on('data', (x) => (out += x));
      child.on('close', () => done(out));
    });
    const line = text.split('\n').find((l) => l.startsWith('@@'));
    if (line) runs.push(JSON.parse(line.slice(2)));
    else console.log(`no result: ${job}`);
  }
}));

const mean = (l) => l.reduce((s, v) => s + v, 0) / Math.max(1, l.length);
const pct = (v) => `${(100 * v).toFixed(0)}%`;
// How many of `list` were among the `back` before them.
const again = (list, back) => list.filter((v, i) => list.slice(Math.max(0, i - back), i).includes(v)).length;
const upTo = (r, n, key) => r.shifts.slice(0, n).flatMap((s) => s[key]);
for (const name of players) {
  const of = runs.filter((r) => r.name === name);
  if (!of.length) continue;
  const at = (n, key) => (n <= shifts ? pct(mean(of.map((r) => r.shifts[n - 1][key]))) : '-');
  const first = Math.min(10, shifts);
  const kinds = {};
  let total = 0;
  for (const r of of) for (const f of upTo(r, shifts, 'families')) { kinds[f] = (kinds[f] ?? 0) + 1; total++; }
  const rare = (f) => /^(vehicle|big)/.test(f); // a week's own regular is meant to come back
  const incomes = of.map((r) => mean(r.shifts.map((s) => s.income)));
  console.log(`\n${name}: income ${mean(incomes).toFixed(0)} (seeds ${incomes.map((v) => v.toFixed(0)).join(' ')}), jobs ${mean(of.map((r) => mean(r.shifts.map((s) => s.jobs)))).toFixed(1)}`);
  console.log(`  road driven before, shift 5/10/20: ${at(5, 'known')} ${at(10, 'known')} ${at(20, 'known')}; in the last three shifts, all of them on average: ${pct(mean(of.flatMap((r) => r.shifts.slice(3).map((s) => s.last3))))}, in the one before: ${pct(mean(of.flatMap((r) => r.shifts.slice(1).map((s) => s.last1))))}; of the city seen by shift 3/5/10: ${at(3, 'seen')} ${at(5, 'seen')} ${at(10, 'seen')}`);
  console.log(`  different in ${first} shifts: doors ${mean(of.map((r) => new Set(upTo(r, first, 'doors')).size)).toFixed(1)}, shops ${mean(of.map((r) => new Set(upTo(r, first, 'shops')).size)).toFixed(1)}, customers ${mean(of.map((r) => new Set(upTo(r, first, 'customers')).size)).toFixed(1)}, items ${mean(of.map((r) => new Set(upTo(r, first, 'items')).size)).toFixed(1)} (of ${mean(of.map((r) => upTo(r, first, 'doors').length)).toFixed(0)} jobs)`);
  console.log(`  back within 2 jobs, per 10 shifts: special jobs ${(mean(of.map((r) => { const l = upTo(r, shifts, 'families'); return l.filter((f, i) => rare(f) && l.slice(Math.max(0, i - 2), i).includes(f)).length; })) * 10 / shifts).toFixed(1)}; within 8: doors ${(mean(of.map((r) => again(upTo(r, shifts, 'doors'), 8))) * 10 / shifts).toFixed(1)}, shops ${(mean(of.map((r) => again(upTo(r, shifts, 'shops'), 8))) * 10 / shifts).toFixed(1)}, customers ${(mean(of.map((r) => again(upTo(r, shifts, 'customers'), 8))) * 10 / shifts).toFixed(1)}`);
  console.log(`  doors in Karaköy ${pct(mean(of.map((r) => { const l = upTo(r, shifts, 'districts'); return l.filter((x) => x === 'karakoy').length / l.length; })))}, longest stay in one district ${mean(of.map((r) => { let best = 0, n = 0, last = ''; for (const x of upTo(r, shifts, 'districts')) { n = x === last ? n + 1 : 1; last = x; best = Math.max(best, n); } return best; })).toFixed(0)} jobs`);
  console.log(`  kinds: ${Object.entries(kinds).sort((x, y) => y[1] - x[1]).slice(0, 14).map(([k, v]) => `${k} ${pct(v / total)}`).join(', ')}`);
  const counts = of.flatMap((r) => r.shifts.map((s) => s.scenes.length));
  const nth = (n) => mean(of.map((r) => r.shifts[n - 1]?.scenes.length ?? 0)).toFixed(1);
  const lists = of.map((r) => upTo(r, shifts, 'scenes'));
  console.log(`  scenes per shift ${mean(counts).toFixed(1)} (1st ${nth(1)}, 2nd ${nth(2)}, 3rd ${nth(3)}); shifts with 0/1/2/3/4+: ${[0, 1, 2, 3].map((n) => pct(counts.filter((x) => x === n).length / counts.length)).join(' ')} ${pct(counts.filter((x) => x >= 4).length / counts.length)}; different in ${first} shifts ${mean(of.map((r) => new Set(upTo(r, first, 'scenes')).size)).toFixed(1)} of ${mean(of.map((r) => upTo(r, first, 'scenes').length)).toFixed(1)}; back within 15 scenes ${mean(lists.map((l) => again(l, 15))).toFixed(1)}`);
  // A story's own two scenes (its call and its arrival) belong together.
  const gaps = of.flatMap((r) => r.shifts.flatMap((s) => s.sceneAt.slice(1).flatMap((x, i) => (s.scenes[i + 1].split('_')[0] === s.scenes[i].split('_')[0] ? [] : [{ orders: x.order - s.sceneAt[i].order, time: x.time - s.sceneAt[i].time, ids: `${s.scenes[i]}>${s.scenes[i + 1]}` }]))));
  const close = gaps.filter((g) => g.time < 60);
  console.log(`  between two scenes ${mean(gaps.map((g) => g.time)).toFixed(0)} s; under 60 s: ${pct(close.length / gaps.length)} (${close.slice(0, 4).map((g) => g.ids).join(', ')})`);
  const tried = of.map((r) => r.shifts.flatMap((s, i) => (s.taste?.length ? [{ shift: i + 1, taken: s.taste[0], length: s.taste[1] }] : [])));
  console.log(`  taste of two at once: first offered in shift ${tried.map((t) => t[0]?.shift ?? '-').join(' ')}; taken by ${tried.filter((t) => t.some((x) => x.taken)).length} of ${of.length}; rounds ${mean(tried.flat().map((x) => x.length)).toFixed(0)} m`);
  const ms = of.flatMap((r) => upTo(r, shifts, 'boardMs')).sort((x, y) => x - y);
  console.log(`  a board takes ${mean(ms).toFixed(1)} ms, 95th ${ms[Math.floor(ms.length * 0.95)]?.toFixed(1)}; two at once offered ${mean(of.map((r) => upTo(r, shifts, 'pairs').length)).toFixed(1)}`);
}
const scenes = {};
for (const r of runs) for (const id of new Set(upTo(r, shifts, 'scenes'))) scenes[id] = (scenes[id] ?? 0) + 1;
console.log(`\nscenes, careers they played in (of ${runs.length}): ${Object.entries(scenes).sort((x, y) => y[1] - x[1]).map(([k, v]) => `${k} ${v}`).join(', ')}`);
