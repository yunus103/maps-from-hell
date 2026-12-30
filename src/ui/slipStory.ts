import './slipStory.css';
import type { DayHours, L10n, ShiftSummary, UpdateDef, YoldasMood } from '../game/types';
import type { CardGain } from '../game/shiftLog';
import type { Ahead } from '../game/ahead';
import type { PartId } from '../game/economy';
import type { GarageTab } from '../game/garageStop';
import { COLLECTION_KEYS, collections, type CollectionKey } from '../game/collections';
import { cardById } from '../game/updates';
import { lieText } from '../game/lieText';
import { tx } from '../game/lang';
import { hoursText } from '../game/dayHours';
import { crashPhoto } from '../share/crashPhoto';
import { cardPic, vehiclePic } from './pics';
import { el, money, pic } from './hud';
import { tomorrowRow } from './rewardTrack';
import { yoldasPic } from './yoldasLook';

// What the shift end tells besides sums: the lie of the day, what the cards did, what waits next, what is still to find.

const T = {
  lie: { tr: 'Günün yalanı', en: 'Lie of the day' },
  caught_lie: { tr: 'Yutmadığın yalan', en: 'The one you saw through' },
  took: { tr: '{pay} kasasına gitti', en: '{pay} went into her safe' },
  took_none: { tr: 'Bahşiş boştu, bir şey alamadı', en: 'No tip to take. She got nothing' },
  kept: { tr: '{pay} cebinde kaldı', en: '{pay} stayed in your pocket' },
  rematch: { tr: 'Rövanş: {pay} kaptırdığın köşeyi geri aldın', en: 'Rematch won: the corner where you lost {pay}' },
  rematch_free: { tr: 'Rövanş: kandığın köşeyi geri aldın', en: 'Rematch won: the corner that fooled you' },
  caught: { tr: '{n} yakaladın', en: '{n} caught' },
  believed: { tr: '{n} yuttun', en: '{n} believed' },
  best_tip: { tr: 'Günün bahşişi', en: 'Tip of the day' },
  best_tip_from: { tr: '{who} eli açık çıktı', en: '{who} paid up' },
  best_tip_some: { tr: 'Bir müşteri eli açık çıktı', en: 'A customer paid up' },
  best_tip_sub: { tr: '{pay} bahşiş, YOLDAŞ dokunamadı', en: "{pay} tip, and YOLDAŞ couldn't touch it" },
  quiet: { tr: 'Sakin bir gün', en: 'A quiet day' },
  quiet_main: { tr: 'Bugün kapı çalmadın', en: 'You rang no doorbells today' },
  quiet_sub: { tr: 'YOLDAŞ yalan söyleyecek adam bulamadı.', en: 'YOLDAŞ had nobody to lie to.' },
  cards: { tr: 'Kartların', en: 'Your cards' },
  card_saved: { tr: '{pay} kurtardı', en: 'saved {pay}' },
  card_times: { tr: '{n} kez yetişti', en: 'helped {n}×' },
  tomorrow: { tr: 'Yarın', en: 'Tomorrow' },
  planned: { tr: 'plan: {hours}', en: 'planned: {hours}' },
  visit: { tr: '{who} seni bekliyor', en: '{who} expects you' },
  visit_last: { tr: '{who}, son ziyaret', en: '{who}, the last visit' },
  missing: { tr: '{pay} kaldı', en: '{pay} to go' },
  enough: { tr: 'Paran yetiyor', en: 'You can afford it' },
  part: { tr: '{part}, {n}. seviye', en: '{part}, level {n}' },
  streak: { tr: '{n} gün', en: '{n} days' },
  streak_row: { tr: 'üst üste', en: 'in a row' },
  streak_1: { tr: '1. gün', en: 'Day 1' },
} satisfies Record<string, L10n>;

