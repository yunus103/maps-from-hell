import * as THREE from 'three';
import { createFrameDetails } from './frameDetails';
import RAPIER from '@dimforge/rapier3d-compat';
import type { Car } from './car';
import type { createPost } from './post';
import type { WorldGraph } from './world/roadGraph';
import { QUALITY, ULTRA } from './quality';
import { cityStream } from './world/cityMap';
import { anchorById, anchorsByType, anchorsNear } from './world/tiles/anchors';
import type { CutscenePlayer } from './ui/cutscene';
import type { DoorFigure } from './fx/doorFigure';
import type { CutsceneTemplate } from './game/missions/contract';
import type { Markers, Place, Shift } from './game/types';
import { carPos, routeLeg } from './game/orders';
import { devStories } from './game/missions/stories';
import { inputOverride, queueReset, type DriveInput } from './input';

const UPDATE_INTERVAL = 0.25;

// ?fps: a readout for phones without a console. Only accepted animation-loop ticks count.
// Plain ?fps never uses timer queries. Nothing is stored or sent.
export function createFrameMeter(renderer: THREE.WebGLRenderer, detailed = false) {
  const details = detailed ? createFrameDetails(renderer, !PERF) : null;
  const el = document.createElement('div');
  el.style.cssText = 'position:fixed;bottom:env(safe-area-inset-bottom,0px);left:50%;transform:translateX(-50%);' +
    'background:#000b;color:white;padding:2px 5px;white-space:nowrap;font:11px monospace;pointer-events:none;z-index:9999';
  el.hidden = true;
  if (details) el.style.whiteSpace = 'pre';
  document.body.appendChild(el);
  const samples = new Float32Array(1024);
  let previous = NaN, elapsed = 0, n = 0, hitches = 0;
  function reset() {
    el.hidden = true;
    previous = NaN;
    n = elapsed = hitches = 0;
    details?.reset();
  }
  document.addEventListener('visibilitychange', reset);
  function tick(time: number, active: boolean) {
    if (!active || document.hidden) {
      if (Number.isFinite(previous)) reset();
      return;
    }
    const dt = time - previous;
    previous = time;
    if (!(dt > 0)) return;
    samples[n++] = dt;
    elapsed += dt;
    if (dt > 100) hitches++;
    if (elapsed < 3000 && n < samples.length) return;
    const p95 = samples.subarray(0, n).sort()[Math.ceil(n * .95) - 1];
    const { width, height } = renderer.domElement;
    const path = (renderer.extensions.has('WEBGL_multi_draw') ? 'MD' : 'GL') + (ULTRA ? ' ULTRA' : '');
    el.textContent = `${(1000 * n / elapsed).toFixed(1)} FPS  p95 ${p95.toFixed(1)}ms  >100ms ${hitches}  ${width}×${height} ${path}` + (details?.report() ?? '');
    el.hidden = false;
    n = elapsed = hitches = 0;
  }
  return { tick, details };
}

export function createDebugOverlay(renderer: THREE.WebGLRenderer) {
  const el = document.createElement('div');
  el.style.cssText =
    'position:fixed;top:8px;left:8px;padding:6px 8px;background:rgba(0,0,0,.6);' +
    'color:#9f9;font:12px/1.4 monospace;white-space:pre;pointer-events:none;z-index:10';
  document.body.appendChild(el);

  let frames = 0;
  let elapsed = 0;

  let visible = true;
  function setVisible(v: boolean) {
    visible = v;
    el.style.display = v ? '' : 'none';
  }

  // Call once per frame, after rendering, so renderer.info holds this frame's stats.
  function update(dt: number, extra: string) {
    frames++;
    elapsed += dt;
    if (elapsed < UPDATE_INTERVAL || !visible) return;
    const { calls, triangles } = renderer.info.render;
    el.textContent =
      `FPS   ${Math.round(frames / elapsed)}\n` +
      `calls ${calls}\n` +
      `tris  ${triangles.toLocaleString()}\n` +
      extra;
    frames = 0;
    elapsed = 0;
  }

  return { update, setVisible };
}

// ---------------------------------------------------------------------------------------------------------------
// ?perf probe: frame-time stats, spike log with context, black-frame detector, GPU timer, scripted routes.
// Quality A/B overrides ride on the URL and are applied here, at import time, before any module reads QUALITY:
//   ?perf&ao=0&msaa=0&lamps=0&shadow=1024&traffic=0&peds=0&dpr=1.5&black  (?pr=X and ?tier= work without ?perf)
// Console (free drive first): await __perf.bench('tour') → report at a fixed 60 Hz sim clock (use this when the window
// may be occluded); __perf.run('tour') uses real rAF; then __perf.spikes(), gpuSpikes(), byDistrict(), blackShots().
// Also start()/stop()/report(), route(name|nodeIds, speed), lite(name) (real rAF pacing only), black(on), stopRoute().

const PERF_PARAMS = new URLSearchParams(location.search);
export const PERF = PERF_PARAMS.has('perf');
if (PERF) {
  const num = (k: string) => (PERF_PARAMS.has(k) ? Number(PERF_PARAMS.get(k)) : null);
  const q = QUALITY as { -readonly [K in keyof typeof QUALITY]: (typeof QUALITY)[K] };
  if (num('ao') === 0) q.ao = false;
  if (num('msaa') !== null) q.msaa = num('msaa')!;
  if (num('lamps') !== null) q.lampLights = num('lamps')!;
  if (num('shadow') !== null) q.shadowMapSize = num('shadow')!;
  if (num('traffic') !== null) q.traffic = num('traffic')!;
  if (num('peds') !== null) q.peds = num('peds')!;
  // Emulates a HiDPI screen in a dpr-1 browser pane, so GPU fill cost can be measured at realistic resolutions.
  if (num('dpr') !== null) Object.defineProperty(window, 'devicePixelRatio', { value: num('dpr'), configurable: true });
}

type Post = ReturnType<typeof createPost>;
type PerfCtx = {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.Camera;
  world: RAPIER.World;
  car: Car;
  post: Post;
  graph: WorldGraph | null;
};

const CAP = 36000; // frames kept per session (10 min at 60 fps)
const SPIKE_ABS = 33.4; // ms
const BLACK_LUMA = 6; // r+g+b at or below this counts as black
const BLACK_FRACTION = 0.2; // of a sampled row

type Spike = {
  frame: number; t: number; dt: number; cpu: number; phys: number; render: number; steps: number;
  calls: number; tris: number; progs: number; newProgs: number; geoms: number; texs: number;
  heapMB: number; heapDeltaMB: number; pr: number; x: number; z: number; district: string;
  bodies: number; bodiesDelta: number; inst: number; instDelta: number; black: number; longTask: number;
};

function pct(sorted: Float64Array | number[], p: number) {
  if (sorted.length === 0) return NaN;
  return sorted[Math.min(sorted.length - 1, Math.floor((p / 100) * sorted.length))];
}
function stats(a: Float32Array, n: number) {
  const s = Float64Array.from(a.subarray(0, n)).filter((v) => !Number.isNaN(v)).sort();
  let sum = 0;
  for (const v of s) sum += v;
  const r = (v: number) => Math.round(v * 100) / 100;
  return { n: s.length, avg: r(sum / s.length), p50: r(pct(s, 50)), p95: r(pct(s, 95)), p99: r(pct(s, 99)), max: r(s[s.length - 1]) };
}

