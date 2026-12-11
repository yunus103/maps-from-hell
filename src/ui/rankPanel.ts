import type { L10n } from '../game/types';
import type { ShiftProgress, Unlock } from '../game/progression';
import { collectionCount } from '../game/progression';
import { VEHICLES } from '../game/vehicles';
import { UPDATES } from '../game/updates';
import { cosmetic } from '../game/cosmetics';
import { getLang, tx } from '../game/lang';
import { el } from './hud';
import './career.css';

// "Terfi aldın! Artık {…}." by rank index.
const PROMOTED_TR = ['Stajyersin', 'Çaylaksın', 'Kuryesin', 'Kıdemli Kuryesin', 'Sokakların Kurdusun', "YOLDAŞ'a Muhtaç Değilsin"];

const PROMOTED_EN = [
  "Promoted! You're an Intern now.", "Promoted! You're a Rookie now.", "Promoted! You're a Courier now.",
  "Promoted! You're a Senior Courier now.", "Promoted! You're a Street Wolf now.", "Promoted! You don't need YOLDAŞ anymore.",
];

const T = {
  gained: { tr: '+{n} ★ rütbe puanı', en: '+{n} ★ rank points' },
  left: { tr: '{rank} için {n} ★ kaldı', en: '{n} ★ to {rank}' },
  top: { tr: 'Son rütbe. Bu şehir artık senden sorulur.', en: 'Top rank. The city answers to you now.' },
  vehicle: { tr: 'Galeride açıldı: {name}', en: 'Now at the dealer: {name}' },
  card: { tr: 'Kart havuzuna girdi: {name}', en: 'New in the card pool: {name}' },
  gift: { tr: 'Hediye: {name}', en: 'Gift: {name}' },
  cosmetic: { tr: 'Garajda açıldı: {name}', en: 'Now in the garage: {name}' },
  malf: { tr: 'Arızalar {found}/{total}', en: 'Malfunctions {found}/{total}' },
  stories: { tr: 'Hikâyeler {found}/{total}', en: 'Stories {found}/{total}' },
  stories_soon: { tr: 'Hikâyeler: yakında', en: 'Stories: coming soon' },
} satisfies Record<string, L10n>;

function unlockLine(u: Unlock): string | null {
  if (u.kind === 'vehicle') return tx(T.vehicle, { name: tx(VEHICLES[u.id].name) });
  if (u.kind === 'card') {
    const def = UPDATES.find((x) => x.id === u.id);
    return def ? tx(T.card, { name: tx(def.name) }) : null;
  }
  if (u.kind === 'cosmetic') {
    const def = cosmetic(u.id);
    return def ? tx(u.gift ? T.gift : T.cosmetic, { name: tx(def.name) }) : null;
  }
  return null;
}

export function buildRankPanel(parent: HTMLElement, p: ShiftProgress) {
  const { after } = p;
  const box = el('div', 'rank-panel', parent);
  const rankName = tx(after.rank.name);

  const top = el('div', 'rank-top', box);
  el('span', 'rank-gain', top, tx(T.gained, { n: Math.round(p.pointsGained) }));
  el('span', 'rank-name', top, rankName);

  if (p.rankUps.length > 0) {
    const last = p.rankUps[p.rankUps.length - 1];
    const text = getLang() === 'tr'
      ? `Terfi aldın! Artık ${PROMOTED_TR[last.index] ?? rankName}.`
      : PROMOTED_EN[last.index] ?? tx(last.name);
    el('div', 'rank-promo', box, text);
  }

  const next = after.next;
  if (next) {
    const span = Math.max(1, next.points - after.rank.points);
    const pct = Math.min(100, Math.max(0, ((after.points - after.rank.points) / span) * 100));
    const bar = el('div', 'rank-bar', box);
    el('div', 'rank-fill', bar).style.width = `${pct}%`;
    el('div', 'rank-left', box, tx(T.left, { rank: tx(next.name), n: Math.max(0, Math.ceil(next.points - after.points)) }));
  } else {
    el('div', 'rank-left', box, tx(T.top));
  }

  const lines = p.unlocked.map(unlockLine).filter((l): l is string => l !== null);
  if (lines.length > 0) {
    const ul = el('ul', 'rank-unlocks', box);
    for (const l of lines) el('li', 'rank-chip', ul, l);
  }

  const m = collectionCount('malfunction');
  const s = collectionCount('story');
  el('div', 'rank-coll', box, [
    tx(T.malf, { found: m.found, total: m.total }),
    s.total > 0 ? tx(T.stories, { found: s.found, total: s.total }) : tx(T.stories_soon),
  ].join(' · '));
}
