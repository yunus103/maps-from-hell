import './nav.css';
import type { L10n, NavView, YoldasMood } from '../game/types';
import { onLangChange, tx } from '../game/lang';
import { S } from './strings';
import { el } from './hud';

const LABELS: L10n[] = [S.mood_0, S.mood_1, S.mood_2, S.mood_3];

// 4-step YOLDAŞ mood meter on the phone card: segments fill calm → livid, the label names the level.
export function createMoodMeter(parent: HTMLElement) {
  const root = el('div', 'mood-meter', parent);
  const segs = el('div', 'mood-segs', root);
  for (let i = 0; i < 4; i++) el('i', '', segs);
  const label = el('span', 'mood-label', root);

  let level: YoldasMood | -1 = -1;
  let visible = true;

  function paint() {
    if (level < 0) return;
    label.textContent = tx(LABELS[level]);
  }
  onLangChange(paint);

  function update(nav: NavView) {
    const on = nav.target !== null;
    if (on !== visible) {
      visible = on;
      root.classList.toggle('hidden', !on);
    }
    if (nav.mood === level) return;
    const first = level < 0;
    level = nav.mood;
    root.dataset.level = String(level);
    paint();
    if (!first) {
      root.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.18)' }, { transform: 'scale(1)' }], {
        duration: 420, easing: 'cubic-bezier(.2,.9,.3,1.3)',
      });
    }
  }

  return { update };
}
