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

const SURE_MS = 400; // the second half of a double click doesn't count

type Button = (parent: HTMLElement, label: L10n, key: string, onClick: () => void, cls?: string) => HTMLButtonElement;
const small = (b: HTMLElement, text: string) => b.querySelector('.btn-label')!.append(el('small', 'btn-note', undefined, text));

export function resumeButtons(parent: HTMLElement, button: Button, run: SavedRun, go: { resume(): void; end(): void; restart(): void }) {
  const pay = money(run.money);
  small(button(parent, T.resume, 'Enter', go.resume, 'btn-primary btn-big'), tx(T.resume_sub, { t: run.clockText, pay }));
  // Nothing earned yet: nothing to close, the shift simply starts over.
  if (run.money < 1 && run.deliveries === 0) return void button(parent, T.restart, '', go.restart, 'btn-secondary btn-end-run');
  const end = button(parent, T.end, '', go.end, 'btn-secondary btn-end-run');
  small(end, tx(T.end_sub, { pay }));
  // It uses up one of the week's shifts, so the first press only asks.
  const act = end.onclick;
  end.onclick = () => {
    const at = performance.now();
    end.classList.add('btn-danger');
    end.querySelector('.btn-label')!.textContent = tx(T.sure);
    end.onclick = (e) => {
      if (performance.now() - at > SURE_MS) act?.call(end, e);
    };
  };
}

// On the pause screen's way out: nothing is lost.
export const keptNote = (quit: HTMLElement) => small(quit, tx(T.kept));
