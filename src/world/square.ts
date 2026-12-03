import * as THREE from 'three';
import type { MeshBuilder } from '../meshBuilder';
import type { Swatch } from '../palette';
import { CURB_H } from './district';

// The meydan: the open corner of one block (block.ts keeps houses on two sides) with plane trees, a fountain,
// a tea garden under umbrellas with its çay ocağı, benches, and bollards along the two street sides so the
// square is never a shortcut. The simit cart at its south edge comes from streetProps.ts.

type Solid = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) => void;
type Rand = () => number;
export type SquareRect = { x0: number; x1: number; z0: number; z1: number }; // x1 / z0 sides face streets

const Y = CURB_H;
const m4 = new THREE.Matrix4();
const s3 = new THREE.Vector3();
const q = new THREE.Quaternion();
const cylGeo = new THREE.CylinderGeometry(1, 1, 1, 8);
const octGeo = new THREE.CylinderGeometry(1, 1, 1, 8);
const coneGeo = new THREE.ConeGeometry(1, 1, 8);
const blobGeo = new THREE.IcosahedronGeometry(1, 0);

function put(mb: MeshBuilder, g: THREE.BufferGeometry, x: number, y: number, z: number, sx: number, sy: number, sz: number, s: Swatch) {
  mb.shape(g, m4.compose(s3.set(x, y, z), q.identity(), new THREE.Vector3(sx, sy, sz)), s);
}

function planeTree(mb: MeshBuilder, solid: Solid, rand: Rand, x: number, z: number) {
  const h = 5 + rand() * 2;
  put(mb, cylGeo, x, Y + 0.1, z, 1.1, 0.2, 1.1, 'concrete'); // tree pit ring
  put(mb, cylGeo, x, Y + h / 2, z, 0.35, h, 0.35, 'kahve');
  for (let k = 0; k < 5; k++) {
    const a = (k / 5) * Math.PI * 2 + rand();
    const r = k === 0 ? 0 : 2 + rand();
    const s = 2.6 + rand() * 1.2;
    put(mb, blobGeo, x + Math.sin(a) * r, Y + h + 1.5 + rand() * 1.5, z + Math.cos(a) * r, s, s * 0.8, s, k % 2 ? 'hedge' : 'yesil');
  }
  solid(x - 0.4, x + 0.4, Y, Y + h, z - 0.4, z + 0.4);
}

function fountain(mb: MeshBuilder, solid: Solid, x: number, z: number) {
  put(mb, octGeo, x, Y + 0.3, z, 3, 0.6, 3, 'curb');
  put(mb, octGeo, x, Y + 0.55, z, 2.7, 0.1, 2.7, 'water');
  put(mb, octGeo, x, Y + 1.2, z, 0.6, 1.8, 0.6, 'kirliBeyaz');
  put(mb, octGeo, x, Y + 2.2, z, 1.2, 0.25, 1.2, 'kirliBeyaz');
  put(mb, coneGeo, x, Y + 2.7, z, 0.5, 0.8, 0.5, 'roof');
  solid(x - 2.6, x + 2.6, Y, Y + 0.8, z - 2.6, z + 2.6);
}

function teaTable(mb: MeshBuilder, rand: Rand, x: number, z: number) {
  put(mb, cylGeo, x, Y + 0.7, z, 0.38, 0.05, 0.38, 'white');
  put(mb, cylGeo, x, Y + 0.35, z, 0.04, 0.7, 0.04, 'metal');
  for (let g = 0; g < 2 + Math.floor(rand() * 3); g++) put(mb, cylGeo, x + (rand() - 0.5) * 0.4, Y + 0.78, z + (rand() - 0.5) * 0.4, 0.035, 0.1, 0.035, 'tea');
  const stools: Swatch[] = ['red', 'blue', 'green', 'yellow'];
  for (let k = 0; k < 3; k++) {
    const a = (k / 3) * Math.PI * 2 + rand();
    put(mb, cylGeo, x + Math.sin(a) * 0.65, Y + 0.2, z + Math.cos(a) * 0.65, 0.18, 0.4, 0.18, stools[Math.floor(rand() * stools.length)]);
  }
}

