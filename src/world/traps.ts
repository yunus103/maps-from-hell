import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import type { BlockerKind, RoadEdge, RoadGraph, Traps } from '../game/types';
import { MeshBuilder } from '../meshBuilder';
import { worldMaterial } from '../palette';
import { buildPiece, type SetPiece } from './blockers';
import { FTUE_SEED, setback as mouth, type WorldGraph } from './roadGraph';

// The painted street (Wile E. Coyote): a wall across the street carrying a real view of a mahalle street running
// down to the Bosphorus, rendered from the Blender city so it is exact from a car camera 14 m before the wall
// (tools/map/render_mural.py -> public/map/mural.webp). Its painted curbs are stretched onto the real ones, and its
// sky is cut out, so the wall's top edge is the painted rooflines against the game's own sky.
// MURAL must match the render: painted road and sidewalk widths, wall height.
const MURAL = { road: 8, sidewalk: 2.5, h: 12, d: 0.3 };
const PIER = { w: 0.45, h: 4.6 };
let muralMat: THREE.MeshStandardMaterial | null = null;

function muralMaterial() {
  if (muralMat) return muralMat;
  const tex = new THREE.TextureLoader().load(`${import.meta.env.BASE_URL}map/mural.webp`);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  // Lit by the scene like the real street around it (the render is untonemapped, Standard view transform, so the
  // game's tone mapping is the only one applied).
  muralMat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.95, alphaTest: 0.5 });
  return muralMat;
}

