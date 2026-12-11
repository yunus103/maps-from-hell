import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { MeshBuilder } from '../meshBuilder';
import { worldMaterial, type Swatch } from '../palette';
import type { BlockerKind, RoadEdge } from '../game/types';
import type { WorldGraph } from './roadGraph';

// Fake-road blockers: whatever ends the "street" YOLDAŞ swears is there. Each spans building line to building
// line at the spot traps.ts picks, looks the same from both ends and has one solid collider the car can't climb.
// Most kinds keep a low or road-like silhouette (painted road, water at street level, tables, a thin barrier
// arm) so a fake still reads as a through street from the junction and only gives itself away up close.

// Spots for placing the car stay this far from a blocker centre (deepest blocker, the mosque courtyard, + 6 m).
export const BLOCKER_CLEAR = 11;

const STEP = { count: 7, rise: 0.3, tread: 0.35 }; // + the final rise onto the landing = 8 steps, 2.4 m
const LANDING_HALF = 1;
const STAIRS_HALF = LANDING_HALF + STEP.count * STEP.tread;
const STAIRS_TOP = (STEP.count + 1) * STEP.rise;

// Builders work in a local frame: x across the street (±half), y up, z along it. They return the collider's
// half depth along z and its height. `curb` is the sidewalk height.
type Builder = (mb: MeshBuilder, f: THREE.Matrix4, half: number, road: number, rand: () => number, curb: number) => { depth: number; height: number };

const tmp = new THREE.Matrix4();
const rot = new THREE.Matrix4();

// Box of length `len` along local z, tilted up by `angle` around x, centred at (x, y, z).
function tilted(mb: MeshBuilder, f: THREE.Matrix4, x: number, y: number, z: number, angle: number, sx: number, sy: number, len: number, s: Swatch) {
  tmp.makeTranslation(x, y, z).premultiply(f).multiply(rot.makeRotationX(angle));
  mb.box(tmp, sx, sy, len, s);
}

const wall: Builder = (mb, f, half, _road, rand) => {
  const H = 2.6;
  mb.boxIn(f, -half, half, 0, 0.35, -0.5, 0.5, 'concrete'); // footing
  mb.boxIn(f, -half, half, 0, H, -0.4, 0.4, 'kiremit');
  mb.boxIn(f, -half - 0.05, half + 0.05, H, H + 0.16, -0.48, 0.48, 'concrete');
  // Concrete piers every few metres break up the long brick face.
  const piers = Math.round((half * 2) / 3.5);
  for (let k = 0; k <= piers; k++) {
    const x = -half + 0.25 + (k / piers) * (half * 2 - 0.5);
    mb.boxIn(f, x - 0.25, x + 0.25, 0, H + 0.1, -0.47, 0.47, 'concrete');
  }
  // Paint stripes on both faces, graffiti-ish.
  const paint: Swatch[] = ['trim', 'yellow', 'blue', 'red', 'white', 'green'];
  for (const s of [-1, 1]) {
    for (let k = 0; k < 7; k++) {
      const len = 0.8 + rand() * 2.2;
      const x = -half + 0.6 + rand() * (half * 2 - 1.2 - len);
      const y = 0.5 + rand() * 1.6;
      const z = s * 0.41;
      mb.boxIn(f, x, x + len, y, y + 0.12 + rand() * 0.25, z - 0.01, z + 0.01, paint[Math.floor(rand() * paint.length)]);
    }
  }
  return { depth: 0.5, height: H };
};

// The street "continues" as a public stairway: steps rise from both approaches to a landing.
const stairs: Builder = (mb, f, half, road) => {
  mb.boxIn(f, -half, half, 0, STAIRS_TOP, -LANDING_HALF, LANDING_HALF, 'concrete');
  const angle = Math.atan2(STAIRS_TOP, STEP.count * STEP.tread);
  const slope = Math.hypot(STAIRS_TOP, STEP.count * STEP.tread);
  const mid = LANDING_HALF + (STEP.count * STEP.tread) / 2;
  const rails = [-half + 0.35, -road / 4, road / 4, half - 0.35];
  for (const s of [-1, 1]) {
    for (let k = 0; k < STEP.count; k++) {
      const top = (k + 1) * STEP.rise;
      const z0 = LANDING_HALF + (STEP.count - 1 - k) * STEP.tread;
      const [a, b] = s > 0 ? [z0, z0 + STEP.tread] : [-z0 - STEP.tread, -z0];
      mb.boxIn(f, -half, half, 0, top, a, b, 'sidewalk');
      // Lighter nosing on the outer edge of each tread.
      const [n0, n1] = s > 0 ? [b - 0.06, b + 0.01] : [a - 0.01, a + 0.06];
      mb.boxIn(f, -half, half, top - 0.04, top + 0.01, n0, n1, 'curb');
    }
    // Sloped concrete cheek walls on both sides, and handrails on posts.
    for (const x of [-half + 0.15, half - 0.15]) {
      tilted(mb, f, x, STAIRS_TOP / 2 + 0.2, s * mid, s * angle, 0.3, 0.5, slope + 0.2, 'concrete');
    }
    for (const x of rails) {
      tilted(mb, f, x, STAIRS_TOP / 2 + 1, s * mid, s * angle, 0.06, 0.06, slope, 'metal');
      for (const [z, y] of [[s * (STAIRS_HALF - 0.15), STEP.rise], [s * (LANDING_HALF + 0.1), STAIRS_TOP]]) {
        mb.boxIn(f, x - 0.03, x + 0.03, y, y + 1, z - 0.03, z + 0.03, 'metal');
      }
    }
  }
  return { depth: STAIRS_HALF, height: 1.5 };
};

