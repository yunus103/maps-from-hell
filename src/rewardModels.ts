// The mirror charms and roof items of the daily track, by cosmetic id. One merged mesh each, coloured per vertex.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

type V3 = [number, number, number];
type Shade = (x: number, y: number, z: number) => number;

const _c = new THREE.Color();
// Bakes a colour, or one per vertex, and drops what merging would trip over.
function tint(g: THREE.BufferGeometry, color: number | Shade): THREE.BufferGeometry {
  const p = g.attributes.position;
  const arr = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    _c.set(typeof color === 'number' ? color : color(p.getX(i), p.getY(i), p.getZ(i)));
    arr.set([_c.r, _c.g, _c.b], i * 3);
  }
  g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
  g.deleteAttribute('uv');
  return g.index ? g.toNonIndexed() : g;
}
const box = (w: number, h: number, d: number, [x, y, z]: V3, color: number) => tint(new THREE.BoxGeometry(w, h, d).translate(x, y, z), color);
const cyl = (r1: number, r0: number, h: number, [x, y, z]: V3, color: number, seg = 14) => tint(new THREE.CylinderGeometry(r1, r0, h, seg).translate(x, y, z), color);
// Surface of revolution round y from [radius, y] points.
const lathe = (points: [number, number][], at: V3, color: number | Shade, seg = 12) =>
  tint(new THREE.LatheGeometry(points.map(([r, y]) => new THREE.Vector2(r, y)), seg).translate(...at), color);
const blob = (r: V3, at: V3, color: number | Shade, turn = 0) => tint(new THREE.SphereGeometry(1, 14, 10).scale(...r).rotateY(turn).translate(...at), color);
const wire = (points: V3[], r: number, color: number, seg = 10) =>
  tint(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p))), seg, r, 5), color);

// A tube whose thickness changes along the way: bodies and tails.
function sweep(points: V3[], radii: number[], seg: number, around: number, color: Shade): THREE.BufferGeometry {
  const curve = new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)));
  const g = new THREE.TubeGeometry(curve, seg, 1, around);
  const p = g.attributes.position;
  const c = new THREE.Vector3();
  const v = new THREE.Vector3();
  for (let i = 0; i <= seg; i++) {
    const t = i / seg;
    curve.getPointAt(t, c);
    const at = t * (radii.length - 1);
    const k = Math.min(radii.length - 2, Math.floor(at));
    const r = THREE.MathUtils.lerp(radii[k], radii[k + 1], THREE.MathUtils.smoothstep(at - k, 0, 1));
    for (let j = 0; j <= around; j++) {
      const n = i * (around + 1) + j;
      v.fromBufferAttribute(p, n).sub(c).multiplyScalar(r).add(c);
      p.setXYZ(n, v.x, Math.max(0, v.y), v.z); // lies on the roof
    }
  }
  g.computeVertexNormals();
  return tint(g, color);
}

const SMOOTH = new THREE.MeshStandardMaterial({ name: 'reward', vertexColors: true, roughness: 0.55 });
const FLAT = new THREE.MeshStandardMaterial({ name: 'reward_flat', vertexColors: true, roughness: 0.6, flatShading: true });
function mesh(parts: THREE.BufferGeometry[], mat = SMOOTH): THREE.Mesh {
  const m = new THREE.Mesh(mergeGeometries(parts), mat);
  m.castShadow = true;
  return m;
}

// ---------- mirror: hangs from y = 0 down ----------
const STONE = 0xb7a587;
const string = (len: number) => box(0.006, len, 0.006, [0, -len / 2, 0], 0xf4ecd9);

