import './nav.css';
import type { NavFork } from '../game/types';

// The junction ahead on YOLDAŞ's phone, drawn as it really is: her street as a thick arrow, the others as thin roads.
// Two streets on the left look different here although both are "left" in words.

const SVG = 'http://www.w3.org/2000/svg';
const [CX, CY] = [50, 58]; // the junction, in a 100 × 100 box; the car comes from below
const ROAD = 44; // length of the thin roads
const WAY = 42; // and of her arrow, up to its tip
const CORNER = 17; // where her arrow starts to bend
const HEAD = 17;
const APART = 30; // °: arms closer than this are drawn this far apart

// A turn back on yourself: a corner instead of a curve, and the way out runs down and aside. The U-turn arrow is the
// opposite of both: a round arch with its head straight below.
const SHARP = 108; // ° from here on
const [SHARP_MIN, SHARP_MAX] = [122, 131]; // ° drawn: steeper and the head would sit on the stem
const SHARP_ASIDE = 21; // the stem steps aside to make room for the way out
const SHARP_Y = 34;
const SHARP_WAY = 60;
const SHARP_ROAD = 30;

type Point = [number, number];
const point = (deg: number, r: number, [x, y]: Point = [CX, CY]): Point => {
  const a = (deg * Math.PI) / 180;
  return [x - Math.sin(a) * r, y - Math.cos(a) * r];
};
const xy = (p: Point) => p.map((v) => v.toFixed(1)).join(' ');

interface Drawing { at: Point; way: number; road: number; line: string; head: string }

function headPath(deg: number, length: number, at: Point): string {
  const a = (deg * Math.PI) / 180;
  const b = point(deg, length - HEAD, at);
  const wing = (k: number): Point => [b[0] + Math.cos(a) * k, b[1] - Math.sin(a) * k];
  return `M${xy(point(deg, length + 4, at))}L${xy(wing(HEAD))}L${xy(wing(-HEAD))}Z`;
}

function wayPath(deg: number): Drawing {
  if (Math.abs(deg) >= SHARP) {
    const side = Math.sign(deg);
    const way = side * Math.min(SHARP_MAX, Math.max(SHARP_MIN, Math.abs(deg)));
    const at: Point = [CX + side * SHARP_ASIDE, SHARP_Y];
    return { at, way, road: SHARP_ROAD, line: `M${at[0]} 98L${xy(at)}L${xy(point(way, SHARP_WAY - HEAD * 0.7, at))}`, head: headPath(way, SHARP_WAY, at) };
  }
  return {
    at: [CX, CY], way: deg, road: ROAD,
    line: `M${CX} 98L${CX} ${CY + CORNER}Q${CX} ${CY} ${xy(point(deg, CORNER * 0.6))}L${xy(point(deg, WAY - HEAD * 0.7))}`,
    head: headPath(deg, WAY, [CX, CY]),
  };
}

// Turning round where the car is: up on the right, over, and back down on the left.
const BACK = { line: 'M69 90L69 42A19 19 0 0 0 31 42L31 58', head: 'M31 84L14 57L48 57Z' };

export function drawing(fork: NavFork | 'uturn'): { roads: string; line: string; head: string } {
  if (fork === 'uturn') return { roads: '', ...BACK };
  const { at, way, road, line, head } = wayPath(fork.way);
  const arms = fork.arms.map((a) => (Math.abs(a - way) < APART ? way + (Math.sign(a - fork.way) || 1) * APART : a));
  return { roads: arms.map((a) => `M${xy(at)}L${xy(point(a, road, at))}`).join(''), line, head };
}

export function createForkArrow(parent: HTMLElement) {
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 100 100');
  svg.classList.add('fork-arrow');
  parent.append(svg);
  const path = (cls: string) => {
    const p = document.createElementNS(SVG, 'path');
    p.setAttribute('class', cls);
    svg.append(p);
    return p;
  };
  const [roads, edge, headEdge, line, head] = ['fork-roads', 'fork-edge', 'fork-edge fork-head', 'fork-way', 'fork-way fork-head'].map(path);
  let shown: NavFork | 'uturn' | null = null;

  // True while a drawing of its own stands in for the plain arrow icon.
  return (fork: NavFork | 'uturn' | null): boolean => {
    if (fork === shown) return fork !== null;
    shown = fork;
    parent.classList.toggle('forked', fork !== null);
    if (!fork) return false;
    const { roads: side, ...way } = drawing(fork);
    roads.setAttribute('d', side);
    for (const p of [edge, line]) p.setAttribute('d', way.line);
    for (const p of [headEdge, head]) p.setAttribute('d', way.head);
    return true;
  };
}

// As on a street plate that is too small: "Hasırcı Veli Sok."
const SHORT: Record<string, string> = { Caddesi: 'Cad.', Sokağı: 'Sok.', Bulvarı: 'Bul.', Meydanı: 'Mey.', Yokuşu: 'Yok.' };
export const plateName = (name: string): string => name.replace(/\S+$/, (w) => SHORT[w] ?? w);
