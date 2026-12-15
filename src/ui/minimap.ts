import './nav.css';
import type { NavMapInfo, NavView, RoadGraph } from '../game/types';
import { el } from './hud';

const PICKUP = '#d9702e';
const DROPOFF = '#2f7d4f';
const ROAD = '#d8cfba';
const FAKE = '#e5645a';
const RADIUS = 120; // metres from the car to the rim
const MAX_TEX = 2048; // longest side of the pre-rendered street image, px
const MAX_PX_PER_M = 1.5;
const FRAME_MS = 1000 / 15;

// Korsan Harita: car-centred, heading-up street map. Streets, car, destination, fake streets; never a route line.
// All streets are drawn once into an offscreen image; a frame is one rotated drawImage plus a few markers.
export function createMinimap(parent: HTMLElement) {
  const root = el('div', 'hud-part minimap', parent);
  const canvas = el('canvas', 'mm-canvas', root);
  const g = canvas.getContext('2d');

  let graph: RoadGraph | null = null;
  let getInfo: (() => NavMapInfo) | null = null;
  let tex: HTMLCanvasElement | null = null;
  let texMinX = 0;
  let texMinZ = 0;
  let texPxPerM = 1;
  let size = 0; // backing-store px, square
  let visible = false;
  let lastDraw = 0;

  new ResizeObserver(() => {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    const px = Math.round(canvas.clientWidth * dpr);
    if (px > 0 && px !== size) {
      size = px;
      canvas.width = px;
      canvas.height = px;
      lastDraw = 0;
    }
  }).observe(canvas);

  function bake(gr: RoadGraph) {
    let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
    for (const e of gr.edges) {
      for (const p of e.pts) {
        if (p[0] < minX) minX = p[0];
        if (p[0] > maxX) maxX = p[0];
        if (p[2] < minZ) minZ = p[2];
        if (p[2] > maxZ) maxZ = p[2];
      }
    }
    const pad = 20;
    minX -= pad; minZ -= pad; maxX += pad; maxZ += pad;
    texPxPerM = Math.min(MAX_PX_PER_M, MAX_TEX / Math.max(maxX - minX, maxZ - minZ));
    texMinX = minX;
    texMinZ = minZ;
    tex = document.createElement('canvas');
    tex.width = Math.ceil((maxX - minX) * texPxPerM);
    tex.height = Math.ceil((maxZ - minZ) * texPxPerM);
    const t = tex.getContext('2d');
    if (!t) return;
    t.lineCap = 'round';
    t.lineJoin = 'round';
    t.strokeStyle = ROAD;
    for (const e of gr.edges) {
      t.lineWidth = Math.max(2, e.width * texPxPerM);
      t.beginPath();
      e.pts.forEach((p, i) => {
        const x = (p[0] - minX) * texPxPerM;
        const y = (p[2] - minZ) * texPxPerM;
        if (i === 0) t.moveTo(x, y);
        else t.lineTo(x, y);
      });
      t.stroke();
    }
  }

  function setSource(gr: RoadGraph, info: () => NavMapInfo) {
    graph = gr;
    getInfo = info;
    tex = null; // baked on the first visible frame
  }

  function draw(nav: NavView, fakes: boolean) {
    if (!g || !graph || !getInfo || size === 0) return;
    if (!tex) bake(graph);
    if (!tex) return;
    const c = size / 2;
    const k = c / RADIUS; // px per metre on screen
    const th = nav.car.heading - Math.PI;
    const cos = Math.cos(th);
    const sin = Math.sin(th);
    const { x: cx, z: cz } = nav.car;

    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = 'rgba(38, 34, 31, 0.86)';
    g.fillRect(0, 0, size, size);

    // world (x, z) -> screen, rotated so the car's forward points up
    g.setTransform(k * cos, k * sin, -k * sin, k * cos, c, c);
    g.translate(-cx, -cz);
    g.drawImage(tex, texMinX, texMinZ, tex.width / texPxPerM, tex.height / texPxPerM);
    g.setTransform(1, 0, 0, 1, 0, 0);

    const toScreen = (x: number, z: number, out: [number, number]) => {
      const dx = x - cx;
      const dz = z - cz;
      out[0] = c + (dx * cos - dz * sin) * k;
      out[1] = c + (dx * sin + dz * cos) * k;
    };
    const p: [number, number] = [0, 0];
    const lim = c * 1.1;

    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.font = `900 ${Math.round(c * 0.2)}px sans-serif`;
    g.fillStyle = FAKE;
    const mark = (id: number, glyph: string) => {
      const e = graph!.edges[id];
      toScreen(e.blockerX, e.blockerZ, p);
      if (Math.abs(p[0] - c) < lim && Math.abs(p[1] - c) < lim) g.fillText(glyph, p[0], p[1]);
    };
    const info = getInfo();
    for (const id of info.discovered) mark(id, '✕');
    if (fakes) for (const id of info.revealed) mark(id, '?');

    if (nav.dest) {
      toScreen(nav.dest.x, nav.dest.z, p);
      const rim = c * 0.9;
      const d = Math.hypot(p[0] - c, p[1] - c);
      if (d > rim) {
        p[0] = c + ((p[0] - c) * rim) / d;
        p[1] = c + ((p[1] - c) * rim) / d;
      }
      g.fillStyle = nav.target === 'pickup' ? PICKUP : DROPOFF;
      g.strokeStyle = '#26221f';
      g.lineWidth = Math.max(2, c * 0.04);
      g.beginPath();
      g.arc(p[0], p[1], c * 0.09, 0, Math.PI * 2);
      g.fill();
      g.stroke();
    }

    const s = c * 0.1;
    g.fillStyle = '#26221f';
    g.strokeStyle = '#f4ecd9';
    g.lineWidth = Math.max(2, c * 0.035);
    g.beginPath();
    g.moveTo(c, c - s * 1.5);
    g.lineTo(c + s, c + s);
    g.lineTo(c - s, c + s);
    g.closePath();
    g.stroke();
    g.fill();
  }

  function update(nav: NavView, show: boolean, fakes: boolean) {
    if (show !== visible) {
      visible = show;
      root.classList.toggle('show', show);
      lastDraw = 0;
    }
    if (!show) return;
    const now = performance.now();
    if (now - lastDraw < FRAME_MS) return;
    lastDraw = now;
    draw(nav, fakes);
  }

  return { setSource, update };
}
