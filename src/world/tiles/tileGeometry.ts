import type { GroundSplit } from './groundSplit';
import type { PaintCls } from '../paintKit';

// The heavy half of building a streamed tile, on plain arrays: its meshes sorted by material class, cut into cells and
// packed for the batches (batchPool.ts), its collision meshes turned into the shapes rapier takes. tile.worker.ts runs
// it; when the worker can't, the page runs the same generators in slices (cityMap.ts).

export type Cls = 'plaster' | 'kit' | 'leaf' | 'kit2' | 'signs' | 'shadow' | 'lm' | 'ground' | PaintCls;
export type Attr = { array: Float32Array | Uint16Array | Int8Array; size: number };
export type Geo = { attrs: Record<string, Attr>; index: Uint32Array | Uint16Array; box?: number[] /* min, max */; sphere?: number[] /* centre, radius */ };
// cls: the whole mesh is of that class; null = ground, kit and leaf cards, told apart by triangle.
export type RawMesh = { name: string; cls: Cls | null; geo: Geo };
export type Part = { cls: Cls; geo: Geo };
export type ColMesh = { pos: Float32Array; index: Uint32Array | Uint16Array; solid: boolean; thin: boolean; friction?: number };
// index: null = the convex hull of the points.
export type Shape = { pos: Float32Array; index: Uint32Array | null; seams: boolean /* rapier's internal-edge fix */; thin: boolean; friction?: number };
export type Palette = { mask: Uint8Array; width: number; height: number };
// A street drawn by hand: the triangles of the meshes `of` with their centre inside the outline are left out.
export type Hole = { of: RegExp; outline: [number, number][] };
export type TileBuild = { parts: Part[]; shapes: Shape[] };

export const CHUNK = 64;
export const cellKey = (ix: number, iz: number) => (ix + 32768) * 65536 + (iz + 32768);
export const BESPOKE_TRIS = 100; // bespoke geometry work costs about one insert per this many triangles
const TILE_TRIS = 2000; // bespoke meshes bigger than this are cut into CHUNK cells so they cull per cell
const SPLIT_TRIS = 3000;
const WELD_SLICE = 6000; // vertices per collider weld slice
const COL_TRIS = 1000; // triangles per ground collider: rapier builds one in a single step, ~1.4 µs a triangle on a PC

const WHOLE: Record<string, Cls> = {
  M_Luleci: 'plaster', M_lm: 'lm', M_signs: 'signs', M_shadow: 'shadow', M_kit2: 'kit2', P_a: 'p', P_leaf: 'pleaf', P_glass: 'pglass', P_shop: 'pshop',
};
export const rawMesh = (name: string, material: string, geo: Geo): RawMesh => ({ name, cls: WHOLE[material] ?? null, geo });

export const attr = (array: Attr['array'], size: number): Attr => ({ array, size });

export function boxOf(p: ArrayLike<number>) {
  let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
  for (let i = 0; i < p.length; i += 3) {
    const x = p[i], y = p[i + 1], z = p[i + 2];
    if (x < x0) x0 = x;
    if (x > x1) x1 = x;
    if (y < y0) y0 = y;
    if (y > y1) y1 = y;
    if (z < z0) z0 = z;
    if (z > z1) z1 = z;
  }
  return [x0, y0, z0, x1, y1, z1];
}

export type Cutout = (u: number, v: number) => boolean;

// Whether the palette is see-through at (u, v) (glTF UVs, v = 0 at the top).
export const cutoutOf = ({ mask, width, height }: Palette): Cutout => (u, v) => {
  const x = Math.min(Math.max(Math.floor(u * width), 0), width - 1);
  const y = Math.min(Math.max(Math.floor(v * height), 0), height - 1);
  const pixel = y * width + x;
  return (mask[pixel >> 3] & (1 << (pixel & 7))) !== 0;
};

