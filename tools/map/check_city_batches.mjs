// node tools/map/check_city_batches.mjs
// Exercise the real batch lists with Three's geometry, without a GPU.
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { createServer } from 'vite';

const server = await createServer({
  server: { middlewareMode: true, hmr: false, ws: false, watch: null },
  optimizeDeps: { noDiscovery: true },
  appType: 'custom',
  logLevel: 'error',
});
globalThis.location = new URL('http://localhost/');
try {
  const { CityBatch } = await server.ssrLoadModule('/src/world/tiles/batchPool.ts');
  const { createStreamer } = await server.ssrLoadModule('/src/world/tiles/streamer.ts');
  for (const instanced of [true, false]) {
    checkList(CityBatch, instanced);
    checkShadowList(CityBatch, instanced);
    checkViewDepth(CityBatch, instanced);
  }
  checkRunDraws(CityBatch);
  checkSlots(CityBatch);
  checkUploads(CityBatch);
  await checkStreaming(createStreamer);
  await checkCutPreparation(createStreamer);
  await checkPrimeQueue(createStreamer);
  await checkOcclusion(CityBatch);
} finally {
  await server.close();
}
process.exit(0); // The streamer's browser scheduler (pause.ts) leaves its MessageChannel open in Node.

function checkViewDepth(CityBatch, instanced) {
  CityBatch.instanced = instanced;
  const renderer = { extensions: { has: () => instanced, get: () => ({ multiDrawElementsWEBGL() {} }) }, info: { render: { frame: 1 } } };
  const batch = new CityBatch(new THREE.MeshBasicMaterial(), true, true, undefined, false, false, 162);
  const geo = batch.kit(new THREE.BoxGeometry(10, 10, 10));
  const camera = new THREE.PerspectiveCamera(55, 2, .1, 500);
  camera.position.set(70, 0, 50);
  const add = (dx, dz) => batch.add(geo, new THREE.Matrix4().makeTranslation(70 + dx, 0, 50 + dz), null);
  const near = add(0, -140), edge = add(0, -165), far = add(0, -200);
  const render = () => {
    renderer.info.render.frame++;
    camera.updateMatrixWorld();
    batch.mesh.onBeforeRender(renderer, null, camera);
  };
  render();
  assert(batch.viewSlot[near] >= 0 && batch.viewSlot[edge] >= 0 && batch.viewSlot[far] < 0);
  const side = add(100, 0), distant = add(200, 0), late = add(0, -190);
  render();
  assert(batch.viewSlot[late] < 0);
  camera.lookAt(100, 0, 50);
  render();
  assert(batch.viewSlot[side] >= 0 && batch.viewSlot[distant] < 0 && batch.viewSlot[near] < 0);
  assert.equal(camera.far, 500);
}

