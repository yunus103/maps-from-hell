import type { Ask, PackMessage } from './occlusion';

// The horizon behind occlusion.ts, off the main thread. From where the camera is about to be, the houses around it are
// drawn, nearest first, into a horizon: per direction, all the way round, the slope up to which they close the view. A
// group of instances whose whole box lies under the horizon of houses nearer than itself is hidden; the parts of a
// group that isn't are tested one by one.
//
// The answer has to hold wherever the camera may be by then, within r of the point looked from. For that the houses are
// shrunk by r on every side: a line that passes through what is left of one still passes through the house itself when
// its near end moves by r. Two houses wall to wall are one solid, so the gap shrinking opens between them is closed
// again (Joint). Everything else rounds towards drawing as well: a cell of the horizon counts only if houses close all
// of it, a box by its nearest edge and its top.

type Pack = PackMessage & { hidden: Uint8Array; x0: number; z0: number; x1: number; z1: number };
const HOUSE = 7; // x, z, direction of its width, half width, half depth, top
type Joint = { a: number; b: number; x: number; z: number; ux: number; uz: number /* from a into b */; from: number; to: number /* along the shared wall */; top: number };

const packs = new Map<number, Pack>();
let houses = new Float64Array(0);
let joints: Joint[] = [];
let stale = false;

const CELLS = 8192; // of a full turn, ~0.045 degrees each: under a pixel
const PER_UNIT = CELLS / 4;
const BLOCK = 16; // cells per block; boxes are tested against the blocks' lowest cells
const BLOCKS = CELLS / BLOCK;
const SEAM = 0.501; // cells: two walls that share a corner close the cell the corner falls into
const REACH = 250; // m: houses farther out hide next to nothing more
const BUCKETS = 512; // of a metre
const CONE = 1.4; // m around the line from the camera to the car: the see-through cone (chaseCamera.ts CUT) opens houses there
const NEAR = 0.3; // m: a camera this close to a house may look into it
const SLOPE_EPS = 1e-4;

const cell = new Float32Array(CELLS); // slope of the horizon
const block = new Float32Array(BLOCKS); // its lowest cell
// Directions run round the camera on a diamond instead of a circle (no trigonometry). Unit vector towards the border
// between cell i - 1 and i.
const dirX = new Float32Array(CELLS + 1), dirZ = new Float32Array(CELLS + 1);
for (let i = 0; i <= CELLS; i++) {
  const t = i / PER_UNIT, q = Math.floor(t) & 3, f = t - Math.floor(t);
  const x = [1 - f, -f, f - 1, f][q], z = [f, 1 - f, -f, f - 1][q];
  const l = Math.hypot(x, z);
  dirX[i] = x / l;
  dirZ[i] = z / l;
}
// 0..CELLS, the direction of (x, z).
function turn(x: number, z: number) {
  const s = Math.abs(x) + Math.abs(z);
  const t = z >= 0 ? (x >= 0 ? z / s : 1 - x / s) : x < 0 ? 2 - z / s : 3 + x / s;
  return t * PER_UNIT;
}
const wrap = (d: number) => (d > CELLS / 2 ? d - CELLS : d < -CELLS / 2 ? d + CELLS : d);
const bucket = (d: number) => Math.min(Math.floor(d), BUCKETS - 1);

let ex = 0, ey = 0, ez = 0; // looked from
// Walls (from, to, normal: from the camera; top) by distance, and what is to be tested: groups, then parts.
type Wall = [number, number, number, number, number, number, number];
const walls: Wall[][] = Array.from({ length: BUCKETS }, () => []);
const groupsAt: number[][] = Array.from({ length: BUCKETS }, () => []); // place in `near`, group
const partsAt: number[][] = Array.from({ length: BUCKETS }, () => []); // place in `near`, part

