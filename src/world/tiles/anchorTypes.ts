import type { BlockerKind, L10n, ShopTag } from '../../game/types';

// Gameplay anchors: the map's content slots (missions, NPC crowds, cutscenes, regulars, fake streets). Written by
// tools/map/export_tiles.py into each tile's JSON (Tile.anchors), read by tiles/anchors.ts. Plain data, no three/DOM.
// Game coordinates: metres, Y up, heading in radians with 0 = +Z (same as city.json).
//
// Anchors never replace MapData.places / MapData.traps: places stay the routing link (edge, t, side) the order and
// navigation code use, traps stay the fake-street list S2's traps.ts reads. A pickup / door anchor adds the spatial
// detail of its place (door point, balcony, kapıcı, camera); a fakeStreet anchor mirrors one trap candidate.

export type Vec3 = [number, number, number];

export interface CameraMark {
  p: Vec3; // camera position
  look: Vec3; // point the camera looks at
  fov: number; // vertical, degrees
}

export interface CharacterMark {
  p: Vec3; // feet
  heading: number;
  role: string; // free label the cutscene template binds, e.g. 'customer', 'kapici', 'courier'
}

interface Base {
  id: string; // globally unique, stable across re-exports (from the Blender object name)
  p: Vec3; // the anchor's main point (see each type)
  heading: number; // facing of the main point
}

// Shop front where an order is picked up. p = kerb stop point (roadGraph places[place]), heading towards the shop.
export interface PickupAnchor extends Base {
  type: 'pickup';
  place: number; // index into MapData.places (kind 'shop')
  shop: ShopTag;
  door: Vec3; // shop door on the facade
  tucked: boolean; // off the main streets, found by knowing the district
  cam: CameraMark; // default shot for the shop-front template
}

// Drop-off door. p = kerb stop point, heading towards the building.
export interface DoorAnchor extends Base {
  type: 'door';
  place: number; // index into MapData.places (kind 'home')
  door: Vec3; // street door on the facade
  floors: number; // storeys of the building (for "3. kat" lines, balcony height)
  balcony?: { height: number; basket: Vec3 }; // a basket can be lowered to `basket` (on the sidewalk) from `height` m
  kapici?: { p: Vec3; heading: number }; // where the kapıcı stands when the customer is out
  cam: CameraMark; // default shot for the door template
}

// Hand-placed cutscene spot (camera + character marks). p = trigger centre.
export interface CutsceneAnchor extends Base {
  type: 'cutscene';
  radius: number; // trigger radius, m
  cam: CameraMark;
  marks: CharacterMark[];
  template?: string; // suggested template, e.g. 'door' | 'balcony' | 'shopfront' | 'quay' | 'square'
}

// Reserved slot for a recurring regular (S6 fills who lives there). p / heading copied from the target anchor.
export interface RegularAnchor extends Base {
  type: 'regular';
  slot: string; // 'regular_1', 'regular_2', ...
  role: 'home' | 'shop';
  target: string; // id of the DoorAnchor (home) or PickupAnchor (shop)
}

export type CrowdKind = 'carsi' | 'iskele' | 'durak' | 'meydan' | 'caybahcesi' | 'stadium' | 'park';

// Area where NPCs gather (§5.4). p = centre of poly.
export interface CrowdAnchor extends Base {
  type: 'crowd';
  kind: CrowdKind;
  poly: [number, number][]; // XZ outline, walkable (sidewalk / square / pier)
  density: number; // relative, 1 = normal busy street, 3 = çarşı at noon
  idle: Vec3[]; // standing spots (groups, phone calls)
  seats: { p: Vec3; heading: number }[]; // benches, çay tables
}

// One fake-street candidate (mirror of MapData.traps[trap]). p = blocker position on the street.
export interface FakeStreetAnchor extends Base {
  type: 'fakeStreet';
  trap: number; // index into MapData.traps
  edge: number;
  t: number;
  kinds: [BlockerKind, BlockerKind];
}

// Signature spot ("that's Beşiktaş"). p = centre.
export interface SignatureAnchor extends Base {
  type: 'signature';
  name: L10n;
  radius: number;
}

export type Anchor = PickupAnchor | DoorAnchor | CutsceneAnchor | RegularAnchor | CrowdAnchor | FakeStreetAnchor | SignatureAnchor;
export type AnchorType = Anchor['type'];
export type AnchorOf<T extends AnchorType> = Extract<Anchor, { type: T }>;

// Shape the first tile format wrote (places only: 'shop' / 'delivery'); tiles/anchors.ts upgrades it on load.
export interface LegacyAnchor {
  id: string;
  type: 'delivery' | 'shop' | 'cutscene' | 'signature';
  p: Vec3;
  heading?: number;
  radius?: number;
  place?: number;
  props?: Record<string, string | number | boolean>;
}