function galata(): THREE.Mesh {
  const top = -0.055;
  const y = (v: number) => top - v; // from the spire's foot down
  const windows = (r: number, at: number, n: number, w: number, h: number, turn = 0) =>
    Array.from({ length: n }, (_, i) => {
      const a = (i / n) * Math.PI * 2 + turn;
      return tint(new THREE.BoxGeometry(w, h, 0.004).translate(0, y(at), r).rotateY(a), 0x3a2f2a);
    });
  return mesh([
    string(0.05),
    tint(new THREE.TorusGeometry(0.006, 0.0018, 5, 10).translate(0, -0.05, 0), 0xd8b040),
    cyl(0.001, 0.0025, 0.02, [0, y(0.004), 0], 0xd8b040, 6),
    lathe([[0.0005, y(0.008)], [0.012, y(0.032)], [0.028, y(0.06)], [0.0365, y(0.068)], [0.034, y(0.07)]], [0, 0, 0], 0x56707c, 16), // the lead cone
    cyl(0.027, 0.027, 0.018, [0, y(0.079), 0], 0xa39172, 16),
    ...windows(0.0272, 0.079, 12, 0.006, 0.011),
    cyl(0.035, 0.034, 0.005, [0, y(0.09), 0], 0x8d7c60, 16), // the balcony
    ...Array.from({ length: 16 }, (_, i) => tint(new THREE.BoxGeometry(0.0018, 0.007, 0.0018).translate(0, y(0.085), 0.034).rotateY((i / 16) * Math.PI * 2), 0x7d6d54)),
    cyl(0.031, 0.031, 0.021, [0, y(0.103), 0], STONE, 16),
    ...windows(0.0312, 0.103, 10, 0.008, 0.013),
    cyl(0.033, 0.033, 0.004, [0, y(0.115), 0], 0x9c8a6c, 16),
    lathe([[0.03, y(0.116)], [0.031, y(0.15)], [0.034, y(0.196)]], [0, 0, 0], (x, v, z) => (Math.floor(v * 260) + Math.floor(Math.atan2(z, x) * 2.6)) % 3 ? STONE : 0xa39172, 20),
    ...windows(0.031, 0.132, 6, 0.005, 0.01, 0.3), ...windows(0.0325, 0.158, 6, 0.005, 0.01, 0.8),
    cyl(0.037, 0.037, 0.005, [0, y(0.198), 0], 0x8d7c60, 16),
  ], FLAT);
}

// The slipper that never misses. Hangs by its heel, sole towards the driver.
function slipper(): THREE.Mesh {
  const len = 0.17;
  const outline = new THREE.Shape();
  outline.moveTo(-0.022, 0);
  outline.bezierCurveTo(-0.028, 0.018, 0.028, 0.018, 0.022, 0); // heel
  outline.bezierCurveTo(0.018, -0.06, 0.04, -0.09, 0.036, -0.13);
  outline.bezierCurveTo(0.03, -len - 0.008, -0.03, -len - 0.008, -0.034, -0.13);
  outline.bezierCurveTo(-0.036, -0.09, -0.018, -0.06, -0.022, 0);
  const layer = (depth: number, z: number, k: number, color: number) =>
    tint(new THREE.ExtrudeGeometry(outline, { depth, bevelEnabled: false, curveSegments: 8 }).translate(0, 0.07, 0).scale(k, k, 1).translate(0, -0.07 - 0.075, z), color);
  // The band: a half tube over the toes, wider at the foot.
  const band = new THREE.CylinderGeometry(0.036, 0.0365, 0.055, 16, 1, true, -Math.PI / 2, Math.PI).scale(1, 1, 0.95).translate(0, -0.075 - 0.108, 0.004);
  const petals = Array.from({ length: 6 }, (_, i) => {
    const a = (i / 6) * Math.PI * 2;
    return blob([0.0085, 0.0085, 0.004], [Math.cos(a) * 0.0105, -0.183 + Math.sin(a) * 0.0105, 0.0405], 0xf7f0e2);
  });
  const m = mesh([
    string(0.07),
    layer(0.012, -0.012, 1, 0xe9dfc8), layer(0.004, 0, 0.94, 0x2f86b5),
    tint(band, 0xd8386a),
    ...petals, blob([0.007, 0.007, 0.006], [0, -0.183, 0.042], 0xf0b43c),
  ]);
  m.material = SLIPPER;
  return m;
}
const SLIPPER = new THREE.MeshStandardMaterial({ name: 'reward_two', vertexColors: true, roughness: 0.6, side: THREE.DoubleSide });

export const REWARD_MIRROR: Record<string, () => THREE.Mesh> = { mirror_galata: galata, mirror_terlik: slipper };

