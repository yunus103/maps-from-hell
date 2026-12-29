// The live map without a browser, for the checks in tools/map: every collider the game makes of its files (through the
// game's own code), and every triangle it draws close up.
import { existsSync, readFileSync } from 'node:fs';
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { partsOf, postKinds, posts } from '../../src/world/cityMap';
import { kitKind } from '../../src/world/kitNames';
import { read } from '../../src/world/tiles/tile.worker';
import { colMesh, colShapes, inside, punch, rawMesh, type RawMesh } from '../../src/world/tiles/tileGeometry';
import type { FarLayer, Placement, Tile, TileManifest } from '../../src/world/tiles/tileTypes';
import { THIN_GROUPS } from '../../src/block';
import type { MapData } from '../../src/world/mapData';

export type Solid = { name: string; collider: RAPIER.Collider; top: number };
export type MapWorld = {
  map: MapData;
  world: RAPIER.World;
  solids: Map<number, Solid>; // by collider handle
  addPosts(): Solid[]; // street clutter comes in last: a check wants the ground first
  drawn(each: (name: string, pos: ArrayLike<number>, index: ArrayLike<number>, at: THREE.Matrix4 | null) => void): void;
};

const json = <T>(file: string) => JSON.parse(readFileSync(file, 'utf8')) as T;

async function dracoDecoder() {
  // No process: it would take the way in for CommonJS.
  const factory = new Function('process', `${readFileSync('public/draco/draco_wasm_wrapper.js', 'utf8')}\nreturn DracoDecoderModule;`)();
  // Wrapped: the module has a then().
  const { m } = await new Promise<{ m: unknown }>((done) => factory({ wasmBinary: readFileSync('public/draco/draco_decoder.wasm'), onModuleLoaded: (m: unknown) => done({ m }) }));
  return m;
}

