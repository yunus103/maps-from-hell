import './introGate.css';
import type { L10n } from '../game/types';
import { tx } from '../game/lang';
import { el } from './hud';

// The part of the intro every page load carries: a black cover, and the keyboard while it runs. The player itself
// (ui/intro.ts) is loaded only when the intro is about to play.

const PROMPT: L10n = { tr: 'Başlamak için tıkla ya da bir tuşa bas', en: 'Click or press a key to start' };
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
  cover(on: boolean): void;
  gesture(): Promise<void>; // resolves once the page may play sound; asks for a click or key if it may not yet
  keys(f: ((code: string) => void) | null): void; // null: the keyboard goes back to the game
}

export function createIntroGate(root: HTMLElement): IntroGate {
  const box = el('div', 'intro-cover', root);
  return {
    cover: (on) => void box.classList.toggle('on', on),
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