// ---------- roof: stands on y = 0, the car's nose at +z ----------
// An orange tabby, curled up with its nose under its tail.
function cat(): THREE.Mesh {
  const FUR = 0xdf8a35;
  const STRIPE = 0xa9541b;
  const CREAM = 0xf3e2c6;
  const R = 0.2;
  const on = (deg: number, r: number, y: number): V3 => [Math.sin((deg * Math.PI) / 180) * r, y, Math.cos((deg * Math.PI) / 180) * r];
  const turn = (x: number, z: number) => (Math.atan2(x, z) * 180) / Math.PI;
  // Stripes run over the back, across the way the body lies.
  const fur: Shade = (x, y, z) => {
    const r = Math.hypot(x, z);
    if (y < 0.045 || r < 0.1) return CREAM;
    return Math.sin(turn(x, z) * 0.3 + Math.sin(y * 30) * 0.5) > 0.5 && y > 0.1 ? STRIPE : FUR;
  };
  const head = on(152, 0.2, 0.125);
  const face = (g: THREE.BufferGeometry, color: number | Shade) => tint(g.rotateX(0.34).rotateY(2.0).translate(...head), color); // chin on the paws, looking back
  const ear = (s: number, k: number, color: number) =>
    face(new THREE.ConeGeometry(0.045 * k, 0.085 * k, 4, 1).rotateY(Math.PI / 4).scale(1, 1, 0.55).rotateZ(-s * 0.32).translate(s * 0.062, 0.105 + (k < 1 ? 0.002 : 0), k < 1 ? 0.013 : 0), color);
  const lid = (s: number) => face(new THREE.TorusGeometry(0.02, 0.0055, 4, 8, Math.PI).rotateZ(Math.PI).translate(s * 0.045, 0.018, 0.102), 0x3a2418);
  return mesh([
    sweep([on(-150, R, 0.1), on(-105, R, 0.12), on(-55, R, 0.13), on(0, R, 0.13), on(50, R, 0.125), on(95, R, 0.115), on(130, R * 0.98, 0.1)],
      [0.03, 0.15, 0.17, 0.15, 0.145, 0.125, 0.07], 40, 16, fur),
    blob([0.12, 0.12, 0.15], on(-85, 0.21, 0.11), fur, 1.4), // the haunch
    face(new THREE.SphereGeometry(0.105, 16, 12).scale(1.06, 0.9, 0.95), (x, y, z) => {
      const dx = x - head[0], dz = z - head[2];
      const front = dx * Math.sin(2.0) + dz * Math.cos(2.0);
      const side = dx * Math.cos(2.0) - dz * Math.sin(2.0);
      if (front > 0.055 && y < head[1] - 0.005) return CREAM;
      return front > -0.03 && y > head[1] + 0.05 && Math.abs(Math.sin(side * 75)) > 0.72 ? STRIPE : FUR;
    }),
    ...[-1, 1].flatMap((s) => [ear(s, 1, FUR), ear(s, 0.62, 0xe9a597), lid(s)]),
    face(new THREE.SphereGeometry(0.036, 10, 8).scale(1.25, 0.8, 0.8).translate(0, -0.025, 0.088), CREAM),
    face(new THREE.ConeGeometry(0.012, 0.012, 3).rotateX(Math.PI).translate(0, -0.006, 0.117), 0xd9736b),
    blob([0.036, 0.028, 0.07], on(172, 0.29, 0.03), CREAM, 1.5), // a paw under the chin
    sweep([on(-128, 0.2, 0.08), on(-152, 0.27, 0.06), on(-174, 0.335, 0.045), on(160, 0.36, 0.045), on(128, 0.365, 0.045), on(106, 0.355, 0.045), on(97, 0.35, 0.045)],
      [0.05, 0.05, 0.046, 0.044, 0.043, 0.036, 0.002], 30, 9, (x, _y, z) => {
        const t = ((turn(x, z) % 360) + 360) % 360; // 232 at its root, 97 at the tip
        return t < 118 && t > 90 ? CREAM : Math.sin(t * 0.42) > 0.35 ? STRIPE : FUR;
      }),
  ]);
}

