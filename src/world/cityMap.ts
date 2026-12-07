import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import type { Track } from '../track';
import type { Traps } from '../game/types';
import type { MapData } from './mapData';
import { THIN_GROUPS } from '../block';
import { MeshBuilder } from '../meshBuilder';
import { swatchUV, worldMaterial } from '../palette';
import { QUALITY } from '../quality';
import { lightHooks } from '../lighting';
import { FTUE_SEED, createRoadGraph, roadSpot, type WorldGraph } from './roadGraph';
import { BLOCKER_CLEAR } from './blockers';
import { createTraps } from './traps';
import { buildSigns } from './signs';
import { createLampPools } from './lampPools';
import { createBackdrop } from './backdrop';

// The Blender city (tools/map/export_city.py): kit modules placed by city_layout.json, bespoke geometry from
// city.glb, collision from city_col.glb. Everything renders through one BatchedMesh per material (a handful of
// multi-draw calls). Instances are grouped in CHUNK-sized grid cells; each frame a cell's instances are shown or
// hidden per category by view direction and distance, so BatchedMesh's own per-instance culling (which runs in
// every pass, shadows included) only walks what is near and in view. Buildings have three tiers: full detail
// within QUALITY.lodDistance; mid (to QUALITY.midDistance) = their K_lodm / K_lodu atlas-window walls under their
// own roof, cumbas, shopfront and signs (MID_KEEP), the small dressing dropped; past that the K_lod stand-in.

type Layout = {
  version: 1;
  modules: string[];
  instances: {
    m: number; p: [number, number, number]; r: [number, number, number, number]; s?: [number, number, number]; tint?: number;
    b?: number; // building index
    k?: 1; // stays in the mid LOD tier (skins: the side walls the street sees)
  }[];
  buildings?: { lod: number /* instance index of its stand-in, -1 = none */; c: [number, number] }[];
};

const CHUNK = 64;
// Cells this close stay drawn whichever way the camera looks: their shadows can still fall into view.
const NEAR_ALWAYS = 40;
const FRUSTUM_PAD = 20; // cells just outside the view still cast their shadows into it
const HYSTERESIS = 1.1; // a shown category hides only this much past its range
const LOD_HYSTERESIS = 0.08; // ± around each tier boundary, so a building on the line doesn't flicker
// Building parts that stay in the mid tier: silhouette, colour blocks and signage.
// The ground floor stays whole (doors, shutters, garages read at street level and popped when painted).
const MID_KEEP = ['K_roof', 'K_cumba', 'K_shop', 'K_ground', 'K_sign', 'K_blade', 'K_awning', 'K_ssign', 'K_fascia', 'K_lodm', 'K_lodu'];
const TIER = { near: 1, mid: 2, far: 4 }; // Item.tier: bit mask of the building tiers an instance shows in
// Category ranges in metres (× QUALITY.detailRange). Buildings stay until the fog has swallowed them.
const PROP_RANGE = 60; // street props and details past these read as noise at chase cam; perf round 10: 80 / 160
const DETAIL_RANGE = 120;
const BUILDING_PAST_FOG = 30;
const TINT = 0.08; // ± per-building brightness jitter from the layout's tint seed
const TILE_TRIS = 2000; // bespoke meshes bigger than this are cut into CHUNK tiles so they cull per cell
const SIGN_GLOW = 0.35; // the sign atlas is its own glow map
// kit2_emit paints its signs at ~40 % of their colour (kit_palette_emit's windows are near full): doubled so the
// sanayi signs glow like the rest of the evening street.
const KIT2_GLOW = 2;
// Foliage: wrapped sun term (light reaches past the terminator) and a stronger sky term, so the shaded side of a
// crown reads as a darker green instead of near-black.
const LEAF_WRAP = 0.6;
const LEAF_AMBIENT = 1.6;
const CATCH_FLOOR = 8; // m below the sea: something under the water so a car that falls in stops
// Kit modules that get a post collider: the footprint of their bottom metre, this tall.
// Street clutter too: a car bumps up a curb but stops at a planter, a bin or a parked scooter instead of passing through.
const POSTS = ['K_lamp_street', 'K_tree', 'K_bollard', 'K_container', 'K_kamyonet', 'K_car', 'K_oil_drum', 'K_bench', 'K_bus_stop',
  'K_bus_shelter', 'K_planter', 'K_pot_a', 'K_pot_b', 'K_pot_box', 'K_bucket_flowers', 'K_trash', 'K_simit_cart', 'K_tup_cart',
  'K_crate_stack', 'K_crate_stand', 'K_scooter', 'K_elecbox', 'K_freezer', 'K_tyre_stack', 'K_pallet_stack', 'K_chairs_plastic',
  'K_tea_table', 'K_tea_counter', 'K_engine_block', 'K_jerrycans', 'K_pot_fig', 'K_pot_lemon', 'K_pot_snake', 'K_playground'];
