// The bought vehicle parts as geometry: a wheel per tyre level (it takes the place of the model's own wheels, so no
// extra draw call) and one merged kit per vehicle with the tailpipes (engine) and the guards (body).
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { PartLevels } from './game/economy';

type P3 = [number, number, number];

function tint(g: THREE.BufferGeometry, color: number, k = 1): THREE.BufferGeometry {
  const c = new THREE.Color(color).multiplyScalar(k);
  const arr = new Float32Array(g.attributes.position.count * 3);
  for (let i = 0; i < arr.length; i += 3) arr.set([c.r, c.g, c.b], i);
  g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
  g.deleteAttribute('uv');
  return g;
}

// ---------- wheels ----------
// Built with radius 1 around x and the tyre's walls at x = ±1, the outer face at +x; fitted to each wheel by scale.
const SEG = 30;
const RUBBER = 0x19181a;
const STEEL = 0x83878d;

// Tread: the segments take turns in brightness, which reads as ribs and shows the spin.
function tread(half: number, crown: number): THREE.BufferGeometry {
  const across = [-half, -half * 0.5, 0, half * 0.5, half];
  const segs = SEG * 2;
  const g = new THREE.LatheGeometry(across.map((x) => new THREE.Vector2(1 - crown * (Math.abs(x) / half) ** 2, x)), segs).rotateZ(-Math.PI / 2);
  tint(g, RUBBER);
  const c = g.attributes.color as THREE.BufferAttribute;
  for (let i = 0; i < c.count; i++) if (Math.floor(i / across.length) % 2) c.setXYZ(i, c.getX(i) * 3.2, c.getY(i) * 3.2, c.getZ(i) * 3.2);
  return g;
}

// Surface of revolution from [radius, x] points.
const ring = (points: [number, number][], color: number, k = 1) =>
  tint(new THREE.LatheGeometry(points.map(([r, x]) => new THREE.Vector2(r, x)), SEG).rotateZ(-Math.PI / 2), color, k);

type Spoke = { r0: number; r1: number; w0: number; w1: number; x0: number; x1: number; depth: number; lean?: number };
// A tapering bar from the hub (r0, front face at x0) to the rim (r1, x1), `lean` rad further round at the rim.
function spoke(angle: number, s: Spoke, color: number): THREE.BufferGeometry {
  const g = new THREE.BoxGeometry(1, 1, 1);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const out = p.getY(i) > 0;
    const r = out ? s.r1 : s.r0;
    const across = p.getZ(i) * (out ? s.w1 : s.w0);
    const x = (out ? s.x1 : s.x0) + (p.getX(i) - 0.5) * s.depth;
    const a = angle + (out ? s.lean ?? 0 : 0);
    p.setXYZ(i, x, Math.cos(a) * r - Math.sin(a) * across, Math.sin(a) * r + Math.cos(a) * across);
  }
  g.computeVertexNormals();
  return tint(g, color);
}
const around = <T>(n: number, f: (angle: number, i: number) => T): T[] => Array.from({ length: n }, (_, i) => f((i / n) * Math.PI * 2, i));

type Rim = { r: number; lip: number; lipColor: number; barrel: number; hub: number; disc: number; spokes: (x: number) => THREE.BufferGeometry[]; letters?: boolean };
const RIMS: Rim[] = [
  // 1: graphite twin five-spoke with a bright lip
  {
    r: 0.68, lip: 0.05, lipColor: 0xc9ccd2, barrel: 0x4a4c52, hub: 0x3a3c42, disc: STEEL,
    spokes: (x) => around(5, (a) => [-0.13, 0.13].map((d) => spoke(a + d, { r0: 0.16, r1: 0.62, w0: 0.1, w1: 0.085, x0: 0.75 * x, x1: 0.68 * x, depth: 0.3, lean: d * 0.35 }, 0x4b4e55))).flat(),
  },
  // 2: white rally wheel, red brakes
  {
    r: 0.72, lip: 0.06, lipColor: 0xcfccc4, barrel: 0x8f8c85, hub: 0xb9b6ae, disc: 0xc22f2a,
    spokes: (x) => around(8, (a) => spoke(a, { r0: 0.15, r1: 0.67, w0: 0.095, w1: 0.11, x0: 0.7 * x, x1: 0.78 * x, depth: 0.35 }, 0xcfccc4)),
  },
  // 3: gold split-spoke with a deep polished dish on lettered semi-slicks
  {
    r: 0.77, lip: 0.1, lipColor: 0xbfc3ca, barrel: 0x8d9097, hub: 0xb98a2c, disc: 0xd9702e, letters: true,
    spokes: (x) => around(6, (a) => [
      spoke(a, { r0: 0.14, r1: 0.4, w0: 0.13, w1: 0.12, x0: 0.62 * x, x1: 0.5 * x, depth: 0.35 }, 0xd39c30),
      ...[-0.24, 0.24].map((d) => spoke(a, { r0: 0.36, r1: 0.69, w0: 0.08, w1: 0.075, x0: 0.51 * x, x1: 0.44 * x, depth: 0.3, lean: d }, 0xd39c30)),
    ]).flat(),
  },
];

