import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { DecoId } from './game/cosmetics';
import { activeVehicle } from './game/vehicles';
import { addRoadBlob } from './blobShadow';
import { buildUniforms, shadeBuild, type BuildUniforms } from './buildLook';
import { coatKey, shadeCoat } from './coat';
import { gltfLoader } from './gltf';
import { freeImage } from './net/files';
import { decoUniforms, setDeco, shadeDeco, type DecoUniforms } from './paintDeco';
import { MOBILE, TIER, ULTRA } from './quality';
import { WHEEL_MAT, tyreWidth, wheelGeometry as partWheel } from './partsModel';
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
export type Socket = 'mirror' | 'rear' | 'roof' | 'horn' | 'body'; // no GLB has a 'body' one: model space

export type CarModel = {
  group: THREE.Group; // car.ts drives its transform (and its scale, for placeholder vehicles)
  body: THREE.Group; // everything visual; tilted for the moto's lean
  wheels: { pivot: THREE.Group; spin: THREE.Object3D }[];
  paint: THREE.MeshPhysicalMaterial;
  deco: { id: DecoId | null; uniforms: DecoUniforms }; // a won paint's pattern (paintDeco.ts)
  livery: Livery;
  root: THREE.Object3D | null; // the GLB clone or the code-built fallback
  file: string | null; // GLB under models/vehicles/ that `root` came from; null = code-built fallback
  template: THREE.Group | null; // ... as it was loaded
  want: string | null; // GLB asked for, possibly still loading
  leans: boolean; // two-wheeler: garageLook leans `body` into corners
  stage: boolean; // the garage's: full detail whatever the device
  respray: boolean; // a bought paint: the courier livery's odd-coloured door goes too
  tyres: number; // bought tyre level, 0 = the GLB's own wheels
  rim: string | null; // a won rim (rewardRims.ts), on any of them
  ram: boolean; // the battering ram on the nose
  ferry: boolean; // the ferry horn on the roof
  build: { on: boolean; uniforms: BuildUniforms }; // on the stage: a car from the scrapyard, rust and lacquer (buildLook.ts)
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

// Player vehicle GLBs (tools/vehicles, then tools/models/pack_vehicles.py; phones get the set in m/, with smaller
// textures). The sedan doubles as the placeholder for vehicles without a model yet. Until one arrives, or if it
// fails, cars show the code-built box sedan below.
export const DEFAULT_MODEL = 'sedan.glb';
const DIR = `${import.meta.env.BASE_URL}models/vehicles/${MOBILE ? 'm/' : ''}`;
const files = new THREE.FileLoader().setResponseType('arraybuffer');
const bytes = new Map<string, Promise<ArrayBuffer>>();
const loading = new Map<string, Promise<void>>();
const loaded = new Map<string, THREE.Group | null>(); // null = failed

// The download alone. The garage fetches every vehicle ahead and only parses the ones near the shown one: a parsed
// vehicle holds its texture unpacked (16 MB on a phone, 64 MB on desktop), a fetched one its 1-3 MB file.
export function fetchVehicleModel(file: string): Promise<ArrayBuffer> {
  let p = bytes.get(file);
  if (!p) {
    p = files.loadAsync(DIR + file) as Promise<ArrayBuffer>;
    bytes.set(file, p);
    p.catch(() => bytes.delete(file));
  }
  return p;
}

export function loadVehicleModel(file: string): Promise<void> {
  let p = loading.get(file);
  if (!p) {
    p = fetchVehicleModel(file).then((b) => gltfLoader.parseAsync(b, '')).then(
      (gltf) => {
        mergeLods(gltf.scene);
        loaded.set(file, gltf.scene);
      },
      (err) => {
        console.warn(`${file} failed to load`, err);
        loaded.set(file, null);
        loading.delete(file); // asked for again, it gets another try
        return file === DEFAULT_MODEL ? undefined : loadVehicleModel(DEFAULT_MODEL); // stands in for it
      },
    );
    loading.set(file, p);
  }
  return p;
}
export const vehicleModelLoaded = (file: string) => !!loaded.get(file);

// Frees every parsed vehicle but these.
export function trimVehicleModels(keep: ReadonlySet<string>) {
  for (const [file, scene] of loaded) {
    if (keep.has(file) || !scene) continue;
    loaded.delete(file);
    loading.delete(file);
    scene.traverse((o) => {
      if (!(o instanceof THREE.Mesh)) return;
      o.geometry.dispose();
      const { map } = o.material as THREE.MeshStandardMaterial;
      map?.dispose();
      freeImage(map?.image);
      sharedMats.get(o.material)?.dispose();
      sharedMats.delete(o.material);
    });
  }
}

// Coarser versions of the body come as nodes of their own. They join its buffers as index ranges, picked per pass:
// `shadow` (body, wheels and rider in one) for the shadow map, `chase` (phone set only) for the road, and for some a still
// coarser `lite` in its place on the two lowest graphics tiers.
type Lods = { vertices: number; full: [number, number]; chase?: [number, number]; lite?: [number, number]; shadow?: [number, number] };
const LITE = TIER === 'ultra' || TIER === 'low';
const lodsOf = (g: THREE.BufferGeometry) => g.userData.lods as Lods | undefined;
const IN_SHADOW_LOD = /^(wheel_|liners|rider)/;
function mergeLods(scene: THREE.Group) {
  const body = scene.getObjectByName('body');
  if (!(body instanceof THREE.Mesh)) return;
  const count = (g: THREE.BufferGeometry) => g.index!.count;
  const lods: Lods = { vertices: body.geometry.attributes.position.count, full: [0, count(body.geometry)] };
  const parts: THREE.BufferGeometry[] = [body.geometry];
  let start = lods.full[1];
  for (const name of ['chase', 'lite', 'shadow'] as const) {
    const lod = scene.getObjectByName(name);
    if (!(lod instanceof THREE.Mesh)) continue;
    lods[name] = [start, count(lod.geometry)];
    start += count(lod.geometry);
    parts.push(lod.geometry);
    lod.removeFromParent();
  }
  if (parts.length === 1) return;
  body.geometry.computeBoundingBox();
  const merged = mergeGeometries(parts)!;
  merged.boundingBox = body.geometry.boundingBox;
  merged.userData.lods = lods;
  body.geometry = merged;
}

// The vehicle the save starts in, so the first frame already shows the right one.
const startModel = activeVehicle().model ?? DEFAULT_MODEL;
export const carModelReady: Promise<void> = loadVehicleModel(startModel);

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

export function createCarModel(stage = false): CarModel {
  const group = new THREE.Group();
  const body = new THREE.Group();
  group.add(body);
  // Light clearcoat: a second, sharper highlight that reads as lacquer. One material per car, so the extra shader
  // cost stays small.
  const paint = new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.36, clearcoat: 0.25, clearcoatRoughness: 0.2, color: modelParams.paint });
  // The baked vertex colour (AO × height gradient) only shades the paint halfway: at full strength it stacked on
  // the scene's own shading and N8AO, and light paints read dull and dark in the chase view.
  paint.name = 'paint';
  const deco: CarModel['deco'] = { id: null, uniforms: decoUniforms() };
  const build: CarModel['build'] = { on: false, uniforms: buildUniforms() };
  const scrap = () => build.on && coatKey(paint.map) === 'mfh-coat-hd';
  paint.customProgramCacheKey = () => coatKey(paint.map) + (deco.id ? '-deco' : '') + (scrap() ? '-build' : '');
  paint.onBeforeCompile = (sh) => {
    if (deco.id) shadeDeco(sh, deco.uniforms);
    shadeCoat(sh, paint.map);
    if (scrap()) shadeBuild(sh, build.uniforms);
    sh.fragmentShader = sh.fragmentShader.replace('#include <color_fragment>', `diffuseColor.rgb *= mix(vec3(1.0), vColor.rgb, ${PAINT_SHADING.toFixed(2)});`);
  };
  const wheels = WHEEL_LAYOUT.map(() => {
    const pivot = new THREE.Group();
    const spin = new THREE.Group();
    pivot.add(spin);
    body.add(pivot);
    return { pivot, spin };
  });
  const model: CarModel = { group, body, wheels, paint, deco, livery: 'courier', root: null, file: null, template: null, want: null, leans: false, stage, respray: false, tyres: 0, rim: null, ram: false, ferry: false, build, dims: FALLBACK_DIMS };
  const start = activeVehicle().model ?? DEFAULT_MODEL;
  if (!loaded.get(start)) buildFallback(model);
  setVehicleModel(model, start);
  if (ULTRA && !stage) addRoadBlob(model, { rest: wheelR, lowest: WHEEL_TRAVEL.min, track: 2 * WHEEL_LAYOUT[0].x, base: 2 * WHEEL_Z }); // no sun shadow there
  return model;
}

