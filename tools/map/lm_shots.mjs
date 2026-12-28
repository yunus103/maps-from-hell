// Fixed-camera screenshots of the running game (headless Chrome over CDP, no dependency):
//   node tools/map/lm_shots.mjs <shots.json> <outDir> [--only id,id] [--suffix _after] [--map DIR] [--atlas FILE]
//        [--query "dev&tier=high&q=0"] [--size 1600x900] [--port 5174] [--stats FILE] [--light night]
// shots.json: [{ id, car: [x, z], heading?, cam?: [x, y, z], look?: [x, y, z], fov?, cutscene?: anchorId, wait? }], game coordinates
// (Blender (x, y, z) = game (x, z, -y)). Without cam the game's own chase camera frames the car: heading is radians
// (0 = +Z) or [x, z] of a point the car faces. With cam the free camera is put there; the car stands at `car` (tiles
// stream around it). --map serves /map/besiktas/* from another folder (a try-out patch), --atlas the same for
// lm_atlas.webp. Two runs at a time, a third one waits.
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createServer } from 'node:net';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

const argv = process.argv.slice(2);
const opt = (name, def) => {
  const i = argv.indexOf(`--${name}`);
  return i < 0 ? def : argv.splice(i, 2)[1];
};
const only = opt('only', '')?.split(',').filter(Boolean);
const suffix = opt('suffix', '');
const mapDir = opt('map', null);
const atlas = opt('atlas', null);
const query = opt('query', 'dev&tier=high&q=0&noclip');
const [W, H] = opt('size', '1600x900').split('x').map(Number);
const port = opt('port', '5174');
const statsFile = opt('stats', null);
const light = opt('light', null); // a preset of src/lighting.ts: sunset, night
const [specFile, outDir] = argv;
const shots = JSON.parse(readFileSync(specFile, 'utf8')).filter((s) => !only.length || only.includes(s.id));
mkdirSync(outDir, { recursive: true });
// loadTileSet() only takes a manifest served as json; without it the game falls back to the monolithic city.glb
const TYPES = { json: 'application/json', glb: 'model/gltf-binary', webp: 'image/webp', png: 'image/png' };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const mutex = createServer();
for (let slot = 0; ; slot = 1 - slot) {
  const ok = await new Promise((r) => {
    mutex.once('error', () => r(false));
    mutex.listen(9555 + slot, '127.0.0.1', () => r(true));
  });
  if (ok) break;
  mutex.removeAllListeners();
  await sleep(1000);
}

