import type { Answer, Ask, Setup } from './tile.worker';
import type { TileBuild } from './tileGeometry';

// Asks tile.worker.ts. A tile it can't do comes back null: the page then loads and builds that one itself. A worker
// that doesn't start or stops answering is given up for good, whatever it still held comes back null at once.
const WORKERS = 2;
// s without an answer while it has work. A tile takes a slow phone's worker about one, but it was seen silent for 8 on a
// busy machine, and giving up a worker that is only slow costs that phone far more than waiting for a dead one.
const PATIENCE = 20;

type Line = { worker: Worker; open: Map<number, (built: TileBuild | null) => void>; quiet: number; proven: boolean /* has answered */ };

// Returns: a tile's files, by url, to what the page puts in.
export function createTileWorkers(setup: Omit<Setup, 'draco'>): (glb: string | null, col: string | null) => Promise<TileBuild | null> {
  const lines = new Set<Line>();
  let next = 0;
  let clock = 0;

  function giveUp(line: Line, why: string) {
    if (!lines.delete(line)) return;
    console.warn(`tiles: ${why}, ${lines.size ? 'one worker less' : 'building them on the main thread'}`);
    line.worker.terminate();
    for (const done of line.open.values()) done(null);
    line.open.clear();
  }
  // Counted in ticks, not by the clock: a phone that froze the page in the background hasn't kept us waiting.
  function tick() {
    let busy = false;
    for (const line of lines) {
      if (!line.open.size) continue;
      busy = true;
      if (++line.quiet < PATIENCE) continue;
      giveUp(line, 'a worker stopped answering');
      if (!line.proven) for (const other of lines) if (!other.proven) giveUp(other, 'no better hope of the next');
    }
    if (busy) return;
    clearInterval(clock);
    clock = 0;
  }
  function start(draco: Setup['draco']) {
    const worker = new Worker(new URL('./tile.worker.ts', import.meta.url), { type: 'module' });
    const line: Line = { worker, open: new Map(), quiet: 0, proven: false };
    worker.onerror = (e) => {
      e.preventDefault();
      giveUp(line, `a worker failed (${e.message ?? 'not loaded'})`);
    };
    worker.onmessageerror = () => giveUp(line, 'a worker sent something unreadable');
    worker.onmessage = ({ data: { id, built, error } }: MessageEvent<Answer>) => {
      line.quiet = 0;
      line.proven = true;
      if (error) console.warn('tiles: a worker could not build one', error);
      line.open.get(id)?.(built ?? null);
      line.open.delete(id);
    };
    lines.add(line);
    worker.postMessage({ ...setup, draco } satisfies Setup);
  }

  const bytes = async (url: string) => {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    return r.arrayBuffer();
  };
  const dir = `${import.meta.env.BASE_URL}draco/`;
  const started = Promise.all([bytes(`${dir}draco_wasm_wrapper.js`), bytes(`${dir}draco_decoder.wasm`)])
    .then(([js, wasm]) => {
      const draco = { js: new TextDecoder().decode(js), wasm };
      for (let i = 0; i < WORKERS; i++) start(draco);
    })
    .catch((err) => console.warn('tiles: no worker, building them on the main thread', err));

  return async (glbUrl, colUrl) => {
    const [glb, col] = await Promise.all([glbUrl && bytes(glbUrl), colUrl && bytes(colUrl), started]);
    const line = [...lines].sort((a, b) => a.open.size - b.open.size)[0];
    if (!line) return null;
    return new Promise((resolve) => {
      if (!line.open.size) line.quiet = 0;
      clock ||= window.setInterval(tick, 1000);
      const id = next++;
      line.open.set(id, resolve);
      const ask: Ask = { id, glb: glb || null, col: col || null };
      line.worker.postMessage(ask, [ask.glb, ask.col].filter((b) => b !== null));
    });
  };
}
