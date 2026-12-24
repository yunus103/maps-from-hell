// After npm run build. Real intro cuts on a touch profile, with the local production bundle only.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { preview } from 'vite';

const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch({ channel: 'chrome' });
const server = await preview({ preview: { host: '127.0.0.1', port: 0, open: false } });
const root = 'http://127.0.0.1:' + server.httpServer.address().port + '/';
try {
  const p = await browser.newPage({ viewport: { width: 856, height: 384 }, hasTouch: true, deviceScaleFactor: 1.875 });
  const errors = [];
  p.on('pageerror', e => errors.push(e.message));
  p.on('console', m => { if (/WebGL: INVALID_|GL_INVALID_|intro failed|tiles: .*failed/.test(m.text())) errors.push(m.text()); });
  await p.route('**/*', r => r.request().url().startsWith(root) ? r.continue() : r.abort());
  await p.addInitScript(() => {
    localStorage.setItem('mfh.lang', 'tr');
    localStorage.setItem('mfh.settings', JSON.stringify({ graphics: 'low', muteAll: true }));
  });
  const tier = process.argv.includes('--ultra') ? 'ultra' : 'low';
  await p.goto(root + '?mobile&dev&tier=' + tier + '&pr=1.25&fps=detail', { waitUntil: 'domcontentloaded' });
  await p.waitForFunction(() => document.querySelector('.gate') && !document.querySelector('#boot'), null, { timeout: 60000 });
  await p.keyboard.press('F3');
  if (process.argv.includes('--cpu4')) {
    const cdp = await p.context().newCDPSession(p);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
  }
  await p.evaluate(() => {
    const s = window.__stream;
    const { car, scene, post } = window.__mfh;
    const cuts = window.cuts = [];
    const place = car.place.bind(car);
    let last = 0;
    car.place = (x, z, heading) => {
      const now = performance.now();
      cuts.push({ t: Math.round(now), x: Math.round(x), z: Math.round(z), forced: s.emergency - last, colliders: s.colliders });
      last = s.emergency;
      return place(x, z, heading);
    };
    const samples = window.samples = [];
    // Split long intervals into scene preparation and total draw submission.
    // The latter includes the former and any time waiting for the driver.
    let prepareMs = 0, drawMs = 0;
    const prepare = scene.onBeforeRender;
    scene.onBeforeRender = function (...args) {
      const start = performance.now();
      prepare.apply(this, args);
      prepareMs += performance.now() - start;
    };
    const render = post.render;
    post.render = function (dt) {
      const start = performance.now();
      render.call(this, dt);
      drawMs += performance.now() - start;
    };
    window.longFrames = [];
    if (PerformanceObserver.supportedEntryTypes.includes('long-animation-frame')) {
      new PerformanceObserver(list => {
        for (const e of list.getEntries()) {
          if (e.duration < 90 || !cuts.length) continue;
          window.longFrames.push([Math.round(e.startTime), Math.round(e.duration),
            Math.round(e.scripts.reduce((sum, script) => sum + script.duration, 0)),
            document.querySelector('.screens')?.dataset.phase]);
        }
      }).observe({ type: 'long-animation-frame' });
    }
    let prev = 0;
    function sample(t) {
      if (prev && cuts.length) samples.push([Math.round(t - prev), s.ms, s.colliderOps, Math.round(t), cuts.length,
        Math.round(prepareMs), Math.round(drawMs)]);
      prepareMs = drawMs = 0;
      prev = t;
      requestAnimationFrame(sample);
    }
    requestAnimationFrame(sample);
  });
  await p.locator('.gate').click({ force: true });
  await p.waitForFunction(() => document.querySelector('.intro') && !document.querySelector('.intro-cover.on'), null, { timeout: 60000 });
  const visible = await p.evaluate(() => performance.now());
  await p.waitForFunction(() => window.cuts.length >= 10, null, { timeout: 85000 });
  const out = await p.evaluate(visible => {
    const s = window.__stream;
    const peak = i => Math.max(...window.samples.map(a => a[i]));
    return { cuts: window.cuts, forced: s.emergency, maxFrame: peak(0), visible, over100: window.samples.filter(a => a[0] > 100).slice(0, 12),
      longFrames: window.longFrames.slice(0, 12), maxStream: peak(1), maxOps: peak(2), maxPrepare: peak(5), maxDraw: peak(6),
      slowest: s.slowest, gl: window.__mfh.renderer.getContext().getError() };
  }, visible);
  console.log(out);
  assert.equal(out.gl, 0);
  assert.deepEqual(out.cuts.slice(0, 10).map(c => [c.x, c.z]), [
    [90, -169], [10, -181], [2, -227], [-54, -80], [39, -125],
    [25, -155], [28, -166], [-119, -232], [-20, -183], [32, -125],
  ], 'Turkish intro routes changed');
  assert.equal(out.forced - out.cuts[0].forced, 0, 'emergency work after the initial placement');
  await p.keyboard.press('Escape');
  await p.waitForFunction(() => window.__mfh.game.shift.state.phase === 'ftue' && !document.querySelector('.intro-cover.on'));
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
  await server.close();
}
