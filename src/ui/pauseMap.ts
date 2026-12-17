import './pausemap.css';
import type { NavMapInfo, NavView, RoadGraph } from '../game/types';
import { tx } from '../game/lang';
import { S } from './strings';
import { el } from './hud';

const PICKUP = '#d9702e';
const DROPOFF = '#2f7d4f';
const ROAD = '#d8cfba';
const FAKE = '#b83a30';
const PAD = 0.06; // fraction of the canvas kept free around the graph

type MapData = { view: NavView; info: NavMapInfo };

// City map inside the pause screen: every street, the car, the destination and the fake streets found so far.
// No route line. Redraws on mount and on resize only.
export function createPauseMap(graph: RoadGraph, get: () => MapData) {
  let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
  for (const e of graph.edges) {
    for (const p of e.pts) {
      if (p[0] < minX) minX = p[0];
      if (p[0] > maxX) maxX = p[0];
      if (p[2] < minZ) minZ = p[2];
      if (p[2] > maxZ) maxZ = p[2];
    }
  }

  function draw(canvas: HTMLCanvasElement) {
    const dpr = devicePixelRatio || 1;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (w === 0 || h === 0) return;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    const g = canvas.getContext('2d');
    if (!g) return;
    g.scale(dpr, dpr);

    const scale = Math.min((w * (1 - 2 * PAD)) / (maxX - minX), (h * (1 - 2 * PAD)) / (maxZ - minZ));
    const ox = (w - (maxX - minX) * scale) / 2 - minX * scale;
    const oy = (h - (maxZ - minZ) * scale) / 2 - minZ * scale;
    const sx = (x: number) => x * scale + ox;
    const sy = (z: number) => z * scale + oy;

    g.lineCap = 'round';
    g.lineJoin = 'round';
    g.strokeStyle = ROAD;
    for (const e of graph.edges) {
      g.lineWidth = Math.max(1.2, e.width * scale);
      g.beginPath();
      e.pts.forEach((p, i) => (i === 0 ? g.moveTo(sx(p[0]), sy(p[2])) : g.lineTo(sx(p[0]), sy(p[2]))));
      g.stroke();
    }

    const { view, info } = get();
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.font = '900 15px sans-serif';
    for (const id of info.discovered) {
      const e = graph.edges[id];
      g.fillStyle = FAKE;
      g.fillText('✕', sx(e.blockerX), sy(e.blockerZ));
    }
    for (const id of info.revealed) {
      const e = graph.edges[id];
      g.fillStyle = PICKUP;
      g.fillText('?', sx(e.blockerX), sy(e.blockerZ));
    }

    if (view.dest) {
      const x = sx(view.dest.x);
      const y = sy(view.dest.z);
      g.fillStyle = view.target === 'pickup' ? PICKUP : DROPOFF;
      g.strokeStyle = '#26221f';
      g.lineWidth = 2;
      g.beginPath();
      g.arc(x, y, 6, 0, Math.PI * 2);
      g.fill();
      g.stroke();
    }

    const cx = sx(view.car.x);
    const cy = sy(view.car.z);
    g.save();
    g.translate(cx, cy);
    g.rotate(Math.PI - view.car.heading); // forward = (sin h, cos h); the triangle points up at rotation 0
    g.fillStyle = '#26221f';
    g.strokeStyle = '#f4ecd9';
    g.lineWidth = 2;
    g.beginPath();
    g.moveTo(0, -9);
    g.lineTo(6, 7);
    g.lineTo(-6, 7);
    g.closePath();
    g.stroke();
    g.fill();
    g.restore();
  }

  // `buttons`: the pause panel's button row, where phone landscape (no room for the panel beside it) gets a button
  // that opens the map full screen.
  function mount(parent: HTMLElement, buttons: HTMLElement) {
    const panel = el('div', 'panel map-panel', parent);
    const head = el('div', 'map-head', panel);
    el('h3', 'map-title', head, tx(S.map_title));
    const close = el('button', 'btn btn-secondary map-close', head);
    close.type = 'button';
    el('span', 'btn-label', close, tx(S.map_close));
    close.onclick = () => panel.classList.remove('open');
    const open = el('button', 'btn btn-secondary map-open', buttons);
    open.type = 'button';
    el('span', 'btn-label', open, tx(S.map_open));
    open.onclick = () => panel.classList.add('open');
    const canvas = el('canvas', 'map-canvas', panel);
    const legend = el('div', 'map-legend', panel);
    const item = (cls: string, mark: string, text: string) => {
      const row = el('span', 'map-leg', legend);
      el('i', cls, row, mark);
      row.append(text);
    };
    item('leg-you', '▲', tx(S.map_you));
    item('leg-pick', '●', tx(S.map_pickup));
    item('leg-drop', '●', tx(S.map_dropoff));
    item('leg-fake', '✕', tx(S.map_fake));
    new ResizeObserver(() => draw(canvas)).observe(canvas);
  }

  return { mount };
}
