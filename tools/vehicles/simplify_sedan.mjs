// Called by Blender. Keep the original vertex/normal/UV tuples together, even
// at coincident positions on opposite sides of a texture island.
import { readFileSync, writeFileSync } from 'node:fs';
import { MeshoptSimplifier as simplify } from 'meshoptimizer';

const [input, output, count, target] = process.argv.slice(2);
const data = readFileSync(input);
const n = Number(count);
const positions = new Float32Array(data.buffer, data.byteOffset, n * 3);
const attributes = new Float32Array(data.buffer, data.byteOffset + n * 12, n * 6);
const indices = new Uint32Array(data.buffer, data.byteOffset + n * 36, (data.byteLength - n * 36) / 4);
await simplify.ready;
// Normal, UV and paint contrast. Keep the source vertices at UV seams.
const weights = [.25, .25, .25, 10, 10, .24];
function reduce(faces, maxError, protect) {
  const lock = protect ? new Uint8Array(n) : null;
  if (lock) {
    for (let i = 0; i < n; i++) {
      lock[i] = +protect(Math.abs(positions[3*i]), positions[3*i+1], Math.abs(positions[3*i+2]));
    }
  }
  return simplify.simplifyWithAttributes(
    faces, positions, 3, attributes, 6, weights, lock, Number(target) * 3, maxError, [],
  )[0];
}
// Sedan-specific regions in metres. Spend the first reductions on the floor,
// then on broad panels before allowing changes to glass, handles and mouldings.
const floor = reduce(indices, .005, (x, y, z) => y > .39 || x > .77 || z > 2.08);
const panels = reduce(floor, .00095, (x, y, z) =>
  (y > .83 && (x > .45 || z > 1.25)) || (y > .49 && x > .79 && y < .69));
const triangles = reduce(panels, .025);
console.log('Sedan body triangles', [indices, floor, panels, triangles].map(a => a.length / 3));
writeFileSync(output, triangles);
