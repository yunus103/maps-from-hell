import * as THREE from 'three';
import { MOBILE, TIER } from '../../quality';
import { CityBatch } from './batchPool';

// What the houses in front hide. Most of the city in the camera's frustum stands behind the first row of houses. A
// worker (horizon.worker.ts) keeps finding out which instances those are, all the way round the camera, so turning it
// needs nothing new; here its answers are only written into the batches (CityBatch.hiddenIds). Only the main pass
// skips what is hidden, shadows never do.
//
// Each question asks for where the camera will be while the answer is in use, give or take `r`; whenever the camera is
// not there after all (a cut, a hitch), everything in the frustum is drawn until an answer fits again. Only the painted
// houses hide anything: closed boxes under a closed roof (houseBox).
// Low: test whole buildings and street clusters instead of every window and prop. A partially visible
// cluster stays in the frustum list. ?occl=1 / 0 keeps the full and disabled paths available for A/B.
const FORCED = new URLSearchParams(location.search).get('occl');
const grouped = FORCED === 'groups' || (!FORCED && MOBILE && (TIER === 'low' || TIER === 'ultra'));
export const occlusion = { on: FORCED ? FORCED !== '0' : grouped || !MOBILE || TIER === 'high', grouped,
  ms: 0 /* worker */, applyMs: 0, late: 0 /* frames without a fitting answer */, frames: 0, r: 0 };

// A painted house in plan: its middle, the direction of its width, half its width and depth, up to its eaves. A body
// lacks its front, which comes with its upper storeys (depth 0): both together are closed.
export type House = { x: number; z: number; ux: number; uz: number; hw: number; hd: number; top: number; closed: boolean };
export type Part = { batch: CityBatch; id: number };
export type Group<P extends Part = Part> = { bounds: THREE.Box3; members: P[] };

// The groups of one patch of city as the worker keeps them. Made anew when what is in it changes.
export type PackMessage = {
  key: number;
  box: Float32Array; // per group: x0, z0, x1, z1, top
  first: Int32Array; // per group: its first part (and the next one's)
  part: Float32Array; // per part, as box
  hidden: Uint8Array; // per part
  houses: Float64Array; // x, z, direction, half width, half depth, top each
};
export type Pack = { key: number; id: Int32Array; batch: CityBatch[]; groups?: Group[] };
// at: looked from, valid within r of it. cone: where the see-through cone leads (chaseCamera.ts CUT), null = there is none.
export type Ask = { at: [number, number, number]; r: number; reach: number; cone: [number, number, number] | null };

const live = new Map<number, Pack>();
let keys = 0;
let add: PackMessage[] = [], drop: number[] = [];
const E = 1e-3; // more than the rounding to 32 bits

export function pack(all: Group[], houses: House[]): Pack {
  const groups = all.filter((g) => g.members.length);
  const parts = grouped ? 0 : groups.reduce((n, g) => n + g.members.length, 0);
  const p: Pack = { key: ++keys, id: new Int32Array(parts), batch: [], groups: grouped ? groups : undefined };
  const m: PackMessage = { key: p.key, box: new Float32Array(groups.length * 5), first: new Int32Array(groups.length + 1), part: new Float32Array(parts * 5), hidden: new Uint8Array(grouped ? groups.length : parts), houses: closed(houses) };
  let k = 0;
  for (let i = 0; i < groups.length; i++) {
    const { bounds: { min, max }, members } = groups[i];
    put(m.box, i, min.x - E, min.z - E, max.x + E, max.z + E, max.y + E);
    // A one-entry span already takes the worker's whole-box path. No per-part data crosses threads.
    if (grouped) {
      m.first[i + 1] = i + 1;
      continue;
    }
    for (const { batch, id } of members) {
      const sp = batch.spheres, ext = batch.extents, x = sp[id * 4], z = sp[id * 4 + 2], hx = ext[id * 3] + E, hz = ext[id * 3 + 2] + E;
      put(m.part, k, x - hx, z - hz, x + hx, z + hz, sp[id * 4 + 1] + ext[id * 3 + 1] + E);
      p.id[k] = id;
      p.batch.push(batch);
      m.hidden[k++] = batch.hiddenIds[id];
    }
    m.first[i + 1] = k;
  }
  live.set(p.key, p);
  add.push(m);
  return p;
}

function put(a: Float32Array, i: number, x0: number, z0: number, x1: number, z1: number, top: number) {
  const o = i * 5;
  a[o] = x0;
  a[o + 1] = z0;
  a[o + 2] = x1;
  a[o + 3] = z1;
  a[o + 4] = top;
}

function closed(houses: House[]) {
  const out: number[] = [];
  for (const h of houses) {
    if (!h.hd) continue;
    // Its front stands half its depth from the middle and is as wide and high as it is.
    const front = h.closed || houses.some((f) => !f.hd && f.ux * h.ux + f.uz * h.uz > 0.9999 && f.top > h.top - 0.02 &&
      Math.abs((f.x - h.x) * h.ux + (f.z - h.z) * h.uz) < f.hw - h.hw + 0.02 && Math.abs((f.z - h.z) * h.ux - (f.x - h.x) * h.uz - h.hd) < 0.05);
    if (front) out.push(h.x, h.z, h.ux, h.uz, h.hw, h.hd, h.top);
  }
  return Float64Array.from(out);
}

// A grouped reply addresses the live membership. Invalidate it before a streamed tile reuses any ids.
export function unpack(p: Pack) {
  live.delete(p.key);
  if (p.groups) for (const g of p.groups) for (const { batch, id } of g.members) batch.reveal(id);
  const queued = add.findIndex((m) => m.key === p.key);
  if (queued >= 0) add.splice(queued, 1);
  else drop.push(p.key);
}

