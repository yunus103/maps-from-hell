import type { L10n, SavedRun } from '../game/types';
import { tx } from '../game/lang';
import { el, money } from './hud';

// The title's main buttons while a shift waits halfway: go on with it, or be done with it.
const T = {
  resume: { tr: 'Kaldığın yerden devam et', en: 'Pick up where you left off' },
  resume_sub: { tr: 'Saat {t} · bugün {pay}', en: '{t} · {pay} today' },
  end: { tr: 'Mesaiyi bitir', en: 'End the shift' },
  end_sub: { tr: '{pay} senin', en: 'Keep {pay}' },
  restart: { tr: 'Mesaiye baştan başla', en: 'Restart the shift' },
  sure: { tr: 'Emin misin? Mesai biter', en: 'Sure? The shift is over' },
  kept: { tr: 'Mesain seni bekler', en: 'Your shift will wait' },
} satisfies Record<string, L10n>;

// The second press on "end the shift" counts after this much quiet and not much later: whoever still taps from the
// loading screen, or brushed the button once, must not end a shift.
const SURE_MS = 600;
const ASKS_MS = 4000;

type Button = (parent: HTMLElement, label: L10n, key: string, onClick: () => void, cls?: string) => HTMLButtonElement;
const small = (b: HTMLElement, text: string) => b.querySelector('.btn-label')!.append(el('small', 'btn-note', undefined, text));

export const runNote = (run: SavedRun): string => tx(T.resume_sub, { t: run.clockText, pay: money(run.money) });

export function resumeButtons(parent: HTMLElement, button: Button, run: SavedRun, go: { resume(): void; end(): void; restart(): void }) {
  small(button(parent, T.resume, 'Enter', go.resume, 'btn-primary btn-big btn-resume'), runNote(run));
  // Nothing earned yet: nothing to close, the shift simply starts over.
  if (run.money < 1 && run.deliveries === 0) return void button(parent, T.restart, '', go.restart, 'btn-secondary btn-end-run');
  const end = button(parent, T.end, '', go.end, 'btn-secondary btn-end-run');
  const label = end.querySelector('.btn-label')!;
  const show = (asking: boolean) => {
    end.classList.toggle('btn-danger', asking);
    label.textContent = tx(asking ? T.sure : T.end);
    if (!asking) small(end, tx(T.end_sub, { pay: money(run.money) }));
  };
  show(false);
  // It uses up one of the week's shifts, so the first press only asks.
  const act = end.onclick;
  let pressed = -Infinity;
  let calm = 0;
  end.onclick = (e) => {
    const quiet = e.timeStamp - pressed;
    pressed = e.timeStamp;
    if (quiet > SURE_MS && quiet < ASKS_MS) return act?.call(end, e);
    show(true);
    clearTimeout(calm);
    calm = window.setTimeout(show, ASKS_MS, false);
  };
}

// On the pause screen's way out: nothing is lost.
export const keptNote = (quit: HTMLElement) => small(quit, tx(T.kept));
