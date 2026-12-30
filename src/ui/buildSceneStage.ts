// The place a cutscene of the scrap car plays in: the baked set, light on the car that matches it, the car itself, the
// shadow under it and a picture of the room for its lacquer.
import * as THREE from 'three';
import { EYE, dressBuild, loadBuildLook } from '../buildLook';
import { loadProps } from '../buildProps';
import { createCarModel, loadVehicleModel, setAttachment, vehicleModelLoaded, type CarModel } from '../carModel';
import { gltfLoader } from '../gltf';
import { BUILD_STEPS, type BuildState } from '../game/builds';
import { dressModel, type Look } from '../game/garageLook';
import { VEHICLES } from '../game/vehicles';
import { freeImage } from '../net/files';
import { MOBILE } from '../quality';
import { Particles, groundShadow, type GroundShadow } from './buildSceneFx';
import { setUrl, type SetId } from './buildSceneFiles';
import { BOTH_SIDES, oilDrum } from './buildSceneProps';
import { trimStage } from './garageStage';

// ---------- the set ----------
/** A box of the set that rattles: what is in it is one mesh with the rest, so its vertices do. */
export interface Rattle { min: THREE.Vector3; max: THREE.Vector3; amount: number } // m
const BOXES = 2;

const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
// The engine on the shop's crane with its chain (build_sets_shop.py hoist), and the end of the jib.
const HOISTED = [v(3.5, 0.3, -3.86), v(4.33, 1.345, -2.7), v(3.92, 1.97, -3.15)] as const;

export interface BuiltSet {
  root: THREE.Group;
  node(name: string): THREE.Object3D;
  /** 1 as baked; the lamps' share of the light, or a tint. */
  dim(color: THREE.ColorRepresentation, k: number): void;
  opacity(name: string, k: number): void;
  /** Takes away what stands in this box, by drawing it together in one point. */
  take(low: THREE.Vector3, high: THREE.Vector3, into: THREE.Vector3): void;
  rattles: Rattle[];
  time: { value: number };
  dispose(): void;
}

