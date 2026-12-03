import * as THREE from 'three';
import type { MeshBuilder } from '../meshBuilder';
import type { Swatch } from '../palette';
import type { RoadEdge, RoadGraph } from '../game/types';
import { CURB_H, RAMP_SEG, SIDEWALK, SQUARE_CELL, XS, type Seg } from './district';
import { findEdge, isHorizontal, nodeHalfAlong, trapEdgeIds } from './roadGraph';
import { MOBILE } from '../quality';

// Street dressing that makes the grid feel lived in: washing lines strung across streets, stray cats, patched
// and cracked asphalt with manholes, red-white kerb paint at corners. The FTUE streets get the most of it.
// Everything is static and merged into the world mesh.

type Rand = () => number;

const FTUE_STREETS: Seg[] = [
  { dir: 'v', i: 2, j: 0 },
  { dir: 'v', i: 2, j: 1 },
  { dir: 'v', i: 2, j: 2 },
  { dir: 'h', i: 1, j: 2 },
  { dir: 'v', i: 1, j: 2 },
];
const CLOTHES: Swatch[] = ['white', 'white', 'red', 'blue', 'yellow', 'pembe', 'yesil', 'griMavi', 'orange', 'kirliBeyaz'];
const CAT_FUR: Swatch[] = ['okra', 'orange', 'metal', 'white', 'concrete', 'kahve'];

const m4 = new THREE.Matrix4();
const q = new THREE.Quaternion();
const s3 = new THREE.Vector3();
const ONE = new THREE.Vector3(1, 1, 1);
const UP = new THREE.Vector3(0, 1, 0);
const discGeo = new THREE.CylinderGeometry(0.35, 0.35, 0.012, 10);

// Axis-aligned edge frame: `s` metres from node a along the street, `lat` metres to its left (+1 side of places).
function frame(graph: RoadGraph, e: RoadEdge) {
  const a = graph.nodes[e.a];
  const h = isHorizontal(graph, e);
  return {
    h,
    at: (s: number, lat: number): [number, number] => (h ? [a.x + s, a.z - lat] : [a.x + lat, a.z + s]),
    // Yaw that turns local +x (along the street) onto the street direction.
    yaw: h ? 0 : -Math.PI / 2,
  };
}

function rotBox(mb: MeshBuilder, x: number, y: number, z: number, yaw: number, sx: number, sy: number, sz: number, s: Swatch) {
  mb.box(m4.compose(s3.set(x, y, z), q.setFromAxisAngle(UP, yaw), ONE), sx, sy, sz, s);
}

// Washing line between the building lines across the street, sagging, with laundry pegged along it.
function washingLine(mb: MeshBuilder, rand: Rand, p0: THREE.Vector3, p1: THREE.Vector3) {
  const span = p0.distanceTo(p1);
  const sag = 0.3 + span * 0.04;
  const n = 8;
  const pt = (t: number) => p0.clone().lerp(p1, t).setY(p0.y + (p1.y - p0.y) * t - sag * 4 * t * (1 - t));
  const yaw = Math.atan2(-(p1.z - p0.z), p1.x - p0.x);
  for (let i = 0; i < n; i++) {
    const a = pt(i / n);
    const b = pt((i + 1) / n);
    const d = b.clone().sub(a);
    mb.box(m4.compose(a.clone().add(b).multiplyScalar(0.5), q.setFromUnitVectors(new THREE.Vector3(1, 0, 0), d.clone().normalize()), ONE), d.length() + 0.02, 0.025, 0.025, 'kirliBeyaz');
  }
  for (let t = 0.12 + rand() * 0.08; t < 0.9; t += 0.08 + rand() * 0.1) {
    const c = pt(t);
    const [w, h] = rand() < 0.3 ? [0.25, 0.35] : rand() < 0.5 ? [0.55, 0.65] : [0.45, 0.9];
    rotBox(mb, c.x, c.y - h / 2 - 0.02, c.z, yaw, w, h, 0.03, CLOTHES[Math.floor(rand() * CLOTHES.length)]);
  }
}

// Stray cat, sitting up or curled up loaf-style, facing `yaw`.
function cat(mb: MeshBuilder, rand: Rand, x: number, y: number, z: number, yaw: number) {
  const fur = CAT_FUR[Math.floor(rand() * CAT_FUR.length)];
  const f = new THREE.Matrix4().compose(s3.set(x, y, z), q.setFromAxisAngle(UP, yaw), ONE);
  const b = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, s: Swatch = fur) => mb.boxIn(f, x0, x1, y0, y1, z0, z1, s);
  if (rand() < 0.5) {
    b(-0.1, 0.1, 0, 0.26, -0.12, 0.06); // sitting body
    b(-0.08, 0.08, 0.24, 0.38, -0.02, 0.12); // head
    for (const s of [-1, 1]) b(s * 0.06 - 0.025, s * 0.06 + 0.025, 0.38, 0.43, 0.02, 0.06);
    b(-0.02, 0.02, 0, 0.03, -0.12, -0.36); // tail on the ground
    b(-0.1, -0.03, 0, 0.06, 0.03, 0.12);
    b(0.03, 0.1, 0, 0.06, 0.03, 0.12); // front paws
  } else {
    b(-0.12, 0.12, 0, 0.17, -0.2, 0.14); // loaf
    b(-0.08, 0.08, 0.06, 0.2, 0.12, 0.26); // head
    for (const s of [-1, 1]) b(s * 0.06 - 0.025, s * 0.06 + 0.025, 0.2, 0.25, 0.16, 0.2);
    b(0.1, 0.14, 0, 0.04, -0.2, 0.1); // tail curled alongside
  }
}