function checkShadowList(CityBatch, instanced) {
  CityBatch.instanced = instanced;
  const ext = { multiDrawElementsWEBGL() {} };
  const renderer = { extensions: { has: () => instanced, get: () => ext }, info: { render: { frame: 0 } } };
  const batch = new CityBatch(new THREE.MeshBasicMaterial(), true, true, undefined, false, true);
  const mesh = batch.mesh;
  const geo = batch.kit(new THREE.BoxGeometry(.2, 12, .2));
  const eye = new THREE.PerspectiveCamera(100, 1, .1, 300);
  eye.position.z = 70;
  eye.updateMatrixWorld();
  const box = new THREE.OrthographicCamera(-2, 2, 10, -10, .1, 200);
  box.position.z = 50;
  box.updateMatrixWorld();
  // The culler expands the light box by 12 m. A tall post 17 m away
  // overlaps the expanded box with its sphere but not with its bounds.
  const expected = new Set();
  function add(count) {
    for (let i = 0; i < count; i++) {
      const caster = i % 7 !== 0, inside = i % 9 !== 0;
      const id = batch.add(geo, new THREE.Matrix4().makeTranslation(inside ? 0 : 17, 0, 0), null, caster);
      if (inside && caster) expected.add(id);
    }
  }
  function check() {
    renderer.info.render.frame++;
    eye.position.z += 3;
    eye.updateMatrixWorld();
    mesh.onBeforeShadow(renderer, null, eye, box);
    const s = batch.shadow, data = s.indirect.image.data;
    assert.equal(mesh._indirectTexture, s.indirect);
    assert.equal(mesh._multiDrawCount, s.count);
    assert.deepEqual(new Set(data.subarray(s.half, s.idEnd)), expected);
    assert.equal(s.idEnd - s.half, expected.size);
    mesh.onBeforeRender(renderer, null, eye);
  }
  add(20);
  check();
  assert(batch.shadow.starts.length < mesh.maxInstanceCount);
  add(480);
  check(); // the compact list must grow even though the main list did not
  add(1100);
  check(); // regrown main list
  const id = expected.values().next().value;
  batch.remove(id);
  expected.delete(id);
  check();
  // The uncached orthographic path writes one entry per visible object.
  // It needs the full capacity even after a small perspective shadow pass.
  mesh.onBeforeShadow(renderer, null, box, box, mesh.geometry, mesh.material);
  assert.equal(batch.shadow.starts.length, mesh.maxInstanceCount);
  assert(mesh._multiDrawCount >= expected.size);
  check();
  console.log('Compact shadow list, bounds, resizing and removal verified', { instanced });
}

async function checkOcclusion(CityBatch) {
  // Use the worker's actual horizon code and delay delivery until the test advances the camera.
  location.search = '?occl=groups';
  let worker, reply;
  globalThis.self = { postMessage(data) { reply = data; } };
  globalThis.Worker = class {
    constructor() { worker = this; }
    postMessage(data) { self.onmessage({ data }); }
  };
  await server.ssrLoadModule('/src/world/tiles/horizon.worker.ts');
  const { pack, unpack, lookBehind, occlusion } = await server.ssrLoadModule('/src/world/tiles/occlusion.ts');
  assert.equal(occlusion.grouped, true);
  const hidden = new Set();
  const batch = { hide: id => hidden.add(id), reveal: id => hidden.delete(id) };
  const group = (x, ...ids) => ({
    bounds: new THREE.Box3(new THREE.Vector3(-1, 0, 34), new THREE.Vector3(x, 4, 38)),
    members: ids.map(id => ({ id, batch })),
  });
  const p = pack([group(1, 1, 2), group(42, 3, 4)], [
    { x: 0, z: 16, ux: 1, uz: 0, hw: 8, hd: 3, top: 12, closed: true },
  ]);
  const eye = new THREE.Vector3(0, 2, 0);
  assert.equal(lookBehind(eye, null, 100), false);
  const old = reply;
  worker.onmessage({ data: old });
  assert.deepEqual(hidden, new Set([1, 2])); // the wider group peeks out and must stay intact
  assert.equal(lookBehind(eye, null, 100), true);
  assert.equal(lookBehind(new THREE.Vector3(50, 2, 0), null, 100), false);
  assert.equal(CityBatch.skipHidden, false);
  unpack(p);
  assert.equal(hidden.size, 0);
  worker.onmessage({ data: old }); // a late reply after a tile has returned its ids
  assert.equal(hidden.size, 0);
  console.log('Group visibility, camera cuts and stale worker replies verified');
}

