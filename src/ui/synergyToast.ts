import './cards.css';
import { tx } from '../game/lang';
import { synergyById } from '../game/synergies';
import type { SynergyId } from '../game/types';
import { el } from './hud';
import { S } from './strings';

const SHOW_MS = 3500;
const GAP_MS = 300;

// A short banner when a card completes a synergy. Several at once are queued and shown one after another.
export function createSynergyToast(root: HTMLElement): { show(id: SynergyId): void } {
  const box = el('div', 'syn-toast', root);
  const queue: SynergyId[] = [];
  let busy = false;

  function next() {
    const id = queue.shift();
    if (!id) { busy = false; return; }
    busy = true;
    const def = synergyById(id);
    box.textContent = '';
    el('div', 'syn-toast-kicker', box, `★ ${tx(S.syn_toast)}`);
    el('div', 'syn-toast-name', box, tx(def.name));
    el('div', 'syn-toast-desc', box, tx(def.desc));
    box.classList.add('show');
    setTimeout(() => {
      box.classList.remove('show');
      setTimeout(next, GAP_MS);
    }, SHOW_MS);
  }

  return {
    show(id) {
      queue.push(id);
      if (!busy) next();
    },
  };
}
