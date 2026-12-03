import * as THREE from 'three';
import type { MeshBuilder } from '../meshBuilder';
import { FACADES, type Swatch } from '../palette';
import { MOBILE } from '../quality';
import { CURB_H, QUAY_X, RING_DEPTH, ROAD_EDGE, SIDEWALK, XS, ZS } from './district';

// Orientation landmarks and the skyline: a Galata-like stone tower rising out of the big south-east block, and
// north of the ring a hillside of terraced houses climbing to a domed mosque, reached by a stair street that lines
// up with the main avenue (driving north you see the stairs and the domes framed between the houses).
// All scenery: out of the car's reach, no colliders except the bollards at the foot of the stairs.

type Solid = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) => void;
type Rand = () => number;

const RING_Z1 = ROAD_EDGE.z1 + SIDEWALK + RING_DEPTH; // back of the north ring, where the hill starts
export const STAIR = { x: XS[2], half: 4 }; // the stair street continues the main avenue northwards
const TERRACE = { depth: 22, rise: 5, count: 6 };
const MOSQUE = { x: XS[2], z: RING_Z1 + 2 * TERRACE.depth + 18, base: 3 * TERRACE.rise, half: 16 };

const m4 = new THREE.Matrix4();
const s3 = new THREE.Vector3();
const q = new THREE.Quaternion();
const UP = new THREE.Vector3(0, 1, 0);

const cyl = (seg: number, open = false) => new THREE.CylinderGeometry(1, 1, 1, seg, 1, open);
const towerGeo = cyl(16);
const minaretGeo = cyl(10);
const coneGeo = (seg: number) => new THREE.ConeGeometry(1, 1, seg);
const towerCone = coneGeo(16);
const minaretCone = coneGeo(10);
const pyramid = new THREE.ConeGeometry(1, 1, 4).rotateY(Math.PI / 4);
const domeGeo = new THREE.SphereGeometry(1, 16, 6, 0, Math.PI * 2, 0, Math.PI / 2);
const halfDomeGeo = new THREE.SphereGeometry(1, 10, 5, 0, Math.PI, 0, Math.PI / 2);

// Shape centred at (x, y, z), scaled (sx, sy, sz), turned by yaw.
function put(mb: MeshBuilder, g: THREE.BufferGeometry, x: number, y: number, z: number, sx: number, sy: number, sz: number, s: Swatch, yaw = 0) {
  mb.shape(g, m4.compose(s3.set(x, y, z), q.setFromAxisAngle(UP, yaw), new THREE.Vector3(sx, sy, sz)), s);
}

// Box facing outward from a vertical axis at (cx, cz): `a` is the angle round it, `r` the distance of its centre.
function radial(mb: MeshBuilder, cx: number, cz: number, a: number, r: number, y: number, w: number, h: number, d: number, s: Swatch) {
  m4.compose(s3.set(cx + Math.sin(a) * r, y, cz + Math.cos(a) * r), q.setFromAxisAngle(UP, a), new THREE.Vector3(1, 1, 1));
  mb.box(m4, w, h, d, s);
}

function tower(mb: MeshBuilder, x: number, z: number) {
  const R = 6.5;
  const BODY = 34;
  put(mb, towerGeo, x, 1.5, z, R + 0.6, 3, R + 0.6, 'plinth');
  put(mb, towerGeo, x, BODY / 2, z, R, BODY, R, 'kahve');
  for (const y of [9, 18, 27]) put(mb, towerGeo, x, y, z, R + 0.08, 0.4, R + 0.08, 'concrete'); // string courses
  for (let k = 0; k < 8; k++) {
    const a = (k / 8) * Math.PI * 2 + (k % 2) * 0.2;
    for (const y of [6 + (k % 3) * 2, 15 + (k % 2) * 3, 24 + (k % 3)]) radial(mb, x, z, a, R - 0.05, y, 0.7, 1.4, 0.3, 'glass');
  }
  // Gallery: corbelled ring, balcony floor, railing posts, upper drum with tall arched windows.
  put(mb, towerGeo, x, BODY + 0.4, z, R + 0.5, 0.8, R + 0.5, 'concrete');
  put(mb, towerGeo, x, BODY + 1, z, R + 1.4, 0.4, R + 1.4, 'concrete');
  for (let k = 0; k < 24; k++) radial(mb, x, z, (k / 24) * Math.PI * 2, R + 1.3, BODY + 1.7, 0.12, 1, 0.12, 'metal');
  put(mb, towerGeo, x, BODY + 2.2, z, R + 1.35, 0.1, R + 1.35, 'metal');
  put(mb, towerGeo, x, BODY + 4.5, z, R - 0.6, 7, R - 0.6, 'kahve');
  for (let k = 0; k < 12; k++) radial(mb, x, z, (k / 12) * Math.PI * 2, R - 0.65, BODY + 4.3, 1, 4, 0.3, 'glass');
  put(mb, towerGeo, x, BODY + 8.2, z, R - 0.2, 0.5, R - 0.2, 'concrete');
  put(mb, towerCone, x, BODY + 15, z, R + 0.2, 13, R + 0.2, 'roof');
  put(mb, minaretGeo, x, BODY + 22.5, z, 0.12, 2, 0.12, 'yellow'); // finial
}