// Shows `file` (models/vehicles/) on the model, loading it first if needed; a model that failed to load shows the
// placeholder sedan. Cosmetics move over to the new model's sockets.
export function setVehicleModel(model: CarModel, file: string) {
  model.want = file;
  const template = loaded.get(file) ?? (loaded.has(file) ? loaded.get(DEFAULT_MODEL) : undefined);
  if (template === undefined) void loadVehicleModel(file).then(() => model.want === file && setVehicleModel(model, file));
  else if (template && (model.file !== file || model.template !== template)) useModel(model, file, template);
}

const sharedMats = new WeakMap<THREE.Material, THREE.Material>();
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

const glassPairs = new WeakMap<THREE.Material, [THREE.Material, THREE.Material]>();
function glassPair(m: THREE.Material) {
  let p = glassPairs.get(m);
  if (!p) glassPairs.set(m, (p = twoSidedPair(m)));
  return p;
}

// Clones the GLB into the model: shared paint, transparent glass, unlit lenses, wheel nodes moved into the pivots.
function useModel(model: CarModel, file: string, template: THREE.Group) {
  const root = template.clone(true);
  let paintMap: THREE.Texture | null = null;
  const body = root.getObjectByName('body') as THREE.Mesh | undefined;
  const lods = body?.geometry && lodsOf(body.geometry);
  if (lods) {
    const g = body.geometry;
    const main = (!model.stage && ((LITE && lods.lite) || lods.chase)) || lods.full;
    const shadow = (!model.stage && lods.shadow) || main;
    body.onBeforeRender = () => g.setDrawRange(...main);
    body.onBeforeShadow = () => g.setDrawRange(...shadow);
  }
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    if (o.material.name === 'paint') paintMap ??= (o.material as THREE.MeshStandardMaterial).map;
    const m = swapMaterial(o.material, model.paint);
    o.castShadow = m.name !== 'glass' && !(lods?.shadow && !model.stage && IN_SHADOW_LOD.test(o.name));
    o.receiveShadow = true;
    if (m.name === 'glass') splitTwoSided(o, glassPair(m));
    else o.material = m;
  });
  // The paint texture holds panel colour and a mask on HD and v4 assets.
  // Recompile on model changes so the correct shader is used in the garage and on the road.
  if (model.paint.map !== paintMap) {
    model.paint.map = paintMap;
    // The HD models already have reflections baked into the glass and trim.
    model.paint.clearcoat = coatKey(paintMap) === 'mfh-coat-hd' ? 0 : .25;
    model.paint.needsUpdate = true;
  }
  model.leans = !root.getObjectByName('wheel_FR');
  let dims = measured.get(template);
  if (!dims) measured.set(template, (dims = measure(root, model.leans)));
  model.dims = dims;
  const passenger = root.getObjectByName('passenger');
  if (passenger) passenger.visible = false;

  // Physics puts each pivot at a hub of the sedan's wheel radius; a smaller wheel hangs lower in its spin group so
  // it still touches the ground. Wheel nodes carry their hub position and no rotation.
  model.wheels.forEach(({ pivot, spin }, i) => {
    spin.clear();
    const node = WHEEL_NODES[i].map((n) => root.getObjectByName(n)).find((n) => n);
    if (!node) return;
    node.removeFromParent();
    pivot.position.set(node.position.x, wheelR, node.position.z);
    spin.position.y = node.position.y - wheelR;
    node.position.set(0, 0, 0);
    spin.add(node);
  });
  fitTyres(model);

  const cosmetics: THREE.Object3D[] = [];
  model.body.traverse((o) => o.name.startsWith('cosmetic-') && cosmetics.push(o));
  if (model.root) model.body.remove(model.root);
  model.body.add(root);
  model.root = root;
  model.file = file;
  model.template = template;
  model.body.rotation.set(0, 0, 0);
  for (const c of cosmetics) socketOf(model, c.userData.socket).add(c);
  showLiveryParts(model);
}

