import type { BlockerKind, L10n, NodeId, RoadEdge, RoadGraph, ShopTag, Spawn } from '../game/types';

// Layout data of the playable district: a 5x5 street topology (x = 0 and z = 0 are the main avenues) with one
// street closed (merged block) and several fake streets that are paved but blocked half-way. The spacing is
// uneven on purpose (blocks of 48-92 m) so it stops reading as a grid; the sea is past the east street.
export const XS = [-150, -92, 0, 48, 130]; // N-S street centre lines
export const ZS = [-140, -78, 0, 56, 120]; // E-W street centre lines
export const streetWidth = (c: number) => (c === 0 ? 12 : 10);
export const SIDEWALK = 2.5;
export const CURB_H = 0.15;

// Outer road edges of the street network, the building ring around it and the sea wall past the east street.
export const ROAD_EDGE = {
  x0: XS[0] - streetWidth(XS[0]) / 2,
  x1: XS[XS.length - 1] + streetWidth(XS[XS.length - 1]) / 2,
  z0: ZS[0] - streetWidth(ZS[0]) / 2,
  z1: ZS[ZS.length - 1] + streetWidth(ZS[ZS.length - 1]) / 2,
};
export const RING_DEPTH = 14;
// Grid cell (between XS[ci]..XS[ci+1], ZS[cj]..ZS[cj+1]) that is half houses, half open square (world/square.ts).
export const SQUARE_CELL = { ci: 2, cj: 2 };
export const QUAY_X = ROAD_EDGE.x1 + 11; // sea wall: the promenade runs from the east street to here

export const nodeId = (i: number, j: number): NodeId => j * XS.length + i;

// v(i, j): N-S street x = XS[i] from ZS[j] to ZS[j + 1]. h(i, j): E-W street z = ZS[j] from XS[i] to XS[i + 1].
export type Seg = { dir: 'v' | 'h'; i: number; j: number };
const v = (i: number, j: number): Seg => ({ dir: 'v', i, j });
const h = (i: number, j: number): Seg => ({ dir: 'h', i, j });
const same = (a: Seg, b: Seg) => a.dir === b.dir && a.i === b.i && a.j === b.j;

// No street: the two neighbouring cells merge into one block.
export const CLOSED: Seg[] = [h(3, 1)];

// Streets that can be fake. Each shift's layout (world/traps.ts) makes up to TRAP_COUNT of them fake, never cutting
// a node off or leaving it a dead end. Every candidate has two prebuilt set pieces; `ftue` marks the fixed layout
// FTUE_SEED gives (with kinds[0]), which the scripted first delivery relies on. No place sits on a candidate,
// the ramp segment or the FTUE spawn street v(2, 0).
export const TRAP_CANDIDATES: { seg: Seg; kinds: [BlockerKind, BlockerKind]; ftue?: true }[] = [
  { seg: h(1, 2), kinds: ['wall', 'mural'], ftue: true }, // FTUE lie
  { seg: v(3, 1), kinds: ['stairs', 'teagarden'], ftue: true },
  { seg: h(0, 1), kinds: ['bollards', 'quay'], ftue: true },
  { seg: v(1, 3), kinds: ['wall', 'mosque'], ftue: true },
  { seg: h(3, 3), kinds: ['stairs', 'market'], ftue: true },
  { seg: h(3, 2), kinds: ['bollards', 'parking'], ftue: true },
  { seg: v(0, 2), kinds: ['wall', 'quay'], ftue: true },
  { seg: v(1, 0), kinds: ['stairs', 'pit'], ftue: true },
  { seg: v(3, 3), kinds: ['bollards', 'mural'], ftue: true },
  { seg: h(2, 2), kinds: ['market', 'teagarden'] },
  { seg: v(1, 1), kinds: ['pit', 'parking'] },
  { seg: h(1, 1), kinds: ['mosque', 'mural'] },
  { seg: v(2, 3), kinds: ['teagarden', 'quay'] },
  { seg: v(3, 0), kinds: ['parking', 'pit'] },
  { seg: h(0, 2), kinds: ['mural', 'market'] },
  { seg: h(2, 0), kinds: ['quay', 'mosque'] },
];
export const TRAP_COUNT = 9;

// Segment exists inside the grid and is paved (open or fake).
export function isOpen(dir: Seg['dir'], i: number, j: number): boolean {
  const [ni, nj] = dir === 'v' ? [XS.length, ZS.length - 1] : [XS.length - 1, ZS.length];
  if (i < 0 || j < 0 || i >= ni || j >= nj) return false;
  return !CLOSED.some((c) => same(c, { dir, i, j }));
}

export const isTrapSeg = (s: Seg) => TRAP_CANDIDATES.some((c) => same(c.seg, s));

// The tabletop ramp (block.ts) sits on this segment; places and ambient agents keep off it.
export const RAMP_SEG: Seg = v(3, 2);

export type PlaceDef = {
  seg: Seg;
  t: number; // 0 at the west/south end
  side: 1 | -1; // +1 = left when driving west→east / south→north
  kind: 'shop' | 'home' | 'mechanic';
  shop: ShopTag | null;
  name: L10n;
};

const shop = (seg: Seg, t: number, side: 1 | -1, tag: ShopTag, en: string, tr: string): PlaceDef => ({
  seg, t, side, kind: 'shop', shop: tag, name: { en, tr },
});
const home = (seg: Seg, t: number, side: 1 | -1, en: string, tr = en): PlaceDef => ({
  seg, t, side, kind: 'home', shop: null, name: { en, tr },
});
const mechanic = (seg: Seg, t: number, side: 1 | -1, en: string, tr: string): PlaceDef => ({
  seg, t, side, kind: 'mechanic', shop: null, name: { en, tr },
});

