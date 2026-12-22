import * as THREE from 'three';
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
const GLASS_GLOW = 0.95; // × lighting glow (night = 3)
// Painted light: golden sun, and a luminous violet shade (the corners are already dark from the bake).
const SUN: Record<Key, string> = { a: '1.24, 1.1, .86', leaf: '1.12, 1.07, .84', glass: '1., 1., 1.', road: '1.42, 1.12, .7', pave: '1.14, 1.03, .88', sea: '1., 1., 1.' };
const AXIS = { x: -1162.6, z: 635.2, dx: -0.773, dz: 0.635 }; // the street's line of sight over the water
const SHADE = '1.56, 1.46, 1.56';
// Shaded walls keep their colour instead of greying under the blue sky light.
const VIVID = '\nreflectedLight.indirectDiffuse = max(mix(vec3(dot(reflectedLight.indirectDiffuse, vec3(.3, .59, .11))), reflectedLight.indirectDiffuse, 1.22), 0.0);';
const CAST: Record<Key, boolean> = { a: true, leaf: true, glass: false, road: false, pave: false, sea: false };

function inside(poly: [number, number][], x: number, z: number) {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [ax, az] = poly[i];
    const [bx, bz] = poly[j];
    if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) hit = !hit;
  }
  return hit;
}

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

// atlas, glow: the painted kit's textures (paintKit.ts). fadeable: cityMap's dithered swap for a batch material.
export async function createPilotStreet(scene: THREE.Scene, loader: GLTFLoader, base: string, atlas: THREE.Texture, glow: THREE.Texture, fadeable: (m: THREE.Material) => void) {
  const dir = `${base}map/pilot/`;
  const tex = async (file: string) => {
    const t = await new THREE.TextureLoader().loadAsync(dir + file);
    t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = false;
    t.anisotropy = QUALITY.anisotropy;
    return t;
  };
  const [data, cobble, paving] = await Promise.all([
    fetch(`${dir}street.json`).then((r) => r.json() as Promise<Data>),
    tex('cobble.webp'), tex('paving.webp'),
  ]);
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
    const all = new THREE.Box3();
    for (const it of items.values()) all.union(it.box);
    staticCastersChanged(scene, all);
  }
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

  // The skyline's oversized shore houses on the street's axis make room for the pilot's own shore (quay.py); the
  // ribbons behind it sink to low hills there. Only as seen from the street.
  const skyline: { mesh: THREE.Mesh; city: THREE.BufferGeometry; street: THREE.BufferGeometry }[] = [];
  scene.getObjectByName('skyline')?.traverse((o) => {
    const mesh = o as THREE.Mesh;
    const ribbon = mesh.name.startsWith('sky_west');
    if (!mesh.isMesh || !(ribbon || /^(skyline_europe|mid_lights|skyline_lights_west)/.test(mesh.name))) return;
    mesh.updateWorldMatrix(true, false);
    const street = mesh.geometry.clone();
    skyline.push({ mesh, city: mesh.geometry, street });
    const pos = street.attributes.position, idx = street.index!;
    const v = new THREE.Vector3();
    const weight = (i: number) => {   // 1 on the axis, 0 outside the wedge
      v.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      const x = v.x - AXIS.x, z = v.z - AXIS.z, along = x * AXIS.dx + z * AXIS.dz;
      return along < 400 ? 0 : 1 - THREE.MathUtils.smoothstep(Math.abs(z * AXIS.dx - x * AXIS.dz) / along, ribbon ? 0.4 : 0.24, ribbon ? 0.7 : 0.42);
    };
    if (ribbon) {
      for (let i = 0; i < pos.count; i++) {
        const w = weight(i);
        if (v.y > 40) pos.setY(i, pos.getY(i) - (v.y - 40 - (v.y - 40) * 0.25) * w);
      }
      return;
    }
    const keep: number[] = [];
    for (let t = 0; t < idx.count; t += 3) if (weight(idx.getX(t)) < 0.5) keep.push(idx.getX(t), idx.getX(t + 1), idx.getX(t + 2));
    street.setIndex(keep);
  });

  const hidden = new Set(data.hide);
  const boxOf = (poly: [number, number][]) => new THREE.Box2().setFromPoints(poly.map(([x, z]) => new THREE.Vector2(x, z)));
  const bounds = new Map([data.zone, data.steps].map((poly) => [poly, boxOf(poly)]));
  const middle = boxOf(data.zone).getCenter(new THREE.Vector2());
  const away = (x: number, z: number) => Math.hypot(x - middle.x, z - middle.y);
  let loading: Promise<Generator<true | undefined, void>> | null = null;
  let work: Generator<true | undefined, void> | null = null;
  const load = () => (loading ??= loader.loadAsync(`${dir}street.glb`).then((glb) => (work = build(glb.scene))));
  let last = 0;
  return {
    // A kit placement the pilot draws itself. Its collider, if it has one, stays.
    hides(name: string, inst: Placement): boolean {
      if (inst.b !== undefined) return hidden.has(inst.b);
      if (inside(data.gap, inst.p[0], inst.p[2])) return true;
      const kind = kitKind(name);
      return data.props.some((p) => kind.startsWith(p)) && inside(data.zone, inst.p[0], inst.p[2]);
    },
    // Takes the redrawn road and pavement and the old door steps out of a freshly loaded tile.
    cut(tile: THREE.Object3D) {
      tile.updateMatrixWorld(true);
      tile.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (!mesh.isMesh || !/^city_(road|sidewalk|courtyards|stairs)/.test(mesh.name)) return;
        const outline = mesh.name.startsWith('city_stairs') ? data.steps : data.zone;
        const area = bounds.get(outline)!;
        mesh.geometry.computeBoundingBox();
        const box = mesh.geometry.boundingBox!.clone().applyMatrix4(mesh.matrixWorld);
        if (box.min.x > area.max.x || box.max.x < area.min.x || box.min.z > area.max.y || box.max.z < area.min.y) return;
        const pos = mesh.geometry.attributes.position;
        const idx = mesh.geometry.index!.array;
        const keep: number[] = [];
        const v = new THREE.Vector3(), c = new THREE.Vector3();
        for (let t = 0; t < idx.length; t += 3) {
          c.set(0, 0, 0);
          for (let k = 0; k < 3; k++) c.add(v.fromBufferAttribute(pos, idx[t + k]));
          c.divideScalar(3).applyMatrix4(mesh.matrixWorld);
          if (!(area.containsPoint(new THREE.Vector2(c.x, c.z)) && inside(outline, c.x, c.z))) keep.push(idx[t], idx[t + 1], idx[t + 2]);
        }
        mesh.geometry.setIndex(keep);
      });
    },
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
        for (const { mesh, city, street } of skyline) mesh.geometry = seen > 0 ? street : city;
        for (const b of batches) if (b.name === 'city-pilot-sea') b.visible = seen > 0;
      }
      if (work) return;
      for (const it of items.values()) {
        if (!it.far.length) continue;
        it.isNear = it.box.distanceToPoint(camera.position) < QUALITY.lodDistance * (it.isNear ? NEAR_KEEP : NEAR);
        const to = it.isNear ? 1 : 0;
        if (it.fade !== to) show(it, THREE.MathUtils.clamp(it.fade + (it.isNear ? step : -step), 0, 1));
      }
    },
  };
}
