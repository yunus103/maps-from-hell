import './promotion.css';
import type { L10n, UpdateDef } from '../game/types';
import type { RankDef } from '../game/progression';
import { tx } from '../game/lang';
import { activeVehicle } from '../game/vehicles';
import { playSfx } from '../sfx';
import { drawnCard } from './cardFace';
import { el, money, pic } from './hud';
import { cardPic, vehiclePic } from './pics';
import { RAISE_PCT } from './rankPanel';
import { yoldasPic } from './yoldasLook';

// A promotion in four beats, under 8 s: her safe is emptied into the wallet, the new rank, what it can do as a picture,
// the cards it opened turning over. Any key or tap ends it; the week's card with all of it in writing follows.

const T = {
  safe: { tr: 'YOLDAŞ’ın kasası', en: "YOLDAŞ's safe" },
  yours: { tr: 'artık senin', en: 'is yours now' },
  wallet: { tr: 'Cüzdan', en: 'Wallet' },
  promoted: { tr: 'Terfi aldın!', en: 'Promoted!' },
  raise: { tr: 'Her işe %{n} zam', en: '{n}% more on every job' },
  can: { tr: 'Artık şunu yapabilirsin', en: 'Now you can do this' },
  cards_one: { tr: 'Yeni kart', en: 'New card' },
  cards: { tr: 'Yeni kartlar', en: 'New cards' },
  skip: { tr: 'Geç', en: 'Skip' },
  week: { tr: '{n}. hafta', en: 'Week {n}' },
} satisfies Record<string, L10n>;

const SAFE_MS = 2500;
const SAFE_OPENS_MS = 850;
const PAY_MS = 1200;
const RANK_MS = 1700;
const POWER_MS = 1900;
const CARDS_MS = 1800;
const COINS = 14;
const CONFETTI = ['#d9702e', '#2a9d8f', '#f0b43c', '#f4ecd9', '#e4b9a9'];
const PIECES = 40;
const FARE = 150; // the big job's example

export interface Promotion {
  paid: number; // ₺ out of the safe
  wallet: number; // with them
  from: RankDef;
  to: RankDef;
  week: number; // the one just finished
  cards: UpdateDef[];
}

// ui/icons/safe.svg in two parts, so that the door can swing.
const SAFE = '<svg viewBox="0 0 1024 1024"><g stroke="#504d4b" stroke-width="44" stroke-linejoin="round"><path fill="#504d4b" d="M180 880H300V960H180ZM724 880H844V960H724Z"/>'
  + '<rect x="50" y="70" width="924" height="830" rx="130" fill="#d9702e"/><rect x="150" y="170" width="724" height="630" rx="70" fill="#26221f"/></g></svg>'
  + '<svg class="promo-door" viewBox="0 0 1024 1024"><g stroke="#504d4b" stroke-width="44" stroke-linejoin="round" stroke-linecap="round"><rect x="50" y="70" width="924" height="830" rx="130" fill="#d9702e"/>'
  + '<path stroke="#e8dcc2" stroke-width="60" d="M180 270V400M180 570V700"/><circle cx="570" cy="485" r="255" fill="#e8dcc2"/><path fill="none" stroke-width="64" d="M570 330V640M415 485H725"/><circle cx="570" cy="485" r="70" fill="#d9702e"/></g></svg>';

function minimapDemo(box: HTMLElement) {
  const m = el('div', 'demo-map', box);
  m.innerHTML = '<svg viewBox="0 0 120 120"><g fill="none" stroke-linecap="round" stroke-linejoin="round">'
    + '<path d="M-10 84H130M34-10V130M88-10V130M34 40H130M-10 24 34 40" stroke="#26221f" stroke-width="15"/>'
    + '<path d="M-10 84H130M34-10V130M88-10V130M34 40H130M-10 24 34 40" stroke="#e8dcc2" stroke-width="10"/></g>'
    + '<path class="demo-arrow" d="M10 0-8 8-4 0-8-8Z" fill="#d9702e" stroke="#26221f" stroke-width="3" stroke-linejoin="round"/></svg>';
}

function powerDemo(box: HTMLElement, p: Promotion) {
  if (p.to.index === 1) minimapDemo(box);
  else if (p.to.index === 2) {
    for (const n of [p.week, p.week + 1]) el('span', 'demo-week', box, tx(T.week, { n }));
    pic(cardPic('p_hunter'), '🃏', 'demo-card', box);
  } else if (p.to.index === 3) {
    pic(vehiclePic(activeVehicle().id), '🚗', 'demo-car', box);
    for (const i of [0, 1]) pic(`ui/orders/${i ? 'cake' : 'doner'}.png`, '📦', 'demo-parcel', box).style.setProperty('--i', String(i));
  } else if (p.to.index === 4) {
    const t = el('div', 'demo-ticket', box);
    el('s', 'num', t, money(FARE));
    el('strong', 'num', t, money(FARE * 3));
    el('span', 'demo-times', box, '×3');
  } else {
    pic(yoldasPic('sad.png'), '😢', 'demo-face', box);
    pic('ui/items/clapper.webp', '🎬', 'demo-clap', box);
  }
}

