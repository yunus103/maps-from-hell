import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { activeVehicle } from './game/vehicles';
import { coatKey, shadeCoat } from './coat';
import { splitTwoSided, twoSidedPair } from './twoSided';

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
const PAINT_SHADING = 0.5; // 0: flat paint colour, 1: full baked vertex shading

const GLASS = 0x2b3350;
const DARK = 0x22202b;
const HUB = 0xb8bcc4;
const HEAD = 0xfff2c4;
const TAIL = 0xff3048;
// Paint parts are tinted by the material colour, so their vertex colour is a brightness.
const PAINT = 0xffffff;
const PAINT_SHADE = 0x999999;

export type Livery = 'courier' | 'taxi' | 'yoldas';
export type Socket = 'mirror' | 'rear' | 'roof' | 'horn';

export type CarModel = {
  group: THREE.Group; // car.ts drives its transform (and its scale, for placeholder vehicles)
  body: THREE.Group; // everything visual; tilted for the moto's lean
  wheels: { pivot: THREE.Group; spin: THREE.Object3D }[];
  paint: THREE.MeshPhysicalMaterial;
  livery: Livery;
  root: THREE.Object3D | null; // the GLB clone or the code-built fallback
  file: string | null; // GLB under models/vehicles/ that `root` came from; null = code-built fallback
  want: string | null; // GLB asked for, possibly still loading
  leans: boolean; // two-wheeler: garageLook leans `body` into corners
  respray: boolean; // a bought paint: the courier livery's odd-coloured door goes too
  dims: ModelDims;
};

// Measured from the shown model, in model space (before the group's placeholder scale), for effects that sit on it.
export type ModelDims = {
  bounds: THREE.Box3; // body without wheels, livery parts or passenger
  wheelR: number[]; // visual wheel radius per physics wheel (WHEEL_LAYOUT order)
  hood: { y: number; z0: number; z1: number } | null; // flat paint panel ahead of the windscreen; null on a moto
};

// The code-built car's measurements.
const FALLBACK_DIMS: ModelDims = {
  bounds: new THREE.Box3(new THREE.Vector3(-W / 2, SKIRT_Y, -L / 2), new THREE.Vector3(W / 2, Y0 + H + cabH, L / 2)),
  wheelR: [wheelR, wheelR, wheelR, wheelR],
  hood: { y: Y0 + H, z0: 0.9, z1: L / 2 },
};

