import type { RoadEdge, RoadGraph, SpeedClass } from '../game/types';
import { exitDir, setback } from './roadGraph';
import { hyp } from '../hyp';

// Pure lane geometry, junction paths and routing for the ambient traffic (no three.js / Rapier, so the headless
// tools/trafficSim.ts can run it). A lane is (edge, dir): dir +1 = a→b. `s` is metres from the lane's start node
// along the centreline; lateral offsets are metres to the right of travel.

const LANE_FROM_EDGE = 3; // two-way lane centre = width/2 − 3: 2 m on 10 m streets, 3 m on avenues (clears parked cars)
const BOX_PAD = 1; // junction paths start/end this far outside the cross streets' curb lines
const ROUNDABOUT_DEGREE = 5; // no roundabout flag in the map: a node with ≥ 5 streets drives as one
const CONFLICT_D = 2.6; // m: two junction paths closer than this somewhere conflict
const UTURN_EDGE = 1.3; // m from the curb a U-turning car's centre stays
export const UTURN_RUN = 5; // m a mid-block U-turn eases towards the right curb before swinging round
const REJOIN_INTO = 6; // m
const REJOIN_CURV = 1 / 3.5; // 1/m
const SAMPLE = 1; // m: target spacing of path points (obstacle checks sample them, the tangent interpolates)
export const CLASS_SPEED: Record<SpeedClass, number> = { alley: 6, street: 9, avenue: 12.5 }; // m/s cruise
export const CLASS_RANK: Record<SpeedClass, number> = { alley: 0, street: 1, avenue: 2 };
const TURN_COST = 1.5; // s per junction in route costs

// Paths are G1 curves (cubic Béziers sized by turn angle, ring arcs), so a car's heading never jumps.
// pts: x y z triplets; tan: unit XZ tangent per point; curv: |curvature| per point (1/m, drives turn speeds);
// raw1: point index where a roundabout path merges onto the ring; endS: a mid-block U-turn's s on the new lane.
export type Path = {
  key: string; inLane: number; pts: number[]; tan: number[]; curv: number[]; cum: number[]; len: number; raw1: number; endS: number;
};
type Builder = { pts: number[]; tan: number[] };

export const laneId = (edge: number, dir: number) => edge * 2 + (dir > 0 ? 0 : 1);

