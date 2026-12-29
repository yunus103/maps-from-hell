import type { UpdateDef } from '../game/types';
import { tx } from '../game/lang';
import { cardIcon } from './cardGuide';
import { el } from './hud';
import { S } from './strings';

// The front of an update or courier card; fills its parent.
export function drawnCard(u: UpdateDef): HTMLElement {
  const perk = u.family === 'perk';
  const card = el('div', `upd-img upd-fb${perk ? ' upd-perk-card' : ''}`);
  const panel = el('div', 'upd-fb-panel', card);
  el('div', 'upd-fb-title', panel, tx(u.name));
  cardIcon(u, 'upd-fb-art', panel);
  el('div', 'upd-fb-brand', panel, tx(perk ? S.card_brand_perk : S.card_brand_update));
  return card;
}
