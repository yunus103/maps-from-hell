import type { MapData } from '../mapData';

// Streamed city format: the shared contract between tools/map/export_city.py (writer) and the runtime streamer
// (reader). All coordinates are game coordinates (metres, Y up), same conversion as city.json.
//
// public/map/tiles/manifest.json            TileManifest (loaded once at startup)
// public/map/tiles/far.json                 FarLayer: building stand-ins of the whole city, always drawn
// public/map/tiles/base.glb                 always-loaded render geometry that is too big to tile (the 3 km ground
//                                           plane, far backdrop meshes): not cut, never unloaded
// public/map/tiles/<key>.json               Tile (placements, graph portion, anchors)
// public/map/tiles/<key>.glb                baked unique meshes + roads of the tile (CITY collection, cut per tile)
// public/map/tiles/<key>_col.glb            collision meshes of the tile (COL collection, cut per tile), no materials
// public/map/kit.glb                        shared kit modules, unchanged
//
// A tile covers x in [ix*size, (ix+1)*size), z in [iz*size, (iz+1)*size); key = `${ix}_${iz}`.
// Geometry is assigned to the tile containing its triangle centroid (meshes are cut on tile borders);
// an instance belongs to the tile containing its position p, except building parts (b set): they all go to the
// tile of their building's centre (FarLayer.buildings[b].tile), so a building loads and unloads as one unit.
// Objects listed in base.glb are excluded from tile cutting.

export const TILE_FORMAT_VERSION = 1;

export type TileKey = string; // `${ix}_${iz}`

export interface TileManifest {
  version: typeof TILE_FORMAT_VERSION;
  size: number; // tile edge length, m (128)
  base: string | null; // always-loaded glb (base.glb), null if none
  modules: string[]; // kit.glb module names; Placement.m indexes this list (global, shared by every tile)
  tiles: {
    key: TileKey;
    ix: number;
    iz: number;
    bounds: [number, number, number, number, number, number]; // minX, minY, minZ, maxX, maxY, maxZ of all content
    instances: number; // placement count, for load budgeting
    tris: number; // triangle count of <key>.glb
    hasGlb: boolean;
    hasCol: boolean;
  }[];
}

// One placed kit module. Same fields as the old city_layout.json instance, except b is a global building id.
export interface Placement {
  m: number;
  p: [number, number, number];
  r: [number, number, number, number];
  s?: [number, number, number];
  tint?: number;
  d?: string; // district
  b?: number; // global building id (index into FarLayer.buildings)
  k?: 1; // stays in the mid LOD tier
}

// Always-loaded far layer: one stand-in per building so the skyline of unloaded tiles never goes empty.
export interface FarLayer {
  version: typeof TILE_FORMAT_VERSION;
  buildings: {
    c: [number, number]; // centre x, z
    tile: TileKey; // tile of c; holds ALL of the building's full/mid placements
    lod: Placement | null; // its K_lod stand-in (null = none, e.g. sanayi sheds)
  }[];
  fillers: Placement[]; // stand-ins that belong to no building (map-edge filler): always drawn, never in a tile
}

// Typed anchor slots. Extensible: add a type to AnchorType, keep the rest of the shape.
export type AnchorType = 'delivery' | 'shop' | 'cutscene' | 'signature';

export interface Anchor {
  id: string; // globally unique, stable across re-exports (from the Blender object name)
  type: AnchorType;
  p: [number, number, number];
  heading?: number; // radians, 0 = +Z
  radius?: number; // area anchors (signature spot, cutscene trigger), m
  place?: number; // index into MapData.places when the anchor is a place's storefront / kerb point
  props?: Record<string, string | number | boolean>; // free per-type data
}

// A tile's portion of the road graph. Indices are GLOBAL (into the whole-city node/edge arrays), so routes and
// places keep referring to the same ids. An edge belongs to the tile containing the midpoint of its polyline;
// nodes belong to the tile containing them. The runtime assembles the global graph from all tiles' portions.
export interface TileGraph {
  nodes: { id: number; node: MapData['nodes'][number] }[];
  edges: { id: number; edge: MapData['edges'][number] }[];
}

export interface Tile {
  version: typeof TILE_FORMAT_VERSION;
  key: TileKey;
  placements: Placement[];
  graph: TileGraph;
  anchors: Anchor[];
}
