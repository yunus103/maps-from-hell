// Node-only regression for mobile tiers and their adaptive resolution.
import assert from 'node:assert/strict';
import { createServer } from 'vite';

const server = await createServer({
  server: { middlewareMode: true, hmr: false, ws: false, watch: null },
  optimizeDeps: { noDiscovery: true }, appType: 'custom', logLevel: 'error',
});
try {
  globalThis.matchMedia = () => ({ matches: false });
  async function load(params) {
    globalThis.location = new URL('http://localhost/?' + params);
    return server.ssrLoadModule('/src/quality.ts?' + params);
  }
  const desktop = await load('tier=ultra');
  assert.deepEqual(desktop.GRAPHICS_TIERS, ['low', 'medium', 'high']);
  assert.equal(desktop.TIER, 'high');
  const low = await load('mobile&tier=low');
  assert(low.SUN_SHADOW && low.CANVAS_AA);
  assert.deepEqual(low.qualityLadder(2).map(l => l.pixelRatio), [1.5, 1.25]);
  const medium = await load('mobile&tier=medium');
  assert.deepEqual(medium.qualityLadder(3).map(l => l.pixelRatio), [1.75, 1.5, 1.25]);
  const u = await load('mobile&tier=ultra');
  assert(u.ULTRA && !u.SUN_SHADOW && u.CANVAS_AA && u.QUALITY.direct);
  assert.deepEqual(u.qualityLadder(1).map(l => l.pixelRatio), [1]);
  const ladder = u.qualityLadder(2);
  assert.deepEqual(ladder.map(l => l.pixelRatio), [1.25, 1.125, 1.0625]);
  const changes = [];
  const q = u.createAdaptiveQuality(ladder, 0, 60, l => changes.push(l.pixelRatio));
  const run = (fps, seconds) => {
    for (let i = 0; i < fps * seconds; i++) q.sample(1 / fps, false);
  };
  q.hold(2);
  run(12, 1);
  q.sample(.4, false);
  run(30, 12);
  assert.deepEqual(changes, []);
  // Far too slow: one step on the move, the next one waits for a rest.
  run(15, 14);
  assert.deepEqual(changes, [1.125]);
  q.rest();
  assert.deepEqual(changes, [1.125, 1.0625]);
  q.setCap(60);
  run(60, 30);
  assert.equal(q.level, 2);
  run(60, 110);
  assert.equal(q.level, 2); // never up on the move
  for (let i = 0; i < 60; i++) q.sample(1 / 60, true); // the car stands
  assert.equal(q.level, 1);
  run(60, 130);
  q.rest();
  assert.deepEqual(changes, [1.125, 1.0625, 1.125, 1.25]);
  console.log('Desktop, mobile Low, Ultra AA, shadows, DPR, 30 FPS target, hold, drops and recovery passed');
} finally {
  await server.close();
}
