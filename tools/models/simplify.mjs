// meshoptimizer bridge of pack_lib.py: node simplify.mjs <in> <out>. In: u32 header size, JSON header, positions,
// attributes, indices, then one lock byte per vertex if the header says so. Out: the kept triangles' indices.
import { readFileSync, writeFileSync } from 'node:fs';
import { MeshoptSimplifier as S } from 'meshoptimizer';

const [input, output] = process.argv.slice(2);
const file = readFileSync(input);
const data = file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength);
const size = new DataView(data).getUint32(0, true);
const h = JSON.parse(new TextDecoder().decode(new Uint8Array(data, 4, size)));
let at = 4 + size;
const take = (T, n) => {
  const a = new T(data, at, n);
  at += a.byteLength;
  return a;
};
const positions = take(Float32Array, h.n * 3);
const attributes = take(Float32Array, h.n * h.k);
const indices = take(Uint32Array, (data.byteLength - at - (h.lock ? h.n : 0)) / 4);
const lock = h.lock ? take(Uint8Array, h.n) : null;
await S.ready;
const [out] = S.simplifyWithAttributes(indices, positions, 3, attributes, h.k, h.weights, lock, h.target, h.error, ['ErrorAbsolute', ...h.options]);
writeFileSync(output, out);
