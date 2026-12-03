import * as THREE from 'three';
import type { MeshBuilder } from '../meshBuilder';
import type { Swatch } from '../palette';
import { CURB_H, QUAY_X, RING_DEPTH, ROAD_EDGE, SIDEWALK, ZS } from './district';

// The east edge: a promenade along the sea wall, the Bosphorus to the horizon (fog does the far shore), a ferry
// pier with its terminal and a moored ferry, and a few fishing boats. Scenery only: an invisible wall on the sea
// wall keeps the car on land.

type Solid = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) => void;

const SEA_Y = -0.9; // water surface, below the promenade
const SEA_FAR = 700;
const PIER = { z: ZS[2], half: 6, length: 34 };

const bollardGeo = new THREE.CylinderGeometry(0.16, 0.2, 0.6, 8);
const hullCapGeo = new THREE.CylinderGeometry(1, 1, 1, 12, 1, false, 0, Math.PI);
const funnelGeo = new THREE.CylinderGeometry(0.7, 0.8, 2.4, 10);
const m4 = new THREE.Matrix4();

function boat(mb: MeshBuilder, x: number, z: number, len: number, hull: Swatch, trim: Swatch) {
  const w = len * 0.32;
  mb.boxWorld(x - w / 2, x + w / 2, SEA_Y - 0.3, SEA_Y + 0.6, z - len / 2, z + len / 2, hull);
  mb.boxWorld(x - w / 2 - 0.03, x + w / 2 + 0.03, SEA_Y + 0.6, SEA_Y + 0.72, z - len / 2, z + len / 2, trim);
  mb.boxWorld(x - w * 0.3, x + w * 0.3, SEA_Y + 0.72, SEA_Y + 1.7, z - len * 0.05, z + len * 0.2, 'white'); // wheelhouse
  mb.boxWorld(x - w * 0.32, x + w * 0.32, SEA_Y + 1.7, SEA_Y + 1.8, z - len * 0.07, z + len * 0.22, trim);
}

// Classic white city ferry with a dark band, two decks and a black-topped funnel, rounded at both ends. Its
// length runs along world x (moored alongside the pier).
function ferry(mb: MeshBuilder, x: number, z: number) {
  const f = new THREE.Matrix4().makeTranslation(x, 0, z).multiply(new THREE.Matrix4().makeRotationY(Math.PI / 2));
  const b = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, s: Swatch) => mb.boxIn(f, x0, x1, SEA_Y + y0, SEA_Y + y1, z0, z1, s);
  const [hw, hl] = [4.5, 15];
  b(-hw, hw, -0.5, 1.6, -hl, hl, 'metal');
  b(-hw, hw, 1.6, 2.6, -hl, hl, 'white');
  for (const s of [-1, 1]) {
    m4.makeTranslation(0, SEA_Y + 1.05, s * hl).premultiply(f).multiply(new THREE.Matrix4().makeRotationY(s > 0 ? -Math.PI / 2 : Math.PI / 2)).scale(new THREE.Vector3(hw, 3.1, hw));
    mb.shape(hullCapGeo, m4, 'white');
  }
  b(-hw + 0.4, hw - 0.4, 2.6, 4.8, -hl + 2, hl - 2, 'white'); // main deck house
  for (let k = 0; k < 9; k++) {
    const zz = -hl + 3.5 + k * 2.9;
    for (const s of [-1, 1]) b(s * (hw - 0.42) - 0.03, s * (hw - 0.42) + 0.03, 3.2, 4.2, zz - 0.9, zz + 0.9, 'glass');
  }
  b(-hw, hw, 4.8, 5, -hl + 1, hl - 1, 'trim'); // upper deck
  b(-2.5, 2.5, 5, 6.6, -3, 3, 'white'); // bridge
  b(-2.55, 2.55, 5.8, 6.3, -2.9, 2.9, 'glass');
  mb.shape(funnelGeo, m4.makeTranslation(0, SEA_Y + 7.6, 5).premultiply(f), 'white');
  mb.shape(funnelGeo, m4.makeTranslation(0, SEA_Y + 8.9, 5).premultiply(f).scale(new THREE.Vector3(1, 0.25, 1)), 'metal');
}

