import * as THREE from 'three';
import type { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { lightHooks } from '../lighting';
import { QUALITY } from '../quality';
import type { Placement } from './tiles/tileTypes';

// ?pilot: Yanıkkapı Sokağı (graph edge 170) remade after the style bible, for comparison with the normal street.
// Loaded on demand (cityMap.ts); built by tools/map/pilot/build.py. Road graph, colliders and lamps stay the city's.
// One batch per material class. Each plot is one instance per level of detail and class.

type Data = {
  hide: number[]; // building ids the pilot replaces
  props: string[]; // module prefixes hidden inside the zone when they belong to no building
  gap: [number, number][]; // XZ outline of the nameless filler blocks that stood in front of the water
  steps: [number, number][]; // XZ outline of the stepped lane it re-lays
  zone: [number, number][]; // XZ outline whose road and pavement triangles the pilot redraws
};
type Key = 'a' | 'leaf' | 'glass' | 'road' | 'pave' | 'sea';
type Item = { near: [THREE.BatchedMesh, number][]; far: [THREE.BatchedMesh, number][]; box: THREE.Box3; isNear: boolean };

const NEAR = 75; // m from the camera to a plot's box; the far version is under a tenth of the triangles
const NEAR_KEEP = 82;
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

export async function createPilotStreet(scene: THREE.Scene, loader: GLTFLoader, base: string) {
  const dir = `${base}map/pilot/`;
  const tex = async (file: string, srgb = true) => {
    const t = await new THREE.TextureLoader().loadAsync(dir + file);
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = false;
    t.anisotropy = QUALITY.anisotropy;
    return t;
  };
  const [data, glb, atlas, glow, cobble, paving] = await Promise.all([
    fetch(`${dir}street.json`).then((r) => r.json() as Promise<Data>),
    loader.loadAsync(`${dir}street.glb`),
    tex('atlas.webp'), tex('atlas_glow.webp'), tex('cobble.webp'), tex('paving.webp'),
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
  }
  lightHooks.push((p) => (mats.glass.emissiveIntensity = GLASS_GLOW * p.glow));

  // Node names: <near|far|all>_<plot>:<class> (build.py).
  const parts: { lod: string; plot: string; key: Key; geo: THREE.BufferGeometry }[] = [];
  glb.scene.updateMatrixWorld(true);
  glb.scene.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    const [, lod, plot, key] = /^(near|far|all)_(.+)-(a|leaf|glass|road|pave|sea)$/.exec(mesh.name) ?? [];
    if (!key) return console.warn(`pilot: unknown node ${mesh.name}`);
    parts.push({ lod, plot, key: key as Key, geo: batchable(mesh.geometry).applyMatrix4(mesh.matrixWorld) });
  });
  const items = new Map<string, Item>();
  for (const key of Object.keys(mats) as Key[]) {
    const own = parts.filter((p) => p.key === key);
    if (!own.length) continue;
    const sum = (f: (g: THREE.BufferGeometry) => number) => own.reduce((n, p) => n + f(p.geo), 0);
    const batch = new THREE.BatchedMesh(own.length, sum((g) => g.attributes.position.count), sum((g) => g.index!.count), mats[key]);
    batch.name = `city-pilot-${key}`; // 'city-': a static shadow caster (lighting.ts)
    batch.castShadow = CAST[key];
    batch.receiveShadow = true;
    batch.sortObjects = false;
    batch.frustumCulled = false; // per plot instead
    for (const p of own) {
      const id = batch.addInstance(batch.addGeometry(p.geo));
      batch.setMatrixAt(id, new THREE.Matrix4());
      if (p.lod === 'all') continue;
      const item = items.get(p.plot) ?? { near: [], far: [], box: new THREE.Box3(), isNear: true };
      items.set(p.plot, item);
      item[p.lod as 'near' | 'far'].push([batch, id]);
      p.geo.computeBoundingBox();
      item.box.union(p.geo.boundingBox!);
      if (p.lod === 'far') batch.setVisibleAt(id, false);
    }
    scene.add(batch);
  }

  // Seen from the hill the water keeps its turquoise instead of mirroring the pale sky, and glitters around the ferry.
  scene.getObjectByName('sea')?.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.ShaderMaterial | undefined;
    if (!m?.fragmentShader) return;
    m.fragmentShader = m.fragmentShader
      .replace('.06 + fres * .39', '.02 + fres * .12')
      .replace('col = mix(col, horizon, clamp(fog, 0.0, 1.0));', `
        vec2 q = vWorld.xz - vec2(${AXIS.x.toFixed(1)}, ${AXIS.z.toFixed(1)});
        float along = dot(q, vec2(${AXIS.dx}, ${AXIS.dz})), side = dot(q, vec2(-(${AXIS.dz}), ${AXIS.dx}));
        vec2 spark = vec2(side / max(along, 1.0) * 120.0, log(max(along, 1.0)) * 28.0); // short dashes at any distance
        float rnd = fract(sin(dot(floor(spark), vec2(12.99, 78.23))) * 43758.5);
        float blink = smoothstep(.55, 1.0, sin(time * (1.0 + rnd) + rnd * 40.0) * .5 + .5);
        vec2 dotUv = fract(spark) - .5;
        float glint = step(.72, rnd) * blink * smoothstep(.5, .15, length(dotUv * vec2(1.0, 1.4)));
        col += vec3(.75, .72, .6) * glint * glitter * exp(-pow(side / (along * .16), 2.0)) * smoothstep(170.0, 260.0, along) * smoothstep(600.0, 420.0, along);
        col = mix(col, horizon, clamp(fog, 0.0, 1.0) * .4);`);
    m.needsUpdate = true;
  });

  // The skyline's oversized shore houses on the street's axis make room for the pilot's own shore (quay.py); the
  // ribbons behind it sink to low hills there.
  scene.getObjectByName('skyline')?.traverse((o) => {
    const mesh = o as THREE.Mesh;
    const ribbon = mesh.name.startsWith('sky_west');
    if (!mesh.isMesh || !(ribbon || /^(skyline_europe|mid_lights|skyline_lights_west)/.test(mesh.name))) return;
    mesh.updateWorldMatrix(true, false);
    const pos = mesh.geometry.attributes.position, idx = mesh.geometry.index!;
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
      pos.needsUpdate = true;
      return;
    }
    const keep: number[] = [];
    for (let t = 0; t < idx.count; t += 3) if (weight(idx.getX(t)) < 0.5) keep.push(idx.getX(t), idx.getX(t + 1), idx.getX(t + 2));
    mesh.geometry.setIndex(keep);
  });

  const hidden = new Set(data.hide);
  const centre = (p: THREE.BufferAttribute | THREE.InterleavedBufferAttribute, idx: ArrayLike<number>, t: number, axis: 'getX' | 'getZ') =>
    (p[axis](idx[t]) + p[axis](idx[t + 1]) + p[axis](idx[t + 2])) / 3;
  return {
    // A kit placement the pilot draws itself. Its collider, if it has one, stays.
    hides(name: string, inst: Placement): boolean {
      if (inst.b !== undefined) return hidden.has(inst.b);
      if (inside(data.gap, inst.p[0], inst.p[2])) return true;
      return data.props.some((p) => name.startsWith(p)) && inside(data.zone, inst.p[0], inst.p[2]);
    },
    // Takes the redrawn road and pavement and the old door steps out of a freshly loaded tile.
    cut(tile: THREE.Object3D) {
      tile.updateMatrixWorld(true);
      tile.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (!mesh.isMesh || !/^city_(road|sidewalk|courtyards|stairs)/.test(mesh.name)) return;
        const outline = mesh.name.startsWith('city_stairs') ? data.steps : data.zone;
        const pos = mesh.geometry.clone().applyMatrix4(mesh.matrixWorld).attributes.position;
        const idx = mesh.geometry.index!.array;
        const keep: number[] = [];
        for (let t = 0; t < idx.length; t += 3) {
          if (!inside(outline, centre(pos, idx, t, 'getX'), centre(pos, idx, t, 'getZ'))) keep.push(idx[t], idx[t + 1], idx[t + 2]);
        }
        mesh.geometry.setIndex(keep);
      });
    },
    update(camera: THREE.Camera) {
      for (const it of items.values()) {
        if (!it.far.length) continue;
        const near = it.box.distanceToPoint(camera.position) < (it.isNear ? NEAR_KEEP : NEAR);
        if (near === it.isNear) continue;
        it.isNear = near;
        for (const [b, id] of it.near) b.setVisibleAt(id, near);
        for (const [b, id] of it.far) b.setVisibleAt(id, !near);
      }
    },
  };
}
