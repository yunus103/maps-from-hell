import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// Prototype "sedan" proportions. Car faces +Z, wheels touch y = 0.
export const CAR_DIMS = { L: 4.5, W: 1.85, H: 0.72, cabL: 2.1, cabH: 0.62, cabZ: -0.25, wheelR: 0.38 };

const { L, W, H, cabL, cabH, cabZ, wheelR } = CAR_DIMS;
const Y0 = wheelR * 0.9;
const WHEEL_Z = L / 2 - Math.max(0.75, wheelR * 2.1);
const SKIRT_Y = Y0 - 0.12;
const ARCH_TOP = wheelR * 2 + 0.1;
const ARCH_HALF = wheelR + 0.08;

// Visual wheel-centre height range that stays inside the arch.
export const WHEEL_TRAVEL = { min: wheelR - 0.12, max: ARCH_TOP - wheelR - 0.02 };

export const WHEEL_LAYOUT = [
  { x: W / 2 - 0.1, z: WHEEL_Z, front: true },
  { x: -W / 2 + 0.1, z: WHEEL_Z, front: true },
  { x: W / 2 - 0.1, z: -WHEEL_Z, front: false },
  { x: -W / 2 + 0.1, z: -WHEEL_Z, front: false },
];

export const modelParams = { paint: '#5a9be8' };

const GLASS = 0x2b3350;
const DARK = 0x22202b;
const HUB = 0xb8bcc4;
const HEAD = 0xfff2c4;
const TAIL = 0xff3048;
// Paint parts are tinted by the material colour, so their vertex colour is a brightness.
const PAINT = 0xffffff;
const PAINT_SHADE = 0x999999;

export type Livery = 'courier' | 'taxi' | 'yoldas';

export type CarModel = {
  group: THREE.Group;
  wheels: { pivot: THREE.Group; spin: THREE.Object3D }[];
  paint: THREE.MeshStandardMaterial;
  livery: Livery;
};

// The hero sedan (assets/raw/car/build_sedan.py). Until it arrives, or if it fails, cars show the code-built
// box sedan below and swap in place once it loads; awaiting this before creating the car avoids the swap.
let sedan: THREE.Group | null = null;
export const carModelReady: Promise<void> = new GLTFLoader()
  .loadAsync(`${import.meta.env.BASE_URL}models/car/sedan.glb`)
  .then(
    (gltf) => void (sedan = gltf.scene),
    (err) => console.warn('sedan.glb failed to load; keeping the code-built car', err),
  );

const LIVERIES: Record<Livery, { paint: string; oddDoor: boolean; show: string[] }> = {
  courier: { paint: '#5a9be8', oddDoor: true, show: ['courier_box', 'sticker'] },
  taxi: { paint: '#e2b231', oddDoor: false, show: ['taxi_sign', 'taxi_checker'] },
  yoldas: { paint: '#2a9d8f', oddDoor: false, show: ['courier_box', 'yoldas_band'] },
};
const LIVERY_PARTS = ['courier_box', 'sticker', 'taxi_sign', 'taxi_checker', 'yoldas_band'];
const WHEEL_INSET = 0.04; // GLB wheel sits a little inside the layout x so it tucks under the body
// Unlit lenses, as on the code-built car.
const LENS: Record<string, number> = { head: 0xf2e6c0, tail: 0xd8323f, amber: 0xe8902e, taxi_sign: 0xf2d24a };

function tint(g: THREE.BufferGeometry, color: number): THREE.BufferGeometry {
  const c = new THREE.Color(color);
  const n = g.attributes.position.count;
  const arr = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) arr.set([c.r, c.g, c.b], i * 3);
  g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
  return g;
}

// y is the bottom of the box.
function box(w: number, h: number, d: number, x: number, y: number, z: number, color: number) {
  return tint(new THREE.BoxGeometry(w, h, d).translate(x, y + h / 2, z), color);
}

function cabin(): THREE.BufferGeometry {
  const g = new THREE.BoxGeometry(W - 0.14, cabH, cabL);
  const p = g.attributes.position;
  // Pull the top face in to slope the windscreen and rear glass.
  for (let i = 0; i < p.count; i++) {
    if (p.getY(i) > 0) p.setZ(i, p.getZ(i) * 0.72 + (p.getZ(i) > 0 ? -0.05 : 0.08));
  }
  g.computeVertexNormals();
  return tint(g.translate(0, Y0 + H + cabH / 2, cabZ), GLASS);
}

