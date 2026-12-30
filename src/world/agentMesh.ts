import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { gltfLoader } from '../gltf';
import { MeshBuilder } from '../meshBuilder';
import { swatchUV, worldMaterial, type Swatch } from '../palette';
import { QUALITY } from '../quality';

// Shared bits of the ambient agents: low-poly geometry in the world palette, one material, collision groups.
// Every agent kind is a single InstancedMesh, so the whole city costs a handful of draw calls.

// Membership bit 2: the player car collides with agents, the chase camera's shape-cast (bit 0 only) ignores them.
export const AGENT_GROUPS = 0x0004ffff;
// Solver groups: the player's body is bit 3, so a car it goes through with the ram can leave just that one out.
export const PLAYER_SOLID = 0x0008ffff;
export const SOLID = 0xffffffff;
export const GHOST = 0xfffffff7;

export const SEDAN = { L: 4.4, W: 1.8, halfL: 2.2, halfW: 0.92, halfH: 0.7 }; // collider halves (plan values)
export const DOLMUS = { L: 5.4, W: 2.0, halfL: 2.7, halfW: 1.0, halfH: 1.1 };
export const MOTO = { L: 2.2, W: 0.8, halfL: 1.1, halfW: 0.4, halfH: 0.8 };

const m = new THREE.Matrix4();

// Two builders: `fixed` parts keep their swatch, `paint` parts (swatch 'white') get tinted by the instance colour.
function agentGeometry(draw: (fixed: MeshBuilder, paint: MeshBuilder) => void): THREE.BufferGeometry {
  const fixed = new MeshBuilder();
  const paint = new MeshBuilder();
  draw(fixed, paint);
  const parts = [fixed.build(), paint.build()].map((g, i) => {
    const n = g.attributes.position.count;
    g.setAttribute('paint', new THREE.Float32BufferAttribute(new Float32Array(n).fill(i), 1));
    g.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(n * 3).fill(1), 3)); // GLB variants bake colour here
    return g;
  });
  return mergeGeometries(parts.filter((g) => g.attributes.position.count > 0))!;
}

// worldMaterial's look (palette texture, night glow on 'lamp' texels) times the vertex colour (the GLB variants'
// baked colour and AO; white on code-built geometry), with the instance colour applied only to vertices whose
// `paint` attribute is 1, so glass, tyres and lights keep their colour on a red car.
// Its emissiveIntensity must follow worldMaterial's (city.ts copies it each frame).
function createAgentMaterial(): THREE.MeshStandardMaterial {
  const mat = worldMaterial.clone();
  mat.vertexColors = true;
  mat.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float paint;').replace(
      '#include <color_vertex>',
      // Replaces three's color_vertex chunk (r186; vertexColors is on, no vertex alpha).
      `vColor = vec4( 1.0 );
vColor.rgb *= color;
#ifdef USE_INSTANCING_COLOR
  vColor.rgb *= mix( vec3( 1.0 ), instanceColor.rgb, paint );
#endif
#ifdef USE_BATCHING_COLOR
  vColor.rgb *= mix( vec3( 1.0 ), getBatchingColor( getIndirectIndex( gl_DrawID ) ).rgb, paint );
#endif`,
    );
  };
  return mat;
}

// One for everybody: the vehicles that share it are one draw (agentBatch).
let shared: THREE.MeshStandardMaterial | undefined;
export const agentMaterial = () => (shared ??= createAgentMaterial());

