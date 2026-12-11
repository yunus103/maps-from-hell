import type { Anchor, AnchorOf, AnchorType, CameraMark, LegacyAnchor, Vec3 } from './anchorTypes';
import type { TileKey } from './tileTypes';

// Gameplay anchors of the streamed city (contract: anchorTypes.ts), indexed once when the tile set loads (all
// tiles' JSON is read at startup). Empty without a tile set. Plain data: no three / DOM.

let size = 128;
const byType = new Map<AnchorType, Anchor[]>();
const byTile = new Map<TileKey, Anchor[]>();
const byId = new Map<string, Anchor>();

const LEGACY_TYPES = new Set(['delivery', 'shop']);
const isLegacy = (a: Anchor | LegacyAnchor): a is LegacyAnchor => LEGACY_TYPES.has(a.type) || (a.type === 'cutscene' && !('cam' in a));

// Shot from across the street: 7 m back from the kerb point against its heading, 2.2 m up, looking at the facade.
function defaultCam(p: Vec3, heading: number): CameraMark {
  const hx = Math.sin(heading), hz = Math.cos(heading);
  return { p: [p[0] - hx * 7, p[1] + 2.2, p[2] - hz * 7], look: [p[0] + hx * 4, p[1] + 1.6, p[2] + hz * 4], fov: 50 };
}

// First-format anchors (one per place) become pickup / door anchors with estimated door points; others are dropped.
function upgrade(a: LegacyAnchor): Anchor | null {
  const heading = a.heading ?? 0;
  const door: Vec3 = [a.p[0] + Math.sin(heading) * 4, a.p[1], a.p[2] + Math.cos(heading) * 4];
  if (a.place === undefined) return null;
  if (a.type === 'shop' && typeof a.props?.shop === 'string') {
    return { id: a.id, type: 'pickup', p: a.p, heading, place: a.place, shop: a.props.shop as AnchorOf<'pickup'>['shop'], door, tucked: false, cam: defaultCam(a.p, heading) };
  }
  if (a.type === 'delivery' && a.props?.kind === 'home') {
    return { id: a.id, type: 'door', p: a.p, heading, place: a.place, door, floors: 3, cam: defaultCam(a.p, heading) };
  }
  return null;
}

export function indexAnchors(tileSize: number, tiles: Iterable<{ key: TileKey; anchors: (Anchor | LegacyAnchor)[] }>) {
  size = tileSize;
  byType.clear();
  byTile.clear();
  byId.clear();
  for (const t of tiles) {
    const list: Anchor[] = [];
    for (const raw of t.anchors) {
      const a = isLegacy(raw) ? upgrade(raw) : raw;
      if (!a) continue;
      list.push(a);
      byId.set(a.id, a);
      let typed = byType.get(a.type);
      if (!typed) byType.set(a.type, (typed = []));
      typed.push(a);
    }
    byTile.set(t.key, list);
  }
}

export const anchorsByType = <T extends AnchorType>(type: T): readonly AnchorOf<T>[] => (byType.get(type) ?? []) as AnchorOf<T>[];
export const anchorsInTile = (key: TileKey): readonly Anchor[] => byTile.get(key) ?? [];
export const anchorById = (id: string): Anchor | undefined => byId.get(id);
// The pickup / door anchor of a MapData place, if the map has one.
export const anchorOfPlace = (place: number): AnchorOf<'pickup'> | AnchorOf<'door'> | undefined =>
  [...anchorsByType('pickup'), ...anchorsByType('door')].find((a) => a.place === place);

// Anchors within `radius` of (x, z) in the XZ plane, nearest first.
export function anchorsNear(x: number, z: number, radius: number, type?: AnchorType): Anchor[] {
  const out: { a: Anchor; d: number }[] = [];
  const [x0, x1, z0, z1] = [x - radius, x + radius, z - radius, z + radius].map((v) => Math.floor(v / size));
  for (let ix = x0; ix <= x1; ix++) {
    for (let iz = z0; iz <= z1; iz++) {
      for (const a of byTile.get(`${ix}_${iz}`) ?? []) {
        if (type && a.type !== type) continue;
        const d = Math.hypot(a.p[0] - x, a.p[2] - z);
        if (d <= radius) out.push({ a, d });
      }
    }
  }
  return out.sort((p, q) => p.d - q.d).map((o) => o.a);
}