// Homes are buildings, never people: customers and passengers have their own names.
// Index = Place id (append only: the FTUE and saved progress rely on ids). Sides face a block (perimeter
// streets: the inner curb); 0 and 10 are in the right lane of the FTUE route. No place on a trap candidate, the
// ramp segment, >= 20 m from another place on the same edge side, and no t in 0.40..0.46 (its sign post would
// land on the mid-segment utility pole).
export const PLACES: PlaceDef[] = [
  shop(v(2, 1), 0.3, -1, 'kebab', 'Usta Kebap', 'Usta Kebap'),
  shop(h(2, 3), 0.5, 1, 'lahmacun', 'Lahmacun Palace', 'Lahmacun Sarayı'),
  shop(v(4, 1), 0.5, -1, 'bakery', 'Sweet Corner Bakery', 'Köşe Pastanesi'),
  shop(h(0, 3), 0.5, -1, 'grocer', 'Bakkal Remzi', 'Bakkal Remzi'),
  shop(v(0, 1), 0.5, 1, 'icecream', 'Maraş Ice Cream', 'Maraş Dondurma'),
  shop(h(1, 0), 0.5, -1, 'pharmacy', 'Night Pharmacy', 'Nöbetçi Eczane'),
  home(h(2, 3), 0.3, -1, 'Lale Apt.'),
  home(v(2, 1), 0.75, 1, 'Çınar Apt.'),
  home(v(4, 3), 0.5, -1, 'Student Flat', 'Öğrenci Evi'),
  home(h(0, 3), 0.3, 1, 'Clinic Apt.', 'Klinik Apt.'),
  home(v(1, 2), 0.5, 1, 'Hayriye Apt.'),
  home(h(2, 1), 0.75, -1, 'Plaza Residence', 'Plaza Rezidans'),
  home(v(2, 2), 0.75, -1, 'Kardeşler Apt.'),
  home(h(1, 4), 0.5, 1, "Muhtar's Office", 'Muhtarlık'),
  home(h(3, 4), 0.5, 1, 'Kediler Apt.'),
  home(v(0, 3), 0.5, 1, 'Hospital Housing', 'Hastane Lojmanı'),
  // Phase 2: one more shop of every new kind, plus a second grocer and bakery, spread over the four quadrants.
  shop(h(1, 3), 0.5, -1, 'florist', 'Nergis Florist', 'Çiçekçi Nergis'),
  shop(h(2, 1), 0.5, 1, 'electronics', 'Ferhat Electronics', 'Elektronik Ferhat'),
  shop(v(4, 2), 0.5, -1, 'petshop', 'Pati Pet Shop', 'Pati Petshop'),
  shop(v(1, 2), 0.3, -1, 'stationery', 'Pencil Stationery', 'Kalem Kırtasiye'),
  shop(h(2, 4), 0.5, 1, 'grocer', 'Greengrocer Hasan', 'Manav Hasan'),
  shop(h(0, 0), 0.5, -1, 'bakery', 'Golden Simit Bakery', 'Altın Simit Fırını'),
  // Sanayi repair stops on opposite corners of the map (south-east and north-west).
  mechanic(v(4, 0), 0.5, -1, "Cemal's Garage", 'Oto Tamir Cemal'),
  mechanic(h(0, 4), 0.5, 1, 'Master Rıza Repairs', 'Sanayi Usta Rıza'),
  home(v(0, 0), 0.5, 1, 'Paşa Apt.'),
  home(h(1, 3), 0.25, 1, 'Loft Residence', 'Loft Rezidans'),
  home(h(3, 0), 0.5, -1, 'Huzur Apt.'),
  home(v(2, 2), 0.6, 1, 'Moon Residence', 'Ay Rezidans'),
  home(h(1, 3), 0.7, 1, 'Sessiz Apt.'),
  home(h(2, 1), 0.25, -1, 'Wedding Hall', 'Düğün Salonu'),
];

// Right lane of the x = 0 avenue, heading north, past the FTUE junction so a shift never opens on its lie.
export const SPAWN: Spawn = { x: XS[2] - 3, z: ZS[2] + 15, heading: 0 };

export const FTUE = {
  spawn: { x: XS[2] - 3, z: ZS[0] + 15, heading: 0 } as Spawn,
  pickup: 0,
  dropoff: 10,
  lieNode: nodeId(2, 2),
  lieExit: h(1, 2), // west from the centre: the wall
};

// ---------- Helpers for the legacy visual builders (block.ts, dressing.ts) ----------
// They only hold for the graph built from public/map/legacy.json: straight, axis-aligned edges on XS × ZS.

export function findEdge(graph: RoadGraph, seg: Seg): RoadEdge {
  const [ax, az] = [XS[seg.i], ZS[seg.j]];
  const [bx, bz] = seg.dir === 'h' ? [XS[seg.i + 1], az] : [ax, ZS[seg.j + 1]];
  return graph.edges.find((e) => {
    const [a, b] = [graph.nodes[e.a], graph.nodes[e.b]];
    return a.x === ax && a.z === az && b.x === bx && b.z === bz;
  })!;
}

export const isHorizontal = (graph: RoadGraph, e: RoadEdge) => graph.nodes[e.a].z === graph.nodes[e.b].z;

// Half size of node `n`'s junction box along the edge's axis (half width of the crossing street).
export function nodeHalfAlong(graph: RoadGraph, e: RoadEdge, n: NodeId): number {
  const nd = graph.nodes[n];
  return streetWidth(isHorizontal(graph, e) ? nd.x : nd.z) / 2;
}

export const trapEdgeIds = (graph: RoadGraph) => new Set(TRAP_CANDIDATES.map((c) => findEdge(graph, c.seg).id));