// GLB traffic variants (tools/models/pack_traffic.py). Colour comes from their baked COLOR_0 (greyscale on 'paint', the
// tinted body); of the other material names only 'lamp' matters, for the night glow. Vehicle pools spread their slots over the pool's variants (slot i -> variant i % n);
// until the models load, or if any fails, the pool draws the box geometry below.
const POOLS = { car: ['sedan', 'hatch', 'taxi', 'van'], dolmus: ['dolmus'], moto: ['moto'] } as const;
type Pool = keyof typeof POOLS;
type PoolGeometryData = { pool: Pool; lights: boolean };
// Indicator lamp centres per variant, left side (+X; the right mirrors it): front (null = none) and rear. Rear
// lamps sit ~0.1 m further out and higher than the front ones.
type Lamp = { x: number; y: number; z: number };
type LampPair = { front: Lamp | null; rear: Lamp };
const pair = (x: number, y: number, z: number): LampPair => ({ front: { x, y, z }, rear: { x: x + 0.1, y: y + 0.1, z: -z } });
const LAMPS: Record<string, LampPair> = {
  sedan: pair(0.645, 0.61, 2.18),
  hatch: pair(0.645, 0.61, 1.96),
  taxi: pair(0.645, 0.61, 2.18),
  van: pair(0.655, 0.65, 2.16),
  dolmus: pair(0.755, 0.75, 2.71),
  moto: { front: null, rear: { x: 0.29, y: 0.83, z: -1.08 } },
};
export const CAR_VARIANTS = POOLS.car;
export type CarVariant = (typeof CAR_VARIANTS)[number];
const slotVariant = (pool: Pool, slot: number) => POOLS[pool][slot % POOLS[pool].length];
export const trafficLamps = (pool: Pool, slot: number) => LAMPS[slotVariant(pool, slot)];
export const isTaxiSlot = (slot: number) => slotVariant('car', slot) === 'taxi';
const models = new Map<string, THREE.Object3D>();
const pending: VariantInstancedMesh[] = [];
let modelsReady = false; // all of them; after a failure some may still arrive
// The Node voice packer also imports this module. Only start the relative GLB requests in the game.
export const trafficModelsReady: Promise<void> = typeof document === 'undefined' ? Promise.resolve() : Promise.all(
  Object.values(POOLS).flat().map((name) =>
    gltfLoader.loadAsync(`${import.meta.env.BASE_URL}models/traffic/${name}.glb`).then((g) => models.set(name, g.scene)),
  ),
).then(
  () => {
    modelsReady = true;
    pending.splice(0).forEach((m) => m.attachVariants());
  },
  (err) => {
    console.warn('traffic models failed to load; keeping box cars', err);
  },
);

const variantCache = new Map<string, THREE.BufferGeometry>();
// One geometry in the agent format (position, normal, palette uv, paint flag) from a variant's GLB: the full car or one
// of its LOD nodes.
function variantGeometry(name: string, lod: number, lights: boolean): THREE.BufferGeometry {
  const key = `${name}:${lod}:${lights}`;
  let geo = variantCache.get(key);
  if (geo) return geo;
  const root = models.get(name)!.getObjectByName(lod ? `${name}_lod${lod}` : name)!;
  root.updateMatrixWorld(true);
  const parts: THREE.BufferGeometry[] = [];
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const matName = (o.material as THREE.Material).name;
    const isPaint = matName === 'paint';
    // Headlight lenses keep the 'lamp' texel (it glows at night) and drop their vertex colour so the lens colour
    // isn't applied twice; everything else samples white and shows its baked colour.
    const glows = matName === 'lamp' && lights;
    const swatch: Swatch = glows ? 'lamp' : 'white';
    const src = o.geometry.clone().applyMatrix4(o.matrixWorld);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', src.attributes.position);
    g.setAttribute('normal', src.attributes.normal);
    g.setIndex(src.index);
    const n = src.attributes.position.count;
    const color = new Float32Array(n * 3).fill(1);
    const baked = src.attributes.color;
    if (baked && !glows) for (let i = 0; i < n; i++) color.set([baked.getX(i), baked.getY(i), baked.getZ(i)], i * 3);
    g.setAttribute('color', new THREE.BufferAttribute(color, 3));
    const [u, v] = swatchUV(swatch);
    const uv = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) uv.set([u, v], i * 2);
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    g.setAttribute('paint', new THREE.Float32BufferAttribute(new Float32Array(n).fill(isPaint ? 1 : 0), 1));
    parts.push(g);
  });
  geo = mergeGeometries(parts)!;
  variantCache.set(key, geo);
  return geo;
}

const tmpMatrix = new THREE.Matrix4();
const tmpColor = new THREE.Color();

// Every vehicle pool (traffic cars, dolmuşes, motos, parked cars) that shares a material and shadow setting draws
// from one BatchedMesh: one multi-draw for the main pass and one for the shadow pass, instead of a draw per
// variant per pool (~30 draws, each ~20 µs of CPU in three + the browser).
type AgentBatch = { mesh: VehicleBatch; geoIds: Map<THREE.BufferGeometry, number>; maxVerts: number; maxIndex: number };
const agentBatches = new Map<string, AgentBatch>();
const LOD_DIST = [26, 90]; // m from the camera to each coarser version: its error is under a pixel from there on
const SHADOW_LOD = 1;

// BatchedMesh whose list of drawn instances goes to the GPU only when it changed: three uploads it on every draw.
export class CrowdBatch extends THREE.BatchedMesh {
  private listed = new Uint32Array(0); // what the GPU has: count, then the ids
  private holds: THREE.Texture | null = null; // in this texture

