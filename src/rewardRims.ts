// The rims of the daily track, by cosmetic id. Built like the tyre levels' own (partsModel.ts): they take the wheel's
// place, so no extra draw call.
import * as THREE from 'three';
import { around, ring, spoke, tint, type Rim } from './wheelKit';

const PORCELAIN = 0xe6e0d4;
const RED = 0xb01f24;
const GOLD = 0xcf9a34;
const CHROME = 0xb9bdc4;

// A leaf painted on the face: pointed at both ends, widest at `mid`; heights follow `x` at each radius.
function leaf(angle: number, r0: number, mid: number, r1: number, half: number, x: (r: number) => number, side: number, color: number): THREE.BufferGeometry {
  const at = (r: number, across: number): number[] => {
    const a = angle + across / r;
    return [x(r) + 0.012 * side, Math.cos(a) * r, Math.sin(a) * r];
  };
  const [tip, l, r, end] = [at(r0, 0), at(mid, -half), at(mid, half), at(r1, 0)];
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute([tip, l, r, l, end, r].flat(), 3));
  g.setIndex([0, 1, 2, 3, 4, 5]);
  g.setAttribute('normal', new THREE.Float32BufferAttribute(Array.from({ length: 6 }, () => [side, 0, 0]).flat(), 3));
  return tint(g, color);
}

// A little stone, with an index like the rest of the wheel has.
function pebble(r: number): THREE.BufferGeometry {
  const g = new THREE.OctahedronGeometry(r, 0);
  return g.setIndex(Array.from({ length: g.attributes.position.count }, (_, i) => i));
}

const lerp = (r0: number, x0: number, r1: number, x1: number) => (r: number) => x0 + ((r - r0) / (r1 - r0)) * (x1 - x0);

// The red and white saucer every tea in the country comes on, with the glass still on it, seen from above.
function saucer(s: number): THREE.BufferGeometry[] {
  const slope = lerp(0.3, 0.5 * s, 0.68, 0.72 * s);
  return [
    ring([[0.7, 0.72 * s], [0.68, 0.76 * s], [0.65, 0.71 * s]], GOLD),
    ring([[0.66, slope(0.66)], [0.3, slope(0.3)], [0.27, 0.44 * s], [0.001, 0.44 * s]], PORCELAIN),
    ...around(16, (a) => leaf(a, 0.36, 0.55, 0.645, 0.062, slope, s, RED)),
    ...around(16, (a) => leaf(a + Math.PI / 16, 0.56, 0.61, 0.645, 0.03, slope, s, RED)),
    ring([[0.34, slope(0.34) + 0.006 * s], [0.31, slope(0.31) + 0.006 * s]], RED),
    ring([[0.21, 0.4 * s], [0.225, 0.9 * s], [0.195, 0.9 * s], [0.19, 0.78 * s]], 0xc9d3d2), // the glass
    ring([[0.195, 0.8 * s], [0.001, 0.8 * s]], 0x8a2408), // the tea
  ];
}

// A glass eye: domed, with bolts in the blue so that it can be seen turning.
function eye(s: number): THREE.BufferGeometry[] {
  const dome = (r: number) => (0.62 + 0.22 * (1 - (r / 0.7) ** 2)) * s;
  const disc = (r0: number, r1: number, color: number) => ring([[r0, dome(r0)], [(r0 + r1) / 2, dome((r0 + r1) / 2)], [r1, dome(r1)]], color);
  return [
    disc(0.7, 0.47, 0x12329c), disc(0.47, 0.31, 0xe9edf0), disc(0.31, 0.17, 0x3f9fdc), disc(0.17, 0.001, 0x0c0d14),
    ...around(5, (a) => tint(new THREE.CylinderGeometry(0.04, 0.05, 0.08, 6).rotateZ(Math.PI / 2).translate(dome(0.59), Math.cos(a) * 0.59, Math.sin(a) * 0.59), CHROME)),
  ];
}

