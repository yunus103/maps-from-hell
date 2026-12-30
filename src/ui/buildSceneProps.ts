// The loose things made for the cutscenes of the scrap car alone, built in code: a drum to ram, usta's tea, the chain and what
// hangs on it, a hubcap. Vertex colours and the parts' own material, so none of them brings a shader along.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { KIT_MAT } from '../partsModel';

// Without the single pass three draws them twice and looks up their program anew each time.
export const BOTH_SIDES = { side: THREE.DoubleSide, forceSinglePass: true };
const painted = (g: THREE.BufferGeometry, color: number) => {
  const c = new THREE.Color(color);
  const n = g.attributes.position.count;
  g.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).map((_, i) => [c.r, c.g, c.b][i % 3]), 3));
  return g;
};
/** An oil drum, on its feet at y = 0. */
export function oilDrum(): THREE.Mesh {
  const rib = [[0.02, 0.03], [0.265, 0.03], [0.285, 0], [0.288, 0.04], [0.278, 0.06], [0.278, 0.27], [0.293, 0.29], [0.293, 0.31], [0.278, 0.33], [0.278, 0.56], [0.293, 0.58], [0.293, 0.60], [0.278, 0.62], [0.278, 0.83], [0.288, 0.85], [0.285, 0.88], [0.265, 0.86], [0, 0.86]];
  const g = painted(new THREE.LatheGeometry(rib.map(([r, y]) => new THREE.Vector2(r, y)), 28), 0x1d4f73);
  const band = painted(new THREE.CylinderGeometry(0.2805, 0.2805, 0.16, 28, 1, true).translate(0, 0.445, 0), 0xd8a21c);
  const cap = painted(new THREE.CylinderGeometry(0.035, 0.035, 0.02, 10).translate(0.16, 0.87, 0.05), 0x2a2a2c);
  const c = g.attributes.color as THREE.BufferAttribute;
  const p = g.attributes.position;
  const rust = new THREE.Color(0x5e2f18);
  const mix = new THREE.Color();
  for (let i = 0; i < c.count; i++) { // rust where water stands: the rims and the ribs
    const k = Math.min(1, Math.max(0, 0.9 - Math.min(p.getY(i), Math.abs(p.getY(i) - 0.86)) * 9) + (Math.hypot(p.getX(i), p.getZ(i)) > 0.29 ? 0.35 : 0)) * (0.6 + 0.4 * Math.sin(i * 12.9));
    mix.fromBufferAttribute(c, i).lerp(rust, k);
    c.setXYZ(i, mix.r, mix.g, mix.b);
  }
  const m = new THREE.Mesh(mergeGeometries([g, band, cap])!, KIT_MAT);
  m.castShadow = true;
  return m;
}
/** Usta's tea: a glass on its saucer with a spoon and two lumps of sugar, standing at y = 0. */
export function teaGlass(): { root: THREE.Group; glass: THREE.Group; sugar: THREE.Mesh; material: THREE.Material } {
  const lathe = (p: [number, number][], color: number, seg = 32) => painted(new THREE.LatheGeometry(new THREE.SplineCurve(p.map(([r, y]) => new THREE.Vector2(r, y))).getPoints(p.length * 5), seg), color);
  const ring = (r: number, y: number, tube: number, color: number) => painted(new THREE.TorusGeometry(r, tube, 6, 36).rotateX(Math.PI / 2).translate(0, y, 0), color);
  const box = (x: number, y: number, z: number, turn: number) => painted(new THREE.BoxGeometry(0.014, 0.011, 0.011).rotateY(turn).translate(x, y, z), 0xf4f1ea);
  const mesh = (list: THREE.BufferGeometry[]) => {
    const m = new THREE.Mesh(mergeGeometries(list.map((g) => (g.index ? g.toNonIndexed() : g)))!, KIT_MAT);
    m.castShadow = true;
    return m;
  };
  const saucer = mesh([
    lathe([[0.0005, 0.002], [0.03, 0.002], [0.045, 0.006], [0.056, 0.013], [0.0565, 0.0145], [0.045, 0.0085], [0.03, 0.005], [0.0005, 0.005]], 0xf1ece0),
    ring(0.0565, 0.0142, 0.0009, 0xc79a34), ring(0.047, 0.0098, 0.0011, 0xb3251d),
  ]);
  const tea = mesh([
    lathe([[0.0005, 0.010], [0.018, 0.011], [0.0205, 0.020], [0.0185, 0.034], [0.0155, 0.046], [0.0175, 0.060], [0.0212, 0.074]], 0x9c2508),
    painted(new THREE.CircleGeometry(0.0212, 32).rotateX(-Math.PI / 2).translate(0, 0.074, 0), 0xc2400f),
    ring(0.0247, 0.0895, 0.0008, 0xd2a640),
    painted(new THREE.CapsuleGeometry(0.0014, 0.085, 3, 8).rotateZ(-0.38).translate(0.012, 0.066, 0.006), 0xc9ccd0),
  ]);
  const material = new THREE.MeshPhysicalMaterial({ color: 0xffffff, transparent: true, opacity: 0.22, roughness: 0.05, depthWrite: false, ...BOTH_SIDES });
  const wall = new THREE.Mesh(lathe([[0.0005, 0.005], [0.021, 0.005], [0.0228, 0.019], [0.0205, 0.034], [0.0175, 0.046], [0.0196, 0.061], [0.0247, 0.0895]], 0xffffff), material);
  const glass = new THREE.Group();
  glass.add(tea, wall);
  const sugar = mesh([box(0.036, 0.0145, 0.018, 0.4), box(0.041, 0.0145, -0.004, 1.3)]);
  const root = new THREE.Group();
  root.add(saucer, glass, sugar);
  return { root, glass, sugar, material };
}
const LINK = 0.052; // m, from one to the next
const link = (i: number) => new THREE.TorusGeometry(0.02, 0.006, 5, 10).scale(0.8, 1.45, 1).rotateY((i % 2) * Math.PI / 2).translate(0, -i * LINK - LINK / 2, 0);
const links = (length: number) => painted(mergeGeometries(Array.from({ length: Math.ceil(length / LINK) }, (_, i) => link(i)))!, 0x6f7378);
/** A chain, hanging `length` m down from y = 0. */
export function chain(length: number): THREE.Mesh {
  const m = new THREE.Mesh(links(length), KIT_MAT);
  m.castShadow = true;
  return m;
}

