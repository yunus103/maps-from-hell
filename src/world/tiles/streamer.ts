import type { TileKey, TileManifest } from './tileTypes';
import { hyp } from '../../hyp';
import { pause } from './pause';

// Keeps the streamed city's tiles loaded around a focus (the car): a render ring that reaches past the fog, pushed
// ahead along the velocity, and a smaller collider ring that grows with speed. Tiles leave a ring only past its
// radius + a hysteresis band, so a car driving along a tile border doesn't thrash. Work runs in budgeted slices:
// fetch + glTF parse happen off the frame (network, Draco workers); building a tile (BatchedMesh inserts, colliders)
// is a generator stepped until the frame's time or insert budget is spent. A tile shows only once fully built, and
// colliders under the car are built at once whatever the budget.

export type TileInfo = TileManifest['tiles'][number];

export interface StreamHost<D> {
  fetch(key: TileKey): Promise<D>;
  // Render build: yields the instance inserts done since its last yield, and 'outline' once all of it that shows from
  // afar is up.
  build(key: TileKey, data: D): Generator<number | 'outline', void>;
  show(key: TileKey): void; // fully built: visible from now
  unload(key: TileKey): void; // also mid-build
  colliders(key: TileKey, data: D): Generator<number, void>; // yields colliders created
  dropColliders(key: TileKey): void;
}

export type Rings = {
  load: number; // m from the focus to a tile's bounds within which it is wanted
  keep: number; // m past which a loaded tile unloads (> load)
  ahead: number; // s of travel the render ring is pushed ahead
  col: number; // collider ring radius at rest, m
  colAhead: number; // s of travel the collider ring stretches ahead
  colKeep: number; // m of hysteresis on the collider ring
};

export type StreamStats = {
  tiles: number;
  loaded: number; // render built + shown
  colliders: number; // tiles with colliders
  fetching: number;
  pending: number; // wanted (render or colliders) but not done
  inserts: number; // last frame
  colliderOps: number; // last frame
  ms: number; // main-thread stream work, last frame
  msMax: number; // worst of the last ~2 s
  loads: number; // tile render builds completed, total
  unloads: number;
  emergency: number; // collider builds forced past the budget
  slowest: { ms: number; what: string }; // longest single unsliced step so far
};

const BUDGET_MS = 2;
const BUDGET_INSERTS = 1500;
const MAX_FETCHES = 4;
const UNLOADS_PER_FRAME = 1;
const EMERGENCY_PAD = 24; // m: a tile this close to the focus without colliders is built at once
const MAX_AHEAD = 250; // m
const RETRY_MS = 5000; // after a failed fetch
const PRIME_RETRY_MS = 60000; // prime() waits for a tile once (net/files.ts has tried it three times by then); the frames ask again
const RECENT = 120; // frames of msMax
const PRIME_MS = 6; // of a tile between two chances for the page

type State<D> = {
  info: TileInfo;
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
  data: D | null;
  fetching: Promise<void> | null;
  failed: number; // performance.now() of the last failed fetch
  render: 'none' | 'building' | 'live';
  build: Generator<number | 'outline', void> | null;
  outline: boolean;
  col: 'none' | 'building' | 'live';
  colGen: Generator<number, void> | null;
  wantR: boolean;
  keepR: boolean;
  wantC: boolean;
  keepC: boolean;
  d: number; // to the focus, for priorities
  stamp: number; // evaluate() visit
};

