import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import type { Track } from '../track';
import type { Traps } from '../game/types';
import type { MapData } from './mapData';
import { MAP_DIR } from './mapSelect';
import { THIN_GROUPS } from '../block';
import { MeshBuilder } from '../meshBuilder';
import { swatchUV, worldMaterial } from '../palette';
import { QUALITY } from '../quality';
import { lightHooks } from '../lighting';
import { staticCastersChanged } from '../shadowCache';
import { FTUE_SEED, createRoadGraph, roadSpot, type WorldGraph } from './roadGraph';
import { BLOCKER_CLEAR } from './blockers';
import { createTraps } from './traps';
import { buildSigns } from './signs';
import { buildStreetSigns } from './streetSigns';
import { createLampPools } from './lampPools';
import { createBackdrop } from './backdrop';
import { CityBatch } from './tiles/batchPool';
import { PAINT_MATERIALS, PAINT_THIN, SHADE, SUN, paintMaterials, paintedLight, type PaintCls } from './paintKit';
import { createGroundSplit, groundMaterial, type GroundSplit } from './groundLook';
import { kitKind } from './kitNames';
import { createPilotStreet } from './pilotStreet';
import { landmarkMaterial, loadLandmarkAtlas } from './landmarkAtlas';
import { createStreamer, type Rings, type StreamHost, type Streamer } from './tiles/streamer';
import { farCells, loadTileSet, tileFileUrl, tileUrl, type FarCell, type TileSet } from './tiles/tileData';
import type { Placement, Tile, TileKey } from './tiles/tileTypes';

// The Blender city (tools/map/export_city.py). Streamed when public/map/tiles exists (tiles/tileTypes.ts: 128 m
// tiles of kit placements, bespoke geometry and collision, plus an always-drawn far layer of building stand-ins),
// else monolithic: kit modules placed by city_layout.json, bespoke geometry from city.glb, collision from
// city_col.glb. Everything renders through one BatchedMesh per material (a handful of multi-draw calls). Instances are grouped in CHUNK-sized grid cells; each frame a cell's instances are shown or
// hidden per category by view direction and distance, so BatchedMesh's own per-instance culling (which runs in
// every pass, shadows included) only walks what is near and in view. Buildings have three tiers: full detail
// within QUALITY.lodDistance; mid (to QUALITY.midDistance) = their K_lodm / K_lodu atlas-window walls under their
// own roof, cumbas, shopfront and signs (MID_KEEP), the small dressing dropped; past that the K_lod stand-in.

type Layout = {
  version: 1;
  modules: string[];
  instances: Placement[]; // b: building index; k: stays in the mid LOD tier (skins: the side walls the street sees)
  buildings?: { lod: number /* instance index of its stand-in, -1 = none */; c: [number, number] }[];
};

const CHUNK = 64;
// Cells this close stay drawn whichever way the camera looks: their shadows can still fall into view.
const NEAR_ALWAYS = 40;
const FRUSTUM_PAD = 20; // cells just outside the view still cast their shadows into it
const HYSTERESIS = 1.1; // a shown category hides only this much past its range
const LOD_HYSTERESIS = 0.08; // ± around each tier boundary, so a building on the line doesn't flicker
const LOD_VIEW_PAD = 8; // m around a building's bounds that count as in view: a tier swap just off-screen stays unseen
// Tier and range changes in view cross-fade (screen-door dither, see fadeShader) over this long instead of popping.
// Changes out of view (a cell turning out of the frustum, a building behind the car) stay instant.
const FADE_S = 0.7;
const HALF_RATE_TIERS = 150; // m: farther buildings get their tier checked every other frame (cull CPU)
const CUT = 15; // m of camera travel in one frame that count as a cut, not motion
const FADE = new URLSearchParams(location.search).get('fade') !== '0'; // ?fade=0: hard switches, for A/B
// Building parts that stay in the mid tier: silhouette, colour blocks and signage.
// The ground floor stays whole (doors, shutters, garages read at street level and popped when painted).
const MID_KEEP = ['K_roof', 'K_cumba', 'K_shop', 'K_ground', 'K_sign', 'K_blade', 'K_awning', 'K_ssign', 'K_fascia', 'K_lodm', 'K_lodu'];
const TIER = { near: 1, mid: 2, far: 4 }; // Entry.tier: bit mask of the building tiers an instance shows in
// Category ranges in metres (× QUALITY.detailRange). Buildings stay until the fog has swallowed them.
// With the LOD fade (2026-12 A7) at 80 / 150: was 60 / 120 (perf round 10: 80 / 160).
const PROP_RANGE = 80; // street props and details past these read as noise at chase cam
const DETAIL_RANGE = 150;
const BUILDING_PAST_FOG = 30;
const TINT = 0.08; // ± per-building brightness jitter from the layout's tint seed
const TILE_TRIS = 2000; // bespoke meshes bigger than this are cut into CHUNK tiles so they cull per cell
const SIGN_GLOW = 0.35; // the sign atlas is its own glow map
const LM_GLOW = 0.3; // landmark lettering and logos at night (× lighting glow)
// kit2_emit paints its signs at ~40 % of their colour (kit_palette_emit's windows are near full): doubled so the
// sanayi signs glow like the rest of the evening street.
const KIT2_GLOW = 2;
// Foliage: wrapped sun term (light reaches past the terminator) and a stronger sky term, so the shaded side of a
// crown reads as a darker green instead of near-black.
const LEAF_WRAP = 0.6;
const LEAF_SHADE = '1.62, 1.6, 1.56';
const CATCH_FLOOR = 8; // m below the sea: something under the water so a car that falls in stops
// Kit modules that get a post collider: the footprint of their bottom metre, this tall.
// Street clutter too: a car bumps up a curb but stops at a planter, a bin or a parked scooter instead of passing through.
// K_quay_rail (the sea-edge railings, one box per 4 m panel) keeps the car out of the sea.
const POSTS = ['K_lamp_street', 'K_tree', 'K_bollard', 'K_container', 'K_kamyonet', 'K_car', 'K_oil_drum', 'K_bench', 'K_bus_stop',
  'K_bus_shelter', 'K_planter', 'K_pot_a', 'K_pot_b', 'K_pot_box', 'K_bucket_flowers', 'K_trash', 'K_simit_cart', 'K_tup_cart',
  'K_crate_stack', 'K_crate_stand', 'K_scooter', 'K_elecbox', 'K_freezer', 'K_tyre_stack', 'K_pallet_stack', 'K_chairs_plastic',
  'K_tea_table', 'K_tea_counter', 'K_engine_block', 'K_jerrycans', 'K_pot_fig', 'K_pot_lemon', 'K_pot_snake', 'K_playground',
  'K_quay_rail', 'K_festoon_pole', 'touch_core', 'touch_bed_red', 'touch_bed_mix', 'touch_hedge', 'touch_chess', 'touch_piece', 'touch_sedir', 'touch_gunes',
  'touch_tabela', 'touch_boyaci', 'touch_stall', 'touch_bufe', 'touch_gazete', 'touch_cay', 'touch_balik', 'touch_cicek', 'touch_piyango'];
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
  ['P_prop', Cat.Prop],
  ['P_deco', Cat.Detail],
  ['P_', Cat.Building],
  ...['K_dress', 'K_balcony', 'K_sign', 'K_blade', 'K_awning', 'K_water', 'K_tree', 'K_steps', 'K_ac', 'K_grille', 'K_ssign', 'K_sicon',
    'K_graffiti', 'K_poster', 'K_wire', 'K_laundry', 'K_bunting', 'K_stall', 'K_canopy', 'K_container', 'K_kamyonet', 'K_boat', 'K_car', 'K_ticket'].map((p): [string, Cat] => [p, Cat.Detail]),
  ...['K_cat', 'K_crate', 'K_simit', 'K_tea', 'K_stool', 'K_trash', 'K_bucket', 'K_bollard',
    'K_elecbox', 'K_dish', 'K_antenna', 'K_drainpipe', 'K_pot', 'K_freezer', 'K_rail', 'K_quay_rail', 'K_bench', 'K_fisherman',
    'K_tyre', 'K_pallet', 'K_oil', 'K_jerrycans', 'K_engine', 'K_sacks', 'K_bait', 'K_scooter', 'K_chairs', 'K_tup', 'K_planter',
    'K_bus_stop', 'touch_core', 'touch_hedge', 'touch_grate', 'touch_chess', 'touch_piece', 'touch_nargile', 'touch_sedir', 'touch_gunes',
    'touch_tabela', 'touch_boyaci', 'touch_pigeons'].map((p): [string, Cat] => [p, Cat.Prop]),
];
const category = (name: string) => CATEGORY.find(([p]) => name.startsWith(p))?.[1] ?? Cat.Detail;

type Cls = 'plaster' | 'kit' | 'leaf' | 'kit2' | 'signs' | 'shadow' | 'lm' | 'ground' | PaintCls;