function bench(mb: MeshBuilder, x: number, z: number, alongX: boolean) {
  const [hx, hz] = alongX ? [0.9, 0.25] : [0.25, 0.9];
  mb.boxWorld(x - hx, x + hx, Y + 0.42, Y + 0.5, z - hz, z + hz, 'ahsap');
  for (const k of [-0.75, 0.75]) {
    const [dx, dz] = alongX ? [k, 0] : [0, k];
    mb.boxWorld(x + dx - 0.05, x + dx + 0.05, Y, Y + 0.42, z + dz - 0.2, z + dz + 0.2, 'metal');
  }
}

export function buildSquare(mb: MeshBuilder, solid: Solid, rand: Rand, r: SquareRect) {
  // Stone paving bands over the sidewalk slab.
  for (let x = r.x0 + 4; x < r.x1 - 1; x += 6) mb.boxWorld(x - 0.2, x + 0.2, Y, Y + 0.01, r.z0 + 1, r.z1, 'plinth');
  for (let z = r.z0 + 4; z < r.z1; z += 6) mb.boxWorld(r.x0, r.x1 - 1, Y, Y + 0.01, z - 0.2, z + 0.2, 'plinth');

  const cx = (r.x0 + r.x1) / 2 + 2;
  const cz = (r.z0 + r.z1) / 2;
  fountain(mb, solid, cx, cz + 2);
  for (const [tx, tz] of [[r.x0 + 3, r.z0 + 4], [r.x1 - 4, r.z0 + 4], [r.x0 + 3, r.z1 - 4], [r.x1 - 4, r.z1 - 4]]) planeTree(mb, solid, rand, tx, tz);

  // Çay ocağı kiosk against the house row, its tables spread toward the fountain under two umbrellas.
  const kx = r.x0 + 1.3;
  mb.boxWorld(kx - 1.2, kx + 1.2, Y, Y + 2.6, cz - 2, cz + 2, 'okra');
  mb.boxWorld(kx + 1.15, kx + 1.25, Y + 1, Y + 2.1, cz - 1.5, cz + 1.5, 'glass');
  mb.boxWorld(kx - 1.4, kx + 1.6, Y + 2.6, Y + 2.8, cz - 2.2, cz + 2.2, 'red');
  mb.boxWorld(kx + 1.25, kx + 1.6, Y + 0.95, Y + 1.05, cz - 1.8, cz + 1.8, 'ahsap'); // counter
  put(mb, cylGeo, kx + 1.4, Y + 1.3, cz + 1, 0.2, 0.5, 0.2, 'metal'); // samovar
  solid(kx - 1.2, kx + 1.6, Y, Y + 2.6, cz - 2, cz + 2);
  for (let i = 0; i < 3; i++) {
    for (let j = 0; j < 3; j++) {
      teaTable(mb, rand, kx + 3.5 + i * 2.1, cz - 5.5 + j * 2.4 + (i % 2) * 0.6);
      teaTable(mb, rand, kx + 3.5 + i * 2.1, cz + 6 + j * 2.1);
    }
  }
  for (const [ux, uz, s] of [[kx + 5.6, cz - 3, 'red'], [kx + 5.6, cz + 8, 'white']] as [number, number, Swatch][]) {
    put(mb, cylGeo, ux, Y + 1.2, uz, 0.05, 2.4, 0.05, 'metal');
    put(mb, coneGeo, ux, Y + 2.6, uz, 2.4, 0.6, 2.4, s);
  }
  bench(mb, cx + 4, cz + 2, false);
  bench(mb, cx - 4, cz + 2, false);
  bench(mb, cx, r.z1 - 1, true);

  // Bollards along both street sides (curb at x1 and z0).
  const post = (x: number, z: number) => {
    mb.boxWorld(x - 0.09, x + 0.09, Y, Y + 0.85, z - 0.09, z + 0.09, 'metal');
    mb.boxWorld(x - 0.1, x + 0.1, Y + 0.6, Y + 0.7, z - 0.1, z + 0.1, 'white');
    solid(x - 0.09, x + 0.09, Y, Y + 0.85, z - 0.09, z + 0.09);
  };
  for (let x = r.x0 + 0.6; x < r.x1 - 0.5; x += 1.4) post(x, r.z0 + 0.25);
  for (let z = r.z0 + 2; z < r.z1; z += 1.4) post(r.x1 - 0.25, z);
}
