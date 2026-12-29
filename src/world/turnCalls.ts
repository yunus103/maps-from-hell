import type { EdgeId, NodeId, RoadGraph, Turn } from '../game/types';
import { hyp } from '../hyp';

// Left, right or straight on? Never from the angle alone: every exit is named against the others at the same junction,
// the way somebody in the passenger seat would.

const SEEN = 10; // m past the junction disc: a street is judged by where it seems to lead, not by its first metres
const DEG = 180 / Math.PI;
const AHEAD = 25; // °: up to here a street simply goes on
const BEND_MAX = 60; // °: beyond this nobody says "straight on"
const SIDE = 40; // °: a clear left or right
const SHARED_WORD = 2; // price of one word for two streets, in units of a badly fitting word
const FORK = 1.2; // price of "straight on" where the road splits evenly to both sides
const EVEN = 15; // °
const FORK_MAX = 110; // ° between the two arms of a fork
const MAIN_WIDER = 3; // m: the street you are on, this much wider than the other arm, just goes on round the bend
const MAIN_TURN = 0.5; // price of calling that "left" or "right"

type Call = Exclude<Turn, 'uturn'>;
const WORDS: Call[] = ['left', 'straight', 'right'];

export interface Arm {
  angle: number; // ° from straight on, left +
  turn: Call;
}

export interface TurnCalls {
  arm(n: NodeId, ein: EdgeId, x: EdgeId): Arm;
  // Could somebody told to take x end up in y, going by the word alone?
  alike(n: NodeId, ein: EdgeId, x: EdgeId, y: EdgeId): boolean;
  // "Straight on" into x is not the obvious thing to do, so it has to be said.
  unsure(n: NodeId, ein: EdgeId, x: EdgeId): boolean;
}

// How badly `word` fits a street at angle a.
function misfit(word: Call, a: number): number {
  if (word === 'straight') {
    const off = Math.abs(a);
    return off <= AHEAD ? 0 : off <= BEND_MAX ? (off - AHEAD) / 20 : 2.2 + (off - BEND_MAX) / 10;
  }
  const side = word === 'left' ? a : -a;
  return side >= SIDE ? 0 : side >= 12 ? (SIDE - side) / 25 : 4;
}

export function createTurnCalls(graph: Pick<RoadGraph, 'nodes' | 'edges' | 'sample'>, nameOf: (e: EdgeId) => string | undefined): TurnCalls {
  const made = new Map<number, Map<EdgeId, Arm>>();

  function heading(e: EdgeId, n: NodeId): [number, number] {
    const ed = graph.edges[e];
    const nd = graph.nodes[n];
    const s = Math.min(nd.radius + SEEN, ed.length / 2) / ed.length;
    const p = graph.sample(e, ed.a === n ? s : 1 - s);
    const l = hyp(p.x - nd.x, p.z - nd.z) || 1;
    return [(p.x - nd.x) / l, (p.z - nd.z) / l];
  }

  // The set of words that fits all exits together best. At most four streets leave a junction on these maps: 3^4 tries.
  function name(n: NodeId, ein: EdgeId): Map<EdgeId, Arm> {
    const [ix, iz] = heading(ein, n);
    const arms = graph.nodes[n].edges
      .filter((x) => x !== ein)
      .map((x) => {
        const [ox, oz] = heading(x, n);
        // Left is +X when facing +Z; arriving along ein is the reverse of leaving along it.
        return { x, angle: Math.atan2(-iz * ox + ix * oz, -ix * ox - iz * oz) * DEG };
      })
      .sort((p, q) => q.angle - p.angle);
    const main = (x: EdgeId, than: EdgeId) =>
      nameOf(x) !== undefined && nameOf(x) === nameOf(ein) && graph.edges[x].width >= graph.edges[than].width + MAIN_WIDER;
    const words: Call[] = arms.map(() => 'left');
    let best: Call[] = [];
    let bestCost = Infinity;
    const price = () => {
      let sum = 0;
      arms.forEach((p, i) => {
        sum += misfit(words[i], p.angle);
        arms.forEach((q, j) => {
          if (i < j && words[i] === words[j]) sum += SHARED_WORD;
          if (i === j) return;
          const [a, b] = [Math.abs(p.angle), Math.abs(q.angle)];
          const split = p.angle * q.angle < 0 && Math.min(a, b) > 12 && Math.abs(a - b) < EVEN && a + b < FORK_MAX;
          if (words[i] !== 'straight') sum += split && main(p.x, q.x) ? MAIN_TURN : 0;
          else {
            if (a > b) sum += (a - b) / 15; // another street is more straight on than this one
            if (split && !main(p.x, q.x)) sum += FORK;
          }
        });
      });
      return sum;
    };
    const place = (i: number, from: number) => {
      if (i === arms.length) {
        const cost = price();
        if (cost < bestCost) [best, bestCost] = [[...words], cost];
        return;
      }
      // From left to right the words can only move from left to right too.
      for (let w = from; w < WORDS.length; w++) {
        words[i] = WORDS[w];
        place(i + 1, w);
      }
    };
    place(0, 0);
    return new Map(arms.map((p, i) => [p.x, { angle: p.angle, turn: best[i] }]));
  }

  function arms(n: NodeId, ein: EdgeId): Map<EdgeId, Arm> {
    const key = ein * 2 + (graph.edges[ein].b === n ? 1 : 0);
    let m = made.get(key);
    if (!m) made.set(key, (m = name(n, ein)));
    return m;
  }

  return {
    arm: (n, ein, x) => arms(n, ein).get(x) ?? { angle: 180, turn: 'straight' },
    alike(n, ein, x, y) {
      const [p, q] = [arms(n, ein).get(x), arms(n, ein).get(y)];
      if (!p || !q || x === y) return x === y;
      return p.turn === q.turn || (p.turn !== 'straight' && (p.turn === 'left' ? q.angle : -q.angle) >= SIDE);
    },
    unsure(n, ein, x) {
      const m = arms(n, ein);
      const p = m.get(x);
      if (!p || p.turn !== 'straight') return false;
      const off = Math.abs(p.angle);
      return [...m].some(([y, q]) => y !== x && Math.abs(q.angle) < Math.min(SIDE, off + EVEN));
    },
  };
}
