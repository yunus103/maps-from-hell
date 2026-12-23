import './introGate.css';
import type { L10n } from '../game/types';
import { tx } from '../game/lang';
import { el } from './hud';
import { S } from './strings';

// The part of the intro every page load carries: a black cover, and the keyboard while it runs. The player itself
// (ui/intro.ts) is loaded only when the intro is about to play.

const PROMPT: L10n = { tr: 'Başlamak için tıkla ya da bir tuşa bas', en: 'Click or press a key to start' };
const STUCK_S = 10; // without progress
const UNLOCK = 'IntroUnlock'; // code of the synthetic key that lets the audio and voice modules see the first press

let onKey: ((code: string) => void) | null = null;
let unlocked = false;
// Registered when this module loads, so before the garage's and the screens' own handlers: none of them may act on a
// key meant for the intro. Mute, the F keys and browser shortcuts pass.
addEventListener('keydown', (e) => {
  if (!onKey || e.code === UNLOCK || e.code === 'KeyM' || /^F\d+$/.test(e.code) || e.ctrlKey || e.metaKey || e.altKey) return;
  e.stopImmediatePropagation();
  if (e.code !== 'Tab') e.preventDefault(); // Enter must not click the menu button under the cover
  if (!unlocked) {
    unlocked = true;
    dispatchEvent(new KeyboardEvent('keydown', { code: UNLOCK }));
  }
  if (!e.repeat) onKey(e.code);
}, true);

export interface IntroGate {
  cover(on: boolean, back?: () => void): void; // back: the player may leave if progress() doesn't move for STUCK_S
  progress(done: number): void; // 0..1 of what the cover waits for, instead of the spinner
  gesture(): Promise<void>; // resolves once the page may play sound; asks for a click or key if it may not yet
  keys(f: ((code: string) => void) | null): void; // null: the keyboard goes back to the game
}

export function createIntroGate(root: HTMLElement): IntroGate {
  const box = el('div', 'intro-cover', root);
  const load = el('div', 'intro-load', box);
  const fill = el('i', '', el('div', 'intro-bar', load));
  const pct = el('b', '', load);
  let still = 0; // s without progress. Ticks: a long block of the main thread or a hidden tab is no dead line
  let clock = 0;
  let stuck: HTMLElement | null = null;
  const moved = () => {
    still = 0;
    stuck?.remove();
    stuck = null;
  };
  const tick = (back: () => void) => {
    if (document.hidden || stuck || ++still < STUCK_S) return;
    stuck = el('div', 'intro-stuck', box);
    stuck.setAttribute('role', 'alert');
    el('p', '', stuck, tx(S.slow_line));
    const b = el('button', 'btn btn-secondary', stuck);
    b.type = 'button';
    el('span', 'btn-label', b, tx(S.quit_title));
    el('kbd', 'kbd', b, 'Esc');
    b.onclick = back;
  };
  return {
    cover(on, back) {
      box.classList.toggle('on', on);
      box.classList.remove('counts');
      moved();
      clearInterval(clock);
      if (back) clock = window.setInterval(tick, 1000, back);
    },
    progress(done) {
      moved();
      box.classList.add('counts');
      pct.textContent = `${Math.round(100 * done)}%`;
      fill.style.transform = `translateX(${100 * Math.max(done, 0.06) - 100}%)`;
    },
    async gesture() {
      // Choosing graphics on the first-launch screen may reload the page: it then has no click of its own yet.
      if (navigator.userActivation?.hasBeenActive ?? true) return;
      const label = el('span', '', box, tx(PROMPT));
      await new Promise<void>((done) => {
        onKey = () => done();
        box.addEventListener('click', () => done(), { once: true });
      });
      onKey = () => undefined;
      label.remove();
    },
    keys: (f) => void (onKey = f),
  };
}