function letterBlocks(x: number): THREE.BufferGeometry[] {
  const word = [0.075, 0.075, 0.035, 0.075, 0.075, 0.075]; // rad per letter
  return [0, Math.PI].flatMap((from) => {
    let a = from;
    return word.map((w) => {
      const g = tint(new THREE.RingGeometry(0.83, 0.92, 2, 1, a, w).rotateY(Math.PI / 2).translate(x, 0, 0), 0xf2ede0);
      a += w + 0.03;
      return g;
    });
  });
}

// `bothSides`: a two-wheeler's wheel is seen from left and right.
function buildWheel(level: number, bothSides: boolean): THREE.BufferGeometry {
  const rim = RIMS[level - 1];
  const { r, lip } = rim;
  const face = (x: number) => [
    ring([[r, 0.9 * x], [r - lip * 0.4, 0.94 * x], [r - lip, 0.8 * x]], rim.lipColor),
    ring([[r - lip, 0.8 * x], [r - lip - 0.02, 0.1 * x]], rim.barrel, 0.7),
    ...rim.spokes(x),
    ...(rim.letters && !bothSides ? letterBlocks(1.02 * x) : []),
  ];
  const hub = (x: number) => tint(new THREE.CylinderGeometry(0.17, 0.19, 0.35, 12).rotateZ(-Math.PI / 2 * Math.sign(x)).translate(0.62 * x, 0, 0), rim.hub);
  // A two-wheeler's tyre is round across, a car's nearly flat.
  const [shoulder, flat, crown] = bothSides ? [0.84, 0.85, 0.1] : [0.92, 0.8, 0.015];
  const parts = [
    ring([[r - 0.03, -0.95], [r + 0.03, -1], [shoulder, -1], [1 - crown, -flat]], RUBBER),
    tread(flat, crown),
    ring([[1 - crown, flat], [shoulder, 1], [r + 0.03, 1], [r - 0.03, 0.9]], RUBBER),
    ring([[0.28, 0], [0.5, 0]], rim.disc),
    ring([[0.02, -0.02], [0.29, -0.02]], 0x2a2a2e),
    ...face(1), hub(1),
  ];
  if (bothSides) parts.push(...face(-1), hub(-1));
  else parts.push(ring([[0.5, -0.3], [r - lip, -0.3]], 0x0d0d0f)); // the wheel well's dark, not the road behind it
  const g = mergeGeometries(parts)!;
  g.computeBoundingSphere();
  return g;
}

const wheels = new Map<string, THREE.BufferGeometry>();
export function wheelGeometry(level: number, bothSides: boolean): THREE.BufferGeometry {
  const key = `${level}${bothSides}`;
  let g = wheels.get(key);
  if (!g) wheels.set(key, (g = buildWheel(level, bothSides)));
  return g;
}
// × the stock tyre's width, by level; the moto's fork leaves less room.
export const tyreWidth = (level: number, moto: boolean) => 1 + level * (moto ? 0.02 : 0.11);
// Same settings as the GLBs' own `wheel` material, so it runs on their shader program.
export const WHEEL_MAT = new THREE.MeshStandardMaterial({ name: 'wheel', vertexColors: true, roughness: 0.5, side: THREE.DoubleSide });

// ---------- kit: tailpipes and guards ----------
const BLACK = 0x232326;
const ALU = 0x8b9098;
const CHROME = 0xa4a8af;
const BURNT = 0x4d5190;
const LAMP = new THREE.Color(1.5, 1.25, 0.7); // > 1: glows a little on the road

const box = (w: number, h: number, d: number, at: P3, color: number, tilt = 0) =>
  tint(new THREE.BoxGeometry(w, h, d).rotateX(tilt).translate(...at), color);