// A waiter's hanging tray with five teas and nobody holding it.
function teaTray(): THREE.Mesh {
  const BRASS = 0xc79a3e;
  const glass = (x: number, z: number, turn: number): THREE.BufferGeometry[] => [
    // saucer, red at the edge
    lathe([[0.015, 0.031], [0.05, 0.033], [0.083, 0.046]], [x, 0, z], PLATE, 16),
    lathe([[0.083, 0.046], [0.088, 0.049], [0.084, 0.0505], [0.066, 0.0425]], [x, 0, z], 0xc02a2e, 16),
    lathe([[0.066, 0.0425], [0.03, 0.036], [0.005, 0.036]], [x, 0, z], PLATE, 16),
    // the slim-waisted glass: tea up to the shoulder, clear above
    lathe([[0.005, 0.038], [0.034, 0.04], [0.043, 0.056], [0.041, 0.08], [0.031, 0.108], [0.031, 0.12], [0.041, 0.146], [0.0445, 0.16]], [x, 0, z], (_x, y) => (y < 0.05 ? 0xc65a18 : 0x94260a), 12),
    lathe([[0.0445, 0.16], [0.0465, 0.182], [0.043, 0.182], [0.0415, 0.161]], [x, 0, z], 0xd6e2e0, 12),
    lathe([[0.042, 0.161], [0.001, 0.161]], [x, 0, z], 0x7a2208, 12),
    // two lumps of sugar and the spoon
    ...[0.35, 1.05].map((a) => tint(new THREE.BoxGeometry(0.018, 0.013, 0.013).rotateY(a * 2).translate(x + Math.cos(turn + a) * 0.062, 0.05, z + Math.sin(turn + a) * 0.062), 0xfbf8f0)),
    wire([[x + Math.cos(turn + 3) * 0.035, 0.05, z + Math.sin(turn + 3) * 0.035], [x + Math.cos(turn + 3.3) * 0.075, 0.053, z + Math.sin(turn + 3.3) * 0.075], [x + Math.cos(turn + 3.45) * 0.105, 0.058, z + Math.sin(turn + 3.45) * 0.105]], 0.004, 0xb9bdc4, 4),
  ];
  const PLATE = 0xf2ede2;
  const arms = Array.from({ length: 3 }, (_, i) => {
    const a = (i / 3) * Math.PI * 2 + Math.PI / 6;
    const at = (r: number, y: number): V3 => [Math.sin(a) * r, y, Math.cos(a) * r];
    return wire([at(0.315, 0.04), at(0.325, 0.12), at(0.27, 0.27), at(0.1, 0.4), at(0.012, 0.47)], 0.009, BRASS, 14);
  });
  return mesh([
    lathe([[0.002, 0.012], [0.3, 0.012], [0.32, 0.02], [0.33, 0.058], [0.34, 0.06], [0.336, 0.05], [0.325, 0.008], [0.3, 0.0], [0.002, 0.0]], [0, 0, 0], 0xb4b8bd, 32),
    lathe([[0.002, 0.0135], [0.29, 0.0135]], [0, 0, 0], (x, _y, z) => (Math.hypot(x, z) > 0.2 ? 0x9da2a8 : 0xc3c7cb), 32),
    ...arms,
    tint(new THREE.TorusGeometry(0.05, 0.01, 7, 18).translate(0, 0.52, 0), BRASS), cyl(0.016, 0.016, 0.03, [0, 0.468, 0], BRASS, 10),
    ...Array.from({ length: 5 }, (_, i) => {
      const a = (i / 5) * Math.PI * 2 + Math.PI;
      return glass(Math.sin(a) * 0.195, Math.cos(a) * 0.195, 1.2 - a);
    }).flat(),
  ]);
}

export const REWARD_ROOF: Record<string, () => THREE.Mesh> = { roof_cat: cat, roof_tea: teaTray };

const SLIDE = 0.26; // m of travel per rad the mirror charm would swing
/** Moves a roof item that is alive: the cat breathes, the tray slides about as the charm in the mirror swings. */
export function stirRoof(item: THREE.Object3D, id: string, t: number, swingX: number, swingZ: number) {
  const home = (item.userData.home ??= { at: item.position.clone(), k: item.scale.y }) as { at: THREE.Vector3; k: number };
  if (id === 'roof_cat') item.scale.y = home.k * (1 + 0.035 * Math.sin(t * 1.9));
  if (id === 'roof_tea') item.position.set(home.at.x + swingZ * SLIDE * home.k, home.at.y, home.at.z - swingX * SLIDE * home.k);
}