type Mats = Record<Exclude<Cls, 'plaster'>, THREE.Material> & { plaster?: THREE.Material };
function materials(kit: THREE.Object3D, lm: THREE.MeshStandardMaterial, paint: Record<PaintCls, THREE.MeshStandardMaterial>, ground: THREE.MeshStandardMaterial): Mats {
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
        // Wrap the diffuse term only. The specular must keep three's dotNL irradiance: its visibility term peaks at
        // 0.5 / 1e-6 where dotNL and dotNV are both 0, which only the dotNL factor cancels. With the wrapped
        // irradiance a back-lit leaf card seen edge-on put ~1e5 into the half-float buffer (Inf on NVIDIA), and the
        // bloom spread that over the whole frame as black.
        THREE.ShaderChunk.lights_physical_pars_fragment.replace(
          'reflectedLight.directDiffuse += irradiance *',
          `reflectedLight.directDiffuse += saturate((dot(geometryNormal, directLight.direction) + ${LEAF_WRAP.toFixed(2)}) / ${(1 + LEAF_WRAP).toFixed(2)}) * directLight.color *`,
        ),
      );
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
  const mats: Mats = {
    kit: kitMat,
    leaf,
    kit2,
    signs: new THREE.MeshStandardMaterial({ map: signs, emissiveMap: signs, emissive: 0xffffff, emissiveIntensity: SIGN_GLOW, vertexColors: true, roughness: 0.7 }),
    shadow: new THREE.MeshBasicMaterial({ map: palette, vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }),
    // signature landmarks' logos and signage (landmarkAtlas.ts): cut-outs, so logos can sit on plain quads
    lm,
    ground, // cobbles, pavement and kerbs (groundLook.ts)
    ...paint,
  };
  if (src.M_Luleci) {
    const plaster = src.M_Luleci;
    plaster.vertexColors = true;
    if (plaster.map) plaster.map.anisotropy = QUALITY.anisotropy;
    mats.plaster = plaster;
  }
  // The painted houses' light on everything else of the city.
  for (const m of [mats.kit, mats.kit2, mats.signs, mats.lm, mats.plaster]) if (m) paintedLight(m, `vec3(${SUN.p})`, `vec3(${SHADE})`, true);
  paintedLight(mats.leaf, `vec3(${SUN.pleaf})`, `vec3(${LEAF_SHADE})`);
  if (FADE) for (const [cls, m] of Object.entries(mats)) fadeShader(m, cls);
  if (FADE) for (const m of [mats.kit, mats.plaster]) if (m) thinParts(m);
  if (FADE) thinParts(mats.p, PAINT_THIN);
  return mats;
}

// Per-instance LOD fade, read from the batch colour's alpha (CityBatch.setFade): 1 = opaque, f in (0, 1) = fading in,
// -f = fading out. Fragments are discarded on a screen-space noise threshold (stays opaque: no sorting, no blending),
// the fading-out side on the inverted threshold, so a building's two tiers cross-fading in step cover each pixel
// exactly once. The colour's rgb still tints; its alpha no longer reaches diffuse alpha. Shadow maps use three's
// depth material, which ignores the fade: during a swap both tiers cast, and as the depth map is binary their
// near-identical silhouettes read as one shadow (swaps happen past ~45 m, mostly outside the 42 m shadow extent).
function fadeShader(m: THREE.Material, cls: string) {
  const prev = m.onBeforeCompile.bind(m);
  m.onBeforeCompile = (shader, renderer) => {
    prev(shader, renderer);
    shader.vertexShader = shader.vertexShader
      .replace('#include <color_pars_vertex>', '#include <color_pars_vertex>\nvarying float vCityFade;')
      .replace(
        '#include <color_vertex>',
        THREE.ShaderChunk.color_vertex.replace(
          'vColor *= getBatchingColor( getIndirectIndex( gl_DrawID ) );',
          'vec4 cityBatch = getBatchingColor( getIndirectIndex( gl_DrawID ) );\n\tvColor.rgb *= cityBatch.rgb;\n\tvCityFade = cityBatch.a;\n\tvColor.a = 1.0;',
        ),
      );
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <color_pars_fragment>', '#include <color_pars_fragment>\nvarying float vCityFade;')
      .replace(
        '#include <clipping_planes_fragment>',
        `#include <clipping_planes_fragment>
        if (vCityFade < 0.999) {
          float cityN = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
          if ((vCityFade < 0.0 ? 1.0 - cityN : cityN) >= abs(vCityFade)) discard;
        }`,
      );
  };
  const key = m.customProgramCacheKey.bind(m);
  m.customProgramCacheKey = () => `${key()}|city-fade-${cls}`;
}

// Grille bars, glazing bars, railings and pipes on buildings carry their width in the vertex alpha
// (tools/map/touch_thin.py; 1 = ordinary surface). Two MSAA samples can't hold a part about a pixel wide: it breaks into
// dashes that sparkle with every camera move. So it dissolves between THIN_KEEP and THIN_DROP pixels (measured against
// widening it to a pixel instead: that sparkles as much as before). Poles and wires are not marked.
const THIN_FULL = 0.5; // m at alpha 1, as FULL in touch_thin.py
const THIN_KEEP = 1.2; // px
const THIN_DROP = 0.6;
const thinPx = { value: 1 }; // drawing buffer height / 2, set per frame

function thinParts(m: THREE.Material, share = 'color.a') {
  const prev = m.onBeforeCompile.bind(m);
  m.onBeforeCompile = (shader, renderer) => {
    prev(shader, renderer);
    shader.uniforms.thinPx = thinPx;
    shader.vertexShader = shader.vertexShader
      .replace('#include <color_pars_vertex>', '#include <color_pars_vertex>\nuniform float thinPx;')
      .replace('#include <project_vertex>', `#include <project_vertex>
        #ifdef USE_COLOR_ALPHA
        float thinShare = ${share};
        if (thinShare < 0.999) {
          float thinWide = thinShare * ${THIN_FULL.toFixed(2)} * projectionMatrix[1][1] * thinPx / max(-mvPosition.z, 1e-3);
          vCityFade *= clamp((thinWide - ${THIN_DROP.toFixed(2)}) / ${(THIN_KEEP - THIN_DROP).toFixed(2)}, 0.0, 1.0);
        }
        #endif`);
  };
  const key = m.customProgramCacheKey.bind(m);
  m.customProgramCacheKey = () => `${key()}|thin`;
}

type Cutout = (u: number, v: number) => boolean;

// Whether the palette is see-through at (u, v), read from its alpha (glTF UVs, v = 0 at the top), so no atlas layout
// is baked in here.
function cutoutOf(tex: THREE.Texture): Cutout {
  const img = tex.image as ImageBitmap;
  const ctx = new OffscreenCanvas(img.width, img.height).getContext('2d')!;
  ctx.drawImage(img, 0, 0);
  const { data, width, height } = ctx.getImageData(0, 0, img.width, img.height);
  // Only one bit of the atlas is needed after startup, even for streamed tiles.
  const mask = new Uint8Array(Math.ceil(width * height / 8));
  for (let i = 0; i < width * height; i++) if (data[i * 4 + 3] < 250) mask[i >> 3] |= 1 << (i & 7);
  return (u, v) => {
    const x = Math.min(Math.max(Math.floor(u * width), 0), width - 1);
    const y = Math.min(Math.max(Math.floor(v * height), 0), height - 1);
    const pixel = y * width + x;
    return (mask[pixel >> 3] & (1 << (pixel & 7))) !== 0;
  };
}

// Leaf cards (alpha-cut foliage) go to their own batch, split per triangle: modules arrive merged, so a facade with
// one potted plant would otherwise go to the leaf batch whole. A triangle counts as a card if the palette is cut out
// at its centre or partway towards any corner (corners themselves can sit on a neighbouring tile's edge).
// A generator so a big streamed mesh splits over several frames: yields every SPLIT_TRIS triangles.
const SPLIT_TRIS = 3000;
const WELD_SLICE = 6000; // vertices per collider weld slice
function* splitLeaves(g: THREE.BufferGeometry, cutout: Cutout): Generator<number, { kit: number[]; leaf: number[] }> {
  const uv = g.attributes.uv;
  const idx = g.index!.array;
  const out = { kit: [] as number[], leaf: [] as number[] };
  for (let t = 0; t < idx.length; t += 3) {
    if (t && t % (SPLIT_TRIS * 3) === 0) yield SPLIT_TRIS / BESPOKE_TRIS;
    let cu = 0;
    let cv = 0;
    for (let k = 0; k < 3; k++) {
      cu += uv.getX(idx[t + k]) / 3;
      cv += uv.getY(idx[t + k]) / 3;
    }
    let leaf = cutout(cu, cv);
    for (let k = 0; k < 3 && !leaf; k++) leaf = cutout(cu + (uv.getX(idx[t + k]) - cu) * 0.75, cv + (uv.getY(idx[t + k]) - cv) * 0.75);
    // Almost every mesh is entirely opaque. Only make the second copy of
    // its indices once a card actually needs separating.
    if (leaf && !out.leaf.length) for (let j = 0; j < t; j++) out.kit.push(idx[j]);
    if (leaf || out.leaf.length) (leaf ? out.leaf : out.kit).push(idx[t], idx[t + 1], idx[t + 2]);
  }
  return out;
}

// Keep the exported UNORM16 RGBA and the original float positions, normals and UVs.
// The batch copies these buffers. Only a transform needs writable positions/normals.
function standard(src: THREE.BufferGeometry, transform: THREE.Matrix4): THREE.BufferGeometry {
  const g = new THREE.BufferGeometry();
  const n = src.attributes.position.count;
  const move = !transform.equals(IDENTITY);
  const copy = (name: string, size: number) => {
    const a = src.getAttribute(name);
    const color = name === 'color';
    if (a && !(a as THREE.InterleavedBufferAttribute).isInterleavedBufferAttribute && a.itemSize === size &&
        (color ? a.array instanceof Uint16Array && a.normalized : a.array instanceof Float32Array && !a.normalized)) {
      g.setAttribute(name, move && (name === 'position' || name === 'normal') ? a.clone() : a);
      return;
    }
    const out = new THREE.BufferAttribute(color ? new Uint16Array(n * size).fill(65535) : new Float32Array(n * size), size, color);
    if (a) {
      for (let i = 0; i < n; i++) {
        for (let k = 0; k < Math.min(size, a.itemSize); k++) out.setComponent(i, k, a.getComponent(i, k));
      }
    }
    g.setAttribute(name, out);
  };
  copy('position', 3);
  copy('normal', 3);
  copy('uv', 2);
  copy('color', 4);
  g.setIndex(src.index ?? new THREE.BufferAttribute(Uint32Array.from({ length: n }, (_, i) => i), 1));
  if (!src.attributes.normal) g.computeVertexNormals();
  return move ? g.applyMatrix4(transform) : g;
}

