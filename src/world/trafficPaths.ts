import type { RoadEdge, RoadGraph, SpeedClass } from '../game/types';
import { exitDir, setback } from './roadGraph';

// Pure lane geometry, junction paths and routing for the ambient traffic (no three.js / Rapier, so the headless
// tools/trafficSim.ts can run it). A lane is (edge, dir): dir +1 = a→b. `s` is metres from the lane's start node
// along the centreline; lateral offsets are metres to the right of travel.

const LANE_FROM_EDGE = 3; // two-way lane centre = width/2 − 3: 2 m on 10 m streets, 3 m on avenues (clears parked cars)
const BOX_PAD = 1; // junction paths start/end this far outside the cross streets' curb lines
const ROUNDABOUT_DEGREE = 5; // no roundabout flag in the map: a node with ≥ 5 streets drives as one
const CONFLICT_D = 2.6;
const PATH_STEP = 1.5; // m // m: two junction paths closer than this somewhere conflict
export const CLASS_SPEED: Record<SpeedClass, number> = { alley: 6, street: 9, avenue: 12.5 }; // m/s cruise
export const CLASS_RANK: Record<SpeedClass, number> = { alley: 0, street: 1, avenue: 2 };
const TURN_COST = 1.5; // s per junction in route costs

// pts: x y z triplets; raw1: index of the second control point (a roundabout path's merge onto the ring)
export type Path = { key: string; inLane: number; pts: number[]; cum: number[]; len: number; raw1: number };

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

  // Point `s` m along the lane, `off` m right of travel, and the travel direction there.
  const pt = { x: 0, y: 0, z: 0, dx: 0, dz: 0 };
  function lanePoint(e: RoadEdge, dir: number, s: number, off: number) {
    const q = graph.sample(e.id, dir > 0 ? s / e.length : 1 - s / e.length, -dir * off);
    pt.x = q.x;
    pt.y = q.y;
    pt.z = q.z;
    pt.dx = dir * q.dirX;
    pt.dz = dir * q.dirZ;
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
  function finish(key: string, inLane: number, raw: number[]): Path {
    // At most PATH_STEP between points: obstacle checks sample the points.
    const pts = raw.slice(0, 3);
    let raw1 = 0;
    for (let i = 3; i < raw.length; i += 3) {
      const n = Math.max(1, Math.ceil(Math.hypot(raw[i] - raw[i - 3], raw[i + 2] - raw[i - 1]) / PATH_STEP));
      for (let k = 1; k <= n; k++) for (let j = 0; j < 3; j++) pts.push(raw[i - 3 + j] + ((raw[i + j] - raw[i - 3 + j]) * k) / n);
      if (i === 3) raw1 = pts.length / 3 - 1;
    }
    const cum = [0];
    for (let i = 3; i < pts.length; i += 3) cum.push(cum[cum.length - 1] + Math.hypot(pts[i] - pts[i - 3], pts[i + 2] - pts[i - 1]));
    const p = { key, inLane, pts, cum, len: Math.max(cum[cum.length - 1], 0.5), raw1 };
    cache.set(key, p);
    return p;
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
    const pts: number[] = [];
    if (roundabout[node.id] && next !== e.id) {
      // Circulate keeping the centre on the left (right-hand traffic), easing in and out of the ring.
      const R = Math.max(node.radius * 0.6, 4);
      const a0 = Math.atan2(z0 - node.z, x0 - node.x) - 0.35;
      const a2 = Math.atan2(z2 - node.z, x2 - node.x) + 0.35;
      let sweep = a0 - a2;
      while (sweep < 0.3) sweep += Math.PI * 2;
      while (sweep > Math.PI * 2 + 0.3) sweep -= Math.PI * 2;
      const n = Math.ceil(sweep / 0.3);
      pts.push(x0, y0, z0);
      for (let k = 0; k <= n; k++) {
        const a = a0 - (sweep * k) / n;
        pts.push(node.x + Math.cos(a) * R, node.y, node.z + Math.sin(a) * R);
      }
      pts.push(x2, y2, z2);
      return finish(key, laneId(e.id, dir), pts);
    }
    let x1: number;
    let z1: number;
    const cross = ux * vz - uz * vx;
    const k = ((x2 - x0) * vz - (z2 - z0) * vx) / cross;
    if (next === e.id) {
      // Dead-end U-turn: swing past the node centre so it has some radius.
      const reach = 2 * back[e.id][dir > 0 ? 1 : 0] + 2;
      [x1, z1] = [node.x + ux * reach, node.z + uz * reach];
    } else if (ux * vx + uz * vz > 0.5 || !(k > 0 && k < 3 * Math.hypot(x2 - x0, z2 - z0))) {
      [x1, z1] = [(x0 + x2) / 2, (z0 + z2) / 2];
    } else {
      [x1, z1] = [x0 + ux * k, z0 + uz * k];
    }
    const N = 10;
    for (let i = 0; i <= N; i++) {
      const u = i / N;
      const [a, b, c] = [(1 - u) * (1 - u), 2 * (1 - u) * u, u * u];
      pts.push(a * x0 + b * x1 + c * x2, y0 + (y2 - y0) * u, a * z0 + b * z1 + c * z2);
    }
    return finish(key, laneId(e.id, dir), pts);
  }

  // Mid-block U-turn from s on lane (e, dir) into the opposite lane; ends at s' = length − s on (e, −dir).
  function uturnPath(e: RoadEdge, dir: number, s: number): Path {
    const l = laneOff(e);
    const R = 4.5;
    const ctrl = [
      [s, l], [s + R, l], [s + R, -l], [s, -l],
    ];
    const P = ctrl.map(([ss, off]) => {
      lanePoint(e, dir, Math.min(ss, e.length), off);
      return [pt.x, pt.y, pt.z];
    });
    const pts: number[] = [];
    const N = 12;
    for (let i = 0; i <= N; i++) {
      const u = i / N;
      const w = [(1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3];
      for (let c = 0; c < 3; c++) pts.push(w[0] * P[0][c] + w[1] * P[1][c] + w[2] * P[2][c] + w[3] * P[3][c]);
    }
    const key = `u${laneId(e.id, dir)}@${s.toFixed(1)}`;
    const p = finish(key, -1, pts);
    cache.delete(key); // one-off
    return p;
  }

  // From a free pose (after a knock) onto lane (e, dir) at its start, leaving along `heading`.
  function rejoinPath(x: number, y: number, z: number, heading: number, e: RoadEdge, dir: number): Path {
    const q = lanePoint(e, dir, sStart(e, dir), laneOff(e));
    const [x3, y3, z3, dx, dz] = [q.x, q.y, q.z, q.dx, q.dz];
    const k = Math.hypot(x3 - x, z3 - z) / 3;
    const P = [[x, z], [x + Math.sin(heading) * k, z + Math.cos(heading) * k], [x3 - dx * k, z3 - dz * k], [x3, z3]];
    const pts: number[] = [];
    const N = 10;
    for (let i = 0; i <= N; i++) {
      const u = i / N;
      const w = [(1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3];
      pts.push(w[0] * P[0][0] + w[1] * P[1][0] + w[2] * P[2][0] + w[3] * P[3][0], y + (y3 - y) * u, w[0] * P[0][1] + w[1] * P[1][1] + w[2] * P[2][1] + w[3] * P[3][1]);
    }
    const p = finish('rejoin', -1, pts);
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
    const [p, q] = [a.pts, b.pts];
    for (let i = 0; i < p.length && !c; i += 3) {
      for (let j = 0; j < q.length; j += 3) {
        if (Math.abs(p[i] - q[j]) < CONFLICT_D && Math.hypot(p[i] - q[j], p[i + 2] - q[j + 2]) < CONFLICT_D) {
          c = true;
          break;
        }
      }
    }
    if (a.inLane >= 0 && b.inLane >= 0) conflicts.set(key, c);
    return c;
  }

  // Position `d` m along a path, written to `pt` (dx/dz: unit travel direction).
  function pathPoint(p: Path, d: number) {
    const { pts, cum } = p;
    let i = 1;
    while (i < cum.length - 1 && cum[i] < d) i++;
    const seg = cum[i] - cum[i - 1];
    const k = seg > 0 ? Math.min(Math.max((d - cum[i - 1]) / seg, 0), 1) : 0;
    const [a, b] = [(i - 1) * 3, i * 3];
    pt.x = pts[a] + (pts[b] - pts[a]) * k;
    pt.y = pts[a + 1] + (pts[b + 1] - pts[a + 1]) * k;
    pt.z = pts[a + 2] + (pts[b + 2] - pts[a + 2]) * k;
    const l = Math.hypot(pts[b] - pts[a], pts[b + 2] - pts[a + 2]) || 1;
    pt.dx = (pts[b] - pts[a]) / l;
    pt.dz = (pts[b + 2] - pts[a + 2]) / l;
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
      const d = Math.hypot(rx, rz);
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
  function route(from: number, ban: number, goal: number, big: boolean, out: number[]): boolean {
    cost.fill(Infinity);
    via.fill(-1);
    done.fill(0);
    cost[from] = 0;
    for (;;) {
      let u = -1;
      for (let i = 0; i < n; i++) if (!done[i] && cost[i] < Infinity && (u < 0 || cost[i] < cost[u])) u = i;
      if (u < 0) return false;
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
