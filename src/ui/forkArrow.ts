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

const point = (deg: number, r: number): [number, number] => {
  const a = (deg * Math.PI) / 180;
  return [CX - Math.sin(a) * r, CY - Math.cos(a) * r];
};
const xy = (p: [number, number]) => p.map((v) => v.toFixed(1)).join(' ');

function wayPath(deg: number): { line: string; head: string } {
  const neck = point(deg, WAY - HEAD * 0.7);
  const tip = point(deg, WAY + 4);
  const a = (deg * Math.PI) / 180;
  const across: [number, number] = [Math.cos(a), -Math.sin(a)];
  const wing = (k: number): [number, number] => {
    const b = point(deg, WAY - HEAD);
    return [b[0] + across[0] * k, b[1] + across[1] * k];
  };
  return {
    line: `M${CX} 98L${CX} ${CY + CORNER}Q${CX} ${CY} ${xy(point(deg, CORNER * 0.6))}L${xy(neck)}`,
    head: `M${xy(tip)}L${xy(wing(HEAD))}L${xy(wing(-HEAD))}Z`,
  };
}

// Turning round where the car is: up on the right, over, and back down on the left.
const BACK = { line: 'M69 90L69 42A19 19 0 0 0 31 42L31 58', head: 'M31 84L14 57L48 57Z' };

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
    const arms = fork === 'uturn' ? [] : fork.arms.map((a) => {
      const gap = a - fork.way;
      return Math.abs(gap) < APART ? fork.way + Math.sign(gap || 1) * APART : a;
    });
    roads.setAttribute('d', arms.map((a) => `M${CX} ${CY}L${xy(point(a, ROAD))}`).join(''));
    const way = fork === 'uturn' ? BACK : wayPath(fork.way);
    for (const p of [edge, line]) p.setAttribute('d', way.line);
    for (const p of [headEdge, head]) p.setAttribute('d', way.head);
    return true;
  };
}

// As on a street plate that is too small: "Hasırcı Veli Sok."
const SHORT: Record<string, string> = { Caddesi: 'Cad.', Sokağı: 'Sok.', Bulvarı: 'Bul.', Meydanı: 'Mey.', Yokuşu: 'Yok.' };
export const plateName = (name: string): string => name.replace(/\S+$/, (w) => SHORT[w] ?? w);