const POST_HEIGHT = 3;

const enum Cat {
  Building,
  Detail,
  Prop,
}
// By module-name prefix, first match wins; anything else counts as Detail.
const CATEGORY: [string, Cat][] = [
  ['K_lamp_wall', Cat.Prop],
  ['K_lamp', Cat.Detail],
  ...['K_facade', 'K_ground', 'K_corner', 'K_roof', 'K_shop', 'K_cumba', 'K_lod', 'K_shed', 'K_corr'].map((p): [string, Cat] => [p, Cat.Building]),
  ...['K_dress', 'K_balcony', 'K_sign', 'K_blade', 'K_awning', 'K_water', 'K_tree', 'K_steps', 'K_ac', 'K_grille', 'K_ssign', 'K_sicon',
    'K_graffiti', 'K_poster', 'K_wire', 'K_laundry', 'K_bunting', 'K_stall', 'K_canopy', 'K_container', 'K_kamyonet', 'K_boat', 'K_car', 'K_ticket'].map((p): [string, Cat] => [p, Cat.Detail]),
  ...['K_cat', 'K_crate', 'K_simit', 'K_tea', 'K_stool', 'K_trash', 'K_bucket', 'K_bollard',
    'K_elecbox', 'K_dish', 'K_antenna', 'K_drainpipe', 'K_pot', 'K_freezer', 'K_rail', 'K_quay_rail', 'K_bench', 'K_fisherman',
    'K_tyre', 'K_pallet', 'K_oil', 'K_jerrycans', 'K_engine', 'K_sacks', 'K_bait', 'K_scooter', 'K_chairs', 'K_tup', 'K_planter',
    'K_bus_stop'].map((p): [string, Cat] => [p, Cat.Prop]),
];
const category = (name: string) => CATEGORY.find(([p]) => name.startsWith(p))?.[1] ?? Cat.Detail;

type Cls = 'kit' | 'leaf' | 'kit2' | 'signs' | 'shadow';
const CLASSES: Cls[] = ['kit', 'leaf', 'kit2', 'signs', 'shadow'];