export function installPerf(ctx: PerfCtx) {
  const { renderer, scene, world, car, post, graph } = ctx;
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const heap = () => (performance as unknown as { memory?: { usedJSHeapSize: number } }).memory?.usedJSHeapSize ?? 0;

  // Per-frame series.
  const dtA = new Float32Array(CAP);
  const cpuA = new Float32Array(CAP);
  const physA = new Float32Array(CAP);
  const renderA = new Float32Array(CAP);
  const gpuA = new Float32Array(CAP).fill(NaN);
  const callsA = new Float32Array(CAP);
  const trisA = new Float32Array(CAP);
  const stepsA = new Float32Array(CAP);
  const xA = new Float32Array(CAP);
  const zA = new Float32Array(CAP);
  const instA = new Float32Array(CAP);
  const bodiesA = new Float32Array(CAP);
  let n = 0;
  let recording = false;
  let sessionStart = 0;
  const spikes: Spike[] = [];
  const events: { t: number; what: string }[] = [];
  const longTasks: { t: number; ms: number }[] = [];
  const blackShots: string[] = [];
  let blackOn = PERF_PARAMS.has('black');
  let blackFrames = 0;
  let lastShot = 0;
  let gcCount = 0;
  let gcFreedMB = 0;
  let allocMB = 0;
  const log = (what: string) => events.push({ t: Math.round(performance.now() - sessionStart), what });

  // Rolling median for the spike threshold.
  const recent = new Float32Array(120);
  let recentI = 0;
  let median = 16.7;
  const recentCpu = new Float32Array(120);
  let cpuMedian = 8;

  // Section timers via wrapping (no hooks in the loop itself).
  let physMs = 0;
  let steps = 0;
  const step = world.step.bind(world);
  world.step = ((...args: Parameters<RAPIER.World['step']>) => {
    const h0 = heap();
    const t0 = performance.now();
    step(...args);
    physMs += performance.now() - t0;
    physKB += Math.max(0, heap() - h0) / 1024;
    steps++;
  }) as RAPIER.World['step'];
  let renderMs = 0;
  let drewFrame = false;
  let skippedMs = 0;
  // Positive heap deltas (KB) per section; a GC inside a section hides its allocations, so these are lower bounds.
  let renderKB = 0;
  let physKB = 0;
  let frameKB = 0;
  const render = post.render;
  post.render = (dt: number) => {
    drewFrame = true;
    const h0 = heap();
    const t0 = performance.now();
    render(dt);
    renderMs += performance.now() - t0;
    renderKB += Math.max(0, heap() - h0) / 1024;
  };

  // GPU timer around the whole frame callback.
  const timerExt = gl.getExtension('EXT_disjoint_timer_query_webgl2') as { TIME_ELAPSED_EXT: number; GPU_DISJOINT_EXT: number } | null;
  const pending: { q: WebGLQuery; frame: number }[] = [];
  const freeQueries: WebGLQuery[] = [];
  function pollGpu() {
    // getParameter is a synchronous round trip to the GPU process: only when there is something to read.
    if (!timerExt || !pending.length) return;
    const disjoint = gl.getParameter(timerExt.GPU_DISJOINT_EXT);
    while (pending.length) {
      const p = pending[0];
      if (!gl.getQueryParameter(p.q, gl.QUERY_RESULT_AVAILABLE)) break;
      const ns = gl.getQueryParameter(p.q, gl.QUERY_RESULT) as number;
      if (!disjoint && p.frame >= 0 && p.frame < CAP) gpuA[p.frame] = ns / 1e6;
      pending.shift();
      freeQueries.push(p.q);
    }
  }

  // Context loss / creation on every canvas, including the garage preview's own renderer.
  let contexts = 0;
  const getContext = HTMLCanvasElement.prototype.getContext;
  const watched = new WeakSet<HTMLCanvasElement>();
  function watch(c: HTMLCanvasElement, label: string) {
    if (watched.has(c)) return;
    watched.add(c);
    c.addEventListener('webglcontextlost', () => log(`CONTEXT LOST (${label})`));
    c.addEventListener('webglcontextrestored', () => log(`context restored (${label})`));
  }
  watch(renderer.domElement, 'main');
  HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, type: string, ...rest: unknown[]) {
    const r = (getContext as (...a: unknown[]) => unknown).call(this, type, ...rest);
    if (r && type.startsWith('webgl') && !watched.has(this)) {
      contexts++;
      log(`new ${type} context #${contexts} (${this.className || 'canvas'} ${this.width}x${this.height})`);
      watch(this, this.className || 'canvas');
    }
    return r;
  } as typeof getContext;

  if (typeof PerformanceObserver !== 'undefined' && PerformanceObserver.supportedEntryTypes?.includes('longtask')) {
    new PerformanceObserver((list) => {
      for (const e of list.getEntries()) if (recording) longTasks.push({ t: Math.round(e.startTime - sessionStart), ms: Math.round(e.duration) });
    }).observe({ type: 'longtask', buffered: false });
  }

  // Agent counts: enabled non-fixed rapier bodies (car, traffic, knocked props) and drawn instances.
  let instMeshes: THREE.InstancedMesh[] = [];
  const rescan = () => {
    instMeshes = [];
    scene.traverse((o) => (o as THREE.InstancedMesh).isInstancedMesh && instMeshes.push(o as THREE.InstancedMesh));
  };
  const bodyCount = () => {
    let c = 0;
    world.bodies.forEach((b) => {
      if (b.isEnabled() && !b.isFixed()) c++;
    });
    return c;
  };
  const instCount = () => {
    let c = 0;
    for (const m of instMeshes) if (m.visible) c += m.count;
    return c;
  };

  const districts = graph?.map.districts ?? [];
  function districtAt(x: number, z: number) {
    for (const d of districts) {
      let inside = false;
      const p = d.poly;
      for (let i = 0, j = p.length - 1; i < p.length; j = i++) {
        if (p[i][1] > z !== p[j][1] > z && x < ((p[j][0] - p[i][0]) * (z - p[i][1])) / (p[j][1] - p[i][1]) + p[i][0]) inside = !inside;
      }
      if (inside) return d.id;
    }
    return '-';
  }

  // Black-frame detector: reads three full rows of the default framebuffer right after the frame (forces a GPU
  // sync, so it is opt-in). A row with >20% pure-black pixels flags the frame.
  const rowBuf = new Uint8Array(4 * 4096);
  const shot = document.createElement('canvas');
  function blackScore(): number {
    const c = renderer.domElement;
    const w = Math.min(c.width, 4096);
    if (w === 0) return 0;
    const prev = gl.getParameter(gl.FRAMEBUFFER_BINDING);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    let worst = 0;
    for (const f of [0.3, 0.55, 0.8]) {
      gl.readPixels(0, Math.floor(c.height * f), w, 1, gl.RGBA, gl.UNSIGNED_BYTE, rowBuf);
      let black = 0;
      for (let i = 0; i < w; i += 2) if (rowBuf[i * 4] + rowBuf[i * 4 + 1] + rowBuf[i * 4 + 2] <= BLACK_LUMA) black++;
      worst = Math.max(worst, black / (w / 2));
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, prev);
    return worst;
  }
  function grab() {
    const c = renderer.domElement;
    shot.width = 320;
    shot.height = Math.round((320 * c.height) / c.width);
    shot.getContext('2d')!.drawImage(c, 0, 0, shot.width, shot.height);
    return shot.toDataURL('image/jpeg', 0.6);
  }

  // Scripted glide along road-graph routes: sets the car body's x/z, yaw and velocity every frame (physics still
  // steps; y is left to the suspension). Deterministic, so routes are repeatable.
  type Route = { pts: { x: number; y: number; z: number }[]; len: number[] };
  const ROUTES: Record<string, number[]> = {
    // mahalle → sahil → sanayi → çarşı. Node 0 (the meydan roundabout) is left out: edge polylines end at node
    // centres, so the glide would drive through the monument instead of around it.
    // The lanes around nodes 55–57 are disconnected when all trap candidates are excluded.
    tour: [15, 14, 21, 22, 51, 63, 26, 24],
    dense: [24, 26, 14, 15, 24, 26],
  };
  function shortest(a: number, b: number): { edge: number; fwd: boolean }[] {
    const m = graph!.map;
    const dist = new Array(m.nodes.length).fill(Infinity);
    const via: ({ edge: number; fwd: boolean; from: number } | null)[] = new Array(m.nodes.length).fill(null);
    const done = new Array(m.nodes.length).fill(false);
    // Every trap candidate, not just this layout's fakes: free drive rerolls the layout at random, and the routes
    // must be the same in every session to compare runs.
    const traps = new Set(m.traps.map((t) => t.edge));
    dist[a] = 0;
    for (;;) {
      let u = -1;
      for (let i = 0; i < dist.length; i++) if (!done[i] && dist[i] < Infinity && (u < 0 || dist[i] < dist[u])) u = i;
      if (u < 0 || u === b) break;
      done[u] = true;
      m.edges.forEach((e, ei) => {
        // Fake roads end in a trap wall: gliding through it would park the camera inside the wall.
        if (e.ramp || traps.has(ei) || (e.a !== u && e.b !== u)) return;
        const v = e.a === u ? e.b : e.a;
        let l = 0;
        for (let k = 1; k < e.pts.length; k++) l += Math.hypot(e.pts[k][0] - e.pts[k - 1][0], e.pts[k][2] - e.pts[k - 1][2]);
        if (dist[u] + l < dist[v]) {
          dist[v] = dist[u] + l;
          via[v] = { edge: ei, fwd: e.a === u, from: u };
        }
      });
    }
    const out: { edge: number; fwd: boolean }[] = [];
    for (let v = b; v !== a; ) {
      const s = via[v];
      if (!s) break;
      out.unshift({ edge: s.edge, fwd: s.fwd });
      v = s.from;
    }
    return out;
  }
  function buildRoute(nodes: number[]): Route {
    const m = graph!.map;
    if (!nodes?.length || nodes.some(i => !m.nodes[i])) throw new Error('Unknown performance route or node');
    const pts: Route['pts'] = [];
    for (let i = 1; i < nodes.length; i++) {
      const a = nodes[i - 1], b = nodes[i];
      if (a === b) continue;
      const path = shortest(a, b);
      // Joining the previous and next legs directly can drive through a building or off the road.
      if (!path.length) throw new Error(`No trap-free road from ${a} to ${b}`);
      for (const s of path) {
        const p = m.edges[s.edge].pts.map(([x, y, z]) => ({ x, y, z }));
        if (!s.fwd) p.reverse();
        pts.push(...p);
      }
    }
    if (pts.length < 2) throw new Error('Performance route needs two distinct nodes');
    const len = [0];
    for (let i = 1; i < pts.length; i++) len.push(len[i - 1] + Math.hypot(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z));
    return { pts, len };
  }
  function at(r: Route, s: number) {
    let i = 1;
    while (i < r.len.length - 1 && r.len[i] < s) i++;
    const a = r.pts[i - 1];
    const b = r.pts[i];
    const k = Math.min(1, Math.max(0, (s - r.len[i - 1]) / Math.max(1e-6, r.len[i] - r.len[i - 1])));
    return { x: a.x + (b.x - a.x) * k, z: a.z + (b.z - a.z) * k };
  }
  let glide: { r: Route; s: number; speed: number; lane: number; done: () => void } | null = null;
  const yawQ = new THREE.Quaternion();
  const UP = new THREE.Vector3(0, 1, 0);
  function stepGlide(dt: number) {
    if (!glide) return;
    const g = glide;
    g.s += g.speed * Math.min(dt, 0.1);
    const end = g.r.len[g.r.len.length - 1];
    if (g.s >= end) {
      glide = null;
      g.done();
      return;
    }
    const p = at(g.r, g.s);
    const ahead = at(g.r, Math.min(end, g.s + 8));
    const dx = ahead.x - p.x;
    const dz = ahead.z - p.z;
    const l = Math.hypot(dx, dz) || 1;
    const fx = dx / l;
    const fz = dz / l;
    const t = car.body.translation();
    const v = car.body.linvel();
    // Offset sideways by `lane` metres (sign picked by eye).
    car.body.setTranslation({ x: p.x - fz * g.lane, y: t.y, z: p.z + fx * g.lane }, true);
    car.body.setRotation(yawQ.setFromAxisAngle(UP, Math.atan2(fx, fz)), true);
    car.body.setLinvel({ x: fx * g.speed, y: Math.min(v.y, 2), z: fz * g.speed }, true);
    car.body.setAngvel({ x: 0, y: 0, z: 0 }, true);
  }

  // Frame wrapper.
  let lastTime: number | null = null;
  let progsBefore = 0;
  let lastBodies = 0;
  let lastInst = 0;
  let lastHeap = 0;
  let lastPr = renderer.getPixelRatio();
  let lastCamNaN = false;
  let lastW = renderer.domElement.width;
  const setLoop = renderer.setAnimationLoop.bind(renderer);
  // Bench mode drives the frame callback itself at a fixed 60 Hz from a MessageChannel loop: an occluded or hidden
  // window throttles rAF (seen: 15 Hz, then 2 Hz), which makes intervals meaningless, but CPU time and GPU timer
  // queries per frame stay valid. Real rAF frames are skipped meanwhile.
  let frameFn: ((time: number) => void) | null = null;
  let benching = false;
  let lastRealTime = 0;
  // After a bench the synthetic clock is ahead of rAF; main.ts must never see time run backwards (a negative dt
  // turns the chase camera's exp() smoothing into Infinity/NaN and the whole view goes black for good).
  let timeOffset = 0;
  let paced = false;
  let lastWall = 0;
  renderer.setAnimationLoop = (cb: XRFrameRequestCallback | null) => {
    if (!cb) return setLoop(null);
    setLoop((time: number) => {
      lastRealTime = time;
      if (!benching) frameFn!(time + timeOffset);
    });
    frameFn = (time: number, frame?: XRFrame) => {
      const simDt = lastTime === null ? 16.7 : time - lastTime;
      lastTime = time;
      stepGlide(simDt / 1000);
      // Paced bench: record the wall-clock interval (what a player feels) while the game sees a fixed 60 Hz clock.
      const wall = performance.now();
      const interval = benching && paced && lastWall ? wall - lastWall : simDt;
      lastWall = wall;
      drewFrame = false;
      physMs = 0;
      renderMs = 0;
      steps = 0;
      if (!recording) renderKB = physKB = frameKB = 0;
      progsBefore = renderer.info.programs?.length ?? 0;
      let q: WebGLQuery | null = null;
      if (timerExt && recording && pending.length < 600) {
        q = freeQueries.pop() ?? gl.createQuery();
        gl.beginQuery(timerExt.TIME_ELAPSED_EXT, q!);
      }
      const h0 = heap();
      const t0 = performance.now();
      cb(time, frame as XRFrame);
      const cpu = performance.now() - t0;
      if (recording) frameKB += Math.max(0, heap() - h0) / 1024;
      if (q) {
        gl.endQuery(timerExt!.TIME_ELAPSED_EXT);
        pending.push({ q, frame: recording && drewFrame ? n : -1 });
      }
      pollGpu();

      // A capped game on a fast display skips rAF callbacks. The default
      // framebuffer can be cleared by the browser between actual draws.
      // Count each presented interval once, including the skipped time.
      if (!drewFrame) {
        skippedMs += interval;
        return;
      }
      const dt = interval + skippedMs;
      skippedMs = 0;
      const camNaN = Number.isNaN(ctx.camera.matrixWorld.elements[12] + ctx.camera.matrixWorld.elements[0]);
      if (camNaN !== lastCamNaN) log(camNaN ? 'CAMERA MATRIX NaN (view goes black)' : 'camera matrix finite again');
      lastCamNaN = camNaN;
      const pr = renderer.getPixelRatio();
      const w = renderer.domElement.width;
      if (pr !== lastPr || w !== lastW) {
        log(`canvas ${lastW}→${w}px, pixelRatio ${lastPr}→${pr}`);
        lastPr = pr;
        lastW = w;
      }
      if (!recording) return;
      const black = blackOn ? blackScore() : 0;
      if (black > BLACK_FRACTION) {
        blackFrames++;
        // Up to 16 shots, at least 1.5 s apart, so separate incidents each get one.
        const now = performance.now();
        if (blackShots.length < 16 && now - lastShot > 1500) {
          lastShot = now;
          blackShots.push(`${Math.round(now - sessionStart)}ms ${districtAt(car.body.translation().x, car.body.translation().z)} ${grab()}`);
        }
      }
      const progs = renderer.info.programs?.length ?? 0;
      const bodies = bodyCount();
      const inst = instCount();
      const h = heap();
      if (lastHeap && h < lastHeap - 1e6) {
        gcCount++;
        gcFreedMB += (lastHeap - h) / 1e6;
      } else if (lastHeap && h > lastHeap) allocMB += (h - lastHeap) / 1e6;
      const i = n;
      if (i < CAP) {
        dtA[i] = dt;
        cpuA[i] = cpu;
        physA[i] = physMs;
        renderA[i] = renderMs;
        callsA[i] = renderer.info.render.calls;
        trisA[i] = renderer.info.render.triangles;
        stepsA[i] = steps;
        const p = car.body.translation();
        xA[i] = p.x;
        zA[i] = p.z;
        instA[i] = inst;
        bodiesA[i] = bodies;
        n++;
      }
      recentCpu[recentI % recent.length] = cpu;
      recent[recentI++ % recent.length] = dt;
      if (recentI % 30 === 0) {
        const k = Math.min(recentI, recent.length);
        median = Float32Array.from(recent.subarray(0, k)).sort()[k >> 1];
        cpuMedian = Float32Array.from(recentCpu.subarray(0, k)).sort()[k >> 1];
      }
      const newProgs = progs - progsBefore;
      if (newProgs > 0) {
        const list = renderer.info.programs!.slice(-newProgs).map((p) => (p as unknown as { type: string }).type);
        const pos = car.body.translation();
        log(`compiled ${list.join(', ')} at ${Math.round(pos.x)},${Math.round(pos.z)} cpu ${cpu.toFixed(1)}ms`);
      }
      if (physMs > 5) log(`physics ${physMs.toFixed(1)}ms in ${steps} step(s), bodies ${bodies}`);
      // A throttled rAF (occluded window, ~15 Hz) makes every interval look like a spike; judge CPU time then.
      const dtSpike = median < 25 && (dt > SPIKE_ABS || dt > 2 * median);
      if (dtSpike || cpu > Math.max(2 * cpuMedian + 2, 16) || newProgs > 0 || black > BLACK_FRACTION) {
        const pos = car.body.translation();
        const now = performance.now() - sessionStart;
        const lt = longTasks.length ? longTasks[longTasks.length - 1] : null;
        spikes.push({
          frame: i, t: Math.round(now), dt: +dt.toFixed(1), cpu: +cpu.toFixed(1), phys: +physMs.toFixed(1), render: +renderMs.toFixed(1), steps,
          calls: renderer.info.render.calls, tris: renderer.info.render.triangles, progs, newProgs,
          geoms: renderer.info.memory.geometries, texs: renderer.info.memory.textures,
          heapMB: +(h / 1e6).toFixed(1), heapDeltaMB: +((h - lastHeap) / 1e6).toFixed(2), pr,
          x: Math.round(pos.x), z: Math.round(pos.z), district: districtAt(pos.x, pos.z),
          bodies, bodiesDelta: bodies - lastBodies, inst, instDelta: inst - lastInst, black: +black.toFixed(2),
          longTask: lt && now - lt.t < 200 ? lt.ms : 0,
        });
      }
      lastBodies = bodies;
      lastInst = inst;
      lastHeap = h;
    };
  };
  // paced: frames start on a 60 Hz wall-clock grid (spinning on postMessage in between), so the GPU queue drains
  // like it would under vsync and the recorded interval is the real frame time; unpaced runs as fast as possible.
  function bench(name: string | number[], speed = 16, pace = true, maxFrames = 20000): Promise<ReturnType<typeof report>> {
    const ch = new MessageChannel();
    paced = pace;
    lastWall = 0;
    let due = performance.now();
    let t = lastRealTime + timeOffset;
    let frames = 0;
    let done = false;
    benching = true;
    start();
    return new Promise((resolve, reject) => {
      void route(name, speed).then(() => (done = true), error => {
        ch.port1.close();
        ch.port2.close();
        benching = false;
        recording = false;
        timeOffset = t - lastRealTime;
        reject(error);
      });
      ch.port1.onmessage = () => {
        if (done || frames++ >= maxFrames) {
          ch.port1.close();
          ch.port2.close();
          benching = false;
          timeOffset = t - lastRealTime;
          if (!done) api.stopRoute();
          // Freeze the sample before rAF takes over. Only the last GPU
          // queries may still arrive during the wait.
          const sample = stop();
          const began = sessionStart;
          setTimeout(() => {
            pollGpu();
            if (timerExt && sessionStart === began) sample.gpuMs = stats(gpuA, n);
            resolve(sample);
          }, 500);
          return;
        }
        const now = performance.now();
        if (paced && now < due) {
          frames--;
          ch.port2.postMessage(0);
          return;
        }
        // Next slot on the 60 Hz grid; a frame that overran skips to the following slot, like vsync.
        due += 1000 / 60;
        if (due < now) due = now + (1000 / 60 - ((now - due) % (1000 / 60)));
        t += 1000 / 60;
        frameFn!(t);
        ch.port2.postMessage(0);
      };
      ch.port2.postMessage(0);
    });
  }

  // Fixed 60 Hz frames, unpaced, from a MessageChannel loop: long QA runs (__s6.autodrive) in a hidden pane, where
  // rAF drops to ~2 Hz and the shift's clocks would outrun the capped physics. __perf.clock(false) hands back to rAF.
  let clockStop = false;
  function clock(on = true) {
    if (!on) return void (clockStop = true);
    if (benching) return;
    const ch = new MessageChannel();
    let t = lastRealTime + timeOffset;
    clockStop = false;
    benching = true;
    paced = false;
    ch.port1.onmessage = () => {
      if (clockStop) {
        benching = false;
        timeOffset = t - lastRealTime;
        return;
      }
      t += 1000 / 60;
      frameFn!(t);
      ch.port2.postMessage(0);
    };
    ch.port2.postMessage(0);
  }

  function start() {
    n = 0;
    skippedMs = 0;
    for (const q of pending) q.frame = -1;
    gpuA.fill(NaN);
    spikes.length = events.length = longTasks.length = blackShots.length = 0;
    blackFrames = gcCount = gcFreedMB = allocMB = 0;
    renderKB = physKB = frameKB = 0;
    recentI = 0;
    rescan();
    lastBodies = bodyCount();
    lastInst = instCount();
    lastHeap = heap();
    sessionStart = performance.now();
    recording = true;
  }
  function report() {
    const secs = (performance.now() - sessionStart) / 1000;
    const frame = stats(dtA, n);
    return {
      url: location.search,
      seconds: Math.round(secs),
      frames: n,
      fps: Math.round((n / secs) * 10) / 10,
      canvas: `${renderer.domElement.width}x${renderer.domElement.height} @pr ${renderer.getPixelRatio()} (dpr ${devicePixelRatio})`,
      frameMs: frame,
      cpuMs: stats(cpuA, n),
      physicsMs: stats(physA, n),
      physicsStepsPerFrame: stats(stepsA, n),
      renderSubmitMs: stats(renderA, n),
      gpuMs: timerExt ? stats(gpuA, n) : 'EXT_disjoint_timer_query_webgl2 unavailable',
      calls: stats(callsA, n),
      tris: stats(trisA, n),
      programs: renderer.info.programs?.length,
      memory: { ...renderer.info.memory },
      heapMB: Math.round(heap() / 1e6),
      allocKBperFrame: { frame: Math.round(frameKB / n), render: Math.round(renderKB / n), physics: Math.round(physKB / n) },
      gc: { count: gcCount, freedMB: Math.round(gcFreedMB), allocMBperSec: Math.round((allocMB / secs) * 10) / 10 },
      over33: Array.from(dtA.subarray(0, n)).filter((v) => v > 33.4).length,
      over50: Array.from(dtA.subarray(0, n)).filter((v) => v > 50).length,
      blackFrames,
      blackCheck: blackOn,
      spikeCount: spikes.length,
      longTasks: longTasks.slice(0, 40),
      events: events.slice(0, 120),
      bodies: bodyCount(),
      inst: instCount(),
    };
  }
  function stop() {
    recording = false;
    return report();
  }
  async function route(name: string | number[], speed = 16, lane = 2): Promise<void> {
    if (!graph) throw new Error('no road graph');
    const nodes = typeof name === 'string' ? ROUTES[name] : name;
    const r = buildRoute(nodes);
    const first = r.pts[0];
    // The start may be in an unloaded tile: wait for its colliders before dropping the car there.
    await cityStream.placeAt(first.x, first.z);
    car.body.setTranslation({ x: first.x, y: first.y + 1, z: first.z }, true);
    car.body.setLinvel({ x: 0, y: 0, z: 0 }, true);
    return new Promise<void>((done) => (glide = { r, s: 0, speed, lane, done }));
  }
  async function run(name: string | number[], speed = 16) {
    start();
    try {
      await route(name, speed);
    } finally {
      recording = false;
    }
    return stop();
  }
  // What a player gets: real rAF intervals, young GCs and long tasks only, no timer queries or per-frame bookkeeping.
  // performance.memory is cached and coarse, so garbage is estimated from the number of young GCs (heap drops) times
  // the young generation's size, measured right after with a known allocation (V8 resizes it as it goes).
  async function lite(name: string | number[] = 'dense', speed = 16) {
    const fr: number[] = [];
    let on = true;
    let gcs = 0;
    let last = heap();
    const longs: number[] = [];
    const obs = new PerformanceObserver((l) => l.getEntries().forEach((e) => longs.push(Math.round(e.duration))));
    obs.observe({ type: 'longtask' });
    const loop = (t: number) => {
      if (!on) return;
      fr.push(t);
      const h = heap();
      if (h < last - 1e6) gcs++;
      last = h;
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
    const t0 = performance.now();
    try {
      await route(name, speed);
    } finally {
      on = false;
      obs.disconnect();
    }
    const secs = (performance.now() - t0) / 1000;
    const sink: number[][] = [];
    let calib = 0;
    let calibGcs = 0;
    last = heap();
    for (const c0 = performance.now(); performance.now() - c0 < 1500; calib++) {
      sink[calib & 7] = new Array(126).fill(0); // ~0.53 KB with pointer compression
      const h = heap();
      if (h < last - 1e6) calibGcs++;
      last = h;
    }
    const youngMB = calibGcs ? (calib * 0.528) / 1024 / calibGcs : NaN;
    const d = fr.slice(1).map((t, i) => t - fr[i]);
    const s = Float64Array.from(d).sort();
    const r = (v: number) => Math.round(v * 10) / 10;
    const over = (x: number) => d.filter((v) => v > x).length;
    return {
      canvas: `${renderer.domElement.width}x${renderer.domElement.height}`, route: typeof name === 'string' ? `${name} ${api.routeLength(name)} m` : 'custom',
      secs: r(secs), fps: r(d.length / secs),
      p50: r(pct(s, 50)), p95: r(pct(s, 95)), p99: r(pct(s, 99)), max: r(s[s.length - 1]),
      over33: over(33.4), over28: over(28), over20: over(20), gcs, youngMB: r(youngMB), garbageMBs: r((gcs * youngMB) / secs), longTasks: longs,
    };
  }

  const api = {
    ctx, start, stop, report, route, run, lite, bench, clock, routes: ROUTES,
    // Frames whose GPU time is over `k`× the session median, with position and agent counts (GPU results arrive late,
    // so these can't go in the live spike log).
    gpuSpikes: (k = 2) => {
      const g = stats(gpuA, n);
      const out = [];
      for (let i = 0; i < n; i++) {
        if (!(gpuA[i] > k * g.p50)) continue;
        out.push({ frame: i, gpu: +gpuA[i].toFixed(1), cpu: +cpuA[i].toFixed(1), calls: callsA[i], tris: trisA[i], x: Math.round(xA[i]), z: Math.round(zA[i]), district: districtAt(xA[i], zA[i]), inst: instA[i], bodies: bodiesA[i] });
      }
      return out;
    },
    // GPU and CPU averages per district along the session.
    byDistrict: () => {
      const acc: Record<string, { frames: number; gpu: number; gpuN: number; cpu: number; calls: number; tris: number }> = {};
      for (let i = 0; i < n; i++) {
        const d = (acc[districtAt(xA[i], zA[i])] ??= { frames: 0, gpu: 0, gpuN: 0, cpu: 0, calls: 0, tris: 0 });
        d.frames++;
        d.cpu += cpuA[i];
        d.calls += callsA[i];
        d.tris += trisA[i];
        if (!Number.isNaN(gpuA[i])) {
          d.gpu += gpuA[i];
          d.gpuN++;
        }
      }
      const r = (v: number) => Math.round(v * 10) / 10;
      return Object.fromEntries(Object.entries(acc).map(([k, d]) => [k, { frames: d.frames, gpu: r(d.gpu / d.gpuN), cpu: r(d.cpu / d.frames), calls: Math.round(d.calls / d.frames), ktris: Math.round(d.tris / d.frames / 1000) }]));
    },
    spikes: () => spikes.map((s) => ({ ...s, gpu: Number.isNaN(gpuA[s.frame]) ? null : +gpuA[s.frame].toFixed(1) })),
    blackShots: () => blackShots,
    black: (on: boolean) => (blackOn = on),
    routeLength: (name: string) => Math.round(buildRoute(ROUTES[name]).len.at(-1)!),
    stopRoute: () => {
      const g = glide;
      glide = null;
      g?.done();
    },
  };
  (window as unknown as { __perf: typeof api }).__perf = api;
  installPassTimer(renderer, post);
  return api;
}

