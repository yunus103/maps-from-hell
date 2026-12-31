import './dialog.css';
import type { L10n } from '../game/types';
import { tx } from '../game/lang';
import { el } from './hud';
import { S } from './strings';

// A modal over a screen: dimmed backdrop, title, optional tabs row, Close (Esc), scrolling body. Same shell as the
// card guide (cards.css .cg-*). It lives inside `host`, so it leaves with that screen.
export interface Dialog {
  wrap: HTMLElement;
  head: HTMLElement;
  body: HTMLElement;
  close: () => void;
}

const isField = (t: EventTarget | null) =>
  t instanceof HTMLInputElement || t instanceof HTMLTextAreaElement || t instanceof HTMLSelectElement;

export function openDialog(
  host: HTMLElement,
  // fieldFirst: Escape in a text field only leaves the field, the next one closes.
  o: { cls: string; title: L10n; opener?: HTMLElement | null; onKey?: (e: KeyboardEvent) => boolean; fieldFirst?: boolean },
): Dialog {
  const wrap = el('div', `cg dlg ${o.cls}`, host);
  const shell = el('div', 'cg-shell dlg-shell', wrap);
  shell.setAttribute('role', 'dialog');
  shell.setAttribute('aria-modal', 'true');
  shell.setAttribute('aria-label', tx(o.title));
  const head = el('div', 'cg-head', shell);
  el('h2', 'cg-title', head, tx(o.title));
  const closeBtn = el('button', 'btn cg-close', head);
  closeBtn.type = 'button';
  el('span', 'btn-label', closeBtn, tx(S.guide_close));
  el('kbd', 'kbd', closeBtn, 'Esc');
  const body = el('div', 'cg-body dlg-body', shell);

  function close() {
    window.removeEventListener('keydown', onKey, true);
    wrap.remove();
    o.opener?.focus({ preventScroll: true });
  }
  closeBtn.onclick = close;
  wrap.onclick = (e) => {
    if (e.target === wrap) close();
  };

  // Capture phase: runs before the pause/menu/driving keys and keeps them from seeing it. Typing in a field keeps
  // its default (letters, space, arrows), but no game key reacts to it.
  function onKey(e: KeyboardEvent) {
    if (!wrap.isConnected) return window.removeEventListener('keydown', onKey, true); // its screen went away
    e.stopImmediatePropagation();
    if (e.key === 'Escape') {
      if (o.fieldFirst && e.target instanceof HTMLInputElement && e.target.type === 'text') e.target.blur();
      else if (!e.repeat) close();
      return e.preventDefault();
    }
    if (isField(e.target)) return;
    if (!e.repeat && o.onKey?.(e)) return e.preventDefault();
    if (e.key === 'Tab' || e.key === 'Enter' || e.key === ' ') return; // native focus and button activation
    e.preventDefault();
  }
  window.addEventListener('keydown', onKey, true);
  closeBtn.focus({ preventScroll: true });
  return { wrap, head, body, close };
}

// Tab buttons in the dialog's head (before Close); number keys 1… pick them. Returns the selector.
export function dialogTabs<T extends string>(d: Dialog, tabs: { id: T; label: L10n }[], show: (id: T) => void) {
  const row = el('div', 'cg-tabs', d.head);
  row.setAttribute('role', 'tablist');
  d.head.insertBefore(row, d.head.querySelector('.cg-close'));
  const buttons = tabs.map((t, i) => {
    const b = el('button', 'cg-tab', row, tx(t.label));
    b.type = 'button';
    b.setAttribute('role', 'tab');
    b.title = `${tx(t.label)} (${i + 1})`;
    b.onclick = () => select(t.id);
    return b;
  });
  function select(id: T) {
    tabs.forEach((t, i) => {
      buttons[i].classList.toggle('on', t.id === id);
      buttons[i].setAttribute('aria-selected', String(t.id === id));
    });
    d.body.textContent = '';
    d.body.scrollTop = 0;
    show(id);
  }
  const key = (e: KeyboardEvent) => {
    const n = Number(e.key) - 1;
    if (!(n >= 0 && n < tabs.length)) return false;
    select(tabs[n].id);
    return true;
  };
  return { select, key };
}
