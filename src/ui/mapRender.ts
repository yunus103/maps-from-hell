import type { L10n, NavMapInfo, NavView, Place, RoadEdge, SpeedClass } from '../game/types';
import type { WorldGraph } from '../world/roadGraph';
import { tx } from '../game/lang';

// City map renderer shared by the pause preview and the full-screen pause map. Everything static (sea, districts,
// roads) is built once as world-space Path2Ds; a frame is a handful of strokes under one transform, then labels and
// markers in CSS px. Cheap enough to redraw every frame of a gesture, so there is no tile cache.

const INK = '#26221f';
const PAPER = '#f4ecd9';
const LAND = '#d6c8a7'; // one warm sand tone; districts only tint it lightly
const CAR = '#d9702e';
const WATER = '#4b8db6';
const PICKUP = '#d9702e';
const DROPOFF = '#2f7d4f';
const FAKE = '#e5645a';
const UNKNOWN = '#8d8781';
const ROAD_FILL: Record<SpeedClass, string> = { alley: '#e9dfca', street: '#f5eedd', avenue: '#fffaf0' };
const ROAD_MIN_PX: Record<SpeedClass, number> = { alley: 1.6, street: 2.2, avenue: 3.2 };
const ROAD_K = 0.85; // drawn width / carriageway width: a little air between the blocks
const DISTRICT_TINTS = ['#ee8a45', '#5fb985', '#6fa8dc', '#c792ea', '#f0b43c', '#e5645a', '#4fc1c9'];
const DISTRICT_ALPHA = 0.1;
// District name tries: offsets in (text widths, text heights) from the district centroid.
const DISTRICT_NAME_SHIFTS = [[0, 0], [0, -1.3], [0, 1.3], [-0.3, 0], [0.3, 0], [0, -2.6], [0, 2.6]] as const;
const CAR_SIZE = 1.45; // car arrow half-height, in marker units
const FOUND_STICKER = 3; // sticker heights, in pin radii
const UNKNOWN_STICKER = 2.2;
const BOUNDS_PAD = 30; // metres around the roads, landmarks and places (district outlines may run past it)
export const MAJOR_ZOOM = 1; // caddesi / bulvarı / yokuşu labels from the overview on
export const MINOR_ZOOM = 3.5; // sokak labels from here
const DISTRICT_NAME_FADE = [2, 2.6]; // district names fade out over this zoom range
const PLACE_KINDS = ['mechanic', 'garage', 'dealer'] as const;
type PlaceKind = (typeof PLACE_KINDS)[number];
const PLACE_STYLE: Record<PlaceKind, { fill: string; pic: string }> = {
  mechanic: { fill: '#ffdcae', pic: 'ui/icons/mechanic.svg' },
  garage: { fill: '#cfe3f7', pic: 'ui/garage/tyre.webp' },
  dealer: { fill: '#fbe6ae', pic: 'ui/garage/vehicles/hatch.webp' },
};
export const placePic = (k: PlaceKind) => PLACE_STYLE[k].pic;

export type Landmark = { id: string; name: L10n; x: number; z: number; r: number };

interface Chain {
  name: string;
  major: boolean;
  xs: Float64Array;
  zs: Float64Array;
  cum: Float64Array;
  len: number;
}

export interface MapModel {
  minX: number;
  maxX: number;
  minZ: number;
  maxZ: number;
  water: Path2D;
  districts: { path: Path2D; tint: string; name: L10n; cx: number; cz: number }[];
  roads: { speed: SpeedClass; width: number; path: Path2D }[]; // alley → avenue, so avenues paint on top
  chains: Chain[]; // label priority order: avenues first, longer first
  landmarks: Landmark[];
  places: { kind: PlaceKind; x: number; z: number }[];
  placeKinds: PlaceKind[]; // present on this map, for the legend
  edges: RoadEdge[];
}

const isMinorName = (lower: string) => /(sokağı|sokak|sk\.?)$/.test(lower);
const isMajorName = (lower: string) => !isMinorName(lower) && /(caddesi|bulvarı|yokuşu|cad\.|cd\.)/.test(lower);

