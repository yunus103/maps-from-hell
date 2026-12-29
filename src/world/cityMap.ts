import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { GLTFLoader, type GLTF } from 'three/addons/loaders/GLTFLoader.js';
import type { Track } from '../track';
import type { Traps } from '../game/types';
import type { MapData } from './mapData';
import { gltfLoader } from '../gltf';
import { MAP_DIR } from './mapSelect';
import { THIN_GROUPS } from '../block';
import { MeshBuilder } from '../meshBuilder';
import { swatchUV, worldMaterial } from '../palette';
import { MOBILE, QUALITY, ULTRA, ULTRA_FOG } from '../quality';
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
import { houseBox, lookBehind, occlusion, pack, unpack, type Group, type House, type Pack } from './tiles/occlusion';
import { PAINT_THIN, SHADE, SUN, paintMaterials, paintedLight, type PaintCls } from './paintKit';
import { groundMaterial } from './groundLook';
import { createGroundSplit, type GroundSplit } from './tiles/groundSplit';
import { BESPOKE_TRIS, CHUNK, attr, cellKey, chunkCut, colMesh, colShapes, cutoutOf, meshParts, punch, rawMesh, tileParts, type Cls, type ColMesh, type Cutout, type Geo, type Palette, type RawMesh, type Shape, type TileBuild } from './tiles/tileGeometry';
import { createTileWorkers } from './tiles/tileWorker';
import { kitKind } from './kitNames';
import { createPilotStreet, PILOT_FILES } from './pilotStreet';
import { joinLater, prefetch, within } from '../net/files';
import { landmarkMaterial, loadLandmarkAtlas } from './landmarkAtlas';
import { allLater, laterDone, laterShare, pause, titled } from './tiles/pause';
import { bootProgress } from '../ui/boot';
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

// Cells this close stay drawn whichever way the camera looks: their shadows can still fall into view.
const NEAR_ALWAYS = 40;
const NOOK = 16; // m: loose things this close together hide behind the houses as one
const PACKS = 6; // cells told to the occlusion worker per frame
const FRUSTUM_PAD = 20; // cells just outside the view still cast their shadows into it
const HYSTERESIS = 1.1; // a shown category hides only this much past its range
const LOD_HYSTERESIS = 0.08; // ± around each tier boundary, so a building on the line doesn't flicker
const LOD_VIEW_PAD = 8; // m around a building's bounds that count as in view: a tier swap just off-screen stays unseen
// Tier and range changes in view cross-fade (screen-door dither, see fadeShader) over this long instead of popping.
// Changes out of view (a cell turning out of the frustum, a building behind the car) stay instant.
const FADE_S = 0.7;
const LOOK_SLACK = 6; // m of camera movement until a cell in view is checked for having left it (keeping it drawn is harmless)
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
// Low's 44 m prop range is shorter than one 64 m city cell. Large road meshes
// can keep the whole cell at full detail. Group loose props by placement instead,
// keeping all pieces and both LODs together. Buildings and occlusion keep their grid.
const PROP_CELL = 16;
const BUILDING_PAST_FOG = 30;
const TINT = 0.08; // ± per-building brightness jitter from the layout's tint seed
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
const POST_FLAT = 0.25; // m: what lies lower at a post's foot (a tree's grate) stops nobody

// Classify a kit once, not every placement on every visit to a streamed tile.
export function postKinds(names: string[]) {
  return names.map((name) => {
    const kind = kitKind(name);
    return POSTS.some((prefix) => kind.startsWith(prefix)) ? kind : null;
  });
}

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

let cone: { [name: string]: THREE.IUniform } = {};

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
  ownAsphalt(kitMat, palette);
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
  // main.ts wraps the city's materials in the see-through cone (chaseCamera.ts) later: its uniforms show up here.
  const compile = mats.p.onBeforeCompile.bind(mats.p);
  mats.p.onBeforeCompile = (shader, renderer) => {
    compile(shader, renderer);
    cone = shader.uniforms;
  };
  return mats;
}