function minaret(mb: MeshBuilder, x: number, y0: number, z: number, h: number) {
  put(mb, minaretGeo, x, y0 + 2, z, 1.6, 4, 1.6, 'kirliBeyaz');
  put(mb, minaretGeo, x, y0 + h / 2, z, 1.05, h, 1.05, 'kirliBeyaz');
  for (const f of [0.55, 0.8]) {
    put(mb, minaretGeo, x, y0 + h * f, z, 1.7, 0.5, 1.7, 'white');
    put(mb, minaretGeo, x, y0 + h * f + 0.6, z, 1.6, 0.08, 1.6, 'metal');
  }
  put(mb, minaretCone, x, y0 + h + 3.5, z, 1.15, 7, 1.15, 'roof');
}

// Classical Ottoman mosque: square prayer hall, a big dome on a windowed drum, half domes on four sides, corner
// domes, four minarets and an arcaded courtyard with little domes facing the city.
function mosque(mb: MeshBuilder) {
  const { x, z, base: y, half: H } = MOSQUE;
  const WALL = 14;
  mb.boxWorld(x - H, x + H, y, y + WALL, z - H, z + H, 'kirliBeyaz');
  mb.boxWorld(x - H - 0.2, x + H + 0.2, y + WALL, y + WALL + 0.6, z - H - 0.2, z + H + 0.2, 'concrete');
  for (let k = 0; k < 6; k++) {
    const u = -H + 3 + k * ((2 * H - 6) / 5);
    for (const wy of [4, 9.5]) {
      mb.boxWorld(x + u - 0.6, x + u + 0.6, y + wy, y + wy + 2.6, z - H - 0.05, z - H + 0.05, 'glass');
      mb.boxWorld(x - H - 0.05, x - H + 0.05, y + wy, y + wy + 2.6, z + u - 0.6, z + u + 0.6, 'glass');
      mb.boxWorld(x + H - 0.05, x + H + 0.05, y + wy, y + wy + 2.6, z + u - 0.6, z + u + 0.6, 'glass');
    }
  }
  const top = y + WALL + 0.6;
  for (const [cx, cz] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
    put(mb, towerGeo, x + cx * (H - 3), top + 1, z + cz * (H - 3), 2.4, 2, 2.4, 'kirliBeyaz');
    put(mb, domeGeo, x + cx * (H - 3), top + 2, z + cz * (H - 3), 2.6, 2.4, 2.6, 'roof');
  }
  // Half domes lean on the drum from all four sides.
  for (let k = 0; k < 4; k++) {
    const a = (k * Math.PI) / 2;
    put(mb, halfDomeGeo, x + Math.sin(a) * 4, top, z + Math.cos(a) * 4, 9, 7, 9, 'roof', a);
  }
  put(mb, towerGeo, x, top + 4.5, z, 10, 5, 10, 'kirliBeyaz');
  for (let k = 0; k < 16; k++) radial(mb, x, z, (k / 16) * Math.PI * 2, 9.95, top + 4.5, 1, 2.4, 0.3, 'glass');
  put(mb, domeGeo, x, top + 7, z, 10.6, 9, 10.6, 'roof');
  put(mb, minaretGeo, x, top + 17, z, 0.15, 2.4, 0.15, 'yellow');
  // Courtyard toward the city: low arcade walls and a row of small domes.
  const cz0 = z - H - 22;
  mb.boxWorld(x - H, x + H, y, y + 0.3, cz0, z - H, 'sidewalk');
  for (const s of [-1, 1]) mb.boxWorld(x + s * H - 0.8, x + s * H + 0.8, y, y + 6, cz0, z - H, 'kirliBeyaz');
  mb.boxWorld(x - H, x + H, y, y + 6, cz0 - 0.8, cz0 + 0.8, 'kirliBeyaz');
  mb.boxWorld(x - 2.5, x + 2.5, y + 0.3, y + 5, cz0 - 0.85, cz0 + 0.85, 'door');
  for (let k = 0; k < 7; k++) {
    const u = -H + 2.3 + k * ((2 * H - 4.6) / 6);
    put(mb, domeGeo, x + u, y + 6, cz0, 2, 1.6, 2, 'roof');
    for (const s of [-1, 1]) put(mb, domeGeo, x + s * H, y + 6, cz0 + 3 + k * 2.6, 1.5, 1.2, 1.5, 'roof');
  }
  put(mb, towerGeo, x, y + 1, cz0 + 11, 2.5, 2, 2.5, 'concrete'); // şadırvan
  put(mb, domeGeo, x, y + 3.6, cz0 + 11, 3, 1.8, 3, 'roof');
  for (const [mx, mz] of [[-H - 2, cz0 - 1], [H + 2, cz0 - 1], [-H - 1, z + H + 1], [H + 1, z + H + 1]]) {
    minaret(mb, x + mx, y, mz, mz < z ? 44 : 52);
  }
}

