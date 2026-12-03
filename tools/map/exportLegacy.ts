// Converts the old code-built district (src/world/district.ts) into the map file format: public/map/legacy.json.
// node -e "import('vite').then(async({createServer})=>{const s=await createServer({server:{middlewareMode:true,hmr:false},appType:'custom',logLevel:'error'});await (await s.ssrLoadModule('/tools/map/exportLegacy.ts')).run();await s.close()})"
import { writeFileSync } from 'node:fs';
import type { MapData } from '../../src/world/mapData';
import {
  CURB_H, FTUE, PLACES, QUAY_X, RAMP_SEG, RING_DEPTH, ROAD_EDGE, SIDEWALK, SPAWN, TRAP_CANDIDATES, TRAP_COUNT, XS, ZS,
  isOpen, nodeId, streetWidth, type Seg,
} from '../../src/world/district';

const SEA_Y = -0.9; // waterfront.ts
const SEA_FAR = 700;

export function buildLegacyMap(): MapData {
  // Same node and edge order as the old roadGraph.ts, so node/edge ids (and saved FTUE state) stay the same.
  const nodes: MapData['nodes'] = [];
  for (const z of ZS) {
    for (const x of XS) {
      // The disc covers the old rectangular junction box (half street widths on each axis).
      const radius = Math.ceil(Math.hypot(streetWidth(x) / 2, streetWidth(z) / 2) * 100) / 100;
      nodes.push({ x, y: 0, z, radius });
    }
  }

  const edges: MapData['edges'] = [];
  const segEdge = new Map<string, number>();
  const key = (s: Seg) => `${s.dir}${s.i},${s.j}`;
  const addEdge = (seg: Seg) => {
    if (!isOpen(seg.dir, seg.i, seg.j)) return;
    const [ai, aj, bi, bj] = seg.dir === 'h' ? [seg.i, seg.j, seg.i + 1, seg.j] : [seg.i, seg.j, seg.i, seg.j + 1];
    const [a, b] = [nodeId(ai, aj), nodeId(bi, bj)];
    const width = streetWidth(seg.dir === 'h' ? ZS[seg.j] : XS[seg.i]);
    segEdge.set(key(seg), edges.length);
    edges.push({
      a,
      b,
      pts: [[nodes[a].x, 0, nodes[a].z], [nodes[b].x, 0, nodes[b].z]],
      width,
      lanes: 2,
      oneWay: false,
      speed: width >= 12 ? 'avenue' : 'street',
      district: 'meydan',
      ...(key(seg) === key(RAMP_SEG) ? { ramp: true as const } : {}),
    });
  };
  for (let j = 0; j < ZS.length; j++) for (let i = 0; i < XS.length - 1; i++) addEdge({ dir: 'h', i, j });
  for (let i = 0; i < XS.length; i++) for (let j = 0; j < ZS.length - 1; j++) addEdge({ dir: 'v', i, j });
  const edgeOf = (s: Seg) => segEdge.get(key(s))!;

  const x0 = ROAD_EDGE.x0 - SIDEWALK - RING_DEPTH;
  const z0 = ROAD_EDGE.z0 - SIDEWALK - RING_DEPTH;
  const z1 = ROAD_EDGE.z1 + SIDEWALK + RING_DEPTH;

  return {
    version: 1,
    sidewalk: SIDEWALK,
    curbH: CURB_H,
    nodes,
    edges,
    places: PLACES.map((p) => ({ edge: edgeOf(p.seg), t: p.t, side: p.side, kind: p.kind, shop: p.shop, name: p.name })),
    traps: TRAP_CANDIDATES.map((c) => ({ edge: edgeOf(c.seg), t: 0.5, kinds: c.kinds, ...(c.ftue ? { ftue: true as const } : {}) })),
    trapCount: TRAP_COUNT,
    spawn: SPAWN,
    ftue: { spawn: FTUE.spawn, pickup: FTUE.pickup, dropoff: FTUE.dropoff, lieNode: FTUE.lieNode, lieExit: edgeOf(FTUE.lieExit) },
    districts: [{ id: 'meydan', name: { en: 'Meydan', tr: 'Meydan' }, poly: [[x0, z0], [QUAY_X, z0], [QUAY_X, z1], [x0, z1]] }],
    water: [{ y: SEA_Y, poly: [[QUAY_X, z0 - SEA_FAR], [QUAY_X + SEA_FAR, z0 - SEA_FAR], [QUAY_X + SEA_FAR, z1 + SEA_FAR], [QUAY_X, z1 + SEA_FAR]] }],
  };
}

export async function run() {
  writeFileSync('public/map/legacy.json', JSON.stringify(buildLegacyMap()));
  console.log('wrote public/map/legacy.json');
}