// Splits a world-space geometry into CHUNK cells by triangle centroid; yields work units between slices.
function* chunkCut(g: THREE.BufferGeometry): Generator<number, THREE.BufferGeometry[]> {
  const pos = g.attributes.position;
  const idx = g.index!.array;
  const groups = new Map<string, number[]>();
  for (let t = 0; t < idx.length; t += 3) {
    if (t && t % (SPLIT_TRIS * 3) === 0) yield SPLIT_TRIS / BESPOKE_TRIS;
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
  const out: THREE.BufferGeometry[] = [];
  for (const list of groups.values()) {
    out.push(subset(g, list));
    yield list.length / 3 / BESPOKE_TRIS;
  }
  return out;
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
    const ArrayType = a.array instanceof Uint16Array ? Uint16Array : Float32Array;
    const arr = new ArrayType(remap.size * a.itemSize);
    for (const [v, r] of remap) for (let k = 0; k < a.itemSize; k++) arr[r * a.itemSize + k] = a.array[v * a.itemSize + k];
    out.setAttribute(name, new THREE.BufferAttribute(arr, a.itemSize, a.normalized));
  }
  out.setIndex(index);
  return out;
}

type Part = { cls: Cls; geo: THREE.BufferGeometry };

// The meshes under `root`, in its frame, sorted by material class.
function partsOf(root: THREE.Object3D, cutout: Cutout): Part[] {
  root.updateMatrixWorld(true);
  const inv = root.matrixWorld.clone().invert();
  const parts: Part[] = [];
  root.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) drain(meshParts(o as THREE.Mesh, inv, cutout, parts));
  });
  return parts;
}

// One mesh's parts in the frame `inv` maps world space into (matrixWorld up to date).
// Yields work units (≈ inserts) between its steps.
function* meshParts(mesh: THREE.Mesh, inv: THREE.Matrix4, cutout: Cutout, parts: Part[], ground?: GroundSplit): Generator<number, void> {
  let geo = standard(mesh.geometry, new THREE.Matrix4().multiplyMatrices(inv, mesh.matrixWorld));
  yield geo.index!.count / 3 / BESPOKE_TRIS;
  const name = (mesh.material as THREE.Material).name;
  if (name === 'M_Luleci') {
    parts.push({ cls: 'plaster', geo });
    return;
  }
  if (name in PAINT_MATERIALS) {
    parts.push({ cls: PAINT_MATERIALS[name], geo });
    return;
  }
  if (name === 'M_lm') {
    parts.push({ cls: 'lm', geo });
    return;
  }
  if (name === 'M_signs' || name === 'M_shadow' || name === 'M_kit2') {
    parts.push({ cls: name === 'M_signs' ? 'signs' : name === 'M_shadow' ? 'shadow' : 'kit2', geo });
    return;
  }
  if (ground) {
    const split = yield* ground(geo, mesh.name);
    if (split.ground) {
      parts.push({ cls: 'ground', geo: split.ground });
      if (!split.rest!.length) return;
      geo = subset(geo, split.rest!);
    }
  }
  const { kit, leaf } = yield* splitLeaves(geo, cutout);
  if (!leaf.length) parts.push({ cls: 'kit', geo });
  else {
    if (kit.length) parts.push({ cls: 'kit', geo: subset(geo, kit) });
    yield kit.length / 3 / BESPOKE_TRIS;
    parts.push({ cls: 'leaf', geo: subset(geo, leaf) });
  }
}

// ---------- Render ----------

// slot: index in chunk.members[cat]; standIn: a building's K_lod stand-in (the far layer when streamed).
// fade: drawn opacity 0..1 (0 = hidden), dir: +1 fading in, -1 fading out, 0 settled.
type Entry = { batch: CityBatch; id: number; chunk: Chunk; cat: Cat; b: number; tier: number; tile: RTile; standIn: boolean; slot: number; fade: number; dir: number };
type Chunk = { ix: number; iz: number; box: THREE.Box3; padded: THREE.Box3; shown: boolean[]; members: Entry[][]; stamp: number };
// tile: the render tile holding its full / mid parts, null while not loaded (its stand-in then shows at every tier).
// bounds: all its parts' boxes (any tier): tiers go by the distance to its nearest point, not its centre, so a long
// block passing beside the camera keeps its detail. box: bounds + LOD_VIEW_PAD, for the in-view test.
// slack: metres the camera can move from (sx, sz) before the tier could change, whichever way it looks (0 = check).
type Building = { x: number; z: number; tier: number /* 0 near, 1 mid, 2 far */; members: Entry[]; tile: RTile | null; stamp: number; bounds: THREE.Box3; box: THREE.Box3; slack: number; sx: number; sz: number };
// The instances one streamed tile (or the whole monolithic city) inserted: hidden until the tile is live.
type RTile = { live: boolean; entries: Entry[]; slots: [CityBatch, number][]; buildings: Set<number>; casters: THREE.Box3 };
type Role = 'part' | 'standIn' | 'skip';
type Capacity = { vertices: number; indices: number };
type KitInfo = { names: string[]; module(name: string, building?: number, lot?: Placement): Part[]; far(name: string): Part[] | null; cutout: Cutout; ground: GroundSplit; hasLod: boolean[]; hasMid: boolean[]; capacity: Partial<Record<Cls, Capacity>> };

// One copy per module in the batch, however many streets use it. The cast
// kit batch also streams unique meshes. Leaves and non-casters fit separately.
function indexKit(root: THREE.Object3D, nodes: Map<string, THREE.Object3D>, capacity: KitInfo['capacity']) {
  root.traverse((node) => {
    if (node.name && !nodes.has(node.name)) nodes.set(node.name, node);
    if (!(node instanceof THREE.Mesh)) return;
    const cls = node.material.name === 'M_Luleci' ? 'plaster' : node.material.name === 'M_kit' ? 'kit' : node.material.name === 'P_a' ? 'p' : null;
    if (!cls) return;
    const size = capacity[cls] ??= { vertices: 0, indices: 0 };
    size.vertices += node.geometry.attributes.position.count;
    size.indices += node.geometry.index?.count ?? node.geometry.attributes.position.count;
  });
}

// Batches in draw order. Only buildings (with their dressing), the bespoke city and tree leaves cast sun shadows.
// Street props and details (pots, crates, lamps, wires, posters) get their own non-casting kit / kit2 batches: they
// already carry baked contact blobs, and in the shadow pass they were a large share of the triangles for shadows
// nobody reads.
const GROUPS: [Cls, boolean][] = [['kit', true], ['ground', false], ['kit', false], ['leaf', true], ['kit2', true], ['kit2', false], ['signs', false], ['shadow', false], ['lm', true],
  ['p', true], ['p', false], ['pleaf', true], ['pglass', false], ['pshop', false]];
const SLICE = 64; // placement inserts between budget checks
const BESPOKE_TRIS = 100; // bespoke geometry work costs about one insert per this many triangles
const IDENTITY = new THREE.Matrix4();
const PAINT_SET: Partial<Record<Cls, true>> = { p: true, pleaf: true, pglass: true, pshop: true };
// Same local placement in both the reusable cafe and the baked pilot.
const CART_OFFSET = new THREE.Matrix4().makeTranslation(5.42, .02, 1.02);
const cell = (v: number) => Math.floor(v / CHUNK);
const cellKey = (ix: number, iz: number) => (ix + 32768) * 65536 + (iz + 32768);
const newBuilding = (c: [number, number]): Building => ({ x: c[0], z: c[1], tier: 0, members: [], tile: null, stamp: 0, bounds: new THREE.Box3(), box: new THREE.Box3(), slack: 0, sx: 0, sz: 0 });


// Which building tiers (TIER mask) a placement shows in.
function tierOf(kit: KitInfo, name: string, inst: Placement, b: number, standIn: boolean) {
  if (b < 0) return TIER.near | TIER.mid | TIER.far;
  // A building without a mid stand-in (odd floor count) keeps full detail through the mid tier.
  if (standIn) return kit.hasMid[b] ? TIER.far : TIER.mid | TIER.far;
  if (!kit.hasMid[b]) return TIER.near | TIER.mid;
  if (name.startsWith('P_')) return TIER.near | TIER.mid; // those with a far version are split in place()
  if (isMidSkin(name)) return TIER.mid;
  return inst.k || MID_KEEP.some((pre) => name.startsWith(pre)) ? TIER.near | TIER.mid : TIER.near;
}
const isMidSkin = (name: string) => name.startsWith('K_lodm') || name.startsWith('K_lodu') || name.startsWith('P_up') || name.startsWith('P_corner');

