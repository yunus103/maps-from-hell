import type { RoadGraph } from '../game/types';
import type { MapData } from './mapData';
import { agentEdges, exitDir, setback } from './roadGraph';
import type { PedDressing } from './pedCast';
import { hyp } from '../hyp';

// Where pedestrians may walk and how they get somewhere. Sidewalks are lines `off` m from the curb on both sides
// of every walkable street; corners C(edge, end, side) sit where two walking lines meet. Links: along a sidewalk,
// round a block corner, and across a street at its painted zebras (only asphalt streets have them: elsewhere there
// is no way across, and a block may be an island). Also a coarse grid of open ground (street corridors, water, the
// meydan) for line-of-sight tests: anything else in the city is built up and hides what is behind it.

const VERTEX_BLEND = 3; // m
export const WALK_OFF = 1.45; // default walking line, m from the curb
export const BAND = [0.85, 2.15] as const; // free walking band (poles and lamps stand nearer the curb, facades beyond)
const CROSS_COST = 8; // m-equivalent of waiting at a curb
const AVENUE_COST = 12;
const GRID = 2; // m
// Zebras as the map export paints them (assets/raw/map/city/bespoke.py road_tile + markings): asphalt streets only
// (sanayi, and avenues outside the çarşı), at both mouths, stripes from 1.2 to 4.4 m past the junction disc, and
// only where the street has room for lane paint (6.5 m clear of each disc, 6 m between).
const ZEBRA_MID = 2.8; // m past the junction disc: the stripes' centre
const ZEBRA_MIN_RUN = 6.5 * 2 + 6;
const ROAD_TOL = 0.1; // m into a carriageway a walking line or corner path may graze (the kerb itself)
const OFF = -9; // roadDepth off the street network

export type Side = 1 | -1;
export type Leg =
  | { kind: 'side'; edge: number; side: Side; s0: number; s1: number } // along a sidewalk
  | { kind: 'line'; pts: [number, number][]; edge: number; side: Side; s: number } // round a corner, ends on (edge, side, s)
  | { kind: 'cross'; edge: number; s: number; from: Side }; // across `edge` on its zebra at s, from side `from`
export type Spot = { edge: number; side: Side; s: number };

type Corner = { edge: number; end: 0 | 1; side: Side; node: number; s: number; links: { to: number; cost: number; cross: boolean }[] };

export interface PedNav {
  ok: boolean[]; // walkable edges (no fakes, no ramp)
  okIds: number[];
  corners: Corner[];
  /** Arc length range of a walking line on edge e (between its corners). */
  sRange(e: number): [number, number];
  /** World point on edge e at arc length s, `lat` m left of a→b (written to `pt`, also returned). */
  at(e: number, s: number, lat: number): typeof pt;
  /** Lateral (m left of a→b) of a sidewalk point `off` m from the curb on `side`. */
  lat(e: number, side: Side, off: number): number;
  project(e: number, x: number, z: number): { s: number; lat: number };
  route(from: Spot, to: Spot): Leg[] | null;
  /** Painted zebra centres (arc length) at the a and b mouths of edge e, or null: no crossing there. */
  zebra(e: number): readonly [number, number] | null;
  /** Connected sidewalk network (an island when no zebra leads off it) that a walking side belongs to; −1: none
   *  (not walkable, or no sidewalk: the line runs through another street's carriageway). */
  island(e: number, side: Side): number;
  /** The walking sides on island i. */
  islandSides(i: number): readonly { edge: number; side: Side }[];
  /** How far (x, z) lies inside a carriageway or junction box (m, > 0 = on drivable road). */
  roadDepth(x: number, z: number): number;
  open(x: number, z: number): boolean;
  lineOfSight(ax: number, az: number, bx: number, bz: number): boolean;
  refresh(): void; // the layout (fake streets) changed
  /** Where a map point sits on the sidewalks: walkable edge, side, arc length, m from the curb (null: not on one). */
  sidewalkOf(x: number, z: number): (Spot & { off: number }) | null;
  /** Sidewalk obstacles (map dressing) on one walking side, sorted by s. */
  obstacles(e: number, side: Side): readonly Obstacle[];
  /** How far from the curb one may walk here: the facade line minus a shoulder (or the free band's edge). */
  wallOff(e: number, side: Side, s: number): number;
  setDressing(d: PedDressing): void;
}
export type Obstacle = { s: number; off: number; r: number };
const FACADE_BIN = 2; // m
const SHOULDER = 0.35;

