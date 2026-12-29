import './startScreen.css';
import { unlockAudio } from '../audio';
import { getLang, onLangChange, setLang, tx } from '../game/lang';
import { firstTime } from '../game/telemetry';
import type { L10n } from '../game/types';
import { guessTier } from '../quality';
import { saveSettings, settings } from '../settings';
import { enterFullscreen } from './fullscreen';
import { el } from './hud';
import { isTouch } from './touch';

// The first thing on the screen: the game's art and one button. On touch at every load, because fullscreen, sound and
// speech all need a tap (click, not pointerdown: a touch only grants activation on release), and that way the viewport
// jump lands before the car is live. On a computer only at the first launch. It is up while the game still loads: an
// early tap does its unlocking at once and the game starts by itself when it is ready.
// Graphics, clip and FPS are not asked: a new player gets the device's recommended ones and finds them in Settings.

const T = {
  start: { tr: 'Başla', en: 'Play' },
  loading: { tr: 'Yükleniyor… %{n}', en: 'Loading… {n}%' },
} satisfies Record<string, L10n>;
const FULLSCREEN_MS = 800; // wait out the resize, but never hang on a request that doesn't settle
const FADE_MS = 300;

/** Resolved like every other ui/ asset, against the page and not the stylesheet. */
export const KEY_ART = `url("${new URL(import.meta.env.BASE_URL + 'ui/brand/key_art.jpg', document.baseURI).href}")`;

let open = false;
/** While it is up nothing behind it needs drawing: it is opaque. */
export const startScreenOpen = () => open;

export interface StartScreen {
  progress(pct: number): void;
  ready(): void; // the game behind it can start
  done: Promise<void>; // tapped, and the game is ready
}

export function createStartScreen(root: HTMLElement): StartScreen | null {
  const first = settings.graphics === null;
  if (!first && !isTouch()) return null;
  open = true;
  let pct = 0;
  let ready = false;
  let tapped = false;
  let settled = false; // the tap's fullscreen change is through
  let finish!: () => void;
  const done = new Promise<void>((resolve) => (finish = resolve));

  const sc = el('div', 'gate', root);
  sc.style.setProperty('--key-art', KEY_ART);
  // The boot loader sits above #ui: under this it only comes back up to say that loading failed (index.html).
  document.getElementById('boot')?.classList.add('under-setup');
  let label: HTMLElement;
  let fill: HTMLElement;

  function build() {
    sc.textContent = '';
    const lang = getLang();
    const logo = el('img', `gate-logo logo-${lang}`, sc);
    logo.alt = 'Maps From Hell';
    logo.src = `ui/brand/logo_${lang}.png`;
    logo.onerror = () => logo.replaceWith(el('h1', 'logo-fb', undefined, lang === 'tr' ? 'Cehennem Haritası' : 'Maps From Hell'));
    const go = el('button', 'btn btn-primary btn-big gate-go', sc);
    go.type = 'button';
    label = el('span', 'btn-label', go);
    fill = el('i', '', el('div', 'gate-bar', sc));
    const langs = el('div', 'lang gate-lang', sc);
    langs.onclick = (e) => e.stopPropagation();
    for (const l of ['tr', 'en'] as const) {
      const b = el('button', 'lang-btn', langs, l.toUpperCase());
      b.type = 'button';
      b.setAttribute('aria-pressed', String(lang === l));
      b.onclick = () => setLang(l);
    }
    show();
  }

  function show() {
    label.textContent = tx(tapped && !ready ? T.loading : T.start, { n: pct });
    fill.style.transform = `scaleX(${pct / 100})`;
    sc.classList.toggle('waiting', tapped && !ready);
    sc.classList.toggle('ready', ready);
  }

  async function tap() {
    if (tapped) return;
    tapped = true;
    unlockAudio();
    // iOS only lets speech start from inside a gesture; an empty utterance unlocks it for later lines.
    try {
      if (typeof speechSynthesis !== 'undefined') speechSynthesis.speak(new SpeechSynthesisUtterance(''));
    } catch (err) {
      console.warn('no speech', err); // some in-app browsers have only half of it; the game starts all the same
    }
    show();
    if (isTouch()) await Promise.race([enterFullscreen(), new Promise((r) => setTimeout(r, FULLSCREEN_MS))]);
    settled = true;
    leave();
  }
  function leave() {
    if (!ready || !settled || !open) return;
    open = false;
    removeEventListener('keydown', onKey, true);
    removeEventListener('keyup', onKey, true);
    if (first) {
      settings.graphics = guessTier();
      saveSettings();
    }
    // Modules loaded after an early tap, or behind the swallowed keys, still wait for their first gesture.
    dispatchEvent(new KeyboardEvent('keydown', { code: 'IntroUnlock' }));
    firstTime('first_tap');
    finish();
    sc.classList.add('out');
    setTimeout(() => sc.remove(), FADE_MS);
  }

  // Nothing behind it may act on a key.
  function onKey(e: KeyboardEvent) {
    if (/^F\d+$/.test(e.code) || e.ctrlKey || e.metaKey || e.altKey) return;
    e.stopImmediatePropagation();
    if (e.type === 'keydown' && !e.repeat && (e.key === 'Enter' || e.key === ' ') && !(e.target instanceof HTMLButtonElement)) void tap();
  }
  addEventListener('keydown', onKey, true);
  addEventListener('keyup', onKey, true);
  sc.onclick = () => void tap();

  build();
  onLangChange(() => open && build());
  return {
    progress(n) {
      pct = n;
      show();
    },
    ready() {
      ready = true;
      show();
      leave();
    },
    done,
  };
}
