// After npm run build, with Playwright available locally or through NODE_PATH.
// Exercise real WebGL loss and navigation failures on the production bundle, locally only.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { preview } from 'vite';

const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch({ channel: 'chrome' });
const server = await preview({ preview: { host: '127.0.0.1', port: 0, open: false } });
const root = 'http://127.0.0.1:' + server.httpServer.address().port + '/';
const url = root + '?mobile&dev&tier=low';
const errors = [];
async function page(setup = false) {
  const p = await browser.newPage({ viewport: { width: 844, height: 390 }, hasTouch: true, deviceScaleFactor: 2 });
  p.setDefaultTimeout(20000);
  await p.addInitScript((setup) => {
    localStorage.setItem('mfh.lang', 'tr');
    if (!setup) localStorage.setItem('mfh.settings', JSON.stringify({ graphics: 'low', muteAll: true }));
  }, setup);
  await p.route('**/*', r => r.request().url().startsWith(root) ? r.continue() : r.abort());
  p.on('pageerror', e => errors.push(e.message));
  p.on('console', m => {
    if (/WebGL: INVALID_|GL_INVALID_/.test(m.text())) errors.push(m.text());
  });
  return p;
}

async function boot() {
  const p = await page(true);
  let navigations = 0, fail = true;
  p.on('request', r => { if (r.isNavigationRequest()) navigations++; });
  await p.route('**/assets/index-*.js', r => fail ? r.abort() : r.fallback());
  await p.goto(url, { waitUntil: 'domcontentloaded' });
  const retry = p.locator('#boot button');
  await retry.waitFor();
  await p.context().setOffline(true);
  await retry.click();
  assert.match(await retry.innerText(), /Bağlantı/);
  assert.equal(navigations, 1);
  await p.context().setOffline(false);
  fail = false;
  await p.route(url, r => r.request().resourceType() === 'fetch'
    ? r.fulfill({ status: 200, contentType: 'text/html', body: '<html>Sign in</html>' })
    : r.fallback());
  await retry.click();
  await p.waitForSelector('#boot button:enabled');
  assert.equal(navigations, 1);
  await p.unroute(url);
  await retry.click();
  await p.locator('.setup-go').waitFor({ timeout: 60000 });
  assert.equal(navigations, 2);
  await p.waitForFunction(() => document.querySelector('.gate') && !document.querySelector('#boot'), null, { timeout: 60000 });
  await p.locator('.gate').click({ force: true });
  await p.keyboard.press('F3');
  await p.locator('.setup-panel .go-opt[value="medium"]').click();
  await p.context().setOffline(true);
  await p.locator('.setup-go').click();
  assert.match(await p.locator('.setup-panel .scr-sub').innerText(), /ulaşılamadı/);
  assert.equal(navigations, 2);
  await p.context().setOffline(false);
  await p.locator('.setup-panel .go-opt[value="low"]').click();
  await p.locator('.setup-go').click();
  await p.locator('.setup-go').waitFor({ state: 'detached' });
  assert.equal(navigations, 2);
  await p.close();
  console.log('Missing bundle, offline retry, captive portal, online retry and graphics setup passed');
}

async function phoneMeter(mode, pr, hideTimer) {
  const p = await page();
  await p.addInitScript(hide => {
    const proto = WebGL2RenderingContext.prototype;
    const get = proto.getExtension;
    const begin = proto.beginQuery;
    window.samples = 0;
    proto.getExtension = function(name) {
      if (hide && name === 'EXT_disjoint_timer_query_webgl2') return null;
      return get.call(this, name);
    };
    proto.beginQuery = function(...args) {
      window.samples++;
      return begin.apply(this, args);
    };
  }, hideTimer);
  await p.goto(root + '?tier=low&intro=trust&fps=' + mode + '&pr=' + pr, { waitUntil: 'domcontentloaded' });
  await p.waitForFunction(() => document.querySelector('.gate') && !document.querySelector('#boot'), null, { timeout: 60000 });
  await p.locator('.gate').click({ force: true });
  const meter = p.locator('body > div').filter({ hasText: /FPS\s+p95/ });
  await meter.waitFor();
  const readout = await meter.textContent();
  console.log('Mobile meter', readout);
  assert.ok(readout.includes(Math.floor(844 * pr) + '×' + Math.floor(390 * pr)));
  assert.doesNotMatch(readout, /NaN|Infinity|undefined/);
  const samples = await p.evaluate(() => window.samples);
  if (mode === 'detail') {
    assert.match(readout, /Ana [\d.]+ +Fiz [\d.]+ .*Çiz [\d.]+ +GPU (—|[\d.]+)/);
    assert.match(readout, /Max trust \d+ms +Fiz \d+ +Çiz \d+ +Yer \d+/);
    if (hideTimer) assert.match(readout, /GPU —/);
    const box = await meter.boundingBox();
    assert.ok(box.x >= 0 && box.x + box.width <= 844);
  } else assert.doesNotMatch(readout, /Ana |GPU /);
  if (hideTimer || mode !== 'detail') assert.equal(samples, 0);
  await p.close();
}

