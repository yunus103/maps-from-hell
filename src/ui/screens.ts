import type {
  DailyStatus, EndReason, L10n, OrderOffer, ScreenActions, Screens, ShiftState, ShiftSummary, UpdateDef,
} from '../game/types';
import { getLang, tx } from '../game/lang';
import { S } from './strings';
import { el, money, multLabel, pic } from './hud';
import { decimal } from './format';
import { pauseMenuExtras } from './pauseMenu';
import { createSetupScreen } from './setupScreen';
import { walletBalance } from '../game/economy';
import type { GarageTab } from '../game/garageStop';
import { readText } from '../storage';
import type { CityId } from '../game/cities';
import { career, careerShifts, rookieTimeMul, isFound } from '../game/progression';
import { payoutAt } from '../game/orders';
import { replacedBy } from '../game/updates';
import { synergiesWith } from '../game/synergies';
import { isSeen, markSeen } from '../game/cardSeen';
import { openCardGuide, tagChips, rarityLabel } from './cardGuide';
import './cards.css';
import { FTUE_PAY } from '../game/shift';
import { createCityPicker } from './cityPicker';
import { buildRankPanel } from './rankPanel';
import type { Dialog } from './dialog';
import { openMoreMenu } from './moreMenu';
import { holdForRotate } from './touch';
import { VEHICLES, activeVehicle, type VehicleId } from '../game/vehicles';
import { jobById } from '../game/missions/vehicleJobs';

const ICON = 'ui/icons/';
// Update cards whose art is missing get a drawn card: an icon on the accent sunburst (default: report.svg, orange).
const UPD_FB: Partial<Record<string, { icon: string; accent: string }>> = {
  drift_analytics: { icon: 'drift.svg', accent: 'var(--orange)' },
  confidence: { icon: 'star.svg', accent: 'var(--gold)' },
  crowdsourced: { icon: 'passenger.svg', accent: '#2a9d8f' },
  premium: { icon: 'coin.svg', accent: 'var(--gold)' },
  teyze_voice: { icon: 'passenger.svg', accent: '#e4b9a9' },
  merge: { icon: 'multiplier.svg', accent: 'var(--orange)' },
  speedrun: { icon: 'timer.svg', accent: 'var(--orange)' },
  leak: { icon: 'report.svg', accent: '#3c3a38' },
  ad: { icon: 'watch_ad.svg', accent: 'var(--gold)' },
  traffic: { icon: 'traffic.svg', accent: 'var(--red)' },
  mood: { icon: 'passenger.svg', accent: 'var(--red)' },
  door: { icon: 'destination.svg', accent: '#2a9d8f' },
  passenger_rating: { icon: 'star.svg', accent: 'var(--gold)' },
  // Courier perks (drawn cards, green accent comes from the family)
  p_hunter: { icon: 'report.svg', accent: 'var(--green)' },
  p_local: { icon: 'destination.svg', accent: 'var(--green)' },
  p_box: { icon: 'fragile.svg', accent: 'var(--green)' },
  p_sahin: { icon: 'drift.svg', accent: 'var(--green)' },
  p_esnaf: { icon: 'heavy.svg', accent: 'var(--green)' },
  p_deaf: { icon: 'pause.svg', accent: 'var(--green)' },
  p_sweet: { icon: 'passenger.svg', accent: 'var(--green)' },
  p_kasko: { icon: 'health.svg', accent: 'var(--green)' },
  p_exhaust: { icon: 'drift.svg', accent: 'var(--green)' },
  p_pirate: { icon: 'uturn.svg', accent: 'var(--green)' },
  p_buddy: { icon: 'passenger.svg', accent: 'var(--green)' },
  p_ear: { icon: 'report.svg', accent: 'var(--green)' },
  p_hype: { icon: 'multiplier.svg', accent: 'var(--green)' },
  p_sanayi: { icon: 'mechanic.svg', accent: 'var(--green)' },
  p_credit: { icon: 'coin.svg', accent: 'var(--green)' },
  p_haggle: { icon: 'cash.svg', accent: 'var(--green)' },
  p_bounty: { icon: 'star.svg', accent: 'var(--green)' },
  p_teyze_net: { icon: 'passenger.svg', accent: 'var(--green)' },
  p_dede: { icon: 'drift.svg', accent: 'var(--gold)' },
  p_ezber: { icon: 'destination.svg', accent: 'var(--gold)' },
};
// A new screen ignores input this long, so a key mashed for the previous screen can't pick blind here.
const INPUT_GRACE_MS = 600;
// Garage copy (the rest of the garage's text lives in ui/garage.ts).
const GS = {
  garage: { en: 'Garage', tr: 'Garaj' },
  wallet: { en: 'Wallet', tr: 'Cüzdan' },
  row_wallet: { en: 'Wallet now', tr: 'Cüzdanda' },
  row_forgiven: { en: 'Usta waived the rest', tr: 'Usta kalanı sildi' },
  row_repair_free: { en: 'Repairs: on the company', tr: 'Tamir: şirketten' },
  row_repair_capped: { en: 'Repair bill (capped)', tr: 'Tamir faturası (tavan)' },
  rank: { en: 'Rank: {rank} · {points}/{next} ★', tr: 'Rütbe: {rank} · {points}/{next} ★' },
  rank_max: { en: 'Rank: {rank} · {points} ★', tr: 'Rütbe: {rank} · {points} ★' },
  signing: { en: 'Signing bonus: {pay} in your wallet', tr: 'İşe giriş avansı: {pay} cüzdanda' },
  slack: { en: 'Intern slack: +{n}% time', tr: 'Stajyere tolerans: +%{n} süre' },
  slack_rookie: { en: 'Rookie slack: +{n}% time', tr: 'Çaylağa tolerans: +%{n} süre' },
} satisfies Record<string, L10n>;
// Mission cards (S6)
const MS = {
  special: { en: 'Special job', tr: 'Özel görev' },
  locked: { en: '🔒 Needs {vehicle} · {pay}', tr: '🔒 {vehicle} gerekir · {pay}' },
} satisfies Record<string, L10n>;