export function buildMapModel(graph: WorldGraph): MapModel {
  const map = graph.map;
  const landmarks = map.landmarks ?? [];
  let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
  const grow = (x: number, z: number) => {
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (z < minZ) minZ = z;
    if (z > maxZ) maxZ = z;
  };
  for (const e of graph.edges) for (const p of e.pts) grow(p[0], p[2]);
  for (const l of landmarks) grow(l.x, l.z);
  for (const p of graph.places) grow(p.x, p.z);

  const water = new Path2D();
  for (const w of map.water) polyPath(water, w.poly);

  const districts = map.districts.map((d, i) => {
    const path = new Path2D();
    polyPath(path, d.poly);
    const [cx, cz] = centroid(d.poly);
    return { path, tint: DISTRICT_TINTS[i % DISTRICT_TINTS.length], name: d.name, cx, cz };
  });

  const groups = new Map<string, { speed: SpeedClass; width: number; path: Path2D }>();
  for (const e of graph.edges) {
    const key = `${e.speed}:${e.width}`;
    let gr = groups.get(key);
    if (!gr) groups.set(key, (gr = { speed: e.speed, width: e.width, path: new Path2D() }));
    e.pts.forEach((p, i) => (i === 0 ? gr.path.moveTo(p[0], p[2]) : gr.path.lineTo(p[0], p[2])));
  }
  const order: Record<SpeedClass, number> = { alley: 0, street: 1, avenue: 2 };
  const roads = [...groups.values()].sort((a, b) => order[a.speed] - order[b.speed] || a.width - b.width);

  const places: MapModel['places'] = [];
  for (const p of graph.places) if (isPlaceKind(p.kind)) places.push({ kind: p.kind, x: p.x, z: p.z });

  return {
    minX: minX - BOUNDS_PAD,
    maxX: maxX + BOUNDS_PAD,
    minZ: minZ - BOUNDS_PAD,
    maxZ: maxZ + BOUNDS_PAD,
    water,
    districts,
    roads,
    chains: buildChains(graph.edges, map.edges.map((e) => e.name)),
    landmarks,
    places,
    placeKinds: PLACE_KINDS.filter((k) => places.some((p) => p.kind === k)),
    edges: graph.edges,
  };
}

const isPlaceKind = (k: Place['kind']): k is PlaceKind => (PLACE_KINDS as readonly string[]).includes(k);

function polyPath(path: Path2D, poly: [number, number][]) {
  poly.forEach((p, i) => (i === 0 ? path.moveTo(p[0], p[1]) : path.lineTo(p[0], p[1])));
  path.closePath();
}

function centroid(poly: [number, number][]): [number, number] {
  let a = 0, cx = 0, cz = 0;
  for (let i = 0; i < poly.length; i++) {
    const [x0, z0] = poly[i];
    const [x1, z1] = poly[(i + 1) % poly.length];
    const c = x0 * z1 - x1 * z0;
    a += c;
    cx += (x0 + x1) * c;
    cz += (z0 + z1) * c;
  }
  if (Math.abs(a) < 1e-6) return poly[0];
  return [cx / (3 * a), cz / (3 * a)];
}

// One label line per street name: the longest run of connected same-named edges.
function buildChains(edges: RoadEdge[], names: (string | undefined)[]): Chain[] {
  const byName = new Map<string, number[]>();
  edges.forEach((_, i) => {
    const n = names[i];
    if (!n) return;
    const list = byName.get(n);
    if (list) list.push(i);
    else byName.set(n, [i]);
  });

  const chains: Chain[] = [];
  for (const [name, ids] of byName) {
    const at = new Map<number, number[]>();
    for (const id of ids) {
      const e = edges[id];
      for (const n of [e.a, e.b]) {
        const l = at.get(n);
        if (l) l.push(id);
        else at.set(n, [id]);
      }
    }
    // Longest simple path over the (small) same-name subgraph; the step cap guards a pathological tangle.
    let best: [number, boolean][] = [];
    let bestLen = 0;
    let steps = 0;
    const seq: [number, boolean][] = [];
    const used = new Set<number>();
    const walk = (node: number, len: number) => {
      if (len > bestLen) {
        bestLen = len;
        best = seq.slice();
      }
      if (++steps > 4000) return;
      for (const id of at.get(node) ?? []) {
        if (used.has(id)) continue;
        const e = edges[id];
        const fwd = e.a === node;
        used.add(id);
        seq.push([id, fwd]);
        walk(fwd ? e.b : e.a, len + e.length);
        seq.pop();
        used.delete(id);
      }
    };
    for (const node of at.keys()) walk(node, 0);

    const xs: number[] = [];
    const zs: number[] = [];
    for (const [id, fwd] of best) {
      const pts = fwd ? edges[id].pts : [...edges[id].pts].reverse();
      for (let i = xs.length === 0 ? 0 : 1; i < pts.length; i++) {
        xs.push(pts[i][0]);
        zs.push(pts[i][2]);
      }
    }
    if (xs.length < 2) continue;
    const cum = new Float64Array(xs.length);
    for (let i = 1; i < xs.length; i++) cum[i] = cum[i - 1] + Math.hypot(xs[i] - xs[i - 1], zs[i] - zs[i - 1]);
    const lower = name.toLocaleLowerCase('tr');
    chains.push({ name, major: isMajorName(lower), xs: Float64Array.from(xs), zs: Float64Array.from(zs), cum, len: cum[cum.length - 1] });
  }
  return chains.sort((a, b) => Number(b.major) - Number(a.major) || b.len - a.len);
}

