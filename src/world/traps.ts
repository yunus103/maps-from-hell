import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import type { BlockerKind, RoadEdge, RoadGraph, Traps } from '../game/types';
import { textureSoon } from '../bootAssets';
import { MeshBuilder } from '../meshBuilder';
import { lightHooks, PRESETS } from '../lighting';
import { worldMaterial } from '../palette';
import { staticCastersChanged } from '../shadowCache';
import { buildPiece, type SetPiece } from './blockers';
import { MAP_DIR, MAP_ID } from './mapSelect';
import { FTUE_SEED, setback as mouth, type WorldGraph } from './roadGraph';
import spotsJson from './muralSpots.json?raw';

// The painted street (Wile E. Coyote): a wall across the street carrying the real view of that same street beyond
// it. Murals stand only at authored spots (muralSpots.json, kept out of city.json because the map export rewrites
// that), each with its own render by the game itself (tools/map/render_mural.py ->
// public/map/<map>/murals/<id>.webp; run it again when the map changes): exact from the chase camera of a car
// approaching in its lane 14 m before the wall, one render per direction side by side. The render spans building line
// to building line, so the painted curbs land on the real ones, and its sky is cut out: the wall's top edge is the
// painted rooflines against the game's sky. It holds the light of the street by day with the haze beyond the wall, so
// the paint is unlit here and only follows the time of day (tint). GAIN: the light that the image's white stands for.
// MURAL.h must match H in the render script.
const MURAL = { h: 12, d: 0.3 };
const GAIN = 1.3;
const PIER = { w: 0.45, h: 4.6 };
const SPOT_SNAP = 3; // m: a spot sits on the street whose centreline passes this close

type Spot = { id: string; x: number; z: number };
const SPOTS: Spot[] = (JSON.parse(spotsJson) as Record<string, Spot[]>)[MAP_ID] ?? [];

// Light on an upward white surface (sun + sky fill, per channel): the render's daylight is 1.
const sky = new THREE.Color();
const lightOn = (p: typeof PRESETS.day, sunY: number, out: THREE.Color) =>
  out.set(p.sunColor).multiplyScalar(p.sunIntensity * Math.max(sunY, 0)).add(sky.set(p.hemiSky).multiplyScalar(p.hemiIntensity));
const DAYLIGHT = lightOn(PRESETS.day, Math.sin((PRESETS.day.sunElevation * Math.PI) / 180), new THREE.Color());
const tint = new THREE.Color(GAIN, GAIN, GAIN);
const muralMats = new Map<string, THREE.MeshBasicMaterial>();
lightHooks.push((p, sunDir) => {
  lightOn(p, sunDir.y, tint);
  tint.setRGB((GAIN * tint.r) / DAYLIGHT.r, (GAIN * tint.g) / DAYLIGHT.g, (GAIN * tint.b) / DAYLIGHT.b);
  for (const m of muralMats.values()) m.color.copy(tint);
});

function muralMaterial(id: string) {
  let mat = muralMats.get(id);
  if (mat) return mat;
  const tex = textureSoon(`${import.meta.env.BASE_URL}${MAP_DIR}murals/${id}.webp`, 'transparent'); // the alpha test drops it
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  // The render has no tone mapping: the game's is the only one applied.
  mat = new THREE.MeshBasicMaterial({ map: tex, color: tint, alphaTest: 0.5 });
  muralMats.set(id, mat);
  return mat;
}