const bollardGeo = new THREE.CylinderGeometry(0.09, 0.11, 1, 8);
const bandGeo = new THREE.CylinderGeometry(0.105, 0.105, 0.1, 8);

// Jersey barriers across the road, a striped plank barricade over them, steel bollards across the sidewalks.
const bollards: Builder = (mb, f, half, road, _rand, curb) => {
  const segs = Math.round(road / 2);
  const w = road / segs;
  for (let k = 0; k < segs; k++) {
    const x0 = -road / 2 + k * w + 0.03;
    const x1 = x0 + w - 0.06;
    const s: Swatch = k % 2 ? 'white' : 'orange';
    mb.boxIn(f, x0, x1, 0, 0.3, -0.32, 0.32, s);
    mb.boxIn(f, x0, x1, 0.3, 0.6, -0.2, 0.2, s);
    mb.boxIn(f, x0, x1, 0.6, 0.95, -0.13, 0.13, s);
  }
  for (const x of [-road / 2 + 0.4, 0, road / 2 - 0.4]) mb.boxIn(f, x - 0.04, x + 0.04, 0.95, 1.5, -0.04, 0.04, 'metal');
  const stripes = Math.round(road / 0.8);
  for (let k = 0; k < stripes; k++) {
    const x0 = -road / 2 + (k * road) / stripes;
    mb.boxIn(f, x0, x0 + road / stripes, 1.2, 1.45, -0.07, -0.03, k % 2 ? 'white' : 'red');
  }
  for (const side of [-1, 1]) {
    for (let x = road / 2 + 0.5; x < half - 0.2; x += 0.9) {
      tmp.makeTranslation(side * x, curb + 0.5, 0).premultiply(f);
      mb.shape(bollardGeo, tmp, 'metal');
      tmp.makeTranslation(side * x, curb + 0.82, 0).premultiply(f);
      mb.shape(bandGeo, tmp, 'white');
    }
  }
  return { depth: 0.5, height: 1.5 };
};


