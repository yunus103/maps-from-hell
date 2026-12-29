import type { L10n } from '../game/types';
import { RANKS, UNLOCKS, collectionCount, currentRankIndex, type RankDef, type Unlock } from '../game/progression';
import { RAISE_PER_RANK } from '../game/week';
import { UPDATES } from '../game/updates';
import { cosmetic } from '../game/cosmetics';
import { tx } from '../game/lang';
import { openDialog } from './dialog';
import { el, pic } from './hud';
import './career.css';

const powerPic = (rank: number) => `ui/items/${['moped', 'map', 'cards', 'parcels', 'money', 'clapper'][rank]}.webp`;
export const RAISE_PCT = Math.round(RAISE_PER_RANK * 100);

const T = {
  title: { tr: 'Rütbeler', en: 'Ranks' },
  about: { tr: 'Haftanın hedefini tuttur: terfi, %{n} zam ve YOLDAŞ’ın kasası senin.', en: "Hit the week's target: a promotion, a {n}% raise and YOLDAŞ's safe are yours." },
  here: { tr: 'Buradasın', en: 'You are here' },
  week: { tr: '{n}. hafta', en: 'Week {n}' },
  intern: { tr: 'YOLDAŞ ne derse o. Şimdilik.', en: 'Whatever YOLDAŞ says. For now.' },
  secret: { tr: 'Gelince görürsün', en: "You'll see when you get there" },
  cards: { tr: '+{n} yeni kart', en: '+{n} new cards' },
  new_cards: { tr: 'Yeni kartlar: {name}', en: 'New cards: {name}' },
  gift: { tr: 'Hediye: {name}', en: 'Gift: {name}' },
  cosmetic: { tr: 'Garajda açıldı: {name}', en: 'Now in the garage: {name}' },
  replay: { tr: 'Finali bir daha izle', en: 'Watch the finale again' },
  malf: { tr: 'Arızalar {found}/{total}', en: 'Malfunctions {found}/{total}' },
  stories: { tr: 'Hikâyeler {found}/{total}', en: 'Stories {found}/{total}' },
} satisfies Record<string, L10n>;
export const RANKS_LABEL: L10n = T.title;

// What a promotion opened besides the power: one line per kind.
const NAMES_MAX = 2;
export function unlockLines(unlocked: Unlock[]): string[] {
  const names = new Map<L10n, string[]>();
  const add = (kind: L10n, name?: L10n) => {
    if (name) names.set(kind, [...(names.get(kind) ?? []), tx(name)]);
  };
  for (const u of unlocked) {
    if (u.kind === 'card') add(T.new_cards, UPDATES.find((x) => x.id === u.id)?.name);
    else if (u.kind === 'cosmetic') add(u.gift ? T.gift : T.cosmetic, cosmetic(u.id)?.name);
  }
  return [...names].map(([kind, list]) => {
    const more = list.length - NAMES_MAX;
    return tx(kind, { name: list.slice(0, NAMES_MAX).join(', ') + (more > 0 ? ` +${more}` : '') });
  });
}

export function powerRow(parent: HTMLElement, rank: RankDef, cls: string) {
  if (!rank.power) return;
  const row = el('div', cls, parent);
  pic(powerPic(rank.index), '', 'won-ico', row);
  const text = el('div', 'won-text', row);
  el('strong', '', text, tx(rank.power.name));
  el('span', '', text, tx(rank.power.desc));
}

// The six ranks: what I have, what the next one brings, and for the later ones only their names.
// `replayFinale`: where the final scene can be started from.
export function openRanks(host: HTMLElement, opener?: HTMLElement | null, replayFinale?: () => void) {
  const d = openDialog(host, { cls: 'dlg-ranks', title: T.title, opener });
  el('p', 'rk-about', d.body, tx(T.about, { n: RAISE_PCT }));
  const now = currentRankIndex();
  const list = el('div', 'rk-list', d.body);
  for (const r of RANKS) {
    const known = r.index <= now + 1;
    const row = el('div', `rk${r.index === now ? ' now' : ''}${r.index < now ? ' done' : ''}${known ? '' : ' secret'}`, list);
    if (r.index >= now && known) pic(powerPic(r.index), '', 'rk-ico', row);
    else el('span', 'rk-ico', row, known ? '✓' : '?');
    const text = el('div', 'rk-text', row);
    const head = el('div', 'rk-head', text);
    el('strong', '', head, tx(r.name));
    el('span', 'rk-when', head, r.index === now ? tx(T.here) : r.index > now ? tx(T.week, { n: r.index }) : '');
    const what = !known ? tx(T.secret) : r.power ? `${tx(r.power.name)}: ${tx(r.power.desc)}` : tx(T.intern);
    const cards = UNLOCKS[r.index].filter((u) => u.kind === 'card').length;
    el('span', 'rk-what', text, r.index === now + 1 && cards ? `${what} ${tx(T.cards, { n: cards })}.` : what);
  }
  if (replayFinale && !RANKS[now + 1]) {
    const b = el('button', 'btn btn-secondary rk-replay', d.body);
    b.type = 'button';
    el('span', 'btn-label', b, tx(T.replay));
    b.onclick = () => {
      d.close();
      replayFinale();
    };
  }
  const m = collectionCount('malfunction');
  const s = collectionCount('story');
  el('p', 'rk-coll', d.body, `${tx(T.malf, { found: m.found, total: m.total })} · ${tx(T.stories, { found: s.found, total: s.total })}`);
}