function checkList(CityBatch, instanced) {
  CityBatch.instanced = instanced;
  let seed = 21;
  const random = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const ext = { multiDrawElementsWEBGL() {} };
  const renderer = { extensions: { has: () => instanced, get: () => ext }, info: { render: { frame: 0 } } };
  const batch = new CityBatch(new THREE.MeshBasicMaterial(), true, true);
  const m = batch.mesh;
  const cube = new THREE.BoxGeometry();
  const pole = new THREE.BoxGeometry(.17, 12, .17);
  const long = new THREE.BoxGeometry(14, 1, .05);
  const camera = new THREE.PerspectiveCamera(55, 1.78, .1, 310);
  const items = new Map();
  function add(geometry, pos, scale, yaw) {
    const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(.08, yaw, -.03));
    const mat = new THREE.Matrix4().compose(pos, q, scale);
    const geometryId = batch.kit(geometry);
    const id = batch.add(geometryId, mat, null);
    const attr = geometry.attributes.position;
    const samples = [pos];
    for (let i = 0; i < attr.count; i++) samples.push(new THREE.Vector3().fromBufferAttribute(attr, i).applyMatrix4(mat));
    items.set(id, { samples, geometryId });
    return id;
  }

  const projection = new THREE.Matrix4();
  const frustum = new THREE.Frustum();
  let checked = 0;
  function frame() {
    renderer.info.render.frame++;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    m.onBeforeRender(renderer, null, camera);
    const list = batch.view;
    const ids = list.indirect.image.data;
    const drawn = new Set();
    for (let r = 0; r < list.count; r++) {
      assert(list.inst[r] > 0 && (instanced || list.inst[r] === 1));
      for (let j = 0; j < list.inst[r]; j++) {
        const id = ids[ids[r]+j];
        assert(!drawn.has(id) && items.has(id) && m.getVisibleAt(id), 'stale or duplicate instance');
        const geo = m._geometryInfo[items.get(id).geometryId];
        assert.equal(list.starts[r], geo.start * m.geometry.index.array.BYTES_PER_ELEMENT);
        assert.equal(list.counts[r], geo.count);
        drawn.add(id);
      }
    }
    frustum.setFromProjectionMatrix(projection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    for (const [id, item] of items) {
      if (m.getVisibleAt(id) && item.samples.some(p => frustum.containsPoint(p))) {
        assert(drawn.has(id), 'an on-screen instance was culled');
        checked++;
      }
    }
  }

  frame();
  for (let i = 0; i < 486; i++) add(cube, new THREE.Vector3((i%13)-6, 0, -34-i/12), new THREE.Vector3(1, 1, 1), 0);
  for (let i = 0; i < 18; i++) frame();
  assert.equal(batch.view.count, instanced ? 1 : items.size, 'late arrivals did not regroup');
  // Grow, delete, toggle, reuse ids and animate across the cull margins.
  for (let i = 0; i < 1840; i++) {
    const id = add(i%2 ? pole : long,
      new THREE.Vector3(random()*290-145, random()*85-28, random()*260-180),
      new THREE.Vector3(.1+random()*2, .25+random(), .04+random()), random()*6.28);
    if (i%7 === 0) m.setVisibleAt(id, false);
  }
  batch.reserve();
  for (let i = 0; i < 160; i++) {
    camera.position.set(.29*i, 1+Math.sin(i*.08), -.12*i);
    camera.rotation.set(.16*Math.cos(i*.044), .012*i, .012*Math.sin(i*.16));
    camera.aspect = [1.78, 2.1641, .52, 2.45][Math.floor(i/40)];
    camera.fov = 51+6*Math.sin(i*.028);
    for (let j = 0; j < 8; j++) {
      const id = Math.floor(random()*items.size);
      if (j%3) m.setVisibleAt(id, !m.getVisibleAt(id));
      else {
        batch.remove(id);
        items.delete(id);
        add(j%2 ? pole : cube, new THREE.Vector3(random()*120-60, 2, -32), new THREE.Vector3(1, 1, 1), .3);
      }
    }
    frame();
  }
  assert(checked > 10000);
  console.log('Batch visibility', instanced ? 'grouped' : 'individual', checked, 'visible instances verified');
}

