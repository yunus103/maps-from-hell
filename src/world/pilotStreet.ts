import * as THREE from 'three';
import { inside, type Hole } from './tiles/tileGeometry';
import { textureSoon } from '../bootAssets';
import type { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { lightHooks } from '../lighting';
import { QUALITY } from '../quality';
import { staticCastersChanged } from '../shadowCache';
import { batchedDepth } from './agentMesh';
import { kitKind } from './kitNames';
import type { Placement } from './tiles/tileTypes';

// Yanıkkapı Sokağı (graph edge 170), hand-built after the style bible: the street the painted kit comes from. Built by
// tools/map/pilot/build.py. Road graph, colliders and lamps stay the city's. One batch per material class; each plot is
// one instance per level of detail and class. The materials are there from the start (the shader warm-up compiles them),
// the 7 MB of geometry only once the camera comes near, in slices, far enough out for the fog to hide it.

type Data = {
  hide: number[]; // building ids the pilot replaces
  props: string[]; // module prefixes hidden inside the zone when they belong to no building
  gap: [number, number][]; // XZ outline of the nameless filler blocks that stood in front of the water
  steps: [number, number][]; // XZ outline of the stepped lane it re-lays
  zone: [number, number][]; // XZ outline whose road and pavement triangles the pilot redraws
};
type Key = 'a' | 'leaf' | 'glass' | 'road' | 'pave' | 'sea';
type Item = { near: [THREE.BatchedMesh, number][]; far: [THREE.BatchedMesh, number][]; box: THREE.Box3; isNear: boolean; fade: number };

const NEAR = 1.25; // × QUALITY.lodDistance from the camera to a plot's box; the far version is under a tenth of the triangles
const NEAR_KEEP = 1.4;
const LOAD = 480; // m from the camera to the street: past the fog with time to spare
const SLICE_MS = 2; // of a frame, while the geometry goes in
const UPLOAD = 60000; // vertices in one batch (2.4 MB), so that no frame sends them all to the GPU
const VIEW = [240, 150]; // m: its own shore and water come in between these, while houses hide the skyline
const FADE_S = 0.7; // as cityMap.ts
const PAST_FOG = 30; // m: nothing is drawn further behind the fog's end, as the city's own buildings
const GLASS_GLOW = 0.95; // × lighting glow (night = 3)
// Painted light: golden sun, and a luminous violet shade (the corners are already dark from the bake).
const SUN: Record<Key, string> = { a: '1.24, 1.1, .86', leaf: '1.12, 1.07, .84', glass: '1., 1., 1.', road: '1.42, 1.12, .7', pave: '1.14, 1.03, .88', sea: '1., 1., 1.' };
const AXIS = { x: -1162.6, z: 635.2, dx: -0.773, dz: 0.635 }; // the street's line of sight over the water
const SHADE = '1.56, 1.46, 1.56';
// Shaded walls keep their colour instead of greying under the blue sky light.
const VIVID = '\nreflectedLight.indirectDiffuse = max(mix(vec3(dot(reflectedLight.indirectDiffuse, vec3(.3, .59, .11))), reflectedLight.indirectDiffuse, 1.22), 0.0);';
const CAST: Record<Key, boolean> = { a: true, leaf: true, glass: false, road: false, pave: false, sea: false };

function batchable(src: THREE.BufferGeometry): THREE.BufferGeometry {
  const g = new THREE.BufferGeometry();
  const n = src.attributes.position.count;
  for (const [name, size] of [['position', 3], ['normal', 3], ['uv', 2], ['color', 4]] as const) {
    const a = src.getAttribute(name);
    const color = name === 'color';
    const out = new THREE.BufferAttribute(color ? new Uint16Array(n * size).fill(65535) : new Float32Array(n * size), size, color);
    for (let i = 0; i < n; i++) for (let k = 0; k < Math.min(size, a.itemSize); k++) out.setComponent(i, k, a.getComponent(i, k));
    g.setAttribute(name, out);
  }
  return g.setIndex(src.index);
}

// One invisible triangle per material, so that the warm-up compiles its program.
function stub([key, m]: [string, THREE.Material]): THREE.BatchedMesh {
  const g = new THREE.BufferGeometry();
  for (const [name, size] of [['position', 3], ['normal', 3], ['uv', 2], ['color', 4]] as const) g.setAttribute(name, new THREE.BufferAttribute(new Float32Array(3 * size), size));
  const b = new THREE.BatchedMesh(1, 3, 3, m);
  b.setColorAt(b.addInstance(b.addGeometry(batchable(g.setIndex([0, 1, 2])))), new THREE.Color(1, 1, 1));
  b.castShadow = CAST[key as Key];
  b.receiveShadow = true;
  b.visible = false;
  return b;
}

const RETRY_MS = 10000;
// atlas, glow: the painted kit's textures (paintKit.ts). fadeable: cityMap's dithered swap for a batch material.
export const PILOT_FILES = ['street.json', 'cobble.webp', 'paving.webp'].map((file) => `map/pilot/${file}`); // needed at once
// The skyline's oversized shore houses on the street's axis make room for the pilot's own shore (quay.py); the ribbons
// behind it sink to low hills there. Only as seen from the street: backdrop.ts keeps both and update() below picks.
// y: what the geometry stands on; null: it looks the same from here.
export function streetShore(city: THREE.BufferGeometry, y: number, ribbon: boolean): THREE.BufferGeometry | null {
  const { position: pos } = city.attributes;
  const weight = (i: number) => {   // 1 on the axis, 0 outside the wedge
    const x = pos.getX(i) - AXIS.x, z = pos.getZ(i) - AXIS.z, along = x * AXIS.dx + z * AXIS.dz;
    return along < 400 ? 0 : 1 - THREE.MathUtils.smoothstep(Math.abs(z * AXIS.dx - x * AXIS.dz) / along, ribbon ? 0.4 : 0.24, ribbon ? 0.7 : 0.42);
  };
  if (ribbon) {
    const street = city.clone(), to = street.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const high = pos.getY(i) + y - 40;
      if (high > 0) to.setY(i, pos.getY(i) - high * 0.75 * weight(i));
    }
    return street;
  }
  const idx = city.index!;
  const keep: number[] = [];
  for (let t = 0; t < idx.count; t += 3) if (weight(idx.getX(t)) < 0.5) keep.push(idx.getX(t), idx.getX(t + 1), idx.getX(t + 2));
  return keep.length === idx.count ? null : new THREE.BufferGeometry().copy(city).setIndex(keep);
}

