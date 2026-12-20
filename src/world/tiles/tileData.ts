import type { MapData } from '../mapData';
import { indexAnchors } from './anchors';
import { MAP_DIR } from '../mapSelect';
import { TILE_FORMAT_VERSION, type FarLayer, type Placement, type Tile, type TileKey, type TileManifest } from './tileTypes';

// The streamed city's small data (tileTypes.ts): manifest, far layer and every tile's JSON, read once at startup;
// the far layer's cells (farCells) for its streaming.
// Known limit: all tiles' JSON (placements, graph portion, anchors) is loaded up front; fine for a district, too
// much for the whole European side, where the graph and placements will need their own coarser index.
// ?tiles=off forces the old monolithic city even when the tiles exist (for side-by-side comparisons).

export type TileSet = { manifest: TileManifest; far: FarLayer; tiles: Map<TileKey, Tile> };

const dir = () => `${import.meta.env.BASE_URL}${MAP_DIR}tiles/`;
export const tileUrl = (key: TileKey, suffix: '.glb' | '_col.glb') => `${dir()}${key}${suffix}`;
export const tileFileUrl = (file: string) => `${dir()}${file}`; // manifest.base

// null when missing: Vite answers an unknown path with index.html, so the content type is checked too.
async function json<T>(url: string): Promise<T | null> {
  const r = await fetch(url);
  if (!r.ok || !(r.headers.get('content-type') ?? '').includes('json')) return null;
  return r.json() as Promise<T>;
}

let pending: Promise<TileSet | null> | undefined;
// Any failure (network, bad JSON) falls back to the monolithic city.
export function loadTileSet(): Promise<TileSet | null> {
  return (pending ??= (async () => {
    if (new URLSearchParams(location.search).get('tiles') === 'off') return null;
    const manifest = await json<TileManifest>(`${dir()}manifest.json`).catch(() => null);
    if (!manifest) return null;
    if (manifest.version !== TILE_FORMAT_VERSION) {
      console.warn(`tiles: manifest version ${manifest.version}, expected ${TILE_FORMAT_VERSION}; using the monolithic city`);
      return null;
    }
    // A build has them packed in one file (tools/map/pack-tiles.mjs); the dev server serves them one by one.
    const packed = await json<{ far: FarLayer; tiles: Tile[] }>(`${dir()}pack.json`).catch(() => null);
    // manifest.json and pack.json are fetched separately; right after a deploy one can be the old one. A pack that
    // doesn't hold exactly the manifest's tiles is ignored.
    const keys = new Set(packed?.tiles.map((t) => t.key));
    const pack = packed && keys.size === manifest.tiles.length && manifest.tiles.every((t) => keys.has(t.key)) ? packed : null;
    if (packed && !pack) console.warn('tiles: pack.json does not match manifest.json; loading tiles one by one');
    const [far, ...tiles] = pack
      ? [pack.far, ...pack.tiles]
      : await Promise.all([json<FarLayer>(`${dir()}far.json`), ...manifest.tiles.map((t) => json<Tile>(`${dir()}${t.key}.json`))]);
    if (!far || tiles.some((t) => !t)) {
      console.warn('tiles: incomplete tile set; using the monolithic city');
      return null;
    }
    const set: TileSet = { manifest, far, tiles: new Map(tiles.map((t) => [t!.key, t!])) };
    indexAnchors(manifest.size, set.tiles.values());
    return set;
  })().catch((err) => {
    console.warn('tiles: failed to load the tile set; using the monolithic city', err);
    return null;
  }));
}

// Replaces map.nodes / map.edges with the graph assembled from the tiles' portions (global ids). A missing id
// (gap, or fewer than city.json has), a duplicate or a count differing from city.json's means a broken export:
// city.json's own graph stays.
export function assembleGraph(map: MapData, set: TileSet) {
  const nodes: MapData['nodes'] = [];
  const edges: MapData['edges'] = [];
  let dupes = 0;
  for (const t of set.tiles.values()) {
    for (const n of t.graph.nodes) {
      if (nodes[n.id]) dupes++;
      nodes[n.id] = n.node;
    }
    for (const e of t.graph.edges) {
      if (edges[e.id]) dupes++;
      edges[e.id] = e.edge;
    }
  }
  let holes = 0;
  for (let i = 0; i < nodes.length; i++) if (!nodes[i]) holes++;
  for (let i = 0; i < edges.length; i++) if (!edges[i]) holes++;
  const expect = map.nodes?.length ? [map.nodes.length, map.edges.length] : null;
  const counts = expect && (expect[0] !== nodes.length || expect[1] !== edges.length);
  if (holes || dupes || counts || !nodes.length) {
    const why = `${holes} missing, ${dupes} duplicate ids, ${nodes.length}/${edges.length} vs city.json ${expect?.join('/') ?? '-'}`;
    console.warn(`tiles: graph portions don't add up (${why}); keeping city.json's graph`);
    return;
  }
  map.nodes = nodes;
  map.edges = edges;
}

