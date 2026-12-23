import * as THREE from 'three';
import { ADDS_LIGHT } from '../direct';

// Night light pools: an additive warm disc on the ground under every street lamp, all in one InstancedMesh (one
// draw call, no lights). setLampPools(f) fades them with the lighting's night factor (0 = day, 1 = full night).

const RADIUS = 7;
const PEAK = 0.55; // opacity at full night
// Pools float just above the sidewalk slabs, so they also light the curb side; on the road that is 17 cm up,
// which reads as nothing from a chase camera.
const LIFT = 0.02;

function falloff(): THREE.DataTexture {
  const n = 64;
  const data = new Uint8Array(n * n * 4);
  for (let j = 0; j < n; j++) {
    for (let i = 0; i < n; i++) {
      const r = Math.hypot(i + 0.5 - n / 2, j + 0.5 - n / 2) / (n / 2);
      const v = Math.round(255 * Math.max(0, 1 - r) ** 2);
      data.set([v, v, v, 255], (j * n + i) * 4);
    }
  }
  const tex = new THREE.DataTexture(data, n, n);
  tex.magFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  return tex;
}

const material = new THREE.MeshBasicMaterial({
  map: falloff(),
  color: 0xffc98a,
  transparent: true,
  opacity: 0,
  blending: THREE.AdditiveBlending,
  depthWrite: false,
  fog: false,
});
material.defines = ADDS_LIGHT;
let mesh: THREE.InstancedMesh | null = null;

// One pool under each lamp lens position, on the ground height `ground` gives for it.
export function createLampPools(scene: THREE.Scene, lamps: THREE.Vector3[], ground: (p: THREE.Vector3, i: number) => number) {
  const geo = new THREE.PlaneGeometry(RADIUS * 2, RADIUS * 2).rotateX(-Math.PI / 2);
  mesh = new THREE.InstancedMesh(geo, material, lamps.length);
  const m = new THREE.Matrix4();
  lamps.forEach((p, i) => mesh!.setMatrixAt(i, m.makeTranslation(p.x, ground(p, i) + LIFT, p.z)));
  mesh.instanceMatrix.needsUpdate = true;
  mesh.computeBoundingSphere();
  mesh.name = 'lampPools';
  mesh.visible = false;
  mesh.renderOrder = 1;
  mesh.matrixAutoUpdate = false;
  scene.add(mesh);
}

export function setLampPools(f: number) {
  material.opacity = f * PEAK;
  if (mesh) mesh.visible = f > 0.01;
}