function buildMural(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph, e: RoadEdge, t: number): SetPiece {
  const half = e.width / 2 + graph.map.sidewalk;
  const at = graph.sample(e.id, t);
  const yaw = Math.atan2(at.dirX, at.dirZ); // local z along the street, x across
  const frame = new THREE.Matrix4().makeTranslation(at.x, at.y, at.z).multiply(new THREE.Matrix4().makeRotationY(yaw));
  const { h, d } = MURAL;
  const mb = new MeshBuilder();
  mb.boxIn(frame, -half, half, -0.4, 0.06, -d, d, 'concrete'); // footing: the painted road starts on it
  // brick piers where the wall meets the building lines, capped: the wall reads as built, not as a billboard
  for (const s of [-1, 1]) {
    const x0 = s < 0 ? -half : half - PIER.w;
    mb.boxIn(frame, x0, x0 + PIER.w, 0.06, PIER.h, -d - 0.06, d + 0.06, 'kiremit');
    mb.boxIn(frame, x0 - 0.05, x0 + PIER.w + 0.05, PIER.h, PIER.h + 0.14, -d - 0.1, d + 0.1, 'trim');
  }
  const mesh = new THREE.Mesh(mb.build(), worldMaterial);
  mesh.castShadow = mesh.receiveShadow = true;

  // Both faces: columns at the real building lines and curbs take the painted ones' u.
  const ph = MURAL.road / 2 + MURAL.sidewalk;
  const xs = [-half, -e.width / 2, e.width / 2, half];
  const us = [0, (ph - MURAL.road / 2) / (2 * ph), (ph + MURAL.road / 2) / (2 * ph), 1];
  const pos: number[] = [];
  const uv: number[] = [];
  const idx: number[] = [];
  for (const s of [-1, 1]) {
    const z = s * d;
    const base = pos.length / 3;
    xs.forEach((x, k) => {
      const u = s > 0 ? us[k] : 1 - us[k]; // the viewer's right is +x on the +z face, -x on the other
      pos.push(x, 0, z, x, h, z);
      uv.push(u, 0, u, 1);
    });
    for (let k = 0; k < 3; k++) {
      const [a, b, c, dd] = [base + 2 * k, base + 2 * k + 2, base + 2 * k + 3, base + 2 * k + 1];
      if (s > 0) idx.push(a, b, c, a, c, dd);
      else idx.push(a, c, b, a, dd, c);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.applyMatrix4(frame);
  g.computeVertexNormals();
  const paint = new THREE.Mesh(g, muralMaterial());
  paint.castShadow = paint.receiveShadow = true;
  mesh.add(paint); // the wall mesh sits at the origin (world-space builder): the child hides and shows with it

  const collider = world.createCollider(
    RAPIER.ColliderDesc.cuboid(half, h / 2, d + 0.05)
      .setTranslation(at.x, at.y + h / 2, at.z)
      .setRotation({ x: 0, y: Math.sin(yaw / 2), z: 0, w: Math.cos(yaw / 2) })
      .setFriction(0.2),
  );
  collider.setEnabled(false);
  mesh.visible = false;
  mesh.name = 'trap-mural';
  scene.add(mesh);
  return { mesh, collider };
}

// Chance a candidate uses its second set piece; those are mostly the late-reveal kinds.
const SECOND_KIND = 0.6;

function mulberry32(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Every node keeps at least two true streets and all nodes stay connected, so every place has a true route and
// no junction becomes a dead end.
function layoutOk(graph: RoadGraph, fake: Set<number>): boolean {
  const open = (e: RoadEdge) => !fake.has(e.id);
  if (graph.nodes.some((n) => n.edges.filter((id) => open(graph.edges[id])).length < 2)) return false;
  const seen = new Set([0]);
  const stack = [0];
  while (stack.length) {
    const n = stack.pop()!;
    for (const id of graph.nodes[n].edges) {
      if (!open(graph.edges[id])) continue;
      const o = graph.other(id, n);
      if (!seen.has(o)) {
        seen.add(o);
        stack.push(o);
      }
    }
  }
  return seen.size === graph.nodes.length;
}

// Optional placement hints the map may add to a candidate.
type Candidate = WorldGraph['map']['traps'][number] & { tMin?: number; tMax?: number; straight?: boolean };

// Edges shorter than this get their blocker in the middle and only kinds that stay hidden until close.
const SHORT = 55;
const LATE: BlockerKind[] = ['wedding', 'van'];
// The painted street only works on a straight, flat run long enough to see it head on.
const MURAL_MIN = 60;
const MURAL_TURN = 0.14; // rad, max segment heading off the chord
const MURAL_RISE = 1; // m, max height range along the edge
const RUN_TURN = 0.26; // rad: a straight run-up ends where the heading turns more than this
const FAR_RUN = 20; // m the blocker keeps from the far junction mouth

const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);
const angle = (a: number, b: number) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));
const heading = (p: number[], q: number[]) => Math.atan2(q[0] - p[0], q[2] - p[2]);

// Arc length from one end before the edge first bends away from its starting heading.
function straightRun(e: RoadEdge, fromA: boolean): number {
  const pts = fromA ? e.pts : [...e.pts].reverse();
  const h0 = heading(pts[0], pts[1]);
  let run = 0;
  for (let i = 1; i < pts.length; i++) {
    if (angle(heading(pts[i - 1], pts[i]), h0) > RUN_TURN) break;
    run += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][2] - pts[i - 1][2]);
  }
  return run;
}

function muralFits(c: Candidate, e: RoadEdge): boolean {
  if (e.length < MURAL_MIN) return false;
  const ys = e.pts.map((p) => p[1]);
  if (Math.max(...ys) - Math.min(...ys) > MURAL_RISE) return false;
  if (c.straight !== undefined) return c.straight;
  const chord = heading(e.pts[0], e.pts[e.pts.length - 1]);
  return e.pts.every((p, i) => i === 0 || angle(heading(e.pts[i - 1], p), chord) <= MURAL_TURN);
}

