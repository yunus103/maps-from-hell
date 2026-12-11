import type { EdgeId, EdgeSample, NodeId, Place, RoadEdge, RoadGraph, RoadNode, RoadPos, Spawn, Turn } from '../game/types';
import type { MapData } from './mapData';
import { assembleGraph, loadTileSet } from './tiles/tileData';
import { hyp } from '../hyp';
import { MAP_DIR } from './mapSelect';

// The map the game loads: city.json is the Blender city (visuals in cityMap.ts). legacy.json is the old code-built
// district (tools/map/exportLegacy.ts); its visuals still come from block.ts and the other legacy builders.
export const MAP_FILE: string = `${MAP_DIR}city.json`;
export const LEGACY = MAP_FILE.endsWith('legacy.json');
// Layout seed of the FTUE: the map's `ftue` trap candidates, so the scripted lie at ftue.lieNode always works.
export const FTUE_SEED = 0;
const TANGENT_REACH = 5; // exitDir: chord from the node centre to this far past its junction disc
const RAMP_CLEAR = 16; // roadSpot: half the ramp (26 m, centred on its edge) + 3 m

// With a streamed tile set (public/map/tiles) the road graph is assembled from the tiles' portions; the rest of
// MapData still comes from city.json.
export async function loadMap(): Promise<MapData> {
  const [res, tiles] = await Promise.all([fetch(`${import.meta.env.BASE_URL}${MAP_FILE}`), LEGACY ? null : loadTileSet()]);
  if (!res.ok) throw new Error(`${MAP_FILE}: HTTP ${res.status}`);
  const map: MapData = await res.json();
  if (tiles) assembleGraph(map, tiles);
  return map;
}

export type WorldGraph = RoadGraph & { map: MapData; refresh(): void };

// Nearest point of edge e's polyline to (x, z) in the XZ plane: arc length from a and distance; written to `proj`.
const proj = { s: 0, d: 0 };
function project(e: RoadEdge, x: number, z: number) {
  proj.d = Infinity;
  for (let i = 1; i < e.pts.length; i++) {
    const p = e.pts[i - 1], q = e.pts[i];
    const dx = q[0] - p[0], dz = q[2] - p[2];
    const l2 = dx * dx + dz * dz;
    const u = l2 > 0 ? Math.min(Math.max(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0), 1) : 0;
    const d = hyp(p[0] + dx * u - x, p[2] + dz * u - z);
    if (d < proj.d) {
      proj.d = d;
      proj.s = e.cum[i - 1] + u * (e.cum[i] - e.cum[i - 1]);
    }
  }
}

