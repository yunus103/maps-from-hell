// node drive.mjs <dist> <out> mac | chrome <playwright dir>
// Drives the same route in Safari several times and records the hitches, the worst ones with their cause, and the memory.
import { execFile } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { promisify } from 'node:util';
import { sleep, startLab } from './lab.mjs';

const [, , dist, out, kind, playwright] = process.argv;
const sh = promisify(execFile);
const PORT = 8124, BASE = `http://localhost:${PORT}`;
const VIEW = [874, 402]; // CSS px, an iPhone 17 Pro on its side
const SECONDS = +(process.env.SECONDS_EACH ?? 60);
const DEADLINE = Date.now() + 14 * 60000;
// At one pixel per CSS px the runner's virtual GPU holds 60 fps, so a long frame is a real hitch. With an iPhone's
// pixels (dpr=3) it falls to ~40 fps by itself: that run only shows the game changing its resolution mid-drive.
const RUNS = [['medium-1', 'medium', 1], ['medium-2', 'medium', 1], ['high-1', 'high', 1], ['medium-phone-pixels', 'medium', 3]];

const lab = startLab({ dist, port: PORT, out });

let open, close = () => {};
if (kind === 'mac') {
  open = async (url) => {
    await sh('osascript', ['-e', 'quit app "Safari"'], { timeout: 8000 }).catch(() => {});
    await sh('pkill', ['-x', 'Safari']).catch(() => {}); // still there
    await sleep(2500);
    await sh('open', ['-a', 'Safari', url]);
  };
} else {
  const { chromium } = await import(`file:///${path.resolve(playwright)}/index.mjs`);
  const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--use-angle=d3d11', '--enable-gpu'] });
  const page = await browser.newPage({ viewport: { width: 1024, height: 622 } }); // the runner's Safari
  open = (url) => page.goto(url, { waitUntil: 'commit' });
  close = () => browser.close();
}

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

const results = [];
async function drive(name, tier, dpr) {
  const before = lab.problems.length, loads = lab.loads.length;
  const game = `dev&perf&mobile&asiphone&dpr=${dpr}&tier=${tier}&case=${name}`;
  await open(`${BASE}/__frame?w=${VIEW[0]}&h=${VIEW[1]}&game=${encodeURIComponent(game)}`);
  await lab.nextLoad(loads, 60000);
  await lab.until(`window.__mfh && !document.getElementById('boot') && __mfh.renderer.info.programs.length > 0`, 90000, 500);
  await lab.run(`dispatchEvent(new KeyboardEvent('keydown', { code: 'F3' }))`);
  await lab.run(`document.querySelector('.gate')?.click()`);
  await lab.until(`!document.querySelector('.gate')`);
  await sleep(8000); // the city behind the title is uploaded in this time
  await lab.run(`__mfh.game.shift.startFree()`);
  await lab.until(`__mfh.game.shift.state.phase === 'free'`);
  await sleep(4000);
  const start = await memory();
  await sleep(1000);
  // The tour ends before the minute does: there and back until time is up, so the car never stands still or jumps.
  await lab.run(`(async () => {
    const T = __perf.routes.tour, back = [...T].reverse(), nodes = [...T, ...back.slice(1), ...T.slice(1), ...back.slice(1)];
    __perf.start();
    ${COUNTER};
    window.__toured = __perf.route(nodes, 24).then(() => 'end', (e) => String(e));
  })()`);
  await sleep(SECONDS * 1000);
  const run = await lab.run(`(() => {
    __frames.on = false;
    const report = __perf.stop();
    const spikes = __perf.spikes(), all = spikes.length;
    __perf.stopRoute();
    const m = __mfh, gl = m.renderer.getContext();
    return { t: __frames.t, report, all, spikes: spikes.sort((a, b) => b.dt - a.dt).slice(0, 20), phase: m.game.shift.state.phase, hidden: document.hidden, focus: document.hasFocus(), view: [innerWidth, innerHeight], glError: gl.getError(), lost: gl.isContextLost() };
  })()`, 30000);
  const end = await memory();
  await lab.run(`(async () => {
    const c = document.querySelector('.game-canvas'), copy = document.createElement('canvas');
    [copy.width, copy.height] = [c.width, c.height];
    __mfh.post.render(0); // the picture is only there until the browser takes it
    copy.getContext('2d').drawImage(c, 0, 0);
    await fetch('/__shot?${name}.jpg', { method: 'POST', body: copy.toDataURL('image/jpeg', 0.85) });
  })()`).catch((e) => console.log(`no picture: ${e.message}`));
  const { t, ...rest } = run;
  results.push({ name, tier, frames: frames(t), memory: { start, end }, problems: lab.problems.slice(before), reloads: lab.loads.length - loads - 1, ...rest });
  save();
}

function save() {
  fs.writeFileSync(path.join(out, 'drive.json'), JSON.stringify(results, null, 1));
  const mb = (m) => (m?.page ? `${m.page.now} + ${m.gpu?.now ?? '?'}` : '-');
  const lines = results.flatMap((r) => [
    `## ${r.name} (${r.view.join('x')}, ${r.report.canvas})`, '',
    `| fps | p50 | p95 | p99 | max | >25 | >33 | >50 | frames | page + GPU MB start | end | peak |`, `|---|---|---|---|---|---|---|---|---|---|---|---|`,
    `| ${['fps', 'p50', 'p95', 'p99', 'max', 'over25', 'over33', 'over50', 'frames'].map((k) => r.frames[k]).join(' | ')} | ${mb(r.memory.start)} | ${mb(r.memory.end)} | ${r.memory.end.page ? `${r.memory.end.page.peak} + ${r.memory.end.gpu?.peak ?? '?'}` : '-'} |`, '',
    `The game's own probe: ${JSON.stringify(r.report.frameMs)}, cpu ${JSON.stringify(r.report.cpuMs)}`,
    `Phase ${r.phase}, hidden ${r.hidden}, focus ${r.focus}, WebGL error ${r.glError}, context lost ${r.lost}, unexpected reloads ${r.reloads}, errors ${r.problems.length}`,
    ...r.problems.map((p) => `- ${p.kind}: ${p.text.slice(0, 200)}`), '',
    `| ms | at s | cpu | physics | render | calls | new programs | place | pixel ratio | objects | textures |`, `|---|---|---|---|---|---|---|---|---|---|---|`,
    ...r.spikes.map((s) => `| ${s.dt} | ${(s.t / 1000).toFixed(1)} | ${s.cpu} | ${s.phys} | ${s.render} | ${s.calls} | ${s.newProgs} | ${s.district} ${s.x},${s.z} | ${s.pr} | ${s.inst} (${s.instDelta}) | ${s.texs} |`), '',
    ...r.report.events.map((e) => `- ${(e.t / 1000).toFixed(1)} s: ${e.what}`), '',
  ]);
  fs.writeFileSync(path.join(out, 'drive.md'), lines.join('\n'));
}

for (const [name, tier, dpr] of RUNS) {
  if (Date.now() > DEADLINE) break;
  try {
    await drive(name, tier, dpr);
    console.log(name, JSON.stringify(results.at(-1).frames), JSON.stringify(results.at(-1).memory));
  } catch (e) {
    console.log(`${name} broke off: ${e.stack}`);
    fs.appendFileSync(path.join(out, 'broken.txt'), `${name}: ${e.stack}\n`);
  }
}
await close();
lab.close();
process.exit(0);