type P = [x: number, y: number, z: number];
const at = (p: P) => new THREE.Vector3(...p);
const DOWN = new THREE.Vector3(0, -1, 0);
export const ENGINE_HOOK = 0.86; // m, the ring the chain holds it by
/** The V8 on the hoist: its feet at y = 0, the belts to +z. */
export function vEight(): THREE.Mesh {
  const q: THREE.BufferGeometry[] = [];
  const box = (w: number, h: number, l: number, r: number, color: number) => painted(new RoundedBoxGeometry(w, h, l, 2, r), color);
  const rod = (r: number, l: number, color: number, seg = 20) => painted(new THREE.CylinderGeometry(r, r, l, seg), color);
  const tube = (p: P[], r: number, color: number, closed = false) => painted(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(p.map(at), closed), p.length * 6, r, 8, closed), color);
  q.push(box(0.23, 0.13, 0.48, 0.03, 0x1f1d1b).translate(0, 0.065, 0), box(0.33, 0.21, 0.56, 0.035, 0x33302c).translate(0, 0.225, 0));
  for (let i = 0; i < 6; i++) for (const side of [1, -1]) q.push(rod(0.009, 0.014, 0x55524b, 6).translate(side * 0.135, 0.128, -0.22 + i * 0.088));
  for (const side of [1, -1]) {
    // One bank of four: the cylinders, their head, the red cover with its fins and bolts.
    const bank = (g: THREE.BufferGeometry) => void q.push(g.rotateZ(-side * 0.72).translate(side * 0.11, 0.33, 0));
    bank(box(0.16, 0.22, 0.54, 0.02, 0x3b3833));
    bank(box(0.165, 0.065, 0.53, 0.014, 0x65635e).translate(0, 0.14, 0));
    bank(box(0.13, 0.07, 0.50, 0.03, 0x8e150d).translate(0, 0.195, 0));
    for (const x of [-0.026, 0, 0.026]) bank(box(0.007, 0.014, 0.38, 0.003, 0x8c8a84).translate(x, 0.231, 0));
    for (let i = 0; i < 5; i++) for (const x of [-0.052, 0.052]) bank(rod(0.0075, 0.012, 0x99958b, 6).translate(x, 0.222, -0.21 + i * 0.105));
    for (let i = 0; i < 4; i++) {
      const z = -0.19 + i * 0.127;
      q.push(tube([[side * 0.035, 0.565, z], [side * 0.085, 0.575, z], [side * 0.125, 0.545, z], [side * 0.150, 0.485, z]], 0.021, 0x6d6c68)); // in
      q.push(tube([[side * 0.215, 0.375, z], [side * 0.270, 0.345, z], [side * 0.285, 0.265, z * 0.86 - 0.03], [side * 0.262, 0.165, z * 0.45 - 0.13], [side * 0.245, 0.120, -0.30]], 0.0185, i % 2 ? 0x5a301a : 0x4a2c22)); // out
      q.push(tube([[side * 0.225, 0.515, z + 0.03], [side * 0.245, 0.475, z + 0.03], [side * 0.225, 0.430, z + 0.03]], 0.006, 0x1d1c1c)); // the plug's lead
    }
    q.push(rod(0.034, 0.10, 0x3f2a21).rotateX(Math.PI / 2).translate(side * 0.245, 0.118, -0.34));
  }
  q.push(box(0.15, 0.10, 0.46, 0.042, 0x77766f).translate(0, 0.585, 0));
  for (const x of [-0.034, 0, 0.034]) q.push(box(0.008, 0.012, 0.34, 0.003, 0x4e4d49).translate(x, 0.638, 0));
  q.push(rod(0.042, 0.07, 0x5b5b57).rotateX(Math.PI / 2).translate(0, 0.585, 0.255), tube([[0, 0.585, 0.28], [0, 0.595, 0.34], [0.07, 0.560, 0.36], [0.17, 0.480, 0.33]], 0.034, 0x232222));
  // The belt drive: crank, alternator, pump.
  const wheels: [number, number, number][] = [[0, 0.17, 0.082], [0.165, 0.330, 0.042], [-0.150, 0.345, 0.055]];
  for (const [x, y, r] of wheels) {
    q.push(rod(r, 0.036, 0x4b4c4d, 28).rotateX(Math.PI / 2).translate(x, y, 0.315), rod(r * 0.45, 0.05, 0x1c1c1d, 16).rotateX(Math.PI / 2).translate(x, y, 0.318), rod(r * 0.18, 0.062, 0x8d8b84, 8).rotateX(Math.PI / 2).translate(x, y, 0.32));
  }
  const belt: P[] = [];
  for (const [n, from, to] of [[0, 3.55, 5.85], [1, -0.55, 1.25], [2, 1.7, 3.6]] as const) {
    const [x, y, r] = wheels[n];
    for (let i = 0; i < 5; i++) {
      const a = from + ((to - from) * i) / 4;
      belt.push([x + Math.cos(a) * (r + 0.003), y + Math.sin(a) * (r + 0.003), 0]);
    }
  }
  q.push(tube(belt, 0.006, 0x171616, true).scale(1, 1, 2.6).translate(0, 0, 0.315));
  q.push(rod(0.052, 0.12, 0x62615d).rotateX(Math.PI / 2).translate(0.165, 0.330, 0.23), rod(0.04, 0.11, 0x9a4a0c).translate(-0.205, 0.215, 0.19));
  // The gearbox's bell behind it.
  q.push(painted(new THREE.LatheGeometry([[0.001, 0], [0.165, 0], [0.175, 0.03], [0.135, 0.11], [0.095, 0.17], [0.085, 0.26], [0.001, 0.26]].map(([r, y]) => new THREE.Vector2(r, y)), 28), 0x4d4c48).rotateX(-Math.PI / 2).translate(0, 0.24, -0.28));
  // Two strands from its eyes to one ring.
  const ring: P = [0, ENGINE_HOOK - 0.02, 0];
  for (const z of [0.215, -0.215]) {
    const eye: P = [0, 0.645, z];
    const way = at(eye).sub(at(ring));
    q.push(links(way.length()).applyQuaternion(new THREE.Quaternion().setFromUnitVectors(DOWN, way.normalize())).translate(...ring), painted(new THREE.TorusGeometry(0.022, 0.007, 6, 14), 0x8d8a82).translate(...eye));
  }
  q.push(painted(new THREE.TorusGeometry(0.034, 0.009, 8, 20), 0x8d8a82).translate(...ring));
  const m = new THREE.Mesh(mergeGeometries(q.map((g) => (g.index ? g.toNonIndexed() : g)))!, KIT_MAT);
  m.castShadow = true;
  return m;
}