// Read-only peek at the records for the title screen; the shift module owns these keys.
function readRecord(key: 'mfh.best' | 'mfh.bestDrift'): number {
  return Number(readText(key)) || 0;
}

// Drift points with a thousands separator ("12,345" / "12.345").
const pts = (n: number) => Math.round(n).toLocaleString(getLang() === 'tr' ? 'tr-TR' : 'en-US');

function mmss(sec: number): string {
  const s = Math.max(0, Math.round(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

// Hooks main owns beyond ScreenActions: the share card and the Daily Route.
export type ScreenExtras = {
  share(): Promise<'shared' | 'saved' | 'cancelled'>;
  dailyStatus(): DailyStatus;
  startDaily(): void;
  receiptUntil(): number; // performance.now() until which the HUD's delivery receipt is up
  openGarage(tab: GarageTab): void;
  pauseMap?: { mount(buttons: HTMLElement): void }; // absent without a road graph
  pickCity(id: CityId): void;
  replayIntro(): void;
};

export function createScreens(root: HTMLElement, actions: ScreenActions, extras: ScreenExtras): Screens {
  const layer = el('div', 'screens', root);
  createSetupScreen(root);

  let state: ShiftState | null = null;
  let builtKey = '';
  let prevPhase = '';
  let hired = false;
  let locked = false; // one action per built screen, so a double click/keypress can't pick twice
  let builtAt = 0;
  let openMore: () => Dialog;
  let newKey = ''; // pick-screen choices whose NEW badges are showing
  let newIds = new Set<string>();
  const cityPicker = createCityPicker({ button, act, pick: extras.pickCity, back: actions.quitToTitle });

  function act(f: () => void) {
    if (locked || performance.now() - builtAt < INPUT_GRACE_MS) return;
    locked = true;
    setTimeout(() => (locked = false), 400); // in case the action didn't change the screen
    f();
  }

  function button(parent: HTMLElement, label: L10n, key: string, onClick: () => void, cls = '') {
    const b = el('button', `btn ${cls}`, parent);
    b.type = 'button';
    el('span', 'btn-label', b, tx(label));
    if (key) el('kbd', 'kbd', b, key);
    b.onclick = () => act(onClick);
    return b;
  }

  function langToggle(parent: HTMLElement) {
    const wrap = el('div', 'lang', parent);
    pic(ICON + 'language.svg', '🌐', 'lang-ico', wrap);
    for (const l of ['tr', 'en'] as const) {
      const b = el('button', 'lang-btn', wrap, l.toUpperCase());
      b.type = 'button';
      b.setAttribute('aria-pressed', String(getLang() === l));
      b.onclick = () => actions.setLang(l); // not locked: changing language keeps the screen
    }
    el('kbd', 'kbd kbd-ghost', wrap, 'L');
  }

  function toggleLang() {
    actions.setLang(getLang() === 'tr' ? 'en' : 'tr');
  }

  function screen(cls: string): HTMLElement {
    return el('div', `screen ${cls}`, layer);
  }

  // ---------- title ----------
  function buildTitle() {
    const sc = screen('scr-home');
    // Set from here so the path resolves against the page like every other ui/ asset.
    sc.style.setProperty('--key-art', `url("${new URL(import.meta.env.BASE_URL + 'ui/brand/key_art.jpg', document.baseURI).href}")`);
    const col = el('div', 'title-col', sc);
    const lang = getLang();
    const logoWrap = el('div', `title-logo logo-${lang}`, col);
    const logo = el('img', 'logo-img', logoWrap);
    logo.alt = 'Maps From Hell';
    logo.src = `ui/brand/logo_${lang}.png`;
    logo.onerror = () => logo.replaceWith(el('h1', 'logo-fb', undefined, lang === 'tr' ? 'Cehennem Haritası' : 'Maps From Hell'));

    const btns = el('div', 'title-btns', col);
    button(btns, S.start_shift, 'Enter', actions.startShift, 'btn-primary btn-big');
    dailyButton(btns);
    button(btns, S.free_drive, 'F', actions.freeDrive, 'btn-secondary');
    garageButton(btns);
    const more = button(btns, S.more, '', () => undefined, 'btn-secondary btn-more');
    openMore = () => openMoreMenu({ host: sc, root, opener: more, replayIntro: () => act(extras.replayIntro), toggleLang, langToggle, records });
    more.onclick = openMore; // an overlay like the garage: not routed through act()
    const status = el('div', 'title-status', col);
    recordChip(status, 'coin.svg', '🪙', GS.wallet, money(walletBalance()));
    const cr = career();
    el('p', 'rank-line', status, tx(cr.next ? GS.rank : GS.rank_max, {
      rank: tx(cr.rank.name), points: cr.points, next: cr.next?.points ?? 0,
    }));
    if (hired) el('p', 'rank-line rank-bonus', col, tx(GS.signing, { pay: money(FTUE_PAY) }));

    const side = el('div', hired ? 'title-side side-hired' : 'title-side', sc);
    if (hired) {
      const c = el('div', 'contract', side);
      pic('ui/brand/app_icon.png', '📍', 'contract-ico', c);
      el('h2', 'contract-title', c, tx(S.hired_title));
      el('p', 'contract-body', c, tx(S.hired_body));
      el('div', 'stamp stamp-green', c, tx(S.hired_stamp));
    } else {
      const m = el('div', 'mascot', side);
      el('div', 'bubble', m, tx(S.app_tagline));
      pic('ui/yoldas/idle.gif', '📍', 'mascot-img', m);
    }
  }

  function recordChip(parent: HTMLElement, icon: string, fallback: string, label: L10n, value: string, cls = '') {
    const c = el('div', `best-chip ${cls}`, parent);
    pic(ICON + icon, fallback, 'chip-ico', c);
    el('span', 'best-label', c, tx(label));
    el('span', 'best-val num', c, value);
  }

  function records(parent: HTMLElement) {
    const chips = el('div', 'best-chips', parent);
    const best = readRecord('mfh.best');
    const bestDrift = readRecord('mfh.bestDrift');
    if (best > 0) recordChip(chips, 'cash.svg', '💵', S.best_payout, money(best));
    if (bestDrift > 0) recordChip(chips, 'drift.svg', '💨', S.best_drift, pts(bestDrift), 'best-drift');
  }

  // Not routed through act(): the garage is an overlay, the screen underneath stays.
  function garageButton(parent: HTMLElement) {
    const b = button(parent, GS.garage, 'G', () => undefined, 'btn-secondary btn-garage');
    b.onclick = () => extras.openGarage('vehicles');
    return b;
  }

  // Overlay like the garage: not routed through act(), the screen underneath stays.
  function guideButton(parent: HTMLElement) {
    const b = button(parent, S.guide_btn, '', () => undefined, 'btn-secondary btn-guide');
    b.onclick = () => openCardGuide(root);
    return b;
  }

  // Played with a result: the button reopens it. Played and abandoned: locked until tomorrow.
  function dailyButton(parent: HTMLElement) {
    const d = extras.dailyStatus();
    let label = tx(S.daily_btn, { n: d.day });
    if (d.played && d.summary) {
      const total = d.summary.total < 0 ? `−${money(-d.summary.total)}` : money(d.summary.total);
      label = `${label} · ${total} · ★\u00a0${decimal(d.summary.rating, 1)}`;
    } else if (d.played) label = `${label} · ${tx(S.daily_tomorrow)}`;
    const b = button(parent, { en: label, tr: label }, 'D', extras.startDaily, 'btn-secondary btn-daily');
    if (d.played && !d.summary) b.disabled = true;
    b.querySelector('.btn-label')?.append(el('small', 'daily-hint', undefined, tx(S.daily_hint)));
  }

  // ---------- order board ----------
  function offerCard(parent: HTMLElement, o: OrderOffer, i: number, s: ShiftState) {
    const card = el('button', 'ticket', parent);
    card.type = 'button';
    card.style.setProperty('--i', String(i));
    card.onclick = () => act(() => actions.pickOffer(i));
    el('kbd', 'kbd ticket-key', card, String(i + 1));

    const badges = el('div', 'badges', card);
    if (o.long) el('span', 'badge badge-long', badges, tx(S.badge_long));
    if (o.package === 'fragile') {
      const b = el('span', 'badge badge-fragile', badges);
      pic(ICON + 'fragile.svg', '🥚', 'badge-ico', b);
      el('span', '', b, tx(S.badge_fragile));
    }
    if (o.package === 'urgent') {
      const b = el('span', 'badge badge-urgent', badges);
      pic(ICON + 'urgent.svg', '⏰', 'badge-ico', b);
      el('span', '', b, tx(S.badge_urgent));
    }
    if (o.package === 'heavy') {
      const b = el('span', 'badge badge-heavy', badges);
      pic(ICON + 'heavy.svg', '📦', 'badge-ico', b);
      el('span', '', b, tx(S.badge_heavy));
    }
    if (o.twist) el('span', 'badge badge-twist', badges, `❗ ${tx(S.badge_twist)}`);
    const m = o.mission;
    if (m?.kind === 'regular') {
      const b = el('span', 'badge badge-regular', badges);
      if (o.customerPortrait) pic(`ui/customers/${o.customerPortrait}_happy.png`, '🙂', 'badge-ico badge-face', b);
      el('span', '', b, m.visit < 3 ? `${m.visit + 1}/3` : '♥');
    } else if (m?.kind === 'special') el('span', 'badge badge-special', badges, `★ ${tx(MS.special)}`);
    else if (m?.kind === 'vehicle') {
      const job = jobById(m.job);
      if (job) el('span', 'badge badge-job', badges, `${activeVehicle().emoji} ${tx(job.name)}`);
    }
    if (o.package === 'passenger') {
      const b = el('span', 'badge badge-passenger', badges);
      pic(ICON + 'passenger.svg', '🧍', 'badge-ico', b);
      el('span', '', b, tx(S.badge_passenger));
    }

    const art = el('div', 'ticket-art', card);
    if (o.item.icon.includes('/')) pic(o.item.icon, '📦', 'ticket-img', art);
    else el('span', 'ticket-img fb', art, o.item.icon);
    el('div', 'ticket-item', card, tx(o.item.name));
    // Passenger items may already be named after the passenger: don't print the name twice.
    if (o.customer && tx(o.customer) !== tx(o.item.name)) {
      const c = el('div', 'ticket-cust', card);
      el('span', 'ticket-cust-label', c, tx(o.package === 'passenger' ? S.ticket_passenger : S.ticket_customer));
      el('span', 'ticket-cust-name', c, tx(o.customer));
    }
    if (o.note) el('div', 'ticket-note', card, `“${tx(o.note)}”`);

    const route = el('div', 'ticket-route', card);
    const a = el('div', 'stop stop-pick', route);
    pic(ICON + 'pickup.svg', '🏪', 'stop-ico', a);
    el('span', 'stop-name', a, tx(o.pickup.name));
    const b = el('div', 'stop stop-drop', route);
    pic(ICON + 'destination.svg', '🏠', 'stop-ico', b);
    el('span', 'stop-name', b, tx(o.dropoff.name));

    const stats = el('div', 'ticket-stats', card);
    const st = (label: L10n, val: string) => {
      const s = el('div', 'stat', stats);
      el('span', 'stat-label', s, tx(label));
      el('span', 'stat-val num', s, val);
    };
    st(S.route, `${decimal(o.routeLength / 1000, 1)} km`);
    st(S.eta, mmss(o.expectedTime));

    // Paid at the current trust multiplier, so the board shows what trusting YOLDAŞ is worth.
    const boosted = s.multiplier > 1;
    const p = payoutAt(o, s.multiplier, s.mods);
    const pay = el('div', boosted ? 'ticket-pay boosted' : 'ticket-pay', card);
    const f = el('div', 'pay-cell', pay);
    el('span', 'stat-label', f, tx(S.fare));
    el('span', 'pay-val num', f, money(p.fare));
    if (boosted) el('span', 'pay-mult num', pay, multLabel(s.multiplier));
    const t = el('div', 'pay-cell pay-tip', pay);
    el('span', 'stat-label', t, tx(S.max_tip));
    const tv = el('span', 'pay-val num', t);
    pic(ICON + 'coin.svg', '', 'pay-ico', tv);
    el('span', '', tv, `+${money(p.tip)}`);
  }

  function buildBoard(s: ShiftState) {
    const sc = screen('scr-board');
    const head = el('div', 'scr-head', sc);
    pic('ui/brand/app_icon.png', '📍', 'head-ico', head);
    const ht = el('div', 'head-text', head);
    el('h2', 'scr-title', ht, tx(S.board_title));
    el('p', 'scr-sub', ht, tx(S.board_sub));
    const slack = rookieTimeMul();
    if (slack > 1 && s.daily === null) el('span', 'board-tag', ht, tx(career().rank.index === 0 ? GS.slack : GS.slack_rookie, { n: Math.round((slack - 1) * 100) }));
    const meta = el('div', 'head-meta num', head);
    el('span', '', meta, s.clockText);
    el('span', '', meta, money(s.money));
    el('span', '', meta, `★ ${decimal(s.rating, 1)}`);
    el('span', 'meta-trust', meta, tx(S.meta_trust, { m: multLabel(s.multiplier) }));
    const row = el('div', 'tickets', sc);
    s.offers.slice(0, 3).forEach((o, i) => offerCard(row, o, i, s));
    // The one plain explanation of the trust multiplier: first real shift, until the first delivery.
    if (careerShifts() === 0 && s.daily === null && s.deliveries === 0) {
      const tip = el('div', 'trust-tip', sc);
      pic(ICON + 'multiplier.svg', '🔥', 'trust-tip-ico', tip);
      const body = el('div', 'trust-tip-body', tip);
      el('strong', '', body, tx(S.lbl_mult));
      el('span', '', body, tx(S.trust_tip_short));
    }
    const lk = s.locked;
    if (lk) {
      // A teaser strip under the tickets, not a fourth card: not clickable, no key.
      const v = VEHICLES[lk.needs as VehicleId];
      const card = el('div', 'ticket-locked', sc);
      el('span', 'locked-ico', card, lk.icon);
      el('span', 'locked-name', card, tx(lk.name));
      el('span', 'locked-need', card, tx(MS.locked, { vehicle: v ? tx(v.name) : lk.needs, pay: money(lk.pay) }));
    }
  }

  // ---------- YOLDAŞ update ----------
  function fallbackCard(u: UpdateDef, faceDown = false): HTMLElement {
    const fb = UPD_FB[u.id] ?? { icon: 'report.svg', accent: 'var(--orange)' };
    const perk = u.family === 'perk';
    const card = el('div', `upd-img upd-fb${perk ? ' upd-perk-card' : ''}${faceDown ? ' upd-back' : ''}`);
    if (!perk) card.style.setProperty('--acc', fb.accent);
    const panel = el('div', 'upd-fb-panel', card);
    el('div', 'upd-fb-title', panel, faceDown ? tx(S.card_unknown) : tx(u.name));
    const art = el('div', 'upd-fb-art', panel);
    pic(ICON + fb.icon, '📍', 'upd-fb-ico', art);
    el('div', 'upd-fb-brand', panel, tx(perk ? S.card_brand_perk : S.card_brand_update));
    return card;
  }

  function buildUpdate(s: ShiftState) {
    const sc = screen('scr-update');
    const head = el('div', 'scr-head', sc);
    pic('ui/yoldas/installing.gif', '⏳', 'head-ico head-gif', head);
    const ht = el('div', 'head-text', head);
    el('h2', 'scr-title', ht, tx(S.update_title));
    el('p', 'scr-sub', ht, tx(S.update_sub));

    const choices = s.updateChoices.slice(0, 3);
    const choiceKey = choices.map((u) => u.id).join(',');
    if (choiceKey !== newKey) { // a language switch rebuilds this screen: keep the badges from the first build
      newKey = choiceKey;
      newIds = new Set(choices.filter((u) => !isSeen(u.id)).map((u) => u.id));
      markSeen(choices.map((u) => u.id));
    }
    const held = s.activeUpdates.map((u) => u.id);
    const row = el('div', 'upd-cards', sc);
    choices.forEach((u: UpdateDef, i) => {
      const c = el('button', `upd upd-${u.family} upd-${u.rarity}`, row);
      c.type = 'button';
      c.style.setProperty('--i', String(i));
      c.onclick = () => act(() => actions.pickUpdate(i));
      const flip = el('div', 'upd-flip', c);
      const front = el('div', 'upd-face upd-front', flip);
      if (u.leak || u.family === 'perk' || !u.card) front.append(fallbackCard(u, !!u.leak));
      else {
        const img = el('img', 'upd-img', front);
        img.alt = tx(u.name);
        img.src = u.card;
        // The card art has its English title baked in: cover it with a localised label.
        const label = getLang() !== 'en' ? el('div', 'upd-label', front, tx(u.name)) : null;
        img.onerror = () => {
          label?.remove();
          img.replaceWith(fallbackCard(u));
        };
      }
      if (newIds.has(u.id)) el('span', 'upd-mark upd-new', flip, tx(S.card_new));
      if (u.upgradeOf) el('span', 'upd-mark upd-up', flip, tx(S.card_upgrade));
      const info = el('div', 'upd-info', c);
      el('kbd', 'kbd', info, String(i + 1));
      el('div', 'upd-fam', info, tx(u.family === 'perk' ? S.card_fam_perk : S.card_fam_update));
      el('div', 'upd-name', info, u.leak ? tx(S.card_unknown) : tx(u.name));
      if (u.rarity !== 'common') el('span', `rar-chip rar-${u.rarity}`, info, rarityLabel(u.rarity));
      el('div', 'upd-desc', info, tx(u.desc));
      tagChips(info, u.tags);
      const syn = synergiesWith(held, u.id)[0];
      if (syn) el('div', 'upd-syn', info, tx(S.card_synergy, { name: syn.hidden && !isFound('synergy', syn.id) ? '???' : tx(syn.name) }));
      const repl = replacedBy(s.activeUpdates, u);
      if (repl) el('div', 'upd-repl', info, tx(S.card_replaces, { name: tx(repl.name) }));
    });

    const act2 = el('div', 'upd-active', sc);
    el('span', 'upd-active-label', act2, `${tx(S.update_installed)}:`);
    if (s.activeUpdates.length === 0) el('span', 'upd-chip upd-chip-none', act2, tx(S.update_none));
    for (const u of s.activeUpdates) el('span', `upd-chip${u.family === 'perk' ? ' upd-chip-perk' : ''}`, act2, tx(u.name));
  }

  // ---------- pause ----------
  // Quitting throws away the shift's money and uses up a daily: the first press says so, the second one quits.
  const QUIT_AGAIN_MS = 400; // the second half of a double click doesn't count
  let quitArmedAt = 0;
  function askQuit(s: ShiftState) {
    const btn = layer.querySelector('.btn-quit');
    const loses = s.pausedFrom === 'driving' && (s.daily !== null || s.money >= 1);
    const now = performance.now();
    if (!loses || !btn || (quitArmedAt && now - quitArmedAt > QUIT_AGAIN_MS)) return act(actions.quitToTitle);
    if (quitArmedAt || now - builtAt < INPUT_GRACE_MS) return;
    quitArmedAt = now;
    btn.classList.add('btn-danger');
    btn.querySelector('.btn-label')!.textContent = s.daily !== null ? tx(S.quit_daily) : tx(S.quit_loses, { pay: money(s.money) });
  }

  function buildPause(s: ShiftState) {
    quitArmedAt = 0;
    const sc = screen('scr-pause');
    const p = el('div', 'panel pause-panel', sc);
    const head = el('div', 'pause-head', p);
    pic(ICON + 'pause.svg', '⏸', 'panel-ico', head);
    el('h2', 'scr-title', head, tx(S.paused));
    langToggle(head);
    el('p', 'scr-sub', p, tx(S.paused_sub));
    const btns = el('div', 'panel-btns pause-btns', p);
    // An upright phone can't drive (main pauses it again at once): show the rotate card instead.
    button(btns, S.resume, 'Enter', () => holdForRotate() || actions.resume(), 'btn-primary pause-wide');
    guideButton(btns);
    extras.pauseMap?.mount(btns);
    const foot = el('div', 'pause-foot', p);
    pauseMenuExtras(btns, foot); // Settings, Feedback, the privacy link
    button(btns, S.quit_title, 'Q', () => undefined, 'btn-secondary pause-wide btn-quit').onclick = () => askQuit(s);
  }

  // ---------- continue (one per shift, after towed / fired) ----------
  function buildContinue(reason: EndReason, daily: boolean) {
    const towed = reason === 'towed';
    const sc = screen(`scr-continue end-${reason}`);
    const card = el('div', 'cont', sc);
    const info = el('div', 'cont-info', card);
    const head = el('div', 'cont-head', info);
    pic(ICON + (towed ? 'wrecked.svg' : 'suspended.svg'), towed ? '🚗' : '🚫', 'cont-ico', head);
    const ht = el('div', 'cont-head-text', head);
    el('div', 'cont-kicker', ht, `YOLDAŞ · ${tx(S.cont_kicker)}`);
    el('h2', 'cont-title', ht, tx(towed ? S.end_towed : S.end_fired));
    el('p', 'cont-body', info, tx(S.cont_body));

    const perks = el('ul', 'cont-perks', info);
    const good = el('li', 'perk perk-good', perks);
    pic(ICON + (towed ? 'health.svg' : 'star.svg'), towed ? '🔧' : '★', 'perk-ico', good);
    el('span', '', good, tx(towed ? S.cont_perk_towed : S.cont_perk_fired));
    const warn = el('li', 'perk perk-warn', perks);
    el('span', 'perk-ico fb', warn, '🏁');
    el('span', '', warn, tx(S.cont_perk_unranked));

    const btns = el('div', 'cont-btns', card);
    // A Daily Route is one try: no continue, only the way out.
    if (!daily) {
      const yes = button(btns, S.cont_yes, 'Enter', actions.continueShift, 'btn-primary btn-big btn-cont');
      yes.prepend(pic(ICON + 'continue.svg', '▶', 'btn-ico'));
      yes.querySelector('.btn-label')?.append(el('small', 'btn-sub', undefined, tx(S.cont_yes_sub)));
    }
    button(btns, S.cont_no, 'Esc', actions.declineContinue, daily ? 'btn-primary btn-big' : 'btn-secondary');
  }

  // ---------- shift end ----------
  function buildEnd(sum: ShiftSummary) {
    const rating = sum.rating;
    const sc = screen(`scr-end end-${sum.reason}`);
    const slip = el('div', 'slip', sc);
    const head = el('div', 'slip-head', slip);
    const icon = sum.reason === 'fired' ? 'suspended.svg' : sum.reason === 'towed' ? 'wrecked.svg' : 'timer.svg';
    pic(ICON + icon, sum.reason === 'towed' ? '🚗' : sum.reason === 'fired' ? '🚫' : '🌇', 'slip-ico', head);
    el('div', 'slip-kicker', head, sum.daily ? tx(S.daily_header, { n: sum.daily }) : `YOLDAŞ · ${tx(S.slip_title)}`);
    const title = sum.reason === 'fired' ? S.end_fired : sum.reason === 'towed' ? S.end_towed : S.end_time;
    const subT = sum.reason === 'fired' ? S.end_fired_sub : sum.reason === 'towed' ? S.end_towed_sub : S.end_time_sub;
    el('h2', 'slip-title', head, tx(title));
    el('p', 'slip-sub', head, tx(subT));

    const rows = el('div', 'slip-rows', slip);
    const row = (label: string, val: string, cls = '') => {
      const r = el('div', `slip-row ${cls}`, rows);
      el('span', 'slip-label', r, label);
      el('span', 'slip-dots', r);
      el('span', 'slip-val num', r, val);
    };
    row(tx(S.row_deliveries), String(sum.deliveries));
    if (sum.cancelled > 0) row(tx(S.row_cancelled), String(sum.cancelled));
    if (sum.unfinished) row(tx(S.row_unfinished), tx(sum.unfinished.item.name), 'neg');
    row(tx(S.row_fares), money(sum.fares));
    row(tx(S.row_tips), money(sum.tips));
    if (sum.adIncome > 0) row(tx(S.row_ads), money(sum.adIncome));
    if (sum.cardCash && sum.cardCash > 0) row(tx(S.row_card_cash), money(sum.cardCash));
    if (sum.discoveries > 0) row(tx(S.row_reports, { n: sum.discoveries }), money(sum.discoveryBonus));
    if (sum.driftCash > 0) row(tx(S.row_drift_cash), money(sum.driftCash));
    if (sum.repairs > 0) row(tx(S.row_mechanic), `−${money(sum.repairs)}`, 'neg');
    if (sum.repairFree) row(tx(GS.row_repair_free), money(0), 'record');
    else if (sum.repairBill > 0) row(tx(sum.repairCapped ? GS.row_repair_capped : S.row_repair), `−${money(sum.repairBill)}`, 'neg');
    // Repairs can outrun the takings: show the real net, in red, rather than a flat ₺0.
    row(tx(S.row_total), sum.total < 0 ? `−${money(-sum.total)}` : money(sum.total), sum.total < 0 ? 'total neg' : 'total');
    if (sum.forgiven) row(tx(GS.row_forgiven), money(sum.forgiven), 'record');
    if (sum.wallet !== undefined) row(tx(GS.row_wallet), money(sum.wallet), 'wallet');
    row(tx(S.row_rating), `★ ${decimal(rating, 1)}`, rating < 3 ? 'neg' : '');
    // Unranked shifts never set records: the stored best is shown as is.
    const record = !sum.unranked && sum.total > 0 && sum.total >= sum.best;
    row(record ? tx(S.row_new_best) : tx(S.row_best), money(record ? sum.total : sum.best), record ? 'record' : 'muted');
    el('div', 'slip-cut', rows);
    row(tx(S.row_drift_score), pts(sum.driftScore), 'muted');
    if (sum.bestChain > 1) row(tx(S.row_best_chain), `×${sum.bestChain}`, 'muted');
    const driftRecord = !sum.unranked && sum.driftScore > 0 && sum.driftScore >= sum.bestDrift;
    if (sum.bestDrift > 0 || driftRecord) {
      row(driftRecord ? tx(S.row_new_best_drift) : tx(S.row_best_drift), pts(driftRecord ? sum.driftScore : sum.bestDrift), driftRecord ? 'record' : 'muted');
    }
    row(tx(S.row_mult), multLabel(sum.bestMultiplier), 'muted');
    row(tx(S.row_trusted), String(sum.trusted), 'muted');
    row(tx(S.row_dodged), String(sum.liesDodged), 'muted');
    row(tx(S.row_followed), String(sum.liesFollowed), 'muted');
    if (sum.pedsHit > 0) row(tx(S.row_peds), String(sum.pedsHit), 'muted');
    rows.style.setProperty('--half', String(Math.max(8, Math.ceil(rows.querySelectorAll('.slip-row').length / 2)))); // phones: two columns
    if (sum.progress) buildRankPanel(slip, sum.progress);
    if (sum.hint) el('p', 'slip-hint', slip, tx(sum.hint));
    el('p', 'slip-foot', slip, tx(S.slip_footer));

    if (sum.reason !== 'time') {
      el('div', 'stamp stamp-red', slip, tx(sum.reason === 'fired' ? S.stamp_fired : S.stamp_towed));
    }
    if (sum.unranked) el('div', 'stamp stamp-unranked', slip, tx(S.stamp_unranked));

    const btns = el('div', 'end-btns', sc);
    button(btns, S.new_shift, 'Enter', actions.startShift, 'btn-primary btn-big');
    button(btns, S.to_title, 'Esc', actions.quitToTitle, 'btn-secondary');
    garageButton(btns);
    shareBtn = button(btns, S.share, 'S', doShare, 'btn-secondary btn-share');
    shareBtn.onclick = doShare;
  }

  // Not routed through act(): sharing keeps the screen, and the share sheet needs this click's user activation.
  let shareBtn: HTMLButtonElement | null = null;
  function doShare() {
    const b = shareBtn;
    const label = b?.querySelector('.btn-label');
    extras.share().then(
      (r) => {
        if (r === 'saved' && label) label.textContent = tx(S.share_saved);
      },
      () => {
        if (label) label.textContent = tx(S.share_failed);
      },
    );
  }

  // ---------- render / keys ----------

  function keyOf(s: ShiftState): string {
    const parts: (string | number)[] = [s.phase, getLang()];
    if (s.phase === 'title') parts.push(hired ? 'hired' : '', Math.round(walletBalance()));
    if (s.phase === 'board') parts.push(s.offers.map((o) => o.id).join(','));
    if (s.phase === 'update') parts.push(s.updateChoices.map((u) => u.id).join(','), s.activeUpdates.length);
    if (s.phase === 'continue') parts.push(s.pendingEnd ?? '-');
    if (s.phase === 'shiftEnd') parts.push(s.summary ? `${s.summary.reason}:${s.summary.total}` : '-');
    return parts.join('|');
  }

  // relang: the same screen rebuilt for a language switch. It keeps its input grace clock and skips the entry
  // animations, so the click that follows the switch lands on a still layout.
  function build(s: ShiftState, relang: boolean) {
    const moreOpen = relang && !!layer.querySelector('.dlg-more'); // its own language switch rebuilds the title under it
    layer.textContent = '';
    locked = false;
    if (!relang) builtAt = performance.now();
    layer.classList.toggle('relang', relang);
    layer.dataset.phase = s.phase;
    switch (s.phase) {
      case 'title':
        buildTitle();
        if (moreOpen) openMore().body.querySelector<HTMLElement>('.lang-btn[aria-pressed="true"]')?.focus();
        break;
      case 'city':
        cityPicker.build(layer, relang);
        break;
      case 'board':
        buildBoard(s);
        break;
      case 'update':
        buildUpdate(s);
        break;
      case 'paused':
        buildPause(s);
        break;
      case 'continue':
        if (s.pendingEnd) buildContinue(s.pendingEnd, s.daily !== null);
        break;
      case 'shiftEnd':
        if (s.summary) buildEnd(s.summary);
        break;
      default:
        break;
    }
    layer.classList.toggle('show', layer.childElementCount > 0);
  }

  // keyOf puts the language second.
  const withoutLang = (key: string) => key.split('|').filter((_, i) => i !== 1).join('|');

  function render(s: ShiftState) {
    state = s;
    if (s.phase !== prevPhase) {
      // The FTUE delivery drops straight to the title: greet the new "partner" there once.
      hired = prevPhase === 'ftue' && s.phase === 'title' ? true : s.phase === 'title' ? hired : false;
      prevPhase = s.phase;
    }
    // startShift opens the board before the new layout is applied; its offers arrive a frame or two later.
    // Keep whatever is on screen until then rather than flashing an empty board.
    if (s.phase === 'board' && s.offers.length === 0) return;
    // A menu coming up right after a delivery waits until the receipt has played out (or was tapped away).
    const afterDelivery = s.phase === 'update' || s.phase === 'board' || s.phase === 'shiftEnd' || s.phase === 'title';
    if (afterDelivery && s.phase !== layer.dataset.phase && performance.now() < extras.receiptUntil()) return;
    const key = keyOf(s);
    if (key !== builtKey) {
      const relang = withoutLang(key) === withoutLang(builtKey) && builtKey !== '';
      builtKey = key;
      build(s, relang);
    }
  }

  window.addEventListener('keydown', (e) => {
    if (!state || e.repeat || e.ctrlKey || e.altKey || e.metaKey) return;
    // The screen for this phase isn't built yet (receipt still up, or the board waiting for offers): no blind picks.
    if (state.phase !== layer.dataset.phase && state.phase !== 'ftue' && state.phase !== 'driving' && state.phase !== 'free') return;
    const s = state;
    const k = e.key;
    const n = k === '1' || k === '2' || k === '3' ? Number(k) - 1 : -1;
    const lower = k.toLowerCase();
    let handled = true;
    switch (s.phase) {
      case 'title':
        if (k === 'Enter') act(actions.startShift);
        else if (lower === 'f') act(actions.freeDrive);
        else if (lower === 'g') extras.openGarage('vehicles');
        else if (lower === 'd' && !(extras.dailyStatus().played && !extras.dailyStatus().summary)) act(extras.startDaily);
        else if (lower === 'l') toggleLang();
        else handled = false;
        break;
      case 'city':
        handled = cityPicker.key(k);
        break;
      case 'board':
        if (n >= 0 && n < s.offers.length) act(() => actions.pickOffer(n));
        else handled = false;
        break;
      case 'update':
        if (n >= 0 && n < s.updateChoices.length) act(() => actions.pickUpdate(n));
        else handled = false;
        break;
      case 'paused':
        if (k === 'Enter') act(actions.resume);
        else if (lower === 'q') askQuit(s);
        else if (lower === 'l') toggleLang();
        else handled = false;
        break;
      case 'continue':
        if (k === 'Enter' && s.daily === null) act(actions.continueShift);
        else if (k === 'Escape') act(actions.declineContinue);
        else handled = false;
        break;
      case 'shiftEnd':
        if (k === 'Enter') act(actions.startShift);
        else if (k === 'Escape') act(actions.quitToTitle);
        else if (lower === 's') doShare();
        else if (lower === 'g') extras.openGarage('vehicles');
        else handled = false;
        break;
      default:
        handled = false;
    }
    if (handled) e.preventDefault();
  });

  return { render };
}