// Buildings with a mid stand-in (any K_lodm / K_lodu placement).
function midOf(list: Iterable<Placement>, names: string[], hasLod: boolean[]) {
  const hasMid = hasLod.map(() => false);
  for (const inst of list) if (inst.b !== undefined && hasLod[inst.b] && isMidSkin(names[inst.m])) hasMid[inst.b] = true;
  return hasMid;
}

const scratch = { m: new THREE.Matrix4(), p: new THREE.Vector3(), q: new THREE.Quaternion(), s: new THREE.Vector3() };
function placementMatrix(inst: Placement, out = scratch.m) {
  scratch.p.fromArray(inst.p);
  scratch.q.fromArray(inst.r);
  scratch.s.set(1, 1, 1);
  if (inst.s) scratch.s.fromArray(inst.s);
  return out.compose(scratch.p, scratch.q, scratch.s);
}

// Shared sockets for a (stone/stucco), b (shutters) and d (timber).
// Preserve c with its narrow windows, thin infill walls, corner returns and
// industrial lots. Hash the lot once at insert time, independent of tile order.
function districtFacade(name: string, lot: Placement): string {
  if (lot.b === undefined || !lot.d || lot.d === 'sanayi' || name.endsWith('_c') || (lot.s && lot.s[2] < .15)) return name;
  const [x, , z] = lot.p;
  const west = x < -500;
  const mix = lot.d === 'sahil' ? 'aaaabbbbdd'
    : lot.d === 'carsi' ? (west ? 'aaaabddddd' : 'aabbbbdddd')
    : west ? (z < 700 ? 'aaaaabdddd' : 'aaaabbdddd')
    : x < -70 ? 'aaabbbbbdd' : 'aaabbbdddd';
  const hash = Math.imul(lot.b ^ 0x2371, 0x9e3779b1) >>> 0;
  return name.slice(0, -1) + mix[Math.floor(hash / 4294967296 * mix.length)];
}

// plan.skin places the return just 6 cm outside the solid side wall. On the
// deep returns that is less than the window recess. The ground module starts
// a contiguous run with the same lot and yaw, including its pots and bays.
function returnClearance(inst: Placement, name: string): number {
  if (inst.b === undefined || inst.tint !== .5 || !name.startsWith('K_ground_w') ||
      !(name.endsWith('_d') || name.endsWith('_e'))) return 0;
  return Math.max(0, .29 * (inst.s?.[2] ?? 1) - .05);
}