// limits: the per-frame work budget (the far layer's cells take a smaller one beside the tiles').
export function createStreamer<D>(manifest: TileManifest, host: StreamHost<D>, rings: () => Rings,
  limits: { ms?: number; inserts?: number; colliderOps?: number } = {}) {
  const size = manifest.size;
  const gridKey = (ix: number, iz: number) => (ix + 32768) * 65536 + (iz + 32768);
  const grid = new Map<number, State<D>>();
  const all: State<D>[] = [];
  for (const info of manifest.tiles) {
    const [bx0, , bz0, bx1, , bz1] = info.bounds;
    const s: State<D> = {
      info,
      minX: Math.min(info.ix * size, bx0),
      maxX: Math.max((info.ix + 1) * size, bx1),
      minZ: Math.min(info.iz * size, bz0),
      maxZ: Math.max((info.iz + 1) * size, bz1),
      data: null, fetching: null, failed: -Infinity, render: 'none', build: null, outline: false, col: 'none', colGen: null,
      wantR: false, keepR: false, wantC: false, keepC: false, d: Infinity, stamp: 0,
    };
    grid.set(gridKey(info.ix, info.iz), s);
    all.push(s);
  }
  // Tiles whose content reaches past their own square widen the grid search.
  let reach = 0;
  for (const s of all) {
    reach = Math.max(reach, s.info.ix * size - s.minX, s.maxX - (s.info.ix + 1) * size, s.info.iz * size - s.minZ, s.maxZ - (s.info.iz + 1) * size);
  }

  const stats: StreamStats = {
    tiles: all.length, loaded: 0, colliders: 0, fetching: 0, pending: 0, inserts: 0, colliderOps: 0, ms: 0, msMax: 0, loads: 0, unloads: 0, emergency: 0, slowest: { ms: 0, what: '' },
  };
  const slow = (t: number, what: string, key: TileKey) => {
    const ms = performance.now() - t;
    if (ms > stats.slowest.ms) stats.slowest = { ms, what: `${what} ${key}` };
  };
  const recent = new Float32Array(RECENT);
  let frame = 0;
  let stamp = 0;
  const active = new Set<State<D>>(); // anything with data, a fetch, a build or colliders
  // Reused every frame: the per-frame path allocates nothing while no tile is being worked on.
  const ready: State<D>[] = [];
  const todo: State<D>[] = [];
  // One forthcoming intro cut. Reuse the render ring's data without moving
  // the focus, fetching another district or taking time from the current car.
  let cut: { x: number; z: number } | null = null;
  function prepareCut(point: { x: number; z: number } | null) {
    cut = point;
  }
  const byDistance = (a: State<D>, b: State<D>) => a.d - b.d;

  const dist = (s: State<D>, x: number, z: number) =>
    hyp(Math.max(s.minX - x, 0, x - s.maxX), Math.max(s.minZ - z, 0, z - s.maxZ));

  // Wanted / kept flags for every tile near the focus or already active.
  let ex = 0, ez = 0, ax = 0, az = 0, cx = 0, cz = 0;
  let rs: Rings;
  function visit(s: State<D>) {
    if (s.stamp === stamp) return;
    s.stamp = stamp;
    const d = dist(s, ex, ez);
    s.d = Math.min(d, dist(s, ax, az));
    s.wantR = s.d < rs.load;
    s.keepR = s.wantR || s.d < rs.keep;
    // Collider ring: a capsule from the focus to where the car will be in colAhead s.
    let dc = d;
    for (let k = 1; k <= 3; k++) dc = Math.min(dc, dist(s, ex + ((cx - ex) * k) / 3, ez + ((cz - ez) * k) / 3));
    s.wantC = dc < rs.col;
    s.keepC = s.wantC || dc < rs.col + rs.colKeep;
    if (s.wantR || s.wantC) active.add(s);
  }
  function evaluate(x: number, z: number, vx: number, vz: number) {
    rs = rings();
    stamp++;
    const sp = hyp(vx, vz);
    const ahead = Math.min(sp * rs.ahead, MAX_AHEAD);
    const colAhead = Math.min(sp * rs.colAhead, MAX_AHEAD);
    const ux = sp > 0 ? vx / sp : 0;
    const uz = sp > 0 ? vz / sp : 0;
    ex = x;
    ez = z;
    ax = x + ux * ahead;
    az = z + uz * ahead;
    cx = x + ux * colAhead;
    cz = z + uz * colAhead;
    for (const s of active) visit(s);
    const span = Math.max(rs.keep, rs.col + rs.colKeep) + Math.max(ahead, colAhead) + reach;
    for (let ix = Math.floor((x - span) / size); ix <= Math.floor((x + span) / size); ix++) {
      for (let iz = Math.floor((z - span) / size); iz <= Math.floor((z + span) / size); iz++) {
        const s = grid.get(gridKey(ix, iz));
        if (s) visit(s);
      }
    }
  }

  function startFetches() {
    let n = 0;
    for (const s of active) if (s.fetching) n++;
    if (n >= MAX_FETCHES) return;
    const now = performance.now();
    todo.length = 0;
    for (const s of active) if (!s.data && !s.fetching && (s.wantR || s.wantC) && now - s.failed > RETRY_MS) todo.push(s);
    if (!todo.length) return;
    todo.sort(byDistance);
    for (let i = 0; i < Math.min(todo.length, MAX_FETCHES - n); i++) fetchTile(todo[i]);
  }

  function fetchTile(s: State<D>): Promise<void> {
    return (s.fetching = host.fetch(s.info.key).then(
      (data) => {
        s.fetching = null;
        // Left both rings while in flight: drop it.
        if (s.keepR || s.keepC) s.data = data;
        else active.delete(s);
      },
      (err) => {
        s.fetching = null;
        s.failed = performance.now();
        console.warn(`tiles: ${s.info.key} failed to load`, err);
      },
    ));
  }

  // Steps one tile's render build, to its end or (outline) until what shows from afar is up; false when the budget ran
  // out first.
  function stepRender(s: State<D>, deadline: number, budget: { inserts: number }, outline = false): boolean {
    if (s.render === 'none') {
      s.render = 'building';
      s.build = host.build(s.info.key, s.data!);
    }
    for (;;) {
      if (performance.now() > deadline || budget.inserts <= 0) return false;
      const t = performance.now();
      const r = s.build!.next();
      slow(t, 'render', s.info.key);
      if (r.done) {
        s.render = 'live';
        s.build = null;
        s.outline = true;
        host.show(s.info.key);
        stats.loads++;
        return true;
      }
      if (r.value === 'outline') {
        s.outline = true;
        if (outline) return true;
        continue;
      }
      budget.inserts -= r.value;
      stats.inserts += r.value;
    }
  }
  const budget = { inserts: 0 };
  const unbudgeted = { inserts: Infinity };

  function stepColliders(s: State<D>, deadline: number, maxOps = Infinity) {
    if (s.col === 'none') {
      s.col = 'building';
      s.colGen = host.colliders(s.info.key, s.data!);
    }
    for (;;) {
      if (performance.now() > deadline) return false;
      const t = performance.now();
      const r = s.colGen!.next();
      slow(t, 'colliders', s.info.key);
      if (r.done) {
        s.col = 'live';
        s.colGen = null;
        return true;
      }
      stats.colliderOps += r.value;
      maxOps -= r.value;
      if (maxOps <= 0) return false;
    }
  }

  function unloadRender(s: State<D>) {
    const t = performance.now();
    host.unload(s.info.key);
    slow(t, 'unload', s.info.key);
    s.render = 'none';
    s.build = null;
    s.outline = false;
    stats.unloads++;
  }

  function dropCol(s: State<D>) {
    host.dropColliders(s.info.key);
    s.col = 'none';
    s.colGen = null;
  }

  // Has the nearest `count` tiles loaded, for a prime() to come.
  function ahead(x: number, z: number, count: number, reach = Infinity) {
    evaluate(x, z, 0, 0);
    const list = [...active].filter(s => (s.wantC || s.wantR) && s.d < reach);
    for (const s of list.sort(byDistance).slice(0, count)) if (!s.data && !s.fetching) void fetchTile(s);
  }

  // Everything near (x, z) loaded and built, nearest first, whatever the frame budget: the spawn ring behind the
  // loading screen, or a teleport. It works in slices (pause), so the page keeps painting and answering meanwhile.
  // The caller pauses update() so the old focus can't drop a fetch.
  // reach: m around (x, z), what is further is left to update(). detail: past this only what shows from afar.
  // progress: 0..1 of the tiles done. live: false = no longer needed.
  // On a teleport (replace) the old district's slots go only after fetching, just before building the destination.
  async function prime(x: number, z: number, { replace = false, reach = Infinity, detail = Infinity, progress = (_done: number) => {}, live = (): boolean => true, parallel = Infinity } = {}) {
    evaluate(x, z, 0, 0);
    const list = [...active].filter((s) => (s.wantC || s.wantR) && s.d < reach).sort(byDistance);
    const given = (s: State<D>) => performance.now() - s.failed < PRIME_RETRY_MS;
    // Reuse requests from ahead() or an interrupted fill(). Start the next tile as
    // soon as any slot is free, leaving room on mobile for UI, voices and other first-frame assets.
    const queue = list.filter((s) => !s.data && !given(s));
    if (Number.isFinite(parallel)) queue.sort((a, b) => Number(!!b.fetching) - Number(!!a.fetching));
    // On mobile, when there is nothing to evict (e.g. leaving the title at the
    // same spot), assemble ready tiles while the rest are still downloading.
    const handoff = replace && (!Number.isFinite(parallel) || [...active].some(s =>
      !s.keepR || (s.col !== 'none' && !s.keepC)));
    const pending = new Map<State<D>, Promise<void>>();
    const jobs = queue.map(s => {
      let ready!: () => void;
      pending.set(s, new Promise<void>(resolve => { ready = resolve; }));
      return { s, ready };
    });
    let cursor = 0;
    async function pull() {
      while (cursor < jobs.length) {
        const { s, ready } = jobs[cursor++];
        if (live() && !s.data && !given(s)) await (s.fetching ?? fetchTile(s));
        ready();
      }
    }
    const workers = Array.from({ length: Math.min(jobs.length, Math.max(1, parallel)) }, pull);
    if (handoff) {
      await Promise.all(workers);
      if (!live()) return;
      evaluate(x, z, 0, 0);
      releaseDistant(Infinity);
    }
    for (const [i, s] of list.entries()) {
      await pending.get(s);
      if (!live()) return;
      if (!s.data && (s.wantC || s.wantR) && !given(s)) {
        await (s.fetching ?? fetchTile(s)); // dropped by the focus it was first loaded for: once more
        if (!live()) return;
      }
      if (s.data) {
        while (live() && s.wantC && s.col !== 'live' && !stepColliders(s, performance.now() + PRIME_MS)) await pause();
        const far = s.d >= detail;
        while (live() && s.wantR && !(far ? s.outline : s.render === 'live') && !stepRender(s, performance.now() + PRIME_MS, unbudgeted, far)) await pause();
      }
      progress((i + 1) / list.length);
      await pause();
    }
  }

  // Whether a prime() of (x, z) would have nothing to do.
  function stands(x: number, z: number, reach: number, detail: number): boolean {
    const r = rings();
    return all.every((s) => {
      const d = dist(s, x, z);
      return d >= reach || ((d >= r.load || (d >= detail ? s.outline : s.render === 'live')) && (d >= r.col || s.col === 'live'));
    });
  }

  // Colliders around (x, z) right now from whatever data is in; false if a tile there has none. (New colliders reach
  // rapier's scene queries only with the next physics step: cityMap's refreshQueries.)
  function ensureColliders(x: number, z: number): boolean {
    const r = rings();
    let ok = true;
    for (const s of all) {
      if (dist(s, x, z) >= r.col) continue;
      if (!s.data) {
        ok = false;
        continue;
      }
      if (s.col !== 'live') {
        active.add(s);
        stepColliders(s, Infinity);
        stats.emergency++;
      }
    }
    return ok;
  }

  function releaseDistant(unloads: number) {
    // Spread removal while the render tile stays resident. Never hold a
    // discarded mesh's data alive just for a deferred collider removal.
    let drops = unloads;
    for (const s of active) {
      if (s.col !== 'none' && !s.keepC && (drops > 0 || !s.keepR)) {
        dropCol(s);
        drops--;
      }
      if (s.render !== 'none' && !s.keepR && unloads > 0) {
        unloadRender(s);
        unloads--;
      }
      if (!s.keepR && !s.keepC && s.render === 'none' && s.col === 'none' && !s.fetching) {
        s.data = null;
        active.delete(s);
      }
    }
  }

  function update(x: number, z: number, vx: number, vz: number) {
    const t0 = performance.now();
    stats.inserts = 0;
    stats.colliderOps = 0;
    evaluate(x, z, vx, vz);
    startFetches();
    let upcoming: State<D> | undefined;
    if (cut) for (const s of active) {
      if (!s.data || !s.wantR || s.wantC || dist(s, cut.x, cut.z) >= rs.col) continue;
      s.keepC = true;
      if (s.col !== 'live') upcoming ??= s;
    }
    releaseDistant(UNLOADS_PER_FRAME);

    ready.length = 0;
    for (const s of active) if (s.data) ready.push(s);
    if (ready.length) ready.sort(byDistance);
    const deadline = t0 + (limits.ms ?? BUDGET_MS);
    const maxOps = limits.colliderOps ?? Infinity;
    // Colliders under the car can't wait for the budget: all of them first, whatever is ahead in the queue.
    for (const s of ready) {
      if (s.wantC && s.col !== 'live' && dist(s, x, z) < EMERGENCY_PAD) {
        stats.emergency++;
        stepColliders(s, Infinity);
      }
    }
    for (const s of ready) {
      if (!s.wantC || s.col === 'live') continue;
      // Creation may fit the time budget but the next physics step also
      // has to insert each new shape into its spatial index.
      if (stats.colliderOps >= maxOps || !stepColliders(s, deadline, maxOps - stats.colliderOps)) break;
    }
    // The tile under the car (only unbuilt after a jump) goes in whole; the rest share the budget.
    budget.inserts = limits.inserts ?? BUDGET_INSERTS;
    for (const s of ready) {
      if (!s.wantR || s.render === 'live') continue;
      if (!stepRender(s, dist(s, x, z) === 0 ? Infinity : deadline, dist(s, x, z) === 0 ? unbudgeted : budget)) break;
    }

    // Spend only spare time. At most one tile and a few generator batches per
    // tick. ensureColliders still finishes any missing work at the actual cut.
    if (upcoming && stats.colliderOps < maxOps && performance.now() < deadline) {
      stepColliders(upcoming, deadline, Math.min(24, maxOps - stats.colliderOps));
    }

    let fetching = 0;
    let pending = 0;
    let loaded = 0;
    let cols = 0;
    for (const s of active) {
      if (s.fetching) fetching++;
      if ((s.wantR && s.render !== 'live') || (s.wantC && s.col !== 'live')) pending++;
      if (s.render === 'live') loaded++;
      if (s.col === 'live') cols++;
    }
    stats.fetching = fetching;
    stats.pending = pending;
    stats.loaded = loaded;
    stats.colliders = cols;
    stats.ms = performance.now() - t0;
    recent[frame++ % RECENT] = stats.ms;
    let max = 0;
    for (let i = 0; i < RECENT; i++) max = Math.max(max, recent[i]);
    stats.msMax = max;
  }

  return { update, ahead, prime, stands, ensureColliders, prepareCut, stats };
}

export type Streamer = ReturnType<typeof createStreamer>;