const PART: Record<PartId, { name: L10n; pic: string }> = {
  engine: { name: { tr: 'Motor', en: 'Engine' }, pic: 'engine' },
  tyres: { name: { tr: 'Lastik', en: 'Tyres' }, pic: 'tyre' },
  body: { name: { tr: 'Kaporta', en: 'Body' }, pic: 'bumper' },
};
const FOUND: Record<CollectionKey, { icon: string; name: L10n }> = {
  spots: { icon: 'ui/items/spot.webp', name: { tr: 'Yerler', en: 'Spots' } },
  updates: { icon: 'ui/items/no_signal.webp', name: { tr: 'Güncellemeler', en: 'Updates' } },
  lies: { icon: 'ui/icons/report.svg', name: { tr: 'Yalan türleri', en: 'Kinds of lies' } },
  stories: { icon: 'ui/passengers/teyze_happy.png', name: { tr: 'Hikâyeler', en: 'Stories' } },
  stamps: { icon: 'ui/icons/stamp.svg', name: { tr: 'Damgalar', en: 'Stamps' } },
};

// Her face at the end of the shift. Fooling the player she enjoys it, unless they made her furious; caught she sulks.
export function herFace(mood: YoldasMood, caught: boolean): string {
  if (mood >= 2) return 'annoyed';
  return caught ? 'offended' : mood === 1 ? 'passive_aggressive' : 'sarcastic';
}

export function cardWork(g: CardGain): string {
  if (g.paid > 0) return `+${money(g.paid)}`;
  return g.saved > 0 ? tx(T.card_saved, { pay: money(g.saved) }) : tx(T.card_times, { n: g.times });
}

function story(sum: ShiftSummary): { kicker: L10n; main: string; sub: string; tone: 'good' | 'bad' | ''; face: string } {
  const s = sum.story!;
  if (s.lie) {
    const { caught, lira } = s.lie;
    return {
      kicker: caught ? T.caught_lie : T.lie, main: lieText(s.lie), tone: caught ? 'good' : 'bad', face: herFace(s.mood, caught),
      sub: tx(caught ? T.kept : lira > 0 ? T.took : T.took_none, { pay: money(lira) }),
    };
  }
  if (s.bestTip) {
    const { who, tip } = s.bestTip;
    return { kicker: T.best_tip, main: who ? tx(T.best_tip_from, { who: tx(who) }) : tx(T.best_tip_some), sub: tx(T.best_tip_sub, { pay: money(tip) }), tone: 'good', face: herFace(s.mood, true) };
  }
  return { kicker: T.quiet, main: tx(T.quiet_main), sub: tx(T.quiet_sub), tone: '', face: 'sad' };
}

export function storyBlock(parent: HTMLElement, sum: ShiftSummary) {
  const t = story(sum);
  const box = el('div', `day-lie ${t.tone}`, parent);
  const frame = el('div', 'day-pic', box);
  const photo = crashPhoto(sum.story!.lie?.caught ? null : sum.story!.lie?.edge);
  if (photo) {
    // The one canvas belongs to the share card too: the slip shows a copy.
    const c = el('canvas', 'day-photo', frame);
    c.width = photo.width / 2;
    c.height = photo.height / 2;
    c.getContext('2d')!.drawImage(photo, 0, 0, c.width, c.height);
    frame.classList.add('has-photo');
  }
  pic(yoldasPic(`${t.face}.png`), '📍', 'day-face', frame);
  const text = el('div', 'day-text', box);
  el('div', 'slip-kicker', text, tx(t.kicker));
  el('strong', 'day-main', text, t.main);
  el('span', 'day-sub', text, t.sub);
  if (sum.rematch) el('span', 'day-rematch', text, tx(sum.rematch.lira > 0 ? T.rematch : T.rematch_free, { pay: money(sum.rematch.lira) }));
  if (sum.liesDodged + sum.liesFollowed === 0) return;
  const score = el('div', 'day-score num', box);
  const side = (n: number, label: L10n, cls: string) => {
    if (n > 0) el('span', cls, score, tx(label, { n })).style.flexGrow = String(n);
  };
  side(sum.liesDodged, T.caught, 'won');
  side(sum.liesFollowed, T.believed, 'lost');
}