// Per-instance LOD fade, read from the batch colour's alpha (CityBatch.setFade): 1 = opaque, f in (0, 1) = fading in,
// -f = fading out; from 2 up (in) and -2 down (out) it is the clock time the fade began at, so a running fade costs no
// texture upload (they were 60 a frame). Fragments are discarded on a screen-space noise threshold (stays opaque: no sorting, no blending),
// the fading-out side on the inverted threshold, so a building's two tiers cross-fading in step cover each pixel
// exactly once. The colour's rgb still tints; its alpha no longer reaches diffuse alpha. Shadow maps use three's
// depth material, which ignores the fade: during a swap both tiers cast, and as the depth map is binary their
// near-identical silhouettes read as one shadow (swaps happen past ~45 m, mostly outside the 42 m shadow extent).
const fadeClock = { value: 2 + FADE_S }; // s, stepped with the fades
function fadeShader(m: THREE.Material, cls: string) {
  const prev = m.onBeforeCompile.bind(m);
  m.onBeforeCompile = (shader, renderer) => {
    prev(shader, renderer);
    shader.uniforms.fadeClock = fadeClock;
    shader.vertexShader = shader.vertexShader
      .replace('#include <color_pars_vertex>', '#include <color_pars_vertex>\nuniform float fadeClock;\nvarying float vCityFade;')
      .replace(
        '#include <color_vertex>',
        THREE.ShaderChunk.color_vertex.replace(
          'vColor *= getBatchingColor( getIndirectIndex( gl_DrawID ) );',
          'vec4 cityBatch = getBatchingColor( getIndirectIndex( gl_DrawID ) );\n\tvColor.rgb *= cityBatch.rgb;\n\tvCityFade = cityBatch.a;\n\tvColor.a = 1.0;' +
            `if (abs(vCityFade) >= 2.0) vCityFade = clamp((fadeClock - abs(vCityFade)) / ${FADE_S.toFixed(2)}, 0.0, 1.0) - (vCityFade < 0.0 ? 1.0 : 0.0);`,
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

// The asphalt cell repeats every few metres along a road; from afar its mips and anisotropic taps reached the light
// cells next to it, bright hairlines across the road. It repeats as a texture of its own instead.
const ASPHALT = { u: 0, v: 0.25, w: 0.5, h: 0.25 }; // of the kit palette

function ownAsphalt(m: THREE.MeshStandardMaterial, palette: THREE.Texture) {
  const img = palette.image as ImageBitmap;
  const canvas = document.createElement('canvas');
  canvas.width = img.width * ASPHALT.w;
  canvas.height = img.height * ASPHALT.h;
  canvas.getContext('2d')!.drawImage(img, -img.width * ASPHALT.u, -img.height * ASPHALT.v);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = palette.colorSpace;
  tex.flipY = false;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.anisotropy = QUALITY.anisotropy;
  m.onBeforeCompile = (shader) => {
    shader.uniforms.asphaltMap = { value: tex };
    // told by a corner of the triangle: at its edges antialiasing takes UVs from a little outside of it
    shader.vertexShader = shader.vertexShader
      .replace('#include <uv_pars_vertex>', '#include <uv_pars_vertex>\nflat varying vec2 vCorner;')
      .replace('#include <uv_vertex>', '#include <uv_vertex>\nvCorner = vMapUv;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <map_pars_fragment>', '#include <map_pars_fragment>\nuniform sampler2D asphaltMap;\nflat varying vec2 vCorner;')
      .replace('#include <map_fragment>', `vec4 sampledDiffuseColor = texture2D(map, vMapUv);
        const vec2 CELL = vec2(${ASPHALT.u.toFixed(3)}, ${ASPHALT.v.toFixed(3)}), CELL_SIZE = vec2(${ASPHALT.w.toFixed(3)}, ${ASPHALT.h.toFixed(3)});
        vec2 cell = (vMapUv - CELL) / CELL_SIZE, cellX = dFdx(cell), cellY = dFdy(cell);
        bool asphalt = vCorner == clamp(vCorner, CELL, CELL + CELL_SIZE);
        if (asphalt) sampledDiffuseColor = textureGrad(asphaltMap, cell, cellX, cellY);
        diffuseColor *= sampledDiffuseColor;`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\nif (asphalt) totalEmissiveRadiance = vec3(0.0);');
  };
  m.customProgramCacheKey = () => 'city-kit';
}

// Where the palette is see-through, read from its alpha, so no atlas layout is baked in here.
function paletteOf(tex: THREE.Texture): Palette {
  const img = tex.image as ImageBitmap;
  const canvas = document.createElement('canvas'); // not an OffscreenCanvas: Safari has had those only since 16.4
  canvas.width = img.width;
  canvas.height = img.height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!; // read back once: no need for the GPU
  ctx.drawImage(img, 0, 0);
  const { data, width, height } = ctx.getImageData(0, 0, img.width, img.height);
  // Only one bit of the atlas is needed after startup, even for streamed tiles.
  const mask = new Uint8Array(Math.ceil(width * height / 8));
  for (let i = 0; i < width * height; i++) if (data[i * 4 + 3] < 250) mask[i >> 3] |= 1 << (i & 7);
  return { mask, width, height };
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

const geoOf = (g: THREE.BufferGeometry): Geo => ({
  attrs: Object.fromEntries(Object.entries(g.attributes).map(([name, a]) => [name, attr(a.array as Float32Array, a.itemSize)])),
  index: g.index!.array as Uint32Array,
});
function geometryOf({ attrs, index, box, sphere }: Geo): THREE.BufferGeometry {
  const g = new THREE.BufferGeometry();
  for (const name of Object.keys(attrs)) g.setAttribute(name, new THREE.BufferAttribute(attrs[name].array, attrs[name].size, !(attrs[name].array instanceof Float32Array)));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  if (box) g.boundingBox = new THREE.Box3(new THREE.Vector3(box[0], box[1], box[2]), new THREE.Vector3(box[3], box[4], box[5]));
  if (sphere) g.boundingSphere = new THREE.Sphere(new THREE.Vector3(sphere[0], sphere[1], sphere[2]), sphere[3]);
  return g;
}

type Part = { cls: Cls; geo: THREE.BufferGeometry };

// The meshes under `root`, in its frame.
function rawMeshes(root: THREE.Object3D): RawMesh[] {
  root.updateMatrixWorld(true);
  const inv = root.matrixWorld.clone().invert();
  const out: RawMesh[] = [];
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const geo = geoOf(standard(mesh.geometry, new THREE.Matrix4().multiplyMatrices(inv, mesh.matrixWorld)));
    out.push(rawMesh(mesh.name, (mesh.material as THREE.Material).name, geo));
  });
  return out;
}

// Those of a kit module, sorted by material class.
export function partsOf(root: THREE.Object3D, cutout: Cutout): Part[] {
  const parts: { cls: Cls; geo: Geo }[] = [];
  for (const mesh of rawMeshes(root)) drain(meshParts(mesh, cutout, parts));
  return parts.map(({ cls, geo }) => ({ cls, geo: geometryOf(geo) }));
}

// ---------- Render ----------

// slot: index in chunk.members[cat]; standIn: a building's K_lod stand-in (the far layer when streamed).
// fade: drawn opacity 0..1 (0 = hidden), dir: +1 fading in, -1 fading out, 0 settled.
type Entry = { batch: CityBatch; id: number; chunk: Chunk; cat: Cat; b: number; tier: number; tile: RTile; standIn: boolean; slot: number; fade: number; dir: number };
// groups: what is hidden or shown behind the houses as one (occlusion.ts), around: all of their bounds.
type Chunk = { ix: number; iz: number; box: THREE.Box3; padded: THREE.Box3; shown: boolean[]; members: Entry[][]; slack: number; reach: number; went: number; turned: number; groups: Loose[]; pack: Pack | null /* groups as occlusion.ts reads them, null = to make */ };
// slack: how far things in it (at most `reach` from the camera) can move past the camera until what it shows could
// change, since the camera had gone `went` metres and turned `turned` radians in all.
type Loose = Group<Entry> & { nook: boolean; houses: House[]; home: Chunk | null /* that has it in its groups */ };
// tile: the render tile holding its full / mid parts, null while not loaded (its stand-in then shows at every tier).
// bounds: all its parts' boxes (any tier): tiers go by the distance to its nearest point, not its centre, so a long
// block passing beside the camera keeps its detail. box: bounds + LOD_VIEW_PAD, for the in-view test.
// walls, farWalls (the stand-in's): what hides the city behind it, while no member is fading.
type Building = Loose & { x: number; z: number; tier: number /* 0 near, 1 mid, 2 far */; tile: RTile | null; box: THREE.Box3; farHouses: House[]; far: Entry | null /* its stand-in */ };
// The instances one streamed tile (or the whole monolithic city) inserted: hidden until the tile is live.
type RTile = { live: boolean; entries: Entry[]; slots: [CityBatch, number][]; buildings: Set<number>; loose: Set<Loose>; casters: THREE.Box3 };
type Role = 'part' | 'standIn' | 'skip';
type Capacity = { vertices: number; indices: number };
type KitInfo = { names: string[]; module(name: string): Part[]; far(name: string): Part[] | null; tools: () => { cutout: Cutout; ground: GroundSplit } /* tileGeometry.ts on this thread */; hasLod: boolean[]; hasMid: boolean[]; capacity: Partial<Record<Cls, Capacity>> };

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
// Street props and details (pots, crates, lamps, wires, posters) don't, though they share the batches (insert): they
// already carry baked contact blobs, and in the shadow pass they were a large share of the triangles for shadows
// nobody reads.
const GROUPS: [Cls, boolean][] = [['kit', true], ['ground', false], ['leaf', true], ['kit2', true], ['signs', false], ['shadow', false], ['lm', true],
  ['p', true], ['pleaf', true], ['pglass', false], ['pshop', false]];
const DRESSED: Cls[] = ['kit', 'kit2', 'p']; // have such props in them
const SLICE = 64; // placement inserts between budget checks
const IDENTITY = new THREE.Matrix4();
const PAINT_SET: Partial<Record<Cls, true>> = { p: true, pleaf: true, pglass: true, pshop: true };
const cell = (v: number) => Math.floor(v / CHUNK);
const newBuilding = (c: [number, number]): Building => ({ x: c[0], z: c[1], tier: 0, members: [], tile: null, bounds: new THREE.Box3(), box: new THREE.Box3(), houses: [], farHouses: [], far: null, nook: true, home: null });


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

// Beşiktaş on a phone: the most each batch holds anywhere on the map, base.glb included, rounded up. Measured by streaming
// along every road at 22 m/s. The batches are made at this size: growing them step by step to twice it at the title had
// every buffer copied and sent to the GPU up to 13 times over. Not a limit on what can be drawn, they still grow past it.
type Room = Capacity & { instances: number };
const MOBILE_ROOM: Partial<Record<Cls, Room>> = {
  kit: ULTRA ? { instances: 2300, vertices: 1_120_000, indices: 1_820_000 } : { instances: 2000, vertices: 1_400_000, indices: 2_220_000 },
  ground: ULTRA ? { instances: 1300, vertices: 620_000, indices: 960_000 } : { instances: 1024, vertices: 740_000, indices: 1_160_000 },
  lm: { instances: 1024, vertices: 250_000, indices: 340_000 },
  leaf: { instances: 1024, vertices: 50_000, indices: 66_000 },
  kit2: { instances: 1024, vertices: 20_000, indices: 30_000 },
  p: { instances: 40_000, vertices: 430_000, indices: 760_000 },
  pleaf: { instances: 8_200, vertices: 9_000, indices: 14_000 },
  pglass: { instances: 20_000, vertices: 24_000, indices: 36_000 },
  pshop: { instances: 3_600, vertices: 100_000, indices: 240_000 },
};
// Its slots come in intermediate sizes (batchPool.ts) where nearly every piece is a tile's own.
const FINE_SLOTS: Cls[] = ['ground', 'lm', 'leaf'];

// The city's BatchedMeshes and their culling. Instances are grouped in CHUNK cells; each frame the cells near the
// camera (and any still shown) are shown or hidden per category by view direction and distance, and buildings near
// enough to leave the far tier pick theirs. Streamed tiles insert into and delete from the same batches.
function createRender(scene: THREE.Scene, mats: Mats, buildings: Building[], kit: KitInfo, streamed: boolean) {
  const groups = GROUPS.slice();
  if (mats.plaster) groups.push(['plaster', true]);
  const batches = groups.map(([cls, cast]) => {
    const room = MOBILE && streamed && MAP_DIR === 'map/besiktas/' ? MOBILE_ROOM[cls] : undefined;
    const b = new CityBatch(mats[cls]!, cls !== 'signs' && cls !== 'shadow', streamed,
      cast ? kit.capacity[cls] : undefined, !!room && FINE_SLOTS.includes(cls), QUALITY.direct, ULTRA ? ULTRA_FOG + 12 : Infinity, room);
    const m = b.mesh;
    m.name = `city-${cls}${cast || cls === 'leaf' ? '' : '-nocast'}`;
    m.castShadow = cast;
    m.receiveShadow = cls !== 'shadow';
    if (cls === 'shadow') m.renderOrder = 1;
    scene.add(m);
    return b;
  });
  const batchOf = (cls: Cls) => batches[groups.findIndex(([c]) => c === cls)];
  const dressed = new Set(DRESSED.map(batchOf));

  const chunks = new Map<number, Chunk>();
  const propCells = new Map<number, Chunk>();
  let propRoom = 0, propReach = 0, propWent = 0, propTurned = 0;
  const cells: Chunk[] = []; // main grid, for the walk every frame
  // Per building: the metres the camera can go before its tier could change, whichever way it looks (0 = check every
  // frame), and from where (x, z).
  const tierRoom = new Float64Array(buildings.length);
  const tierFrom = new Float64Array(buildings.length * 2);
  const sphere = new THREE.Sphere();
  const box = new THREE.Box3();
  const color = new THREE.Color();

  // Shows or hides e as visible() says: smooth = a dithered fade over FADE_S (stepFades), else at once.
  const fading = new Set<Entry>();
  function settle(e: Entry) {
    if (e.dir === 0) return;
    fading.delete(e);
    e.dir = 0;
  }
  function apply(e: Entry, smooth: boolean) {
    const v = visible(e);
    if (!smooth || !FADE || cut) {
      if (e.dir !== 0) {
        settle(e);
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
    e.batch.setFade(e.id, dir * (fadeClock.value - (v ? e.fade : 1 - e.fade) * FADE_S));
    fading.add(e);
  }

  function stepFades(dt: number) {
    const step = dt / FADE_S;
    fadeClock.value += dt;
    for (const e of fading) {
      e.fade = Math.min(Math.max(e.fade + e.dir * step, 0), 1);
      if (e.fade === 1 || e.fade === 0) {
        if (e.fade === 0) {
          e.batch.mesh.setVisibleAt(e.id, false);
          e.batch.setFade(e.id, 1);
          // A respawn can leave the fallback's solid shadow over the
          // detailed facade even after the screen-door transition ended.
          if (e.standIn && e.b >= 0 && buildings[e.b].tier === 0) staticCastersChanged(scene, buildings[e.b].bounds);
        }
        settle(e);
      }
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

  function chunkAt(x: number, z: number, prop = false) {
    const grid = prop ? propCells : chunks;
    const ix = prop ? Math.floor(x / PROP_CELL) : cell(x), iz = prop ? Math.floor(z / PROP_CELL) : cell(z);
    const key = cellKey(ix, iz);
    let c = grid.get(key);
    if (!c) {
      c = { ix, iz, box: new THREE.Box3(), padded: new THREE.Box3(), shown: [false, false, false], members: [[], [], []], slack: 0, reach: 0, went: 0, turned: 0, groups: [], pack: null };
      grid.set(key, c);
      if (!prop) cells.push(c);
    }
    return c;
  }

  // Loose instances hide in groups of a NOOK, big ones (a stretch of road, a house of the map's edge) each on its own.
  const nooks = new Map<number, Loose>();
  function looseGroup(at: THREE.Box3, alone: boolean): Loose {
    const x = (at.min.x + at.max.x) / 2, z = (at.min.z + at.max.z) / 2;
    const nook = !alone && Math.max(at.max.x - at.min.x, at.max.z - at.min.z) <= NOOK;
    const key = (Math.floor(x / NOOK) + 32768) * 65536 + Math.floor(z / NOOK) + 32768;
    let g = nook ? nooks.get(key) : undefined;
    if (!g) {
      g = { bounds: new THREE.Box3(), members: [], houses: [], nook, home: chunkAt(x, z) };
      if (nook) nooks.set(key, g);
      g.home!.groups.push(g);
    }
    return g;
  }

  function insert(tile: RTile, batch: CityBatch, geoId: number, geo: THREE.BufferGeometry, matrix: THREE.Matrix4, tint: number | undefined, cat: Cat, b: number, tier: number, standIn: boolean, paint?: number, alone = false, propCell?: Chunk) {
    const cast = batch.mesh.castShadow && (cat === Cat.Building || !dressed.has(batch));
    const id = batch.add(geoId, matrix, paint !== undefined ? color.setHex(paint) : tint === undefined ? null : color.setScalar(1 + (tint * 2 - 1) * TINT), cast);
    if (!geo.boundingSphere) geo.computeBoundingSphere();
    sphere.copy(geo.boundingSphere!).applyMatrix4(matrix);
    const c = propCell ?? chunkAt(sphere.center.x, sphere.center.z);
    c.box.union(sphere.getBoundingBox(box));
    if (cast) tile.casters.union(box);
    c.padded.copy(c.box).expandByScalar(FRUSTUM_PAD);
    c.slack = 0;
    if (propCell) propRoom = 0;
    const e: Entry = { batch, id, chunk: c, cat, b, tier, tile, standIn, slot: c.members[cat].length, fade: 0, dir: 0 };
    c.members[cat].push(e);
    tile.entries.push(e);
    if (!geo.boundingBox) geo.computeBoundingBox();
    box.copy(geo.boundingBox!).applyMatrix4(matrix);
    const g = b >= 0 ? buildings[b] : looseGroup(box, alone);
    if (!g.home) (g.home = chunkAt(buildings[b].x, buildings[b].z)).groups.push(g);
    g.bounds.union(box);
    g.members.push(e);
    if (b < 0) tile.loose.add(g);
    else {
      const B = buildings[b];
      B.box.copy(B.bounds).expandByScalar(LOD_VIEW_PAD);
      tierRoom[b] = 0;
      // A stand-in's tile (a far-layer cell) lists its building too, so unloading the cell takes it out of members.
      if (standIn) {
        tile.buildings.add(b);
        B.far = e;
      } else if (B.tile !== tile) {
        B.tile = tile;
        tile.buildings.add(b);
      }
    }
    apply(e, false);
    return g;
  }

  // Kit placements into `tile`; yields the inserts done.
  function* place(tile: RTile, list: Placement[], role: (inst: Placement, index: number, name: string) => Role): Generator<number, void> {
    let n = 0;
    for (let index = 0; index < list.length; index++) {
      const inst = list[index];
      const name = kit.names[inst.m];
      const r = role(inst, index, name);
      if (r === 'skip') continue;
      const parts = kit.module(name);
      const matrix = placementMatrix(inst);
      const b = inst.b !== undefined && kit.hasLod[inst.b] ? inst.b : -1;
      // Parts of a building with a stand-in (balconies, cumbas, signs, wires...) live and swap with the building.
      const cat = b >= 0 ? Cat.Building : category(name);
      const tier = tierOf(kit, name, inst, b, r === 'standIn');
      const far = r !== 'standIn' ? kit.far(name) : null;
      const filler = b < 0 && name.startsWith('P_lod');
      const propCell = QUALITY.direct && b < 0 && (cat !== Cat.Building || far) && parts.length > 0
        ? chunkAt(inst.p[0], inst.p[2], true) : undefined;
      const put = (part: Part, t: number, cat: Cat) => {
        const batch = batchOf(part.cls);
        const painted = part.cls in PAINT_SET;
        return insert(tile, batch, batch.kit(part.geo), part.geo, matrix, painted ? undefined : inst.tint, cat, b, t, r === 'standIn', painted ? inst.c : undefined, filler, propCell);
      };
      for (const [i, part] of parts.entries()) {
        const g = put(part, far ? TIER.near : tier, far && b < 0 ? Cat.Prop : cat);
        if (filler && i === 0) houseBox(name, matrix, g.houses);
      }
      if (far) for (const part of far) put(part, TIER.mid, b >= 0 || /^P_(prop_(tree|lamp)|win)/.test(name) ? Cat.Building : Cat.Detail);
      if (b >= 0) houseBox(name, matrix, r === 'standIn' ? buildings[b].farHouses : buildings[b].houses);
      n += parts.length + (far?.length ?? 0);
      if (n >= SLICE) {
        yield n;
        n = 0;
      }
    }
    if (n) yield n;
  }

  // Bespoke world-space geometry (city.glb / a tile's glb): what the worker made of it, else made here, a mesh per step.
  function* bespoke(tile: RTile, meshes: RawMesh[], parts: TileBuild['parts'] = []): Generator<number, void> {
    for (let i = 0; ; i++) {
      for (const part of parts) {
        const geo = geometryOf(part.geo);
        const batch = batchOf(part.cls);
        const g = batch.bespoke(geo);
        tile.slots.push([batch, g]);
        insert(tile, batch, g, geo, IDENTITY, undefined, Cat.Building, -1, TIER.near | TIER.mid | TIER.far, false);
        yield 1 + geo.index!.count / 3 / BESPOKE_TRIS;
      }
      if (i === meshes.length) return;
      parts = [];
      yield* tileParts(meshes[i], kit.tools().cutout, kit.tools().ground, parts, ULTRA);
    }
  }

  const tile = (): RTile => ({ live: false, entries: [], slots: [], buildings: new Set(), loose: new Set(), casters: new THREE.Box3() });

  // Its groups' members are about to change.
  const changed = new Set<Chunk>(); // to pack
  function repack(t: RTile) {
    const stale = ({ home }: Loose) => {
      if (!home) return;
      if (home.pack) unpack(home.pack);
      home.pack = null;
      changed.add(home);
    };
    for (const b of t.buildings) stale(buildings[b]);
    t.loose.forEach(stale);
  }

  let shown = false; // a tile was, since the last flush
  // smooth: it comes in while the player looks on.
  function show(t: RTile, smooth = false) {
    t.live = shown = true;
    repack(t);
    staticCastersChanged(scene, t.casters);
    for (const e of t.entries) apply(e, smooth);
    for (const b of t.buildings) for (const e of buildings[b].members) if (e.standIn) apply(e, smooth);
  }

  function unload(t: RTile) {
    if (t.live) staticCastersChanged(scene, t.casters);
    t.live = false;
    repack(t);
    for (const e of t.entries) {
      settle(e);
      const list = e.chunk.members[e.cat];
      const last = list.pop()!;
      if (QUALITY.direct && !list.length && e.chunk.members.every(a => !a.length)) {
        const key = cellKey(e.chunk.ix, e.chunk.iz);
        if (propCells.get(key) === e.chunk) propCells.delete(key);
      }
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
      if (B.tile === t) {
        B.tile = null;
        B.houses = [];
      }
      if (B.far?.tile === t) {
        B.far = null;
        B.farHouses = [];
      }
      for (const e of B.members) apply(e, false);
    }
    for (const g of t.loose) {
      g.members = g.members.filter((e) => e.tile !== t);
      if (g.nook || g.members.length) continue;
      const list = g.home!.groups;
      list.splice(list.indexOf(g), 1);
    }
    t.entries = [];
    t.slots = [];
    t.loose.clear();
    t.buildings.clear();
  }

  // ----- culling -----
  const frustum = new THREE.Frustum();
  const pm = new THREE.Matrix4();
  const ranges = [0, DETAIL_RANGE * QUALITY.detailRange, PROP_RANGE * QUALITY.detailRange];
  let last = 0;
  let cut = false; // the camera jumped this frame (teleport, respawn): every change is instant
  const eye = new THREE.Vector3();
  // How far the camera has gone (m) and turned (rad) in all.
  let went = 0;
  let turned = 0;
  const looked = new THREE.Quaternion();
  const looks = new THREE.Quaternion();
  let lens = 0; // its half view angles, both together
  let fogFar = 0;

  function setTier(b: number) {
    const B = buildings[b];
    const { min, max } = B.bounds;
    const d = Math.hypot(Math.max(min.x - eye.x, 0, eye.x - max.x), Math.max(min.z - eye.z, 0, eye.z - max.z));
    const inView = frustum.intersectsBox(B.box);
    const t = nextTier(B.tier, d, inView);
    tierRoom[b] = Math.max(tierSlack(t, d), 0);
    tierFrom[b * 2] = eye.x;
    tierFrom[b * 2 + 1] = eye.z;
    if (t === B.tier) return;
    B.tier = t;
    // Swaps in (padded) view fade, including one turning into view at a screen edge; out of view: instant.
    for (const e of B.members) apply(e, inView);
  }

  // How far outside the frustum a box is (m), < 0 = not outside.
  function outside(b: THREE.Box3) {
    let most = -1;
    for (const { normal: n, constant } of frustum.planes) {
      most = Math.max(most, -(n.x * (n.x > 0 ? b.max.x : b.min.x) + n.y * (n.y > 0 ? b.max.y : b.min.y) + n.z * (n.z > 0 ? b.max.z : b.min.z) + constant));
    }
    return most;
  }

  function setChunk(c: Chunk) {
    // A cell can now host just the occlusion groups of nearby prop cells.
    // Its empty bounds can't provide a finite reach. insert() resets slack.
    if (c.box.isEmpty()) {
      c.slack = Infinity;
      return;
    }
    const d = c.box.distanceToPoint(eye);
    const out = outside(c.padded);
    const look = d < NEAR_ALWAYS || out < 0;
    // Not looked at, it shows nothing; to show something it must also be in range.
    let slack = look ? LOOK_SLACK : Math.max(Math.min(d - NEAR_ALWAYS, out), d - ranges[Cat.Building]);
    for (let cat = 0; cat < 3; cat++) {
      const want = look && d < ranges[cat] * (c.shown[cat] ? HYSTERESIS : 1);
      if (look) slack = Math.min(slack, Math.abs(d - ranges[cat] * (want ? HYSTERESIS : 1)));
      if (want === c.shown[cat]) continue;
      c.shown[cat] = want;
      // Changes in (padded) view fade; turning out of it is unseen, so instant.
      for (const e of c.members[cat]) apply(e, look);
      if (cat !== Cat.Prop) continue;
      for (const list of [c.members[Cat.Building], c.members[Cat.Detail]]) for (const e of list) if (e.b < 0 && e.tier === TIER.mid) apply(e, look);
    }
    c.slack = slack;
    c.reach = c.padded.distanceToPoint(eye) + c.padded.min.distanceTo(c.padded.max);
    c.went = went;
    c.turned = turned;
  }

  function cull(camera: THREE.Camera) {
    const now = performance.now();
    const dt = Math.min(Math.max(now - last, 0) / 1000, 0.1);
    last = now;
    const step = eye.distanceTo(camera.position);
    cut = step > CUT;
    eye.copy(camera.position);
    frustum.setFromProjectionMatrix(pm.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const fog = (scene.fog as THREE.Fog).far;
    const p = camera.projectionMatrix.elements;
    const wide = Math.atan(1 / p[0]) + Math.atan(1 / p[5]);
    went += step + Math.abs(fog - fogFar);
    turned += looked.angleTo(looks.setFromRotationMatrix(camera.matrixWorld)) + Math.abs(wide - lens);
    looked.copy(looks);
    lens = wide;
    fogFar = fog;
    const { x, z } = eye;
    for (let b = 0; b < tierRoom.length; b++) {
      const dx = x - tierFrom[b * 2], dz = z - tierFrom[b * 2 + 1];
      if (dx * dx + dz * dz >= tierRoom[b] * tierRoom[b]) setTier(b);
    }
    ranges[Cat.Building] = fog + BUILDING_PAST_FOG;
    for (const c of cells) if (cut || went - c.went + (turned - c.turned) * c.reach >= c.slack) setChunk(c);
    // Avoid scanning the finer grid while stationary. The smallest remaining
    // slack and largest reach bound every cell's motion until the next scan.
    if (propCells.size && (cut || went - propWent + (turned - propTurned) * propReach >= propRoom)) {
      propRoom = Infinity;
      propReach = 0;
      for (const c of propCells.values()) {
        let room = c.slack - (went - c.went + (turned - c.turned) * c.reach);
        if (cut || room <= 0) {
          setChunk(c);
          room = c.slack;
        }
        propRoom = Math.min(propRoom, room);
        propReach = Math.max(propReach, c.reach);
      }
      propWent = went;
      propTurned = turned;
    }
    stepFades(dt);
    let packs = 0;
    if (occlusion.on) for (const c of changed) {
      if (packs++ === PACKS) break;
      changed.delete(c);
      c.pack = pack(c.groups, c.groups.flatMap(housesOf));
    }
    lookBehind(eye, cone.uCutOn?.value > 0 ? target.copy(cone.uCutTarget.value).applyMatrix4(camera.matrixWorld) : null, ranges[Cat.Building] * HYSTERESIS + 2 * CHUNK);
  }
  const target = new THREE.Vector3();
  // Those that stand right now. One changes between its versions by a dither that leaves no holes.
  const housesOf = (g: Loose) => {
    const B = g as Building;
    return !B.farHouses || B.tile?.live ? g.houses : B.far?.tile.live ? B.farHouses : [];
  };

  return {
    tile,
    place,
    bespoke,
    show,
    unload,
    cull,
    flush(renderer: THREE.WebGLRenderer) {
      for (const b of batches) b.flush(renderer, shown);
      shown = false;
    },
    reserve: () => batches.forEach((b) => b.reserve()),
    // An empty batch would warm up another program than the one it needs later: each gets one module of its class.
    *seed(): Generator<void> {
      const empty = new Set(batches.flatMap((b, i) => (b.live ? [] : [i])));
      for (const name of kit.names) {
        if (!empty.size) return;
        for (const { cls, geo } of kit.module(name)) {
          for (const i of empty) if ((groups[i][0] === 'leaf' ? 'kit' : groups[i][0]) === cls && empty.delete(i)) batches[i].kit(geo);
        }
        yield;
      }
    },
    info: () => batches.map((b) => ({ batch: b, name: b.mesh.name, instances: b.live, max: b.mesh.maxInstanceCount, grows: b.grows })),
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

// The collision meshes under `root`.
function colMeshes(root: THREE.Object3D): ColMesh[] {
  root.updateMatrixWorld(true);
  const out: ColMesh[] = [];
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const geo = geoOf(standard(mesh.geometry, mesh.matrixWorld));
    out.push(colMesh(mesh.name, geo.attrs.position.array as Float32Array, geo.index));
  });
  return out;
}

function* buildColliders(world: RAPIER.World, meshes: ColMesh[], out: RAPIER.Collider[], shapes: Shape[] = []): Generator<number, void> {
  for (let i = 0; ; i++) {
    let pending = 0;
    for (const { pos, index, seams, thin, friction } of shapes) {
      const desc = index ? RAPIER.ColliderDesc.trimesh(pos, index, seams ? RAPIER.TriMeshFlags.FIX_INTERNAL_EDGES : undefined) : RAPIER.ColliderDesc.convexHull(pos)!;
      if (friction !== undefined) desc.setFriction(friction);
      if (thin) desc.setCollisionGroups(THIN_GROUPS);
      out.push(world.createCollider(desc));
      pending++;
      if (index || pending === 8) {
        yield pending;
        pending = 0;
      }
    }
    if (pending) yield pending;
    if (i === meshes.length) return;
    shapes = [];
    yield* colShapes(meshes[i], shapes);
  }
}

// Post colliders of the placements' street clutter (POSTS).
export function* posts(world: RAPIER.World, kit: KitInfo, kinds: (string | null)[], list: Placement[], out: RAPIER.Collider[]): Generator<number, void> {
  let n = 0, scanned = 0;
  for (const inst of list) {
    // Give the streamer a deadline check even in dense blocks with very few actual obstacles.
    if (scanned === 128 || n === 16) {
      yield n;
      scanned = n = 0;
    }
    scanned++;
    const kind = kinds[inst.m];
    if (!kind) continue;
    const parts = kit.module(kit.names[inst.m]);
    if (!parts.length) continue;
    const matrix = placementMatrix(inst);
    // Grounded pieces may lean with a hill. The three-metre obstruction
    // must stay vertical above its footprint, clear of the driving lane.
    if (inst.r[0] || inst.r[2]) {
      scratch.q.set(0, inst.r[1], 0, inst.r[3]).normalize();
      matrix.compose(scratch.p, scratch.q, scratch.s);
    }
    const c = post(world, parts, matrix, scratch.q, scratch.s, kind === 'K_tea_table');
    if (c) {
      out.push(c);
      n++;
    }
  }
  if (n) yield n;
}

function drain<T>(g: Generator<unknown, T>): T {
  for (;;) {
    const r = g.next();
    if (r.done) return r.value;
  }
}
// As drain, letting the page breathe between the steps.
async function steps(g: Generator<unknown, void>) {
  while (!g.next().done) await pause();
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
const RING_KEEP = ULTRA ? 64 : 96;
const RING_AHEAD = 3;
const RING_SMALL = 80;
const FAR_BUDGET = { ms: 1, inserts: 600 }; // per frame for far-layer cells
const DETAIL_SPARE = 25; // m: what a car covers while the frames catch up with the detail
const PRIME_PAST_FOG = 15; // m of the ring built before the first frame, past the fog
const FIRST_REACH = 1; // m: the tile the car stands on, all that is built before the title
const AHEAD = ULTRA ? 6 : MOBILE ? 10 : 12; // tiles, each can start a mesh and a collision download
const PRIME_FETCHES = MOBILE ? AHEAD : Infinity;
const PRIME_SHARE = 0.8; // of the wait for a drive: the tiles, the rest are the later() jobs
const PRIME_FROM = 0.3, PRIME_TO = 0.58; // of the boot screen's bar
// Collider ring: COL_RING m around the car plus a capsule COL_AHEAD s along its velocity; COL_KEEP hysteresis.
const COL_RING = 48;
const COL_AHEAD = 2.5;
const COL_KEEP = 48;
const FOCUS_STALE = 500; // ms without cityStream.focus() before the stream follows the camera instead
const STALL_MS = 100; // no render this long (hidden or 0×0 window) while physics runs: focus() streams instead
const QUERY_DT = 1e-9;

// built: by a worker, null = the page does it, from the meshes.
type TileData = { tile: Tile; meshes: RawMesh[]; cols: ColMesh[]; built: TileBuild | null };

let streamer: Streamer | null = null;
let primeStreet: ((x: number, z: number) => Promise<void>) | undefined; // the hand-built street's geometry (pilotStreet.ts)
let reserve = () => {};
let primeReach = () => 0; // m: how far around the car the city has to stand before a drive
// Past the mid tier a building is its stand-in: the tiles there need only their outline (streamer.ts) for that.
const primeDetail = () => QUALITY.midDistance * (1 + LOD_HYSTERESIS) + DETAIL_SPARE;
let turn = 0; // of placeAt: a fill behind the menu ends when the drive wants the city elsewhere, or already has it
let leaveNow = () => {};
let farStreamer: Streamer | null = null; // the far layer's cells (tileData.ts farCells)
let physics: RAPIER.World | null = null;
let lastStream = 0; // performance.now() of the last stream update
const focus = { x: 0, z: 0, vx: 0, vz: 0, at: -Infinity, streamed: false };
// Keep the destination pinned through the asynchronous prime. The old
// car still reports its position while a new district is downloading.
const pin = { x: 0, z: 0, on: false, loading: 1 }; // nothing streams behind the boot screen
void titled.then(() => pin.loading--);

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

// Runs `work` with the stream standing still, until it is done or the next leave(): what it waits for may never come.
// False in the second case.
async function holding(work: (live: () => boolean) => Promise<unknown>): Promise<boolean> {
  const mine = turn;
  const live = () => turn === mine;
  pin.loading++;
  try {
    await Promise.race([work(live), new Promise<void>((left) => (leaveNow = left))]);
    return live();
  } finally {
    pin.loading--;
  }
}

// The streamed city's hooks for main.ts; no-ops on the monolithic city.
export const cityStream = {
  prepareCut(point: { x: number; z: number } | null) {
    streamer?.prepareCut(point);
  },
  // The car's position and velocity, every physics frame; without it the stream follows the camera. Also streams
  // when rendering has stalled, so colliders keep up with a car the physics still moves.
  focus(x: number, z: number, vx: number, vz: number) {
    focus.x = x;
    focus.z = z;
    focus.vx = vx;
    focus.vz = vz;
    focus.at = performance.now();
    pin.on = false;
    focus.streamed = !!streamer && !pin.loading && focus.at - lastStream > STALL_MS;
    if (focus.streamed) streamAt(x, z, vx, vz);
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
  // Whether everything a drive from (x, z) can meet is there; else await placeAt first.
  stands: (x: number, z: number) => !streamer || (laterDone() && streamer.stands(x, z, primeReach(), primeDetail()) && farStreamer!.stands(x, z, primeReach(), Infinity)),
  // Has the first tiles for fill() loaded and worked on while the boot still compiles its shaders.
  ahead: (x: number, z: number) => streamer?.ahead(x, z, AHEAD, MOBILE ? primeReach() : Infinity),
  // Builds what is still missing around (x, z) while a menu shows; built: after each tile.
  async fill(x: number, z: number, built: () => void): Promise<void> {
    const s = streamer;
    if (!s) return;
    await holding(async (live) => {
      const reach = primeReach();
      await Promise.all([farStreamer!.prime(x, z, { reach, live }), s.prime(x, z, { reach, detail: primeDetail(), progress: built, live, parallel: PRIME_FETCHES }), primeStreet?.(x, z)]);
      if (live()) reserve(); // from here on a drive may start
      await s.prime(x, z, { reach, progress: built, live, parallel: PRIME_FETCHES });
    });
  },
  // As placeNow, but loads and builds everything around (x, z) first, unbudgeted (behind a menu or fade).
  // progress: 0..1.
  // False if left (or asked for another place) before it was done.
  async placeAt(x: number, z: number, progress = (_done: number) => {}): Promise<boolean> {
    const s = streamer;
    if (!s) return true;
    let tiles = 0;
    const tell = (done = tiles) => progress(PRIME_SHARE * (tiles = done) + (1 - PRIME_SHARE) * laterShare());
    await titled; // the boot screen doesn't wait for it
    cityStream.leave();
    const reach = primeReach();
    const there = await holding((live) =>
      Promise.all([s.prime(x, z, { replace: true, reach, detail: primeDetail(), progress: tell, live, parallel: PRIME_FETCHES }), farStreamer!.prime(x, z, { reach, live }), primeStreet?.(x, z), allLater()]),
    );
    if (!there) return false;
    reserve();
    Object.assign(pin, { x, z, on: true });
    refreshQueries();
    return true;
  },
  // Ends the placeAt or fill under way.
  leave() {
    turn++;
    leaveNow();
  },
  // A drive starts from what stands: ends the fill under way, or the stream would not follow the car until it is done.
  settle() {
    cityStream.leave();
    reserve();
  },
  // Old names, until main.ts / debug.ts move to placeNow / placeAt.
  ensure: (x: number, z: number) => cityStream.placeNow(x, z),
  prepare: (x: number, z: number) => cityStream.placeAt(x, z),
  stats: () => streamer?.stats ?? null,
};

// Decoder workers that have died never answer: past DECODE_MS a tile goes to fresh ones, and so do all after it.
const DECODE_MS = 20000;
let tileLoader = gltfLoader;
async function loadGltf(url: string): Promise<GLTF> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  const data = await r.arrayBuffer();
  for (let i = 0; i < 2; i++) {
    const loader = tileLoader;
    const gltf = await within(loader.parseAsync(data, ''), DECODE_MS);
    if (gltf) return gltf;
    if (tileLoader === loader) tileLoader = new GLTFLoader().setDRACOLoader(new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`).setWorkerLimit(2));
  }
  throw new Error(`${url}: the decoder doesn't answer`);
}

// ---------- Level ----------

// start: where the car stands first. Only the tile there is built before this resolves, the rest by cityStream.fill.
const BACKDROP_MS = 5000; // how long the skyline may keep the city waiting once the kit is in; later it just appears
export async function createCityMap(scene: THREE.Scene, world: RAPIER.World, map: MapData, start: { x: number; z: number } = map.spawn): Promise<Track & { graph: WorldGraph; traps: Traps }> {
  const base = import.meta.env.BASE_URL;
  if (MAP_DIR === 'map/besiktas/') prefetch(PILOT_FILES.map((file) => base + file));
  const set = await loadTileSet();
  const backdrop = createBackdrop(scene, map);
  joinLater(backdrop, 'the skyline');
  const [kitGlb, paintGlb, paintMats, groundMat, mono, lmMat] = await Promise.all([
    gltfLoader.loadAsync(`${base}${MAP_DIR}kit.glb`),
    gltfLoader.loadAsync(`${base}map/kit3.glb`),
    paintMaterials(base),
    groundMaterial(base),
    set
      ? null
      : Promise.all([
          gltfLoader.loadAsync(`${base}${MAP_DIR}city.glb`),
          gltfLoader.loadAsync(`${base}${MAP_DIR}city_col.glb`),
          fetch(`${base}${MAP_DIR}city_layout.json`).then((r) => r.json() as Promise<Layout>),
        ]),
    landmarkMaterial(loadLandmarkAtlas(base, QUALITY.anisotropy)),
  ]);
  await within(backdrop, BACKDROP_MS);

  const graph = createRoadGraph(map);
  const mats = materials(kitGlb.scene, lmMat, paintMats, groundMat);
  // ?pilot=before: the street under the hand-built one, for comparison.
  const remake = set && MAP_DIR === 'map/besiktas/' && new URLSearchParams(location.search).get('pilot') !== 'before'
    ? await createPilotStreet(scene, gltfLoader, base, paintMats.pglass.map!, paintMats.pglass.emissiveMap!, (m) => FADE && fadeShader(m, 'pilot')).catch((err) => {
        console.warn('pilot street: not loaded, the plain street stays', err);
        return null;
      })
    : null;
  await pause();
  const palette = paletteOf((mats.kit as THREE.MeshStandardMaterial).map!);
  const cutout = cutoutOf(palette);
  let ground: GroundSplit | undefined;
  const tools = () => ({ cutout, ground: (ground ??= createGroundSplit(map)) });
  const modules = new Map<string, Part[]>();
  const nodes = new Map<string, THREE.Object3D>();
  const capacity: KitInfo['capacity'] = {};
  indexKit(kitGlb.scene, nodes, capacity);
  indexKit(paintGlb.scene, nodes, capacity);
  const module = (name: string): Part[] => {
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
  const lenses = new Map<string, THREE.Vector3 | null>(); // per module name, null = no street lamp
  const lampGround: number[] = [];
  const addLamps = (names: string[], list: Iterable<Placement>) => {
    for (const inst of list) {
      const name = names[inst.m];
      let at = lenses.get(name);
      if (at === undefined) lenses.set(name, (at = kitKind(name).startsWith('K_lamp_street') ? lens(module(name)) : null));
      if (!at) continue;
      lamps.push(at.clone().applyMatrix4(placementMatrix(inst)));
      lampGround.push(inst.p[1]);
    }
  };

  // The streamed city (public/map/tiles): base.glb (the ground and anything too big to tile), permanent; tiles around
  // the car stream in and out through the streamer, and the far layer's stand-ins (buildings' and map-edge fillers)
  // in coarser cells through a second one, on wider rings: past the fog, but the batches don't hold the whole world. A building's parts all sit in the tile of its centre (FarLayer.buildings[b].tile). Blocks until both spawns' rings are in (the loading screen).
  async function streamCity(set: TileSet) {
    const { manifest, far } = set;
    const names = manifest.modules;
    const kinds = postKinds(names);
    const hasLod = far.buildings.map((b) => b.lod !== null);
    const placements = function* () {
      for (const t of set.tiles.values()) yield* t.placements;
    };
    const kit: KitInfo = { names, module, far: farOf, tools, capacity, hasLod, hasMid: midOf(placements(), names, hasLod) };
    const render = createRender(scene, mats, far.buildings.map((b) => newBuilding(b.c)), kit, true);
    const { nodes: crossings, edges } = map;
    const streets = { nodes: crossings.map(({ x, z, radius }) => ({ x, z, radius })), edges: edges.map(({ a, b, pts, width }) => ({ a, b, pts, width })) };
    const holes = remake?.holes ?? [];
    const inWorker = createTileWorkers({ palette, map: streets, holes, compact: ULTRA });
    // glb, col: urls.
    async function loadTile(glb: string | null, col: string | null) {
      const built = await inWorker(glb, col);
      if (built) return { built, meshes: [], cols: [] };
      const [g, c] = await Promise.all([glb, col].map((url) => url && loadGltf(url)));
      const meshes = g ? rawMeshes(g.scene) : [];
      for (const m of meshes) punch(m, holes);
      return { built, meshes, cols: c ? colMeshes(c.scene) : [] };
    }
    const baseTile = render.tile();
    if (manifest.base) {
      const { built, meshes } = await loadTile(tileFileUrl(manifest.base), null);
      await steps(render.bespoke(baseTile, meshes, built?.parts));
    }
    render.show(baseTile);
    addLamps(names, placements());

    const rtiles = new Map<TileKey, RTile[]>();
    const cols = new Map<TileKey, RAPIER.Collider[]>();
    const infos = new Map(manifest.tiles.map((t) => [t.key, t]));
    const host: StreamHost<TileData> = {
      async fetch(key) {
        const info = infos.get(key)!;
        return { tile: set.tiles.get(key)!, ...(await loadTile(info.hasGlb ? tileUrl(key, '.glb') : null, info.hasCol ? tileUrl(key, '_col.glb') : null)) };
      },
      *build(key, d) {
        const [outline, full] = [render.tile(), render.tile()];
        rtiles.set(key, [outline, full]);
        // First what shows from afar: its own meshes and what stands on its own up to the fog. The rest shows closer by:
        // until it is in, its buildings are the far layer's stand-ins, as they are past the mid tier anyway.
        const first: Placement[] = [], rest: Placement[] = [];
        for (const inst of d.tile.placements) {
          const name = names[inst.m];
          // The far layer already holds the stand-ins: skip a tile placement only if it repeats its building's own.
          if (isFarLod(inst) || remake?.hides(name, inst)) continue;
          const loose = inst.b === undefined || !hasLod[inst.b];
          (loose && (category(name) === Cat.Building || farOf(name)) ? first : rest).push(inst);
        }
        yield* render.bespoke(outline, d.meshes, d.built?.parts);
        d.meshes = []; // copied into the batches; a tile that comes back is fetched again
        if (d.built) d.built.parts = [];
        yield* render.place(outline, first, () => 'part');
        render.show(outline);
        yield 'outline';
        yield* render.place(full, rest, () => 'part');
      },
      show: (key) => render.show(rtiles.get(key)![1], !pin.loading),
      unload(key) {
        rtiles.get(key)?.forEach(render.unload);
        rtiles.delete(key);
      },
      *colliders(key, d) {
        const out: RAPIER.Collider[] = [];
        cols.set(key, out);
        yield* buildColliders(world, d.cols, out, d.built?.shapes);
        yield* posts(world, kit, kinds, d.tile.placements, out);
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
    const s = (streamer = createStreamer(manifest, host, rings, MOBILE ? { colliderOps: 48 } : undefined));
    // Cells load 400+ m out, unseen: a smaller budget beside the tiles'.
    const fs = (farStreamer = createStreamer(fc.manifest, farHost, farRings, FAR_BUDGET));
    primeStreet = remake?.prime;
    // What stands past the fog comes in with the first frames.
    primeReach = () => fogRing() - BUILDING_PAST_FOG - RING_LEAD + PRIME_PAST_FOG;
    await s.prime(start.x, start.z, { reach: FIRST_REACH, progress: (f) => bootProgress(PRIME_FROM + (PRIME_TO - PRIME_FROM) * f) });
    for (const _ of render.seed()) await pause();
    // Streaming headroom, once the ring a drive starts from stands: a buffer that has to grow in the middle of a drive
    // goes to the GPU whole (49 MB, half a second on a slow phone).
    reserve = () => {
      reserve = () => {};
      render.reserve();
    };
    s.stats.slowest = { ms: 0, what: '' };

    (window as unknown as { __stream: unknown }).__stream = Object.assign(s.stats, { ring: small ? 'small' : 'normal', batches: render.info, far: fs.stats, occlusion, stands: cityStream.stands });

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
        // At <10 FPS focus() may already have advanced the stream on this tick.
        // A cut between physics and draw still needs the new pinned destination.
        if (t - focus.at >= FOCUS_STALE) streamAt(x, z, cam.vx, cam.vz);
        else if (!focus.streamed || pin.on) streamAt(focus.x, focus.z, focus.vx, focus.vz);
        focus.streamed = false;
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
    const kit: KitInfo = { names: layout.modules, module, far: farOf, tools, capacity, hasLod, hasMid: midOf(layout.instances, layout.modules, hasLod) };
    const render = createRender(scene, mats, lb.map((b) => newBuilding(b.c)), kit, false);
    const all = render.tile();
    drain(render.place(all, layout.instances, (_inst, index) => (standIns.has(index) ? 'standIn' : 'part')));
    drain(render.bespoke(all, rawMeshes(city.scene)));
    render.show(all);
    scene.onBeforeRender = (renderer, _s, camera) => {
      thinPx.value = (renderer.getRenderTarget()?.height ?? renderer.domElement.height) / 2;
      render.cull(camera);
      render.flush(renderer);
    };
    drain(buildColliders(world, colMeshes(col.scene), []));
    drain(posts(world, kit, postKinds(kit.names), layout.instances, []));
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

  await pause();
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
  await pause();
  buildStreetSigns(scene, mb, solid, graph.map);
  const postMat = worldMaterial.clone();
  lightHooks.push((lp) => (postMat.emissiveIntensity = lp.glow));
  const signPosts = CityBatch.fixed(postMat, drain(chunkCut(geoOf(mb.build()), 2 * CHUNK)).map(geometryOf));
  signPosts.name = 'sign-posts';
  signPosts.castShadow = signPosts.receiveShadow = true;
  scene.add(signPosts);
  createLampPools(scene, lamps, (_p, i) => lampGround[i]);
  await pause();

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

// A cuboid around the module's bottom metre (pole, trunk, bollard) but for what lies flat, POST_HEIGHT tall; the camera ignores it.
const postBoxes = new Map<Part[], THREE.Box3>();
function post(world: RAPIER.World, parts: Part[], matrix: THREE.Matrix4, rot: THREE.Quaternion, scale: THREE.Vector3, table: boolean): RAPIER.Collider | null {
  let box = postBoxes.get(parts);
  if (!box) {
    box = new THREE.Box3();
    const flat = new THREE.Box3();
    let minY = Infinity;
    for (const { geo } of parts) {
      const pos = geo.attributes.position;
      for (let i = 0; i < pos.count; i++) minY = Math.min(minY, pos.getY(i));
    }
    const v = new THREE.Vector3(), w = new THREE.Vector3();
    for (const { geo, cls } of parts) {
      if (cls === 'shadow') continue;
      const pos = geo.attributes.position;
      for (let i = 0; i < pos.count; i++) {
        v.fromBufferAttribute(pos, i);
        if (v.y >= minY + 1) continue;
        flat.expandByPoint(v);
        if (v.y > minY + POST_FLAT) box.expandByPoint(v);
      }
      // A pole has no corners between its foot and its top: where its edges pass POST_FLAT counts too.
      const index = geo.index!;
      for (let i = 0; i < index.count; i++) {
        v.fromBufferAttribute(pos, index.getX(i));
        w.fromBufferAttribute(pos, index.getX(i % 3 === 2 ? i - 2 : i + 1));
        const up = minY + POST_FLAT - v.y;
        if (up * (minY + POST_FLAT - w.y) < 0) box.expandByPoint(v.lerp(w, up / (w.y - v.y)));
      }
    }
    if (box.isEmpty()) box.copy(flat);
    else box.min.y = minY;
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
