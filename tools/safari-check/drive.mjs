// node drive.mjs <dir with dist-commit and dist-reference> <out> mac | chrome <playwright dir>
// Drives the same route in Safari several times and records the hitches, the worst ones with their cause, and the memory.
import { execFile } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { promisify } from 'node:util';
import { openDesk } from './desk.mjs';
import { sleep, startLab } from './lab.mjs';

const [, , builds, out, kind, playwright] = process.argv;
const sh = promisify(execFile);
const SECONDS = +(process.env.SECONDS_EACH ?? 28);
const DEADLINE = Date.now() + 15 * 60000; // no new run after this
// runs.txt: name, build (commit or reference) and what goes into the address, one run a line.
const RUNS = fs.readFileSync(path.join(import.meta.dirname, 'runs.txt'), 'utf8').split('\n').filter((l) => l.trim() && !l.startsWith('#')).map((l) => l.trim().split(/\s+/));

const lab = startLab({ port: 8124, out });
const desk = await openDesk(lab, kind, playwright);

// MB now and at the peak, of the page's process (the biggest one) and of the GPU process. Pauses them, so never mid-run.
async function memory() {
  if (kind !== 'mac') return {};
  const { stdout } = await sh('pgrep', ['-f', 'com.apple.WebKit.(WebContent|GPU)']);
  const all = [];
  for (const pid of stdout.trim().split('\n')) {
    const text = await sh('sudo', ['footprint', '-p', pid], { maxBuffer: 1 << 24 }).then((r) => r.stdout, () => '');
    const mb = (key) => { const m = text.match(new RegExp(`${key}: ([\\d.]+) (KB|MB|GB)`)); return m ? Math.round(m[1] * { KB: 1 / 1024, MB: 1, GB: 1024 }[m[2]]) : 0; };
    all.push({ gpu: /WebKit\.GPU/.test(text), now: mb('phys_footprint'), peak: mb('phys_footprint_peak') });
  }
  const top = (gpu) => all.filter((p) => p.gpu === gpu).sort((a, b) => b.now - a.now)[0];
  return { page: top(false), gpu: top(true) };
}

// Counted apart from the game's own probe: plain intervals between animation frames.
const COUNTER = `(() => {
  const f = window.__frames = { t: [], on: true };
  const loop = (t) => { if (!f.on) return; f.t.push(t); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
})()`;
const pct = (sorted, p) => sorted[Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length))];
function frames(t) {
  const d = t.slice(1).map((x, i) => x - t[i]), s = [...d].sort((a, b) => a - b), r = (x) => Math.round(x * 10) / 10;
  const over = (ms) => d.filter((x) => x > ms).length;
  return { frames: d.length, fps: r((1000 * d.length) / (t.at(-1) - t[0])), p50: r(pct(s, 50)), p95: r(pct(s, 95)), p99: r(pct(s, 99)), max: r(s.at(-1)), over25: over(25), over33: over(33.4), over50: over(50) };
}

// The same for the frames in which a new street tile went to the GPU and the four after each.
function tileFrames(t, writes) {
  const kb = new Array(t.length).fill(0);
  let i = 0;
  for (const [at, size] of writes) {
    while (i < t.length - 1 && t[i + 1] <= at) i++;
    if (at >= t[0]) kb[i] += size;
  }
  const near = new Set();
  kb.forEach((size, k) => { if (size > 4) for (let j = k; j < k + 5 && j < t.length - 1; j++) near.add(j); });
  const d = [...near].map((k) => t[k + 1] - t[k]).sort((a, b) => a - b), over = (ms) => d.filter((x) => x > ms).length;
  return { tiles: kb.filter((x) => x > 4).length, KB: Math.round(kb.reduce((a, b) => a + b, 0)), frames: d.length, mean: Math.round((d.reduce((a, b) => a + b, 0) / d.length) * 10) / 10, p95: Math.round(pct(d, 95)), max: Math.round(d.at(-1)), over33: over(33.4), over50: over(50) };
}

// After 20-50 s the runner's Safari asks for 30 frames a second and stays there. The part before that is the one to compare.
function fullSpeed(t) {
  const perSecond = Array.from({ length: Math.floor((t.at(-1) - t[0]) / 1000) }, (_, k) => t.filter((x) => Math.floor((x - t[0]) / 1000) === k).length);
  let n = perSecond.length;
  while (n > 0 && perSecond[n - 1] <= 34) n--;
  return { perSecond, t: t.filter((x) => x - t[0] < n * 1000) };
}