// Blocker spot: far enough past the junction mouth (where the curb starts) for the car to get up to speed, measured
// from the end with the longer straight run-up, where the lie is most likely told from; short edges get the middle.
export function blockerT(graph: WorldGraph, c: Candidate, e: RoadEdge): number {
  let t = 0.5;
  if (e.length >= SHORT) {
    const fromA = straightRun(e, true) >= straightRun(e, false);
    const d = clamp(25 + 0.4 * (e.length - 40), 25, 45);
    // Past the middle is fine (the lie comes from this end), but a car from the far end still gets a run-up.
    const far = e.length - mouth(graph, e.id, fromA ? e.b : e.a) - FAR_RUN;
    const s = Math.min(mouth(graph, e.id, fromA ? e.a : e.b) + d, Math.max(far, e.length / 2));
    t = fromA ? s / e.length : 1 - s / e.length;
  }
  return clamp(t, c.tMin ?? 0, c.tMax ?? 1);
}

// The kind a random layout shows for variant v: plain walls look placed, so they become double-parked vans (or a
// wedding when the other variant is already the van); murals need a long straight; short edges take late reveals.
function poolKind(c: Candidate, e: RoadEdge, v: number): BlockerKind {
  const k = c.kinds[v];
  if (e.length < SHORT) return LATE.includes(k) ? k : v === 0 ? 'van' : 'wedding';
  if (k === 'wall') return c.kinds.includes('van') ? 'wedding' : 'van';
  if (k === 'mural' && !muralFits(c, e)) return 'pit';
  return k;
}

// Set pieces are built the first time a layout uses them, at that layout's spot, and kept for later layouts.
// reroll only flips visibility, colliders and edge fields once a piece exists.
export function createTraps(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph): Traps {
  const traps = (graph.map.traps as Candidate[]).map((c) => {
    const edge = graph.edges[c.edge];
    return { c, edge, t: blockerT(graph, c, edge), built: new Map<BlockerKind, { t: number; piece: SetPiece }>() };
  });

  function dispose(p: SetPiece) {
    scene.remove(p.mesh);
    p.mesh.traverse((o) => {
      if (o instanceof THREE.Mesh) o.geometry.dispose();
    });
    world.removeCollider(p.collider, false);
  }

  function piece(i: number, kind: BlockerKind, t: number): SetPiece {
    const { edge, built } = traps[i];
    const have = built.get(kind);
    if (have && have.t === t) return have.piece;
    if (have) dispose(have.piece);
    const p = kind === 'mural' ? buildMural(scene, world, graph, edge, t) : buildPiece(scene, world, graph, edge, t, kind);
    built.set(kind, { t, piece: p });
    return p;
  }
  // Variant index per candidate (-1 = open street).
  function pick(seed: number): number[] {
    if (seed === FTUE_SEED) return traps.map((t) => (t.c.ftue ? 0 : -1));
    const rand = mulberry32(seed);
    const order = traps.map((_, i) => i);
    for (let i = order.length - 1; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
      [order[i], order[j]] = [order[j], order[i]];
    }
    const chosen = traps.map(() => -1);
    const fake = new Set<number>();
    for (const i of order) {
      if (fake.size >= graph.map.trapCount) break;
      fake.add(traps[i].edge.id);
      if (layoutOk(graph, fake)) chosen[i] = rand() < SECOND_KIND ? 1 : 0;
      else fake.delete(traps[i].edge.id);
    }
    return chosen;
  }

  return {
    reroll(seed) {
      const ftue = seed === FTUE_SEED;
      pick(seed).forEach((v, i) => {
        const { c, edge, built } = traps[i];
        let active: SetPiece | null = null;
        edge.fake = v >= 0;
        edge.blocker = null;
        edge.blockerT = 0.5;
        if (v >= 0) {
          // The FTUE layout keeps its authored spot and kind.
          edge.blocker = ftue ? c.kinds[v] : poolKind(c, edge, v);
          edge.blockerT = ftue ? c.t : traps[i].t;
          active = piece(i, edge.blocker, edge.blockerT);
        }
        const at = graph.sample(edge.id, edge.blockerT);
        edge.blockerX = at.x;
        edge.blockerZ = at.z;
        for (const { piece: p } of built.values()) {
          p.mesh.visible = p === active;
          p.collider.setEnabled(p === active);
        }
      });
      graph.refresh();
    },
  };
}
