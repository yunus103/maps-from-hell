// Called by Blender. Keep the original vertex/normal/UV tuples together, even
// at coincident positions on opposite sides of a texture island.
import { readFileSync, writeFileSync } from 'node:fs';
import { MeshoptSimplifier as simplify } from 'meshoptimizer';

const [input, output, count, target, vehicle, part] = process.argv.slice(2);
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
// Metres from the source centreline and floor. Each car has a different
// underbody, window sill, end of windscreen and side moulding profile.
// [floor height, floor half-width, floor half-length, belt, glass extent,
//  trim inset from centreline, lower trim height, upper trim height]
const regions = {
  sedan:   [.39, .77, 2.08, .83, 1.25, .79, .49, .69],
  hatch:   [.35, .69, 1.72, .82, 1.04, .74, .44, .64],
  taxi:    [.40, .79, 2.07, .89, 1.18, .79, .59, .88],
  minivan: [.38, .75, 1.97, .94, 1.34, .81, .49, .75],
  esuv:    [.42, .81, 2.08, .96, 1.28, .86, .42, .66],
  van:     [.42, .77, 2.27, 1.12, 1.51, .84, .54, .78],
  muscle:  [.36, .82, 2.18, .81, 1.20, .84, .40, .58],
};
let floor = indices, panels = indices;
if (vehicle === 'moto') {
  // Keep the handlebar, mirrors, lights and delivery box during the first pass.
  if (part === 'body') panels = reduce(indices, .001, (x, y, z) => y > .8 || z > .75);
} else {
  const [h, w, l, belt, end, trim, lo, hi] = regions[vehicle];
  floor = reduce(indices, .005, (x, y, z) => y > h || x > w || z > l);
  panels = reduce(floor, .00095, (x, y, z) =>
    (y > belt && (x > .45 || z > end)) || (y > lo && x > trim && y < hi));
}
const triangles = reduce(panels, .025);
console.log(vehicle, part, 'triangles', [indices, floor, panels, triangles].map(a => a.length / 3));
writeFileSync(output, triangles);