// The city's BatchedMeshes and their culling. Instances are grouped in CHUNK cells; each frame the cells near the
// camera (and any still shown) are shown or hidden per category by view direction and distance, and buildings near
// enough to leave the far tier pick theirs. Streamed tiles insert into and delete from the same batches.
function createRender(scene: THREE.Scene, mats: Mats, buildings: Building[], kit: KitInfo, streamed: boolean) {
  const groups = GROUPS.slice();
  if (mats.plaster) groups.push(['plaster', true]);
  const batches = groups.map(([cls, cast]) => {
    const b = new CityBatch(mats[cls]!, cls !== 'signs' && cls !== 'shadow', streamed, cast ? kit.capacity[cls] : undefined);
    const m = b.mesh;
    m.name = `city-${cls}${cast || cls === 'leaf' ? '' : '-nocast'}`;
    m.castShadow = cast;
    m.receiveShadow = cls !== 'shadow';
    if (cls === 'shadow') m.renderOrder = 1;
    scene.add(m);
    return b;
  });
  const batchOf = (cls: Cls, cat: Cat) => {
    const split = cls === 'kit' || cls === 'kit2' || cls === 'p';
    return batches[groups.findIndex(([c, cast]) => c === cls && (!split || cast === (cat === Cat.Building)))];
  };

  const chunks = new Map<number, Chunk>();
  const wide = new Set<Chunk>(); // boxes reaching past their neighbour cells: visited every frame
  const shown = new Set<Chunk>(); // any category shown: visited until hidden
  const bcells = new Map<number, Building[]>();
  for (const B of buildings) {
    const key = cellKey(cell(B.x), cell(B.z));
    let list = bcells.get(key);
    if (!list) bcells.set(key, (list = []));
    list.push(B);
  }
  const nonFar = new Set<Building>(buildings); // every building starts in full detail
  const sphere = new THREE.Sphere();
  const box = new THREE.Box3();
  const color = new THREE.Color();

  // Shows or hides e as visible() says: smooth = a dithered fade over FADE_S (stepFades), else at once.
  const fading = new Set<Entry>();
  function apply(e: Entry, smooth: boolean) {
    const v = visible(e);
    if (!smooth || !FADE || cut) {
      if (e.dir !== 0) {
        fading.delete(e);
        e.dir = 0;
        e.batch.setFade(e.id, 1);
      }
      e.fade = v ? 1 : 0;
      e.batch.mesh.setVisibleAt(e.id, v);
      return;
    }
    const dir = v ? 1 : -1;
    if (e.dir === dir || (e.dir === 0 && e.fade === (v ? 1 : 0))) return;
    if (e.fade === 0) e.batch.mesh.setVisibleAt(e.id, true);
    e.dir = dir;
    fading.add(e);
  }

  function stepFades(dt: number) {
    const step = dt / FADE_S;
    for (const e of fading) {
      e.fade = Math.min(Math.max(e.fade + e.dir * step, 0), 1);
      if (e.fade === 1 || e.fade === 0) {
        if (e.fade === 0) {
          e.batch.mesh.setVisibleAt(e.id, false);
          // A respawn can leave the fallback's solid shadow over the
          // detailed facade even after the screen-door transition ended.
          if (e.standIn && e.b >= 0 && buildings[e.b].tier === 0) staticCastersChanged(scene, buildings[e.b].bounds);
        }
        e.batch.setFade(e.id, 1);
        e.dir = 0;
        fading.delete(e);
      } else e.batch.setFade(e.id, e.dir * e.fade);
    }
  }
  const visible = (e: Entry) => {
    if (!e.chunk.shown[e.cat] || !e.tile.live) return false;
    // Loose things with a far version: it takes over where the props end, trees and lamps up to the fog.
    if (e.b < 0) return e.tier !== TIER.mid || !e.chunk.shown[Cat.Prop];
    const B = buildings[e.b];
    if (e.standIn && !B.tile?.live) return true;
    return (e.tier & (1 << B.tier)) !== 0;
  };

  function chunkAt(x: number, z: number) {
    const ix = cell(x), iz = cell(z);
    const key = cellKey(ix, iz);
    let c = chunks.get(key);
    if (!c) chunks.set(key, (c = { ix, iz, box: new THREE.Box3(), padded: new THREE.Box3(), shown: [false, false, false], members: [[], [], []], stamp: 0 }));
    return c;
  }

  function insert(tile: RTile, batch: CityBatch, geoId: number, geo: THREE.BufferGeometry, matrix: THREE.Matrix4, tint: number | undefined, cat: Cat, b: number, tier: number, standIn: boolean, paint?: number) {
    const id = batch.add(geoId, matrix, paint !== undefined ? color.setHex(paint) : tint === undefined ? null : color.setScalar(1 + (tint * 2 - 1) * TINT));
    if (!geo.boundingSphere) geo.computeBoundingSphere();
    sphere.copy(geo.boundingSphere!).applyMatrix4(matrix);
    const c = chunkAt(sphere.center.x, sphere.center.z);
    c.box.union(sphere.getBoundingBox(box));
    if (batch.mesh.castShadow) tile.casters.union(box);
    c.padded.copy(c.box).expandByScalar(FRUSTUM_PAD);
    const { min, max } = c.box;
    if (min.x < (c.ix - 1) * CHUNK || max.x > (c.ix + 2) * CHUNK || min.z < (c.iz - 1) * CHUNK || max.z > (c.iz + 2) * CHUNK) wide.add(c);
    const e: Entry = { batch, id, chunk: c, cat, b, tier, tile, standIn, slot: c.members[cat].length, fade: 0, dir: 0 };
    c.members[cat].push(e);
    tile.entries.push(e);
    if (b >= 0) {
      const B = buildings[b];
      if (!geo.boundingBox) geo.computeBoundingBox();
      B.bounds.union(box.copy(geo.boundingBox!).applyMatrix4(matrix));
      B.box.copy(B.bounds).expandByScalar(LOD_VIEW_PAD);
      B.slack = 0;
      B.members.push(e);
      // A stand-in's tile (a far-layer cell) lists its building too, so unloading the cell takes it out of members.
      if (standIn) tile.buildings.add(b);
      else if (B.tile !== tile) {
        B.tile = tile;
        tile.buildings.add(b);
      }
    }
    apply(e, false);
  }

  // Kit placements into `tile`; yields the inserts done.
  function* place(tile: RTile, list: Placement[], role: (inst: Placement, index: number, name: string) => Role): Generator<number, void> {
    let n = 0;
    let side: Placement | undefined;
    let clearance = 0;
    for (let index = 0; index < list.length; index++) {
      const inst = list[index];
      const name = kit.names[inst.m];
      const r = role(inst, index, name);
      if (r === 'skip') continue;
      const parts = kit.module(name, inst.b, inst);
      const matrix = placementMatrix(inst);
      if (mats.plaster && MAP_DIR === 'map/besiktas/') {
        if (side && (inst.b !== side.b || inst.r[1] !== side.r[1] || inst.r[3] !== side.r[3])) side = undefined;
        if (name.startsWith('K_ground_')) {
          clearance = returnClearance(inst, name);
          side = clearance ? inst : undefined;
        }
        if (side) {
          matrix.elements[12] += clearance * 2 * inst.r[1] * inst.r[3];
          matrix.elements[14] += clearance * (1 - 2 * inst.r[1] ** 2);
        }
      }
      const b = inst.b !== undefined && kit.hasLod[inst.b] ? inst.b : -1;
      // Parts of a building with a stand-in (balconies, cumbas, signs, wires...) live and swap with the building.
      const cat = b >= 0 ? Cat.Building : category(name);
      const tier = tierOf(kit, name, inst, b, r === 'standIn');
      const far = r !== 'standIn' ? kit.far(name) : null;
      const put = (part: Part, t: number, cat: Cat) => {
        const batch = batchOf(part.cls, cat);
        const painted = part.cls in PAINT_SET;
        insert(tile, batch, batch.kit(part.geo), part.geo, matrix, painted ? undefined : inst.tint, cat, b, t, r === 'standIn', painted ? inst.c : undefined);
      };
      for (const part of parts) put(part, far ? TIER.near : tier, far && b < 0 ? Cat.Prop : cat);
      if (far) for (const part of far) put(part, TIER.mid, b >= 0 || /^P_(prop_(tree|lamp)|win)/.test(name) ? Cat.Building : Cat.Detail);
      n += parts.length + (far?.length ?? 0);
      if (n >= SLICE) {
        yield n;
        n = 0;
      }
    }
    if (n) yield n;
  }

  // Bespoke world-space geometry (city.glb / a tile's glb), one mesh per step; meshes bigger than TILE_TRIS are cut
  // into CHUNK cells so they cull per cell.
  function* bespoke(tile: RTile, root: THREE.Object3D): Generator<number, void> {
    root.updateMatrixWorld(true);
    const meshes: THREE.Mesh[] = [];
    root.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh);
    });
    const parts: Part[] = [];
    for (const mesh of meshes) {
      parts.length = 0;
      yield* meshParts(mesh, IDENTITY, kit.cutout, parts, kit.ground);
      for (const part of parts) {
        const big = part.geo.index!.count / 3 > TILE_TRIS;
        const geos = big ? yield* chunkCut(part.geo) : [part.geo];
        for (const geo of geos) {
          const batch = batchOf(part.cls, Cat.Building);
          const g = batch.bespoke(geo);
          tile.slots.push([batch, g]);
          insert(tile, batch, g, geo, IDENTITY, undefined, Cat.Building, -1, TIER.near | TIER.mid | TIER.far, false);
          yield 1 + geo.index!.count / 3 / BESPOKE_TRIS;
        }
      }
    }
  }

  const tile = (): RTile => ({ live: false, entries: [], slots: [], buildings: new Set(), casters: new THREE.Box3() });

  function show(t: RTile) {
    t.live = true;
    staticCastersChanged(scene, t.casters);
    for (const e of t.entries) apply(e, false);
    for (const b of t.buildings) for (const e of buildings[b].members) if (e.standIn) apply(e, false);
  }

  function unload(t: RTile) {
    if (t.live) staticCastersChanged(scene, t.casters);
    t.live = false;
    for (const e of t.entries) {
      if (e.dir !== 0) fading.delete(e);
      const list = e.chunk.members[e.cat];
      const last = list.pop()!;
      if (last !== e) {
        list[e.slot] = last;
        last.slot = e.slot;
      }
      e.batch.remove(e.id);
    }
    for (const [batch, g] of t.slots) batch.release(g);
    for (const b of t.buildings) {
      const B = buildings[b];
      B.members = B.members.filter((e) => e.tile !== t);
      if (B.tile === t) B.tile = null;
      for (const e of B.members) apply(e, false);
    }
    t.entries = [];
    t.slots = [];
    t.buildings.clear();
  }

  // ----- culling -----
  const frustum = new THREE.Frustum();
  const pm = new THREE.Matrix4();
  const ranges = [0, DETAIL_RANGE * QUALITY.detailRange, PROP_RANGE * QUALITY.detailRange];
  let last = 0;
  let cut = false; // the camera jumped this frame (teleport, respawn): every change is instant
  const eye = new THREE.Vector3();
  let stamp = 0;

  function setTier(B: Building) {
    if (B.stamp === stamp) return;
    B.stamp = stamp;
    // The distance moves no more than the camera does: until it has gone `slack`, no band can be crossed.
    if ((eye.x - B.sx) ** 2 + (eye.z - B.sz) ** 2 < B.slack * B.slack) return;
    const { min, max } = B.bounds;
    const d = Math.hypot(Math.max(min.x - eye.x, 0, eye.x - max.x), Math.max(min.z - eye.z, 0, eye.z - max.z));
    // Out there only the mid/far boundary (~220-260 m) is near: half of those buildings each frame is plenty.
    if (d > HALF_RATE_TIERS && ((Math.floor(min.x + min.z) ^ stamp) & 1)) return;
    const inView = frustum.intersectsBox(B.box);
    const t = nextTier(B.tier, d, inView);
    B.slack = Math.max(tierSlack(t, d), 0);
    B.sx = eye.x;
    B.sz = eye.z;
    if (t === B.tier) return;
    B.tier = t;
    if (t === 2) nonFar.delete(B);
    else nonFar.add(B);
    // Swaps in (padded) view fade, including one turning into view at a screen edge; out of view: instant.
    for (const e of B.members) apply(e, inView);
  }

  function setChunk(c: Chunk) {
    if (c.stamp === stamp) return;
    c.stamp = stamp;
    const d = c.box.distanceToPoint(eye);
    const look = d < NEAR_ALWAYS || frustum.intersectsBox(c.padded);
    let any = false;
    for (let cat = 0; cat < 3; cat++) {
      const want = look && d < ranges[cat] * (c.shown[cat] ? HYSTERESIS : 1);
      any ||= want;
      if (want === c.shown[cat]) continue;
      c.shown[cat] = want;
      // Changes in (padded) view fade; turning out of it is unseen, so instant.
      for (const e of c.members[cat]) apply(e, look);
      if (cat !== Cat.Prop) continue;
      for (const list of [c.members[Cat.Building], c.members[Cat.Detail]]) for (const e of list) if (e.b < 0 && e.tier === TIER.mid) apply(e, look);
    }
    if (any) shown.add(c);
    else shown.delete(c);
  }

  function cull(camera: THREE.Camera) {
    stamp++;
    const now = performance.now();
    const dt = Math.min((now - last) / 1000, 0.1);
    last = now;
    cut = eye.distanceToSquared(camera.position) > CUT * CUT;
    eye.copy(camera.position);
    frustum.setFromProjectionMatrix(pm.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    // A far-tier building changes only inside the mid distance; the others are tracked until they are far again.
    // (+ 2 cells: tiers go by a building's nearest point, its centre can be a cell further.)
    const rt = QUALITY.midDistance * (1 + LOD_HYSTERESIS) + 2 * CHUNK;
    for (let ix = cell(eye.x - rt); ix <= cell(eye.x + rt); ix++) {
      for (let iz = cell(eye.z - rt); iz <= cell(eye.z + rt); iz++) {
        const list = bcells.get(cellKey(ix, iz));
        if (list) for (const B of list) setTier(B);
      }
    }
    for (const B of nonFar) setTier(B);
    ranges[Cat.Building] = (scene.fog as THREE.Fog).far + BUILDING_PAST_FOG;
    // A chunk's box reaches at most a cell past its own unless it is in `wide`.
    const rc = ranges[Cat.Building] * HYSTERESIS + 2 * CHUNK;
    for (let ix = cell(eye.x - rc); ix <= cell(eye.x + rc); ix++) {
      for (let iz = cell(eye.z - rc); iz <= cell(eye.z + rc); iz++) {
        const c = chunks.get(cellKey(ix, iz));
        if (c) setChunk(c);
      }
    }
    for (const c of wide) setChunk(c);
    for (const c of shown) setChunk(c);
    stepFades(dt);
  }

  return {
    tile,
    place,
    bespoke,
    show,
    unload,
    cull,
    flush(renderer: THREE.WebGLRenderer) {
      for (const b of batches) b.flush(renderer);
    },
    reserve: () => batches.forEach((b) => b.reserve()),
    info: () => batches.map((b) => ({ name: b.mesh.name, instances: b.live, max: b.mesh.maxInstanceCount, grows: b.grows })),
  };
}

// Next tier for a building at distance d, with a hysteresis band around both boundaries. The full <-> mid swap
// is the visible one (dressing pops), so in view it happens late: a building in the frustum gets full detail
// already at IN_VIEW_UP x the near distance on the way in and drops it only past IN_VIEW_DOWN x on the way out;
// out of view (behind the car, round a corner) it swaps at the plain band, unseen.
const IN_VIEW_UP = 1.3;
const IN_VIEW_DOWN = 1.7;
function nextTier(cur: number, d: number, inView: boolean) {
  const n = QUALITY.lodDistance, m = QUALITY.midDistance, h = LOD_HYSTERESIS;
  const up = inView ? n * IN_VIEW_UP : n * (1 - h);
  const down = inView ? n * IN_VIEW_DOWN : n * (1 + h);
  if (cur === 0) return d > m * (1 + h) ? 2 : d > down ? 1 : 0;
  if (cur === 1) return d < up ? 0 : d > m * (1 + h) ? 2 : 1;
  return d < up ? 0 : d < m * (1 - h) ? 1 : 2;
}
// How far d is from every bound nextTier could leave `cur` at, in or out of view (<= 0: inside a band where the
// view decides, check every frame).
function tierSlack(cur: number, d: number) {
  const n = QUALITY.lodDistance, m = QUALITY.midDistance, h = LOD_HYSTERESIS;
  if (cur === 0) return n * (1 + h) - d;
  if (cur === 1) return Math.min(d - n * IN_VIEW_UP, m * (1 + h) - d);
  return d - m * (1 - h);
}