// Player vehicle GLBs (assets/raw/vehicles/build_*.py, Draco). The sedan doubles as the placeholder for vehicles
// without a model yet. Until it arrives, or if it fails, cars show the code-built box sedan below.
export const DEFAULT_MODEL = 'sedan.glb';
const loader = new GLTFLoader().setDRACOLoader(new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`));
const loading = new Map<string, Promise<void>>();
const loaded = new Map<string, THREE.Group | null>(); // null = failed
export function loadVehicleModel(file: string): Promise<void> {
  let p = loading.get(file);
  if (!p) {
    p = loader.loadAsync(`${import.meta.env.BASE_URL}models/vehicles/${file}`).then(
      (gltf) => void loaded.set(file, gltf.scene),
      (err) => {
        loaded.set(file, null);
        console.warn(`${file} failed to load`, err);
      },
    );
    loading.set(file, p);
  }
  return p;
}
// The placeholder plus the vehicle the save starts in, so the first frame already shows the right one.
const startModel = activeVehicle().model;
export const carModelReady: Promise<void> = Promise.all([
  loadVehicleModel(DEFAULT_MODEL),
  startModel ? loadVehicleModel(startModel) : undefined,
]).then(() => undefined);

export const LIVERIES: Record<Livery, { paint: string; show: string[] }> = {
  courier: { paint: '#5a9be8', show: ['courier_box', 'roof_rack', 'sticker', 'door_alt'] },
  taxi: { paint: '#e2b231', show: ['taxi_sign', 'taxi_checker'] },
  yoldas: { paint: '#2a9d8f', show: ['courier_box', 'roof_rack', 'yoldas_band'] },
};
export const LIVERY_PARTS = ['courier_box', 'roof_rack', 'sticker', 'taxi_sign', 'taxi_checker', 'yoldas_band', 'door_alt'];
// Livery parts that share the roof socket: a roof cosmetic replaces them.
const ROOF_PARTS = ['courier_box', 'taxi_sign'];
// GLB wheel nodes per physics wheel (WHEEL_LAYOUT order); a two-wheeler's right-side slots stay empty.
const WHEEL_NODES = [['wheel_FL', 'wheel_F'], ['wheel_FR'], ['wheel_RL', 'wheel_R'], ['wheel_RR']];
// Unlit lenses shared by every vehicle, named as lighting.ts expects ('head', 'tail'): it caches them once and
// scales their colour for night glow and braking.
const LENS: Record<string, THREE.MeshBasicMaterial> = {
  lens_front: new THREE.MeshBasicMaterial({ name: 'head', color: 0xf2e6c0 }),
  lens_rear: new THREE.MeshBasicMaterial({ name: 'tail', color: 0xd8323f }),
};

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

// Code-built box sedan, wheels included; replaced by the GLB once it loads.
function buildFallback(model: CarModel) {
  const { paint } = model;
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
  const root = new THREE.Group();
  root.add(body, trimMesh, new THREE.Mesh(lampGeo, lamps));
  model.body.add(root);
  model.root = root;

  const wheelGeo = wheelGeometry();
  const wheelMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7 });
  model.wheels.forEach(({ pivot, spin }, i) => {
    pivot.position.set(WHEEL_LAYOUT[i].x, wheelR, WHEEL_LAYOUT[i].z);
    const tyre = new THREE.Mesh(wheelGeo, wheelMat);
    tyre.castShadow = true;
    spin.add(tyre);
  });
}

export function createCarModel(): CarModel {
  const group = new THREE.Group();
  const body = new THREE.Group();
  group.add(body);
  // Light clearcoat: a second, sharper highlight that reads as lacquer. One material per car, so the extra shader
  // cost stays small.
  const paint = new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.36, clearcoat: 0.25, clearcoatRoughness: 0.2, color: modelParams.paint });
  // The baked vertex colour (AO × height gradient) only shades the paint halfway: at full strength it stacked on
  // the scene's own shading and N8AO, and light paints read dull and dark in the chase view.
  paint.name = 'paint';
  paint.customProgramCacheKey = () => coatKey(paint.map);
  paint.onBeforeCompile = (sh) => {
    shadeCoat(sh, paint.map);
    sh.fragmentShader = sh.fragmentShader.replace('#include <color_fragment>', `diffuseColor.rgb *= mix(vec3(1.0), vColor.rgb, ${PAINT_SHADING.toFixed(2)});`);
  };
  const wheels = WHEEL_LAYOUT.map(() => {
    const pivot = new THREE.Group();
    const spin = new THREE.Group();
    pivot.add(spin);
    body.add(pivot);
    return { pivot, spin };
  });
  const model: CarModel = { group, body, wheels, paint, livery: 'courier', root: null, file: null, want: null, leans: false, respray: false, dims: FALLBACK_DIMS };
  if (!loaded.get(DEFAULT_MODEL)) buildFallback(model);
  setVehicleModel(model, DEFAULT_MODEL);
  return model;
}

// Shows `file` (models/vehicles/) on the model, loading it first if needed; a model that failed to load shows the
// placeholder sedan. Cosmetics move over to the new model's sockets.
export function setVehicleModel(model: CarModel, file: string) {
  model.want = file;
  if (model.file === file) return;
  const template = loaded.get(file);
  if (template === undefined) {
    void loadVehicleModel(file).then(() => model.want === file && setVehicleModel(model, file));
    return;
  }
  const t = template ?? loaded.get(DEFAULT_MODEL);
  if (t) useModel(model, file, t);
}

const sharedMats = new Map<THREE.Material, THREE.Material>();
function swapMaterial(m: THREE.Material, paint: THREE.Material): THREE.Material {
  if (m.name === 'paint') return paint; // keeps vertex colours: AO/brightness × the paint colour
  // Anything else keeps the GLB's map (baked atlas) and vertex colours (AO on top), both set by GLTFLoader.
  if (m.name in LENS) return LENS[m.name];
  let out = sharedMats.get(m);
  if (!out) {
    out = m.clone();
    if (m.name === 'glass') Object.assign(out, { transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide });
    else (out as THREE.MeshStandardMaterial).metalness = 0; // no env map in the scene: metal would render near black
    sharedMats.set(m, out);
  }
  return out;
}

const glassPairs = new Map<THREE.Material, [THREE.Material, THREE.Material]>();
function glassPair(m: THREE.Material) {
  let p = glassPairs.get(m);
  if (!p) glassPairs.set(m, (p = twoSidedPair(m)));
  return p;
}

// Clones the GLB into the model: shared paint, transparent glass, unlit lenses, wheel nodes moved into the pivots.
function useModel(model: CarModel, file: string, template: THREE.Group) {
  const root = template.clone(true);
  let paintMap: THREE.Texture | null = null;
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    if (o.material.name === 'paint') paintMap ??= (o.material as THREE.MeshStandardMaterial).map;
    const m = swapMaterial(o.material, model.paint);
    o.castShadow = m.name !== 'glass';
    o.receiveShadow = true;
    if (m.name === 'glass') splitTwoSided(o, glassPair(m));
    else o.material = m;
  });
  // The paint texture holds panel colour and a mask on v4, neutral brightness on older assets.
  // Recompile on model changes so the correct shader is used in the garage and on the road.
  if (model.paint.map !== paintMap) {
    model.paint.map = paintMap;
    // The sedan already has reflections baked into the glass and trim.
    model.paint.clearcoat = coatKey(paintMap) === 'mfh-sedan-hd' ? 0 : .25;
    model.paint.needsUpdate = true;
  }
  model.leans = !root.getObjectByName('wheel_FR');
  model.dims = measure(root, model.leans);
  const passenger = root.getObjectByName('passenger');
  if (passenger) passenger.visible = false;

  // Physics puts each pivot at a hub of the sedan's wheel radius; a smaller wheel hangs lower in its spin group so
  // it still touches the ground. Wheel nodes carry their hub position and no rotation.
  model.wheels.forEach(({ pivot, spin }, i) => {
    spin.clear();
    const node = WHEEL_NODES[i].map((n) => root.getObjectByName(n)).find((n) => n);
    if (!node) return;
    node.removeFromParent();
    pivot.position.copy(node.position);
    spin.position.y = node.position.y - wheelR;
    node.position.set(0, 0, 0);
    spin.add(node);
  });

  const cosmetics: THREE.Object3D[] = [];
  model.body.traverse((o) => o.name.startsWith('cosmetic-') && cosmetics.push(o));
  if (model.root) model.body.remove(model.root);
  model.body.add(root);
  model.root = root;
  model.file = file;
  model.body.rotation.set(0, 0, 0);
  for (const c of cosmetics) socketOf(model, c.userData.socket).add(c);
  showLiveryParts(model);
}

const NOT_BODY = [...LIVERY_PARTS, 'passenger'];
const _v = new THREE.Vector3();
const _box = new THREE.Box3();
function measure(root: THREE.Object3D, leans: boolean): ModelDims {
  root.updateMatrixWorld(true);
  const bounds = new THREE.Box3();
  const meshes: THREE.Mesh[] = [];
  const skip = (o: THREE.Object3D | null): boolean => !!o && (NOT_BODY.includes(o.name) || o.name.startsWith('wheel_') || skip(o.parent));
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh) || skip(o)) return;
    o.geometry.computeBoundingBox();
    bounds.union(_box.copy(o.geometry.boundingBox!).applyMatrix4(o.matrixWorld));
    meshes.push(o);
  });
  // Hood: the highest paint near the centre line between 45% and 85% of the way to the nose.
  let hood: ModelDims['hood'] = null;
  if (!leans) {
    const z0 = bounds.max.z * 0.45;
    const z1 = bounds.max.z * 0.85;
    let y = -Infinity;
    for (const m of meshes) {
      if ((m.material as THREE.Material).name !== 'paint') continue;
      const pos = m.geometry.attributes.position;
      for (let i = 0; i < pos.count; i++) {
        _v.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
        if (_v.z > z0 && _v.z < z1 && Math.abs(_v.x) < 0.35) y = Math.max(y, _v.y);
      }
    }
    if (y > -Infinity) hood = { y, z0, z1 };
  }
  const radii = WHEEL_NODES.map((names) => names.map((n) => root.getObjectByName(n)).find((n) => n)?.position.y ?? wheelR);
  return { bounds, wheelR: radii, hood };
}

export const socketOf = (model: CarModel, s: Socket): THREE.Object3D => model.root?.getObjectByName(`socket_${s}`) ?? model.body;

// Visibility of the livery parts plus the paint colour; the code-built fallback just takes the paint.
export function setLivery(model: CarModel, livery: Livery) {
  const l = LIVERIES[livery];
  model.livery = livery;
  modelParams.paint = l.paint; // car.applyParams() re-reads it
  model.paint.color.set(l.paint);
  showLiveryParts(model);
}

function showLiveryParts(model: CarModel) {
  const show = LIVERIES[model.livery].show;
  const load = model.body.getObjectByName('cosmetic-load');
  const roofItem = model.body.getObjectByName('cosmetic-roof');
  if (roofItem) roofItem.visible = !load;
  const roofTaken = !!(roofItem || load);
  for (const name of LIVERY_PARTS) {
    const part = model.root?.getObjectByName(name);
    const hidden = (roofTaken && ROOF_PARTS.includes(name)) || (model.respray && name === 'door_alt');
    if (part) part.visible = show.includes(name) && !hidden;
  }
}

// One object per cosmetic slot, parented to a socket of the vehicle (sockets are authored per GLB, see the vehicle
// GLB contract); `obj` replaces whatever the slot held (null empties it).
export function setAttachment(model: CarModel, slot: string, socket: Socket, obj: THREE.Object3D | null) {
  const name = `cosmetic-${slot}`;
  model.body.getObjectByName(name)?.removeFromParent();
  if (obj) {
    obj.name = name;
    obj.userData.socket = socket;
    socketOf(model, socket).add(obj);
  }
  showLiveryParts(model);
}

// Shows a passenger in the front seat, shirt tinted `color`; null hides it.
export function setPassengerSeated(model: CarModel, color: number | null) {
  const p = model.root?.getObjectByName('passenger');
  if (!p) return;
  p.visible = color !== null;
  if (color === null) return;
  p.traverse((o) => {
    if (o instanceof THREE.Mesh && o.material.name === 'passenger_clothes') (o.material as THREE.MeshStandardMaterial).color.setHex(color);
  });
}