function wheelGeometry(): THREE.BufferGeometry {
  const g = mergeGeometries([
    tint(new THREE.CylinderGeometry(wheelR, wheelR, 0.3, 12), DARK),
    tint(new THREE.CylinderGeometry(wheelR * 0.5, wheelR * 0.5, 0.32, 8), HUB),
    // Spoke bar so the spin reads.
    tint(new THREE.BoxGeometry(wheelR * 0.9, 0.33, 0.07), DARK),
  ]);
  return g.rotateZ(Math.PI / 2);
}

// Lower body split into three z-segments, leaving open arches around the wheels.
function lowerBody(): THREE.BufferGeometry[] {
  const segments = [
    [-L / 2, -WHEEL_Z - ARCH_HALF],
    [-WHEEL_Z + ARCH_HALF, WHEEL_Z - ARCH_HALF],
    [WHEEL_Z + ARCH_HALF, L / 2],
  ];
  const parts = segments.flatMap(([z0, z1]) => [
    box(W, Y0 + 0.08 - SKIRT_Y, z1 - z0, 0, SKIRT_Y, (z0 + z1) / 2, PAINT_SHADE),
    box(W, ARCH_TOP - Y0 - 0.08, z1 - z0, 0, Y0 + 0.08, (z0 + z1) / 2, PAINT),
  ]);
  // Inner wall between the arches so you can't see through the car.
  parts.push(box(W - 0.7, ARCH_TOP - SKIRT_Y, L - 0.1, 0, SKIRT_Y, 0, PAINT_SHADE));
  return parts;
}

// Code-built box sedan; returns the meshes to drop when the GLB swaps in.
function buildFallback(group: THREE.Group, paint: THREE.MeshStandardMaterial) {
  const pillarZ = cabZ + cabL * 0.36 * 0.72;
  const paintGeo = mergeGeometries([
    ...lowerBody(),
    box(W, Y0 + H - ARCH_TOP, L, 0, ARCH_TOP, 0, PAINT),
    box(W - 0.24, 0.08, cabL * 0.66, 0, Y0 + H + cabH - 0.02, cabZ, PAINT),
    box(0.06, cabH, 0.12, W / 2 - 0.08, Y0 + H, pillarZ, PAINT),
    box(0.06, cabH, 0.12, -W / 2 + 0.08, Y0 + H, pillarZ, PAINT),
  ]);
  const trimGeo = mergeGeometries([
    cabin(),
    box(W + 0.04, 0.22, 0.2, 0, Y0 - 0.02, L / 2, DARK),
    box(W + 0.04, 0.22, 0.2, 0, Y0 - 0.02, -L / 2, DARK),
  ]);
  const ly = Y0 + H * 0.55 - 0.09;
  const lx = W / 2 - 0.3;
  const lampGeo = mergeGeometries([
    box(0.42, 0.18, 0.02, lx, ly, L / 2 + 0.005, HEAD),
    box(0.42, 0.18, 0.02, -lx, ly, L / 2 + 0.005, HEAD),
    box(0.4, 0.18, 0.02, lx, ly, -L / 2 - 0.02, TAIL),
    box(0.4, 0.18, 0.02, -lx, ly, -L / 2 - 0.02, TAIL),
  ]);

  const trim = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7 });
  const lamps = new THREE.MeshBasicMaterial({ vertexColors: true, color: 0xd8d0c0 });

  const body = new THREE.Mesh(paintGeo, paint);
  const trimMesh = new THREE.Mesh(trimGeo, trim);
  for (const m of [body, trimMesh]) {
    m.castShadow = true;
    m.receiveShadow = true;
  }
  const lampMesh = new THREE.Mesh(lampGeo, lamps);
  group.add(body, trimMesh, lampMesh);
  return [body, trimMesh, lampMesh];
}

export function createCarModel(): CarModel {
  const group = new THREE.Group();
  const paint = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.45, color: modelParams.paint });
  const wheelGeo = wheelGeometry();
  const wheelMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7 });
  const wheels = WHEEL_LAYOUT.map(({ x, z }) => {
    const pivot = new THREE.Group();
    pivot.position.set(x, wheelR, z);
    const spin = new THREE.Mesh(wheelGeo, wheelMat);
    spin.castShadow = true;
    pivot.add(spin);
    group.add(pivot);
    return { pivot, spin: spin as THREE.Object3D };
  });
  const model: CarModel = { group, wheels, paint, livery: 'courier' };
  if (sedan) useSedan(model, sedan);
  else {
    const fallback = buildFallback(group, paint);
    carModelReady.then(() => {
      if (!sedan) return;
      group.remove(...fallback);
      useSedan(model, sedan);
    });
  }
  return model;
}