/** What is under the engine cover: a dark well as wide as the opening (buildLook.ts BAY), open at the top. */
export function engineBay(outline: readonly (readonly [x: number, z: number])[], lip: (z: number) => number, floor: number): THREE.Mesh {
  const rim = [...outline, ...outline.map(([x, z]) => [-x, z] as const).reverse()].map(([x, z]) => [x * 1.05, z] as const);
  const p: number[] = [];
  rim.forEach(([x0, z0], i) => {
    const [x1, z1] = rim[(i + 1) % rim.length];
    p.push(x0, lip(z0), z0, x0, floor, z0, x1, floor, z1, x0, lip(z0), z0, x1, floor, z1, x1, lip(z1), z1, x0, floor, z0, 0, floor, -1.2, x1, floor, z1);
  });
  const g = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  g.computeVertexNormals();
  return new THREE.Mesh(painted(g, 0x1b1715), KIT_MAT);
}

export const HUBCAP_R = 0.15; // m
/** The last hubcap it had, lying on y = 0 with its good side up. */
export function hubcap(): THREE.Mesh {
  const dish: [number, number][] = [[0.0005, 0.034], [0.022, 0.034], [0.030, 0.026], [0.050, 0.020], [0.062, 0.030], [0.100, 0.026], [0.126, 0.018], [0.143, 0.012], [HUBCAP_R, 0.003], [0.146, 0]];
  const g = painted(new THREE.LatheGeometry(new THREE.SplineCurve(dish.map(([r, y]) => new THREE.Vector2(r, y))).getPoints(30), 48), 0x7d786d);
  const [p, c] = [g.attributes.position, g.attributes.color as THREE.BufferAttribute];
  const [mix, rust, slot] = [new THREE.Color(), new THREE.Color(0x5c2c14), new THREE.Color(0x14110f)];
  for (let i = 0; i < c.count; i++) {
    const [r, a] = [Math.hypot(p.getX(i), p.getZ(i)), Math.atan2(p.getZ(i), p.getX(i))];
    mix.fromBufferAttribute(c, i).lerp(rust, Math.min(0.9, Math.max(0, Math.sin(a * 3 + r * 31) * 0.5 + Math.sin(a * 7.3 + r * 60) * 0.35 + 0.1 + r * 2)));
    if (r > 0.072 && r < 0.112 && Math.cos(a * 9) > 0.25) mix.copy(slot);
    c.setXYZ(i, mix.r, mix.g, mix.b);
  }
  const m = new THREE.Mesh(g, KIT_MAT);
  m.castShadow = true;
  return m;
}