async function graphics(url) {
  const p = await page();
  let navigations = 0;
  p.on('request', r => { if (r.isNavigationRequest()) navigations++; });
  await p.goto(url, { waitUntil: 'domcontentloaded' });
  await p.waitForFunction(() => document.querySelector('.gate') && !document.querySelector('#boot'), null, { timeout: 60000 });
  await p.locator('.gate').click({ force: true });
  await p.waitForFunction(() => document.querySelector('.intro') && !document.querySelector('.intro-cover.on'));
  await p.waitForTimeout(1200);
  const panel = p.locator('#graphics-recovery');
  const lose = async () => {
    await p.evaluate(() => {
      window.loss = window.__mfh.renderer.getContext().getExtension('WEBGL_lose_context');
      window.loss.loseContext();
    });
    await panel.waitFor();
  };
  const restore = async () => {
    await p.evaluate(() => window.loss.restoreContext());
    await panel.waitFor({ state: 'detached' });
    await p.waitForFunction(() => window.__mfh.renderer.info.render.frame >= 3);
    assert.equal(await p.evaluate(() => window.__mfh.renderer.getContext().getError()), 0);
  };

  await p.context().setOffline(true);
  await lose();
  const frames = () => p.evaluate(() => window.__mfh.renderer.info.render.frame);
  const start = await frames();
  const restart = panel.locator('button');
  await restart.waitFor();
  assert.equal(await frames(), start);
  await p.keyboard.press('Escape');
  await restart.click();
  assert.match(await panel.innerText(), /ulaşılamadı/);
  assert.equal(navigations, 1);
  await p.context().setOffline(false);

  // A late successful check must not discard a now-recovered game.
  let release;
  const hold = new Promise(resolve => { release = resolve; });
  await p.route(url, async r => {
    await hold;
    await r.fallback();
  });
  const checking = p.waitForRequest(r => r.url() === url && r.resourceType() === 'fetch');
  await restart.click();
  await checking;
  await restore();
  const received = p.waitForResponse(url);
  release();
  await received;
  await p.waitForTimeout(300);
  await p.unroute(url);
  assert.equal(navigations, 1);
  assert.equal(await p.locator('.intro').count(), 1);
  console.log('Offline context loss, suspended intro, late restore and stale restart passed');

  await p.keyboard.press('Escape');
  await p.waitForFunction(() => window.__mfh.game.shift.state.phase === 'ftue' && !document.querySelector('.intro-cover.on'));
  await lose();
  assert.equal(await p.evaluate(() => window.__mfh.game.shift.state.phase), 'paused');
  await restore();
  assert.equal(await p.evaluate(() => window.__mfh.game.shift.state.phase), 'paused');
  await p.keyboard.press('Escape');
  await p.waitForFunction(() => window.__mfh.game.shift.state.phase === 'ftue');
  assert.equal(navigations, 1);
  await lose();
  await restart.click();
  await p.waitForFunction(() => document.querySelector('.gate') && !document.querySelector('#boot'), null, { timeout: 60000 });
  assert.equal(navigations, 2);
  await p.close();
  console.log('Repeated loss, paused driving, resume and explicit restart passed');
}

// A killed page runs none of our code: the next load has to find out by itself. A foreign script that doesn't
// arrive (ad blockers) is no failed boot.
async function crash() {
  const c = await browser.newContext({ viewport: { width: 844, height: 390 }, hasTouch: true, deviceScaleFactor: 2 });
  await c.addInitScript(() => localStorage.setItem('mfh.settings', JSON.stringify({ graphics: 'low', muteAll: true })));
  await c.route('**/*', r => r.request().url().startsWith(root) ? r.continue() : r.abort());
  await c.route(url + '&safe', async r => {
    const page = await r.fetch();
    await r.fulfill({ response: page, body: (await page.text()).replace('</body>', '<script src="https://foreign.invalid/x.js"></script></body>') });
  });
  const open = async () => {
    const p = await c.newPage();
    await p.goto(url + '&safe', { waitUntil: 'domcontentloaded' });
    await p.waitForFunction(() => document.querySelector('.gate') && !document.querySelector('#boot'), null, { timeout: 60000 });
    return p;
  };
  const last = p => p.evaluate(() => /crash (.*)/.exec([...document.querySelectorAll('pre')].map(e => e.textContent).join())[1]);
  const p = await open();
  assert.equal(await last(p), '—');
  await p.reload({ waitUntil: 'domcontentloaded' }); // leaving normally is no crash, not even halfway through a boot
  await p.waitForFunction(() => /crash/.test(document.querySelector('pre')?.textContent));
  assert.equal(await last(p), '—');
  await p.waitForFunction(() => /boot/.test(localStorage.getItem('mfh.alive')));
  const crashed = p.waitForEvent('crash');
  (await c.newCDPSession(p)).send('Page.crash').catch(() => {});
  await crashed;
  const again = await open();
  assert.match(await last(again), /^boot \d+% +low/);
  await c.close();
  console.log('Crash note, normal reload and blocked foreign script passed');
}

try {
  await crash();
  await boot();
  await graphics(url);
  await phoneMeter('detail', 1.25, false);
  await phoneMeter('detail', 1, true);
  await phoneMeter('', 0.8, false);
  await graphics(url + '&fps=detail');
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
  await server.close();
}