// ---------------------------------------------------------------- images

const images = new Map<string, HTMLImageElement | null>(); // null: failed to load
const imageListeners = new Set<() => void>();
export const onImageLoad = (f: () => void) => void imageListeners.add(f);
export const landmarkIconSrc = (id: string) => `ui/landmarks/${id}.webp`;
export const UNKNOWN_ICON = 'ui/landmarks/unknown.webp'; // grey "?" sticker for undiscovered landmarks

function image(src: string): HTMLImageElement | null {
  let img = images.get(src);
  if (img === undefined) {
    const im = new Image();
    im.decoding = 'async';
    im.onload = () => imageListeners.forEach((f) => f());
    im.onerror = () => images.set(src, null);
    im.src = src;
    images.set(src, (img = im));
  }
  return img && img.complete && img.naturalWidth > 0 ? img : null;
}

// ---------------------------------------------------------------- drawing

export interface Cam {
  cx: number; // world point at the canvas centre
  cz: number;
  scale: number; // CSS px per metre
}

export interface Marks {
  view: NavView;
  info: NavMapInfo;
  found: (id: string) => boolean;
}

export interface DrawOpts {
  labels: boolean; // street / landmark / district names (full map only)
  zoom: number; // relative to the fit scale, picks the label tiers
  em: number; // UI root font size, CSS px
  family: string; // UI font family
  mark: number; // marker unit, CSS px (car, pins, icons)
  avoid?: [number, number, number, number] | null; // screen box no label may enter (x0, y0, x1, y1)
}

export interface Hit {
  id: string;
  x: number; // centre of the pin head / sticker, CSS px
  y: number;
  r: number;
  bottom: number; // the landmark point the pin stands on
  box: [number, number, number, number] | null; // its name label, when drawn
}

