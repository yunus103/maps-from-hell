// Headless check of the bark picker rules (game/npcBarks.ts) with synthetic barks. No audio.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/npcBarkSim.ts')).run();await s.close()})"
import { createNpcBarkPicker, estimateSeconds } from '../src/game/npcBarks';
import type { CityBark } from '../src/game/types';

const DT = 1 / 30;
type B = Partial<CityBark> & Pick<CityBark, 'topic'>;
const bark = (b: B): CityBark => ({ kind: 'hey', arch: 'teyze', kid: false, ped: 1, x: 5, z: 0, ...b });

// feed: at time -> barks; yoldas: [from, to] windows of YOLDAŞ speaking.
function sim(name: string, until: number, feed: [number, B[]][], yoldas: [number, number][] = []) {
  console.log(`\n== ${name}`);
  let seed = 7;
  const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const picker = createNpcBarkPicker(rand);
  let busyUntil = 0;
  let i = 0;
  for (let t = 0; t <= until; t += DT) {
    const barks: CityBark[] = [];
    while (i < feed.length && feed[i][0] <= t + 1e-6) barks.push(...feed[i++][1].map(bark));
    const talking = yoldas.some(([a, b]) => t >= a && t < b);
    const p = picker.pick(t, barks, 0, 0, talking, t < busyUntil);
    if (p) {
      busyUntil = t + estimateSeconds(p.text.tr);
      console.log(`${t.toFixed(1).padStart(5)}s ${p.arch}/${p.topic} [${p.speaker}] ${p.text.tr}  (until ${busyUntil.toFixed(1)})`);
    }
  }
}

export async function run() {
  sim('priority: pass+horn+hit+near at once -> hit; the rest are dropped', 6, [[1, [{ topic: 'pass' }, { topic: 'horn' }, { topic: 'hit' }, { topic: 'near' }]]]);
  sim('gap + one at a time: hit, then horn at +0.5 s (held 0.8 s, then dropped), then horn at 6 s plays', 12, [[1, [{ topic: 'hit' }], ], [1.5, [{ topic: 'horn' }]], [6, [{ topic: 'horn' }]]]);
  sim('near at 3.0 s while the hit still plays (ends 3.8 s, then a 2.5 s gap): dropped', 8, [[1, [{ topic: 'hit', arch: 'esnaf' }]], [3, [{ topic: 'near' }]]]);
  sim('pass lines >= 20 s apart (pass every 3 s for 50 s)', 50, Array.from({ length: 17 }, (_, k) => [1 + k * 3, [{ topic: 'pass', arch: 'simitci' }]] as [number, B[]]));
  sim('YOLDAŞ speaks 0-5 s: bark at 1 s dropped, hit at 4.5 s held and played at 5.0 s (<= 0.8 s)', 8, [[1, [{ topic: 'horn' }]], [4.5, [{ topic: 'hit' }]]], [[0, 5]]);
  sim('range / kid / no topic: only the 29 m bark plays', 6, [[1, [{ topic: 'hit', x: 31 }, { topic: 'hit', kid: true }, { topic: undefined as never }, { topic: 'hit', x: 29 }]]]);
  sim('no repeats: 12 teyze hits 4 s apart (3 lines -> never twice in a row)', 50, Array.from({ length: 12 }, (_, k) => [1 + k * 4, [{ topic: 'hit' }]] as [number, B[]]));
  sim('shared lines: gather/argue in each archetype voice', 20, [[1, [{ topic: 'gather', arch: 'genc_m' }]], [5, [{ topic: 'argue', arch: 'oltaci' }]], [9, [{ topic: 'gather', arch: 'taraftar' }]]]);
}
