import './pausemap.css';
import type { NavMapInfo, NavView } from '../game/types';
import type { WorldGraph } from '../world/roadGraph';
import { tx } from '../game/lang';
import { S } from './strings';
import { el } from './hud';
import { LANDMARK_LINES, PM } from './pauseMapText';
import { buildMapModel, drawMap, landmarkIconSrc, onImageLoad, placeGlyph, UNKNOWN_ICON, type Hit, type MapModel } from './mapRender';

const MIN_ZOOM = 1;
const MAX_ZOOM = 6;
const FIND_ZOOM = 3;
const STEP = 1.75; // +/− buttons and keys
const FIT_PAD = 0.03; // preview: fraction of the canvas kept free around the map
const SHORT = matchMedia('(max-height: 500px)'); // phone landscape: the map frame steps aside for the corner
const COMPACT = matchMedia('(max-height: 500px), (max-width: 600px)'); // legend behind a toggle
const FREE_GAP = 8; // big map: px between the map at 1× and the chrome around it
const TAP_SLOP = 8; // px a tap may wander
const DOUBLE_TAP_MS = 320;
const ANIM_MS = 260;
const PIN_SLOP = 10; // px of extra tap radius around a landmark pin

type Source = { view: NavView; info: NavMapInfo };
type View = { cx: number; cz: number; zoom: number };
// The discovery state the map shows (game/discovery.ts); without it every landmark stays a grey "?".
export interface LandmarkLookup {
  has(id: string): boolean;
}

const CROSSHAIR =
  '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="6.5"/><circle cx="12" cy="12" r="1.6"/>' +
  '<path d="M12 1.5v4M12 18.5v4M1.5 12h4M18.5 12h4"/></svg>';

