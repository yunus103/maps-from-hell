import type { BlockerKind, DistrictId, L10n, ShopTag, SpeedClass, Spawn } from '../game/types';

// The map file the game loads (public/map/city.json). Written by tools/map/export_city.py from the Blender
// scene, or by tools/map/exportLegacy.ts from the old code-built district. Game coordinates: metres, Y up,
// heading 0 = +Z. Blender (Z up) → game: x = bx, y = bz, z = -by. The exporter converts; nothing else does.
//
// Blender scene conventions (assets/raw/map/city.blend):
//   collection GRAPH   – empties N_<id> (node; custom prop radius), curves E_<id> (edge centreline; custom props
//                        a, b, width, lanes, oneWay, speed, district, ramp), empties P_<id> (place; props edge,
//                        t, side, kind, shop, name_en, name_tr), empties T_<id> (trap candidate; props edge, kinds
//                        "wall,mural", ftue), empty SPAWN, empty FTUE_SPAWN (heading = local +Y direction)
//   collection REGIONS – flat meshes D_<districtId> (district outline), W_<n> (sea surface)
//   collection CITY    – everything rendered; exported to public/map/city.glb
//   collection COL     – collision-only meshes COL_<name> (road surface, sidewalks, building boxes, quay wall);
//                        exported to public/map/city_col.glb, never rendered
//   collection SKYLINE – far silhouette cards; exported to public/map/skyline.glb
export interface MapData {
  version: 1;
  sidewalk: number; // sidewalk width, m
  curbH: number;
  nodes: { x: number; y: number; z: number; radius: number }[];
  edges: {
    a: number;
    b: number;
    pts: [number, number, number][];
    width: number;
    lanes: 1 | 2;
    oneWay: boolean;
    speed: SpeedClass;
    district: DistrictId;
    ramp?: true;
  }[];
  places: {
    edge: number;
    t: number;
    side: 1 | -1;
    kind: 'shop' | 'home' | 'mechanic' | 'garage' | 'dealer';
    shop: ShopTag | null;
    name: L10n;
  }[];
  // Streets that may be fake (blocked mid-way at t). Same rules as before: no place, ramp or FTUE spawn street on
  // a candidate; `ftue` candidates form the fixed FTUE_SEED layout with kinds[0].
  traps: { edge: number; t: number; kinds: [BlockerKind, BlockerKind]; ftue?: true }[];
  trapCount: number;
  spawn: Spawn;
  ftue: { spawn: Spawn; pickup: number; dropoff: number; lieNode: number; lieExit: number }; // place / node / edge indices
  districts: { id: DistrictId; name: L10n; poly: [number, number][] }[]; // XZ outlines
  water: { y: number; poly: [number, number][] }[]; // sea surfaces: falling in counts as the quay trap
}