const CARDS_MAX = 3;
export function cardsLine(parent: HTMLElement, cards: CardGain[]) {
  if (!cards.length) return;
  const row = el('div', 'day-cards', parent);
  row.setAttribute('aria-label', tx(T.cards));
  for (const g of cards.slice(0, CARDS_MAX)) {
    const c = el('div', `day-card${g.paid > 0 ? ' paid' : ''}`, row);
    pic(cardPic(g.id), '', 'day-card-ico', c);
    const text = el('span', '', c);
    el('span', 'day-card-name', text, tx(cardById(g.id).name));
    el('strong', 'num', text, cardWork(g));
  }
}

// next: the planned hours of the next shift, on the career's slip. The next update may still change them (planChange.ts).
export function aheadList(parent: HTMLElement, items: Ahead[], next: DayHours | null, openGarage: (tab: GarageTab) => void) {
  if (!items.length && !next) return;
  const box = el('div', 'day-ahead', parent);
  const head = el('div', 'ahead-head', box);
  el('span', 'slip-kicker', head, tx(T.tomorrow));
  if (next) el('span', 'ahead-hours num', head, tx(T.planned, { hours: hoursText(next) }));
  for (const a of items) {
    if (a.kind === 'reward') {
      tomorrowRow(box, a.reward);
      continue;
    }
    const row = el(a.kind === 'visit' ? 'div' : 'button', `ahead ahead-${a.kind}`, box);
    if (a.kind === 'visit') {
      const { who, portrait, visit, of } = a.visit;
      pic(`ui/customers/${portrait}_happy.png`, '🙂', 'ahead-ico', row);
      el('span', 'ahead-name', row, tx(visit === of ? T.visit_last : T.visit, { who: tx(who) }));
      el('span', 'ahead-val num', row, `${visit}/${of}`);
      continue;
    }
    const src = a.kind === 'vehicle' ? vehiclePic(a.vehicle.id) : `ui/garage/${PART[a.part].pic}.webp`;
    pic(src, '🔧', `ahead-ico${a.kind === 'vehicle' ? ' ahead-car' : ''}`, row);
    el('span', 'ahead-name', row, a.kind === 'vehicle' ? tx(a.vehicle.name) : tx(T.part, { part: tx(PART[a.part].name), n: a.level }));
    el('span', `ahead-val num${a.missing ? '' : ' good'}`, row, a.missing ? tx(T.missing, { pay: money(a.missing) }) : tx(T.enough));
    (row as HTMLButtonElement).type = 'button';
    row.onclick = () => openGarage(a.kind === 'vehicle' ? 'vehicles' : 'parts');
  }
}

// How much there is still to find, in one line. fresh: what the shift just added.
export function foundLine(parent: HTMLElement, fresh: Partial<Record<CollectionKey, number>>, onClick: () => void) {
  const line = el('button', 'found', parent);
  line.type = 'button';
  foundItems(line, fresh);
  line.onclick = onClick;
}

export function foundItems(line: HTMLElement, fresh: Partial<Record<CollectionKey, number>> = {}) {
  const all = collections();
  for (const k of COLLECTION_KEYS) {
    const { found, total } = all[k];
    if (!total) continue; // a map without spots
    const c = el('span', `found-one${fresh[k] ? ' new' : ''}`, line);
    c.title = tx(FOUND[k].name);
    pic(FOUND[k].icon, '', 'found-ico', c);
    el('span', 'found-name', c, tx(FOUND[k].name));
    el('strong', 'num', c, `${found}/${total}`);
    if (fresh[k]) el('span', 'found-new num', c, `+${fresh[k]}`);
  }
}

export function streakStamp(parent: HTMLElement, days: number) {
  if (days < 1) return;
  const s = el('div', 'streak', parent);
  el('strong', 'num', s, tx(days === 1 ? T.streak_1 : T.streak, { n: days }));
  if (days > 1) el('span', '', s, tx(T.streak_row));
}

export const updateNames = (list: UpdateDef[]): string => list.map((u) => tx(u.name)).join(', ');