// ---------- Collision ----------
// Generators so a streamed tile's colliders go in over several frames; each yields the colliders it created.

function* trimesh(world: RAPIER.World, g: THREE.BufferGeometry, out: RAPIER.Collider[], friction?: number): Generator<number, void> {
  const pos = g.attributes.position;
  const vertices = new Float32Array(pos.count * 3);
  for (let i = 0; i < pos.count; i++) vertices.set([pos.getX(i), pos.getY(i), pos.getZ(i)], i * 3);
  const indices = g.index ? new Uint32Array(g.index.array) : new Uint32Array([...Array(pos.count).keys()]);
  // Without the internal-edge fix the wheels catch on the seams between flat triangles.
  const desc = RAPIER.ColliderDesc.trimesh(vertices, indices, RAPIER.TriMeshFlags.FIX_INTERNAL_EDGES);
  if (friction !== undefined) desc.setFriction(friction);
  out.push(world.createCollider(desc));
  yield 1;
}

// Building boxes become solid convex hulls (no tunnelling through a one-sided wall at speed); any other shape in
// the same mesh stays a trimesh.
function* solids(world: RAPIER.World, g: THREE.BufferGeometry, groups: number, out: RAPIER.Collider[]): Generator<number, void> {
  // Weld by position to the millimetre (as mergeVertices(…, 1e-3)), so a box's faces form one component. Sliced.
  const src = g.attributes.position;
  const remap = new Uint32Array(src.count);
  const keys = new Map<string, number>();
  const xyz: number[] = [];
  for (let v = 0; v < src.count; v++) {
    if (v && v % WELD_SLICE === 0) yield WELD_SLICE / BESPOKE_TRIS;
    const x = src.getX(v), y = src.getY(v), z = src.getZ(v);
    const key = `${Math.round(x * 1000)},${Math.round(y * 1000)},${Math.round(z * 1000)}`;
    let id = keys.get(key);
    if (id === undefined) {
      keys.set(key, (id = keys.size));
      xyz.push(x, y, z);
    }
    remap[v] = id;
  }
  const sidx = g.index ? g.index.array : null;
  const idx = new Uint32Array(sidx ? sidx.length : src.count);
  for (let i = 0; i < idx.length; i++) idx[i] = remap[sidx ? sidx[i] : i];
  const parent = Uint32Array.from(Array(keys.size).keys());
  const find = (v: number): number => (parent[v] === v ? v : (parent[v] = find(parent[v])));
  for (let t = 0; t < idx.length; t += 3) {
    parent[find(idx[t + 1])] = find(idx[t]);
    parent[find(idx[t + 2])] = find(idx[t]);
  }
  yield idx.length / 3 / BESPOKE_TRIS;
  const comps = new Map<number, { verts: Set<number>; tris: number[] }>();
  for (let t = 0; t < idx.length; t += 3) {
    const r = find(idx[t]);
    let c = comps.get(r);
    if (!c) comps.set(r, (c = { verts: new Set(), tris: [] }));
    for (let k = 0; k < 3; k++) c.verts.add(idx[t + k]);
    c.tris.push(idx[t], idx[t + 1], idx[t + 2]);
  }
  yield idx.length / 3 / BESPOKE_TRIS;
  const rest: number[] = [];
  let n = 0;
  for (const c of comps.values()) {
    const pts = new Float32Array([...c.verts].flatMap((v) => [xyz[v * 3], xyz[v * 3 + 1], xyz[v * 3 + 2]]));
    const desc = c.verts.size <= 8 ? RAPIER.ColliderDesc.convexHull(pts) : null;
    if (desc) {
      out.push(world.createCollider(desc.setFriction(0.2).setCollisionGroups(groups)));
      if (++n % 16 === 0) yield 16;
    } else rest.push(...c.tris);
  }
  if (n % 16) yield n % 16;
  if (!rest.length) return;
  out.push(world.createCollider(RAPIER.ColliderDesc.trimesh(new Float32Array(xyz), new Uint32Array(rest)).setFriction(0.2).setCollisionGroups(groups)));
  yield 1;
}

function* buildColliders(world: RAPIER.World, root: THREE.Object3D, out: RAPIER.Collider[]): Generator<number, void> {
  root.updateMatrixWorld(true);
  const meshes: THREE.Mesh[] = [];
  root.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh);
  });
  for (const mesh of meshes) {
    const g = mesh.geometry.clone().applyMatrix4(mesh.matrixWorld);
    const name = mesh.name;
    if (/^COL_(bld|block|landmarks)/.test(name)) yield* solids(world, g, 0xffffffff, out);
    else if (name.startsWith('COL_arcade')) yield* solids(world, g, THIN_GROUPS, out);
    // Walls the car slides along rather than sticks to.
    else yield* trimesh(world, g, out, /^COL_(quay|roundabout|stairs)/.test(name) ? 0.2 : undefined);
  }
}

// Post colliders of the placements' street clutter (POSTS).
function* posts(world: RAPIER.World, kit: KitInfo, list: Placement[], out: RAPIER.Collider[]): Generator<number, void> {
  let n = 0;
  for (const inst of list) {
    const name = kit.names[inst.m];
    // The pilot bakes the cart into the shop mesh. Use its normal post at
    // the same local offset as in tools/map/luleci.py, including lot scale.
    const cart = inst.b === 1781 && name === 'K_shop_w8_lokanta' &&
      kit.module(name, inst.b) !== kit.module(name);
    const kind = kitKind(name);
    if (!cart && !POSTS.some((pre) => kind.startsWith(pre))) continue;
    const parts = cart ? kit.module('K_simit_cart') : kit.module(name, inst.b, inst);
    if (!parts.length) continue;
    const matrix = placementMatrix(inst);
    // Grounded pieces may lean with a hill. The three-metre obstruction
    // must stay vertical above its footprint, clear of the driving lane.
    if (inst.r[0] || inst.r[2]) {
      scratch.q.set(0, inst.r[1], 0, inst.r[3]).normalize();
      matrix.compose(scratch.p, scratch.q, scratch.s);
    }
    if (cart) matrix.multiply(CART_OFFSET);
    const c = post(world, parts, matrix, scratch.q, scratch.s, kind === 'K_tea_table');
    if (c) out.push(c);
    if (++n % 32 === 0) yield 32;
  }
  if (n % 32) yield n % 32;
}

