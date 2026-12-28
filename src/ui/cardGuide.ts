import './cards.css';
import { tx } from '../game/lang';
import { cardRankDef, isCardUnlocked, isFound } from '../game/progression';
import { UPDATES, cardById } from '../game/updates';
import type { L10n, UpdateDef } from '../game/types';
import { el, pic } from './hud';
import { cardArt } from './cardArt';
import { S } from './strings';

type Tab = 'cards' | 'updates';
const TABS: { id: Tab; label: L10n }[] = [
  { id: 'cards', label: S.guide_tab_cards },
  { id: 'updates', label: S.guide_tab_updates },
];

let closeCurrent: (() => void) | null = null;

// Full-screen card guide. Closes with the button, Escape, or a click on the backdrop.
export function openCardGuide(root: HTMLElement): void {
  if (closeCurrent) return;
  const opener = document.activeElement as HTMLElement | null;
  let tab: Tab = 'cards';
  const wrap = el('div', 'cg', root);
  const shell = el('div', 'cg-shell', wrap);
  shell.setAttribute('role', 'dialog');
  shell.setAttribute('aria-modal', 'true');
  const head = el('div', 'cg-head', shell);
  el('h2', 'cg-title', head, tx(S.guide_title));
  const tabs = el('div', 'cg-tabs', head);
  const close = el('button', 'btn cg-close', head);
  close.type = 'button';
  el('span', 'btn-label', close, tx(S.guide_close));
  el('kbd', 'kbd', close, 'Esc');
  const body = el('div', 'cg-body', shell);

  function shut() {
    window.removeEventListener('keydown', onKey, true);
    wrap.remove();
    closeCurrent = null;
    opener?.focus?.();
  }
  closeCurrent = shut;
  close.onclick = shut;
  wrap.onclick = (e) => { if (e.target === wrap) shut(); };

  // Capture phase: runs before the pause/menu keys and keeps them from seeing it.
  function onKey(e: KeyboardEvent) {
    e.stopImmediatePropagation();
    if (e.repeat) return;
    if (e.key === 'Escape') shut();
    else if (e.key === '1' || e.key === '2') setTab(TABS[Number(e.key) - 1].id);
    else if (e.key === 'Tab' || e.key === 'Enter' || e.key === ' ') return; // native focus handling
    e.preventDefault();
  }
  window.addEventListener('keydown', onKey, true);

  const tabButtons = new Map<Tab, HTMLButtonElement>();
  TABS.forEach((t, i) => {
    const b = el('button', 'cg-tab', tabs);
    b.type = 'button';
    el('span', '', b, tx(t.label));
    el('kbd', 'kbd', b, String(i + 1));
    b.onclick = () => setTab(t.id);
    tabButtons.set(t.id, b);
  });

  function setTab(t: Tab) {
    tab = t;
    for (const [id, b] of tabButtons) b.classList.toggle('on', id === tab);
    body.textContent = '';
    body.scrollTop = 0;
    if (tab === 'cards') buildCards(body);
    else buildUpdates(body);
  }
  setTab('cards');
  close.focus();
}

const isUpdate = (u: UpdateDef) => u.family === 'update';

export function cardIcon(u: UpdateDef, cls: string, parent?: HTMLElement): HTMLElement {
  const { icon } = cardArt(u.id);
  return icon.includes('.') ? pic(`ui/icons/${icon}`, '', cls, parent) : el('span', `${cls} fb`, parent, icon);
}

function tile(grid: HTMLElement, u: UpdateDef, masked: string | null): HTMLElement {
  const c = el('div', `cg-card fam-${u.family}${masked ? ' locked' : ''}`, grid);
  if (masked) el('span', 'cg-card-ico fb', c, '🔒');
  else cardIcon(u, 'cg-card-ico', c);
  const text = el('div', 'cg-card-text', c);
  el('div', 'cg-card-name', text, masked ? '???' : tx(u.name));
  el('div', 'cg-card-desc', text, masked ?? tx(u.desc));
  return text;
}

function buildCards(body: HTMLElement): void {
  el('p', 'cg-about', body, tx(S.guide_about_cards));
  const grid = el('div', 'cg-grid', body);
  const cards = UPDATES.filter((u) => !isUpdate(u)).sort((a, b) => cardRankDef(a.id).index - cardRankDef(b.id).index);
  for (const u of cards) {
    const text = tile(grid, u, isCardUnlocked(u.id) ? null : tx(S.guide_locked, { rank: tx(cardRankDef(u.id).name) }));
    if (u.upgradeOf && isCardUnlocked(u.id)) el('div', 'cg-card-note', text, tx(S.guide_upgrade_of, { name: tx(cardById(u.upgradeOf).name) }));
  }
}

function buildUpdates(body: HTMLElement): void {
  const all = UPDATES.filter(isUpdate);
  const seen = (u: UpdateDef) => isFound('malfunction', `card_${u.id}`);
  el('p', 'cg-about', body, `${tx(S.guide_about_updates)} ${all.filter(seen).length}/${all.length}`);
  const grid = el('div', 'cg-grid', body);
  for (const u of [...all].sort((a, b) => Number(seen(b)) - Number(seen(a)))) tile(grid, u, seen(u) ? null : tx(S.guide_unseen));
}
