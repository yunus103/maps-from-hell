import * as THREE from 'three';

// three draws a transparent DoubleSide material in two passes (back faces, then front faces) by flipping
// material.side and setting needsUpdate before each pass: two program lookups (getParameters + cache key, KBs of
// garbage and tens of µs) per object per frame. A [back, front] material pair over two whole-geometry groups is
// drawn by three as the same two passes, back to back, without touching either material.
// Only for materials nothing changes at runtime, unless the caller changes both halves.
export function splitTwoSided(mesh: THREE.Mesh, pair: [THREE.Material, THREE.Material]) {
  const g = mesh.geometry;
  if (g.groups.length === 0) {
    g.addGroup(0, Infinity, 0);
    g.addGroup(0, Infinity, 1);
  }
  mesh.material = pair;
}

// A ShaderMaterial's halves share its uniforms object, so uniform animation keeps working through the original.
export function twoSidedPair<M extends THREE.Material>(m: M): [M, M] {
  const back = m.clone() as M;
  const front = m.clone() as M;
  back.side = THREE.BackSide;
  front.side = THREE.FrontSide;
  if (m instanceof THREE.ShaderMaterial) (back as unknown as THREE.ShaderMaterial).uniforms = (front as unknown as THREE.ShaderMaterial).uniforms = m.uniforms;
  return [back, front];
}
