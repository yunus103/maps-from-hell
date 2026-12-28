import type { L10n } from '../game/types';
import { CITIES, type CityId } from '../game/cities';
import { lastCity } from '../game/progression';
import { weekView } from '../game/week';
import { tx } from '../game/lang';
import { el } from './hud';
import { weekStrip } from './weekScreens';
import './career.css';

const T = {
  title: { tr: 'Bugün nerede mesai?', en: 'Where are you working today?' },
  start: { tr: 'Burada başla', en: 'Start here' },
  soon: { tr: 'Yakında', en: 'Coming soon' },
  back: { tr: 'Ana menüye dön', en: 'Back to title' },
} satisfies Record<string, L10n>;

type Button = (parent: HTMLElement, label: L10n, key: string, onClick: () => void, cls?: string) => HTMLButtonElement;

export interface CityPickerDeps {
  button: Button;
  act(f: () => void): void;
  pick(id: CityId): void;
  back(): void;
}

// The selection lives here so a language rebuild keeps it; a fresh entry starts from the last city played.
export function createCityPicker(deps: CityPickerDeps) {
  let selected: CityId = lastCity();
  const cards = new Map<CityId, HTMLElement>();

  function select(id: CityId) {
    selected = id;
    for (const [cid, c] of cards) c.classList.toggle('sel', cid === id);
  }

  function build(parent: HTMLElement, relang: boolean) {
    if (!relang) selected = lastCity();
    cards.clear();
    const sc = el('div', 'screen city-pick', parent); // a .screen: insets, dimmed scene, scrolls when tall
    el('h2', 'scr-title', sc, tx(T.title));
    weekStrip(sc, weekView(), 0, true);
    const row = el('div', 'city-cards', sc);
    CITIES.forEach((c, i) => {
      const card = el(c.open ? 'button' : 'div', `city-card${c.open ? '' : ' locked'}`, row);
      el('div', 'city-name', card, tx(c.name));
      el('div', 'city-blurb', card, tx(c.open ? c.blurb : T.soon));
      if (!c.open) return;
      (card as HTMLButtonElement).type = 'button';
      el('kbd', 'kbd city-key', card, String(i + 1));
      card.onclick = () => select(c.id);
      cards.set(c.id, card);
    });
    select(selected);
    const btns = el('div', 'city-btns', sc);
    deps.button(btns, T.start, 'Enter', () => deps.pick(selected), 'btn-primary btn-big');
    deps.button(btns, T.back, 'Esc', deps.back, 'btn-secondary');
  }

  function step(dir: 1 | -1) {
    const open = CITIES.filter((c) => c.open);
    const at = open.findIndex((c) => c.id === selected);
    select(open[(at + dir + open.length) % open.length].id);
  }

  // true when the key was used
  function key(k: string): boolean {
    if (k === 'Enter') deps.act(() => deps.pick(selected));
    else if (k === 'Escape') deps.act(deps.back);
    else if (k === 'ArrowRight' || k === 'ArrowDown') step(1);
    else if (k === 'ArrowLeft' || k === 'ArrowUp') step(-1);
    else if (k === '1' || k === '2' || k === '3') {
      const c = CITIES[Number(k) - 1];
      if (c?.open) select(c.id);
    } else return false;
    return true;
  }

  return { build, key };
}
