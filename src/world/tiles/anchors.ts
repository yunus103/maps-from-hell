import type { Anchor, AnchorType, TileKey } from './tileTypes';

// Gameplay anchors of the streamed city, indexed once when the tile set loads (all tiles' JSON is read at startup).
// Nothing consumes them yet; empty without a tile set.

let size = 128;
const byType = new Map<AnchorType, Anchor[]>();
const byTile = new Map<TileKey, Anchor[]>();

export function indexAnchors(tileSize: number, tiles: Iterable<{ key: TileKey; anchors: Anchor[] }>) {
  size = tileSize;
  byType.clear();
  byTile.clear();
  for (const t of tiles) {
    byTile.set(t.key, t.anchors);
    for (const a of t.anchors) {
      let list = byType.get(a.type);
      if (!list) byType.set(a.type, (list = []));
      list.push(a);
    }
  }
}

export const anchorsByType = (type: AnchorType): readonly Anchor[] => byType.get(type) ?? [];
export const anchorsInTile = (key: TileKey): readonly Anchor[] => byTile.get(key) ?? [];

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
