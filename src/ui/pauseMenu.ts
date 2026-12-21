import type { L10n } from '../game/types';
import { tx } from '../game/lang';
import { el } from './hud';
import { FB, openFeedback } from './feedbackForm';
import { openSettings, SS } from './settingsPanel';

const PRIVACY: L10n = { en: 'Privacy', tr: 'Gizlilik' };

// The pause menu's Settings and Feedback buttons (each opens a dialog over the pause screen) and the privacy link.
export function pauseMenuExtras(buttons: HTMLElement, footer: HTMLElement) {
  for (const [label, open] of [[SS.settings, openSettings], [FB.title, openFeedback]] as const) {
    const b = el('button', 'btn btn-secondary', buttons);
    b.type = 'button';
    el('span', 'btn-label', b, tx(label));
    b.onclick = () => open(b.closest<HTMLElement>('.screen') ?? buttons, b);
  }
  const link = el('a', 'pause-privacy', footer, tx(PRIVACY));
  link.href = '/privacy.html';
  link.target = '_blank';
  link.rel = 'noopener';
}