// Flat convex polygon at local depth z facing side s (±z), points in either winding. Fan-triangulated.
function poly(mb: MeshBuilder, f: THREE.Matrix4, s: number, z: number, pts: [number, number][], sw: Swatch) {
  let area = 0;
  pts.forEach((p, k) => {
    const q = pts[(k + 1) % pts.length];
    area += p[0] * q[1] - q[0] * p[1];
  });
  const ordered = area * s > 0 ? pts : [...pts].reverse();
  const pos: number[] = [];
  for (let k = 1; k < ordered.length - 1; k++) {
    for (const p of [ordered[0], ordered[k], ordered[k + 1]]) pos.push(p[0], p[1], z);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.computeVertexNormals();
  mb.shape(g, f, sw);
}

function at(f: THREE.Matrix4, x: number, y: number, z: number) {
  return tmp.makeTranslation(x, y, z).premultiply(f);
}

const MURAL_H = 7;
const HORIZON = 2.9;

// Wile E. Coyote: a blank end wall with the street painted on it in perspective, sky and houses included.
const mural: Builder = (mb, f, half, road) => {
  const D = 0.3;
  mb.boxIn(f, -half, half, 0, MURAL_H, -D, D, 'kirliBeyaz');
  mb.boxIn(f, -half - 0.1, half + 0.1, MURAL_H, MURAL_H + 0.25, -D - 0.1, D + 0.1, 'concrete');
  for (const s of [-1, 1]) {
    // Paint layers 2 cm apart so they don't z-fight from the junction.
    const z = s * (D + 0.02);
    const z2 = s * (D + 0.04);
    const z3 = s * (D + 0.06);
    const vp = 0.35; // half width of the road at the horizon
    poly(mb, f, s, z, [[-half, HORIZON], [half, HORIZON], [half, MURAL_H - 0.2], [-half, MURAL_H - 0.2]], 'sky');
    poly(mb, f, s, z, [[-half, 0], [-road / 2, 0], [-vp, HORIZON], [-vp - 0.6, HORIZON]], 'sidewalk');
    poly(mb, f, s, z, [[road / 2, 0], [half, 0], [vp + 0.6, HORIZON], [vp, HORIZON]], 'sidewalk');
    poly(mb, f, s, z2, [[-road / 2, 0], [road / 2, 0], [vp, HORIZON], [-vp, HORIZON]], 'asphalt');
    // Painted houses either side, shrinking to the horizon.
    const fronts: Swatch[] = ['okra', 'pembe', 'griMavi', 'seftali'];
    for (const side of [-1, 1]) {
      const sx = (x: number) => side * x;
      const quad: [number, number][] = [[sx(half), 0.3], [sx(vp + 0.9), HORIZON], [sx(vp + 0.9), HORIZON + 0.9], [sx(half), MURAL_H - 0.6]];
      poly(mb, f, s, z2, quad, fronts[(side + 1 + (s + 1) / 2) % fronts.length]);
      for (let k = 0; k < 3; k++) {
        const x = half - 0.8 - k * 1.7;
        const y = 1.6 + k * 0.45;
        const h = 1.1 - k * 0.3;
        const w = 0.7 - k * 0.15;
        const a = sx(x);
        const b = sx(x - w);
        for (const y0 of [y, y + h + 0.6]) poly(mb, f, s, z3, [[b, y0], [a, y0], [a, y0 + h], [b, y0 + h]], 'glass');
      }
    }
    // Centre dashes getting shorter and thinner toward the horizon.
    let y = 0.1;
    for (let k = 0; k < 5; k++) {
      const len = 0.55 * (1 - y / HORIZON);
      const w = 0.12 * (1 - y / HORIZON) + 0.02;
      poly(mb, f, s, z3, [[-w, y], [w, y], [w * 0.8, y + len], [-w * 0.8, y + len]], 'line');
      y += len * 1.9;
      if (y > HORIZON - 0.1) break;
    }
  }
  return { depth: D + 0.1, height: MURAL_H };
};

const postGeo = new THREE.CylinderGeometry(0.14, 0.17, 0.5, 8);
const buoyGeo = new THREE.TorusGeometry(0.22, 0.06, 6, 12);

// The street runs into a narrow cut of water. Both quay rims are raised and paved like the road (dash included),
// so from the junction the street seems to run on over a hump; the water sits at street level behind them and
// only shows from about 15 m.
const QUAY_HALF = 2.5;
const RIM = { depth: 0.55, height: 0.55 };
const quay: Builder = (mb, f, half, road, rand) => {
  mb.boxIn(f, -half, half, 0, 0.06, -QUAY_HALF, QUAY_HALF, 'water');
  for (const s of [-1, 1]) {
    const [z0, z1] = s > 0 ? [QUAY_HALF, QUAY_HALF + RIM.depth] : [-QUAY_HALF - RIM.depth, -QUAY_HALF];
    mb.boxIn(f, -road / 2, road / 2, 0, RIM.height, z0, z1, 'asphalt');
    for (const side of [-1, 1]) mb.boxIn(f, side > 0 ? road / 2 : -half, side > 0 ? half : -road / 2, 0, RIM.height + 0.02, z0, z1, 'sidewalk');
    mb.boxIn(f, -0.075, 0.075, RIM.height, RIM.height + 0.01, z0 + 0.05, z1 - 0.05, 'line');
    const face = s * QUAY_HALF;
    mb.boxIn(f, -half, half, 0.04, RIM.height - 0.02, Math.min(face, face - s * 0.04), Math.max(face, face - s * 0.04), 'concrete');
    for (const x of [-half + 0.8, half - 0.8]) mb.shape(postGeo, at(f, x, RIM.height + 0.1, s * (QUAY_HALF + RIM.depth / 2)), 'metal');
  }
  mb.shape(buoyGeo, at(f, half - 1.4, 0.26, QUAY_HALF - 0.06), 'orange'); // hung on the inside of the rim
  // Rowboat lying across the cut: hull, gunwale, a thwart.
  const hull = new THREE.Matrix4().makeTranslation((rand() - 0.5) * 3, 0.06, 0).premultiply(f).multiply(rot.makeRotationY(Math.PI / 2 + 0.15));
  mb.boxIn(hull, -0.6, 0.6, 0, 0.35, -1.9, 1.9, 'white');
  mb.boxIn(hull, -0.65, 0.65, 0.35, 0.43, -1.95, 1.95, 'blue');
  mb.boxIn(hull, -0.5, 0.5, 0.27, 0.35, -0.12, 0.12, 'ahsap');
  return { depth: QUAY_HALF + RIM.depth + 0.05, height: 1.6 };
};

const domeGeo = new THREE.SphereGeometry(1, 12, 6, 0, Math.PI * 2, 0, Math.PI / 2);
const minaretGeo = new THREE.CylinderGeometry(0.55, 0.65, 1, 8);
const coneGeo = new THREE.ConeGeometry(0.75, 2.6, 8);
const ringGeo = new THREE.CylinderGeometry(0.95, 0.95, 0.3, 8);

// A mosque courtyard wall with a gate on each approach; the courtyard (fountain, dome, minaret) sits between.
const MOSQUE_HALF = 4.4;
const mosque: Builder = (mb, f, half, _road, _rand, curb) => {
  const H = 3.2;
  for (const s of [-1, 1]) {
    const [z0, z1] = s > 0 ? [MOSQUE_HALF - 0.6, MOSQUE_HALF] : [-MOSQUE_HALF, -MOSQUE_HALF + 0.6];
    mb.boxIn(f, -half, -1.6, 0, H, z0, z1, 'krem');
    mb.boxIn(f, 1.6, half, 0, H, z0, z1, 'krem');
    mb.boxIn(f, -1.6, 1.6, 2.6, H + 0.6, z0, z1, 'krem'); // gate lintel, raised
    mb.boxIn(f, -1.2, 1.2, 2.6, 3.0, z0 - 0.03, z1 + 0.03, 'kiremit'); // arch band
    mb.boxIn(f, -1.6, 1.6, 0, 2.6, z0 + 0.15, z1 - 0.15, 'door');
    mb.boxIn(f, -half - 0.05, half + 0.05, H, H + 0.18, z0 - 0.08, z1 + 0.08, 'concrete');
    for (let x = -half + 1; x < half - 0.5; x += 2.2) {
      if (Math.abs(x) < 2) continue;
      mb.boxIn(f, x - 0.35, x + 0.35, 1.4, 2.4, s * (MOSQUE_HALF + 0.01) - 0.01, s * (MOSQUE_HALF + 0.01) + 0.01, 'griMavi');
    }
  }
  for (const s of [-1, 1]) mb.boxIn(f, s * half - 0.3, s * half + 0.3, 0, H, -MOSQUE_HALF, MOSQUE_HALF, 'krem');
  mb.boxIn(f, -half, half, 0, curb + 0.02, -MOSQUE_HALF + 0.6, MOSQUE_HALF - 0.6, 'sidewalk'); // courtyard paving
  // Şadırvan: octagonal basin under a small dome on posts.
  mb.shape(ringGeo, at(f, 0, 0.3, 0).multiply(new THREE.Matrix4().makeScale(1, 2, 1)), 'concrete');
  for (const [x, z] of [[-1.1, -1.1], [1.1, -1.1], [-1.1, 1.1], [1.1, 1.1]]) mb.boxIn(f, x - 0.1, x + 0.1, 0, 2.6, z - 0.1, z + 0.1, 'white');
  mb.boxIn(f, -1.5, 1.5, 2.6, 2.9, -1.5, 1.5, 'white');
  mb.shape(domeGeo, at(f, 0, 2.9, 0).multiply(new THREE.Matrix4().makeScale(1.4, 1.1, 1.4)), 'roof');
  // Minaret in the courtyard corner: shaft, balcony, lead cone.
  const mx = half - 1.4;
  mb.shape(minaretGeo, at(f, mx, 8, 0).multiply(new THREE.Matrix4().makeScale(1, 16, 1)), 'kirliBeyaz');
  mb.shape(ringGeo, at(f, mx, 12.5, 0), 'white');
  mb.shape(coneGeo, at(f, mx, 17.3, 0), 'roof');
  return { depth: MOSQUE_HALF, height: H };
};

const tableGeo = new THREE.CylinderGeometry(0.38, 0.38, 0.05, 10);
const legGeo = new THREE.CylinderGeometry(0.04, 0.04, 0.7, 5);
const stoolGeo = new THREE.CylinderGeometry(0.17, 0.2, 0.4, 6);
const glassGeo = new THREE.CylinderGeometry(0.035, 0.028, 0.1, 6);
const samovarGeo = new THREE.CylinderGeometry(0.22, 0.26, 0.6, 8);
const umbrellaGeo = new THREE.ConeGeometry(1.5, 0.5, 8);

// A tea garden spilled over the street: hedged planters on both approaches, little tables with tea glasses and
// stools, a samovar counter and two umbrellas. Hip height, so it hides among the sidewalk clutter until close.
const TEA_HALF = 2.6;
const teagarden: Builder = (mb, f, half, road, rand, curb) => {
  for (const s of [-1, 1]) {
    const [z0, z1] = s > 0 ? [TEA_HALF - 0.45, TEA_HALF] : [-TEA_HALF, -TEA_HALF + 0.45];
    mb.boxIn(f, -half, half, 0, 0.55, z0, z1, 'concrete');
    mb.boxIn(f, -half + 0.05, half - 0.05, 0.55, 0.95, z0 + 0.05, z1 - 0.05, 'hedge');
  }
  const stools: Swatch[] = ['red', 'blue', 'green'];
  const cols = Math.max(2, Math.floor(road / 2.6));
  for (let c = 0; c < cols; c++) {
    for (const z of [-0.9, 0.9]) {
      const x = -road / 2 + (c + 0.5) * (road / cols) + (rand() - 0.5) * 0.4;
      mb.shape(tableGeo, at(f, x, 0.72, z), 'white');
      mb.shape(legGeo, at(f, x, 0.35, z), 'metal');
      for (let g = 0; g < 2 + Math.floor(rand() * 3); g++) {
        mb.shape(glassGeo, at(f, x + (rand() - 0.5) * 0.4, 0.8, z + (rand() - 0.5) * 0.4), 'tea');
      }
      for (const dx of [-0.6, 0.6]) mb.shape(stoolGeo, at(f, x + dx, 0.2, z + (rand() - 0.5) * 0.3), stools[Math.floor(rand() * 3)]);
    }
  }
  // Counter with the samovar on one sidewalk.
  const cx = road / 2 + 1.2;
  mb.boxIn(f, cx - 0.5, cx + 0.5, curb, curb + 0.95, -1.2, 1.2, 'ahsap');
  mb.shape(samovarGeo, at(f, cx, curb + 1.25, 0.4), 'metal');
  mb.shape(glassGeo, at(f, cx, curb + 1.0, -0.4), 'tea');
  for (const x of [-road / 4, road / 4]) {
    mb.shape(legGeo, at(f, x, 1.2, 0).multiply(new THREE.Matrix4().makeScale(1, 3.3, 1)), 'metal');
    mb.shape(umbrellaGeo, at(f, x, 2.45, 0), x < 0 ? 'red' : 'white');
  }
  return { depth: TEA_HALF, height: 1.2 };
};

// Market day: a row of stalls under striped awnings closes the street, crates of produce on every table.
const market: Builder = (mb, f, half, _road, rand) => {
  const produce: Swatch[] = ['red', 'orange', 'green', 'yellow', 'hedge'];
  const awnings: Swatch[][] = [['red', 'white'], ['green', 'white'], ['blue', 'white'], ['orange', 'yellow']];
  const n = Math.round((half * 2) / 3.2);
  const w = (half * 2) / n;
  for (let k = 0; k < n; k++) {
    const x0 = -half + k * w + 0.1;
    const x1 = x0 + w - 0.2;
    mb.boxIn(f, x0, x1, 0.8, 0.9, -0.8, 0.8, 'ahsap');
    mb.boxIn(f, x0 + 0.1, x1 - 0.1, 0, 0.8, -0.7, 0.7, 'shutter'); // skirt
    for (const [x, z] of [[x0, -0.85], [x1, -0.85], [x0, 0.85], [x1, 0.85]]) mb.boxIn(f, x - 0.04, x + 0.04, 0, 2.35, z - 0.04, z + 0.04, 'metal');
    for (let c = 0; c < 4; c++) {
      for (const z of [-0.4, 0.4]) {
        const cx = x0 + 0.2 + c * ((x1 - x0 - 0.4) / 4);
        mb.boxIn(f, cx, cx + (x1 - x0 - 0.5) / 4, 0.9, 1.15, z - 0.3, z + 0.3, 'ahsap');
        mb.boxIn(f, cx + 0.03, cx + (x1 - x0 - 0.5) / 4 - 0.03, 1.15, 1.25 + rand() * 0.08, z - 0.27, z + 0.27, produce[Math.floor(rand() * produce.length)]);
      }
    }
    // Awning pitched toward both approaches, in stripes.
    const pair = awnings[Math.floor(rand() * awnings.length)];
    const stripes = 5;
    for (let i = 0; i < stripes; i++) {
      const sx0 = x0 - 0.05 + (i * (x1 - x0 + 0.1)) / stripes;
      const sx1 = sx0 + (x1 - x0 + 0.1) / stripes;
      for (const s of [-1, 1]) tilted(mb, f, (sx0 + sx1) / 2, 2.35, s * 0.55, s * 0.35, sx1 - sx0, 0.05, 1.25, pair[i % 2]);
    }
  }
  return { depth: 1.0, height: 2.4 };
};

const lampGeo = new THREE.CylinderGeometry(0.07, 0.07, 0.12, 6);

// Construction pit: red-white barrier panels on both approaches, a dug-up trench with a dirt heap and a small
// yellow digger parked in it.
const PIT_HALF = 3.2;
const pit: Builder = (mb, f, half, road, rand, curb) => {
  mb.boxIn(f, -half, half, 0, curb + 0.02, -PIT_HALF + 0.3, PIT_HALF - 0.3, 'dirt');
  for (const s of [-1, 1]) {
    const z = s * (PIT_HALF - 0.15);
    const panels = Math.round((half * 2) / 1.6);
    const w = (half * 2) / panels;
    for (let k = 0; k < panels; k++) {
      const x0 = -half + k * w + 0.05;
      const x1 = x0 + w - 0.1;
      for (const x of [x0 + 0.05, x1 - 0.05]) mb.boxIn(f, x - 0.15, x + 0.15, 0, 0.12, z - 0.25, z + 0.25, 'metal'); // feet
      mb.boxIn(f, x0, x1, 0.15, 1.05, z - 0.03, z + 0.03, 'white');
      mb.boxIn(f, x0, x1, 0.75, 0.95, z - 0.04, z + 0.04, 'red');
      mb.boxIn(f, x0, x1, 0.25, 0.45, z - 0.04, z + 0.04, 'red');
      if (k % 2 === 0) mb.shape(lampGeo, at(f, (x0 + x1) / 2, 1.12, z), 'orange');
    }
  }
  // Dirt heap: stacked, shrinking slabs.
  const hx = -road / 4 + (rand() - 0.5);
  for (let k = 0; k < 4; k++) {
    const r = 1.6 - k * 0.35;
    mb.boxIn(f, hx - r, hx + r, 0, 0.35 + k * 0.32, -r * 0.8, r * 0.8, 'dirt');
  }
  // Mini digger: tracks, body, cab, boom and bucket.
  const dx = road / 4;
  mb.boxIn(f, dx - 0.9, dx + 0.9, 0, 0.45, -1.1, 1.1, 'metal');
  mb.boxIn(f, dx - 0.8, dx + 0.8, 0.45, 1.25, -0.8, 0.9, 'yellow');
  mb.boxIn(f, dx - 0.6, dx + 0.5, 1.25, 2.3, -0.4, 0.6, 'glass');
  mb.boxIn(f, dx - 0.65, dx + 0.55, 2.3, 2.4, -0.45, 0.65, 'yellow');
  tilted(mb, f, dx, 1.7, -1.5, -0.6, 0.25, 0.25, 1.9, 'yellow');
  mb.boxIn(f, dx - 0.4, dx + 0.4, 0.3, 0.85, -2.6, -2.1, 'metal');
  return { depth: PIT_HALF, height: 1.2 };
};

const pSign: [number, number, number, number][] = [
  [-0.2, -0.08, -0.3, 0.3], // stem of the P
  [-0.08, 0.15, 0.2, 0.3],
  [-0.08, 0.15, 0.0, 0.1],
  [0.1, 0.2, 0.0, 0.3],
];

// Car-park entrance: a striped barrier arm across the road, the attendant's booth on one sidewalk and a rail on
// the other. A thin line from the junction; the "street" behind it is somebody's otopark.
const parking: Builder = (mb, f, half, road, _rand, curb) => {
  const ax = -road / 2 + 0.3;
  mb.boxIn(f, ax - 0.25, ax + 0.25, 0, 1.1, -0.25, 0.25, 'yellow'); // motor housing
  const segs = Math.round((road - 0.5) / 0.6);
  const len = (road - 0.5) / segs;
  for (let k = 0; k < segs; k++) {
    const x0 = ax + 0.25 + k * len;
    mb.boxIn(f, x0, x0 + len, 0.9, 1.02, -0.05, 0.05, k % 2 ? 'white' : 'red');
  }
  mb.boxIn(f, road / 2 - 0.15, road / 2, 0, 0.9, -0.05, 0.05, 'metal'); // arm rest
  // Booth.
  const bx = -(road / 2 + half) / 2; // mid-sidewalk
  mb.boxIn(f, bx - 0.8, bx + 0.8, curb, curb + 1, -0.8, 0.8, 'white');
  mb.boxIn(f, bx - 0.8, bx + 0.8, curb + 1, curb + 2.1, -0.8, 0.8, 'glass');
  for (const [x, z] of [[-0.8, -0.8], [0.8, -0.8], [-0.8, 0.8], [0.8, 0.8]]) mb.boxIn(f, bx + x - 0.06, bx + x + 0.06, curb + 1, curb + 2.1, z - 0.06, z + 0.06, 'white');
  mb.boxIn(f, bx - 1, bx + 1, curb + 2.1, curb + 2.3, -1, 1, 'blue');
  // Rail across the other sidewalk.
  for (let x = road / 2 + 0.3; x < half - 0.1; x += 0.7) mb.boxIn(f, x - 0.03, x + 0.03, curb, curb + 1, -0.03, 0.03, 'metal');
  mb.boxIn(f, road / 2 + 0.25, half - 0.05, curb + 0.95, curb + 1.02, -0.04, 0.04, 'metal');
  // Blue P sign on a post by the rail.
  const sx = road / 2 + 0.5;
  mb.boxIn(f, sx - 0.04, sx + 0.04, curb, curb + 2.6, -0.04, 0.04, 'metal');
  mb.boxIn(f, sx - 0.35, sx + 0.35, curb + 2.3, curb + 3.0, -0.03, 0.03, 'blue');
  // Letter on both faces, mirrored on the back so it reads from either approach.
  for (const s of [-1, 1]) {
    for (const [x0, x1, y0, y1] of pSign) {
      const [a, b] = [sx + s * x0, sx + s * x1].sort((p, q) => p - q);
      mb.boxIn(f, a, b, curb + 2.65 + y0, curb + 2.65 + y1, s > 0 ? 0.03 : -0.045, s > 0 ? 0.045 : -0.03, 'white');
    }
  }
  return { depth: 0.35, height: 1.3 };
};

const davulGeo = new THREE.CylinderGeometry(0.36, 0.36, 0.32, 12);
const speakerGeo = new THREE.BoxGeometry(0.5, 1.1, 0.45);
const rotZ = new THREE.Matrix4().makeRotationZ(Math.PI / 2);

// A street wedding: a red-white tent pitched building line to building line, long tables in white cloths with
// plastic chairs, a low stage with the davul and speakers on one sidewalk. Under the eaves the street runs on
// in plain view, so it only reads as closed once the tables come into focus.
const TENT = { half: 3.4, eave: 2.7, ridge: 3.4 };
const wedding: Builder = (mb, f, half, road, rand, curb) => {
  const pitch = Math.atan2(TENT.ridge - TENT.eave, TENT.half);
  const slope = Math.hypot(TENT.ridge - TENT.eave, TENT.half);
  const stripes = Math.max(4, Math.round((half * 2) / 1.2));
  const sw = (half * 2) / stripes;
  for (let k = 0; k < stripes; k++) {
    const x = -half + (k + 0.5) * sw;
    const s: Swatch = k % 2 ? 'white' : 'red';
    for (const side of [-1, 1]) tilted(mb, f, x, (TENT.eave + TENT.ridge) / 2, side * TENT.half / 2, side * pitch, sw + 0.01, 0.05, slope + 0.1, s);
    // Scalloped valance along both eaves.
    for (const side of [-1, 1]) mb.boxIn(f, x - sw / 2, x + sw / 2, TENT.eave - (k % 2 ? 0.3 : 0.38), TENT.eave, side * TENT.half - 0.02, side * TENT.half + 0.02, k % 2 ? 'red' : 'white');
  }
  const poles = Math.round((half * 2) / 3.5);
  for (let k = 0; k <= poles; k++) {
    const x = -half + 0.1 + (k / poles) * (half * 2 - 0.2);
    for (const side of [-1, 1]) mb.boxIn(f, x - 0.05, x + 0.05, 0, TENT.eave, side * TENT.half - 0.05, side * TENT.half + 0.05, 'white');
    mb.boxIn(f, x - 0.05, x + 0.05, 0, TENT.ridge, -0.05, 0.05, 'white');
  }
  // Long tables across the street in four rows, chairs on both long sides.
  const chairs: Swatch[] = ['white', 'red', 'white'];
  const x0 = -road / 2 + 0.3;
  const x1 = road / 2 - 0.3;
  const n = Math.max(1, Math.round((x1 - x0) / 2.2));
  const tw = (x1 - x0) / n;
  for (const z of [-2.5, -0.85, 0.85, 2.5]) {
    for (let k = 0; k < n; k++) {
      const a = x0 + k * tw + 0.1;
      const b = a + tw - 0.2;
      mb.boxIn(f, a, b, 0.72, 0.76, z - 0.45, z + 0.45, 'white');
      mb.boxIn(f, a + 0.02, b - 0.02, 0.4, 0.72, z - 0.43, z + 0.43, 'white'); // cloth to the floor-ish
      for (let c = 0; c < Math.floor((b - a) / 0.55); c++) {
        const cx = a + 0.3 + c * 0.55 + (rand() - 0.5) * 0.08;
        for (const s of [-1, 1]) {
          const cz = z + s * 0.72;
          const sc = chairs[Math.floor(rand() * chairs.length)];
          mb.boxIn(f, cx - 0.2, cx + 0.2, 0.42, 0.47, cz - 0.2, cz + 0.2, sc);
          mb.boxIn(f, cx - 0.2, cx + 0.2, 0.47, 0.9, cz + s * 0.17, cz + s * 0.21, sc);
          for (const [lx, lz] of [[-0.17, -0.17], [0.17, -0.17], [-0.17, 0.17], [0.17, 0.17]]) mb.boxIn(f, cx + lx - 0.02, cx + lx + 0.02, 0, 0.42, cz + lz - 0.02, cz + lz + 0.02, sc);
        }
      }
    }
  }
  // Buffet on one sidewalk: a clothed table with trays of tea and baklava.
  mb.boxIn(f, -half + 0.2, -road / 2 - 0.2, curb, curb + 0.76, -1.8, 1.8, 'white');
  for (let z = -1.5; z < 1.5; z += 0.6) mb.boxIn(f, -half + 0.4, -road / 2 - 0.4, curb + 0.76, curb + 0.82, z, z + 0.4, rand() < 0.5 ? 'tea' : 'okra');
  // Stage on the other sidewalk: platform, davul on a stand, a speaker either end.
  const sx0 = road / 2 + 0.1;
  if (half - sx0 > 0.8) {
    const top = curb + 0.45;
    mb.boxIn(f, sx0, half - 0.1, 0, top, -2.6, 2.6, 'ahsap');
    mb.boxIn(f, sx0 - 0.02, half - 0.08, top - 0.15, top, -2.62, 2.62, 'red');
    const cx = (sx0 + half) / 2;
    mb.boxIn(f, cx - 0.03, cx + 0.03, top, top + 0.75, -0.03, 0.03, 'metal');
    mb.shape(davulGeo, at(f, cx, top + 1.05, 0).multiply(rotZ), 'kiremit');
    for (const s of [-1, 1]) mb.shape(davulGeo, at(f, cx + s * 0.17, top + 1.05, 0).multiply(rotZ).multiply(new THREE.Matrix4().makeScale(1.03, 0.02, 1.03)), 'white');
    for (const z of [-2.1, 2.1]) mb.shape(speakerGeo, at(f, cx, top + 0.55, z), 'metal');
  }
  return { depth: TENT.half + 0.06, height: 1.2 };
};

const wheelGeo = new THREE.CylinderGeometry(0.34, 0.34, 0.24, 10);

// One vehicle in the local frame, nose toward +z (or -z with dir -1), centred at x with length L, width W, height H.
function vehicle(mb: MeshBuilder, f: THREE.Matrix4, x: number, dir: number, L: number, W: number, H: number, body: Swatch, cab: number) {
  const z = (v: number) => dir * v; // along the vehicle, + = nose
  const span = (a: number, b: number): [number, number] => (dir > 0 ? [a, b] : [-b, -a]);
  const [b0, b1] = span(-L / 2, L / 2);
  mb.boxIn(f, x - W / 2, x + W / 2, 0.3, 0.55, b0, b1, 'metal'); // bumpers and sills
  mb.boxIn(f, x - W / 2, x + W / 2, 0.55, cab, b0, b1, body);
  // Upper body: a van is one box, a car has a shorter glass house.
  const roofFront = H > 2 ? L / 2 - 0.5 : L / 2 - 1.3;
  const roofBack = H > 2 ? -L / 2 : -L / 2 + 0.8;
  const [u0, u1] = span(roofBack, roofFront);
  mb.boxIn(f, x - W / 2 + 0.04, x + W / 2 - 0.04, cab, H, u0, u1, body);
  const [g0, g1] = span(roofFront - 0.02, roofFront + 0.02);
  mb.boxIn(f, x - W / 2 + 0.12, x + W / 2 - 0.12, cab + 0.05, H - 0.1, g0, g1, 'glass'); // windscreen
  const [r0, r1] = span(roofBack - 0.02, roofBack + 0.02);
  mb.boxIn(f, x - W / 2 + 0.15, x + W / 2 - 0.15, cab + 0.1, H - 0.15, r0, r1, H > 2 ? body : 'glass');
  for (const s of [-1, 1]) {
    const [w0, w1] = span(H > 2 ? L / 2 - 1.5 : roofBack + 0.15, roofFront - 0.15);
    mb.boxIn(f, x + s * (W / 2 - 0.01), x + s * (W / 2 + 0.01), cab + 0.1, H - 0.12, w0, w1, 'glass');
  }
  // Lights: hazards blinking orange at all four corners, headlamps and red tail lamps.
  for (const end of [1, -1]) {
    const [l0, l1] = span(end * L / 2 - 0.02, end * L / 2 + 0.02);
    for (const s of [-1, 1]) {
      mb.boxIn(f, x + s * (W / 2 - 0.2) - 0.12, x + s * (W / 2 - 0.2) + 0.12, cab - 0.25, cab - 0.08, l0, l1, 'orange');
      mb.boxIn(f, x + s * (W / 2 - 0.45) - 0.15, x + s * (W / 2 - 0.45) + 0.15, cab - 0.3, cab - 0.08, l0, l1, end > 0 ? 'lamp' : 'red');
    }
  }
  for (const s of [-1, 1]) {
    for (const end of [1, -1]) mb.shape(wheelGeo, at(f, x + s * (W / 2 - 0.12), 0.34, z(end * (L / 2 - 0.8))).multiply(rotZ), 'metal');
    const [m0, m1] = span(roofFront - 0.6, roofFront - 0.4);
    mb.boxIn(f, x + s * (W / 2) - 0.08, x + s * (W / 2) + 0.08, cab - 0.05, cab + 0.1, m0, m1, 'metal'); // mirrors
  }
}

// Double-parked: a panel van and a small car side by side with their hazards on, unloaded crates in the gap to
// the curb, the usual bollards along both sidewalks. Nothing staged about it; it is just how the street is.
const VAN = { L: 5.2, W: 2.0, H: 2.4 };
const CAR = { L: 4.1, W: 1.75, H: 1.45 };
const van: Builder = (mb, f, half, road, rand, curb) => {
  let x = -road / 2 + 0.25 + VAN.W / 2;
  vehicle(mb, f, x, 1, VAN.L, VAN.W, VAN.H, 'white', 1.15);
  x += VAN.W / 2 + 0.25;
  if (road / 2 - x > CAR.W + 0.2) {
    vehicle(mb, f, x + CAR.W / 2, -1, CAR.L, CAR.W, CAR.H, rand() < 0.5 ? 'red' : 'griMavi', 0.85);
    x += CAR.W + 0.25;
  }
  // Crates and boxes unloaded from the van fill whatever is left of the carriageway.
  const crates: Swatch[] = ['ahsap', 'kahve', 'green', 'kahve'];
  for (let cx = x; cx < road / 2 - 0.2; cx += 0.65) {
    for (const z of [-0.9, -0.2, 0.5]) {
      const h = 1 + Math.floor(rand() * 3);
      for (let k = 0; k < h; k++) mb.boxIn(f, cx, cx + 0.55, k * 0.36, k * 0.36 + 0.34, z, z + 0.55, crates[Math.floor(rand() * crates.length)]);
    }
  }
  for (const side of [-1, 1]) {
    for (let bx = road / 2 + 0.45; bx < half - 0.2; bx += 0.85) {
      for (const z of [-1, 1]) {
        tmp.makeTranslation(side * bx, curb + 0.5, z).premultiply(f);
        mb.shape(bollardGeo, tmp, 'metal');
        tmp.makeTranslation(side * bx, curb + 0.82, z).premultiply(f);
        mb.shape(bandGeo, tmp, 'white');
      }
    }
  }
  return { depth: VAN.L / 2, height: 1.4 };
};

const BUILDERS: Record<BlockerKind, Builder> = { wall, stairs, bollards, mural, quay, mosque, teagarden, market, pit, parking, wedding, van };

export interface SetPiece {
  mesh: THREE.Mesh;
  collider: RAPIER.Collider;
}

// Builds one blocker of `kind` across edge `e` at arc fraction `t`, facing along the street, as its own mesh,
// hidden and with its collider disabled; traps.ts shows the ones the current layout uses.
export function buildPiece(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph, e: RoadEdge, t: number, kind: BlockerKind): SetPiece {
  const mb = new MeshBuilder();
  const half = e.width / 2 + graph.map.sidewalk;
  const at = graph.sample(e.id, t);
  const yaw = Math.atan2(at.dirX, at.dirZ); // local z along the street
  const frame = new THREE.Matrix4().makeTranslation(at.x, at.y, at.z).multiply(rot.makeRotationY(yaw));
  let seed = e.id * 7919 + kind.length * 104729 + 1;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const { depth, height } = BUILDERS[kind](mb, frame, half, e.width, rand, graph.map.curbH);
  const collider = world.createCollider(
    RAPIER.ColliderDesc.cuboid(half, height / 2, depth)
      .setTranslation(at.x, at.y + height / 2, at.z)
      .setRotation({ x: 0, y: Math.sin(yaw / 2), z: 0, w: Math.cos(yaw / 2) })
      .setFriction(0.2),
  );
  collider.setEnabled(false);
  const mesh = new THREE.Mesh(mb.build(), worldMaterial);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  mesh.visible = false;
  mesh.name = `trap-${kind}`;
  scene.add(mesh);
  return { mesh, collider };
}