// Every edge starts open; traps.reroll() sets the fakes and then calls refresh() to redo the true-route distances.
export function createRoadGraph(map: MapData): WorldGraph {
  const sidewalk = map.sidewalk;
  const nodes: RoadNode[] = map.nodes.map((n, id) => ({ id, x: n.x, y: n.y, z: n.z, radius: n.radius, edges: [] }));
  const edges: RoadEdge[] = map.edges.map((d, id) => {
    const cum = [0];
    for (let i = 1; i < d.pts.length; i++) {
      const p = d.pts[i - 1], q = d.pts[i];
      cum.push(cum[i - 1] + Math.hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2]));
    }
    nodes[d.a].edges.push(id);
    nodes[d.b].edges.push(id);
    return {
      id, a: d.a, b: d.b, pts: d.pts, cum, length: cum[cum.length - 1], width: d.width, lanes: d.lanes, oneWay: d.oneWay,
      speed: d.speed, district: d.district, ramp: d.ramp === true, fake: false, blocker: null, blockerT: 0.5, blockerX: 0, blockerZ: 0,
    };
  });
  // XZ bounds per edge, grown by the half width + sidewalk: locate() skips far edges cheaply.
  const bounds = edges.map((e) => {
    const r = e.width / 2 + sidewalk;
    const xs = e.pts.map((p) => p[0]);
    const zs = e.pts.map((p) => p[2]);
    return [Math.min(...xs) - r, Math.max(...xs) + r, Math.min(...zs) - r, Math.max(...zs) + r];
  });

  function sample(edge: EdgeId, t: number, lateral = 0, out?: EdgeSample): EdgeSample {
    const { pts, cum, length } = edges[edge];
    const s = Math.min(Math.max(t, 0), 1) * length;
    let i = 1;
    while (i < pts.length - 1 && cum[i] < s) i++;
    const p = pts[i - 1], q = pts[i];
    const seg = cum[i] - cum[i - 1];
    const k = seg > 0 ? (s - cum[i - 1]) / seg : 0;
    const l = hyp(q[0] - p[0], q[2] - p[2]) || 1;
    const dx = (q[0] - p[0]) / l, dz = (q[2] - p[2]) / l;
    // Left of travel is (dz, -dx): facing +Z that is +X.
    const r = out ?? { x: 0, y: 0, z: 0, dirX: 0, dirZ: 0 };
    r.x = p[0] + (q[0] - p[0]) * k + dz * lateral;
    r.y = p[1] + (q[1] - p[1]) * k;
    r.z = p[2] + (q[2] - p[2]) * k - dx * lateral;
    r.dirX = dx;
    r.dirZ = dz;
    return r;
  }
  for (const e of edges) {
    const m = sample(e.id, 0.5);
    e.blockerX = m.x;
    e.blockerZ = m.z;
  }

  const other = (edge: EdgeId, node: NodeId) => (edges[edge].a === node ? edges[edge].b : edges[edge].a);

  // All-pairs shortest paths over true (non-fake) edges; Floyd-Warshall per layout is fine up to ~200 nodes.
  const n = nodes.length;
  const D = new Float64Array(n * n);
  function refresh() {
    D.fill(Infinity);
    for (let i = 0; i < n; i++) D[i * n + i] = 0;
    for (const e of edges) if (!e.fake && e.length < D[e.a * n + e.b]) D[e.a * n + e.b] = D[e.b * n + e.a] = e.length;
    for (let k = 0; k < n; k++) {
      for (let i = 0; i < n; i++) {
        const ik = D[i * n + k];
        if (ik === Infinity) continue;
        for (let j = 0; j < n; j++) if (ik + D[k * n + j] < D[i * n + j]) D[i * n + j] = ik + D[k * n + j];
      }
    }
  }
  refresh();

  const places: Place[] = map.places.map((p, id) => {
    const e = edges[p.edge];
    const at = sample(p.edge, p.t, p.side * (e.width / 2 - 2));
    return { id, edge: p.edge, t: p.t, side: p.side, x: at.x, y: at.y, z: at.z, kind: p.kind, shop: p.shop, name: p.name, district: e.district };
  });

  const dist = (a: NodeId, b: NodeId) => D[a * n + b];
  function distToPlace(node: NodeId, place: Place) {
    const e = edges[place.edge];
    return Math.min(dist(node, e.a) + place.t * e.length, dist(node, e.b) + (1 - place.t) * e.length);
  }

  const graph: WorldGraph = {
    map,
    refresh,
    nodes,
    edges,
    places,
    spawn: map.spawn,
    ftue: { ...map.ftue },
    sample,

    locate(x, z): RoadPos {
      // The disc reaches over the sidewalk corners: a car hugging the curb straight through must not land on the
      // cross street (whose zone reaches out to the sidewalk too).
      let node = -1;
      let best = Infinity;
      for (const nd of nodes) {
        const d = hyp(x - nd.x, z - nd.z) - nd.radius;
        if (d <= sidewalk && d < best) [node, best] = [nd.id, d];
      }
      if (node >= 0) return { kind: 'node', node };
      let edge = -1;
      let t = 0;
      best = Infinity;
      for (const e of edges) {
        const b = bounds[e.id];
        if (x < b[0] || x > b[1] || z < b[2] || z > b[3]) continue;
        project(e, x, z);
        // Curb hopping still counts as being on the street.
        if (proj.d <= e.width / 2 + sidewalk && proj.d < best) [edge, t, best] = [e.id, proj.s / e.length, proj.d];
      }
      return edge >= 0 ? { kind: 'edge', edge, t } : { kind: 'off' };
    },

    nearestNode(x, z) {
      let best = 0;
      let bestD = Infinity;
      for (const nd of nodes) {
        const d = (nd.x - x) ** 2 + (nd.z - z) ** 2;
        if (d < bestD) [best, bestD] = [nd.id, d];
      }
      return best;
    },

    other,
    dist,
    distToPlace,

    placeDist(from, to) {
      const e = edges[from.edge];
      if (from.edge === to.edge) return Math.abs(from.t - to.t) * e.length;
      return Math.min(from.t * e.length + distToPlace(e.a, to), (1 - from.t) * e.length + distToPlace(e.b, to));
    },

    turn(from, via, to): Turn {
      const ein = nodes[via].edges.find((id) => other(id, via) === from);
      const eout = nodes[via].edges.find((id) => other(id, via) === to);
      if (ein === undefined || eout === undefined) return 'straight';
      const i = exitDir(graph, ein, via);
      const o = exitDir(graph, eout, via);
      // Arriving along ein is the reverse of leaving along it.
      const dot = -i.x * o.x - i.z * o.z;
      if (dot > 0.7) return 'straight';
      if (dot < -0.7) return 'uturn';
      // Left is +X when facing +Z.
      return -i.z * o.x + i.x * o.z > 0 ? 'left' : 'right';
    },
  };
  return graph;
}