export function drawMap(g: CanvasRenderingContext2D, w: number, h: number, dpr: number, m: MapModel, cam: Cam, marks: Marks, o: DrawOpts): Hit[] {
  const s = cam.scale;
  const ox = w / 2 - cam.cx * s;
  const oy = h / 2 - cam.cz * s;
  const sx = (x: number) => x * s + ox;
  const sy = (z: number) => z * s + oy;

  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = LAND;
  g.fillRect(0, 0, w, h);

  // ---- world space
  g.setTransform(dpr * s, 0, 0, dpr * s, dpr * ox, dpr * oy);
  g.lineCap = 'round';
  g.lineJoin = 'round';
  g.globalAlpha = DISTRICT_ALPHA;
  for (const d of m.districts) {
    g.fillStyle = d.tint;
    g.fill(d.path);
  }
  g.globalAlpha = 0.22;
  g.strokeStyle = INK;
  g.lineWidth = 1.2 / s;
  g.setLineDash([6 / s, 5 / s]);
  for (const d of m.districts) g.stroke(d.path);
  g.setLineDash([]);
  g.globalAlpha = 1;

  g.fillStyle = WATER;
  g.fill(m.water);
  g.strokeStyle = INK;
  g.lineWidth = 2 / s;
  g.stroke(m.water);

  const casing = Math.min(2.5, Math.max(1, 0.12 * o.em)) / s;
  const roadW = (r: MapModel['roads'][number]) => Math.max(r.width * ROAD_K, ROAD_MIN_PX[r.speed] / s);
  g.strokeStyle = INK;
  for (const r of m.roads) {
    g.lineWidth = roadW(r) + 2 * casing;
    g.stroke(r.path);
  }
  for (const r of m.roads) {
    g.strokeStyle = ROAD_FILL[r.speed];
    g.lineWidth = roadW(r);
    g.stroke(r.path);
  }

  // ---- screen space
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';

  const { view, info } = marks;
  const mk = o.mark;
  const occ: number[] = []; // label collision circles: x, y, r, ...
  if (o.avoid) {
    // Cover the box with circles as tall as it is, so the label tests need no second shape.
    const [x0, y0, x1, y1] = o.avoid;
    const r = Math.max(4, (y1 - y0) / 2);
    for (let x = x0 + r; ; x += r) {
      occ.push(Math.min(x, x1 - r), (y0 + y1) / 2, r * 1.42);
      if (x >= x1 - r) break;
    }
  }

  // Fake streets: found ✕ and revealed ?.
  g.font = `900 ${Math.round(mk * 1.2)}px ${o.family}`;
  g.lineWidth = mk * 0.3;
  g.strokeStyle = INK;
  const fakeMark = (id: number, glyph: string, color: string) => {
    const e = m.edges[id];
    const x = sx(e.blockerX), y = sy(e.blockerZ);
    g.strokeText(glyph, x, y);
    g.fillStyle = color;
    g.fillText(glyph, x, y);
    occ.push(x, y, mk * 0.7);
  };
  for (const id of info.discovered) fakeMark(id, '✕', FAKE);
  for (const id of info.revealed) fakeMark(id, '?', PICKUP);

  // Garage / dealer / mechanic.
  const pr = mk;
  for (const p of m.places) {
    const x = sx(p.x), y = sy(p.z);
    if (x < -pr || y < -pr || x > w + pr || y > h + pr) continue;
    sticker(g, x, y, pr, PLACE_STYLE[p.kind].fill);
    const pic = image(PLACE_STYLE[p.kind].pic);
    if (pic) {
      const k = (pr * 1.6) / Math.max(pic.naturalWidth, pic.naturalHeight);
      g.drawImage(pic, x - (pic.naturalWidth * k) / 2, y - (pic.naturalHeight * k) / 2, pic.naturalWidth * k, pic.naturalHeight * k);
    }
    occ.push(x, y, pr + 2);
  }

  // Landmarks reserve their space before any label is placed. Sticker image standing on the landmark point once it
  // has loaded (discovered: its own sticker, else the grey "?" sticker), the drawn pin until then.
  const pinR = mk * 0.95;
  const pins = m.landmarks.map((l) => {
    const found = marks.found(l.id);
    const x = sx(l.x), tipY = sy(l.z);
    const icon = image(found ? landmarkIconSrc(l.id) : UNKNOWN_ICON);
    if (icon) {
      const ih = (found ? FOUND_STICKER : UNKNOWN_STICKER) * pinR;
      const iw = (ih * icon.naturalWidth) / icon.naturalHeight;
      const cy = tipY - anchorDot(ih) * 0.6 - ih / 2;
      const r = Math.max(iw, ih) * 0.45;
      occ.push(x, cy, r + 2);
      return { l, found, icon, ih, x, tipY, cy, r };
    }
    const cy = tipY - pinR * 1.55;
    occ.push(x, cy, pinR + 3, x, tipY - pinR * 0.4, pinR * 0.6);
    return { l, found, icon, ih: 0, x, tipY, cy, r: pinR };
  });

  let destXY: [number, number] | null = null;
  if (view.dest) {
    destXY = [sx(view.dest.x), sy(view.dest.z)];
    occ.push(destXY[0], destXY[1], mk * 0.9);
  }
  const carX = sx(view.car.x), carY = sy(view.car.z);
  const t = mk * CAR_SIZE;
  occ.push(carX, carY, t * 1.2);

  const hits: Hit[] = [];
  const names: { text: string; x: number; y: number; size: number }[] = [];
  if (o.labels) {
    // Landmark names first: they outrank street names, which outrank district names.
    const size = Math.max(11, Math.round(0.9 * o.em));
    const font = `900 ${size}px ${o.family}`;
    g.font = font;
    for (const p of pins) {
      let box: Hit['box'] = null;
      if (p.found) {
        const text = tx(p.l.name);
        const tw = measure(g, font, text);
        const y = p.tipY + size * 0.85;
        const c = labelCircles(p.x, y, 0, tw, size);
        if (onScreen(p.x, y, tw, w, h) && !collides(occ, c)) {
          occ.push(...c);
          names.push({ text, x: p.x, y, size });
          box = [p.x - tw / 2 - 4, y - size * 0.7, p.x + tw / 2 + 4, y + size * 0.7];
        }
      }
      hits.push({ id: p.l.id, x: p.x, y: p.cy, r: p.r, bottom: p.tipY, box });
    }
    placeStreetLabels(g, m, o, s, sx, sy, w, h, occ);
    placeDistrictNames(g, m, o, sx, sy, w, h, occ);
  } else {
    for (const p of pins) hits.push({ id: p.l.id, x: p.x, y: p.cy, r: p.r, bottom: p.tipY, box: null });
  }

  for (const p of pins) {
    if (p.icon) drawSticker(g, p.icon, p.x, p.tipY, p.ih, dpr);
    else drawPin(g, p.x, p.tipY, pinR, p.found, o.family);
  }

  g.font = `900 ${names[0]?.size ?? 12}px ${o.family}`;
  for (const n of names) {
    g.lineWidth = n.size * 0.32;
    g.strokeStyle = INK;
    g.strokeText(n.text, n.x, n.y);
    g.fillStyle = PAPER;
    g.fillText(n.text, n.x, n.y);
  }

  if (destXY) {
    g.fillStyle = view.target === 'pickup' ? PICKUP : DROPOFF;
    g.strokeStyle = INK;
    g.lineWidth = Math.max(2, mk * 0.18);
    g.beginPath();
    g.arc(destXY[0], destXY[1], mk * 0.55, 0, Math.PI * 2);
    g.fill();
    g.stroke();
  }

  // Car: orange arrow in a paper rim with an ink outline, so it pops on the cream roads.
  g.save();
  g.translate(carX, carY);
  g.rotate(Math.PI - view.car.heading); // forward = (sin h, cos h); the triangle points up at rotation 0
  g.beginPath();
  g.moveTo(0, -t);
  g.lineTo(t * 0.68, t * 0.8);
  g.lineTo(-t * 0.68, t * 0.8);
  g.closePath();
  g.lineJoin = 'round';
  g.strokeStyle = INK;
  g.lineWidth = t * 0.9;
  g.stroke();
  g.strokeStyle = PAPER;
  g.lineWidth = t * 0.6;
  g.stroke();
  g.strokeStyle = INK;
  g.lineWidth = t * 0.16;
  g.stroke();
  g.fillStyle = CAR;
  g.fill();
  g.restore();

  return hits;
}