export function setPaintDeco(model: CarModel, id: DecoId | null, file: string) {
  if (!!model.deco.id !== !!id) model.paint.needsUpdate = true;
  model.deco.id = id;
  if (id) setDeco(model.deco.uniforms, id, file);
}

export function setTyres(model: CarModel, level: number, rim: string | null = null) {
  if (model.tyres === level && model.rim === rim) return;
  model.tyres = level;
  model.rim = rim;
  fitTyres(model);
}

// The bought wheels in place of the GLB's, at their size and hub: wider, a little more of it outwards.
type StockWheel = { geometry: THREE.BufferGeometry; material: THREE.Material };
function fitTyres(model: CarModel) {
  if (!model.file) return; // the code-built car keeps its own
  model.wheels.forEach(({ spin }, i) => {
    const node = spin.children[0];
    if (!(node instanceof THREE.Mesh)) return;
    const stock: StockWheel = (node.userData.stock ??= { geometry: node.geometry, material: node.material });
    node.scale.set(1, 1, 1);
    node.position.set(0, 0, 0);
    node.rotation.set(0, 0, 0);
    if (!model.tyres && !model.rim) return void Object.assign(node, stock);
    if (!stock.geometry.boundingBox) stock.geometry.computeBoundingBox();
    const { min, max } = stock.geometry.boundingBox!;
    const half = (max.x - min.x) / 2;
    const wide = half * tyreWidth(model.tyres, model.file!);
    const side = model.leans ? 0 : Math.sign(WHEEL_LAYOUT[i].x);
    Object.assign(node, { geometry: partWheel(model.rim ?? model.tyres, model.leans), material: WHEEL_MAT });
    node.scale.set(wide, model.dims.wheelR[i], model.dims.wheelR[i]);
    node.position.x = (min.x + max.x) / 2 + side * (wide - half) * 0.5;
    if (side < 0) node.rotation.y = Math.PI; // outer face outwards
  });
}

const measured = new WeakMap<THREE.Group, ModelDims>(); // by template: every vertex is looked at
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
    if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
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
      for (let i = 0; i < (lodsOf(m.geometry)?.vertices ?? pos.count); i++) {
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