// ---------- Helpers for agents and placement ----------

// Unit XZ direction of edge e leaving node n, measured just past the junction disc (so a curve's far end
// doesn't skew it).
export function exitDir(graph: RoadGraph, e: EdgeId, n: NodeId): { x: number; z: number } {
  const ed = graph.edges[e];
  const nd = graph.nodes[n];
  const s = Math.min(nd.radius + TANGENT_REACH, ed.length / 2) / ed.length;
  const p = graph.sample(e, ed.a === n ? s : 1 - s);
  const dx = p.x - nd.x, dz = p.z - nd.z;
  const l = hyp(dx, dz) || 1;
  return { x: dx / l, z: dz / l };
}

// Arc length from node n's centre along edge e to where the crossing streets' curb lines (pushed out by `pad`)
// cross it: where the edge's own curb starts. On a square grid this is the crossing street's half width + pad.
// A node with no crossing street (dead end, straight continuation) uses the edge's own half width.
export function setback(graph: RoadGraph, e: EdgeId, n: NodeId, pad = 0): number {
  const u = exitDir(graph, e, n);
  let best = 0;
  for (const id of graph.nodes[n].edges) {
    if (id === e) continue;
    const v = exitDir(graph, id, n);
    const cross = Math.abs(u.x * v.z - u.z * v.x);
    if (cross > 0.3) best = Math.max(best, (graph.edges[id].width / 2 + pad) / cross);
  }
  return Math.min(best || graph.edges[e].width / 2 + pad, graph.edges[e].length * 0.45);
}

// Streets agents may use in the current layout: no fake streets (they end in a blocker) and not the ramp.
export const agentEdges = (graph: RoadGraph): boolean[] => graph.edges.map((e) => !e.fake && !e.ramp);

// Nearest point on any paved street's centre line, facing along it, moved `blockerClear` from a fake street's
// blocker and off the ramp so the car isn't placed inside them.
export function roadSpot(graph: RoadGraph, x: number, z: number, blockerClear: number): Spawn {
  let best: Spawn = { x: 0, z: 0, heading: 0 };
  let bestD = Infinity;
  for (const e of graph.edges) {
    project(e, x, z);
    let s = proj.s;
    const avoid = (mid: number, clear: number) => {
      if (Math.abs(s - mid) < clear) s = mid + (s < mid ? -clear : clear);
    };
    if (e.fake) avoid(e.blockerT * e.length, blockerClear);
    if (e.ramp) avoid(e.length / 2, RAMP_CLEAR);
    const p = graph.sample(e.id, s / e.length);
    const d = (p.x - x) ** 2 + (p.z - z) ** 2;
    if (d < bestD) [best, bestD] = [{ x: p.x, z: p.z, heading: Math.atan2(p.dirX, p.dirZ) }, d];
  }
  return best;
}
