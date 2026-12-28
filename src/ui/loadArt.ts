// The small drawing in the order strip that shows what became of the load (GDD §2.0.9), inline SVG. show() builds one
// per order; update() writes an attribute only when its rounded value changed, CSS animates the rest.
import { tx } from '../game/lang';
import type { LoadSoul, LoadState } from '../game/types';

const NS = 'http://www.w3.org/2000/svg';
const H = 48;
const WIDE = new Set<LoadSoul>(['eggs', 'cake', 'tiers', 'glasses', 'melon']); // the rest are square-ish
const INK = '#26221f';

type Attrs = Record<string, string | number>;
type Draw = (load: LoadState) => void;

function node(tag: string, attrs: Attrs, parent: Element, text?: string): SVGElement {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  if (text !== undefined) n.textContent = text;
  parent.append(n);
  return n;
}
const path = (d: string, fill: string, parent: Element, more: Attrs = {}) => node('path', { d, fill, ...more }, parent);
const line = (d: string, parent: Element, more: Attrs = {}) => path(d, 'none', parent, more);
const group = (parent: Element, more: Attrs = {}) => node('g', more, parent);

const last = new WeakMap<Element, Record<string, string>>();
function set(n: Element, key: string, value: string) {
  const seen = last.get(n) ?? {};
  if (seen[key] === value) return;
  seen[key] = value;
  last.set(n, seen);
  if (key === 'text') n.textContent = value;
  else n.setAttribute(key, value);
}
const show = (n: Element, on: boolean) => set(n, 'visibility', on ? 'inherit' : 'hidden');
const steps = (v: number, n: number) => Math.round(v * n) / n;

// Cracks (or dents) that appear one by one as pieces are lost.
const damage = (marks: SVGElement[], load: LoadState) => marks.forEach((m, i) => show(m, load.total - load.left > i));

