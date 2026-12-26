// node layout.mjs <dist> <out> sim <udid> | chrome <playwright dir>
// Turns the phone at every bad moment, records what the page measured and judges whether the picture fits the screen.
import fs from 'node:fs';
import path from 'node:path';
import { sleep, startLab } from './lab.mjs';
import { chromePhone, simulatorPhone } from './phone.mjs';

const [, , dist, out, kind, target] = process.argv;
const PORT = 8123, BASE = `http://localhost:${PORT}`;
const SETTLE = 3000; // ms after the last change before anything is recorded
const HOLD = /rapier_wasm/; // the game waits for this file after it made its canvas, before it reads the size again
const DEADLINE = Date.now() + 12 * 60000;
const OFF = 0.01; // how far two aspects may be apart
const TILT = 4; // px: the corners of a card that hangs at a slant may reach this far into the notch's strip

const lab = startLab({ dist, port: PORT, out });
const phone = kind === 'sim' ? await simulatorPhone(target, lab.note) : await chromePhone(target, [440, 956]);
const results = [], notes = [];
const note = (text) => { notes.push(text); console.log(`   ${text}`); };

// ---- judging ----
const off = (a, b) => Math.abs(a / b - 1);
const aspect = ([w, h]) => w / h;
const show = (x) => Math.round(x * 1000) / 1000;

function judge(s, upright) {
  const fails = [], warns = [];
  const { canvas: c, inner: [W, H], visual: [vw, vh, vx, vy, scale], safe: [st, sr, sb, sl] } = s;
  if (!c) return { fails: ['no canvas'], warns };
  if (W > H === upright) fails.push(`the page is ${W}x${H}, the phone is ${upright ? 'upright' : 'on its side'}`);
  const layout = aspect(c.client);
  if (off(aspect(c.buffer), layout) > OFF) fails.push(`stretched: buffer ${c.buffer.join('x')} (${show(aspect(c.buffer))}) on a canvas of ${c.client.join('x')} (${show(layout)})`);
  if (s.cameraAspect && off(s.cameraAspect, layout) > OFF) fails.push(`camera aspect ${show(s.cameraAspect)}, canvas ${show(layout)}`);
  if (s.pixelRatio) {
    const want = c.client.map((v) => v * s.pixelRatio);
    if (c.buffer.some((v, i) => v < want[i] - 1.5)) fails.push(`buffer ${c.buffer.join('x')} is smaller than ${want.map(Math.round).join('x')} (pixel ratio ${show(s.pixelRatio)})`);
  }
  if (s.target && s.target.some((v, i) => Math.abs(v - c.buffer[i]) > 1.5)) fails.push(`post target ${s.target.join('x')}, buffer ${c.buffer.join('x')}`);
  if (c.box[0] > 1 || c.box[1] > vy + 1 || c.box[2] < W - 1 || c.box[3] < vy + vh - 1) fails.push(`the canvas box ${c.box} leaves part of ${W}x${H} empty`);
  if (s.scroll[0] || s.scroll[1]) fails.push(`the page is scrolled by ${s.scroll}`);
  if (Math.abs(scale - 1) > 0.01) fails.push(`zoomed ${scale}x`);
  if (s.lost) fails.push('WebGL context lost');
  if (s.glError) fails.push(`WebGL error 0x${s.glError.toString(16)}`);
  const seen = new Set();
  for (const { name, box: [l, t, r, b] } of s.parts) {
    const where = [];
    if (l < vx - 1 || t < vy - 1 || r > vx + vw + 1 || b > vy + vh + 1) where.push('outside the visible box');
    else if (l < sl - TILT || r > W - sr + TILT || t < st - TILT) where.push('under the notch or status bar');
    else if (b > H - sb + 1) { warns.push(`${name} [${l},${t},${r},${b}] on the home bar`); continue; }
    if (!where.length || seen.has(name)) continue;
    seen.add(name);
    fails.push(`${name} [${l},${t},${r},${b}] ${where[0]}`);
  }
  return { fails, warns };
}