const pt = { x: 0, y: 0, z: 0, dirX: 0, dirZ: 1 };

export function inPoly(x: number, z: number, poly: readonly (readonly [number, number])[]) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i];
    const [xj, zj] = poly[j];
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) inside = !inside;
  }
  return inside;
}

export function createPedNav(graph: RoadGraph & { map: MapData }): PedNav {
  const steps = pedNavSteps(graph);
  for (;;) {
    const { done, value } = steps.next();
    if (done) return value;
  }
}

// As createPedNav, in steps of a few milliseconds.
export function* pedNavSteps(graph: RoadGraph & { map: MapData }): Generator<void, PedNav> {
  const { nodes, edges } = graph;
  const sidewalk = graph.map.sidewalk;
  let ok: boolean[] = [];
  let okIds: number[] = [];
  let corners: Corner[] = [];
  let cornerIdx = new Map<string, number>();
  let ranges: [number, number][] = [];
  let zebras: ([number, number] | null)[] = [];
  let islandOf: Int32Array = new Int32Array(0); // per corner
  const sideBad = new Uint8Array(edges.length * 2); // per sideKey: the walking line runs through another street's carriageway
  let islands: { edge: number; side: Side }[][] = [];
  const cornerCache = new Map<string, [number, number][]>();
  // The streets stay, a layout only closes some: what is worked out about their shape is kept from layout to layout.
  const trimmed = new Map<number, [number, number]>(); // ranges and sideBad of an edge that was open once
  const barred = new Map<string, boolean>(); // no way round between two corners that doesn't cut across a carriageway
  const key = (e: number, end: number, side: number) => `${e}:${end}:${side}`;
  const sideKey = (e: number, side: Side) => e * 2 + (side > 0 ? 1 : 0);

  // graph.sample offsets along each segment's own normal, so on the outside of a polyline kink the sidewalk line
  // jumped (5 m out, a 16° kink: 0.7 m in one step). Blend the normals over VERTEX_BLEND either side of a vertex.
  function at(e: number, s: number, lat: number) {
    const ed = edges[e];
    const q = graph.sample(e, s / ed.length, lat, pt); // q is pt
    const { pts, cum } = ed;
    if (lat === 0 || pts.length < 3) return pt;
    const sc = Math.min(Math.max(s, 0), ed.length);
    let i = 1;
    while (i < pts.length - 1 && cum[i] < sc) i++;
    // the neighbouring segment's direction (ox, oz) and blend weight w
    let ox = 0, oz = 0, w = 0;
    const toEnd = cum[i] - sc;
    const fromStart = sc - cum[i - 1];
    // A vertex's blend window never reaches past half of either neighbouring segment: on a bend drawn in short
    // segments (2.4 m) the end window of one segment ran into the start window of the next, and the walking line
    // jumped up to 2.5 m at the vertex.
    const seg = cum[i] - cum[i - 1];
    const wEnd = i < pts.length - 1 ? Math.min(VERTEX_BLEND, seg / 2, (cum[i + 1] - cum[i]) / 2) : 0;
    const wStart = i > 1 ? Math.min(VERTEX_BLEND, seg / 2, (cum[i - 1] - cum[i - 2]) / 2) : 0;
    if (toEnd < wEnd) {
      ox = pts[i + 1][0] - pts[i][0];
      oz = pts[i + 1][2] - pts[i][2];
      w = 0.5 * (1 - toEnd / wEnd);
    } else if (fromStart < wStart) {
      ox = pts[i - 1][0] - pts[i - 2][0];
      oz = pts[i - 1][2] - pts[i - 2][2];
      w = 0.5 * (1 - fromStart / wStart);
    } else return pt;
    const l = hyp(ox, oz) || 1;
    let nx = q.dirZ * (1 - w) + (oz / l) * w, nz = -q.dirX * (1 - w) - (ox / l) * w;
    const nl = hyp(nx, nz) || 1;
    nx = nx / nl, nz = nz / nl;
    const cx = q.x - q.dirZ * lat, cz = q.z + q.dirX * lat;
    pt.x = cx + nx * lat;
    pt.z = cz + nz * lat;
    return pt;
  }
  const lat = (e: number, side: Side, off: number) => side * (edges[e].width / 2 + off);

  // Reused result: read it before the next project call.
  const projOut = { s: 0, lat: 0 };
  function project(e: number, x: number, z: number): Readonly<typeof projOut> {
    const ed = edges[e];
    let best = Infinity;
    let bs = 0;
    let bl = 0;
    for (let i = 1; i < ed.pts.length; i++) {
      const p = ed.pts[i - 1], q = ed.pts[i];
      const dx = q[0] - p[0], dz = q[2] - p[2];
      const l2 = dx * dx + dz * dz || 1;
      const u = Math.min(Math.max(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0), 1);
      const cx = p[0] + dx * u, cz = p[2] + dz * u;
      const d = hyp(x - cx, z - cz);
      if (d < best) {
        best = d;
        bs = ed.cum[i - 1] + u * (ed.cum[i] - ed.cum[i - 1]);
        const l = Math.sqrt(l2);
        bl = ((x - cx) * dz - (z - cz) * dx) / l; // left of a→b is (dz, -dx)
      }
    }
    projOut.s = bs;
    projOut.lat = bl;
    return projOut;
  }

  function* build(): Generator<void> {
    cornerCache.clear();
    ok = agentEdges(graph);
    okIds = edges.filter((e) => ok[e.id]).map((e) => e.id);
    corners = [];
    cornerIdx = new Map();
    ranges = edges.map((e) => [setback(graph, e.id, e.a, WALK_OFF), e.length - setback(graph, e.id, e.b, WALK_OFF)]);
    // Where streets meet at a sharp angle a walking line runs on into the neighbour's carriageway: end it short.
    const inRoad = (id: number, s: number) => {
      for (const side of [1, -1] as const) {
        for (const off of [0.5, WALK_OFF, BAND[1]]) {
          const q = at(id, s, lat(id, side, off));
          if (roadDepth(q.x, q.z) > ROAD_TOL) return true;
        }
      }
      return false;
    };
    for (const id of okIds) {
      const r = ranges[id];
      const known = trimmed.get(id);
      if (known) {
        [r[0], r[1]] = known;
        continue;
      }
      yield;
      while (r[1] - r[0] > 4 && inRoad(id, r[0])) r[0] += 0.5;
      while (r[1] - r[0] > 4 && inRoad(id, r[1])) r[1] -= 0.5;
      // streets drawn overlapping mid-block: that side is no sidewalk at all
      for (const side of [1, -1] as const) {
        for (let s = r[0]; s <= r[1] && !sideBad[sideKey(id, side)]; s += 2) {
          const q = at(id, s, lat(id, side, WALK_OFF));
          if (roadDepth(q.x, q.z) > ROAD_TOL) sideBad[sideKey(id, side)] = 1;
        }
      }
      trimmed.set(id, [r[0], r[1]]);
    }
    const bad = (c: number) => sideBad[sideKey(corners[c].edge, corners[c].side)] === 1;
    zebras = edges.map((e) => {
      const ra = nodes[e.a].radius, rb = nodes[e.b].radius;
      const asphalt = e.district !== 'carsi' && (e.district === 'sanayi' || e.speed === 'avenue');
      return asphalt && e.length - ra - rb >= ZEBRA_MIN_RUN ? [ra + ZEBRA_MID, e.length - rb - ZEBRA_MID] : null;
    });
    const zebraOn = (id: number, end: 0 | 1) => {
      const z = zebras[id];
      return !!z && z[end] > ranges[id][0] + 0.5 && z[end] < ranges[id][1] - 0.5;
    };
    for (const id of okIds) {
      for (const end of [0, 1] as const) {
        for (const side of [1, -1] as const) {
          cornerIdx.set(key(id, end, side), corners.length);
          corners.push({ edge: id, end, side, node: end ? edges[id].b : edges[id].a, s: ranges[id][end], links: [] });
        }
      }
    }
    const link = (a: number, b: number, cost: number, cross = false) => {
      if (bad(a) || bad(b)) return;
      corners[a].links.push({ to: b, cost, cross });
      corners[b].links.push({ to: a, cost, cross });
    };
    for (const id of okIds) {
      const e = edges[id];
      const len = Math.max(0.1, ranges[id][1] - ranges[id][0]);
      for (const side of [1, -1] as const) link(cornerIdx.get(key(id, 0, side))!, cornerIdx.get(key(id, 1, side))!, len);
      // Across the street on the zebras at both mouths (there and back along the sidewalk from the corner).
      const z = zebras[id];
      if (!z) continue;
      for (const end of [0, 1] as const) {
        if (!zebraOn(id, end)) continue;
        const c = e.width + CROSS_COST + (e.speed === 'avenue' ? AVENUE_COST : 0) + 2 * Math.abs(z[end] - ranges[id][end]);
        link(cornerIdx.get(key(id, end, 1))!, cornerIdx.get(key(id, end, -1))!, c, true);
      }
    }
    // Round the block corners: from each corner, the angularly next street on that side of the node, if walkable
    // (past a trap street's or the ramp's mouth would be across a road with no zebra).
    for (const n of nodes) {
      yield;
      const here = n.edges.filter((id) => ok[id]);
      for (const id of here) {
        const e = edges[id];
        const end = e.a === n.id ? 0 : 1;
        const u = exitDir(graph, id, n.id);
        for (const side of [1, -1] as const) {
          // Side +1 is left of a→b; leaving the node along u, the walking line is on the left of u when
          // (end 0, side +1) or (end 1, side −1).
          const leftOfU = (end === 0) === (side === 1);
          let best = -1;
          let bestA = Infinity;
          for (const id2 of n.edges) {
            if (id2 === id) continue;
            const v = exitDir(graph, id2, n.id);
            // Angle from u to v, turning towards the walking line's side.
            let a = Math.atan2(u.x * v.z - u.z * v.x, u.x * v.x + u.z * v.z); // + = v is clockwise of u seen from above? sign only
            a = leftOfU ? -a : a;
            if (a <= 0) a += Math.PI * 2;
            if (a < bestA) [bestA, best] = [a, id2];
          }
          const from = cornerIdx.get(key(id, end, side))!;
          if (best < 0 || !ok[best]) continue; // a dead end or an unwalkable street's mouth: no way round
          const e2 = edges[best];
          const end2 = e2.a === n.id ? 0 : 1;
          // The neighbour's walking line on the same block: the side facing back towards u.
          const p = at(id, ranges[id][end], lat(id, side, WALK_OFF));
          const px = p.x, pz = p.z;
          let side2: Side = 1;
          let d2 = Infinity;
          for (const s2 of [1, -1] as const) {
            const q = at(best, ranges[best][end2], lat(best, s2, WALK_OFF));
            const d = hyp(q.x - px, q.z - pz);
            if (d < d2) [d2, side2] = [d, s2];
          }
          const to = cornerIdx.get(key(best, end2, side2))!;
          if (corners[from].links.some((l) => l.to === to)) continue;
          // odd junctions: no way round that doesn't cut across a carriageway
          const pair = `${key(id, end, side)}>${key(best, end2, side2)}`;
          let bar = barred.get(pair);
          if (bar === undefined) barred.set(pair, (bar = roadCount(cornerPath(corners[from], corners[to])) > 0 || roadCount(cornerPath(corners[to], corners[from])) > 0));
          if (bar) continue;
          link(from, to, d2);
        }
      }
    }
    // Islands: corners joined by any link (flood fill).
    islandOf = new Int32Array(corners.length).fill(-1);
    islands = [];
    for (let c0 = 0; c0 < corners.length; c0++) {
      if (islandOf[c0] >= 0) continue;
      const i = islands.length;
      const sides: { edge: number; side: Side }[] = [];
      islandOf[c0] = i;
      const stack = [c0];
      while (stack.length) {
        const c = corners[stack.pop()!];
        if (c.end === 0) sides.push({ edge: c.edge, side: c.side });
        for (const l of c.links) if (islandOf[l.to] < 0) (islandOf[l.to] = i), stack.push(l.to);
      }
      islands.push(sides);
    }
  }
  yield* build();

  // ---- open-ground grid ----
  const map = graph.map;
  const xs = nodes.map((n) => n.x);
  const zs = nodes.map((n) => n.z);
  const x0 = Math.min(...xs) - 80;
  const z0 = Math.min(...zs) - 80;
  const nx = Math.ceil((Math.max(...xs) + 80 - x0) / GRID);
  const nz = Math.ceil((Math.max(...zs) + 80 - z0) / GRID);
  const grid = new Uint8Array(nx * nz);
  const mark = (x: number, z: number, r: number) => {
    const j0 = Math.floor((z - r - z0) / GRID), j1 = Math.floor((z + r - z0) / GRID);
    for (let j = Math.max(0, j0); j <= Math.min(nz - 1, j1); j++) {
      const half = r * r - (z0 + (j + 0.5) * GRID - z) ** 2;
      if (half < 0) continue;
      const i0 = Math.ceil((x - Math.sqrt(half) - x0) / GRID - 0.5), i1 = Math.floor((x + Math.sqrt(half) - x0) / GRID - 0.5);
      for (let i = Math.max(0, i0); i <= Math.min(nx - 1, i1); i++) grid[j * nx + i] = 1;
    }
  };
  for (const e of edges) {
    yield;
    const r = e.width / 2 + sidewalk + 0.5;
    for (let s = 0; s <= e.length; s += 1) {
      const q = graph.sample(e.id, s / e.length);
      mark(q.x, q.z, r);
    }
  }
  for (const n of nodes) mark(n.x, n.z, n.radius + sidewalk);
  const openPolys = [...map.water.map((w) => w.poly), ...map.districts.filter((d) => d.id === 'meydan').map((d) => d.poly)];
  // Scanline fill, same even-odd rule as inPoly at cell centres: testing every cell against the polygons took
  // minutes once the Karaköy shoreline (~3000 vertices) came in.
  for (const p of openPolys) {
    yield;
    const rows: number[][] = Array.from({ length: nz }, () => []); // where the outline crosses each row
    for (let a = 0, b = p.length - 1; a < p.length; b = a++) {
      const [xa, za] = p[a];
      const [xb, zb] = p[b];
      const to = Math.min(nz - 1, Math.floor((Math.max(za, zb) - z0) / GRID));
      for (let j = Math.max(0, Math.floor((Math.min(za, zb) - z0) / GRID) - 1); j <= to; j++) {
        const cz = z0 + (j + 0.5) * GRID;
        if (za > cz !== zb > cz) rows[j].push(((xb - xa) * (cz - za)) / (zb - za) + xa);
      }
    }
    for (const [j, xsRow] of rows.entries()) {
      xsRow.sort((u, v) => u - v);
      for (let k = 0; k + 1 < xsRow.length; k += 2) {
        const i0 = Math.max(0, Math.ceil((xsRow[k] - x0) / GRID - 0.5));
        const i1 = Math.min(nx - 1, Math.ceil((xsRow[k + 1] - x0) / GRID - 0.5) - 1);
        for (let i = i0; i <= i1; i++) grid[j * nx + i] = 1;
      }
    }
  }
  const open = (x: number, z: number) => {
    const i = Math.floor((x - x0) / GRID);
    const j = Math.floor((z - z0) / GRID);
    return i < 0 || j < 0 || i >= nx || j >= nz || grid[j * nx + i] === 1; // past the city edge: open (sea, hills)
  };

  // Round a block corner from one walking line to the next: both lines run on to where they cross (the corner of
  // the block); nearly parallel lines (the flat side of a T) just continue straight. Where that leaves the
  // sidewalk (odd junctions), an arc round the junction centre instead.
  // Samples of a path (about every metre) off the street network (in a building) or on a carriageway.
  function legalCount(pts: [number, number][], roadOnly = false) {
    let bad = 0;
    for (let k = 1; k < pts.length; k++) {
      const n = Math.max(5, Math.ceil(hyp(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1])));
      for (let i = 0; i < n; i++) {
        const u = (i + 0.5) / n;
        const d = roadDepth(pts[k - 1][0] + (pts[k][0] - pts[k - 1][0]) * u, pts[k - 1][1] + (pts[k][1] - pts[k - 1][1]) * u);
        if (d > ROAD_TOL || (d === OFF && !roadOnly)) bad++;
      }
    }
    return bad;
  }
  function roadCount(pts: [number, number][]) {
    return legalCount(pts, true);
  }
  function cornerPath(a: Spot, b: { edge: number; side: Side; s: number; node?: number }): [number, number][] {
    const k = `${a.edge}:${a.side}:${a.s.toFixed(2)}>${b.edge}:${b.side}:${b.s.toFixed(2)}`;
    const hit = cornerCache.get(k);
    if (hit) return hit.map((p) => [p[0], p[1]]);
    const p = at(a.edge, a.s, lat(a.edge, a.side, WALK_OFF));
    const ax = p.x, az = p.z, adx = p.dirX, adz = p.dirZ;
    const q = at(b.edge, b.s, lat(b.edge, b.side, WALK_OFF));
    const bx = q.x, bz = q.z, bdx = q.dirX, bdz = q.dirZ;
    let path: [number, number][] = [[ax, az], [bx, bz]];
    const cr = adx * bdz - adz * bdx;
    if (Math.abs(cr) > 0.25) {
      const t = ((bx - ax) * bdz - (bz - az) * bdx) / cr;
      const ix = ax + adx * t, iz = az + adz * t;
      if (Math.abs(t) < 20 && hyp(ix - bx, iz - bz) < 20) path = [[ax, az], [ix, iz], [bx, bz]];
    }
    if (b.node !== undefined && legalCount(path)) {
      const n = nodes[b.node];
      const ra = hyp(ax - n.x, az - n.z), rb = hyp(bx - n.x, bz - n.z);
      const t0 = Math.atan2(az - n.z, ax - n.x), t1 = Math.atan2(bz - n.z, bx - n.x);
      let dt = Math.atan2(Math.sin(t1 - t0), Math.cos(t1 - t0));
      const arc = (d: number) => {
        const pts: [number, number][] = [];
        for (let i = 0; i <= 8; i++) {
          const u = i / 8;
          const r = ra + (rb - ra) * u;
          pts.push([n.x + r * Math.cos(t0 + d * u), n.z + r * Math.sin(t0 + d * u)]);
        }
        return pts;
      };
      for (const cand of [arc(dt), arc(dt - Math.sign(dt) * Math.PI * 2)]) if (legalCount(cand) < legalCount(path)) path = cand;
    }
    cornerCache.set(k, path);
    return path.map((p) => [p[0], p[1]]);
  }

  // ---- routing: Dijkstra over corners plus a virtual start and goal ----
  // Dijkstra scratch, reused: fresh typed arrays per route were off-heap allocations, which push V8 towards full GCs.
  let dist = new Float64Array(0);
  let prev = new Int32Array(0);
  let done = new Uint8Array(0);
  // Swaps heap pairs i and j (distance, node).
  const swapPairs = (heap: number[], i: number, j: number) => {
    const d = heap[i * 2], u = heap[i * 2 + 1];
    heap[i * 2] = heap[j * 2];
    heap[i * 2 + 1] = heap[j * 2 + 1];
    heap[j * 2] = d;
    heap[j * 2 + 1] = u;
  };
  function route(from: Spot, to: Spot): Leg[] | null {
    const N = corners.length;
    if (dist.length !== N + 1) {
      dist = new Float64Array(N + 1);
      prev = new Int32Array(N + 1);
      done = new Uint8Array(N + 1);
    }
    dist.fill(Infinity);
    prev.fill(-2);
    done.fill(0);
    const GOAL = N;
    const f0 = cornerIdx.get(key(from.edge, 0, from.side)), f1 = cornerIdx.get(key(from.edge, 1, from.side));
    if (f0 === undefined || f1 === undefined || !ok[to.edge]) return null;
    const legsOut: Leg[] = [];
    // Same sidewalk: walk straight there.
    if (from.edge === to.edge && from.side === to.side) return [{ kind: 'side', edge: to.edge, side: to.side, s0: from.s, s1: to.s }];
    if (islandOf[f0] !== islandOf[cornerIdx.get(key(to.edge, 0, to.side))!]) return null;
    dist[f0] = Math.abs(from.s - corners[f0].s);
    dist[f1] = Math.abs(from.s - corners[f1].s);
    prev[f0] = prev[f1] = -1;
    const g0 = cornerIdx.get(key(to.edge, 0, to.side))!;
    const g1 = cornerIdx.get(key(to.edge, 1, to.side))!;
    // binary heap of [dist, node]
    const heap: number[] = [];
    const push = (d: number, u: number) => {
      heap.push(d, u);
      let i = heap.length / 2 - 1;
      while (i > 0) {
        const pi = (i - 1) >> 1;
        if (heap[pi * 2] <= heap[i * 2]) break;
        swapPairs(heap, pi, i);
        i = pi;
      }
    };
    const pop = () => {
      const top = heap[1];
      const lastU = heap.pop()!;
      const lastD = heap.pop()!;
      if (heap.length) {
        // the last pair goes to the root and sifts down
        heap[0] = lastD;
        heap[1] = lastU;
        let i = 0;
        const n = heap.length / 2;
        for (;;) {
          const l = i * 2 + 1;
          const r = l + 1;
          let m = i;
          if (l < n && heap[l * 2] < heap[m * 2]) m = l;
          if (r < n && heap[r * 2] < heap[m * 2]) m = r;
          if (m === i) break;
          swapPairs(heap, m, i);
          i = m;
        }
      }
      return top;
    };
    push(dist[f0], f0);
    push(dist[f1], f1);
    for (;;) {
      if (!heap.length) return null;
      const d0 = heap[0];
      const u = pop();
      if (done[u] || d0 > dist[u]) continue;
      if (u === GOAL) break;
      done[u] = 1;
      const c = corners[u];
      for (const l of c.links) {
        const d = d0 + l.cost;
        if (d < dist[l.to]) {
          dist[l.to] = d;
          prev[l.to] = u;
          push(d, l.to);
        }
      }
      if (u === g0 || u === g1) {
        const d = d0 + Math.abs(to.s - c.s);
        if (d < dist[GOAL]) {
          dist[GOAL] = d;
          prev[GOAL] = u;
          push(d, GOAL);
        }
      }
    }
    const chain: number[] = [];
    for (let u = prev[GOAL]; u >= 0; u = prev[u]) chain.unshift(u);
    // Legs: start → first corner, corner → corner, last corner → goal. A crossing walks on from the corner to the
    // zebra and back; consecutive walks along one sidewalk merge into one leg.
    const walk = (edge: number, side: Side, s0: number, s1: number) => {
      const last = legsOut[legsOut.length - 1];
      if (last?.kind === 'side' && last.edge === edge && last.side === side) last.s1 = s1;
      else legsOut.push({ kind: 'side', edge, side, s0, s1 });
    };
    let cur: Spot = { ...from };
    let corner = cur.s; // the last corner's s (cur.s is past it after a crossing)
    for (const ci of chain) {
      const c = corners[ci];
      if (c.edge === cur.edge && c.side === cur.side) {
        walk(c.edge, c.side, cur.s, c.s);
      } else if (c.edge === cur.edge) {
        const zs = zebras[c.edge]![c.end];
        walk(cur.edge, cur.side, cur.s, zs);
        legsOut.push({ kind: 'cross', edge: c.edge, s: zs, from: cur.side });
        cur = { edge: c.edge, side: c.side, s: zs };
        corner = c.s;
        continue;
      } else {
        if (Math.abs(cur.s - corner) > 0.05) walk(cur.edge, cur.side, cur.s, corner);
        cur.s = corner;
        legsOut.push({ kind: 'line', pts: cornerPath(cur, c), edge: c.edge, side: c.side, s: c.s });
      }
      cur = { edge: c.edge, side: c.side, s: c.s };
      corner = c.s;
    }
    walk(to.edge, to.side, cur.s, to.s);
    return legsOut.filter((l) => l.kind !== 'side' || Math.abs(l.s1 - l.s0) > 0.05 || l === legsOut[legsOut.length - 1]);
  }

  // Junction discs reach over the sidewalk corners: inside one, only the incident streets' strips (on the street's
  // side of the node) and the box between them (out to the widest half width) are road.
  function roadDepth(x: number, z: number) {
    const pos = graph.locate(x, z);
    if (pos.kind === 'edge') return edges[pos.edge].width / 2 - Math.abs(project(pos.edge, x, z).lat);
    if (pos.kind === 'off') return OFF;
    const nd = nodes[pos.node];
    let half = 0;
    let d = OFF;
    for (const id of nd.edges) {
      const e = edges[id];
      half = Math.max(half, e.width / 2);
      const pr = project(id, x, z);
      if (pr.s > 0.01 && pr.s < e.length - 0.01) d = Math.max(d, e.width / 2 - Math.abs(pr.lat)); // not behind the node
    }
    return Math.max(d, half - hyp(x - nd.x, z - nd.z));
  }

  // ---- map dressing ----
  const obst = new Map<number, Obstacle[]>();
  const facade = new Map<number, Float32Array>(); // per edge side: facade off per FACADE_BIN of s
  function sidewalkOf(x: number, z: number) {
    const pos = graph.locate(x, z);
    if (pos.kind !== 'edge') return null;
    const e = edges[pos.edge];
    const pr = project(pos.edge, x, z);
    const off = Math.abs(pr.lat) - e.width / 2;
    if (off < -0.5 || off > sidewalk + 0.6) return null;
    return { edge: pos.edge, side: (pr.lat > 0 ? 1 : -1) as Side, s: pr.s, off };
  }
  function setDressing(d: PedDressing) {
    obst.clear();
    facade.clear();
    for (const o of d.obstacles) {
      const w = sidewalkOf(o.x, o.z);
      if (!w || w.off > sidewalk) continue;
      const k = sideKey(w.edge, w.side);
      if (!obst.has(k)) obst.set(k, []);
      obst.get(k)!.push({ s: w.s, off: w.off, r: o.r });
    }
    for (const l of obst.values()) l.sort((a, b) => a.s - b.s);
    for (const f of d.facades) {
      const w = sidewalkOf(f.x, f.z);
      if (!w || w.off < 1.2) continue;
      const k = sideKey(w.edge, w.side);
      let bins = facade.get(k);
      if (!bins) facade.set(k, (bins = new Float32Array(Math.ceil(edges[w.edge].length / FACADE_BIN) + 1).fill(sidewalk)));
      const b = Math.floor(w.s / FACADE_BIN);
      for (const i of [b - 1, b, b + 1]) if (i >= 0 && i < bins.length) bins[i] = Math.min(bins[i], w.off);
    }
  }
  const noObst: Obstacle[] = [];

  return {
    sidewalkOf,
    setDressing,
    obstacles: (e, side) => obst.get(sideKey(e, side)) ?? noObst,
    wallOff(e, side, s) {
      const bins = facade.get(sideKey(e, side));
      const f = bins ? bins[Math.min(bins.length - 1, Math.max(0, Math.floor(s / FACADE_BIN)))] : sidewalk;
      return Math.min(f, sidewalk) - SHOULDER;
    },
    get ok() {
      return ok;
    },
    get okIds() {
      return okIds;
    },
    get corners() {
      return corners;
    },
    sRange: (e) => ranges[e],
    at,
    lat,
    project,
    route,
    zebra: (e) => zebras[e],
    island(e, side) {
      const c = ok[e] && !sideBad[sideKey(e, side)] ? cornerIdx.get(key(e, 0, side)) : undefined;
      return c === undefined ? -1 : islandOf[c];
    },
    islandSides: (i) => islands[i],
    roadDepth,
    open,
    lineOfSight(ax, az, bx, bz) {
      // blocked by at least ~4 m of built-up ground (not a thin gap or a grid-edge artefact)
      const d = hyp(bx - ax, bz - az);
      const n = Math.floor(d / 1.5);
      let run = 0;
      for (let k = 2; k < n - 1; k++) {
        const u = k / n;
        run = open(ax + (bx - ax) * u, az + (bz - az) * u) ? 0 : run + 1;
        if (run >= 3) return false;
      }
      return true;
    },
    refresh() {
      if (agentEdges(graph).every((open, id) => open === ok[id])) return;
      for (const _ of build());
    },
  };
}
