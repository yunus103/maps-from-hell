// The one layout source for every screen: the box the UI lives in, the part of it the player can see, and the
// safe areas (notch, home bar, status bar).
//
// Why not vh/dvh/innerHeight: iPhone has no element fullscreen (our button shows the add-to-home-screen steps), so
// "fullscreen" there means the home-screen app (status bar over the page, notch and home-bar insets) or Safari in
// landscape with its bars; Safari 26 also floats its toolbar over fixed content, and its dvh doesn't exclude it.
// So the box is a fixed inset-0 probe, the visible part comes from visualViewport, and the insets are env() read off
// the same probe. The result goes to <html>: px vars --app-x/-y/-w/-h (the visible box, which #ui takes as its own
// size), --vp-box-h (the whole fixed box, which the 3D canvas fills), --vp-safe-t/r/b/l, --vp-kb/-kb-top (keyboard cover below / scroll above, for forms), and the classes
// vp-portrait / vp-landscape / vp-standalone / vp-fullscreen / vp-kb.
// #ui is the `app` size container every stylesheet queries (@container app (…)) and its cqw/cqh are the visible
// box, so CSS and TS read the same numbers. Measured on resize, rotation, fullscreen and visualViewport changes
// (plus a couple of late re-checks while iOS settles), never per frame.
//
// ?notch fakes an iPhone 15's insets on desktop; ?notch=t,r,b,l any insets; window.__setNotch([t, r, b, l] | null)
// changes them at runtime (screenshot scripts).

export interface Viewport {
  x: number; // the visible app box, CSS px in the page
  y: number;
  w: number;
  h: number;
  boxH: number; // the whole fixed box the 3D canvas fills (x and w are the same; y/h are the part that shows)
  safe: { t: number; r: number; b: number; l: number }; // inside that box
  portrait: boolean;
  standalone: boolean; // launched from the home screen
  fullscreen: boolean; // element fullscreen (Android, iPad, desktop)
  keyboard: number; // px of the box an on-screen keyboard covers (0 when none)
  keyboardTop: number; // with a keyboard up: px of the box scrolled off above the visible part
}

const KEYBOARD_SHARE = 0.3; // a bottom cover larger than this share of the box is a keyboard, not a toolbar
const SETTLE_MS = [120, 400, 1000]; // iOS reports rotation and bar changes late

type Quad = [number, number, number, number];
const html = document.documentElement;
const params = new URLSearchParams(location.search);
const IPHONE_15: Record<'portrait' | 'landscape', Quad> = { portrait: [59, 0, 34, 0], landscape: [0, 59, 21, 59] };
let sim: Quad | 'iphone' | null = null;
if (params.has('notch')) {
  const v = (params.get('notch') ?? '').split(',').map(Number);
  sim = v.length === 4 && v.every(Number.isFinite) ? (v as Quad) : 'iphone';
}

const probe = document.createElement('div');
probe.setAttribute('aria-hidden', 'true');
probe.style.cssText =
  'position:fixed;inset:0;visibility:hidden;pointer-events:none;z-index:-1;' +
  'padding:env(safe-area-inset-top,0px) env(safe-area-inset-right,0px) env(safe-area-inset-bottom,0px) env(safe-area-inset-left,0px)';
document.body.appendChild(probe);

const iosNav = navigator as Navigator & { standalone?: boolean };
const standaloneQuery = matchMedia('(display-mode: fullscreen), (display-mode: standalone)');
type FsDoc = Document & { webkitFullscreenElement?: Element | null };

export const viewport: Viewport = {
  x: 0, y: 0, w: innerWidth, h: innerHeight, boxH: innerHeight, safe: { t: 0, r: 0, b: 0, l: 0 },
  portrait: false, standalone: false, fullscreen: false, keyboard: 0, keyboardTop: 0,
};