// All packs' houses in one list, and which stand wall to wall.
function build() {
  stale = false;
  let n = 0;
  for (const p of packs.values()) n += p.houses.length;
  houses = new Float64Array(n);
  n = 0;
  for (const p of packs.values()) {
    houses.set(p.houses, n);
    n += p.houses.length;
  }
  joints = [];
  const flanks = new Map<string, number[]>(); // 10 m squares: house, side
  const at = (h: number, s: number) => [houses[h] + houses[h + 2] * houses[h + 4] * s, houses[h + 1] + houses[h + 3] * houses[h + 4] * s];
  for (let h = 0; h < n; h += HOUSE) {
    for (const s of [-1, 1]) {
      const [x, z] = at(h, s);
      const ux = houses[h + 2] * s, uz = houses[h + 3] * s; // outwards
      const ix = Math.floor(x / 10), iz = Math.floor(z / 10);
      for (let i = ix - 1; i <= ix + 1; i++) {
        for (let j = iz - 1; j <= iz + 1; j++) {
          const list = flanks.get(`${i},${j}`);
          if (!list) continue;
          for (let k = 0; k < list.length; k += 2) {
            const o = list[k], t = list[k + 1];
            if (houses[o + 2] * t * ux + houses[o + 3] * t * uz > -0.9999) continue;
            const [ox, oz] = at(o, t);
            if (Math.abs((ox - x) * ux + (oz - z) * uz) > 0.02) continue;
            const mid = (oz - z) * ux - (ox - x) * uz; // the other's middle along the wall (-uz, ux)
            const from = Math.max(-houses[h + 5], mid - houses[o + 5]), to = Math.min(houses[h + 5], mid + houses[o + 5]);
            if (to > from) joints.push({ a: h, b: o, x, z, ux, uz, from, to, top: Math.min(houses[h + 6], houses[o + 6]) });
          }
        }
      }
      const key = `${ix},${iz}`;
      const list = flanks.get(key);
      if (list) list.push(h, s);
      else flanks.set(key, [h, s]);
    }
  }
}

function wall(ax: number, az: number, bx: number, bz: number, nx: number, nz: number, top: number) {
  // In force for whatever is wholly farther than its far end.
  const far = Math.sqrt(Math.max(ax * ax + az * az, bx * bx + bz * bz));
  walls[Math.min(Math.floor(far) + 1, BUCKETS - 1)].push([ax, az, bx, bz, nx, nz, top]);
}

// Squared distance in plan from the line camera - (cx, cz) to the box (ends and corners decide, or they cross).
function lineToBox(cx: number, cz: number, x: number, z: number, ux: number, uz: number, hw: number, hd: number) {
  const ax = -(x * ux + z * uz), az = x * uz - z * ux; // the camera in the box's frame: along the width, the depth (-uz, ux)
  const bx = ax + cx * ux + cz * uz, bz = az - cx * uz + cz * ux;
  const dx = bx - ax, dz = bz - az;
  // Its part inside the box.
  let t0 = 0, t1 = 1;
  for (const [a, d, h] of [[ax, dx, hw], [az, dz, hd]]) {
    if (Math.abs(d) < 1e-9) {
      if (Math.abs(a) > h) t1 = -1;
    } else {
      const p = (-h - a) / d, q = (h - a) / d;
      t0 = Math.max(t0, Math.min(p, q));
      t1 = Math.min(t1, Math.max(p, q));
    }
  }
  if (t0 <= t1) return 0;
  const out = (px: number, pz: number) => Math.max(Math.abs(px) - hw, 0) ** 2 + Math.max(Math.abs(pz) - hd, 0) ** 2;
  let d = Math.min(out(ax, az), out(bx, bz));
  for (const px of [-hw, hw]) {
    for (const pz of [-hd, hd]) {
      const t = Math.min(Math.max(((px - ax) * dx + (pz - az) * dz) / (dx * dx + dz * dz || 1), 0), 1);
      d = Math.min(d, (px - ax - dx * t) ** 2 + (pz - az - dz * t) ** 2);
    }
  }
  return d;
}

let open = new Uint8Array(0); // per house: not to be counted on