function buildMural(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph, e: RoadEdge, t: number, id: string): SetPiece {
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

  // One quad per face, each showing its own half of the image: the left half is what a car driving along +z (a->b)
  // sees, the right half the other way. The viewer's right is -x on the -z face and +x on the +z face.
  const pos: number[] = [];
  const uv: number[] = [];
  const idx: number[] = [];
  for (const s of [-1, 1]) {
    const z = s * d;
    const base = pos.length / 3;
    const [u0, u1] = s < 0 ? [0.5, 0] : [0.5, 1]; // u at x = -half and at x = +half
    pos.push(-half, 0, z, half, 0, z, half, h, z, -half, h, z);
    uv.push(u0, 1, u1, 1, u1, 0, u0, 0); // v runs down the picture (bootAssets.ts)
    if (s > 0) idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
    else idx.push(base, base + 2, base + 1, base, base + 3, base + 2);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.applyMatrix4(frame);
  g.computeVertexNormals();
  const paint = new THREE.Mesh(g, muralMaterial(id));
  paint.castShadow = true;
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

// Optional placement hints the map may add to a candidate; `mural` = the authored spot's id (t is the spot's).
type Candidate = WorldGraph['map']['traps'][number] & { tMin?: number; tMax?: number; mural?: string };

// Edges shorter than this get their blocker in the middle and only kinds that stay hidden until close.
const SHORT = 55;
const LATE: BlockerKind[] = ['wedding', 'van'];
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
// wedding when the other variant is already the van); a mural only stands at its authored spot, so the map's own
// mural kinds dig a pit; short edges take late reveals.
function poolKind(c: Candidate, e: RoadEdge, v: number): BlockerKind {
  if (c.mural) return 'mural';
  const k = c.kinds[v];
  if (e.length < SHORT) return LATE.includes(k) ? k : v === 0 ? 'van' : 'wedding';
  if (k === 'wall') return c.kinds.includes('van') ? 'wedding' : 'van';
  if (k === 'mural') return 'pit';
  return k;
}

// Nearest centreline point of edge e to (x, z): arc fraction and distance.
function nearestOn(e: RoadEdge, x: number, z: number) {
  let best = { t: 0, d: Infinity };
  for (let i = 1; i < e.pts.length; i++) {
    const p = e.pts[i - 1];
    const q = e.pts[i];
    const dx = q[0] - p[0];
    const dz = q[2] - p[2];
    const l2 = dx * dx + dz * dz;
    const u = l2 > 0 ? clamp(((x - p[0]) * dx + (z - p[2]) * dz) / l2, 0, 1) : 0;
    const d = Math.hypot(p[0] + dx * u - x, p[2] + dz * u - z);
    if (d < best.d) best = { t: (e.cum[i - 1] + u * (e.cum[i] - e.cum[i - 1])) / e.length, d };
  }
  return best;
}

// The map's candidates with the authored mural spots merged in: a spot takes over its street's candidate (or adds
// one) and always shows its mural there. Written back to the map so parked cars, carts and bus stops keep clear.
function withMurals(graph: WorldGraph): Candidate[] {
  const list = [...(graph.map.traps as Candidate[])];
  for (const sp of SPOTS) {
    let hit: { e: RoadEdge; t: number; d: number } | null = null;
    for (const e of graph.edges) {
      const n = nearestOn(e, sp.x, sp.z);
      if (n.d <= SPOT_SNAP && (!hit || n.d < hit.d)) hit = { e, ...n };
    }
    const i = hit ? list.findIndex((c) => c.edge === hit.e.id) : -1;
    if (!hit || list[i]?.ftue) {
      console.warn(`[traps] mural spot ${sp.id}: ${hit ? 'on an FTUE street' : 'no street there (map changed?)'}`);
      continue;
    }
    const c: Candidate = { edge: hit.e.id, t: hit.t, kinds: ['mural', 'mural'], mural: sp.id };
    if (i >= 0) list[i] = c;
    else list.push(c);
  }
  graph.map.traps = list;
  return list;
}

// Set pieces are built the first time a layout uses them, at that layout's spot, and kept for later layouts.
// reroll only flips visibility, colliders and edge fields once a piece exists. The new ones
// near where a drive starts are built at once, the others one by one, nearest first.
const SOON = 60; // m: seconds of driving, for the frames the others take
const IN_SIGHT = 150; // m
const EVERY = 3; // frames
export function createTraps(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph): Traps {
  // Never shown: the shader warm-up compiles the murals' program with it. The first real one is built as a drive starts.
  const blank = new THREE.DataTexture(new Uint8Array(4), 1, 1);
  blank.colorSpace = THREE.SRGBColorSpace;
  blank.needsUpdate = true;
  const warm = new THREE.Mesh(new THREE.PlaneGeometry(0.01, 0.01), new THREE.MeshBasicMaterial({ map: blank, alphaTest: 0.5 }));
  warm.visible = false;
  warm.castShadow = true;
  warm.name = 'trap-warm';
  scene.add(warm);

  const traps = withMurals(graph).map((c) => {
    const edge = graph.edges[c.edge];
    return { c, edge, t: c.mural ? c.t : blockerT(graph, c, edge), built: new Map<BlockerKind, { t: number; piece: SetPiece }>() };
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
    const p = kind === 'mural' && traps[i].c.mural ? buildMural(scene, world, graph, edge, t, traps[i].c.mural) : buildPiece(scene, world, graph, edge, t, kind);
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

  // Dev console: __mural.list() names the spots; __mural.force(id, 'ab' | 'ba') puts that spot's wall up now (the rest
  // of the layout stays) and returns the car pose, in its lane, from which the chase camera sees that face 14 m out.
  if (import.meta.env.DEV) {
    const api = {
      list: () => traps.filter((tr) => tr.c.mural).map((tr) => ({ id: tr.c.mural, edge: tr.edge.id, t: +tr.t.toFixed(3), street: graph.map.edges[tr.edge.id]?.name })),
      force(id: string, face: 'ab' | 'ba' = 'ab', carBack = 8.1) {
        const i = traps.findIndex((tr) => tr.c.mural === id);
        if (i < 0) return null;
        const { edge, t } = traps[i];
        const p = piece(i, 'mural', t);
        p.mesh.visible = true;
        p.collider.setEnabled(true);
        const at = graph.sample(edge.id, t);
        Object.assign(edge, { fake: true, blocker: 'mural', blockerT: t, blockerX: at.x, blockerZ: at.z });
        graph.refresh();
        const s = face === 'ab' ? 1 : -1; // travel along +dir (a->b) or against it
        const lat = edge.oneWay ? 0 : edge.width / 4; // the right-hand lane, as the render
        const [dx, dz] = [at.dirX * s, at.dirZ * s];
        return { x: at.x - dx * carBack - dz * lat, z: at.z - dz * carBack + dx * lat, heading: Math.atan2(dx, dz) };
      },
    };
    (window as unknown as { __mural: typeof api }).__mural = api;
  }

  let turn = 0;
  let missing: { d: number; build: () => void }[] = [];
  const extent = new THREE.Box3();
  const building = () => missing.length > 0 && missing[0].d < IN_SIGHT;
  return {
    building,
    reroll(seed) {
      const mine = ++turn;
      missing = [];
      const ftue = seed === FTUE_SEED;
      pick(seed).forEach((v, i) => {
        const { c, edge, built } = traps[i];
        edge.fake = v >= 0;
        edge.blocker = null;
        edge.blockerT = 0.5;
        if (v >= 0) {
          // The FTUE layout keeps its authored spot and kind.
          edge.blocker = ftue ? c.kinds[v] : poolKind(c, edge, v);
          edge.blockerT = ftue ? c.t : traps[i].t;
        }
        const at = graph.sample(edge.id, edge.blockerT);
        edge.blockerX = at.x;
        edge.blockerZ = at.z;
        const kind = edge.blocker, t = edge.blockerT;
        const show = (active: SetPiece | null) => {
          for (const { piece: p } of built.values()) {
            if (p.mesh.visible !== (p === active)) staticCastersChanged(scene, extent.setFromObject(p.mesh));
            p.mesh.visible = p === active;
            p.collider.setEnabled(p === active);
          }
        };
        const have = kind && built.get(kind);
        show(have && have.t === t ? have.piece : null);
        if (!kind || have?.t === t) return;
        const d = Math.min(...[graph.map.spawn, graph.map.ftue.spawn].map((s) => Math.hypot(s.x - at.x, s.z - at.z)));
        const build = () => show(piece(i, kind, t));
        if (d < SOON) build();
        else missing.push({ d, build });
      });
      graph.refresh();
      missing.sort((a, b) => a.d - b.d);
      let frame = 0;
      const next = () => {
        if (mine !== turn) return;
        if (frame++ % EVERY === 0 || building()) missing.shift()?.build();
        if (missing.length) requestAnimationFrame(next);
      };
      next();
    },
  };
}
