// What wheels are built from: parts around the x axis, the tyre's radius 1, the outer face at +x.
import * as THREE from 'three';

export const SEG = 30;

export function tint(g: THREE.BufferGeometry, color: number, k = 1): THREE.BufferGeometry {
  const c = new THREE.Color(color).multiplyScalar(k);
  const arr = new Float32Array(g.attributes.position.count * 3);
  for (let i = 0; i < arr.length; i += 3) arr.set([c.r, c.g, c.b], i);
  g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
  g.deleteAttribute('uv');
  return g;
}

// Surface of revolution from [radius, x] points.
export const ring = (points: [number, number][], color: number, k = 1) =>
  tint(new THREE.LatheGeometry(points.map(([r, x]) => new THREE.Vector2(r, x)), SEG).rotateZ(-Math.PI / 2), color, k);

export type Spoke = { r0: number; r1: number; w0: number; w1: number; x0: number; x1: number; depth: number; lean?: number };
// A tapering bar from the hub (r0, front face at x0) to the rim (r1, x1), `lean` rad further round at the rim.
export function spoke(angle: number, s: Spoke, color: number): THREE.BufferGeometry {
  const g = new THREE.BoxGeometry(1, 1, 1);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const out = p.getY(i) > 0;
    const r = out ? s.r1 : s.r0;
    const across = p.getZ(i) * (out ? s.w1 : s.w0);
    const x = (out ? s.x1 : s.x0) + (p.getX(i) - 0.5) * s.depth;
    const a = angle + (out ? s.lean ?? 0 : 0);
    p.setXYZ(i, x, Math.cos(a) * r - Math.sin(a) * across, Math.sin(a) * r + Math.cos(a) * across);
  }
  g.computeVertexNormals();
  return tint(g, color);
}
export const around = <T>(n: number, f: (angle: number, i: number) => T): T[] => Array.from({ length: n }, (_, i) => f((i / n) * Math.PI * 2, i));

// spokes: everything on the face, seen from x (1 or -1). hub: the cap's colour, none if the face has its own middle.
export type Rim = { r: number; lip: number; lipColor: number; barrel: number; hub?: number; disc: number; spokes: (x: number) => THREE.BufferGeometry[]; letters?: boolean };