let worker: Worker | null = null;
let asked: Ask | null = null; // on its way
let held: Ask | null = null; // what the batches show
let askedAt = 0, lastAsk = -Infinity, answeredAt = 0;
let lag = 50; // ms from a question to the frame that uses its answer
let seen = 0;
const last = new THREE.Vector3(), speed = new THREE.Vector3(), now = new THREE.Vector3(); // m/s

function start() {
  try {
    worker = new Worker(new URL('./horizon.worker.ts', import.meta.url), { type: 'module' });
  } catch {
    occlusion.on = false;
    return;
  }
  worker.onerror = () => {
    occlusion.on = false; // drawn as if there were no houses
  };
  worker.onmessage = ({ data: { changes, ms } }: MessageEvent<{ changes: Int32Array; ms: number }>) => {
    const start = performance.now();
    for (let i = 0; i < changes.length; ) {
      const p = live.get(changes[i]), end = i + 2 + changes[i + 1];
      if (p) {
        for (let k = i + 2; k < end; k++) {
          const part = changes[k] >> 1;
          if (p.groups) {
            const hide = changes[k] & 1;
            for (const { batch, id } of p.groups[part].members) {
              if (hide) batch.hide(id);
              else batch.reveal(id);
            }
          } else if (changes[k] & 1) p.batch[part].hide(p.id[part]);
          else p.batch[part].reveal(p.id[part]);
        }
      }
      i = end;
    }
    held = asked;
    asked = null;
    answeredAt = performance.now();
    occlusion.applyMs = answeredAt - start;
    occlusion.ms = ms;
  };
}

const GAP = 80; // ms between questions at least: each costs a slow phone's main thread about a millisecond
const SPARE = 0.3; // m: braking, steering, uneven frames
const MOST = 2; // m: beyond that shrinking the houses leaves too little of them
const fits = (a: Ask, eye: THREE.Vector3, cone: THREE.Vector3 | null) =>
  Math.hypot(a.at[0] - eye.x, a.at[1] - eye.y, a.at[2] - eye.z) <= a.r && (cone ? !!a.cone && Math.hypot(a.cone[0] - cone.x, a.cone[2] - cone.z) <= a.r : true);

// Once per camera drawn: whether the batches may skip what is hidden from `eye`, and the next question.
export function lookBehind(eye: THREE.Vector3, cone: THREE.Vector3 | null, reach: number) {
  if (!occlusion.on) return (CityBatch.skipHidden = false);
  if (!worker) start();
  const t = performance.now();
  const dt = (t - seen) / 1000;
  if (dt > 0.002) {
    now.subVectors(eye, last).divideScalar(dt);
    if (dt > 0.5 || now.lengthSq() > 100 * 100) speed.set(0, 0, 0); // a cut
    else speed.lerp(now, 0.5);
    last.copy(eye);
    seen = t;
    if (answeredAt > askedAt) {
      lag += (Math.min(t - askedAt, 250) - lag) * 0.2;
      askedAt = Infinity;
    }
  }
  const ok = held !== null && fits(held, eye, cone);
  occlusion.frames++;
  if (!ok) occlusion.late++;
  if (!asked && worker && (!ok || t - lastAsk >= GAP - 8)) {
    // In use from one lag from now until the answer to the next question.
    const gap = Math.max(GAP, lag) / 1000, v = speed.length() * gap;
    const r = Math.min(v / 2 + SPARE, MOST), ahead = lag / 1000 + gap / 2;
    const still = ok && !add.length && !drop.length && v < 0.01 && held!.r <= SPARE + 0.01 && held!.reach === reach && !held!.cone === !cone;
    if (!still) {
      const at = (p: THREE.Vector3): [number, number, number] => [p.x + speed.x * ahead, p.y + speed.y * ahead, p.z + speed.z * ahead];
      asked = { at: at(eye), r, reach, cone: cone && at(cone) };
      occlusion.r = r;
      worker.postMessage({ drop, add, ask: asked }, add.flatMap((m) => [m.box.buffer, m.first.buffer, m.part.buffer, m.hidden.buffer, m.houses.buffer]));
      add = [];
      drop = [];
      askedAt = lastAsk = t;
      answeredAt = 0;
    }
  }
  return (CityBatch.skipHidden = ok);
}

// The painted houses (tools/map/kit3: grounds.py body, uppers.py), metres.
const GROUND = 3.6, STOREY = 3.2, DEEP = 10;
const HOUSE = /^P_(body|corner|up|lod)_w(\d)(?:_f(\d))?/;

// What a kit module under `matrix` adds to the houses: a body all but its front, upper storeys the front (a ground
// floor stands under each). Roofs and what is above the eaves are left out.
export function houseBox(name: string, matrix: THREE.Matrix4, out: House[]) {
  const m = HOUSE.exec(name);
  const e = matrix.elements;
  if (!m || Math.abs(e[4]) + Math.abs(e[6]) > 1e-6) return; // leaning
  const width = Number(m[2]), deep = m[1] === 'up' ? 0 : DEEP;
  const sx = Math.hypot(e[0], e[2]), sz = Math.hypot(e[8], e[10]);
  out.push({
    x: (e[0] * width - e[8] * deep) / 2 + e[12], z: (e[2] * width - e[10] * deep) / 2 + e[14], ux: e[0] / sx, uz: e[2] / sx,
    hw: width * sx / 2, hd: deep * sz / 2, top: e[5] * (GROUND + STOREY * Number(m[3])) + e[13], closed: m[1] === 'corner' || m[1] === 'lod',
  });
}