const DRAW: Record<LoadSoul, (g: SVGElement) => Draw> = {
  eggs(g) {
    path('M4 14 H80 L76 44 H8 Z', '#b9a58a', g);
    const eggs: SVGElement[] = [];
    for (let row = 0; row < 3; row++) {
      for (let i = 0; i < 10; i++) {
        eggs.push(node('ellipse', { cx: 11.5 + i * 6.8, cy: 16 + row * 9.5, rx: 3.1, ry: 4, fill: '#fff6e6', 'stroke-width': 1.1 }, g));
      }
    }
    const count = node('text', { x: 101, y: 33, class: 'la-num' }, g);
    // Broken ones in a scattered order, so the tray thins out all over.
    const order = eggs.map((_, i) => (i * 7) % 30);
    return (load) => {
      const broken = load.total - load.left;
      order.forEach((e, i) => {
        set(eggs[e], 'fill', i < broken ? '#ffc93c' : '#fff6e6');
        set(eggs[e], 'ry', i < broken ? '1.7' : '4');
      });
      set(count, 'text', String(load.left));
    };
  },

  glasses(g) {
    path('M4 40 H116 L112 45 H8 Z', '#c8843a', g);
    const cups = Array.from({ length: 6 }, (_, i) => {
      const x = 17 + i * 17.2;
      const whole = group(g);
      path(`M${x - 6} 12 Q${x - 3} 24 ${x - 5.5} 32 Q${x} 42 ${x + 5.5} 32 Q${x + 3} 24 ${x + 6} 12 Z`, '#c1440e', whole);
      line(`M${x - 6} 12 H${x + 6}`, whole);
      const broken = group(g);
      path(`M${x - 6} 39 L${x - 4} 29 L${x - 1} 35 L${x + 2} 27 L${x + 6} 39 Z`, '#bfd7e0', broken);
      return { whole, broken };
    });
    const order = [4, 1, 5, 2, 0, 3];
    return (load) => order.forEach((c, i) => {
      const lost = i < load.total - load.left;
      show(cups[c].whole, !lost);
      show(cups[c].broken, lost);
    });
  },

  vase(g) {
    for (const [x, y, c] of [[28, 9, '#d4456b'], [40, 6, '#ffc93c'], [51, 10, '#d4456b']] as const) {
      line(`M39 24 L${x} ${y}`, g, { stroke: '#4f8a4c' });
      node('circle', { cx: x, cy: y, r: 5, fill: c }, g);
    }
    path('M31 20 H48 L46 26 Q56 34 47 45 H32 Q23 34 33 26 Z', '#bfe0ea', g);
    const cracks = ['M34 27 L38 32 L35 37', 'M46 28 L42 33 L46 38', 'M38 45 L40 38 L37 35', 'M28 36 L33 38 L32 43'].map((d) => line(d, g, { 'stroke-width': 1.6 }));
    return (load) => damage(cracks, load);
  },

  phone(g) {
    node('rect', { x: 26, y: 3, width: 26, height: 42, rx: 5, fill: '#3b3732' }, g);
    node('rect', { x: 29, y: 8, width: 20, height: 31, rx: 1.5, fill: '#8fd6cd', 'stroke-width': 1 }, g);
    const cracks = ['M49 12 L41 18 L44 25', 'M29 34 L36 29 L34 22', 'M41 18 L33 13 M36 29 L43 36', 'M44 25 L49 27 M36 29 L29 26'].map((d) => line(d, g, { stroke: '#fff', 'stroke-width': 1.5 }));
    return (load) => damage(cracks, load);
  },

  tv(g) {
    node('rect', { x: 7, y: 5, width: 64, height: 35, rx: 3, fill: '#3b3732' }, g);
    line('M29 44 H49 M39 40 V44', g);
    const off = node('rect', { x: 11, y: 9, width: 56, height: 27, fill: '#5b6b75', 'stroke-width': 1 }, g);
    const match = group(g);
    node('rect', { x: 11, y: 9, width: 56, height: 27, fill: '#5da35a', 'stroke-width': 1 }, match);
    line('M39 9 V36 M11 16 H17 V29 H11 M67 16 H61 V29 H67', match, { stroke: '#fff', 'stroke-width': 1.2 });
    node('circle', { cx: 39, cy: 22, r: 2.6, fill: '#fff', 'stroke-width': 1, class: 'la-ball' }, match);
    const cracks = ['M67 12 L55 19 L58 29', 'M11 31 L22 25 L20 14', 'M55 19 L44 15 M22 25 L31 34', 'M58 29 L48 34'].map((d) => line(d, g, { stroke: '#fff', 'stroke-width': 1.6 }));
    return (load) => {
      show(match, load.on);
      show(off, !load.on);
      damage(cracks, load);
    };
  },

  box(g) {
    path('M10 13 L39 5 L68 13 V38 L39 46 L10 38 Z', '#d9ab70', g);
    line('M10 13 L39 21 L68 13 M39 21 V46', g);
    const dents = ['M10 13 L18 17 L15 24 L10 22 Z', 'M68 38 L58 41 L60 31 L68 29 Z', 'M39 46 L31 44 L36 36 L44 38 Z', 'M54 9 L46 13 L56 17 L63 12 Z'].map((d) => path(d, '#8a5f3c', g, { 'stroke-width': 1.4 }));
    return (load) => damage(dents, load);
  },

  parrot(g) {
    line('M39 1 V5', g);
    path('M16 45 V22 Q16 5 39 5 Q62 5 62 22 V45 Z', '#fff6e6', g);
    line('M20 37 H58', g, { stroke: '#8a5f3c', 'stroke-width': 3 });
    const bird = group(g, { class: 'la-bird' });
    const tail = [0, 1, 2, 3].map((i) => path(`M${33 + i * 3} 33 L${29 + i * 4} 44 L${35 + i * 3} 43 Z`, ['#d4456b', '#ffc93c', '#4f8a4c', '#3f7fb5'][i], bird, { 'stroke-width': 1 }));
    path('M29 25 Q29 11 40 11 Q50 11 50 23 Q50 36 39 36 Q29 36 29 25 Z', '#4f9a4c', bird);
    path('M48 15 Q57 16 53 24 Q50 22 47 22 Z', '#ffc93c', bird);
    node('circle', { cx: 43.5, cy: 17.5, r: 2.4, fill: '#fff', 'stroke-width': 1.4 }, bird);
    node('circle', { cx: 44, cy: 17.5, r: 0.9, fill: INK, stroke: 'none' }, bird);
    path('M31 23 Q37 21 40 28 Q35 33 31 30 Z', '#3f7fb5', bird, { 'stroke-width': 1.4 });
    line('M25 9 V44 M53 9 V44', g, { 'stroke-width': 1.2, opacity: 0.55 });
    return (load) => tail.forEach((f, i) => show(f, i < load.left - 1));
  },

  fish(g) {
    path('M33 3 L45 3 L43 9 Q60 14 58 32 Q56 46 39 46 Q22 46 20 32 Q18 14 35 9 Z', '#eef8fb', g);
    const clip = node('clipPath', { id: 'la-bag' }, g);
    node('path', { d: 'M35 9 H43 Q60 14 58 32 Q56 46 39 46 Q22 46 20 32 Q18 14 35 9 Z' }, clip);
    const inside = group(g, { 'clip-path': 'url(#la-bag)' });
    const water = group(inside, { class: 'la-move' });
    node('rect', { x: -10, y: 0, width: 100, height: 70, fill: '#7fc8f0', 'stroke-width': 1.4 }, water);
    const swim = group(inside, { class: 'la-move' });
    const fish = group(swim, { class: 'la-swim' });
    path('M31 0 Q38 -7 46 0 Q38 7 31 0 Z M32 0 L26 -4 V4 Z', '#f08a3c', fish, { 'stroke-width': 1.4 });
    node('circle', { cx: 42, cy: -1, r: 0.9, fill: INK, stroke: 'none' }, fish);
    return (load) => {
      const top = 14 + (load.total - load.left) * 5;
      set(water, 'transform', `translate(0 ${top}) rotate(${steps(load.lean * -24, 0.5)} 39 0)`);
      set(swim, 'transform', `translate(${steps(load.lean * 6, 1)} ${Math.min(39, top + 9)})`);
    };
  },

  cat(g) {
    const head = group(g);
    const face = path('M17 6 L28 13 Q39 9 50 13 L61 6 L62 27 Q59 45 39 45 Q19 45 16 27 Z', '#d9ab70', head);
    line('M35 13 V18 M39 12 V19 M43 13 V18', head, { stroke: '#8a5f3c' });
    const calm = group(head);
    line('M23 27 Q28 21 33 27 M45 27 Q50 21 55 27 M33 35 Q36 39 39 35 Q42 39 45 35', calm);
    const so = group(head);
    for (const x of [28, 50]) {
      node('ellipse', { cx: x, cy: 25, rx: 4, ry: 4.4, fill: '#fff6a8', 'stroke-width': 1.6 }, so);
      node('ellipse', { cx: x, cy: 25, rx: 1.1, ry: 3.2, fill: INK, stroke: 'none' }, so);
    }
    line('M34 36 H44', so);
    const cross = group(head);
    path('M22 21 L34 26 Q30 32 24 28 Z M56 21 L44 26 Q48 32 54 28 Z', '#ffe14d', cross, { 'stroke-width': 1.6 });
    path('M30 35 H48 L45 42 H33 Z', '#7a1f1a', cross, { 'stroke-width': 1.6 });
    path('M32 35 L34 39 L36 35 Z M42 35 L44 39 L46 35 Z', '#fff', cross, { 'stroke-width': 0.8 });
    path('M37 30 H41 L39 32.5 Z', '#d4456b', head, { 'stroke-width': 1 });
    line('M12 30 L22 32 M12 37 L22 35 M66 30 L56 32 M66 37 L56 35', head, { 'stroke-width': 1.3 });
    const claws = [0, 1, 2, 3].map((i) => line(`M${64 + i * 4} 6 L${59 + i * 4} 18`, g, { stroke: '#b83a30', 'stroke-width': 2.2 }));
    return (load) => {
      const angry = load.level >= 0.7;
      const happy = load.level <= 0.15;
      show(calm, happy);
      show(cross, angry);
      show(so, !happy && !angry);
      set(face, 'fill', angry ? '#e8826f' : '#d9ab70');
      damage(claws, load);
    };
  },

  cake(g) {
    node('ellipse', { cx: 60, cy: 43, rx: 54, ry: 4, fill: '#fff' }, g);
    const cake = group(g, { class: 'la-move' });
    path('M13 9 Q60 1 107 9 V41 H13 Z', '#f6c7d0', cake);
    path('M13 9 Q60 1 107 9 V14 Q100 20 94 14 Q86 20 79 14 Q71 20 64 14 Q56 20 49 14 Q41 20 34 14 Q26 20 20 14 Q16 17 13 14 Z', '#fff6e6', cake, { 'stroke-width': 1.4 });
    const top = node('text', { x: 60, y: 26.5, class: 'la-ice' }, cake);
    const bottom = node('text', { x: 60, y: 38, class: 'la-ice' }, cake);
    return (load) => {
      const writing = load.writing?.[load.total - load.left];
      if (writing) {
        const [a, b] = [tx({ en: writing.en[0], tr: writing.tr[0] }), tx({ en: writing.en[1], tr: writing.tr[1] })];
        set(top, 'text', a);
        set(bottom, 'text', b);
        set(top, 'y', b ? '26.5' : '33');
      }
      const lean = steps(load.lean, 12);
      set(cake, 'transform', `translate(${lean * 9} 0) rotate(${lean * 7} 60 42)`);
    };
  },

  tiers(g) {
    node('ellipse', { cx: 60, cy: 44, rx: 40, ry: 3, fill: '#fff' }, g);
    const tiers = [0, 1, 2, 3].map((i) => {
      const t = group(g, { class: 'la-move' });
      const w = 58 - i * 13;
      node('rect', { x: 60 - w / 2, y: 33 - i * 9, width: w, height: 9.5, rx: 1.5, fill: i % 2 ? '#fff6e6' : '#f6c7d0' }, t);
      line(`M${60 - w / 2 + 2} ${36.5 - i * 9} H${60 + w / 2 - 2}`, t, { stroke: '#d4456b', 'stroke-width': 1.4 });
      if (i === 3) node('path', { d: 'M56.5 6 V1.5 M63 6 V1.5', stroke: INK, 'stroke-width': 3.4 }, t);
      return t;
    });
    const fallen = [0, 1, 2].map((i) => {
      const f = group(g);
      const x = [103, 15, 112][i];
      node('rect', { x: x - 8, y: 33 + (i === 2 ? -9 : 0), width: 17, height: 9, rx: 1.5, fill: i % 2 ? '#f6c7d0' : '#fff6e6', transform: `rotate(${[24, -20, -12][i]} ${x} 38)` }, f);
      return f;
    });
    return (load) => {
      const lean = steps(load.lean, 12);
      tiers.forEach((t, i) => {
        show(t, i < load.left);
        set(t, 'transform', `translate(${steps(lean * i * 4.5, 1)} 0) rotate(${steps(lean * i * 3, 1)} 60 ${40 - i * 9})`);
      });
      damage(fallen, load);
    };
  },

  cone(g) {
    const puddle = node('ellipse', { cx: 39, cy: 45, rx: 0, ry: 2.4, fill: '#f6c7d0', 'stroke-width': 1.4 }, g);
    path('M28 23 H50 L39 46 Z', '#d9a24d', g);
    line('M32 24 L43 38 M39 23 L46 32 M46 24 L35 38 M39 23 L32 32', g, { 'stroke-width': 1, stroke: '#8a5f3c' });
    const ice = group(g, { class: 'la-move' });
    path('M26 23 Q24 14 32 13 Q31 3 40 3 Q49 4 47 13 Q54 15 52 23 Q48 28 45 23 Q42 29 39 23 Q35 28 32 23 Q29 27 26 23 Z', '#f6c7d0', ice);
    path('M32 13 Q39 17 47 13', 'none', ice, { 'stroke-width': 1.4 });
    const drops = [31, 46].map((x) => path(`M${x} 27 Q${x - 3} 32 ${x} 33 Q${x + 3} 32 ${x} 27 Z`, '#f6c7d0', g, { 'stroke-width': 1.2, class: 'la-drip' }));
    return (load) => {
      const left = steps(1 - load.level * 0.75, 20);
      set(ice, 'transform', `translate(${steps(load.level * -4, 1)} ${23 * (1 - left)}) scale(1 ${left})`);
      set(puddle, 'rx', String(steps(load.level * 26, 1)));
      drops.forEach((d) => show(d, load.level > 0.15));
    };
  },

  crate: (g) => {
    const box = hanging(g);
    path('M22 19 H56 V45 H22 Z', '#b5823f', box);
    line('M22 28 H56 M22 36 H56', box, { 'stroke-width': 1.4 });
    line('M30 19 V45 M48 19 V45', box, { stroke: '#d9702e', 'stroke-width': 3 });
    return swing(box, ['M22 19 L30 19 L22 26 Z', 'M56 45 L47 45 L56 37 Z', 'M33 38 L38 33 L43 39', 'M56 19 L50 19 L56 25 Z', 'M22 45 L28 45 L22 39 Z'].map((d) => path(d, '#6b4320', box, { 'stroke-width': 1.4 })));
  },

  machine(g) {
    const box = group(g, { class: 'la-move' });
    const body = group(box);
    node('rect', { x: 20, y: 4, width: 38, height: 41, rx: 3, fill: '#f4f1ea' }, body);
    line('M20 12 H58', body, { 'stroke-width': 1.4 });
    node('circle', { cx: 27, cy: 8, r: 1.4, fill: '#d9702e', 'stroke-width': 1 }, body);
    node('circle', { cx: 39, cy: 28, r: 12, fill: '#8fd6cd' }, body);
    const drum = group(body, { class: 'la-drum' });
    path('M39 28 m-9 0 a9 9 0 0 1 9 -9 a5 5 0 0 1 0 9 Z', '#d4456b', drum, { 'stroke-width': 1.4 });
    path('M39 28 m9 0 a9 9 0 0 1 -9 9 a5 5 0 0 1 0 -9 Z', '#ffc93c', drum, { 'stroke-width': 1.4 });
    const tilt = swing(box, ['M20 4 L29 4 L20 13 Z', 'M58 45 L49 45 L58 35 Z', 'M58 15 L52 19 L58 24', 'M20 38 L25 41 L22 45', 'M44 4 L48 9 L52 4'].map((d) => path(d, '#b9b0a2', box, { 'stroke-width': 1.4 })), 10);
    return (load) => {
      tilt(load);
      set(body, 'class', load.on ? 'la-spin' : '');
    };
  },

  printer(g) {
    const box = group(g, { class: 'la-move' });
    const papers = [0, 1, 2, 3, 4].map((i) => {
      const p = group(box);
      path(`M${25 + i * 3} ${33 + i} H${47 + i * 2} L${49 + i * 2} ${44 + i * 0.4} H${23 + i * 3} Z`, '#fff', p, { 'stroke-width': 1.3 });
      line(`M${28 + i * 3} ${37 + i} H${44 + i * 2}`, p, { 'stroke-width': 1 });
      return p;
    });
    path('M26 14 V3 H52 V14 Z', '#fff', box, { 'stroke-width': 1.6 });
    path('M13 14 H65 V34 H13 Z', '#6f7c85', box);
    line('M22 30 H56', box, { 'stroke-width': 2.4 });
    node('circle', { cx: 58, cy: 20, r: 2, fill: '#4fd17a', 'stroke-width': 1 }, box);
    return swing(box, papers, 12);
  },

  melon(g) {
    path('M4 12 H11 V40 H109 V12 H116 V46 H4 Z', '#8a5f3c', g);
    const melon = group(g, { class: 'la-move' });
    node('ellipse', { cx: 0, cy: 0, rx: 15, ry: 14, fill: '#4f9a4c' }, melon);
    line('M-10 -9 Q-5 0 -10 9 M0 -13 Q5 0 0 13 M10 -9 Q14 0 10 9', melon, { stroke: '#2f6330', 'stroke-width': 2.6 });
    const bruises = [[-4, -6], [6, 5], [-7, 5], [5, -7], [0, 0]].map(([x, y]) => node('circle', { cx: x, cy: y, r: 2.8, fill: '#d4456b', 'stroke-width': 1.2 }, melon));
    return (load) => {
      const x = steps(load.lean, 16);
      set(melon, 'transform', `translate(${60 + x * 34} 25.5) rotate(${Math.round(x * 130)})`);
      damage(bruises, load);
    };
  },
};

function hanging(g: SVGElement): SVGElement {
  const box = group(g, { class: 'la-move' });
  line('M39 1 L26 19 M39 1 L52 19', box);
  return box;
}
const swing = (box: SVGElement, marks: SVGElement[], deg = 24) => (load: LoadState) => {
  set(box, 'transform', `rotate(${steps(load.lean * -deg, 0.5)} 39 ${deg > 20 ? 0 : 46})`);
  damage(marks, load);
};

// One drawing for a load, in place of the item's picture.
export function createLoadArt(host: HTMLElement, load: LoadState): Draw {
  const wide = WIDE.has(load.soul);
  const svg = node('svg', { viewBox: `0 0 ${wide ? 120 : 78} ${H}`, class: `load-art${wide ? ' wide' : ''}`, 'aria-hidden': 'true' }, host);
  return DRAW[load.soul](group(svg, { stroke: INK, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
}
