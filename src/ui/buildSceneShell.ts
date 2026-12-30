// What a cutscene of the scrap car lives in, there from the press on: a black layer with the day's stamp that covers the
// loading, and skipping by tap, key and pad. Nothing underneath hears a key meanwhile. buildScenePlayer.ts fills it.
import './buildScene.css';
import { BUILD_STEPS, type BuildStep } from '../game/builds';
import { tx } from '../game/lang';
import { SCENE_TEXT, SCENE_TITLE } from './buildSceneLines';
import { el } from './hud';

const SKIP_GRACE_MS = 700; // the press that started it, given twice, is not a skip
const LEAVE_MS = 320; // as the CSS
const PAD_SKIP = [0, 1, 9]; // A, B, Start
const SKIP_KEYS = /^(Enter|Escape|Backspace|Arrow.*|.)$/;

/** A question on screen: only the button, Escape and what is not taken here skip then. */
export interface SceneQuestion {
  key(e: KeyboardEvent): boolean; // true: taken
  confirm(): void;
}
export interface SceneShell {
  layer: HTMLElement;
  view: HTMLElement; // where the picture goes
  foot: HTMLElement;
  question: SceneQuestion | null;
  age(): number; // ms since the press
  lift(): void; // the picture is there
  close(then: () => void): void; // fades away; closed to everything underneath until it has
}

export function openShell(root: HTMLElement, step: BuildStep, day: number, onSkip: () => void): SceneShell {
  const since = performance.now();
  const layer = el('div', `bs is-${step}`, root);
  layer.setAttribute('role', 'dialog');
  layer.setAttribute('aria-label', tx(SCENE_TITLE[step]));
  const view = el('div', 'bs-view', layer);
  const head = el('div', 'bs-head', layer);
  el('b', '', head, tx(SCENE_TEXT.day, { n: day }));
  el('span', '', head, tx(SCENE_TITLE[step]));
  const dots = el('span', 'bs-dots', head);
  BUILD_STEPS.forEach((_, i) => el('i', i < day ? 'on' : '', dots));
  const cover = el('div', 'bs-cover', layer);
  const stamp = el('div', 'bs-stamp', cover);
  el('b', '', stamp, tx(SCENE_TEXT.day, { n: day }));
  el('span', '', stamp, tx(SCENE_TITLE[step]));
  const foot = el('div', 'bs-foot', layer);
  const skipper = el('button', 'bs-skip', foot, `${tx(SCENE_TEXT.skip)} ›`);
  skipper.type = 'button';

  const shell: SceneShell = {
    layer, view, foot, question: null,
    age: () => performance.now() - since,
    lift: () => layer.classList.add('is-on'),
    close(then) {
      layer.classList.add('is-out');
      setTimeout(() => {
        open = false;
        window.removeEventListener('keydown', onKey, true);
        layer.remove();
        if (before?.isConnected) before.focus({ preventScroll: true });
        then();
      }, LEAVE_MS);
    },
  };

  const skip = () => void (shell.age() >= SKIP_GRACE_MS && onSkip());
  layer.onclick = (e) => {
    if (!shell.question || e.target === skipper) skip();
  };

  // The button that was pressed keeps the focus otherwise, and hears the next Space.
  const before = document.activeElement instanceof HTMLElement && document.activeElement !== document.body ? document.activeElement : null;
  before?.blur();
  function nextButton(back: boolean) {
    const stops = [...layer.querySelectorAll('button')].filter((b) => b.tabIndex >= 0 && !b.closest('[inert]'));
    const at = stops.indexOf(document.activeElement as HTMLButtonElement);
    stops[(at + (back ? (at < 0 ? 0 : -1) : 1) + stops.length) % stops.length]?.focus();
  }
  // Releases go through: whatever was held down when it started is let go underneath.
  function onKey(e: KeyboardEvent) {
    e.stopImmediatePropagation();
    if (e.key === 'Tab') {
      e.preventDefault();
      return nextButton(e.shiftKey);
    }
    if (e.ctrlKey || e.metaKey || e.altKey || !SKIP_KEYS.test(e.key)) return;
    e.preventDefault();
    if (e.repeat) return;
    const pressed = document.activeElement === skipper && (e.key === 'Enter' || e.key === ' ');
    if (pressed || !shell.question) skip();
    else if (!shell.question.key(e) && e.key === 'Escape') skip();
  }
  window.addEventListener('keydown', onKey, true);

  let open = true;
  let padHeld = true; // a button still down from before is not a press
  requestAnimationFrame(function poll() {
    if (!open) return;
    requestAnimationFrame(poll);
    const held = [...(navigator.getGamepads?.() ?? [])].some((g) => g?.connected && PAD_SKIP.some((b) => g.buttons[b]?.pressed));
    if (held && !padHeld) shell.question ? shell.question.confirm() : skip();
    padHeld = held;
  });
  return shell;
}
