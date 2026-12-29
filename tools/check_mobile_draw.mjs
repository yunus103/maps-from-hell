// Touch-profile regression test. Run after npm run build with Playwright on NODE_PATH.
// Optionally measure intro=lie into the catch, then hold the tutorial start camera.
import { createRequire } from 'node:module';
import assert from 'node:assert/strict';
import { preview } from 'vite';

const { chromium } = createRequire(import.meta.url)('playwright');
const server = await preview({ preview: { host: '127.0.0.1', port: 0, open: false } });
const root = 'http://127.0.0.1:' + server.httpServer.address().port + '/';
const browser = await chromium.launch({ channel: 'chrome' });
try {
  const p = await browser.newPage({ viewport: { width: 856, height: 384 }, hasTouch: true, deviceScaleFactor: 1.875 });
  const errors = [];
  p.on('pageerror', e => errors.push(e.message));
  p.on('console', m => { if (/WebGL: INVALID_|GL_INVALID_|Shader Error|VALIDATE_STATUS|direct: .*changed/.test(m.text())) errors.push(m.text()); });
  await p.route('**/*', r => r.request().url().startsWith(root) ? r.continue() : r.abort());
  await p.addInitScript(() => {
    localStorage.setItem('mfh.lang', 'tr');
    // The screen guide would hold the drive.
    localStorage.setItem('mfh.guide.v1', '["phone","title","update","cards","board","drive","week"]');
    localStorage.setItem('mfh.settings', JSON.stringify({ graphics: 'low', muteAll: true }));
  });
  p.setDefaultTimeout(60000);
  const options = new URLSearchParams(process.argv[2] ?? '');
  const tier = options.get('tier') ?? 'low';
  const moving = options.get('intro') === 'lie';
  if (!options.has('pr')) options.set('pr', '1.25');
  await p.goto(root + '?mobile&dev&perf&ftue&tier=' + tier + '&' + options, { waitUntil: 'domcontentloaded' });
  await p.waitForFunction(() => document.querySelector('.gate') && !document.querySelector('#boot'));
  await p.keyboard.press('F3');
  await p.locator('.gate').click({ force: true });
  if (moving) {
    await p.waitForFunction(() => document.querySelector('.intro') && !document.querySelector('.intro-cover.on'));
    await p.evaluate(() => window.__perf.start());
    await p.waitForTimeout(6000);
    const result = await p.evaluate(() => {
      const { gpuMs, renderSubmitMs, tris, calls, canvas } = window.__perf.stop();
      const gl = window.__mfh.renderer.getContext();
      return { canvas, gpuMs, renderSubmitMs, tris, calls, samples: gl.getParameter(gl.SAMPLES), glError: gl.getError() };
    });
    console.log(tier, result);
    assert.equal(result.glError, 0);
    assert(result.tris.p50 > 0);
    if (process.argv[3]) await p.screenshot({ path: process.argv[3] });
    await p.keyboard.press('Escape');
  }
  await p.waitForFunction(() => window.__mfh.game.shift.state.phase === 'ftue');
  await p.waitForTimeout(3200);
  const info = await p.evaluate(async () => {
    const { renderer, camera, car, lighting } = window.__mfh;
    const gl = renderer.getContext();
    const frame = () => new Promise(requestAnimationFrame);
    const stats = {};
    const draw = renderer.renderBufferDirect;
    renderer.renderBufferDirect = function (...args) {
      const before = renderer.info.render.triangles;
      draw.apply(this, args);
      const tris = renderer.info.render.triangles - before;
      if (!tris) return;
      const obj = args[4];
      const key = (args[0] === camera ? 'view ' : 'shadow ') + (obj.name || obj.parent?.name || obj.type);
      stats[key] = (stats[key] || 0) + tris;
    };
    for (let i = 0; !Object.keys(stats).length && i < 20; i++) await frame();
    renderer.renderBufferDirect = draw;
    window.__perf.start();
    for (let i = 0; i < 420; i++) await frame();
    const { gpuMs, renderSubmitMs, tris, calls, canvas } = window.__perf.stop();

    // Force the sun to jump far enough for a complete cache refresh in one frame.
    // Count city material submissions, independent of the number of sub-draws.
    async function jump(t) {
      const follow = lighting.follow;
      const changed = window.__shadowCache.statics;
      let passes = 0, triangles = 0, idBytes = 0, fullBytes = 0;
      lighting.follow = (...args) => { lighting.setTimeOfDay(t); follow(...args); };
      renderer.renderBufferDirect = function (...args) {
        const before = renderer.info.render.triangles;
        draw.apply(this, args);
        const obj = args[4];
        if (args[0] !== camera && obj.name.startsWith('city-') && before < renderer.info.render.triangles) {
          passes++;
          triangles += renderer.info.render.triangles - before;
          idBytes += obj._indirectTexture.image.data.byteLength;
          fullBytes += Math.ceil(Math.sqrt(obj.maxInstanceCount)) ** 2 * 8;
        }
      };
      try {
        for (let i = 0; i < 20 && window.__shadowCache.statics === changed; i++) await frame();
        return { passes, triangles, idBytes, fullBytes };
      } finally {
        renderer.renderBufferDirect = draw;
        lighting.follow = follow;
      }
    }
    const cuts = window.__shadowCache ? [await jump(.8), await jump(.1)] : [];
    return {
      cuts, canvas, samples: gl.getParameter(gl.SAMPLES), pos: car.model.group.position.toArray(),
      stats: Object.entries(stats).sort((a,b) => b[1] - a[1]).slice(0, 12),
      gpuMs, renderSubmitMs, tris, calls, glError: gl.getError(),
    };
  });
  console.log(info);
  assert.equal(info.glError, 0);
  const ratio = Number(options.get('pr'));
  assert.equal(info.canvas.split(' ')[0], Math.floor(856 * ratio) + 'x' + Math.floor(384 * ratio));
  assert(info.tris.p50 > 0 && info.stats.length > 0);
  if (tier === 'low' || tier === 'ultra') {
    if (options.get('aa') === '0') assert.equal(info.samples, 0);
    else assert(info.samples > 0, 'expected canvas MSAA on the Chrome test host');
  }
  const cache = tier !== 'ultra' && options.get('shadowcache') !== '0' && !(tier === 'low' && options.get('sunshadow') === '0');
  assert.equal(info.cuts.length, cache ? 2 : 0);
  for (const cut of info.cuts) {
    assert(cut.passes > 0 && cut.triangles > 0);
    assert(cut.idBytes <= cut.fullBytes);
  }
  if (process.argv[3] && !moving) await p.screenshot({ path: process.argv[3] });
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
  await server.close();
}