function confetti(box: HTMLElement) {
  for (let i = 0; i < PIECES; i++) {
    const c = el('i', 'promo-bit', box);
    const a = Math.random() * Math.PI * 2;
    const r = 12 + Math.random() * 26;
    c.style.cssText = `background:${CONFETTI[i % CONFETTI.length]};--x:${(Math.cos(a) * r).toFixed(1)}em;--y:${(Math.sin(a) * r * 0.6 - 9).toFixed(1)}em;--r:${Math.round(Math.random() * 900 - 450)}deg`;
  }
}

export const promotionPlays = (): boolean => !matchMedia('(prefers-reduced-motion: reduce)').matches;

export function playPromotion(host: HTMLElement, p: Promotion, done: () => void) {
  const stage = el('div', 'promo', host);
  const timers: number[] = [];
  let over = false;

  function end() {
    if (over) return;
    over = true;
    timers.forEach(clearTimeout);
    removeEventListener('keydown', onKey, true);
    stage.remove();
    done();
  }
  // Before the screen's own keys: the one that skips must not also start the next week.
  function onKey(e: KeyboardEvent) {
    if (!stage.isConnected) return removeEventListener('keydown', onKey, true); // the screen went away
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    e.stopImmediatePropagation();
    e.preventDefault();
    if (!e.repeat) end();
  }
  addEventListener('keydown', onKey, true);
  stage.onclick = end;

  const at = (ms: number, f: () => void) => void timers.push(window.setTimeout(() => stage.isConnected && f(), ms));
  const beat = (cls: string): HTMLElement => {
    stage.textContent = '';
    const b = el('div', `promo-beat ${cls}`, stage);
    const skip = el('button', 'promo-skip', stage, `${tx(T.skip)} ›`);
    skip.type = 'button';
    return b;
  };

  function safeBeat() {
    const b = beat('promo-safe');
    const row = el('div', 'promo-row', b);
    const box = el('div', 'promo-box', row);
    el('div', 'promo-ico', box).innerHTML = SAFE;
    pic(yoldasPic('panic.png'), '😱', 'promo-face', row);
    const text = el('div', 'promo-title', b, tx(T.safe));
    const purse = el('div', 'promo-purse', b);
    pic('ui/icons/cash.svg', '💵', 'promo-purse-ico', purse);
    el('span', '', purse, tx(T.wallet));
    const val = el('strong', 'num', purse, money(p.wallet - p.paid));
    at(SAFE_OPENS_MS, () => {
      b.classList.add('open');
      text.textContent = `${money(p.paid)} ${tx(T.yours)}`;
      playSfx('bank', 0.7);
      for (let i = 0; i < COINS; i++) {
        const c = pic('ui/icons/coin.svg', '🪙', 'promo-coin', box);
        c.style.setProperty('--i', String(i));
        c.style.setProperty('--x', `${(Math.random() * 16 - 8).toFixed(1)}em`);
      }
      const t0 = performance.now() + 250;
      let coins = 0;
      const tick = (now: number) => {
        if (!val.isConnected) return;
        const k = Math.min(1, Math.max(0, (now - t0) / PAY_MS));
        val.textContent = money(p.wallet - p.paid * (1 - k));
        if (k > coins / 7) {
          coins++;
          playSfx('coin', 0.5);
        }
        if (k < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  }

  function rankBeat() {
    const b = beat('promo-rank');
    el('div', 'promo-kicker', b, tx(T.promoted));
    el('s', 'promo-old', b, tx(p.from.name));
    el('div', 'promo-new', b, tx(p.to.name));
    el('div', 'promo-raise', b, tx(T.raise, { n: RAISE_PCT }));
    at(320, () => {
      playSfx('stamp', 0.9);
      playSfx('cheer', 0.6);
      confetti(b);
    });
  }

  function powerBeat() {
    const b = beat('promo-power');
    el('div', 'promo-kicker', b, tx(T.can));
    powerDemo(el('div', `demo demo-${p.to.index}`, b), p);
    el('div', 'promo-title', b, tx(p.to.power!.name));
    el('p', 'promo-desc', b, tx(p.to.power!.desc));
    playSfx('bonus', 0.6);
  }

  function cardsBeat() {
    const b = beat('promo-cards');
    el('div', 'promo-kicker', b, tx(p.cards.length === 1 ? T.cards_one : T.cards));
    const row = el('div', 'promo-deck', b);
    p.cards.forEach((u, i) => {
      const c = el('div', 'promo-card', row);
      c.style.setProperty('--i', String(i));
      const flip = el('div', 'promo-flip', c);
      pic('ui/brand/app_icon.png', '📍', 'promo-back-ico', el('div', 'promo-back', flip));
      el('div', 'promo-front', flip).append(drawnCard(u));
      at(250 + i * 180, () => playSfx('whoosh', 0.4));
    });
  }

  let t = 0;
  const then = (ms: number, f: () => void) => {
    if (t === 0) f();
    else at(t, f);
    t += ms;
  };
  if (p.paid >= 1) then(SAFE_MS, safeBeat);
  then(RANK_MS, rankBeat);
  if (p.to.power) then(POWER_MS, powerBeat);
  if (p.cards.length) then(CARDS_MS, cardsBeat);
  at(t, end);
}
