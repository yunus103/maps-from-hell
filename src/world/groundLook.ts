import * as THREE from 'three';
import { MOBILE, QUALITY } from '../quality';
import type { MapData } from './mapData';
import { SHADE, paintedLight } from './paintKit';

// The painted ground: cobbles, brick pavement, stone slabs and kerb stones in the style bible's look. The tiles' ground
// meshes still carry atlas UVs (cells of the kit palette); cityMap.ts hands their triangles over at load, and they get
// world-true repeating UVs here. One texture array and one draw batch for all of it. Asphalt, paint, drains and manhole
// covers stay in the kit atlas.

// Layers of public/map/ground_layers.webp, top to bottom, and the metres one covers.
const LAYER = { cobble: 0, brick: 1, slab: 2, kerb: 3 };
const LAYERS = 4;
const COBBLE = 4; // the brick and the slab cover 2 m, like the atlas paver cell whose UVs they keep
// Kerb layer: 8 rows of 8 stones, each row unwrapped from the inner edge (v 0) over the worn edge to the gutter.
const KERB_GRID = 8;
const KERB_V = { inner: 0.05, edge: 0.54, foot: 0.96 }; // of a row
const KERB_STONE = 0.85; // m
const LAYER_CODE = 8; // vertex alpha = (layer + .5) / LAYER_CODE

// Sun and shade per layer (paintKit.ts has the walls').
const SUN = ['1.42, 1.12, .7', '1.14, 1.03, .88', '1.2, 1.07, .86', '1.24, 1.1, .86'];
const SHADES = ['1.3, 1.36, 1.72', SHADE, SHADE, SHADE];