function measure(): Viewport {
  const box = probe.getBoundingClientRect();
  const cs = getComputedStyle(probe);
  const portrait = box.height > box.width;
  const safe: Quad = sim === 'iphone' ? IPHONE_15[portrait ? 'portrait' : 'landscape'] : sim ?? [
    parseFloat(cs.paddingTop) || 0, parseFloat(cs.paddingRight) || 0, parseFloat(cs.paddingBottom) || 0, parseFloat(cs.paddingLeft) || 0,
  ];
  let y = 0;
  let h = box.height;
  let keyboard = 0;
  let keyboardTop = 0;
  const vv = window.visualViewport;
  // Pinch-zoomed (desktop trackpads): the visual viewport is a magnifier, not a smaller screen.
  if (vv && Math.abs(vv.scale - 1) < 0.01) {
    const top = Math.min(Math.max(vv.offsetTop, 0), box.height);
    const bottom = Math.min(Math.max(box.height - vv.offsetTop - vv.height, 0), box.height);
    if (bottom > box.height * KEYBOARD_SHARE) {
      keyboard = Math.round(bottom);
      keyboardTop = Math.round(top);
    } else if (top + bottom >= 2) {
      // A floating toolbar (Safari 26) or a bar the page slid under: keep the UI in the part that shows.
      y = top;
      h = box.height - top - bottom;
    }
  }
  // Insets count from the edges of the visible box, so a bar that already covers the home indicator eats that inset.
  const coverB = box.height - y - h;
  return {
    x: 0, y: Math.round(y), w: Math.round(box.width), h: Math.round(h), boxH: Math.round(box.height),
    safe: { t: Math.max(0, safe[0] - y), r: safe[1], b: Math.max(0, safe[2] - coverB), l: safe[3] },
    portrait,
    standalone: standaloneQuery.matches || iosNav.standalone === true,
    fullscreen: !!(document.fullscreenElement || (document as FsDoc).webkitFullscreenElement),
    keyboard,
    keyboardTop,
  };
}

const listeners: ((v: Viewport) => void)[] = [];
export const onViewportChange = (f: (v: Viewport) => void) => listeners.push(f);

let written = '';
function apply() {
  const v = measure();
  const key = JSON.stringify(v);
  if (key === written) return;
  written = key;
  Object.assign(viewport, v);
  const s = html.style;
  s.setProperty('--app-x', `${v.x}px`);
  s.setProperty('--app-y', `${v.y}px`);
  s.setProperty('--app-w', `${v.w}px`);
  s.setProperty('--app-h', `${v.h}px`);
  s.setProperty('--vp-box-h', `${v.boxH}px`);
  s.setProperty('--vp-safe-t', `${v.safe.t}px`);
  s.setProperty('--vp-safe-r', `${v.safe.r}px`);
  s.setProperty('--vp-safe-b', `${v.safe.b}px`);
  s.setProperty('--vp-safe-l', `${v.safe.l}px`);
  s.setProperty('--vp-kb', `${v.keyboard}px`);
  s.setProperty('--vp-kb-top', `${v.keyboardTop}px`);
  html.classList.toggle('vp-portrait', v.portrait);
  html.classList.toggle('vp-landscape', !v.portrait);
  html.classList.toggle('vp-standalone', v.standalone);
  html.classList.toggle('vp-fullscreen', v.fullscreen);
  html.classList.toggle('vp-kb', v.keyboard > 0);
  for (const f of listeners) f(viewport);
}

let raf = 0;
const timers: number[] = [];
function schedule() {
  cancelAnimationFrame(raf);
  raf = requestAnimationFrame(apply);
  for (const t of timers.splice(0)) clearTimeout(t);
  for (const ms of SETTLE_MS) timers.push(window.setTimeout(apply, ms));
}

apply();
for (const ev of ['resize', 'orientationchange', 'pageshow'] as const) addEventListener(ev, schedule);
document.addEventListener('fullscreenchange', schedule);
document.addEventListener('webkitfullscreenchange', schedule);
standaloneQuery.addEventListener('change', schedule);
window.visualViewport?.addEventListener('resize', schedule);
window.visualViewport?.addEventListener('scroll', schedule);
new ResizeObserver(schedule).observe(probe);

(window as unknown as { __setNotch: (n: Quad | null) => void }).__setNotch = (n) => {
  sim = n;
  apply();
};