  override onBeforeRender(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.Camera, geometry: THREE.BufferGeometry, material: THREE.Material, group: THREE.Group) {
    const own = this as unknown as { _indirectTexture: THREE.DataTexture; _multiDrawCount: number };
    const tex = own._indirectTexture;
    const { version } = tex;
    const sourceVersion = tex.source.version;
    super.onBeforeRender(renderer, scene, camera, geometry, material, group);
    if (tex.version === version) return;
    let same = this.holds === tex;
    if (!same) {
      this.holds = tex; // resizing the batch makes a new one
      this.listed = new Uint32Array(this.maxInstanceCount + 1);
    }
    const ids = tex.image.data as unknown as Uint32Array;
    const n = own._multiDrawCount;
    if (this.listed[0] !== n) same = false;
    this.listed[0] = n;
    for (let i = 0; i < n; i++) {
      if (this.listed[i + 1] !== ids[i]) same = false;
      this.listed[i + 1] = ids[i];
    }
    if (!same) return;
    tex.version = version;
    tex.source.version = sourceVersion;
  }
}

// Draws only the vehicles in view, each at the detail its distance needs.
class VehicleBatch extends CrowdBatch {
  private readonly slots: { id: number; lods: number[]; matrices: THREE.InstancedBufferAttribute; at: number }[] = [];

  addSlot(lods: number[], source: THREE.InstancedMesh, slot: number): number {
    const id = this.addInstance(lods[0]);
    this.slots.push({ id, lods, matrices: source.instanceMatrix, at: slot * 16 + 12 });
    return id;
  }

  override onBeforeRender(renderer: THREE.WebGLRenderer, scene: THREE.Scene, camera: THREE.Camera, geometry: THREE.BufferGeometry, material: THREE.Material, group: THREE.Group) {
    const eye = camera.matrixWorld.elements;
    const shadow = scene === null; // how BatchedMesh.onBeforeShadow calls it
    for (const { id, lods, matrices, at } of this.slots) {
      const m = matrices.array;
      const d2 = (m[at] - eye[12]) ** 2 + (m[at + 1] - eye[13]) ** 2 + (m[at + 2] - eye[14]) ** 2;
      const lod = shadow ? SHADOW_LOD : d2 < LOD_DIST[0] ** 2 ? 0 : d2 < LOD_DIST[1] ** 2 ? 1 : 2;
      if (this.getGeometryIdAt(id) !== lods[lod]) this.setGeometryIdAt(id, lods[lod]);
    }
    super.onBeforeRender(renderer, scene, camera, geometry, material, group);
  }
}
// Shadow pass: three's one shared depth material flips between its batched and plain program (a program lookup,
// getParameters + cache key) every time the pass goes from a plain caster (the player car) to a BatchedMesh and
// back. Batched casters get their own copy of it (main.ts gives the city batches the same one).
export const batchedDepth = new THREE.MeshDepthMaterial();

function agentBatch(mat: THREE.Material, castShadow: boolean, host: THREE.Object3D): AgentBatch {
  const key = `${mat.uuid}:${castShadow}`;
  let b = agentBatches.get(key);
  if (!b) {
    const mesh = new VehicleBatch(1, 1, 1, mat);
    mesh.frustumCulled = false; // instances roam the map; each one is culled on its own
    mesh.sortObjects = false; // opaque
    mesh.castShadow = castShadow;
    mesh.customDepthMaterial = batchedDepth;
    mesh.receiveShadow = true;
    host.add(mesh); // pool hosts sit at the scene root with identity transforms
    agentBatches.set(key, (b = { mesh, geoIds: new Map(), maxVerts: 1, maxIndex: 1 }));
  }
  return b;
}

function batchGeometry(b: AgentBatch, geo: THREE.BufferGeometry): number {
  let id = b.geoIds.get(geo);
  if (id !== undefined) return id;
  const verts = geo.attributes.position.count;
  const index = geo.index!.count;
  if (verts > b.mesh.unusedVertexCount || index > b.mesh.unusedIndexCount) {
    b.maxVerts += Math.max(0, verts - b.mesh.unusedVertexCount);
    b.maxIndex += Math.max(0, index - b.mesh.unusedIndexCount);
    b.mesh.setGeometrySize(b.maxVerts, b.maxIndex);
  }
  id = b.mesh.addGeometry(geo);
  b.geoIds.set(geo, id);
  return id;
}

// Keeps the single-InstancedMesh API traffic.ts/parked.ts use, but routes each slot to an instance of the shared
// agent BatchedMesh (variant i % n). The parent stays the record of every slot so the batch can be filled whenever
// the models arrive; once it is, the parent itself stops drawing (layers off; its children still render).
class VariantInstancedMesh extends THREE.InstancedMesh<THREE.BufferGeometry, THREE.Material> {
  private batch?: VehicleBatch; // unset while the parent itself draws the box fallback
  private ids?: Int32Array; // slot -> batch instance