// Per-pass GPU (timer queries) and CPU times plus real rAF intervals, separate from the frame timer above (one
// TIME_ELAPSED query can be open at a time, so don't record both at once):
//   __gp.start(); await __perf.route('dense'); __gp.stop(); __gp.report()     (start(false): CPU/intervals only)
function installPassTimer(renderer: THREE.WebGLRenderer, post: Post) {
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const ext = gl.getExtension('EXT_disjoint_timer_query_webgl2') as { TIME_ELAPSED_EXT: number; GPU_DISJOINT_EXT: number } | null;
  const composer = post.composer;
  type Open = { q: WebGLQuery; l: string; f: number };
  const pending: Open[] = [];
  const free: WebGLQuery[] = [];
  let active: Open | null = null;
  let frame = 0;
  let on = false;
  let gpuOn = true;
  let lastT = 0;
  const gpu: Record<number, Record<string, number>> = {};
  const cpu: Record<number, Record<string, number>> = {};
  const ints: number[] = [];
  const begin = (l: string) => {
    if (!on || !gpuOn || !ext) return;
    if (active) end();
    const q = free.pop() ?? gl.createQuery()!;
    gl.beginQuery(ext.TIME_ELAPSED_EXT, q);
    active = { q, l, f: frame };
  };
  const end = () => {
    if (!active) return;
    gl.endQuery(ext!.TIME_ELAPSED_EXT);
    pending.push(active);
    active = null;
  };
  const addCpu = (l: string, ms: number) => {
    if (!on) return;
    const c = (cpu[frame] ??= {});
    c[l] = (c[l] ?? 0) + ms;
  };
  const poll = () => {
    if (!pending.length) return;
    const dis = gl.getParameter(ext!.GPU_DISJOINT_EXT);
    while (pending.length) {
      const p = pending[0];
      if (!gl.getQueryParameter(p.q, gl.QUERY_RESULT_AVAILABLE)) break;
      const ms = (gl.getQueryParameter(p.q, gl.QUERY_RESULT) as number) / 1e6;
      pending.shift();
      free.push(p.q);
      if (dis) continue;
      const g = (gpu[p.f] ??= {});
      g[p.l] = (g[p.l] ?? 0) + ms;
    }
  };
  composer.passes.forEach((p, i) => {
    const name = p.name + i;
    const orig = p.render.bind(p);
    p.render = (...a: Parameters<typeof orig>) => {
      const t = performance.now();
      begin(name);
      orig(...a);
      end();
      addCpu('c_' + name, performance.now() - t);
    };
  });
  const sm = renderer.shadowMap;
  const smr = sm.render.bind(sm);
  sm.render = (...a: Parameters<typeof smr>) => {
    const t = performance.now();
    const prev = active?.l;
    end();
    begin('shadow');
    smr(...a);
    end();
    if (prev) begin(prev);
    addCpu('c_shadow', performance.now() - t);
  };
  const cr = composer.render.bind(composer);
  composer.render = (dt?: number) => {
    poll();
    frame++;
    const t = performance.now();
    cr(dt);
    end();
    addCpu('c_composer', performance.now() - t);
  };
  const loop = (t: number) => {
    if (on && lastT) ints.push(t - lastT);
    lastT = t;
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
  const st = (a: number[]) => {
    if (!a.length) return null;
    const s = [...a].sort((x, y) => x - y);
    const q = (p: number) => +s[Math.min(s.length - 1, Math.floor(p * s.length))].toFixed(2);
    return { avg: +(a.reduce((x, y) => x + y, 0) / a.length).toFixed(2), p50: q(0.5), p95: q(0.95), p99: q(0.99), max: q(1) };
  };
  const agg = (obj: Record<number, Record<string, number>>) => {
    const frames = Object.keys(obj).map(Number).sort((a, b) => a - b).slice(0, -3).map((f) => obj[f]);
    const labels = new Set<string>();
    frames.forEach((f) => Object.keys(f).forEach((k) => labels.add(k)));
    const out: Record<string, ReturnType<typeof st>> = {};
    for (const l of labels) out[l] = st(frames.map((f) => f[l] ?? 0));
    return { out, frames };
  };
  const api = {
    start(withGpu = true) {
      gpuOn = withGpu;
      for (const k in gpu) delete gpu[k];
      for (const k in cpu) delete cpu[k];
      ints.length = 0;
      on = true;
    },
    stop() {
      on = false;
    },
    report() {
      const g = agg(gpu);
      const c = agg(cpu);
      const total = st(g.frames.map((f) => Object.values(f).reduce((a, b) => a + b, 0)));
      const sum = ints.reduce((a, b) => a + b, 0);
      return { gpu: { ...g.out, total }, cpu: c.out, interval: st(ints), fps: +((1000 * ints.length) / sum).toFixed(1), over33: ints.filter((x) => x > 33.4).length, n: ints.length };
    },
  };
  (window as unknown as { __gp: typeof api }).__gp = api;
}

// S6 view check without driving (dev server only):
//   __s6.cutscene('spot', 'A_cut_iskele')   teleports next to the anchor, then plays a two-beat sample scene
//   __s6.cutscene('balcony')                at the door anchor with a balcony nearest the car
//   __s6.cutscene('incar')                  __s6.door()  / __s6.door('kapici' | 'basket')  at the nearest door anchor
//   __s6.autodrive(true)                    QA autopilot: drives the honest route to the shift's live target (pickup,
//                                           bread stop, job waypoint, door), stops in the zone, honks for korna,
//                                           backs up when stuck. __s6.autodrive(false) hands the wheel back.
//   __s6.stories({ nermin: 2, done: ['torun'] })   = missions/stories.ts devStories
export function installS6Debug(
  g: { cutscene: CutscenePlayer; doorFigure: DoorFigure; markers: Markers; shift: Shift },
  carRef: Car, graph: WorldGraph, world: RAPIER.World, teleport: (x: number, z: number) => void,
) {
  const car = carRef.model.group;
  const heading = () => {
    const f = new THREE.Vector3(0, 0, 1).applyQuaternion(car.quaternion);
    return Math.atan2(f.x, f.z);
  };
  const nearestDoor = (balcony: boolean) =>
    anchorsNear(car.position.x, car.position.z, 2000, 'door').find((a) => a.type === 'door' && (!balcony || a.balcony)) ??
    anchorsByType('door').find((a) => !balcony || a.balcony);
  const auto = createAutodrive(g, carRef, graph, world, heading);
  const api = {
    autodrive: auto.set,
    autoLog: auto.log,
    teleport, // __s6.teleport(x, z): stage the car where a cutscene shot would have it in the way
    stories: devStories,
    cutscene(template: CutsceneTemplate = 'spot', anchorId?: string) {
      const id = anchorId ?? (template === 'balcony' || template === 'door' ? nearestDoor(template === 'balcony')?.id : undefined);
      const a = id ? anchorById(id) : undefined;
      if (a && template !== 'incar') teleport(a.p[0], a.p[2]);
      const scene = {
        id: 'dev', template, anchor: id,
        beats: [
          { speaker: 'customer_f', role: 'customer', label: { en: 'Customer', tr: 'Müşteri' }, line: { en: 'There you are! Come on, quick.', tr: 'Geldin mi? Hadi, çabuk.' } },
          { speaker: 'yoldas', label: { en: 'YOLDAŞ', tr: 'YOLDAŞ' }, line: { en: 'Delivered. Applause, please.', tr: 'Teslim ettik. Alkış lütfen.' } },
        ],
      };
      setTimeout(() => g.cutscene.play({ scene, doorAnchor: id }, () => console.info('[s6] cutscene done')), 400);
      return id ?? null;
    },
    door(spot: 'door' | 'kapici' | 'basket' = 'door') {
      const a = nearestDoor(spot === 'basket');
      g.doorFigure.show(
        { anchor: a?.id ?? null, spot, archetype: 'kadin', speaker: 'customer_f', label: { en: 'Ayşe Hanım', tr: 'Ayşe Hanım' }, line: { en: 'Thanks, take it easy.', tr: 'Sağ ol, kolay gelsin.' } },
        { x: car.position.x, y: car.position.y, z: car.position.z }, { heading: heading() },
      );
      return a?.id ?? null;
    },
  };
  (window as unknown as { __s6: typeof api }).__s6 = api;
}

// ---------------------------------------------------------------------------------------------------------------
// QA autopilot: pure pursuit along the honest route (routeLeg, so YOLDAŞ lies never steer it) to the live target.
const AP_STEP = 4; // m between path samples
const AP_REPLAN = 1; // s between off-route checks
const AP_OFF = 8; // m from the planned line before replanning (mid-junction replans pick the wrong street)
const AP_VMAX = 11; // m/s
const AP_STOP_DECEL = 2.2; // m/s²: braking curve toward the zone
const AP_ZONE = 4.5; // m from the zone centre (zone radius 6) where the car stops
const AP_STUCK_T = 1.6; // s pushing at < 0.7 m/s before backing up
const AP_BACK_T = 1.4; // s of reverse
const AP_MAX_DT = 5 / 60; // main.ts MAX_STEPS_PER_FRAME × PHYSICS_DT
const AP_PROBE = 25; // m: obstacle ray toward the lookahead point (traffic, walls)
const AP_GAP = 5; // m kept to an obstacle ahead
const AP_BLOCKED_T = 10; // s waiting behind an obstacle before backing up anyway
const AP_PASS_AFTER = 2.5; // s blocked before swinging into the other lane to pass (parked / stopped vehicles)
const AP_PASS_T = 6; // s spent in the other lane

function createAutodrive(
  g: { markers: Markers; shift: Shift }, carRef: Car, graph: WorldGraph, world: RAPIER.World, heading: () => number,
) {
  const car = carRef.model.group;
  const ray = new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: 1 });
  let blockedT = 0;
  let passT = 0;
  // Free metres toward (x, z), from just ahead of the bumper at bonnet height.
  const clearance = (x: number, z: number): number => {
    const dx = x - car.position.x, dz = z - car.position.z;
    const l = Math.hypot(dx, dz) || 1;
    const h = heading();
    ray.origin = { x: car.position.x + Math.sin(h) * 2.6, y: car.position.y + 0.9, z: car.position.z + Math.cos(h) * 2.6 };
    // Pitched with the car, so a slope ahead is not an obstacle.
    const pitch = new THREE.Vector3(0, 0, 1).applyQuaternion(car.quaternion).y;
    ray.dir = { x: dx / l, y: pitch, z: dz / l };
    const hit = world.castRay(ray, AP_PROBE, true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS, undefined, undefined, carRef.body);
    return hit ? hit.timeOfImpact : AP_PROBE;
  };
  let target: Place | null = null;
  const set0 = g.markers.set.bind(g.markers);
  g.markers.set = (place, kind) => {
    target = place;
    replanIn = 0;
    set0(place, kind);
  };
  let pts: { x: number; z: number }[] = [];
  let idx = 0;
  let replanIn = 0;
  let stuckT = 0;
  let backT = 0;
  let backs = 0;
  let honkIn = 0;
  const log: string[] = [];
  const note = (m: string) => {
    log.push(`${Math.round(performance.now() / 100) / 10}s ${m}`);
    if (log.length > 200) log.shift();
  };

  function plan(p: Place) {
    const from = carPos(graph, car.position.x, car.position.z, heading());
    const path: number[] = [];
    routeLeg(graph, from, p, path);
    const out: { x: number; z: number }[] = [];
    const side = passT > 0 ? 0.8 : -1; // right lane; passing: most of the way into the oncoming one
    const lane = (edge: number, forward: boolean) => (forward ? side : -side) * (graph.edges[edge].width / 4);
    const walk = (edge: number, t0: number, t1: number) => {
      const len = graph.edges[edge].length * Math.abs(t1 - t0);
      const n = Math.max(1, Math.ceil(len / AP_STEP));
      const lat = lane(edge, t1 >= t0);
      for (let i = 0; i <= n; i++) {
        const s = graph.sample(edge, t0 + ((t1 - t0) * i) / n, lat);
        out.push({ x: s.x, z: s.z });
      }
    };
    let n = from.toward;
    const e0 = graph.edges[from.edge];
    if (path[0] === from.edge) n = graph.other(path.shift()!, n); // turn round here
    if (path.length === 0 && from.edge === p.edge) walk(from.edge, from.t, p.t);
    else {
      walk(from.edge, from.t, n === e0.b ? 1 : 0);
      path.forEach((e, i) => {
        const ed = graph.edges[e];
        const startT = ed.a === n ? 0 : 1;
        walk(e, startT, i === path.length - 1 && e === p.edge ? p.t : 1 - startT);
        n = graph.other(e, n);
      });
    }
    // End halfway between the road centre and the place: the place may sit across the road from the lane we come in
    // on, and the halfway point is inside its zone either way without a sharp last turn onto the far curb.
    const c = graph.sample(p.edge, p.t, 0);
    out.push({ x: (c.x + p.x) / 2, z: (c.z + p.z) / 2 });
    pts = out;
    idx = 0;
  }

  function steerTo(x: number, z: number): number {
    const h = heading();
    const fx = Math.sin(h), fz = Math.cos(h);
    const dx = x - car.position.x, dz = z - car.position.z;
    const alpha = Math.atan2(dx * fz - dz * fx, dx * fx + dz * fz); // + = target on the left
    return Math.max(-1, Math.min(1, alpha * 1.8));
  }

  function drive(frameDt: number): Partial<DriveInput> {
    // Timers run on simulated time: at low frame rates main.ts steps at most AP_MAX_DT of physics per frame.
    const dt = Math.min(frameDt, AP_MAX_DT);
    const st = g.shift.state;
    const o = st.order;
    if ((st.phase !== 'driving' && st.phase !== 'ftue') || !target || st.cutscene) return { steer: 0, throttle: 0, brake: 0 };
    const cx = car.position.x, cz = car.position.z;
    if (replanIn <= 0) {
      plan(target);
      replanIn = AP_REPLAN;
    } else if ((replanIn -= dt) <= 0) {
      replanIn = AP_REPLAN;
      const near = pts.slice(idx, idx + 15).reduce((m, p) => Math.min(m, Math.hypot(p.x - cx, p.z - cz)), Infinity);
      if (near > AP_OFF) {
        note('off route, replan');
        plan(target);
      }
    }
    const v = carRef.stats.speed;
    const dEnd = Math.hypot(target.x - cx, target.z - cz);

    // Korna twist: stand at the door and honk, again every few seconds until the customer comes down.
    if (o?.offer.twist === 'korna' && o.phase === 'toDropoff' && target === o.offer.dropoff && dEnd < 8 && v < 1) {
      if ((honkIn -= dt) <= 0) {
        honkIn = 4;
        note('honk');
        dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyH' }));
        setTimeout(() => dispatchEvent(new KeyboardEvent('keyup', { code: 'KeyH' })), 300);
      }
    }

    if (backT > 0) {
      backT -= dt;
      const s = pts.length ? -steerTo(pts[Math.min(idx + 2, pts.length - 1)].x, pts[Math.min(idx + 2, pts.length - 1)].z) : 0;
      return { steer: s, throttle: 0, brake: 1, handbrake: false };
    }

    // Nearest sample ahead of the last one (small window so loops don't jump), then the lookahead point.
    let best = idx, bestD = Infinity;
    for (let i = idx; i < Math.min(pts.length, idx + 15); i++) {
      const d = Math.hypot(pts[i].x - cx, pts[i].z - cz);
      if (d < bestD) [best, bestD] = [i, d];
    }
    idx = best;
    const look = 5 + 0.5 * v;
    let li = idx;
    while (li < pts.length - 1 && Math.hypot(pts[li].x - cx, pts[li].z - cz) < look) li++;
    const steer = steerTo(pts[li].x, pts[li].z);

    // Remaining distance along the path, and the sharpest turn in the next ~30 m.
    let rem = 0;
    for (let i = idx; i < pts.length - 1; i++) rem += Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].z - pts[i].z);
    rem = Math.max(rem, dEnd);
    let turn = 0;
    for (let i = idx + 1; i < Math.min(pts.length - 1, idx + 8); i++) {
      const a1 = Math.atan2(pts[i].x - pts[i - 1].x, pts[i].z - pts[i - 1].z);
      const a2 = Math.atan2(pts[i + 1].x - pts[i].x, pts[i + 1].z - pts[i].z);
      let d = Math.abs(a2 - a1);
      if (d > Math.PI) d = 2 * Math.PI - d;
      turn = Math.max(turn, d);
    }
    let vT = Math.min(AP_VMAX, Math.max(4, AP_VMAX - 12 * turn), Math.sqrt(2 * AP_STOP_DECEL * Math.max(0, rem - AP_ZONE)));
    if (Math.abs(steer) > 0.8) vT = Math.min(vT, 5);
    const free = clearance(pts[li].x, pts[li].z);
    const blocked = free < Math.min(AP_PROBE, dEnd);
    if (blocked) vT = Math.min(vT, Math.sqrt(2 * 3 * Math.max(0, free - AP_GAP)));
    blockedT = blocked && v < 0.7 ? blockedT + dt : 0;
    if (passT > 0 && (passT -= dt) <= 0) replanIn = 0;
    if (blockedT > AP_PASS_AFTER && passT <= 0 && dEnd > 15) {
      passT = AP_PASS_T;
      backT = 1; // room to swing out first
      replanIn = 0;
      note('passing');
    }
    if (dEnd < AP_ZONE) vT = 0;
    const throttle = vT > v ? Math.min(1, (vT - v) * 0.4 + 0.15) : 0;
    const brake = v > vT + 0.8 || (vT === 0 && v > 0.3) ? Math.min(1, (v - vT) * 0.3 + 0.2) : 0;
    // Brake must not become reverse when standing still in the zone.
    const vLong = carRef.stats.vLong;
    const brakeOut = vLong < 1 ? 0 : brake;

    if (throttle > 0.3 && v < 0.7) stuckT += dt;
    else stuckT = Math.max(0, stuckT - dt);
    if (stuckT > AP_STUCK_T || blockedT > AP_BLOCKED_T) {
      stuckT = blockedT = 0;
      backs++;
      note(`stuck at ${cx.toFixed(0)},${cz.toFixed(0)} → reverse #${backs}`);
      if (backs >= 4) {
        backs = 0;
        note('reset to road');
        queueReset();
      } else backT = AP_BACK_T;
      if (passT > 0) passT = AP_PASS_T + AP_BACK_T;
      replanIn = AP_BACK_T + 0.1;
    } else if (v > 3) backs = 0;
    return { steer, throttle, brake: brakeOut, handbrake: false };
  }

  return {
    set(on: boolean) {
      inputOverride.fn = on ? drive : null;
      replanIn = 0;
      note(on ? 'on' : 'off');
      return on;
    },
    log: () => log.slice(),
  };
}