// Short zigzag crack across part of a lane.
function crack(mb: MeshBuilder, rand: Rand, x: number, z: number, yaw: number) {
  let a = yaw;
  for (let k = 0; k < 4 + Math.floor(rand() * 4); k++) {
    const len = 0.4 + rand() * 0.6;
    a += (rand() - 0.5) * 1.2;
    rotBox(mb, x + (Math.cos(a) * len) / 2, 0.004, z - (Math.sin(a) * len) / 2, a, len, 0.008, 0.05, 'patch');
    x += Math.cos(a) * len;
    z -= Math.sin(a) * len;
  }
}

export function buildDressing(mb: MeshBuilder, graph: RoadGraph, rand: Rand) {
  const ftue = new Set(FTUE_STREETS.map((s) => findEdge(graph, s).id));
  const trap = trapEdgeIds(graph);
  const ramp = findEdge(graph, RAMP_SEG).id;
  const noLines = new Set<number>([ramp]);
  // Streets with no houses on one side: the square's two street sides and the east street on the promenade.
  const { ci, cj } = SQUARE_CELL;
  noLines.add(findEdge(graph, { dir: 'h', i: ci, j: cj }).id);
  noLines.add(findEdge(graph, { dir: 'v', i: ci + 1, j: cj }).id);
  for (const e of graph.edges) {
    const [a, b] = [graph.nodes[e.a], graph.nodes[e.b]];
    if (a.x === XS[XS.length - 1] && b.x === a.x) noLines.add(e.id);
  }
  for (const e of graph.edges) {
    const F = frame(graph, e);
    const hero = ftue.has(e.id);
    const s0 = nodeHalfAlong(graph, e, e.a);
    const s1 = e.length - nodeHalfAlong(graph, e, e.b);
    const mid = e.length / 2;
    const half = e.width / 2;
    const build = half + SIDEWALK; // building line

    // Washing lines every ~16 m where both sides have houses, clear of junctions and of trap set pieces.
    if (!noLines.has(e.id)) {
      for (let s = s0 + 8; s < s1 - 8; s += 14 + rand() * 6) {
        if (trap.has(e.id) && Math.abs(s - mid) < 9) continue;
        if (rand() > (hero ? 0.75 : 0.22)) continue;
        const y0 = 6.2 + rand() * 1.8;
        const skew = (rand() - 0.5) * 3;
        const [x0, z0] = F.at(s - skew, build - 0.05);
        const [x1, z1] = F.at(s + skew, -build + 0.05);
        washingLine(mb, rand, new THREE.Vector3(x0, y0, z0), new THREE.Vector3(x1, y0 + (rand() - 0.5) * 1.2, z1));
      }
    }

    // Phones keep the small stuff (cats, asphalt detail, kerb paint) to the FTUE streets.
    if (MOBILE && !hero) continue;

    // Cats against the building line.
    const cats = hero ? 3 : rand() < 0.45 ? 1 : 0;
    for (let k = 0; k < cats; k++) {
      const s = s0 + 4 + rand() * (s1 - s0 - 8);
      if (trap.has(e.id) && Math.abs(s - mid) < 9) continue;
      const side = rand() < 0.5 ? 1 : -1;
      const [x, z] = F.at(s, side * (build - 0.45));
      cat(mb, rand, x, CURB_H, z, rand() * Math.PI * 2);
    }

    // Asphalt repairs, cracks and manholes in the carriageway (never on the ramp).
    if (e.id === ramp) continue;
    const patches = hero ? 4 : 1 + Math.floor(rand() * 2);
    for (let k = 0; k < patches; k++) {
      const s = s0 + 3 + rand() * (s1 - s0 - 6);
      const lat = (rand() - 0.5) * (e.width - 2);
      const [x, z] = F.at(s, lat);
      const [l, w] = [1.2 + rand() * 3, 0.8 + rand() * 1.6];
      const [sx, sz] = F.h ? [l, w] : [w, l];
      mb.boxWorld(x - sx / 2, x + sx / 2, 0, 0.006, z - sz / 2, z + sz / 2, rand() < 0.6 ? 'patch' : 'patchLight');
    }
    for (let k = 0; k < (hero ? 5 : 2); k++) {
      const [x, z] = F.at(s0 + 2 + rand() * (s1 - s0 - 4), (rand() - 0.5) * (e.width - 1.5));
      crack(mb, rand, x, z, F.yaw + (rand() - 0.5) * 2);
    }
    const [mx, mz] = F.at(s0 + (s1 - s0) * (0.2 + rand() * 0.6), (rand() < 0.5 ? 1 : -1) * e.width * 0.22);
    mb.shape(discGeo, m4.makeTranslation(mx, 0.006, mz), 'metal');

    // Red-white kerb paint for the first metres from each corner.
    for (const [from, dir] of [[s0, 1], [s1, -1]] as [number, number][]) {
      for (const side of [-1, 1]) {
        if (!hero && rand() > 0.25) continue;
        for (let k = 0; k < 14; k++) {
          const a = from + dir * (0.3 + k * 0.6);
          const [x0, z0] = F.at(a, side * (half - 0.02));
          const [x1, z1] = F.at(a + dir * 0.6, side * (half + 0.27));
          mb.boxWorld(Math.min(x0, x1), Math.max(x0, x1), 0, CURB_H + 0.02, Math.min(z0, z1), Math.max(z0, z1), k % 2 ? 'white' : 'red');
        }
      }
    }
  }
}
