// Headless check of the bark picker rules (game/npcBarks.ts) with synthetic barks and drivers' shouts. No audio.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/npcBarkSim.ts')).run();await s.close()})"
import { createNpcBarkPicker, estimateSeconds } from '../src/game/npcBarks';
import type { CityBark, DriverYell } from '../src/game/types';

const DT = 1 / 30;
type B = Partial<CityBark> & Pick<CityBark, 'topic'>;
type D = Partial<DriverYell> & Pick<DriverYell, 'topic'>;
const bark = (b: B): CityBark => ({ kind: 'hey', arch: 'teyze', kid: false, ped: 1, x: 5, z: 0, ...b });
const yell = (d: D): DriverYell => ({ vehicle: 'car', seed: 1, x: 4, z: 0, ...d });

// feed: at time -> barks / drivers; held: [from, to] windows of a cutscene owning the voice.
function sim(name: string, until: number, feed: [number, B[], D[]?][], held: [number, number][] = []) {
  console.log(`\n== ${name}`);
  let seed = 7;
  const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const picker = createNpcBarkPicker(rand);
  let busyUntil = 0;
  let i = 0;
  for (let t = 0; t <= until; t += DT) {
    const barks: CityBark[] = [];
    const drivers: DriverYell[] = [];
    while (i < feed.length && feed[i][0] <= t + 1e-6) {
      barks.push(...feed[i][1].map(bark));
      drivers.push(...(feed[i][2] ?? []).map(yell));
      i++;
    }
    const h = held.some(([a, b]) => t >= a && t < b);
    const p = picker.pick(t, barks, 0, 0, h, t < busyUntil, drivers);
    if (p) {
      busyUntil = t + estimateSeconds(p.text.tr);
      console.log(`${t.toFixed(1).padStart(5)}s ${p.arch}/${p.topic} [${p.speaker}] waited ${(t - p.since).toFixed(2)} s: ${p.text.tr}  (until ${busyUntil.toFixed(1)})`);
    }
  }
  console.log('   stats', JSON.stringify(picker.stats));
}

export async function run() {
  sim('priority: pass+horn+hit+near at once -> hit; the rest are outranked', 6, [[1, [{ topic: 'pass' }, { topic: 'horn' }, { topic: 'hit' }, { topic: 'near' }]]]);
  sim('never cut: hit, a driver hit 0.5 s later waits for the slot (<= 3 s) and plays right after', 10, [[1, [{ topic: 'hit' }]], [1.5, [], [{ topic: 'hit' }]]]);
  sim('every hit car speaks: 4 drivers hit 1.5 s apart (no global driver gap)', 14, [1, 2.5, 4, 5.5].map((t, k) => [t, [], [{ topic: 'hit', seed: k }]] as [number, B[], D[]]));
  sim('close passes: near every 1 s for 12 s -> one line per >= 3 s, spoken as they come', 13, Array.from({ length: 12 }, (_, k) => [1 + k, [{ topic: 'near', arch: k % 2 ? 'esnaf' : 'genc_m' }]] as [number, B[]]));
  sim('near held while a line plays: dropped after 1.2 s', 8, [[1, [{ topic: 'hit', arch: 'esnaf' }]], [1.3, [{ topic: 'near' }]]]);
  sim('pass lines >= 20 s apart (pass every 3 s for 50 s)', 50, Array.from({ length: 17 }, (_, k) => [1 + k * 3, [{ topic: 'pass', arch: 'simitci' }]] as [number, B[]]));
  sim('cutscene 0-5 s: nothing said and nothing waits', 8, [[1, [{ topic: 'horn' }]], [4.5, [{ topic: 'hit' }]]], [[0, 5]]);
  sim('range / kid / no topic: only the 40 m bark plays', 6, [[1, [{ topic: 'hit', x: 50 }, { topic: 'hit', kid: true }, { topic: undefined as never }, { topic: 'hit', x: 40 }]]]);
  sim('kadın sürücü: hit at 1 s shouts "kadın sürücü", a hit at 10 s is a normal (female voice) line, 95 s again', 100, [[1, [], [{ topic: 'hit', female: true }]], [10, [], [{ topic: 'hit', female: true }]], [96, [], [{ topic: 'near', female: true }]]]);
  sim('driver one-worders: 16 hits 4 s apart (~40 % short)', 66, Array.from({ length: 16 }, (_, k) => [1 + k * 4, [], [{ topic: 'hit', seed: k }]] as [number, B[], D[]]));
  sim('near pool: genc_m near 8 times 4 s apart (own near + fitting hit lines)', 34, Array.from({ length: 8 }, (_, k) => [1 + k * 4, [{ topic: 'near', arch: 'genc_m' }]] as [number, B[]]));
}