const profile = mkdtempSync(join(tmpdir(), 'lmshots-'));
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, `--window-size=${W},${H}`, '--no-first-run',
  '--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio', '--force-device-scale-factor=1', 'about:blank',
], { stdio: 'ignore' });
let ws;
const errors = [];
try {
  let target;
  for (let i = 0; i < 160 && !target; i++) {
    await sleep(250);
    const portFile = join(profile, 'DevToolsActivePort'); // Chrome picks a free port and writes it here
    if (!existsSync(portFile)) continue;
    const devPort = readFileSync(portFile, 'utf8').split('\n')[0].trim();
    target = await fetch(`http://127.0.0.1:${devPort}/json`).then((r) => r.json()).then((l) => l.find((t) => t.type === 'page')).catch(() => null);
  }
  if (!target) throw new Error('headless Chrome did not start');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 0;
  const pending = new Map();
  const send = (method, params = {}) => new Promise((res, rej) => {
    pending.set(++id, { res, rej });
    ws.send(JSON.stringify({ id, method, params }));
  });
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.id) {
      const p = pending.get(d.id);
      pending.delete(d.id);
      if (d.error) p.rej(new Error(d.error.message));
      else p.res(d.result);
    } else if (d.method === 'Runtime.exceptionThrown') {
      errors.push(d.params.exceptionDetails.exception?.description ?? d.params.exceptionDetails.text);
    } else if (d.method === 'Runtime.consoleAPICalled' && d.params.type === 'error') {
      errors.push(d.params.args.map((a) => a.value ?? a.description).join(' '));
    } else if (d.method === 'Fetch.requestPaused') {
      const path = decodeURIComponent(new URL(d.params.request.url).pathname);
      const file = path.endsWith('/map/lm_atlas.webp') ? atlas : mapDir && join(resolve(mapDir), path.split('/map/besiktas/')[1] ?? '?');
      if (file && existsSync(file)) {
        send('Fetch.fulfillRequest', { requestId: d.params.requestId, responseCode: 200,
          responseHeaders: [{ name: 'Content-Type', value: TYPES[file.split('.').pop()] ?? 'application/octet-stream' }], body: readFileSync(file).toString('base64') });
      } else send('Fetch.continueRequest', { requestId: d.params.requestId });
    }
  };
  const js = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
    return r.result.value;
  };
  await send('Runtime.enable');
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  if (mapDir || atlas) await send('Fetch.enable', { patterns: [{ urlPattern: '*/map/besiktas/*' }, { urlPattern: '*/map/lm_atlas.webp' }] });
  await send('Page.navigate', { url: `http://localhost:${port}/?${query}` });
  for (let i = 0; ; i++) {
    await sleep(500);
    if (await js('!!(window.__mfh && window.__s6 && window.__mfh.car)').catch(() => false)) break;
    if (i > 240) throw new Error('the game did not start');
  }
  await sleep(4000);
  if (!(await js('!!window.__stream'))) throw new Error('the map tiles are not streaming (fallback city)');
  // Only the 3D canvas: the HUD, dev panel and menus go.
  await js(`(() => { const s = document.createElement('style'); s.id = 'lmshots';
    s.textContent = 'body *:not(canvas):not(:has(canvas)) { visibility: hidden !important }'; document.head.append(s);
    window.__free = false;
    window.__setFree = (v) => { if (v !== window.__free) { dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyC' })); window.__free = v; } }; })()`);
  if (light) await js(`window.__mfh.lighting.setPreset(${JSON.stringify(light)})`);
  const stats = [];
  let last = '';
  for (const s of shots) {
    const near = String(s.car) === last; // same place as the shot before: nothing left to stream
    last = String(s.car);
    const h = Array.isArray(s.heading) ? Math.atan2(s.heading[0] - s.car[0], s.heading[1] - s.car[1]) : s.heading;
    if (!near) { // the tiles around a far spot stream in first: a car placed on nothing falls to the sea bed
      await js(`__setFree(false); window.__s6.teleport(${s.car[0]}, ${s.car[1]})`);
      await sleep(1500);
    }
    const place = () => js(`(() => { const m = window.__mfh, c = ${JSON.stringify(s.car)};
      __setFree(false); window.__s6.teleport(c[0], c[1]);
      ${h == null ? '' : `m.car.place(c[0], c[1], ${h}); m.car.syncVisual(1);`}
      const p = m.car.model.group.position; return [p.x, p.y, p.z]; })()`);
    let at = await place();
    for (let i = 0; i < 20 && at[1] < -3; i++) { // no ground under it yet
      await sleep(1000);
      at = await place();
    }
    await sleep(s.wait ?? (near ? 900 : 1500));
    if (s.cutscene) {
      await js(`window.__s6.cutscene('spot', ${JSON.stringify(s.cutscene)})`);
      await sleep(s.wait ?? 3500);
    }
    if (s.cam) {
      await js(`(() => { const m = window.__mfh; __setFree(true); m.camera.position.set(${s.cam}); m.controls.target.set(${s.look});
        if (window.__fov === undefined) window.__fov = m.camera.fov;
        m.camera.fov = ${s.fov ?? 50}; m.camera.updateProjectionMatrix(); m.controls.update(); })()`);
      await sleep(900);
    }
    const info = await js(`(() => { const r = window.__mfh.renderer.info.render; return { calls: r.calls, tris: r.triangles }; })()`);
    const { data } = await send('Page.captureScreenshot', { format: 'jpeg', quality: 88 });
    writeFileSync(join(outDir, `${s.id}${suffix}.jpg`), Buffer.from(data, 'base64'));
    stats.push({ id: s.id, ...info, at: at.map((v) => +v.toFixed(1)) });
    console.log(s.id, JSON.stringify(info), 'car', at.map((v) => v.toFixed(1)).join(' '));
    if (s.cam) await js('(() => { const m = window.__mfh; m.camera.fov = window.__fov; m.camera.updateProjectionMatrix(); __setFree(false); })()');
    if (s.cutscene) await js(`dispatchEvent(new KeyboardEvent('keydown', { code: 'Enter' }))`);
  }
  if (statsFile) writeFileSync(statsFile, JSON.stringify(stats, null, 1));
  console.log(errors.length ? `CONSOLE ERRORS ${errors.length}:\n${[...new Set(errors)].slice(0, 12).join('\n')}` : 'no console errors');
} finally {
  ws?.close();
  if (chrome.kill()) await once(chrome, 'exit');
  // Chrome's child processes let go of the profile a little after the exit, so locked files are tried again.
  try { rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }); } catch (e) { console.warn(`Chrome profile left behind: ${profile} (${e.code})`); }
  mutex.close();
}
process.exit(0);
