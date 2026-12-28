// Same-camera captures and draw stats of the running dev server in headless Chrome.
// node tools/map/pilot/shots.mjs <views.json> <outDir> <suffix> [query] [--only=1,3] [--size=1376x768] [--stats]
// views.json: [{ "name", "cam": [x,y,z], "look": [x,y,z], "fov"?, "light"?: preset, "car"?: [x,z,heading], "chase"?: true }]
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtempSync, readFileSync, writeFileSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const args = process.argv.slice(2);
const opt = Object.fromEntries(args.filter((a) => a.startsWith('--')).map((a) => a.slice(2).split('=')));
const [viewsFile, outDir, suffix, query = ''] = args.filter((a) => !a.startsWith('--'));
const [W, H] = (opt.size ?? '1376x768').split('x').map(Number);
const origin = opt.origin ?? 'http://localhost:5175';
let views = JSON.parse(readFileSync(viewsFile, 'utf8'));
if (opt.only) views = views.filter((v) => opt.only.split(',').includes(v.name));
mkdirSync(outDir, { recursive: true });
const profile = mkdtempSync(join(tmpdir(), 'pilot-chrome-'));
const port = 9300 + Math.floor(Math.random() * 500);
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, `--window-size=${W},${H}`,
  '--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--mute-audio', '--no-first-run', '--hide-scrollbars', 'about:blank',
], { stdio: 'ignore' });
process.on('SIGTERM', () => (chrome.kill(), process.exit(1)));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let target;
for (let i = 0; i < 60 && !target; i++) {
  await sleep(250);
  target = await fetch(`http://127.0.0.1:${port}/json`).then((r) => r.json()).then((l) => l.find((t) => t.type === 'page')).catch(() => null);
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0;
const pending = new Map();
const problems = [];
const requests = [];
ws.onmessage = (e) => {
  const m = JSON.parse(e.data);
  if (m.id) return void (pending.get(m.id)?.(m), pending.delete(m.id));
  if (m.method === 'Runtime.exceptionThrown') problems.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
  if (m.method === 'Runtime.consoleAPICalled' && ['error', 'warning'].includes(m.params.type)) problems.push(`${m.params.type}: ${m.params.args.map((a) => a.value ?? a.description).join(' ').slice(0, 300)}`);
  if (m.method === 'Network.requestWillBeSent') requests.push(m.params.request.url);
};
const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const run = async (expression) => {
  const { result } = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (result?.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description ?? 'eval failed');
  return result?.result?.value;
};
try {
  await send('Runtime.enable');
  await send('Network.enable');
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await send('Page.addScriptToEvaluateOnNewDocument', { source: "localStorage.setItem('mfh.settings', JSON.stringify({...JSON.parse(localStorage.getItem('mfh.settings')||'{}'), graphics:'high'}))" });
  await send('Page.navigate', { url: `${origin}/?dev&perf&noclip&traffic=0&peds=0&tier=${opt.tier ?? 'high'}&q=0${query}` });
  for (let i = 0; i < 240 && !(await run('!!window.__mfh && !!window.__mfh.game && !!window.__s6').catch(() => false)); i++) await sleep(500);
  await sleep(1500);
  const first = views[0];
  const at = (v) => v.car ?? [v.cam[0], v.cam[2], 0];
  const info = [];
  let started = false;
  for (const v of views) {
    const [cx, cz, h] = at(v);
    if (!started) {
      await run(`(async()=>{const m=__mfh; m.game.shift.startFree({x:${cx},z:${cz},heading:${h}});})()`);
      started = true;
      await sleep(1500);
      await run(`(()=>{const s=document.createElement('style');s.textContent='body>*:not(canvas.game-canvas){visibility:hidden!important} body>* *{visibility:hidden!important}';document.head.append(s)})()`);
    }
    await run(`(()=>{const m=__mfh; m.car.place(${cx},${cz},${h}); m.car.syncVisual(1); m.lighting.setPreset('${v.light ?? 'day'}');})()`);
    if (v.chase) {
      await run(`if(__mfh.controls.enabled) dispatchEvent(new KeyboardEvent('keydown',{code:'KeyC'}))`);
    } else {
      await run(`(()=>{const m=__mfh; if(!m.controls.enabled) dispatchEvent(new KeyboardEvent('keydown',{code:'KeyC'}));
        m.car.model.group.visible=${!!v.showCar}; m.camera.position.set(${v.cam}); m.controls.enableDamping=false; m.controls.target.set(${v.look}); m.camera.fov=${v.fov ?? 60}; m.camera.updateProjectionMatrix();})()`);
    }
    if (v.chase) await run('__mfh.car.model.group.visible=true');
    await sleep(v === first ? 6500 : 1800);
    if (!v.chase) await run(`(()=>{const m=__mfh; m.camera.fov=${v.fov ?? 60}; m.camera.updateProjectionMatrix();})()`);
    await sleep(700);
    const stat = await run(`(async()=>{const r=__mfh.renderer.info.render;const a=[];for(let i=0;i<20;i++){await new Promise(requestAnimationFrame);a.push([r.calls,r.triangles])}a.sort((p,q)=>p[1]-q[1]);return a[10]})()`);
    info.push({ view: v.name, calls: stat[0], triangles: Math.round(stat[1]) });
    const shot = await send('Page.captureScreenshot', { format: 'jpeg', quality: 92 });
    writeFileSync(join(outDir, `${v.name}_${suffix}.jpg`), Buffer.from(shot.result.data, 'base64'));
  }
  if (opt.eval) console.log('eval', JSON.stringify(await run(readFileSync(opt.eval, 'utf8'))));
  console.table(info);
  if ('stats' in opt) writeFileSync(join(outDir, `stats_${suffix}.json`), JSON.stringify(info, null, 1));
  console.log('pilot requests:', requests.filter((u) => u.includes('/pilot/')));
  console.log('problems:', [...new Set(problems)].slice(0, 12));
} finally {
  ws.close();
  if (chrome.kill()) await once(chrome, 'exit');
  // Chrome's child processes let go of the profile a little after the exit, so locked files are tried again.
  try { rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }); } catch (e) { console.warn(`Chrome profile left behind: ${profile} (${e.code})`); }
}
