import type * as THREE from 'three';
import type RAPIER from '@dimforge/rapier3d-compat';
import type { RoadEdge, RoadGraph, Traps } from '../game/types';
import { buildPiece, type SetPiece } from './blockers';
import { FTUE_SEED, type WorldGraph } from './roadGraph';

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
    const pieces: SetPiece[] = c.kinds.map((k) => buildPiece(scene, world, graph, edge, c.t, k));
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