const tube = (points: P3[], r: number, color: number, segments = points.length * 5) =>
  tint(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)), false, 'catmullrom', 0.25), segments, r, 7), color);
const mirror = (f: (s: number) => THREE.BufferGeometry | THREE.BufferGeometry[]) => [f(1), f(-1)].flat();

function lamp(x: number, y: number, z: number, r: number): THREE.BufferGeometry[] {
  const glass = tint(new THREE.CircleGeometry(r * 0.82, 14).translate(x, y, z + 0.037), 0xffffff);
  const c = glass.attributes.color;
  for (let i = 0; i < c.count; i++) c.setXYZ(i, LAMP.r, LAMP.g, LAMP.b);
  return [tint(new THREE.CylinderGeometry(r, r * 0.8, 0.07, 14).rotateX(Math.PI / 2).translate(x, y, z), BLACK), glass];
}

// An open pipe pointing backwards, its mouth at `z`.
function pipe(x: number, y: number, z: number, r: number, len: number, burnt: boolean): THREE.BufferGeometry[] {
  const barrel = (r0: number, r1: number, l: number, at: number, color: number) =>
    tint(new THREE.CylinderGeometry(r0, r1, l, 14, 1, true).rotateX(Math.PI / 2).translate(x, y, at), color);
  return [
    barrel(r, r, len, z + len / 2, CHROME),
    ...(burnt ? [barrel(r * 1.03, r * 1.03, 0.045, z + 0.03, BURNT)] : []),
    barrel(r * 0.84, r * 0.84, 0.06, z + 0.031, 0x0c0b0b),
    tint(new THREE.RingGeometry(r * 0.84, r, 14).rotateY(Math.PI).translate(x, y, z), CHROME),
    tint(new THREE.CircleGeometry(r * 0.86, 14).rotateY(Math.PI).translate(x, y, z + 0.055), 0x0c0b0b),
  ];
}

// Where the guards meet the car (m, model space): bumper faces at the centre line and near the corners, the front
// bumper's lower edge, sill half-width, wheel hubs, how high the push bar stands, and the pipes. `side`: where the
// first pipe goes, over the model's own (0 = both).
type Fit = { nose: number; corner: number; tail: number; lip: number; sill: number; axles: [number, number]; bar: number; pipeX: number; pipeY: number; side: -1 | 0 | 1 };
const FIT: Record<string, Fit> = {
  'sedan.glb': { nose: 2.26, corner: 2.17, tail: -2.25, lip: 0.27, sill: 0.87, axles: [1.43, -1.15], bar: 0.74, pipeX: 0.55, pipeY: 0.27, side: -1 },
  'minivan.glb': { nose: 2.14, corner: 1.98, tail: -2.14, lip: 0.22, sill: 0.91, axles: [1.21, -1.39], bar: 0.8, pipeX: 0.55, pipeY: 0.26, side: -1 },
  'van.glb': { nose: 2.46, corner: 2.3, tail: -2.46, lip: 0.23, sill: 0.9, axles: [1.52, -1.38], bar: 0.88, pipeX: 0.6, pipeY: 0.265, side: -1 },
  'taxi.glb': { nose: 2.27, corner: 2.1, tail: -2.27, lip: 0.19, sill: 0.91, axles: [1.34, -1.2], bar: 0.74, pipeX: 0.55, pipeY: 0.225, side: -1 },
  'hatch.glb': { nose: 1.9, corner: 1.79, tail: -1.9, lip: 0.22, sill: 0.82, axles: [1.18, -1.27], bar: 0.7, pipeX: 0.45, pipeY: 0.28, side: 1 },
  'esuv.glb': { nose: 2.29, corner: 2.15, tail: -2.29, lip: 0.21, sill: 0.95, axles: [1.4, -1.28], bar: 0.76, pipeX: 0.5, pipeY: 0.25, side: -1 },
  'muscle.glb': { nose: 2.39, corner: 2.24, tail: -2.39, lip: 0.29, sill: 0.9, axles: [1.42, -1.31], bar: 0.74, pipeX: 0.52, pipeY: 0.345, side: 0 },
};