async function record(name, { upright = false } = {}) {
  await sleep(SETTLE);
  const before = lab.problems.length;
  let snap, verdict;
  try {
    snap = await lab.run('__lab.snapshot()', 20000);
    verdict = judge(snap, upright);
  } catch (e) {
    verdict = { fails: [`no record: ${e.message}`], warns: [] };
  }
  await phone.shot(path.join(out, `${name}.jpg`)).catch((e) => note(`no screenshot of ${name}: ${e.message}`));
  results.push({ name, ...verdict, problems: before, snap });
  console.log(`${verdict.fails.length ? 'FAIL' : 'pass'} ${name}  ${verdict.fails.join(' | ')}`);
  save();
}

// ---- steps ----
const url = (name) => `${BASE}/?dev&tier=medium&case=${name}`;
async function turn(to) {
  await phone.turn(to);
  const wide = to !== 'portrait';
  await lab.until(`innerWidth > innerHeight === ${wide}`, 6000).catch(() => note(`the page did not turn (${to})`));
}
const booted = () => lab.until(`window.__mfh && !document.getElementById('boot') && __mfh.renderer.info.programs.length > 0`, 90000, 400)
  .then(() => lab.run(`dispatchEvent(new KeyboardEvent('keydown', { code: 'F3' }))`)); // the developer panels go
const start = (name, held) => {
  if (held) lab.hold(HOLD);
  return lab.goto(url(name));
};
async function title() {
  await lab.run(`document.querySelector('.gate')?.click()`);
  await lab.until(`!document.querySelector('.gate') && __mfh.game.shift.state.phase === 'title'`, 15000);
}
async function drive(onBoard) {
  const phase = '__mfh.game.shift.state.phase';
  await lab.run(`__mfh.game.shift.startShift()`);
  await lab.until(`${phase} === 'city'`, 15000);
  await lab.run(`__mfh.game.shift.pickCity('istanbul')`);
  await lab.until(`${phase} === 'board' && __mfh.game.shift.state.offers.length > 0`, 20000);
  await onBoard?.();
  await lab.run(`__mfh.game.shift.pickOffer(0)`);
  await lab.until(`${phase} === 'driving' && document.documentElement.classList.contains('is-driving') && !__mfh.game.cutscene.active()`, 40000);
}
const waitCanvas = () => lab.until(`!!document.querySelector('.game-canvas')`, 30000, 50);

async function group(name, f) {
  if (process.env.ONLY && !new RegExp(process.env.ONLY).test(name)) return;
  if (Date.now() > DEADLINE) return note(`${name}: skipped, out of time`);
  console.log(`-- ${name} (${Math.round((Date.now() - started) / 1000)} s)`);
  try {
    await f();
  } catch (e) {
    note(`${name}: broke off: ${e.message}`);
    await phone.shot(path.join(out, `broken-${name}.jpg`)).catch(() => {});
    lab.release();
  }
}

function save() {
  const expected = new Set(lab.loads.map((l) => l.case));
  const reloads = lab.loads.length - expected.size;
  fs.writeFileSync(path.join(out, 'layout.json'), JSON.stringify({ results, notes, problems: lab.problems, loads: lab.loads }, null, 1));
  const lines = results.map((r) => `| ${r.fails.length ? '**FAIL**' : 'pass'} | ${r.name} | ${r.snap ? `${r.snap.canvas?.client.join('x')} | ${r.snap.canvas?.buffer.join('x')} | ${show(r.snap.pixelRatio ?? 0)} | ${show(r.snap.cameraAspect ?? 0)} | ${r.snap.phase}` : '| | | '} | ${r.fails.slice(0, 6).join('<br>')} |`);
  fs.writeFileSync(path.join(out, 'layout.md'), [
    `| | case | canvas | buffer | pixel ratio | camera | phase | why |`, `|---|---|---|---|---|---|---|---|`, ...lines, '',
    `Page loads ${lab.loads.length} for ${expected.size} cases (${reloads} unexpected). Errors reported by the page: ${lab.problems.length}.`,
    ...[...new Set(lab.problems.map((p) => `- ${p.case}: ${p.kind}: ${p.text.slice(0, 200)}`))].slice(0, 20), ...notes.map((n) => `- note: ${n}`), '',
  ].join('\n'));
}

