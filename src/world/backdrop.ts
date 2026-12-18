import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import type { MapData } from './mapData';
import { MAP_DIR, MAP_ID } from './mapSelect';
import { lightHooks } from '../lighting';
import { createSea } from './sea';

// The Bosphorus beyond the quay: the sea (sea.ts) on the map's water polygons, the skyline (far hill ribbons and a
// mid layer of shore and peninsula, public/map/skyline*.glb, arc centre at the file origin) and a ferry crossing.
// Everything follows the lighting through lightHooks.

const SKIRT = 2000; // sea skirt radius, inside the camera's far plane
// The skyline is fog-free: past the fog's far end it would vanish. It mixes towards the fog colour by distance
// instead, up to HAZE_* of the way. Exponential past HAZE_NEAR, so each shore layer sits visibly deeper in the haze
// than the one in front of it.
const HAZE_NEAR = 40;
const HAZE_DIST = 430; // m to ~63 % of the way
const HAZE_FAR_RIBBONS = 0.5; // the bands carry their own baked aerial perspective: fog only tops it up
const HAZE_MID = 0.43;
const HAZE_LIGHTS = 0.35;
const HAZE_LANDMARK = 0.35; // far copies of landmarks on the map (galata_far): must still read from across the map
// World heights over which a far landmark goes from the scene fog (its foot melts into the fogged streets around it)
// to the light haze (its top stands out over them).
const LANDMARK_FOOT = 22;
const LANDMARK_TOP = 34;
const FERRY = { x: 470, z: 650, speed: 5, bob: 0.12 }; // crosses x = FERRY.x between z = ±FERRY.z, m/s
// Bosphorus life in front of the far shore: a second, nearer ferry the other way, sailing and fishing boats
// drifting (x, z centre, drift amplitude along z, period s, phase), each a few small meshes.
const FERRY2 = { x: 340, z: 520, speed: 4, phase: 0.55 };
const BOATS: { kind: 'sail' | 'fishing'; x: number; z: number; amp: number; period: number; phase: number }[] = [
  { kind: 'sail', x: 300, z: -60, amp: 90, period: 220, phase: 0 },
  { kind: 'sail', x: 560, z: 180, amp: 140, period: 300, phase: 2 },
  { kind: 'fishing', x: 275, z: 120, amp: 12, period: 90, phase: 1 },
  { kind: 'fishing', x: 420, z: -230, amp: 20, period: 120, phase: 4 },
];
const HAZE_BOATS = 0.61;
// The ferry and boat lines above are laid out for a coast running north–south with the sea to the east (+x). Other
// maps place that frame on their own coast: origin 200 m inland of the shore, rotated so local +x points out to sea.
const WATER_FRAME: Record<string, { x: number; z: number; rot: number }> = {
  old: { x: 0, z: 0, rot: 0 },
  besiktas: { x: -41, z: -39, rot: -1.2 }, // shore from (-300, 212) to (318, -27), sea to the south-east; +60 m so the inner ferry clears the pier head
};
const SEA_DAY = { shallow: 0x4acfc5, deep: 0x237fab };
const NIGHT_DIM = 0.75; // sea and far ribbons lose this much brightness at full night

function haze(mat: THREE.Material, amount: number) {
  mat.onBeforeCompile = (s) => {
    s.fragmentShader = s.fragmentShader.replace(
      '#include <fog_fragment>',
      `#ifdef USE_FOG
        gl_FragColor.rgb = mix(gl_FragColor.rgb, fogColor, ${amount.toFixed(2)} * (1.0 - exp(-max(vFogDepth - ${HAZE_NEAR}.0, 0.0) / ${HAZE_DIST}.0)));
      #endif`,
    );
  };
  mat.customProgramCacheKey = () => `haze${amount}`;
}