// A bash plate: a face over the bumper's lower edge, bent back under it, narrower towards the bottom.
function skidPlate({ nose, lip }: Fit): THREE.BufferGeometry {
  const rows: P3[] = [[0.42, lip + 0.11, nose + 0.02], [0.4, lip, nose + 0.045], [0.32, lip - 0.09, nose - 0.13], [0.3, lip - 0.09, nose - 0.4]];
  const p: number[] = [];
  for (let i = 0; i < rows.length - 1; i++) {
    const [[x0, y0, z0], [x1, y1, z1]] = [rows[i], rows[i + 1]];
    p.push(-x0, y0, z0, -x1, y1, z1, x1, y1, z1, -x0, y0, z0, x1, y1, z1, x0, y0, z0);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  g.setIndex(Array.from({ length: p.length / 3 }, (_, i) => i));
  g.computeVertexNormals();
  tint(g, ALU);
  const c = g.attributes.color as THREE.BufferAttribute;
  for (let i = 6; i < c.count; i++) c.setXYZ(i, c.getX(i) * 0.35, c.getY(i) * 0.35, c.getZ(i) * 0.35); // the underside, in its own shade
  return g;
}

// 1: skid plate. 2: push bar. 3: wings round the headlights with two lamps, side bars and a rear bar.
function carGuards(f: Fit, level: number): THREE.BufferGeometry[] {
  const out: THREE.BufferGeometry[] = [];
  if (level < 1) return out;
  out.push(skidPlate(f), ...[-0.24, -0.08, 0.08, 0.24].map((x) => box(0.05, 0.06, 0.01, [x, f.lip + 0.055, f.nose + 0.035], BLACK, 0.2)));
  if (level < 2) return out;
  const z = f.nose + 0.09;
  const x = 0.4;
  out.push(
    tube([[-x, 0.25, f.nose - 0.04], [-x, 0.3, z], [-x, f.bar - 0.05, z], [-x + 0.07, f.bar, z], [x - 0.07, f.bar, z], [x, f.bar - 0.05, z], [x, 0.3, z], [x, 0.25, f.nose - 0.04]], 0.03, BLACK),
    tube([[-x, 0.44, z], [x, 0.44, z]], 0.024, BLACK, 2),
    ...mirror((s) => box(0.05, 0.06, 0.12, [s * x, 0.4, f.nose + 0.035], BLACK)),
  );
  if (level < 3) return out;
  const c = f.corner + 0.07;
  out.push(
    ...mirror((s) => tube([[s * x, f.bar - 0.07, z], [s * 0.72, f.bar - 0.06, c], [s * 0.86, f.bar - 0.16, c - 0.12], [s * 0.86, 0.45, c - 0.13], [s * 0.72, 0.38, c], [s * x, 0.4, z]], 0.026, BLACK)),
    ...mirror((s) => lamp(s * 0.2, f.bar + 0.09, z, 0.085)),
    ...mirror((s) => tube([[s * (f.sill - 0.05), 0.3, f.axles[0] - 0.5], [s * (f.sill + 0.06), 0.27, f.axles[0] - 0.62], [s * (f.sill + 0.06), 0.27, f.axles[1] + 0.62], [s * (f.sill - 0.05), 0.3, f.axles[1] + 0.5]], 0.032, BLACK)),
    tube([[-0.72, 0.4, f.tail + 0.06], [-0.66, 0.4, f.tail - 0.07], [0.66, 0.4, f.tail - 0.07], [0.72, 0.4, f.tail + 0.06]], 0.036, BLACK),
  );
  return out;
}

// 1: one wide pipe (where the model has one a side, both). 2: a pair, left and right. 3: four with burnt tips.
const PIPE_OUT = 0.03; // m past the bumper
function carPipes(f: Fit, level: number): THREE.BufferGeometry[] {
  if (level < 1) return [];
  const z = f.tail - PIPE_OUT;
  if (level === 1 && f.side) return pipe(f.side * f.pipeX, f.pipeY, z, 0.052, 0.45, false);
  if (level < 3) return mirror((s) => pipe(s * f.pipeX, f.pipeY, z, 0.052 + level * 0.004, 0.45, false));
  return mirror((s) => [-0.065, 0.065].flatMap((d) => pipe(s * f.pipeX + d, f.pipeY, z - 0.02, 0.058, 0.45, true)));
}

// The electric SUV has no exhaust: a diffuser whose light strips multiply with the motor.
function diffuser(f: Fit, level: number): THREE.BufferGeometry[] {
  if (level < 1) return [];
  const glow = new THREE.Color(0.25, 1.5, 2.6);
  const strips = Array.from({ length: level }, (_, i) => {
    const g = tint(new THREE.BoxGeometry(1.1 - i * 0.16, 0.018, 0.02).translate(0, 0.315 - i * 0.042, f.tail - 0.035 + i * 0.022), 0xffffff);
    const c = g.attributes.color;
    for (let k = 0; k < c.count; k++) c.setXYZ(k, glow.r, glow.g, glow.b);
    return g;
  });
  return [box(1.24, 0.17, 0.03, [0, 0.26, f.tail + 0.005], BLACK, -0.5), ...[-0.45, -0.15, 0.15, 0.45].map((x) => box(0.02, 0.15, 0.13, [x, 0.25, f.tail + 0.01], BLACK)), ...strips];
}

// The moto's own: a sports silencer on the bare right side, crash bars, hand guards, then lamps and rear bars.
const MOTO_PIPE: P3 = [-0.235, 0.36, -0.86];
function motoKit(l: PartLevels): THREE.BufferGeometry[] {
  const out: THREE.BufferGeometry[] = [];
  if (l.engine > 0) {
    const r = 0.04 + l.engine * 0.008;
    const len = 0.34 + l.engine * 0.03;
    const [x, y, z] = MOTO_PIPE;
    const lift = new THREE.Matrix4().makeRotationX(0.22);
    const can = [
      ...pipe(0, 0, 0, r, len, l.engine > 2),
      tint(new THREE.CylinderGeometry(r * 1.12, r * 1.12, len * 0.55, 14).rotateX(Math.PI / 2).translate(0, 0, len * 0.55), l.engine === 1 ? 0x3a3a3f : l.engine === 2 ? ALU : BURNT),
    ];
    for (const g of can) out.push(g.applyMatrix4(lift).translate(x, y, z));
    out.push(tube([[x, y - 0.09, z + len], [-0.21, 0.21, -0.38], [-0.13, 0.17, -0.18]], 0.021, CHROME));
  }
  if (l.body > 0) out.push(...mirror((s) => tube([[s * 0.15, 0.2, 0.36], [s * 0.33, 0.27, 0.36], [s * 0.35, 0.44, 0.38], [s * 0.3, 0.6, 0.42], [s * 0.16, 0.64, 0.42]], 0.018, BLACK)));
  if (l.body > 1) {
    out.push(...mirror((s) => [
      tube([[s * 0.41, 0.92, 0.2], [s * 0.42, 0.93, 0.3], [s * 0.33, 0.94, 0.36], [s * 0.21, 0.93, 0.33]], 0.012, BLACK),
      box(0.17, 0.1, 0.016, [s * 0.32, 0.955, 0.365], BLACK, -0.3),
      box(0.17, 0.022, 0.02, [s * 0.32, 0.985, 0.36], 0xd9702e, -0.3),
    ]));
  }
  if (l.body > 2) {
    out.push(
      ...mirror((s) => lamp(s * 0.33, 0.56, 0.45, 0.055)),
      ...mirror((s) => tube([[s * 0.2, 0.3, -0.2], [s * 0.31, 0.33, -0.3], [s * 0.31, 0.45, -0.66], [s * 0.2, 0.5, -0.76]], 0.018, BLACK)),
    );
  }
  return out;
}

const KIT_MAT = new THREE.MeshStandardMaterial({ name: 'kit', vertexColors: true, roughness: 0.42, side: THREE.DoubleSide });

export function kitMesh(file: string, l: PartLevels): THREE.Mesh | null {
  const f = FIT[file];
  const parts = file === 'moto.glb' ? motoKit(l)
    : f ? [...carGuards(f, l.body), ...(file === 'esuv.glb' ? diffuser(f, l.engine) : carPipes(f, l.engine))] : [];
  if (!parts.length) return null;
  const m = new THREE.Mesh(mergeGeometries(parts), KIT_MAT);
  m.castShadow = true;
  return m;
}

// Mouths of the pipes in model space, one per side: where flames leave.
export function pipeMouths(file: string, engine: number): P3[] {
  if (file === 'moto.glb') return [MOTO_PIPE];
  const { pipeX: x, pipeY: y, tail, side } = FIT[file] ?? FIT['sedan.glb'];
  const z = tail - PIPE_OUT - 0.03;
  return engine >= 2 || !side ? [[-x, y, z], [x, y, z]] : [[side * x, y, z]];
}