// Simple far-away house: plastered box, a window per bay on each floor facing the city, flat or hipped roof.
function farHouse(mb: MeshBuilder, rand: Rand, x0: number, x1: number, y: number, z0: number, z1: number) {
  const floors = 2 + Math.floor(rand() * 3);
  const h = floors * 3;
  const facade = FACADES[Math.floor(rand() * FACADES.length)];
  mb.boxWorld(x0, x1, y, y + h, z0, z1, facade);
  const bays = MOBILE ? 1 : Math.max(1, Math.round((x1 - x0) / 3)); // phones: one window band per floor
  for (let f = 0; f < floors; f++) {
    for (let b = 0; b < bays; b++) {
      const u = x0 + ((b + 0.5) * (x1 - x0)) / bays;
      const hw = MOBILE ? (x1 - x0) / 2 - 1 : 0.55;
      mb.boxWorld(u - hw, u + hw, y + f * 3 + 1, y + f * 3 + 2.4, z0 - 0.06, z0, 'glass');
    }
  }
  if (rand() < 0.6) put(mb, pyramid, (x0 + x1) / 2, y + h + 1.1, (z0 + z1) / 2, (x1 - x0) * 0.75, 2.2, (z1 - z0) * 0.75, 'kiremitCati');
  else mb.boxWorld(x0 - 0.1, x1 + 0.1, y + h, y + h + 0.5, z0 - 0.1, z1 + 0.1, 'trim');
}

// One flight of public stairs between two levels along +z, with cheek walls.
function stairFlight(mb: MeshBuilder, z0: number, z1: number, y0: number, y1: number) {
  const { x, half } = STAIR;
  const n = Math.max(1, Math.round((y1 - y0) / 0.3));
  const run = (z1 - z0) / n;
  for (let k = 0; k < n; k++) {
    const top = y0 + ((k + 1) * (y1 - y0)) / n;
    mb.boxWorld(x - half, x + half, y0, top, z0 + k * run, z1, k % 2 ? 'sidewalk' : 'curb');
  }
  for (const s of [-1, 1]) mb.boxWorld(x + s * half - 0.3, x + s * half + 0.3, y0, y1 + 0.9, z0, z1, 'concrete');
}

export function buildLandmarks(mb: MeshBuilder, solid: Solid, rand: Rand) {
  // The tower stands in the courtyard of the merged block between the two eastern streets.
  tower(mb, (XS[3] + XS[4]) / 2, (ZS[0] + ZS[2]) / 2);

  // Hillside: terraces with stone retaining walls, houses along each terrace edge.
  const hx0 = ROAD_EDGE.x0 - SIDEWALK - RING_DEPTH - 80;
  for (let k = 0; k < TERRACE.count; k++) {
    const z0 = RING_Z1 + k * TERRACE.depth;
    const y = (k + 1) * TERRACE.rise;
    mb.boxWorld(hx0, QUAY_X, 0, y, z0, z0 + TERRACE.depth, k % 2 ? 'kahve' : 'plinth');
    let x = hx0;
    while (x < QUAY_X - 8) {
      const w = 7 + rand() * 7;
      const nearStair = Math.abs(x + w / 2 - STAIR.x) < STAIR.half + w / 2 + 2;
      const nearMosque = k >= 1 && k <= 4 && Math.abs(x + w / 2 - MOSQUE.x) < MOSQUE.half + 8 + w / 2;
      if (!nearStair && !nearMosque) farHouse(mb, rand, x, x + w - 0.4, y, z0 + 2 + rand() * 2, z0 + 11 + rand() * 4);
      x += w;
    }
  }
  // Mosque platform from the second terrace wall back into the hill.
  const pz0 = RING_Z1 + TERRACE.depth;
  mb.boxWorld(MOSQUE.x - MOSQUE.half - 8, MOSQUE.x + MOSQUE.half + 8, 0, MOSQUE.base, pz0, MOSQUE.z + MOSQUE.half + 6, 'kahve');
  mosque(mb);

  // Stair street: from the north ring sidewalk up through the gap in the ring to the first terrace, then a
  // second flight up the platform wall to the courtyard gate.
  const foot = ROAD_EDGE.z1 + SIDEWALK;
  mb.boxWorld(STAIR.x - STAIR.half, STAIR.x + STAIR.half, 0, CURB_H, foot, RING_Z1, 'sidewalk');
  stairFlight(mb, foot + 1.5, RING_Z1, CURB_H, TERRACE.rise);
  stairFlight(mb, RING_Z1 + 6, pz0, TERRACE.rise, MOSQUE.base);
  // Steel bollards across the foot: no driving up.
  for (let bx = STAIR.x - STAIR.half + 0.5; bx <= STAIR.x + STAIR.half - 0.4; bx += 1.15) {
    mb.boxWorld(bx - 0.09, bx + 0.09, CURB_H, CURB_H + 0.9, foot + 0.6, foot + 0.78, 'metal');
    mb.boxWorld(bx - 0.1, bx + 0.1, CURB_H + 0.62, CURB_H + 0.72, foot + 0.59, foot + 0.79, 'white');
    solid(bx - 0.09, bx + 0.09, CURB_H, CURB_H + 0.9, foot + 0.6, foot + 0.78);
  }
}