// As haze(), but only above the landmark's foot: below LANDMARK_FOOT it takes the full scene fog like the tiles.
function landmarkHaze(mat: THREE.Material, amount: number) {
  mat.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader
      .replace('#include <common>', '#include <common>\nvarying float vWorldY;')
      .replace('#include <fog_vertex>', '#include <fog_vertex>\nvWorldY = (modelMatrix * vec4(transformed, 1.0)).y;');
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', '#include <common>\nvarying float vWorldY;')
      .replace(
        '#include <fog_fragment>',
        `#ifdef USE_FOG
        float lmHaze = ${amount.toFixed(2)} * (1.0 - exp(-max(vFogDepth - ${HAZE_NEAR}.0, 0.0) / ${HAZE_DIST}.0));
        float lmFog = smoothstep(fogNear, fogFar, vFogDepth);
        gl_FragColor.rgb = mix(gl_FragColor.rgb, fogColor, mix(lmFog, lmHaze, smoothstep(${LANDMARK_FOOT}.0, ${LANDMARK_TOP}.0, vWorldY)));
      #endif`,
      );
  };
  mat.customProgramCacheKey = () => `landmark-haze${amount}`;
}

const c1 = new THREE.Color();
const c2 = new THREE.Color();
const scaled = (hex: number, k: number) => c1.setHex(hex).multiplyScalar(k).getHex();

