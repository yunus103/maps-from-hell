import './goal.css';
import type { L10n } from '../game/types';
import type { GoalResult, GoalView } from '../game/goalWatch';
import type { GoalUnit } from '../game/goals';
import { goalNow } from '../game/goalWatch';
import { dareLeft } from '../game/encounters';
import { onLangChange, tx } from '../game/lang';
import { playSfx } from '../sfx';
import { el, money, pic } from './hud';
import { decimal } from './format';

// The shift's dare (game/goalWatch.ts) wherever it shows: a line on the board, a small count beside the safe while
// driving, a stamp when it is done, a block on the slip.

const STAMP_PIC = 'ui/icons/stamp.svg';
export const GT = {
  dare: { tr: 'Günün iddiası', en: 'Dare of the day' },
  stamped: { tr: 'Damgalandı!', en: 'Stamped!' },
  stamps: { tr: '{n}. damga', en: 'Stamp no. {n}' },
  time: { tr: 'Süre', en: 'Time' },
} satisfies Record<string, L10n>;

const DONE_MS = 3600;
const clockText = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

function amount(n: number, unit: GoalUnit): string {
  if (unit === 'lira') return money(n);
  if (unit === 'time') return clockText(n);
  return unit === 'km' ? decimal(n, 1) : String(Math.floor(n));
}
export const progressText = (g: { have: number; target: number; unit: GoalUnit }) => `${amount(g.have, g.unit)}/${amount(g.target, g.unit).replace('₺', '')}`;

// The stamp is shown once: over the road, or on the next board when the dare was done at a door.
let told = true;
function stampSound() {
  told = true;
  playSfx('stamp');
  window.setTimeout(() => playSfx('coin', 0.5), 350);
}

// ---------- the board ----------
export function goalLine(parent: HTMLElement): boolean {
  const g = goalNow();
  if (!g) return false;
  const fresh = g.done && !told;
  const line = el('p', `goal-line${fresh ? ' fresh' : ''}`, parent);
  pic(STAMP_PIC, '', 'goal-ico', line);
  el('span', 'goal-tag', line, tx(GT.dare));
  el('strong', 'goal-name', line, `${tx(g.name)}:`);
  line.append(` ${g.done ? tx(GT.stamped) : tx(g.text)} `);
  el('span', 'goal-pay num', line, !g.done && g.have > 0 ? progressText(g) : `+${money(g.reward)}`);
  if (fresh) stampSound();
  return true;
}

// ---------- while driving ----------
export interface GoalChip {
  update(busy: boolean): void; // busy: something else has the eye (the tip's note, a receipt, a scene), so the chip waits
}

export function createGoalChip(tipRow: HTMLElement): GoalChip {
  const chip = el('div', 'chip chip-goal', tipRow);
  pic(STAMP_PIC, '', 'chip-ico', chip);
  const body = el('span', 'chip-body', chip);
  const nameEl = el('span', 'chip-name', body);
  const val = el('span', 'chip-val num', body);
  const card = el('div', 'goal-done', tipRow);
  let shown = ''; // what the chip says
  let id = ''; // the dare it says it about
  let have = 0;
  let lang = 0;
  onLangChange(() => lang++);

  function celebrate(g: GoalView) {
    card.replaceChildren();
    const mark = el('span', 'goal-mark', card);
    pic(STAMP_PIC, '✓', 'goal-mark-ico', mark);
    const text = el('span', 'goal-done-text', card);
    el('strong', '', text, tx(GT.stamped));
    el('span', '', text, tx(g.name));
    el('strong', 'goal-done-pay num', card, `+${money(g.reward)}`);
    card.classList.add('show');
    stampSound();
    window.setTimeout(() => card.classList.remove('show'), DONE_MS);
  }

  return {
    update(busy) {
      const g = goalNow();
      const bet = dareLeft(); // a bet made on the road runs on a clock, and takes the chip meanwhile
      chip.classList.toggle('on', bet !== null || (!!g && !g.done));
      if (bet !== null) {
        shown = '';
        val.textContent = clockText(Math.max(0, bet));
        nameEl.textContent = chip.title = tx(GT.time);
        chip.classList.add('clocked');
        return;
      }
      if (!g) {
        id = '';
        return;
      }
      if (g.id !== id) {
        // A new shift, or one gone back to: what was done before is not news.
        id = g.id;
        have = g.have;
        told = g.done;
      }
      if (g.done) {
        if (!told && !busy) celebrate(g);
        return;
      }
      told = false;
      const text = g.clock !== null ? clockText(g.clock) : progressText(g);
      if (text + lang !== shown) {
        shown = text + lang;
        val.textContent = text;
        nameEl.textContent = tx(g.name);
        chip.title = `${tx(g.name)}: ${tx(g.text)}`;
        chip.classList.toggle('clocked', g.clock !== null);
      }
      if (busy) return;
      if (g.have > have && !g.quiet) chip.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.22)', background: '#ffd9a8' }, { transform: 'scale(1)' }], 450);
      have = g.have;
    },
  };
}

// ---------- the slip ----------
export function goalBlock(parent: HTMLElement, g: GoalResult) {
  const box = el('div', `end-goal${g.done ? ' done' : ''}`, parent);
  pic(STAMP_PIC, '✓', 'end-goal-ico', box);
  const text = el('div', 'end-goal-text', box);
  el('strong', '', text, tx(g.name));
  box.title = tx(g.text);
  if (g.stamp) el('strong', 'end-goal-new', text, tx(GT.stamps, { n: g.stamps }));
  el('strong', 'end-goal-val num', box, g.done ? `+${money(g.reward)}` : progressText(g));
}