// City map in the pause screen: a small preview (desktop: beside the pause panel; phone landscape: a button) that
// opens a full-screen, zoomable map. Draws only on open, resize and interaction; never a running loop.
export function createPauseMap(graph: WorldGraph, get: () => Source, discovery?: LandmarkLookup) {
  let model: MapModel | null = null;
  const found = (id: string) => discovery?.has(id) ?? false;
  let host: HTMLElement | null = null; // this pause screen's preview panel; keys are live while it is in the DOM
  let big: ReturnType<typeof openBig> | null = null;
  const redrawers = new Set<() => void>();
  onImageLoad(() => redrawers.forEach((f) => f()));

  function fitScale(m: MapModel, w: number, h: number) {
    return Math.min((w * (1 - 2 * FIT_PAD)) / (m.maxX - m.minX), (h * (1 - 2 * FIT_PAD)) / (m.maxZ - m.minZ));
  }

  function uiFont(node: HTMLElement) {
    const cs = getComputedStyle(node);
    return { em: parseFloat(cs.fontSize) || 12, family: cs.fontFamily || 'sans-serif' };
  }

  // ---------------------------------------------------------------- preview

  function drawPreview(canvas: HTMLCanvasElement, m: MapModel) {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (w === 0 || h === 0 || !canvas.isConnected) return;
    const dpr = Math.min(devicePixelRatio || 1, 2);
    const bw = Math.round(w * dpr), bh = Math.round(h * dpr);
    if (canvas.width !== bw || canvas.height !== bh) {
      canvas.width = bw;
      canvas.height = bh;
    }
    const g = canvas.getContext('2d');
    if (!g) return;
    const { em, family } = uiFont(canvas);
    const cam = { cx: (m.minX + m.maxX) / 2, cz: (m.minZ + m.maxZ) / 2, scale: fitScale(m, w, h) };
    const src = get();
    drawMap(g, w, h, dpr, m, cam, { ...src, found }, { labels: false, zoom: 1, em, family, mark: em * 0.7 });
  }

  // `buttons`: the pause panel's button row. Phone landscape has no room for the preview beside the pause panel,
  // so a button there opens the map instead.
  function mount(parent: HTMLElement, buttons: HTMLElement) {
    const m = (model ??= buildMapModel(graph));
    const screen = parent.closest<HTMLElement>('.screen') ?? parent;
    const panel = el('div', 'panel map-panel', parent);
    host = panel;
    el('h3', 'map-title', panel, tx(S.map_title));
    const preview = el('button', 'map-preview', panel);
    preview.type = 'button';
    preview.setAttribute('aria-label', `${tx(PM.open_hint)} (M)`);
    const canvas = el('canvas', 'map-canvas', preview);
    const hint = el('span', 'map-hint', preview, tx(PM.open_hint));
    el('kbd', 'kbd', hint, 'M');
    const open = el('button', 'btn btn-secondary map-open', buttons);
    open.type = 'button';
    el('span', 'btn-label', open, tx(S.map_open));
    preview.onclick = () => openMap(screen, preview);
    open.onclick = () => openMap(screen, open);

    const redraw = () => {
      if (canvas.isConnected) drawPreview(canvas, m);
      else redrawers.delete(redraw); // the pause screen was rebuilt or left
    };
    new ResizeObserver(redraw).observe(canvas);
    redrawers.add(redraw);
  }

  function openMap(screen: HTMLElement, opener: HTMLElement) {
    if (big || !model) return;
    big = openBig(screen, model, opener);
  }

  // ---------------------------------------------------------------- full-screen map

  function openBig(screen: HTMLElement, m: MapModel, opener: HTMLElement) {
    const wrap = el('div', 'pm', screen);
    wrap.setAttribute('role', 'dialog');
    wrap.setAttribute('aria-modal', 'true');
    wrap.setAttribute('aria-label', tx(S.map_title));
    const sheet = el('div', 'pm-sheet', wrap);
    const canvas = el('canvas', 'pm-canvas', sheet);
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', tx(S.map_title));

    const top = el('div', 'pm-top', sheet);
    const close = el('button', 'btn pm-close', top);
    close.type = 'button';
    el('span', 'pm-x', close, '✕');
    el('span', 'btn-label', close, tx(PM.close));
    el('kbd', 'kbd pm-kbd', close, 'Esc');
    const title = el('div', 'pm-title', top);
    el('h3', 'pm-name', title, tx(S.map_title));
    if (m.landmarks.length > 0) {
      const n = m.landmarks.filter((l) => found(l.id)).length;
      el('span', 'pm-count', title, tx(PM.spots, { n, total: m.landmarks.length }));
    }

    const zoomCol = el('div', 'pm-zoom', sheet);
    const zin = el('button', 'btn pm-zbtn', zoomCol);
    const zout = el('button', 'btn pm-zbtn', zoomCol);
    for (const [b, label, glyph] of [[zin, PM.zoom_in, '+'], [zout, PM.zoom_out, '−']] as const) {
      b.type = 'button';
      el('span', 'pm-zglyph', b, glyph);
      b.setAttribute('aria-label', tx(label));
      b.title = tx(label);
    }

    const bottom = el('div', 'pm-bottom', sheet);
    // Short / narrow screens: the legend folds behind a toggle (closed by default) so it never sits on the map.
    const legWrap = el('div', 'pm-legwrap', bottom);
    const legBtn = el('button', 'btn pm-legbtn', legWrap);
    legBtn.type = 'button';
    legBtn.setAttribute('aria-expanded', 'false');
    el('span', 'pm-legq', legBtn, '?');
    el('span', 'btn-label', legBtn, tx(PM.legend));
    const legend = el('div', 'pm-legend', legWrap);
    const setLegend = (show: boolean) => {
      bottom.classList.toggle('leg-open', show);
      legBtn.setAttribute('aria-expanded', String(show));
    };
    legBtn.onclick = () => setLegend(!bottom.classList.contains('leg-open'));
    const item = (cls: string, mark: string, text: string) => {
      const row = el('span', 'pm-leg', legend);
      el('i', cls, row, mark);
      row.append(text);
    };
    item('leg-you', '▲', tx(S.map_you));
    item('leg-pick', '●', tx(S.map_pickup));
    item('leg-drop', '●', tx(S.map_dropoff));
    item('leg-fake', '✕', tx(S.map_fake));
    if (m.landmarks.length > 0) item('leg-unknown', '?', tx(PM.leg_unknown));
    for (const k of m.placeKinds) item(`leg-place leg-${k}`, placeGlyph(k), tx(PM[`leg_${k}`]));
    const find = el('button', 'btn btn-primary pm-find', bottom);
    find.type = 'button';
    find.insertAdjacentHTML('beforeend', CROSSHAIR);
    el('span', 'btn-label', find, tx(PM.find_me));
    el('kbd', 'kbd pm-kbd', find, 'F');

    const card = el('div', 'pm-card', sheet);
    card.hidden = true;
    const cardImg = el('img', 'pm-card-img', card);
    cardImg.alt = '';
    cardImg.onerror = () => (cardImg.hidden = true);
    const cardText = el('div', 'pm-card-text', card);
    const cardName = el('h4', 'pm-card-name', cardText);
    const cardLine = el('p', 'pm-card-line', cardText);

    // ---- view state
    let w = 0, h = 0, dpr = 1, base = 1;
    let font = uiFont(sheet);
    // Opens on the whole map (1× centres it); "Beni bul" zooms to the car.
    const v: View = { cx: (m.minX + m.maxX) / 2, cz: (m.minZ + m.maxZ) / 2, zoom: MIN_ZOOM };
    let hits: Hit[] = [];
    let cardId: string | null = null;
    let raf = 0;
    let tween: { from: View; to: View; t0: number } | null = null;

    // The free area between the top bar, the zoom column and the legend row (canvas px). 1× fits the whole map
    // into it; zoomed in, the map edges can be panned up to its edges, out from under the chrome.
    const free = { l: 0, t: 0, r: 0, b: 0 };
    let cornerBox: [number, number, number, number] | null = null; // the corner buttons over the canvas, if any
    const cornerRect = () => {
      const r = document.querySelector<HTMLElement>('.corner')?.getBoundingClientRect();
      return r && r.width > 0 ? r : null;
    };
    // Short landscape: pull the frame's right edge in so the corner buttons sit in the margin, not on the frame.
    // The resize this causes runs the observer again, which then finds nothing to change.
    function frameAroundCorner() {
      const r = SHORT.matches ? cornerRect() : null;
      const want = r ? `${Math.round(wrap.clientWidth - r.left + FREE_GAP)}px` : '';
      if (sheet.style.right !== want) sheet.style.right = want;
    }
    function measureFree() {
      bottom.classList.toggle('compact', COMPACT.matches);
      // The global sound / fullscreen buttons (touch.ts, above the screens layer) overlap the sheet's top-right:
      // the top bar stops short of them and the zoom column starts below them. offset* ignore the sheet's open
      // animation (a transform); the corner is not transformed.
      const corner = cornerRect();
      const sheetX = sheet.offsetLeft + sheet.clientLeft, sheetY = sheet.offsetTop + sheet.clientTop;
      const over = !!corner && corner.left < sheetX + w && corner.bottom > sheetY;
      const cornerB = over ? Math.max(0, corner.bottom - sheetY) : 0;
      const cornerL = over ? Math.max(0, corner.left - sheetX) : w;
      cornerBox = over ? [cornerL - FREE_GAP, 0, w, cornerB + FREE_GAP / 2] : null;
      sheet.style.setProperty('--corner-room', `${Math.max(0, w - cornerL) + FREE_GAP}px`);
      zoomCol.style.transform = 'none';
      zoomCol.style.top = `${Math.max((h - zoomCol.offsetHeight) / 2, cornerB + FREE_GAP)}px`;

      free.l = FREE_GAP;
      free.t = Math.max(top.offsetTop + top.offsetHeight, cornerB) + FREE_GAP;
      free.r = zoomCol.offsetLeft - FREE_GAP;
      free.b = bottom.offsetTop - FREE_GAP;
      if (free.r - free.l < 60 || free.b - free.t < 60) Object.assign(free, { l: 0, t: 0, r: w, b: h }); // degenerate
      base = Math.min((free.r - free.l) / (m.maxX - m.minX), (free.b - free.t) / (m.maxZ - m.minZ));
    }
    // One axis: centred in the free span while the map fits in it, else the map has to cover the free span.
    function clampAxis(c: number, lo: number, hi: number, s: number, size: number, f0: number, f1: number) {
      if ((hi - lo) * s <= f1 - f0 + 0.5) return (lo + hi) / 2 - ((f0 + f1) / 2 - size / 2) / s;
      return Math.min(hi - (f1 - size / 2) / s, Math.max(lo + (size / 2 - f0) / s, c));
    }
    function clampView(x: View) {
      x.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, x.zoom));
      const s = base * x.zoom;
      x.cx = clampAxis(x.cx, m.minX, m.maxX, s, w, free.l, free.r);
      x.cz = clampAxis(x.cz, m.minZ, m.maxZ, s, h, free.t, free.b);
    }
    // Zoom so the world point under (px, py) stays under it.
    function zoomAbout(x: View, px: number, py: number, zoom: number) {
      const s0 = base * x.zoom;
      const wx = x.cx + (px - w / 2) / s0, wz = x.cz + (py - h / 2) / s0;
      x.zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom));
      const s1 = base * x.zoom;
      x.cx = wx - (px - w / 2) / s1;
      x.cz = wz - (py - h / 2) / s1;
      clampView(x);
    }
    function animateTo(to: View) {
      clampView(to);
      tween = { from: { ...v }, to, t0: performance.now() };
      request();
    }
    const zoomStep = (f: number, px = w / 2, py = h / 2) => {
      const to = { ...(tween?.to ?? v) };
      zoomAbout(to, px, py, to.zoom * f);
      animateTo(to);
    };
    const findMe = () => {
      const { car } = get().view;
      animateTo({ cx: car.x, cz: car.z, zoom: Math.max(v.zoom, FIND_ZOOM) });
    };

    function request() {
      if (!raf) raf = requestAnimationFrame(frame);
    }
    function frame(now: number) {
      raf = 0;
      if (!wrap.isConnected) {
        redrawers.delete(request); // the pause screen went away under the open map
        return;
      }
      if (tween) {
        const t = Math.min(1, (now - tween.t0) / ANIM_MS);
        const e = 1 - (1 - t) ** 3;
        const { from, to } = tween;
        v.zoom = Math.exp(Math.log(from.zoom) + (Math.log(to.zoom) - Math.log(from.zoom)) * e);
        v.cx = from.cx + (to.cx - from.cx) * e;
        v.cz = from.cz + (to.cz - from.cz) * e;
        if (t < 1) request();
        else tween = null;
      }
      render();
    }

    function render() {
      if (w === 0 || h === 0) return;
      const g = canvas.getContext('2d');
      if (!g) return;
      const cam = { cx: v.cx, cz: v.cz, scale: base * v.zoom };
      const mark = Math.max(12, font.em * 0.95);
      hits = drawMap(g, w, h, dpr, m, cam, { ...get(), found }, { labels: true, zoom: v.zoom, em: font.em, family: font.family, mark, avoid: cornerBox });
      zin.disabled = v.zoom >= MAX_ZOOM - 1e-3;
      zout.disabled = v.zoom <= MIN_ZOOM + 1e-3;
      placeCard();
    }

    new ResizeObserver(() => {
      frameAroundCorner();
      w = canvas.clientWidth;
      h = canvas.clientHeight;
      if (w === 0 || h === 0) return;
      dpr = Math.min(devicePixelRatio || 1, 3);
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      font = uiFont(sheet);
      measureFree();
      clampView(v);
      render();
    }).observe(canvas);
    redrawers.add(request);

    // ---- landmark card
    function openCard(id: string) {
      const l = m.landmarks.find((x) => x.id === id);
      if (!l) return;
      cardId = id;
      const known = found(id);
      cardName.textContent = known ? tx(l.name) : tx(PM.unknown_name);
      const line = known ? LANDMARK_LINES[id] : PM.unknown_line;
      cardLine.textContent = line ? tx(line) : '';
      cardLine.hidden = !line;
      cardImg.hidden = false;
      cardImg.src = known ? landmarkIconSrc(id) : UNKNOWN_ICON;
      card.classList.toggle('unknown', !known);
      card.hidden = false;
      placeCard();
    }
    function closeCard() {
      cardId = null;
      card.hidden = true;
    }
    function placeCard() {
      if (!cardId) return;
      const hit = hits.find((x) => x.id === cardId);
      if (!hit || hit.x < 0 || hit.x > w || hit.y < 0 || hit.y > h) return closeCard();
      const cw = card.offsetWidth, ch = card.offsetHeight;
      const gap = hit.r + 8;
      let left = Math.min(w - cw - 8, Math.max(8, hit.x - cw / 2));
      let topY = hit.y - gap - ch;
      if (topY < 8) topY = hit.bottom + 8; // no room above: under the landmark point
      if (cornerBox && topY < cornerBox[3] && left + cw > cornerBox[0]) left = Math.max(8, cornerBox[0] - cw);
      card.style.transform = `translate(${Math.round(left)}px, ${Math.round(topY)}px)`;
    }
    function hitAt(x: number, y: number): string | null {
      for (let i = hits.length - 1; i >= 0; i--) {
        const hh = hits[i];
        const dx = x - hh.x, dy = y - hh.y;
        if (dx * dx + dy * dy <= (hh.r + PIN_SLOP) ** 2) return hh.id;
        const b = hh.box;
        if (b && x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3]) return hh.id;
      }
      return null;
    }

    // ---- pointers: one finger / mouse pans, two pinch, tap opens a card, double tap zooms in
    const pointers = new Map<number, { x: number; y: number }>();
    let rect = canvas.getBoundingClientRect();
    let prevMid = { x: 0, y: 0 }, prevDist = 0;
    let down: { x: number; y: number; t: number } | null = null;
    let moved = false, multi = false;
    let lastTap: { x: number; y: number; t: number } | null = null;

    const local = (e: PointerEvent | WheelEvent) => ({ x: e.clientX - rect.left, y: e.clientY - rect.top });
    function resetPinch() {
      const ps = [...pointers.values()];
      if (ps.length === 0) return;
      prevMid = ps.length === 1 ? ps[0] : { x: (ps[0].x + ps[1].x) / 2, y: (ps[0].y + ps[1].y) / 2 };
      prevDist = ps.length === 1 ? 0 : Math.hypot(ps[0].x - ps[1].x, ps[0].y - ps[1].y);
    }

    canvas.addEventListener('pointerdown', (e) => {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      canvas.setPointerCapture(e.pointerId);
      rect = canvas.getBoundingClientRect();
      tween = null;
      const p = local(e);
      pointers.set(e.pointerId, p);
      if (pointers.size === 1) {
        down = { ...p, t: performance.now() };
        moved = false;
        multi = false;
      } else multi = true;
      resetPinch();
    });
    canvas.addEventListener('pointermove', (e) => {
      if (!pointers.has(e.pointerId)) return;
      const p = local(e);
      pointers.set(e.pointerId, p);
      if (down && Math.hypot(p.x - down.x, p.y - down.y) > TAP_SLOP) moved = true;
      if (!moved && !multi) return;
      const ps = [...pointers.values()];
      const mid = ps.length === 1 ? ps[0] : { x: (ps[0].x + ps[1].x) / 2, y: (ps[0].y + ps[1].y) / 2 };
      if (ps.length >= 2) {
        const dist = Math.hypot(ps[0].x - ps[1].x, ps[0].y - ps[1].y);
        if (prevDist > 0) zoomAbout(v, prevMid.x, prevMid.y, v.zoom * (dist / prevDist));
        prevDist = dist;
      }
      const s = base * v.zoom;
      v.cx -= (mid.x - prevMid.x) / s;
      v.cz -= (mid.y - prevMid.y) / s;
      clampView(v);
      prevMid = mid;
      request();
    });
    const lift = (e: PointerEvent) => {
      if (!pointers.delete(e.pointerId)) return;
      resetPinch();
      if (pointers.size > 0 || !down) return;
      const tap = !moved && !multi && e.type === 'pointerup' && performance.now() - down.t < 500;
      down = null;
      if (tap) onTap(local(e));
    };
    canvas.addEventListener('pointerup', lift);
    canvas.addEventListener('pointercancel', lift);
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());

    function onTap(p: { x: number; y: number }) {
      const now = performance.now();
      if (lastTap && now - lastTap.t < DOUBLE_TAP_MS && Math.hypot(p.x - lastTap.x, p.y - lastTap.y) < 30) {
        lastTap = null;
        zoomStep(2, p.x, p.y);
        return;
      }
      lastTap = { ...p, t: now };
      setLegend(false);
      const id = hitAt(p.x, p.y);
      if (id) openCard(id);
      else closeCard();
    }

    canvas.addEventListener(
      'wheel',
      (e) => {
        e.preventDefault();
        rect = canvas.getBoundingClientRect();
        tween = null;
        const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? h : 1;
        const p = local(e);
        zoomAbout(v, p.x, p.y, v.zoom * Math.exp(-e.deltaY * unit * (e.ctrlKey ? 0.01 : 0.0018)));
        request();
      },
      { passive: false },
    );

    zin.onclick = () => zoomStep(STEP);
    zout.onclick = () => zoomStep(1 / STEP);
    find.onclick = findMe;
    close.onclick = shut;

    function pan(dx: number, dy: number) {
      const to = { ...(tween?.to ?? v) };
      const s = base * to.zoom;
      to.cx += (dx * w) / s;
      to.cz += (dy * h) / s;
      animateTo(to);
    }

    function shut() {
      if (raf) cancelAnimationFrame(raf);
      redrawers.delete(request);
      wrap.remove();
      big = null;
      if (opener.isConnected) opener.focus();
    }

    // Keys while open (the handler below routes here and swallows everything else).
    function key(e: KeyboardEvent) {
      const k = e.key;
      if (k === 'Escape') {
        if (cardId) closeCard();
        else shut();
      } else if (e.code === 'KeyM') shut();
      else if (k === '+' || k === '=' || e.code === 'NumpadAdd') zoomStep(STEP);
      else if (k === '-' || e.code === 'NumpadSubtract') zoomStep(1 / STEP);
      else if (e.code === 'KeyF') findMe();
      else if (k === 'ArrowLeft') pan(-0.25, 0);
      else if (k === 'ArrowRight') pan(0.25, 0);
      else if (k === 'ArrowUp') pan(0, -0.25);
      else if (k === 'ArrowDown') pan(0, 0.25);
    }

    close.focus({ preventScroll: true });
    return { key, isOpen: () => wrap.isConnected };
  }

  // Capture on document: after the card guide's / garage's window-capture handlers (they own the keys while open),
  // before main's pause keys, the screens' menu keys and the quick-mute M. Only acts while the pause screen is up.
  document.addEventListener(
    'keydown',
    (e) => {
      if (!host?.isConnected || e.ctrlKey || e.metaKey || e.altKey) return;
      if (big && !big.isOpen()) big = null;
      if (!big) {
        if (e.code !== 'KeyM' || e.repeat) return;
        e.stopImmediatePropagation();
        e.preventDefault();
        const screen = host.closest<HTMLElement>('.screen');
        const opener = host.querySelector<HTMLElement>('.map-preview');
        if (screen && opener) openMap(screen, opener);
        return;
      }
      e.stopImmediatePropagation();
      if (e.key === 'Tab' || e.key === 'Enter' || e.key === ' ') return; // native focus and button activation
      const arrowsOrZoom = e.key.startsWith('Arrow') || e.key === '+' || e.key === '-' || e.key === '=';
      if (e.repeat && !arrowsOrZoom) return e.preventDefault();
      big.key(e);
      e.preventDefault();
    },
    { capture: true },
  );

  return { mount };
}