function putUp({ r, cone }: Ask) {
  if (open.length < houses.length / HOUSE) open = new Uint8Array(houses.length / HOUSE);
  for (let h = 0; h < houses.length; h += HOUSE) {
    const x = houses[h] - ex, z = houses[h + 1] - ez, ux = houses[h + 2], uz = houses[h + 3];
    let hw = houses[h + 4], hd = houses[h + 5];
    open[h / HOUSE] = 1;
    const size = hw + hd;
    const d = x * x + z * z;
    if (d > (REACH + size) ** 2) continue;
    if (d < (size + 40) ** 2) {
      const near = NEAR + r, close = CONE + r;
      if (lineToBox(0, 0, x, z, ux, uz, hw, hd) < near * near) continue;
      if (cone && lineToBox(cone[0] - ex, cone[2] - ez, x, z, ux, uz, hw, hd) < close * close) continue;
    }
    open[h / HOUSE] = 0;
    hw -= r;
    hd -= r;
    if (hw <= 0 || hd <= 0) continue;
    const top = houses[h + 6] - r - ey;
    const px = -(x * ux + z * uz), pz = x * uz - z * ux; // the camera from its middle
    // The sides that face the camera.
    if (Math.abs(px) > hw) {
      const s = Math.sign(px), mx = x + ux * hw * s, mz = z + uz * hw * s;
      wall(mx + uz * hd, mz - ux * hd, mx - uz * hd, mz + ux * hd, ux * s, uz * s, top);
    }
    if (Math.abs(pz) > hd) {
      const s = Math.sign(pz), mx = x - uz * hd * s, mz = z + ux * hd * s;
      wall(mx + ux * hw, mz + uz * hw, mx - ux * hw, mz - uz * hw, -uz * s, ux * s, top);
    }
  }
  for (const j of joints) {
    if (open[j.a / HOUSE] || open[j.b / HOUSE]) continue;
    const from = j.from + r, to = j.to - r;
    if (from >= to) continue;
    const x = j.x - ex, z = j.z - ez;
    const pz = x * j.uz - z * j.ux; // the camera along the shared wall
    const s = pz > to ? 1 : pz < from ? -1 : 0;
    if (!s) continue;
    const e = s > 0 ? to : from, mx = x - j.uz * e, mz = z + j.ux * e;
    wall(mx + j.ux * r, mz + j.uz * r, mx - j.ux * r, mz - j.uz * r, -j.uz * s, j.ux * s, j.top - r - ey);
  }
}

function raise([ax, az, bx, bz, nx, nz, top]: Wall) {
  let lo = turn(ax, az), hi = lo + wrap(turn(bx, bz) - lo);
  if (lo > hi) [lo, hi] = [hi, lo];
  const from = Math.ceil(lo - SEAM), to = Math.floor(hi + SEAM); // cells from..to - 1
  if (from >= to) return;
  // The slope to its top along a ray: height / distance, and 1 / distance = (ray . n) / (the camera's distance to its plane).
  const k = top / (ax * nx + az * nz);
  const sx = nx * k, sz = nz * k;
  let i = from & (CELLS - 1);
  let prev = dirX[i] * sx + dirZ[i] * sz;
  for (let n = to - from; n > 0; ) {
    const b = (i / BLOCK) | 0;
    const end = Math.min((b + 1) * BLOCK, i + n);
    n -= end - i;
    const last = dirX[end] * sx + dirZ[end] * sz;
    if (prev <= block[b] && last <= block[b]) {
      prev = last;
      i = end;
    } else {
      for (; i < end; i++) {
        const next = dirX[i + 1] * sx + dirZ[i + 1] * sz;
        const s = prev < next ? prev : next;
        if (s > cell[i]) cell[i] = s;
        prev = next;
      }
      let m = Infinity;
      for (let j = b * BLOCK, e = j + BLOCK; j < e; j++) if (cell[j] < m) m = cell[j];
      block[b] = m;
    }
    if (i === CELLS) i = 0;
  }
}

const distance = (b: Float32Array, o: number) => {
  const x = Math.max(b[o] - ex, 0, ex - b[o + 2]), z = Math.max(b[o + 1] - ez, 0, ez - b[o + 3]);
  return Math.sqrt(x * x + z * z);
};