const results = [];
async function drive(name, build, query) {
  const before = lab.problems.length, loads = lab.loads.length;
  lab.use(path.join(builds, `dist-${build}`));
  await desk.freeDrive(name, query);
  const start = await memory();
  await sleep(1000);
  await lab.run(`(async () => {
    __perf.start();
    ${COUNTER};
    window.__toured = __perf.route('tour', 24).then(() => 'end', (e) => String(e));
  })()`);
  await sleep(SECONDS * 1000);
  const run = await lab.run(`(() => {
    __frames.on = false;
    const report = __perf.stop();
    const spikes = __perf.spikes(), all = spikes.length;
    __perf.stopRoute();
    const m = __mfh, gl = m.renderer.getContext();
    return { t: __frames.t.map((x) => Math.round(x * 10) / 10), writes: __writes.filter((w) => w[0] >= __frames.t[0]), report, all, spikes: spikes.sort((a, b) => b.dt - a.dt).slice(0, 20), phase: m.game.shift.state.phase, hidden: document.hidden, focus: document.hasFocus(), view: [innerWidth, innerHeight], glError: gl.getError(), lost: gl.isContextLost(), msaa: m.post.composer.multisampling };
  })()`, 30000);
  const end = await memory();
  await lab.run(`(__mfh.post.render(0), __lab.picture('${name}'))`).catch((e) => console.log(`no picture: ${e.message}`));
  const { t, writes, ...rest } = run;
  const full = fullSpeed(t);
  results.push({ name, build, query, frames: frames(t), full: frames(full.t), tiles: tileFrames(full.t, writes.filter((w) => w[0] < full.t.at(-1))), perSecond: full.perSecond, memory: { start, end }, problems: lab.problems.slice(before), reloads: lab.loads.length - loads - 1, ...rest });
  save();
}

function save() {
  fs.writeFileSync(path.join(out, 'drive.json'), JSON.stringify(results, null, 1));
  const mb = (m) => (m?.page ? `${m.page.now} + ${m.gpu?.now ?? '?'}` : '-');
  const lines = results.flatMap((r) => [
    `## ${r.name}: ${r.build}, ${r.query} (${r.view.join('x')}, ${r.report.canvas}, MSAA ${r.msaa ?? 0})`, '',
    `| fps | p50 | p95 | p99 | max | >25 | >33 | >50 | frames | page + GPU MB start | end | peak |`, `|---|---|---|---|---|---|---|---|---|---|---|---|`,
    `| ${['fps', 'p50', 'p95', 'p99', 'max', 'over25', 'over33', 'over50', 'frames'].map((k) => r.frames[k]).join(' | ')} | ${mb(r.memory.start)} | ${mb(r.memory.end)} | ${r.memory.end.page ? `${r.memory.end.page.peak} + ${r.memory.end.gpu?.peak ?? '?'}` : '-'} |`, '',
    `At full speed: ${JSON.stringify(r.full)}`,
    `There, around ${r.tiles.tiles} frames with new tiles (${r.tiles.KB} KB): ${r.tiles.frames} frames, mean ${r.tiles.mean}, p95 ${r.tiles.p95}, max ${r.tiles.max}, >33 ${r.tiles.over33}, >50 ${r.tiles.over50}`,
    `Frames per second: ${r.perSecond.join(' ')}`,
    `The game's own probe: ${JSON.stringify(r.report.frameMs)}, cpu ${JSON.stringify(r.report.cpuMs)}`,
    `Phase ${r.phase}, hidden ${r.hidden}, focus ${r.focus}, WebGL error ${r.glError}, context lost ${r.lost}, unexpected reloads ${r.reloads}, errors ${r.problems.length}`,
    ...r.problems.map((p) => `- ${p.kind}: ${p.text.slice(0, 200)}`), '',
    `| ms | at s | cpu | physics | render | calls | new programs | place | pixel ratio | objects | textures |`, `|---|---|---|---|---|---|---|---|---|---|---|`,
    ...r.spikes.map((s) => `| ${s.dt} | ${(s.t / 1000).toFixed(1)} | ${s.cpu} | ${s.phys} | ${s.render} | ${s.calls} | ${s.newProgs} | ${s.district} ${s.x},${s.z} | ${s.pr} | ${s.inst} (${s.instDelta}) | ${s.texs} |`), '',
    ...r.report.events.map((e) => `- ${(e.t / 1000).toFixed(1)} s: ${e.what}`), '',
  ]);
  fs.writeFileSync(path.join(out, 'drive.md'), lines.join('\n'));
}

for (const [name, build, query] of RUNS) {
  if (Date.now() > DEADLINE) break;
  try {
    await drive(name, build, query);
    console.log(name, JSON.stringify(results.at(-1).full), JSON.stringify(results.at(-1).tiles), JSON.stringify(results.at(-1).memory));
  } catch (e) {
    console.log(`${name} broke off: ${e.stack}`);
    fs.appendFileSync(path.join(out, 'broken.txt'), `${name}: ${e.stack}\n`);
  }
}
await desk.close();
lab.close();
process.exit(0);
