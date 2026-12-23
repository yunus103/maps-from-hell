import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { MOBILE } from './quality';

// One glTF loader for everything: every DRACOLoader starts up to four decoder workers of its own, each with its own
// copy of the wasm and its heap. A phone gets two: its big cores.
export const draco = new DRACOLoader().setDecoderPath(`${import.meta.env.BASE_URL}draco/`).setWorkerLimit(MOBILE ? 2 : 4);
export const gltfLoader = new GLTFLoader().setDRACOLoader(draco);
