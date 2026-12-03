import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshBuilder } from '../meshBuilder';
import { PALETTE, swatchUV, worldMaterial, type Swatch } from '../palette';
import { QUALITY } from '../quality';

// Shared bits of the ambient agents: low-poly geometry in the world palette, one material, collision groups.
// Every agent kind is a single InstancedMesh, so the whole city costs a handful of draw calls.

// Membership bit 2: the player car collides with agents, the chase camera's shape-cast (bit 0 only) ignores them.
export const AGENT_GROUPS = 0x0004ffff;

export const SEDAN = { L: 4.4, W: 1.8, halfL: 2.2, halfW: 0.92, halfH: 0.7 }; // collider halves (plan values)
export const DOLMUS = { L: 5.4, W: 2.0, halfL: 2.7, halfW: 1.0, halfH: 1.1 };

const m = new THREE.Matrix4();

// Two builders: `fixed` parts keep their swatch, `paint` parts (swatch 'white') get tinted by the instance colour.
function agentGeometry(draw: (fixed: MeshBuilder, paint: MeshBuilder) => void): THREE.BufferGeometry {
  const fixed = new MeshBuilder();
  const paint = new MeshBuilder();
  draw(fixed, paint);
  const parts = [fixed.build(), paint.build()].map((g, i) => {
    g.setAttribute('paint', new THREE.Float32BufferAttribute(new Float32Array(g.attributes.position.count).fill(i), 1));
    return g;
  });
  return mergeGeometries(parts.filter((g) => g.attributes.position.count > 0))!;
}

// worldMaterial's look (palette texture, night glow on 'lamp' texels) with the instance colour applied only to
// vertices whose `paint` attribute is 1, so glass, tyres and lights keep their colour on a red car.
// Its emissiveIntensity must follow worldMaterial's (city.ts copies it each frame).
export function createAgentMaterial(): THREE.MeshStandardMaterial {
  const mat = worldMaterial.clone();
  mat.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float paint;').replace(
      '#include <color_vertex>',
      // Replaces three's color_vertex chunk (r186; agents use no vertex colours or batching).
      `#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
  vColor = vec4( 1.0 );
#endif
#ifdef USE_INSTANCING_COLOR
  vColor.rgb *= mix( vec3( 1.0 ), instanceColor.rgb, paint );
#endif`,
    );
  };
  return mat;
}

// GLB car variants (assets/raw/car/build_traffic.py). Their material names are palette swatches, plus 'paint'
// for the tinted body. Vehicle pools spread their slots over the pool's variants (slot i -> variant i % n);
// until the models load, or if any fails, the pool draws the box geometry below.
const POOLS = { car: ['sedan', 'hatch', 'taxi', 'van'], dolmus: ['dolmus'] } as const;
type Pool = keyof typeof POOLS;
type PoolGeometryData = { pool: Pool; lights: boolean };
// Signal lamp corners per variant (build_traffic.py `ends`): x = outer lamp centre, y = lamp centre, z = lens face.
const LAMPS: Record<string, { x: number; y: number; z: number }> = {
  sedan: { x: 0.63, y: 0.65, z: 2.18 },
  hatch: { x: 0.6, y: 0.65, z: 1.95 },
  taxi: { x: 0.63, y: 0.65, z: 2.18 },
  van: { x: 0.64, y: 0.67, z: 2.15 },
  dolmus: { x: 0.74, y: 0.81, z: 2.7 },
};
const slotVariant = (pool: Pool, slot: number) => POOLS[pool][slot % POOLS[pool].length];
export const trafficLamps = (pool: Pool, slot: number) => LAMPS[slotVariant(pool, slot)];
export const isTaxiSlot = (slot: number) => slotVariant('car', slot) === 'taxi';
const models = new Map<string, THREE.Object3D>();
const pending: VariantInstancedMesh[] = [];
export const trafficModelsReady: Promise<void> = Promise.all(
  [...POOLS.car, ...POOLS.dolmus].map((name) =>
    new GLTFLoader().loadAsync(`${import.meta.env.BASE_URL}models/traffic/${name}.glb`).then((g) => models.set(name, g.scene)),
  ),
).then(
  () => pending.splice(0).forEach((m) => m.attachVariants()),
  (err) => {
    models.clear();
    console.warn('traffic models failed to load; keeping box cars', err);
  },
);

