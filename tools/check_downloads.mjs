// Run after npm run build, with Playwright installed locally or via NODE_PATH.
// The shipped fetch wrapper runs in Chrome. A loopback server controls each real response.
import { createServer } from 'node:http';
import { readFileSync, readdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import assert from 'node:assert/strict';

const { chromium } = createRequire(import.meta.url)('playwright');
const assets = new URL('../dist/assets/', import.meta.url);
const net = readdirSync(assets).find(f => /^net-.*\.js$/.test(f));
assert.ok(net, 'Build the game first');
const data = 'abcdefghijklmnopqrstuvwxyz'.repeat(200);
const calls = new Map();
let pulse;
const server = createServer((req, res) => {
  const url = req.url;
  const n = (calls.get(url) ?? 0) + 1;
  calls.set(url, n);
  res.setHeader('Cache-Control', 'no-store');
  if (url === '/') return res.writeHead(200, { 'Content-Type': 'text/html' }).end('<script type="module" src="/net.js"></script>');
  if (url === '/net.js') return res.writeHead(200, { 'Content-Type': 'text/javascript' }).end(readFileSync(new URL(net, assets)));
  if (url === '/pulse.bin') {
    // Other files continue receiving bytes while two independent downloads stall.
    res.write('a');
    pulse = setInterval(() => res.write('x'), 300);
    res.on('close', () => clearInterval(pulse));
    return;
  }
  if (url === '/header.bin' && n === 1) return;
  if (url === '/stalled.bin' && n === 1) {
    res.writeHead(200, { 'Content-Length': data.length, ETag: '"original"' });
    res.write(data.slice(0, 2048));
    return;
  }
  if ((url === '/cut.bin' || url === '/changed.bin') && n === 1) {
    res.writeHead(200, { 'Content-Length': data.length, ETag: '"original"' });
    res.write(data.slice(0, 2048));
    return setTimeout(() => res.destroy(), 100);
  }
  if (url === '/changed.bin') return res.writeHead(200, { ETag: '"new"' }).end('Z'.repeat(data.length));
  if (url === '/partial.bin' && n === 1) return res.writeHead(206, { 'Content-Range': 'bytes 0-31/' + data.length }).end(data.slice(0, 32));
  if (url === '/missing.bin') return res.writeHead(404).end();
  if (url === '/busy.bin' && n === 1) return res.writeHead(503).end('unavailable');
  if (url === '/cancel.bin') return res.writeHead(503).end();
  if (url.startsWith('/assets/map/besiktas/kit.')) {
    if (url.endsWith('.1.z')) return; // another part failed, this one must not block fallback
    return setTimeout(() => res.writeHead(404).end(), 80);
  }
  if (url === '/range.bin' && req.headers.range === 'bytes=0-31') return res.writeHead(206).end(data.slice(0, 32));
  res.writeHead(200, { ETag: '"original"' }).end(data);
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const browser = await chromium.launch({ channel: 'chrome' });
try {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('http://127.0.0.1:' + server.address().port);
  await page.context().setOffline(true);
  const offline = page.waitForEvent('console', { predicate: m => m.text().includes('[net] reconnect.bin'), timeout: 5000 });
  const resumed = page.evaluate(async () => (await fetch('reconnect.bin')).text());
  await offline;
  await page.context().setOffline(false);
  assert.equal(await resumed, data);
  assert.equal(calls.get('/reconnect.bin'), 1);
  const result = await page.evaluate(async data => {
    const get = async file => {
      const response = await fetch(file);
      if (file !== 'changed.bin') return response.text();
      // Chrome masks stream errors as "Failed to fetch" in Response.text().
      const reader = response.body.getReader();
      while (!(await reader.read()).done) { /* expect a stream error before EOF */ }
      return 'unexpected EOF';
    };
    const check = async file => {
      const start = performance.now();
      try {
        const body = await get(file);
        return { exact: body === data, ms: Math.round(performance.now() - start) };
      } catch (e) { return { failed: true, reason: e.message }; }
    };
    const cancel = new AbortController();
    const cancelled = fetch('cancel.bin', { signal: cancel.signal }).then(() => false, () => true);
    setTimeout(() => cancel.abort(), 150);
    const [cut, changed, partial, missing, busy, fallback] = await Promise.all([
      check('cut.bin'), check('changed.bin'), check('partial.bin'), fetch('missing.bin').then(r => r.status),
      check('busy.bin'), check('map/besiktas/kit.glb'),
    ]);
    const range = await fetch('range.bin', { headers: { Range: 'bytes=0-31' } });
    const rangeOK = range.status === 206 && await range.text() === data.slice(0, 32);
    const pulse = await fetch('pulse.bin');
    const timed = await Promise.race([
      Promise.all([check('stalled.bin'), check('header.bin')]),
      new Promise(r => setTimeout(() => r(null), 35000)),
    ]);
    await pulse.body.cancel();
    return { cut, changed, partial, missing, busy, fallback, rangeOK, cancelled: await cancelled, timed };
  }, data);
  console.log(result, Object.fromEntries(calls));
  assert.deepEqual(errors, []);
  assert.ok(result.timed?.every(r => r.exact), 'an unrelated transfer must not mask a stalled file');
  assert.ok(result.cut.exact && result.partial.exact && result.busy.exact && result.fallback.exact);
  assert.match(result.changed.reason, /Asset changed/, 'must not combine two versions');
  assert.equal(result.missing, 404);
  assert.ok(result.cancelled);
  assert.ok(result.rangeOK && result.fallback.ms < 5000);
  for (const f of ['cut', 'partial', 'busy', 'missing', 'header', 'stalled']) assert.equal(calls.get('/' + f + '.bin'), 2, f);
  assert.equal(calls.get('/pulse.bin'), 1);
  assert.equal(calls.get('/cancel.bin'), 1);
  assert.ok([...calls.keys()].some(k => k.startsWith('/assets/map/besiktas/kit.')));
  assert.equal(calls.get('/map/besiktas/kit.glb'), 1);
  console.log('Per-file timeouts, body integrity, retry, cancellation and fallback passed');
} finally {
  clearInterval(pulse);
  await browser.close();
  server.closeAllConnections();
  server.close();
}
