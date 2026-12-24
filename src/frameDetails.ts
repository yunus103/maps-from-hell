import type { WebGLRenderer } from 'three';

// ?fps=detail. One optional asynchronous query at a time, sampled every fourth
// draw. Never wait for the GPU. ?perf owns the query target when enabled.
function gpuSampler(renderer: WebGLRenderer) {
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const extension = () => gl.getExtension('EXT_disjoint_timer_query_webgl2') as
    { TIME_ELAPSED_EXT: number; GPU_DISJOINT_EXT: number } | null;
  let ext = extension();
  let query: WebGLQuery | null = null;
  let frame = 0, total = 0, count = 0;
  function reset() {
    if (query && !gl.isContextLost()) gl.deleteQuery(query);
    query = null;
    frame = total = count = 0;
  }
  renderer.domElement.addEventListener('webglcontextlost', () => {
    ext = null;
    query = null;
    reset();
  });
  renderer.domElement.addEventListener('webglcontextrestored', () => { ext = extension(); });
  return {
    reset,
    begin() {
      if (!ext || frame++ % 4 !== 0) return false;
      if (query) {
        if (!gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return false;
        if (!gl.getParameter(ext.GPU_DISJOINT_EXT)) {
          total += gl.getQueryParameter(query, gl.QUERY_RESULT) / 1e6;
          count++;
        }
      } else {
        query = gl.createQuery();
        if (!query) return false;
        gl.getParameter(ext.GPU_DISJOINT_EXT); // clear a stale flag before the first sample
      }
      gl.beginQuery(ext.TIME_ELAPSED_EXT, query);
      return true;
    },
    end() {
      if (ext) gl.endQuery(ext.TIME_ELAPSED_EXT);
    },
    average: () => count ? (total / count).toFixed(1) : '—',
  };
}

// Wall time on the main thread includes driver waits. Physics and draw
// submission are subsets of it. GPU time can overlap all three.
export function createFrameDetails(renderer: WebGLRenderer, allowGpu: boolean) {
  const gpu = allowGpu ? gpuSampler(renderer) : null;
  let start = 0, physicsStart = 0, drawStart = 0, querying = false;
  let frames = 0, main = 0, physics = 0, draw = 0, steps = 0;
  let peak = 0, peakScene = '', peakPhysics = 0, peakDraw = 0, peakPlace = 0;
  let physicsMs = 0, stepCount = 0, placeMs = 0;
  function reset() {
    frames = main = physics = draw = steps = 0;
    peak = peakPhysics = peakDraw = peakPlace = 0;
    peakScene = '';
    gpu?.reset();
  }
  return {
    reset,
    begin() {
      physicsMs = stepCount = placeMs = 0;
      start = performance.now();
    },
    physicsStart() { physicsStart = performance.now(); },
    physicsEnd(n: number) {
      physicsMs = performance.now() - physicsStart;
      stepCount = n;
    },
    placed(ms: number) { placeMs += ms; },
    drawStart() {
      querying = gpu?.begin() ?? false;
      drawStart = performance.now();
    },
    drawEnd(scene: string) {
      const now = performance.now();
      if (querying) gpu!.end();
      const ms = now - start;
      frames++;
      steps += stepCount;
      main += ms;
      physics += physicsMs;
      draw += now - drawStart;
      if (ms > peak) {
        peak = ms;
        peakScene = scene;
        peakPhysics = physicsMs;
        peakDraw = now - drawStart;
        peakPlace = placeMs;
      }
    },
    report() {
      const avg = (v: number) => (v / frames).toFixed(1);
      const result = frames ?
        `\nms  Ana ${avg(main)}  Fiz ${avg(physics)} (${avg(steps)} adım)  Çiz ${avg(draw)}  GPU ${gpu?.average() ?? '—'}` +
        `\nMax ${peakScene} ${peak.toFixed(0)}ms  Fiz ${peakPhysics.toFixed(0)}  Çiz ${peakDraw.toFixed(0)}  Yer ${peakPlace.toFixed(0)}` : '';
      reset();
      return result;
    },
  };
}