async function loadSet(id: SetId): Promise<BuiltSet> {
  const { scene } = await gltfLoader.loadAsync(setUrl(id));
  const time = { value: 0 };
  const rattles: Rattle[] = Array.from({ length: BOXES }, () => ({ min: new THREE.Vector3(), max: new THREE.Vector3(), amount: 0 }));
  const shake = { value: rattles.map(() => 0) };
  const [low, high] = [{ value: rattles.map((r) => r.min) }, { value: rattles.map((r) => r.max) }];
  const gone = { value: [v(0, 0, 0), v(-1, 0, 0), v(0, 0, 0)] };
  const made = new Map<THREE.Material, THREE.MeshBasicMaterial>();
  const solid: THREE.MeshBasicMaterial[] = [];
  const own = (m: THREE.MeshBasicMaterial, node: string) => {
    const key = made.get(m);
    const light = /rays|daylight/.test(node);
    if (key && !light) return key;
    const n = m.clone(); // the GLB's own go to dispose() with their textures
    n.toneMapped = false; // the bake is what the screen shows
    if (light) Object.assign(n, { transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, ...BOTH_SIDES });
    else {
      n.onBeforeCompile = (sh) => {
        Object.assign(sh.uniforms, { time, shake, low, high, gone });
        sh.vertexShader = `uniform float time; uniform float shake[${BOXES}]; uniform vec3 low[${BOXES}]; uniform vec3 high[${BOXES}]; uniform vec3 gone[3];\n` + sh.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
          for (int i = 0; i < ${BOXES}; i++) {
            vec3 within = step(low[i], position) * step(position, high[i]);
            float phase = time * 71. + position.x * 5. + position.z * 7.;
            transformed += within.x * within.y * within.z * shake[i] * vec3(sin(phase), abs(sin(phase * .83)), sin(phase * 1.21));
          }
          vec3 taken = step(gone[0], position) * step(position, gone[1]);
          transformed = mix(transformed, gone[2], taken.x * taken.y * taken.z);`);
      };
      n.customProgramCacheKey = () => 'build-set';
      if (n.map) n.map.anisotropy = 4;
      solid.push(n);
    }
    if (!key) made.set(m, n);
    return n;
  };
  scene.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    o.material = own(o.material, o.name);
    o.matrixAutoUpdate = true;
    if (/rays|daylight/.test(o.name)) o.renderOrder = 5;
  });
  const maps = new Set<THREE.Texture>();
  for (const m of made.keys()) {
    const { map } = m as THREE.MeshBasicMaterial;
    if (map) maps.add(map);
  }
  return {
    root: scene, rattles, time,
    node: (name) => scene.getObjectByName(name) ?? new THREE.Object3D(),
    dim: (color, k) => solid.forEach((m) => m.color.set(color).multiplyScalar(k)),
    opacity(name, k) {
      const o = scene.getObjectByName(name);
      if (!(o instanceof THREE.Mesh)) return;
      o.visible = k > 0.003;
      (o.material as THREE.MeshBasicMaterial).opacity = k;
    },
    take: (...box) => box.forEach((p, i) => gone.value[i].copy(p)),
    dispose() {
      scene.traverse((o) => o instanceof THREE.Mesh && (o.geometry.dispose(), (o.material as THREE.Material).dispose()));
      for (const m of made.keys()) m.dispose();
      for (const t of maps) {
        t.dispose();
        freeImage(t.image);
      }
    },
  };
}

// ---------- the light on what moves ----------
// As many lights of each kind as on the garage's stage (garageStage.ts): the car's programs are the same then.
export interface Lights { hemi: THREE.HemisphereLight; key: THREE.DirectionalLight; rim: THREE.DirectionalLight; lamp: THREE.DirectionalLight }
type Rig = { sky: number; ground: number; hemi: number; key: [number, number, THREE.Vector3]; rim: [number, number, THREE.Vector3]; lamp: [number, number, THREE.Vector3]; env: number; room: THREE.Vector3 };
export const SUN = v(-0.955, 0.344, 0.295).normalize(); // build_sets_yard.py
const RIGS: Record<SetId, Rig> = {
  // Golden hour: a low sun from the left, a wide pale sky, warm dust from below.
  yard: { sky: 0xd9c9cc, ground: 0x8a6440, hemi: 0.95, key: [0xffb066, 6.2, SUN.clone()], rim: [0xffa968, 0.9, v(-0.6, 0.35, -0.8)], lamp: [0xcdb9c4, 0.35, v(0.5, 0.6, 0.8)], env: 0.26, room: v(9, 12, 11) },
  // Two neon tubes over the bay, the window's daylight from the left behind.
  shop: { sky: 0xffeed6, ground: 0x5a4636, hemi: 0.8, key: [0xfff0da, 2.05, v(0.25, 1, 0.35)], rim: [0xffdca8, 1.0, v(-0.9, 0.5, -0.45)], lamp: [0xffc890, 0.7, v(0.7, 0.35, 0.8)], env: 0.34, room: v(4.5, 4.3, 6) },
};
const FAR = 9; // m, from the car to a light
const SHADOW_HALF = 3.6;

function lights(rig: Rig, scene: THREE.Scene): Lights {
  const hemi = new THREE.HemisphereLight(rig.sky, rig.ground, rig.hemi);
  const sun = ([color, power, from]: [number, number, THREE.Vector3]) => {
    const l = new THREE.DirectionalLight(color, power);
    l.position.copy(from).normalize().multiplyScalar(FAR);
    return l;
  };
  const [key, rim, lamp] = [sun(rig.key), sun(rig.rim), sun(rig.lamp)];
  if (!MOBILE) { // the car's shadow on itself: the ground has its own (groundShadow)
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    key.shadow.radius = 4;
    key.shadow.bias = -0.0005;
    key.shadow.normalBias = 0.02;
    Object.assign(key.shadow.camera, { left: -SHADOW_HALF, right: SHADOW_HALF, top: SHADOW_HALF, bottom: -SHADOW_HALF, near: 1, far: 20 });
  }
  scene.add(hemi, key, rim, lamp);
  return { hemi, key, rim, lamp };
}

// ---------- all of it ----------
export interface World {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  set: BuiltSet;
  car: CarModel;
  cast: THREE.Group; // what throws a shadow: the car and the things around it
  lights: Lights;
  fx: Particles;
  shadow: GroundShadow;
  mirror(): void; // a fresh picture of the room for the lacquer
  room(k: number): void; // how bright that picture is
  own: THREE.Object3D[]; // geometry made for the scene
  loose: THREE.Material[]; // and materials
  dispose(): void;
}

/** The look a scene dresses its car with: stock but for what the track has put on it. */
export const scrapLook = (car: BuildState): Look =>
  car.done < 7
    ? { build: car }
    : { paint: null, rim: null, front: 'front_kocbasi', mirror: null, sticker: null, roof: null, horn: 'horn_vapur', parts: { engine: 0, tyres: 0, body: 0 }, build: null };

// The set, with everything else a scene stands on ready too. What comes in after the scene has ended is put away again: a set
// alone is 64 MB on desktop, and the one file that never came may have the rest wait for minutes.
async function loadAll(id: SetId, start: BuildState, over: AbortSignal): Promise<BuiltSet> {
  const file = VEHICLES[start.vehicle].model!;
  const set = loadSet(id);
  const drop = () => void set.then((s) => s.dispose(), () => {});
  over.addEventListener('abort', drop);
  const shared = [loadVehicleModel(file), loadBuildLook(start)].map(async (p) => {
    try {
      await p;
    } finally {
      if (over.aborted) trimStage();
    }
  });
  try {
    await Promise.all([set, loadProps(), ...shared]);
    if (!vehicleModelLoaded(file)) throw new Error(`no ${file}`);
    over.throwIfAborted();
    return await set;
  } catch (err) {
    if (!over.aborted) drop();
    throw err;
  } finally {
    over.removeEventListener('abort', drop);
  }
}

export async function buildWorld(renderer: THREE.WebGLRenderer, environment: THREE.Texture, id: SetId, start: BuildState, over: AbortSignal): Promise<World> {
  const vehicle = VEHICLES[start.vehicle];
  const set = await loadAll(id, start, over);
  const rig = RIGS[id];
  const scene = new THREE.Scene();
  scene.environment = environment;
  scene.environmentIntensity = rig.env;
  scene.add(set.root);
  for (const node of ['daylight', 'door_rays']) set.opacity(node, 0); // with an open door only
  const lit = lights(rig, scene);
  const cast = new THREE.Group();
  scene.add(cast);
  const car = createCarModel(true);
  cast.add(car.group);
  dressModel(car, vehicle, scrapLook(start));
  car.paint.color.set(start.color);
  const fx = new Particles();
  scene.add(fx.mesh);
  const yard = id === 'yard';
  const shadow = groundShadow(yard ? 5.2 : 4.2, yard ? 0.62 : 0.8, yard ? SUN : undefined, yard ? 0.6 : 0);
  scene.add(shadow.sheet);
  const camera = new THREE.PerspectiveCamera(42, 1, 0.08, 400);

  const cube = new THREE.WebGLCubeRenderTarget(MOBILE ? 64 : 128, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const eye = new THREE.CubeCamera(0.1, 400, cube);
  eye.position.set(0, EYE, 0);
  scene.add(eye);
  car.build.uniforms.roomMap.value = cube.texture;
  car.build.uniforms.roomSize.value.copy(rig.room);
  const own: THREE.Object3D[] = [];
  const loose: THREE.Material[] = [];
  if (!yard && start.done >= BUILD_STEPS.indexOf('engine')) { // in the car, or on its way there
    set.take(...HOISTED);
    const drum = oilDrum(); // before the shadow that is baked into the pillar behind it
    drum.position.set(3.93, 0, -3.13);
    scene.add(drum);
    own.push(drum);
  }
  return {
    scene, camera, set, car, cast, lights: lit, fx, shadow, own, loose,
    mirror() {
      cast.visible = fx.mesh.visible = shadow.sheet.visible = false;
      eye.update(renderer, scene);
      cast.visible = fx.mesh.visible = shadow.sheet.visible = true;
    },
    room: (k) => void (car.build.uniforms.buildLamps.value.w = k),
    dispose() {
      dressBuild(car, car.file ?? '', null); // lets go of the rust
      setAttachment(car, 'front', 'body', null);
      car.paint.dispose();
      lit.key.shadow.map?.dispose();
      for (const o of own) o.traverse((m) => m instanceof THREE.Mesh && !m.userData.shared && m.geometry.dispose());
      for (const m of loose) m.dispose();
      cube.dispose();
      shadow.dispose();
      fx.dispose();
      set.dispose();
      scene.clear();
    },
  };
}
