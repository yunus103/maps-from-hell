import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import type { RoadEdge, RoadGraph, Traps } from '../game/types';
import { MeshBuilder } from '../meshBuilder';
import { worldMaterial } from '../palette';
import { buildPiece, type SetPiece } from './blockers';
import { FTUE_SEED, type WorldGraph } from './roadGraph';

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

// All candidate set pieces are built once here; reroll only flips visibility, colliders and edge fields.
export function createTraps(scene: THREE.Scene, world: RAPIER.World, graph: WorldGraph): Traps {
  const traps = graph.map.traps.map((c) => {
    const edge = graph.edges[c.edge];
    const pieces: SetPiece[] = c.kinds.map((k) =>
      k === 'mural' ? buildMural(scene, world, graph, edge, c.t) : buildPiece(scene, world, graph, edge, c.t, k),
    );
    return { c, edge, pieces };
  });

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
      pick(seed).forEach((v, i) => {
        const { c, edge, pieces } = traps[i];
        edge.fake = v >= 0;
        edge.blocker = v >= 0 ? c.kinds[v] : null;
        edge.blockerT = v >= 0 ? c.t : 0.5;
        const at = graph.sample(edge.id, edge.blockerT);
        edge.blockerX = at.x;
        edge.blockerZ = at.z;
        pieces.forEach((p, k) => {
          p.mesh.visible = k === v;
          p.collider.setEnabled(k === v);
        });
      });
      graph.refresh();
    },
  };
}