function drain(g: Generator<unknown, void>) {
  while (!g.next().done);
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
    const lx = p.dirZ * hw, lz = -p.dirX * hw; // left of travel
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

// ---------- Streaming ----------

// Render ring: tiles whose bounds are within this of the car load (fog far + BUILDING_PAST_FOG + RING_LEAD), also
// RING_AHEAD s ahead along the velocity; they unload RING_KEEP further out. ?ring=small shrinks it to RING_SMALL so
// load / unload shows on a city that otherwise fits in one ring. The far layer's stand-ins cover everything else.
const RING_LEAD = 40;
const RING_KEEP = 96;
const RING_AHEAD = 3;
const RING_SMALL = 80;
const FAR_BUDGET = { ms: 1, inserts: 600 }; // per frame for far-layer cells
// Collider ring: COL_RING m around the car plus a capsule COL_AHEAD s along its velocity; COL_KEEP hysteresis.
const COL_RING = 48;
const COL_AHEAD = 2.5;
const COL_KEEP = 48;
const FOCUS_STALE = 500; // ms without cityStream.focus() before the stream follows the camera instead
const STALL_MS = 100; // no render this long (hidden or 0×0 window) while physics runs: focus() streams instead
const QUERY_DT = 1e-9;

type TileData = { tile: Tile; glb: THREE.Object3D | null; col: THREE.Object3D | null };

let streamer: Streamer | null = null;
let primeStreet: ((x: number, z: number) => Promise<void>) | undefined; // the hand-built street's geometry (pilotStreet.ts)
let farStreamer: Streamer | null = null; // the far layer's cells (tileData.ts farCells)
let physics: RAPIER.World | null = null;
let lastStream = 0; // performance.now() of the last stream update
const focus = { x: 0, z: 0, vx: 0, vz: 0, at: -Infinity };
// Keep the destination pinned through the asynchronous prime. The old
// car still reports its position while a new district is downloading.
const pin = { x: 0, z: 0, on: false, loading: 0 };

function streamAt(x: number, z: number, vx: number, vz: number) {
  // prime() is using the rings for its destination. Keep the current
  // district (especially the ground under the car) live until it is ready.
  if (pin.loading) return;
  if (pin.on) {
    streamer!.update(pin.x, pin.z, 0, 0);
    farStreamer!.update(pin.x, pin.z, 0, 0);
  } else {
    streamer!.update(x, z, vx, vz);
    farStreamer!.update(x, z, vx, vz);
  }
  lastStream = performance.now();
}

// rapier 0.21 adds new colliders to its broad phase only inside a pipeline step, so a ray or shape cast right after
// createCollider (or after colliders streamed in while the physics was paused, in a menu) misses them. A 1 ns step
// takes them in; dynamic bodies get their velocities back (the solver still nudges resting contacts), and nothing
// moves measurably.
function refreshQueries() {
  const world = physics!;
  const saved: [RAPIER.RigidBody, RAPIER.Vector, RAPIER.Vector][] = [];
  world.bodies.forEach((b) => {
    if (b.isDynamic()) saved.push([b, b.linvel(), b.angvel()]);
  });
  const dt = world.timestep;
  world.timestep = QUERY_DT;
  world.step();
  world.timestep = dt;
  for (const [b, v, w] of saved) {
    b.setLinvel(v, false);
    b.setAngvel(w, false);
  }
}

// The streamed city's hooks for main.ts; no-ops on the monolithic city.
export const cityStream = {
  // The car's position and velocity, every physics frame; without it the stream follows the camera. Also streams
  // when rendering has stalled, so colliders keep up with a car the physics still moves.
  focus(x: number, z: number, vx: number, vz: number) {
    focus.x = x;
    focus.z = z;
    focus.vx = vx;
    focus.vz = vz;
    focus.at = performance.now();
    pin.on = false;
    if (streamer && focus.at - lastStream > STALL_MS) streamAt(x, z, vx, vz);
  },
  // Before putting the car at (x, z) (and before any ray / shape test there): colliders around it from the data
  // already loaded, queryable now, and the stream held there until the next focus(). False if a tile there has no
  // data yet: then await placeAt instead.
  placeNow(x: number, z: number): boolean {
    if (!streamer) return true;
    Object.assign(pin, { x, z, on: true });
    const ok = streamer.ensureColliders(x, z);
    refreshQueries();
    return ok;
  },
  // As placeNow, but loads and builds everything around (x, z) first, unbudgeted (behind a menu or fade).
  async placeAt(x: number, z: number): Promise<void> {
    if (!streamer) return;
    pin.loading++;
    try {
      await Promise.all([streamer.prime(x, z, true), farStreamer!.prime(x, z), primeStreet?.(x, z)]);
      Object.assign(pin, { x, z, on: true });
      refreshQueries();
    } finally {
      pin.loading--;
    }
  },
  // Old names, until main.ts / debug.ts move to placeNow / placeAt.
  ensure: (x: number, z: number) => cityStream.placeNow(x, z),
  prepare: (x: number, z: number) => cityStream.placeAt(x, z),
  stats: () => streamer?.stats ?? null,
};

// ---------- Level ----------

export async function createCityMap(scene: THREE.Scene, world: RAPIER.World, map: MapData): Promise<Track & { graph: WorldGraph; traps: Traps }> {
  const base = import.meta.env.BASE_URL;
  const draco = new DRACOLoader().setDecoderPath(`${base}draco/`);
  const loader = new GLTFLoader().setDRACOLoader(draco);
  const set = await loadTileSet();
  // The pilot is opt-in. Ordinary runs incur no extra download or batch.
  const view = new URLSearchParams(location.search).get('luleci');
  const pilot = MAP_DIR === 'map/besiktas/' && (view === '' || view === 'after');
  const [kitGlb, paintGlb, paintMats, groundMat, mono, street, lmMat] = await Promise.all([
    loader.loadAsync(`${base}map/kit.glb`),
    loader.loadAsync(`${base}map/kit3.glb`),
    paintMaterials(base),
    groundMaterial(base),
    set
      ? null
      : Promise.all([
          loader.loadAsync(`${base}${MAP_DIR}city.glb`),
          loader.loadAsync(`${base}${MAP_DIR}city_col.glb`),
          fetch(`${base}${MAP_DIR}city_layout.json`).then((r) => r.json() as Promise<Layout>),
        ]),
    pilot ? loader.loadAsync(`${base}map/luleci.glb`) : null,
    loadLandmarkAtlas(base, QUALITY.anisotropy).then(landmarkMaterial),
    createBackdrop(scene, map),
  ]);
  if (!set) draco.dispose(); // streamed tiles keep decoding

  const graph = createRoadGraph(map);
  const mats = materials(kitGlb.scene, lmMat, paintMats, groundMat);
  // ?pilot=before: the street under the hand-built one, for comparison.
  const remake = set && MAP_DIR === 'map/besiktas/' && new URLSearchParams(location.search).get('pilot') !== 'before'
    ? await createPilotStreet(scene, loader, base, paintMats.pglass.map!, paintMats.pglass.emissiveMap!, (m) => FADE && fadeShader(m, 'pilot'))
    : null;
  const ground = createGroundSplit(map);
  const cutout = cutoutOf((mats.kit as THREE.MeshStandardMaterial).map!);
  const modules = new Map<string, Part[]>();
  const nodes = new Map<string, THREE.Object3D>();
  const capacity: KitInfo['capacity'] = {};
  indexKit(kitGlb.scene, nodes, capacity);
  indexKit(paintGlb.scene, nodes, capacity);
  if (street) {
    indexKit(street.scene, nodes, capacity);
    street.scene.traverse((o) => {
      const material = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
      if (material?.name !== 'M_Luleci' || mats.plaster) return;
      material.vertexColors = true;
      if (material.map) material.map.anisotropy = QUALITY.anisotropy;
      paintedLight(material, `vec3(${SUN.p})`, `vec3(${SHADE})`, true);
      if (FADE) {
        fadeShader(material, 'plaster');
        thinParts(material);
      }
      mats.plaster = material;
    });
  }
  const cityKit = !!mats.plaster && MAP_DIR === 'map/besiktas/';
  // The signature cart occupies one of the restaurant's two seating areas.
  // Both render and collision use the same exclusions, even after reloading.
  const cartCentre = new THREE.Vector3();
  if (cityKit && !pilot) {
    const list = set ? set.tiles.get(set.far.buildings[1781]?.tile)?.placements : mono?.[2].instances;
    const names = set ? set.manifest.modules : mono?.[2].modules;
    const shop = list?.find((p) => p.b === 1781 && names?.[p.m] === 'K_shop_w8_lokanta');
    if (shop) cartCentre.setFromMatrixPosition(placementMatrix(shop).multiply(CART_OFFSET));
  }
  const module = (name: string, building?: number, lot?: Placement): Part[] => {
    if (cityKit) {
      if (building === 1781 && (name === 'K_stool' || name === 'K_tea_table') &&
          (pilot || (lot && Math.hypot(lot.p[0] - cartCentre.x, lot.p[2] - cartCentre.z) < 1.6))) return [];
      if (building === 2205 && name === 'K_pot_lemon') return [];
    }
    if (pilot && building !== undefined) {
      // The new steps and doorway occupy the old pavement planters' footprint.
      if (building === 2205 && name === 'K_pot_a') return [];
      if (building === 2204 && name === 'K_pot_lemon') return [];
      const variant = `B${building}_${name}`;
      if (nodes.has(variant)) name = variant;
    }
    // Retain the two signature shops on Lüleci Hendek using stock modules.
    // A pilot override above already has these details baked into its mesh.
    if (cityKit && building === 1782) {
      if (name === 'K_ground_w8_cream_f') name = 'K_ground_w8_turquoise_e';
      if (name === 'K_facade_w8_f3_cream_c') name = 'K_facade_w8_f3_turquoise_c';
    }
    if (cityKit && building === 1781 && name === 'K_shop_w8_lokanta') {
      const key = 'lokantaWithCart';
      let cafe = modules.get(key);
      if (!cafe) {
        const cart = module('K_simit_cart').map(({ cls, geo }) => ({
          cls, geo: geo.clone().applyMatrix4(CART_OFFSET),
        }));
        cafe = [...module(name), ...cart];
        modules.set(key, cafe);
      }
      return cafe;
    }
    if (lot && cityKit && name.startsWith('K_facade_w')) {
      name = districtFacade(name, lot);
    }
    let parts = modules.get(name);
    if (!parts) {
      const node = nodes.get(name);
      if (!node) console.warn(`city: no kit module ${name}`);
      modules.set(name, (parts = node ? partsOf(node, cutout) : []));
    }
    return parts;
  };

  // The version of a painted module drawn in the mid tier.
  const farOf = (name: string) => (name.startsWith('P_') && nodes.has(`${name}~`) ? module(`${name}~`) : null);

  const lamps: THREE.Vector3[] = [];
  const lampGround: number[] = [];
  const addLamps = (names: string[], list: Iterable<Placement>) => {
    for (const inst of list) {
      if (!kitKind(names[inst.m]).startsWith('K_lamp_street')) continue;
      lamps.push(lens(module(names[inst.m])).applyMatrix4(placementMatrix(inst)));
      lampGround.push(inst.p[1]);
    }
  };

  // The streamed city (public/map/tiles): base.glb (the ground and anything too big to tile), permanent; tiles around
  // the car stream in and out through the streamer, and the far layer's stand-ins (buildings' and map-edge fillers)
  // in coarser cells through a second one, on wider rings: past the fog, but the batches don't hold the whole world. A building's parts all sit in the tile of its centre (FarLayer.buildings[b].tile). Blocks until both spawns' rings are in (the loading screen).
  async function streamCity(set: TileSet) {
    const { manifest, far } = set;
    const names = manifest.modules;
    const hasLod = far.buildings.map((b) => b.lod !== null);
    const placements = function* () {
      for (const t of set.tiles.values()) yield* t.placements;
    };
    const kit: KitInfo = { names, module, far: farOf, cutout, ground, capacity, hasLod, hasMid: midOf(placements(), names, hasLod) };
    const render = createRender(scene, mats, far.buildings.map((b) => newBuilding(b.c)), kit, true);
    const baseTile = render.tile();
    if (manifest.base) drain(render.bespoke(baseTile, (await loader.loadAsync(tileFileUrl(manifest.base))).scene));
    render.show(baseTile);
    addLamps(names, placements());

    const rtiles = new Map<TileKey, RTile>();
    const cols = new Map<TileKey, RAPIER.Collider[]>();
    const infos = new Map(manifest.tiles.map((t) => [t.key, t]));
    const host: StreamHost<TileData> = {
      async fetch(key) {
        const info = infos.get(key)!;
        const [glb, col] = await Promise.all([
          info.hasGlb ? loader.loadAsync(tileUrl(key, '.glb')).then((g) => g.scene) : null,
          info.hasCol ? loader.loadAsync(tileUrl(key, '_col.glb')).then((g) => g.scene) : null,
        ]);
        return { tile: set.tiles.get(key)!, glb, col };
      },
      *build(key, d) {
        const t = render.tile();
        rtiles.set(key, t);
        // The far layer already holds the stand-ins: skip a tile placement only if it repeats its building's own.
        yield* render.place(t, d.tile.placements, (inst, _i, name) => (isFarLod(inst) || remake?.hides(name, inst) ? 'skip' : 'part'));
        if (d.glb) {
          remake?.cut(d.glb);
          yield* render.bespoke(t, d.glb);
        }
      },
      show: (key) => render.show(rtiles.get(key)!),
      unload(key) {
        const t = rtiles.get(key);
        if (!t) return;
        render.unload(t);
        rtiles.delete(key);
      },
      *colliders(key, d) {
        const out: RAPIER.Collider[] = [];
        cols.set(key, out);
        if (d.col) yield* buildColliders(world, d.col, out);
        yield* posts(world, kit, d.tile.placements, out);
      },
      dropColliders(key) {
        for (const c of cols.get(key) ?? []) world.removeCollider(c, false);
        cols.delete(key);
      },
    };
    const isFarLod = (inst: Placement) => {
      const lod = inst.b === undefined ? null : far.buildings[inst.b]?.lod;
      return !!lod && lod.m === inst.m && lod.p[0] === inst.p[0] && lod.p[1] === inst.p[1] && lod.p[2] === inst.p[2];
    };
    const small = new URLSearchParams(location.search).get('ring') === 'small';
    const fogRing = () => ((scene.fog as THREE.Fog | null)?.far ?? 340) + BUILDING_PAST_FOG + RING_LEAD;
    const rings = (): Rings => {
      const load = small ? RING_SMALL : fogRing();
      return { load, keep: load + RING_KEEP, ahead: RING_AHEAD, col: COL_RING, colAhead: COL_AHEAD, colKeep: COL_KEEP };
    };
    // Far cells: the full render ring even with ?ring=small (they cover whatever tiles aren't in), never colliders.
    // Whatever the building chunks can show (fog far + BUILDING_PAST_FOG of the camera) is RING_LEAD inside it.
    const farRings = (): Rings => {
      const load = fogRing();
      return { load, keep: load + RING_KEEP, ahead: RING_AHEAD, col: -1, colAhead: 0, colKeep: 0 };
    };
    const fc = farCells(set);
    const fcTiles = new Map<TileKey, RTile>();
    const farHost: StreamHost<FarCell> = {
      fetch: async (key) => fc.cells.get(key)!,
      *build(key, c) {
        const t = render.tile();
        fcTiles.set(key, t);
        yield* render.place(t, c.standIns, (inst, _i, name) => (remake?.hides(name, inst) ? 'skip' : 'standIn'));
        yield* render.place(t, c.fillers, (inst, _i, name) => (remake?.hides(name, inst) ? 'skip' : 'part')); // no building: drawn whenever their cell is in
      },
      show: (key) => render.show(fcTiles.get(key)!),
      unload(key) {
        const t = fcTiles.get(key);
        if (!t) return;
        render.unload(t);
        fcTiles.delete(key);
      },
      *colliders() {},
      dropColliders() {},
    };
    physics = world;
    const s = (streamer = createStreamer(manifest, host, rings));
    // Cells load 400+ m out, unseen: a smaller budget beside the tiles'.
    const fs = (farStreamer = createStreamer(fc.manifest, farHost, farRings, FAR_BUDGET));
    primeStreet = remake?.prime;
    await Promise.all([s.prime(map.spawn.x, map.spawn.z), fs.prime(map.spawn.x, map.spawn.z), remake?.prime(map.spawn.x, map.spawn.z)]);
    await Promise.all([s.prime(map.ftue.spawn.x, map.ftue.spawn.z), fs.prime(map.ftue.spawn.x, map.ftue.spawn.z), remake?.prime(map.ftue.spawn.x, map.ftue.spawn.z)]);
    render.reserve(); // streaming headroom, once, still behind the loading screen
    s.stats.slowest = { ms: 0, what: '' };

    (window as unknown as { __stream: unknown }).__stream = Object.assign(s.stats, { ring: small ? 'small' : 'normal', batches: render.info, far: fs.stats });

    // Once per frame (post may render several passes): stream around the focus, upload the touched rows, then cull.
    // The ?perf bench drives frames from a MessageChannel, where the timeline time stands still: hence the wall clock.
    const cam = { x: 0, z: 0, vx: 0, vz: 0, t: 0 };
    let frame: CSSNumberish | null = null;
    scene.onBeforeRender = (renderer, _s, camera) => {
      thinPx.value = (renderer.getRenderTarget()?.height ?? renderer.domElement.height) / 2;
      const now = document.timeline.currentTime;
      const t = performance.now();
      if (now !== frame || t - cam.t > 8) {
        frame = now;
        const dt = (t - cam.t) / 1000;
        const { x, z } = camera.position;
        // Camera velocity, smoothed; a jump (cut, teleport) resets it.
        if (dt > 0 && dt < 0.5 && Math.hypot(x - cam.x, z - cam.z) < 50) {
          cam.vx += ((x - cam.x) / dt - cam.vx) * 0.1;
          cam.vz += ((z - cam.z) / dt - cam.vz) * 0.1;
        } else cam.vx = cam.vz = 0;
        cam.x = x;
        cam.z = z;
        cam.t = t;
        if (t - focus.at < FOCUS_STALE) streamAt(focus.x, focus.z, focus.vx, focus.vz);
        else streamAt(x, z, cam.vx, cam.vz);
      }
      remake?.update(camera);
      render.cull(camera);
      render.flush(renderer); // after cull: this frame's fades
    };
  }

  if (set) await streamCity(set);
  else {
    const [city, col, layout] = mono!;
    // Only buildings that have a stand-in swap; the rest (sanayi sheds and yards) stay on the normal culling.
    const lb = layout.buildings ?? [];
    const hasLod = lb.map((b) => b.lod >= 0);
    const standIns = new Set(lb.map((b) => b.lod));
    const kit: KitInfo = { names: layout.modules, module, far: farOf, cutout, ground, capacity, hasLod, hasMid: midOf(layout.instances, layout.modules, hasLod) };
    const render = createRender(scene, mats, lb.map((b) => newBuilding(b.c)), kit, false);
    const all = render.tile();
    drain(render.place(all, layout.instances, (_inst, index) => (standIns.has(index) ? 'standIn' : 'part')));
    drain(render.bespoke(all, city.scene));
    render.show(all);
    scene.onBeforeRender = (renderer, _s, camera) => {
      thinPx.value = (renderer.getRenderTarget()?.height ?? renderer.domElement.height) / 2;
      render.cull(camera);
      render.flush(renderer);
    };
    drain(buildColliders(world, col.scene, []));
    drain(posts(world, kit, layout.instances, []));
    addLamps(layout.modules, layout.instances);
  }

  lightHooks.push((lp) => {
    (mats.kit as THREE.MeshStandardMaterial).emissiveIntensity = lp.glow;
    (mats.leaf as THREE.MeshStandardMaterial).emissiveIntensity = lp.glow;
    (mats.kit2 as THREE.MeshStandardMaterial).emissiveIntensity = lp.glow * KIT2_GLOW;
    (mats.signs as THREE.MeshStandardMaterial).emissiveIntensity = SIGN_GLOW * (1 + lp.glow);
    (mats.lm as THREE.MeshStandardMaterial).emissiveIntensity = LM_GLOW * lp.glow;
  });

  // Known limit at European-side scale: one catch floor ±2 km around the origin.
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
  buildStreetSigns(scene, mb, solid, graph.map);
  const signPosts = new THREE.Mesh(mb.build(), worldMaterial);
  signPosts.castShadow = signPosts.receiveShadow = true;
  scene.add(signPosts);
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
function post(world: RAPIER.World, parts: Part[], matrix: THREE.Matrix4, rot: THREE.Quaternion, scale: THREE.Vector3, table: boolean): RAPIER.Collider | null {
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
    // The freestanding tea table no longer duplicates the two stools in
    // its mesh. Retain the original clearance with one collider per set.
    if (table) {
      box.min.x = Math.min(box.min.x, -.72);
      box.max.x = Math.max(box.max.x, .72);
    }
    box.max.y = minY + POST_HEIGHT;
    postBoxes.set(parts, box);
  }
  if (box.isEmpty()) return null;
  const c = box.getCenter(new THREE.Vector3()).applyMatrix4(matrix);
  const h = box.getSize(new THREE.Vector3()).multiplyScalar(0.5).multiply(scale);
  return world.createCollider(
    RAPIER.ColliderDesc.cuboid(Math.max(h.x, 0.06), h.y, Math.max(h.z, 0.06))
      .setTranslation(c.x, c.y, c.z)
      .setRotation(rot)
      .setFriction(0.2)
      .setCollisionGroups(THIN_GROUPS),
  );
}
