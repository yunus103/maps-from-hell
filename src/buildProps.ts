// The loose parts of the scrap car's week (tools/models/build_props.py): the battering ram, which every vehicle can wear, and
// what stands about the car on the garage's stage and in its cutscenes. One file, fetched when something of it is first shown.
import * as THREE from 'three';
import { gltfLoader } from './gltf';
import { KIT_MAT } from './partsModel';
import { MOBILE } from './quality';

export const BUILD_DIR = `${import.meta.env.BASE_URL}models/build/`;
export const PROPS_FILE = `${BUILD_DIR}props.glb`;
export type PropId =
  | 'kocbasi' | 'kocbasi_lite' | 'kocbasi_moto' | 'block' | 'plank' | 'jack' | 'ferry_horn' | 'key' | 'spray' | 'tarp';

let parts: Map<string, THREE.BufferGeometry> | null = null;
let loading: Promise<void> | null = null;

export const propsLoaded = () => parts !== null;
export function loadProps(): Promise<void> {
  loading ??= gltfLoader.loadAsync(PROPS_FILE).then(({ scene }) => {
    parts = new Map();
    for (const o of scene.children) if (o instanceof THREE.Mesh) parts.set(o.name, o.geometry);
  }).catch((err) => {
    loading = null; // asked for again, it gets another try
    throw err;
  });
  return loading;
}

/** Its geometry is shared: whoever takes the mesh off leaves it alone (userData.shared). */
export function propMesh(id: PropId): THREE.Mesh | null {
  const g = parts?.get(id);
  if (!g) return null;
  const m = new THREE.Mesh(g, KIT_MAT);
  m.name = id;
  m.userData.shared = true;
  m.castShadow = true;
  return m;
}

// Where the ram goes: its foot on the bumper's face (m, model space) and its size.
const RAM: Record<string, { y: number; z: number; size?: number; moto?: true }> = {
  'sedan.glb': { y: 0.47, z: 2.26 },
  'taxi.glb': { y: 0.46, z: 2.27 },
  'hatch.glb': { y: 0.46, z: 1.9, size: 0.92 },
  'minivan.glb': { y: 0.48, z: 2.13 },
  'van.glb': { y: 0.52, z: 2.46, size: 1.06 },
  'esuv.glb': { y: 0.46, z: 2.295 },
  'muscle.glb': { y: 0.45, z: 2.3 },
  'super.glb': { y: 0.39, z: 2.285, size: 0.96 },
  'moto.glb': { y: 0.72, z: 0.65, moto: true },
};
export const RAM_FILES = Object.keys(RAM);

/** The ram as it sits on this vehicle; null where it has no place, or before loadProps() is through. */
export function ramMesh(file: string, stage: boolean): THREE.Mesh | null {
  const at = RAM[file];
  const m = at && propMesh(at.moto ? 'kocbasi_moto' : MOBILE && !stage ? 'kocbasi_lite' : 'kocbasi');
  if (!m) return null;
  m.position.set(0, at.y, at.z);
  m.scale.setScalar(at.size ?? 1);
  return m;
}