// Leaf cards (alpha-cut foliage) go to their own batch, split per triangle: modules arrive merged, so a facade with
// one potted plant would otherwise go to the leaf batch whole. A triangle counts as a card if the palette is cut out
// at its centre or partway towards any corner (corners themselves can sit on a neighbouring tile's edge).
// A generator so a big streamed mesh splits over several frames: yields every SPLIT_TRIS triangles.
function* splitLeaves(g: Geo, cutout: Cutout): Generator<number, { kit: number[]; leaf: number[] }> {
  const uv = g.attrs.uv.array;
  const idx = g.index;
  const out = { kit: [] as number[], leaf: [] as number[] };
  for (let t = 0; t < idx.length; t += 3) {
    if (t && t % (SPLIT_TRIS * 3) === 0) yield SPLIT_TRIS / BESPOKE_TRIS;
    let cu = 0;
    let cv = 0;
    for (let k = 0; k < 3; k++) {
      cu += uv[idx[t + k] * 2] / 3;
      cv += uv[idx[t + k] * 2 + 1] / 3;
    }
    let leaf = cutout(cu, cv);
    for (let k = 0; k < 3 && !leaf; k++) leaf = cutout(cu + (uv[idx[t + k] * 2] - cu) * 0.75, cv + (uv[idx[t + k] * 2 + 1] - cv) * 0.75);
    // Almost every mesh is entirely opaque. Only make the second copy of
    // its indices once a card actually needs separating.
    if (leaf && !out.leaf.length) for (let j = 0; j < t; j++) out.kit.push(idx[j]);
    if (leaf || out.leaf.length) (leaf ? out.leaf : out.kit).push(idx[t], idx[t + 1], idx[t + 2]);
  }
  return out;
}

// Splits a world-space geometry into `size` cells by triangle centroid; yields work units between slices.
export function* chunkCut(g: Geo, size = CHUNK): Generator<number, Geo[]> {
  const pos = g.attrs.position.array;
  const idx = g.index;
  const groups = new Map<number, number[]>();
  for (let t = 0; t < idx.length; t += 3) {
    if (t && t % (SPLIT_TRIS * 3) === 0) yield SPLIT_TRIS / BESPOKE_TRIS;
    let cx = 0;
    let cz = 0;
    for (let k = 0; k < 3; k++) {
      cx += pos[idx[t + k] * 3];
      cz += pos[idx[t + k] * 3 + 2];
    }
    const key = cellKey(Math.floor(cx / 3 / size), Math.floor(cz / 3 / size));
    let list = groups.get(key);
    if (!list) groups.set(key, (list = []));
    list.push(idx[t], idx[t + 1], idx[t + 2]);
  }
  const out: Geo[] = [];
  for (const list of groups.values()) {
    out.push(subset(g, list));
    yield list.length / 3 / BESPOKE_TRIS;
  }
  return out;
}

// A compact geometry of the triangles in `list` (indices into g's vertices).
function subset(g: Geo, list: number[]): Geo {
  const at = new Int32Array(g.attrs.position.array.length / 3).fill(-1);
  const from: number[] = [];
  const index = new Uint32Array(list.length);
  for (let i = 0; i < list.length; i++) {
    const v = list[i];
    if (at[v] < 0) at[v] = from.push(v) - 1;
    index[i] = at[v];
  }
  const attrs: Geo['attrs'] = {};
  for (const name of Object.keys(g.attrs)) {
    const { array, size } = g.attrs[name];
    const arr = new (array.constructor as Float32ArrayConstructor)(from.length * size);
    for (let r = 0, o = 0; r < from.length; r++) for (let k = 0, v = from[r] * size; k < size; k++) arr[o++] = array[v + k];
    attrs[name] = attr(arr, size);
  }
  return { attrs, index };
}

// One mesh's parts. Yields work units (≈ inserts) between its steps.
export function* meshParts({ name, cls, geo }: RawMesh, cutout: Cutout, parts: Part[], ground?: GroundSplit): Generator<number, void> {
  yield geo.index.length / 3 / BESPOKE_TRIS;
  if (cls) {
    parts.push({ cls, geo });
    return;
  }
  if (ground) {
    const split = yield* ground(geo, name);
    if (split.ground) {
      parts.push({ cls: 'ground', geo: split.ground });
      if (!split.rest!.length) return;
      geo = subset(geo, split.rest!);
    }
  }
  const { kit, leaf } = yield* splitLeaves(geo, cutout);
  if (!leaf.length) parts.push({ cls: 'kit', geo });
  else {
    if (kit.length) parts.push({ cls: 'kit', geo: subset(geo, kit) });
    yield kit.length / 3 / BESPOKE_TRIS;
    parts.push({ cls: 'leaf', geo: subset(geo, leaf) });
  }
}

