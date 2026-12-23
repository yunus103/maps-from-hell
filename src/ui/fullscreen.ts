import { getLang, onLangChange, tx } from '../game/lang';
import { unlockAudio } from '../audio';
import { S } from './strings';
import { el } from './hud';

const ENTER = '<svg viewBox="0 0 24 24"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" /></svg>';
const EXIT = '<svg viewBox="0 0 24 24"><path d="M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5" /></svg>';

// Safari (iPad, older macOS) only has the webkit-prefixed API. iPhone WebKit (Safari and Chrome alike) can expose the
// methods but reports fullscreen disabled, so detection reads the enabled flags, not method presence.
type WebkitDoc = Document & {
  webkitFullscreenEnabled?: boolean;
  webkitFullscreenElement?: Element | null;
  webkitExitFullscreen?: () => void;
};
type WebkitEl = HTMLElement & { webkitRequestFullscreen?: () => void };
const doc = document as WebkitDoc;
const target = document.documentElement as WebkitEl;

// Launched from the home screen via the manifest: already fullscreen, nothing to toggle.
// navigator.standalone is WebKit's iOS flag for a home-screen launch.
const iosNav = navigator as Navigator & { standalone?: boolean };
const standalone = matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches || iosNav.standalone === true;
export const fullscreenSupported = !standalone && !!(document.fullscreenEnabled || doc.webkitFullscreenEnabled);
// iPhone: no element fullscreen, so installing to the home screen is the only way to lose the browser bars.
const iosInstall = !standalone && !fullscreenSupported && 'standalone' in navigator;
const fullscreenOffered = fullscreenSupported || iosInstall;

// Chromium's install prompt. Captured on module load and kept, so our own button can show it later; the
// automatic mini-infobar is unreliable. html.can-install shows the install buttons while it is usable.
type InstallPromptEvent = Event & { prompt(): Promise<void>; userChoice: Promise<unknown> };
let installPrompt: InstallPromptEvent | null = null;
const setInstallable = (e: InstallPromptEvent | null) => {
  installPrompt = e;
  document.documentElement.classList.toggle('can-install', !!e);
};
addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  setInstallable(e as InstallPromptEvent);
});
addEventListener('appinstalled', () => setInstallable(null));

const isFullscreen = () => !!(doc.fullscreenElement || doc.webkitFullscreenElement);

export async function enterFullscreen() {
  if (!fullscreenSupported || isFullscreen()) return;
  try {
    if (target.requestFullscreen) await target.requestFullscreen({ navigationUI: 'hide' });
    else target.webkitRequestFullscreen?.();
    await screen.orientation?.lock('landscape');
  } catch {
    // Denied, or orientation lock unsupported (desktop, iPad): the rotate overlay covers portrait.
  }
}

function exit() {
  if (doc.exitFullscreen) doc.exitFullscreen().catch(() => {});
  else doc.webkitExitFullscreen?.();
}

function toggle() {
  if (iosInstall) openInstallPanel();
  else if (isFullscreen()) exit();
  else enterFullscreen();
}

// The top-right HUD slot.
export function createFullscreenButton(parent: HTMLElement) {
  if (!fullscreenOffered) return;
  const b = el('button', 'cbtn cbtn-fs', parent);
  b.type = 'button';
  const sync = () => {
    b.innerHTML = isFullscreen() ? EXIT : ENTER;
    b.setAttribute('aria-label', tx(S.fullscreen));
  };
  sync();
  onLangChange(sync);
  document.addEventListener('fullscreenchange', sync);
  document.addEventListener('webkitfullscreenchange', sync);
  b.onclick = toggle;
}

// Title menu: a labelled fullscreen button, plus install while the browser offers it.
export function createTitleFullscreenButtons(parent: HTMLElement) {
  if (!fullscreenOffered) return;
  const wrap = el('div', 'fs-row', parent);
  const fs = el('button', 'fs-btn', wrap);
  fs.type = 'button';
  fs.innerHTML = ENTER;
  el('span', '', fs, tx(S.fullscreen));
  fs.onclick = toggle;
  const inst = el('button', 'fs-btn fs-install', wrap, tx(S.install_game));
  inst.type = 'button';
  inst.onclick = async () => {
    const p = installPrompt;
    if (!p) return;
    setInstallable(null); // a prompt can only be shown once
    await p.prompt();
  };
}

// iPhone: shown on every tap, nothing persisted. Lives on #ui so closing it can never reach the start gate.
function openInstallPanel() {
  const root = document.getElementById('ui')!;
  if (root.querySelector('.install-panel')) return;
  const back = el('div', 'install-back', root);
  const panel = el('div', 'install-panel', back);
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-modal', 'true');
  el('h2', 'install-title', panel, tx(S.install_title));
  el('p', 'install-step', panel, tx(S.install_step1));
  el('p', 'install-step', panel, tx(S.install_step2));
  el('p', 'install-note', panel, tx(S.install_note));
  const ok = el('button', 'install-ok', panel, tx(S.install_ok));
  ok.type = 'button';
  const close = () => back.remove();
  ok.onclick = close;
  back.addEventListener('click', (e) => {
    e.stopPropagation();
    if (e.target === back) close();
  });
  ok.focus();
}

// Touch only: one tap before the game starts, so going fullscreen (and the viewport jump that comes with it)
// happens before the FTUE puts the player in a moving car. click, not pointerdown: a touch only grants user
// activation on release, and fullscreen, AudioContext.resume and iOS speech all need it.
export function createStartGate(parent: HTMLElement, onStart: () => void) {
  const gate = el('div', 'gate', parent);
  const lang = getLang();
  const logo = el('img', `gate-logo logo-${lang}`, gate);
  logo.alt = 'Maps From Hell';
  logo.src = `ui/brand/logo_${lang}.png`;
  logo.onerror = () => logo.replaceWith(el('h1', 'logo-fb', undefined, lang === 'tr' ? 'Cehennem Haritası' : 'Maps From Hell'));
  const pill = el('div', 'gate-pill', gate);
  const icon = el('img', 'gate-ico', pill);
  icon.alt = '';
  icon.src = 'ui/brand/app_icon.png';
  icon.onerror = () => icon.remove();
  el('span', 'gate-text', pill, tx(S.gate_tap));
  gate.addEventListener(
    'click',
    async () => {
      unlockAudio();
      // iOS only lets speech start from inside a gesture; an empty utterance unlocks it for later lines.
      try {
        if (typeof speechSynthesis !== 'undefined') speechSynthesis.speak(new SpeechSynthesisUtterance(''));
      } catch (err) {
        console.warn('no speech', err); // some in-app browsers have only half of it; the game starts all the same
      }
      // Wait out the resize so it lands before the car is live, but never hang on a request that doesn't settle.
      await Promise.race([enterFullscreen(), new Promise((r) => setTimeout(r, 800))]);
      onStart();
      gate.classList.add('out');
      setTimeout(() => gate.remove(), 300);
    },
    { once: true },
  );
}