export async function createBackdrop(scene: THREE.Scene, map: MapData) {
  const waterY = Math.min(...map.water.map((w) => w.y));
  const sea = createSea({
    water: map.water,
    skirtRadius: SKIRT,
    // The Karaköy extension is outside the old 600 m shore radius. Only
    // edges touching the water polygon's ±1500 m closure are open water.
    isShoreEdge: MAP_ID === 'besiktas'
      ? ([x, z], [u, v]) => Math.max(Math.abs(x), Math.abs(z), Math.abs(u), Math.abs(v)) < 1500
      : undefined,
  });
  scene.add(sea.group);

  const base = import.meta.env.BASE_URL;
  const loader = new GLTFLoader();
  const [far, mid, ferry, sail, fishing] = await Promise.all(
    [`${MAP_DIR}skyline.glb`, `${MAP_DIR}skyline_mid.glb`, 'models/props/ferry.glb', 'models/props/boat_sail.glb', 'models/props/boat_fishing.glb'].map(
      (f) => loader.loadAsync(`${base}${f}`),
    ),
  );

  const farMat = new THREE.MeshBasicMaterial({ vertexColors: true });
  haze(farMat, HAZE_FAR_RIBBONS);
  const midMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9 });
  haze(midMat, HAZE_MID);
  const lightsMat = new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: 0, depthWrite: false });
  haze(lightsMat, HAZE_LIGHTS);
  const landmarkMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9 });
  landmarkHaze(landmarkMat, HAZE_LANDMARK);
  const skyline = new THREE.Group();
  skyline.name = 'skyline';
  skyline.position.y = waterY;
  const lightMeshes: THREE.Mesh[] = [];
  for (const [root, mat] of [[far.scene, farMat], [mid.scene, midMat]] as const) {
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const lights = /lights/.test((mesh.material as THREE.Material).name);
      mesh.material = lights ? lightsMat : /^galata_far/.test(mesh.name) ? landmarkMat : mat;
      if (lights) lightMeshes.push(mesh);
    });
    skyline.add(root);
  }
  scene.add(skyline);

  // Each boat becomes one mesh (material colours baked into vertex colours: one draw call per boat, all sharing
  // one material). Boats live past the fog's far end: same partial haze as the mid shore instead of the scene fog.
  const boatMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.8 });
  haze(boatMat, HAZE_BOATS);
  const baked = (root: THREE.Object3D) => {
    root.updateMatrixWorld(true);
    const parts: THREE.BufferGeometry[] = [];
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const g = new THREE.BufferGeometry();
      const src = mesh.geometry.index ? mesh.geometry.toNonIndexed() : mesh.geometry;
      g.setAttribute('position', src.attributes.position.clone());
      g.applyMatrix4(mesh.matrixWorld);
      g.computeVertexNormals();
      const c = (mesh.material as THREE.MeshStandardMaterial).color ?? new THREE.Color(1, 1, 1);
      const n = g.attributes.position.count;
      g.setAttribute('color', new THREE.Float32BufferAttribute(Array.from({ length: n * 3 }, (_, i) => [c.r, c.g, c.b][i % 3]), 3));
      parts.push(g);
    });
    return new THREE.Mesh(mergeGeometries(parts), boatMat);
  };
  const frame = WATER_FRAME[MAP_ID] ?? WATER_FRAME.old;
  const water = new THREE.Group();
  water.position.set(frame.x, 0, frame.z);
  water.rotation.y = frame.rot;
  scene.add(water);
  const ferryMesh = baked(ferry.scene);
  ferryMesh.position.set(FERRY.x, waterY, -FERRY.z);
  water.add(ferryMesh);
  const ferry2 = new THREE.Mesh(ferryMesh.geometry, boatMat);
  water.add(ferry2);
  const sailGeo = baked(sail.scene).geometry;
  const fishingGeo = baked(fishing.scene).geometry;
  const boats = BOATS.map((b) => {
    const o = new THREE.Mesh(b.kind === 'sail' ? sailGeo : fishingGeo, boatMat);
    water.add(o);
    return { ...b, o };
  });
  const sunDir = new THREE.Vector3();
  // The surface mesh is drawn whenever any sea is in view; that's when the waves and the ferry need to move.
  sea.group.children[0].onBeforeRender = () => {
    const t = performance.now() / 1000;
    sea.update(t, sunDir);
    // Back and forth; the turn happens at the far ends, deep in the haze.
    const span = FERRY.z * 2;
    const s = (t * FERRY.speed) % (span * 2);
    const north = s > span;
    ferryMesh.position.z = north ? FERRY.z - (s - span) : -FERRY.z + s;
    ferryMesh.position.y = waterY + Math.sin(t * 0.8) * FERRY.bob;
    ferryMesh.rotation.y = north ? Math.PI : 0;
    const span2 = FERRY2.z * 2;
    const s2 = (t * FERRY2.speed + FERRY2.phase * span2 * 2) % (span2 * 2);
    const north2 = s2 > span2;
    ferry2.position.set(FERRY2.x, waterY + Math.sin(t * 0.7 + 1) * FERRY.bob, north2 ? FERRY2.z - (s2 - span2) : -FERRY2.z + s2);
    ferry2.rotation.y = north2 ? Math.PI : 0;
    for (const b of boats) {
      const a = (t / b.period) * Math.PI * 2 + b.phase;
      b.o.position.set(b.x + Math.sin(a * 0.5) * b.amp * 0.15, waterY + Math.sin(t * 1.3 + b.phase) * 0.08, b.z + Math.sin(a) * b.amp);
      b.o.rotation.y = Math.cos(a) >= 0 ? 0 : Math.PI; // bow (+z) along the drift
      b.o.rotation.z = Math.sin(t * 1.1 + b.phase) * 0.04;
    }
  };

  lightHooks.push((p, dir) => {
    sunDir.copy(dir);
    const night = Math.min(p.glow / 3, 1);
    const dim = 1 - NIGHT_DIM * night;
    sea.setLook({
      shallow: scaled(SEA_DAY.shallow, dim),
      deep: scaled(SEA_DAY.deep, dim),
      horizon: p.skyHorizon,
      sky: c1.setHex(p.skyTop).lerp(c2.setHex(p.skyHorizon), 0.24).getHex(),
      sun: p.sunColor,
      glitter: Math.min(p.sunIntensity / 2.5, 1) * (1 - night),
    });
    farMat.color.setHex(0xffffff).lerp(c2.setHex(p.skyHorizon), 0.2).multiplyScalar(dim);
    lightsMat.opacity = Math.min(Math.max((p.glow - 0.2) / 1.3, 0), 1);
    for (const m of lightMeshes) m.visible = lightsMat.opacity > 0.01;
  });
}