// İskele: two-storey timber terminal with a pitched roof and a little clock turret, at the pier head.
function terminal(mb: MeshBuilder, x0: number, x1: number, z0: number, z1: number) {
  const y = CURB_H;
  mb.boxWorld(x0, x1, y, y + 3.4, z0, z1, 'krem');
  mb.boxWorld(x0 - 0.1, x1 + 0.1, y + 3.4, y + 3.6, z0 - 0.1, z1 + 0.1, 'ahsap');
  mb.boxWorld(x0 + 0.5, x1 - 0.5, y + 3.6, y + 6.4, z0 + 0.5, z1 - 0.5, 'krem');
  for (let k = 0; k < 4; k++) {
    const zz = z0 + 1.5 + (k * (z1 - z0 - 3)) / 3;
    for (const xx of [x0 - 0.02, x1 + 0.02]) mb.boxWorld(xx - 0.03, xx + 0.03, y + 0.6, y + 2.8, zz - 0.6, zz + 0.6, 'glass');
    for (const xx of [x0 + 0.48, x1 - 0.48]) mb.boxWorld(xx - 0.03, xx + 0.03, y + 4.2, y + 5.8, zz - 0.5, zz + 0.5, 'glass');
  }
  // Pitched roof as two tilted slabs.
  const w = (x1 - x0) / 2;
  const cx = (x0 + x1) / 2;
  for (const s of [-1, 1]) {
    m4.makeTranslation(cx + s * w * 0.48, y + 7.1, (z0 + z1) / 2).multiply(new THREE.Matrix4().makeRotationZ(-s * 0.5));
    mb.box(m4, w * 1.15, 0.2, z1 - z0 + 0.6, 'kiremitCati');
  }
  mb.boxWorld(cx - 1, cx + 1, y + 7, y + 10, z0 + 1, z0 + 3, 'krem');
  mb.boxWorld(cx - 0.6, cx + 0.6, y + 8.2, y + 9.4, z0 + 0.98, z0 + 1, 'white'); // clock face
  mb.boxWorld(cx - 1.2, cx + 1.2, y + 10, y + 10.3, z0 + 0.8, z0 + 3.2, 'kiremitCati');
}

export function buildWaterfront(mb: MeshBuilder, solid: Solid, lampPost: (foot: THREE.Vector3, toRoad: THREE.Vector3) => void) {
  const E = ROAD_EDGE;
  const z0 = E.z0 - SIDEWALK - RING_DEPTH - 40;
  const z1 = E.z1 + SIDEWALK + RING_DEPTH + 40;
  // Promenade: raised paving from the east street to the sea wall, granite edge on top of a concrete wall.
  mb.boxWorld(E.x1, QUAY_X, 0, CURB_H, z0, z1, 'sidewalk');
  mb.boxWorld(E.x1, E.x1 + 0.25, 0, CURB_H + 0.01, z0, z1, 'curb');
  solid(E.x1, QUAY_X, 0, CURB_H, z0, z1);
  mb.boxWorld(QUAY_X - 0.6, QUAY_X, SEA_Y - 1, CURB_H + 0.12, z0, z1, 'curb');
  mb.boxWorld(QUAY_X, QUAY_X + SEA_FAR, SEA_Y - 0.2, SEA_Y, z0 - SEA_FAR, z1 + SEA_FAR, 'water');
  solid(QUAY_X - 0.6, QUAY_X + 2, 0, 3, z0, z1); // invisible: keeps the car out of the sea

  // Mooring bollards, benches facing the water and lamps along the edge.
  for (let z = z0 + 4; z < z1; z += 9) {
    if (Math.abs(z - PIER.z) < PIER.half + 2) continue;
    mb.shape(bollardGeo, m4.makeTranslation(QUAY_X - 0.9, CURB_H + 0.3, z), 'metal');
    if (Math.round(z / 9) % 3 === 0) {
      const bx = QUAY_X - 3;
      mb.boxWorld(bx - 0.25, bx + 0.25, CURB_H + 0.42, CURB_H + 0.5, z - 0.9, z + 0.9, 'ahsap');
      mb.boxWorld(bx - 0.3, bx - 0.24, CURB_H + 0.5, CURB_H + 0.95, z - 0.9, z + 0.9, 'ahsap');
      for (const dz of [-0.75, 0.75]) mb.boxWorld(bx - 0.2, bx + 0.2, CURB_H, CURB_H + 0.42, z + dz - 0.05, z + dz + 0.05, 'metal');
    }
    if (Math.round(z / 9) % 3 === 1) lampPost(new THREE.Vector3(QUAY_X - 1.6, CURB_H, z), new THREE.Vector3(-1, 0, 0));
  }

  // Ferry pier on piles, terminal at its head, ferry moored alongside.
  const px0 = QUAY_X;
  const px1 = QUAY_X + PIER.length;
  mb.boxWorld(px0, px1, CURB_H - 0.3, CURB_H, PIER.z - PIER.half, PIER.z + PIER.half, 'ahsap');
  for (let x = px0 + 2; x < px1; x += 4) {
    for (const s of [-1, 1]) mb.boxWorld(x - 0.2, x + 0.2, SEA_Y - 0.5, CURB_H - 0.3, PIER.z + s * (PIER.half - 0.3) - 0.2, PIER.z + s * (PIER.half - 0.3) + 0.2, 'metal');
  }
  for (const s of [-1, 1]) mb.boxWorld(px0, px1 - 12, CURB_H, CURB_H + 1, PIER.z + s * PIER.half - 0.04, PIER.z + s * PIER.half + 0.04, 'white');
  terminal(mb, px1 - 12, px1, PIER.z - PIER.half + 0.5, PIER.z + PIER.half - 0.5);
  ferry(mb, px1 - 6, PIER.z + PIER.half + 5.5);

  boat(mb, QUAY_X + 4, PIER.z - 30, 7, 'blue', 'white');
  boat(mb, QUAY_X + 4.5, PIER.z - 42, 6, 'red', 'white');
  boat(mb, QUAY_X + 5, PIER.z + 48, 8, 'green', 'yellow');
  boat(mb, QUAY_X + 60, PIER.z - 90, 9, 'white', 'blue');
}