export function createLanes(graph: RoadGraph) {
  const { nodes, edges } = graph;
  // Lanes end at the junction disc at the latest (a roundabout's disc is far wider than its streets' setback).
  const back = edges.map((e) => [e.a, e.b].map((n) => Math.min(Math.max(setback(graph, e.id, n), nodes[n].radius), e.length * 0.45)));
  const roundabout = nodes.map((n) => n.edges.length >= ROUNDABOUT_DEGREE);
  const usable = (id: number) => !edges[id].fake && !edges[id].ramp;
  const legal = (id: number, from: number) => !edges[id].oneWay || edges[id].a === from;
  const startNode = (e: RoadEdge, dir: number) => (dir > 0 ? e.a : e.b);
  const endNode = (e: RoadEdge, dir: number) => (dir > 0 ? e.b : e.a);
  const sStart = (e: RoadEdge, dir: number) => back[e.id][dir > 0 ? 0 : 1] + BOX_PAD;
  const sEnd = (e: RoadEdge, dir: number) => e.length - back[e.id][dir > 0 ? 1 : 0] - BOX_PAD;
  const laneOff = (e: RoadEdge) => (e.oneWay ? (e.lanes === 2 ? e.width / 4 : 0) : Math.max(e.width / 2 - LANE_FROM_EDGE, 1));
  const curbOff = (e: RoadEdge) => e.width / 2 - 1.1;

  // Per-vertex tangents (mean of the adjacent segments): interpolated along a segment they make the lane's
  // direction and its offset curve continuous across the polyline's corners.
  const vtan = edges.map((e) => {
    const t = new Float64Array(e.pts.length * 2);
    for (let i = 0; i < e.pts.length; i++) {
      const [p, q] = [e.pts[Math.max(i - 1, 0)], e.pts[Math.min(i + 1, e.pts.length - 1)]];
      const l = hyp(q[0] - p[0], q[2] - p[2]) || 1;
      t[i * 2] = (q[0] - p[0]) / l;
      t[i * 2 + 1] = (q[2] - p[2]) / l;
    }
    return t;
  });

  // Point `s` m along the lane, `off` m right of travel, and the travel direction there.
  const pt = { x: 0, y: 0, z: 0, dx: 0, dz: 0 };
  function lanePoint(e: RoadEdge, dir: number, s: number, off: number) {
    const { pts, cum } = e;
    const sA = Math.min(Math.max(dir > 0 ? s : e.length - s, 0), e.length);
    let i = 1;
    while (i < pts.length - 1 && cum[i] < sA) i++;
    const seg = cum[i] - cum[i - 1];
    const k = seg > 0 ? Math.min(Math.max((sA - cum[i - 1]) / seg, 0), 1) : 0;
    const T = vtan[e.id];
    let tx = T[i * 2 - 2] + (T[i * 2] - T[i * 2 - 2]) * k;
    let tz = T[i * 2 - 1] + (T[i * 2 + 1] - T[i * 2 - 1]) * k;
    const l = hyp(tx, tz) || 1;
    tx /= l;
    tz /= l;
    const p = pts[i - 1], q = pts[i];
    const left = -dir * off; // left of a→b is (tz, −tx)
    pt.x = p[0] + (q[0] - p[0]) * k + tz * left;
    pt.y = p[1] + (q[1] - p[1]) * k;
    pt.z = p[2] + (q[2] - p[2]) * k - tx * left;
    pt.dx = dir * tx;
    pt.dz = dir * tz;
    return pt;
  }

  // Signed turn at a node from lane (e, dir) into edge `next`: −1 left, +1 right, 0 straight / U-turn.
  function turnSide(e: RoadEdge, dir: number, next: number) {
    const node = endNode(e, dir);
    const i = exitDir(graph, e.id, node);
    const o = exitDir(graph, next, node);
    const dot = -i.x * o.x - i.z * o.z;
    if (dot > 0.7 || dot < -0.7) return 0;
    // Left of travel (ux, uz) is (uz, −ux); arriving along e is −i.
    return o.x * -i.z + o.z * i.x > 0 ? -1 : 1;
  }

  const cache = new Map<string, Path>();
  function finish(key: string, inLane: number, b: Builder, raw1 = 0, endS = 0): Path {
    const { pts, tan } = b;
    const n = pts.length / 3;
    const cum = [0];
    for (let i = 1; i < n; i++) cum.push(cum[i - 1] + hyp(pts[i * 3] - pts[i * 3 - 3], pts[i * 3 + 2] - pts[i * 3 - 1]));
    // Turning angle between neighbouring tangents over the arc between them.
    const curv: number[] = [];
    for (let i = 0; i < n; i++) {
      const [i0, i1] = [Math.max(i - 1, 0), Math.min(i + 1, n - 1)];
      const ds = cum[i1] - cum[i0];
      const ang = Math.abs(Math.atan2(tan[i0 * 2] * tan[i1 * 2 + 1] - tan[i0 * 2 + 1] * tan[i1 * 2], tan[i0 * 2] * tan[i1 * 2] + tan[i0 * 2 + 1] * tan[i1 * 2 + 1]));
      curv.push(ds > 1e-3 ? ang / ds : 0);
    }
    const p = { key, inLane, pts, tan, curv, cum, len: Math.max(cum[n - 1], 0.5), raw1, endS };
    cache.set(key, p);
    return p;
  }

  function push(b: Builder, x: number, y: number, z: number, dx: number, dz: number) {
    const l = hyp(dx, dz) || 1;
    b.pts.push(x, y, z);
    b.tan.push(dx / l, dz / l);
  }

  // Handle lengths for a cubic from (x0, z0) leaving along u to (x3, z3) arriving along v: where the two tangent
  // lines meet ahead, a circular-arc fit through the corner; otherwise sized from the chord and the turn angle.
  function handles(x0: number, z0: number, ux: number, uz: number, x3: number, z3: number, vx: number, vz: number): [number, number] {
    const [dx, dz] = [x3 - x0, z3 - z0];
    const chord = hyp(dx, dz);
    const phi = Math.acos(Math.min(Math.max(ux * vx + uz * vz, -1), 1));
    const cross = ux * vz - uz * vx;
    if (Math.abs(cross) > 0.05 && phi > 0.05) {
      const k0 = (dx * vz - dz * vx) / cross;
      const k3 = (ux * dz - uz * dx) / cross;
      if (k0 > 0 && k3 > 0 && k0 < 3 * chord && k3 < 3 * chord) {
        // A very short handle bunches the whole turn at that end: keep both at a fair share of the chord.
        const c = ((4 / 3) * Math.tan(phi / 4)) / Math.tan(phi / 2);
        return [Math.max(k0 * c, chord * 0.25), Math.max(k3 * c, chord * 0.25)];
      }
    }
    const ph = Math.min(Math.max(phi, 0.05), 3);
    const h = Math.max((chord * (4 / 3) * Math.tan(ph / 4)) / (2 * Math.sin(ph / 2)), 0.3);
    return [h, h];
  }

  // Cubic Bézier sampled ~SAMPLE apart with exact tangents; y eases linearly. `skip`: the start point is already in b.
  function bezier(
    b: Builder, x0: number, y0: number, z0: number, ux: number, uz: number, x3: number, y3: number, z3: number, vx: number, vz: number,
    skip: boolean, hs = handles(x0, z0, ux, uz, x3, z3, vx, vz),
  ) {
    const [h0, h3] = hs;
    const [x1, z1, x2, z2] = [x0 + ux * h0, z0 + uz * h0, x3 - vx * h3, z3 - vz * h3];
    const est = hyp(x1 - x0, z1 - z0) + hyp(x2 - x1, z2 - z1) + hyp(x3 - x2, z3 - z2);
    const n = Math.max(2, Math.ceil(est / SAMPLE));
    for (let i = skip ? 1 : 0; i <= n; i++) {
      const u = i / n;
      const a = 1 - u;
      push(
        b,
        a * a * a * x0 + 3 * a * a * u * x1 + 3 * a * u * u * x2 + u * u * u * x3,
        y0 + (y3 - y0) * u,
        a * a * a * z0 + 3 * a * a * u * z1 + 3 * a * u * u * z2 + u * u * u * z3,
        3 * a * a * (x1 - x0) + 6 * a * u * (x2 - x1) + 3 * u * u * (x3 - x2),
        3 * a * a * (z1 - z0) + 6 * a * u * (z2 - z1) + 3 * u * u * (z3 - z2),
      );
    }
  }

  // A wide 180° turn to the left from (x0, along u) to (x3, along −u): ease out towards the right curb over `run` m,
  // swing round a half circle reaching `rc` m either side of the midline between the two lanes, ease into the far
  // lane. rc = the lanes' half spacing gives the tightest plain half circle.
  function uturn(b: Builder, x0: number, y0: number, z0: number, ux: number, uz: number, x3: number, y3: number, z3: number, rc: number, run: number) {
    const [rx, rz] = [-uz, ux]; // right of travel
    const q3 = (x3 - x0) * rx + (z3 - z0) * rz; // far lane's lateral (negative: on the left)
    const a3 = (x3 - x0) * ux + (z3 - z0) * uz;
    const mid = q3 / 2;
    const r = Math.max(rc, Math.abs(mid));
    const at = (a: number, q: number): [number, number] => [x0 + ux * a + rx * q, z0 + uz * a + rz * q];
    const ym = (y0 + y3) / 2;
    const [bx, bz] = at(run, mid + r);
    bezier(b, x0, y0, z0, ux, uz, bx, ym, bz, ux, uz, false, [run * 0.45, run * 0.45]);
    // Half circle round (run, mid): from its right side through the apex ahead to its left side.
    const n = Math.max(4, Math.ceil((Math.PI * r) / SAMPLE));
    for (let k = 1; k <= n; k++) {
      const t = (Math.PI * k) / n;
      const [x, z] = at(run + Math.sin(t) * r, mid + Math.cos(t) * r);
      push(b, x, ym, z, ux * Math.cos(t) - rx * Math.sin(t), uz * Math.cos(t) - rz * Math.sin(t));
    }
    const [cx, cz] = at(run, mid - r);
    const back = run - a3;
    bezier(b, cx, ym, cz, -ux, -uz, x3, y3, z3, -ux, -uz, true, [back * 0.45, back * 0.45]);
  }

  // Path through the end node of lane (e, dir) into lane (next, nextDir).
  function junctionPath(e: RoadEdge, dir: number, next: number, nextDir: number): Path {
    const key = `${laneId(e.id, dir)}>${laneId(next, nextDir)}`;
    const hit = cache.get(key);
    if (hit) return hit;
    const node = nodes[endNode(e, dir)];
    const ne = edges[next];
    lanePoint(e, dir, sEnd(e, dir), laneOff(e));
    const [x0, y0, z0, ux, uz] = [pt.x, pt.y, pt.z, pt.dx, pt.dz];
    lanePoint(ne, nextDir, sStart(ne, nextDir), laneOff(ne));
    const [x2, y2, z2, vx, vz] = [pt.x, pt.y, pt.z, pt.dx, pt.dz];
    const b: Builder = { pts: [], tan: [] };
    if (roundabout[node.id]) {
      // Circulate keeping the centre on the left (right-hand traffic), easing in and out of the ring.
      const R = Math.max(node.radius * 0.6, 4);
      const a0 = Math.atan2(z0 - node.z, x0 - node.x) - 0.35;
      const a2 = Math.atan2(z2 - node.z, x2 - node.x) + 0.35;
      let sweep = a0 - a2;
      while (sweep < 0.3) sweep += Math.PI * 2;
      while (sweep > Math.PI * 2 + 0.3) sweep -= Math.PI * 2;
      // Travel along the ring runs with decreasing angle: tangent (sin a, −cos a).
      const ring = (a: number): [number, number, number, number] => [node.x + Math.cos(a) * R, node.z + Math.sin(a) * R, Math.sin(a), -Math.cos(a)];
      const [ex, ez, etx, etz] = ring(a0);
      bezier(b, x0, y0, z0, ux, uz, ex, node.y, ez, etx, etz, false);
      const raw1 = b.pts.length / 3 - 1;
      const n = Math.max(2, Math.ceil((sweep * R) / SAMPLE));
      for (let k = 1; k <= n; k++) {
        const [x, z, tx, tz] = ring(a0 - (sweep * k) / n);
        push(b, x, node.y, z, tx, tz);
      }
      const [xx, xz, xtx, xtz] = ring(a2);
      bezier(b, xx, node.y, xz, xtx, xtz, x2, y2, z2, vx, vz, true);
      return finish(key, laneId(e.id, dir), b, raw1);
    }
    if (next === e.id) {
      // Dead-end U-turn: swing out over the node, using the street's width.
      uturn(b, x0, y0, z0, ux, uz, x2, y2, z2, e.width / 2 - UTURN_EDGE, UTURN_RUN);
    } else bezier(b, x0, y0, z0, ux, uz, x2, y2, z2, vx, vz, false);
    return finish(key, laneId(e.id, dir), b);
  }

  // Mid-block U-turn from s on lane (e, dir) into the opposite lane; ends at s' = length − s on (e, −dir).
  function uturnPath(e: RoadEdge, dir: number, s: number): Path {
    const l = laneOff(e);
    lanePoint(e, dir, s, l);
    const [x0, y0, z0, ux, uz] = [pt.x, pt.y, pt.z, pt.dx, pt.dz];
    lanePoint(e, dir, s, -l);
    const b: Builder = { pts: [], tan: [] };
    uturn(b, x0, y0, z0, ux, uz, pt.x, pt.y, pt.z, e.width / 2 - UTURN_EDGE, UTURN_RUN);
    const key = `u${laneId(e.id, dir)}@${s.toFixed(1)}`;
    const p = finish(key, -1, b, 0, e.length - s);
    cache.delete(key); // one-off
    return p;
  }

  // From a free pose (after a knock) onto lane (e, dir) at its start, leaving along `heading`.
  // It ends REJOIN_INTO m into the lane (endS) so a car standing close to the lane start still gets a gentle curve.
  function rejoinPath(x: number, y: number, z: number, heading: number, e: RoadEdge, dir: number): Path {
    const [hx, hz] = [Math.sin(heading), Math.cos(heading)];
    let p: Path;
    // Too tight a curve (it stands close to the lane start or across it): aim further down the lane.
    for (let into = REJOIN_INTO; ; into += REJOIN_INTO) {
      const endS = Math.max(Math.min(sStart(e, dir) + into, sEnd(e, dir)), sStart(e, dir));
      const q = lanePoint(e, dir, endS, laneOff(e));
      const b: Builder = { pts: [], tan: [] };
      // Long handles: it pulls away along its own heading and lines up well before the lane, like a driver would.
      const [h0, h3] = handles(x, z, hx, hz, q.x, q.z, q.dx, q.dz);
      const chord = hyp(q.x - x, q.z - z);
      bezier(b, x, y, z, hx, hz, q.x, q.y, q.z, q.dx, q.dz, false, [Math.max(h0, chord * 0.5), Math.max(h3, chord * 0.5)]);
      p = finish('rejoin', -1, b, 0, endS);
      if (Math.max(...p.curv) < REJOIN_CURV || into >= 4 * REJOIN_INTO || endS >= sEnd(e, dir)) break;
    }
    cache.delete('rejoin');
    return p;
  }

  const conflicts = new Map<string, boolean>();
  function conflict(a: Path, b: Path) {
    if (a.inLane >= 0 && a.inLane === b.inLane) return false; // same approach lane: they queue instead
    const key = a.key < b.key ? `${a.key}|${b.key}` : `${b.key}|${a.key}`;
    let c = conflicts.get(key);
    if (c !== undefined) return c;
    c = false;
    const p = a.pts, q = b.pts;
    for (let i = 0; i < p.length && !c; i += 3) {
      for (let j = 0; j < q.length; j += 3) {
        if (Math.abs(p[i] - q[j]) < CONFLICT_D && hyp(p[i] - q[j], p[i + 2] - q[j + 2]) < CONFLICT_D) {
          c = true;
          break;
        }
      }
    }
    if (a.inLane >= 0 && b.inLane >= 0) conflicts.set(key, c);
    return c;
  }

  // Position `d` m along a path, written to `pt` (dx/dz: unit tangent, interpolated between the points').
  function pathPoint(p: Path, d: number) {
    const { pts, cum } = p;
    let i = 1;
    while (i < cum.length - 1 && cum[i] < d) i++;
    const seg = cum[i] - cum[i - 1];
    const k = seg > 0 ? Math.min(Math.max((d - cum[i - 1]) / seg, 0), 1) : 0;
    const a = (i - 1) * 3, b = i * 3;
    pt.x = pts[a] + (pts[b] - pts[a]) * k;
    pt.y = pts[a + 1] + (pts[b + 1] - pts[a + 1]) * k;
    pt.z = pts[a + 2] + (pts[b + 2] - pts[a + 2]) * k;
    const t = p.tan;
    const tx = t[i * 2 - 2] + (t[i * 2] - t[i * 2 - 2]) * k;
    const tz = t[i * 2 - 1] + (t[i * 2 + 1] - t[i * 2 - 1]) * k;
    const l = hyp(tx, tz) || 1;
    pt.dx = tx / l;
    pt.dz = tz / l;
    return pt;
  }

  // Nearest point of e's centreline to (x, z): arc length from a and signed distance (+ = left of a→b).
  const proj = { sA: 0, left: 0, d: Infinity };
  function project(e: RoadEdge, x: number, z: number) {
    proj.d = Infinity;
    for (let i = 1; i < e.pts.length; i++) {
      const [p, q] = [e.pts[i - 1], e.pts[i]];
      const [dx, dz] = [q[0] - p[0], q[2] - p[2]];
      const l2 = dx * dx + dz * dz;
      const u = l2 > 0 ? Math.min(Math.max(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0), 1) : 0;
      const [rx, rz] = [x - p[0] - dx * u, z - p[2] - dz * u];
      const d = hyp(rx, rz);
      if (d < proj.d) {
        const l = Math.sqrt(l2) || 1;
        proj.d = d;
        proj.sA = e.cum[i - 1] + u * (e.cum[i] - e.cum[i - 1]);
        proj.left = (rx * dz - rz * dx) / l;
      }
    }
    return proj;
  }

  // Shortest legal route (edge ids) from `from` to `goal` by travel time, not leaving through `ban` first.
  // `big` vehicles keep out of alleys.
  const n = nodes.length;
  const cost = new Float64Array(n);
  const via = new Int32Array(n);
  const done = new Uint8Array(n);
  // Lazy binary heap ordered by (cost, node id): pops nodes in the same order as a scan for the lowest cost with
  // ties to the lowest id. A node is expanded once, so at most one push per edge end plus the source.
  const heapNode = new Int32Array(edges.length * 2 + 1);
  const heapKey = new Float64Array(edges.length * 2 + 1);
  let size = 0;
  const before = (k: number, v: number, i: number) => k < heapKey[i] || (k === heapKey[i] && v < heapNode[i]);
  function heapPush(v: number, k: number) {
    let i = size++;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (!before(k, v, p)) break;
      heapNode[i] = heapNode[p];
      heapKey[i] = heapKey[p];
      i = p;
    }
    heapNode[i] = v;
    heapKey[i] = k;
  }
  // Removes the root: the last entry sinks from the top. (cost, id) pairs are unique (a push needs a strictly lower
  // cost), so "not before" means "after".
  function heapPop() {
    size--;
    const v = heapNode[size], k = heapKey[size];
    let i = 0;
    for (;;) {
      let c = 2 * i + 1;
      if (c >= size) break;
      if (c + 1 < size && before(heapKey[c + 1], heapNode[c + 1], c)) c++;
      if (before(k, v, c)) break;
      heapNode[i] = heapNode[c];
      heapKey[i] = heapKey[c];
      i = c;
    }
    heapNode[i] = v;
    heapKey[i] = k;
  }
  function route(from: number, ban: number, goal: number, big: boolean, out: number[]): boolean {
    cost.fill(Infinity);
    via.fill(-1);
    done.fill(0);
    cost[from] = 0;
    size = 0;
    heapPush(from, 0);
    for (;;) {
      if (size === 0) return false;
      const u = heapNode[0], key = heapKey[0];
      heapPop();
      if (done[u] || key > cost[u]) continue;
      if (u === goal) break;
      done[u] = 1;
      for (const id of nodes[u].edges) {
        if ((u === from && id === ban) || !usable(id) || !legal(id, u) || (big && edges[id].speed === 'alley')) continue;
        const e = edges[id];
        const v = e.a === u ? e.b : e.a;
        const c = cost[u] + e.length / CLASS_SPEED[e.speed] + TURN_COST;
        if (c < cost[v]) {
          cost[v] = c;
          via[v] = id;
          heapPush(v, c);
        }
      }
    }
    out.length = 0;
    for (let v = goal; v !== from; ) {
      const id = via[v];
      out.push(id);
      v = edges[id].a === v ? edges[id].b : edges[id].a;
    }
    out.reverse();
    return out.length > 0;
  }

  return {
    pt, roundabout, usable, legal, startNode, endNode, sStart, sEnd, laneOff, curbOff, lanePoint, turnSide,
    junctionPath, uturnPath, rejoinPath, conflict, pathPoint, route, project,
  };
}

export type Lanes = ReturnType<typeof createLanes>;