export async function groundMaterial(base: string): Promise<THREE.MeshStandardMaterial> {
  const img = await new THREE.ImageLoader().loadAsync(`${base}map/ground_layers.webp`);
  const size = MOBILE ? img.naturalWidth / 2 : img.naturalWidth;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size * LAYERS;
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  const tex = new THREE.DataArrayTexture(new Uint8Array(ctx.getImageData(0, 0, canvas.width, canvas.height).data.buffer), size, size, LAYERS);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.magFilter = THREE.LinearFilter;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.generateMipmaps = true;
  tex.anisotropy = QUALITY.anisotropy;
  tex.needsUpdate = true;

  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.93 });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.ground = { value: tex };
    sh.vertexShader = sh.vertexShader
      .replace('#include <uv_pars_vertex>', '#include <uv_pars_vertex>\nvarying vec2 vGround;\nflat varying int vLayer;')
      .replace('#include <uv_vertex>', `#include <uv_vertex>
        vGround = uv;
        #ifdef USE_COLOR_ALPHA // an empty batch has no colours yet
        vLayer = int(color.a * ${LAYER_CODE.toFixed(1)});
        #else
        vLayer = 0;
        #endif`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <uv_pars_fragment>', `#include <uv_pars_fragment>
        uniform sampler2DArray ground;
        varying vec2 vGround;
        flat varying int vLayer;
        const vec3 GROUND_SUN[${LAYERS}] = vec3[${LAYERS}](${SUN.map((c) => `vec3(${c})`).join(', ')});
        const vec3 GROUND_SHADE[${LAYERS}] = vec3[${LAYERS}](${SHADES.map((c) => `vec3(${c})`).join(', ')});`)
      .replace('#include <map_fragment>', 'diffuseColor.rgb *= texture(ground, vec3(vGround, float(vLayer))).rgb;');
  };
  m.customProgramCacheKey = () => 'city-ground';
  paintedLight(m, 'GROUND_SUN[vLayer]', 'GROUND_SHADE[vLayer]');
  return m;
}

// The kit palette's ground cells (glTF UVs, v down).
const inPaver = (u: number, v: number) => u < 0.25 && v > 0.625 && v < 0.75;
const inCobble = (u: number, v: number) => (u > 0.5 && v > 0.75) || (u > 0.75 && v > 0.625 && v < 0.75);
const inYardFloor = (u: number, v: number) => (u < 0.0625 && v > 0.75 && v < 0.8125) || (u > 0.1875 && u < 0.3125 && v > 0.875 && v < 0.9375);
const PAVER_INSET = 1.5 / 256; // the atlas UVs stop this short of the cell's border
const cellShare = (at: number, from: number, size: number) => ((at - from) / size - PAVER_INSET) / (1 - 2 * PAVER_INSET);

// Smooth value noise, 0..1, one cell per unit.
function noise(x: number, y: number, seed: number) {
  const h = (i: number, j: number) => {
    const v = Math.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453;
    return v - Math.floor(v);
  };
  const i = Math.floor(x), j = Math.floor(y);
  const u = (x - i) ** 2 * (3 - 2 * (x - i)), v = (y - j) ** 2 * (3 - 2 * (y - j));
  return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v;
}

const linear = (hex: number) => new THREE.Color(hex).toArray();
const TINTS = {
  warm: linear(0xfff4e6), cool: linear(0xece9ec), gutter: linear(0xaa9fa4), brickA: linear(0xfff0e6), brickB: linear(0xf0dad6),
};

type Street = { x: number[]; z: number[]; s: number[]; length: number; half: number; ra: number; rb: number; a: number; b: number; box: [number, number, number, number] };
export type GroundSplit = (g: THREE.BufferGeometry, mesh: string) => Generator<number, { ground: THREE.BufferGeometry | null; rest: number[] | null }>;

const SLICE_TRIS = 500;
const SLICE_COST = 10; // inserts' worth of budget per slice

// Splits a world-space bespoke mesh into its painted ground and the rest (null: everything).
export function createGroundSplit(map: MapData): GroundSplit {
  const streets: Street[] = map.edges.map((e) => {
    const x = e.pts.map((p) => p[0]), z = e.pts.map((p) => p[2]);
    const s = [0];
    for (let i = 1; i < x.length; i++) s.push(s[i - 1] + Math.hypot(x[i] - x[i - 1], z[i] - z[i - 1]));
    const r = e.width / 2 + 1;
    return {
      x, z, s, length: s[s.length - 1], half: e.width / 2, ra: map.nodes[e.a].radius, rb: map.nodes[e.b].radius, a: e.a, b: e.b,
      box: [Math.min(...x) - r, Math.max(...x) + r, Math.min(...z) - r, Math.max(...z) + r],
    };
  });
  // The street whose rows of stones run on across a junction: the widest, then the one that goes on straightest.
  const through = map.nodes.map((_, n) => {
    const arms = streets.flatMap((e, id) => (e.a === n || e.b === n ? [{ id, half: e.half, d: exitDir(e, e.a === n) }] : []));
    let best = -1, top = -Infinity;
    for (const p of arms) {
      const straight = Math.max(0, ...arms.filter((q) => q !== p).map((q) => -(p.d[0] * q.d[0] + p.d[1] * q.d[1])));
      const score = p.half * 10 + straight;
      if (score > top) [top, best] = [score, p.id];
    }
    return best;
  });

  // Distance along and right of a street's centreline; its first and last segment run on. end: only that end's segment.
  const at = { s: 0, off: 0 };
  function locate(e: Street, x: number, z: number, end: 0 | 1 | 2) {
    const last = e.x.length - 2;
    let near = Infinity;
    for (let i = end === 2 ? last : 0; i <= (end === 1 ? 0 : last); i++) {
      const l = e.s[i + 1] - e.s[i] || 1e-6;
      const dx = (e.x[i + 1] - e.x[i]) / l, dz = (e.z[i + 1] - e.z[i]) / l;
      let t = (x - e.x[i]) * dx + (z - e.z[i]) * dz;
      if (!(i === 0 && end !== 2)) t = Math.max(t, end === 2 ? -Infinity : 0);
      if (!(i === last && end !== 1)) t = Math.min(t, end === 1 ? Infinity : l);
      const px = x - e.x[i] - dx * t, pz = z - e.z[i] - dz * t;
      const d = Math.hypot(px, pz);
      if (d >= near) continue;
      near = d;
      at.s = e.s[i] + t;
      at.off = px * dz - pz * dx > 0 ? d : -d;
    }
    return near;
  }

  // The street frame of the carriageway at a point: street * 3 + (0 = along it, 1 / 2 = its start / end segment run on
  // over the junction there), or -1 off the graph.
  function frameAt(near: number[], x: number, z: number) {
    let best = -1, bestD = Infinity, node = -1;
    for (const id of near) {
      const e = streets[id];
      if (x < e.box[0] || x > e.box[1] || z < e.box[2] || z > e.box[3]) continue;
      const d = locate(e, x, z, 0);
      if (d > e.half + 0.4 || d >= bestD) continue;
      bestD = d;
      best = id;
      node = at.s < e.ra ? e.a : at.s > e.length - e.rb ? e.b : -1;
    }
    if (best >= 0 && node < 0) return best * 3;
    if (node < 0) {
      let r = Infinity;
      map.nodes.forEach((n, i) => {
        const d = Math.hypot(n.x - x, n.z - z) - n.radius;
        if (d < 6 && d < r) [r, node] = [d, i];
      });
    }
    if (node < 0 || through[node] < 0) return -1;
    const e = through[node];
    return e * 3 + (streets[e].a === node ? 1 : 2);
  }

  return function* split(g, mesh) {
    const pos = g.attributes.position, nor = g.attributes.normal, uv = g.attributes.uv, col = g.attributes.color;
    const idx = g.index!.array;
    const walk = mesh.startsWith('city_sidewalk');
    const yard = mesh.startsWith('city_courtyards');
    const paver = walk || mesh.startsWith('lm_road_works') ? LAYER.brick : LAYER.slab;
    const rest: number[] = [];
    const src: number[] = [], out: number[] = [], uvs: number[] = [], layer: number[] = [], gutter: number[] = [];
    const known = new Map<number, number>();
    // A vertex of the result; the same source vertex in the same frame is shared.
    const put = (v: number, frame: number, l: number, make: () => [number, number, number]) => {
      const key = (frame + 2) * 2 ** 26 + v;
      let r = known.get(key);
      if (r === undefined) {
        known.set(key, (r = src.length));
        const [a, b, dirt] = make();
        src.push(v);
        uvs.push(a, b);
        layer.push(l);
        gutter.push(dirt);
      }
      out.push(r);
    };
    let near: number[] | null = null;
    const kerbs: number[] = [];
    for (let t = 0; t < idx.length; t += 3) {
      if (t && t % (SLICE_TRIS * 3) === 0) yield SLICE_COST;
      const tri = [idx[t], idx[t + 1], idx[t + 2]];
      const u = (uv.getX(tri[0]) + uv.getX(tri[1]) + uv.getX(tri[2])) / 3;
      const v = (uv.getY(tri[0]) + uv.getY(tri[1]) + uv.getY(tri[2])) / 3;
      if (inPaver(u, v)) {
        for (const i of tri) put(i, -1, paver, () => [cellShare(uv.getX(i), 0, 0.25), cellShare(uv.getY(i), 0.625, 0.125), 0]);
      } else if (yard && inYardFloor(u, v) && nor.getY(tri[0]) > 0.9) {
        // bare yard floors: the pavement runs on over them, up to the houses
        for (const i of tri) put(i, -1, LAYER.brick, () => [pos.getX(i) / 2, pos.getZ(i) / 2, 0]);
      } else if (inCobble(u, v) && nor.getY(tri[0]) > 0.5) {
        if (!near) {
          g.computeBoundingBox();
          const { min, max } = g.boundingBox!;
          near = streets.flatMap((e, i) => (e.box[0] < max.x && e.box[1] > min.x && e.box[2] < max.z && e.box[3] > min.z ? [i] : []));
        }
        const cx = (pos.getX(tri[0]) + pos.getX(tri[1]) + pos.getX(tri[2])) / 3;
        const cz = (pos.getZ(tri[0]) + pos.getZ(tri[1]) + pos.getZ(tri[2])) / 3;
        const f = frameAt(near, cx, cz);
        const e = f < 0 ? null : streets[Math.floor(f / 3)];
        for (const i of tri) put(i, f, LAYER.cobble, () => {
          const x = pos.getX(i), z = pos.getZ(i);
          if (!e) return [x / COBBLE, z / COBBLE, 0];
          locate(e, x, z, (f % 3) as 0 | 1 | 2);
          const edge = f % 3 ? 0 : Math.min(Math.max((Math.abs(at.off) - e.half + 1.1) / 1.1, 0), 1);
          return [at.off / COBBLE, -at.s / COBBLE, 0.4 * edge];
        });
      } else if (walk) kerbs.push(...tri);
      else rest.push(...tri);
    }
    if (!out.length && !kerbs.length) return { ground: null, rest: null };
    if (kerbs.length) {
      yield SLICE_COST;
      yield* layKerbs(pos, nor, kerbs, (v, a, b) => {
        out.push(src.length);
        src.push(v);
        uvs.push(a, b);
        layer.push(LAYER.kerb);
        gutter.push(0);
      });
    }

    const n = src.length;
    const P = new Float32Array(n * 3), N = new Float32Array(n * 3), C = new Uint16Array(n * 4);
    for (let k = 0; k < n; k++) {
      if (k && k % (SLICE_TRIS * 3) === 0) yield SLICE_COST;
      const v = src[k], x = pos.getX(v), z = pos.getZ(v), l = layer[k];
      P.set([x, pos.getY(v), z], k * 3);
      N.set([nor.getX(v), nor.getY(v), nor.getZ(v)], k * 3);
      const m = Math.min(Math.max(noise(x * 0.28, z * 0.28, 0) * 1.6 - 0.3, 0), 1);
      const light = l === LAYER.kerb ? 1 : 0.86 + 0.2 * noise(x * 0.8, z * 0.8, 3);
      const [a, b] = l === LAYER.brick ? [TINTS.brickA, TINTS.brickB] : [TINTS.warm, TINTS.cool];
      for (let q = 0; q < 3; q++) {
        let c = a[q] + (b[q] - a[q]) * m;
        c += (TINTS.gutter[q] - c) * gutter[k];
        C[k * 4 + q] = Math.min(c * light * col.getComponent(v, q), 1) * 65535;
      }
      C[k * 4 + 3] = ((l + 0.5) / LAYER_CODE) * 65535;
    }
    const ground = new THREE.BufferGeometry();
    ground.setAttribute('position', new THREE.BufferAttribute(P, 3));
    ground.setAttribute('normal', new THREE.BufferAttribute(N, 3));
    ground.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(uvs), 2));
    ground.setAttribute('color', new THREE.BufferAttribute(C, 4, true));
    ground.setIndex(out);
    return { ground, rest };
  };
}

function exitDir(e: Street, start: boolean): [number, number] {
  const i = start ? 0 : e.x.length - 1, j = start ? 1 : e.x.length - 2;
  const l = Math.hypot(e.x[j] - e.x[i], e.z[j] - e.z[i]) || 1;
  return [(e.x[j] - e.x[i]) / l, (e.z[j] - e.z[i]) / l];
}

// The kerb is a flat strip and an upright face per stretch of the pavement's outline. Every stretch gets a whole number
// of stones, so the joints of strip and face meet and neighbours need not know of each other.
type Attr = THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
function* layKerbs(pos: Attr, nor: Attr, tris: number[], put: (v: number, u: number, w: number) => void): Generator<number, void> {
  const key = (v: number) => Math.round(pos.getX(v) * 100) * 2 ** 22 + Math.round(pos.getZ(v) * 100); // centimetres
  const gap = (a: number, b: number) => Math.hypot(pos.getX(a) - pos.getX(b), pos.getZ(a) - pos.getZ(b));
  // The outline: the upright faces' stretches, by their ends.
  const line = new Map<number, number[]>();
  const tops = new Map<number, number>(); // the kerb's height over each point
  for (const v of tris) tops.set(key(v), Math.max(tops.get(key(v)) ?? -Infinity, pos.getY(v)));
  const upright = (t: number) => Math.abs(nor.getY(tris[t])) < 0.5;
  for (let t = 0; t < tris.length; t += 3) {
    if (t && t % (SLICE_TRIS * 3) === 0) yield SLICE_COST;
    if (!upright(t)) continue;
    for (let k = 0; k < 3; k++) {
      const a = tris[t + k], b = tris[t + ((k + 1) % 3)];
      if (gap(a, b) < 0.03) continue;
      for (const [p, q] of [[a, b], [b, a]]) {
        const list = line.get(key(p));
        if (!list) line.set(key(p), [q]);
        else if (!list.some((o) => key(o) === key(q))) list.push(q);
      }
    }
  }
  for (let t = 0; t < tris.length; t += 3) {
    if (t && t % (SLICE_TRIS * 3) === 0) yield SLICE_COST;
    const tri = [tris[t], tris[t + 1], tris[t + 2]];
    const face = upright(t);
    let a = tri[0], b = tri[1]; // the stretch
    if (face) {
      for (const [p, q] of [[1, 2], [2, 0]]) if (gap(tri[p], tri[q]) > gap(a, b)) [a, b] = [tri[p], tri[q]];
    } else {
      const outer = tri.filter((v) => line.has(key(v)));
      if (outer.length === 2) [a, b] = outer;
      else if (outer.length === 1) {
        const [c, d] = tri.filter((v) => v !== outer[0]);
        const [from, to] = gap(c, outer[0]) < gap(d, outer[0]) ? [c, d] : [d, c];
        const dx = pos.getX(to) - pos.getX(from), dz = pos.getZ(to) - pos.getZ(from);
        const along = (v: number) => ((pos.getX(v) - pos.getX(outer[0])) * dx + (pos.getZ(v) - pos.getZ(outer[0])) * dz) / gap(v, outer[0]);
        a = outer[0];
        b = line.get(key(a))!.reduce((p, q) => (along(q) > along(p) ? q : p));
      }
    }
    if (pos.getX(a) + pos.getZ(a) * 0.37 > pos.getX(b) + pos.getZ(b) * 0.37) [a, b] = [b, a];
    const ax = pos.getX(a), az = pos.getZ(a);
    const pick = Math.abs(Math.imul(Math.round(ax * 100), 73856093) ^ Math.imul(Math.round(az * 100), 19349663));
    const row = pick % KERB_GRID, from = (pick >> 4) % KERB_GRID;
    const stones = Math.max(1, Math.round(gap(a, b) / KERB_STONE));
    for (const v of tri) {
      const u = gap(v, a) < gap(v, b) ? 0 : 1;
      const w = !face ? (line.has(key(v)) ? KERB_V.edge : KERB_V.inner) : pos.getY(v) > tops.get(key(v))! - 0.05 ? KERB_V.edge : KERB_V.foot;
      put(v, (from + u * stones) / KERB_GRID, (row + w) / KERB_GRID);
    }
  }
}