// Two strands of dough wound round each other, sesame on top, on five plain spokes.
const SEEDS = 44;
function simit(s: number): THREE.BufferGeometry[] {
  const R = 0.5;
  const strand = (turn: number, color: number) => {
    const points = around(48, (a) => {
      const w = a * 7 + turn;
      const r = R + Math.cos(w) * 0.062;
      return new THREE.Vector3((0.62 + Math.sin(w) * 0.062 * s) * s, Math.cos(a) * r, Math.sin(a) * r);
    });
    return tint(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points, true), 60, 0.1, 6, true), color);
  };
  const seed = (i: number) => {
    const a = i * 2.39996; // golden angle: scattered, never in rows
    const w = ((i * 0.618) % 1 - 0.5) * 2.2;
    const r = R + Math.sin(w) * 0.15;
    return tint(pebble(0.022).scale(0.7, 1.5, 0.9).rotateX(i * 1.7).translate((0.62 + Math.cos(w) * 0.135) * s, Math.cos(a) * r, Math.sin(a) * r), 0xf3dfae);
  };
  return [
    ...around(5, (a) => spoke(a, { r0: 0.1, r1: 0.64, w0: 0.1, w1: 0.08, x0: 0.5 * s, x1: 0.42 * s, depth: 0.2 }, 0x55585f)),
    strand(0, 0xa85a1c), strand(Math.PI, 0xc07428),
    ...Array.from({ length: SEEDS }, (_, i) => seed(i)),
  ];
}

// Crossing bars make lozenges, the cut of a baklava tray, with a pistachio on every outer crossing.
const BARS = 12;
const REACH = (Math.PI / BARS) * 3; // rad a bar goes round on its way out: it meets three others
const [IN, OUT] = [0.21, 0.69];
function lattice(s: number): THREE.BufferGeometry[] {
  const x = lerp(IN, 0.7 * s, OUT, 0.6 * s);
  const bar = (a: number, d: number) => spoke(a, { r0: IN, r1: OUT, w0: 0.046, w1: 0.054, x0: x(IN), x1: x(OUT), depth: 0.16, lean: d }, d > 0 ? GOLD : 0xb07c26);
  // A bar crosses its second counterpart on the ray halfway between the two: how far out is that?
  const ray = (Math.PI / BARS) * 2;
  const [px, py] = [OUT * Math.cos(REACH) - IN, OUT * Math.sin(REACH)];
  const t = (IN * Math.sin(ray)) / (py * Math.cos(ray) - px * Math.sin(ray));
  const r = Math.hypot(IN + t * px, t * py);
  return [
    ...around(BARS, (a) => [bar(a, REACH), bar(a, -REACH)]).flat(),
    ...around(BARS, (a) => tint(pebble(0.036).scale(0.8, 1, 1).rotateX(a).translate(x(r) + 0.03 * s, Math.cos(a) * r, Math.sin(a) * r), 0x7fa83a)),
    ring([[0.24, 0.64 * s], [0.22, 0.76 * s], [0.18, 0.78 * s]], GOLD),
    ring([[0.18, 0.775 * s], [0.001, 0.82 * s]], 0x7fa83a),
  ];
}

export const REWARD_RIMS: Record<string, Rim> = {
  rim_tea: { r: 0.74, lip: 0.05, lipColor: CHROME, barrel: 0x4a4c52, disc: 0x83878d, spokes: saucer },
  rim_nazar: { r: 0.74, lip: 0.05, lipColor: CHROME, barrel: 0x4a4c52, disc: 0x83878d, spokes: eye },
  rim_simit: { r: 0.74, lip: 0.06, lipColor: 0xc9ccd2, barrel: 0x4a4c52, hub: 0x3a3c42, disc: 0xc22f2a, spokes: simit },
  rim_baklava: { r: 0.76, lip: 0.08, lipColor: 0xd9b25c, barrel: 0x6b5a32, disc: 0x83878d, spokes: lattice },
};