function checkRunDraws(CityBatch) {
  CityBatch.instanced = true;
  const draws = [], prepared = [], stats = [];
  let id = -1, extension = false;
  const gl = {
    TRIANGLES: 4, UNSIGNED_INT: 5125, UNSIGNED_SHORT: 5123,
    drawElementsInstanced(mode, count, type, offset, copies) {
      draws.push([id, mode, count, type, offset, copies]);
    },
  };
  const uniforms = { setValue(ctx, name, value) {
    assert.equal(ctx, gl);
    assert.equal(name, '_gl_DrawID');
    id = value;
  } };
  const renderer = {
    extensions: { has: () => extension },
    renderBufferDirect(camera, scene, geometry, material, mesh) { prepared.push(mesh._multiDrawCount); },
    getContext: () => gl,
    properties: { get: () => ({ currentProgram: { getUniforms: () => uniforms } }) },
    info: { render: { frame: 1 }, update(...args) { stats.push(args); } },
  };
  const camera = new THREE.PerspectiveCamera(55, 1.78, .1, 310);
  const batch = new CityBatch(new THREE.MeshBasicMaterial(), true, true);
  const m = batch.mesh;
  const submit = () => renderer.renderBufferDirect(camera, null, m.geometry, m.material, m, null);
  const a = batch.kit(new THREE.BoxGeometry());
  const b = batch.kit(new THREE.PlaneGeometry());
  for (const shape of [a, b, a, b, a]) batch.add(shape, new THREE.Matrix4().makeTranslation(0, 0, -7), null);
  m.onBeforeRender(renderer, null, camera);
  submit();
  assert.equal(m._multiDrawCount, 2);
  assert.deepEqual(draws, [[0, 4, 36, 5123, 0, 3], [1, 4, 6, 5123, 72, 2]]);
  assert.deepEqual(stats, [[36, 4, 3], [6, 4, 2]]);
  renderer.renderBufferDirect(camera, null, null, null, { _multiDrawCount: 14 }, null);
  extension = true;
  submit();
  assert.deepEqual(prepared, [0, 14, 2]);
  assert.equal(draws.length, 2);
  console.log('WebGL 2 draws, instance counts, unrelated batches and extension restoration verified');
}

function checkSlots(CityBatch) {
  const make = room => new CityBatch(new THREE.MeshBasicMaterial(), true, true, undefined, !!room, false, Infinity, room);
  const road = new THREE.PlaneGeometry(1, 1, 8, 8); // 81 vertices, 384 indices
  const normal = make();
  const compact = make({ instances: 64, vertices: 192, indices: 768 });
  const slot = batch => batch.mesh.getGeometryRangeAt(batch.bespoke(road));
  const old = slot(normal);
  assert.deepEqual([old.reservedVertexCount, old.reservedIndexCount], [128, 512]);
  const id = compact.bespoke(road);
  const mesh = compact.mesh;
  const first = mesh.getGeometryRangeAt(id);
  assert.deepEqual([first.reservedVertexCount, first.reservedIndexCount], [96, 384]);
  compact.reserve(); // it was made at its final size
  assert.equal(compact.grows, 0);
  assert.deepEqual([mesh.maxInstanceCount, mesh.unusedVertexCount, mesh.unusedIndexCount], [64, 96, 384]);
  compact.release(id);
  const shorter = new THREE.PlaneGeometry(1, 1, 7, 8);
  assert.equal(compact.bespoke(shorter), id);
  const before = compact.grows;
  slot(compact);
  assert.equal(compact.grows, before);
  slot(compact); // past the reserve: grow, then check that the first slot survived intact
  assert(compact.grows > before);
  compact.reserve();
  assert.equal(mesh.getGeometryRangeAt(id).indexCount, shorter.index.count);
  assert.deepEqual(mesh.geometry.index.array.slice(0, shorter.index.count), shorter.index.array);
  console.log('Bespoke slot padding, reuse, reserve and growth verified');
}