// One mesh of a tile as the batches take it: its parts, the big ones cut into cells, packed.
export function* tileParts(mesh: RawMesh, cutout: Cutout, ground: GroundSplit, out: Part[], compact = false): Generator<number, void> {
  const parts: Part[] = [];
  yield* meshParts(mesh, cutout, parts, ground);
  for (const { cls, geo } of parts) {
    // A long road can straddle the entire short view on Ultra. Split only
    // render geometry, preserving triangles and the separate physics mesh.
    const fine = compact && (cls === 'kit' || cls === 'ground');
    const geos = geo.index.length / 3 > (fine ? 600 : TILE_TRIS) ? yield* chunkCut(geo, fine ? 24 : CHUNK) : [geo];
    for (const g of geos) {
      out.push({ cls, geo: packed(g) });
      yield g.index.length / 3 / BESPOKE_TRIS;
    }
  }
}

// With its normals in 4 bytes instead of 12 (off by up to 0.4 degrees), its box and its sphere (as three has them).
function packed(g: Geo): Geo {
  const p = g.attrs.position.array, from = g.attrs.normal.array;
  const n = from.length / 3;
  const to = new Int8Array(n * 4);
  for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) to[i * 4 + k] = Math.round(from[i * 3 + k] * 127);
  const box = boxOf(p);
  const x = (box[0] + box[3]) / 2, y = (box[1] + box[4]) / 2, z = (box[2] + box[5]) / 2;
  let far = 0;
  for (let i = 0; i < p.length; i += 3) far = Math.max(far, (p[i] - x) ** 2 + (p[i + 1] - y) ** 2 + (p[i + 2] - z) ** 2);
  return { attrs: { ...g.attrs, normal: attr(to, 4) }, index: g.index, box, sphere: [x, y, z, Math.sqrt(far)] };
}

export function inside(poly: [number, number][], x: number, z: number) {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [ax, az] = poly[i];
    const [bx, bz] = poly[j];
    if (az > z !== bz > z && x < ((bx - ax) * (z - az)) / (bz - az) + ax) hit = !hit;
  }
  return hit;
}

export function punch(mesh: RawMesh, holes: Hole[]) {
  const outline = holes.find((h) => h.of.test(mesh.name))?.outline;
  if (!outline) return;
  const pos = mesh.geo.attrs.position.array, idx = mesh.geo.index;
  const x0 = Math.min(...outline.map((p) => p[0])), x1 = Math.max(...outline.map((p) => p[0]));
  const z0 = Math.min(...outline.map((p) => p[1])), z1 = Math.max(...outline.map((p) => p[1]));
  const keep: number[] = [];
  for (let t = 0; t < idx.length; t += 3) {
    const a = idx[t] * 3, b = idx[t + 1] * 3, c = idx[t + 2] * 3;
    const x = (pos[a] + pos[b] + pos[c]) / 3, z = (pos[a + 2] + pos[b + 2] + pos[c + 2]) / 3;
    if (!(x >= x0 && x <= x1 && z >= z0 && z <= z1 && inside(outline, x, z))) keep.push(idx[t], idx[t + 1], idx[t + 2]);
  }
  if (keep.length < idx.length) mesh.geo.index = new Uint32Array(keep);
}

// ---------- Collision ----------

export function colMesh(name: string, pos: Float32Array, index: ColMesh['index']): ColMesh {
  const thin = name.startsWith('COL_arcade');
  const solid = thin || /^COL_(bld|block|landmarks)/.test(name);
  // Walls the car slides along rather than sticks to.
  const friction = solid || /^COL_(quay|roundabout|stairs)/.test(name) ? 0.2 : undefined;
  return { pos, index, solid, thin, friction };
}

export function* colShapes(mesh: ColMesh, out: Shape[]): Generator<number, void> {
  if (mesh.solid) yield* solids(mesh, out);
  // Without the internal-edge fix the wheels catch on the seams between flat triangles.
  else for (const { pos, index } of patches(mesh.pos, mesh.index)) out.push({ pos, index, seams: true, thin: mesh.thin, friction: mesh.friction });
}

