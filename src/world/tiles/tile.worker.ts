import { createGroundSplit, type GroundSplit, type StreetMap } from './groundSplit';
import { attr, colMesh, colShapes, cutoutOf, punch, rawMesh, tileParts, type Attr, type Cutout, type Geo, type Hole, type Palette, type TileBuild } from './tileGeometry';

// A tile's two files, from the bytes to what the batches and rapier take (tileGeometry.ts), off the main thread. First
// message: what every tile needs; then a job per tile, answered in order. A file it can't read is an error: the page
// has three's loader for those.
export type Setup = { palette: Palette; map: StreetMap; holes: Hole[]; compact: boolean; draco: { js: string; wasm: ArrayBuffer } };
export type Ask = { id: number; glb: ArrayBuffer | null; col: ArrayBuffer | null };
export type Answer = { id: number; built?: TileBuild; error?: string };

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Draco = any; // the emscripten module of public/draco

const port = self as unknown as { onmessage: ((e: MessageEvent<Setup | Ask>) => void) | null; postMessage(m: Answer, t?: Transferable[]): void };
let ready: Promise<{ draco: Draco; cutout: Cutout; ground: GroundSplit; holes: Hole[]; compact: boolean }>;

async function setUp({ palette, map, holes, compact, draco: { js, wasm } }: Setup) {
  // The wrapper is a classic script: a module worker can't import it.
  const factory = new Function(`${js}\nreturn DracoDecoderModule;`)();
  const draco = await new Promise<Draco>((done) => {
    factory({ wasmBinary: wasm, onModuleLoaded: (m: Draco) => done({ m }) }); // wrapped: the module has a then()
  });
  return { draco: draco.m, cutout: cutoutOf(palette), ground: createGroundSplit(map), holes, compact };
}

type Gltf = {
  scenes: { nodes: number[] }[];
  nodes: { name?: string; mesh?: number; children?: number[]; matrix?: number[]; translation?: number[]; rotation?: number[]; scale?: number[] }[];
  meshes: { name?: string; primitives: { material?: number; attributes: Record<string, number>; extensions?: { KHR_draco_mesh_compression?: { bufferView: number; attributes: Record<string, number> } } }[] }[];
  materials?: { name?: string }[];
  bufferViews: { byteOffset?: number; byteLength: number }[];
};

// The meshes of a glb as tools/map/export_city.py writes them: Draco throughout, already in world space.
export function* read(draco: Draco, file: ArrayBuffer): Generator<{ name: string; material: string; geo: Geo }> {
  const view = new DataView(file);
  if (view.getUint32(0, true) !== 0x46546c67) throw new Error('not a glb');
  const size = view.getUint32(12, true);
  const gltf: Gltf = JSON.parse(new TextDecoder().decode(new Uint8Array(file, 20, size)));
  const bin = 28 + size;
  for (const node of gltf.nodes) {
    if (node.children || node.matrix || node.translation || node.rotation || node.scale) throw new Error('a node with a transform');
    if (node.mesh === undefined) continue;
    const { name, primitives } = gltf.meshes[node.mesh];
    for (const p of primitives) {
      const packed = p.extensions?.KHR_draco_mesh_compression;
      if (!packed) throw new Error('a mesh without Draco');
      const { byteOffset = 0, byteLength } = gltf.bufferViews[packed.bufferView];
      const geo = decode(draco, new Int8Array(file, bin + byteOffset, byteLength), packed.attributes);
      yield { name: (primitives.length > 1 ? name : node.name) ?? '', material: gltf.materials?.[p.material ?? -1]?.name ?? '', geo };
    }
  }
}

const KINDS: Record<string, [name: string, size: number]> = { POSITION: ['position', 3], NORMAL: ['normal', 3], TEXCOORD_0: ['uv', 2], COLOR_0: ['color', 4] };

function decode(draco: Draco, data: Int8Array, ids: Record<string, number>): Geo {
  const decoder = new draco.Decoder();
  const mesh = new draco.Mesh();
  try {
    if (!decoder.DecodeArrayToMesh(data, data.byteLength, mesh).ok()) throw new Error('Draco could not read it');
    const count = mesh.num_points();
    const attrs: Record<string, Attr> = {};
    for (const [kind, id] of Object.entries(ids)) {
      const [name, size] = KINDS[kind] ?? [];
      if (!name || !size) continue;
      const from = decoder.GetAttributeByUniqueId(mesh, id);
      if (from.num_components() !== size) throw new Error(`${name} of ${from.num_components()}`);
      const wide = name === 'color';
      const bytes = count * size * (wide ? 2 : 4);
      const ptr = draco._malloc(bytes);
      decoder.GetAttributeDataArrayForAllPoints(mesh, from, wide ? draco.DT_UINT16 : draco.DT_FLOAT32, bytes, ptr);
      const heap = draco.HEAPF32.buffer;
      attrs[name] = attr((wide ? new Uint16Array(heap, ptr, count * size) : new Float32Array(heap, ptr, count * size)).slice(), size);
      draco._free(ptr);
    }
    const n = mesh.num_faces() * 3;
    const ptr = draco._malloc(n * 4);
    decoder.GetTrianglesUInt32Array(mesh, n * 4, ptr);
    const index = new Uint32Array(draco.HEAPF32.buffer, ptr, n).slice();
    draco._free(ptr);
    return { attrs, index };
  } finally {
    draco.destroy(mesh);
    draco.destroy(decoder);
  }
}

async function answer({ id, glb, col }: Ask) {
  const { draco, cutout, ground, holes, compact } = await ready;
  const built: TileBuild = { parts: [], shapes: [] };
  if (glb) {
    for (const { name, material, geo } of read(draco, glb)) {
      if (Object.keys(geo.attrs).length < 4) throw new Error(`${name}: an attribute is missing`);
      const mesh = rawMesh(name, material, geo);
      punch(mesh, holes);
      for (const _ of tileParts(mesh, cutout, ground, built.parts, compact));
    }
  }
  if (col) for (const { name, geo } of read(draco, col)) for (const _ of colShapes(colMesh(name, geo.attrs.position.array as Float32Array, geo.index), built.shapes));
  const buffers = new Set<ArrayBufferLike>(); // a set: some may share one
  for (const { geo } of built.parts) {
    buffers.add(geo.index.buffer);
    for (const a of Object.values(geo.attrs)) buffers.add(a.array.buffer);
  }
  for (const s of built.shapes) {
    buffers.add(s.pos.buffer);
    if (s.index) buffers.add(s.index.buffer);
  }
  port.postMessage({ id, built }, [...buffers] as ArrayBuffer[]);
}

port.onmessage = ({ data }) => {
  if ('palette' in data) ready = setUp(data);
  else answer(data).catch((err) => port.postMessage({ id: data.id, error: String(err) }));
};