// A stand-in for the GPU: what three would upload of a batch's buffers must equal them, without sending their empty room.
function checkUploads(CityBatch) {
  const gpu = new Map();
  let sent = 0;
  const gl = {
    bufferData(target, data) {
      gpu.set(target, new Uint8Array(typeof data === 'number' ? data : data.byteLength));
      if (typeof data !== 'number') gl.bufferSubData(target, 0, data);
    },
    bufferSubData(target, offset, data, start = 0, count = data.length - start) {
      const n = data.BYTES_PER_ELEMENT;
      gpu.get(target).set(new Uint8Array(data.buffer, data.byteOffset + start * n, count * n), offset);
      sent += count * n;
    },
  };
  const renderer = { getContext: () => gl, properties: { get: () => ({}) } };
  const batch = new CityBatch(new THREE.MeshBasicMaterial(), true, true, undefined, true, false, Infinity, { instances: 8, vertices: 9600, indices: 38400 });
  const attrs = () => [...Object.values(batch.mesh.geometry.attributes), batch.mesh.geometry.index];
  const same = () => attrs().forEach((a, i) => assert.deepEqual(gpu.get(i), new Uint8Array(a.array.buffer)));
  const create = () => attrs().forEach((a, i) => gl.bufferData(i, a.array, 0)); // three's createBuffer
  const road = new THREE.PlaneGeometry(1, 1, 8, 8);
  const free = batch.bespoke(road);
  batch.bespoke(road);
  batch.flush(renderer);
  create();
  same();
  const total = attrs().reduce((n, a) => n + a.array.byteLength, 0);
  assert(sent < total / 20);
  assert(attrs().every(a => a.updateRanges.length === 0)); // sent with the buffer, not once more after it
  batch.release(free);
  batch.bespoke(new THREE.PlaneGeometry(2, 2, 7, 8));
  for (let i = 0; i < 120; i++) batch.bespoke(road); // grows: new buffers, new arrays
  assert.equal(batch.grows, 1);
  batch.flush(renderer);
  create();
  same();
  const other = new Float32Array([4, 5, 6]);
  gl.bufferData(9, other, 0);
  assert.deepEqual(gpu.get(9), new Uint8Array(other.buffer));
  console.log('Buffer uploads without their empty room verified');
}

async function checkPrimeQueue(createStreamer) {
  for (const replace of [false, true]) {
    const calls = [], shown = [], pending = new Map();
    let high = 0;
    const tiles = Array.from({ length: 7 }, (_, ix) => ({
      key: ix + '_0', ix, iz: 0, tris: ix, bounds: [ix * 128, 0, 0, (ix + 1) * 128, 2, 128],
    }));
    const stream = createStreamer({ size: 128, tiles }, {
      fetch(key) {
        calls.push(key);
        return new Promise(resolve => {
          pending.set(key, () => { pending.delete(key); resolve({}); });
          high = Math.max(high, pending.size);
        });
      },
      *build() { yield 1; },
      show(key) { shown.push(key); },
      unload() {},
      *colliders() { yield 1; },
      dropColliders() {},
    }, () => ({ load: 1024, keep: 1120, ahead: 0, col: 48, colAhead: 0, colKeep: 20 }));
    const tick = () => new Promise(resolve => setImmediate(resolve));
    stream.ahead(64, 64, 2, replace ? 1024 : Infinity);
    const expected = tiles.map(t => t.key);
    let live = true;
    const fill = stream.prime(64, 64, { parallel: 2, live: () => live });
    assert.deepEqual(calls, expected.slice(0, 2));
    pending.get(expected[1])(); // slow first request must not block the second slot
    await tick();
    assert.deepEqual(calls, expected.slice(0, 3));
    live = false;
    const drive = stream.prime(64, 64, { replace, parallel: 2 });
    pending.get('0_0')();
    await tick();
    assert.deepEqual(calls, expected.slice(0, 4));
    assert.equal(shown[0], '0_0'); // same destination can build before the last download
    while (pending.size) {
      pending.values().next().value();
      await tick();
    }
    await Promise.all([drive, fill]);
    assert.equal(high, 2);
    assert.deepEqual(calls, expected);
    assert.deepEqual(shown, expected);
    assert.ok(stream.stands(64, 64, 1024, Infinity));
  }
  console.log('Bounded prime queue, interrupted fill, in-flight reuse and complete destination verified');
}