type Mats = Record<Cls, THREE.Material>;
function materials(kit: THREE.Object3D): Mats {
  const src: Record<string, THREE.MeshStandardMaterial> = {};
  kit.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
    if (m) src[m.name] = m;
  });
  const palette = src.M_kit.map!;
  const signs = src.M_signs.map!;
  const kitMat = new THREE.MeshStandardMaterial({
    map: palette, emissiveMap: src.M_kit.emissiveMap, emissive: 0xffffff, emissiveIntensity: 0, vertexColors: true, roughness: 0.88,
  });
  // Leaf cards only: alphaTest's discard would cost every other kit surface its early depth test.
  const leaf = kitMat.clone();
  leaf.alphaTest = 0.5;
  leaf.side = THREE.DoubleSide;
  leaf.onBeforeCompile = (shader) => {
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <lights_physical_pars_fragment>',
        THREE.ShaderChunk.lights_physical_pars_fragment.replace(
          'vec3 irradiance = dotNL * directLight.color;',
          `vec3 irradiance = saturate((dot(geometryNormal, directLight.direction) + ${LEAF_WRAP.toFixed(2)}) / ${(1 + LEAF_WRAP).toFixed(2)}) * directLight.color;`,
        ),
      )
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\nreflectedLight.indirectDiffuse *= ${LEAF_AMBIENT.toFixed(2)};`);
  };
  leaf.customProgramCacheKey = () => 'city-leaf';
  // Second atlas (sanayi signs, corrugated metal, shutters, posters, fences, LOD windows): cut-outs throughout.
  const k2 = src.M_kit2;
  const kit2 = new THREE.MeshStandardMaterial({
    map: k2?.map, emissiveMap: k2?.emissiveMap, emissive: 0xffffff, emissiveIntensity: 0, vertexColors: true, roughness: 0.85,
    alphaTest: 0.5, side: THREE.DoubleSide,
  });
  // Cobbles, sidewalks and signs at grazing angles; three clamps this to what the GPU supports.
  for (const m of [kitMat, kit2]) for (const t of [m.map, m.emissiveMap]) if (t) t.anisotropy = QUALITY.anisotropy;
  signs.anisotropy = QUALITY.anisotropy;
  return {
    kit: kitMat,
    leaf,
    kit2,
    signs: new THREE.MeshStandardMaterial({ map: signs, emissiveMap: signs, emissive: 0xffffff, emissiveIntensity: SIGN_GLOW, vertexColors: true, roughness: 0.7 }),
    shadow: new THREE.MeshBasicMaterial({ map: palette, vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }),
  };
}

type Cutout = (u: number, v: number) => boolean;

// Whether the palette is see-through at (u, v), read from its alpha (glTF UVs, v = 0 at the top), so no atlas layout
// is baked in here.
function cutoutOf(tex: THREE.Texture): Cutout {
  const img = tex.image as ImageBitmap;
  const ctx = new OffscreenCanvas(img.width, img.height).getContext('2d')!;
  ctx.drawImage(img, 0, 0);
  const { data, width, height } = ctx.getImageData(0, 0, img.width, img.height);
  return (u, v) => {
    const x = Math.min(Math.max(Math.floor(u * width), 0), width - 1);
    const y = Math.min(Math.max(Math.floor(v * height), 0), height - 1);
    return data[(y * width + x) * 4 + 3] < 250;
  };
}

// Leaf cards (alpha-cut foliage) go to their own batch, split per triangle: modules arrive merged, so a facade with
// one potted plant would otherwise go to the leaf batch whole. A triangle counts as a card if the palette is cut out
// at its centre or partway towards any corner (corners themselves can sit on a neighbouring tile's edge).
function splitLeaves(g: THREE.BufferGeometry, cutout: Cutout): { kit: number[]; leaf: number[] } {
  const uv = g.attributes.uv;
  const idx = g.index!.array;
  const out = { kit: [] as number[], leaf: [] as number[] };
  for (let t = 0; t < idx.length; t += 3) {
    let cu = 0;
    let cv = 0;
    for (let k = 0; k < 3; k++) {
      cu += uv.getX(idx[t + k]) / 3;
      cv += uv.getY(idx[t + k]) / 3;
    }
    let leaf = cutout(cu, cv);
    for (let k = 0; k < 3 && !leaf; k++) leaf = cutout(cu + (uv.getX(idx[t + k]) - cu) * 0.75, cv + (uv.getY(idx[t + k]) - cv) * 0.75);
    (leaf ? out.leaf : out.kit).push(idx[t], idx[t + 1], idx[t + 2]);
  }
  return out;
}

// BatchedMesh needs every geometry with the same attributes: float position/normal/uv/RGBA colour, indexed.
function standard(src: THREE.BufferGeometry): THREE.BufferGeometry {
  const g = new THREE.BufferGeometry();
  const n = src.attributes.position.count;
  const copy = (name: string, size: number, fill: number) => {
    const a = src.getAttribute(name);
    const out = new Float32Array(n * size).fill(fill);
    if (a) {
      for (let i = 0; i < n; i++) {
        for (let k = 0; k < Math.min(size, a.itemSize); k++) out[i * size + k] = a.getComponent(i, k);
      }
    }
    g.setAttribute(name, new THREE.BufferAttribute(out, size));
  };
  copy('position', 3, 0);
  copy('normal', 3, 0);
  copy('uv', 2, 0);
  copy('color', 4, 1);
  if (!src.attributes.normal) g.computeVertexNormals();
  g.setIndex(src.index ? Array.from(src.index.array) : [...Array(n).keys()]);
  return g;
}

// Splits a world-space geometry into CHUNK tiles by triangle centroid.
function tiles(g: THREE.BufferGeometry): THREE.BufferGeometry[] {
  const pos = g.attributes.position;
  const idx = g.index!.array;
  const groups = new Map<string, number[]>();
  for (let t = 0; t < idx.length; t += 3) {
    let cx = 0;
    let cz = 0;
    for (let k = 0; k < 3; k++) {
      cx += pos.getX(idx[t + k]);
      cz += pos.getZ(idx[t + k]);
    }
    const key = `${Math.floor(cx / 3 / CHUNK)},${Math.floor(cz / 3 / CHUNK)}`;
    let list = groups.get(key);
    if (!list) groups.set(key, (list = []));
    list.push(idx[t], idx[t + 1], idx[t + 2]);
  }
  return [...groups.values()].map((list) => subset(g, list));
}

// A compact geometry of the triangles in `list` (indices into g's vertices).
function subset(g: THREE.BufferGeometry, list: number[]): THREE.BufferGeometry {
  const remap = new Map<number, number>();
  const index = list.map((v) => {
    let r = remap.get(v);
    if (r === undefined) remap.set(v, (r = remap.size));
    return r;
  });
  const out = new THREE.BufferGeometry();
  for (const name of Object.keys(g.attributes)) {
    const a = g.attributes[name] as THREE.BufferAttribute;
    const arr = new Float32Array(remap.size * a.itemSize);
    for (const [v, r] of remap) for (let k = 0; k < a.itemSize; k++) arr[r * a.itemSize + k] = a.array[v * a.itemSize + k];
    out.setAttribute(name, new THREE.BufferAttribute(arr, a.itemSize));
  }
  out.setIndex(index);
  return out;
}

type Part = { cls: Cls; geo: THREE.BufferGeometry };
// b: building with a stand-in (-1 = none); tier: TIER mask of the building tiers it shows in.
type Item = { geo: THREE.BufferGeometry; matrix: THREE.Matrix4; tint?: number; cat: Cat; b: number; tier: number };

// The meshes under `root`, in its frame, sorted by material class.
function partsOf(root: THREE.Object3D, cutout: Cutout, world = false): Part[] {
  root.updateMatrixWorld(true);
  const inv = world ? new THREE.Matrix4() : root.matrixWorld.clone().invert();
  const parts: Part[] = [];
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const geo = standard(mesh.geometry).applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, mesh.matrixWorld));
    const name = (mesh.material as THREE.Material).name;
    if (name === 'M_signs' || name === 'M_shadow' || name === 'M_kit2') {
      parts.push({ cls: name === 'M_signs' ? 'signs' : name === 'M_shadow' ? 'shadow' : 'kit2', geo });
      return;
    }
    const { kit, leaf } = splitLeaves(geo, cutout);
    if (!leaf.length) parts.push({ cls: 'kit', geo });
    else {
      if (kit.length) parts.push({ cls: 'kit', geo: subset(geo, kit) });
      parts.push({ cls: 'leaf', geo: subset(geo, leaf) });
    }
  });
  return parts;
}

type Entry = { batch: THREE.BatchedMesh; id: number; chunk: Chunk; cat: Cat; b: number; tier: number };
type Chunk = { box: THREE.Box3; padded: THREE.Box3; shown: boolean[]; members: Entry[][] };
type Building = { x: number; z: number; tier: number /* 0 near, 1 mid, 2 far */; members: Entry[] };

function batches(scene: THREE.Scene, items: Record<Cls, Item[]>, mats: Mats, buildings: Building[]) {
  const chunks = new Map<string, Chunk>();
  const sphere = new THREE.Sphere();
  // Only buildings (with their dressing), the bespoke city and tree leaves cast sun shadows. Street props and
  // details (pots, crates, lamps, wires, posters) get their own non-casting kit / kit2 batches: they already carry
  // baked contact blobs, and in the shadow pass they were a large share of the triangles for shadows nobody reads.
  const groups: [Cls, Item[], boolean][] = [];
  for (const cls of CLASSES) {
    if (cls === 'kit' || cls === 'kit2') {
      groups.push([cls, items[cls].filter((i) => i.cat === Cat.Building), true]);
      groups.push([cls, items[cls].filter((i) => i.cat !== Cat.Building), false]);
    } else groups.push([cls, items[cls], cls === 'leaf']);
  }
  for (const [cls, list, shadowCaster] of groups) {
    if (!list.length) continue;
    const uniq = [...new Set(list.map((i) => i.geo))];
    const verts = uniq.reduce((s, g) => s + g.attributes.position.count, 0);
    const indices = uniq.reduce((s, g) => s + g.index!.count, 0);
    const batch = new THREE.BatchedMesh(list.length, verts, indices, mats[cls]);
    batch.name = `city-${cls}${shadowCaster || cls === 'leaf' ? '' : '-nocast'}`;
    const ids = new Map(uniq.map((g) => [g, batch.addGeometry(g)]));
    const color = new THREE.Color();
    for (const it of list) {
      const id = batch.addInstance(ids.get(it.geo)!);
      batch.setMatrixAt(id, it.matrix);
      if (it.tint !== undefined && cls !== 'signs' && cls !== 'shadow') batch.setColorAt(id, color.setScalar(1 + (it.tint * 2 - 1) * TINT));
      if (!it.geo.boundingSphere) it.geo.computeBoundingSphere();
      sphere.copy(it.geo.boundingSphere!).applyMatrix4(it.matrix);
      const key = `${Math.floor(sphere.center.x / CHUNK)},${Math.floor(sphere.center.z / CHUNK)}`;
      let c = chunks.get(key);
      if (!c) chunks.set(key, (c = { box: new THREE.Box3(), padded: new THREE.Box3(), shown: [true, true, true], members: [[], [], []] }));
      c.box.union(sphere.getBoundingBox(new THREE.Box3()));
      const entry: Entry = { batch, id, chunk: c, cat: it.cat, b: it.b, tier: it.tier };
      c.members[it.cat].push(entry);
      if (it.b >= 0) {
        buildings[it.b].members.push(entry);
        if (!(it.tier & TIER.near)) batch.setVisibleAt(id, false); // every building starts in full detail
      }
    }
    batch.castShadow = shadowCaster;
    batch.receiveShadow = cls !== 'shadow';
    // Front-to-back sorting saves overdraw on the opaque batch; the decals and signs aren't worth the sort.
    batch.sortObjects = cls === 'kit';
    if (cls === 'shadow') batch.renderOrder = 1;
    scene.add(batch);
  }
  for (const c of chunks.values()) c.padded.copy(c.box).expandByScalar(FRUSTUM_PAD);
  return [...chunks.values()];
}

const visible = (e: Entry, buildings: Building[]) => e.chunk.shown[e.cat] && (e.b < 0 || (e.tier & (1 << buildings[e.b].tier)) !== 0);

// Next tier for a building at distance d, with a hysteresis band around both boundaries. The full <-> mid swap
// is the visible one (dressing pops), so in view it happens late: a building in the frustum gets full detail
// already at IN_VIEW_UP x the near distance on the way in and drops it only past IN_VIEW_DOWN x on the way out;
// out of view (behind the car, round a corner) it swaps at the plain band, unseen.
const IN_VIEW_UP = 1.3;
const IN_VIEW_DOWN = 1.7;
function nextTier(cur: number, d: number, inView: boolean) {
  const [n, m, h] = [QUALITY.lodDistance, QUALITY.midDistance, LOD_HYSTERESIS];
  const up = inView ? n * IN_VIEW_UP : n * (1 - h);
  const down = inView ? n * IN_VIEW_DOWN : n * (1 + h);
  if (cur === 0) return d > m * (1 + h) ? 2 : d > down ? 1 : 0;
  if (cur === 1) return d < up ? 0 : d > m * (1 + h) ? 2 : 1;
  return d < up ? 0 : d < m * (1 - h) ? 1 : 2;
}

function cullUpdater(scene: THREE.Scene, chunks: Chunk[], buildings: Building[]) {
  const frustum = new THREE.Frustum();
  const m = new THREE.Matrix4();
  const ranges = [0, DETAIL_RANGE * QUALITY.detailRange, PROP_RANGE * QUALITY.detailRange];
  const probe = new THREE.Sphere(new THREE.Vector3(), 9);
  return (camera: THREE.Camera) => {
    const { x, y, z } = camera.position;
    frustum.setFromProjectionMatrix(m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    for (const b of buildings) {
      probe.center.set(b.x, y, b.z);
      const t = nextTier(b.tier, Math.hypot(b.x - x, b.z - z), frustum.intersectsSphere(probe));
      if (t === b.tier) continue;
      b.tier = t;
      for (const e of b.members) e.batch.setVisibleAt(e.id, visible(e, buildings));
    }
    frustum.setFromProjectionMatrix(m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    ranges[Cat.Building] = (scene.fog as THREE.Fog).far + BUILDING_PAST_FOG;
    for (const c of chunks) {
      const d = c.box.distanceToPoint(camera.position);
      const look = d < NEAR_ALWAYS || frustum.intersectsBox(c.padded);
      for (let cat = 0; cat < 3; cat++) {
        const want = look && d < ranges[cat] * (c.shown[cat] ? HYSTERESIS : 1);
        if (want === c.shown[cat]) continue;
        c.shown[cat] = want;
        for (const e of c.members[cat]) e.batch.setVisibleAt(e.id, visible(e, buildings));
      }
    }
  };
}

// ---------- Collision ----------

function trimesh(world: RAPIER.World, g: THREE.BufferGeometry, friction?: number) {
  const pos = g.attributes.position;
  const vertices = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) vertices.set([pos.getX(i), pos.getY(i), pos.getZ(i)], i * 3);
  const indices = g.index ? new Uint32Array(g.index.array) : new Uint32Array([...Array(pos.count).keys()]);
  // Without the internal-edge fix the wheels catch on the seams between flat triangles.
  const desc = RAPIER.ColliderDesc.trimesh(vertices, indices, RAPIER.TriMeshFlags.FIX_INTERNAL_EDGES);
  if (friction !== undefined) desc.setFriction(friction);
  world.createCollider(desc);
}

// Building boxes become solid convex hulls (no tunnelling through a one-sided wall at speed); any other shape in
// the same mesh stays a trimesh.
function solids(world: RAPIER.World, g: THREE.BufferGeometry, groups: number) {
  const welded = mergeVertices(new THREE.BufferGeometry().setAttribute('position', g.attributes.position).setIndex(g.index), 1e-3);
  const pos = welded.attributes.position;
  const idx = welded.index!.array;
  const parent = [...Array(pos.count).keys()];
  const find = (v: number): number => (parent[v] === v ? v : (parent[v] = find(parent[v])));
  for (let t = 0; t < idx.length; t += 3) {
    parent[find(idx[t + 1])] = find(idx[t]);
    parent[find(idx[t + 2])] = find(idx[t]);
  }
  const comps = new Map<number, { verts: Set<number>; tris: number[] }>();
  for (let t = 0; t < idx.length; t += 3) {
    const r = find(idx[t]);
    let c = comps.get(r);
    if (!c) comps.set(r, (c = { verts: new Set(), tris: [] }));
    for (let k = 0; k < 3; k++) c.verts.add(idx[t + k]);
    c.tris.push(idx[t], idx[t + 1], idx[t + 2]);
  }
  const rest: number[] = [];
  for (const c of comps.values()) {
    const pts = new Float32Array([...c.verts].flatMap((v) => [pos.getX(v), pos.getY(v), pos.getZ(v)]));
    const desc = c.verts.size <= 8 ? RAPIER.ColliderDesc.convexHull(pts) : null;
    if (desc) world.createCollider(desc.setFriction(0.2).setCollisionGroups(groups));
    else rest.push(...c.tris);
  }
  if (!rest.length) return;
  const g2 = new THREE.BufferGeometry().setAttribute('position', pos).setIndex(rest);
  const pts = new Float32Array(pos.array);
  world.createCollider(
    RAPIER.ColliderDesc.trimesh(pts, new Uint32Array(g2.index!.array)).setFriction(0.2).setCollisionGroups(groups),
  );
}

function buildColliders(world: RAPIER.World, root: THREE.Object3D) {
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const g = mesh.geometry.clone().applyMatrix4(mesh.matrixWorld);
    const name = mesh.name;
    if (/^COL_(bld|block|landmarks)/.test(name)) solids(world, g, 0xffffffff);
    else if (name.startsWith('COL_arcade')) solids(world, g, THIN_GROUPS);
    // Walls the car slides along rather than sticks to.
    else trimesh(world, g, /^COL_(quay|roundabout|stairs)/.test(name) ? 0.2 : undefined);
  });
}

// The tabletop kicker on the map's ramp street (the Blender export has none): same profile as the legacy one,
// across the carriageway, centred on the edge and following its curve and grade.
const RAMP = { up: 8, top: 6, down: 12, height: 1.5, step: 0.5 };
function rampHeight(t: number): number {
  const { up, top, down, height } = RAMP;
  if (t <= 0 || t >= up + top + down) return 0;
  if (t < up) return height * (t / up) ** 2;
  if (t < up + top) return height;
  return height * (1 - (t - up - top) / down);
}

function buildRamp(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph) {
  const e = graph.edges.find((ed) => ed.ramp);
  if (!e) return;
  const len = RAMP.up + RAMP.top + RAMP.down;
  const hw = e.width / 2;
  const s0 = e.length / 2 - len / 2;
  // Per row: bottom left, top left, top right, bottom right.
  const v: number[] = [];
  const rows = len / RAMP.step;
  for (let k = 0; k <= rows; k++) {
    const p = graph.sample(e.id, (s0 + k * RAMP.step) / e.length);
    const h = rampHeight(k * RAMP.step);
    const [lx, lz] = [p.dirZ * hw, -p.dirX * hw]; // left of travel
    v.push(p.x + lx, p.y, p.z + lz, p.x + lx, p.y + h, p.z + lz, p.x - lx, p.y + h, p.z - lz, p.x - lx, p.y, p.z - lz);
  }
  const top: number[] = [];
  const sides: number[] = [];
  for (let k = 0; k < rows; k++) {
    const [bl0, tl0, tr0, br0] = [0, 1, 2, 3].map((i) => k * 4 + i);
    const [bl1, tl1, tr1, br1] = [0, 1, 2, 3].map((i) => (k + 1) * 4 + i);
    top.push(tl0, tr0, tl1, tr0, tr1, tl1);
    sides.push(bl0, tl0, bl1, tl0, tl1, bl1, br0, br1, tr0, tr0, br1, tr1);
  }
  world.createCollider(
    RAPIER.ColliderDesc.trimesh(new Float32Array(v), new Uint32Array([...top, ...sides]), RAPIER.TriMeshFlags.FIX_INTERNAL_EDGES),
  );
  const visual = new THREE.BufferGeometry();
  visual.setAttribute('position', new THREE.Float32BufferAttribute(v, 3));
  visual.setIndex([...top, ...sides]);
  const flat = visual.toNonIndexed();
  const uv: number[] = [];
  const [au, av] = swatchUV('asphalt');
  const [cu, cv] = swatchUV('curb');
  for (let i = 0; i < top.length; i++) uv.push(au, av);
  for (let i = 0; i < sides.length; i++) uv.push(cu, cv);
  flat.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  flat.computeVertexNormals();
  const mesh = new THREE.Mesh(flat, worldMaterial);
  mesh.name = 'ramp';
  mesh.castShadow = mesh.receiveShadow = true;
  scene.add(mesh);
}

// ---------- Level ----------

export async function createCityMap(scene: THREE.Scene, world: RAPIER.World, map: MapData): Promise<Track & { graph: WorldGraph; traps: Traps }> {
  const base = import.meta.env.BASE_URL;
  const draco = new DRACOLoader().setDecoderPath(`${base}draco/`);
  const loader = new GLTFLoader().setDRACOLoader(draco);
  const [kit, city, col, layout] = await Promise.all([
    loader.loadAsync(`${base}map/kit.glb`),
    loader.loadAsync(`${base}map/city.glb`),
    loader.loadAsync(`${base}map/city_col.glb`),
    fetch(`${base}map/city_layout.json`).then((r) => r.json() as Promise<Layout>),
    createBackdrop(scene, map),
  ]);
  draco.dispose();

  const graph = createRoadGraph(map);
  const mats = materials(kit.scene);
  const cutout = cutoutOf((mats.kit as THREE.MeshStandardMaterial).map!);
  const items: Record<Cls, Item[]> = { kit: [], leaf: [], kit2: [], signs: [], shadow: [] };
  const modules = new Map<string, Part[]>();
  const module = (name: string) => {
    let parts = modules.get(name);
    if (!parts) {
      const node = kit.scene.getObjectByName(name);
      if (!node) console.warn(`city_layout: no kit module ${name}`);
      modules.set(name, (parts = node ? partsOf(node, cutout) : []));
    }
    return parts;
  };

  const lamps: THREE.Vector3[] = [];
  const lampGround: number[] = [];
  const q = new THREE.Quaternion();
  const p = new THREE.Vector3();
  const s = new THREE.Vector3();
  // Only buildings that have a stand-in swap; the rest (sanayi sheds and yards) stay on the normal culling.
  const buildings: Building[] = (layout.buildings ?? []).map((b) => ({ x: b.c[0], z: b.c[1], tier: 0, members: [] }));
  const hasLod = (layout.buildings ?? []).map((b) => b.lod >= 0);
  const standIns = new Set((layout.buildings ?? []).map((b) => b.lod));
  const hasMid = hasLod.map(() => false);
  for (const inst of layout.instances) {
    const n = layout.modules[inst.m];
    if (inst.b !== undefined && hasLod[inst.b] && (n.startsWith('K_lodm') || n.startsWith('K_lodu'))) hasMid[inst.b] = true;
  }
  layout.instances.forEach((inst, index) => {
    const name = layout.modules[inst.m];
    const parts = module(name);
    p.fromArray(inst.p);
    q.fromArray(inst.r);
    s.set(1, 1, 1);
    if (inst.s) s.fromArray(inst.s);
    const matrix = new THREE.Matrix4().compose(p, q, s);
    const b = inst.b !== undefined && hasLod[inst.b] ? inst.b : -1;
    // Parts of a building with a stand-in (balconies, cumbas, signs, wires...) live and swap with the building.
    const cat = b >= 0 ? Cat.Building : category(name);
    // A building without a mid stand-in (odd floor count) keeps full detail through the mid tier.
    let tier = TIER.near | TIER.mid | TIER.far;
    if (b >= 0) {
      if (standIns.has(index)) tier = hasMid[b] ? TIER.far : TIER.mid | TIER.far;
      else if (!hasMid[b]) tier = TIER.near | TIER.mid;
      else if (name.startsWith('K_lodm') || name.startsWith('K_lodu')) tier = TIER.mid;
      else tier = inst.k || MID_KEEP.some((pre) => name.startsWith(pre)) ? TIER.near | TIER.mid : TIER.near;
    }
    for (const part of parts) items[part.cls].push({ geo: part.geo, matrix, tint: inst.tint, cat, b, tier });
    if (name.startsWith('K_lamp_street')) {
      lamps.push(lens(parts).applyMatrix4(matrix));
      lampGround.push(inst.p[1]);
    }
    if (POSTS.some((pre) => name.startsWith(pre))) post(world, parts, matrix, q, s);
  });
  for (const part of partsOf(city.scene, cutout, true)) {
    const geos = part.geo.index!.count / 3 > TILE_TRIS ? tiles(part.geo) : [part.geo];
    for (const geo of geos) items[part.cls].push({ geo, matrix: new THREE.Matrix4(), cat: Cat.Building, b: -1, tier: 7 });
  }
  const chunks = batches(scene, items, mats, buildings);
  const cull = cullUpdater(scene, chunks, buildings);
  scene.onBeforeRender = (_r, _s, camera) => cull(camera);
  lightHooks.push((lp) => {
    (mats.kit as THREE.MeshStandardMaterial).emissiveIntensity = lp.glow;
    (mats.leaf as THREE.MeshStandardMaterial).emissiveIntensity = lp.glow;
    (mats.kit2 as THREE.MeshStandardMaterial).emissiveIntensity = lp.glow * KIT2_GLOW;
    (mats.signs as THREE.MeshStandardMaterial).emissiveIntensity = SIGN_GLOW * (1 + lp.glow);
  });

  buildColliders(world, col.scene);
  const waterY = Math.min(...map.water.map((w) => w.y));
  world.createCollider(RAPIER.ColliderDesc.cuboid(2000, 1, 2000).setTranslation(0, waterY - CATCH_FLOOR, 0));

  buildRamp(scene, world, graph);
  const traps = createTraps(scene, world, graph);
  traps.reroll(FTUE_SEED); // the fixed layout until main rerolls for a shift
  // Place signs: the delivery targets' names; their posts go into one small mesh.
  const mb = new MeshBuilder();
  const solid = (x0: number, x1: number, y0: number, y1: number, z0: number, z1: number) =>
    world.createCollider(
      RAPIER.ColliderDesc.cuboid((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2)
        .setTranslation((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        .setFriction(0.2)
        .setCollisionGroups(THIN_GROUPS),
    );
  buildSigns(scene, mb, solid, graph);
  const posts = new THREE.Mesh(mb.build(), worldMaterial);
  posts.castShadow = posts.receiveShadow = true;
  scene.add(posts);
  createLampPools(scene, lamps, (_p, i) => lampGround[i]);

  return {
    nearest: (x, z) => roadSpot(graph, x, z, BLOCKER_CLEAR),
    syncProps() {},
    lamps,
    graph,
    traps,
  };
}

// Lamp lens: the middle of the module's top 35 cm, in module space.
function lens(parts: Part[]): THREE.Vector3 {
  let top = -Infinity;
  for (const { geo } of parts) {
    geo.computeBoundingBox();
    top = Math.max(top, geo.boundingBox!.max.y);
  }
  const sum = new THREE.Vector3();
  let n = 0;
  for (const { geo } of parts) {
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      if (pos.getY(i) < top - 0.35) continue;
      sum.x += pos.getX(i);
      sum.y += pos.getY(i);
      sum.z += pos.getZ(i);
      n++;
    }
  }
  return n ? sum.divideScalar(n) : new THREE.Vector3(0, top, 0);
}

// A cuboid around the module's bottom metre (pole, trunk, bollard), POST_HEIGHT tall; the camera ignores it.
const postBoxes = new Map<Part[], THREE.Box3>();
function post(world: RAPIER.World, parts: Part[], matrix: THREE.Matrix4, rot: THREE.Quaternion, scale: THREE.Vector3) {
  let box = postBoxes.get(parts);
  if (!box) {
    box = new THREE.Box3();
    let minY = Infinity;
    for (const { geo } of parts) {
      const pos = geo.attributes.position;
      for (let i = 0; i < pos.count; i++) minY = Math.min(minY, pos.getY(i));
    }
    const v = new THREE.Vector3();
    for (const { geo, cls } of parts) {
      if (cls === 'shadow') continue;
      const pos = geo.attributes.position;
      for (let i = 0; i < pos.count; i++) if (pos.getY(i) < minY + 1) box.expandByPoint(v.fromBufferAttribute(pos, i));
    }
    box.max.y = minY + POST_HEIGHT;
    postBoxes.set(parts, box);
  }
  if (box.isEmpty()) return;
  const c = box.getCenter(new THREE.Vector3()).applyMatrix4(matrix);
  const h = box.getSize(new THREE.Vector3()).multiplyScalar(0.5).multiply(scale);
  world.createCollider(
    RAPIER.ColliderDesc.cuboid(Math.max(h.x, 0.06), h.y, Math.max(h.z, 0.06))
      .setTranslation(c.x, c.y, c.z)
      .setRotation(rot)
      .setFriction(0.2)
      .setCollisionGroups(THIN_GROUPS),
  );
}
