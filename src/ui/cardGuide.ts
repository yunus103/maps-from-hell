import './cards.css';
import { tx } from '../game/lang';
import { collectionCount, cardRankDef, isCardUnlocked, isFound } from '../game/progression';
import { activeSynergies, BUILDS, SYNERGIES } from '../game/synergies';
import { UPDATES, cardById } from '../game/updates';
import type { CardTag, L10n, UpdateDef, UpdateId } from '../game/types';
import { el } from './hud';
import { S } from './strings';

const TAG_LABEL: Record<CardTag, L10n> = {
  lie: S.tag_lie, drift: S.tag_drift, passenger: S.tag_passenger, package: S.tag_package,
  local: S.tag_local, car: S.tag_car, money: S.tag_money, nav: S.tag_nav,
};
const RARITY_LABEL: Record<'rare' | 'legendary', L10n> = { rare: S.card_rare, legendary: S.card_legendary };

export function tagChips(parent: HTMLElement, tags: CardTag[]): void {
  if (tags.length === 0) return;
  const row = el('div', 'tag-row', parent);
  for (const t of tags) el('span', `tag tag-${t}`, row, tx(TAG_LABEL[t]));
}

export const rarityLabel = (r: UpdateDef['rarity']): string => (r === 'common' ? '' : tx(RARITY_LABEL[r]));

type Tab = 'cards' | 'syn' | 'builds';
const TABS: { id: Tab; label: L10n }[] = [
  { id: 'cards', label: S.guide_tab_cards },
  { id: 'syn', label: S.guide_tab_syn },
  { id: 'builds', label: S.guide_tab_builds },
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
    else if (e.key >= '1' && e.key <= '3') setTab(TABS[Number(e.key) - 1].id);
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
    else if (tab === 'syn') buildSynergies(body);
    else buildBuilds(body);
  }
  setTab('cards');
  close.focus();
}

const cardName = (id: UpdateId): string => tx(cardById(id).name);

function buildCards(body: HTMLElement): void {
  el('p', 'cg-about', body, tx(S.guide_about_cards));
  const section = (title: L10n, list: UpdateDef[]) => {
    el('h3', 'cg-sec', body, tx(title));
    const grid = el('div', 'cg-grid', body);
    for (const u of list) {
      const unlocked = isCardUnlocked(u.id);
      const c = el('div', `cg-card fam-${u.family} rar-${u.rarity}${unlocked ? '' : ' locked'}`, grid);
      if (!unlocked) {
        el('div', 'cg-card-name', c, '???');
        el('div', 'cg-card-desc', c, tx(S.guide_locked, { rank: tx(cardRankDef(u.id).name) }));
        continue;
      }
      const top = el('div', 'cg-card-top', c);
      el('div', 'cg-card-name', top, tx(u.name));
      if (u.rarity !== 'common') el('span', `rar-chip rar-${u.rarity}`, top, rarityLabel(u.rarity));
      el('div', 'cg-card-desc', c, tx(u.desc));
      if (u.upgradeOf) el('div', 'cg-card-note', c, tx(S.guide_upgrade_of, { name: cardName(u.upgradeOf) }));
      tagChips(c, u.tags);
    }
  };
  section(S.guide_perks, UPDATES.filter((u) => u.family === 'perk'));
  section(S.guide_updates, UPDATES.filter((u) => u.family === 'update'));
}

function buildSynergies(body: HTMLElement): void {
  el('p', 'cg-about', body, tx(S.guide_about_syn));
  const { found, total } = collectionCount('synergy');
  el('div', 'cg-collection', body, tx(S.guide_collection, { found, total }));
  const list = el('div', 'cg-list', body);
  for (const s of SYNERGIES) {
    const known = !s.hidden || isFound('synergy', s.id);
    const r = el('div', `cg-syn${known ? '' : ' locked'}`, list);
    el('div', 'cg-card-name', r, known ? tx(s.name) : '???');
    const pair = el('div', 'cg-pair', r);
    s.cards.forEach((slot, i) => {
      if (i > 0) el('span', 'cg-plus', pair, '+');
      el('span', 'cg-slot', pair, known ? slot.map(cardName).join(` ${tx(S.guide_or)} `) : '???');
    });
    el('div', 'cg-card-desc', r, known ? tx(s.desc) : '???');
  }
}

// A build has no effect of its own: what it does is its cards' effects plus the synergies the three complete, all
// read from the card and synergy data. Locked cards and undiscovered hidden synergies stay masked as elsewhere.
function buildBuilds(body: HTMLElement): void {
  el('p', 'cg-about', body, tx(S.guide_about_builds));
  const list = el('div', 'cg-list', body);
  for (const b of BUILDS) {
    const r = el('div', 'cg-syn cg-build', list);
    el('div', 'cg-card-name', r, tx(b.name));
    const pair = el('div', 'cg-pair', r);
    b.cards.forEach((id, i) => {
      if (i > 0) el('span', 'cg-plus', pair, '+');
      el('span', 'cg-slot', pair, cardName(id));
    });
    const effects = el('ul', 'cg-effects', r);
    for (const id of b.cards) {
      const li = el('li', '', effects);
      el('b', '', li, cardName(id));
      const u = cardById(id);
      el('span', '', li, isCardUnlocked(id) ? tx(u.desc) : tx(S.guide_build_locked, { rank: tx(cardRankDef(id).name) }));
    }
    const syns = activeSynergies(b.cards);
    if (syns.length > 0) {
      el('div', 'cg-build-sec', r, tx(S.guide_build_syn));
      const sl = el('ul', 'cg-effects', r);
      for (const syn of syns) {
        const li = el('li', '', sl);
        if (syn.hidden && !isFound('synergy', syn.id)) {
          el('b', '', li, '???');
          el('span', '', li, tx(S.guide_hidden_syn));
        } else {
          el('b', '', li, tx(syn.name));
          el('span', '', li, tx(syn.desc));
        }
      }
    }
    el('div', 'cg-quote', r, `YOLDAŞ: “${tx(b.comment)}”`);
  }
}