async function checkCutPreparation(createStreamer) {
  const ground = new Map(), fetched = [];
  const limits = { ms: 1000, inserts: 100 };
  const stream = createStreamer({
    size: 128, tiles: [0, 1, 2, 10].map(ix => ({ key: ix + '_0', ix, iz: 0,
      bounds: [ix*128, 0, 0, (ix+1)*128, 2, 128] })),
  }, {
    async fetch(key) { fetched.push(key); return {}; },
    *build() { yield 1; },
    show() {}, unload() {},
    *colliders(key) {
      assert.ok(!ground.has(key));
      for (let n = 1; n <= 50; n++) { ground.set(key, n); yield 1; }
    },
    dropColliders(key) { assert.ok(ground.delete(key)); },
  }, () => ({ load: 320, keep: 360, ahead: 0, col: 32, colAhead: 0, colKeep: 20 }), limits);
  await stream.prime(64, 64);
  const tick = () => stream.update(64, 64, 0, 0);
  stream.prepareCut({ x: 1344, z: 64 });
  tick();
  assert.deepEqual(fetched, ['0_0', '1_0', '2_0']); // never download solely for a prediction
  stream.prepareCut({ x: 192, z: 64 });
  limits.ms = 0;
  tick();
  assert.equal(ground.size, 1);
  limits.ms = 1000;
  tick();
  assert.equal(ground.get('1_0'), 24);
  stream.prepareCut(null); // skip midway through a build
  tick();
  assert.deepEqual([...ground], [['0_0', 50]]);
  stream.prepareCut({ x: 192, z: 64 });
  tick(); tick(); tick();
  assert.ok(stream.ensureColliders(192, 64));
  assert.equal(stream.stats.emergency, 0);
  assert.equal(ground.get('1_0'), 50);
  stream.prepareCut({ x: 320, z: 64 });
  tick();
  assert.ok(stream.ensureColliders(320, 64)); // early cut finishes partial work synchronously
  assert.equal(stream.stats.emergency, 1);
  assert.equal(ground.get('2_0'), 50);
  assert.equal(ground.get('0_0'), 50);
  stream.prepareCut(null);
  tick(); tick();
  assert.deepEqual([...ground], [['0_0', 50]]);
  limits.colliderOps = 12;
  stream.update(100, 64, 0, 0); // 28 metres from tile 1: inside the ring but not urgent
  assert.equal(stream.stats.colliderOps, 12);
  assert.equal(ground.get('1_0'), 12);
  stream.update(110, 64, 0, 0); // now inside the emergency pad
  assert.equal(ground.get('1_0'), 50);
  assert.equal(stream.stats.emergency, 2);
  assert.equal(ground.get('0_0'), 50);
  console.log('Cut preparation, budget, skip, current ground and early placement fallback verified');
}

async function checkStreaming(createStreamer) {
  const live = new Set(), ground = new Set(), calls = [];
  let resolveDestination;
  const stream = createStreamer({
    size: 128, tiles: [0, 1, 10].map(ix => ({ key: ix + '_0', ix, iz: 0,
      bounds: [ix*128, 0, 0, (ix+1)*128, 2, 128] })),
  }, {
    fetch(key) {
      calls.push(key);
      return key === '10_0' ? new Promise(resolve => { resolveDestination = resolve; }) : Promise.resolve({});
    },
    *build() { yield 1; },
    show(key) { live.add(key); },
    unload(key) { live.delete(key); },
    *colliders(key) { ground.add(key); yield 1; },
    dropColliders(key) { ground.delete(key); },
  }, () => ({ load: 40, keep: 58, ahead: 1, col: 32, colAhead: 1, colKeep: 20 }));
  await stream.prime(64, 64);
  await stream.prime(192, 64);
  const pending = stream.prime(1344, 64, { replace: true, parallel: 2 });
  assert.deepEqual(live, new Set(['0_0', '1_0']));
  assert.deepEqual(ground, live);
  resolveDestination({});
  await pending;
  assert.deepEqual(calls, ['0_0', '1_0', '10_0']);
  assert.deepEqual(live, new Set(['10_0']));
  assert.deepEqual(ground, live);
  console.log('Spawn and destination rings retained ground until replacement was ready');
}
