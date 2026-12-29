import { tx } from '../game/lang';
import { decimal } from './format';

// The boot screen from index.html: a bar that fills by load stage and by what has been downloaded, gone once the first
// frame is on screen. index.html's guard watches it (bar, text and bytes read) to tell a slow load from a dead one.
type BootFailure = 'webgl' | 'load' | 'slow'; // slow: only until something moves again
declare global {
  interface Window {
    __bootFail?: (kind: BootFailure) => void; // index.html
    __checkGamePage(done: (ok: boolean) => void): void;
  }
}

const boot = document.getElementById('boot');
const fill = boot?.querySelector<HTMLElement>('.fill');
const text = boot?.querySelector<HTMLElement>('.pct');

// The bar's share the downloads fill between them, and the size that fills ~2/3 of it (the total isn't known up front).
const LOAD_FROM = 0.05;
const LOAD_TO = 0.3; // building the city goes on from here (cityMap.ts)
const LOAD_SCALE = 12e6;
const YIELD_MS = 24; // ms of work between two breaks
let done = 0;
let bytes = 0; // read, from the network or the browser's cache

const T = {
  open: { tr: 'Açılıyor · %{p}', en: 'Opening · {p}%' },
  download: { tr: 'İndiriliyor · %{p} · {mb} MB', en: 'Downloading · {p}% · {mb} MB' },
};
// Only what really came over the network is shown as a download: a later visit reads it all from the cache. A file tells
// which it was once it is complete; asking the server whether it is still current costs a few hundred bytes.
const SHOWN_FROM = 1e5;
let downloaded = 0;
if (boot && typeof PerformanceObserver !== 'undefined')
  new PerformanceObserver((list, self) => {
    for (const e of list.getEntries() as PerformanceResourceTiming[]) downloaded += e.transferSize || 0;
    if (boot.isConnected) show();
    else self.disconnect();
  }).observe({ type: 'resource', buffered: true });

function show() {
  if (!boot?.isConnected) return;
  const pct = Math.round(100 * done);
  if (fill) fill.style.width = `${6 + Math.round(0.94 * pct)}%`;
  boot.dataset.read = String(bytes); // index.html's guard: a slow file is not a dead one
  if (text) text.textContent = tx(downloaded < SHOWN_FROM ? T.open : T.download, { p: pct, mb: decimal(downloaded / 1e6, 1) });
}

let onProgress = (_pct: number) => {};
export const onBootProgress = (cb: (pct: number) => void) => void (onProgress = cb);

// 0..1 of the loading done; the bar never goes back.
export function bootProgress(f: number) {
  done = Math.max(done, Math.min(f, 1));
  show();
  onProgress(Math.round(100 * done));
}

export function bootBytes(n: number) {
  bytes += n;
  if (boot?.isConnected) bootProgress(LOAD_FROM + (LOAD_TO - LOAD_FROM) * (1 - Math.exp(-bytes / LOAD_SCALE)));
}

export const bootFailed = (kind: BootFailure) => window.__bootFail?.(kind);

// Long boot work calls this between its steps: once YIELD_MS have been spent it lets the page paint and answer taps.
let sliceStart = 0;
export async function breathe() {
  // A hidden tab has nobody to keep waiting, and its timers run once a second.
  if (performance.now() - sliceStart < YIELD_MS || document.hidden) return;
  await new Promise((r) => setTimeout(r));
  sliceStart = performance.now();
}

export function bootDone() {
  if (!boot) return;
  bootProgress(1);
  delete window.__bootFail;
  boot.classList.add('done');
  boot.addEventListener('transitionend', (e) => e.target === boot && boot.remove());
  setTimeout(() => boot.remove(), 1000); // no transition (hidden tab, reduced motion settings)
}
