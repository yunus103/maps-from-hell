import type { L10n } from '../game/types';
import { enterCode } from '../game/codes';
import { tx } from '../game/lang';
import { el } from './hud';
import { onViewportChange } from './viewport';

const T = {
  label: { en: 'Enter a code', tr: 'Kod gir' },
  go: { en: 'OK', tr: 'Tamam' },
} satisfies Record<string, L10n>;
const MAX_CODE = 40;

let open: HTMLInputElement | null = null; // the field of the settings on screen
// A phone's keyboard has just made the dialog smaller: the field is somewhere below its edge now.
onViewportChange(() => open && document.activeElement === open && open.scrollIntoView({ block: 'center' }));

/** The code box (game/codes.ts): a field, a button and one line of answer. */
export function codesRow(parent: HTMLElement) {
  const form = el('form', 'set-code', parent);
  form.noValidate = true;
  const label = el('label', 'set-label', form, tx(T.label));
  const field = el('input', 'set-code-field', form);
  field.type = 'text';
  field.id = label.htmlFor = 'code-field';
  field.maxLength = MAX_CODE;
  field.autocomplete = 'off';
  field.autocapitalize = 'characters';
  field.spellcheck = false;
  field.enterKeyHint = 'go';
  open = field;
  const go = el('button', 'btn btn-secondary set-code-go', form);
  go.type = 'submit';
  el('span', 'btn-label', go, tx(T.go));
  const answer = el('p', 'set-code-answer', form);
  answer.setAttribute('role', 'status');

  form.onsubmit = async (e) => {
    e.preventDefault();
    if (go.disabled || !field.value.trim()) return;
    go.disabled = true;
    const { ok, line } = await enterCode(field.value);
    go.disabled = false;
    answer.textContent = tx(line);
    answer.classList.toggle('bad', !ok);
    if (ok) field.value = '';
    else field.select();
    answer.scrollIntoView({ block: 'nearest' });
  };
}