export async function createPilotStreet(scene: THREE.Scene, loader: GLTFLoader, base: string, atlas: THREE.Texture, glow: THREE.Texture, fadeable: (m: THREE.Material) => void) {
  const dir = `${base}map/pilot/`;
  const tex = (file: string, color: string) => {
    const t = textureSoon(dir + file, color);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = QUALITY.anisotropy;
    return t;
  };
  const [cobble, paving] = [tex('cobble.webp', '#8d8479'), tex('paving.webp', '#a5695a')];
  const data: Data = await fetch(`${dir}street.json`).then((r) => r.json());
  for (const t of [cobble, paving]) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  const mats: Record<Key, THREE.MeshStandardMaterial> = {
    // Houses have no back walls: both sides cast, or the sun shines through them.
    a: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, roughness: 0.9, shadowSide: THREE.DoubleSide }),
    leaf: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, roughness: 0.85, alphaTest: 0.5, side: THREE.DoubleSide }),
    glass: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, roughness: 0.55, emissiveMap: glow, emissive: 0xffd6a0, emissiveIntensity: 0 }),
    road: new THREE.MeshStandardMaterial({ map: cobble, vertexColors: true, roughness: 0.92 }),
    pave: new THREE.MeshStandardMaterial({ map: paving, vertexColors: true, roughness: 0.95 }),
    sea: new THREE.MeshStandardMaterial({ map: atlas, vertexColors: true, roughness: 0.9 }), // ferry and far shore
  };
  for (const [key, m] of Object.entries(mats)) {
    m.customProgramCacheKey = () => `pilot-${key}`; // the patch below differs only in captured values
    m.onBeforeCompile = (sh) => {
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\nreflectedLight.directDiffuse *= vec3(${SUN[key as Key]});\nreflectedLight.indirectDiffuse *= vec3(${key === 'sea' ? '1.3' : key === 'road' ? '1.3, 1.36, 1.72' : SHADE});${key === 'a' ? VIVID : ''}`)
        // Deeper stones and joints than the texture alone.
        .replace('#include <color_fragment>', `#include <color_fragment>${key === 'road' ? '\ndiffuseColor.rgb = pow(diffuseColor.rgb, vec3(1.28));' : ''}`)
        // Over the water a light haze instead of the city's fog, which would swallow it.
        .replace('#include <fog_fragment>', key === 'sea' ? 'gl_FragColor.rgb = mix(gl_FragColor.rgb, fogColor, clamp((vFogDepth - 220.0) / 900.0, 0.0, 0.5));' : '#include <fog_fragment>')
        // Leaf cards carry the normal of their crown: the same light on both sides.
        .replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing ? 1.0 : - 1.0', '1.0'));
    };
    fadeable(m);
  }
  const stubs = Object.entries(mats).map(stub);
  scene.add(...stubs);
  lightHooks.push((p) => (mats.glass.emissiveIntensity = GLASS_GLOW * p.glow));

  const items = new Map<string, Item>();
  const batches: THREE.BatchedMesh[] = [];
  // Node names: <near|far|all>_<plot>:<class> (build.py).
  function* build(root: THREE.Object3D) {
    const parts: { lod: string; plot: string; key: Key; geo: THREE.BufferGeometry }[] = [];
    const meshes: THREE.Mesh[] = [];
    root.updateMatrixWorld(true);
    root.traverse((o) => (o as THREE.Mesh).isMesh && meshes.push(o as THREE.Mesh));
    for (const mesh of meshes) {
      const [, lod, plot, key] = /^(near|far|all)_(.+)-(a|leaf|glass|road|pave|sea)$/.exec(mesh.name) ?? [];
      if (!key) {
        console.warn(`pilot: unknown node ${mesh.name}`);
        continue;
      }
      parts.push({ lod, plot, key: key as Key, geo: batchable(mesh.geometry).applyMatrix4(mesh.matrixWorld) });
      yield;
    }
    for (const key of Object.keys(mats) as Key[]) {
      const rest = parts.filter((p) => p.key === key);
      while (rest.length) {
        let size = 0;
        let n = 0;
        while (n < rest.length && (n === 0 || size + rest[n].geo.attributes.position.count <= UPLOAD)) size += rest[n++].geo.attributes.position.count;
        const own = rest.splice(0, n);
        const sum = (f: (g: THREE.BufferGeometry) => number) => own.reduce((n, p) => n + f(p.geo), 0);
        const batch = new THREE.BatchedMesh(own.length, sum((g) => g.attributes.position.count), sum((g) => g.index!.count), mats[key]);
        batch.name = `city-pilot-${key}`; // 'city-': a static shadow caster (lighting.ts)
        batch.castShadow = CAST[key];
        if (key !== 'leaf') batch.customDepthMaterial = batchedDepth; // the one the warm-up compiled
        batch.receiveShadow = true;
        batch.sortObjects = false;
        batch.frustumCulled = false; // per plot instead
        batch.onAfterRender = () => void drawn.add(batch);
        batches.push(batch);
        for (const p of own) {
          const id = batch.addInstance(batch.addGeometry(p.geo));
          batch.setMatrixAt(id, new THREE.Matrix4());
          batch.setColorAt(id, new THREE.Color(1, 1, 1));
          yield;
          if (p.lod === 'all') continue;
          const item = items.get(p.plot) ?? { near: [], far: [], box: new THREE.Box3(), isNear: false, fade: 0 };
          items.set(p.plot, item);
          item[p.lod as 'near' | 'far'].push([batch, id]);
          p.geo.computeBoundingBox();
          item.box.union(p.geo.boundingBox!);
        }
      }
    }
    for (const it of items.values()) if (it.far.length) show(it, 0);
    // One batch a frame: each is an upload of its own.
    for (const batch of batches) {
      batch.visible = batch.name !== 'city-pilot-sea' || water.value > 0;
      scene.add(batch);
      yield true;
    }
    for (const it of items.values()) street.union(it.box);
    staticCastersChanged(scene, street);
  }
  const street = new THREE.Box3();
  const drawn = new Set<THREE.BatchedMesh>(); // on the GPU: only what went there is hidden, or it all goes on arrival
  // near and far cover each pixel once between them (cityMap.ts fadeShader).
  const tint = new THREE.Vector4(1, 1, 1, 1);
  function show(it: Item, fade: number) {
    it.fade = fade;
    for (const [b, id] of it.near) {
      b.setVisibleAt(id, fade > 0);
      b.setColorAt(id, tint.setW(fade));
    }
    for (const [b, id] of it.far) {
      b.setVisibleAt(id, fade < 1);
      b.setColorAt(id, tint.setW(fade > 0 ? fade - 1 : 1));
    }
  }

  // Seen from the hill the water keeps its turquoise instead of mirroring the pale sky, and glitters around the ferry.
  const water = { value: 0 }; // 1 on the street, 0 away from it
  scene.getObjectByName('sea')?.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.ShaderMaterial | undefined;
    if (!m?.fragmentShader || m.uniforms.pilot) return; // its meshes share the material
    m.uniforms.pilot = water;
    m.fragmentShader = `uniform float pilot;\n${m.fragmentShader}`
      .replace('.06 + fres * .39', 'mix(.06 + fres * .39, .02 + fres * .12, pilot)')
      .replace('col = mix(col, horizon, clamp(fog, 0.0, 1.0));', `
        vec2 q = vWorld.xz - vec2(${AXIS.x.toFixed(1)}, ${AXIS.z.toFixed(1)});
        float along = dot(q, vec2(${AXIS.dx}, ${AXIS.dz})), side = dot(q, vec2(-(${AXIS.dz}), ${AXIS.dx}));
        vec2 spark = vec2(side / max(along, 1.0) * 120.0, log(max(along, 1.0)) * 28.0); // short dashes at any distance
        float rnd = fract(sin(dot(floor(spark), vec2(12.99, 78.23))) * 43758.5);
        float blink = smoothstep(.55, 1.0, sin(time * (1.0 + rnd) + rnd * 40.0) * .5 + .5);
        vec2 dotUv = fract(spark) - .5;
        float glint = step(.72, rnd) * blink * smoothstep(.5, .15, length(dotUv * vec2(1.0, 1.4)));
        col += pilot * vec3(.75, .72, .6) * glint * glitter * exp(-pow(side / (along * .16), 2.0)) * smoothstep(170.0, 260.0, along) * smoothstep(600.0, 420.0, along);
        col = mix(col, horizon, clamp(fog, 0.0, 1.0) * mix(1.0, .4, pilot));`);
    m.needsUpdate = true;
  });

  const hidden = new Set(data.hide);
  const boxOf = (poly: [number, number][]) => new THREE.Box2().setFromPoints(poly.map(([x, z]) => new THREE.Vector2(x, z)));
  const middle = boxOf(data.zone).getCenter(new THREE.Vector2());
  const away = (x: number, z: number) => Math.hypot(x - middle.x, z - middle.y);
  let loading: Promise<Generator<true | undefined, void>> | null = null;
  let work: Generator<true | undefined, void> | null = null;
  const load = () =>
    (loading ??= loader.loadAsync(`${dir}street.glb`).then((glb) => (work = build(glb.scene)), (err) => {
      console.warn('pilot street: failed to load, trying again', err);
      setTimeout(() => (loading = null), RETRY_MS);
      return (function* () {})();
    }));
  let last = 0;
  let fromStreet = false; // which of its two shores the skyline shows; it may arrive after the street
  return {
    // A kit placement the pilot draws itself. Its collider, if it has one, stays.
    hides(name: string, inst: Placement): boolean {
      if (inst.b !== undefined) return hidden.has(inst.b);
      if (inside(data.gap, inst.p[0], inst.p[2])) return true;
      const kind = kitKind(name);
      return data.props.some((p) => kind.startsWith(p)) && inside(data.zone, inst.p[0], inst.p[2]);
    },
    // The redrawn road and pavement and the old door steps, for the tiles to leave out.
    holes: [{ of: /^city_stairs/, outline: data.steps }, { of: /^city_(road|sidewalk|courtyards)/, outline: data.zone }] as Hole[],
    // Before the car is put at (x, z), behind a menu or the loading screen: all of it at once.
    async prime(x: number, z: number) {
      if (away(x, z) > LOAD) return;
      for (const _ of await load());
      work = null;
    },
    update(camera: THREE.Camera) {
      const now = performance.now();
      const step = Math.min(now - last, 100) / 1000 / FADE_S;
      last = now;
      const { x, z } = camera.position;
      const d = away(x, z);
      if (d < LOAD) void load();
      while (work && performance.now() - now < SLICE_MS) {
        const { done, value } = work.next();
        if (done) work = null;
        if (value) break;
      }
      const seen = 1 - THREE.MathUtils.smoothstep(d, VIEW[1], VIEW[0]);
      if (seen !== water.value) {
        water.value = seen;
        for (const b of batches) if (b.name === 'city-pilot-sea') b.visible = seen > 0;
      }
      if (fromStreet !== seen > 0) {
        const pick = scene.getObjectByName('skyline')?.userData.fromStreet as ((on: boolean) => void) | undefined;
        if (pick) pick((fromStreet = seen > 0));
      }
      if (work) return;
      const sight = street.distanceToPoint(camera.position) < (scene.fog as THREE.Fog).far + PAST_FOG;
      for (const b of batches) if (b.name !== 'city-pilot-sea') b.visible = sight || !drawn.has(b);
      for (const it of items.values()) {
        if (!it.far.length) continue;
        it.isNear = it.box.distanceToPoint(camera.position) < QUALITY.lodDistance * (it.isNear ? NEAR_KEEP : NEAR);
        const to = it.isNear ? 1 : 0;
        if (it.fade === to) continue;
        show(it, THREE.MathUtils.clamp(it.fade + (it.isNear ? step : -step), 0, 1));
        if (it.fade === to) staticCastersChanged(scene, it.box);
      }
    },
  };
}
