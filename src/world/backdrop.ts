import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import type { MapData } from './mapData';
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
const HAZE_DIST = 380; // m to ~63 % of the way
const HAZE_FAR_RIBBONS = 0.9;
const HAZE_MID = 0.85;
const HAZE_LIGHTS = 0.35;
const FERRY = { x: 470, z: 650, speed: 5, bob: 0.12 }; // crosses x = FERRY.x between z = ±FERRY.z, m/s
const SEA_DAY = { shallow: 0x2fb8b0, deep: 0x1a5fa6 };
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

const c1 = new THREE.Color();
const c2 = new THREE.Color();
const scaled = (hex: number, k: number) => c1.setHex(hex).multiplyScalar(k).getHex();

export async function createBackdrop(scene: THREE.Scene, map: MapData) {
  const waterY = Math.min(...map.water.map((w) => w.y));
  const sea = createSea({ water: map.water, skirtRadius: SKIRT });
  scene.add(sea.group);

  const base = import.meta.env.BASE_URL;
  const loader = new GLTFLoader();
  const [far, mid, ferry] = await Promise.all(
    ['map/skyline.glb', 'map/skyline_mid.glb', 'models/props/ferry.glb'].map((f) => loader.loadAsync(`${base}${f}`)),
  );

  const farMat = new THREE.MeshBasicMaterial({ vertexColors: true });
  haze(farMat, HAZE_FAR_RIBBONS);
  const midMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9 });
  haze(midMat, HAZE_MID);
  const lightsMat = new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: 0, depthWrite: false });
  haze(lightsMat, HAZE_LIGHTS);
  const skyline = new THREE.Group();
  skyline.name = 'skyline';
  skyline.position.y = waterY;
  const lightMeshes: THREE.Mesh[] = [];
  for (const [root, mat] of [[far.scene, farMat], [mid.scene, midMat]] as const) {
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const lights = /lights/.test((mesh.material as THREE.Material).name);
      mesh.material = lights ? lightsMat : mat;
      if (lights) lightMeshes.push(mesh);
    });
    skyline.add(root);
  }
  scene.add(skyline);

  ferry.scene.position.set(FERRY.x, waterY, -FERRY.z);
  scene.add(ferry.scene);
  const sunDir = new THREE.Vector3();
  // The surface mesh is drawn whenever any sea is in view; that's when the waves and the ferry need to move.
  sea.group.children[0].onBeforeRender = () => {
    const t = performance.now() / 1000;
    sea.update(t, sunDir);
    // Back and forth; the turn happens at the far ends, deep in the haze.
    const span = FERRY.z * 2;
    const s = (t * FERRY.speed) % (span * 2);
    const north = s > span;
    ferry.scene.position.z = north ? FERRY.z - (s - span) : -FERRY.z + s;
    ferry.scene.position.y = waterY + Math.sin(t * 0.8) * FERRY.bob;
    ferry.scene.rotation.y = north ? Math.PI : 0;
  };

  lightHooks.push((p, dir) => {
    sunDir.copy(dir);
    const night = Math.min(p.glow / 3, 1);
    const dim = 1 - NIGHT_DIM * night;
    sea.setLook({
      shallow: scaled(SEA_DAY.shallow, dim),
      deep: scaled(SEA_DAY.deep, dim),
      horizon: p.skyHorizon,
      sky: c1.setHex(p.skyTop).lerp(c2.setHex(p.skyHorizon), 0.5).getHex(),
      sun: p.sunColor,
      glitter: Math.min(p.sunIntensity / 2.5, 1) * (1 - night),
    });
    farMat.color.setHex(0xffffff).lerp(c2.setHex(p.skyHorizon), 0.2).multiplyScalar(dim);
    lightsMat.opacity = Math.min(Math.max((p.glow - 0.2) / 1.3, 0), 1);
    for (const m of lightMeshes) m.visible = lightsMat.opacity > 0.01;
  });
}