  constructor(
    geo: THREE.BufferGeometry,
    mat: THREE.Material,
    count: number,
    private readonly data: PoolGeometryData,
  ) {
    super(geo, mat, count);
  }

  attachVariants() {
    const names = POOLS[this.data.pool];
    const slots = this.instanceMatrix.count;
    const b = agentBatch(this.material, this.castShadow, this);
    const lods = names.map((name) => [0, 1, 2].map((lod) => batchGeometry(b, variantGeometry(name, lod, this.data.lights))));
    const mesh = b.mesh;
    const need = mesh.instanceCount + slots;
    if (need > mesh.maxInstanceCount) mesh.setInstanceCount(need);
    const ids = new Int32Array(slots);
    for (let i = 0; i < slots; i++) {
      ids[i] = mesh.addSlot(lods[i % names.length], this, i);
      this.getMatrixAt(i, tmpMatrix);
      mesh.setMatrixAt(ids[i], tmpMatrix);
      mesh.setVisibleAt(ids[i], shown(tmpMatrix));
      if (this.instanceColor) mesh.setColorAt(ids[i], (this.getColorAt(i, tmpColor), tmpColor));
    }
    this.batch = mesh;
    this.ids = ids;
    this.count = 0; // the box fallback stops drawing; the batch takes over
    this.layers.disableAll(); // and skips the parent's (empty) draw: setProgram alone costs ~20 µs per pass
  }

  setMatrixAt(i: number, m: THREE.Matrix4) {
    super.setMatrixAt(i, m);
    if (!this.batch) return this;
    const id = this.ids![i];
    this.batch.setMatrixAt(id, m);
    this.batch.setVisibleAt(id, shown(m));
    return this;
  }

  setColorAt(i: number, c: THREE.Color) {
    super.setColorAt(i, c);
    if (this.batch) this.batch.setColorAt(this.ids![i], c);
    return this;
  }
}

// Callers hide a slot with a zero-scale matrix; a rotation never has a zero column.
const shown = (m: THREE.Matrix4) => m.elements[0] !== 0 || m.elements[1] !== 0 || m.elements[2] !== 0;

export function createInstanced(geo: THREE.BufferGeometry, mat: THREE.Material, count: number, shadows: boolean): THREE.InstancedMesh {
  const data = geo.userData.pool as PoolGeometryData | undefined;
  const slots = Math.max(count, 1);
  const mesh = data ? new VariantInstancedMesh(geo, mat, slots, data) : new THREE.InstancedMesh(geo, mat, slots);
  mesh.count = count;
  // Instances move all over the map; bounds would be stale and culling saves nothing at this scale.
  mesh.frustumCulled = false;
  mesh.castShadow = shadows && QUALITY.agentShadows;
  mesh.receiveShadow = true;
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  if (mesh instanceof VariantInstancedMesh) {
    if (modelsReady) mesh.attachVariants();
    else pending.push(mesh);
  }
  return mesh;
}

function poolGeometry(geo: THREE.BufferGeometry, data: PoolGeometryData): THREE.BufferGeometry {
  geo.userData.pool = data;
  return geo;
}

const wheels = (b: MeshBuilder, halfW: number, z: number[], r: number) => {
  for (const x of [-halfW + 0.12, halfW - 0.12]) for (const zz of z) b.boxWorld(x - 0.13, x + 0.13, 0, 2 * r, zz - r, zz + r, 'metal');
};

// Sedan facing +Z, origin on the ground under its centre. `lights`: headlight lenses glow at night (traffic);
// parked cars get plain white lenses.
export function sedanGeometry(lights: boolean): THREE.BufferGeometry {
  const { L, W } = SEDAN;
  const [hl, hw] = [L / 2, W / 2];
  return poolGeometry(agentGeometry((f, p) => {
    wheels(f, hw, [-1.35, 1.35], 0.33);
    p.boxWorld(-hw, hw, 0.3, 0.86, -hl, hl, 'white'); // lower body
    p.boxWorld(-hw + 0.04, hw - 0.04, 0.86, 0.95, -1.2, 0.95, 'white'); // waist under the glass
    f.boxWorld(-hw + 0.1, hw - 0.1, 0.95, 1.32, -1.15, 0.85, 'glass');
    p.boxWorld(-hw + 0.14, hw - 0.14, 1.32, 1.42, -1.05, 0.75, 'white'); // roof
    f.boxWorld(-hw - 0.02, hw + 0.02, 0.28, 0.42, hl - 0.05, hl + 0.06, 'metal'); // bumpers
    f.boxWorld(-hw - 0.02, hw + 0.02, 0.28, 0.42, -hl - 0.06, -hl + 0.05, 'metal');
    for (const x of [-hw + 0.3, hw - 0.3]) {
      f.boxWorld(x - 0.2, x + 0.2, 0.58, 0.72, hl - 0.02, hl + 0.03, lights ? 'lamp' : 'white');
      f.boxWorld(x - 0.2, x + 0.2, 0.62, 0.74, -hl - 0.03, -hl + 0.02, 'red');
    }
  }), { pool: 'car', lights });
}