// Whether the box at b[o] (x0, z0, x1, z1, top) is under the horizon over its whole width.
function under(b: Float32Array, o: number) {
  const dist = distance(b, o);
  if (dist < 1e-3) return false;
  const x0 = b[o] - ex, z0 = b[o + 1] - ez, x1 = b[o + 2] - ex, z1 = b[o + 3] - ez, top = b[o + 4] - ey;
  // The two corners seen farthest left and right, by where the camera stands around the box.
  const left = x1 < 0, right = x0 > 0, below = z1 < 0, above = z0 > 0;
  const lo = turn(above ? x1 : below ? x0 : left ? x1 : x0, right ? z0 : left ? z1 : above ? z0 : z1);
  let hi = turn(above ? x0 : below ? x1 : left ? x1 : x0, left ? z0 : right ? z1 : above ? z0 : z1);
  if (hi < lo) hi += CELLS;
  const slope = SLOPE_EPS + top / (top > 0 ? dist : Math.hypot(Math.max(-x0, x1), Math.max(-z0, z1)));
  for (let k = Math.floor(lo / BLOCK), e = Math.floor((Math.ceil(hi) - 1) / BLOCK); k <= e; k++) if (block[k & (BLOCKS - 1)] < slope) return false;
  return true;
}

// What changed since the last answer: pack, how many, then part * 2 + hidden each.
function look(ask: Ask) {
  [ex, ey, ez] = ask.at;
  if (stale) build();
  cell.fill(-Infinity);
  block.fill(-Infinity);
  putUp(ask);
  const near: Pack[] = [], changes: number[][] = [];
  for (const p of packs.values()) {
    if (Math.hypot(Math.max(p.x0 - ex, 0, ex - p.x1), Math.max(p.z0 - ez, 0, ez - p.z1)) > ask.reach) continue;
    const k = near.push(p) - 1;
    changes.push([]);
    for (let i = 0, n = p.first.length - 1; i < n; i++) groupsAt[bucket(distance(p.box, i * 5))].push(k, i);
  }
  const say = (k: number, part: number, hide: number) => {
    const { hidden } = near[k];
    if (hidden[part] === hide) return;
    hidden[part] = hide;
    changes[k].push(part * 2 + hide);
  };
  for (let b = 0; b < BUCKETS; b++) {
    for (const w of walls[b]) raise(w);
    walls[b].length = 0;
    const groups = groupsAt[b], parts = partsAt[b];
    for (let q = 0; q < groups.length; q += 2) {
      const k = groups[q], i = groups[q + 1];
      const p = near[k];
      const from = p.first[i], to = p.first[i + 1];
      const hide = under(p.box, i * 5);
      if (hide || to - from === 1) for (let part = from; part < to; part++) say(k, part, hide ? 1 : 0);
      else for (let part = from; part < to; part++) partsAt[Math.max(bucket(distance(p.part, part * 5)), b)].push(k, part);
    }
    groups.length = 0;
    for (let q = 0; q < parts.length; q += 2) say(parts[q], parts[q + 1], under(near[parts[q]].part, parts[q + 1] * 5) ? 1 : 0);
    parts.length = 0;
  }
  const out: number[] = [];
  for (const [k, list] of changes.entries()) {
    if (!list.length) continue;
    out.push(near[k].key, list.length);
    for (const c of list) out.push(c);
  }
  return Int32Array.from(out);
}

const port = self as unknown as { onmessage: (e: MessageEvent<{ drop: number[]; add: PackMessage[]; ask: Ask }>) => void; postMessage(m: unknown, move: Transferable[]): void };
port.onmessage = ({ data: { drop, add, ask } }) => {
  const t = performance.now();
  for (const key of drop) stale = packs.delete(key) || stale;
  for (const m of add) {
    const p: Pack = { ...m, x0: Infinity, z0: Infinity, x1: -Infinity, z1: -Infinity };
    for (let o = 0; o < p.box.length; o += 5) {
      p.x0 = Math.min(p.x0, p.box[o]);
      p.z0 = Math.min(p.z0, p.box[o + 1]);
      p.x1 = Math.max(p.x1, p.box[o + 2]);
      p.z1 = Math.max(p.z1, p.box[o + 3]);
    }
    packs.set(p.key, p);
    stale = true;
  }
  const changes = look(ask);
  port.postMessage({ changes, ms: performance.now() - t }, [changes.buffer]);
};