const variantCache = new Map<string, THREE.BufferGeometry>();
// One geometry in the agent format (position, normal, palette uv, paint flag) from a variant's GLB.
function variantGeometry(name: string, lights: boolean): THREE.BufferGeometry {
  const key = `${name}:${lights}`;
  let geo = variantCache.get(key);
  if (geo) return geo;
  const root = models.get(name)!;
  root.updateMatrixWorld(true);
  const parts: THREE.BufferGeometry[] = [];
  root.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const matName = (o.material as THREE.Material).name;
    const isPaint = matName === 'paint';
    let swatch = (isPaint ? 'white' : matName) as Swatch;
    if (!(swatch in PALETTE)) swatch = 'metal';
    if (swatch === 'lamp' && !lights) swatch = 'white';
    const src = o.geometry.clone().applyMatrix4(o.matrixWorld);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', src.attributes.position);
    g.setAttribute('normal', src.attributes.normal);
    g.setIndex(src.index);
    const n = src.attributes.position.count;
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

const hiddenMatrix = new THREE.Matrix4().makeScale(0, 0, 0);
const tmpMatrix = new THREE.Matrix4();
const tmpColor = new THREE.Color();

// Keeps the single-InstancedMesh API traffic.ts/parked.ts use, but routes each slot to a child InstancedMesh
// per variant. The parent stays the record of every slot so the children can be filled whenever they arrive.
class VariantInstancedMesh extends THREE.InstancedMesh<THREE.BufferGeometry, THREE.Material> {
  private variants?: THREE.InstancedMesh[]; // unset while the parent itself draws the box fallback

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
    const n = names.length;
    const slots = this.instanceMatrix.count;
    this.variants = names.map((name, v) => {
      const mesh = new THREE.InstancedMesh(variantGeometry(name, this.data.lights), this.material, Math.ceil(slots / n));
      mesh.frustumCulled = false;
      mesh.castShadow = this.castShadow;
      mesh.receiveShadow = true;
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      for (let k = 0; k < mesh.count; k++) {
        const i = k * n + v;
        mesh.setMatrixAt(k, i < slots ? (this.getMatrixAt(i, tmpMatrix), tmpMatrix) : hiddenMatrix);
        if (this.instanceColor && i < slots) mesh.setColorAt(k, (this.getColorAt(i, tmpColor), tmpColor));
      }
      this.add(mesh);
      return mesh;
    });
    this.count = 0; // the box fallback stops drawing; the children take over
  }

  setMatrixAt(i: number, m: THREE.Matrix4) {
    super.setMatrixAt(i, m);
    const v = this.variants;
    if (!v) return this;
    const mesh = v[i % v.length];
    mesh.setMatrixAt(Math.floor(i / v.length), m);
    mesh.instanceMatrix.needsUpdate = true;
    return this;
  }

  setColorAt(i: number, c: THREE.Color) {
    super.setColorAt(i, c);
    const v = this.variants;
    if (!v) return this;
    const mesh = v[i % v.length];
    mesh.setColorAt(Math.floor(i / v.length), c);
    mesh.instanceColor!.needsUpdate = true;
    return this;
  }
}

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
    if (models.size) mesh.attachVariants();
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

// Pedestrian body (legs + torso + arms) facing +Z, feet at y = 0. Shirt and arms are paint.
export const PED_NECK = 1.42;
export function pedBodyGeometry(): THREE.BufferGeometry {
  return agentGeometry((f, p) => {
    for (const x of [-0.1, 0.1]) {
      f.boxWorld(x - 0.08, x + 0.08, 0.06, 0.82, -0.09, 0.09, 'griMavi'); // jeans
      f.boxWorld(x - 0.09, x + 0.09, 0, 0.07, -0.1, 0.14, 'metal'); // shoes
    }
    p.boxWorld(-0.22, 0.22, 0.8, 1.4, -0.13, 0.13, 'white');
    for (const x of [-0.29, 0.29]) p.boxWorld(x - 0.06, x + 0.06, 0.86, 1.38, -0.07, 0.07, 'white');
  });
}

// Head with hair, neck at the origin. Skin is paint (tinted per instance).
export function pedHeadGeometry(): THREE.BufferGeometry {
  return agentGeometry((f, p) => {
    p.boxWorld(-0.11, 0.11, 0.02, 0.27, -0.12, 0.12, 'white');
    f.boxWorld(-0.12, 0.12, 0.22, 0.3, -0.13, 0.11, 'door');
  });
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