// The far layer cut into cells of FAR_TILES x FAR_TILES tiles, streamed like tiles (cityMap.ts) so only the stand-ins
// around the focus sit in the batches. A building's stand-in goes to the cell of its tile (FarLayer.buildings[b].tile),
// a filler to the cell of its position. A cell's bounds hold its tiles' bounds, so with the same rings a cell is
// always wanted / kept when any of its tiles is: a loaded building never lacks its stand-in.
// Known limit: computed from the whole far.json read at startup. For a multi-city world the exporter should write
// these cells itself (one far_<key>.json each, listed in far.json) and FarCells.fetch load them on demand.
const FAR_TILES = 2;
const FAR_PAD = 24; // m past a stand-in's position its module can reach (widest K_lod x scale, + slack)
export type FarCell = { standIns: Placement[] /* b set */; fillers: Placement[] };
export function farCells(set: TileSet): { manifest: TileManifest; cells: Map<TileKey, FarCell> } {
  const tileSize = set.manifest.size;
  const size = tileSize * FAR_TILES;
  type Info = TileManifest['tiles'][number];
  const infos = new Map<TileKey, Info>();
  const cells = new Map<TileKey, FarCell>();
  const at = (ix: number, iz: number) => {
    const key = `${ix}_${iz}`;
    let info = infos.get(key);
    if (!info) {
      infos.set(key, (info = { key, ix, iz, bounds: [ix * size, 0, iz * size, (ix + 1) * size, 0, (iz + 1) * size], instances: 0, tris: 0, hasGlb: false, hasCol: false }));
      cells.set(key, { standIns: [], fillers: [] });
    }
    return info;
  };
  const grow = (info: Info, x0: number, z0: number, x1: number, z1: number) => {
    const b = info.bounds;
    b[0] = Math.min(b[0], x0);
    b[2] = Math.min(b[2], z0);
    b[3] = Math.max(b[3], x1);
    b[5] = Math.max(b[5], z1);
  };
  const add = (info: Info, p: Placement, list: 'standIns' | 'fillers') => {
    grow(info, p.p[0] - FAR_PAD, p.p[2] - FAR_PAD, p.p[0] + FAR_PAD, p.p[2] + FAR_PAD);
    info.instances++;
    cells.get(info.key)![list].push(p);
  };
  const cellOf = (v: number) => Math.floor(v / FAR_TILES);
  for (const t of set.manifest.tiles) {
    const b = t.bounds;
    grow(at(cellOf(t.ix), cellOf(t.iz)), b[0], b[2], b[3], b[5]);
  }
  set.far.buildings.forEach((B, i) => {
    if (!B.lod) return;
    const [ix, iz] = B.tile.split('_').map(Number);
    add(at(cellOf(ix), cellOf(iz)), { ...B.lod, b: i }, 'standIns');
  });
  for (const f of set.far.fillers) add(at(Math.floor(f.p[0] / size), Math.floor(f.p[2] / size)), f, 'fillers');
  return { manifest: { version: TILE_FORMAT_VERSION, size, base: null, modules: [], tiles: [...infos.values()] }, cells };
}

// Every kit placement of the city, stand-ins included (all tiles, or city_layout.json without tiles): the same
// shape the pedestrians' dressingFromLayout() reads.
export async function mapPlacements(): Promise<{ modules: string[]; instances: Placement[] }> {
  const set = await loadTileSet();
  if (!set) {
    const r = await fetch(`${import.meta.env.BASE_URL}${MAP_DIR}city_layout.json`);
    return r.json();
  }
  const instances: Placement[] = [];
  for (const t of set.tiles.values()) for (const p of t.placements) instances.push(p);
  for (const b of set.far.buildings) if (b.lod) instances.push(b.lod);
  for (const f of set.far.fillers) instances.push(f);
  return { modules: set.manifest.modules, instances };
}
