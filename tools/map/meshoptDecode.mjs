// Rewrites a GLB that uses EXT_meshopt_compression (Tripo's viewer files) as a plain GLB Blender can import.
// Usage: node tools/map/meshoptDecode.mjs in.glb out.glb   (decoder: three's bundled meshopt_decoder)
import { readFileSync, writeFileSync } from 'node:fs';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const [, , inPath, outPath] = process.argv;
const glb = readFileSync(inPath);
const jsonLen = glb.readUInt32LE(12);
const json = JSON.parse(glb.subarray(20, 20 + jsonLen).toString('utf8'));
const binStart = 20 + jsonLen + 8;
const bin = glb.subarray(binStart, binStart + glb.readUInt32LE(20 + jsonLen));
if (json.buffers.length !== 1 && !json.buffers.every((b, i) => i === 0 || b.extensions?.EXT_meshopt_compression?.fallback)) {
  throw new Error('expected one data buffer (+ meshopt fallback buffers)');
}

await MeshoptDecoder.ready;
const parts = [];
let offset = 0;
for (const view of json.bufferViews) {
  const ext = view.extensions?.EXT_meshopt_compression;
  let data;
  if (ext) {
    const src = bin.subarray(ext.byteOffset ?? 0, (ext.byteOffset ?? 0) + ext.byteLength);
    data = new Uint8Array(ext.count * ext.byteStride);
    MeshoptDecoder.decodeGltfBuffer(data, ext.count, ext.byteStride, src, ext.mode, ext.filter ?? 'NONE');
    delete view.extensions.EXT_meshopt_compression;
    if (!Object.keys(view.extensions).length) delete view.extensions;
    view.byteStride = ext.mode === 'ATTRIBUTES' ? ext.byteStride : undefined;
  } else {
    data = bin.subarray(view.byteOffset ?? 0, (view.byteOffset ?? 0) + view.byteLength);
  }
  const pad = (4 - (offset % 4)) % 4;
  if (pad) parts.push(new Uint8Array(pad));
  offset += pad;
  view.buffer = 0;
  view.byteOffset = offset;
  view.byteLength = data.byteLength;
  parts.push(data);
  offset += data.byteLength;
}
json.buffers = [{ byteLength: offset }];
json.extensionsUsed = (json.extensionsUsed ?? []).filter((e) => e !== 'EXT_meshopt_compression');
json.extensionsRequired = (json.extensionsRequired ?? []).filter((e) => e !== 'EXT_meshopt_compression');
if (!json.extensionsRequired.length) delete json.extensionsRequired;

const binOut = Buffer.concat([...parts.map((p) => Buffer.from(p.buffer, p.byteOffset, p.byteLength)), Buffer.alloc((4 - (offset % 4)) % 4)]);
let jsonOut = Buffer.from(JSON.stringify(json), 'utf8');
jsonOut = Buffer.concat([jsonOut, Buffer.alloc((4 - (jsonOut.length % 4)) % 4, 0x20)]);
const header = Buffer.alloc(12);
header.writeUInt32LE(0x46546c67, 0);
header.writeUInt32LE(2, 4);
header.writeUInt32LE(12 + 8 + jsonOut.length + 8 + binOut.length, 8);
const chunk = (len, type) => { const b = Buffer.alloc(8); b.writeUInt32LE(len, 0); b.writeUInt32LE(type, 4); return b; };
writeFileSync(outPath, Buffer.concat([header, chunk(jsonOut.length, 0x4e4f534a), jsonOut, chunk(binOut.length, 0x004e4942), binOut]));
console.log(`${outPath}: ${json.bufferViews.length} views, ${offset} bytes`);