// Faint district names over everything static; moved or skipped where pins and other labels already sit.
function placeDistrictNames(
  g: CanvasRenderingContext2D,
  m: MapModel,
  o: DrawOpts,
  sx: (x: number) => number,
  sy: (z: number) => number,
  w: number,
  h: number,
  occ: number[],
) {
  const [z0, z1] = DISTRICT_NAME_FADE;
  if (o.zoom >= z1) return;
  const size = Math.max(14, Math.round(1.6 * o.em));
  const font = `900 ${size}px ${o.family}`;
  g.globalAlpha = 0.55 * Math.min(1, (z1 - o.zoom) / (z1 - z0));
  g.lineWidth = size * 0.22;
  g.strokeStyle = INK;
  g.fillStyle = PAPER;
  for (const d of m.districts) {
    const text = tx(d.name).toLocaleUpperCase('tr');
    const tw = measure(g, font, text);
    for (const [fx, fy] of DISTRICT_NAME_SHIFTS) {
      const x = sx(d.cx) + fx * tw, y = sy(d.cz) + fy * size;
      const c = labelCircles(x, y, 0, tw, size);
      if (!onScreen(x, y, tw, w, h) || collides(occ, c)) continue;
      occ.push(...c);
      g.font = font;
      g.strokeText(text, x, y);
      g.fillText(text, x, y);
      break;
    }
  }
  g.globalAlpha = 1;
}