export async function loadMapWorld(dir = 'public/map/besiktas/'): Promise<MapWorld> {
  await RAPIER.init();
  const draco = await dracoDecoder();
  const glb = (file: string) => {
    const b = readFileSync(file);
    return [...read(draco, b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer)];
  };
  const map = json<MapData>(`${dir}city.json`);
  const manifest = json<TileManifest>(`${dir}tiles/manifest.json`);
  const far = json<FarLayer>(`${dir}tiles/far.json`);
  const names = manifest.modules;

  const kit = new Map<string, RawMesh[]>();
  for (const file of [`${dir}kit.glb`, 'public/map/kit3.glb']) {
    const own = new Map<string, RawMesh[]>();
    for (const { name, material, geo } of glb(file)) own.set(name, [...(own.get(name) ?? []), rawMesh(name, material, geo)]);
    for (const [name, meshes] of own) if (!kit.has(name)) kit.set(name, meshes);
  }

  const tiles = manifest.tiles.map((t) => json<Tile>(`${dir}tiles/${t.key}.json`));
  const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  world.timestep = 1 / 60;
  const solids = new Map<number, Solid>();
  const keep = (name: string, collider: RAPIER.Collider, top: number) => {
    const s = { name, collider, top };
    solids.set(collider.handle, s);
    return s;
  };

  for (const t of manifest.tiles) {
    if (!t.hasCol) continue;
    for (const { name, geo } of glb(`${dir}tiles/${t.key}_col.glb`)) {
      const shapes: Parameters<typeof colShapes>[1] = [];
      for (const _ of colShapes(colMesh(name, geo.attrs.position.array as Float32Array, geo.index), shapes));
      for (const { pos, index, seams, thin, friction } of shapes) {
        const desc = index ? RAPIER.ColliderDesc.trimesh(pos, index, seams ? RAPIER.TriMeshFlags.FIX_INTERNAL_EDGES : undefined) : RAPIER.ColliderDesc.convexHull(pos)!;
        if (friction !== undefined) desc.setFriction(friction);
        if (thin) desc.setCollisionGroups(THIN_GROUPS);
        let top = -Infinity;
        for (let i = 1; i < pos.length; i += 3) top = Math.max(top, pos[i]);
        keep(name, world.createCollider(desc), top);
      }
    }
  }
  world.step();

  // The hand-built street (pilotStreet.ts): what it hides of the city's, and its own.
  const pilotDir = 'public/map/pilot/';
  type Pilot = { hide: number[]; props: string[]; gap: [number, number][]; steps: [number, number][]; zone: [number, number][] };
  const pilot = dir.includes('besiktas') && existsSync(`${pilotDir}street.json`) ? json<Pilot>(`${pilotDir}street.json`) : null;
  const hidden = new Set(pilot?.hide);
  const hides = (name: string, inst: Placement) => {
    if (!pilot) return false;
    if (inst.b !== undefined) return hidden.has(inst.b);
    return inside(pilot.gap, inst.p[0], inst.p[2]) || (pilot.props.some((p) => kitKind(name).startsWith(p)) && inside(pilot.zone, inst.p[0], inst.p[2]));
  };
  const holes = pilot ? [{ of: /^city_stairs/, outline: pilot.steps }, { of: /^city_(road|sidewalk|courtyards)/, outline: pilot.zone }] : [];

  return {
    map, world, solids,
    addPosts() {
      const kinds = postKinds(names);
      const modules = new Map<string, ReturnType<typeof partsOf>>();
      const module = (name: string) => {
        let parts = modules.get(name);
        if (!parts) {
          const root = new THREE.Group();
          for (const { cls, geo } of kit.get(name) ?? []) {
            const g = new THREE.BufferGeometry();
            for (const [k, a] of Object.entries(geo.attrs)) g.setAttribute(k, new THREE.BufferAttribute(a.array, a.size, k === 'color'));
            g.setIndex(new THREE.BufferAttribute(geo.index, 1));
            const material = new THREE.MeshBasicMaterial({ name: cls === 'shadow' ? 'M_shadow' : cls === 'signs' ? 'M_signs' : '' });
            root.add(new THREE.Mesh(g, material));
          }
          modules.set(name, (parts = partsOf(root, () => false)));
        }
        return parts;
      };
      const out: Solid[] = [];
      for (const t of tiles) {
        for (const inst of t.placements) {
          if (!kinds[inst.m]) continue;
          const made: RAPIER.Collider[] = [];
          for (const _ of posts(world, { names, module } as unknown as Parameters<typeof posts>[1], kinds, [inst], made));
          for (const c of made) out.push(keep(names[inst.m], c, c.translation().y + c.halfExtents()!.y));
        }
      }
      world.step();
      return out;
    },
    drawn(each) {
      const bespoke = (file: string) => {
        for (const { name, material, geo } of glb(file)) {
          if (material === 'M_shadow') continue;
          const mesh = rawMesh(name, material, geo);
          punch(mesh, holes);
          each(name, mesh.geo.attrs.position.array, mesh.geo.index, null);
        }
      };
      if (manifest.base) bespoke(`${dir}tiles/${manifest.base}`);
      for (const t of manifest.tiles) if (t.hasGlb) bespoke(`${dir}tiles/${t.key}.glb`);
      if (pilot) for (const { name, geo } of glb(`${pilotDir}street.glb`)) if (!name.startsWith('far_')) each(name, geo.attrs.position.array, geo.index, null);
      const m = new THREE.Matrix4(), p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
      const place = (inst: Placement) => {
        const name = names[inst.m];
        if (name.startsWith('K_lod') || hides(name, inst)) return;
        m.compose(p.fromArray(inst.p), q.fromArray(inst.r), inst.s ? s.fromArray(inst.s) : s.set(1, 1, 1));
        for (const { cls, geo } of kit.get(name) ?? []) if (cls !== 'shadow') each(name, geo.attrs.position.array, geo.index, m);
      };
      for (const t of tiles) t.placements.forEach(place);
      far.fillers.forEach(place);
    },
  };
}