// ---- the cases ----
const started = Date.now();
await phone.turn('portrait');
await phone.open(`${BASE}/__blank`);
await lab.nextLoad(0, 90000);

await group('loading-turn', async () => {
  await start('loading-turn', true);
  await waitCanvas();
  await turn('left');
  await sleep(1000);
  lab.release();
  await booted();
  await record('loading-turn-gate');
  await title();
  await record('loading-turn-title');
  await drive();
  await record('loading-turn-drive');
});

await group('landscape', async () => {
  await turn('left');
  await start('landscape');
  await booted();
  await record('landscape-gate');
  await title();
  await record('landscape-title');
  await drive(() => record('landscape-board'));
  await record('landscape-drive');
});

await group('drive-turn', async () => {
  await turn('portrait');
  await record('drive-upright', { upright: true });
  await turn('left');
  await record('drive-turned-back');
  await lab.run(`__mfh.game.shift.setPaused(false)`);
  await record('drive-resumed');
  await turn('right');
  await record('drive-other-side');
});

await group('drive-home', async () => {
  await turn('left');
  await phone.home();
  await sleep(3000);
  await phone.back();
  await record('home-and-back');
  await phone.home();
  await sleep(1500);
  await phone.turn('portrait');
  await sleep(1500);
  await phone.back();
  await record('home-turn-back', { upright: true });
  await turn('left');
  await record('home-turn-back-turned');
});

await group('loading-two-turns', async () => {
  await turn('left');
  await start('loading-two-turns', true);
  await waitCanvas();
  await phone.turn('portrait');
  await phone.turn('left');
  await sleep(1000);
  lab.release();
  await booted();
  await record('loading-two-turns-gate');
  await title();
  await record('loading-two-turns-title');
});

await group('loading-to-upright', async () => {
  await turn('left');
  await start('loading-to-upright', true);
  await waitCanvas();
  await turn('portrait');
  await sleep(1000);
  lab.release();
  await booted();
  await record('loading-to-upright-gate', { upright: true });
  await title();
  await record('loading-to-upright-title', { upright: true });
  await turn('left');
  await record('title-turned');
  await turn('portrait');
  await record('title-turned-upright', { upright: true });
});

if (phone.hands) await group('bars', async () => {
  await turn('left');
  await start('bars');
  await booted();
  await title();
  await drive();
  await phone.order(`tree safari ${path.resolve(out)}/tree-safari.txt`, 40000);
  // The keyboard comes up for the address and goes again.
  note(`address: ${await phone.order('tap safari address', 25000)}`);
  await sleep(2000);
  await phone.shot(path.join(out, 'bars-address-open.jpg'));
  await phone.order(`tree safari ${path.resolve(out)}/tree-address.txt`, 40000);
  note(`cancel: ${await phone.order('tap safari cancel', 25000)}`);
  await record('bars-address-closed');
  // The page menu's Hide Toolbar, then the bar back.
  note(`page menu: ${await phone.order('tap safari pagemenu', 25000)}`);
  await sleep(1500);
  await phone.shot(path.join(out, 'bars-menu.jpg'));
  await phone.order(`tree safari ${path.resolve(out)}/tree-menu.txt`, 40000);
  note(`hide toolbar: ${await phone.order('tap safari hidetoolbar', 25000)}`);
  await record('bars-hidden');
  await turn('portrait');
  await turn('left');
  await record('bars-hidden-turned');
});

save();
await phone.close?.();
lab.close();
const failed = results.filter((r) => r.fails.length).length;
console.log(`${results.length - failed} pass, ${failed} fail, ${Math.round((Date.now() - started) / 1000)} s`);
process.exit(0);