// The same triangles in compact pieces of at most COL_TRIS: halved across the longer side until they fit.
function* patches(pos: Float32Array, index: ColMesh['index']): Generator<{ pos: Float32Array; index: Uint32Array }> {
  const count = index.length / 3;
  if (count <= COL_TRIS) return yield { pos, index: Uint32Array.from(index) };
  const mid = [0, 2].map((axis) => Float32Array.from({ length: count }, (_, t) => pos[index[t * 3] * 3 + axis] + pos[index[t * 3 + 1] * 3 + axis] + pos[index[t * 3 + 2] * 3 + axis]));
  const halve = function* (tris: Uint32Array): Generator<Uint32Array> {
    if (tris.length <= COL_TRIS) return yield tris;
    const [w, d] = mid.map((m) => tris.reduce((hi, t) => Math.max(hi, m[t]), -Infinity) - tris.reduce((lo, t) => Math.min(lo, m[t]), Infinity));
    const by = mid[w > d ? 0 : 1];
    tris.sort((a, b) => by[a] - by[b]);
    yield* halve(tris.subarray(0, tris.length >> 1));
    yield* halve(tris.subarray(tris.length >> 1));
  };
  for (const tris of halve(Uint32Array.from({ length: count }, (_, t) => t))) {
    const ids = new Map<number, number>(); // vertex → its place in the piece
    const part = new Uint32Array(tris.length * 3);
    tris.forEach((t, n) => {
      for (let k = 0; k < 3; k++) {
        const v = index[t * 3 + k];
        let id = ids.get(v);
        if (id === undefined) ids.set(v, (id = ids.size));
        part[n * 3 + k] = id;
      }
    });
    const xyz = new Float32Array(ids.size * 3);
    for (const [v, id] of ids) xyz.set(pos.subarray(v * 3, v * 3 + 3), id * 3);
    yield { pos: xyz, index: part };
  }
}

// Building boxes become solid convex hulls (no tunnelling through a one-sided wall at speed); any other shape in
// the same mesh stays a trimesh.
function* solids({ pos, index, thin, friction }: ColMesh, out: Shape[]): Generator<number, void> {
  // Weld by position to the millimetre (as mergeVertices(…, 1e-3)), so a box's faces form one component. Sliced.
  const count = pos.length / 3;
  const remap = new Uint32Array(count);
  const keys = new Map<string, number>();
  const xyz: number[] = [];
  for (let v = 0; v < count; v++) {
    if (v && v % WELD_SLICE === 0) yield WELD_SLICE / BESPOKE_TRIS;
    const x = pos[v * 3], y = pos[v * 3 + 1], z = pos[v * 3 + 2];
    const key = `${Math.round(x * 1000)},${Math.round(y * 1000)},${Math.round(z * 1000)}`;
    let id = keys.get(key);
    if (id === undefined) {
      keys.set(key, (id = keys.size));
      xyz.push(x, y, z);
    }
    remap[v] = id;
  }
  const idx = Uint32Array.from(index, (v) => remap[v]);
  const parent = Uint32Array.from(Array(keys.size).keys());
  const find = (v: number): number => (parent[v] === v ? v : (parent[v] = find(parent[v])));
  for (let t = 0; t < idx.length; t += 3) {
    parent[find(idx[t + 1])] = find(idx[t]);
    parent[find(idx[t + 2])] = find(idx[t]);
  }
  yield idx.length / 3 / BESPOKE_TRIS;
  const comps = new Map<number, { verts: Set<number>; tris: number[] }>();
  for (let t = 0; t < idx.length; t += 3) {
    const r = find(idx[t]);
    let c = comps.get(r);
    if (!c) comps.set(r, (c = { verts: new Set(), tris: [] }));
    for (let k = 0; k < 3; k++) c.verts.add(idx[t + k]);
    c.tris.push(idx[t], idx[t + 1], idx[t + 2]);
  }
  yield idx.length / 3 / BESPOKE_TRIS;
  const rest: number[] = [];
  for (const c of comps.values()) {
    if (c.verts.size <= 8) out.push({ pos: new Float32Array([...c.verts].flatMap((v) => [xyz[v * 3], xyz[v * 3 + 1], xyz[v * 3 + 2]])), index: null, seams: false, thin, friction });
    else rest.push(...c.tris);
  }
  if (rest.length) out.push({ pos: new Float32Array(xyz), index: new Uint32Array(rest), seams: false, thin, friction });
}