// Yellow Istanbul dolmuş (minibus), 5.4 m, facing +Z.
export function dolmusGeometry(): THREE.BufferGeometry {
  const { L, W } = DOLMUS;
  const [hl, hw] = [L / 2, W / 2];
  return poolGeometry(agentGeometry((f) => {
    wheels(f, hw, [-1.75, 1.8], 0.36);
    f.boxWorld(-hw, hw, 0.35, 1.3, -hl, hl - 0.75, 'yellow'); // body
    f.boxWorld(-hw + 0.05, hw - 0.05, 0.35, 1.1, hl - 0.75, hl, 'yellow'); // nose
    f.boxWorld(-hw + 0.08, hw - 0.08, 1.1, 1.85, hl - 1.15, hl - 0.6, 'glass'); // windscreen
    f.boxWorld(-hw - 0.01, hw + 0.01, 1.3, 1.9, -hl + 0.15, hl - 1.15, 'glass'); // side windows
    f.boxWorld(-hw, hw, 1.9, 2.25, -hl, hl - 0.6, 'yellow'); // roof
    f.boxWorld(-hw - 0.02, hw + 0.02, 1.0, 1.12, -hl, hl - 0.75, 'blue'); // stripe
    f.boxWorld(-0.45, 0.45, 2.25, 2.5, 0.4, 0.6, 'white'); // roof board
    f.boxWorld(-hw - 0.02, hw + 0.02, 0.3, 0.45, hl - 0.05, hl + 0.06, 'metal');
    f.boxWorld(-hw - 0.02, hw + 0.02, 0.3, 0.45, -hl - 0.06, -hl + 0.05, 'metal');
    for (const x of [-hw + 0.32, hw - 0.32]) {
      f.boxWorld(x - 0.2, x + 0.2, 0.7, 0.86, hl - 0.02, hl + 0.03, 'lamp');
      f.boxWorld(x - 0.12, x + 0.12, 0.7, 1.0, -hl - 0.03, -hl + 0.02, 'red');
    }
  }), { pool: 'dolmus', lights: true });
}

// Courier moto facing +Z with its rider's box; shows only if moto.glb fails to load.
export function motoGeometry(): THREE.BufferGeometry {
  return poolGeometry(agentGeometry((f, p) => {
    for (const z of [-0.65, 0.65]) f.boxWorld(-0.06, 0.06, 0, 0.6, z - 0.3, z + 0.3, 'metal');
    p.boxWorld(-0.2, 0.2, 0.4, 0.95, -0.7, 0.75, 'white'); // body
    f.boxWorld(-0.25, 0.25, 0.95, 1.4, -1.05, -0.5, 'red'); // delivery box
    f.boxWorld(-0.35, 0.35, 1.1, 1.15, 0.45, 0.55, 'metal'); // handlebar
  }), { pool: 'moto', lights: true });
}

// Pigeon facing +Z, feet at y = 0. Wings angle up from the back, so scaling the instance's X folds them
// (flapping) without a separate wing mesh.
export function pigeonGeometry(): THREE.BufferGeometry {
  return agentGeometry((f) => {
    f.boxWorld(-0.09, 0.09, 0.05, 0.19, -0.15, 0.13, 'roof');
    f.boxWorld(-0.05, 0.05, 0.17, 0.27, 0.1, 0.2, 'plinth');
    f.boxWorld(-0.015, 0.015, 0.2, 0.22, 0.2, 0.24, 'okra'); // beak
    f.boxWorld(-0.04, 0.04, 0.12, 0.15, -0.25, -0.14, 'plinth'); // tail
    for (const s of [-1, 1]) {
      m.makeRotationZ(s * 0.5).premultiply(new THREE.Matrix4().makeTranslation(s * 0.19, 0.22, -0.02));
      f.box(m, 0.22, 0.012, 0.2, 'griMavi');
    }
  });
}