// Clones the GLB into the model: shared paint, transparent glass, unlit lenses, wheels moved into the pivots.
function useSedan(model: CarModel, template: THREE.Group) {
  const { group, paint } = model;
  const root = template.clone(true);
  paint.vertexColors = false;
  paint.needsUpdate = true;
  const materials = new Map<string, THREE.Material>();
  const swap = (m: THREE.Material): THREE.Material => {
    if (m.name === 'paint') return paint;
    let out = materials.get(m.name);
    if (!out) {
      if (m.name in LENS) out = new THREE.MeshBasicMaterial({ color: LENS[m.name] });
      else if (m.name === 'glass') {
        out = (m as THREE.MeshStandardMaterial).clone();
        Object.assign(out, { transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide });
      } else {
        out = m.clone();
        (out as THREE.MeshStandardMaterial).metalness = 0; // no env map in the scene: metal would render near black
      }
      out.name = m.name;
      materials.set(m.name, out);
    }
    return out;
  };
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const m = swap(o.material);
    o.material = m;
    o.castShadow = m.name !== 'glass';
    o.receiveShadow = true;
    if (m.name === 'door_alt') o.userData.oddDoor = m; // setLivery swaps it for paint and back
  });
  root.getObjectByName('passenger')!.visible = false;

  const wheel = root.getObjectByName('wheel')!;
  for (const name of ['wheel', 'wheel_preview_0', 'wheel_preview_1', 'wheel_preview_2']) root.getObjectByName(name)?.removeFromParent();
  wheel.position.set(0, 0, 0);
  model.wheels.forEach((w, i) => {
    const side = Math.sign(WHEEL_LAYOUT[i].x);
    const spin = new THREE.Group();
    const tyre = wheel.clone();
    tyre.position.x = -side * WHEEL_INSET;
    if (side < 0) tyre.rotation.y = Math.PI; // hubcap faces outward
    spin.add(tyre);
    w.pivot.remove(w.spin);
    w.pivot.add(spin);
    w.spin = spin;
  });

  group.add(root);
  showLiveryParts(model);
}

// Material/visibility swap only; the code-built fallback just takes the paint colour.
export function setLivery(model: CarModel, livery: Livery) {
  const l = LIVERIES[livery];
  model.livery = livery;
  modelParams.paint = l.paint; // car.applyParams() re-reads it
  model.paint.color.set(l.paint);
  showLiveryParts(model);
}

function showLiveryParts(model: CarModel) {
  const l = LIVERIES[model.livery];
  for (const name of LIVERY_PARTS) {
    const part = model.group.getObjectByName(name);
    if (part) part.visible = l.show.includes(name);
  }
  model.group.traverse((o) => {
    if (o instanceof THREE.Mesh && o.userData.oddDoor) o.material = l.oddDoor ? o.userData.oddDoor : model.paint;
  });
}

// Where garage cosmetics sit, from the hero sedan's geometry (assets/raw/car/build_sedan.py; car space: +Z forward,
// y up). mirror: under the interior mirror, beside the baked-in nazar. rear: top band of the rear glass, just outside
// it; the glass leans forward by `tilt` rad. roof: on the roof slab, rear half.
export const ATTACH = {
  mirror: new THREE.Vector3(0.08, 1.53, 0.27),
  rear: { pos: new THREE.Vector3(0, 1.54, -1.01), tilt: Math.atan2(0.4, 0.58) },
  roof: new THREE.Vector3(0, 1.7, -0.62),
};

// One child group per cosmetic slot; `obj` replaces whatever the slot held (null empties it).
export function setAttachment(model: CarModel, slot: string, obj: THREE.Object3D | null) {
  const name = `cosmetic-${slot}`;
  model.group.getObjectByName(name)?.removeFromParent();
  if (!obj) return;
  obj.name = name;
  model.group.add(obj);
}

// Shows a passenger in the front seat, shirt tinted `color`; null hides it.
export function setPassengerSeated(model: CarModel, color: number | null) {
  const p = model.group.getObjectByName('passenger');
  if (!p) return;
  p.visible = color !== null;
  if (color === null) return;
  p.traverse((o) => {
    if (o instanceof THREE.Mesh && o.material.name === 'passenger_clothes') (o.material as THREE.MeshStandardMaterial).color.setHex(color);
  });
}
