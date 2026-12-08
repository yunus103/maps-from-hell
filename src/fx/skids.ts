import * as THREE from 'three';
import { splitTwoSided, twoSidedPair } from '../twoSided';

// Skid marks: one ribbon mesh per scene, written as a ring buffer of quads. Each wheel keeps its last edge pair so
// consecutive quads share edges and the mark reads as one continuous stripe; the oldest quads get overwritten.

const HALF_WIDTH = 0.12; // m
const MIN_STEP = 0.3; // m between ribbon points
const MAX_STEP = 3; // a longer jump (reset, teleport) starts a new stripe
const LIFT = 0.025; // m above the contact
const COLOR = 0.06; // near-black rubber

type Trail = { on: boolean; lx: number; ly: number; lz: number; rx: number; ry: number; rz: number; cx: number; cz: number };

export function createSkids(scene: THREE.Scene, maxSegments: number, wheels: number) {
  const pos = new Float32Array(maxSegments * 4 * 3);
  const col = new Float32Array(maxSegments * 4 * 4);
  const index = new Uint32Array(maxSegments * 6);
  for (let i = 0; i < maxSegments; i++) {
    const v = i * 4;
    index.set([v, v + 1, v + 2, v, v + 2, v + 3], i * 6);
  }
  const geo = new THREE.BufferGeometry();
  const posAttr = new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage);
  const colAttr = new THREE.BufferAttribute(col, 4).setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('position', posAttr);
  geo.setAttribute('color', colAttr);
  geo.setIndex(new THREE.BufferAttribute(index, 1));
  const mat = new THREE.MeshBasicMaterial({
    vertexColors: true,
    transparent: true,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
    side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(geo, mat);
  splitTwoSided(mesh, twoSidedPair(mat));
  mesh.frustumCulled = false;
  mesh.renderOrder = 1;
  scene.add(mesh);
  const trails: Trail[] = Array.from({ length: wheels }, () => ({ on: false, lx: 0, ly: 0, lz: 0, rx: 0, ry: 0, rz: 0, cx: 0, cz: 0 }));
  let next = 0;

  // (x, y, z): contact point; (sx, sz): unit sideways vector of the car; alpha 0 lifts the pen.
  function mark(wheel: number, x: number, y: number, z: number, sx: number, sz: number, alpha: number) {
    const t = trails[wheel];
    if (alpha <= 0) {
      t.on = false;
      return;
    }
    const d = Math.hypot(x - t.cx, z - t.cz);
    if (t.on && d < MIN_STEP) return;
    const lx = x + sx * HALF_WIDTH, lz = z + sz * HALF_WIDTH;
    const rx = x - sx * HALF_WIDTH, rz = z - sz * HALF_WIDTH;
    const yy = y + LIFT;
    if (t.on && d < MAX_STEP) {
      const i = next;
      next = (next + 1) % maxSegments;
      const p = i * 12;
      pos[p] = t.lx, pos[p + 1] = t.ly, pos[p + 2] = t.lz;
      pos[p + 3] = t.rx, pos[p + 4] = t.ry, pos[p + 5] = t.rz;
      pos[p + 6] = rx, pos[p + 7] = yy, pos[p + 8] = rz;
      pos[p + 9] = lx, pos[p + 10] = yy, pos[p + 11] = lz;
      for (let k = i * 16; k < i * 16 + 16; k += 4) {
        col[k] = col[k + 1] = col[k + 2] = COLOR;
        col[k + 3] = alpha;
      }
      posAttr.addUpdateRange(i * 12, 12);
      colAttr.addUpdateRange(i * 16, 16);
      posAttr.needsUpdate = colAttr.needsUpdate = true;
    }
    t.on = true;
    t.lx = lx, t.ly = yy, t.lz = lz;
    t.rx = rx, t.ry = yy, t.rz = rz;
    t.cx = x, t.cz = z;
  }

  function clear() {
    col.fill(0);
    colAttr.clearUpdateRanges();
    colAttr.needsUpdate = true;
    for (const t of trails) t.on = false;
  }

  return { mark, clear };
}