function sticker(g: CanvasRenderingContext2D, x: number, y: number, r: number, fill: string) {
  g.fillStyle = INK;
  g.beginPath();
  g.arc(x, y + r * 0.18, r, 0, Math.PI * 2);
  g.fill();
  g.fillStyle = fill;
  g.strokeStyle = INK;
  g.lineWidth = Math.max(1.5, r * 0.16);
  g.beginPath();
  g.arc(x, y, r, 0, Math.PI * 2);
  g.fill();
  g.stroke();
}

const anchorDot = (ih: number) => Math.max(2.5, ih * 0.06);

// A landmark sticker (white rim, transparent background) standing on its point, over a small ink anchor dot,
// with a hard ink drop shadow. Shadow offsets are in backing-store px, hence dpr.
function drawSticker(g: CanvasRenderingContext2D, img: HTMLImageElement, x: number, tipY: number, ih: number, dpr: number) {
  const iw = (ih * img.naturalWidth) / img.naturalHeight;
  const dot = anchorDot(ih);
  g.fillStyle = INK;
  g.beginPath();
  g.arc(x, tipY, dot, 0, Math.PI * 2);
  g.fill();
  g.save();
  g.shadowColor = 'rgba(38, 34, 31, 0.85)';
  g.shadowBlur = 0;
  g.shadowOffsetY = Math.max(1, ih * 0.04) * dpr;
  g.drawImage(img, x - iw / 2, tipY - dot * 0.6 - ih, iw, ih);
  g.restore();
}

function pinPath(g: CanvasRenderingContext2D, x: number, tipY: number, r: number) {
  const cy = tipY - r * 1.55;
  const a = Math.acos(1 / 1.55); // tangent points of the tail
  g.beginPath();
  g.moveTo(x, tipY);
  g.arc(x, cy, r, Math.PI / 2 + a, Math.PI * 2.5 - a);
  g.closePath();
}

// Drawn pin, while the sticker image loads or when it is missing: orange with a dot when found, grey "?" when not.
function drawPin(g: CanvasRenderingContext2D, x: number, tipY: number, r: number, found: boolean, family: string) {
  const cy = tipY - r * 1.55;
  g.fillStyle = INK;
  pinPath(g, x, tipY + r * 0.2, r);
  g.fill();
  g.fillStyle = found ? PICKUP : UNKNOWN;
  g.strokeStyle = INK;
  g.lineWidth = Math.max(1.5, r * 0.15);
  pinPath(g, x, tipY, r);
  g.fill();
  g.stroke();
  if (found) {
    g.fillStyle = PAPER;
    g.beginPath();
    g.arc(x, cy, r * 0.38, 0, Math.PI * 2);
    g.fill();
    g.stroke();
  } else {
    g.font = `900 ${Math.round(r * 1.3)}px ${family}`;
    g.fillStyle = PAPER;
    g.fillText('?', x, cy + r * 0.06);
  }
}

// ---------------------------------------------------------------- street labels

const widths = new Map<string, number>(); // font|text → px; fonts change only with the UI size or language
document.fonts?.addEventListener('loadingdone', () => widths.clear()); // widths taken with a fallback font
function measure(g: CanvasRenderingContext2D, font: string, text: string): number {
  if (widths.size > 2000) widths.clear();
  const key = `${font}|${text}`;
  let wd = widths.get(key);
  if (wd === undefined) {
    g.font = font;
    widths.set(key, (wd = g.measureText(text).width));
  }
  return wd;
}

// Circles along a label's baseline: a cheap rotated-box stand-in for collision tests.
function labelCircles(x: number, y: number, ang: number, tw: number, size: number): number[] {
  const n = Math.max(2, Math.ceil(tw / size) + 1);
  const r = size * 0.62;
  const ux = Math.cos(ang), uy = Math.sin(ang);
  const out: number[] = [];
  for (let i = 0; i < n; i++) {
    const d = -tw / 2 + (tw * i) / (n - 1);
    out.push(x + ux * d, y + uy * d, r);
  }
  return out;
}

function collides(occ: number[], c: number[]): boolean {
  for (let i = 0; i < c.length; i += 3) {
    for (let j = 0; j < occ.length; j += 3) {
      const dx = c[i] - occ[j], dy = c[i + 1] - occ[j + 1], rr = c[i + 2] + occ[j + 2];
      if (dx * dx + dy * dy < rr * rr) return true;
    }
  }
  return false;
}

const onScreen = (x: number, y: number, tw: number, w: number, h: number) =>
  x - tw / 2 > 2 && x + tw / 2 < w - 2 && y > 8 && y < h - 8;

function chainAt(c: Chain, s: number): [number, number] {
  let i = 1;
  while (i < c.cum.length - 1 && c.cum[i] < s) i++;
  const s0 = c.cum[i - 1], s1 = c.cum[i];
  const u = s1 > s0 ? (s - s0) / (s1 - s0) : 0;
  return [c.xs[i - 1] + (c.xs[i] - c.xs[i - 1]) * u, c.zs[i - 1] + (c.zs[i] - c.zs[i - 1]) * u];
}

function placeStreetLabels(
  g: CanvasRenderingContext2D,
  m: MapModel,
  o: DrawOpts,
  s: number,
  sx: (x: number) => number,
  sy: (z: number) => number,
  w: number,
  h: number,
  occ: number[],
) {
  if (o.zoom < MAJOR_ZOOM) return;
  const majorSize = Math.max(11, Math.round(0.95 * o.em));
  const minorSize = Math.max(10, Math.round(0.8 * o.em));
  const majorFont = `900 ${majorSize}px ${o.family}`;
  const minorFont = `800 ${minorSize}px ${o.family}`;
  for (const c of m.chains) {
    if (!c.major && o.zoom < MINOR_ZOOM) continue;
    const size = c.major ? majorSize : minorSize;
    const font = c.major ? majorFont : minorFont;
    const tw = measure(g, font, c.name);
    const half = (tw / 2 + size * 0.4) / s; // metres along the street
    if (c.len < 2 * half) continue;
    // Long streets on screen get a repeat or two, spread along their length.
    const slots = Math.max(1, Math.min(3, Math.floor((c.len * s) / (tw * 5))));
    for (let k = 0; k < slots; k++) {
      const base = ((k + 0.5) / slots) * c.len;
      for (const off of [0, 0.12, -0.12, 0.24, -0.24]) {
        const mid = base + (off * c.len) / slots;
        if (mid - half < 0 || mid + half > c.len) continue;
        const [x0w, z0w] = chainAt(c, mid - half);
        const [x1w, z1w] = chainAt(c, mid + half);
        const x0 = sx(x0w), y0 = sy(z0w), x1 = sx(x1w), y1 = sy(z1w);
        const x = (x0 + x1) / 2, y = (y0 + y1) / 2;
        if (!onScreen(x, y, 0, w, h) || x0 < 0 || x1 < 0 || x0 > w || x1 > w || y0 < 0 || y1 < 0 || y0 > h || y1 > h) continue;
        // Straight enough: the street stays within half a text height of the chord under the label.
        const dx = x1 - x0, dy = y1 - y0;
        const dl = Math.hypot(dx, dy) || 1;
        let bent = false;
        for (let q = 1; q < 5 && !bent; q++) {
          const [pxw, pzw] = chainAt(c, mid - half + (2 * half * q) / 5);
          const dev = Math.abs((sx(pxw) - x0) * dy - (sy(pzw) - y0) * dx) / dl;
          bent = dev > size * 0.5;
        }
        if (bent) continue;
        let ang = Math.atan2(dy, dx);
        if (ang > Math.PI / 2) ang -= Math.PI;
        else if (ang < -Math.PI / 2) ang += Math.PI;
        const circles = labelCircles(x, y, ang, tw, size);
        if (collides(occ, circles)) continue;
        occ.push(...circles);
        g.save();
        g.translate(x, y);
        g.rotate(ang);
        g.font = font;
        g.lineWidth = size * 0.3;
        g.strokeStyle = PAPER;
        g.strokeText(c.name, 0, 0);
        g.fillStyle = INK;
        g.fillText(c.name, 0, 0);
        g.restore();
        break;
      }
    }
  }
}
